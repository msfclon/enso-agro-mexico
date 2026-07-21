"""Extrae las tablas de CONAGUA/SMN de los PDFs y genera un CSV tidy por variable.

Para cada variable en common.VARIABLES (temperatura media, precipitación) y
cada PDF en variable.raw_dir/ se localiza la tabla de datos (una fila por
entidad federativa + fila "Nacional") x 14 columnas (Estado, Ene..Dic,
Anual), se limpia y se convierte a formato largo: año | estado | mes |
variable.columna (mes como entero 1-12).
La columna "Anual" no forma parte del formato tidy (no es un mes) y se
descarta. El resultado consolidado de cada variable se guarda en
output/{variable.tidy_csv}.
"""

import re

import pandas as pd
import pdfplumber

from common import MESES, OUTPUT_DIR, VARIABLES, Variable, ensure_dirs, get_logger

logger = get_logger("process", "process.log")


def _normalizar_encabezado(celda: str) -> str:
    """Normaliza el texto de una celda de encabezado a las primeras 3 letras, formato título."""
    if not celda:
        return ""
    return celda.strip()[:3].title()


def _es_tabla_datos(tabla) -> bool:
    """Heurística: la tabla es válida si su encabezado contiene 'Estado' y meses conocidos."""
    if not tabla or len(tabla) < 2:
        return False
    encabezado = [(c or "").strip().lower() for c in tabla[0]]
    tiene_estado = any(h.startswith("estado") or h.startswith("entidad") for h in encabezado)
    meses_encontrados = sum(1 for c in tabla[0] if _normalizar_encabezado(c) in MESES)
    return tiene_estado and meses_encontrados >= 6


def extraer_tabla(pdf_path):
    """Busca en todas las páginas del PDF la tabla de datos por estado."""
    with pdfplumber.open(pdf_path) as pdf:
        for pagina in pdf.pages:
            for tabla in pagina.extract_tables():
                if _es_tabla_datos(tabla):
                    return tabla
    return None


def _parsear_valor(valor):
    """Convierte el texto de una celda a float; vacío o no numérico -> NaN."""
    if valor is None:
        return float("nan")
    valor = valor.strip()
    if valor in {"", "-", "N/D", "ND", "S/D"}:
        return float("nan")
    valor = valor.replace(",", ".")
    try:
        return float(valor)
    except ValueError:
        return float("nan")


def parsear_tabla(tabla, anio: int, columna: str) -> pd.DataFrame:
    """Convierte la tabla cruda (lista de listas) al formato largo/tidy."""
    encabezado = tabla[0]
    columnas_mes = {}
    for idx, celda in enumerate(encabezado):
        clave = _normalizar_encabezado(celda)
        if clave in MESES:
            columnas_mes[idx] = MESES[clave]

    registros = []
    for fila in tabla[1:]:
        if not fila or not fila[0]:
            continue
        estado = fila[0].strip()
        if not estado:
            continue
        # Normaliza espacios internos duplicados (saltos de línea dentro de celdas, etc.)
        estado = re.sub(r"\s+", " ", estado)

        for idx, mes in columnas_mes.items():
            valor = fila[idx] if idx < len(fila) else None
            registros.append(
                {
                    "anio": anio,
                    "estado": estado,
                    "mes": mes,
                    columna: _parsear_valor(valor),
                }
            )

    return pd.DataFrame(registros, columns=["anio", "estado", "mes", columna])


def procesar_pdf(pdf_path, columna: str) -> pd.DataFrame:
    """Extrae y parsea un único PDF; devuelve DataFrame vacío si falla."""
    match = re.match(r"(\d{4})\.pdf$", pdf_path.name)
    if not match:
        logger.warning(f"Nombre de archivo inesperado, se omite: {pdf_path.name}")
        return pd.DataFrame(columns=["anio", "estado", "mes", columna])

    anio = int(match.group(1))
    tabla = extraer_tabla(pdf_path)
    if tabla is None:
        logger.error(f"{anio}: no se encontró una tabla de datos reconocible en {pdf_path}")
        return pd.DataFrame(columns=["anio", "estado", "mes", columna])

    df = parsear_tabla(tabla, anio, columna)
    logger.info(f"{anio}: {df['estado'].nunique()} estados x {df['mes'].nunique()} meses extraídos.")
    return df


def procesar_variable(variable: Variable):
    pdfs = sorted(variable.raw_dir.glob("*.pdf"))
    if not pdfs:
        logger.warning(f"No se encontraron PDFs en {variable.raw_dir}. Ejecuta primero download.py.")
        return

    logger.info(f"[{variable.clave}] Procesando {len(pdfs)} PDFs desde {variable.raw_dir}")
    dataframes = [procesar_pdf(pdf, variable.columna) for pdf in pdfs]
    tidy = pd.concat(dataframes, ignore_index=True)
    tidy = tidy.sort_values(["anio", "estado", "mes"]).reset_index(drop=True)

    salida = OUTPUT_DIR / variable.tidy_csv
    tidy.to_csv(salida, index=False, encoding="utf-8-sig")
    logger.info(f"[{variable.clave}] Guardado {len(tidy)} registros en {salida}")


def main():
    ensure_dirs()
    for variable in VARIABLES.values():
        procesar_variable(variable)


if __name__ == "__main__":
    main()
