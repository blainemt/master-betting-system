#!/usr/bin/env python3
"""Unit tests for reb_chance_conversion.py (CLA-228).

NOT EXECUTED in the research session (Python was refused there). Every expected value under
tests/ was produced by the inline jq programs recorded in README.md, on real repo data except
for the synthetic game in tests/fixture_summary_game.json. Run from this folder:

    python3 -m unittest test_reb_chance_conversion -v

A failure means the Python port disagrees with the jq run that produced the report.
"""
import copy
import json
import unittest
from pathlib import Path

import reb_chance_conversion as rc

HERE = Path(__file__).resolve().parent
T = HERE / "tests"
TOL = 1e-9


def _json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _same(case, got, want, path="$"):
    """Recursive equality with a float tolerance."""
    if isinstance(want, bool) or isinstance(got, bool) or want is None or got is None:
        case.assertEqual(got, want, path)
    elif isinstance(want, (int, float)):
        case.assertIsInstance(got, (int, float), path)
        case.assertLessEqual(abs(got - want), TOL, "%s: %r != %r" % (path, got, want))
    elif isinstance(want, dict):
        case.assertIsInstance(got, dict, path)
        case.assertEqual(sorted(got), sorted(want), path + " keys")
        for k in want:
            _same(case, got[k], want[k], path + "." + k)
    elif isinstance(want, list):
        case.assertIsInstance(got, list, path)
        case.assertEqual(len(got), len(want), path + " length")
        for i, (g, w) in enumerate(zip(got, want)):
            _same(case, g, w, "%s[%d]" % (path, i))
    else:
        case.assertEqual(got, want, path)


class Fixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hist = rc.load_jsonl(T / "fixture_hist.jsonl")
        cls.weights = _json(HERE / "ladder_weights.json")
        cls.slate = _json(T / "fixture_slate.json")
        cls.exp_feats = rc.load_jsonl(T / "expected_features.jsonl")
        cls.exp_rows = {r["athlete_id"]: r for r in rc.load_jsonl(T / "expected_shadow_rows.jsonl")}
        cls.exp_legs = rc.load_jsonl(T / "expected_leg_views.jsonl")
        cls.rows = rc.build_shadow_rows(cls.slate, cls.hist, cls.weights, cls.slate["generated_at_utc"],
                                        pos_means=cls.slate["pos_means"])
        cls.by_id = {r["athlete_id"]: r for r in cls.rows}

    def _history(self, athlete_id, slate, rows=None):
        return rc.history_before(rows if rows is not None else self.hist, slate).get(athlete_id, [])


class TestHelpers(unittest.TestCase):
    def test_jq_round_is_half_away_from_zero(self):
        self.assertEqual(rc.jq_round(2.5), 3)
        self.assertEqual(rc.jq_round(-2.5), -3)
        self.assertEqual(rc.jq_round(0.4999), 0)
        self.assertEqual(rc.r4(-0.00889480289040802), -0.0089)
        self.assertEqual(rc.r2(33.2), 33.2)

    def test_binom_tail_exact_values(self):
        self.assertAlmostEqual(rc.binom_tail(10, 0.5, 5), 0.623046875, places=12)
        self.assertEqual(rc.binom_tail(10, 0.5, 0), 1.0)
        self.assertAlmostEqual(rc.binom_tail(5, 0.3, 6), 0.0, places=12)
        self.assertAlmostEqual(rc.binom_tail(3, 0.5, 3), 0.125, places=12)

    def test_slate_date_is_tip_minus_ten_hours(self):
        self.assertEqual(rc.slate_of("2026-12-27T20:30Z"), "2026-12-27")
        self.assertEqual(rc.slate_of("2026-12-28T02:00Z"), "2026-12-27")
        self.assertEqual(rc.slate_of("2026-12-11T01:00Z"), "2026-12-10")

    def test_region_rule(self):
        f = {"md": 7, "mu0": 6.8}
        self.assertEqual(rc.region(f, 7), "floor")
        self.assertIsNone(rc.region(f, 8))
        self.assertEqual(rc.region(f, 9), "ceil")
        self.assertEqual(rc.region(f, 15), "ceil")
        self.assertIsNone(rc.region(f, 16))


class TestNames(unittest.TestCase):
    def test_tokens_match_real_kalshi_tickers(self):
        # Right-hand sides are player tokens seen in data/real_kalshi_combos.jsonl (jersey number removed).
        self.assertEqual(rc.kalshi_tokens("OKC", "Shai Gilgeous-Alexander"), ["OKCSGILGEOUSALEXANDER"])
        self.assertEqual(rc.kalshi_tokens("IND", "Kelly Oubre Jr."), ["INDKOUBRE"])
        self.assertEqual(rc.kalshi_tokens("NY", "Karl-Anthony Towns"), ["NYKKTOWNS"])
        self.assertEqual(rc.kalshi_tokens("NO", "Zion Williamson"), ["NOPZWILLIAMSON"])
        self.assertEqual(rc.kalshi_tokens("SA", "Victor Wembanyama"), ["SASVWEMBANYAMA"])
        self.assertEqual(rc.kalshi_tokens("GS", "Brandin Podziemski"), ["GSWBPODZIEMSKI"])
        self.assertEqual(rc.kalshi_tokens("UTAH", "Lauri Markkanen"), ["UTALMARKKANEN"])

    def test_two_spellings_for_multi_word_surnames(self):
        self.assertEqual(rc.kalshi_tokens("ORL", "Tristan da Silva"), ["ORLTDASILVA", "ORLTSILVA"])
        self.assertEqual(rc.kalshi_tokens("LAC", "Yanic Konan Niederhauser"),
                         ["LACYKONANNIEDERHAUSER", "LACYNIEDERHAUSER"])

    def test_dabble_norm_and_game_code(self):
        self.assertEqual(rc.dabble_norm("Karl-Anthony Towns"), "karl anthony towns")
        self.assertEqual(rc.dabble_norm("Kelly Oubre Jr."), "kelly oubre")
        self.assertEqual(rc.dabble_norm("De'Aaron Fox"), "deaaron fox")
        self.assertEqual(rc.kalshi_game_code("2026-12-27", "BKN", "NY"), "26DEC27BKNNYK")
        self.assertEqual(rc.kalshi_game_code("2026-12-26", "POR", "WSH"), "26DEC26PORWAS")


class TestOnFloorCounter(unittest.TestCase):
    def test_synthetic_game_matches_jq_and_hand_count(self):
        game = rc.parse_espn_summary(_json(T / "fixture_summary_game.json"))
        got = {r["id"]: r for r in rc.count_on_floor(game)}
        want = rc.load_jsonl(T / "expected_onfloor_fixture.jsonl")
        self.assertEqual(sorted(got), sorted(w["id"] for w in want))
        for w in want:
            _same(self, {k: got[w["id"]][k] for k in w}, w, "$." + w["id"])
        # Hand count: h0 plays 2:00 of period 1 and all of period 2; a5 plays the last 6:00.
        self.assertEqual(got["h0"]["sec"], 840)
        self.assertEqual((got["h0"]["dc"], got["h0"]["dr"]), (3, 2))
        self.assertEqual((got["a5"]["sec"], got["a5"]["oc"], got["a5"]["orb"]), (360, 1, 1))
        self.assertNotIn("h6", got)

    def test_team_rebound_is_not_a_chance(self):
        game = rc.parse_espn_summary(_json(T / "fixture_summary_game.json"))
        rows = rc.count_on_floor(game)
        self.assertEqual(rows[0]["trb"], 1)
        self.assertEqual(rows[0]["nrb"], 4)
        self.assertEqual(sum(r["dc"] + r["oc"] for r in rows), 4 * 10)


class TestFeatures(Fixtures):
    def test_features_and_rungs_match_jq(self):
        for exp in self.exp_feats:
            h = self._history(exp["id"], exp["slate"])
            f = rc.asof_features(h, exp["pos_mean"])
            where = "%s@%s" % (exp["id"], exp["slate"])
            self.assertEqual(len([g for g in h if g["min"] > 0]), exp["n_games"], where)
            if exp["feats"] is None:
                self.assertIsNone(f, where)
                continue
            _same(self, f, exp["feats"], where)
            _same(self, rc.rung_probs(f, exp["pos"], self.weights), exp["rungs"], where + ".rungs")

    def test_fewer_than_eight_games_gives_no_features(self):
        h = self._history("2991235", "2026-12-27")
        self.assertEqual(len([g for g in h if g["min"] > 0]), 7)
        self.assertIsNone(rc.asof_features(h, self.slate["pos_means"]["C"]))

    def test_no_look_ahead(self):
        slate = "2026-12-16"
        poisoned = copy.deepcopy(self.hist)
        for r in poisoned:
            if r["d"] >= slate:
                r["reb"] += 50
                r["dr"] += 50
                r["dc"] += 500
                r["min"] = 48
        pm = [e for e in self.exp_feats if e["id"] == "3136195" and e["slate"] == slate][0]["pos_mean"]
        clean = rc.asof_features(self._history("3136195", slate), pm)
        dirty = rc.asof_features(self._history("3136195", slate, poisoned), pm)
        self.assertEqual(clean, dirty)
        self.assertLess(clean["last"], slate)

    def test_miss_cause_matches_jq_and_sums_to_gap(self):
        checked = 0
        for exp in self.exp_feats:
            mc = exp.get("miss_cause")
            if mc is None:
                continue
            f = rc.asof_features(self._history(exp["id"], exp["slate"]), exp["pos_mean"])
            got = rc.miss_cause(f, mc["sec"], mc["chances"], mc["reb"])
            for k in ("gap", "minutes", "chance_volume", "conversion"):
                self.assertAlmostEqual(got[k], mc[k], places=9)
            self.assertAlmostEqual(got["minutes"] + got["chance_volume"] + got["conversion"], got["gap"], places=9)
            self.assertIn(got["lead_cause"], ("minutes", "chance_volume", "conversion"))
            checked += 1
        self.assertEqual(checked, 2)


class TestShadowRows(Fixtures):
    def test_rows_match_the_real_feed(self):
        self.assertEqual(sorted(self.by_id), sorted(self.exp_rows))
        for athlete_id, want in self.exp_rows.items():
            _same(self, self.by_id[athlete_id], want, "$." + athlete_id)

    def test_statuses(self):
        self.assertEqual(self.by_id["3136195"]["status"], "STALE_HISTORY")
        self.assertEqual(self.by_id["2991235"]["status"], "HISTORY_LT_8")
        self.assertEqual(self.by_id["4683860"]["status"], "NO_HISTORY")
        self.assertEqual(self.by_id["2991235"]["rungs"], [])
        self.assertIsNone(self.by_id["4683860"]["features"])

    def test_shadow_invariants(self):
        for r in self.rows:
            self.assertEqual(r["schema_version"], "cla228.nba01.v1")
            self.assertIs(r["promoted"], False)
            self.assertEqual(r["action"], "NONE")
            self.assertEqual(r["leg_adjust_pp"], 0)
            self.assertEqual(r["max_stake_change_usd"], 0)
            self.assertLess(r["generated_at_utc"][0:16], r["tip_utc"][0:16])
            for g in r["rungs"]:
                self.assertTrue(0.0 < g["bcl_yes"] < 1.0)
                if g["p_ref_yes"] is not None:
                    self.assertAlmostEqual(g["p_ref_yes"] + g["p_ref_no"], 1.0, places=3)

    def test_ladder_is_monotone_inside_a_region(self):
        for r in self.rows:
            for reg in ("floor", "ceil"):
                ps = [g["p_ref_yes"] for g in r["rungs"] if g["region"] == reg]
                self.assertEqual(ps, sorted(ps, reverse=True))

    def test_tipped_games_are_dropped(self):
        late = rc._ts("2026-12-27T21:00Z")
        rows = rc.build_shadow_rows(self.slate, self.hist, self.weights, "2026-12-27T21:00:00Z",
                                    pos_means=self.slate["pos_means"], now_ts=late)
        self.assertEqual([r["athlete_id"] for r in rows], ["3136195"])


class TestLegViews(Fixtures):
    def test_leg_views_match_jq(self):
        self.assertEqual(len(self.exp_legs), 7)
        for want in self.exp_legs:
            got = rc.leg_view(self.by_id[want["athlete_id"]], want["side"], want["rung"], want["ask"])
            _same(self, got, want, "$.%s.%s%d" % (want["athlete_id"], want["side"], want["rung"]))

    def test_flags_need_a_quote_of_ninety_or_more(self):
        row = self.by_id["4684740"]
        self.assertTrue(rc.leg_view(row, "yes", 4, 0.92)["conv_hot_top"])
        self.assertFalse(rc.leg_view(row, "yes", 4, 0.89)["conv_hot_top"])
        self.assertFalse(rc.leg_view(row, "no", 12, 0.95)["conv_hot_top"])
        towns = self.by_id["3136195"]
        self.assertTrue(rc.leg_view(towns, "no", 16, 0.93)["bcl_disagree"])
        self.assertFalse(rc.leg_view(towns, "no", 16, 0.89)["bcl_disagree"])

    def test_match_row_by_ticker(self):
        hit = rc.match_row(self.rows, "KXNBAREBPROT-26DEC27BKNNYK-NYKKTOWNS32-8")
        self.assertEqual(hit["athlete_id"], "3136195")
        self.assertEqual(rc.match_row(self.rows, "KXNBAREB-26DEC27BKNNYK-NYKKTOWNSPF-8")["athlete_id"], "3136195")
        self.assertIsNone(rc.match_row(self.rows, "KXNBAREB-26DEC27OKCHOU-NYKKTOWNS32-8"))
        self.assertIsNone(rc.match_row(self.rows, "not-a-ticker"))
        t = rc.parse_ticker("KXNBAREBPROT-26DEC27BKNNYK-NYKKTOWNS32-8")
        self.assertEqual((t["is_prot"], t["rung"], t["game_code"]), (True, 8, "26DEC27BKNNYK"))


class TestWeights(unittest.TestCase):
    def test_weight_file_shape(self):
        w = _json(HERE / "ladder_weights.json")
        self.assertEqual(len(w["floor"]), 8)
        self.assertEqual(len(w["ceil"]), 8)
        self.assertEqual(w["fit_through"], "2026-12-25")


if __name__ == "__main__":
    unittest.main()
