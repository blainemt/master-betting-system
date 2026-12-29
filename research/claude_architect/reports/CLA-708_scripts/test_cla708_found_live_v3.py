#!/usr/bin/env python3
"""Unit tests for cla708_found_live_v3 (run: python3 -m unittest test_cla708_found_live_v3 -v, from this folder).

1. Parity: the port must reproduce every row of fixture_expected.jsonl, which the jq stage (stage_v3.jq)
   produced from fixture_pools.jsonl (62 real pool legs chosen one per decision signature, x 3 delays).
2. Hand cases for each rule and for the three consumers (parlay builder, Dabble 16, pre-bet audit).
NOT EXECUTED in the CLA-708 session (python3 needed approval in that runner).
"""
import json
import os
import unittest

import cla708_found_live_v3 as v3

HERE = os.path.dirname(os.path.abspath(__file__))
GP = "2026-12-28T12:00:00-08:00"          # = 2026-12-28T20:00:00Z


def leg(**kw):
    base = {"ticker": "KXNBAPTSPROT-26DEC28AAABBB-AAAJDOE1-10", "side": "yes", "sport": "NBA",
            "kind": "prot_prop", "leg_type": "prot_yes_floor", "series": "KXNBAPTSPROT", "protected": True,
            "player": "John Doe", "rung": 10, "game_key": "AAABBB", "phase": "pregame",
            "start_source": "odds_api_commence", "start_utc": "2026-12-29T03:00:00+00:00",
            "side_ask": 0.97, "side_bid": 0.96, "model_p": 0.97, "injury_status": "Active"}
    base.update(kw)
    return base


def ev(l, d=0):
    return v3.evaluate_leg(l, GP, d)


class Parity(unittest.TestCase):
    def test_fixture_rows_match_jq(self):
        with open(os.path.join(HERE, "fixture_pools.jsonl")) as fh:
            pools = [json.loads(x) for x in fh if x.strip()]
        with open(os.path.join(HERE, "fixture_expected.jsonl")) as fh:
            exp = [json.loads(x) for x in fh if x.strip()]
        got = [r for p in pools for r in v3.evaluate_pool(p)]
        self.assertEqual(len(got), len(exp))
        self.assertEqual(len(got), 186)
        for g, e in zip(got, exp):
            self.assertEqual(g, e, msg=e["ticker"] + " delay " + str(e["delay_min"]))


class Helpers(unittest.TestCase):
    def test_jq_round_half_away(self):
        self.assertEqual(v3.jq_round(2.5), 3.0)
        self.assertEqual(v3.jq_round(-2.5), -3.0)
        self.assertEqual(v3.jq_round(-1473.4), -1473.0)

    def test_tsu_offsets(self):
        self.assertEqual(v3.tsu("2026-12-28T12:00:00-08:00"), v3.tsu("2026-12-28T20:00:00Z"))
        self.assertEqual(v3.tsu("2026-12-28T20:00:00+00:00"), v3.tsu("2026-12-28 20:00:00"))

    def test_mid_one_sided(self):
        self.assertEqual(v3.leg_mid(0.95, 0.20), 0.95)
        self.assertAlmostEqual(v3.leg_mid(0.95, 0.93), 0.94)
        self.assertIsNone(v3.leg_mid(None, 0.9))


class Rules(unittest.TestCase):
    def test_clean_prot_96_passes(self):
        r = ev(leg())
        self.assertEqual(r["decision"], "PASS")
        self.assertNotIn("R96_prot_under_96c", r["notes"])
        self.assertEqual(r["p_leg"], r["mid"])

    def test_r96_note_only(self):
        r = ev(leg(side_ask=0.95, side_bid=0.93))
        self.assertEqual(r["decision"], "PASS")
        self.assertIn("R96_prot_under_96c", r["notes"])

    def test_nfl_in_play_prop_without_model_is_block_not_replace(self):
        # CLA-674 v2 defect D1: REPLACE overrode the hard NFL in-play block
        r = ev(leg(sport="NFL", start_utc="2026-12-28T19:00:00+00:00", model_p=None, injury_status=None))
        self.assertEqual(r["phase_place"], "live")
        self.assertIn("G4n_nfl_in_play", r["blocks"])
        self.assertIn("G10_model_missing_prop", r["replace_reasons"])
        self.assertEqual(r["decision"], "BLOCK")

    def test_kalshi_occurrence_start_shifted_3h(self):
        # occurrence 21:30Z -> real start 18:30Z, before the 20:00Z build: live although pool says pregame
        r = ev(leg(start_source="kalshi_occurrence_datetime(unreliable)", start_utc="2026-12-28T21:30:00+00:00"))
        self.assertEqual(r["start_source"], "kalshi_occurrence_minus3h")
        self.assertEqual(r["phase_place"], "live")
        self.assertIn("PH_phase_flip_since_build", r["notes"])
        self.assertEqual(r["minutes_to_start"], -90.0)
        self.assertIn("GSU_start_unverified_near_tip", r["blocks"])
        self.assertEqual(r["decision"], "BLOCK")

    def test_null_source_start_fails_closed_near_tip(self):
        # CLA-704: start_source null, start_utc may be the +3 h fallback -> BLOCK within 3 h, note only beyond
        near = ev(leg(start_source=None, start_utc="2026-12-28T21:00:00+00:00"))
        self.assertEqual(near["start_source"], "none")
        self.assertIn("GSU_start_unverified_near_tip", near["blocks"])
        far = ev(leg(start_source=None, start_utc="2026-12-29T03:00:00+00:00"))
        self.assertEqual(far["decision"], "PASS")
        self.assertIn("ST_start_source_none", far["notes"])

    def test_phase_flip_at_placement(self):
        r0 = ev(leg(start_utc="2026-12-28T20:10:00+00:00"), 0)
        r15 = ev(leg(start_utc="2026-12-28T20:10:00+00:00"), 15)
        self.assertEqual(r0["phase_place"], "pregame")
        self.assertEqual(r15["phase_place"], "live")
        self.assertIn("G4_live_ask_requote", r15["requote_reasons"])
        self.assertEqual(r15["decision"], "REQUOTE")

    def test_no_model_prop_replace(self):
        r = ev(leg(model_p=None, injury_status=None))
        self.assertEqual(r["decision"], "REPLACE")
        self.assertEqual(r["replace_reasons"], ["G3_injury_not_found", "G10_model_missing_prop"])

    def test_nonprop_no_model_is_note(self):
        r = ev(leg(ticker="KXNHLTOTAL-26DEC28AAABBB-6", sport="NHL", kind="game_total", leg_type="tail_total_no",
                   side="no", series="KXNHLTOTAL", protected=False, player=None, model_p=None,
                   sharp_age_min=12.0, goalie_state="FOUND_FRESH"))
        self.assertEqual(r["decision"], "PASS")
        self.assertIn("G10s_model_missing_nonprop", r["notes"])

    def test_booster_stale_payload_requotes(self):
        r = ev(leg(ticker="KXNBASPREAD-26DEC28AAABBB-AAA12", leg_type="spread_no", kind="spread", side="no",
                   series="KXNBASPREAD", protected=False, player=None, sharp_age_min=25.0), 15)
        self.assertIn("G5_booster_sharp_refetch", r["requote_reasons"])
        self.assertEqual(r["evidence"]["sharp_game"]["state"], "FOUND_STALE")

    def test_yes_prop_not_prot_blocks(self):
        r = ev(leg(ticker="KXNBAPTS-26DEC28AAABBB-AAAJDOE1-10", series="KXNBAPTS", protected=False, leg_type="player_prop"))
        self.assertEqual(r["cls"], "STD_PROP_YES")
        self.assertIn("G2_yes_prop_not_prot", r["blocks"])
        self.assertEqual(r["decision"], "BLOCK")

    def test_ncaab_blocked(self):
        r = ev(leg(sport="NCAAB"))
        self.assertIn("G0n_ncaab_not_on_live_tickets", r["blocks"])

    def test_out_of_scope_sport(self):
        r = ev(leg(sport="EPL"))
        self.assertIn("G0_sport_out_of_scope", r["blocks"])

    def test_steam_against_blocks(self):
        self.assertEqual(ev(leg(steam60=-0.05))["decision"], "BLOCK")
        self.assertEqual(ev(leg(steam60=-0.05, sharp_moved_same_way=True))["decision"], "PASS")

    def test_news_requote_and_own_player(self):
        r = ev(leg(news_age_min=10, teammate_news_age_min=10, news_own_downgrade=False, news_src="x"))
        self.assertEqual(r["decision"], "REQUOTE")
        self.assertIn("S708_1_prot_after_teammate_out_rank_last", r["notes"])
        r2 = ev(leg(news_age_min=10, teammate_news_age_min=None, news_own_downgrade=True, news_src="x"))
        self.assertEqual(r2["decision"], "REPLACE")
        self.assertIn("GO_own_player_listed_out", r2["replace_reasons"])

    def test_no_start_blocks(self):
        r = ev(leg(start_utc=None, start_source=None))
        self.assertIn("GS_start_unknown", r["blocks"])


class Consumers(unittest.TestCase):
    def _slate(self, n):
        rows = []
        for i in range(n):
            rows.append(ev(leg(ticker="KXNBAPTSPROT-26DEC28AAABBB-AAAP%02d-10" % i, player="P%02d" % i,
                               side_ask=0.99 - i * 0.001, side_bid=0.98 - i * 0.001)))
        return rows

    def test_dabble_exactly_16(self):
        rows = self._slate(20)
        picked = v3.dabble16(rows)
        self.assertEqual(len(picked), 16)
        self.assertEqual(len({r["player"] for r in picked}), 16)

    def test_dabble_raises_when_short(self):
        with self.assertRaises(ValueError):
            v3.dabble16(self._slate(15))

    def test_replacement_same_rung_other_player(self):
        rows = self._slate(5)
        bad = ev(leg(player="X", model_p=None, injury_status=None))
        rows.append(ev(leg(ticker="KXNBAPTSPROT-26DEC28AAABBB-AAAP00-15", player="P00", rung=15)))
        cands = v3.replacement_candidates(rows, bad)
        self.assertTrue(cands)
        self.assertTrue(all(c["rung"] == bad["rung"] and c["player"] != "X" for c in cands))

    def test_s708_ranks_last_on_ties(self):
        a = ev(leg(ticker="A", player="A"))
        b = ev(leg(ticker="B", player="B", teammate_news_age_min=60, news_age_min=60, news_own_downgrade=False))
        self.assertEqual([r["ticker"] for r in sorted([b, a], key=v3.rank_key)], ["A", "B"])
        self.assertEqual(a["p_leg"], b["p_leg"])

    def test_ticket_check_reads_request_payload(self):
        rows = self._slate(3)
        self.assertIn("G1_pp_not_requested", v3.ticket_check({"label": "T", "protected_picks": None}, rows)["blocks"])
        ok = v3.ticket_check({"label": "T", "protected_picks": True}, rows)
        self.assertTrue(ok["ok_to_place"])
        self.assertAlmostEqual(ok["p_ticket_mid"], rows[0]["mid"] * rows[1]["mid"] * rows[2]["mid"])

    def test_parlay_view_excludes_block_and_replace(self):
        rows = self._slate(2) + [ev(leg(model_p=None, injury_status=None)), ev(leg(sport="NCAAB"))]
        view = v3.parlay_builder_view(rows)
        self.assertEqual(len(view), 2)


if __name__ == "__main__":
    unittest.main()
