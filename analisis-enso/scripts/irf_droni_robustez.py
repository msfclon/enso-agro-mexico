"""
Fase 2.d - Chequeo de robustez: IRF de RONI -> IGAE primario con el choque
en PRIMERA DIFERENCIA (DRONI_t = RONI_t - RONI_t-1) en lugar de niveles.

Compara contra la especificacion principal (RONI en niveles, ya estimada en
outputs/irf/01_..., 03_...). Reutiliza local_projection(), plot_irf() y
summarize_irf() de irf_base_simetrica.py sin duplicar logica: el argumento
'roni' de local_projection ya sirve simultaneamente como x0 (choque
contemporaneo) y como base de sus p rezagos de control, asi que pasarle la
serie diferenciada (DRONI) en vez de RONI en niveles produce exactamente la
variante pedida sin tocar la funcion.

Ventana: 1993-01 a 2026-04 (n=400), p=4, HAC maxlags=h+1, H=24 (identico a
la especificacion principal). No se estima asimetria Nino/Nina aqui.

Este script SOLO presenta evidencia comparativa (bandas, R2, forma); no
declara un veredicto automatico sobre cual especificacion es "mejor".

El diagnostico de estacionariedad/autocorrelacion de DRONI (PASO 0) esta
en diagnose_droni(), definida a nivel de modulo para poder reutilizarla sin
duplicar logica desde otros chequeos de robustez que tambien necesiten
diagnosticar DRONI -p.ej. el mismo chequeo pero para el VAR-. Todo lo demas
(estimacion LP con DRONI, comparacion contra la LP en niveles) solo se
ejecuta si este script corre como programa principal.
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.tsa.stattools import adfuller, kpss

BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / "inputs"
OUT_MAIN = BASE / "outputs" / "irf"
OUT = OUT_MAIN / "robustez_droni"
OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(BASE / "scripts"))
from irf_base_simetrica import (  # noqa: E402
    roni, igae, log_igae, win_start, win_end, P, HMAX,
    local_projection, plot_irf, summarize_irf,
)

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

SEP = "=" * 78
OVERDIFF_THRESHOLD = -0.4


def section(title):
    print("\n" + SEP)
    print(title)
    print(SEP)


def run_adf(x):
    stat, pval, usedlag, nobs, crit, icbest = adfuller(x, autolag="AIC")
    return stat, pval


def run_kpss(x):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        stat, pval, nlags, crit = kpss(x, regression="c", nlags="auto")
    return stat, pval


def diagnose_droni(roni_full, win_start, win_end, out_dir=None):
    """
    PASO 0: ADF, KPSS y ACF(1) de DRONI = diff(RONI) dentro de la ventana de
    solape, con la misma metodologia que el diagnostico ya guardado de RONI
    en niveles (ADF autolag='AIC', KPSS regression='c' nlags='auto'; ver
    outputs/diagnostico/02_pruebas_estacionariedad.csv: ADF p=0.0001, KPSS
    p=0.10). Si out_dir se da, guarda la tabla comparativa ahi. Devuelve un
    dict con droni_win, droni_full, adf_p, kpss_p, acf1 y overdiff_flag.
    """
    section("PASO 0: DIAGNOSTICO DE ESTACIONARIEDAD Y AUTOCORRELACION DE DRONI")

    roni_win = roni_full.loc[win_start:win_end]
    droni_win = roni_win.diff().dropna()   # solo para diagnostico (n=399, ventana de solape)
    droni_full = roni_full.diff()          # historia completa, para el choque/rezagos

    adf_stat, adf_p = run_adf(droni_win)
    kpss_stat, kpss_p = run_kpss(droni_win)
    acf1 = droni_win.autocorr(lag=1)

    print(f"Ventana de diagnostico: {win_start.date()} a {win_end.date()} "
          f"(n={len(droni_win)}, RONI diferenciado dentro de la ventana de solape)")
    print("Misma metodologia que el diagnostico previo: ADF con autolag='AIC', "
          "KPSS regression='c' nlags='auto' (ver outputs/diagnostico/02_pruebas_estacionariedad.csv)")

    print("\nComparacion ADF/KPSS, RONI niveles (ya conocido) vs DRONI (nuevo):")
    print(f"  RONI (niveles):        ADF p=0.0001 | KPSS p=0.10   (n=400)")
    print(f"  DRONI (1a diferencia): ADF p={adf_p:.4f} | KPSS p={kpss_p:.4f}   "
          f"(ADF stat={adf_stat:.4f}, KPSS stat={kpss_stat:.4f}, n={len(droni_win)})")

    print(f"\nACF(1) de DRONI: {acf1:.4f}")
    overdiff_flag = acf1 <= OVERDIFF_THRESHOLD
    if overdiff_flag:
        print(f"AVISO: ACF(1)={acf1:.4f} es fuertemente negativa (cercana a -0.5) -> firma "
              f"clasica de SOBREDIFERENCIACION. RONI en niveles ya era estacionario segun "
              f"ADF/KPSS (ambas pruebas coincidian); diferenciarlo de nuevo tipicamente "
              f"introduce autocorrelacion negativa artificial tipo MA(1) que no estaba en la "
              f"serie original y puede inflar varianza / restar potencia a la regresion.")
    else:
        print(f"ACF(1)={acf1:.4f} no alcanza el umbral de referencia ({OVERDIFF_THRESHOLD}) "
              f"para la firma tipica de sobrediferenciacion.")

    if out_dir is not None:
        diag_table = pd.DataFrame([
            {"serie": "roni (niveles)", "n": 400, "ADF_p_valor": 0.0001, "KPSS_p_valor": 0.10,
             "ACF1": np.nan, "fuente": "outputs/diagnostico/02_pruebas_estacionariedad.csv (ya calculado)"},
            {"serie": "droni (1a diferencia)", "n": len(droni_win), "ADF_p_valor": round(adf_p, 4),
             "KPSS_p_valor": round(kpss_p, 4), "ACF1": round(acf1, 4), "fuente": "calculado en este script"},
        ])
        diag_csv = out_dir / "00_diagnostico_droni_estacionariedad.csv"
        diag_table.to_csv(diag_csv, index=False)
        print(f"\nGuardado: {diag_csv}")

    return {
        "droni_win": droni_win, "droni_full": droni_full,
        "adf_stat": adf_stat, "adf_p": adf_p, "kpss_stat": kpss_stat, "kpss_p": kpss_p,
        "acf1": acf1, "overdiff_flag": overdiff_flag,
    }


TABLA_COLS = ["h", "beta", "se_hac", "ic_low", "ic_high", "n_obs"]

if __name__ == "__main__":
    diag = diagnose_droni(roni, win_start, win_end, out_dir=OUT)
    droni_win = diag["droni_win"]
    droni_full = diag["droni_full"]
    adf_p, kpss_p, acf1 = diag["adf_p"], diag["kpss_p"], diag["acf1"]

    # -----------------------------------------------------------------------
    # Estimacion: choque = DRONI_t, dos variantes paralelas a la
    # especificacion principal (mismo p, mismo HAC, misma ventana, mismo H).
    # -----------------------------------------------------------------------
    section("VARIANTE 1 (DRONI): LOG-NIVEL ACUMULADO  y(h) = log(igae_t+h) - log(igae_t-1)")
    table_v1_droni = local_projection("cum_log", droni_full, igae, log_igae, win_start, win_end, p=P, hmax=HMAX)
    print(table_v1_droni[TABLA_COLS].to_string(index=False))
    csv_v1d = OUT / "01_irf_droni_variante1_cumlog_tabla.csv"
    table_v1_droni[TABLA_COLS].to_csv(csv_v1d, index=False)
    print(f"Guardado: {csv_v1d}")

    section("VARIANTE 2 (DRONI): 1a DIFERENCIA / FLUJO  y(h) = igae_t+h - igae_t+h-1")
    table_v2_droni = local_projection("flow_diff", droni_full, igae, log_igae, win_start, win_end, p=P, hmax=HMAX)
    print(table_v2_droni[TABLA_COLS].to_string(index=False))
    csv_v2d = OUT / "02_irf_droni_variante2_flowdiff_tabla.csv"
    table_v2_droni[TABLA_COLS].to_csv(csv_v2d, index=False)
    print(f"Guardado: {csv_v2d}")

    # -----------------------------------------------------------------------
    # Graficas individuales de la IRF con choque DRONI (reutilizando plot_irf)
    # -----------------------------------------------------------------------
    section("GRAFICAS IRF (DRONI)")

    plot_irf(
        table_v1_droni,
        "IRF DRONI -> IGAE primario — Variante 1 (log-nivel acumulado)\n"
        "Choque: ΔRONI (1a diferencia) | p=4 | HAC maxlags=h+1",
        "Δlog(IGAE) acumulado vs. t-1 (proporcion; ×100 ≈ %)",
        OUT / "03_irf_droni_variante1_cumlog.png",
    )

    plot_irf(
        table_v2_droni,
        "IRF DRONI -> IGAE primario — Variante 2 (1a diferencia / flujo)\n"
        "Choque: ΔRONI (1a diferencia) | p=4 | HAC maxlags=h+1",
        "Δ IGAE (puntos de indice, mes t+h vs t+h-1)",
        OUT / "04_irf_droni_variante2_flowdiff.png",
    )

    # -----------------------------------------------------------------------
    # Recalculo de la especificacion principal (RONI niveles) para comparar.
    # Se reutiliza la MISMA local_projection(); se verifica que coincide con
    # lo ya guardado en outputs/irf/ (no se sobrescriben esos archivos).
    # -----------------------------------------------------------------------
    section("RECALCULO DE LA ESPECIFICACION PRINCIPAL (RONI NIVELES) PARA COMPARAR")

    table_v1_niveles = local_projection("cum_log", roni, igae, log_igae, win_start, win_end, p=P, hmax=HMAX)
    table_v2_niveles = local_projection("flow_diff", roni, igae, log_igae, win_start, win_end, p=P, hmax=HMAX)

    saved_v1 = pd.read_csv(OUT_MAIN / "01_irf_variante1_cumlog_tabla.csv")
    saved_v2 = pd.read_csv(OUT_MAIN / "03_irf_variante2_flowdiff_tabla.csv")
    diff_v1 = (table_v1_niveles[TABLA_COLS] - saved_v1[TABLA_COLS]).abs().max().max()
    diff_v2 = (table_v2_niveles[TABLA_COLS] - saved_v2[TABLA_COLS]).abs().max().max()
    print(f"Chequeo de consistencia vs. especificacion principal ya guardada en outputs/irf/: "
          f"max|diff| V1={diff_v1:.2e}, V2={diff_v2:.2e} (deben ser ~0)")
    assert diff_v1 < 1e-8 and diff_v2 < 1e-8, "El recalculo de RONI niveles no coincide con lo ya guardado"
    print("OK: el recalculo reproduce exactamente la especificacion principal ya estimada.")

    # -----------------------------------------------------------------------
    # Figura comparativa de 4 paneles: fila superior = RONI niveles,
    # fila inferior = DRONI. Mismo eje Y por columna (misma variante).
    # -----------------------------------------------------------------------
    section("FIGURA COMPARATIVA: RONI NIVELES (fila sup.) vs DRONI (fila inf.)")

    fig, axes = plt.subplots(2, 2, figsize=(14, 9), sharex=True)

    def _draw(ax, table, color, title, ylabel):
        ax.plot(table["h"], table["beta"], color=color, marker="o", markersize=3, linewidth=1.3)
        ax.fill_between(table["h"], table["ic_low"], table["ic_high"], color=color, alpha=0.2)
        ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
        ax.set_title(title)
        ax.set_ylabel(ylabel)

    YLABEL_V1 = "Δlog(IGAE) acumulado (proporcion; ×100 ≈ %)"
    YLABEL_V2 = "Δ IGAE (puntos de indice, mensual)"

    _draw(axes[0, 0], table_v1_niveles, "tab:blue", "Variante 1 — Choque: RONI niveles", YLABEL_V1)
    _draw(axes[1, 0], table_v1_droni, "tab:orange", "Variante 1 — Choque: ΔRONI", YLABEL_V1)
    _draw(axes[0, 1], table_v2_niveles, "tab:blue", "Variante 2 — Choque: RONI niveles", YLABEL_V2)
    _draw(axes[1, 1], table_v2_droni, "tab:orange", "Variante 2 — Choque: ΔRONI", YLABEL_V2)

    for col, (tab_a, tab_b) in enumerate([(table_v1_niveles, table_v1_droni),
                                           (table_v2_niveles, table_v2_droni)]):
        y_min = min(tab_a["ic_low"].min(), tab_b["ic_low"].min())
        y_max = max(tab_a["ic_high"].max(), tab_b["ic_high"].max())
        pad = 0.05 * (y_max - y_min)
        axes[0, col].set_ylim(y_min - pad, y_max + pad)
        axes[1, col].set_ylim(y_min - pad, y_max + pad)

    axes[1, 0].set_xlabel("Horizonte h (meses)")
    axes[1, 1].set_xlabel("Horizonte h (meses)")
    fig.suptitle("Robustez del choque: RONI niveles vs ΔRONI (proyecciones locales)\n"
                 "Mismo eje Y por columna (misma variante) para comparabilidad directa | "
                 "p=4 | HAC maxlags=h+1 | H=24 | ventana 1993-01 a 2026-04 (n=400)")
    fig.tight_layout()
    panel_png = OUT / "05_irf_comparacion_niveles_vs_droni_panel.png"
    fig.savefig(panel_png, dpi=150)
    plt.close(fig)
    print(f"Guardado: {panel_png}")

    # -----------------------------------------------------------------------
    # Tabla resumen comparativa (niveles vs DRONI, por variante)
    # -----------------------------------------------------------------------
    section("TABLA COMPARATIVA: RONI NIVELES vs DRONI (por variante)")

    combos = [
        ("RONI niveles", "Variante 1 (log-nivel acumulado)", table_v1_niveles),
        ("DRONI (1a dif.)", "Variante 1 (log-nivel acumulado)", table_v1_droni),
        ("RONI niveles", "Variante 2 (1a diferencia/flujo)", table_v2_niveles),
        ("DRONI (1a dif.)", "Variante 2 (1a diferencia/flujo)", table_v2_droni),
    ]

    comp_rows = []
    summaries = {}
    for spec_label, variant_label, table in combos:
        n_sig = int(((table["ic_low"] > 0) | (table["ic_high"] < 0)).sum())
        avg_width = float((table["ic_high"] - table["ic_low"]).mean())
        avg_r2 = float(table["r2"].mean())
        summ = summarize_irf(table, f"{variant_label} — {spec_label}")
        b_extreme = summ["b_peak"] if abs(summ["b_peak"]) >= abs(summ["b_trough"]) else summ["b_trough"]
        summaries[(spec_label, variant_label)] = summ
        comp_rows.append({
            "especificacion": spec_label,
            "variante": variant_label,
            "n_horizontes_sig_5pct_de_25": n_sig,
            "ancho_ic95_promedio": round(avg_width, 5),
            "r2_promedio_25_regresiones": round(avg_r2, 4),
            "signo_efecto_dominante": summ["sign_extreme"],
            "h_extremo": summ["h_extreme"],
            "beta_extremo": round(b_extreme, 5),
        })

    comp_table = pd.DataFrame(comp_rows)
    print("\n" + comp_table.to_string(index=False))
    comp_csv = OUT / "06_tabla_comparativa_niveles_vs_droni.csv"
    comp_table.to_csv(comp_csv, index=False)
    print(f"\nGuardado: {comp_csv}")

    # -----------------------------------------------------------------------
    # Evidencia para interpretacion conjunta (SIN veredicto automatico)
    # -----------------------------------------------------------------------
    section("EVIDENCIA PARA INTERPRETACION CONJUNTA (este script no declara un veredicto)")

    for variant_label in ["Variante 1 (log-nivel acumulado)", "Variante 2 (1a diferencia/flujo)"]:
        s_niv = summaries[("RONI niveles", variant_label)]
        s_dr = summaries[("DRONI (1a dif.)", variant_label)]
        row_niv = comp_table[(comp_table["especificacion"] == "RONI niveles")
                              & (comp_table["variante"] == variant_label)].iloc[0]
        row_dr = comp_table[(comp_table["especificacion"] == "DRONI (1a dif.)")
                             & (comp_table["variante"] == variant_label)].iloc[0]
        width_ratio = row_dr["ancho_ic95_promedio"] / row_niv["ancho_ic95_promedio"]
        lost = sorted(set(s_niv["sig_h"]) - set(s_dr["sig_h"]))
        gained = sorted(set(s_dr["sig_h"]) - set(s_niv["sig_h"]))
        same_sign = s_niv["sign_extreme"] == s_dr["sign_extreme"]
        h_gap = abs(s_niv["h_extreme"] - s_dr["h_extreme"])

        print(f"\n--- {variant_label} ---")
        print(f"Ancho IC95% promedio: niveles={row_niv['ancho_ic95_promedio']:.5f} vs "
              f"DRONI={row_dr['ancho_ic95_promedio']:.5f}  (razon DRONI/niveles = {width_ratio:.2f}x)")
        print(f"R2 promedio (25 regresiones h=0..24): niveles={row_niv['r2_promedio_25_regresiones']:.4f} "
              f"vs DRONI={row_dr['r2_promedio_25_regresiones']:.4f}")
        print(f"n horizontes significativos (de 25): niveles={row_niv['n_horizontes_sig_5pct_de_25']} "
              f"vs DRONI={row_dr['n_horizontes_sig_5pct_de_25']}")
        print(f"Horizontes significativos en niveles que DRONI pierde: {lost if lost else 'ninguno'}")
        print(f"Horizontes significativos nuevos que aparecen solo con DRONI: {gained if gained else 'ninguno'}")
        print(f"Signo del efecto dominante: niveles={s_niv['sign_extreme']} (h={s_niv['h_extreme']}) "
              f"vs DRONI={s_dr['sign_extreme']} (h={s_dr['h_extreme']})  "
              f"-> mismo signo: {same_sign}, diferencia de horizonte del extremo: {h_gap} meses")

    print("\n(Fin de la evidencia. La lectura conjunta -si DRONI ensancha bandas, si pierde "
          "horizontes significativos, si cambia la interpretacion del choque de 'estado del "
          "Pacifico' a 'aceleracion del Pacifico'- se hace fuera de este script, junto con "
          "quien revisa.)")
