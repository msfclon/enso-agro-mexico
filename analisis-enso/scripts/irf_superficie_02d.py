"""
Fase 2.d (superficie) - Estimacion de IRF por proyecciones locales (Jorda,
2005) de RONI (niveles) -> 6 series de superficie agricola nacional
(sup_sembrada_ha, sup_cosechada_ha, sup_siniestrada_ha x ciclo OI, PV).

Especificacion fijada (no explorar alternativas en este script):
  - Metodo: proyecciones locales (LP), NO VAR (ventana corta, ~100 meses).
  - Choque: RONI en niveles, contemporaneo (x0 = RONI_t).
  - Horizonte: H = 12.
  - Controles: p = 3 rezagos de la propia serie y p = 3 rezagos de RONI.
  - Errores: HAC/Newey-West, maxlags = h + 1.

Depende de construccion_superficie_02d.py (PASO 0), que ya construyo,
audito, desestacionalizo (STL) y decidio la transformacion de cada una de
las 6 series -ver outputs/irf_superficie/00_series_finales.csv,
00_diagnostico_transformacion.csv y 00_cobertura_mensual.csv-. Este script
NO reconstruye nada de eso: solo estima la LP, grafica y resume.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.api as sm

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "outputs" / "irf_superficie"
OUT.mkdir(parents=True, exist_ok=True)

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

VARS = ["sup_sembrada_ha", "sup_cosechada_ha", "sup_siniestrada_ha"]
CICLOS = ["OI", "PV"]
P = 3
HMAX = 12
SEP = "=" * 78

UNIDADES = {
    "nivel_desestacionalizado": "Δ ha (nivel desestacionalizado, flujo mensual)",
    "log_diferencia": "Δ log (proporcion; x100 = %)",
}


def section(title):
    print("\n" + SEP)
    print(title)
    print(SEP)


def unidad_para(forma):
    if forma.startswith("nivel_desestacionalizado"):
        return UNIDADES["nivel_desestacionalizado"]
    if forma == "log_diferencia" or forma.startswith("log_diferencia"):
        return UNIDADES["log_diferencia"]
    if forma.startswith("log1p"):
        return "Δ log(1+ha) (nivel desestacionalizado, clip>=0)"
    return "unidad no reconocida"


# ---------------------------------------------------------------------------
# Carga de insumos de PASO 0
# ---------------------------------------------------------------------------
section("CARGA DE INSUMOS (PASO 0)")

series_df = pd.read_csv(OUT / "00_series_finales.csv", index_col="fecha_corte", parse_dates=True)
diag = pd.read_csv(OUT / "00_diagnostico_transformacion.csv")
cov_df = pd.read_csv(OUT / "00_cobertura_mensual.csv", index_col="fecha_corte", parse_dates=True)

roni = series_df["roni"]

print(f"Series disponibles: {[c for c in series_df.columns if c != 'roni']}")
print(diag[["variable", "ciclo", "forma_elegida"]].to_string(index=False))

# ---------------------------------------------------------------------------
# Funcion generica de proyecciones locales (Jorda)
# ---------------------------------------------------------------------------

def local_projection(y, x, cov, p=P, hmax=HMAX):
    """
    y(h)_t = alpha_h + beta_h * x_t + sum_{j=1..p} gamma_j y_{t-j}
             + sum_{j=1..p} delta_j x_{t-j} + e_t ,  h = 0..hmax

    y ya viene transformada (nivel desestacionalizado, log-diferencia o
    log1p) y se usa directamente como variable dependiente en el horizonte
    h (no se re-acumula ni re-diferencia aqui: ya es un flujo).
    cov = serie de cobertura (%) por fecha_corte, para reportar la cobertura
    minima entre las fechas 't' realmente usadas en cada horizonte.
    """
    rows = []
    for h in range(hmax + 1):
        df = pd.DataFrame(index=y.index)
        df["y_h"] = y.shift(-h)
        df["x0"] = x
        for j in range(1, p + 1):
            df[f"y_lag{j}"] = y.shift(j)
            df[f"x_lag{j}"] = x.shift(j)
        df = df.dropna()

        xcols = ["x0"] + [f"x_lag{j}" for j in range(1, p + 1)] + [f"y_lag{j}" for j in range(1, p + 1)]
        X = sm.add_constant(df[xcols])
        y_fit = df["y_h"]

        model = sm.OLS(y_fit, X).fit(cov_type="HAC", cov_kwds={"maxlags": h + 1})

        beta = model.params["x0"]
        se = model.bse["x0"]
        cov_sample = cov.reindex(df.index)
        cov_min = cov_sample.min()
        frac_baja = float((cov_sample < 90).mean() * 100)
        rows.append({
            "h": h, "beta": beta, "se_hac": se,
            "ic_low": beta - 1.96 * se, "ic_high": beta + 1.96 * se,
            "n_obs": int(model.nobs), "cobertura_min": round(float(cov_min), 1),
            "frac_muestra_cobertura_baja_pct": round(frac_baja, 1),
        })
    return pd.DataFrame(rows)


def plot_irf(table, title, ylabel, path):
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(table["h"], table["beta"], color="tab:blue", marker="o",
            markersize=3, linewidth=1.3, label=r"$\beta_h$")
    ax.fill_between(table["h"], table["ic_low"], table["ic_high"],
                     color="tab:blue", alpha=0.2, label="IC 95% (HAC)")
    ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Horizonte h (meses)")
    ax.set_ylabel(ylabel)
    ax.set_title(title, fontsize=10)
    ax.legend(loc="best", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Guardado: {path}")


def summarize_irf(table, name, outlier_pp=5):
    i_peak = table["beta"].idxmax()
    i_trough = table["beta"].idxmin()
    h_peak, b_peak = int(table.loc[i_peak, "h"]), table.loc[i_peak, "beta"]
    h_trough, b_trough = int(table.loc[i_trough, "h"]), table.loc[i_trough, "beta"]

    sig_mask = (table["ic_low"] > 0) | (table["ic_high"] < 0)
    sig_h = table.loc[sig_mask, "h"].astype(int).tolist()

    dominant_is_peak = abs(b_peak) >= abs(b_trough)
    h_extreme = h_peak if dominant_is_peak else h_trough
    b_extreme = b_peak if dominant_is_peak else b_trough
    sign_extreme = "positivo" if b_extreme > 0 else "negativo"

    # NOTA: "cobertura_min < 90%" resulto ser un umbral no informativo por
    # horizonte -- con ~85-97 meses por regresion y huecos estacionales que
    # se repiten cada anio, SIEMPRE hay algun mes con cobertura <90% en la
    # muestra de todos los horizontes (se dispara 13/13 veces, en las 6
    # series). Lo que si varia y es informativo es la FRACCION de la muestra
    # afectada (frac_muestra_cobertura_baja_pct); se marca un horizonte solo
    # si esa fraccion se desvia notablemente (>outlier_pp puntos porcentuales)
    # del nivel tipico de la propia serie.
    frac = table["frac_muestra_cobertura_baja_pct"]
    frac_tipica = frac.median()
    outlier_h = table.loc[(frac - frac_tipica).abs() > outlier_pp, "h"].astype(int).tolist()
    n_obs_min, n_obs_max = int(table["n_obs"].min()), int(table["n_obs"].max())

    print(f"\n--- {name} ---")
    print(f"n_obs: h=0 -> {table['n_obs'].iloc[0]}, h={HMAX} -> {table['n_obs'].iloc[-1]} "
          f"(rango {n_obs_min}-{n_obs_max})")
    print(f"Signo del efecto dominante: {sign_extreme} (extremo en h={h_extreme}, beta={b_extreme:.5f})")
    print(f"Pico (max beta):  h={h_peak}, beta={b_peak:.5f}")
    print(f"Valle (min beta): h={h_trough}, beta={b_trough:.5f}")
    print(f"Horizontes con IC95% que excluye 0: {sig_h if sig_h else 'ninguno'}")
    print(f"% tipico de la muestra en meses de cobertura <90% (mediana entre horizontes): {frac_tipica:.1f}%")
    print(f"Horizontes cuya fraccion de cobertura baja se desvia >{outlier_pp}pp de ese tipico: "
          f"{outlier_h if outlier_h else 'ninguno (estable en todos los horizontes)'}")

    return {
        "name": name, "h_peak": h_peak, "b_peak": b_peak,
        "h_trough": h_trough, "b_trough": b_trough,
        "h_extreme": h_extreme, "sign_extreme": sign_extreme,
        "sig_h": sig_h, "frac_tipica": frac_tipica, "outlier_h": outlier_h,
        "n_obs_min": n_obs_min, "n_obs_max": n_obs_max,
    }


# ---------------------------------------------------------------------------
# Estimacion para las 6 series
# ---------------------------------------------------------------------------
section("ESTIMACION LP PARA LAS 6 SERIES")

tablas = {}
resumenes = {}
orden_prioridad = [  # siniestrada primero, tal como se pidio
    ("sup_siniestrada_ha", "OI"), ("sup_siniestrada_ha", "PV"),
    ("sup_sembrada_ha", "OI"), ("sup_sembrada_ha", "PV"),
    ("sup_cosechada_ha", "OI"), ("sup_cosechada_ha", "PV"),
]

for var, ciclo in orden_prioridad:
    col = f"{var}_{ciclo}"
    y = series_df[col].dropna()
    x = roni.reindex(y.index)
    cov = cov_df[ciclo]

    forma = diag.loc[(diag.variable == var) & (diag.ciclo == ciclo), "forma_elegida"].iloc[0]

    print(f"\n{col}: forma='{forma}', n disponible antes de dropna por rezagos/horizonte = {len(y)}")
    table = local_projection(y, x, cov)
    tablas[col] = table

    csv_path = OUT / f"irf_{col}_tabla.csv"
    table.to_csv(csv_path, index=False)
    print(f"Guardado: {csv_path}")

    ylabel = unidad_para(forma)
    title = (f"IRF RONI -> {var} ({ciclo})\n"
             f"Choque: RONI niveles | p={P} | HAC maxlags=h+1 | forma: {forma}")
    png_path = OUT / f"irf_{col}.png"
    plot_irf(table, title, ylabel, png_path)

    resumenes[col] = summarize_irf(table, f"{var} / {ciclo} ({forma})")

# ---------------------------------------------------------------------------
# Figura resumen 3x2 (filas = variable, columnas = ciclo)
# ---------------------------------------------------------------------------
section("FIGURA RESUMEN 3x2")

fig, axes = plt.subplots(3, 2, figsize=(13, 13), sharex=True)
for i, var in enumerate(VARS):
    for j, ciclo in enumerate(CICLOS):
        col = f"{var}_{ciclo}"
        table = tablas[col]
        forma = diag.loc[(diag.variable == var) & (diag.ciclo == ciclo), "forma_elegida"].iloc[0]
        ax = axes[i, j]
        ax.plot(table["h"], table["beta"], color="tab:blue", marker="o", markersize=3, linewidth=1.2)
        ax.fill_between(table["h"], table["ic_low"], table["ic_high"], color="tab:blue", alpha=0.2)
        ax.axhline(0, color="grey", linewidth=0.7, linestyle="--")
        ax.set_title(f"{var} / {ciclo}", fontsize=9)
        if j == 0:
            ax.set_ylabel(unidad_para(forma), fontsize=7)
        if i == 2:
            ax.set_xlabel("Horizonte h (meses)")
fig.suptitle("IRF RONI (niveles) -> superficie agricola nacional (Metodo B)\n"
             f"p={P}, HAC maxlags=h+1, H={HMAX} -- filas=variable, columnas=ciclo")
fig.tight_layout()
grid_path = OUT / "irf_superficie_resumen_3x2.png"
fig.savefig(grid_path, dpi=150)
plt.close(fig)
print(f"Guardado: {grid_path}")

# ---------------------------------------------------------------------------
# Resumen final leido (sin causalidad ni asimetria)
# ---------------------------------------------------------------------------
section("RESUMEN FINAL (lectura descriptiva, sin causalidad ni asimetria)")

full_cov_windows = {
    "OI": ("2018-01", "2018-09", 9),
    "PV": ("2021-07", "2022-03", 9),
}

print("""
Contexto de cobertura (de construccion_superficie_02d.py, seccion 2):
  - La serie nacional (Metodo B) SIEMPRE tiene un valor cada mes (nunca 0%
    de cobertura real), porque se suma lo que SI reportaron las entidades
    ese mes ignorando NaN. Por eso el n_obs de la LP se acerca al maximo
    posible (~100 meses menos rezagos/horizonte) aun cuando la cobertura
    de entidades no sea del 100%.
  - Pero la ventana con cobertura 100% (las 32 entidades a la vez) es corta:
    OI 2018-01 a 2018-09 (9 meses), PV 2021-07 a 2022-03 (9 meses). Los meses
    de transicion de ciclo (oct-nov en OI; mar-may en PV) caen sistematicamente
    por debajo de 90% de cobertura (ver 00_cobertura_mensual.csv).
  - Esto NO invalida la LP (que usa la serie completa), pero significa que una
    fraccion no trivial de los meses que SI entran a la regresion estan
    parcialmente basados en <32 entidades, concentrados justo en meses de
    transicion estacional -que además son los que probablemente muestran
    más señal si el ENSO afecta justo ahi.
""")

for var, ciclo in orden_prioridad:
    col = f"{var}_{ciclo}"
    r = resumenes[col]
    forma = diag.loc[(diag.variable == var) & (diag.ciclo == ciclo), "forma_elegida"].iloc[0]
    print(f"\n### {var} / {ciclo}  (forma: {forma})")
    print(f"  Signo dominante: {r['sign_extreme']} en h={r['h_extreme']}")
    print(f"  Pico h={r['h_peak']} (beta={r['b_peak']:.5f}) | Valle h={r['h_trough']} (beta={r['b_trough']:.5f})")
    print(f"  Horizontes con IC95% que excluye 0: {r['sig_h'] if r['sig_h'] else 'ninguno'}")
    print(f"  Cobertura tipica de la muestra en meses de <90% cobertura entidad: {r['frac_tipica']:.1f}% "
          f"(estable en todos los horizontes -- ver nota general arriba, no es un problema puntual de h)")
    if r["outlier_h"]:
        print(f"  AVISO: horizontes {r['outlier_h']} con fraccion de cobertura baja atipica frente al resto "
              f"de la propia serie -> revisar si coincide con algun h significativo antes de confiar en el.")
    if r["sig_h"] and r["outlier_h"] and set(r["sig_h"]) & set(r["outlier_h"]):
        print(f"  *** ATENCION: los horizontes significativos {sorted(set(r['sig_h']) & set(r['outlier_h']))} "
              f"coinciden con una fraccion de cobertura atipica -> tratar esa 'significancia' con cautela. ***")
    elif r["sig_h"]:
        print(f"  Los horizontes significativos no coinciden con ninguna anomalia de cobertura puntual "
              f"(la cobertura reducida es pareja en toda la serie, ver nota general); no es evidencia de "
              f"que la señal sea artefacto de dato faltante, aunque no implica causalidad.")

print("""

NOTA METODOLOGICA IMPORTANTE (aplica sobre todo a sup_siniestrada, la
variable priorizada en esta lectura):
  - En sup_siniestrada (ambos ciclos) y en sup_sembrada/OI, la serie
    desestacionalizada por STL presento valores negativos NO triviales en
    algunos meses (hasta ~26% del rango total de la serie en siniestrada/PV,
    y un valor de ~-125,564 ha en sembrada/OI que equivale a ~7.4% del rango).
    Esto son meses donde el componente estacional de STL resta mas de lo que
    la serie realmente tenia, un artefacto mecanico de la descomposicion, no
    un dato negativo real (no se puede "des-sembrar" ni "des-siniestrar").
  - Para siniestrada se recortaron esos negativos a 0 antes de aplicar
    log1p (regla fijada). Para sembrada/OI, como la serie no pudo tomar
    log-diferencia por ese mismo motivo, se uso el nivel desestacionalizado
    tal cual (ver 00_diagnostico_transformacion.csv), pese a que el
    diagnostico ADF/KPSS la marco como no estacionaria en niveles.
  - Esto significa que, especificamente para sup_siniestrada y sup_sembrada/OI,
    una parte de lo que la IRF "ve" en esos meses concretos es ruido de la
    desestacionalizacion, no la serie original. Es una limitacion real de
    esta corrida, distinta de la cobertura de entidades, y hay que leerla
    como tal antes de interpretar cualquier pico o valle que caiga
    exactamente en esos meses.

Ningun resultado de este script debe leerse en clave causal ni de asimetria
Nino/Nina: eso queda para un paso posterior.
""")
