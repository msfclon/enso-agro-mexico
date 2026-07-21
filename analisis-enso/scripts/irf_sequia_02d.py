"""
Fase 2.d (sequia) - IRF por proyecciones locales (Jorda) de RONI (niveles) ->
sequia nacional (dsci, ext_D0mas, int_D2mas). Eslabon fisico de la cadena
RONI -> sequia -> produccion.

Insumos: outputs/sequia/diagnostico/01_series_nacionales.csv (series
nacionales ponderadas por area, ya construidas) y
outputs/sequia/diagnostico/02_dummy_metodologia.csv (dummy post-2016), mas
roni_tidy.csv. No se reconstruye nada de eso aqui.

Especificacion fijada:
  - Choque: RONI en niveles. Ventana 2003-01 a 2026-04 (n=280).
  - Variante principal: sequia en NIVELES (son acotadas; la no-estacionariedad
    de KPSS en nivel es persistencia, no integracion -ver diagnostico previo,
    zona gris ADF/KPSS-; la pregunta economica es sobre el NIVEL de sequia).
  - Variante de robustez: 1a diferencia (por esa misma zona gris).
  - H = 18. p principal = 3 (PACF corta en 2, +1 de margen); robustez p=2 y
    p=9 (este ultimo por la PACF de int_D2mas, que corto en 9).
  - Control OBLIGATORIO en TODAS las regresiones: dummy metodologia
    (post-2016). Se incluye fechada en t+h (no en t): el quiebre es un
    cambio en como se MIDE la variable dependiente, asi que lo que hay que
    controlar es el regimen de medicion vigente en la fecha del propio
    y_t+h, no en la fecha del choque t (un choque en 2015 cuya respuesta se
    lee en 2016 ya cae bajo la metodologia nueva, y por eso hay que
    fecharla ahi, no en t).
  - Los 2 meses NaN (2003-08, 2004-02) se dejan en NaN; se excluyen por
    listwise deletion al hacer dropna() antes de cada regresion (igual que
    cualquier NaN de borde por rezagos/horizonte). Se reporta el conteo.
  - HAC maxlags = h+1.

Este script SI estima la IRF simetrica. NO estima asimetria Nino/Nina (eso
es el paso siguiente, solo si esta corrida muestra senal).
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.api as sm

BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / "inputs"
DIAG = BASE / "outputs" / "sequia" / "diagnostico"
OUT = BASE / "outputs" / "sequia" / "irf"
OUT.mkdir(parents=True, exist_ok=True)

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

MEDIDAS = ["dsci", "ext_D0mas", "int_D2mas"]
VARIANTES = ["niveles", "diferencia"]
P_MAIN = 3
P_ROBUSTEZ = [2, 9]
HMAX = 18
SEP = "=" * 78

UNIDADES = {
    "dsci": "DSCI (puntos de indice, 0-500)",
    "ext_D0mas": "% area en D0+ (puntos, 0-100)",
    "int_D2mas": "% area en D2+ (puntos, 0-100)",
}


def section(title):
    print("\n" + SEP)
    print(title)
    print(SEP)


# ---------------------------------------------------------------------------
# Carga de insumos (ya construidos en el diagnostico previo, no se rehacen)
# ---------------------------------------------------------------------------
section("CARGA DE INSUMOS")

nacional = pd.read_csv(DIAG / "01_series_nacionales.csv", index_col="fecha", parse_dates=True)
dummy = pd.read_csv(DIAG / "02_dummy_metodologia.csv", index_col="fecha", parse_dates=True)["metodologia_post2016"]

roni_raw = pd.read_csv(INPUTS / "roni_tidy.csv")
roni_raw["date_approx"] = pd.to_datetime(roni_raw["date_approx"])
roni = roni_raw.set_index("date_approx").sort_index()["roni"]

win_start = max(nacional.index.min(), roni.index.min())
win_end = min(nacional.index.max(), roni.index.max())
n_ventana = len(pd.date_range(win_start, win_end, freq="MS"))
print(f"Ventana: {win_start.date()} a {win_end.date()} (n={n_ventana})")
assert win_start == pd.Timestamp("2003-01-01") and win_end == pd.Timestamp("2026-04-01") and n_ventana == 280, \
    "La ventana no coincide con la especificacion (2003-01 a 2026-04, n=280)"
print("Ventana verificada contra la especificacion.")

nacional_win = nacional.loc[win_start:win_end]
n_nan = nacional_win[MEDIDAS].isna().any(axis=1).sum()
fechas_nan = nacional_win.index[nacional_win[MEDIDAS].isna().any(axis=1)]
print(f"\nMeses NaN dentro de la ventana: {n_nan} -> {[f.date().isoformat() for f in fechas_nan]}")
print("Se dejan en NaN (no se imputan); cada regresion los excluye por listwise "
      "deletion via dropna(), igual que cualquier NaN de borde por rezagos u horizonte.")

roni_win = roni.loc[win_start:win_end]
dummy_win = dummy.loc[win_start:win_end]
print(f"\nDummy metodologia en la ventana: {int(dummy_win.sum())} meses en 1 de {len(dummy_win)} "
      f"({dummy_win.mean()*100:.1f}%)")

# ---------------------------------------------------------------------------
# Funcion generica de proyecciones locales, con dummy metodologia obligatoria
# ---------------------------------------------------------------------------

def local_projection(y, x, dummy, p, hmax=HMAX):
    """
    y(h)_t = alpha_h + beta_h*x_t + theta_h*dummy_{t+h}
             + sum_j gamma_j*y_{t-j} + sum_j delta_j*x_{t-j} ,  h=0..hmax

    dummy fechada en t+h (regimen de medicion vigente en la fecha del propio
    y_t+h que se esta explicando), no en t. HAC maxlags=h+1.
    """
    rows = []
    for h in range(hmax + 1):
        df = pd.DataFrame(index=y.index)
        df["y_h"] = y.shift(-h)
        df["x0"] = x
        df["dummy_h"] = dummy.shift(-h)
        for j in range(1, p + 1):
            df[f"y_lag{j}"] = y.shift(j)
            df[f"x_lag{j}"] = x.shift(j)
        df = df.dropna()

        xcols = (["x0", "dummy_h"]
                 + [f"x_lag{j}" for j in range(1, p + 1)]
                 + [f"y_lag{j}" for j in range(1, p + 1)])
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


def plot_irf(table, title, ylabel, path):
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(table["h"], table["beta"], color="teal", marker="o", markersize=3, linewidth=1.3, label=r"$\beta_h$")
    ax.fill_between(table["h"], table["ic_low"], table["ic_high"], color="teal", alpha=0.2, label="IC 95% (HAC)")
    ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Horizonte h (meses)")
    ax.set_ylabel(ylabel)
    ax.set_title(title, fontsize=11)
    ax.legend(loc="best", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Guardado: {path}")


# ---------------------------------------------------------------------------
# Estimacion: 3 series x 2 variantes x p in {2,3,9}
# ---------------------------------------------------------------------------
section("ESTIMACION LP: 3 SERIES x 2 VARIANTES x p={2,3,9}")

series_y = {}
for medida in MEDIDAS:
    nivel = nacional_win[medida]
    series_y[(medida, "niveles")] = nivel
    series_y[(medida, "diferencia")] = nivel.diff()

tablas = {}
for medida in MEDIDAS:
    for variante in VARIANTES:
        y = series_y[(medida, variante)]
        for p in [P_MAIN] + P_ROBUSTEZ:
            table = local_projection(y, roni_win, dummy_win, p=p)
            tablas[(medida, variante, p)] = table
            csv_path = OUT / f"irf_{medida}_{variante}_p{p}_tabla.csv"
            table.to_csv(csv_path, index=False)
        n0 = tablas[(medida, variante, P_MAIN)]["n_obs"].iloc[0]
        print(f"{medida}/{variante}: estimado p=2,3,9 -- n_obs h=0 (p={P_MAIN}) = {n0}")

print("\nTablas guardadas: irf_<medida>_<variante>_p<p>_tabla.csv (18 archivos)")

# ---------------------------------------------------------------------------
# Graficas individuales (p=3, especificacion principal)
# ---------------------------------------------------------------------------
section("GRAFICAS INDIVIDUALES (p=3)")

for medida in MEDIDAS:
    for variante in VARIANTES:
        table = tablas[(medida, variante, P_MAIN)]
        unidad_base = UNIDADES[medida]
        ylabel = (f"Delta {unidad_base} por unidad de RONI" if variante == "diferencia"
                  else f"{unidad_base} por unidad de RONI")
        titulo = f"IRF RONI -> {medida} ({variante})"
        png_path = OUT / f"irf_{medida}_{variante}_p3.png"
        plot_irf(table, titulo, ylabel, png_path)

# ---------------------------------------------------------------------------
# Rejilla 3x2 (filas=serie, columnas=variante)
# ---------------------------------------------------------------------------
section("REJILLA 3x2 (filas=serie, columnas=variante)")

fig, axes = plt.subplots(3, 2, figsize=(13, 13), sharex=True)
for i, medida in enumerate(MEDIDAS):
    for j, variante in enumerate(VARIANTES):
        table = tablas[(medida, variante, P_MAIN)]
        ax = axes[i, j]
        ax.plot(table["h"], table["beta"], color="teal", marker="o", markersize=3, linewidth=1.2)
        ax.fill_between(table["h"], table["ic_low"], table["ic_high"], color="teal", alpha=0.2)
        ax.axhline(0, color="grey", linewidth=0.7, linestyle="--")
        ax.set_title(f"{medida} ({variante})", fontsize=9)
        if j == 0:
            ax.set_ylabel(UNIDADES[medida], fontsize=7)
        if i == 2:
            ax.set_xlabel("Horizonte h (meses)")
fig.suptitle("IRF RONI -> Sequia Nacional")
fig.tight_layout()
grid_path = OUT / "irf_sequia_resumen_3x2.png"
fig.savefig(grid_path, dpi=150)
plt.close(fig)
print(f"Guardado: {grid_path}")
print("(No se homogeneizaron limites de eje Y entre filas/columnas: cada fila es "
      "una variable con escala propia -DSCI 0-500 vs %area 0-100- y cada columna "
      "es una transformacion distinta -nivel vs diferencia-, sin unidad comun "
      "entre si; forzar un eje compartido aqui distorsionaria mas de lo que aclara.)")

# ---------------------------------------------------------------------------
# Robustez a p: que horizontes significativos (si hay) sobreviven a p=2/3/9
# ---------------------------------------------------------------------------
section("ROBUSTEZ A p: HORIZONTES SIGNIFICATIVOS QUE SOBREVIVEN A p=2/3/9")

robustez_rows = []
for medida in MEDIDAS:
    for variante in VARIANTES:
        t3 = tablas[(medida, variante, P_MAIN)]
        sig3 = t3.loc[(t3["ic_low"] > 0) | (t3["ic_high"] < 0), "h"].astype(int).tolist()

        sobreviven = []
        for h in sig3:
            signo_p3 = np.sign(t3.loc[t3["h"] == h, "beta"].iloc[0])
            ok = True
            for p in P_ROBUSTEZ:
                tp = tablas[(medida, variante, p)]
                fila = tp.loc[tp["h"] == h]
                if fila.empty:
                    ok = False
                    continue
                sig_p = bool((fila["ic_low"] > 0).iloc[0] or (fila["ic_high"] < 0).iloc[0])
                signo_p = np.sign(fila["beta"].iloc[0])
                if not (sig_p and signo_p == signo_p3):
                    ok = False
            sobreviven.append((h, ok))

        h_sobreviven = [h for h, ok in sobreviven if ok]
        print(f"\n{medida}/{variante}: sig. p=3 -> {sig3 if sig3 else 'ninguno'} | "
              f"sobreviven a p=2 y p=9 -> {h_sobreviven if h_sobreviven else 'ninguno'}")
        robustez_rows.append({
            "medida": medida, "variante": variante,
            "h_sig_p3": sig3, "h_sobreviven_p2_p9": h_sobreviven,
        })

robustez_table = pd.DataFrame(robustez_rows)
robustez_csv = OUT / "robustez_p_horizontes.csv"
robustez_table.to_csv(robustez_csv, index=False)
print(f"\nGuardado: {robustez_csv}")

# ---------------------------------------------------------------------------
# Interpretacion de signo: RONI+ = Nino (se predice MENOS sequia, beta<0)
# ---------------------------------------------------------------------------
section("INTERPRETACION DE SIGNO (RONI+ = Nino, RONI- = Nina)")

print("""
Prediccion fisica (de la fase de diagnostico): mas RONI (Nino) -> MENOS
sequia nacional (beta esperado NEGATIVO); menos RONI (Nina) -> MAS sequia.
Se revisa si el signo DOMINANTE (el de mayor magnitud absoluta de beta_h,
entre h=0..18) de cada serie/variante es consistente con esa prediccion.
""")

resumen_rows = []
for medida in MEDIDAS:
    for variante in VARIANTES:
        t3 = tablas[(medida, variante, P_MAIN)]
        i_max = t3["beta"].abs().idxmax()
        h_dom, b_dom = int(t3.loc[i_max, "h"]), t3.loc[i_max, "beta"]
        signo_dom = "negativo" if b_dom < 0 else "positivo"
        consistente = b_dom < 0

        sig3 = t3.loc[(t3["ic_low"] > 0) | (t3["ic_high"] < 0), "h"].astype(int).tolist()
        r = robustez_table[(robustez_table.medida == medida) & (robustez_table.variante == variante)].iloc[0]
        sobreviven = r["h_sobreviven_p2_p9"]

        print(f"{medida}/{variante}: signo dominante {signo_dom} en h={h_dom} (beta={b_dom:.4f}) "
              f"-> {'CONSISTENTE' if consistente else 'NO consistente'} con la prediccion fisica "
              f"(Nino=menos sequia, beta<0)")

        resumen_rows.append({
            "medida": medida, "variante": variante, "h_pico": h_dom, "beta_pico": round(b_dom, 5),
            "signo_dominante": signo_dom, "consistente_con_fisica": consistente,
            "h_sig_p3": sig3, "h_sobreviven_robustez_p": sobreviven,
        })

resumen_table = pd.DataFrame(resumen_rows)
resumen_csv = OUT / "resumen_interpretacion.csv"
resumen_table.to_csv(resumen_csv, index=False)
print(f"\nGuardado: {resumen_csv}")

# ---------------------------------------------------------------------------
# Resumen final leido, por serie, con clasificacion honesta
# ---------------------------------------------------------------------------
section("RESUMEN FINAL POR SERIE (sin asimetria Nino/Nina -- paso siguiente)")

for medida in MEDIDAS:
    print(f"\n### {medida}")
    for variante in VARIANTES:
        r = resumen_table[(resumen_table.medida == medida) & (resumen_table.variante == variante)].iloc[0]
        t3 = tablas[(medida, variante, P_MAIN)]
        ic_width_mean = (t3["ic_high"] - t3["ic_low"]).mean()
        y_std = series_y[(medida, variante)].std()
        precision_ratio = ic_width_mean / y_std if y_std else np.nan

        sig_robustos = r["h_sobreviven_robustez_p"]
        if sig_robustos:
            clasificacion = "DETECTADO"
        elif not r["h_sig_p3"] and precision_ratio < 3:
            clasificacion = "NULO CON PRECISION"
        else:
            clasificacion = "INCONCLUSO"

        print(f"  [{variante}] signo dominante: {r['signo_dominante']} en h={r['h_pico']} "
              f"(beta={r['beta_pico']}) -- {'consistente' if r['consistente_con_fisica'] else 'NO consistente'} "
              f"con la fisica esperada")
        print(f"    Horizontes sig. p=3: {r['h_sig_p3'] or 'ninguno'} | "
              f"sobreviven p=2/p=9: {sig_robustos or 'ninguno'}")
        print(f"    Ancho medio IC95 / sd(serie): {precision_ratio:.2f}")
        print(f"    => CLASIFICACION: {clasificacion}")

print("""

No se estima asimetria Nino/Nina en este script -- ese es el paso
siguiente, solo si esta corrida simetrica muestra senal real (clasificacion
DETECTADO en al menos una serie/variante).
""")

