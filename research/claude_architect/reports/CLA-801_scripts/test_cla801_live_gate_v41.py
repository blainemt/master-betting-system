"""Unit tests for cla801_live_gate_v41 (stdlib unittest).

Desk-checked, NOT executed: python3 needs approval in the CLA-801 runner.
Run with:  python3 -m unittest test_cla801_live_gate_v41  (from this folder)
"""
import json
import math
import os
import sys
import unittest
from dataclasses import replace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cla801_live_gate_v41 as g  # noqa: E402

# 2026-12-28 11:21 PT = 19:21 UTC
NOW = g.parse_epoch("2026-12-28T19:21:00+00:00")
GEN = "2026-12-28T11:21"
TIP = g.parse_epoch("2026-12-29T03:40:00+00:00")     # 7:40 PM PT, same PT date


def ctx(**kw):
    base = dict(now=NOW, gen_pt=GEN, sharp_age_build_min=0, stage="build", floor=0.90)
    base.update(kw)
    return g.Ctx(**base)


def leg(**kw):
    base = dict(ticker="KXNBAPTSPROT-26DEC28MINDEN-MINAEDWARDS5-20", side="yes", kind="prot_prop",
                sport="NBA", game_key="26DEC28MINDEN", ask=0.97, bid=0.95, start_utc=TIP,
                start_source="odds_api_commence", injury_status="Not listed", prob_source="model")
    base.update(kw)
    return g.Leg(**base)


def line(tk, gk, ask, bid, sport="NBA", side="no", ps="model"):
    return g.Leg(ticker=tk, side=side, kind="spread", sport=sport, game_key=gk, ask=ask, bid=bid,
                 start_utc=TIP, start_source="odds_api_commence", prob_source=ps)


class TestBlocks(unittest.TestCase):
    def test_clean_prot_eligible(self):
        v = g.gate(leg(), ctx())
        self.assertEqual(v.verdict, "ELIGIBLE")
        self.assertEqual(v.block, ())
        self.assertEqual(v.hold, ())

    def test_ingame_phase(self):
        self.assertIn("B_INGAME", g.gate(leg(phase="live"), ctx()).block)

    def test_ingame_started(self):
        self.assertIn("B_INGAME", g.gate(leg(start_utc=NOW - 60), ctx()).block)

    def test_ncaab_blocked(self):
        self.assertIn("B_NONCORE_OR_NCAAB", g.gate(leg(sport="NCAAB", kind="spread", side="no"), ctx()).block)

    def test_wide(self):
        self.assertIn("B_WIDE_GT8C", g.gate(line("X-1-A", "G1", 0.95, 0.86), ctx()).block)

    def test_ask_gt99(self):
        self.assertIn("B_ASK_GT99", g.gate(line("X-1-A", "G1", 1.0, 0.98), ctx()).block)

    def test_ask_below_floor(self):
        self.assertIn("B_ASK_BELOW_FLOOR", g.gate(line("X-1-A", "G1", 0.89, 0.87), ctx()).block)

    def test_prot_yes_under_96(self):
        self.assertIn("B_PROT_YES_LT96_OR_GT4C", g.gate(leg(ask=0.95, bid=0.94), ctx()).block)

    def test_prot_yes_wide_over_4c(self):
        self.assertIn("B_PROT_YES_LT96_OR_GT4C", g.gate(leg(ask=0.98, bid=0.93), ctx()).block)

    def test_player_no_ceiling(self):
        self.assertIn("B_PLAYER_NO_CEILING", g.gate(leg(side="no", kind="prot_prop"), ctx()).block)

    def test_unprotected_yes_prop(self):
        self.assertIn("B_YES_PROP_NOT_PROT", g.gate(leg(kind="player_prop"), ctx()).block)

    def test_protas_name_is_not_prot(self):
        # player name containing PROT in a standard series must not count as protected
        v = g.gate(leg(ticker="KXNHLPTS-26DEC28PITNYR-PITEPROTAS27-1", kind="player_prop", sport="NHL"), ctx())
        self.assertIn("B_YES_PROP_NOT_PROT", v.block)


class TestHolds(unittest.TestCase):
    def test_active_not_held(self):
        self.assertEqual(g.gate(leg(injury_status="Active"), ctx()).verdict, "ELIGIBLE")

    def test_null_not_held(self):
        self.assertEqual(g.gate(leg(injury_status=None), ctx()).verdict, "ELIGIBLE")

    def test_day_to_day_held(self):
        v = g.gate(leg(injury_status="Day-To-Day"), ctx())
        self.assertEqual(v.verdict, "HOLD_REQUOTE")
        self.assertIn("H_INJURY_LISTED", v.hold)

    def test_active_vs_not_listed_is_not_a_change(self):
        v = g.gate(leg(injury_status="Active", injury_status_at_build="Not listed", quote_ts=NOW), ctx(stage="place"))
        self.assertNotIn("H_INJURY_CHANGED", v.hold)

    def test_change_to_questionable_held_at_place(self):
        v = g.gate(leg(injury_status="Questionable", injury_status_at_build="Not listed", quote_ts=NOW),
                   ctx(stage="place"))
        self.assertIn("H_INJURY_CHANGED", v.hold)

    def test_nhl_held_before_1430(self):
        v = g.gate(line("KXNHLSPREAD-26DEC28LAVAN-VAN3", "26DEC28LAVAN", 0.93, 0.92, sport="NHL"), ctx())
        self.assertIn("H_NHL_GOALIES_UNCONFIRMED", v.hold)

    def test_nhl_released_after_1430_same_day(self):
        c = ctx(gen_pt="2026-12-28T14:35", now=g.parse_epoch("2026-12-28T22:35:00+00:00"))
        v = g.gate(line("KXNHLSPREAD-26DEC28LAVAN-VAN3", "26DEC28LAVAN", 0.93, 0.92, sport="NHL"), c)
        self.assertEqual(v.verdict, "ELIGIBLE")

    def test_nhl_not_released_for_tomorrow_game(self):
        c = ctx(gen_pt="2026-12-28T14:35", now=g.parse_epoch("2026-12-28T22:35:00+00:00"))
        x = replace(line("KXNHLSPREAD-26DEC29LAVAN-VAN3", "26DEC29LAVAN", 0.93, 0.92, sport="NHL"),
                    start_utc=TIP + 86400)
        self.assertIn("H_NHL_GOALIES_UNCONFIRMED", g.gate(x, c).hold)

    def test_goalies_confirmed_overrides_proxy(self):
        x = replace(line("KXNHLSPREAD-26DEC28LAVAN-VAN3", "26DEC28LAVAN", 0.93, 0.92, sport="NHL"),
                    goalies_confirmed=True)
        self.assertEqual(g.gate(x, ctx()).verdict, "ELIGIBLE")
        y = replace(x, goalies_confirmed=False)
        c = ctx(gen_pt="2026-12-28T15:00", now=g.parse_epoch("2026-12-28T23:00:00+00:00"))
        self.assertIn("H_NHL_GOALIES_UNCONFIRMED", g.gate(y, c).hold)

    def test_untrusted_start_held(self):
        v = g.gate(leg(start_source="kalshi_occurrence_datetime(unreliable)"), ctx())
        self.assertIn("H_START_UNTRUSTED", v.hold)
        self.assertIn("H_START_UNTRUSTED", g.gate(leg(start_source=None), ctx()).hold)

    def test_sharp_stale_boundary(self):
        x = line("X-1-A", "G1", 0.93, 0.92, ps="sharp")
        self.assertIn("H_SHARP_STALE", g.gate(x, ctx(sharp_age_build_min=41)).hold)
        self.assertNotIn("H_SHARP_STALE", g.gate(x, ctx(sharp_age_build_min=40)).hold)
        self.assertIn("H_SHARP_STALE", g.gate(x, ctx(sharp_age_build_min=None)).hold)
        self.assertNotIn("H_SHARP_STALE", g.gate(replace(x, prob_source="model"), ctx(sharp_age_build_min=None)).hold)

    def test_quote_stale_place_only(self):
        self.assertNotIn("H_QUOTE_STALE", g.gate(leg(), ctx(stage="build")).hold)
        self.assertIn("H_QUOTE_STALE", g.gate(leg(), ctx(stage="place")).hold)
        self.assertIn("H_QUOTE_STALE", g.gate(leg(quote_ts=NOW - 21 * 60), ctx(stage="place")).hold)
        self.assertNotIn("H_QUOTE_STALE", g.gate(leg(quote_ts=NOW - 19 * 60), ctx(stage="place")).hold)


class TestVerdictAndPurity(unittest.TestCase):
    def test_demote_ask_only(self):
        v = g.gate(line("X-1-A", "G1", 0.91, 0.88), ctx())
        self.assertEqual(v.verdict, "DEMOTE")
        self.assertIn("F_ASK_ONLY_ADMIT", v.flag)

    def test_early_build_flag(self):
        self.assertIn("F_EARLY_BUILD_REGATE_AT_PLACEMENT", g.gate(leg(), ctx()).flag)   # 8.3 h out

    def test_purity(self):
        x = leg(injury_status="Day-To-Day")
        before = repr(x)
        v1 = g.gate(x, ctx())
        v2 = g.gate(x, ctx())
        self.assertEqual(v1, v2)
        self.assertEqual(repr(x), before)
        v3 = g.gate(replace(x, injury_status="Not listed"), ctx())
        self.assertEqual(v3.hold, ())


class TestSelection(unittest.TestCase):
    def test_cap_same_player_and_game(self):
        a = leg(ticker="KXNBAPTSPROT-26DEC28MINDEN-MINAEDWARDS5-20", ask=0.98, bid=0.97)
        b = leg(ticker="KXNBAREBPROT-26DEC28MINDEN-MINAEDWARDS5-4", ask=0.97, bid=0.96)
        c = line("KXNBASPREAD-26DEC28MINDEN-DEN12", "26DEC28MINDEN", 0.95, 0.94)
        d = line("KXNBATOTAL-26DEC28MINDEN-260", "26DEC28MINDEN", 0.94, 0.93)
        e = leg(ticker="KXNBAPTSPROT-26DEC28MINDEN-DENNJOKIC15-20", ask=0.97, bid=0.96)
        out = g.capped([a, b, c, d, e])
        self.assertEqual([x.ticker for x in out], [a.ticker, c.ticker])   # b same player, d/e third leg of game

    def test_tau_order(self):
        x = line("A-1-A", "G1", 0.95, 0.94)   # tight: tau near 1
        y = line("B-1-B", "G2", 0.95, 0.90)   # wide
        vs = [g.gate(y, ctx()), g.gate(x, ctx())]
        ce = g.kalshi_ceiling(vs)
        self.assertEqual(ce["tickers"][0], x.key)
        self.assertAlmostEqual(ce["posted"], 1 / (0.95 * 0.95), places=9)

    def test_poisson_binomial(self):
        d = g.poisson_binomial_misses([0.9, 0.8])
        for got, want in zip(d, [0.72, 0.26, 0.02]):
            self.assertAlmostEqual(got, want, places=12)

    def test_dabble16_short(self):
        vs = [g.gate(line("T-%d-A" % i, "G%d" % i, 0.95, 0.94), ctx()) for i in range(10)]
        r = g.dabble16(vs)
        self.assertEqual(r["code"], "DABBLE16_SHORT")
        self.assertEqual(r["shortfall"], 6)

    def test_dabble16_full(self):
        vs = [g.gate(line("T-%d-A" % i, "G%d" % (i // 2), 0.96, 0.94), ctx()) for i in range(20)]
        r = g.dabble16(vs)
        self.assertEqual(r["n"], 16)
        self.assertAlmostEqual(r["p16_mid"], 0.95 ** 16, places=12)
        self.assertEqual(r["n_games"], 8)

    def test_regate_switches_player(self):
        p1 = leg(ticker="KXNBAPTSPROT-26DEC28MINDEN-MINAEDWARDS5-20", ask=0.97, bid=0.95)
        p2 = leg(ticker="KXNBAPTSPROT-26DEC28GSWPHX-PHXDBOOKER1-20", game_key="26DEC28GSWPHX", ask=0.97, bid=0.96)
        # at placement: p1 fell under 96c; same player safer-looking other rung offered; another player offered
        f1 = replace(p1, ask=0.95, bid=0.93, quote_ts=NOW)
        f1b = leg(ticker="KXNBAPTSPROT-26DEC28MINDEN-MINAEDWARDS5-15", ask=0.98, bid=0.97, quote_ts=NOW)
        f2 = replace(p2, quote_ts=NOW)
        f3 = leg(ticker="KXNBAPTSPROT-26DEC28MINDEN-DENJMURRAY27-15", ask=0.97, bid=0.96, quote_ts=NOW)
        fresh = [g.gate(x, ctx(stage="place")) for x in (f1, f1b, f2, f3)]
        r = g.regate_and_replace([p1, p2], fresh, n=2, mode="kalshi")
        self.assertEqual(r["flipped"], [p1.key])
        self.assertEqual(r["kept"], [p2.key])
        self.assertEqual(r["replaced_by"][p1.key], f3.key)
        self.assertNotIn(f1b.key, [x.key for x in r["legs"]])

    def test_rung_check(self):
        self.assertEqual(g.rung_check(44.2, 220.0)["code"], "RUNG_INFEASIBLE")
        self.assertTrue(g.rung_check(250.0, 220.0)["rung_feasible"])
        rows = g.ladder([g.gate(line("A-1-A", "G1", 0.95, 0.94), ctx())])
        self.assertTrue(all(r["code"] == "RUNG_INFEASIBLE" for r in rows))

    def test_sharp_age_by_snapshot(self):
        snaps = [{"T": 0, "fetched": 0}, {"T": 600, "fetched": 4}, {"T": 1800, "fetched": 0}, {"T": 3090, "fetched": 0}]
        self.assertEqual(g.sharp_age_by_snapshot(snaps), [None, 0, 20, 42])

    def test_shadow_rows(self):
        c = ctx(stage="place")
        v = g.gate(leg(quote_ts=NOW - 300), c)
        row = g.shadow_leg_row(v, c, verdict_at_build="ELIGIBLE")
        self.assertEqual(row["schema"], "cla801.leg_gate.v41")
        self.assertEqual(row["p_leg"], row["mid"])
        self.assertFalse(row["flipped"])
        self.assertAlmostEqual(row["quote_age_min"], 5.0)
        t = g.shadow_ticket_row("kalshi", "SHADOW", [v], c, rung=100, target_posted=220.0,
                                ceiling_posted_capped=1 / 0.97, stake_usd=5)
        self.assertEqual(t["schema"], "cla801.ticket.v41")
        self.assertFalse(t["rung_feasible"])
        self.assertEqual(t["stake_usd"], 5.0)


class TestFixtureParity(unittest.TestCase):
    def test_snapshot_1121_matches_jq(self):
        with open(os.path.join(HERE, "fixtures", "p3_fixture_snapshot.json")) as fh:
            snap = json.load(fh)
        with open(os.path.join(HERE, "fixtures", "p3_fixture_expected.json")) as fh:
            exp = json.load(fh)
        vs = g.gate_compact_snapshot(snap, sharp_age_build_min=exp["sage"])
        self.assertEqual(g.verdict_counts(vs), exp["v41"])
        self.assertEqual({v.key: v.code for v in vs}, exp["verdicts"])
        k = g.kalshi_ceiling(vs)
        self.assertEqual(k["n"], exp["kal_v41"]["n"])
        self.assertEqual(k["tickers"], exp["kal_v41"]["tickers"])
        self.assertAlmostEqual(k["posted"], exp["kal_v41"]["posted"], delta=0.006)
        knb = g.kalshi_ceiling(vs, include_nonblocked=True)
        self.assertEqual(knb["tickers"], exp["kal_v41_nonblk"]["tickers"])
        self.assertAlmostEqual(knb["posted"], exp["kal_v41_nonblk"]["posted"], delta=0.006)
        d = g.dabble16(vs)
        self.assertEqual(d["tickers"], exp["d16_v41"]["tickers"])
        self.assertAlmostEqual(d["p16_mid"], exp["d16_v41"]["p16"], delta=0.0006)
        self.assertAlmostEqual(d["p_le1_miss"], exp["d16_v41"]["ple1"], delta=0.0006)
        self.assertEqual(d["n_games"], exp["d16_v41"]["g"])


if __name__ == "__main__":
    unittest.main()
