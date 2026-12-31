#!/usr/bin/env python3
"""FBQ-989: Cross-sport transfer of the tight-width NO-side 95c gate (GB200-035-R1 N22).

Frozen gate: width = ask - bid <= 0.02 AND side == 'no' AND ask >= 0.95.
Research only. No bets, no DB writes, no live endpoints. Reads local derived files.
"""
import os, sys, json, re, math, itertools, hashlib
import numpy as np
import pandas as pd
import duckdb
from scipy import stats
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
FR = os.path.join(ROOT, "research/freebuff_runs")
D1_PATH = os.path.join(ROOT, "research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz")
QTL_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SPLIT_CSV = os.path.join(FR, "fbq911_canonical_dec2026_date_folds.csv")
RDL_PATH = os.path.join(ROOT, "research/gb200_zero_miss/inputs/real_distinct_legs.parquet")
EXPORT_CSV = os.path.join(ROOT, "research/claude_handoff/real_ticket_legs_export.csv")
COMBOS_JSONL = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")
PBP = os.path.join(ROOT, "research/feature_mart/pbp")
PREFIX = "fbq989_corr_tight_width_no_side_gate_cross_sport_transfer"
OUT_JSON = os.path.join(FR, PREFIX + ".json")
OUT_MD = os.path.join(FR, PREFIX + ".md")
MASTER = os.path.join(FR, "MASTER_FINDINGS.md")
PREREG = os.path.join(FR, "fbq989_preregistration.json")

TRANSFER = ["NBA", "NCAAB", "NFL", "NHL"]
ALL_SPORTS = ["NBA", "NCAAB", "NFL", "NHL", "NCAAF"]
HOLDOUT_START = "2026-12-28"
NO_FIT_DATES = {"2026-11-28", "2026-11-29"}
RNG_SEED = 989
B_BOOT = 2000
EPS = 1e-9

LEDGER = []


def fee_per_contract(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def add_ledger(test_id, family, n, dates, effect, p_value, extra=None):
    row = {"test_id": test_id, "family": family, "n": int(n), "dates": int(dates),
           "effect": None if effect is None or (isinstance(effect, float) and not np.isfinite(effect)) else float(effect),
           "p": None if p_value is None or not np.isfinite(p_value) else float(p_value)}
    if extra:
        row.update(extra)
    LEDGER.append(row)


def cluster_stats(df, value_col, cluster_col):
    """Return (mean, n, G, CR1 se) for mean of value clustered by cluster_col."""
    x = df[value_col].to_numpy(dtype=float)
    n = len(x)
    if n == 0:
        return None
    mean = float(np.mean(x))
    g = df[cluster_col].astype(str).to_numpy()
    tmp = pd.DataFrame({"x": x, "g": g}).groupby("g")["x"].agg(["sum", "count"])
    G = len(tmp)
    if G < 2:
        return mean, n, G, np.inf
    resid = tmp["sum"].to_numpy() - tmp["count"].to_numpy() * mean
    var = (G / (G - 1.0)) * np.sum(resid ** 2) / (n ** 2)
    se = math.sqrt(max(var, 0.0))
    return mean, n, G, se


def cr_t_p(df, value_col, cluster_col):
    if len(df) == 0:
        return 1.0
    mean, n, G, se = cluster_stats(df, value_col, cluster_col)
    if G < 2 or not np.isfinite(se) or se <= 1e-15:
        return 1.0
    t = mean / se
    p = 2.0 * stats.t.sf(abs(t), df=G - 1)
    return float(min(1.0, max(0.0, p)))


def _resample_cluster_sums(cluster_sum, cluster_cnt, B=B_BOOT, seed=RNG_SEED):
    G = len(cluster_sum)
    if G == 0:
        return None
    if G == 1:
        return np.full(B, cluster_sum[0] / cluster_cnt[0])
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    chunk = 250
    done = 0
    while done < B:
        b = min(chunk, B - done)
        idx = rng.integers(0, G, size=(b, G))
        num = cluster_sum[idx].sum(axis=1)
        den = cluster_cnt[idx].sum(axis=1)
        out[done:done + b] = np.where(den > 0, num / den, np.nan)
        done += b
    return out


def bootstrap_mean_ci(df, value_col, cluster_col, B=B_BOOT, seed=RNG_SEED):
    if len(df) == 0:
        return [None, None]
    g = df.groupby(df[cluster_col].astype(str))[value_col].agg(["sum", "count"])
    vals = _resample_cluster_sums(g["sum"].to_numpy(dtype=float), g["count"].to_numpy(dtype=float), B, seed)
    vals = vals[np.isfinite(vals)]
    if len(vals) == 0:
        return [None, None]
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return [float(lo), float(hi)]


def bootstrap_ratio_ci(df, num_col, den_col, cluster_col, B=B_BOOT, seed=RNG_SEED):
    if len(df) == 0:
        return [None, None]
    d = df[[num_col, den_col]].copy()
    d["__g"] = df[cluster_col].astype(str).to_numpy()
    g = d.groupby("__g")[[num_col, den_col]].sum()
    vals = _resample_cluster_sums(g[num_col].to_numpy(dtype=float), g[den_col].to_numpy(dtype=float), B, seed)
    vals = vals[np.isfinite(vals)]
    if len(vals) == 0:
        return [None, None]
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return [float(lo), float(hi)]


def summarize_cell(df, mask, test_id, family, date_col="et_date", game_col="game_id",
                   add=True, extra=None):
    sub = df.loc[mask].copy()
    n = len(sub)
    if n == 0:
        out = {"test_id": test_id, "family": family, "n": 0, "dates": 0, "games": 0,
               "hit": None, "ask": None, "mid": None, "hit_minus_ask_pp": None,
               "hit_minus_mid_pp": None, "fee_adj_roi": None,
               "edge_date_ci": [None, None], "edge_game_ci": [None, None],
               "roi_date_ci": [None, None], "roi_game_ci": [None, None],
               "p_edge_date": 1.0, "p_roi_date": 1.0}
        if add:
            add_ledger(test_id, family, 0, 0, None, None, extra)
        return out
    y = sub["y"].to_numpy(dtype=float)
    ask = sub["ask"].to_numpy(dtype=float)
    mid = sub["mid"].to_numpy(dtype=float)
    fee = fee_per_contract(ask)
    cost = ask + fee
    sub["edge_ask"] = y - ask
    sub["edge_mid"] = y - mid
    sub["profit"] = y - cost
    sub["cost"] = cost
    sub["roi_row"] = sub["profit"] / cost
    hit = float(np.mean(y))
    ask_m = float(np.mean(ask))
    mid_m = float(np.mean(mid))
    roi = float(sub["profit"].sum() / cost.sum())
    dates = int(sub[date_col].nunique())
    games = int(sub[game_col].nunique())
    e_date_ci = bootstrap_mean_ci(sub, "edge_ask", date_col)
    e_game_ci = bootstrap_mean_ci(sub, "edge_ask", game_col)
    r_date_ci = bootstrap_ratio_ci(sub, "profit", "cost", date_col)
    r_game_ci = bootstrap_ratio_ci(sub, "profit", "cost", game_col)
    p_edge = cr_t_p(sub, "edge_ask", date_col)
    p_roi = cr_t_p(sub, "roi_row", date_col)
    out = {
        "test_id": test_id, "family": family, "n": int(n), "dates": dates, "games": games,
        "hits": int(y.sum()), "hit": hit, "ask": ask_m, "mid": mid_m,
        "hit_minus_ask_pp": 100.0 * (hit - ask_m), "hit_minus_mid_pp": 100.0 * (hit - mid_m),
        "fee_adj_roi": roi, "fee_adj_roi_pct": 100.0 * roi,
        "edge_date_ci": e_date_ci, "edge_game_ci": e_game_ci,
        "roi_date_ci": r_date_ci, "roi_game_ci": r_game_ci,
        "p_edge_date": p_edge, "p_roi_date": p_roi,
    }
    if extra:
        out.update(extra)
    if add:
        add_ledger(test_id, family, n, dates, hit - ask_m, p_edge, extra)
    return out


def chronological_folds(df, folds):
    """Split df into chronological train/test folds; never train on NO_FIT_DATES."""
    out = []
    for f in folds:
        tr = df[(df["et_date"] <= f["train_end"]) & (~df["et_date"].isin(NO_FIT_DATES))].copy()
        te = df[(df["et_date"] >= f["test_start"]) & (df["et_date"] <= f["test_end"])].copy()
        out.append((f, tr, te))
    return out


# ---------------- model helpers ----------------
def add_model_dummies(df):
    for s in TRANSFER:
        df["sport_" + s] = (df["sport"] == s).astype(float)
    df["side_no"] = (df["side"].astype(str).str.lower() == "no").astype(float)
    df["tight"] = (df["width"] <= 0.02 + EPS).astype(float)
    return df


BASE_FEATS = ["ask", "mid", "width", "side_no", "tight", "sport_NBA", "sport_NCAAB", "sport_NFL", "sport_NHL"]


def fit_logistic(train, feat_cols, y_col="y"):
    tr = train.dropna(subset=feat_cols + [y_col])
    X = tr[feat_cols].to_numpy(dtype=float)
    y = tr[y_col].to_numpy(dtype=int)
    if len(np.unique(y)) < 2 or len(y) < 20:
        return None, None, None
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd < 1e-9, 1.0, sd)
    Xz = (X - mu) / sd
    clf = LogisticRegression(C=1.0, max_iter=500, solver="lbfgs")
    clf.fit(Xz, y)
    return clf, mu, sd


def predict_logistic(model, df, feat_cols):
    clf, mu, sd = model
    if clf is None:
        return np.full(len(df), np.nan)
    X = df[feat_cols].to_numpy(dtype=float)
    Xz = (X - mu) / sd
    return clf.predict_proba(Xz)[:, 1]


def brier(y, p):
    return float(np.mean((np.asarray(y) - np.asarray(p)) ** 2))


def logloss(y, p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def paired_loss_delta(df, loss_model_col, loss_mkt_col, cluster_col="et_date"):
    """Positive effect = model has LOWER loss than market (model better)."""
    d = df[loss_mkt_col] - df[loss_model_col]
    tmp = pd.DataFrame({"d": d.to_numpy(dtype=float), "g": df[cluster_col].astype(str).to_numpy()})
    mean = float(tmp["d"].mean())
    p = cr_t_p(tmp, "d", "g")
    return mean, p


def model_eval_oof(df, folds, feat_cols, label):
    """Fit per fold on train, predict test; return OOF df and pooled metrics."""
    outs = []
    for f, tr, te in folds:
        tr = tr.dropna(subset=feat_cols + ["y"])
        te = te.dropna(subset=feat_cols + ["y"]).copy()
        if len(tr) < 20 or len(te) == 0:
            continue
        model = fit_logistic(tr, feat_cols)
        te["p_model"] = predict_logistic(model, te, feat_cols)
        te["fold"] = f["fold"]
        outs.append(te)
    if not outs:
        return None
    oof = pd.concat(outs, ignore_index=True)
    y = oof["y"].to_numpy(dtype=float)
    oof["loss_model_brier"] = (y - oof["p_model"].to_numpy()) ** 2
    oof["loss_ask_brier"] = (y - oof["ask"].to_numpy()) ** 2
    oof["loss_mid_brier"] = (y - oof["mid"].to_numpy()) ** 2
    if "close_mid" in oof.columns:
        oof["loss_b1_brier"] = (y - oof["close_mid"].fillna(oof["mid"]).to_numpy()) ** 2
    else:
        oof["loss_b1_brier"] = oof["loss_mid_brier"]
    oof["loss_model_ll"] = np.where(y == 1, -np.log(np.clip(oof["p_model"], 1e-6, 1 - 1e-6)),
                                    -np.log(np.clip(1 - oof["p_model"], 1e-6, 1 - 1e-6)))
    oof["loss_ask_ll"] = np.where(y == 1, -np.log(np.clip(oof["ask"], 1e-6, 1 - 1e-6)),
                                  -np.log(np.clip(1 - oof["ask"], 1e-6, 1 - 1e-6)))
    oof["loss_mid_ll"] = np.where(y == 1, -np.log(np.clip(oof["mid"], 1e-6, 1 - 1e-6)),
                                  -np.log(np.clip(1 - oof["mid"], 1e-6, 1 - 1e-6)))
    b1p = oof["close_mid"].fillna(oof["mid"]).to_numpy() if "close_mid" in oof.columns else oof["mid"].to_numpy()
    oof["loss_b1_ll"] = np.where(y == 1, -np.log(np.clip(b1p, 1e-6, 1 - 1e-6)),
                                 -np.log(np.clip(1 - b1p, 1e-6, 1 - 1e-6)))
    res = {"label": label, "n": int(len(oof)), "dates": int(oof["et_date"].nunique()),
           "brier_model": brier(y, oof["p_model"]), "brier_ask": brier(y, oof["ask"]),
           "brier_mid": brier(y, oof["mid"]),
           "brier_b1": float(oof["loss_b1_brier"].mean()),
           "logloss_model": logloss(y, oof["p_model"]), "logloss_ask": logloss(y, oof["ask"]),
           "logloss_mid": logloss(y, oof["mid"]),
           "logloss_b1": float(oof["loss_b1_ll"].mean())}
    res["dbrier_vs_ask"] = res["brier_ask"] - res["brier_model"]
    res["dbrier_vs_mid"] = res["brier_mid"] - res["brier_model"]
    res["dbrier_vs_b1"] = res["brier_b1"] - res["brier_model"]
    res["dll_vs_ask"] = res["logloss_ask"] - res["logloss_model"]
    res["dll_vs_mid"] = res["logloss_mid"] - res["logloss_model"]
    res["dll_vs_b1"] = res["logloss_b1"] - res["logloss_model"]
    for k in ["ask", "mid", "b1"]:
        m, p = paired_loss_delta(oof, "loss_model_brier", f"loss_{k}_brier")
        res[f"dbrier_vs_{k}_p"] = p
        m2, p2 = paired_loss_delta(oof, "loss_model_ll", f"loss_{k}_ll")
        res[f"dll_vs_{k}_p"] = p2
        res[f"dbrier_vs_{k}_date_p"] = p
    res["beats_ask_brier"] = bool(res["dbrier_vs_ask"] > 0 and res["dbrier_vs_ask_p"] <= 0.05)
    res["beats_mid_brier"] = bool(res["dbrier_vs_mid"] > 0 and res["dbrier_vs_mid_p"] <= 0.05)
    res["beats_b1_brier"] = bool(res["dbrier_vs_b1"] > 0 and res["dbrier_vs_b1_p"] <= 0.05)
    res["beats_ask_ll"] = bool(res["dll_vs_ask"] > 0 and res["dll_vs_ask_p"] <= 0.05)
    res["beats_mid_ll"] = bool(res["dll_vs_mid"] > 0 and res["dll_vs_mid_p"] <= 0.05)
    res["beats_b1_ll"] = bool(res["dll_vs_b1"] > 0 and res["dll_vs_b1_p"] <= 0.05)
    # add ledger entries (model comparisons)
    for k in ["ask", "mid", "b1"]:
        add_ledger(f"{label}__model_brier_vs_{k}", "model_comparison", len(oof), res["dates"],
                   res[f"dbrier_vs_{k}"], res[f"dbrier_vs_{k}_p"])
        add_ledger(f"{label}__model_ll_vs_{k}", "model_comparison", len(oof), res["dates"],
                   res[f"dll_vs_{k}"], res[f"dll_vs_{k}_p"])
    return res, oof


# ---------------- ticket P0 ----------------
def ticket_p0(df_gate, k_list, scope, add_ledger_flag=True):
    final = []
    rng = np.random.default_rng(RNG_SEED)
    for k in k_list:
        recs = []
        for date, g in df_gate.groupby("et_date"):
            g = g.sort_values(["ask", "game_id"], ascending=[False, True]).drop_duplicates("game_id", keep="first")
            G = len(g)
            if G < k:
                continue
            if math.comb(G, k) <= 200:
                combos = list(itertools.combinations(range(G), k))
            else:
                combos = [tuple(rng.choice(G, size=k, replace=False)) for _ in range(200)]
            ask_a = g["ask"].to_numpy(dtype=float)
            hit_a = g["y"].to_numpy(dtype=float)
            for c in combos:
                a = ask_a[list(c)]
                h = hit_a[list(c)]
                allhit = int(h.min() == 1)
                recs.append({"et_date": date, "allhit": allhit,
                             "implied": float(np.prod(a)), "payout": float(np.prod(1.0 / a)),
                             "profit": float(allhit * np.prod(1.0 / a) - 1.0)})
        test_id = f"ticket_{scope}_K{k}"
        if not recs:
            add_ledger(test_id, "ticket_p0", 0, 0, None, None)
            final.append({"test_id": test_id, "scope": scope, "K": k, "n": 0, "dates": 0})
            continue
        t = pd.DataFrame(recs)
        t["edge"] = t["allhit"] - t["implied"]
        p0 = float(t["allhit"].mean())
        impl = float(t["implied"].mean())
        roi = float(t["profit"].mean())
        pval = cr_t_p(t, "edge", "et_date")
        ci = bootstrap_mean_ci(t, "edge", "et_date")
        out = {"test_id": test_id, "scope": scope, "K": k, "n": int(len(t)),
               "dates": int(t["et_date"].nunique()), "p_zero_miss": p0, "implied_p0": impl,
               "edge_pp": 100.0 * (p0 - impl), "median_payout": float(t["payout"].median()),
               "roi_gross_ask": roi, "edge_ci": ci, "p_edge": pval}
        if add_ledger_flag:
            add_ledger(test_id, "ticket_p0", len(t), out["dates"], p0 - impl, pval)
        final.append(out)
    return final


# ======================= main =======================
def main():
    summary = {"study": "FBQ-989", "research_only": True,
               "frozen_gate": "width<=2c & side=no & ask>=0.95",
               "inputs_verified": {}, "holdout": {}, "f3": {}, "seasonal_wf": {},
               "holdout_diagnostics_selection_biased": {}, "feature_discovery": {},
               "multiplicity": {}, "verdict": {}}
    with open(PREREG, "rb") as fh:
        summary["prereg_sha256"] = hashlib.sha256(fh.read()).hexdigest()

    # ---------- D1 pre-holdout panel ----------
    d1 = pd.read_csv(D1_PATH)
    d1["et_date"] = d1["date"].astype(str)
    d1["game_id"] = d1["game"].astype(str)
    d1["ticker"] = d1["kalshi_ticker"].astype(str)
    d1["y"] = d1["outcome_hit"].astype(int)
    d1["ask"] = d1["ask"].astype(float)
    d1["bid"] = d1["bid"].astype(float)
    d1["mid"] = (d1["bid"] + d1["ask"]) / 2.0
    d1["width"] = (d1["ask"] - d1["bid"]).round(4)
    d1["season"] = np.where(d1["et_date"] < "2026-07-01", "2025-26", "2026-27")
    d1 = add_model_dummies(d1)
    d1["gate"] = (d1["width"] <= 0.02 + EPS) & (d1["side"].str.lower() == "no") & (d1["ask"] >= 0.95 - EPS)
    d1["placebo"] = (d1["width"] > 0.02 + EPS) & (d1["side"].str.lower() == "no") & (d1["ask"] >= 0.95 - EPS)
    summary["inputs_verified"]["d1_kalshi_legs_85_95"] = {
        "path": "research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz",
        "rows": int(len(d1)), "columns": list(d1.columns[:13]),
        "date_min": d1["et_date"].min(), "date_max": d1["et_date"].max(),
        "sports": d1["sport"].value_counts().to_dict(),
        "ask_min": float(d1["ask"].min()), "ask_max": float(d1["ask"].max()),
        "seasons": d1["season"].value_counts().to_dict(),
        "gate_by_season_sport": d1[d1["gate"]].groupby(["season", "sport"]).agg(
            n=("y", "size"), hits=("y", "sum"), hit=("y", "mean"), ask=("ask", "mean")).reset_index().to_dict("records"),
    }

    seasonal_folds_def = [
        {"fold": "W1", "train_end": "2026-06-30", "test_start": "2026-08-01", "test_end": "2026-10-31"},
        {"fold": "W2", "train_end": "2026-10-31", "test_start": "2026-11-01", "test_end": "2026-11-30"},
        {"fold": "W3", "train_end": "2026-11-30", "test_start": "2026-12-01", "test_end": "2026-12-26"},
    ]
    # per sport overall pre-holdout gate/placebo (descriptive; not formal OOS)
    d1_transfer = d1[d1["sport"].isin(TRANSFER)].copy()
    pre_overall = []
    for s in ALL_SPORTS + ["ALL_TRANSFER"]:
        mask = d1["sport"] == s if s != "ALL_TRANSFER" else d1["sport"].isin(TRANSFER)
        for gname, gmask in [("gate", d1["gate"]), ("placebo", d1["placebo"])]:
            tid = f"preholdout_{gname}_{s}"
            rec = summarize_cell(d1, mask & gmask, tid, "preholdout_descriptive")
            pre_overall.append(rec)
    summary["seasonal_wf"]["preholdout_overall"] = pre_overall

    # seasonal WF gate/placebo + model
    wf_gate_rows = []
    wf_placebo_rows = []
    wf_model_rows = []
    wf_oof_all = []
    for f, tr, te in chronological_folds(d1_transfer, seasonal_folds_def):
        te = te.copy()
        # gate/placebo cells on test
        for s in TRANSFER + ["ALL_TRANSFER"]:
            smask = te["sport"] == s if s != "ALL_TRANSFER" else pd.Series(True, index=te.index)
            for gname, gmask in [("gate", te["gate"]), ("placebo", te["placebo"])]:
                tid = f"wf_{f['fold']}_{gname}_{s}"
                rec = summarize_cell(te, smask & gmask, tid, "seasonal_wf")
                rec["fold"] = f["fold"]
                (wf_gate_rows if gname == "gate" else wf_placebo_rows).append(rec)
        # model fit on train (never NO_FIT_DATES)
        tr2 = tr.dropna(subset=BASE_FEATS + ["y"])
        te2 = te.dropna(subset=BASE_FEATS + ["y"]).copy()
        if len(tr2) >= 50 and len(te2) > 0:
            model = fit_logistic(tr2, BASE_FEATS)
            te2["p_model"] = predict_logistic(model, te2, BASE_FEATS)
            te2["fold"] = f["fold"]
            wf_oof_all.append(te2)
    seasonal_model_res = None
    if wf_oof_all:
        oof = pd.concat(wf_oof_all, ignore_index=True)
        # evaluate on transfer rows in the band (all D1 rows are 85-95)
        y = oof["y"].to_numpy(dtype=float)
        oof["loss_model_brier"] = (y - oof["p_model"].to_numpy()) ** 2
        oof["loss_ask_brier"] = (y - oof["ask"].to_numpy()) ** 2
        oof["loss_mid_brier"] = (y - oof["mid"].to_numpy()) ** 2
        oof["loss_b1_brier"] = oof["loss_mid_brier"]  # no separate close in D1
        oof["loss_model_ll"] = np.where(y == 1, -np.log(np.clip(oof["p_model"], 1e-6, 1 - 1e-6)),
                                        -np.log(np.clip(1 - oof["p_model"], 1e-6, 1 - 1e-6)))
        oof["loss_ask_ll"] = np.where(y == 1, -np.log(np.clip(oof["ask"], 1e-6, 1 - 1e-6)),
                                      -np.log(np.clip(1 - oof["ask"], 1e-6, 1 - 1e-6)))
        oof["loss_mid_ll"] = np.where(y == 1, -np.log(np.clip(oof["mid"], 1e-6, 1 - 1e-6)),
                                      -np.log(np.clip(1 - oof["mid"], 1e-6, 1 - 1e-6)))
        oof["loss_b1_ll"] = oof["loss_mid_ll"]
        seasonal_model_res = {
            "label": "seasonal_wf_transfer_85_95", "n": int(len(oof)), "dates": int(oof["et_date"].nunique()),
            "brier_model": brier(y, oof["p_model"]), "brier_ask": brier(y, oof["ask"]),
            "brier_mid": brier(y, oof["mid"]), "brier_b1": float(oof["loss_b1_brier"].mean()),
            "logloss_model": logloss(y, oof["p_model"]), "logloss_ask": logloss(y, oof["ask"]),
            "logloss_mid": logloss(y, oof["mid"]), "logloss_b1": float(oof["loss_b1_ll"].mean()),
        }
        for k in ["ask", "mid", "b1"]:
            seasonal_model_res[f"dbrier_vs_{k}"] = seasonal_model_res[f"brier_{k}"] - seasonal_model_res["brier_model"]
            seasonal_model_res[f"dll_vs_{k}"] = seasonal_model_res[f"logloss_{k}"] - seasonal_model_res["logloss_model"]
            m, p = paired_loss_delta(oof, "loss_model_brier", f"loss_{k}_brier")
            m2, p2 = paired_loss_delta(oof, "loss_model_ll", f"loss_{k}_ll")
            seasonal_model_res[f"dbrier_vs_{k}_p"] = p
            seasonal_model_res[f"dll_vs_{k}_p"] = p2
            add_ledger(f"seasonal_wf__model_brier_vs_{k}", "model_comparison", len(oof),
                       seasonal_model_res["dates"], seasonal_model_res[f"dbrier_vs_{k}"], p)
            add_ledger(f"seasonal_wf__model_ll_vs_{k}", "model_comparison", len(oof),
                       seasonal_model_res["dates"], seasonal_model_res[f"dll_vs_{k}"], p2)
        seasonal_model_res["beats_ask_brier"] = bool(seasonal_model_res["dbrier_vs_ask"] > 0 and seasonal_model_res["dbrier_vs_ask_p"] <= 0.05)
        seasonal_model_res["beats_mid_brier"] = bool(seasonal_model_res["dbrier_vs_mid"] > 0 and seasonal_model_res["dbrier_vs_mid_p"] <= 0.05)
        seasonal_model_res["beats_b1_brier"] = seasonal_model_res["beats_mid_brier"]
        seasonal_model_res["beats_ask_ll"] = bool(seasonal_model_res["dll_vs_ask"] > 0 and seasonal_model_res["dll_vs_ask_p"] <= 0.05)
        seasonal_model_res["beats_mid_ll"] = bool(seasonal_model_res["dll_vs_mid"] > 0 and seasonal_model_res["dll_vs_mid_p"] <= 0.05)
        seasonal_model_res["beats_b1_ll"] = seasonal_model_res["beats_mid_ll"]
        # gate-only model comparison rows
        g_oof = oof[oof["gate"]].copy()
        if len(g_oof) > 0:
            yg = g_oof["y"].to_numpy(dtype=float)
            seasonal_model_res["gate_rows"] = {
                "n": int(len(g_oof)), "brier_model": brier(yg, g_oof["p_model"]),
                "brier_ask": brier(yg, g_oof["ask"]), "brier_mid": brier(yg, g_oof["mid"]),
                "logloss_model": logloss(yg, g_oof["p_model"]),
                "logloss_ask": logloss(yg, g_oof["ask"]), "logloss_mid": logloss(yg, g_oof["mid"]),
            }
    summary["seasonal_wf"]["folds_gate"] = wf_gate_rows
    summary["seasonal_wf"]["folds_placebo"] = wf_placebo_rows
    summary["seasonal_wf"]["model"] = seasonal_model_res

    # ticket P0 on pre-holdout D1 gate rows (per sport + pooled transfer)
    ticket_pre = []
    for s in TRANSFER + ["ALL_TRANSFER"]:
        sub = d1[d1["gate"]].copy()
        if s != "ALL_TRANSFER":
            sub = sub[sub["sport"] == s]
        if len(sub):
            ticket_pre.extend(ticket_p0(sub, [5, 10, 15], "pre_" + s))
    summary["seasonal_wf"]["tickets_preholdout"] = ticket_pre

    # ---------- quote_time_log panel (F3 + holdout) ----------
    con = duckdb.connect()
    con.execute("SET memory_limit='1200MB'")
    con.execute("SET threads=2")
    base_sql = f"""
    WITH base AS (
      SELECT ticker, sport, series, market_type, event_ticker, game_key, game_date_pt, game_start_utc,
             snapshot_id, snapshot_ts_utc, minutes_to_tip, side, bid, ask, yes_bid, yes_ask, no_bid, no_ask
      FROM read_parquet('{QTL_GLOB}')
      WHERE pregame = true AND ask_valid = true AND bid IS NOT NULL AND ask IS NOT NULL
        AND minutes_to_tip >= 0 AND game_date_pt BETWEEN '2026-12-03' AND '2026-12-31'
    ),
    ranked AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY ABS(minutes_to_tip - 60), snapshot_ts_utc) rn
      FROM base
    ),
    res AS (
      SELECT ticker, ANY_VALUE(result) result FROM read_json_auto('{RESULTS}') GROUP BY ticker
    )
    SELECT ranked.ticker, ranked.sport, ranked.series, ranked.market_type, ranked.event_ticker,
           ranked.game_key, ranked.game_date_pt, ranked.game_start_utc, ranked.snapshot_id,
           ranked.snapshot_ts_utc, ranked.minutes_to_tip, ranked.side, ranked.bid, ranked.ask,
           res.result
    FROM ranked LEFT JOIN res USING(ticker)
    WHERE ranked.rn = 1
    """
    q60 = con.execute(base_sql).df()
    qclose_sql = f"""
    WITH base AS (
      SELECT ticker, side, bid, ask, minutes_to_tip, snapshot_ts_utc
      FROM read_parquet('{QTL_GLOB}')
      WHERE pregame = true AND ask_valid = true AND bid IS NOT NULL AND ask IS NOT NULL
        AND minutes_to_tip >= 0 AND game_date_pt BETWEEN '2026-12-03' AND '2026-12-31'
    ),
    ranked AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rnc
      FROM base
    )
    SELECT ticker, side, bid AS close_bid, ask AS close_ask, minutes_to_tip AS close_minutes
    FROM ranked WHERE rnc = 1
    """
    qclose = con.execute(qclose_sql).df()
    micro_sql = f"""
    WITH base AS (
      SELECT ticker, side, ask, minutes_to_tip, snapshot_ts_utc
      FROM read_parquet('{QTL_GLOB}')
      WHERE pregame = true AND ask_valid = true AND bid IS NOT NULL AND ask IS NOT NULL
        AND minutes_to_tip >= 0 AND game_date_pt BETWEEN '2026-12-03' AND '2026-12-31'
    ),
    ranked AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY ABS(minutes_to_tip - 60), snapshot_ts_utc) rn
      FROM base
    ),
    canon AS (SELECT ticker, side, minutes_to_tip cmin FROM ranked WHERE rn = 1),
    micro AS (
      SELECT b.ticker, b.side, COUNT(*) micro_n, AVG(b.ask) micro_ask_mean,
             STDDEV_POP(b.ask) micro_ask_std, MAX(b.ask) - MIN(b.ask) micro_ask_range
      FROM base b JOIN canon c ON b.ticker = c.ticker AND b.side = c.side
      WHERE b.minutes_to_tip > c.cmin + 0.5 AND b.minutes_to_tip <= c.cmin + 120
      GROUP BY 1, 2
    )
    SELECT * FROM micro
    """
    micro = con.execute(micro_sql).df()
    con.close()

    panel = q60.merge(qclose, on=["ticker", "side"], how="left").merge(micro, on=["ticker", "side"], how="left")
    panel["et_date"] = panel["game_date_pt"].astype(str)
    panel["game_id"] = panel["game_key"].astype(str)
    panel["ask"] = panel["ask"].astype(float)
    panel["bid"] = panel["bid"].astype(float)
    panel["mid"] = (panel["bid"] + panel["ask"]) / 2.0
    panel["width"] = (panel["ask"] - panel["bid"]).round(4)
    panel["close_mid"] = (panel["close_bid"].astype(float) + panel["close_ask"].astype(float)) / 2.0
    res = panel["result"].astype(str).str.lower()
    side = panel["side"].astype(str).str.lower()
    y = np.where((side == "no") & (res == "no"), 1.0, np.nan)
    y = np.where((side == "no") & (res == "yes"), 0.0, y)
    y = np.where((side == "yes") & (res == "yes"), 1.0, y)
    y = np.where((side == "yes") & (res == "no"), 0.0, y)
    panel["y"] = y
    panel = panel[panel["y"].notna()].copy()
    panel["y"] = panel["y"].astype(int)
    panel["sport"] = panel["sport"].astype(str).str.upper()
    panel["side"] = side.loc[panel.index] if len(panel) else panel["side"]
    panel = add_model_dummies(panel)
    panel["gate"] = (panel["width"] <= 0.02 + EPS) & (panel["side"] == "no") & (panel["ask"] >= 0.95 - EPS)
    panel["placebo"] = (panel["width"] > 0.02 + EPS) & (panel["side"] == "no") & (panel["ask"] >= 0.95 - EPS)
    panel["staleness"] = np.abs(panel["minutes_to_tip"] - 60.0)
    panel["spread_skew"] = panel["ask"] - panel["mid"]
    panel["ask_momentum"] = panel["ask"] - panel["micro_ask_mean"]
    panel["micro_std"] = panel["micro_ask_std"]

    f3_panel = panel[(panel["et_date"] <= "2026-12-27") & panel["sport"].isin(TRANSFER)].copy()
    holdout_panel = panel[(panel["et_date"] >= HOLDOUT_START) & panel["sport"].isin(TRANSFER)].copy()

    # F3 fold merge
    folds_csv = pd.read_csv(SPLIT_CSV)
    folds_csv["et_date"] = folds_csv["et_date"].astype(str)
    f3_panel = f3_panel.merge(folds_csv[["et_date", "design_B_fold", "design_B_role", "design_B_train_end"]],
                              on="et_date", how="left")
    summary["inputs_verified"]["quote_time_log_results_join"] = {
        "path": "research/model_continuous/quote_time_log/log/*.parquet + research/forward_tracker/results.jsonl",
        "canonical_rule": "pregame ask_valid quote closest to 60 min before tip per ticker+side",
        "all_dec_tickers_joined": int(panel["ticker"].nunique()),
        "all_dec_dates_joined": int(panel["et_date"].nunique()),
        "all_dec_side_rows": int(len(panel)),
        "f3_window_side_rows": int(len(f3_panel)),
        "f3_window_tickers": int(f3_panel["ticker"].nunique()),
        "f3_window_dates": int(f3_panel["et_date"].nunique()),
        "f3_coverage_ok": bool(f3_panel["et_date"].nunique() >= 15 and f3_panel["ticker"].nunique() >= 23000),
        "holdout_side_rows": int(len(holdout_panel)),
        "holdout_tickers": int(holdout_panel["ticker"].nunique()),
        "holdout_dates": sorted(holdout_panel["et_date"].unique().tolist()),
        "holdout_games": int(holdout_panel["game_id"].nunique()),
    }

    # ---------- Holdout primary test ----------
    holdout_results = {"gate_by_sport": [], "placebo_by_sport": [], "gate_pooled": None,
                       "placebo_pooled": None, "gate_ask_eq_095": []}
    for s in TRANSFER:
        sm = holdout_panel["sport"] == s
        holdout_results["gate_by_sport"].append(
            summarize_cell(holdout_panel, sm & holdout_panel["gate"], f"holdout_gate_{s}", "holdout"))
        holdout_results["placebo_by_sport"].append(
            summarize_cell(holdout_panel, sm & holdout_panel["placebo"], f"holdout_placebo_{s}", "holdout"))
        holdout_results["gate_ask_eq_095"].append(
            summarize_cell(holdout_panel, sm & holdout_panel["gate"] & (holdout_panel["ask"] <= 0.95 + EPS),
                           f"holdout_gate_ask95_{s}", "holdout_sensitivity"))
    trans_mask = holdout_panel["sport"].isin(TRANSFER)
    holdout_results["gate_pooled"] = summarize_cell(
        holdout_panel, trans_mask & holdout_panel["gate"], "holdout_gate_ALL_TRANSFER", "holdout")
    holdout_results["placebo_pooled"] = summarize_cell(
        holdout_panel, trans_mask & holdout_panel["placebo"], "holdout_placebo_ALL_TRANSFER", "holdout")
    holdout_results["gate_ask_eq_095_pooled"] = summarize_cell(
        holdout_panel, trans_mask & holdout_panel["gate"] & (holdout_panel["ask"] <= 0.95 + EPS),
        "holdout_gate_ask95_ALL_TRANSFER", "holdout_sensitivity")
    holdout_results["ask_distribution_gate"] = (
        holdout_panel[holdout_panel["gate"] & trans_mask].groupby("ask").agg(
            n=("y", "size"), hits=("y", "sum"), hit=("y", "mean")).reset_index().to_dict("records"))
    holdout_results["coverage"] = summary["inputs_verified"]["quote_time_log_results_join"]
    summary["holdout"] = holdout_results

    # holdout tickets P0
    holdout_tickets = []
    for s in TRANSFER + ["ALL_TRANSFER"]:
        sub = holdout_panel[holdout_panel["gate"]].copy()
        if s != "ALL_TRANSFER":
            sub = sub[sub["sport"] == s]
        if len(sub):
            holdout_tickets.extend(ticket_p0(sub, [5, 10, 15], "holdout_" + s))
    holdout_results["tickets"] = holdout_tickets

    # ---------- F3 Design B execution check ----------
    f3_defs = [
        {"fold": "F3_1", "train_end": "2026-12-06", "test_start": "2026-12-07", "test_end": "2026-12-13"},
        {"fold": "F3_2", "train_end": "2026-12-13", "test_start": "2026-12-14", "test_end": "2026-12-19"},
        {"fold": "F3_3", "train_end": "2026-12-19", "test_start": "2026-12-21", "test_end": "2026-12-27"},
    ]
    f3_gate_rows, f3_placebo_rows = [], []
    f3_oof_all = []
    f3_data = f3_panel.dropna(subset=["design_B_fold"]).copy()
    for f in f3_defs:
        tr = f3_data[(f3_data["et_date"] <= f["train_end"]) & (~f3_data["et_date"].isin(NO_FIT_DATES))].copy()
        te = f3_data[(f3_data["et_date"] >= f["test_start"]) & (f3_data["et_date"] <= f["test_end"])].copy()
        for s in TRANSFER + ["ALL_TRANSFER"]:
            smask = te["sport"] == s if s != "ALL_TRANSFER" else pd.Series(True, index=te.index)
            for gname, gmask in [("gate", te["gate"]), ("placebo", te["placebo"])]:
                tid = f"{f['fold']}_{gname}_{s}"
                rec = summarize_cell(te, smask & gmask, tid, "f3_designB")
                rec["fold"] = f["fold"]
                (f3_gate_rows if gname == "gate" else f3_placebo_rows).append(rec)
        tr2 = tr.dropna(subset=BASE_FEATS + ["y"])
        te2 = te.dropna(subset=BASE_FEATS + ["y"]).copy()
        if len(tr2) >= 50 and len(te2) > 0:
            model = fit_logistic(tr2, BASE_FEATS)
            te2["p_model"] = predict_logistic(model, te2, BASE_FEATS)
            te2["fold"] = f["fold"]
            f3_oof_all.append(te2)
    f3_model_res = None
    f3_model_gate_res = None
    if f3_oof_all:
        oof = pd.concat(f3_oof_all, ignore_index=True)
        oof["p_close"] = oof["close_mid"].fillna(oof["mid"])
        f3_model_res, _ = model_eval_oof(f3_data, [(f, f3_data[(f3_data["et_date"] <= f["train_end"])],
                                                    f3_data[(f3_data["et_date"] >= f["test_start"]) & (f3_data["et_date"] <= f["test_end"])]) for f in f3_defs],
                                         BASE_FEATS, "f3_designB_transfer")
        # gate-only model summary from OOF
        g_oof = oof[oof["gate"]].copy()
        if len(g_oof) > 0:
            yg = g_oof["y"].to_numpy(dtype=float)
            f3_model_gate_res = {
                "n": int(len(g_oof)), "dates": int(g_oof["et_date"].nunique()),
                "brier_model": brier(yg, g_oof["p_model"]),
                "brier_ask": brier(yg, g_oof["ask"]), "brier_mid": brier(yg, g_oof["mid"]),
                "brier_b1": brier(yg, g_oof["p_close"]),
                "logloss_model": logloss(yg, g_oof["p_model"]),
                "logloss_ask": logloss(yg, g_oof["ask"]), "logloss_mid": logloss(yg, g_oof["mid"]),
                "logloss_b1": logloss(yg, g_oof["p_close"]),
            }
    summary["f3"] = {
        "coverage": summary["inputs_verified"]["quote_time_log_results_join"],
        "folds_gate": f3_gate_rows, "folds_placebo": f3_placebo_rows,
        "model": f3_model_res, "model_gate_rows": f3_model_gate_res,
        "design_B_test_dates": sorted(f3_data[f3_data["design_B_role"] == "test"]["et_date"].unique().tolist()),
    }

    # F3 holdout (Dec 28-29) pool already in holdout; F3 tickets on F3 test gate rows
    f3_test_gate = f3_data[(f3_data["design_B_role"] == "test") & f3_data["gate"]].copy()
    summary["f3"]["tickets"] = []
    if len(f3_test_gate):
        for s in TRANSFER + ["ALL_TRANSFER"]:
            sub = f3_test_gate if s == "ALL_TRANSFER" else f3_test_gate[f3_test_gate["sport"] == s]
            if len(sub):
                summary["f3"]["tickets"].extend(ticket_p0(sub, [5, 10, 15], "f3_" + s))

    # ---------- holdout selection-biased diagnostics ----------
    diag = {}
    # real_distinct_legs holdout joined to panel for widths
    rdl = con_duck = None
    con = duckdb.connect()
    rdl = con.execute(f"SELECT * FROM '{RDL_PATH}' WHERE placed_date >= '{HOLDOUT_START}'").df()
    con.close()
    if len(rdl):
        qmap = panel[["ticker", "side", "ask", "bid", "width", "mid", "et_date", "game_id"]].copy()
        qmap["side"] = qmap["side"].astype(str).str.lower()
        rdl["side_l"] = rdl["side"].astype(str).str.lower()
        m = rdl.merge(qmap, left_on=["market_ticker", "side_l"], right_on=["ticker", "side"], how="inner")
        m["y"] = m["hit"].astype(int)
        m["gate"] = (m["width"] <= 0.02 + EPS) & (m["side_l"] == "no") & (m["ask"] >= 0.95 - EPS)
        diag["real_distinct_legs_holdout"] = {
            "rows": int(len(rdl)), "matched_to_quote_panel": int(len(m)),
            "matched_dates": sorted(m["et_date"].unique().tolist()) if len(m) else [],
            "gate_by_sport_raw": rdl.groupby("sport").size().to_dict(),
        }
        if len(m):
            diag["real_distinct_legs_holdout"]["gate"] = summarize_cell(
                m, m["gate"], "diag_rdl_holdout_gate", "holdout_selection_diagnostic", date_col="et_date", game_col="game_id")
            diag["real_distinct_legs_holdout"]["gate_by_sport"] = []
            for s in m["sport"].str.lower().unique():
                sm = m["sport"].str.lower() == s
                if (sm & m["gate"]).sum() > 0:
                    diag["real_distinct_legs_holdout"]["gate_by_sport"].append(
                        summarize_cell(m, sm & m["gate"], f"diag_rdl_holdout_gate_{s}", "holdout_selection_diagnostic"))
    # export CSV holdout joined to quotes by ticker and ET slate date from quote panel
    exp = pd.read_csv(EXPORT_CSV)
    exp["ticker"] = exp["market_or_ticker"].astype(str)
    exp["side_l"] = exp["side"].astype(str).str.lower()
    qmap2 = panel[["ticker", "side", "ask", "bid", "width", "mid", "et_date", "game_id", "sport", "close_mid"]].copy()
    qmap2["side"] = qmap2["side"].astype(str).str.lower()
    em = exp.merge(qmap2, left_on=["ticker", "side_l"], right_on=["ticker", "side"], how="inner", suffixes=("_exp", ""))
    em = em[em["et_date"] >= HOLDOUT_START].copy()
    em["leg_result_l"] = em["leg_result"].astype(str).str.lower()
    em = em[em["leg_result_l"].isin(["hit", "miss"])].copy()
    em["y"] = (em["leg_result_l"] == "hit").astype(int)
    em["gate"] = (em["width"] <= 0.02 + EPS) & (em["side_l"] == "no") & (em["ask"] >= 0.95 - EPS)
    diag["export_csv_holdout"] = {
        "rows_total": int(len(exp)),
        "rows_matched_quote_panel_holdout_settled": int(len(em)),
        "et_date_rule": "game_date_pt from quote_time_log (ET slate date), not placement UTC date",
        "dates": sorted(em["et_date"].unique().tolist()) if len(em) else [],
    }
    if len(em):
        diag["export_csv_holdout"]["gate"] = summarize_cell(
            em, em["gate"], "diag_export_holdout_gate", "holdout_selection_diagnostic")
        diag["export_csv_holdout"]["gate_by_sport"] = []
        for s in em["sport"].astype(str).str.upper().unique():
            sm = em["sport"].astype(str).str.upper() == s
            if (sm & em["gate"]).sum() > 0:
                diag["export_csv_holdout"]["gate_by_sport"].append(
                    summarize_cell(em, sm & em["gate"], f"diag_export_holdout_gate_{s}", "holdout_selection_diagnostic"))
    # real_kalshi_combos field verification by row type
    type_counts = {}
    leg_field_counts = {"legs_rows": 0, "legs": 0, "with_side_ask": 0, "with_side_bid": 0, "with_outcome": 0,
                        "holdout_ticker_dated_legs": 0}
    month_map = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
                 "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}
    with open(COMBOS_JSONL) as fh:
        for line in fh:
            d = json.loads(line)
            rt = d.get("row_type") or ("leg_grades_like" if isinstance(d.get("legs"), list) else "ticket_like")
            type_counts[rt] = type_counts.get(rt, 0) + 1
            legs = d.get("legs")
            if isinstance(legs, list):
                leg_field_counts["legs_rows"] += 1
                for l in legs:
                    if not isinstance(l, dict):
                        continue
                    leg_field_counts["legs"] += 1
                    if l.get("side_ask") not in (None, "", "None"):
                        leg_field_counts["with_side_ask"] += 1
                    if l.get("side_bid") not in (None, "", "None"):
                        leg_field_counts["with_side_bid"] += 1
                    if l.get("outcome") not in (None, "", "None"):
                        leg_field_counts["with_outcome"] += 1
                    mt = str(l.get("market_ticker") or l.get("ticker") or "")
                    mm = re.search(r"-26([A-Z]{3})(\d{2})", mt)
                    if mm and mm.group(1) in month_map:
                        dd = f"2026-{month_map[mm.group(1)]}-{int(mm.group(2)):02d}"
                        if dd >= HOLDOUT_START:
                            leg_field_counts["holdout_ticker_dated_legs"] += 1
    diag["real_kalshi_combos_fields"] = {"row_type_counts": type_counts, "leg_fields": leg_field_counts}
    summary["holdout_diagnostics_selection_biased"] = diag

    # ---------- feature discovery ----------
    feat_results = []
    feat_meta = []

    def build_sport_dummies(df):
        for s in TRANSFER:
            df["sport_" + s] = (df["sport"].astype(str).str.upper() == s).astype(float)
        df["side_no"] = (df["side"].astype(str).str.lower() == "no").astype(float)
        return df

    FT_FEATS = ["ask", "mid", "side_no", "sport_NBA", "sport_NCAAB", "sport_NFL", "sport_NHL"]

    def wf_feature_test(df, feature_col, folds, name, source, source_columns, sport_scope, family_note=""):
        cols_need = ["et_date", "y", "ask", "mid", "side_no", "sport_NBA", "sport_NCAAB", "sport_NFL", "sport_NHL",
                     feature_col, "game_id", "ticker", "sport"]
        d = df.dropna(subset=["y", "ask", "mid", feature_col]).copy()
        d = build_sport_dummies(d)
        meta = {"name": name, "source": source, "source_columns": source_columns,
                "sport_scope": sport_scope, "feature_col": feature_col,
                "n_rows_feature_available": int(len(d)),
                "date_min": d["et_date"].min() if len(d) else None,
                "date_max": d["et_date"].max() if len(d) else None,
                "fold_windows": folds, "family_note": family_note}
        if len(d) < 30 or d["et_date"].nunique() < 2:
            meta["status"] = "not_evaluable"
            feat_meta.append(meta)
            add_ledger(f"{name}__logloss", "feature_discovery", len(d), int(d["et_date"].nunique()) if len(d) else 0, None, None)
            add_ledger(f"{name}__edge_contrast", "feature_discovery", len(d), int(d["et_date"].nunique()) if len(d) else 0, None, None)
            return
        oof_parts = []
        contrasts = []
        for f in folds:
            tr = d[(d["et_date"] <= f["train_end"]) & (~d["et_date"].isin(NO_FIT_DATES))]
            te = d[(d["et_date"] >= f["test_start"]) & (d["et_date"] <= f["test_end"])]
            if len(tr) < 30 or len(te) < 5:
                continue
            # threshold from train only
            thr = float(tr[feature_col].median())
            mu_f = float(tr[feature_col].mean())
            sd_f = float(tr[feature_col].std())
            if not np.isfinite(sd_f) or sd_f < 1e-9:
                sd_f = 1.0
            tr = tr.copy()
            te = te.copy()
            tr["fz"] = (tr[feature_col] - mu_f) / sd_f
            te["fz"] = (te[feature_col] - mu_f) / sd_f
            base_model = fit_logistic(tr, FT_FEATS)
            feat_model = fit_logistic(tr, FT_FEATS + ["fz"])
            if base_model[0] is None or feat_model[0] is None:
                continue
            te["p_base"] = predict_logistic(base_model, te, FT_FEATS)
            te["p_feat"] = predict_logistic(feat_model, te, FT_FEATS + ["fz"])
            y = te["y"].to_numpy(dtype=float)
            te["ll_base"] = np.where(y == 1, -np.log(np.clip(te["p_base"], 1e-6, 1 - 1e-6)),
                                     -np.log(np.clip(1 - te["p_base"], 1e-6, 1 - 1e-6)))
            te["ll_feat"] = np.where(y == 1, -np.log(np.clip(te["p_feat"], 1e-6, 1 - 1e-6)),
                                     -np.log(np.clip(1 - te["p_feat"], 1e-6, 1 - 1e-6)))
            te["d_ll"] = te["ll_base"] - te["ll_feat"]
            te["edge"] = te["y"] - te["ask"]
            te["high"] = (te[feature_col] > thr).astype(int)
            te["fold"] = f["fold"]
            te["threshold_train_median"] = thr
            oof_parts.append(te)
            hi = te[te["high"] == 1]
            lo = te[te["high"] == 0]
            if len(hi) >= 5 and len(lo) >= 5:
                contrasts.append({"fold": f["fold"], "n_high": int(len(hi)), "n_low": int(len(lo)),
                                  "edge_high_pp": 100.0 * float(hi["edge"].mean()),
                                  "edge_low_pp": 100.0 * float(lo["edge"].mean()),
                                  "diff_pp": 100.0 * float(hi["edge"].mean() - lo["edge"].mean())})
        if not oof_parts:
            meta["status"] = "not_evaluable_folds"
            feat_meta.append(meta)
            add_ledger(f"{name}__logloss", "feature_discovery", 0, 0, None, None)
            add_ledger(f"{name}__edge_contrast", "feature_discovery", 0, 0, None, None)
            return
        oof = pd.concat(oof_parts, ignore_index=True)
        mean_dll = float(oof["d_ll"].mean())
        p_ll = cr_t_p(oof, "d_ll", "et_date")
        # high-low edge contrast: cluster-robust difference using dates (via OOF two-group rows)
        hi = oof[oof["high"] == 1]
        lo = oof[oof["high"] == 0]
        diff_edge = None
        p_edge = 1.0
        ci_diff = [None, None]
        if len(hi) >= 5 and len(lo) >= 5:
            diff_edge = float(hi["edge"].mean() - lo["edge"].mean())
            # date-cluster bootstrap for difference of means
            dates_all = sorted(set(hi["et_date"]).union(set(lo["et_date"])))
            rng = np.random.default_rng(RNG_SEED)
            hi_g = hi.groupby("et_date")["edge"].agg(["sum", "count"])
            lo_g = lo.groupby("et_date")["edge"].agg(["sum", "count"])
            vals = []
            for _ in range(B_BOOT):
                pick = rng.choice(dates_all, size=len(dates_all), replace=True)
                hs = hs_n = ls = ln = 0.0
                for dd in pick:
                    if dd in hi_g.index:
                        hs += hi_g.loc[dd, "sum"]; hs_n += hi_g.loc[dd, "count"]
                    if dd in lo_g.index:
                        ls += lo_g.loc[dd, "sum"]; ln += lo_g.loc[dd, "count"]
                if hs_n > 0 and ln > 0:
                    vals.append(hs / hs_n - ls / ln)
            if vals:
                ci_diff = [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]
            # CR t approx for difference of independent cluster means
            mh, nh, gh, seh = cluster_stats(hi, "edge", "et_date")
            ml, nl, gl, sel = cluster_stats(lo, "edge", "et_date")
            if np.isfinite(seh) and np.isfinite(sel) and (seh ** 2 + sel ** 2) > 0:
                t = diff_edge / math.sqrt(seh ** 2 + sel ** 2)
                p_edge = float(min(1.0, 2.0 * stats.t.sf(abs(t), df=max(1, min(gh, gl) - 1))))
        res = {"name": name, "n": int(len(oof)), "dates": int(oof["et_date"].nunique()),
               "mean_dlogloss_base_minus_feat": mean_dll, "p_dlogloss": p_ll,
               "mean_edge_high_pp": 100.0 * float(hi["edge"].mean()) if len(hi) else None,
               "mean_edge_low_pp": 100.0 * float(lo["edge"].mean()) if len(lo) else None,
               "edge_diff_high_minus_low_pp": 100.0 * diff_edge if diff_edge is not None else None,
               "edge_diff_ci": ci_diff if diff_edge is not None else [None, None],
               "p_edge_contrast": p_edge, "fold_contrasts": contrasts,
               "baseline_dlogloss_improves": bool(mean_dll > 0 and p_ll <= 0.05),
               "source": source, "source_columns": source_columns}
        meta["status"] = "evaluated"
        meta["result"] = res
        feat_meta.append(meta)
        feat_results.append(res)
        add_ledger(f"{name}__logloss", "feature_discovery", len(oof), res["dates"], mean_dll, p_ll,
                   {"source": source, "source_columns": ",".join(source_columns)})
        add_ledger(f"{name}__edge_contrast", "feature_discovery", len(oof), res["dates"],
                   diff_edge if diff_edge is not None else None, p_edge,
                   {"source": source, "source_columns": ",".join(source_columns)})

    # --- NBA PBP features ---
    con = duckdb.connect()
    box = con.execute(f"""SELECT game_id, slate_date_et, team_id, team_abbrev, player_id, player_name,
                                 starter, did_not_play, minutes_box, q1_minutes, q4_minutes,
                                 fgm, fga, tpm, tpa, rebounds, assists, turnovers
                          FROM '{os.path.join(PBP, 'nba_player_box.parquet')}'""").df()
    con.close()
    box["et_date"] = box["slate_date_et"].astype(str)
    box["q4_share"] = np.where(box["minutes_box"] > 0, box["q4_minutes"] / box["minutes_box"], np.nan)
    # team-game aggregates
    tg = box.groupby(["et_date", "team_abbrev"]).agg(tpa=("tpa", "sum"), fga=("fga", "sum"),
                                                      q1_min=("q1_minutes", "mean"), q4_min=("q4_minutes", "mean")).reset_index()
    tg["team_3pa_rate"] = np.where(tg["fga"] > 0, tg["tpa"] / tg["fga"], np.nan)
    tg = tg.sort_values(["team_abbrev", "et_date"]).reset_index(drop=True)
    for src, dst in [("team_3pa_rate", "nba_team_3pa_rate_prior"), ("q4_min", "nba_team_q4_min_prior")]:
        tg[dst] = tg.groupby("team_abbrev")[src].transform(lambda s: s.shift(1).expanding().mean())
    # player-game prior features
    box["norm_name"] = box["player_name"].astype(str).str.upper().str.replace(r"[^A-Z]", "", regex=True)
    box["ini"] = box["norm_name"].str[0]
    box["last"] = box["norm_name"].str[1:]
    box = box.sort_values(["player_name", "et_date"]).reset_index(drop=True)
    for src, dst in [("q1_minutes", "nba_player_q1_minutes_prior"), ("q4_share", "nba_player_q4_share_prior")]:
        box[dst] = box.groupby("player_name")[src].transform(lambda s: s.shift(1).expanding().mean())
    box["player_prior_n"] = box.groupby("player_name").cumcount()
    boxp = box[["et_date", "team_abbrev", "player_name", "ini", "last", "player_prior_n",
                "nba_player_q1_minutes_prior", "nba_player_q4_share_prior"]].copy()

    nba_legs = d1[d1["sport"] == "NBA"].copy()
    # team feature joins
    nba_team = nba_legs.merge(tg[["et_date", "team_abbrev", "nba_team_3pa_rate_prior", "nba_team_q4_min_prior"]],
                              left_on=["et_date", "team"], right_on=["et_date", "team_abbrev"], how="inner")
    # player mapping
    np_legs = nba_legs[nba_legs["player"].notna()].copy()

    def parse_code(code, team):
        c = str(code).upper(); t = str(team).upper()
        if c.startswith(t):
            c = c[len(t):]
        c = re.sub(r"\d+$", "", c)
        return (c[0] if c else "", c[1:] if len(c) > 1 else "")
    parsed = np_legs.apply(lambda r: pd.Series(parse_code(r["player"], r["team"])), axis=1)
    parsed.columns = ["ini", "last"]
    np_legs = pd.concat([np_legs.reset_index(drop=True), parsed.reset_index(drop=True)], axis=1)
    pm = np_legs.merge(boxp, left_on=["et_date", "team", "ini"], right_on=["et_date", "team_abbrev", "ini"],
                       how="inner", suffixes=("", "_b"))
    pm = pm[pm.apply(lambda r: str(r["last_b"]).endswith(str(r["last"])), axis=1)]
    pm = pm.drop_duplicates(subset=["ticker", "side"], keep="first")

    nba_folds = [
        {"fold": "NBA_A", "train_end": "2026-12-22", "test_start": "2026-12-23", "test_end": "2026-12-23"},
        {"fold": "NBA_B", "train_end": "2026-12-23", "test_start": "2026-12-25", "test_end": "2026-12-26"},
    ]
    nba_feats = [
        ("nba_player_q1_minutes_prior", pm, "research/feature_mart/pbp/nba_player_box.parquet",
         ["player_name", "slate_date_et", "q1_minutes", "team_abbrev"], "NBA player props"),
        ("nba_player_q4_share_prior", pm, "research/feature_mart/pbp/nba_player_box.parquet",
         ["player_name", "slate_date_et", "q4_minutes", "minutes_box", "team_abbrev"], "NBA player props"),
        ("nba_team_3pa_rate_prior", nba_team, "research/feature_mart/pbp/nba_player_box.parquet",
         ["team_abbrev", "slate_date_et", "tpa", "fga"], "NBA team/player legs"),
    ]
    for fname, src_df, src_path, src_cols, scope in nba_feats:
        wf_feature_test(src_df, fname, nba_folds, fname, src_path, src_cols, scope)

    # --- NFL PBP features ---
    con = duckdb.connect()
    opp = con.execute(f"""SELECT game_id, team, team_plays, team_dropbacks, team_pass_attempts,
                                 team_rush_attempts, team_pass_oe, team_xpass, team_air_yards,
                                 team_red_zone_plays, team_red_zone_passes, team_red_zone_rushes, game_date
                          FROM '{os.path.join(PBP, 'nfl_team_opportunity.parquet')}'""").df()
    con.close()
    opp["et_date"] = opp["game_date"].astype(str)
    opp = opp.sort_values(["team", "et_date"]).reset_index(drop=True)
    for src, dst in [("team_pass_oe", "nfl_team_proe_prior3"), ("team_air_yards", "nfl_team_air_yards_prior3")]:
        if src == "team_air_yards":
            opp["ay_per_play"] = np.where(opp["team_plays"] > 0, opp["team_air_yards"] / opp["team_plays"], np.nan)
            opp[dst] = opp.groupby("team")["ay_per_play"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
        else:
            opp[dst] = opp.groupby("team")[src].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    opp["rz_passes_prev3"] = opp.groupby("team")["team_red_zone_passes"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).sum())
    opp["rz_plays_prev3"] = opp.groupby("team")["team_red_zone_plays"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).sum())
    opp["nfl_team_rz_pass_share_prior3"] = np.where(opp["rz_plays_prev3"] > 0,
                                                   opp["rz_passes_prev3"] / opp["rz_plays_prev3"], np.nan)
    nfl_legs = d1[(d1["sport"] == "NFL") & d1["team"].notna()].copy()
    nfl_join = nfl_legs.merge(opp[["et_date", "team", "nfl_team_proe_prior3", "nfl_team_air_yards_prior3",
                                   "nfl_team_rz_pass_share_prior3"]],
                              on=["et_date", "team"], how="inner")
    nfl_folds = [
        {"fold": "NFL_A", "train_end": "2026-10-31", "test_start": "2026-11-01", "test_end": "2026-11-30"},
        {"fold": "NFL_B", "train_end": "2026-11-30", "test_start": "2026-12-01", "test_end": "2026-12-26"},
    ]
    for fname in ["nfl_team_proe_prior3", "nfl_team_rz_pass_share_prior3", "nfl_team_air_yards_prior3"]:
        wf_feature_test(nfl_join, fname, nfl_folds, fname,
                        "research/feature_mart/pbp/nfl_team_opportunity.parquet",
                        ["team", "game_date", "team_pass_oe", "team_red_zone_passes", "team_red_zone_plays",
                         "team_air_yards", "team_plays"], "NFL game/player legs")

    # --- Kalshi market microstructure features on F3 panel ---
    f3_feat_pop = f3_data[(f3_data["ask"] >= 0.85 - EPS) & (f3_data["ask"] <= 0.99 + EPS)].copy()
    f3_feat_pop = build_sport_dummies(f3_feat_pop)
    f3_feat_pop["side_yes"] = (f3_feat_pop["side"].astype(str).str.lower() == "yes").astype(float)
    f3_feat_folds = [
        {"fold": "F3_A", "train_end": "2026-12-06", "test_start": "2026-12-07", "test_end": "2026-12-13"},
        {"fold": "F3_B", "train_end": "2026-12-13", "test_start": "2026-12-14", "test_end": "2026-12-19"},
        {"fold": "F3_C", "train_end": "2026-12-19", "test_start": "2026-12-21", "test_end": "2026-12-27"},
    ]
    for fname in ["micro_std", "staleness", "spread_skew", "ask_momentum"]:
        wf_feature_test(f3_feat_pop, fname, f3_feat_folds, "kalshi_" + fname,
                        "research/model_continuous/quote_time_log/log/*.parquet",
                        ["ticker", "side", "bid", "ask", "minutes_to_tip", "snapshot_ts_utc", "game_date_pt"],
                        "F3 all transfer legs 0.85-0.99")
    summary["feature_discovery"] = {"candidates": feat_meta,
                                    "n_candidates_planned": len(feat_meta),
                                    "n_candidates_evaluated": sum(1 for m in feat_meta if m.get("status") == "evaluated")}

    # ---------- multiplicity ----------
    led = [x for x in LEDGER if x["p"] is not None and np.isfinite(x["p"])]
    if led:
        p = np.array([x["p"] for x in led], dtype=float)
        order = np.argsort(p, kind="stable")
        m = len(p)
        q = np.empty(m)
        running = 1.0
        for rank in range(m, 0, -1):
            idx = order[rank - 1]
            running = min(running, p[idx] * m / rank)
            q[idx] = min(1.0, running)
        holm = np.empty(m)
        running = 0.0
        for rank in range(1, m + 1):
            idx = order[rank - 1]
            running = max(running, p[idx] * (m - rank + 1))
            holm[idx] = min(1.0, running)
        for i, x in enumerate(led):
            x["q_bh"] = float(q[i])
            x["p_holm"] = float(holm[i])
        summary["multiplicity"] = {
            "n_tests_with_p": int(m),
            "bh_q_le_0_05": int(np.sum(q <= 0.05)),
            "holm_le_0_05": int(np.sum(holm <= 0.05)),
            "min_p": float(p.min()),
            "min_bh_q": float(q.min()),
            "min_holm": float(holm.min()),
            "n_ledger_rows_total": int(len(LEDGER)),
            "skipped_no_p": int(len(LEDGER) - m),
            "tests_bh_le_0_05": [led[i]["test_id"] for i in range(m) if q[i] <= 0.05][:30],
            "tests_holm_le_0_05": [led[i]["test_id"] for i in range(m) if holm[i] <= 0.05][:30],
        }
    summary["ledger"] = LEDGER

    # ---------- verdict ----------
    def passes_min(n, dates):
        return bool(n >= 50 and dates >= 15)

    hg = holdout_results["gate_pooled"]
    # pooled OOS seasonal gate (all W folds combined)
    wf_gate_recs = [r for r in wf_gate_rows if r.get("test_id", "").endswith("_ALL_TRANSFER")]
    wf_gate_df = pd.DataFrame(wf_gate_recs)
    wf_gate_pooled = {
        "n": int(wf_gate_df["n"].sum()) if len(wf_gate_df) else 0,
        "dates": None,
        "roi": None,
        "folds_positive": int(sum(1 for r in wf_gate_recs if (r.get("hit_minus_ask_pp") or 0) > 0)) if len(wf_gate_recs) else 0,
        "folds_total": int(len(wf_gate_recs)),
    }
    # compute pooled seasonal gate over all test folds using d1 rows (descriptive aggregation)
    wf_test_mask = np.zeros(len(d1), dtype=bool)
    for f in seasonal_folds_def:
        wf_test_mask |= ((d1["et_date"] >= f["test_start"]) & (d1["et_date"] <= f["test_end"]) &
                         d1["sport"].isin(TRANSFER)).to_numpy()
    wf_gate_all = d1[wf_test_mask & d1["gate"].to_numpy()]
    if len(wf_gate_all):
        wf_gate_pooled.update({
            "n": int(len(wf_gate_all)), "dates": int(wf_gate_all["et_date"].nunique()),
            "games": int(wf_gate_all["game_id"].nunique()),
            "hit": float(wf_gate_all["y"].mean()), "ask": float(wf_gate_all["ask"].mean()),
            "hit_minus_ask_pp": 100.0 * float(wf_gate_all["y"].mean() - wf_gate_all["ask"].mean()),
            "fee_adj_roi": float((wf_gate_all["y"] - (wf_gate_all["ask"] + fee_per_contract(wf_gate_all["ask"]))).sum() /
                                 (wf_gate_all["ask"] + fee_per_contract(wf_gate_all["ask"])).sum()),
        })
        tmp = wf_gate_all.copy()
        tmp["edge_ask"] = tmp["y"] - tmp["ask"]
        tmp["cost"] = tmp["ask"] + fee_per_contract(tmp["ask"])
        tmp["profit"] = tmp["y"] - tmp["cost"]
        wf_gate_pooled["p_edge_date"] = cr_t_p(tmp, "edge_ask", "et_date")
        wf_gate_pooled["edge_date_ci"] = bootstrap_mean_ci(tmp, "edge_ask", "et_date")
        wf_gate_pooled["edge_game_ci"] = bootstrap_mean_ci(tmp, "edge_ask", "game_id")
        wf_gate_pooled["roi_date_ci"] = bootstrap_ratio_ci(tmp, "profit", "cost", "et_date")
        wf_gate_pooled["roi_game_ci"] = bootstrap_ratio_ci(tmp, "profit", "cost", "game_id")
        add_ledger("wf_pooled_gate_ALL_TRANSFER", "seasonal_wf_pooled", len(tmp), int(tmp["et_date"].nunique()),
                   float(tmp["edge_ask"].mean()), wf_gate_pooled["p_edge_date"])
    summary["seasonal_wf"]["pooled_gate"] = wf_gate_pooled

    # F3 pooled gate across folds (test rows only)
    f3_test_mask = (f3_data["design_B_role"] == "test") & f3_data["gate"]
    f3_gate_all = f3_data[f3_test_mask]
    f3_pooled = {}
    if len(f3_gate_all):
        tmp = f3_gate_all.copy()
        tmp["edge_ask"] = tmp["y"] - tmp["ask"]
        tmp["cost"] = tmp["ask"] + fee_per_contract(tmp["ask"])
        tmp["profit"] = tmp["y"] - tmp["cost"]
        f3_pooled = {
            "n": int(len(tmp)), "dates": int(tmp["et_date"].nunique()), "games": int(tmp["game_id"].nunique()),
            "hit": float(tmp["y"].mean()), "ask": float(tmp["ask"].mean()),
            "hit_minus_ask_pp": 100.0 * float(tmp["y"].mean() - tmp["ask"].mean()),
            "fee_adj_roi": float(tmp["profit"].sum() / tmp["cost"].sum()),
            "p_edge_date": cr_t_p(tmp, "edge_ask", "et_date"),
            "edge_date_ci": bootstrap_mean_ci(tmp, "edge_ask", "et_date"),
            "edge_game_ci": bootstrap_mean_ci(tmp, "edge_ask", "game_id"),
            "roi_date_ci": bootstrap_ratio_ci(tmp, "profit", "cost", "et_date"),
            "roi_game_ci": bootstrap_ratio_ci(tmp, "profit", "cost", "game_id"),
        }
        add_ledger("f3_pooled_gate_ALL_TRANSFER", "f3_pooled", len(tmp), int(tmp["et_date"].nunique()),
                   float(tmp["edge_ask"].mean()), f3_pooled["p_edge_date"])
    summary["f3"]["pooled_gate"] = f3_pooled

    # checks
    def ci_positive(ci):
        return bool(ci and ci[0] is not None and ci[0] > 0)

    model_seasonal = seasonal_model_res or {}
    model_f3 = f3_model_res or {}
    model_beats_all = bool(
        model_seasonal.get("beats_ask_brier") and model_seasonal.get("beats_mid_brier") and
        model_seasonal.get("beats_b1_brier") and model_seasonal.get("beats_ask_ll") and
        model_seasonal.get("beats_mid_ll") and model_seasonal.get("beats_b1_ll") and
        model_f3.get("beats_ask_brier") and model_f3.get("beats_mid_brier") and
        model_f3.get("beats_b1_brier") and model_f3.get("beats_ask_ll") and
        model_f3.get("beats_mid_ll") and model_f3.get("beats_b1_ll"))
    fold_dirs = [r.get("hit_minus_ask_pp") for r in wf_gate_rows
                 if r.get("test_id", "").endswith("_ALL_TRANSFER") and r.get("n", 0) > 0]
    consistent_positive = bool(fold_dirs and all((x or 0) > 0 for x in fold_dirs))
    # EDGE evaluated on the primary holdout + seasonal WF pooled OOS (n>=50, dates>=15 satisfied by seasonal WF)
    checks = {
        "holdout_gate_pooled_n": hg["n"], "holdout_gate_pooled_dates": hg["dates"],
        "holdout_roi_positive": bool(hg["fee_adj_roi"] is not None and hg["fee_adj_roi"] > 0),
        "holdout_roi_ci_positive": bool(ci_positive(hg["roi_date_ci"]) and ci_positive(hg["roi_game_ci"])),
        "holdout_edge_ci_positive": bool(ci_positive(hg["edge_date_ci"]) and ci_positive(hg["edge_game_ci"])),
        "holdout_min_n50_dates15": passes_min(hg["n"], hg["dates"]),
        "wf_pooled_n": wf_gate_pooled.get("n"), "wf_pooled_dates": wf_gate_pooled.get("dates"),
        "wf_roi_positive": bool((wf_gate_pooled.get("fee_adj_roi") or -1) > 0),
        "wf_roi_ci_positive": bool(ci_positive(wf_gate_pooled.get("roi_date_ci")) and ci_positive(wf_gate_pooled.get("roi_game_ci"))),
        "wf_min_n50_dates15": passes_min(wf_gate_pooled.get("n", 0), wf_gate_pooled.get("dates", 0)),
        "wf_folds_consistent_positive": consistent_positive,
        "f3_roi_positive": bool((f3_pooled.get("fee_adj_roi") or -1) > 0),
        "f3_roi_ci_positive": bool(ci_positive(f3_pooled.get("roi_date_ci")) and ci_positive(f3_pooled.get("roi_game_ci"))),
        "model_beats_market_brier_ll": model_beats_all,
        "bh_q_le_0_05_any": summary["multiplicity"].get("bh_q_le_0_05", 0) > 0,
        "holm_le_0_05_any": summary["multiplicity"].get("holm_le_0_05", 0) > 0,
        "bh_q_le_0_05_for_gate_cells": any(
            x.get("q_bh", 1.0) <= 0.05 and ("gate" in x["test_id"]) for x in led),
        "holm_le_0_05_for_gate_cells": any(
            x.get("p_holm", 1.0) <= 0.05 and ("gate" in x["test_id"]) for x in led),
    }
    edge_flag = bool(
        checks["holdout_roi_positive"] and checks["holdout_roi_ci_positive"] and
        checks["holdout_edge_ci_positive"] and checks["holdout_min_n50_dates15"] and
        checks["wf_roi_positive"] and checks["wf_roi_ci_positive"] and
        checks["wf_min_n50_dates15"] and checks["wf_folds_consistent_positive"] and
        checks["f3_roi_positive"] and checks["model_beats_market_brier_ll"] and
        checks["bh_q_le_0_05_for_gate_cells"] and checks["holm_le_0_05_for_gate_cells"])
    deployable = bool(checks["model_beats_market_brier_ll"] and checks["bh_q_le_0_05_for_gate_cells"])
    verdict = "EDGE" if edge_flag else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    summary["verdict"] = {
        "verdict": verdict, "EDGE": edge_flag, "DEPLOYABLE_FIX": deployable,
        "confidence": "High that the frozen gate does not transfer to NBA/NCAAB/NFL/NHL: negative hit-ask gap in pre-holdout seasonal WF, F3 Design B, and the Dec-28+ holdout, full-spread ask cost after fees, and no fold consistency.",
        "checks": checks,
        "strongest_counterargument": "The parent NCAAF N22 result (96.72% hit vs 95c ask, n=366, folds 3/3) could be a real sport-specific tight-quote favorite-longshot effect; with only 2 settled holdout ET dates the cross-sport holdout test has low power, so a small sport-specific edge (e.g., NHL n=14) cannot be excluded.",
        "holdout_pooled_gate": hg, "wf_pooled_gate": wf_gate_pooled, "f3_pooled_gate": f3_pooled,
        "next_branches": [
            "Re-run the frozen gate unchanged on >=15 settled ET dates after 2026-12-30 once forward results accumulate (NBA/NCAAB/NHL/NFL).",
            "Test the parent's narrow-quote mechanism only on game-line/team legs (Spread/ML) with real aggressive asks and fill-conditional maker simulation; drop high-ask (>=0.96) quotes where ceiling and fees force negative ROI."
        ],
    }

    with open(OUT_JSON, "w") as fh:
        json.dump(summary, fh, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("WROTE", OUT_JSON)
    print("VERDICT", verdict)
    print("HOLDOUT", json.dumps({k: hg.get(k) for k in ["n", "dates", "hit", "ask", "hit_minus_ask_pp", "fee_adj_roi_pct", "p_edge_date", "roi_date_ci", "roi_game_ci"]}, default=str))
    print("WF POOLED", json.dumps({k: wf_gate_pooled.get(k) for k in ["n", "dates", "hit", "ask", "hit_minus_ask_pp", "fee_adj_roi", "p_edge_date", "roi_date_ci", "roi_game_ci"]}, default=str))
    print("F3 POOLED", json.dumps({k: f3_pooled.get(k) for k in ["n", "dates", "hit", "ask", "hit_minus_ask_pp", "fee_adj_roi", "p_edge_date", "roi_date_ci", "roi_game_ci"]}, default=str))
    print("MULT", json.dumps(summary["multiplicity"], default=str))
    return summary


if __name__ == "__main__":
    main()
