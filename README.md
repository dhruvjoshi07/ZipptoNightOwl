<div align="center">
  <h1>🌙 Zippto Night Owl</h1>
  <p><strong>Are 00:00–04:00 grocery orders building a habit—or burning cash?</strong></p>
  <p>
    <a href="https://zipptonightowl-fxcjtrgdyr6uvtqp3w25uk.streamlit.app/"><strong>Open the live dashboard →</strong></a>
    ·
    <a href="reports/Zippto_Night_Owl_Analysis_Report.docx">Download the illustrated DOCX report</a>
    ·
    <a href="reports/analysis_report.md">Read the Markdown analysis</a>
    ·
    <a href="reports/cfo_memo.md">CFO memo</a>
  </p>
</div>

[![CI](https://github.com/dhruvjoshi07/ZipptoNightOwl/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/dhruvjoshi07/ZipptoNightOwl/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![DuckDB SQL](https://img.shields.io/badge/SQL-DuckDB-FFF000?logo=duckdb&logoColor=black)
![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Public demo](https://img.shields.io/badge/Demo-public-2EA44F)

> **Verdict:** Don't keep blanket free delivery overnight. Fully loaded night contribution is
> **−₹24.36/order** versus **+₹94.88 by day**. Free delivery lifted night frequency **14.85%**,
> but conversion did not measurably move; observed daytime halo is also inconclusive.

| Night contribution / order | Day contribution / order | Night-order lift | SRM check |
|:---:|:---:|:---:|:---:|
| **−₹24.36** | **+₹94.88** | **+14.85%** | **p = .341** |

## Jump to

[CFO memo](reports/cfo_memo.md) ·
[12 answers + SQL](SUBMISSION_MAP.md#m3-12-business-questions) ·
[Data quality audit](SUBMISSION_MAP.md#m1-data-quality-audit) ·
[Experiment readout](SUBMISSION_MAP.md#m4-experiment-readout) ·
[Bonus tabs](SUBMISSION_MAP.md#bonus) ·
[Walkthrough notes](#walkthrough-notes)

## How it works

```mermaid
flowchart LR
    A[Raw orders, customers, stores<br/>mixed timestamps, duplicates, refunds] --> B[Cleaning & validation<br/>dedupe · UTC→IST · city aliases · tests]
    B --> C[Clean delivered orders<br/>linked refunds + costs]
    C --> D[DuckDB SQL<br/>12 business answers]
    C --> E[Analysis engine<br/>unit economics · experiment · forecast]
    D --> F[Report + CFO memo]
    E --> G[Streamlit Cloud dashboard<br/>filters · drill-down · bonus tabs]
```

## Reviewer map

| Start here | What you'll find |
|---|---|
| [Submission map](SUBMISSION_MAP.md) | M1–M7, all 12 questions, bonuses, and where each is implemented |
| [Illustrated DOCX report](reports/Zippto_Night_Owl_Analysis_Report.docx) | Executive decision, flow diagrams, charts, full answer tables, methods, and SQL appendix |
| [Analysis report](reports/analysis_report.md) | Answer table with query references, quality counts, economics, experiment, halo, forecast |
| [CFO memo](reports/cfo_memo.md) | One-page decision, evidence, and risks |
| [`reports/build_docx_report.py`](reports/build_docx_report.py) | Rebuilds the DOCX from the checked-in analysis and SQL |
| [`sql/answers.sql`](sql/answers.sql) | DuckDB queries for the business questions and bonus checks |
| [`app.py`](app.py) | Dashboard filters, charts, drill-down, forecast, and safe Ask the Data templates |
| [CI workflow](.github/workflows/ci.yml) | Python tests and Streamlit AppTest smoke check |

## Live dashboard

The public [Zippto Night Owl dashboard](https://zipptonightowl-fxcjtrgdyr6uvtqp3w25uk.streamlit.app/)
includes:

- City, hour-band, launch-week, and experiment-group filters with order-level drill-down.
- Contribution margin by city/hour band, with night-store overhead included.
- Intention-to-treat experiment readout, confidence intervals, and weekly novelty trend.
- **Daytime halo**, **4-week night-demand forecast**, and fixed-template **Ask the data** tabs.

## Reproduce locally

Use Python 3.11 or newer from the repository root:

```powershell
python -m pip install -r requirements.txt
python -m src.build_report
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

To regenerate the illustrated Word report:

```powershell
python -m pip install python-docx Pillow
python reports/build_docx_report.py
```

To execute the DuckDB answer script after building the processed tables:

```powershell
python -c "from pathlib import Path; import duckdb; duckdb.connect().execute(Path('sql/answers.sql').read_text(encoding='utf-8'))"
```

`python -m src.build_report` regenerates the report and `data/processed/` tables. Processed data,
Python caches, virtual environments, and Streamlit secrets are excluded by `.gitignore`. Raw
challenge data is kept as supplied; no zip archives or credentials are required.

## Walkthrough notes

**Cleaning decision:** Explicit UTC timestamps are converted before the night/launch window is
assigned. For example, `2026-09-27T18:30Z` is `2026-09-28 00:00 IST`, so treating it as naive
would put it on the wrong date and in the wrong hour band. Naive source timestamps remain IST.

**Margin build-up:** Net revenue is `22% × (GMV − discount − linked refund) + delivery fee`.
Subtract the rider cost for the IST hour and ₹7 packaging per delivered order. Then subtract
₹2,300 for every night-enabled store on every calendar night: **896 store-nights = ₹2,060,800**,
including store-nights with no orders.

**Experiment caveat:** The 50:50 SRM check is not significant (exact p=.341). Conversion is
already about 89.5% and moves only +0.04 percentage points (exact 95% CI −0.79 to +0.88, p=.899),
while orders per assigned user rise by 0.129. The frequency result could still be affected by
non-compliance, exposure/measurement issues, or novelty; week-level tests are exploratory and
not corrected for multiple comparisons.

## AI use

AI helped scaffold the analysis and dashboard. Its proposed shortcut of charging only
order-active store-nights was rejected after checking the cost sheet against the full
enabled-store × calendar-night grid. The report records the verification and final counts.

## License

No project license is included. The public challenge dataset and this analysis should not be
treated as separately licensed by this repository.
