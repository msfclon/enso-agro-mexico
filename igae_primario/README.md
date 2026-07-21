# IGAE de actividades primarias (serie desestacionalizada)

## Qué es esta serie

Índice del **Indicador Global de la Actividad Económica (IGAE)** para el
componente de **actividades primarias** (agricultura, cría y explotación de
animales), **serie desestacionalizada**, índice base **2018=100**,
periodicidad **mensual**. Fuente: INEGI, Sistema de Cuentas Nacionales de
México (SCNM), Banco de Información Económica (BIE).

No es la serie original (con estacionalidad), no es el IGAE total, y no es
la variación porcentual (mensual o anual) — es el índice de nivel de esta
serie desestacionalizada específica.

## ID de la serie

- **Indicador: `737226`**
- Banco: **BIE** (banco `BIE-BISE` en la versión 2.0 de la API)
- Topic (nodo padre en el árbol del BIE): `603717` = "Serie desestacionalizada",
  cuyo padre a su vez es `603713` = "Actividades primarias"
- Unidad (`UNIT` 1051): "Índice base 2018=100"
- Fuente (`SOURCE` 21066): "INEGI. Series calculadas por métodos
  econométricos a partir de las series originales del Indicador Global de la
  Actividad Económica."
- Frecuencia: mensual (`FREQ` 8)

Consúltala en el Constructor de Consultas del BIE:
https://www.inegi.org.mx/app/indicadores/?tm=3#D737226_603717

## Cómo se identificó y validó el ID

1. Se navegó el Constructor de Consultas del BIE: Indicadores económicos de
   coyuntura → IGAE → Actividades primarias → Serie desestacionalizada →
   Índice (Índice base 2018=100).
2. Se confirmó en el árbol del BIE (catálogo `CL_TOPIC`) que el topic
   `603717` ("Serie desestacionalizada") es hijo directo de `603713`
   ("Actividades primarias"), y hermano de `603714` (serie original) y
   `603721` (tendencia-ciclo) — descartando así cualquier confusión con esas
   dos series o con el IGAE total (cuyo topic de serie desestacionalizada es
   `603706`, un nodo distinto).
3. Se comparó la serie contra su hermana, la **serie original corregida por
   efectos de calendario** (indicador `737224`, mismo topic padre
   `603713`/`603714`):
   - Desviación estándar de la variación mensual: **16.93%** (original) vs.
     **5.77%** (desestacionalizada).
   - Amplitud del patrón estacional (promedio de variación mensual por mes
     calendario, máximo menos mínimo): **53.8 puntos porcentuales** en la
     original (p. ej. noviembre +37% en promedio, agosto -17%) vs. **1.98
     puntos porcentuales** en la desestacionalizada — es decir, sin diente
     de sierra estacional marcado.
4. El último valor bajado (abril de 2026 = 108.96, redondea a 109.0)
   coincide con lo mostrado en el consultor web del BIE al navegar
   manualmente esta misma serie.

Nota sobre el valor de febrero de 2026: el boletín de prensa 230/26 (24 de
abril de 2026) reportó, como cifra preliminar, un índice de 107.8 para
actividades primarias desestacionalizada en febrero de 2026. La vintage
descargada aquí (actualizada el 23 de junio de 2026) muestra 104.99 para
ese mismo mes. La diferencia corresponde a revisión rutinaria de INEGI —
actividades primarias es el componente del IGAE con mayores revisiones,
por el rezago en los registros administrativos agropecuarios — y no indica
un ID incorrecto (el mismo patrón de identificación de nodo en el árbol y
la comparación de amplitud estacional lo confirman de forma independiente
del valor puntual).

## Datos

- Salida: `data/processed/igae_primario.csv`
- Columnas: `fecha` (YYYY-MM-01), `igae_primario_desest`
- Rango: 1993-01-01 a 2026-04-01 (400 observaciones mensuales)
- Script de descarga: `descarga_igae.py`

## Manejo del token

El token del INEGI se lee de la variable `INEGI_TOKEN` en `.env` (vía
`python-dotenv`) y nunca se escribe en el código. `.env` está en
`.gitignore`.
