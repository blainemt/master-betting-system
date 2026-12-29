#!/usr/bin/env python3
"""Unit and parity tests for cla304_findings_followthrough.py.

STATUS: NOT EXECUTED. python3 was refused in the authoring session (2026-12-27).
Nothing here has been run; no pass count is claimed. Run:
    python3 test_cla304_findings_followthrough.py

The parity tests read the stored outputs of the executed jq stages (rc.jsonl,
fwd_shadow.jsonl, chord_trim.jsonl, waves.jsonl, nested_fwd.jsonl, res_s0.json,
res_s6b.json, res_s7.json) and are skipped when a file is absent.
"""
import json
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla304_findings_followthrough as m   # noqa: E402

REPORTS = os.path.dirname(HERE)
RC = os.path.join(HERE, "rc.jsonl")
FWD = os.path.join(HERE, "fwd_shadow.jsonl")
CHORD = os.path.join(HERE, "chord_trim.jsonl")
WAVES = os.path.join(HERE, "waves.jsonl")
NESTED = os.path.join(HERE, "nested_fwd.jsonl")
RES_S0 = os.path.join(HERE, "res_s0.json")
RES_S6B = os.path.join(HERE, "res_s6b.json")
RES_S7 = os.path.join(HERE, "res_s7.json")
OBS = os.path.join(REPORTS, "CLA-079_scripts", "obs.jsonl")
B3 = (0.149, 0.284, 0.407)


def approx(a, b, tol=1e-9, path=""):
    """Recursive comparison; returns a list of mismatch descriptions. Only keys of `a` are checked in dicts."""
    out = []
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        if a is not b and a != b:
            out.append("%s: %r != %r" % (path, a, b))
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if abs(a - b) > tol * max(1.0, abs(a), abs(b)):
            out.append("%s: %r != %r" % (path, a, b))
    elif isinstance(a, dict) and isinstance(b, dict):
        for k in a:
            if k not in b:
                out.append("%s.%s missing" % (path, k))
            else:
                out += approx(a[k], b[k], tol, path + "." + k)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append("%s: length %d != %d" % (path, len(a), len(b)))
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                out += approx(x, y, tol, "%s[%d]" % (path, i))
    elif a != b:
        out.append("%s: %r != %r" % (path, a, b))
    return out


def lad_row(tid, wave, as_of, posted, price):
    return {"ticket_id": tid, "wave": wave, "as_of": as_of, "_u": math.log(posted), "price": price}


def rc_ticket(tag="T_100X", day="2026-12-27", target=100, n85=30, n97=5, gross=130.0, pp=True):
    legs = [{"t": "KXNBASPREAD-26DEC27AAABBB-A%02d" % i, "s": "no", "a": 0.85, "b": 0.83, "ser": "KXNBASPREAD",
             "g": "G%d" % (i % 6), "pl": None, "ph": "pregame"} for i in range(n85)]
    legs += [{"t": "KXNBAPTSPROT-26DEC27AAABBB-P%02d" % i, "s": "yes", "a": 0.97, "b": 0.95, "ser": "KXNBAPTSPROT",
              "g": "G%d" % (i % 6), "pl": "Player %d" % i, "ph": "pregame"} for i in range(n97)]
    return {"tag": tag, "day": day, "ts": day + "T12:22:22.871481-08:00", "mt": "KXMVECROSSCATEGORY-SX-Y",
            "posted_logged": None, "target": target, "fm": gross, "P": 1 / gross, "stake": 2.5, "contracts": 1,
            "pp": pp, "ut": False, "audit": "BLOCK", "coll": "X", "legs": legs}


class NumericHelpers(unittest.TestCase):
    def test_jq_round_is_half_away_from_zero(self):
        self.assertEqual(m.jq_round(0.5), 1)
        self.assertEqual(m.jq_round(1.5), 2)
        self.assertEqual(m.jq_round(2.5), 3)      # Python round() gives 2
        self.assertEqual(m.jq_round(-0.5), -1)
        self.assertEqual(m.jq_round(2.4999), 2)
        self.assertEqual(m.r4(0.123449), 0.1234)

    def test_curve_goldens_from_cla206(self):
        self.assertAlmostEqual(m.markup(math.log(1000), B3), 0.9248, places=3)
        self.assertAlmostEqual(m.p_hat(math.log(1000), 0.0, B3), 0.0026, places=9)
        self.assertAlmostEqual(m.grid(0.0091), 0.0091, places=9)
        self.assertAlmostEqual(m.grid(0.0126), 0.013, places=9)

    def test_no_markup_below_20x(self):
        self.assertEqual(m.markup(math.log(19.9)), 0)
        self.assertGreater(m.markup(math.log(21)), 0)

    def test_tick_grid_boundary(self):
        self.assertEqual(m.tick(0.0099), 0.0001)
        self.assertEqual(m.tick(0.00995), 0.001)
        self.assertAlmostEqual(m.grid(0.01006), 0.011, places=9)

    def test_fit_recovers_known_slopes(self):
        rows = []
        for k in range(60):
            u = 2.0 + 0.15 * k
            x = m.hinges(u)
            rows.append({"x": x, "y": 0.15 * x[0] + 0.28 * x[1] + 0.40 * x[2]})
        b = m.fit_curve(rows)
        for got, want in zip(b, (0.15, 0.28, 0.40)):
            self.assertAlmostEqual(got, want, places=3)

    def test_database_paths_refused(self):
        for p in ("data/master.db", "x/pm.db", "snapshots.db-wal", "a.sqlite", "b.db-shm", "box-store-snap/x.jsonl"):
            with self.assertRaises(ValueError):
                m.safe_path(p)
        self.assertEqual(m.safe_path("rc.jsonl"), "rc.jsonl")


class LegRules(unittest.TestCase):
    def test_width_is_integer_cents(self):
        self.assertEqual(m.width_cents(0.87, 0.82), 5)     # float difference is 0.050000000000000044
        self.assertEqual(m.width_cents(0.92, 0.87), 5)     # float difference is 0.04999999999999993
        self.assertEqual(m.width_cents(0.90, 0.88), 2)
        self.assertIsNone(m.width_cents(0.90, None))
        self.assertIsNone(m.width_cents(0.90, 0))

    def test_kappa_mid(self):
        self.assertIsNone(m.kappa_mid(0.87, 0.82))
        self.assertIsNone(m.kappa_mid(0.92, 0.87))
        self.assertIsNone(m.kappa_mid(0.90, None))
        self.assertAlmostEqual(m.kappa_mid(0.90, 0.88), math.log(0.90) / math.log(0.89), places=4)

    def test_class_is_side_aware(self):
        self.assertEqual(m.leg_class("KXNBAPTSPROT", "yes"), "prot_yes")
        self.assertEqual(m.leg_class("KXNBAPTSPROT", "no"), "prot_no")      # v3 said prot_yes
        self.assertEqual(m.leg_class("KXNBATEAMTOTAL", "no"), "team_total")
        self.assertEqual(m.leg_class("KXNHLTOTAL", "no"), "game_total")
        self.assertEqual(m.leg_class("KXNFLSPREAD", "no"), "spread")
        self.assertEqual(m.leg_class("KXNBAGAME", "yes"), "moneyline")
        self.assertEqual(m.leg_class("KXNBAREB", "yes"), "prop_yes")
        self.assertEqual(m.leg_class("KXNBAREB", "no"), "prop_no")

    def test_no_leg_on_protected_series(self):
        fl = m.leg_rule_flags("KXNBAPTSPROT", "no", 0.93, 0.91)
        self.assertIn("PLAYER_NO_LEG", fl)
        self.assertNotIn("PROT_YES_BELOW_95", fl)
        self.assertNotIn("PROT_MISSING", fl)

    def test_prot_floor_band(self):
        self.assertEqual(m.leg_rule_flags("KXNBAPTSPROT", "yes", 0.93, 0.91), ["PROT_YES_BELOW_95"])
        self.assertEqual(m.leg_rule_flags("KXNBAPTSPROT", "yes", 0.96, 0.94), [])
        self.assertEqual(m.leg_rule_flags("KXNBAPTS", "yes", 0.90, 0.88), ["PROT_MISSING"])
        self.assertEqual(m.leg_rule_flags("KXNBASPREAD", "no", 0.90, 0.88), [])

    def test_sport_scope(self):
        self.assertIn("NON_CORE_SPORT", m.leg_rule_flags("KXEPLGAME", "yes", 0.90, 0.88))
        self.assertIn("NCAAB_KALSHI_POOL_EXCLUDED", m.leg_rule_flags("KXNCAAMBTOTAL", "no", 0.90, 0.88))
        self.assertEqual(m.sport_of("KXNCAAFSPREAD"), "cfb")
        self.assertEqual(m.sport_of("KXMLBKS"), "mlb")

    def test_ask_cap_and_wide_quote(self):
        self.assertEqual(m.leg_rule_flags("KXNBASPREAD", "no", 0.99, 0.98, "core"), ["CORE_ASK_985"])
        self.assertEqual(m.leg_rule_flags("KXNBASPREAD", "no", 0.99, 0.98, "surplus"), ["SURPLUS_ASK_985"])
        self.assertEqual(m.leg_rule_flags("KXNBASPREAD", "no", 0.98, 0.97), [])
        self.assertEqual(m.leg_rule_flags("KXNBASPREAD", "no", 0.87, 0.82), ["WIDE_QUOTE"])
        self.assertEqual(m.leg_rule_flags("KXNBASPREAD", "no", 0.92, 0.87), ["WIDE_QUOTE"])

    def test_bands(self):
        self.assertEqual([m.band(a) for a in (0.84, 0.85, 0.90, 0.93, 0.95, 0.97)],
                         ["<85", "85-90", "90-93", "93-95", "95-97", "97+"])


class RungRules(unittest.TestCase):
    def test_named_rung(self):
        for r in (50, 100, 250, 500, 1000, 100.0):
            self.assertTrue(m.rung_named(r))
        for r in (98.48, 61.92, 16.2984, 750):
            self.assertFalse(m.rung_named(r))

    def test_rung_self(self):
        self.assertTrue(m.rung_self(98.48, 98.47582667054655))
        self.assertFalse(m.rung_self(100, 143.85))

    def test_trim_overshoot_ticket(self):
        t = rc_ticket()
        tr = m.trim_to_rung(t["legs"], 1 / 130.0, 100, m.B_FROZEN, 0.08)
        self.assertTrue(tr["valid"])
        self.assertEqual(tr["n_surplus"], 5)
        self.assertTrue(all("PROT" in k for k in tr["surplus"]))          # the 97c legs go first
        self.assertGreaterEqual(1 / tr["p_hat_after"], 100 * 1.08 * 0.999999)
        self.assertGreater(tr["gain"], 1.0)
        self.assertLessEqual(tr["n_surplus"], m.trim_to_rung(t["legs"], 1 / 130.0, 100, m.B_FROZEN, 0)["n_surplus"])

    def test_no_trim_near_or_short(self):
        t = rc_ticket()
        self.assertEqual(m.trim_to_rung(t["legs"], 1 / 103.0, 100)["n_surplus"], 0)
        self.assertEqual(m.trim_to_rung(t["legs"], 1 / 80.0, 100)["n_surplus"], 0)
        self.assertAlmostEqual(m.trim_to_rung(t["legs"], 1 / 80.0, 100)["p_hat_after"], 1 / 80.0)

    def test_rung_above_posted_is_invalid(self):
        t = rc_ticket()
        tr = m.trim_to_rung(t["legs"], 1 / 130.0, 1000)
        self.assertFalse(tr["valid"])
        self.assertIsNone(tr["p_hat_after"])

    def test_long_ticket_not_emptied(self):
        legs = [{"t": "L%03d" % i, "s": "no", "a": 0.93} for i in range(120)]
        tr = m.trim_to_rung(legs, 0.002, 250, m.B_FROZEN, 0.08)
        self.assertTrue(tr["valid"])
        self.assertGreater(120 - tr["n_surplus"], 20)


class LadderRules(unittest.TestCase):
    W = "D27_PROT_A|2026-12-27T12"

    def test_wave_and_family_keys(self):
        self.assertEqual(m.wave_key("D27_PROT_A_1000X", "2026-12-27T12:35:12.4-08:00"), self.W)
        self.assertEqual(m.wave_key("D26LATE_BIG_PROT_5", "2026-12-26T21:09:39-08:00"), "D26LATE_BIG_PROT_5")
        self.assertEqual(m.family_key("D26_80_100X"), "D26_80")
        self.assertEqual(m.family_key("D21_P87_500A"), "D21_P87")
        self.assertEqual(m.family_key("K10a"), "K")
        self.assertEqual(m.family_key("GB250b"), "GB")
        self.assertEqual(m.family_key("D25W4_35_PROT"), "D25W4_35_PROT")
        a = {"tag": "D17_LAD_250", "ts": "2026-12-17T14:15:00-08:00"}
        b = {"tag": "D17_LAD_500", "ts": "2026-12-17T14:16:00-08:00"}
        c = {"tag": "D17_LAD_1000", "ts": "2026-12-17T16:30:00-08:00"}
        self.assertTrue(m.same_family_wave(a, b))
        self.assertFalse(m.same_family_wave(b, a))
        self.assertFalse(m.same_family_wave(a, c))

    def test_same_price_higher_rung_is_dominated(self):
        s = lad_row("D27_PROT_A_500X", self.W, "2026-12-27T12:25:32", 5006.8214, 0.0019)
        r = lad_row("D27_PROT_A_1000X", self.W, "2026-12-27T12:35:12", 38301.2202, 0.0019)
        lad, flag = m.ladder_check(r, [s, r])
        self.assertEqual(flag, "LADDER_DOMINATED")
        self.assertEqual(lad["dominated_by"], "D27_PROT_A_500X")
        self.assertEqual(lad["prev_rung"], "D27_PROT_A_500X")
        self.assertAlmostEqual(lad["elasticity"], 0.0, places=9)
        self.assertAlmostEqual(lad["win_chance_ratio"], 7.6498, places=4)
        self.assertAlmostEqual(lad["lower_rung_price"], 0.0019, places=9)

    def test_one_tick_better_is_still_dominated(self):
        w = "D27_PROT_C90|2026-12-27T12"
        s = lad_row("D27_PROT_C90_500X", w, "2026-12-27T12:30:44", 7385.3522, 0.0020)
        r = lad_row("D27_PROT_C90_1000X", w, "2026-12-27T12:34:38", 21195.1591, 0.0019)
        lad, flag = m.ladder_check(r, [s, r])
        self.assertEqual(flag, "LADDER_DOMINATED")
        self.assertAlmostEqual(lad["elasticity"], 0.0487, places=4)
        self.assertAlmostEqual(lad["win_chance_ratio"], 2.8699, places=4)

    def test_two_ticks_better_is_not_dominated(self):
        s = lad_row("A_500X", "A|h", "2026-12-27T12:30:44", 7385.0, 0.0020)
        r = lad_row("A_1000X", "A|h", "2026-12-27T12:34:38", 21195.0, 0.0018)
        lad, flag = m.ladder_check(r, [s, r])
        self.assertIsNone(lad["dominated_by"])
        self.assertEqual(flag, "LADDER_FLAT")              # elasticity about 0.10

    def test_flat_ladder_threshold(self):
        w = "D27_PROT_C90|2026-12-27T12"
        s = lad_row("D27_PROT_C90_250X", w, "2026-12-27T12:28:32", 650.9432, 0.0035)
        r = lad_row("D27_PROT_C90_500X", w, "2026-12-27T12:30:44", 7385.3522, 0.0020)
        lad, flag = m.ladder_check(r, [s, r])
        self.assertAlmostEqual(lad["elasticity"], 0.2304, places=4)
        self.assertEqual(flag, "LADDER_FLAT")
        self.assertIsNone(lad["dominated_by"])

    def test_healthy_step_has_no_flag(self):
        s = lad_row("A_50X", "A|h", "2026-12-27T12:21:02", 69.9538, 0.017)
        r = lad_row("A_100X", "A|h", "2026-12-27T12:22:22", 143.8513, 0.0093)
        lad, flag = m.ladder_check(r, [s, r])
        self.assertIsNone(flag)
        self.assertAlmostEqual(lad["elasticity"], 0.8367, places=4)

    def test_later_or_other_wave_rung_does_not_dominate(self):
        s = lad_row("A_500X", "A|h", "2026-12-27T12:40:00", 5006.0, 0.0019)      # placed after r
        o = lad_row("B_500X", "B|h", "2026-12-27T12:20:00", 5006.0, 0.0019)      # other wave
        r = lad_row("A_1000X", "A|h", "2026-12-27T12:35:12", 38301.0, 0.0019)
        lad, flag = m.ladder_check(r, [s, o, r])
        self.assertIsNone(flag)
        self.assertIsNone(lad["prev_rung"])

    def test_chord_trim(self):
        legs = [{"t": "L%02d" % i, "s": "no", "a": 0.95} for i in range(40)]
        u = -sum(math.log(l["a"]) for l in legs)
        pv = {"tag": "W_250X", "P": 1 / 300.0, "u": u - 1.0}
        r = {"tag": "W_500X", "P": 1 / 700.0, "u": u, "rung": 500, "stake": 2.5, "legs": legs}
        ct = m.chord_trim(r, pv)
        self.assertTrue(ct["chord"])
        self.assertEqual(ct["prev"], "W_250X")
        self.assertGreater(ct["n_surplus"], 0)
        self.assertGreaterEqual(1 / ct["p_hat_after"], 500 * 1.08 * 0.999999)
        self.assertLessEqual(ct["n_surplus"], 19)          # never trims below the previous rung
        none = m.chord_trim(r, None)
        self.assertFalse(none["chord"])
        self.assertEqual(none["n_surplus"], 0)
        flat = m.chord_trim(dict(r, P=pv["P"]), pv)        # no price change between rungs: nothing to gain
        self.assertEqual(flat["n_surplus"], 0)


class ShadowRow(unittest.TestCase):
    def test_row_shape_and_dollars(self):
        row = m.shadow_ticket_v4(rc_ticket())
        self.assertEqual(row["schema"], "cla304_findings_shadow.v4")
        self.assertTrue(row["shadow_only"])
        self.assertEqual(row["n_legs"], 35)
        self.assertEqual(row["n_games"], 6)
        self.assertTrue(row["rung_named"])
        self.assertTrue(row["rung_valid"])
        self.assertIn("TRIM_AVAILABLE", row["ticket_flags"])
        self.assertEqual(row["trim"]["n_surplus"], 5)
        self.assertAlmostEqual(row["payout_usd"], m.r2(2.5 / row["price"]))
        self.assertAlmostEqual(row["return_per_dollar_at_ask"], m.r4(row["ask_product"] / row["price"]))
        self.assertAlmostEqual(row["return_per_dollar_at_mid"], m.r4(row["mid_product"] / row["price"]))
        self.assertLess(row["return_per_dollar_at_mid"], row["return_per_dollar_at_ask"])
        self.assertEqual(row["cls_counts"], {"spread": 30, "prot_yes": 5})
        self.assertEqual([l["role"] for l in row["legs"]].count("surplus"), 5)
        self.assertTrue(all(l["dabble_action"] == "USE_P_HIT_ONLY" for l in row["legs"]))

    def test_sealed_slate_keeps_outcomes_null(self):
        row = m.shadow_ticket_v4(rc_ticket(day="2026-12-27"))
        self.assertTrue(row["sealed_outcomes"])
        self.assertIsNone(row["result"])
        self.assertIsNone(row["revenue_usd"])
        self.assertTrue(all(l["outcome"] is None for l in row["legs"]))
        self.assertFalse(m.shadow_ticket_v4(rc_ticket(day="2026-12-26"))["sealed_outcomes"])

    def test_ticket_flags(self):
        self.assertIn("PROTECTED_PICKS_OFF", m.shadow_ticket_v4(rc_ticket(pp=False))["ticket_flags"])
        self.assertIn("RUNG_UNREACHABLE", m.shadow_ticket_v4(rc_ticket(target=1000))["ticket_flags"])
        self.assertIn("SHORT_OF_RUNG", m.shadow_ticket_v4(rc_ticket(gross=80.0))["ticket_flags"])
        self.assertIn("RUNG_NOT_NAMED", m.shadow_ticket_v4(rc_ticket(target=98.48))["ticket_flags"])
        self.assertIn("QUOTE_DEAR", m.shadow_ticket_v4(rc_ticket(gross=60.0))["ticket_flags"])

    def test_missing_series_falls_back_to_ticker(self):
        t = rc_ticket()
        for l in t["legs"]:
            l["ser"] = None
        row = m.shadow_ticket_v4(t)
        self.assertEqual(row["cls_counts"], {"spread": 30, "prot_yes": 5})


class ReceiptAdapter(unittest.TestCase):
    REC = {"placed": True, "fill_multiple": 107.5269, "tag": "D27_PROT_A_100X", "slate_date": "2026-12-27",
           "ts_pt": "2026-12-27T12:22:22.871481-08:00", "market_ticker": "KXMVECROSSCATEGORY-S-X",
           "posted_mult": 143.85, "target_multiple": 100, "stake": 2.4863, "contracts": 250.0,
           "protected_picks": True, "under_target": False, "prebet_audit_verdict": "BLOCK", "collection": "C",
           "result": "SHOULD_NEVER_BE_COPIED", "balance_after": 1.0,
           "legs": [{"ticker": "KXNFLRECYDSPROT-26DEC27TENLV-LVTTUCKER1-10", "side": "yes", "side_ask": 0.87,
                     "side_bid": 0.83, "series": "KXNFLRECYDSPROT", "sport": "NFL", "game_key": "26DEC27TENLV",
                     "player": "Tre Tucker", "protected": True, "start_utc": "2026-12-27T21:05:00+00:00",
                     "phase": "pregame", "kind": "prot_prop", "leg_type": "prot_yes_floor", "model_p": 0.9356,
                     "status": "active", "settled": "SHOULD_NEVER_BE_COPIED"}]}

    def test_whitelist_only(self):
        t = m.ticket_from_receipt(self.REC)
        self.assertEqual(t["tag"], "D27_PROT_A_100X")
        self.assertAlmostEqual(t["P"], 1 / 107.5269)
        self.assertNotIn("result", t)
        self.assertNotIn("balance_after", t)
        self.assertEqual(sorted(t["legs"][0]), sorted(dst for _, dst in m.RECEIPT_LEG))
        self.assertNotIn("settled", t["legs"][0])
        self.assertEqual(t["legs"][0]["a"], 0.87)

    def test_unplaced_receipt_is_skipped(self):
        self.assertIsNone(m.ticket_from_receipt(dict(self.REC, placed=None)))
        self.assertIsNone(m.ticket_from_receipt(dict(self.REC, fill_multiple=None)))

    def test_holdout_guard(self):
        for k in ("result", "leg_grades", "revenue", "settlement_value", "missed_legs", "outcome"):
            with self.assertRaises(m.HoldoutError):
                m.ticket_from_receipt(self.REC, extra_fields=(k,))
        with self.assertRaises(m.HoldoutError):
            m.ticket_from_receipt(dict(self.REC, slate_date=None), extra_fields=("result",))
        ok = m.ticket_from_receipt(dict(self.REC, slate_date="2026-12-26"), extra_fields=("result",))
        self.assertIn("result", ok)
        self.assertIn("rfq_id", m.ticket_from_receipt(self.REC, extra_fields=("rfq_id",)))   # not an outcome field

    def test_ticket_id_fallback(self):
        t = m.ticket_from_receipt(dict(self.REC, tag=None, ticket_id="X1"))
        self.assertEqual(t["tag"], "X1")


class Dabble(unittest.TestCase):
    def legs(self, n=16):
        return [{"player": "P%d" % i, "sport": "nba", "p_hit": 0.9} for i in range(n)]

    def test_exactly_sixteen(self):
        self.assertTrue(m.dabble16_check(self.legs())["ok"])
        self.assertIn("NOT_16_LEGS", m.dabble16_check(self.legs(15))["flags"])
        self.assertIn("NOT_16_LEGS", m.dabble16_check(self.legs(17))["flags"])

    def test_duplicate_player_and_sport(self):
        d = self.legs()
        d[1]["player"] = "P0"
        self.assertIn("DUPLICATE_PLAYER", m.dabble16_check(d)["flags"])
        e = self.legs()
        e[3]["sport"] = "epl"
        self.assertIn("NON_CORE_SPORT", m.dabble16_check(e)["flags"])
        self.assertAlmostEqual(m.dabble16_check(self.legs())["p_all_hit_indep"], round(0.9 ** 16, 5))


class ParityWithJqStages(unittest.TestCase):
    """Field-by-field comparison with the stored outputs of the executed jq stages."""

    @unittest.skipUnless(os.path.exists(RC) and os.path.exists(FWD), "rc.jsonl / fwd_shadow.jsonl absent")
    def test_forward_rows_match_s2(self):
        want = list(m.read_jsonl(FWD))
        got = m.forward(RC)
        self.assertEqual(len(got), len(want))
        self.assertEqual(len(want), 28)
        bad = []
        for w, g in zip(want, got):
            self.assertEqual(w["ticket_id"], g["ticket_id"])
            bad += approx(w, g, 1e-9, w["ticket_id"])
        self.assertEqual(bad[:20], [])

    @unittest.skipUnless(os.path.exists(RC) and os.path.exists(CHORD), "rc.jsonl / chord_trim.jsonl absent")
    def test_chord_trim_matches_s8(self):
        want = list(m.read_jsonl(CHORD))
        got = m.chord_trims(RC)
        self.assertEqual(len(got), len(want))
        bad = []
        for w, g in zip(want, got):
            bad += approx(w, g, 1e-9, w["tag"])
        self.assertEqual(bad[:20], [])

    @unittest.skipUnless(os.path.exists(RC) and os.path.exists(WAVES), "rc.jsonl / waves.jsonl absent")
    def test_same_wave_tests_match_s4(self):
        want = list(m.read_jsonl(WAVES))
        got = m.same_wave_tests(list(m.read_jsonl(RC)))
        self.assertEqual([w["wave"] for w in want], [g["wave"] for g in got])
        self.assertEqual(approx(want, got, 1e-9, "waves")[:20], [])

    @unittest.skipUnless(os.path.exists(RC) and os.path.exists(NESTED), "rc.jsonl / nested_fwd.jsonl absent")
    def test_nested_pairs_match_s3(self):
        want = list(m.read_jsonl(NESTED))
        got = m.nested_pairs(list(m.read_jsonl(RC)))
        self.assertEqual(len(want), 8)
        self.assertEqual(approx(want, got, 1e-9, "nested")[:20], [])

    @unittest.skipUnless(os.path.exists(RC) and os.path.exists(RES_S6B), "rc.jsonl / res_s6b.json absent")
    def test_block_summary_matches_s6b(self):
        with open(RES_S6B, "r", encoding="utf-8") as fh:
            want = json.load(fh)
        rows = m.forward(RC)
        self.assertEqual(approx(m.block_summary(rows), want["all28"], 1e-9, "all28"), [])
        d27 = [r for r in rows if r["slate_date"] == "2026-12-27"]
        self.assertEqual(approx(m.block_summary(d27), want["d27"], 1e-9, "d27"), [])
        self.assertAlmostEqual(want["all28"]["mae_curve"], 0.375)
        self.assertAlmostEqual(want["d27"]["mae_curve"], 0.3012)

    @unittest.skipUnless(os.path.exists(OBS) and os.path.exists(RES_S0), "obs.jsonl / res_s0.json absent")
    def test_curve_fit_matches_s0(self):
        with open(RES_S0, "r", encoding="utf-8") as fh:
            want = json.load(fh)
        panel = m.load_panel(OBS)
        self.assertEqual(len(panel), want["rows"])
        self.assertEqual(len(panel), 344)
        for got, ref, frozen in zip(m.fit_curve(panel), want["b_full"], m.B_FROZEN):
            self.assertAlmostEqual(got, ref, places=9)
            self.assertAlmostEqual(ref, frozen, places=12)

    @unittest.skipUnless(os.path.exists(OBS) and os.path.exists(RES_S7), "obs.jsonl / res_s7.json absent")
    def test_ladder_replay_matches_s7(self):
        with open(RES_S7, "r", encoding="utf-8") as fh:
            want = json.load(fh)
        got = m.ladder_replay(OBS)
        self.assertEqual(want["fills"], 193)
        self.assertEqual(want["n_dom"], 3)
        self.assertEqual(approx(want, got, 1e-9, "s7")[:20], [])

    @unittest.skipUnless(os.path.exists(FWD), "fwd_shadow.jsonl absent")
    def test_stored_forward_rows_hold_no_outcome(self):
        for row in m.read_jsonl(FWD):
            self.assertIsNone(row["result"])
            self.assertIsNone(row["revenue_usd"])
            self.assertTrue(all(l["outcome"] is None for l in row["legs"]))
            if row["slate_date"] >= m.HOLDOUT_FROM:
                self.assertTrue(row["sealed_outcomes"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
