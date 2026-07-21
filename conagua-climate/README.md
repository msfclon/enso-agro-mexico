# conagua-climate

Descarga y procesa los reportes históricos de **temperatura media mensual** y
**precipitación mensual por entidad federativa** publicados por CONAGUA/SMN
(1985–2026), y calcula una línea base histórica ("condiciones normales") por
estado y mes, pensada como referencia para comparar contra periodos ENSO
(El Niño / La Niña).

## Fuente de datos

PDFs anuales publicados por el Servicio Meteorológico Nacional, uno por
variable y año:

```
https://smn.conagua.gob.mx/tools/DATA/Climatología/Pronóstico climático/Temperatura y Lluvia/TMED/{AÑO}.pdf
https://smn.conagua.gob.mx/tools/DATA/Climatología/Pronóstico climático/Temperatura y Lluvia/PREC/{AÑO}.pdf
```

Cada PDF contiene una tabla con una fila por entidad federativa más la fila
"Nacional" (México tiene 32 entidades —31 estados + Ciudad de México—, por lo
que la tabla real trae 33 filas) por 14 columnas (Estado, Ene..Dic, Anual).
TMED trae valores en °C a un decimal; PREC trae valores en mm. Las celdas
vacías indican meses sin dato todavía (normalmente solo en el año en curso).

Ambas variables comparten exactamente la misma estructura de tabla y de
pipeline; el proyecto las trata de forma genérica a través de
`common.VARIABLES` (ver [Estructura del proyecto](#estructura-del-proyecto)).

> **Nota sobre la URL:** el path contiene acentos y espacios ("Climatología",
> "Pronóstico climático"). Se codifica únicamente el path con
> `urllib.parse.quote(path, safe="/")`, dejando el dominio
> `https://smn.conagua.gob.mx` sin tocar. Si se codifica la URL completa (o no
> se codifica el path), la descarga de los primeros años suele fallar.

## Estructura del proyecto

```
conagua-climate/
├── data/
│   └── raw/               PDFs de temperatura, uno por año (1985.pdf ... 2026.pdf)
│       └── prec/          PDFs de precipitación, uno por año (1985.pdf ... 2026.pdf)
├── scripts/
│   ├── common.py           Configuración y utilidades compartidas (rutas, URL, VARIABLES, logger)
│   ├── download.py         Paso 1: descarga los PDFs de todas las variables
│   ├── process.py          Paso 2: extrae las tablas y genera el CSV tidy de cada variable
│   ├── events.py           Paso 3: calcula el promedio histórico por estado/mes de cada variable
│   ├── run_all.py          Orquestador: corre los 3 pasos en orden para todas las variables
│   └── decompose.py        Descomposición STL de cada serie nacional (independiente del pipeline)
├── output/
│   ├── tmed_tidy.csv                         Temperatura consolidada en formato largo
│   ├── tmed_historico.csv                    Línea base histórica de temperatura (por estado y mes)
│   ├── tmed_promedio_desestacionalizado.csv  Descomposición STL de temperatura
│   ├── temperatura_nacional_stl.png          Gráfica de la descomposición STL de temperatura
│   ├── prec_tidy.csv                         Precipitación consolidada en formato largo
│   ├── prec_historico.csv                    Línea base histórica de precipitación (por estado y mes)
│   ├── prec_promedio_desestacionalizado.csv  Descomposición STL de precipitación
│   └── precipitacion_nacional_stl.png        Gráfica de la descomposición STL de precipitación
├── logs/                   Logs de cada paso (download.log, process.log, events.log, decompose.log)
├── requirements.txt
└── README.md
```

Agregar una variable nueva (p. ej. otra publicación de CONAGUA con la misma
estructura de tabla) solo requiere añadir una entrada a `VARIABLES` en
`scripts/common.py`; `download.py`, `process.py`, `events.py` y
`decompose.py` la recogen automáticamente sin más cambios.

## Metodología

Todos los pasos son genéricos: iteran sobre `common.VARIABLES` (`tmed` y
`prec`) y repiten la misma lógica para cada una, usando las rutas y nombres
de columna definidos en esa configuración.

1. **Descarga (`scripts/download.py`)**
   Para cada variable, recorre los años 1985–2026, construye la URL de cada
   PDF (codificando solo el path) y lo descarga con `requests` a
   `variable.raw_dir/{año}.pdf` (`data/raw/{año}.pdf` para temperatura,
   `data/raw/prec/{año}.pdf` para precipitación). Si el archivo ya existe,
   se omite (no se vuelve a descargar). Si el servidor responde `404`, el
   año se registra en `logs/download.log` como no disponible y el proceso
   continúa con el siguiente año.

2. **Procesamiento (`scripts/process.py`)**
   Para cada variable y cada PDF en su carpeta de origen se usa
   `pdfplumber` para localizar la tabla de datos (encabezado con "Estado" y
   los meses Ene..Dic), se limpian los nombres de estado (espacios y saltos
   de línea) y se convierte a formato largo/tidy:

   | columna              | descripción                                              |
   |----------------------|-----------------------------------------------------------|
   | `anio`               | año del reporte (entero)                                   |
   | `estado`             | nombre del estado, o `"Nacional"` para la fila nacional     |
   | `mes`                | número de mes, 1=Ene ... 12=Dic                             |
   | `temp_media` / `precipitacion` | valor mensual: °C para temperatura, mm para precipitación (float, `NaN` si vacía) |

   La columna `Anual` de los PDFs no se incluye en el formato tidy, ya que
   no corresponde a un mes (1–12). Los 33 estados/filas de cada año
   (incluida `Nacional`) se consolidan en `output/tmed_tidy.csv` y
   `output/prec_tidy.csv` respectivamente.

3. **Línea base histórica (`scripts/events.py`)**
   Para cada variable, agrupa su CSV tidy por `estado` y `mes`, y calcula el
   promedio sobre todos los años disponibles (ignorando `NaN`). El resultado
   (`estado`, `mes`, `{columna}_historica`) se guarda en
   `output/tmed_historico.csv` / `output/prec_historico.csv` y representa
   las "condiciones normales", línea base contra la que se compararán los
   periodos ENSO en análisis posteriores.

4. **Orquestación (`scripts/run_all.py`)**
   Ejecuta los tres pasos anteriores en orden para todas las variables.
   Acepta `--no-download` para omitir la descarga y reutilizar los PDFs ya
   presentes en `data/raw/`.

5. **Descomposición STL (`scripts/decompose.py`, independiente del pipeline)**
   Para cada variable, excluye la fila `"Nacional"` de su CSV tidy y calcula
   el promedio simple entre estados por año/mes, construyendo una serie
   mensual continua desde enero de 1985 hasta el último mes con dato
   completo en todos los estados (se recortan los meses finales del año en
   curso que aún vienen vacíos). Sobre esa serie se aplica
   `statsmodels.tsa.seasonal.STL` (periodo estacional de 12 meses,
   `robust=True`) para separar tendencia, estacionalidad y residuo. Genera
   `output/temperatura_nacional_stl.png` / `output/precipitacion_nacional_stl.png`
   (panel superior: serie original en negro y tendencia en rojo; panel
   inferior: residuo) y `output/tmed_promedio_desestacionalizado.csv` /
   `output/prec_promedio_desestacionalizado.csv` con columnas `anio`, `mes`,
   `temp_original` / `prec_original`, `tendencia`, `estacionalidad`, `residuo`.

## Instalación

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

## Uso

Ejecutar el pipeline completo:

```bash
python scripts/run_all.py
```

Omitir la descarga (si ya tienes los PDFs en `data/raw/`):

```bash
python scripts/run_all.py --no-download
```

Ejecutar un paso individualmente (corre ambas variables: temperatura y precipitación):

```bash
python scripts/download.py
python scripts/process.py
python scripts/events.py
```

Correr la descomposición STL (requiere que los CSV tidy ya existan):

```bash
python scripts/decompose.py
```

## Salidas

- `output/tmed_tidy.csv` / `output/prec_tidy.csv` — todos los registros mensuales por año/estado.
- `output/tmed_historico.csv` / `output/prec_historico.csv` — promedio histórico por estado y mes (línea base).
- `output/tmed_promedio_desestacionalizado.csv` / `output/prec_promedio_desestacionalizado.csv` — descomposición STL de la serie nacional promedio.
- `output/temperatura_nacional_stl.png` / `output/precipitacion_nacional_stl.png` — gráficas de la descomposición STL.
- `logs/*.log` — bitácora de cada paso, incluyendo años sin PDF disponible o
  tablas que no se pudieron extraer.
