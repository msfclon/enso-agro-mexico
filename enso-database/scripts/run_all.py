"""
Full ENSO pipeline: download → process → detect events.

Usage:
    python scripts/run_all.py            # run everything
    python scripts/run_all.py --no-download   # skip download (use cached HTML)
"""

import argparse
import sys
import pathlib

# Ensure scripts/ is on the path when run from the project root
sys.path.insert(0, str(pathlib.Path(__file__).parent))

import download as dl
import process as pr
import events as ev


def main():
    parser = argparse.ArgumentParser(description="ENSO data pipeline")
    parser.add_argument(
        "--no-download",
        action="store_true",
        help="Skip downloading HTML; use already-saved files in data/",
    )
    args = parser.parse_args()

    print("=" * 60)
    print("ENSO DATABASE PIPELINE")
    print("=" * 60)

    # Step 1 — Download
    if not args.no_download:
        print("\n--- Step 1: Download ---")
        dl.main()
    else:
        print("\n--- Step 1: Download (skipped) ---")

    # Step 2 — Process
    print("\n--- Step 2: Parse & tidy ---")
    oni_df = pr.process_oni()
    roni_df = pr.process_roni()

    # Step 3 — Event detection
    print("\n--- Step 3: Event detection ---")
    ev.detect_events(oni_df, "oni", "oni")
    ev.detect_events(roni_df, "roni", "roni")

    print("\n" + "=" * 60)
    print("Done. Results are in output/")
    print("=" * 60)


if __name__ == "__main__":
    main()
