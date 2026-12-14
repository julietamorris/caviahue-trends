# Score de oportunidad (0–100)

Score = 100 × Σ (peso × componente) / Σ pesos. Pesos en `config/config.yaml` (suman 100). Cada componente va de 0 a 1.

| Componente | Peso | Cómo se calcula |
|---|---|---|
| Velocidad de crecimiento | 25 | 0,6 × (crecimiento mensual, tope 100%) + 0,4 × (crecimiento a 90 días, tope 200%). Valores negativos suman 0. |
| Volumen de interés | 15 | Búsquedas mensuales reales (Keyword Planner) en escala logarítmica (100.000/mes ≈ 1). Si solo hay índice relativo, vale como máximo 0,6 × índice/100, porque no es cantidad de búsquedas. |
| Relevancia para la marca | 20 | Campo `r` de cada keyword en `keywords.yaml` (0–1). |
| Potencial comercial | 15 | Intención transaccional (1,0) o informacional (0,6) × cobertura de catálogo (hasta 3 productos afines = 1). Los productos en lanzamiento cuentan. |
| Novedad | 10 | Keywords descubiertas recientemente (≤ 60 días) = 1; keywords conocidas decaen con la antigüedad del dato. |
| Persistencia | 10 | Fracción de las últimas 8 semanas por encima de la mediana previa (0,3 si no hay histórico suficiente). |
| Saturación | 5 | Índice de competencia publicitaria de Keyword Planner (0–100). Se invierte: más competencia, menos puntos. Sin dato se asume 0,5. |

## Crecimiento (períodos comparables)
Crecimiento (%) = (valor actual − valor del período anterior) / valor del período anterior × 100.
- Series diarias o semanales: se resumen a promedios semanales y se comparan ventanas de 4 semanas: actual vs. 4 semanas antes
  (mensual), vs. 12 semanas antes (90 días) y vs. 52 semanas antes (interanual).
- Series mensuales (Keyword Planner): último mes vs. 1, 3 y 12 meses antes.
- Si falta el período anterior o las cadencias no son comparables, el resultado es "n/d" (nunca se rellena).

## Tipo de tendencia
- **Viral**: pico reciente ≥ 3× la mediana previa y poca persistencia (< 40%). No se confunde con una tendencia consolidada.
- **En declive**: caída mensual ≤ −20% y a 90 días ≤ −20%.
- **Consolidada**: volumen o índice alto, persistente (≥ 70%) y estable (|variación mensual| ≤ 30%).
- **Emergente**: crece ≥ 50% a 90 días o ≥ 40% en el mes.
- **Estable**: el resto. **Sin datos**: no hay serie con Argentina.

Umbrales en `config/config.yaml` → `thresholds`.

## Nivel de oportunidad
- **Alta**: relevancia ≥ 0,7 y al menos un producto afín (o lanzamiento).
- **Media**: relevancia ≥ 0,4.
- **Exploratoria**: el resto (se monitorea sin conexión directa con el catálogo).

## Confianza del dato
Confianza base por fuente (Keyword Planner y GA4 altas; Trends y Pinterest medias; TikTok y YouTube bajas), reducida
cuando hay pocos puntos de histórico. Etiquetas: alta ≥ 0,7 · media ≥ 0,45 · baja. Una alerta nunca se envía con confianza baja.

## Estacionalidad
Con al menos 24 meses de datos semanales, si el último año correlaciona (r ≥ 0,6) con el anterior se marca "recurrente";
si no, "emergente / no estacional". Con menos histórico: "n/d".
