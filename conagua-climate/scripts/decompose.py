"""Descomposición STL nacional (promedio simple por estado) de cada variable.

Para cada variable en common.VARIABLES (temperatura media, precipitación),
lee output/{variable.tidy_csv}, excluye la fila "Nacional" (para no mezclar
el agregado oficial con el promedio calculado aquí), promedia variable.columna
entre todos los estados por año/mes, y aplica STL (periodo=12, robust=True)
sobre la serie mensual continua desde enero de 1985 hasta el último mes con
datos completos. Genera:

- output/{variable.grafica_stl} : serie + tendencia (panel único; el panel
  de residuo se quitó de la gráfica por pedido del usuario, aunque el
  residuo se sigue calculando y guardando en el CSV).
- output/{variable.desest_csv} : año, mes, {prefijo}_original, tendencia,
  estacionalidad, residuo.
"""

import matplotlib.pyplot as plt
import pandas as pd
from statsmodels.tsa.seasonal import STL

from actinver_style import CHARCOAL, FIGSIZE_LARGA, FUENTE_DEFECTO, GOLD, apply_actinver_style, format_actinver_axes
from common import OUTPUT_DIR, VARIABLES, Variable, ensure_dirs, get_logger

logger = get_logger("decompose", "decompose.log")

PERIODO_ESTACIONAL = 12

apply_actinver_style()


def construir_serie_promedio(tidy: pd.DataFrame, columna: str) -> pd.Series:
    """Promedio simple de `columna` entre estados (excluye 'Nacional'), como serie mensual continua."""
    sin_nacional = tidy[tidy["estado"] != "Nacional"]
    promedio = (
        sin_nacional.groupby(["anio", "mes"])[columna]
        .mean()
        .reset_index()
        .sort_values(["anio", "mes"])
    )

    fechas = pd.to_datetime(
        promedio["anio"].astype(str) + "-" + promedio["mes"].astype(str) + "-01"
    )
    serie = pd.Series(promedio[columna].values, index=fechas).asfreq("MS")

    # Recorta los meses finales sin dato aún (año en curso) para tener una serie continua.
    ultimo_valido = serie.last_valid_index()
    serie = serie.loc[:ultimo_valido]

    if serie.isna().any():
        faltantes = serie[serie.isna()].index.tolist()
        raise ValueError(f"La serie tiene huecos internos que STL no puede manejar: {faltantes}")

    return serie


def aplicar_stl(serie: pd.Series):
    stl = STL(serie, period=PERIODO_ESTACIONAL, robust=True)
    return stl.fit()


def graficar(serie: pd.Series, resultado, destino, variable: Variable):
    fig = plt.figure(figsize=FIGSIZE_LARGA)
    gs = fig.add_gridspec(1, 1, top=0.72, bottom=0.20, left=0.15, right=0.97)
    ax = fig.add_subplot(gs[0])

    ax.plot(serie.index, serie.values, color=CHARCOAL, linewidth=1.1, label="Original")
    ax.plot(serie.index, resultado.trend, color=GOLD, linewidth=1.4, label="Tendencia")
    ax.set_ylabel(f"{variable.nombre} ({variable.unidad})")
    ax.set_xlabel("Fecha")
    legend_handles = [
        plt.Line2D([0], [0], color=CHARCOAL, linewidth=1.1, label="Original"),
        plt.Line2D([0], [0], color=GOLD, linewidth=1.4, label="Tendencia"),
    ]
    format_actinver_axes(
        ax,
        title=f"{variable.nombre} nacional — serie y tendencia STL",
        subtitle=f"Promedio por estado, {variable.unidad} · 1985–2026",
        source=FUENTE_DEFECTO,
        legend_handles=legend_handles, legend_ncol=2,
    )

    fig.savefig(destino, dpi=300, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)


def construir_tabla_resultado(serie: pd.Series, resultado, columna_original: str) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "anio": serie.index.year,
            "mes": serie.index.month,
            columna_original: serie.values,
            "tendencia": resultado.trend.values,
            "estacionalidad": resultado.seasonal.values,
            "residuo": resultado.resid.values,
        }
    )


def procesar_variable(variable: Variable):
    entrada = OUTPUT_DIR / variable.tidy_csv
    if not entrada.exists():
        logger.error(f"[{variable.clave}] No existe {entrada}. Ejecuta primero process.py.")
        return

    tidy = pd.read_csv(entrada)
    serie = construir_serie_promedio(tidy, variable.columna)
    logger.info(
        f"[{variable.clave}] Serie mensual construida: {serie.index[0].date()} a "
        f"{serie.index[-1].date()} ({len(serie)} meses)."
    )

    resultado = aplicar_stl(serie)

    grafica = OUTPUT_DIR / variable.grafica_stl
    graficar(serie, resultado, grafica, variable)
    logger.info(f"[{variable.clave}] Gráfica guardada en {grafica}")

    tabla = construir_tabla_resultado(serie, resultado, f"{variable.prefijo}_original")
    salida_csv = OUTPUT_DIR / variable.desest_csv
    tabla.to_csv(salida_csv, index=False, encoding="utf-8-sig")
    logger.info(f"[{variable.clave}] CSV desestacionalizado guardado en {salida_csv}")


def main():
    ensure_dirs()
    for variable in VARIABLES.values():
        procesar_variable(variable)


if __name__ == "__main__":
    main()
