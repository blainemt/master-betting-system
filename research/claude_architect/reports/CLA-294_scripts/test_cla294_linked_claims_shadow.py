#!/usr/bin/env python3
"""unittest for cla294_linked_claims_shadow.py.

NEVER EXECUTED in the runner that wrote it (python3 was refused there). The expected fixture
files under tests/ are real jq outputs of the .jq stage programs, so a failure here means the
Python port disagrees with the jq that produced every number in the CLA-294 report.

Run:  python3 -I -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-294_scripts/test_cla294_linked_claims_shadow.py
"""
import ast
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla294_linked_claims_shadow as m  # noqa: E402

TESTS = os.path.join(HERE, "tests")
REPORTS = os.path.dirname(HERE)
RESEARCH = os.path.dirname(os.path.dirname(REPORTS))

WF = os.path.join(REPORTS, "CLA-183_scripts", "wf.jsonl")
TRK26 = os.path.join(REPORTS, "CLA-286_scripts", "s3_trk26.jsonl")
NFL_FEAT = os.path.join(REPORTS, "CLA-086_scripts", "nfl_feat.jsonl")
GAMES = [os.path.join(REPORTS, "CLA-113_scripts", "games_%s.jsonl" % s) for s in ("mlb", "ncaab", "ncaaf", "nhl")]
LEGS_ALL = os.path.join(RESEARCH, "loss_autopsy", "legs_all.jsonl")
WIND_STATE = os.path.join(HERE, "c_wind_state.jsonl")
BASELINE = os.path.join(HERE, "d_market_baseline.jsonl")


def rd(*paths):
    return m.read_jsonl(list(paths))


def fx(name):
    return rd(os.path.join(TESTS, name))


def same(a, b, tol=1e-9):
    if a is None or b is None or isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a.keys()) == set(b.keys()) and all(same(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    return a == b


class Base(unittest.TestCase):
    def assertRows(self, got, exp):
        self.assertEqual(len(got), len(exp), "row count")
        for i, (g, e) in enumerate(zip(got, exp)):
            if not same(g, e):
                keys = sorted(set(g) | set(e)) if isinstance(g, dict) and isinstance(e, dict) else []
                bad = [k for k in keys if not same(g.get(k), e.get(k))]
                self.fail("row %d differs on %s\n got %r\n exp %r" % (i, bad, g, e))


class FixtureParity(Base):
    def test_stage_a_labels(self):
        self.assertRows(m.labels(fx("fx_a_in.jsonl")), fx("fx_a_expected.jsonl"))

    def test_stage_b_rank(self):
        self.assertRows(m.rank(fx("fx_b_in.jsonl")), fx("fx_b_expected.jsonl"))

    def test_stage_b_rank_on_stage_a_rows(self):
        self.assertRows(m.rank(fx("fx_a_expected.jsonl")), fx("fx_b2_in.jsonl"))

    def test_stage_b2_shadow_rows(self):
        self.assertRows(m.shadow_rows(fx("fx_b2_in.jsonl")), fx("fx_b2_expected.jsonl"))
        self.assertRows(m.shadow_rows([r for r in fx("fx_b_expected.jsonl") if r["d"] == "2026-01-04"]),
                        fx("fx_b3_in.jsonl"))

    def test_stage_b3_slip16(self):
        with open(os.path.join(TESTS, "fx_b3_expected.json"), "r", encoding="utf-8") as fh:
            exp = json.load(fh)
        self.assertRows([m.slip16(fx("fx_b3_in.jsonl"))], [exp])

    def test_stage_c_wind_wf(self):
        self.assertRows(m.wind_wf(fx("fx_c1_in.jsonl")), fx("fx_c_expected.jsonl"))

    def test_stage_c1_wind_state(self):
        self.assertRows(m.wind_state(fx("fx_c1_in.jsonl")), fx("fx_c1_expected.jsonl"))

    @unittest.skipUnless(os.path.exists(WIND_STATE), "c_wind_state.jsonl missing")
    def test_stage_c2_wind_fields(self):
        got = m.wind_fields(rd(WIND_STATE), fx("fx_wind_in.jsonl"))
        self.assertRows(got, fx("fx_wind_expected.jsonl"))

    def test_stage_d_market_baseline(self):
        self.assertRows(m.market_baseline(fx("fx_d_in.jsonl")), fx("fx_d_expected.jsonl"))

    @unittest.skipUnless(os.path.exists(BASELINE), "d_market_baseline.jsonl missing")
    def test_stage_d2_claim_audit(self):
        got = m.claim_audit(rd(BASELINE), fx("fx_claims_in.jsonl"))
        self.assertRows(got, fx("fx_claims_expected.jsonl"))

    def test_stage_g_ticket_audit(self):
        got = m.ticket_audit(fx("fx_g_in.jsonl"))
        self.assertRows(got, fx("fx_g_expected.jsonl"))
        self.assertEqual([t["ticket_id"] for t in got], ["T1", "T2"])


class EdgeCases(Base):
    def cand(self, ask, bid, cal_p, **kw):
        row = {"schema": "x", "asof_date": "2026-12-27", "sport": "nba", "game_id": "G", "ticker": "T-D-P-1",
               "side": "no", "market": "player_points", "ask": ask, "bid": bid, "cal_p": cal_p,
               "player": "P", "is_prot": False, "tip": None, "quote_t": None}
        row.update(kw)
        return m.label_row(row)

    def test_jq_round_and_r4(self):
        self.assertEqual(m.jq_round(0.5), 1)
        self.assertEqual(m.jq_round(-0.5), -1)
        self.assertEqual(m.jq_round(2.5), 3)       # the built-in round gives 2
        self.assertEqual(m.jq_round(-2.5), -3)
        self.assertEqual(m.jq_round(2.4999), 2)
        self.assertEqual(m.r4(0.95 - 0.9), 0.05)   # raw difference is 0.04999999999999993
        self.assertEqual(m.r4(0.85 - 0.9), -0.05)
        self.assertEqual(m.r4((0.85 - 0.80)), 0.05)

    def test_alt_and_null_helpers(self):
        self.assertEqual(m.alt(0, 5), 0)
        self.assertEqual(m.alt(None, 5), 5)
        self.assertEqual(m.alt(False, 5), 5)
        self.assertTrue(m.lt_num(None, 200))
        self.assertEqual(m.sadd(None, ":", "no"), ":no")
        self.assertIsNone(m.sadd(None, None))
        self.assertEqual(m.jq_tostring(2026), "2026")
        self.assertEqual(m.jq_tostring(2026.0), "2026")
        self.assertEqual(m.jq_tostring(0.58), "0.58")
        self.assertEqual(m.jq_tostring(None), "null")

    def test_width_boundary(self):
        self.assertTrue(self.cand(0.90, 0.85, 0.88)["tight"])                 # exactly 5c
        self.assertEqual(self.cand(0.90, 0.85, 0.88)["width_c"], 5)
        r = self.cand(0.90, 0.84, 0.88)                                       # 6c
        self.assertFalse(r["tight"])
        self.assertEqual(r["label"], "NO_TIGHT_QUOTE")
        self.assertIsNone(r["p_shadow"])
        self.assertEqual(self.cand(0.90, None, 0.88)["label"], "NO_TIGHT_QUOTE")

    def test_gap_and_alert_boundaries(self):
        self.assertEqual(self.cand(0.91, 0.89, 0.95)["label"], "MODEL_HIGH")    # gap +0.05
        self.assertEqual(self.cand(0.91, 0.89, 0.9499)["label"], "AGREE")       # gap +0.0499
        self.assertEqual(self.cand(0.91, 0.89, 0.85)["label"], "MODEL_LOW")     # gap -0.05
        self.assertEqual(self.cand(0.91, 0.89, 0.8501)["label"], "AGREE")
        self.assertEqual(self.cand(0.85, 0.84, 0.90)["label"], "MODEL_ALERT")   # mid 0.845
        self.assertEqual(self.cand(0.85, 0.83, 0.8999)["label"], "MODEL_HIGH")  # model just under 0.90
        self.assertEqual(self.cand(0.86, 0.84, 0.95)["label"], "MODEL_HIGH")    # mid exactly 0.85
        self.assertEqual(self.cand(0.91, 0.89, None)["label"], "NO_MODEL")
        r = self.cand(0.85, 0.84, 0.90)
        self.assertEqual(r["p_shadow"], r["mid"])                               # never shaded

    def test_classes_and_live_flags(self):
        self.assertEqual(self.cand(0.9, 0.88, 0.9, side="yes", is_prot=True)["cls"], "PROT_YES")
        r = self.cand(0.9, 0.88, 0.9, side="yes", is_prot=False)
        self.assertEqual(r["cls"], "STD_YES")
        self.assertTrue(r["NEEDS_PROT_TWIN"])
        self.assertEqual(self.cand(0.9, 0.88, 0.9, side="yes", is_prot=None)["cls"], "YES_PROP")
        self.assertEqual(self.cand(0.9, 0.88, 0.9, market="total")["cls"], "LINE_no")
        self.assertTrue(self.cand(0.9, 0.88, 0.9, sport="ncaab")["LIVE_EXCLUDED_SPORT"])
        self.assertFalse(self.cand(0.9, 0.88, 0.9, sport="ncaaf")["LIVE_EXCLUDED_SPORT"])
        self.assertTrue(self.cand(0.9, 0.88, 0.9, sport="soccer")["LIVE_EXCLUDED_SPORT"])

    def _rows(self, n_games, per_game, player=None):
        rows = []
        for k in range(n_games):
            for j in range(per_game):
                rows.append({"d": "2026-01-01", "g": "G%d" % k, "player": player(k, j) if player else None,
                             "tight": True, "mid": 0.95, "c": 0.95, "a": 0.96, "y": 1})
        return rows

    def test_cap_ladder_and_short_slate(self):
        out = m.rank(self._rows(16, 1))
        self.assertEqual(out[0]["slip_cap_mid"], 1)
        self.assertEqual(sum(1 for r in out if r["in_top16_mid"]), 16)
        out = m.rank(self._rows(8, 2))
        self.assertEqual(out[0]["slip_cap_mid"], 2)
        self.assertEqual(sum(1 for r in out if r["cap1_mid"]), 0)
        out = m.rank(self._rows(4, 4))
        self.assertEqual(out[0]["slip_cap_mid"], 4)
        out = m.rank(self._rows(3, 5))                       # 15 legs can never make 16
        self.assertIsNone(out[0]["slip_cap_mid"])
        self.assertEqual(out[0]["slip_status_mid"], "SHORT_SLATE")
        self.assertEqual(sum(1 for r in out if r["in_top16_mid"]), 0)
        out = m.rank(self._rows(3, 6))                       # 18 legs but 3 games x cap 4 = 12
        self.assertEqual(out[0]["slip_status_mid"], "SHORT_SLATE")

    def test_ties_break_on_row_order(self):
        out = m.rank(self._rows(18, 1))
        self.assertEqual([r["seq"] for r in out if r["in_top16_mid"]], list(range(16)))
        self.assertEqual([r["rank_mid"] for r in out], list(range(1, 19)))

    def test_player_cap_fills_at_cap_two(self):
        # 9 games x 2 legs; both legs of game 0 are one player, so 17 legs are usable at cap 2
        out = m.rank(self._rows(9, 2, player=lambda k, j: "SAME" if k == 0 else "P%d_%d" % (k, j)))
        picked = [r for r in out if r["in_top16_mid"]]
        self.assertEqual(len(picked), 16)
        self.assertEqual(out[0]["slip_cap_mid"], 2)
        self.assertEqual(sum(1 for r in picked if r["player"] == "SAME"), 1)

    def test_edge_pool_needs_model_090(self):
        rows = self._rows(16, 1)
        rows[0]["c"] = 0.8999
        out = m.rank(rows)
        self.assertIsNone(out[0]["rank_edge"])
        self.assertIsNone(out[0]["slip_cap_edge"])           # 15 eligible legs: no edge slip

    def test_slip16_empty_raises_and_stake_zero(self):
        with self.assertRaises(ValueError):
            m.slip16([{"in_top16_mid": False}])
        s = m.slip16(fx("fx_b3_in.jsonl"))
        self.assertEqual(s["n"], 16)
        self.assertEqual(s["stake_usd"], 0)
        for r in m.shadow_rows(fx("fx_b2_in.jsonl")):
            self.assertEqual(r["stake_usd"], 0)
            self.assertTrue(r["shadow_only"])

    def test_iso(self):
        self.assertEqual(m.iso(1798391152), "2026-12-27T17:05:52Z")
        self.assertEqual(m.iso(1798384270), "2026-12-27T15:11:10Z")
        self.assertIsNone(m.iso(None))

    def _state(self, n):
        res = [float(i - n // 2) for i in range(n)]
        return {"asof_season": 2026, "res_pooled": res, "res_windy": res[:max(0, n - 1)], "res_calm": res}

    def _leg(self, **kw):
        leg = {"leg_id": "L", "side": "no", "threshold": 62.5, "anchor_total": 44.5, "season": 2026,
               "roof": "outdoors", "wind_mph_forecast": 15, "wind_forecast_ts": "2026-12-27T12:00:00Z",
               "ts_eval": "2026-12-27T16:00:00Z"}
        leg.update(kw)
        return leg

    def test_wind_rules(self):
        st = self._state(400)
        f = m.wind_fields([st], [self._leg()])[0]
        self.assertEqual(f["nfl_wind15"], 1)                 # 15 mph is windy
        self.assertEqual(f["wind_flag"], "WIND_PREFER_NO_OVER")
        self.assertEqual(m.wind_fields([st], [self._leg(wind_mph_forecast=14.9)])[0]["nfl_wind15"], 0)
        f = m.wind_fields([st], [self._leg(threshold=62.0)])[0]      # K exactly 17.5
        self.assertEqual(f["wind_flag"], "WIND_PREFER_NO_OVER")
        f = m.wind_fields([st], [self._leg(threshold=61.5)])[0]      # K 17.0
        self.assertIsNone(f["wind_flag"])
        f = m.wind_fields([st], [self._leg(side="yes", threshold=30.5)])[0]
        self.assertEqual(f["wind_flag"], "WIND_VETO_YES_OVER")
        f = m.wind_fields([st], [self._leg(roof="dome")])[0]
        self.assertEqual((f["nfl_wind15"], f["wind_note"], f["p_tail_wind"]), (None, "INDOOR", None))
        f = m.wind_fields([st], [self._leg(wind_forecast_ts="2026-12-27T16:00:00Z")])[0]
        self.assertEqual((f["nfl_wind15"], f["wind_note"]), (None, "FORECAST_NOT_BEFORE_EVAL"))
        f = m.wind_fields([st], [self._leg(side="yes", threshold=50.5)])[0]
        self.assertEqual((f["wind_note"], f["p_tail_pooled"]), ("NOT_TAIL", None))
        f = m.wind_fields([st], [self._leg(season=2030)])[0]
        self.assertEqual((f["wind_note"], f["wind_flag"]), ("NO_STATE", None))
        f = m.wind_fields([self._leg()], [st])               # leg before its state row
        self.assertEqual(f[0]["wind_note"], "NO_STATE")

    def test_wind_table_needs_200_games(self):
        f = m.wind_fields([self._state(200)], [self._leg()])[0]
        self.assertIsNotNone(f["p_tail_pooled"])
        self.assertIsNone(f["p_tail_wind"])                  # windy list has 199 games
        f = m.wind_fields([self._state(199)], [self._leg()])[0]
        self.assertIsNone(f["p_tail_pooled"])

    def test_claim_verdicts(self):
        base = [{"sp": "mlb", "thr": 0.58, "n": 4868, "fav_win": 0.6237, "se": 0.0069},
                {"sp": "nhl", "thr": 0.58, "n": 199, "fav_win": 0.7, "se": 0.03}]
        def v(**kw):
            c = {"claim_id": "X", "sport": "mlb", "thr": 0.58, "rate": 0.621, "n": 5986}
            c.update(kw)
            return m.claim_audit(base, [c])[0]
        self.assertEqual(v()["verdict"], "MARKET_EQUIVALENT")
        self.assertAlmostEqual(v()["z"], -0.2898, places=9)
        self.assertEqual(v(rate=0.70, n=500)["verdict"], "ABOVE_MARKET_UNVERIFIED")
        self.assertEqual(v(rate=0.55, n=2000)["verdict"], "BELOW_MARKET")
        self.assertEqual(v(n=None)["verdict"], "NO_SAMPLE_SIZE")
        self.assertEqual(v(sport="nhl")["verdict"], "NO_BASELINE")       # 199 games
        self.assertEqual(v(sport="nba")["verdict"], "NO_BASELINE")
        self.assertEqual(v(thr=0.57)["verdict"], "NO_BASELINE")          # not on the grid
        self.assertEqual(m.claim_audit([], [{"sport": "mlb", "thr": 0.58, "rate": 0.6, "n": 10}])[0]["verdict"],
                         "NO_BASELINE")

    def test_ticket_labels(self):
        self.assertEqual(m._g_label(None, 0.9), "NO_MODEL")
        self.assertEqual(m._g_label(0.95, 0.90), "MODEL_HIGH")
        self.assertEqual(m._g_label(0.9499, 0.90), "AGREE")
        self.assertEqual(m._g_label(0.85, 0.90), "MODEL_LOW")
        self.assertEqual(m._g_label(0.90, 0.84), "MODEL_ALERT")
        self.assertEqual(m._g_label(0.8999, 0.84), "MODEL_HIGH")


class Safety(unittest.TestCase):
    ALLOWED = {"__future__", "argparse", "json", "math", "sys", "datetime"}

    def test_only_stdlib_imports_and_no_io_beyond_files(self):
        path = os.path.join(HERE, "cla294_linked_claims_shadow.py")
        with open(path, "r", encoding="utf-8") as fh:
            src = fh.read()
        names = set()
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.Import):
                names.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                names.add((node.module or "").split(".")[0])
        self.assertTrue(names <= self.ALLOWED, names - self.ALLOWED)
        for banned in ("sqlite3", "socket", "subprocess", "urllib", "requests", "environ", "getenv",
                       "master.db", "pm.db", "snapshots.db"):
            self.assertNotIn(banned, src)


class GoldenRealFiles(Base):
    @unittest.skipUnless(os.path.exists(WF) and os.path.exists(TRK26), "tracked leg extracts missing")
    def test_labels_and_rank_golden(self):
        lab = m.labels(rd(WF, TRK26))
        self.assertEqual(len(lab), 8493)
        a_file = os.path.join(HERE, "a_labels_bt.jsonl")
        if os.path.exists(a_file):
            self.assertRows(lab, rd(a_file))
        rows = m.rank(lab)
        b_file = os.path.join(HERE, "b_ranked_bt.jsonl")
        if os.path.exists(b_file):
            self.assertRows(rows, rd(b_file))
        early = [r for r in rows if r["d"] < "2026-12-26"]
        for key, hits, perfect in (("cap1_mid", 204, 9), ("cap1_model", 192, 4), ("cap1_edge", 156, 0)):
            sel = [r for r in early if r[key]]
            self.assertEqual(len(sel), 208, key)
            self.assertEqual(sum(r["y"] for r in sel), hits, key)
            by = {}
            for r in sel:
                by.setdefault(r["d"], []).append(r["y"])
            self.assertEqual(len(by), 13, key)
            self.assertEqual(sum(1 for ys in by.values() if sum(ys) == len(ys)), perfect, key)
        for key, hits in (("in_top16_mid", 235), ("in_top16_model", 223), ("in_top16_edge", 187)):
            sel = [r for r in rows if r[key]]
            self.assertEqual(len(sel), 240, key)
            self.assertEqual(len(set(r["d"] for r in sel)), 15, key)
            self.assertEqual(sum(r["y"] for r in sel), hits, key)

    @unittest.skipUnless(os.path.exists(NFL_FEAT), "CLA-086 nfl_feat.jsonl missing")
    def test_wind_golden(self):
        games = rd(NFL_FEAT)
        legs = m.wind_wf(games)
        self.assertEqual(len(legs), 30360)
        self.assertEqual(len(set(r["g"] for r in legs if r["w"] == 1)), 466)
        cell = [r for r in legs if r["w"] == 1 and r["sd"] == "no_over" and r["K"] == 17.5]
        self.assertEqual(len(cell), 466)
        self.assertEqual(m.r4(sum(r["y"] for r in cell) / len(cell)), 0.9227)
        self.assertEqual(m.r4(sum(r["pp"] for r in cell) / len(cell)), 0.8815)
        st = m.wind_state(games)
        self.assertEqual([(s["asof_season"], s["n_pooled"], s["n_windy"], s["n_calm"]) for s in st],
                         [(2026, 5205, 684, 4521), (2027, 5249, 684, 4565)])
        if os.path.exists(WIND_STATE):
            self.assertRows(st, rd(WIND_STATE))

    @unittest.skipUnless(all(os.path.exists(p) for p in GAMES), "CLA-113 game tables missing")
    def test_market_baseline_golden(self):
        rows = m.market_baseline(rd(*GAMES))
        self.assertEqual(len(rows), 34)
        mlb = [r for r in rows if r["sp"] == "mlb" and r["thr"] == 0.58][0]
        self.assertEqual((mlb["n"], mlb["fav_win"]), (4868, 0.6237))
        if os.path.exists(BASELINE):
            self.assertRows(rows, rd(BASELINE))

    @unittest.skipUnless(os.path.exists(LEGS_ALL), "loss_autopsy/legs_all.jsonl missing")
    def test_ticket_audit_golden(self):
        t = m.ticket_audit(rd(LEGS_ALL))
        self.assertEqual(len(t), 177)
        self.assertEqual(sum(x["n_legs"] for x in t), 6445)
        self.assertEqual(sum(x["misses"] for x in t), 939)
        self.assertEqual(m.r4(sum(x["exp_miss_ask"] for x in t)), 855.16)
        g_file = os.path.join(HERE, "g_ticket_audit_replay.jsonl")
        if os.path.exists(g_file):
            self.assertRows(t, rd(g_file))

    @unittest.skipUnless(os.path.exists(os.path.join(HERE, "b_ranked_2026-12-27.jsonl")), "Dec 27 ranked rows missing")
    def test_dec27_shadow_rows_and_slip(self):
        rows = m.shadow_rows(rd(os.path.join(HERE, "b_ranked_2026-12-27.jsonl")))
        self.assertEqual(len(rows), 1310)
        self.assertTrue(all(r["result"] is None and r["stake_usd"] == 0 for r in rows))
        s_file = os.path.join(HERE, "shadow_legs_2026-12-27.jsonl")
        if os.path.exists(s_file):
            self.assertRows(rows, rd(s_file))
        slip = m.slip16(rows)
        self.assertEqual((slip["n"], slip["cap_used"], slip["p_all_mid"], slip["exp_miss_mid"]),
                         (16, 1, 0.5171, 0.645))
        j_file = os.path.join(HERE, "slip16_2026-12-27.json")
        if os.path.exists(j_file):
            with open(j_file, "r", encoding="utf-8") as fh:
                self.assertRows([slip], [json.load(fh)])


if __name__ == "__main__":
    unittest.main()
