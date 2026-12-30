import importlib.util
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).with_name("feature_timing_availability.py")
SPEC = importlib.util.spec_from_file_location("lane67_timing", SCRIPT)
audit = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = audit
SPEC.loader.exec_module(audit)


def make_case(
    *,
    sport="NBA",
    feature_ts="2026-12-26T23:59:59.999998",
    quote_ts="2026-12-26T23:59:59.999999",
    label="SYNTHETIC",
    row_id="C1",
    case_name="test",
    feature_value=0.5,
):
    return audit.TimingCase(
        sport=sport,
        row_id=row_id,
        case_name=case_name,
        synthetic_label=label,
        feature_value=feature_value,
        feature_timestamp=feature_ts,
        quote_timestamp=quote_ts,
    )


class Lane67TimingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = audit.make_cases()
        cls.rows = audit.build_case_rows()
        cls.summary = audit.summarize(cls.rows)
        cls.by_sport = {
            sport: [r for r in cls.rows if r["sport"] == sport]
            for sport in audit.CORE_SPORTS
        }

    def test_usable_only_strictly_before_quote(self):
        before = audit.evaluate_case(make_case())
        self.assertEqual(before["status"], "usable")
        self.assertEqual(before["reason_codes"], "")

        quote = "2026-12-26T12:00:00.000000"
        equal = audit.evaluate_case(make_case(feature_ts=quote, quote_ts=quote))
        self.assertEqual(equal["status"], "rejected")
        self.assertIn("feature_equals_quote", equal["reason_codes"])

        after_ts = (datetime.fromisoformat(quote) + timedelta(microseconds=1)).isoformat(
            timespec="microseconds"
        )
        after = audit.evaluate_case(make_case(feature_ts=after_ts, quote_ts=quote))
        self.assertEqual(after["status"], "rejected")
        self.assertIn("feature_after_quote", after["reason_codes"])

    def test_one_microsecond_precision_boundary(self):
        quote = datetime(2026, 12, 26, 23, 59, 59, 999999)
        feature = quote - timedelta(microseconds=1)
        result = audit.evaluate_case(
            make_case(
                feature_ts=feature.isoformat(timespec="microseconds"),
                quote_ts=quote.isoformat(timespec="microseconds"),
            )
        )
        self.assertEqual(result["status"], "usable")
        parsed_feature, err1 = audit.parse_timestamp(
            feature.isoformat(timespec="microseconds")
        )
        parsed_quote, err2 = audit.parse_timestamp(
            quote.isoformat(timespec="microseconds")
        )
        self.assertIsNone(err1)
        self.assertIsNone(err2)
        self.assertEqual(parsed_quote - parsed_feature, timedelta(microseconds=1))

    def test_missing_feature_timestamp_rejected(self):
        quote = "2026-12-26T12:00:00.000000"
        for missing in ("", None, "   "):
            with self.subTest(missing=missing):
                row = audit.evaluate_case(make_case(feature_ts=missing, quote_ts=quote))
                self.assertEqual(row["status"], "rejected")
                self.assertIn("feature_missing_timestamp", row["reason_codes"])

    def test_missing_quote_timestamp_rejected(self):
        feature = "2026-12-26T11:59:59.000000"
        for missing in ("", None, "   "):
            with self.subTest(missing=missing):
                row = audit.evaluate_case(make_case(feature_ts=feature, quote_ts=missing))
                self.assertEqual(row["status"], "rejected")
                self.assertIn("quote_missing_timestamp", row["reason_codes"])

    def test_invalid_feature_timestamps_rejected(self):
        quote = "2026-12-26T12:00:00.000000"
        for bad in (
            "not-a-timestamp",
            "2026-12-26",
            "2026-13-40T25:61:00",
            "2026-12-26T12:00:00.1234567",
            20261226,
        ):
            with self.subTest(bad=bad):
                row = audit.evaluate_case(make_case(feature_ts=bad, quote_ts=quote))
                self.assertEqual(row["status"], "rejected")
                self.assertIn("feature_invalid_timestamp", row["reason_codes"])

    def test_invalid_quote_timestamps_rejected(self):
        feature = "2026-12-26T11:00:00.000000"
        for bad in (
            "garbage",
            "2026-12-26",
            "2026-02-30T12:00:00",
            "2026-12-26T25:00:00",
            123,
        ):
            with self.subTest(bad=bad):
                row = audit.evaluate_case(make_case(feature_ts=feature, quote_ts=bad))
                self.assertEqual(row["status"], "rejected")
                self.assertIn("quote_invalid_timestamp", row["reason_codes"])

    def test_core_sports_accepted_and_rejected_sports(self):
        for sport in audit.CORE_SPORTS:
            row = audit.evaluate_case(make_case(sport=sport))
            self.assertEqual(row["status"], "usable")
            self.assertEqual(row["sport"], sport)
        for bad in ("SOCCER", "TENNIS", "UFC", "soccer", "Tennis", "ufc"):
            with self.subTest(sport=bad):
                row = audit.evaluate_case(make_case(sport=bad))
                self.assertEqual(row["status"], "rejected")
                self.assertIn("non_core_sport", row["reason_codes"])
        self.assertEqual(audit.validate_sport(" baseball ")[0], "BASEBALL")

    def test_date_cutoff_and_holdout_rejection(self):
        allowed = audit.evaluate_case(
            make_case(
                feature_ts="2026-12-26T23:59:59.999998",
                quote_ts="2026-12-26T23:59:59.999999",
            )
        )
        self.assertEqual(allowed["status"], "usable")

        dec27 = audit.evaluate_case(
            make_case(
                feature_ts="2026-12-26T23:59:59.999999",
                quote_ts="2026-12-27T00:00:00.000000",
            )
        )
        self.assertEqual(dec27["status"], "rejected")
        self.assertIn("quote_date_on_or_after_cutoff", dec27["reason_codes"])

        for holdout_day in ("2026-12-28T12:00:00.000000", "2027-01-15T12:00:00.000000", "2027-02-25T12:00:00.000000"):
            with self.subTest(quote=holdout_day):
                row = audit.evaluate_case(
                    make_case(
                        feature_ts="2026-12-26T12:00:00.000000",
                        quote_ts=holdout_day,
                    )
                )
                self.assertEqual(row["status"], "rejected")
                self.assertIn("quote_holdout_date", row["reason_codes"])

        after_end = audit.evaluate_case(
            make_case(
                feature_ts="2026-12-26T12:00:00.000000",
                quote_ts="2027-02-26T12:00:00.000000",
            )
        )
        self.assertEqual(after_end["status"], "rejected")
        self.assertIn("quote_date_on_or_after_cutoff", after_end["reason_codes"])

    def test_feature_date_cutoff_also_rejected(self):
        row = audit.evaluate_case(
            make_case(
                feature_ts="2026-12-27T00:00:00.000000",
                quote_ts="2026-12-27T12:00:00.000000",
            )
        )
        self.assertEqual(row["status"], "rejected")
        self.assertIn("feature_date_on_or_after_cutoff", row["reason_codes"])
        self.assertIn("quote_date_on_or_after_cutoff", row["reason_codes"])

    def test_non_synthetic_labels_rejected(self):
        for label in ("REAL", "", "synthetic", "prod", None):
            with self.subTest(label=label):
                row = audit.evaluate_case(make_case(label=label))
                self.assertEqual(row["status"], "rejected")
                self.assertIn("non_synthetic_label", row["reason_codes"])

    def test_generated_counts_overall_and_by_sport(self):
        overall = self.summary["overall"]
        self.assertEqual(overall, {"total": 69, "usable": 12, "rejected": 57})
        for sport in audit.CORE_SPORTS:
            counts = self.summary["by_sport"][sport]
            self.assertEqual(counts, {"total": 11, "usable": 2, "rejected": 9})
            rows = self.by_sport[sport]
            self.assertEqual(len(rows), 11)
            usable = [r for r in rows if r["status"] == "usable"]
            self.assertEqual(len(usable), 2)
            self.assertTrue(all(r["case_name"].startswith("usable_") for r in usable))
        for sport in audit.BANNED_SPORTS:
            self.assertEqual(
                self.summary["by_sport"][sport],
                {"total": 1, "usable": 0, "rejected": 1},
            )

    def test_generated_boundary_cases_present_each_sport(self):
        for sport in audit.CORE_SPORTS:
            boundary = next(
                r
                for r in self.by_sport[sport]
                if r["case_name"] == "usable_1us_before_quote_on_2026-12-26"
            )
            self.assertEqual(boundary["status"], "usable")
            self.assertTrue(boundary["quote_timestamp"].startswith("2026-12-26T"))
            feature_dt = datetime.fromisoformat(boundary["feature_timestamp"])
            quote_dt = datetime.fromisoformat(boundary["quote_timestamp"])
            self.assertEqual(quote_dt - feature_dt, timedelta(microseconds=1))
            self.assertEqual(boundary["reason_codes"], "")

    def test_no_timing_rejected_case_marked_usable(self):
        timing_tokens = (
            "feature_equals_quote",
            "feature_after_quote",
            "feature_not_before_quote",
            "feature_missing_timestamp",
            "feature_invalid_timestamp",
            "quote_missing_timestamp",
            "quote_invalid_timestamp",
        )
        for row in self.rows:
            if any(token in row["reason_codes"] for token in timing_tokens):
                with self.subTest(row_id=row["row_id"]):
                    self.assertEqual(row["status"], "rejected")
                    self.assertTrue(row["reason_codes"])
        self.assertEqual(self.summary["timing_rejections_marked_usable"], 0)

    def test_equal_and_after_cases_in_generated_rows(self):
        for sport in audit.CORE_SPORTS:
            equal = next(r for r in self.by_sport[sport] if r["case_name"] == "reject_equal_timestamps")
            after = next(r for r in self.by_sport[sport] if r["case_name"] == "reject_feature_after_quote")
            missing = next(r for r in self.by_sport[sport] if r["case_name"] == "reject_missing_feature_timestamp")
            self.assertIn("feature_equals_quote", equal["reason_codes"])
            self.assertEqual(equal["status"], "rejected")
            self.assertIn("feature_after_quote", after["reason_codes"])
            self.assertEqual(after["status"], "rejected")
            self.assertIn("feature_missing_timestamp", missing["reason_codes"])
            self.assertEqual(missing["status"], "rejected")

    def test_reason_codes_consistency(self):
        for row in self.rows:
            if row["status"] == "usable":
                self.assertEqual(row["reason_codes"], "")
            else:
                self.assertGreater(len(row["reason_codes"]), 0)
            self.assertEqual(row["synthetic"], True)
            self.assertIn(row["status"], ("usable", "rejected"))

    def test_multiple_rejection_reasons_collected(self):
        row = audit.evaluate_case(
            make_case(
                sport="SOCCER",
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

    def test_timestamp_parser_accepts_seconds_and_microseconds(self):
        for text in ("2026-12-26T12:00:00", "2026-12-26T12:00:00.1", "2026-12-26T12:00:00.123456"):
            with self.subTest(text=text):
                parsed, error = audit.parse_timestamp(text)
                self.assertIsNotNone(parsed)
                self.assertIsNone(error)
        for bad in ("2026-12-26", "2026-12-26 12:00:00", "2026-12-26T12:00", ""):
            with self.subTest(bad=bad):
                parsed, error = audit.parse_timestamp(bad)
                self.assertIsNone(parsed)
                self.assertIn(error, ("missing_timestamp", "invalid_timestamp"))

    def test_summary_consistency_and_reason_counts(self):
        overall = self.summary["overall"]
        total_by_sport = sum(v["total"] for v in self.summary["by_sport"].values())
        usable_by_sport = sum(v["usable"] for v in self.summary["by_sport"].values())
        rejected_by_sport = sum(v["rejected"] for v in self.summary["by_sport"].values())
        self.assertEqual(total_by_sport, overall["total"])
        self.assertEqual(usable_by_sport, overall["usable"])
        self.assertEqual(rejected_by_sport, overall["rejected"])
        self.assertGreater(self.summary["reason_counts"].get("feature_equals_quote", 0), 0)
        self.assertGreater(self.summary["reason_counts"].get("feature_after_quote", 0), 0)
        self.assertGreater(self.summary["reason_counts"].get("non_core_sport", 0), 0)

    def test_csv_fields_match_row_keys(self):
        for row in self.rows:
            self.assertEqual(tuple(row.keys()), audit.CSV_FIELDS)

    def test_rebuild_deterministic(self):
        rows2 = audit.build_case_rows()
        self.assertEqual(rows2, self.rows)
        self.assertEqual(audit.summarize(rows2), self.summary)


if __name__ == "__main__":
    unittest.main()
