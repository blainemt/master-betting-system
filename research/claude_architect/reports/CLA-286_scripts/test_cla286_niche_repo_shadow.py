"""Unit tests for cla286_niche_repo_shadow.py.

Fixture tests compare the Python port against outputs produced by running the
saved jq stage programs inline on the fixture inputs (tests/fx_*). Run with:

    python3 -I -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-286_scripts/test_cla286_niche_repo_shadow.py

or `python3 -I test_cla286_niche_repo_shadow.py`. Not executed in the session that
wrote it (python3 was refused there).
"""

import json
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla286_niche_repo_shadow as m  # noqa: E402

TESTS = os.path.join(HERE, "tests")


def fx(name):
    return m.read_jsonl([os.path.join(TESTS, name)])


def same(a, b, path="$"):
    """Parsed-JSON equality; numbers within 1e-9; bools strict."""
    if isinstance(a, bool) or isinstance(b, bool):
        assert a is b, "%s: %r != %r" % (path, a, b)
        return
    if a is None or b is None:
        assert a is b, "%s: %r != %r" % (path, a, b)
        return
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        assert math.isclose(a, b, rel_tol=0, abs_tol=1e-9), "%s: %r != %r" % (path, a, b)
        return
    if isinstance(a, dict):
        assert isinstance(b, dict), "%s: type" % path
        assert set(a) == set(b), "%s: keys %s vs %s" % (path, sorted(a), sorted(b))
        for k in a:
            same(a[k], b[k], path + "." + k)
        return
    if isinstance(a, list):
        assert isinstance(b, list) and len(a) == len(b), "%s: list length %d vs %d" % (path, len(a), len(b) if isinstance(b, list) else -1)
        for i, (x, y) in enumerate(zip(a, b)):
            same(x, y, "%s[%d]" % (path, i))
        return
    assert a == b, "%s: %r != %r" % (path, a, b)


def placed(d, c5, a, y=1, sp="nba"):
    return {"src": "plc", "d": d, "leg": None, "sp": sp, "sd": "no", "fam": "F", "prot": c5 == "PROT_YES",
            "a": a, "y": y, "g": "G", "c5": c5}


def trk(la, lm, fa, c1, y=1):
    return {"d": "2026-12-10", "sp": "nba", "tk": "T", "sd": "no", "g": "g", "fam": "f",
            "fa": fa, "fm": fa, "c0": c1, "la": la, "lm": lm, "c1": c1, "h_last": None, "y": y}


def cand(**kw):
    base = {"leg_id": "L:no", "ticker": "L", "side": "no", "sport": "nba", "family": "F", "player": "P",
            "game_id": "1", "tip": 0, "quote_t": 0, "is_prot": False, "class5": "NO_PROP",
            "ask": 0.9, "bid": 0.89, "mid": 0.895, "width_c": 1, "cal_p": 0.9}
    base.update(kw)
    return base


class FixtureParity(unittest.TestCase):
    """Port output == jq output on the saved fixtures."""

    def test_s1_cell_state(self):
        same(m.cell_state(fx("fx_s1_in.jsonl")), fx("fx_s1_expected.jsonl"))

    def test_s2_wf_placed(self):
        recs = fx("fx_s1_expected.jsonl") + fx("fx_s1_in.jsonl")
        same(m.wf_placed(recs), fx("fx_s2_expected.jsonl"))

    def test_s4_trk_flags(self):
        same(m.trk_flags(fx("fx_s4_in.jsonl")), fx("fx_s4_expected.jsonl"))

    def test_s5_tickets(self):
        recs = fx("fx_s1_expected.jsonl") + fx("fx_s5_in.jsonl")
        same(m.tickets(recs), fx("fx_s5_expected.jsonl"))

    def test_s6_forward_seed(self):
        recs = fx("fx_s1_expected.jsonl") + fx("fx_s6_in.jsonl")
        same(m.forward_seed(recs), fx("fx_s6_expected.jsonl"))

    def test_gap_summary(self):
        with open(os.path.join(TESTS, "fx_summary_in.json")) as fh:
            rows = json.load(fh)
        with open(os.path.join(TESTS, "fx_summary_expected.json")) as fh:
            exp = json.load(fh)
        same(m.gap_summary(rows, "a", "d"), exp["cr1"])
        self.assertAlmostEqual(m.gap_summary(rows, "a", "d", cr1=False)["se_pp"], exp["cr0"]["se_pp"], places=9)
        same(m.gap_summary([r for r in rows if r["d"] == "d1"], "a", "d"), exp["single_cluster"])
        self.assertEqual(m.gap_summary([], "a", "d"), {"n": 0})


class RoundingAndJqSemantics(unittest.TestCase):
    def test_round_half_away_from_zero(self):
        self.assertEqual(m.jround(2.5), 3)
        self.assertEqual(m.jround(-2.5), -3)
        self.assertEqual(m.jround(0.5), 1)
        self.assertEqual(m.jround(1.4999999999999998), 1)
        self.assertEqual(m.jround(0.49999999999999994), 0)
        self.assertEqual(m.jround(-0.4), 0)

    def test_round_float_artifacts(self):
        # (0.85 - 0.80) * 10000 = 499.99999999999943 -> 500
        self.assertEqual(m.jround((0.85 - 0.80) * 10000) / 10000, 0.05)
        # 100 * (0.88 - 0.90) * 100 is a hair past -200 -> -200
        self.assertEqual(m.jround(100 * (0.88 - 0.90) * 100) / 100, -2.0)

    def test_null_ordering(self):
        self.assertTrue(m.jlt(None, 30))       # jq: null < 30
        self.assertFalse(m.jge(None, 0.96))    # jq: null >= 0.96 is false
        self.assertTrue(m.jlt(False, 0))
        self.assertTrue(m.jlt(5, "a"))

    def test_alt_and_add(self):
        self.assertEqual(m.alt(None, 99), 99)
        self.assertEqual(m.alt(False, 99), 99)
        self.assertEqual(m.alt(0, 99), 0)
        self.assertEqual(m.jadd(None, "|"), "|")
        self.assertIsNone(m.jsum([]))

    def test_inside_is_substring(self):
        self.assertTrue(m.jinside(["nba"], m.LIVE_SPORTS))
        self.assertFalse(m.jinside(["ncaab"], m.LIVE_SPORTS))
        self.assertFalse(m.jinside([None], m.LIVE_SPORTS))
        self.assertTrue(m.jinside(["nf"], m.LIVE_SPORTS))  # jq string containment is substring

    def test_jeq_bool_vs_number(self):
        self.assertFalse(m.jeq(True, 1))
        self.assertTrue(m.jeq(1, 1.0))


class NewCategory(unittest.TestCase):
    def _wf(self, rows):
        return m.wf_placed(m.cell_state(rows) + rows)

    def test_29_vs_30_prior_legs(self):
        rows = [placed("2026-12-01", "NO_PROP", 0.9) for _ in range(29)]
        rows += [placed("2026-12-02", "NO_PROP", 0.9), placed("2026-12-03", "NO_PROP", 0.9)]
        out = self._wf(rows)
        d2 = [r for r in out if r["d"] == "2026-12-02"][0]
        d3 = [r for r in out if r["d"] == "2026-12-03"][0]
        self.assertEqual(d2["n_prior"], 29)
        self.assertTrue(d2["NEW_CATEGORY"])
        self.assertEqual(d3["n_prior"], 30)
        self.assertFalse(d3["NEW_CATEGORY"])

    def test_prot_yes_never_new_category(self):
        out = self._wf([placed("2026-12-01", "PROT_YES", 0.95), placed("2026-12-01", "PROT_YES", 0.96)])
        self.assertTrue(all(r["NEW_CATEGORY"] is False for r in out))
        self.assertEqual([r["n_prior"] for r in out], [0, 0])

    def test_prot_floor(self):
        out = self._wf([placed("2026-12-01", "PROT_YES", 0.95), placed("2026-12-01", "PROT_YES", 0.96),
                        placed("2026-12-01", "NO_PROP", 0.97)])
        self.assertEqual([r["PROT_FLOOR_OK"] for r in out], [False, True, None])

    def test_cells_are_sport_split(self):
        rows = [placed("2026-12-01", "NO_PROP", 0.9, sp="nba") for _ in range(30)]
        rows += [placed("2026-12-02", "NO_PROP", 0.9, sp="nhl"), placed("2026-12-02", "NO_PROP", 0.9, sp="nba")]
        out = [r for r in self._wf(rows) if r["d"] == "2026-12-02"]
        self.assertEqual({r["cs"]: r["NEW_CATEGORY"] for r in out}, {"nhl|NO_PROP": True, "nba|NO_PROP": False})

    def test_trk_rows_ignored(self):
        rows = [placed("2026-12-01", "NO_PROP", 0.9), dict(placed("2026-12-01", "NO_PROP", 0.9), src="trk")]
        st = m.cell_state(rows)
        self.assertEqual([(r["asof"], r["n"]) for r in st], [("2026-12-27", 1)])


class TrackedFlags(unittest.TestCase):
    def one(self, **kw):
        return m.trk_flags([trk(**kw)])[0]

    def test_width_5c_tight_6c_wide(self):
        self.assertTrue(self.one(la=0.90, lm=0.875, fa=0.875, c1=0.88)["tight"])
        r = self.one(la=0.90, lm=0.87, fa=0.87, c1=0.88)
        self.assertFalse(r["tight"])
        self.assertIsNone(r["p_leg"])

    def test_clv_exact_minus_and_plus_2(self):
        r = self.one(la=0.89, lm=0.88, fa=0.90, c1=0.88)
        self.assertEqual((r["clv_c"], r["clv_b"], r["CLV_NEG"]), (-2.0, "neg", True))
        r = self.one(la=0.93, lm=0.92, fa=0.90, c1=0.92)
        self.assertEqual((r["clv_c"], r["clv_b"], r["CLV_NEG"]), (2.0, "pos", False))
        r = self.one(la=0.89, lm=0.8801, fa=0.90, c1=0.89)
        self.assertEqual((r["clv_c"], r["clv_b"]), (-1.99, "flat"))

    def test_null_cal_p(self):
        r = self.one(la=0.90, lm=0.895, fa=0.90, c1=None)
        self.assertIsNone(r["model_gap"])
        self.assertFalse(r["MODEL_GAP_WARN"])
        self.assertFalse(r["MODEL_GAP_WARN5"])

    def test_gap_thresholds(self):
        r = self.one(la=0.90, lm=0.895, fa=0.90, c1=0.92)
        self.assertEqual((r["model_gap"], r["MODEL_GAP_WARN"], r["MODEL_GAP_WARN5"]), (0.02, True, False))
        r = self.one(la=0.90, lm=0.895, fa=0.90, c1=0.95)
        self.assertEqual((r["MODEL_GAP_WARN"], r["MODEL_GAP_WARN5"]), (True, True))

    def test_ask_79_vs_80(self):
        self.assertFalse(self.one(la=0.79, lm=0.785, fa=0.79, c1=0.84)["MODEL_GAP_WARN"])
        r = self.one(la=0.80, lm=0.795, fa=0.80, c1=0.85)
        self.assertTrue(r["MODEL_GAP_WARN"] and r["MODEL_GAP_WARN5"])

    def test_missing_quotes_dropped(self):
        self.assertEqual(m.trk_flags([trk(la=None, lm=0.9, fa=0.9, c1=0.9), trk(la=0.9, lm=0.9, fa=None, c1=0.9)]), [])


class Tickets(unittest.TestCase):
    def test_class_mapping(self):
        self.assertEqual(m.leg_class5({"cls": "NO_CEIL", "leg": "X:no"}), "NO_PROP")
        self.assertEqual(m.leg_class5({"cls": "ML", "leg": "KXNBAGAME-X-BOS:yes"}), "LINE_yes")
        self.assertEqual(m.leg_class5({"cls": "TAIL", "leg": "KXNBATOTAL-X-250:no"}), "LINE_no")
        self.assertEqual(m.leg_class5({"cls": "PROT_YES", "leg": "X:yes"}), "PROT_YES")
        self.assertEqual(m.leg_class5({"cls": "YES_PROP", "leg": "X:yes"}), "YES_PROP")

    def test_fixture_counts(self):
        out = {t["ticket_id"]: t for t in m.tickets(fx("fx_s1_expected.jsonl") + fx("fx_s5_in.jsonl"))}
        self.assertEqual(out["FX-T-A"]["n_new_cat"], 3)
        self.assertFalse(out["FX-T-A"]["won"])
        self.assertEqual(out["FX-T-A"]["stake_usd"], 1.0)   # 1.005 * 100 = 100.49999... -> 100
        self.assertEqual(out["FX-T-B"]["n_prot_sub96"], 1)
        self.assertEqual((out["FX-T-C"]["n_new_cat"], out["FX-T-C"]["n_prot_sub96"], out["FX-T-C"]["won"]), (0, 0, True))
        self.assertEqual(out["FX-T-D"]["legs"][0]["n_prior"], 0)   # slate with no state row

    def test_null_legs_errors_like_jq(self):
        with self.assertRaises(TypeError):
            m.tickets([{"ticket_id": "x", "slate": "2026-12-01", "stake_usd": 1, "legs": None}])


class ForwardSeed(unittest.TestCase):
    STATE = [{"asof": "2026-12-27", "cs": "nba|NO_PROP", "n": 40, "nd": 5, "hits": 36, "ask_sum": 36.0, "gap_pp": 0.0},
             {"asof": "2026-12-26", "cs": "nba|YES_PROP", "n": 99, "nd": 5, "hits": 90, "ask_sum": 90.0, "gap_pp": 0.0}]

    def one(self, **kw):
        return m.forward_seed(self.STATE + [cand(**kw)])[0]

    def test_ncaab_excluded_and_new(self):
        r = self.one(sport="ncaab")
        self.assertTrue(r["LIVE_EXCLUDED_SPORT"])
        self.assertTrue(r["NEW_CATEGORY"])

    def test_prot_floor(self):
        self.assertFalse(self.one(class5="PROT_YES", side="yes", ask=0.95)["PROT_FLOOR_OK"])
        r = self.one(class5="PROT_YES", side="yes", ask=0.96)
        self.assertTrue(r["PROT_FLOOR_OK"])
        self.assertFalse(r["NEW_CATEGORY"])

    def test_width(self):
        self.assertTrue(self.one(width_c=5)["tight_quote"])
        r = self.one(width_c=6)
        self.assertEqual((r["tight_quote"], r["p_leg"], r["p_leg_src"]), (False, None, "none_wide_quote"))
        self.assertFalse(self.one(width_c=None)["tight_quote"])

    def test_yes_prop_needs_prot_twin_and_state_date(self):
        r = self.one(class5="YES_PROP", side="yes")
        self.assertTrue(r["NEEDS_PROT_TWIN"])
        self.assertTrue(r["NEW_CATEGORY"])   # the only YES_PROP state row is dated 2026-12-26, not the as-of date
        self.assertEqual(r["cell_prior_n"], 0)

    def test_model_gap_005(self):
        r = self.one(ask=0.90, cal_p=0.95)
        self.assertEqual((r["model_gap"], r["MODEL_GAP_WARN"], r["MODEL_GAP_WARN5"]), (0.05, True, True))
        self.assertEqual(r["cell_prior_n"], 40)
        self.assertFalse(r["NEW_CATEGORY"])

    def test_postmortem_fill(self):
        r = m.postmortem_fill(self.one(ask=0.90), 0.88, 1)
        self.assertEqual((r["clv_c"], r["CLV_NEG"], r["result"]), (-2.0, True, 1))
        r = m.postmortem_fill(self.one(ask=0.90), None, 0)
        self.assertEqual((r["clv_c"], r["CLV_NEG"], r["result"]), (None, None, 0))


class Safety(unittest.TestCase):
    def test_no_order_or_db_paths(self):
        with open(os.path.join(HERE, "cla286_niche_repo_shadow.py")) as fh:
            src = fh.read()
        for bad in ("sqlite3", "import kq", "from research", "urllib", "http.client", "requests", "socket"):
            self.assertNotIn(bad, src)


if __name__ == "__main__":
    unittest.main()
