"""Clasifica los datos climáticos por fase ENSO (RONI) y estación del año,
y calcula promedios y anomalías por estado x estación x fase ENSO.

Para cada variable en common.VARIABLES (temperatura media, precipitación):

Paso 1 — Clasificación (output/{variable.clasificado_csv})
    Lee output/{variable.tidy_csv} y le agrega dos columnas:
    - fase_enso: "El Niño" / "La Niña" / "Neutral", según si el mes cae
      dentro de un periodo de roni_events.csv (proyecto hermano
      enso-database).
    - estacion: Invierno (12,1,2), Primavera (3,4,5), Verano (6,7,8),
      Otoño (9,10,11).

Paso 2 — Promedios (output/{variable.promedios_enso_csv})
    Agrupa por estado x estacion x fase_enso y calcula la tendencia central
    de variable.columna, aplicada por igual a los 3 grupos (Niño/Niña/Neutral):
    - Temperatura: siempre MEDIA (la temperatura mensual es ~simétrica).
    - Precipitación: MEDIA o MEDIANA según --estimador-precip (default
      mediana: la precipitación mensual es right-skewed —piso en 0, cola
      por eventos convectivos/ciclónicos— así que la media sobreestima "lo
      típico"; usar el mismo estimador en los 3 grupos evita reintroducir
      un sesgo de asimetría espurio en la resta de la anomalía).
    Se conserva también N (conteo de meses válidos) por celda.

Paso 3 — Anomalías (output/{variable.anomalias_enso_csv})
    Para cada estado x estacion, con el mismo estimador de Paso 2:
    anomalia_nino = central_nino - central_neutral
    anomalia_nina = central_nina - central_neutral

Al final imprime cuántos meses cayeron en cada fase ENSO en 1985-2026.

Uso:
    python scripts/enso_analysis.py                             # precipitación con mediana (default)
    python scripts/enso_analysis.py --estimador-precip media     # precipitación con media (comportamiento anterior)
    python scripts/enso_analysis.py --estimador-precip mediana   # explícito
"""

import argparse
from pathlib import Path

import pandas as pd

from common import OUTPUT_DIR, ROOT_DIR, VARIABLES, YEAR_END, YEAR_START, Variable, ensure_dirs, get_logger

logger = get_logger("enso_analysis", "enso_analysis.log")

# Proyecto hermano: la base de datos ENSO vive en un directorio independiente,
# hermano de conagua-climate/ dentro de la raiz del Proyecto ENSO.
RONI_EVENTS_CSV = ROOT_DIR.parent / "enso-database" / "output" / "roni_events.csv"

MES_A_ESTACION = {
    12: "Invierno", 1: "Invierno", 2: "Invierno",
    3: "Primavera", 4: "Primavera", 5: "Primavera",
    6: "Verano", 7: "Verano", 8: "Verano",
    9: "Otoño", 10: "Otoño", 11: "Otoño",
}

ETIQUETA_EVENTO = {"El Nino": "El Niño", "La Nina": "La Niña"}
FASES = ["El Niño", "La Niña", "Neutral"]

# Temperatura siempre usa media (serie ~simétrica); precipitación es configurable
# vía --estimador-precip (default mediana, ver docstring del módulo).
ESTIMADOR_TMED = "mean"
ESTIMADOR_CLI_A_PANDAS = {"media": "mean", "mediana": "median"}


def cargar_eventos_roni() -> pd.DataFrame:
    return pd.read_csv(RONI_EVENTS_CSV, parse_dates=["start_date", "end_date"])


def construir_calendario_fase_enso(eventos: pd.DataFrame, anio_inicio: int, anio_fin: int) -> pd.Series:
    """Serie mensual (index=fecha) con la fase ENSO de cada mes: 'El Niño', 'La Niña' o 'Neutral'."""
    fechas = pd.date_range(f"{anio_inicio}-01-01", f"{anio_fin}-12-01", freq="MS")
    fase = pd.Series("Neutral", index=fechas)

    for _, evento in eventos.iterrows():
        rango = pd.date_range(evento["start_date"], evento["end_date"], freq="MS")
        etiqueta = ETIQUETA_EVENTO[evento["event_type"]]
        fase.loc[fase.index.isin(rango)] = etiqueta

    return fase


def clasificar_variable(variable: Variable, fase_enso: pd.Series) -> pd.DataFrame | None:
    entrada = OUTPUT_DIR / variable.tidy_csv
    if not entrada.exists():
        logger.error(f"[{variable.clave}] No existe {entrada}. Ejecuta primero process.py.")
        return None

    tidy = pd.read_csv(entrada)
    fecha = pd.to_datetime(tidy["anio"].astype(str) + "-" + tidy["mes"].astype(str) + "-01")

    clasificado = tidy.copy()
    clasificado["fase_enso"] = fecha.map(fase_enso).fillna("Neutral")
    clasificado["estacion"] = clasificado["mes"].map(MES_A_ESTACION)

    salida = OUTPUT_DIR / variable.clasificado_csv
    clasificado.to_csv(salida, index=False, encoding="utf-8-sig")
    logger.info(f"[{variable.clave}] Clasificación guardada en {salida} ({len(clasificado)} filas)")

    return clasificado


def calcular_promedios(clasificado: pd.DataFrame, columna: str, estimador: str = "mean", incluir_n: bool = False) -> pd.DataFrame:
    """Tendencia central de `columna` por estado x estacion x fase_enso.

    `estimador` es "mean" o "median" (mismo estimador para los 3 grupos, por
    diseño: mezclar media y mediana entre grupos reintroduce un sesgo de
    asimetría espurio en la resta de la anomalía). Con incluir_n=True agrega
    la columna `n` (conteo de meses válidos usados por celda).
    """
    agrupado = clasificado.groupby(["estado", "estacion", "fase_enso"])[columna]
    resultado = agrupado.agg(estimador).rename(f"{columna}_promedio").reset_index()

    if incluir_n:
        conteo = agrupado.count().rename("n").reset_index()
        resultado = resultado.merge(conteo, on=["estado", "estacion", "fase_enso"])

    return resultado.sort_values(["estado", "estacion", "fase_enso"]).reset_index(drop=True)


def calcular_anomalias(promedios: pd.DataFrame, columna: str) -> pd.DataFrame:
    col_valor = f"{columna}_promedio"

    ancho = promedios.pivot_table(index=["estado", "estacion"], columns="fase_enso", values=col_valor).reset_index()
    ancho.columns.name = None
    ancho = ancho.rename(columns={"El Niño": "promedio_nino", "La Niña": "promedio_nina", "Neutral": "promedio_neutral"})

    for col in ["promedio_nino", "promedio_nina", "promedio_neutral"]:
        if col not in ancho.columns:
            ancho[col] = float("nan")

    ancho["anomalia_nino"] = ancho["promedio_nino"] - ancho["promedio_neutral"]
    ancho["anomalia_nina"] = ancho["promedio_nina"] - ancho["promedio_neutral"]

    columnas = ["estado", "estacion", "promedio_neutral", "promedio_nino", "promedio_nina", "anomalia_nino", "anomalia_nina"]

    if "n" in promedios.columns:
        n_ancho = promedios.pivot_table(index=["estado", "estacion"], columns="fase_enso", values="n").reset_index()
        n_ancho.columns.name = None
        n_ancho = n_ancho.rename(columns={"El Niño": "n_nino", "La Niña": "n_nina", "Neutral": "n_neutral"})
        ancho = ancho.merge(n_ancho, on=["estado", "estacion"], how="left")
        columnas += ["n_nino", "n_nina", "n_neutral"]

    return ancho[columnas].sort_values(["estado", "estacion"]).reset_index(drop=True)


def procesar_variable(variable: Variable, fase_enso: pd.Series, estimador_prec: str):
    clasificado = clasificar_variable(variable, fase_enso)
    if clasificado is None:
        return

    if variable.clave == "prec":
        estimador, incluir_n = estimador_prec, True
    else:
        estimador, incluir_n = ESTIMADOR_TMED, False

    promedios = calcular_promedios(clasificado, variable.columna, estimador=estimador, incluir_n=incluir_n)
    salida_promedios = OUTPUT_DIR / variable.promedios_enso_csv
    promedios.to_csv(salida_promedios, index=False, encoding="utf-8-sig")
    logger.info(
        f"[{variable.clave}] Promedios por estado x estación x fase ENSO "
        f"(estimador={estimador}) guardados en {salida_promedios}"
    )

    anomalias = calcular_anomalias(promedios, variable.columna)
    salida_anomalias = OUTPUT_DIR / variable.anomalias_enso_csv
    anomalias.to_csv(salida_anomalias, index=False, encoding="utf-8-sig")
    logger.info(f"[{variable.clave}] Anomalías Niño/Niña guardadas en {salida_anomalias}")


def imprimir_resumen_fases(fase_enso: pd.Series):
    conteo = fase_enso.value_counts()
    logger.info(f"Resumen de meses por fase ENSO (RONI), {YEAR_START}-{YEAR_END}:")
    for fase in FASES:
        logger.info(f"  {fase}: {int(conteo.get(fase, 0))} meses")
    logger.info(f"  Total: {len(fase_enso)} meses")


def main():
    parser = argparse.ArgumentParser(description="Clasificación y anomalías ENSO por estado/estación")
    parser.add_argument(
        "--estimador-precip", choices=["media", "mediana"], default="mediana",
        help=(
            "Tendencia central para precipitación en los 3 grupos (Niño/Niña/Neutral). "
            "Temperatura siempre usa media. Default: mediana."
        ),
    )
    args = parser.parse_args()
    estimador_prec = ESTIMADOR_CLI_A_PANDAS[args.estimador_precip]

    ensure_dirs()

    if not RONI_EVENTS_CSV.exists():
        logger.error(f"No existe {RONI_EVENTS_CSV}. Corre el pipeline de enso-database primero.")
        return

    eventos = cargar_eventos_roni()
    fase_enso = construir_calendario_fase_enso(eventos, YEAR_START, YEAR_END)

    logger.info(f"Estimador de precipitación: {args.estimador_precip} ({estimador_prec}). Temperatura: media (fija).")
    for variable in VARIABLES.values():
        procesar_variable(variable, fase_enso, estimador_prec)

    imprimir_resumen_fases(fase_enso)


if __name__ == "__main__":
    main()
