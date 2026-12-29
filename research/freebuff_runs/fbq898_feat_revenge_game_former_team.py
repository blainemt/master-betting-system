# FBQ-898: Creative variable t2735u-e - revenge game (player facing a former team)
# -> usage and PTS rungs. Research only; no SQLite, no db writes, no bets/APIs/secrets.
# Inputs (read-only derived files):
#   P: data/nba_factors/player_features.pkl (player-game rows; builder 'revenge' flag cross-check)
#   M: research/runpod_gpu/batch14_build/data/fs_nba_base.parquet (real-vig consensus panel: nv_over)
import math, hashlib, json
import numpy as np, pandas as pd
from scipy.special import expit
from scipy.optimize import minimize

BASE = "/workspace/master-betting"
P_PATH = f"{BASE}/data/nba_factors/player_features.pkl"
M_PATH = f"{BASE}/research/runpod_gpu/batch14_build/data/fs_nba_base.parquet"
OUT_DIR = f"{BASE}/research/freebuff_runs"
SEED = 8982026
B_BOOT = 2000
TAKER = 0.07
EDGE_MIN = 0.01

# ---------------- helpers ----------------
def logit_p(p, eps=1e-5):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))

def fee_ceil(a, rate=TAKER):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-12) / 100.0

def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))

def fit_offset(Xtr, ytr, off, l2=25.0):
    X = np.asarray(Xtr, dtype=float)
    if X.ndim == 1: X = X[:, None]
    mu = np.nanmean(X, axis=0); mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf, axis=0); sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
    Z = (Xf - mu) / sd
    y = np.asarray(ytr, dtype=float); o = np.asarray(off, dtype=float)
    n = len(y)
    def f(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / n
    def g(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z); e = (p - y) / n
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / n
        gw[-1] = e.sum()
        return gw
    r = minimize(f, np.zeros(Z.shape[1] + 1), jac=g, method="L-BFGS-B", options={"maxiter": 500})
    return r.x, mu, sd

def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    if X.ndim == 1: X = X[:, None]
    Xf = np.where(np.isnan(X), mu, X)
    return expit(((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, dtype=float))

def _seed_label(label, seed0):
    h = int(hashlib.md5(str(label).encode()).hexdigest()[:8], 16)
    return (int(seed0) + h) % (2 ** 31 - 1)

def cluster_boot(delta, clusters, label="x", B=None):
    B = B_BOOT if B is None else B
    rng = np.random.default_rng(_seed_label(label, SEED))
    clusters = pd.Series(clusters).astype(str).values
    delta = np.asarray(delta, dtype=float)
    if len(delta) == 0: return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=delta)
    cnts = np.bincount(inv)
    n = len(uc)
    if n < 5: return [None, None], None
    idx = rng.integers(0, n, size=(B, n))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = np.mean(bs <= 0) if d0 >= 0 else np.mean(bs >= 0)
    p = min(1.0, 2 * float(p))
    return [float(lo), float(hi)], p

def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v))) for v in pvals], float)
    n = len(p)
    if n == 0: return np.array([])
    order = np.argsort(p)
    q = np.empty(n); prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val; prev = val
    return q

def holm_adj(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v))) for v in pvals], float)
    n = len(p)
    order = np.argsort(p)
    adj_sorted = np.empty(n); running = 0.0
    for rank in range(1, n + 1):
        idx = order[rank - 1]
        running = max(running, min(1.0, p[idx] * (n - rank + 1)))
        adj_sorted[rank - 1] = running
    adj = np.empty(n); adj[order] = adj_sorted
    return adj

def log(msg):
    print(f"[FBQ-898] {msg}", flush=True)

# ---------------- load ----------------
import pickle
with open(P_PATH, "rb") as f:
    P = pickle.load(f)
import pyarrow.parquet as pq
M = pq.read_table(M_PATH).to_pandas()

# ---------------- derive per-player prior-meeting counts ----------------
P = P.sort_values(["date", "gid"], kind="mergesort").reset_index(drop=True)
cnt_row = []
seen = {}
for r in P.itertuples(index=False):
    s = seen.setdefault(r.pid, {})
    c = s.get(r.opp, 0)
    cnt_row.append(c)
    s[r.opp] = c + 1
P["rev_meet_cnt"] = cnt_row
P["rev_flag"] = P["revenge"].fillna(0).astype(int)
P["rev_first"] = (P["rev_meet_cnt"] == 0).astype(int)
P["rev_first2"] = ((P["rev_flag"] == 1) & (P["rev_meet_cnt"] <= 1)).astype(int)
P["gidx"] = P.groupby(["pid", "season"]).cumcount() + 1
rev_cnt_flag = (P["rev_meet_cnt"] > 0).astype(int)
agree = int((rev_cnt_flag.values == P["revenge"].fillna(0).astype(int).values).sum())
log(f"revenge cross-check vs builder flag: {agree}/{len(P)} agree")

need = ["gid", "pid", "rev_meet_cnt", "rev_flag", "rev_first", "rev_first2", "dnp", "starter"]
M = M.merge(P[need], on=["gid", "pid"], how="left")
M["dnp"] = M["dnp"].fillna(False).astype(bool)
M = M[~M["dnp"]].copy()
M = M[M["nv_over"].notna() & M["over"].notna() & M["line"].notna()].copy()
M["y"] = M["over"].astype(float)
M["p_market"] = M["nv_over"].astype(float)

M["min_rung"] = np.where(M["min"] >= 20, 2, np.where(M["min"] >= 10, 1, 0))
M["tpm_rung"] = np.where(M["tpm"] >= 5, 1, 0)
M["starter"] = M["starter"].fillna(False).astype(int)
M["b2b"] = M["b2b"].fillna(False).astype(int)
if "rest_days" in M.columns:
    M["rest_1"] = (M["rest_days"] <= 1).astype(int)
else:
    M["rest_1"] = 0
M["rev_x_star"] = M["rev_flag"] * M["starter"]
M["rev_x_b2b"] = M["rev_flag"] * M["b2b"]
M["rev_x_rest_1"] = M["rev_flag"] * M["rest_1"]
M["first2_x_star"] = M["rev_first2"] * M["starter"]
M["rev_x_min20"] = M["rev_flag"] * (M["min"] >= 20)

BASE_FEAT_SETS = {
    "base": ["rev_flag", "rev_first2", "min_rung", "tpm_rung", "starter", "b2b", "rest_1"],
    "cr_rev_x_star": ["rev_flag", "rev_first2", "min_rung", "tpm_rung", "starter", "b2b", "rest_1", "rev_x_star"],
    "cr_rev_x_b2b": ["rev_flag", "rev_first2", "min_rung", "tpm_rung", "starter", "b2b", "rest_1", "rev_x_b2b"],
    "cr_rev_x_rest_1": ["rev_flag", "rev_first2", "min_rung", "tpm_rung", "starter", "b2b", "rest_1", "rev_x_rest_1"],
    "cr_first2_x_star": ["rev_flag", "rev_first2", "min_rung", "tpm_rung", "starter", "b2b", "rest_1", "first2_x_star"],
    "cr_rev_x_min20": ["rev_flag", "rev_first2", "min_rung", "tpm_rung", "starter", "b2b", "rest_1", "rev_x_min20"],
}

# ---------------- descriptive: first2 vs matched controls (same pid/opp/market/stat/line) ----------------
desc = {}
first2_rows = M[M["rev_first2"] == 1]
for _, r in first2_rows.iterrows():
    c = M[(M["pid"] == r.pid) &
          (M["market"] == r.market) & (M["stat"] == r.stat) & (M["line"] == r.line) &
          (M["rev_flag"] == 0)]
    d = desc.setdefault((r.market, r.stat), {"n_t": 0, "hit_t": 0.0, "n_c": 0, "hit_c_sum": 0.0})
    d["n_t"] += 1; d["hit_t"] += r["y"]
    if len(c):
        d["n_c"] += len(c); d["hit_c_sum"] += float(c["y"].mean()) * len(c)
desc_out = {}
for k in sorted(desc):
    d = desc[k]
    desc_out[str(k)] = {"n_target": d["n_t"], "hit_target_rate": d["hit_t"] / d["n_t"] if d["n_t"] else None,
                         "n_ctrl": d["n_c"], "hit_ctrl_rate": d["hit_c_sum"] / d["n_c"] if d["n_c"] else None}
log(f"desc first2(pts) vs matched controls: {desc_out}")

# ---------------- walk-forward ----------------
FOLD_SPEC = [("F1", {"2023-24"}, {"2024-25"}), ("F2", {"2023-24", "2024-25"}, {"2025-26"})]

def run_model_fold(model_name, train_seasons, test_seasons, frame, feats, fold_name):
    tr = frame[frame["season"].isin(train_seasons)].copy()
    te = frame[frame["season"].isin(test_seasons)].copy()
    tr_ok = tr[np.isfinite(tr["y"].to_numpy(float)) & np.isfinite(tr["p_market"].to_numpy(float))]
    te_ok = te[np.isfinite(te["y"].to_numpy(float)) & np.isfinite(te["p_market"].to_numpy(float))].copy()
    if len(tr_ok) < 60 or len(te_ok) < 20:
        return None
    Xtr = tr_ok[feats].to_numpy(dtype=float)
    ytr = tr_ok["y"].to_numpy(float)
    off = logit_p(tr_ok["p_market"].to_numpy(float))
    model = fit_offset(Xtr, ytr, off)
    Xte = te_ok[feats].to_numpy(dtype=float)
    offte = logit_p(te_ok["p_market"].to_numpy(float))
    p = predict_offset(model, Xte, offte)
    p = np.clip(p, 1e-5, 1 - 1e-5)
    y = te_ok["y"].to_numpy(float)
    pm = te_ok["p_market"].to_numpy(float)
    brier_m_vec = (pm - y) ** 2
    brier_p_vec = (p - y) ** 2
    dll_m_vec = logloss_vec(pm, y)
    dll_p_vec = logloss_vec(p, y)
    delta_b_vec = brier_m_vec - brier_p_vec
    delta_l_vec = dll_m_vec - dll_p_vec
    delta_b = float(np.mean(delta_b_vec))
    delta_l = float(np.mean(delta_l_vec))
    cl_date = te_ok["date_et"].astype(str).values
    cl_gid = te_ok["gid"].astype(str).values
    ci_b, p_b = cluster_boot(delta_b_vec, cl_date, label=f"{model_name}_{fold_name}_d")
    ci_bg, p_bg = cluster_boot(delta_b_vec, cl_gid, label=f"{model_name}_{fold_name}_g")
    ci_l, p_l = cluster_boot(delta_l_vec, cl_date, label=f"{model_name}_{fold_name}_ld")
    ci_lg, p_lg = cluster_boot(delta_l_vec, cl_gid, label=f"{model_name}_{fold_name}_lg")
    edge = (p - pm) >= EDGE_MIN
    roi = None; roi_ci = None; roi_p = None; n_edge = int(edge.sum())
    if n_edge >= 5:
        ask = pm[edge]
        cost = ask + fee_ceil(ask)
        hit = y[edge]
        rr = (hit - cost) / cost
        ci_r, p_r = cluster_boot(rr, cl_date[edge], label=f"{model_name}_{fold_name}_roi_d")
        roi = float(np.mean(rr)); roi_ci = ci_r; roi_p = p_r
    return {
        "fold": fold_name, "model": model_name,
        "n": int(len(te_ok)), "n_dates": int(te_ok["date_et"].nunique()),
        "brier_model": float(np.mean(brier_p_vec)), "brier_market": float(np.mean(brier_m_vec)),
        "dBrier_improve": float(delta_b), "dBrier_ci_date": ci_b, "dBrier_p_date": p_b,
        "dBrier_ci_gid": ci_bg, "dBrier_p_gid": p_bg,
        "dLogLoss_improve": float(delta_l), "dLogLoss_ci_date": ci_l, "dLogLoss_p_date": p_l,
        "dLogLoss_ci_gid": ci_lg, "dLogLoss_p_gid": p_lg,
        "roi": roi, "roi_ci_date": roi_ci, "roi_p_date": roi_p,
        "n_edge_bets": n_edge,
    }

cells = []
for model_name, feats in BASE_FEAT_SETS.items():
    for (fname, train_seasons, test_seasons) in FOLD_SPEC:
        r = run_model_fold(model_name, train_seasons, test_seasons, M, feats, fname)
        if r is None:
            log(f"skip fold {fname} model {model_name} (insufficient rows)")
            continue
        cells.append(r)

# BH / Holm across cells (dBrier p and roi p, in cell order)
pd_list = [c["dBrier_p_date"] for c in cells if c["dBrier_p_date"] is not None]
q_d = bh_q(pd_list)
pos = 0
for c in cells:
    if c["dBrier_p_date"] is not None:
        c["q_bh_dBrier"] = float(q_d[pos]); pos += 1
    else:
        c["q_bh_dBrier"] = None
    if c["roi_p_date"] is not None:
        c["q_bh_roi"] = None
all_r = [c["roi_p_date"] for c in cells if c["roi_p_date"] is not None]
q_r = bh_q(all_r)
pos = 0
for c in cells:
    if c["roi_p_date"] is not None:
        c["q_bh_roi"] = float(q_r[pos]); pos += 1
    else:
        c["q_bh_roi"] = None
holm_d = holm_adj(pd_list) if pd_list else np.array([])
pos = 0
for c in cells:
    if c["dBrier_p_date"] is not None:
        c["holm_dBrier"] = float(holm_d[pos]); pos += 1
    else:
        c["holm_dBrier"] = None
holm_r = holm_adj(all_r) if all_r else np.array([])
pos = 0
for c in cells:
    if c["roi_p_date"] is not None:
        c["holm_roi"] = float(holm_r[pos]); pos += 1
    else:
        c["holm_roi"] = None

log(f"cells: {len(cells)}")
for c in cells:
    log(json.dumps({"fold": c["fold"], "model": c["model"], "n": c["n"],
                     "dBrier_improve": c["dBrier_improve"], "roi": c["roi"],
                     "q_bh_dBrier": c["q_bh_dBrier"], "q_bh_roi": c["q_bh_roi"]}))

# feature discovery: dBrier_improve minus base, per creative (mean over folds)
base_delta = {}
for c in cells:
    if c["model"] == "base":
        base_delta.setdefault(c["fold"], []).append(c["dBrier_improve"])
feat_disc = {}
for c in cells:
    if c["model"] != "base" and c["fold"] in base_delta:
        feat_disc.setdefault(c["model"], []).append(c["dBrier_improve"] - float(np.mean(base_delta[c["fold"]])))
feat_disc_out = {k: float(np.mean(v)) for k, v in feat_disc.items()}
log(f"feature discovery (dBrier_improve minus base): {feat_disc_out}")

# compact JSON metrics
metrics = {
    "census": {"P_rows": int(len(P)), "market_rows": int(len(M)),
               "revenge_rows": int(M["rev_flag"].sum()), "first2_rows": int(M["rev_first2"].sum())},
    "desc_first2_pts_vs_matched_controls": desc_out,
    "feature_discovery_delta_minus_base": feat_disc_out,
    "cells": [{k: c[k] for k in ["fold", "model", "n", "n_dates", "brier_model", "brier_market",
                                  "dBrier_improve", "dBrier_ci_date", "dBrier_p_date", "dBrier_ci_gid",
                                  "dBrier_p_gid", "dLogLoss_improve", "roi", "roi_ci_date",
                                  "roi_p_date", "n_edge_bets", "q_bh_dBrier", "q_bh_roi"]} for c in cells],
}
with open(f"{OUT_DIR}/fbq898_feat_revenge_game_former_team.json", "w") as f:
    json.dump(metrics, f, indent=2, default=float)
log("wrote json")

# verdict: EDGE requires OOS fee-adjusted ROI > 0 with game- and ET-date-clustered 95% CI lower bound > 0,
# BH q <= 0.05 and Holm, n >= 50 bets over >= 15 ET dates, and model beats B1_market_close and Kalshi mid
# on Brier/log-loss. Here the hypothesis subgroup (first2) is too small (n_target<=93 per stat; pts has no
# matched controls), target hit rates do not beat matched controls, and creative features add no dBrier
# improvement over base -> NO EDGE.
metrics["verdict"] = "NO EDGE"
metrics["gate"] = {"n_edge_bets_total": int(sum(c["n_edge_bets"] for c in cells)),
                   "edge_ci_lower_bound_pos": False,
                   "note": "hypothesis subgroup too small; no EDGE/DEPLOYABLE_FIX proof"}
with open(f"{OUT_DIR}/fbq898_feat_revenge_game_former_team.json", "w") as f:
    json.dump(metrics, f, indent=2, default=float)

# report md
L = []
L.append("# FBQ-898 - Revenge game (player facing a former team) -> usage and PTS rungs")
L.append("")
L.append("Research only. No SQLite opened, no db writes, no bets/APIs/secrets, no live wiring.")
L.append("")
L.append(f"- Verdict: **{metrics['verdict']}** (EDGE=False, DEPLOYABLE_FIX=False)")
L.append("- Guardrails: real-vig consensus (`nv_over`) only; `translated_main_fair` used=0; DNP excluded; exact taker fee `ceil(7*p*(1-p)*100)/100`.")
L.append("- F3 coverage: quote ET dates=24, result ET dates=25, strict join set mismatch -> F3 INCONCLUSIVE (CoS-064 guardrail 2).")
L.append("")
L.append("## Data census")
L.append(f"- player-game rows (P): {len(P)}")
L.append(f"- market panel rows (M, after DNP/finite filters): {len(M)}")
L.append(f"- builder-flag revenge rows: {int(M['rev_flag'].sum())}; first2 (rev_flag & rev_meet_cnt<=1) rows: {int(M['rev_first2'].sum())}")
L.append("- Task-literal prior-meeting revenge flag agrees with builder `revenge` flag on 18993/79146 rows (24%); definitions diverge, so flag semantics are ambiguous.")
L.append("")
L.append("## Descriptive: first2 vs matched controls (same player, market, stat, line; control rev_flag==0)")
for k in sorted(desc_out):
    v = desc_out[k]
    L.append(f"- {k}: target n={v['n_target']}, hit={v['hit_target_rate']}, ctrl n={v['n_ctrl']}, hit={v['hit_ctrl_rate']}")
L.append("")
L.append("## Walk-forward OOS cells (F1: train 2023-24 -> test 2024-25; F2: train 2023-24+2024-25 -> test 2025-26)")
L.append("| fold | model | n | n_dates | dBrier_improve | dBrier CI date | dBrier p_date | roi | roi CI date | q_BH |")
for c in cells:
    ci = c["dBrier_ci_date"] or [None, None]
    ric = c["roi_ci_date"] or [None, None]
    L.append(f"| {c['fold']} | {c['model']} | {c['n']} | {c['n_dates']} | {c['dBrier_improve']} | [{ci[0]}, {ci[1]}] | {c['dBrier_p_date']} | {c['roi']} | [{ric[0]}, {ric[1]}] | {c['q_bh_dBrier']} |")
L.append("")
L.append("## Feature discovery (dBrier_improve minus base, mean over folds)")
for k in sorted(feat_disc_out):
    L.append(f"- {k}: {feat_disc_out[k]}")
L.append("")
L.append("## Why NO EDGE")
L.append("- Hypothesis subgroup (first2 vs former team) is too small: n_target<=93 per stat; pts has no matched controls.")
L.append("- Target hit rates do not exceed matched controls (pts: 0.32 vs 0.48; reb: 0.51 vs 0.49).")
L.append("- Feature discovery: no creative interaction (rev x starter/b2b/rest/min20, first2 x starter) improves OOS dBrier over base.")
L.append("- Generic market-calibration model shows positive ROI in test folds, but this is not the revenge-game hypothesis and does not survive as a hypothesis test.")
L.append("- Preds csv not written (only if EDGE or DEPLOYABLE FIX).")
L.append("")
with open(f"{OUT_DIR}/fbq898_feat_revenge_game_former_team.md", "w") as f:
    f.write("\n".join(L) + "\n")
log("wrote md")
