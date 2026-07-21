"""
Fase 2.d - IRF base simetrica de RONI (niveles) -> IGAE primario
por proyecciones locales (Jorda, 2005).

Choque: RONI en niveles, contemporaneo (x0 = RONI_t).
Horizontes: h = 0..24.
Controles: p = 4 rezagos de RONI y p = 4 rezagos de la variable de control
           propia de cada variante (fijado por el diagnostico previo).
Errores: HAC/Newey-West, maxlags = h + 1 (crece con el horizonte).
Ventana: solape RONI/IGAE, recalculada aqui (no hardcodeada a ciegas).

Esta corrida SI estima. No se estima nada asimetrico (Nino/Nina): eso es
el paso siguiente.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.api as sm

BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / "inputs"
OUT = BASE / "outputs" / "irf"
OUT.mkdir(parents=True, exist_ok=True)

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

P = 4       # rezagos de control (fijado, no cambiar)
HMAX = 24   # horizonte maximo
SEP = "=" * 78


def section(title):
    print("\n" + SEP)
    print(title)
    print(SEP)


# ---------------------------------------------------------------------------
# Carga y ventana de solape (recalculada a partir de los inputs, no asumida)
# ---------------------------------------------------------------------------
section("CARGA Y VENTANA DE SOLAPE")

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
igae_win = igae.loc[win_start:win_end]
n_win = len(igae_win)

print(f"Ventana de solape: {win_start.date()} a {win_end.date()}  (n={n_win})")
assert win_start == pd.Timestamp("1993-01-01")
assert win_end == pd.Timestamp("2026-04-01")
assert n_win == 400
print("Ventana verificada contra la especificacion (1993-01 a 2026-04, n=400).")
print("RONI se mantiene en su historia completa (desde 1950) unicamente para "
      "poder construir sus rezagos de control dentro de la ventana sin "
      "truncar por falta de historia previa.")

log_igae = np.log(igae)

# ---------------------------------------------------------------------------
# Funcion generica de proyecciones locales (una sola, parametrizada)
# ---------------------------------------------------------------------------

def local_projection(outcome, roni, igae_level, log_igae_level,
                      win_start, win_end, p=P, hmax=HMAX):
    """
    Estima beta_h, SE(HAC) e IC95% para h=0..hmax de una IRF por
    proyecciones locales del choque RONI_t (niveles, contemporaneo).

    outcome == 'cum_log':
        y(h)_t = log(igae_{t+h}) - log(igae_{t-1})
        controles: p rezagos de Dlog(igae) [=log(igae_t)-log(igae_{t-1})]
                   y p rezagos de RONI.
    outcome == 'flow_diff':
        y(h)_t = igae_{t+h} - igae_{t+h-1}
        controles: p rezagos de Digae [=igae_t - igae_{t-1}]
                   y p rezagos de RONI.
    """
    if outcome == "cum_log":
        base = log_igae_level
        ctrl = log_igae_level.diff()
    elif outcome == "flow_diff":
        base = igae_level
        ctrl = igae_level.diff()
    else:
        raise ValueError(f"outcome desconocido: {outcome}")

    rows = []
    for h in range(hmax + 1):
        if outcome == "cum_log":
            y = base.shift(-h) - base.shift(1)
        else:
            y = base.shift(-h) - base.shift(-(h - 1))

        df = pd.DataFrame(index=base.index)
        df["y"] = y
        df["x0"] = roni  # choque contemporaneo RONI_t (coeficiente de interes)
        for j in range(1, p + 1):
            df[f"roni_lag{j}"] = roni.shift(j)
            df[f"ctrl_lag{j}"] = ctrl.shift(j)

        # Restringir el indice t a la ventana de solape ya validada.
        df = df.loc[win_start:win_end].dropna()

        xcols = (["x0"]
                 + [f"roni_lag{j}" for j in range(1, p + 1)]
                 + [f"ctrl_lag{j}" for j in range(1, p + 1)])
        X = sm.add_constant(df[xcols])
        y_fit = df["y"]

        model = sm.OLS(y_fit, X).fit(cov_type="HAC", cov_kwds={"maxlags": h + 1})

        beta = model.params["x0"]
        se = model.bse["x0"]
        rows.append({
            "h": h,
            "beta": beta,
            "se_hac": se,
            "ic_low": beta - 1.96 * se,
            "ic_high": beta + 1.96 * se,
            "n_obs": int(model.nobs),
            "r2": model.rsquared,
        })

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Graficas individuales y resumen descriptivo: funciones reutilizables
# (definidas a nivel de modulo para poder importarlas desde otros scripts,
# p.ej. el chequeo de robustez con RONI en primera diferencia).
# ---------------------------------------------------------------------------

def plot_irf(table, title, ylabel, path):
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(table["h"], table["beta"], color="tab:blue", marker="o",
            markersize=3, linewidth=1.3, label=r"$\beta_h$")
    ax.fill_between(table["h"], table["ic_low"], table["ic_high"],
                     color="tab:blue", alpha=0.2, label="IC 95% (HAC)")
    ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Horizonte h (meses)")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.legend(loc="best", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Guardado: {path}")


def summarize_irf(table, name):
    i_peak = table["beta"].idxmax()
    i_trough = table["beta"].idxmin()
    h_peak, b_peak = int(table.loc[i_peak, "h"]), table.loc[i_peak, "beta"]
    h_trough, b_trough = int(table.loc[i_trough, "h"]), table.loc[i_trough, "beta"]

    sig_mask = (table["ic_low"] > 0) | (table["ic_high"] < 0)
    sig_h = table.loc[sig_mask, "h"].astype(int).tolist()

    # extremo dominante = el de mayor magnitud absoluta (pico o valle)
    dominant_is_peak = abs(b_peak) >= abs(b_trough)
    h_extreme = h_peak if dominant_is_peak else h_trough
    b_extreme = b_peak if dominant_is_peak else b_trough

    after = table[table["h"] > h_extreme]
    not_sig_after = after[~((after["ic_low"] > 0) | (after["ic_high"] < 0))]
    h_return = int(not_sig_after["h"].iloc[0]) if len(not_sig_after) else None

    sign_extreme = "positivo" if b_extreme > 0 else "negativo"

    print(f"\n--- {name} ---")
    print(f"Signo del efecto dominante: {sign_extreme} (extremo en h={h_extreme}, beta={b_extreme:.5f})")
    print(f"Pico (max beta):  h={h_peak}, beta={b_peak:.5f}")
    print(f"Valle (min beta): h={h_trough}, beta={b_trough:.5f}")
    print(f"Horizontes con IC95% que excluye 0 (significativos a 5%): "
          f"{sig_h if sig_h else 'ninguno'}")
    print(f"Horizonte de retorno a 0 (primer h tras el extremo dominante con IC "
          f"que ya incluye 0): {h_return if h_return is not None else 'no se observa dentro de h<=24'}")

    return {
        "name": name, "h_peak": h_peak, "b_peak": b_peak,
        "h_trough": h_trough, "b_trough": b_trough,
        "h_extreme": h_extreme, "sign_extreme": sign_extreme,
        "sig_h": sig_h, "h_return": h_return,
    }


# ---------------------------------------------------------------------------
# Estimacion de las dos variantes
#
# Todo lo que sigue (estimacion, graficas, resumen) solo se ejecuta si este
# script corre como programa principal. Esto permite importar `local_projection`,
# `plot_irf`, `summarize_irf` y la carga de datos/ventana de arriba desde otros
# scripts -p.ej. el chequeo de robustez con RONI en primera diferencia- sin
# duplicar logica ni re-disparar efectos secundarios (prints, escritura de
# archivos).
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    section("VARIANTE 1: LOG-NIVEL ACUMULADO  y(h) = log(igae_t+h) - log(igae_t-1)")

    table_v1 = local_projection("cum_log", roni, igae, log_igae, win_start, win_end)
    print(table_v1.to_string(index=False))
    print(f"\nn_obs: h=0 -> {table_v1['n_obs'].iloc[0]}   h={HMAX} -> {table_v1['n_obs'].iloc[-1]}"
          f"  (cae en {table_v1['n_obs'].iloc[0] - table_v1['n_obs'].iloc[-1]} obs. al crecer h,"
          f" por la restriccion y_t+h dentro de muestra)")

    csv_v1 = OUT / "01_irf_variante1_cumlog_tabla.csv"
    table_v1.to_csv(csv_v1, index=False)
    print(f"Guardado: {csv_v1}")

    section("VARIANTE 2: 1a DIFERENCIA / FLUJO  y(h) = igae_t+h - igae_t+h-1")

    table_v2 = local_projection("flow_diff", roni, igae, log_igae, win_start, win_end)
    print(table_v2.to_string(index=False))
    print(f"\nn_obs: h=0 -> {table_v2['n_obs'].iloc[0]}   h={HMAX} -> {table_v2['n_obs'].iloc[-1]}"
          f"  (cae en {table_v2['n_obs'].iloc[0] - table_v2['n_obs'].iloc[-1]} obs. al crecer h,"
          f" por la restriccion y_t+h dentro de muestra)")

    csv_v2 = OUT / "03_irf_variante2_flowdiff_tabla.csv"
    table_v2.to_csv(csv_v2, index=False)
    print(f"Guardado: {csv_v2}")

    # -----------------------------------------------------------------------
    # Graficas individuales
    # -----------------------------------------------------------------------
    section("GRAFICAS IRF")

    plot_irf(
        table_v1,
        "IRF RONI -> IGAE primario — Variante 1 (log-nivel acumulado)\n"
        "Choque: RONI niveles | p=4 | HAC maxlags=h+1",
        "Δlog(IGAE) acumulado vs. t-1 (proporcion; ×100 ≈ %)",
        OUT / "02_irf_variante1_cumlog.png",
    )

    plot_irf(
        table_v2,
        "IRF RONI -> IGAE primario — Variante 2 (1a diferencia / flujo)\n"
        "Choque: RONI niveles | p=4 | HAC maxlags=h+1",
        "Δ IGAE (puntos de indice, mes t+h vs t+h-1)",
        OUT / "04_irf_variante2_flowdiff.png",
    )

    # Panel conjunto (no superpuestas: unidades distintas)
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    panels = [
        (axes[0], table_v1, "Variante 1: log-nivel acumulado",
         "Δlog(IGAE) acumulado (proporcion; ×100 ≈ %)", "tab:blue"),
        (axes[1], table_v2, "Variante 2: 1a diferencia (flujo)",
         "Δ IGAE (puntos de indice, mensual)", "tab:green"),
    ]
    for ax, table, title, ylabel, color in panels:
        ax.plot(table["h"], table["beta"], color=color, marker="o", markersize=3, linewidth=1.3)
        ax.fill_between(table["h"], table["ic_low"], table["ic_high"], color=color, alpha=0.2)
        ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
        ax.set_xlabel("Horizonte h (meses)")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
    fig.suptitle("IRF base simetrica: RONI (niveles) -> IGAE primario — proyecciones locales")
    fig.tight_layout()
    panel_png = OUT / "05_irf_ambas_variantes_panel.png"
    fig.savefig(panel_png, dpi=150)
    plt.close(fig)
    print(f"Guardado: {panel_png}")

    # -----------------------------------------------------------------------
    # Resumen descriptivo (solo lectura de curvas, sin causalidad ni asimetria)
    # -----------------------------------------------------------------------
    section("RESUMEN DESCRIPTIVO DE LAS IRF (sin interpretar causalidad ni asimetria)")

    s1 = summarize_irf(table_v1, "Variante 1 (log-nivel acumulado)")
    s2 = summarize_irf(table_v2, "Variante 2 (1a diferencia / flujo)")

    section("COMPARACION DE FORMA ENTRE VARIANTES (no de escala)")
    same_sign = s1["sign_extreme"] == s2["sign_extreme"]
    trough_gap = abs(s1["h_trough"] - s2["h_trough"])
    peak_gap = abs(s1["h_peak"] - s2["h_peak"])
    print(f"Mismo signo del efecto dominante: {same_sign} "
          f"(V1={s1['sign_extreme']}, V2={s2['sign_extreme']})")
    print(f"Horizonte del valle: V1 h={s1['h_trough']} vs V2 h={s2['h_trough']} "
          f"(diferencia {trough_gap} meses)")
    print(f"Horizonte del pico:  V1 h={s1['h_peak']} vs V2 h={s2['h_peak']} "
          f"(diferencia {peak_gap} meses)")
    print(f"Horizonte de retorno a 0: V1={s1['h_return']} vs V2={s2['h_return']}")
    print("\n(No se interpreta causalidad ni asimetria Nino/Nina en este paso; "
          "solo se describe la forma de las curvas estimadas.)")
