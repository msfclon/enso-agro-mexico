"""
Actualizador maestro del Proyecto ENSO. Corre las 5 bases de datos del
proyecto en secuencia (enso-database, conagua-climate, avance_agricola,
monitor_sequia, igae_primario) y escribe un reporte de frescura.

Uso: doble clic en ACTUALIZAR_DATOS.bat (en la raiz del proyecto), o
python automatizacion/actualizar_todo.py desde la raiz. Vive en
automatizacion/ pero opera sobre toda la raiz del proyecto (ver ROOT abajo).
Pensado para correr una vez al mes. Ver OPERACION_Y_ACTUALIZACION.md para el
detalle de cada base y sus huecos conocidos.

PRINCIPIO DE DISENO: fallar ruidoso y seguir. Ninguna base rota detiene a
las demas; ningun requisito faltante trona el script (se marca SALTADA).
"""
import json
import subprocess
import sys
import traceback
from datetime import date
from pathlib import Path

import pandas as pd

AUTOMATIZACION_DIR = Path(__file__).resolve().parent
ROOT = AUTOMATIZACION_DIR.parent
REPORTES_DIR = AUTOMATIZACION_DIR / "reportes"
ESTADO_PATH = AUTOMATIZACION_DIR / "estado_actualizacion.json"
PY = sys.executable

HOY = date.today().isoformat()
SEP = "=" * 78


def section(t):
    print("\n" + SEP)
    print(t)
    print(SEP)


# ---------------------------------------------------------------------------
# Helpers de ejecucion y validacion (compartidos por las 5 bases)
# ---------------------------------------------------------------------------

def correr(cmd, cwd, timeout=1800):
    """Corre un comando externo. NUNCA lanza excepcion hacia afuera -- siempre
    regresa (ok: bool, detalle: str) para que el llamador decida que hacer."""
    cmd_str = " ".join(str(c) for c in cmd)
    try:
        r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
        ok = r.returncode == 0
        detalle = (f"$ {cmd_str}  (cwd={cwd})\n"
                   f"returncode={r.returncode}\n"
                   f"--- STDOUT ---\n{r.stdout}\n"
                   f"--- STDERR ---\n{r.stderr}")
        return ok, detalle
    except subprocess.TimeoutExpired as e:
        detalle = (f"$ {cmd_str}  (cwd={cwd})\n"
                   f"TIMEOUT tras {timeout}s\n"
                   f"--- STDOUT (parcial) ---\n{e.stdout or ''}\n"
                   f"--- STDERR (parcial) ---\n{e.stderr or ''}")
        return False, detalle
    except Exception:
        detalle = f"$ {cmd_str}  (cwd={cwd})\n--- EXCEPCION AL INVOCAR (traceback completo) ---\n{traceback.format_exc()}"
        return False, detalle


def filas_actuales(ruta):
    """Numero de filas de un CSV, o None si no existe o no se puede leer."""
    if not Path(ruta).exists():
        return None
    try:
        return len(pd.read_csv(ruta))
    except Exception:
        return None


def check_iso_fecha(df, col):
    """True si la columna parsea como fecha Y su representacion string ya es
    YYYY-MM-DD (no valida solo que sea parseable, valida el FORMATO)."""
    if col not in df.columns:
        return None
    muestra = df[col].dropna().astype(str)
    if len(muestra) == 0:
        return None
    import re
    patron = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    return bool(muestra.map(lambda s: bool(patron.match(s))).all())


def check_duplicados(df, claves):
    claves_presentes = [c for c in claves if c in df.columns]
    if len(claves_presentes) != len(claves):
        return None
    return int(df.duplicated(subset=claves_presentes).sum())


def check_cve_ent_rango(df, col="cve_ent"):
    if col not in df.columns:
        return None
    malos = df[~df[col].between(1, 32)]
    return int(len(malos))


def cargar_estado():
    if ESTADO_PATH.exists():
        try:
            return json.loads(ESTADO_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def guardar_estado(estado):
    ESTADO_PATH.write_text(json.dumps(estado, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def registrar_filas(estado, clave, n):
    """Compara contra la corrida anterior guardada en estado[clave] y regresa
    (antes, warning_o_None). Actualiza estado[clave] = n para la proxima corrida."""
    antes = estado.get(clave, {}).get("filas")
    warning = None
    if antes is not None and n is not None and n < antes:
        warning = f"{clave}: ENCOGIO de {antes} a {n} filas (los paneles nunca deberian encoger)"
    estado[clave] = {"filas": n, "fecha_corrida": HOY}
    return antes, warning


def resultado(estado_run, motivo=None, ultima_fecha=None, filas=None, warnings=None, log=""):
    return {
        "estado": estado_run, "motivo": motivo, "ultima_fecha": ultima_fecha,
        "filas": filas or {}, "warnings": warnings or [], "log": log,
    }


# ---------------------------------------------------------------------------
# 1. Chequeo de entorno (ANTES de correr nada)
# ---------------------------------------------------------------------------

def chequear_entorno():
    """Detecta requisitos faltantes por base. Devuelve dict base->motivo_SALTADA
    (solo incluye las bases con algun requisito faltante)."""
    problemas = {}

    # avance_agricola: Playwright + binarios de Chromium
    try:
        import playwright  # noqa: F401
        ms_pw = Path.home() / "AppData" / "Local" / "ms-playwright"
        chromium_dirs = list(ms_pw.glob("chromium-*")) if ms_pw.exists() else []
        if not chromium_dirs:
            problemas["avance_agricola"] = ("SALTADA: requisito faltante -- binario de Chromium de "
                                             "Playwright no encontrado (correr 'playwright install chromium')")
    except ImportError:
        problemas["avance_agricola"] = "SALTADA: requisito faltante -- paquete 'playwright' no instalado"

    # conagua-climate: pdfplumber
    try:
        import pdfplumber  # noqa: F401
    except ImportError:
        problemas["conagua-climate"] = "SALTADA: requisito faltante -- paquete 'pdfplumber' no instalado"

    # monitor_sequia: geopandas + shapefile estatico ya extraido
    try:
        import geopandas  # noqa: F401
        shp = ROOT / "monitor_sequia" / "data" / "validacion_externa" / "geo_raw" / "mun22gw_c" / "mun22cw.shp"
        if not shp.exists():
            problemas["monitor_sequia"] = f"SALTADA: requisito faltante -- shapefile no encontrado ({shp})"
    except ImportError:
        problemas["monitor_sequia"] = "SALTADA: requisito faltante -- paquete 'geopandas' no instalado"

    # igae_primario: INEGIpy + token en .env
    try:
        import INEGIpy  # noqa: F401
        env_path = ROOT / "igae_primario" / ".env"
        token_ok = False
        if env_path.exists():
            contenido = env_path.read_text(encoding="utf-8")
            for linea in contenido.splitlines():
                if linea.strip().startswith("INEGI_TOKEN="):
                    valor = linea.split("=", 1)[1].strip()
                    token_ok = len(valor) > 5
        if not token_ok:
            problemas["igae_primario"] = f"SALTADA: requisito faltante -- INEGI_TOKEN no encontrado o vacio en {env_path}"
    except ImportError:
        problemas["igae_primario"] = "SALTADA: requisito faltante -- paquete 'INEGIpy' no instalado"

    return problemas


# ---------------------------------------------------------------------------
# 2. Las 5 bases
# ---------------------------------------------------------------------------

def actualizar_enso_database(estado, problemas_entorno):
    base = "enso-database"
    if base in problemas_entorno:
        return resultado("SALTADA", motivo=problemas_entorno[base])

    dir_base = ROOT / base
    archivos = {
        "oni_tidy.csv": dir_base / "output" / "oni_tidy.csv",
        "roni_tidy.csv": dir_base / "output" / "roni_tidy.csv",
        "oni_events.csv": dir_base / "output" / "oni_events.csv",
        "roni_events.csv": dir_base / "output" / "roni_events.csv",
    }
    filas_antes = {n: filas_actuales(r) for n, r in archivos.items()}

    ok, log = correr([PY, "scripts/run_all.py"], cwd=dir_base, timeout=300)
    if not ok:
        return resultado("FALLO", motivo="scripts/run_all.py devolvio error o no se pudo invocar",
                          filas={n: {"antes": filas_antes[n], "despues": None} for n in archivos}, log=log)

    warnings = []
    filas = {}
    ultima_fecha = None
    for nombre, ruta in archivos.items():
        clave_estado = f"{base}/{nombre}"
        n = filas_actuales(ruta)
        antes_guardado, w = registrar_filas(estado, clave_estado, n)
        filas[nombre] = {"antes": filas_antes[nombre], "despues": n}
        if w:
            warnings.append(w)
        if n is None:
            warnings.append(f"{nombre}: no se genero o no se pudo leer")
            continue
        df = pd.read_csv(ruta)
        col_fecha = "date_approx" if "date_approx" in df.columns else "start_date"
        iso_ok = check_iso_fecha(df, col_fecha)
        if iso_ok is False:
            warnings.append(f"{nombre}: {col_fecha} no esta en formato ISO YYYY-MM-DD limpio")
        claves = ["date_approx"] if "date_approx" in df.columns else ["event_type", "start_date"]
        dups = check_duplicados(df, claves)
        if dups:
            warnings.append(f"{nombre}: {dups} filas duplicadas en {claves}")
        if nombre == "roni_tidy.csv":
            ultima_fecha = str(df["date_approx"].max())

    return resultado("OK", ultima_fecha=ultima_fecha, filas=filas, warnings=warnings, log=log)


def actualizar_conagua_climate(estado, problemas_entorno):
    base = "conagua-climate"
    if base in problemas_entorno:
        return resultado("SALTADA", motivo=problemas_entorno[base])

    dir_base = ROOT / base
    archivos = {
        "tmed_tidy.csv": dir_base / "output" / "tmed_tidy.csv",
        "prec_tidy.csv": dir_base / "output" / "prec_tidy.csv",
    }
    filas_antes = {n: filas_actuales(r) for n, r in archivos.items()}

    # run_all.py importa modulos locales sin truco de sys.path -> cwd debe
    # ser la propia carpeta scripts/, no la raiz del proyecto.
    ok, log = correr([PY, "run_all.py"], cwd=dir_base / "scripts", timeout=1800)
    if not ok:
        return resultado("FALLO", motivo="scripts/run_all.py devolvio error o no se pudo invocar",
                          filas={n: {"antes": filas_antes[n], "despues": None} for n in archivos}, log=log)

    warnings = []
    filas = {}
    ultima_fecha = None
    for nombre, ruta in archivos.items():
        clave_estado = f"{base}/{nombre}"
        n = filas_actuales(ruta)
        antes_guardado, w = registrar_filas(estado, clave_estado, n)
        filas[nombre] = {"antes": filas_antes[nombre], "despues": n}
        if w:
            warnings.append(w)
        if n is None:
            warnings.append(f"{nombre}: no se genero o no se pudo leer")
            continue
        df = pd.read_csv(ruta)
        # No hay columna de fecha combinada aqui (anio + mes por separado,
        # ver README) -- se valida rango de mes/anio en vez de formato ISO.
        if not df["mes"].between(1, 12).all():
            warnings.append(f"{nombre}: valores de 'mes' fuera de 1-12")
        dups = check_duplicados(df, ["anio", "estado", "mes"])
        if dups:
            warnings.append(f"{nombre}: {dups} filas duplicadas en (anio, estado, mes)")
        # El PDF del anio en curso trae los 12 meses como plantilla, pero los
        # meses aun no publicados quedan NaN -- la ultima fecha "disponible"
        # de verdad es el ultimo (anio, mes) con valor NO nulo, no el ultimo
        # que exista como fila (eso sobreestimaria la frescura real).
        col_valor = "temp_media" if "temp_media" in df.columns else "precipitacion"
        con_dato = df.dropna(subset=[col_valor])
        if len(con_dato) == 0:
            warnings.append(f"{nombre}: ninguna fila con dato no-nulo en {col_valor}")
            fecha_candidata = None
        else:
            anio_max = int(con_dato["anio"].max())
            mes_max = int(con_dato.loc[con_dato["anio"] == anio_max, "mes"].max())
            fecha_candidata = f"{anio_max}-{mes_max:02d}"
        if fecha_candidata is not None and (ultima_fecha is None or fecha_candidata > ultima_fecha):
            ultima_fecha = fecha_candidata

    hoy_anio = date.today().year
    warnings.append(f"AVISO ESTRUCTURAL: YEAR_START/YEAR_END estan hardcodeados en "
                     f"scripts/common.py -- revisar manualmente si el rango ya no cubre "
                     f"el anio en curso ({hoy_anio}).")

    return resultado("OK", ultima_fecha=ultima_fecha, filas=filas, warnings=warnings, log=log)


def actualizar_avance_agricola(estado, problemas_entorno):
    base = "avance_agricola"
    if base in problemas_entorno:
        return resultado("SALTADA", motivo=problemas_entorno[base])

    dir_base = ROOT / base
    ruta_panel = dir_base / "data" / "processed" / "avance_panel.csv"
    filas_antes = filas_actuales(ruta_panel)

    ok1, log1 = correr([PY, "scraper.py", "--headless"], cwd=dir_base, timeout=3600)
    if not ok1:
        return resultado("FALLO", motivo="scraper.py devolvio error o no se pudo invocar",
                          filas={"avance_panel.csv": {"antes": filas_antes, "despues": None}}, log=log1)

    ok2, log2 = correr([PY, "parser.py"], cwd=dir_base, timeout=600)
    log = log1 + "\n\n" + log2
    if not ok2:
        return resultado("FALLO", motivo="parser.py devolvio error o no se pudo invocar",
                          filas={"avance_panel.csv": {"antes": filas_antes, "despues": None}}, log=log)

    warnings = []
    n = filas_actuales(ruta_panel)
    antes_guardado, w = registrar_filas(estado, f"{base}/avance_panel.csv", n)
    if w:
        warnings.append(w)

    ultima_fecha = None
    if n is not None:
        df = pd.read_csv(ruta_panel)
        # fecha_corte es ISO YYYY-MM-01 por diseno (parser.py linea 67:
        # fecha_corte = f"{year}-{month}-01"). Si alguna vez aparece en
        # DD/MM/YYYY, es la misma corrupcion de Excel que afecta a v2+ -- pero
        # a diferencia de v2+, avance_panel.csv se AUTOCURA solo con volver a
        # correr parser.py (se regenera entero desde data/raw/, no se edita
        # a mano).
        iso_ok = check_iso_fecha(df, "fecha_corte")
        if iso_ok is False:
            warnings.append("avance_panel.csv: fecha_corte NO esta en ISO YYYY-MM-DD -- probablemente "
                             "se abrio y guardo en Excel; correr 'python parser.py' de nuevo lo regenera "
                             "limpio desde data/raw/ (no hace falta arreglarlo a mano)")
        dups = check_duplicados(df, ["fecha_corte", "ciclo", "modalidad", "entidad"])
        if dups:
            warnings.append(f"avance_panel.csv: {dups} filas duplicadas en la clave del panel")

        # Distincion NaN-vs-0: debe seguir habiendo NaN (entidades sin
        # actividad reportada) Y ceros (entidades con actividad pero sin
        # siniestro) -- si cualquiera de los dos desaparece, la distincion
        # documentada en el README se rompio en algun punto del pipeline.
        # Se chequea el cero en sup_siniestrada_ha (el ejemplo que usa el
        # propio README, seccion 3) -- sup_sembrada_ha NUNCA es exactamente 0
        # en la practica (en cuanto hay fila reportada ya hay algo sembrado),
        # asi que checar el cero ahi daba una falsa alarma en cada corrida.
        n_nan = int(df["sup_sembrada_ha"].isna().sum())
        n_zero = int((df["sup_siniestrada_ha"] == 0).sum())
        if n_nan == 0:
            warnings.append("avance_panel.csv: 0 filas NaN en sup_sembrada_ha -- se pudo haber "
                             "perdido la distincion NaN-vs-0 (revisar parser.py)")
        if n_zero == 0:
            warnings.append("avance_panel.csv: 0 filas en cero en sup_siniestrada_ha -- inusual, revisar")

        try:
            fechas = pd.to_datetime(df["fecha_corte"])
            ultima_fecha = str(fechas.max().date())
        except Exception:
            warnings.append("avance_panel.csv: fecha_corte no se pudo parsear como fecha")

    warnings.append("AVISO ESTRUCTURAL: avance_panel_v2.csv..v4.csv, avance_panel_OI.csv y "
                     "avance_panel_PV.csv (los que consume analisis-enso) NO tienen script propio "
                     "-- este orquestador NO los regenera. Ver README seccion 5.")

    return resultado("OK", ultima_fecha=ultima_fecha,
                      filas={"avance_panel.csv": {"antes": filas_antes, "despues": n}},
                      warnings=warnings, log=log)


def actualizar_monitor_sequia(estado, problemas_entorno):
    base = "monitor_sequia"
    if base in problemas_entorno:
        return resultado("SALTADA", motivo=problemas_entorno[base])

    dir_base = ROOT / base
    ruta_area = dir_base / "data" / "processed" / "sequia_panel_area.csv"
    filas_antes = filas_actuales(ruta_area)

    ok1, log1 = correr([PY, "scripts/download_conagua.py"], cwd=dir_base, timeout=300)
    if not ok1:
        return resultado("FALLO", motivo="scripts/download_conagua.py devolvio error o no se pudo invocar",
                          filas={"sequia_panel_area.csv": {"antes": filas_antes, "despues": None}}, log=log1)

    ok2, log2 = correr([PY, "scripts/parser_area.py"], cwd=dir_base, timeout=900)
    log = log1 + "\n\n" + log2
    if not ok2:
        return resultado("FALLO", motivo="scripts/parser_area.py devolvio error o no se pudo invocar",
                          filas={"sequia_panel_area.csv": {"antes": filas_antes, "despues": None}}, log=log)

    warnings = []
    n = filas_actuales(ruta_area)
    antes_guardado, w = registrar_filas(estado, f"{base}/sequia_panel_area.csv", n)
    if w:
        warnings.append(w)

    ultima_fecha = None
    if n is not None:
        df = pd.read_csv(ruta_area)
        iso_ok = check_iso_fecha(df, "fecha")
        if iso_ok is False:
            warnings.append("sequia_panel_area.csv: fecha no esta en formato ISO YYYY-MM-DD limpio")
        cve_malos = check_cve_ent_rango(df, "cve_ent")
        if cve_malos:
            warnings.append(f"sequia_panel_area.csv: {cve_malos} filas con cve_ent fuera de 1-32")
        dups = check_duplicados(df, ["cve_ent", "fecha"])
        if dups:
            warnings.append(f"sequia_panel_area.csv: {dups} filas duplicadas en (cve_ent, fecha)")
        ultima_fecha = str(pd.to_datetime(df["fecha"]).max().date())

    warnings.append("AVISO ESTRUCTURAL: sequia_panel_area_v2.csv (con cve_ent/entidad_nombre "
                     "canonicos, el que consume analisis-enso) NO tiene script -- es un cruce "
                     "ad-hoc no versionado. Ver README de monitor_sequia, seccion 9. Este paso "
                     "sigue siendo manual.")

    return resultado("OK", ultima_fecha=ultima_fecha,
                      filas={"sequia_panel_area.csv": {"antes": filas_antes, "despues": n}},
                      warnings=warnings, log=log)


def actualizar_igae_primario(estado, problemas_entorno):
    base = "igae_primario"
    if base in problemas_entorno:
        return resultado("SALTADA", motivo=problemas_entorno[base])

    dir_base = ROOT / base
    ruta = dir_base / "data" / "processed" / "igae_primario.csv"
    filas_antes = filas_actuales(ruta)

    # requiere cwd = igae_primario/ (su propia carpeta): load_dotenv() busca
    # .env hacia ARRIBA desde el cwd, nunca hacia abajo, y el .env vive aqui
    # mismo; ademas SALIDA en descarga_igae.py es una ruta relativa que
    # asume este cwd.
    ok, log = correr([PY, "descarga_igae.py"], cwd=dir_base, timeout=300)
    if not ok:
        return resultado("FALLO", motivo="descarga_igae.py devolvio error o no se pudo invocar",
                          filas={"igae_primario.csv": {"antes": filas_antes, "despues": None}}, log=log)

    warnings = []
    n = filas_actuales(ruta)
    antes_guardado, w = registrar_filas(estado, f"{base}/igae_primario.csv", n)
    if w:
        warnings.append(w)

    ultima_fecha = None
    if n is not None:
        df = pd.read_csv(ruta)
        iso_ok = check_iso_fecha(df, "fecha")
        if iso_ok is False:
            warnings.append("igae_primario.csv: fecha no esta en formato ISO YYYY-MM-DD limpio")
        dups = check_duplicados(df, ["fecha"])
        if dups:
            warnings.append(f"igae_primario.csv: {dups} filas duplicadas en fecha")
        ultima_fecha = str(pd.to_datetime(df["fecha"]).max().date())

    return resultado("OK", ultima_fecha=ultima_fecha,
                      filas={"igae_primario.csv": {"antes": filas_antes, "despues": n}},
                      warnings=warnings, log=log)


# ---------------------------------------------------------------------------
# 3. Orquestacion principal
# ---------------------------------------------------------------------------

BASES_EN_ORDEN = [
    ("enso-database", actualizar_enso_database),
    ("conagua-climate", actualizar_conagua_climate),
    ("avance_agricola", actualizar_avance_agricola),
    ("monitor_sequia", actualizar_monitor_sequia),
    ("igae_primario", actualizar_igae_primario),
]

ARCHIVOS_ANALISIS_ENSO = [
    ("enso-database/output/roni_tidy.csv", "analisis-enso/inputs/roni_tidy.csv"),
    ("enso-database/output/roni_events.csv", "analisis-enso/inputs/roni_events.csv"),
    ("igae_primario/data/processed/igae_primario.csv", "analisis-enso/inputs/igae_primario.csv"),
    ("monitor_sequia/data/processed/sequia_panel_area_v2.csv", "analisis-enso/inputs/sequia_panel_area_v2.csv"),
    ("avance_agricola/data/processed/avance_panel_OI.csv", "analisis-enso/inputs/avance_panel_OI.csv"),
    ("avance_agricola/data/processed/avance_panel_PV.csv", "analisis-enso/inputs/avance_panel_PV.csv"),
]


def main():
    section(f"ACTUALIZADOR MAESTRO -- PROYECTO ENSO -- {HOY}")

    section("PASO 0: CHEQUEO DE ENTORNO")
    problemas_entorno = chequear_entorno()
    if problemas_entorno:
        for base, motivo in problemas_entorno.items():
            print(f"  {base}: {motivo}")
    else:
        print("  Sin problemas de entorno detectados para ninguna base.")

    estado = cargar_estado()
    resultados = {}

    for nombre_base, funcion in BASES_EN_ORDEN:
        section(f"BASE: {nombre_base}")
        try:
            r = funcion(estado, problemas_entorno)
        except Exception:
            # red de seguridad final: si una funcion de base tiene un bug no
            # previsto, NO debe tumbar la corrida de las demas bases.
            r = resultado("FALLO", motivo="excepcion no controlada en el orquestador",
                          log=traceback.format_exc())
        resultados[nombre_base] = r
        print(f"Estado: {r['estado']}" + (f" ({r['motivo']})" if r["motivo"] else ""))
        if r["ultima_fecha"]:
            print(f"Ultima fecha de dato disponible: {r['ultima_fecha']}")
        for archivo, f in r["filas"].items():
            print(f"  {archivo}: {f['antes']} -> {f['despues']} filas")
        for w in r["warnings"]:
            print(f"  WARNING: {w}")

    guardar_estado(estado)

    # -----------------------------------------------------------------
    # Reporte de frescura (impreso + guardado)
    # -----------------------------------------------------------------
    section("REPORTE DE FRESCURA")

    REPORTES_DIR.mkdir(exist_ok=True)
    reporte_path = REPORTES_DIR / f"reporte_actualizacion_{HOY}.txt"
    log_detalle_path = REPORTES_DIR / f"log_detalle_{HOY}.txt"

    lineas = [SEP, f"REPORTE DE ACTUALIZACION -- PROYECTO ENSO -- {HOY}", SEP, ""]
    encabezado = f"{'BASE':<18} | {'ESTADO':<8} | {'ULTIMA FECHA':<14} | FILAS (antes -> despues)"
    lineas.append(encabezado)
    lineas.append("-" * len(encabezado))
    for nombre_base, _ in BASES_EN_ORDEN:
        r = resultados[nombre_base]
        filas_txt = "; ".join(f"{a}: {f['antes']}->{f['despues']}" for a, f in r["filas"].items()) or "-"
        lineas.append(f"{nombre_base:<18} | {r['estado']:<8} | {str(r['ultima_fecha'] or '-'):<14} | {filas_txt}")

    lineas.append("")
    lineas.append("WARNINGS DE VALIDACION Y AVISOS ESTRUCTURALES:")
    hubo_warnings = False
    for nombre_base, _ in BASES_EN_ORDEN:
        r = resultados[nombre_base]
        if r["motivo"] and r["estado"] != "OK":
            lineas.append(f"  [{nombre_base}] {r['estado']}: {r['motivo']}")
            hubo_warnings = True
        for w in r["warnings"]:
            lineas.append(f"  [{nombre_base}] {w}")
            hubo_warnings = True
    if not hubo_warnings:
        lineas.append("  (ninguno)")

    lineas.append("")
    lineas.append(f"Detalle completo (incluye traceback de fallas): {log_detalle_path.name}")
    lineas.append(SEP)

    reporte_txt = "\n".join(lineas)
    print(reporte_txt)
    reporte_path.write_text(reporte_txt, encoding="utf-8")

    detalle_lineas = []
    for nombre_base, _ in BASES_EN_ORDEN:
        r = resultados[nombre_base]
        detalle_lineas.append(SEP)
        detalle_lineas.append(f"BASE: {nombre_base} -- estado={r['estado']}")
        detalle_lineas.append(SEP)
        detalle_lineas.append(r["log"] or "(sin log -- SALTADA o no llego a correr nada)")
        detalle_lineas.append("")
    log_detalle_path.write_text("\n".join(detalle_lineas), encoding="utf-8")

    print(f"\nGuardado: {reporte_path}")
    print(f"Guardado: {log_detalle_path}")
    print(f"Guardado: {ESTADO_PATH}")

    # -----------------------------------------------------------------
    # Recordatorio final: analisis-enso/inputs/ NO se toca automaticamente
    # -----------------------------------------------------------------
    section("RECORDATORIO: analisis-enso/inputs/ SON COPIAS CONGELADAS")
    print("Este script NUNCA copia nada dentro de analisis-enso/inputs/ -- actualizar los")
    print("insumos del analisis es una decision humana deliberada, no automatica.")
    print("Para re-correr el analisis con datos frescos, copiar manualmente:\n")
    for origen, destino in ARCHIVOS_ANALISIS_ENSO:
        print(f"  {origen}  ->  {destino}")
    print("\n(sequia_panel_area_v2.csv y avance_panel_OI/PV.csv dependen de pasos manuales")
    print(" no scripteados todavia -- ver los AVISOS ESTRUCTURALES arriba antes de copiar.)")


if __name__ == "__main__":
    main()
