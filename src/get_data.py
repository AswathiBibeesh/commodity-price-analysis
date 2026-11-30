"""Download public commodity price series from FRED (Federal Reserve Bank of St. Louis).

FRED provides free CSV downloads, so no API key is needed.

Usage:
    python src/get_data.py              # download real data into data/raw/
    python src/get_data.py --demo       # create SYNTHETIC demo data in data/demo/ (for testing only)
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# commodity name -> FRED series id
SERIES = {
    "wti_crude_oil": "DCOILWTICO",      # daily, USD per barrel
    "brent_crude_oil": "DCOILBRENTEU",  # daily, USD per barrel
    "natural_gas": "DHHNGSP",           # daily, USD per million BTU (Henry Hub)
    "copper": "PCOPPUSDM",              # monthly, USD per metric ton
    "aluminium": "PALUMUSDM",           # monthly, USD per metric ton
    "wheat": "PWHEAMTUSDM",             # monthly, USD per metric ton
    "maize": "PMAIZMTUSDM",             # monthly, USD per metric ton
}
URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"


def download(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    failed = []
    for name, series_id in SERIES.items():
        try:
            df = pd.read_csv(URL.format(series_id))
            df.columns = ["date", "price"]
            df["price"] = pd.to_numeric(df["price"], errors="coerce")  # FRED uses '.' for missing
            df = df.dropna()
            df.to_csv(out_dir / f"{name}.csv", index=False)
            print(f"OK   {name:<16} {series_id:<14} {len(df):>6} rows  "
                  f"{df['date'].iloc[0]} -> {df['date'].iloc[-1]}")
        except Exception as exc:  # keep going if one series fails
            failed.append(name)
            print(f"FAIL {name:<16} {series_id:<14} {exc}")
    if failed:
        print(f"\nCould not download: {', '.join(failed)}. "
              "Check your internet connection, or the series ID on fred.stlouisfed.org.")
        if len(failed) == len(SERIES):
            sys.exit(1)


def make_demo(out_dir: Path) -> None:
    """SYNTHETIC random-walk data so the pipeline can be tested offline. Not real prices."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)
    dates = pd.date_range("2010-01-01", "2025-12-01", freq="MS")
    common = rng.normal(0, 0.03, len(dates))  # shared factor so series are correlated
    for name in SERIES:
        own = rng.normal(0.002, 0.05, len(dates))
        price = 100 * np.exp(np.cumsum(0.5 * common + own))
        pd.DataFrame({"date": dates.strftime("%Y-%m-%d"), "price": price.round(2)}) \
            .to_csv(out_dir / f"{name}.csv", index=False)
    print(f"Wrote SYNTHETIC demo data to {out_dir} (not real prices).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="create synthetic demo data")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    if args.demo:
        make_demo(root / "data" / "demo")
    else:
        download(root / "data" / "raw")
