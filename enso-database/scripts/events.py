"""
Detect official El Niño / La Niña events from tidy ONI or RONI data.

CPC official definition
-----------------------
An event requires at least 5 consecutive overlapping 3-month seasons
where the index meets the threshold:

    El Niño  : index ≥ +0.5 °C
    La Niña  : index ≤ -0.5 °C

The tidy DataFrame must be pre-sorted chronologically by (year, season_index).
Adjacent rows in that order are treated as consecutive seasons.

Output columns
--------------
event_type      : "El Nino" | "La Nina"
start_year      : year of the first season in the event
start_season    : season label of the first season (e.g. "DJF")
end_year        : year of the last season
end_season      : season label of the last season
n_seasons       : number of consecutive qualifying seasons
peak_value      : most extreme index value within the event
peak_year       : year of the peak season
peak_season     : season label of the peak
start_date      : approximate date of first season (YYYY-MM-01)
end_date        : approximate date of last season
"""

import pathlib
import pandas as pd

OUTPUT_DIR = pathlib.Path(__file__).parent.parent / "output"

NINO_THRESHOLD = 0.5
NINA_THRESHOLD = -0.5
MIN_CONSECUTIVE = 5


def _detect_events(df: pd.DataFrame, index_col: str) -> pd.DataFrame:
    """
    Given a chronologically sorted tidy DataFrame, return a DataFrame of events.
    """
    series = df[index_col].values
    events = []

    i = 0
    while i < len(series):
        val = series[i]

        # Determine which phase (if any) starts at position i
        if val >= NINO_THRESHOLD:
            phase = "El Nino"
            condition = lambda v: v >= NINO_THRESHOLD  # noqa: E731
        elif val <= NINA_THRESHOLD:
            phase = "La Nina"
            condition = lambda v: v <= NINA_THRESHOLD  # noqa: E731
        else:
            i += 1
            continue

        # Extend the run as far as consecutive qualifying seasons go
        j = i + 1
        while j < len(series) and condition(series[j]):
            j += 1

        run = df.iloc[i:j]
        n = j - i

        if n >= MIN_CONSECUTIVE:
            if phase == "El Nino":
                peak_idx = run[index_col].idxmax()
            else:
                peak_idx = run[index_col].idxmin()

            peak_row = run.loc[peak_idx]
            events.append({
                "event_type": phase,
                "start_year": int(run.iloc[0]["year"]),
                "start_season": run.iloc[0]["season"],
                "end_year": int(run.iloc[-1]["year"]),
                "end_season": run.iloc[-1]["season"],
                "n_seasons": n,
                "peak_value": round(float(peak_row[index_col]), 2),
                "peak_year": int(peak_row["year"]),
                "peak_season": peak_row["season"],
                "start_date": run.iloc[0]["date_approx"],
                "end_date": run.iloc[-1]["date_approx"],
            })

        i = j  # skip past this run

    return pd.DataFrame(events)


def detect_events(df: pd.DataFrame, index_col: str, label: str) -> pd.DataFrame:
    print(f"[events] detecting events in {label} ({index_col}) …")
    events = _detect_events(df, index_col)
    out = OUTPUT_DIR / f"{label}_events.csv"
    events.to_csv(out, index=False)
    n_nino = (events["event_type"] == "El Nino").sum()
    n_nina = (events["event_type"] == "La Nina").sum()
    print(
        f"[events] {label}: {n_nino} El Niño events, {n_nina} La Niña events -> {out}"
    )
    return events


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for label, index_col in [("oni", "oni"), ("roni", "roni")]:
        csv_path = OUTPUT_DIR / f"{label}_tidy.csv"
        if not csv_path.exists():
            print(f"[events] {csv_path} not found — run process.py first")
            continue
        df = pd.read_csv(csv_path, parse_dates=["date_approx"])
        df = df.sort_values(["year", "season_index"]).reset_index(drop=True)
        detect_events(df, index_col, label)


if __name__ == "__main__":
    main()
