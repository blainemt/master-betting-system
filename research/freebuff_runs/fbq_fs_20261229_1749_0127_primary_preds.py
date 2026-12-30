#!/usr/bin/env python3
"""Build temporary F3 KXNHLTOTAL OOS side-level preds for frozen_evaluator / blind_recompute.
Raw dump is deleted after eval per disk hygiene; sha256 saved separately."""
import hashlib, json, os
import numpy as np, pandas as pd

HERE = "/workspace/master-betting/research/freebuff_runs"
WORK = os.path.join(HERE, "fbq_fs_20261229_1749_0127_work")
INP = os.path.join(WORK, "inputs")
OUT = os.path.join(WORK, "evals")
os.makedirs(OUT, exist_ok=True)

f3t = pd.read_parquet(os.path.join(INP, "f3_totals_panel.parquet"))
f3t["date_et"] = f3t["date_et"].astype(str)
f3t["coach_rate_sum"] = f3t["home_coach_pull_rate"].astype(float) + f3t["away_coach_pull_rate"].astype(float)
fit_mask = f3t["date_et"] <= "2026-12-12"
oos_mask = f3t["date_et"] >= "2026-12-13"

def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))

def fit_logit(X, y, l2=1e-4, maxit=100):
    X = np.asarray(X, float); y = np.asarray(y, float)
    beta = np.zeros(X.shape[1])
    for _ in range(maxit):
        eta = np.clip(X @ beta, -30, 30)
        p = 1 / (1 + np.exp(-eta))
        g = X.T @ (y - p) - l2 * beta
        W = p * (1 - p)
        H = X.T @ (X * W[:, None]) + l2 * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        beta += step
        if np.max(np.abs(step)) < 1e-9:
            break
    return beta

y = (f3t["actual_total"] > f3t["line"]).astype(float).to_numpy()
p_mid = f3t["mid_yes"].astype(float).to_numpy()
feat = f3t["coach_rate_sum"].astype(float).to_numpy()
assert np.isfinite(feat).all() and np.isfinite(p_mid).all()
mu, sd = feat[fit_mask].mean(), feat[fit_mask].std()
zs = (feat - mu) / sd
X = np.column_stack([np.ones(len(f3t)), logit(p_mid), zs])
beta = fit_logit(X[fit_mask], y[fit_mask], l2=1e-4)
p_yes = 1 / (1 + np.exp(-np.clip(X @ beta, -30, 30)))
print("coefs", beta.tolist(), "mu", float(mu), "sd", float(sd), "fit_n", int(fit_mask.sum()))

d = f3t[oos_mask].copy()
d["p_yes"] = p_yes[oos_mask]
rows = []
for _, r in d.iterrows():
    for side_yes in [1, 0]:
        if side_yes == 1 and not bool(r["valid_yes"]):
            continue
        if side_yes == 0 and not bool(r["valid_no"]):
            continue
        ask = r["yes_ask"] if side_yes == 1 else r["no_ask"]
        hit = y[r.name] if side_yes == 1 else 1.0 - y[r.name]
        p_mod = r["p_yes"] if side_yes == 1 else 1.0 - r["p_yes"]
        p_cl = r["mid_yes"] if side_yes == 1 else 1.0 - r["mid_yes"]
        rows.append({"outcome": int(hit), "p_market": float(ask), "p_model": float(p_mod),
                     "p_close": float(p_cl), "date": str(r["date_et"]), "gid": str(r["gid"]),
                     "split": "F3_OOS", "line": float(r["line"]),
                     "side": "yes" if side_yes == 1 else "no",
                     "trigger": float(r["coach_rate_sum"])})
pred = pd.DataFrame(rows)
out_csv = os.path.join(OUT, "f3_totals_primary_preds.csv")
pred.to_csv(out_csv, index=False)
h = hashlib.sha256(open(out_csv, "rb").read()).hexdigest()
meta = {"rows": int(len(pred)), "dates": int(pred.date.nunique()), "games": int(pred.gid.nunique()),
        "sha256": h, "file": os.path.basename(out_csv),
        "variant": "F3_KXNHLTOTAL_coach_rate_sum_logistic_incremental",
        "fit": "<=2026-12-12", "oos": ">=2026-12-13",
        "coefs": beta.tolist(), "mu": float(mu), "sd": float(sd)}
json.dump(meta, open(os.path.join(OUT, "preds_sha256.json"), "w"), indent=2)
print(json.dumps(meta, indent=2))
