# Zippto Night Owl

Analysis of Zippto's midnight-to-4 AM grocery delivery launch: are night orders making or
losing money, and what did the free-delivery experiment change?

## What is in this repo

- `app.py` — Streamlit dashboard with city, hour-band, launch-week and experiment-group filters,
  order drill-down, unit economics, confidence-banded experiment trend, daytime-halo analysis,
  per-order/per-user margin reconciliation, a city-selectable four-week night forecast and a
  rule-based Ask the Data helper.
- `src/analysis.py` — deterministic cleaning, unit economics, answer metrics and experiment
  statistics, exact binary-outcome tests and the weekly seasonal forecast.
- `src/build_report.py` — regenerates the answer report and local SQL-ready processed tables.
- `sql/answers.sql` — DuckDB queries for the 12 business questions.
- `reports/analysis_report.md` — answer table, data-quality audit, experiment readout, daytime
  halo, demand forecast, margin reconciliation and CFO memo.
- `reports/cfo_memo.md` — standalone one-page decision memo.
- `data/raw/` — public challenge source files; processed tables are regenerated locally.

## Run locally

Use Python 3.11 or newer:

```powershell
python -m pip install -r requirements.txt
python -m src.build_report
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

`python -m src.build_report` writes the report plus `data/processed/` CSV and JSON files. Those
generated files are ignored by Git; the SQL queries use them and can be run with DuckDB from the
repository root. The source CSVs remain unchanged.

## Deploy the dashboard

Connect this public GitHub repository to Streamlit Community Cloud, choose branch `main`, set
`app.py` as the entry point, and deploy. The live dashboard URL is separate from the source repo;
the public dashboard is [Zippto Night Owl on Streamlit](https://zipptonightowl-fxcjtrgdyr6uvtqp3w25uk.streamlit.app/).

## Definitions and assumptions

- Explicit `Z` timestamps are UTC and are converted to `Asia/Kolkata`; naive timestamps are
  already IST. City aliases are normalized to Bengaluru, Mumbai, Gurugram and Hyderabad.
- Repeated order IDs are de-duplicated by keeping the first row. Test rows and non-delivered
  statuses are excluded from delivered-order metrics.
- Negative refund rows end in `-R`; they are linked to the base order ID and reduce net GMV.
- Night means 00:00–03:59 IST. Launch starts 28 September 2026.
- Net revenue is 22% of (GMV − discount − refund) plus delivery fee; variable contribution also
  subtracts the rider cost for that hour and ₹7 packaging per delivered order.
- Night contribution includes ₹2,300 for every night-enabled store on every calendar night in
  the launch window, including store-nights with no orders.
- Experiment estimates are intention-to-treat. Fixed store overhead is reported in company
  economics and excluded from per-user randomized margin comparisons because it is shared.
- Binary conversion intervals use conservative differences of exact Clopper-Pearson intervals
  and two-sided Fisher exact tests. Night-user versus non-night-user daytime comparisons are
  observational because cohorts are defined after launch.
- The four-week night forecast is a planning baseline fit to the eight observed launch weeks:
  Poisson log-linear trend with weekday effects and Pearson over-dispersion scaling. It is not a
  long-range seasonal forecast.

## AI use

AI assisted with analysis and dashboard scaffolding. The report records the checks performed,
the cost-allocation interpretation that was rejected, and the limitations of the experiment
readout.
