"""Tests for CLA-814 wave 1150 leg-selection research deliverables."""

import collections
import csv
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze  # noqa: E402


class Cla814LegRulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.data_audit = analyze.load_data()
        cls.prior = analyze.prior_variant_counts()
        cls.ledger, cls.meta = analyze.ledger_rows(cls.rows, cls.prior)
        cls.by_name = {m["rule_name"]: m for m in cls.meta}
        cls.by_id = {m["variant_id"]: m for m in cls.meta}
        cls.summary = analyze.audit(cls.rows, cls.data_audit, cls.prior)

    def test_data_sha_and_strict_sport_isolation(self):
        a = self.data_audit
        self.assertEqual(a["source_sha256_expected"], analyze.SHA)
        self.assertEqual(a["source_sha256_observed"], analyze.SHA)
        self.assertTrue(a["sha256_verified"])
        self.assertEqual(a["core_sports"],
                         ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"])
        self.assertEqual(a["total_raw_rows"], 50022)
        self.assertEqual(a["retained_rows_total"], 50022)
        for key in ("excluded_non_core_rows",
                    "excluded_date_after_cap_rows",
                    "excluded_invalid_outcome_rows",
                    "excluded_non_pregame_rows",
                    "excluded_ask_out_of_band_rows",
                    "excluded_duplicate_ticker_side_rows"):
            self.assertEqual(a[key], 0, msg=key)
        expected_rows = {"NBA": 13615, "NFL": 5910, "NHL": 2203,
                         "NCAAB": 17478, "NCAAF": 10816, "MLB": 0}
        expected_splits = {
            "NBA": {"train": 0, "test": 4657, "holdout": 8958},
            "NFL": {"train": 402, "test": 5005, "holdout": 503},
            "NHL": {"train": 0, "test": 702, "holdout": 1501},
            "NCAAB": {"train": 2004, "test": 9644, "holdout": 5830},
            "NCAAF": {"train": 523, "test": 10293, "holdout": 0},
            "MLB": {"train": 0, "test": 0, "holdout": 0},
        }
        expected_tokens = {
            "NBA": {"3PT": 1593, "AST": 1213, "GAME": 6, "PTS": 1530,
                    "REB": 1769, "SPREAD": 3340, "TOTAL": 4164},
            "NFL": {"GAME": 5, "PASSYDS": 391, "REC": 1642,
                    "RECYDS": 2260, "RSHYDS": 1114, "SPREAD": 295,
                    "TOTAL": 203},
            "NHL": {"PTS": 1059, "SPREAD": 320, "TOTAL": 824},
            "NCAAB": {"GAME": 2194, "SPREAD": 5466, "TOTAL": 9818},
            "NCAAF": {"GAME": 433, "SPREAD": 6030, "TOTAL": 4353},
            "MLB": {},
        }
        for sport in analyze.CORE_SPORTS:
            sa = a["per_sport"][sport]
            self.assertEqual(sa["raw_rows"], expected_rows[sport])
            self.assertEqual(sa["retained_rows"], expected_rows[sport])
            self.assertEqual(sa["retained_by_split"], expected_splits[sport])
            self.assertEqual(sa["ticker_token_counts"], expected_tokens[sport])
            self.assertEqual(sa["mismatched_ticker_rows"], 0)
            self.assertEqual(sa["mismatched_ticker_samples"], [])
            self.assertEqual(sa["excluded_date_after_cap_rows"], 0)
            self.assertEqual(sa["excluded_invalid_outcome_rows"], 0)
            self.assertEqual(sa["excluded_non_pregame_rows"], 0)
            self.assertEqual(sa["excluded_ask_out_of_band_rows"], 0)
            self.assertEqual(sa["excluded_duplicate_ticker_side_rows"], 0)
            self.assertEqual(sa["prot_suffix_rows"], 0)
        self.assertEqual(a["per_sport"]["NBA"]["player_rows"], 6105)
        self.assertEqual(a["per_sport"]["NFL"]["player_rows"], 5407)
        self.assertEqual(a["per_sport"]["NHL"]["player_rows"], 1059)
        self.assertEqual(a["per_sport"]["NCAAB"]["player_rows"], 0)
        self.assertEqual(a["per_sport"]["NCAAF"]["player_rows"], 0)
        self.assertEqual(a["per_sport"]["NBA"]["min_date_retained"],
                         "2026-10-21")
        self.assertEqual(a["per_sport"]["NCAAF"]["max_date_retained"],
                         "2026-11-28")
        self.assertEqual(len(self.rows), 50022)
        for r in self.rows:
            self.assertIn(r["sport"], analyze.CORE_SPORTS)
            self.assertIsNotNone(
                analyze.ticker_token(r["sport"], r["kalshi_ticker"]))
            self.assertLessEqual(r["date"], "2026-12-26")
            self.assertIn(r["hit"], (0, 1))
            self.assertGreater(r["mins"], 0)
            self.assertGreaterEqual(r["ask"], 0.85 - 1e-9)
            self.assertLessEqual(r["ask"], 0.95 + 1e-9)

    def test_ticker_split_fee_and_multiplier_math(self):
        for sport, (prefix, tokens) in analyze.SPORT_TICKERS.items():
            for token in tokens:
                self.assertEqual(
                    analyze.ticker_token(sport, prefix + token + "-X"), token)
        self.assertIsNone(analyze.ticker_token("NBA", "KXNFLPASSYDS-X"))
        self.assertIsNone(analyze.ticker_token("MLB", "KXNHLPTS-X"))
        self.assertIsNone(analyze.ticker_token("NOPE", "KXNBA-X"))
        self.assertEqual(analyze.split_for_date("2026-09-30"), "train")
        self.assertEqual(analyze.split_for_date("2026-10-01"), "test")
        self.assertEqual(analyze.split_for_date("2026-11-30"), "test")
        self.assertEqual(analyze.split_for_date("2026-12-01"), "holdout")
        self.assertEqual(analyze.split_for_date("2026-12-26"), "holdout")
        self.assertIsNone(analyze.split_for_date("2026-12-27"))
        self.assertAlmostEqual(analyze.fee(0.90), 0.0063, places=12)
        self.assertAlmostEqual(analyze.fee(0.85), 0.008925, places=12)
        self.assertEqual(analyze.required_legs(100, 0.85), 29)
        self.assertEqual(analyze.required_legs(250, 0.90), 53)
        self.assertEqual(analyze.required_legs(500, 0.92), 75)
        self.assertEqual(analyze.required_legs(1000, 0.95), 135)
        self.assertAlmostEqual(analyze.net_payout_multiple(116.2713),
                               108.202309, places=6)
        self.assertAlmostEqual(analyze.required_avg_ask(100, 20),
                               0.7943282347, places=9)
        self.assertAlmostEqual(analyze.required_avg_ask(1000, 30),
                               0.7943282347, places=9)
        self.assertAlmostEqual(
            analyze.joint_hit_probability([0.90] * 16),
            0.1853020188851841, places=12)
        self.assertAlmostEqual(
            analyze.joint_hit_probability(
                [0.90] * 16, [(0, 1, 0.30), (2, 3, 0.30), (4, 5, 0.30)]),
            0.18145125106538051, places=12)
        self.assertAlmostEqual(
            analyze.joint_hit_probability(
                [0.90] * 16, [(0, 1, 1.60), (2, 3, 1.60), (4, 5, 1.60)]),
            0.1886676550791769, places=12)

    def test_platform_guard_and_exposure_router(self):
        kalshi_leg = {"game_id": "g1", "player_id": "p1", "side": "yes",
                      "is_player_prop": True,
                      "product_code": "KXNBAPTS-26DEC03CLECHI-P1-20*PROT"}
        self.assertEqual(analyze.guard_ticket(
            "kalshi", "NBA", [kalshi_leg], 5.0, True, True), [])
        bad = dict(kalshi_leg, product_code="KXNBAPTS-X*prot")
        self.assertIn("VETO_MISSING_PROT_SUFFIX", analyze.guard_ticket(
            "kalshi", "NBA", [bad], 5.0, True, True))
        self.assertIn("VETO_PROTECTED_PICKS_DISABLED", analyze.guard_ticket(
            "kalshi", "NBA", [kalshi_leg], 5.0, False, True))
        self.assertIn("VETO_AUTO_CASHOUT_MUST_BE_OFF", analyze.guard_ticket(
            "kalshi", "NBA", [kalshi_leg], 5.0, True, False))
        self.assertIn("VETO_NON_CORE_SPORT", analyze.guard_ticket(
            "kalshi", "SOC", [kalshi_leg], 5.0, True, True))
        self.assertIn("VETO_INVALID_USD_STAKE", analyze.guard_ticket(
            "kalshi", "NBA", [kalshi_leg], float("nan"), True, True))
        self.assertIn("VETO_INVALID_USD_STAKE", analyze.guard_ticket(
            "kalshi", "NBA", [kalshi_leg], 5.005, True, True))
        dabble_legs = [{
            "game_id": "g%d" % (i // 3), "player_id": "p%d" % i,
            "side": "yes", "is_player_prop": False,
            "product_code": "D%d" % i} for i in range(16)]
        self.assertEqual(analyze.guard_ticket(
            "dabble", "NBA", dabble_legs, 5.0, False, True), [])
        self.assertIn("VETO_DABBLE_NOT_16", analyze.guard_ticket(
            "dabble", "NBA", dabble_legs[:15], 5.0, False, True))
        over_game = [dict(leg) for leg in dabble_legs]
        for leg in over_game[:4]:
            leg["game_id"] = "g0"
        self.assertIn("VETO_MAX_LEGS_PER_GAME", analyze.guard_ticket(
            "dabble", "NBA", over_game, 5.0, False, True))

        primary = {"player_id": "A", "ladder_rung": 500, "stake_usd": 15.0,
                   "p_cal": 0.93}
        exposures = {"A": 40.0, "B": 10.0, "C": 0.0}
        subs = [
            {"player_id": "B", "ladder_rung": 500, "stake_usd": 15.0,
             "side": "yes", "valid": True, "p_cal": 0.94},
            {"player_id": "C", "ladder_rung": 500, "stake_usd": 15.0,
             "side": "yes", "valid": True, "p_cal": 0.95},
            {"player_id": "D", "ladder_rung": 1000, "stake_usd": 15.0,
             "side": "yes", "valid": True, "p_cal": 0.99},
        ]
        route = analyze.route_exposure(primary, subs, exposures, "kalshi")
        self.assertEqual(route["action"], "SUBSTITUTE_SAME_RUNG")
        self.assertEqual(route["selected_player_id"], "C")
        self.assertEqual(route["ladder_rung"], 500)
        self.assertFalse(route["rung_changed"])
        self.assertEqual(route["exposure_after_usd"], 15.0)
        only_tighter = [subs[2]]
        route2 = analyze.route_exposure(primary, only_tighter, exposures,
                                        "kalshi")
        self.assertEqual(route2["action"],
                         "VETO_EXPOSURE_CAP_NO_SUBSTITUTE")
        self.assertTrue(route2["do_not_drop_rung"])
        self.assertFalse(route2["rung_changed"])
        accept = analyze.route_exposure(
            {"player_id": "B", "ladder_rung": 250, "stake_usd": 10.0,
             "p_cal": 0.91}, [], exposures, "kalshi")
        self.assertEqual(accept["action"], "ACCEPT")
        self.assertEqual(accept["exposure_after_usd"], 20.0)

    def test_dabble16_proxy_construction_caps_and_stats(self):
        for sport in analyze.CORE_SPORTS:
            sr = [r for r in self.rows if r["sport"] == sport]
            slips = analyze.dabble_slips_for_sport(sr)
            for slip in slips:
                self.assertEqual(len(slip["legs"]), 16)
                counts = collections.Counter(
                    r["game"] for r in slip["legs"])
                self.assertLessEqual(max(counts.values()), 3)
                players = [r["player"] for r in slip["legs"] if r["player"]]
                self.assertEqual(len(players), len(set(players)))
                self.assertTrue(all(r["sport"] == sport
                                    for r in slip["legs"]))
        ncaab = [r for r in self.rows if r["sport"] == "NCAAB"]
        slips = analyze.dabble_slips_for_sport(ncaab)
        self.assertEqual(len(slips), 68)
        st = analyze.slip_stats(analyze.rows_for_split(slips, "train"))
        self.assertEqual(st["posted"], 22)
        self.assertEqual(st["dates"], 22)
        self.assertAlmostEqual(st["hit_rate"], 0.272727, places=6)
        self.assertAlmostEqual(st["mean_mid"], 0.156083, places=6)
        self.assertAlmostEqual(st["brier_mid"], 0.191984, places=6)

    def test_prior_counts_and_ledger_contract(self):
        p = self.prior
        self.assertEqual(p["prior_global_cumulative"], 4239)
        self.assertEqual(p["prior_sport_counts"], {
            "NBA": 781, "NFL": 906, "NHL": 776, "NCAAB": 858,
            "NCAAF": 756, "MLB": 0})
        vc = self.summary["variant_counts"]
        self.assertEqual(vc["new_variants"], 60)
        self.assertEqual(vc["new_by_sport"], {
            "NBA": 12, "NFL": 10, "NHL": 10, "NCAAB": 10,
            "NCAAF": 10, "MLB": 8})
        self.assertEqual(vc["cumulative_global_index"], 4299)
        self.assertEqual(vc["cumulative_sport_counts"], {
            "NBA": 793, "NFL": 916, "NHL": 786, "NCAAB": 868,
            "NCAAF": 766, "MLB": 8})
        self.assertEqual(vc["ledger_row_count"], 180)
        self.assertEqual(vc["bonferroni_z_global"], 4.231)
        self.assertEqual(self.summary["verdict_counts"], {
            "UNTESTABLE (train sample below floor)": 32,
            "diagnostic only": 24,
            "KILL (fails train calibration)": 2,
            "NO NOMINATION (holdout empty)": 2,
        })
        ledger_path = HERE / "variant_ledger.csv"
        self.assertTrue(ledger_path.is_file())
        with open(ledger_path, newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(reader.fieldnames, analyze.VARIANT_FIELDS)
            rows = list(reader)
        self.assertEqual(len(rows), 180)
        self.assertEqual(len({r["variant_id"] for r in rows}), 60)
        ids = sorted({r["variant_id"] for r in rows},
                     key=lambda x: int(x[1:]))
        self.assertEqual(ids[0], "V4240")
        self.assertEqual(ids[-1], "V4299")
        self.assertEqual(collections.Counter(r["kind"] for r in rows), {
            "leg_rule": 108, "comparator": 18, "slip_proxy": 18,
            "pair_diagnostic": 36})
        seen_splits = collections.defaultdict(set)
        for r in rows:
            seen_splits[r["variant_id"]].add(r["split"])
            self.assertEqual(r["wave"], "1150")
            self.assertIn(r["sports"], analyze.CORE_SPORTS)
            meta = self.by_id[r["variant_id"]]
            self.assertEqual(r["sports"], meta["sports"])
            self.assertEqual(int(r["global_cumulative_index"]),
                             meta["global_cumulative_index"])
            self.assertEqual(int(r["sport_cumulative_index"]),
                             meta["sport_cumulative_index"])
            self.assertEqual(r["verdict"], meta["verdict"])
            for fld in ("hit_rate", "mean_mid", "mean_ask",
                        "calibration_hit_minus_mid", "brier_mid",
                        "roi_ask_fee", "se_game", "se_date", "se_used",
                        "t_cal", "t_roi", "pair_expected_misses",
                        "pair_r", "pair_r_se"):
                if r[fld] != "":
                    self.assertTrue(math.isfinite(float(r[fld])),
                                    msg=(r["rule_name"], fld))
        for vid in seen_splits:
            self.assertEqual(seen_splits[vid],
                             {"train", "test", "holdout"})

    def test_key_leg_variant_results_and_reconstruction(self):
        nba = self.by_name["cla814_nba_protected_star_floor_ge90"]["by_split"]
        self.assertEqual(nba["train"]["posted"], 0)
        self.assertEqual(nba["test"]["posted"], 0)
        ho = nba["holdout"]
        self.assertEqual((ho["posted"], ho["games"], ho["dates"]),
                         (1047, 109, 17))
        self.assertAlmostEqual(ho["hit_rate"], 0.911175, places=6)
        self.assertAlmostEqual(ho["mean_mid"], 0.907994, places=6)
        self.assertAlmostEqual(ho["calibration"], 0.003181, places=6)
        self.assertAlmostEqual(ho["brier_mid"], 0.081482, places=6)
        self.assertAlmostEqual(ho["roi_ask_fee"], -0.014972, places=6)
        self.assertAlmostEqual(ho["t_cal"], 0.317589, places=5)

        nfl = self.by_name["cla814_nfl_protected_star_floor_ge92"]["by_split"]
        self.assertEqual(nfl["train"]["posted"], 2)
        te = nfl["test"]
        self.assertEqual((te["posted"], te["games"], te["dates"]),
                         (58, 36, 21))
        self.assertAlmostEqual(te["hit_rate"], 0.965517, places=6)
        self.assertAlmostEqual(te["calibration"], 0.044310, places=6)
        self.assertAlmostEqual(te["brier_mid"], 0.035832, places=6)
        self.assertAlmostEqual(te["roi_ask_fee"], 0.034753, places=6)
        self.assertAlmostEqual(te["t_cal"], 1.842476, places=5)
        self.assertEqual(
            self.by_name["cla814_nfl_protected_star_floor_ge92"]["verdict"],
            "UNTESTABLE (train sample below floor)")

        ncaab_item = self.by_name["cla814_ncaab_tail_game_boosters_ge90"]
        self.assertEqual(ncaab_item["verdict"],
                         "KILL (fails train calibration)")
        ntr = ncaab_item["by_split"]["train"]
        self.assertEqual((ntr["posted"], ntr["games"], ntr["dates"]),
                         (104, 100, 34))
        self.assertAlmostEqual(ntr["hit_rate"], 0.778846, places=6)
        self.assertAlmostEqual(ntr["mean_mid"], 0.767452, places=6)
        self.assertAlmostEqual(ntr["calibration"], 0.011394, places=6)
        self.assertAlmostEqual(ntr["brier_mid"], 0.155751, places=6)
        self.assertAlmostEqual(ntr["roi_ask_fee"], -0.157296, places=6)
        self.assertAlmostEqual(ntr["t_cal"], 0.305637, places=5)

        ncaaf_item = self.by_name["cla814_ncaaf_tail_total_booster_ge90"]
        self.assertEqual(ncaaf_item["verdict"],
                         "NO NOMINATION (holdout empty)")
        tr = ncaaf_item["by_split"]["train"]
        self.assertEqual((tr["posted"], tr["games"], tr["dates"]),
                         (123, 116, 12))
        self.assertAlmostEqual(tr["hit_rate"], 0.894309, places=6)
        self.assertAlmostEqual(tr["mean_mid"], 0.848984, places=6)
        self.assertAlmostEqual(tr["calibration"], 0.045325, places=6)
        self.assertAlmostEqual(tr["t_cal"], 2.207792, places=5)
        self.assertEqual(ncaaf_item["by_split"]["holdout"]["posted"], 0)
        ncaaf_all = self.by_name["cla814_ncaaf_tail_game_boosters_ge90"]
        self.assertEqual(ncaaf_all["verdict"],
                         "NO NOMINATION (holdout empty)")
        self.assertAlmostEqual(
            ncaaf_all["by_split"]["train"]["t_cal"], 2.500748, places=5)

        # Recompute one rule directly from retained rows and match the ledger.
        sr = [r for r in self.rows if r["sport"] == "NCAAB"
              and analyze.rows_for_split([r], "train")
              and r["ask"] >= 0.90 - 1e-9
              and r["leg_type"] in ("game_total", "game_team")
              and r["stat_family"] in ("Total", "Spread")]
        re = analyze.leg_stats(sr)
        row = next(r for r in self.ledger
                   if r["rule_name"] ==
                   "cla814_ncaab_tail_game_boosters_ge90"
                   and r["split"] == "train")
        self.assertEqual(re["posted"], int(row["posted"]))
        self.assertAlmostEqual(re["calibration"],
                               float(row["calibration_hit_minus_mid"]),
                               places=6)
        self.assertAlmostEqual(re["brier_mid"],
                               float(row["brier_mid"]), places=6)

    def test_pair_diagnostics_and_slip_proxy_results(self):
        pair = self.by_name[
            "cla814_nba_pair_player_vs_booster_same_game"]
        ph = pair["by_split"]["holdout"]
        self.assertEqual((ph["posted"], ph["games"], ph["dates"]),
                         (3042, 109, 17))
        self.assertAlmostEqual(ph["joint_misses"], 18.0, places=6)
        self.assertAlmostEqual(ph["expected_misses"], 17.166125, places=5)
        self.assertAlmostEqual(ph["pair_r"], 1.048577, places=6)
        self.assertAlmostEqual(ph["pair_r_se"], 0.379999, places=6)
        self.assertEqual(pair["pair_label"], "CONSISTENT WITH INDEPENDENCE")

        ncaab_pair = self.by_name[
            "cla814_ncaab_pair_total_vs_spread_same_game"]
        ptest = ncaab_pair["by_split"]["test"]
        self.assertEqual((ptest["posted"], ptest["games"], ptest["dates"]),
                         (2450, 1035, 28))
        self.assertAlmostEqual(ptest["pair_r"], 0.978833, places=6)
        self.assertAlmostEqual(ptest["pair_r_se"], 0.207939, places=6)
        pho = ncaab_pair["by_split"]["holdout"]
        self.assertEqual((pho["posted"], pho["games"], pho["dates"]),
                         (1604, 702, 19))
        self.assertAlmostEqual(pho["pair_r"], 1.013253, places=6)
        self.assertEqual(ncaab_pair["pair_label"],
                         "CONSISTENT WITH INDEPENDENCE")

        ncaaf_pair = self.by_name[
            "cla814_ncaaf_pair_total_vs_spread_cross_game"]
        ftr = ncaaf_pair["by_split"]["test"]
        self.assertEqual((ftr["posted"], ftr["games"], ftr["dates"]),
                         (1497, 917, 38))
        self.assertAlmostEqual(ftr["pair_r"], 0.853821, places=6)
        self.assertAlmostEqual(ftr["pair_r_se"], 0.200613, places=6)
        self.assertEqual(ncaaf_pair["pair_label"], "INCONCLUSIVE")
        self.assertEqual(
            self.by_name["cla814_nfl_pair_total_vs_spread_same_game"]
            ["pair_label"], "UNTESTABLE (pair sample below floor)")

        nba_slip = self.by_name["cla814_nba_dabble16_proxy"]["by_split"]
        self.assertEqual(nba_slip["test"]["posted"], 16)
        self.assertAlmostEqual(nba_slip["test"]["hit_rate"], 0.25,
                               places=6)
        self.assertAlmostEqual(nba_slip["test"]["mean_mid"], 0.373135,
                               places=6)
        self.assertAlmostEqual(nba_slip["test"]["brier_mid"], 0.202483,
                               places=6)
        self.assertEqual(nba_slip["holdout"]["posted"], 11)
        self.assertAlmostEqual(nba_slip["holdout"]["hit_rate"], 0.363636,
                               places=6)
        ncaab_slip = self.by_name["cla814_ncaab_dabble16_proxy"]["by_split"]
        self.assertAlmostEqual(ncaab_slip["train"]["calibration"],
                               0.116644, places=6)
        self.assertAlmostEqual(ncaab_slip["holdout"]["calibration"],
                               -0.153450, places=6)
        self.assertEqual(
            self.by_name["cla814_mlb_dabble16_proxy"]["verdict"],
            "diagnostic only")

        mult = self.summary["multiplier_diagnostics"]
        self.assertEqual(mult["required_legs_by_avg_ask"]["0.90"],
                         {"100": 44, "250": 53, "500": 59, "1000": 66})
        self.assertAlmostEqual(
            mult["max_gross_multiple_at_35_legs"]["0.92"],
            18.5108, places=4)
        self.assertAlmostEqual(
            mult["avg_ask_ceiling_for_n_legs"]["30"]["1000"],
            0.794328, places=6)
        ex = mult["worked_examples"]["kalshi_100x_mix"]
        self.assertEqual(ex["legs"], 35)
        self.assertAlmostEqual(ex["gross_multiple"], 116.2713, places=4)
        self.assertAlmostEqual(ex["net_multiple_fee_on_profit"], 108.2023,
                               places=4)
        self.assertAlmostEqual(ex["joint_hit_independence"], 0.00525281,
                               places=8)
        self.assertEqual(ex["stake_usd"], 5.0)
        self.assertAlmostEqual(ex["gross_payout_usd"], 581.36, places=2)
        dab = mult["dabble16_worked_examples"]
        self.assertAlmostEqual(dab["independent_p16"], 0.185302018885,
                               places=12)
        self.assertAlmostEqual(dab["three_opposed_R030"],
                               0.181451251065, places=12)

    def test_report_first_line_and_required_content(self):
        expected_files = {"analyze.py", "test_analyze.py", "report.md",
                          "variant_ledger.csv"}
        self.assertEqual({p.name for p in HERE.iterdir()}, expected_files)
        for name in expected_files:
            raw = (HERE / name).read_bytes()
            self.assertNotIn(b"\r", raw, msg=name)
        text = (HERE / "report.md").read_text(encoding="utf-8")
        self.assertEqual(
            text.splitlines()[0],
            "historical results can only KILL an idea or NOMINATE it for a "
            "forward paper test. Nothing goes live without Blaine's approval.")
        needles = (
            "NO NOMINATION", "CLA-814", "CLA-782", analyze.SHA, "50,022",
            "13,615", "5,910", "2,203", "17,478", "10,816", "4,239", "4,299",
            "V4240-V4299", "Protected Picks", "*PROT", "Dabble",
            "exactly 16", "auto cash-out", "$50", "$25", "100x", "250x",
            "500x", "1000x", "t ≥ 3", "worked example", "schema",
            "promotion", "calibration", "Brier", "independence", "pair",
        )
        for needle in needles:
            self.assertIn(needle, text, msg=needle)


if __name__ == "__main__":
    unittest.main()
