"""
Fase 2.d (superficie) - PASO 0: construccion y auditoria de las 6 series
nacionales de flujo (sup_sembrada_ha, sup_cosechada_ha, sup_siniestrada_ha x
ciclo OI, PV) que alimentaran la IRF de RONI -> superficie en
irf_superficie_02d.py.

Metodo B (fijado): para cada fecha_corte, la serie nacional es la SUMA de
los incrementos "_inc" (ya des-acumulados, ver avance_agricola) de las 32
entidades, ignorando NaN en la suma (skipna, sin min_count). Es distinto de
la fila "Nacional" que ya trae avance_panel_OI/PV.csv (esa se construyo
recalculando el des-acumulado sobre el nivel nacional ya sumado -Metodo A-;
aqui se excluye esa fila y se reconstruye por Metodo B tal como lo pide la
especificacion de esta fase).

Este script SOLO construye, audita y decide la transformacion por serie.
No estima ninguna IRF (eso esta en irf_superficie_02d.py).
"""
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.stattools import adfuller, kpss

BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / "inputs"
OUT = BASE / "outputs" / "irf_superficie"
OUT.mkdir(parents=True, exist_ok=True)

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

VARS = ["sup_sembrada_ha", "sup_cosechada_ha", "sup_siniestrada_ha"]
CICLOS = ["OI", "PV"]
SEP = "=" * 78


def section(title):
    print("\n" + SEP)
    print(title)
    print(SEP)


# ---------------------------------------------------------------------------
# 1. Carga y construccion nacional por Metodo B
# ---------------------------------------------------------------------------
section("1. CARGA Y CONSTRUCCION NACIONAL (METODO B: suma de _inc de las 32 entidades)")

raw = {}
for ciclo in CICLOS:
    df = pd.read_csv(INPUTS / f"avance_panel_{ciclo}.csv")
    df["fecha_corte"] = pd.to_datetime(df["fecha_corte"])
    df = df[df["entidad"] != "Nacional"].copy()
    raw[ciclo] = df

series_b = {}   # (var, ciclo) -> pd.Series indexada por fecha_corte
coverage = {}   # ciclo -> pd.Series de cobertura (%) indexada por fecha_corte

for ciclo in CICLOS:
    df = raw[ciclo]
    n_ent = df["entidad"].nunique()
    assert n_ent == 32, f"{ciclo}: se esperaban 32 entidades, hay {n_ent}"

    cov = (df.groupby("fecha_corte")["sup_sembrada_ha_inc"]
           .apply(lambda s: s.notna().sum()) / n_ent * 100).sort_index()
    coverage[ciclo] = cov

    for var in VARS:
        inc_col = var + "_inc"
        s = df.groupby("fecha_corte")[inc_col].sum(skipna=True).sort_index()
        s.index.name = "fecha_corte"
        series_b[(var, ciclo)] = s

    print(f"{ciclo}: {n_ent} entidades, {len(cov)} meses "
          f"({cov.index.min().date()} a {cov.index.max().date()}), "
          f"cobertura media {cov.mean():.1f}%")

# ---------------------------------------------------------------------------
# 2. Cobertura mensual
# ---------------------------------------------------------------------------
section("2. COBERTURA MENSUAL (% de 32 entidades con dato en _inc)")

full_coverage_windows = {}
for ciclo in CICLOS:
    cov = coverage[ciclo]
    low = cov[cov < 90]
    print(f"\n--- {ciclo} ---")
    print(f"Meses con cobertura <90%: {len(low)} de {len(cov)}")
    if len(low):
        print(low.round(1).to_string())

    zero_cov = cov[cov == 0]
    if len(zero_cov):
        print(f"AVISO: {len(zero_cov)} mes(es) con 0% de cobertura real -> el Metodo B "
              f"(ignora NaN en la suma, sin min_count) los deja en 0.0, no en NaN. Son "
              f"huecos totales de dato, NO ceros verdaderos de actividad. Fechas: "
              f"{list(zero_cov.index.date)}")
    else:
        print("Ningun mes con 0% de cobertura real (siempre hay al menos 1 entidad con dato).")

    full = cov == 100
    grp = (full != full.shift()).cumsum()
    blocks = [g for _, g in cov[full].groupby(grp[full])]
    if blocks:
        best = max(blocks, key=len)
        print(f"Ventana contigua mas larga con cobertura 100%: "
              f"{best.index.min().date()} a {best.index.max().date()} ({len(best)} meses)")
        full_coverage_windows[ciclo] = (best.index.min(), best.index.max())
    else:
        print("No hay ningun mes con cobertura 100%.")
        full_coverage_windows[ciclo] = None

# ---------------------------------------------------------------------------
# 3. Desestacionalizacion STL (period=12)
# ---------------------------------------------------------------------------
section("3. DESESTACIONALIZACION STL (period=12), serie = trend + resid")

deseason = {}
for (var, ciclo), s in series_b.items():
    s_full = s.asfreq("MS")
    n_missing = s_full.isna().sum()
    if n_missing:
        print(f"AVISO {var}/{ciclo}: {n_missing} mes(es) faltante(s) en la rejilla mensual "
              f"regular (no deberia pasar con Metodo B salvo 0% cobertura real).")
    res = STL(s_full, period=12, robust=True).fit()
    deseason_s = (res.trend + res.resid).rename(f"{var}_{ciclo}")
    deseason[(var, ciclo)] = deseason_s

print("STL ajustado para las 6 series (ver seccion 4 para estadisticos de cada una).")

# ---------------------------------------------------------------------------
# 3b. CORRECCION: STL en espacio log1p en vez de en nivel, para las series
# donde STL-en-nivel produjo excursiones negativas no triviales que habia
# que recortar antes de transformar (sup_siniestrada en ambos ciclos, y
# sup_sembrada/OI). El STL aditivo asume que la amplitud estacional no
# escala con el nivel; en una serie de superficie agricola eso no se
# sostiene (una temporada grande oscila mas que una chica), y por eso el
# STL-en-nivel "resta de mas" en meses bajos y cruza a negativo. Hacer
# log1p ANTES de STL (equivalente a una descomposicion multiplicativa) deja
# que esas excursiones ocurran en espacio-log, donde son perfectamente
# validas (solo significan "mas cerca de cero que lo tipico"), sin recortar
# nada. Las otras 3 series (sembrada/PV, cosechada/OI, cosechada/PV) no
# tuvieron ese problema y se mantienen con STL-en-nivel tal como en la
# corrida anterior.
# ---------------------------------------------------------------------------
section("3b. CORRECCION: STL EN ESPACIO LOG1P (orden invertido) PARA LAS SERIES AFECTADAS")

FIX_LOG1P_FIRST = {("sup_siniestrada_ha", "OI"), ("sup_siniestrada_ha", "PV"), ("sup_sembrada_ha", "OI")}

deseason_log1p = {}
for key in FIX_LOG1P_FIRST:
    var, ciclo = key
    s = series_b[key]
    n_leq_neg1 = int((s <= -1).sum())
    if n_leq_neg1:
        fechas_clip = s[s <= -1].index.date.tolist()
        valores_clip = s[s <= -1].round(2).tolist()
        print(f"{var}/{ciclo}: {n_leq_neg1} valor(es) crudo(s) <= -1 (log1p indefinido ahi) "
              f"-> se recortan a 0 ANTES de log1p (no son actividad real negativa, son ruido "
              f"de las 13 violaciones de monotonia ya documentadas en la des-acumulacion): "
              f"fechas={fechas_clip}, valores={valores_clip}")
        s = s.clip(lower=0)
    else:
        print(f"{var}/{ciclo}: 0 valores crudos <= -1, log1p aplicable sin recortar nada.")

    s_log1p = np.log1p(s).asfreq("MS")
    res = STL(s_log1p, period=12, robust=True).fit()
    deseason_log1p[key] = (res.trend + res.resid).rename(f"{var}_{ciclo}_log1p")

print("\nSTL re-ajustado en espacio log1p para las 3 series corregidas.")

# ---------------------------------------------------------------------------
# 4. Diagnostico ADF/KPSS y decision de transformacion por serie
# ---------------------------------------------------------------------------
section("4. DIAGNOSTICO ADF/KPSS Y DECISION DE TRANSFORMACION POR SERIE")


def run_adf(x):
    stat, pval, *_ = adfuller(x, autolag="AIC")
    return stat, pval


def run_kpss(x):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        stat, pval, *_ = kpss(x, regression="c", nlags="auto")
    return stat, pval


diag_rows = []
final_series = {}   # (var, ciclo) -> pd.Series ya transformada (para la IRF)

for ciclo in CICLOS:
    for var in VARS:
        key = (var, ciclo)

        if key in FIX_LOG1P_FIRST:
            # Pipeline corregido: log1p ANTES de STL (seccion 3b), sin
            # clipping posterior. Para siniestrada la serie ya queda lista
            # (nivel log1p desestacionalizado); para sembrada/OI se toma
            # ademas 1a diferencia para preservar la intencion original de
            # "log-diferencia" (aqui, log1p-diferencia, la unica forma
            # viable dado que el 38% de los meses crudos son ceros exactos).
            s = deseason_log1p[key].dropna()

            adf_stat, adf_p = run_adf(s)
            kpss_stat, kpss_p = run_kpss(s)
            adf_stationary = adf_p < 0.05
            kpss_stationary = kpss_p >= 0.05
            veredicto = ("COINCIDEN: estacionaria" if adf_stationary and kpss_stationary
                         else "COINCIDEN: no estacionaria" if not adf_stationary and not kpss_stationary
                         else "CONFLICTO")
            pct_zeros = float((s.abs() < 1e-9).mean() * 100)
            n_neg = int((s < 0).sum())

            if var == "sup_siniestrada_ha":
                serie_final = s
                forma = "log1p_luego_STL (nivel; orden corregido, sin clip)"
                motivo = ("regla fijada para siniestrada, corregida: log1p ANTES de STL "
                          "(evita recortar excursiones negativas post-STL; ver seccion 3b)")
            else:  # sup_sembrada_ha / OI
                serie_final = s.diff().dropna()
                forma = "log1p_luego_STL_diferencia (orden corregido)"
                motivo = ("log-diferencia pedida; log() directo era inviable (38% de meses "
                          "crudos son cero exacto) incluso antes del problema de STL -> se usa "
                          "log1p ANTES de STL y luego se toma 1a diferencia (log1p-diferencia)")

            final_series[key] = serie_final
            diag_rows.append({
                "variable": var, "ciclo": ciclo, "n": len(s),
                "ADF_stat": round(adf_stat, 4), "ADF_p": round(adf_p, 4),
                "KPSS_stat": round(kpss_stat, 4), "KPSS_p": round(kpss_p, 4),
                "veredicto": veredicto, "pct_zeros": round(pct_zeros, 2), "n_negativos": n_neg,
                "forma_elegida": forma, "motivo": motivo,
            })
            print(f"\n{var} / {ciclo}: ADF p={adf_p:.4f} | KPSS p={kpss_p:.4f} [{veredicto}] "
                  f"| %zeros={pct_zeros:.1f}% | n_neg={n_neg}")
            print(f"  -> forma elegida: {forma}")
            print(f"     motivo: {motivo}")
            continue

        s = deseason[key].dropna()

        adf_stat, adf_p = run_adf(s)
        kpss_stat, kpss_p = run_kpss(s)
        adf_stationary = adf_p < 0.05
        kpss_stationary = kpss_p >= 0.05
        if adf_stationary and kpss_stationary:
            veredicto = "COINCIDEN: estacionaria"
        elif (not adf_stationary) and (not kpss_stationary):
            veredicto = "COINCIDEN: no estacionaria"
        else:
            veredicto = "CONFLICTO"

        pct_zeros = float((s.abs() < 1e-9).mean() * 100)
        n_neg = int((s < 0).sum())

        if adf_stationary and kpss_stationary:
            forma = "nivel_desestacionalizado"
            serie_final = s
            motivo = "estacionaria en nivel desestacionalizado (ADF y KPSS coinciden)"
        elif (not adf_stationary) and (not kpss_stationary):
            if (s <= 0).any():
                forma = "nivel_desestacionalizado (log-diferencia pedida pero inviable)"
                serie_final = s
                motivo = (f"no estacionaria segun ADF/KPSS, pero la serie tiene "
                          f"{(s <= 0).sum()} valor(es) <=0 -> no se puede tomar log; "
                          f"se usa el nivel desestacionalizado como fallback documentado")
            else:
                forma = "log_diferencia"
                serie_final = np.log(s).diff().dropna()
                motivo = "no estacionaria en nivel (ADF y KPSS coinciden) -> log-diferencia"
        else:
            # conflicto: se usa el veredicto de ADF como desempate (misma
            # convencion que diagnostico_02d.py para IGAE)
            if adf_stationary:
                forma = "nivel_desestacionalizado"
                serie_final = s
                motivo = "CONFLICTO ADF/KPSS -> desempate por ADF (estacionaria)"
            elif (s > 0).all():
                forma = "log_diferencia"
                serie_final = np.log(s).diff().dropna()
                motivo = "CONFLICTO ADF/KPSS -> desempate por ADF (no estacionaria) -> log-diferencia"
            else:
                forma = "nivel_desestacionalizado (log-diferencia pedida pero inviable)"
                serie_final = s
                motivo = "CONFLICTO ADF/KPSS, ADF no-estacionaria, pero serie con valores <=0 -> fallback a nivel"

        final_series[key] = serie_final
        diag_rows.append({
            "variable": var, "ciclo": ciclo, "n": len(s),
            "ADF_stat": round(adf_stat, 4), "ADF_p": round(adf_p, 4),
            "KPSS_stat": round(kpss_stat, 4), "KPSS_p": round(kpss_p, 4),
            "veredicto": veredicto, "pct_zeros": round(pct_zeros, 2), "n_negativos": n_neg,
            "forma_elegida": forma, "motivo": motivo,
        })
        print(f"\n{var} / {ciclo}: ADF p={adf_p:.4f} | KPSS p={kpss_p:.4f} [{veredicto}] "
              f"| %zeros={pct_zeros:.1f}% | n_neg={n_neg}")
        print(f"  -> forma elegida: {forma}")
        print(f"     motivo: {motivo}")

diag_table = pd.DataFrame(diag_rows)
diag_csv = OUT / "00_diagnostico_transformacion.csv"
diag_table.to_csv(diag_csv, index=False)
print(f"\nGuardado: {diag_csv}")

# ---------------------------------------------------------------------------
# 5. Alinear RONI con fecha_corte y restringir a ventana de solape (por serie)
# ---------------------------------------------------------------------------
section("5. ALINEACION CON RONI Y VENTANA DE SOLAPE POR SERIE")

roni_raw = pd.read_csv(INPUTS / "roni_tidy.csv")
roni_raw["date_approx"] = pd.to_datetime(roni_raw["date_approx"])
roni = roni_raw.set_index("date_approx").sort_index()["roni"]
roni.index.name = "fecha_corte"

aligned = {}
window_rows = []
for key, s in final_series.items():
    var, ciclo = key
    win_start = max(s.index.min(), roni.index.min())
    win_end = min(s.index.max(), roni.index.max())
    s_win = s.loc[win_start:win_end]
    roni_win = roni.loc[win_start:win_end]
    aligned[key] = s_win
    window_rows.append({
        "variable": var, "ciclo": ciclo,
        "ventana_inicio": win_start.date(), "ventana_fin": win_end.date(),
        "n_obs_serie": len(s_win),
    })
    print(f"{var}/{ciclo}: ventana {win_start.date()} a {win_end.date()} (n={len(s_win)})")

window_table = pd.DataFrame(window_rows)
window_csv = OUT / "00_ventanas_por_serie.csv"
window_table.to_csv(window_csv, index=False)
print(f"\nGuardado: {window_csv}")

# ---------------------------------------------------------------------------
# 6. Exportar series finales (transformadas, sin alinear a una ventana comun -
#    cada columna conserva su propio rango; el script de IRF hace dropna por
#    horizonte, igual que en irf_base_simetrica.py)
# ---------------------------------------------------------------------------
section("6. EXPORTAR SERIES FINALES Y RONI")

out_df = pd.DataFrame({f"{var}_{ciclo}": s for (var, ciclo), s in final_series.items()})
out_df["roni"] = roni.reindex(out_df.index)
out_df.index.name = "fecha_corte"
series_csv = OUT / "00_series_finales.csv"
out_df.to_csv(series_csv)
print(f"Guardado: {series_csv}  (columnas: {list(out_df.columns)})")

cov_df = pd.DataFrame(coverage)
cov_csv = OUT / "00_cobertura_mensual.csv"
cov_df.to_csv(cov_csv)
print(f"Guardado: {cov_csv}")
