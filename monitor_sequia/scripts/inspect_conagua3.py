import pandas as pd

path = "data/raw/MunicipiosSequia.xlsx"

df = pd.read_excel(path, sheet_name="MUNICIPIOS")

print("=== DTYPES columnas metadata (0-8) ===")
print(df.dtypes.iloc[0:9])

print()
print("=== Valores unicos en columna 'CVE_ENT' ===")
print(sorted(df["CVE_ENT"].unique()))

print()
print("=== Valores unicos ENTIDAD (primeros 40) ===")
print(sorted(df["ENTIDAD"].astype(str).unique())[:40])
print("num entidades unicas:", df["ENTIDAD"].nunique())

print()
print("=== Valores unicos CVE_MUN (muestra) ===")
print(sorted(df["CVE_MUN"].unique())[:20], "...")

print()
print("=== Ejemplo CVE_CONCATENADA vs CVE_ENT/CVE_MUN (primeras 5 filas) ===")
print(df[["CVE_CONCATENADA","CVE_ENT","CVE_MUN","NOMBRE_MUN","ENTIDAD","ORG_CUENCA*","CLV_OC","CON_CUENCA","CVE_CONC"]].head(10))

print()
print("=== Valores unicos en una columna de fecha antigua (col 9 = 2003-01-31) ===")
print(df.iloc[:,9].unique())

print()
print("=== Valores unicos en una columna de fecha reciente (ultima col = 2026-06-30) ===")
print(df.iloc[:,-1].unique())

print()
print("=== dtype de columnas de fecha (muestra) ===")
print(df.iloc[:,9].dtype, df.iloc[:,-1].dtype)

print()
print("=== Nulos por columna metadata ===")
print(df.iloc[:,0:9].isnull().sum())

print()
print("=== NOTAS sheet completa ===")
notas = pd.read_excel(path, sheet_name="NOTAS", header=None)
print(notas.to_string())
