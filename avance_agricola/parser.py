"""
Parser de data/raw/*.xls (HTML disfrazado de xls, ver scraper.py) -> panel tidy
en data/processed/avance_panel.csv. No toca data/raw/.

Cada archivo trae uno o dos bloques "Ano agricola: XXXX", cada uno con su propia
tabla de 32 entidades + Total (confirmado en inspeccion: Ene-Mar y Oct-Dic de OI
traen 2 anadas, igual el mes de transicion de PV; el resto trae 1). Regla: de las
anadas presentes en el archivo se usa la de anio MAXIMO -- no se codifican reglas
por mes, se lee lo que el archivo realmente trae y se toma el max().
"""

import html
import re
from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).resolve().parent / "data" / "raw"
PROCESSED_DIR = Path(__file__).resolve().parent / "data" / "processed"

FILENAME_RE = re.compile(r"^(\d{4})-(\d{2})_Nacional_(OI|PV)_(Riego|Temporal)\.xls$")

# Cada bloque = encabezado "Ano agricola: XXXX" seguido de su <table id="Resultados-reporte">.
BLOCK_RE = re.compile(
    r'A&ntilde;o agr&iacute;cola:</strong>\s*(\d{4}).*?'
    r'<table[^>]*id="Resultados-reporte"[^>]*>(.*?)</table>',
    re.DOTALL,
)

# Filas de entidad: <td>N</td><td>Nombre</td><td class="tdNum">sembrada</td>
# <td class="tdNum">cosechada</td><td class="tdNum">siniestrada</td>
ENTIDAD_ROW_RE = re.compile(
    r"<tr>\s*<td>\d+</td>\s*<td>([^<]+)</td>\s*"
    r'<td class="tdNum">([^<]+)</td>\s*'
    r'<td class="tdNum">([^<]+)</td><td class="tdNum">([^<]+)</td>',
    re.DOTALL,
)

# Fila Total: usa <th> en vez de <td>.
TOTAL_ROW_RE = re.compile(
    r'<tr><th colspan="2">Total</th>\s*'
    r'<th class="tdNum">([^<]+)</th>\s*'
    r'<th class="tdNum">([^<]+)</th><th class="tdNum">([^<]+)</th>',
    re.DOTALL,
)

TOTAL_TOLERANCE_HA = 1.0
COLUMNS = [
    "fecha_corte", "anio_agricola", "ciclo", "modalidad", "entidad",
    "sup_sembrada_ha", "sup_cosechada_ha", "sup_siniestrada_ha", "n_bloques",
]


def to_float(raw_num):
    return float(raw_num.strip().replace(",", ""))


def parse_file(path, warnings):
    """Devuelve (rows, n_bloques) para un archivo. n_bloques es None si no se
    pudo determinar (archivo irreconocible)."""
    m = FILENAME_RE.match(path.name)
    if not m:
        warnings.append((path.name, "nombre_no_reconocido", ""))
        return [], None

    year, month, ciclo, modalidad = m.groups()
    fecha_corte = f"{year}-{month}-01"

    raw = path.read_text(encoding="utf-8", errors="strict")
    blocks = BLOCK_RE.findall(raw)
    if not blocks:
        warnings.append((path.name, "sin_bloques_ano_agricola", ""))
        return [], 0

    n_bloques = len(blocks)
    anio_elegido, tabla_html = max(blocks, key=lambda b: int(b[0]))

    filas_entidad = ENTIDAD_ROW_RE.findall(tabla_html)
    if not filas_entidad:
        warnings.append((path.name, "sin_filas_entidad", f"anio_elegido={anio_elegido}"))
        return [], n_bloques
    # Menos de 32 filas NO es una anomalia: el sitio omite entidades sin
    # actividad en ese ciclo x modalidad (ej. OI+Temporal casi no aplica en la
    # mayoria de los estados, por ser un ciclo predominantemente de riego).
    # Confirmado con la validacion de Total mas abajo: en los ~250 archivos con
    # <32 filas, la suma de filas presentes SIEMPRE cuadra con el Total del
    # archivo -- no falta ninguna fila, esos estados simplemente no aparecen.

    rows = []
    suma = {"sembrada": 0.0, "cosechada": 0.0, "siniestrada": 0.0}
    for entidad_raw, sembrada_raw, cosechada_raw, siniestrada_raw in filas_entidad:
        sembrada = to_float(sembrada_raw)
        cosechada = to_float(cosechada_raw)
        siniestrada = to_float(siniestrada_raw)
        suma["sembrada"] += sembrada
        suma["cosechada"] += cosechada
        suma["siniestrada"] += siniestrada
        rows.append({
            "fecha_corte": fecha_corte,
            "anio_agricola": int(anio_elegido),
            "ciclo": ciclo,
            "modalidad": modalidad,
            "entidad": html.unescape(entidad_raw.strip()),
            "sup_sembrada_ha": sembrada,
            "sup_cosechada_ha": cosechada,
            "sup_siniestrada_ha": siniestrada,
            "n_bloques": n_bloques,
        })

    total_match = TOTAL_ROW_RE.search(tabla_html)
    if total_match is None:
        warnings.append((path.name, "sin_fila_total", f"anio_elegido={anio_elegido}"))
    else:
        totales = {
            "sembrada": to_float(total_match.group(1)),
            "cosechada": to_float(total_match.group(2)),
            "siniestrada": to_float(total_match.group(3)),
        }
        desajustes = {
            k: (totales[k], suma[k])
            for k in totales
            if abs(totales[k] - suma[k]) > TOTAL_TOLERANCE_HA
        }
        if desajustes:
            detalle = "; ".join(f"{k}: total={t:.2f} suma32={s:.2f}" for k, (t, s) in desajustes.items())
            warnings.append((path.name, "total_no_cuadra", f"anio_elegido={anio_elegido}; {detalle}"))

    return rows, n_bloques


def materialize_grid(panel):
    """Expande el panel a la rejilla completa fecha_corte x ciclo x modalidad x
    las 32 entidades. Las entidades sin fila en el archivo original (el sitio
    las omite cuando no tienen actividad en ese ciclo x modalidad, ver
    parse_file) quedan en NaN en las 3 columnas de superficie -- nunca en 0,
    para no confundir "sin actividad reportada" con "sembro pero no cosecho".
    anio_agricola y n_bloques son propiedades del archivo/combo, no de la
    entidad, asi que se preservan sin NaN en las filas materializadas."""
    combos = (
        panel[["fecha_corte", "ciclo", "modalidad", "anio_agricola", "n_bloques"]]
        .drop_duplicates(subset=["fecha_corte", "ciclo", "modalidad"])
        .reset_index(drop=True)
    )
    entidades = sorted(panel["entidad"].unique())

    grid = combos.merge(pd.DataFrame({"entidad": entidades}), how="cross")
    full = grid.merge(
        panel[["fecha_corte", "ciclo", "modalidad", "entidad",
               "sup_sembrada_ha", "sup_cosechada_ha", "sup_siniestrada_ha"]],
        on=["fecha_corte", "ciclo", "modalidad", "entidad"],
        how="left",
    )
    full = full[COLUMNS].sort_values(["fecha_corte", "ciclo", "modalidad", "entidad"]).reset_index(drop=True)

    presencia = full.groupby(["fecha_corte", "ciclo", "modalidad"])["sup_sembrada_ha"].apply(lambda s: s.notna().sum())
    cobertura = presencia.reset_index(name="n_entidades_presentes")
    cobertura["n_entidades_ausentes"] = len(entidades) - cobertura["n_entidades_presentes"]

    ausentes = (
        full[full["sup_sembrada_ha"].isna()]
        .groupby(["fecha_corte", "ciclo", "modalidad"])["entidad"]
        .apply(lambda s: ", ".join(sorted(s)))
        .reset_index(name="entidades_ausentes")
    )
    cobertura = cobertura.merge(ausentes, on=["fecha_corte", "ciclo", "modalidad"], how="left")
    cobertura["entidades_ausentes"] = cobertura["entidades_ausentes"].fillna("")
    cobertura = cobertura.sort_values(["fecha_corte", "ciclo", "modalidad"]).reset_index(drop=True)

    return full, cobertura


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(RAW_DIR.glob("*.xls"))
    print(f"Archivos .xls encontrados en {RAW_DIR}: {len(files)}")

    all_rows = []
    warnings = []
    n_bloques_por_archivo = {}
    for path in files:
        rows, n_bloques = parse_file(path, warnings)
        all_rows.extend(rows)
        n_bloques_por_archivo[path.name] = n_bloques

    panel_sparse = pd.DataFrame(all_rows, columns=COLUMNS)
    panel_sparse = panel_sparse.sort_values(["fecha_corte", "ciclo", "modalidad", "entidad"]).reset_index(drop=True)
    n_filas_sparse = len(panel_sparse)

    panel, cobertura = materialize_grid(panel_sparse)

    panel_path = PROCESSED_DIR / "avance_panel.csv"
    panel.to_csv(panel_path, index=False, encoding="utf-8")

    cobertura_path = PROCESSED_DIR / "cobertura_entidades.csv"
    cobertura.to_csv(cobertura_path, index=False, encoding="utf-8")

    warn_path = PROCESSED_DIR / "parse_warnings.csv"
    warn_df = pd.DataFrame(warnings, columns=["filename", "motivo", "detalle"])
    warn_df.to_csv(warn_path, index=False, encoding="utf-8")

    # ---- reporte ----
    n_multi = sum(1 for n in n_bloques_por_archivo.values() if n and n > 1)
    n_nan = int(panel["sup_sembrada_ha"].isna().sum())
    n_agregadas = len(panel) - n_filas_sparse
    print(f"\nFilas en el panel sin materializar (solo entidades con datos): {n_filas_sparse}")
    print(f"Filas en el panel materializado (rejilla completa 32 entidades x combo): {len(panel)}")
    print(f"Filas agregadas por la materializacion: {n_agregadas} (deberian ser todas NaN)")
    print(f"Filas con las 3 columnas de superficie en NaN: {n_nan} "
          f"({'OK, coincide con las agregadas' if n_nan == n_agregadas else 'DESAJUSTE -- revisar'})")
    if not panel.empty:
        print(f"Cobertura fecha_corte: {panel['fecha_corte'].min()} a {panel['fecha_corte'].max()}")
        print(f"Combos fecha_corte x ciclo x modalidad distintos: {cobertura.shape[0]}")
    print(f"Archivos con n_bloques > 1: {n_multi} de {len(files)}")
    print(f"Warnings de validacion (Total no cuadra / estructura rara): {len(warn_df)}")
    if not warn_df.empty:
        print(warn_df["motivo"].value_counts().to_string())
    print(f"\nPanel escrito en: {panel_path}")
    print(f"Cobertura de entidades por combo escrita en: {cobertura_path}")
    print(f"Warnings escritos en: {warn_path}")


if __name__ == "__main__":
    main()
