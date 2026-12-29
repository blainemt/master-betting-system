import copy
import unittest
from datetime import date, timedelta

import score_forward as scorer


def team_row(game, pt_day, *, y=1, score=4, decision_hour=12, settlement_hour=20,
             p=0.80, contract=None, team="T1"):
    d = date.fromisoformat(pt_day)
    return scorer.normalize_row({
        "capture_id": f"quant_eq_r2_{game}", "protected_cohort_id": "",
        "record_kind": "single_contract",
        "sport": "nhl", "market_type": "team_total", "game_id": game,
        "event_id": f"event-{game}", "contract_id": contract or f"contract-{game}",
        "team_id": team, "direction": "over", "side": "yes", "threshold": "2.5",
        "main_threshold": "1.5", "main_line_asof_at": f"{d}T{decision_hour - 1:02}:00:00-08:00",
        "decision_at": f"{d}T{decision_hour:02}:00:00-08:00",
        "tip_at": f"{d}T{decision_hour + 3:02}:00:00-08:00",
        "model_p_asof": str(p), "model_p_asof_at": f"{d}T{decision_hour - 2:02}:00:00-08:00",
        "model_version": "paper-v1", "side_ask": "0.80", "quote_side": "yes",
        "side_ask_at": f"{d}T{decision_hour - 1:02}:30:00-08:00", "ask_size": "1",
        "settled_y": str(y), "settlement_status": "binary",
        "settle_available_at": f"{d}T{settlement_hour:02}:00:00-08:00",
        "team_score": str(score),
    }, "team_totals")


def nhl_row(game, pt_day, *, home="A", away="B", home_score=3, away_score=2,
            y=1, side="yes", contract=None):
    d = date.fromisoformat(pt_day)
    return scorer.normalize_row({
        "capture_id": f"quant_eq_r2_{game}", "protected_cohort_id": "",
        "record_kind": "single_contract",
        "sport": "nhl", "market_type": "game_spread", "game_id": game,
        "event_id": f"event-{game}", "contract_id": contract or f"contract-{game}",
        "home_team": home, "away_team": away, "home_handicap": "-0.5",
        "side": side, "decision_at": f"{d}T12:00:00-08:00",
        "tip_at": f"{d}T15:00:00-08:00", "model_p_asof": "0.80",
        "model_p_asof_at": f"{d}T10:00:00-08:00", "model_version": "paper-v1",
        "side_ask": "0.80", "quote_side": side,
        "side_ask_at": f"{d}T11:00:00-08:00", "ask_size": "1",
        "settled_y": str(y), "settlement_status": "binary",
        "settle_available_at": f"{d}T20:00:00-08:00",
        "home_score": str(home_score), "away_score": str(away_score),
    }, "nhl_game_spreads")


class ChronologyTests(unittest.TestCase):
    def test_training_requires_strictly_earlier_pt_date(self):
        same_date = team_row("g_same", "2026-12-13", y=1, contract="same")
        current = team_row("g_current", "2026-12-13", y=0, contract="current")
        self.assertNotIn(same_date, scorer._prior_rows([same_date, current], current))

    def test_training_requires_settlement_before_decision(self):
        prior = team_row("g_prior", "2026-12-12", y=1, settlement_hour=23)
        current = team_row("g_current", "2026-12-13", y=0)
        prior["settle_available_at"] = current["decision_at"] + timedelta(hours=1)
        self.assertNotIn(prior, scorer._prior_rows([prior, current], current))

    def test_same_date_outcome_cannot_change_walk_forward_prediction(self):
        history = team_row("g_history", "2026-12-12", y=1)
        current_a = team_row("g_current_a", "2026-12-13", y=0, contract="a")
        same_day_b = team_row("g_same_day_b", "2026-12-13", y=1, contract="b")
        baseline = scorer.walk_forward([history, current_a], "team_totals")
        changed = copy.deepcopy(same_day_b)
        changed["settled_y"] = 0
        with_same_day = scorer.walk_forward([history, current_a, changed], "team_totals")
        p0 = next(r["candidate_p"] for r in baseline if r["contract_id"] == "a")
        p1 = next(r["candidate_p"] for r in with_same_day if r["contract_id"] == "a")
        self.assertEqual(p0, p1)

    def test_beta_binomial_formula_uses_ask_prior(self):
        current = team_row("g_current", "2026-12-13", y=0)
        prior = [team_row("g1", "2026-12-12", y=1),
                 team_row("g2", "2026-12-12", y=1)]
        p = scorer.beta_binomial_probability(current, prior)
        self.assertAlmostEqual(p, (2 + 20 * .8) / 22)

    def test_same_game_prior_rows_are_deduplicated(self):
        current = team_row("g_current", "2026-12-13", y=0)
        prior = [team_row("g1", "2026-12-12", y=1, contract="rung1"),
                 team_row("g1", "2026-12-12", y=1, contract="rung2")]
        p = scorer.beta_binomial_probability(current, prior)
        self.assertAlmostEqual(p, (1 + 20 * .8) / 21)

    def test_skellam_history_excludes_current_game_and_same_date(self):
        history = []
        for i in range(10):
            day = date(2026, 12, 12 + i).isoformat()
            home_score, away_score = (3, 1) if i % 2 == 0 else (2, 3)
            history.append(nhl_row(f"g{i}", day, home="A", away="B",
                                   home_score=home_score, away_score=away_score))
        current = nhl_row("g_current", "2026-12-23", home="A", away="B",
                          home_score=2, away_score=1)
        p0 = scorer.skellam_probability(current, scorer._prior_rows(history + [current], current))
        leaked = nhl_row("g_same_day", "2026-12-23", home="A", away="B",
                         home_score=10, away_score=0)
        p1 = scorer.skellam_probability(
            current, scorer._prior_rows(history + [current, leaked], current))
        self.assertEqual(p0, p1)
        self.assertIsNotNone(p0)

    def test_skellam_no_side_is_complement(self):
        yes = nhl_row("current", "2026-12-23", side="yes", y=1)
        no = nhl_row("current", "2026-12-23", side="no", y=0, contract="no-contract")
        history = []
        for i in range(10):
            day = date(2026, 12, 12 + i).isoformat()
            history.append(nhl_row(f"g{i}", day, home="A", away="B",
                                   home_score=3, away_score=2))
        prior_yes = scorer._prior_rows(history + [yes], yes)
        prior_no = scorer._prior_rows(history + [no], no)
        self.assertAlmostEqual(scorer.skellam_probability(yes, prior_yes)
                               + scorer.skellam_probability(no, prior_no), 1.0)


class GateTests(unittest.TestCase):
    def test_manifest_must_certify_closed_unprotected_cohort(self):
        open_manifest = {"sample_id": "quant_eq_r2_fwd_20261212",
                         "status": "open",
                         "team_totals": {"all_eligible_games_settled_or_excluded": True,
                                         "protected_cohorts_used": False}}
        with self.assertRaises(scorer.GateError):
            scorer.check_manifest(open_manifest, "team_totals")

    def test_small_sample_refuses_without_scoring(self):
        sample = [{"game_id": "g1", "pt_date": date(2026, 12, 20), "ask_size": 0}]
        with self.assertRaises(scorer.GateError):
            scorer.enforce_gates(sample, "team_totals")

    def test_future_settlement_refuses(self):
        row = team_row("g", "2026-12-20")
        before_settlement = row["settle_available_at"] - timedelta(seconds=1)
        with self.assertRaises(scorer.GateError):
            scorer.enforce_settlement_available([row], before_settlement)

    def test_protected_rows_refuse(self):
        row = team_row("g", "2026-12-20")
        row["protected_cohort_id"] = "sealed"
        with self.assertRaises(scorer.GateError):
            scorer.validate_row(row, "team_totals")

    def test_late_probability_or_quote_refuses(self):
        row = team_row("g", "2026-12-20")
        row["model_p_asof_at"] = row["decision_at"].replace(year=2027)
        with self.assertRaises(scorer.GateError):
            scorer.validate_row(row, "team_totals")

    def test_probability_band_endpoints(self):
        self.assertEqual(scorer.p_band(.70), 0)
        self.assertEqual(scorer.p_band(.90), -1)
        self.assertEqual(scorer.p_band(.69), -1)

    def test_holm_monotone_and_bounded(self):
        adjusted = scorer.holm_adjust({"a": .01, "b": .03, "c": .5})
        self.assertEqual(adjusted["a"], .03)
        self.assertEqual(adjusted["b"], .06)
        self.assertEqual(adjusted["c"], .5)


if __name__ == "__main__":
    unittest.main()
