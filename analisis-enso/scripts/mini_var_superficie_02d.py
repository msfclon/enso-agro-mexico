"""
Fase 2.d (superficie) - Mini-VAR de corroboracion sobre las 6 series de
trabajo (sembrada, cosechada, siniestrada x OI, PV) ya construidas en
irf_superficie_v2_02d.py, como chequeo de robustez de las LP ya estimadas
ahi (irf_sup_<variable>_ha_{OI,PV}_p3).

ADVERTENCIA DE DISEÑO (repetida en el resumen final, seccion 5): con ~85-95
observaciones efectivas y un VAR bivariado, las observaciones por parametro
son pocas -estas IRF-VAR son ilustrativas de la DINAMICA de convergencia,
NO evidencia de MAGNITUD del efecto. Las magnitudes que la LP arrojaba en
sup_cosechada_ha ya fueron clasificadas como no interpretables (implicaban
-82% a -97% de la cosecha nacional en algunos horizontes, y hasta +1,392%
en un caso; ver conversacion previa) -- la misma cautela aplica a cualquier
coeficiente igual de ruidoso en las otras 5 series.

Sistema bivariado por serie: [RONI (niveles), <variable> de trabajo] donde
"<variable> de trabajo" es EXACTAMENTE la serie final_series de
irf_superficie_v2_02d.py (log1p del flujo Metodo B, desestacionalizada STL,
forma global = nivel_desestacionalizado -ya estacionaria por ADF/KPSS-,
cargada de 00_series_trabajo_finales.csv, no re-derivada). Orden de
Cholesky: RONI primero (exogeno contemporaneo: un choque climatico del mes
t no lo mueve la superficie del mes t, es al reves).

Orden del VAR: por BIC (no AIC -- muestra chica exige parsimonia), CAP DURO
p<=4 (VAR.select_order(maxlags=4)). Identico para las 6 series.

Bandas: ASINTOTICAS (Lutkepohl), no Monte Carlo -- bug conocido de seed en
VARResults.irf_resim en statsmodels 0.14.6 (reinicializa el generador de
numeros aleatorios igual en cada replica y colapsa el banco de simulaciones
a una sola trayectoria, banda de ancho cero). Mismo criterio ya usado y
documentado en irf_var_robustez.py.

La comparacion contra la LP (seccion 4) usa la IRF-VAR NO acumulada, no la
acumulada: las series de trabajo ya son NIVELES estacionarios (no una
diferencia que haya que acumular para representar un nivel), asi que el
analogo correcto a beta_h de la LP (que es literalmente
E[y_t+h | choque en RONI_t]) es la IRF-VAR periodo-a-periodo, no la suma
acumulada (que responde a una pregunta distinta: el efecto acumulado sobre
la SUMA de valores futuros de un nivel, una cantidad valida pero no
comparable a la LP).

Titulos: cortos (~4 palabras, por pedido explicito del usuario), con los
parametros del VAR (p, n efectivo, obs/parametro, estabilidad) en un
subtitulo de fuente menor debajo -no en el titulo principal-, para que la
info pedida ("impresa en el titulo") este disponible sin volver a los
titulos largos que se pidio acortar.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.tsa.api import VAR

BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / "inputs"
SRC = BASE / "outputs" / "irf_superficie_v2"
OUT = SRC / "mini_var"
OUT.mkdir(parents=True, exist_ok=True)

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

HMAX = 12
MAXLAGS_CAP = 4
VARS = ["sup_sembrada_ha", "sup_cosechada_ha", "sup_siniestrada_ha"]
CICLOS = ["OI", "PV"]
KEYS = [(v, c) for v in VARS for c in CICLOS]
NOMBRE_CORTO = {
    "sup_sembrada_ha": "Sembrada",
    "sup_cosechada_ha": "Cosechada",
    "sup_siniestrada_ha": "Siniestrada",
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
    ax.plot(table["h"], table["beta"], color="tab:red", marker="o", markersize=3, linewidth=1.5, label=r"$\beta_h$ (VAR)")
    ax.fill_between(table["h"], table["ic_low"], table["ic_high"], color="tab:red", alpha=0.2, label="IC 95% (asintotico)")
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


def estimate_var_irf(var_df, out_dir, var, ciclo, hmax=HMAX, maxlags_cap=MAXLAGS_CAP):
    """var_df: 2 columnas, orden de Cholesky [roni, <var>]. Devuelve dict con
    todo lo estimado (orden, estabilidad, tablas IRF no-acum y acumulada)."""
    nombre = NOMBRE_CORTO[var]

    section(f"[{var}/{ciclo}] SISTEMA BIVARIADO [RONI, {nombre}] -- DATOS")
    print(f"Columnas (orden de Cholesky): {list(var_df.columns)}")
    print(f"Ventana efectiva: {var_df.index.min().date()} a {var_df.index.max().date()} (n={len(var_df)})")

    # -- 1. Orden por BIC, cap duro p<=4 --
    section(f"[{var}/{ciclo}] 1. SELECCION DE ORDEN POR BIC (VAR.select_order, maxlags={maxlags_cap})")
    model = VAR(var_df)
    order_results = model.select_order(maxlags=maxlags_cap)
    print(order_results.summary())

    ic_table = pd.DataFrame(order_results.ics)
    ic_table.index.name = "lag"
    ic_table = ic_table.reset_index()
    for crit in ["aic", "bic", "hqic", "fpe"]:
        best = order_results.selected_orders[crit]
        ic_table[f"{crit}_minimo"] = ic_table["lag"] == best
    ic_csv = out_dir / f"01_seleccion_orden_{var}_{ciclo}.csv"
    ic_table.to_csv(ic_csv, index=False)
    print(f"Guardado: {ic_csv}")

    p_bic = int(order_results.bic)
    if p_bic < 1:
        print(f"AVISO: BIC selecciono p={p_bic}; se fuerza p=1 como minimo para tener dinamica.")
        p_bic = 1
    p_bic = min(p_bic, maxlags_cap)
    print(f"\nOrden elegido por BIC (cap duro p<={maxlags_cap}): p={p_bic}")

    res = model.fit(p_bic)
    n_efectivo = int(res.nobs)
    n_coef_por_ecuacion = 1 + 2 * p_bic   # constante + p rezagos x 2 variables
    obs_por_param = n_efectivo / n_coef_por_ecuacion
    print(f"n efectivo (nobs tras rezagos): {n_efectivo}")
    print(f"Coeficientes por ecuacion (const + {p_bic} rezagos x 2 variables): {n_coef_por_ecuacion}")
    print(f"OBSERVACIONES POR PARAMETRO: {obs_por_param:.1f}")

    summary_txt = out_dir / f"02_resumen_estimacion_{var}_{ciclo}.txt"
    summary_txt.write_text(str(res.summary()), encoding="utf-8")
    print(f"Guardado: {summary_txt}")

    # -- 2. Estabilidad --
    section(f"[{var}/{ciclo}] 2. ESTABILIDAD: EIGENVALORES DE LA MATRIZ COMPANERA")
    eigvals = companion_eigenvalues(res.coefs)
    moduli = np.abs(eigvals)
    is_stable = bool(np.all(moduli < 1))
    is_stable_sm = bool(res.is_stable(verbose=False))
    assert is_stable == is_stable_sm, "Discrepancia entre chequeo manual y statsmodels"

    eig_table = pd.DataFrame({
        "eigenvalue_real": eigvals.real, "eigenvalue_imag": eigvals.imag,
        "modulo": moduli, "dentro_circulo_unitario": moduli < 1,
    }).sort_values("modulo", ascending=False).reset_index(drop=True)
    print(eig_table.to_string(index=False))
    eig_csv = out_dir / f"03_estabilidad_eigenvalores_{var}_{ciclo}.csv"
    eig_table.to_csv(eig_csv, index=False)
    print(f"Guardado: {eig_csv}")

    print(f"\n=> VAR({p_bic}) [{var}/{ciclo}]: {'ESTABLE' if is_stable else 'NO ESTABLE'} "
          f"(modulo maximo = {moduli.max():.4f})")
    if is_stable:
        print("La convergencia a cero de la IRF esta garantizada por la estabilidad; "
              "es propiedad del metodo, no hallazgo.")

    # -- 3. IRF ortogonalizada (Cholesky), choque reescalado a +1 unidad de RONI --
    section(f"[{var}/{ciclo}] 3. IRF ORTOGONALIZADA (CHOLESKY), CHOQUE +1 UNIDAD RONI")
    irf = res.irf(hmax)
    i_shock, i_resp = 0, 1
    h_idx = np.arange(hmax + 1)

    chol_shock_sd = float(irf.P[i_shock, i_shock])
    print(f"1 D.E. estructural del choque (Cholesky) en RONI: {chol_shock_sd:.4f} "
          f"-> se reescala todo a +1 unidad de RONI dividiendo entre este valor.")

    subtitulo = (f"VAR({p_bic}) BIC | n_ef={n_efectivo} | obs/parametro={obs_por_param:.1f} | "
                 f"{'ESTABLE' if is_stable else 'NO ESTABLE'} (mod.max={moduli.max():.3f})")

    # no acumulada
    resp = irf.orth_irfs[:, i_resp, i_shock] / chol_shock_sd
    se_resp = irf.stderr(orth=True)[:, i_resp, i_shock] / chol_shock_sd
    table_raw = pd.DataFrame({
        "h": h_idx, "beta": resp, "se_asintotico": se_resp,
        "ic_low": resp - 1.96 * se_resp, "ic_high": resp + 1.96 * se_resp,
    })
    csv_raw = out_dir / f"04_irf_no_acumulada_{var}_{ciclo}_tabla.csv"
    table_raw.to_csv(csv_raw, index=False)
    print(f"\nIRF no acumulada (converge a 0):\n{table_raw.to_string(index=False)}")
    print(f"Guardado: {csv_raw}")
    plot_irf(table_raw, f"IRF VAR — {nombre} ({ciclo})", subtitulo,
              "log1p(ha) nivel desestacionalizado (respuesta por periodo)",
              out_dir / f"05_irf_no_acumulada_{var}_{ciclo}.png")

    # acumulada
    cum = irf.orth_cum_effects[:, i_resp, i_shock] / chol_shock_sd
    se_cum = irf.cum_effect_stderr(orth=True)[:, i_resp, i_shock] / chol_shock_sd
    table_cum = pd.DataFrame({
        "h": h_idx, "beta": cum, "se_asintotico": se_cum,
        "ic_low": cum - 1.96 * se_cum, "ic_high": cum + 1.96 * se_cum,
    })
    csv_cum = out_dir / f"06_irf_acumulada_{var}_{ciclo}_tabla.csv"
    table_cum.to_csv(csv_cum, index=False)
    print(f"\nIRF ACUMULADA (converge a una constante):\n{table_cum.to_string(index=False)}")
    print(f"Guardado: {csv_cum}")
    plot_irf(table_cum, f"IRF VAR acum. — {nombre} ({ciclo})", subtitulo,
              "log1p(ha) nivel desestacionalizado (efecto acumulado)",
              out_dir / f"07_irf_acumulada_{var}_{ciclo}.png")

    return {
        "p_bic": p_bic, "n_efectivo": n_efectivo, "obs_por_param": obs_por_param,
        "is_stable": is_stable, "max_modulus": float(moduli.max()),
        "table_raw": table_raw, "table_cum": table_cum, "subtitulo": subtitulo,
    }


if __name__ == "__main__":
    section("CARGA DE SERIES DE TRABAJO (identicas a irf_superficie_v2)")
    series = pd.read_csv(SRC / "00_series_trabajo_finales.csv", index_col="fecha_corte", parse_dates=True)
    print(f"Columnas disponibles: {list(series.columns)}")

    resultados = {}
    for var, ciclo in KEYS:
        col = f"{var}_{ciclo}"
        var_df = pd.DataFrame({"roni": series["roni"], var: series[col]}).dropna()
        resultados[(var, ciclo)] = estimate_var_irf(var_df, OUT, var, ciclo)

    # -------------------------------------------------------------------
    # 4. Comparacion IRF-VAR (no acumulada) vs IRF-LP (irf_superficie_v2, p=3)
    # -------------------------------------------------------------------
    section("4. COMPARACION: IRF-VAR (no acumulada) vs IRF-LP (irf_superficie_v2, p=3)")

    comp_rows = []
    lp_tables, var_tables = {}, {}
    for var, ciclo in KEYS:
        nombre = NOMBRE_CORTO[var]
        lp = pd.read_csv(SRC / f"irf_{var}_{ciclo}_p3_tabla.csv")
        var_raw = resultados[(var, ciclo)]["table_raw"]
        lp_tables[(var, ciclo)] = lp
        var_tables[(var, ciclo)] = var_raw

        fig, ax = plt.subplots(figsize=(10, 5.5))
        ax.plot(lp["h"], lp["beta"], color="tab:blue", marker="o", markersize=3, linewidth=1.1,
                label=r"LP (irf_superficie_v2, p=3): $\beta_h$")
        ax.fill_between(lp["h"], lp["ic_low"], lp["ic_high"], color="tab:blue", alpha=0.15, label="LP: IC 95% (HAC)")

        ax.plot(var_raw["h"], var_raw["beta"], color="tab:red", linewidth=2.2,
                label=f"VAR({resultados[(var, ciclo)]['p_bic']}) ortogonalizado, no acumulada")
        ax.fill_between(var_raw["h"], var_raw["ic_low"], var_raw["ic_high"], color="tab:red", alpha=0.15,
                         label="VAR: IC 95% (asintotico)")

        ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
        ax.set_xlabel("Horizonte h (meses)")
        ax.set_ylabel("log1p(ha) nivel desestacionalizado")
        ax.set_title(f"LP vs VAR — {nombre} ({ciclo})")
        ax.legend(loc="best", fontsize=8)
        fig.tight_layout()
        comp_png = OUT / f"08_comparacion_var_vs_lp_{var}_{ciclo}.png"
        fig.savefig(comp_png, dpi=150)
        plt.close(fig)
        print(f"Guardado: {comp_png}")

        sig_lp = lp.loc[(lp["ic_low"] > 0) | (lp["ic_high"] < 0), "h"].astype(int).tolist()
        sig_var = var_raw.loc[(var_raw["ic_low"] > 0) | (var_raw["ic_high"] < 0), "h"].astype(int).tolist()

        rough_lp = float(lp["beta"].diff().abs().mean())
        rough_var = float(var_raw["beta"].diff().abs().mean())

        excl0 = (var_raw["ic_low"] > 0) | (var_raw["ic_high"] < 0)
        h_estable = None
        for h in range(HMAX, -1, -1):
            if excl0.iloc[h]:
                h_estable = h + 1
                break
        if h_estable is None:
            h_estable = 0

        print(f"\n--- {var} / {ciclo} ---")
        print(f"Horizontes LP significativos (p=3): {sig_lp if sig_lp else 'ninguno'}")
        print(f"Horizontes VAR significativos: {sig_var if sig_var else 'ninguno'}")
        if rough_var:
            print(f"Aspereza media |dbeta| -- LP: {rough_lp:.4f} | VAR: {rough_var:.4f} "
                  f"(razon LP/VAR = {rough_lp / rough_var:.1f}x)")
        print(f"La banda del VAR incluye 0 de forma estable desde h={h_estable} en adelante "
              f"(ningun h>={h_estable} vuelve a excluir 0)")

        comp_rows.append({
            "variable": var, "ciclo": ciclo, "p_bic": resultados[(var, ciclo)]["p_bic"],
            "n_efectivo": resultados[(var, ciclo)]["n_efectivo"],
            "obs_por_parametro": round(resultados[(var, ciclo)]["obs_por_param"], 1),
            "estable": resultados[(var, ciclo)]["is_stable"],
            "modulo_max": round(resultados[(var, ciclo)]["max_modulus"], 4),
            "h_sig_lp": sig_lp, "h_sig_var": sig_var,
            "aspereza_lp": round(rough_lp, 4), "aspereza_var": round(rough_var, 4),
            "h_convergencia_estable_var": h_estable,
        })

    comp_table = pd.DataFrame(comp_rows)
    comp_csv = OUT / "09_tabla_comparativa_var_vs_lp.csv"
    comp_table.to_csv(comp_csv, index=False)
    print(f"\n{comp_table.to_string(index=False)}")
    print(f"Guardado: {comp_csv}")

    # -------------------------------------------------------------------
    # Rejilla 3x2 con las 6 comparaciones juntas (filas=variable, columnas=ciclo)
    # -------------------------------------------------------------------
    section("REJILLA 3x2: LAS 6 COMPARACIONES LP vs VAR JUNTAS")

    fig, axes = plt.subplots(3, 2, figsize=(14, 14), sharex=True)
    for i, var in enumerate(VARS):
        lows, highs = [], []
        for ciclo in CICLOS:
            lp, vr = lp_tables[(var, ciclo)], var_tables[(var, ciclo)]
            lows += [lp["ic_low"].min(), vr["ic_low"].min()]
            highs += [lp["ic_high"].max(), vr["ic_high"].max()]
        pad = 0.08 * (max(highs) - min(lows))
        ylim = (min(lows) - pad, max(highs) + pad)

        for j, ciclo in enumerate(CICLOS):
            lp, vr = lp_tables[(var, ciclo)], var_tables[(var, ciclo)]
            ax = axes[i, j]
            ax.plot(lp["h"], lp["beta"], color="tab:blue", marker="o", markersize=2.5, linewidth=1.0)
            ax.fill_between(lp["h"], lp["ic_low"], lp["ic_high"], color="tab:blue", alpha=0.15)
            ax.plot(vr["h"], vr["beta"], color="tab:red", linewidth=1.8)
            ax.fill_between(vr["h"], vr["ic_low"], vr["ic_high"], color="tab:red", alpha=0.15)
            ax.axhline(0, color="grey", linewidth=0.7, linestyle="--")
            ax.set_ylim(ylim)
            ax.set_title(f"{NOMBRE_CORTO[var]} ({ciclo})", fontsize=10)
            if j == 0:
                ax.set_ylabel("log1p(ha) desest.", fontsize=8)
            if i == 2:
                ax.set_xlabel("Horizonte h (meses)")

    handles = [
        plt.Line2D([0], [0], color="tab:blue", marker="o", markersize=4, linewidth=1.2, label="LP (p=3)"),
        plt.Line2D([0], [0], color="tab:red", linewidth=2, label="VAR (BIC, orto.)"),
    ]
    fig.legend(handles=handles, loc="upper right", fontsize=9)
    fig.suptitle("LP vs VAR — Superficie Agrícola")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    grid_path = OUT / "10_comparacion_var_vs_lp_grid_3x2.png"
    fig.savefig(grid_path, dpi=150)
    plt.close(fig)
    print(f"Guardado: {grid_path}")

    # -------------------------------------------------------------------
    # 5. Resumen final
    # -------------------------------------------------------------------
    section("5. RESUMEN FINAL")

    algun_var_sig = [r for r in comp_rows if r["h_sig_var"]]

    for row in comp_rows:
        var, ciclo = row["variable"], row["ciclo"]
        print(f"\n### {var} / {ciclo}")
        print(f"  VAR({row['p_bic']}) por BIC, n_efectivo={row['n_efectivo']}, "
              f"obs/parametro={row['obs_por_parametro']} -- {'ESTABLE' if row['estable'] else 'NO ESTABLE'} "
              f"(modulo max={row['modulo_max']})")
        if row["estable"]:
            print("  La convergencia a cero de la IRF esta garantizada por la estabilidad; "
                  "es propiedad del metodo, no hallazgo.")
        print(f"  Banda del VAR incluye 0 de forma estable desde h={row['h_convergencia_estable_var']}.")
        print(f"  Horizontes significativos -- LP: {row['h_sig_lp'] or 'ninguno'} | "
              f"VAR: {row['h_sig_var'] or 'ninguno'}")
        if row["h_sig_lp"] and not row["h_sig_var"]:
            print(f"  => El VAR APLANA los picos que la LP marcaba en h={row['h_sig_lp']}: "
                  f"consistente con que esos picos eran ruido de estimacion de la LP horizonte-"
                  f"por-horizonte, no una dinamica real que un metodo independiente reproduzca.")
        elif row["h_sig_lp"] and row["h_sig_var"] and set(row["h_sig_lp"]) & set(row["h_sig_var"]):
            print(f"  => El VAR SI reproduce senal en horizontes cercanos a los de la LP "
                  f"({set(row['h_sig_lp']) & set(row['h_sig_var'])}) -- mayor confianza cruzada.")
        elif row["h_sig_var"]:
            print(f"  => El VAR marca horizontes significativos ({row['h_sig_var']}) que la LP NO marcaba "
                  f"en p=3 -- inusual, revisar con detalle (ver tabla 04_irf_no_acumulada_{var}_{ciclo}_tabla.csv).")
        else:
            print("  => Ni LP ni VAR coinciden en marcar los mismos horizontes como significativos.")
        print(f"  Aspereza (|dbeta| medio) -- LP: {row['aspereza_lp']} vs VAR: {row['aspereza_var']} "
              f"(la LP es {row['aspereza_lp']/row['aspereza_var']:.1f}x mas 'ruidosa' punto a punto)")

    section("RESPUESTA DIRECTA: ¿ALGUN VAR MUESTRA HORIZONTES QUE EXCLUYAN CERO?")
    if not algun_var_sig:
        print("NO. En las 6 series, la banda de confianza asintotica del VAR incluye 0 en "
              "los 13 horizontes (h=0..12). Ningun VAR-IRF ortogonalizada marca un efecto "
              "estadisticamente distinto de cero en ningun horizonte -- resultado esperado, "
              "y consistente entre las 6 series.")
    else:
        print(f"SI, en {len(algun_var_sig)} de 6 series el VAR SI marco al menos un horizonte "
              f"con IC95% que excluye 0 -- detalle:")
        for r in algun_var_sig:
            print(f"  - {r['variable']} / {r['ciclo']}: horizontes VAR significativos = {r['h_sig_var']}")

    print("""

ADVERTENCIA DE DISEÑO (repetida, tal como se pidio):
Con ~85-95 observaciones efectivas y un VAR bivariado, las observaciones por
parametro son pocas (ver 'obs_por_parametro' en cada serie arriba); estas
IRF-VAR son ILUSTRATIVAS de la DINAMICA de convergencia (confirman que el
sistema es estable y que una IRF suave -por construccion- es consistente
con los datos), NO son evidencia de la MAGNITUD del efecto. Las magnitudes
que la LP arrojaba en sup_cosechada_ha ya fueron clasificadas como no
interpretables (implicaban entre -82% y -97% de la cosecha nacional en
algunos horizontes, y hasta +1,392% en un caso) -- la misma cautela aplica
a cualquier coeficiente igual de ruidoso en las otras 5 series: ninguna
magnitud de este chequeo (LP o VAR) debe tomarse como estimacion creible
del efecto real de ENSO sobre la superficie agricola.
""")
