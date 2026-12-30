"""Tests for CLA-825 pass-3 leg-selection rules and diagnostics."""

import csv
import math
import unittest
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze  # noqa: E402


def make_row(**overrides):
    row = {
        "date": "2026-10-10", "sport": "NBA",
        "game": "NBA:26OCT10AAABBB", "player": "", "team": "AAA",
        "stat_family": "Total", "leg_type": "game_total",
        "kalshi_ticker": "KXNBATOTAL-26OCT10AAABBB-210",
        "side": "yes", "bid": 0.88, "ask": 0.90,
        "quote_minutes_before_start": 30.0, "mins": 30.0,
        "outcome_hit": "1", "hit": 1,
    }
    row.update(overrides)
    row.setdefault("mid", (row["bid"] + row["ask"]) / 2.0)
    row.setdefault("width", row["ask"] - row["bid"])
    return row


def leg_for_guard(**overrides):
    leg = {
        "sport": "NBA", "ticker": "KXNBAPTS-26OCT10AAABBB-P1-25-*PROT",
        "side": "yes", "leg_type": "player_yes", "player": "P1",
        "team": "AAA", "game": "NBA:26OCT10AAABBB", "stat_family": "PTS",
        "bid": 0.95, "ask": 0.97, "p_leg": 0.96,
        "product_code": "KXNBAPTS-26OCT10AAABBB-P1-25-*PROT",
        "quote_age_sec": 10,
    }
    leg.update(overrides)
    return leg


class Cla825Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.data = analyze.load_data()
        cls.prior = analyze.prior_variant_counts()
        cls.built = analyze.build_variants(cls.rows)
        cls.summary, cls.ledger, cls.built_final = analyze.build_summary(
            cls.rows, cls.data)
        cls.by_name = dict(cls.summary["variant_stats"])

    def test_checksum_and_strict_sport_isolation(self):
        a = self.data
        self.assertTrue(a["sha256_verified"])
        self.assertEqual(a["source_sha256_expected"], analyze.SHA)
        self.assertEqual(a["source_sha256_observed"], analyze.SHA)
        self.assertEqual(
            analyze.SHA,
            "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28")
        self.assertEqual(a["total_raw_rows"], 50022)
        self.assertEqual(a["retained_rows_total"], 50022)
        for key in ("excluded_non_core_rows", "excluded_date_after_cap_rows",
                    "excluded_invalid_outcome_rows",
                    "excluded_non_pregame_rows",
                    "excluded_ask_out_of_band_rows",
                    "excluded_duplicate_ticker_side_rows"):
            self.assertEqual(a[key], 0)
        expected = {
            "NBA": (13615, {"train": 0, "test": 4657, "holdout": 8958}, 6105),
            "NFL": (5910, {"train": 402, "test": 5005, "holdout": 503}, 5407),
            "NHL": (2203, {"train": 0, "test": 702, "holdout": 1501}, 1059),
            "NCAAB": (17478, {"train": 2004, "test": 9644, "holdout": 5830}, 0),
            "NCAAF": (10816, {"train": 523, "test": 10293, "holdout": 0}, 0),
            "MLB": (0, {"train": 0, "test": 0, "holdout": 0}, 0),
        }
        for sport, (n, splits, players) in expected.items():
            sa = a["per_sport"][sport]
            self.assertEqual(sa["raw_rows"], n)
            self.assertEqual(sa["retained_rows"], n)
            self.assertEqual(sa["retained_by_split"], splits)
            self.assertEqual(sa["player_rows"], players)
            self.assertEqual(sa["mismatched_ticker_rows"], 0)
            self.assertEqual(sa["prot_suffix_rows"], 0)
            self.assertEqual(sa["live_phase_rows"], 0)
            self.assertEqual(sa["steam_rows"], 0)
            self.assertEqual(sa["sharp_quote_rows"], 0)
        self.assertEqual(a["per_sport"]["NBA"]["ticker_token_counts"], {
            "3PT": 1593, "AST": 1213, "GAME": 6, "PTS": 1530,
            "REB": 1769, "SPREAD": 3340, "TOTAL": 4164})
        self.assertEqual(a["per_sport"]["NFL"]["ticker_token_counts"], {
            "GAME": 5, "PASSYDS": 391, "REC": 1642, "RECYDS": 2260,
            "RSHYDS": 1114, "SPREAD": 295, "TOTAL": 203})
        self.assertEqual(a["per_sport"]["NHL"]["ticker_token_counts"],
                         {"PTS": 1059, "SPREAD": 320, "TOTAL": 824})
        self.assertEqual(a["per_sport"]["NCAAB"]["ticker_token_counts"],
                         {"GAME": 2194, "SPREAD": 5466, "TOTAL": 9818})
        self.assertEqual(a["per_sport"]["NCAAF"]["ticker_token_counts"],
                         {"GAME": 433, "SPREAD": 6030, "TOTAL": 4353})
        self.assertTrue(all(r["sport"] in analyze.CORE_SPORTS
                            for r in self.rows))
        self.assertTrue(all(r["date"] <= "2026-12-26" for r in self.rows))
        self.assertTrue(all(r["mins"] > 0 for r in self.rows))
        self.assertTrue(all(0.85 - 1e-9 <= r["ask"] <= 0.95 + 1e-9
                            for r in self.rows))
        for sport in analyze.CORE_SPORTS:
            prefix = analyze.SPORT_TICKERS[sport][0]
            self.assertTrue(all(r["kalshi_ticker"].startswith(prefix)
                                for r in self.rows if r["sport"] == sport))

    def test_ticker_tokens_and_splits(self):
        for sport, (prefix, tokens) in analyze.SPORT_TICKERS.items():
            for token in tokens:
                self.assertEqual(
                    analyze.ticker_token(sport, prefix + token + "-x"), token)
            self.assertIsNone(analyze.ticker_token(sport, prefix + "BAD-x"))
            self.assertIsNone(analyze.ticker_token(sport, "KXNOPE" + token))
            self.assertIsNone(analyze.ticker_token(sport, None))
        self.assertEqual(analyze.split_for_date("2026-09-30"), "train")
        self.assertEqual(analyze.split_for_date("2026-10-01"), "test")
        self.assertEqual(analyze.split_for_date("2026-11-30"), "test")
        self.assertEqual(analyze.split_for_date("2026-12-01"), "holdout")
        self.assertEqual(analyze.split_for_date("2026-12-26"), "holdout")
        self.assertIsNone(analyze.split_for_date("2026-12-27"))

    def test_fee_statistics_and_risk_clustering(self):
        self.assertAlmostEqual(analyze.fee(0.90), 0.0063, places=12)
        self.assertAlmostEqual(analyze.fee(0.85), 0.008925, places=12)
        row = make_row(ask=0.90, bid=0.88, hit=1)
        s = analyze.leg_stats([row])
        self.assertEqual(s["posted"], 1)
        self.assertEqual(s["games"], 1)
        self.assertEqual(s["dates"], 1)
        self.assertAlmostEqual(s["hit_rate"], 1.0, places=12)
        self.assertAlmostEqual(s["mean_mid"], 0.89, places=12)
        self.assertAlmostEqual(s["calibration"], 0.11, places=12)
        self.assertAlmostEqual(s["brier_mid"], 0.0121, places=12)
        self.assertAlmostEqual(
            s["roi_ask_fee"], (1.0 - 0.90 - analyze.fee(0.90)) / (
                0.90 + analyze.fee(0.90)), places=12)
        self.assertIsNone(s["se_used"])
        self.assertEqual(analyze.leg_stats([])["posted"], 0)
        vals = [1.0, 0.0, 1.0, 0.0]
        se, groups = analyze.cluster_mean_se(vals, ["a", "a", "b", "b"])
        self.assertEqual(groups, 2)
        self.assertIsNotNone(se)
        self.assertIsNone(analyze.cluster_mean_se([0.1], ["a"])[0])
        stress = analyze.with_ask_plus([row], 0.01)[0]
        self.assertAlmostEqual(stress["ask"], 0.91, places=12)
        self.assertAlmostEqual(stress["mid"], row["mid"], places=12)

    def test_prior_counts_metadata_and_new_variants(self):
        p = self.prior
        self.assertEqual(p["prior_global_cumulative"], 4496)
        self.assertEqual(p["prior_sport_counts"], {
            "NBA": 809, "NFL": 954, "NHL": 855, "NCAAB": 920,
            "NCAAF": 777, "MLB": 19})
        self.assertEqual(len(p["prior_names"]), p["prior_names_count"])
        self.assertEqual(len(p["prior_sport_ids"]["NCAAB"]), 920)
        self.assertEqual(len(self.built[1]), 96)
        self.assertEqual([x["variant_id"] for x in self.built[1]],
                         ["V%d" % i for i in range(4497, 4593)])
        names = [x["rule_name"] for x in self.built[1]]
        self.assertEqual(len(names), len(set(names)))
        self.assertFalse(set(names) & set(p["prior_names"]))
        for x in self.built[1]:
            self.assertEqual(x["sports"] if "sports" in x else x["sport"],
                             x["sport"])
            self.assertTrue(x["rule_name"].startswith(
                "cla825_" + x["sport"].lower() + "_"))
        vc = self.summary["variant_counts"]
        self.assertEqual(vc["new_variants"], 96)
        self.assertEqual(vc["new_by_sport"], {s: 16 for s in analyze.CORE_SPORTS})
        self.assertEqual(vc["new_global_index"], 4592)
        self.assertEqual(vc["cumulative_sport_counts"], {
            "NBA": 825, "NFL": 970, "NHL": 871, "NCAAB": 936,
            "NCAAF": 793, "MLB": 35})
        self.assertEqual(vc["ledger_rows"], 288)
        self.assertEqual(vc["global_two_sided_bonferroni_z"], 4.399)
        self.assertEqual(vc["variant_ids"][0], "V4497")
        self.assertEqual(vc["variant_ids"][-1], "V4592")

    def test_variant_stats_verdicts_and_ledger(self):
        counts = self.summary["verdict_counts"]
        self.assertEqual(counts, {
            "UNTESTABLE (train sample below floor)": 80,
            "diagnostic only": 12,
            "KILL (fails train calibration)": 4})
        kills = sorted(k for k, v in self.by_name.items()
                       if v["verdict"].startswith("KILL"))
        self.assertEqual(kills, [
            "cla825_ncaab_ML_ge93",
            "cla825_ncaab_right_tail_game_85_90",
            "cla825_ncaaf_booster_ge92_quote_le120m",
            "cla825_ncaaf_right_tail_game_85_90",
        ])
        ml = self.by_name["cla825_ncaab_ML_ge93"]["by_split"]
        self.assertEqual((ml["train"]["posted"], ml["train"]["games"],
                          ml["train"]["dates"]), (502, 298, 101))
        self.assertAlmostEqual(ml["train"]["calibration"], 0.013018, places=6)
        self.assertAlmostEqual(ml["train"]["brier_mid"], 0.050956, places=6)
        self.assertAlmostEqual(ml["train"]["t_cal"], 0.893595, places=6)
        self.assertAlmostEqual(ml["test"]["calibration"], 0.036493, places=6)
        self.assertAlmostEqual(ml["holdout"]["calibration"], -0.0542, places=6)
        tt = self.by_name["cla825_ncaab_tail_total_ge93"]["by_split"]
        self.assertEqual(tt["test"]["posted"], 2124)
        self.assertAlmostEqual(tt["test"]["calibration"], 0.009776, places=6)
        self.assertAlmostEqual(tt["test"]["brier_mid"], 0.081815, places=6)
        self.assertAlmostEqual(tt["test"]["roi_ask_fee"], -0.030347, places=6)
        self.assertEqual(tt["holdout"]["posted"], 1143)
        self.assertAlmostEqual(tt["holdout"]["calibration"], 0.008189, places=6)
        cf = self.by_name["cla825_ncaaf_tail_total_ge93"]["by_split"]
        self.assertEqual((cf["train"]["posted"], cf["train"]["games"],
                          cf["train"]["dates"]), (29, 29, 10))
        self.assertAlmostEqual(cf["train"]["calibration"], 0.035172, places=6)
        self.assertEqual(cf["test"]["posted"], 1135)
        self.assertAlmostEqual(cf["test"]["calibration"], 0.017727, places=6)
        self.assertEqual(cf["holdout"]["posted"], 0)
        gate = self.by_name[
            "cla825_ncaaf_booster_ge92_quote_le120m"]["by_split"]
        self.assertEqual(gate["train"]["posted"], 130)
        self.assertAlmostEqual(gate["train"]["calibration"], 0.038192, places=6)
        self.assertAlmostEqual(gate["train"]["t_cal"], 1.529105, places=6)
        self.assertEqual(gate["test"]["posted"], 3625)
        self.assertAlmostEqual(gate["test"]["calibration"], 0.007946, places=6)
        rt = self.by_name["cla825_ncaab_right_tail_game_85_90"]["by_split"]
        self.assertEqual(rt["train"]["posted"], 202)
        self.assertAlmostEqual(rt["train"]["calibration"], 0.038837, places=6)
        self.assertAlmostEqual(rt["test"]["calibration"], -0.006113, places=6)
        stress = self.by_name["cla825_ncaab_booster_ge92_ask_plus_1c"]["by_split"]
        self.assertEqual(stress["train"]["posted"], 51)
        self.assertAlmostEqual(stress["train"]["mean_ask"], 0.945882, places=6)
        self.assertAlmostEqual(stress["train"]["roi_ask_fee"], -0.215237,
                               places=6)
        self.assertEqual(len(self.ledger), 288)
        with open(HERE / "variant_ledger.csv", newline="") as handle:
            on_disk = list(csv.DictReader(handle))
        expected = [{k: str(v) for k, v in row.items()}
                    for row in self.ledger]
        self.assertEqual(on_disk, expected)
        self.assertEqual(list(on_disk[0].keys()), analyze.VARIANT_FIELDS)

    def test_new_slips_and_booster_sleeves(self):
        self.assertEqual(self.by_name["cla825_nba_dabble16_max1_per_game"]
                         ["by_split"]["holdout"]["posted"], 0)
        ncaab = self.by_name["cla825_ncaab_dabble16_max1_per_game"]["by_split"]
        self.assertEqual((ncaab["train"]["posted"],
                          ncaab["train"]["dates"]), (18, 18))
        self.assertAlmostEqual(ncaab["train"]["hit_rate"], 0.333333, places=6)
        self.assertAlmostEqual(ncaab["train"]["mean_mid"], 0.170930, places=6)
        self.assertAlmostEqual(ncaab["train"]["calibration"], 0.162403,
                               places=6)
        self.assertAlmostEqual(ncaab["holdout"]["calibration"], -0.083133,
                               places=6)
        mix = self.by_name["cla825_ncaab_dabble16_max2_rule90"]["by_split"]
        self.assertEqual((mix["train"]["posted"], mix["test"]["posted"],
                          mix["holdout"]["posted"]), (11, 27, 19))
        self.assertAlmostEqual(mix["train"]["calibration"], 0.174117, places=6)
        self.assertAlmostEqual(mix["holdout"]["calibration"], -0.153252,
                               places=6)
        bo = self.by_name["cla825_ncaab_dabble16_cross_game_boosters"]["by_split"]
        self.assertEqual((bo["train"]["posted"], bo["test"]["posted"],
                          bo["holdout"]["posted"]), (4, 26, 14))
        self.assertEqual(bo["train"]["hit_rate"], 0.0)
        self.assertAlmostEqual(bo["test"]["hit_rate"], 0.423077, places=6)
        sleeve = self.by_name["cla825_ncaab_booster_sleeve_8_cross_game"]["by_split"]
        self.assertEqual((sleeve["train"]["posted"], sleeve["test"]["posted"],
                          sleeve["holdout"]["posted"]), (14, 27, 19))
        self.assertAlmostEqual(sleeve["train"]["mean_mid"], 0.128195, places=6)
        self.assertAlmostEqual(sleeve["holdout"]["calibration"], -0.141138,
                               places=6)
        # Every slip proxy is exactly 16 (or 8) legs and untestable in train.
        for name, v in self.by_name.items():
            if "dabble16" in name or "booster_sleeve" in name:
                self.assertEqual(v["verdict"],
                                 "UNTESTABLE (train sample below floor)")

    def test_cross_game_booster_pairs(self):
        pair = self.by_name["cla825_ncaab_cross_game_booster_pair_ge90"]
        sp = pair["by_split"]
        self.assertEqual((sp["test"]["posted"], sp["test"]["games"],
                          sp["test"]["dates"]), (3516, 1165, 27))
        self.assertAlmostEqual(sp["test"]["pair_joint_misses"], 20.0, places=6)
        self.assertAlmostEqual(sp["test"]["pair_expected_misses"], 30.63025,
                               places=6)
        self.assertAlmostEqual(sp["test"]["pair_r"], 0.652949, places=6)
        self.assertAlmostEqual(sp["test"]["pair_rho"], -0.035298, places=6)
        self.assertEqual(analyze.pair_label(sp["test"]),
                         "NEGATIVE CORRELATION (CONSERVATIVE)")
        self.assertEqual(analyze.pair_label(sp["holdout"]),
                         "CROSS-GAME BOOSTER NEAR INDEPENDENT")
        self.assertEqual(analyze.pair_label(sp["train"]),
                         "UNTESTABLE (pairs < 100)")
        nhl = self.by_name["cla825_nhl_cross_game_booster_pair_ge90"]["by_split"]
        self.assertAlmostEqual(nhl["test"]["pair_rho"], -0.100174, places=6)
        self.assertEqual(analyze.pair_label(nhl["test"]),
                         "NEGATIVE CORRELATION (CONSERVATIVE)")
        # Labels are per split on disk.
        rows = [r for r in self.ledger
                if r["rule_name"] == "cla825_ncaab_cross_game_booster_pair_ge90"]
        self.assertEqual({r["split"]: r["pair_label"] for r in rows}, {
            "train": "UNTESTABLE (pairs < 100)",
            "test": "NEGATIVE CORRELATION (CONSERVATIVE)",
            "holdout": "CROSS-GAME BOOSTER NEAR INDEPENDENT",
        })

    def test_translator_and_price_band_calibration(self):
        tr = self.summary["translator"]
        self.assertEqual(tr["NBA"]["fit_status"],
                         "UNTESTABLE (train n<100)")
        self.assertEqual(tr["NHL"]["fit_status"],
                         "UNTESTABLE (train n<100)")
        self.assertEqual(tr["NFL"]["train_n"], 402)
        self.assertEqual(tr["NCAAB"]["train_n"], 2004)
        self.assertEqual(tr["NCAAF"]["train_n"], 523)
        self.assertAlmostEqual(tr["NFL"]["model"]["a"], 1.027206, places=6)
        self.assertAlmostEqual(tr["NCAAB"]["model"]["a"], 1.00572, places=6)
        self.assertEqual(tr["NFL"]["splits"]["test"]["posted"], 5005)
        self.assertAlmostEqual(
            tr["NFL"]["splits"]["test"]["brier_improvement"], 0.000009,
            places=8)
        self.assertAlmostEqual(
            tr["NCAAB"]["splits"]["test"]["brier_improvement"], 0.000007,
            places=8)
        self.assertAlmostEqual(
            tr["NCAAF"]["splits"]["test"]["brier_improvement"], -0.000791,
            places=6)
        self.assertAlmostEqual(
            tr["NCAAF"]["splits"]["test"]["t_cal_model"], -5.194119, places=5)
        pb = self.summary["price_bands"]
        self.assertEqual(pb["NCAAB"]["test"]["93_95"]["n"], 3438)
        self.assertAlmostEqual(pb["NCAAB"]["test"]["93_95"]["calibration"],
                               0.009104, places=6)
        self.assertAlmostEqual(pb["NCAAB"]["test"]["93_95"]["brier_mid"],
                               0.079312, places=6)
        self.assertEqual(pb["NBA"]["holdout"]["93_95"]["n"], 2599)
        self.assertAlmostEqual(pb["NBA"]["holdout"]["93_95"]["calibration"],
                               -0.004236, places=6)
        self.assertEqual(pb["NCAAF"]["test"]["93_95"]["n"], 2795)
        self.assertAlmostEqual(pb["NCAAF"]["test"]["93_95"]["calibration"],
                               0.013567, places=6)
        self.assertEqual(pb["MLB"]["test"], {})

    def test_ladder_feasibility_and_prototypes(self):
        lf = self.summary["ladder_feasibility"]
        expected_max = {"NBA": 66.823, "NFL": 6.74, "NHL": 16.877,
                        "NCAAB": 63.109, "NCAAF": 63.231}
        for sport, mx in expected_max.items():
            self.assertAlmostEqual(lf[sport]["all"]["max_max_mult"], mx,
                                   places=3)
            for target in (100, 250, 500, 1000):
                self.assertEqual(
                    lf[sport]["all"]["dates_reaching_%dx" % target], 0)
        self.assertEqual(lf["MLB"]["all"]["dates"], 0)
        self.assertEqual(lf["NCAAB"]["test"]["max_legs"], 35)
        self.assertLessEqual(lf["NCAAB"]["test"]["max_breakout_share"], 0.40)
        ex = self.summary["prototype_examples"]
        self.assertEqual(ex["exposure_substitution"], {
            "decision": "SUBSTITUTE_SAME_RUNG",
            "selected_player": "Player C",
            "rung_changed": False,
            "do_not_drop_rung": True,
            "exposure_after": 15.0,
        })
        self.assertEqual(ex["ladder_live_fixture"]["max_mult_eligible"], 1.14)
        self.assertEqual(ex["ladder_live_fixture"]["status"],
                         "LADDER_INFEASIBLE")
        self.assertEqual(ex["sharp_gate_fixture"][0]["flags"],
                         ["SHARP_STALE", "SHARP_FIXED_SD_MODEL"])
        self.assertFalse(ex["sharp_gate_fixture"][0]["steam_tripwire_active"])
        self.assertEqual(ex["sharp_gate_fixture"][1]["flags"],
                         ["SHARP_THIN", "SHARP_FIXED_SD_MODEL"])
        self.assertEqual(ex["sharp_gate_fixture"][2]["blocks"],
                         ["BLOCK_NCAAB"])
        # Guard: a valid protected Kalshi ticket; missing *PROT / NCAAB / off.
        self.assertEqual(analyze.check_ticket(
            "kalshi", "NBA", [leg_for_guard()], 5.0, True, True,
            "pregame", 100), [])
        self.assertIn("VETO_MISSING_PROT_SUFFIX", analyze.check_ticket(
            "kalshi", "NBA", [leg_for_guard(product_code="P1-NOPROT")],
            5.0, True, True, "pregame", 100))
        self.assertIn("VETO_PROT_YES_UNDER_96", analyze.check_ticket(
            "kalshi", "NBA", [leg_for_guard(ask=0.95)], 5.0, True, True,
            "pregame", 100))
        self.assertIn("VETO_PROTECTED_PICKS_DISABLED", analyze.check_ticket(
            "kalshi", "NBA", [leg_for_guard()], 5.0, False, True,
            "pregame", 100))
        self.assertIn("VETO_NCAAB_LIVE", analyze.check_ticket(
            "kalshi", "NCAAB", [leg_for_guard(sport="NCAAB")], 5.0,
            True, True, "pregame", 100))
        self.assertIn("VETO_DABBLE_NOT_16", analyze.check_ticket(
            "dabble", "NBA", [leg_for_guard()], 5.0, False, True,
            "pregame", None))
        self.assertIn("VETO_AUTO_CASHOUT_MUST_BE_OFF", analyze.check_ticket(
            "kalshi", "NBA", [leg_for_guard()], 5.0, True, False,
            "pregame", 100))
        self.assertIn("VETO_INVALID_USD_STAKE", analyze.check_ticket(
            "kalshi", "NBA", [leg_for_guard()], 5.005, True, True,
            "pregame", 100))
        # Exposure substitution never drops to a tighter rung.
        exposure = {"Player A": 40.0}
        primary = {"player": "Player A", "rung": 500, "sport": "NBA",
                   "stake_usd": 15.0, "valid": True, "p_cal": 0.95}
        candidates = [
            {"player": "B", "rung": 1000, "sport": "NBA",
             "stake_usd": 15.0, "valid": True, "p_cal": 0.99}]
        routed = analyze.route_exposure(primary, candidates, exposure)
        self.assertEqual(routed["decision"],
                         "VETO_EXPOSURE_CAP_NO_SUBSTITUTE")
        self.assertTrue(routed["do_not_drop_rung"])
        self.assertFalse(routed["rung_changed"])
        self.assertIsNone(routed["selected"])

    def test_postmortem_and_report_contract(self):
        pm = analyze.postmortem_summary(self.rows)
        self.assertEqual(pm["NCAAB"]["test"]["n"], 9644)
        self.assertNotIn("train", pm["NBA"])
        self.assertAlmostEqual(pm["NFL"]["test"]["brier_mid"], 0.086883,
                               places=6)
        text = (HERE / "report.md").read_text(encoding="utf-8")
        first = ("historical results can only KILL an idea or NOMINATE it "
                 "for a forward paper test. Nothing goes live without "
                 "Blaine's approval.")
        self.assertEqual(text.splitlines()[0], first)
        self.assertNotIn("\r", text)
        self.assertTrue(text.endswith("\n"))
        for needle in ("V4497-V4592", "66.823x", "NO NOMINATION",
                       "*PROT", "Dabble", "exposure cap"):
            self.assertIn(needle, text)
        self.assertFalse(math.isnan(
            self.summary["variant_counts"]["new_global_index"]))


if __name__ == "__main__":
    unittest.main()
