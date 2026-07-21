import pandas as pd

path = "data/raw/MunicipiosSequia.xlsx"

df = pd.read_excel(path, sheet_name="MUNICIPIOS")

print("=== SHAPE ===")
print(df.shape)

print()
print("=== COLUMNAS (todas, con posicion) ===")
for i, col in enumerate(df.columns):
    print(i, repr(col))
