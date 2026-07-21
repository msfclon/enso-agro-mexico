"""Descarga los PDFs históricos de CONAGUA/SMN (temperatura media y precipitación).

Para cada variable en common.VARIABLES, recorre los años YEAR_START..YEAR_END,
construye la URL de cada PDF y lo guarda en variable.raw_dir/{anio}.pdf
(data/raw/{anio}.pdf para temperatura, data/raw/prec/{anio}.pdf para
precipitación). Si el archivo ya existe se omite. Si el servidor responde
404, se registra en el log y se continúa.
"""

import requests

from common import Variable, VARIABLES, build_pdf_url, ensure_dirs, get_logger, raw_pdf_path, years_range

TIMEOUT_SEGUNDOS = 30
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}

logger = get_logger("download", "download.log")


def descargar_pdf(anio: int, session: requests.Session, variable: Variable) -> bool:
    """Descarga el PDF de un año/variable si no existe. Devuelve True si quedó disponible."""
    destino = raw_pdf_path(anio, variable)

    if destino.exists():
        logger.info(f"[{variable.clave}] {anio}: ya existe en {destino}, se omite descarga.")
        return True

    url = build_pdf_url(anio, variable)
    try:
        respuesta = session.get(url, headers=HEADERS, timeout=TIMEOUT_SEGUNDOS)
    except requests.RequestException as error:
        logger.error(f"[{variable.clave}] {anio}: error de conexión al solicitar {url} -> {error}")
        return False

    if respuesta.status_code == 404:
        logger.warning(f"[{variable.clave}] {anio}: PDF no disponible (404) en {url}")
        return False

    if respuesta.status_code != 200:
        logger.error(f"[{variable.clave}] {anio}: respuesta inesperada {respuesta.status_code} en {url}")
        return False

    destino.write_bytes(respuesta.content)
    logger.info(f"[{variable.clave}] {anio}: descargado correctamente ({len(respuesta.content)} bytes) -> {destino}")
    return True


def descargar_variable(variable: Variable, session: requests.Session):
    descargados, faltantes = [], []
    for anio in years_range():
        if descargar_pdf(anio, session, variable):
            descargados.append(anio)
        else:
            faltantes.append(anio)

    logger.info(
        f"[{variable.clave}] Resumen: {len(descargados)} PDFs disponibles, {len(faltantes)} no disponibles."
    )
    if faltantes:
        logger.info(f"[{variable.clave}] Años sin PDF: {faltantes}")


def main():
    ensure_dirs()
    session = requests.Session()

    for variable in VARIABLES.values():
        descargar_variable(variable, session)


if __name__ == "__main__":
    main()
