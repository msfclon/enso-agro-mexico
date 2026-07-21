"""Mapas de anomalías ENSO en estilo "House View" corporativo (tipo reporte financiero).

Lee output/anomalias_tmed_enso.csv y output/anomalias_prec_enso.csv (generados
por enso_analysis.py) y data/shapefiles/mexico_estados.geojson (generado por
get_shapefile.py).

Genera UNA figura por (variable x estación x fase) = 16 figuras: 2 variables x
4 estaciones x 2 fases (El Niño, La Niña). Cada figura tiene dos bloques
lado a lado:
- Izquierda: mapa coroplético de México, con el NÚMERO de ranking (1-32) sobre
  cada estado en vez del valor.
- Derecha: ranking de barras horizontales de esos mismos 32 estados, ordenado
  descendente, con el mismo número y el valor exacto.

Ambos bloques comparten el mismo colormap divergente (RdBu_r, centrado en 0
vía TwoSlopeNorm) y la misma escala simétrica ±max(|valor|), porque son
anomalías respecto a Neutral: el cero tiene significado (= sin cambio) y debe
quedar exactamente al centro de la escala de color.

Guarda los 16 PNG en output/maps/ como mapa_{variable}_{estacion}_{fase}.png.
"""

import geopandas as gpd
import matplotlib.patheffects as path_effects
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm
from matplotlib.gridspec import GridSpec
from matplotlib.lines import Line2D

from common import OUTPUT_DIR, ROOT_DIR, VARIABLES, Variable, ensure_dirs, get_logger

logger = get_logger("enso_maps", "enso_maps.log")

SHAPEFILE_PATH = ROOT_DIR / "data" / "shapefiles" / "mexico_estados.geojson"
MAPS_DIR = OUTPUT_DIR / "maps"

# Nombre de estado en el GeoJSON no siempre coincide con el usado en los CSV
# tidy de CONAGUA/SMN (ver get_shapefile.py). El GeoJSON ya generado por ese
# script trae la columna normalizada como "estado"; este mapeo es un respaldo
# por si se usa un GeoJSON crudo con la columna original "name".
NOMBRES_EQUIVALENTES = {"México": "Estado de México"}

CM = 1 / 2.54
FIGSIZE = (21 * CM, 12 * CM)
DPI = 300

ESTACIONES = ["Invierno", "Primavera", "Verano", "Otoño"]
SUFIJO_ESTACION = {"Invierno": "invierno", "Primavera": "primavera", "Verano": "verano", "Otoño": "otono"}

# (nombre para título, columna de la anomalía, sufijo de archivo)
FASES = [("El Niño", "anomalia_nino", "nino"), ("La Niña", "anomalia_nina", "nina")]

# Sustantivo/estimador usados en título y subtítulo de cada variable.
SUSTANTIVO = {"tmed": "temperatura", "prec": "precipitación"}
ESTIMADOR_NOMBRE = {"tmed": "media", "prec": "mediana"}
NOMBRE_ARCHIVO_VARIABLE = {"tmed": "temperatura", "prec": "precipitacion"}

COLOR_GRIS = "#6b6b6b"
COLOR_LINEA = "#cfcfcf"

# Colormap divergente por variable (el norm -- TwoSlopeNorm centrado en 0 --
# no cambia entre variables, solo esto). Temperatura: RdBu_r, rojo=cálido/
# positivo, azul=frío/negativo. Precipitación: RdBu (sin "_r", invertido
# respecto a temperatura) -- azul=más lluvia/positivo, rojo=menos lluvia/
# negativo, más intuitivo para el público (azul se asocia con agua). Esto
# solo reasigna qué color le toca a cada extremo del rango; los valores y
# su signo no se tocan.
CMAP_POR_VARIABLE = {
    "tmed": plt.get_cmap("RdBu_r"),
    "prec": plt.get_cmap("RdBu"),
}

# Estados pequeños del centro cuyos centroides quedan demasiado cerca entre sí
# (CDMX/Morelos/Tlaxcala/Puebla): en vez del centroide real, el número se
# dibuja desplazado (dx, dy en grados) con una línea guía delgada de vuelta
# al centroide, para que no se encimen entre sí ni con sus vecinos.
OFFSETS_ETIQUETA = {
    "Estado de México": (-0.85, 0.55),
    "Ciudad de México": (-0.50, -0.55),
    "Morelos": (-0.05, -1.00),
    "Tlaxcala": (0.60, 0.25),
    "Puebla": (0.95, -0.40),
}
COLOR_GUIA = "#555555"


def cargar_shapefile() -> gpd.GeoDataFrame:
    gdf = gpd.read_file(SHAPEFILE_PATH)
    if "estado" not in gdf.columns and "name" in gdf.columns:
        gdf = gdf.rename(columns={"name": "estado"})
        gdf["estado"] = gdf["estado"].replace(NOMBRES_EQUIVALENTES)
    return gdf


def luminancia_relativa(color_rgba) -> float:
    r, g, b = color_rgba[:3]
    return 0.299 * r + 0.587 * g + 0.114 * b


def construir_norm(valores: pd.Series) -> TwoSlopeNorm:
    extremo = valores.abs().max(skipna=True)
    if not extremo or pd.isna(extremo):
        extremo = 0.1
    return TwoSlopeNorm(vmin=-extremo, vcenter=0, vmax=extremo)


def construir_datos_fase(gdf: gpd.GeoDataFrame, anomalias: pd.DataFrame, estacion: str, columna: str) -> gpd.GeoDataFrame:
    """Une geometrías con la anomalía de estacion/fase y calcula el ranking 1..32 (1 = valor más alto)."""
    datos_estacion = anomalias[anomalias["estacion"] == estacion]
    mapa = gdf.merge(datos_estacion, on="estado", how="left")
    mapa["ranking"] = mapa[columna].rank(ascending=False, method="first")
    return mapa


def dibujar_mapa(ax, mapa: gpd.GeoDataFrame, columna: str, norm: TwoSlopeNorm, cmap):
    ax.set_facecolor("white")
    mapa.plot(
        column=columna, ax=ax, cmap=cmap, norm=norm,
        edgecolor="white", linewidth=0.5,
        missing_kwds={"color": "#e8e8e8", "edgecolor": "white", "linewidth": 0.5},
    )

    for _, fila in mapa.iterrows():
        valor = fila[columna]
        if pd.isna(valor):
            continue
        centroide = fila.geometry.centroid
        estado = fila["estado"]
        etiqueta = f"{int(fila['ranking'])}"

        if estado in OFFSETS_ETIQUETA:
            # Clúster de estados chicos: número desplazado + línea guía al centroide real,
            # con contorno blanco para que se lea sin importar qué color quede debajo.
            dx, dy = OFFSETS_ETIQUETA[estado]
            x_etq, y_etq = centroide.x + dx, centroide.y + dy
            ax.plot([centroide.x, x_etq], [centroide.y, y_etq], color=COLOR_GUIA, linewidth=0.35, zorder=2.5)
            ax.plot(centroide.x, centroide.y, marker="o", markersize=1.0, color=COLOR_GUIA, zorder=2.5)
            texto = ax.text(
                x_etq, y_etq, etiqueta, fontsize=4.5, fontweight="bold", color="black",
                ha="center", va="center", zorder=3,
            )
            texto.set_path_effects([path_effects.withStroke(linewidth=1.1, foreground="white")])
        else:
            color_relleno = cmap(norm(valor))
            color_texto = "white" if luminancia_relativa(color_relleno) < 0.5 else "black"
            ax.text(
                centroide.x, centroide.y, etiqueta,
                fontsize=4.5, fontweight="bold", color=color_texto,
                ha="center", va="center", zorder=3,
            )

    ax.axis("off")


def dibujar_ranking(ax, mapa: gpd.GeoDataFrame, columna: str, norm: TwoSlopeNorm, cmap):
    datos = mapa.dropna(subset=[columna]).sort_values(columna, ascending=False).reset_index(drop=True)
    n = len(datos)
    y = np.arange(n)[::-1]  # ranking 1 arriba, n abajo

    colores = [cmap(norm(v)) for v in datos[columna]]
    ax.barh(y, datos[columna], color=colores, height=0.55, zorder=2)
    ax.axvline(0, color="#999999", linewidth=0.5, zorder=1)

    # El eje X se ajusta al rango REAL de los datos (no al rango simétrico del
    # color): son cosas distintas. El color debe ser simétrico (±0 comparable),
    # pero si el rango de valores es muy asimétrico (ej. +60 / -8), forzar un
    # eje X simétrico deja la mitad del panel vacía. El color de cada barra
    # sigue viniendo del mismo `norm` simétrico que el mapa.
    minimo = min(0, datos[columna].min())
    maximo = max(0, datos[columna].max())
    rango = maximo - minimo
    margen = max(rango * 0.10, 0.1)

    for pos, (_, fila) in zip(y, datos.iterrows()):
        valor = fila[columna]
        etiqueta = f"{int(fila['ranking'])}-{fila['estado']}"
        # Etiqueta "N-Estado": columna fija a la izquierda del eje (coords de eje en x, datos en y).
        ax.text(
            -0.02, pos, etiqueta, fontsize=4.3, ha="right", va="center",
            transform=ax.get_yaxis_transform(), clip_on=False,
        )
        # Valor al final de la barra, del lado en que la barra crece.
        x_valor = valor + margen * 0.3 if valor >= 0 else valor - margen * 0.3
        alineacion = "left" if valor >= 0 else "right"
        ax.text(x_valor, pos, f"{valor:.1f}", fontsize=4.3, ha=alineacion, va="center")

    ax.set_ylim(-0.6, n - 0.4)
    ax.set_xlim(minimo - margen, maximo + margen)
    ax.axis("off")


def dibujar_encabezado(fig, variable: Variable, fase_nombre: str, estacion: str):
    sustantivo = SUSTANTIVO[variable.clave]
    estimador = ESTIMADOR_NOMBRE[variable.clave]

    fig.text(
        0.045, 0.94, f"Anomalía de {sustantivo} — {fase_nombre}, {estacion}",
        fontsize=9.5, fontweight="bold", ha="left", va="top", color="#1a1a1a",
    )
    fig.text(
        0.045, 0.865,
        f"{variable.unidad} respecto al régimen Neutral · 1985–2026 · estimador: {estimador}",
        fontsize=6, ha="left", va="top", color=COLOR_GRIS,
    )
    fig.add_artist(Line2D([0.045, 0.955], [0.83, 0.83], color=COLOR_LINEA, linewidth=0.7, transform=fig.transFigure))
    fig.text(
        0.045, 0.025, "Fuente: Actinver con información de CONAGUA y NOAA.",
        fontsize=5, ha="left", va="bottom", color=COLOR_GRIS,
    )


def generar_figura(variable: Variable, estacion: str, fase_nombre: str, columna: str, gdf: gpd.GeoDataFrame, anomalias: pd.DataFrame, destino):
    mapa = construir_datos_fase(gdf, anomalias, estacion, columna)
    norm = construir_norm(mapa[columna])
    cmap = CMAP_POR_VARIABLE[variable.clave]

    fig = plt.figure(figsize=FIGSIZE, dpi=DPI)
    fig.patch.set_facecolor("white")

    gs = GridSpec(1, 2, figure=fig, width_ratios=[2.1, 1], wspace=0.26, left=0.045, right=0.97, top=0.76, bottom=0.05)
    ax_mapa = fig.add_subplot(gs[0])
    ax_ranking = fig.add_subplot(gs[1])

    dibujar_mapa(ax_mapa, mapa, columna, norm, cmap)
    dibujar_ranking(ax_ranking, mapa, columna, norm, cmap)
    dibujar_encabezado(fig, variable, fase_nombre, estacion)

    destino.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destino, dpi=DPI, facecolor="white", bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    logger.info(f"Figura guardada en {destino}")


def procesar_variable(variable: Variable, gdf: gpd.GeoDataFrame):
    entrada = OUTPUT_DIR / variable.anomalias_enso_csv
    if not entrada.exists():
        logger.error(f"[{variable.clave}] No existe {entrada}. Ejecuta primero enso_analysis.py.")
        return

    anomalias = pd.read_csv(entrada)
    nombre_archivo_variable = NOMBRE_ARCHIVO_VARIABLE[variable.clave]

    for estacion in ESTACIONES:
        for fase_nombre, columna, sufijo_fase in FASES:
            nombre_archivo = f"mapa_{nombre_archivo_variable}_{SUFIJO_ESTACION[estacion]}_{sufijo_fase}.png"
            generar_figura(variable, estacion, fase_nombre, columna, gdf, anomalias, MAPS_DIR / nombre_archivo)


def main():
    ensure_dirs()
    MAPS_DIR.mkdir(parents=True, exist_ok=True)

    if not SHAPEFILE_PATH.exists():
        logger.error(f"No existe {SHAPEFILE_PATH}. Ejecuta primero get_shapefile.py.")
        return

    gdf = cargar_shapefile()

    for variable in VARIABLES.values():
        procesar_variable(variable, gdf)


if __name__ == "__main__":
    main()
