#!/usr/bin/env python3
"""Tests for cla303_series_tight_v2.py.

NOT EXECUTED: python3 was refused in the research runner on 2026-12-27. The same fixture and
expectations passed under jq (tests/v2_results.json: 17 rows, 241 field checks). Run with:

    python3 research/claude_architect/reports/CLA-303_scripts/test_cla303_series_tight_v2.py

No database, no network, no orders. The parity test reads pre-game quotes only; nothing here
reads a result for a game dated Dec 27 2026 or later.
"""
from __future__ import annotations

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cla303_series_tight_v2 as m  # noqa: E402

ASOF = m._utc_epoch("2026-12-27T16:15:00")
FIXTURE = os.path.join(HERE, "tests", "v2_fixture_in.jsonl")
EXPECTED = os.path.join(HERE, "tests", "v2_expected.json")
V1_SHADOW = os.path.join(HERE, "..", "CLA-264_scripts", "shadow_series_tight_2026-12-27.jsonl")
POOL_ROWS = os.path.join(HERE, "pool_dec27_0805.jsonl")
V2_SHADOW = os.path.join(HERE, "shadow_series_tight_v2_2026-12-27.jsonl")


def _fixture_rows():
    fx = m._read_jsonl(FIXTURE)
    return m.build_v2([r for r in fx if "schema" in r], [r for r in fx if "kind" in r], ASOF)


class StartRule(unittest.TestCase):
    def test_tracker_earlier_by_ten_minutes(self):
        st, src, cf, block = m.start_rule(1000 + 600, 1000, "odds_api_commence")
        self.assertEqual((st, src, cf, block), (1000, "tracker", 10, None))

    def test_pool_three_hours_late_is_a_conflict(self):
        st, src, cf, block = m.start_rule(1000 + 10800, 1000, None)
        self.assertEqual((st, src, cf, block), (1000, "tracker", 180, "start_time_conflict"))

    def test_pool_earlier_than_tracker_uses_pool_start(self):
        st, src, cf, block = m.start_rule(1000, 1000 + 3600, "odds_api_commence")
        self.assertEqual((st, src, cf, block), (1000, "tracker", -60, "start_time_conflict"))

    def test_exactly_thirty_minutes_is_not_a_conflict(self):
        self.assertIsNone(m.start_rule(1000 + 1800, 1000, None)[3])

    def test_odds_api_without_tracker(self):
        self.assertEqual(m.start_rule(5000, None, "odds_api_commence"), (5000, "odds_api", None, None))

    def test_unreliable_source_fails_closed(self):
        self.assertEqual(m.start_rule(5000, None, "kalshi_occurrence_datetime(unreliable)"),
                         (5000, "unverified", None, "start_time_unverified"))

    def test_missing_source_fails_closed(self):
        self.assertEqual(m.start_rule(5000, None, None), (5000, "unverified", None, "start_time_unverified"))

    def test_missing_pool_start_fails_closed(self):
        # the first jq text crashed here (defect S1); the guarded stage and the port fail closed
        self.assertEqual(m.start_rule(None, None, "odds_api_commence"),
                         (None, "unverified", None, "start_time_unverified"))


class Helpers(unittest.TestCase):
    def test_jq_round_half_away_from_zero(self):
        self.assertEqual(m.jq_round(2.5), 3.0)
        self.assertEqual(m.jq_round(-2.5), -3.0)
        self.assertEqual(m.jq_round(0.49999999999999994), 0.0)

    def test_times(self):
        self.assertEqual(m.pool_start_epoch("2026-12-28T00:10:00+00:00") - ASOF, 475 * 60)
        self.assertEqual(m.tracker_start_epoch("2026-12-27T16:00:00-08:00") - ASOF, 465 * 60)
        self.assertEqual(m.pt_string(m.tracker_start_epoch("2026-12-27T16:00:00-08:00")),
                         "2026-12-27T16:00:00-08:00")
        self.assertIsNone(m.pool_start_epoch(None))

    def test_slate_date_uses_month_map(self):
        self.assertEqual(m.slate_date_of("26DEC27AAABBB"), "2026-12-27")
        self.assertEqual(m.slate_date_of("27JAN03AAABBB"), "2027-01-03")
        self.assertIsNone(m.slate_date_of("XX"))

    def test_evidence_tier(self):
        self.assertEqual(m.evidence_tier({"family": "PLAYER_PROP", "series": "KXNBAPTS"}), "A_TRACKED_PROP")
        self.assertEqual(m.evidence_tier({"family": "PLAYER_PROP", "series": "KXNFLRECYDS"}), "D_UNTESTED")
        self.assertEqual(m.evidence_tier({"family": "PROT_PROP", "series": "KXNBAPTSPROT"}), "B_PROTECTED")
        self.assertEqual(m.evidence_tier({"family": "SPREAD", "series": "KXNBASPREAD"}), "C_LINE")

    def test_pool_rows_adapter(self):
        snap = {"generated_pt": "2026-12-27T08:05:13.123-08:00",
                "legs": [{"ticker": "KXNBASPREAD-26DEC27AAABBB-AAA17", "side": "no", "kind": "spread",
                          "series": "KXNBASPREAD", "game_key": "26DEC27AAABBB", "side_ask": 0.98,
                          "side_bid": 0.97, "floor_strike": 16.5, "start_utc": "2026-12-28T00:10:00+00:00",
                          "start_source": "odds_api_commence", "phase": "pregame"}]}
        r = m.pool_rows(snap)[0]
        self.assertEqual((r["ask"], r["bid"], r["strike"]), (0.98, 0.97, 16.5))
        self.assertEqual(r["gen_pt"], "2026-12-27T08:05:13-08:00")
        self.assertEqual(r["start"], "2026-12-28T00:10:00+00:00")
        self.assertIsNone(r["model_p"])


class FixtureExpectations(unittest.TestCase):
    def test_all_expectations(self):
        with open(EXPECTED, "r", encoding="utf-8") as fh:
            expected = json.load(fh)
        rows = _fixture_rows()
        self.assertEqual(len(rows), 17)
        self.assertEqual(len(expected), 17)
        self.assertEqual(m.check_expectations(rows, expected), [])

    def test_matches_the_jq_fixture_output(self):
        path = os.path.join(HERE, "tests", "v2_fixture_out.jsonl")
        if not os.path.exists(path):
            self.skipTest("tests/v2_fixture_out.jsonl not present")
        want = {m._key(r): r for r in m._read_jsonl(path)}
        got = {m._key(r): r for r in _fixture_rows()}
        self.assertEqual(set(got), set(want))
        diffs = []
        for k, w in want.items():
            for f in set(w) | set(got[k]):
                if not m.same(got[k].get(f), w.get(f)):
                    diffs.append((k, f, got[k].get(f), w.get(f)))
        self.assertEqual(diffs, [])

    def test_null_pool_start_fails_closed(self):
        pool = [{"kind": "spread", "ticker": "KXNBASPREAD-26DEC27ZZZYYY-ZZZ5", "side": "no",
                 "game_key": "26DEC27ZZZYYY", "ask": 0.9, "bid": 0.88, "start": None,
                 "start_source": "odds_api_commence", "gen_pt": "2026-12-27T08:05:00-08:00"}]
        r = m.build_v2([], pool, ASOF)[0]
        self.assertEqual(r["start_src"], "unverified")
        self.assertIn("start_time_unverified", r["blocks"])
        self.assertFalse(r["kalshi_parlay_ok"])
        self.assertEqual(r["audit"], "FAIL")
        self.assertIsNone(r["lead_min"])


class Picks(unittest.TestCase):
    def test_fixture_pick_lists(self):
        p = m.picks_v2(_fixture_rows())
        self.assertEqual(p["schema"], "cla303.picks_shadow.v2")
        self.assertFalse(p["graded"])
        # 8 tracker rows, 6 of them dabble_ref_ok: a 16-leg slip is impossible, so no slip at all
        self.assertEqual(p["dabble16_ref"]["status"], "NO_SLIP")
        self.assertEqual(p["dabble16_ref"]["legs"], [])
        # one leg per game: AAABBB (best p_use 0.975, ticker order puts the prop first),
        # CCCDDD (prop 0.895) and EEEFFF (spread 0.89)
        self.assertEqual([l["ticker"] for l in p["kalshi8_all_ok"]["legs"]],
                         ["KXNBAPTS-26DEC27AAABBB-AAAPLAYERE5-25", "KXNBAPTS-26DEC27CCCDDD-CCCPLAYERF6-10",
                          "KXNFLSPREAD-26DEC27EEEFFF-EEE10"])
        # protected anchors need the 96c floor: only the 0.97 leg qualifies
        self.assertEqual([l["ticker"] for l in p["prot_anchors_96c"]["legs"]],
                         ["KXNBAASTPROT-26DEC27AAABBB-AAAPLAYERC3-4"])
        # line boosters: the blocked total (start conflict) and the unverified NHL lines stay out
        self.assertEqual(sorted(l["ticker"] for l in p["line_boosters"]["legs"]),
                         ["KXNBASPREAD-26DEC27AAABBB-AAA17", "KXNFLSPREAD-26DEC27EEEFFF-EEE10"])


class RankAndPickerFix(unittest.TestCase):
    """Second pass, Dec 27: rung ranks sort on mid, and the picker takes only the safest rung.
    The same four cases ran under jq (tests/v2_rank_results.json)."""

    POOL = [
        {"kind": "prop", "ticker": "KXNBAREBPROT-26DEC27AAABBB-AAAPLAYERX1-8", "side": "yes",
         "game_key": "26DEC27AAABBB", "ask": 0.89, "bid": 0.86, "start": "2026-12-28T00:10:00+00:00",
         "start_source": "odds_api_commence", "gen_pt": "2026-12-27T08:05:00-08:00"},
        {"kind": "prop", "ticker": "KXNBAREBPROT-26DEC27AAABBB-AAAPLAYERX1-6", "side": "yes",
         "game_key": "26DEC27AAABBB", "ask": 0.91, "bid": 0.88, "start": "2026-12-28T00:10:00+00:00",
         "start_source": "odds_api_commence", "gen_pt": "2026-12-27T08:05:00-08:00"},
    ]

    def test_safest_rung_is_the_higher_mid_not_the_higher_p_use(self):
        rows = {r["ticker"][-2:]: r for r in m.build_v2([], self.POOL, ASOF)}
        # the band offset makes the riskier 8+ rung the higher p_use
        self.assertEqual((rows["-8"]["p_use"], rows["-6"]["p_use"]), (0.844, 0.842))
        self.assertEqual((rows["-6"]["rung_rank"], rows["-6"]["is_safest_rung"]), (1, True))
        self.assertEqual((rows["-8"]["rung_rank"], rows["-8"]["is_safest_rung"]), (2, False))

    def test_picker_takes_the_safest_rung(self):
        p = m.picks_v2(m.build_v2([], self.POOL, ASOF))
        self.assertEqual([l["ticker"] for l in p["kalshi8_all_ok"]["legs"]],
                         ["KXNBAREBPROT-26DEC27AAABBB-AAAPLAYERX1-6"])

    def test_capped_safest_rung_switches_player(self):
        rows = m.build_v2([], self.POOL, ASOF)
        for r in rows:
            if r["is_safest_rung"]:
                r["at_cap"] = True
        # the tighter 8+ rung must not take the slot
        self.assertEqual(m.picks_v2(rows)["kalshi8_all_ok"]["legs"], [])

    def test_slate_with_no_tight_row(self):
        # the first jq text stopped here with "Cannot iterate over null"
        pool = [{"kind": "spread", "ticker": "KXNBASPREAD-26DEC27AAABBB-AAA5", "side": "no",
                 "game_key": "26DEC27AAABBB", "ask": 0.99, "bid": 0.98,
                 "start": "2026-12-28T00:10:00+00:00", "start_source": "odds_api_commence",
                 "gen_pt": "2026-12-27T08:05:00-08:00"}]
        r = m.build_v2([], pool, ASOF)[0]
        self.assertEqual(r["quote_class"], "OUT_OF_BAND")
        self.assertIsNone(r["rung_rank"])
        self.assertIsNone(r["is_safest_rung"])


class ParityDec27(unittest.TestCase):
    """Rebuild the Dec 27 file from its two inputs and compare every field with the jq output."""

    def test_parity_with_jq_shadow_file(self):
        for path in (V1_SHADOW, POOL_ROWS, V2_SHADOW):
            if not os.path.exists(path):
                self.skipTest("missing " + path)
        want = m._read_jsonl(V2_SHADOW)
        got = m.build_v2(m._read_jsonl(V1_SHADOW), m._read_jsonl(POOL_ROWS), ASOF)
        self.assertEqual(len(got), len(want))
        self.assertEqual(len(want), 1883)
        widx = {m._key(r): r for r in want}
        diffs = []
        for g in got:
            w = widx.get(m._key(g))
            if w is None:
                diffs.append((m._key(g), "row", "missing in jq file", None))
                continue
            for f in set(w) | set(g):
                if not m.same(g.get(f), w.get(f)):
                    diffs.append((m._key(g), f, g.get(f), w.get(f)))
        self.assertEqual(diffs[:20], [])

    def test_golden_counts(self):
        if not os.path.exists(V2_SHADOW):
            self.skipTest("missing " + V2_SHADOW)
        rows = m._read_jsonl(V2_SHADOW)
        self.assertEqual(sum(1 for r in rows if r["src"] == "tracker"), 1295)
        self.assertEqual(sum(1 for r in rows if r["src"] == "pool"), 588)
        self.assertEqual(sum(1 for r in rows if r["start_src"] == "unverified"), 11)
        self.assertEqual(sum(1 for r in rows if r.get("kalshi_parlay_ok")), 1000)
        prot = [r for r in rows if r["family"] == "PROT_PROP" and r["side"] == "yes"
                and r["quote_class"] not in ("OUT_OF_BAND", "IN_PLAY_OR_AT_START")]
        self.assertEqual(len(prot), 461)
        self.assertEqual(sum(1 for r in prot if r["quote_class"] == "TIGHT"), 334)


if __name__ == "__main__":
    unittest.main(verbosity=2)
