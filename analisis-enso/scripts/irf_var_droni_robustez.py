"""
Fase 2.d - Chequeo de robustez: VAR bivariado con el choque en PRIMERA
DIFERENCIA (DRONI = RONI_t - RONI_t-1) en lugar de niveles, manteniendo
Dlog(igae) como variable de respuesta. Compara contra el VAR base
[RONI niveles, Dlog(igae)] ya estimado en outputs/irf/robustez_var/.

RONI NO puede pasarse a logaritmos: toma valores negativos en La Nina y el
log queda indefinido. La unica transformacion alternativa a niveles que
tiene sentido aqui es la primera diferencia, que es la que se prueba.

Sistema bivariado: DRONI, Dlog(igae) -ambas estacionarias-. Orden de
Cholesky: DRONI primero, Dlog(igae) segundo (misma logica de exogeneidad
contemporanea que en el VAR base: el Pacifico no reacciona dentro del mes
a la actividad economica mexicana).

Reutiliza sin duplicar logica:
  - diagnose_droni() de irf_droni_robustez.py, PASO 0 (ADF/KPSS/ACF1 de
    DRONI), ya usado para el chequeo de robustez de la LP con DRONI.
  - estimate_var_irf() de irf_var_robustez.py: seleccion de orden,
    estabilidad (eigenvalores de la matriz companera), IRF ortogonalizada
    (Cholesky) no acumulada/acumulada/reescalada a "+1 unidad del choque",
    con bandas ASINTOTICAS (Lutkepohl). Las bandas Monte Carlo de
    statsmodels 0.14.6 (irf.cum_errband_mc) NO se usan: tienen un bug de
    `seed` ya documentado y verificado en irf_var_robustez.py que colapsa
    el banco de replicas a una sola trayectoria.

Ventana: 1993-01 a 2026-04 (n=400 en niveles de solape; n=399 tras exigir
Dlog(igae) valido). No se estima asimetria Nino/Nina en este paso.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / "inputs"
OUT_MAIN = BASE / "outputs" / "irf"
OUT_VAR_BASE = OUT_MAIN / "robustez_var"
OUT = OUT_MAIN / "robustez_var_droni"
OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(BASE / "scripts"))
from irf_base_simetrica import roni, igae, log_igae, win_start, win_end, summarize_irf  # noqa: E402
from irf_droni_robustez import diagnose_droni  # noqa: E402
from irf_var_robustez import estimate_var_irf, section, HMAX  # noqa: E402

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

# ---------------------------------------------------------------------------
# PASO 0: diagnostico de DRONI (reutilizado de irf_droni_robustez.py)
# ---------------------------------------------------------------------------
diag = diagnose_droni(roni, win_start, win_end, out_dir=OUT)
droni_full = diag["droni_full"]

# ---------------------------------------------------------------------------
# VAR con choque = DRONI, respuesta = Dlog(igae) (reutiliza estimate_var_irf)
# ---------------------------------------------------------------------------
dlog_igae = log_igae.diff()
var_df_droni = pd.DataFrame({"droni": droni_full, "dlog_igae": dlog_igae}).loc[win_start:win_end].dropna()

result_droni = estimate_var_irf(
    var_df_droni, OUT,
    shock_label="ΔRONI (1a diferencia)", response_label="Dlog(igae)", unidad_choque="ΔRONI",
    ylabel_no_acum="Dlog(IGAE) (respuesta por periodo, proporcion)",
    ylabel_acum="Dlog(IGAE) acumulado (proporcion; x100 = %)",
)

# ---------------------------------------------------------------------------
# Carga del VAR base [RONI niveles, Dlog(igae)] YA ESTIMADO (no se recalcula)
# ---------------------------------------------------------------------------
section("CARGA DEL VAR BASE (RONI NIVELES) YA ESTIMADO, PARA COMPARAR")

base_ic = pd.read_csv(OUT_VAR_BASE / "01_var_seleccion_orden.csv")
base_eig = pd.read_csv(OUT_VAR_BASE / "03_var_estabilidad_eigenvalores.csv")
base_cum = pd.read_csv(OUT_VAR_BASE / "06_var_irf_acumulada_tabla.csv")          # unidades nativas: 1 D.E. RONI
base_cum_unit = pd.read_csv(OUT_VAR_BASE / "08_var_irf_acumulada_reescalada_a_1unidad_tabla.csv")  # +1 unidad RONI

p_aic_base = int(base_ic.loc[base_ic["aic_minimo"], "lag"].iloc[0])
max_mod_base = float(base_eig["modulo"].max())
print(f"VAR base: orden AIC p={p_aic_base} | modulo maximo de eigenvalor = {max_mod_base:.4f} | "
      f"leido de {OUT_VAR_BASE.relative_to(BASE)}")

p_aic_droni = result_droni["p_aic"]
max_mod_droni = result_droni["max_modulus"]
droni_shock_sd = result_droni["chol_shock_sd"]
droni_level_sd = result_droni["shock_level_sd"]
print(f"VAR DRONI: orden AIC p={p_aic_droni} | modulo maximo de eigenvalor = {max_mod_droni:.4f}")

# ---------------------------------------------------------------------------
# Contexto de magnitud del choque: "1 unidad de DRONI" en perspectiva
# ---------------------------------------------------------------------------
section("CONTEXTO DE MAGNITUD: '1 UNIDAD DE DRONI' vs. LA VARIABILIDAD TIPICA DEL PACIFICO")

sd_ratio = 1.0 / droni_level_sd
print(f"D.E. incondicional de DRONI en la ventana: {droni_level_sd:.4f}")
print(f"D.E. del choque estructural (Cholesky) de DRONI: {droni_shock_sd:.4f}")
print(f"'+1 unidad de DRONI' equivale a {sd_ratio:.2f} D.E. de la variabilidad mes-a-mes tipica de RONI "
      f"-un salto de RONI en UN SOLO MES casi tan grande como todo su rango historico habitual-, "
      f"mientras que en el VAR base '+1 unidad de RONI' (nivel) es una desviacion tipica de la "
      f"variable (evento tipico de un episodio Nino/Nina, no un salto mensual extremo). Por eso la "
      f"figura comparativa del paso 4 usa el choque nativo de 1 D.E. ESTRUCTURAL en ambos VAR (un "
      f"choque 'de tamano tipico' en cada sistema), no la version reescalada a '+1 unidad', que para "
      f"DRONI representaria un salto mensual fuera de rango historico y distorsionaria la comparacion "
      f"visual. La tabla reescalada a +1 unidad de DRONI igual se guarda (paso 3, archivo 08) para "
      f"que quede el mismo tipo de artefacto que en el VAR base.")

# ---------------------------------------------------------------------------
# 4. Figura: IRF-VAR acumulada, RONI niveles (base) vs DRONI. Mismo eje.
#    Choque nativo de 1 D.E. estructural en cada sistema (ver nota arriba).
# ---------------------------------------------------------------------------
section("4. FIGURA COMPARATIVA: IRF-VAR ACUMULADA — RONI NIVELES (BASE) vs DRONI")

droni_cum = result_droni["table_cum"]

fig, ax = plt.subplots(figsize=(11, 6))

ax.plot(base_cum["h"], base_cum["beta"], color="tab:blue", linewidth=2.0,
        label="VAR base: choque RONI niveles (1 D.E. estructural)")
ax.fill_between(base_cum["h"], base_cum["ic_low"], base_cum["ic_high"], color="tab:blue", alpha=0.15,
                 label="VAR base: IC 95% (asintotico)")

ax.plot(droni_cum["h"], droni_cum["beta"], color="tab:orange", linewidth=2.0,
        label="VAR DRONI: choque ΔRONI (1 D.E. estructural)")
ax.fill_between(droni_cum["h"], droni_cum["ic_low"], droni_cum["ic_high"], color="tab:orange", alpha=0.15,
                 label="VAR DRONI: IC 95% (asintotico)")

ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
ax.set_xlabel("Horizonte h (meses)")
ax.set_ylabel("Dlog(IGAE) acumulado (proporcion; x100 ~ %)")
ax.set_title("Robustez de la transformacion del choque: VAR con RONI niveles vs. VAR con ΔRONI\n"
              "IRF ortogonalizada acumulada | choque nativo de 1 D.E. estructural en cada sistema | "
              f"ventana {win_start.date()} a {win_end.date()} (n=400)")
ax.legend(loc="best", fontsize=9)
fig.tight_layout()
comp_png = OUT / "09_comparacion_var_base_vs_var_droni.png"
fig.savefig(comp_png, dpi=150)
plt.close(fig)
print(f"Guardado: {comp_png}")

# ---------------------------------------------------------------------------
# 5. Tabla comparativa VAR base vs VAR DRONI
# ---------------------------------------------------------------------------
section("5. TABLA COMPARATIVA: VAR BASE (RONI NIVELES) vs VAR DRONI")

s_base = summarize_irf(base_cum, "VAR base (RONI niveles, acumulada, 1DE)")
s_droni = summarize_irf(droni_cum, "VAR DRONI (acumulada, 1DE)")

n_sig_base = int(((base_cum["ic_low"] > 0) | (base_cum["ic_high"] < 0)).sum())
n_sig_droni = int(((droni_cum["ic_low"] > 0) | (droni_cum["ic_high"] < 0)).sum())
width_base = float((base_cum["ic_high"] - base_cum["ic_low"]).mean())
width_droni = float((droni_cum["ic_high"] - droni_cum["ic_low"]).mean())

# forma/timing temprano: signo y magnitud en h=3 (el horizonte donde LP y VAR-base coincidian)
h3_base = base_cum.loc[base_cum["h"] == 3, "beta"].iloc[0]
h3_base_sig = bool((base_cum.loc[base_cum["h"] == 3, "ic_low"].iloc[0] > 0)
                    or (base_cum.loc[base_cum["h"] == 3, "ic_high"].iloc[0] < 0))
h3_droni = droni_cum.loc[droni_cum["h"] == 3, "beta"].iloc[0]
h3_droni_sig = bool((droni_cum.loc[droni_cum["h"] == 3, "ic_low"].iloc[0] > 0)
                     or (droni_cum.loc[droni_cum["h"] == 3, "ic_high"].iloc[0] < 0))
same_sign_h3 = bool(np.sign(h3_base) == np.sign(h3_droni))

comp_table = pd.DataFrame([
    {"objeto": "VAR base (RONI niveles)", "orden_AIC": p_aic_base, "modulo_max_eigenvalor": round(max_mod_base, 4),
     "n_horizontes_banda_excluye_0_de_25": n_sig_base, "ancho_ic95_promedio": round(width_base, 6),
     "signo_h3": "positivo" if h3_base > 0 else "negativo", "beta_h3": round(float(h3_base), 6),
     "h3_significativo": h3_base_sig, "signo_dominante": s_base["sign_extreme"], "h_extremo": s_base["h_extreme"]},
    {"objeto": "VAR DRONI", "orden_AIC": p_aic_droni, "modulo_max_eigenvalor": round(max_mod_droni, 4),
     "n_horizontes_banda_excluye_0_de_25": n_sig_droni, "ancho_ic95_promedio": round(width_droni, 6),
     "signo_h3": "positivo" if h3_droni > 0 else "negativo", "beta_h3": round(float(h3_droni), 6),
     "h3_significativo": h3_droni_sig, "signo_dominante": s_droni["sign_extreme"], "h_extremo": s_droni["h_extreme"]},
])
print(comp_table.to_string(index=False))
comp_csv = OUT / "10_tabla_comparativa_var_base_vs_var_droni.csv"
comp_table.to_csv(comp_csv, index=False)
print(f"\nGuardado: {comp_csv}")

print(f"\n¿Coincide el signo en h=3 (el horizonte temprano donde LP y VAR-base ya coincidian)? "
      f"{same_sign_h3}  (base: {h3_base:.5f}{'*' if h3_base_sig else ''} | "
      f"DRONI: {h3_droni:.5f}{'*' if h3_droni_sig else ''}  [* = banda excluye 0])")
print(f"Razon de ancho de banda promedio, DRONI/base: {width_droni / width_base:.2f}x")

# ---------------------------------------------------------------------------
# 6. Evidencia para interpretacion conjunta (SIN veredicto automatico)
# ---------------------------------------------------------------------------
section("6. EVIDENCIA PARA INTERPRETACION CONJUNTA (este script no declara un veredicto)")

print(f"Estabilidad: ambos VAR estables (modulo max. base={max_mod_base:.4f}, DRONI={max_mod_droni:.4f}).")
print(f"Orden AIC: base p={p_aic_base} vs DRONI p={p_aic_droni}.")
print(f"Ancho de banda IC95% promedio (unidades nativas 1DE, ambas comparables porque ambas son "
      f"'choque de tamano tipico de su propio sistema'): base={width_base:.6f} vs DRONI={width_droni:.6f} "
      f"(razon {width_droni / width_base:.2f}x).")
print(f"Horizontes con banda que excluye 0 (de 25): base={n_sig_base} vs DRONI={n_sig_droni}.")
print(f"Efecto en h=3: base {'SI' if h3_base_sig else 'NO'} es significativo (signo "
      f"{'positivo' if h3_base>0 else 'negativo'}) | DRONI {'SI' if h3_droni_sig else 'NO'} es "
      f"significativo (signo {'positivo' if h3_droni>0 else 'negativo'}).")
print(f"Signo/horizonte del efecto dominante: base={s_base['sign_extreme']} (h={s_base['h_extreme']}) "
      f"vs DRONI={s_droni['sign_extreme']} (h={s_droni['h_extreme']}).")

print("\n(Fin de la evidencia cuantitativa. La lectura conjunta -si DRONI ensancha bandas, si "
      "pierde el efecto negativo temprano en h~3 que compartian LP y VAR-base, si cambia la "
      "interpretacion del choque de 'nivel del Pacifico' a 'aceleracion del Pacifico'- se redacta "
      "fuera de este script, junto con quien revisa.)")
