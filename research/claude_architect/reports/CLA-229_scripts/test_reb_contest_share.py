#!/usr/bin/env python3
"""Unit tests for reb_contest_share.py (CLA-229).

NOT EXECUTED in the CLA-229 runner (python3 was refused). The fixture assertions
below were executed there against the jq pipeline (tests/assertions.jq, 36 of 36
passed). This file re-states them for the Python port, adds parity checks against
the jq goldens (tests/out_stage_*.jsonl), and adds validator and exact-tier cases
that have no jq counterpart.

Run from the repository root:
    python3 -m unittest research/claude_architect/reports/CLA-229_scripts/test_reb_contest_share.py
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import reb_contest_share as rc  # noqa: E402

T = os.path.join(HERE, "tests")


def jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def near(a, b, tol=0.00005):
    return a is not None and abs(a - b) < tol


class StageAClassify(unittest.TestCase):
    """Fixture: tests/fixture_summary.json (one synthetic game, 23 plays). Expected values by hand."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(T, "fixture_summary.json"), encoding="utf-8") as fh:
            cls.rows = rc.classify_game(json.load(fh))
        cls.A = {r["id"]: r for r in cls.rows}

    def test_a01_three_point_miss(self):
        self.assertEqual(self.A["a1"]["c"]["d3"], 1)

    def test_a02_blocked_shot(self):
        self.assertEqual(self.A["a1"]["c"]["db"], 1)

    def test_a03_long_two_offensive(self):
        self.assertEqual(self.A["a2"]["c"]["oj"], 1)

    def test_a04_no_stored_miss(self):
        self.assertEqual(self.A["a2"]["c"]["du"], 1)

    def test_a05_team_rebound_ignored(self):
        # 12-foot miss, team rebound (no participant), then a missed three: the three wins.
        self.assertEqual(self.A["a2"]["c"]["d3"], 1)

    def test_a06_short_two(self):
        self.assertEqual(self.A["b2"]["c"]["dp"], 1)

    def test_a07_layup_without_distance_and_own_miss(self):
        self.assertEqual(self.A["b2"]["c"]["op"], 2)
        self.assertEqual(self.A["b2"]["c"]["os"], 1)

    def test_a08_free_throw(self):
        self.assertEqual(self.A["b1"]["c"]["df"], 1)

    def test_a09_jumper_without_distance(self):
        self.assertEqual(self.A["b1"]["c"]["dj"], 1)

    def test_a10_slate_is_tip_minus_ten_hours(self):
        self.assertEqual(self.A["a1"]["slate"], "2026-11-01")
        self.assertEqual(rc.slate_of("2026-12-27T20:30Z"), "2026-12-27")
        self.assertEqual(rc.slate_of("2026-12-28T02:00Z"), "2026-12-27")

    def test_a11_dnp_and_zero_minutes_dropped(self):
        self.assertEqual(sorted(self.A), ["a1", "a2", "b1", "b2"])

    def test_a12_twin_sums_equal_box(self):
        for r in self.rows:
            self.assertEqual(sum(v for k, v in r["c"].items() if k != "os"), r["reb"])

    def test_a13_home_away(self):
        self.assertEqual((self.A["a1"]["ha"], self.A["a1"]["opp"]), ("home", "BBB"))
        self.assertEqual((self.A["b1"]["ha"], self.A["b1"]["opp"]), ("away", "AAA"))

    def test_a14_equals_jq_golden(self):
        self.assertEqual(self.rows, jsonl(os.path.join(T, "out_stage_a.jsonl")))

    def test_a15_unfinished_game_returns_nothing(self):
        with open(os.path.join(T, "fixture_summary.json"), encoding="utf-8") as fh:
            s = json.load(fh)
        s["header"]["competitions"][0]["status"]["type"]["completed"] = False
        self.assertEqual(rc.classify_game(s), [])


class StageBAsOf(unittest.TestCase):
    """Fixture: 12 synthetic games AAA vs BBB (51 rows) + 6 targets on 2026-11-13."""

    @classmethod
    def setUpClass(cls):
        rows = jsonl(os.path.join(T, "fixture_stage_a_rows.jsonl")) + jsonl(os.path.join(T, "fixture_targets.jsonl"))
        cls.out = rc.asof_rows(rows)
        cls.B = {r["slate"] + "|" + r["id"]: r for r in cls.out}

    def test_b01_first_game_has_no_prior(self):
        r = self.B["2026-11-01|P1"]
        self.assertEqual((r["gms"], r["cz"], r["opp_orb"], r["tg"]), (0, None, None, 0))

    def test_b02_strictly_prior_sums(self):
        r = self.B["2026-11-03|P1"]
        self.assertEqual([r[k] for k in ("gms", "n", "O", "D", "cd", "cl")], [2, 8, 2, 6, 2, 4])

    def test_b03_opponent_rate_needs_five_games(self):
        self.assertIsNone(self.B["2026-11-03|P1"]["opp_orb"])
        self.assertEqual(self.B["2026-11-06|P1"]["opp_orb"], 0.125)

    def test_b04_position_means(self):
        r = self.B["2026-11-13|P1"]
        self.assertTrue(near(r["m_csh"], 0.285714) and near(r["m_orsh"], 0.142857) and near(r["m_cdsh"], 0.166667))

    def test_b05_guard_high(self):
        r = self.B["2026-11-13|P1"]
        self.assertTrue(near(r["cz"], 1.168831) and near(r["oz"], 0.584416) and near(r["dz"], 0.909091))

    def test_b06_guard_low(self):
        r = self.B["2026-11-13|Q1"]
        self.assertTrue(near(r["cz"], -1.353383) and near(r["oz"], -0.676692) and near(r["dz"], -0.909091))

    def test_b07_centres(self):
        self.assertTrue(near(self.B["2026-11-13|P2"]["cz"], 0.681818))
        self.assertTrue(near(self.B["2026-11-13|Q2"]["cz"], -0.763636))

    def test_b08_last_ten_window(self):
        r = self.B["2026-11-13|P1"]
        self.assertEqual((r["n"], r["n10"], r["cl10"]), (48, 40, 20))

    def test_b09_minutes_and_rate(self):
        r = self.B["2026-11-13|P1"]
        self.assertEqual(r["pmin"], 30)
        self.assertTrue(near(r["r36"], 4.8))

    def test_b10_team_and_league_rates(self):
        r = self.B["2026-11-13|Q1"]
        self.assertTrue(near(r["opp_orb"], 0.3) and near(r["team_drb"], 0.7) and near(r["lg_orb"], 0.222222))

    def test_b11_zero_rebound_player(self):
        r = self.B["2026-11-13|R5"]
        self.assertEqual((r["gms"], r["n"], r["csh"], r["last"], r["last_t"]), (3, 0, None, "2026-11-03", "AAA"))
        self.assertTrue(near(r["cz"], 0.0))

    def test_b12_unknown_player(self):
        r = self.B["2026-11-13|Z9"]
        self.assertEqual((r["gms"], r["cz"]), (0, None))
        self.assertTrue(near(r["opp_orb"], 0.3))

    def test_b13_targets_do_not_update_state(self):
        self.assertEqual(sum(1 for r in self.out if r["tg"] == 1), 6)
        self.assertEqual(sum(1 for r in self.out if r["tg"] == 0), 51)
        twice = rc.asof_rows(jsonl(os.path.join(T, "fixture_stage_a_rows.jsonl"))
                             + jsonl(os.path.join(T, "fixture_targets.jsonl"))
                             + jsonl(os.path.join(T, "fixture_targets.jsonl")))
        self.assertEqual([r for r in twice if r["tg"] == 1][0]["n"], 48)

    def test_b14_equals_jq_golden(self):
        gold = jsonl(os.path.join(T, "out_stage_b.jsonl"))
        self.assertEqual(len(self.out), len(gold))
        for x, y in zip(self.out, gold):
            self.assertEqual(sorted(x), sorted(y))
            for k, v in y.items():
                if isinstance(v, float) or isinstance(x[k], float):
                    self.assertTrue(near(x[k], v, 1e-9), (k, x[k], v))
                else:
                    self.assertEqual(x[k], v, k)

    def test_b15_same_slate_game_is_not_prior(self):
        # A history row dated on the target slate must not leak into that slate's features.
        rows = jsonl(os.path.join(T, "fixture_stage_a_rows.jsonl"))
        leak = dict(rows[0], g="FX13", slate="2026-11-13", dt="2026-11-13T23:00Z", c={"op": 50}, reb=50, oreb=50, dreb=0)
        out = rc.asof_rows(rows + [leak] + jsonl(os.path.join(T, "fixture_targets.jsonl")))
        p1 = [r for r in out if r["tg"] == 1 and r["id"] == "P1"][0]
        self.assertEqual((p1["n"], p1["O"]), (48, 12))


class StageCShadow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = jsonl(os.path.join(T, "fixture_stage_a_rows.jsonl")) + jsonl(os.path.join(T, "fixture_targets.jsonl"))
        cls.rows = rc.shadow_rows(rc.asof_rows(rows), now_utc="2026-11-13T12:00:00Z")
        cls.C = {r["player_id"]: r for r in cls.rows}

    def test_c01_guard_high(self):
        self.assertEqual(self.C["P1"]["status"], "OK")
        self.assertEqual(self.C["P1"]["flags"], ["CTW_HI", "GUARD_CTW_HI", "OPP_SOFT"])

    def test_c02_centre_high(self):
        self.assertEqual(self.C["P2"]["flags"], ["CTW_HI", "OPP_SOFT"])

    def test_c03_low_and_crash(self):
        self.assertEqual(self.C["Q1"]["flags"], ["CTW_LO", "OPP_CRASH"])

    def test_c04_listed_out(self):
        self.assertEqual(self.C["Q2"]["flags"], ["CTW_LO", "OPP_CRASH", "LISTED_OUT"])

    def test_c05_thin_sample(self):
        r = self.C["R5"]
        self.assertEqual(r["status"], "THIN_SAMPLE")
        self.assertEqual(r["flags"], ["OPP_CRASH", "STALE_PLAYER_WINDOW", "TEAM_CHANGED"])
        self.assertEqual(r["days_since_player_game"], 10)

    def test_c06_no_history(self):
        r = self.C["Z9"]
        self.assertEqual((r["status"], r["tier"]), ("NO_HISTORY", "none"))
        self.assertEqual(r["flags"], ["OPP_CRASH", "POS_DEFAULTED"])
        self.assertIsNone(r["features"]["ctw_z10"])

    def test_c07_join_keys(self):
        r = self.C["P1"]
        self.assertEqual(r["player_key"], "pat oneal one")
        self.assertEqual(r["kalshi_player_prefix"], "AAAPONEALONE")
        self.assertEqual(r["kalshi_teams"], "BBBAAA")

    def test_c08_inert_and_key_order(self):
        for r in self.rows:
            self.assertEqual(list(r), rc.ROW_KEYS)
            self.assertEqual(list(r["features"]), rc.FEATURE_KEYS)
            self.assertEqual(len(r), 31)
            self.assertEqual(len(r["features"]), 21)
            self.assertIs(r["promoted"], False)
            self.assertEqual((r["action"], r["leg_adjust_pp"], r["max_stake_change_usd"], r["sport"]),
                             ("NONE", 0.0, 0.0, "NBA"))

    def test_c09_rounding(self):
        f = self.C["P1"]["features"]
        self.assertEqual((f["ctw_z10"], f["ctw_share_raw"], f["unc_share_raw"], f["ctw_share_l10"]),
                         (1.1688, 0.5, 0.5, 0.5))
        self.assertEqual(rc.r4(0.12345678), 0.1235)
        self.assertEqual(rc.r4(-0.12345678), -0.1235)
        self.assertEqual(rc.r4(0.125), 0.125)
        self.assertIsNone(rc.r4(None))

    def test_c10_exact_fields_null(self):
        for r in self.rows:
            for k in ("reb_contest_pct_exact", "dreb_contest_pct_exact", "oreb_contest_pct_exact"):
                self.assertIsNone(r["features"][k])

    def test_c11_equals_jq_golden(self):
        gold = jsonl(os.path.join(T, "out_stage_c.jsonl"))
        self.assertEqual(len(self.rows), len(gold))
        for x, y in zip(self.rows, gold):
            self.assertEqual(x, dict(y, generated_at_utc="2026-11-13T12:00:00Z"))

    def test_c12_cut_is_not_rounded(self):
        # 0.29359 rounds to 0.2936 but is below the cut: no flag (the rounded-cut trap).
        base = [r for r in rc.asof_rows(jsonl(os.path.join(T, "fixture_stage_a_rows.jsonl"))
                                        + jsonl(os.path.join(T, "fixture_targets.jsonl"))) if r["tg"] == 1 and r["id"] == "Q1"][0]
        lo = rc.shadow_rows([dict(base, opp_orb=0.29359)], now_utc="T")[0]
        hi = rc.shadow_rows([dict(base, opp_orb=0.2936)], now_utc="T")[0]
        self.assertNotIn("OPP_CRASH", lo["flags"])
        self.assertIn("OPP_CRASH", hi["flags"])


class Keys(unittest.TestCase):
    def test_k01_kalshi_prefix_real_cases(self):
        self.assertEqual(rc.kalshi_player_prefix("Karl-Anthony Towns", "NY"), "NYKKTOWNS")
        self.assertEqual(rc.kalshi_player_prefix("Keyonte George", "UTAH"), "UTAKGEORGE")
        self.assertEqual(rc.kalshi_player_prefix("Derrick Jones Jr.", "LAC"), "LACDJONES")
        self.assertEqual(rc.kalshi_player_prefix("Shai Gilgeous-Alexander", "OKC"), "OKCSGILGEOUSALEXANDER")
        self.assertEqual(rc.kalshi_player_prefix("Day'Ron Sharpe", "BKN"), "BKNDSHARPE")

    def test_k02_dabble_key(self):
        self.assertEqual(rc.player_key("Trey Murphy III"), "trey murphy")
        self.assertEqual(rc.player_key("Karl-Anthony Towns"), "karl anthony towns")
        self.assertEqual(rc.player_key("Day'Ron Sharpe"), "dayron sharpe")

    def test_k03_team_codes(self):
        self.assertEqual([rc.kalshi_team(t) for t in ("GS", "NY", "SA", "UTAH", "NO", "WSH", "PHX", "BOS")],
                         ["GSW", "NYK", "SAS", "UTA", "NOP", "WAS", "PHX", "BOS"])


class Validator(unittest.TestCase):
    def setUp(self):
        rows = jsonl(os.path.join(T, "fixture_stage_a_rows.jsonl")) + jsonl(os.path.join(T, "fixture_targets.jsonl"))
        self.row = rc.shadow_rows(rc.asof_rows(rows), now_utc="T")[0]

    def _bad(self, **kw):
        r = dict(self.row)
        r.update(kw)
        with self.assertRaises(ValueError):
            rc.validate_row(r)

    def test_v01_promoted(self):
        self._bad(promoted=True)

    def test_v02_action(self):
        self._bad(action="VETO")

    def test_v03_adjustment(self):
        self._bad(leg_adjust_pp=-3.0)

    def test_v04_dollars(self):
        self._bad(max_stake_change_usd=5.0)

    def test_v05_sport(self):
        self._bad(sport="SOCCER")

    def test_v06_unknown_flag(self):
        self._bad(flags=["BLOCK"])

    def test_v07_extra_key(self):
        r = dict(self.row)
        r["veto"] = True
        with self.assertRaises(ValueError):
            rc.validate_row(r)

    def test_v08_exact_field_on_twin_row(self):
        r = json.loads(json.dumps(self.row))
        r["features"]["reb_contest_pct_exact"] = 0.4
        with self.assertRaises(ValueError):
            rc.validate_row(r)

    def test_v09_player_flag_on_thin_row(self):
        self._bad(status="THIN_SAMPLE")


class ExactTier(unittest.TestCase):
    """Synthetic NBA Stats payload. The real endpoint has never been pulled from this repo."""

    PAYLOAD = {"resultSets": [{"name": "LeagueDashPtStats",
                               "headers": ["PLAYER_ID", "PLAYER_NAME", "OREB", "OREB_CONTEST", "OREB_UNCONTEST",
                                           "DREB", "DREB_CONTEST", "DREB_UNCONTEST"],
                               "rowSet": [[101, "Pat One", 12, 9, 3, 36, 9, 27],
                                          [102, "Quinn One", 0, 0, 0, 36, 4, 32]]}]}

    def test_e01_parse_and_shares(self):
        d = rc.parse_ptstats(self.PAYLOAD)
        s = rc.exact_shares(d["101"])
        self.assertEqual(s, {"reb_contest_pct_exact": 0.375, "dreb_contest_pct_exact": 0.25,
                             "oreb_contest_pct_exact": 0.75})
        self.assertIsNone(rc.exact_shares(d["102"])["oreb_contest_pct_exact"])

    def test_e02_missing_header_fails_closed(self):
        bad = json.loads(json.dumps(self.PAYLOAD))
        bad["resultSets"][0]["headers"][4] = "OREB_UNCONTESTED"
        with self.assertRaises(ValueError):
            rc.parse_ptstats(bad)

    def test_e03_inconsistent_counts(self):
        with self.assertRaises(ValueError):
            rc.exact_shares({"OREB": 5, "OREB_CONTEST": 2, "OREB_UNCONTEST": 2,
                             "DREB": 1, "DREB_CONTEST": 0, "DREB_UNCONTEST": 1})

    def test_e04_snapshot_must_precede_slate(self):
        rows = jsonl(os.path.join(T, "fixture_stage_a_rows.jsonl")) + jsonl(os.path.join(T, "fixture_targets.jsonl"))
        row = rc.shadow_rows(rc.asof_rows(rows), now_utc="T")[0]
        d = rc.parse_ptstats(self.PAYLOAD)
        with self.assertRaises(ValueError):
            rc.attach_exact(row, d["101"], "2026-11-13")
        up = rc.attach_exact(row, d["101"], "2026-11-12")
        self.assertEqual(up["tier"], "tracking_exact")
        self.assertEqual(up["features"]["dreb_contest_pct_exact"], 0.25)
        self.assertIs(up["promoted"], False)
        self.assertIsNone(row["features"]["dreb_contest_pct_exact"])  # original untouched


class RealDataParity(unittest.TestCase):
    """Skipped when the repo data or the jq outputs are absent."""

    def test_r01_first_real_game_equals_jq(self):
        gold_path = os.path.join(HERE, "stage_a_pg.jsonl")
        repo = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
        if not os.path.exists(gold_path):
            self.skipTest("stage_a_pg.jsonl not present")
        gold = jsonl(gold_path)
        g = gold[0]["g"]
        src = os.path.join(repo, "data", "raw", "nba_v2", "summary", g + ".json")
        if not os.path.exists(src):
            self.skipTest("summary file not present")
        with open(src, encoding="utf-8") as fh:
            mine = rc.classify_game(json.load(fh))
        self.assertEqual(mine, [r for r in gold if r["g"] == g])

    def test_r02_shadow_file_rows_validate(self):
        path = os.path.join(HERE, "shadow_nba02_2026-12-27.jsonl")
        if not os.path.exists(path):
            self.skipTest("shadow file not present")
        rows = jsonl(path)
        self.assertEqual(len(rows), 424)
        for r in rows:
            rc.validate_row(r)


if __name__ == "__main__":
    unittest.main()
