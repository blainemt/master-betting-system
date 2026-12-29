#!/usr/bin/env python3
"""Unit tests for penalty_draw_rate.py (CLA-244).

NOT executed in the research runner (python3 is refused there). Every expected
value below was either derived by hand (see the report, section 5) or produced
by the inline jq run of the same logic (tests/out_stage_*.jsonl).

Run:  python3 -m unittest test_penalty_draw_rate -v   (from this folder)
"""
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import penalty_draw_rate as m  # noqa: E402

T = os.path.join(HERE, "tests")


def load(name):
    return m.read_json_stream(os.path.join(T, name))


class Units(unittest.TestCase):
    def test_nhl_units(self):
        self.assertEqual(m.nhl_units("MIN", "hooking", 2), 1)
        self.assertEqual(m.nhl_units("MIN", "high-sticking-double-minor", 4), 2)
        self.assertEqual(m.nhl_units("MAJ", "fighting", 5), 0)
        self.assertEqual(m.nhl_units("MAJ", "boarding", 5), 1)
        self.assertEqual(m.nhl_units("BEN", "too-many-men-on-the-ice", 2), 1)
        self.assertEqual(m.nhl_units("MIS", "misconduct", 10), 0)
        self.assertEqual(m.nhl_units("PS", "ps-hooking-on-breakaway", 0), 0)
        self.assertEqual(m.nhl_units("MAT", "match-penalty", 5), 1)

    def test_espn_units(self):
        self.assertEqual(m.espn_units("Minor", "Hooking"), 1)
        self.assertEqual(m.espn_units("Double Minor", "High-sticking"), 2)
        self.assertEqual(m.espn_units("Major", "Fighting"), 0)
        self.assertEqual(m.espn_units("Major", "Boarding"), 1)
        self.assertEqual(m.espn_units("Bench", "Too Many Men on the Ice"), 1)
        self.assertEqual(m.espn_units("Misconduct", "Misconduct"), 0)
        self.assertEqual(m.espn_units("Game", "Game Misconduct"), 0)
        self.assertEqual(m.espn_units("PS", "Hooking on Breakaway"), 0)

    def test_net_chances_same_second(self):
        # away double minor against a home minor in the same second: home gets 1
        P = [{"t": 100, "sd": "a", "u": 2}, {"t": 100, "sd": "h", "u": 1},
             {"t": 200, "sd": "h", "u": 1}]
        self.assertEqual(m.net_chances(P), (1, 1))
        self.assertEqual([e["c"] for e in P], [1, 1, 0])

    def test_name_keys(self):
        self.assertEqual(m.name_key_initial("Macklin Celebrini"), "mcelebrini")
        self.assertEqual(m.name_key_initial("James van Riemsdyk"), "jvanriemsdyk")
        self.assertEqual(m.letters("M. Celebrini"), "mcelebrini")
        self.assertEqual(m.letters("T.J. Hughes"), "tjhughes")

    def test_jround_half_away_from_zero(self):
        self.assertEqual(m.jround(2.5), 3)
        self.assertEqual(m.jround(-2.5), -3)
        self.assertEqual(m.r4(0.12346), 0.1235)


class StageA(unittest.TestCase):
    def setUp(self):
        self.a1 = m.stage_a1(load("fixture_pbp_game.json")[0])
        self.e = [m.stage_a2(s) for s in load("fixture_espn.json")]

    def test_hand_values(self):
        a = self.a1
        self.assertEqual((a["ppo_h"], a["ppo_a"]), (4, 3))      # hand count
        self.assertEqual((a["pp_h"], a["pp_a"]), (120, 240))    # seconds from situationCode
        self.assertEqual(len(a["P"]), 13)                       # shootout penalty dropped
        self.assertEqual(sum(e["u"] for e in a["P"]), 11)
        self.assertEqual(sum(e["u"] for e in a["P"] if e["c"] == 1), 5)
        self.assertEqual(a["np"], 4)
        self.assertEqual(max(e["t"] for e in a["P"]), 3660)

    def test_espn_adapter_agrees_with_pbp_adapter(self):
        a, e = self.a1, self.e[0]
        self.assertEqual((e["ppo_h"], e["ppo_a"]), (a["ppo_h"], a["ppo_a"]))
        self.assertEqual([(x["t"], x["sd"], x["u"], x["c"]) for x in e["P"]],
                         [(x["t"], x["sd"], x["u"], x["c"]) for x in a["P"]])
        self.assertEqual((e["off_h"], e["off_a"]), (4, 3))

    def test_espn_utc_start_maps_to_local_game_date(self):
        self.assertEqual(self.e[1]["d"], "2026-10-12")          # 2026-10-13T00:00Z

    def test_matches_jq_outputs(self):
        self.assertTrue(m.approx_equal([self.a1], load("out_stage_a1.jsonl")))
        self.assertTrue(m.approx_equal(self.e, load("out_stage_a2.jsonl")))
        self.assertTrue(m.approx_equal([m.stage_box(b) for b in load("fixture_box.json")],
                                       load("out_stage_box.jsonl")))


class StageB(unittest.TestCase):
    def setUp(self):
        pen = load("out_stage_a1.jsonl") + load("out_stage_a2.jsonl")
        self.rows, self.state = m.build_state(pen, load("out_stage_box.jsonl"), "2026-12-27")
        self.g = [r for r in self.rows if r["k"] == "g"]
        self.p2 = {r["id"]: r for r in self.rows if r["k"] == "p" and r["gid"] == 9002}

    def test_pbp_row_wins_over_espn_duplicate(self):
        self.assertEqual([(g["gid"], g["src"]) for g in self.g],
                         [(9001, "nhl_pbp"), (9002, "espn")])

    def test_first_game_uses_priors(self):
        self.assertEqual(self.g[0]["xo_h"], 3.0)
        self.assertEqual(self.g[0]["nh"], 0)

    def test_second_game_hand_values(self):
        # HOM after game 1: drew 4, conceded 3 -> (4+30)/11, (3+30)/11
        # AWY after game 1: drew 3, conceded 4 -> (3+30)/11, (4+30)/11
        g = self.g[1]
        self.assertAlmostEqual(g["xo_h"], (34 / 11) * (34 / 11) / 3.0, places=12)
        self.assertAlmostEqual(g["xo_h"], 3.1845730027548207, places=12)
        self.assertAlmostEqual(g["xo_a"], 3.0, places=12)
        p = self.p2[101]
        self.assertEqual((p["n"], p["ptoi"], p["pdr"], p["ptk"]), (1, 1200, 2, 1))
        self.assertAlmostEqual(p["dr60"], (2 + 12000 * 0.000147) / 13200 * 3600, places=12)
        self.assertAlmostEqual(p["dr60"], 1.0265454545454546, places=12)
        self.assertAlmostEqual(p["tk60"], 0.78, places=12)

    def test_espn_names_resolve_to_nhl_ids(self):
        self.assertEqual(self.p2[101]["y"]["dr"], 1)   # Al Alpha drew Echo's trip
        self.assertEqual(self.p2[202]["y"]["tk"], 1)
        self.assertEqual(self.p2[102]["y"]["tk"], 1)
        self.assertEqual(self.p2[201]["y"]["dr"], 1)
        self.assertEqual(self.p2[203]["y"]["tk"], 1)
        self.assertEqual(self.g[1]["unres"], 1)        # "Zed Unknown" is not in the box

    def test_state(self):
        s = self.state
        self.assertEqual(s["T"]["HOM"], {"n": 2, "dr": 6, "tk": 4})
        self.assertEqual(s["T"]["AWY"], {"n": 2, "dr": 4, "tk": 6})
        self.assertEqual((s["PL"]["101"]["toi"], s["PL"]["101"]["dr"], s["PL"]["101"]["tk"]),
                         (2460, 3, 1))
        self.assertEqual((s["games"], s["asof"]), (2, "2026-10-12"))

    def test_cutoff_excludes_later_games(self):
        pen = load("out_stage_a1.jsonl") + load("out_stage_a2.jsonl")
        rows, state = m.build_state(pen, load("out_stage_box.jsonl"), "2026-10-12")
        self.assertEqual((state["games"], state["asof"]), (1, "2026-10-10"))
        self.assertEqual(state["T"]["HOM"], {"n": 1, "dr": 4, "tk": 3})
        # the state at a cutoff reproduces the as-of row of the next game
        H = m._team_feat(state["T"], "HOM", state["lo"])
        A = m._team_feat(state["T"], "AWY", state["lo"])
        self.assertAlmostEqual(H["dr"] * A["tk"] / state["lo"], self.g[1]["xo_h"], places=12)

    def test_matches_jq_outputs(self):
        self.assertTrue(m.approx_equal(self.rows + [self.state], load("out_stage_b.jsonl")))


class StageC(unittest.TestCase):
    def setUp(self):
        self.rows = m.shadow_rows(load("fixture_state.json")[0], load("fixture_schedule.json")[0],
                                  load("fixture_targets.jsonl"), load("fixture_legs.jsonl"),
                                  "2026-12-27")
        self.game = [r for r in self.rows if r["row_type"] == "game"]
        self.players = [r for r in self.rows if r["row_type"] == "player"]
        self.legs = [r for r in self.rows if r["row_type"] == "leg"]

    def test_game_hand_values(self):
        g = self.game[0]
        self.assertEqual(len(self.game), 1)                       # only the slate date
        self.assertEqual((g["home_draw_pg"], g["home_take_pg"]), (3.6667, 2.6667))
        self.assertEqual((g["xo_home"], g["xo_away"]), (4.4815, 2.3704))
        self.assertEqual(g["xo_home_cal"], 4.0333)                # x 2.7 / 3.0
        self.assertEqual(g["flags_home"], ["PP_CHANCES_HIGH"])
        self.assertEqual(g["flags_away"], ["PP_CHANCES_LOW", "SHORTHANDED_HIGH"])
        self.assertTrue(g["leak_ok"])

    def test_player_hand_values(self):
        p = self.players[0]
        self.assertEqual(len(self.players), 3)                    # other-game target dropped
        self.assertEqual((p["dr60"], p["tk60"]), (1.1764, 0.586))
        self.assertEqual(p["dr60_k48"], 0.8528)                   # (10 + 7.056) / 72000 * 3600
        self.assertEqual(p["p_draw_1plus"], m.r4(1 - math.exp(-0.8528 * 1200 / 3600 * 0.9)))
        self.assertEqual(p["p_draw_1plus"], 0.2257)
        rookie = self.players[2]
        self.assertIn("THIN_PLAYER_HISTORY", rookie["flags"])
        self.assertEqual(rookie["p_draw_1plus"], 0)

    def test_flag_scope(self):
        self.assertEqual([l["flag_applies"] for l in self.legs], [True, False, False, False])
        self.assertFalse(any(l["flag_applies"] for l in self.legs if l["side"] == "yes"))
        self.assertEqual(self.legs[3]["flags"], ["NO_FEATURE_ROW"])
        self.assertFalse(self.legs[3]["quote_before_tip"])

    def test_nothing_acts(self):
        for r in self.rows:
            self.assertEqual(r["action"], "LOG_ONLY")
            self.assertEqual(r["stake_change_usd"], 0.0)
        for l in self.legs:
            self.assertEqual(l["leg_adjust_pp"], 0.0)
            self.assertFalse(l["gate_decision_changed"])
            self.assertFalse(l["promoted"])
            self.assertFalse(l["is_prot"])

    def test_ticket_exposure_hint(self):
        legs = [dict(self.legs[0]), dict(self.legs[0]), dict(self.legs[0]), dict(self.legs[2])]
        out = m.ticket_pp_exposure(legs)
        self.assertEqual(out["clusters"], {"9003|HOM": 3, "9003|AWY": 1})
        self.assertEqual(out["max_cluster_legs"], 3)
        self.assertEqual(out["flagged_no_legs"], 3)
        self.assertEqual(out["hint"], "DIVERSIFY_PP_CLUSTER")
        self.assertEqual((out["action"], out["stake_change_usd"]), ("LOG_ONLY", 0.0))
        self.assertEqual(m.ticket_pp_exposure(legs[2:])["hint"], "NONE")

    def test_matches_jq_outputs(self):
        self.assertTrue(m.approx_equal(self.rows, load("out_stage_c.jsonl")))


class StageD(unittest.TestCase):
    def setUp(self):
        self.rows = m.postmortem_rows(load("fixture_pm_legs.jsonl"))

    def test_tags(self):
        self.assertEqual(len(self.rows), 4)                        # unjoined leg dropped
        self.assertEqual([r["tags"] for r in self.rows],
                         [["PP_CHANCE_GAME"], [], ["MISCONDUCT_EXIT", "SHORTHANDED_GAME"], []])
        self.assertEqual(self.rows[0]["pre_flags"], ["PP_CHANCES_HIGH"])
        self.assertEqual(self.rows[3]["pre_flags"], [])            # team history under 8 games

    def test_matches_jq_outputs(self):
        self.assertTrue(m.approx_equal(self.rows, load("out_stage_d.jsonl")))


if __name__ == "__main__":
    unittest.main()
