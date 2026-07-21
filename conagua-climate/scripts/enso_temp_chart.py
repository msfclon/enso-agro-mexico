"""Combina las gráficas de ENSO (ONI y RONI) con las series climáticas nacionales.

Lee output/{tmed,prec}_promedio_desestacionalizado.csv (este proyecto,
generado por decompose.py) y {oni,roni}_tidy.csv / {oni,roni}_events.csv del
proyecto hermano enso-database. Para cada combinación de índice ENSO
(ONI/RONI) y variable climática (temperatura/precipitación) genera una
figura de dos paneles apilados que comparten el eje X (1985-2026):

- Panel superior: el índice ENSO, igual a la gráfica de enso-database
  (línea negra, relleno rojo/azul por umbral ±0.5, líneas punteadas en
  ±0.5, fondo gris).
- Panel inferior: la serie original de la variable, con los periodos
  El Niño / La Niña del CSV de eventos correspondiente sombreados vía
  axvspan (alpha=0.15, zorder=0, detrás de la línea). La línea del panel
  inferior se dibuja encima (zorder=2).

(La variante de residuo STL como panel inferior se eliminó por pedido del
usuario — ya no se genera.)

Además de cada combinada, se generan los 2 paneles por separado (mismo
contenido/función de dibujo, cada uno en su propia figura de 14x12cm, sin
bbox_inches="tight" para conservar el tamaño exacto).

Guarda, por cada una de las 4 combinaciones (índice x variable):
- output/enso_vs_temperatura.png / enso_vs_lluvia.png (ONI)
- output/enso_vs_temperatura_roni.png / enso_vs_lluvia_roni.png (RONI)
- output/enso_vs_{temperatura,lluvia}_{oni,roni}_panel.png (panel superior solo)
- output/enso_vs_{temperatura,lluvia}_{oni,roni}_nacional_panel.png (panel inferior solo)
"""

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

from actinver_style import (
    FIGSIZE_LARGA, FUENTE_DEFECTO, PHASE_COLORS,
    apply_actinver_style, format_actinver_axes,
)
from common import OUTPUT_DIR, ROOT_DIR, VARIABLES as VARIABLES_CLIMA, ensure_dirs, get_logger

logger = get_logger("enso_temp_chart", "enso_temp_chart.log")

apply_actinver_style()

# Proyecto hermano: la base de datos ENSO vive en un directorio independiente,
# hermano de conagua-climate/ dentro de la raiz del Proyecto ENSO.
ENSO_DB_OUTPUT = ROOT_DIR.parent / "enso-database" / "output"

ANIO_INICIO = 1985
ANIO_FIN = 2026

# Mapeo semántico de fase ENSO (rojo=El Niño, azul=La Niña, charcoal=Neutral/línea base).
COLOR_EL_NINO = PHASE_COLORS["El Niño"]
COLOR_LA_NINA = PHASE_COLORS["La Niña"]
COLOR_LINEA_BASE = PHASE_COLORS["Neutral"]

# Configuración de cada índice ENSO: archivos fuente y título del panel superior.
INDICES = [
    {
        "clave": "oni",
        "columna": "oni",
        "etiqueta": "ONI",
        "tidy_csv": ENSO_DB_OUTPUT / "oni_tidy.csv",
        "events_csv": ENSO_DB_OUTPUT / "oni_events.csv",
        "titulo_superior": "El Niño Southern Oscillation (ENSO) — Oceanic Niño Index (ONI)",
    },
    {
        "clave": "roni",
        "columna": "roni",
        "etiqueta": "RONI",
        "tidy_csv": ENSO_DB_OUTPUT / "roni_tidy.csv",
        "events_csv": ENSO_DB_OUTPUT / "roni_events.csv",
        "titulo_superior": "El Niño Southern Oscillation (ENSO) — Relative Oceanic Niño Index (RONI)",
    },
]

# Sustantivo usado en títulos/ejes de cada variable climática.
SUSTANTIVO = {"tmed": "temperatura", "prec": "precipitación"}

# Nombre del archivo de salida por (índice, variable).
OUTPUT_FILENAMES = {
    ("oni", "tmed"): "enso_vs_temperatura.png",
    ("oni", "prec"): "enso_vs_lluvia.png",
    ("roni", "tmed"): "enso_vs_temperatura_roni.png",
    ("roni", "prec"): "enso_vs_lluvia_roni.png",
}

# Nombre base (sin índice) usado para los archivos de panel individual.
NOMBRE_BASE_VARIABLE = {"tmed": "temperatura", "prec": "lluvia"}


def nombres_panel_individual(clave_indice: str, clave_variable: str) -> tuple:
    """Nombres de los 2 PNG de panel individual para una combinación índice x variable.

    El índice se incluye en AMBOS nombres (también en el panel inferior/
    "nacional"): el sombreado de eventos El Niño/La Niña viene de
    oni_events.csv o roni_events.csv según el índice, así que el panel
    inferior de la combo ONI y el de la combo RONI son contenido distinto
    -- si no se distinguieran en el nombre, uno sobrescribiría al otro.
    """
    base = NOMBRE_BASE_VARIABLE[clave_variable]
    panel_indice = f"enso_vs_{base}_{clave_indice}_panel.png"
    panel_variable = f"enso_vs_{base}_{clave_indice}_nacional_panel.png"
    return panel_indice, panel_variable


def cargar_indice(tidy_csv: Path, columna: str) -> pd.DataFrame:
    df = pd.read_csv(tidy_csv, parse_dates=["date_approx"])
    mask = (df["date_approx"].dt.year >= ANIO_INICIO) & (df["date_approx"].dt.year <= ANIO_FIN)
    return df.loc[mask, ["date_approx", columna]].sort_values("date_approx").reset_index(drop=True)


def cargar_eventos(events_csv: Path) -> pd.DataFrame:
    df = pd.read_csv(events_csv, parse_dates=["start_date", "end_date"])
    inicio, fin = pd.Timestamp(f"{ANIO_INICIO}-01-01"), pd.Timestamp(f"{ANIO_FIN}-12-31")
    mask = (df["end_date"] >= inicio) & (df["start_date"] <= fin)
    return df.loc[mask].reset_index(drop=True)


def cargar_serie_variable(variable) -> pd.DataFrame:
    """Lee output/{variable.desest_csv} (generado por decompose.py) y arma la columna 'fecha'."""
    df = pd.read_csv(OUTPUT_DIR / variable.desest_csv)
    df["fecha"] = pd.to_datetime(df["anio"].astype(str) + "-" + df["mes"].astype(str) + "-01")
    mask = (df["anio"] >= ANIO_INICIO) & (df["anio"] <= ANIO_FIN)
    return df.loc[mask].sort_values("fecha").reset_index(drop=True)


def graficar_indice(ax, datos: pd.DataFrame, columna: str, etiqueta: str, titulo: str):
    """Panel del índice ENSO: relleno rojo/azul por umbral ±0.5, línea del índice en CHARCOAL."""
    valores = datos[columna]
    el_nino = np.where(valores >= 0.5, valores, np.nan)
    la_nina = np.where(valores <= -0.5, valores, np.nan)

    ax.fill_between(
        datos["date_approx"], el_nino, 0, where=~np.isnan(el_nino),
        color=COLOR_EL_NINO, alpha=0.6, linewidth=0,
    )
    ax.fill_between(
        datos["date_approx"], la_nina, 0, where=~np.isnan(la_nina),
        color=COLOR_LA_NINA, alpha=0.6, linewidth=0,
    )

    ax.axhline(0, color=COLOR_LINEA_BASE, linewidth=0.8, linestyle="-")
    ax.axhline(0.5, color=COLOR_LINEA_BASE, linewidth=0.7, linestyle="--", alpha=0.4)
    ax.axhline(-0.5, color=COLOR_LINEA_BASE, linewidth=0.7, linestyle="--", alpha=0.4)

    ax.plot(datos["date_approx"], valores, color=COLOR_LINEA_BASE, linewidth=1.2)

    ax.set_ylim(-3, 3)
    ax.set_ylabel(f"{etiqueta} (°C)")

    legend_handles = [
        Patch(facecolor=COLOR_LA_NINA, alpha=0.6, label="La Niña"),
        Patch(facecolor=COLOR_EL_NINO, alpha=0.6, label="El Niño"),
        plt.Line2D([0], [0], color=COLOR_LINEA_BASE, linewidth=1.2, label=etiqueta),
    ]
    format_actinver_axes(ax, title=titulo, legend_handles=legend_handles, legend_ncol=3)


def graficar_serie_original(ax, datos: pd.DataFrame, columna: str, eventos: pd.DataFrame,
                             titulo: str, ylabel: str, etiqueta_linea: str):
    """Panel con la serie original de una variable, con los periodos ENSO sombreados detrás."""
    for _, evento in eventos.iterrows():
        color = COLOR_EL_NINO if evento["event_type"] == "El Nino" else COLOR_LA_NINA
        ax.axvspan(evento["start_date"], evento["end_date"], color=color, alpha=0.15, linewidth=0, zorder=0)

    ax.plot(datos["fecha"], datos[columna], color=COLOR_LINEA_BASE, linewidth=1.2, label=etiqueta_linea, zorder=2)

    ax.set_ylabel(ylabel)
    ax.set_xlabel("Fecha")
    legend_handles = [plt.Line2D([0], [0], color=COLOR_LINEA_BASE, linewidth=1.2, label=etiqueta_linea)]
    format_actinver_axes(ax, title=titulo, source=FUENTE_DEFECTO, legend_handles=legend_handles)


def construir_figura(datos_indice: pd.DataFrame, columna: str, etiqueta: str, titulo_superior: str,
                      dibujar_panel_inferior, destino: Path):
    """Arma la figura de dos paneles (índice ENSO arriba + panel inferior dado) y la guarda."""
    fig = plt.figure(figsize=FIGSIZE_LARGA)
    gs = fig.add_gridspec(2, 1, height_ratios=[1, 1], hspace=1.05, top=0.68, bottom=0.20, left=0.15, right=0.97)
    ax_superior = fig.add_subplot(gs[0])
    ax_inferior = fig.add_subplot(gs[1], sharex=ax_superior)

    graficar_indice(ax_superior, datos_indice, columna, etiqueta, titulo_superior)
    dibujar_panel_inferior(ax_inferior)

    ax_inferior.xaxis.set_major_locator(mdates.YearLocator(10))
    ax_inferior.xaxis.set_minor_locator(mdates.YearLocator(5))
    ax_inferior.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    plt.setp(ax_superior.get_xticklabels(), visible=False)

    ax_superior.set_xlim(pd.Timestamp(f"{ANIO_INICIO}-01-01"), pd.Timestamp(f"{ANIO_FIN}-12-31"))

    fig.savefig(destino, dpi=300, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    logger.info(f"Gráfica guardada en {destino}")


# Márgenes de GridSpec ajustados para minimizar el blanco sobrante alrededor
# del contenido, medido empíricamente (bounding box de píxeles no blancos)
# sobre las 8 figuras ya generadas. Dos presets porque el panel RONI/ONI
# (título de 2 líneas + leyenda de 3 columnas) necesita más espacio arriba
# que el panel "nacional" (título de 1 línea + leyenda de 1 columna, pero con
# pie de fuente abajo, que ya deja poco margen inferior de por sí).
MARGENES_PANEL_INDICE = dict(top=0.82, bottom=0.08, left=0.10, right=0.99)
MARGENES_PANEL_NACIONAL = dict(top=0.86, bottom=0.14, left=0.10, right=0.99)


def construir_figura_individual(dibujar_panel, destino: Path, con_xlabel: bool = False, margenes: dict = None):
    """Arma UN panel como figura independiente (14x12cm, FIGSIZE_LARGA) y la guarda.

    Márgenes fijos vía GridSpec (mismo mecanismo que subplots_adjust) en vez
    de bbox_inches="tight", para conservar el tamaño físico exacto.
    """
    if margenes is None:
        margenes = MARGENES_PANEL_INDICE
    fig = plt.figure(figsize=FIGSIZE_LARGA)
    gs = fig.add_gridspec(1, 1, **margenes)
    ax = fig.add_subplot(gs[0])

    dibujar_panel(ax)

    ax.xaxis.set_major_locator(mdates.YearLocator(10))
    ax.xaxis.set_minor_locator(mdates.YearLocator(5))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.set_xlim(pd.Timestamp(f"{ANIO_INICIO}-01-01"), pd.Timestamp(f"{ANIO_FIN}-12-31"))
    if con_xlabel:
        ax.set_xlabel("Fecha")

    fig.savefig(destino, dpi=300)  # sin bbox_inches="tight": mantiene el tamaño fijo
    plt.close(fig)
    logger.info(f"Panel individual guardado en {destino}")


def generar_graficas_indice(config_indice: dict, series: dict, eventos: pd.DataFrame):
    datos_indice = cargar_indice(config_indice["tidy_csv"], config_indice["columna"])

    for clave_variable, variable in VARIABLES_CLIMA.items():
        datos_serie = series[clave_variable]
        sustantivo = SUSTANTIVO[clave_variable]
        columna_original = f"{variable.prefijo}_original"

        titulo_original = f"{variable.nombre} nacional (promedio por estado)"
        ylabel_original = f"{sustantivo.capitalize()} ({variable.unidad})"
        etiqueta_linea = f"{variable.nombre} nacional"

        construir_figura(
            datos_indice, config_indice["columna"], config_indice["etiqueta"], config_indice["titulo_superior"],
            lambda ax: graficar_serie_original(
                ax, datos_serie, columna_original, eventos, titulo_original, ylabel_original, etiqueta_linea,
            ),
            OUTPUT_DIR / OUTPUT_FILENAMES[(config_indice["clave"], clave_variable)],
        )

        nombre_panel_indice, nombre_panel_variable = nombres_panel_individual(config_indice["clave"], clave_variable)

        def dibujar_panel_indice(ax):
            graficar_indice(
                ax, datos_indice, config_indice["columna"], config_indice["etiqueta"], config_indice["titulo_superior"],
            )

        def dibujar_panel_variable(ax):
            graficar_serie_original(
                ax, datos_serie, columna_original, eventos, titulo_original, ylabel_original, etiqueta_linea,
            )

        construir_figura_individual(
            dibujar_panel_indice, OUTPUT_DIR / nombre_panel_indice,
            con_xlabel=True, margenes=MARGENES_PANEL_INDICE,
        )
        construir_figura_individual(
            dibujar_panel_variable, OUTPUT_DIR / nombre_panel_variable,
            con_xlabel=False, margenes=MARGENES_PANEL_NACIONAL,
        )


def main():
    ensure_dirs()

    faltantes = [
        OUTPUT_DIR / variable.desest_csv
        for variable in VARIABLES_CLIMA.values()
        if not (OUTPUT_DIR / variable.desest_csv).exists()
    ]
    if faltantes:
        for ruta in faltantes:
            logger.error(f"No existe {ruta}. Ejecuta primero decompose.py.")
        return

    series = {clave: cargar_serie_variable(variable) for clave, variable in VARIABLES_CLIMA.items()}

    for config_indice in INDICES:
        if not config_indice["tidy_csv"].exists():
            logger.error(f"No existe {config_indice['tidy_csv']}. Corre el pipeline de enso-database primero.")
            continue
        if not config_indice["events_csv"].exists():
            logger.error(f"No existe {config_indice['events_csv']}. Corre el pipeline de enso-database primero.")
            continue

        eventos = cargar_eventos(config_indice["events_csv"])
        generar_graficas_indice(config_indice, series, eventos)


if __name__ == "__main__":
    main()
