# Validación externa — Monitor de Sequía de México (CONAGUA)

Fuente: reporte oficial `MSM20260415.pdf`, Monitor de Sequía de México (CONAGUA/SMN), quincena al 15-abr-2026.
URL: `smn.conagua.gob.mx/tools/DATA/Climatología/Sequía/Monitor de sequía en México/Seguimiento de Sequía/MSM20260415.pdf`
Descargado: 2026-07-09.

No existe descarga histórica masiva de estas tablas (solo un PDF por quincena/mes, sin índice ni patrón de nombre estable en años viejos) — ver decisión documentada en la conversación de auditoría de paneles.

## Archivos

- `conagua_pct_area_estado_20260415.csv` — página 5 del reporte: % de área por entidad (D0–D4 + sin afectación), 32 estados. Punto de control para el panel ponderado por área.
- `conagua_municipios_sequia_estado_20260415.csv` — página 6 del reporte: conteo de municipios por categoría y % de municipios con sequía por estado. Punto de control para el panel viejo de conteo (`sequia_panel.csv`).
- `MSM20260415_conagua_oficial.pdf` — reporte fuente completo (6 páginas), conservado para trazabilidad.

## Uso previsto (Paso 5 de la reponderación por área)

Comparar contra el valor **exacto de la quincena 2026-04-15**, antes del colapso quincenal→mensual — no contra el promedio de abril 2026. El panel mensual colapsa 2026-04-15 y 2026-04-30 en un solo valor de abril, lo cual diluiría la comparación.
