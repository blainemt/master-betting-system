#!/usr/bin/env python3
"""Unit tests for foul_matchup.py (CLA-249). Run: python3 -m unittest -v test_foul_matchup.py

Synthetic fixtures only, except TestParityWithCla159, which is skipped when the
real extracts are not on disk."""
import copy
import json
import os
import unittest

import foul_matchup as fm

HERE = os.path.dirname(os.path.abspath(__file__))


def box(fga=60, fta=20, ftm=14, orb=10, tov=12, pf=18, fgm=25):
    return {"fga": fga, "fgm": fgm, "fta": fta, "ftm": ftm, "orb": orb, "tov": tov, "pf": pf}


def game(gid, day, home, away, hbox=None, abox=None, hs=70, as_=65, final=True, d1=True, total=140.5, spread=-3.5,
         players=None):
    hbox, abox = hbox or box(), abox or box()
    return {"id": gid, "day": day, "tip_utc": day + "T23:00:00Z", "neutral": False, "status": "STATUS_FINAL" if final else "STATUS_SCHEDULED",
            "final": final, "ot": False, "d1": d1,
            "home": {"id": home, "abbr": "H" + home, "name": "Home " + home, "d1": d1, "score": hs},
            "away": {"id": away, "abbr": "A" + away, "name": "Away " + away, "d1": d1, "score": as_},
            "close_total": total, "close_spread_home": spread,
            "box": {home: hbox, away: abox} if final else {}, "players": players or {}}


def round_robin(days=4):
    """Teams 1..4; each day 1v2 and 3v4 with fixed, different boxes."""
    gs = []
    for i in range(days):
        day = "2026-11-%02d" % (10 + i)
        gs.append(game("a%d" % i, day, "1", "2", box(fga=60, fta=30, ftm=21, pf=15), box(fga=55, fta=11, ftm=8, pf=24)))
        gs.append(game("b%d" % i, day, "3", "4", box(fga=62, fta=18, ftm=12, pf=17), box(fga=58, fta=22, ftm=15, pf=19)))
    return gs


class TestArithmetic(unittest.TestCase):
    def test_shrunk(self):
        self.assertAlmostEqual(fm.shrunk(30, 60, 120, 0.35), (30 + 42) / 180)
        self.assertAlmostEqual(fm.shrunk(0, 0, 120, 0.35), 0.35)

    def test_possessions(self):
        self.assertAlmostEqual(fm.possessions(box(fga=60, fta=20, orb=10, tov=12)), 60 - 10 + 12 + 9.5)

    def test_drawer_class_thresholds(self):
        self.assertEqual(fm.drawer_class(5.0), "HI")
        self.assertEqual(fm.drawer_class(4.99), "MID")
        self.assertEqual(fm.drawer_class(2.5), "MID")
        self.assertEqual(fm.drawer_class(2.49), "LO")
        self.assertIsNone(fm.drawer_class(None))

    def test_tercile(self):
        self.assertIsNone(fm.tercile(0.5, None))
        self.assertIsNone(fm.tercile(None, [0.4, 0.6]))
        self.assertEqual([fm.tercile(x, [0.4, 0.6]) for x in (0.4, 0.41, 0.6, 0.61)], [0, 1, 1, 2])

    def test_name_key(self):
        self.assertEqual(fm.name_key("D'Angelo O'Neal-Smith Jr."), "dangeloonealsmithjr")


class TestMatchup(unittest.TestCase):
    def setUp(self):
        self.games = round_robin(3)
        self.state = fm.state_asof(self.games, "2026-12-01")

    def test_hand_computed_matchup(self):
        # After 3 identical games: team 1 FTA 90 / FGA 180, allowed 33 / 165; league FTA 243 / FGA 705.
        L = self.state.league_rates()
        self.assertAlmostEqual(L["ftr"], (90 + 33 + 54 + 66) / (180 + 165 + 186 + 174))
        f1, f3 = self.state.team_feats("1"), self.state.team_feats("3")
        self.assertAlmostEqual(f1["ftr_o"], (90 + 120 * L["ftr"]) / (180 + 120))
        self.assertAlmostEqual(f3["ftr_d"], (66 + 120 * L["ftr"]) / (174 + 120))
        m = fm.matchup(self.state, "1", "3")
        self.assertAlmostEqual(m["ft_add_home"], f1["ftr_o"] + f3["ftr_d"] - L["ftr"])
        self.assertAlmostEqual(m["ft_mult_home"], f1["ftr_o"] * f3["ftr_d"] / L["ftr"])
        self.assertAlmostEqual(m["foul_add_away"], f3["dfr"] + f1["pfr"] - L["pfr"])
        self.assertAlmostEqual(m["gfoul"], m["foul_add_home"] + m["foul_add_away"])
        self.assertAlmostEqual(m["gft"], m["ft_add_home"] + m["ft_add_away"])
        self.assertAlmostEqual(m["dft_home"], m["ft_add_home"] - m["ft_add_away"])
        self.assertEqual(m["exp_ftr_source"], "prior_slope")
        self.assertAlmostEqual(m["exp_ftr_home"], L["ftr"] + 0.6 * (m["ft_add_home"] - L["ftr"]))
        self.assertAlmostEqual(m["exp_fta_home"], m["exp_ftr_home"] * 60.0)

    def test_walk_forward_calibration_line(self):
        st = fm.State()
        self.assertIsNone(st.cal_coef())
        for i in range(300):  # exact line y = 0.1 + 0.5 x
            x = 0.2 + 0.001 * i
            st.cal["n"] += 1; st.cal["sx"] += x; st.cal["sy"] += 0.1 + 0.5 * x
            st.cal["sxx"] += x * x; st.cal["sxy"] += x * (0.1 + 0.5 * x)
        a, b = st.cal_coef()
        self.assertAlmostEqual(a, 0.1)
        self.assertAlmostEqual(b, 0.5)
        self.assertAlmostEqual(st.exp_ftr(0.4, {"ftr": 0.35}), 0.3)

    def test_calibration_pairs_come_from_absorbed_games_only(self):
        self.assertEqual(self.state.cal["n"], 0)  # 3 days: no game had features when it was scored
        st = fm.state_asof(round_robin(5), "2026-12-01")
        self.assertEqual(st.cal["n"], 2 * 2 * 2)  # days 3 and 4, two games each, two sides

    def test_foul_rates_use_opponent_possessions(self):
        s = self.state.teams["1"]
        L = self.state.league_rates()
        f1 = self.state.team_feats("1")
        self.assertAlmostEqual(f1["pfr"], (s["pf"] + 150 * L["pfr"]) / (s["oposs"] + 150))
        self.assertAlmostEqual(f1["dfr"], (s["opf"] + 150 * L["pfr"]) / (s["poss"] + 150))
        self.assertEqual(s["opf"], 72)  # team 2 commits 24 fouls a game

    def test_null_under_min_games(self):
        st = fm.state_asof(round_robin(2), "2026-12-01")
        m = fm.matchup(st, "1", "3")
        self.assertIsNone(m["home"])
        self.assertIsNone(m["gfoul"])
        self.assertEqual(m["n_prior_home"], 2)

    def test_unknown_team(self):
        m = fm.matchup(self.state, "1", "999")
        self.assertIsNone(m["ft_add_home"])
        self.assertEqual(m["n_prior_away"], 0)


class TestNoLeak(unittest.TestCase):
    def test_same_day_and_future_results_do_not_change_features(self):
        base = round_robin(5)
        rows_a = {g["id"]: m for g, m, _, _ in fm.walk(base)}
        changed = copy.deepcopy(base)
        for g in changed:
            if g["day"] >= "2026-11-13":  # day index 3 and later
                g["box"]["1" if "1" in g["box"] else "3"]["fta"] = 55
        rows_b = {g["id"]: m for g, m, _, _ in fm.walk(changed)}
        for gid in ("a3", "b3"):  # features of day 3 games must be identical
            self.assertEqual(json.dumps(rows_a[gid], sort_keys=True), json.dumps(rows_b[gid], sort_keys=True))
        self.assertNotEqual(rows_a["a4"]["ft_add_home"], rows_b["a4"]["ft_add_home"])  # day 4 sees day 3

    def test_first_days_have_no_features(self):
        rows = [(g["day"], m["gfoul"]) for g, m, _, _ in fm.walk(round_robin(5))]
        self.assertTrue(all(v is None for d, v in rows if d <= "2026-11-12"))
        self.assertTrue(all(v is not None for d, v in rows if d >= "2026-11-13"))

    def test_state_asof_excludes_cutoff_day(self):
        st = fm.state_asof(round_robin(5), "2026-11-13")
        self.assertEqual(st.max_day, "2026-11-12")
        self.assertEqual(st.teams["1"]["g"], 3)

    def test_non_final_games_never_update_state(self):
        gs = round_robin(3) + [game("z", "2026-11-13", "1", "3", final=False)]
        st = fm.state_asof(gs, "2026-12-01")
        self.assertEqual(st.teams["1"]["g"], 3)

    def test_cuts_need_150_earlier_games(self):
        st = fm.State()
        st.gfoul_hist = [0.5] * 149
        self.assertIsNone(st.cuts())
        st.gfoul_hist = [i / 300.0 for i in range(300)]
        self.assertEqual(st.cuts(), [100 / 300.0, 200 / 300.0])


def players_fixture(team, fta):
    return [{"aid": team + "p1", "name": "Star %s Jr." % team, "st": 1, "min": 30, "pts": 18, "fta": fta, "ftm": fta - 1, "pf": 2},
            {"aid": team + "p2", "name": "Bench %s" % team, "st": 0, "min": 10, "pts": 3, "fta": 0, "ftm": 0, "pf": 3}]


class TestFeedAndSchema(unittest.TestCase):
    def setUp(self):
        gs = round_robin(7)
        for g in gs:
            g["players"] = {g["home"]["id"]: players_fixture(g["home"]["id"], 6), g["away"]["id"]: players_fixture(g["away"]["id"], 1)}
        self.slate = [game("s1", "2026-11-20", "1", "3", final=False, total=141.5, spread=-4.5)]
        self.games = gs + self.slate
        self.state = fm.state_asof(self.games, "2026-11-20")
        self.rows = fm.shadow_rows(self.state, self.slate, "2026-11-20", "2026-11-20T15:00:00Z")

    def test_rows_validate(self):
        self.assertTrue(self.rows)
        for r in self.rows:
            self.assertEqual(fm.validate_row(r), [])

    def test_zero_dollar_shadow(self):
        for r in self.rows:
            self.assertEqual(r["stake_impact_usd"], 0.0)
            self.assertEqual(r["p_adjust"], 0.0)
            self.assertTrue(r["shadow_only"])
            self.assertEqual(r["action"], "none")

    def test_game_row_consumers(self):
        g = [r for r in self.rows if r["row_type"] == "game"][0]
        self.assertEqual(g["consumer"]["dabble_16"]["leg_count_required"], 16)
        self.assertFalse(g["consumer"]["prebet_audit"]["veto"])
        self.assertEqual(g["consumer"]["parlay_builder"]["h2_foul_edge_side"], "home" if g["dft_home"] > 0 else "away")
        self.assertAlmostEqual(g["dft_fav"], g["dft_home"])  # home is the favourite at -4.5
        self.assertTrue(g["audit"]["asof_ok"])
        self.assertTrue(g["audit"]["generated_before_tip"])
        self.assertIn("NO_TERCILE_CUTS_UNDER_150_GAMES", g["audit"]["flags"])

    def test_player_rows(self):
        pl = [r for r in self.rows if r["row_type"] == "player"]
        self.assertEqual(sorted(r["athlete_id"] for r in pl), ["1p1", "3p1"])  # 10-minute bench players excluded
        star = [r for r in pl if r["athlete_id"] == "1p1"][0]
        self.assertAlmostEqual(star["fta36"], 36.0 * 6 / 30)
        self.assertEqual(star["drawer_class"], "HI")
        self.assertEqual(star["player_key"], "starjr")
        self.assertTrue(star["prot_required_on_yes"])
        self.assertAlmostEqual(star["pm"], star["fta36"] * star["opp_ftr_d_index"])
        lg_pm = self.state.league["fta"] / (400.0 * self.state.league["games"])
        rate = (6 * 7 + 120 * lg_pm) / (30 * 7 + 120)
        self.assertAlmostEqual(star["exp_fta"], rate * 30 * (1 + 0.5 * (star["opp_ftr_d_index"] - 1)))

    def test_late_generation_is_flagged(self):
        rows = fm.shadow_rows(self.state, self.slate, "2026-11-20", "2026-11-21T02:00:00Z")
        self.assertIn("GENERATED_AFTER_TIP", rows[0]["audit"]["flags"])

    def test_state_containing_slate_day_is_flagged(self):
        st = fm.state_asof(self.games + [game("late", "2026-11-20", "2", "4")], "2026-11-21")
        rows = fm.shadow_rows(st, self.slate, "2026-11-20", "2026-11-20T15:00:00Z")
        self.assertFalse(rows[0]["audit"]["asof_ok"])
        self.assertIn("ASOF_NOT_BEFORE_SLATE", rows[0]["audit"]["flags"])

    def test_validate_catches_nonzero_impact(self):
        r = dict(self.rows[0], stake_impact_usd=5.0)
        self.assertIn("non_zero_impact", fm.validate_row(r))

    def test_postmortem_identity(self):
        g_row = [r for r in self.rows if r["row_type"] == "game"][0]
        final = game("s1", "2026-11-20", "1", "3", box(fga=58, fta=34, ftm=27, pf=14), box(fga=61, fta=12, ftm=9, pf=25), hs=88, as_=71,
                     total=141.5, spread=-4.5)
        pm = fm.postmortem(g_row, final)
        self.assertTrue(pm["graded"])
        self.assertAlmostEqual(pm["total_minus_close"], 159 - 141.5)
        self.assertAlmostEqual(pm["ft_pts_surprise_total"] + pm["field_pts_part"], pm["total_minus_close"])
        self.assertAlmostEqual(pm["home"]["real_ftr"], 34 / 58)
        self.assertAlmostEqual(pm["home_margin_minus_spread"], 17 - 4.5)
        self.assertIn(pm["home"]["tag"], ("WHISTLE_HIGH", "WHISTLE_NORMAL", "WHISTLE_LOW"))
        self.assertEqual(pm["foul_edge_side_covered"], (g_row["dft_home"] > 0))

    def test_postmortem_ungraded_without_box(self):
        g_row = [r for r in self.rows if r["row_type"] == "game"][0]
        pm = fm.postmortem(g_row, self.slate[0])
        self.assertFalse(pm["graded"])
        self.assertEqual(pm["reason"], "no_final_box")


class TestParseSummary(unittest.TestCase):
    def summary(self):
        def team(tid, ha, score, parent="50"):
            return {"id": tid, "homeAway": ha, "score": str(score),
                    "team": {"abbreviation": "T" + tid, "displayName": "Team " + tid, "groups": {"parent": {"id": parent}}}}

        def bteam(tid, fg, ft, orb, tov, pf):
            return {"team": {"id": tid}, "statistics": [
                {"name": "fieldGoalsMade-fieldGoalsAttempted", "displayValue": fg},
                {"name": "freeThrowsMade-freeThrowsAttempted", "displayValue": ft},
                {"name": "offensiveRebounds", "displayValue": str(orb)},
                {"name": "totalTurnovers", "displayValue": str(tov)}, {"name": "fouls", "displayValue": str(pf)}]}
        keys = ["minutes", "points", "freeThrowsMade-freeThrowsAttempted", "fouls"]
        return {"header": {"id": "401", "competitions": [{"date": "2026-11-18T01:00Z", "neutralSite": False,
                                                           "status": {"type": {"name": "STATUS_FINAL"}, "period": 2},
                                                           "competitors": [team("305", "home", 83), team("2379", "away", 39)]}]},
                "pickcenter": [{"provider": {"name": "DraftKings"}, "overUnder": 125.5, "spread": -29.5}],
                "boxscore": {"teams": [bteam("2379", "15-50", "5-10", 10, 20, 18), bteam("305", "30-60", "15-22", 9, 11, 12)],
                             "players": [{"team": {"id": "305"}, "statistics": [{"keys": keys, "athletes": [
                                 {"athlete": {"id": "9", "displayName": "A B"}, "starter": True, "stats": ["22", "14", "4-6", "1"]},
                                 {"athlete": {"id": "8", "displayName": "C D"}, "didNotPlay": True, "stats": []}]}]}]}}

    def test_parse(self):
        g = fm.parse_summary(self.summary())
        self.assertEqual(g["day"], "2026-11-17")  # 01:00 UTC is the previous evening in the East
        self.assertTrue(g["final"] and g["d1"])
        self.assertEqual((g["close_total"], g["close_spread_home"]), (125.5, -29.5))
        self.assertEqual(g["box"]["2379"]["fta"], 10)
        self.assertEqual(g["box"]["305"]["pf"], 12)
        self.assertEqual(len(g["players"]["305"]), 1)
        self.assertEqual(g["players"]["305"][0]["fta"], 6)

    def test_non_d1_and_missing_line(self):
        s = self.summary()
        s["header"]["competitions"][0]["competitors"][1]["team"]["groups"]["parent"]["id"] = "51"
        s["pickcenter"] = []
        g = fm.parse_summary(s)
        self.assertFalse(g["d1"])
        self.assertIsNone(g["close_total"])

    def test_bad_header(self):
        self.assertIsNone(fm.parse_summary({"header": {}}))


@unittest.skipUnless(os.path.exists(os.path.join(HERE, "feat249.jsonl")) and
                     os.path.exists(os.path.join(HERE, "..", "CLA-159_scripts", "tg159.jsonl")), "real extracts not on disk")
class TestParityWithCla159(unittest.TestCase):
    def test_gfoul_matches_cla159_table(self):
        mine = {r["id"]: r for r in fm.read_jsonl(os.path.join(HERE, "feat249.jsonl")) if r["gfoul"] is not None}
        ref = {}
        for r in fm.read_jsonl(os.path.join(HERE, "..", "CLA-159_scripts", "tg159.jsonl")):
            ref.setdefault(r["id"], {})[r["s"]] = r
        xs, ys, fx, fy = [], [], [], []
        for gid, sides in ref.items():
            if gid in mine and "h" in sides and "a" in sides:
                xs.append(mine[gid]["gfoul"]); ys.append(sides["h"]["foul_add"] + sides["a"]["foul_add"])
                fx.append(mine[gid]["ft_add_home"]); fy.append(sides["h"]["ft_add"])

        def r(a, b):
            n = len(a); ma, mb = sum(a) / n, sum(b) / n
            return sum((p - ma) * (q - mb) for p, q in zip(a, b)) / (sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b)) ** 0.5
        self.assertGreaterEqual(len(xs), 1700)
        self.assertGreaterEqual(r(xs, ys), 0.98)   # the bar CLA-159 section 8.2 set
        self.assertGreaterEqual(r(fx, fy), 0.995)


if __name__ == "__main__":
    unittest.main()
