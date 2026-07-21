# Resumen técnico extendido — Proyecto ENSO → sector agropecuario mexicano

> Documento de síntesis generado a partir de los READMEs, scripts y salidas
> reales del repositorio (`analisis-enso/`, `monitor_sequia/`, `avance_agricola/`,
> `igae_primario/`, `enso-database/`, `conagua-climate/`, `automatizacion/`).
> Todos los valores numéricos citados provienen de archivos del proyecto; donde
> un dato no está disponible en el repositorio se marca explícitamente como
> **[pendiente]**. No se ha inferido ni completado ningún número por analogía.

---

## 1. Objetivo y preguntas de investigación

**Objetivo general.** Estudio para Actinver del impacto de El Niño–Oscilación
del Sur (ENSO) sobre el sector agropecuario mexicano, usando como variable de
forzamiento el índice **RONI** (Relative Oceanic Niño Index) y tres bloques de
variables de respuesta:

1. **Actividad económica del sector primario** — IGAE de actividades primarias.
2. **Superficie agrícola** — sembrada, cosechada, siniestrada (fuente: avance agrícola).
3. **Sequía** — extensión e intensidad (fuente: Monitor de Sequía CONAGUA).

**Tesis central (estimada, no solo enunciada).** *El Niño y La Niña no son
espejo: su efecto sobre la sequía es asimétrico, tanto en magnitud como en
estructura temporal.* La sección 6 del `analisis-enso/README.md` documenta la
evidencia, su robustez y sus límites.

**Preguntas de investigación operativas** (derivadas de la estructura del análisis):

- ¿Un choque de RONI mueve la actividad económica primaria (IGAE)? ¿Con qué
  signo, magnitud, horizonte y persistencia?
- ¿Mueve la superficie sembrada / cosechada / siniestrada?
- ¿Mueve la extensión (`ext_D0mas`), la intensidad (`int_D2mas`) o el índice
  compuesto (`dsci`) de sequía? ¿En qué horizonte?
- ¿Es la respuesta a El Niño simétrica a la de La Niña? (pregunta central)
- ¿El canal completo RONI → sequía → producción es identificable? *(planteada
  como paso futuro, no ejecutada — ver §8)*

**Preguntas metodológicas secundarias, resueltas dentro del proyecto:**

- ¿El quiebre metodológico de CONAGUA en 2016 contamina la señal de sequía?
- ¿La aparente "inversión" de la señal ENSO post-2016 es real o artefacto de
  muestra pequeña / pseudo-replicación?

---

## 2. Árbol real de carpetas y archivos

Estructura verificada del repositorio. Las carpetas `outputs/` de `analisis-enso`
contienen ~1,000 archivos (tablas `.csv`, figuras `.png`, resúmenes `.txt`); se
muestran íntegras a nivel de carpeta y con sus archivos representativos —los
grupos de tablas IRF por horizonte se resumen por patrón para no listar cientos
de líneas equivalentes.

```
Proyecto ENSO/
├── ACTUALIZAR_DATOS.bat              doble clic 1: actualiza las 5 bases
├── GENERAR_DASHBOARD.bat            doble clic 2: regenera el dashboard
├── dashboard_enso.html              doble clic 3: dashboard de monitoreo (offline)
├── INSTALAR_EN_OTRA_COMPUTADORA.md
├── OPERACION_Y_ACTUALIZACION.md     guía operativa de las 5 bases
├── Presentación Final.pdf
├── requirements.txt
├── RESUMEN_PROYECTO.md              (este documento)
├── .vscode/settings.json
│
├── automatizacion/
│   ├── actualizar_todo.py           orquestador de las 5 bases (fallar-ruidoso-y-seguir)
│   ├── generar_dashboard.py         construye dashboard_enso.html (lee, no descarga)
│   ├── estado_actualizacion.json    memoria de filas de la corrida anterior
│   └── reportes/
│       ├── reporte_actualizacion_2026-07-16.txt
│       └── log_detalle_2026-07-16.txt
│
├── enso-database/                   ÍNDICES ENSO (ONI, RONI) — CPC/NOAA, 1950–2026
│   ├── scripts/{download,process,events,run_all}.py
│   ├── plot_enso.py
│   ├── data/{oni_raw.html, roni_raw.html}
│   ├── output/{oni,roni}_tidy.csv, {oni,roni}_events.csv
│   ├── requirements.txt · README.md
│
├── conagua-climate/                 TEMP/PRECIP — CONAGUA/SMN (base auxiliar, NO consumida por el análisis)
│   ├── scripts/{download,process,events,decompose,enso_analysis,
│   │            enso_maps,enso_temp_chart,reporte_resumen,common,
│   │            get_shapefile,actinver_style,run_all}.py
│   ├── data/{raw/prec, shapefiles}
│   ├── output/maps · outputs/ · logs/
│   ├── requirements.txt · README.md
│
├── avance_agricola/                 SUPERFICIE — portal SIAP/SADER (scraping)
│   ├── scraper.py                   Playwright sobre portal xajax
│   ├── parser.py                    *.xls (HTML disfrazado) → avance_panel.csv
│   ├── data/raw/…                   YYYY-MM_Nacional_{OI|PV}_{Riego|Temporal}.xls
│   ├── data/processed/
│   │   ├── avance_panel.csv         (12,800 filas = 400 combos × 32 entidades)
│   │   ├── avance_panel_v2.csv      + cve_ent, entidad_nombre
│   │   ├── avance_panel_v3.csv      + modalidad "Temporal + Riego" (19,200 filas)
│   │   ├── avance_panel_v4.csv      + columnas _inc (des-acumulación)
│   │   ├── avance_panel_OI.csv      insumo final del análisis (3,300 filas)
│   │   ├── avance_panel_PV.csv      insumo final del análisis (3,300 filas)
│   │   ├── cobertura_entidades.csv · parse_warnings.csv (vacío)
│   └── README.md · .claude/
│
├── monitor_sequia/                  SEQUÍA — Monitor de Sequía CONAGUA/SMN
│   ├── scripts/{download_conagua,parser,parser_area,
│   │            inspect_conagua[1-4]}.py
│   ├── data/raw/MunicipiosSequia.xlsx           fuente cruda, nunca modificada
│   ├── data/processed/
│   │   ├── sequia_panel.csv                      (viejo, por conteo — no usar)
│   │   ├── sequia_panel_area.csv                 ponderado por área
│   │   ├── sequia_panel_area_v2.csv              PANEL PRINCIPAL (9,024 filas)
│   │   └── sequia_panel_area_sin_colapsar.csv    frecuencia nativa (mensual/quincenal)
│   ├── data/validacion_externa/
│   │   ├── MSM20260415_conagua_oficial.pdf · conagua_pct_area_estado_20260415.csv
│   │   ├── catalogo_cve_ent_canonico.csv · memoria_sequia_episodios.csv
│   │   ├── serie_nacional_area_diaria.csv · serie_nacional_conteo_diaria.csv
│   │   ├── README.md
│   │   └── geo_raw/mun22gw_c/  (shapefile INEGI/CONABIO, EPSG:6372, ~44 MB)
│   └── README.md
│
├── igae_primario/                   IGAE PRIMARIO — INEGI BIE (API)
│   ├── descarga_igae.py             indicador 737226, requiere INEGI_TOKEN en .env
│   ├── data/processed/igae_primario.csv   (400 obs, 1993-01 → 2026-04)
│   └── README.md
│
├── figuras/                         figuras a nivel proyecto
│   ├── replica_conagua_nacional.png
│   ├── comparacion_area_vs_municipios.png
│   └── memoria_sequia_enso.png
│
└── analisis-enso/                   ANÁLISIS ECONOMÉTRICO (Fase 2.d)
    ├── README.md
    ├── inputs/                       COPIAS CONGELADAS de los paneles fuente
    │   ├── roni_tidy.csv · roni_events.csv
    │   ├── igae_primario.csv
    │   ├── sequia_panel_area_v2.csv
    │   ├── avance_panel_OI.csv · avance_panel_PV.csv
    ├── scripts/                      15 scripts .py
    │   ├── irf_base_simetrica.py         LP común (IGAE) — motor reutilizable
    │   ├── irf_var_robustez.py           VAR de corroboración (IGAE)
    │   ├── irf_var_droni_robustez.py     VAR con ΔRONI (IGAE)
    │   ├── irf_droni_robustez.py         LP con ΔRONI (IGAE)
    │   ├── irf_v1_h3_inspeccion.py
    │   ├── diagnostico_02d.py            diagnóstico IGAE
    │   ├── construccion_superficie_02d.py · irf_superficie_02d.py     (superficie v1, superada)
    │   ├── irf_superficie_v2_02d.py      superficie v2 (vigente)
    │   ├── mini_var_superficie_02d.py    mini-VAR corroboración superficie
    │   ├── diagnostico_sequia_02d.py     diagnóstico sequía
    │   ├── irf_sequia_02d.py             LP sequía (simétrica)
    │   ├── var_sequia_02d.py             VAR sequía
    │   ├── irf_asimetrica_sequia_02d.py  IRF El Niño vs La Niña (resultado central)
    │   └── figuras_finales_sequia_02d.py
    └── outputs/
        ├── igae/
        │   ├── diagnostico/   01_niveles_solape.png, 02_pruebas_estacionariedad.csv,
        │   │                  03–05 ACF/PACF (.png)
        │   └── irf/           01_irf_variante1_cumlog_tabla.csv, 02_…png,
        │       │              03_irf_variante2_flowdiff_tabla.csv, 04_…png, 05_…panel.png
        │       ├── robustez_var/         01_seleccion_orden … 10_tabla_comparativa_var_vs_lp.csv
        │       ├── robustez_droni/       LP con ΔRONI (00–06)
        │       └── robustez_var_droni/   VAR con ΔRONI (00–10)
        ├── superficie/
        │   ├── irf_superficie/           (v1, superada) tablas + figuras por serie
        │   └── irf_superficie_v2/        (vigente)
        │       ├── 00–10  (series, cobertura, flujos, ADF/KPSS, clasificación, auditoría)
        │       ├── irf_sup_{sembrada,cosechada,siniestrada}_ha_{OI,PV}_p{2,3,6}_tabla.csv (+ _p3.png)
        │       └── mini_var/  01_seleccion_orden … 06_irf_acumulada … por serie
        └── sequia/
            ├── diagnostico/   01_series_nacionales.csv, 02_dummy_metodologia.csv,
            │                  03_…enso.png, 04_diagnostico_adf_kpss.csv,
            │                  05_acf_pacf_*.png, 06_ventana_solape_roni.csv
            ├── irf/           irf_{dsci,ext_D0mas,int_D2mas}_{niveles,diferencia}_p{2,3,9}_tabla.csv (+ _p3.png),
            │                  resumen_interpretacion.csv, robustez_p_horizontes.csv,
            │                  irf_sequia_resumen_3x2.png
            │                  └── figuras_finales/  01_rejilla_3x2 … 04_robustez_p_ext_D0mas.png
            ├── var/           01_seleccion_orden_*, 02_resumen_estimacion_* (.txt),
            │                  03_estabilidad_eigenvalores_*, 04–06 IRF tablas + png,
            │                  07_comparacion_var_vs_lp_ext_D0mas.png, 08_tabla_comparativa_h6_10.csv
            └── irf_asimetrica/ 01_irf_nino_vs_nina.png, 02_efecto_evento_tipico.png,
                                03_wald_por_horizonte.csv, 04_magnitud_evento_tipico.csv,
                                05_efecto_evento_completo.csv (+ .png), 06_…,
                                irf_asimetrica_ext_D0mas_p{2,3,9}_tabla.csv
```

**Regla dura del pipeline:** `analisis-enso/inputs/` son **copias congeladas**.
Ningún script del análisis lee las carpetas hermanas directamente; todo pasa por
`inputs/`, actualizado manualmente (ver `OPERACION_Y_ACTUALIZACION.md`, §5).

---

## 3. Fuentes de datos, ventana temporal y número de observaciones

| Panel / serie | Fuente | Frecuencia | Ventana temporal | N observaciones |
|---|---|---|---|---|
| **RONI** (índice de forzamiento) | CPC/NOAA (adoptado por CPC feb-2026) | Trimestre traslapado, alineado a mes central (`date_approx`) | 1950 → 2026 (historia completa conservada para construir rezagos) | Serie 1950–2026; **[pendiente]** conteo exacto de filas de `roni_tidy.csv` |
| **RONI eventos** | Derivado (criterio CPC: ≥5 trimestres traslapados) | Por evento | 1950–2026 | 47 eventos globales (24 El Niño / 23 La Niña). En la ventana 2003–2026 usada por sequía: **7 El Niño / 10 La Niña** |
| **IGAE primario** (desestacionalizado, base 2018=100) | INEGI, BIE — indicador `737226` | Mensual | 1993-01-01 → 2026-04-01 | **400** (ventana de solape con RONI verificada en el script, `assert n==400`) |
| **Sequía — panel estatal `sequia_panel_area_v2.csv`** | Monitor de Sequía CONAGUA/SMN (`MunicipiosSequia.xlsx`) + Marco Geoestadístico INEGI 2021 (áreas) | Mensual (colapsada desde quincenal a partir de 2014) | 2003-01 → 2026-06 | **9,024 filas** = 32 estados × 282 meses |
| **Sequía — serie nacional usada en LP/VAR** | Agregado nacional ponderado por área | Mensual | Solape con RONI: 2003-01 → 2026-04 | **280** en niveles; **279** en 1ª diferencia (2 meses NaN: 2003-08, 2004-02) |
| **Avance agrícola base `avance_panel.csv`** | Portal Avance de Siembras y Cosechas SIAP/SADER | Mensual (corte) | 2018-01 → último mes publicado (rezago ~3 m) | **12,800 filas** = 400 combos × 32 entidades |
| **Avance `avance_panel_v3.csv`** | + modalidad "Temporal + Riego" | Mensual | 2018-01 → 2026 | **19,200 filas** |
| **Avance `avance_panel_v4.csv`** | + des-acumulación (`_inc`) | Mensual | 2018-01 → 2026 | 19,200 filas (misma rejilla, columnas nuevas) |
| **Avance `avance_panel_OI.csv` / `_PV.csv`** (insumos del análisis) | Filtro "Temporal + Riego", partido por ciclo, + fila Nacional | Mensual | 2018-01 → 2026-04 | **3,300 filas c/u** = 33 series (32 estados + Nacional) × 100 meses |
| **Superficie — series nacionales de trabajo (post-transformación)** | Método B + `log1p` + STL sobre avance | Mensual | 2018-01/02 → 2026-04 | ~**99–100** por serie (ver §4 superficie) |
| **Clima (temp/precip)** `conagua-climate` | CONAGUA/SMN (PDF) | Mensual | **[pendiente]** (rango `YEAR_START`/`YEAR_END` hardcodeado en `common.py`) | **[pendiente]** — base auxiliar, **no consumida** por `analisis-enso` |

Ventanas efectivas por serie de superficie (de `outputs/superficie/irf_superficie/00_ventanas_por_serie.csv`):

| variable | ciclo | inicio | fin | n_obs |
|---|---|---|---|---|
| sup_sembrada_ha | OI | 2018-02-01 | 2026-04-01 | 99 |
| sup_cosechada_ha | OI | 2018-02-01 | 2026-04-01 | 99 |
| sup_siniestrada_ha | OI | 2018-01-01 | 2026-04-01 | 100 |
| sup_sembrada_ha | PV | 2018-01-01 | 2026-04-01 | 100 |
| sup_cosechada_ha | PV | 2018-01-01 | 2026-04-01 | 100 |
| sup_siniestrada_ha | PV | 2018-01-01 | 2026-04-01 | 100 |

**Notas de fuente relevantes:**
- El IGAE primario es el componente del IGAE con mayores revisiones (rezago en
  registros agropecuarios): la vintage descargada (jun-2026) muestra 104.99 para
  feb-2026 frente a 107.8 preliminar del boletín — revisión rutinaria, no error de ID.
- El panel de sequía tiene `area_cubierta_pct` = 100.000% en el 100% de las filas
  con dato (la ponderación real es por superficie estatal INEGI, no por esa columna).
- La superficie viene **acumulada dentro de cada ciclo con reset por temporada**
  (diente de sierra), no como flujo directo — de ahí la des-acumulación (`_inc`).

---

## 4. Métodos econométricos

### 4.1 Método principal — Proyecciones locales (Jordà 2005)

Para cada horizonte `h` se estima una regresión OLS separada de la variable de
respuesta en `t+h` contra el choque de RONI en `t` (más controles), en vez de un
único modelo multivariado.

**Por qué LP y no VAR como método principal** (del `README.md`):
- Un VAR lineal gaussiano **no puede producir respuesta asimétrica** El Niño /
  La Niña por construcción — y la asimetría es justamente lo que se busca.
- RONI se trata como **exógeno** (el océano no responde a la sequía mexicana en
  la escala relevante); LP no requiere modelar su dinámica propia.
- LP es más robusto a mala especificación dinámica: un error de forma en un
  horizonte no se propaga a los demás.

**Especificación común a todos los bloques:**
- **Choque:** RONI en **niveles**, contemporáneo (`x0 = RONI_t`). Nunca en log
  (tiene valores negativos: La Niña) ni diferenciado (es estacionario en niveles:
  ADF p=.0001, KPSS p=.10). El nivel es el estado físico relevante.
- **Errores estándar:** HAC / Newey-West con **`maxlags = h+1`** (crece con el
  horizonte), obligatorio en todas las regresiones LP.
- **Intervalos de confianza:** β ± 1.96·SE(HAC), al 95%.

| Bloque | Variable de respuesta | Rezagos de control `p` | Horizontes `h` | Controles adicionales |
|---|---|---|---|---|
| **IGAE** | V1: Δlog acumulado `log(igae_{t+h}) − log(igae_{t-1})`; V2: flujo `igae_{t+h} − igae_{t+h-1}` | **p = 4** (fijo) | **0…24** | 4 rezagos de RONI + 4 rezagos del control propio de la variante |
| **Sequía** | niveles (principal) y 1ª diferencia (robustez) de dsci / ext_D0mas / int_D2mas | **p = 3** principal; robustez **p = 2 y p = 9** | **0…18** | **dummy metodología post-2016 obligatoria**, fechada en `t+h` (no en `t`) + p rezagos de la serie + p rezagos de RONI |
| **Superficie** | `log1p` + STL (tendencia+residuo) de sembrada/cosechada/siniestrada × OI/PV | **p = 3** principal; robustez **p = 2 y p = 6** | **0…12** | p rezagos de la serie + p rezagos de RONI (pipeline homogéneo para las 6 series) |

**IRF asimétrica (El Niño vs La Niña) — misma familia LP.** Sobre `ext_D0mas` en
1ª diferencia, se particiona **solo el choque contemporáneo** en dos regresores,
`(D_niño_t · RONI_t)` y `(D_niña_t · RONI_t)`, en **una sola regresión conjunta**
por horizonte, con idénticos controles (dummy metodología, p=3, HAC maxlags=h+1),
h=0…18. Test de Wald por horizonte con **H₀: β_niño = β_niña** (igualdad de
pendiente marginal, no signo opuesto — decisión documentada en el script).

### 4.2 Método de corroboración — VAR

Usado **solo como corroboración, nunca como resultado principal**. Bandas de
confianza **asintóticas (Lütkepohl)**, no Monte Carlo (bug conocido de
`statsmodels` 0.14.6: las simulaciones MC colapsan por semilla idéntica).

| VAR | Sistema | Selección de orden | Orden usado | Nobs | Estabilidad / notas |
|---|---|---|---|---|---|
| **IGAE** | [RONI (niveles), Δlog(igae)]; Cholesky con RONI primero | AIC/BIC/HQIC/FPE reportados; BIC-min en p=5, AIC-min en p=11 | **VAR(11)** | 388 | Bandas asintóticas; comparación contra LP V1 |
| **Sequía `ext_D0mas`** | [RONI (niveles), Δ(ext_D0mas)]; dummy post-2016 **exógena** | BIC, cap duro p ≤ 6 | **VAR(2)** (BIC-min en p=2) | 273 | Corroboración parcial del hallazgo LP |
| **Superficie (mini-VAR)** | por serie, RONI + serie de trabajo | selección de orden por serie | **[ver `mini_var/01_seleccion_orden_*.csv`]** | **[por serie]** | aplana los picos de "cosechada" |

**Convención de comparación LP↔VAR en sequía:** como la serie de trabajo LP de
`ext_D0mas` es la 1ª diferencia (ya un flujo), el análogo a `β_h` de la LP es la
IRF-VAR **no acumulada** (respuesta período a período), no la acumulada.

### 4.3 Diagnóstico de estacionariedad (sequía nacional)

De `outputs/sequia/diagnostico/04_diagnostico_adf_kpss.csv` (n=280 nivel / 279 diff):

| medida | forma | ADF stat | ADF p | KPSS stat | KPSS p | veredicto |
|---|---|---|---|---|---|---|
| dsci | nivel | −4.744 | 0.0001 | 0.605 | 0.022 | zona gris de alta persistencia (conflicto ADF/KPSS) |
| dsci | 1ª dif. | −7.844 | 0.0 | 0.025 | 0.10 | coinciden: estacionaria |
| ext_D0mas | nivel | −5.083 | 0.0 | 0.648 | 0.018 | zona gris de alta persistencia |
| ext_D0mas | 1ª dif. | −8.662 | 0.0 | 0.030 | 0.10 | coinciden: estacionaria |
| int_D2mas | nivel | −4.694 | 0.0001 | 0.528 | 0.035 | zona gris de alta persistencia |
| int_D2mas | 1ª dif. | −7.875 | 0.0 | 0.022 | 0.10 | coinciden: estacionaria |

En niveles ADF rechaza raíz unitaria pero KPSS rechaza estacionariedad (alta
persistencia); la 1ª diferencia es inequívocamente estacionaria. El hallazgo
central de sequía vive en la **1ª diferencia**.

---

## 5. Resultados concretos por track

### 5.1 IGAE primario — efecto débil, negativo, transitorio (h≈3)

**Clasificación:** detectado, efecto pequeño. No es un hallazgo central.

**LP Variante 1 (Δlog acumulado)** — `outputs/igae/irf/01_irf_variante1_cumlog_tabla.csv`.
Único horizonte con IC95 que excluye 0 en el corto plazo:

| h | β | SE(HAC) | IC95 | n_obs | significativo |
|---|---|---|---|---|---|
| 1 | −0.0293 | 0.0156 | (−0.0599, 0.0012) | 394 | no (marginal) |
| 2 | −0.0269 | 0.0174 | (−0.0610, 0.0072) | 393 | no |
| **3** | **−0.0406** | 0.0176 | **(−0.0751, −0.0062)** | 392 | **sí, negativo** |
| 4 | −0.0300 | 0.0157 | (−0.0607, 0.0006) | 391 | no |
| 8 | −0.0318 | 0.0186 | (−0.0682, 0.0047) | 387 | no |

(Los horizontes largos con IC significativo —h=13 β=+0.051, h=23 β=−0.045— son
signos alternantes aislados, sin lectura económica; el propio script los marca
como aspereza de la curva.)

**Corroboración VAR(11), reescalada a 1 unidad de RONI** —
`outputs/igae/irf/robustez_var/08_var_irf_acumulada_reescalada_a_1unidad_tabla.csv`:

| h | β_VAR | IC95 asintótico |
|---|---|---|
| **3** | **−0.0472** | (−0.0838, −0.0106) — significativo |

LP y VAR casi empatan en h=3 (−0.041 vs −0.047), coincidiendo en signo y orden de
magnitud — de los pocos casos en todo el análisis donde ambos métodos concuerdan
en el mismo horizonte (tabla comparativa `10_tabla_comparativa_var_vs_lp.csv`).
Robusto también al chequeo con ΔRONI (`robustez_droni/`).

**Dirección/magnitud/horizonte/significancia:** negativo · pequeño (~−4% en el
nivel log acumulado por unidad de RONI) · h≈3 · significativo al 5% en h=3
(LP y VAR) · transitorio.

**Variante 2 (flujo)** — `03_irf_variante2_flowdiff_tabla.csv`: forma más ruidosa
(valle marcado en h=8, β=−4.31, IC (−7.84, −0.78), n=387), signo dominante
coherente con V1 pero R² bajos (~0.02–0.11).

### 5.2 Avance agrícola (superficie) — nulo / inconcluso

Clasificación por serie (`outputs/superficie/irf_superficie_v2/08_resumen_clasificacion.csv`):

| variable | ciclo | h sig. (p3) | sobreviven p2/p6 | precisión IC/sd | % meses cobertura baja | clasificación |
|---|---|---|---|---|---|---|
| sup_siniestrada_ha | OI | [2, 10] | [] | 3.37 | 12% | **inconcluso por dato insuficiente** |
| sup_siniestrada_ha | PV | [] | [] | 3.95 | 18% | **inconcluso por dato insuficiente** |
| sup_sembrada_ha | OI | [] | [] | 2.99 | 12% | **nulo con precisión razonable** |
| sup_sembrada_ha | PV | [] | [] | 2.44 | 18% | **nulo con precisión razonable** |
| sup_cosechada_ha | OI | [5] | [5] | 3.26 | 12% | detectado (pero implausible — ver abajo) |
| sup_cosechada_ha | PV | [9, 10] | [10] | 2.63 | 18% | detectado (pero implausible — ver abajo) |

- **Sembrada:** efecto **nulo con precisión razonable** (IC informativos, no solo
  "no significativo por falta de poder").
- **Siniestrada:** **inconcluso** — los picos observados (OI h=2, h=10) no
  sobreviven al cambio de número de rezagos `p`.
- **Cosechada:** **inconcluso pese a ser "significativo"** — caso de manual de qué
  NO hacer con un resultado significativo. Tres horizontes con IC95 que excluye 0
  en p3: **OI h=5 (β=−1.701)**, **PV h=9 (β=+2.703)** y **PV h=10 (β=−3.642)**. Al
  deshacer la transformación `log1p` (magnitud = `(exp(β)−1)×100`), equivalen a
  **OI h=5 ≈ −82%**, **PV h=9 ≈ +1,392%**, **PV h=10 ≈ −97%** de superficie
  cosechada por un choque de una sola unidad de RONI: económicamente imposibles.
  Sin vecinos coherentes en signo, y el mini-VAR de corroboración aplana los picos.
  Pasa el 1er filtro de credibilidad y muere en los otros tres (§7 filtros).

**Diagnóstico de transformación** (`04_diagnostico_adf_kpss.csv`): 4 de 6 series
COINCIDEN estacionarias; 2 en CONFLICTO (sembrada PV, cosechada PV) — la regla
global de mayoría define el tratamiento homogéneo de las 6.

### 5.3 Monitor de sequía — **el hallazgo** (ext_D0mas, 1ª diferencia, h=8)

Resumen de interpretación (`outputs/sequia/irf/resumen_interpretacion.csv`):

| medida | variante | h pico | β pico | signo | consistente física | h sig. (p3) | sobrevive robustez p |
|---|---|---|---|---|---|---|---|
| dsci | niveles | 14 | −61.11 | neg. | sí | [] | [] |
| dsci | diferencia | 18 | +26.41 | pos. | no | [16] | [] |
| ext_D0mas | niveles | 8 | −20.25 | neg. | sí | [8] | [] |
| **ext_D0mas** | **diferencia** | **8** | **−10.55** | **neg.** | **sí** | **[8]** | **[8]** |
| int_D2mas | niveles | 14 | −15.65 | neg. | sí | [] | [] |
| int_D2mas | diferencia | 13 | −4.19 | neg. | sí | [] | [] |

**El hallazgo:** `ext_D0mas` (% de área estatal en D0 o peor, ponderada por
superficie) **en primera diferencia, horizonte h=8**
(`irf_ext_D0mas_diferencia_p3_tabla.csv`):

> **β = −10.55, SE(HAC) = 4.21, IC95 (−18.81, −2.29), n = 258.**

- **Dirección:** negativa (más RONI → menos extensión de sequía), físicamente
  consistente.
- **Significancia:** IC95 excluye 0 en h=8; es el **único** horizonte que
  sobrevive el cambio de rezagos LP (p=2 y p=9 además de p=3).
- **Magnitud:** plausible — β=−10.55 equivale a **1.09 desviaciones estándar** del
  cambio mensual histórico de la serie (sd Δext_D0mas = 9.641).
- **Persistencia:** efecto **transitorio**; el acumulado ronda −12 en h=8 y vuelve
  a ~0 hacia h=12 (`figuras_finales/03_efecto_acumulado_ext_D0mas.png`).

**Corroboración parcial del VAR(2)** (`var/04_irf_no_acumulada_ext_D0mas_tabla.csv`,
`var/08_tabla_comparativa_h6_10.csv`): el VAR confirma la **dirección** (respuesta
negativa, punto más bajo en **h=2, β=−5.56**) pero **no reproduce el timing de
h=8** (en h=8 el VAR ya casi volvió a cero, **β=+0.35**). Interpretación del
proyecto: un VAR de orden bajo con eigenvalores reales decae monótonamente por
diseño y estructuralmente no puede generar una "joroba" tardía como la de h=8 —
que el VAR "no la vea" no es evidencia en contra del hallazgo LP.

Comparación LP↔VAR en h=6–10 (`08_tabla_comparativa_h6_10.csv`):

| h | β_LP | IC95 LP | β_VAR | IC95 VAR |
|---|---|---|---|---|
| 6 | +3.68 | (−5.29, 12.64) | −1.31 | (−5.80, 3.17) |
| 7 | +3.63 | (−6.67, 13.92) | −0.41 | (−4.82, 4.00) |
| **8** | **−10.55** | **(−18.81, −2.29)** | +0.35 | (−3.87, 4.56) |
| 9 | +3.04 | (−7.21, 13.30) | +0.94 | (−2.97, 4.84) |
| 10 | +2.95 | (−8.60, 14.50) | +1.35 | (−2.15, 4.84) |

**`dsci` e `int_D2mas`: nulos consistentes** en LP y VAR — el hallazgo vive
específicamente en la extensión (`ext_D0mas`), no en los otros dos índices.

### 5.4 Resultado central — asimetría El Niño ≠ La Niña (sobre ext_D0mas)

Estimada en `outputs/sequia/irf_asimetrica/`.

**Asimetría detectada.** El test de Wald rechaza la simetría (β_niño = β_niña) en
**13 de 19 horizontes** (`03_wald_por_horizonte.csv`), incluido **h=8 (p=0.0075)**.
Horizontes con p<0.05: h = 0,1,2,3,4,7,8,9,10,14,15,16,17.

**Estructura opuesta a la lectura descriptiva previa** (`04_magnitud_evento_tipico.csv`):

- **Por unidad de RONI, El Niño tiene la respuesta pico más grande:**
  |β|máx = **11.71 en h=8** (β_niño=−11.709) contra |β|máx = **7.31 en h=15**
  (β_niña=−7.309) de La Niña — razón ≈ **0.62×**.
- **El Niño invierte de signo dentro de su propio horizonte:** más sequía en
  h=0–3 (β_niño positivo: h=2 β=+6.32) y alivio en h=7–10 (β_niño negativo:
  h=8 β=−11.71) — firma de autocancelación.
- **La Niña es menor por unidad pero más monótona**, sobre episodios ~60% más largos.

**Reconciliación con el "2.5× descriptivo"** vía efecto por **evento completo**
(convolución IRF × duración típica, `05_efecto_evento_completo.csv`): la razón
|Niña|/|Niño| en **h=8 es 2.21×** (efecto_niño=−11.35, efecto_niña=+25.06). El
mecanismo: El Niño se resta parcialmente a sí mismo (cambia de signo dentro de su
duración); La Niña, monótona, se acumula sin cancelarse. Ambos hechos —pico por
unidad mayor en El Niño, efecto por evento mayor en La Niña— son la misma IRF vista
con y sin duración de episodio.

**Caveats obligatorios (van pegados al resultado):**
- **n efectivo = 7 episodios El Niño / 10 La Niña**, no 280 meses.
- Los p-valores del Wald **tratan el mes como unidad de inferencia** → optimistas
  por pseudo-replicación. Falta la versión con inferencia correcta.
- El efecto-por-evento es **cálculo de punto, sin bandas de error**, y sensible al
  horizonte: la razón |Niña|/|Niño| oscila entre ~0.05× y ~2.5× según el horizonte
  (ver `05_efecto_evento_completo.csv` completo — p. ej. h=12: 0.046×; h=16: 2.48×).

---

## 6. Decisiones metodológicas clave

1. **LP como método principal, VAR solo como corroboración** — porque el objeto de
   estudio (asimetría El Niño/La Niña) no puede presuponerse ausente, y un VAR
   lineal gaussiano lo haría por construcción.
2. **RONI siempre en niveles** (estacionario, con valores negativos, estado físico
   relevante), tratado como **exógeno** al sistema.
3. **HAC/Newey-West con maxlags = h+1** en toda regresión LP (absorbe la
   autocorrelación creciente con el horizonte).
4. **Dummy metodología post-2016 obligatoria** en toda regresión de sequía,
   **fechada en `t+h`** (el quiebre es un cambio en cómo se mide la variable
   dependiente, no en el choque).
5. **Ponderación de sequía por área municipal real** (geometría del shapefile
   INEGI en EPSG:6372), no por conteo de municipios; áreas recalculadas desde la
   geometría (el campo `AREA` del shapefile difiere hasta 15.6% en un caso).
6. **Des-acumulación honesta de superficie** (columnas `_inc`): huecos se dejan en
   NaN sin puentear; violaciones de monotonía del dato fuente se conservan como
   incrementos negativos reales. Agregación nacional por **Método B** (suma de
   incrementos des-acumulados), luego `log1p` + STL(period=12, robust).
7. **NaN ≠ 0** tanto en superficie (celda vacía = "sin actividad reportada") como
   en sequía (vacío en fecha publicada = "sin sequía"; vacío por no-publicación =
   NaN explícito).
8. **Bandas VAR asintóticas (Lütkepohl)**, nunca Monte Carlo (bug de semilla en
   statsmodels 0.14.6).
9. **Cuatro filtros de credibilidad** aplicados a todo hallazgo "significativo":
   (i) sobrevive a cambios de `p`; (ii) tiene vecinos coherentes en signo;
   (iii) magnitud plausible al traducir a unidades interpretables;
   (iv) corroboración de un método independiente. `ext_D0mas` los pasa los cuatro;
   `cosechada` pasa (i) y muere en (ii)–(iv).

---

## 7. Limitaciones y caveats

- **(a) Pseudo-replicación.** La unidad de inferencia relevante son los **episodios**
  (7 El Niño / 10 La Niña en 2003–2026), no los meses. Toda prueba que trate meses
  como unidad de muestra (incluidos los Wald de la asimetría) es **optimista**.
- **(b) Quiebre de CONAGUA 2016.** El criterio de etiquetado municipal cambió: desde
  2016 se asigna la intensidad **máxima** observada en cualquier punto del municipio
  sin umbral mínimo de cobertura (antes exigía ≥40% de superficie). Salto
  metodológico medido en un cuasi-experimento (frontera ene-2016): **~+12 puntos de
  DSCI**, unidireccional (el panel nunca subestima frente al dato oficial). Concentrado
  en 5 estados del norte (Coahuila +25.7 pp, Sonora +12.4, Chihuahua +10.5,
  Tamaulipas +10.1, Nuevo León +7.4 en D2+).
- **La "inversión" de la señal ENSO post-2016 no es estadísticamente defendible**
  una vez corregida la pseudo-replicación (t-tests a nivel episodio: ninguna de las
  6 comparaciones significativa). Era, en buena parte, ruido de muestra pequeña
  (post-2016 solo hay 2 episodios de El Niño, uno de ellos —2023-24— extremo).
- **(c/d) Superficie acumulada con reset + NaN ≠ 0** — ya incorporado en el pipeline,
  pero sigue siendo una trampa para quien toque los datos crudos.
- **(e) No abrir los CSV del proyecto en Excel** (reformatea fechas y las corrompe).
- **(f) `area_cubierta_pct` constante en 100.0** — no es bug; la ponderación real es
  por superficie estatal, no por esa columna.
- **(g) Bug statsmodels 0.14.6** — bandas Monte Carlo del VAR colapsan por semilla.
- **Techo de resolución de la fuente de sequía:** el archivo municipal descargable es
  una simplificación de los polígonos originales; ponderar por área no recupera la
  resolución sub-municipal que el archivo nunca tuvo. Validación de nivel apoyada en
  **un solo punto de control temporal** (15-abr-2026): **no se sabe si el sesgo es
  constante en el tiempo**.
- **Sesgo geográfico:** las 5 entidades con mayor sesgo coinciden con la región donde
  ENSO tiene su efecto climático más marcado (el norte) — cautela extra en resultados
  que dependan del nivel absoluto de sequía en esos estados.
- **Memoria hídrica (hipótesis, no resultado):** el efecto de un episodio parece
  depender del estado hídrico previo (El Niño 2023-24 cayó sobre el suelo exhausto
  por la triple Niña 2020-23 de 34 meses). Correlaciones marginales (El Niño Pearson
  r=0.796 p=0.058, n=6; La Niña Spearman ρ=0.648 p=0.043, n=10). **No distingue
  inercia de interacción condicional** — pendiente controlar por persistencia base.
- **Cobertura de superficie:** solo 2018→presente, solo superficie (no producción ni
  rendimiento — esos vienen del cierre anual del SIAP, no cubierto), solo ciclos
  OI/PV, nivel entidad (no DDR ni municipio).
- **Gaps de reproducibilidad:** `avance_panel_v2…v4/OI/PV`, `sequia_panel_area_v2` y
  toda la investigación de la §6 del monitor de sequía se construyeron **ad-hoc, sin
  script versionado**; no se regeneran con un solo comando.

---

## 8. Trabajo pendiente / futuro

**Siguiente paso obligado** (ya contemplado en el plan original, no cambia el alcance):

1. **Estudio de eventos con inferencia por permutación a nivel episodio.** Es lo que
   le pone inferencia estadística correcta a toda la sección de asimetría. Mientras
   no se corra, la asimetría es una descripción robusta con soporte descriptivo
   fuerte, **no una prueba de hipótesis con la unidad de muestra correcta**.

**Pasos posteriores, en orden:**

2. Replicar el ejercicio de asimetría El Niño/La Niña en **IGAE**.
3. Descomponer el **canal completo RONI → sequía → IGAE**.
4. Bajar al **panel estatal**: la señal regional (patrón geográfico estacional que
   produce la inversión de signo de El Niño) probablemente vive ahí y se pierde al
   agregar a nivel nacional.

**Otros pendientes documentados:**

- Controlar la memoria hídrica por persistencia base (comparar la pendiente de El
  Niño contra periodos Neutral con estado inicial similar) para separar inercia de
  interacción condicional con ENSO.
- Solicitar a CONAGUA (`ventanillaunica.smn@conagua.gob.mx`) los **polígonos
  originales de sequía** o la serie histórica estatal consolidada, que resolverían
  de raíz el techo de resolución de la fuente.
- Formalizar en scripts versionados los pasos ad-hoc (construcción de
  `_v2/OI/PV`, análisis de la §6 del monitor de sequía).
- Ampliar la validación del sesgo de sequía a más de un punto de control temporal.

---

## 9. Contexto operativo

- **Actualización mensual** (dos doble-clics): `ACTUALIZAR_DATOS.bat` (corre las 5
  bases con principio "fallar ruidoso y seguir") → `GENERAR_DASHBOARD.bat` →
  abrir `dashboard_enso.html` (funciona offline; botones de descarga CSV por serie).
- **`analisis-enso/inputs/` no se actualiza automáticamente** — es una decisión
  humana deliberada copiar los paneles frescos (ver `OPERACION_Y_ACTUALIZACION.md` §5).
- Los análisis se razonaron en conversación con Claude y se ejecutaron vía Claude
  Code; el detalle exacto de cada corrida vive en `analisis-enso/scripts/` y sus
  salidas en `outputs/`.
- **Última corrida de actualización registrada:** 2026-07-16
  (`automatizacion/reportes/`), con el incidente de cuelgue de xajax del scraper
  SADER al cambiar de año, **mitigado** (pausas + timeouts) pero con causa raíz no
  confirmada.
```
