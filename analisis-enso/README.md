# Análisis econométrico ENSO → sector agropecuario (Fase 2.d)

## 1. Propósito y tesis

Estudio para Actinver del impacto de El Niño–Oscilación del Sur (ENSO) sobre
el sector agropecuario mexicano, usando como variable de forzamiento el
índice RONI (Relative Oceanic Niño Index) y tres bloques de variables de
respuesta: actividad económica del sector primario (IGAE), superficie
agrícola (sembrada, cosechada, siniestrada) y sequía (extensión e
intensidad).

**Tesis central: El Niño y La Niña no son espejo — su efecto sobre la sequía
es asimétrico, tanto en magnitud como en estructura temporal.** Esta tesis
está **estimada, no solo enunciada**: la sección 6 documenta la evidencia,
su robustez y sus límites.

## 2. Mapa de carpetas

```
analisis-enso/
├── inputs/          copias CONGELADAS de los paneles fuente
├── outputs/
│   ├── igae/         diagnostico/, irf/ (+ robustez_var/, robustez_droni/, robustez_var_droni/)
│   ├── superficie/    irf_superficie/ (v1, superada) e irf_superficie_v2/ (vigente, + mini_var/)
│   └── sequia/        diagnostico/, irf/ (+ figuras_finales/), var/, irf_asimetrica/
└── scripts/          15 scripts .py, uno o varios por etapa de cada bloque
```

**Regla dura: `inputs/` son copias congeladas.** No se leen las carpetas
hermanas (`monitor_sequia/`, `avance_agricola/`, `igae_primario/`,
`enso-database/`) directamente desde ningún script de esta carpeta — todo
pasa por su copia en `inputs/`, actualizada manualmente cuando conviene (ver
`OPERACION_Y_ACTUALIZACION.md`, sección 5, en la raíz del proyecto).
**Nunca abrir estos CSV en Excel** — Excel reformatea fechas al abrir y
puede corromperlas silenciosamente al guardar. Usar un editor de texto,
pandas, o similar.

`inputs/` contiene: `roni_tidy.csv`, `roni_events.csv`, `igae_primario.csv`,
`sequia_panel_area_v2.csv`, `avance_panel_OI.csv`, `avance_panel_PV.csv`.

## 3. Especificación común

**Método principal: proyecciones locales (LP, Jordà 2005).** Para cada
horizonte `h` se estima una regresión separada de la variable de respuesta
en `t+h` contra RONI en `t` (más controles), en vez de un único modelo
multivariado. Ver `scripts/irf_base_simetrica.py` para la implementación
compartida.

**Por qué LP y no VAR como método principal:**
- Un VAR lineal con innovaciones gaussianas **no puede producir una
  respuesta asimétrica** entre El Niño y La Niña por construcción — la
  asimetría es precisamente lo que se está buscando (sección 6), así que el
  método principal no puede presuponer que no existe.
- RONI se trata como variable **exógena** al sistema (el océano no responde
  a la sequía mexicana en la escala de tiempo relevante) — LP no requiere
  modelar su propia dinámica, VAR sí.
- LP es más robusto a mala especificación dinámica: cada horizonte es su
  propia regresión, un error de forma funcional en un horizonte no se
  propaga a los demás (a diferencia de un VAR, donde el error compuesto en
  los coeficientes se acumula horizonte a horizonte).

**RONI siempre en niveles, nunca en logaritmo ni diferenciado**, por dos
razones: (1) es estacionario en niveles (ADF p=.0001, rechaza raíz unitaria;
KPSS p=.10, no rechaza estacionariedad — ambas pruebas coinciden); (2) tiene
valores negativos (La Niña), así que el logaritmo ni siquiera está
definido. El nivel es además el estado físico relevante — no hay razón
conceptual para transformarlo.

**Errores estándar: HAC (Newey-West) con `maxlags = h+1`, obligatorio en
todas las regresiones LP.** El horizonte `h` determina cuánta
autocorrelación serial hay que absorber; un `maxlags` fijo subestimaría el
error en horizontes largos.

**VAR: solo como corroboración, nunca como resultado principal.** Orden de
rezagos seleccionado por BIC (con un tope máximo razonable de rezagos para
evitar sobreajuste dado el tamaño de muestra); observaciones por parámetro
siempre reportadas junto con la estimación, para poder juzgar si el VAR
tiene grados de libertad suficientes antes de confiar en él.

## 4. Resultados por bloque

| Bloque | n aprox. | Resultado | Clasificación |
|---|---|---|---|
| IGAE | 400 (1993–2026) | Efecto débil, negativo, transitorio, h≈3 | Detectado, efecto pequeño |
| Superficie — sembrada | ~100 (2018–2026) | Nulo, con precisión razonable | Nulo |
| Superficie — siniestrada | ~100 | Inconcluso, dato insuficiente | Inconcluso |
| Superficie — cosechada | ~100 | Inconcluso, significante pero implausible | Inconcluso |
| Sequía — ext_D0mas | 280 (2003–2026) | **El hallazgo**, h=8, robusto | Detectado, corroboración parcial |
| Sequía — dsci, int_D2mas | 280 | Nulos consistentes | Nulo |

### IGAE

Efecto débil, negativo en el corto plazo (h≈3), transitorio. En
`outputs/igae/irf/01_irf_variante1_cumlog_tabla.csv`, h=3: β=-0.0406
(IC95: -0.075, -0.006). La corroboración VAR
(`outputs/igae/irf/robustez_var/08_var_irf_acumulada_reescalada_a_1unidad_tabla.csv`,
h=3: β=-0.0472) coincide en signo y orden de magnitud con la LP (-0.041 vs
-0.047) — de los pocos casos en todo el análisis donde LP y VAR casi
empatan en el mismo horizonte. Robusto también al chequeo con ΔRONI
(`outputs/igae/irf/robustez_droni/`). Efecto pequeño y de corta duración,
no un hallazgo central.

### Superficie

**Cadena de construcción, documentada porque no es trivial**: las variables
de superficie (`avance_agricola`) vienen **acumuladas dentro de cada ciclo
agrícola, con reinicio (reset) en cada ciclo nuevo** (no son series de flujo
directo). El pipeline las **des-acumula** primero (recupera el incremento
mes a mes dentro de cada ciclo), luego **agrega por el Método B** (suma de
los incrementos ya des-acumulados, no un promedio ni la cifra acumulada del
corte), aplica `log1p` (por los ceros y la asimetría de la serie de
superficie) y descompone estacionalidad con STL. Ver
`scripts/irf_superficie_v2_02d.py` y
`outputs/superficie/irf_superficie_v2/04_diagnostico_adf_kpss.csv` para el
diagnóstico de estacionariedad post-transformación, y
`outputs/superficie/irf_superficie_v2/10_auditoria_homogeneidad.csv` para
la certificación de que el mismo pipeline se aplicó de forma homogénea a
las 6 series (sembrada/cosechada/siniestrada × OI/PV).

- **Sembrada**: nulo, con precisión razonable (intervalos de confianza
  informativos, no solo "no significativo por falta de poder"). Tablas en
  `outputs/superficie/irf_superficie_v2/irf_sup_sembrada_ha_{OI,PV}_p3_tabla.csv`.
- **Siniestrada**: inconcluso — dato insuficiente, los picos observados no
  sobreviven al cambio de número de rezagos `p` (ver mismo directorio,
  archivos `irf_sup_siniestrada_ha_*_p{2,3,6}_tabla.csv` — comparar entre
  sí).
- **Cosechada**: inconcluso — **caso de manual de qué NO hacer con un
  resultado significativo**. Tres horizontes son estadísticamente
  significativos (IC95 excluye cero) en la especificación principal (`p3`):
  OI h=5 (β=-1.701) y PV h=9 y h=10 (β=2.703 y β=-3.642). Al deshacer la
  transformación `log1p` — magnitud implicada = `(exp(β)-1)×100` — esos tres
  betas equivalen a **OI h=5 ≈ -82%, PV h=9 ≈ +1,392%, PV h=10 ≈ -97%** en
  superficie cosechada frente a un choque de una sola unidad de RONI:
  económicamente imposibles los tres, y el de PV h=9 (+1,392%) es el más
  ilustrativo de por qué. Además, sin vecinos coherentes en signo en
  horizontes cercanos, y el mini-VAR de corroboración
  (`outputs/superficie/irf_superficie_v2/mini_var/`) aplana esos picos por
  completo. Pasa el primer filtro de credibilidad (sección 5h) y muere en
  los otros tres — exactamente el caso que motivó formalizar esos filtros.

### Sequía — el hallazgo

`ext_D0mas` (% de área estatal en D0 o peor, ponderada por superficie, ver
sección 5f) en **primera diferencia**, horizonte h=8:
**β=-10.55, IC95 (-18.8, -2.3)**
(`outputs/sequia/irf/irf_ext_D0mas_diferencia_p3_tabla.csv`). Robusto al
cambio de rezagos LP (`p=2/3/9`, mismo directorio, sufijo `_p2_`/`_p9_`).
Magnitud plausible: 1.09 desviaciones estándar del cambio mensual histórico
de la serie — grande pero no absurdo. Efecto transitorio: el acumulado ronda
-12 en h=8 y vuelve a ~0 hacia h=12
(`outputs/sequia/irf/figuras_finales/03_efecto_acumulado_ext_D0mas.png`).

**Corroboración parcial del VAR**
(`outputs/sequia/var/08_tabla_comparativa_h6_10.csv` y
`outputs/sequia/var/04_irf_no_acumulada_ext_D0mas_tabla.csv`): el VAR
confirma la **dirección** (respuesta negativa, con su punto más bajo en
h=2, β=-5.56) pero **no reproduce el timing de h=8** (en h=8 el VAR ya casi
volvió a cero, β=0.35). **Esto no es evidencia en contra del hallazgo de
LP**: un VAR de orden bajo con eigenvalores reales decae de forma monótona
por diseño matemático — estructuralmente no puede generar una "joroba"
tardía como la de h=8, la vea o no en los datos. Que el VAR "no la vea" no
dice nada sobre si esa joroba es real.

`dsci` e `int_D2mas`: nulos consistentes, tanto en LP como en VAR — el
hallazgo vive específicamente en `ext_D0mas` (extensión), no en los otros
dos índices de sequía.

## 5. Trampas conocidas

Léase antes de tocar nada.

**(a) Pseudo-replicación.** La unidad de inferencia relevante de un choque
ENSO son los **episodios** (7 El Niño / 10 La Niña en la ventana
2003–2026), no los meses. Un episodio de 12 meses no son 12 observaciones
independientes. Cualquier prueba que trate meses como unidad de muestra
(incluidos los Wald de la sección 6) es optimista.

**(b) Quiebre metodológico de CONAGUA en 2016.** El criterio de etiquetado
de sequía por municipio cambió en 2016 (ver `monitor_sequia/README.md`,
sección 5, para el detalle completo). La columna `metodologia`
(`pre2016`/`post2016`) del panel de sequía debe entrar **siempre** como
control en cualquier regresión de sequía. Vigilar también el cambio de
frecuencia de la fuente (mensual → quincenal) a partir de 2014.

**(c) Superficie viene acumulada con reset por ciclo.** Nunca usar las
columnas crudas de `avance_panel_OI.csv`/`avance_panel_PV.csv` como si
fueran flujo — hay que des-acumular primero (sección 4, bloque superficie).

**(d) NaN ≠ 0 en superficie.** Una celda vacía significa "sin actividad
reportada ese corte", no "cero hectáreas". Tratarla como cero infla
artificialmente las caídas.

**(e) No abrir los CSV de este proyecto en Excel.** Ya corrompió fechas una
vez. Excepción: los CSV descargables desde los botones del dashboard
(`dashboard_enso.html`, en la raíz) sí son seguros de abrir en Excel — son
copias de un solo uso generadas al vuelo, no los archivos fuente del
pipeline.

**(f) `area_cubierta_pct` es constante en 100.0 en el panel de sequía.** No
es un bug ni una columna inútil — la ponderación real es por superficie
estatal (INEGI, Marco Geoestadístico), no por esta columna. Ver
`monitor_sequia/README.md` para el origen exacto y por qué esa columna en
particular no aporta variación útil como ponderador.

**(g) Bug de `statsmodels` 0.14.6: bandas Monte Carlo del VAR colapsan por
semilla idéntica.** Las bandas de confianza Monte Carlo que ofrece
`statsmodels` para IRFs de VAR salen degeneradas (todas las simulaciones
usan la misma semilla internamente). **Usar las bandas asintóticas de
Lütkepohl en su lugar** — es lo que ya hacen los scripts de este proyecto;
si se reescribe algo, no revertir a las bandas Monte Carlo sin antes
confirmar que el bug se corrigió río arriba.

**(h) Filtros de credibilidad — aplicar siempre a cualquier hallazgo
"significativo".** Un coeficiente con p<0.05 no es un hallazgo hasta que
sobrevive los cuatro:
1. Sobrevive a cambios razonables en el número de rezagos `p`.
2. Tiene vecinos coherentes en signo en horizontes cercanos (no es un pico
   aislado).
3. La magnitud es económica o físicamente plausible al traducirla de vuelta
   a unidades interpretables.
4. Tiene corroboración (aunque sea parcial) de un método independiente.

`cosechada` (sección 4) pasó el primero y murió en los otros tres — es el
ejemplo vivo de por qué estos cuatro filtros son obligatorios y no un
trámite.

## 6. Resultado central — asimetría El Niño ≠ La Niña

Estimada, no solo enunciada. Outputs en `outputs/sequia/irf_asimetrica/`.

**Asimetría detectada.** El test de Wald rechaza simetría entre la
respuesta a El Niño y a La Niña en **13 de 19 horizontes**
(`outputs/sequia/irf_asimetrica/03_wald_por_horizonte.csv`), incluido h=8
(p=0.0075), y en conjunto.

**Pero con estructura opuesta a la predicción descriptiva previa.** La
lectura descriptiva inicial (comparación simple de medias por fase, sin
control de duración de episodio) sugería que La Niña seca ~2.5 veces más
que El Niño. La IRF por unidad de RONI dice lo contrario en magnitud pico:

- **Por unidad de RONI, El Niño tiene la respuesta más grande**: |β|máx =
  11.71 (h=8) contra |β|máx = 7.31 de La Niña (h=15) — razón 0.62x
  (`outputs/sequia/irf_asimetrica/04_magnitud_evento_tipico.csv`).
- **El Niño invierte de signo dentro de su propio horizonte**: más sequía
  en h=0–3, alivio en h=7–10
  (`outputs/sequia/irf_asimetrica/01_irf_nino_vs_nina.png`). Firma
  consistente con la geografía estacional descrita en el Punto 1 del
  análisis original (El Niño seca el sur en verano, humedece el norte en
  invierno) agregada a nivel nacional — un promedio nacional que cambia de
  signo en el tiempo porque el patrón espacial subyacente también cambia.
- **La Niña es menor por unidad, pero monótona**, y se sostiene sobre
  episodios ~60% más largos que los de El Niño.

**La reconciliación con el 2.5x descriptivo**: el efecto por **evento
completo** (convolución de la IRF con la duración típica del episodio, no
solo el pico por unidad) recupera esa magnitud —
**razón 2.21x en h=8**
(`outputs/sequia/irf_asimetrica/05_efecto_evento_completo.csv`) — vía un
mecanismo de **autocancelación de El Niño**: como su respuesta cambia de
signo dentro de su propia duración, un episodio completo de El Niño se
resta parcialmente a sí mismo. La Niña, al ser monótona, se acumula sin
cancelarse. Los dos hechos —pico por unidad más grande en El Niño, efecto
por evento más grande en La Niña— son compatibles, no contradictorios: son
la misma IRF vista con y sin la duración del episodio.

**Caveats obligatorios — van pegados al resultado, no en nota al pie:**

- **n efectivo = 7 episodios El Niño / 10 La Niña**, no 280 meses. Este es
  el mismo problema de la trampa (a).
- **Los p-valores del Wald tratan el mes como unidad de inferencia** →
  optimistas por la misma pseudo-replicación. No se ha corrido todavía la
  versión con inferencia correcta (ver "siguiente paso" abajo).
- **El efecto-por-evento es un cálculo de punto, sin bandas de error.** Es
  sensible al horizonte elegido (la razón |Niña|/|Niño| oscila entre 0.05x
  y 2.5x según el horizonte —
  ver `outputs/sequia/irf_asimetrica/05_efecto_evento_completo.csv`
  completo, no solo h=8) y a si se usa la duración mediana o media de
  episodio para la convolución.

**Siguiente paso obligado para quien retome:** estudio de eventos con
**inferencia por permutación a nivel episodio** (ya contemplado en el plan
original del proyecto, no es un cambio de alcance). Es lo que le pone
inferencia estadística correcta a todo el resultado de esta sección —
mientras no se corra, la sección 6 es una descripción robusta con soporte
descriptivo fuerte, no una prueba de hipótesis con la unidad de muestra
correcta.

**Pasos posteriores, en orden:**
1. Replicar el mismo ejercicio de asimetría en IGAE.
2. Descomponer el canal completo RONI → sequía → IGAE.
3. Bajar al panel estatal — el Punto 1 sugiere que la señal regional
   (el patrón geográfico estacional que produce la inversión de signo de
   El Niño) vive ahí y se pierde al agregar a nivel nacional.

## 7. Contexto operativo

Los análisis se razonaron en conversación con Claude y se ejecutaron vía
Claude Code; el detalle exacto de cada corrida (parámetros, decisiones,
resultados intermedios) está en los scripts de `scripts/` y sus salidas en
`outputs/`, no en este README — este documento es el mapa, no el detalle.

La actualización de los datos fuente y el dashboard de monitoreo viven
**fuera** de esta carpeta: `automatizacion/` y la raíz del proyecto. Ver
`OPERACION_Y_ACTUALIZACION.md` (raíz del proyecto) para cómo mantener
`inputs/` al día.
