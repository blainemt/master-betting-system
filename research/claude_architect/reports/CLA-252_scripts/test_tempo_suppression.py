#!/usr/bin/env python3
"""Unit tests for tempo_suppression.py (CLA-252).

STATUS: NOT EXECUTED in the research runner (Python is refused there).
Every `expected_*.jsonl` file under tests/ was produced by the jq stage programs,
which did run. These tests assert that the Python port reproduces them.

    cd research/claude_architect/reports/CLA-252_scripts
    python3 -m unittest test_tempo_suppression -v
"""
import copy
import json
import os
import unittest

import tempo_suppression as ts

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
TOL = 2e-6   # jq and Python stop the Gauss-Seidel solve at 1e-9; shadow rows are rounded to 1e-6


def jl(name):
    with open(os.path.join(T, name)) as fh:
        return [json.loads(x) for x in fh if x.strip()]


class Close(unittest.TestCase):
    def assertClose(self, got, exp, path="$"):
        if isinstance(exp, bool) or exp is None or isinstance(exp, str):
            self.assertEqual(got, exp, path)
        elif isinstance(exp, (int, float)):
            self.assertIsNotNone(got, path)
            self.assertFalse(isinstance(got, bool), path)
            self.assertAlmostEqual(float(got), float(exp), delta=TOL, msg=path)
        elif isinstance(exp, list):
            self.assertEqual(len(got), len(exp), path)
            for i, (g, e) in enumerate(zip(got, exp)):
                self.assertClose(g, e, "%s[%d]" % (path, i))
        elif isinstance(exp, dict):
            self.assertEqual(sorted(got.keys()), sorted(exp.keys()), path)
            for k in exp:
                self.assertClose(got[k], exp[k], path + "." + k)
        else:
            self.fail("unexpected type at " + path)


class StageA(Close):
    def setUp(self):
        with open(os.path.join(T, "fixture_summary.json")) as fh:
            self.summary = json.load(fh)

    def test_parity_with_jq(self):
        self.assertClose(ts.extract_game(self.summary), jl("expected_stage_a.jsonl")[0])

    def test_hand_derived_possessions(self):
        # Home: 0-20 s, 47-70 s, 80-120 s count (83 s over 3); 1232-1320 s is 88 s and is not timed.
        # Away: 20-45, 70-80 (begun by a steal), 123-150, 1200-1230 (92 s over 4).
        row = ts.extract_game(self.summary)
        self.assertEqual(row["ah"], {"n": 4, "ls": 83, "ln": 3, "sL": 0})
        self.assertEqual(row["aa"], {"n": 4, "ls": 92, "ln": 4, "sL": 1})

    def test_steal_listed_before_turnover_is_reordered(self):
        # without the swap the steal would not open the away possession and sL would be 0
        self.assertEqual(ts.extract_game(self.summary)["aa"]["sL"], 1)

    def test_block_and_substitution_ignored(self):
        plays = [p for p in self.summary["plays"] if p["type"]["text"] not in ("Block Shot", "Substitution")]
        self.assertEqual(ts.possession_aggregates(plays), ts.possession_aggregates(self.summary["plays"]))

    def test_header_fields(self):
        row = ts.extract_game(self.summary)
        self.assertEqual(row["dayn"], 20798)          # 00:30 UTC Dec 12 is Dec 11 Eastern
        self.assertTrue(row["d1h"] and row["d1a"])
        self.assertEqual(row["ou"], 141.5)
        self.assertEqual(row["ou_open"], 143.5)       # "o143.5" parsed
        self.assertEqual(row["np"], 2)

    def test_not_final_returns_none(self):
        s = copy.deepcopy(self.summary)
        s["header"]["competitions"][0]["status"]["type"]["name"] = "STATUS_SCHEDULED"
        self.assertIsNone(ts.extract_game(s))


class StageB(Close):
    def setUp(self):
        self.games = jl("fixture_games.jsonl")
        self.expected = jl("expected_stage_b.jsonl")
        self.rows, self.state = ts.build_asof(self.games)

    def test_parity_with_jq(self):
        exp_rows = [r for r in self.expected if r["typ"] == "g"]
        exp_state = [r for r in self.expected if r["typ"] == "state"][0]
        self.assertEqual(len(self.rows), 19)
        self.assertClose(self.rows, exp_rows)
        self.assertClose(self.state, exp_state)

    def test_non_d1_game_dropped_and_missing_pbp_kept_out_of_state(self):
        ids = [r["id"] for r in self.rows]
        self.assertNotIn("fx1", ids)                   # Division I against non-Division I
        fx2 = [r for r in self.rows if r["id"] == "fx2"][0]
        self.assertFalse(fx2["ok"])                    # no play-by-play: scored, never learned from
        self.assertEqual(self.state["n_games"], 18)

    def test_first_date_has_no_history(self):
        first = [r for r in self.rows if r["dayn"] == 20798]
        self.assertEqual(len(first), 3)
        for r in first:
            self.assertEqual((r["n_h"], r["n_a"]), (0, 0))
            self.assertFalse(r["features_ok"])
            self.assertFalse(r["steal_under_flag"])
            self.assertAlmostEqual(r["sx"], 0.095, delta=1e-12)   # league default, no leak of own result

    def test_no_same_date_leak(self):
        # change every outcome on the last date; that date's features must not move
        last = max(g["dayn"] for g in self.games)
        mutated = copy.deepcopy(self.games)
        for g in mutated:
            if g["dayn"] == last and g.get("ah"):
                g["sh"] += 30
                g["ah"]["sL"] += 9
                g["ah"]["ls"] += 200
                g["bh"]["tov"] += 7
        rows2, _ = ts.build_asof(mutated)
        feats = ("n_h", "n_a", "sx", "nx", "O_h", "D_h", "O_a", "D_a", "T_h", "T_a", "exp_pace", "cx",
                 "features_ok", "steal_under_flag")
        a = {r["id"]: r for r in self.rows if r["dayn"] == last}
        b = {r["id"]: r for r in rows2 if r["dayn"] == last}
        self.assertEqual(sorted(a), sorted(b))
        for gid in a:
            for k in feats:
                self.assertEqual(a[gid][k], b[gid][k], gid + "." + k)

    def test_truncated_history_gives_same_features_as_walk_forward(self):
        # state rebuilt from games before a date must reproduce that date's walk-forward features
        day = 20802
        _, state = ts.build_asof([g for g in self.games if g["dayn"] < day])
        self.assertEqual(state["asof_dayn"], day)
        slate = [{"typ": "slate", "id": r["id"], "dt": r["dt"], "dayn": r["dayn"], "hi": r["hi"], "ai": r["ai"],
                  "hab": r["hab"], "aab": r["aab"], "neutral": r["neutral"], "ou": r["ou"],
                  "ou_open": r["ou_open"], "sp_home": r["sp_home"], "prov": None}
                 for r in self.rows if r["dayn"] == day]
        shadow = {s["event_id"]: s for s in ts.emit_shadow(state, slate)}
        for r in self.rows:
            if r["dayn"] != day:
                continue
            s = shadow[r["id"]]
            self.assertAlmostEqual(s["exp_steal_rate"], r["sx"], delta=TOL)
            self.assertAlmostEqual(s["apl_def_home"], r["D_h"], delta=TOL)
            self.assertAlmostEqual(s["tempo_eff_away"], r["T_a"], delta=TOL)
            self.assertEqual(s["n_prior_home"], r["n_h"])

    def test_shrinkage_by_hand(self):
        # one earlier game: 10 steals forced on 70 opponent possessions, league rate 0.095
        logs = [{"o": "x", "t": 70.0, "ao": 16.0, "ad": 17.0, "sf": 10, "sa": 4, "p": 72, "op": 70,
                 "tv": 12, "otv": 15, "res": 1.0, "x": 0.5}]
        f = ts.team_features(logs, 0.095, 0.08, 68.5, 1.0)
        self.assertAlmostEqual(f["stf"], (10 + 0.095 * 700) / (70 + 700), delta=1e-12)     # 0.099351
        self.assertAlmostEqual(f["sta"], (4 + 0.095 * 700) / (72 + 700), delta=1e-12)
        self.assertAlmostEqual(f["nstf"], (5 + 0.08 * 700) / 770.0, delta=1e-12)
        self.assertAlmostEqual(f["c"], 0.5 / (0.25 + 20), delta=1e-12)
        self.assertAlmostEqual(f["sch"], 70.0 - 69.5, delta=1e-12)

    def test_no_history_team_gets_league_rates(self):
        f = ts.team_features(None, 0.095, 0.08, 68.5, 0.0)
        self.assertEqual((f["n"], f["stf"], f["sta"], f["c"]), (0, 0.095, 0.095, 0))


class StageC(Close):
    def setUp(self):
        self.state = [r for r in jl("expected_stage_b.jsonl") if r["typ"] == "state"][0]
        rows = jl("fixture_slate.jsonl")
        self.cfg = {}
        for r in rows:
            if r["typ"] == "cfg":
                self.cfg.update({k: v for k, v in r.items() if k != "typ"})
        self.slate = [r for r in rows if r["typ"] == "slate"]
        self.legs = [r for r in rows if r["typ"] == "leg"]
        self.out = ts.emit_shadow(self.state, self.slate, self.legs, self.cfg)
        self.by = {r["event_id"]: r for r in self.out}

    def test_parity_with_jq(self):
        self.assertClose(self.out, jl("expected_shadow.jsonl"))

    def test_window_bounds(self):
        legs = {l["ticker"]: l for l in self.by["s1"]["legs"]}
        self.assertTrue(self.by["s1"]["steal_under_flag"])
        self.assertTrue(legs["FX-S1-131"]["would_veto"])      # exactly 15 below: inside
        self.assertTrue(legs["FX-S1-126"]["would_veto"])      # 20 below
        self.assertFalse(legs["FX-S1-121"]["in_scope"])       # exactly 25 below: outside
        self.assertFalse(legs["FX-S1-166"]["in_scope"])       # NO side is never vetoed
        self.assertEqual(self.by["s1"]["veto_window"],
                         {"market": "KXNCAAMBTOTAL", "side": "yes", "thr_min_excl": 121.5, "thr_max_incl": 131.5})

    def test_unflagged_game_never_vetoes(self):
        leg = self.by["s2"]["legs"][0]
        self.assertTrue(leg["in_scope"])
        self.assertFalse(leg["would_veto"])
        self.assertIsNone(self.by["s2"]["veto_window"])
        self.assertEqual(leg["p_shadow"], leg["mid"])

    def test_haircut_is_on_the_mid_and_shadow_only(self):
        leg = [l for l in self.by["s1"]["legs"] if l["ticker"] == "FX-S1-126"][0]
        self.assertAlmostEqual(leg["mid"], 0.915, delta=1e-9)
        self.assertAlmostEqual(leg["p_shadow"], 0.915 - 0.033, delta=1e-9)
        self.assertEqual(self.by["s1"]["action"], "shadow_only")
        self.assertEqual(self.by["s1"]["consumers"]["parlay_builder"]["p_adjust"], 0)
        self.assertEqual(self.by["s1"]["consumers"]["dabble16"], {"p_adjust": 0, "action": "none"})

    def test_one_sided_quote(self):
        leg = [l for l in self.by["s1"]["legs"] if l["ticker"] == "FX-S1-128"][0]
        self.assertIsNone(leg["mid"])
        self.assertIsNone(leg["p_shadow"])
        self.assertFalse(leg["tight_quote"])
        self.assertFalse(leg["forward_test_leg"])

    def test_single_forward_test_leg_per_game(self):
        for r in self.out:
            marked = [l for l in r["legs"] if l["forward_test_leg"]]
            self.assertLessEqual(len(marked), 1)
            for l in marked:
                self.assertTrue(l["in_scope"] and l["tight_quote"])
        self.assertEqual([l["ticker"] for l in self.by["s1"]["legs"] if l["forward_test_leg"]], ["FX-S1-126"])

    def test_unknown_team_and_unlined_game(self):
        self.assertFalse(self.by["s3"]["features_ok"])
        self.assertFalse(self.by["s3"]["steal_under_flag"])
        self.assertIn("NO_FEATURES", self.by["s3"]["consumers"]["prebet_audit"]["line"])
        self.assertIsNone(self.by["s4"]["close_total"])
        self.assertIsNone(self.by["s4"]["veto_window"])

    def test_leak_guard(self):
        s5 = self.by["s5"]                              # slate date before the state date
        self.assertEqual(s5["leak_guard"], "state_newer_than_slate")
        self.assertFalse(s5["features_ok"])
        self.assertFalse(s5["steal_under_flag"])

    def test_default_cut_is_the_frozen_value(self):
        out = ts.emit_shadow(self.state, self.slate, self.legs)       # no cfg override
        self.assertTrue(all(r["steal_cut"] == 0.10333 for r in out))
        self.assertFalse(any(r["steal_under_flag"] for r in out))     # fixture rates sit below 0.10333

    def test_replacement_is_another_game_never_a_tighter_rung(self):
        cands = [{"event_id": "s1", "ticker": "FX-S1-121", "would_veto": False, "p_shadow": 0.95},
                 {"event_id": "s2", "ticker": "FX-S2-121", "would_veto": False, "p_shadow": 0.92},
                 {"event_id": "s9", "ticker": "CAPPED", "would_veto": False, "p_shadow": 0.99, "at_exposure_cap": True}]
        pick = ts.choose_replacement("s1", cands)
        self.assertEqual(pick["ticker"], "FX-S2-121")
        self.assertIsNone(ts.choose_replacement("s1", cands[:1]))


class StageD(Close):
    def setUp(self):
        self.shadow = jl("expected_shadow.jsonl")
        self.finals = jl("fixture_finals.jsonl")

    def test_parity_with_jq(self):
        self.assertClose(ts.grade(self.shadow, self.finals), jl("expected_postmortem.jsonl"))

    def test_grades_and_tags(self):
        by = {r["event_id"]: r for r in ts.grade(self.shadow, self.finals)}
        s1 = by["s1"]                                   # final 128 against a 146.5 close
        self.assertEqual(s1["graded"]["resid_vs_close"], -18.5)
        self.assertFalse(s1["graded"]["ref_yes_m15_hit"])
        self.assertTrue(s1["graded"]["ref_yes_m20_hit"])
        legs = {l["ticker"]: l for l in s1["legs"]}
        self.assertTrue(legs["FX-S1-126"]["hit"])
        self.assertFalse(legs["FX-S1-131"]["hit"])
        self.assertEqual(legs["FX-S1-131"]["miss_tag"], "NCAAB04_FLAGGED_IN_SCOPE_MISS")
        self.assertTrue(legs["FX-S1-166"]["hit"])       # NO Over 166.5 with 128 scored
        self.assertEqual((s1["postmortem"]["vetoed"], s1["postmortem"]["vetoed_missed"]), (3, 2))

    def test_ungraded_game_stays_null(self):
        by = {r["event_id"]: r for r in ts.grade(self.shadow, self.finals)}
        self.assertFalse(by["s3"]["postmortem"]["graded"])
        self.assertIsNone(by["s3"]["graded"]["final_total"])


if __name__ == "__main__":
    unittest.main()
