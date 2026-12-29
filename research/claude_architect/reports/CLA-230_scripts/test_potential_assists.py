#!/usr/bin/env python3
"""Unit tests for potential_assists.py (CLA-230).

NOT EXECUTED in the session that wrote them (the runner refuses python3).
Golden values in tests/expected_*.jsonl were produced by the jq stage programs
(stage1..stage5 *.jq) on the fixtures in tests/. Hand-computed values are
marked "hand" and were checked against the jq output.

Run from this folder:  python3 -m unittest test_potential_assists -v
"""
import copy
import glob
import json
import os
import unittest

import potential_assists as pa

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))


def jl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def js(path):
    with open(path) as fh:
        return json.load(fh)


def fx(name):
    path = os.path.join(T, name)
    return js(path) if name.endswith(".json") else jl(path)


class Base(unittest.TestCase):
    def assertSame(self, got, exp, path="$", tol=1e-9):
        """Deep equality with a float tolerance; ints and floats compare by value."""
        if isinstance(exp, bool) or isinstance(got, bool) or exp is None or got is None:
            self.assertEqual(got, exp, path)
        elif isinstance(exp, (int, float)):
            self.assertIsInstance(got, (int, float), path)
            self.assertAlmostEqual(got, exp, delta=tol, msg=path)
        elif isinstance(exp, dict):
            self.assertIsInstance(got, dict, path)
            self.assertEqual(sorted(got), sorted(exp), path)
            for k in exp:
                self.assertSame(got[k], exp[k], path + "." + k, tol)
        elif isinstance(exp, list):
            self.assertIsInstance(got, list, path)
            self.assertEqual(len(got), len(exp), path)
            for i, (g, e) in enumerate(zip(got, exp)):
                self.assertSame(g, e, "%s[%d]" % (path, i), tol)
        else:
            self.assertEqual(got, exp, path)


def fixture_state(cutoff):
    return pa.build_state(fx("fixture_pg.jsonl"), fx("fixture_an.jsonl"), cutoff)


def fixture_shadow():
    pred = fx("fixture_pred.json")
    state = fixture_state(pred["date"])
    weights = js(os.path.join(HERE, "ref_weights.json"))
    return pa.shadow_rows(state, weights, pred, [fx("fixture_scoreboard.json")],
                          generated_at_utc="TEST")


def strip_time(rows):
    return [{k: v for k, v in r.items() if k != "generated_at_utc"} for r in rows]


class TestHelpers(Base):
    def test_r4(self):
        self.assertEqual(pa.r4(None), None)
        self.assertAlmostEqual(pa.r4(0.12344), 0.1234, delta=1e-12)
        self.assertAlmostEqual(pa.r4(0.12346), 0.1235, delta=1e-12)
        self.assertAlmostEqual(pa.r4(-0.12346), -0.1235, delta=1e-12)

    def test_name_keys(self):
        self.assertEqual(pa.player_key("Sam Shooter Jr."), "samshooterjr")
        self.assertEqual(pa.player_key_nosuffix("Sam Shooter Jr."), "samshooter")
        self.assertEqual(pa.kalshi_player_key("Sam Shooter Jr."), "SSHOOTER")
        self.assertEqual(pa.kalshi_player_key("Josh Giddey"), "JGIDDEY")          # real ticker key
        self.assertEqual(pa.kalshi_player_key("Shai Gilgeous-Alexander"), "SGILGEOUSALEXANDER")
        self.assertEqual(pa.kalshi_player_key("Trey Murphy III"), "TMURPHY")

    def test_ticker_player_key(self):
        # real tickers from the CLA-140 panels
        self.assertEqual(pa.ticker_player_key("KXNBAASTPROT-26DEC21CHIMIA-CHIJGIDDEY3-4"), "JGIDDEY")
        self.assertEqual(pa.ticker_player_key("KXNBAAST-26DEC03UTAPOR-UTAKGEORGE3-8"), "KGEORGE")
        self.assertEqual(pa.ticker_player_key("KXNBAASTPROT-26DEC21DENLAC-LACDGARLAND10-4"), "DGARLAND")
        # position code in place of a jersey number
        self.assertEqual(pa.ticker_player_key("KXNBAASTPROT-26DEC21DENLAC-LACMSTRUSSF-2"), "MSTRUS")
        self.assertEqual(pa.ticker_player_key("KXNBAAST-26DEC03"), None)
        self.assertEqual(pa.ticker_player_key("KXNBAASTPROT-26DEC21CHIMIA-CHIJGIDDEY3-4"),
                         pa.kalshi_player_key("Josh Giddey"))

    def test_pacific_date(self):
        self.assertEqual(pa.pacific_date("2026-12-28T02:00Z"), "2026-12-27")
        self.assertEqual(pa.pacific_date("2026-12-27T20:30Z"), "2026-12-27")
        self.assertEqual(pa.pacific_date("2026-11-13T03:00Z"), "2026-11-12")


class TestStage1(Base):
    def test_network_fixture(self):
        got = [r for game in fx("fixture_ev.jsonl") for r in pa.assist_network(game)]
        self.assertSame(got, fx("expected_an_fixture.jsonl"))

    def test_network_hand(self):
        game = fx("fixture_ev.jsonl")[0]
        got = {r["id"]: r["tg"] for r in pa.assist_network(game)}
        # hand: p1 assists two threes by s1 and one layup by s2; the unassisted make,
        # the miss and the substitution add nothing
        self.assertEqual(got, {"p1": {"s1": {"a3": 2}, "s2": {"a2": 1}}, "p2": {"s3": {"a2": 1}}})


class TestStage2(Base):
    def test_targets_fixture(self):
        got = pa.walkforward_targets(fx("fixture_pg.jsonl"), fx("fixture_an.jsonl"))
        self.assertSame(got, fx("expected_tgt_fixture.jsonl"))

    def test_targets_hand(self):
        rows = pa.walkforward_targets(fx("fixture_pg.jsonl"), fx("fixture_an.jsonl"))
        self.assertEqual([r["g"] for r in rows], ["g09", "g10", "g11"])   # 8 prior games needed
        g10, g11 = rows[1], rows[2]
        # hand, game 10: the 60% target (p2) sits tonight but played the previous game
        self.assertAlmostEqual(g10["prev"]["tos"], 0.0, delta=1e-12)
        self.assertAlmostEqual(g10["real"]["tos"], 0.6, delta=1e-12)
        # hand, game 11: p2 (27 of 50 prior assists) missed game 10; p4 (10 of 50) sits tonight
        self.assertAlmostEqual(g11["prev"]["tos"], 0.54, delta=1e-12)
        self.assertAlmostEqual(g11["real"]["tos"], 0.20, delta=1e-12)
        self.assertAlmostEqual(g11["top1"], 0.54, delta=1e-12)
        self.assertAlmostEqual(g11["hhi"], 0.3752, delta=1e-12)      # .54^2+.06^2+.2^2+.2^2
        # hand: league 3P% 7/24, p2 (27+50*7/24)/122, p6 (3+50*7/24)/58, twos 0.5
        pa_total = 27 / ((27 + 50 * 7 / 24) / 122) + 3 / ((3 + 50 * 7 / 24) / 58) + 20 + 20
        self.assertAlmostEqual(g11["xc_all"], 50 / pa_total, delta=1e-12)

    def test_no_lookahead(self):
        """Changing tonight's box line must not change tonight's `prev` features."""
        pg = fx("fixture_pg.jsonl")
        base = pa.walkforward_targets(pg, fx("fixture_an.jsonl"))[-1]
        alt_pg = copy.deepcopy(pg)
        for r in alt_pg:
            if r["g"] == "g11":
                r["ast"], r["tpm"], r["tpa"], r["fgm"], r["fga"] = 0, 0, 9, 0, 15
        alt_an = [r for r in fx("fixture_an.jsonl") if r["g"] != "g11"]
        alt = pa.walkforward_targets(alt_pg, alt_an)[-1]
        for k in ("Apbp", "ntg", "top1", "hhi", "xc_all", "prev", "tg3"):
            self.assertSame(alt[k], base[k], k)


class TestStage3(Base):
    def check_state(self, cutoff, expected_file):
        got = pa.state_to_rows(fixture_state(cutoff))
        exp = fx(expected_file)
        key = lambda r: (r["kind"], r.get("team") if r["kind"] == "team" else r.get("id") or "")
        self.assertSame(sorted(got, key=key), sorted(exp, key=key))

    def test_state_fixture(self):
        self.check_state("2026-11-13", "expected_state_fixture.jsonl")

    def test_state_fixture_earlier_cutoff(self):
        self.check_state("2026-11-11", "expected_state_fixture_20261111.jsonl")

    def test_state_hand(self):
        s = fixture_state("2026-11-13")["players"]["p1"]
        self.assertAlmostEqual(s["m20"], 5.0, delta=1e-12)
        self.assertAlmostEqual(s["pa20"], 3 * 20 / 8 + 10 / 6 + 10 / 4, delta=1e-9)   # 11.6667
        self.assertAlmostEqual(s["conv20"], 5 / (3 * 20 / 8 + 10 / 6 + 10 / 4), delta=1e-9)
        self.assertAlmostEqual(s["luck20"], 0.0, delta=1e-9)   # teammates shot at their own rates
        self.assertAlmostEqual(s["a2p"], 55 / (55 + 110 + 0.44 * 22 + 22), delta=1e-12)
        self.assertEqual([x["j"] for x in s["tg"]], ["p2", "p3", "p4", "p6"])
        self.assertEqual(fixture_state("2026-11-13")["teams"]["AAA"]["played"],
                         ["p1", "p2", "p3", "p5", "p6"])

    def test_cutoff_excludes_slate_day(self):
        early = fixture_state("2026-11-11")
        self.assertEqual(early["league"]["last_d"], "2026-11-10")
        self.assertEqual(early["players"]["p1"]["np"], 10)

    def test_roundtrip(self):
        state = fixture_state("2026-11-13")
        self.assertSame(pa.state_from_rows(pa.state_to_rows(state)), state)


class TestStage4(Base):
    def test_shadow_fixture(self):
        got = {r["player_id"]: r for r in strip_time(fixture_shadow())}
        exp = {r["player_id"]: r for r in strip_time(fx("expected_shadow_fixture.jsonl"))}
        self.assertEqual(sorted(got), sorted(exp))
        for pid in exp:
            self.assertSame(got[pid], exp[pid], pid)

    def test_never_acts(self):
        for r in fixture_shadow():
            self.assertEqual(r["schema_version"], "cla230.nba03.v1")
            self.assertEqual(r["mode"], "shadow")
            self.assertIs(r["promoted"], False)
            self.assertEqual(r["action"], "NONE")
            self.assertEqual(r["leg_adjust_pp"], 0)
            self.assertEqual(r["max_stake_change_usd"], 0)

    def test_shadow_hand(self):
        rows = {r["player_id"]: r for r in fixture_shadow()}
        p1 = rows["p1"]
        self.assertEqual(p1["status"], "OK")
        self.assertEqual((p1["opponent"], p1["home_away"]), ("BBB", "home"))
        # hand: p4 (10 of 55) missed the last game on disk; p2 Out (30) + p6 off roster (3)
        self.assertAlmostEqual(p1["targets"]["tos_prev"], 0.1818, delta=1e-9)
        self.assertAlmostEqual(p1["targets"]["tos_out"], 0.6, delta=1e-9)
        self.assertAlmostEqual(p1["targets"]["tos_dtd"], 0.2182, delta=1e-9)
        self.assertEqual(p1["flags"], ["PA_TGT_OUT", "PA_TGT_CONCENTRATED", "PA_STALE_STATE",
                                       "PA_LOW_SAMPLE"])
        self.assertEqual(p1["team_games_missing"], 1)        # AAA at CCC is not in the state
        self.assertEqual(rows["q1"]["team_games_missing"], 0)
        self.assertEqual({pid: r["status"] for pid, r in rows.items()},
                         {"p1": "OK", "p2": "PLAYER_OUT", "p3": "NO_ASSIST_HISTORY",
                          "p4": "NO_ASSIST_HISTORY", "p9": "NO_HISTORY", "q1": "NO_HISTORY"})
        self.assertEqual(rows["p2"]["kalshi_player_key"], "SSHOOTER")

    def test_rung_regions(self):
        p1 = {r["player_id"]: r for r in fixture_shadow()}["p1"]
        # m20 = 5: floors are k <= 4, ceilings 7 <= k <= 14, rung 6 is in neither region
        self.assertEqual([(x["k"], x["region"], x["side"]) for x in p1["rungs"]],
                         [(2, "floor", "yes"), (4, "floor", "yes"), (8, "ceiling", "no"),
                          (10, "ceiling", "no"), (12, "ceiling", "no"), (14, "ceiling", "no")])
        for x in p1["rungs"]:
            self.assertTrue(0.0 < x["p_ref"] < 1.0)
        # production comparators from the fixture pmf (hand): P(>=2) = 1 - .01 - .04
        self.assertAlmostEqual(p1["rungs"][0]["prod_p"], 0.95, delta=1e-9)
        self.assertAlmostEqual(p1["rungs"][2]["prod_p"], 0.87, delta=1e-9)   # P(<8)

    def test_only_ok_rows_carry_rungs(self):
        for r in fixture_shadow():
            if r["status"] != "OK":
                self.assertEqual(r["rungs"], [])

    def test_out_beats_no_history(self):
        pred = copy.deepcopy(fx("fixture_pred.json"))
        pred["players"]["new guy"]["injury_effective_status"] = "Out"
        state = fixture_state(pred["date"])
        rows = pa.shadow_rows(state, js(os.path.join(HERE, "ref_weights.json")), pred, [], "TEST")
        self.assertEqual({r["player_id"]: r["status"] for r in rows}["p9"], "PLAYER_OUT")

    def test_consumer_helpers(self):
        rows = fixture_shadow()
        idx = pa.index_feed(rows)
        row = idx["by_kalshi"][("2026-11-13", "PPASSER")]
        self.assertEqual(row["player_id"], "p1")
        self.assertIs(idx["by_name"][("2026-11-13", "samshooter")], idx["by_id"][("2026-11-13", "p2")])
        note = pa.audit_note(row, 2, "yes")
        self.assertIn("ref 0.939", note)
        self.assertIn("PA_TGT_OUT", note)
        self.assertIsNone(pa.audit_note(idx["by_id"][("2026-11-13", "p2")], 2, "yes"))  # not OK


class TestStage5(Base):
    def test_pm_fixture(self):
        got = pa.postmortem_rows(fixture_state("2026-11-11"), fx("fixture_pg.jsonl"))
        self.assertSame(got, fx("expected_pm_fixture.jsonl"))

    def test_pm_hand(self):
        state = fixture_state("2026-11-11")
        pg = copy.deepcopy(fx("fixture_pg.jsonl"))
        for r in pg:
            if r["g"] == "g11" and r["id"] == "p1":
                r["ast"] = 3
                r["c"]["3m"] = 2          # teammates make 2 of 20 threes instead of 8
        row = [r for r in pa.postmortem_rows(state, pg) if r["player_id"] == "p1"][0]
        # hand: shares .375/.1667/.25; makes 2/6/4 -> 0.75+1+1 = 2.75; attempts -> 3+1+1 = 5
        self.assertAlmostEqual(row["exp_assists_at_makes"], 2.75, delta=1e-9)
        self.assertAlmostEqual(row["exp_assists_at_attempts"], 5.0, delta=1e-9)
        self.assertAlmostEqual(row["pm_vol"], 0.0, delta=1e-9)
        self.assertAlmostEqual(row["pm_conv"], -2.25, delta=1e-9)
        self.assertAlmostEqual(row["pm_share"], 0.25, delta=1e-9)
        self.assertEqual(row["pm_class"], "conversion")
        self.assertAlmostEqual(row["tos_real"], 0.2, delta=1e-9)   # p4 sat out game 11

    def test_pm_identity(self):
        for r in pa.postmortem_rows(fixture_state("2026-11-11"), fx("fixture_pg.jsonl")):
            total = r["pm_vol"] + r["pm_conv"] + r["pm_share"] + r["pm_base"]
            self.assertAlmostEqual(total, r["pm_total"], delta=2.5e-4)   # four rounded terms


PG140 = os.path.join(HERE, "..", "CLA-140_scripts", "pg140.jsonl")
AN230 = os.path.join(HERE, "an230.jsonl")
PRED = os.path.join(REPO, "data", "predictions", "nba_2026-12-27.json")


@unittest.skipUnless(os.path.exists(PG140) and os.path.exists(AN230), "real extracts not on disk")
class TestRealData(Base):
    """Row-for-row parity with the jq run on the real 2026-27 extracts."""

    def test_state_parity_dec25(self):
        got = pa.state_to_rows(pa.build_state(jl(PG140), jl(AN230), "2026-12-25"))
        exp = jl(os.path.join(T, "state_parity_20261225.jsonl"))
        key = lambda r: (r["kind"], r.get("team") if r["kind"] == "team" else r.get("id") or "")
        self.assertSame(sorted(got, key=key), sorted(exp, key=key))

    def test_targets_parity(self):
        got = pa.walkforward_targets(jl(PG140), jl(AN230))
        self.assertSame(got, jl(os.path.join(HERE, "tgt230.jsonl")))

    def test_postmortem_parity_dec25(self):
        state = pa.state_from_rows(jl(os.path.join(T, "state_parity_20261225.jsonl")))
        self.assertSame(pa.postmortem_rows(state, jl(PG140)),
                        jl(os.path.join(HERE, "postmortem_nba03_20261225.jsonl")))

    @unittest.skipUnless(os.path.exists(PRED), "production forecast file not on disk")
    def test_shadow_parity_dec27(self):
        state = pa.state_from_rows(jl(os.path.join(HERE, "state230_20261227.jsonl")))
        boards = [js(p) for p in sorted(glob.glob(
            os.path.join(REPO, "data", "raw", "nba_v2", "scoreboard", "2026-12-*.json")))]
        got = pa.shadow_rows(state, js(os.path.join(HERE, "ref_weights.json")), js(PRED), boards, "T")
        exp = jl(os.path.join(HERE, "shadow_nba03_20261227.jsonl"))
        got = {r["player_name"] + "|" + r["team"]: r for r in strip_time(got)}
        exp = {r["player_name"] + "|" + r["team"]: r for r in strip_time(exp)}
        self.assertEqual(sorted(got), sorted(exp))
        for k in exp:
            self.assertSame(got[k], exp[k], k)


if __name__ == "__main__":
    unittest.main()
