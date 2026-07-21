"""Genera la línea base histórica de cada variable: promedio por estado y mes.

Para cada variable en common.VARIABLES, lee output/{variable.tidy_csv}
(generado por process.py) y calcula el promedio de variable.columna por
estado y mes sobre todos los años disponibles (ignorando NaN). El resultado
se guarda en output/{variable.historico_csv} y sirve como referencia de
"condiciones normales" contra la que se compararán los periodos ENSO.
"""

import pandas as pd

from common import OUTPUT_DIR, VARIABLES, Variable, ensure_dirs, get_logger

logger = get_logger("events", "events.log")


def calcular_historico(tidy: pd.DataFrame, columna: str) -> pd.DataFrame:
    historico = (
        tidy.groupby(["estado", "mes"], as_index=False)[columna]
        .mean()
        .rename(columns={columna: f"{columna}_historica"})
        .sort_values(["estado", "mes"])
        .reset_index(drop=True)
    )
    return historico


def procesar_variable(variable: Variable):
    entrada = OUTPUT_DIR / variable.tidy_csv
    if not entrada.exists():
        logger.error(f"[{variable.clave}] No existe {entrada}. Ejecuta primero process.py.")
        return

    tidy = pd.read_csv(entrada)
    historico = calcular_historico(tidy, variable.columna)

    salida = OUTPUT_DIR / variable.historico_csv
    historico.to_csv(salida, index=False, encoding="utf-8-sig")
    logger.info(f"[{variable.clave}] Guardado promedio histórico de {historico['estado'].nunique()} estados en {salida}")


def main():
    ensure_dirs()
    for variable in VARIABLES.values():
        procesar_variable(variable)


if __name__ == "__main__":
    main()
