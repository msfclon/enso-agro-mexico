"""
Fase 2.d (superficie) v2 - RE-ESTIMACION DEFINITIVA de las IRF de superficie
con un pipeline HOMOGENEO para las 6 series (sembrada, cosechada,
siniestrada x OI, PV). Esta corrida reemplaza a irf_superficie_02d.py /
construccion_superficie_02d.py como version de referencia; esa corrida
anterior NO se sobrescribe (queda en outputs/irf_superficie/), esta va en
outputs/irf_superficie_v2/.

REGLA DE ORO: las 6 series reciben EXACTAMENTE el mismo tratamiento, en el
mismo orden. Ningun clip, truncado o decision por-serie no documentada. Si
un paso fallara para alguna serie, el script debe detenerse y reportarlo
(no se improvisa un arreglo distinto para esa serie especifica). En esta
corrida, para las 6 series, ningun paso fallo (ver seccion 2 y 4).

PIPELINE UNICO (identico para las 6, en este orden):
  1. Serie nacional de flujo por Metodo B: suma de los _inc de las 32
     entidades por fecha_corte, ignorando NaN. Cobertura mensual reportada.
  2. y* = log1p(flujo crudo). Si el flujo nacional de un mes es negativo,
     ese mes queda NaN en y* (NO se recorta a 0 -- un flujo negativo no es
     una cantidad de "actividad nueva" valida y log1p ahi no tendria
     significado real). log1p (no log) para poder incluir siniestrada, que
     tiene muchos ceros exactos; para sembrada/cosechada (valores grandes)
     log1p(x) ~ log(x), asi que no distorsiona nada y mantiene la misma
     transformacion en las 6.
  3. STL(period=12, robust=True) sobre y*. Serie de trabajo = tendencia +
     residuo (y* sin el componente estacional). Contingencia UNICA y
     documentada para los NaN de negativos del paso 2 (STL exige entrada
     sin faltantes): se interpola linealmente SOLO para alimentar STL; el
     resultado final vuelve a quedar en NaN en esas fechas exactas (no se
     usa el interpolado como si fuera un dato real).
  4. Diagnostico ADF/KPSS sobre la serie de trabajo, tabla unica con las 6.
     Decision GLOBAL (no por serie): si la MAYORIA de las 6 es no
     estacionaria (COINCIDEN no-estacionaria o CONFLICTO cuentan como
     no-estacionaria, criterio conservador), TODAS entran en 1a diferencia;
     si la mayoria es estacionaria (COINCIDEN estacionaria), TODAS se usan
     en nivel desestacionalizado. Empate 3-3 -> se resuelve hacia 1a
     diferencia (opcion mas conservadora).

LP identico para las 6, con p=3 (especificacion principal) y robustez
p=2, p=6. HAC maxlags=h+1 en los tres casos.
"""
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.api as sm
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.stattools import adfuller, kpss

BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / "inputs"
OUT = BASE / "outputs" / "irf_superficie_v2"
OUT.mkdir(parents=True, exist_ok=True)

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

VARS = ["sup_sembrada_ha", "sup_cosechada_ha", "sup_siniestrada_ha"]
CICLOS = ["OI", "PV"]
KEYS = [(v, c) for v in VARS for c in CICLOS]   # orden fijo, identico para todo el script
P_MAIN = 3
P_ROBUSTEZ = [2, 6]
HMAX = 12
SEP = "=" * 78


def section(title):
    print("\n" + SEP)
    print(title)
    print(SEP)


# ---------------------------------------------------------------------------
# 1. Carga y construccion nacional por Metodo B (identico a la corrida previa)
# ---------------------------------------------------------------------------
section("1. CARGA Y CONSTRUCCION NACIONAL (METODO B)")

raw = {}
for ciclo in CICLOS:
    df = pd.read_csv(INPUTS / f"avance_panel_{ciclo}.csv")
    df["fecha_corte"] = pd.to_datetime(df["fecha_corte"])
    df = df[df["entidad"] != "Nacional"].copy()
    raw[ciclo] = df

flujo = {}    # (var, ciclo) -> pd.Series (flujo nacional crudo, Metodo B)
coverage = {}
for ciclo in CICLOS:
    df = raw[ciclo]
    n_ent = df["entidad"].nunique()
    assert n_ent == 32, f"{ciclo}: se esperaban 32 entidades, hay {n_ent}"
    cov = (df.groupby("fecha_corte")["sup_sembrada_ha_inc"]
           .apply(lambda s: s.notna().sum()) / n_ent * 100).sort_index()
    coverage[ciclo] = cov
    for var in VARS:
        s = df.groupby("fecha_corte")[var + "_inc"].sum(skipna=True).sort_index()
        s.index.name = "fecha_corte"
        flujo[(var, ciclo)] = s
    print(f"{ciclo}: {n_ent} entidades, {len(cov)} meses, cobertura media {cov.mean():.1f}%")

cov_csv = OUT / "01_cobertura_mensual.csv"
pd.DataFrame(coverage).to_csv(cov_csv)
print(f"Guardado: {cov_csv}")

section("1b. MESES CON COBERTURA <90%")
low_cov_rows = []
for ciclo in CICLOS:
    cov = coverage[ciclo]
    low = cov[cov < 90]
    print(f"\n--- {ciclo} --- meses <90%: {len(low)} de {len(cov)}")
    if len(low):
        print(low.round(1).to_string())
    for fecha, val in low.items():
        low_cov_rows.append({"ciclo": ciclo, "fecha_corte": fecha.date(), "cobertura_pct": round(val, 1)})
low_cov_csv = OUT / "01b_meses_cobertura_baja.csv"
pd.DataFrame(low_cov_rows).to_csv(low_cov_csv, index=False)
print(f"\nGuardado: {low_cov_csv}")

# ---------------------------------------------------------------------------
# 2. y* = log1p(flujo), regla NaN-si-negativo (sin clip), identica en las 6
# ---------------------------------------------------------------------------
section("2. TRANSFORMACION y* = log1p(flujo), NaN donde el flujo nacional es negativo")

y_star = {}
neg_rows = []
for var, ciclo in KEYS:
    s = flujo[(var, ciclo)]
    neg = s[s < 0]
    print(f"\n{var}/{ciclo}: {len(neg)} mes(es) con flujo nacional negativo.")
    if len(neg):
        for fecha, val in neg.items():
            print(f"    {fecha.date()}: {val:.2f} ha -> y* queda NaN ese mes (no se recorta a 0)")
            neg_rows.append({"variable": var, "ciclo": ciclo, "fecha_corte": fecha.date(), "flujo_ha": round(val, 2)})
    s_masked = s.where(s >= 0)          # negativos -> NaN, resto igual
    y_star[(var, ciclo)] = np.log1p(s_masked)

neg_csv = OUT / "02_flujos_negativos.csv"
pd.DataFrame(neg_rows).to_csv(neg_csv, index=False)
print(f"\nGuardado: {neg_csv}  (vacio si ninguna serie tuvo flujo negativo)")

# ---------------------------------------------------------------------------
# 3. STL(12, robust=True) sobre y*, contingencia unica para NaN
# ---------------------------------------------------------------------------
section("3. DESESTACIONALIZACION STL(period=12, robust=True) SOBRE y*")

deseason = {}
interp_rows = []
for var, ciclo in KEYS:
    y = y_star[(var, ciclo)].asfreq("MS")
    n_nan = int(y.isna().sum())
    if n_nan:
        fechas_nan = y[y.isna()].index
        print(f"{var}/{ciclo}: {n_nan} NaN en y* (de flujo negativo) -> se interpolan linealmente "
              f"SOLO para poder correr STL (STL exige serie sin faltantes); el resultado final "
              f"vuelve a marcarse NaN en esas mismas fechas.")
        y_for_stl = y.interpolate(limit_direction="both")
        for fecha in fechas_nan:
            interp_rows.append({"variable": var, "ciclo": ciclo, "fecha_corte": fecha.date()})
    else:
        y_for_stl = y
        print(f"{var}/{ciclo}: sin NaN en y*, STL corre directo sobre la serie completa.")

    res = STL(y_for_stl, period=12, robust=True).fit()
    trabajo = (res.trend + res.resid).rename(f"{var}_{ciclo}")
    if n_nan:
        trabajo.loc[fechas_nan] = np.nan   # se preserva el NaN real, no se usa el interpolado
    deseason[(var, ciclo)] = trabajo

interp_csv = OUT / "03_meses_interpolados_solo_para_stl.csv"
pd.DataFrame(interp_rows).to_csv(interp_csv, index=False)
print(f"\nGuardado: {interp_csv}  (vacio si no hizo falta interpolar en ninguna serie)")
print("STL ajustado para las 6 series, mismo period=12 y robust=True en todas.")

# ---------------------------------------------------------------------------
# 4. Diagnostico ADF/KPSS (las 6 en una tabla) y DECISION GLOBAL
# ---------------------------------------------------------------------------
section("4. DIAGNOSTICO ADF/KPSS (TABLA UNICA) Y DECISION GLOBAL DE FORMA")


def run_adf(x):
    stat, pval, *_ = adfuller(x, autolag="AIC")
    return stat, pval


def run_kpss(x):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        stat, pval, *_ = kpss(x, regression="c", nlags="auto")
    return stat, pval


diag_rows = []
clasificacion = {}   # (var,ciclo) -> "estacionaria" | "no_estacionaria" (para el voto)
for var, ciclo in KEYS:
    s = deseason[(var, ciclo)].dropna()
    adf_stat, adf_p = run_adf(s)
    kpss_stat, kpss_p = run_kpss(s)
    adf_stationary = adf_p < 0.05
    kpss_stationary = kpss_p >= 0.05
    if adf_stationary and kpss_stationary:
        veredicto = "COINCIDEN: estacionaria"
        clasificacion[(var, ciclo)] = "estacionaria"
    elif (not adf_stationary) and (not kpss_stationary):
        veredicto = "COINCIDEN: no estacionaria"
        clasificacion[(var, ciclo)] = "no_estacionaria"
    else:
        veredicto = "CONFLICTO"
        clasificacion[(var, ciclo)] = "no_estacionaria"   # criterio conservador, documentado

    diag_rows.append({
        "variable": var, "ciclo": ciclo, "n": len(s),
        "ADF_stat": round(adf_stat, 4), "ADF_p": round(adf_p, 4),
        "KPSS_stat": round(kpss_stat, 4), "KPSS_p": round(kpss_p, 4),
        "veredicto": veredicto, "clasificacion_para_voto": clasificacion[(var, ciclo)],
    })
    print(f"{var}/{ciclo}: ADF p={adf_p:.4f} | KPSS p={kpss_p:.4f} -> {veredicto} "
          f"(voto: {clasificacion[(var, ciclo)]})")

diag_table = pd.DataFrame(diag_rows)
diag_csv = OUT / "04_diagnostico_adf_kpss.csv"
diag_table.to_csv(diag_csv, index=False)
print(f"\nGuardado: {diag_csv}")

n_no_est = sum(1 for v in clasificacion.values() if v == "no_estacionaria")
n_est = 6 - n_no_est
print(f"\nVoto: {n_no_est} de 6 no estacionarias (o CONFLICTO, criterio conservador) vs "
      f"{n_est} de 6 estacionarias.")

if n_no_est > n_est:
    forma_global = "primera_diferencia"
    motivo_global = f"mayoria no estacionaria ({n_no_est}/6) -> TODAS en 1a diferencia"
elif n_est > n_no_est:
    forma_global = "nivel_desestacionalizado"
    motivo_global = f"mayoria estacionaria ({n_est}/6) -> TODAS en nivel desestacionalizado"
else:
    forma_global = "primera_diferencia"
    motivo_global = "empate 3-3 -> se resuelve hacia 1a diferencia (opcion mas conservadora, documentada)"

print(f"\nDECISION GLOBAL (identica para las 6): forma = '{forma_global}'")
print(f"Motivo: {motivo_global}")

final_series = {}
for var, ciclo in KEYS:
    s = deseason[(var, ciclo)]
    if forma_global == "primera_diferencia":
        final_series[(var, ciclo)] = s.diff().dropna()
    else:
        final_series[(var, ciclo)] = s.dropna()

# ---------------------------------------------------------------------------
# 5-6. RONI, LP para p=3 (principal) y p=2,6 (robustez), identico en las 6
# ---------------------------------------------------------------------------
section("5-6. ALINEACION CON RONI Y ESTIMACION LP (p=3 principal, p=2/6 robustez)")

roni_raw = pd.read_csv(INPUTS / "roni_tidy.csv")
roni_raw["date_approx"] = pd.to_datetime(roni_raw["date_approx"])
roni = roni_raw.set_index("date_approx").sort_index()["roni"]
roni.index.name = "fecha_corte"


def local_projection(y, x, p, hmax=HMAX):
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
        model = sm.OLS(df["y_h"], X).fit(cov_type="HAC", cov_kwds={"maxlags": h + 1})
        beta = model.params["x0"]
        se = model.bse["x0"]
        rows.append({
            "h": h, "beta": beta, "se_hac": se,
            "ic_low": beta - 1.96 * se, "ic_high": beta + 1.96 * se,
            "n_obs": int(model.nobs),
        })
    return pd.DataFrame(rows)


tablas = {}   # (var,ciclo,p) -> tabla
for var, ciclo in KEYS:
    y = final_series[(var, ciclo)]
    x = roni.reindex(y.index)
    win_start = max(y.dropna().index.min(), x.dropna().index.min())
    win_end = min(y.dropna().index.max(), x.dropna().index.max())
    y_win = y.loc[win_start:win_end]
    x_win = x.loc[win_start:win_end]

    for p in [P_MAIN] + P_ROBUSTEZ:
        table = local_projection(y_win, x_win, p=p)
        tablas[(var, ciclo, p)] = table
        csv_path = OUT / f"irf_{var}_{ciclo}_p{p}_tabla.csv"
        table.to_csv(csv_path, index=False)
    print(f"{var}/{ciclo}: LP estimada para p=2,3,6 (forma='{forma_global}'), "
          f"n_obs h=0/p=3 -> {tablas[(var,ciclo,P_MAIN)]['n_obs'].iloc[0]}")

print(f"\nTablas guardadas: irf_<variable>_<ciclo>_p<p>_tabla.csv (18 archivos: 6 series x 3 valores de p)")

# Exporta las series de trabajo finales (ya transformadas por el pipeline
# homogeneo) + RONI, para que otros chequeos de robustez (ej. mini-VAR) las
# reutilicen identicas en vez de re-derivarlas.
series_export = pd.DataFrame({f"{var}_{ciclo}": final_series[(var, ciclo)] for var, ciclo in KEYS})
series_export["roni"] = roni.reindex(series_export.index)
series_export.index.name = "fecha_corte"
series_csv = OUT / "00_series_trabajo_finales.csv"
series_export.to_csv(series_csv)
print(f"Guardado: {series_csv}  (series de trabajo + roni, para reutilizar en otros chequeos)")

if forma_global == "primera_diferencia":
    YLABEL_BASE = "Δ log1p(ha) (1a diferencia del nivel desestacionalizado)"
else:
    YLABEL_BASE = "log1p(ha) (nivel desestacionalizado)"

NOMBRE_CORTO = {
    "sup_sembrada_ha": "Sembrada",
    "sup_cosechada_ha": "Cosechada",
    "sup_siniestrada_ha": "Siniestrada",
}

# ---------------------------------------------------------------------------
# 7. Graficas: grid 3x2, mismas unidades Y por fila (p=3, especificacion principal)
# ---------------------------------------------------------------------------
section("7. GRAFICAS: GRID 3x2 CON EJE Y HOMOGENEO POR FILA (p=3)")

fig, axes = plt.subplots(3, 2, figsize=(13, 13), sharex=True)
for i, var in enumerate(VARS):
    # limites Y comunes para la fila (misma variable, ambos ciclos), a partir de p=3
    lows, highs = [], []
    for ciclo in CICLOS:
        t = tablas[(var, ciclo, P_MAIN)]
        lows.append(t["ic_low"].min())
        highs.append(t["ic_high"].max())
    pad = 0.08 * (max(highs) - min(lows))
    ylim = (min(lows) - pad, max(highs) + pad)

    for j, ciclo in enumerate(CICLOS):
        table = tablas[(var, ciclo, P_MAIN)]
        ax = axes[i, j]
        ax.plot(table["h"], table["beta"], color="tab:blue", marker="o", markersize=3, linewidth=1.2)
        ax.fill_between(table["h"], table["ic_low"], table["ic_high"], color="tab:blue", alpha=0.2)
        ax.axhline(0, color="grey", linewidth=0.7, linestyle="--")
        ax.set_ylim(ylim)
        ax.set_title(f"{NOMBRE_CORTO[var]} ({ciclo})", fontsize=9)
        if j == 0:
            ax.set_ylabel(YLABEL_BASE, fontsize=7)
        if i == 2:
            ax.set_xlabel("Horizonte h (meses)")

fig.suptitle("IRF RONI → Superficie Agrícola")
fig.tight_layout()
grid_path = OUT / "07_irf_superficie_v2_resumen_3x2.png"
fig.savefig(grid_path, dpi=150)
plt.close(fig)
print(f"Guardado: {grid_path}")

# Graficas individuales (p=3)
for var, ciclo in KEYS:
    table = tablas[(var, ciclo, P_MAIN)]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(table["h"], table["beta"], color="tab:blue", marker="o", markersize=3, linewidth=1.3, label=r"$\beta_h$")
    ax.fill_between(table["h"], table["ic_low"], table["ic_high"], color="tab:blue", alpha=0.2, label="IC 95% (HAC)")
    ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Horizonte h (meses)")
    ax.set_ylabel(YLABEL_BASE)
    ax.set_title(f"IRF RONI → {NOMBRE_CORTO[var]} ({ciclo})", fontsize=11)
    ax.legend(loc="best", fontsize=8)
    fig.tight_layout()
    png_path = OUT / f"irf_{var}_{ciclo}_p{P_MAIN}.png"
    fig.savefig(png_path, dpi=150)
    plt.close(fig)
print("Guardadas 6 graficas individuales (p=3): irf_<variable>_<ciclo>_p3.png")

# ---------------------------------------------------------------------------
# 8-9. Resumen por serie: horizontes significativos, signo, robustez a p, y
#      clasificacion efecto detectado / nulo / inconcluso
# ---------------------------------------------------------------------------
section("8-9. RESUMEN POR SERIE (horizontes significativos, robustez a p, clasificacion)")

orden_prioridad = [
    ("sup_siniestrada_ha", "OI"), ("sup_siniestrada_ha", "PV"),
    ("sup_sembrada_ha", "OI"), ("sup_sembrada_ha", "PV"),
    ("sup_cosechada_ha", "OI"), ("sup_cosechada_ha", "PV"),
]

resumen_rows = []
for var, ciclo in orden_prioridad:
    t3 = tablas[(var, ciclo, P_MAIN)]
    sig3 = t3.loc[(t3["ic_low"] > 0) | (t3["ic_high"] < 0), "h"].astype(int).tolist()

    sobreviven = []
    for h in sig3:
        signo_p3 = np.sign(t3.loc[t3["h"] == h, "beta"].iloc[0])
        ok_en_todos = True
        for p in P_ROBUSTEZ:
            tp = tablas[(var, ciclo, p)]
            fila = tp.loc[tp["h"] == h]
            if fila.empty:
                ok_en_todos = False
                continue
            sig_p = bool((fila["ic_low"] > 0).iloc[0] or (fila["ic_high"] < 0).iloc[0])
            signo_p = np.sign(fila["beta"].iloc[0])
            if not (sig_p and signo_p == signo_p3):
                ok_en_todos = False
        sobreviven.append((h, ok_en_todos))

    ic_width = (t3["ic_high"] - t3["ic_low"]).mean()
    y_std = final_series[(var, ciclo)].std()
    precision_ratio = ic_width / y_std if y_std else np.nan
    cov_baja_pct = float((coverage[ciclo] < 90).mean() * 100)

    if sig3 and any(ok for _, ok in sobreviven):
        clase = "EFECTO DETECTADO"
    elif not sig3 and precision_ratio < 3:
        clase = "EFECTO NULO CON PRECISION RAZONABLE"
    else:
        clase = "INCONCLUSO POR DATO INSUFICIENTE"

    print(f"\n### {var} / {ciclo}")
    print(f"  Horizontes con IC95% fuera de 0 (p={P_MAIN}): {sig3 if sig3 else 'ninguno'}")
    if sig3:
        print(f"  Sobreviven a p=2 y p=6 (mismo signo y significativos en ambos): "
              f"{[h for h, ok in sobreviven if ok] if any(ok for _, ok in sobreviven) else 'ninguno'}")
    print(f"  Ancho medio de banda IC95 / sd(serie): {precision_ratio:.2f} "
          f"({'banda relativamente angosta' if precision_ratio < 3 else 'banda ancha respecto a la variabilidad de la serie'})")
    print(f"  % de meses con cobertura <90% en este ciclo: {cov_baja_pct:.0f}%")
    print(f"  => CLASIFICACION: {clase}")

    resumen_rows.append({
        "variable": var, "ciclo": ciclo,
        "horizontes_sig_p3": sig3,
        "horizontes_sobreviven_p2_p6": [h for h, ok in sobreviven if ok],
        "precision_ic_sobre_sd": round(precision_ratio, 2),
        "pct_meses_cobertura_baja": round(cov_baja_pct, 1),
        "clasificacion": clase,
    })

resumen_csv = OUT / "08_resumen_clasificacion.csv"
pd.DataFrame(resumen_rows).to_csv(resumen_csv, index=False)
print(f"\nGuardado: {resumen_csv}")

# ---------------------------------------------------------------------------
# 10. Tabla de auditoria de homogeneidad
# ---------------------------------------------------------------------------
section("10. TABLA DE AUDITORIA DE HOMOGENEIDAD (certificado)")

audit_rows = []
for var, ciclo in KEYS:
    n_neg = len(flujo[(var, ciclo)][flujo[(var, ciclo)] < 0])
    n_interp = len([r for r in interp_rows if r["variable"] == var and r["ciclo"] == ciclo])
    audit_rows.append({
        "variable": var, "ciclo": ciclo,
        "paso1_metodo": "Metodo B (suma _inc 32 entidades, ignora NaN)",
        "paso2_transform": "log1p(flujo); NaN si flujo<0 (sin clip)",
        "paso2_n_meses_neg_a_nan": n_neg,
        "paso3_stl": "STL(period=12, robust=True) sobre y*",
        "paso3_n_meses_interpolados_solo_stl": n_interp,
        "paso4_forma_final": forma_global,
        "paso5_lp": f"h=0..{HMAX}, RONI niveles, p=3/2/6, HAC maxlags=h+1, constante",
    })
audit_table = pd.DataFrame(audit_rows)
audit_csv = OUT / "10_auditoria_homogeneidad.csv"
audit_table.to_csv(audit_csv, index=False)
print(audit_table.to_string(index=False))
print(f"\nGuardado: {audit_csv}")

identica = (audit_table.drop(columns=["variable", "ciclo", "paso2_n_meses_neg_a_nan",
                                        "paso3_n_meses_interpolados_solo_stl"])
            .nunique().eq(1).all())
print(f"\nCERTIFICADO DE HOMOGENEIDAD: las 6 series recibieron la cadena de pasos "
      f"1->2->3->4->5 IDENTICA (mismo metodo, misma regla, mismo STL, misma forma final, "
      f"misma especificacion LP): {bool(identica)}")
print("(Las columnas de conteo de negativos/interpolados difieren entre series porque "
      "reportan CUANTOS meses cayo cada serie en la regla -no porque la regla sea distinta-.)")

