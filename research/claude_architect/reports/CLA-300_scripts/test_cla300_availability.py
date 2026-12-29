#!/usr/bin/env python3
"""Parity and rule tests for cla300_availability.py. NOT EXECUTED in the research runner.

The expected files under tests/ were produced by running the saved jq stages
(stage_l1b_label.jq, stage_l2_asof_avail.jq, stage_b4_overlay.jq, stage_f_swap.jq,
stage_c4_player_board.jq, stage_d4_ticket.jq) inline on the hand-built inputs.

Run:  python3 -m unittest test_cla300_availability.py   (from this folder)
"""
import json
import os
import unittest

import cla300_availability as m

T = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")


def load(name):
    with open(os.path.join(T, name), encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


class Parity(unittest.TestCase):
    maxDiff = None

    def test_l1b_tier_cases(self):
        got = [m.label_row(r) for r in load("fixture_tier_cases.jsonl")]
        self.assertEqual(got, load("fixture_expected_tiers.jsonl"))

    def test_l1b_labels(self):
        got = m.label_rows(load("fixture_label_raw.jsonl"))
        self.assertEqual(got, load("fixture_labels.jsonl"))

    def test_l2_asof_avail(self):
        got = m.asof_avail(load("fixture_labels.jsonl"), load("fixture_v3_rows.jsonl"))
        self.assertEqual(got, load("fixture_expected_l2.jsonl"))

    def test_b4_overlay(self):
        got = [m.overlay_v4(r) for r in load("fixture_expected_l2.jsonl")]
        self.assertEqual(got, load("fixture_expected_v4.jsonl"))

    def test_f_swap_plan(self):
        cands = [r for r in load("fixture_expected_v4.jsonl") if r.get("ticket") is None]
        self.assertEqual(cands, load("fixture_v4_candidates.jsonl"))
        self.assertEqual(m.swap_plan(cands), load("fixture_expected_swaps.jsonl"))

    def test_c4_player_board(self):
        got = m.player_board(load("fixture_v4_candidates.jsonl"))
        self.assertEqual(got, load("fixture_expected_board.jsonl"))

    def test_d4_ticket_rollup(self):
        got = m.ticket_rollup(load("fixture_expected_v4.jsonl"))
        self.assertEqual(got, load("fixture_expected_tickets.jsonl"))


class TierRules(unittest.TestCase):
    def test_tiers(self):
        t = m.tier_from_note
        self.assertEqual(t("Suspension", "anything"), "OUT")
        self.assertEqual(t("Day-To-Day", "X (calf) has been ruled out for Wednesday's game."), "OUT")
        self.assertEqual(t("Day-To-Day", "X (calf) won’t play Wednesday."), "OUT")
        self.assertEqual(t("Day-To-Day", "X is unavailable for Tuesday's game."), "OUT")
        self.assertEqual(t("Day-To-Day", "X is not expected to play Saturday."), "OUT")
        self.assertEqual(t("Day-To-Day", "X is doubtful for Friday's game."), "DOUBTFUL")
        self.assertEqual(t("Day-To-Day", "X is questionable for Friday's game."), "QUESTIONABLE")
        self.assertEqual(t("Day-To-Day", "X will be a game-time decision."), "QUESTIONABLE")
        self.assertEqual(t("Day-To-Day", "X is listed as probable."), "PROBABLE")
        self.assertEqual(t("Day-To-Day", "X is listed as available."), "PROBABLE")
        self.assertEqual(t("Out", "X is listed as questionable for Monday's game."), "QUESTIONABLE")
        self.assertEqual(t("Out", "X was diagnosed with a calf strain."), "OUT")
        self.assertEqual(t("Day-To-Day", "X supplied six points across 31 minutes."), "DTD_OTHER")
        self.assertEqual(t("Day-To-Day", "X won't return to Friday's game."), "DTD_OTHER")
        self.assertEqual(t("Day-To-Day", ""), "DTD_OTHER")
        self.assertEqual(t("Out", None), "OUT")

    def test_name_key(self):
        self.assertEqual(m.name_key("Jabari Smith Jr."), "JSMITH")
        self.assertEqual(m.name_key("Karl-Anthony Gilgeous-Alexander III"), "KGILGEOUSALEXANDER")
        self.assertEqual(m.name_key("Kel'el Ware"), "KWARE")
        self.assertEqual(m.name_key(" "), "")


class OverlayRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v4 = {r["case"]: r for r in load("fixture_expected_v4.jsonl") if not r["case"].startswith("dab1")}
        cls.py = {r["case"]: m.overlay_v4(r) for r in load("fixture_expected_l2.jsonl")
                  if not r["case"].startswith("dab1")}

    def chk(self, case, **want):
        for k, v in want.items():
            self.assertEqual(self.py[case][k], v, "%s.%s" % (case, k))
            self.assertEqual(self.v4[case][k], v, "fixture %s.%s" % (case, k))

    def test_cells(self):
        self.chk("out_fresh_trk_not_listed", void_cell="OUT", swap_priority="must", void_p=0.4416,
                 flags=["VOID_RISK_OUT"], status="AMBER", audit_check="FLAG", builder_hint="swap_player")
        self.chk("out_old_note", void_cell="OUT_OLD", swap_priority="should", void_p=0.276)
        self.chk("doubtful_capped_candidate_skipped", avail_tier="DOUBTFUL", void_cell="OUT")
        self.chk("questionable_fresh_level2", void_cell="QUESTIONABLE_FRESH", swap_priority="should", void_p=0.2364)
        self.chk("questionable_old_clears_tracker_flag", void_cell="QUESTIONABLE_OLD", swap_priority="none",
                 flags=[], status="GREEN", audit_check="PASS", builder_hint="ok")
        self.chk("probable_candidate_pts", void_cell="PROBABLE", swap_priority="none", void_p=0.0176)
        self.chk("dtd_other_level2_ceil", void_cell="DTD_OTHER", swap_priority="should")
        self.chk("position_suffix_questionable", avail_tier="QUESTIONABLE", void_cell="QUESTIONABLE_FRESH")
        self.chk("suffix_jr_out_no_tracker_label", void_cell="OUT", swap_priority="must")
        self.chk("tracker_listed_espn_clear", void_cell="NOT_LISTED", flags=[], status="GREEN", void_p=0.0072)

    def test_stale_snapshot_falls_back_to_tracker(self):
        self.chk("stale_trk_not_listed", avail_src="tracker_label", void_cell="TRK_NOT_LISTED", swap_priority="none")
        self.chk("stale_trk_day_to_day", void_cell="TRK_DAY_TO_DAY", swap_priority="should", void_p=0.276)
        self.chk("stale_trk_questionable", void_cell="TRK_QUESTIONABLE", void_p=0.0792)
        self.chk("stale_trk_doubtful", void_cell="TRK_OTHER_LISTED", void_p=0.276)
        self.chk("stale_trk_null", avail_src=None, void_cell=None, void_p=None, swap_priority="none")
        self.chk("stale_snapshot_out_ignored", avail_tier="OUT", avail_snap_age_min=320,
                 void_cell="TRK_NOT_LISTED", swap_priority="none")
        self.chk("no_snapshot_fallback", avail_tier=None, avail_src="tracker_label", void_cell="TRK_DAY_TO_DAY")

    def test_older_snapshot_in_force(self):
        self.chk("older_snapshot_questionable", avail_snap_age_min=120, void_cell="QUESTIONABLE_FRESH")
        self.chk("older_snapshot_probable", void_cell="PROBABLE")

    def test_non_label_rows_and_phase(self):
        self.chk("nhl_no_label_source", avail_src=None, avail_tier=None, void_cell=None, status="GREEN")
        self.chk("spread_leg", void_cell=None, swap_priority="none", prot_exit_cover=False)
        self.chk("red_live_stays_red", status="RED", audit_check="BLOCK", builder_hint="exclude", p_use=None)
        self.chk("red_live_out_player", status="RED", builder_hint="exclude",
                 flags=["PHASE_LIVE_NO_LIVE_P", "VOID_RISK_OUT"])
        self.chk("tipping_leg", status="AMBER", audit_check="FLAG", builder_hint="ok")
        self.chk("unverified_no_model_p", audit_check="UNVERIFIED", builder_hint="unverified")
        self.chk("out_prot_twin", prot_exit_cover=True)

    def test_every_row_is_shadow(self):
        for r in self.py.values():
            self.assertEqual(r["action"], "none")
            self.assertEqual(r["stake_usd"], 0)


class SwapRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = {r["leg"]: r for r in m.swap_plan(load("fixture_v4_candidates.jsonl"))}

    def test_level1_same_series_closest_mid(self):
        p = self.plan["KXNBAPTS-26DEC20BOSNYK-BOSAALPHA1-15:yes"]
        self.assertEqual((p["swap_level"], p["swap_leg"], p["d_mid"], p["n_candidates"]),
                         (1, "KXNBAPTS-26DEC20MIADEN-MIALLIMA12-15:yes", 0, 5))

    def test_prot_series_maps_to_standard_series(self):
        p = self.plan["KXNBAPTSPROT-26DEC20BOSNYK-BOSAALPHA1-15:yes"]
        self.assertEqual((p["series"], p["swap_level"], p["swap_needs_prot_twin"]), ("KXNBAPTS", 1, True))

    def test_capped_candidate_skipped(self):
        p = self.plan["KXNBAREB-26DEC20BOSNYK-NYKCCHARLIE3-6:yes"]
        self.assertEqual((p["swap_leg"], p["n_candidates"]), ("KXNBAREB-26DEC20LALGSW-LALFFOXTROT6-4:yes", 1))

    def test_level2_other_series(self):
        p = self.plan["KXNBAAST-26DEC20BOSNYK-NYKDDELTA4-4:yes"]
        self.assertEqual((p["swap_level"], p["swap_leg"]), (2, "KXNBA3PT-26DEC20MIADEN-MIALLIMA12-1:yes"))

    def test_drop_leg_when_no_candidate(self):
        p = self.plan["KXNBAPTS-26DEC20BOSNYK-BOSAALPHA1-30:no"]
        self.assertEqual((p["plan"], p["swap_leg"], p["swap_level"], p["n_candidates"]), ("drop_leg", None, None, 0))

    def test_rung_capped_switches_player_and_width_breaks_tie(self):
        p = self.plan["KXNBAPTS-26DEC20MIADEN-MIALLIMA12-20:yes"]
        self.assertEqual(p["swap_reason"], "rung_capped")
        self.assertEqual(p["swap_leg"], "KXNBAPTS-26DEC20LALGSW-LALFFOXTROT6-10:yes")
        self.assertNotEqual(p["swap_player_key"], p["player_key"])

    def test_never_same_player_and_only_green_pre(self):
        rows = {r["leg"]: r for r in load("fixture_v4_candidates.jsonl")}
        for p in self.plan.values():
            if p["swap_leg"] is not None:
                c = rows[p["swap_leg"]]
                self.assertNotEqual(c["player_key"], p["player_key"])
                self.assertEqual((c["status"], c["phase"]), ("GREEN", "pre"))
                self.assertGreaterEqual(c["p_ref"], p["p_ref"] - 0.005)
            self.assertEqual((p["action"], p["stake_usd"]), ("none", 0))


class TicketRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = {r["ticket"]: r for r in m.ticket_rollup(load("fixture_expected_v4.jsonl"))}

    def test_dabble_16_with_out_player(self):
        t = self.t["DAB16"]
        self.assertEqual((t["n_legs"], t["dabble_16_ok"], t["n_players_must_swap"]), (16, True, 1))
        self.assertEqual((t["rule_flags"], t["rule_check"], t["audit_check"]), (["DABBLE_OUT_PLAYER"], "BLOCK", "FLAG"))
        self.assertEqual(t["p_no_void"], 0.501)

    def test_dabble_15_declared_16(self):
        t = self.t["DAB15"]
        self.assertEqual((t["dabble_16_ok"], t["rule_flags"], t["rule_check"]),
                         (False, ["DABBLE_NOT_16", "LEG_COUNT_MISMATCH"], "BLOCK"))

    def test_kalshi_non_prot_yes(self):
        t = self.t["K1"]
        self.assertEqual((t["n_yes_prop"], t["n_yes_prop_not_prot"], t["n_yes_prop_exit_covered"]), (2, 1, 1))
        self.assertEqual((t["rule_flags"], t["rule_check"]), (["YES_PROP_NOT_PROT"], "BLOCK"))

    def test_kalshi_clean(self):
        t = self.t["K2"]
        self.assertEqual((t["rule_flags"], t["rule_check"], t["worst_status"], t["audit_check"]),
                         ([], "PASS", "GREEN", "PASS"))
        self.assertEqual((t["n_players"], t["p_no_void"], t["placed_stake_usd"]), (4, 0.9613, 3.5))

    def test_kalshi_red_and_listed(self):
        t = self.t["K3"]
        self.assertEqual((t["worst_status"], t["audit_check"], t["n_players_should_swap"], t["n_red"]),
                         ("RED", "BLOCK", 1, 1))


class Helpers(unittest.TestCase):
    def test_jq_round_half_away_from_zero(self):
        self.assertEqual([m.jq_round(x) for x in (0.5, 1.5, 2.5, -0.5, -2.5, 2.4)], [1, 2, 3, -1, -3, 2])

    def test_alt_keeps_zero(self):
        self.assertEqual((m.alt(0, 1), m.alt(None, 1), m.alt(False, 1)), (0, 1, 1))

    def test_max_by_last_of_ties(self):
        rows = [{"k": 1, "i": "a"}, {"k": 2, "i": "b"}, {"k": 2, "i": "c"}]
        self.assertEqual(m.max_by(rows, lambda r: r["k"])["i"], "c")

    def test_group_by_null_first_and_stable(self):
        rows = [{"k": "b", "i": 1}, {"k": None, "i": 2}, {"k": "a", "i": 3}, {"k": "b", "i": 4}]
        g = m.group_by(rows, lambda r: r["k"])
        self.assertEqual([[r["i"] for r in x] for x in g], [[2], [3], [1, 4]])

    def test_fit_void_table(self):
        rows = [{"d": "d%d" % i, "cell": "A" if j else "B", "v": 1 if (j == 0 and i % 2 == 0) else 0}
                for i in range(7) for j in range(2)]
        preds, table = m.fit_void_table(rows, k=20, warmup_dates=5)
        self.assertEqual(len(preds), 4)                      # two rows on each of the last two dates
        self.assertEqual((table["B"]["n"], table["B"]["voids"]), (7, 4))
        base = 4 / 14
        self.assertEqual(table["B"]["void_p"], m.r4((4 + 20 * base) / 27))
        first_b = [p for p in preds if p["cell"] == "B"][0]  # date index 5: trained on 5 dates, 3 voids of 5
        self.assertAlmostEqual(first_b["p"], (3 + 20 * (3 / 10)) / 25)


if __name__ == "__main__":
    unittest.main()
