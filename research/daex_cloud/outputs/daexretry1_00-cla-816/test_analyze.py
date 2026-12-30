#!/usr/bin/env python3
"""Deterministic tests for CLA-816 pass-3 analysis (stdlib only)."""
from __future__ import annotations

import csv
import gzip
import json
import math
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze  # noqa: E402


def make_row(**kw):
    base = {
        "date": "2026-10-15",
        "sport": "NBA",
        "game": "G1",
        "player": "",
        "team": "",
        "stat_family": "Total",
        "leg_type": "game_total",
        "kalshi_ticker": "KXNBATOTAL-26OCT15G1-220",
        "side": "no",
        "bid": 0.91,
        "ask": 0.92,
        "quote_minutes_before_start": 30.0,
        "outcome_hit": 1,
    }
    base.update(kw)
    base["split"] = analyze.split_of(base["date"])
    base["fee"] = analyze.taker_fee(base["ask"])
    base["profit"] = analyze.net_profit(base["outcome_hit"], base["ask"])
    base["calib"] = base["outcome_hit"] - base["ask"]
    return base


def make_leg(**kw):
    base = {
        "sport": "NBA",
        "date": "2026-12-05",
        "game": "G1",
        "player": "",
        "team": "",
        "stat_family": "Spread",
        "leg_type": "game_team",
        "kalshi_ticker": "KXNBAGAME-26DEC05G1-HOME",
        "side": "NO",
    }
    base.update(kw)
    return base


class TestAnalyzeCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path, cls.source = analyze.find_dataset()
        cls.rows, cls.qa = analyze.parse_rows(cls.path)

    def test_dataset_sha_and_qa(self):
        self.assertEqual(analyze.sha256_file(self.path), analyze.EXPECTED_SHA)
        self.assertEqual(self.source, "full_verified")
        self.assertEqual(self.qa["raw_rows"], 50022)
        self.assertEqual(self.qa["kept_rows"], 50022)
        self.assertEqual(self.qa["excluded_rows"], 0)
        self.assertEqual(self.qa["ticker_sport_mismatch_rows"], 0)
        self.assertEqual(self.qa["unsupported_sport_rows"], 0)
        self.assertEqual(self.qa["after_date_cap_rows"], 0)
        self.assertEqual(self.qa["ticker_prefix_conflicts"], {})
        self.assertEqual(self.qa["protected_tag_present_rows"], 0)
        self.assertEqual(
            self.qa["sport_counts"],
            {"NBA": 13615, "NCAAB": 17478, "NCAAF": 10816, "NFL": 5910, "NHL": 2203},
        )
        self.assertNotIn("MLB", self.qa["sport_counts"])

    def test_split_boundaries(self):
        self.assertEqual(analyze.split_of("2026-09-30"), "train")
        self.assertEqual(analyze.split_of("2026-10-01"), "test")
        self.assertEqual(analyze.split_of("2026-11-30"), "test")
        self.assertEqual(analyze.split_of("2026-12-01"), "holdout")
        self.assertEqual(analyze.split_of("2026-12-26"), "holdout")
        self.assertEqual(analyze.split_of("2026-12-27"), "excluded_after_cap")

    def test_fee_and_profit_math(self):
        self.assertAlmostEqual(analyze.taker_fee(0.50), 0.0175, places=12)
        self.assertAlmostEqual(analyze.taker_fee(0.92), 0.07 * 0.92 * 0.08, places=12)
        self.assertAlmostEqual(analyze.taker_fee(0.92), 0.005152, places=12)
        # No x100: a $1-notional contract at ask 0.92 that hits keeps 0.074848.
        self.assertAlmostEqual(analyze.net_profit(1, 0.92), 1 - 0.92 - 0.005152, places=12)
        self.assertAlmostEqual(analyze.net_profit(0, 0.92), -0.92 - 0.005152, places=12)

    def test_ticker_sport_validation(self):
        self.assertTrue(analyze.ticker_sport_ok("NBA", "KXNBATOTAL-26OCT21CHABKN-196"))
        self.assertTrue(analyze.ticker_sport_ok("NCAAB", "KXNCAAMBSPREAD-25NOV03BCFAU-BC5"))
        self.assertTrue(analyze.ticker_sport_ok("NCAAF", "KXNCAAFGAME-26AUG27LCNWST-LC"))
        self.assertTrue(analyze.ticker_sport_ok("NFL", "KXNFLTOTAL-26DEC03KCLAR-27"))
        self.assertTrue(analyze.ticker_sport_ok("NHL", "KXNHLPTS-26DEC03CHINSH-NSHROREILLY90-3"))
        self.assertTrue(analyze.ticker_sport_ok("MLB", "KXMLBGAME-26JUL04NYYBOS-NYY"))
        self.assertFalse(analyze.ticker_sport_ok("NBA", "KXNFLTOTAL-26DEC03KCLAR-27"))
        self.assertFalse(analyze.ticker_sport_ok("NCAAB", "KXNBA3PT-26DEC03CLECHI-CHIIOKORO35-3"))
        self.assertFalse(analyze.ticker_sport_ok("SOCCER", "KXSOCCER-26DEC03A-B"))
        prefix_sports = {"KXNBATOTAL": {"NBA", "NFL"}}
        self.assertFalse(
            analyze.ticker_sport_ok("NBA", "KXNBATOTAL-26OCT21CHABKN-196", prefix_sports)
        )

    def test_parse_rows_filters_and_exclusions(self):
        header = (
            "date,sport,game,player,team,stat_family,leg_type,kalshi_ticker,"
            "side,bid,ask,quote_minutes_before_start,outcome_hit\n"
        )
        lines = [
            # kept
            "2026-10-15,NBA,G1,,,Total,game_total,KXNBATOTAL-26OCT15G1-220,no,0.91,0.92,30,1\n",
            # after cap
            "2026-12-27,NBA,G2,,,Total,game_total,KXNBATOTAL-26DEC27G2-220,no,0.91,0.92,30,1\n",
            # unsupported sport
            "2026-10-15,SOC,GS,,,Total,game_total,KXSOCCER-26OCT15GS-2,no,0.91,0.92,30,1\n",
            # ticker/sport mismatch
            "2026-10-15,NBA,G3,,,Total,game_total,KXNFLTOTAL-26OCT15G3-220,no,0.91,0.92,30,1\n",
            # bad ask outside 0.85-0.95
            "2026-10-15,NBA,G4,,,Total,game_total,KXNBATOTAL-26OCT15G4-220,no,0.70,0.80,30,1\n",
            # bad outcome
            "2026-10-15,NBA,G5,,,Total,game_total,KXNBATOTAL-26OCT15G5-220,no,0.91,0.92,30,x\n",
            # duplicate of kept
            "2026-10-15,NBA,G1,,,Total,game_total,KXNBATOTAL-26OCT15G1-220,no,0.91,0.92,30,1\n",
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "small.csv.gz"
            with gzip.open(p, "wt", encoding="utf-8", newline="") as f:
                f.write(header)
                f.writelines(lines)
            rows, qa = analyze.parse_rows(p)
        self.assertEqual(len(rows), 1)
        self.assertEqual(qa["after_date_cap_rows"], 1)
        self.assertEqual(qa["unsupported_sport_rows"], 1)
        self.assertEqual(qa["ticker_sport_mismatch_rows"], 1)
        self.assertEqual(qa["bad_ask_rows"], 1)
        self.assertEqual(qa["bad_numeric_or_outcome_rows"], 1)
        self.assertEqual(qa["duplicate_quote_rows"], 1)
        self.assertEqual(qa["excluded_rows"], 6)

    def test_cluster_se_manual(self):
        self.assertAlmostEqual(
            analyze.cluster_se([1.0, 1.0, 0.0, 0.0], ["A", "A", "B", "B"]), 0.5, places=12
        )
        self.assertAlmostEqual(
            analyze.cluster_se([1.0, 0.0, 0.0, 0.0], ["A", "A", "B", "C"]), 0.1875, places=12
        )
        self.assertIsNone(analyze.cluster_se([1.0], ["A"]))
        self.assertIsNone(analyze.cluster_se([1.0, 0.0], ["A", "A"]))

    def test_metrics_uses_larger_cluster_se(self):
        rows = [
            make_row(game="G1", date="2026-12-01", outcome_hit=1, ask=0.90),
            make_row(game="G1", date="2026-12-01", outcome_hit=0, ask=0.90),
            make_row(game="G2", date="2026-12-02", outcome_hit=1, ask=0.90),
            make_row(game="G2", date="2026-12-03", outcome_hit=0, ask=0.90),
        ]
        m = analyze.metrics(rows)
        self.assertEqual(m["n_legs"], 4)
        self.assertEqual(m["n_games"], 2)
        self.assertEqual(m["n_dates"], 3)
        self.assertAlmostEqual(m["hit_rate"], 0.5, places=12)
        self.assertAlmostEqual(m["calibration_gap"], 0.5 - 0.90, places=12)
        self.assertAlmostEqual(
            m["se_profit_max"], max(m["se_profit_game"], m["se_profit_date"]), places=12
        )
        self.assertAlmostEqual(
            m["t_stat_profit"], m["net_profit"] / m["se_profit_max"], places=12
        )
        self.assertAlmostEqual(m["brier"], 0.5 * (0.1 ** 2 + 0.9 ** 2), places=12)

    def test_frozen_calibration_model_ignores_test_and_requires_support(self):
        train = []
        dates5 = ["2026-09-01", "2026-09-05", "2026-09-10", "2026-09-15", "2026-09-20"]
        for i in range(200):
            train.append(
                make_row(
                    date=dates5[i % 5],
                    sport="NCAAB",
                    game=f"G{i % 50}",
                    leg_type="game_team",
                    stat_family="ML",
                    kalshi_ticker=f"KXNCAAMBGAME-26SEP01G{i}-T",
                    side="no",
                    ask=0.90,
                    bid=0.89,
                    outcome_hit=1 if i < 180 else 0,
                )
            )
        test_rows = [
            make_row(
                date="2026-10-15",
                sport="NCAAB",
                game=f"T{i}",
                leg_type="game_team",
                stat_family="ML",
                kalshi_ticker=f"KXNCAAMBGAME-26OCT15T{i}-T",
                side="no",
                ask=0.90,
                bid=0.89,
                outcome_hit=0,
            )
            for i in range(20)
        ]
        models_a, _ = analyze.fit_calibration_models(train)
        models_b, _ = analyze.fit_calibration_models(train + test_rows)
        self.assertTrue(models_a["NCAAB"]["supported"])
        self.assertFalse(models_a["NBA"]["supported"])
        self.assertFalse(models_a["NFL"]["supported"])
        self.assertEqual(models_a["NCAAB"]["cells"], models_b["NCAAB"]["cells"])
        cell = models_a["NCAAB"]["cells"]["game_team|no|90-92"]
        self.assertEqual(cell["n"], 200)
        expected = (180 + 20 * 0.90) / (200 + 20)
        self.assertAlmostEqual(cell["p_hat"], expected, places=12)

    def test_pass3_structural_boundaries(self):
        ok = make_row(ask=0.90, bid=0.89, quote_minutes_before_start=10.0)
        self.assertTrue(analyze.pass3_structural(ok))
        self.assertFalse(analyze.pass3_structural(make_row(ask=0.89, bid=0.88)))
        self.assertFalse(analyze.pass3_structural(make_row(ask=0.96, bid=0.95)))
        self.assertFalse(analyze.pass3_structural(make_row(ask=0.92, bid=0.89)))
        self.assertFalse(analyze.pass3_structural(make_row(quote_minutes_before_start=9.0)))
        self.assertFalse(analyze.pass3_structural(make_row(quote_minutes_before_start=361.0)))
        self.assertFalse(
            analyze.pass3_structural(
                make_row(leg_type="player_yes", side="yes", stat_family="PTS",
                         kalshi_ticker="KXNBAPTS-26OCT15G1-P1-25")
            )
        )
        self.assertFalse(analyze.pass3_structural(make_row(leg_type="game_total", side="yes")))
        self.assertTrue(
            analyze.pass3_structural(
                make_row(leg_type="player_no", side="no", stat_family="REB",
                         kalshi_ticker="KXNBAREB-26OCT15G1-P1-8")
            )
        )

    def test_selection_uses_train_only_and_is_empty_without_train(self):
        rows = [
            make_row(date="2026-10-15", game=f"G{i}", outcome_hit=1, ask=0.90)
            for i in range(10)
        ]
        ledger, selection = analyze.evaluate_variants(rows)
        self.assertIsNone(selection["NBA"]["selected_train_variant"])
        self.assertFalse(any(r["selected_train"] for r in ledger))

    def test_independence_and_exposure_checks(self):
        def valid_legs():
            legs = []
            specs = [
                ("NBA", "KXNBAGAME", 6),
                ("NFL", "KXNFLGAME", 5),
                ("NCAAB", "KXNCAAMBGAME", 5),
            ]
            idx = 0
            for sport, prefix, count in specs:
                for _ in range(count):
                    idx += 1
                    legs.append(
                        make_leg(
                            sport=sport,
                            game=f"G{idx}",
                            kalshi_ticker=f"{prefix}-26DEC05G{idx}-HOME",
                            player="",
                            team="",
                        )
                    )
            return legs

        legs = valid_legs()
        self.assertEqual(len(legs), 16)
        self.assertEqual(analyze.check_slip_independence(legs, "DABBLE_SLIP"), [])
        # 15 legs
        self.assertIn(
            "REJECT_DABBLE_LEG_COUNT",
            analyze.check_slip_independence(legs[:15], "DABBLE_SLIP"),
        )
        # missing *PROT on YES player prop
        bad = valid_legs()
        bad[0] = make_leg(
            sport="NBA", game="PX", player="P1", stat_family="PTS",
            leg_type="player_yes", side="YES",
            kalshi_ticker="KXNBAPTS-26DEC05PX-P1-25",
        )
        self.assertIn("REJECT_MISSING_PROT_TAG", analyze.check_slip_independence(bad, "DABBLE_SLIP"))
        bad[0]["side"] = "YES *PROT"
        self.assertNotIn("REJECT_MISSING_PROT_TAG", analyze.check_slip_independence(bad, "DABBLE_SLIP"))
        # duplicate player across games
        bad = valid_legs()
        bad[0] = make_leg(sport="NBA", game="G1", player="P1", stat_family="PTS",
                          leg_type="player_no", kalshi_ticker="KXNBAPTS-26DEC05G1-P1-25")
        bad[1] = make_leg(sport="NBA", game="G2", player="P1", stat_family="REB",
                          leg_type="player_no", kalshi_ticker="KXNBAREB-26DEC05G2-P1-8")
        self.assertIn("REJECT_PLAYER_EXPOSURE_CAP", analyze.check_slip_independence(bad, "DABBLE_SLIP"))
        # three legs in one game
        bad = valid_legs()
        bad[0]["game"] = bad[1]["game"] = bad[2]["game"] = "SAME"
        bad[0]["kalshi_ticker"] = "KXNBAGAME-26DEC05SAME-A"
        bad[1]["kalshi_ticker"] = "KXNBATOTAL-26DEC05SAME-220"
        bad[2]["kalshi_ticker"] = "KXNBASPREAD-26DEC05SAME-HOME5"
        self.assertIn("REJECT_GAME_EXPOSURE_CAP", analyze.check_slip_independence(bad, "DABBLE_SLIP"))
        # two game-line legs in one game
        bad = valid_legs()
        bad[0]["game"] = bad[1]["game"] = "SAME2"
        bad[0]["kalshi_ticker"] = "KXNBAGAME-26DEC05SAME2-A"
        bad[1]["kalshi_ticker"] = "KXNBATOTAL-26DEC05SAME2-220"
        self.assertIn("REJECT_GAME_LINE_CORRELATION", analyze.check_slip_independence(bad, "DABBLE_SLIP"))
        # >6 legs from one sport
        bad = valid_legs()
        for i in range(7):
            bad[i] = make_leg(sport="NBA", game=f"X{i}",
                              kalshi_ticker=f"KXNBAGAME-26DEC05X{i}-HOME")
        self.assertIn("REJECT_SPORT_EXPOSURE_CAP", analyze.check_slip_independence(bad, "DABBLE_SLIP"))
        # date after cap, ticker mismatch, duplicate leg
        bad = valid_legs()
        bad[0]["date"] = "2026-12-27"
        self.assertIn("REJECT_DATE_AFTER_CAP", analyze.check_slip_independence(bad, "DABBLE_SLIP"))
        bad = valid_legs()
        bad[0]["kalshi_ticker"] = "KXNFLGAME-26DEC05G1-AWAY"
        self.assertIn("REJECT_TICKER_SPORT_MISMATCH", analyze.check_slip_independence(bad, "DABBLE_SLIP"))
        bad = valid_legs()
        bad[1] = dict(bad[0])
        self.assertIn("REJECT_DUPLICATE_LEG", analyze.check_slip_independence(bad, "DABBLE_SLIP"))

    def test_ladder_math(self):
        m = analyze.ladder_math(0.90, 0.92)
        self.assertAlmostEqual(m["fee"], 0.005152, places=12)
        self.assertAlmostEqual(m["net_cost"], 0.925152, places=12)
        self.assertAlmostEqual(m["leg_edge"], 0.90 - 0.925152, places=12)
        self.assertAlmostEqual(m["tiers"]["100"]["required_all_hit_prob_for_breakeven"], 0.01, places=12)
        self.assertEqual(m["tiers"]["100"]["max_floor_legs_nonnegative_ev"], 43)
        self.assertEqual(m["tiers"]["250"]["max_floor_legs_nonnegative_ev"], 52)
        self.assertEqual(m["tiers"]["500"]["max_floor_legs_nonnegative_ev"], 58)
        self.assertEqual(m["tiers"]["1000"]["max_floor_legs_nonnegative_ev"], 65)
        self.assertAlmostEqual(m["tiers"]["100"]["example_16_leg_p_all"], 0.90 ** 16, places=12)
        self.assertAlmostEqual(
            m["tiers"]["100"]["example_16_leg_ev_at_tier_multiplier"],
            100 * (0.90 ** 16) - 1.0, places=12,
        )
        self.assertEqual(analyze.ladder_math(0.0, 0.92)["tiers"], {})

    def test_generated_artifacts_and_selected_outcomes(self):
        required = [
            "variant_ledger.csv", "calibration_model_ledger.csv",
            "walk_forward_ledger.csv", "shadow_schema.json", "summary.json",
        ]
        for name in required:
            self.assertTrue((HERE / name).is_file(), name)
        with (HERE / "variant_ledger.csv").open(encoding="utf-8", newline="") as f:
            ledger = list(csv.DictReader(f))
        self.assertEqual(list(ledger[0].keys()), analyze.LEDGER_FIELDS)
        by_variant = Counter((r["sport"], r["variant"]) for r in ledger)
        self.assertTrue(by_variant)
        self.assertTrue(all(v == 3 for v in by_variant.values()))
        split_set = {r["split"] for r in ledger}
        self.assertEqual(split_set, {"train", "test", "holdout"})
        selected = sorted({(r["sport"], r["variant"]) for r in ledger if r["selected_train"] == "True"})
        self.assertEqual(
            selected,
            [("NCAAB", "TIGHT_SPREAD_ASK92"), ("NCAAF", "PASS3_STRUCTURAL")],
        )
        rows = {(r["sport"], r["variant"], r["split"]): r for r in ledger}
        ncaab = rows[("NCAAB", "TIGHT_SPREAD_ASK92", "test")]
        self.assertLess(float(ncaab["net_profit"]), 0.0)
        ncaab_h = rows[("NCAAB", "TIGHT_SPREAD_ASK92", "holdout")]
        self.assertLess(float(ncaab_h["net_profit"]), 0.0)
        ncaaf = rows[("NCAAF", "PASS3_STRUCTURAL", "test")]
        self.assertLess(float(ncaaf["net_profit"]), 0.0)
        ncaaf_h = rows[("NCAAF", "PASS3_STRUCTURAL", "holdout")]
        self.assertEqual(ncaaf_h["n_legs"], "0")

        with (HERE / "shadow_schema.json").open(encoding="utf-8") as f:
            schema = json.load(f)
        self.assertEqual(schema["properties"]["schema_version"]["const"], "cla816.shadow.v1")
        self.assertEqual(schema["properties"]["protected_picks_enabled"]["const"], True)
        self.assertEqual(schema["properties"]["auto_cashout_enabled"]["const"], False)
        self.assertEqual(
            set(schema["properties"]["product"]["enum"]),
            {"KALSHI_PROTECTED_COMBO", "DABBLE_SLIP"},
        )

        with (HERE / "summary.json").open(encoding="utf-8") as f:
            summary = json.load(f)
        self.assertTrue(summary["dataset"]["sha256_ok"])
        self.assertEqual(set(summary["sports"]), set(analyze.CORE))
        for sport in analyze.CORE:
            self.assertIn("worked_example", summary["sports"][sport])
            worked = summary["sports"][sport]["worked_example"]
            if worked.get("present"):
                self.assertEqual(set(worked["ladder"]["tiers"]), {"100", "250", "500", "1000"})
                self.assertIn("p_all_16", worked["dabble16"])
            else:
                self.assertEqual(set(worked["ladder"]["tiers"]), {"100", "250", "500", "1000"})
        # Absent sport is MLB only; NBA/NHL/MLB have no training rows.
        self.assertFalse(summary["sports"]["MLB"]["present"])
        for sport in ("NBA", "NHL", "MLB"):
            self.assertEqual(summary["sports"][sport]["splits"]["train"]["n"], 0)
        self.assertFalse(summary["sports"]["NFL"]["calibration_model_support"]["supported"])
        self.assertTrue(summary["sports"]["NCAAB"]["calibration_model_support"]["supported"])
        self.assertTrue(summary["sports"]["NCAAF"]["calibration_model_support"]["supported"])
        self.assertEqual(summary["sports"]["NCAAF"]["splits"]["holdout"]["n"], 0)

        with (HERE / "walk_forward_ledger.csv").open(encoding="utf-8", newline="") as f:
            wf = list(csv.DictReader(f))
        self.assertTrue(wf)
        self.assertEqual({r["policy"] for r in wf}, {"ALL", "PASS3_STRUCTURAL", "PASS3_CAL_GATE_2PCT"})
        # Chronological within each sport/policy.
        for sport in analyze.CORE:
            for policy in ("ALL", "PASS3_STRUCTURAL", "PASS3_CAL_GATE_2PCT"):
                months = [r["period_month"] for r in wf if r["sport"] == sport and r["policy"] == policy]
                self.assertEqual(months, sorted(months))

    def test_worked_example_real_rows_exist_for_five_sports(self):
        with (HERE / "summary.json").open(encoding="utf-8") as f:
            summary = json.load(f)
        for sport in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF"):
            worked = summary["sports"][sport]["worked_example"]
            self.assertIsNotNone(worked["example_leg"], sport)
            self.assertEqual(worked["example_leg"]["sport"], sport)
            self.assertGreaterEqual(worked["example_leg"]["ask"], 0.90)
            self.assertLessEqual(worked["example_leg"]["ask"], 0.95)
        self.assertIsNone(summary["sports"]["MLB"]["worked_example"]["example_leg"])


if __name__ == "__main__":
    unittest.main()
