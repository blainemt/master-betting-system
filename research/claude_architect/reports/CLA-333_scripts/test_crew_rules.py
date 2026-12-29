#!/usr/bin/env python3
"""Tests for crew_rules.py. Run: python3 -B -m unittest test_crew_rules -v (from this folder)."""
import sys
import unittest

sys.dont_write_bytecode = True
import crew_rules as cr  # noqa: E402


def game(sport="NBA", key="NBA:AAA@BBB:2026-12-27", z=0.0, usable=True, veto=False, crew=("A One", "B Two", "C Three")):
    return cr.game_rule_row(sport, key, "2026-12-27", "RATED" if usable else "CREW_MISSING", usable, z, [],
                            crew=list(crew), state_age_days=2, bp88_veto=veto)


def leg(ticker, side="yes", sport="NBA", key="NBA:AAA@BBB:2026-12-27", ask=0.96, bid=0.94, player="P One", **kw):
    d = {"ticker": ticker, "side": side, "sport": sport, "game_key": key, "ask": ask, "bid": bid, "player": player}
    d.update(kw)
    return d


class Buckets(unittest.TestCase):
    def test_bucket_edges(self):
        self.assertEqual(cr.whistle_bucket(1.0, True), "HIGH")
        self.assertEqual(cr.whistle_bucket(-1.0, True), "LOW")
        self.assertEqual(cr.whistle_bucket(0.99, True), "MID")
        self.assertEqual(cr.whistle_bucket(2.0, False), "UNKNOWN")
        self.assertEqual(cr.whistle_bucket(None, True), "UNKNOWN")

    def test_game_row_never_acts(self):
        for z in (-2.0, 0.0, 2.0):
            g = game(z=z)
            self.assertEqual((g["leg_action"], g["p_shift"], g["stake_delta_usd"], g["promoted"]), ("NONE", 0, 0, False))

    def test_unknown_crew_is_neutral(self):
        g = game(usable=False, z=None)
        self.assertIn("CR-U1_CREW_UNKNOWN_NEUTRAL", g["rule_codes"])
        self.assertEqual(g["whistle_bucket"], "UNKNOWN")

    def test_nhl_veto_states(self):
        self.assertEqual(game("NHL", "NHL:A@B:2026-12-27", veto=True)["booster_action"], "FOLLOW_PRODUCTION_VETO")
        self.assertEqual(game("NHL", "NHL:A@B:2026-12-27", veto=None)["booster_action"], "PRODUCTION_FAILS_CLOSED")
        self.assertEqual(game("NHL", "NHL:A@B:2026-12-27", veto=False)["booster_action"], "NONE")

    def test_sport_not_covered(self):
        g = cr.game_rule_row("NFL", "NFL:A@B:2026-12-27", "2026-12-27", None, False, None, [])
        self.assertEqual(g["rule_codes"], ["CR-U0_SPORT_NOT_COVERED"])


class Legs(unittest.TestCase):
    def test_prot_points_yes_low_crew_is_watch_not_veto(self):
        r = cr.leg_rule_row(leg("KXNBAPTSPROT-26DEC27AAABBB-AAAPONE1-15"), game(z=-1.4))
        self.assertEqual(r["decision"], "INCLUDE")
        self.assertEqual(r["watch_codes"], ["W1_PTS_YES_LOW_WHISTLE"])
        self.assertEqual(r["advisory"], "WHISTLE_HEADWIND")
        self.assertEqual(r["tie_break_rank"], -1)
        self.assertAlmostEqual(r["p_book"], 0.95)
        self.assertEqual(r["p_shift"], 0)

    def test_yes_prop_off_protected_series_is_vetoed(self):
        r = cr.leg_rule_row(leg("KXNBAPTS-26DEC27AAABBB-AAAPONE1-15"), game())
        self.assertEqual(r["vetoes"], ["YES_NOT_PROT"])
        self.assertEqual(r["decision"], "VETO")

    def test_player_no_is_vetoed(self):
        r = cr.leg_rule_row(leg("KXNBAREB-26DEC27AAABBB-AAAPONE1-12", side="no"), game())
        self.assertEqual(r["vetoes"], ["NO_PLAYER_CEILING"])

    def test_total_no_over_high_crew_headwind(self):
        r = cr.leg_rule_row(leg("KXNBATOTAL-26DEC27AAABBB-250", side="no", player=None), game(z=1.3))
        self.assertEqual((r["kind"], r["advisory"], r["decision"]), ("total", "WHISTLE_HEADWIND", "INCLUDE"))

    def test_rebound_floor_has_no_sign(self):
        r = cr.leg_rule_row(leg("KXNBAREBPROT-26DEC27AAABBB-AAAPONE1-4"), game(z=1.3))
        self.assertEqual((r["whistle_sign"], r["advisory"]), (0, "NONE"))

    def test_ncaab_on_kalshi_and_non_core(self):
        r = cr.leg_rule_row(leg("KXNCAABPTSPROT-26DEC27AAABBB-AAAPONE1-10", sport="NCAAB"), None)
        self.assertIn("NCAAB_EXCLUDED_ON_KALSHI", r["vetoes"])
        r = cr.leg_rule_row(leg("KXEPLGAME-26DEC27AAABBB-AAA", sport="EPL", player=None), None)
        self.assertIn("SPORT_NOT_CORE", r["vetoes"])

    def test_missing_game_row(self):
        r = cr.leg_rule_row(leg("KXNBAASTPROT-26DEC27AAABBB-AAAPONE1-4"), None)
        self.assertEqual((r["whistle_bucket"], r["decision"], r["watch_codes"]), ("UNKNOWN", "INCLUDE", []))


class Tickets(unittest.TestCase):
    def _rows(self, n, g, prefix="KXNBAREBPROT"):
        return [cr.leg_rule_row(leg("%s-26DEC27AAABBB-AAAP%d-4" % (prefix, i), player="P%d" % i, key=g["game_key"]), g)
                for i in range(n)]

    def test_cluster_warning(self):
        t = cr.ticket_lint(self._rows(4, game()), 2.50)
        self.assertEqual((t["status"], t["warnings"], t["max_legs_one_crew"]), ("WARN", ["CREW_CLUSTER_GT_3"], 4))
        self.assertEqual(cr.ticket_lint(self._rows(3, game()), 2.50)["status"], "PASS")

    def test_headwind_warning_and_block(self):
        rows = self._rows(2, game(z=-1.5), prefix="KXNBAPTSPROT")
        self.assertEqual(cr.ticket_lint(rows, 5)["warnings"], ["HEADWIND_LEGS_GT_1"])
        rows.append(cr.leg_rule_row(leg("KXNBAPTS-26DEC27AAABBB-AAAPX-30", side="no", player="PX"), game(z=-1.5)))
        self.assertEqual(cr.ticket_lint(rows, 5)["status"], "BLOCK")

    def test_probability_product(self):
        t = cr.ticket_lint(self._rows(2, game()), 1.00)
        self.assertAlmostEqual(t["p_all_independent"], round(0.95 * 0.95, 4))
        self.assertAlmostEqual(t["expected_misses"], 0.1)

    def test_dabble_needs_16(self):
        g = [game(key="NBA:G%d@H:2026-12-27" % i) for i in range(8)]
        rows = [cr.leg_rule_row(leg("L%d" % i, platform="dabble", kind="player", market="rebounds", side="more",
                                    key=g[i // 2]["game_key"], player="P%d" % i), g[i // 2]) for i in range(16)]
        self.assertEqual(cr.ticket_lint(rows, 10, platform="dabble")["status"], "PASS")
        self.assertEqual(cr.ticket_lint(rows[:15], 10, platform="dabble")["blocks"], ["DABBLE_NOT_16_LEGS"])

    def test_wave_share_and_duplicate_ref(self):
        g1, g2 = game(key="NBA:A@B:2026-12-27", z=1.5), game(key="NBA:C@D:2026-12-27", z=0.0)
        t = [{"ticket_id": "t%d" % i, "stake_usd": 2.5,
              "legs": [cr.leg_rule_row(leg("KXNBAREBPROT-26DEC27AB-AP%d-4" % i, key=g1["game_key"]), g1)]} for i in range(3)]
        t.append({"ticket_id": "t3", "stake_usd": 2.5,
                  "legs": [cr.leg_rule_row(leg("KXNBAREBPROT-26DEC27CD-CP1-4", key=g2["game_key"]), g2)]})
        w = cr.wave_lint(t, {g1["game_key"]: g1, g2["game_key"]: g2})
        self.assertEqual(w["wave_usd"], 10.0)
        self.assertEqual(w["share_by_game"][g1["game_key"]], 0.75)
        self.assertTrue(any(x.startswith("EXTREME_CREW_GAME_SHARE") for x in w["warnings"]))
        self.assertEqual(w["status"], "FAULT")       # both fixture games list the same three referees
        self.assertEqual(len(w["faults"]), 3)

    def test_rung_switch_takes_another_player(self):
        g_low, g_mid = game(z=-1.5), game(key="NBA:C@D:2026-12-27")
        blocked = cr.leg_rule_row(leg("KXNBAPTSPROT-26DEC27AAABBB-AAASTAR-15", player="Star"), g_mid)
        tighter = cr.leg_rule_row(leg("KXNBAPTSPROT-26DEC27AAABBB-AAASTAR-20", player="Star", ask=0.9, bid=0.88), g_mid)
        a = cr.leg_rule_row(leg("KXNBAPTSPROT-26DEC27AAABBB-AAAONE-10", player="One", ask=0.96, bid=0.94), g_low)
        b = cr.leg_rule_row(leg("KXNBAPTSPROT-26DEC27CD-CTWO-10", player="Two", ask=0.96, bid=0.94, key=g_mid["game_key"]), g_mid)
        c = cr.leg_rule_row(leg("KXNBAPTSPROT-26DEC27CD-CTHREE-10", player="Three", ask=0.94, bid=0.92, key=g_mid["game_key"]), g_mid)
        pick = cr.pick_replacement(blocked, [tighter, a, b, c])
        self.assertEqual(pick["player"], "Two")       # same price as One; One sits under a LOW crew
        self.assertEqual(cr.pick_replacement(blocked, [tighter]), None)


if __name__ == "__main__":
    unittest.main()
