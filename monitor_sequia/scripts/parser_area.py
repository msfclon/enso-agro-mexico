"""
Construye el panel estatal de sequia ponderado por area
(data/processed/sequia_panel_area.csv) a partir de:
  - data/raw/MunicipiosSequia.xlsx (hoja MUNICIPIOS)
  - data/validacion_externa/geo_raw/mun22gw_c/mun22cw.shp (INEGI/CONABIO,
    Marco Geoestadistico Municipal ed. 2021, proyeccion EPSG:6372)

Mismo pipeline que parser.py (conteo de municipios) salvo que las tres
metricas se ponderan por area de municipio en vez de contarlo como unidad.
El area se calcula desde la geometria en EPSG:6372 (metros), no desde el
campo AREA del shapefile (se detecto una discrepancia de 15.6% en Othon P.
Blanco, Quintana Roo, entre ese campo y el area real del poligono).

Los 3 municipios que CONAGUA agrego el 15-ene-2026 (Villa de Pozos, Eldorado,
Juan Jose Rios; marcados *** en NOMBRE_MUN) no tienen geometria propia en
esta vintage del shapefile. Se verifico que sus tres municipios padre
(San Luis Potosi capital, Culiacan, Ahome) siguen reportando con etiqueta
propia despues de esa fecha, asi que el join por clave los excluye del
numerador sin dejar hueco de area: el poligono del padre (que aun no esta
subdividido en esta vintage) sigue cubriendo ese territorio.
"""
import datetime

import geopandas as gpd
import numpy as np
import pandas as pd

RAW_PATH = "data/raw/MunicipiosSequia.xlsx"
SHP_PATH = "data/validacion_externa/geo_raw/mun22gw_c/mun22cw.shp"
OUT_PATH = "data/processed/sequia_panel_area.csv"

RANK_MAP = {"D0": 0, "D1": 1, "D2": 2, "D3": 3, "D4": 4}

# Fechas en las que el Monitor NO se publico (columna completa sin dato).
KNOWN_GAP_DATES = pd.to_datetime(["2003-08-31", "2004-02-29"])

META_COLS = ["CVE_CONCATENADA", "CVE_ENT", "CVE_MUN", "NOMBRE_MUN", "ENTIDAD"]


def load_long():
    df = pd.read_excel(RAW_PATH, sheet_name="MUNICIPIOS")
    date_cols = [c for c in df.columns if isinstance(c, datetime.datetime)]

    df["CVE_ENT"] = df["CVE_ENT"].astype(str).str.zfill(2)
    df["CVE_MUN"] = df["CVE_MUN"].astype(str).str.zfill(3)
    df["cve5"] = df["CVE_ENT"] + df["CVE_MUN"]

    long_df = df.melt(
        id_vars=META_COLS + ["cve5"],
        value_vars=date_cols,
        var_name="fecha",
        value_name="categoria",
    )
    long_df["fecha"] = pd.to_datetime(long_df["fecha"])

    long_df["rank"] = long_df["categoria"].map(RANK_MAP)
    long_df["rank"] = long_df["rank"].fillna(-1)
    long_df.loc[long_df["fecha"].isin(KNOWN_GAP_DATES), "rank"] = np.nan

    return long_df, date_cols


def load_area():
    gdf = gpd.read_file(SHP_PATH)
    assert gdf.crs.to_epsg() == 6372 or "LCC" in str(gdf.crs), f"CRS inesperado: {gdf.crs}"
    gdf["cve5"] = gdf["CVEGEO"].astype(str).str.zfill(5)
    gdf["area_km2"] = gdf.geometry.area / 1e6  # geometria en metros (EPSG:6372)
    return gdf[["cve5", "CVE_ENT", "area_km2"]].rename(columns={"CVE_ENT": "cve_ent_shp"})


def aggregate_state_date(long_df, area_df):
    merged = long_df.merge(area_df, on="cve5", how="inner")
    n_dropped_keys = long_df["cve5"].nunique() - merged["cve5"].nunique()
    print(f"Municipios CONAGUA sin geometria (excluidos del join): {n_dropped_keys}")

    area_total_estado = (
        area_df.groupby("cve_ent_shp")["area_km2"].sum().rename("area_total_estado")
    )

    rows = []
    for (cve_ent, entidad, fecha), g in merged.groupby(["CVE_ENT", "ENTIDAD", "fecha"]):
        total_area_estado = area_total_estado.get(cve_ent, np.nan)
        valid = g["rank"].notna()
        n_valid = valid.sum()

        if n_valid == 0:
            ext_d0mas = np.nan
            int_d2mas = np.nan
            dsci = np.nan
            area_cubierta_pct = np.nan
        else:
            gv = g.loc[valid]
            area_dk = [gv.loc[gv["rank"] >= k, "area_km2"].sum() for k in range(5)]
            pct_dk = [a / total_area_estado * 100 for a in area_dk]
            ext_d0mas = pct_dk[0]
            int_d2mas = pct_dk[2]
            dsci = sum(pct_dk)
            area_cubierta_pct = gv["area_km2"].sum() / total_area_estado * 100

        rows.append((cve_ent, entidad, fecha, ext_d0mas, int_d2mas, dsci, area_cubierta_pct))

    out = pd.DataFrame(
        rows,
        columns=[
            "cve_ent", "entidad", "fecha",
            "ext_D0mas", "int_D2mas", "dsci", "area_cubierta_pct",
        ],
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
            area_cubierta_pct=("area_cubierta_pct", "mean"),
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
            "cve_ent", "entidad", "fecha",
            "ext_D0mas", "int_D2mas", "dsci", "area_cubierta_pct",
            "metodologia", "frecuencia_origen", "n_periodos",
        ]
    ]


def validate(panel, state_date_df):
    print("=== VALIDACION ===")

    fuera_rango = panel[(panel["dsci"] < 0) | (panel["dsci"] > 500)]
    print(f"Filas con DSCI fuera de 0-500: {len(fuera_rango)}")

    print("\nDistribucion de area_cubierta_pct (deberia ser ~100 en todos lados):")
    print(panel["area_cubierta_pct"].describe().to_string())
    bajos = panel[panel["area_cubierta_pct"] < 99.9]
    print(f"\nFilas con area_cubierta_pct < 99.9%: {len(bajos)}")
    if len(bajos):
        print(bajos[["entidad", "fecha", "area_cubierta_pct"]].to_string(index=False))

    print("\n=== Ejemplo: Chihuahua y Coahuila en 2011 (sequia severa norte de Mexico) ===")
    ejemplo = panel[
        (panel["entidad"].isin(["Chihuahua", "Coahuila de Zaragoza"]))
        & (panel["fecha"].dt.year == 2011)
    ]
    print(ejemplo[["entidad", "fecha", "ext_D0mas", "int_D2mas", "dsci"]].to_string(index=False))

    print()
    print("Rango de fechas final:", panel["fecha"].min().date(), "-", panel["fecha"].max().date())
    print("Numero de filas:", len(panel))
    print("Numero de estados:", panel["cve_ent"].nunique())


def main():
    long_df, date_cols = load_long()
    area_df = load_area()
    state_date_df = aggregate_state_date(long_df, area_df)
    panel = collapse_monthly(state_date_df)

    validate(panel, state_date_df)

    out = panel.drop(columns=["n_periodos"]).copy()
    out["fecha"] = out["fecha"].dt.strftime("%Y-%m-%d")
    out.to_csv(OUT_PATH, index=False, encoding="utf-8")
    print()
    print(f"Guardado: {OUT_PATH} ({len(out)} filas)")

    # Se guarda tambien la version quincenal/mensual pre-colapso para
    # validaciones puntuales contra fechas exactas de reportes CONAGUA.
    sd_out = state_date_df.copy()
    sd_out["fecha"] = sd_out["fecha"].dt.strftime("%Y-%m-%d")
    sd_out.to_csv("data/processed/sequia_panel_area_sin_colapsar.csv", index=False, encoding="utf-8")
    print(f"Guardado (pre-colapso, para validacion puntual): "
          f"data/processed/sequia_panel_area_sin_colapsar.csv ({len(sd_out)} filas)")


if __name__ == "__main__":
    main()
