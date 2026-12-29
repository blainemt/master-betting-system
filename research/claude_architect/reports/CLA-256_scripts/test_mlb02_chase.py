#!/usr/bin/env python3
"""Unit tests for mlb02_chase.py (CLA-256).

NOT EXECUTED in the authoring session (python3 was refused by the runner).
The goldens under tests/ were produced by the jq stage files, which did run:
  tests/fixture_events.jsonl    synthetic stage-A events (three dates, two pitchers, two batters)
  tests/fixture_targets.jsonl   three targets: normal, slate before as-of (must be refused), unknown pitcher
  tests/golden_state.json       stage_b_state.jq with asof 2025-04-02
  tests/golden_stage_c1.jsonl   stage_c1_batters.jq
  tests/golden_stage_c2a.jsonl  stage_c2a_aggregate.jq
Run:  python3 -m unittest test_mlb02_chase -v   (from this folder)
"""
import json
import os
import unittest

import mlb02_chase as m

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def jl(name):
    with open(os.path.join(T, name)) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def close(a, b, tol=1e-9):
    if isinstance(a, dict):
        return set(a) == set(b) and all(close(a[k], b[k], tol) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) <= tol
    return a == b


class StageA(unittest.TestCase):
    base = {"gp": "1", "dt": "2025-07-04", "ab": "3", "pn": "2", "pit": "10", "bat": "20",
            "pth": "R", "st": "L", "home": "HHH", "away": "AAA", "inn": "1", "tb": "Top",
            "s": "2", "ev": ""}

    def ev(self, **kw):
        return m.classify_pitch(dict(self.base, **kw))

    def test_chase_on_two_strike_slider(self):
        e = self.ev(pt="SL", d="swinging_strike", z="13")
        self.assertEqual((e["f"], e["k2"], e["opp"], e["ch"], e["owh"]), ("br", 1, 1, 1, 1))
        self.assertEqual((e["bt"], e["ft"]), ("AAA", "HHH"))

    def test_take_out_of_zone(self):
        e = self.ev(pt="FF", d="ball", z="11", s="0")
        self.assertEqual((e["f"], e["k2"], e["opp"], e["ch"]), ("fb", 0, 1, 0))

    def test_in_zone_swing_is_not_an_opportunity(self):
        e = self.ev(pt="CH", d="foul", z="5")
        self.assertEqual((e["opp"], e["ch"], e["sw"]), (0, 0, 1))

    def test_foul_tip_is_a_chase_but_not_a_whiff(self):
        e = self.ev(pt="CU", d="foul_tip", z="14")
        self.assertEqual((e["ch"], e["owh"]), (1, 0))

    def test_exclusions(self):
        self.assertEqual(self.ev(pt="EP", d="swinging_strike", z="13")["opp"], 0)   # position player
        self.assertEqual(self.ev(pt="FA", d="ball", z="12")["opp"], 0)
        self.assertEqual(self.ev(pt="FF", d="foul_bunt", z="13")["opp"], 0)         # bunt attempt
        self.assertEqual(self.ev(pt="PO", d="pitchout", z="12")["opp"], 0)
        e = self.ev(pt="", d="automatic_ball", z="")                                # untracked
        self.assertEqual((e["trk"], e["opp"], e["oz"]), (0, 0, 0))

    def test_raw_statcast_column_names(self):
        raw = {"game_pk": 1, "game_date": "2025-07-04 00:00:00", "at_bat_number": 3, "pitch_number": 2,
               "pitcher": 10, "batter": 20, "p_throws": "R", "stand": "L", "home_team": "HHH",
               "away_team": "AAA", "inning": 1, "inning_topbot": "Bot", "strikes": 1,
               "pitch_type": "SI", "description": "hit_into_play", "zone": 12.0, "events": "single"}
        e = m.classify_pitch(raw)
        self.assertEqual((e["dt"], e["f"], e["k2"], e["ch"], e["bt"], e["ev"]),
                         ("2025-07-04", "fb", 0, 1, "HHH", "single"))


class StageB(unittest.TestCase):
    def setUp(self):
        self.ev = jl("fixture_events.jsonl")
        with open(os.path.join(T, "golden_state.json")) as fh:
            self.gold = json.load(fh)

    def test_state_matches_jq_golden(self):
        self.assertTrue(close(m.build_state(self.ev, "2025-04-02"), self.gold))

    def test_same_day_rows_are_excluded(self):
        # the fixture has ten fastball chases dated 2025-04-02; none may enter an as-of 2025-04-02 state
        S = m.build_state(self.ev, "2025-04-02")
        self.assertEqual(S["lg"]["fbx"], [7, 2, 0])
        S2 = m.build_state(self.ev, "2025-04-03")
        self.assertEqual(S2["lg"]["fbx"], [17, 12, 0])

    def test_previous_season_half_weight(self):
        S = m.build_state(self.ev, "2025-04-02")
        self.assertEqual(S["b"]["12"]["R"]["fbx"], [3, 1, 0])      # 2 rows in 2025 + 2 rows in 2024 at 0.5

    def test_hand_values(self):
        S = m.build_state(self.ev, "2025-04-02")
        self.assertAlmostEqual(m.flat(S, 1), 6 / 13, places=12)
        self.assertAlmostEqual(m.q(S, "fbx", 1), (2 + 25 * 6 / 13) / 32, places=12)     # 0.423077
        self.assertAlmostEqual(m.q(S, "os2", 1), (1 + 25 * 6 / 13) / 27, places=12)     # 0.464387


class StageC(unittest.TestCase):
    def setUp(self):
        self.S = m.build_state(jl("fixture_events.jsonl"), "2025-04-02")
        self.targets = jl("fixture_targets.jsonl")

    def test_batter_rows_match_jq_golden(self):
        got = [r for t in self.targets for r in m.batter_rows(self.S, t)]
        gold = jl("golden_stage_c1.jsonl")
        self.assertEqual(len(got), len(gold))
        for g, w in zip(got, gold):
            self.assertTrue(close(g, w), (g, w))

    def test_shadow_rows_match_jq_golden(self):
        gold = {(g["slate_date"], g["game_pk"], g["pitcher_id"]): g for g in jl("golden_stage_c2a.jsonl")}
        for row in m.shadow_feed(self.S, self.targets):
            w = gold[(row["slate_date"], row["game_pk"], row["pitcher_id"])]
            if w.get("refused") == 1:
                self.assertEqual(row["status"], "REFUSED_ASOF")
                continue
            for k, v in w.items():
                self.assertTrue(close(row[k], v, 1e-9), (k, row[k], v))

    def test_refuses_target_before_asof(self):
        row = m.shadow_row(m.batter_rows(self.S, self.targets[1]))
        self.assertEqual(row["status"], "REFUSED_ASOF")
        self.assertNotIn("chase_x", row)

    def test_unknown_batter_gets_zero_lineup_delta(self):
        r = m.batter_rows(self.S, self.targets[0])[2]            # batter 99 has no history
        self.assertAlmostEqual(r["bonly"], r["base"], places=12)
        self.assertAlmostEqual(r["full"], r["ponly"], places=12)

    def test_unknown_pitcher_is_no_prior(self):
        row = m.shadow_row(m.batter_rows(self.S, self.targets[2]))
        self.assertEqual(row["status"], "NO_PRIOR")
        self.assertAlmostEqual(row["chase_x_rel"], 0.0, places=5)
        self.assertAlmostEqual(row["chase_base"], 0.4396, places=4)   # 0.6 q(fbx) + 0.4 q(os2)

    def test_log_only_fields(self):
        row = m.shadow_row(m.batter_rows(self.S, self.targets[0]))
        self.assertEqual((row["action"], row["tilt_logit_k"], row["tag"]), ("none", 0, None))
        self.assertEqual(row["status"], "THIN_PITCHER")              # 11 prior out-of-zone pitches


class StageD(unittest.TestCase):
    def test_asof_thirds(self):
        legs = [{"date": "2026-04-0%d" % d, "game_pk": d * 10 + i, "pitcher": i, "ch_sum": float(i)}
                for d in (1, 2) for i in range(6)]
        legs.append({"date": "2026-04-03", "game_pk": 99, "pitcher": 1, "ch_sum": 4.5})
        legs.append({"date": "2026-04-03", "game_pk": 98, "pitcher": 2, "ch_sum": 0.5})
        out = m.tag_legs_asof(legs, min_prior=12)
        self.assertTrue(all(l["tag"] == "warmup" for l in out[:12]))   # fewer than 12 earlier starts
        self.assertEqual(out[12]["cut"], [2.0, 4.0])                   # sorted prior [0,0,1,1,...,5,5]
        self.assertEqual((out[12]["tag"], out[13]["tag"]), ("hi", "lo"))

    def test_one_value_per_start(self):
        legs = [{"date": "2026-04-01", "game_pk": 1, "pitcher": 1, "ch_sum": 0.3, "rung": r} for r in (2, 3, 4)]
        legs.append({"date": "2026-04-02", "game_pk": 2, "pitcher": 1, "ch_sum": 0.1, "rung": 2})
        out = m.tag_legs_asof(legs, min_prior=1)
        self.assertEqual(out[3]["n_prior"], 1)


class StageE(unittest.TestCase):
    def test_tags(self):
        self.assertEqual(m.pm_tag(-1.645), "CHASE_SHORTFALL")
        self.assertEqual(m.pm_tag(1.7), "CHASE_SURPLUS")
        self.assertEqual(m.pm_tag(0.0), "CHASE_IN_RANGE")


class Helpers(unittest.TestCase):
    def test_round_matches_jq(self):
        self.assertEqual(m.rnd(0.123456, 1e5), 0.12346)
        self.assertEqual(m.rnd(-0.123456, 1e5), -0.12346)
        self.assertEqual(m.rnd(2.5, 1), 3.0)      # half away from zero; the built-in round gives 2
        self.assertEqual(m.rnd(-0.5, 1), -1.0)

    def test_twin_identity(self):
        # CLA-166 section 2.1: 100 swings, 120 in-zone pitches, 26.01 in-zone called strikes at r 0.867
        self.assertAlmostEqual(m.osw_hat(100, 120, 26.01), 100 - (120 - 30.0), places=9)


class RealDayParity(unittest.TestCase):
    """Counts the jq run produced on the one pitch-level day on disk (2025-07-04)."""
    SLIM = os.path.join(HERE, "..", "CLA-070_scripts", "sc_slim.jsonl")

    @unittest.skipUnless(os.path.exists(SLIM), "one-day slim extract not present")
    def test_counts(self):
        with open(self.SLIM) as fh:
            ev = [m.classify_pitch(json.loads(x)) for x in fh if x.strip()]
        self.assertEqual(len(ev), 4424)
        self.assertEqual(sum(e["oz"] for e in ev), 2127)
        self.assertEqual(sum(e["opp"] for e in ev), 2091)
        self.assertEqual(sum(e["ch"] for e in ev), 603)
        self.assertEqual(sum(e["owh"] for e in ev), 270)
        S = m.build_state(ev, "2025-07-05")
        self.assertEqual(S["lg"], {"fb2": [298, 112, 29], "br2": [280, 114, 60], "fbx": [715, 125, 47],
                                   "brx": [447, 129, 86], "osx": [195, 50, 22], "os2": [156, 73, 26]})
        self.assertEqual(len(m.build_targets(ev)), 30)


if __name__ == "__main__":
    unittest.main()
