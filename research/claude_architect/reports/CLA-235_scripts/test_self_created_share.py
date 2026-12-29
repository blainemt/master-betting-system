#!/usr/bin/env python3
"""Unit tests for self_created_share.py (CLA-235, catalog NBA-08).

NEVER EXECUTED in the research runner (python3 is refused there). The expected
values under tests/ were produced by the jq stages, which did run. A failure
here means the Python port differs from the executed jq logic, not that the
report numbers are wrong.

    cd research/claude_architect/reports/CLA-235_scripts
    python3 -m unittest test_self_created_share -v
"""
import json
import os
import unittest

import self_created_share as m

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
SLATE = "2026-12-27"


def load_json(*parts):
    with open(os.path.join(*parts)) as fh:
        return json.load(fh)


def load_jsonl(*parts):
    with open(os.path.join(*parts)) as fh:
        return [json.loads(line) for line in fh if line.strip()]


class Base(unittest.TestCase):
    def assertClose(self, got, exp, path="$", tol=1e-9):
        if isinstance(exp, bool) or exp is None or isinstance(exp, str):
            self.assertEqual(got, exp, path)
        elif isinstance(exp, (int, float)):
            self.assertIsInstance(got, (int, float), path)
            self.assertNotIsInstance(got, bool, path)
            self.assertAlmostEqual(got, exp, delta=tol, msg=path)
        elif isinstance(exp, list):
            self.assertIsInstance(got, list, path)
            self.assertEqual(len(got), len(exp), path)
            for i, (g, e) in enumerate(zip(got, exp)):
                self.assertClose(g, e, "%s[%d]" % (path, i), tol)
        elif isinstance(exp, dict):
            self.assertIsInstance(got, dict, path)
            self.assertEqual(sorted(got), sorted(exp), path)
            for k in exp:
                self.assertClose(got[k], exp[k], "%s.%s" % (path, k), tol)
        else:
            self.fail("unexpected type at " + path)


class TestExtraction(Base):
    """Stages 1 and 2 on the synthetic game tests/fixture_summary_game.json."""

    @classmethod
    def setUpClass(cls):
        cls.summary = load_json(T, "fixture_summary_game.json")
        cls.game = m.stage1(cls.summary)
        cls.rows = {r["id"]: r for r in m.stage2(cls.game)}

    def test_stage1_matches_jq(self):
        self.assertClose(self.game, load_json(T, "expected_stage1_fixture.json"))

    def test_stage2_matches_jq(self):
        self.assertClose(m.stage2(self.game), load_jsonl(T, "expected_stage2_fixture.jsonl"))

    def test_pacific_date_rolls_back(self):
        self.assertEqual(self.game["d"], "2026-12-19")  # 03:30 UTC on Dec 20 is Dec 19 in the Pacific zone
        self.assertEqual(m.pacific_date("2026-12-26T03:00Z"), "2026-12-25")

    def test_shot_rows_keep_heave_but_drop_free_throws(self):
        self.assertEqual(len(self.game["sh"]), 17)  # 16 player attempts + 1 heave with no shooter
        self.assertEqual(sum(1 for s in self.game["sh"] if s[0] is None), 1)

    def test_three_inferred_from_text_when_points_attempted_missing(self):
        step_back = [s for s in self.game["sh"] if s[2] == "Step Back Jump Shot"][0]
        self.assertEqual(step_back[3], 3)

    def test_hand_counts_creator(self):
        r = self.rows["101"]  # three unassisted makes, three misses, no tips
        self.assertEqual((r["fa"], r["fm"], r["am"], r["um"], r["ta"]), (6, 3, 0, 3, 0))
        self.assertEqual((r["a3"], r["m3"], r["um3"]), (2, 1, 1))
        self.assertEqual(r["mx"], {"Driving Layup Shot": 1, "Jump Shot": 1, "Pullup Jump Shot": 1})
        self.assertEqual(r["fa"], r["fga"])

    def test_hand_counts_finisher_tips_excluded_from_creation(self):
        r = self.rows["102"]  # assisted dunk, tip make, putback miss, blocked hook
        self.assertEqual((r["fa"], r["fm"], r["am"], r["um"], r["ta"], r["tm"]), (4, 2, 1, 0, 2, 1))
        self.assertEqual(r["mx"], {"Hook Shot": 1})
        self.assertEqual(r["kx"], {"Cutting Dunk Shot": 1})

    def test_hand_counts_shooter(self):
        r = self.rows["201"]
        self.assertEqual((r["fa"], r["fm"], r["am"], r["um"], r["um3"]), (5, 3, 2, 1, 0))
        self.assertEqual(r["mx3"], {"Jump Shot": 2})

    def test_zero_minute_player_dropped(self):
        self.assertNotIn("103", self.rows)
        self.assertEqual(len(self.rows), 4)

    def test_single_game_share_by_hand(self):
        u = {"Pullup Jump Shot": 0.52, "Driving Layup Shot": 0.55, "Jump Shot": 0.03, "Hook Shot": 0.45}
        r = self.rows["101"]
        self.assertAlmostEqual((r["um"] + m.wt(r["mx"], u)) / r["fa"], 4.10 / 6, places=12)
        r = self.rows["102"]
        self.assertAlmostEqual((r["um"] + m.wt(r["mx"], u)) / r["fa"], 0.45 / 4, places=12)
        r = self.rows["202"]  # Floating Jump Shot is not in the table: fallback 0.30
        self.assertAlmostEqual((r["um"] + m.wt(r["mx"], u)) / r["fa"], 0.30, places=12)


class TestLeagueTable(Base):
    @staticmethod
    def _game(d, shots):
        return {"g": d, "d": d, "sh": shots}

    def test_as_of_semantics_and_make_threshold(self):
        day1 = [["p", "1", "X", 2, 1, 1 if i < 12 else 0, 0, 1] for i in range(30)]
        day1 += [["p", "1", "Y", 2, 1, 0, 0, 1] for _ in range(29)]
        day1 += [["p", "1", "Tip Shot", 2, 1, 0, 0, 1], [None, "1", "X", 3, 0, 0, 0, 1]]
        day2 = [["p", "1", "Y", 2, 1, 1, 0, 1], ["p", "1", "X", 2, 0, 0, 0, 1]]
        t = m.league_table([self._game("2026-11-02", day2), self._game("2026-11-01", day1)])
        self.assertEqual(t["dates"]["2026-11-01"], {})            # nothing earlier
        self.assertEqual(t["dates"]["2026-11-02"], {"X": 0.6, "Y": None})  # Y has 29 makes
        self.assertEqual(t["final"], {"X": 0.6, "Y": round(29 / 30, 4)})
        self.assertEqual(t["last_game_date"], "2026-11-02")
        self.assertNotIn("Tip Shot", t["final"])

    def test_table_for_slate(self):
        t = {"dates": {"2026-11-01": {"a": 1}, "2026-11-05": {"a": 2}}, "final": {"a": 3}}
        self.assertEqual(m.table_for_slate(t, "2026-11-01"), {"a": 1})
        self.assertEqual(m.table_for_slate(t, "2026-11-03"), {"a": 2})  # idle day: next game date
        self.assertEqual(m.table_for_slate(t, "2026-11-06"), {"a": 3})

    def test_jround_half_away_from_zero(self):
        self.assertEqual(m.jround(2.5), 3)
        self.assertEqual(m.jround(-2.5), -3)
        self.assertEqual(m.r4(0.00005), 0.0001)
        self.assertIsNone(m.r4(None))


class TestFeaturesAndLadder(Base):
    """Golden values for four real players on two slates (tests/expected_features.jsonl)."""

    @classmethod
    def setUpClass(cls):
        cls.pg = load_jsonl(T, "fixture_pg.jsonl")
        cls.table = load_json(T, "fixture_u.json")
        cls.W = load_json(HERE, "ladder_weights.json")
        cls.expected = load_jsonl(T, "expected_features.jsonl")

    def hist(self, pid, slate):
        return sorted([r for r in self.pg if r["id"] == pid and r["d"] < slate], key=lambda r: r["dt"])

    def test_features_match_jq(self):
        self.assertEqual(len(self.expected), 8)
        for e in self.expected:
            h = self.hist(e["id"], e["slate"])
            u = m.table_for_slate(self.table, e["slate"])
            f = m.feats(h, u)
            where = "%s@%s" % (e["id"], e["slate"])
            self.assertEqual(len(h), e["n_hist"], where)
            self.assertEqual(m.eligible(f), e["eligible"], where)
            self.assertClose(f, e["feats"], where)
            self.assertEqual(m.tier(f), e["tier"], where)

    def test_rungs_match_jq(self):
        for e in self.expected:
            f = m.feats(self.hist(e["id"], e["slate"]), m.table_for_slate(self.table, e["slate"]))
            for r in e["rungs"]:
                rg, p0, p2 = m.rung_probs(f, r["k"], self.W)
                where = "%s@%s k=%d" % (e["id"], e["slate"], r["k"])
                self.assertAlmostEqual(m.zk(f, r["k"]), r["z"], places=9, msg=where)
                self.assertEqual(rg, r["region"], where)
                self.assertClose(p0, r["p0"], where)
                self.assertClose(p2, r["p2"], where)

    def test_miss_tag_matches_jq(self):
        for e in self.expected:
            if e["next"] is None:
                continue
            u = m.table_for_slate(self.table, e["slate"])
            f = m.feats(self.hist(e["id"], e["slate"]), u)
            nx = sorted([r for r in self.pg if r["id"] == e["id"] and r["d"] >= e["slate"]],
                        key=lambda r: r["dt"])[0]
            c = {"min": nx["min"], "fa": nx["fa"], "t_sc": nx["um"] + m.wt(nx["mx"], u)}
            self.assertEqual(nx["g"], e["next"]["g"])
            self.assertAlmostEqual(c["t_sc"], e["next"]["t_sc"], places=9)
            self.assertEqual(m.miss_tag(f, c), e["next"]["tag"])

    def test_tiers_of_fixture_players(self):
        tiers = {(e["id"], e["slate"]): e["tier"] for e in self.expected}
        self.assertEqual(tiers[("3136195", SLATE)], "mid")    # Towns
        self.assertEqual(tiers[("3934672", SLATE)], "high")   # Brunson
        self.assertEqual(tiers[("4397077", SLATE)], "low")    # Hayes
        self.assertEqual(tiers[("4278073", SLATE)], "high")   # Gilgeous-Alexander

    def test_floor_probability_falls_with_rung(self):
        f = m.feats(self.hist("4278073", SLATE), m.table_for_slate(self.table, SLATE))
        ps = [m.rung_probs(f, k, self.W)[1] for k in (5, 10, 15, 20, 23)]
        self.assertTrue(all(p is not None for p in ps))
        self.assertEqual(ps, sorted(ps, reverse=True))

    def test_no_region_near_the_mean(self):
        f = m.feats(self.hist("3136195", SLATE), m.table_for_slate(self.table, SLATE))
        self.assertEqual(m.rung_probs(f, 20, self.W), (None, None, None))  # mean 21.25: |z| < 0.7
        self.assertEqual(m.region(f, 10), "floor")
        self.assertEqual(m.region(f, 35), "ceil")

    def test_miss_tag_rules(self):
        f = {"min20": 32.0, "fga20": 16.0, "scs": 0.45}
        self.assertEqual(m.miss_tag(f, {"min": 20, "fa": 12, "t_sc": 6}), "minutes")
        self.assertEqual(m.miss_tag(f, {"min": 32, "fa": 10, "t_sc": 5}), "volume")
        self.assertEqual(m.miss_tag(f, {"min": 32, "fa": 16, "t_sc": 4}), "role")
        self.assertEqual(m.miss_tag(f, {"min": 32, "fa": 16, "t_sc": 8}), "efficiency")


class TestShadowOutput(Base):
    @classmethod
    def setUpClass(cls):
        cls.pg = load_jsonl(T, "fixture_pg.jsonl")
        cls.table = load_json(T, "fixture_u.json")
        cls.W = load_json(HERE, "ladder_weights.json")
        cls.slate = load_json(T, "fixture_slate.json")
        cls.expected = {r["athlete_id"]: r for r in load_jsonl(T, "expected_shadow_rows.jsonl")}
        cls.rows = {}
        u = m.table_for_slate(cls.table, SLATE)
        for entry in cls.slate["players"]:
            h = sorted([r for r in cls.pg if r["id"] == entry["athlete_id"] and r["d"] < SLATE],
                       key=lambda r: r["dt"])
            stamp = cls.expected[entry["athlete_id"]]["generated_at_utc"]
            cls.rows[entry["athlete_id"]] = m.shadow_row(entry, h, u, cls.W, cls.table["last_game_date"],
                                                         SLATE, stamp)

    def test_rows_match_jq_feed(self):
        self.assertEqual(len(self.rows), 8)
        for pid, row in self.rows.items():
            self.assertClose(row, self.expected[pid], pid)

    def test_every_status_is_exercised(self):
        got = sorted(r["status"] for r in self.rows.values())
        self.assertEqual(sorted(set(got)), ["HISTORY_LT_8", "LOW_ATTEMPTS", "LOW_MINUTES", "NO_HISTORY",
                                           "STALE_HISTORY"])

    def test_shadow_invariants(self):
        for row in self.rows.values():
            self.assertEqual(row["schema_version"], "cla235.nba08.v1")
            self.assertEqual(row["mode"], "shadow")
            self.assertIs(row["promoted"], False)
            self.assertEqual(row["action"], "NONE")
            self.assertEqual(row["leg_adjust_pp"], 0)
            self.assertEqual(row["max_stake_change_usd"], 0)
            self.assertLess(row["generated_at_utc"], row["tip_utc"][:16] + ":00Z")

    def test_no_feature_rows_carry_no_ladder(self):
        for row in self.rows.values():
            if row["status"] not in ("OK", "STALE_HISTORY"):
                self.assertIsNone(row["features"])
                self.assertEqual(row["points_rungs"], [])
                self.assertIsNone(row["base_floor_k90"])

    def test_kalshi_keys(self):
        self.assertEqual(self.rows["3136195"]["kalshi_player_tokens"], ["NYKKTOWNS"])
        self.assertEqual(self.rows["3136195"]["kalshi_game_code"], "26DEC27BKNNYK")
        self.assertEqual(self.rows["4278073"]["kalshi_player_tokens"], ["OKCSGILGEOUSALEXANDER"])
        self.assertEqual(self.rows["3136195"]["player_norm"], "karl anthony towns")

    def test_name_rules(self):
        self.assertEqual(m.pka("Bo Finisher Jr."), "BFINISHER")
        self.assertEqual(m.pka("Dé Shooter"), "DSHOOTER")
        self.assertEqual(m.pka("Tristan da Silva"), "TSILVA")
        self.assertEqual(m.pkb("Tristan da Silva"), "TDASILVA")
        self.assertEqual(m.kt("UTAH"), "UTA")
        self.assertEqual(m.date_code("2027-01-03"), "27JAN03")

    def test_leg_views_match_jq(self):
        cases = load_jsonl(T, "expected_leg_views.jsonl")
        self.assertEqual(len(cases), 9)
        for i, case in enumerate(cases):
            view = m.leg_view(self.expected[case["leg"]["id"]], case["leg"], self.W)
            self.assertClose(view, case["view"], "leg %d" % i)

    def test_leg_view_rules(self):
        cases = load_jsonl(T, "expected_leg_views.jsonl")
        views = [m.leg_view(self.expected[c["leg"]["id"]], c["leg"], self.W) for c in cases]
        for v in views:
            self.assertEqual((v["p_adjust"], v["gate_effect"], v["stake_change_usd"]), (0, "none", 0))
        self.assertIn("PROT_REQUIRED", views[3]["audit_notes"])       # Kalshi YES on a non-PROT series
        self.assertTrue(views[0]["prot_rule_ok"])
        self.assertIn("PTS_NO_35PLUS_HIGH_CREATION_WATCH", views[2]["audit_notes"])
        self.assertNotIn("PTS_NO_35PLUS_HIGH_CREATION_WATCH", views[1]["audit_notes"])  # mid tier
        self.assertIn("LOW_CREATION_30PLUS_YES", views[4]["audit_notes"])
        self.assertEqual((views[5]["side"], views[5]["rung"], views[5]["validated_rung"]), ("yes", 23, False))
        self.assertIn("PLAYER_LISTED_OUT", views[5]["audit_notes"])   # history cannot see the injury report
        self.assertIsNone(views[6]["p_base_side"])                    # threes: no ladder
        self.assertIn("NO_FEATURE", views[7]["audit_notes"])
        self.assertEqual((views[8]["side"], views[8]["rung"]), ("no", 10))


if __name__ == "__main__":
    unittest.main()
