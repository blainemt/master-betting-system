"""Round 552 Agent37 worker: full-season multi-season walk-forward test of a
training-only scalar logit shift correcting closing no-vig main-line over-bias
on the NBA/NFL/NHL bookmaker-close prop panels.

Challenger (registered): p_cal = sigmoid(logit(p_raw) + delta_sport), one delta
per sport fitted by training-only binomial MLE on earlier seasons.
Baseline: raw closed no-vig main-line over probability p_raw.

Runs off-box (CoS-108). Reads nba_panel.csv / nfl_panel.csv / nhl_panel.csv
from AGENT37_INPUT_DIR, writes shard_<i>.json to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

EPS = 1e-6
FOLDS = {
    "nba": [(1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"])],
    "nfl": [(1, "2024", ["2023"]), (2, "2025", ["2023", "2024"])],
    "nhl": [(1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"]),
            (3, "2026-27", ["2023-24", "2024-25", "2025-26"])],
}


def eta_of(p: np.ndarray) -> np.ndarray:
    pc = np.clip(p, EPS, 1.0 - EPS)
    return logit(pc)


def fit_shift(p: np.ndarray, y: np.ndarray) -> dict:
    """1-D binomial MLE for delta in p = sigmoid(logit(p_raw) + delta)."""
    eta = eta_of(p)
    yf = y.astype(float)

    def fun(d):
        z = eta + d
        # softplus(z) - y z, computed stably
        sp = np.where(z > 0, z + np.log1p(np.exp(-z)), np.log1p(np.exp(z)))
        return float(np.sum(sp - yf * z))

    def grad(d):
        return float(np.sum(expit(eta + d) - yf))

    def hess(d):
        s = expit(eta + d)
        return float(np.sum(s * (1.0 - s)))

    d = 0.0
    n_iter = 0
    converged = False
    for n_iter in range(1, 101):
        g = grad(d)
        if abs(g) < 1e-10:
            converged = True
            break
        h = hess(d)
        if h <= 0:
            break
        step = g / h
        # damped Newton to keep |step| sane
        d_new = d - step
        if d_new > 3.0:
            d_new = 3.0
        if d_new < -3.0:
            d_new = -3.0
        if abs(d_new - d) < 1e-13:
            d = d_new
            converged = abs(grad(d)) < 1e-8
            break
        d = d_new
    return dict(delta=float(d), grad=float(grad(d)), nll=float(fun(d)),
                n=int(len(y)), converged=bool(converged), n_iter=int(n_iter))


def fit_platt(p: np.ndarray, y: np.ndarray) -> dict:
    """Unpenalized 2-param logistic recalibration p = sigmoid(a + b*logit(p))."""
    eta = eta_of(p)
    yf = y.astype(float)

    def fun(ab):
        z = ab[0] + ab[1] * eta
        sp = np.where(z > 0, z + np.log1p(np.exp(-z)), np.log1p(np.exp(z)))
        return float(np.sum(sp - yf * z)) + 1e-9 * (ab[0] ** 2 + (ab[1] - 1.0) ** 2)

    def grad(ab):
        z = ab[0] + ab[1] * eta
        r = expit(z) - yf
        return np.array([float(r.sum()) + 2e-9 * ab[0],
                         float((r * eta).sum()) + 2e-9 * (ab[1] - 1.0)])

    res = minimize(fun, x0=np.array([0.0, 1.0]), jac=grad, method="L-BFGS-B",
                   bounds=[(-10.0, 10.0), (-10.0, 10.0)],
                   options={"maxiter": 500, "ftol": 1e-14, "gtol": 1e-10})
    return dict(a=float(res.x[0]), b=float(res.x[1]), nll=float(res.fun),
                n=int(len(y)), success=bool(res.success))


def find_input(in_dir: Path, name: str) -> Path:
    p = in_dir / name
    if p.exists():
        return p
    cand = list(in_dir.rglob(name))
    assert cand, f"{name} not found in {in_dir}"
    return cand[0]


def main():
    t0 = time.time()
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    shard = int(os.environ.get("AGENT37_SHARD_INDEX", "0"))
    nshard = int(os.environ.get("AGENT37_SHARD_COUNT", "1"))

    out = {"shard": shard, "nshard": nshard, "fits": {}, "rows": {}, "diag": {}}
    for sport in ("nba", "nfl", "nhl"):
        d = pd.read_csv(find_input(IN, f"{sport}_panel.csv"), dtype={"gid": str, "pid": str, "season": str, "market": str})
        d["p_raw"] = d["p_raw"].astype(float)
        d["y"] = d["y"].astype(int)
        assert d["p_raw"].notna().all() and d["y"].notna().all()
        assert ((d["p_raw"] > 0) & (d["p_raw"] < 1)).all()
        assert d["gid"].notna().all() and d["pid"].notna().all()
        assert not d.duplicated(["gid", "pid", "market"]).any()
        fits = {}
        frames = []
        diag = {"clip_rows_logit": 0, "max_grad": 0.0, "platt_fail": 0}
        for fold_id, test_season, train_seasons in FOLDS[sport]:
            train = d[d["season"].isin(train_seasons)]
            test = d[d["season"] == test_season].sort_values(["gid", "pid", "market"]).reset_index(drop=True)
            assert len(set(train["gid"]) & set(test["gid"])) == 0
            p_tr = train["p_raw"].to_numpy(float)
            y_tr = train["y"].to_numpy(int)
            diag["clip_rows_logit"] += int(np.sum((p_tr < EPS) | (p_tr > 1 - EPS)))
            fs = fit_shift(p_tr, y_tr)
            fp = fit_platt(p_tr, y_tr)
            diag["max_grad"] = max(diag["max_grad"], abs(fs["grad"]))
            if not fp["success"]:
                diag["platt_fail"] += 1
            fits[fold_id] = dict(
                fold=fold_id, test_season=str(test_season),
                train_seasons=[str(s) for s in train_seasons],
                train_n=int(len(train)), test_n=int(len(test)),
                delta=fs["delta"], grad=fs["grad"], converged=fs["converged"],
                n_iter=fs["n_iter"], platt_a=fp["a"], platt_b=fp["b"],
                platt_success=fp["success"],
            )
            # per-market delta (descriptive)
            pm = {}
            for mk, g in train.groupby("market"):
                pm[str(mk)] = fit_shift(g["p_raw"].to_numpy(float), g["y"].to_numpy(int))["delta"]
            fits[fold_id]["delta_by_market"] = pm
            test = test.copy()
            test["fold"] = fold_id
            frames.append(test)
        test_all = pd.concat(frames, ignore_index=True)
        rows = []
        for fold_id, g in test_all.groupby("fold", sort=True):
            f = fits[fold_id]
            p = g["p_raw"].to_numpy(float)
            y = g["y"].to_numpy(int)
            eta = eta_of(p)
            p_cal = expit(eta + f["delta"])
            p_platt = expit(f["platt_a"] + f["platt_b"] * eta)
            b_raw = (p - y) ** 2
            b_cal = (p_cal - y) ** 2
            b_platt = (p_platt - y) ** 2
            l_raw = -(y * np.log(np.clip(p, EPS, 1.0)) + (1 - y) * np.log(np.clip(1 - p, EPS, 1.0)))
            l_cal = -(y * np.log(np.clip(p_cal, EPS, 1.0)) + (1 - y) * np.log(np.clip(1 - p_cal, EPS, 1.0)))
            for r in range(len(g)):
                rows.append(dict(
                    fold=int(fold_id), gid=str(g["gid"].iloc[r]), pid=str(g["pid"].iloc[r]), market=str(g["market"].iloc[r]),
                    season=str(g["season"].iloc[r]), p_raw=float(p[r]), y=int(y[r]),
                    p_cal=float(p_cal[r]), p_platt=float(p_platt[r]),
                    brier_raw=float(b_raw[r]), brier_cal=float(b_cal[r]),
                    brier_platt=float(b_platt[r]),
                    ll_raw=float(l_raw[r]), ll_cal=float(l_cal[r]),
                ))
        out["fits"][sport] = fits
        out["rows"][sport] = rows
        out["diag"][sport] = diag
        print(f"shard {shard} {sport}: test rows {len(rows)} fits folds {len(fits)}", flush=True)

    out["elapsed_sec"] = round(time.time() - t0, 2)
    name = f"shard_{shard:02d}.json"
    (OUT / name).write_text(json.dumps(out))
    print(f"shard {shard}: wrote {name} elapsed={out['elapsed_sec']}s", flush=True)


if __name__ == "__main__":
    main()
