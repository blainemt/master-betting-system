#!/usr/bin/env python3
"""Unit tests for self_creation.py (CLA-234).

STATUS: written but NOT executed in the authoring session (python3 was refused by the runner).
Every expected file under tests/ was produced by the jq stage programs that did run, so these
tests check that the Python port equals the prototype of record.

    cd research/claude_architect/reports/CLA-234_scripts
    python3 -m unittest test_self_creation -v
"""
import json
import os
import unittest

import self_creation as sc

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
TOL = 1e-6


def jl(path):
    with open(path) as f:
        return [json.loads(x) for x in f if x.strip()]


def jo(path):
    with open(path) as f:
        return json.load(f)


def diff(a, b, path="$"):
    """First difference between two JSON values (floats within TOL), or None."""
    if isinstance(a, bool) or isinstance(b, bool):
        return None if a is b else "%s: %r != %r" % (path, a, b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return None if abs(a - b) <= TOL * max(1.0, abs(a), abs(b)) else "%s: %r != %r" % (path, a, b)
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return "%s: keys differ %s" % (path, sorted(set(a) ^ set(b)))
        for k in a:
            d = diff(a[k], b[k], path + "." + k)
            if d:
                return d
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return "%s: length %d != %d" % (path, len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            d = diff(x, y, "%s[%d]" % (path, i))
            if d:
                return d
        return None
    return None if a == b else "%s: %r != %r" % (path, a, b)


class Base(unittest.TestCase):
    def same(self, got, exp):
        d = diff(got, exp)
        self.assertIsNone(d, d)


class TestHelpers(Base):
    def test_shot_class_order(self):
        cases = {"Driving Floating Jump Shot": "DR", "Pullup Jump Shot": "PU", "Step Back Jump Shot": "PU",
                 "Cutting Dunk Shot": "CUT", "Alley Oop Dunk Shot": "AO", "Tip Shot": "PB", "Putback Layup": "PB",
                 "Turnaround Fade Away Jump Shot": "POST", "Hook Shot": "POST", "Floating Jump Shot": "FL",
                 "Running Layup Shot": "RUN", "Jump Shot": "SET", "Layup Shot": "RIM", "Dunk Shot": "RIM"}
        for text, want in cases.items():
            self.assertEqual(sc.shot_class(text), want, text)
        self.assertIsNone(sc.shot_class("Heave"))
        self.assertIsNone(sc.shot_class("No Shot"))

    def test_text_value(self):
        self.assertEqual(sc.text_value("Ann Alpha misses 26-foot three point pullup jump shot"), 3)
        self.assertEqual(sc.text_value("Bob Beta misses 23-foot jumper"), 3)
        self.assertEqual(sc.text_value("Cy Gamma makes 21-foot jumper"), 2)
        self.assertEqual(sc.text_value("Dee Delta makes driving layup"), 2)

    def test_unassisted_shares(self):
        self.assertAlmostEqual(sc.u("PU3"), 1 - 3414 / 7750, places=12)
        self.assertAlmostEqual(sc.u("SET3"), 1 - 22148 / 22549, places=12)
        self.assertAlmostEqual(sc.u("DR2"), 1 - 11301 / 24634, places=12)
        self.assertEqual(sc.u("PB3"), 1.0)            # no makes on record: default 1
        self.assertEqual(sc.u("XX9"), 1.0)

    def test_slate_date(self):
        self.assertEqual(sc.slate_date("2026-12-27T00:30Z"), "2026-12-26")   # 4:30 PM PT tip
        self.assertEqual(sc.slate_date("2026-12-27T17:00Z"), "2026-12-27")   # 9:00 AM PT tip
        self.assertEqual(sc.slate_date("2026-12-27T09:59Z"), "2026-12-26")

    def test_name_keys(self):
        self.assertEqual(sc.pka("Shai Gilgeous-Alexander"), "SGILGEOUSALEXANDER")
        self.assertEqual(sc.pka("Jaren Jackson Jr."), "JJACKSON")
        self.assertEqual(sc.pkb("Karl-Anthony Towns"), "KTOWNS")
        self.assertEqual(sc.dnorm("Nikola Jokić"), "nikola jokic")
        self.assertEqual(sc.dnorm("Jaren Jackson Jr."), "jaren jackson")
        self.assertEqual(sc.kt("GS"), "GSW")
        self.assertEqual(sc.kt("OKC"), "OKC")

    def test_shrinkage(self):
        self.assertAlmostEqual(sc.rate(10, 20, 40, 0.3), (10 + 12) / 60)
        self.assertEqual(sc.band(0.2273986272490989, sc.CUTS["sca_sh"]), "low")     # boundary is inclusive low
        self.assertEqual(sc.band(0.30, sc.CUTS["sca_sh"]), "mid")
        self.assertEqual(sc.band(0.34, sc.CUTS["sca_sh"]), "high")


class TestStages(Base):
    def test_stage_a_fixture_game(self):
        got = sc.parse_summary(jo(os.path.join(T, "fixture_summary_game.json")))
        exp = jl(os.path.join(T, "expected_stage_a.jsonl"))
        key = lambda r: r["id"]
        self.same(sorted(got, key=key), sorted(exp, key=key))
        by = {r["nm"]: r for r in got}
        self.assertAlmostEqual(by["Ann Alpha"]["sca"], 1 + sc.u("PU3"), places=9)       # make + missed pull-up three
        self.assertAlmostEqual(by["Bob Beta"]["sca"], 2 * sc.u("SET3"), places=9)       # two missed set threes
        self.assertAlmostEqual(by["Cy Gamma"]["sca"], sc.u("DR2"), places=9)            # one missed driving two
        self.assertAlmostEqual(by["Dee Delta"]["sca"], 1 + sc.u("DR2"), places=9)
        self.assertAlmostEqual(by["Eve Epsilon"]["sca"], 1 + sc.u("RIM2"), places=9)
        self.assertEqual(by["Cy Gamma"]["fga"] - by["Cy Gamma"]["npa"], 1)              # one putback kept out of npa
        self.assertEqual(len(got), 5)                                                  # zero-minute and DNP rows dropped

    def test_stage_b_history(self):
        got = sc.history_features(jo(os.path.join(T, "fixture_prior.json")), jl(os.path.join(T, "fixture_pg.jsonl")))
        exp = jl(os.path.join(T, "expected_history.jsonl"))
        key = lambda r: (r["sd"], r["g"], r["id"])
        self.same(sorted(got, key=key), sorted(exp, key=key))

    def test_stage_b_uses_no_same_day_information(self):
        prior = jo(os.path.join(T, "fixture_prior.json"))
        rows = jl(os.path.join(T, "fixture_pg.jsonl"))
        last = max(r["sd"] for r in rows)
        bumped = [dict(r, pts=r["pts"] + 50, sca=r["sca"] + 9, npa=r["npa"] + 9) if r["sd"] == last else r for r in rows]
        a = [r for r in sc.history_features(prior, rows) if r["sd"] == last]
        b = [r for r in sc.history_features(prior, bumped) if r["sd"] == last]
        key = lambda r: (r["g"], r["id"])
        for x, y in zip(sorted(a, key=key), sorted(b, key=key)):
            self.same(x["f"], y["f"])                 # features for the last date ignore that date's outcomes

    def test_stage_c_state(self):
        exp = jl(os.path.join(T, "expected_state.jsonl"))
        got = sc.build_state(jo(os.path.join(T, "fixture_prior.json")), jl(os.path.join(T, "fixture_pg.jsonl")),
                             exp[0]["cutoff"])
        key = lambda r: (r["row"], r.get("id") or r.get("tid") or "")   # jq emits players in first-seen order
        self.same(sorted(got, key=key), sorted(exp, key=key))
        pl = {r["nm"]: r for r in got if r["row"] == "player"}
        self.assertTrue(pl["Shai Gilgeous-Alexander"]["star"])
        self.assertTrue(pl["Kevin Durant"]["star"])
        self.assertTrue(pl["Tari Eason"]["lowfl"])
        self.assertIsNone(pl["Steven Adams"]["band"])                 # 7 games: below the 8-game minimum

    def _shadow(self):
        rows = sc.build_shadow(jl(os.path.join(T, "expected_state.jsonl")), jl(os.path.join(T, "fixture_vendor.jsonl")),
                               jo(os.path.join(T, "fixture_slate.json")), [jo(os.path.join(T, "fixture_scoreboard.json"))])
        for r in rows:
            r.pop("generated_at_utc", None)
        return rows

    def test_stage_c_shadow(self):
        got = self._shadow()
        exp = jl(os.path.join(T, "expected_shadow.jsonl"))
        key = lambda r: r["pred_key"]
        self.same(sorted(got, key=key), sorted(exp, key=key))
        for r in got:                                                 # shadow contract on every row
            self.assertIs(r["promoted"], False)
            self.assertEqual(r["action"], "NONE")
            self.assertEqual(r["leg_adjust_pp"], 0)
            self.assertEqual(r["max_stake_change_usd"], 0)
            self.assertIs(r["vendor"]["usable_for_backtest"], False)
            self.assertIs(r["leg_views"]["points_yes_floor"]["prot_required"], True)
        self.assertEqual(sorted({r["status"] for r in got}),
                         ["HISTORY_LT_8", "NO_HISTORY", "OK", "PLAYER_OUT", "STALE_HISTORY"])

    def test_stage_d_leg_views(self):
        got = sc.annotate_legs(jl(os.path.join(T, "expected_shadow.jsonl")), jl(os.path.join(T, "fixture_legs.jsonl")))
        exp = jl(os.path.join(T, "expected_leg_views.jsonl"))
        self.same(got, exp)
        v = {r["leg_id"]: r for r in got if r["schema_version"] == "cla234.nba07.leg.v1"}
        self.assertEqual(v["L1"]["audit_notes"], [])
        self.assertIn("YES_PROP_WITHOUT_PROT", v["L2"]["audit_notes"])
        self.assertIn("WATCH_STAR_CREATOR_35PLUS_NO", v["L3"]["audit_notes"])
        self.assertIn("POINTS_NO_BELOW_35_OUTSIDE_BP87", v["L4"]["audit_notes"])
        self.assertIs(v["L5"]["quote_ok"], False)
        self.assertIn("PLAYER_LISTED_OUT", v["L6"]["audit_notes"])
        self.assertEqual(v["L8"]["why"], "player_not_in_feed")
        self.assertEqual(v["L9"]["why"], "market_not_covered")
        self.assertEqual(v["L10"]["k"], 16)                           # Dabble 15.5 -> rung 16
        self.assertEqual(v["L13"]["why"], "book_not_covered")
        t = {r["ticket_id"]: r for r in got if r["schema_version"] == "cla234.nba07.ticket.v1"}
        self.assertIs(t["S1"]["dabble_sixteen_ok"], False)            # a Dabble slip must be exactly 16 legs
        self.assertEqual(t["T1"]["kalshi_yes_without_prot"], 1)

    def test_stage_e_scorecard_small(self):
        got = sc.scorecard(jl(os.path.join(T, "fixture_ledger.jsonl")))
        self.same(got, jo(os.path.join(T, "expected_scorecard_small.json")))
        self.assertEqual(got["verdict_star_flag"], "SHADOW_INSUFFICIENT_SAMPLE")
        self.assertEqual(got["flags"]["star_no"]["n"], 3)
        self.assertEqual(got["flags"]["star_no"]["hits"], 1)

    def test_stage_f_switch(self):
        rq = {"capped_athlete_ids": ["3202"], "min_k": 25, "min_p": 0.9}
        got = sc.switch_candidates(jl(os.path.join(T, "expected_leg_views.jsonl")), rq)
        self.same(got, jl(os.path.join(T, "expected_switch.jsonl")))
        self.assertTrue(all(r["athlete_id"] != "3202" for r in got))  # never the capped player
        self.assertTrue(all(r["k"] >= 25 for r in got))               # never a tighter rung
        self.assertTrue(all(r["advisory_only"] for r in got))


class TestRealExtracts(Base):
    """Heavier checks against the real outputs saved beside the scripts. Skipped when a file is absent."""

    def _need(self, *names):
        paths = [os.path.join(HERE, n) for n in names]
        for p in paths:
            if not os.path.exists(p):
                self.skipTest("missing " + p)
        return paths

    def test_replay_scorecard(self):
        legs, card = self._need("legs234.jsonl", "scorecard_replay_dec03_dec25.json")
        got = sc.scorecard(jl(legs))
        self.same(got, jo(card))
        self.assertEqual(got["window"]["legs"], 2776)
        self.assertEqual(got["flags"]["star_no"]["n"], 38)
        self.assertEqual(got["flags"]["star_no"]["hits"], 28)
        self.assertEqual(got["flags"]["star_no_35plus"]["hits"], 11)

    def test_history_matches_feat234(self):
        prior, pg, feat = self._need("prior_2526.json", "pg234.jsonl", "feat234.jsonl")
        got = sc.history_features(jo(prior), jl(pg))
        exp = jl(feat)
        self.assertEqual(len(got), 7578)
        key = lambda r: (r["sd"], r["g"], r["id"])
        self.same(sorted(got, key=key), sorted(exp, key=key))

    def test_forward_scorecard(self):
        legs, card = self._need("legs_audit_2026-12-26.jsonl", "scorecard_forward_dec26.json")
        self.same(sc.scorecard(jl(legs)), jo(card))

    def test_today_feed_contract(self):
        (feed,) = self._need("shadow_nba07_2026-12-27.jsonl")
        rows = jl(feed)
        self.assertEqual(len(rows), 424)
        for r in rows:
            self.assertEqual(r["schema_version"], sc.SCHEMA)
            self.assertIs(r["promoted"], False)
            self.assertEqual(r["max_stake_change_usd"], 0)
            self.assertEqual([x["k"] for x in r["rungs"]], [5, 10, 15, 20, 25, 30, 35, 40])


if __name__ == "__main__":
    unittest.main()
