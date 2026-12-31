#!/usr/bin/env python3
"""Deterministic tests for CLA-834 failure-mode / post-mortem prototype."""
from __future__ import annotations

import ast
import copy
import datetime as dt
import math
import unittest
from pathlib import Path

import analyze as a


class Cla834Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.meta = a.load_dataset()
        cls.base = [r for r in cls.rows if a.base_all(r)]
        cls.sel = a.select_fix(cls.rows)
        cls.ledger = a.ledger_rows(cls.rows, cls.sel)

    def test_dataset_hash_filters_and_sport_isolation(self):
        self.assertEqual(self.meta["sha256"], a.EXPECTED_SHA256)
        self.assertEqual(self.meta["raw_rows"], 50022)
        self.assertEqual(self.meta["kept_rows"], 50022)
        self.assertEqual(self.meta["total_excluded"], 0)
        self.assertEqual(set(r["sport"] for r in self.rows), {"NBA", "NFL", "NHL", "NCAAB", "NCAAF"})
        self.assertEqual(sum(r["sport"] == "MLB" for r in self.rows), 0)
        for r in self.rows:
            self.assertIn(r["sport"], a.CORE_SPORTS)
            self.assertLessEqual(r["date"], "2026-12-26")
            self.assertTrue(r["kalshi_ticker"].startswith(a.TICKER_PREFIX[r["sport"]]))
            self.assertTrue(0.85 <= r["ask"] <= 0.95)
            self.assertEqual(r["prot_tag_status"], "TAG_UNVERIFIED")

    def test_split_boundaries(self):
        self.assertEqual(a.split_of("2026-09-30"), "train")
        self.assertEqual(a.split_of("2026-10-01"), "test")
        self.assertEqual(a.split_of("2026-11-30"), "test")
        self.assertEqual(a.split_of("2026-12-01"), "holdout")
        self.assertEqual(a.split_of("2026-12-26"), "holdout")
        self.assertEqual(a.split_of("2026-12-27"), "holdout")

    def test_baseline_count_and_math(self):
        self.assertEqual(len(self.base), 42864)
        s = a.summarize(self.base)
        self.assertEqual(s["n"], 42864)
        self.assertLess(s["gap"], 0)
        self.assertLess(s["profit"], 0)
        self.assertGreater(s["hit"], 0.85)
        self.assertGreater(s["se_profit_max"], 0)
        # fee/profit on one row
        r = self.base[0]
        fee = 0.07 * r["ask"] * (1 - r["ask"])
        self.assertAlmostEqual(r["fee"], fee)
        self.assertAlmostEqual(r["profit"], r["outcome_hit"] - r["ask"] - fee)
        self.assertAlmostEqual(r["brier_mid"], (r["outcome_hit"] - r["mid"]) ** 2)

    def test_variant_predicates_are_subsets_of_base(self):
        for vid in a.VARIANT_BY_ID:
            for r in self.rows[:2000]:
                if a.passes_variant(r, vid):
                    self.assertTrue(a.base_all(r), (vid, r))
        # explicit filter checks on synthetic-like rows from data
        py = next(r for r in self.rows if r["leg_type"] == "player_yes")
        pn = next(r for r in self.rows if r["leg_type"] == "player_no")
        game = next(r for r in self.rows if r["is_game_line"])
        self.assertFalse(a.passes_variant(py, "VETO_PLAYER_YES"))
        self.assertTrue(a.passes_variant(pn, "VETO_PLAYER_YES"))
        self.assertFalse(a.passes_variant(pn, "VETO_PLAYER_NO"))
        self.assertTrue(a.passes_variant(game, "FIX_GAME_CORE") or not a.base_all(game) or game["qb"] < 15 or game["ask"] < 0.90 or game["spread"] > 0.03)
        for vid in ("FLOOR90", "FLOOR93", "FLOOR95", "SPREAD02", "SPREAD03", "QUOTE15", "QUOTE30"):
            self.assertTrue(any(a.passes_variant(r, vid) for r in self.rows), vid)

    def test_training_selection_and_fallbacks(self):
        self.assertEqual(self.sel["NBA"]["variant"], "VETO_PLAYER_YES")
        self.assertTrue(self.sel["NBA"]["fallback"])
        self.assertEqual(self.sel["NHL"]["variant"], "VETO_PLAYER_YES")
        self.assertTrue(self.sel["NHL"]["fallback"])
        self.assertEqual(self.sel["MLB"]["variant"], "VETO_PLAYER_YES")
        self.assertTrue(self.sel["MLB"]["fallback"])
        self.assertEqual(self.sel["NFL"]["variant"], "FIX_FLOOR93_TIGHT")
        self.assertFalse(self.sel["NFL"]["fallback"])
        self.assertEqual(self.sel["NCAAB"]["variant"], "FLOOR95")
        self.assertEqual(self.sel["NCAAF"]["variant"], "FLOOR93")
        self.assertEqual(self.sel["NCAAB"]["min_train_n"], 86)
        self.assertEqual(self.sel["NFL"]["min_train_n"], 30)
        # selection must not move if holdout outcomes are changed
        altered = copy.deepcopy(self.rows)
        for r in altered:
            if r["split"] == "holdout":
                r["outcome_hit"] = 1 - r["outcome_hit"]
        self.assertEqual(a.select_fix(altered), self.sel)

    def test_counterfactual_two_sided_math(self):
        base = [{"row_uid": i, "outcome_hit": h} for i, h in enumerate((1, 1, 0, 0), 1)]
        variant = [base[0], base[2]]  # keeps one winner, one miss; rejects one winner, one miss
        cf = a.counterfactual(base, variant)
        self.assertEqual(cf["base_n"], 4)
        self.assertEqual(cf["variant_n"], 2)
        self.assertEqual(cf["misses_removed"], 1)
        self.assertEqual(cf["winners_lost"], 1)
        self.assertEqual(cf["net_hits"], 0)
        self.assertAlmostEqual(cf["hit_delta"], 0.0)
        variant2 = [base[0]]  # keeps one winner, removes one winner and two misses
        cf2 = a.counterfactual(base, variant2)
        self.assertEqual((cf2["misses_removed"], cf2["winners_lost"], cf2["net_hits"]), (2, 1, 1))
        self.assertAlmostEqual(cf2["hit_delta"], 1.0 - 0.5)

    def test_ledger_counterfactuals_are_consistent(self):
        self.assertEqual(len(self.ledger), 16 * 6)
        self.assertEqual(len({r["variant"] for r in self.ledger}), 16)
        for sport in a.CORE_SPORTS:
            sub = [r for r in self.ledger if r["sport"] == sport]
            self.assertEqual(len(sub), 16)
            self.assertEqual(sum(int(r["selected"]) for r in sub), 1)
        self.assertNotIn("ALL", {r["sport"] for r in self.ledger})
        by_sport_split = {}
        for sport in a.CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                by_sport_split[(sport, split)] = [
                    r for r in self.base if r["sport"] == sport and r["split"] == split
                ]
        for rec in self.ledger:
            for split in ("train", "test", "holdout"):
                base = by_sport_split[(rec["sport"], split)]
                var = [r for r in base if a.passes_variant(r, rec["variant"])]
                var_uids = {r["row_uid"] for r in var}
                removed = [r for r in base if r["row_uid"] not in var_uids]
                self.assertEqual(int(rec[f"{split}_n"]), len(var))
                self.assertEqual(int(rec[f"{split}_misses_removed"]), sum(1 for r in removed if r["outcome_hit"] == 0))
                self.assertEqual(int(rec[f"{split}_winners_lost"]), sum(1 for r in removed if r["outcome_hit"] == 1))
                self.assertEqual(int(rec[f"{split}_net_hits"]), int(rec[f"{split}_misses_removed"]) - int(rec[f"{split}_winners_lost"]))
        # Selected training hit-rate deltas are positive
        for sport in ("NFL", "NCAAB", "NCAAF"):
            rec = next(r for r in self.ledger if r["sport"] == sport and int(r["selected"]) == 1)
            self.assertGreater(float(rec["train_hit_delta"]), 0)

    def test_classes_and_haircuts_are_per_sport_train_only(self):
        self.assertEqual(a.class_of(next(r for r in self.base if r["sport"] == "NCAAB")), "NCAAB")
        self.assertEqual(a.class_of(next(r for r in self.base if r["leg_type"] == "player_yes" and r["sport"] != "NCAAB")), "PROT_YES_SUB96_PROXY")
        self.assertEqual(a.class_of(next(r for r in self.base if r["leg_type"] == "player_no")), "PLAYER_NO_CEIL")
        self.assertEqual(a.class_of(next(r for r in self.base if r["is_game_line"] and r["side"] == "yes" and r["sport"] != "NCAAB")), "GAME_YES")
        h = a.fit_class_haircuts(self.rows)
        self.assertEqual(h["NBA"], {})
        self.assertEqual(h["NHL"], {})
        self.assertEqual(h["MLB"], {})
        nfl = h["NFL"]["PLAYER_NO_CEIL"]
        nfl_rows = [r for r in self.rows if r["sport"] == "NFL" and r["split"] == "train" and a.base_all(r) and a.class_of(r) == "PLAYER_NO_CEIL"]
        self.assertEqual(nfl["n"], len(nfl_rows))
        self.assertAlmostEqual(nfl["h"], sum(r["outcome_hit"] - r["ask"] for r in nfl_rows) / (len(nfl_rows) + 50))
        ncaab = h["NCAAB"]["NCAAB"]
        nc_rows = [r for r in self.rows if r["sport"] == "NCAAB" and r["split"] == "train" and a.base_all(r)]
        self.assertEqual(ncaab["n"], len(nc_rows))
        self.assertAlmostEqual(ncaab["h"], sum(r["outcome_hit"] - r["ask"] for r in nc_rows) / (len(nc_rows) + 50))
        # Fitting on one sport's rows cannot create entries for another sport
        isolated = a.fit_class_haircuts([r for r in self.rows if r["sport"] == "NFL"])
        self.assertEqual(set(isolated), set(a.CORE_SPORTS))
        self.assertEqual(isolated["NCAAB"], {})
        self.assertEqual(isolated["NBA"], {})

    def test_calibrated_prob_and_calibration_eval(self):
        self.assertAlmostEqual(a.calibrated_prob(0.95, -0.02), 0.93)
        self.assertEqual(a.calibrated_prob(0.95, 0.10), 0.995)
        self.assertEqual(a.calibrated_prob(0.20, -0.50), 0.01)
        h = a.fit_class_haircuts(self.rows)
        ce = a.calibration_eval(self.rows, h)
        self.assertEqual(len(ce), 18)
        nba_test = next(x for x in ce if x["sport"] == "NBA" and x["split"] == "test")
        self.assertAlmostEqual(nba_test["brier_cal"], nba_test["brier_ask"])
        self.assertAlmostEqual(nba_test["delta_brier"], 0.0)
        nfl_test = next(x for x in ce if x["sport"] == "NFL" and x["split"] == "test")
        self.assertEqual(nfl_test["n"], len([r for r in self.base if r["sport"] == "NFL" and r["split"] == "test"]))
        self.assertAlmostEqual(nfl_test["delta_brier"], nfl_test["brier_cal"] - nfl_test["brier_ask"])

    def test_prot_proxy_ask_bands(self):
        bands = a.prot_proxy_bands(self.rows)
        self.assertTrue(bands)
        for rec in bands:
            sub = [r for r in self.base if r["sport"] == rec["sport"] and r["split"] == rec["split"] and r["is_player_yes"]]
            self.assertLessEqual(rec["ask"], 0.95)
            self.assertEqual(rec["sport"] in a.CORE_SPORTS, True)
        # Total player_yes test/holdout rows equals sum of band n
        for sport in a.CORE_SPORTS:
            for split in ("test", "holdout"):
                total = sum(rec["n"] for rec in bands if rec["sport"] == sport and rec["split"] == split)
                expected = len([r for r in self.base if r["sport"] == sport and r["split"] == split and r["is_player_yes"]])
                self.assertEqual(total, expected, (sport, split))

    def test_fill_efficiency_thresholds(self):
        res = a.fill_efficiency(1.0, [0.97] * 10)
        self.assertAlmostEqual(res["ask_joint"], 0.97 ** 10)
        self.assertAlmostEqual(res["eff"], 0.97 ** 10)
        self.assertEqual(res["flags"], ["EFF_WARN"])
        self.assertAlmostEqual(res["ev_ask_bound"], 0.97 ** 10 - 1)
        block = a.fill_efficiency(0.5, [0.97] * 10)
        self.assertEqual(block["flags"], ["EFF_BLOCK"])
        self.assertAlmostEqual(block["eff"], 0.5 * 0.97 ** 10)
        fine = a.fill_efficiency(2.0, [0.97] * 10)
        self.assertEqual(fine["flags"], [])
        empty = a.fill_efficiency(1.0, [])
        self.assertEqual(empty["ask_joint"], 1.0)

    def test_dominated_rungs(self):
        rungs = [
            {"tag": "W_100X", "legs": 11, "fill_multiple": 100.0},
            {"tag": "W_250X", "legs": 13, "fill_multiple": 250.0},
            {"tag": "W_500X", "legs": 15, "fill_multiple": 148.0},
        ]
        dom = a.dominated_rungs(rungs)
        self.assertEqual(dom, [{"tag": "W_500X", "by": "W_250X"}])

    def test_wave_ceiling_and_spof(self):
        shared = [{"ticker": f"T{i}", "ask": 0.97} for i in range(10)]
        weak = {"ticker": "GOBERT", "ask": 0.66}
        rungs = []
        for tag, mult in (("W_100X", 100.0), ("W_250X", 250.0), ("W_500X", 148.0)):
            rungs.append({"tag": tag, "stake_usd": 5.0, "fill_multiple": mult, "legs": shared + [weak]})
        w = a.wave_features(rungs)
        self.assertEqual(w["unique_legs"], 11)
        self.assertEqual(w["legs_on_all"], 11)
        self.assertAlmostEqual(w["wave_ceiling_ask"], (0.97 ** 10) * 0.66)
        self.assertEqual(len(w["single_points_of_failure"]), 1)
        self.assertEqual(w["single_points_of_failure"][0]["leg"], "GOBERT")
        self.assertAlmostEqual(w["single_points_of_failure"][0]["usd_killed"], 15.0)
        self.assertEqual(w["dominated_rungs"], [{"tag": "W_100X", "by": "W_250X"}, {"tag": "W_500X", "by": "W_250X"}])

    def test_start_guard_and_parse_ts(self):
        r1 = a.start_guard("2026-12-28T20:40:00Z", "2026-12-28T12:35:00-08:00")
        self.assertEqual((r1["lead_min"], r1["flag"], r1["veto"]), (5, "START_GUARD", False))
        r2 = a.start_guard("2026-12-28T20:30:00Z", "2026-12-28T12:35:36-08:00")
        self.assertEqual((r2["lead_min"], r2["flag"], r2["veto"]), (-6, "STARTED_BEFORE_FILL", True))
        r3 = a.start_guard("2026-12-28T20:50:00Z", "2026-12-28T12:35:00-08:00")
        self.assertEqual((r3["lead_min"], r3["flag"], r3["veto"]), (15, None, False))
        naive = a.parse_ts("2026-12-28T12:21:00")
        self.assertEqual(naive.utcoffset(), dt.timedelta(hours=-8))
        self.assertEqual(naive.astimezone(dt.timezone.utc).hour, 20)

    def test_held_ticket_won_label_fix(self):
        self.assertFalse(a.held_ticket_won([]))
        self.assertTrue(a.held_ticket_won([True] * 10))
        self.assertFalse(a.held_ticket_won([True] * 44 + [False]))
        self.assertFalse(a.held_ticket_won([True] * 49 + [False]))

    def test_dabble_lint(self):
        legs = [{"sport": "NBA", "game": f"G{i}", "ticker": f"K{i}", "leg_type": "game_total"} for i in range(16)]
        self.assertEqual(a.lint_dabble_slip(legs), [])
        self.assertIn("LEG_COUNT_15_NOT_16", a.lint_dabble_slip(legs[:15]))
        bad = legs[:]
        bad[0] = {"sport": "NCAAB", "game": "G0", "ticker": "N0", "leg_type": "game_total"}
        bad[1] = {"sport": "NBA", "game": "G0", "ticker": "N1", "leg_type": "game_total"}
        bad[2] = {"sport": "NBA", "game": "G0", "ticker": "N2", "leg_type": "game_total"}
        errors = a.lint_dabble_slip(bad[:16], game_cap=2)
        self.assertIn("NCAAB_LEG:N0", errors)
        self.assertIn("GAME_CAP:G0:3", errors)
        noncore = [{"sport": "SOC", "game": "G0", "ticker": "S0", "leg_type": "game_total"}] + legs[1:]
        self.assertTrue(any(e.startswith("NON_CORE_SPORT") for e in a.lint_dabble_slip(noncore)))
        no = legs[:]
        no[0] = {"sport": "NBA", "game": "G0", "ticker": "P0", "leg_type": "player_no"}
        self.assertTrue(any(e.startswith("PLAYER_NO_CEIL_WARN") for e in a.lint_dabble_slip(no)))

    def test_report_content_and_first_line(self):
        report = a.build_report(self.rows, self.meta, self.sel, self.ledger)
        self.assertTrue(report.startswith(
            "Historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.\n"))
        for phrase in (
            "CLA-834", "50,022", "0 excluded", "42,864", "No promotion", "No finite", "t>=3",
            "misses_removed", "winners_lost", "net_hits", "hit delta",
            "PROT_YES_SUB96_PROXY", "EFF_BLOCK", "EFF_WARN", "W_500X", "START_GUARD",
            "STARTED_BEFORE_FILL", "held_ticket_won", "cla834.leg.v1",
            "cla834.ticket.v1", "cla834.wave.v1", "Risks", "Recommended next tests",
            "75%+", "near-perfect", "No real out-of-sample edge", "nothing goes live",
        ):
            self.assertIn(phrase.lower() if phrase not in ("EFF_BLOCK", "EFF_WARN", "START_GUARD", "STARTED_BEFORE_FILL", "PROT_YES_SUB96_PROXY") else phrase,
                          report if phrase in ("EFF_BLOCK", "EFF_WARN", "START_GUARD", "STARTED_BEFORE_FILL", "PROT_YES_SUB96_PROXY") else report.lower(), phrase)
        self.assertIn("Risks", report)
        self.assertIn("Recommended next tests", report)

    def test_no_live_path_no_forbidden_imports(self):
        self.assertEqual(a.PROMOTION_STATUS, "NONE")
        self.assertIs(a.LIVE_PLACEMENT_PATH, False)
        src = Path(a.__file__).read_text(encoding="utf-8")
        tree = ast.parse(src)
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(x.name.split(".")[0] for x in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".")[0])
        self.assertTrue(imports.issubset({"__future__", "csv", "datetime", "gzip", "hashlib", "math", "collections", "pathlib", "typing"}), imports)
        for bad in ("sqlite3", "socket", "urllib", "requests", "master.db", "pm.db", "snapshots.db", "odds_hist", "8787",
                    "place_order", "submit_order", "execute_order", "create_order"):
            self.assertNotIn(bad, src)
        self.assertNotIn("import subprocess", src)
        self.assertNotIn("from subprocess", src)

    def test_cluster_se_and_summary(self):
        rows = [r for r in self.base if r["sport"] == "NFL" and r["split"] == "test"]
        s = a.summarize(rows)
        self.assertGreater(s["se_profit_max"], 0)
        self.assertAlmostEqual(s["se_hit_max"], max(s["se_hit_game"], s["se_hit_date"]))
        self.assertEqual(s["se_profit_max"], max(s["se_profit_game"], s["se_profit_date"]))
        one = a.cluster_se(rows[:1], lambda r: r["outcome_hit"], lambda r: r["game"])
        self.assertEqual(one, 0.0)

    def test_analysis_does_not_pool_sports(self):
        nba = [r for r in self.base if r["sport"] == "NBA"]
        nfl = [r for r in self.base if r["sport"] == "NFL"]
        self.assertNotEqual(a.summarize(nba)["hit"], a.summarize(nfl)["hit"])
        self.assertTrue(all(r["sport"] == "NBA" for r in nba))
        self.assertTrue(all(r["sport"] == "NFL" for r in nfl))

    def test_ledger_fields_and_selected_rows(self):
        rec = self.ledger[0]
        for split in ("train", "test", "holdout"):
            for key in ("n", "hit", "ask", "gap", "brier", "profit", "se_max", "t_profit",
                        "misses_removed", "winners_lost", "net_hits", "hit_delta"):
                self.assertIn(f"{split}_{key}", rec)
        selected = {(r["sport"], r["variant"]) for r in self.ledger if int(r["selected"]) == 1}
        self.assertEqual(selected, {(s, self.sel[s]["variant"]) for s in a.CORE_SPORTS})


if __name__ == "__main__":
    unittest.main()
