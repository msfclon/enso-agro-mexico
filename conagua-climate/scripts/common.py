"""Utilidades compartidas por los scripts de descarga, procesamiento y resumen."""

import logging
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

# --- Rutas del proyecto -----------------------------------------------------

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"
OUTPUT_DIR = ROOT_DIR / "output"
LOG_DIR = ROOT_DIR / "logs"

# --- Configuración de la fuente CONAGUA/SMN ---------------------------------

BASE_DOMAIN = "https://smn.conagua.gob.mx"
# Path sin codificar; los acentos y espacios se codifican al construir la URL.
# {carpeta} es la subcarpeta de la variable en el servidor (TMED, PREC, ...).
PDF_PATH_TEMPLATE = "/tools/DATA/Climatología/Pronóstico climático/Temperatura y Lluvia/{carpeta}/{anio}.pdf"

YEAR_START = 1985
YEAR_END = 2026  # inclusive

MESES = {
    "Ene": 1,
    "Feb": 2,
    "Mar": 3,
    "Abr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Ago": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dic": 12,
}


@dataclass(frozen=True)
class Variable:
    """Describe una variable climática publicada por CONAGUA/SMN (temperatura, precipitación, ...)."""

    clave: str          # "tmed" / "prec"
    carpeta_pdf: str    # subcarpeta en la URL del PDF: "TMED" / "PREC"
    raw_dir: Path        # carpeta donde se guardan los PDFs descargados
    columna: str         # nombre de la columna de valor en el CSV tidy
    prefijo: str         # prefijo usado en las columnas de la descomposición STL
    unidad: str          # unidad física, para etiquetas de ejes ("°C", "mm")
    nombre: str          # nombre legible, para títulos ("Temperatura media", "Precipitación")
    tidy_csv: str         # output/{tidy_csv}
    historico_csv: str    # output/{historico_csv}
    desest_csv: str       # output/{desest_csv}
    grafica_stl: str      # output/{grafica_stl}
    clasificado_csv: str      # output/{clasificado_csv}: tidy + fase_enso + estacion
    promedios_enso_csv: str   # output/{promedios_enso_csv}: promedio por estado x estacion x fase_enso
    anomalias_enso_csv: str   # output/{anomalias_enso_csv}: anomalías Niño/Niña vs. Neutral


VARIABLES = {
    "tmed": Variable(
        clave="tmed",
        carpeta_pdf="TMED",
        raw_dir=RAW_DIR,
        columna="temp_media",
        prefijo="temp",
        unidad="°C",
        nombre="Temperatura media",
        tidy_csv="tmed_tidy.csv",
        historico_csv="tmed_historico.csv",
        desest_csv="tmed_promedio_desestacionalizado.csv",
        grafica_stl="temperatura_nacional_stl.png",
        clasificado_csv="tmed_clasificado.csv",
        promedios_enso_csv="promedios_tmed_enso.csv",
        anomalias_enso_csv="anomalias_tmed_enso.csv",
    ),
    "prec": Variable(
        clave="prec",
        carpeta_pdf="PREC",
        raw_dir=RAW_DIR / "prec",
        columna="precipitacion",
        prefijo="prec",
        unidad="mm",
        nombre="Precipitación",
        tidy_csv="prec_tidy.csv",
        historico_csv="prec_historico.csv",
        desest_csv="prec_promedio_desestacionalizado.csv",
        grafica_stl="precipitacion_nacional_stl.png",
        clasificado_csv="prec_clasificado.csv",
        promedios_enso_csv="promedios_prec_enso.csv",
        anomalias_enso_csv="anomalias_prec_enso.csv",
    ),
}


def build_pdf_url(anio: int, variable: Variable) -> str:
    """Construye la URL del PDF de un año/variable, codificando solo el path (no el dominio)."""
    path = PDF_PATH_TEMPLATE.format(carpeta=variable.carpeta_pdf, anio=anio)
    # safe="/" para no codificar las diagonales del path.
    encoded_path = quote(path, safe="/")
    return BASE_DOMAIN + encoded_path


def raw_pdf_path(anio: int, variable: Variable) -> Path:
    return variable.raw_dir / f"{anio}.pdf"


def years_range():
    return range(YEAR_START, YEAR_END + 1)


def ensure_dirs():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    for variable in VARIABLES.values():
        variable.raw_dir.mkdir(parents=True, exist_ok=True)


def get_logger(name: str, log_file: str) -> logging.Logger:
    """Logger que escribe a archivo (logs/{log_file}) y a consola."""
    ensure_dirs()
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")

    file_handler = logging.FileHandler(LOG_DIR / log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger
