"""Reporte de lectura del análisis ENSO, para armar una presentación.

Este script NO modifica el pipeline ni recalcula nada: solo LEE los CSV que ya
producen scripts/process.py y scripts/enso_analysis.py
(*_tidy.csv, *_clasificado.csv, promedios_*_enso.csv, anomalias_*_enso.csv) y
arma tres productos de lectura:

1. Resumen nacional por fase x estación x variable (consola + CSV).
2. Ranking de los 5 estados con mayor y 5 con menor anomalía, para 4
   combinaciones específicas (consola + CSV).
3. Metadatos del panel: n° de estados, rango de años, n° de observaciones y
   conteo de meses por fase ENSO (solo consola).

Escribe ÚNICAMENTE dentro de outputs/ (carpeta nueva, separada de output/ que
es la salida del pipeline principal — nada ahí se toca ni se sobrescribe).
"""

import pandas as pd

from common import OUTPUT_DIR, ROOT_DIR, VARIABLES, get_logger

logger = get_logger("reporte_resumen", "reporte_resumen.log")

REPORTES_DIR = ROOT_DIR / "outputs"

ORDEN_ESTACIONES = ["Invierno", "Primavera", "Verano", "Otoño"]
ORDEN_FASES = ["El Niño", "La Niña", "Neutral"]

ETIQUETA_VARIABLE = {"tmed": "Temperatura", "prec": "Precipitación"}
ESTIMADOR_NOMBRE = {"tmed": "media", "prec": "mediana"}

# (estacion, clave_variable, nombre_fase, columna_delta) -- las 4 combinaciones pedidas.
COMBOS_RANKING = [
    ("Verano", "prec", "El Niño", "anomalia_nino"),
    ("Verano", "prec", "La Niña", "anomalia_nina"),
    ("Primavera", "tmed", "El Niño", "anomalia_nino"),
    ("Otoño", "prec", "El Niño", "anomalia_nino"),
]


# --- 1. Resumen nacional -----------------------------------------------------

def construir_resumen_nacional() -> pd.DataFrame:
    """Estimador central nacional (Nacional=='estado') y anomalía Δ=fase-Neutral,
    por variable x estación x fase."""
    filas = []
    for clave, variable in VARIABLES.items():
        entrada = OUTPUT_DIR / variable.anomalias_enso_csv
        if not entrada.exists():
            logger.error(f"No existe {entrada}. Ejecuta primero enso_analysis.py.")
            continue

        anomalias = pd.read_csv(entrada)
        nacional = anomalias[anomalias["estado"] == "Nacional"].set_index("estacion")

        for estacion in ORDEN_ESTACIONES:
            if estacion not in nacional.index:
                continue
            fila = nacional.loc[estacion]
            registros = [
                ("El Niño", fila["promedio_nino"], fila["anomalia_nino"]),
                ("La Niña", fila["promedio_nina"], fila["anomalia_nina"]),
                ("Neutral", fila["promedio_neutral"], 0.0),
            ]
            for fase, valor_central, delta in registros:
                filas.append({
                    "variable": ETIQUETA_VARIABLE[clave],
                    "estacion": estacion,
                    "fase": fase,
                    "estimador": ESTIMADOR_NOMBRE[clave],
                    "valor_central": round(float(valor_central), 1),
                    "unidad": variable.unidad,
                    "delta": round(float(delta), 1),
                })

    resumen = pd.DataFrame(filas)
    resumen["estacion"] = pd.Categorical(resumen["estacion"], categories=ORDEN_ESTACIONES, ordered=True)
    resumen["fase"] = pd.Categorical(resumen["fase"], categories=ORDEN_FASES, ordered=True)
    return resumen.sort_values(["variable", "estacion", "fase"]).reset_index(drop=True)


def imprimir_resumen_nacional(resumen: pd.DataFrame):
    print("\n" + "=" * 78)
    print("1) RESUMEN NACIONAL POR FASE x ESTACIÓN x VARIABLE")
    print("=" * 78)
    for variable_nombre, grupo in resumen.groupby("variable", sort=False, observed=True):
        print(f"\n-- {variable_nombre} --")
        tabla = grupo[["estacion", "fase", "estimador", "valor_central", "unidad", "delta"]].copy()
        tabla["valor_central"] = tabla["valor_central"].map(lambda v: f"{v:.1f}")
        tabla["delta"] = tabla["delta"].map(lambda v: f"{v:+.1f}")
        print(tabla.to_string(index=False))


# --- 2. Ranking de estados por mapa -----------------------------------------

def construir_ranking(estacion: str, clave_variable: str, columna_delta: str):
    """Top 5 anomalía positiva y top 5 negativa (excluye 'Nacional') para una combinación."""
    variable = VARIABLES[clave_variable]
    entrada = OUTPUT_DIR / variable.anomalias_enso_csv
    if not entrada.exists():
        logger.error(f"No existe {entrada}. Ejecuta primero enso_analysis.py.")
        return None, None, variable.unidad

    anomalias = pd.read_csv(entrada)
    datos = anomalias[(anomalias["estacion"] == estacion) & (anomalias["estado"] != "Nacional")]
    datos = datos.dropna(subset=[columna_delta])

    top_positivo = datos.sort_values(columna_delta, ascending=False).head(5).reset_index(drop=True).copy()
    top_positivo["rank"] = range(1, len(top_positivo) + 1)

    top_negativo = datos.sort_values(columna_delta, ascending=True).head(5).reset_index(drop=True).copy()
    top_negativo["rank"] = range(1, len(top_negativo) + 1)

    return top_positivo, top_negativo, variable.unidad


def imprimir_ranking(estacion, clave_variable, fase_nombre, top_positivo, top_negativo, columna_delta, unidad):
    print(f"\n-- {estacion} · {ETIQUETA_VARIABLE[clave_variable]} · {fase_nombre} --")
    print("  Top 5 anomalía POSITIVA:")
    for _, fila in top_positivo.iterrows():
        print(f"    {int(fila['rank'])}. {fila['estado']:22s} {fila[columna_delta]:+.1f} {unidad}")
    print("  Top 5 anomalía NEGATIVA:")
    for _, fila in top_negativo.iterrows():
        print(f"    {int(fila['rank'])}. {fila['estado']:22s} {fila[columna_delta]:+.1f} {unidad}")


def construir_tabla_ranking_csv(estacion, clave_variable, fase_nombre, columna_delta, top_positivo, top_negativo) -> pd.DataFrame:
    piezas = []
    for bloque in (top_positivo, top_negativo):
        tabla = bloque[["estado", columna_delta, "rank"]].rename(columns={columna_delta: "delta"})
        tabla["delta"] = tabla["delta"].round(1)
        tabla.insert(0, "fase", fase_nombre)
        tabla.insert(0, "variable", ETIQUETA_VARIABLE[clave_variable])
        tabla.insert(0, "estacion", estacion)
        piezas.append(tabla)
    return pd.concat(piezas, ignore_index=True)


# --- 3. Metadatos del panel --------------------------------------------------

def imprimir_metadatos():
    print("\n" + "=" * 78)
    print("3) METADATOS DEL PANEL")
    print("=" * 78)

    tmed_tidy = pd.read_csv(OUTPUT_DIR / VARIABLES["tmed"].tidy_csv)
    prec_tidy = pd.read_csv(OUTPUT_DIR / VARIABLES["prec"].tidy_csv)

    estados = sorted(tmed_tidy.loc[tmed_tidy["estado"] != "Nacional", "estado"].unique())
    anio_min, anio_max = int(tmed_tidy["anio"].min()), int(tmed_tidy["anio"].max())

    print(f"Número de estados: {len(estados)} (más 'Nacional' como fila agregada)")
    print(f"Rango de años: {anio_min}-{anio_max}")
    print(f"Observaciones (filas) panel tidy temperatura: {len(tmed_tidy):,}")
    print(f"Observaciones (filas) panel tidy precipitación: {len(prec_tidy):,}")

    clasificado = pd.read_csv(OUTPUT_DIR / VARIABLES["tmed"].clasificado_csv)
    calendario = clasificado[clasificado["estado"] == "Nacional"][["anio", "mes", "fase_enso"]].drop_duplicates()
    conteo = calendario["fase_enso"].value_counts()
    total = len(calendario)

    print("\nMeses clasificados por fase ENSO (criterio RONI, proyecto enso-database):")
    for fase in ORDEN_FASES:
        n = int(conteo.get(fase, 0))
        print(f"  {fase}: {n} meses ({n / total * 100:.1f}%)")
    print(f"  Total: {total} meses")


def main():
    REPORTES_DIR.mkdir(parents=True, exist_ok=True)

    # 1) Resumen nacional
    resumen = construir_resumen_nacional()
    imprimir_resumen_nacional(resumen)
    salida_resumen = REPORTES_DIR / "resumen_nacional.csv"
    resumen_csv = resumen.copy()
    resumen_csv["estacion"] = resumen_csv["estacion"].astype(str)
    resumen_csv["fase"] = resumen_csv["fase"].astype(str)
    resumen_csv.to_csv(salida_resumen, index=False, encoding="utf-8-sig")
    logger.info(f"Resumen nacional guardado en {salida_resumen}")

    # 2) Ranking de estados por mapa
    print("\n" + "=" * 78)
    print("2) RANKING DE ESTADOS POR MAPA (5 mayor anomalía positiva / 5 mayor negativa)")
    print("=" * 78)

    piezas = []
    for estacion, clave_variable, fase_nombre, columna_delta in COMBOS_RANKING:
        top_positivo, top_negativo, unidad = construir_ranking(estacion, clave_variable, columna_delta)
        if top_positivo is None:
            continue
        imprimir_ranking(estacion, clave_variable, fase_nombre, top_positivo, top_negativo, columna_delta, unidad)
        piezas.append(construir_tabla_ranking_csv(estacion, clave_variable, fase_nombre, columna_delta, top_positivo, top_negativo))

    rankings = pd.concat(piezas, ignore_index=True)
    salida_rankings = REPORTES_DIR / "rankings_mapas.csv"
    rankings.to_csv(salida_rankings, index=False, encoding="utf-8-sig")
    logger.info(f"Rankings guardados en {salida_rankings}")

    # 3) Metadatos del panel
    imprimir_metadatos()


if __name__ == "__main__":
    main()
