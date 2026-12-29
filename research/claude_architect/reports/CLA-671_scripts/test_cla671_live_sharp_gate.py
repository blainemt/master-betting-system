"""Unit tests for cla671_live_sharp_gate (run: python3 -m unittest test_cla671_live_sharp_gate, from this folder)."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla671_live_sharp_gate as G  # noqa: E402

NOW = 1_800_000_000.0


def leg(**kw):
    base = dict(ticker="KXNBAPTSPROT-26DEC20AAABBB-AAAX10-20", side="yes", sport="nba", game_key="26DEC20AAABBB",
                is_player_prop=True, is_prot=True, start_utc=NOW + 3600, k_bid=0.91, k_ask=0.92, k_read_ts=NOW - 0.5)
    base.update(kw)
    return G.LegState(**base)


def ctx(**kw):
    base = dict(mode="live_ticket", posted=200.0, floor=0.85, same_game_n=0)
    base.update(kw)
    return G.TicketCtx(**base)


class T(unittest.TestCase):
    def test_pregame_pass_steam_not_evaluated(self):
        r = G.gate_leg(leg(), ctx(), NOW)
        self.assertEqual(r.action, "PASS")
        self.assertEqual(r.checks["steam"], "NOT_EVALUATED")
        self.assertAlmostEqual(r.p_leg, 0.915)

    def test_non_core_sport_blocked(self):
        self.assertEqual(G.gate_leg(leg(sport="soccer"), ctx(), NOW).flags[-1], "NON_CORE_SPORT")

    def test_ncaab_blocked_on_live_ticket_only(self):
        self.assertEqual(G.gate_leg(leg(sport="ncaab"), ctx(), NOW).action, "BLOCK")
        self.assertEqual(G.gate_leg(leg(sport="ncaab"), ctx(mode="shadow"), NOW).action, "PASS")

    def test_yes_prop_must_be_prot(self):
        r = G.gate_leg(leg(is_prot=False, ticker="KXNBAPTS-26DEC20AAABBB-AAAX10-20"), ctx(), NOW)
        self.assertEqual(r.flags[-1], "YES_PROP_NOT_PROT")
        # NO ceilings are not affected by the PROT rule
        self.assertEqual(G.gate_leg(leg(is_prot=False, side="no"), ctx(), NOW).action, "PASS")

    def test_start_unknown_blocks(self):
        self.assertEqual(G.gate_leg(leg(start_utc=None), ctx(), NOW).flags[-1], "START_UNKNOWN")

    def test_in_play_recomputed_blocks_live_ticket(self):
        r = G.gate_leg(leg(start_utc=NOW - 600), ctx(), NOW)
        self.assertEqual((r.action, r.flags[-1], r.in_play, r.min_in), ("BLOCK", "PREGAME_ONLY", True, 10.0))

    def test_dabble_is_pregame_only(self):
        self.assertEqual(G.gate_leg(leg(start_utc=NOW - 60), ctx(mode="dabble"), NOW).flags[-1], "PREGAME_ONLY")

    def test_shadow_inplay_posted_cap(self):
        r = G.gate_leg(leg(start_utc=NOW - 3000, anchor_mid=0.9, anchor_ts=NOW - 3600), ctx(mode="shadow", posted=30), NOW)
        self.assertEqual(r.flags[-1], "INPLAY_POSTED_25X")

    def test_shadow_inplay_requires_anchor(self):
        r = G.gate_leg(leg(start_utc=NOW - 3000), ctx(mode="shadow", posted=10), NOW)
        self.assertEqual((r.action, r.checks["anchor"]), ("BLOCK", "NOT_EVALUATED"))

    def test_shadow_anchor_too_old_or_after_start(self):
        st = NOW - 3000
        self.assertEqual(G.gate_leg(leg(start_utc=st, anchor_mid=0.9, anchor_ts=st - 5 * 3600), ctx(mode="shadow", posted=10), NOW).flags[-1], "NO_PREGAME_ANCHOR")
        self.assertEqual(G.gate_leg(leg(start_utc=st, anchor_mid=0.9, anchor_ts=st + 60), ctx(mode="shadow", posted=10), NOW).flags[-1], "NO_PREGAME_ANCHOR")

    def test_shadow_anchor_floor_blocks_cushion_chase(self):
        st = NOW - 3000
        # live ask 0.95 clears 0.85 but the pregame anchor 0.82 does not
        r = G.gate_leg(leg(start_utc=st, k_bid=0.94, k_ask=0.95, anchor_mid=0.82, anchor_ts=st - 600), ctx(mode="shadow", posted=10), NOW)
        self.assertEqual((r.action, r.p_leg), ("BLOCK", 0.82))
        self.assertIn("ASK_ROSE_SINCE_PREGAME", r.flags)

    def test_shadow_anchor_pass(self):
        st = NOW - 3000
        r = G.gate_leg(leg(start_utc=st, anchor_mid=0.90, anchor_ts=st - 600), ctx(mode="shadow", posted=10), NOW)
        self.assertEqual((r.action, r.p_leg), ("PASS", 0.9))

    def test_shadow_inplay_same_game(self):
        st = NOW - 3000
        r = G.gate_leg(leg(start_utc=st, anchor_mid=0.9, anchor_ts=st - 60), ctx(mode="shadow", posted=10, same_game_n=1), NOW)
        self.assertEqual(r.flags[-1], "INPLAY_SAME_GAME")

    def test_news_own_not_found_and_unresolved(self):
        self.assertEqual(G.gate_leg(leg(news_own_status="NOT_FOUND"), ctx(), NOW).checks["news_own"], "NOT_EVALUATED")
        self.assertEqual(G.gate_leg(leg(news_own_status="Questionable"), ctx(), NOW).action, "BLOCK")
        self.assertEqual(G.gate_leg(leg(news_own_status="Questionable", side="no"), ctx(), NOW).action, "REQUOTE")
        self.assertEqual(G.gate_leg(leg(news_own_status="Questionable", news_own_confirmed_active=True), ctx(), NOW).action, "PASS")

    def test_news_team_hold_20min(self):
        self.assertEqual(G.gate_leg(leg(news_team_ts=NOW - 600), ctx(), NOW).action, "HOLD")
        r = G.gate_leg(leg(news_team_ts=NOW - 1300), ctx(), NOW)
        self.assertEqual((r.action, r.checks["news_team"]), ("PASS", "PASS"))

    def test_stale_book_requote(self):
        self.assertEqual(G.gate_leg(leg(k_read_ts=NOW - 5), ctx(), NOW).flags[-1], "BOOK_STALE_REREAD")
        self.assertEqual(G.gate_leg(leg(k_bid=None), ctx(), NOW).action, "REQUOTE")

    def test_pool_gap_flag(self):
        self.assertIn("POOL_GAP_ASK_ROSE", G.gate_leg(leg(pool_ask=0.89), ctx(), NOW).flags)

    def test_steam_against_reprices_and_blocks(self):
        fresh = dict(sharp_p=0.86, sharp_p_30=0.87, sharp_p_90=0.90, sharp_last_update_ts=NOW - 60, sharp_books_fresh=3, sharp_exact=True)
        r = G.gate_leg(leg(**fresh), ctx(), NOW)
        self.assertEqual((r.action, r.p_leg), ("REPRICE", 0.86))
        r = G.gate_leg(leg(**fresh), ctx(floor=0.88), NOW)
        self.assertEqual(r.flags[-1], "BELOW_FLOOR")

    def test_steam_hard_hold(self):
        r = G.gate_leg(leg(sharp_p=0.85, sharp_p_30=0.90, sharp_last_update_ts=NOW - 60, sharp_books_fresh=3, sharp_exact=True), ctx(), NOW)
        self.assertEqual(r.flags[-1], "STEAM30_HARD_HOLD_15MIN")

    def test_derived_or_stale_sharp_not_evaluated_and_no_boost(self):
        up = dict(sharp_p=0.99, sharp_p_90=0.90, sharp_books_fresh=3)
        r = G.gate_leg(leg(sharp_last_update_ts=NOW - 60, sharp_exact=False, **up), ctx(), NOW)
        self.assertEqual((r.checks["steam"], r.p_leg), ("NOT_EVALUATED", 0.915))
        r = G.gate_leg(leg(sharp_last_update_ts=NOW - 900, sharp_exact=True, **up), ctx(), NOW)
        self.assertEqual(r.checks["steam"], "NOT_EVALUATED")
        r = G.gate_leg(leg(sharp_last_update_ts=NOW - 60, sharp_exact=True, **up), ctx(), NOW)
        self.assertEqual((r.checks["steam"], r.p_leg), ("PASS", 0.915))   # steam FOR never raises p

    def test_floor_on_mid_not_ask(self):
        # ask 0.85 clears an 0.85 ask floor but the mid 0.845 does not (CLA-652)
        self.assertEqual(G.gate_leg(leg(k_bid=0.84, k_ask=0.85), ctx(floor=0.85), NOW).flags[-1], "BELOW_FLOOR")

    def test_accept_ok(self):
        self.assertTrue(G.accept_ok([0.91, 0.95], [0.90, 0.94]))
        self.assertFalse(G.accept_ok([0.92, 0.95], [0.90, 0.95]))

    def test_dabble_sixteen_exact_and_pregame_only(self):
        cands, res = [], {}
        for i in range(18):
            cands.append({"id": str(i)})
            st = NOW - 60 if i == 0 else NOW + 3600
            res[str(i)] = G.gate_leg(leg(start_utc=st, k_bid=0.86 + i * 0.004, k_ask=0.87 + i * 0.004), ctx(mode="dabble"), NOW)
        slip = G.dabble_sixteen(cands, res)
        self.assertEqual(len(slip), 16)
        self.assertNotIn("0", [c["id"] for c in slip])
        with self.assertRaises(ValueError):
            G.dabble_sixteen(cands[:10], res)

    def test_shadow_row_schema(self):
        r = G.gate_leg(leg(), ctx(), NOW)
        row = G.shadow_row(leg(), ctx(), NOW, r)
        for k in ("schema", "ts_decision", "in_play", "k_age_s", "anchor_mid", "sharp_age_s", "steam90", "action", "checks", "flags", "result"):
            self.assertIn(k, row)
        self.assertEqual(row["schema"], "cla671.live_sharp_gate.v1")


if __name__ == "__main__":
    unittest.main()
