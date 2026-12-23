import unittest

import pandas as pd

from src.analysis import (
    _normalize_city,
    _parse_ist_timestamps,
    _ratio_difference_ci,
    answers,
    load_study,
    margin_by_city_band,
    margin_reconciliation,
    night_demand_forecast,
)


class CleaningTests(unittest.TestCase):
    def test_explicit_utc_is_converted_but_naive_timestamp_stays_ist(self):
        parsed, utc = _parse_ist_timestamps(
            pd.Series(["2026-09-27T18:30:00Z", "2026-09-28 00:00:00"])
        )

        self.assertEqual(parsed.iloc[0], pd.Timestamp("2026-09-28 00:00:00"))
        self.assertEqual(parsed.iloc[1], pd.Timestamp("2026-09-28 00:00:00"))
        self.assertEqual(utc.tolist(), [True, False])

    def test_city_aliases_are_canonicalized(self):
        self.assertEqual(
            _normalize_city(pd.Series(["bengaluru ", "Bombay", "Gurgaon", "Hyd"])).tolist(),
            ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"],
        )


class ChallengeDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.study = load_study()
        cls.answer = answers(cls.study)

    def test_quality_counts_and_delivered_order_total_reconcile(self):
        self.assertEqual(self.study.quality["raw_rows"], 340249)
        self.assertEqual(self.study.quality["duplicate_rows_removed"], 3702)
        self.assertEqual(self.study.quality["duplicate_source_system_conflict_groups"], 1547)
        self.assertEqual(self.study.quality["duplicate_material_conflict_groups"], 0)
        self.assertEqual(self.study.quality["test_rows_raw"], 917)
        self.assertEqual(self.study.quality["test_rows_removed"], 900)
        self.assertEqual(self.study.quality["utc_rows_raw"], 102224)
        self.assertEqual(self.study.quality["refund_rows_unmatched"], 0)
        self.assertEqual(self.answer["1"]["delivered_orders_after_cleaning"], 316981)

    def test_night_margin_includes_zero_order_store_nights(self):
        total_cost = self.study.store_nights["store_cost"].sum()
        night = self.answer["6"]

        self.assertEqual(len(self.study.store_nights), 896)
        self.assertAlmostEqual(total_cost, 2060800.0)
        self.assertLess(night["night_margin_per_order_inr"], 0)
        self.assertGreater(night["day_margin_per_order_inr"], 0)
        night_city_rows = margin_by_city_band(self.study)
        self.assertAlmostEqual(
            night_city_rows.loc[
                night_city_rows["hour_band"].eq("Night (00-03)"), "night_store_cost"
            ].sum(),
            total_cost,
        )

    def test_experiment_aov_interval_and_lift_are_consistent(self):
        experiment = self.answer["12"]
        aov = experiment["aov"]
        night = experiment["night_orders_per_assigned_user"]
        weekly = experiment["weekly_night_orders"]

        self.assertLess(aov["ci95_low"], aov["difference"])
        self.assertGreater(aov["ci95_high"], aov["difference"])
        self.assertGreater(night["lift_pct"], 0)
        self.assertAlmostEqual(
            night["lift_pct"],
            100
            * (
                night["free_delivery_mean"] / night["control_mean"]
                - 1
            ),
        )
        self.assertEqual(len(weekly), 8)
        for week in weekly:
            self.assertLessEqual(week["control_ci95_low"], week["control_mean"])
            self.assertGreaterEqual(week["control_ci95_high"], week["control_mean"])
            self.assertLessEqual(week["free_delivery_ci95_low"], week["free_delivery_mean"])
            self.assertGreaterEqual(week["free_delivery_ci95_high"], week["free_delivery_mean"])
        day = experiment["day_orders_per_assigned_user"]
        self.assertLess(day["ci95_low"], day["difference"])
        self.assertGreater(day["ci95_high"], day["difference"])

    def test_ratio_interval_uses_user_clustered_variance(self):
        result = _ratio_difference_ci(
            control_num=[100, 0, 100],
            control_den=[1, 0, 2],
            treatment_num=[120, 0, 220],
            treatment_den=[1, 0, 2],
        )

        self.assertAlmostEqual(result["difference"], 340 / 3 - 200 / 3)
        self.assertLess(result["ci95_low"], result["difference"])
        self.assertGreater(result["ci95_high"], result["difference"])

    def test_daytime_halo_separates_randomized_effect_from_night_user_cohort(self):
        experiment = self.answer["12"]
        assigned_users = sum(experiment["assigned_users"].values())
        cohort = experiment["daytime_by_night_cohort"]

        self.assertEqual(cohort["night_users"] + cohort["non_night_users"], assigned_users)
        self.assertIn("Fisher exact", experiment["daytime_conversion"]["p_value_method"])
        self.assertIn("Clopper-Pearson", experiment["daytime_conversion"]["ci_method"])
        for result in (
            experiment["day_orders_per_assigned_user"],
            experiment["day_gmv_per_assigned_user"],
            cohort["day_orders_per_user"],
            cohort["day_gmv_per_user"],
        ):
            self.assertLessEqual(result["ci95_low"], result["difference"])
            self.assertGreaterEqual(result["ci95_high"], result["difference"])

    def test_sample_ratio_check_uses_exact_50_50_binomial_test(self):
        srm = self.answer["12"]["baseline"]["sample_ratio_mismatch"]

        self.assertEqual(srm["control"] + srm["free_delivery"], 42000)
        self.assertAlmostEqual(srm["expected_control_share"], 0.5)
        self.assertIn("exact binomial", srm["p_value_method"])
        self.assertGreater(srm["p_value"], 0.05)

    def test_margin_reconciliation_ties_to_business_answer_and_user_denominator(self):
        reconciliation = margin_reconciliation(self.study).set_index("period")
        night = reconciliation.loc["Night"]
        day = reconciliation.loc["Day"]
        all_orders = reconciliation.loc["All launch orders"]

        self.assertAlmostEqual(
            night["fully_loaded_margin_per_order"],
            self.answer["6"]["night_margin_per_order_inr"],
        )
        self.assertAlmostEqual(
            day["fully_loaded_margin_per_order"],
            self.answer["6"]["day_margin_per_order_inr"],
        )
        self.assertAlmostEqual(
            night["fully_loaded_margin_per_assigned_user"]
            + day["fully_loaded_margin_per_assigned_user"],
            all_orders["fully_loaded_margin_per_assigned_user"],
        )
        self.assertEqual(
            int(all_orders["assigned_users"]),
            sum(self.answer["12"]["assigned_users"].values()),
        )
        experiment = self.answer["12"]
        assigned = experiment["assigned_users"]
        all_assigned = sum(assigned.values())
        group_variable_margin = (
            experiment["margin_before_store_per_assigned_user"]["control_mean"]
            * assigned["control"]
            + experiment["margin_before_store_per_assigned_user"][
                "free_delivery_mean"
            ]
            * assigned["free_delivery"]
        )
        self.assertAlmostEqual(
            group_variable_margin / all_assigned,
            all_orders["variable_margin_per_assigned_user"],
        )

    def test_four_week_city_forecast_has_nonnegative_uncertainty_bands(self):
        forecast = night_demand_forecast(self.study)
        daily = forecast["daily"]
        weekly = forecast["weekly"]

        self.assertEqual(daily.groupby("city").size().to_dict(), {
            "All cities": 28,
            "Bengaluru": 28,
            "Gurugram": 28,
            "Hyderabad": 28,
            "Mumbai": 28,
        })
        self.assertEqual(len(weekly), 20)
        self.assertTrue((daily["prediction95_low"] >= 0).all())
        self.assertTrue(
            (daily["prediction95_low"] <= daily["forecast_orders"]).all()
        )
        self.assertTrue(
            (daily["prediction95_high"] >= daily["forecast_orders"]).all()
        )
        self.assertEqual(sorted(weekly["forecast_week"].unique()), [1, 2, 3, 4])
        self.assertIn("weekday effects", forecast["model"])


if __name__ == "__main__":
    unittest.main()
