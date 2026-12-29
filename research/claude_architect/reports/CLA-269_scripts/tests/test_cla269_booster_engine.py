#!/usr/bin/env python3
"""Unit tests for cla269_booster_engine.py (CLA-269, all-sport booster engine).

STATUS: NOT EXECUTED. The CLA-269 runner refused python3, so neither the port nor these
tests have run. Expected values are the outputs of the inline jq stages (fixture_expected_*.jsonl
and the shadow_*.jsonl files one folder up). Run on a machine where Python is allowed:

    python3 -m unittest tests/test_cla269_booster_engine.py -v      (from CLA-269_scripts/)

Groups
  (a) score parity with the jq stage on 18 fixture quotes
  (b) hand-checkable scoring cases
  (c) ticket assembly parity on the Dec 26 slate, configs K1 and K3
  (d) pre-bet audit parity on three real tickets
  (e) Dabble 16-leg selector, including the empty-event-id case
  (f) golden values read from the executed replay outputs
  (g) full-file parity with the jq outputs (skipped when an input file is absent)
"""
import math
import os
import sys
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
REPORTS = os.path.dirname(ROOT)
sys.path.insert(0, ROOT)

import cla269_booster_engine as eng  # noqa: E402


def here(name):
    return os.path.join(TESTS, name)


def up(name):
    return os.path.join(ROOT, name)


def sib(folder, name):
    return os.path.join(REPORTS, folder, name)


def have(*paths):
    return all(os.path.exists(x) for x in paths)


class Base(unittest.TestCase):
    def assertSame(self, got, exp, where="row"):
        """Deep equality with a 1e-9 tolerance on numbers; the message names the differing path."""
        if isinstance(exp, dict):
            self.assertIsInstance(got, dict, where)
            self.assertEqual(set(got), set(exp), where + ": keys")
            for k in exp:
                self.assertSame(got[k], exp[k], where + "." + str(k))
        elif isinstance(exp, list):
            self.assertIsInstance(got, list, where)
            self.assertEqual(len(got), len(exp), where + ": length")
            for i, (g, e) in enumerate(zip(got, exp)):
                self.assertSame(g, e, "%s[%d]" % (where, i))
        elif isinstance(exp, bool) or exp is None or isinstance(exp, str):
            self.assertEqual(got, exp, where)
        else:
            self.assertFalse(isinstance(got, bool) or got is None, where + ": expected a number")
            self.assertAlmostEqual(got, exp, delta=1e-9, msg=where)


def quote(tk, sd, a, b, size=10):
    return eng.score(eng.vet({"tk": tk, "sd": sd, "a": a, "b": b, "size": size}))


# ---------------------------------------------------------------- (a)
class TestScoreFixture(Base):
    def test_parity_with_jq_stage1(self):
        rows = eng.read_jsonl(here("fixture_vetted_in.jsonl"))
        exp = eng.read_jsonl(here("fixture_expected_score.jsonl"))
        self.assertEqual(len(rows), 18)
        self.assertEqual(len(exp), 18)
        for i, (q, e) in enumerate(zip(rows, exp)):
            self.assertSame(eng.score(q), e, "fixture[%d] %s" % (i, e["tk"]))

    def test_fixture_tier_counts(self):
        exp = eng.read_jsonl(here("fixture_expected_score.jsonl"))
        got = [eng.score(q)["tier"] for q in eng.read_jsonl(here("fixture_vetted_in.jsonl"))]
        self.assertEqual(got, [e["tier"] for e in exp])
        self.assertEqual(got.count("core"), 8)
        self.assertEqual(got.count("watch"), 1)
        self.assertEqual(got.count("filler"), 1)
        self.assertEqual(got.count("out"), 8)


# ---------------------------------------------------------------- (b)
class TestScoreHand(Base):
    def test_no_ceiling_92_91(self):
        s = quote("KXNBAPTS-26DEC27AAABBB-AAAPLAYER1-25", "no", 0.92, 0.91)
        self.assertEqual(s["mod"], "M2_no_ceiling")
        self.assertAlmostEqual(s["p_engine"], 0.915, delta=1e-12)
        self.assertAlmostEqual(s["kappa"], eng.r4(math.log(0.92) / math.log(0.915)), delta=1e-12)
        self.assertAlmostEqual(s["kappa"], 0.9387, delta=1e-9)
        self.assertAlmostEqual(s["eff"], eng.r4((1 / 0.92 - 1) / (1 - 0.915)), delta=1e-12)
        self.assertEqual(s["tier"], "core")
        self.assertTrue(s["kalshi_ok"])
        self.assertEqual(s["p_rule"], "mid")
        self.assertEqual(s["block"], [])

    def test_protected_floor_94c_is_filler_with_haircut(self):
        s = quote("KXNBAPTSPROT-26DEC27AAABBB-AAAPLAYER1-10", "yes", 0.94, 0.93)
        self.assertEqual(s["mod"], "M6_prot_floor")
        self.assertAlmostEqual(s["p_engine"], 0.88, delta=1e-12)
        self.assertEqual(s["p_rule"], "ask_minus_prot_haircut")
        self.assertEqual(s["tier"], "filler")
        self.assertIn("prot_below_96", s["monitors"])
        self.assertTrue(s["kalshi_ok"])

    def test_protected_floor_97c_is_core_at_mid(self):
        s = quote("KXNBAPTSPROT-26DEC27AAABBB-AAAPLAYER1-10", "yes", 0.97, 0.96)
        self.assertAlmostEqual(s["p_engine"], 0.965, delta=1e-12)
        self.assertEqual(s["p_rule"], "mid")
        self.assertEqual(s["tier"], "core")
        self.assertNotIn("prot_below_96", s["monitors"])

    def test_protected_floor_without_bid(self):
        s = eng.score(eng.vet({"tk": "KXNBAPTSPROT-26DEC27AAABBB-AAAPLAYER1-10", "sd": "yes", "a": 0.97, "b": None}))
        self.assertAlmostEqual(s["p_engine"], 0.96, delta=1e-12)
        self.assertEqual(s["p_rule"], "ask_minus_1c")
        self.assertIn("width_not_checked", s["monitors"])
        self.assertEqual(s["tier"], "core")

    def test_no_ceiling_98c_is_watch(self):
        s = quote("KXNBAREB-26DEC27AAABBB-AAAPLAYER1-12", "no", 0.98, 0.97)
        self.assertEqual(s["tier"], "watch")
        self.assertFalse(s["kalshi_ok"])
        self.assertIn("tail_98c_watch", s["monitors"])
        self.assertEqual(s["block"], [])

    def test_no_ceiling_99c_is_out(self):
        s = quote("KXNBAREB-26DEC27AAABBB-AAAPLAYER1-14", "no", 0.99, 0.98)
        self.assertEqual(s["tier"], "out")
        self.assertIn("ask_above_98c", s["block"])
        self.assertIn("maker_dropout_99c", s["monitors"])

    def test_ncaab_spread_no_is_core_but_not_for_kalshi(self):
        s = quote("KXNCAAMBSPREAD-26DEC27DUKEUNC-UNC12", "no", 0.93, 0.92)
        self.assertEqual(s["mod"], "M1_team_tail")
        self.assertEqual(s["tier"], "core")
        self.assertFalse(s["kalshi_ok"])
        self.assertEqual(s["kalshi_block"], ["ncaab_on_kalshi"])
        self.assertEqual(s["ukey"], "26DEC27DUKEUNC|margin")

    def test_standard_yes_prop_is_blocked(self):
        s = quote("KXNBAPTS-26DEC27AAABBB-AAAPLAYER1-10", "yes", 0.94, 0.93)
        self.assertEqual(s["tier"], "out")
        self.assertEqual(s["block"], ["yes_prop_needs_prot"])

    def test_wide_quote_and_one_sided_quote(self):
        s = quote("KXNBAPTS-26DEC27AAABBB-AAAPLAYER1-25", "no", 0.96, 0.90)
        self.assertEqual(s["block"], ["wide_quote"])
        s = eng.score(eng.vet({"tk": "KXNHLPTS-26DEC27AAABBB-AAAPLAYER1-2", "sd": "no", "a": 0.88, "b": None}))
        self.assertEqual(s["block"], ["no_two_sided_quote"])
        self.assertIsNone(s["p_engine"])

    def test_margin_unit_merges_spread_and_moneyline(self):
        a = quote("KXNFLSPREAD-26DEC27AAABBB-AAA14", "no", 0.93, 0.92)
        b = eng.score(eng.vet({"tk": "KXNFLGAME-26DEC27AAABBB-BBB", "sd": "yes", "a": 0.90, "b": 0.89, "size": 10}))
        c = quote("KXNFLTOTAL-26DEC27AAABBB-58", "no", 0.93, 0.92)
        self.assertEqual(a["ukey"], b["ukey"])
        self.assertNotEqual(a["ukey"], c["ukey"])

    def test_outcome_zero_survives(self):
        row = dict(eng.vet({"tk": "KXNBAPTS-26DEC27AAABBB-AAAPLAYER1-25", "sd": "no", "a": 0.92, "b": 0.91}), y=0)
        self.assertEqual(eng.score(row)["y"], 0)

    def test_jq_round_is_half_away_from_zero(self):
        self.assertEqual(eng.jq_round(2.5), 3)
        self.assertEqual(eng.jq_round(-2.5), -3)
        self.assertEqual(eng.jq_round(0.49999999999999994), 0)
        self.assertEqual(eng.r4(0.12346), 0.1235)
        self.assertEqual(eng.r3(0.3104), 0.31)

    def test_prot_haircut_state(self):
        self.assertEqual(eng.prot_haircut_state([]), 0.03)
        few = [{"a": 0.90, "y": 0}] * 29
        self.assertEqual(eng.prot_haircut_state(few), 0.03)
        legs = [{"a": 0.90, "y": 1}] * 34 + [{"a": 0.90, "y": 0}] * 6        # hit 85%, gap 5c
        self.assertAlmostEqual(eng.prot_haircut_state(legs), 0.05, delta=1e-9)
        low = [{"a": 0.90, "y": 1}] * 28 + [{"a": 0.90, "y": 0}] * 12         # hit 70%, gap 20c
        self.assertAlmostEqual(eng.prot_haircut_state(low), 0.08, delta=1e-12)
        high = [{"a": 0.90, "y": 1}] * 36 + [{"a": 0.90, "y": 0}] * 4         # hit 90%, gap 0c
        self.assertAlmostEqual(eng.prot_haircut_state(high), 0.03, delta=1e-12)
        core_only = [{"ask": 0.97, "y": 0}] * 50                                # 96c+ legs are ignored
        self.assertEqual(eng.prot_haircut_state(core_only), 0.03)


# ---------------------------------------------------------------- (c)
class TestBuildFixture(Base):
    @classmethod
    def setUpClass(cls):
        cls.legs = eng.read_jsonl(here("fixture_pool_in.jsonl"))
        cls.exp = eng.read_jsonl(here("fixture_expected_tickets.jsonl"))
        cls.got = eng.build(cls.legs, [eng.CONFIGS["K1"], eng.CONFIGS["K3"]])

    def test_fixture_sizes(self):
        self.assertEqual(len(self.legs), 3022)
        self.assertEqual(len(self.exp), 16)
        self.assertEqual(len(self.got), 16)

    def test_ticket_ids_and_legs(self):
        self.assertEqual([t["ticket_id"] for t in self.got], [t["ticket_id"] for t in self.exp])
        for g, e in zip(self.got, self.exp):
            self.assertEqual([(l["tk"], l["sd"]) for l in g["legs"]], [(l["tk"], l["sd"]) for l in e["legs"]],
                             e["ticket_id"])

    def test_ticket_numbers(self):
        for g, e in zip(self.got, self.exp):
            for f in ("n", "exp_miss", "p_clean", "p_le1", "mult_posted", "mult_est", "payout_if_clean", "miss"):
                self.assertAlmostEqual(g[f], e[f], delta=1e-9, msg=e["ticket_id"] + " " + f)

    def test_whole_rows(self):
        for g, e in zip(self.got, self.exp):
            self.assertSame(g, e, e["ticket_id"])

    def test_structure_rules(self):
        k1 = [t for t in self.got if t["cfg"] == "K1"]
        k3 = [t for t in self.got if t["cfg"] == "K3"]
        self.assertEqual(len(k1), 8)
        self.assertEqual(len(k3), 8)
        for t in self.got:
            self.assertTrue(t["checks"]["one_leg_per_game"], t["ticket_id"])
            self.assertTrue(t["checks"]["no_ncaab"], t["ticket_id"])
            self.assertTrue(t["checks"]["prot_on_every_yes_prop"], t["ticket_id"])
            self.assertLessEqual(t["exp_miss"], 0.69 + 1e-6, t["ticket_id"])
        copies = {}
        for t in k1:
            for l in t["legs"]:
                copies[(l["tk"], l["sd"])] = copies.get((l["tk"], l["sd"]), 0) + 1
        self.assertEqual(max(copies.values()), 1)          # copy cap 1
        copies = {}
        for t in k3:
            for l in t["legs"]:
                copies[(l["tk"], l["sd"])] = copies.get((l["tk"], l["sd"]), 0) + 1
        self.assertLessEqual(max(copies.values()), 4)       # copy cap 4
        self.assertEqual(sum(t["clean"] for t in k1), 5)    # Dec 26 fold: 5 of 8 clean
        self.assertEqual(sum(t["clean"] for t in k3), 0)    # Dec 26 fold under cap 4: none clean

    def test_pool_holds_one_leg_per_unit_and_ladder(self):
        pl = eng.pool(self.legs, eng.CONFIGS["K1"])
        self.assertEqual(len(set(l["ukey"] for l in pl)), len(pl))
        self.assertEqual(len(set(l["ladder"] for l in pl)), len(pl))
        self.assertTrue(all(l["tier"] == "core" and l["kalshi_ok"] for l in pl))
        kap = [l["kappa"] for l in pl]
        self.assertEqual(kap, sorted(kap, reverse=True))


# ---------------------------------------------------------------- (d)
class TestAudit(Base):
    @classmethod
    def setUpClass(cls):
        cls.legs = eng.read_jsonl(here("fixture_audit_legs.jsonl"))
        cls.exp = eng.read_jsonl(here("fixture_expected_audit.jsonl"))

    def test_fixture_sizes(self):
        self.assertEqual(len(self.legs), 15)
        self.assertEqual(len(self.exp), 3)

    def test_audit_leg_parity(self):
        for l in self.legs:
            g = eng.audit_leg(l["tk"], l["sd"], l["a"])
            for f in ("tk", "sd", "sport", "cls", "mod", "game", "ladder", "unit", "a", "p_engine", "tier",
                      "block", "prot_below_96"):
                self.assertSame(g[f], l[f], l["tk"] + "." + f)

    def test_audit_ticket_parity(self):
        got = eng.audit_tickets(self.legs)
        self.assertEqual([t["ticket"] for t in got], [t["ticket"] for t in self.exp])
        for g, e in zip(got, self.exp):
            self.assertSame(g, e, e["ticket"])

    def test_verdicts(self):
        got = {t["ticket"]: t for t in eng.audit_tickets(self.legs)}
        self.assertEqual(got["S2026KMZ2JKG2G3275DN4"]["verdict"], "BLOCK")
        self.assertEqual(got["S2026KMZ2JKG2G3275DN4"]["hard"], ["ncaab_on_kalshi"])
        self.assertEqual(got["S2026Q4YEAVWZLCCJNAY2"]["hard"], ["yes_prop_without_prot"])
        self.assertEqual(got["S2026Q4YEAVWZLCCJNAY2"]["warn"], ["unpriced_legs"])
        self.assertIsNone(got["S2026Q4YEAVWZLCCJNAY2"]["exp_miss"])
        w = got["S2026JA5MVF4SDIZGPESG"]
        self.assertEqual(w["verdict"], "WARN")
        self.assertEqual(w["warn"], ["miss_budget_exceeded", "same_game_legs", "prot_floor_below_96c"])
        self.assertAlmostEqual(w["exp_miss"], 1.12, delta=1e-9)

    def test_engine_ticket_passes_its_own_audit(self):
        pool_in = eng.read_jsonl(here("fixture_pool_in.jsonl"))
        by_key = {(l["tk"], l["sd"]): l for l in pool_in}
        t = eng.build(pool_in, [eng.CONFIGS["K1"]])[0]
        legs = [dict(by_key[(l["tk"], l["sd"])], ticket=t["ticket_id"], stake=5, contracts=None) for l in t["legs"]]
        # The assembly admits a leg while q <= B + 0.000001; the audit warns when the sum is
        # strictly above its budget. Give the audit the same tolerance so float fuzz at 0.69
        # cannot turn an engine ticket into a WARN.
        a = eng.audit_ticket(legs, miss_budget=eng.MISS_BUDGET_CLEAN + 0.000001)
        self.assertEqual(a["verdict"], "PASS")
        self.assertEqual(a["hard"], [])
        self.assertEqual(a["warn"], [])


# ---------------------------------------------------------------- (e)
def dab(i, ev, p=None, player=None, stat="points", lg="nba", side="less"):
    name = player or ("Player %02d" % i)
    return {"k": "2026-12-27|%s|%s|10.5|%s" % (name, stat, side), "date": "2026-12-27", "lg": lg, "stat": stat,
            "side": side, "ev": ev, "p": (0.60 + 0.005 * i) if p is None else p}


class TestDabble16(Base):
    def test_twenty_candidates_give_exactly_sixteen(self):
        cands = [dab(i, "E%d" % (i % 5)) for i in range(20)]          # 5 events, 4 players each
        r = eng.dabble16_select(cands)
        self.assertTrue(r["built"])
        self.assertIsNone(r["blocked_reason"])
        self.assertEqual(r["n_legs"], 16)
        self.assertEqual(len(r["legs"]), 16)
        self.assertEqual(len(set(l["player"] for l in r["legs"])), 16)
        per_event = {}
        for l in r["legs"]:
            per_event[l["ev"]] = per_event.get(l["ev"], 0) + 1
        self.assertLessEqual(max(per_event.values()), 4)
        self.assertEqual([l["p"] for l in r["legs"]], sorted([l["p"] for l in r["legs"]], reverse=True))
        self.assertEqual(r["rest_n"], 4)

    def test_event_cap_binds(self):
        cands = [dab(i, "E%d" % (i // 5)) for i in range(20)]         # 4 events, 5 players each
        r = eng.dabble16_select(cands)
        self.assertTrue(r["built"])
        per_event = {}
        for l in r["legs"]:
            per_event[l["ev"]] = per_event.get(l["ev"], 0) + 1
        self.assertEqual(sorted(per_event.values()), [4, 4, 4, 4])

    def test_one_leg_per_player(self):
        cands = [dab(i, "E%d" % (i % 5)) for i in range(19)]
        cands.append(dab(99, "E0", p=0.99, player="Player 00", stat="rebounds"))   # second leg, same player
        r = eng.dabble16_select(cands)
        self.assertTrue(r["built"])
        names = [l["player"] for l in r["legs"]]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(r["legs"][0]["stat"], "rebounds")                          # the higher-p leg is kept

    def test_fifteen_candidates_are_blocked(self):
        r = eng.dabble16_select([dab(i, "E%d" % (i % 5)) for i in range(15)])
        self.assertFalse(r["built"])
        self.assertEqual(r["blocked_reason"], "fewer_than_16_candidates")
        self.assertEqual(r["n_legs"], 0)
        self.assertEqual(r["legs"], [])
        self.assertIsNone(r["exp_hits"])

    def test_empty_event_ids_are_keyed_by_player(self):
        for ev in ("", None):
            r = eng.dabble16_select([dab(i, ev) for i in range(20)])
            self.assertTrue(r["built"], "ev=%r" % (ev,))                 # the old pooled key returned a block
            self.assertEqual(r["n_legs"], 16)
            self.assertEqual(r["n_event_unknown"], 20)

    def test_structural_under_breaks_ties(self):
        cands = [dab(i, "E%d" % (i % 5), p=0.70) for i in range(16)]
        cands.append(dab(50, "E9", p=0.70, lg="nhl", stat="goals"))
        r = eng.dabble16_select(cands)
        self.assertEqual(r["legs"][0]["stat"], "goals")
        self.assertEqual(r["structural_unders"], 1)

    def test_hit_pmf(self):
        self.assertSame(eng.hit_pmf([0.5, 0.5]), [0.25, 0.5, 0.25])
        f = eng.hit_pmf([0.7] * 16)
        self.assertEqual(len(f), 17)
        self.assertAlmostEqual(sum(f), 1.0, delta=1e-12)
        self.assertAlmostEqual(f[16], 0.7 ** 16, delta=1e-12)

    def test_fixture_slate_with_unknown_events(self):
        got = eng.dabble16_replay(eng.read_jsonl(here("fixture_dabble_in.jsonl")))
        exp = eng.read_jsonl(here("fixture_expected_dabble.jsonl"))
        self.assertEqual(len(got), 1)
        self.assertSame(got[0], exp[0], "2026-11-03")
        self.assertEqual(got[0]["n_candidates"], 23)
        self.assertEqual(got[0]["n_event_unknown"], 11)
        self.assertEqual(got[0]["hits"], 11)


# ---------------------------------------------------------------- (f)
class TestGolden(Base):
    @unittest.skipUnless(have(up("eng_legs_panel.jsonl")), "eng_legs_panel.jsonl absent")
    def test_panel_tiers(self):
        rows = eng.read_jsonl(up("eng_legs_panel.jsonl"))
        self.assertEqual(len(rows), 34514)
        n = {}
        for r in rows:
            n[r["tier"]] = n.get(r["tier"], 0) + 1
        self.assertEqual(n, {"core": 8025, "filler": 7381, "watch": 943, "out": 18165})
        self.assertEqual(sum(1 for r in rows if r["kalshi_ok"]), 8192)
        self.assertEqual(len(set(r["d"] for r in rows)), 22)
        self.assertEqual(sum(1 for r in rows if r["y"] is not None), 34125)

    @unittest.skipUnless(have(up("shadow_tickets_replay.jsonl")), "shadow_tickets_replay.jsonl absent")
    def test_ticket_replay(self):
        rows = eng.read_jsonl(up("shadow_tickets_replay.jsonl"))
        by = {}
        for t in rows:
            by.setdefault(t["cfg"], []).append(t)
        want = {"K1": (136, 79), "K2": (135, 87), "K3": (136, 64), "K6": (136, 80), "K4": (136, 63),
                "K5": (134, 96), "N1": (118, 63), "N2": (118, 65)}
        for cfg, (n, clean) in want.items():
            self.assertEqual(len(by[cfg]), n, cfg)
            self.assertEqual(sum(t["clean"] for t in by[cfg]), clean, cfg)

        def zero_slates(ts):
            d = {}
            for t in ts:
                d[t["d"]] = d.get(t["d"], 0) + t["clean"]
            return sum(1 for v in d.values() if v == 0), len(d)

        self.assertEqual(zero_slates(by["K3"]), (5, 17))
        self.assertEqual(zero_slates(by["K1"]), (0, 17))
        self.assertEqual(zero_slates(by["K6"]), (0, 17))
        self.assertAlmostEqual(sum(t["exp_miss"] for t in by["K1"]) / 136, 0.586, delta=0.0006)
        self.assertAlmostEqual(sum(t["miss"] for t in by["K1"]) / 136, 0.537, delta=0.0006)
        self.assertAlmostEqual(sum(t["p_clean"] for t in by["K1"]) / 136, 0.548, delta=0.0006)
        self.assertAlmostEqual(sum(t["clean"] * t["payout_if_clean"] for t in by["K1"]), 681.00, delta=0.006)
        self.assertAlmostEqual(sum(t["miss"] for t in by["N1"]) / 118, 0.636, delta=0.0006)
        self.assertAlmostEqual(sum(t["exp_miss"] for t in by["N1"]) / 118, 0.503, delta=0.0006)

    @unittest.skipUnless(have(up("shadow_tickets_20261227.jsonl")), "shadow_tickets_20261227.jsonl absent")
    def test_dec27_forward_tickets(self):
        rows = eng.read_jsonl(up("shadow_tickets_20261227.jsonl"))
        k1 = [t for t in rows if t["cfg"] == "LIVE_K1"]
        k5 = [t for t in rows if t["cfg"] == "LIVE_K5"]
        self.assertEqual((len(k1), sum(t["n"] for t in k1)), (8, 65))
        self.assertEqual((len(k5), sum(t["n"] for t in k5)), (8, 32))
        self.assertAlmostEqual(sum(t["p_clean"] for t in k1), 3.9411, delta=1e-6)
        self.assertAlmostEqual(sum(t["p_clean"] for t in k5), 5.5438, delta=1e-6)
        self.assertTrue(all(t["miss"] is None and t["clean"] is None for t in rows))   # ungraded

    @unittest.skipUnless(have(up("shadow_audit_replay.jsonl")), "shadow_audit_replay.jsonl absent")
    def test_audit_replay(self):
        rows = eng.read_jsonl(up("shadow_audit_replay.jsonl"))
        self.assertEqual(len(rows), 277)
        v = {}
        for t in rows:
            v[t["verdict"]] = v.get(t["verdict"], 0) + 1
        self.assertEqual(v, {"BLOCK": 190, "WARN": 87})
        self.assertEqual(v.get("PASS", 0), 0)
        self.assertEqual(sum(t["clean"] for t in rows), 4)
        self.assertAlmostEqual(sum(t["stake"] for t in rows), 661.141, delta=0.001)
        self.assertAlmostEqual(sum(t["returned"] for t in rows), 149.01, delta=0.001)
        self.assertEqual(sum(1 for t in rows if "miss_budget_exceeded" in t["warn"]), 231)
        self.assertEqual(sum(1 for t in rows if "yes_prop_without_prot" in t["hard"]), 135)
        self.assertEqual(sum(1 for t in rows if "ncaab_on_kalshi" in t["hard"]), 104)

    @unittest.skipUnless(have(up("shadow_dabble16_replay.jsonl")), "shadow_dabble16_replay.jsonl absent")
    def test_dabble_replay(self):
        rows = eng.read_jsonl(up("shadow_dabble16_replay.jsonl"))
        built = [r for r in rows if r["built"]]
        legs = [l for r in built for l in r["legs"]]
        self.assertEqual((len(rows), len(built), len(rows) - len(built)), (39, 30, 9))
        self.assertEqual((len(legs), sum(l["y"] for l in legs)), (480, 331))
        self.assertAlmostEqual(sum(r["exp_hits"] for r in built), 322.1133, delta=0.002)   # per-slate rounding
        brier = sum((l["y"] - l["p"]) ** 2 for l in legs) / len(legs)
        self.assertAlmostEqual(brier, 0.2077, delta=0.00006)
        m = sum(l["y"] for l in legs) / len(legs)
        self.assertAlmostEqual(sum((l["y"] - m) ** 2 for l in legs) / len(legs), 0.2141, delta=0.00006)
        su = [l for l in legs if l["su"] == 1]
        ot = [l for l in legs if l["su"] == 0]
        self.assertEqual((sum(l["y"] for l in su), len(su)), (112, 132))
        self.assertEqual((sum(l["y"] for l in ot), len(ot)), (219, 348))
        multi = [r for r in built if r["n_candidates"] > 16]
        self.assertEqual(len(multi), 15)
        self.assertEqual((sum(r["hits"] for r in multi), 16 * len(multi)), (162, 240))
        self.assertEqual((sum(r["rest_hits"] for r in multi), sum(r["rest_n"] for r in multi)), (223, 376))
        self.assertEqual(sum(1 for r in built if r["hits"] >= 13), 12)
        self.assertAlmostEqual(sum(r["p_13plus"] for r in built), 6.8941, delta=0.0002)
        unk = {r["date"]: (r["n_event_unknown"], r["n_candidates"]) for r in rows if r["n_event_unknown"] > 0}
        self.assertEqual(unk, {"2026-11-03": (11, 23), "2026-11-10": (25, 39), "2026-11-11": (42, 42)})


# ---------------------------------------------------------------- (g)
class TestFullParity(Base):
    @unittest.skipUnless(have(sib("CLA-262_scripts", "legs_panel.jsonl"), up("eng_legs_panel.jsonl")),
                         "panel inputs absent")
    def test_score_whole_panel(self):
        src = eng.read_jsonl(sib("CLA-262_scripts", "legs_panel.jsonl"))
        exp = eng.read_jsonl(up("eng_legs_panel.jsonl"))
        self.assertEqual(len(src), len(exp))
        for i, (q, e) in enumerate(zip(src, exp)):
            self.assertSame(eng.score(q), e, "panel[%d] %s" % (i, e["tk"]))

    @unittest.skipUnless(have(up("eng_legs_panel.jsonl"), up("shadow_tickets_replay.jsonl")), "replay files absent")
    def test_build_whole_replay(self):
        legs = eng.read_jsonl(up("eng_legs_panel.jsonl"))
        exp = eng.read_jsonl(up("shadow_tickets_replay.jsonl"))
        got = eng.build(legs, [eng.CONFIGS[c] for c in eng.REPLAY_ORDER])
        self.assertEqual(len(got), len(exp))
        for g, e in zip(got, exp):
            self.assertSame(g, e, e["ticket_id"])

    @unittest.skipUnless(have(sib("CLA-262_scripts", "legs_d27.jsonl"), up("shadow_legs_20261227.jsonl"),
                              up("shadow_tickets_20261227.jsonl")), "Dec 27 files absent")
    def test_dec27_score_and_build(self):
        src = eng.read_jsonl(sib("CLA-262_scripts", "legs_d27.jsonl"))
        exp = eng.read_jsonl(up("shadow_legs_20261227.jsonl"))
        self.assertEqual(len(src), 1295)
        scored = []
        for q, e in zip(src, exp):
            row = dict(eng.score(q), t=q.get("t"), tip=q.get("tip"))
            self.assertSame(row, e, e["tk"])
            scored.append(row)
        got = eng.build(scored, [eng.CONFIGS[c] for c in eng.LIVE_ORDER])
        want = eng.read_jsonl(up("shadow_tickets_20261227.jsonl"))
        self.assertEqual(len(got), len(want))
        for g, e in zip(got, want):
            self.assertSame(g, e, e["ticket_id"])

    @unittest.skipUnless(have(up("audit_legs_replay.jsonl"), up("shadow_audit_replay.jsonl")), "audit files absent")
    def test_audit_whole_replay(self):
        legs = eng.read_jsonl(up("audit_legs_replay.jsonl"))
        self.assertEqual(len(legs), 10953)
        for l in legs:
            g = eng.audit_leg(l["tk"], l["sd"], l["a"])
            for f in ("sport", "cls", "mod", "game", "ladder", "unit", "p_engine", "tier", "block", "prot_below_96"):
                self.assertSame(g[f], l[f], l["tk"] + "." + f)
        got = eng.audit_tickets(legs)
        exp = eng.read_jsonl(up("shadow_audit_replay.jsonl"))
        self.assertEqual(len(got), len(exp))
        for g, e in zip(got, exp):
            self.assertSame(g, e, e["ticket"])

    @unittest.skipUnless(have(sib("CLA-111_scripts", "wf_legs.jsonl"), up("shadow_dabble16_replay.jsonl")),
                         "Dabble files absent")
    def test_dabble_whole_replay(self):
        got = eng.dabble16_replay(eng.read_jsonl(sib("CLA-111_scripts", "wf_legs.jsonl")))
        exp = eng.read_jsonl(up("shadow_dabble16_replay.jsonl"))
        self.assertEqual(len(got), len(exp))
        for g, e in zip(got, exp):
            self.assertSame(g, e, e["date"])


if __name__ == "__main__":
    unittest.main()
