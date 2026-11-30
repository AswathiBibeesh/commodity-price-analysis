# Commodity Price Analysis (Python + SQL)

Analysis of monthly price trends, volatility and relationships across energy, metals and agricultural commodities, using free public data from the Federal Reserve Bank of St. Louis (FRED).

## Questions this project answers
- How have oil, gas, metals and grains moved relative to each other since the start of the dataset?
- Which commodities are the most volatile, and when did volatility spike?
- Which commodities move together, and which are independent (useful for diversification)?
- What were the largest monthly price shocks for each commodity?
- How does the latest price compare with its 5-year average?
- How large is the Brent-WTI spread, and how has it changed?

## Commodities
WTI crude oil, Brent crude oil, natural gas (Henry Hub), copper, aluminium, wheat, maize.
Source: [FRED](https://fred.stlouisfed.org/) (series IDs are listed in `src/get_data.py`). Daily series are averaged to monthly.

## Tools
Python (pandas, NumPy, matplotlib, seaborn), SQL (SQLite window functions: `LAG`, `RANK`, CTEs, subqueries).

## How to run
```bash
pip install -r requirements.txt
python src/get_data.py     # downloads real data to data/raw/
python src/analyse.py      # builds SQLite DB, runs SQL, makes charts -> outputs/
```
Outputs: `outputs/charts/*.png`, `outputs/tables/*.csv`, `outputs/summary.txt`, `outputs/commodities.db`.

To test without internet: `python src/get_data.py --demo` then
`python src/analyse.py --data-dir data/demo --out-dir outputs_demo`. Demo data is synthetic and every chart is labelled as such.

## Project structure
```
src/get_data.py     download data from FRED (or create labelled demo data)
src/analyse.py      load to SQLite, run SQL, compute volatility/correlations, make charts
sql/queries.sql     monthly returns, yearly summary, biggest moves, latest vs 5-year average
outputs/            charts, tables and summary (created when you run the scripts)
```

## Method
1. Resample daily prices to monthly averages and load them into a SQLite table `prices(date, commodity, price)`.
2. SQL window functions calculate month-on-month returns and rank the largest moves.
3. Volatility = standard deviation of monthly returns x sqrt(12) (annualised). Rolling window = 12 months.
4. Correlations use monthly returns, not price levels, to avoid misleading trends.
5. Only months where every commodity has a price are used for the charts and correlations.

## Key findings
Period analysed in the charts and summary: Jan 1997 to Sep 2026 (the months where all seven series have data).

- **Natural gas is the most volatile commodity** (57.0% annualised), well ahead of Brent (35.9%) and WTI (34.9%). Aluminium is the least volatile (16.5%).
- **Brent and WTI are almost perfectly correlated** (0.95 on monthly returns). Natural gas and wheat are the least related pair (0.07), so they are the best diversifiers in this set.
- **Commodities in the same group move together:** aluminium and copper (0.66), maize and wheat (0.56).
- **The largest monthly moves match well-known events.** WTI fell 43% in April 2020 and rose 73% in May 2020 (COVID demand crash and recovery). Copper (-30%) and aluminium (-19%) had their worst months in late 2008 (financial crisis). Wheat (+28%) and maize (+25%) jumped in July 2012 (US drought).
- **Oil and natural gas fell furthest from their peaks** (about 86-89%), compared with 56-70% for metals and grains.
- **The Brent-WTI spread is not stable.** It was slightly negative before about 2008, peaked at roughly $27 a barrel around 2011, and has mostly been positive since.

Note: the SQL tables in `outputs/tables/` use each commodity's full history (e.g. oil from 1990), while the charts and summary use only the common period from 1997.

## Limitations
- Monthly averages smooth out daily spikes.
- Correlation is not causation, and relationships change over time.
- Prices are in nominal USD (not adjusted for inflation).
- This is descriptive analysis, not a forecast or trading advice.

## Possible extensions
- Adjust for inflation, or add USD/GBP exchange rates.
- Add a Power BI or Tableau dashboard from `outputs/tables/`.
- Add a simple forecast (e.g. ARIMA) and test it on held-out months.
- Add trade-flow data (UN Comtrade) to link prices to imports and exports.
