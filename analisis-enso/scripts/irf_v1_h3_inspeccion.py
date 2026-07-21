"""
Fase 2.d - Inspeccion puntual: regresion completa de UN solo horizonte
(h=3) de la IRF Variante 1 (log-nivel acumulado) de irf_base_simetrica.py.

No reestima toda la IRF. Misma especificacion y datos exactos:
RONI en niveles, ventana 1993-01 a 2026-04, p=4, HAC maxlags=h+1.
Solo diagnostico: no grafica nada.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / "inputs"
OUT = BASE / "outputs" / "irf"

pd.set_option("display.width", 140)

P = 4
H = 3  # horizonte unico a inspeccionar

# ---------------------------------------------------------------------------
# Carga y ventana de solape (identico a irf_base_simetrica.py)
# ---------------------------------------------------------------------------
roni_raw = pd.read_csv(INPUTS / "roni_tidy.csv")
igae_raw = pd.read_csv(INPUTS / "igae_primario.csv")

roni = roni_raw.copy()
roni["date_approx"] = pd.to_datetime(roni["date_approx"])
roni = roni.set_index("date_approx").sort_index()["roni"]

igae = igae_raw.copy()
igae["fecha"] = pd.to_datetime(igae["fecha"])
igae = igae.set_index("fecha").sort_index()["igae_primario_desest"]

win_start = max(roni.index.min(), igae.index.min())
win_end = min(roni.index.max(), igae.index.max())
assert win_start == pd.Timestamp("1993-01-01")
assert win_end == pd.Timestamp("2026-04-01")

log_igae = np.log(igae)

# ---------------------------------------------------------------------------
# Construccion de y y X para h=3, Variante 1 (cum_log) — misma mecanica que
# la funcion local_projection() de irf_base_simetrica.py
# ---------------------------------------------------------------------------
base = log_igae
ctrl = log_igae.diff()

# y(h)_t = log(igae_{t+h}) - log(igae_{t-1})
y = base.shift(-H) - base.shift(1)

df = pd.DataFrame(index=base.index)
df["y"] = y
df["x0"] = roni  # choque contemporaneo RONI_t
for j in range(1, P + 1):
    df[f"roni_lag{j}"] = roni.shift(j)
    df[f"ctrl_lag{j}"] = ctrl.shift(j)

df = df.loc[win_start:win_end].dropna()

xcols = (["x0"]
         + [f"roni_lag{j}" for j in range(1, P + 1)]
         + [f"ctrl_lag{j}" for j in range(1, P + 1)])
X = sm.add_constant(df[xcols])
y_fit = df["y"]

model = sm.OLS(y_fit, X).fit(cov_type="HAC", cov_kwds={"maxlags": H + 1})

print("=" * 78)
print(f"REGRESION COMPLETA — Variante 1 (log-nivel acumulado), horizonte h={H}")
print("y_t = log(igae_t+3) - log(igae_t-1)")
print("Regresores: const, x0=RONI_t, 4 rezagos de RONI, 4 rezagos de Dlog(igae)")
print(f"cov_type='HAC', maxlags={H + 1}")
print("=" * 78)
print(model.summary())

# ---------------------------------------------------------------------------
# Fila limpia del coeficiente de interes (RONI_t = x0)
# ---------------------------------------------------------------------------
beta = model.params["x0"]
se = model.bse["x0"]
ic_low, ic_high = model.conf_int().loc["x0"]
t_val = model.tvalues["x0"]
p_val = model.pvalues["x0"]

print("\n" + "=" * 78)
print("FILA LIMPIA — coeficiente de RONI_t (x0), h=3")
print("=" * 78)
print(f"coef        = {beta:.6f}")
print(f"std err HAC = {se:.6f}")
print(f"t           = {t_val:.4f}")
print(f"P>|t|       = {p_val:.4f}")
print(f"IC 95%      = [{ic_low:.6f}, {ic_high:.6f}]   (statsmodels conf_int)")
print(f"IC 95% manual (beta +/- 1.96*SE) = [{beta - 1.96 * se:.6f}, {beta + 1.96 * se:.6f}]")

# ---------------------------------------------------------------------------
# Verificacion de consistencia contra la tabla ya exportada de la IRF completa
# ---------------------------------------------------------------------------
print("\n" + "=" * 78)
print("VERIFICACION DE CONSISTENCIA")
print("=" * 78)
print(f"n_obs efectivas usadas en esta regresion: {int(model.nobs)}")

csv_path = OUT / "01_irf_variante1_cumlog_tabla.csv"
tabla = pd.read_csv(csv_path)
row = tabla.loc[tabla["h"] == H].iloc[0]

print(f"\nComparacion contra {csv_path.name} (fila h={H}):")
print(f"  beta   -> aqui: {beta:.10f}   | CSV: {row['beta']:.10f}   | "
      f"identico: {np.isclose(beta, row['beta'])}")
print(f"  se_hac -> aqui: {se:.10f}   | CSV: {row['se_hac']:.10f}   | "
      f"identico: {np.isclose(se, row['se_hac'])}")
print(f"  n_obs  -> aqui: {int(model.nobs)}            | CSV: {int(row['n_obs'])}            | "
      f"identico: {int(model.nobs) == int(row['n_obs'])}")
