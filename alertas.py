#!/usr/bin/env python3
"""Alertas de precios cripto por Telegram.

SOLO AVISA: no se conecta a ningún exchange, no compra ni vende nada,
y no necesita claves de exchange ni frase semilla.

Uso:
  python alertas.py                 revisa una vez (así lo usa GitHub Actions cada 5 minutos)
  python alertas.py --cada 5        revisa cada 5 minutos sin parar (para dejarlo en una computadora)
  python alertas.py --prueba        envía un mensaje de prueba con los precios actuales
  python alertas.py --sin-telegram  muestra los avisos en pantalla en vez de enviarlos

Lee el token del bot y tu chat id de las variables de entorno TELEGRAM_TOKEN y
TELEGRAM_CHAT_ID (o de un archivo .env en esta misma carpeta).
Lo que vigila se configura en config.toml.
"""
import argparse
import html
import json
import os
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CONFIG = AQUI / "config.toml"
ESTADO = AQUI / "estado.json"
COINGECKO = "https://api.coingecko.com/api/v3/simple/price"
AGENTE = {"User-Agent": "alertas-cripto/1.0", "Accept": "application/json"}


class ErrorPrecios(Exception):
    pass


class ErrorTelegram(Exception):
    pass


# ---------------------------------------------------------------- configuración

def cargar_env():
    """Lee TELEGRAM_TOKEN y TELEGRAM_CHAT_ID de un archivo .env, si existe."""
    f = AQUI / ".env"
    if not f.exists():
        return
    for linea in f.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            k, v = linea.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def cargar_config():
    try:
        with open(CONFIG, "rb") as f:
            c = tomllib.load(f)
    except FileNotFoundError:
        raise SystemExit("No encuentro config.toml al lado de alertas.py.")
    except tomllib.TOMLDecodeError as e:
        raise SystemExit(f"config.toml tiene un error de escritura: {e}")

    monedas = {str(k).upper(): str(v).strip() for k, v in c.get("monedas", {}).items()}
    if not monedas:
        raise SystemExit("config.toml: falta la sección [monedas] (por ejemplo BTC = \"bitcoin\").")
    try:
        cfg = {
            "monedas": monedas,
            "cambio_24h": float(c.get("cambio_24h", 5)),
            "cambio_por_moneda": {str(k).upper(): float(v) for k, v in c.get("cambio_24h_por_moneda", {}).items()},
            "horas_24h": float(c.get("horas_entre_avisos_24h", 6)),
            "minutos_nivel": float(c.get("minutos_entre_avisos_nivel", 30)),
            "niveles": {str(k).upper(): sorted({float(x) for x in v}) for k, v in c.get("niveles", {}).items()},
        }
    except (TypeError, ValueError):
        raise SystemExit("config.toml: los porcentajes, horas y niveles deben ser números (sin $ ni puntos de miles).")
    for sym in list(cfg["niveles"]) + list(cfg["cambio_por_moneda"]):
        if sym not in monedas:
            print(f"Aviso: {sym} aparece en config.toml pero no está en [monedas]; se ignora.")
    return cfg


def leer_estado():
    try:
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def guardar_estado(estado):
    ESTADO.write_text(json.dumps(estado, indent=1, sort_keys=True), encoding="utf-8")


# ---------------------------------------------------------------- formato

def dinero(x):
    if x >= 1:
        s = f"{x:,.2f}"
    elif x >= 0.01:
        s = f"{x:,.4f}"
    else:
        s = f"{x:.4g}" if x else "0"
        if "e" in s:
            s = f"{x:.10f}".rstrip("0")
    # formato venezolano: 1.234,56
    return "$" + s.replace(",", "_").replace(".", ",").replace("_", ".")


def porc(x):
    return f"{x:+.2f}%".replace(".", ",")


# ---------------------------------------------------------------- servicios

def obtener_precios(ids):
    """Precio en USD y cambio de 24 h de cada id de CoinGecko. Reintenta si CoinGecko limita."""
    q = urllib.parse.urlencode({"ids": ",".join(ids), "vs_currencies": "usd", "include_24hr_change": "true"})
    cab = dict(AGENTE)
    clave = os.environ.get("COINGECKO_API_KEY", "").strip()
    if clave:  # opcional: clave "Demo" gratuita de CoinGecko, evita límites
        cab["x-cg-demo-api-key"] = clave
    error = "error desconocido"
    for espera in (0, 20, 45):
        if espera:
            print(f"  CoinGecko no respondió bien ({error}); reintento en {espera} s…")
            time.sleep(espera)
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{COINGECKO}?{q}", headers=cab), timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            error = "demasiadas consultas (429)" if e.code == 429 else f"error {e.code}"
            if e.code not in (429, 500, 502, 503, 504):
                break
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as e:
            error = f"sin conexión ({e.__class__.__name__})"
    raise ErrorPrecios(error)


def enviar_telegram(texto):
    token = os.environ.get("TELEGRAM_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat:
        raise ErrorTelegram("faltan TELEGRAM_TOKEN y/o TELEGRAM_CHAT_ID (ver README, pasos 1 a 5).")
    datos = urllib.parse.urlencode({
        "chat_id": chat, "text": texto, "parse_mode": "HTML", "disable_web_page_preview": "true",
    }).encode()
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=datos, headers=AGENTE), timeout=20):
            return
    except urllib.error.HTTPError as e:
        try:
            detalle = json.loads(e.read().decode("utf-8", "replace")).get("description", "")
        except Exception:
            detalle = ""
        pista = {
            401: "el TELEGRAM_TOKEN está mal copiado.",
            400: "revisa TELEGRAM_CHAT_ID y que le hayas enviado /start a tu bot.",
            403: "el bot está bloqueado: ábrelo en Telegram y toca Reiniciar o /start.",
            404: "el TELEGRAM_TOKEN está mal copiado.",
        }.get(e.code, "")
        mensaje = f"Telegram respondió {e.code} {detalle}. {pista}"
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        mensaje = f"sin conexión con Telegram ({e.__class__.__name__})."
    # nunca mostrar el token, ni por accidente
    raise ErrorTelegram(mensaje.replace(token, "***"))


# ---------------------------------------------------------------- reglas

def revisar(cfg, precios, estado, ahora):
    """Devuelve (lista de avisos, estado nuevo). No modifica el estado recibido."""
    avisos = []
    avisos_24h = dict(estado.get("avisos_24h", {}))
    lados = dict(estado.get("lados", {}))
    vigentes = set()

    for sym, cid in cfg["monedas"].items():
        d = precios.get(cid) or {}
        if not isinstance(d.get("usd"), (int, float)):
            print(f"  {sym}: CoinGecko no devolvió precio para el id «{cid}». Revisa [monedas] en config.toml.")
            continue
        p = float(d["usd"])
        ch = d.get("usd_24h_change")

        # 1) Subida o bajada mayor que X% en 24 h
        umbral = cfg["cambio_por_moneda"].get(sym, cfg["cambio_24h"])
        if isinstance(ch, (int, float)):
            if abs(ch) >= umbral:
                dire = "sube" if ch > 0 else "baja"
                ultimo = avisos_24h.get(sym)
                if not ultimo or ultimo["dir"] != dire or ahora - ultimo["t"] >= cfg["horas_24h"] * 3600:
                    verbo = "🚀 subió" if ch > 0 else "🔻 bajó"
                    avisos.append(f"{verbo} <b>{sym}</b> {porc(ch)} en 24 h · ahora {dinero(p)}")
                    avisos_24h[sym] = {"dir": dire, "t": ahora}
            else:
                avisos_24h.pop(sym, None)  # volvió a la calma: el próximo movimiento fuerte avisa enseguida

        # 2) Cruce de un precio definido en config.toml
        for nivel in cfg["niveles"].get(sym, []):
            clave = f"{sym}@{nivel:g}"
            vigentes.add(clave)
            lado = "arriba" if p >= nivel else "abajo"
            antes = lados.get(clave)
            if antes is None:
                lados[clave] = {"lado": lado, "t": 0}  # primera vez: solo se anota de qué lado está
            elif antes["lado"] != lado and ahora - antes["t"] >= cfg["minutos_nivel"] * 60:
                flecha = "⬆️ pasó por encima de" if lado == "arriba" else "⬇️ cayó por debajo de"
                extra = f" ({porc(ch)} en 24 h)" if isinstance(ch, (int, float)) else ""
                avisos.append(f"{flecha} {dinero(nivel)}: <b>{sym}</b> está en {dinero(p)}{extra}")
                lados[clave] = {"lado": lado, "t": ahora}

    # olvidar niveles que ya no están en config.toml
    lados = {k: v for k, v in lados.items() if k in vigentes}
    return avisos, {"avisos_24h": avisos_24h, "lados": lados, "ultima_revision": ahora}


# ---------------------------------------------------------------- ejecución

def una_revision(cfg, sin_telegram=False, prueba=False):
    """Una revisión completa. Devuelve 0 si todo bien, 1 si no se pudo avisar por Telegram."""
    ahora = time.time()
    print(time.strftime("Revisión %Y-%m-%d %H:%M:%S UTC", time.gmtime(ahora)))
    try:
        precios = obtener_precios(sorted(set(cfg["monedas"].values())))
    except ErrorPrecios as e:
        # No es culpa de tu configuración: se reintenta solo en la próxima revisión.
        print(f"  No se pudieron leer los precios: {e}. Se intentará en la próxima revisión.")
        return 0

    for sym, cid in cfg["monedas"].items():
        d = precios.get(cid) or {}
        if isinstance(d.get("usd"), (int, float)):
            ch = d.get("usd_24h_change")
            print(f"  {sym}: {dinero(float(d['usd']))}" + (f"  ({porc(ch)} en 24 h)" if isinstance(ch, (int, float)) else ""))

    estado = leer_estado()
    if prueba:
        lineas = []
        for sym, cid in cfg["monedas"].items():
            d = precios.get(cid) or {}
            if isinstance(d.get("usd"), (int, float)):
                ch = d.get("usd_24h_change")
                lineas.append(f"<b>{sym}</b> {dinero(float(d['usd']))}" + (f" ({porc(ch)} en 24 h)" if isinstance(ch, (int, float)) else ""))
        avisos, nuevo = [], estado
        texto = "✅ <b>Prueba: tu bot de alertas funciona.</b>\n\n" + "\n".join(lineas) + \
                f"\n\nAvisará si alguna se mueve más de {porc(cfg['cambio_24h']).lstrip('+')} en 24 h o cruza tus precios."
    else:
        avisos, nuevo = revisar(cfg, precios, estado, ahora)
        texto = "🔔 <b>Alerta cripto</b>\n\n" + "\n".join(avisos) if avisos else ""

    if texto:
        if sin_telegram:
            print("  --- mensaje (no enviado) ---\n  " + html.unescape(texto).replace("\n", "\n  "))
        else:
            try:
                enviar_telegram(texto)
                print(f"  Enviado a Telegram ({len(avisos) or 'prueba'}).")
            except ErrorTelegram as e:
                print(f"  ERROR al enviar a Telegram: {e}")
                return 1  # no se guarda el estado: el aviso se repetirá en la próxima revisión
    else:
        print("  Sin novedades.")
    guardar_estado(nuevo)
    return 0


def main():
    ap = argparse.ArgumentParser(description="Alertas de precios cripto por Telegram (solo avisa, no opera).")
    ap.add_argument("--cada", type=float, metavar="MIN", help="repetir cada MIN minutos sin parar")
    ap.add_argument("--prueba", action="store_true", help="enviar un mensaje de prueba con los precios actuales")
    ap.add_argument("--sin-telegram", action="store_true", help="mostrar los avisos en pantalla en vez de enviarlos")
    a = ap.parse_args()

    cargar_env()
    cfg = cargar_config()
    if not a.cada:
        sys.exit(una_revision(cfg, a.sin_telegram, a.prueba))

    minutos = max(a.cada, 1)
    print(f"Revisando cada {minutos:g} minutos. Ctrl+C para detener.")
    primera = True
    while True:
        try:
            una_revision(cfg, a.sin_telegram, a.prueba and primera)
        except Exception as e:  # que un error raro no detenga la vigilancia
            print(f"  Error inesperado: {e.__class__.__name__}: {e}")
        primera = False
        try:
            time.sleep(minutos * 60)
            cfg = cargar_config()  # toma los cambios de config.toml sin reiniciar
        except KeyboardInterrupt:
            print("\nDetenido.")
            break
        except SystemExit as e:
            print(f"  {e} (se sigue usando la configuración anterior)")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nDetenido.")
