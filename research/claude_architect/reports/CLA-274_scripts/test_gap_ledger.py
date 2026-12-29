#!/usr/bin/env python3
"""Tests for gap_ledger.py (CLA-274). NOT EXECUTED in the research runner (python refused).

Run from this folder:  python3 -I -m unittest test_gap_ledger -v

Part 1 asserts that the Python port reproduces every jq golden (floats within 1e-9,
everything else exact). Part 2 holds small worked examples with hand-checked numbers.
"""
import json
import os
import unittest

import gap_ledger as gl

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
TIP = "2026-12-27T17:30:00-08:00"
AT = "2026-12-27T08:13:11-08:00"


def jl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def jo(path):
    with open(path) as fh:
        return json.load(fh)


def leg(tk, side, ask, bid, **kw):
    row = {"sport": "nba", "g": "G1", "tip": TIP, "logged_at": AT, "tk": tk, "side": side, "ask": ask, "bid": bid}
    row.update(kw)
    return gl.leg_anchor(row)


class Golden(unittest.TestCase):
    def same(self, got, want, path="$"):
        if isinstance(want, bool) or want is None or isinstance(want, str):
            self.assertEqual(got, want, path)
        elif isinstance(want, (int, float)):
            self.assertFalse(isinstance(got, bool) or got is None, path)
            self.assertAlmostEqual(got, want, delta=1e-9, msg=path)
        elif isinstance(want, list):
            self.assertEqual(len(got), len(want), path)
            for i, (a, b) in enumerate(zip(got, want)):
                self.same(a, b, "%s[%d]" % (path, i))
        else:
            self.assertEqual(sorted(got), sorted(want), path)
            for k in want:
                self.same(got[k], want[k], path + "." + k)

    def test_legs_golden(self):                      # 26 rows
        for i, (a, b) in enumerate(zip(jl(os.path.join(T, "legs_in.jsonl")), jl(os.path.join(T, "legs_golden.jsonl")))):
            self.same(gl.leg_anchor(a), b, "leg%d" % (i + 1))

    def test_dabble_pool_legs_golden(self):          # 24 + 12 rows
        for name in ("ok", "short"):
            rows = jl(os.path.join(T, "dabble_pool_%s_in.jsonl" % name))
            gold = jl(os.path.join(T, "dabble_pool_%s_legs.jsonl" % name))
            self.assertEqual(len(rows), len(gold))
            for i, (a, b) in enumerate(zip(rows, gold)):
                self.same(gl.leg_anchor(a), b, "%s%d" % (name, i + 1))

    def test_tickets_golden(self):                   # 6 tickets
        for a, b in zip(jl(os.path.join(T, "tickets_in.jsonl")), jl(os.path.join(T, "tickets_golden.jsonl"))):
            self.same(gl.ticket_audit(a), b, a["ticket_id"])

    def test_dabble16_ok_golden(self):
        self.same(gl.dabble16(jl(os.path.join(T, "dabble_pool_ok_legs.jsonl"))), jo(os.path.join(T, "dabble16_ok_golden.json")))

    def test_dabble16_short_golden(self):
        self.same(gl.dabble16(jl(os.path.join(T, "dabble_pool_short_legs.jsonl"))), jo(os.path.join(T, "dabble16_short_golden.json")))

    def test_scorecard_small_golden(self):
        self.same(gl.scorecard(jl(os.path.join(T, "scorecard_small_in.jsonl"))), jo(os.path.join(T, "scorecard_small_golden.json")))

    def test_scorecard_dec26_golden(self):           # 1,265 real graded legs
        self.same(gl.scorecard(jl(os.path.join(HERE, "shadow_gap_legs_2026-12-26_graded.jsonl"))),
                  jo(os.path.join(HERE, "scorecard_2026-12-26.json")))

    def test_real_slate_leg_parity(self):            # 787 real legs, when the sibling pool is on disk
        pool = os.path.join(HERE, "..", "CLA-265_scripts", "pool_2026-12-27_0800.jsonl")
        if not os.path.exists(pool):
            self.skipTest("sibling pool file not present")
        gold = jl(os.path.join(HERE, "shadow_gap_legs_2026-12-27.jsonl"))
        rows = jl(pool)
        self.assertEqual(len(rows), len(gold))
        for i, (a, b) in enumerate(zip(rows, gold)):
            self.same(gl.leg_anchor(a), b, "pool%d" % i)


class Examples(unittest.TestCase):
    def test_tight_quote_uses_mid_and_is_secure(self):
        r = leg("KXNBAPTS-26DEC27MINGSW-MINADOSUNMU13-30", "no", 0.94, 0.91, cal_p=0.9387)
        self.assertEqual((r["p_anchor"], r["p_anchor_src"], r["tier"], r["kalshi_action"]), (0.925, "mid", "SECURE90", "OK"))
        self.assertEqual(r["p_gate"], 0.925)          # min(model 0.9387, mid 0.925)
        self.assertLess(r["edge_at_anchor"], 0)       # no edge at the executable price

    def test_model_cannot_lift_a_leg_to_90(self):
        r = leg("KXNBAPTS-26DEC27MINGSW-MINADOSUNMU13-25", "no", 0.86, 0.84, cal_p=0.95)
        self.assertEqual((r["p_anchor"], r["tier"], r["counts_as_90"]), (0.85, "PRICED", False))
        self.assertIn("MODEL_ABOVE_MARKET", r["flags"])

    def test_wide_quote_is_priced_below_mid_and_never_secure(self):
        r = leg("KXNBAAST-26DEC27CHAMIA-CHALBALL1-8", "no", 0.95, 0.87)
        self.assertEqual((r["p_anchor"], r["quote_state"], r["tier"]), (0.9204, "wide", "PRICED"))   # 0.95 - 0.37 * 0.08

    def test_empty_book_is_unpriced_and_excluded(self):
        for bid in (None, 0.25):
            r = leg("KXNBAREB-26DEC27MINGSW-MINRGOBERT27-12", "no", 0.93, bid)
            self.assertEqual((r["p_anchor"], r["tier"], r["kalshi_action"], r["dabble_action"]), (None, "UNPRICED", "EXCLUDE", "EXCLUDE"))

    def test_replay_mode_prices_an_ask_only_ledger_leg(self):
        r = leg("KXNBAPTS-26DEC26DETCHI-DETCCUNNINGHAM2-35", "no", 0.93, None, replay=True)
        self.assertEqual((r["p_anchor"], r["p_anchor_src"], r["thr"]), (0.92, "replay_ask_less_1pp", 35))

    def test_yes_player_prop_must_be_protected(self):
        r = leg("KXNBAREB-26DEC27CHAMIA-MIABADEBAYO13-6", "yes", 0.92, 0.90)
        self.assertEqual((r["cls"], r["kalshi_action"]), ("YES_PROP", "SWAP_TO_PROT"))

    def test_protected_yes_bands(self):
        want = {0.97: (0.96, "SECURE90", False), 0.93: (0.86, "PRICED", True), 0.87: (0.83, "PRICED", True), 0.80: (0.71, "PRICED", True)}
        for ask, (p, tier, under) in want.items():
            r = leg("KXNBAPTSPROT-26DEC27CHAMIA-MIABADEBAYO13-10", "yes", ask, None)
            self.assertEqual((r["cls"], r["p_anchor"], r["tier"], "PROT_UNDER_96" in r["flags"]), ("PROT_YES", p, tier, under))

    def test_protected_yes_with_twin_mid(self):
        r = leg("KXNBAPTSPROT-26DEC27CHAMIA-MIABADEBAYO13-10", "yes", 0.93, 0.90, twin_mid=0.86)
        self.assertEqual((r["p_anchor"], r["p_anchor_src"], r["flags"]), (0.86, "prot_twin_mid", []))

    def test_scope_and_in_play(self):
        r = leg("KXEPLGAME-26DEC27ARSCHE-ARS", "yes", 0.60, 0.58, sport="soccer")
        self.assertEqual((r["flags"], r["kalshi_action"], r["dabble_action"]), (["OUT_OF_SCOPE_SPORT"], "EXCLUDE", "EXCLUDE"))
        r = leg("KXNBAPTS-26DEC27MINGSW-MINADOSUNMU13-30", "no", 0.94, 0.92, logged_at="2026-12-27T18:00:00-08:00")
        self.assertEqual(r["kalshi_action"], "EXCLUDE")
        self.assertEqual(leg("KXNCAAMBSPREAD-26DEC26DUKEUNC-DUKE12", "no", 0.86, 0.84, sport="cbb")["sport"], "ncaab")

    def test_exposure_cap_switches_player_never_rung(self):
        r = leg("KXNBAREB-26DEC27MINGSW-MINRGOBERT27-14", "no", 0.95, 0.93, expo_usd=12, expo_cap_usd=12)
        self.assertEqual(r["kalshi_action"], "SWITCH_PLAYER")
        r = leg("KXNBAREB-26DEC27MINGSW-MINRGOBERT27-14", "no", 0.95, 0.93, expo_usd=4.5, expo_cap_usd=12)
        self.assertEqual(r["kalshi_action"], "OK")

    def test_zero_reach_shadow_flag(self):
        base = ("KXNBAPTS-26DEC26DETCHI-DETJDUREN0-25", "no", 0.95, 0.93)
        self.assertEqual(leg(*base, l20_n=20, l20_max=23)["g4_zero_reach"], 1)     # rung 25 from the ticker
        self.assertEqual(leg(*base, l20_n=20, l20_max=31)["g4_zero_reach"], 0)
        self.assertIsNone(leg(*base, l20_n=7, l20_max=12)["g4_zero_reach"])

    def test_game_level_classes(self):
        r = leg("KXNBATOTAL-26DEC27CHAMIA-242", "no", 0.93, 0.91)
        self.assertEqual((r["cls"], r["thr"], r["unit"]), ("TAIL", 242, "KXNBATOTAL-26DEC27CHAMIA"))
        self.assertEqual(leg("KXNCAAFGAME-26DEC27MINNUCF-MINN", "yes", 0.74, 0.72, sport="cfb")["cls"], "ML")

    def test_helpers(self):
        self.assertEqual([gl.jq_round(2.5), gl.jq_round(-2.5), gl.jq_round(0.5), gl.jq_round(1.4)], [3, -3, 1, 1])
        f = gl.pb([0.9, 0.8])
        for got, want in zip(f, [0.72, 0.26, 0.02]):
            self.assertAlmostEqual(got, want, places=12)
        for u, q in ((1.0, 0.998), (4.0, 3.7491), (7.0, 6.023), (9.0, 6.733)):
            self.assertAlmostEqual(gl.curve(u), q, places=9)

    def test_ticket_dollars(self):
        legs = [leg("KXNBAPTS-26DEC27MINGSW-MINADOSUNMU13-30", "no", 0.91, 0.89),
                leg("KXNBAREB-26DEC27CHAMIA-MIABPORTIS95-12", "no", 0.81, 0.79, g="G2")]
        t = gl.ticket_audit({"ticket_id": "X", "venue": "kalshi", "stake_usd": 10, "posted_multiple": 1.5, "protected_picks": True, "legs": legs})
        self.assertAlmostEqual(t["p_win_anchor"], 0.72, places=12)     # 0.90 * 0.80
        self.assertEqual((t["return_per_usd"], t["ev_usd"], t["payout_usd"], t["exp_miss"], t["verdict"]), (1.08, 0.8, 15, 0.3, "PASS"))
        t = gl.ticket_audit({"ticket_id": "Y", "venue": "kalshi", "stake_usd": 10, "posted_multiple": 1.5, "protected_picks": False, "legs": legs})
        self.assertEqual((t["verdict"], t["block_reasons"]), ("BLOCK", ["PROTECTED_PICKS_NOT_ON"]))

    def test_dabble_slips_are_exactly_16(self):
        pool = [gl.leg_anchor({"venue": "dabble", "sport": "nba", "side": "less", "novig_p": 0.80 + i / 1000.0, "unit": "P%02d" % i,
                               "g": "G%d" % (i // 2), "slate": "2026-12-27", "leg": "L%02d" % i}) for i in range(20)]
        slip = gl.dabble16(pool)
        self.assertEqual((slip["status"], slip["n_legs"], len(slip["legs"]), slip["quality"]), ("OK", 16, 16, "ALL_80"))
        self.assertEqual(gl.dabble16(pool[:15])["status"], "NO_SLIP")
        t15 = gl.ticket_audit({"ticket_id": "D15", "venue": "dabble", "stake_usd": 1, "posted_multiple": None, "legs": pool[:15]})
        self.assertEqual((t15["verdict"], t15["block_reasons"]), ("BLOCK", ["DABBLE_NOT_16_LEGS"]))
        t16 = gl.ticket_audit({"ticket_id": "D16", "venue": "dabble", "stake_usd": 1, "posted_multiple": None, "legs": pool[:16]})
        self.assertNotIn("DABBLE_NOT_16_LEGS", t16["block_reasons"])


if __name__ == "__main__":
    unittest.main()
