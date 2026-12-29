import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla639_rfq_live_gate as G

NOW = 1_800_000_000.0


def leg(**kw):
    d = dict(ticker="KXNBAPTSPROT-26DEC28AAABBB-AAAPLAYER1-10", side="yes", sport="NBA", side_ask=0.97, side_bid=0.95,
             start_s=NOW + 120 * 60, protected=True, injury_tier="NOT_LISTED", injury_snapshot_age_min=40,
             sharp_p_now=None, sharp_p_at_quote=None, sharp_age_min=None, sharp_kind=None)
    d.update(kw)
    return d


def booster(**kw):
    d = dict(ticker="KXNHLTOTAL-26DEC28AAABBB-9", side="no", sport="NHL", side_ask=0.93, side_bid=0.91,
             start_s=NOW + 120 * 60, sharp_p_now=0.94, sharp_p_at_quote=0.94, sharp_age_min=5, sharp_kind="game")
    d.update(kw)
    return d


class LegGate(unittest.TestCase):
    def test_clean_prot_floor_passes(self):
        self.assertEqual(G.gate_leg(leg(), now_s=NOW).verdict, "PASS")

    def test_non_core_sport_blocked(self):
        self.assertEqual(G.gate_leg(leg(sport="EPL"), now_s=NOW).verdict, "BLOCK")

    def test_ncaab_blocked_on_kalshi_not_dabble(self):
        self.assertEqual(G.gate_leg(booster(sport="NCAAB"), now_s=NOW).verdict, "BLOCK")
        self.assertNotEqual(G.gate_leg(booster(sport="NCAAB"), now_s=NOW, venue="dabble").verdict, "BLOCK")

    def test_unprotected_yes_prop_blocked(self):
        v = G.gate_leg(leg(ticker="KXNBAPTS-26DEC28AAABBB-AAAPLAYER1-10"), now_s=NOW)
        self.assertEqual(v.verdict, "BLOCK")

    def test_player_no_blocked(self):
        v = G.gate_leg(leg(side="no", side_ask=0.95, side_bid=0.93), now_s=NOW)
        self.assertIn("player NO ceiling (standing order)", v.reasons)

    def test_prot_under_96_is_swap_not_tighter_rung(self):
        v = G.gate_leg(leg(side_ask=0.93, side_bid=0.91), now_s=NOW)
        self.assertEqual(v.verdict, "SWAP")
        self.assertTrue(any("switch player" in r for r in v.reasons))

    def test_wide_spread_blocked(self):
        self.assertEqual(G.gate_leg(leg(side_bid=0.92), now_s=NOW).verdict, "BLOCK")

    def test_empty_bid_anchor_is_ask(self):
        self.assertEqual(G.anchor_p(0.9, 0.1), 0.9)
        self.assertAlmostEqual(G.anchor_p(0.9, 0.88), 0.89)

    def test_started_and_tipping(self):
        self.assertEqual(G.gate_leg(leg(start_s=NOW - 60), now_s=NOW).verdict, "BLOCK")
        self.assertEqual(G.gate_leg(leg(start_s=NOW + 5 * 60), now_s=NOW).verdict, "BLOCK")
        self.assertIn("EARLY_WIDE_BOOK_RISK", G.gate_leg(leg(start_s=NOW + 400 * 60), now_s=NOW).flags)

    def test_live_leg_needs_fresh_consistent_score(self):
        l = leg(start_s=NOW - 600, live_state={"score_age_s": 90, "ladder_consistent": True})
        self.assertEqual(G.gate_leg(l, now_s=NOW, live_ticket=True).verdict, "BLOCK")
        l = leg(start_s=NOW - 600, live_state={"score_age_s": 20, "ladder_consistent": True})
        self.assertIn("LIVE_UNMODELED", G.gate_leg(l, now_s=NOW, live_ticket=True).flags)

    def test_injury_out_swap_and_fresh_q_requote(self):
        self.assertEqual(G.gate_leg(leg(injury_tier="OUT", injury_snapshot_age_min=30), now_s=NOW).verdict, "SWAP")
        self.assertEqual(G.gate_leg(leg(injury_tier="Q_FRESH"), now_s=NOW).verdict, "REQUOTE")
        self.assertIn("INJURY_UNVERIFIED", G.gate_leg(leg(injury_tier=None), now_s=NOW).flags)

    def test_steam_against_swap_flag_and_toward_log_only(self):
        self.assertEqual(G.gate_leg(booster(sharp_p_now=0.895), now_s=NOW).verdict, "SWAP")
        self.assertEqual(G.gate_leg(booster(sharp_p_now=0.915), now_s=NOW).verdict, "FLAG")
        v = G.gate_leg(booster(sharp_p_now=0.97), now_s=NOW)
        self.assertEqual(v.verdict, "PASS")
        self.assertIn("STEAM_TOWARD_LOG_ONLY", v.flags)

    def test_stale_sharp_on_booster_requotes(self):
        self.assertEqual(G.gate_leg(booster(sharp_age_min=45), now_s=NOW).verdict, "REQUOTE")

    def test_kalshi_drop_since_pool_requotes(self):
        self.assertEqual(G.gate_leg(leg(kalshi_mid_at_pool=0.99, side_ask=0.95, side_bid=0.93,
                                        ticker="KXNHLTOTAL-26DEC28AAABBB-9", side="no", sport="NHL"), now_s=NOW).verdict, "REQUOTE")


class TicketGate(unittest.TestCase):
    def base(self, **kw):
        t = dict(ticket_id="T1", stake=5.0, target_multiple=1.2, legs=[booster(), booster(ticker="KXNHLTOTAL-26DEC28CCCDDD-9")],
                 quote_mult=1.16, reread={"age_s": 5, "asks": {}})
        t.update(kw)
        return t

    def test_clean_ticket_ok(self):
        tv = G.gate_ticket(self.base(), now_s=NOW)
        self.assertEqual(tv.verdict, "ACCEPT_OK", tv.reasons)

    def test_dabble_needs_16(self):
        tv = G.gate_ticket(self.base(), now_s=NOW, venue="dabble")
        self.assertEqual(tv.verdict, "REFUSE")
        tv = G.gate_ticket(self.base(legs=[booster(ticker="KXNHLTOTAL-26DEC28G%02d-9" % i) for i in range(16)]), now_s=NOW, venue="dabble")
        self.assertNotEqual(tv.verdict, "REFUSE", tv.reasons)

    def test_wide_book_defers(self):
        legs = [booster(ticker="KXNHLTOTAL-26DEC28G%02d-9" % i, side_ask=0.95, side_bid=0.89) for i in range(4)]
        tv = G.gate_ticket(self.base(legs=legs), now_s=NOW)
        self.assertIn(tv.verdict, ("REFUSE", "DEFER"))
        self.assertTrue(any("books too wide" in r for r in tv.reasons))

    def test_no_reread_defers_and_move_defers(self):
        self.assertEqual(G.gate_ticket(self.base(reread=None), now_s=NOW).verdict, "DEFER")
        t = self.base(reread={"age_s": 3, "asks": {"KXNHLTOTAL-26DEC28AAABBB-9": 0.90}})
        self.assertEqual(G.gate_ticket(t, now_s=NOW).verdict, "DEFER")

    def test_dominated_rung_refused(self):
        tv = G.gate_ticket(self.base(target_multiple=500, quote_mult=158.7, sibling_fills=[(250, 400.0)]), now_s=NOW)
        self.assertEqual(tv.verdict, "REFUSE")
        self.assertTrue(any("DOMINATED_RUNG" in r for r in tv.reasons))

    def test_quote_floor_and_curve_outlier(self):
        tv = G.gate_ticket(self.base(target_multiple=1.2, quote_mult=0.5), now_s=NOW)
        self.assertEqual(tv.verdict, "REFUSE")

    def test_in_play_leg_refuses_pregame_ticket(self):
        legs = [booster(), booster(ticker="KXNHLTOTAL-26DEC28CCCDDD-9", start_s=NOW - 30)]
        self.assertEqual(G.gate_ticket(self.base(legs=legs), now_s=NOW).verdict, "REFUSE")

    def test_curve_monotone_and_knee(self):
        self.assertLess(G.curve_fill(100), 100)
        self.assertGreater(G.curve_fill(3000), G.curve_fill(300))
        self.assertLess(G.curve_fill(30000) / 30000, G.curve_fill(3000) / 3000)
        self.assertLessEqual(G.curve_fill(40000), G.PLATEAU_FILL)

    def test_plateau_rung_not_called_outlier(self):
        legs = [booster(ticker="KXNHLTOTAL-26DEC28G%02d-9" % i, side_ask=0.90, side_bid=0.89) for i in range(90)]
        tv = G.gate_ticket(self.base(legs=legs, target_multiple=1000, quote_mult=526.0), now_s=NOW)
        self.assertFalse(any("under half the curve" in r for r in tv.reasons), tv.reasons)


if __name__ == "__main__":
    unittest.main()
