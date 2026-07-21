# -*- coding: utf-8 -*-
"""
Genera dashboard_enso.html: reporte estatico de una sola pagina, en espanol,
para lectura no tecnica (direccion). Combina el estado mas reciente de las
bases del proyecto ENSO en un solo archivo autocontenido (graficas embebidas
como imagenes base64, sin servidor ni internet para abrirse).

Regla de diseno: este script SOLO LEE archivos ya procesados. Nunca descarga
ni recalcula nada aguas arriba -- actualizar los datos es trabajo exclusivo
de actualizar_todo.py. Si una fuente falta o su ultimo dato tiene mas de
DIAS_LIMITE_FRESCURA dias de antiguedad, la seccion correspondiente muestra
una advertencia visible en amarillo (nunca se oculta).
"""
import base64
import io
import json
import re
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---------------------------------------------------------------------------
# Rutas (todas de solo lectura)
# ---------------------------------------------------------------------------
AUTOMATIZACION_DIR = Path(__file__).resolve().parent
ROOT = AUTOMATIZACION_DIR.parent
RONI_TIDY = ROOT / "enso-database" / "output" / "roni_tidy.csv"
SEQUIA_PANEL = ROOT / "monitor_sequia" / "data" / "processed" / "sequia_panel_area_v2.csv"
IGAE_PATH = ROOT / "igae_primario" / "data" / "processed" / "igae_primario.csv"
AVANCE_PATH = ROOT / "avance_agricola" / "data" / "processed" / "avance_panel.csv"
REPORTES_DIR = AUTOMATIZACION_DIR / "reportes"
OUTPUT_HTML = ROOT / "dashboard_enso.html"

HOY = datetime.now()
DIAS_LIMITE_FRESCURA = 60

MESES_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
            "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def fecha_es(fecha):
    fecha = pd.Timestamp(fecha)
    return f"{MESES_ES[fecha.month - 1]} {fecha.year}"


def dias_de_antiguedad(fecha):
    return (HOY - pd.Timestamp(fecha)).days


# ---------------------------------------------------------------------------
# Estilo matplotlib (paleta sobria -- ver skill dataviz de este proyecto)
# ---------------------------------------------------------------------------
COLOR_NINO = "#d03b3b"
COLOR_NINA = "#1c5cab"
COLOR_NEUTRAL = "#898781"
COLOR_LINEA = "#256abf"
COLOR_GRID = "#e1e0d9"
COLOR_AXIS = "#c3c2b7"
COLOR_TEXT_SEC = "#52514e"
COLOR_SURFACE = "#fcfcfb"
COLOR_INK = "#0b0b0b"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"],
    "axes.edgecolor": COLOR_AXIS,
    "axes.labelcolor": COLOR_TEXT_SEC,
    "xtick.color": "#898781",
    "ytick.color": "#898781",
    "text.color": COLOR_INK,
    "axes.grid": True,
    "grid.color": COLOR_GRID,
    "grid.linewidth": 0.7,
    "figure.facecolor": COLOR_SURFACE,
    "axes.facecolor": COLOR_SURFACE,
    "savefig.facecolor": COLOR_SURFACE,
    "font.size": 10,
})


def fig_a_base64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    codificado = base64.b64encode(buf.read()).decode("ascii")
    return f"data:image/png;base64,{codificado}"


def limpiar_ejes(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def caja_advertencia(mensaje):
    return f'<div class="advertencia"><span class="advertencia-icono">&#9888;</span> {mensaje}</div>'


def caja_fuente_faltante(nombre_archivo, seccion):
    return (
        f'<div class="advertencia"><span class="advertencia-icono">&#9888;</span> '
        f'No se encontro <code>{nombre_archivo}</code>. La seccion "{seccion}" no '
        f'puede mostrarse. Correr <code>ACTUALIZAR_DATOS.bat</code> y volver a generar '
        f'este dashboard.</div>'
    )


# ---------------------------------------------------------------------------
# Descarga de series (CSV) -- datos embebidos en el HTML, JS vainilla, sin
# red y sin dependencias externas (debe funcionar si el HTML se abre en otra
# maquina, p.ej. adjunto en un correo).
# ---------------------------------------------------------------------------
def serie_descarga_json(fechas, columnas_spec):
    """Arma el dict {"columnas": [...], "filas": [[...], ...]} para un boton
    de descarga. `columnas_spec` es una lista de (nombre, array_valores,
    formato_o_None) -- formato None trata el valor como texto (p.ej. la
    columna 'ciclo'); un str como "{:.2f}" formatea numeros con esa
    precision. NaN/None siempre se serializan como celda vacia."""
    columnas = ["fecha"] + [c[0] for c in columnas_spec]
    filas = []
    for i in range(len(fechas)):
        fila = [pd.Timestamp(fechas[i]).date().isoformat()]
        for _, arr, fmt in columnas_spec:
            v = arr[i]
            if pd.isna(v):
                fila.append("")
            elif fmt is None:
                fila.append(str(v))
            else:
                fila.append(fmt.format(v))
        filas.append(fila)
    return {"columnas": columnas, "filas": filas}


def bloque_descarga(id_datos, nombre_base, datos_dict, etiqueta="Descargar serie (CSV)"):
    """HTML de un boton de descarga + el <script type="application/json">
    con los datos embebidos que ese boton lee. El "</" de cualquier valor se
    escapa para que no pueda cerrar el <script> antes de tiempo."""
    payload = json.dumps(datos_dict, ensure_ascii=False).replace("</", "<\\/")
    return (
        f'<button type="button" class="btn-descarga" '
        f'onclick="descargarCSV(\'{id_datos}\', \'{nombre_base}\')">'
        f'&#11015; {etiqueta}</button>\n'
        f'<script type="application/json" id="{id_datos}">{payload}</script>'
    )


# JS compartido por todos los botones -- una sola definicion, embebida una
# sola vez al final del documento (ver main()).
JS_DESCARGA = """
function descargarCSV(idDatos, nombreBase) {
  var el = document.getElementById(idDatos);
  if (!el) { return; }
  var datos = JSON.parse(el.textContent);
  var hoy = new Date();
  var fechaGen = hoy.getFullYear() + "-" + String(hoy.getMonth() + 1).padStart(2, "0")
    + "-" + String(hoy.getDate()).padStart(2, "0");
  var lineas = [];
  lineas.push("# Generado del dashboard ENSO el " + fechaGen + " \\u2014 fuente: Proyecto ENSO Actinver");
  lineas.push(datos.columnas.join(","));
  for (var i = 0; i < datos.filas.length; i++) {
    lineas.push(datos.filas[i].join(","));
  }
  var csv = lineas.join("\\r\\n");
  var blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  var url = URL.createObjectURL(blob);
  var a = document.createElement("a");
  a.href = url;
  a.download = nombreBase + "_" + fechaGen + ".csv";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
}
"""


# ---------------------------------------------------------------------------
# Seccion 1 + 2: Semaforo ENSO y grafica RONI (ultimos 5 anios)
# ---------------------------------------------------------------------------
# Umbrales y ventana minima replicados de enso-database/scripts/events.py
NINO_THRESHOLD = 0.5
NINA_THRESHOLD = -0.5
MIN_CONSECUTIVE = 5


def construir_seccion_roni():
    print("[INFO] Seccion 1-2: semaforo ENSO / RONI")
    if not RONI_TIDY.exists():
        html = (
            '<section class="tarjeta"><h2>1. Semaforo ENSO</h2>'
            + caja_fuente_faltante("enso-database/output/roni_tidy.csv", "Semaforo ENSO")
            + "</section>"
        )
        return html, None

    df = pd.read_csv(RONI_TIDY, parse_dates=["date_approx"]).sort_values("date_approx").reset_index(drop=True)
    ultimo = df.iloc[-1]
    valor = float(ultimo["roni"])
    fecha = ultimo["date_approx"]

    advertencias = []
    antiguedad = dias_de_antiguedad(fecha)
    if antiguedad > DIAS_LIMITE_FRESCURA:
        advertencias.append(caja_advertencia(
            f"El ultimo dato de RONI es de {fecha_es(fecha)} ({antiguedad} dias de "
            f"antiguedad, por encima del limite de {DIAS_LIMITE_FRESCURA} dias). "
            f"El RONI se construye con ventana trimestral movil, por lo que un "
            f"rezago de 2-3 meses puede ser normal; confirmar contra "
            f"enso-database antes de escalar."
        ))

    if valor >= NINO_THRESHOLD:
        fase, clase = "EL NINO", "nino"
    elif valor <= NINA_THRESHOLD:
        fase, clase = "LA NINA", "nina"
    else:
        fase, clase = "NEUTRAL", "neutral"

    # racha trailing: mismo criterio de umbral que events.py, aplicado hacia
    # atras desde el ultimo dato (puede seguir abierta, por lo que no
    # necesariamente aparece ya como evento cerrado en roni_events.csv)
    valores = df["roni"].values
    if valor >= NINO_THRESHOLD:
        cond = lambda x: x >= NINO_THRESHOLD
    elif valor <= NINA_THRESHOLD:
        cond = lambda x: x <= NINA_THRESHOLD
    else:
        cond = None

    racha = 0
    if cond is not None:
        for x in reversed(valores):
            if cond(x):
                racha += 1
            else:
                break

    if racha >= MIN_CONSECUTIVE:
        estado_racha = "EVENTO OFICIAL EN CURSO"
    elif racha >= 3:
        estado_racha = f"Posible fase en formacion (racha de {racha} trimestres)"
    else:
        plural = "s" if racha != 1 else ""
        estado_racha = f"Sin evento oficial en curso (racha actual: {racha} trimestre{plural})"

    # grafica: ultimos 5 anios
    corte = fecha - pd.DateOffset(years=5)
    serie = df[df["date_approx"] >= corte]

    fig, ax = plt.subplots(figsize=(9, 3.2))
    ax.plot(serie["date_approx"], serie["roni"], color=COLOR_INK, linewidth=1.7, zorder=3)
    ax.axhline(NINO_THRESHOLD, color=COLOR_NINO, linestyle=":", linewidth=1.1)
    ax.axhline(NINA_THRESHOLD, color=COLOR_NINA, linestyle=":", linewidth=1.1)
    ax.axhline(0, color=COLOR_AXIS, linewidth=0.8)
    ax.fill_between(serie["date_approx"], serie["roni"], NINO_THRESHOLD,
                     where=(serie["roni"] >= NINO_THRESHOLD), color=COLOR_NINO,
                     alpha=0.28, interpolate=True, linewidth=0)
    ax.fill_between(serie["date_approx"], serie["roni"], NINA_THRESHOLD,
                     where=(serie["roni"] <= NINA_THRESHOLD), color=COLOR_NINA,
                     alpha=0.28, interpolate=True, linewidth=0)
    ax.set_title("RONI, ultimos 5 anios", fontsize=11, color=COLOR_INK, loc="left")
    limpiar_ejes(ax)
    img_roni = fig_a_base64(fig)

    datos_roni = serie_descarga_json(df["date_approx"].values, [("roni", df["roni"].values, "{:.2f}")])
    descarga_roni = bloque_descarga("datos-descarga-roni", "roni_mensual", datos_roni)

    html = f"""
    <section class="tarjeta">
      <h2>1. Semaforo ENSO</h2>
      {''.join(advertencias)}
      <div class="semaforo {clase}">
        <div class="semaforo-fase">{fase}</div>
        <div class="semaforo-valor">RONI&nbsp;=&nbsp;{valor:+.2f}</div>
        <div class="semaforo-fecha">Dato al corte de {fecha_es(fecha)}</div>
      </div>
      <div class="semaforo-racha">{estado_racha}</div>

      <h2>2. RONI &mdash; ultimos 5 anios</h2>
      <img src="{img_roni}" alt="RONI, ultimos 5 anios">
      <p class="pie-grafica">
        Zona roja: RONI &ge; +0.5 (El Nino). Zona azul: RONI &le; -0.5 (La Nina).
        Evento oficial declarado cuando la racha en zona alcanza {MIN_CONSECUTIVE}
        trimestres consecutivos (mismo criterio de enso-database/roni_events.csv).
      </p>
      {descarga_roni}
    </section>
    """
    return html, fecha


# ---------------------------------------------------------------------------
# Seccion 3: Estado de sequia (reconstruida desde sequia_panel_area_v2.csv con
# la MISMA ponderacion por superficie estatal usada en
# analisis-enso/scripts/diagnostico_sequia_02d.py)
# ---------------------------------------------------------------------------
AREA_KM2 = {
    "Aguascalientes": 5616, "Baja California": 71446, "Baja California Sur": 73909,
    "Campeche": 57507, "Coahuila de Zaragoza": 151595, "Colima": 5627,
    "Chiapas": 73311, "Chihuahua": 247087, "Ciudad de México": 1495,
    "Durango": 123317, "Guanajuato": 30491, "Guerrero": 63596, "Hidalgo": 20846,
    "Jalisco": 78588, "Estado de México": 22351, "Michoacán de Ocampo": 58599,
    "Morelos": 4893, "Nayarit": 27621, "Nuevo León": 64220, "Oaxaca": 93952,
    "Puebla": 34251, "Querétaro de Arteaga": 11684, "Quintana Roo": 44705,
    "San Luis Potosí": 60983, "Sinaloa": 57377, "Sonora": 179355, "Tabasco": 24738,
    "Tamaulipas": 80249, "Tlaxcala": 3997, "Veracruz de Ignacio de la Llave": 71820,
    "Yucatán": 39612, "Zacatecas": 75539,
}

MEDIDAS_SEQUIA = ["dsci", "ext_D0mas", "int_D2mas"]
NOMBRES_SEQUIA = {
    "dsci": "DSCI &mdash; indice compuesto de sequia (0-500)",
    "ext_D0mas": "% de superficie en sequia, D0 o mas severo",
    "int_D2mas": "% de superficie en sequia severa+, D2 o mas",
}


def promedio_ponderado(g, col):
    vals = g[col]
    w = g["peso_area_km2"]
    mask = vals.notna()
    if mask.sum() == 0:
        return np.nan
    return float((vals[mask] * w[mask]).sum() / w[mask].sum())


def construir_seccion_sequia():
    print("[INFO] Seccion 3: estado de sequia")
    if not SEQUIA_PANEL.exists():
        html = (
            '<section class="tarjeta"><h2>3. Estado de sequia</h2>'
            + caja_fuente_faltante("monitor_sequia/data/processed/sequia_panel_area_v2.csv", "Estado de sequia")
            + "</section>"
        )
        return html, None

    df = pd.read_csv(SEQUIA_PANEL, parse_dates=["fecha"])
    df["peso_area_km2"] = df["entidad"].map(AREA_KM2)

    nacional = (
        df.groupby("fecha")
        .apply(lambda g: pd.Series({m: promedio_ponderado(g, m) for m in MEDIDAS_SEQUIA}))
        .sort_index()
    )
    nacional.index.name = "fecha"

    ultima_fecha = nacional.index.max()
    advertencias = []
    antiguedad = dias_de_antiguedad(ultima_fecha)
    if antiguedad > DIAS_LIMITE_FRESCURA:
        advertencias.append(caja_advertencia(
            f"El ultimo dato de sequia nacional es de {fecha_es(ultima_fecha)} "
            f"({antiguedad} dias de antiguedad, por encima del limite de "
            f"{DIAS_LIMITE_FRESCURA} dias)."
        ))

    tarjetas = []
    for m in MEDIDAS_SEQUIA:
        serie_m = nacional[m].dropna()
        actual = serie_m.iloc[-1]
        n = len(serie_m)
        menor = int((serie_m.values < actual).sum())
        igual = int((serie_m.values == actual).sum())
        pct = (menor + 0.5 * igual) / n * 100
        if pct < 45:
            interpretacion = "menos seco que la mayoria de la historia"
        elif pct > 55:
            interpretacion = "mas seco que la mayoria de la historia"
        else:
            interpretacion = "cerca de la mediana historica"
        anio_ini, anio_fin = serie_m.index.min().year, serie_m.index.max().year
        tarjetas.append(f"""
        <div class="stat-tile">
          <div class="stat-nombre">{NOMBRES_SEQUIA[m]}</div>
          <div class="stat-valor">{actual:.1f}</div>
          <div class="stat-detalle">Percentil {pct:.0f} de la historia {anio_ini}-{anio_fin}
            &mdash; {interpretacion}</div>
        </div>
        """)

    corte = ultima_fecha - pd.DateOffset(years=3)
    serie3 = nacional[nacional.index >= corte]

    fig, axes = plt.subplots(3, 1, figsize=(9, 7.2), sharex=True)
    for ax, m in zip(axes, MEDIDAS_SEQUIA):
        ax.plot(serie3.index, serie3[m], color=COLOR_LINEA, linewidth=1.8)
        ax.set_title(NOMBRES_SEQUIA[m].replace("&mdash;", "-"), fontsize=10, loc="left", color=COLOR_INK)
        limpiar_ejes(ax)
    fig.suptitle("Sequia nacional, ultimos 3 anios (promedio ponderado por superficie estatal)",
                 fontsize=11, x=0.01, ha="left")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    img_sequia = fig_a_base64(fig)

    datos_sequia = serie_descarga_json(nacional.index.values, [
        ("dsci", nacional["dsci"].values, "{:.2f}"),
        ("ext_D0mas", nacional["ext_D0mas"].values, "{:.2f}"),
        ("int_D2mas", nacional["int_D2mas"].values, "{:.2f}"),
    ])
    descarga_sequia = bloque_descarga("datos-descarga-sequia", "sequia_nacional_ponderada", datos_sequia)

    html = f"""
    <section class="tarjeta">
      <h2>3. Estado de sequia</h2>
      {''.join(advertencias)}
      <div class="grid-stats">
        {''.join(tarjetas)}
      </div>
      <img src="{img_sequia}" alt="Series nacionales de sequia, ultimos 3 anios">
      <p class="pie-grafica">
        Agregacion nacional: promedio de las 32 entidades ponderado por superficie
        estatal (km2, INEGI) &mdash; misma metodologia que
        analisis-enso/scripts/diagnostico_sequia_02d.py.
      </p>
      {descarga_sequia}
    </section>
    """
    return html, ultima_fecha


# ---------------------------------------------------------------------------
# Seccion 4: Sector primario (IGAE)
# ---------------------------------------------------------------------------
def construir_seccion_igae():
    print("[INFO] Seccion 4: sector primario (IGAE)")
    if not IGAE_PATH.exists():
        html = (
            '<section class="tarjeta"><h2>4. Sector primario (IGAE)</h2>'
            + caja_fuente_faltante("igae_primario/data/processed/igae_primario.csv", "Sector primario")
            + "</section>"
        )
        return html, None

    df = pd.read_csv(IGAE_PATH, parse_dates=["fecha"]).sort_values("fecha").reset_index(drop=True)
    ultimo = df.iloc[-1]
    fecha_ultima = ultimo["fecha"]
    valor_ultimo = float(ultimo["igae_primario_desest"])

    advertencias = []
    antiguedad = dias_de_antiguedad(fecha_ultima)
    if antiguedad > DIAS_LIMITE_FRESCURA:
        advertencias.append(caja_advertencia(
            f"El ultimo dato de IGAE primario es de {fecha_es(fecha_ultima)} "
            f"({antiguedad} dias de antiguedad, por encima del limite de "
            f"{DIAS_LIMITE_FRESCURA} dias)."
        ))

    fecha_anio_ant = fecha_ultima - pd.DateOffset(years=1)
    fila_ant = df[df["fecha"] == fecha_anio_ant]
    if len(fila_ant):
        valor_ant = float(fila_ant["igae_primario_desest"].iloc[0])
        variacion = (valor_ultimo / valor_ant - 1) * 100
        texto_variacion = f"{variacion:+.1f}% respecto a {fecha_es(fecha_anio_ant)}"
    else:
        texto_variacion = "sin dato comparable de hace 12 meses"

    corte = fecha_ultima - pd.DateOffset(years=3)
    serie3 = df[df["fecha"] >= corte]

    fig, ax = plt.subplots(figsize=(9, 3.2))
    ax.plot(serie3["fecha"], serie3["igae_primario_desest"], color=COLOR_LINEA, linewidth=1.8)
    ax.set_title("IGAE primario, ultimos 3 anios (desestacionalizado)", fontsize=11, loc="left", color=COLOR_INK)
    limpiar_ejes(ax)
    img_igae = fig_a_base64(fig)

    datos_igae = serie_descarga_json(df["fecha"].values, [
        ("igae_primario_desest", df["igae_primario_desest"].values, "{:.3f}"),
    ])
    descarga_igae = bloque_descarga("datos-descarga-igae", "igae_primario", datos_igae)

    html = f"""
    <section class="tarjeta">
      <h2>4. Sector primario (IGAE)</h2>
      {''.join(advertencias)}
      <div class="grid-stats">
        <div class="stat-tile">
          <div class="stat-nombre">IGAE primario, ultimo dato ({fecha_es(fecha_ultima)})</div>
          <div class="stat-valor">{valor_ultimo:.1f}</div>
          <div class="stat-detalle">Variacion anual: {texto_variacion}</div>
        </div>
      </div>
      <img src="{img_igae}" alt="IGAE primario, ultimos 3 anios">
      {descarga_igae}
    </section>
    """
    return html, fecha_ultima


# ---------------------------------------------------------------------------
# Seccion 5: Superficie del ciclo en curso (texto, sin grafica)
# ---------------------------------------------------------------------------
NOMBRES_CICLO = {"OI": "Otono-Invierno", "PV": "Primavera-Verano"}


def construir_seccion_superficie():
    print("[INFO] Seccion 5: superficie del ciclo en curso")
    if not AVANCE_PATH.exists():
        html = (
            '<section class="tarjeta"><h2>5. Superficie del ciclo en curso</h2>'
            + caja_fuente_faltante("avance_agricola/data/processed/avance_panel.csv", "Superficie del ciclo en curso")
            + "</section>"
        )
        return html, None

    df = pd.read_csv(AVANCE_PATH, parse_dates=["fecha_corte"])
    ultima_fecha = df["fecha_corte"].max()

    advertencias = []
    antiguedad = dias_de_antiguedad(ultima_fecha)
    if antiguedad > DIAS_LIMITE_FRESCURA:
        advertencias.append(caja_advertencia(
            f"El ultimo corte de avance agricola es de {fecha_es(ultima_fecha)} "
            f"({antiguedad} dias de antiguedad, por encima del limite de "
            f"{DIAS_LIMITE_FRESCURA} dias)."
        ))

    nacional = df.groupby(["fecha_corte", "ciclo"])["sup_sembrada_ha"].sum(min_count=1).reset_index()
    fecha_prev = ultima_fecha - pd.DateOffset(years=1)

    # serie completa de flujo (sembrada + cosechada + siniestrada) para el
    # boton de descarga -- agregacion nacional por (fecha_corte, ciclo),
    # 2018-actual (todo el rango de avance_panel.csv)
    nacional_flujo = (
        df.groupby(["fecha_corte", "ciclo"])[["sup_sembrada_ha", "sup_cosechada_ha", "sup_siniestrada_ha"]]
        .sum(min_count=1)
        .reset_index()
        .sort_values(["fecha_corte", "ciclo"])
    )

    lineas = []
    for ciclo in ["OI", "PV"]:
        sub = nacional[nacional["ciclo"] == ciclo]
        actual = sub[sub["fecha_corte"] == ultima_fecha]
        previa = sub[sub["fecha_corte"] == fecha_prev]
        nombre = NOMBRES_CICLO[ciclo]
        if len(actual) and len(previa):
            v_actual = actual["sup_sembrada_ha"].iloc[0]
            v_previa = previa["sup_sembrada_ha"].iloc[0]
            variacion = (v_actual / v_previa - 1) * 100
            lineas.append(
                f'<li><strong>{ciclo} ({nombre}):</strong> '
                f'{v_actual/1000:,.1f} mil ha sembradas acumuladas a {fecha_es(ultima_fecha)}, '
                f'{variacion:+.1f}% vs mismo corte de {fecha_prev.year} '
                f'({v_previa/1000:,.1f} mil ha).</li>'
            )
        else:
            lineas.append(
                f'<li><strong>{ciclo} ({nombre}):</strong> sin corte comparable de '
                f'{fecha_prev.year} para calcular variacion.</li>'
            )

    datos_superficie = serie_descarga_json(nacional_flujo["fecha_corte"].values, [
        ("ciclo", nacional_flujo["ciclo"].values, None),
        ("sembrada_ha", nacional_flujo["sup_sembrada_ha"].values, "{:.1f}"),
        ("cosechada_ha", nacional_flujo["sup_cosechada_ha"].values, "{:.1f}"),
        ("siniestrada_ha", nacional_flujo["sup_siniestrada_ha"].values, "{:.1f}"),
    ])
    descarga_superficie = bloque_descarga("datos-descarga-superficie", "avance_agricola_nacional", datos_superficie)

    html = f"""
    <section class="tarjeta">
      <h2>5. Superficie del ciclo en curso</h2>
      {''.join(advertencias)}
      <ul class="lista-superficie">
        {''.join(lineas)}
      </ul>
      <p class="pie-grafica">Superficie sembrada nacional acumulada del ciclo agricola
      (suma de todas las entidades y modalidades, Riego + Temporal).</p>
      {descarga_superficie}
    </section>
    """
    return html, ultima_fecha


# ---------------------------------------------------------------------------
# Seccion 6: Hallazgo del proyecto (texto fijo)
# ---------------------------------------------------------------------------
def construir_seccion_hallazgo():
    return """
    <section class="tarjeta hallazgo">
      <h2>6. Hallazgo del proyecto</h2>
      <p>
        Los choques de ENSO afectan la extension de sequia en Mexico con un
        rezago de ~8 meses. El efecto es asimetrico: El Nino y La Nina no son
        espejo &mdash; difieren en magnitud y estructura temporal.
      </p>
      <p class="hallazgo-detalle">
        Detalle metodologico y salvedades: analisis-enso/README.md
      </p>
    </section>
    """


# ---------------------------------------------------------------------------
# Seccion 7: Pie de pagina
# ---------------------------------------------------------------------------
def leer_ultimas_fechas_reporte():
    fechas = {}
    nombre_reporte = None
    if REPORTES_DIR.exists():
        reportes = sorted(REPORTES_DIR.glob("reporte_actualizacion_*.txt"))
        if reportes:
            ultimo = reportes[-1]
            nombre_reporte = ultimo.name
            texto = ultimo.read_text(encoding="utf-8")
            patron = re.compile(r"^([A-Za-z0-9_\-]+)\s*\|\s*(\S+)\s*\|\s*([0-9]{4}-[0-9]{2}(?:-[0-9]{2})?)\s*\|")
            for linea in texto.splitlines():
                m = patron.match(linea)
                if m:
                    base, _estado, fecha = m.groups()
                    fechas[base.strip()] = fecha.strip()
    return fechas, nombre_reporte


def construir_pie(fecha_roni, fecha_sequia, fecha_igae, fecha_avance):
    fechas_reporte, nombre_reporte = leer_ultimas_fechas_reporte()

    def texto_fecha(clave_reporte, fecha_viva):
        if clave_reporte in fechas_reporte:
            return fechas_reporte[clave_reporte]
        if fecha_viva is not None:
            return pd.Timestamp(fecha_viva).date().isoformat()
        return "sin dato"

    filas = [
        ("RONI (enso-database)", texto_fecha("enso-database", fecha_roni)),
        ("Sequia (monitor_sequia)", texto_fecha("monitor_sequia", fecha_sequia)),
        ("IGAE primario (igae_primario)", texto_fecha("igae_primario", fecha_igae)),
        ("Avance agricola (avance_agricola)", texto_fecha("avance_agricola", fecha_avance)),
    ]
    filas_html = "".join(f"<li><strong>{n}:</strong> {f}</li>" for n, f in filas)
    fuente_nota = (
        f"Fechas tomadas de reportes/{nombre_reporte}." if nombre_reporte
        else "Fechas tomadas directamente de cada archivo (no se encontro reporte de actualizacion)."
    )

    return f"""
    <footer class="pie">
      <p>Generado el {HOY.strftime('%d')} de {MESES_ES[HOY.month - 1]} de {HOY.year} a las {HOY.strftime('%H:%M')}.</p>
      <ul class="pie-fechas">{filas_html}</ul>
      <p class="pie-nota">{fuente_nota}</p>
      <p class="pie-instruccion">
        Para actualizar: doble clic en <code>ACTUALIZAR_DATOS.bat</code>, luego
        <code>GENERAR_DASHBOARD.bat</code> (ambos en la raiz del proyecto).
      </p>
    </footer>
    """


# ---------------------------------------------------------------------------
# Ensamblado final
# ---------------------------------------------------------------------------
CSS = """
* { box-sizing: border-box; }
body {
  margin: 0;
  padding: 0;
  background: #f9f9f7;
  color: #0b0b0b;
  font-family: "Segoe UI", Arial, sans-serif;
  line-height: 1.45;
}
.pagina { max-width: 900px; margin: 0 auto; padding: 32px 24px 64px; }
.encabezado { margin-bottom: 8px; }
.encabezado h1 { font-size: 26px; margin: 0 0 4px; }
.encabezado .subtitulo { color: #52514e; font-size: 14px; margin: 0 0 24px; }
h2 { font-size: 17px; margin: 0 0 14px; color: #0b0b0b; }
.tarjeta {
  background: #fcfcfb;
  border: 1px solid rgba(11,11,11,0.10);
  border-radius: 10px;
  padding: 22px 24px;
  margin-bottom: 20px;
}
img { max-width: 100%; height: auto; display: block; margin: 4px 0; }
.pie-grafica { font-size: 12.5px; color: #52514e; margin-top: 6px; }
.advertencia {
  background: #fff6df;
  border-left: 4px solid #fab219;
  color: #6b4d06;
  padding: 10px 14px;
  border-radius: 4px;
  font-size: 13.5px;
  margin-bottom: 14px;
}
.advertencia-icono { color: #b8860b; }
.advertencia code, .tarjeta code { background: rgba(11,11,11,0.06); padding: 1px 5px; border-radius: 3px; font-size: 12.5px; }
.semaforo {
  border-radius: 12px;
  padding: 24px 28px;
  margin: 4px 0 10px;
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 18px;
}
.semaforo.nino { background: #d03b3b; color: #ffffff; }
.semaforo.nina { background: #1c5cab; color: #ffffff; }
.semaforo.neutral { background: #e1e0d9; color: #0b0b0b; }
.semaforo-fase { font-size: 32px; font-weight: 700; letter-spacing: 0.5px; }
.semaforo-valor { font-size: 19px; }
.semaforo-fecha { font-size: 14px; opacity: 0.85; }
.semaforo-racha { font-size: 14px; color: #52514e; margin-bottom: 4px; }
.grid-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}
.stat-tile {
  background: #f9f9f7;
  border: 1px solid rgba(11,11,11,0.08);
  border-radius: 8px;
  padding: 14px 16px;
}
.stat-nombre { font-size: 12.5px; color: #52514e; margin-bottom: 6px; }
.stat-valor { font-size: 26px; font-weight: 700; font-variant-numeric: tabular-nums; }
.stat-detalle { font-size: 12.5px; color: #52514e; margin-top: 4px; }
.lista-superficie { margin: 0; padding-left: 20px; font-size: 14.5px; }
.lista-superficie li { margin-bottom: 8px; }
.hallazgo { background: #f2f1ec; }
.hallazgo p { font-size: 15px; }
.hallazgo-detalle { font-size: 13px; color: #52514e; }
.pie { margin-top: 28px; font-size: 12.5px; color: #52514e; border-top: 1px solid rgba(11,11,11,0.10); padding-top: 16px; }
.pie-fechas { list-style: none; padding: 0; margin: 8px 0; }
.pie-fechas li { display: inline-block; margin-right: 18px; }
.pie-nota { font-style: italic; }
.pie-instruccion code { background: rgba(11,11,11,0.06); padding: 1px 5px; border-radius: 3px; }
.btn-descarga {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-top: 12px;
  padding: 8px 14px;
  background: #f2f1ec;
  border: 1px solid rgba(11,11,11,0.15);
  border-radius: 6px;
  color: #0b0b0b;
  font-size: 13px;
  font-family: inherit;
  cursor: pointer;
}
.btn-descarga:hover { background: #e7e5dd; }
.btn-descarga:active { background: #dbd9d0; }
"""


def main():
    print("[INFO] Generando dashboard_enso.html ...")

    peso_antes_kb = OUTPUT_HTML.stat().st_size / 1024 if OUTPUT_HTML.exists() else None

    html_roni, fecha_roni = construir_seccion_roni()
    html_sequia, fecha_sequia = construir_seccion_sequia()
    html_igae, fecha_igae = construir_seccion_igae()
    html_superficie, fecha_avance = construir_seccion_superficie()
    html_hallazgo = construir_seccion_hallazgo()
    html_pie = construir_pie(fecha_roni, fecha_sequia, fecha_igae, fecha_avance)

    documento = f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Proyecto ENSO -- Estado y monitoreo</title>
<style>{CSS}</style>
</head>
<body>
<div class="pagina">
  <div class="encabezado">
    <h1>Proyecto ENSO &mdash; Estado y monitoreo</h1>
    <p class="subtitulo">Reporte estatico generado localmente a partir de datos ya procesados. No requiere internet.</p>
  </div>
  {html_roni}
  {html_sequia}
  {html_igae}
  {html_superficie}
  {html_hallazgo}
  {html_pie}
</div>
<script>{JS_DESCARGA}</script>
</body>
</html>
"""

    OUTPUT_HTML.write_text(documento, encoding="utf-8")
    peso_despues_kb = len(documento.encode("utf-8")) / 1024
    if peso_antes_kb is not None:
        print(f"[INFO] Peso de dashboard_enso.html: {peso_antes_kb:.0f} KB -> {peso_despues_kb:.0f} KB "
              f"(+{peso_despues_kb - peso_antes_kb:.0f} KB)")
    else:
        print(f"[INFO] Peso de dashboard_enso.html: {peso_despues_kb:.0f} KB (no habia version previa)")
    print(f"[INFO] Listo: {OUTPUT_HTML} ({peso_despues_kb:.0f} KB)")


if __name__ == "__main__":
    main()
