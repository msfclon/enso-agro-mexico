"""Orquestador: corre download -> process -> events en orden, para todas las
variables de common.VARIABLES (temperatura media y precipitación).

Uso:
    python scripts/run_all.py                # descarga, procesa y resume
    python scripts/run_all.py --no-download   # omite la descarga (usa PDFs ya guardados)
"""

import argparse

import download
import events
import process
from common import get_logger

logger = get_logger("run_all", "run_all.log")


def main():
    parser = argparse.ArgumentParser(description="Pipeline de temperatura media y precipitación CONAGUA/SMN")
    parser.add_argument(
        "--no-download",
        action="store_true",
        help="omite la descarga de PDFs y usa los archivos ya presentes en data/raw/",
    )
    args = parser.parse_args()

    if args.no_download:
        logger.info("Paso 1/3: descarga omitida (--no-download).")
    else:
        logger.info("Paso 1/3: descargando PDFs (temperatura y precipitación)...")
        download.main()

    logger.info("Paso 2/3: procesando PDFs a formato tidy (temperatura y precipitación)...")
    process.main()

    logger.info("Paso 3/3: calculando promedio histórico (temperatura y precipitación)...")
    events.main()

    logger.info("Pipeline completo.")


if __name__ == "__main__":
    main()
