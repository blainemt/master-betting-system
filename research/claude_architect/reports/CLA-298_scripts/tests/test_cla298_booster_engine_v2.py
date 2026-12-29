#!/usr/bin/env python3
"""Unit tests for cla298_booster_engine_v2.py.

STATUS: NOT EXECUTED. The CLA-298 runner refused python3 (2026-12-27). The expected files
under tests/ were produced by the inline jq stages, so the first run of this file is the
first parity check of the port against the jq reference.

Run from the scripts folder:
  python3 -m unittest tests/test_cla298_booster_engine_v2.py -v

Groups
  (a) as-of selection fixture          (b) rescore fixture
  (c) switch-player fixture            (d) audit fixture: tolerance, stale, live leg
  (e) exposure fixture                 (f) golden values read from the saved outputs
  (g) full-file parity with every saved output (skipped when an input is absent)

Holdout: rows dated 2026-12-27 are ungraded. No test reads an outcome for that date;
group (f) asserts that the Dec 27 tickets carry no graded leg.
"""
import json
import math
import os
import sys
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
REPORTS = os.path.dirname(ROOT)
C269 = os.path.join(REPORTS, "CLA-269_scripts")
sys.path.insert(0, ROOT)

import cla298_booster_engine_v2 as eng  # noqa: E402


def load(path):
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def same(x, y, tol=1e-9):
    """Deep equality with a small float tolerance; bool and number are kept apart."""
    if isinstance(x, bool) or isinstance(y, bool):
        return x is y
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        return math.isclose(x, y, rel_tol=0, abs_tol=tol)
    if isinstance(x, dict) and isinstance(y, dict):
        return set(x) == set(y) and all(same(x[k], y[k], tol) for k in x)
    if isinstance(x, list) and isinstance(y, list):
        return len(x) == len(y) and all(same(u, v, tol) for u, v in zip(x, y))
    return x == y


class Base(unittest.TestCase):
    def assertRows(self, got, want):
        self.assertEqual(len(got), len(want))
        for i, (g, w) in enumerate(zip(got, want)):
            if not same(g, w):
                keys = sorted(set(g) | set(w)) if isinstance(g, dict) and isinstance(w, dict) else []
                diff = [k for k in keys if not same(g.get(k), w.get(k))]
                self.fail("row %d differs on %s\n got  %s\n want %s" % (i, diff, g, w))


class A_Asof(Base):
    def setUp(self):
        self.rows = load(os.path.join(TESTS, "fixture_asof_in.jsonl"))
        self.want = load(os.path.join(TESTS, "fixture_asof_expected.jsonl"))

    def test_fixture(self):
        self.assertRows(eng.asof_select(self.rows), self.want)

    def test_cases(self):
        got = {(q["lead"], q["tk"]): q for q in eng.asof_select(self.rows)}
        self.assertEqual(len(got), 7)
        pts = "KXNBAPTS-26DEC16AAABBB-AAAXONE1-25"
        # first tip 16:00, so the build times are 15:30 (lead 30) and 13:00 (lead 180)
        self.assertEqual(got[(30, pts)]["tb"], "2026-12-16T15:30:00")
        self.assertEqual(got[(180, pts)]["tb"], "2026-12-16T13:00:00")
        # the 15:45 quote is after both build times; lead 30 keeps 14:45, lead 180 keeps 12:30
        self.assertEqual((got[(30, pts)]["a"], got[(30, pts)]["age_min"]), (0.93, 45))
        self.assertEqual((got[(180, pts)]["a"], got[(180, pts)]["age_min"]), (0.92, 30))
        # a leg first quoted after the build time is absent
        self.assertFalse(any(tk.startswith("KXNBAAST") for _, tk in got))
        # a quote logged exactly at the build time is kept; the same leg is absent at lead 180
        prot = "KXNBAPTSPROT-26DEC16CCCDDD-CCCVFIVE5-10"
        self.assertEqual(got[(30, prot)]["age_min"], 0)
        self.assertNotIn((180, prot), got)
        # an old single quote stays, with its age
        self.assertEqual(got[(30, "KXNBA3PT-26DEC16AAABBB-BBBWFOUR4-5")]["age_min"], 390)

    def test_tie_keeps_later_row(self):
        rows = [dict(self.rows[0], a=0.5), dict(self.rows[0], a=0.6)]
        got = eng.asof_select(rows, leads=(30,))
        self.assertEqual(got[0]["a"], 0.6)


class B_Rescore(Base):
    def setUp(self):
        self.rows = load(os.path.join(TESTS, "fixture_rescore_in.jsonl"))
        self.want = load(os.path.join(TESTS, "fixture_rescore_expected.jsonl"))

    def test_fixture(self):
        self.assertRows(eng.rescore_join(self.rows), self.want)

    def test_cases(self):
        got = {(r["lead"], r["tk"]): r for r in eng.rescore_join(self.rows)}
        self.assertEqual(len(got), 8)
        core = got[(30, "KXNBAPTS-26DEC16GSWIND-GSWBWILLIAMS10-20")]
        self.assertEqual((core["tier"], core["p_engine"], core["kappa"]), ("core", 0.895, 0.9498))
        # the same leg three hours before the first tip was one cent lower: filler
        early = got[(180, "KXNBAPTS-26DEC16GSWIND-GSWBWILLIAMS10-20")]
        self.assertEqual((early["tier"], early["a"], early["tier_last"]), ("filler", 0.89, "core"))
        self.assertEqual(got[(30, "KXNBAPTS-26DEC16SASTOR-SASDHARPER2-25")]["tier"], "filler")
        watch = got[(30, "KXNBAREB-26DEC16UTACHI-CHIIOKORO35-8")]
        self.assertEqual(watch["tier"], "watch")
        self.assertIn("tail_98c_watch", watch["monitors"])
        self.assertEqual(got[(30, "KXNBAREB-26DEC16PHXDET-DETKHUERTERSF-2")]["block"],
                         ["yes_prop_needs_prot", "wide_quote"])
        self.assertEqual(got[(30, "KXNBAPTS-26DEC16MILHOU-HOUMSMART36-5")]["block"],
                         ["yes_prop_needs_prot", "ask_below_80c"])
        self.assertEqual(got[(30, "KXNBAPTS-26DEC16SASTOR-SASDHARPER2-10")]["block"], ["yes_prop_needs_prot"])
        stale = got[(30, "KXNBAPTS-26DEC16UTACHI-UTALMARKKANEN23-30")]
        self.assertEqual((stale["tier"], stale["age_min"]), ("core", 142))
        self.assertIn("stale_quote_120m", stale["monitors"])

    def test_live_leg_block(self):
        q = {"lead": 30, "a": 0.93, "b": 0.92, "t": "2026-12-16T14:00:00-08:00",
             "tip": "2026-12-16T15:00:00-08:00", "tb": "2026-12-16T15:30:00", "age_min": 90, "own_lead_min": 60}
        r = {"d": "2026-12-16", "tk": "X", "sd": "no", "sport": "nba", "mod": "M2_no_ceiling", "block": []}
        row = eng.rescore(r, q)
        self.assertEqual((row["tier"], row["block"]), ("out", ["live_leg_unmodeled"]))

    def test_prot_floor(self):
        q = {"lead": 30, "a": 0.94, "b": 0.92, "t": "2026-12-16T14:00:00-08:00",
             "tip": "2026-12-16T19:00:00-08:00", "tb": "2026-12-16T15:30:00", "age_min": 90, "own_lead_min": 300}
        r = {"d": "2026-12-16", "tk": "P", "sd": "yes", "sport": "nba", "mod": "M6_prot_floor", "block": []}
        row = eng.rescore(r, q)
        self.assertEqual((row["tier"], row["p_engine"], row["p_rule"]), ("filler", 0.88, "ask_minus_prot_haircut"))
        self.assertIn("prot_below_96", row["monitors"])
        row = eng.rescore(r, dict(q, a=0.97, b=0.96))
        self.assertEqual((row["tier"], row["p_engine"], row["p_rule"]), ("core", 0.965, "mid"))


class C_SwitchPlayer(Base):
    def setUp(self):
        self.rows = load(os.path.join(TESTS, "fixture_switch_player_in.jsonl"))
        self.want = load(os.path.join(TESTS, "fixture_switch_player_expected.jsonl"))
        self.got = eng.build(self.rows, [eng.CONFIGS[k] for k in eng.FIXTURE_ORDER])
        self.by = {r["ticket_id"]: r for r in self.got}

    def tks(self, tid):
        return [l["tk"] for l in self.by[tid]["legs"]]

    def test_fixture(self):
        self.assertRows(self.got, self.want)

    def test_no_cap_puts_safest_rung_on_ticket_0(self):
        self.assertEqual(self.tks("2026-12-27-U0-L30-0"),
                         ["KXNBAAST-G4-DDD4-10", "KXNBAPTS-G3-CCC3-25", "KXNBAPTS-G1-AAA1-30"])
        self.assertEqual(self.tks("2026-12-27-U0-L30-1"), ["KXNBAREB-G1-EEE5-12", "KXNBAPTS-G2-BBB2-30"])
        self.assertEqual(self.by["2026-12-27-U0-L30-0"]["capped_units_skipped"], 0)

    def test_capped_player_is_skipped_not_tightened(self):
        # $10 already rides on G1|AAA1 and the cap is $10: the player gets no leg at all.
        u1 = [r for r in self.got if r["cfg"] == "U1"]
        self.assertEqual([r["capped_units_skipped"] for r in u1], [1, 1])
        held = [l["tk"] for r in u1 for l in r["legs"]]
        self.assertFalse(any("AAA1" in tk for tk in held))
        self.assertNotIn("KXNBAPTS-G1-AAA1-25", held)   # the tighter rung is never offered
        self.assertNotIn("KXNBAREB-G1-AAA1-12", held)   # nor another stat of the same player
        self.assertEqual(self.tks("2026-12-27-U1-L30-0"), ["KXNBAAST-G4-DDD4-10", "KXNBAPTS-G3-CCC3-25"])
        self.assertEqual(self.tks("2026-12-27-U1-L30-1"), ["KXNBAREB-G1-EEE5-12", "KXNBAPTS-G2-BBB2-30"])

    def test_room_under_the_cap_admits_the_player_again(self):
        self.assertEqual(self.tks("2026-12-27-U2-L30-0"), self.tks("2026-12-27-U0-L30-0"))
        self.assertEqual(self.by["2026-12-27-U2-L30-0"]["capped_units_skipped"], 0)

    def test_ticket_numbers(self):
        t = self.by["2026-12-27-U0-L30-0"]
        self.assertEqual((t["n"], t["exp_miss"], t["p_clean"], t["mult_posted"], t["payout_if_clean"]),
                         (3, 0.215, 0.7998, 1.2303, 6.15))
        self.assertTrue(t["checks"]["one_leg_per_game"] and t["checks"]["no_live_leg"])
        self.assertIsNone(t["clean"])


class D_Audit(Base):
    def setUp(self):
        self.rows = load(os.path.join(TESTS, "fixture_audit_in.jsonl"))
        self.want = load(os.path.join(TESTS, "fixture_audit_expected.jsonl"))
        self.got = eng.audit(self.rows)
        self.by = {r["ticket"]: r for r in self.got}

    def test_fixture(self):
        self.assertRows(self.got, self.want)

    def test_verdicts(self):
        self.assertEqual(self.by["2026-12-04-A1S-L30-3"]["verdict"], "PASS")
        self.assertEqual(self.by["S2026KMZ2JKG2G3275DN4"]["hard"], ["ncaab_on_kalshi"])
        self.assertEqual(self.by["S2026JA5MVF4SDIZGPESG"]["warn"],
                         ["miss_budget_exceeded", "same_game_legs", "prot_floor_below_96c"])

    def test_budget_tolerance(self):
        t = self.by["2026-12-26-A1S-L30-6"]
        self.assertGreater(t["exp_miss_raw"], 0.69)          # 0.6900000000000001 from float addition
        self.assertEqual((t["verdict"], t["warn"]), ("PASS", []))

    def test_stale_quote_warns(self):
        t = self.by["2026-12-11-A1-L30-0"]
        self.assertEqual((t["verdict"], t["warn"]), ("WARN", ["stale_quote_legs"]))

    def test_live_leg_blocks(self):
        t = self.by["2026-12-04-A1S-L30-3-LIVEFIX"]
        self.assertEqual((t["verdict"], t["hard"], t["counts"]["live"]), ("BLOCK", ["live_leg_unmodeled"], 1))


class E_Exposure(Base):
    def setUp(self):
        self.rows = load(os.path.join(TESTS, "fixture_exposure_in.jsonl"))
        self.want = load(os.path.join(TESTS, "fixture_exposure_expected.jsonl"))

    def test_fixture(self):
        self.assertRows(eng.exposure_ledger(self.rows), self.want)

    def test_shared_unit(self):
        got = {r["ukey"]: r for r in eng.exposure_ledger(self.rows)}
        self.assertEqual(len(got), 15)
        j = got["26DEC25DENGSW|DENNJOKIC15"]
        self.assertEqual((j["tickets"], j["dollars"], j["missed"]), (3, 4.5, 0))
        self.assertEqual(got["26DEC25MIABOS|MIAGANTETOKOUNMPO7"]["missed"], 1)

    def test_margin_unit(self):
        rows = [{"ticket": "T", "d": "2026-12-25", "sport": "nba", "game": "G", "unit": "G|spread", "stake": 1, "y": 1},
                {"ticket": "T", "d": "2026-12-25", "sport": "nba", "game": "G", "unit": "G|moneyline", "stake": 1, "y": 1}]
        got = eng.exposure_ledger(rows)
        self.assertEqual([(r["ukey"], r["tickets"], r["dollars"]) for r in got], [("G|margin", 1, 1)])


def _need(*paths):
    return unittest.skipUnless(all(os.path.exists(p) for p in paths), "input file absent")


P = lambda name: os.path.join(ROOT, name)


class F_Golden(Base):
    @_need(P("asof_quotes.jsonl"))
    def test_asof_rows(self):
        rows = load(P("asof_quotes.jsonl"))
        self.assertEqual(len([r for r in rows if r["lead"] == 30]), 18741)
        self.assertEqual(len([r for r in rows if r["lead"] == 180]), 13755)

    @_need(P("asof_legs.jsonl"))
    def test_tiers(self):
        rows = [r for r in load(P("asof_legs.jsonl")) if r["lead"] == 30]
        n = lambda t: len([r for r in rows if r["tier"] == t])
        self.assertEqual((n("core"), n("filler"), n("watch"), n("out")), (3756, 4519, 223, 10109))

    @_need(P("shadow_tickets_asof.jsonl"))
    def test_tickets(self):
        rows = [r for r in load(P("shadow_tickets_asof.jsonl")) if r["lead"] == 30]
        for cfg, tickets, clean in (("A1", 136, 83), ("A1S", 128, 74), ("A2S", 127, 68), ("A5S", 125, 96)):
            g = [r for r in rows if r["cfg"] == cfg]
            self.assertEqual((len(g), sum(r["clean"] for r in g)), (tickets, clean), cfg)
        live = [r for r in rows if r["cfg"] == "LIVE2_K1"]
        self.assertEqual((len(live), sum(r["n"] for r in live)), (8, 66))
        self.assertTrue(all(r["d"] == "2026-12-27" and r["clean"] is None for r in live))
        self.assertTrue(all(l["y"] is None for r in live for l in r["legs"]))   # holdout stays closed

    @_need(P("shadow_tickets_exposure.jsonl"))
    def test_exposure_tickets(self):
        rows = load(P("shadow_tickets_exposure.jsonl"))
        for cfg, tickets, clean in (("AX10", 116, 66), ("AX5", 83, 47)):
            g = [r for r in rows if r["cfg"] == cfg]
            self.assertEqual((len(g), sum(r["clean"] for r in g)), (tickets, clean), cfg)

    @_need(P("shadow_audit_v2.jsonl"))
    def test_audit(self):
        rows = load(P("shadow_audit_v2.jsonl"))
        n = lambda cfg, v: len([r for r in rows if r["cfg"] == cfg and r["verdict"] == v])
        self.assertEqual((n("real", "BLOCK"), n("real", "WARN"), n("real", "PASS")), (190, 87, 0))
        self.assertEqual((n("A1S-L30", "PASS"), n("A1S-L30", "WARN"), n("A1S-L30", "BLOCK")), (128, 0, 0))
        self.assertEqual((n("A1-L30", "PASS"), n("A1-L30", "WARN")), (51, 85))


class G_Parity(Base):
    @_need(P("ft_slim.jsonl"), P("asof_quotes.jsonl"))
    def test_stage0(self):
        self.assertRows(eng.asof_select(load(P("ft_slim.jsonl"))), load(P("asof_quotes.jsonl")))

    @_need(P("asof_quotes.jsonl"), os.path.join(C269, "eng_legs_panel.jsonl"),
           os.path.join(C269, "shadow_legs_20261227.jsonl"), P("asof_legs.jsonl"))
    def test_stage1(self):
        rows = (load(P("asof_quotes.jsonl")) + load(os.path.join(C269, "eng_legs_panel.jsonl"))
                + load(os.path.join(C269, "shadow_legs_20261227.jsonl")))
        self.assertRows(eng.rescore_join(rows), load(P("asof_legs.jsonl")))

    @_need(P("asof_legs.jsonl"), P("shadow_tickets_asof.jsonl"))
    def test_stage2(self):
        got = eng.build(load(P("asof_legs.jsonl")), [eng.CONFIGS[k] for k in eng.MAIN_ORDER])
        self.assertRows(got, load(P("shadow_tickets_asof.jsonl")))

    @_need(P("asof_legs_l30.jsonl"), P("exposure_real.jsonl"), P("shadow_tickets_exposure.jsonl"))
    def test_stage2_exposure(self):
        rows = load(P("asof_legs_l30.jsonl")) + load(P("exposure_real.jsonl"))
        got = eng.build(rows, [eng.CONFIGS[k] for k in eng.EXPOSURE_ORDER])
        self.assertRows(got, load(P("shadow_tickets_exposure.jsonl")))

    @_need(os.path.join(C269, "audit_legs_replay.jsonl"), P("exposure_real.jsonl"))
    def test_stage4b(self):
        got = eng.exposure_ledger(load(os.path.join(C269, "audit_legs_replay.jsonl")))
        self.assertRows(got, load(P("exposure_real.jsonl")))

    @_need(os.path.join(C269, "audit_legs_replay.jsonl"), P("shadow_tickets_asof.jsonl"), P("shadow_audit_v2.jsonl"))
    def test_stage4(self):
        rows = load(os.path.join(C269, "audit_legs_replay.jsonl")) + load(P("shadow_tickets_asof.jsonl"))
        self.assertRows(eng.audit(rows), load(P("shadow_audit_v2.jsonl")))


if __name__ == "__main__":
    unittest.main()
