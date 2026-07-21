# Operación y actualización — Proyecto ENSO

Este documento explica cómo mantener las 5 bases de datos del proyecto al
día, mes a mes, sin necesidad de conocer el detalle interno de cada una.

## 0. Flujo mensual (uso normal — empieza aquí)

Para el uso rutinario **no hace falta terminal ni VS Code**. Dos doble clics,
en este orden, ambos en la raíz de `Proyecto ENSO/`:

1. **`ACTUALIZAR_DATOS.bat`** — corre las 5 bases en secuencia. Se abre una
   ventana negra que muestra el progreso; al terminar, pide una tecla para
   cerrarse (así da tiempo a leer si algo falló). Tarda varios minutos
   (el scraper de `avance_agricola` es el que más tarda).
2. **`GENERAR_DASHBOARD.bat`** — reconstruye `dashboard_enso.html` con los
   datos que acaba de dejar el paso 1. Es rápido (segundos).
3. Abrir **`dashboard_enso.html`** (doble clic, se abre en el navegador). Cada
   sección con datos tiene un botón "⬇ Descargar serie (CSV)" que exporta esa
   serie completa (no solo lo que se ve en la gráfica) — funciona sin internet
   y sin el proyecto a la mano, así que el HTML se puede reenviar por correo y
   quien lo reciba puede bajar los CSV igual.

Eso es todo. Lo que sigue en este documento es para cuando algo falla, para
entender qué hace cada paso, o para quien vaya a tocar los scripts.

## 1. Qué es `actualizar_todo.py`

Un actualizador maestro que vive en `automatizacion/` y corre en secuencia
los pipelines de las 5 bases (`enso-database`, `conagua-climate`,
`avance_agricola`, `monitor_sequia`, `igae_primario`) y produce un reporte de
frescura. `ACTUALIZAR_DATOS.bat` (en la raíz) es el atajo de doble clic que
lo invoca.

**Principio de diseño: fallar ruidoso y seguir.** Si una base falla (error de
red, sitio caído, cambio de formato en la fuente), el script registra el
error completo y **sigue con las demás** — nunca se detiene todo por una base
rota. Si falta un requisito de entorno (un paquete, un token), esa base se
marca `SALTADA` y tampoco detiene la corrida.

## 2. Cómo correrlo

**Uso normal:** doble clic en `ACTUALIZAR_DATOS.bat` (raíz del proyecto).

**Desde terminal** (equivalente, para depurar):

```
python automatizacion\actualizar_todo.py
```

Se puede correr desde cualquier carpeta — el script resuelve la raíz del
proyecto como `Path(__file__).resolve().parent.parent` (la carpeta que
contiene a `automatizacion/`), no depende del directorio de trabajo actual.
Pensado para una vez al mes. Al terminar, revisar:

- **`automatizacion/reportes/reporte_actualizacion_YYYY-MM-DD.txt`** — tabla
  resumen: base, estado (OK/FALLÓ/SALTADA), última fecha de dato disponible,
  filas antes → después, warnings de validación. Esto es lo que hay que leer
  primero.
- **`automatizacion/reportes/log_detalle_YYYY-MM-DD.txt`** — el
  stdout/stderr/traceback completo de cada base, para diagnosticar cualquier
  `FALLÓ`.
- **`automatizacion/estado_actualizacion.json`** — conteo de filas de la
  corrida anterior por archivo, para poder detectar si un panel se encogió
  respecto al mes pasado (nunca debería pasar).

## 3. Qué hace cada base

| Base | Pasos | Salida principal |
|---|---|---|
| `enso-database` | `scripts/run_all.py` (download → process → events, ya orquestado) | `output/{oni,roni}_tidy.csv`, `output/{oni,roni}_events.csv` |
| `conagua-climate` | `scripts/run_all.py` (download → process → events; **correr con cwd en `scripts/`**) | `output/{tmed,prec}_tidy.csv` |
| `avance_agricola` | `scraper.py --headless` luego `parser.py` | `data/processed/avance_panel.csv` |
| `monitor_sequia` | `scripts/download_conagua.py` luego `scripts/parser_area.py` | `data/processed/sequia_panel_area.csv` |
| `igae_primario` | `descarga_igae.py` (**correr con cwd en `igae_primario/`, su propia carpeta** — `load_dotenv()` busca `.env` hacia arriba desde el cwd, nunca hacia abajo, y el `.env` vive ahí mismo) | `data/processed/igae_primario.csv` |

Ninguno de los 5 pipelines tiene detección propia de "hasta qué fecha ya
tengo dato" — todos vuelven a pedir la serie completa y sobreescriben. El
propio `actualizar_todo.py` es el que compara filas antes/después para
avisar si algo se encogió.

## 4. Huecos conocidos (pasos manuales, no automatizados)

- **`avance_agricola`**: `avance_panel_v2.csv` hasta `avance_panel_v4.csv`, y
  `avance_panel_OI.csv`/`avance_panel_PV.csv` (los que realmente consume
  `analisis-enso`) **no tienen script propio** — se construyeron de forma
  incremental/ad-hoc. `actualizar_todo.py` solo regenera `avance_panel.csv`
  base. Ver `avance_agricola/README.md`, sección 5, para la lógica exacta que
  habría que formalizar en un script si se quiere automatizar esto.
- **`monitor_sequia`**: `sequia_panel_area_v2.csv` (con `cve_ent`/
  `entidad_nombre` canónicos, el que consume `analisis-enso` y
  `generar_dashboard.py`) **no tiene script** — es un cruce ad-hoc contra
  `catalogo_cve_ent_canonico.csv`, no versionado. `actualizar_todo.py` solo
  regenera `sequia_panel_area.csv` (sin claves canónicas). Ver
  `monitor_sequia/README.md`, sección 9.
- **`conagua-climate`**: el rango de años (`YEAR_START`/`YEAR_END`) está
  hardcodeado en `scripts/common.py` — hay que actualizarlo a mano cuando el
  año en curso ya no quede cubierto.
- **`monitor_sequia`**: el shapefile estático
  (`data/validacion_externa/geo_raw/mun22gw_c/`, ~44 MB, mirror de CONABIO)
  no se descarga por ningún script — es un prerequisito estático que ya está
  en el repo. Si se pierde, hay que volver a bajarlo manualmente.

## 4bis. SADER — cuelgue de xajax al cambiar de año (mitigado, no causa raíz confirmada)

**Síntoma** (2026-07-16, reproducible dos corridas seguidas): `scraper.py`
procesaba 2018-2019 sin problema y se colgaba esperando la respuesta xajax de
`llenaMes` al seleccionar el siguiente año (2020 la primera vez, 2021 tras el
primer intento de arreglo) — `playwright._impl._errors.TimeoutError: timeout
esperando respuestas xajax`. Traceback completo en
`automatizacion/reportes/log_detalle_2026-07-16.txt`.

**Hipótesis probadas:**
1. Rate-limiting o degradación del sitio tras selects consecutivos sin pausa
   — se agregó una pausa cortés de 3-5s entre cada cambio de año
   (`YEAR_CHANGE_DELAY` en `scraper.py`). Resultado: ayudó pero no lo resolvió
   solo — el cuelgue se movió de 2020 a 2021, un año más adelante.
2. Timeout insuficiente para ese select específico bajo carga — se dobló el
   timeout (a 40s) y se agregó una pausa de reintento de 10s (en vez de los
   1.5s genéricos de `select_and_wait`) **solo para el select de año**, sin
   tocar el comportamiento de los demás selects (mes, ciclo, entidad).
   Resultado: corrida completa 2018-2026 sin fallos, 4 archivos nuevos
   (2026-05) descargados limpio.

**Estado:** mitigado con ambos cambios combinados, verificado con una corrida
íntegra exitosa. **No se confirmó la causa raíz** (no se descartó
formalmente si era rate-limiting del lado del servidor, latencia de red
puntual, o algo del propio sitio) — si el cuelgue reaparece en el futuro, no
asumir que estos parámetros ya lo resuelven para siempre; revisar
`data/raw/scraper.log` de esa corrida antes de tocar de nuevo los timeouts.

**Los paneles existentes nunca estuvieron en riesgo**: `avance_panel.csv`
(hasta esa fecha) se mantuvo íntegro durante todo este proceso — el scraper
solo agrega archivos nuevos a `data/raw/`, nunca toca ni borra los ya
descargados, y un cuelgue a mitad de corrida simplemente deja pendiente lo
que faltaba (recuperable en la siguiente corrida, `scraper.py` es reanudable
por diseño).

## 5. Actualizar los insumos de `analisis-enso`

**`analisis-enso/inputs/` son copias congeladas — `actualizar_todo.py` nunca
las toca.** Actualizar el análisis con datos frescos es una decisión humana
deliberada. Para hacerlo, copiar manualmente:

| Origen | Destino |
|---|---|
| `enso-database/output/roni_tidy.csv` | `analisis-enso/inputs/roni_tidy.csv` |
| `enso-database/output/roni_events.csv` | `analisis-enso/inputs/roni_events.csv` |
| `igae_primario/data/processed/igae_primario.csv` | `analisis-enso/inputs/igae_primario.csv` |
| `monitor_sequia/data/processed/sequia_panel_area_v2.csv` | `analisis-enso/inputs/sequia_panel_area_v2.csv` |
| `avance_agricola/data/processed/avance_panel_OI.csv` | `analisis-enso/inputs/avance_panel_OI.csv` |
| `avance_agricola/data/processed/avance_panel_PV.csv` | `analisis-enso/inputs/avance_panel_PV.csv` |

Los últimos 3 dependen de pasos manuales no scripteados (sección 4) — antes
de copiarlos, confirmar que de verdad se regeneraron con datos nuevos.

## 6. Requisitos de entorno por base

| Base | Paquete(s) especiales | Otro requisito |
|---|---|---|
| `enso-database` | ninguno especial | internet (CPC/NOAA, sin auth) |
| `conagua-climate` | `pdfplumber` | internet (CONAGUA/SMN, sin auth) |
| `avance_agricola` | `playwright` + binario de Chromium instalado (`playwright install chromium`) | internet (portal SIAP/SADER) |
| `monitor_sequia` | `geopandas` + `shapely` + `pyproj` + `openpyxl` | internet (CONAGUA/SMN) + shapefile estático ya extraído |
| `igae_primario` | `INEGIpy` + `python-dotenv` | `INEGI_TOKEN` en `igae_primario/.env`, internet (API BIE del INEGI) |

`actualizar_todo.py` chequea todo esto al inicio (Paso 0) y marca `SALTADA`
la base que le falte algo, con el motivo exacto — nunca truena a la mitad
por un import faltante.

## 7. Estructura de la raíz

```
Proyecto ENSO/
├── ACTUALIZAR_DATOS.bat          <- doble clic 1: actualiza las 5 bases
├── GENERAR_DASHBOARD.bat         <- doble clic 2: regenera el dashboard
├── dashboard_enso.html           <- doble clic 3: abrir en el navegador
├── OPERACION_Y_ACTUALIZACION.md  <- este documento
├── automatizacion/
│   ├── actualizar_todo.py        <- orquestador de las 5 bases
│   ├── generar_dashboard.py      <- construye dashboard_enso.html (lee, no descarga)
│   ├── estado_actualizacion.json <- memoria de filas de la corrida anterior
│   └── reportes/                 <- reporte_actualizacion_*.txt, log_detalle_*.txt
├── .vscode/                      <- configuración del workspace
├── enso-database/
├── conagua-climate/
├── avance_agricola/
├── monitor_sequia/
├── igae_primario/
├── analisis-enso/
└── figuras/
```

Los dos `.bat` son "inteligentes" para poder copiarse a otra computadora sin
editar nada (ver `INSTALAR_EN_OTRA_COMPUTADORA.md`): primero intentan
`python` del PATH (`where python`) — así es como deben resolverse en una
instalación nueva de Python 3.12 desde Microsoft Store — y si eso falla,
caen a una ruta completa de respaldo
(`C:\Users\msfcl\AppData\Local\Microsoft\WindowsApps\python3.12.exe`) que
solo existe en esta máquina; en cualquier otra, esa ruta de respaldo
simplemente no existe y se ignora sin romper nada. Ambos `.bat` corren el
script correspondiente dentro de `automatizacion/`. A su vez, ambos scripts
de Python resuelven la raíz del proyecto como
`Path(__file__).resolve().parent.parent` — funcionan sin importar desde qué
carpeta se invoquen, y seguirían funcionando si `automatizacion/` se
renombra o se mueve un nivel, siempre que conserve a la raíz como su padre
directo.
