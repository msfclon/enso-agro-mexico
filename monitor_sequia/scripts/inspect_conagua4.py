import pandas as pd
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 250)

path = "data/raw/MunicipiosSequia.xlsx"
df = pd.read_excel(path, sheet_name="MUNICIPIOS")

# columnas de fecha
date_cols = df.columns[9:]

# agosto 2003 y febrero 2004 - verificar si estan vacias (nota dice que no se elaboro)
import datetime
aug2003 = datetime.datetime(2003,8,31)
feb2004 = datetime.datetime(2004,2,29)
print("=== agosto 2003 - valores no nulos ===")
print(df[aug2003].notnull().sum(), "de", len(df))
print("=== febrero 2004 - valores no nulos ===")
print(df[feb2004].notnull().sum(), "de", len(df))

# gap 2023-04-15 confirmado ausente?
has_0415_2023 = datetime.datetime(2023,4,15) in date_cols
print()
print("Existe columna 2023-04-15?", has_0415_2023)

# frecuencia: contar dias entre columnas consecutivas
print()
print("=== Cambios de frecuencia (primeros deltas por year) ===")
prev = None
for c in date_cols:
    if prev is not None:
        delta = (c - prev).days
    prev = c

# Nombres con asterisco
print()
print("=== Municipios con asterisco en NOMBRE_MUN (muestra) ===")
asterisked = df[df["NOMBRE_MUN"].str.contains(r"\*", regex=True, na=False)]
print("total con asterisco:", len(asterisked))
print(asterisked[["CVE_CONCATENADA","CVE_ENT","CVE_MUN","NOMBRE_MUN","ENTIDAD"]].head(10))

# conteo de municipios por entidad
print()
print("=== Conteo municipios por CVE_ENT (primeros 10) ===")
print(df.groupby("CVE_ENT").size().head(10))

# Formato CVE_CONCATENADA vs estandar INEGI (5 digitos)
print()
print("=== CVE_CONCATENADA para estado 32 (Zacatecas) muestra ===")
print(df[df["CVE_ENT"]==32][["CVE_CONCATENADA","CVE_ENT","CVE_MUN","NOMBRE_MUN"]].head(5))

print()
print("=== max longitud de CVE_CONCATENADA como string ===")
print(df["CVE_CONCATENADA"].astype(str).str.len().value_counts())

# 15 filas de muestra: metadata + algunas columnas de fecha representativas
print()
print("=== 15 FILAS DE MUESTRA (metadata + fechas seleccionadas) ===")
sample_date_cols = [date_cols[0], date_cols[7], date_cols[130], date_cols[300], date_cols[-1]]
cols_to_show = list(df.columns[0:9]) + sample_date_cols
print(df[cols_to_show].sample(15, random_state=42).to_string())
