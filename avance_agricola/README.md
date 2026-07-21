# avance_agricola

Scraper + parser del portal **Avance de Siembras y Cosechas** de SIAP/SADER
(<https://nube.agricultura.gob.mx/avance_agricola/>), que publica superficie
sembrada/cosechada/siniestrada a nivel mensual por entidad federativa, ciclo y
modalidad de riego.

## 1. Fuente y qué se descarga

El portal es una app vieja construida con **xajax**: los filtros (año, mes,
ciclo, modalidad, entidad, cultivo) no viajan por URL — cada cambio de menú
dispara un POST asíncrono que el servidor guarda en la sesión, y la descarga
(`Clases/reporte.php`) simplemente lee esa sesión, sin parámetros propios. Por
eso el scraping se hace con Playwright (simulando la interacción real en el
navegador) y no con requests directos.

Para cada combinación se descarga con **entidad = "Nacional"**, que trae **las
32 entidades federativas como filas de una sola tabla** — se confirmó que
esto es equivalente (mismos valores exactos) a pedir cada entidad una por una,
así que evita 32× las peticiones al servidor. El cultivo se deja fijo en
"Resumen cultivos" (el total, sin desglosar por cultivo).

El barrido cubre:

- **Año/mes**: desde 2018-01 hasta el último mes publicado (hay un rezago de
  ~3 meses respecto al mes en curso).
- **Ciclo**: Otoño-Invierno (OI) y Primavera-Verano (PV). No se descarga
  Perennes ni las opciones agregadas ("Año Agrícola", "Cíclicos-Perennes").
- **Modalidad**: Riego y Temporal. No se descarga la opción agregada
  "Riego + Temporal".

Esto da 4 combinaciones por mes (2 ciclos × 2 modalidades) × ~100 meses ≈ 400
archivos.

## 2. Scripts

### `scraper.py`

Abre el portal con Playwright, selecciona año/mes/ciclo/modalidad para cada
combinación y descarga el reporte, guardándolo intacto en `data/raw/` con
nombre parseable:

```
data/raw/YYYY-MM_Nacional_{OI|PV}_{Riego|Temporal}.xls
```

Puntos importantes de robustez:

- **Sincronización real, no solo `networkidle`**: xajax parece encolar sus
  peticiones, así que "red quieta" a veces se cumplía en un hueco entre
  peticiones encoladas, antes de que la respuesta real llegara. El scraper
  espera la respuesta xajax con el nombre de función específico que cada
  `<select>` dispara (ej. `llenaMes`, `llenaCultivo`), no una señal genérica.
- Hay un overlay de carga (`blockUI`) que a veces se queda pegado por un bug
  del propio sitio (`stopLoad()` depende de un evento de jQuery que xajax no
  siempre dispara); el scraper lo detecta y lo fuerza a cerrar.
- **Reanudable**: si un archivo ya existe en `data/raw/`, se salta sin volver
  a tocar el servidor. Reintentos con backoff ante fallos, y los combos que
  fallan tras agotar reintentos quedan listados en
  `data/raw/failed_combos.csv` (no detienen la corrida completa).
- Log completo en `data/raw/scraper.log`.
- Uso: `python scraper.py` (agrega `--headless` para correr sin ventana,
  `--year YYYY` para restringir a un año, `--limit N` para pruebas).

El archivo descargado tiene extensión `.xls` pero es **HTML disfrazado**
(`<table>` real, no formato binario de Excel), con nombre de descarga fijo del
lado del servidor — por eso el scraper lo renombra al guardar.

### `parser.py`

Convierte `data/raw/*.xls` en el panel tidy `data/processed/avance_panel.csv`.
No modifica nada en `data/raw/`. Por archivo:

1. Extrae todos los bloques `"Año agrícola: XXXX"` presentes (pueden ser 1 o
   2, ver sección 4) junto con su tabla de 32 entidades + fila Total.
2. Se queda con el bloque de **año agrícola máximo** (regla explicada abajo).
3. Limpia los números (quita coma de miles, castea a float).
4. Valida: suma las entidades del bloque elegido y la compara contra la fila
   Total del propio archivo (tolerancia ±1 ha). Si no cuadra, o si la
   estructura del archivo es rara (sin tabla, sin fila Total, etc.), lo
   registra en `data/processed/parse_warnings.csv` — hoy está vacío, todos los
   archivos validaron correctamente.
5. Materializa el panel como **rejilla completa**: para cada combinación
   fecha_corte × ciclo × modalidad siempre hay 32 filas (una por entidad),
   aunque esa entidad no haya tenido fila en el archivo original — ver
   sección 3 para la distinción NaN vs 0.

Uso: `python parser.py`.

## 3. Esquema de `data/processed/avance_panel.csv`

Una fila por `fecha_corte × ciclo × modalidad × entidad` (12,800 filas =
400 combos × 32 entidades):

| Columna | Descripción |
|---|---|
| `fecha_corte` | Fecha de corte del reporte, `YYYY-MM-01`, tomada del nombre del archivo (mes/año calendario en que se generó el reporte, **no** el año agrícola). |
| `anio_agricola` | El año agrícola elegido para ese archivo (ver regla en sección 4). |
| `ciclo` | `OI` (Otoño-Invierno) o `PV` (Primavera-Verano). |
| `modalidad` | `Riego` o `Temporal`. |
| `entidad` | Una de las 32 entidades federativas (sin "Nacional"). |
| `sup_sembrada_ha` | Superficie sembrada, hectáreas. |
| `sup_cosechada_ha` | Superficie cosechada, hectáreas. |
| `sup_siniestrada_ha` | Superficie siniestrada, hectáreas. |
| `n_bloques` | Cuántos bloques "Año agrícola" traía el archivo origen (1 o 2). Propiedad del archivo/combo, no de la entidad. |

**Distinción clave: `NaN` vs `0`.** El portal omite de la tabla las
entidades sin actividad reportada en esa combinación ciclo × modalidad (por
ejemplo, Otoño-Invierno + Temporal casi no aplica en la mayoría de los
estados, por ser un ciclo predominantemente de riego). Esas entidades quedan
con las tres columnas de superficie en **`NaN`** ("sin actividad reportada").
Una entidad con **`0`** en `sup_siniestrada_ha` sí tenía fila en el archivo
original — sembró y/o cosechó, simplemente no tuvo siniestro. Nunca se deben
tratar como lo mismo.

El detalle de qué entidades están ausentes por combo (y cuántas) vive en
`data/processed/cobertura_entidades.csv`, separado de los warnings de
validación porque no es una anomalía sino un patrón esperado del origen.

## 4. Regla de año agrícola (añada)

Un mismo archivo puede traer **1 o 2 bloques** "Año agrícola: XXXX", porque el
ciclo agrícola real no coincide con el año calendario del reporte:

- **OI, enero–marzo**: 2 bloques (año actual + el anterior, que todavía se
  está cosechando).
- **OI, abril–septiembre**: 1 bloque.
- **OI, octubre–diciembre**: 2 bloques, pero el **primario es el año
  siguiente** (el nuevo ciclo OI ya empezó a sembrarse y se le llama con el
  año que viene).
- **PV, enero–febrero (aprox.)**: 1 bloque, del año **anterior** (el ciclo PV
  del año en curso todavía no arranca).
- **PV, mes de transición**: 2 bloques.
- **PV, resto del año**: 1 bloque.

Regla aplicada: de todos los años agrícolas presentes en el archivo, se toma
el **máximo**. No hay reglas por mes hardcodeadas — el parser simplemente lee
los bloques que el archivo realmente trae y se queda con el más reciente. Esto
resuelve los cinco casos de arriba de forma consistente, incluyendo el caso
Oct-Dic donde el año agrícola "primario" es mayor al año calendario del
archivo.

## 5. Post-procesamiento: de `avance_panel.csv` a los insumos finales

`avance_panel.csv` (la salida de `parser.py`, sección 3) es el punto de
partida crudo. A partir de ahí, sin tocar `data/raw/` ni volver a scrapear
nada, se construyeron cuatro archivos adicionales en `data/processed/`, cada
uno agregando algo sobre el anterior. No hay un script único que los genere
(se construyeron de forma incremental); lo que sigue documenta qué hace cada
paso y por qué, para poder reproducirlo.

### 5.1 `avance_panel_v2.csv` — claves INEGI y fecha ISO

Mismos datos exactos que `avance_panel.csv` (verificado celda por celda),
más dos columnas:

| Columna añadida | Descripción |
|---|---|
| `cve_ent` | Clave de entidad estilo INEGI (1-32), para cruzar con catálogos oficiales por clave en vez de por nombre. |
| `entidad_nombre` | Nombre del estado (redundante con `entidad`, viene de la fuente de `cve_ent`). |

`fecha_corte` es ISO `YYYY-MM-DD` en ambos archivos — es el formato nativo
de `parser.py` (línea 67: `fecha_corte = f"{year}-{month}-01"`), no algo que
v2 agregue. Si alguna vez se observa `avance_panel.csv` o `_v2.csv` en
`DD/MM/YYYY`, **no es el diseño**, es el mismo síntoma de Excel descrito abajo.

**Cuidado al editar estos archivos en Excel**: si se abren y se guardan desde
Excel, el programa reformatea la columna de fecha a `DD/MM/YYYY`
silenciosamente (ya pasó, con ambos archivos). La diferencia entre los dos:
- `avance_panel.csv` **se autocura solo** con volver a correr `python parser.py`
  (se regenera entero desde `data/raw/`, nunca se edita a mano).
- `avance_panel_v2.csv` (y v3/v4/OI/PV) **no se autocuran** — no hay script que
  los regenere (sección 5), así que si se corrompen hay que convertir a mano:
  `pd.to_datetime(..., dayfirst=True).dt.strftime('%Y-%m-%d')` y reordenar
  cronológicamente (el orden por string `DD/MM/YYYY` no es orden cronológico).

### 5.2 `avance_panel_v3.csv` — modalidad total (Riego + Temporal)

Cada estado aparece hasta 4 veces por mes porque `ciclo` (OI/PV) y
`modalidad` (Riego/Temporal) son dimensiones independientes del reporte
fuente. Este archivo añade una tercera modalidad, `"Temporal + Riego"`, que
suma Riego + Temporal por `entidad × fecha_corte × ciclo`:

- Si una entidad tiene NaN en una modalidad pero dato en la otra, el NaN se
  trata como 0 (contribución nula), **no** como dato faltante que invalide
  la suma.
- Si tiene NaN en **ambas** modalidades (sin actividad reportada en
  ninguna), el total queda en NaN — no se inventa un 0.

Esto agrega 6,400 filas nuevas (32 entidades × 200 combos fecha×ciclo) a
las 12,800 originales → **19,200 filas totales**. Las filas de Riego y
Temporal quedan intactas, sin modificar.

### 5.3 `avance_panel_v4.csv` — des-acumulación honesta (columnas `_inc`)

`sup_sembrada_ha`, `sup_cosechada_ha` y `sup_siniestrada_ha` son **avances
acumulados dentro de cada año agrícola**, no un flujo mensual: crecen mes a
mes y se resetean al empezar la temporada siguiente (diente de sierra;
octubre para OI, marzo para PV — ver sección 4). Para poder trabajar con
esto como serie de tiempo (ej. para funciones impulso-respuesta) hace falta
el incremento mes a mes, no el nivel acumulado.

Este archivo añade `sup_sembrada_ha_inc`, `sup_cosechada_ha_inc` y
`sup_siniestrada_ha_inc`, calculados agrupando por
`entidad × ciclo × modalidad × anio_agricola` y diferenciando dentro de
cada grupo, con estas reglas (deliberadamente conservadoras):

- El primer mes de cada temporada usa el valor crudo tal cual (no se resta
  contra el cierre de la temporada anterior).
- Un hueco de dato a mitad de temporada se deja en **NaN**, sin puentear —
  no se adivina cómo se repartió el crecimiento alrededor del mes faltante.
  Verificado: de 1,824 combinaciones entidad×ciclo×modalidad×año agrícola,
  1,156 no tienen ningún hueco y su acumulado se reconstruye exacto sumando
  los incrementos; las 564 restantes sí tienen algún hueco, y por diseño no
  se puede reconstruir el nivel exacto después de ese punto — es el costo
  esperado de no inventar datos, no un error.
- Las violaciones de monotonía del dato fuente (13 casos en total, valores
  crudos que bajan de un mes a otro por revisión de SIAP) se dejan como
  incrementos negativos reales, sin forzarlos a 0.

### 5.4 `avance_panel_OI.csv` / `avance_panel_PV.csv` — panel final por ciclo

Los insumos que consume el análisis de IRF (proyecto hermano
`analisis-enso`, Fase 2.d). Construidos filtrando `avance_panel_v4.csv` a
la modalidad `"Temporal + Riego"` únicamente, partidos en dos archivos por
`ciclo` (OI y PV), y con una fila adicional `entidad = "Nacional"` por cada
`fecha_corte`: la suma exacta de las 32 entidades (verificada,
diferencia ~10⁻¹⁰), con sus propios incrementos `_inc` recalculados de
forma independiente sobre la serie nacional ya sumada (no como suma de los
incrementos de cada estado, para no arrastrar de forma confusa los huecos
de cada uno). 33 series (32 estados + Nacional) × 100 meses cada archivo,
3,300 filas.

## 6. Limitaciones conocidas

- **Solo superficie** (sembrada, cosechada, siniestrada). El portal *no*
  expone en este reporte mensual producción (toneladas) ni rendimiento
  (ton/ha) — esos datos vienen del **cierre anual** del SIAP, que es una
  fuente/reporte distinto y no está cubierto por este scraper.
- **Cobertura**: 2018-01 en adelante (no hay datos anteriores en el portal
  para este reporte), hasta el último mes publicado al momento de correr
  `scraper.py` (con rezago de ~3 meses respecto al mes en curso).
- **Ciclos**: solo OI y PV. El portal también ofrece "Perennes",
  "Año Agrícola (OI+PV)" y "Cíclicos-Perennes", pero no se descargan.
- **Modalidad**: solo Riego y Temporal por separado. No se descarga la
  modalidad agregada "Riego + Temporal".
- **Nivel entidad federativa**: no se navegó el desglose por Distrito de
  Desarrollo Rural (DDR) ni Municipio, aunque el portal lo permite.
- Los datos de meses recientes pueden revisarse por SIAP después de
  publicados (son "avances", no cifras cerradas) — este panel es una
  fotografía tomada el día que se corrió `scraper.py`, no se actualiza sola.
  
