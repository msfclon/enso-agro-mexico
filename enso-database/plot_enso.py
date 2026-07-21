import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Patch
import sys


def plot_index(
    csv_path: str,
    index_col: str,
    title: str,
    output_path: str,
    year_start: int = None,
    year_end: int = None,
):
    df = pd.read_csv(csv_path, parse_dates=["date_approx"])

    if year_start is None:
        year_start = df["date_approx"].dt.year.min()
    if year_end is None:
        year_end = df["date_approx"].dt.year.max()

    mask = (df["date_approx"].dt.year >= year_start) & (df["date_approx"].dt.year <= year_end)
    df = df[mask].copy()

    # Fill series based purely on ±0.5 threshold — no event filtering
    el_nino = np.where(df[index_col] >= 0.5, df[index_col], np.nan)
    la_nina = np.where(df[index_col] <= -0.5, df[index_col], np.nan)

    fig, ax = plt.subplots(figsize=(18, 5))
    ax.set_facecolor("#f0f0f0")

    # Shaded fills (drawn first, line goes on top)
    ax.fill_between(df["date_approx"], el_nino, 0,
                    where=~np.isnan(el_nino), color="#d32f2f", alpha=0.6, linewidth=0)
    ax.fill_between(df["date_approx"], la_nina, 0,
                    where=~np.isnan(la_nina), color="#1565c0", alpha=0.6, linewidth=0)

    # Reference lines
    ax.axhline(0,    color="black", linewidth=0.8, linestyle="-")
    ax.axhline(0.5,  color="gray",  linewidth=0.7, linestyle="--")
    ax.axhline(-0.5, color="gray",  linewidth=0.7, linestyle="--")

    # ONI/RONI line on top of fills
    ax.plot(df["date_approx"], df[index_col], color="black", linewidth=1.2)

    # Axes
    ax.set_ylim(-3, 3)
    ax.set_xlim(pd.Timestamp(f"{year_start}-01-01"), pd.Timestamp(f"{year_end}-12-31"))
    ax.xaxis.set_major_locator(mdates.YearLocator(5))
    ax.xaxis.set_minor_locator(mdates.YearLocator(1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    ax.set_ylabel(f"{index_col.upper()} (°C)")

    # Legend
    legend_handles = [
        Patch(facecolor="#1565c0", alpha=0.6, label="La Niña"),
        Patch(facecolor="#d32f2f", alpha=0.6, label="El Niño"),
        plt.Line2D([0], [0], color="black", linewidth=1.2, label=index_col.upper()),
    ]
    ax.legend(handles=legend_handles, loc="upper left", framealpha=0.9)

    ax.set_title(title, fontsize=13)
    ax.grid(axis="y", linestyle=":", linewidth=0.5, alpha=0.6)

    fig.tight_layout()
    fig.savefig(output_path, dpi=300)
    print(f"Saved: {output_path}")


if __name__ == "__main__":
    y0 = int(sys.argv[1]) if len(sys.argv) > 1 else None
    y1 = int(sys.argv[2]) if len(sys.argv) > 2 else None

    plot_index(
        csv_path="output/oni_tidy.csv",
        index_col="oni",
        title="El Niño Southern Oscillation (ENSO) — Oceanic Niño Index (ONI)",
        output_path="output/enso_oni_chart.png",
        year_start=y0,
        year_end=y1,
    )
    plot_index(
        csv_path="output/roni_tidy.csv",
        index_col="roni",
        title="El Niño Southern Oscillation (ENSO) — Relative Oceanic Niño Index (RONI)",
        output_path="output/enso_roni_chart.png",
        year_start=y0,
        year_end=y1,
    )
