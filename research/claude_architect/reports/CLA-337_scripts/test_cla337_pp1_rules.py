#!/usr/bin/env python3
"""Unit tests for cla337_pp1_rules.py (self-contained; no data file is read)."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla337_pp1_rules as m

OKROW = {"status": "OK", "feature_age_days": 1.0}


def row(**kw):
    r = dict(OKROW)
    r.update(kw)
    return r


def q(ticker, side="no", ask=0.92, bid=0.89, cal=None, **kw):
    d = {"ticker": ticker, "side": side, "ask": ask, "bid": bid, "cal_p": cal, "quote_before_start": True}
    d.update(kw)
    return d


class Tickers(unittest.TestCase):
    def test_protas_is_not_protected(self):
        self.assertFalse(m.is_prot_series(m.series_of("KXNHLPTS-26DEC26CBJWSH-WSHAPROTAS21-2")))
        self.assertTrue(m.is_prot_series("KXNBAREBPROT"))
        self.assertFalse(m.is_prot_series("PROT"))

    def test_parse_player(self):
        t = m.parse_ticker("KXNHLPTS-26DEC27BOSNJ-BOSDPASTRNAK88-2")
        self.assertEqual((t["kind"], t["team"], t["rung"], t["away"], t["home"]), ("player", "BOS", 2, "BOS", "NJ"))

    def test_parse_two_letter_home(self):
        t = m.parse_ticker("KXNHLAST-26DEC08SEASJ-SEABMONTOUR62-2")
        self.assertEqual((t["away"], t["home"], t["team"]), ("SEA", "SJ", "SEA"))
        t = m.parse_ticker("KXNHLPTS-26DEC26UTALA-LAAPANARIN10-3")
        self.assertEqual((t["away"], t["home"], t["team"]), ("UTA", "LA", "LA"))

    def test_parse_game_level(self):
        t = m.parse_ticker("KXNHLSPREAD-26DEC27OTTNYI-NYI3")
        self.assertEqual((t["kind"], t["team"], t["n"]), ("spread", "NYI", 3))
        t = m.parse_ticker("KXNHLTEAMTOTAL-26DEC27BOSNJ-NJ2")
        self.assertEqual((t["kind"], t["team"], t["n"]), ("team_total", "NJ", 2))
        t = m.parse_ticker("KXNHLTOTAL-26DEC26VGKSJ-10")
        self.assertEqual((t["kind"], t["n"]), ("total", 10))
        self.assertIsNone(m.parse_ticker("KXNBAREB-26DEC01NYKCHI-CHIMBUZELIS14-2"))


class Role(unittest.TestCase):
    def test_class_boundaries(self):
        self.assertEqual(m.pp_class(4, 0.9, 1), "unknown")
        self.assertEqual(m.pp_class(5, 0.45, 5), "PP1")
        self.assertEqual(m.pp_class(5, 0.449, 1), "PP2")
        self.assertEqual(m.pp_class(9, 0.60, 6), "PP2")
        self.assertEqual(m.pp_class(9, 0.149, 9), "noPP")
        self.assertEqual(m.pp_class(9, None, 9), "unknown")

    def test_role_lock(self):
        on = m.role_state(row(pp_class="PP1", pp_share_l10=0.8, pp_role_change="none", p_first_unit_tonight=0.96, in_last_unit=True))
        self.assertTrue(on["locked_on_first_unit"])
        self.assertIn("STAR_SHARE", on["flags"])
        off = m.role_state(row(pp_class="PP1", pp_share_l10=0.6, pp_role_change="none", p_first_unit_tonight=0.96, in_last_unit=False))
        self.assertFalse(off["locked_on_first_unit"])
        stale = m.role_state({"pp_class": "noPP", "status": "OK_STALE", "p_first_unit_tonight": 0.01})
        self.assertFalse(stale["locked_off_power_play"])
        lock = m.role_state(row(pp_class="noPP", p_first_unit_tonight=0.01))
        self.assertTrue(lock["locked_off_power_play"])


class KalshiLeg(unittest.TestCase):
    def test_yes_player_prop_blocked(self):
        d = m.kalshi_leg_rule(q("KXNHLPTS-26DEC27BOSNJ-BOSDPASTRNAK88-1", side="yes", ask=0.78, bid=0.75), row(pp_class="PP1"))
        self.assertEqual(d["tier"], "BLOCK_NO_PROT")

    def test_protas_yes_still_blocked(self):
        d = m.kalshi_leg_rule(q("KXNHLPTS-26DEC26CBJWSH-WSHAPROTAS21-1", side="yes", ask=0.6, bid=0.57), row(pp_class="PP1"))
        self.assertEqual(d["tier"], "BLOCK_NO_PROT")

    def test_assist_ceiling_on_first_unit_vetoed(self):
        d = m.kalshi_leg_rule(q("KXNHLAST-26DEC08SEASJ-SEABMONTOUR62-2"), row(pp_class="PP1", pp_share_l10=0.7))
        self.assertEqual(d["tier"], "VETO_SHADOW")
        self.assertIn("AST_NO_ON_FIRST_UNIT", d["reasons"])

    def test_tail_cap(self):
        d = m.kalshi_leg_rule(q("KXNHLPTS-26DEC27BOSNJ-BOSDPASTRNAK88-3", ask=0.97, bid=0.95), row(pp_class="PP1", pp_share_l10=0.8))
        self.assertEqual(d["p_use"], 0.93)
        self.assertIn("PP1_TAIL_CAP", d["reasons"])
        self.assertEqual(d["tier"], "ELIGIBLE_FIRST_UNIT")

    def test_min_of_mid_and_cal(self):
        d = m.kalshi_leg_rule(q("KXNHLPTS-26DEC27BOSNJ-NJJBRATT63-2", ask=0.92, bid=0.90, cal=0.88), row(pp_class="PP2"))
        self.assertEqual(d["p_use"], 0.88)
        self.assertTrue(d["meets_85"])
        self.assertFalse(d["meets_90"])

    def test_role_locked_tier_and_floor(self):
        d = m.kalshi_leg_rule(q("KXNHLPTS-26DEC27BOSNJ-NJXBOURGAULT5-2", ask=0.95, bid=0.93), row(pp_class="noPP", p_first_unit_tonight=0.01))
        self.assertEqual(d["tier"], "ELIGIBLE_ROLE_LOCKED_OFF_PP")
        d = m.kalshi_leg_rule(q("KXNHLPTS-26DEC27BOSNJ-NJXBOURGAULT5-2", ask=0.84, bid=0.82), row(pp_class="noPP", p_first_unit_tonight=0.01))
        self.assertEqual(d["tier"], "BELOW_FLOOR")

    def test_wide_and_empty_book(self):
        d = m.kalshi_leg_rule(q("KXNHLPTS-26DEC27BOSNJ-NJJBRATT63-2", ask=0.92, bid=0.87), row(pp_class="PP2"))
        self.assertEqual(d["tier"], "WIDE_QUOTE")
        d = m.kalshi_leg_rule(q("KXNHLPTS-26DEC27BOSNJ-NJJBRATT63-2", ask=0.92, bid=0.10), row(pp_class="PP2"))
        self.assertEqual(d["tier"], "NO_QUOTE")

    def test_width_rounding(self):
        d = m.kalshi_leg_rule(q("KXNHLPTS-26DEC27BOSNJ-NJJBRATT63-2", ask=0.7, bid=0.65), row(pp_class="PP2"))
        self.assertIn("WIDE_QUOTE", d["reasons"])  # 0.7 - 0.65 is 0.04999 in floating point; rounded it is 0.05

    def test_in_play_blocked(self):
        d = m.kalshi_leg_rule(q("KXNHLPTS-26DEC27BOSNJ-NJJBRATT63-2", quote_before_start=False), row(pp_class="PP2"))
        self.assertEqual(d["tier"], "BLOCK_IN_PLAY")

    def test_game_level_passes_through(self):
        d = m.kalshi_leg_rule(q("KXNHLSPREAD-26DEC27OTTNYI-NYI3", ask=0.9, bid=0.88))
        self.assertEqual(d["tier"], "GAME_LEVEL")
        self.assertEqual(d["game_group"], "nhl:game:26DEC27:OTTNYI")

    def test_never_applied(self):
        d = m.kalshi_leg_rule(q("KXNHLPTS-26DEC27BOSNJ-NJJBRATT63-2"), row(pp_class="PP2"))
        self.assertEqual((d["action"], d["applied"], d["max_stake_change_usd"]), ("LOG_ONLY", False, 0))


class Tickets(unittest.TestCase):
    def test_signs(self):
        self.assertEqual(m.scoring_signs({"ticker": "KXNHLSPREAD-26DEC27OTTNYI-NYI3", "side": "no"}), {"NYI": -1, "OTT": 1})
        self.assertEqual(m.scoring_signs({"ticker": "KXNHLTOTAL-26DEC26VGKSJ-10", "side": "no"}), {"VGK": -1, "SJ": -1})
        self.assertEqual(m.scoring_signs({"ticker": "KXNHLPTS-26DEC27BOSNJ-BOSDPASTRNAK88-2", "side": "no"}), {"BOS": -1})

    def test_opposite_direction_player_vs_game(self):
        a = m.ticket_audit([{"ticker": "KXNHLPTS-26DEC27BOSNJ-BOSDPASTRNAK88-2", "side": "no"},
                            {"ticker": "KXNHLTEAMTOTAL-26DEC27BOSNJ-BOS4", "side": "yes"}])
        self.assertIn("OPPOSITE_DIRECTION_PLAYER_PAIR", a["violations"])
        self.assertEqual(a["opposite_direction_pairs"][0]["kind"], "player_vs_game")
        self.assertEqual(a["independent_nhl_game_legs"], 0)

    def test_same_direction_is_one_block(self):
        a = m.ticket_audit([{"ticker": "KXNHLPTS-26DEC27BOSNJ-BOSDPASTRNAK88-2", "side": "no"},
                            {"ticker": "KXNHLTOTAL-26DEC27BOSNJ-10", "side": "no"},
                            {"ticker": "KXNHLTOTAL-26DEC27OTTNYI-10", "side": "no"}])
        self.assertEqual(a["violations"], [])
        self.assertEqual(a["same_game_blocks"], [{"game": "26DEC27:BOSNJ", "legs": 2}])
        self.assertEqual(a["independent_nhl_game_legs"], 1)

    def test_caps(self):
        a = m.ticket_audit([{"ticker": "KXNHLPTS-26DEC27BOSNJ-BOSDPASTRNAK88-2", "side": "no"},
                            {"ticker": "KXNHLPTS-26DEC27BOSNJ-BOSCMCAVOY73-2", "side": "no"}])
        self.assertIn("NHL_POINTS_NO_OVER_COACHING_CAP", a["violations"])
        self.assertIn("TEAM_GROUP_STACK", a["violations"])

    def test_yes_without_prot_listed(self):
        a = m.ticket_audit([{"ticker": "KXNHLPTS-26DEC27BOSNJ-BOSDPASTRNAK88-1", "side": "yes"}])
        self.assertEqual(a["violations"], ["YES_PLAYER_PROP_NOT_PROT"])

    def test_game_vs_game_corridor_is_not_a_player_violation(self):
        a = m.ticket_audit([{"ticker": "KXNHLTEAMTOTAL-26DEC26UTALA-LA2", "side": "yes"},
                            {"ticker": "KXNHLSPREAD-26DEC26UTALA-LA3", "side": "no"}])
        self.assertEqual(a["opposite_direction_pairs"][0]["kind"], "game_vs_game")
        self.assertEqual(a["violations"], [])

    def test_wave_cap(self):
        nyi = {"ticker": "KXNHLSPREAD-26DEC27OTTNYI-NYI3", "side": "no"}
        other = {"ticker": "KXNHLSPREAD-26DEC27BOSNJ-BOS3", "side": "no"}
        w = m.wave_audit([("a", 2.5, [nyi]), ("b", 2.5, [nyi, other]), ("c", 2.5, [nyi]), ("d", 2.5, [other]), ("e", 2.5, [])])
        g = {x["group"]: x for x in w["groups"]}
        self.assertEqual(w["wave_stake_usd"], 12.5)
        self.assertTrue(g["nhl:game:26DEC27:OTTNYI"]["over_cap"])      # 7.50 of 12.50
        self.assertFalse(g["nhl:game:26DEC27:BOSNJ"]["over_cap"])      # 5.00 of 12.50 = 0.40, not over


class Dabble(unittest.TestCase):
    def test_goals_less_excluded(self):
        self.assertEqual(m.dabble_leg_rule("goals", "less", row(pp_class="noPP"))["tier"], "BLOCK_STANDING_ORDER")

    def test_less_rules(self):
        self.assertEqual(m.dabble_leg_rule("points", "less", row(pp_class="PP1"))["tier"], "VETO_SHADOW")
        self.assertEqual(m.dabble_leg_rule("points", "less", row(pp_class="unknown"))["tier"], "VETO_SHADOW")
        self.assertEqual(m.dabble_leg_rule("shots_on_goal", "less", row(pp_class="noPP"), 0.8, 0.76)["p_use"], 0.76)

    def test_more_rules(self):
        lock = row(pp_class="PP1", pp_share_l10=0.7, pp_role_change="none", p_first_unit_tonight=0.95, in_last_unit=True)
        self.assertEqual(m.dabble_leg_rule("points", "more", lock)["tier"], "ELIGIBLE_FIRST_UNIT_LOCKED")
        down = dict(lock, pp_role_change="down")
        self.assertEqual(m.dabble_leg_rule("points", "more", down)["tier"], "VETO_SHADOW")
        d = m.dabble_leg_rule("shots_on_goal", "more", row(pp_class="PP2"), model_p=0.82)
        self.assertEqual((d["tier"], d["p_use"]), ("PRICE_ONLY", 0.70))

    def test_slip(self):
        legs = [{"sport": "nba", "team": "X", "stat": "points", "side": "more", "event_id": str(i)} for i in range(14)]
        legs += [{"sport": "nhl", "team": "BOS", "stat": "points", "side": "more", "event_id": "g"},
                 {"sport": "nhl", "team": "BOS", "stat": "assists", "side": "less", "event_id": "g"}]
        a = m.dabble_slip_audit(legs)
        self.assertEqual(a["violations"], ["OPPOSITE_DIRECTION_TEAM_PAIR"])
        self.assertIn("NOT_16_LEGS", m.dabble_slip_audit(legs[:15])["violations"])


class PostMortem(unittest.TestCase):
    def test_classes(self):
        self.assertEqual(m.postmortem("yes", "sog", True, 0.7, 0.7, 300), "HIT")
        self.assertEqual(m.postmortem("more", "sog", False, 0.7, 0.3, 300, in_unit_tonight=True), "MISS_DEPLOYMENT_SHORTFALL")
        self.assertEqual(m.postmortem("more", "sog", False, 0.7, 0.3, 300, in_unit_tonight=False), "MISS_OUT_OF_UNIT_TONIGHT")
        self.assertEqual(m.postmortem("more", "sog", False, 0.7, 0.7, 60), "MISS_LOW_TEAM_PP_TIME")
        self.assertEqual(m.postmortem("no", "points", False, 0.7, 0.7, 300, unit_mates_2plus=2), "MISS_UNIT_BLOWUP")
        self.assertEqual(m.postmortem("no", "points", False, 0.3, 0.7, 300), "MISS_ROLE_UP_TONIGHT")
        self.assertEqual(m.postmortem("no", "points", False, 0.7, 0.7, 300, team_goals=5), "MISS_TEAM_SCORED_4_PLUS")
        self.assertEqual(m.postmortem("no", "points", False, 0.7, 0.7, 300, team_goals=2), "MISS_VARIANCE")


if __name__ == "__main__":
    unittest.main()
