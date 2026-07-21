# Impacto de El Niño–Oscilación del Sur (ENSO) en el sector agropecuario de México

Análisis econométrico **preliminar** del efecto de **ENSO** sobre el clima de México y sobre
cuatro indicadores del sector agropecuario: **IGAE primario, siembras, cosechas y área bajo sequía**.
Estimación mediante **funciones impulso-respuesta (IRF)**, corroboradas con **modelos VAR**.

> Objetivo: caracterizar el efecto dinámico de ENSO sobre el clima mexicano y sobre la actividad
> agropecuaria. **Resultados preliminares**: primera etapa de una línea de investigación más amplia.

---

## Preguntas de investigación

1. ¿ENSO afecta el clima de México (precipitación, temperatura, sequía)?
2. ¿Se transmite ese efecto a la actividad primaria (IGAE) y a la superficie agrícola?
3. ¿Con qué **dinámica temporal** (rezago, persistencia) responde cada indicador?

---

## Fuentes de datos

| Fuente | Contenido | N / ventana | Carpeta |
|---|---|---|---|
| NOAA / CPC | Índices ONI / RONI | 47 eventos globales (24 Niño / 23 Niña); 7 Niño / 10 Niña en 2003–2026 | `enso-database/` |
| CONAGUA | Temperatura y precipitación (base auxiliar) | *[pendiente documentar]* | `conagua-climate/` |
| CONAGUA (Monitor de Sequía) | Área bajo sequía | 9,024 filas (32×282); serie nacional n≈280 | `monitor_sequia/` |
| SADER | Avance agrícola OI / PV | 3,300 filas c/u (2018 → 2026-04) | `avance_agricola/` |
| INEGI | IGAE primario, serie 737226 (desestacionalizada) | n=400 (1993-01 → 2026-04) | `igae_primario/` |

---

## Estructura del repositorio

```
PROYECTO ENSO/
├── enso-database/     # Índices ONI/RONI (NOAA/CPC)
├── conagua-climate/   # Temperatura y precipitación (auxiliar)
├── avance_agricola/   # Avance agrícola SADER (OI/PV, 3,300 filas c/u)
├── monitor_sequia/    # Monitor de sequía, medidas ponderadas por área
├── igae_primario/     # IGAE primario desestacionalizado (INEGI, n=400)
└── analisis-enso/     # Diagnósticos, IRF, VAR y salidas (~1,000 tablas en outputs/)
```

---

## Metodología

**Proyecciones locales (Jordà, 2005)** — choque de RONI en niveles, errores **HAC/Newey-West** (`maxlags = h+1`):
- **IGAE:** `p=4`, `h=0…24`
- **Sequía:** `p=3` (robustez `2/9`), `h=0…18`
- **Superficie:** `p=3` (robustez `2/6`), `h=0…12`

**VAR (corroboración por método independiente):**
- **IGAE:** VAR(11), `nobs=388`
- **Sequía (`ext_D0mas`):** VAR(2), `nobs=273`, con dummy exógena, bandas asintóticas (Lütkepohl)

**Diagnóstico de estacionariedad:** ADF + KPSS (nulos opuestos). **RONI es I(0)**, **IGAE es I(1)**.

---

## Decisiones metodológicas clave

- **Mediana (no media)** en anomalías de precipitación (distribución sesgada a la derecha).
- **Ponderación por área** (no conteo de municipios) en sequía. Shapefiles del Marco Geoestadístico
  del INEGI proyectados en **EPSG:6372**.
- **Llave canónica de unión:** `cve_ent` (entero 1–32).
- **Exogeneidad física de ENSO:** elimina el principal reto de identificación de la macroeconometría.
- **Filtro de credibilidad** aplicado a cada hallazgo: aguanta cambios de rezagos, coherencia entre
  horizontes vecinos, magnitudes plausibles (`exp(β)−1`) y corroboración por un método independiente.

---

## Resultados preliminares

> ⚠️ **Preliminares y exploratorios.** Requieren más robustez y datos antes de conclusiones firmes.

- **IGAE primario** — efecto **negativo, pequeño y transitorio**. LP: `h=3`, β=−0.041 (IC 95% −0.075, −0.006).
  VAR: `h=3`, β=−0.047. **Ambos métodos coinciden en signo y horizonte** → pasa el filtro de corroboración.
- **Superficie agrícola** — sembrada **nula**; cosechada/siniestrada **inconclusas**: los coeficientes
  "significativos" implican magnitudes imposibles (−82% / −97%), descartadas por implausibilidad.
- **Área bajo sequía** (el resultado más sólido) — `ext_D0mas` en 1ª diferencia: `h=8`, β=−10.55
  (IC 95% −18.81, −2.29; ~1.09 sd), transitorio. El VAR **corrobora la dirección** (`h=2`, β=−5.56),
  aunque no el timing exacto.

Gráficas de IRF y tablas de diagnóstico en `analisis-enso/outputs/`.

---

## Limitaciones (caveats)

- **Pseudo-replicación:** pocos episodios de ENSO en la ventana (inferencia limitada).
- Posible **quiebre estructural** alrededor de 2016.
- **Techo de resolución** de la fuente (Monitor de Sequía).
- **Memoria hídrica:** persistencia física que complica la atribución causal.

---

## Trabajo futuro (línea de investigación)

- **Inferencia por permutación a nivel de episodio** — paso obligado antes de conclusiones firmes.
- Desagregación **regional/estatal** de las IRF.
- Más **historia** en los paneles de superficie.
- Extensión al **impacto en inflación** (INPC de frutas/verduras y pecuarios).

*Pendientes de documentación: conteo exacto de `roni_tidy.csv`, ventana/obs de `conagua-climate`, y órdenes/nobs de los mini-VAR de superficie.*

---

## Stack técnico

- **Python:** `pandas`, `statsmodels` (proyecciones locales + VAR, errores HAC), `geopandas`
- **Scraping / APIs:** `INEGIpy` (API BIE), `Playwright` (scraper SADER, arquitectura xajax)
- **Shapefiles:** mirror de CONABIO para el Marco Geoestadístico del INEGI

---

## Reproducibilidad

1. Token de la API del INEGI en `.env` (**nunca** en el código):
   ```
   INEGI_TOKEN=tu_token_aqui
   ```
2. Los shapefiles **no se versionan** por tamaño; descárgalos del mirror de CONABIO.
3. `pip install -r requirements.txt`

---

## Autor

Mario — Actuaría y Ciencia de Datos, UDLAP. Proyecto profesional desarrollado para Actinver.
