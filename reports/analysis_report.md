# Zippto Night Owl — analysis and decision

**Window:** 28 Sep–22 Nov 2026, IST · **Dataset:** 16 weeks, 340,249 raw rows · **Methods:** Python/pandas, SQL queries in [`sql/answers.sql`](../sql/answers.sql)

## CFO memo — 23 December 2026

### Decision
Do not roll out blanket free delivery for the midnight service. Hold expansion until a
pre-registered, targeted test demonstrates positive fully loaded night contribution. In the
meantime, test minimum baskets, selective pricing and store-hour consolidation by city/store.

### Evidence
1. **Fully loaded night economics are negative:** -₹24.36 per order versus
   ₹94.88 by day. The night result subtracts ₹2,060,800.00
   across 896 enabled store-nights, including zero-order nights.
2. **The offer increased frequency, not reach, and reduced variable margin:** night orders
   rose 14.9% per assigned user (95% CI
   0.067 to 0.126; p =
   1.66e-10). Conversion moved
   +0.04 pp (95% CI
   -0.79 to +0.88; p =
   0.899); variable margin was
   ₹362.12 versus
   ₹354.37 per assigned user.
3. **City economics are not uniform:** Hyderabad is lowest at
   -₹54.67 per night order. Night refunds are
   2.72% of GMV versus
   1.81% by day.

### Risks and next decision gate
Only eight post-launch weeks are observed; the four-week demand forecast is a short-range
baseline. Night-user daytime comparisons are observational, not proof of habit causality.
Experiment margin is variable contribution before shared fixed overhead. Require positive
fully loaded margin in a city-stratified follow-up before expanding.


## M1 — Data quality

    | Issue | Before | After / fix and edge case |
|---|---:|---|
| Duplicate order rows | 3,702 extra rows across 3,702 repeated IDs in 340,249 raw rows | 336,547 unique IDs; keep one row per ID. 1,547 repeated IDs differ only by source-system label; 0 conflicts in normalized order fields |
    | City spellings/case/spacing | 102,359 raw rows | 101,238 after de-dup; trim/case-normalize aliases before grouping into four canonical cities |
    | UTC vs IST timestamps | 102,224 UTC `Z` rows mixed with naive IST timestamps | 101,137 UTC rows remain after de-dup; convert explicit UTC to IST before date/night/week assignment; `2026-09-27T18:30Z` becomes launch midnight `2026-09-28 00:00 IST`, while naive timestamps remain IST |
    | Test orders | 917 raw test rows | 900 unique test rows removed after de-dup, so duplicated tests are counted/removed once |
    | Negative refund rows | 10,128 raw negative refund rows | 10,005 after de-dup/test filtering; all 10,005 linked to delivered orders by removing the `-R` suffix; 0 unmatched; refund rows are not counted as delivered orders |
| Missing fields | 280,899 blank promo codes; 18,921 blank delivery durations | Promo code is optional and left blank; missing durations occur on non-delivered statuses, with none among retained delivered orders |
| Status filter | DELIVERED 321,328; REFUNDED 10,128; CANCELLED 8,793 raw statuses | DELIVERED 316,981; REFUNDED 10,005; CANCELLED 8,661; only 316,981 delivered orders retained for order metrics |

The cleaning order is: count raw quality issues → remove repeated `order_id` rows → normalize
city values and timestamps → exclude tests → separate negative `REFUNDED` records and match the
base order by the `-R` suffix → keep `DELIVERED` orders. UTC-to-IST conversion happens before
the midnight/launch boundary is assigned; timezone-naive values are treated as IST. Refund rows
are linked to delivered orders and reduce that order's net GMV and revenue.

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
before shared fixed store overhead. Continuous outcomes use user-level Welch intervals/tests;
AOV uses a user-clustered ratio delta-method interval. Binary conversion uses conservative
Clopper-Pearson difference intervals and a two-sided Fisher exact test. CIs are 95%.

| Metric | Control | Free delivery | Difference (95% CI) | p |
|---|---:|---:|---:|---:|
| Conversion | 89.46% | 89.50% | 0.04 pp [-0.79, 0.88] pp | 0.8988 |
| Orders / assigned user | 4.071 | 4.201 | 0.129 [0.064, 0.195] | 0.0001155 |
| AOV (₹ / order) | ₹558.15 | ₹558.59 | ₹0.44 [-₹2.13, ₹3.01] | 0.7372 |
| Variable contribution / assigned user | ₹362.12 | ₹354.37 | -₹7.75 [-₹13.93, -₹1.57] | 0.01397 |
| Night orders / assigned user | 0.650 | 0.747 | 0.097 [0.067, 0.126] | 1.661e-10 |
| Night variable contribution / assigned user | ₹38.44 | ₹25.71 | -₹12.73 [-₹14.35, -₹11.12] | 7.309e-54 |

### Randomization checks

The 50:50 sample-ratio-mismatch check observed 20,902
control and 21,098 free-delivery
users (exact binomial p = 0.341).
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

### Why conversion did not move

The conversion definition is at least one delivered order over the full launch period. Both
assigned groups already convert at approximately 89.5%; free delivery changes conversion by
+0.04 pp (95% exact interval
[-0.79, +0.88] pp;
p = 0.8988). In contrast, orders per assigned user rise by
0.129 (95% CI
[0.064,
0.195]; p =
0.0001155). The observed lift is therefore on
frequency among the assigned population, not on the extensive margin of getting a user to place
any order. This does not identify why an individual user did not convert.

## Growth bonus — daytime halo and night-demand forecast

### Daytime outcomes by randomized assignment

These are intention-to-treat comparisons across all assigned users. Daytime GMV is gross GMV.

| Metric | Control | Free delivery | Difference (95% CI) | p |
|---|---:|---:|---:|---:|
| Day orders / assigned user | 3.421 | 3.454 | +0.033 [-0.026, +0.091] | 0.2752 |
| Gross daytime GMV / assigned user | ₹1,963.94 | ₹1,991.34 | ₹27.40 [-₹7.69, ₹62.48] | 0.1259 |
| Daytime conversion | 86.53% | 86.57% | +0.04 pp [-0.89, +0.97] pp | 0.9089 |

### Daytime behavior by observed night-order cohort

| Cohort | Assigned users | Day orders / user | Gross daytime GMV / user | Daytime conversion |
|---|---:|---:|---:|---:|
| No night order | 33,032 | 3.437 | ₹1,978.02 | 86.62% |
| 1+ night orders | 8,968 | 3.439 | ₹1,976.54 | 86.31% |

Night-user minus no-night-user differences:

- Day orders/user: +0.002 (95% CI [-0.069, +0.073]; p=0.9602).
- Gross daytime GMV/user: -₹1.48 (95% CI [-₹44.08, ₹41.12]; p=0.9458).
- Daytime conversion: -0.31 pp (exact 95% CI [-1.41, +0.76] pp; p=0.4426).

This comparison is observational: users are classified using their post-launch night behavior.
Night buyers may already be more engaged, so this is not evidence that night orders caused a
daytime habit. The randomized assignment comparison above is the causal test of the free-delivery
offer's effect on daytime outcomes.

### Four-week baseline night-demand forecast

Poisson log-linear baseline with weekday effects and a linear weekly trend; Pearson over-dispersion scaling; 95% mean and predictive intervals.

The forecast uses the eight observed post-launch weeks, weekday effects and a linear weekly trend.
The mean interval reflects parameter uncertainty; the prediction interval also includes
over-dispersed daily count noise. Four weeks is a short planning horizon, not a long-term seasonal
claim.

| Forecast week | City | Dates | Expected night orders | 95% mean CI | 95% prediction interval |
|---:|---|---|---:|---:|---:|
| 1 | All cities | 23 Nov–29 Nov | 3,441.0 | [3,344.0, 3,538.0] | [3,281.3, 3,600.7] |
| 2 | All cities | 30 Nov–06 Dec | 3,392.9 | [3,280.2, 3,505.6] | [3,223.9, 3,562.0] |
| 3 | All cities | 07 Dec–13 Dec | 3,345.5 | [3,217.1, 3,473.9] | [3,166.3, 3,524.7] |
| 4 | All cities | 14 Dec–20 Dec | 3,298.8 | [3,154.9, 3,442.6] | [3,108.7, 3,488.8] |
| 1 | Bengaluru | 23 Nov–29 Nov | 1,151.1 | [1,096.4, 1,205.8] | [1,060.7, 1,241.5] |
| 2 | Bengaluru | 30 Nov–06 Dec | 1,128.7 | [1,065.6, 1,191.8] | [1,033.5, 1,223.9] |
| 3 | Bengaluru | 07 Dec–13 Dec | 1,106.8 | [1,035.3, 1,178.2] | [1,006.3, 1,207.2] |
| 4 | Bengaluru | 14 Dec–20 Dec | 1,085.2 | [1,005.6, 1,164.8] | [979.3, 1,191.2] |
| 1 | Gurugram | 23 Nov–29 Nov | 633.3 | [595.3, 671.4] | [571.0, 695.6] |
| 2 | Gurugram | 30 Nov–06 Dec | 628.7 | [584.1, 673.2] | [562.3, 695.0] |
| 3 | Gurugram | 07 Dec–13 Dec | 624.0 | [572.9, 675.1] | [553.3, 694.8] |
| 4 | Gurugram | 14 Dec–20 Dec | 619.4 | [561.7, 677.1] | [543.9, 695.0] |
| 1 | Hyderabad | 23 Nov–29 Nov | 581.3 | [544.5, 618.0] | [520.6, 641.9] |
| 2 | Hyderabad | 30 Nov–06 Dec | 570.5 | [528.1, 613.0] | [506.6, 634.5] |
| 3 | Hyderabad | 07 Dec–13 Dec | 560.0 | [511.9, 608.1] | [492.4, 627.6] |
| 4 | Hyderabad | 14 Dec–20 Dec | 549.7 | [496.0, 603.3] | [478.4, 621.0] |
| 1 | Mumbai | 23 Nov–29 Nov | 1,076.1 | [1,019.3, 1,132.9] | [983.0, 1,169.2] |
| 2 | Mumbai | 30 Nov–06 Dec | 1,066.3 | [1,000.0, 1,132.6] | [967.3, 1,165.2] |
| 3 | Mumbai | 07 Dec–13 Dec | 1,056.6 | [980.6, 1,132.5] | [951.1, 1,162.0] |
| 4 | Mumbai | 14 Dec–20 Dec | 1,046.9 | [961.3, 1,132.5] | [934.6, 1,159.2] |

### Margin reconciliation: per-order and per-assigned-user views

Variable contribution is after discounts/refunds, hour-specific rider cost and ₹7 packaging.
Fully loaded margin subtracts the full night-store overhead from Night and All launch orders;
Day has no night-store charge. Per-user totals divide by all 42,000
assigned users, including users with no orders.

| Period | Orders | Variable margin total | Night store cost | Fully loaded total | Variable / order | Store / order | Fully loaded / order | Variable / user | Store / user | Fully loaded / user |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Day | 144,383 | ₹13,699,481.55 | ₹0.00 | ₹13,699,481.55 | ₹94.88 | ₹0.00 | ₹94.88 | ₹326.18 | ₹0.00 | ₹326.18 |
| Night | 29,343 | ₹1,345,906.95 | ₹2,060,800.00 | -₹714,893.05 | ₹45.87 | ₹70.23 | -₹24.36 | ₹32.05 | ₹49.07 | -₹17.02 |
| All launch orders | 173,726 | ₹15,045,388.50 | ₹2,060,800.00 | ₹12,984,588.50 | ₹86.60 | ₹11.86 | ₹74.74 | ₹358.22 | ₹49.07 | ₹309.16 |

## M7 — AI judgment

AI assisted with the first-pass Python analysis, dashboard scaffold and report structure. One
incorrect shortcut it proposed was allocating night-store overhead only to store-nights that had
orders. I caught this by comparing the cost sheet's rule with the enabled-store × calendar-night
grid: all 896 store-nights must cost ₹2,300 each, totaling ₹2,060,800, including zero-order nights.
The implementation and unit test both verify that full grid and total; the SQL/report/dashboard
use the same fully loaded margin definition. I also checked the cleaning counts against raw CSVs
and reconciled revenue, rider, packaging and refund treatment to the supplied cost files.

## Limitations

Results cover only the observed eight launch weeks. Refunds are attributed to their base order
using the supplied `-R` identifier convention. The experiment margin comparison excludes fixed
store overhead because that shared cost is not attributable to a randomized user's order; the
fully loaded company economics above do include it. Confidence intervals quantify sampling
uncertainty under the observed assignment, not uncertainty in the cost assumptions.
