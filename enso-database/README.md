# ENSO Database

Descarga, procesa y cataloga eventos históricos de **El Niño** y **La Niña** usando los índices oficiales del CPC/NOAA (ONI y RONI) para el periodo 1950–presente.

---

## Resumen ejecutivo

> Con datos del CPC/NOAA procesados de 1950 a 2026:
> - **ONI** detectó **25 eventos El Niño** y **20 La Niña** (45 en total).
> - **RONI** detectó **24 eventos El Niño** y **23 La Niña** (47 en total).
> - El RONI reclasifica más periodos como La Niña porque descuenta el calentamiento de fondo del trópico, haciendo que umbrales fríos sean más fáciles de alcanzar en términos relativos.

---

## Índice

1. [Contexto: ENSO, El Niño y La Niña](#1-contexto-enso-el-niño-y-la-niña)
2. [Índices utilizados](#2-índices-utilizados)
   - [ONI](#21-oni--oceanic-niño-index)
   - [RONI](#22-roni--relative-oceanic-niño-index)
   - [Comparativa ONI vs RONI](#23-comparativa-oni-vs-roni)
3. [Criterio oficial de evento](#3-criterio-oficial-de-evento)
4. [Resultados](#4-resultados)
5. [Estructura del proyecto](#5-estructura-del-proyecto)
6. [Instalación y uso](#6-instalación-y-uso)
7. [Metodología técnica](#7-metodología-técnica)

---

## 1. Contexto: ENSO, El Niño y La Niña

**ENSO** (*El Niño–Southern Oscillation*) es el principal modo de variabilidad climática interanual del planeta. Se manifiesta como fluctuaciones acopladas entre la temperatura superficial del mar (TSM) en el Pacífico tropical central-este y la circulación atmosférica global.

| Fase | Condición oceánica | Efectos globales típicos |
|------|-------------------|--------------------------|
| **El Niño** | TSM anómalamente cálida en Pacífico tropical central-este | Sequías en Australia e Indonesia; lluvias en Perú y Ecuador; inviernos más cálidos en Norteamérica |
| **Neutro** | TSM cerca del promedio histórico | Circulación atmosférica sin forzamiento ENSO dominante |
| **La Niña** | TSM anómalamente fría en Pacífico tropical central-este | Patrón inverso: más lluvias en Australia; sequías en América del Sur; huracanes más activos en el Atlántico |

La región de referencia para monitorear ENSO es **Niño 3.4**: franja oceánica entre 5°N–5°S y 170°O–120°O, donde la señal de TSM es más representativa del estado del sistema acoplado.

---

## 2. Índices utilizados

### 2.1 ONI — Oceanic Niño Index

**Fuente:** https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/ONI_v5.php

El ONI es el índice estándar del CPC para clasificar episodios ENSO. Su cálculo combina **dos mecanismos independientes**:

#### Mecanismo 1 — Media móvil de 3 meses traslapados

La TSM mensual se promedia en ventanas de tres meses consecutivos que se solapan:

```
DJF  JFM  FMA  MAM  AMJ  MJJ  JJA  JAS  ASO  SON  OND  NDJ
```

Cada valor del índice es la media simple de la anomalía de TSM en esos tres meses. El uso de ventanas traslapadas suaviza el ruido mensual sin perder resolución temporal.

#### Mecanismo 2 — Climatología de referencia de 30 años

La **anomalía** de cada mes se calcula restando un valor de referencia: el promedio histórico de TSM en ese mes calendario, calculado sobre una ventana de 30 años. Esta ventana **se actualiza cada 5 años** para capturar el cambio climático de fondo:

| Periodo de datos cubiertos | Climatología base usada |
|---------------------------|-------------------------|
| 1950–1979 | 1950–1979 |
| 1980–1984 | 1951–1980 |
| … | … |
| 2021–presente | 1991–2020 |

> **Por qué importa esta distinción:** El promedio móvil de 3 meses es fijo por construcción. La climatología de referencia, en cambio, se desplaza con el tiempo. A medida que el océano se calienta globalmente, el "neutro" del periodo de referencia sube, lo que puede atenuar artificialmente la señal de El Niño en décadas recientes o amplificar la de La Niña. Esto motivó el desarrollo del RONI.

---

### 2.2 RONI — Relative Oceanic Niño Index

**Fuente:** https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/

El RONI fue adoptado por el CPC en **febrero de 2026** como índice principal para clasificar episodios ENSO, reemplazando al ONI. Su fórmula elimina la dependencia del periodo base climatológico comparando la región Niño 3.4 contra el resto del trópico en tiempo real.

#### Fórmula

```
RONI = ( ONI_3.4 − μ_tropical ) × σ_3.4 / σ_tropical
```

Donde:

| Término | Definición |
|---------|------------|
| `ONI_3.4` | Anomalía de TSM (media de 3 meses traslapados) en la región Niño 3.4 |
| `μ_tropical` | Promedio de anomalías de TSM de **toda la franja tropical global** (20°N–20°S) en ese mismo trimestre |
| `σ_3.4 / σ_tropical` | Factor de reescalado que iguala la varianza del resultado a la varianza del índice Niño 3.4 original |

En tres pasos concretos:

1. **Resta la señal de fondo global:** se sustrae el promedio de anomalías de TSM de la franja 20°N–20°S. Esto extrae la componente de calentamiento tropical uniforme (incluyendo la tendencia secular) y deja solo la variabilidad *relativa* de Niño 3.4.
2. **Reescala la varianza:** el resultado de la resta tiene menor varianza que el ONI original. Se multiplica por el cociente de desviaciones estándar para que la escala numérica del RONI sea comparable a la del ONI.
3. **Resultado:** un índice que compara Niño 3.4 contra el trópico en tiempo real, no contra su propio pasado histórico.

> **Por qué el RONI es menos sensible al periodo base:** al restar la anomalía tropical global del mismo trimestre, cualquier calentamiento de fondo se cancela automáticamente. No importa qué climatología de 30 años se use para calcular las anomalías brutas, porque ese sesgo afecta tanto al numerador (Niño 3.4) como al denominador (promedio tropical) por igual.

---

### 2.3 Comparativa ONI vs RONI

| Característica | ONI | RONI |
|----------------|-----|------|
| Variable base | Anomalía de TSM en Niño 3.4 | Anomalía de TSM en Niño 3.4 |
| Referencia para la anomalía | Climatología de 30 años (actualizable) | Promedio tropical global 20°N–20°S en tiempo real |
| Sensibilidad al calentamiento global | Alta (el "neutro" sube con el clima) | Baja (el fondo se cancela por sustracción) |
| Ajuste de varianza | No aplicable | Sí, por cociente σ₃.₄ / σ_tropical |
| Índice principal del CPC desde | Históricamente | Febrero 2026 |
| Periodo disponible | 1950–presente | 1950–presente |

---

## 3. Criterio oficial de evento

El CPC define un episodio El Niño o La Niña cuando el índice supera el umbral **durante al menos 5 trimestres traslapados consecutivos**:

| Tipo de evento | Condición |
|---------------|-----------|
| **El Niño** | Índice ≥ **+0.5 °C** en ≥ 5 trimestres traslapados consecutivos |
| **La Niña** | Índice ≤ **−0.5 °C** en ≥ 5 trimestres traslapados consecutivos |

Este umbral de 5 trimestres (~5 meses de duración efectiva) filtra calentamientos o enfriamientos transitorios que no constituyen un episodio ENSO consolidado.

---

## 4. Resultados

Eventos detectados en el periodo **1950–2026** aplicando el criterio oficial del CPC:

| Índice | El Niño | La Niña | Total |
|--------|--------:|--------:|------:|
| ONI | 25 | 20 | **45** |
| RONI | 24 | 23 | **47** |
| Diferencia | −1 | +3 | +2 |

**Nota sobre la diferencia:** el RONI detecta 3 La Niña más que el ONI porque, al descontar el calentamiento tropical de fondo, algunos periodos que el ONI clasifica como "neutros" (TSM fría en absoluto, pero no suficientemente respecto a su propia climatología) quedan por debajo de −0.5 °C en términos relativos. El conteo de El Niño cae en 1 por la misma razón inversa.

---

## 5. Estructura del proyecto

```
enso-database/
├── data/                   # HTML crudo descargado del CPC (generado por download.py)
│   ├── oni_raw.html
│   └── roni_raw.html
│
├── scripts/
│   ├── download.py         # Descarga los HTML de ambas fuentes
│   ├── process.py          # Parsea tablas y convierte a formato largo (tidy)
│   ├── events.py           # Detecta eventos oficiales según criterio CPC
│   └── run_all.py          # Pipeline completo — punto de entrada principal
│
├── output/                 # CSVs generados (creados al correr el pipeline)
│   ├── oni_tidy.csv        # Serie temporal ONI en formato largo
│   ├── roni_tidy.csv       # Serie temporal RONI en formato largo
│   ├── oni_events.csv      # Catálogo de eventos ONI
│   └── roni_events.csv     # Catálogo de eventos RONI
│
├── requirements.txt
└── README.md
```

### Esquema de los CSV de salida

**`*_tidy.csv`** — una fila por (año, trimestre):

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `year` | int | Año del trimestre |
| `season` | str | Etiqueta del trimestre (`DJF`, `JFM`, …, `NDJ`) |
| `season_index` | int | Índice cronológico dentro del año (0 = DJF … 11 = NDJ) |
| `date_approx` | date | Primer día del mes central del trimestre |
| `oni` / `roni` | float | Valor del índice en °C |

**`*_events.csv`** — una fila por evento detectado:

| Columna | Descripción |
|---------|-------------|
| `event_type` | `"El Nino"` o `"La Nina"` |
| `start_year` / `start_season` | Primer trimestre del evento |
| `end_year` / `end_season` | Último trimestre del evento |
| `n_seasons` | Duración en trimestres traslapados |
| `peak_value` | Valor más extremo dentro del evento (°C) |
| `peak_year` / `peak_season` | Trimestre del pico |
| `start_date` / `end_date` | Fechas aproximadas (primer día del mes central) |

---

## 6. Instalación y uso

### Requisitos

```bash
pip install -r requirements.txt
```

Dependencias: `requests`, `beautifulsoup4`, `pandas`, `lxml`.

### Pipeline completo

```bash
python scripts/run_all.py
```

Descarga los HTML, parsea ambos índices y detecta eventos. Genera los cuatro CSV en `output/`.

### Sin re-descargar (usa HTML ya guardado)

```bash
python scripts/run_all.py --no-download
```

Útil para re-procesar sin consumir ancho de banda ni depender de conectividad.

### Scripts individuales

```bash
python scripts/download.py   # solo descarga los HTML a data/
python scripts/process.py    # solo parseo y transformación tidy
python scripts/events.py     # solo detección de eventos (requiere *_tidy.csv)
```

> Los datos del CPC se actualizan mensualmente. Volver a ejecutar `run_all.py` actualizará todos los archivos automáticamente.

---

## 7. Metodología técnica

### Descarga

Se hace una petición HTTP GET a cada URL con cabeceras de navegador estándar para evitar bloqueos por robots. El HTML completo se guarda en `data/` sin modificación.

### Transformación ancho → largo (tidy)

El CPC publica los datos en **formato ancho**: cada fila es un año y las 12 columnas son los trimestres traslapados. El parser:

1. Localiza la tabla de datos real dentro del HTML (las páginas del CPC anidan tablas de layout; el parser identifica la tabla correcta buscando la que tenga una fila cabecera con exactamente las 12 etiquetas de trimestre como celdas directas).
2. Extrae año y valores numéricos de cada fila.
3. Genera un registro `(año, trimestre, valor)` por celda y asigna `season_index` (0–11) para ordenación cronológica.
4. Construye `date_approx` como el primer día del mes central de cada trimestre:

   | Trimestre | Mes central |
   |-----------|-------------|
   | DJF | Enero |
   | JFM | Febrero |
   | … | … |
   | NDJ | Diciembre |

> **Nota de implementación:** la página del RONI concatena la etiqueta con su descripción en la misma celda (`"DJFDec Jan Feb"`), por lo que el parser extrae solo los primeros 3 caracteres para identificar el trimestre.

### Detección de eventos

1. Ordenar el DataFrame cronológicamente por `(year, season_index)`.
2. Recorrer la serie con un puntero `i`. Si `valor[i]` supera el umbral, extender la racha mientras la condición se mantenga en posiciones consecutivas.
3. Si la racha tiene ≥ 5 registros, registrar el evento con sus metadatos (inicio, fin, pico, duración).
4. Avanzar `i` al primer registro fuera de la racha — los eventos no se solapan.

### Convención de años

Sigue la convención del CPC: el **DJF del año Y** corresponde a diciembre del año Y−1, enero y febrero del año Y. El trimestre está etiquetado por el año del mes central (enero).
