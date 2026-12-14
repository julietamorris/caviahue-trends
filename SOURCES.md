# Fuentes, qué miden y qué limitaciones tienen

Todas se consultan para Argentina. Lo que no puede segmentarse queda rotulado `UNSEGMENTED` y fuera del score.

| Fuente | Mide | Tipo de métrica | Frecuencia | Limitaciones |
|---|---|---|---|---|
| **Keyword Planner** (Google Ads API) | Búsquedas mensuales en Argentina, 12 meses de historia, competencia | `search_volume`, `competition_index` | Mensual (primer lunes) | Requiere developer token aprobado. Si la cuenta no tuviera gasto, Google puede devolver rangos (tu cuenta tiene gasto activo). Se actualiza una vez por mes. |
| **Google Trends** (pytrends, no oficial) | Interés relativo en Argentina | `interest_index` (kw / keyword ancla × 100) | Diario (30 prioritarias) y semanal (todas) | No es cantidad de búsquedas. La librería está archivada y Google bloquea con frecuencia consultas desde la nube: el sistema reintenta, corta tras 3 lotes fallidos y deja "sin dato". La API oficial está en alpha por invitación. La keyword ancla ("crema facial") no tiene serie propia en Trends: su volumen sale de Keyword Planner. |
| **Autocompletado de Google** | Sugerencias reales para descubrir keywords | Descubrimiento (sin métrica) | Semanal | Endpoint no oficial; no da volumen. |
| **Pinterest Trends** | Keywords en crecimiento en Belleza, región AR | `social_popularity` (índice relativo) | Semanal | Requiere app aprobada con acceso a Trends. El esquema de respuesta se verifica en el chequeo. |
| **TikTok Creative Center** (Apify) | Hashtags en tendencia en Argentina | `social_popularity`, `social_mentions` | Lunes y jueves | No hay API oficial. La vista pública entrega una **muestra acotada** de hashtags por filtro: sirve para descubrir, no para medir una keyword puntual. Es popularidad, no búsquedas. Costo por filas del scraper, dentro del crédito gratuito mensual de Apify (a vigilar). |
| **YouTube Data API** | Vistas de los videos más relevantes del último mes | `social_popularity` (UNSEGMENTED) | Diario, 20 keywords por día en rotación | `regionCode` solo sesga; no segmenta por país. Cuota diaria gratuita limitada. |
| **Instagram (Business Discovery)** | Seguidores y engagement de competidores y de la cuenta propia | `social_popularity`, `engagement` | Semanal | Solo cuentas Business/Creator. No mide hashtags ni búsquedas. Se asume que la cuenta cargada es la argentina de cada marca. El token de larga duración vence cada ~60 días. |
| **GA4** | Sesiones orgánicas y unidades vendidas por producto | `own_data` | Diario | Productos comprados requiere eventos de ecommerce bien configurados en GA4. |
| **Farmacias** (Farmacity, Farmaonline, Farmalider, Selma) | — | — | — | Exploratorio: solo verifica `robots.txt`. No se lee contenido hasta aprobar cada sitio. |
| Search Console | — | — | — | No disponible hoy (el sitio no está verificado). Se puede sumar cuando se verifique. |
| Threads, X, Reddit, Bing, Yahoo | — | — | — | Descartados: sin fuente gratuita fiable con segmentación para Argentina. |
