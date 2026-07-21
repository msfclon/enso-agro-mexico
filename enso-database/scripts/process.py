"""
Parse the raw ONI and RONI HTML files and convert to tidy (long) format.

Wide format from CPC:
    Rows    → year
    Columns → 12 overlapping 3-month seasons: DJF JFM FMA MAM AMJ MJJ JJA JAS ASO SON OND NDJ

Tidy output columns:
    year | season | season_index | date_approx | index_value
"""

import pathlib
import re
import pandas as pd
from bs4 import BeautifulSoup

DATA_DIR = pathlib.Path(__file__).parent.parent / "data"
OUTPUT_DIR = pathlib.Path(__file__).parent.parent / "output"

# Canonical season order (chronological within a year, 0-based)
SEASONS = ["DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"]
SEASON_INDEX = {s: i for i, s in enumerate(SEASONS)}

# Approximate center month (1=Jan) for each season — used to build date_approx
SEASON_CENTER_MONTH = {
    "DJF": 1, "JFM": 2, "FMA": 3, "MAM": 4,
    "AMJ": 5, "MJJ": 6, "JJA": 7, "JAS": 8,
    "ASO": 9, "SON": 10, "OND": 11, "NDJ": 12,
}


def _direct_rows(table) -> list:
    """Return only the <tr> elements that are direct children of <table> or its <tbody>."""
    # lxml may insert an implicit <tbody>; handle both cases.
    tbody = table.find("tbody", recursive=False)
    container = tbody if tbody else table
    return container.find_all("tr", recursive=False)


def _parse_table(html_path: pathlib.Path, index_name: str) -> pd.DataFrame:
    soup = BeautifulSoup(html_path.read_bytes(), "lxml")

    # Find the data table whose OWN direct rows (not those of an outer layout
    # wrapper) contain the season header.  Two CPC quirks to handle:
    #   1. Outer layout tables flatten the entire page into one giant <tr>,
    #      so we reject any candidate header row with more than 15 cells.
    #   2. The RONI page concatenates label + description ("DJFDec Jan Feb"),
    #      so we match on the first 3 uppercase characters only.
    MAX_HEADER_CELLS = len(SEASONS) + 3  # 'Year' + 12 seasons + small slack
    target_table = None
    header_seasons: list[str] = []
    data_start = 0

    for table in soup.find_all("table"):
        if "DJF" not in table.get_text(" ").upper():
            continue
        rows = _direct_rows(table)
        for i, row in enumerate(rows):
            cells = [td.get_text(strip=True).upper() for td in row.find_all(["th", "td"])]
            if len(cells) > MAX_HEADER_CELLS:
                continue  # layout wrapper with flattened page content
            found = [c[:3] for c in cells if c[:3] in SEASON_INDEX]
            if len(found) >= 10:
                target_table = table
                header_seasons = found
                data_start = i + 1
                break
        if target_table is not None:
            break

    if target_table is None:
        raise ValueError(f"No ENSO data table found in {html_path}")

    rows = _direct_rows(target_table)

    records = []
    for row in rows[data_start:]:
        cells = [td.get_text(strip=True) for td in row.find_all(["th", "td"])]
        # First cell that is a 4-digit year
        year_val = None
        value_cells = []
        for cell in cells:
            clean = cell.strip().replace("\xa0", "")
            if re.fullmatch(r"\d{4}", clean) and year_val is None:
                year_val = int(clean)
            elif re.fullmatch(r"-?\d+\.?\d*", clean):
                value_cells.append(float(clean))

        if year_val is None or not value_cells:
            continue

        for season, val in zip(header_seasons, value_cells):
            records.append({
                "year": year_val,
                "season": season,
                "season_index": SEASON_INDEX[season],
                "date_approx": pd.Timestamp(
                    year=year_val, month=SEASON_CENTER_MONTH[season], day=1
                ),
                index_name: val,
            })

    df = pd.DataFrame(records)
    df = df.sort_values(["year", "season_index"]).reset_index(drop=True)
    return df


def process_oni() -> pd.DataFrame:
    path = DATA_DIR / "oni_raw.html"
    print(f"[process] parsing ONI from {path}")
    df = _parse_table(path, "oni")
    out = OUTPUT_DIR / "oni_tidy.csv"
    df.to_csv(out, index=False)
    print(f"[process] ONI tidy -> {out}  ({len(df):,} rows)")
    return df


def process_roni() -> pd.DataFrame:
    path = DATA_DIR / "roni_raw.html"
    print(f"[process] parsing RONI from {path}")
    df = _parse_table(path, "roni")
    out = OUTPUT_DIR / "roni_tidy.csv"
    df.to_csv(out, index=False)
    print(f"[process] RONI tidy -> {out}  ({len(df):,} rows)")
    return df


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    process_oni()
    process_roni()


if __name__ == "__main__":
    main()
