"""
Download raw HTML from the CPC/NOAA ONI and RONI pages and save to data/.
"""

import pathlib
import requests

DATA_DIR = pathlib.Path(__file__).parent.parent / "data"

SOURCES = {
    "oni": "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/ONI_v5.php",
    "roni": "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; ENSO-database-downloader/1.0; "
        "contact: research@example.com)"
    )
}


def download(name: str, url: str) -> pathlib.Path:
    dest = DATA_DIR / f"{name}_raw.html"
    print(f"[download] {name.upper()} <- {url}")
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    print(f"[download] saved {dest.stat().st_size:,} bytes -> {dest}")
    return dest


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        download(name, url)


if __name__ == "__main__":
    main()
