from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from src.analysis import (
    answers,
    load_study,
    margin_by_city_band,
    margin_reconciliation,
    night_demand_forecast,
)


ROOT = Path(__file__).resolve().parents[1]


def _json_value(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, np.bool_):
        return bool(value)
    raise TypeError(f"Cannot serialize {type(value).__name__}")


def _money(value: float) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}₹{abs(value):,.2f}"


def _pct(value: float) -> str:
    return f"{value:.2f}%"


def _effect_line(name: str, values: dict, unit: str, percent: bool = False) -> str:
    def format_value(value: float) -> str:
        if percent:
            return _pct(value * 100)
        if unit == "₹":
            return _money(value)
        return f"{value:,.3f}{unit}"

    if percent:
        effect = (
            f"{values['difference'] * 100:.2f} pp "
            f"[{values['ci95_low'] * 100:.2f}, {values['ci95_high'] * 100:.2f}] pp"
        )
    else:
        effect = (
            f"{format_value(values['difference'])} "
            f"[{format_value(values['ci95_low'])}, {format_value(values['ci95_high'])}]"
        )
    return (
        f"| {name} | {format_value(values['control_mean'])} | "
        f"{format_value(values['free_delivery_mean'])} | {effect} | "
        f"{values['p_value']:.4g} |"
    )


def _build_memo(a: dict, study_end: str) -> str:
    night = a["6"]["night_margin_per_order_inr"]
    day = a["6"]["day_margin_per_order_inr"]
    worst_city = a["7"]["city_night_margin_rank"][0]
    experiment = a["12"]
    conversion = experiment["conversion"]
    night_frequency = experiment["night_orders_per_assigned_user"]
    margin_per_user = experiment["margin_before_store_per_assigned_user"]
    return f"""## CFO memo — 23 December 2026

### Decision
Do not roll out blanket free delivery for the midnight service. Hold expansion until a
pre-registered, targeted test demonstrates positive fully loaded night contribution. In the
meantime, test minimum baskets, selective pricing and store-hour consolidation by city/store.

### Evidence
1. **Fully loaded night economics are negative:** {_money(night)} per order versus
   {_money(day)} by day. The night result subtracts {_money(a['6']['night_store_cost_total_inr'])}
   across 896 enabled store-nights, including zero-order nights.
2. **The offer increased frequency, not reach, and reduced variable margin:** night orders
   rose {night_frequency['lift_pct']:.1f}% per assigned user (95% CI
   {night_frequency['ci95_low']:.3f} to {night_frequency['ci95_high']:.3f}; p =
   {night_frequency['p_value']:.3g}). Conversion moved
   {conversion['difference'] * 100:+.2f} pp (95% CI
   {conversion['ci95_low'] * 100:+.2f} to {conversion['ci95_high'] * 100:+.2f}; p =
   {conversion['p_value']:.3g}); variable margin was
   {_money(margin_per_user['control_mean'])} versus
   {_money(margin_per_user['free_delivery_mean'])} per assigned user.
3. **City economics are not uniform:** {worst_city['city']} is lowest at
   {_money(worst_city['margin_per_order'])} per night order. Night refunds are
   {_pct(a['9']['night_refund_rate_pct'])} of GMV versus
   {_pct(a['9']['day_refund_rate_pct'])} by day.

### Risks and next decision gate
Only eight post-launch weeks are observed; the four-week demand forecast is a short-range
baseline. Night-user daytime comparisons are observational, not proof of habit causality.
Experiment margin is variable contribution before shared fixed overhead. Require positive
fully loaded margin in a city-stratified follow-up before expanding.
"""


def build_report() -> Path:
    study = load_study(ROOT / "data" / "raw")
    answer = answers(study)
    bands = margin_by_city_band(study)
    reconciliation = margin_reconciliation(study)
    forecast = night_demand_forecast(study)
    experiment = answer["12"]

    processed = ROOT / "data" / "processed"
    reports = ROOT / "reports"
    processed.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)
    study.orders.to_csv(processed / "cleaned_orders.csv", index=False)
    study.store_nights.to_csv(processed / "store_nights.csv", index=False)
    study.assignments.to_csv(processed / "experiment_assignment.csv", index=False)
    (processed / "data_quality.json").write_text(
        json.dumps(study.quality, indent=2), encoding="utf-8"
    )
    (processed / "analysis_results.json").write_text(
        json.dumps(
            {
                "answers": answer,
                "margin_by_city_band": bands.to_dict("records"),
                "margin_reconciliation": reconciliation.to_dict("records"),
                "experiment": experiment,
                "night_demand_forecast": {
                    "model": forecast["model"],
                    "weekly": [
                        {
                            **row,
                            "period_start": row["period_start"].strftime("%Y-%m-%d"),
                            "period_end": row["period_end"].strftime("%Y-%m-%d"),
                        }
                        for row in forecast["weekly"].to_dict("records")
                    ],
                },
            },
            indent=2,
            default=_json_value,
        ),
        encoding="utf-8",
    )

    q2 = "; ".join(
        f"{row['city']} {_money(row['net_gmv'])}"
        for row in answer["2"]["net_gmv_by_city_inr"]
    )
    q7 = answer["7"]["city_night_margin_rank"]
    q12 = experiment["night_orders_per_assigned_user"]
    quality = study.quality
    raw_statuses = "; ".join(
        f"{name} {count:,}" for name, count in quality["status_counts_raw"].items()
    )
    clean_statuses = "; ".join(
        f"{name} {count:,}"
        for name, count in quality["status_counts_after_dedup_and_test_filter"].items()
    )
    table_rows = [
        ("1", f"{answer['1']['delivered_orders_after_cleaning']:,}", "`SELECT COUNT(*) FROM cleaned_orders;`"),
        ("2", q2, "`SELECT city, SUM(gmv-refunded_gmv) FROM launch_orders GROUP BY city ORDER BY 2 DESC;`"),
        ("3", _pct(answer["3"]["night_order_share_pct"]), "`SELECT 100*COUNT(*) FILTER (WHERE night)/COUNT(*) FROM launch_orders;`"),
        ("4", f"Night {_money(answer['4']['night_aov_inr'])}; day {_money(answer['4']['day_aov_inr'])}", "`AVG(gmv) FILTER (WHERE night)` and `FILTER (WHERE NOT night)`"),
        ("5", f"Night {_pct(answer['5']['night_on_time_pct'])}; day {_pct(answer['5']['day_on_time_pct'])}", "`AVG(delivered_minutes<=promised_minutes)` grouped by `night`"),
        ("6", f"Night {_money(answer['6']['night_margin_per_order_inr'])}; day {_money(answer['6']['day_margin_per_order_inr'])}", "`(SUM(margin_before_store)-SUM(store_nights.store_cost))/COUNT(*)` for night; day has no store cost"),
        ("7", f"{q7[0]['city']} at {_money(q7[0]['margin_per_order'])}/night order", "`GROUP BY city ORDER BY night_margin_per_order_inr LIMIT 1;`"),
        ("8", _pct(answer["8"]["night_repeat_rate_pct"]), "`100*COUNT(*) FILTER (WHERE night_orders>=2)/COUNT(*)` on night-customer counts"),
        ("9", f"Night {_pct(answer['9']['night_refund_rate_pct'])}; day {_pct(answer['9']['day_refund_rate_pct'])}", "`SUM(refunded_gmv)/SUM(gmv)` grouped by `night`"),
        ("10", f"{answer['10']['duplicate_order_rows_removed']:,} rows", "`SELECT COUNT(*)-COUNT(DISTINCT order_id) FROM raw_orders;`"),
        ("11", f"{answer['11']['raw_utc_timestamp_rows']:,} rows", "`COUNT(*) FILTER (WHERE ends_with(created_at,'Z'))` on raw rows"),
        ("12", f"Control {q12['control_mean']:.4f}; free delivery {q12['free_delivery_mean']:.4f} night orders / user; lift {q12['lift_pct']:.2f}%", "`AVG(night_orders)` by assigned group after a LEFT JOIN to launch orders"),
    ]
    answer_table = "\n".join(
        f"| {number} | {value} | {query} |" for number, value, query in table_rows
    )
    quality_table = f"""    | Issue | Before | After / fix and edge case |
|---|---:|---|
| Duplicate order rows | {quality['duplicate_rows_removed']:,} extra rows across {quality['duplicate_ids']:,} repeated IDs in {quality['raw_rows']:,} raw rows | {quality['unique_rows']:,} unique IDs; keep one row per ID. {quality['duplicate_source_system_conflict_groups']:,} repeated IDs differ only by source-system label; {quality['duplicate_material_conflict_groups']:,} conflicts in normalized order fields |
    | City spellings/case/spacing | {quality['city_alias_rows_raw']:,} raw rows | {quality['city_alias_rows_after_dedup']:,} after de-dup; trim/case-normalize aliases before grouping into four canonical cities |
    | UTC vs IST timestamps | {quality['utc_rows_raw']:,} UTC `Z` rows mixed with naive IST timestamps | {quality['utc_rows_after_dedup']:,} UTC rows remain after de-dup; convert explicit UTC to IST before date/night/week assignment; `2026-09-27T18:30Z` becomes launch midnight `2026-09-28 00:00 IST`, while naive timestamps remain IST |
    | Test orders | {quality['test_rows_raw']:,} raw test rows | {quality['test_rows_removed']:,} unique test rows removed after de-dup, so duplicated tests are counted/removed once |
    | Negative refund rows | {quality['refund_rows_raw']:,} raw negative refund rows | {quality['refund_rows']:,} after de-dup/test filtering; all {quality['refund_rows_linked_to_delivered']:,} linked to delivered orders by removing the `-R` suffix; {quality['refund_rows_unmatched']:,} unmatched; refund rows are not counted as delivered orders |
| Missing fields | {quality['missing_promo_code_raw']:,} blank promo codes; {quality['missing_delivered_minutes_raw']:,} blank delivery durations | Promo code is optional and left blank; missing durations occur on non-delivered statuses, with none among retained delivered orders |
| Status filter | {raw_statuses} raw statuses | {clean_statuses}; only {quality['delivered_orders']:,} delivered orders retained for order metrics |
"""
    margin_table = "\n".join(
        f"| {row.city} | {row.hour_band} | {row.orders:,} | {_money(row.net_revenue)} | "
        f"{_money(row.rider_cost)} | {_money(row.packaging_cost)} | "
        f"{_money(row.night_store_cost)} | {_money(row.margin_per_order)} |"
        for row in bands.itertuples(index=False)
    )
    effect_rows = [
        _effect_line("Conversion", experiment["conversion"], "", percent=True),
        _effect_line("Orders / assigned user", experiment["orders_per_assigned_user"], ""),
        _effect_line("AOV (₹ / order)", experiment["aov"], "₹"),
        _effect_line(
            "Variable contribution / assigned user",
            experiment["margin_before_store_per_assigned_user"],
            "₹",
        ),
        _effect_line(
            "Night orders / assigned user",
            experiment["night_orders_per_assigned_user"],
            "",
        ),
        _effect_line(
            "Night variable contribution / assigned user",
            experiment["night_margin_before_store_per_assigned_user"],
            "₹",
        ),
    ]
    weekly_rows = "\n".join(
        f"| {row['week']} | {row['control_mean']:.4f} | {row['free_delivery_mean']:.4f} | "
        f"{row['difference']:.4f} | [{row['ci95_low']:.4f}, {row['ci95_high']:.4f}] | "
        f"{row['p_value']:.4g} |"
        for row in experiment["weekly_night_orders"]
    )
    daytime_orders = experiment["day_orders_per_assigned_user"]
    daytime_gmv = experiment["day_gmv_per_assigned_user"]
    daytime_conversion = experiment["daytime_conversion"]
    daytime_itt_rows = "\n".join(
        [
            (
                f"| Day orders / assigned user | {daytime_orders['control_mean']:.3f} | "
                f"{daytime_orders['free_delivery_mean']:.3f} | "
                f"{daytime_orders['difference']:+.3f} "
                f"[{daytime_orders['ci95_low']:+.3f}, {daytime_orders['ci95_high']:+.3f}] | "
                f"{daytime_orders['p_value']:.4g} |"
            ),
            (
                f"| Gross daytime GMV / assigned user | "
                f"{_money(daytime_gmv['control_mean'])} | "
                f"{_money(daytime_gmv['free_delivery_mean'])} | "
                f"{_money(daytime_gmv['difference'])} "
                f"[{_money(daytime_gmv['ci95_low'])}, {_money(daytime_gmv['ci95_high'])}] | "
                f"{daytime_gmv['p_value']:.4g} |"
            ),
            (
                f"| Daytime conversion | {_pct(daytime_conversion['control_mean'] * 100)} | "
                f"{_pct(daytime_conversion['free_delivery_mean'] * 100)} | "
                f"{daytime_conversion['difference'] * 100:+.2f} pp "
                f"[{daytime_conversion['ci95_low'] * 100:+.2f}, "
                f"{daytime_conversion['ci95_high'] * 100:+.2f}] pp | "
                f"{daytime_conversion['p_value']:.4g} |"
            ),
        ]
    )
    cohort = experiment["daytime_by_night_cohort"]
    cohort_orders = cohort["day_orders_per_user"]
    cohort_gmv = cohort["day_gmv_per_user"]
    cohort_conversion = cohort["daytime_conversion"]
    cohort_rows = "\n".join(
        [
            (
                f"| No night order | {cohort['non_night_users']:,} | "
                f"{cohort_orders['non_night_users_mean']:.3f} | "
                f"{_money(cohort_gmv['non_night_users_mean'])} | "
                f"{_pct(cohort_conversion['non_night_users_mean'] * 100)} |"
            ),
            (
                f"| 1+ night orders | {cohort['night_users']:,} | "
                f"{cohort_orders['night_users_mean']:.3f} | "
                f"{_money(cohort_gmv['night_users_mean'])} | "
                f"{_pct(cohort_conversion['night_users_mean'] * 100)} |"
            ),
        ]
    )
    cohort_effects = "\n".join(
        [
            (
                f"- Day orders/user: {cohort_orders['difference']:+.3f} "
                f"(95% CI [{cohort_orders['ci95_low']:+.3f}, "
                f"{cohort_orders['ci95_high']:+.3f}]; p={cohort_orders['p_value']:.4g})."
            ),
            (
                f"- Gross daytime GMV/user: {_money(cohort_gmv['difference'])} "
                f"(95% CI [{_money(cohort_gmv['ci95_low'])}, "
                f"{_money(cohort_gmv['ci95_high'])}]; p={cohort_gmv['p_value']:.4g})."
            ),
            (
                f"- Daytime conversion: {cohort_conversion['difference'] * 100:+.2f} pp "
                f"(exact 95% CI [{cohort_conversion['ci95_low'] * 100:+.2f}, "
                f"{cohort_conversion['ci95_high'] * 100:+.2f}] pp; "
                f"p={cohort_conversion['p_value']:.4g})."
            ),
        ]
    )
    reconciliation_rows = "\n".join(
        f"| {row.period} | {row.orders:,} | {_money(row.variable_margin_total)} | "
        f"{_money(row.night_store_cost)} | {_money(row.fully_loaded_margin_total)} | "
        f"{_money(row.variable_margin_per_order)} | {_money(row.store_cost_per_order)} | "
        f"{_money(row.fully_loaded_margin_per_order)} | "
        f"{_money(row.variable_margin_per_assigned_user)} | "
        f"{_money(row.store_cost_per_assigned_user)} | "
        f"{_money(row.fully_loaded_margin_per_assigned_user)} |"
        for row in reconciliation.itertuples(index=False)
    )
    forecast_rows = "\n".join(
        f"| {row.forecast_week} | {row.city} | {row.period_start:%d %b}–"
        f"{row.period_end:%d %b} | {row.forecast_orders:,.1f} | "
        f"[{row.ci95_low:,.1f}, {row.ci95_high:,.1f}] | "
        f"[{row.prediction95_low:,.1f}, {row.prediction95_high:,.1f}] |"
        for row in forecast["weekly"].itertuples(index=False)
    )
    memo = _build_memo(answer, study.launch_end.strftime("%d %b %Y"))
    report = f"""# Zippto Night Owl — analysis and decision

**Window:** 28 Sep–{study.launch_end:%d %b %Y}, IST · **Dataset:** 16 weeks, 340,249 raw rows · **Methods:** Python/pandas, SQL queries in [`sql/answers.sql`](../sql/answers.sql)

{memo}

## M1 — Data quality

{quality_table}
The cleaning order is: count raw quality issues → remove repeated `order_id` rows → normalize
city values and timestamps → exclude tests → separate negative `REFUNDED` records and match the
base order by the `-R` suffix → keep `DELIVERED` orders. UTC-to-IST conversion happens before
the midnight/launch boundary is assigned; timezone-naive values are treated as IST. Refund rows
are linked to delivered orders and reduce that order's net GMV and revenue.

## M2 — Unit economics by city and hour band

Net revenue = 22% × (GMV − discount − linked refund) + delivery fee. Contribution subtracts
rider cost for the order's IST hour and ₹7 packaging. The night table also subtracts ₹2,300 for
each enabled store on every calendar night from launch through {study.launch_end:%d %b %Y};
the resulting 896 store-nights include zero-order nights.

| City | Hour band | Orders | Net revenue | Rider | Packaging | Night-store cost | Margin / order |
|---|---|---:|---:|---:|---:|---:|---:|
{margin_table}

**Conclusion:** day orders are contribution-positive; all four cities' night orders are
negative after fixed store costs. Hyderabad is the weakest city; Bengaluru is closest to
break-even but remains negative.

## M3 — Twelve business questions and query used

Every query is in [`sql/answers.sql`](../sql/answers.sql); this table states the exact metric
expression for each answer.

| # | Answer | Query |
|---|---|---|
{answer_table}

## M4 — Experiment readout

There are {experiment['assigned_users']['control']:,} control and
{experiment['assigned_users']['free_delivery']:,} free-delivery assigned users. The comparison
is by assigned user (intention-to-treat); conversion means at least one cleaned delivered order
since launch. AOV is total gross GMV divided by delivered orders. Margin is variable contribution
before shared fixed store overhead. Continuous outcomes use user-level Welch intervals/tests;
AOV uses a user-clustered ratio delta-method interval. Binary conversion uses conservative
Clopper-Pearson difference intervals and a two-sided Fisher exact test. CIs are 95%.

| Metric | Control | Free delivery | Difference (95% CI) | p |
|---|---:|---:|---:|---:|
{chr(10).join(effect_rows)}

### Randomization checks

The 50:50 sample-ratio-mismatch check observed {experiment['baseline']['sample_ratio_mismatch']['control']:,}
control and {experiment['baseline']['sample_ratio_mismatch']['free_delivery']:,} free-delivery
users (exact binomial p = {experiment['baseline']['sample_ratio_mismatch']['p_value']:.3f}).
City distribution: chi-square p = {experiment['baseline']['city_balance']['p_value']:.3f}.
Pre-launch orders per user: control
{experiment['baseline']['prelaunch_orders_per_user']['control_mean']:.3f}, free delivery
{experiment['baseline']['prelaunch_orders_per_user']['free_delivery_mean']:.3f},
p = {experiment['baseline']['prelaunch_orders_per_user']['p_value']:.3f}.
Pre-launch GMV per user: control
{_money(experiment['baseline']['prelaunch_gmv_per_user']['control_mean'])}, free delivery
{_money(experiment['baseline']['prelaunch_gmv_per_user']['free_delivery_mean'])},
p = {experiment['baseline']['prelaunch_gmv_per_user']['p_value']:.3f}. These checks do not show
material imbalance on the observed baseline variables; they cannot prove randomization was
perfect on unobserved factors.

### Novelty by launch week

| Week | Control night orders / user | Free-delivery night orders / user | Difference | 95% CI | p |
|---:|---:|---:|---:|---:|---:|
{weekly_rows}

The free-delivery advantage declines from week 1 and is effectively zero by week 8. Weekly tests
are exploratory and p-values are not adjusted for multiple comparisons, so do not treat a single
week as a definitive causal result.

### Why conversion did not move

The conversion definition is at least one delivered order over the full launch period. Both
assigned groups already convert at approximately 89.5%; free delivery changes conversion by
{experiment['conversion']['difference'] * 100:+.2f} pp (95% exact interval
[{experiment['conversion']['ci95_low'] * 100:+.2f}, {experiment['conversion']['ci95_high'] * 100:+.2f}] pp;
p = {experiment['conversion']['p_value']:.4g}). In contrast, orders per assigned user rise by
{experiment['orders_per_assigned_user']['difference']:.3f} (95% CI
[{experiment['orders_per_assigned_user']['ci95_low']:.3f},
{experiment['orders_per_assigned_user']['ci95_high']:.3f}]; p =
{experiment['orders_per_assigned_user']['p_value']:.4g}). The observed lift is therefore on
frequency among the assigned population, not on the extensive margin of getting a user to place
any order. This does not identify why an individual user did not convert.

## Growth bonus — daytime halo and night-demand forecast

### Daytime outcomes by randomized assignment

These are intention-to-treat comparisons across all assigned users. Daytime GMV is gross GMV.

| Metric | Control | Free delivery | Difference (95% CI) | p |
|---|---:|---:|---:|---:|
{daytime_itt_rows}

### Daytime behavior by observed night-order cohort

| Cohort | Assigned users | Day orders / user | Gross daytime GMV / user | Daytime conversion |
|---|---:|---:|---:|---:|
{cohort_rows}

Night-user minus no-night-user differences:

{cohort_effects}

This comparison is observational: users are classified using their post-launch night behavior.
Night buyers may already be more engaged, so this is not evidence that night orders caused a
daytime habit. The randomized assignment comparison above is the causal test of the free-delivery
offer's effect on daytime outcomes.

### Four-week baseline night-demand forecast

{forecast['model']}

The forecast uses the eight observed post-launch weeks, weekday effects and a linear weekly trend.
The mean interval reflects parameter uncertainty; the prediction interval also includes
over-dispersed daily count noise. Four weeks is a short planning horizon, not a long-term seasonal
claim.

| Forecast week | City | Dates | Expected night orders | 95% mean CI | 95% prediction interval |
|---:|---|---|---:|---:|---:|
{forecast_rows}

### Margin reconciliation: per-order and per-assigned-user views

Variable contribution is after discounts/refunds, hour-specific rider cost and ₹7 packaging.
Fully loaded margin subtracts the full night-store overhead from Night and All launch orders;
Day has no night-store charge. Per-user totals divide by all {experiment['assigned_users']['control'] + experiment['assigned_users']['free_delivery']:,}
assigned users, including users with no orders.

| Period | Orders | Variable margin total | Night store cost | Fully loaded total | Variable / order | Store / order | Fully loaded / order | Variable / user | Store / user | Fully loaded / user |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{reconciliation_rows}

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
"""
    output = reports / "analysis_report.md"
    output.write_text(report, encoding="utf-8")
    (reports / "cfo_memo.md").write_text(memo.rstrip() + "\n", encoding="utf-8")
    return output


if __name__ == "__main__":
    print(build_report())
