"""Identidad visual Actinver, reutilizable por las figuras que NO son mapas.

Los mapas coropléticos (scripts/enso_maps.py) ya tienen su propio estilo
validado y no usan este módulo. Este módulo es para todo lo demás: series de
tiempo, descomposición STL, barras, distribuciones, diagnósticos.

Paleta, tamaños y tipografía fijados por especificación de marca (no se
derivaron de una imagen de referencia).
"""

import textwrap

import matplotlib as mpl

# --- Paleta oficial -----------------------------------------------------

GOLD = "#B6A269"
NAVY = "#041E42"
CHARCOAL = "#222A35"
TEAL = "#339989"
BLUE = "#0F6FF5"
RED = "#F8696B"
GRID_GRIS = "#E2E8F0"

# Mapeo semántico de fase ENSO. Consistente con el RdBu_r de enso_maps.py:
# rojo = por encima de Neutral (El Niño), azul = por debajo (La Niña).
# SLOT PARAMETRIZADO: Neutral en CHARCOAL. Alternativa si se ve demasiado
# pesado como línea/relleno central: un gris medio, ej. "#8A94A6".
PHASE_COLORS = {
    "El Niño": RED,
    "Neutral": CHARCOAL,
    "La Niña": BLUE,
}

# Ciclo categórico para gráficas sin fases (comparar variables, estados, etc.).
# GOLD se reserva como acento/resaltado (línea de tendencia, barra destacada,
# anotación) — por eso no es el primer color del ciclo ni de PHASE_COLORS.
CATEGORICAL_CYCLE = [NAVY, GOLD, TEAL, BLUE, RED]

# --- Dimensiones ----------------------------------------------------------

CM = 1 / 2.54

# SLOT PARAMETRIZADO: proporción por defecto de figura.
# Apaisada: series de tiempo / STL que recorren 1985-2026 en el eje X.
FIGSIZE_LARGA = (14 * CM, 12 * CM)
# Vertical: barras, distribuciones, diagnósticos compactos (sin eje temporal largo).
FIGSIZE_CORTA = (9 * CM, 12 * CM)

DPI = 300


def pick_figsize(kind: str) -> tuple:
    """Devuelve FIGSIZE_LARGA o FIGSIZE_CORTA según kind ('larga' | 'corta')."""
    if kind == "larga":
        return FIGSIZE_LARGA
    if kind == "corta":
        return FIGSIZE_CORTA
    raise ValueError(f"kind debe ser 'larga' o 'corta', recibido: {kind!r}")


# --- Tipografía y jerarquía ------------------------------------------------

# SLOT PARAMETRIZADO: tipografía exacta de marca. 'DejaVu Sans' es la sans
# grotesca que trae matplotlib por defecto (no depende de fuentes instaladas
# en el sistema, así que el estilo es reproducible en cualquier máquina). Si
# Actinver tiene una tipografía de marca instalada aquí, cambiar solo esta
# constante — el resto del módulo no depende de cuál sea.
FONT_FAMILY = "DejaVu Sans"

FONT_SIZE_TITULO = 11
FONT_SIZE_SUBTITULO = 9
FONT_SIZE_EJES = 8
FONT_SIZE_TICKS = 7.5
FONT_SIZE_FUENTE = 6.5

COLOR_SUBTITULO = CHARCOAL
COLOR_FUENTE = "#6b6b6b"

FUENTE_DEFECTO = "Actinver con información de CONAGUA y NOAA"


def apply_actinver_style():
    """Configura rcParams globales de matplotlib con la identidad Actinver.

    Llamar UNA vez al inicio de cada script que genere figuras no-mapa,
    antes de crear cualquier figura.
    """
    mpl.rcParams.update({
        "font.family": FONT_FAMILY,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
        "savefig.dpi": DPI,
        "axes.facecolor": "white",
        "axes.edgecolor": CHARCOAL,
        "axes.linewidth": 0.7,
        "axes.grid": True,
        "axes.axisbelow": True,
        "axes.labelsize": FONT_SIZE_EJES,
        "axes.labelcolor": CHARCOAL,
        "axes.titlesize": FONT_SIZE_TITULO,
        "axes.titlecolor": NAVY,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.labelsize": FONT_SIZE_TICKS,
        "ytick.labelsize": FONT_SIZE_TICKS,
        "xtick.color": CHARCOAL,
        "ytick.color": CHARCOAL,
        "grid.color": GRID_GRIS,
        "grid.linewidth": 0.6,
        "grid.linestyle": "-",
        "legend.fontsize": FONT_SIZE_TICKS,
        # Fondo blanco semi-opaco (no transparente): en gráficas de series de
        # tiempo densas la leyenda casi siempre queda flotando sobre la propia
        # línea de datos en algún punto (ej. un pico de El Niño bajo "upper
        # left"). Sin fondo, el texto se mezcla con la línea; con fondo blanco
        # tapa limpiamente lo que hay debajo en vez de superponerse.
        "legend.frameon": True,
        "legend.facecolor": "white",
        "legend.framealpha": 0.92,
        "legend.edgecolor": GRID_GRIS,
        "axes.prop_cycle": mpl.cycler(color=CATEGORICAL_CYCLE),
    })
    mpl.rcParams["axes.grid.axis"] = "y"


def format_actinver_axes(ax, title=None, subtitle=None, source=None, legend_handles=None, legend_ncol=1):
    """Aplica la identidad visual Actinver a UN eje.

    Diseñada para llamarse por-eje, así que sirve igual para una figura de un
    solo panel que para subplots (ej. STL: original+tendencia arriba, residuo
    abajo — cada ax se formatea con su propia llamada). `title`/`subtitle` se
    dibujan pegados encima del eje que reciben, así que en una figura de
    varios paneles normalmente solo el panel superior lleva `title` (el
    título general de la figura) y los paneles siguientes van sin título o
    con un `subtitle` corto propio. `source` (pie de fuente) normalmente solo
    se pasa una vez, en el panel inferior/último de la figura.

    `legend_handles`: si se pasa, dibuja la leyenda ARRIBA del eje (fuera del
    área de datos) en vez de con ax.legend(loc=...) — en series de tiempo
    densas (ej. ONI/RONI, que oscila en todo el rango de fechas) no existe
    una esquina "vacía" garantizada, así que cualquier leyenda dentro del
    área de trazo eventualmente tapa algún pico. Se mide con el renderer real
    (fig.canvas.draw() + get_window_extent) para apilar subtítulo/título
    encima sin importar cuántas columnas/filas ocupe.
    """
    ax.grid(axis="y", color=GRID_GRIS, linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(CHARCOAL)
    ax.spines["bottom"].set_color(CHARCOAL)
    ax.spines["left"].set_linewidth(0.7)
    ax.spines["bottom"].set_linewidth(0.7)
    ax.tick_params(colors=CHARCOAL, labelsize=FONT_SIZE_TICKS)
    ax.xaxis.label.set_color(CHARCOAL)
    ax.yaxis.label.set_color(CHARCOAL)
    ax.xaxis.label.set_fontsize(FONT_SIZE_EJES)
    ax.yaxis.label.set_fontsize(FONT_SIZE_EJES)

    # title/subtitle/source se dibujan con fig.text() en coordenadas de FIGURA
    # (no de eje): se anclan a la posición real del eje (ax.get_position(),
    # ya resuelta por el GridSpec). Esto evita dos problemas:
    # 1. Espaciado que dependa de qué tan alto/bajo sea ese panel en particular
    #    (varía entre subplots con distinto height_ratio) — se usan márgenes
    #    absolutos fijos, no fracciones del alto del propio eje.
    # 2. Títulos largos que se salgan del ancho del panel — se envuelven
    #    (textwrap) al ancho real del eje en puntos, calculado a partir del
    #    tamaño de la figura, así que un panel angosto (ej. FIGSIZE_CORTA)
    #    envuelve antes que uno ancho (FIGSIZE_LARGA).
    fig = ax.figure
    bbox = ax.get_position()
    fig_w_in, fig_h_in = fig.get_size_inches()

    def _envolver(texto, fontsize, negrita=False):
        ancho_eje_pt = bbox.width * fig_w_in * 72
        factor_char = 0.60 if negrita else 0.50
        max_chars = max(int(ancho_eje_pt / (fontsize * factor_char)), 12)
        return textwrap.fill(texto, width=max_chars)

    def _alto_linea_fig(fontsize, n_lineas=1):
        return (fontsize * 1.35 * n_lineas / 72) / fig_h_in

    # Orden de abajo hacia arriba, pegado al eje: leyenda (si hay) -> subtítulo -> título.
    # Cada bloque se mide DESPUÉS de dibujarlo (salvo el primero, que usa un
    # margen fijo) para que el siguiente se apile justo encima sin overlap ni
    # huecos, sin importar cuántas líneas/columnas ocupe.
    y = bbox.y1 + 0.045
    if legend_handles:
        leyenda = fig.legend(
            handles=legend_handles, loc="lower left", bbox_to_anchor=(bbox.x0, y),
            bbox_transform=fig.transFigure, ncol=legend_ncol, borderaxespad=0,
        )
        fig.canvas.draw()
        leg_bbox = leyenda.get_window_extent(fig.canvas.get_renderer()).transformed(fig.transFigure.inverted())
        y = leg_bbox.y1 + 0.010
    if subtitle:
        fig.text(
            bbox.x0, y, _envolver(subtitle, FONT_SIZE_SUBTITULO),
            fontsize=FONT_SIZE_SUBTITULO, color=COLOR_SUBTITULO,
            ha="left", va="bottom",
        )
        y += _alto_linea_fig(FONT_SIZE_SUBTITULO) + 0.010
    if title:
        titulo_env = _envolver(title, FONT_SIZE_TITULO, negrita=True)
        fig.text(
            bbox.x0, y, titulo_env,
            fontsize=FONT_SIZE_TITULO, fontweight="bold", color=NAVY,
            ha="left", va="bottom",
        )
    if source:
        fig.text(
            bbox.x0, bbox.y0 - 0.11, f"Fuente: {source}",
            fontsize=FONT_SIZE_FUENTE, color=COLOR_FUENTE,
            ha="left", va="top",
        )

    return ax
