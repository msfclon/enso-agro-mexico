"""
Fase 2.d (sequia) - PASO 0: construccion de las 3 series nacionales de sequia
(dsci, ext_D0mas, int_D2mas) y diagnostico, para preparar el eslabon fisico
RONI -> sequia -> produccion. Este script SOLO construye y diagnostica.
NO estima ninguna IRF (eso es un paso posterior).

Fuente: sequia_panel_area_v2.csv (panel entidad x mes, 2003-2026) y
roni_tidy.csv / roni_events.csv en analisis-enso/inputs/.
"""
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.tsa.stattools import adfuller, kpss
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf

BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / "inputs"
OUT = BASE / "outputs" / "sequia" / "diagnostico"
OUT.mkdir(parents=True, exist_ok=True)

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

MEDIDAS = ["dsci", "ext_D0mas", "int_D2mas"]
SEP = "=" * 78

# Superficie estatal en km2 (INEGI, marco geoestadistico, valores aproximados)
# -- se usa como peso porque area_cubierta_pct resulto CONSTANTE = 100.0 para
# las 32 entidades en las 100% de las filas no-NaN (ver seccion 2): no aporta
# ninguna variacion util como ponderador, asi que se recurre al "area estatal
# disponible" que la propia especificacion ofrece como alternativa.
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


def section(title):
    print("\n" + SEP)
    print(title)
    print(SEP)


# ---------------------------------------------------------------------------
# 1. Inspeccion
# ---------------------------------------------------------------------------
section("1. INSPECCION")

df = pd.read_csv(INPUTS / "sequia_panel_area_v2.csv")
df["fecha"] = pd.to_datetime(df["fecha"])

print(f"shape: {df.shape}")
print(f"\ncolumnas: {list(df.columns)}")
print(f"\ndtypes:\n{df.dtypes}")
print(f"\nhead:\n{df.head(5).to_string()}")

print(f"\nRango de fechas: {df['fecha'].min().date()} a {df['fecha'].max().date()}")
print(f"Entidades presentes: {df['entidad'].nunique()} (esperado 32)")

print(f"\nValores de frecuencia_origen: {df['frecuencia_origen'].unique().tolist()}")
print(df["frecuencia_origen"].value_counts().to_string())

trans_freq = df.loc[df["frecuencia_origen"] == "quincenal", "fecha"].min()
freq_uniforme = df.groupby("entidad").apply(
    lambda g: g.loc[g["frecuencia_origen"] == "quincenal", "fecha"].min()
).nunique() == 1
print(f"\nCambio a frecuencia_origen='quincenal' desde: {trans_freq.date()} "
      f"(uniforme en las 32 entidades: {freq_uniforme})")

# Verificar si hay MAS DE UNA fila por entidad x mes calendario (lo que
# obligaria a promediar). Si no, el archivo YA viene con una sola fila
# mensual por entidad en todo el rango -incluido el tramo con
# frecuencia_origen='quincenal'-, y "colapsar a mensual" no implica ninguna
# operacion numerica adicional de nuestra parte: solo documentar el cambio.
dup_mes = df.groupby(["entidad", df["fecha"].dt.year, df["fecha"].dt.month]).size()
n_multi_fila = int((dup_mes > 1).sum())
print(f"\nFilas por (entidad, anio, mes) con mas de 1 registro: {n_multi_fila} "
      f"(de {len(dup_mes)} combinaciones)")
if n_multi_fila == 0:
    print("=> El archivo YA tiene una sola fila por entidad y mes en TODO el rango, "
          "incluido el tramo con frecuencia_origen='quincenal' (desde "
          f"{trans_freq.date()}). No hay filas quincenales duplicadas que promediar "
          "a nivel de este archivo -eso ya se resolvio aguas arriba, antes de "
          "sequia_panel_area_v2.csv-. Lo que SI se documenta es que, desde esa "
          "fecha, el dato mensual proviene de un reporte fuente quincenal (dos "
          "cortes por mes), lo cual puede introducir un cambio en como se "
          "resume el mes (posible discontinuidad de medicion) frente al tramo "
          "2003-2013 marcado 'mensual'.")
else:
    print("AVISO: SI hay mas de una fila por entidad-mes -> se requiere promediar "
          "explicitamente antes de continuar (ver seccion siguiente).")

print(f"\nNaN por columna de medida:")
print(df[MEDIDAS + ["area_cubierta_pct"]].isna().sum().to_string())
nan_fechas = df.loc[df["dsci"].isna(), "fecha"].unique()
print(f"Fechas con NaN (todas las entidades a la vez): "
      f"{[pd.Timestamp(f).date().isoformat() for f in sorted(nan_fechas)]}")

print(f"\narea_cubierta_pct describe:\n{df['area_cubierta_pct'].describe()}")
if df["area_cubierta_pct"].std() < 1e-6:
    print("=> area_cubierta_pct es PRACTICAMENTE CONSTANTE (=100.0) en todas las "
          "entidades -> no sirve como ponderador (no aporta variacion). Se usa "
          "en su lugar la superficie estatal en km2 (INEGI, ver AREA_KM2 en este "
          "script) como peso de la agregacion nacional (seccion 2).")

# ---------------------------------------------------------------------------
# 2. Agregacion a nacional: promedio ponderado por area
# ---------------------------------------------------------------------------
section("2. AGREGACION A NACIONAL (PROMEDIO PONDERADO POR SUPERFICIE ESTATAL, km2)")

faltan_area = set(df["entidad"].unique()) - set(AREA_KM2.keys())
assert not faltan_area, f"Entidades sin area asignada: {faltan_area}"

df["peso_area_km2"] = df["entidad"].map(AREA_KM2)
print(f"Peso usado: superficie estatal (km2, INEGI, aproximado). "
      f"Suma de las 32 superficies: {sum(AREA_KM2.values()):,} km2 "
      f"(referencia: superficie de Mexico ~1,964,375 km2)")


def promedio_ponderado(g, col):
    vals = g[col]
    w = g["peso_area_km2"]
    mask = vals.notna()
    if mask.sum() == 0:
        return np.nan
    return float((vals[mask] * w[mask]).sum() / w[mask].sum())


nacional = (
    df.groupby("fecha")
    .apply(lambda g: pd.Series({m: promedio_ponderado(g, m) for m in MEDIDAS}))
    .sort_index()
)
nacional.index.name = "fecha"
print(f"\nSerie nacional: {len(nacional)} meses, {nacional.index.min().date()} a "
      f"{nacional.index.max().date()}")
print(nacional.describe().to_string())

nac_csv = OUT / "01_series_nacionales.csv"
nacional.to_csv(nac_csv)
print(f"\nGuardado: {nac_csv}")

# comparacion contra promedio simple, para dejar constancia de que "importa"
# haber ponderado (aunque el peso real -superficie- no varia en el tiempo,
# si varia entre entidades, y por lo tanto SI cambia el resultado frente a
# un promedio simple no ponderado)
simple = df.groupby("fecha")[MEDIDAS].mean()
diff_vs_simple = (nacional - simple).abs().mean()
print(f"\nDiferencia media |ponderado - simple| por medida (evidencia de que "
      f"ponderar por area SI cambia el resultado):\n{diff_vs_simple.to_string()}")

# ---------------------------------------------------------------------------
# 3. Dummy metodologia a nivel nacional
# ---------------------------------------------------------------------------
section("3. DUMMY METODOLOGIA A NIVEL NACIONAL")

met_por_fecha = df.groupby("fecha")["metodologia"].nunique()
n_mixtas = int((met_por_fecha > 1).sum())
print(f"Fechas con mas de una metodologia simultanea entre entidades: {n_mixtas} "
      f"(deberia ser 0 -> cambio uniforme)")

metodologia_nacional = df.groupby("fecha")["metodologia"].first()
dummy = (metodologia_nacional == "post2016").astype(int)
fecha_cambio = dummy[dummy == 1].index.min()
print(f"Dummy metodologia nacional: 0 antes de {fecha_cambio.date()}, 1 desde esa fecha.")
print(f"Suma de dummy=1: {dummy.sum()} meses de {len(dummy)} "
      f"({dummy.sum()/len(dummy)*100:.1f}% de la muestra)")
assert (dummy.loc[:pd.Timestamp("2015-12-01")] == 0).all(), "Dummy deberia ser 0 antes de 2016"
assert (dummy.loc["2016-01-01":] == 1).all(), "Dummy deberia ser 1 desde 2016-01"
print("Verificado: dummy = 0 estrictamente antes de 2016-01-01 y = 1 desde 2016-01-01 en adelante.")

dummy_csv = OUT / "02_dummy_metodologia.csv"
dummy.rename("metodologia_post2016").to_csv(dummy_csv)
print(f"Guardado: {dummy_csv}")

# ---------------------------------------------------------------------------
# 4. Graficas: 3 series 2003-2026, linea de cambio metodologico, eventos ENSO
# ---------------------------------------------------------------------------
section("4. GRAFICAS: SERIES NACIONALES + CAMBIO METODOLOGICO + EVENTOS ENSO")

eventos = pd.read_csv(INPUTS / "roni_events.csv")
eventos["start_date"] = pd.to_datetime(eventos["start_date"])
eventos["end_date"] = pd.to_datetime(eventos["end_date"])
eventos_ventana = eventos[(eventos["end_date"] >= nacional.index.min()) &
                          (eventos["start_date"] <= nacional.index.max())]
print(f"Eventos ENSO que caen (parcial o totalmente) dentro de la ventana de la "
      f"serie: {len(eventos_ventana)} de {len(eventos)} totales en roni_events.csv")

UNIDADES = {"dsci": "DSCI (0-500)", "ext_D0mas": "% area en D0+ (0-100)",
            "int_D2mas": "% area en D2+ (0-100)"}

fig, axes = plt.subplots(3, 1, figsize=(14, 11), sharex=True)
for ax, medida in zip(axes, MEDIDAS):
    ax.plot(nacional.index, nacional[medida], color="tab:brown", linewidth=1.1)
    for _, ev in eventos_ventana.iterrows():
        color = "tab:red" if ev["event_type"] == "El Nino" else "tab:blue"
        ax.axvspan(max(ev["start_date"], nacional.index.min()),
                   min(ev["end_date"], nacional.index.max()),
                   color=color, alpha=0.12, linewidth=0)
    ax.axvline(fecha_cambio, color="black", linewidth=1.2, linestyle="--")
    ax.set_ylabel(UNIDADES[medida])
    ax.set_title(medida)

axes[-1].set_xlabel("Fecha")
fig.suptitle("Sequía nacional (ponderada por área) 2003-2026 -- línea = cambio metodológico 2016, "
             "sombreado rojo = El Niño, azul = La Niña")
fig.tight_layout()
fig_path = OUT / "03_series_nacionales_enso.png"
fig.savefig(fig_path, dpi=150)
plt.close(fig)
print(f"Guardado: {fig_path}")

# ---------------------------------------------------------------------------
# 5. Diagnostico ADF/KPSS y ACF/PACF por serie
# ---------------------------------------------------------------------------
section("5. DIAGNOSTICO ADF/KPSS (NIVELES Y 1a DIFERENCIA) Y ACF/PACF (40 LAGS)")


def run_adf(x):
    stat, pval, *_ = adfuller(x, autolag="AIC")
    return stat, pval


def run_kpss(x):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        stat, pval, *_ = kpss(x, regression="c", nlags="auto")
    return stat, pval


diag_rows = []
for medida in MEDIDAS:
    nivel = nacional[medida].dropna()
    diff1 = nivel.diff().dropna()
    for etiqueta, serie in [("nivel", nivel), ("1a_diferencia", diff1)]:
        adf_stat, adf_p = run_adf(serie)
        kpss_stat, kpss_p = run_kpss(serie)
        adf_stationary = adf_p < 0.05
        kpss_stationary = kpss_p >= 0.05
        if adf_stationary and kpss_stationary:
            veredicto = "COINCIDEN: estacionaria"
        elif (not adf_stationary) and (not kpss_stationary):
            veredicto = "COINCIDEN: no estacionaria"
        else:
            veredicto = "ZONA GRIS DE ALTA PERSISTENCIA (conflicto ADF/KPSS, no se fuerza veredicto)"
        diag_rows.append({
            "medida": medida, "forma": etiqueta, "n": len(serie),
            "ADF_stat": round(adf_stat, 4), "ADF_p": round(adf_p, 4),
            "KPSS_stat": round(kpss_stat, 4), "KPSS_p": round(kpss_p, 4),
            "veredicto": veredicto,
        })
        print(f"{medida} ({etiqueta}): ADF p={adf_p:.4f} | KPSS p={kpss_p:.4f} -> {veredicto}")

diag_table = pd.DataFrame(diag_rows)
diag_csv = OUT / "04_diagnostico_adf_kpss.csv"
diag_table.to_csv(diag_csv, index=False)
print(f"\nGuardado: {diag_csv}")
print("\nRecordatorio: ADF H0 = raiz unitaria (no estacionaria) | KPSS H0 = estacionaria. "
      "Son series acotadas (DSCI 0-500, extensiones 0-100) y muy persistentes: un "
      "conflicto ADF/KPSS se reporta como zona gris, no se fuerza un veredicto.")

for medida in MEDIDAS:
    nivel = nacional[medida].dropna()
    diff1 = nivel.diff().dropna()
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    plot_acf(nivel, lags=40, ax=axes[0, 0], zero=False)
    axes[0, 0].set_title(f"ACF — {medida} (nivel)")
    plot_pacf(nivel, lags=40, ax=axes[0, 1], method="ywm", zero=False)
    axes[0, 1].set_title(f"PACF — {medida} (nivel)")
    plot_acf(diff1, lags=40, ax=axes[1, 0], zero=False)
    axes[1, 0].set_title(f"ACF — {medida} (1a diferencia)")
    plot_pacf(diff1, lags=40, ax=axes[1, 1], method="ywm", zero=False)
    axes[1, 1].set_title(f"PACF — {medida} (1a diferencia)")
    fig.suptitle(f"{medida}: ACF/PACF, 40 rezagos")
    fig.tight_layout()
    acf_path = OUT / f"05_acf_pacf_{medida}.png"
    fig.savefig(acf_path, dpi=150)
    plt.close(fig)
    print(f"Guardado: {acf_path}")


def significant_pacf_lags(series, nlags=40, alpha=0.05):
    from statsmodels.tsa.stattools import pacf
    vals, confint = pacf(series, nlags=nlags, method="ywm", alpha=alpha)
    band = (confint[:, 1] - confint[:, 0]) / 2
    sig_lags = [k for k in range(1, nlags + 1) if abs(vals[k]) > band[k]]
    return sig_lags


pacf_sig = {}
for medida in MEDIDAS:
    nivel = nacional[medida].dropna()
    sig = significant_pacf_lags(nivel)
    pacf_sig[medida] = sig
    low = [k for k in sig if k <= 24]
    print(f"\nPACF significativa (nivel) — {medida}: rezagos = {sig}")
    print(f"  Ultimo rezago significativo en ventana 1-24: {max(low) if low else None}")

# ---------------------------------------------------------------------------
# 6. Alineacion con RONI
# ---------------------------------------------------------------------------
section("6. ALINEACION CON RONI")

roni_raw = pd.read_csv(INPUTS / "roni_tidy.csv")
roni_raw["date_approx"] = pd.to_datetime(roni_raw["date_approx"])
roni = roni_raw.set_index("date_approx").sort_index()["roni"]

win_start = max(nacional.index.min(), roni.index.min())
win_end = min(nacional.index.max(), roni.index.max())
n_ventana = len(pd.date_range(win_start, win_end, freq="MS"))
print(f"Ventana de solape: {win_start.date()} a {win_end.date()} (n esperado={n_ventana})")

nacional_ov = nacional.loc[win_start:win_end]
expected_grid = pd.date_range(win_start, win_end, freq="MS")
huecos = expected_grid.difference(nacional_ov.index)
extra = nacional_ov.index.difference(expected_grid)
print(f"Meses en la rejilla mensual regular: {len(expected_grid)}")
print(f"Huecos frente a rejilla mensual (fechas ausentes): {len(huecos)}"
      + (f" -> {[h.date().isoformat() for h in huecos]}" if len(huecos) else ""))
print(f"Fechas fuera de rejilla mensual: {len(extra)}")
print(f"=> Rejilla mensual sin huecos: {len(huecos) == 0 and len(extra) == 0}")

n_nan_en_ventana = nacional_ov.isna().any(axis=1).sum()
print(f"Meses dentro de la ventana con al menos un NaN en las 3 medidas: {n_nan_en_ventana} "
      f"(recordar: 2003-08 y 2004-02 son NaN en las 32 entidades a la vez, ver seccion 1)")

align_csv = OUT / "06_ventana_solape_roni.csv"
pd.DataFrame({
    "fecha": expected_grid,
}).assign(
    en_nacional=lambda d: d["fecha"].isin(nacional_ov.index),
    en_roni=lambda d: d["fecha"].isin(roni.index),
).to_csv(align_csv, index=False)
print(f"Guardado: {align_csv}")

# ---------------------------------------------------------------------------
# 7. Recomendacion (NO se implementa)
# ---------------------------------------------------------------------------
section("7. RECOMENDACION (solo diagnostico -- no se implementa la LP en este paso)")

print(f"""
(a) Forma sugerida por serie para la LP:
    Estas son series ACOTADAS (DSCI en [0,500], ext_D0mas/int_D2mas en [0,100]),
    por lo que log() no aplica bien (ceros frecuentes, y el limite superior
    tambien es artificial) -- no se recomienda ninguna transformacion log/log1p
    aqui, a diferencia de las series de superficie agricola. Ver tabla de la
    seccion 5 para el veredicto ADF/KPSS de nivel vs 1a diferencia por medida
    (revisar '04_diagnostico_adf_kpss.csv'); donde el conflicto cayo en "zona
    gris de alta persistencia", la eleccion entre nivel y 1a diferencia debe
    apoyarse tambien en la lectura de la ACF/PACF (decaimiento lento en nivel
    es tipico de estas series y no siempre implica raiz unitaria genuina en
    un indice acotado).

(b) Rezagos de control p sugeridos por PACF (ver seccion 5):
""")
for medida in MEDIDAS:
    print(f"    {medida}: rezagos PACF significativos = {pacf_sig[medida]}")
print("""    Se espera p alto por la fuerte persistencia mes a mes de estos indices
    (la sequia no cambia de un mes a otro tan rapido como una variable de
    flujo); usar la PACF de la seccion 5 para fijar p, no asumir un valor bajo
    por analogia con otras series de este proyecto.

(c) Dummy metodologia: SI debe entrar como control en la LP (nivel, no
    interaccion, salvo que un chequeo de robustez posterior sugiera lo
    contrario) -- confirmado que el cambio es discreto, uniforme y fechado
    exactamente en 2016-01-01 (seccion 3), y ademas coincide con el inicio
    del tramo 'quincenal' un cambio antes (2014, seccion 1): dos posibles
    quiebres de medicion a vigilar, no solo uno.

(d) Horizonte H razonable con n~280: dado que el H=12 ya usado en superficie
    dejaba una fraccion no trivial de grados de libertad libres con ~90-100
    observaciones, con n~280 hay bastante mas margen -- un H entre 12 y 24
    parece razonable sin sacrificar demasiada muestra en los ultimos
    horizontes (a diferir de la eleccion final hasta ver el p elegido en
    (b), ya que p alto + H alto compiten por los mismos grados de libertad).

Ninguna proyeccion local ni IRF fue estimada en este script.
""")
