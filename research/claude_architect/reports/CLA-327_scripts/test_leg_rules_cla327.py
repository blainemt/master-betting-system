#!/usr/bin/env python3
"""Unit tests for leg_rules_cla327 (run: python3 -B -m unittest test_leg_rules_cla327 -v)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import leg_rules_cla327 as R  # noqa: E402

SLATE = "2026-12-27"


def shadow_row(teams="MILORL", prefix="ORLDBANE", lz=0.0345, status="OK", opp="MIL", maxdate="2026-12-25", **extra):
    f = {"log_idx_zone": lz, "idx_flat": 1.03, "ub_dp_yes_1plus": 0.004}
    f.update(extra)
    return {"row_type": "player", "kalshi_teams": teams, "kalshi_player_prefix": prefix, "status": status,
            "opponent": opp, "feature_max_game_date": maxdate, "features": f, "flags": ["H1_PLAYER", "STALE_OPP_WINDOW"]}


def idx(*rows):
    return {(r["kalshi_teams"], r["kalshi_player_prefix"]): r for r in rows}


def leg(ticker, side="yes", ask=0.91, bid=0.90, player="Desmond Bane", sport="NBA"):
    return {"ticker": ticker, "side": side, "series": ticker.split("-")[0], "side_ask": ask, "side_bid": bid,
            "player": player, "game_key": ticker.split("-")[1], "sport": sport}


T1 = "KXNBA3PTPROT-26DEC27MILORL-ORLDBANE3-1"
T2 = "KXNBA3PTPROT-26DEC27MILORL-ORLDBANE3-2"
P1 = "KXNBAPTSPROT-26DEC27MILORL-ORLDBANE3-15"


class TestParse(unittest.TestCase):
    def test_ticker(self):
        t = R.parse_ticker(T2)
        self.assertEqual((t["series"], t["teams"], t["prefix"], t["rung"]), ("KXNBA3PTPROT", "MILORL", "ORLDBANE", 2.0))

    def test_short_ticker(self):
        self.assertIsNone(R.parse_ticker("KXNBATOTAL")["teams"])

    def test_leg_class(self):
        self.assertEqual(R.leg_class(leg(T1)), "threes_yes_floor")
        self.assertEqual(R.leg_class(leg(T1, side="no")), "threes_no_ceiling")
        self.assertEqual(R.leg_class(leg(P1)), "points_yes_floor")
        self.assertEqual(R.leg_class(leg("KXNBAREBPROT-26DEC27MILORL-ORLDBANE3-4")), "other")

    def test_zone_class_cuts(self):
        self.assertEqual([R.zone_class(x) for x in (0.03, 0.0299, -0.03, -0.0299, None)],
                         ["HI", "MID", "LO", "MID", "NA"])

    def test_mid(self):
        self.assertEqual(R.mid_of({"side_ask": 0.91, "side_bid": 0.90}), 0.905)
        self.assertEqual(R.mid_of({"side_ask": 0.91, "side_bid": None}), 0.90)
        self.assertEqual(R.mid_of({"side_ask": 0.91, "side_bid": 0.80}), 0.90)   # wide quote: ask - 1c
        self.assertIsNone(R.mid_of({}))


class TestZoneRules(unittest.TestCase):
    def test_z0_never_acts(self):
        for lz in (-0.2, 0.0, 0.2):
            r = R.tag_leg(leg(T1), idx(shadow_row(lz=lz)), SLATE)
            self.assertEqual((r["zone_action"], r["p_adjust_pp"], r["max_stake_change_usd"], r["zone_weight"]),
                             ("NONE", 0.0, 0.0, 0.0))
            self.assertEqual(R.validate(r), [])

    def test_favourable_sides(self):
        hi = idx(shadow_row(lz=0.05))
        self.assertTrue(R.tag_leg(leg(T1), hi, SLATE)["zone_favourable"])
        self.assertFalse(R.tag_leg(leg(T1, side="no"), hi, SLATE)["zone_favourable"])
        self.assertIsNone(R.tag_leg(leg(T1), idx(shadow_row(lz=0.0)), SLATE)["zone_favourable"])

    def test_z1_thin_sample_hides_index(self):
        r = R.tag_leg(leg(T1), idx(shadow_row(status="THIN_SAMPLE")), SLATE)
        self.assertEqual((r["zone_class"], r["zone_status"], r["log_idx_zone"]), ("NA", "THIN_SAMPLE", None))

    def test_z1_same_day_feature_rejected(self):
        r = R.tag_leg(leg(T1), idx(shadow_row(maxdate=SLATE)), SLATE)
        self.assertEqual(r["zone_status"], "FEATURE_NOT_ASOF")

    def test_z1_accuracy_field_rejected(self):
        r = R.tag_leg(leg(T1), idx(shadow_row(opp_c3_acc_allowed=0.4)), SLATE)
        self.assertEqual(r["zone_status"], "BANNED_ACCURACY_FIELD")

    def test_no_row(self):
        r = R.tag_leg(leg(T1), {}, SLATE)
        self.assertEqual((r["zone_class"], r["zone_status"]), ("NA", "NO_ROW"))

    def test_upper_bound_only_on_1plus(self):
        s = idx(shadow_row())
        self.assertEqual(R.tag_leg(leg(T1), s, SLATE)["ub_dp_pp"], 0.4)
        self.assertIsNone(R.tag_leg(leg(T2), s, SLATE)["ub_dp_pp"])

    def test_validate_rejects_action(self):
        r = R.tag_leg(leg(T1), idx(shadow_row()), SLATE)
        r["zone_action"] = "VETO"
        self.assertTrue(R.validate(r))


class TestStanding(unittest.TestCase):
    def test_yes_prop_must_be_prot(self):
        self.assertIn("YES_PROP_NOT_PROT_BLOCK", R.standing_checks(leg("KXNBA3PT-26DEC27MILORL-ORLDBANE3-1")))
        self.assertEqual(R.standing_checks(leg(T1)), [])

    def test_bp59_mirror(self):
        plain_no = leg("KXNBA3PT-26DEC27MILORL-ORLDBANE3-5", side="no", ask=0.80)
        self.assertIn("BP59_PLAIN_3PT_NO_BLOCK", R.standing_checks(plain_no))
        self.assertNotIn("BP59_PLAIN_3PT_NO_BLOCK", R.standing_checks(dict(plain_no, side_ask=0.79)))
        prot_no = leg("KXNBA3PTPROT-26DEC27MILORL-ORLDBANE3-5", side="no", ask=0.93)
        self.assertEqual(R.standing_checks(prot_no), ["PLAYER_NO_CEILING_REVIEW"])

    def test_sport_rules(self):
        self.assertIn("NCAAB_LIVE_BLOCK", R.standing_checks(leg(T1, sport="NCAAB")))
        self.assertIn("NON_CORE_SPORT_BLOCK", R.standing_checks(leg(T1, sport="UFC")))

    def test_tight_rung_note(self):
        s = idx(shadow_row())
        self.assertEqual(R.tag_leg(leg(T2), s, SLATE)["notes"], ["TIGHT_RUNG_YES_THREES"])
        self.assertEqual(R.tag_leg(leg(T1), s, SLATE)["notes"], [])


class TestIndependence(unittest.TestCase):
    def test_unit_groups_same_player(self):
        self.assertEqual(R.unit_key(leg(T1)), R.unit_key(leg(P1)))
        other = leg("KXNBA3PTPROT-26DEC27MILORL-ORLJSUGGS4-1", player="Jalen Suggs")
        self.assertNotEqual(R.unit_key(leg(T1)), R.unit_key(other))

    def test_joint_hit(self):
        self.assertAlmostEqual(R.joint_hit(0.9, 0.9, 0.0), 0.81)
        self.assertAlmostEqual(R.joint_hit(0.879, 0.9145, 0.34), 0.879 * 0.9145 + 0.34 * (0.879 * 0.121 * 0.9145 * 0.0855) ** 0.5)
        self.assertLessEqual(R.joint_hit(0.9, 0.95, 1.0), 0.9)

    def test_ticket_audit_counts(self):
        s = idx(shadow_row(), shadow_row(prefix="ORLJSUGGS", lz=0.034))
        t = {"tag": "X", "stake_usd": 2.5, "target_multiple": 100,
             "legs": [leg(T2), leg(P1), leg("KXNBA3PTPROT-26DEC27MILORL-ORLJSUGGS4-1", player="Jalen Suggs"),
                      leg("KXNBA3PTPROT-26DEC27MILORL-ORLDBANE3-6", side="no", ask=0.93, bid=0.92)]}
        rows, summ = R.audit_ticket(t, s, SLATE)
        self.assertEqual((summ["n_legs"], summ["n_units"], summ["same_player_stacks"]), (4, 2, 1))
        self.assertEqual(summ["max_yes_threes_vs_one_defence"], 2)
        self.assertEqual(summ["same_player_two_threes_rungs"], 1)
        self.assertEqual(summ["tight_rung_yes_threes"], 1)
        self.assertEqual(summ["threes_no_ceilings"], 1)
        self.assertEqual(summ["standing_reviews"], ["PLAYER_NO_CEILING_REVIEW"])
        self.assertFalse(summ["verdict_changed_by_zone"])
        self.assertEqual(R.validate(summ), [])

    def test_same_defence_info_at_four(self):
        names = ("ORLAA", "ORLBB", "ORLCC", "ORLDD")
        s = idx(*[shadow_row(prefix=n) for n in names])
        t = {"tag": "Y", "stake_usd": 1.0, "legs": [leg("KXNBA3PTPROT-26DEC27MILORL-%s1-1" % n, player=n) for n in names]}
        _, summ = R.audit_ticket(t, s, SLATE)
        self.assertIn("SAME_DEFENCE_4_YES_THREES", summ["info"])


class TestExposure(unittest.TestCase):
    def _rows(self, tickers):
        return [R.tag_leg(leg(t, player=t.split("-")[2]), {}, SLATE) for t in tickers]

    def test_unit_cap_flag(self):
        a = self._rows([T2])
        b = self._rows(["KXNBA3PTPROT-26DEC27MILORL-ORLJSUGGS4-1"])
        total, out = R.wave_exposure([(3.0, a), (3.0, a), (4.0, b)])
        self.assertEqual(total, 10.0)
        u = {r["unit"]: r for r in out if r["row_type"] == "unit_exposure"}
        self.assertTrue(u["26DEC27MILORL|ORLDBANE3"]["over_shadow_cap"])     # 60% > 40%
        self.assertFalse(u["26DEC27MILORL|ORLJSUGGS4"]["over_shadow_cap"])   # 40% is not over
        lg = {r["ticker"]: r for r in out if r["row_type"] == "threes_leg_exposure"}
        self.assertTrue(lg[T2]["over_shadow_cap"])                           # tight rung on 60% > 20%
        self.assertTrue(all(r["action"] == "NONE" for r in out))

    def test_switch_player_never_offers_tighter_rung(self):
        cands = [{"unit": "g|A", "rung_rank": 1, "p_anchor": 0.95}, {"unit": "g|A", "rung_rank": 2, "p_anchor": 0.91},
                 {"unit": "g|B", "rung_rank": 1, "p_anchor": 0.90}, {"unit": "g|C", "rung_rank": 2, "p_anchor": 0.93}]
        nxt = R.next_leg_switch_player(cands, capped_units={"g|A"}, held_units=set())
        self.assertEqual(nxt["unit"], "g|B")
        self.assertIsNone(R.next_leg_switch_player(cands, capped_units={"g|A", "g|B"}, held_units=set()))
        self.assertIsNone(R.next_leg_switch_player(cands, capped_units={"g|A"}, held_units={"g|B"}))


if __name__ == "__main__":
    unittest.main()
