# Zippto Night Owl — submission map

This index maps the challenge rubric to the code, illustrated DOCX report, SQL, and live dashboard.

- **Full report:** [`reports/Zippto_Night_Owl_Analysis_Report.docx`](reports/Zippto_Night_Owl_Analysis_Report.docx)
- **Rebuild source:** [`reports/build_docx_report.py`](reports/build_docx_report.py)

## M1: Data quality audit

- **Implementation:** [`src/analysis.py`](src/analysis.py) → `load_study`
- **Counts and decisions:** M1 in the [DOCX report](reports/Zippto_Night_Owl_Analysis_Report.docx),
  [Markdown report](reports/analysis_report.md), and generated
  `data/processed/data_quality.json`
- **Coverage:** duplicate IDs and conflicts, city aliases, UTC/IST handling before the
  midnight/launch boundary, test orders, negative refund rows linked by `-R`, missing fields,
  and status filtering. The report records before/after counts and edge cases.
- **Tests:** [`tests/test_analysis.py`](tests/test_analysis.py) → cleaning and quality tests.

## M2: Unit economics

- **Calculation:** [`src/analysis.py`](src/analysis.py) → `margin_by_city_band` and
  `margin_reconciliation`
- **Queries:** [`sql/answers.sql`](sql/answers.sql) → Q6, Q7, and the margin reconciliation query
- **Presentation:** M2 in the [DOCX report](reports/Zippto_Night_Owl_Analysis_Report.docx),
  [Markdown report](reports/analysis_report.md), the dashboard's contribution
  chart, and the Daytime halo tab's per-order/per-assigned-user reconciliation.
- **Rule:** net revenue less hour-specific rider cost and ₹7 packaging; night additionally includes
  every enabled store-night at ₹2,300, even when it has no orders.

## M3: 12 business questions

- **Answers and query descriptions:** M3 in the [DOCX report](reports/Zippto_Night_Owl_Analysis_Report.docx)
  and [Markdown report](reports/analysis_report.md)
- **Executable SQL:** [`sql/answers.sql`](sql/answers.sql)
- **Answer engine:** [`src/analysis.py`](src/analysis.py) → `answers`

| Question | Report answer | SQL |
|---|---|---|
| Q1 — cleaned delivered orders | [Q1](reports/analysis_report.md) | [Q1](sql/answers.sql) |
| Q2 — net GMV by city | [Q2](reports/analysis_report.md) | [Q2](sql/answers.sql) |
| Q3 — night-order share | [Q3](reports/analysis_report.md) | [Q3](sql/answers.sql) |
| Q4 — night/day AOV | [Q4](reports/analysis_report.md) | [Q4](sql/answers.sql) |
| Q5 — night/day on-time rate | [Q5](reports/analysis_report.md) | [Q5](sql/answers.sql) |
| Q6 — night/day contribution | [Q6](reports/analysis_report.md) | [Q6](sql/answers.sql) |
| Q7 — weakest night-margin city | [Q7](reports/analysis_report.md) | [Q7](sql/answers.sql) |
| Q8 — night repeat rate | [Q8](reports/analysis_report.md) | [Q8](sql/answers.sql) |
| Q9 — night/day refund rate | [Q9](reports/analysis_report.md) | [Q9](sql/answers.sql) |
| Q10 — duplicate rows removed | [Q10](reports/analysis_report.md) | [Q10](sql/answers.sql) |
| Q11 — raw UTC timestamps | [Q11](reports/analysis_report.md) | [Q11](sql/answers.sql) |
| Q12 — experiment night orders/user and lift | [Q12](reports/analysis_report.md) | [Q12](sql/answers.sql) |

## M4: Experiment readout

- **Implementation:** [`src/analysis.py`](src/analysis.py) → `experiment_readout`,
  `_randomization_checks`, and `_weekly_night_readout`
- **Report:** M4 in the [DOCX report](reports/Zippto_Night_Owl_Analysis_Report.docx)
  and [Markdown report](reports/analysis_report.md)
- **Dashboard:** experiment section above the bonus tabs
- **Checks:** exact 50:50 SRM test; city and pre-launch balance; intention-to-treat conversion,
  frequency, AOV and variable margin; confidence intervals and p-values; week-by-week novelty.
- **Interpretation:** conversion is extensive-margin (any delivered order); the order-frequency
  difference is intensive-margin. Weekly tests are exploratory, not multiplicity-adjusted.

## M5: Dashboard

- **Entry point:** [`app.py`](app.py)
- **Live:** [Zippto Night Owl on Streamlit](https://zipptonightowl-fxcjtrgdyr6uvtqp3w25uk.streamlit.app/)
- **Controls:** City, hour band, launch week, experiment group.
- **Views:** filtered KPIs, orders-by-week, city/hour margin chart, order drill-down,
  experiment trend, daytime halo, four-week forecast, and bounded Ask the Data templates.

## M6: CFO memo

- **Standalone one-page memo:** [`reports/cfo_memo.md`](reports/cfo_memo.md)
- **Included in the DOCX report:** [`reports/Zippto_Night_Owl_Analysis_Report.docx`](reports/Zippto_Night_Owl_Analysis_Report.docx)
- **Analysis source:** [`reports/analysis_report.md`](reports/analysis_report.md)
- **Decision:** no blanket overnight free-delivery rollout; require positive fully loaded economics
  in a targeted follow-up.

## M7: AI judgment

- **Report section:** M7 in [`reports/analysis_report.md`](reports/analysis_report.md)
- **Verification:** the rejected active-store-night shortcut is checked against all 896 enabled
  store-nights (₹2,060,800 total), with an automated test.

## Bonus

- **Daytime halo:** randomized free-delivery vs control effects on daytime orders, gross GMV and
  conversion; an explicitly observational night-user vs no-night-user cohort comparison.
- **4-week night-demand forecast:** city-wise and overall daily forecasts, weekday effects,
  linear weekly trend, and 95% mean/prediction intervals; based on only eight observed weeks.
- **Margin reconciliation:** total, per-order and per-assigned-user views with the shared night
  overhead separated.
- **Ask the data:** fixed, pre-validated metric choices only; no arbitrary SQL or free-form LLM
  answers.

## Walkthrough prompts

1. **Cleaning edge case:** `2026-09-27T18:30Z` is midnight on launch day in IST; parse before
   assigning night and launch flags. Naive source values are already IST.
2. **Margin build:** show net revenue → rider and packaging → all enabled night-store costs.
   Reconcile −₹24.36/night order with −₹17.02/night contribution per assigned user.
3. **Could the experiment be wrong?** Discuss non-compliance/exposure quality, repeated-user
   outcomes and novelty; explain the SRM/baseline checks and why weekly comparisons are exploratory.

## Reproduce

From the repository root:

```powershell
python -m pip install -r requirements.txt
python -m src.build_report
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

To rebuild the DOCX deliverable, install `python-docx` and Pillow, then run
`python reports/build_docx_report.py`.

The GitHub Actions workflow runs the Python suite and a Streamlit AppTest smoke check on pushes
and pull requests.
