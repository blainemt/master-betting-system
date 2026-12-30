#!/usr/bin/env python3
"""Deterministic tests for Lane 51 synthetic feature-timing audit."""

from __future__ import annotations

import datetime as dt
import unittest

import feature_timing_audit as audit


def make_case(
    *,
    date_text: str = "2026-11-15",
    quote_text: str = "2026-11-15T15:00:00",
    features: tuple[tuple[str, str | None], ...] = (("form_window", "2026-11-15T14:00:00"),),
    sport: str = "NBA",
    index: int = 1,
) -> audit.FeatureCase:
    return audit.FeatureCase(
        case_id=f"SYN-TEST-{sport}-{index:03d}",
        synthetic=audit.SYNTHETIC_LABEL,
        sport=sport,
        date=dt.date.fromisoformat(date_text),
        quote_timestamp=dt.datetime.fromisoformat(quote_text),
        features=tuple(
            audit.FeatureTimestamp(
                name=name,
                timestamp=None if ts is None else dt.datetime.fromisoformat(ts),
            )
            for name, ts in features
        ),
    )


def default_audit():
    cases = audit.generate_all_cases()
    return cases, audit.audit_cases(cases)


class Lane51DeterministicTests(unittest.TestCase):
    def test_core_sports_exact_and_non_core_rejected(self):
        self.assertEqual(
            audit.CORE_SPORTS,
            ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"),
        )
        for sport in audit.CORE_SPORTS:
            self.assertEqual(audit.validate_sport(sport.lower()), sport)
        for sport in ("SOC", "SOCCER", "TEN", "TENNIS", "UFC", "MMA", ""):
            with self.assertRaisesRegex(ValueError, "unsupported sport"):
                audit.validate_sport(sport)

    def test_generated_cases_labeled_synthetic_core_sport_and_date_gated(self):
        cases_by_sport = audit.generate_all_cases()
        for sport in audit.CORE_SPORTS:
            cases = cases_by_sport[sport]
            self.assertGreater(len(cases), 0)
            for case in cases:
                self.assertEqual(case.synthetic, "SYNTHETIC")
                self.assertEqual(case.sport, sport)
                self.assertLessEqual(case.date, dt.date(2026, 12, 26))
                self.assertLess(case.date, dt.date(2026, 12, 28))
                self.assertGreaterEqual(len(case.features), 1)
                self.assertLessEqual(len(case.features), 2)
                self.assertEqual(case.quote_timestamp.date(), case.date)
                for feature in case.features:
                    self.assertTrue(feature.name)
                    if feature.timestamp is not None:
                        self.assertLessEqual(feature.timestamp.date(), dt.date(2026, 12, 26))

    def test_holdout_and_post_ceiling_dates_rejected(self):
        for bad in ("2026-12-28", "2027-01-15", "2027-02-25"):
            with self.assertRaisesRegex(ValueError, "prohibited holdout window"):
                audit.validate_date(dt.date.fromisoformat(bad))
        for bad in ("2026-12-27", "2027-02-26", "2027-03-01"):
            with self.assertRaisesRegex(ValueError, "after the synthetic ceiling"):
                audit.validate_date(dt.date.fromisoformat(bad))
        holdout_case = make_case(
            date_text="2026-12-29",
            quote_text="2026-12-29T15:00:00",
            features=(("form_window", "2026-12-29T14:00:00"),),
        )
        with self.assertRaisesRegex(ValueError, "prohibited holdout window"):
            audit.classify_case(holdout_case)

    def test_strictly_before_quote_is_usable(self):
        case = make_case(
            features=(("form_window", "2026-11-15T14:59:59.999999"),),
        )
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_USABLE)
        self.assertEqual(result["usable_feature_count"], 1)
        self.assertEqual(result["rejection_reasons"], "")

    def test_equal_quote_timestamp_is_leaked(self):
        case = make_case(
            features=(("lineup_confirmed", "2026-11-15T15:00:00"),),
        )
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_LEAKED)
        self.assertEqual(result["equal_count"], 1)
        self.assertEqual(result["after_count"], 0)
        self.assertIn("equal_to_quote:lineup_confirmed", result["rejection_reasons"])

    def test_after_quote_timestamp_is_leaked(self):
        case = make_case(
            features=(("injury_report", "2026-11-15T15:00:01"),),
        )
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_LEAKED)
        self.assertEqual(result["equal_count"], 0)
        self.assertEqual(result["after_count"], 1)
        self.assertIn("after_quote:injury_report", result["rejection_reasons"])

    def test_missing_feature_timestamp_rejected(self):
        case = make_case(features=(("weather_proxy", None),))
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_MISSING)
        self.assertEqual(result["missing_count"], 1)
        self.assertEqual(result["usable_feature_count"], 0)
        self.assertIn("missing_timestamp:weather_proxy", result["rejection_reasons"])

    def test_multiple_features_all_before_quote_usable(self):
        case = make_case(
            features=(
                ("form_window", "2026-11-15T12:00:00"),
                ("lineup_confirmed", "2026-11-15T14:58:00"),
            ),
        )
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_USABLE)
        self.assertEqual(result["feature_count"], 2)
        self.assertEqual(result["usable_feature_count"], 2)

    def test_multiple_features_one_leaked_rejects_whole_row(self):
        case = make_case(
            features=(
                ("form_window", "2026-11-15T14:00:00"),
                ("lineup_confirmed", "2026-11-15T15:00:00"),
            ),
        )
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_LEAKED)
        self.assertEqual(result["usable_feature_count"], 1)
        self.assertEqual(result["feature_count"], 2)
        self.assertEqual(result["equal_count"], 1)

    def test_multiple_features_one_missing_rejects_whole_row(self):
        case = make_case(
            features=(
                ("form_window", "2026-11-15T14:00:00"),
                ("injury_report", None),
            ),
        )
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_MISSING)
        self.assertEqual(result["usable_feature_count"], 1)
        self.assertEqual(result["missing_count"], 1)

    def test_leaked_precedence_over_missing_records_both_reasons(self):
        case = make_case(
            features=(
                ("lineup_confirmed", "2026-11-15T15:01:00"),
                ("injury_report", None),
            ),
        )
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_LEAKED)
        self.assertIn("after_quote:lineup_confirmed", result["rejection_reasons"])
        self.assertIn("missing_timestamp:injury_report", result["rejection_reasons"])

    def test_case_requires_at_least_one_feature(self):
        case = make_case(features=())
        with self.assertRaisesRegex(ValueError, "at least one feature"):
            audit.validate_case(case)

    def test_case_requires_synthetic_label_and_matching_date(self):
        bad_label = audit.FeatureCase(
            case_id="x",
            synthetic="REAL",
            sport="NBA",
            date=dt.date(2026, 11, 15),
            quote_timestamp=dt.datetime(2026, 11, 15, 15, 0, 0),
            features=(audit.FeatureTimestamp("f", dt.datetime(2026, 11, 15, 14, 0, 0)),),
        )
        with self.assertRaisesRegex(ValueError, "SYNTHETIC label"):
            audit.validate_case(bad_label)
        wrong_date = make_case(
            date_text="2026-11-15",
            quote_text="2026-11-16T15:00:00",
        )
        with self.assertRaisesRegex(ValueError, "must match quote_timestamp date"):
            audit.validate_case(wrong_date)

    def test_timezone_aware_timestamp_rejected(self):
        aware = dt.datetime(2026, 11, 15, 15, 0, 0, tzinfo=dt.timezone.utc)
        with self.assertRaisesRegex(ValueError, "naive synthetic timestamp"):
            audit.validate_timestamp(aware, "quote_timestamp")

    def test_deterministic_generation_same_sport_same_seed(self):
        first = audit.generate_sport_cases("NBA", seed=777, repeats=1)
        second = audit.generate_sport_cases("NBA", seed=777, repeats=1)
        third = audit.generate_sport_cases("NBA", seed=778, repeats=1)
        self.assertEqual(first, second)
        self.assertNotEqual(first, third)

    def test_generator_rejects_window_touching_holdout(self):
        with self.assertRaisesRegex(ValueError, "prohibited holdout window"):
            audit.generate_sport_cases(
                "NBA",
                seed=1,
                repeats=1,
                window=("2026-12-20", "2026-12-28"),
            )

    def test_generated_counts_per_sport_and_sums(self):
        cases, result = default_audit()
        expected_totals = {"NBA": 24, "NFL": 16, "NHL": 16, "NCAAB": 24, "NCAAF": 16, "MLB": 24}
        for sport in audit.CORE_SPORTS:
            row = result[sport]
            self.assertEqual(row["total"], expected_totals[sport])
            self.assertEqual(row["total"], len(cases[sport]))
            self.assertEqual(
                row["total"],
                row[audit.STATUS_USABLE] + row[audit.STATUS_LEAKED] + row[audit.STATUS_MISSING],
            )
            self.assertGreater(row[audit.STATUS_USABLE], 0)
            self.assertGreater(row[audit.STATUS_LEAKED], 0)
            self.assertGreater(row[audit.STATUS_MISSING], 0)
            self.assertEqual(row["leaked_equal"], 3 if expected_totals[sport] == 24 else 2)
            self.assertEqual(row["leaked_after"], 6 if expected_totals[sport] == 24 else 4)

    def test_independent_classification_matches_generated_cases(self):
        cases, result = default_audit()
        for sport in audit.CORE_SPORTS:
            counts = {audit.STATUS_USABLE: 0, audit.STATUS_LEAKED: 0, audit.STATUS_MISSING: 0}
            for case in cases[sport]:
                quote = case.quote_timestamp
                statuses = []
                for feature in case.features:
                    if feature.timestamp is None:
                        statuses.append(audit.STATUS_MISSING)
                    elif feature.timestamp < quote:
                        statuses.append(audit.STATUS_USABLE)
                    else:
                        statuses.append(audit.STATUS_LEAKED)
                if audit.STATUS_LEAKED in statuses:
                    expected = audit.STATUS_LEAKED
                elif audit.STATUS_MISSING in statuses:
                    expected = audit.STATUS_MISSING
                else:
                    expected = audit.STATUS_USABLE
                self.assertEqual(audit.classify_case(case)["row_status"], expected)
                counts[expected] += 1
            self.assertEqual(counts[audit.STATUS_USABLE], result[sport][audit.STATUS_USABLE])
            self.assertEqual(counts[audit.STATUS_LEAKED], result[sport][audit.STATUS_LEAKED])
            self.assertEqual(counts[audit.STATUS_MISSING], result[sport][audit.STATUS_MISSING])

    def test_audit_sport_ignores_other_sports(self):
        nba = audit.generate_sport_cases("NBA")
        nfl = audit.generate_sport_cases("NFL")
        only_nba = audit.audit_sport("NBA", nba)
        mixed = audit.audit_sport("NBA", list(nba) + list(nfl))
        self.assertEqual(only_nba, mixed)
        self.assertEqual(only_nba["sport"], "NBA")

    def test_case_rows_cover_all_cases_with_fields_and_statuses(self):
        cases, result = default_audit()
        all_cases = [case for sport in audit.CORE_SPORTS for case in cases[sport]]
        rows = audit.case_rows(all_cases)
        self.assertEqual(len(rows), sum(row["total"] for row in result.values()))
        self.assertEqual(set(rows[0].keys()), set(audit.csv_fields()))
        for row in rows:
            self.assertEqual(row["synthetic"], "SYNTHETIC")
            self.assertIn(row["row_status"], audit.ROW_STATUSES)
            self.assertIn(row["sport"], audit.CORE_SPORTS)
            self.assertLessEqual(dt.date.fromisoformat(row["date"]), dt.date(2026, 12, 26))
        counts = {status: sum(1 for row in rows if row["row_status"] == status) for status in audit.ROW_STATUSES}
        self.assertEqual(counts[audit.STATUS_USABLE], sum(r[audit.STATUS_USABLE] for r in result.values()))
        self.assertEqual(counts[audit.STATUS_LEAKED], sum(r[audit.STATUS_LEAKED] for r in result.values()))
        self.assertEqual(counts[audit.STATUS_MISSING], sum(r[audit.STATUS_MISSING] for r in result.values()))

    def test_missing_rows_serialize_blank_timestamp(self):
        missing = make_case(
            date_text="2026-11-15",
            quote_text="2026-11-15T15:00:00",
            features=(("form_window", "2026-11-15T14:00:00"), ("injury_report", None)),
        )
        row = audit.case_rows([missing])[0]
        self.assertEqual(row["row_status"], audit.STATUS_MISSING)
        self.assertEqual(row["feature_1_timestamp"], "2026-11-15T14:00:00")
        self.assertEqual(row["feature_2_name"], "injury_report")
        self.assertEqual(row["feature_2_timestamp"], "")
        self.assertIn("missing_timestamp:injury_report", row["rejection_reasons"])

    def test_report_contains_required_caveats_and_per_sport_counts(self):
        _, result = default_audit()
        report = audit.build_report(result)
        self.assertIn("SYNTHETIC", report)
        self.assertIn("cannot establish a real out-of-sample edge", report)
        self.assertIn("strictly before", report)
        self.assertIn("equal to or after the quote timestamp is leakage", report)
        self.assertIn("Missing feature timestamps are rejected", report)
        self.assertIn("no pooling", report.lower())
        self.assertIn("2026-12-26", report)
        self.assertIn("2026-12-28", report)
        self.assertIn("2027-02-25", report)
        self.assertIn("shelved slow-price idea is skipped", report.lower())
        for sport in audit.CORE_SPORTS:
            self.assertIn(f"| {sport} |", report)
            row = result[sport]
            self.assertIn(
                f"| {sport} | {row['total']} | {row[audit.STATUS_USABLE]} | "
                f"{row[audit.STATUS_LEAKED]} | {row[audit.STATUS_MISSING]} |",
                report,
            )

    def test_all_generated_statuses_obey_asof_and_missing_rules(self):
        cases, _ = default_audit()
        for sport in audit.CORE_SPORTS:
            for case in cases[sport]:
                result = audit.classify_case(case)
                status = result["row_status"]
                for feature in case.features:
                    if feature.timestamp is None:
                        self.assertNotEqual(status, audit.STATUS_USABLE)
                    else:
                        if feature.timestamp >= case.quote_timestamp:
                            self.assertEqual(status, audit.STATUS_LEAKED)
                if status == audit.STATUS_USABLE:
                    self.assertTrue(
                        all(
                            feature.timestamp is not None
                            and feature.timestamp < case.quote_timestamp
                            for feature in case.features
                        )
                    )


if __name__ == "__main__":
    unittest.main()
