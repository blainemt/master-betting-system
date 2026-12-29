import copy
import unittest
from decimal import Decimal
from preflight import screen, stressed_cost


def t(clock, uncertainty=0):
    return {"time": "2026-01-01T" + clock + "+00:00", "uncertainty_seconds": uncertainty}


def valid():
    row = {k: True for k in ("nba_unique_game", "exact_moneyline", "sides_complementary", "binary_terms_include_overtime", "voids_excluded", "source_version_authenticated", "derivation_authenticated", "schedule_authenticated", "books_authenticated", "scraped_before_tip")}
    row.update(source_type="actionnetwork", pct_money=65, pct_bets=50,
        tip=t("20:00:00"), schedule_receipt=t("18:00:00"), source_known=t("19:00:00"),
        source_receipt=t("19:01:00"), derivation_receipt=t("19:02:00"),
        follow_quote=t("19:29:00"), fade_quote=t("19:29:30"),
        follow_book={"active": True, "bid": ".40", "ask": ".45", "ask_size": 1},
        fade_book={"active": True, "bid": ".50", "ask": ".56", "ask_size": 2})
    return row


class PreflightTests(unittest.TestCase):
    def test_good_and_exact_boundaries(self):
        self.assertEqual(screen(valid()), [])  # 15 points and quote exactly 60s
        r = valid(); r["source_known"] = t("18:30:00")
        self.assertEqual(screen(r), [])  # 60 minutes

    def test_faults_fail_closed(self):
        cases = [
            ("source_stale", lambda r: r.update(source_known=t("18:29:59"))),
            ("quote_stale", lambda r: r.update(follow_quote=t("19:28:59"))),
            ("clock_overlap", lambda r: r.update(fade_quote=t("19:30:00", 1))),
            ("before_source", lambda r: r.update(follow_quote=t("19:00:30"))),
            ("no_custody", lambda r: r.pop("source_version_authenticated")),
            ("close_only", lambda r: r.update(source_type="actionnetwork_close")),
            ("suspended", lambda r: r["fade_book"].update(active=False)),
            ("no_depth", lambda r: r["fade_book"].update(ask_size=0)),
            ("crossed", lambda r: r["follow_book"].update(bid=".50")),
            ("same_side", lambda r: r.update(sides_complementary=False)),
            ("future_schedule", lambda r: r.update(schedule_receipt=t("19:30:01"))),
            ("invalid_time", lambda r: r.update(tip={"time":"2026-01-01T20:00:00", "uncertainty_seconds":0})),
            ("nan", lambda r: r.update(pct_money="nan")),
            ("boolean_size", lambda r: r["follow_book"].update(ask_size=True)),
            ("unknown_clock", lambda r: r["follow_quote"].update(uncertainty_seconds=None)),
            ("void_ambiguous", lambda r: r.update(voids_excluded=False)),
            ("below_threshold", lambda r: r.update(pct_money=64.999)),
        ]
        for label, mutate in cases:
            with self.subTest(label=label):
                row = valid(); mutate(row)
                self.assertTrue(screen(row), label)

    def test_uncertain_event_order(self):
        r=valid(); r["source_receipt"]=t("19:01:00", 2); r["derivation_receipt"]=t("19:01:01", 2)
        self.assertIn("derivation_receipt_not_certainly_after_source_receipt", screen(r))

    def test_stress_fee_and_boundary(self):
        self.assertEqual(stressed_cost(".45"), Decimal(".477388"))
        self.assertEqual(stressed_cost(".99"), Decimal("1.0000"))
        for p in ("1", ".995", "nan", True):
            with self.subTest(p=p), self.assertRaises(ValueError): stressed_cost(p)

if __name__ == "__main__": unittest.main()
