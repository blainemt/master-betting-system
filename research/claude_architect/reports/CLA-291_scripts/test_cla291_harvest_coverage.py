#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for cla291_harvest_coverage.py.

NOT EXECUTED: python3 is refused in the runner that wrote this file. The
expected_* files under fixtures/ were produced by the jq stage programs
(stage_a, stage_b, stage_c, stage_e) run inline over the fixture inputs, so
these tests are the parity check of the Python port against the jq.

Run from anywhere:
    python3 -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-291_scripts/test_cla291_harvest_coverage.py
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import cla291_harvest_coverage as hc  # noqa: E402

FX = os.path.join(HERE, "fixtures")
ASOF = "2026-12-27"


def fx(name):
    return os.path.join(FX, name)


def differences(a, b, path="$", tol=1e-9):
    """List of human-readable differences between two JSON-like values."""
    out = []
    if isinstance(a, bool) or isinstance(b, bool):
        if a is not b:
            out.append(path + ": " + repr(a) + " != " + repr(b))
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if abs(a - b) > tol:
            out.append(path + ": " + repr(a) + " != " + repr(b))
    elif isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(path + "." + str(k) + ": missing on one side")
            else:
                out += differences(a[k], b[k], path + "." + str(k), tol)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(path + ": length " + str(len(a)) + " != " + str(len(b)))
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                out += differences(x, y, path + "[" + str(i) + "]", tol)
    elif a != b:
        out.append(path + ": " + repr(a) + " != " + repr(b))
    return out


class JsonCase(unittest.TestCase):
    def assertJsonClose(self, got, want):
        diff = differences(got, want)
        self.assertEqual(diff, [], "\n".join(diff[:20]))


class FixtureParity(JsonCase):
    """The port must reproduce the jq outputs on the fixture inputs."""

    @classmethod
    def setUpClass(cls):
        cls.posts = hc.read_jsonl(fx("posts_fx.jsonl"))
        cls.placed = hc.read_jsonl(fx("placed_fx.jsonl"))
        cls.ledger = hc.read_jsonl(fx("ledger_fx.jsonl"))
        cls.state = hc.read_json(fx("state_fx.json"))
        cls.exp_tags = hc.read_jsonl(fx("expected_stage_b.jsonl"))

    def test_stage_b_thread_tags(self):
        self.assertJsonClose(hc.tag_threads(self.posts), self.exp_tags)

    def test_stage_a_sport_audit(self):
        got = hc.sport_audit(self.posts, self.placed, self.ledger, ASOF)
        self.assertJsonClose(got, hc.read_json(fx("expected_stage_a.json")))

    def test_stage_c_shadow_cells(self):
        got = hc.shadow_cells(self.exp_tags, self.placed, self.ledger, ASOF)
        self.assertJsonClose(got, hc.read_jsonl(fx("expected_cells.jsonl")))

    def test_stage_c_from_python_tags(self):
        got = hc.shadow_cells(hc.tag_threads(self.posts), self.placed, self.ledger, ASOF)
        self.assertJsonClose(got, hc.read_jsonl(fx("expected_cells.jsonl")))

    def test_stage_e_read_next(self):
        got = hc.read_next(self.exp_tags, self.placed, self.state, ASOF)
        self.assertJsonClose(got, hc.read_jsonl(fx("expected_read_next.jsonl")))

    def test_fixture_design_values(self):
        audit = hc.sport_audit(self.posts, self.placed, self.ledger, ASOF)
        by = {r["sp"]: r for r in audit["rows"]}
        self.assertEqual(audit["window"], ["2026-10-28", "2026-12-27"])
        self.assertEqual(audit["tot_hi"], 35)
        self.assertEqual(audit["tot_miss"], 21)
        # Two losing tickets with a missed leg: $5.00 + $2.50. The void leg, the
        # cash-out ticket, the ticket before the window and the ticket with no
        # missed leg contribute nothing.
        self.assertAlmostEqual(audit["usd_total"], 7.5)
        self.assertAlmostEqual(by["nba"]["usd_lost"], 1.67)
        self.assertAlmostEqual(by["nhl"]["usd_lost"], 4.17)
        self.assertAlmostEqual(by["ncaab"]["usd_lost"], 1.67)
        self.assertEqual(by["nba"]["flags"], [])
        self.assertEqual(by["nfl"]["flags"], ["STALE"])
        self.assertEqual(by["nhl"]["flags"], ["UNDER_COVERED", "STALE"])
        self.assertEqual(by["ncaab"]["flags"], ["UNDER_COVERED"])
        self.assertEqual(by["ncaaf"]["flags"], ["NO_COVERAGE", "STALE"])
        self.assertEqual(by["mlb"]["flags"], ["UNREAD", "IDLE"])
        self.assertIsNone(by["nfl"]["cer"])
        self.assertAlmostEqual(by["nhl"]["cer"], 0.15)
        self.assertAlmostEqual(by["ncaab"]["cer"], 0.24)
        # Boundary rows: ask exactly 0.90 and a leg dated on the window start count;
        # ask 1.0, a null ask, ask under 0.90, the day before the window and the
        # run date itself do not.
        self.assertEqual(sum(r["placed_90"] for r in audit["rows"]), 59)

    def test_sport_and_cell_ratios_agree(self):
        audit = hc.sport_audit(self.posts, self.placed, self.ledger, ASOF)
        cells = hc.shadow_cells(self.exp_tags, self.placed, self.ledger, ASOF)
        by = {r["sp"]: r for r in audit["rows"]}
        for c in cells:
            if by[c["sp"]]["cer"] is None:
                self.assertIsNone(c["cer"])
            else:
                self.assertAlmostEqual(c["cer"], by[c["sp"]]["cer"])
            self.assertEqual(c["sp_flags"], by[c["sp"]]["flags"])


class Tagging(unittest.TestCase):
    def test_retag(self):
        self.assertEqual(hc.retag({"subreddit": "CFBAnalysis", "sport": "other"}), "ncaaf")
        self.assertEqual(hc.retag({"subreddit": "hockeygoalies", "sport": "other"}), "nhl")
        self.assertEqual(hc.retag({"subreddit": "collegehockey", "sport": "other"}), "nhl")
        self.assertEqual(hc.retag({"subreddit": "mlb", "sport": "other"}), "mlb")
        self.assertEqual(hc.retag({"subreddit": "EVbetting", "sport": "other"}), "betting")
        self.assertEqual(hc.retag({"subreddit": "ParlayAPI", "sport": "other"}), "betting")
        self.assertEqual(hc.retag({"subreddit": "NBAanalytics", "sport": "nba"}), "nba")

    def test_core_tag_wins_over_keywords(self):
        row = hc.tag_thread({"id": "x", "subreddit": "NBAanalytics", "sport": "nba",
                             "title": "NFL comparison of totals", "selftext": ""})
        self.assertEqual(row["sps"], ["nba"])
        self.assertEqual(row["fg"], ["total"])

    def test_keyword_sports_for_generic_tags(self):
        row = hc.tag_thread({"id": "x", "subreddit": "algobetting", "sport": "betting",
                             "title": "NFL over/under ensemble and NHL totals", "selftext": "",
                             "alpha_score": 57.38, "created_date": "2026-02-11",
                             "top_comments": [{"body": "a"}, {"body": "b"}]})
        self.assertEqual(row["sps"], ["nfl", "nhl"])
        self.assertEqual(row["fg"], ["total"])
        self.assertEqual(row["cm"], 2)

    def test_dropped_when_no_core_sport(self):
        self.assertIsNone(hc.tag_thread({"id": "x", "subreddit": "tennis", "sport": "tennis",
                                         "title": "Elo for ATP serve model", "selftext": ""}))
        self.assertIsNone(hc.tag_thread({"id": "x", "subreddit": "soccer", "sport": "soccer",
                                         "title": "xG model for Premier League totals"}))

    def test_excluded_sport_tag_never_maps_to_a_core_sport(self):
        # Scope rule: six core sports only. A soccer, tennis or MMA thread maps
        # to no sport even when its text names hockey or the NBA.
        self.assertIsNone(hc.tag_thread({"id": "p39", "subreddit": "soccer", "sport": "soccer",
                                         "title": "Soccer vs hockey analytics and the spread", "selftext": ""}))
        self.assertIsNone(hc.tag_thread({"id": "x", "subreddit": "tennis", "sport": "tennis",
                                         "title": "ATP model, same idea as my NBA player props", "selftext": ""}))
        self.assertIsNone(hc.tag_thread({"id": "x", "subreddit": "MMA", "sport": "mma",
                                         "title": "UFC model borrowed from NFL totals", "selftext": ""}))
        # A generic tag still goes through keyword detection.
        row = hc.tag_thread({"id": "x", "subreddit": "randomsub", "sport": "other",
                             "title": "Hockey analytics intro", "selftext": ""})
        self.assertEqual(row["sps"], ["nhl"])

    def test_excluded_thread_absent_from_fixture_tags(self):
        tags = hc.tag_threads(hc.read_jsonl(fx("posts_fx.jsonl")))
        self.assertEqual(len(tags), 53)
        self.assertNotIn("p39", [t["id"] for t in tags])
        self.assertEqual([t for t in tags if t["tag"] in hc.EXCLUDED_TAGS], [])

    def test_missing_fields(self):
        row = hc.tag_thread({"id": "x", "subreddit": "hockey", "sport": "nhl", "title": "Top plays"})
        self.assertEqual(row["d"], "")
        self.assertEqual(row["sc"], 0)
        self.assertEqual(row["cm"], 0)
        self.assertEqual(row["fg"], [])

    def test_ascii_lower_only(self):
        self.assertEqual(hc.ascii_lower("KenPom TOTALS"), "kenpom totals")


class LegClasses(unittest.TestCase):
    def test_placed_panel_classes(self):
        self.assertEqual(hc.placed_class("REB", "yes", True), "prot_floor")
        self.assertEqual(hc.placed_class("PTS", "yes", False), "std_floor")
        self.assertEqual(hc.placed_class("AST", "no", False), "no_ceiling")
        self.assertEqual(hc.placed_class("TOTAL", "no", False), "tail_total")
        self.assertEqual(hc.placed_class("TEAMTOTAL", "yes", False), "tail_total")
        self.assertEqual(hc.placed_class("1HSPREAD", "no", False), "spread")
        self.assertEqual(hc.placed_class("GAME", "yes", False), "moneyline")
        self.assertEqual(hc.placed_class("1H", "yes", False), "moneyline")
        self.assertEqual(hc.placed_class("REB", "no", True), "no_ceiling")

    def test_series_classes(self):
        self.assertEqual(hc.series_class("KXNBAREBPROT", "yes"), "prot_floor")
        self.assertEqual(hc.series_class("KXNBAPTS", "yes"), "std_floor")
        self.assertEqual(hc.series_class("KXNHLPTS", "no"), "no_ceiling")
        self.assertEqual(hc.series_class("KXNCAAMBTOTAL", "yes"), "tail_total")
        self.assertEqual(hc.series_class("KXNBASPREAD", "yes"), "spread")
        self.assertEqual(hc.series_class("KXNFLGAME", "yes"), "moneyline")
        self.assertEqual(hc.series_class("KXNCAAMBML", "yes"), "moneyline")

    def test_ticker_classes_and_sport(self):
        self.assertEqual(hc.ticker_class("KXNBAREBPROT-26DEC20BOSNYK-BOSJTATUM0-8", "yes"), "prot_floor")
        self.assertEqual(hc.ticker_class("KXNHLTOTAL-26DEC22NYREDM-6", "no"), "tail_total")
        self.assertEqual(hc.ticker_class("KXNCAAMB1H-26DEC22GONZKU-GONZ", "yes"), "moneyline")
        self.assertEqual(hc.sport_from_series("KXNBAREBPROT"), "nba")
        self.assertEqual(hc.sport_from_series("KXNFLTD"), "nfl")
        self.assertEqual(hc.sport_from_series("KXNHLGOAL"), "nhl")
        self.assertEqual(hc.sport_from_series("KXNCAAMBTOTAL"), "ncaab")
        self.assertEqual(hc.sport_from_series("KXNCAAFSPREAD"), "ncaaf")
        self.assertEqual(hc.sport_from_series("KXMLBGAME"), "mlb")
        self.assertIsNone(hc.sport_from_series("KXNCAAWBGAME"))
        self.assertIsNone(hc.sport_from_series("KXEPLGAME"))
        self.assertIsNone(hc.sport_from_series("KXATPMATCH"))
        self.assertIsNone(hc.sport_from_series("KXUFCFIGHT"))

    def test_tracked_classes(self):
        self.assertEqual(hc.tracked_class("player_points", "yes"), "yes_floor")
        self.assertEqual(hc.tracked_class("player_points", "no"), "no_ceiling")
        self.assertEqual(hc.tracked_class("total", "no"), "tail_total")
        self.assertEqual(hc.tracked_class("spread", "yes"), "spread")
        self.assertEqual(hc.tracked_class("moneyline", "yes"), "moneyline")

    def test_family_groups(self):
        self.assertEqual([hc.fam_group(k) for k in hc.LEG_CLASSES],
                         ["prop", "prop", "prop", "total", "spread", "moneyline"])


class Seasons(unittest.TestCase):
    def test_in_season_on_run_date(self):
        md = "12-27"
        self.assertTrue(hc.in_season("nba", md))
        self.assertTrue(hc.in_season("nhl", md))
        self.assertTrue(hc.in_season("nfl", md))
        self.assertTrue(hc.in_season("ncaab", md))
        self.assertTrue(hc.in_season("ncaaf", md))
        self.assertFalse(hc.in_season("mlb", md))

    def test_in_season_midsummer(self):
        md = "07-15"
        self.assertTrue(hc.in_season("mlb", md))
        for s in ("nba", "nhl", "nfl", "ncaab", "ncaaf"):
            self.assertFalse(hc.in_season(s, md))


class Flags(unittest.TestCase):
    def test_raw_rule(self):
        self.assertIn("UNDER_COVERED", hc.sport_flags(0.1184, 0.1314, 4, 399, True, 1595, 4))
        self.assertNotIn("UNDER_COVERED", hc.sport_flags(0.6842, 0.4606, 81, 2050, True, 1, 69))
        # Miss share under 5 percent never flags, however low the ratio.
        self.assertEqual(hc.sport_flags(0.0219, 0.0, 0, 30, True, None, 0), ["NO_COVERAGE", "STALE"])
        self.assertEqual(hc.sport_flags(0, None, 148, 0, False, 2, 125), ["UNREAD", "IDLE"])
        self.assertEqual(hc.sport_flags(0.0658, 1.3012, 22, 228, True, 236, 21), ["STALE", "UNREAD"])

    def test_knife_edge_raw_versus_hysteresis(self):
        # NHL as of Nov 20 (flagged) and Nov 21 (ratio 0.2522, raw rule drops it).
        day1 = hc.sport_flags(0.0526, 0.2478, 3, 44, True, 1500, 3)
        self.assertIn("UNDER_COVERED", day1)
        raw = hc.sport_flags(0.0513, 0.2522, 3, 44, True, 1500, 3)
        self.assertNotIn("UNDER_COVERED", raw)
        kept = hc.sport_flags(0.0513, 0.2522, 3, 44, True, 1500, 3, prev_flags=day1, hysteresis=True)
        self.assertIn("UNDER_COVERED", kept)
        # Hysteresis never sets a flag that was not already set.
        fresh = hc.sport_flags(0.0513, 0.2522, 3, 44, True, 1500, 3, prev_flags=[], hysteresis=True)
        self.assertNotIn("UNDER_COVERED", fresh)
        # And it releases outside the wider band.
        gone = hc.sport_flags(0.0513, 0.36, 3, 44, True, 1500, 3, prev_flags=day1, hysteresis=True)
        self.assertNotIn("UNDER_COVERED", gone)
        low = hc.sport_flags(0.039, 0.10, 3, 44, True, 1500, 3, prev_flags=day1, hysteresis=True)
        self.assertNotIn("UNDER_COVERED", low)

    def test_misallocated_pull_dec26_to_dec27(self):
        diff = {"new_total": 192, "new_hi": 20, "by_sp": [
            {"sp": "nba", "d_threads": 0, "d_hi": 0, "d_cm": 0},
            {"sp": "nfl", "d_threads": 0, "d_hi": 0, "d_cm": 0},
            {"sp": "nhl", "d_threads": 0, "d_hi": 0, "d_cm": 0},
            {"sp": "ncaab", "d_threads": 0, "d_hi": 0, "d_cm": 0},
            {"sp": "ncaaf", "d_threads": 0, "d_hi": 0, "d_cm": 0},
            {"sp": "mlb", "d_threads": 192, "d_hi": 20, "d_cm": 0}], "other_tags": []}
        flags = {"nba": ["UNREAD"], "nfl": ["STALE", "UNREAD"], "nhl": ["UNDER_COVERED", "STALE"],
                 "ncaab": ["UNDER_COVERED"], "ncaaf": ["NO_COVERAGE", "STALE"], "mlb": ["UNREAD", "IDLE"]}
        self.assertEqual(hc.pull_flags(diff, flags), ["MISALLOCATED_PULL"])
        # Not flagged when the gap sports all received threads.
        fed = json.loads(json.dumps(diff))
        for r in fed["by_sp"]:
            if r["sp"] in ("nhl", "ncaab", "ncaaf"):
                r["d_threads"] = 5
        self.assertEqual(hc.pull_flags(fed, flags), [])
        # Not flagged when the heavy sport is in use.
        busy = dict(flags, mlb=["UNREAD"])
        self.assertEqual(hc.pull_flags(diff, busy), [])
        # Not flagged when nothing new arrived.
        none = json.loads(json.dumps(diff))
        for r in none["by_sp"]:
            r["d_threads"] = 0
        self.assertEqual(hc.pull_flags(none, flags), [])

    def test_snapshot_diff_on_fixture(self):
        posts = hc.read_jsonl(fx("posts_fx.jsonl"))
        prev = {"total": 40, "hi": 20, "by_tag": {"mlb": [5, 3, 1], "nba": [6, 4, 1], "nfl": [4, 3, 1],
                                                  "nhl": [3, 1, 0], "ncaab": [3, 2, 0], "ncaaf": [1, 0, 0]}}
        diff = hc.snapshot_diff(prev, posts)
        by = {r["sp"]: r for r in diff["by_sp"]}
        self.assertEqual(diff["new_total"], 20)
        # Counts use the harvester tag, not the retag: r/mlb stays under other.
        self.assertEqual(by["mlb"]["d_threads"], 20)
        self.assertEqual(by["nba"]["d_threads"], 0)
        self.assertEqual(by["nhl"]["d_threads"], 0)
        self.assertEqual(by["ncaaf"]["d_threads"], 0)


class PullJoin(unittest.TestCase):
    """run() joins the snapshot diff onto the sport rows through join_pull."""

    @classmethod
    def setUpClass(cls):
        cls.posts = hc.read_jsonl(fx("posts_fx.jsonl"))
        cls.audit = hc.sport_audit(cls.posts, hc.read_jsonl(fx("placed_fx.jsonl")),
                                   hc.read_jsonl(fx("ledger_fx.jsonl")), ASOF)
        cls.prev = {"total": 40, "hi": 20, "by_tag": {"mlb": [5, 3, 1], "nba": [6, 4, 1], "nfl": [4, 3, 1],
                                                      "nhl": [3, 1, 0], "ncaab": [3, 2, 0], "ncaaf": [1, 0, 0]}}

    def test_join_with_previous_snapshot(self):
        before = json.dumps(self.audit, sort_keys=True)
        rows = hc.join_pull(self.audit["rows"], hc.snapshot_diff(self.prev, self.posts))
        by = {r["sp"]: r for r in rows}
        # All 20 new threads went to MLB, which is idle, while the flagged
        # sports (nhl, ncaab, ncaaf) received none.
        self.assertEqual(by["mlb"]["d_threads"], 20)
        self.assertEqual(by["mlb"]["d_hi"], 21)
        self.assertEqual(by["mlb"]["d_cm"], 0)
        self.assertEqual(by["mlb"]["flags"], ["UNREAD", "IDLE", "MISALLOCATED_PULL"])
        for s in ("nba", "nfl", "nhl", "ncaab", "ncaaf"):
            self.assertEqual(by[s]["d_threads"], 0)
            self.assertNotIn("MISALLOCATED_PULL", by[s]["flags"])
        self.assertEqual(by["nhl"]["flags"], ["UNDER_COVERED", "STALE"])
        # The stage A rows are not modified by the join.
        self.assertEqual(json.dumps(self.audit, sort_keys=True), before)

    def test_join_without_previous_snapshot(self):
        rows = hc.join_pull(self.audit["rows"], None)
        for r, src in zip(rows, self.audit["rows"]):
            self.assertIsNone(r["d_threads"])
            self.assertIsNone(r["d_hi"])
            self.assertIsNone(r["d_cm"])
            self.assertEqual(r["flags"], src["flags"])
            self.assertEqual(r["cer"], src["cer"])

    def test_join_does_not_fire_when_gap_sports_were_fed(self):
        prev = json.loads(json.dumps(self.prev))
        prev["by_tag"]["nhl"] = [2, 1, 0]
        prev["by_tag"]["ncaab"] = [2, 2, 0]
        prev["by_tag"]["ncaaf"] = [0, 0, 0]
        rows = hc.join_pull(self.audit["rows"], hc.snapshot_diff(prev, self.posts))
        by = {r["sp"]: r for r in rows}
        self.assertEqual(by["nhl"]["d_threads"], 1)
        self.assertEqual(by["mlb"]["flags"], ["UNREAD", "IDLE"])


class Rounding(unittest.TestCase):
    def test_jq_round_is_half_away_from_zero(self):
        self.assertEqual(hc.jq_round(2.5), 3)
        self.assertEqual(hc.jq_round(-2.5), -3)
        self.assertEqual(hc.jq_round(12.5), 13)
        self.assertEqual(hc.jq_round(0.4), 0)
        self.assertEqual(hc.r4(0.23982), 0.2398)

    def test_jq_add(self):
        self.assertIsNone(hc.jq_add([]))
        self.assertEqual(hc.jq_add([1, 2, 3]), 6)

    def test_window(self):
        self.assertEqual(hc.window_start("2026-12-27"), "2026-10-28")
        self.assertEqual(hc.days_between("2026-12-27", "2026-05-05"), 236)
        self.assertEqual(hc.days_between("2026-12-27", "2022-08-15"), 1595)


class Readers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cells = hc.read_jsonl(fx("expected_cells.jsonl"))

    def test_every_cell_is_annotation_only(self):
        self.assertEqual(len(self.cells), 36)
        for c in self.cells:
            self.assertEqual(c["p_shift_logodds"], 0)
            self.assertEqual(c["rank_shift"], 0)
            self.assertIs(c["veto"], False)
            self.assertEqual(c["use"], "ANNOTATION_ONLY")

    def test_annotate_protected_floor(self):
        leg = {"ticker": "KXNBAREBPROT-26DEC20BOSNYK-BOSJTATUM0-8", "side": "yes", "p": 0.93}
        out = hc.annotate_leg(leg, self.cells)
        self.assertEqual(out["hc_sport"], "nba")
        self.assertEqual(out["hc_leg_class"], "prot_floor")
        self.assertEqual(out["hc_lints"], [])
        self.assertEqual(out["hc_p_shift_logodds"], 0.0)
        self.assertEqual(out["hc_rank_shift"], 0)
        self.assertIs(out["hc_veto"], False)
        self.assertEqual(out["p"], 0.93)
        self.assertEqual(leg, {"ticker": "KXNBAREBPROT-26DEC20BOSNYK-BOSJTATUM0-8", "side": "yes", "p": 0.93})

    def test_annotate_yes_prop_without_prot_is_linted_not_removed(self):
        out = hc.annotate_leg({"ticker": "KXNBAPTS-26DEC23DALSAC-DALLDONCIC77-25", "side": "yes"}, self.cells)
        self.assertEqual(out["hc_leg_class"], "std_floor")
        self.assertIn("YES_PROP_NOT_PROT", out["hc_lints"])
        self.assertIs(out["hc_veto"], False)

    def test_annotate_no_ceiling_and_thin_sport(self):
        out = hc.annotate_leg({"ticker": "KXNHLPTS-26DEC19TORMTL-TORAMATTHEWS34-2", "side": "no"}, self.cells)
        self.assertEqual(out["hc_sport"], "nhl")
        self.assertEqual(out["hc_leg_class"], "no_ceiling")
        self.assertIn("UNDER_COVERED", out["hc_sp_flags"])
        self.assertIn("CELL_NO_THREADS", out["hc_cell_flags"])
        self.assertEqual(out["hc_lints"], [])
        self.assertEqual(out["hc_p_shift_logodds"], 0.0)

    def test_out_of_scope_sport_lint(self):
        for ticker in ("KXEPLGAME-26DEC27ARSCHE-ARS", "KXATPMATCH-26DEC27SINALC-SIN",
                       "KXUFCFIGHT-26DEC27AAABBB-AAA", "KXNCAAWBGAME-26DEC27UCONNSC-UCONN"):
            out = hc.annotate_leg({"ticker": ticker, "side": "yes"}, self.cells)
            self.assertIsNone(out["hc_sport"])
            self.assertIn("OUT_OF_SCOPE_SPORT", out["hc_lints"])
            self.assertEqual(out["hc_sp_flags"], [])

    def test_annotate_ticket_invariance(self):
        legs = [
            {"ticker": "KXNBAREBPROT-26DEC20BOSNYK-BOSJTATUM0-8", "side": "yes", "ask": 0.93},
            {"ticker": "KXNHLTOTAL-26DEC22NYREDM-10", "side": "no", "ask": 0.925},
            {"ticker": "KXNCAAMBSPREAD-26DEC20DUKEUNC-DUKE12", "side": "no", "ask": 0.92},
            {"ticker": "KXNFLGAME-26DEC21KCDEN-KC", "side": "yes", "ask": 0.9},
        ]
        before = json.dumps(legs, sort_keys=True)
        out = hc.annotate_ticket(legs, self.cells)
        self.assertEqual(json.dumps(legs, sort_keys=True), before)
        self.assertEqual(len(out), len(legs))
        self.assertEqual([o["ticker"] for o in out], [l["ticker"] for l in legs])
        self.assertEqual([o["ask"] for o in out], [l["ask"] for l in legs])
        self.assertEqual([o["hc_leg_class"] for o in out], ["prot_floor", "tail_total", "spread", "moneyline"])
        self.assertTrue(all(o["hc_p_shift_logodds"] == 0.0 and o["hc_veto"] is False for o in out))

    def _dabble_leg(self, i):
        sports = ["NBA", "NHL", "NBA", "NHL"]
        classes = ["std_floor", "no_ceiling", "tail_total", "spread"]
        return {"slip_pos": i, "sport": sports[i % 4], "leg_class": classes[i % 4], "pe": 0.9}

    def test_dabble_slip_must_be_16(self):
        sixteen = [self._dabble_leg(i) for i in range(16)]
        out = hc.annotate_dabble_slip(sixteen, self.cells)
        self.assertEqual(len(out), 16)
        self.assertEqual([o["slip_pos"] for o in out], list(range(16)))
        self.assertTrue(all("YES_PROP_NOT_PROT" not in o["hc_lints"] for o in out))
        with self.assertRaises(ValueError):
            hc.annotate_dabble_slip(sixteen[:15], self.cells)
        with self.assertRaises(ValueError):
            hc.annotate_dabble_slip(sixteen + [self._dabble_leg(16)], self.cells)

    def test_dabble_out_of_scope_league(self):
        out = hc.annotate_leg({"sport": "EPL", "leg_class": "moneyline"}, self.cells)
        self.assertIsNone(out["hc_sport"])
        self.assertIn("OUT_OF_SCOPE_SPORT", out["hc_lints"])


class Replay(unittest.TestCase):
    def test_nshift_recovers_a_known_shift(self):
        # 100 legs at 0.90 with 95 hits: the fitted shift moves 0.90 to 0.95.
        rows = [{"lx": hc.log_odds(0.9), "y": 1 if i < 95 else 0} for i in range(100)]
        d = hc.nshift(rows)
        self.assertAlmostEqual(hc.sigmoid(hc.log_odds(0.9) + d), 0.95, places=4)
        self.assertEqual(hc.nshift([]), 0.0)

    def test_gap_flags_asof_uses_only_earlier_threads(self):
        his = [{"s": "nba", "d": "2026-11-01"}, {"s": "nba", "d": "2026-12-25"}, {"s": "nhl", "d": "2026-12-26"}]
        window = [{"sp": "nba", "d": "2026-12-01", "y": 1}, {"sp": "nhl", "d": "2026-12-01", "y": 0},
                  {"sp": "nhl", "d": "2026-12-02", "y": 1}]
        early = hc.gap_flags_asof(his, window, "2026-12-20")
        self.assertTrue(early["nhl"])      # no NHL thread dated before Dec 20, legs placed
        self.assertFalse(early["nba"])
        late = hc.gap_flags_asof(his, window, "2026-12-27")
        self.assertFalse(late["nhl"])      # one of three threads, all misses: ratio 0.33
        self.assertFalse(late["mlb"])

    def test_replay_on_fixture_runs_and_is_bounded(self):
        posts = hc.read_jsonl(fx("posts_fx.jsonl"))
        placed = hc.read_jsonl(fx("placed_fx.jsonl"))
        rows = hc.wf_flag_replay(hc.hi_threads(posts), hc.placed_legs(placed), 3)
        self.assertTrue(len(rows) > 0)
        for r in rows:
            self.assertTrue(0 < r["p_pool"] < 1)
            self.assertTrue(0 < r["p_flag"] < 1)
            self.assertTrue(0.90 <= r["x"] < 1)
        sc = hc.score_rows(rows)
        self.assertEqual(sc["n"], len(rows))


class RealData(unittest.TestCase):
    @unittest.skipUnless(
        all(os.path.exists(p) for p in (hc.DEFAULT_POSTS, hc.DEFAULT_PLACED, hc.DEFAULT_LEDGER, hc.DEFAULT_STATE)),
        "source files not on disk")
    def test_golden_values(self):
        # Golden values hold for the harvest as of 2026-12-27 06:33 PT; a later
        # harvest pass changes thread counts and this test must be re-based.
        self.assertEqual(hc.selftest(), 0)


if __name__ == "__main__":
    unittest.main()
