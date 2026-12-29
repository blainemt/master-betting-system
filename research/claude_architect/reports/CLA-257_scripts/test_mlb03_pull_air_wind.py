#!/usr/bin/env python3
"""Unit tests for mlb03_pull_air_wind.py (CLA-257).

NOT EXECUTED in the research runner (python is refused there).  Every golden number
below was produced by the inline jq stages recorded in README.md on 2026-12-27.
Run from this folder:  python3 -m unittest -v test_mlb03_pull_air_wind
The three real-data classes skip themselves when their input files are absent.
"""
import json
import os
import unittest

import mlb03_pull_air_wind as m

HERE = os.path.dirname(os.path.abspath(__file__))
REPORTS = os.path.dirname(HERE)
SC = os.path.join(REPORTS, "CLA-070_scripts", "sc_slim.jsonl")
WX = os.path.join(REPORTS, "CLA-167_scripts", "wx.jsonl")
GP = os.path.join(REPORTS, "CLA-063_scripts", "games_pp.jsonl")
BG = os.path.join(HERE, "bg_20250704.jsonl")
GW = os.path.join(HERE, "gw.jsonl")
EX = os.path.join(HERE, "shadow_mlb03_example_20250705.jsonl")


def jl(path):
    with open(path) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def bg_row(d, bat, stand, bbe, brl, pull_air, team="AAA", pk=1, pa=4):
    return {"pk": pk, "d": d, "bat": bat, "stand": stand, "pth": "R", "team": team, "opp": "BBB",
            "home": team, "pa": pa, "bbe": bbe, "bbe_xy": bbe, "brl": brl, "air": pull_air,
            "pull_air": pull_air, "hr": 0, "tb": 0}


class TestPure(unittest.TestCase):
    def test_spray_and_pull(self):
        self.assertAlmostEqual(m.spray_deg(125.42, 98.27), 0.0, places=9)
        self.assertAlmostEqual(m.spray_deg(225.42, 98.27), 45.0, places=6)      # jq: 45
        self.assertAlmostEqual(m.spray_deg(25.42, 98.27), -45.0, places=6)
        self.assertTrue(m.is_pull("R", -20.0))
        self.assertFalse(m.is_pull("R", -10.0))
        self.assertTrue(m.is_pull("L", 20.0))
        self.assertFalse(m.is_pull("L", -20.0))
        self.assertFalse(m.is_pull("R", None))

    def test_shr(self):
        self.assertAlmostEqual(m.shr(1, 7, 0.085, 100.0), 0.088785, places=6)   # jq golden

    def test_labels_round_trip(self):
        for lab, t in m.LABEL_TRAVEL.items():
            self.assertEqual(m.label_from_travel(t), lab)
        self.assertEqual(m.label_from_travel(-180.0), "In From CF")
        self.assertEqual(m.label_from_travel(215.0), "In From RF")              # wraps to -145
        self.assertEqual(m.label_from_travel(200.0), "In From CF")              # wraps to -160
        self.assertEqual(m.label_from_travel(20.0), "Out To CF")

    def test_met_to_field(self):
        self.assertAlmostEqual(m.travel_from_met(217.0, 37.0), 0.0)
        self.assertAlmostEqual(m.travel_from_met(127.0, 37.0), -90.0)
        self.assertAlmostEqual(m.travel_from_met(37.0, 37.0), -180.0)           # straight in

    def test_projection(self):
        w = m.project_wind(12.0, -90.0, False)                                  # R To L
        self.assertAlmostEqual(w["w_cf"], 0.0, places=9)
        self.assertAlmostEqual(w["w_lat"], -12.0, places=9)
        self.assertAlmostEqual(w["w_pull_R"], 6.0, places=9)
        self.assertAlmostEqual(w["w_pull_L"], -6.0, places=9)
        w = m.project_wind(15.0, -45.0, False)                                  # Target Field, 2025-07-04
        self.assertAlmostEqual(w["w_cf"], 10.607, places=3)
        self.assertAlmostEqual(w["w_lat"], -10.607, places=3)
        self.assertAlmostEqual(w["w_pull_R"], 14.489, places=3)
        self.assertAlmostEqual(w["w_pull_L"], 3.882, places=3)
        self.assertEqual(m.project_wind(15.0, -45.0, True),
                         {"w_cf": 0.0, "w_lat": 0.0, "w_pull_R": 0.0, "w_pull_L": 0.0})
        self.assertEqual(m.project_wind(15.0, None, False)["w_pull_R"], 0.0)

    def test_pull_identity(self):
        # w_pull = cos(30) * w_cf -/+ sin(30) * w_lat: handedness only enters through w_lat
        for t in (-135.0, -45.0, 0.0, 45.0, 90.0, 135.0, 180.0):
            w = m.project_wind(10.0, t, False)
            self.assertAlmostEqual(w["w_pull_R"], 0.8660254 * w["w_cf"] - 0.5 * w["w_lat"], places=6)
            self.assertAlmostEqual(w["w_pull_L"], 0.8660254 * w["w_cf"] + 0.5 * w["w_lat"], places=6)

    def test_so_class_roof_first(self):
        self.assertEqual(m.so_class(12, "Out To LF", False), 12.0)
        self.assertEqual(m.so_class(12, "In From RF", False), -12.0)
        self.assertEqual(m.so_class(12, "L To R", False), 0.0)
        self.assertEqual(m.so_class(12, "Out To LF", True), 0.0)                # roof wins over a stale label
        g = m.game_wind(1, "2025-07-04", 9, cond="Roof Closed", label="Out To CF")
        self.assertEqual((g["wclass"], g["w_cf"], g["travel_deg"]), ("roof", 0.0, None))

    def test_forecast_mode_matches_label_mode(self):
        f = m.game_wind(1, "2027-04-01", 12, cond="Sunny", wind_from_deg=127.0, park_azimuth_deg=37.0)
        o = m.game_wind(1, "2027-04-01", 12, cond="Sunny", label="R To L")
        self.assertEqual(f["wd"], "R To L")
        self.assertEqual(f["wx_source"], "forecast")
        self.assertEqual(o["wx_source"], "observed_first_pitch_label")
        for k in ("w_cf", "w_lat", "w_pull_R", "w_pull_L", "so_class", "wclass"):
            self.assertEqual(f[k], o[k])


class TestAzimuthFit(unittest.TestCase):
    S = [(217, 10, "Out To CF"), (262, 10, "Out To RF"), (150, 10, "R To L"),
         (20, 10, "In From CF"), (90, 10, "R To L")]

    def test_golden(self):                       # jq: est 37,37,60,20,0 -> 30.854027, R 0.940495
        r = m.fit_park_azimuth(self.S, min_n=5)
        self.assertEqual(r["n"], 5)
        self.assertAlmostEqual(r["azimuth_deg"], 30.854027, places=4)
        self.assertAlmostEqual(r["R"], 0.940495, places=5)
        self.assertTrue(r["ok"])

    def test_gates(self):
        self.assertFalse(m.fit_park_azimuth(self.S)["ok"])                       # under 30 games
        r = m.fit_park_azimuth(self.S + [(0, 10, "Varies"), (0, 2, "Out To CF")], min_n=5)
        self.assertEqual(r["n"], 5)                                              # both extras dropped
        self.assertEqual(m.fit_park_azimuth([])["azimuth_deg"], None)


class TestAsOf(unittest.TestCase):
    def rows(self, day3_brl=3):
        return [bg_row("2027-04-01", 1, "R", 4, 1, 2), bg_row("2027-04-02", 1, "R", 3, 0, 1),
                bg_row("2027-04-03", 1, "R", 5, day3_brl, 4)]

    def test_strictly_before_slate(self):
        s = m.build_state(self.rows(), "2027-04-03")
        b = s["batters"][1]["stands"]["R"]
        self.assertEqual((b["bbe"], b["brl"], b["pull_air"]), (7, 1, 3))
        self.assertEqual(s["asof_max_game_date"], "2027-04-02")
        self.assertEqual(s["n_hist_rows"], 2)
        self.assertAlmostEqual(s["mu_barrel"], (1 + 2000 * 0.085) / (7 + 2000), places=12)
        self.assertAlmostEqual(s["mu_pull_air"]["R"], (3 + 2000 * 0.168) / (7 + 2000), places=12)
        self.assertAlmostEqual(s["mu_pull_air"]["L"], 0.168, places=12)

    def test_same_day_rows_cannot_leak(self):
        a = m.build_state(self.rows(day3_brl=3), "2027-04-03")
        b = m.build_state(self.rows(day3_brl=0), "2027-04-03")
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_feed_row_and_low_bbe(self):
        s = m.build_state(self.rows(), "2027-04-03")
        gw = {9: m.game_wind(9, "2027-04-03", 15, cond="Sunny", label="Out To LF")}
        out = m.feed_rows(s, [{"pk": 9, "t": "2027-04-03T23:05:00Z", "hid": 100, "aid": 200}],
                          {"AAA": 100}, gw)
        self.assertEqual(len(out), 1)
        r = out[0]
        mu, mp = s["mu_barrel"], s["mu_pull_air"]["R"]
        self.assertEqual(r["barrel_b"], round((1 + 100 * mu) / 107, 4))
        self.assertEqual(r["pull_air_b"], round((3 + 120 * mp) / 127, 4))
        self.assertEqual(r["w_pull_mph"], 14.489)
        self.assertEqual(r["flags"], [])                                         # 7 batted balls cannot reach the cut
        self.assertIn("LOW_BBE_UNDER_40", r["audit"]["flags"])
        self.assertIn("PULL_AIR_CUT_FALLBACK", r["audit"]["flags"])
        self.assertTrue(r["audit"]["asof_ok"])
        self.assertEqual((r["action"], r["p_adjust"], r["stake_impact_usd"]), ("none", 0, 0))
        self.assertEqual(r["consumer"]["dabble_16"]["leg_count_required"], 16)
        self.assertTrue(r["consumer"]["parlay_builder"]["prot_required_on_yes"])

    def test_tercile_cut_and_flags(self):
        rows = [bg_row("2027-05-01", 1000 + i, "R", 60, 6, i % 30, pk=i) for i in range(150)]
        s = m.build_state(rows, "2027-05-02")
        mp = s["mu_pull_air"]["R"]
        vals = sorted((i % 30 + 120 * mp) / 180.0 for i in range(150))
        self.assertAlmostEqual(s["pull_air_cut"], vals[100], places=12)
        games = [{"pk": 9, "t": None, "hid": 100, "aid": 200}]
        out_w = m.feed_rows(s, games, {"AAA": 100},
                            {9: m.game_wind(9, "2027-05-02", 15, cond="Sunny", label="Out To LF")})
        in_w = m.feed_rows(s, games, {"AAA": 100},
                           {9: m.game_wind(9, "2027-05-02", 15, cond="Sunny", label="In From LF")})
        roof = m.feed_rows(s, games, {"AAA": 100},
                           {9: m.game_wind(9, "2027-05-02", 15, cond="Roof Closed", label="Out To LF")})
        n_hi = sum(1 for v in vals if v >= s["pull_air_cut"])
        self.assertEqual(sum(1 for r in out_w if r["flags"] == ["MLB03_PULLAIR_WIND_OUT"]), n_hi)
        self.assertEqual(sum(1 for r in in_w if r["flags"] == ["MLB03_PULLAIR_WIND_IN"]), n_hi)
        self.assertEqual(sum(len(r["flags"]) for r in roof), 0)
        self.assertEqual(out_w[0]["pull_air_cut_source"], "asof_tercile")


class TestLegs(unittest.TestCase):
    def gw(self, label, speed, cond="Sunny"):
        return m.game_wind(5, "2027-04-10", speed, cond=cond, label=label)

    def test_floor_tilt_golden(self):
        leg = {"leg_id": "L1", "game_pk": 5, "side": "YES_OVER", "rung": 3.5, "close_total": 8.5,
               "p_market_fail": 0.05}
        a = m.annotate_total_leg(leg, self.gw("In From CF", 12))
        self.assertEqual(a["flags"], ["MLB03_WIND_IN_FLOOR"])
        self.assertAlmostEqual(a["p_shadow_fail"], 0.057691, places=6)           # jq golden
        b = m.annotate_total_leg(leg, self.gw("In From LF", 20))
        self.assertAlmostEqual(b["p_shadow_fail"], 0.059780, places=6)           # capped at 15 mph
        c = m.annotate_total_leg(leg, self.gw("In From CF", 9))
        self.assertEqual((c["flags"], c["p_shadow_fail"]), ([], 0.05))
        d = m.annotate_total_leg(leg, self.gw("In From CF", 12, cond="Dome"))
        self.assertEqual(d["flags"], [])
        self.assertEqual((a["action"], a["stake_impact_usd"], a["p_adjust"]), ("none", 0, 0))

    def test_ceiling_annotation_has_no_tilt(self):
        leg = {"leg_id": "L2", "game_pk": 5, "side": "NO_OVER", "rung": 14.5, "close_total": 8.5,
               "p_market_fail": 0.066}
        a = m.annotate_total_leg(leg, self.gw("Out To RF", 12))
        self.assertEqual(a["flags"], ["MLB03_WIND_OUT_CEIL"])
        self.assertEqual(a["p_shadow_fail"], 0.066)
        near = dict(leg, rung=13.5)                                              # gap 5.0: not a tail rung
        self.assertEqual(m.annotate_total_leg(near, self.gw("Out To RF", 12))["flags"], [])

    def test_batter_leg(self):
        row = {"flags": ["MLB03_PULLAIR_WIND_OUT"], "pull_air_b": 0.22, "barrel_b": 0.12,
               "pull_air_idx": 1.31, "w_pull_mph": 11.0, "x_pa_pull": 0.341,
               "audit": {"asof_ok": True, "flags": []}}
        no_hr = m.annotate_batter_leg({"leg_id": "B1", "game_pk": 5, "batter_id": 7, "market": "HR",
                                       "rung": 1, "side": "NO"}, row)
        yes_hr = m.annotate_batter_leg({"leg_id": "B2", "game_pk": 5, "batter_id": 7, "market": "HR",
                                        "rung": 1, "side": "YES"}, row)
        no_tb2 = m.annotate_batter_leg({"leg_id": "B3", "game_pk": 5, "batter_id": 7, "market": "TB",
                                        "rung": 2, "side": "NO"}, row)
        self.assertEqual(no_hr["flags"], ["MLB03_PULLAIR_WIND_OUT"])
        self.assertFalse(no_hr["prot_required"])
        self.assertEqual(yes_hr["flags"], [])
        self.assertTrue(yes_hr["prot_required"])                                 # *PROT on every YES player prop
        self.assertFalse(yes_hr["yes_floor_eligible"])
        self.assertEqual(no_tb2["flags"], [])
        for a in (no_hr, yes_hr, no_tb2):
            self.assertTrue(a["protected_picks_required"])
            self.assertEqual(a["replacement_rule"], "DIFFERENT_PLAYER_NOT_TIGHTER_RUNG")
            self.assertEqual((a["action"], a["stake_impact_usd"], a["audit_status"]), ("none", 0, "PASS"))
        stale = dict(row, audit={"asof_ok": False, "flags": []})
        self.assertEqual(m.annotate_batter_leg({"leg_id": "B4", "game_pk": 5, "batter_id": 7,
                                                "market": "HR", "rung": 1, "side": "NO"},
                                               stale)["audit_status"], "UNVERIFIED")


@unittest.skipUnless(os.path.exists(SC) and os.path.exists(BG), "one-day Statcast extract not on disk")
class TestStageAReal(unittest.TestCase):
    def test_totals_and_rows(self):
        got = m.batter_game_counts(jl(SC))
        self.assertEqual(len(got), 324)
        self.assertEqual(len({r["bat"] for r in got}), 307)
        tot = {k: sum(r[k] for r in got) for k in ("bbe", "bbe_xy", "brl", "air", "pull_air", "hr", "pa")}
        self.assertEqual(tot, {"bbe": 797, "bbe_xy": 797, "brl": 85, "air": 428, "pull_air": 140,
                               "hr": 48, "pa": 1161})
        for s, bbe, brl, pa in (("L", 351, 36, 66), ("R", 446, 49, 74)):
            rows = [r for r in got if r["stand"] == s]
            self.assertEqual((sum(r["bbe"] for r in rows), sum(r["brl"] for r in rows),
                              sum(r["pull_air"] for r in rows)), (bbe, brl, pa))
        key = lambda r: (r["pk"], r["bat"], r["stand"])
        want = {key(r): r for r in jl(BG)}
        self.assertEqual({key(r) for r in got}, set(want))
        for r in got:
            self.assertEqual(r, want[key(r)])


@unittest.skipUnless(os.path.exists(WX) and os.path.exists(GW), "wind extract not on disk")
class TestStageCReal(unittest.TestCase):
    def test_all_games(self):
        last = {}
        for r in jl(WX):
            last[r["pk"]] = r
        got = {pk: m.game_wind(pk, r["d"], r.get("ws"), cond=r.get("cond"), label=r.get("wd"))
               for pk, r in last.items()}
        want = {r["pk"]: r for r in jl(GW)}
        self.assertEqual(len(got), 7289)
        self.assertEqual(set(got), set(want))
        n = {}
        for pk, g in got.items():
            w = want[pk]
            n[g["wclass"]] = n.get(g["wclass"], 0) + 1
            self.assertEqual((g["roof"], g["wclass"], g["so_class"], g["travel_deg"]),
                             (w["roof"], w["wclass"], w["so_class"], w["travel_deg"]))
            for k in ("w_cf", "w_lat", "w_pull_R", "w_pull_L"):
                self.assertAlmostEqual(g[k], w[k], delta=0.0011)
        self.assertEqual(n, {"roof": 1273, "out": 2354, "in": 1385, "cross": 1931,
                             "calm_none_varies": 346})


@unittest.skipUnless(all(os.path.exists(p) for p in (BG, GW, GP, EX)), "example inputs not on disk")
class TestFeedReal(unittest.TestCase):
    def test_example_slate(self):
        bg, date = jl(BG), "2025-07-05"
        games = [g for g in jl(GP) if g["d"] in ("2025-07-04", date)]
        gpk = {g["pk"]: g for g in games}
        team_ids = {r["team"]: (gpk[r["pk"]]["hid"] if r["team"] == r["home"] else gpk[r["pk"]]["aid"])
                    for r in bg if r["d"] < date and r["pk"] in gpk}
        wind = {r["pk"]: r for r in jl(GW)}
        got = m.feed_rows(m.build_state(bg, date), [g for g in games if g["d"] == date], team_ids, wind)
        want = {(r["game_pk"], r["batter_id"]): r for r in jl(EX)}
        self.assertEqual(len(got), 307)
        self.assertEqual(len(team_ids), 30)
        self.assertEqual(sum(len(r["flags"]) for r in got), 0)
        self.assertEqual(got[0]["lg_barrel"], 0.0912)
        self.assertEqual(sum(1 for r in got if r["w_pull_mph"] >= 8), 48)
        self.assertEqual(sum(1 for r in got if r["w_pull_mph"] <= -8), 12)
        top = max(got, key=lambda r: r["x_pa_pull"])
        self.assertEqual((top["batter_id"], top["pull_air_b"], top["w_pull_mph"], top["x_pa_pull"]),
                         (664023, 0.1897, 12.124, 0.1324))
        for r in got:
            w = want[(r["game_pk"], r["batter_id"])]
            self.assertEqual(set(r), set(w))
            for k, v in r.items():
                if isinstance(v, float):
                    self.assertAlmostEqual(v, w[k], delta=0.00011, msg=k)
                else:
                    self.assertEqual(v, w[k], msg=k)


if __name__ == "__main__":
    unittest.main()
