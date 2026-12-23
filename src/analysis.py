from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats


LAUNCH_DATE = pd.Timestamp("2026-09-28")
CITY_ALIASES = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


class Study:
    def __init__(
        self,
        orders: pd.DataFrame,
        refunds: pd.DataFrame,
        store_nights: pd.DataFrame,
        assignments: pd.DataFrame,
        customers: pd.DataFrame,
        costs: dict,
        quality: dict,
        launch_end: pd.Timestamp,
    ) -> None:
        self.orders = orders
        self.refunds = refunds
        self.store_nights = store_nights
        self.assignments = assignments
        self.customers = customers
        self.costs = costs
        self.quality = quality
        self.launch_end = launch_end


def _normalize_city(values: pd.Series) -> pd.Series:
    normalized = values.astype("string").str.strip().str.lower().map(CITY_ALIASES)
    if normalized.isna().any():
        unknown = sorted(values[normalized.isna()].dropna().astype(str).unique())
        raise ValueError(f"Unmapped city values: {unknown}")
    return normalized


def _parse_ist_timestamps(values: pd.Series) -> tuple[pd.Series, pd.Series]:
    text = values.astype("string").str.strip()
    utc_mask = text.str.endswith("Z", na=False) | text.str.endswith("+00:00", na=False)
    parsed = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    if utc_mask.any():
        parsed.loc[utc_mask] = (
            pd.to_datetime(text.loc[utc_mask], utc=True, errors="coerce")
            .dt.tz_convert("Asia/Kolkata")
            .dt.tz_localize(None)
        )
    if (~utc_mask).any():
        parsed.loc[~utc_mask] = pd.to_datetime(
            text.loc[~utc_mask], format="mixed", errors="coerce"
        )
    if parsed.isna().any():
        raise ValueError(f"Unable to parse {int(parsed.isna().sum())} order timestamps")
    return parsed, utc_mask


def load_study(data_dir: str | Path = "data/raw") -> Study:
    data_dir = Path(data_dir)
    raw = pd.read_csv(data_dir / "orders.csv", dtype={"order_id": "string"})
    raw_rows = len(raw)
    raw_timestamps = raw["created_at"].astype("string")
    raw_utc_mask = raw_timestamps.str.endswith("Z", na=False) | raw_timestamps.str.endswith(
        "+00:00", na=False
    )
    raw["city_normalized"] = _normalize_city(raw["city"])
    raw["created_at_ist"], raw_utc_mask = _parse_ist_timestamps(raw["created_at"])
    raw["is_test_normalized"] = raw["is_test"].astype("string").str.lower().eq("true")
    for column in ("gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"):
        raw[column] = pd.to_numeric(raw[column], errors="coerce")

    duplicate_mask = raw.duplicated("order_id", keep="first")
    duplicates_removed = int(duplicate_mask.sum())
    duplicate_groups = raw.loc[raw.duplicated("order_id", keep=False)]
    comparable_columns = [
        "customer_id",
        "store_id",
        "rider_id",
        "city_normalized",
        "created_at_ist",
        "status",
        "gmv",
        "discount",
        "delivery_fee",
        "promo_code",
        "promised_minutes",
        "delivered_minutes",
        "is_test_normalized",
    ]
    duplicate_conflicts = (
        duplicate_groups.groupby("order_id")[comparable_columns]
        .nunique(dropna=False)
        .gt(1)
        .any(axis=1)
    )
    if duplicate_conflicts.any():
        raise ValueError(
            f"{int(duplicate_conflicts.sum())} duplicate order IDs have conflicting order data"
        )
    duplicate_source_conflicts = int(
        duplicate_groups.groupby("order_id")["source_system"].nunique().gt(1).sum()
    )
    unique = raw.loc[~duplicate_mask].copy()

    city_alias_rows_raw = int(
        (raw["city_normalized"] != raw["city"].astype("string").str.strip()).sum()
    )
    city_alias_rows_unique = int(
        (unique["city_normalized"] != unique["city"].astype("string").str.strip()).sum()
    )
    utc_unique = int(raw_utc_mask.loc[~duplicate_mask].sum())
    unique["city"] = unique["city_normalized"]
    unique["created_at"] = unique["created_at_ist"]
    unique["is_test"] = unique["is_test_normalized"]
    unique = unique.drop(
        columns=["city_normalized", "created_at_ist", "is_test_normalized"]
    )
    test_rows_raw = int(raw["is_test_normalized"].sum())
    test_rows = int(unique["is_test"].sum())
    real_rows = unique.loc[~unique["is_test"]].copy()

    status_counts_raw = raw["status"].value_counts().to_dict()
    status_counts_unique = unique["status"].value_counts().to_dict()
    status_counts = real_rows["status"].value_counts().to_dict()
    delivered_minutes_missing_by_status = (
        raw.assign(delivered_minutes_missing=raw["delivered_minutes"].isna())
        .groupby("status")["delivered_minutes_missing"]
        .sum()
        .astype(int)
        .to_dict()
    )
    delivered = real_rows.loc[real_rows["status"].eq("DELIVERED")].copy()
    refund_rows = real_rows.loc[
        real_rows["status"].eq("REFUNDED") & real_rows["gmv"].lt(0)
    ].copy()
    refunds_before_link = len(refund_rows)
    refunds = refund_rows.assign(
        base_order_id=refund_rows["order_id"].str.replace(r"-R$", "", regex=True),
        refunded_gmv=-refund_rows["gmv"],
    )
    refunds = refunds[
        ["base_order_id", "refunded_gmv", "city", "created_at", "customer_id"]
    ]

    delivered["base_order_id"] = delivered["order_id"]
    refund_totals = refunds.groupby("base_order_id", as_index=False)["refunded_gmv"].sum()
    delivered = delivered.merge(
        refund_totals, on="base_order_id", how="left", validate="one_to_one"
    )
    delivered["refunded_gmv"] = delivered["refunded_gmv"].fillna(0.0)
    matched_refund_ids = set(delivered.loc[delivered["refunded_gmv"].gt(0), "base_order_id"])
    refunds_linked = refunds[refunds["base_order_id"].isin(matched_refund_ids)].copy()
    unmatched_refund_rows = refunds_before_link - len(refunds_linked)
    delivered = delivered.drop(columns="base_order_id")

    delivered["hour"] = delivered["created_at"].dt.hour
    delivered["date"] = delivered["created_at"].dt.normalize()
    delivered["week"] = (
        ((delivered["date"] - LAUNCH_DATE).dt.days // 7 + 1)
        .where(delivered["date"] >= LAUNCH_DATE)
        .astype("Int64")
    )
    delivered["night"] = delivered["hour"].between(0, 3)
    delivered["hour_band"] = pd.cut(
        delivered["hour"],
        bins=[-1, 3, 7, 17, 23],
        labels=["Night (00-03)", "Early (04-07)", "Day (08-17)", "Evening (18-23)"],
    ).astype("string")
    delivered["since_launch"] = delivered["created_at"].ge(LAUNCH_DATE)

    costs = pd.read_json(data_dir / "cost_sheet.json", typ="series").to_dict()
    rider_cost = pd.read_csv(data_dir / "cost_rider_by_hour.csv")
    rider_cost["hour"] = pd.to_numeric(rider_cost["hour"], errors="raise").astype(int)
    delivered = delivered.merge(rider_cost, on="hour", how="left", validate="many_to_one")
    if delivered["rider_cost_per_order"].isna().any():
        raise ValueError("Rider cost sheet is missing one or more order hours")
    delivered["net_revenue"] = (
        (delivered["gmv"] - delivered["discount"] - delivered["refunded_gmv"])
        * float(costs["gross_margin_on_goods"])
        + delivered["delivery_fee"]
    )
    delivered["variable_cost"] = (
        delivered["rider_cost_per_order"] + float(costs["packaging_cost_per_order"])
    )
    delivered["margin_before_store"] = delivered["net_revenue"] - delivered["variable_cost"]

    stores = pd.read_csv(data_dir / "stores.csv")
    stores["city"] = _normalize_city(stores["city"])
    stores["night_enabled"] = stores["night_enabled"].astype("string").str.lower().eq("true")
    launch_orders = delivered.loc[delivered["since_launch"]]
    if launch_orders.empty:
        raise ValueError("No delivered orders exist on or after the launch date")
    launch_end = launch_orders["date"].max()
    night_dates = pd.date_range(LAUNCH_DATE, launch_end, freq="D")
    enabled_stores = stores.loc[stores["night_enabled"], ["store_id", "city"]]
    store_nights = enabled_stores.merge(pd.DataFrame({"date": night_dates}), how="cross")
    store_nights["store_cost"] = float(
        costs["night_store_cost_per_store_per_night_inr"]
    )
    store_nights["week"] = ((store_nights["date"] - LAUNCH_DATE).dt.days // 7 + 1).astype(int)

    assignments = pd.read_csv(data_dir / "experiment_assignment.csv")
    customers = pd.read_csv(data_dir / "customers.csv")
    customers["city"] = _normalize_city(customers["city"])
    quality = {
        "raw_rows": raw_rows,
        "duplicate_rows_removed": duplicates_removed,
        "duplicate_ids": int(duplicate_groups["order_id"].nunique()),
        "duplicate_source_system_conflict_groups": duplicate_source_conflicts,
        "duplicate_material_conflict_groups": int(duplicate_conflicts.sum()),
        "unique_rows": len(unique),
        "status_counts_raw": {str(key): int(value) for key, value in status_counts_raw.items()},
        "status_counts_after_dedup": {
            str(key): int(value) for key, value in status_counts_unique.items()
        },
        "utc_rows_raw": int(raw_utc_mask.sum()),
        "utc_rows_after_dedup": utc_unique,
        "city_alias_rows_raw": city_alias_rows_raw,
        "city_alias_rows_after_dedup": city_alias_rows_unique,
        "test_rows_raw": test_rows_raw,
        "test_rows_removed": test_rows,
        "rows_after_test_filter": len(real_rows),
        "status_counts_after_dedup_and_test_filter": {
            str(key): int(value) for key, value in status_counts.items()
        },
        "missing_promo_code_raw": int(raw["promo_code"].isna().sum()),
        "missing_delivered_minutes_raw": int(raw["delivered_minutes"].isna().sum()),
        "missing_delivered_minutes_by_status": {
            str(key): int(value)
            for key, value in delivered_minutes_missing_by_status.items()
        },
        "delivered_orders": len(delivered),
        "refund_rows_raw": int(
            (raw["status"].eq("REFUNDED") & pd.to_numeric(raw["gmv"], errors="coerce").lt(0)).sum()
        ),
        "refund_rows": refunds_before_link,
        "refund_rows_linked_to_delivered": len(refunds_linked),
        "refund_rows_unmatched": unmatched_refund_rows,
        "timestamp_parse_failures": 0,
    }
    return Study(
        orders=delivered,
        refunds=refunds_linked,
        store_nights=store_nights,
        assignments=assignments,
        customers=customers,
        costs=costs,
        quality=quality,
        launch_end=launch_end,
    )


def _net_gmv(orders: pd.DataFrame) -> float:
    return float((orders["gmv"] - orders["refunded_gmv"]).sum())


def answers(study: Study) -> dict:
    orders = study.orders
    launch = orders.loc[orders["since_launch"]].copy()
    night = launch.loc[launch["night"]]
    day = launch.loc[~launch["night"]]
    night_cost = float(
        study.store_nights.loc[study.store_nights["date"].le(study.launch_end), "store_cost"].sum()
    )
    night_orders = len(night)
    city_net_gmv = (
        launch.groupby("city")
        .apply(_net_gmv, include_groups=False)
        .sort_values(ascending=False)
    )
    city_night = []
    for city, city_orders in launch.loc[launch["night"]].groupby("city"):
        fixed_cost = study.store_nights.loc[
            study.store_nights["city"].eq(city)
            & study.store_nights["date"].le(study.launch_end),
            "store_cost",
        ].sum()
        cm = (city_orders["margin_before_store"].sum() - fixed_cost) / len(city_orders)
        city_night.append({"city": city, "orders": len(city_orders), "margin_per_order": cm})
    city_night = sorted(city_night, key=lambda row: row["margin_per_order"])
    answer_values = {
        "1": {"delivered_orders_after_cleaning": int(len(orders))},
        "2": {
            "net_gmv_by_city_inr": [
                {"city": city, "net_gmv": float(value)}
                for city, value in city_net_gmv.items()
            ]
        },
        "3": {"night_order_share_pct": 100 * len(night) / len(launch)},
        "4": {
            "night_aov_inr": float(night["gmv"].mean()),
            "day_aov_inr": float(day["gmv"].mean()),
        },
        "5": {
            "night_on_time_pct": 100
            * night["delivered_minutes"].le(night["promised_minutes"]).mean(),
            "day_on_time_pct": 100
            * day["delivered_minutes"].le(day["promised_minutes"]).mean(),
        },
        "6": {
            "night_margin_per_order_inr": (
                night["margin_before_store"].sum() - night_cost
            )
            / night_orders,
            "day_margin_per_order_inr": float(day["margin_before_store"].mean()),
            "night_store_cost_total_inr": night_cost,
        },
        "7": {"city_night_margin_rank": city_night},
        "8": {
            "night_repeat_rate_pct": 100
            * (night.groupby("customer_id").size().ge(2).mean())
        },
        "9": {
            "night_refund_rate_pct": 100 * night["refunded_gmv"].sum() / night["gmv"].sum(),
            "day_refund_rate_pct": 100 * day["refunded_gmv"].sum() / day["gmv"].sum(),
        },
        "10": {"duplicate_order_rows_removed": study.quality["duplicate_rows_removed"]},
        "11": {"raw_utc_timestamp_rows": study.quality["utc_rows_raw"]},
        "12": {},
    }
    answer_values["12"] = experiment_readout(study)
    return answer_values


def margin_by_city_band(study: Study) -> pd.DataFrame:
    launch = study.orders.loc[study.orders["since_launch"]]
    rows = []
    for (city, band), orders in launch.groupby(["city", "hour_band"], observed=True):
        fixed_cost = 0.0
        if band == "Night (00-03)":
            fixed_cost = study.store_nights.loc[
                study.store_nights["city"].eq(city)
                & study.store_nights["date"].le(study.launch_end),
                "store_cost",
            ].sum()
        rows.append(
            {
                "city": city,
                "hour_band": band,
                "orders": len(orders),
                "net_revenue": orders["net_revenue"].sum(),
                "rider_cost": orders["rider_cost_per_order"].sum(),
                "packaging_cost": len(orders) * float(study.costs["packaging_cost_per_order"]),
                "night_store_cost": fixed_cost,
                "contribution_margin": orders["margin_before_store"].sum() - fixed_cost,
                "margin_per_order": (
                    orders["margin_before_store"].sum() - fixed_cost
                )
                / len(orders),
            }
        )
    return pd.DataFrame(rows).sort_values(["city", "hour_band"]).reset_index(drop=True)


def _welch_summary(control: np.ndarray, treatment: np.ndarray) -> dict:
    control = np.asarray(control, dtype=float)
    treatment = np.asarray(treatment, dtype=float)
    difference = treatment.mean() - control.mean()
    se = np.sqrt(control.var(ddof=1) / len(control) + treatment.var(ddof=1) / len(treatment))
    df_num = (control.var(ddof=1) / len(control) + treatment.var(ddof=1) / len(treatment)) ** 2
    df_den = (control.var(ddof=1) / len(control)) ** 2 / (len(control) - 1) + (
        treatment.var(ddof=1) / len(treatment)
    ) ** 2 / (len(treatment) - 1)
    df = df_num / df_den if df_den else len(control) + len(treatment) - 2
    critical = stats.t.ppf(0.975, df)
    p_value = stats.ttest_ind(treatment, control, equal_var=False).pvalue
    return {
        "control_mean": float(control.mean()),
        "free_delivery_mean": float(treatment.mean()),
        "difference": float(difference),
        "ci95_low": float(difference - critical * se),
        "ci95_high": float(difference + critical * se),
        "p_value": float(p_value),
    }


def _mean_ci95(values: np.ndarray) -> tuple[float, float]:
    values = np.asarray(values, dtype=float)
    mean = float(values.mean())
    if len(values) < 2:
        return mean, mean
    se = values.std(ddof=1) / np.sqrt(len(values))
    critical = stats.t.ppf(0.975, len(values) - 1)
    return float(mean - critical * se), float(mean + critical * se)


def _ratio_difference_ci(
    control_num: np.ndarray,
    control_den: np.ndarray,
    treatment_num: np.ndarray,
    treatment_den: np.ndarray,
) -> dict:
    control_num = np.asarray(control_num, dtype=float)
    control_den = np.asarray(control_den, dtype=float)
    treatment_num = np.asarray(treatment_num, dtype=float)
    treatment_den = np.asarray(treatment_den, dtype=float)
    control_ratio = control_num.sum() / control_den.sum()
    treatment_ratio = treatment_num.sum() / treatment_den.sum()
    control_influence = control_num - control_ratio * control_den
    treatment_influence = treatment_num - treatment_ratio * treatment_den
    control_var = (
        len(control_influence) * control_influence.var(ddof=1) / control_den.sum() ** 2
    )
    treatment_var = (
        len(treatment_influence) * treatment_influence.var(ddof=1) / treatment_den.sum() ** 2
    )
    se = float(np.sqrt(control_var + treatment_var))
    diff = float(treatment_ratio - control_ratio)
    return {
        "control_mean": float(control_ratio),
        "free_delivery_mean": float(treatment_ratio),
        "difference": diff,
        "ci95_low": diff - 1.96 * se,
        "ci95_high": diff + 1.96 * se,
        "p_value": float(2 * stats.norm.sf(abs(diff / se))) if se else 1.0,
    }


def _proportion_summary(control: np.ndarray, treatment: np.ndarray) -> dict:
    control = np.asarray(control, dtype=float)
    treatment = np.asarray(treatment, dtype=float)
    control_rate = control.mean()
    treatment_rate = treatment.mean()
    difference = treatment_rate - control_rate
    se = np.sqrt(
        control_rate * (1 - control_rate) / len(control)
        + treatment_rate * (1 - treatment_rate) / len(treatment)
    )
    pooled = (control.sum() + treatment.sum()) / (len(control) + len(treatment))
    test_se = np.sqrt(
        pooled * (1 - pooled) * (1 / len(control) + 1 / len(treatment))
    )
    z_score = difference / test_se if test_se else 0.0
    return {
        "control_mean": float(control_rate),
        "free_delivery_mean": float(treatment_rate),
        "difference": float(difference),
        "ci95_low": float(difference - 1.96 * se),
        "ci95_high": float(difference + 1.96 * se),
        "p_value": float(2 * stats.norm.sf(abs(z_score))),
    }


def experiment_readout(study: Study) -> dict:
    orders = study.orders.loc[study.orders["since_launch"]].copy()
    assigned = study.assignments.merge(study.customers, on="customer_id", how="left", validate="one_to_one")
    if assigned["city"].isna().any():
        raise ValueError("Experiment assignment includes customers missing customer records")
    by_user = orders.groupby("customer_id").agg(
        order_count=("order_id", "size"),
        night_orders=("night", "sum"),
        gmv=("gmv", "sum"),
        margin=("margin_before_store", "sum"),
    )
    night_margin = (
        orders.loc[orders["night"]]
        .groupby("customer_id")["margin_before_store"]
        .sum()
        .rename("night_margin")
    )
    by_user = by_user.join(night_margin, how="left")
    user = assigned.merge(by_user, on="customer_id", how="left")
    for col in ("order_count", "night_orders", "gmv", "margin", "night_margin"):
        user[col] = user[col].fillna(0)
    user["converted"] = user["order_count"].gt(0).astype(int)
    control = user["experiment_group"].eq("control")
    treatment = user["experiment_group"].eq("free_delivery")
    if not control.any() or not treatment.any():
        raise ValueError("Both experiment groups must have assigned users")
    outputs = {}
    outputs["assigned_users"] = {
        "control": int(control.sum()),
        "free_delivery": int(treatment.sum()),
    }
    outputs["conversion"] = _proportion_summary(
        user.loc[control, "converted"], user.loc[treatment, "converted"]
    )
    outputs["orders_per_assigned_user"] = _welch_summary(
        user.loc[control, "order_count"], user.loc[treatment, "order_count"]
    )
    user["day_orders"] = user["order_count"] - user["night_orders"]
    outputs["day_orders_per_assigned_user"] = _welch_summary(
        user.loc[control, "day_orders"], user.loc[treatment, "day_orders"]
    )
    night_order_readout = _welch_summary(
        user.loc[control, "night_orders"], user.loc[treatment, "night_orders"]
    )
    night_order_readout["lift_pct"] = (
        100
        * (
            night_order_readout["free_delivery_mean"]
            / night_order_readout["control_mean"]
            - 1
        )
    )
    outputs["night_orders_per_assigned_user"] = night_order_readout
    outputs["margin_before_store_per_assigned_user"] = _welch_summary(
        user.loc[control, "margin"], user.loc[treatment, "margin"]
    )
    outputs["night_margin_before_store_per_assigned_user"] = _welch_summary(
        user.loc[control, "night_margin"], user.loc[treatment, "night_margin"]
    )
    order_counts = orders.groupby("customer_id").size()
    user["order_denominator"] = user["customer_id"].map(order_counts).fillna(0)
    outputs["aov"] = _ratio_difference_ci(
        user.loc[control, "gmv"].to_numpy(),
        user.loc[control, "order_denominator"].to_numpy(),
        user.loc[treatment, "gmv"].to_numpy(),
        user.loc[treatment, "order_denominator"].to_numpy(),
    )
    outputs["baseline"] = _randomization_checks(study, assigned)
    outputs["weekly_night_orders"] = _weekly_night_readout(study)
    return outputs


def _randomization_checks(study: Study, assigned: pd.DataFrame) -> dict:
    contingency = pd.crosstab(assigned["city"], assigned["experiment_group"])
    chi2, city_p, _, _ = stats.chi2_contingency(contingency)
    prelaunch = study.orders.loc[study.orders["created_at"].lt(LAUNCH_DATE)]
    baseline = prelaunch.groupby("customer_id").agg(
        prelaunch_orders=("order_id", "size"), prelaunch_gmv=("gmv", "sum")
    )
    check = assigned[["customer_id", "experiment_group"]].merge(
        baseline, on="customer_id", how="left"
    ).fillna({"prelaunch_orders": 0, "prelaunch_gmv": 0})
    ctrl = check["experiment_group"].eq("control")
    free = check["experiment_group"].eq("free_delivery")
    return {
        "city_balance": {
            "chi_square": float(chi2),
            "p_value": float(city_p),
            "counts": contingency.to_dict(),
        },
        "prelaunch_orders_per_user": _welch_summary(
            check.loc[ctrl, "prelaunch_orders"], check.loc[free, "prelaunch_orders"]
        ),
        "prelaunch_gmv_per_user": _welch_summary(
            check.loc[ctrl, "prelaunch_gmv"], check.loc[free, "prelaunch_gmv"]
        ),
    }


def _weekly_night_readout(study: Study) -> list[dict]:
    since = study.orders.loc[study.orders["since_launch"]]
    weeks = sorted(int(week) for week in since["week"].dropna().unique())
    result = []
    for week in weeks:
        counts = (
            since.loc[since["week"].eq(week) & since["night"]]
            .groupby("customer_id")
            .size()
            .rename("night_orders")
        )
        per_user = study.assignments[["customer_id", "experiment_group"]].merge(
            counts, on="customer_id", how="left"
        )
        per_user["night_orders"] = per_user["night_orders"].fillna(0)
        ctrl = per_user["experiment_group"].eq("control")
        free = per_user["experiment_group"].eq("free_delivery")
        control_values = per_user.loc[ctrl, "night_orders"].to_numpy()
        free_values = per_user.loc[free, "night_orders"].to_numpy()
        control_ci = _mean_ci95(control_values)
        free_ci = _mean_ci95(free_values)
        result.append(
            {
                "week": week,
                **_welch_summary(control_values, free_values),
                "control_ci95_low": control_ci[0],
                "control_ci95_high": control_ci[1],
                "free_delivery_ci95_low": free_ci[0],
                "free_delivery_ci95_high": free_ci[1],
            }
        )
    return result
