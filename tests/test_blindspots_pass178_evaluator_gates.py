"""Blindspots Pass 178 (Dec 25 2026): blind PROMOTE_OK edge check + tightened DEPLOYABLE_FIX gate.

1. blind_recompute.py (the "frozen_evaluator --blind" check) must not emit PROMOTE_OK when the
   recomputed brier_skill_vs_market <= 0 (FBQ-561: -0.00012541, roi_post_fee -3.24%).
2. deployable_fix_gate.py must reject DEPLOYABLE_FIX when F3 calibration loses to the Kalshi mid,
   has 0 passing F3 cells, or beats only the non-market Gaussian strawman B1_cont_GLM.
"""
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FB = os.path.join(ROOT, "research", "freebuff_runs")
BLIND = os.path.join(FB, "blind_recompute.py")
sys.path.insert(0, FB)
import deployable_fix_gate as dfg  # noqa: E402


def _preds(path, skill, n=3000, seed=7):
    """Write an OOS prediction table whose model is better (skill>0) or worse (skill<0) than market."""
    rng = np.random.default_rng(seed)
    pm = rng.uniform(0.2, 0.8, n)
    y = (rng.uniform(size=n) < pm).astype(int)
    if skill > 0:
        pmod = np.clip(pm + 0.15 * (y - pm), 0.01, 0.99)  # shrink toward the outcome
    else:
        pmod = np.clip(pm + rng.normal(0, 0.05, n), 0.01, 0.99)  # pure noise around the market
    dates = pd.date_range("2026-12-01", periods=n, freq="20min").astype(str)
    pd.DataFrame({"outcome": y, "p_market": pm, "p_model": pmod, "date": dates}).to_csv(path, index=False)


def _run_blind(tmp_path, skill):
    preds = str(tmp_path / "preds.csv")
    _preds(preds, skill)
    sys.path.insert(0, FB)
    import frozen_evaluator as fe
    m = fe.evaluate(fe.load_table(preds), fe.resolve_columns(fe.load_table(preds)), B=100)
    claim = tmp_path / "claim.json"
    claim.write_text(json.dumps({"frozen_eval_claim": {
        "n": m["n"], "brier_model": m["brier_model"], "brier_market": m["brier_market"],
        "brier_skill_vs_market": m["brier_skill_vs_market"], "roi_post_fee": m["roi_post_fee"]}}))
    r = subprocess.run([sys.executable, BLIND, "--preds", preds, "--claimed", str(claim),
                        "--claims-path", "frozen_eval_claim", "--tol", "0.01", "--min-n", "40",
                        "--bootstrap", "100", "--json"], capture_output=True, text=True)
    return m, r, json.loads(r.stdout)


def test_blind_negative_skill_is_not_promote_ok(tmp_path):
    m, r, j = _run_blind(tmp_path, skill=-1)
    assert m["brier_skill_vs_market"] < 0
    assert j["blocks"] == []  # claims reproduce: this is the FBQ-561 situation
    assert j["reproduction_ok"] is True
    assert j["result"] != "PROMOTE_OK"
    assert j["result"] == "REPRO_OK_NO_EDGE"
    assert j["promotion_edge"] == "FAIL"
    assert r.returncode == 0  # reproduction contract unchanged for rc readers


def test_blind_fbq561_skill_value_is_not_promote_ok(tmp_path):
    # FBQ-561 frozen metrics: brier_model 0.16118478 vs brier_market 0.16116457 -> skill -0.00012541
    skill = 1 - 0.16118478 / 0.16116457
    assert skill == pytest.approx(-0.00012541, abs=1e-7)
    m, r, j = _run_blind(tmp_path, skill=-1)
    assert j["result"] != "PROMOTE_OK"


def test_blind_zero_skill_is_not_promote_ok(tmp_path):
    # model identical to market -> skill exactly 0 (FBQ-517 frozen skill 0.0)
    preds = tmp_path / "same.csv"
    _preds(str(preds), skill=-1)
    d = pd.read_csv(preds)
    d["p_model"] = d["p_market"]
    d.to_csv(preds, index=False)
    claim = tmp_path / "c.json"
    claim.write_text(json.dumps({"n": len(d)}))
    r = subprocess.run([sys.executable, BLIND, "--preds", str(preds), "--claimed", str(claim), "--json"],
                       capture_output=True, text=True)
    j = json.loads(r.stdout)
    assert j["brier_skill_vs_market"] == pytest.approx(0.0)
    assert j["result"] == "REPRO_OK_NO_EDGE"


def test_blind_positive_skill_still_promote_ok(tmp_path):
    m, r, j = _run_blind(tmp_path, skill=+1)
    assert m["brier_skill_vs_market"] > 0
    assert j["result"] == "PROMOTE_OK"
    assert j["promotion_edge"] == "PASS"
    assert r.returncode == 0


def test_blind_mismatch_still_blocked(tmp_path):
    preds = str(tmp_path / "preds.csv")
    _preds(preds, skill=+1)
    claim = tmp_path / "bad.json"
    claim.write_text(json.dumps({"n": 3000, "brier": 0.99}))
    r = subprocess.run([sys.executable, BLIND, "--preds", preds, "--claimed", str(claim), "--json"],
                       capture_output=True, text=True)
    j = json.loads(r.stdout)
    assert j["result"] == "PROMOTE_BLOCKED"
    assert r.returncode == 1


# ---------------------------------------------------------------- DEPLOYABLE_FIX gate

def _fbq561_like(all_delta=0.000011, passing=False):
    cells = [
        {"cell": "ALL", "model": "KELLY_MLP_MKT", "n": 103419, "dates": 21, "base_brier": 0.161165,
         "model_brier": 0.161165 + all_delta, "delta_brier": all_delta},
        {"cell": "MID_35_65", "model": "KELLY_MLP_MKT", "n": 29123, "dates": 21, "base_brier": 0.17,
         "model_brier": 0.17004, "delta_brier": 0.00004},
    ]
    tests = [
        {"part": "f3_calib", "cell": "ALL", "model": "KELLY_MLP_MKT", "metric": "delta_brier",
         "cluster": c, "point": all_delta, "bh_q": 0.85 if all_delta >= 0 else 0.01, "dates": 21}
        for c in ("gid", "date")
    ]
    if passing:
        tests += [{"part": "f3_calib", "cell": "ALL", "model": "KELLY_MLP_MKT", "metric": "delta_brier",
                   "cluster": c, "point": all_delta, "bh_q": 0.01, "dates": 21} for c in ()]
    return {"verdict": {"verdict": "DEPLOYABLE FIX", "DEPLOYABLE_FIX": True,
                        "hist_pass_cells": [{"model": "KELLY_MLP_MKT", "group": "POOLED_ALL"}]},
            "f3_calibration": cells, "tests": tests}


def test_deployable_false_when_f3_all_loses_to_kalshi_mid():
    res = dfg.evaluate(_fbq561_like(all_delta=0.000011))
    assert res["claimed_DEPLOYABLE_FIX"] is True
    assert res["DEPLOYABLE_FIX"] is False
    assert res["rejected"] is True
    assert any("loses to Kalshi mid" in r for r in res["reasons"])


def test_deployable_false_when_zero_passing_f3_cells_even_if_tiny_negative():
    s = _fbq561_like(all_delta=-0.000002)
    # negative point estimate but BH q far above 0.05 -> not a passing cell
    for t in s["tests"]:
        t["bh_q"] = 0.93
    res = dfg.evaluate(s)
    assert res["DEPLOYABLE_FIX"] is False
    assert res["f3_mid_passing_cells"] == []


def test_deployable_false_when_no_f3_vs_mid_evidence():
    res = dfg.evaluate({"gates": {"DEPLOYABLE_FIX": True}})
    assert res["DEPLOYABLE_FIX"] is False
    assert res["rejected"] is True


def _slq061_like(mid_delta_sign=+1):
    rows = []
    tests = []
    for sport, stat, bm, bg, mid in (("NBA", "tpm", 0.15263, 0.15389, 0.14887),
                                     ("NBA", "ast", 0.13331, 0.13453, 0.12943),
                                     ("NHL", "points", 0.22013, 0.22326, 0.20920)):
        model_b = bm if mid_delta_sign > 0 else mid - 0.004
        rows.append({"sport": sport, "stat": stat, "n_days": 16, "brier_CMP_GLM": model_b,
                     "brier_Gauss_GLM": bg, "brier_mid": mid})
        for base, delta in (("B1_cont_GLM", model_b - bg), ("B1_mid", model_b - mid)):
            for cl in ("gid", "date"):
                tests.append({"kind": "score_f3", "id": "F3|%s|%s|CMP_GLM|brier|%s|%s" % (sport, stat, base, cl),
                              "delta": delta, "q_bh": 0.01 if delta < 0 else 0.02, "n_days": 16,
                              "extra": {"sport": sport, "stat": stat, "metric": "brier", "baseline": base}})
    return {"verdict": "DEPLOYABLE FIX",
            "gates": {"EDGE": False, "DEPLOYABLE_FIX": True, "calibration_fix_hits": 1},
            "f3_calibration": rows, "tests": tests}


def test_deployable_false_when_beats_only_gaussian_strawman():
    res = dfg.evaluate(_slq061_like(mid_delta_sign=+1))
    assert res["claimed_DEPLOYABLE_FIX"] is True
    assert res["DEPLOYABLE_FIX"] is False
    assert any("strawman" in r for r in res["reasons"])


def test_deployable_true_when_genuinely_beats_kalshi_mid_on_f3():
    res = dfg.evaluate(_fbq561_like(all_delta=-0.0015))
    assert res["DEPLOYABLE_FIX"] is True
    assert res["rejected"] is False
    assert len(res["f3_mid_passing_cells"]) >= 1


def test_deployable_true_when_series_beat_kalshi_mid():
    res = dfg.evaluate(_slq061_like(mid_delta_sign=-1))
    assert res["DEPLOYABLE_FIX"] is True


@pytest.mark.parametrize("fname", [
    "fbq561_ml_direct_differentiable_fee_adjusted_kelly_loss.json",
    "fbq569_strat_fbq561_kelly_mlp_slq061_1c_fee_cliff_combos_rollover.json",
    "slq061_fbq462_discrete_point_mass_rung_selection_1c_fee_cliff_combos_rollovers.json",
    "fbq462_fbq457_c3_discrete_point_mass_low_count_yes_locks.json",
    "fbq517_cos075_ap20261224_2020_marquee_retail_flow_toxicity.json",
])
def test_real_pass178_studies_rejected(fname):
    p = os.path.join(FB, fname)
    if not os.path.exists(p):
        pytest.skip("study artifact missing")
    with open(p) as f:
        res = dfg.evaluate(json.load(f))
    assert res["claimed_DEPLOYABLE_FIX"] is True
    assert res["DEPLOYABLE_FIX"] is False
