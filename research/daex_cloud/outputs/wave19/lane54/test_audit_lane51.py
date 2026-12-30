#!/usr/bin/env python3
"""Deterministic tests for Lane 54 independent Lane 51 timing audit."""

from __future__ import annotations

import datetime as dt
import unittest

import audit_lane51 as audit


def make_case(
    *,
    date_text: str = "2026-11-15",
    quote_text: str = "2026-11-15T15:00:00",
    features: tuple[tuple[str, str | None], ...] = (("recent_form", "2026-11-15T14:00:00"),),
    sport: str = "NBA",
    index: int = 1,
) -> audit.AuditCase:
    return audit.AuditCase(
        case_id=f"TEST-{sport}-{index:03d}",
        synthetic=audit.SYNTHETIC_LABEL,
        sport=sport,
        date=dt.date.fromisoformat(date_text),
        quote_timestamp=dt.datetime.fromisoformat(quote_text),
        features=tuple(
            audit.FeatureTime(
                name=name,
                timestamp=None if text is None else dt.datetime.fromisoformat(text),
            )
            for name, text in features
        ),
    )


def default_grid():
    cases = audit.generate_all_cases()
    return cases, audit.audit_cases(cases)


class Lane54DeterministicTests(unittest.TestCase):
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
                self.assertLess(case.date, audit.HOLDOUT_START)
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
            features=(("recent_form", "2026-12-29T14:00:00"),),
        )
        with self.assertRaisesRegex(ValueError, "prohibited holdout window"):
            audit.classify_case(holdout_case)

    def test_strictly_before_quote_is_usable(self):
        case = make_case(
            features=(("recent_form", "2026-11-15T14:59:59.999999"),),
        )
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_USABLE)
        self.assertTrue(result["all_features_strictly_before_quote"])
        self.assertEqual(result["usable_feature_count"], 1)
        self.assertEqual(result["rejection_reasons"], "")

    def test_equal_quote_timestamp_is_leaked(self):
        case = make_case(
            features=(("starting_lineup", "2026-11-15T15:00:00"),),
        )
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_LEAKED)
        self.assertEqual(result["equal_count"], 1)
        self.assertEqual(result["after_count"], 0)
        self.assertIn("equal_to_quote:starting_lineup", result["rejection_reasons"])
        self.assertFalse(result["all_features_strictly_before_quote"])

    def test_after_quote_timestamp_is_leaked(self):
        case = make_case(
            features=(("injury_feed", "2026-11-15T15:00:00.000001"),),
        )
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_LEAKED)
        self.assertEqual(result["equal_count"], 0)
        self.assertEqual(result["after_count"], 1)
        self.assertIn("after_quote:injury_feed", result["rejection_reasons"])

    def test_missing_feature_timestamp_rejected(self):
        case = make_case(features=(("park_factor", None),))
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_MISSING)
        self.assertEqual(result["missing_count"], 1)
        self.assertEqual(result["usable_feature_count"], 0)
        self.assertIn("missing_timestamp:park_factor", result["rejection_reasons"])

    def test_multiple_features_all_before_quote_usable(self):
        case = make_case(
            features=(
                ("recent_form", "2026-11-15T10:00:00"),
                ("starting_lineup", "2026-11-15T14:59:00"),
            ),
        )
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_USABLE)
        self.assertEqual(result["feature_count"], 2)
        self.assertEqual(result["usable_feature_count"], 2)

    def test_multiple_features_one_leaked_rejects_whole_row(self):
        case = make_case(
            features=(
                ("recent_form", "2026-11-15T14:00:00"),
                ("starting_lineup", "2026-11-15T15:00:00"),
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
                ("recent_form", "2026-11-15T14:00:00"),
                ("injury_feed", None),
            ),
        )
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_MISSING)
        self.assertEqual(result["usable_feature_count"], 1)
        self.assertEqual(result["missing_count"], 1)

    def test_leak_precedence_over_missing_records_both_reasons(self):
        case = make_case(
            features=(
                ("starting_lineup", "2026-11-15T15:05:00"),
                ("injury_feed", None),
            ),
        )
        result = audit.classify_case(case)
        self.assertEqual(result["row_status"], audit.STATUS_LEAKED)
        self.assertIn("after_quote:starting_lineup", result["rejection_reasons"])
        self.assertIn("missing_timestamp:injury_feed", result["rejection_reasons"])

    def test_case_requires_at_least_one_feature(self):
        case = make_case(features=())
        with self.assertRaisesRegex(ValueError, "at least one feature"):
            audit.validate_case(case)

    def test_case_requires_synthetic_label_and_matching_date(self):
        bad_label = audit.AuditCase(
            case_id="x",
            synthetic="REAL",
            sport="NBA",
            date=dt.date(2026, 11, 15),
            quote_timestamp=dt.datetime(2026, 11, 15, 15, 0, 0),
            features=(audit.FeatureTime("f", dt.datetime(2026, 11, 15, 14, 0, 0)),),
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
        first = audit.generate_sport_cases("NFL", seed=101, repeats=1)
        second = audit.generate_sport_cases("NFL", seed=101, repeats=1)
        third = audit.generate_sport_cases("NFL", seed=102, repeats=1)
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

    def test_generated_counts_per_sport_and_partitions(self):
        cases, result = default_grid()
        expected_totals = {"NBA": 20, "NFL": 20, "NHL": 10, "NCAAB": 30, "NCAAF": 10, "MLB": 20}
        expected_status = {
            20: (6, 10, 4),
            10: (3, 5, 2),
            30: (9, 15, 6),
        }
        for sport in audit.CORE_SPORTS:
            row = result[sport]
            self.assertEqual(row["total"], expected_totals[sport])
            self.assertEqual(row["total"], len(cases[sport]))
            self.assertEqual(
                row["total"], row["usable"] + row["leaked"] + row["missing"]
            )
            self.assertEqual(
                (row["usable"], row["leaked"], row["missing"]),
                expected_status[expected_totals[sport]],
            )
            self.assertEqual(row["leaked_equal"] + row["leaked_after"], row["leaked"])
            self.assertGreater(row["leaked_equal"], 0)
            self.assertGreater(row["leaked_after"], 0)

    def test_independent_classification_matches_generated_cases(self):
        cases, result = default_grid()
        for sport in audit.CORE_SPORTS:
            counts = {"usable": 0, "leaked": 0, "missing": 0}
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
                counts[audit._status_key(expected)] += 1
            self.assertEqual(counts["usable"], result[sport]["usable"])
            self.assertEqual(counts["leaked"], result[sport]["leaked"])
            self.assertEqual(counts["missing"], result[sport]["missing"])

    def test_audit_sport_ignores_other_sports(self):
        nba = audit.generate_sport_cases("NBA")
        nfl = audit.generate_sport_cases("NFL")
        only_nba = audit.audit_sport("NBA", nba)
        mixed = audit.audit_sport("NBA", list(nba) + list(nfl))
        self.assertEqual(only_nba, mixed)
        self.assertEqual(only_nba["sport"], "NBA")

    def test_case_rows_cover_all_cases_with_fields_and_statuses(self):
        cases, result = default_grid()
        all_cases = [case for sport in audit.CORE_SPORTS for case in cases[sport]]
        rows = audit.case_rows(all_cases)
        self.assertEqual(len(rows), sum(row["total"] for row in result.values()))
        self.assertEqual(set(rows[0].keys()), set(audit.csv_fields()))
        for row in rows:
            self.assertEqual(row["synthetic"], "SYNTHETIC")
            self.assertIn(row["row_status"], audit.ROW_STATUSES)
            self.assertIn(row["sport"], audit.CORE_SPORTS)
            self.assertLessEqual(dt.date.fromisoformat(row["date"]), dt.date(2026, 12, 26))
            self.assertEqual(
                row["all_features_strictly_before_quote"],
                "yes" if row["row_status"] == audit.STATUS_USABLE else "no",
            )
        counts = {status: sum(1 for row in rows if row["row_status"] == status) for status in audit.ROW_STATUSES}
        self.assertEqual(counts[audit.STATUS_USABLE], sum(r["usable"] for r in result.values()))
        self.assertEqual(counts[audit.STATUS_LEAKED], sum(r["leaked"] for r in result.values()))
        self.assertEqual(counts[audit.STATUS_MISSING], sum(r["missing"] for r in result.values()))

    def test_missing_rows_serialize_blank_timestamp(self):
        missing = make_case(
            features=(("recent_form", "2026-11-15T14:00:00"), ("injury_feed", None)),
        )
        row = audit.case_rows([missing])[0]
        self.assertEqual(row["row_status"], audit.STATUS_MISSING)
        self.assertEqual(row["feature_1_timestamp"], "2026-11-15T14:00:00")
        self.assertEqual(row["feature_2_name"], "injury_feed")
        self.assertEqual(row["feature_2_timestamp"], "")
        self.assertIn("missing_timestamp:injury_feed", row["rejection_reasons"])

    def test_rule_checks_pass_and_verdict_is_reproduced(self):
        cases_by_sport = audit.generate_all_cases()
        checks = audit.run_rule_checks(cases_by_sport)
        self.assertTrue(all(check["passed"] for check in checks))
        self.assertEqual(audit.verdict_from_checks(checks), "REPRODUCED")
        self.assertEqual(
            audit.verdict_from_checks([{"passed": True}, {"passed": False}]),
            "PARTIAL",
        )
        self.assertEqual(
            audit.verdict_from_checks([{"passed": False}]),
            "DISPUTED",
        )

    def test_recount_row_dicts_independent_from_reported_status(self):
        rows = [
            {
                "case_id": "R1", "sport": "NBA", "synthetic": "SYNTHETIC",
                "date": "2026-11-15", "quote_timestamp": "2026-11-15T15:00:00",
                "feature_count": "1", "feature_1_name": "f",
                "feature_1_timestamp": "2026-11-15T14:59:59",
                "feature_2_name": "", "feature_2_timestamp": "",
                "row_status": "LEAKED",
            },
            {
                "case_id": "R2", "sport": "NBA", "synthetic": "SYNTHETIC",
                "date": "2026-11-16", "quote_timestamp": "2026-11-16T15:00:00",
                "feature_count": "1", "feature_1_name": "f",
                "feature_1_timestamp": "2026-11-16T15:00:00",
                "feature_2_name": "", "feature_2_timestamp": "",
                "row_status": "LEAKED",
            },
            {
                "case_id": "R3", "sport": "NBA", "synthetic": "SYNTHETIC",
                "date": "2026-11-17", "quote_timestamp": "2026-11-17T15:00:00",
                "feature_count": "1", "feature_1_name": "f",
                "feature_1_timestamp": "",
                "feature_2_name": "", "feature_2_timestamp": "",
                "row_status": "MISSING_TIMESTAMP",
            },
        ]
        result = audit.recount_row_dicts(rows)
        self.assertEqual(result["rows"], 3)
        self.assertEqual(result["counts"]["NBA"]["usable"], 1)
        self.assertEqual(result["counts"]["NBA"]["leaked"], 1)
        self.assertEqual(result["counts"]["NBA"]["missing"], 1)
        self.assertEqual(result["recomputed_status_mismatches"], ["R1"])

    def test_report_contains_verdict_caveats_and_counts(self):
        cases = audit.generate_all_cases()
        grid_audit = audit.audit_cases(cases)
        checks = audit.run_rule_checks(cases)
        verdict = audit.verdict_from_checks(checks)
        recount = {
            "available": False, "rows": 0,
            "counts": {}, "recomputed_status_mismatches": [],
            "matches_reported": False, "mismatched_sports": [],
        }
        report = audit.build_report(grid_audit, checks, verdict, recount)
        self.assertIn("Verdict on the timing rules: **REPRODUCED**", report)
        self.assertIn("SYNTHETIC", report)
        self.assertIn("cannot establish a real out-of-sample edge", report)
        self.assertIn("strictly before quote", report)
        self.assertIn("2026-12-26", report)
        self.assertIn("2026-12-28..2027-02-25", report)
        self.assertIn("shelved slow-price idea is skipped", report.lower())
        self.assertIn("23/23 tests", report)
        for sport in audit.CORE_SPORTS:
            self.assertIn(f"| {sport} |", report)
            row = grid_audit[sport]
            self.assertIn(
                f"| {sport} | {row['total']} | {row['usable']} | {row['leaked']} | "
                f"{row['missing']} |",
                report,
            )

    def test_all_generated_statuses_obey_timing_rules(self):
        cases, _ = default_grid()
        for sport in audit.CORE_SPORTS:
            for case in cases[sport]:
                result = audit.classify_case(case)
                status = result["row_status"]
                for feature in case.features:
                    if feature.timestamp is None:
                        self.assertNotEqual(status, audit.STATUS_USABLE)
                    elif feature.timestamp >= case.quote_timestamp:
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
