"""Unit tests for cla679_rfq_live_gate_v2 (UNEXECUTED: python3 was refused in the CLA-679 runner).

Run later with:  python3 -m unittest -v test_cla679_rfq_live_gate_v2   (from this folder)
"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla679_rfq_live_gate_v2 as g  # noqa: E402

NOW = g.parse_ts("2026-12-28T14:43:47Z")          # D28_CONV placement, 06:43:47 PT
START_8H = NOW + 8 * 3600 - 480 * 60 + 300 * 60   # 300 min out
TRUSTED = "odds_api_commence"


def leg(**kw):
    base = dict(ticker="KXNBATOTAL-26DEC28CLEBOS-T219", side="yes", sport="NBA",
                side_ask=0.93, side_bid=0.92, start_utc=NOW + 300 * 60, start_source=TRUSTED,
                game_key="26DEC28CLEBOS")
    base.update(kw)
    return base


def prot_leg(**kw):
    base = dict(ticker="KXNBAPTSPROT-26DEC28CLEBOS-BOSJTATUM0-20", side="yes", sport="NBA",
                side_ask=0.97, side_bid=0.96, start_utc=NOW + 300 * 60, start_source=TRUSTED,
                game_key="26DEC28CLEBOS",
                injury={"tier": "Not listed", "snapshot_age_min": 30})
    base.update(kw)
    return base


def states(res, layer=None):
    return [r["state"] for r in res["reasons"] if layer is None or r["layer"] == layer]


def gl(l, **kw):
    return g.gate_leg(l, NOW, **kw)


def fresh_ticket(**kw):
    t = dict(venue="kalshi", target_multiple=100, quote_mult=110, posted=150, stake=5.0, fee=0.32,
             quote_created_ts=NOW, reread={"age_s": 5, "asks": {}})
    t.update(kw)
    return t


class LayerB(unittest.TestCase):
    def test_non_core_sport_blocks(self):
        self.assertEqual(gl(leg(sport="EPL"))["verdict"], "BLOCK")

    def test_ncaab_blocked_on_kalshi_allowed_on_dabble(self):
        l = leg(sport="NCAAB", ticker="KXNCAAMBTOTAL-26DEC28AB-T140")
        self.assertIn("BLOCK", states(gl(l), "B"))
        self.assertNotIn("BLOCK", states(gl(l, venue="dabble"), "B"))

    def test_yes_prop_without_prot_blocks(self):
        l = prot_leg(ticker="KXNBAPTS-26DEC28CLEBOS-BOSJTATUM0-20")
        self.assertIn("BLOCK", states(gl(l), "B"))

    def test_player_no_blocks(self):
        self.assertIn("BLOCK", states(gl(prot_leg(side="no")), "B"))

    def test_double_double_no_detected_as_player(self):
        l = prot_leg(ticker="KXNBA2DPROT-26DEC28CLEBOS-BOSJBROWN7", side="no")
        self.assertTrue(g.is_player_leg(l))
        self.assertIn("BLOCK", states(gl(l), "B"))
        self.assertTrue(g.is_player_leg({"ticker": "KXNBA3DPROT-26DEC28CLEBOS-X"}))

    def test_spread_series_is_team_not_player(self):
        self.assertFalse(g.is_player_leg({"ticker": "KXNHLSPREAD-26DEC28LAVAN-LA3"}))

    def test_prot_0955_swaps_096_passes(self):
        self.assertIn("SWAP", states(gl(prot_leg(side_ask=0.955, side_bid=0.945)), "B"))
        self.assertEqual(states(gl(prot_leg(side_ask=0.96, side_bid=0.95)), "B"), [])

    def test_swap_text_never_tighter_rung(self):
        r = gl(prot_leg(side_ask=0.93, side_bid=0.92))
        self.assertTrue(any("never a tighter rung" in x["text"] for x in r["reasons"]))


class LayerC(unittest.TestCase):
    def test_conv_clock_shift_with_lookup(self):
        l = leg(ticker="KXNFLTOTAL-26DEC28NYGDET-T44", sport="NFL", game_key="26DEC28NYGDET",
                start_utc="2026-12-29T04:15:00+00:00", start_source="kalshi_occurrence_datetime(unreliable)")
        r = gl(l, trusted_starts={"26DEC28NYGDET": "2026-12-29T01:15Z"})
        self.assertAlmostEqual(r["clock"]["shift_min"], 180.0, places=3)
        self.assertAlmostEqual(r["m_true"], (g.parse_ts("2026-12-29T01:15Z") - NOW) / 60, places=3)
        self.assertNotIn("NOT_EVALUATED", states(r, "C"))

    def test_untrusted_clock_without_lookup_not_evaluated(self):
        l = leg(start_source="kalshi_occurrence_datetime(unreliable)")
        self.assertIn("NOT_EVALUATED", states(gl(l), "C"))

    def test_missing_start_not_evaluated(self):
        self.assertIn("NOT_EVALUATED", states(gl(leg(start_utc=None)), "C"))

    def test_exactly_10_min_blocks(self):
        self.assertIn("BLOCK", states(gl(leg(start_utc=NOW + 600)), "C"))

    def test_10_min_plus_one_second_passes(self):
        self.assertNotIn("BLOCK", states(gl(leg(start_utc=NOW + 601)), "C"))

    def test_started_leg_on_pregame_ticket_blocks_and_ticket_refuses(self):
        r = gl(leg(start_utc=NOW - 60))
        self.assertIn("BLOCK", states(r, "C"))
        t = g.gate_ticket([r], fresh_ticket(), NOW)
        self.assertEqual(t["live_verdict"], "REFUSE")


class LayerW(unittest.TestCase):
    def test_missing_bid_not_evaluated_never_wide(self):
        r = gl(leg(side_bid=None))
        self.assertIn("NOT_EVALUATED", states(r, "W"))
        self.assertNotIn("BLOCK", states(r, "W"))
        self.assertEqual(r["hidden"], 0.0)

    def test_exactly_5c_blocks(self):
        self.assertIn("BLOCK", states(gl(leg(side_ask=0.95, side_bid=0.90, spread=0.95 - 0.90)), "W"))

    def test_4c_passes(self):
        self.assertNotIn("BLOCK", states(gl(leg(side_ask=0.94, side_bid=0.90)), "W"))

    def test_empty_bid_anchor_ask(self):
        r = gl(leg(side_ask=0.90, side_bid=0.29, spread=0.01))
        self.assertEqual(r["anchor"], 0.90)
        self.assertIn("FLAG", states(r, "W"))

    def test_bid_exactly_030_uses_mid(self):
        self.assertAlmostEqual(g.anchor_p(0.32, 0.30)["anchor"], 0.31)

    def test_crossed_book_flag(self):
        self.assertEqual(g.anchor_p(0.90, 0.92)["flag"], "CROSSED_BOOK")


class LayerN(unittest.TestCase):
    def test_out_swaps(self):
        self.assertIn("SWAP", states(gl(prot_leg(injury={"tier": "Out", "snapshot_age_min": 20})), "N"))

    def test_doubtful_swaps_even_if_stale(self):
        self.assertIn("SWAP", states(gl(prot_leg(injury={"tier": "Doubtful", "snapshot_age_min": 400})), "N"))

    def test_questionable_requotes(self):
        self.assertIn("REQUOTE", states(gl(prot_leg(injury={"tier": "Questionable", "snapshot_age_min": 20})), "N"))

    def test_snapshot_180_min_prot_requotes(self):
        self.assertIn("REQUOTE", states(gl(prot_leg(injury={"tier": "Not listed", "snapshot_age_min": 180})), "N"))

    def test_missing_snapshot_prot_fails_closed(self):
        self.assertIn("REQUOTE", states(gl(prot_leg(injury=None)), "N"))

    def test_teammate_out_requotes(self):
        inj = {"tier": "Not listed", "snapshot_age_min": 10, "teammate_out_since_build": True}
        self.assertIn("REQUOTE", states(gl(prot_leg(injury=inj)), "N"))

    def test_team_leg_skips_news(self):
        self.assertEqual(states(gl(leg()), "N"), [])


def sharp(kind="direct", now=0.90, at_build=0.90, now_age=1, build_age=1, cls="game"):
    return {"kind": kind, "now": now, "at_build": at_build, "now_age_min": now_age,
            "build_age_min": build_age, "market_class": cls}


class LayerS(unittest.TestCase):
    def test_no_sharp_not_evaluated_not_pass(self):
        self.assertIn("NOT_EVALUATED", states(gl(leg()), "S"))

    def test_booster_without_sharp_requotes(self):
        self.assertIn("REQUOTE", states(gl(leg(booster=True)), "S"))

    def test_exactly_4pp_unabsorbed_requotes_then_swaps(self):
        l = leg(sharp=sharp(now=0.86, at_build=0.90), mid_now=0.925, mid_at_build=0.925)
        self.assertIn("REQUOTE", states(gl(l), "S"))
        l["waited_min"] = 20
        self.assertIn("SWAP", states(gl(l), "S"))

    def test_exactly_2pp_flags(self):
        l = leg(sharp=sharp(now=0.88, at_build=0.90), mid_now=0.925, mid_at_build=0.925)
        self.assertIn("FLAG", states(gl(l), "S"))

    def test_absorbed_steam_passes(self):
        l = leg(sharp=sharp(now=0.85, at_build=0.90), mid_now=0.875, mid_at_build=0.925)
        r = gl(l)
        self.assertAlmostEqual(r["steam"]["unabsorbed_pp"], 0.0, places=6)
        self.assertNotIn("FLAG", states(r, "S"))

    def test_favourable_never_boosts(self):
        l = leg(sharp=sharp(now=0.96, at_build=0.90), mid_now=0.925, mid_at_build=0.925)
        r = gl(l)
        self.assertEqual(r["verdict"], "PASS")
        self.assertTrue(any("never a boost" in x["text"] for x in r["reasons"]))

    def test_derived_level_gap_logged_not_used(self):
        l = leg(sharp=sharp(kind="derived", now=0.98, at_build=0.98), mid_now=0.925, mid_at_build=0.925)
        r = gl(l)
        self.assertTrue(any("DERIVED_LEVEL_GAP" in x["text"] for x in r["reasons"]))
        self.assertEqual(r["verdict"], "PASS")

    def test_stale_game_sharp_21_min_not_evaluated(self):
        l = leg(sharp=sharp(now_age=21), mid_now=0.925, mid_at_build=0.925)
        self.assertIn("NOT_EVALUATED", states(gl(l), "S"))

    def test_prop_sharp_60_min_still_fresh(self):
        l = leg(sharp=sharp(now_age=60, build_age=60, cls="prop"), mid_now=0.925, mid_at_build=0.925)
        self.assertNotIn("NOT_EVALUATED", states(gl(l), "S"))


class LayerK(unittest.TestCase):
    def test_exact_5c_drop_requotes(self):
        self.assertIn("REQUOTE", states(gl(leg(mid_at_build=0.95, mid_now=0.90)), "K"))

    def test_4c_drop_passes(self):
        self.assertNotIn("REQUOTE", states(gl(leg(mid_at_build=0.95, mid_now=0.91)), "K"))


def team_legs(n, ask, hidden):
    mid = ask * math.exp(-hidden)
    bid = 2 * mid - ask
    return [leg(ticker="KXNBATOTAL-26DEC28G%02d-T%d" % (i, i), side_ask=ask, side_bid=bid,
                spread=ask - bid) for i in range(n)]


class Ticket(unittest.TestCase):
    def run_ticket(self, legs, **kw):
        lr = [gl(l) for l in legs]
        return g.gate_ticket(lr, fresh_ticket(reread={"age_s": 5, "asks": {l["ticker"]: l["side_ask"] for l in legs}}, **kw), NOW)

    def test_d28_open_100x_like_trims(self):
        t = self.run_ticket(team_legs(89, 0.90, 0.0264), posted=168.36, quote_mult=175.44, target_multiple=100)
        self.assertAlmostEqual(t["H"], 89 * 0.0264, places=4)
        self.assertTrue(any(r["state"] == "TRIM" and "hidden" in r["text"] for r in t["reasons"]))
        self.assertEqual(t["live_verdict"], "TRIM")

    def test_d28_conv_100x_like_within_budget(self):
        t = self.run_ticket(team_legs(18, 0.90, 0.0163), posted=169.35, quote_mult=108.7, target_multiple=100)
        self.assertLess(t["H"], g.HIDDEN_BUDGET)
        self.assertFalse(any(r["state"] == "TRIM" for r in t["reasons"]))

    def test_any_leg_12h_out_defers(self):
        legs = team_legs(4, 0.93, 0.005)
        legs[0]["start_utc"] = NOW + 720 * 60
        t = self.run_ticket(legs)
        self.assertEqual(t["live_verdict"], "DEFER")

    def test_earliest_8h_warns(self):
        legs = team_legs(4, 0.93, 0.005)
        for l in legs:
            l["start_utc"] = NOW + 480 * 60
        t = self.run_ticket(legs)
        self.assertTrue(any(r["state"] == "WARN" and "earliest" in r["text"] for r in t["reasons"]))

    def test_dominated_rung_only_if_sibling_quoted_first(self):
        legs = team_legs(4, 0.93, 0.005)
        sib = {"target": 250, "quote_mult": 400, "filled": True, "quote_created_ts": NOW - 3}
        t = self.run_ticket(legs, target_multiple=500, quote_mult=158.7, posted=1312, siblings=[sib])
        self.assertTrue(any("DOMINATED_RUNG" in r["text"] for r in t["reasons"]))
        sib_late = dict(sib, quote_created_ts=NOW + 3)
        t2 = self.run_ticket(legs, target_multiple=500, quote_mult=300, posted=500, siblings=[sib_late])
        self.assertFalse(any("DOMINATED_RUNG" in r["text"] for r in t2["reasons"]))

    def test_quote_exactly_half_target_not_refused(self):
        t = self.run_ticket(team_legs(4, 0.93, 0.005), target_multiple=100, quote_mult=50, posted=60)
        self.assertFalse(any("below 50%" in r["text"] for r in t["reasons"]))

    def test_reread_without_age_defers_no_crash(self):
        lr = [gl(l) for l in team_legs(3, 0.93, 0.005)]
        t = g.gate_ticket(lr, fresh_ticket(reread={"asks": {}}), NOW)
        self.assertEqual(t["live_verdict"], "DEFER")

    def test_reread_2c_move_defers(self):
        legs = team_legs(3, 0.93, 0.005)
        lr = [gl(l) for l in legs]
        asks = {l["ticker"]: l["side_ask"] for l in legs}
        asks[legs[0]["ticker"]] = 0.95
        t = g.gate_ticket(lr, fresh_ticket(reread={"age_s": 3, "asks": asks}), NOW)
        self.assertTrue(any("moved" in r["text"] for r in t["reasons"]))

    def test_ev_allin_formula(self):
        legs = team_legs(4, 0.93, 0.005)
        t = self.run_ticket(legs, quote_mult=110, stake=4.9688, fee=0.3223)
        pi_anc = math.prod(gl(l)["anchor"] for l in legs)
        self.assertAlmostEqual(t["ev_per_dollar_mid_allin"], 110 * pi_anc * (1 - 0.3223 / 4.9688), places=9)

    def test_build_fail_gives_rebuild(self):
        lr = [gl(prot_leg(side_ask=0.93, side_bid=0.92))]
        t = g.gate_ticket(lr, fresh_ticket(), NOW)
        self.assertEqual(t["verdict"], "REBUILD")
        self.assertEqual(t["build_verdict"], "REBUILD")


class Dabble(unittest.TestCase):
    def dab(self, n, now=NOW, nhl=False):
        lr = [gl(l, venue="dabble") for l in team_legs(n, 0.93, 0.005)]
        return g.gate_ticket(lr, {"venue": "dabble", "slate_has_nhl": nhl}, now)

    def test_15_16_17(self):
        self.assertEqual(self.dab(15)["live_verdict"], "REFUSE")
        self.assertNotEqual(self.dab(16)["live_verdict"], "REFUSE")
        self.assertEqual(self.dab(17)["live_verdict"], "REFUSE")

    def test_nhl_before_and_after_1430_pt(self):
        before = g.parse_ts("2026-12-28T22:29:00Z")  # 2:29 PM PT
        after = g.parse_ts("2026-12-28T22:30:00Z")   # 2:30 PM PT
        self.assertTrue(any("goalie" in r["text"] for r in self.dab(16, before, True)["reasons"]))
        self.assertFalse(any("goalie" in r["text"] for r in self.dab(16, after, True)["reasons"]))


class Helpers(unittest.TestCase):
    def test_curve_matches_cla639_replay(self):
        self.assertAlmostEqual(g.curve_fill(168.36), 133.99, delta=0.05)
        self.assertEqual(g.curve_fill(6325.19), 800.0)

    def test_trim_plan_split_when_target_blocks_trimming(self):
        legs = [{"ask": 0.90, "anchor": 0.90 * math.exp(-0.0264)} for _ in range(89)]
        plan = g.trim_plan(legs, target=1e12)
        self.assertEqual(plan["action"], "SPLIT")
        self.assertEqual(len(plan["tickets"][0]["legs"]) + len(plan["tickets"][1]["legs"]), 89)

    def test_trim_plan_drops_costliest_first(self):
        legs = [{"ask": 0.95, "anchor": 0.94}, {"ask": 0.90, "anchor": 0.60}, {"ask": 0.93, "anchor": 0.925}]
        plan = g.trim_plan(legs, target=1.0)
        self.assertEqual(plan["action"], "TRIM")
        self.assertIn(legs[1], plan["dropped"])

    def test_shadow_row_schema(self):
        row = g.shadow_row(team_legs(3, 0.93, 0.005), fresh_ticket(ticket_id="X", wave="W"), NOW)
        for k in ("schema", "mode", "promotes", "verdict", "build_verdict", "live_verdict", "clock",
                  "window", "hidden", "quote", "ev_per_dollar_mid_allin", "legs", "counts"):
            self.assertIn(k, row)
        self.assertEqual(row["schema"], "cla679.rfq_live_gate.v2")
        self.assertFalse(row["promotes"])


if __name__ == "__main__":
    unittest.main()
