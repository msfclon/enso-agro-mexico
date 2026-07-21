"""
Fase 2.d - Chequeo de robustez: IRF por VAR bivariado (RONI, Dlog(igae))
comparada contra la IRF-LP Variante 1 ya estimada.

Objetivo doble:
  (a) verificar formalmente que el proceso subyacente es estable (los
      eigenvalores de la matriz companera del VAR caen dentro del circulo
      unitario) -> por construccion, la IRF de ese VAR converge. Esto no
      "prueba" que las proyecciones locales converjan (son un estimador
      distinto, horizonte por horizonte, sin restriccion de estabilidad
      impuesta), pero corrobora que el DGP bivariado no es explosivo.
  (b) corroborar con un metodo independiente (VAR + Cholesky) la forma de
      la IRF-LP Variante 1 (choque RONI niveles -> log-nivel acumulado de
      IGAE).

Sistema bivariado: RONI (niveles), Dlog(igae) = log(igae_t)-log(igae_t-1).
Ambas ya estacionarias por diagnostico previo (ver outputs/diagnostico/).
Orden de Cholesky: RONI primero (exogeno contemporaneo, no lo mueve el
IGAE dentro del mes), Dlog(igae) segundo.

Ventana identica a la especificacion principal: 1993-01 a 2026-04 (n=400
en niveles de solape; n=399 tras diferenciar log(igae), antes de perder
mas observaciones por los rezagos del VAR).

Bandas de confianza: ASINTOTICAS (Lutkepohl), via irf.stderr(orth=True) /
irf.cum_effect_stderr(orth=True) -> beta +/- 1.96*SE, mismo criterio que
las bandas HAC de la LP. Se probaron bandas Monte Carlo
(irf.cum_errband_mc) pero VARResults.irf_resim en statsmodels 0.14.6 pasa
el mismo `seed` entero a util.varsim() en cada una de las `repl`
replicas, lo que reinicializa el generador de numeros aleatorios en el
mismo estado cada vez y colapsa el banco de simulaciones a una sola
trayectoria (banda de ancho cero, verificado empiricamente). Con
seed=None si varian correctamente pero la corrida deja de ser
reproducible. Se prefirio la banda asintotica: deterministica, y
directamente comparable en construccion a la banda de la LP.

Este script SOLO trabaja con analisis-enso/inputs/ (via los mismos
loaders de irf_base_simetrica.py, reutilizados por import) y con el CSV
ya guardado de la Variante 1 de LP (para la figura comparativa). No se
estima asimetria Nino/Nina en este paso.

La estimacion VAR + Cholesky + estabilidad + IRF esta encapsulada en
estimate_var_irf(), definida a nivel de modulo para poder reutilizarla
sin duplicar logica desde otros chequeos de robustez -p.ej. el mismo VAR
pero con el choque en primera diferencia (DRONI)-. Todo lo que sigue
(la corrida concreta con RONI en niveles y la comparacion contra la LP)
solo se ejecuta si este script corre como programa principal.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.tsa.api import VAR

BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / "inputs"
OUT_MAIN = BASE / "outputs" / "irf"
OUT = OUT_MAIN / "robustez_var"
OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(BASE / "scripts"))
from irf_base_simetrica import (  # noqa: E402
    roni, igae, log_igae, win_start, win_end, plot_irf, summarize_irf,
)

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

HMAX = 24
SEP = "=" * 78


def section(title):
    print("\n" + SEP)
    print(title)
    print(SEP)


def companion_eigenvalues(coefs):
    """coefs: array (p, k, k) con A_1..A_p de y_t = c + A_1 y_t-1 + ... + A_p y_t-p + e_t."""
    p, k, _ = coefs.shape
    top = np.hstack([coefs[i] for i in range(p)])
    if p > 1:
        bottom = np.hstack([np.eye(k * (p - 1)), np.zeros((k * (p - 1), k))])
        companion = np.vstack([top, bottom])
    else:
        companion = top
    return np.linalg.eigvals(companion)


def estimate_var_irf(var_df, out_dir, shock_label, response_label, unidad_choque,
                      ylabel_no_acum, ylabel_acum, hmax=HMAX, maxlags=12):
    """
    Estima un VAR bivariado sobre var_df (2 columnas, EN ORDEN DE CHOLESKY:
    [choque, respuesta]): seleccion de orden (AIC/BIC), estimacion con el
    orden AIC, chequeo de estabilidad (eigenvalores de la matriz companera)
    e IRF ortogonalizada (Cholesky) de un choque de 1 D.E. en la primera
    columna sobre la segunda -no acumulada y acumulada, con bandas
    asintoticas (Lutkepohl)-, mas la version acumulada reescalada a "+1
    unidad" del choque para comparabilidad entre corridas.

    Guarda 01..08 en out_dir (mismo esquema de nombres para cualquier corrida,
    de forma que cada out_dir mantiene su propia numeracion autocontenida).
    Devuelve un dict con las tablas y estadisticos clave.
    """
    shock_col, resp_col = var_df.columns[0], var_df.columns[1]

    section(f"DATOS DEL SISTEMA BIVARIADO ({shock_label}, {response_label})")
    print(f"Columnas (orden = orden de Cholesky): {list(var_df.columns)}")
    print(f"Ventana efectiva del VAR: {var_df.index.min().date()} a {var_df.index.max().date()}  "
          f"(n={len(var_df)})")
    print(var_df.describe().to_string())

    # -------------------------------------------------------------------
    # 1. Seleccion de orden
    # -------------------------------------------------------------------
    section(f"1. SELECCION DE ORDEN (VAR.select_order, maxlags={maxlags})")

    model = VAR(var_df)
    order_results = model.select_order(maxlags=maxlags)
    print(order_results.summary())

    ic_table = pd.DataFrame(order_results.ics)
    ic_table.index.name = "lag"
    ic_table = ic_table.reset_index()
    for crit in ["aic", "bic", "hqic", "fpe"]:
        best_lag = order_results.selected_orders[crit]
        ic_table[f"{crit}_minimo"] = ic_table["lag"] == best_lag
    ic_csv = out_dir / "01_var_seleccion_orden.csv"
    ic_table.to_csv(ic_csv, index=False)
    print(f"\nGuardado: {ic_csv}")

    p_aic = int(order_results.aic)
    p_bic = int(order_results.bic)
    print(f"\nOrden elegido por AIC: p={p_aic}")
    print(f"Orden elegido por BIC (referencia): p={p_bic}")
    if p_aic < 1:
        print(f"AVISO: AIC selecciono p={p_aic}; se fuerza p=1 como minimo para poder estimar un VAR con dinamica.")
        p_aic = 1

    # -------------------------------------------------------------------
    # Estimacion del VAR con el orden AIC
    # -------------------------------------------------------------------
    section(f"ESTIMACION DEL VAR(p={p_aic})  [orden AIC]")

    res = model.fit(p_aic)
    summary_txt = out_dir / "02_var_resumen_estimacion.txt"
    summary_txt.write_text(str(res.summary()), encoding="utf-8")
    print(f"nobs efectivas en la estimacion: {res.nobs}")
    print(f"Guardado resumen completo de la estimacion: {summary_txt}")

    # -------------------------------------------------------------------
    # 2. Estabilidad: eigenvalores de la matriz companera
    # -------------------------------------------------------------------
    section("2. ESTABILIDAD: EIGENVALORES DE LA MATRIZ COMPANERA")

    eigvals = companion_eigenvalues(res.coefs)
    moduli = np.abs(eigvals)
    is_stable_manual = bool(np.all(moduli < 1))
    is_stable_statsmodels = bool(res.is_stable(verbose=False))

    eig_table = pd.DataFrame({
        "eigenvalue_real": eigvals.real,
        "eigenvalue_imag": eigvals.imag,
        "modulo": moduli,
        "dentro_circulo_unitario": moduli < 1,
    }).sort_values("modulo", ascending=False).reset_index(drop=True)
    print(eig_table.to_string(index=False))

    eig_csv = out_dir / "03_var_estabilidad_eigenvalores.csv"
    eig_table.to_csv(eig_csv, index=False)
    print(f"\nGuardado: {eig_csv}")

    print(f"\nChequeo cruzado con statsmodels VARResults.is_stable(): {is_stable_statsmodels}")
    assert is_stable_manual == is_stable_statsmodels, "Discrepancia entre el chequeo manual y el de statsmodels"

    estabilidad_txt = "ESTABLE" if is_stable_manual else "NO ESTABLE"
    print(f"\n=> VAR({p_aic}) bivariado ({shock_label}, {response_label}): {estabilidad_txt} "
          f"(modulo maximo de eigenvalor = {moduli.max():.4f})")
    print("Si es estable, la IRF converge por construccion: las potencias de la matriz "
          "companera se contraen geometricamente hacia cero (modulo maximo < 1), por lo que "
          "la respuesta a un choque se disipa con el horizonte sin necesidad de imponerlo "
          "en la estimacion (a diferencia de la LP, que estima cada horizonte por separado).")

    # -------------------------------------------------------------------
    # 3. IRF ortogonalizada (Cholesky, choque primero) - 1 D.E. en el choque
    # -------------------------------------------------------------------
    section(f"3. IRF ORTOGONALIZADA (CHOLESKY): CHOQUE DE 1 D.E. EN {shock_label} -> {response_label}")

    irf = res.irf(hmax)
    i_shock, i_resp = 0, 1
    h_idx = np.arange(hmax + 1)

    chol_p = irf.P  # factor de Cholesky de sigma_u; P[0,0] = 1 D.E. del choque estructural
    chol_shock_sd = float(chol_p[i_shock, i_shock])
    shock_level_sd = float(var_df[shock_col].std())
    print(f"1 D.E. del choque estructural (Cholesky) en {shock_label}: {chol_shock_sd:.4f}  "
          f"(unidades de {unidad_choque}; para contexto, la D.E. incondicional de {shock_label} "
          f"en la ventana es {shock_level_sd:.4f})")
    print(f"Nota de unidades: para comparabilidad entre corridas se reescala tambien a +1 "
          f"unidad de {unidad_choque} (dividiendo entre {chol_shock_sd:.4f}).")

    # --- IRF no acumulada ---
    resp = irf.orth_irfs[:, i_resp, i_shock]
    se_resp = irf.stderr(orth=True)[:, i_resp, i_shock]
    table_var_raw = pd.DataFrame({
        "h": h_idx,
        "beta": resp,
        "se_asintotico": se_resp,
        "ic_low": resp - 1.96 * se_resp,
        "ic_high": resp + 1.96 * se_resp,
    })
    print(f"\nIRF no acumulada (respuesta de {response_label}, choque 1DE en {shock_label}):")
    print(table_var_raw.to_string(index=False))
    csv_raw = out_dir / "04_var_irf_no_acumulada_tabla.csv"
    table_var_raw.to_csv(csv_raw, index=False)
    print(f"Guardado: {csv_raw}")

    plot_irf(
        table_var_raw,
        f"IRF-VAR({p_aic}) ortogonalizada (Cholesky) — {shock_label} -> {response_label}, no acumulada\n"
        f"Choque: 1 D.E. estructural en {shock_label} | bandas asintoticas (Lutkepohl)",
        ylabel_no_acum,
        out_dir / "05_var_irf_no_acumulada.png",
    )

    # --- IRF acumulada ---
    cum = irf.orth_cum_effects[:, i_resp, i_shock]
    se_cum = irf.cum_effect_stderr(orth=True)[:, i_resp, i_shock]
    table_var_cum = pd.DataFrame({
        "h": h_idx,
        "beta": cum,
        "se_asintotico": se_cum,
        "ic_low": cum - 1.96 * se_cum,
        "ic_high": cum + 1.96 * se_cum,
    })
    print(f"\nIRF ACUMULADA (choque 1DE en {shock_label}):")
    print(table_var_cum.to_string(index=False))
    csv_cum = out_dir / "06_var_irf_acumulada_tabla.csv"
    table_var_cum.to_csv(csv_cum, index=False)
    print(f"Guardado: {csv_cum}")

    plot_irf(
        table_var_cum,
        f"IRF-VAR({p_aic}) ortogonalizada (Cholesky) — {shock_label} -> {response_label}, ACUMULADA\n"
        f"Choque: 1 D.E. estructural en {shock_label} | bandas asintoticas (Lutkepohl)",
        ylabel_acum,
        out_dir / "07_var_irf_acumulada.png",
    )

    # --- Verificacion formal de convergencia: efecto de largo plazo analitico ---
    section("VERIFICACION FORMAL DE CONVERGENCIA (efecto de largo plazo analitico vs. h=hmax)")
    lr_effect = float(irf.orth_lr_effects[i_resp, i_shock])
    cum_at_hmax = float(cum[-1])
    print(f"Efecto de largo plazo analitico (h->infinito), formula cerrada (I-A(1))^-1 * P: {lr_effect:.6f}")
    print(f"IRF acumulada en h={hmax} (numerico): {cum_at_hmax:.6f}")
    print(f"Diferencia absoluta: {abs(lr_effect - cum_at_hmax):.2e}")
    print("Si la diferencia es practicamente cero, la IRF acumulada ya alcanzo su limite "
          "teorico de horizonte infinito dentro de h<=hmax: convergencia formalmente "
          "verificada, no solo 'se ve plana en el grafico'.")

    # --- Version reescalada a +1 unidad del choque ---
    table_var_cum_unit = table_var_cum.copy()
    for col in ["beta", "se_asintotico", "ic_low", "ic_high"]:
        table_var_cum_unit[col] = table_var_cum_unit[col] / chol_shock_sd
    csv_cum_unit = out_dir / "08_var_irf_acumulada_reescalada_a_1unidad_tabla.csv"
    table_var_cum_unit.to_csv(csv_cum_unit, index=False)
    print(f"\nGuardado (reescalada a +1 unidad de {unidad_choque}): {csv_cum_unit}")

    return {
        "p_aic": p_aic, "p_bic": p_bic, "ic_table": ic_table, "res": res, "irf": irf,
        "eig_table": eig_table, "is_stable": is_stable_manual, "max_modulus": float(moduli.max()),
        "table_raw": table_var_raw, "table_cum": table_var_cum, "table_cum_unit": table_var_cum_unit,
        "chol_shock_sd": chol_shock_sd, "shock_level_sd": shock_level_sd,
        "lr_effect": lr_effect, "cum_at_hmax": cum_at_hmax,
    }


if __name__ == "__main__":
    dlog_igae = log_igae.diff()
    var_df = pd.DataFrame({"roni": roni, "dlog_igae": dlog_igae}).loc[win_start:win_end].dropna()

    result = estimate_var_irf(
        var_df, OUT,
        shock_label="RONI (niveles)", response_label="Dlog(igae)", unidad_choque="RONI",
        ylabel_no_acum="Dlog(IGAE) (respuesta por periodo, proporcion)",
        ylabel_acum="Dlog(IGAE) acumulado (proporcion; x100 = %)",
    )
    p_aic = result["p_aic"]
    table_var_cum_unit = result["table_cum_unit"]

    # -------------------------------------------------------------------
    # 4. Figura comparativa: IRF-VAR acumulada (reescalada) vs IRF-LP Variante 1
    # -------------------------------------------------------------------
    section("4. FIGURA COMPARATIVA: IRF-VAR ACUMULADA vs IRF-LP VARIANTE 1")

    lp_v1 = pd.read_csv(OUT_MAIN / "01_irf_variante1_cumlog_tabla.csv")

    fig, ax = plt.subplots(figsize=(11, 6))

    ax.plot(lp_v1["h"], lp_v1["beta"], color="tab:blue", marker="o", markersize=3,
            linewidth=1.1, label=r"LP Variante 1: $\beta_h$ (choque +1 unidad RONI)")
    ax.fill_between(lp_v1["h"], lp_v1["ic_low"], lp_v1["ic_high"], color="tab:blue", alpha=0.15,
                     label="LP: IC 95% (HAC)")

    ax.plot(table_var_cum_unit["h"], table_var_cum_unit["beta"], color="tab:red", linewidth=2.2,
            label=f"VAR({p_aic}) ortogonalizado, acumulado (reescalado a +1 unidad RONI)")
    ax.fill_between(table_var_cum_unit["h"], table_var_cum_unit["ic_low"], table_var_cum_unit["ic_high"],
                     color="tab:red", alpha=0.15, label="VAR: IC 95% (asintotico)")

    ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Horizonte h (meses)")
    ax.set_ylabel("Dlog(IGAE) acumulado (proporcion; x100 ~ %)")
    ax.set_title("Robustez de metodo: IRF-LP (Variante 1) vs. IRF-VAR ortogonalizada acumulada\n"
                  f"RONI -> IGAE primario | ambas reescaladas a +1 unidad RONI | ventana "
                  f"{win_start.date()} a {win_end.date()} (n=400)")
    ax.legend(loc="best", fontsize=9)
    fig.tight_layout()
    comp_png = OUT / "09_comparacion_var_vs_lp_variante1.png"
    fig.savefig(comp_png, dpi=150)
    plt.close(fig)
    print(f"Guardado: {comp_png}")

    # -------------------------------------------------------------------
    # 5. Evidencia para el resumen (forma, signo, convergencia, aspereza)
    # -------------------------------------------------------------------
    section("5. EVIDENCIA PARA EL RESUMEN (forma, signo, convergencia, aspereza)")

    s_var_raw = summarize_irf(result["table_raw"], f"VAR({p_aic}) no acumulada")
    s_var_cum = summarize_irf(table_var_cum_unit, f"VAR({p_aic}) acumulada (reescalada a 1 unidad RONI)")
    s_lp = summarize_irf(lp_v1, "LP Variante 1 (ya estimada)")

    roughness_lp = float(lp_v1["beta"].diff().abs().mean())
    roughness_var = float(table_var_cum_unit["beta"].diff().abs().mean())
    print(f"\nAspereza (media de |Δbeta| mes a mes) — LP: {roughness_lp:.5f} | "
          f"VAR acumulada: {roughness_var:.5f}  (razon LP/VAR = {roughness_lp / roughness_var:.1f}x)")

    max_abs_lp = float(lp_v1["beta"].abs().max())
    max_abs_var = float(table_var_cum_unit["beta"].abs().max())
    print(f"Magnitud maxima |beta| (mismas unidades, +1 RONI) — LP: {max_abs_lp:.5f} | "
          f"VAR acumulada: {max_abs_var:.5f}")

    same_sign_extreme = s_var_cum["sign_extreme"] == s_lp["sign_extreme"]
    print(f"\nSigno del efecto dominante — LP: {s_lp['sign_extreme']} (h={s_lp['h_extreme']}) | "
          f"VAR acumulada: {s_var_cum['sign_extreme']} (h={s_var_cum['h_extreme']})  "
          f"-> mismo signo: {same_sign_extreme}")
    print(f"Horizontes significativos (IC95% excluye 0) — LP: {s_lp['sig_h']} | "
          f"VAR acumulada: {s_var_cum['sig_h'] if s_var_cum['sig_h'] else 'ninguno'}")
    print(f"Horizonte de retorno a 0 tras el extremo dominante — LP: {s_lp['h_return']} | "
          f"VAR acumulada: {s_var_cum['h_return']}")
    print(f"\nIRF-VAR no acumulada — horizonte de retorno a 0 (proxy de 'disipacion' del choque "
          f"en unidades de flujo mensual): {s_var_raw['h_return']}")

    comp_summary = pd.DataFrame([
        {"objeto": "LP Variante 1", "signo_dominante": s_lp["sign_extreme"], "h_extremo": s_lp["h_extreme"],
         "beta_extremo": round(s_lp["b_peak"] if abs(s_lp["b_peak"]) >= abs(s_lp["b_trough"]) else s_lp["b_trough"], 5),
         "n_horizontes_sig_de_25": len(s_lp["sig_h"]), "h_retorno_a_0": s_lp["h_return"],
         "aspereza_media_|dbeta|": round(roughness_lp, 5)},
        {"objeto": f"VAR({p_aic}) acumulada (1 unidad RONI)", "signo_dominante": s_var_cum["sign_extreme"],
         "h_extremo": s_var_cum["h_extreme"],
         "beta_extremo": round(s_var_cum["b_peak"] if abs(s_var_cum["b_peak"]) >= abs(s_var_cum["b_trough"]) else s_var_cum["b_trough"], 5),
         "n_horizontes_sig_de_25": len(s_var_cum["sig_h"]), "h_retorno_a_0": s_var_cum["h_return"],
         "aspereza_media_|dbeta|": round(roughness_var, 5)},
    ])
    comp_csv = OUT / "10_tabla_comparativa_var_vs_lp.csv"
    comp_summary.to_csv(comp_csv, index=False)
    print(f"\n{comp_summary.to_string(index=False)}")
    print(f"\nGuardado: {comp_csv}")

    print("\n(Fin de la evidencia cuantitativa. La lectura de si la IRF 'se estabiliza' para "
          "revision -estabilidad del VAR, horizonte de convergencia, acuerdo de forma con la "
          "LP y por que se espera la diferencia de textura- se redacta fuera de este script.)")
