"""Obtiene el shapefile/GeoJSON de estados de México para hacer mapas con geopandas.

Prueba, en orden, las siguientes fuentes y usa la primera que funcione:
1. GeoJSON de estados de México publicado en GitHub (angelnmara/geojson,
   mexicoHigh.json).
2. El paquete regionmask (regiones administrativas del mundo).
3. El paquete geodatasets.

Guarda el resultado en data/shapefiles/, imprime los nombres de los estados
que contiene (deben ser 32) y compara esos nombres contra
output/tmed_tidy.csv (columna `estado`), reportando discrepancias en ambos
sentidos.
"""

import geopandas as gpd
import pandas as pd
import requests

from common import OUTPUT_DIR, ROOT_DIR, ensure_dirs, get_logger

logger = get_logger("get_shapefile", "get_shapefile.log")

SHAPEFILE_DIR = ROOT_DIR / "data" / "shapefiles"

GEOJSON_URL = "https://raw.githubusercontent.com/angelnmara/geojson/master/mexicoHigh.json"
GEOJSON_DESTINO = SHAPEFILE_DIR / "mexico_estados.geojson"


def intentar_github():
    """Opción 1: descarga el GeoJSON de estados de México desde GitHub."""
    try:
        respuesta = requests.get(GEOJSON_URL, timeout=30)
        respuesta.raise_for_status()
    except requests.RequestException as error:
        logger.warning(f"[opción 1: GitHub] Falló la descarga: {error}")
        return None

    SHAPEFILE_DIR.mkdir(parents=True, exist_ok=True)
    GEOJSON_DESTINO.write_bytes(respuesta.content)
    logger.info(f"[opción 1: GitHub] GeoJSON guardado en {GEOJSON_DESTINO}")

    gdf = gpd.read_file(GEOJSON_DESTINO)
    if "name" not in gdf.columns:
        logger.warning(f"[opción 1: GitHub] El GeoJSON no tiene columna 'name': {gdf.columns.tolist()}")
        return None

    return gdf.rename(columns={"name": "estado_shp"})


def intentar_regionmask():
    """Opción 2: usa el paquete regionmask (regiones administrativas del mundo, filtradas a México)."""
    try:
        import regionmask
    except ImportError:
        logger.warning("[opción 2: regionmask] El paquete no está instalado.")
        return None

    try:
        regiones = regionmask.defined_regions.natural_earth_v5_0_0.states_10
        gdf = regiones.to_dataframe if hasattr(regiones, "to_dataframe") else None
    except Exception as error:
        logger.warning(f"[opción 2: regionmask] No se pudieron obtener las regiones: {error}")
        return None

    if gdf is None:
        logger.warning("[opción 2: regionmask] La versión instalada no expone to_dataframe().")
        return None

    columna_pais = next((c for c in gdf.columns if c.lower() in {"country", "admin", "iso_a2"}), None)
    if columna_pais is None:
        logger.warning(f"[opción 2: regionmask] No se identificó columna de país: {gdf.columns.tolist()}")
        return None

    mexico = gdf[gdf[columna_pais].astype(str).str.contains("Mexico", case=False, na=False)]
    if mexico.empty:
        logger.warning("[opción 2: regionmask] No se encontraron estados de México.")
        return None

    SHAPEFILE_DIR.mkdir(parents=True, exist_ok=True)
    destino = SHAPEFILE_DIR / "mexico_estados_regionmask.geojson"
    mexico = gpd.GeoDataFrame(mexico, geometry="geometry")
    mexico.to_file(destino, driver="GeoJSON")
    logger.info(f"[opción 2: regionmask] Shapefile guardado en {destino}")

    return mexico.rename(columns={"name": "estado_shp"})


def intentar_geodatasets():
    """Opción 3: usa el paquete geodatasets, si trae algún dataset de estados de México."""
    try:
        import geodatasets
    except ImportError:
        logger.warning("[opción 3: geodatasets] El paquete no está instalado.")
        return None

    candidatos = [nombre for nombre in geodatasets.data.flatten() if "mexico" in nombre.lower()]
    if not candidatos:
        logger.warning("[opción 3: geodatasets] No hay ningún dataset con 'mexico' en el nombre.")
        return None

    try:
        ruta = geodatasets.get_path(candidatos[0])
    except Exception as error:
        logger.warning(f"[opción 3: geodatasets] No se pudo descargar '{candidatos[0]}': {error}")
        return None

    gdf = gpd.read_file(ruta)
    columna_nombre = next((c for c in gdf.columns if "name" in c.lower() or "estado" in c.lower()), None)
    if columna_nombre is None:
        logger.warning(f"[opción 3: geodatasets] No se identificó columna de nombre: {gdf.columns.tolist()}")
        return None

    SHAPEFILE_DIR.mkdir(parents=True, exist_ok=True)
    destino = SHAPEFILE_DIR / "mexico_estados_geodatasets.geojson"
    gdf.to_file(destino, driver="GeoJSON")
    logger.info(f"[opción 3: geodatasets] Shapefile guardado en {destino}")

    return gdf.rename(columns={columna_nombre: "estado_shp"})


# Equivalencias entre el nombre usado en el shapefile y el usado en los CSV
# tidy del proyecto (CONAGUA/SMN). Se aplican antes de guardar y comparar.
NOMBRES_EQUIVALENTES = {
    "México": "Estado de México",
}


def normalizar_estados(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Renombra los estados del shapefile para que coincidan con tmed_tidy.csv/prec_tidy.csv."""
    gdf = gdf.copy()
    gdf["estado_shp"] = gdf["estado_shp"].replace(NOMBRES_EQUIVALENTES)
    return gdf.rename(columns={"estado_shp": "estado"})


def comparar_nombres(nombres_shp: list[str]):
    """Compara los nombres de estado del shapefile contra output/tmed_tidy.csv."""
    entrada = OUTPUT_DIR / "tmed_tidy.csv"
    if not entrada.exists():
        logger.error(f"No existe {entrada}. Ejecuta primero process.py.")
        return

    tidy = pd.read_csv(entrada)
    nombres_tidy = sorted(tidy["estado"].unique())

    set_shp = set(nombres_shp)
    set_tidy = set(nombres_tidy)

    solo_en_shp = sorted(set_shp - set_tidy)
    solo_en_tidy = sorted(set_tidy - set_shp)

    logger.info(f"Estados en el shapefile: {len(set_shp)}")
    logger.info(f"Estados en tmed_tidy.csv: {len(set_tidy)}")
    logger.info(f"En el shapefile pero NO en tmed_tidy.csv ({len(solo_en_shp)}): {solo_en_shp}")
    logger.info(f"En tmed_tidy.csv pero NO en el shapefile ({len(solo_en_tidy)}): {solo_en_tidy}")


def main():
    ensure_dirs()
    SHAPEFILE_DIR.mkdir(parents=True, exist_ok=True)

    opciones = [
        ("1: GeoJSON de GitHub (angelnmara/geojson)", intentar_github),
        ("2: regionmask", intentar_regionmask),
        ("3: geodatasets", intentar_geodatasets),
    ]

    gdf = None
    for nombre_opcion, funcion in opciones:
        logger.info(f"Probando opción {nombre_opcion}...")
        gdf = funcion()
        if gdf is not None:
            logger.info(f"Opción {nombre_opcion} funcionó, se usa esta fuente.")
            break

    if gdf is None:
        logger.error("Ninguna de las 3 opciones funcionó.")
        return

    gdf = normalizar_estados(gdf)
    gdf.to_file(GEOJSON_DESTINO, driver="GeoJSON")
    logger.info(f"GeoJSON con nombres normalizados (columna 'estado') guardado en {GEOJSON_DESTINO}")

    nombres = sorted(gdf["estado"].tolist())
    logger.info(f"Número de polígonos: {len(gdf)}")
    logger.info(f"Nombres de estados: {nombres}")
    if len(gdf) != 32:
        logger.warning(f"Se esperaban 32 polígonos, se obtuvieron {len(gdf)}.")

    comparar_nombres(nombres)


if __name__ == "__main__":
    main()
