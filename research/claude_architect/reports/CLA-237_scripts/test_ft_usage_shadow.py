#!/usr/bin/env python3
"""Tests for ft_usage_shadow.py (CLA-237, catalog row NBA-10).

NOT EXECUTED in the worker session: the runner refuses python3. The files
tests/expected_*.jsonl are outputs of the jq stages, which are the reference;
the hand values asserted below were worked out before the jq ran and then
confirmed against it. Run from this folder:

    python3 -m unittest test_ft_usage_shadow -v

Do not edit a golden or loosen a test to make the port pass. Fix the port.
"""
import copy
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import ft_usage_shadow as fu  # noqa: E402

T = os.path.join(HERE, "tests")
TOL = 1e-9

REAL_GAMES = os.path.join(HERE, "g237.jsonl")
REAL_CUTOFF_1221 = os.path.join(T, "cutoff_20261221.json")
REAL_STATE_1221 = os.path.join(T, "state_parity_20261221.jsonl")
REAL_STATE_1227 = os.path.join(HERE, "state237_20261227.jsonl")
REAL_SHADOW_1227 = os.path.join(HERE, "shadow_nba10_20261227.jsonl")


# ----------------------------------------------------------------------------
# Comparison and fixture helpers
# ----------------------------------------------------------------------------
def diffs(a, b, path="$", tol=TOL, out=None):
    """Recursive comparison. Numbers match within tol (so -0 equals 0, 2 equals 2.0)."""
    if out is None:
        out = []
    if len(out) >= 20:
        return out
    if isinstance(a, bool) or isinstance(b, bool):
        if not (isinstance(a, bool) and isinstance(b, bool) and a == b):
            out.append("%s: %r != %r" % (path, a, b))
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if not abs(a - b) <= tol:
            out.append("%s: %r != %r" % (path, a, b))
    elif isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(set(a) | set(b)):
            if key not in a or key not in b:
                out.append("%s.%s: present on one side only" % (path, key))
            else:
                diffs(a[key], b[key], "%s.%s" % (path, key), tol, out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append("%s: length %d != %d" % (path, len(a), len(b)))
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                diffs(x, y, "%s[%d]" % (path, i), tol, out)
    elif a != b:
        out.append("%s: %r != %r" % (path, a, b))
    return out


def drop(rows, *keys):
    return [{k: v for k, v in row.items() if k not in keys} for row in rows]


_CACHE = {}


def fx(name):
    """Lazy fixture loader."""
    if name not in _CACHE:
        if name == "games":
            _CACHE[name] = fu.read_jsonl(os.path.join(T, "fixture_games.jsonl"))
        elif name == "cutoff":
            _CACHE[name] = fu.read_json(os.path.join(T, "fixture_cutoff.json"))["date"]
        elif name == "slate":
            _CACHE[name] = fu.read_json(os.path.join(T, "fixture_slate.json"))
        elif name == "scoreboard":
            _CACHE[name] = fu.read_json(os.path.join(T, "fixture_scoreboard.json"))
        elif name == "ctg":
            _CACHE[name] = fu.read_jsonl(os.path.join(T, "fixture_ctg.jsonl"))
        elif name == "manifest_ok":
            _CACHE[name] = fu.read_json(os.path.join(T, "fixture_manifest_ok.json"))
        elif name == "manifest_late":
            _CACHE[name] = fu.read_json(os.path.join(T, "fixture_manifest_late.json"))
        else:
            raise KeyError(name)
    return copy.deepcopy(_CACHE[name])


def state():
    return fu.build_state(fx("games"), fx("cutoff"))


def shadow(manifest="manifest_ok", scoreboards=None, now_utc="2030-01-12T09:00:00Z"):
    if scoreboards is None:
        scoreboards = [fx("scoreboard")]
    return fu.shadow_rows(state(), fx("ctg"), fx(manifest), fx("slate"), scoreboards,
                          now_utc=now_utc)


def by_name(rows, key="player_name"):
    return {row[key]: row for row in rows}


class Base(unittest.TestCase):
    def assertSame(self, actual, expected, tol=TOL):
        found = diffs(actual, expected, tol=tol)
        if found:
            self.fail("differences (first %d):\n  %s" % (len(found), "\n  ".join(found)))


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
class HelperTests(Base):
    def test_jq_round_half_away_from_zero(self):
        # Values printed by jq `round` in the worker session.
        self.assertEqual(fu.jq_round(0.5), 1)
        self.assertEqual(fu.jq_round(-0.5), -1)
        self.assertEqual(fu.jq_round(1.5), 2)
        self.assertEqual(fu.jq_round(2.5), 3)       # Python round(2.5) is 2
        self.assertEqual(fu.jq_round(-2.5), -3)
        self.assertEqual(fu.jq_round(0.49999999999999994), 0)
        self.assertEqual(fu.jq_round(249.42286), 249)
        self.assertIsNone(fu.jq_round(None))

    def test_r4_matches_jq(self):
        # Values printed by jq `. * 10000 | round / 10000` in the worker session.
        self.assertIsNone(fu.r4(None))
        cases = [(0.00005, 0.0001), (-0.00005, -0.0001), (0.00025, 0.0003), (-0.00025, -0.0003),
                 (1.23456, 1.2346), (0.12345, 0.1235), (2.675, 2.675), (0.75294117647, 0.7529),
                 (-0.92894, -0.9289), (8, 8.0), (0, 0.0)]
        for value, want in cases:
            self.assertAlmostEqual(fu.r4(value), want, delta=1e-12, msg=repr(value))

    def test_slate_date(self):
        self.assertEqual(fu.slate_date("2026-10-20T19:00Z"), "2026-10-20")
        self.assertEqual(fu.slate_date("2026-12-28T02:00Z"), "2026-12-27")
        self.assertEqual(fu.slate_date("2026-12-27T09:59Z"), "2026-12-26")
        self.assertEqual(fu.slate_date("2026-12-27T10:00Z"), "2026-12-27")
        self.assertEqual(fu.slate_date("2030-01-13T01:00Z"), "2030-01-12")
        self.assertEqual(fu.slate_date("2030-01-02T01:00:00Z"), "2030-01-01")

    def test_name_tokens_and_suffix(self):
        self.assertEqual(fu.name_tokens("Bo Baker Jr."), ["bo", "baker", "jr"])
        self.assertEqual(fu.strip_suffix(["bo", "baker", "jr"]), ["bo", "baker"])
        self.assertEqual(fu.strip_suffix(fu.name_tokens("Trey Murphy III")), ["trey", "murphy"])
        self.assertEqual(fu.strip_suffix(["jr"]), ["jr"])
        self.assertEqual(fu.name_tokens("Shai Gilgeous-Alexander"), ["shai", "gilgeousalexander"])
        self.assertEqual(fu.name_tokens("O.G. Anunoby III"), ["og", "anunoby", "iii"])
        # jq ascii_downcase leaves accented letters alone and the gsub then removes them.
        self.assertEqual(fu.name_tokens("Luka Don\u010di\u0107"), ["luka", "doni"])
        self.assertEqual(fu.name_tokens("  Alan   Able "), ["alan", "able"])

    def test_kalshi_keys(self):
        self.assertEqual(fu.kalshi_player_key("Alan Able"), "AABLE")
        self.assertEqual(fu.kalshi_player_key("Bo Baker Jr."), "BBAKER")
        self.assertEqual(fu.kalshi_player_key_alt("Alan Able"), "AABLE")
        self.assertEqual(fu.kalshi_player_key_alt("Bo Baker Jr."), "BBAKER")
        self.assertEqual(fu.kalshi_player_key("Tristan da Silva"), "TDASILVA")
        self.assertEqual(fu.kalshi_player_key_alt("Tristan da Silva"), "TSILVA")
        self.assertEqual(fu.kalshi_player_key("Shai Gilgeous-Alexander"), "SGILGEOUSALEXANDER")
        self.assertEqual(fu.kalshi_player_key("O.G. Anunoby III"), "OANUNOBY")
        self.assertEqual(fu.kalshi_player_key("Nene"), "N")
        self.assertEqual(fu.kalshi_player_key_alt("Nene"), "NNENE")
        self.assertEqual(fu.kalshi_player_key("Immanuel Quickley"), "IQUICKLEY")

    def test_ticker_player_token(self):
        self.assertEqual(fu.ticker_player_token("KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30"),
                         ("TOR", "IQUICKLEY"))
        self.assertEqual(fu.ticker_player_token("KXNBAASTPROT-26DEC21CHIMIA-CHIJGIDDEY3-4"),
                         ("CHI", "JGIDDEY"))
        # A few tickers carry a position code in place of the jersey number.
        self.assertEqual(fu.ticker_player_token("KXNBAREB-26DEC26LACPOR-LACMSTRUSSF-6"),
                         ("LAC", "MSTRUS"))
        self.assertEqual(fu.ticker_player_token("KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30")[1],
                         fu.kalshi_player_key("Immanuel Quickley"))
        self.assertEqual(fu.ticker_player_token("KXNBAASTPROT-26DEC21CHIMIA-CHIJGIDDEY3-4")[1],
                         fu.kalshi_player_key("Josh Giddey"))
        self.assertEqual(fu.ticker_player_token("garbage"), (None, None))
        self.assertEqual(fu.ticker_player_token(None), (None, None))

    def test_vendor_asof_ok(self):
        generated = "2030-01-12T08:00:00.000000+00:00"
        self.assertTrue(fu.vendor_asof_ok(fx("manifest_ok"), generated))
        self.assertFalse(fu.vendor_asof_ok(fx("manifest_late"), generated))
        same = {"source": "cleaning_the_glass", "snapshot_date": "2030-01-12",
                "captured_at_utc": "2030-01-12T08:00:00.999999+00:00"}
        self.assertFalse(fu.vendor_asof_ok(same, generated), "equal to the second is not before")
        self.assertFalse(fu.vendor_asof_ok(None, generated))
        self.assertFalse(fu.vendor_asof_ok(fx("manifest_ok"), None))
        other = fx("manifest_ok")
        other["source"] = "kenpom"
        self.assertFalse(fu.vendor_asof_ok(other, generated))


# ----------------------------------------------------------------------------
# Stage 1 and 1b
# ----------------------------------------------------------------------------
SUMMARY_DOC = {
    "header": {"id": "g77", "competitions": [{"date": "2030-02-01T01:00Z", "competitors": [
        {"homeAway": "home", "score": "101", "team": {"abbreviation": "AAA", "id": "1"}},
        {"homeAway": "away", "team": {"abbreviation": "BBB", "id": "2"}}]}]},
    "boxscore": {
        "teams": [
            {"team": {"abbreviation": "AAA"}, "statistics": [
                {"name": "fouls", "displayValue": "22"},
                {"name": "totalTurnovers", "displayValue": "14"},
                {"name": "totalTechnicalFouls", "displayValue": "1"}]},
            {"team": {"abbreviation": "BBB"}, "statistics": [
                {"name": "fouls", "displayValue": "--"}]}],
        "players": [
            {"team": {"abbreviation": "AAA"}, "statistics": [{
                "names": ["MIN", "PTS", "FG", "3PT", "FT", "REB", "AST", "TO", "PF"],
                "athletes": [
                    {"athlete": {"id": "1", "displayName": "Alan Able",
                                 "position": {"abbreviation": "G"}},
                     "starter": True,
                     "stats": ["31", "38", "12-21", "7-10", "7-8", "5", "3", "3", "5"]},
                    {"athlete": {"id": "9", "displayName": "Dee Enpee",
                                 "position": {"abbreviation": "C"}},
                     "starter": False, "stats": []},
                    {"athlete": {"id": "3", "displayName": "Cy Cole"},
                     "starter": False,
                     "stats": ["--", "0", "0-0", "0-0", "--", "0", "0", "0", "0"]}]}]},
            {"team": {"abbreviation": "BBB"}, "statistics": [{
                "names": ["MIN", "PTS", "FG", "3PT", "FT", "REB", "AST", "TO", "PF"],
                "athletes": [
                    {"athlete": {"id": "4", "displayName": "Dan Dunn",
                                 "position": {"abbreviation": "G"}},
                     "starter": True,
                     "stats": ["30", "20", "5-16", "1-4", "9-12", "4", "6", "2", "1"]}]}]}]},
}

# Output of stage1_games.jq on SUMMARY_DOC, as printed in the worker session.
SUMMARY_EXPECTED = {
    "id": "g77", "dt": "2030-02-01T01:00Z",
    "teams": [{"a": "AAA", "tid": "1", "ha": "home", "s": 101},
              {"a": "BBB", "tid": "2", "ha": "away", "s": 0}],
    "tb": [{"a": "AAA", "pf": 22, "ttov": 14, "tech": 1},
           {"a": "BBB", "pf": None, "ttov": None, "tech": None}],
    "players": [
        {"t": "AAA", "id": "1", "n": "Alan Able", "pos": "G", "s": True, "min": 31, "pts": 38,
         "reb": 5, "ast": 3, "tov": 3, "pf": 5, "fgm": 12, "fga": 21, "ftm": 7, "fta": 8, "tpm": 7},
        {"t": "AAA", "id": "3", "n": "Cy Cole", "pos": None, "s": False, "min": 0, "pts": 0,
         "reb": 0, "ast": 0, "tov": 0, "pf": 0, "fgm": 0, "fga": 0, "ftm": 0, "fta": 0, "tpm": 0},
        {"t": "BBB", "id": "4", "n": "Dan Dunn", "pos": "G", "s": True, "min": 30, "pts": 20,
         "reb": 4, "ast": 6, "tov": 2, "pf": 1, "fgm": 5, "fga": 16, "ftm": 9, "fta": 12, "tpm": 1}],
}

CTG_PLAYERS_CSV = "\n".join([
    "Player,Age,Team,Pos,MIN,MPG,Usage Rank,Usage,PSA Rank,PSA,AST% Rank,AST%,AST:Usg Rank,"
    "AST:Usg,TOV% Rank,TOV%",
    "Precious Achiuwa,27.1,SAC,Big,630,24.3,64,16.9%,24,109.7,21,7.4%,13,0.44,68,12.3%",
    "Short Row,1,2",
    "Trey Murphy III,26.5,NOP,Wing,900,33.0,70,22.5%,60,118.0,30,10.0%,20,0.5,50,11.0%",
    "",
])

CTG_FOUR_FACTORS_CSV = "\n".join([
    "Team,W,L,Diff Rank,Diff,OFFENSE: Pts/Poss Rank,OFFENSE: Pts/Poss,OFFENSE: eFG% Rank,"
    "OFFENSE: eFG%,OFFENSE: TOV% Rank,OFFENSE: TOV%,OFFENSE: ORB% Rank,OFFENSE: ORB%,"
    "OFFENSE: FT Rate Rank,OFFENSE: FT Rate,DEFENSE: Pts/Poss Rank,DEFENSE: Pts/Poss,"
    "DEFENSE: eFG% Rank,DEFENSE: eFG%,DEFENSE: TOV% Rank,DEFENSE: TOV%,DEFENSE: ORB% Rank,"
    "DEFENSE: ORB%,DEFENSE: FT Rate Rank,DEFENSE: FT Rate",
    "Average,15.2,15.2,,0.0,,114.7,,53.9%,,15.2%,,30.4%,,21.4,,114.7,,53.9%,,15.2%,,30.4%,,21.4",
    "Houston,22,8,1,+11.3,1,122.8,1,57.0%,15,14.9%,2,33.8%,6,23.5,6,111.5,7,52.4%,20,14.7%,8,"
    "29.2%,5,19.4",
    "Seattle,1,1,2,+0.0,2,100.0,2,50.0%,2,15.0%,2,30.0%,,20.0,2,100.0,2,50.0%,2,15.0%,2,30.0%,"
    "3,21.0",
])


class Stage1Tests(Base):
    def test_parse_summary(self):
        self.assertSame(fu.parse_summary(copy.deepcopy(SUMMARY_DOC)), SUMMARY_EXPECTED)

    def test_parse_ctg(self):
        rows = fu.parse_ctg(CTG_PLAYERS_CSV, CTG_FOUR_FACTORS_CSV)
        expected = [
            {"kind": "ctg_player", "key": "preciousachiuwa", "name": "Precious Achiuwa",
             "ctg_team": "SAC", "pos": "Big", "min": 630, "mpg": 24.3, "usage_rank": 64,
             "usage": 16.9, "psa": 109.7, "tov_pct": 12.3},
            {"kind": "ctg_player", "key": "treymurphyiii", "name": "Trey Murphy III",
             "ctg_team": "NOP", "pos": "Wing", "min": 900, "mpg": 33.0, "usage_rank": 70,
             "usage": 22.5, "psa": 118.0, "tov_pct": 11.0},
            {"kind": "ctg_team", "team": "HOU", "ctg_name": "Houston", "off_ft_rate_rank": 6,
             "off_ft_rate": 23.5, "def_ft_rate_rank": 5, "def_ft_rate": 19.4},
            {"kind": "ctg_team", "team": "UNMAPPED:Seattle", "ctg_name": "Seattle",
             "off_ft_rate_rank": None, "off_ft_rate": 20.0, "def_ft_rate_rank": 3,
             "def_ft_rate": 21.0},
        ]
        self.assertSame(rows, expected)


# ----------------------------------------------------------------------------
# Stage 2
# ----------------------------------------------------------------------------
class Stage2Tests(Base):
    def test_state_matches_golden(self):
        expected = fu.read_jsonl(os.path.join(T, "expected_state.jsonl"))
        self.assertSame(state(), expected)

    def test_state_order_and_counts(self):
        rows = state()
        self.assertEqual([r["kind"] for r in rows],
                         ["league", "team", "team"] + ["player"] * 5)
        self.assertEqual([r["team"] for r in rows if r["kind"] == "team"], ["AAA", "BBB"])
        self.assertEqual([r["id"] for r in rows if r["kind"] == "player"],
                         ["1", "2", "3", "4", "5"])
        league = rows[0]
        self.assertEqual(league["games"], 9)
        self.assertEqual(league["last_d"], "2030-01-09")
        self.assertEqual(league["cutoff"], "2030-01-12")

    def test_state_hand_values(self):
        rows = state()
        league = rows[0]
        # League: FTA 12 + 18 over FGA 34 + 30 per game.
        self.assertAlmostEqual(league["la"], 0.46875, delta=1e-12)
        teams = {r["team"]: r for r in rows if r["kind"] == "team"}
        self.assertAlmostEqual(teams["AAA"]["ft_allow_idx"], 1.28, delta=1e-9)
        self.assertAlmostEqual(teams["AAA"]["ft_draw_idx"], 0.752941, delta=1e-6)
        self.assertAlmostEqual(teams["BBB"]["ft_allow_idx"], 0.752941, delta=1e-6)
        self.assertAlmostEqual(teams["BBB"]["ft_draw_idx"], 1.28, delta=1e-9)
        self.assertAlmostEqual(teams["AAA"]["ft_allow_idx_l10"], 1.28, delta=1e-9)
        players = by_name([r for r in rows if r["kind"] == "player"], key="name")
        able = players["Alan Able"]["feat"]
        self.assertAlmostEqual(able["ft_dep"], 1.568627, delta=1e-6)
        self.assertAlmostEqual(able["pf36"], 2.0, delta=1e-12)
        self.assertAlmostEqual(able["usage_twin"], 0.249423, delta=1e-6)
        self.assertAlmostEqual(able["psa_shrunk"], 1.204318, delta=1e-6)
        self.assertAlmostEqual(able["mean_pts_usage"], 29.385357, delta=1e-6)
        self.assertAlmostEqual(able["umu"], -0.020026, delta=1e-6)
        self.assertAlmostEqual(able["usage_cv"], 0.0, delta=1e-9)
        self.assertEqual(players["Alan Able"]["np"], 9)
        self.assertEqual(players["Alan Able"]["W"]["n"], 9)
        self.assertEqual(players["Alan Able"]["last_d"], "2030-01-09")
        self.assertAlmostEqual(players["Bo Baker Jr."]["feat"]["pf36"], 4.5, delta=1e-12)
        self.assertAlmostEqual(players["Ed Eads"]["feat"]["pf36"], 6.0, delta=1e-12)
        self.assertAlmostEqual(players["Ed Eads"]["feat"]["ft_dep"], 1.838235, delta=1e-6)
        self.assertAlmostEqual(players["Dan Dunn"]["feat"]["ft_dep"], 2.647059, delta=1e-6)
        self.assertIsNone(players["Cy Cole"]["feat"]["ft_pct_l20"])
        # Usage shares of the three AAA players account for one fifth of team usage each minute.
        self.assertAlmostEqual(players["Alan Able"]["wu"][0], 0.249, delta=1e-12)

    def test_state_no_look_ahead(self):
        base = state()
        games = fx("games")
        self.assertEqual(games[-1]["id"], "g10")
        self.assertEqual(fu.slate_date(games[-1]["dt"]), fx("cutoff"))
        # A game dated on the cutoff is excluded.
        self.assertEqual(base[0]["games"], 9)
        for row in base:
            self.assertNotEqual(row.get("last_g"), "g10")
        # Rewriting that game's box line must not move anything.
        for p in games[-1]["players"]:
            p["pts"] += 50
            p["fga"] += 20
            p["fta"] += 20
            p["ftm"] += 20
            p["pf"] = 6
            p["min"] += 10
        games[-1]["teams"][0]["s"] += 100
        self.assertSame(fu.build_state(games, fx("cutoff")), base)
        # One day later the same game is history, which shows the date is the only guard.
        later = fu.build_state(fx("games"), "2030-01-13")
        self.assertEqual(later[0]["games"], 10)
        able = [r for r in later if r["kind"] == "player" and r["name"] == "Alan Able"][0]
        self.assertEqual(able["last_g"], "g10")
        self.assertEqual(able["np"], 10)

    def test_state_minimum_games(self):
        seven = fu.build_state(fx("games"), "2030-01-08")
        self.assertEqual(seven[0]["games"], 7)
        self.assertEqual([r for r in seven if r["kind"] == "player"], [])
        for team in [r for r in seven if r["kind"] == "team"]:
            self.assertEqual(team["n"], 7)
            self.assertIsNone(team["ft_allow_idx"])
            self.assertIsNone(team["ft_draw_idx"])
            self.assertIsNone(team["ft_allow_idx_l10"])
        eight = fu.build_state(fx("games"), "2030-01-09")
        self.assertEqual(eight[0]["games"], 8)
        self.assertEqual(len([r for r in eight if r["kind"] == "player"]), 5)
        teams = {r["team"]: r for r in eight if r["kind"] == "team"}
        self.assertAlmostEqual(teams["AAA"]["ft_allow_idx"], 1.28, delta=1e-9)
        empty = fu.build_state(fx("games"), "2030-01-01")
        self.assertEqual(len(empty), 1)
        self.assertEqual(empty[0]["games"], 0)
        self.assertIsNone(empty[0]["la"])
        self.assertIsNone(empty[0]["last_d"])


# ----------------------------------------------------------------------------
# Stage 3
# ----------------------------------------------------------------------------
class Stage3Tests(Base):
    def test_shadow_matches_golden(self):
        expected = fu.read_jsonl(os.path.join(T, "expected_shadow.jsonl"))
        self.assertSame(drop(shadow(), "generated_at_utc"), expected)

    def test_shadow_late_manifest_matches_golden(self):
        expected = fu.read_jsonl(os.path.join(T, "expected_shadow_late.jsonl"))
        self.assertSame(drop(shadow(manifest="manifest_late"), "generated_at_utc"), expected)

    def test_vendor_leak_guard(self):
        ok_rows = shadow()
        late_rows = shadow(manifest="manifest_late")
        self.assertEqual(len(late_rows), len(ok_rows))
        for row in late_rows:
            self.assertIsNone(row["ctg"], row["player_name"])
        for row in ok_rows:
            self.assertIsNotNone(row["ctg"], row["player_name"])
        # A snapshot captured after the forecast changes nothing except the vendor block.
        self.assertSame(drop(late_rows, "ctg"), drop(ok_rows, "ctg"))
        none_rows = fu.shadow_rows(state(), fx("ctg"), None, fx("slate"), [fx("scoreboard")],
                                   now_utc="2030-01-12T09:00:00Z")
        self.assertSame(none_rows, late_rows)

    def test_statuses_and_order(self):
        rows = shadow()
        self.assertEqual([r["player_name"] for r in rows],
                         ["Alan Able", "Bo Baker Jr.", "Cy Cole", "Dan Dunn", "Ed Eads",
                          "Zed Zero"])
        self.assertEqual([r["status"] for r in rows],
                         ["OK", "OK", "LOW_MINUTES", "PLAYER_OUT", "OK", "NO_HISTORY"])
        for row in rows:
            self.assertEqual(row["schema_version"], "cla237.nba10.v1")
            self.assertEqual(row["slate_date"], "2030-01-12")
            self.assertEqual(row["state_cutoff"], "2030-01-12")
            self.assertEqual(row["state_last_date"], "2030-01-09")
        zed = rows[-1]
        self.assertIsNone(zed["player"])
        self.assertIsNone(zed["exp"])
        self.assertIsNone(zed["asof_games"])
        self.assertEqual(zed["flags"], ["FT_STALE_STATE"])

    def test_hand_values_alan_able(self):
        row = by_name(shadow())["Alan Able"]
        self.assertEqual(row["opponent"], "BBB")
        self.assertEqual(row["home_away"], "home")
        self.assertEqual(row["kalshi_player_key"], "AABLE")
        self.assertEqual(row["player_key"], "alanable")
        self.assertEqual(row["opp"]["band"], "stingy")
        self.assertAlmostEqual(row["opp"]["ft_allow_idx"], 0.7529, delta=1e-9)
        self.assertAlmostEqual(row["opp"]["ft_draw_idx"], 1.28, delta=1e-9)
        self.assertAlmostEqual(row["league_fta_per_fga"], 0.4688, delta=1e-9)
        self.assertAlmostEqual(row["game_ft_idx"], 1.0165, delta=1e-9)
        # 8 FTM a game at 36 projected minutes; shift = 8 * 0.47 * (0.752941 - 1).
        self.assertAlmostEqual(row["exp"]["ftm_exp_base"], 8.0, delta=1e-9)
        self.assertAlmostEqual(row["exp"]["ft_pts_shift"], -0.9289, delta=1e-9)
        self.assertAlmostEqual(row["exp"]["pts_usage_gap"], -0.6146, delta=1e-9)
        self.assertAlmostEqual(row["ctg"]["usage_gap_pts"], -0.9577, delta=1e-9)
        self.assertEqual(row["ctg"]["age_days"], 2)
        self.assertTrue(row["ctg"]["player_matched"])
        self.assertFalse(row["ctg"]["multi_row"])
        self.assertIs(row["ctg"]["garbage_time_filter_verified"], False)
        self.assertEqual(row["ctg"]["opp_def_ft_rate"], 18)
        self.assertEqual(row["ctg"]["own_off_ft_rate"], 21)
        self.assertEqual(row["leg_flags"], {"F1_stingy_ft_floor": True,
                                            "F2_soft_ft_ceiling": False,
                                            "F3_high_foul_points": False,
                                            "F4_foul_trouble_matchup": False})
        self.assertEqual(row["flags"], ["FT_STINGY_OPP", "FT_STALE_STATE", "FT_LOW_SAMPLE"])
        rungs = {r["k"]: r for r in row["rungs"]}
        self.assertEqual(sorted(rungs), [5, 10, 15, 20, 25, 30, 35, 40, 45])
        self.assertEqual(rungs[30]["region"], "floor")
        self.assertEqual(rungs[30]["side"], "yes")
        self.assertAlmostEqual(rungs[30]["prod_p"], 0.9, delta=1e-9)
        self.assertEqual(rungs[30]["flags"], ["F1"])
        self.assertEqual(rungs[35]["region"], "ceiling")
        self.assertEqual(rungs[35]["side"], "no")
        self.assertAlmostEqual(rungs[35]["prod_p"], 0.9, delta=1e-9)
        self.assertEqual(rungs[35]["flags"], [])
        self.assertIs(rungs[35]["bp87_refuses_no"], False)
        self.assertAlmostEqual(rungs[45]["prod_p"], 1.0, delta=1e-9)

    def test_hand_values_bo_baker(self):
        row = by_name(shadow())["Bo Baker Jr."]
        self.assertEqual(row["status"], "OK")
        self.assertAlmostEqual(row["player"]["pf36"], 4.5, delta=1e-9)
        self.assertEqual(row["leg_flags"], {"F1_stingy_ft_floor": True,
                                            "F2_soft_ft_ceiling": False,
                                            "F3_high_foul_points": True,
                                            "F4_foul_trouble_matchup": True})
        self.assertEqual(row["flags"], ["FT_STINGY_OPP", "FT_HIGH_FOUL", "FT_FOUL_TROUBLE_MATCHUP",
                                        "FT_STALE_STATE", "FT_LOW_SAMPLE"])
        self.assertEqual(row["player_key"], "bobakerjr")
        self.assertEqual(row["player_key_nosuffix"], "bobaker")
        self.assertEqual(row["kalshi_player_key"], "BBAKER")
        # The vendor lists him without the suffix and on two teams; the AAA row is taken
        # by team match even though it is the second row.
        self.assertTrue(row["ctg"]["player_matched"])
        self.assertTrue(row["ctg"]["multi_row"])
        self.assertEqual(row["ctg"]["usage"], 15)
        self.assertEqual(row["ctg"]["usage_rank"], 30)
        self.assertAlmostEqual(row["ctg"]["usage_gap_pts"], 0.6504, delta=1e-9)
        self.assertEqual(row["rungs"], [])
        self.assertIsNone(row["prod"]["pts_mean"])
        self.assertAlmostEqual(row["exp"]["ftm_exp_base"], 0.8333, delta=1e-9)

    def test_hand_values_ed_eads(self):
        row = by_name(shadow())["Ed Eads"]
        self.assertEqual(row["status"], "OK")
        self.assertEqual(row["opponent"], "AAA")
        self.assertEqual(row["home_away"], "away")
        self.assertEqual(row["opp"]["band"], "soft")
        self.assertEqual(row["leg_flags"], {"F1_stingy_ft_floor": False,
                                            "F2_soft_ft_ceiling": True,
                                            "F3_high_foul_points": True,
                                            "F4_foul_trouble_matchup": False})
        # 5 FTM a game at 30 projected minutes; shift = 5 * 0.47 * (1.28 - 1).
        self.assertAlmostEqual(row["exp"]["ft_pts_shift"], 0.658, delta=1e-9)
        self.assertFalse(row["ctg"]["player_matched"])
        self.assertIsNone(row["ctg"]["usage"])
        self.assertIsNone(row["ctg"]["usage_gap_pts"])
        self.assertEqual(row["ctg"]["opp_def_ft_rate"], 24)
        self.assertEqual(row["team_games_missing"], 0)
        self.assertEqual(row["opp_games_missing"], 1)
        rungs = {r["k"]: r for r in row["rungs"]}
        self.assertEqual(sorted(rungs), [5, 10, 25, 30, 35, 40, 45])
        self.assertEqual(rungs[5]["flags"], ["F3"])
        self.assertEqual(rungs[10]["region"], "floor")
        self.assertEqual(rungs[25]["region"], "ceiling")
        self.assertEqual(rungs[25]["flags"], ["F2", "F3"])
        self.assertIs(rungs[25]["bp87_refuses_no"], True)
        self.assertIs(rungs[30]["bp87_refuses_no"], True)
        self.assertIs(rungs[35]["bp87_refuses_no"], False)

    def test_missing_games_postponed_and_duplicates(self):
        rows = by_name(shadow())
        # AAA played a game on Jan 10 that is not in the state; the BBB game was postponed.
        for name in ("Alan Able", "Bo Baker Jr.", "Cy Cole", "Zed Zero"):
            self.assertEqual(rows[name]["team_games_missing"], 1, name)
            self.assertEqual(rows[name]["opp_games_missing"], 0, name)
        for name in ("Dan Dunn", "Ed Eads"):
            self.assertEqual(rows[name]["team_games_missing"], 0, name)
            self.assertEqual(rows[name]["opp_games_missing"], 1, name)
        # Had the postponed game been played, it would count.
        played = fx("scoreboard")
        for ev in played["events"]:
            if ev["id"] == "gp":
                ev["status"]["type"]["name"] = "STATUS_FINAL"
        rows2 = by_name(shadow(scoreboards=[played]))
        self.assertEqual(rows2["Alan Able"]["opp_games_missing"], 1)
        self.assertEqual(rows2["Ed Eads"]["team_games_missing"], 1)
        # The same scoreboard passed twice is counted once.
        twice = shadow(scoreboards=[fx("scoreboard"), fx("scoreboard")])
        self.assertSame(twice, shadow())
        # Without any scoreboard the opponent still comes from the forecast file.
        bare = by_name(shadow(scoreboards=[]))
        self.assertEqual(bare["Alan Able"]["opponent"], "BBB")
        self.assertIsNone(bare["Alan Able"]["home_away"])
        self.assertEqual(bare["Alan Able"]["team_games_missing"], 0)
        self.assertNotIn("FT_STALE_STATE", bare["Alan Able"]["flags"])

    def test_never_acts(self):
        for rows in (shadow(), shadow(manifest="manifest_late")):
            for row in rows:
                self.assertIs(row["promoted"], False)
                self.assertEqual(row["action"], "NONE")
                self.assertEqual(row["leg_adjust_pp"], 0)
                self.assertEqual(row["max_stake_change_usd"], 0)
                self.assertEqual(row["mode"], "shadow")
                self.assertTrue(fu.assert_never_acts(row))
        for key, value in (("promoted", True), ("action", "SKIP"), ("leg_adjust_pp", -1.5),
                           ("max_stake_change_usd", 5), ("mode", "live")):
            bad = shadow()[0]
            bad[key] = value
            with self.assertRaises(AssertionError, msg=key):
                fu.assert_never_acts(bad)

    def test_rungs_only_on_ok_rows(self):
        rows = shadow()
        for row in rows:
            if row["status"] != "OK":
                self.assertEqual(row["rungs"], [], row["player_name"])
                self.assertIsNone(row["leg_flags"], row["player_name"])
        # Give every player a points pmf: rows that are not OK must still carry no rungs.
        slate = fx("slate")
        pmf = [0.0] * 46
        pmf[2] = 1.0
        for p in slate["players"].values():
            p["markets"] = {"player_points": {"mean": 2, "predictive_sd": 1, "pmf": list(pmf)}}
        rows = fu.shadow_rows(state(), fx("ctg"), fx("manifest_ok"), slate, [fx("scoreboard")])
        for row in rows:
            if row["status"] == "OK":
                self.assertEqual(len(row["rungs"]), 9, row["player_name"])
                self.assertTrue(all(r["region"] == "ceiling" for r in row["rungs"]))
            else:
                self.assertEqual(row["rungs"], [], row["player_name"])

    def test_generated_at_utc(self):
        rows = shadow(now_utc="2030-01-12T09:00:00Z")
        self.assertTrue(all(r["generated_at_utc"] == "2030-01-12T09:00:00Z" for r in rows))
        rows = shadow(now_utc=None)
        for row in rows:
            self.assertRegex(row["generated_at_utc"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(rows[0]["forecast_generated_utc"], "2030-01-12T08:00:00.000000+00:00")

    def test_consumer_helpers(self):
        rows = by_name(shadow())
        able, baker, eads = rows["Alan Able"], rows["Bo Baker Jr."], rows["Ed Eads"]
        self.assertTrue(fu.usable(able))
        self.assertFalse(fu.usable(rows["Cy Cole"]))
        self.assertFalse(fu.usable(rows["Dan Dunn"]))
        self.assertFalse(fu.usable(rows["Zed Zero"]))
        other = dict(able)
        other["schema_version"] = "cla230.nba03.v1"
        self.assertFalse(fu.usable(other))
        self.assertEqual(fu.leg_flags_for(able, "player_points", "yes"), ["F1"])
        self.assertEqual(fu.leg_flags_for(able, "player_points", "no"), [])
        self.assertEqual(fu.leg_flags_for(able, "player_rebounds", "yes"), [])
        self.assertEqual(fu.leg_flags_for(baker, "player_points", "yes"), ["F1", "F3", "F4"])
        self.assertEqual(fu.leg_flags_for(baker, "KXNBAPTSPROT", "YES"), ["F1", "F3", "F4"])
        self.assertEqual(fu.leg_flags_for(baker, "player_points", "no"), ["F3"])
        self.assertEqual(fu.leg_flags_for(baker, "player_rebounds", "yes"), ["F4"])
        self.assertEqual(fu.leg_flags_for(baker, "player_assists", "no"), [])
        self.assertEqual(fu.leg_flags_for(eads, "player_points", "no"), ["F2", "F3"])
        self.assertEqual(fu.leg_flags_for(eads, "player_points", "yes"), ["F3"])
        self.assertEqual(fu.leg_flags_for(eads, "player_points_rebounds_assists", "yes"), [])
        self.assertEqual(fu.leg_flags_for(rows["Cy Cole"], "player_points", "yes"), [])
        for row in rows.values():
            note = fu.audit_note(row)
            self.assertIsInstance(note, str)
            self.assertNotIn("\n", note)
            self.assertIn(row["player_name"], note)
            self.assertIn("action NONE", note)
        self.assertIn("F1", fu.audit_note(able))
        self.assertTrue(fu.is_stale(able))


# ----------------------------------------------------------------------------
# Stage 4
# ----------------------------------------------------------------------------
class Stage4Tests(Base):
    def rows(self):
        return fu.postmortem_rows(state(), fx("games"), fx("cutoff"))

    def test_postmortem_matches_golden(self):
        expected = fu.read_jsonl(os.path.join(T, "expected_postmortem.jsonl"))
        self.assertSame(self.rows(), expected)

    def test_postmortem_hand_values(self):
        rows = by_name(self.rows())
        self.assertEqual(sorted(rows), ["Alan Able", "Bo Baker Jr.", "Cy Cole", "Dan Dunn",
                                        "Ed Eads"])
        able = rows["Alan Able"]
        self.assertEqual(able["schema_version"], "cla237.nba10.pm.v1")
        self.assertEqual(able["espn_event_id"], "g10")
        self.assertEqual(able["opponent"], "BBB")
        pm = able["pm"]
        # 14 points against a mean of 30: -16 = -5 - 3.4667 - 1.2 - 6.3333.
        self.assertAlmostEqual(pm["pts_delta"], -16.0, delta=1e-9)
        self.assertAlmostEqual(pm["minutes"], -5.0, delta=1e-9)
        self.assertAlmostEqual(pm["ft_attempts"], -3.4667, delta=1e-9)
        self.assertAlmostEqual(pm["ft_makes"], -1.2, delta=1e-9)
        self.assertAlmostEqual(pm["shooting"], -6.3333, delta=1e-9)
        self.assertEqual(able["pm_class"], "shooting")
        self.assertIs(able["foul_trouble"], True)
        self.assertAlmostEqual(able["team_ft_realised_idx"], 0.4414, delta=1e-9)
        self.assertEqual(able["pre"]["leg_flags"]["F1_stingy_ft_floor"], True)
        self.assertEqual(able["act"], {"min": 30, "pts": 14, "fga": 15, "fta": 4, "ftm": 2,
                                       "pf": 5})
        baker = rows["Bo Baker Jr."]
        self.assertEqual(baker["pm_class"], "none")
        self.assertIs(baker["foul_trouble"], False)
        self.assertEqual(baker["player_key"], "bobakerjr")
        self.assertIsNone(rows["Cy Cole"]["pre"]["leg_flags"])
        self.assertIs(rows["Ed Eads"]["foul_trouble"], True)
        self.assertEqual(rows["Ed Eads"]["pm_class"], "none")
        self.assertAlmostEqual(rows["Dan Dunn"]["team_ft_realised_idx"], 1.28, delta=1e-9)

    def test_postmortem_identity(self):
        rows = self.rows()
        self.assertEqual(len(rows), 5)
        for row in rows:
            pm = row["pm"]
            total = pm["minutes"] + pm["ft_attempts"] + pm["ft_makes"] + pm["shooting"]
            self.assertLessEqual(abs(total - pm["pts_delta"]), 2e-4, row["player_name"])

    def test_postmortem_cutoff_mismatch_raises(self):
        with self.assertRaises(ValueError):
            fu.postmortem_rows(state(), fx("games"), "2030-01-11")
        with self.assertRaises(ValueError):
            fu.postmortem_rows([], fx("games"), fx("cutoff"))


# ----------------------------------------------------------------------------
# Real extracts (skipped when the files are not beside the tests)
# ----------------------------------------------------------------------------
class RealExtractTests(Base):
    @unittest.skipUnless(os.path.exists(REAL_GAMES) and os.path.exists(REAL_CUTOFF_1221)
                         and os.path.exists(REAL_STATE_1221), "real extracts absent")
    def test_real_state_parity_20261221(self):
        games = fu.read_jsonl(REAL_GAMES)
        cutoff = fu.read_json(REAL_CUTOFF_1221)["date"]
        expected = fu.read_jsonl(REAL_STATE_1221)
        actual = fu.build_state(games, cutoff)
        self.assertEqual(len(actual), len(expected))
        self.assertEqual([(r["kind"], r.get("team") if r["kind"] == "team" else r.get("id"))
                          for r in actual],
                         [(r["kind"], r.get("team") if r["kind"] == "team" else r.get("id"))
                          for r in expected])
        self.assertSame(actual, expected)

    @unittest.skipUnless(os.path.exists(REAL_STATE_1227), "real state absent")
    def test_real_state_counts_20261227(self):
        rows = fu.read_jsonl(REAL_STATE_1227)
        counts = {}
        for row in rows:
            counts[row["kind"]] = counts.get(row["kind"], 0) + 1
        self.assertEqual(counts, {"league": 1, "team": 30, "player": 406})
        if os.path.exists(REAL_GAMES):
            rebuilt = fu.build_state(fu.read_jsonl(REAL_GAMES), "2026-12-27")
            recount = {}
            for row in rebuilt:
                recount[row["kind"]] = recount.get(row["kind"], 0) + 1
            self.assertEqual(recount, counts)
            self.assertSame(rebuilt, rows)

    @unittest.skipUnless(os.path.exists(REAL_SHADOW_1227), "real shadow feed absent")
    def test_real_shadow_never_acts(self):
        rows = fu.read_jsonl(REAL_SHADOW_1227)
        self.assertEqual(len(rows), 424)
        for row in rows:
            self.assertEqual(row["schema_version"], fu.SCHEMA)
            self.assertTrue(fu.assert_never_acts(row))
            if row["status"] != "OK":
                self.assertEqual(row["rungs"], [])
            self.assertIsInstance(fu.audit_note(row), str)


if __name__ == "__main__":
    unittest.main(verbosity=2)
