"""Unit tests for cla701_gate_v3 (unittest, stdlib only). NEVER EXECUTED in the CLA-701 runner.

Run from anywhere:  python3 -I -m unittest test_cla701_gate_v3  (cwd = this folder)
Parity fixtures were produced by running the saved jq stage bodies inline on fx_paths.jsonl.
"""
import datetime as dt
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla701_gate_v3 as g  # noqa: E402


def _jsonl(name):
    with open(os.path.join(HERE, name)) as f:
        return [json.loads(x) for x in f if x.strip()]


def _close(a, b, tol=1e-12):
    if isinstance(a, float) or isinstance(b, float):
        return a is not None and b is not None and abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_close(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_close(x, y) for x, y in zip(a, b))
    return a == b


def epoch(s):  # true epoch from a Pacific wall-clock string
    return dt.datetime.fromisoformat(s).replace(tzinfo=g.PT).timestamp()


NOW = epoch("2026-12-20T10:00:00")
TIP = epoch("2026-12-20T19:00:00")


def ctx(**kw):
    base = dict(now=NOW, commence_ts=TIP, start_source="odds_api_commence", kalshi_status="active",
                book_last_update=NOW - 60, sharp_age_min=5, status_source="espn_event",
                goalies_confirmed=True, game_exposure_dollars=0.0, stake_dollars=2.50)
    base.update(kw)
    return g.Ctx(**base)


PROT = {"ticker": "KXNBAPTSPROT-26DEC20AAABBB-AAAP1-25", "side": "yes", "sport": "NBA",
        "leg_type": "prot_yes_floor", "protected": True, "game_key": "26DEC20AAABBB",
        "side_ask": 0.97, "side_bid": 0.96, "start_source": "odds_api_commence"}
BOOST = {"ticker": "KXNBATEAMTOTAL-26DEC20AAABBB-AAA134", "side": "no", "sport": "NBA",
         "leg_type": "team_total_no", "game_key": "26DEC20AAABBB", "start_source": "odds_api_commence"}


class ParityTests(unittest.TestCase):
    def test_replay_path_leg_matches_jq(self):
        got = [r for r in (g.replay_path_leg(x) for x in _jsonl("fx_paths.jsonl")) if r is not None]
        exp = _jsonl("fx_st_a_expected.jsonl")
        self.assertEqual(len(got), len(exp))
        for a, b in zip(got, exp):
            self.assertTrue(_close(a, b), (a, b))

    def test_replay_cp_and_select_booster_game_match_jq(self):
        cp = [r for r in (g.replay_cp(x) for x in _jsonl("fx_paths.jsonl")) if r is not None]
        self.assertTrue(_close(cp, _jsonl("fx_st_c_expected.jsonl")))
        got = g.select_booster_game(cp)
        exp = _jsonl("fx_g8_expected.jsonl")
        self.assertTrue(_close(got, exp), (got, exp))

    def test_fixture_semantics(self):
        a = {r["l"]: r for r in _jsonl("fx_st_a_expected.jsonl")}
        p2 = a["KXNBAPTS-26DEC20AAABBB-AAAPLAYER2-15:yes"]
        self.assertTrue(p2["held"] and p2["released"])
        self.assertEqual(g.width_class(p2["fc_a"], p2["fc_a"] - p2["fc_w"]), "gt20c")
        p4 = a["KXNBAAST-26DEC20AAABBB-BBBPLAYER4-4:yes"]
        self.assertFalse(p4["elig_08p"])  # eligible only before 08:00 PT
        g9 = [r for r in _jsonl("fx_g8_expected.jsonl") if r["g"] == "G9"][0]
        self.assertEqual(g9["lock"]["k"], 160)  # incumbent at T-3h
        self.assertEqual(g9["hy"]["k"], 155)  # challenger exactly 1c better -> switch


class WidthAndWindow(unittest.TestCase):
    def test_width_class_boundaries(self):
        self.assertEqual(g.width_class(0.97, 0.93), "le4c")
        self.assertEqual(g.width_class(0.97, 0.92), "5_7c")
        self.assertEqual(g.width_class(0.97, 0.90), "5_7c")
        self.assertEqual(g.width_class(0.97, 0.89), "8_20c")
        self.assertEqual(g.width_class(0.97, 0.77), "8_20c")
        self.assertEqual(g.width_class(0.97, 0.76), "gt20c")
        self.assertEqual(g.width_class(0.97, None), "one_sided")
        self.assertEqual(g.width_class(0.97, 0), "one_sided")

    def test_anchor_window_epoch_convention(self):
        t = int(dt.datetime(2026, 12, 20, 7, 59, tzinfo=dt.timezone.utc).timestamp())  # PT-as-UTC
        self.assertEqual(g.anchor_window(t, "2026-12-20"), "b_gd_lt08")
        self.assertEqual(g.anchor_window(t + 60, "2026-12-20"), "c_08_12")
        self.assertEqual(g.anchor_window(t, "2026-12-21"), "a_prior")


class G8Tests(unittest.TestCase):
    def sib(self, k, a, b):
        return {"ticker": f"KXNBATEAMTOTAL-26DEC20AAABBB-AAA{k}", "side": "no", "ask": a, "bid": b}

    def test_hysteresis_exactly_one_cent_switches(self):
        inc = self.sib(131, 0.95, 0.94)  # mid 0.945
        ch = self.sib(134, 0.96, 0.95)  # mid 0.955
        r = g.choose_booster([inc, ch], "KXNBATEAMTOTAL-26DEC20AAABBB-AAA131:no", "hyst1c")
        self.assertEqual(r["chosen"], "KXNBATEAMTOTAL-26DEC20AAABBB-AAA134:no")
        self.assertEqual(r["switch_halfcents"], 2)
        self.assertIn("F_DEDUPE_SWITCH", r["flag"])

    def test_hysteresis_half_cent_keeps(self):
        inc = self.sib(131, 0.95, 0.94)  # 0.945
        ch = self.sib(134, 0.96, 0.94)  # 0.950
        r = g.choose_booster([inc, ch], "KXNBATEAMTOTAL-26DEC20AAABBB-AAA131:no", "hyst1c")
        self.assertEqual(r["chosen"], "KXNBATEAMTOTAL-26DEC20AAABBB-AAA131:no")
        self.assertFalse(r["switch"])

    def test_ineligible_rungs_excluded(self):
        r = g.choose_booster([self.sib(140, 0.99, 0.98), self.sib(120, 0.90, 0.80)], None, "maxmid")
        self.assertIsNone(r["chosen"])

    def test_forced_switch_keeps_dmid(self):
        r = g.choose_booster([self.sib(134, 0.96, 0.95)], {"key": "GONE:no", "mid": 0.93}, "hyst1c")
        self.assertTrue(r["switch"])
        self.assertEqual(r["switch_halfcents"], 5)


class GateTests(unittest.TestCase):
    def test_clean_anchor_passes_and_p_leg_is_submit_mid(self):
        r = g.gate_leg_v3(PROT, g.Quote(0.98, 0.96, NOW - 5), ctx())
        self.assertEqual(r["verdict"], "ANCHOR", r)
        self.assertAlmostEqual(r["p_leg"], 0.97)
        self.assertEqual(r["p_leg"], r["mid"])

    def test_prot_below_96_blocks_even_fresh(self):
        r = g.gate_leg_v3(PROT, g.Quote(0.95, 0.94, NOW - 1), ctx())
        self.assertEqual(r["verdict"], "BLOCK")
        self.assertIn("B_PROT_LT96", r["block"])

    def test_pool_ask_ignored_submit_ask_rules(self):  # D1
        leg = dict(PROT, side_ask=0.97, side_bid=0.96)
        r = g.gate_leg_v3(leg, g.Quote(0.95, 0.94, NOW - 1), ctx())
        self.assertIn("B_PROT_LT96", r["block"])

    def test_ncaab_always_blocks(self):
        leg = dict(BOOST, sport="NCAAB", ticker="KXNCAAMBTOTAL-26DEC20CCCDDD-150")
        r = g.gate_leg_v3(leg, g.Quote(0.95, 0.94, NOW - 1), ctx())
        self.assertEqual(r["verdict"], "BLOCK")
        self.assertIn("B_NCAAB", r["block"])

    def test_no_espn_source_holds_booster(self):  # D6
        r = g.gate_leg_v3(BOOST, g.Quote(0.95, 0.94, NOW - 1), ctx(status_source=None))
        self.assertEqual(r["verdict"], "HOLD")
        self.assertIn("H_NO_STATUS_SOURCE", r["hold"])

    def test_no_book_stamp_holds(self):
        r = g.gate_leg_v3(BOOST, g.Quote(0.95, 0.94, NOW - 1), ctx(book_last_update=None))
        self.assertEqual(r["verdict"], "HOLD")
        self.assertIn("H_NO_BOOK_STAMP", r["hold"])
        self.assertIn("F_CACHE_FRESH_PROXY", r["flag"])

    def test_clean_booster(self):
        r = g.gate_leg_v3(BOOST, g.Quote(0.95, 0.94, NOW - 1), ctx())
        self.assertEqual(r["verdict"], "BOOSTER", r)

    def test_too_early_for_anchor(self):
        early = epoch("2026-12-20T07:30:00")
        r = g.gate_leg_v3(PROT, g.Quote(0.98, 0.96, early - 5), ctx(now=early, book_last_update=early))
        self.assertIn("H_TOO_EARLY_FOR_ANCHOR", r["hold"])

    def test_wide_ask_trap_flag_and_hold(self):
        r = g.gate_leg_v3(PROT, g.Quote(0.97, 0.70, NOW - 1), ctx())
        self.assertIn("F_WIDE_ASK_TRAP", r["flag"])
        self.assertIn("H_WIDE_GT4C", r["hold"])

    def test_no_start_fails_closed(self):  # D5
        leg = dict(BOOST, start_source=None)
        r = g.gate_leg_v3(leg, g.Quote(0.95, 0.94, NOW - 1), ctx(commence_ts=None, start_source=None))
        self.assertIn("H_NO_START", r["hold"])

    def test_started_blocks(self):
        r = g.gate_leg_v3(BOOST, g.Quote(0.95, 0.94, NOW - 1), ctx(commence_ts=NOW - 60))
        self.assertIn("B_STARTED", r["block"])

    def test_unit_cap_includes_stake(self):  # D4
        r = g.gate_leg_v3(BOOST, g.Quote(0.95, 0.94, NOW - 1), ctx(game_exposure_dollars=9.00, stake_dollars=2.50))
        self.assertIn("B_GAME_CAP_SWITCH_PLAYER", r["block"])

    def test_verdict_v1_parity_examples(self):
        self.assertEqual(g.verdict_v1({"lt": "prot_yes_floor", "sp": "NBA", "a": 0.97, "bi": 0.96, "w": 0.01,
                                       "ph": "pregame", "lead": 300, "pr": True})["v"], "ANCHOR")
        self.assertEqual(g.verdict_v1({"lt": "team_total_no", "sp": "NHL", "a": 0.93, "bi": 0.92, "w": None,
                                       "ph": "pregame", "lead": 300})["v"], "HOLD")
        self.assertEqual(g.verdict_v1({"lt": "spread_no", "sp": "NFL", "a": 0.93, "bi": 0.92, "w": 0.01,
                                       "ph": "pregame", "lead": 300})["v"], "SHADOW")


class WaveAndHold(unittest.TestCase):
    def test_wave_lock_prevents_split_exposure(self):
        wl = g.WaveLock()
        wl.lock_wave("W1", {"26DEC20AAABBB": "AAA131:no"})
        self.assertEqual(wl.propose("W1", "26DEC20AAABBB", "AAA131:no", 2.50), (True, "OK"))
        wl.lock_wave("W2", {"26DEC20AAABBB": "AAA134:no"})  # later build prefers a sibling
        self.assertEqual(wl.propose("W2", "26DEC20AAABBB", "AAA134:no", 2.50), (False, "R_LOCKED_OTHER_RUNG"))
        self.assertEqual(wl.propose("W2", "26DEC20AAABBB", "AAA131:no", 2.50), (True, "OK"))
        self.assertAlmostEqual(wl.total_by_game["26DEC20AAABBB"], 5.00)

    def test_wave_cap_ten_dollars(self):
        wl = g.WaveLock()
        for _ in range(4):
            wl.propose("W1", "G", "X:no", 2.50)
        self.assertEqual(wl.propose("W1", "G", "X:no", 2.50), (False, "R_GAME_CAP_SWITCH_GAME"))

    def test_hold_tracker_first_hold_and_release(self):
        h = g.HoldTracker()
        self.assertEqual(h.observe("k", 0, "HOLD", 0.94), "held")
        self.assertEqual(h.observe("k", 600, "HOLD", 0.94), "held")
        self.assertEqual(h.observe("k", 1200, "ANCHOR", 0.955), "released")
        s = h.state("k")
        self.assertEqual(s["hold_wait_min"], 20)
        self.assertAlmostEqual(s["release_dmid"], 0.015)
        self.assertEqual(h.observe("k", 1800, "HOLD", 0.94), "released")  # no second pair


class DabbleTests(unittest.TestCase):
    def leg(self, i):
        return {"ticker": f"T{i}", "side": "yes", "sport": "NBA", "book_last_update": NOW - 60,
                "book_dec_side": 1.25, "book_dec_other": 4.0}

    def test_fifteen_leg_slip_rejected(self):
        self.assertEqual(g.dabble_slip_ok([self.leg(i) for i in range(15)], NOW), (False, "R_NOT_16_LEGS"))

    def test_sixteen_leg_slip_ok(self):
        self.assertEqual(g.dabble_slip_ok([self.leg(i) for i in range(16)], NOW), (True, "OK"))

    def test_stale_book_rejected(self):
        leg = dict(self.leg(0), book_last_update=NOW - 1000)
        self.assertEqual(g.dabble_leg_ok(leg, NOW)[2], "R_BOOK_STALE")

    def test_power_devig_sums_to_one(self):
        p = g.power_devig(1.25, 4.0)
        q = g.power_devig(4.0, 1.25)
        self.assertAlmostEqual(p + q, 1.0, places=9)


class ShadowRow(unittest.TestCase):
    def test_schema_fields(self):
        c = ctx()
        q = g.Quote(0.98, 0.96, NOW - 5)
        r = g.gate_leg_v3(PROT, q, c)
        row = g.shadow_row_v3(PROT, q, c, r, build_id="b1", wave_id="W1")
        self.assertEqual(list(row), g.SHADOW_FIELDS)
        self.assertEqual(row["schema"], "cla701.booster_engine.live.v3")
        self.assertEqual(row["p_leg"], row["mid"])
        self.assertIsNone(row["outcome"])


if __name__ == "__main__":
    unittest.main()
