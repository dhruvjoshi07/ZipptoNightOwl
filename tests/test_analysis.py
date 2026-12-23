import unittest

import pandas as pd

from src.analysis import (
    _normalize_city,
    _parse_ist_timestamps,
    _ratio_difference_ci,
    answers,
    load_study,
    margin_by_city_band,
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


if __name__ == "__main__":
    unittest.main()
