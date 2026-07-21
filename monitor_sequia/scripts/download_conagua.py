import requests
from urllib.parse import quote

url = "https://smn.conagua.gob.mx/tools/RESOURCES/Monitor de Sequia en Mexico/MunicipiosSequia.xlsx"
# Codificar solo el path, preservando la estructura de la URL (esquema, host, slashes)
safe_url = quote(url, safe=":/")

out_path = "data/raw/MunicipiosSequia.xlsx"

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

resp = requests.get(safe_url, headers=headers, timeout=60)
resp.raise_for_status()

with open(out_path, "wb") as f:
    f.write(resp.content)

print(f"OK - status={resp.status_code} bytes={len(resp.content)} url_usada={safe_url}")
