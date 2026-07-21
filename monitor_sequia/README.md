# Monitor de Sequía en México — panel estatal

Panel mensual **estado × fecha** de intensidad de sequía en México, construido a partir del Monitor de Sequía en México (CONAGUA/SMN). Este documento no describe solo un pipeline de datos — describe una investigación metodológica completa: qué mide la fuente, cómo se construyó el panel, qué se validó, dónde se rompe, y cómo se distinguió un sesgo metodológico real de un problema de muestra pequeña. Si vienes de fuera de este proyecto, lee especialmente las secciones 5 y 6 antes de usar el panel para cualquier análisis que cruce el año 2016.

---

## 1. Qué es esta fuente

El **Monitor de Sequía en México (MSM)** es el producto oficial de monitoreo de sequía de la Comisión Nacional del Agua (CONAGUA), operado por el Servicio Meteorológico Nacional (SMN). Clasifica el territorio nacional en cinco niveles de intensidad de sequía —D0 (anormalmente seco) a D4 (sequía excepcional)— siguiendo la misma escala y metodología conceptual que el *U.S. Drought Monitor*. Se publica desde 2002-2003 y está disponible en:
[smn.conagua.gob.mx/es/climatologia/monitor-de-sequia/monitor-de-sequia-en-mexico](https://smn.conagua.gob.mx/es/climatologia/monitor-de-sequia/monitor-de-sequia-en-mexico)

CONAGUA construye el MSM a partir de polígonos de sequía (mapas de intensidad continua) y, a partir de ellos, publica un archivo derivado a nivel municipio: **`MunicipiosSequia.xlsx`**, que es la única versión de esta fuente que CONAGUA pone a disposición para descarga directa (los polígonos originales se piden por correo institucional; ver sección 8).

**Estructura del archivo crudo** (`data/raw/MunicipiosSequia.xlsx`, hoja `MUNICIPIOS`, nunca modificado):

- **Formato ancho**: 2,478 filas (una por municipio) × ~430 columnas de fecha.
- Las primeras 9 columnas son metadatos del municipio (clave, nombre, entidad, organismo de cuenca).
- Cada columna de fecha representa un corte del Monitor; cada celda contiene una etiqueta `D0`–`D4` o está vacía (vacío = sin sequía en ese municipio, en esa fecha — con dos excepciones documentadas en la sección 3).
- Frecuencia: mensual de 2003-01 a 2013-12, quincenal desde 2014-01.
- Una hoja adicional, `NOTAS`, documenta la clasificación y los huecos de publicación conocidos por CONAGUA.

---

## 2. Qué construimos

El panel estatal mensual (`data/processed/sequia_panel_area_v2.csv`) resume, para cada estado y cada mes, tres medidas derivadas de la distribución de categorías D0–D4 entre sus municipios:

| Medida | Qué mide | Umbral |
|---|---|---|
| **`ext_D0mas`** | **Extensión**: % del área estatal en D0 o peor (cualquier sequía, por leve que sea) | D ≥ 0 |
| **`int_D2mas`** | **Intensidad**: % del área estatal en D2 o peor (sequía severa) | D ≥ 2, el umbral que CONAGUA y SAGARPA asocian a daño agrícola relevante |
| **`dsci`** | **Índice compuesto** (Drought Severity and Coverage Index), rango teórico 0–500 | suma de los cinco porcentajes acumulados |

El `dsci` es la suma de `pct(D0+) + pct(D1+) + pct(D2+) + pct(D3+) + pct(D4)`. Esto lo hace autoponderarse por severidad: un municipio en D4 contribuye a las cinco sumas (cuenta cinco veces), uno en D1 contribuye a cuatro, uno en D0 contribuye solo una vez. Es la misma construcción que usa el *U.S. Drought Monitor* para su DSCI nacional, aplicada aquí a nivel estatal.

---

## 3. Decisiones de construcción y por qué

### 3.1 Ponderación por área municipal, no conteo de municipios

La primera versión de este panel (`sequia_panel.csv`, conservada para comparación) calculaba estas tres medidas **contando municipios**: si 10 de 20 municipios de un estado estaban en D1 o peor, `ext_D0mas` = 50%. El problema es que un municipio de 20 km² pesa exactamente igual que uno de 50,000 km² — y México tiene ambos extremos en la misma entidad (ej. Baja California: Ensenada por sí solo cubre la mayor parte del territorio estatal).

La versión vigente pondera cada municipio por su superficie real:

- **Fuente del área**: Marco Geoestadístico Municipal de INEGI, edición 2021, obtenido vía el mirror de CONABIO (`mun22gw_c.zip`, ~44 MB — el paquete completo de INEGI pesa 3.3 GB e incluye niveles que no se necesitan aquí).
- **Proyección**: Cónica Conforme de Lambert para México (EPSG:6372 / `MEXICO_ITRF_2008_LCC`), la proyección estándar de INEGI para cálculos de área en el país — evita la distorsión de trabajar en grados decimales.
- **Cálculo del área**: se calcula **desde la geometría** de cada polígono en esa proyección (`geometry.area`), **no** desde el campo `AREA` que ya trae el shapefile. Se detectó que ese campo difiere hasta 15.6% del área real del polígono en al menos un caso (Othón P. Blanco, Quintana Roo — probablemente por cómo ese campo trata cuerpos de agua costeros), así que se prefirió recalcular directamente por consistencia y trazabilidad.

### 3.2 Cruce de claves entre CONAGUA e INEGI

Ambas fuentes identifican municipios con clave de entidad + clave de municipio, pero en formatos distintos. La clave se reconstruyó como **string de 5 dígitos**: `CVE_ENT.zfill(2) + CVE_MUN.zfill(3)`. Esto es deliberado y no cosmético: si se castea a entero, `01001` se convierte en `1001`, indistinguible de otras claves, y **todos los estados 1–9 fallan el cruce silenciosamente**.

Resultado del cruce: **2,475 de 2,478 municipios (99.88%) empatan** entre el Excel de CONAGUA y el shapefile de INEGI/CONABIO.

Los 3 que no empatan —Villa de Pozos (San Luis Potosí), Eldorado y Juan José Ríos (Sinaloa)— son municipios que CONAGUA agregó a su lista el 15-ene-2026 (marcados `***` en el archivo), posteriores a la edición 2021 del Marco Geoestadístico que estamos usando, y por tanto sin polígono propio todavía en nuestra fuente geográfica. Se verificó uno por uno que sus tres municipios padre (San Luis Potosí capital, Culiacán, Ahome) siguen reportando con etiqueta propia después de esa fecha — es decir, el territorio de los tres municipios nuevos sigue cubierto por el polígono (todavía no subdividido) de su padre en el shapefile. Por construcción del cruce (un simple *inner join* por clave), los tres municipios sin geometría quedan excluidos del cálculo sin dejar hueco de área: el polígono del padre absorbe su superficie. La columna `area_cubierta_pct` confirma esto de forma directa: en las 8,960 filas del panel con dato válido, es **exactamente 100.000%**, sin una sola excepción.

### 3.3 Orden alfabético INEGI: una trampa evitada

Para cruzar este panel contra `avance_panel.csv` (SADER) por clave numérica de entidad en vez de por nombre, se necesitaba un catálogo `cve_ent` ↔ nombre. La tentación era asumir que las 32 entidades, ordenadas alfabéticamente, corresponden a `cve_ent` 1–32 en ese orden — **es falso**. El catálogo oficial de INEGI usa la alfabetización española antigua, donde el dígrafo "Ch" se ordena después de "C" completo: `05 Coahuila, 06 Colima, 07 Chiapas, 08 Chihuahua`. Un ordenamiento alfabético moderno (Unicode) invierte Chiapas/Chihuahua con Coahuila/Colima.

El catálogo canónico se construyó **desde el propio Excel de CONAGUA** (columnas `CVE_ENT` + `ENTIDAD`, que ya vienen en la numeración oficial), no por un supuesto de orden. Está guardado en `data/validacion_externa/catalogo_cve_ent_canonico.csv`, con las formas corta y larga de cada nombre. Usándolo, el merge por `cve_ent × fecha` contra `avance_panel_v2.csv` en la ventana 2018-01→2026-04 da **3,200 = 3,200, cero huérfanas de ambos lados** — confirmado.

### 3.4 Vacío ≠ sin dato

Una celda vacía en el Excel de CONAGUA puede significar dos cosas muy distintas, y el pipeline las distingue:

- **Celda vacía en una fecha con publicación normal** → el municipio está *sin sequía* ese mes. Cuenta como categoría propia (rango -1, por debajo de D0), no como dato faltante.
- **Celda vacía porque el Monitor no se publicó ese periodo** → **NaN explícito**, no se cuenta como "sin sequía" para ningún municipio.

Los huecos de publicación conocidos:

- **Agosto 2003** y **febrero 2004** — documentados por CONAGUA mismo en la hoja `NOTAS` del Excel ("Debido a factores externos, el Monitor de Sequía no se elaboró...").
- **Quincena 2023-04-15** — **no** documentada por CONAGUA; detectada por nosotros al notar que esa columna de fecha simplemente no existe en el archivo (a diferencia de agosto 2003/febrero 2004, que sí existen como columna pero con las 2,478 celdas vacías).

En los tres casos, el mes correspondiente del panel queda como hueco real (`NaN`) en las tres métricas, nunca como cero.

### 3.5 Colapso quincenal → mensual

La fuente cambia de frecuencia mensual a quincenal en enero de 2014. Para producir una serie mensual uniforme, se promedian las quincenas disponibles de cada mes. Cuando un mes solo tiene una quincena con dato (todo el periodo mensual 2003–2013, y abril 2023 por el hueco de la quincena 15), el "promedio" es simplemente ese único valor.

**Por qué se colapsa a mensual**: este panel está diseñado para integrarse con los otros dos paneles del proyecto (`avance_agricola` e `igae_primario`), ambos mensuales. Mantener la frecuencia nativa hubiera creado un desalineamiento estructural en cualquier análisis conjunto.

### 3.6 Columnas de contexto

- **`metodologia`**: `"pre2016"` / `"post2016"`. CONAGUA cambió el criterio de asignación de categoría a los municipios en 2016 (ver secciones 5 y 6) — se etiqueta para que cualquier análisis pueda controlar por ello, no se corrige.
- **`frecuencia_origen`**: `"mensual"` / `"quincenal"` — de qué granularidad nativa viene el promedio de esa fila.
- **`cve_ent`** (int, 1–32) y **`entidad_nombre`** (forma corta canónica): agregadas en la versión `_v2` para permitir merges robustos con `avance_panel_v2.csv` (ver sección 3.3).

---

## 4. Validaciones que pasó

- **Prueba de sanidad física — sequía de 2011 en el norte**: Chihuahua y Coahuila muestran `int_D2mas` cercano a 100% de marzo a diciembre de 2011, consistente con ser la sequía más severa documentada del norte de México en el periodo.
- **Área nacional**: la suma de las áreas calculadas desde la geometría de los 2,475 municipios da **1,953,339 km²**, consistente con la superficie real de México (~1.95–1.96 millones de km² según INEGI).
- **Rango del índice**: `dsci` se mantiene dentro de 0–500 en el 100% de las filas del panel, sin excepciones.
- **Réplica visual de la gráfica oficial nacional de CONAGUA**: se reconstruyó la gráfica apilada nacional (D0–D4 por separado, frecuencia original) directamente desde el Excel crudo. La forma temporal coincide con la gráfica oficial: picos visibles en 2006, 2011–2012, 2021–2022 y 2024; valles en 2004 y 2014–2015. (`figuras/replica_conagua_nacional.png`.)
- **Merge por clave canónica**: `sequia_panel_area_v2.csv` × `avance_panel_v2.csv` por `cve_ent × fecha`, ventana 2018-01→2026-04: 3,200 = 3,200, cero huérfanas de ambos lados.

---

## 5. Limitación metodológica principal — el techo de resolución de la fuente

El panel es internamente consistente y pasa todas las pruebas de la sección 4, pero tiene un techo de precisión que no se puede resolver ponderando por área — hay que entender de dónde viene para usar el panel correctamente.

### El origen del problema

CONAGUA publica dos productos derivados del mismo análisis de sequía:

1. **Los polígonos originales de sequía** — mapas de intensidad continua, la fuente primaria. Las cifras oficiales de "% de superficie afectada" que CONAGUA reporta por estado (en sus reportes quincenales en PDF) se calculan directamente de estos polígonos, recortados al límite de cada entidad.
2. **El archivo municipal** (`MunicipiosSequia.xlsx`) — una simplificación de esos polígonos a una sola etiqueta por municipio. Es la única versión descargable sin trámite institucional, y es la que usa este panel.

El problema es cómo se hace esa simplificación. **Desde 2016, CONAGUA etiqueta cada municipio con la intensidad *máxima* observada en cualquier punto de su territorio, sin exigir un umbral mínimo de cobertura** (antes de 2016 se exigía que al menos 40% de la superficie municipal estuviera en esa categoría para asignarla). En la práctica: si una mancha pequeña de sequía severa toca apenas una esquina de un municipio tan grande como Ensenada, todo Ensenada queda etiquetado como en sequía severa.

### La consecuencia

Ponderar por área municipal (sección 3.1) corrige el problema de "un municipio, un voto" — ya no importa si un estado tiene 5 municipios o 50, el peso es proporcional a la superficie real. Pero **no puede recuperar información que el archivo municipal nunca tuvo**: la resolución sub-municipal de dónde, dentro de cada municipio, está realmente la sequía. Ese es un techo de la fuente, no un defecto de la metodología de agregación.

### Magnitud del sesgo, medida contra el dato oficial

Se comparó el panel contra la tabla de "% de área con sequía por estado" del reporte oficial de CONAGUA al 15-abr-2026 (`MSM20260415.pdf`, guardado en `data/validacion_externa/`), en la quincena exacta correspondiente (antes del colapso a mensual), para las 32 entidades:

| Métrica | MAE | Sesgo (con signo) | Sesgo / MAE | Pearson | Spearman |
|---|---|---|---|---|---|
| **D0+** (`ext_D0mas`) | 11.61 pp | **+11.61 pp** | **1.000** | 0.915 | 0.970 |
| **D2+** (`int_D2mas`) | 2.06 pp | **+2.06 pp** | **1.000** | 0.954 | 0.997 |

Que el sesgo con signo sea *idéntico* al error absoluto medio (ratio = 1.000 en ambas métricas) significa que el error es **estrictamente unidireccional**: en las 32 entidades, el panel **nunca subestima** la superficie en sequía frente al dato oficial. No es ruido con media cero; es un desplazamiento sistemático de nivel hacia arriba. Al mismo tiempo, el ordenamiento relativo entre entidades se conserva casi intacto (Spearman de 0.997 en D2+, prácticamente un ordenamiento perfecto) — el panel identifica bien *cuál* estado está peor que cuál, aunque exagere *cuánto*.

El error se concentra en cinco entidades del norte fronterizo — Coahuila (+25.7 pp), Sonora (+12.4), Chihuahua (+10.5), Tamaulipas (+10.1), Nuevo León (+7.4) en D2+ — mientras las 27 restantes tienen error nulo. Consistente con el mecanismo: municipios extensos con polígonos de sequía oficiales fragmentados.

---

## 6. El quiebre de 2016: investigación y hallazgos

Esta es la sección más importante del documento. Documenta el recorrido completo de la investigación, incluidas las hipótesis que se plantearon y se refutaron con datos — para que nadie repita el mismo camino sin saber que ya se recorrió.

### 6.1 El síntoma inicial

El DSCI nacional medio pasa de 72.9 (2003–2015) a 111.2 (2016–2026). Al desagregar por fase de ENSO (clasificación RONI, ver `enso-database/`), el panel parecía **invertir una señal física conocida**: pre-2016, La Niña seca México 2.5× más que El Niño (correcto climatológicamente — La Niña es la fase seca para el norte y centro de México). Post-2016, el panel decía que El Niño seca *más* que La Niña — climatológicamente absurdo.

### 6.2 Hipótesis 1 — refutada: "`int_D2mas` es inmune al sesgo"

Se conjeturó que, como la sequía severa (D2+) tiende a cubrir municipios de forma más completa, `int_D2mas` estaría protegido del sesgo de etiquetado laxo que sí afecta a `ext_D0mas`. **No se sostuvo.** Al tener una base pequeña (5.87 en El Niño pre-2016 vs. 36.75 de `ext_D0mas`), el mismo sesgo absoluto la afecta proporcionalmente *más*, no menos. Las razones La Niña/El Niño (una medida de contraste, no de nivel) colapsan e incluso se invierten en las tres métricas al cruzar 2016 — de hecho, `int_D2mas` es la que más colapsa (razón 2.47 → 0.58) de las tres.

### 6.3 Prueba de la frontera — cuánto del salto es metodología pura

El episodio de El Niño 2015–16 (RONI) cruza exactamente el cambio de criterio de enero de 2016. Es lo más cercano a un experimento controlado disponible: mismo evento climático, un mes de diferencia, solo cambia la regla de etiquetado. Comparando el trimestre completo a cada lado de la frontera (oct-nov-dic 2015 vs. ene-feb-mar 2016):

| Métrica | OND-2015 | EFM-2016 | Δ | Δ% |
|---|---|---|---|---|
| `ext_D0mas` | 33.20 | 39.54 | +6.34 | +19.1% |
| `int_D2mas` | 3.09 | 4.35 | +1.26 | +40.8% |
| `dsci` | 46.23 | 57.85 | **+11.61** | +25.1% |

El clima no cambió en un mes; solo la regla de etiquetado. **El salto metodológico existe y está acotado: ~+12 puntos de DSCI.** A nivel estatal, la concentración del salto en los cinco estados del norte (sección 5) es clara para `ext_D0mas` y `dsci` (mediana del salto en el norte muy por encima de la mediana del resto del país, que es prácticamente cero) — pero **no** para `int_D2mas`, cuya mediana es cero tanto en el norte como en el resto del país. El mecanismo geográfico del sesgo se confirma para las medidas de extensión, no con la misma nitidez para la de severidad pura.

### 6.4 Pero el salto agregado era de +83, no de +12 — composición de muestra

La diferencia entre el salto controlado (+12 en DSCI) y el salto agregado observado al comparar "El Niño pre-2016" vs. "El Niño post-2016" (+83 en DSCI) es demasiado grande para explicarse solo por metodología. La causa: **post-2016 hay únicamente dos episodios de El Niño** en la muestra —2018-19 (`int_D2mas` = 5.77, un El Niño perfectamente normal, comparable a varios episodios pre-2016) y 2023-24 (`int_D2mas` = 44.11, **2.4× el peor El Niño de todo el registro previo**, 2009-10 con 18.03). "El Niño post-2016" no es una muestra estadística — es un evento extremo promediado con uno normal.

### 6.5 Hallazgo: la sequía tiene memoria

El Niño 2023-24 llegó inmediatamente después de la triple Niña 2020-23 (34 meses consecutivos, el episodio más largo de todo el registro RONI 2003–2026), que dejó presas y acuíferos del país en niveles históricamente bajos. La hipótesis: el efecto de un episodio ENSO sobre la sequía depende del estado hídrico en el que encuentra al país, no solo de la fase en sí.

Se correlacionó el `int_D2mas` nacional medio de los 12 meses previos al inicio de cada episodio (el "estado inicial") contra el `int_D2mas` medio durante el episodio:

- **El Niño** (n=6 episodios con estado inicial disponible; se excluye 2002-03 por falta de datos previos a 2003): **Pearson r = 0.796** (p=0.058), Spearman ρ=0.486 (p=0.329). 2023-24 llegó con el estado inicial más seco de los 6 episodios (20.78%) y produjo el episodio más severo (44.11%) — **cae sobre la tendencia, no fuera de ella**.
- **La Niña** (n=10 episodios): Pearson r=0.595 (p=0.069), **Spearman ρ=0.648 (p=0.043, significativo al 5%)**. Relación presente pero más débil que en El Niño.

Interpretación propuesta: la pendiente de El Niño es más empinada que la de La Niña, plausiblemente porque La Niña "satura" — cerca del 100% del área ya afectada, un poco más de Niña no puede subir mucho más el índice — mientras El Niño no tiene ese techo desde abajo: sobre suelo húmedo no hace casi nada, sobre suelo exhausto puede disparar la sequía. Esto es una asimetría adicional entre fases, coherente con el objeto de estudio central del proyecto (El Niño ≠ La Niña en sus efectos).

**Caveat honesto sobre este hallazgo**: con n=6 y n=10, las correlaciones son marginales, no concluyentes. Además, la sequía es persistente por naturaleza — "venía seco" y "está seco" correlacionan parcialmente por inercia mecánica, no necesariamente por un efecto condicional de ENSO. Separar inercia de interacción real requeriría controlar por la persistencia base de la serie (por ejemplo, comparando la pendiente de El Niño contra la de periodos Neutral con el mismo estado inicial), ejercicio que **no se ha hecho todavía**. Es una hipótesis bien fundada, no un resultado establecido. Los datos de este análisis están en `data/validacion_externa/memoria_sequia_episodios.csv`; la gráfica en `figuras/memoria_sequia_enso.png`.

### 6.6 Corrección de la inferencia: pseudo-replicación

Los p-valores calculados inicialmente (sección 6.1–6.2) trataban cada mes como una observación independiente. **No lo son**: los meses dentro de un mismo episodio ENSO están fuertemente autocorrelacionados (si un mes es La Niña, el siguiente casi seguro también lo es). Con 7 episodios de El Niño y 10 de La Niña en 2003–2026, el **n efectivo es de ~17 eventos, no ~280 meses**. Tratar los meses como independientes infla artificialmente la significancia estadística.

Recalculando la diferencia de medias La Niña vs. El Niño usando el **episodio completo como unidad de observación** (un valor promedio por episodio, no por mes), separado por régimen metodológico (se excluye el episodio 2015-16 por ser mixto — cruza el corte):

| Métrica | Régimen | La Niña | El Niño | Diferencia | n (Niña, Niño) | p-valor |
|---|---|---|---|---|---|---|
| `ext_D0mas` | pre2016 | 54.74 | 41.86 | +12.88 | 5, 4 | 0.152 ns |
| | post2016 | 47.74 | 69.30 | −21.56 | 5, 2 | 0.410 ns |
| `int_D2mas` | pre2016 | 13.38 | 7.56 | +5.82 | 5, 4 | 0.335 ns |
| | post2016 | 10.39 | 24.94 | −14.55 | 5, 2 | 0.585 ns |
| `dsci` | pre2016 | 104.08 | 71.23 | +32.85 | 5, 4 | 0.174 ns |
| | post2016 | 87.98 | 154.48 | −66.50 | 5, 2 | 0.525 ns |

**Ninguna de las seis comparaciones es estadísticamente significativa.** La "inversión de la señal" que parecía contundente con ~280 meses tratados como independientes **no sobrevive a la inferencia correcta**. La dirección del punto estimado se mantiene (post-2016 sigue apuntando invertido en las tres métricas), pero no puede afirmarse con confianza estadística — era, en buena parte, ruido de muestra pequeña disfrazado de significancia. El caso más frágil es post-2016 El Niño, con n=2 episodios: el t-test ahí es prácticamente un marcador de posición, no una prueba con poder real.

---

## 7. Conclusiones operativas

1. **El sesgo de nivel existe, es unidireccional y está acotado**: ~+12 puntos de DSCI son atribuibles directamente a la metodología (sección 6.3), medidos en un experimento cuasi-controlado (mismo evento, frontera de enero 2016).
2. **La supuesta inversión de la señal de ENSO no es estadísticamente defendible** una vez corregida la pseudo-replicación (sección 6.6). Antes de descartar o restringir el panel por esta razón, hay que recordar que esa "inversión" descansaba en tratar meses autocorrelacionados como observaciones independientes.
3. **El panel es usable en toda la ventana 2003–2026**, con los caveats de las secciones 5 y 6 documentados y disponibles para quien lo use.
4. **Ninguna métrica es inmune al sesgo de la sección 5**; `int_D2mas` no resultó ser la salida "limpia" que se conjeturó en un momento de la investigación (sección 6.2) — de hecho es proporcionalmente la más sensible al sesgo, aunque en términos absolutos sea la de menor error frente al dato oficial (sección 5).
5. **Implicación crítica para cualquier análisis posterior**: no tratar los meses como observaciones independientes al estudiar efectos de ENSO sobre sequía. Con ~17 episodios en 23 años, cualquier inferencia debe respetar la estructura temporal del fenómeno — funciones impulso-respuesta, estudio de eventos, o como mínimo agregación a nivel episodio antes de cualquier prueba estadística.

---

## 8. Limitaciones no resueltas

- **La validación de la sección 5 descansa en un único punto de control en el tiempo** (15-abr-2026), porque CONAGUA no publica la serie histórica de superficie por entidad de forma consolidada — solo aparece en la página 5 de cada reporte PDF quincenal individual, sin índice de reportes ni patrón de nombre de archivo estable en años anteriores. **No sabemos si el sesgo documentado es constante en el tiempo**, o si varía con la extensión y fragmentación de la sequía en cada periodo. Un sesgo que dependiera del estado de la naturaleza no quedaría absorbido por un simple control de régimen.
- **Las cinco entidades con mayor sesgo (Coahuila, Sonora, Chihuahua, Tamaulipas, Nuevo León) coinciden con la región donde el fenómeno ENSO tiene su efecto climático más marcado en México** (el norte). Esto exige cautela adicional en cualquier resultado que dependa fuertemente del nivel absoluto de sequía en esos cinco estados.
- **El hallazgo de memoria hídrica (sección 6.5) no distingue inercia de interacción condicional con ENSO.** La sequía es autocorrelacionada por naturaleza; parte de la correlación "estado inicial → severidad del episodio" puede ser simple persistencia de la serie, no un efecto genuino de cómo interactúa ENSO con las condiciones antecedentes. Pendiente: controlar por la persistencia base (comparar contra periodos Neutral con estado inicial similar).
- **No se ha solicitado aún** a CONAGUA el acceso a los polígonos originales de sequía o a una serie histórica estatal consolidada, que resolverían de raíz la limitación de la sección 5. El contacto identificado para esa solicitud es `ventanillaunica.smn@conagua.gob.mx` (requiere nombre completo e institución, según la propia página del Monitor de Sequía).

---

## 9. Archivos y estructura

```
monitor_sequia/
├── data/
│   ├── raw/
│   │   └── MunicipiosSequia.xlsx          # fuente original CONAGUA, nunca modificada
│   ├── processed/
│   │   ├── sequia_panel.csv                # panel viejo, por conteo de municipios.
│   │   │                                    #   Conservado solo para comparación — no usar en análisis.
│   │   ├── sequia_panel_area.csv           # panel ponderado por área, sin claves canónicas
│   │   ├── sequia_panel_area_v2.csv        # panel PRINCIPAL: área + cve_ent + entidad_nombre canónicos
│   │   └── sequia_panel_area_sin_colapsar.csv
│   │                                        # mismo cálculo pero sin colapsar a mensual (frecuencia
│   │                                        #   nativa mensual/quincenal). Para validar contra fechas
│   │                                        #   exactas de reportes CONAGUA sin diluir con el promedio.
│   └── validacion_externa/
│       ├── README.md                        # detalle de la validación puntual del 15-abr-2026
│       ├── MSM20260415_conagua_oficial.pdf  # reporte fuente completo (6 páginas)
│       ├── conagua_pct_area_estado_20260415.csv     # tabla pág. 5 del PDF: % área por estado
│       ├── conagua_municipios_sequia_estado_20260415.csv  # tabla pág. 6: conteo de municipios
│       ├── conagua_nacional_envolvente_reciente.csv # tabla pág. 3: serie nacional, 8 quincenas
│       ├── serie_nacional_area_diaria.csv           # serie nacional D0+/dsci, panel de área
│       ├── serie_nacional_conteo_diaria.csv         # serie nacional D0+/dsci, panel de conteo
│       ├── catalogo_cve_ent_canonico.csv            # cve_ent <-> nombre corto/largo, fuente de verdad
│       ├── memoria_sequia_episodios.csv             # estado inicial vs severidad, por episodio ENSO
│       └── geo_raw/
│           ├── mun22gw_c.zip                # shapefile fuente (INEGI/CONABIO), sin extraer
│           └── mun22gw_c/                   # shapefile extraído (CVEGEO, geometría, EPSG:6372)
├── scripts/
│   ├── download_conagua.py                  # descarga MunicipiosSequia.xlsx
│   ├── parser.py                             # construye sequia_panel.csv (conteo, versión vieja)
│   ├── parser_area.py                        # construye sequia_panel_area.csv (área)
│   └── inspect_conagua*.py                   # exploratorios de la fase inicial, no forman
│                                              #   parte del pipeline de producción
└── README.md                                 # este archivo
```

> **Nota de reproducibilidad**: la construcción de `cve_ent`/`entidad_nombre` (→ `_v2.csv`) y la investigación completa de la sección 6 (episodios ENSO, prueba de frontera, memoria hídrica, corrección de inferencia) se hicieron con análisis ad-hoc, **no** están todavía formalizadas en un script versionado dentro de `scripts/`. Es un gap conocido: los números de las secciones 5–6 son reproducibles siguiendo la lógica descrita en este documento, pero no con un solo comando. Si se van a repetir estos análisis con datos actualizados, vale la pena convertir esa lógica en script antes de la siguiente iteración.

Las figuras generadas viven a nivel de proyecto, no dentro de `monitor_sequia/`:

- `figuras/replica_conagua_nacional.png` — réplica de la gráfica apilada nacional oficial.
- `figuras/comparacion_area_vs_municipios.png` — panel de área vs. panel de conteo vs. puntos de control oficiales.
- `figuras/memoria_sequia_enso.png` — estado hídrico previo vs. severidad durante el episodio, El Niño y La Niña.

### Esquema de columnas — `data/processed/sequia_panel_area_v2.csv` (panel principal)

| columna | tipo | descripción |
|---|---|---|
| `cve_ent` | int | clave de entidad INEGI, 1–32, del catálogo canónico (sección 3.3) |
| `entidad_nombre` | string | nombre corto canónico de la entidad (p. ej. `"Coahuila"`, no `"Coahuila de Zaragoza"`) |
| `entidad` | string | nombre original tal cual viene de CONAGUA (forma larga, p. ej. `"Coahuila de Zaragoza"`) |
| `fecha` | date, `YYYY-MM-01` | primer día del mes |
| `ext_D0mas` | float | % del área estatal en D0 o peor |
| `int_D2mas` | float | % del área estatal en D2 o peor |
| `dsci` | float | índice compuesto, rango 0–500 |
| `area_cubierta_pct` | float | % del área estatal con municipio de etiqueta asignable ese mes (control de integridad; 100.000% en el 100% de las filas con dato) |
| `metodologia` | string | `"pre2016"` / `"post2016"` |
| `frecuencia_origen` | string | `"mensual"` / `"quincenal"` |

9,024 filas = 32 estados × 282 meses (2003-01 a 2026-06).

---

## 10. Reproducibilidad

**Dependencias** (Python): `pandas`, `numpy`, `scipy` (pruebas estadísticas de la sección 6), `openpyxl` (lectura del Excel), `geopandas` + `shapely` + `pyproj` (lectura y cálculo de área del shapefile; geopandas usa el motor `pyogrio` por defecto).

**Shapefile municipal**: no se descarga automáticamente por script — se bajó manualmente desde el mirror de CONABIO del Marco Geoestadístico Municipal de INEGI (edición 2021), proyección Cónica Conforme de Lambert:

```
http://www.conabio.gob.mx/informacion/gis/maps/ccl/mun22gw_c.zip   (~44 MB)
```

Extraer en `data/validacion_externa/geo_raw/mun22gw_c/` antes de correr `parser_area.py`.

**Clasificación ENSO (RONI)**: la sección 6 depende de `enso-database/output/roni_events.csv` (proyecto hermano dentro de este mismo repositorio). Correr su pipeline (`enso-database/scripts/run_all.py`) antes de reproducir el análisis de episodios si ese archivo no existe o está desactualizado.

**Pasos para reconstruir el panel principal desde cero:**

```powershell
# 1. Descargar el Excel crudo de CONAGUA
python scripts\download_conagua.py

# 2. Descargar y extraer el shapefile municipal (ver URL arriba), colocarlo en
#    data\validacion_externa\geo_raw\mun22gw_c\

# 3. Generar el panel base ponderado por área
python scripts\parser_area.py

# (opcional, solo para comparación) generar también el panel viejo por conteo
python scripts\parser.py
```

`parser_area.py` corre sus propias validaciones al final (rango de DSCI, distribución de `area_cubierta_pct`, ejemplo Chihuahua/Coahuila 2011) e imprime los resultados en consola. La generación de `sequia_panel_area_v2.csv` (claves canónicas) y los análisis de la sección 6 (episodios ENSO, prueba de frontera, memoria hídrica) se hicieron fuera de este script — ver la nota de reproducibilidad en la sección 9.
