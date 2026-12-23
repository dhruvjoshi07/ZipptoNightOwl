from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from src.analysis import answers, load_study, margin_by_city_band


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
    return f"""## CFO memo — 23 December 2026

### Decision
Do not roll out blanket free delivery for the midnight service. Keep the service under a
city/store-level turnaround plan, and only scale subsidies where a pre-agreed contribution
threshold is met. Test minimum baskets, selective night pricing and store-hour consolidation
before committing to more overnight capacity.

### Evidence
1. **Night orders lose money after full night-store overhead:** contribution is
   **{_money(night)} per order**, versus **{_money(day)}** by day. The night figure includes
   ₹2,060,800 across all 896 enabled store-nights in the launch window, including nights with
   no orders.
2. **Free delivery changes frequency, not conversion, and weakens variable margin:** night
   orders per assigned user rose {experiment['night_orders_per_assigned_user']['lift_pct']:.1f}%
   (95% CI for the absolute difference:
   {experiment['night_orders_per_assigned_user']['ci95_low']:.3f} to
   {experiment['night_orders_per_assigned_user']['ci95_high']:.3f}; p < 0.001). Conversion
   changed by only {experiment['conversion']['difference'] * 100:.2f} percentage points
   (95% CI {experiment['conversion']['ci95_low'] * 100:.2f} to
   {experiment['conversion']['ci95_high'] * 100:.2f}; p =
   {experiment['conversion']['p_value']:.3f}). Variable contribution per assigned user was
   {_money(experiment['margin_before_store_per_assigned_user']['control_mean'])} in control
   and {_money(experiment['margin_before_store_per_assigned_user']['free_delivery_mean'])}
   with free delivery.
3. **Economics differ materially by city:** {worst_city['city']} is worst at
   {_money(worst_city['margin_per_order'])} per night order; all four cities are negative.
   Night refund rate is {_pct(a['9']['night_refund_rate_pct'])}, above the day rate of
   {_pct(a['9']['day_refund_rate_pct'])}.

### Risks and next decision gate
The estimate covers eight post-launch weeks through {study_end}; store costs are treated as
fixed for every enabled store-night. AOV uses gross GMV, while contribution uses refunds,
discounts, hour-specific rider cost and packaging. Experiment margin is variable contribution
before shared fixed store overhead; fixed overhead cannot be causally assigned to an individual
randomized user. Weekly lift falls to approximately zero by week 8, but those week-level
comparisons are secondary and unadjusted for multiple testing. Re-run a pre-registered,
city-stratified test after operational changes and require positive fully loaded night margin
before broader expansion.
"""


def build_report() -> Path:
    study = load_study(ROOT / "data" / "raw")
    answer = answers(study)
    bands = margin_by_city_band(study)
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
                "experiment": experiment,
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
    quality_table = f"""| Issue | Before | After / fix |
|---|---:|---|
| Duplicate order rows | {quality['duplicate_rows_removed']:,} extra rows across {quality['duplicate_ids']:,} repeated IDs in {quality['raw_rows']:,} raw rows | {quality['unique_rows']:,} unique IDs; keep one row per ID. {quality['duplicate_source_system_conflict_groups']:,} repeated IDs differ only by source-system label; {quality['duplicate_material_conflict_groups']:,} conflicts in normalized order fields |
| City spellings/case/spacing | {quality['city_alias_rows_raw']:,} raw rows | {quality['city_alias_rows_after_dedup']:,} after de-dup; map aliases to four canonical cities |
| UTC vs IST timestamps | {quality['utc_rows_raw']:,} UTC `Z` rows mixed with naive IST timestamps | {quality['utc_rows_after_dedup']:,} UTC rows remain after de-dup; convert explicit UTC to IST, retain naive values as IST |
| Test orders | {quality['test_rows_raw']:,} raw test rows | {quality['test_rows_removed']:,} unique test rows removed after de-dup |
| Negative refund rows | {quality['refund_rows_raw']:,} raw negative refund rows | {quality['refund_rows']:,} after de-dup/test filtering; all {quality['refund_rows_linked_to_delivered']:,} linked to delivered orders by removing the `-R` suffix; {quality['refund_rows_unmatched']:,} unmatched |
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
    memo = _build_memo(answer, study.launch_end.strftime("%d %b %Y"))
    report = f"""# Zippto Night Owl — analysis and decision

**Window:** 28 Sep–{study.launch_end:%d %b %Y}, IST · **Dataset:** 16 weeks, 340,249 raw rows · **Methods:** Python/pandas, SQL queries in [`sql/answers.sql`](../sql/answers.sql)

{memo}

## M1 — Data quality

{quality_table}
The cleaning order is: count raw quality issues → remove repeated `order_id` rows → normalize
city values and timestamps → exclude tests → separate negative `REFUNDED` records and match the
base order by the `-R` suffix → keep `DELIVERED` orders. Explicit `Z` timestamps are converted
from UTC to IST; timezone-naive values are treated as IST. Refund rows are linked to delivered
orders and reduce that order's net GMV and revenue.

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
before shared fixed store overhead. Welch user-level intervals/tests are used for means; AOV uses
a user-clustered ratio delta-method interval. Conversion uses a two-proportion z test. CIs are
95%; p-values are two-sided.

| Metric | Control | Free delivery | Difference (95% CI) | p |
|---|---:|---:|---:|---:|
{chr(10).join(effect_rows)}

### Randomization checks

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
"""
    output = reports / "analysis_report.md"
    output.write_text(report, encoding="utf-8")
    (reports / "cfo_memo.md").write_text(memo.rstrip() + "\n", encoding="utf-8")
    return output


if __name__ == "__main__":
    print(build_report())
