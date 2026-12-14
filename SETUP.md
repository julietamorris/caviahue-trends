# Puesta en marcha simple

**Mínimo para tener el sistema andando: 3 pasos, unos 15 minutos, 1 solo secret.** Todo lo demás es opcional y se suma
cuando quieras: cada fuente se enciende sola al cargar su credencial; las que no tienen credencial se omiten sin romper nada.

Con el mínimo ya funcionan: Google Trends (diario y semanal), autocompletado (descubre keywords nuevas), **social listening
de marca y competidores** (Google News Argentina), score, recomendaciones, alertas, informe semanal y mensual por mail
**con el dashboard adjunto** (un solo archivo .html: se abre con doble click, con buscador, filtros, gráficos e histórico).

## Paso 1 · Repositorio (GitHub) ≈ 5 min
1. GitHub → **New repository** → `caviahue-trends` → **Private**.
2. *Add file → Upload files*: subí todo el contenido de esta carpeta (incluida `.github`).
3. *Settings → Actions → General → Workflow permissions* → **Read and write permissions**.

## Paso 2 · Mail de envío con Resend ≈ 5 min (reemplaza Gmail + contraseña de aplicación + pedido a IT)
1. Creá una cuenta gratis en resend.com **con julieta.morris@labcopahue.com** (no pide tarjeta).
2. *API Keys → Create API Key* (permiso de envío) y copiala.
3. GitHub → *Settings → Secrets and variables → Actions → New repository secret*: nombre `RESEND_API_KEY`, valor la clave.
Sin dominio propio, Resend envía desde `onboarding@resend.dev` y **solo entrega al mail con el que creaste la cuenta**: justo lo que necesitamos (un único destinatario). Plan gratis: 100 mails/día. Si no llega, revisá spam.
Si más adelante querés sumar destinatarios, hay que verificar un dominio en Resend y cargar `resend_from` en `config/config.yaml`.

## Paso 3 · Primera corrida ≈ 5 min
1. *Actions → Recolección diaria → Run workflow*. Después de unos minutos, en esa corrida bajá el artefacto **dashboard** (`index.html`).
2. *Actions → Informe semanal y mensual → Run workflow* (`weekly`): te llega el primer mail con el dashboard adjunto.
3. *Actions → Chequeo de conexiones → Run workflow*: el resumen dice qué fuente anda (OK, PARCIAL, ERROR o FALTAN CREDENCIALES). Pasámelo y ajusto.
Desde ahí corre solo: recolección diaria 7:00, informe los lunes 9:00 (hora de Argentina).

---
# Opcionales (en este orden de esfuerzo/valor)

**YouTube** (≈ 3 min) · Google Cloud → habilitá *YouTube Data API v3* → *API key* → secret `YOUTUBE_API_KEY`.
**TikTok** (≈ 3 min) · cuenta gratis en apify.com → *Settings → API & Integrations* → secret `APIFY_TOKEN`.
**GA4** (≈ 10 min) · Google Cloud → cuenta de servicio + *Google Analytics Data API*, clave JSON; en GA4 agregá ese mail como **Lector**.
Secrets: `GA4_PROPERTY_ID` = 339145898 y `GA4_SERVICE_ACCOUNT_JSON` (contenido del JSON).
**Keyword Planner (volumen real de búsquedas)** · es el que más tarda (aprobación del developer token de Google Ads). Conviene **pedirlo ya**
y seguir con el resto mientras tanto: Google Ads → *Herramientas → Centro de API*. Es la única fuente de cantidad de búsquedas mensuales; sin ella
el sistema trabaja con índices relativos y lo rotula así. Secrets: ver lista en `.github/workflows/collect.yml`.
**Pinterest / Instagram** · requieren app aprobada y tokens (Instagram vence cada ~60 días). Valen la pena solo si querés benchmark de
competidores en esas redes; completá los usuarios en `config/competitors.yaml`.
**Dashboard online con login por mail (Cloudflare)** · reemplaza el adjunto por un link privado. Cuenta gratis → *Workers & Pages* → proyecto
`caviahue-trends`; token con permiso *Pages: Edit* (`CLOUDFLARE_API_TOKEN`) y `CLOUDFLARE_ACCOUNT_ID`; *Zero Trust → Access* con tu mail y One-time PIN.
Mientras no cargues esos 2 secrets, el paso se omite. Puede pedirte un medio de pago al activar Zero Trust: verificalo antes.

## Mantenimiento
- Si una fuente queda 4 días sin datos llega un aviso (máx. 1 por semana). Token de Instagram: renovar cada ~60 días.
- Cambios de catálogo: reemplazar `config/catalog.csv` y ejecutar la recolección.
- Social listening: se edita en `config/config.yaml` (`listening.own`) y los competidores en `config/competitors.yaml`.
