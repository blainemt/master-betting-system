"""Unit tests for gate702.py (CLA-702).

NOT EXECUTED in this runner (python3 was refused). Parity expectations come from the jq stage that
did run: fixtures/gate_expected.jsonl = programs/stage_b_gate_v3.jq applied to
fixtures/gate_inputs.jsonl (each row carries an `fx` id; the jq copies it into the output).

Run with:  python3 -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-702_scripts/test_gate702.py
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import gate702 as g  # noqa: E402

FX_IN = os.path.join(HERE, "fixtures", "gate_inputs.jsonl")
FX_OUT = os.path.join(HERE, "fixtures", "gate_expected.jsonl")


def load(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def by_fx():
    ins = {r["fx"]: r for r in load(FX_IN)}
    outs = {r["fx"]: r for r in load(FX_OUT)}
    return ins, outs


BASE = {
    "schema": "cla702.gate_input.v1", "leg": "KXNBAPTSPROT-26DEC03CLECHI-CHIAAA1-20:yes", "sport": "nba",
    "market": "player_points", "game": "G1", "player": "Player A", "d": "2026-12-03",
    "tip": 1796317200, "tip_source": "espn", "pool_t": 1796313658, "t_screen": 1796310000,
    "ask_screen": 0.97, "bid_screen": 0.96, "cal_p": 0.97, "t_place": 1796314198,
    "ask_place": 0.97, "bid_place": 0.96, "t_prev": None, "ask_prev": None, "bid_prev": None,
    "now": 1796314258, "floor": 0.90, "venue": "kalshi", "prot_twin": False, "include_ncaab": False,
    "screened": True, "seen_at_screen": True, "book_holds": 0, "news_age_min": None,
    "sharp_move_pts": None, "sharp_update_age_min": None, "y": None,
}


def mk(**kw):
    r = dict(BASE)
    r.update(kw)
    return r


class TestJqHelpers(unittest.TestCase):
    def test_jround_half_away_from_zero(self):
        self.assertEqual(g.jround(2.5), 3)
        self.assertEqual(g.jround(-2.5), -3)
        self.assertEqual(g.jround(0.29 * 100), 29)   # 28.999999999999996
        self.assertEqual(g.jround(0.57 * 100), 57)   # 56.99999999999999

    def test_jalt_treats_false_as_missing(self):
        self.assertEqual(g.jalt(False, 7), 7)
        self.assertEqual(g.jalt(None, 7), 7)
        self.assertEqual(g.jalt(0, 7), 0)


class TestParityWithJq(unittest.TestCase):
    KEYS_EXACT = ("action", "rule", "leg_class", "width_c", "flags", "placeable_leg", "venue", "lead_min_place")
    KEYS_FLOAT = ("p_leg", "mid_place", "qual_place", "floor", "pool_age_min", "quote_age_min")

    def test_every_fixture_row(self):
        ins, outs = by_fx()
        self.assertGreaterEqual(len(ins), 30)
        self.assertEqual(set(ins), set(outs))
        for fx, row in ins.items():
            got = g.gate_leg(row)
            exp = outs[fx]
            for k in self.KEYS_EXACT:
                self.assertEqual(got[k], exp[k], "%s %s" % (fx, k))
            for k in self.KEYS_FLOAT:
                self.assertAlmostEqual(got[k], exp[k], places=9, msg="%s %s" % (fx, k))
            for k in ("mid_screen", "drift_c"):
                if exp[k] is None:
                    self.assertIsNone(got[k], "%s %s" % (fx, k))
                else:
                    self.assertAlmostEqual(got[k], exp[k], places=9, msg="%s %s" % (fx, k))

    def test_full_key_set_matches(self):
        ins, outs = by_fx()
        fx = sorted(ins)[0]
        got = g.gate_leg(ins[fx])
        self.assertEqual(set(got) | {"fx"}, set(outs[fx]))


class TestEdges(unittest.TestCase):
    def setUp(self):
        self.ins, self.outs = by_fx()

    def act(self, fx):
        return g.gate_leg(self.ins[fx])["action"]

    def test_named_edges(self):
        want = {
            "syn_hold_tip": "HOLD_TIP",
            "syn_block_sport_kalshi_ncaab": "BLOCK_SPORT",
            "syn_block_noncore_soccer": "BLOCK_SPORT_NONCORE",
            "syn_drop_not_prot": "DROP_NOT_PROT",
            "syn_drop_player_no_kalshi": "DROP_PLAYER_NO",
            "syn_hold_requote": "HOLD_REQUOTE",
            "syn_hold_rescreen": "HOLD_RESCREEN",
            "syn_hold_book": "HOLD_BOOK",
            "syn_drop_book": "DROP_BOOK",
            "syn_hold_news": "HOLD_NEWS",
            "syn_hold_sharp": "HOLD_SHARP",
            "syn_width_exact_5c_passes": "KEEP",
            "syn_floor_exact_090_passes": "KEEP",
            "syn_prot_095_band_drop": "DROP_PROT_BAND",
            "syn_prot_097_keep": "KEEP",
            "syn_null_screen_add_late": "ADD_LATE",
            "syn_ncaab_cap_on_drop": "DROP_REQUOTE",
            "syn_ncaab_cap_off_keep": "KEEP",
            "syn_dabble_ncaab_blocked": "BLOCK_SPORT",
            "syn_dabble_ncaab_included_keep": "KEEP",
            "syn_ask_99_drop": "DROP_ASK_GT98",
            "syn_live_now_eq_tip": "BLOCK_LIVE",
        }
        for fx, a in want.items():
            self.assertEqual(self.act(fx), a, fx)
            self.assertEqual(self.outs[fx]["action"], a, fx + " (jq)")

    def test_width_5c_is_not_a_book_fail(self):
        self.assertEqual(g.gate_leg(mk(ask_place=0.98, bid_place=0.93))["width_c"], 5)
        self.assertEqual(g.gate_leg(mk(ask_place=0.98, bid_place=0.93))["action"], "KEEP")
        self.assertEqual(g.gate_leg(mk(ask_place=0.98, bid_place=0.92))["action"], "HOLD_BOOK")

    def test_bid_floor_30c(self):
        self.assertEqual(g.gate_leg(mk(ask_place=0.32, bid_place=0.29, floor=0.10, market="total",
                                       leg="KXNBATOTAL-26DEC03CLECHI-250:no"))["action"], "HOLD_BOOK")

    def test_ncaab_cap_switch_default_on(self):
        row = mk(sport="ncaab", market="spread", leg="KXNCAAMBSPREAD-26DEC03AAABBB-AAA5:no", venue="research",
                 ask_place=0.94, bid_place=0.92, cal_p=0.88)
        self.assertEqual(g.gate_leg(row)["action"], "DROP_REQUOTE")
        row2 = dict(row, ncaab_calp_cap=None)
        self.assertEqual(g.gate_leg(row2)["action"], "DROP_REQUOTE")   # null keeps the cap on
        row3 = dict(row, ncaab_calp_cap=False)
        self.assertEqual(g.gate_leg(row3)["action"], "KEEP")

    def test_noncore_blocked_before_anything(self):
        self.assertEqual(g.gate_leg(mk(sport="tennis", tip=None))["action"], "BLOCK_SPORT_NONCORE")

    def test_p_leg_is_mid_never_model(self):
        r = g.gate_leg(mk(cal_p=0.999))
        self.assertAlmostEqual(r["p_leg"], 0.965)
        self.assertFalse(r["edge_exempt"])

    def test_leg_class(self):
        self.assertEqual(g.derive_leg_class("KXNBAPTSPROT-X-Y-20:yes", "player_points"), "prot_yes_floor")
        self.assertEqual(g.derive_leg_class("KXNBAPTS-X-Y-20:yes", "player_points"), "player_yes_std")
        self.assertEqual(g.derive_leg_class("KXNBAPTS-X-Y-20:yes", "player_points", True), "prot_yes_floor")
        self.assertEqual(g.derive_leg_class("KXNHLTOTAL-X-9:no", None), "total_no")
        self.assertEqual(g.derive_leg_class("KXNCAAMBGAME-X-TEX:yes", "moneyline"), "ml_yes")


def prot_row(player, game, rung, ask, bid, **kw):
    leg = "KXNBAPTSPROT-26DEC03%s-%s-%d:yes" % (game, player.replace(" ", "").upper(), rung)
    return g.gate_leg(mk(leg=leg, player=player, game=game, ask_place=ask, bid_place=bid, **kw))


class TestKalshiTicket(unittest.TestCase):
    def test_safest_rung_chosen(self):
        rows = [prot_row("P A", "G1", 10, 0.98, 0.97), prot_row("P A", "G1", 15, 0.97, 0.96),
                prot_row("P B", "G2", 10, 0.97, 0.96)]
        t = g.assemble_kalshi_ticket(rows, {}, 3, 2, stake_usd=2.50)
        self.assertIn(rows[0]["leg"], t["legs"])
        self.assertNotIn(rows[1]["leg"], t["legs"])
        self.assertTrue(t["protected_picks"])
        self.assertTrue(t["placeable"])

    def test_capped_entity_skipped_no_tighter_rung(self):
        a_safe = prot_row("P A", "G1", 10, 0.98, 0.97)
        a_tight = prot_row("P A", "G1", 15, 0.97, 0.96)
        b = prot_row("P B", "G2", 10, 0.97, 0.96)
        c = prot_row("P C", "G3", 10, 0.97, 0.96)
        exposure = {g.entity_key(a_safe): 3}
        t = g.assemble_kalshi_ticket([a_safe, a_tight, b, c], exposure, 3, 2, stake_usd=5.0)
        self.assertNotIn(a_safe["leg"], t["legs"])
        self.assertNotIn(a_tight["leg"], t["legs"])   # never step to a tighter rung
        self.assertEqual(sorted(t["legs"]), sorted([b["leg"], c["leg"]]))
        self.assertEqual(t["skipped_capped_entities"], [g.entity_key(a_safe)])

    def test_ncaab_never_on_kalshi(self):
        n = g.gate_leg(mk(sport="ncaab", market="spread", leg="KXNCAAMBSPREAD-26DEC03AAABBB-AAA5:no",
                          game="G9", player=None))
        self.assertEqual(n["action"], "BLOCK_SPORT")
        forced = dict(n, action="KEEP", placeable_leg=True)   # even a mislabelled row is filtered
        b = prot_row("P B", "G2", 10, 0.97, 0.96)
        t = g.assemble_kalshi_ticket([forced, b], {}, 3, 2, stake_usd=1.0)
        self.assertNotIn(forced["leg"], t["legs"])
        self.assertFalse(t["placeable"])                       # short of 2 legs

    def test_stake_must_be_dollars(self):
        rows = [prot_row("P B", "G2", 10, 0.97, 0.96)]
        with self.assertRaises(TypeError):
            g.assemble_kalshi_ticket(rows, {}, 3, 1)           # no default stake
        with self.assertRaises(ValueError):
            g.assemble_kalshi_ticket(rows, {}, 3, 1, stake_usd=0)
        t = g.assemble_kalshi_ticket(rows, {}, 3, 1, stake_usd=2.5)
        self.assertEqual(t["stake_usd"], 2.5)

    def test_hold_on_intended_leg_blocks_ticket(self):
        a = prot_row("P A", "G1", 10, 0.98, 0.97)
        a_hold = prot_row("P A", "G1", 15, 0.97, 0.88)        # same player, HOLD_BOOK
        self.assertEqual(a_hold["action"], "HOLD_BOOK")
        b = prot_row("P B", "G2", 10, 0.97, 0.96)
        t = g.assemble_kalshi_ticket([a, a_hold, b], {}, 3, 2, stake_usd=2.0)
        self.assertFalse(t["placeable"])
        t2 = g.assemble_kalshi_ticket([a, a_hold, b], {}, 3, 2, stake_usd=2.0, intended=[a["leg"], b["leg"]])
        self.assertTrue(t2["placeable"])


class TestDabble(unittest.TestCase):
    def rows(self, n):
        return [g.gate_leg(mk(venue="dabble", leg="KXNBA3PT-26DEC03G%02d-PLAYER%d-5:no" % (i, i),
                              market="player_threes", game="G%02d" % i, player="P%d" % i,
                              ask_place=0.95, bid_place=0.94)) for i in range(n)]

    def test_exactly_16(self):
        rows = self.rows(20)
        self.assertTrue(all(r["action"] == "KEEP" for r in rows))
        out = g.dabble_finalize(rows)
        self.assertEqual(len(out), 16)
        self.assertEqual(len({r["game"] for r in out}), 16)

    def test_raises_with_15(self):
        with self.assertRaises(RuntimeError):
            g.dabble_finalize(self.rows(15))

    def test_ncaab_excluded_by_default(self):
        rows = self.rows(15) + [dict(self.rows(16)[15], sport="ncaab")]
        with self.assertRaises(RuntimeError):
            g.dabble_finalize(rows)
        self.assertEqual(len(g.dabble_finalize(rows, include_ncaab=True)), 16)


if __name__ == "__main__":
    unittest.main()
