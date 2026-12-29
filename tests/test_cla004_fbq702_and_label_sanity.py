"""CoS-099 / CLA-004: NFL home-cover sign and evaluator label-sanity gate."""
import ast
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FB = os.path.join(ROOT, "research", "freebuff_runs")
STUDY = os.path.join(FB, "fbq702_podcast_standings_incentives_motivation_extraction.py")
sys.path.insert(0, FB)
import deployable_fix_gate as dfg  # noqa: E402
import frozen_evaluator as fe  # noqa: E402
import label_sanity as ls  # noqa: E402


@pytest.fixture(scope="module")
def study():
    """Load only the NFL functions; importing the whole study creates working directories."""
    with open(STUDY) as f:
        tree = ast.parse(f.read())
    wanted = {"am2p", "devig_pair", "logit_p", "fit_offset", "predict_offset", "logloss_vec",
              "nfl_home_cover", "run_nfl_team"}
    body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in wanted]
    from scipy.optimize import minimize
    from scipy.special import expit
    ns = {"np": np, "pd": pd, "minimize": minimize, "expit": expit,
          "cluster_boot": lambda *a, **k: ([None, None], None)}
    exec(compile(ast.Module(body=body, type_ignores=[]), STUDY, "exec"), ns)
    return ns


# Sportsbook handicap is negative for a home favorite; nflverse spread_line has the opposite sign.
@pytest.mark.parametrize("handicap,home,away,expected", [
    (-7.5, 30, 20, 1.0),
    (-7.5, 23, 20, 0.0),
    (3.5, 18, 20, 1.0),
    (3.5, 14, 20, 0.0),
    (-3.0, 23, 20, None),
    (3.0, 17, 20, None),
    (0.0, 20, 20, None),
])
def test_nfl_home_cover_truth_table(study, handicap, home, away, expected):
    spread_line = -handicap
    scalar = study["nfl_home_cover"](home, away, spread_line)
    vector = study["nfl_home_cover"](pd.Series([home]), pd.Series([away]), pd.Series([spread_line])).iloc[0]
    if expected is None:
        assert np.isnan(scalar) and np.isnan(vector)
    else:
        assert scalar == expected
        assert vector == expected


def _games():
    rows = []
    cases = [(7.5, 30, 20), (7.5, 23, 20), (-3.5, 18, 20), (-3.5, 14, 20)]
    for season in (2024, 2025):
        for i in range(120):
            line, home, away = cases[i % 4]
            rows.append(dict(game_id=f"{season}_{i}", season=season, week=1 + i % 18,
                             gameday=pd.Timestamp(f"{season}-09-01") + pd.Timedelta(days=i),
                             home_team="H", away_team="A", home_score=home, away_score=away,
                             spread_line=line, total_line=44.5, over_odds=-110, under_odds=-110,
                             home_spread_odds=-110, away_spread_odds=-110,
                             home_rest=7, away_rest=7))
    # Integer lines are excluded by the study's existing push filter.
    rows.append(dict(rows[-1], game_id="push", home_score=23, away_score=20, spread_line=3.0))
    flags = pd.DataFrame([
        dict(season=s, week=w, team=t, eliminated_proxy=0, clinched_proxy=0, locked_seed_proxy=0,
             nothing_to_play_for=0, late_season=0, win_pct_prior=0.5 + 0.01 * (w % 3))
        for s in (2024, 2025) for w in range(1, 19) for t in ("H", "A")
    ])
    return pd.DataFrame(rows), flags


def test_run_nfl_team_uses_corrected_labels_and_exports_scores(study):
    g, flags = _games()
    _, preds, d, _ = study["run_nfl_team"](g, flags)
    assert "push" not in set(d["game_id"])
    assert d["home_cover"].tolist()[:4] == [1.0, 0.0, 1.0, 0.0]
    spreads = [p for p in preds if p["market"] == "nfl_spread"]
    assert [p["outcome"] for p in spreads[:4]] == [1.0, 0.0, 1.0, 0.0]
    assert spreads[0]["nfl_spread_line"] == 7.5
    df = pd.DataFrame(preds)
    assert ls.check_prediction_labels(df, fe.resolve_columns(df))["label_sanity"] != "FAIL"


def _data(inverted=False, n=400, seed=11):
    rng = np.random.default_rng(seed)
    p = rng.uniform(0.1, 0.9, n)
    y = (rng.uniform(size=n) < p).astype(int)
    if inverted:
        y = 1 - y
    # Make the model informative even for inverted labels, so only label sanity blocks it.
    model = np.clip(0.5 + 0.8 * (y - 0.5), 0.01, 0.99)
    return pd.DataFrame({
        "outcome": y, "p_market": p, "p_model": model,
        "date": pd.date_range("2026-12-01", periods=n, freq="h").astype(str),
        "split": "test",
    })


def _nfl_main_lines(wrong=False, n=200, seed=3):
    """Main-line NFL spreads: prices near 0.5, with FBQ-702's wrong or corrected labels."""
    rng = np.random.default_rng(seed)
    line = rng.choice([-10.5, -7.5, -3.5, 3.5, 7.5, 10.5], n)
    margin = np.rint(line + rng.normal(0, 10, n))
    away = np.full(n, 30)
    home = away + margin
    y = ((margin + line) > 0) if wrong else ((margin - line) > 0)
    y = y.astype(int)
    return pd.DataFrame({
        "outcome": y,
        "p_market": rng.uniform(0.49, 0.51, n),
        "p_model": np.where(y == 1, 0.8, 0.2),
        "date": pd.date_range("2025-09-01", periods=n, freq="D").astype(str),
        "market": "nfl_spread",
        "nfl_home_score": home, "nfl_away_score": away, "nfl_spread_line": line,
    })


def _blind(tmp_path, df, extra=()):
    preds = tmp_path / "preds.csv"
    df.to_csv(preds, index=False)
    claim = tmp_path / "claim.json"
    claim.write_text(json.dumps({"n": len(df)}))
    r = subprocess.run([sys.executable, os.path.join(FB, "blind_recompute.py"),
                        "--preds", str(preds), "--claimed", str(claim),
                        "--bootstrap", "20", "--json", *extra],
                       capture_output=True, text=True)
    return r, json.loads(r.stdout)


def _deployable():
    return {
        "verdict": {"DEPLOYABLE_FIX": True},
        "f3_calibration": [{"cell": "ALL", "model": "M", "n": 400, "dates": 21,
                            "base_brier": 0.25, "delta_brier": -0.01}],
    }


def test_valid_labels_pass():
    df = _data()
    r = ls.check_label_sanity(df.p_market, df.outcome)
    assert r["label_sanity"] == "OK"
    assert r["corr"] > 0
    assert r["brier"] < r["brier_inverse"]


def test_inverted_labels_fail_with_diagnostics():
    df = _data(inverted=True)
    r = ls.check_label_sanity(df.p_market, df.outcome)
    assert r["label_sanity"] == "FAIL"
    assert r["label_sanity_code"] == "LABEL_INVERTED"
    assert r["promotion"] == "PROMOTE_BLOCKED"
    assert r["corr"] < -0.05
    for text in ("corr(p_mkt, y)=", "brier(p_mkt, y)=", "brier(1 - p_mkt, y)="):
        assert text in r["diagnostic"]


def test_synthetic_alternate_spread_sign_error(study):
    rng = np.random.default_rng(5)
    n = 600
    # Alternate lines: home handicap varies around the expected margin.
    expected_margin = 3.0
    handicap = rng.uniform(-15, 9, n)
    margin = np.rint(rng.normal(expected_margin, 10, n))
    p = 1.0 / (1.0 + np.exp(-(expected_margin + handicap) / 6.0))
    correct = study["nfl_home_cover"](pd.Series(40 + margin), pd.Series(np.full(n, 40)),
                                     pd.Series(-handicap))
    wrong = (margin - handicap > 0).astype(float)
    assert ls.check_label_sanity(p, correct)["label_sanity"] == "OK"
    assert ls.check_label_sanity(p, wrong)["label_sanity_code"] == "LABEL_INVERTED"


@pytest.mark.parametrize("n", [0, 1, 29])
def test_small_samples_are_not_flagged(n):
    p = np.linspace(0.1, 0.9, n)
    y = (p < 0.5).astype(int)
    r = ls.check_label_sanity(p, y)
    assert r["label_sanity"] == "SKIPPED"
    assert not r["checked"]


def test_low_variance_market_is_not_flagged():
    p = np.tile([0.49, 0.51], 50)
    y = np.tile([1, 0], 50)
    assert ls.check_label_sanity(p, y)["label_sanity"] == "SKIPPED"


@pytest.mark.parametrize("p,y", [
    ([0.2, 0.3], [0]),
    ([0.2] * 30, [2] * 30),
    ([float("nan")] * 30, [0] * 30),
    ([1.2] * 30, [0] * 30),
])
def test_invalid_inputs_fail_closed(p, y):
    r = ls.check_label_sanity(p, y)
    assert r["label_sanity"] == "FAIL"
    assert r["label_sanity_code"] == "LABEL_INVALID"


@pytest.mark.parametrize("inverted", [False, True])
def test_blind_recompute_enforces_gate(tmp_path, inverted):
    r, j = _blind(tmp_path, _data(inverted=inverted))
    if inverted:
        assert r.returncode == 1
        assert j["result"] == "PROMOTE_BLOCKED"
        assert j["label_sanity"] == "FAIL"
        assert j["label_sanity_code"] == "LABEL_INVERTED"
        assert any("LABEL_INVERTED" in b for b in j["blocks"])
    else:
        assert r.returncode == 0
        assert j["result"] == "PROMOTE_OK"
        assert j["label_sanity"] == "OK"


def test_blind_recompute_respects_column_overrides(tmp_path):
    df = _data(inverted=True).rename(columns={"p_market": "custom_price", "outcome": "custom_y"})
    r, j = _blind(tmp_path, df, ["--col", "p_market=custom_price", "--col", "outcome=custom_y"])
    assert r.returncode == 1
    assert j["label_sanity"] == "FAIL"


def test_cents_are_normalized():
    df = _data(inverted=True)
    df["p_market"] *= 100
    assert ls.check_prediction_labels(df, fe.resolve_columns(df))["label_sanity_code"] == "LABEL_INVERTED"
    df["outcome"] = 1 - df["outcome"]
    assert ls.check_prediction_labels(df, fe.resolve_columns(df))["label_sanity"] == "OK"


@pytest.mark.parametrize("column", ["market", "side"])
def test_inverted_subgroup_is_not_hidden_by_pooling(column):
    good = _data(n=400, seed=1)
    bad = _data(inverted=True, n=200, seed=2)
    good[column] = "a"
    bad[column] = "b"
    df = pd.concat([good, bad], ignore_index=True)
    r = ls.check_prediction_labels(df, fe.resolve_columns(df))
    assert r["label_sanity"] == "FAIL"
    assert f"{column}=b" in r["diagnostic"]


def test_training_rows_do_not_affect_blind_test_check(tmp_path):
    train = _data(inverted=True, n=100)
    train["date"] = "2026-11-01"
    train["split"] = "train"
    test = _data(n=400)
    df = pd.concat([train, test], ignore_index=True)
    preds = tmp_path / "preds.csv"
    df.to_csv(preds, index=False)
    claim = tmp_path / "claim.json"
    claim.write_text(json.dumps({"n": len(test)}))
    r = subprocess.run([sys.executable, os.path.join(FB, "blind_recompute.py"), "--preds", str(preds),
                        "--claimed", str(claim), "--bootstrap", "20", "--json"],
                       capture_output=True, text=True)
    j = json.loads(r.stdout)
    assert j["label_sanity"] == "OK", j
    assert r.returncode == 0


@pytest.mark.parametrize("wrong", [False, True])
def test_main_line_nfl_labels_verified_from_scores(tmp_path, wrong):
    df = _nfl_main_lines(wrong=wrong)
    assert df.p_market.std(ddof=0) < 0.02
    totals = _data(n=100)
    totals["market"] = "nfl_total"
    totals = totals.drop(columns=["split"])
    df = pd.concat([df, totals], ignore_index=True)
    r, j = _blind(tmp_path, df)
    if wrong:
        assert r.returncode == 1
        assert j["result"] == "PROMOTE_BLOCKED"
        assert j["label_sanity_code"] == "LABEL_INVERTED"
        assert "nfl_spread labels disagree" in j["label_check"]["diagnostic"]
    else:
        assert r.returncode == 0
        assert j["result"] == "PROMOTE_OK"
        assert j["label_check"]["nfl_spread_mismatches"] == 0


def test_incomplete_nfl_verification_columns_fail_closed():
    df = _nfl_main_lines().drop(columns=["nfl_spread_line"])
    r = ls.check_prediction_labels(df, fe.resolve_columns(df))
    assert r["label_sanity"] == "FAIL"


@pytest.mark.parametrize("inverted", [False, True])
def test_frozen_evaluator_enforces_gate(tmp_path, inverted):
    preds = tmp_path / "preds.csv"
    _data(inverted=inverted).to_csv(preds, index=False)
    log = tmp_path / "log.jsonl"
    out = tmp_path / "out.json"
    r = subprocess.run([sys.executable, os.path.join(FB, "frozen_evaluator.py"), "eval",
                        "--preds", str(preds), "--study-id", "TEST-CLA004", "--variant-id", "v",
                        "--status", "keep", "--log", str(log), "--out", str(out),
                        "--bootstrap", "20"], capture_output=True, text=True)
    result = json.loads(out.read_text())
    logged = json.loads(log.read_text().splitlines()[-1])
    if inverted:
        assert r.returncode == 1
        assert result["metrics"]["label_sanity"] == "FAIL"
        assert result["metrics"]["promotion"] == "PROMOTE_BLOCKED"
        assert logged["status"] == "discard"
        assert logged["label_sanity_code"] == "LABEL_INVERTED"
    else:
        assert r.returncode == 0
        assert result["metrics"]["label_sanity"] == "OK"
        assert logged["status"] == "keep"


@pytest.mark.parametrize("inverted", [False, True])
def test_deployable_gate_enforces_predictions(tmp_path, inverted):
    df = _data(inverted=inverted)
    study_json = _deployable()
    res = dfg.evaluate(study_json, preds=df)
    embedded = dict(study_json, predictions=df.to_dict("records"))
    res2 = dfg.evaluate(embedded)

    sp = tmp_path / "study.json"
    pp = tmp_path / "preds.csv"
    sp.write_text(json.dumps(study_json))
    df.to_csv(pp, index=False)
    cli = subprocess.run([sys.executable, os.path.join(FB, "deployable_fix_gate.py"),
                          str(sp), "--preds", str(pp), "--json"], capture_output=True, text=True)
    res3 = json.loads(cli.stdout)[0]
    for r in (res, res2, res3):
        if inverted:
            assert r["DEPLOYABLE_FIX"] is False
            assert r["rejected"] is True
            assert r["result"] == "PROMOTE_BLOCKED"
            assert r["label_sanity_code"] == "LABEL_INVERTED"
        else:
            assert r["DEPLOYABLE_FIX"] is True
            assert r["rejected"] is False
            assert r["label_sanity"] == "OK"
    assert cli.returncode == (1 if inverted else 0)


def test_deployable_gate_propagates_recorded_failure():
    df = _data(inverted=True)
    check = ls.check_label_sanity(df.p_market, df.outcome)
    s = _deployable()
    s["frozen_evaluator"] = {"label_sanity": "FAIL", "label_check": check}
    r = dfg.evaluate(s)
    assert r["rejected"] and not r["DEPLOYABLE_FIX"]
    assert r["label_sanity"] == "FAIL"


def test_deployable_gate_missing_prediction_file_fails_closed(tmp_path):
    r = dfg.evaluate(_deployable(), preds=str(tmp_path / "missing.csv"))
    assert r["rejected"] and not r["DEPLOYABLE_FIX"]
    assert r["label_sanity"] == "FAIL"


def test_deployable_gate_legacy_study_without_predictions():
    r = dfg.evaluate(_deployable())
    assert r["DEPLOYABLE_FIX"] is True
    assert r["label_sanity"] == "SKIPPED"
