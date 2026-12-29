#!/usr/bin/env python3
"""Unit tests for ybc_shadow.py (CLA-226, catalog NFL-10).

NOT EXECUTED in the session that wrote it (python3 was refused). Every expected value below is
either hand arithmetic shown in the comment or an output of the jq programs in README.md, which
did run (tests/expected_*.jsonl, shadow_nfl10_2026w16.jsonl, ref_pl_pbp26.jsonl).

Run:  python3 -m unittest test_ybc_shadow -v     (from this folder)
"""
import json
import os
import unittest

import ybc_shadow as yb

HERE = os.path.dirname(os.path.abspath(__file__))


def jl(name):
    with open(os.path.join(HERE, name)) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def close(a, b, tol=1.01e-4):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


class LineYards(unittest.TestCase):
    def test_weights(self):
        # losses x1.2, 0-4 x1, 5-10 x0.5, beyond 10 x0
        got = [yb.line_yards(y) for y in (-3, 0, 2, 4, 5, 10, 11, 25)]
        for g, e in zip(got, (-3.6, 0, 2, 4, 4.5, 7, 7, 7)):
            self.assertAlmostEqual(g, e, places=9)


class Parser(unittest.TestCase):
    def test_plain(self):
        r = yb.parse_espn_rush("(Shotgun) A.Back left guard to LAR 45 for 1 yard (D.Tackler).")
        self.assertEqual((r["n"], r["y"], r["kneel"], r["scr"], r["pen"]), ("A.Back", 1, False, False, False))

    def test_no_gain_and_loss(self):
        self.assertEqual(yb.parse_espn_rush("A.Back up the middle to LAR 44 for no gain (D.Tackler).")["y"], 0)
        self.assertEqual(yb.parse_espn_rush("A.Back left end to LAR 47 for -3 yards (D.Tackler).")["y"], -3)

    def test_eligible_prefix_is_not_the_rusher(self):
        r = yb.parse_espn_rush("L.Lineman reported in as eligible.  A.Back left end to LAR 47 for -3 yards (D.Tackler).")
        self.assertEqual(r["n"], "A.Back")

    def test_penalty_keeps_text_yards(self):
        r = yb.parse_espn_rush("B.Runner right tackle to WAS 30 for 12 yards (S.Safety).PENALTY on LAR-O.Guard, "
                               "Offensive Holding, 10 yards, enforced at WAS 38.")
        self.assertEqual((r["y"], r["pen"]), (12, True))

    def test_reversed_uses_final_ruling(self):
        r = yb.parse_espn_rush("(Shotgun) Q.Passer scrambles right guard to WAS 1 for 6 yards (C.Phillips).Los Angeles "
                               "challenged the short of the goal line ruling, and the play was REVERSED.(Shotgun) "
                               "Q.Passer scrambles right guard for 7 yards, TOUCHDOWN.")
        self.assertEqual((r["n"], r["y"], r["scr"], r["rev"]), ("Q.Passer", 7, True, True))

    def test_kneel_direct_snap_and_names(self):
        self.assertTrue(yb.parse_espn_rush("Q.Passer kneels to WAS 48 for -1 yards.")["kneel"])
        self.assertEqual(yb.parse_espn_rush("Direct snap to A.Back.  A.Back up the middle to LAR 30 for 10 yards.")["n"], "A.Back")
        self.assertEqual(yb.parse_espn_rush("A.St. Brown right end to LAR 20 for 5 yards (X.Why).")["n"], "A.St. Brown")
        self.assertEqual(yb.parse_espn_rush("D.O'Neil up the middle to WAS 35 for 4 yards (M.Mike).")["n"], "D.O'Neil")

    def test_fixture_matches_jq(self):
        with open(os.path.join(HERE, "tests", "fixture_plays.json")) as fh:
            got = yb.carries_from_espn_summary(json.load(fh))
        exp = jl("tests/expected_carries.jsonl")
        self.assertEqual(len(got), len(exp))                     # 11 rows: the pass is skipped, the duplicate stays
        for g, e in zip(got, exp):
            for k in ("eid", "play", "g", "w", "tm", "opp", "n", "y", "sy", "td", "kneel", "scr", "pen", "rev"):
                self.assertEqual(g[k], e[k], (k, e["play"]))

    def test_aggregate_matches_jq(self):
        got = yb.aggregate_player_games(jl("tests/expected_carries.jsonl"))
        exp = jl("tests/expected_pg.jsonl")
        self.assertEqual(len(got), 4)                            # scramble and kneel dropped, duplicate p11 counted once
        for g, e in zip(got, exp):
            for k in ("g", "tm", "sn", "car", "yds", "stuff", "tfl", "p4", "x10", "pen"):
                self.assertEqual(g[k], e[k], (k, e["sn"]))
            self.assertAlmostEqual(g["ly"], e["ly"], places=6)
        back = [r for r in got if r["sn"] == "A.Back"][0]
        self.assertEqual((back["car"], back["yds"], back["stuff"]), (4, 8, 2))   # 1, 0, -3, 10
        self.assertAlmostEqual(back["ly"], 4.4, places=6)                        # 1 + 0 - 3.6 + 7


class AsOf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = jl("tests/fixture_pgc.jsonl")
        cls.pg = [r for r in rows if r["src"] == "pgc"]
        cls.tg = [r for r in rows if r["src"] == "tgt"]
        cls.exp = {r["id"]: r for r in jl("tests/expected_asof.jsonl")}

    def test_all_targets_match_jq(self):
        keys = ("games_prior", "last_week", "carries_std", "stuff_rate", "stuff_rate_shrunk", "league_stuff_rate",
                "line_yards_att", "open_field_yards_att", "window8_carries", "ybc_att8", "yac_att8", "ybc_share8")
        for t in self.tg:
            f = yb.asof_features(self.pg, t["pid"], t["s"], t["w"])
            e = self.exp[t["id"]]
            for k in keys:
                self.assertTrue(close(f[k], e[k]), (t["id"], k, f[k], e[k]))
            for k in ("ybc_src", "bucket", "tier"):
                self.assertEqual(f[k], e[k], (t["id"], k))

    def test_strictly_prior(self):
        # week 4 target must ignore weeks 4 and 5: 30 carries, 7 stuffs
        f = yb.asof_features(self.pg, "00-0000001", 2099, 4)
        self.assertEqual(f["carries_std"], 30)
        self.assertTrue(close(f["stuff_rate"], 0.2333))
        self.assertTrue(close(f["ybc_att8"], 1.5))               # (12 + 18 + 15) / 30
        self.assertTrue(close(f["ybc_share8"], 0.3782))          # 45 / 119

    def test_thin_below_30_carries(self):
        f = yb.asof_features(self.pg, "00-0000001", 2099, 3)     # 20 carries
        self.assertIsNone(f["stuff_rate"])
        self.assertEqual((f["bucket"], f["tier"], f["ybc_src"]), ("thin", "none", "none"))

    def test_window_drops_old_games(self):
        f = yb.asof_features(self.pg, "00-0000003", 2099, 11)    # last 8 games are weeks 3-10
        self.assertEqual(f["window8_carries"], 40)
        self.assertTrue(close(f["ybc_att8"], 1.0))               # 4.8 if weeks 1-2 leaked in
        self.assertTrue(close(f["stuff_rate"], 0.2))             # season to date: 10 / 50

    def test_missing_exact_column_falls_back(self):
        f = yb.asof_features(self.pg, "00-0000002", 2099, 5)
        self.assertIsNone(f["ybc_att8"])
        self.assertEqual((f["tier"], f["bucket"]), ("playlevel_twin", "clean"))   # 8 / 60 = 0.1333

    def test_unknown_player(self):
        f = yb.asof_features(self.pg, "00-0000009", 2099, 4)
        self.assertEqual((f["carries_std"], f["bucket"]), (0, "thin"))
        self.assertIsNone(f["stuff_rate_shrunk"])

    def test_bucket_boundaries(self):
        self.assertEqual([yb.bucket(x) for x in (None, 0.1499, 0.15, 0.1999, 0.20, 0.31)],
                         ["thin", "clean", "mid", "mid", "veto", "veto"])


class ConsumerKeys(unittest.TestCase):
    def test_dabble_norm(self):
        self.assertEqual(yb.dabble_norm("Tyrone Tracy Jr."), "tyrone tracy")
        self.assertEqual(yb.dabble_norm("Kenneth Walker III"), "kenneth walker")
        self.assertEqual(yb.dabble_norm("Amon-Ra St. Brown"), "amon ra st brown")

    def test_kalshi_code_and_event(self):
        self.assertEqual(yb.kalshi_code("Kenneth Walker III", "KC"), "KCKWALKER")     # ticker KCKWALKER9
        self.assertEqual(yb.kalshi_code("Rhamondre Stevenson", "NE"), "NERSTEVENSON")  # ticker NERSTEVENSON38
        self.assertEqual(yb.kalshi_code("Travis Etienne Jr.", "JAX"), "JACTETIENNE")
        self.assertEqual(yb.kalshi_event("2026-12-27", "JAX", "DAL"), "26DEC27JACDAL")
        self.assertEqual(yb.kalshi_event("2026-12-25", "LA", "SEA"), "26DEC25LARSEA")


class RealFiles(unittest.TestCase):
    """Golden values from the 2026-12-27 jq run. Skipped when the extracts are not present."""

    def setUp(self):
        for f in ("pg_carry.jsonl", "ref_pl_pbp26.jsonl", "shadow_nfl10_2026w16.jsonl"):
            if not os.path.exists(os.path.join(HERE, f)):
                self.skipTest(f + " missing")

    def test_parity_with_cla136_table(self):
        # jq result: 1,064 rows, carries equal on all, largest stuff-rate difference 0
        pg = [r for r in jl("pg_carry.jsonl") if r["tier"] == "pbp"]
        ref = jl("ref_pl_pbp26.jsonl")
        self.assertEqual(len(ref), 1064)
        with_feat = 0
        for r in ref:
            h = [x for x in pg if x["pid"] == r["pid"] and x["w"] < r["w"]]
            car = sum(x["car"] for x in h)
            self.assertEqual(car, r["c_car"])
            if car >= 30:
                with_feat += 1
                self.assertAlmostEqual(sum(x["stuff"] for x in h) / car, r["pl_stuff"], places=12)
                self.assertAlmostEqual(sum(x["ly"] for x in h) / car, r["pl_ly"], places=9)
            else:
                self.assertIsNone(r["pl_stuff"])
        self.assertEqual(with_feat, 523)

    def test_shadow_feed_invariants(self):
        rows = jl("shadow_nfl10_2026w16.jsonl")
        self.assertEqual(len(rows), 43)
        self.assertEqual(len({(r["game_id"], r["player_id"]) for r in rows}), 43)
        for r in rows:
            self.assertEqual(r["schema_version"], yb.SCHEMA)
            self.assertEqual((r["promoted"], r["action"], r["leg_adjust_pp"], r["max_stake_change_usd"]),
                             (False, "NONE", 0.0, 0))
            self.assertLess(r["asof_through_week"], r["week"])
            self.assertLess(r["generated_at_utc"], r["kickoff_utc"])
            self.assertTrue(r["market"]["series_yes_prot"].endswith("PROT"))
            self.assertIn(r["consumers"]["prebet_audit"]["status"], ("PASS", "FLAG", "UNVERIFIED"))
            self.assertEqual(r["consumers"]["parlay_builder"]["shadow_action"] == "SWITCH_PLAYER", r["bucket"] == "veto")
            self.assertIsNone(r["features"]["ybc_att8"])
        counts = {}
        for r in rows:
            counts[r["bucket"]] = counts.get(r["bucket"], 0) + 1
        self.assertEqual(counts, {"clean": 8, "mid": 20, "thin": 3, "veto": 12})

    def test_shadow_features_recomputed(self):
        pg = [r for r in jl("pg_carry.jsonl") if r.get("pos") in ("RB", "FB") and r["w"] < 16]
        for r in jl("shadow_nfl10_2026w16.jsonl"):
            f = yb.asof_features(pg, r["player_id"], 2026, 16)
            for k in ("carries_std", "stuff_rate", "stuff_rate_shrunk", "line_yards_att", "open_field_yards_att"):
                self.assertTrue(close(f[k], r["features"][k]), (r["player_name"], k, f[k], r["features"][k]))
            self.assertEqual(f["bucket"], r["bucket"])

    def test_golden_player(self):
        row = [r for r in jl("shadow_nfl10_2026w16.jsonl") if r["player_name"] == "Ashton Jeanty"][0]
        self.assertEqual(row["features"]["carries_std"], 178)
        self.assertTrue(close(row["features"]["stuff_rate"], 0.2697))
        self.assertTrue(close(row["features"]["stuff_rate_shrunk"], 0.2519))
        self.assertIn("STUFF_VETO", row["flags"])

    def test_audit_note(self):
        rows = {(r["game_id"], r["player_id"]): r for r in jl("shadow_nfl10_2026w16.jsonl")}
        row = [r for r in rows.values() if r["bucket"] == "veto"][0]
        leg = {"sport": "NFL", "series": "KXNFLRSHYDSPROT", "side": "yes", "game_id": row["game_id"], "player_id": row["player_id"]}
        self.assertEqual(yb.audit_note(leg, rows)["status"], "FLAG")
        self.assertIn("standing_rule", yb.audit_note(dict(leg, series="KXNFLRSHYDS"), rows))   # YES leg off *PROT
        self.assertIsNone(yb.audit_note(dict(leg, side="no"), rows))                          # NO ceilings: no note
        self.assertEqual(yb.audit_note(dict(leg, player_id="x"), rows)["status"], "UNVERIFIED")


if __name__ == "__main__":
    unittest.main()
