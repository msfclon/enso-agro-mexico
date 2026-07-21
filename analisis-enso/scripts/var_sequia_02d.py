"""
Fase 2.d (sequia) - VAR de corroboracion (bivariado, con dummy metodologia
como exogena) para las 3 series de sequia, con foco en ext_D0mas (hallazgo
de la LP: h=8, beta=-10.55, robusto a p=2/3/9 -- ver outputs/sequia/irf/).

Sistema por serie: [RONI (niveles), Delta-serie (1a diferencia)]. Se usa la
diferencia porque fue la variante que sostuvo el hallazgo en la LP, y
porque las series en nivel estan en zona gris de persistencia (un VAR con
raices casi unitarias da IRFs poco confiables -ver diagnostico previo-).

Dummy metodologia (post-2016): se prueba primero como variable EXOGENA del
VAR (VAR(endog, exog=...) en statsmodels). Se probo explicitamente antes de
escribir este script y select_order/fit/is_stable/irf() funcionan bien con
exog en la version instalada -- se usa ese camino. Se deja un fallback
documentado (correr sin exog, avisando el riesgo de que el quiebre de 2016
quede sin controlar) por si algun try/except lo necesitara en otra maquina.

Orden del VAR: por BIC, cap duro p<=6 (n=280 aguanta mas que el bloque de
superficie, pero se prioriza parsimonia).

Bandas: ASINTOTICAS (Lutkepohl), no Monte Carlo -- mismo bug de seed en
VARResults.irf_resim ya documentado en irf_var_robustez.py y
mini_var_superficie_02d.py.

La comparacion contra la LP (seccion 5-6) usa la IRF-VAR NO acumulada: la
serie de trabajo de la LP para ext_D0mas es la 1a diferencia (ya un flujo,
no un nivel que haya que acumular), asi que el analogo correcto a beta_h de
la LP es la respuesta periodo-a-periodo del VAR, no la acumulada.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.tsa.api import VAR

BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / "inputs"
DIAG = BASE / "outputs" / "sequia" / "diagnostico"
LP_DIR = BASE / "outputs" / "sequia" / "irf"
OUT = BASE / "outputs" / "sequia" / "var"
OUT.mkdir(parents=True, exist_ok=True)

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

HMAX = 18
MAXLAGS_CAP = 6
ORDEN_MEDIDAS = ["ext_D0mas", "dsci", "int_D2mas"]   # ext_D0mas primero: es la prioritaria
UNIDADES = {
    "dsci": "DSCI (puntos por unidad de RONI)",
    "ext_D0mas": "% area D0+ (puntos por unidad de RONI)",
    "int_D2mas": "% area D2+ (puntos por unidad de RONI)",
}
SEP = "=" * 78


def section(title):
    print("\n" + SEP)
    print(title)
    print(SEP)


def companion_eigenvalues(coefs):
    p, k, _ = coefs.shape
    top = np.hstack([coefs[i] for i in range(p)])
    if p > 1:
        bottom = np.hstack([np.eye(k * (p - 1)), np.zeros((k * (p - 1), k))])
        companion = np.vstack([top, bottom])
    else:
        companion = top
    return np.linalg.eigvals(companion)


def plot_irf(table, title, subtitulo, ylabel, path):
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(table["h"], table["beta"], color="darkslateblue", marker="o", markersize=3, linewidth=1.5, label=r"$\beta_h$ (VAR)")
    ax.fill_between(table["h"], table["ic_low"], table["ic_high"], color="darkslateblue", alpha=0.18, label="IC 95% (asintotico)")
    ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Horizonte h (meses)")
    ax.set_ylabel(ylabel)
    ax.set_title(title, fontsize=12)
    fig.text(0.5, 0.925, subtitulo, ha="center", va="top", fontsize=7.5, color="dimgrey")
    ax.legend(loc="best", fontsize=8)
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Guardado: {path}")


# ---------------------------------------------------------------------------
# Carga de insumos
# ---------------------------------------------------------------------------
section("CARGA DE INSUMOS")

nacional = pd.read_csv(DIAG / "01_series_nacionales.csv", index_col="fecha", parse_dates=True)
dummy = pd.read_csv(DIAG / "02_dummy_metodologia.csv", index_col="fecha", parse_dates=True)["metodologia_post2016"]

roni_raw = pd.read_csv(INPUTS / "roni_tidy.csv")
roni_raw["date_approx"] = pd.to_datetime(roni_raw["date_approx"])
roni = roni_raw.set_index("date_approx").sort_index()["roni"]

win_start = pd.Timestamp("2003-01-01")
win_end = pd.Timestamp("2026-04-01")
n_ventana = len(pd.date_range(win_start, win_end, freq="MS"))
print(f"Ventana: {win_start.date()} a {win_end.date()} (n={n_ventana})")
assert n_ventana == 280, "La ventana no coincide con la especificacion (n=280)"

# ---------------------------------------------------------------------------
# Funcion generica de estimacion VAR + Cholesky + estabilidad + IRF
# ---------------------------------------------------------------------------

def estimate_var_irf(endog, exog, out_dir, medida, hmax=HMAX, maxlags_cap=MAXLAGS_CAP):
    section(f"[{medida}] SISTEMA BIVARIADO [RONI, Delta-{medida}] -- DATOS")
    print(f"Columnas (orden de Cholesky): {list(endog.columns)}")
    print(f"Exogena: {list(exog.columns) if exog is not None else 'ninguna (fallback sin dummy)'}")
    print(f"Ventana efectiva: {endog.index.min().date()} a {endog.index.max().date()} (n={len(endog)})")

    usa_exog = True
    try:
        model = VAR(endog, exog=exog)
        section(f"[{medida}] 1. SELECCION DE ORDEN POR BIC (maxlags={maxlags_cap})")
        order_results = model.select_order(maxlags=maxlags_cap)
    except Exception as e:
        print(f"AVISO: VAR con exog fallo ({e}); se reintenta SIN dummy metodologia. "
              f"RIESGO: el quiebre de medicion de 2016 queda sin controlar en este VAR.")
        usa_exog = False
        model = VAR(endog)
        section(f"[{medida}] 1. SELECCION DE ORDEN POR BIC (maxlags={maxlags_cap}, SIN exog)")
        order_results = model.select_order(maxlags=maxlags_cap)

    print(order_results.summary())
    ic_table = pd.DataFrame(order_results.ics)
    ic_table.index.name = "lag"
    ic_table = ic_table.reset_index()
    for crit in ["aic", "bic", "hqic", "fpe"]:
        best = order_results.selected_orders[crit]
        ic_table[f"{crit}_minimo"] = ic_table["lag"] == best
    ic_csv = out_dir / f"01_seleccion_orden_{medida}.csv"
    ic_table.to_csv(ic_csv, index=False)
    print(f"Guardado: {ic_csv}")

    p_bic = int(order_results.bic)
    if p_bic < 1:
        print(f"AVISO: BIC selecciono p={p_bic}; se fuerza p=1 como minimo.")
        p_bic = 1
    p_bic = min(p_bic, maxlags_cap)
    print(f"\nOrden elegido por BIC (cap duro p<={maxlags_cap}): p={p_bic}")

    res = model.fit(p_bic)
    n_efectivo = int(res.nobs)
    n_exog_vars = 1 if usa_exog else 0   # dummy_post2016
    n_coef_por_ecuacion = 1 + n_exog_vars + 2 * p_bic   # const + exog + p rezagos x 2 variables
    obs_por_param = n_efectivo / n_coef_por_ecuacion
    print(f"n efectivo: {n_efectivo} | coef/ecuacion: {n_coef_por_ecuacion} "
          f"(const + {'dummy + ' if usa_exog else ''}{p_bic} rezagos x 2 variables)")
    print(f"OBSERVACIONES POR PARAMETRO: {obs_por_param:.1f}")

    summary_txt = out_dir / f"02_resumen_estimacion_{medida}.txt"
    summary_txt.write_text(str(res.summary()), encoding="utf-8")
    print(f"Guardado: {summary_txt}")

    # -- Estabilidad --
    section(f"[{medida}] 2. ESTABILIDAD: EIGENVALORES DE LA MATRIZ COMPANERA")
    eigvals = companion_eigenvalues(res.coefs)
    moduli = np.abs(eigvals)
    is_stable = bool(np.all(moduli < 1))
    is_stable_sm = bool(res.is_stable(verbose=False))
    assert is_stable == is_stable_sm, "Discrepancia entre chequeo manual y statsmodels"

    eig_table = pd.DataFrame({
        "eigenvalue_real": eigvals.real, "eigenvalue_imag": eigvals.imag,
        "modulo": moduli, "dentro_circulo_unitario": moduli < 1,
    }).sort_values("modulo", ascending=False).reset_index(drop=True)
    eig_csv = out_dir / f"03_estabilidad_eigenvalores_{medida}.csv"
    eig_table.to_csv(eig_csv, index=False)
    print(eig_table.to_string(index=False))
    print(f"Guardado: {eig_csv}")
    print(f"\n=> VAR({p_bic}) [{medida}]: {'ESTABLE' if is_stable else 'NO ESTABLE'} "
          f"(modulo maximo = {moduli.max():.4f})")
    if is_stable:
        print("La convergencia a cero de la IRF esta garantizada por la estabilidad; "
              "es propiedad del metodo, no hallazgo.")

    # -- IRF ortogonalizada, choque reescalado a +1 unidad de RONI --
    section(f"[{medida}] 3-4. IRF ORTOGONALIZADA (CHOLESKY), CHOQUE +1 UNIDAD RONI")
    irf = res.irf(hmax)
    i_shock, i_resp = 0, 1
    h_idx = np.arange(hmax + 1)

    chol_shock_sd = float(irf.P[i_shock, i_shock])
    print(f"1 D.E. estructural del choque (Cholesky) en RONI: {chol_shock_sd:.4f} "
          f"-> se reescala a +1 unidad de RONI dividiendo entre este valor.")

    subtitulo = (f"VAR({p_bic}) BIC{' +exog dummy' if usa_exog else ' SIN exog (fallback)'} | "
                 f"n_ef={n_efectivo} | obs/parametro={obs_por_param:.1f} | "
                 f"{'ESTABLE' if is_stable else 'NO ESTABLE'} (mod.max={moduli.max():.3f})")

    resp = irf.orth_irfs[:, i_resp, i_shock] / chol_shock_sd
    se_resp = irf.stderr(orth=True)[:, i_resp, i_shock] / chol_shock_sd
    table_raw = pd.DataFrame({
        "h": h_idx, "beta": resp, "se_asintotico": se_resp,
        "ic_low": resp - 1.96 * se_resp, "ic_high": resp + 1.96 * se_resp,
    })
    csv_raw = out_dir / f"04_irf_no_acumulada_{medida}_tabla.csv"
    table_raw.to_csv(csv_raw, index=False)
    print(f"\nIRF no acumulada:\n{table_raw.to_string(index=False)}")
    plot_irf(table_raw, f"IRF VAR — {medida}", subtitulo,
              UNIDADES[medida], out_dir / f"05_irf_no_acumulada_{medida}.png")

    cum = irf.orth_cum_effects[:, i_resp, i_shock] / chol_shock_sd
    se_cum = irf.cum_effect_stderr(orth=True)[:, i_resp, i_shock] / chol_shock_sd
    table_cum = pd.DataFrame({
        "h": h_idx, "beta": cum, "se_asintotico": se_cum,
        "ic_low": cum - 1.96 * se_cum, "ic_high": cum + 1.96 * se_cum,
    })
    csv_cum = out_dir / f"06_irf_acumulada_{medida}_tabla.csv"
    table_cum.to_csv(csv_cum, index=False)
    print(f"\nIRF acumulada:\n{table_cum.to_string(index=False)}")
    plot_irf(table_cum, f"IRF VAR acum. — {medida}", subtitulo,
              UNIDADES[medida] + " (acumulado)", out_dir / f"06b_irf_acumulada_{medida}.png")

    return {
        "p_bic": p_bic, "n_efectivo": n_efectivo, "obs_por_param": obs_por_param,
        "is_stable": is_stable, "max_modulus": float(moduli.max()), "usa_exog": usa_exog,
        "table_raw": table_raw, "table_cum": table_cum,
    }


# ---------------------------------------------------------------------------
# Estimacion de los 3 VAR
# ---------------------------------------------------------------------------
resultados = {}
for medida in ORDEN_MEDIDAS:
    dserie = nacional[medida].diff()
    endog_full = pd.DataFrame({"roni": roni, medida: dserie}).loc[win_start:win_end]
    exog_full = dummy.loc[win_start:win_end].rename("dummy_post2016").to_frame()
    combinado = endog_full.join(exog_full).dropna()
    endog = combinado[["roni", medida]]
    exog = combinado[["dummy_post2016"]]
    resultados[medida] = estimate_var_irf(endog, exog, OUT, medida)

# ---------------------------------------------------------------------------
# 5-6. Comparacion contra la LP, solo para ext_D0mas
# ---------------------------------------------------------------------------
section("5-6. COMPARACION IRF-VAR vs IRF-LP (ext_D0mas, diferencia)")

lp = pd.read_csv(LP_DIR / "irf_ext_D0mas_diferencia_p3_tabla.csv")
var_raw = resultados["ext_D0mas"]["table_raw"]

fig, ax = plt.subplots(figsize=(10, 6))
ax.plot(lp["h"], lp["beta"], color="teal", marker="o", markersize=3, linewidth=1.2,
        label=r"LP (1a diferencia, p=3): $\beta_h$")
ax.fill_between(lp["h"], lp["ic_low"], lp["ic_high"], color="teal", alpha=0.15, label="LP: IC 95% (HAC)")
ax.plot(var_raw["h"], var_raw["beta"], color="darkslateblue", linewidth=2.2,
        label=f"VAR({resultados['ext_D0mas']['p_bic']}) ortogonalizado")
ax.fill_between(var_raw["h"], var_raw["ic_low"], var_raw["ic_high"], color="darkslateblue", alpha=0.15,
                 label="VAR: IC 95% (asintotico)")
ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")

lp8 = lp[lp["h"] == 8].iloc[0]
var8 = var_raw[var_raw["h"] == 8].iloc[0]
ax.scatter([8], [lp8["beta"]], s=100, facecolors="none", edgecolors="teal", linewidths=2, zorder=5)
ax.scatter([8], [var8["beta"]], s=100, facecolors="none", edgecolors="darkslateblue", linewidths=2, zorder=5)
ax.annotate(f"LP h=8: {lp8['beta']:.2f}", xy=(8, lp8["beta"]), xytext=(9.5, lp8["beta"] - 5),
            fontsize=8, color="teal", arrowprops=dict(arrowstyle="->", color="teal", lw=0.8))
ax.annotate(f"VAR h=8: {var8['beta']:.2f}", xy=(8, var8["beta"]), xytext=(9.5, var8["beta"] + 4),
            fontsize=8, color="darkslateblue", arrowprops=dict(arrowstyle="->", color="darkslateblue", lw=0.8))

ax.set_xlabel("Horizonte h (meses)")
ax.set_ylabel(UNIDADES["ext_D0mas"])
ax.set_title("LP vs VAR — ext_D0mas (diferencia)", fontsize=12)
ax.legend(loc="upper right", fontsize=8)
fig.tight_layout()
comp_png = OUT / "07_comparacion_var_vs_lp_ext_D0mas.png"
fig.savefig(comp_png, dpi=150)
plt.close(fig)
print(f"Guardado: {comp_png}")

tabla_69 = pd.DataFrame({
    "h": range(6, 11),
    "beta_LP": [lp.loc[lp.h == h, "beta"].iloc[0] for h in range(6, 11)],
    "ic_low_LP": [lp.loc[lp.h == h, "ic_low"].iloc[0] for h in range(6, 11)],
    "ic_high_LP": [lp.loc[lp.h == h, "ic_high"].iloc[0] for h in range(6, 11)],
    "beta_VAR": [var_raw.loc[var_raw.h == h, "beta"].iloc[0] for h in range(6, 11)],
    "ic_low_VAR": [var_raw.loc[var_raw.h == h, "ic_low"].iloc[0] for h in range(6, 11)],
    "ic_high_VAR": [var_raw.loc[var_raw.h == h, "ic_high"].iloc[0] for h in range(6, 11)],
})
tabla_csv = OUT / "08_tabla_comparativa_h6_10.csv"
tabla_69.to_csv(tabla_csv, index=False)
print(f"\n{tabla_69.to_string(index=False)}")
print(f"Guardado: {tabla_csv}")

# ---------------------------------------------------------------------------
# RESUMEN FINAL
# ---------------------------------------------------------------------------
section("RESUMEN FINAL")

for medida in ORDEN_MEDIDAS:
    r = resultados[medida]
    t = r["table_raw"]
    sig = t.loc[(t["ic_low"] > 0) | (t["ic_high"] < 0), "h"].astype(int).tolist()
    print(f"\n### {medida}: VAR({r['p_bic']}), n_ef={r['n_efectivo']}, obs/param={r['obs_por_param']:.1f}, "
          f"{'ESTABLE' if r['is_stable'] else 'NO ESTABLE'}")
    print(f"  Horizontes con IC95% que excluye 0: {sig if sig else 'ninguno'}")
    h8 = t[t["h"] == 8].iloc[0]
    print(f"  Valor en h=8: beta={h8['beta']:.3f}, IC95%=({h8['ic_low']:.3f}, {h8['ic_high']:.3f})")

print("""

LECTURA (ext_D0mas, el hallazgo de la LP):
""")
r = resultados["ext_D0mas"]
t = r["table_raw"]
h8 = t[t["h"] == 8].iloc[0]
sig = t.loc[(t["ic_low"] > 0) | (t["ic_high"] < 0), "h"].astype(int).tolist()
eco_negativo = h8["beta"] < 0
banda_excluye_0_h8 = bool((h8["ic_low"] > 0) or (h8["ic_high"] < 0))

print(f"En h=8, el VAR da beta={h8['beta']:.3f} ({'negativo, mismo signo que la LP' if eco_negativo else 'positivo, signo CONTRARIO a la LP'}).")
print(f"Banda del VAR en h=8 {'EXCLUYE' if banda_excluye_0_h8 else 'NO excluye'} cero.")
print(f"Horizontes (de todos, h=0..18) donde la banda del VAR excluye cero: {sig if sig else 'ninguno'}")

for medida in ["dsci", "int_D2mas"]:
    r2 = resultados[medida]
    t2 = r2["table_raw"]
    sig2 = t2.loc[(t2["ic_low"] > 0) | (t2["ic_high"] < 0), "h"].astype(int).tolist()
    print(f"{medida} (que la LP clasifico nulo/inconcluso): VAR sig. horizontes = {sig2 if sig2 else 'ninguno'} "
          f"-> {'tambien sale plano, consistente' if not sig2 else 'el VAR SI encuentra algo aqui, revisar'}")

if eco_negativo and not sig:
    veredicto = "AMBIGUO"
    motivo = ("hay un eco negativo en la direccion correcta en h=8, pero la banda del VAR no excluye "
              "cero ahi (ni en ningun otro horizonte) -- consistente con que un VAR lineal amortigua "
              "efectos puntuales de un solo mes, pero no es una confirmacion estadistica independiente.")
elif eco_negativo and sig and 8 in sig:
    veredicto = "CORROBORA"
    motivo = "el VAR reproduce un efecto negativo en h=8 (o muy cerca) que ademas es estadisticamente significativo."
elif not eco_negativo:
    veredicto = "NO CORROBORA"
    motivo = "el VAR no reproduce ni siquiera el signo del hallazgo de la LP en h=8."
else:
    veredicto = "AMBIGUO"
    motivo = "resultado mixto, ver detalle arriba."

print(f"""

VEREDICTO HONESTO: {veredicto}
Motivo: {motivo}

Advertencia de rigor: un VAR lineal con dinamica geometrica (por estabilidad)
tiende a REPARTIR y AMORTIGUAR cualquier efecto concentrado en un solo
horizonte -tal como se vio en el bloque de superficie-, asi que la ausencia
de significancia puntual en el VAR no anula el hallazgo de la LP; tampoco
un eco del signo correcto sin significancia lo confirma de forma
independiente. Es evidencia parcial, a favor de la DIRECCION del efecto,
no de su magnitud ni de su presencia puntual en h=8 exactamente.
""")
