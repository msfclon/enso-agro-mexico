"""
Construye el panel estatal de sequia (data/processed/sequia_panel.csv) a partir
de data/raw/MunicipiosSequia.xlsx (hoja MUNICIPIOS).

Pipeline:
  1. Ancho -> largo (municipio x fecha).
  2. Categoria D0-D4 -> rango numerico; celda vacia = "sin sequia" (rango -1),
     salvo en los huecos conocidos del Monitor (agosto 2003, febrero 2004),
     donde la columna completa queda sin publicar -> NaN explicito.
  3. Agregacion estado x fecha (conteo de municipios, sin ponderar por area):
     ext_D0mas, int_D2mas, dsci.
  4. Colapso a mensual promediando las quincenas disponibles de cada mes.
  5. Columnas de contexto: metodologia (pre2016/post2016), frecuencia_origen
     (mensual/quincenal).
"""
import datetime

import numpy as np
import pandas as pd

RAW_PATH = "data/raw/MunicipiosSequia.xlsx"
OUT_PATH = "data/processed/sequia_panel.csv"

RANK_MAP = {"D0": 0, "D1": 1, "D2": 2, "D3": 3, "D4": 4}

# Fechas en las que el Monitor NO se publico (columna completa sin dato).
# Confirmadas en NOTAS del archivo fuente: agosto 2003 y febrero 2004.
KNOWN_GAP_DATES = pd.to_datetime(["2003-08-31", "2004-02-29"])

META_COLS = ["CVE_CONCATENADA", "CVE_ENT", "CVE_MUN", "NOMBRE_MUN", "ENTIDAD"]


def load_long():
    df = pd.read_excel(RAW_PATH, sheet_name="MUNICIPIOS")
    date_cols = [c for c in df.columns if isinstance(c, datetime.datetime)]

    long_df = df.melt(
        id_vars=META_COLS,
        value_vars=date_cols,
        var_name="fecha",
        value_name="categoria",
    )
    long_df["fecha"] = pd.to_datetime(long_df["fecha"])

    # D0-D4 -> 0-4 ; celda vacia (NaN crudo) -> -1 ("sin sequia")
    long_df["rank"] = long_df["categoria"].map(RANK_MAP)
    long_df["rank"] = long_df["rank"].fillna(-1)

    # Huecos conocidos del Monitor: forzar NaN explicito (no "sin sequia")
    long_df.loc[long_df["fecha"].isin(KNOWN_GAP_DATES), "rank"] = np.nan

    return long_df, date_cols


def aggregate_state_date(long_df):
    rows = []
    for (cve_ent, entidad, fecha), g in long_df.groupby(["CVE_ENT", "ENTIDAD", "fecha"]):
        total = len(g)
        valid = g["rank"].notna()
        n_valid = valid.sum()

        if n_valid == 0:
            ext_d0mas = np.nan
            int_d2mas = np.nan
            dsci = np.nan
        else:
            if n_valid != total:
                # No deberia ocurrir segun la estructura del archivo (backfill
                # historico de municipios anexados); se deja como aviso.
                print(f"AVISO: {entidad} {fecha.date()} tiene NaN parciales "
                      f"({n_valid}/{total} municipios con dato)")
            r = g.loc[valid, "rank"]
            pct_dk = [(r >= k).sum() / total * 100 for k in range(5)]
            ext_d0mas = pct_dk[0]
            int_d2mas = pct_dk[2]
            dsci = sum(pct_dk)

        rows.append((cve_ent, entidad, fecha, ext_d0mas, int_d2mas, dsci))

    out = pd.DataFrame(
        rows, columns=["cve_ent", "entidad", "fecha", "ext_D0mas", "int_D2mas", "dsci"]
    )
    out["fecha"] = pd.to_datetime(out["fecha"])
    return out


def collapse_monthly(state_date_df):
    df = state_date_df.copy()
    df["anio"] = df["fecha"].dt.year
    df["mes"] = df["fecha"].dt.month

    monthly = (
        df.groupby(["cve_ent", "entidad", "anio", "mes"])
        .agg(
            ext_D0mas=("ext_D0mas", "mean"),
            int_D2mas=("int_D2mas", "mean"),
            dsci=("dsci", "mean"),
            n_periodos=("fecha", "count"),
        )
        .reset_index()
    )
    monthly["fecha"] = pd.to_datetime(
        dict(year=monthly["anio"], month=monthly["mes"], day=1)
    )

    monthly["frecuencia_origen"] = np.where(
        monthly["fecha"] < pd.Timestamp("2014-01-01"), "mensual", "quincenal"
    )
    monthly["metodologia"] = np.where(
        monthly["fecha"] < pd.Timestamp("2016-01-01"), "pre2016", "post2016"
    )

    monthly = monthly.sort_values(["cve_ent", "fecha"]).reset_index(drop=True)
    return monthly[
        [
            "cve_ent",
            "entidad",
            "fecha",
            "ext_D0mas",
            "int_D2mas",
            "dsci",
            "metodologia",
            "frecuencia_origen",
            "n_periodos",
        ]
    ]


def validate(panel):
    print("=== VALIDACION ===")

    fuera_rango = panel[(panel["dsci"] < 0) | (panel["dsci"] > 500)]
    print(f"Filas con DSCI fuera de 0-500: {len(fuera_rango)}")

    gap_rows = panel[
        panel["fecha"].dt.to_period("M").isin(
            pd.to_datetime(["2003-08-01", "2004-02-01"]).to_period("M")
        )
    ]
    print("Huecos conocidos (deben ser todos NaN):")
    print(gap_rows.groupby("fecha")[["ext_D0mas", "int_D2mas", "dsci"]].apply(
        lambda x: x.isna().all()
    ))

    abril_2023 = panel[panel["fecha"] == "2023-04-01"]
    print()
    print("Abril 2023 (quincena 04-15 ausente en la fuente, no es NaN de estado "
          "completo sino un periodo menos al promediar):")
    print(abril_2023[["entidad", "n_periodos"]].drop_duplicates("n_periodos").head())

    print()
    print("Rango de fechas final:", panel["fecha"].min().date(), "-", panel["fecha"].max().date())
    print("Numero de filas:", len(panel))
    print("Numero de estados:", panel["cve_ent"].nunique())

    print()
    print("=== Ejemplo: Chihuahua y Coahuila en 2011 (sequia severa norte de Mexico) ===")
    ejemplo = panel[
        (panel["entidad"].isin(["Chihuahua", "Coahuila de Zaragoza"]))
        & (panel["fecha"].dt.year == 2011)
    ]
    print(ejemplo[["entidad", "fecha", "ext_D0mas", "int_D2mas", "dsci"]].to_string(index=False))


def main():
    long_df, date_cols = load_long()
    state_date_df = aggregate_state_date(long_df)
    panel = collapse_monthly(state_date_df)

    validate(panel)

    out = panel.drop(columns=["n_periodos"]).copy()
    out["fecha"] = out["fecha"].dt.strftime("%Y-%m-%d")
    out.to_csv(OUT_PATH, index=False, encoding="utf-8")
    print()
    print(f"Guardado: {OUT_PATH} ({len(out)} filas)")


if __name__ == "__main__":
    main()
