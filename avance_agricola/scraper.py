"""
Scraper para "Avance de Siembras y Cosechas" (SIAP/SADER).
https://nube.agricultura.gob.mx/avance_agricola/

Recorre anio x mes x ciclo(OI,PV) x modalidad(Riego,Temporal) con entidad=Nacional
fijo -- un solo reporte con entidad=Nacional trae las 32 entidades como filas, con
los mismos valores exactos que pedir cada entidad por separado (verificado en la
inspeccion), asi que no hace falta iterar las 32 entidades una por una -- y
cultivo=Resumen cultivos fijo.

Los filtros viajan por sesion via POSTs asincronos de xajax; reporte.php no acepta
parametros, lee lo ultimo que la sesion tenga guardado. Por eso cada cambio de
select espera su respuesta xajax antes de tocar el siguiente, y "Consultar"
(reporte()) se dispara siempre antes de "Generar" (descargarExcel()) para que la
sesion tenga el combo completo (modalidad y cultivo solo viajan al servidor dentro
de xajax_reporte, no tienen su propio xajax_ por cambio de select).
"""

import argparse
import csv
import logging
import os
import random
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

BASE_URL = "https://nube.agricultura.gob.mx/avance_agricola/"
RAW_DIR = Path(__file__).resolve().parent / "data" / "raw"

SEL_ANIO = "#anioagric"
SEL_MES = "#mesagric"
SEL_CICLO = "#cicloProd"
SEL_MODALIDAD = "#modalidad"
SEL_ENTIDAD = "#entidad"
SEL_CULTIVO = "#cultivo"

ENTIDAD_NACIONAL = "0"
CULTIVO_RESUMEN = "0"
CICLOS = [("1", "OI"), ("2", "PV")]
MODALIDADES = [("1", "Riego"), ("2", "Temporal")]

# xajax function(s) that a given select's onchange fires (POST body carries
# "xajax=<fnName>"). Waiting for these specific responses -- instead of trusting
# Playwright's generic networkidle -- is what fixes the race described below.
EXPECTED_FNS = {
    SEL_ANIO: ["llenaMes", "llenaCultivo"],
    SEL_MES: ["llenaCultivo"],
    SEL_CICLO: ["llenaCultivo"],
    # entidad's onchange (llenaDisMun) also fires llenaDistrito/cargaMuni/
    # llenaUnidMed/llenaVariedad, but those only affect the distrito/municipio/
    # unidMed/variedad drop-downs we never touch (opcionDDRMpio stays fixed on
    # "Por Entidad Federativa"). Only llenaCultivo affects state we care about
    # (keeping cultivo on "Resumen cultivos"), and waiting on the other four
    # needlessly made this call flaky/slow.
    SEL_ENTIDAD: ["llenaCultivo"],
}

MAX_RETRIES = 3
BACKOFF_SECONDS = [3, 8, 20]
POLITE_DELAY = (1.0, 2.5)
YEAR_CHANGE_DELAY = (3.0, 5.0)
XAJAX_TIMEOUT_MS = 20000
REPORTE_TIMEOUT_MS = 30000
DOWNLOAD_TIMEOUT_MS = 20000


class LimitReached(Exception):
    pass


def setup_logger():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("scraper")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
    fh = logging.FileHandler(RAW_DIR / "scraper.log", encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)
    ch = logging.StreamHandler()
    ch.setFormatter(fmt)
    logger.addHandler(ch)
    return logger


def attach_xajax_logger(page):
    """Registra cada respuesta xajax (POST con body 'xajax=<fn>&...') en
    page.xajax_log como (fn, timestamp). Esto es lo que permite esperar la
    respuesta *especifica* de una funcion en vez de confiar en networkidle."""
    page.xajax_log = []

    def on_response(response):
        request = response.request
        if request.method != "POST":
            return
        post_data = request.post_data or ""
        if "xajax=" not in post_data:
            return
        fn = post_data.split("xajax=", 1)[1].split("&", 1)[0]
        page.xajax_log.append((fn, time.time()))

    page.on("response", on_response)


def clear_stuck_overlay(page):
    try:
        page.wait_for_selector("div.blockUI.blockOverlay", state="hidden", timeout=3000)
    except PlaywrightTimeoutError:
        pass
    # startLoad()/stopLoad() en este sitio dependen del evento global ajaxStop de
    # jQuery, pero xajax dispara XMLHttpRequest crudo (no pasa por $.ajax), asi que
    # ese overlay a veces se queda pegado. Se fuerza a cerrar si sigue presente.
    if page.evaluate("() => document.querySelectorAll('div.blockUI.blockOverlay').length"):
        page.evaluate(
            "() => { if (window.jQuery && jQuery.unblockUI) { jQuery.unblockUI(); } "
            "document.querySelectorAll('div.blockUI').forEach(e => e.remove()); }"
        )


def wait_for_xajax(page, expected_fns, marker, timeout_ms=XAJAX_TIMEOUT_MS):
    """Espera a que TODAS las funciones en expected_fns hayan respondido desde
    'marker' (un indice en page.xajax_log tomado justo antes de disparar la
    accion). xajax parece encolar/serializar sus llamadas: en pruebas,
    networkidle a veces se resolvia en un hueco entre peticiones encoladas,
    antes de que la respuesta real llegara -- por eso se espera la respuesta
    nombrada en vez de "red quieta"."""
    deadline = time.time() + timeout_ms / 1000
    remaining = set(expected_fns)
    while remaining and time.time() < deadline:
        seen = {fn for fn, _ts in page.xajax_log[marker:]}
        remaining -= seen
        if remaining:
            page.wait_for_timeout(80)
    if remaining:
        raise PlaywrightTimeoutError(f"timeout esperando respuestas xajax: {sorted(remaining)}")
    page.wait_for_timeout(200)
    clear_stuck_overlay(page)


def select_and_wait(page, selector, value, timeout=XAJAX_TIMEOUT_MS, retries=2, retry_pause_ms=1500):
    # xajax responses have shown enough latency variance (some llenaCultivo/
    # llenaMes calls take >20s under normal server load) that a single slow
    # response should not be treated as a broken run -- retry the same
    # select_option in place a couple of times before letting it bubble up.
    last_err = None
    for attempt in range(1, retries + 1):
        marker = len(page.xajax_log)
        page.select_option(selector, value)
        try:
            wait_for_xajax(page, EXPECTED_FNS[selector], marker, timeout)
            return
        except PlaywrightTimeoutError as e:
            last_err = e
            if attempt < retries:
                page.wait_for_timeout(retry_pause_ms)
    raise last_err


def ensure_selected(page, selector, value, timeout=XAJAX_TIMEOUT_MS):
    current = page.eval_on_selector(selector, "el => el.value")
    if current != value:
        select_and_wait(page, selector, value, timeout=timeout)


def select_modalidad(page, value):
    page.select_option(SEL_MODALIDAD, value)
    page.wait_for_timeout(150)


def discover_years(page):
    values = page.eval_on_selector_all(f"{SEL_ANIO} option", "opts => opts.map(o => o.value)")
    return sorted(values, key=int)


def discover_months(page):
    opts = page.eval_on_selector_all(f"{SEL_MES} option", "opts => opts.map(o => ({value:o.value, text:o.text}))")
    return sorted(((o["value"], o["text"]) for o in opts), key=lambda t: int(t[0]))


def attempt_download(page, modalidad_value, dest_path):
    ensure_selected(page, SEL_ENTIDAD, ENTIDAD_NACIONAL)
    ensure_selected(page, SEL_CULTIVO, CULTIVO_RESUMEN)
    select_modalidad(page, modalidad_value)

    marker = len(page.xajax_log)
    page.evaluate("() => reporte()")
    wait_for_xajax(page, ["reporte"], marker, timeout_ms=REPORTE_TIMEOUT_MS)

    with page.expect_download(timeout=DOWNLOAD_TIMEOUT_MS) as dl_info:
        page.evaluate("() => descargarExcel()")
    download = dl_info.value

    tmp_path = dest_path.with_name(dest_path.name + ".part")
    download.save_as(str(tmp_path))
    with open(tmp_path, "rb") as f:
        head = f.read(4096)
    if b"<table" not in head.lower():
        tmp_path.unlink(missing_ok=True)
        raise ValueError(f"respuesta sin <table>, primeros bytes: {head[:200]!r}")
    os.replace(tmp_path, dest_path)


def download_with_retries(page, year, month_value, ciclo_value, modalidad_value, dest_path, logger, failures_writer, failures_file):
    last_err = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            if attempt > 1:
                logger.warning(f"  reintento {attempt}/{MAX_RETRIES} para {dest_path.name}: recargando pagina y refijando filtros")
                page.goto(BASE_URL, wait_until="load", timeout=60000)
                page.wait_for_timeout(800)
                clear_stuck_overlay(page)
                select_and_wait(page, SEL_ENTIDAD, ENTIDAD_NACIONAL)
                select_and_wait(page, SEL_ANIO, year)
                select_and_wait(page, SEL_MES, month_value)
                select_and_wait(page, SEL_CICLO, ciclo_value)
            attempt_download(page, modalidad_value, dest_path)
            return True
        except Exception as e:
            last_err = e
            logger.warning(f"  intento {attempt} fallo para {dest_path.name}: {e!r}")
            if attempt < MAX_RETRIES:
                time.sleep(BACKOFF_SECONDS[attempt - 1])

    logger.error(f"  RINDIENDOSE con {dest_path.name} tras {MAX_RETRIES} intentos: {last_err!r}")
    failures_writer.writerow([year, month_value, ciclo_value, modalidad_value, dest_path.name, repr(last_err), datetime.now().isoformat(timespec="seconds")])
    failures_file.flush()
    return False


def process_month(page, year, month_value, paths, stats, limit, logger, failures_writer, failures_file):
    select_and_wait(page, SEL_MES, month_value)

    for ciclo_value, ciclo_code in CICLOS:
        ciclo_paths = {mc: paths[(ciclo_code, mc)] for _, mc in MODALIDADES}
        if all(path.exists() for path in ciclo_paths.values()):
            stats["skipped"] += len(ciclo_paths)
            continue

        select_and_wait(page, SEL_CICLO, ciclo_value)

        for modalidad_value, modalidad_code in MODALIDADES:
            dest_path = paths[(ciclo_code, modalidad_code)]
            if dest_path.exists():
                stats["skipped"] += 1
                continue
            if limit is not None and stats["done"] >= limit:
                raise LimitReached()

            logger.info(f"  -> {dest_path.name}")
            ok = download_with_retries(page, year, month_value, ciclo_value, modalidad_value, dest_path, logger, failures_writer, failures_file)
            if ok:
                stats["done"] += 1
                logger.info(f"     OK ({dest_path.stat().st_size} bytes)")
            else:
                stats["failed"] += 1
            time.sleep(random.uniform(*POLITE_DELAY))


def sweep(page, year_filter, limit, logger, failures_writer, failures_file):
    stats = {"done": 0, "skipped": 0, "failed": 0}
    years = discover_years(page)
    if year_filter:
        years = [y for y in years if y == year_filter]
    logger.info(f"Anios a procesar: {years}")

    try:
        for year in years:
            # Pausa cortes entre cada cambio de anio (distinta de POLITE_DELAY,
            # que solo aplica entre descargas mes/modalidad): se agrego tras un
            # cuelgue reproducible esperando la respuesta xajax de llenaMes al
            # cambiar de anio, ver OPERACION_Y_ACTUALIZACION.md seccion
            # "SADER -- fallo conocido". El timeout doblado y la pausa de
            # reintento de 10s (en vez del 1.5s generico de select_and_wait)
            # son SOLO para este select especifico -- los demas selects del
            # scraper (mes, ciclo, entidad) se quedan con su comportamiento
            # original, sin tocar.
            time.sleep(random.uniform(*YEAR_CHANGE_DELAY))
            select_and_wait(page, SEL_ANIO, year, timeout=XAJAX_TIMEOUT_MS * 2, retry_pause_ms=10000)
            months = discover_months(page)
            logger.info(f"Anio {year}: meses disponibles = {[m[1] for m in months]}")

            for month_value, _month_label in months:
                month_num = int(month_value)
                paths = {
                    (cc, mc): RAW_DIR / f"{year}-{month_num:02d}_Nacional_{cc}_{mc}.xls"
                    for _, cc in CICLOS for _, mc in MODALIDADES
                }
                if all(path.exists() for path in paths.values()):
                    stats["skipped"] += len(paths)
                    continue

                try:
                    process_month(page, year, month_value, paths, stats, limit, logger, failures_writer, failures_file)
                except LimitReached:
                    raise
                except Exception as e:
                    # Un fallo aqui es de navegacion (select de mes/ciclo), no de
                    # descarga -- download_with_retries ya agoto sus propios
                    # reintentos antes de que esto se dispare. Se registra lo que
                    # quedo pendiente de este mes y se sigue con el siguiente en
                    # vez de tirar toda la corrida; una corrida posterior lo
                    # retoma solo (los .xls ya bajados quedan intactos).
                    logger.error(f"  fallo procesando {year}-{month_num:02d} completo: {e!r} -- se reintentara en otra corrida")
                    for ciclo_value, ciclo_code in CICLOS:
                        for modalidad_value, modalidad_code in MODALIDADES:
                            path = paths[(ciclo_code, modalidad_code)]
                            if not path.exists():
                                stats["failed"] += 1
                                failures_writer.writerow([year, month_value, ciclo_value, modalidad_value, path.name, repr(e), datetime.now().isoformat(timespec="seconds")])
                    failures_file.flush()
                    logger.warning("  recargando pagina para continuar con el siguiente mes")
                    page.goto(BASE_URL, wait_until="load", timeout=60000)
                    page.wait_for_timeout(800)
                    clear_stuck_overlay(page)
                    select_and_wait(page, SEL_ENTIDAD, ENTIDAD_NACIONAL)
                    select_and_wait(page, SEL_ANIO, year)
    except LimitReached:
        logger.info(f"Limite de {limit} descargas nuevas alcanzado, deteniendo esta corrida.")

    return stats


def parse_args():
    parser = argparse.ArgumentParser(description="Scraper de Avance de Siembras y Cosechas (SIAP)")
    parser.add_argument("--headless", action="store_true", help="ejecutar sin ventana visible (por defecto se ve el navegador)")
    parser.add_argument("--year", default=None, help="restringir a un solo anio, ej. 2018")
    parser.add_argument("--limit", type=int, default=None, help="tope de descargas nuevas en esta corrida (para pruebas)")
    return parser.parse_args()


def main():
    args = parse_args()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    logger = setup_logger()

    failures_path = RAW_DIR / "failed_combos.csv"
    is_new = not failures_path.exists()
    failures_file = open(failures_path, "a", newline="", encoding="utf-8")
    failures_writer = csv.writer(failures_file)
    if is_new:
        failures_writer.writerow(["year", "month_value", "ciclo_value", "modalidad_value", "filename", "error", "timestamp"])

    logger.info("Iniciando scraper de Avance de Siembras y Cosechas (SIAP)")
    logger.info(f"headless={args.headless} year_filter={args.year} limit={args.limit}")

    stats = {"done": 0, "skipped": 0, "failed": 0}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=args.headless)
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()
        attach_xajax_logger(page)
        try:
            page.goto(BASE_URL, wait_until="load", timeout=60000)
            page.wait_for_timeout(800)
            clear_stuck_overlay(page)
            select_and_wait(page, SEL_ENTIDAD, ENTIDAD_NACIONAL)

            stats = sweep(page, args.year, args.limit, logger, failures_writer, failures_file)
        except KeyboardInterrupt:
            logger.warning("Interrumpido por el usuario (Ctrl+C).")
        finally:
            failures_file.close()
            browser.close()

    logger.info(f"Fin. descargas nuevas={stats['done']} saltadas={stats['skipped']} fallidas={stats['failed']}")
    logger.info(f"Crudo en: {RAW_DIR}")
    logger.info(f"Fallos en: {failures_path}")


if __name__ == "__main__":
    main()
