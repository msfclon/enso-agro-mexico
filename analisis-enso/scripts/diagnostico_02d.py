"""
Fase 2.d - Diagnostico de estacionariedad y autocorrelacion (RONI vs IGAE primario)
Paso previo a la estimacion de IRF por proyecciones locales.
Este script SOLO diagnostica: no estima IRF ni regresiones de proyeccion local.
"""
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.tsa.stattools import adfuller, kpss, pacf
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf

BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / "inputs"
OUT = BASE / "outputs" / "diagnostico"
OUT.mkdir(parents=True, exist_ok=True)

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

SEP = "=" * 78


def section(title):
    print("\n" + SEP)
    print(title)
    print(SEP)


# ---------------------------------------------------------------------------
# 1. Carga y estructura
# ---------------------------------------------------------------------------
section("1. CARGA DE DATOS")

roni_raw = pd.read_csv(INPUTS / "roni_tidy.csv")
igae_raw = pd.read_csv(INPUTS / "igae_primario.csv")

print("\n--- roni_tidy.csv : dtypes ---")
print(roni_raw.dtypes)
print("\n--- roni_tidy.csv : head() ---")
print(roni_raw.head())

print("\n--- igae_primario.csv : dtypes ---")
print(igae_raw.dtypes)
print("\n--- igae_primario.csv : head() ---")
print(igae_raw.head())

# ---------------------------------------------------------------------------
# 2. Indice temporal mensual, verificacion de regularidad y ventana de solape
# ---------------------------------------------------------------------------
section("2. INDICE TEMPORAL, REGULARIDAD Y VENTANA DE SOLAPE")

roni = roni_raw.copy()
roni["date_approx"] = pd.to_datetime(roni["date_approx"])
roni = roni.set_index("date_approx").sort_index()

igae = igae_raw.copy()
igae["fecha"] = pd.to_datetime(igae["fecha"])
igae = igae.set_index("fecha").sort_index()


def check_monthly_regularity(df, name):
    idx = df.index
    dmin, dmax = idx.min(), idx.max()
    dup_mask = idx.duplicated(keep=False)
    n_dup = dup_mask.sum()
    expected = pd.date_range(dmin, dmax, freq="MS")
    missing = expected.difference(idx)
    extra = idx.difference(expected)  # fechas presentes que no caen en 1er dia de mes MS
    print(f"\n--- {name} ---")
    print(f"Rango de fechas: {dmin.date()} a {dmax.date()}  ({len(idx)} observaciones)")
    print(f"Fechas duplicadas: {n_dup}"
          + (f"  -> {list(idx[dup_mask].unique())}" if n_dup else ""))
    print(f"Huecos frente a mensual regular (MS): {len(missing)}"
          + (f"  -> primeros: {list(missing[:5].date)}" if len(missing) else ""))
    print(f"Fechas fuera de reticula mensual (dia != 1 o freq no MS): {len(extra)}"
          + (f"  -> primeros: {list(extra[:5])}" if len(extra) else ""))
    is_regular = (n_dup == 0) and (len(missing) == 0) and (len(extra) == 0)
    print(f"=> Mensual regular sin huecos ni duplicados: {is_regular}")
    return dmin, dmax, is_regular


roni_min, roni_max, roni_regular = check_monthly_regularity(roni, "RONI (date_approx)")
igae_min, igae_max, igae_regular = check_monthly_regularity(igae, "IGAE (fecha)")

overlap_start = max(roni_min, igae_min)
overlap_end = min(roni_max, igae_max)
print(f"\nVentana de solape RONI / IGAE: {overlap_start.date()} a {overlap_end.date()}")

roni_ov = roni.loc[overlap_start:overlap_end, ["roni"]].copy()
igae_ov = igae.loc[overlap_start:overlap_end, ["igae_primario_desest"]].copy()

print(f"Observaciones RONI en solape: {len(roni_ov)}")
print(f"Observaciones IGAE en solape: {len(igae_ov)}")
assert len(roni_ov) == len(igae_ov), "Descuadre de longitudes tras restringir a la ventana de solape"

# ---------------------------------------------------------------------------
# 3. Grafica de niveles sobre la ventana de solape (dos paneles apilados)
# ---------------------------------------------------------------------------
section("3. GRAFICA DE NIVELES (VENTANA DE SOLAPE)")

fig, axes = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
axes[0].plot(roni_ov.index, roni_ov["roni"], color="tab:blue", linewidth=1)
axes[0].axhline(0, color="grey", linewidth=0.7, linestyle="--")
axes[0].set_title("RONI (niveles)")
axes[0].set_ylabel("RONI")

axes[1].plot(igae_ov.index, igae_ov["igae_primario_desest"], color="tab:green", linewidth=1)
axes[1].set_title("IGAE primario, desestacionalizado (niveles)")
axes[1].set_ylabel("Indice")
axes[1].set_xlabel("Fecha")

fig.suptitle(f"RONI e IGAE primario en niveles — ventana de solape "
             f"{overlap_start.date()} a {overlap_end.date()}")
fig.tight_layout()
out_png = OUT / "01_niveles_solape.png"
fig.savefig(out_png, dpi=150)
plt.close(fig)
print(f"Guardado: {out_png}")

# ---------------------------------------------------------------------------
# 4. Pruebas de estacionariedad: ADF y KPSS
# ---------------------------------------------------------------------------
section("4. PRUEBAS DE ESTACIONARIEDAD (ADF y KPSS)")

igae_level = igae_ov["igae_primario_desest"]
igae_diff1 = igae_level.diff().dropna()
igae_yoy = np.log(igae_level).diff(12).dropna()

series_dict = {
    "roni (niveles)": roni_ov["roni"],
    "igae (niveles)": igae_level,
    "igae (1a diferencia)": igae_diff1,
    "igae (crecimiento anual, dlog12)": igae_yoy,
}


def run_adf(x):
    stat, pval, usedlag, nobs, crit, icbest = adfuller(x, autolag="AIC")
    concl = "estacionaria (rechaza H0 de raiz unitaria)" if pval < 0.05 else "no estacionaria (no rechaza H0 de raiz unitaria)"
    return stat, pval, concl


def run_kpss(x):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        stat, pval, nlags, crit = kpss(x, regression="c", nlags="auto")
    concl = "no estacionaria (rechaza H0 de estacionariedad)" if pval < 0.05 else "estacionaria (no rechaza H0 de estacionariedad)"
    return stat, pval, concl


rows = []
for name, s in series_dict.items():
    adf_stat, adf_p, adf_concl = run_adf(s)
    kpss_stat, kpss_p, kpss_concl = run_kpss(s)

    adf_says_stationary = adf_p < 0.05
    kpss_says_stationary = kpss_p >= 0.05
    if adf_says_stationary and kpss_says_stationary:
        agreement = "COINCIDEN: estacionaria"
    elif (not adf_says_stationary) and (not kpss_says_stationary):
        agreement = "COINCIDEN: no estacionaria"
    else:
        agreement = "CONFLICTO entre pruebas"

    rows.append({
        "serie": name,
        "n": len(s),
        "ADF_estadistico": round(adf_stat, 4),
        "ADF_p_valor": round(adf_p, 4),
        "ADF_conclusion": adf_concl,
        "KPSS_estadistico": round(kpss_stat, 4),
        "KPSS_p_valor": round(kpss_p, 4),
        "KPSS_conclusion": kpss_concl,
        "coincidencia": agreement,
    })

tests_table = pd.DataFrame(rows)
print("\nRecordatorio: ADF H0 = raiz unitaria (no estacionaria) | KPSS H0 = estacionaria")
print("Regresion KPSS: 'c' (estacionariedad en torno a una media/nivel constante)\n")
print(tests_table.to_string(index=False))

tests_csv = OUT / "02_pruebas_estacionariedad.csv"
tests_table.to_csv(tests_csv, index=False)
print(f"\nGuardado: {tests_csv}")

# ---------------------------------------------------------------------------
# 5. ACF / PACF (40 rezagos)
# ---------------------------------------------------------------------------
section("5. ACF / PACF (40 rezagos)")

# Elegir la transformacion de IGAE que las pruebas senalen como estacionaria.
# Prioridad: 1a diferencia si es concluyentemente estacionaria (ADF y KPSS coinciden);
# si no, crecimiento anual si es concluyentemente estacionaria; si ninguna lo es de
# forma concluyente, se usa la que tenga menor conflicto (se reporta explicitamente).
diff1_row = tests_table[tests_table["serie"] == "igae (1a diferencia)"].iloc[0]
yoy_row = tests_table[tests_table["serie"] == "igae (crecimiento anual, dlog12)"].iloc[0]

if diff1_row["coincidencia"] == "COINCIDEN: estacionaria":
    chosen_name, chosen_series, chosen_label = "igae (1a diferencia)", igae_diff1, "igae_diff1"
elif yoy_row["coincidencia"] == "COINCIDEN: estacionaria":
    chosen_name, chosen_series, chosen_label = "igae (crecimiento anual, dlog12)", igae_yoy, "igae_yoy"
else:
    # ninguna transformacion es concluyente en ambas pruebas: se elige la de menor p-valor ADF
    chosen_name, chosen_series, chosen_label = (
        ("igae (1a diferencia)", igae_diff1, "igae_diff1")
        if diff1_row["ADF_p_valor"] <= yoy_row["ADF_p_valor"]
        else ("igae (crecimiento anual, dlog12)", igae_yoy, "igae_yoy")
    )
    print(f"AVISO: ninguna transformacion del IGAE fue concluyente en ambas pruebas; "
          f"se usa '{chosen_name}' para ACF/PACF (elegida por menor p-valor ADF), "
          f"pero revisar la tabla de la seccion 4.")

print(f"Transformacion de IGAE elegida para ACF/PACF: {chosen_name}")


def plot_acf_pacf(series, title, filename, lags=40):
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
    plot_acf(series, lags=lags, ax=axes[0], zero=False)
    axes[0].set_title(f"ACF — {title}")
    plot_pacf(series, lags=lags, ax=axes[1], method="ywm", zero=False)
    axes[1].set_title(f"PACF — {title}")
    fig.suptitle(f"{title} (40 rezagos)")
    fig.tight_layout()
    path = OUT / filename
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Guardado: {path}")
    return path


plot_acf_pacf(roni_ov["roni"], "RONI (niveles)", "03_acf_pacf_roni_niveles.png")
plot_acf_pacf(igae_level, "IGAE primario (niveles)", "04_acf_pacf_igae_niveles.png")
plot_acf_pacf(chosen_series, f"IGAE primario — {chosen_name}", f"05_acf_pacf_{chosen_label}.png")


def significant_pacf_lags(series, nlags=40, alpha=0.05, label=""):
    vals, confint = pacf(series, nlags=nlags, method="ywm", alpha=alpha)
    # confint[k] son bandas alrededor de vals[k]; el ancho da el radio de la banda en lag k
    band = (confint[:, 1] - confint[:, 0]) / 2
    sig_lags = [k for k in range(1, nlags + 1) if abs(vals[k]) > band[k]]
    print(f"\nPACF significativa (alpha=0.05) — {label}:")
    print(f"  Rezagos significativos (de 1 a {nlags}): {sig_lags if sig_lags else 'ninguno'}")
    if sig_lags:
        # ultimo rezago significativo dentro de una ventana "razonable" de control (1-24)
        low_lags = [k for k in sig_lags if k <= 24]
        last_low = max(low_lags) if low_lags else None
        print(f"  Ultimo rezago significativo en ventana 1-24: {last_low}")
    return sig_lags


section("5b. LECTURA NUMERICA DE PACF (para sugerir p)")
roni_sig_lags = significant_pacf_lags(roni_ov["roni"], label="RONI (niveles)")
igae_sig_lags = significant_pacf_lags(chosen_series, label=f"IGAE — {chosen_name}")

# ---------------------------------------------------------------------------
# 6. Resumen final y recomendacion (NO se implementa)
# ---------------------------------------------------------------------------
section("6. RESUMEN FINAL Y RECOMENDACION (diagnostico unicamente — no se estima IRF)")

print(f"""
Ventana de solape usada: {overlap_start.date()} a {overlap_end.date()}  (n={len(roni_ov)})
Regularidad mensual sin huecos/duplicados -> RONI: {roni_regular} | IGAE: {igae_regular}

Resultados de estacionariedad (ver tabla completa en {tests_csv.name}):
""")
for _, r in tests_table.iterrows():
    print(f"  - {r['serie']:<35} ADF p={r['ADF_p_valor']:.4f} | KPSS p={r['KPSS_p_valor']:.4f} | {r['coincidencia']}")

print(f"""
RECOMENDACION (solo diagnostico, no implementar en este paso):
  (a) Forma sugerida para el IGAE en la proyeccion local: '{chosen_name}'
      -> transformacion que las pruebas ADF/KPSS senalan como estacionaria (o la de
         evidencia mas consistente si hubo conflicto; revisar tabla antes de decidir).
  (b) RONI: revisar tabla — úsese en niveles solo si ADF/KPSS lo respaldan como
      estacionario en la ventana de solape (el RONI es un indice acotado tipo ONI,
      con reversion a la media esperable, pero la conclusion formal esta en la tabla).
  (c) Rezagos de control p sugeridos por la PACF (alpha=0.05, banda +/-1.96/sqrt(n)):
      - RONI: rezagos significativos = {roni_sig_lags}
      - IGAE ({chosen_name}): rezagos significativos = {igae_sig_lags}
      Vease tambien '03_acf_pacf_roni_niveles.png' y '05_acf_pacf_{chosen_label}.png'.

Ningun modelo de proyeccion local ni IRF fue estimado en este paso.
""")
