# Zippto Night Owl — analysis and decision

**Window:** 28 Sep–22 Nov 2026, IST · **Dataset:** 16 weeks, 340,249 raw rows · **Methods:** Python/pandas, SQL queries in [`sql/answers.sql`](../sql/answers.sql)

## CFO memo — 23 December 2026

### Decision
Do not roll out blanket free delivery for the midnight service. Keep the service under a
city/store-level turnaround plan, and only scale subsidies where a pre-agreed contribution
threshold is met. Test minimum baskets, selective night pricing and store-hour consolidation
before committing to more overnight capacity.

### Evidence
1. **Night orders lose money after full night-store overhead:** contribution is
   **-₹24.36 per order**, versus **₹94.88** by day. The night figure includes
   ₹2,060,800 across all 896 enabled store-nights in the launch window, including nights with
   no orders.
2. **Free delivery changes frequency, not conversion, and weakens variable margin:** night
   orders per assigned user rose 14.9%
   (95% CI for the absolute difference:
   0.067 to
   0.126; p < 0.001). Conversion
   changed by only 0.04 percentage points
   (95% CI -0.55 to
   0.63; p =
   0.891). Variable contribution per assigned user was
   ₹362.12 in control
   and ₹354.37
   with free delivery.
3. **Economics differ materially by city:** Hyderabad is worst at
   -₹54.67 per night order; all four cities are negative.
   Night refund rate is 2.72%, above the day rate of
   1.81%.

### Risks and next decision gate
The estimate covers eight post-launch weeks through 22 Nov 2026; store costs are treated as
fixed for every enabled store-night. AOV uses gross GMV, while contribution uses refunds,
discounts, hour-specific rider cost and packaging. Experiment margin is variable contribution
before shared fixed store overhead; fixed overhead cannot be causally assigned to an individual
randomized user. Weekly lift falls to approximately zero by week 8, but those week-level
comparisons are secondary and unadjusted for multiple testing. Re-run a pre-registered,
city-stratified test after operational changes and require positive fully loaded night margin
before broader expansion.


## M1 — Data quality

| Issue | Before | After / fix |
|---|---:|---|
| Duplicate order rows | 3,702 extra rows across 3,702 repeated IDs in 340,249 raw rows | 336,547 unique IDs; keep one row per ID. 1,547 repeated IDs differ only by source-system label; 0 conflicts in normalized order fields |
| City spellings/case/spacing | 102,359 raw rows | 101,238 after de-dup; map aliases to four canonical cities |
| UTC vs IST timestamps | 102,224 UTC `Z` rows mixed with naive IST timestamps | 101,137 UTC rows remain after de-dup; convert explicit UTC to IST, retain naive values as IST |
| Test orders | 917 raw test rows | 900 unique test rows removed after de-dup |
| Negative refund rows | 10,128 raw negative refund rows | 10,005 after de-dup/test filtering; all 10,005 linked to delivered orders by removing the `-R` suffix; 0 unmatched |
| Missing fields | 280,899 blank promo codes; 18,921 blank delivery durations | Promo code is optional and left blank; missing durations occur on non-delivered statuses, with none among retained delivered orders |
| Status filter | DELIVERED 321,328; REFUNDED 10,128; CANCELLED 8,793 raw statuses | DELIVERED 316,981; REFUNDED 10,005; CANCELLED 8,661; only 316,981 delivered orders retained for order metrics |

The cleaning order is: count raw quality issues → remove repeated `order_id` rows → normalize
city values and timestamps → exclude tests → separate negative `REFUNDED` records and match the
base order by the `-R` suffix → keep `DELIVERED` orders. Explicit `Z` timestamps are converted
from UTC to IST; timezone-naive values are treated as IST. Refund rows are linked to delivered
orders and reduce that order's net GMV and revenue.

## M2 — Unit economics by city and hour band

Net revenue = 22% × (GMV − discount − linked refund) + delivery fee. Contribution subtracts
rider cost for the order's IST hour and ₹7 packaging. The night table also subtracts ₹2,300 for
each enabled store on every calendar night from launch through 22 Nov 2026;
the resulting 896 store-nights include zero-order nights.

| City | Hour band | Orders | Net revenue | Rider | Packaging | Night-store cost | Margin / order |
|---|---|---:|---:|---:|---:|---:|---:|
| Bengaluru | Day (08-17) | 25,443 | ₹3,486,893.75 | ₹865,062.00 | ₹178,101.00 | ₹0.00 | ₹96.05 |
| Bengaluru | Early (04-07) | 1,432 | ₹200,379.02 | ₹48,688.00 | ₹10,024.00 | ₹0.00 | ₹98.93 |
| Bengaluru | Evening (18-23) | 21,804 | ₹2,956,820.20 | ₹780,992.00 | ₹152,628.00 | ₹0.00 | ₹92.79 |
| Bengaluru | Night (00-03) | 10,070 | ₹1,122,497.14 | ₹584,060.00 | ₹70,490.00 | ₹515,200.00 | -₹4.69 |
| Gurugram | Day (08-17) | 13,582 | ₹1,865,283.35 | ₹461,788.00 | ₹95,074.00 | ₹0.00 | ₹96.33 |
| Gurugram | Early (04-07) | 789 | ₹106,016.60 | ₹26,826.00 | ₹5,523.00 | ₹0.00 | ₹93.37 |
| Gurugram | Evening (18-23) | 11,399 | ₹1,563,257.39 | ₹408,454.00 | ₹79,793.00 | ₹0.00 | ₹94.31 |
| Gurugram | Night (00-03) | 5,239 | ₹575,513.10 | ₹303,862.00 | ₹36,673.00 | ₹515,200.00 | -₹53.49 |
| Hyderabad | Day (08-17) | 13,573 | ₹1,847,123.46 | ₹461,482.00 | ₹95,011.00 | ₹0.00 | ₹95.09 |
| Hyderabad | Early (04-07) | 768 | ₹107,193.39 | ₹26,112.00 | ₹5,376.00 | ₹0.00 | ₹98.57 |
| Hyderabad | Evening (18-23) | 11,240 | ₹1,542,828.59 | ₹402,608.00 | ₹78,680.00 | ₹0.00 | ₹94.44 |
| Hyderabad | Night (00-03) | 5,061 | ₹567,464.58 | ₹293,538.00 | ₹35,427.00 | ₹515,200.00 | -₹54.67 |
| Mumbai | Day (08-17) | 23,252 | ₹3,174,722.72 | ₹790,568.00 | ₹162,764.00 | ₹0.00 | ₹95.54 |
| Mumbai | Early (04-07) | 1,340 | ₹181,021.08 | ₹45,560.00 | ₹9,380.00 | ₹0.00 | ₹94.09 |
| Mumbai | Evening (18-23) | 19,761 | ₹2,704,893.01 | ₹708,130.00 | ₹138,327.00 | ₹0.00 | ₹94.05 |
| Mumbai | Night (00-03) | 8,973 | ₹987,727.13 | ₹520,434.00 | ₹62,811.00 | ₹515,200.00 | -₹12.34 |

**Conclusion:** day orders are contribution-positive; all four cities' night orders are
negative after fixed store costs. Hyderabad is the weakest city; Bengaluru is closest to
break-even but remains negative.

## M3 — Twelve business questions and query used

Every query is in [`sql/answers.sql`](../sql/answers.sql); this table states the exact metric
expression for each answer.

| # | Answer | Query |
|---|---|---|
| 1 | 316,981 | `SELECT COUNT(*) FROM cleaned_orders;` |
| 2 | Bengaluru ₹32,123,771.74; Mumbai ₹29,164,027.49; Gurugram ₹17,017,372.66; Hyderabad ₹16,815,852.52 | `SELECT city, SUM(gmv-refunded_gmv) FROM launch_orders GROUP BY city ORDER BY 2 DESC;` |
| 3 | 16.89% | `SELECT 100*COUNT(*) FILTER (WHERE night)/COUNT(*) FROM launch_orders;` |
| 4 | Night ₹475.08; day ₹575.30 | `AVG(gmv) FILTER (WHERE night)` and `FILTER (WHERE NOT night)` |
| 5 | Night 80.31%; day 66.58% | `AVG(delivered_minutes<=promised_minutes)` grouped by `night` |
| 6 | Night -₹24.36; day ₹94.88 | `(SUM(margin_before_store)-SUM(store_nights.store_cost))/COUNT(*)` for night; day has no store cost |
| 7 | Hyderabad at -₹54.67/night order | `GROUP BY city ORDER BY night_margin_per_order_inr LIMIT 1;` |
| 8 | 85.72% | `100*COUNT(*) FILTER (WHERE night_orders>=2)/COUNT(*)` on night-customer counts |
| 9 | Night 2.72%; day 1.81% | `SUM(refunded_gmv)/SUM(gmv)` grouped by `night` |
| 10 | 3,702 rows | `SELECT COUNT(*)-COUNT(DISTINCT order_id) FROM raw_orders;` |
| 11 | 102,224 rows | `COUNT(*) FILTER (WHERE ends_with(created_at,'Z'))` on raw rows |
| 12 | Control 0.6501; free delivery 0.7467 night orders / user; lift 14.85% | `AVG(night_orders)` by assigned group after a LEFT JOIN to launch orders |

## M4 — Experiment readout

There are 20,902 control and
21,098 free-delivery assigned users. The comparison
is by assigned user (intention-to-treat); conversion means at least one cleaned delivered order
since launch. AOV is total gross GMV divided by delivered orders. Margin is variable contribution
before shared fixed store overhead. Welch user-level intervals/tests are used for means; AOV uses
a user-clustered ratio delta-method interval. Conversion uses a two-proportion z test. CIs are
95%; p-values are two-sided.

| Metric | Control | Free delivery | Difference (95% CI) | p |
|---|---:|---:|---:|---:|
| Conversion | 89.46% | 89.50% | 0.04 pp [-0.55, 0.63] pp | 0.8909 |
| Orders / assigned user | 4.071 | 4.201 | 0.129 [0.064, 0.195] | 0.0001155 |
| AOV (₹ / order) | ₹558.15 | ₹558.59 | ₹0.44 [-₹2.13, ₹3.01] | 0.7372 |
| Variable contribution / assigned user | ₹362.12 | ₹354.37 | -₹7.75 [-₹13.93, -₹1.57] | 0.01397 |
| Night orders / assigned user | 0.650 | 0.747 | 0.097 [0.067, 0.126] | 1.661e-10 |
| Night variable contribution / assigned user | ₹38.44 | ₹25.71 | -₹12.73 [-₹14.35, -₹11.12] | 7.309e-54 |

### Randomization checks

City distribution: chi-square p = 0.492.
Pre-launch orders per user: control
3.414, free delivery
3.408,
p = 0.826.
Pre-launch GMV per user: control
₹1,972.91, free delivery
₹1,961.78,
p = 0.534. These checks do not show
material imbalance on the observed baseline variables; they cannot prove randomization was
perfect on unobserved factors.

### Novelty by launch week

| Week | Control night orders / user | Free-delivery night orders / user | Difference | 95% CI | p |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.0794 | 0.1084 | 0.0290 | [0.0222, 0.0358] | 5.608e-17 |
| 2 | 0.0789 | 0.1003 | 0.0214 | [0.0149, 0.0280] | 1.307e-10 |
| 3 | 0.0851 | 0.0954 | 0.0103 | [0.0037, 0.0169] | 0.002333 |
| 4 | 0.0790 | 0.0904 | 0.0114 | [0.0051, 0.0177] | 0.0003788 |
| 5 | 0.0801 | 0.0883 | 0.0082 | [0.0019, 0.0145] | 0.01123 |
| 6 | 0.0815 | 0.0917 | 0.0102 | [0.0038, 0.0166] | 0.001745 |
| 7 | 0.0819 | 0.0880 | 0.0061 | [-0.0003, 0.0125] | 0.06195 |
| 8 | 0.0843 | 0.0842 | -0.0000 | [-0.0063, 0.0063] | 0.994 |

The free-delivery advantage declines from week 1 and is effectively zero by week 8. Weekly tests
are exploratory and p-values are not adjusted for multiple comparisons, so do not treat a single
week as a definitive causal result.

## M7 — AI judgment

AI assisted with the first-pass Python analysis, dashboard scaffold and report structure. I
checked cleaning counts against raw CSVs, reconciled formulas to `cost_sheet.json` and the rider
cost sheet, and added tests for timezone conversion, de-duplication and zero-order store-nights.
One proposed shortcut was to spread night-store cost only across store-nights that had orders.
That is wrong for this brief: empty store-nights must count. I rejected the shortcut and built
the complete enabled-store × calendar-night grid before calculating contribution.

## Limitations

Results cover only the observed eight launch weeks. Refunds are attributed to their base order
using the supplied `-R` identifier convention. The experiment margin comparison excludes fixed
store overhead because that shared cost is not attributable to a randomized user's order; the
fully loaded company economics above do include it. Confidence intervals quantify sampling
uncertainty under the observed assignment, not uncertainty in the cost assumptions.
