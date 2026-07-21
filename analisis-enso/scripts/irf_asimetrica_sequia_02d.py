"""
Fase 2.d (sequia) - IRF ASIMETRICA (El Nino vs La Nina) sobre ext_D0mas,
particionando el choque simetrico ya detectado (h=8, 1a diferencia,
beta=-10.55, robusto a p=2/3/9 -- ver outputs/sequia/irf/).

REGLA DE ORO: ambas fases se estiman en UNA SOLA regresion conjunta por
horizonte, con exactamente los mismos controles (dummy metodologia, p
rezagos de la propia serie, p rezagos de RONI), mismos horizontes h=0..18,
mismo HAC maxlags=h+1. Solo el choque contemporaneo se particiona en dos
regresores: (D_nino_t * RONI_t) y (D_nina_t * RONI_t). Nada mas cambia
entre fases -- cualquier diferencia en beta_nino vs beta_nina es evidencia
de asimetria de los datos, no de trato distinto en la especificacion.

NULO DEL WALD -- NOTA IMPORTANTE (resuelta con el usuario antes de correr):
H0: beta_nino_h = beta_nina_h (IGUALDAD), no beta_nino_h = -beta_nina_h.
Derivacion: con el regresor literal D_nina_t*RONI_t (RONI en signo nativo,
negativo durante La Nina), la fisica esperada (mas RONI -> menos sequia, en
CUALQUIER fase) implica que tanto beta_nino como beta_nina deben salir
NEGATIVOS bajo simetria (mismo coeficiente marginal de RONI en ambas
fases). Por tanto "sin asimetria" = beta_nino=beta_nina (misma pendiente),
no beta_nino=-beta_nina (pendientes opuestas, que ni siquiera se cumpliria
en el caso simetrico esperado). Confirmado con el usuario via pregunta
directa antes de estimar.

Para la lectura visual de "evento tipico" (seccion 4b): se grafica
beta_nino_h*(+1) y beta_nina_h*(-1) -- bajo beta_nino=beta_nina (simetria),
estas dos curvas son reflejos exactas una de la otra a traves del cero
(si beta_nino=beta_nina=b, entonces beta_nino*1=b y beta_nina*(-1)=-b).
Si divergen en magnitud, esa es la asimetria.
"""
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.api as sm
from scipy import stats

BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / "inputs"
DIAG = BASE / "outputs" / "sequia" / "diagnostico"
OUT = BASE / "outputs" / "sequia" / "irf_asimetrica"
OUT.mkdir(parents=True, exist_ok=True)

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 24)

HMAX = 18
P_MAIN = 3
P_ROBUSTEZ = [2, 9]
SD_HIST_DEXT = 9.641   # sd historica de Delta ext_D0mas, ya reportada en el paso de diagnostico
UNIDAD = "% area D0+ (puntos)"
SEP = "=" * 78


def section(title):
    print("\n" + SEP)
    print(title)
    print(SEP)


# ---------------------------------------------------------------------------
# Carga de insumos
# ---------------------------------------------------------------------------
section("CARGA DE INSUMOS Y VENTANA")

nacional = pd.read_csv(DIAG / "01_series_nacionales.csv", index_col="fecha", parse_dates=True)
dummy = pd.read_csv(DIAG / "02_dummy_metodologia.csv", index_col="fecha", parse_dates=True)["metodologia_post2016"]

roni_raw = pd.read_csv(INPUTS / "roni_tidy.csv")
roni_raw["date_approx"] = pd.to_datetime(roni_raw["date_approx"])
roni = roni_raw.set_index("date_approx").sort_index()["roni"]

win_start = pd.Timestamp("2003-01-01")
win_end = pd.Timestamp("2026-04-01")
n_ventana = len(pd.date_range(win_start, win_end, freq="MS"))
print(f"Ventana: {win_start.date()} a {win_end.date()} (n={n_ventana})")
assert n_ventana == 280

y = nacional["ext_D0mas"].diff().loc[win_start:win_end]
roni_win = roni.loc[win_start:win_end]
dummy_win = dummy.loc[win_start:win_end]

# ---------------------------------------------------------------------------
# 1. Construccion del choque asimetrico: D_nino, D_nina desde roni_events.csv
# ---------------------------------------------------------------------------
section("1. CONSTRUCCION DEL CHOQUE ASIMETRICO (D_nino, D_nina)")

eventos = pd.read_csv(INPUTS / "roni_events.csv")
eventos["start_date"] = pd.to_datetime(eventos["start_date"])
eventos["end_date"] = pd.to_datetime(eventos["end_date"])

en_ventana = eventos[(eventos["end_date"] >= win_start) & (eventos["start_date"] <= win_end)]
nino_ev = en_ventana[en_ventana["event_type"] == "El Nino"].copy()
nina_ev = en_ventana[en_ventana["event_type"] == "La Nina"].copy()

idx = pd.date_range(win_start, win_end, freq="MS")
D_nino = pd.Series(0, index=idx, dtype=int)
D_nina = pd.Series(0, index=idx, dtype=int)
for _, ev in nino_ev.iterrows():
    D_nino.loc[max(ev["start_date"], win_start):min(ev["end_date"], win_end)] = 1
for _, ev in nina_ev.iterrows():
    D_nina.loc[max(ev["start_date"], win_start):min(ev["end_date"], win_end)] = 1

overlap = int(((D_nino == 1) & (D_nina == 1)).sum())
print(f"Meses Nino en la ventana: {int(D_nino.sum())} | Meses Nina: {int(D_nina.sum())} | "
      f"Meses neutrales: {n_ventana - int(D_nino.sum()) - int(D_nina.sum())}")
print(f"Episodios de El Nino que tocan la ventana: {len(nino_ev)} (n efectivo real para inferencia por fase)")
print(f"Episodios de La Nina que tocan la ventana: {len(nina_ev)}")
print(f"Meses marcados en ambas fases a la vez (deberia ser 0): {overlap}")
assert overlap == 0, "D_nino y D_nina se solapan -- revisar roni_events.csv"

peak_nino_medio = nino_ev["peak_value"].mean()
peak_nina_medio = nina_ev["peak_value"].mean()
print(f"\nRONI pico medio de los episodios de Nino en la ventana: {peak_nino_medio:.3f}")
print(f"RONI pico medio de los episodios de Nina en la ventana: {peak_nina_medio:.3f}")

# ---------------------------------------------------------------------------
# 2-3. LP asimetrica: funcion generica con Wald H0: beta_nino_h = beta_nina_h
# ---------------------------------------------------------------------------
section("2-3. FUNCION LP ASIMETRICA Y ESTIMACION h=0..18")


def local_projection_asimetrica(y, roni, D_nino, D_nina, dummy, p, hmax=HMAX):
    rows = []
    for h in range(hmax + 1):
        df = pd.DataFrame(index=y.index)
        df["y_h"] = y.shift(-h)
        df["x_nino"] = D_nino * roni
        df["x_nina"] = D_nina * roni
        df["dummy_h"] = dummy.shift(-h)
        for j in range(1, p + 1):
            df[f"y_lag{j}"] = y.shift(j)
            df[f"roni_lag{j}"] = roni.shift(j)
        df = df.dropna()

        xcols = (["x_nino", "x_nina", "dummy_h"]
                 + [f"roni_lag{j}" for j in range(1, p + 1)]
                 + [f"y_lag{j}" for j in range(1, p + 1)])
        X = sm.add_constant(df[xcols])
        model = sm.OLS(df["y_h"], X).fit(cov_type="HAC", cov_kwds={"maxlags": h + 1})

        b_nino, se_nino = model.params["x_nino"], model.bse["x_nino"]
        b_nina, se_nina = model.params["x_nina"], model.bse["x_nina"]

        wald = model.t_test("x_nino = x_nina")
        wald_t = float(np.ravel(wald.tvalue)[0])
        wald_p = float(np.ravel(wald.pvalue)[0])

        rows.append({
            "h": h,
            "beta_nino": b_nino, "se_nino": se_nino,
            "ic_low_nino": b_nino - 1.96 * se_nino, "ic_high_nino": b_nino + 1.96 * se_nino,
            "beta_nina": b_nina, "se_nina": se_nina,
            "ic_low_nina": b_nina - 1.96 * se_nina, "ic_high_nina": b_nina + 1.96 * se_nina,
            "wald_t": wald_t, "wald_p": wald_p,
            "n_obs": int(model.nobs),
        })
    return pd.DataFrame(rows)


tablas = {}
for p in [P_MAIN] + P_ROBUSTEZ:
    t = local_projection_asimetrica(y, roni_win, D_nino, D_nina, dummy_win, p=p)
    tablas[p] = t
    t.to_csv(OUT / f"irf_asimetrica_ext_D0mas_p{p}_tabla.csv", index=False)
    print(f"p={p}: estimado, n_obs h=0 = {t['n_obs'].iloc[0]}, n_obs h=18 = {t['n_obs'].iloc[-1]}")

t3 = tablas[P_MAIN]
print(f"\nTabla completa (p=3):\n{t3.to_string(index=False)}")

# ---------------------------------------------------------------------------
# 4a. Grafica: las dos IRF crudas superpuestas
# ---------------------------------------------------------------------------
section("4a. GRAFICA: IRF NINO vs NINA (CRUDAS, CON BANDAS)")

fig, ax = plt.subplots(figsize=(10, 6))
ax.plot(t3["h"], t3["beta_nino"], color="crimson", marker="o", markersize=3, linewidth=1.6, label=r"$\beta_{nino,h}$")
ax.fill_between(t3["h"], t3["ic_low_nino"], t3["ic_high_nino"], color="crimson", alpha=0.15)
ax.plot(t3["h"], t3["beta_nina"], color="steelblue", marker="o", markersize=3, linewidth=1.6, label=r"$\beta_{nina,h}$")
ax.fill_between(t3["h"], t3["ic_low_nina"], t3["ic_high_nina"], color="steelblue", alpha=0.15)
ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
ax.axvline(8, color="black", linewidth=0.8, linestyle=":")
ax.set_xlabel("Horizonte h (meses)")
ax.set_ylabel(f"{UNIDAD} por unidad de RONI")
ax.set_title("IRF asimetrica — ext_D0mas (Nino vs Nina)", fontsize=12)
ax.legend(loc="best", fontsize=9)
fig.tight_layout()
fig.savefig(OUT / "01_irf_nino_vs_nina.png", dpi=150)
plt.close(fig)
print(f"Guardado: {OUT / '01_irf_nino_vs_nina.png'}")

# ---------------------------------------------------------------------------
# 4b. Grafica: respuesta a evento tipico (signo flip en Nina)
# ---------------------------------------------------------------------------
section("4b. GRAFICA: RESPUESTA A EVENTO TIPICO (beta_nino*+1 vs beta_nina*-1)")

efecto_nino = t3["beta_nino"] * 1
efecto_nina = t3["beta_nina"] * -1
ic_nino_low, ic_nino_high = t3["ic_low_nino"] * 1, t3["ic_high_nino"] * 1
ic_nina_low, ic_nina_high = t3["ic_high_nina"] * -1, t3["ic_low_nina"] * -1  # invertir con el signo

fig, ax = plt.subplots(figsize=(10, 6))
ax.plot(t3["h"], efecto_nino, color="crimson", marker="o", markersize=3, linewidth=1.6, label="evento Nino tipico (RONI=+1)")
ax.fill_between(t3["h"], ic_nino_low, ic_nino_high, color="crimson", alpha=0.15)
ax.plot(t3["h"], efecto_nina, color="steelblue", marker="o", markersize=3, linewidth=1.6, label="evento Nina tipico (RONI=-1)")
ax.fill_between(t3["h"], ic_nina_low, ic_nina_high, color="steelblue", alpha=0.15)
ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
ax.axvline(8, color="black", linewidth=0.8, linestyle=":")
ax.set_xlabel("Horizonte h (meses)")
ax.set_ylabel(f"{UNIDAD}")
ax.set_title("Efecto de un evento tipico por fase — ext_D0mas", fontsize=12)
ax.legend(loc="best", fontsize=9)
fig.tight_layout()
fig.savefig(OUT / "02_efecto_evento_tipico.png", dpi=150)
plt.close(fig)
print(f"Guardado: {OUT / '02_efecto_evento_tipico.png'}")

# ---------------------------------------------------------------------------
# 5. Wald por horizonte + Wald conjunto h=0..12
# ---------------------------------------------------------------------------
section("5. WALD POR HORIZONTE (H0: beta_nino_h = beta_nina_h) Y CONJUNTO h=0..12")

print("ADVERTENCIA: el n efectivo real para esta pregunta NO es n=280 meses -- es el "
      f"NUMERO DE EPISODIOS ({len(nino_ev)} Nino, {len(nina_ev)} Nina). El poder para "
      "detectar asimetria con tan pocos episodios independientes es limitado: "
      "'no rechazo H0' debe leerse como 'no alcanzo a verlo con esta muestra', "
      "NO como 'confirmado que no hay asimetria'.")

print(f"\n{t3[['h','beta_nino','beta_nina','wald_t','wald_p']].to_string(index=False)}")

sig_h = t3.loc[t3["wald_p"] < 0.05, "h"].astype(int).tolist()
print(f"\nHorizontes con Wald p<0.05 (rechazan igualdad): {sig_h if sig_h else 'ninguno'}")
print(f"Atencion h=8 (pico simetrico): wald_p = {t3.loc[t3.h==8,'wald_p'].iloc[0]:.4f}")
print("Atencion h=1..4 (donde el VAR de robustez ponia la accion temprana):")
print(t3.loc[t3.h.between(1, 4), ["h", "beta_nino", "beta_nina", "wald_p"]].to_string(index=False))

# Wald conjunto h=0..12: suma de estadisticos t^2 (chi2 con 1 gl cada uno).
# CAVEAT explicito: esto asume independencia entre horizontes, lo cual es
# FALSO (la LP usa muestras traslapadas entre horizontes vecinos) -- se
# reporta como heuristica aproximada, no como prueba conjunta exacta (una
# prueba exacta exigiria estimar un sistema SUR con covarianza cruzada entre
# horizontes, fuera del alcance de este script).
sub = t3[t3.h <= 12]
joint_stat = float((sub["wald_t"] ** 2).sum())
joint_df = len(sub)
joint_p = float(stats.chi2.sf(joint_stat, df=joint_df))
print(f"\nWALD CONJUNTO h=0..12 (heuristica: suma de t_h^2 ~ chi2({joint_df}) "
      f"BAJO INDEPENDENCIA ENTRE HORIZONTES -- supuesto FALSO, ver nota abajo):")
print(f"  Estadistico = {joint_stat:.3f}, p-valor aproximado = {joint_p:.4f}")
print("  NOTA: los horizontes de una LP comparten datos traslapados (rezagos, muestras "
      "solapadas), asi que esta suma NO es una prueba conjunta exacta -- es una lectura "
      "direccional. Una prueba rigurosa exigiria un sistema SUR con covarianza cruzada "
      "entre horizontes, que este script no estima (fuera de alcance).")

wald_csv = OUT / "03_wald_por_horizonte.csv"
t3[["h", "beta_nino", "beta_nina", "wald_t", "wald_p"]].to_csv(wald_csv, index=False)
print(f"\nGuardado: {wald_csv}")

# ---------------------------------------------------------------------------
# 7. Magnitud: beta significativo x RONI pico medio de la fase
# ---------------------------------------------------------------------------
section("7. MAGNITUD: BETA x RONI PICO MEDIO DE LA FASE, vs SD HISTORICA (9.64)")

mag_rows = []
for h in range(HMAX + 1):
    fila = t3[t3.h == h].iloc[0]
    mag_nino = fila["beta_nino"] * peak_nino_medio
    mag_nina = fila["beta_nina"] * peak_nina_medio
    mag_rows.append({
        "h": h, "beta_nino": fila["beta_nino"], "mag_nino_evento_tipico": mag_nino,
        "beta_nina": fila["beta_nina"], "mag_nina_evento_tipico": mag_nina,
        "mag_nino_en_sd": mag_nino / SD_HIST_DEXT, "mag_nina_en_sd": mag_nina / SD_HIST_DEXT,
    })
mag_table = pd.DataFrame(mag_rows)
mag_csv = OUT / "04_magnitud_evento_tipico.csv"
mag_table.to_csv(mag_csv, index=False)
print(f"h=8 y h=1..4 (los de interes):")
print(mag_table[mag_table.h.isin([1, 2, 3, 4, 8])].to_string(index=False))
print(f"\nGuardado: {mag_csv}")

# ---------------------------------------------------------------------------
# 8. Acumulados por fase h=0..8 y h=0..12
# ---------------------------------------------------------------------------
section("8. ACUMULADOS POR FASE (h=0..8 y h=0..12)")

cum_nino_8 = t3.loc[t3.h <= 8, "beta_nino"].sum()
cum_nino_12 = t3.loc[t3.h <= 12, "beta_nino"].sum()
cum_nina_8 = t3.loc[t3.h <= 8, "beta_nina"].sum()
cum_nina_12 = t3.loc[t3.h <= 12, "beta_nina"].sum()
print(f"Nino: suma beta h=0..8 = {cum_nino_8:.3f} | h=0..12 = {cum_nino_12:.3f}")
print(f"Nina: suma beta h=0..8 = {cum_nina_8:.3f} | h=0..12 = {cum_nina_12:.3f}")
print("(cerca de 0 en h=12 => transitorio; lejos de 0 y sostenido => mas permanente)")

# ---------------------------------------------------------------------------
# 9. Robustez a p=2/9 de los horizontes significativos de cada fase
# ---------------------------------------------------------------------------
section("9. ROBUSTEZ A p=2/9")


def horizontes_sig(tabla, col_beta, col_ic_low, col_ic_high):
    return tabla.loc[(tabla[col_ic_low] > 0) | (tabla[col_ic_high] < 0), "h"].astype(int).tolist()


for fase, b, lo, hi in [("nino", "beta_nino", "ic_low_nino", "ic_high_nino"),
                         ("nina", "beta_nina", "ic_low_nina", "ic_high_nina")]:
    sig3 = horizontes_sig(t3, b, lo, hi)
    print(f"\n{fase}: horizontes sig. p=3 = {sig3 if sig3 else 'ninguno'}")
    for h in sig3:
        signo3 = np.sign(t3.loc[t3.h == h, b].iloc[0])
        sobrevive = []
        for p in P_ROBUSTEZ:
            tp = tablas[p]
            fila = tp[tp.h == h].iloc[0]
            sig_p = bool((fila[lo] > 0) or (fila[hi] < 0))
            signo_p = np.sign(fila[b])
            sobrevive.append(p if (sig_p and signo_p == signo3) else None)
        sobrevive = [p for p in sobrevive if p is not None]
        print(f"  h={h}: sobrevive en p={sobrevive if sobrevive else 'ninguno'}")

# ---------------------------------------------------------------------------
# RESUMEN FINAL
# ---------------------------------------------------------------------------
section("RESUMEN FINAL")

sig_nino = horizontes_sig(t3, "beta_nino", "ic_low_nino", "ic_high_nino")
sig_nina = horizontes_sig(t3, "beta_nina", "ic_low_nina", "ic_high_nina")

print(f"(a) h=8 simetrico -- vive en Nino, Nina, ambas o ninguna:")
print(f"    Nino h=8: beta={t3.loc[t3.h==8,'beta_nino'].iloc[0]:.3f}, "
      f"sig={8 in sig_nino}")
print(f"    Nina h=8: beta={t3.loc[t3.h==8,'beta_nina'].iloc[0]:.3f}, "
      f"sig={8 in sig_nina}")

print(f"\n(b) actividad temprana h=1..4 -- vive en alguna fase:")
print(f"    Nino sig. en h=1..4: {[h for h in sig_nino if 1<=h<=4] or 'ninguno'}")
print(f"    Nina sig. en h=1..4: {[h for h in sig_nina if 1<=h<=4] or 'ninguno'}")

abs_nino_max = t3["beta_nino"].abs().max()
abs_nina_max = t3["beta_nina"].abs().max()
print(f"\n(c) |beta_nina| vs |beta_nino| (maximo sobre h=0..18): "
      f"|Nina|={abs_nina_max:.3f} vs |Nino|={abs_nino_max:.3f} "
      f"-> razon Nina/Nino = {abs_nina_max/abs_nino_max:.2f}x "
      f"({'consistente' if abs_nina_max > abs_nino_max else 'NO consistente'} con la prediccion de que |Nina|>|Nino|)")

print(f"\n(d) Veredicto Wald (con caveat de poder -- n efectivo = {len(nino_ev)} episodios Nino, "
      f"{len(nina_ev)} episodios Nina):")
print(f"    Horizontes con Wald p<0.05: {sig_h if sig_h else 'ninguno'}")
print(f"    Wald conjunto h=0..12 (heuristico): estadistico={joint_stat:.2f}, p={joint_p:.4f}")

if sig_h:
    clasificacion = "ASIMETRIA DETECTADA"
elif not sig_nino and not sig_nina:
    clasificacion = "INCONCLUSO"
else:
    clasificacion = "SIMETRIA NO RECHAZADA"

print(f"\n(e) CLASIFICACION HONESTA: {clasificacion}")

print(f"""

Frase de herencia para quien retome:
Con {len(nino_ev)} episodios de Nino y {len(nina_ev)} de Nina en la ventana 2003-2026,
el poder para separar Nino de Nina es limitado incluso si la asimetria fisica es real;
"{clasificacion}" describe lo que ESTA MUESTRA alcanza a mostrar, no un veredicto
definitivo sobre la fisica ENSO-sequia. El hallazgo simetrico de h=8 (beta=-10.55)
{'SI reaparece de forma clara en al menos una fase' if (8 in sig_nino or 8 in sig_nina) else 'NO reaparece limpio en ninguna fase por separado -- se diluye al partir la muestra, consistente con que separar en dos mitades reduce la potencia estadistica para detectar un efecto que ya era marginal'}.
""")
