"""Load commodity prices into SQLite, run SQL analysis, compute volatility/correlations, make charts.

Usage:
    python src/analyse.py                                        # real data from data/raw -> outputs/
    python src/analyse.py --data-dir data/demo --out-dir outputs_demo   # synthetic demo
"""
import argparse
import re
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parent.parent


def load_prices(data_dir: Path) -> pd.DataFrame:
    """Read every CSV, resample to monthly average, return long-format table."""
    frames = []
    for path in sorted(data_dir.glob("*.csv")):
        df = pd.read_csv(path, parse_dates=["date"])
        df = df.dropna().set_index("date")["price"]
        monthly = df.resample("MS").mean().dropna()  # daily series -> monthly average
        frames.append(pd.DataFrame({"date": monthly.index, "commodity": path.stem, "price": monthly.values}))
    if not frames:
        raise SystemExit(f"No CSV files found in {data_dir}. Run python src/get_data.py first.")
    long = pd.concat(frames, ignore_index=True)
    long["date"] = long["date"].dt.strftime("%Y-%m-%d")
    return long


def load_to_sqlite(long: pd.DataFrame, db_path: Path) -> sqlite3.Connection:
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE prices (date TEXT NOT NULL, commodity TEXT NOT NULL, price REAL NOT NULL, "
                 "PRIMARY KEY (commodity, date))")
    long.to_sql("prices", conn, if_exists="append", index=False)
    conn.commit()
    return conn


def run_sql_file(conn: sqlite3.Connection, sql_path: Path, table_dir: Path) -> dict:
    """Run each '-- name: x' block in queries.sql and save the result as outputs/tables/x.csv."""
    text = sql_path.read_text()
    blocks = re.split(r"^-- name:\s*(\w+)\s*$", text, flags=re.MULTILINE)
    results = {}
    for name, body in zip(blocks[1::2], blocks[2::2]):
        results[name] = pd.read_sql_query(body, conn)
        results[name].to_csv(table_dir / f"{name}.csv", index=False)
    return results


def make_charts(prices: pd.DataFrame, chart_dir: Path, label: str) -> dict:
    """Create charts and return the key numbers used in the summary."""
    returns = prices.pct_change().dropna()
    vol = returns.rolling(12).std() * np.sqrt(12) * 100  # 12-month annualised volatility, %
    corr = returns.corr()
    note = f"\n{label}" if label else ""

    # 1. Prices indexed to 100 at the start
    indexed = prices / prices.iloc[0] * 100
    ax = indexed.plot(figsize=(11, 6), linewidth=1.4)
    ax.set_title(f"Commodity prices indexed to 100 at start (monthly average){note}")
    ax.set_ylabel("Index (start = 100)")
    ax.set_xlabel("")
    ax.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(chart_dir / "01_prices_indexed.png", dpi=150)
    plt.close()

    # 2. Rolling volatility
    ax = vol.plot(figsize=(11, 6), linewidth=1.4)
    ax.set_title(f"12-month rolling volatility (annualised, %){note}")
    ax.set_ylabel("Volatility (%)")
    ax.set_xlabel("")
    ax.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(chart_dir / "02_rolling_volatility.png", dpi=150)
    plt.close()

    # 3. Correlation heatmap of monthly returns
    plt.figure(figsize=(8, 6.5))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdBu_r", vmin=-1, vmax=1, square=True, cbar_kws={"label": "Correlation"})
    plt.title(f"Correlation of monthly returns{note}")
    plt.tight_layout()
    plt.savefig(chart_dir / "03_return_correlation.png", dpi=150)
    plt.close()

    # 4. Brent-WTI spread, if both series are present
    if {"brent_crude_oil", "wti_crude_oil"} <= set(prices.columns):
        spread = (prices["brent_crude_oil"] - prices["wti_crude_oil"]).dropna()
        ax = spread.plot(figsize=(11, 5), linewidth=1.4, color="tab:purple")
        ax.axhline(0, color="black", linewidth=0.8)
        ax.set_title(f"Brent minus WTI price spread (USD per barrel){note}")
        ax.set_ylabel("USD per barrel")
        ax.set_xlabel("")
        ax.grid(alpha=0.3)
        plt.tight_layout()
        plt.savefig(chart_dir / "04_brent_wti_spread.png", dpi=150)
        plt.close()

    # Numbers for the summary (computed from the data, nothing typed by hand)
    avg_vol = (returns.std() * np.sqrt(12) * 100).sort_values(ascending=False)
    pairs = corr.where(np.triu(np.ones(corr.shape, dtype=bool), k=1)).stack().dropna().sort_values()
    drawdown = (prices / prices.cummax() - 1).min() * 100
    return {"avg_vol": avg_vol, "pairs": pairs, "drawdown": drawdown.sort_values()}


def write_summary(stats: dict, prices: pd.DataFrame, out_dir: Path, label: str) -> None:
    lines = []
    if label:
        lines += [label, ""]
    lines += [
        f"Period: {prices.index.min():%b %Y} to {prices.index.max():%b %Y}  |  Commodities: {prices.shape[1]}",
        "",
        "Annualised volatility of monthly returns (%), highest first:",
        *[f"  {k:<18}{v:6.1f}" for k, v in stats["avg_vol"].items()],
        "",
        f"Most correlated pair : {stats['pairs'].index[-1][0]} & {stats['pairs'].index[-1][1]} ({stats['pairs'].iloc[-1]:.2f})",
        f"Least correlated pair: {stats['pairs'].index[0][0]} & {stats['pairs'].index[0][1]} ({stats['pairs'].iloc[0]:.2f})",
        "",
        "Largest peak-to-trough fall (%):",
        *[f"  {k:<18}{v:7.1f}" for k, v in stats["drawdown"].items()],
    ]
    text = "\n".join(lines)
    (out_dir / "summary.txt").write_text(text + "\n")
    print("\n" + text)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=str(ROOT / "data" / "raw"))
    parser.add_argument("--out-dir", default=str(ROOT / "outputs"))
    args = parser.parse_args()

    data_dir, out_dir = Path(args.data_dir), Path(args.out_dir)
    table_dir, chart_dir = out_dir / "tables", out_dir / "charts"
    for d in (table_dir, chart_dir):
        d.mkdir(parents=True, exist_ok=True)
    label = "SYNTHETIC DEMO DATA - NOT REAL PRICES" if "demo" in data_dir.name else ""

    long = load_prices(data_dir)
    conn = load_to_sqlite(long, out_dir / "commodities.db")
    run_sql_file(conn, ROOT / "sql" / "queries.sql", table_dir)
    conn.close()

    prices = long.pivot(index="date", columns="commodity", values="price")
    prices.index = pd.to_datetime(prices.index)
    prices = prices.dropna()  # keep only months where every commodity has a price
    stats = make_charts(prices, chart_dir, label)
    write_summary(stats, prices, out_dir, label)
    print(f"\nDone. Outputs saved in {out_dir}")


if __name__ == "__main__":
    main()
