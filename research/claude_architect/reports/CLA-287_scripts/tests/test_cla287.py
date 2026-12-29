"""CLA-287 parity tests. NOT EXECUTED (Python is refused in the research runner).

Asserts that the Python port cla287_handle_shadow.py reproduces the executed jq stage outputs.
Run from anywhere:  python3 -m unittest <this file>   (stdlib only; reads files, writes nothing)
"""
import json
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent
REPORTS = SCRIPTS.parent
REPO = REPORTS.parents[2]
sys.path.insert(0, str(SCRIPTS))

import cla287_handle_shadow as m  # noqa: E402

FIX = HERE / "fixtures"
C197 = REPORTS / "CLA-197_scripts"


def jl(path):
    return m.read_jsonl(path)


def close(a, b, tol=1e-9):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=0, abs_tol=tol)
    return a == b


class FixtureParity(unittest.TestCase):
    def test_s3_fixture_rows(self):
        got = m.build_shadow(jl(FIX / "s3_in.jsonl"))
        want = jl(FIX / "s3_out.jsonl")
        self.assertEqual(len(got), len(want))
        for g, w in zip(got, want):
            self.assertTrue(close(g, w), msg=f"{g['leg']}\n{g}\n{w}")

    def test_s3_fixture_semantics(self):
        rows = {r["player_key"]: r for r in m.build_shadow(jl(FIX / "s3_in.jsonl"))}
        self.assertEqual(rows["widequote"]["width_c"], 5)               # 0.95 - 0.90 float trap
        self.assertEqual(rows["widequote"]["exclusion_reason"], "quote_width_5c_plus")
        self.assertEqual(rows["latequote"]["exclusion_reason"], "quote_not_pregame")
        self.assertEqual(rows["eliaspettersson"]["ixg_status"], "ambiguous_name")
        self.assertEqual(rows["rookie"]["builder_hint"], "unknown")
        self.assertEqual(rows["flagthree"]["builder_hint"], "neutral")  # 3+ is log-only
        self.assertIs(rows["atcut"]["flag"], False)                      # strict < cut
        self.assertNotIn("KXNHLPTS-26DEC28AAABBB-BBBFFIVE13-2:no", rows["flagone"]["alt_players"])  # same game
        self.assertEqual(rows["otherday"]["alt_players"], [])           # alone on its slate
        for r in rows.values():
            self.assertEqual(r["p_leg"], r["mid"])                       # flag never moves the probability

    def test_s6_claims(self):
        box = m.box_extract(json.loads((REPO / "data/raw/grading/espn_nfl_401873147.json").read_text()))
        csv_text = (REPO / "research/discovery/x_research/ext_sim_claims_1774195640240947200.csv").read_text()
        got = m.grade_claims(m.parse_claims_csv(csv_text), box)
        want = jl(FIX / "s6_out.jsonl")
        self.assertEqual(len(got), len(want))
        for g, w in zip(got, want):
            self.assertTrue(close(g, w), msg=f"{g}\n{w}")


class FullDataParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior = m.build_ixg_prior(jl(C197 / "mp_feat.jsonl"))
        cls.s3 = jl(SCRIPTS / "s3_shadow_rows.jsonl")

    def test_s1(self):
        self.assertEqual(len(self.prior), 714)
        self.assertEqual(sum(1 for p in self.prior if p["amb"]), 1)
        self.assertEqual(sum(1 for p in self.prior if p["ixg60"] is not None and p["ixg60"] < 0.591), 314)
        want = jl(SCRIPTS / "s1_ixg_prior.jsonl")
        self.assertTrue(all(close(g, w) for g, w in zip(self.prior, want)))

    def test_s3_full(self):
        legs = ([m.normalize_hist(r) for r in jl(C197 / "nhl_legs.jsonl")]
                + [m.normalize_dec26(r) for r in jl(C197 / "nhl_dec26.jsonl")]
                + m.normalize_tracker(jl(SCRIPTS / "s2c_dec27_log.jsonl"), self.prior, "dec27", "2026-12-27"))
        got = m.build_shadow(legs)
        self.assertEqual(len(got), len(self.s3))
        for g, w in zip(got, self.s3):
            self.assertTrue(close(g, w), msg=f"{g['leg']}")

    def test_aggregates(self):
        pc = m.post_cut_groups(self.s3)
        self.assertEqual(pc["flag"], {"n": 140, "miss": 4})
        self.assertEqual(pc["other"], {"n": 288, "miss": 25})
        self.assertEqual(pc["unknown"], {"n": 35, "miss": 1})
        d27 = [r for r in self.s3 if r["src"] == "dec27"]
        self.assertEqual(sum(1 for r in d27 if r["in_universe"]), 48)
        self.assertEqual(sum(1 for r in d27 if r["builder_hint"] == "prefer"), 12)
        self.assertTrue(all(r["y"] is None for r in d27))               # no Dec 27 results opened

    def test_walk_forward(self):
        wf = m.walk_forward(self.s3)
        self.assertEqual(wf["n"], 463)
        self.assertEqual(wf["brier_mid"], 0.06086)
        self.assertEqual(wf["d_flag_vs_int"]["m"], -0.0003)
        want = json.loads((SCRIPTS / "e3_walkforward.json").read_text())
        self.assertTrue(close(wf, want, tol=2e-5))

    def test_vs_ask(self):
        va = m.vs_ask(self.s3)
        self.assertEqual((va["flag_vs_ask"]["m"], va["flag_vs_ask"]["se"]), (3.9, 1.5))
        self.assertEqual((va["other_vs_ask"]["m"], va["other_vs_ask"]["se"]), (-0.9, 1.4))
        self.assertEqual((va["flag_th2_vs_ask"]["m"], va["flag_th2_vs_ask"]["se"]), (5.2, 1.0))

    def test_registry(self):
        tracked = json.loads((REPO / "research/discovery/x_research/tracked_authors.json").read_text())
        got = m.handle_registry(tracked, jl(C197 / "posts.jsonl"), jl(SCRIPTS / "s6_claims_ledger.jsonl"))
        self.assertEqual(len(got), 8)
        mp = [r for r in got if r["handle"] == "moneypuckdotcom"][0]
        self.assertEqual(mp["posts_logged"], 4)
        self.assertEqual(sum(1 for r in got if r["registry_status"] == "blocked_unverified"), 6)
        want = jl(SCRIPTS / "s7_handle_registry.jsonl")
        self.assertTrue(all(close(g, w) for g, w in zip(got, want)))

    def test_placed(self):
        raw = jl(SCRIPTS / "s5_placed_raw.jsonl")
        got = m.placed_flag_rows(raw, self.prior)
        self.assertEqual(len(got), 781)
        u = [r for r in got if r["univ"] and r["y"] is not None]
        cnt = lambda sel: (len([r for r in u if sel(r)]), len([r for r in u if sel(r) and r["y"] == 0]))
        self.assertEqual(cnt(lambda r: r["flag"] is True), (14, 0))
        self.assertEqual(cnt(lambda r: r["flag"] is False), (38, 2))
        self.assertEqual(cnt(lambda r: r["flag"] is None), (53, 3))


if __name__ == "__main__":
    unittest.main()
