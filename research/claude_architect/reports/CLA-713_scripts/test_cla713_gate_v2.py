import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cla713_live_gate_v2 import leg_gate, ticket_gate, dabble16, leg_family, sport_of

PROT = dict(ticker="KXNBAREBPROT-26DEC21CHIMIA-MIAGANTETOKOUNMPO7-8", side="yes",
            ask=0.98, bid=0.96, mid_screen=0.97, inj_screen="Not listed", inj_submit="Not listed")
PRE = dict(now_minus_tip_min=-120, quote_age_min=3)


def nhl_ml(i, p=0.90, game=None):
    g = game or "26DEC21T%02dU%02d" % (i, i)
    return leg_gate(dict(ticker="KXNHLGAME-%s-T%02d" % (g, i), side="yes", ask=p + 0.005,
                         bid=p - 0.005, mid_screen=p), **PRE)


class LegGate(unittest.TestCase):
    def test_prot_ok_uses_mid(self):
        r = leg_gate(dict(PROT), **PRE)
        self.assertEqual(r["action"], "OK")
        self.assertAlmostEqual(r["p_use"], 0.97)
        self.assertEqual(r["floor_used"], 0.96)

    def test_prot_floor_on_mid_not_ask(self):
        r = leg_gate(dict(PROT, ask=0.96, bid=0.94), **PRE)     # ask 96c, mid 95c
        self.assertEqual(r["action"], "SWAP")
        self.assertIn("FLOOR_FAIL_AT_SUBMIT_MID", r["flags"])

    def test_non_prot_yes_prop_blocked(self):
        r = leg_gate(dict(PROT, ticker="KXNBAREB-26DEC21CHIMIA-MIAGANTETOKOUNMPO7-8"), **PRE)
        self.assertEqual(r["action"], "BLOCK")
        self.assertIn("G7_YES_PROP_NOT_PROT", r["flags"])

    def test_player_no_blocked(self):
        r = leg_gate(dict(PROT, ticker="KXNBAPTS-26DEC21CHIMIA-MIAX7-30", side="no"), **PRE)
        self.assertIn("G7_NON_TEAM_NO", r["flags"])
        self.assertEqual(r["action"], "BLOCK")

    def test_not_designated_protected(self):
        r = leg_gate(dict(PROT), protected_rule_text=False, **PRE)
        self.assertIn("G7_NOT_DESIGNATED_PROTECTED", r["flags"])

    def test_ncaab_blocked(self):
        r = leg_gate(dict(ticker="KXNCAAMBTOTAL-26DEC21AB-170", side="no", ask=0.95, bid=0.94, mid_screen=0.945), **PRE)
        self.assertEqual(r["sport"], "excluded")
        self.assertEqual(r["action"], "BLOCK")

    def test_tail_total_needs_cert_and_floor_line(self):
        base = dict(ticker="KXNHLTOTAL-26DEC21AB-9", side="no", ask=0.95, bid=0.94, mid_screen=0.945)
        self.assertEqual(leg_gate(dict(base), line=9.5, tail_cert=None, **PRE)["action"], "BLOCK")
        self.assertEqual(leg_gate(dict(base), line=8.5, tail_cert=True, **PRE)["action"], "BLOCK")
        self.assertEqual(leg_gate(dict(base), line=9.5, tail_cert=True, **PRE)["action"], "OK")

    def test_in_play_and_unknown_phase_block(self):
        self.assertEqual(leg_gate(dict(PROT), now_minus_tip_min=1, quote_age_min=1)["action"], "BLOCK")
        self.assertEqual(leg_gate(dict(PROT), quote_age_min=1)["action"], "BLOCK")

    def test_steam_against_unsettled_requotes_then_ok_when_settled(self):
        leg = dict(ticker="KXNHLGAME-26DEC21ABCD-AB", side="yes", ask=0.885, bid=0.875, mid_screen=0.93)
        r = leg_gate(dict(leg), **PRE)
        self.assertIn("G2_STEAM_AGAINST_4C_UNSETTLED", r["flags"])
        self.assertEqual(r["action"], "REQUOTE")
        self.assertAlmostEqual(r["p_use"], 0.88)              # never the screen mid
        r2 = leg_gate(dict(leg), steam_settled=True, **PRE)
        self.assertEqual(r2["action"], "OK")

    def test_high_band_wide_requotes(self):
        r = leg_gate(dict(PROT, ask=0.99, bid=0.94), **PRE)    # mid 96.5, width 5c
        self.assertIn("G3_HIGH_BAND_WIDE", r["flags"])
        self.assertEqual(r["action"], "REQUOTE")

    def test_wide_over_8c_and_empty_book_block(self):
        self.assertEqual(leg_gate(dict(PROT, ask=0.99, bid=0.90), **PRE)["action"], "BLOCK")
        self.assertEqual(leg_gate(dict(PROT, ask=0.30, bid=0.25), **PRE)["action"], "BLOCK")

    def test_stale_quote_and_age_not_evaluated(self):
        self.assertEqual(leg_gate(dict(PROT), now_minus_tip_min=-90, quote_age_min=45)["action"], "REQUOTE")
        r = leg_gate(dict(PROT), now_minus_tip_min=-90)
        self.assertIn("G3_QUOTE_AGE_NOT_EVALUATED", r["flags"])

    def test_news_requote_and_own_player_block(self):
        self.assertEqual(leg_gate(dict(PROT, inj_submit="Questionable"), **PRE)["action"], "REQUOTE")
        self.assertEqual(leg_gate(dict(PROT), own_status="Out", **PRE)["action"], "BLOCK")

    def test_consensus_is_shadow_only(self):
        r = leg_gate(dict(PROT, mid_screen=0.94), dk_dir="FOR", **PRE)
        self.assertTrue(r["shadow"]["S667_1_both_for"])
        self.assertFalse(r["shadow"]["S667_1_input_asof"])
        self.assertAlmostEqual(r["p_use"], 0.97)
        self.assertEqual(r["selection_effect"], "none")

    def test_families_and_sports(self):
        self.assertEqual(leg_family("KXNBATOTAL", "no"), "TAIL_TOTAL_NO")
        self.assertEqual(leg_family("KXNFLTEAMTOTAL", "yes"), "TEAM_TOTAL_YES")
        self.assertEqual(leg_family("KXNHLSPREAD", "no"), "ALT_SPREAD_NO")
        self.assertEqual(sport_of("KXEPLGAME"), "excluded")
        self.assertEqual(sport_of("KXUFCFIGHT"), "excluded")


class Ticket(unittest.TestCase):
    def test_protected_picks_required(self):
        legs = [leg_gate(dict(PROT), **PRE)]
        self.assertEqual(ticket_gate(legs, stake_dollars=2.5, protected_picks=False)["action"], "BLOCK")

    def test_same_player_stack_swaps(self):
        a = leg_gate(dict(PROT), **PRE)
        b = leg_gate(dict(PROT, ticker="KXNBAPTSPROT-26DEC21CHIMIA-MIAGANTETOKOUNMPO7-20"), **PRE)
        t = ticket_gate([a, b], stake_dollars=2.5)
        self.assertIn("T_SAME_PLAYER_STACK_SWAP", t["flags"])
        self.assertEqual(t["action"], "SWAP")

    def test_dollars_and_honest_probability(self):
        legs = [nhl_ml(i) for i in range(3)]
        t = ticket_gate(legs, stake_dollars=2.5)
        self.assertEqual(t["action"], "OK")
        self.assertAlmostEqual(t["p_honest"], 0.9 ** 3)
        self.assertAlmostEqual(t["expected_return_dollars"], 2.5 * 0.9 ** 3 / 0.905 ** 3, places=4)

    def test_screen_overstatement(self):
        r = leg_gate(dict(ticker="KXNHLGAME-26DEC21ABCD-AB", side="yes", ask=0.885, bid=0.875, mid_screen=0.93),
                     steam_settled=True, **PRE)
        t = ticket_gate([r], stake_dollars=2.5)
        self.assertAlmostEqual(t["screen_overstatement"], 0.93 / 0.88)


class Dabble(unittest.TestCase):
    def test_exactly_16(self):
        legs = [nhl_ml(i, 0.90 + (i % 5) / 100) for i in range(20)]
        d = dabble16(legs)
        self.assertEqual(d["status"], "BUILT")
        self.assertEqual(d["n_legs"], 16)
        self.assertEqual(len(d["legs"]), 16)

    def test_not_buildable_never_15(self):
        d = dabble16([nhl_ml(i) for i in range(15)])
        self.assertEqual(d["status"], "NOT_BUILDABLE")
        self.assertEqual(d["n_legs"], 0)

    def test_one_per_game_and_ncaab_excluded(self):
        same = [nhl_ml(i, game="26DEC21SAMEGAME") for i in range(20)]
        self.assertEqual(dabble16(same)["status"], "NOT_BUILDABLE")
        nc = [leg_gate(dict(ticker="KXNCAAMBGAME-26DEC21G%02d-A" % i, side="yes", ask=0.95, bid=0.94,
                            mid_screen=0.945), **PRE) for i in range(20)]
        self.assertEqual(dabble16(nc)["status"], "NOT_BUILDABLE")


if __name__ == "__main__":
    unittest.main()
