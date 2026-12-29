#!/usr/bin/env python3
"""Unit-test examples for pp1_toi_share.py (CLA-242, PP1 time-on-ice share, shadow only).

NOT EXECUTED in the research runner (python3 is refused there). Run from this folder:
    python3 -m unittest test_pp1_toi_share -v
GoldenParity compares the port with the jq outputs in tests/ (skipped when a file is missing).
Examples needs no fixture file.
"""
import json
import math
import os
import tempfile
import unittest

import pp1_toi_share as p

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(HERE, "tests")
A_NAMES = ["Adam One", "Bo Two", "Cy Three", "Dan Four", "Ed Five", "Flo Six"]
TS0 = p.from_iso("2026-12-27T23:00:00Z")
OUTCOME = {"pp_sec": 100, "team_pp_sec": 200, "pp_share": 0.5, "points": 1, "goals": 0, "assists": 1, "sog": 2,
           "toi_sec": 1000}


# ------------------------------------------------------------------ builders
def skaters(team, spec):
    return [{"id": i, "nm": nm, "pos": "C", "t": team, "toi": 900, "pp": pp, "sh": 0, "g": 0, "a": 0, "s": 1}
            for (i, nm, pp) in spec]


def aaa(pps):
    return [("A%d" % (i + 1), A_NAMES[i], pp) for i, pp in enumerate(pps)]


def game(gid, start, home_spec, away_spec=(("B1", "Zed Nine", 50),), home="AAA", away="BBB"):
    ts = p.from_iso(start[0:16] + ":00Z")
    return {"gid": gid, "start": start, "ts": ts,
            "teams": [{"ha": "home", "ab": home, "sc": 1}, {"ha": "away", "ab": away, "sc": 0}],
            "P": skaters(home, home_spec) + skaters(away, away_spec), "d": p.pt_date(ts)}


def three():
    """Team AAA: team PP seconds are 500 / 5 = 100 in every game; Ed Five plays 50, 50, 80."""
    return [game("G1", "2026-11-01T23:00Z", aaa([100, 100, 100, 100, 50, 50])),
            game("G2", "2026-11-02T23:00Z", aaa([100, 100, 100, 100, 50, 50])),
            game("G3", "2026-11-03T23:00Z", aaa([100, 100, 100, 100, 80, 20]))]


def target(**over):
    row = {"tg": 1, "d": "2026-11-05", "t": "AAA", "opp": "BBB", "start": "2026-11-05T23:00Z", "eid": "E9",
           "nm": "Ed Five"}
    row.update(over)
    return row


def mk_f(**over):
    f = {"nt": 12, "na": 12, "sh10": 0.5, "sh3": 0.5, "shl": 0.5, "sha": 0.5, "rk5": 3,
         "unit5": ["1", "2", "3", "4", "5"], "d5": 5, "sd10": 0.1, "n45": 8, "tpp10": 250.0, "otppa10": 250.0,
         "pt10": 0.8, "g10": 0.3, "s10": 2.5, "toi10": 1100.0, "ppf10": 0.12, "lts": TS0 - 2 * 86400,
         "ld": "2026-12-25", "ltts": TS0 - 2 * 86400, "ltd": "2026-12-25", "sched10": 10, "cov10": 10,
         "miss_recent": 0}
    f.update(over)
    return f


def b_target(f, **over):
    row = {"tg": 1, "d": "2026-12-27", "g": "2026020613", "nid": "8470001", "nm": "Test Player", "t": "EDM",
           "opp": "CBJ", "gen": "2026-12-27T08:00:58+00:00", "fa": "2026-12-26", "pm": 0.9,
           "pp": [0.4, 0.35, 0.2, 0.05], "sm": 2.5, "eid": "401893006", "start": "2026-12-27T23:00Z", "ha": "away",
           "ts": TS0, "nk": "TPLAYER", "k": "testplayer", "id": "77", "pos": "C", "mt": "team", "pt": "EDM", "f": f}
    row.update(over)
    return row


def one(f, **over):
    """One player shadow row from one stage-B target row."""
    return p.stage_c([b_target(f, **over)])[0]


def leg(**over):
    row = {"src": "ft_test", "leg": "KXNHLPTS-26DEC27EDMCBJ-EDMTPLAYER77-2:no",
           "ticker": "KXNHLPTS-26DEC27EDMCBJ-EDMTPLAYER77-2", "side": "no", "rung": 2, "team": "EDM",
           "slate_date": "2026-12-27", "tip": "2026-12-27T15:00:00-08:00", "logged_at": "2026-12-27T09:00:00-08:00",
           "ask": 0.90, "bid": 0.87, "mid": 0.885, "cal_p": 0.9, "model_p": 0.88, "result": None}
    row.update(over)
    return row


def pm_leg(**over):
    row = {"src": "ft_dec26", "slate_date": "2026-12-26", "ticker": "T", "leg": "T:no", "series": "KXNHLPTS",
           "side": "no", "rung": 2, "ask": 0.9, "mid": 0.89, "result": 0, "player_name": "X", "team": "EDM",
           "pp_class": "PP2", "pp_role_change": "none", "pp_share_l10": 0.5, "p_first_unit_tonight": 0.5,
           "outcome_pp_share": 0.5, "outcome_team_pp_sec": 300, "outcome_stat": 2, "exposure_group": None,
           "leg_tags": []}
    row.update(over)
    return row


# ------------------------------------------------------------------ golden parity with the jq outputs
class GoldenParity(unittest.TestCase):
    NEEDS = {"a": ["fixture_espn_summary.json"], "b": ["fixture_games.jsonl", "fixture_slate_inputs.jsonl"],
             "c": ["out_stage_b.jsonl"], "d": ["out_stage_c.jsonl", "fixture_leg_in.jsonl"],
             "e": ["out_stage_d.jsonl", "out_stage_c.jsonl", "fixture_slip_in.jsonl"], "f": ["out_stage_d.jsonl"]}

    def _check(self, stage):
        golden = "out_stage_%s.jsonl" % stage
        for name in self.NEEDS[stage] + [golden]:
            if not os.path.exists(os.path.join(TESTS, name)):
                self.skipTest("fixture file missing: tests/" + name)
        got = [json.loads(p.dumps(r)) for r in p.run_fixture_stage(stage, TESTS)]
        want = p.read_jsonl(os.path.join(TESTS, golden))
        self.assertIsNone(p.compare_rows(stage, got, want))
        return got

    def test_stage_a_extract(self):
        self._check("a")

    def test_stage_b_asof(self):
        for r in self._check("b"):
            if r.get("f") and r["f"].get("lts") is not None:
                self.assertLess(r["f"]["lts"], r["ts"])  # no row sees its own game or a later one

    def test_stage_c_shadow(self):
        for r in self._check("c"):
            self.assertEqual(p.validate_player_row(r), [])

    def test_stage_d_legs(self):
        for r in self._check("d"):
            self.assertEqual(p.validate_leg_row(r), [])

    def test_stage_e_slips(self):
        for r in self._check("e"):
            self.assertEqual((r["action"], r["promoted"], r["max_stake_change_usd"]), ("NONE", False, 0))

    def test_stage_f_postmortem(self):
        self._check("f")

    def test_selftest_entry_point(self):
        names = {n for v in self.NEEDS.values() for n in v} | {"out_stage_%s.jsonl" % s for s in "abcdef"}
        missing = sorted(n for n in names if not os.path.exists(os.path.join(TESTS, n)))
        if missing:
            self.skipTest("fixture file missing: tests/" + missing[0])
        self.assertEqual(p.selftest(TESTS), [])


# ------------------------------------------------------------------ self-contained examples
class Examples(unittest.TestCase):
    def test_share_arithmetic_three_games(self):
        rows = p.stage_b(three(), [target()])
        self.assertEqual(len(rows), 22)  # 3 games x 7 skaters + 1 target
        t = rows[-1]
        f = t["f"]
        self.assertEqual((t["mt"], t["id"], t["k"], t["nk"]), ("team", "A5", "edfive", "EFIVE"))
        self.assertEqual((f["na"], f["nt"], f["rk5"], f["d5"], f["n45"]), (3, 3, 5, 3, 3))
        self.assertAlmostEqual(f["sh10"], 180 / 300)  # (50 + 50 + 80) / (100 + 100 + 100)
        self.assertAlmostEqual(f["shl"], 0.8)
        self.assertAlmostEqual(f["sh3"], 0.6)
        self.assertAlmostEqual(f["sha"], 0.6)
        self.assertAlmostEqual(f["tpp10"], 100.0)
        self.assertAlmostEqual(f["otppa10"], 100.0)
        self.assertAlmostEqual(f["sd10"], math.sqrt(0.03))
        self.assertAlmostEqual(f["ppf10"], 180 / 2700)
        self.assertEqual(f["unit5"], ["A1", "A2", "A3", "A4", "A5"])
        self.assertEqual((f["ld"], f["ltd"]), ("2026-11-03", "2026-11-03"))
        h = [r for r in rows if r.get("gid") == "G3" and r["id"] == "A5"][0]
        self.assertEqual((h["f"]["na"], h["y"]["pp"], h["ha"], h["o"]), (2, 80, "home", "BBB"))
        self.assertAlmostEqual(h["f"]["sh10"], 0.5)  # the row for game 3 sees games 1 and 2 only
        self.assertAlmostEqual(h["y"]["tpp"], 100.0)

    def test_null_share_when_team_pp_seconds_below_one(self):
        g = [game("G1", "2026-11-01T23:00Z", aaa([0] * 6), away_spec=(("B1", "Zed Nine", 0),))]
        t = p.stage_b(g, [target()])[-1]
        self.assertEqual(t["f"]["na"], 1)
        for k in ("sh10", "sh3", "shl", "sha", "sd10"):
            self.assertIsNone(t["f"][k])
        row = p.stage_c([t])[0]
        self.assertEqual((row["pp_class"], row["status"], row["pp_role_change"]), ("unknown", "THIN_SAMPLE", None))

    def test_rank_over_last_five_tie_broken_by_id_string(self):
        spec = [("10", "Ten Player", 100), ("9", "Nine Player", 100), ("3", "Three Player", 50),
                ("4", "Four Player", 40), ("5", "Five Player", 30), ("6", "Six Player", 20)]
        st = p.State([game("G1", "2026-11-01T23:00Z", spec)])
        asof = p.from_iso("2026-11-05T23:00:00Z")
        feats = lambda pid: p.asof_features(st, "AAA", "BBB", pid, asof, "2026-11-05")
        self.assertEqual(feats("10")["rk5"], 1)  # "10" sorts before "9" as a string
        self.assertEqual(feats("9")["rk5"], 2)
        self.assertEqual(feats("6")["rk5"], 6)
        self.assertEqual(feats("9")["unit5"], ["10", "3", "4", "5", "9"])
        self.assertEqual((feats("77")["rk5"], feats("77")["na"]), (99, 0))

    def test_class_cuts_exact(self):
        self.assertEqual(p.pp_class({"na": 5, "sh10": 0.45, "rk5": 5}), "PP1")
        self.assertEqual(p.pp_class({"na": 5, "sh10": 0.4499, "rk5": 1}), "PP2")
        self.assertEqual(p.pp_class({"na": 5, "sh10": 0.60, "rk5": 6}), "PP2")  # share alone is not enough
        self.assertEqual(p.pp_class({"na": 5, "sh10": 0.15, "rk5": 9}), "PP2")
        self.assertEqual(p.pp_class({"na": 5, "sh10": 0.1499, "rk5": 9}), "noPP")

    def test_class_needs_five_prior_games(self):
        self.assertEqual(p.pp_class({"na": 4, "sh10": 0.9, "rk5": 1}), "unknown")
        self.assertEqual(p.pp_class({"na": 5, "sh10": 0.9, "rk5": 1}), "PP1")
        self.assertEqual(p.pp_class({"na": 9, "sh10": None, "rk5": 1}), "unknown")

    def test_role_change_at_exactly_a_quarter(self):
        self.assertEqual(p.role_change("PP1", 0.25), "up")
        self.assertEqual(p.role_change("PP1", -0.25), "down")
        self.assertEqual(p.role_change("PP2", 0.2499), "none")
        self.assertIsNone(p.role_change("unknown", 0.5))
        self.assertIsNone(p.role_change("PP1", None))
        up = one(mk_f(shl=0.75))  # 0.75 - 0.50 is exactly 0.25
        self.assertEqual((up["pp_class"], up["pp_role_change"], up["status"]), ("PP1", "up", "OK"))
        self.assertEqual(up["flags"], ["PP1", "ROLE_UP"])
        self.assertEqual(up["advisory"]["no_ceiling"], "CAUTION")
        self.assertEqual(up["exposure_group"], "nhl:pp1:2026-12-27:EDM")
        self.assertEqual(up["pp1_unit_key"], "EDM:1-2-3-4-5")
        down = one(mk_f(shl=0.25))
        self.assertEqual((down["pp_role_change"], down["advisory"]["yes_floor"]), ("down", "CAUTION"))
        self.assertIn("ROLE_DOWN", down["flags"])
        self.assertEqual(one(mk_f(shl=0.7499))["pp_role_change"], "none")

    def test_star_tag_at_080(self):
        star = one(mk_f(sh10=0.80, sh3=0.80, shl=0.80))
        self.assertIn("STAR_SHARE", star["flags"])
        self.assertEqual(star["advisory"]["yes_floor"], "PREFER")
        self.assertNotIn("STAR_SHARE", one(mk_f(sh10=0.7999, sh3=0.7999, shl=0.7999))["flags"])
        stale = one(mk_f(sh10=0.80, sh3=0.80, shl=0.80, lts=TS0 - 5 * 86400))
        self.assertEqual((stale["status"], stale["advisory"]["yes_floor"]), ("OK_STALE", "NEUTRAL"))
        self.assertIn("STALE_FEATURE", stale["flags"])

    def test_lookahead_guard_excludes_game_at_asof(self):
        rows = p.stage_b(three(), [target(d="2026-11-03", start="2026-11-03T23:00Z")])
        t = rows[-1]
        self.assertEqual((t["f"]["na"], t["f"]["ld"]), (2, "2026-11-02"))  # game 3 starts at asof: excluded
        self.assertAlmostEqual(t["f"]["sh10"], 0.5)
        for r in rows:
            if r["f"]["lts"] is not None:
                self.assertLess(r["f"]["lts"], r["ts"])

    def test_accent_folding(self):
        self.assertEqual(p.pkey("Tim Stützle"), p.pkey("Tim Stutzle"))
        self.assertEqual(p.pkey("Tim Stützle"), "timstutzle")
        self.assertEqual(p.nkey("Tim Stützle"), "TSTUTZLE")
        self.assertEqual(p.pkey("Alexis Lafrenière"), "alexislafreniere")
        self.assertEqual(p.pkey("Juraj Slafkovský"), "jurajslafkovsky")
        self.assertEqual(p.nkey("Oskar Bäck"), "OBACK")
        self.assertEqual(p.nkey("Isac Lundeström"), "ILUNDESTROM")

    def test_nkey_initial_plus_rest(self):
        self.assertEqual(p.nkey("T.J. Oshie"), "TOSHIE")
        self.assertEqual(p.nkey("Jean-Gabriel Pageau"), "JPAGEAU")
        self.assertEqual(p.nkey("Ryan Nugent-Hopkins"), "RNUGENTHOPKINS")
        self.assertEqual(p.nkey("JJ Peterka"), "JPETERKA")
        self.assertEqual(p.nkey("Marc Del Gaizo"), "MDELGAIZO")

    def test_ticker_parsing_two_letter_team(self):
        t = p.parse_player_ticker("KXNHLPTS-26DEC01VGKLA-LAAKEMPE9-1")
        self.assertEqual((t["series"], t["team"], t["opp"], t["key"], t["rung"]), ("KXNHLPTS", "LA", "VGK", "AKEMPE", 1))
        t = p.parse_player_ticker("KXNHLGOAL-26DEC26NJBUF-NJJHUGHES86-1")
        self.assertEqual((t["team"], t["opp"], t["key"]), ("NJ", "BUF", "JHUGHES"))
        t = p.parse_player_ticker("KXNHLPTS-26DEC03WSHEDM-EDMLDRAISAITL29-3")
        self.assertEqual((t["team"], t["opp"], t["key"], t["rung"]), ("EDM", "WSH", "LDRAISAITL", 3))
        self.assertIsNone(p.parse_player_ticker("KXNHLPTS-26DEC01XXXYYY-XXXABC1-1"))
        self.assertEqual(p.leg_code_key("KXNHLPTS-26DEC27EDMCBJ-EDMCMCDAVID97-1", "EDM"), "CMCDAVID")
        self.assertEqual(p.leg_code_key("KXNHLPTS-26DEC01VGKLA-LAAKEMPE9-1", "LA"), "AKEMPE")

    def test_bin_edges(self):
        self.assertEqual(p.share_bin(0.0), 0)
        self.assertEqual(p.share_bin(0.0499), 0)
        self.assertEqual(p.share_bin(0.05), 1)
        self.assertEqual(p.share_bin(0.45), 5)
        self.assertEqual(p.share_bin(0.60), 6)
        self.assertEqual(p.share_bin(0.85), 9)
        self.assertEqual(p.share_bin(1.2), 9)
        self.assertAlmostEqual(p.blend({"sh10": 0.4, "sh3": 0.8}), 0.6)
        self.assertEqual(p.blend({"sh10": 0.4, "sh3": None}), 0.4)
        self.assertIsNone(p.blend({"sh10": None, "sh3": 0.8}))

    def test_first_unit_table_shrinkage(self):
        tb = {"n": 600, "c": {"1|6": [10, 9]}, "b": {"6": [30, 24]}}
        f = mk_f(sh10=0.6, sh3=0.6, rk5=1)
        p0 = (24 + 1) / (30 + 2)  # pooled bin rate with one pseudo-hit and one pseudo-miss
        self.assertAlmostEqual(p.first_unit_prob(tb, f), (9 + 20 * p0) / (10 + 20))
        self.assertAlmostEqual(p.first_unit_prob(tb, mk_f(sh10=0.6, sh3=0.6, rk5=7)), p0)  # empty cell -> bin rate
        self.assertAlmostEqual(p.first_unit_prob({"n": 600, "c": {}, "b": {}}, f), 0.5)

    def test_first_unit_min_train_gate(self):
        tb = {"n": 499, "c": {"1|6": [10, 9]}, "b": {"6": [30, 24]}}
        f = mk_f(sh10=0.6, sh3=0.6, rk5=1)
        self.assertIsNone(p.first_unit_prob(tb, f))
        self.assertIsNotNone(p.first_unit_prob(tb, f, min_train=20))
        self.assertIsNone(p.first_unit_prob(dict(tb, n=900), mk_f(na=4)))
        self.assertIsNone(p.first_unit_prob(None, f))
        row = one(mk_f())  # no history rows at all: the table is empty
        self.assertEqual((row["p_first_unit_tonight"], row["p_first_unit_train_n"]), (None, 0))

    def test_first_unit_table_uses_earlier_dates_only(self):
        hist = []
        for i in range(3):
            hist.append({"gid": "H%d" % i, "d": "2026-12-2%d" % i, "ts": TS0 - (7 - i) * 86400, "t": "EDM", "o": "CBJ",
                         "ha": "home", "id": "77", "nm": "Test Player", "k": "testplayer", "nk": "TPLAYER", "pos": "C",
                         "y": {"pp": 150, "tpp": 200, "toi": 1000, "g": 0, "a": 0, "s": 1},
                         "f": mk_f(lts=TS0 - 9 * 86400, ltts=TS0 - 9 * 86400)})
        rows = p.stage_c(hist + [b_target(mk_f())], min_train=2)
        self.assertEqual([r["p_first_unit_train_n"] for r in rows], [0, 1, 2, 3])
        self.assertEqual([r["source"] for r in rows], ["replay_game"] * 3 + ["slate_forecast"])
        self.assertIsNone(rows[1]["p_first_unit_tonight"])  # one earlier row is under min_train
        self.assertAlmostEqual(rows[3]["p_first_unit_tonight"], p.r4((3 + 20 * (4 / 5)) / 23))
        self.assertEqual(rows[0]["outcome"]["pp_share"], 0.75)

    def test_shadow_row_blocks(self):
        row = one(mk_f())
        self.assertEqual((row["schema_version"], row["source"], row["start_utc"]),
                         ("cla242.nhl04.v1", "slate_forecast", "2026-12-27T23:00:00Z"))
        self.assertAlmostEqual(row["prod"]["p_pts_ge1"], 0.6)
        self.assertAlmostEqual(row["prod"]["p_pts_ge2"], 0.25)
        self.assertAlmostEqual(row["prod"]["p_pts_ge3"], 0.05)
        self.assertAlmostEqual(row["features"]["exp_team_pp_sec"], 250.0)
        self.assertAlmostEqual(row["features"]["exp_player_pp_sec"], 125.0)
        self.assertAlmostEqual(row["coverage"]["feature_age_days"], 2.0)
        self.assertEqual(row["advisory"], {"no_ceiling": "NEUTRAL", "yes_floor": "NEUTRAL", "provenance": "LADDER_ONLY_RISK"})
        self.assertIn("LOW_COVERAGE", one(mk_f(sched10=10, cov10=4))["flags"])
        self.assertIn("ROLE_UNSTABLE", one(mk_f(sd10=0.20))["flags"])
        self.assertEqual(one(mk_f(sh10=0.05, sh3=0.05, shl=0.05, rk5=12))["advisory"]["provenance"], "OK")

    def test_schedule_coverage(self):
        sched = [{"sch": 1, "d": "2026-11-0%d" % i, "h": "AAA", "a": "BBB"} for i in (1, 2, 3, 4)]
        t = p.stage_b(three()[:2], sched + [target()])[-1]
        self.assertEqual((t["f"]["sched10"], t["f"]["cov10"], t["f"]["miss_recent"]), (4, 2, 2))
        row = p.stage_c([t])[0]
        self.assertIn("TEAM_GAMES_MISSING", row["flags"])
        self.assertEqual(row["coverage"]["team_games_missing"], 2)

    def test_target_matching_modes(self):
        g = three()
        other = p.stage_b(g, [target(t="CCC")])[-1]
        self.assertEqual((other["mt"], other["pt"], other["f"]["na"]), ("other_team", "AAA", 0))
        moved = p.stage_c([other])[0]
        self.assertEqual((moved["status"], moved["flags"], moved["pp1_unit_key"]), ("NO_HISTORY", ["TEAM_CHANGED"], None))
        by_code = p.stage_b(g, [target(nm=None, nk="EFIVE")])[-1]
        self.assertEqual((by_code["mt"], by_code["id"], by_code["nm"], by_code["k"]), ("team_nk", "A5", "Ed Five", "edfive"))
        none = p.stage_b(g, [target(nm="Nobody Here")])[-1]
        self.assertEqual((none["mt"], none["id"], none["f"]), ("none", None, None))
        self.assertEqual(p.stage_c([none])[0]["status"], "NO_NAME_MATCH")
        twins = [game("G1", "2026-11-01T23:00Z", aaa([100, 100, 100, 100, 50, 50]) + [("A7", "Eli Five", 10)])]
        amb = p.stage_b(twins, [target(nm=None, nk="EFIVE")])[-1]
        self.assertEqual((amb["mt"], amb["id"]), ("ambiguous", None))
        self.assertEqual(p.stage_c([amb])[0]["status"], "AMBIGUOUS_NAME")
        self.assertEqual(p.stage_b(twins, [target()])[-1]["mt"], "team")  # a full name still resolves

    def test_stage_a_extract(self):
        keys = ["timeOnIce", "powerPlayTimeOnIce", "shortHandedTimeOnIce", "goals", "assists", "shotsTotal"]
        ath = lambda i, nm, stats: {"athlete": {"id": i, "displayName": nm, "position": {"abbreviation": "C"}}, "stats": stats}
        box = lambda ab, rows: {"team": {"abbreviation": ab}, "statistics": [
            {"name": "forwards", "keys": keys, "athletes": rows},
            {"name": "goalies", "keys": ["saves"], "athletes": [ath("G", "Goalie", ["30"])]}]}
        summ = {"header": {"id": "401", "competitions": [{
                    "date": "2026-11-01T23:00Z", "status": {"type": {"completed": True}},
                    "competitors": [{"homeAway": "home", "team": {"abbreviation": "AAA"}, "score": "3"},
                                    {"homeAway": "away", "team": {"abbreviation": "BBB"}, "score": "1"}]}]},
                "boxscore": {"players": [box("AAA", [ath("1", "Adam One", ["18:30", "2:05", "0:00", "1", "0", "3"]),
                                                     ath("2", "Scratch Guy", [])]),
                                         box("BBB", [ath("9", "Zed Nine", ["10:00", "", "1:10", "0", "2", "0"])])]}}
        row = p.stage_a(summ)
        self.assertEqual(list(row), ["gid", "start", "ts", "teams", "P", "d"])
        self.assertEqual((row["gid"], row["d"], len(row["P"])), ("401", "2026-11-01", 2))
        self.assertEqual(row["teams"][0], {"ha": "home", "ab": "AAA", "sc": 3})
        self.assertEqual(row["P"][0], {"id": "1", "nm": "Adam One", "pos": "C", "t": "AAA", "toi": 1110, "pp": 125,
                                       "sh": 0, "g": 1, "a": 0, "s": 3})
        self.assertEqual((row["P"][1]["pp"], row["P"][1]["sh"], row["P"][1]["a"]), (0, 70, 2))
        summ["header"]["competitions"][0]["status"]["type"]["completed"] = False
        self.assertIsNone(p.stage_a(summ))

    def test_box_grading_no_two_plus(self):
        pr = one(mk_f())
        pr["outcome"] = dict(OUTCOME, points=1)
        d = p.stage_d([pr], [leg()])[0]
        self.assertEqual((d["joined"], d["join_status"], d["kalshi_code_key"], d["stat"]), (True, "OK", "TPLAYER", "points"))
        self.assertEqual((d["box_result"], d["result"], d["result_source"], d["outcome_stat"]), (1, 1, "espn_box", 1))
        self.assertEqual(d["leg_tags"], ["NO_ON_PP1"])
        self.assertEqual(d["advisory_codes"], ["CHECK_PROB_SOURCE_HAS_PP_INPUT", "COUNT_AS_ONE_EXPOSURE"])
        self.assertAlmostEqual(d["width"], 0.03)
        self.assertIs(d["quote_before_start"], True)
        self.assertEqual(p.validate_leg_row(d), [])
        pr["outcome"] = dict(OUTCOME, points=2)
        self.assertEqual(p.stage_d([pr], [leg()])[0]["result"], 0)  # 2 points beats a NO 2+ leg
        pr["outcome"] = dict(OUTCOME, points=1)
        ledger = p.stage_d([pr], [leg(result=0)])[0]
        self.assertEqual((ledger["result"], ledger["result_source"], ledger["box_result"]), (0, "ledger", 1))
        ungraded = p.stage_d([one(mk_f())], [leg(tip=None)])[0]
        self.assertEqual((ungraded["result"], ungraded["result_source"], ungraded["quote_before_start"]), (None, None, None))

    def test_yes_leg_without_prot(self):
        pr = one(mk_f(sh10=0.80, sh3=0.80, shl=0.80))
        tk = "KXNHLPTS-26DEC27EDMCBJ-EDMTPLAYER77-1"
        d = p.stage_d([pr], [leg(side="yes", rung=1, ticker=tk, leg=tk + ":yes")])[0]
        self.assertIn("YES_NOT_PROT", d["leg_tags"])
        self.assertIn("YES_STAR_SHARE", d["leg_tags"])
        self.assertIn("YES_PLAYER_PROP_REQUIRES_PROT", d["advisory_codes"])
        self.assertIs(d["is_prot"], False)
        tk = "KXNHLPTSPROT-26DEC27EDMCBJ-EDMTPLAYER77-1"
        d = p.stage_d([pr], [leg(side="yes", rung=1, ticker=tk, leg=tk + ":yes")])[0]
        self.assertIs(d["is_prot"], True)
        self.assertNotIn("YES_NOT_PROT", d["leg_tags"])
        self.assertNotIn("YES_PLAYER_PROP_REQUIRES_PROT", d["advisory_codes"])

    def test_wide_quote_tag_at_exactly_five_cents(self):
        pr = one(mk_f())
        wide = p.stage_d([pr], [leg(ask=0.90, bid=0.85)])[0]
        self.assertAlmostEqual(wide["width"], 0.05)
        self.assertIn("WIDE_QUOTE", wide["leg_tags"])
        self.assertNotIn("WIDE_QUOTE", p.stage_d([pr], [leg(ask=0.90, bid=0.86)])[0]["leg_tags"])
        self.assertIsNone(p.stage_d([pr], [leg(bid=None)])[0]["width"])

    def test_stage_d_priority_ambiguity_and_missing_row(self):
        slate = one(mk_f())
        replay = dict(slate, source="replay_game", pp_class="noPP", outcome=dict(OUTCOME, points=0))
        for order in ([replay, slate], [slate, replay]):
            d = p.stage_d(order, [leg()])[0]
            self.assertEqual((d["pp_class"], d["result"], d["result_source"]), ("PP1", 1, "espn_box"))
        twin = dict(slate, espn_athlete_id="78")
        amb = p.stage_d([slate, twin], [leg()])[0]
        self.assertEqual((amb["joined"], amb["join_status"], amb["pp_class"], amb["status"]),
                         (False, "AMBIGUOUS", "unknown", "NO_SHADOW_ROW"))
        tk = "KXNHLPTS-26DEC27EDMCBJ-CBJCCOYLE3-2"
        miss = p.stage_d([slate], [leg(team="CBJ", ticker=tk, leg=tk + ":no")])[0]
        self.assertEqual((miss["join_status"], miss["kalshi_code_key"], miss["leg_tags"]), ("NO_SHADOW_ROW", "CCOYLE", []))

    def test_slip_audit_three_players_one_unit(self):
        grp = "nhl:pp1:2026-12-27:EDM"
        ls = [{"schema_version": p.SCHEMA_LEG, "leg": "L%d" % i, "joined": True, "pp_class": "PP1", "exposure_group": grp,
               "player_name": nm, "kalshi_code_key": nm, "leg_tags": ["NO_ON_PP1"], "is_prot": False}
              for i, nm in ((1, "A"), (2, "B"), (3, "C"))]
        ls.append(dict(ls[0], leg="L4", pp_class="noPP", exposure_group=None, player_name="D", kalshi_code_key="D", leg_tags=[]))
        ls.append(dict(ls[0], leg="L5", pp_class="PP2", exposure_group=None, player_name="E", kalshi_code_key="E", leg_tags=[]))
        slip = lambda sid, lg, **o: dict({"slip_id": sid, "kind": "kalshi_combo", "slate_date": "2026-12-27", "sport": "nhl",
                                          "leg": lg, "side": "no", "ask": 0.9, "result": "hit", "ticket_won": False,
                                          "ticket_n_legs": 4, "ticket_pnl": -1.0}, **o)
        rows = [slip("S1", "L1"), slip("S1", "L2", result="miss"), slip("S1", "L3"), slip("S1", "L4"), slip("S1", "L1"),
                slip("S2", "L5", side="yes", ticket_n_legs=1)]
        s1, s2 = p.stage_e(ls, [], rows)
        self.assertEqual((s1["slip_id"], s1["n_legs"], s1["declared_size"], s1["n_joined"], s1["n_pp1_legs"]), ("S1", 4, 4, 4, 3))
        self.assertEqual((s1["same_unit_pairs"], s1["max_unit_players"], s1["effective_exposures"]), (3, 3, 2))
        self.assertEqual(s1["groups"][0], {"exposure_group": grp, "n_legs": 3, "players": ["A", "B", "C"], "n_players": 3,
                                           "n_missed": 1, "n_players_missed": 1})
        self.assertEqual(s1["advisories"], ["SAME_PP1_UNIT_PAIR"])
        self.assertIs(s1["ticket_won"], False)  # false must survive (the jq `//` trap)
        self.assertEqual((s1["ticket_pnl_usd"], s1["n_missed"], s1["dabble_16_ok"], s1["action"]), (-1.0, 1, None, "NONE"))
        self.assertAlmostEqual(s1["ask_product"], 0.6561)
        self.assertEqual((s2["yes_without_prot"], s2["advisories"], s2["same_unit_pairs"]),
                         (1, ["YES_PLAYER_PROP_REQUIRES_PROT"], 0))

    def test_dabble_16_ok(self):
        row = lambda i, **o: dict({"slip_id": "D1", "kind": "dabble16", "slate_date": "2026-12-01", "sport": "nhl",
                                   "event_id": "E1", "player_key": "p%02d" % i, "stat": "points", "line": 0.5,
                                   "side": "less", "result": 1}, **o)
        full = p.stage_e([], [], [row(i) for i in range(16)])[0]
        self.assertEqual((full["n_legs"], full["dabble_16_ok"], full["advisories"], full["n_missed"]), (16, True, [], 0))
        short = p.stage_e([], [], [row(i, result=0) for i in range(15)])[0]
        self.assertEqual((short["n_legs"], short["dabble_16_ok"], short["n_missed"]), (15, False, 15))
        self.assertEqual(short["advisories"], ["DABBLE_SLIP_NOT_16"])
        declared = p.stage_e([], [], [row(i, size=16) for i in range(15)])[0]
        self.assertEqual((declared["declared_size"], declared["dabble_16_ok"]), (16, True))
        pr = dict(one(mk_f()), event_id="E1", player_key="p00")
        joined = p.stage_e([], [pr, dict(pr, player_key="p01", player_name="Mate")], [row(i) for i in range(16)])[0]
        self.assertEqual((joined["n_joined"], joined["same_unit_pairs"], joined["effective_exposures"]), (2, 1, 15))

    def test_pick_replacement_and_exposure_groups(self):
        cands = [{"player": "mate", "exposure_group": "g1"}, {"player": "other", "exposure_group": "g2"},
                 {"player": "depth", "exposure_group": None}]
        self.assertEqual(p.pick_replacement(cands, {"g1"})["player"], "other")
        self.assertEqual(p.pick_replacement(cands, {"g1", "g2"})["player"], "depth")
        self.assertIsNone(p.pick_replacement(cands[:2], ["g1", "g2"]))
        legs = [{"exposure_group": "g1", "player_name": "B"}, {"exposure_group": "g1", "player_name": "A"},
                {"exposure_group": None, "player_name": "C"}, {"exposure_group": "g1", "player_name": "A"}]
        self.assertEqual(p.exposure_groups(legs), {"g1": ["A", "B"]})

    def test_postmortem_classes(self):
        cls = lambda **o: p.stage_f([pm_leg(**o)])[0]
        up = cls(outcome_pp_share=0.75)  # 0.75 - 0.50 = +0.25 on a missed NO leg
        self.assertEqual((up["deploy_delta"], up["pm_tags"], up["miss_class"]), (0.25, ["DEPLOY_UP"], "DEPLOYMENT_SURPRISE"))
        heavy = cls(outcome_team_pp_sec=460)
        self.assertEqual((heavy["pm_tags"], heavy["miss_class"]), (["TEAM_PP_HEAVY"], "PP_VOLUME"))
        self.assertEqual(cls(outcome_team_pp_sec=459)["miss_class"], "ORDINARY")
        self.assertIsNone(cls(result=1, outcome_pp_share=0.75)["miss_class"])  # a hit has no miss class
        self.assertEqual(cls(outcome_stat=None, outcome_pp_share=None)["miss_class"], "NO_BOX")
        yes = cls(side="yes", pp_share_l10=0.75, outcome_pp_share=0.5)
        self.assertEqual((yes["pm_tags"], yes["miss_class"]), (["DEPLOY_DOWN"], "DEPLOYMENT_SURPRISE"))
        self.assertEqual(cls(side="yes", outcome_team_pp_sec=120)["miss_class"], "PP_VOLUME")
        self.assertIsNone(cls(pp_class="unknown", outcome_pp_share=0.9)["deploy_delta"])
        pre = cls(leg_tags=["NO_ROLE_UP", "STALE_FEATURE"])
        self.assertEqual(pre["pm_tags"], ["PRE_ROLE_UP", "PRE_STALE_FEATURE"])
        self.assertEqual(p.stage_f([pm_leg(result=None), pm_leg(src="trk_dec27")]), [])
        self.assertEqual(list(up)[:3] + list(up)[-2:], ["schema_version", "src", "slate_date", "miss_class", "action"])

    def test_r4_rounds_half_away_from_zero(self):
        self.assertEqual((p.jq_round(0.5), p.jq_round(-0.5), p.jq_round(2.5), p.jq_round(-2.5)), (1, -1, 3, -3))
        self.assertEqual(round(2.5), 2)  # why the port has its own rounding
        self.assertEqual((p.jq_round(1.49), p.jq_round(-1.49), p.jq_round(-1.51)), (1, -1, -2))
        self.assertEqual((p.r4(0.12344), p.r4(0.12346), p.r4(-0.12346)), (0.1234, 0.1235, -0.1235))
        self.assertIsNone(p.r4(None))
        self.assertEqual(p.dumps({"a": 2.0, "b": [1.5, 3.0]}), '{"a":2,"b":[1.5,3]}')

    def test_jq_helper_semantics(self):
        rows = [{"k": 1, "v": "a"}, {"k": 2, "v": "b"}, {"k": 2, "v": "c"}, {"k": 1, "v": "d"}]
        self.assertEqual(p.max_by(rows, lambda r: r["k"])["v"], "c")  # last maximal
        self.assertEqual(p.min_by(rows, lambda r: r["k"])["v"], "a")  # first minimal
        self.assertIsNone(p.max_by([], lambda r: r))
        self.assertEqual([[r["v"] for r in g] for g in p.group_by(rows, lambda r: r["k"])], [["a", "d"], ["b", "c"]])
        self.assertEqual(p.unique(["9", None, "10", "9"]), [None, "10", "9"])
        self.assertEqual((p.alt(False, 3), p.alt(0, 3), p.alt(None, None, "x")), (3, 0, "x"))
        self.assertIs(p.alt(None, False), False)
        self.assertEqual((p.jadd([]), p.jadd([1, 2, 3])), (None, 6))

    def test_validators_reject_active_rows(self):
        row = one(mk_f())
        self.assertEqual(p.validate_player_row(row), [])
        self.assertTrue(p.validate_player_row(dict(row, promoted=True)))
        self.assertTrue(p.validate_player_row(dict(row, action="VETO")))
        self.assertTrue(p.validate_player_row(dict(row, leg_adjust_pp=-2.0)))
        self.assertTrue(p.validate_player_row(dict(row, max_stake_change_usd=5)))
        leak = dict(row, coverage=dict(row["coverage"], player_last_game="2026-12-27", feature_age_days=0))
        self.assertTrue(p.validate_player_row(leak))
        self.assertTrue(p.validate_player_row({k: v for k, v in row.items() if k != "flags"}))
        d = p.stage_d([row], [leg()])[0]
        self.assertEqual(p.validate_leg_row(d), [])
        self.assertTrue(p.validate_leg_row(dict(d, promoted=True)))
        self.assertTrue(p.validate_leg_row(dict(d, gate_decision_changed=True)))

    def test_load_shadow_keys(self):
        row = one(mk_f())
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "shadow.jsonl")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(p.dumps(row) + "\n" + p.dumps({"row_type": "other"}) + "\n")
            shadow = p.load_shadow(path)
        self.assertEqual(list(shadow), [("2026-12-27", "EDM", "TPLAYER")])
        self.assertEqual(shadow[("2026-12-27", "EDM", "TPLAYER")]["pp_class"], "PP1")


if __name__ == "__main__":
    unittest.main()
