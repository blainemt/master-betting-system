#!/usr/bin/env python3
"""Unit tests for the CLA-275 source-status prototype.
Run: python3 -m pytest -q -p no:cacheprovider test_source_status.py"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import source_status as ss  # noqa: E402

TIP = "2026-12-26T19:00:00-08:00"
T = "2026-12-26T17:45:00-08:00"
REB_NO = "KXNBAREB-26DEC26AAABBB-AAAPLAYER1-10"
REB_PROT = "KXNBAREBPROT-26DEC26AAABBB-AAAPLAYER1-4"


def raw(t, a, b, cp=0.93, mg="2026-12-26T15:00:00-08:00", inj="Not listed"):
    return {"logged_at": t, "tip": TIP, "ask": a, "bid": b, "cal_p": cp, "model_p": cp,
            "model_generated": mg, "injury": inj}


RUNS = [ss.ep("2026-12-26T16:00:00-08:00"), ss.ep("2026-12-26T17:00:00-08:00"), ss.ep("2026-12-26T17:30:00-08:00")]
ROWS = [raw("2026-12-26T15:30:00-08:00", 0.93, 0.91), raw("2026-12-26T16:00:00-08:00", 0.92, 0.90)]


class LegStatus(unittest.TestCase):
    def test_unchanged_but_watched_is_allow(self):
        r = ss.leg_status(REB_NO, "no", T, ROWS, RUNS)
        self.assertEqual((r["gate"], r["status"], r["flags"], r["telemetry"]), ("ALLOW", "GREEN", [], []))
        self.assertEqual((r["quote_change_age_min"], r["look_age_min"]), (105.0, 15.0))
        self.assertEqual((r["last_change_kind"], r["p_use"], r["p_use_basis"]), ("px_dn", 0.91, "mid"))
        self.assertEqual((r["builder_hint"], r["audit_check"]), ("ok", "PASS"))
        self.assertEqual((r["actions"]["kalshi_parlay"], r["actions"]["dabble16"]), ("KEEP", "KEEP"))
        self.assertEqual((r["action"], r["stake_usd"]), ("none", 0.0))

    def test_telemetry_never_changes_gate_or_audit(self):
        # price fell 10 minutes ago, model stamp 9 h old, quote 5c wide
        rows = [raw("2026-12-26T15:30:00-08:00", 0.95, 0.93), raw("2026-12-26T17:35:00-08:00", 0.93, 0.88, mg="2026-12-26T08:00:00-08:00")]
        r = ss.leg_status(REB_NO, "no", T, rows, RUNS)
        self.assertEqual(r["telemetry"], ["QUOTE_WIDE_5C", "QUOTE_SETTLING", "MODEL_STALE_6H"])
        self.assertEqual((r["gate"], r["status"], r["flags"], r["audit_check"], r["builder_hint"]), ("ALLOW", "GREEN", [], "PASS", "ok"))
        self.assertEqual(r["p_use"], 0.905)

    def test_true_look_gap_is_requote(self):
        r = ss.leg_status(REB_NO, "no", T, ROWS, RUNS[:1])
        self.assertIn("LOOK_STALE_90M", r["flags"])
        self.assertEqual((r["gate"], r["status"], r["p_use"], r["builder_hint"]), ("REQUOTE", "AMBER", None, "unverified"))
        self.assertEqual(r["actions"]["kalshi_parlay"], "REFRESH_QUOTE")
        self.assertEqual((r["audit_checks"]["source_look"], r["audit_check"]), ("FLAG", "FLAG"))

    def test_started_without_live_p_is_block(self):
        runs = RUNS + [ss.ep("2026-12-26T19:00:00-08:00")]
        for t, phase in (("2026-12-26T19:00:00-08:00", "tipping"), ("2026-12-26T19:05:00-08:00", "tipping"), ("2026-12-26T19:40:00-08:00", "live")):
            r = ss.leg_status(REB_NO, "no", t, ROWS, runs)
            self.assertEqual((r["phase"], r["gate"], r["status"]), (phase, "BLOCK", "RED"))
            self.assertEqual((r["audit_checks"]["source_phase"], r["audit_check"], r["builder_hint"]), ("BLOCK", "BLOCK", "exclude"))
            self.assertEqual(r["actions"]["dabble16"], "SWAP_PLAYER")
            self.assertIsNone(r["p_use"])
        self.assertEqual(ss.leg_status(REB_NO, "no", "2026-12-26T18:59:00-08:00", ROWS, runs)["phase"], "pre")

    def test_started_with_live_p_is_not_blocked(self):
        runs = RUNS + [ss.ep("2026-12-26T19:30:00-08:00")]
        r = ss.leg_status(REB_NO, "no", "2026-12-26T19:40:00-08:00", ROWS, runs, live_p=0.97)
        self.assertNotIn("PHASE_STARTED_NO_LIVE_P", r["flags"])
        self.assertEqual((r["gate"], r["p_use"], r["p_use_basis"]), ("ALLOW", 0.97, "live_p"))

    def test_future_rows_are_ignored(self):
        late = ROWS + [raw("2026-12-26T18:30:00-08:00", 0.80, 0.78, inj="Out")]
        r = ss.leg_status(REB_NO, "no", T, late, RUNS)
        self.assertEqual((r["trk_ask"], r["trk_bid"], r["inj_label"]), (0.92, 0.90, "Not listed"))

    def test_empty_book_blocks_and_never_tightens(self):
        for bid in (None, 0, 0.05, 0.29):
            r = ss.leg_status(REB_NO, "no", T, [raw("2026-12-26T17:20:00-08:00", 0.93, bid)], RUNS)
            self.assertIn("EMPTY_BOOK", r["flags"], bid)
            self.assertEqual((r["gate"], r["actions"]["kalshi_parlay"], r["builder_hint"]), ("BLOCK", "DROP_SWAP_PLAYER", "exclude"))
            self.assertEqual(r["swap_rule"], "different_player_never_tighter_rung")
            self.assertEqual(r["audit_checks"]["source_book"], "BLOCK")
            self.assertIsNone(r["p_use"])
        # a wide quote with a real bid is telemetry, not a block
        r = ss.leg_status(REB_NO, "no", T, [raw("2026-12-26T17:20:00-08:00", 0.93, 0.85)], RUNS)
        self.assertEqual((r["gate"], r["telemetry"], r["p_use"], r["audit_check"]), ("ALLOW", ["QUOTE_WIDE_5C", "QUOTE_SETTLING"], 0.89, "PASS"))
        # a cheap two-sided quote is not an empty book
        r = ss.leg_status(REB_NO, "no", T, [raw("2026-12-26T17:20:00-08:00", 0.31, 0.27)], RUNS)
        self.assertNotIn("EMPTY_BOOK", r["flags"])

    def test_listed_player_is_void_risk_swap(self):
        r = ss.leg_status(REB_NO, "no", T, [raw("2026-12-26T17:20:00-08:00", 0.93, 0.91, inj="Day-To-Day")], RUNS)
        self.assertEqual((r["gate"], r["void_risk"], r["status"], r["flags"]), ("ALLOW", "elevated", "AMBER", ["VOID_RISK_INJ"]))
        self.assertEqual((r["builder_hint"], r["audit_check"]), ("swap_player", "FLAG"))
        self.assertEqual((r["actions"]["dabble16"], r["actions"]["kalshi_parlay"]), ("SWAP_PLAYER", "PREFER_OTHER_PLAYER"))
        self.assertEqual((r["void_p"], r["void_p_basis"], r["inj_label_src"]), (0.2756, "label_table", "leg_row"))
        self.assertEqual(r["p_use"], 0.92)   # a listed player who plays hits at or above the mid: no probability haircut
        q = ss.leg_status(REB_NO, "no", T, [raw("2026-12-26T17:20:00-08:00", 0.93, 0.91, inj="Questionable")], RUNS)
        self.assertEqual(q["void_p"], 0.0785)
        o = ss.leg_status(REB_NO, "no", T, [raw("2026-12-26T17:20:00-08:00", 0.93, 0.91, inj="Doubtful")], RUNS)
        self.assertEqual((o["void_p"], o["void_p_basis"]), (0.2756, "label_table_default_listed"))

    def test_player_rollup_label_overrides_old_leg_label(self):
        # leg A last changed at 15:30 while the player was unlisted; leg B changed at 17:20 with a new label
        a = "KXNBAREB-26DEC26AAABBB-AAAPLAYER1-10:no"
        b = "KXNBAPTS-26DEC26AAABBB-AAAPLAYER1-30:no"
        c = "KXNBAPTS-26DEC26AAABBB-AAAPLAYER2-30:no"
        by = {a: [raw("2026-12-26T15:30:00-08:00", 0.93, 0.91)],
              b: [raw("2026-12-26T17:20:00-08:00", 0.90, 0.88, inj="Day-To-Day"), raw("2026-12-26T18:30:00-08:00", 0.9, 0.88, inj="Out")],
              c: [raw("2026-12-26T17:20:00-08:00", 0.90, 0.88)]}
        lab = ss.player_labels(by, T)
        self.assertEqual(lab["26DEC26AAABBB-AAAPLAYER1"]["label"], "Day-To-Day")
        self.assertEqual(lab["26DEC26AAABBB-AAAPLAYER2"]["label"], "Not listed")
        own = ss.leg_status(REB_NO, "no", T, by[a], RUNS)
        rolled = ss.leg_status(REB_NO, "no", T, by[a], RUNS, player_label=lab[ss.player_key(REB_NO)])
        self.assertEqual((own["void_risk"], rolled["void_risk"], rolled["inj_label_src"]), ("low", "elevated", "player_rollup"))
        self.assertEqual(rolled["inj_label_age_min"], 25.0)

    def test_prot_leg_uses_twin_quote_but_not_twin_probability(self):
        r = ss.leg_status(REB_PROT, "yes", T, [raw("2026-12-26T17:20:00-08:00", 0.95, 0.93)], RUNS)
        self.assertTrue(r["prot"] and r["prot_required"])
        self.assertEqual(r["twin_leg"], "KXNBAREB-26DEC26AAABBB-AAAPLAYER1-4:yes")
        self.assertEqual((r["gate"], r["p_use"], r["p_use_basis"], r["p_ref"]), ("ALLOW", None, "prot_needs_own_ask", 0.94))
        self.assertEqual((r["cls"], r["player_key"]), ("floor", "26DEC26AAABBB-AAAPLAYER1"))

    def test_scope_is_core_six(self):
        self.assertIsNone(ss.leg_status("KXEPLGAME-26DEC26AAABBB-AAA", "yes", T, ROWS, RUNS, sport="soccer"))
        self.assertIsNone(ss.leg_status("KXATPMATCH-26DEC26AAABBB-AAA", "yes", T, ROWS, RUNS))
        self.assertIsNone(ss.leg_status("KXUFCFIGHT-26DEC26AAABBB-AAA", "yes", T, ROWS, RUNS, sport="ufc"))
        r = ss.leg_status("KXNCAAMBSPREAD-26DEC26AAABBB-AAA9", "no", T, ROWS, RUNS, sport="cbb")
        self.assertEqual((r["sport"], r["cls"], r["unit"], r["player_key"]), ("ncaab", "spr", "26DEC26AAABBB", None))
        self.assertEqual(ss.sport_of("KXNFLRSHYDS-26DEC27AAABBB-AAAPLAYER1-60"), "nfl")
        self.assertEqual(ss.sport_of("KXNCAAFTOTAL-26DEC27AAABBB-55"), "ncaaf")
        self.assertEqual(ss.sport_of("KXMLBKS-27APR01AAABBB-AAAPLAYER1-6"), "mlb")

    def test_no_tracker_quote_is_no_coverage_not_a_veto(self):
        r = ss.leg_status("KXNFLRSHYDS-26DEC27AAABBB-AAAPLAYER9-60", "no", T, [], [])
        self.assertEqual((r["gate"], r["phase"], r["status"], r["builder_hint"], r["audit_check"]), ("NO_COVERAGE", "unknown", "GREY", "unverified", "UNVERIFIED"))
        self.assertEqual(r["actions"]["kalshi_parlay"], "USE_OWN_QUOTE")
        self.assertEqual(r["void_p"], None)
        # with a start time supplied by the caller the phase check still runs
        r = ss.leg_status("KXNFLRSHYDS-26DEC27AAABBB-AAAPLAYER9-60", "no", "2026-12-26T19:40:00-08:00", [], [], tip=TIP)
        self.assertEqual((r["gate"], r["phase"], r["audit_check"]), ("BLOCK", "live", "BLOCK"))

    def test_slim_and_raw_rows_agree(self):
        slim = [{"t": ss.ep(x["logged_at"]), "mg": ss.ep(x["model_generated"]), "a": x["ask"], "b": x["bid"],
                 "cp": x["cal_p"], "mp": x["model_p"], "inj": x["injury"], "tip": ss.ep(TIP)} for x in ROWS]
        self.assertEqual(ss.leg_status(REB_NO, "no", T, ROWS, RUNS), ss.leg_status(REB_NO, "no", T, slim, RUNS))


def legs(n, bad=None, prot_yes=None):
    out = []
    for i in range(n):
        tk, side = "KXNBAREB-26DEC26AAABBB-AAAPLAYER%d-10" % i, "no"
        if prot_yes is not None and i == 0:
            tk, side = ("KXNBAREBPROT" if prot_yes else "KXNBAREB") + "-26DEC26AAABBB-AAAPLAYER0-4", "yes"
        inj = "Questionable" if bad == i else "Not listed"
        out.append(ss.leg_status(tk, side, T, [raw("2026-12-26T17:20:00-08:00", 0.93, 0.91, inj=inj)], RUNS))
    return out


class Tickets(unittest.TestCase):
    def test_dabble_exactly_16_and_ready(self):
        v = ss.ticket_verdict(legs(16), "dabble", ticket="D1", stake_usd=5)
        self.assertEqual((v["audit_check"], v["rule_flags"], v["stake_usd"]), ("PASS", [], 5.0))
        s = v["slip"]
        self.assertTrue(s["exactly_16"] and s["ready"])
        self.assertEqual((s["n_scored"], s["expected_hits_on_scored"]), (16, 14.72))
        self.assertAlmostEqual(s["p_all_legs_stand"], (1 - 0.0099) ** 16, places=4)

    def test_dabble_15_or_17_is_blocked(self):
        for n in (15, 17):
            v = ss.ticket_verdict(legs(n), "dabble")
            self.assertEqual((v["rule_flags"], v["audit_check"], v["slip"]["ready"]), (["DABBLE_NOT_16"], "BLOCK", False))

    def test_listed_leg_forces_player_swap(self):
        v = ss.ticket_verdict(legs(16, bad=3), "dabble")
        self.assertEqual((v["audit_check"], v["n_swap_player"]), ("FLAG", 1))
        self.assertFalse(v["slip"]["ready"])
        self.assertEqual(v["slip"]["swap_player"], ["KXNBAREB-26DEC26AAABBB-AAAPLAYER3-10:no"])
        self.assertAlmostEqual(v["slip"]["p_all_legs_stand"], (1 - 0.0099) ** 15 * (1 - 0.0785), places=4)

    def test_kalshi_yes_prop_must_be_prot(self):
        self.assertEqual(ss.ticket_verdict(legs(6, prot_yes=True), "kalshi")["rule_flags"], [])
        v = ss.ticket_verdict(legs(6, prot_yes=False), "kalshi", stake_usd=4.99)
        self.assertEqual((v["rule_flags"], v["audit_check"], v["stake_usd"]), (["YES_PROP_NOT_PROT"], "BLOCK", 4.99))

    def test_one_started_leg_blocks_the_ticket(self):
        ls = legs(5)
        ls.append(ss.leg_status(REB_NO, "no", "2026-12-26T19:40:00-08:00", ROWS, RUNS + [ss.ep("2026-12-26T19:30:00-08:00")]))
        v = ss.ticket_verdict(ls, "kalshi")
        self.assertEqual((v["audit_check"], v["n_block"], v["block_legs"]), ("BLOCK", 1, [REB_NO + ":no"]))

    def test_postmortem_classes(self):
        ok = legs(1)[0]
        blocked = ss.leg_status(REB_NO, "no", T, [raw("2026-12-26T17:20:00-08:00", 0.93, 0.05)], RUNS)
        listed = legs(1, bad=0)[0]
        self.assertEqual(ss.grade(ok, 1)["postmortem"], "hit")
        self.assertEqual(ss.grade(ok, 0)["postmortem"], "miss_on_allowed_leg")
        self.assertEqual(ss.grade(blocked, 0)["postmortem"], "miss_on_blocked_leg")
        self.assertEqual(ss.grade(listed, None, void=True)["postmortem"], "void_listed_player")
        self.assertEqual(ss.grade(ok, None, void=True)["postmortem"], "void_unflagged")
        self.assertEqual(ss.grade(ok)["postmortem"], "ungraded")


class Feeds(unittest.TestCase):
    def test_feed_status_and_rollup(self):
        with tempfile.TemporaryDirectory() as d:
            pred, snap = os.path.join(d, "pred"), os.path.join(d, "snap")
            os.makedirs(pred); os.makedirs(os.path.join(snap, "2026-12-26"))
            json.dump({"date": "2026-12-26", "generated": "2026-12-26T22:00:00+00:00", "players": []}, open(os.path.join(pred, "nba_2026-12-26.json"), "w"))
            json.dump({"date": "2026-12-26", "generated": "2026-12-27T03:30:00+00:00", "players": []}, open(os.path.join(pred, "nba_2026-12-26_1930.json"), "w"))
            for name in ("nba_inj_1700PT.json", "nba_inj_1900PT.json", "nba_sb_173000PT.json"):
                open(os.path.join(snap, "2026-12-26", name), "w").write("{}")
            rows = ss.feed_status(T, "2026-12-26", {"nba": RUNS}, pred, snap, sports=("nba", "nhl"))
            by = {(r["feed"], r["sport"]): r for r in rows}
            self.assertEqual((by[("tracker_logger", "nba")]["status"], by[("tracker_logger", "nba")]["age_min"]), ("PASS", 15.0))
            self.assertEqual(by[("tracker_logger", "nhl")]["status"], "UNVERIFIED")
            # the 19:30 forecast and the 19:00 injury file are later than the decision time and must not be used
            self.assertEqual(by[("model_forecast", "nba")]["stamp_utc"], "2026-12-26T22:00:00Z")
            self.assertEqual(by[("model_forecast", "nba")]["status"], "PASS")
            self.assertEqual(by[("injury_snapshot", "nba")]["age_min"], 45.0)
            self.assertEqual(by[("scoreboard_snapshot", "nba")]["age_min"], 15.0)
            self.assertEqual(ss.feed_rollup(rows), {"nba": "PASS", "nhl": "UNVERIFIED"})


class Scout(unittest.TestCase):
    def test_classify(self):
        self.assertEqual([ss.classify_fetch(x) for x in (200, 403, 429, "TimeoutError", "skipped_after_blocks")],
                         ["ok", "blocked", "throttled", "timeout", "skipped"])

    def test_parse_discovery_folder(self):
        with tempfile.TemporaryDirectory() as d:
            json.dump({"statuses": {"reddit:r/Kalshi": 403, "hn": 200, "arxiv": "TimeoutError"}}, open(os.path.join(d, "2026-12-24_prefetch.json"), "w"))
            open(os.path.join(d, "2026-12-24_discovery.md"), "w").write(
                "# x\n\n## Source status this run\n- Reddit (r/Kalshi top.json): returned an HTML placeholder, not JSON.\n"
                "- Hacker News Algolia search: 0 hits both queries.\n- arXiv export API: one timeout and one 429 rate limit. Used the abs page for 2607.14430 directly.\n"
                "- Pages used: 4 webfetch calls succeeded.\n\n## Not found\n- nothing\n")
            rows = ss.scout_rows(d)
            self.assertEqual(len(rows), 7)
            roll = ss.scout_rollup(rows)
            self.assertEqual(roll["reddit"]["advice"], "stop_spending_fetch_budget")
            self.assertEqual(roll["arxiv"]["advice"], "keep")
            self.assertEqual(roll["hn"]["usable"], 1)
            self.assertNotIn("budget", roll)


if __name__ == "__main__":
    unittest.main()
