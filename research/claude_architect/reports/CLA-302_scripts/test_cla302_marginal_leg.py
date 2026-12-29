#!/usr/bin/env python3
"""Unit tests for cla302_marginal_leg.py (corrected copy of the CLA-266 port).

NOT EXECUTED in the research runner (python3 is refused there). Expected values
come from ../CLA-266_scripts/tests/vectors.json and the stage_*.jsonl files in
that folder, all produced by the inline jq reference.

    python3 -I test_cla302_marginal_leg.py -v          (from this folder)

No test reads a game result. The two disk-parity classes skip when their input
files are missing.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla302_marginal_leg as m  # noqa: E402

REF = os.path.normpath(os.path.join(HERE, "..", "CLA-266_scripts"))
VECTORS = os.path.join(REF, "tests", "vectors.json")

# Values are stored at 4 decimals. A one-unit difference in the last decimal is
# 1e-4 on paper and can be a hair over 1e-4 in binary, so the tolerance is 1.5e-4.
TOL = 1.5e-4


def _repo_root():
    d = HERE
    while True:
        if os.path.isdir(os.path.join(d, "research", "claude_architect")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def diff(exp, got, tol=TOL, path=""):
    """Mismatches between an expected and a computed value; numbers within tol, the rest exact."""
    if _num(exp) and _num(got):
        return [] if abs(exp - got) <= tol else ["%s: expected %r, got %r" % (path, exp, got)]
    if isinstance(exp, dict) and isinstance(got, dict):
        out = []
        for k in exp:
            if k not in got:
                out.append("%s.%s: missing" % (path, k))
            else:
                out += diff(exp[k], got[k], tol, path + "." + k)
        return out
    if isinstance(exp, list) and isinstance(got, list):
        if len(exp) != len(got):
            return ["%s: length %d against %d" % (path, len(exp), len(got))]
        out = []
        for i, (e, g) in enumerate(zip(exp, got)):
            out += diff(e, g, tol, "%s[%d]" % (path, i))
        return out
    if exp is got or (type(exp) is type(got) and exp == got):
        return []
    return ["%s: expected %r, got %r" % (path, exp, got)]


def _jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


class RoundingTests(unittest.TestCase):
    def test_half_goes_away_from_zero(self):
        # every input below is exact in binary, so the half case is a true half
        self.assertEqual(m.jq_round(0.5, 0), 1.0)
        self.assertEqual(m.jq_round(-0.5, 0), -1.0)
        self.assertEqual(m.jq_round(2.5, 0), 3.0)       # built-in round() gives 2
        self.assertEqual(m.jq_round(0.125, 2), 0.13)    # built-in round() gives 0.12
        self.assertEqual(m.jq_round(-0.125, 2), -0.13)

    def test_just_under_half_stays_down(self):
        self.assertEqual(m.jq_round(0.49999999999999994, 0), 0.0)   # floor(x + 0.5) gives 1

    def test_none_passes_through(self):
        self.assertIsNone(m.jq_round(None))
        self.assertEqual(m.jq_round(0.91505), 0.9151)


class VectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.path.exists(VECTORS):
            raise unittest.SkipTest("CLA-266 vectors not found at %s" % VECTORS)
        with open(VECTORS) as fh:
            cls.v = json.load(fh)

    def test_constants(self):
        c = self.v["constants"]
        self.assertEqual(c["f_prior"], m.F_PRIOR)
        self.assertEqual(c["wide"], m.WIDE)
        self.assertEqual(c["maker_check_ask"], m.MAKER_CHECK_ASK)
        self.assertEqual(c["near_certain"], m.NEAR_CERTAIN)
        self.assertEqual(c["kappa_floor"], m.KAPPA_FLOOR)
        self.assertEqual(c["eff_floor"], m.EFF_FLOOR)
        self.assertEqual(c["prot_line"], m.PROT_LINE)
        self.assertEqual(c["same_game_ln"], m.SAME_GAME_LN)
        self.assertEqual(c["p_clip"], [m.P_LO, m.P_HI])

    def test_leg_features(self):
        block = self.v["leg_features"]
        self.assertEqual(len(block["input"]), 15)
        self.assertEqual(len(block["expect"]), 15)
        for inp, exp in zip(block["input"], block["expect"]):
            got = m.leg_features(inp)
            self.assertEqual(diff(exp, got, path=inp["leg"]), [])
            self.assertEqual(got["ask"], inp["ask"])        # the input fields are carried through
            self.assertEqual(got["sport"], inp["sport"])    # the caller's spelling is kept

    def test_mlb_series_are_not_all_team_legs(self):
        self.assertEqual(m.leg_class("KXMLBKS", "no"), "PLAYER_NO")
        self.assertEqual(m.leg_class("KXMLBHIT", "yes"), "PLAYER_YES_STD")
        self.assertEqual(m.leg_class("KXMLBGAME", "yes"), "TEAM_YES")
        self.assertEqual(m.leg_class("KXMLBTOTAL", "no"), "TAIL_NO")

    def test_marginal(self):
        self.assertEqual(len(self.v["marginal"]), 8)
        for case in self.v["marginal"]:
            got = m.marginal_record(case["base"], case["cand"], case["f"])
            self.assertEqual(set(got), set(case["expect"]), case["name"])
            self.assertEqual(diff(case["expect"], got, path=case["name"]), [])

    def test_marginal_golden_actions(self):
        cases = {c["name"]: c for c in self.v["marginal"]}
        want = {"M1_base4_indep": "ADD_OK", "M2_base4_same_game": "SAME_GAME_REQUOTE",
                "M3_base512_size": "SIZE_INEFFICIENT", "M5_same_player": "SAME_PLAYER",
                "M7_prot_twin_missing": "PROT_TWIN_MISSING", "M8_base512_low_floor": "ADD_OK"}
        for name, action in want.items():
            c = cases[name]
            self.assertEqual(c["expect"]["action"], action, name)       # the vector itself
            self.assertEqual(m.marginal_record(c["base"], c["cand"], c["f"])["action"], action, name)
        m7 = m.marginal_record(cases["M7_prot_twin_missing"]["base"], cases["M7_prot_twin_missing"]["cand"],
                               cases["M7_prot_twin_missing"]["f"])
        self.assertIsNone(m7["p_hat"])
        self.assertIsNone(m7["eff"])
        self.assertIsNone(m7["margin_pp"])

    def test_marginal_accepts_raw_candidate(self):
        case = self.v["marginal"][0]
        raw = {k: case["cand"][k] for k in ("leg", "ask", "bid", "series", "side", "sport", "game", "player")}
        got = m.marginal_record(case["base"], raw, case["f"])
        self.assertEqual(diff(case["expect"], got, path="raw"), [])

    def test_credit_table(self):
        self.assertEqual(len(self.v["credit"]), 6)
        for row in self.v["credit"]:
            A = 1.0 / row["posted"]
            self.assertAlmostEqual(m.credit(A, row["f"]), row["credit"], delta=TOL)
            self.assertAlmostEqual(1.0 / (A + row["f"]), row["paid_hat"], delta=TOL)
            self.assertAlmostEqual(m.loo_leg(0.92, row["posted"], row["f"])["breakeven_p"], row["be_92c"], delta=TOL)

    def test_floor_for_day(self):
        self.assertEqual(len(self.v["floor_for_day"]), 3)
        for row in self.v["floor_for_day"]:
            self.assertAlmostEqual(m.floor_for_day(row["prior"], row["same_day"]), row["expect"], delta=1e-6)

    def test_dabble_swap(self):
        cases = {c["name"]: c for c in self.v["dabble_swap"]}
        for name in ("D1_swap", "D2_keep", "D3_same_player", "D4_weakest_same_player_ok"):
            c = cases[name]
            got = m.dabble_swap(c["slip"], c["cand"])
            self.assertEqual(set(got), set(c["expect"]), name)
            self.assertEqual(diff(c["expect"], got, tol=2e-6, path=name), [])
            self.assertEqual(got["n_legs"], 16)
        c = cases["D5_fifteen_legs"]
        self.assertEqual(len(c["slip"]), 15)
        self.assertIn("error", c["expect"])     # the jq returns an error object; the port raises
        with self.assertRaises(ValueError):
            m.dabble_swap(c["slip"], c["cand"])
        with self.assertRaises(ValueError):
            m.dabble_swap(cases["D1_swap"]["slip"] + [cases["D1_swap"]["cand"]], c["cand"])


class UnitTests(unittest.TestCase):
    BASE = {"leg": "x", "series": "KXNBAREB", "side": "no", "sport": "nba", "game": "g", "player": "p"}

    def test_loo_golden_row(self):
        # first row of ../CLA-266_scripts/stage_c_loo_2026-12-26.jsonl (ask 0.93, f 0.001603).
        # base_posted is stored at 2 decimals, so the recomputed credit is 0.38396, not the stored 0.3839.
        got = m.loo_leg(0.93, 965.26, 0.001603)
        self.assertAlmostEqual(got["credit_hat"], 0.3839, delta=2e-3)
        self.assertAlmostEqual(got["gain_hat_pct"], 2.8255, delta=2e-3)
        self.assertAlmostEqual(got["naive_gain_pct"], 7.5269, delta=TOL)
        self.assertAlmostEqual(got["breakeven_p"], 0.9725, delta=2e-3)
        self.assertEqual(got["size_label"], "SIZE_INEFFICIENT")
        self.assertEqual(m.loo_leg(0.92, 5, m.F_PRIOR)["size_label"], "SIZE_OK")

    def test_loo_leg_ask_outside_unit_interval(self):
        for ask in (1.0, 0.0, 1.2):
            got = m.loo_leg(ask, 500.0, m.F_PRIOR)      # the CLA-266 port raised ZeroDivisionError at 1.0
            self.assertIsNone(got["credit_hat"])
            self.assertIsNone(got["size_label"])

    def test_label_precedence(self):
        wide_and_99 = dict(self.BASE, ask=0.99, bid=0.90)
        self.assertEqual(m.leg_features(wide_and_99)["label"], "WIDE_QUOTE")
        prot_99 = dict(self.BASE, series="KXNBAREBPROT", side="yes", ask=0.99, bid=0.98)
        self.assertEqual(m.leg_features(prot_99)["label"], "MAKER_CHECK")
        prot_wide_twin = dict(self.BASE, series="KXNBAREBPROT", side="yes", ask=0.93, bid=0.92,
                              twin_ask=0.95, twin_bid=0.80)
        self.assertEqual(m.leg_features(prot_wide_twin)["label"], "PROT_TWIN_MISSING")
        self.assertIsNone(m.leg_features(prot_wide_twin)["p_hat"])
        prot_lt90 = dict(self.BASE, series="KXNBAREBPROT", side="yes", ask=0.92, bid=0.90,
                         twin_ask=0.89, twin_bid=0.88)
        got = m.leg_features(prot_lt90)
        self.assertEqual(got["label"], "PROT_TWIN_LT90")
        self.assertAlmostEqual(got["p_hat"], 0.885, delta=1e-9)
        self.assertEqual(got["p_src"], "twin_mid")

    def test_width_slack(self):
        # a 5c quote stored with float noise is not wide; a 6c quote is
        five = dict(self.BASE, ask=0.92, bid=0.92 - 0.05000000000000004)
        self.assertNotEqual(m.leg_features(five)["label"], "WIDE_QUOTE")
        six = dict(self.BASE, ask=0.92, bid=0.86)
        self.assertEqual(m.leg_features(six)["label"], "WIDE_QUOTE")

    def test_sport_spelling(self):
        # pool and receipt legs write upper case; the ledger tables write "cbb"
        self.assertIsNone(m.leg_features(dict(self.BASE, sport="NBA", ask=0.92, bid=0.90))["kalshi_block"])
        self.assertIsNone(m.leg_features(dict(self.BASE, sport="nba", ask=0.92, bid=0.90))["kalshi_block"])
        yes_std = dict(self.BASE, side="yes", ask=0.92, bid=0.90)
        self.assertEqual(m.leg_features(dict(yes_std, sport="NFL"))["kalshi_block"], "YES_PLAYER_NEEDS_PROT")
        self.assertEqual(m.leg_features(dict(yes_std, sport="NHL"))["kalshi_block"], "YES_PLAYER_NO_PROT_SERIES")
        total = dict(self.BASE, series="KXNCAAMBTOTAL", player=None, ask=0.93, bid=0.92)
        for s in ("ncaab", "NCAAB", "cbb", "CBB"):
            self.assertEqual(m.leg_features(dict(total, sport=s))["kalshi_block"], "NCAAB_EXCLUDED", s)
        for s in ("soccer", "Tennis", "UFC", None):
            self.assertEqual(m.leg_features(dict(self.BASE, sport=s, ask=0.92, bid=0.90))["kalshi_block"],
                             "OUT_OF_SCOPE", s)
        self.assertEqual(m.leg_features(dict(self.BASE, sport="NBA", ask=0.92, bid=0.90))["sport"], "NBA")

    def test_same_player_never_add_ok(self):
        # a tighter rung of a player already on the ticket must not come back ADD_OK
        base = [m.leg_features(dict(self.BASE, leg="b1", ask=0.90, bid=0.89, game="g1", player="Star"))]
        cand = dict(self.BASE, leg="c1", ask=0.93, bid=0.92, game="g2", player="Star")
        got = m.marginal_record(base, cand)
        self.assertTrue(got["same_player"])
        self.assertEqual(got["action"], "SAME_PLAYER")
        other = dict(self.BASE, leg="c2", ask=0.93, bid=0.92, game="g2", player="Other")
        self.assertEqual(m.marginal_record(base, other)["action"], "ADD_OK")

    def test_missing_game_counts_as_same_game(self):
        # inherited from the jq (`.game == $c.game` with null on both sides): documented, not changed
        base = [m.leg_features({"leg": "b", "ask": 0.9, "bid": 0.89, "series": "KXNBAREB", "side": "no",
                                "sport": "nba", "player": "p1"})]
        cand = {"leg": "c", "ask": 0.93, "bid": 0.92, "series": "KXNBAREB", "side": "no", "sport": "nba",
                "player": "p2"}
        self.assertTrue(m.marginal_record(base, cand)["same_game"])

    def test_ticket_summary(self):
        legs = [m.leg_features({"leg": "t%d" % i, "ask": 0.9, "bid": 0.89, "series": "KXNBAREB", "side": "no",
                                "sport": "nba", "game": "g%d" % i, "player": "p%d" % i}) for i in range(16)]
        s = m.ticket_summary(legs)
        self.assertEqual(s["n_legs"], 16)
        self.assertEqual(s["legs_without_p_hat"], 0)
        self.assertFalse(s["exp_survival_is_partial"])
        self.assertAlmostEqual(s["posted"], 0.9 ** -16, delta=TOL)
        self.assertAlmostEqual(s["exp_survival"], 0.895 ** 16, delta=2e-6)
        self.assertAlmostEqual(s["paid_cap_at_eff_floor"], 0.4 / m.F_PRIOR, delta=TOL)
        self.assertLess(s["paid_hat"], s["posted"])
        prot = m.leg_features({"leg": "pr", "ask": 0.94, "bid": 0.92, "series": "KXNFLRECPROT", "side": "yes",
                               "sport": "NFL", "game": "gp", "player": "pp"})
        s2 = m.ticket_summary(legs + [prot])
        self.assertEqual(s2["legs_without_p_hat"], 1)
        self.assertTrue(s2["exp_survival_is_partial"])
        self.assertAlmostEqual(s2["exp_survival"], s["exp_survival"], delta=2e-6)   # the leg is left out

    def test_floor_for_day_even_count_median(self):
        self.assertAlmostEqual(m.floor_for_day(0.001525, [0.0006, 0.001]), (0.0008 * 2 + 0.001525) / 3, delta=1e-12)
        self.assertEqual(m.floor_for_day(0.001525, []), 0.001525)

    def test_rfq_marginal_skips_empty_quote_rows(self):
        def leg(tk, ev):
            return {"ticker": tk, "event_ticker": ev, "side": "no",
                    "yes_ask": 0.1, "yes_bid": 0.08, "no_ask": 0.92, "no_bid": 0.90}
        legs4 = [leg("KXNBAREB-26DEC26AAABBB-P%d-5" % i, "KXNBAREB-26DEC26AAABB%d" % i) for i in range(4)]
        q = [{"creator_id": "3bfc7aa4zz", "no_bid_dollars": "0.25"}]
        base = {"name": "BASE", "ts_pt": "2026-12-26T17:00:00-08:00", "legs": legs4, "quotes": q}
        empty = {"name": "BASE+x", "ts_pt": "2026-12-26T17:01:00-08:00",
                 "legs": legs4 + [leg("KXNHLGOAL-26DEC26CCCDDD-Q1-1", "KXNHLGOAL-26DEC26CCCDDD")], "quotes": []}
        full = dict(empty, name="BASE+y", quotes=[{"creator_id": "3bfc7aa4zz", "no_bid_dollars": "0.30"}])
        out = m.rfq_marginal([base, empty, full], [])
        self.assertEqual([r["name"] for r in out], ["BASE+y"])
        r = out[0]
        self.assertEqual(r["n_add"], 1)
        self.assertTrue(r["ref_present"])
        self.assertFalse(r["same_game"])
        self.assertAlmostEqual(r["best_px"], 0.70, delta=1e-9)
        # base 0.75 -> variant 0.70 with a 0.92 leg: credit = 0.75 / 0.70 * 0.92
        self.assertAlmostEqual(r["credit_time"], m.jq_round(0.75 / 0.70 * 0.92), delta=1e-9)


class DiskParityTests(unittest.TestCase):
    def test_rfq_marginal_matches_stage_a(self):
        root = _repo_root()
        stage = os.path.join(REF, "stage_a_rfq_marginal.jsonl")
        if root is None or not os.path.exists(stage):
            self.skipTest("stage A output or repo root not found")
        raw = os.path.join(root, "research", "discovery", "gb145_rfq_experiments")
        p1, p2 = os.path.join(raw, "rfq_round1_results.json"), os.path.join(raw, "rfq_round2_results.json")
        if not (os.path.exists(p1) and os.path.exists(p2)):
            self.skipTest("raw GB-145 RFQ files not found")
        with open(p1) as fa, open(p2) as fb:
            got = {r["name"]: r for r in m.rfq_marginal(json.load(fa), json.load(fb))}
        exp = _jsonl(stage)
        self.assertEqual(len(exp), 34)
        self.assertEqual(len(got), 34)
        for e in exp:
            g = got[e["name"]]
            for k in ("round", "hms", "t", "n_add", "added", "add_ask_prod", "base_posted", "n_quotes",
                      "best_px", "best_maker", "best_mult", "base_px_interp", "marginal_ratio", "naive_ratio",
                      "credit_time", "rho_base", "rho_v", "credit_drift", "ref_present", "credit_ref",
                      "same_game", "in_scope", "max_width", "max_ask", "labels"):
                self.assertEqual(diff(e[k], g[k], path=e["name"] + "." + k), [])

    def test_leg_features_match_stage_b_feed(self):
        path = os.path.join(REF, "stage_b_leg_feed_2026-12-27.jsonl")
        if not os.path.exists(path):
            self.skipTest("stage B feed not found")
        rows = _jsonl(path)
        self.assertEqual(len(rows), 787)
        for row in rows:
            feat = m.leg_features({k: row[k] for k in ("leg", "ask", "bid", "series", "side", "sport")})
            for k in ("mid", "width", "cls", "p_hat", "kappa_mid", "label", "kalshi_block", "near_certain"):
                self.assertEqual(diff(row[k], feat[k], path=row["leg"] + "." + k), [])
            self.assertEqual(diff(row["ladder"], m.ladder(feat, row["f_used"]), path=row["leg"] + ".ladder"), [])

    def test_build_feed_round_trip(self):
        # rebuild tracker-shaped rows from the saved feed (quotes only, no results) and run build_feed on them
        path = os.path.join(REF, "stage_b_leg_feed_2026-12-27.jsonl")
        if not os.path.exists(path):
            self.skipTest("stage B feed not found")
        rows = _jsonl(path)
        tracker = []
        for row in rows:
            tracker.append({
                "leg": row["leg"], "logged_at": row["asof"], "slot": row["slot"], "ticker": row["ticker"],
                "side": row["side"], "sport": row["sport"], "game_id": row["game"], "teams": row["teams"],
                "tip": row["tip"], "player": row["player"], "market": row["market"],
                "threshold": row["threshold"], "ask": row["ask"], "bid": row["bid"],
                "cal_p": row["cal_p"], "injury": row["injury"],
            })
        # an older read of the first leg at a different price, listed after the fresh one: the fresh one must win
        stale = dict(tracker[0], logged_at="2026-12-27T00:00:00-08:00", ask=0.5, bid=0.4)
        # a row with no leg key must be skipped, not crash the sort
        no_leg = dict(tracker[1])
        del no_leg["leg"]
        got = {r["leg"]: r for r in m.build_feed(tracker + [stale, no_leg])}
        self.assertEqual(len(got), 787)
        for row in rows:
            self.assertEqual(diff(row, got[row["leg"]], path=row["leg"]), [])
        self.assertEqual([r["leg"] for r in m.build_feed(tracker)], sorted(r["leg"] for r in rows))


if __name__ == "__main__":
    unittest.main()
