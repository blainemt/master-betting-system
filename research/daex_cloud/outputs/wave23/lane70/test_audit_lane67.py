import importlib.util
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).with_name("audit_lane67.py")
SPEC = importlib.util.spec_from_file_location("lane70_audit", SCRIPT)
audit = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = audit
SPEC.loader.exec_module(audit)


def make_case(
    *,
    sport="NBA",
    feature_ts="2026-12-26T23:59:59.999998",
    quote_ts="2026-12-26T23:59:59.999999",
    label="SYNTHETIC",
    row_id="R1",
    case_name="test",
    value=0.5,
):
    return audit.FeatureCase(
        sport=sport,
        row_id=row_id,
        case_name=case_name,
        synthetic_label=label,
        feature_value=value,
        feature_timestamp=feature_ts,
        quote_timestamp=quote_ts,
    )


class Lane70AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = audit.generate_cases()
        cls.rows = audit.build_rows()
        cls.summary = audit.summarize(cls.rows)
        cls.by_sport = {
            sport: [r for r in cls.rows if r["sport"] == sport]
            for sport in audit.CORE
        }

    def test_strict_before_quote_rule(self):
        usable = audit.evaluate_case(make_case())
        self.assertEqual(usable["status"], "usable")
        self.assertEqual(usable["reason_codes"], "")
        same = "2026-12-26T12:00:00.000000"
        equal = audit.evaluate_case(make_case(feature_ts=same, quote_ts=same))
        self.assertEqual(equal["status"], "rejected")
        self.assertIn("feature_equals_quote", equal["reason_codes"])
        after = (datetime.fromisoformat(same) + timedelta(microseconds=1)).isoformat(
            timespec="microseconds"
        )
        later = audit.evaluate_case(make_case(feature_ts=after, quote_ts=same))
        self.assertEqual(later["status"], "rejected")
        self.assertIn("feature_after_quote", later["reason_codes"])

    def test_one_microsecond_boundary_is_usable(self):
        quote = datetime(2026, 12, 26, 23, 59, 59, 999999)
        feature = quote - timedelta(microseconds=1)
        row = audit.evaluate_case(
            make_case(
                feature_ts=feature.isoformat(timespec="microseconds"),
                quote_ts=quote.isoformat(timespec="microseconds"),
            )
        )
        self.assertEqual(row["status"], "usable")
        f_dt, f_err = audit.parse_ts(feature.isoformat(timespec="microseconds"))
        q_dt, q_err = audit.parse_ts(quote.isoformat(timespec="microseconds"))
        self.assertIsNone(f_err)
        self.assertIsNone(q_err)
        self.assertEqual(q_dt - f_dt, timedelta(microseconds=1))

    def test_missing_feature_timestamp_rejected(self):
        for missing in ("", None, "   "):
            with self.subTest(missing=missing):
                row = audit.evaluate_case(
                    make_case(
                        feature_ts=missing,
                        quote_ts="2026-12-26T12:00:00.000000",
                    )
                )
                self.assertEqual(row["status"], "rejected")
                self.assertIn("feature_missing_timestamp", row["reason_codes"])

    def test_missing_quote_timestamp_rejected(self):
        for missing in ("", None, "   "):
            with self.subTest(missing=missing):
                row = audit.evaluate_case(
                    make_case(
                        feature_ts="2026-12-26T11:59:59.000000",
                        quote_ts=missing,
                    )
                )
                self.assertEqual(row["status"], "rejected")
                self.assertIn("quote_missing_timestamp", row["reason_codes"])

    def test_invalid_feature_timestamp_rejected(self):
        quote = "2026-12-26T12:00:00.000000"
        for bad in (
            "2026-12-99T25:99:99",
            "2026-12-26",
            "not-a-date",
            "2026-12-26T12:00:00.1234567",
            12345,
        ):
            with self.subTest(bad=bad):
                row = audit.evaluate_case(make_case(feature_ts=bad, quote_ts=quote))
                self.assertEqual(row["status"], "rejected")
                self.assertIn("feature_invalid_timestamp", row["reason_codes"])

    def test_invalid_quote_timestamp_rejected(self):
        feature = "2026-12-26T10:00:00.000000"
        for bad in (
            "bad-quote-ts",
            "2026-02-30T12:00:00",
            "2026-12-26",
            "2026-12-26T12:00",
            999,
        ):
            with self.subTest(bad=bad):
                row = audit.evaluate_case(make_case(feature_ts=feature, quote_ts=bad))
                self.assertEqual(row["status"], "rejected")
                self.assertIn("quote_invalid_timestamp", row["reason_codes"])

    def test_core_sports_and_banned_sports(self):
        for sport in audit.CORE:
            row = audit.evaluate_case(make_case(sport=sport))
            self.assertEqual(row["status"], "usable")
            self.assertEqual(row["sport"], sport)
        for bad in ("SOCCER", "TENNIS", "UFC", "soccer", "tennis", "ufc"):
            with self.subTest(sport=bad):
                row = audit.evaluate_case(make_case(sport=bad))
                self.assertEqual(row["status"], "rejected")
                self.assertIn("non_core_sport", row["reason_codes"])
        self.assertEqual(audit.check_sport(" nba "), ("NBA", None))

    def test_date_cutoff_and_holdout_rejection(self):
        dec26 = audit.evaluate_case(
            make_case(
                feature_ts="2026-12-26T23:59:59.999998",
                quote_ts="2026-12-26T23:59:59.999999",
            )
        )
        self.assertEqual(dec26["status"], "usable")
        dec27 = audit.evaluate_case(
            make_case(
                feature_ts="2026-12-26T23:59:59.999999",
                quote_ts="2026-12-27T00:00:00.000000",
            )
        )
        self.assertEqual(dec27["status"], "rejected")
        self.assertIn("quote_date_on_or_after_cutoff", dec27["reason_codes"])
        for day in ("2026-12-28T12:00:00.000000", "2027-01-15T12:00:00.000000", "2027-02-25T12:00:00.000000"):
            with self.subTest(day=day):
                row = audit.evaluate_case(
                    make_case(
                        feature_ts="2026-12-26T12:00:00.000000",
                        quote_ts=day,
                    )
                )
                self.assertEqual(row["status"], "rejected")
                self.assertIn("quote_holdout_date", row["reason_codes"])
        later = audit.evaluate_case(
            make_case(
                feature_ts="2026-12-26T12:00:00.000000",
                quote_ts="2027-02-26T12:00:00.000000",
            )
        )
        self.assertEqual(later["status"], "rejected")
        self.assertIn("quote_date_on_or_after_cutoff", later["reason_codes"])

    def test_feature_date_cutoff_and_holdout_rejected(self):
        row = audit.evaluate_case(
            make_case(
                feature_ts="2026-12-27T00:00:00.000000",
                quote_ts="2026-12-27T12:00:00.000000",
            )
        )
        self.assertEqual(row["status"], "rejected")
        self.assertIn("feature_date_on_or_after_cutoff", row["reason_codes"])
        self.assertIn("quote_date_on_or_after_cutoff", row["reason_codes"])
        hold = audit.evaluate_case(
            make_case(
                feature_ts="2026-12-28T00:00:00.000000",
                quote_ts="2026-12-28T12:00:00.000000",
            )
        )
        self.assertIn("feature_holdout_date", hold["reason_codes"])
        self.assertIn("quote_holdout_date", hold["reason_codes"])

    def test_non_synthetic_label_rejected(self):
        for label in ("MARKET", "REAL", "", "synthetic", None):
            with self.subTest(label=label):
                row = audit.evaluate_case(make_case(label=label))
                self.assertEqual(row["status"], "rejected")
                self.assertIn("non_synthetic_label", row["reason_codes"])

    def test_generated_counts_overall_and_by_sport(self):
        self.assertEqual(
            self.summary["overall"],
            {"total": 69, "usable": 12, "rejected": 57},
        )
        for sport in audit.CORE:
            self.assertEqual(
                self.summary["by_sport"][sport],
                {"total": 11, "usable": 2, "rejected": 9},
            )
        for sport in audit.NON_CORE:
            self.assertEqual(
                self.summary["by_sport"][sport],
                {"total": 1, "usable": 0, "rejected": 1},
            )
        self.assertTrue(self.summary["counts_match_lane67"])
        self.assertEqual(self.summary["verdict"], "REPRODUCED")

    def test_generated_boundary_case_per_sport(self):
        for sport in audit.CORE:
            boundary = next(
                r
                for r in self.by_sport[sport]
                if r["case_name"] == "usable_1us_before_quote_2026-12-26"
            )
            self.assertEqual(boundary["status"], "usable")
            self.assertTrue(boundary["quote_timestamp"].startswith("2026-12-26T"))
            f_dt = datetime.fromisoformat(boundary["feature_timestamp"])
            q_dt = datetime.fromisoformat(boundary["quote_timestamp"])
            self.assertEqual(q_dt - f_dt, timedelta(microseconds=1))

    def test_no_timing_rejected_case_is_usable(self):
        for row in self.rows:
            codes = set(row["reason_codes"].split(";"))
            if codes & audit.timing_rejection_codes():
                with self.subTest(row_id=row["row_id"]):
                    self.assertEqual(row["status"], "rejected")
                    self.assertNotEqual(row["reason_codes"], "")
        self.assertEqual(self.summary["timing_rejections_marked_usable"], 0)

    def test_equal_later_missing_cases_in_rows(self):
        for sport in audit.CORE:
            for case_name, code in (
                ("reject_equal_timestamps", "feature_equals_quote"),
                ("reject_feature_after_quote", "feature_after_quote"),
                ("reject_missing_feature_timestamp", "feature_missing_timestamp"),
            ):
                row = next(
                    r for r in self.by_sport[sport] if r["case_name"] == case_name
                )
                self.assertEqual(row["status"], "rejected")
                self.assertIn(code, row["reason_codes"])

    def test_rejected_rows_have_reason_usable_rows_do_not(self):
        for row in self.rows:
            if row["status"] == "usable":
                self.assertEqual(row["reason_codes"], "")
            else:
                self.assertGreater(len(row["reason_codes"]), 0)
            self.assertTrue(row["synthetic"])
            self.assertIn(row["status"], ("usable", "rejected"))

    def test_multiple_reasons_collected(self):
        row = audit.evaluate_case(
            make_case(
                sport="UFC",
                label="REAL",
                feature_ts="2026-12-27T10:00:00.000000",
                quote_ts="2026-12-27T09:00:00.000000",
            )
        )
        self.assertEqual(row["status"], "rejected")
        for code in (
            "non_core_sport",
            "non_synthetic_label",
            "feature_date_on_or_after_cutoff",
            "quote_date_on_or_after_cutoff",
            "feature_after_quote",
        ):
            self.assertIn(code, row["reason_codes"])

    def test_timestamp_parser_cases(self):
        for text in (
            "2026-12-26T12:00:00",
            "2026-12-26T12:00:00.1",
            "2026-12-26T12:00:00.123456",
        ):
            with self.subTest(text=text):
                parsed, error = audit.parse_ts(text)
                self.assertIsNotNone(parsed)
                self.assertIsNone(error)
        for bad in ("2026-12-26", "2026-12-26 12:00:00", "2026-12-26T12:00", ""):
            with self.subTest(bad=bad):
                parsed, error = audit.parse_ts(bad)
                self.assertIsNone(parsed)
                self.assertIn(error, ("missing_timestamp", "invalid_timestamp"))

    def test_summary_consistency(self):
        total = sum(v["total"] for v in self.summary["by_sport"].values())
        usable = sum(v["usable"] for v in self.summary["by_sport"].values())
        rejected = sum(v["rejected"] for v in self.summary["by_sport"].values())
        self.assertEqual(total, self.summary["overall"]["total"])
        self.assertEqual(usable, self.summary["overall"]["usable"])
        self.assertEqual(rejected, self.summary["overall"]["rejected"])
        self.assertEqual(usable + rejected, total)

    def test_csv_fields_match_rows(self):
        for row in self.rows:
            self.assertEqual(tuple(row.keys()), audit.FIELDS)

    def test_rebuild_deterministic(self):
        rows2 = audit.build_rows()
        self.assertEqual(rows2, self.rows)
        self.assertEqual(audit.summarize(rows2), self.summary)


if __name__ == "__main__":
    unittest.main()
