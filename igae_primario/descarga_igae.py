"""
Descarga el IGAE de actividades primarias, serie desestacionalizada,
indice base 2018=100, mensual, desde el Banco de Informacion Economica (BIE)
del INEGI, y lo guarda en data/processed/igae_primario.csv.

ID de la serie: 737226 (ver README.md para el detalle de como se identifico
y valido este ID).
"""
import os

import pandas as pd
from dotenv import load_dotenv
from INEGIpy import Indicadores

ID_SERIE = "737226"
SALIDA = "data/processed/igae_primario.csv"

load_dotenv()
token = os.environ["INEGI_TOKEN"]

ind = Indicadores(token)

# El catalogo local que trae INEGIpy para detectar automaticamente si un ID
# pertenece al banco BIE o BISE esta incompleto y no incluye este ID, aunque
# se confirmo con la API que si pertenece a BIE. Se agrega explicitamente
# para que la libreria arme la URL con el banco correcto.
ind._indcadores_bie.add(ID_SERIE)

df = ind.obtener_df(
    indicadores=ID_SERIE,
    nombres="igae_primario_desest",
)

df = df.sort_index()
df = df.reset_index().rename(columns={"fechas": "fecha"})
df["fecha"] = df["fecha"].dt.strftime("%Y-%m-01")

os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
df.to_csv(SALIDA, index=False, encoding="utf-8")

print(f"Guardado: {SALIDA}")
print(f"Observaciones: {len(df)}")
print(f"Rango de fechas: {df['fecha'].iloc[0]} a {df['fecha'].iloc[-1]}")
print()
print("Ultimos 5 valores:")
print(df.tail())

# --- Validacion de estacionalidad ---
# Si la serie estuviera mal identificada (ej. serie original en vez de
# desestacionalizada), deberia verse un patron que se repite cada año
# (mismos meses siempre arriba/abajo). Se calcula el promedio de la
# variacion mes a mes agrupado por mes calendario: en una serie bien
# desestacionalizada este promedio debe ser cercano a cero y sin un
# patron sistematico marcado.
df["fecha_dt"] = pd.to_datetime(df["fecha"])
df["mes"] = df["fecha_dt"].dt.month
df["variacion_mensual"] = df["igae_primario_desest"].pct_change() * 100

print()
print("Variacion mensual promedio por mes calendario (%, deberia ser chica y sin patron marcado):")
print(df.groupby("mes")["variacion_mensual"].mean().round(2))
