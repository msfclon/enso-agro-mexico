import pandas as pd

path = "data/raw/MunicipiosSequia.xlsx"

xl = pd.ExcelFile(path)
print("=== HOJAS ===")
for i, name in enumerate(xl.sheet_names):
    print(f"{i}: {name}")

print()
for sheet in xl.sheet_names:
    df = xl.parse(sheet, nrows=5)
    print(f"--- Vista rapida hoja '{sheet}' (shape completo pendiente) ---")
    print(df.head())
    print()
