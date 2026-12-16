# Alertas cripto por Telegram

Revisa cada 5 minutos el precio de BTC, ETH y SOL (API gratuita de CoinGecko) y te escribe por Telegram cuando:

- una moneda **sube o baja más de X % en 24 horas**, o
- **cruza un precio** que tú defines en `config.toml` (hacia arriba o hacia abajo).

**Solo avisa.** No se conecta a ningún exchange, no compra ni vende nada y no pide claves de exchange ni frase semilla.

Corre en los servidores de GitHub (GitHub Actions). No necesitas dejar ninguna computadora prendida.
Lee **«Gratis: público o privado»** más abajo antes de dejarlo andando.

---

## Paso 1 — Crear tu bot en Telegram

1. En Telegram, busca **@BotFather** (el que tiene el check azul) y ábrelo.
2. Escribe `/newbot`.
3. Te pide un **nombre**: el que verás en el chat, por ejemplo `Mis alertas cripto`.
4. Te pide un **usuario**: tiene que terminar en `bot` y no puede estar tomado, por ejemplo `alertas_cripto_123_bot`.
5. BotFather te responde con un **token**, un texto parecido a `7712345678:AAH...`. Cópialo y guárdalo un momento en Notas.
   - Ese token es la llave de tu bot: **no lo compartas con nadie** (ni lo pegues en ningún chat).

## Paso 2 — Escribirle a tu bot

Abre tu bot (BotFather te da el enlace `t.me/...`) y toca **Iniciar** (o escribe `/start`).
Sin este paso, el bot no tiene permiso para escribirte.

## Paso 3 — Saber tu número de chat (chat id)

1. En Telegram, busca **@userinfobot** y toca **Iniciar**.
2. Te responde con tu **Id**, un número como `123456789`. Cópialo.

## Paso 4 — Guardar el token y tu chat id en GitHub (secretos)

En el repositorio de GitHub de este proyecto:

1. **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.
   (En el iPhone, si no ves *Settings*, toca **aA** en la barra de Safari → **Solicitar sitio de escritorio**.)
2. Crea estos dos secretos:

   | Name | Secret |
   |---|---|
   | `TELEGRAM_TOKEN` | el token del paso 1 |
   | `TELEGRAM_CHAT_ID` | el número del paso 3 |

Los secretos quedan ocultos: nadie los puede ver, ni siquiera en un repositorio público.

## Paso 5 — Encender y probar

1. Pestaña **Actions**. Si GitHub pregunta, toca **I understand my workflows, go ahead and enable them**.
2. A la izquierda, **Alertas cripto** → botón **Run workflow** → deja marcado *Enviar un mensaje de prueba* → **Run workflow**.
3. En menos de un minuto te llega a Telegram: **✅ Prueba: tu bot de alertas funciona**, con los precios actuales.

Listo. Desde ahora revisa solo, cada 5 minutos, y **solo te escribe cuando hay algo que avisar**.

Si la prueba sale en rojo, toca la ejecución → **revisar** → **Revisar precios y avisar** y lee el mensaje de error:
- *TELEGRAM_TOKEN está mal copiado* → vuelve a crear el secreto `TELEGRAM_TOKEN` con el token completo.
- *revisa TELEGRAM_CHAT_ID y que le hayas enviado /start* → repite los pasos 2 y 3.

---

## Cambiar lo que vigila (`config.toml`)

En GitHub, abre `config.toml` → el lápiz ✏️ → cambia los números → **Commit changes**.

```toml
cambio_24h = 5                  # avisa si sube o baja más de 5 % en 24 h

[niveles]                       # avisa al cruzar estos precios (en dólares, sin puntos de miles)
BTC = [40000, 50000]
ETH = [1200, 1500]
SOL = [50, 60]
```

- Para **agregar otra moneda**, ponla en `[monedas]` con su id de CoinGecko (el final de su dirección en coingecko.com),
  por ejemplo `XRP = "ripple"`, y si quieres, sus precios en `[niveles]`.
- La primera vez que ve un precio nuevo solo anota de qué lado está; avisa desde el siguiente cruce.
- Para no llenarte de mensajes: el aviso de 24 h de una moneda no se repite antes de 6 horas (salvo que cambie de subida a bajada),
  y si el precio rebota alrededor de un nivel, ese nivel no se repite antes de 30 minutos. Ambos tiempos se cambian en `config.toml`.

## Bueno saber

- **Gratis: público o privado.** GitHub cobra cada revisión como mínimo 1 minuto de sus servidores.
  - Repositorio **público**: minutos ilimitados y gratis, así que puede revisar **cada 5 minutos** sin costo.
    Cualquiera podría ver el código y los precios de `config.toml`, pero **no** tu token ni tu chat id (son secretos),
    y aquí no hay saldos ni cantidades tuyas.
  - Repositorio **privado**: 2.000 minutos gratis al mes. Cada 5 minutos serían unas 8.600 revisiones al mes,
    así que se acabarían en unos 7 días y las revisiones se detendrían hasta el mes siguiente. Para quedarte gratis en privado,
    revisa **cada 30 minutos**: en `.github/workflows/alertas.yml` cambia `"*/5 * * * *"` por `"*/30 * * * *"` (unas 1.440 al mes).
  - Para hacerlo público: **Settings** → abajo del todo **Change visibility** → **Make public**.
- **Puntualidad:** GitHub a veces atrasa las revisiones programadas unos minutos cuando está muy ocupado.
- **60 días (solo repositorios públicos):** GitHub apaga las tareas programadas de repositorios públicos sin cambios en 60 días. El último paso de cada revisión
  lo evita; si aun así te llega un correo de GitHub avisando que la desactivará, entra a **Actions** y vuelve a activarla.
- **Reglas de GitHub:** las condiciones de GitHub Actions dicen que es para trabajo de software; un vigilante de precios queda en zona gris
  y GitHub podría desactivarlo. Si pasa, el mismo script corre en cualquier computadora (ver abajo).
- **Límite de CoinGecko:** si en los registros ves seguido *demasiadas consultas (429)*, crea una clave **Demo** gratuita en
  coingecko.com/es/api y guárdala como secreto `COINGECKO_API_KEY`.
- **Para apagarlo:** Actions → Alertas cripto → **···** → **Disable workflow**.

## (Opcional) Usarlo en tu computadora

Necesitas Python 3.11 o más nuevo. En la carpeta del proyecto crea un archivo `.env`:

```
TELEGRAM_TOKEN=tu_token
TELEGRAM_CHAT_ID=tu_numero
```

y ejecuta:

```
python alertas.py --prueba      # mensaje de prueba
python alertas.py --cada 5      # revisa cada 5 minutos hasta que lo cierres
```
