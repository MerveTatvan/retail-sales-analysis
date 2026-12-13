# Retail Sales Performance Analysis

Analysis of 2010–2012 weekly sales across **45 stores and 81 departments** of a US retail chain, answering four business questions: how sales move week to week and month to month, who the best and worst performers are, which departments drive revenue, and what stands out when sales fall.

**Stack:** Python (pandas, statsmodels), SQL (DuckDB), Streamlit + Plotly dashboard, Jupyter notebooks.

![Dashboard overview](images/dashboard_overview.png)

## Key findings

| # | Question | Answer |
| --- | --- | --- |
| 1 | How do sales change weekly and monthly? | Flat at ~$45–48M a week for most of the year; all the movement is in Nov–Dec. The week **before** Christmas runs ~70% above the yearly average, late January is the low point. Comparable-week sales fell 0.6% in 2011 and grew 2.5% in 2012. |
| 2 | Best and worst performers? | By total sales: stores 20, 4, 14 lead; 33, 44, 5 trail. By sales per m², small Type C stores lead (43, 42) and Type C averages $125/m²/week vs $83 for Type A. **Store 14** is the 3rd largest yet shrank 9% in 2012; store 36 shrank 17%. |
| 3 | Which departments contribute most? | **29 of 81 departments make 80% of sales**; the top 10 make 46%. Departments 92, 95 and 38 lead (7.2%, 6.7%, 5.8%). Department 72's share nearly doubles in holiday weeks (4.3% → 8.0%). |
| 4 | What stands out when sales fall? | Most declines are calendar-driven: 80% of store-weeks in January fall >10% below their 8-week trend. Seasonally adjusted (year-over-year) declines hit 7% of store-weeks and coincide with larger fuel-price increases and colder weather. Macro effects are small (~1 pp per SD); which store it is matters more. |

## Business recommendations

1. **Plan inventory and staffing around the 5 weeks from Thanksgiving to Christmas,** and cut stock and shifts in January.
2. **Investigate stores 14 and 36** (local competition, remodels, management) – the decline is store-specific, not market-wide.
3. **Protect A-class departments from stock-outs** with weekly monitoring; give department 72 extra stock and shelf space before holidays.
4. **Alert on year-over-year declines, not week-over-week,** so the January dip is not reported as a problem every year.
5. Small-format (Type C) stores have the highest sales density – an argument for small-format openings.

## Dashboard

Three pages, filterable by store type, store and year:

| Page | Answers | Contents |
| --- | --- | --- |
| Overview | Q1 | KPIs, weekly sales with holiday weeks, month × year heatmap |
| Performance & departments | Q2, Q3 | Top/bottom 10 stores by total, per-m² or growth; department Pareto |
| Decline analysis | Q4 | Decline rate by month, factor profile of decline weeks, regression |

<p>
  <img src="images/dashboard_performance.png" width="49%">
  <img src="images/dashboard_declines.png" width="49%">
</p>

## Selected charts

| | |
| --- | --- |
| ![Weekly sales](images/s1_weekly_sales.png) | ![Efficiency vs growth](images/s2_efficiency_growth.png) |
| ![Pareto](images/s3_pareto.png) | ![Declines by month](images/s4_drop_by_month.png) |

## Method

- **Comparable periods:** 2012 data ends in October, so years are compared on ISO weeks 5–43 (Feb–Oct).
- **Performance:** total sales, weekly sales per m², 2011→2012 growth and volatility (coefficient of variation), all in SQL ([`sql/analiz_sorgulari.sql`](sql/analiz_sorgulari.sql)).
- **Contribution:** Pareto and ABC classification of departments.
- **Declines:** two definitions – >10% below the store's previous 8-week average, and >10% below the same week last year (removes seasonality). Factor *changes* vs last year are compared between decline and other weeks, then an OLS with store fixed effects and store-clustered errors estimates each factor's association. **Correlation, not causation.**

## Data

[Walmart Recruiting – Store Sales Forecasting](https://www.kaggle.com/c/walmart-recruiting-store-sales-forecasting) (Kaggle): `train.csv` (store × department × week sales), `stores.csv` (type, size), `features.csv` (temperature, fuel price, markdowns, CPI, unemployment, holidays).

**Limitations:** department names are anonymised (numbers only); markdown data only exists from Nov 2011, so its effect cannot be separated from holidays; 1,285 rows have negative sales (returns) and are kept in totals; store `Size` is given in square feet and converted to m²; the dataset's "Christmas" flag marks the week *after* Christmas, which is a low week.

## Project structure

```
├── app/streamlit_app.py        # dashboard
├── data/raw/                   # Kaggle CSVs (not committed)
├── data/processed/             # sales.parquet, built by src/retail/data.py
├── images/                     # charts used in this README
├── notebooks/
│   ├── 01_veri_hazirlama.ipynb       # data preparation
│   ├── 02_trend_analizi.ipynb        # Q1
│   ├── 03_performans_siralama.ipynb  # Q2
│   ├── 04_departman_katkisi.ipynb    # Q3
│   └── 05_dusus_etkenleri.ipynb      # Q4
├── scripts/                    # setup_mac.sh, run_dashboard.sh, run_notebooks.sh
├── sql/analiz_sorgulari.sql    # DuckDB queries
└── src/retail/                 # data.py, analysis.py, style.py
```

## How to run (macOS)

Requires Python 3.10+ (`python3 --version`; install from [python.org](https://www.python.org/downloads/macos/) or `brew install python` if missing).

1. **Get the data:** sign in to Kaggle, accept the competition rules on the [data page](https://www.kaggle.com/c/walmart-recruiting-store-sales-forecasting/data), download `train.csv`, `features.csv` and `stores.csv` (unzip if needed) into `data/raw/`.
2. **Set up:** `bash scripts/setup_mac.sh` (creates `.venv`, installs packages, builds `data/processed/sales.parquet`).
3. **Dashboard:** `bash scripts/run_dashboard.sh` → opens http://localhost:8501.
4. **Notebooks:** `source .venv/bin/activate && jupyter lab notebooks/`, or re-run them all with `bash scripts/run_notebooks.sh`.

Notebooks are written in Turkish; the code and charts are shared with the dashboard through `src/retail/analysis.py`, so both always show the same numbers.
