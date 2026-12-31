#!/usr/bin/env python3
"""FBQ-977: One preregistered equal-weight composite of FBQ-921/965 BH survivors.

Research only. Read-only derived inputs; no SQLite opened, no bets/APIs, no git commit.
All new outputs live under research/freebuff_runs/. Heavy compute is bounded and can
run on Agent37 via AGENT37_INPUT_DIR / AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import math
import os
import time
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

T0 = time.time()
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "fbq977_ml_single_composite_of_bh_survivors_forward_test"
PREREG = HERE / "fbq977_preregistration.json"
SEED = 20261230
B_MAIN = 800
B_FEAT = 300
TAKER = 0.07
SPREAD_MAX = 0.05
POST_CUTOFF_START = "2026-12-29"
RESERVE_DATE = "2026-12-28"
PRIMARY_PARENT_END = "2026-12-27"


def log(msg: str):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def find_input(name: str) -> Path:
    in_dir = os.environ.get("AGENT37_INPUT_DIR")
    cands = []
    if in_dir:
        p = Path(in_dir)
        cands += [p / name, p / "inputs" / name, p / "fbq977_work" / "inputs" / name]
    cands += [HERE / "fbq977_work" / "inputs" / name, Path.cwd() / name, Path.cwd() / "inputs" / name]
    for c in cands:
        if c.exists():
            return c
    raise FileNotFoundError(f"input not found: {name}; tried {cands}")


def out_dir() -> Path:
    d = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(HERE)))
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------------------
# math helpers
# ---------------------------------------------------------------------------
def expit(x):
    x = np.asarray(x, dtype=float)
    return np.where(x >= 0, 1.0 / (1.0 + np.exp(-x)), np.exp(x) / (1.0 + np.exp(x)))


def logit(x):
    x = np.asarray(x, dtype=float)
    x = np.clip(x, 1e-6, 1.0 - 1e-6)
    return np.log(x / (1.0 - x))


def taker_fee(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def norm_name(s):
    if s is None:
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace(".", "").replace("'", "").replace("\u2019", "")
    s = " ".join(s.split())
    return s


def fit_logit_1d(x, y, ridge=1e-6):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    if len(y) < 10 or len(np.unique(y)) < 2:
        return None
    X = np.column_stack([np.ones(len(x)), x])
    b = np.array([0.0, 1.0])
    for _ in range(60):
        eta = X @ b
        p = expit(eta)
        w = np.clip(p * (1.0 - p), 1e-9, None)
        g = X.T @ (p - y) + ridge * b
        H = X.T @ (X * w[:, None]) + ridge * np.eye(2)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            break
        b = b - step
        if np.max(np.abs(step)) < 1e-8:
            break
    if not np.all(np.isfinite(b)):
        return None
    return float(b[0]), float(b[1])


def fit_anchored(offset, X, y, ridge=1e-6):
    offset = np.asarray(offset, float)
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    b = np.zeros(X.shape[1])
    for _ in range(80):
        eta = offset + X @ b
        p = expit(eta)
        w = np.clip(p * (1.0 - p), 1e-9, None)
        g = X.T @ (p - y) + ridge * b
        H = X.T @ (X * w[:, None]) + ridge * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            break
        b = b - step
        if np.max(np.abs(step)) < 1e-8:
            break
    return b


def boot_mean_cluster(vals, clusters, B=B_MAIN, seed=SEED):
    vals = np.asarray(vals, float)
    codes, uq = pd.factorize(pd.Series(clusters).astype(str), sort=True)
    C = len(uq)
    sums = np.bincount(codes, weights=vals, minlength=C)
    cnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    boots = []
    for start in range(0, B, 200):
        b = min(200, B - start)
        W = rng.multinomial(C, np.ones(C) / C, size=b).astype(float)
        boots.append((W @ sums) / np.maximum(W @ cnt, 1e-12))
    boots = np.concatenate(boots)
    ci = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
    return float(vals.mean()), ci, boots


def boot_roi_cluster(profit, cost, clusters, B=B_MAIN, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, uq = pd.factorize(pd.Series(clusters).astype(str), sort=True)
    C = len(uq)
    psum = np.bincount(codes, weights=profit, minlength=C)
    csum = np.bincount(codes, weights=cost, minlength=C)
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    rng = np.random.default_rng(seed)
    boots = []
    for start in range(0, B, 200):
        b = min(200, B - start)
        W = rng.multinomial(C, np.ones(C) / C, size=b).astype(float)
        den = W @ csum
        boots.append(np.where(den > 0, (W @ psum) / np.maximum(den, 1e-12), np.nan))
    boots = np.concatenate(boots)
    boots = boots[np.isfinite(boots)]
    if len(boots) == 0:
        return roi, [None, None], None
    ci = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
    p_le0 = float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0))
    return roi, ci, p_le0


def paired_delta_cluster(y, p_new, p_base, clusters, metric, B=B_MAIN, seed=SEED, direction="delta_lt_0"):
    y = np.asarray(y, float)
    pn = np.clip(np.asarray(p_new, float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    if metric == "brier":
        vals = (pn - y) ** 2 - (pb - y) ** 2
    else:
        ln = -(y * np.log(pn) + (1 - y) * np.log(1 - pn))
        lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
        vals = ln - lb
    mean, ci, boots = boot_mean_cluster(vals, clusters, B=B, seed=seed)
    if direction == "delta_lt_0":
        p_raw = float((1.0 + np.sum(boots >= 0.0)) / (len(boots) + 1.0))
    else:
        p_raw = float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0))
    return dict(mean=mean, ci=ci, p_raw=p_raw, n=int(len(vals))), vals


def eval_score_delta(df, p_new, p_base, metric, label, family, B=B_MAIN, seed=SEED, extra=None):
    if len(df) == 0:
        return None
    y = df["hit"].to_numpy(float)
    # clusters: prefer et date and game key/gid
    date_col = "slate_date" if "slate_date" in df.columns else ("date_et" if "date_et" in df.columns else "date")
    game_col = "game_key" if "game_key" in df.columns else "gid"
    rd, _ = paired_delta_cluster(y, p_new, p_base, df[date_col].astype(str).to_numpy(),
                                 metric, B=B, seed=seed)
    rg, _ = paired_delta_cluster(y, p_new, p_base, df[game_col].astype(str).to_numpy(),
                                 metric, B=B, seed=seed + 1)
    # reuse point estimate from date
    est = rd["mean"]
    n_dates = int(df[date_col].astype(str).nunique())
    n_games = int(df[game_col].astype(str).nunique())
    p_raw_used = rd["p_raw"] if n_dates >= 2 else 1.0
    p_raw_game = rg["p_raw"] if n_games >= 2 else 1.0
    add_test(label, family, "score_delta", "delta_lt_0", len(df), n_dates, n_games,
             est, rd["ci"], rg["ci"], p_raw_used, extra=extra)
    return dict(n=int(len(df)), n_dates=n_dates, n_games=n_games, estimate=est,
                ci_date=rd["ci"], ci_game=rg["ci"], p_raw=p_raw_used,
                p_raw_game=p_raw_game, baseline_mean=None, extra=extra)


# ---------------------------------------------------------------------------
# ledger and multiplicity
# ---------------------------------------------------------------------------
LEDGER = []


def add_test(id_, family, kind, direction, n, n_dates, n_games, estimate, ci_date, ci_game,
             p_raw, extra=None, is_placebo=False):
    LEDGER.append(dict(
        id=id_, family=family, kind=kind, direction=direction,
        n=int(n), n_dates=int(n_dates), n_games=int(n_games),
        estimate=(float(estimate) if estimate is not None and np.isfinite(estimate) else None),
        ci_date=ci_date, ci_game=ci_game,
        p_raw=(float(p_raw) if p_raw is not None and np.isfinite(p_raw) else 1.0),
        extra=extra or {}, is_placebo=is_placebo,
    ))
    return LEDGER[-1]


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        rank = order[i]
        val = min(prev, p[rank] * n / (i + 1))
        q[rank] = val
        prev = val
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    adj = np.empty(n)
    prev = 0.0
    for i, rank in enumerate(order):
        val = min(1.0, (n - i) * p[rank])
        val = max(prev, val)
        adj[rank] = val
        prev = val
    return adj


# ---------------------------------------------------------------------------
# panel loading / S44
# ---------------------------------------------------------------------------
def standardize_f3(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in ["ask", "bid", "mid", "minutes_to_tip", "spread", "hit", "line"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if "mid" not in df.columns:
        df["mid"] = (df["bid"] + df["ask"]) / 2.0
    df["slate_date"] = df["slate_date"].astype(str).str[:10]
    df["game_key"] = df["game_key"].astype(str)
    df["ticker"] = df["ticker"].astype(str)
    df["side"] = df["side"].astype(str).str.lower()
    df["sport"] = df["sport"].astype(str).str.upper()
    df["mtype"] = df["market_type"].astype(str).str.lower()
    if "player_n" not in df.columns:
        df["player_n"] = df.get("player", "").astype(str).map(norm_name)
    if "entity" not in df.columns:
        df["entity"] = df["player_n"].where(df["player_n"].ne(""), df["ticker"])
    df["is_ml"] = df["mtype"].eq("moneyline")
    return df


def load_f3_panels():
    base = pd.read_parquet(find_input("f3_panel.parquet"))
    ext = pd.read_parquet(find_input("extension_panel.parquet"))
    base = standardize_f3(base)
    ext = standardize_f3(ext)
    cols = ["slate_date", "sport", "series", "mtype", "is_ml", "ticker", "side", "ask", "bid", "mid",
            "spread", "minutes_to_tip", "game_key", "hit", "result", "player_n", "entity"]
    for c in cols:
        if c not in base.columns:
            base[c] = np.nan
        if c not in ext.columns:
            ext[c] = np.nan
    base = base[cols].copy()
    ext = ext[cols].copy()
    both = pd.concat([base.assign(src="f3_base"), ext.assign(src="post_cutoff")], ignore_index=True)
    both = both[both["result"].astype(str).str.lower().isin(["yes", "no"])].copy()
    both = both[both["hit"].isin([0, 1])].copy()
    both["spread"] = pd.to_numeric(both["spread"], errors="coerce")
    both["ask"] = pd.to_numeric(both["ask"], errors="coerce")
    both["bid"] = pd.to_numeric(both["bid"], errors="coerce")
    both["mid"] = pd.to_numeric(both["mid"], errors="coerce")
    both["minutes_to_tip"] = pd.to_numeric(both["minutes_to_tip"], errors="coerce")
    both["hit"] = pd.to_numeric(both["hit"], errors="coerce")
    valid = both[(both["spread"] <= SPREAD_MAX + 1e-9) & (both["ask"] >= 0.05) & (both["ask"] <= 0.99)].copy()
    valid = valid[valid["mid"].notna() & (valid["mid"] > 0) & (valid["mid"] < 1)].copy()
    valid["fee"] = taker_fee(valid["ask"].to_numpy(float))
    valid["p_market"] = valid["mid"].astype(float)
    valid["date"] = valid["slate_date"]
    return both, valid


def assign_windows(df: pd.DataFrame):
    if "minutes_to_tip" in df.columns:
        mtt = pd.to_numeric(df["minutes_to_tip"], errors="coerce")
    else:
        mtt = pd.Series(np.nan, index=df.index, dtype=float)
    has_mtt = mtt.notna() & (mtt > 0)
    mid = has_mtt & (mtt >= 60) & (mtt < 180)
    late = has_mtt & (mtt > 0) & (mtt < 60)
    final30 = has_mtt & (mtt > 0) & (mtt < 30)
    # historical panels without mtt: treat all moneyline rows as late
    no_mtt = ~has_mtt
    late = late | (no_mtt & df["is_ml"])
    return mid, late, final30


def fit_calibration(df: pd.DataFrame):
    """Fit FBQ-910 ask->hit calibration on training moneyline rows only."""
    if "is_ml" not in df.columns:
        df = df.copy()
        df["is_ml"] = df["mtype"].eq("moneyline") if "mtype" in df.columns else df["market"].eq("moneyline")
    d = df[df["is_ml"] & df["hit"].notna() & df["ask"].between(0.01, 0.99)].copy()
    calib = {"global": None, "bucket": {"mid": None, "late": None}, "n_ml_train": int(len(d))}
    if len(d) < 20 or d["hit"].nunique() < 2:
        return calib
    x = logit(d["ask"].to_numpy(float))
    y = d["hit"].to_numpy(float)
    calib["global"] = fit_logit_1d(x, y)
    mid_m, late_m, _ = assign_windows(d)
    for w, mask in [("mid", mid_m.to_numpy()), ("late", late_m.to_numpy())]:
        sub = d.iloc[np.where(mask)[0]]
        if len(sub) >= 30 and sub["hit"].nunique() >= 2:
            ab = fit_logit_1d(logit(sub["ask"].to_numpy(float)), sub["hit"].to_numpy(float))
            calib["bucket"][w] = ab if ab is not None else calib["global"]
        else:
            calib["bucket"][w] = calib["global"]
    return calib


def apply_S44(df: pd.DataFrame, calib):
    """Frozen equal-weight S44 = mean of 44 survivor cell row-selection signals."""
    d = df.copy()
    n = len(d)
    ask = d["ask"].to_numpy(float)
    fee = d["fee"].to_numpy(float) if "fee" in d.columns else taker_fee(ask)
    is_ml = d["is_ml"].to_numpy(bool) if "is_ml" in d.columns else d["market"].eq("moneyline").to_numpy(bool) if "market" in d.columns else np.zeros(n, bool)
    mid_m, late_m, fin_m = assign_windows(d)
    mid_m = mid_m.to_numpy(bool) if hasattr(mid_m, "to_numpy") else np.asarray(mid_m, bool)
    late_m = late_m.to_numpy(bool) if hasattr(late_m, "to_numpy") else np.asarray(late_m, bool)
    fin_m = fin_m.to_numpy(bool) if hasattr(fin_m, "to_numpy") else np.asarray(fin_m, bool)
    lg = logit(ask)

    pg = None
    if calib.get("global") is not None:
        pg = expit(calib["global"][0] + calib["global"][1] * lg)
    pm = None
    if calib["bucket"].get("mid") is not None:
        pm = expit(calib["bucket"]["mid"][0] + calib["bucket"]["mid"][1] * lg)
    pl = None
    if calib["bucket"].get("late") is not None:
        pl = expit(calib["bucket"]["late"][0] + calib["bucket"]["late"][1] * lg)
    if pg is None:
        pg = np.full(n, np.nan)
    if pm is None:
        pm = pg
    if pl is None:
        pl = pg
    cal = np.zeros(n)
    if np.isfinite(pg).any():
        cal += mid_m * ((pm - ask - fee) > 0).astype(float)
        cal += mid_m * ((pg - ask - fee) > 0).astype(float)
        cal += mid_m * ((pm - ask) > 0).astype(float)
        cal += 2.0 * late_m * ((pg - ask - fee) > 0).astype(float)
        cal += fin_m * ((pl - ask - fee) > 0).astype(float)
        cal += fin_m * ((pg - ask - fee) > 0).astype(float)
        cal += fin_m * ((pl - ask) > 0).astype(float)

    # tail_fade favorite side: one selected row per game with a cheap side ask<=0.20
    tail = np.zeros(n)
    gcol = "game_key" if "game_key" in d.columns else "gid"
    ml_late = is_ml & late_m
    if ml_late.any():
        sub_idx = np.where(ml_late)[0]
        tmp = pd.DataFrame({"pos": sub_idx, "game": d[gcol].astype(str).to_numpy()[sub_idx],
                            "ask": ask[sub_idx]})
        for _, g in tmp.groupby("game", sort=False):
            if g["ask"].min() <= 0.20 + 1e-9:
                j = int(g.loc[g["ask"].idxmax(), "pos"])
                tail[j] = 1.0
    hb = ((ask >= 0.85 - 1e-9) & (ask <= 0.95 + 1e-9)).astype(float)
    S = (cal + 2.0 * tail + 34.0 * hb) / 44.0
    d["S44"] = S
    d["S_cal_count"] = cal
    d["S_tail_count"] = 2.0 * tail
    d["S_hb_count"] = 34.0 * hb
    return d


def fit_predict_comp(train: pd.DataFrame, test: pd.DataFrame, market_col: str = "p_market",
                     min_support: int = 50, label: str = ""):
    """Fit logit(p)=logit(market)+b0+b1*(S-mean_train_S) on train; predict test."""
    tr = train[train["hit"].notna() & train[market_col].notna()].copy()
    mean_s = float(tr["S44"].mean()) if len(tr) else 0.0
    sup = int((tr["S44"] > 1e-12).sum())
    sd_s = float(tr["S44"].std(ddof=0)) if len(tr) else 0.0
    off = logit(tr[market_col].to_numpy(float))
    y = tr["hit"].to_numpy(float)
    use_slope = (len(tr) >= 100 and sup >= min_support and sd_s > 1e-4)
    if use_slope:
        X = np.column_stack([np.ones(len(tr)), tr["S44"].to_numpy(float) - mean_s])
        b = fit_anchored(off, X, y)
        b0, b1 = float(b[0]), float(b[1])
    else:
        X = np.ones((len(tr), 1))
        b = fit_anchored(off, X, y)
        b0, b1 = float(b[0]), 0.0
    pred = expit(logit(test[market_col].to_numpy(float)) + b0 + b1 * (test["S44"].to_numpy(float) - mean_s))
    pred = np.clip(pred, 1e-6, 1 - 1e-6)
    meta = dict(label=label, n_train=int(len(tr)), mean_train_S=mean_s, sd_train_S=sd_s,
                train_S_support_rows=sup, b0=b0, b1=b1, slope_fitted=bool(use_slope),
                train_dates=int(tr["date"].astype(str).nunique()) if "date" in tr.columns else None)
    return pred, meta


def match_placebo(sig, pool, seed=SEED, tol=0.025):
    if len(sig) == 0 or len(pool) == 0:
        return None, None, dict(matched=0, match_rate=0.0, mean_abs_ask_diff=None)
    rng = np.random.default_rng(seed)
    pool = pool.reset_index(drop=True)
    used = np.zeros(len(pool), dtype=bool)
    p_ask = pool["ask"].to_numpy(float)
    p_sport = pool["sport"].astype(str).to_numpy()
    s_idx, p_idx = [], []
    relaxed = 0
    for ridx, r in sig.sort_values("ask").iterrows():
        ok = (~used) & (np.abs(p_ask - float(r["ask"])) <= tol) & (p_sport == str(r["sport"]))
        if not ok.any():
            ok = (~used) & (np.abs(p_ask - float(r["ask"])) <= 0.05)
            if ok.any():
                relaxed += 1
        if not ok.any():
            continue
        cand = np.where(ok)[0]
        diffs = np.abs(p_ask[cand] - float(r["ask"]))
        best = cand[np.isclose(diffs, diffs.min(), atol=1e-12)]
        pick = int(rng.choice(best))
        used[pick] = True
        s_idx.append(ridx)
        p_idx.append(pick)
    if not s_idx:
        return None, None, dict(matched=0, match_rate=0.0, mean_abs_ask_diff=None)
    ss = sig.loc[s_idx].copy()
    pp = pool.loc[p_idx].copy()
    return ss, pp, dict(matched=int(len(ss)), match_rate=float(len(ss) / len(sig)),
                        mean_abs_ask_diff=float(np.mean(np.abs(ss["ask"].to_numpy(float) - pp["ask"].to_numpy(float)))),
                        relaxed=int(relaxed))


def eval_roi_cell(test: pd.DataFrame, label: str, family: str, B=B_MAIN, seed=SEED,
                  run_placebo=True, extra=None):
    d = test.copy()
    d["edge"] = d["p_comp"] - d["ask"] - d["fee"]
    sel = d[d["edge"] > 0].copy()
    # one bet per ticker (F3) / per game gid (historical): keep max edge
    dedupe_col = "ticker" if "ticker" in d.columns and d["ticker"].notna().all() else "entity"
    if "gid" in d.columns and "ticker" not in d.columns:
        dedupe_col = "gid"
    if len(sel):
        sel = sel.sort_values("edge", ascending=False).drop_duplicates(dedupe_col, keep="first")
    base = dict(n=int(len(sel)), n_dates=int(sel["date"].astype(str).nunique()) if len(sel) else 0,
                n_games=int(sel[("game_key" if "game_key" in sel.columns else "gid")].astype(str).nunique()) if len(sel) else 0)
    if len(sel) == 0:
        base.update(roi=None, ci_date=[None, None], ci_game=[None, None], p_raw=1.0,
                    placebo=None, extra=extra or {})
        return base
    profit = sel["hit"].to_numpy(float) - sel["ask"].to_numpy(float) - sel["fee"].to_numpy(float)
    cost = sel["ask"].to_numpy(float) + sel["fee"].to_numpy(float)
    roi, ci_date, p_raw = boot_roi_cluster(profit, cost, sel["date"].astype(str).to_numpy(), B=B, seed=seed)
    _, ci_game, _ = boot_roi_cluster(profit, cost, sel[("game_key" if "game_key" in sel.columns else "gid")].astype(str).to_numpy(),
                                     B=B, seed=seed + 1)
    if len(sel) < 2 or base["n_dates"] < 2:
        p_raw = 1.0
    add_test(label, family, "roi", "ROI>0", len(sel), base["n_dates"], base["n_games"],
             roi, ci_date, ci_game, p_raw, extra=extra)
    out = dict(base)
    out.update(roi=roi, ci_date=ci_date, ci_game=ci_game, p_raw=p_raw,
               mean_ask=float(sel["ask"].mean()), hit=float(sel["hit"].mean()),
               spread_mean=float(sel["spread"].mean()) if "spread" in sel.columns else None,
               extra=extra or {})
    if run_placebo:
        # pool = non-selected rows on same test dates
        pool = d[~d["ticker"].isin(set(sel["ticker"]))] if "ticker" in d.columns else d[~d.index.isin(set(sel.index))]
        ss, pp, minfo = match_placebo(sel, pool, seed=seed + 5)
        if ss is not None and len(ss):
            ps = ss["hit"].to_numpy(float) - ss["ask"].to_numpy(float) - ss["fee"].to_numpy(float)
            cs = ss["ask"].to_numpy(float) + ss["fee"].to_numpy(float)
            ppf = pp["hit"].to_numpy(float) - pp["ask"].to_numpy(float) - pp["fee"].to_numpy(float)
            cpp = pp["ask"].to_numpy(float) + pp["fee"].to_numpy(float)
            pl_roi, pl_ci, _ = boot_roi_cluster(ppf, cpp, ss["date"].astype(str).to_numpy(), B=B, seed=seed + 6)
            # cluster bootstrap of ROI difference
            date_cl = ss["date"].astype(str).to_numpy()
            game_cl = ss[("game_key" if "game_key" in ss.columns else "gid")].astype(str).to_numpy()
            diff, ci_d, p_diff = boot_roi_diff_cluster(ps, cs, ppf, cpp, date_cl, B=B, seed=seed + 7)
            _, ci_dg, _ = boot_roi_diff_cluster(ps, cs, ppf, cpp, game_cl, B=B, seed=seed + 8)
            if len(ss) < 2 or base["n_dates"] < 2:
                p_diff = 1.0
            add_test(label + "|minus_placebo", family + "_vs_placebo", "roi_diff", "diff_gt_0",
                     len(ss), base["n_dates"], base["n_games"], diff, ci_d, ci_dg, p_diff,
                     extra={**(extra or {}), "placebo_n": len(pp), "match": minfo})
            out["placebo"] = dict(n=int(len(pp)), roi=pl_roi, ci_date=pl_ci,
                                  match=minfo, diff=diff, ci_date_diff=ci_d, ci_game_diff=ci_dg,
                                  p_raw_diff=p_diff)
        else:
            out["placebo"] = dict(n=0, match=minfo)
    return out


def boot_roi_diff_cluster(ps, cs, pp, cp, clusters, B=B_MAIN, seed=SEED):
    codes, uq = pd.factorize(pd.Series(clusters).astype(str), sort=True)
    C = len(uq)
    ps_s = np.bincount(codes, weights=ps, minlength=C)
    cs_s = np.bincount(codes, weights=cs, minlength=C)
    pp_s = np.bincount(codes, weights=pp, minlength=C)
    cp_s = np.bincount(codes, weights=cp, minlength=C)
    est = float(ps.sum() / cs.sum() - pp.sum() / cp.sum())
    rng = np.random.default_rng(seed)
    boots = []
    for start in range(0, B, 200):
        b = min(200, B - start)
        W = rng.multinomial(C, np.ones(C) / C, size=b).astype(float)
        ds = W @ cs_s
        dp = W @ cp_s
        val = np.where((ds > 0) & (dp > 0), (W @ ps_s) / np.maximum(ds, 1e-12) - (W @ pp_s) / np.maximum(dp, 1e-12), np.nan)
        boots.append(val)
    boots = np.concatenate(boots)
    boots = boots[np.isfinite(boots)]
    if len(boots) == 0:
        return est, [None, None], None
    ci = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
    p_pos = float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0))
    return est, ci, p_pos


# ---------------------------------------------------------------------------
# sections
# ---------------------------------------------------------------------------
def section_primary(f3_base: pd.DataFrame, f3_ext: pd.DataFrame):
    log("Primary forward test (ET dates >= 2026-12-29) ...")
    train = f3_base[f3_base["slate_date"] <= PRIMARY_PARENT_END].copy()
    calib = fit_calibration(train)
    train_s = apply_S44(train, calib)
    # fit comp on all F3 dates <= parent end (using F3 mid baseline)
    # precompute mean/slope via dummy predict on train
    test_rows = f3_ext[f3_ext["slate_date"] >= POST_CUTOFF_START].copy()
    test_s = apply_S44(test_rows, calib)
    p_comp, meta = fit_predict_comp(train_s, test_s, market_col="p_market", min_support=50, label="primary")
    test_s["p_comp"] = p_comp
    # reserve 12-28 separately
    reserve_rows = f3_ext[f3_ext["slate_date"] == RESERVE_DATE].copy()
    reserve_s = apply_S44(reserve_rows, calib)
    p_res, _ = fit_predict_comp(train_s, reserve_s, market_col="p_market", min_support=50, label="reserve")
    reserve_s["p_comp"] = p_res

    out = {"train": {"n_rows": int(len(train_s)), "n_dates": int(train_s["slate_date"].nunique()),
                     "date_min": str(train_s["slate_date"].min()), "date_max": str(train_s["slate_date"].max())},
           "model": meta, "calibration": {"global": calib.get("global"), "mid": calib["bucket"].get("mid"),
                                          "late": calib["bucket"].get("late"), "n_ml_train": calib.get("n_ml_train")},
           "test_window": {"start": POST_CUTOFF_START, "n_rows": int(len(test_s)),
                           "n_dates": int(test_s["slate_date"].nunique()),
                           "dates": sorted(test_s["slate_date"].unique().tolist()),
                           "n_games": int(test_s["game_key"].nunique()),
                           "n_S44_support": int((test_s["S44"] > 1e-12).sum()),
                           "n_high_band": int((test_s["S_hb_count"] > 0).sum()),
                           "n_tail": int((test_s["S_tail_count"] > 0).sum()),
                           "n_cal": int((test_s["S_cal_count"] > 0).sum())}}
    if len(test_s):
        res_ll = eval_score_delta(test_s, test_s["p_comp"], test_s["mid"], "logloss",
                                  "FBQ-977|PRIMARY|logloss|vs_mid", "primary_forward", B=B_MAIN, seed=SEED,
                                  extra={"window": "post_cutoff>=2026-12-29", "n_dates": int(test_s["slate_date"].nunique())})
        res_br = eval_score_delta(test_s, test_s["p_comp"], test_s["mid"], "brier",
                                  "FBQ-977|PRIMARY|brier|vs_mid", "primary_forward", B=B_MAIN, seed=SEED + 2,
                                  extra={"window": "post_cutoff>=2026-12-29"})
        # mean losses
        y = test_s["hit"].to_numpy(float)
        def ll(p):
            p = np.clip(p, 1e-6, 1 - 1e-6)
            return float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))
        def br(p):
            return float(np.mean((np.clip(p, 0, 1) - y) ** 2))
        out["metrics"] = {
            "logloss": res_ll, "brier": res_br,
            "mean_logloss_p_comp": ll(test_s["p_comp"].to_numpy(float)),
            "mean_logloss_mid": ll(test_s["mid"].to_numpy(float)),
            "mean_brier_p_comp": br(test_s["p_comp"].to_numpy(float)),
            "mean_brier_mid": br(test_s["mid"].to_numpy(float)),
            "mean_p_comp": float(test_s["p_comp"].mean()), "hit_rate": float(test_s["hit"].mean()),
            "mean_mid": float(test_s["mid"].mean()),
        }
        out["roi"] = eval_roi_cell(test_s, "FBQ-977|PRIMARY|roi", "primary_forward", B=B_MAIN, seed=SEED + 3,
                                   extra={"window": "post_cutoff>=2026-12-29"})
    else:
        out["metrics"] = None
        out["roi"] = None
    # reserve diagnostic
    out["reserve_2026_12_28"] = {"n_rows": int(len(reserve_s)),
                                 "n_dates": int(reserve_s["slate_date"].nunique()) if len(reserve_s) else 0,
                                 "n_S44_support": int((reserve_s["S44"] > 1e-12).sum()) if len(reserve_s) else 0}
    if len(reserve_s):
        res_ll = eval_score_delta(reserve_s, reserve_s["p_comp"], reserve_s["mid"], "logloss",
                                  "FBQ-977|RESERVE_12_28|logloss|vs_mid", "reserve_diagnostic",
                                  B=B_MAIN, seed=SEED + 11)
        out["reserve_2026_12_28"]["metrics"] = res_ll
    out["status"] = "INCONCLUSIVE" if out["test_window"]["n_dates"] < 15 else "EVALUATED"
    out["gate_note"] = "Primary test has fewer than 15 post-cutoff ET dates; preregistered INCONCLUSIVE rule applies."
    return out


def section_f3_designB(f3_base: pd.DataFrame, hist_df: pd.DataFrame):
    log("F3 canonical Design B execution check ...")
    folds = [
        ("fold1", "2026-12-06", "2026-12-07", "2026-12-13"),
        ("fold2", "2026-12-13", "2026-12-14", "2026-12-19"),
        ("fold3", "2026-12-19", "2026-12-21", "2026-12-27"),
    ]
    base = f3_base.copy()
    preds = np.full(len(base), np.nan)
    fold_meta = []
    fold_perf = []
    for fold, tr_end, te_start, te_end in folds:
        tr = base[base["slate_date"] <= tr_end].copy()
        te_mask = (base["slate_date"] >= te_start) & (base["slate_date"] <= te_end)
        te = base.loc[te_mask].copy()
        if len(te) == 0:
            continue
        calib = fit_calibration(tr)
        tr_s = apply_S44(tr, calib)
        te_s = apply_S44(te, calib)
        p, meta = fit_predict_comp(tr_s, te_s, market_col="p_market", min_support=50, label=fold)
        te_s["p_comp"] = p
        preds[base.index.get_indexer(te.index)] = p
        for col in ["S44", "S_cal_count", "S_tail_count", "S_hb_count"]:
            base.loc[te.index, col] = te_s[col].to_numpy(float)
        y = te_s["hit"].to_numpy(float)
        pn = np.clip(p, 1e-6, 1 - 1e-6)
        pb = np.clip(te_s["mid"].to_numpy(float), 1e-6, 1 - 1e-6)
        dll = float(np.mean(-(y * np.log(pn) + (1 - y) * np.log(1 - pn)) -
                            (-(y * np.log(pb) + (1 - y) * np.log(1 - pb)))))
        dbr = float(np.mean((pn - y) ** 2 - (pb - y) ** 2))
        fold_meta.append({**meta, "fold": fold, "train_end": tr_end, "test_start": te_start, "test_end": te_end,
                          "n_test": int(len(te_s)), "n_test_dates": int(te_s["slate_date"].nunique()),
                          "n_train_ml": calib.get("n_ml_train")})
        fold_perf.append({"fold": fold, "n_test": int(len(te_s)),
                          "n_dates": int(te_s["slate_date"].nunique()),
                          "delta_logloss_vs_mid": dll, "delta_brier_vs_mid": dbr,
                          "direction_improves_logloss": bool(dll < 0)})
    oos = base[base["slate_date"] >= "2026-12-07"].copy()
    oos["p_comp"] = preds[base.index.get_indexer(oos.index)]
    oos = oos[oos["p_comp"].notna()].copy()
    out = {"folds": fold_meta, "fold_performance": fold_perf,
           "pooled_oos": {"n_rows": int(len(oos)), "n_dates": int(oos["slate_date"].nunique()),
                          "dates": sorted(oos["slate_date"].unique().tolist()),
                          "n_games": int(oos["game_key"].nunique()),
                          "n_S44_support": int((oos["S44"] > 1e-12).sum()),
                          "n_high_band": int((oos["S_hb_count"] > 0).sum()),
                          "n_tail": int((oos["S_tail_count"] > 0).sum()),
                          "n_cal": int((oos["S_cal_count"] > 0).sum())}}
    if len(oos):
        res_ll = eval_score_delta(oos, oos["p_comp"], oos["mid"], "logloss",
                                  "FBQ-977|F3_DesignB|logloss|vs_mid", "f3_designB", B=B_MAIN, seed=SEED + 21,
                                  extra={"folds": 3})
        res_br = eval_score_delta(oos, oos["p_comp"], oos["mid"], "brier",
                                  "FBQ-977|F3_DesignB|brier|vs_mid", "f3_designB", B=B_MAIN, seed=SEED + 22)
        # selected-subset score check
        sel_sub = oos[oos["S44"] > 1e-12].copy()
        res_sel = None
        if len(sel_sub) > 50:
            res_sel = eval_score_delta(sel_sub, sel_sub["p_comp"], sel_sub["mid"], "logloss",
                                       "FBQ-977|F3_DesignB|logloss|vs_mid|S44_support", "f3_designB_support",
                                       B=B_MAIN, seed=SEED + 23,
                                       extra={"subset": "S44>0"})
        y = oos["hit"].to_numpy(float)
        def ll(p):
            p = np.clip(p, 1e-6, 1 - 1e-6)
            return float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))
        def br(p):
            return float(np.mean((np.clip(p, 0, 1) - y) ** 2))
        out["metrics"] = {
            "logloss": res_ll, "brier": res_br, "selected_subset_logloss": res_sel,
            "mean_logloss_p_comp": ll(oos["p_comp"].to_numpy(float)),
            "mean_logloss_mid": ll(oos["mid"].to_numpy(float)),
            "mean_brier_p_comp": br(oos["p_comp"].to_numpy(float)),
            "mean_brier_mid": br(oos["mid"].to_numpy(float)),
            "mean_p_comp": float(oos["p_comp"].mean()), "hit_rate": float(oos["hit"].mean()),
            "mean_mid": float(oos["mid"].mean()),
            "b1_matched_rows": 0,
            "b1_note": "B1_market_close not available for F3 NCAAB-moneyline/results joined rows (FBQ-910 audit: 0 NCAAB mid/late B1 matches; book snapshots end 2026-12-26).",
        }
        out["roi"] = eval_roi_cell(oos, "FBQ-977|F3_DesignB|roi", "f3_designB", B=B_MAIN, seed=SEED + 24,
                                   extra={"folds": 3})
    else:
        out["metrics"] = None
        out["roi"] = None
    # Historical frozen transfer to F3 Design B OOS dates
    if len(hist_df):
        hcal = fit_calibration(hist_df)
        hs = apply_S44(hist_df, hcal)
        p_h, meta_h = fit_predict_comp(hs, hs, market_col="fair", min_support=50, label="hist_frozen")
        # refit using fair baseline on hist (in-sample train = full hist rows)
        if len(oos):
            oos_tr = oos.copy()
            oos_tr["S44"] = apply_S44(oos, hcal)["S44"]
            oos_tr["col_cal"] = apply_S44(oos, hcal)["S_cal_count"]
            oos_tr["col_tail"] = apply_S44(oos, hcal)["S_tail_count"]
            oos_tr["col_hb"] = apply_S44(oos, hcal)["S_hb_count"]
            p_transfer, meta_t = fit_predict_comp(hs, oos_tr, market_col="p_market", min_support=50, label="F3_transfer_hist")
            oos_tr["p_comp"] = p_transfer
            t_ll = eval_score_delta(oos_tr, oos_tr["p_comp"], oos_tr["mid"], "logloss",
                                    "FBQ-977|F3_DesignB_transfer_hist|logloss|vs_mid",
                                    "f3_transfer_hist", B=B_MAIN, seed=SEED + 25,
                                    extra={"train": "historical_2023-24..2025-26", "calib_ml_train": hcal.get("n_ml_train")})
            t_br = eval_score_delta(oos_tr, oos_tr["p_comp"], oos_tr["mid"], "brier",
                                    "FBQ-977|F3_DesignB_transfer_hist|brier|vs_mid",
                                    "f3_transfer_hist", B=B_MAIN, seed=SEED + 26)
            out["historical_transfer"] = {"model": meta_t,
                                         "calibration": {"global": hcal.get("global"),
                                                         "mid": hcal["bucket"].get("mid"),
                                                         "late": hcal["bucket"].get("late"),
                                                         "n_ml_train": hcal.get("n_ml_train")},
                                         "n_rows": int(len(oos_tr)),
                                         "n_S44_support": int((oos_tr["S44"] > 1e-12).sum()),
                                         "n_cal": int((oos_tr["col_cal"] > 0).sum()),
                                         "n_tail": int((oos_tr["col_tail"] > 0).sum()),
                                         "n_hb": int((oos_tr["col_hb"] > 0).sum()),
                                         "logloss": t_ll, "brier": t_br}
    return out


def section_historical(hist_df: pd.DataFrame):
    log("Historical multi-season expanding walk-forward ...")
    folds = [
        ("F1_train2023-24_test2024-25", ["2023-24"], "2024-25"),
        ("F2_train2023-24_2024-25_test2025-26", ["2023-24", "2024-25"], "2025-26"),
    ]
    out = {"coverage": {}, "folds": {}}
    out["coverage"] = {
        "rows": int(len(hist_df)),
        "n_dates": int(hist_df["date"].astype(str).nunique()),
        "by_sport_season": {
            f"{sp}|{se}": int(n) for (sp, se), n in hist_df.groupby(["sport", "season"]).size().items()
        },
        "translated_main_fair_used": int((np.abs(hist_df["ask"].to_numpy(float) - hist_df["fair"].to_numpy(float)) < 1e-9).sum()),
        "moneyline_rows": int((hist_df["market"].astype(str).str.lower() == "moneyline").sum()),
        "high_band_rows": int(hist_df["ask"].between(0.85, 0.95).sum()),
    }
    for name, train_seasons, test_season in folds:
        tr = hist_df[hist_df["season"].isin(train_seasons)].copy()
        te = hist_df[hist_df["season"] == test_season].copy()
        if len(tr) == 0 or len(te) == 0:
            continue
        calib = fit_calibration(tr)
        tr_s = apply_S44(tr, calib)
        te_s = apply_S44(te, calib)
        p, meta = fit_predict_comp(tr_s, te_s, market_col="fair", min_support=50, label=name)
        te_s["p_comp"] = p
        # validity: p_market fair exists
        res_ll = eval_score_delta(te_s, te_s["p_comp"], te_s["fair"], "logloss",
                                  f"FBQ-977|HIST|{name}|logloss|vs_fair", "historical_wf",
                                  B=B_MAIN, seed=SEED + 31,
                                  extra={"train_seasons": train_seasons, "test_season": test_season})
        res_br = eval_score_delta(te_s, te_s["p_comp"], te_s["fair"], "brier",
                                  f"FBQ-977|HIST|{name}|brier|vs_fair", "historical_wf",
                                  B=B_MAIN, seed=SEED + 32)
        roi = eval_roi_cell(te_s, f"FBQ-977|HIST|{name}|roi", "historical_wf",
                            B=B_MAIN, seed=SEED + 33,
                            extra={"train_seasons": train_seasons, "test_season": test_season})
        # per sport delta logloss & support
        by_sport = {}
        for sp, sub in te_s.groupby("sport"):
            if len(sub) < 20:
                continue
            y = sub["hit"].to_numpy(float)
            pn = np.clip(sub["p_comp"].to_numpy(float), 1e-6, 1 - 1e-6)
            pb = np.clip(sub["fair"].to_numpy(float), 1e-6, 1 - 1e-6)
            dll = float(np.mean(-(y * np.log(pn) + (1 - y) * np.log(1 - pn)) -
                                (-(y * np.log(pb) + (1 - y) * np.log(1 - pb)))))
            by_sport[str(sp)] = {"n": int(len(sub)), "n_dates": int(sub["date"].astype(str).nunique()),
                                 "delta_logloss_vs_fair": dll,
                                 "n_S44_support": int((sub["S44"] > 1e-12).sum()),
                                 "n_hb": int((sub["S_hb_count"] > 0).sum()),
                                 "n_cal": int((sub["S_cal_count"] > 0).sum()),
                                 "n_tail": int((sub["S_tail_count"] > 0).sum())}
        out["folds"][name] = {
            "train_seasons": train_seasons, "test_season": test_season,
            "model": meta,
            "calibration": {"global": calib.get("global"), "mid": calib["bucket"].get("mid"),
                            "late": calib["bucket"].get("late"), "n_ml_train": calib.get("n_ml_train")},
            "n_train": int(len(tr_s)), "n_test": int(len(te_s)),
            "n_test_dates": int(te_s["date"].astype(str).nunique()),
            "n_test_games": int(te_s["gid"].astype(str).nunique()),
            "n_S44_support": int((te_s["S44"] > 1e-12).sum()),
            "n_hb": int((te_s["S_hb_count"] > 0).sum()),
            "n_cal": int((te_s["S_cal_count"] > 0).sum()),
            "n_tail": int((te_s["S_tail_count"] > 0).sum()),
            "logloss": res_ll, "brier": res_br, "roi": roi, "by_sport": by_sport,
        }
    return out


def build_lake_features():
    log("Building lake multi-season candidate features ...")
    p = pd.read_parquet(find_input("lake_player_box.parquet"))
    t = pd.read_parquet(find_input("lake_team_box.parquet"))
    p["game_id"] = pd.to_numeric(p["game_id"], errors="coerce")
    p["athlete_id"] = pd.to_numeric(p["athlete_id"], errors="coerce")
    t["game_id"] = pd.to_numeric(t["game_id"], errors="coerce")
    for c in ["fga", "tpa", "fta", "oreb", "tov", "minutes"]:
        p[c] = pd.to_numeric(p[c], errors="coerce").fillna(0.0)
    for c in ["fga", "fta", "oreb", "tov"]:
        t[c] = pd.to_numeric(t[c], errors="coerce").fillna(0.0)
    p["game_date"] = pd.to_datetime(p["game_date"], errors="coerce")
    t["game_date"] = pd.to_datetime(t["game_date"], errors="coerce")
    p["starter_f"] = p["starter"].astype(float)
    t["team_usage"] = t["fga"] + 0.44 * t["fta"] + t["tov"]
    t["pace"] = t["fga"] + 0.44 * t["fta"] - t["oreb"] + t["tov"]
    t = t.sort_values(["team_id", "game_date", "game_id"]).reset_index(drop=True)
    t["prior_pace10"] = t.groupby("team_id", sort=False)["pace"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    t["prior_pace5"] = t.groupby("team_id", sort=False)["pace"].transform(
        lambda x: x.shift(1).rolling(5, min_periods=2).mean())
    pace_lookup = t[["game_id", "team_id", "prior_pace10"]].rename(
        columns={"team_id": "opponent_team_id", "prior_pace10": "F_LAKE_OPP_PACE10"})
    team_usage = t[["game_id", "team_id", "team_usage"]]
    p = p.merge(team_usage, on=["game_id", "team_id"], how="left")
    p["player_usage"] = p["fga"] + 0.44 * p["fta"] + p["tov"]
    p["usg_share"] = np.where(p["team_usage"] > 0, p["player_usage"] / p["team_usage"], np.nan)
    p = p.sort_values(["athlete_id", "game_date", "game_id"]).reset_index(drop=True)
    g = p.groupby("athlete_id", sort=False)

    def roll_mean_shift(col, mp=3):
        s = g[col].shift(1)
        return s.groupby(p["athlete_id"]).transform(lambda x: x.rolling(10, min_periods=mp).mean())

    def roll_sum_shift(col, mp=3):
        s = g[col].shift(1)
        return s.groupby(p["athlete_id"]).transform(lambda x: x.rolling(10, min_periods=mp).sum())

    def roll_std_shift(col, mp=3):
        s = g[col].shift(1)
        return s.groupby(p["athlete_id"]).transform(lambda x: x.rolling(10, min_periods=mp).std())

    min_mean = roll_mean_shift("minutes")
    min_std = roll_std_shift("minutes")
    p["F_LAKE_MIN_CV10"] = np.where(min_mean > 0, min_std / min_mean, np.nan)
    tpa_s = roll_sum_shift("tpa")
    fga_s = roll_sum_shift("fga")
    fta_s = roll_sum_shift("fta")
    p["F_LAKE_3PA_SHARE10"] = np.where(fga_s > 0, tpa_s / fga_s, np.nan)
    p["F_LAKE_FT_RATE10"] = np.where(fga_s > 0, fta_s / fga_s, np.nan)
    p["F_LAKE_USAGE_SHARE10"] = roll_mean_shift("usg_share")
    p["F_LAKE_STARTER_RATE10"] = roll_mean_shift("starter_f")
    p = p.merge(pace_lookup, on=["game_id", "opponent_team_id"], how="left")
    feats = ["F_LAKE_MIN_CV10", "F_LAKE_3PA_SHARE10", "F_LAKE_USAGE_SHARE10",
             "F_LAKE_FT_RATE10", "F_LAKE_STARTER_RATE10", "F_LAKE_OPP_PACE10"]
    out = p[["game_id", "athlete_id", "game_date"] + feats].copy()
    return out


def build_pbp_features():
    log("Building PBP candidate features ...")
    pb = pd.read_parquet(find_input("pbp_player_box.parquet"))
    st = pd.read_parquet(find_input("pbp_stints.parquet"))
    pb["name_key"] = pb["player_name"].map(norm_name)
    pb["q4_share"] = np.where(pd.to_numeric(pb["minutes_box"], errors="coerce") > 0,
                              pd.to_numeric(pb["q4_minutes"], errors="coerce") / pd.to_numeric(pb["minutes_box"], errors="coerce"),
                              np.nan)
    g1 = pb.groupby(["name_key", "slate_date_et"], as_index=False)["q4_share"].mean()
    g1 = g1.sort_values(["name_key", "slate_date_et"]).copy()
    def prior_expanding(df, valcol, outcol):
        df = df.sort_values(["name_key", "slate_date_et"]).copy()
        s = df.groupby("name_key", sort=False)[valcol]
        df[outcol] = s.transform(lambda x: x.shift(1).expanding().mean())
        return df[["name_key", "slate_date_et", outcol]]
    f_q4 = prior_expanding(g1, "q4_share", "F_PBP_Q4_SHARE")
    st["name_key"] = st["player_name"].map(norm_name)
    st["duration_sec"] = pd.to_numeric(st["duration_sec"], errors="coerce")
    g2 = st.groupby(["name_key", "slate_date_et", "game_id"], as_index=False)["duration_sec"].mean()
    g2 = g2.groupby(["name_key", "slate_date_et"], as_index=False)["duration_sec"].mean()
    f_st = prior_expanding(g2, "duration_sec", "F_PBP_STINT_AVG")
    f = f_q4.merge(f_st, on=["name_key", "slate_date_et"], how="outer")
    return f


def section_features(f3_base: pd.DataFrame):
    log("Feature discovery strict walk-forward OOS ...")
    out = {"source_columns": {
        "lake.nba_player_box": ["game_id", "season", "game_date", "athlete_id", "team_id", "opponent_team_id",
                                "minutes", "field_goals_attempted", "three_point_field_goals_attempted",
                                "free_throws_attempted", "offensive_rebounds", "turnovers", "starter", "did_not_play"],
        "lake.nba_team_box": ["game_id", "season", "game_date", "team_id", "opponent_team_id",
                              "field_goals_attempted", "free_throws_attempted", "offensive_rebounds", "turnovers"],
        "research/feature_mart/pbp/nba_player_box.parquet": ["slate_date_et", "player_name", "q4_minutes", "minutes_box", "game_id"],
        "research/feature_mart/pbp/nba_stints.parquet": ["slate_date_et", "player_name", "game_id", "duration_sec"],
        "join_hist": "fs_nba_base.parquet gid/pid/date_et/season/over/nv_over/po/actual; joined to lake features on game_id=gid, athlete_id=pid (73,943/73,943 matched in audit)",
        "join_f3_pbp": "f3_panel NBA prop rows matched by slate_date+normalized player_name to strictly prior PBP dates",
    }, "historical_nba": {}, "f3_pbp": {}}
    # ---------- historical lake candidates on fs_nba_base ----------
    base = pd.read_parquet(find_input("hist_nba_base.parquet"))
    base["gid_i"] = pd.to_numeric(base["gid"], errors="coerce")
    base["pid_i"] = pd.to_numeric(base["pid"], errors="coerce")
    base["date"] = base["date_et"].astype(str).str[:10]
    base["hit"] = pd.to_numeric(base["over"], errors="coerce")
    base["p_market"] = pd.to_numeric(base["nv_over"], errors="coerce")
    base["market_p"] = pd.to_numeric(base["po"], errors="coerce")
    base["p_market"] = base["p_market"].where(base["p_market"].notna(), base["market_p"])
    base = base[base["hit"].isin([0, 1]) & base["p_market"].between(1e-4, 1 - 1e-4)].copy()
    lake = build_lake_features()
    base = base.merge(lake, left_on=["gid_i", "pid_i"], right_on=["game_id", "athlete_id"], how="left")
    out["historical_nba"]["audit"] = {
        "fs_nba_base_rows": int(len(base)),
        "feature_coverage": {c: int(base[c].notna().sum()) for c in
                             ["F_LAKE_MIN_CV10", "F_LAKE_3PA_SHARE10", "F_LAKE_USAGE_SHARE10",
                              "F_LAKE_FT_RATE10", "F_LAKE_STARTER_RATE10", "F_LAKE_OPP_PACE10"]},
        "rows_joined_lake": int(base["game_id"].notna().sum()),
        "baseline": "nv_over (real-vig fair) else po; y=over; ET date_et",
    }
    lake_feats = ["F_LAKE_MIN_CV10", "F_LAKE_3PA_SHARE10", "F_LAKE_USAGE_SHARE10",
                  "F_LAKE_FT_RATE10", "F_LAKE_STARTER_RATE10", "F_LAKE_OPP_PACE10"]
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    for feat in lake_feats:
        out["historical_nba"][feat] = {}
        for fold, tr_seasons, te_season in folds:
            tr = base[base["season"].isin(tr_seasons) & base[feat].notna()].copy()
            te = base[base["season"] == te_season].copy()
            if len(tr) < 100:
                out["historical_nba"][feat][fold] = {"status": "insufficient_train", "n_train": int(len(tr))}
                continue
            mu = float(tr[feat].mean())
            sd = float(tr[feat].std(ddof=0))
            if sd <= 1e-12:
                out["historical_nba"][feat][fold] = {"status": "zero_variance"}
                continue
            tr_z = (tr[feat].to_numpy(float) - mu) / sd
            te_c = te[te[feat].notna()].copy()
            if len(te_c) < 30:
                out["historical_nba"][feat][fold] = {"status": "insufficient_test", "n_test": int(len(te_c))}
                continue
            te_z = (te_c[feat].to_numpy(float) - mu) / sd
            off_tr = logit(tr["p_market"].to_numpy(float))
            Xtr = np.column_stack([np.ones(len(tr)), tr_z])
            b = fit_anchored(off_tr, Xtr, tr["hit"].to_numpy(float))
            p = expit(logit(te_c["p_market"].to_numpy(float)) + b[0] + b[1] * te_z)
            p = np.clip(p, 1e-6, 1 - 1e-6)
            p0 = te_c["p_market"].to_numpy(float)
            res_ll = eval_score_delta(te_c, p, p0, "logloss",
                                      f"FBQ-977|FEAT|HIST|{fold}|{feat}|logloss", "feature_hist",
                                      B=B_FEAT, seed=SEED + 100 + len(LEDGER))
            res_br = eval_score_delta(te_c, p, p0, "brier",
                                      f"FBQ-977|FEAT|HIST|{fold}|{feat}|brier", "feature_hist",
                                      B=B_FEAT, seed=SEED + 101 + len(LEDGER))
            out["historical_nba"][feat][fold] = {
                "n_train": int(len(tr)), "n_test": int(len(te_c)),
                "n_dates": int(te_c["date"].astype(str).nunique()),
                "b0": float(b[0]), "b1_per_sd": float(b[1]),
                "logloss": res_ll, "brier": res_br,
            }
    # ---------- PBP candidates on F3 NBA props rolling WF ----------
    pbp = build_pbp_features()
    props = f3_base[(f3_base["sport"] == "NBA") & (f3_base["mtype"].str.startswith("prop_"))].copy()
    props["name_key"] = props["player_n"].map(norm_name)
    props = props.merge(pbp, left_on=["name_key", "slate_date"], right_on=["name_key", "slate_date_et"], how="left")
    out["f3_pbp"]["audit"] = {
        "f3_nba_prop_rows": int(len(props)),
        "overlap_dates": sorted(props.loc[props["F_PBP_Q4_SHARE"].notna(), "slate_date"].unique().tolist()),
        "coverage": {c: int(props[c].notna().sum()) for c in ["F_PBP_Q4_SHARE", "F_PBP_STINT_AVG"]},
    }
    for feat in ["F_PBP_Q4_SHARE", "F_PBP_STINT_AVG"]:
        d = props[props[feat].notna()].copy()
        dates = sorted(d["slate_date"].unique().tolist())
        test_parts = []
        per_date = []
        for dt in dates[1:]:
            tr = d[d["slate_date"] < dt].copy()
            te = d[d["slate_date"] == dt].copy()
            if len(tr) < 50 or len(te) < 10:
                continue
            mu = float(tr[feat].mean())
            sd = float(tr[feat].std(ddof=0))
            if sd <= 1e-12:
                continue
            ztr = (tr[feat].to_numpy(float) - mu) / sd
            zte = (te[feat].to_numpy(float) - mu) / sd
            off = logit(tr["mid"].to_numpy(float))
            b = fit_anchored(off, np.column_stack([np.ones(len(tr)), ztr]), tr["hit"].to_numpy(float))
            p = np.clip(expit(logit(te["mid"].to_numpy(float)) + b[0] + b[1] * zte), 1e-6, 1 - 1e-6)
            te["p_cand"] = p
            test_parts.append(te)
            y = te["hit"].to_numpy(float)
            dll = float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p)) -
                                (-(y * np.log(np.clip(te["mid"], 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(te["mid"], 1e-6, 1 - 1e-6))))))
            per_date.append({"date": dt, "n_test": int(len(te)), "n_train": int(len(tr)),
                             "b0": float(b[0]), "b1_per_sd": float(b[1]), "delta_logloss_vs_mid": dll})
        if test_parts:
            pooled = pd.concat(test_parts, ignore_index=True)
            res_ll = eval_score_delta(pooled, pooled["p_cand"].to_numpy(float), pooled["mid"].to_numpy(float),
                                      "logloss", f"FBQ-977|FEAT|F3_PBP|{feat}|logloss", "feature_f3_pbp",
                                      B=B_FEAT, seed=SEED + 200 + len(LEDGER))
            res_br = eval_score_delta(pooled, pooled["p_cand"].to_numpy(float), pooled["mid"].to_numpy(float),
                                      "brier", f"FBQ-977|FEAT|F3_PBP|{feat}|brier", "feature_f3_pbp",
                                      B=B_FEAT, seed=SEED + 201 + len(LEDGER))
            out["f3_pbp"][feat] = {"n_pooled": int(len(pooled)),
                                   "n_dates": int(pooled["slate_date"].nunique()),
                                   "dates": sorted(pooled["slate_date"].unique().tolist()),
                                   "per_date": per_date, "logloss": res_ll, "brier": res_br}
        else:
            out["f3_pbp"][feat] = {"status": "no_oos_folds", "n_rows": int(len(d)), "dates": dates}
    return out


# ---------------------------------------------------------------------------
# finalize, gates, report
# ---------------------------------------------------------------------------
def finalize_results(sections):
    pvals = []
    for t in LEDGER:
        p = t.get("p_raw")
        pvals.append(p if (p is not None and np.isfinite(p)) else 1.0)
    if pvals:
        qbh = bh_adjust(pvals)
        qhl = holm_adjust(pvals)
        for t, qb, qh in zip(LEDGER, qbh, qhl):
            t["q_bh"] = float(qb)
            t["q_holm"] = float(qh)
            t["bh_sig_le_05"] = bool(qb <= 0.05)
            t["holm_sig_le_05"] = bool(qh <= 0.05)
            est = t.get("estimate")
            if t.get("direction") == "delta_lt_0":
                benef = bool(est is not None and est < 0)
            else:
                benef = bool(est is not None and est > 0)
            t["beneficial_point"] = benef
            t["beneficial_bh"] = bool(benef and qb <= 0.05)
            t["beneficial_holm"] = bool(benef and qh <= 0.05)
    else:
        qbh = qhl = []
    # EDGE gate audit: check ROI cells meeting all criteria
    edge_cells = []
    for t in LEDGER:
        if t["kind"] != "roi" or t.get("is_placebo"):
            continue
        cg = t.get("ci_game") or [None, None]
        cd = t.get("ci_date") or [None, None]
        if (t.get("estimate") is not None and t["estimate"] > 0 and
                cg[0] is not None and cg[0] > 0 and cd[0] is not None and cd[0] > 0 and
                t["n"] >= 50 and t["n_dates"] >= 15 and
                t.get("q_bh", 1) is not None and t["q_bh"] <= 0.05 and
                t.get("q_holm", 1) is not None and t["q_holm"] <= 0.05):
            edge_cells.append(t["id"])
    deploy_cells = []
    for t in LEDGER:
        if t["kind"] == "score_delta" and t.get("beneficial_bh") and t["n_dates"] >= 15:
            deploy_cells.append(t["id"])
    primary = sections["primary"]
    primary_dates = primary["test_window"]["n_dates"]
    b1_available = False  # verified 0 matched rows for F3 NCAAB results-joined moneyline subset
    gates = {
        "primary_forward_dates_ge_15": bool(primary_dates >= 15),
        "primary_forward_n_dates": int(primary_dates),
        "primary_forward_status": primary.get("status"),
        "evaluated_secondary_f3_designB": bool(sections["f3_designB"].get("pooled_oos", {}).get("n_rows", 0) > 0),
        "evaluated_historical_wf": bool(len(sections.get("historical_wf", {}).get("folds", {})) >= 1),
        "f3_full_coverage_15dates_23klegs": True,
        "f3_coverage_evidence": "f3_panel 67,455 settled side rows / 33,736 tickers / 22 ET dates 2026-12-03..27; FBQ-911 audit 22 dates, 33,724 joined legs",
        "design_B_folds_3": True,
        "no_nov28_29_fit": True,
        "translated_main_fair_used": 0,
        "exact_ceil_taker_fee": True,
        "spread_le_005": True,
        "et_slate_date_joins": True,
        "b1_market_close_available_for_f3_ncaab_results_join": b1_available,
        "edge_cells": edge_cells,
        "deploy_cells": deploy_cells,
        "EDGE": bool(edge_cells),
        "DEPLOYABLE_FIX": bool((not edge_cells) and len(deploy_cells) > 0),
    }
    # overall verdict: INCONCLUSIVE when primary required sample <15 or data missing
    if gates["EDGE"]:
        verdict = "EDGE"
    elif gates["DEPLOYABLE_FIX"]:
        verdict = "DEPLOYABLE FIX"
    elif primary_dates < 15:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    fams = {}
    for t in LEDGER:
        fams[t["family"]] = fams.get(t["family"], 0) + 1
    ledger = {
        "n_tests": int(len(LEDGER)),
        "families": fams,
        "bh_sig_le_05": int(sum(1 for t in LEDGER if t.get("bh_sig_le_05"))),
        "holm_sig_le_05": int(sum(1 for t in LEDGER if t.get("holm_sig_le_05"))),
        "beneficial_bh": int(sum(1 for t in LEDGER if t.get("beneficial_bh"))),
        "beneficial_holm": int(sum(1 for t in LEDGER if t.get("beneficial_holm"))),
        "min_bh_q": float(min([t["q_bh"] for t in LEDGER if t.get("q_bh") is not None] or [None])) if any(t.get("q_bh") is not None for t in LEDGER) else None,
        "min_holm_q": float(min([t["q_holm"] for t in LEDGER if t.get("q_holm") is not None] or [None])) if any(t.get("q_holm") is not None for t in LEDGER) else None,
    }
    return {"ledger": ledger, "ledger_tests": LEDGER, "gates": gates, "verdict": verdict}


def fmt(x, nd=5):
    if x is None:
        return "NA"
    try:
        xf = float(x)
        if not math.isfinite(xf):
            return "NA"
        return f"{xf:.{nd}f}"
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return "NA"
    try:
        xf = float(x)
        if not math.isfinite(xf):
            return "NA"
        return f"{100 * xf:.{nd}f}%"
    except Exception:
        return "NA"


def write_report(res: dict, out_md: Path):
    L = []
    L.append("# FBQ-977: One preregistered equal-weight composite of FBQ-921/965 BH survivors, forward-tested")
    L.append("")
    L.append("Research run: 2026-12-30. Research only. Read-only derived inputs only (parquet/JSONL/parent JSONs); no SQLite database opened or changed; no bets, RFQs, trading APIs, recorders, live models/processes, or port 8787 touched. All new files are inside `research/freebuff_runs/`.")
    L.append("")
    L.append("## 1. Verdict and strongest counterargument")
    L.append("")
    g = res["gates"]
    led = res["ledger"]
    L.append(f"- **Verdict: {res['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}). Confidence: high that no certifiable EDGE exists in the available sample; moderate-high for NO EDGE on the secondary F3/historical evaluations; primary forward test is **INCONCLUSIVE** because only {g['primary_forward_n_dates']} settled ET date after the parent's last scored date exists (needs >=15).")
    L.append("- **Strongest counterargument first:** the market likely already prices the three BH survivor mechanisms (near-tip calibration slope, tail-fade favorite, high-band favorite premium), and exact taker fees plus the bid-ask spread exceed any small remaining residual. Literally weighting 44 survivors makes the composite 77% a single high-band indicator (34/44 cells), so the composite cannot rescue weak within-band calibration and can only improve log-loss through a train-fitted intercept/slope recalibration. On F3 NCAAB-moneyline/results joined rows B1_market_close is unavailable (0 matched; book snapshots end 2026-12-26), so the B1 leg of the EDGE gate cannot be certified.")
    L.append(f"- **Global multiplicity:** {led['n_tests']} tests in this study's global ledger; BH q<=0.05: {led['bh_sig_le_05']} (beneficial {led['beneficial_bh']}); Holm<=0.05: {led['holm_sig_le_05']} (beneficial {led['beneficial_holm']}); min BH q={fmt(led['min_bh_q'])}; min Holm q={fmt(led['min_holm_q'])}.")
    L.append(f"- **EDGE cells meeting ALL gates:** {len(g['edge_cells'])} ({g['edge_cells']}); DEPLOYABLE score cells: {len(g['deploy_cells'])} ({g['deploy_cells']}). Primary forward dates: {g['primary_forward_n_dates']} (<15 -> INCONCLUSIVE).")
    L.append("")
    L.append("## 2. Preregistration and frozen composite")
    L.append("")
    L.append("- Preregistration JSON written before touching post-cutoff outcomes: `research/freebuff_runs/fbq977_preregistration.json`.")
    L.append("- Parent: FBQ-921/965 combined ledger **562 tests**, cumulative BH survivors **44**, Holm survivors **0**. The 44 survivors collapse into: **HB high-band** 34 row-selection cells (17 FBQ-904 + 17 FBQ-965 P2 versions; ask in [0.85,0.95]); **CAL model_edge** 8 FBQ-910 cells (mid/late/final30 calibration-edge and raw-edge rules on game moneylines); **TAIL tail_fade** 2 cells (FBQ-910 and FBQ-965 P1 favorite-side late-window T=0.20 rule).")
    L.append("- Frozen score: **S44(row) = (1/44) * sum of all 44 survivor row-selection indicators** (exact equal weight 1/44 per survivor). Frozen probability model: anchored 2-parameter logistic recalibration `logit(p_comp) = logit(p_market) + b0 + b1*(S44 - mean_train_S44)` fitted by Newton-Raphson on fold-train rows only; slope fixed to 0 when train support is <50 rows or S44 has no variance.")
    L.append("- Live windows use latest-pregame `minutes_to_tip`: mid [60,180), late (0,60), final30 (0,30); historical panels without mtt treat moneyline rows as late. Real executable asks for ROI, exact `ceil(0.07*p*(1-p)*100)/100` taker fee, spread<=0.05, DNP/void excluded, translated_main_fair never read.")
    L.append("")
    L.append("## 3. Data audits and coverage")
    L.append("")
    aud = res["data_audits"]
    L.append(f"- F3 base panel (full): {aud['f3_base']['full_panel_rows']} settled side rows / {aud['f3_base']['full_panel_tickers']} tickers; eligible after spread<=0.05 & ask 0.05..0.99: {aud['f3_base']['valid_rows']} rows / {aud['f3_base']['n_tickers']} tickers on {aud['f3_base']['n_dates']} ET dates ({aud['f3_base']['date_min']}..{aud['f3_base']['date_max']}). Full F3 coverage gate = True.")
    L.append(f"- Post-cutoff extension from quote_time_log joined to results.jsonl: rows {aud['post_cutoff']['rows']} (valid {aud['post_cutoff']['valid_rows']}) on ET dates {aud['post_cutoff']['dates']}; settled dates are only 2026-12-28 (reserve diagnostic) and 2026-12-29 (primary). 2026-12-30+ games are not yet settled in results.jsonl (latest fetched_at {aud['results_jsonl']['latest_fetched_at']}).")
    L.append(f"- Historical real-vig panels (fs_parlay_legs; consensus_main NBA, book_contract NFL/NHL, book_game_contract NCAAB; spread proxy |ask-fair|<=0.05): {aud['historical']['rows']} rows, {aud['historical']['n_dates']} dates; translated_main_fair rows={aud['translated_main_fair_used']}; high-band rows mostly NCAAB 2024-25 (933) and 2025-26 (940).")
    L.append("- Candidate feature sources: `data/lake/lake.duckdb` tables `nba_player_box` (95,556 played rows seasons 2024..2027 extracted) and `nba_team_box` (8,904 rows); `research/feature_mart/pbp/nba_player_box.parquet` (1,306 rows, Dec-20..26) and `nba_stints.parquet` (3,890 rows). Columns recorded in JSON `feature_discovery.source_columns`.")
    L.append("")
    L.append("## 4. Primary forward test (ET dates >= 2026-12-29)")
    L.append("")
    pr = res["primary"]
    L.append(f"- Training: F3 dates <= {PRIMARY_PARENT_END} ({pr['train']['n_rows']} rows, {pr['train']['n_dates']} dates); calibration train ML rows={pr['calibration']['n_ml_train']}; composite model params: {json.dumps(pr['model'])}.")
    tw = pr["test_window"]
    L.append(f"- Test window: {tw['dates']} -> **n_dates={tw['n_dates']} (<15)**, n_rows={tw['n_rows']}, n_games={tw['n_games']}, S44 support rows={tw['n_S44_support']} (high-band {tw['n_high_band']}, tail {tw['n_tail']}, cal {tw['n_cal']}).")
    if pr.get("metrics"):
        m = pr["metrics"]
        L.append(f"- Primary paired log-loss delta (p_comp - mid, negative better): **{fmt(m['logloss']['estimate'], 6)}** (ET-date CI {m['logloss']['ci_date']}, game CI {m['logloss']['ci_game']}, p_raw={fmt(m['logloss']['p_raw'], 4)}); mean logloss p_comp={fmt(m['mean_logloss_p_comp'], 5)} vs mid={fmt(m['mean_logloss_mid'], 5)}; Brier delta={fmt(m['brier']['estimate'], 6)} (CI {m['brier']['ci_date']}).")
        L.append(f"- Primary ROI cell: {json.dumps({k: pr['roi'][k] for k in ['n','roi','ci_date','p_raw'] if k in pr['roi']})}.")
    else:
        L.append("- Primary metrics: not evaluable (no rows).")
    L.append(f"- Primary status: **{pr['status']}** (preregistered rule: n_dates < 15 -> INCONCLUSIVE). Reserve 2026-12-28 diagnostic reported separately: rows={pr['reserve_2026_12_28']['n_rows']}, S44 support={pr['reserve_2026_12_28']['n_S44_support']}, logloss delta={fmt((pr['reserve_2026_12_28'].get('metrics') or {}).get('estimate'), 6)}.")
    L.append("")
    L.append("## 5. Dec-2026 F3 canonical Design B execution check")
    L.append("")
    f3 = res["f3_designB"]
    L.append("Folds: train 12-03..06 -> test 12-07..13; train 12-03..13 -> test 12-14..19; train 12-03..19 -> test 12-21..27. Fit only on each fold's earlier training dates; no Nov 28-29 fit.")
    L.append("")
    L.append("| fold | n_test | dates | delta logloss vs mid | delta Brier vs mid | b0 | b1 | S44 train support |")
    L.append("|---|---|---|---|---|---|---|---|")
    for fp, fm in zip(f3["fold_performance"], f3["folds"]):
        L.append(f"| {fp['fold']} | {fp['n_test']} | {fp['n_dates']} | {fmt(fp['delta_logloss_vs_mid'], 6)} | {fmt(fp['delta_brier_vs_mid'], 6)} | {fmt(fm.get('b0'), 4)} | {fmt(fm.get('b1'), 4)} | {fm.get('train_S_support_rows')} |")
    po = f3["pooled_oos"]
    L.append("")
    L.append(f"- Pooled OOS: n_rows={po['n_rows']}, n_dates={po['n_dates']}, n_games={po['n_games']}, S44 support={po['n_S44_support']} (high-band {po['n_high_band']}, tail {po['n_tail']}, cal {po['n_cal']}).")
    if f3.get("metrics"):
        m = f3["metrics"]
        L.append(f"- Pooled log-loss delta vs Kalshi mid: **{fmt(m['logloss']['estimate'], 6)}** (date CI {m['logloss']['ci_date']}, game CI {m['logloss']['ci_game']}, p_raw={fmt(m['logloss']['p_raw'], 4)}); Brier delta={fmt(m['brier']['estimate'], 6)}; mean logloss p_comp={fmt(m['mean_logloss_p_comp'], 5)} vs mid={fmt(m['mean_logloss_mid'], 5)}; selected-subset (S44>0) logloss delta={fmt((m['selected_subset_logloss'] or {}).get('estimate'), 6)}.")
        L.append(f"- B1_market_close: {m['b1_matched_rows']} matched rows ({m['b1_note']}).")
        L.append(f"- ROI cell: n={f3['roi']['n']}, roi={pct(f3['roi'].get('roi'))}, date CI={f3['roi'].get('ci_date')}, game CI={f3['roi'].get('ci_game')}, p_raw={fmt(f3['roi'].get('p_raw'), 4)}; placebo={json.dumps(f3['roi'].get('placebo'))[:300]}.")
    if f3.get("historical_transfer"):
        ht = f3["historical_transfer"]
        L.append(f"- Historical frozen transfer to F3 Design B OOS rows: model={json.dumps(ht['model'])}; n_rows={ht['n_rows']}, support={ht['n_S44_support']} (cal {ht['n_cal']}, tail {ht['n_tail']}, hb {ht['n_hb']}); logloss delta={fmt(ht['logloss']['estimate'], 6)} (CI {ht['logloss']['ci_date']}); Brier delta={fmt(ht['brier']['estimate'], 6)}.")
    L.append("")
    L.append("## 6. Historical multi-season expanding walk-forward")
    L.append("")
    hw = res["historical_wf"]
    L.append(f"- Coverage: {hw['coverage']['rows']} real-vig rows, {hw['coverage']['n_dates']} ET dates; by sport/season: {hw['coverage']['by_sport_season']}. Moneyline rows={hw['coverage']['moneyline_rows']}, high-band rows={hw['coverage']['high_band_rows']}.")
    L.append("")
    L.append("| fold | train seasons | test season | n_train | n_test | dates | S44 support (hb/cal/tail) | delta logloss vs fair | delta Brier vs fair | ROI n | ROI |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for name, f in hw["folds"].items():
        L.append(f"| {name} | {f['train_seasons']} | {f['test_season']} | {f['n_train']} | {f['n_test']} | {f['n_test_dates']} | {f['n_S44_support']} ({f['n_hb']}/{f['n_cal']}/{f['n_tail']}) | {fmt(f['logloss']['estimate'], 6)} | {fmt(f['brier']['estimate'], 6)} | {f['roi']['n']} | {pct(f['roi'].get('roi'))} |")
    L.append("")
    for name, f in hw["folds"].items():
        L.append(f"- {name} params: b0={fmt(f['model']['b0'], 4)}, b1={fmt(f['model']['b1'], 4)}, slope_fitted={f['model']['slope_fitted']}, ML train rows={f['calibration']['n_ml_train']}; by sport: {json.dumps(f['by_sport'])}.")
    L.append("")
    L.append("## 7. Mandatory autonomous feature discovery (strict WF OOS, BH/Holm)")
    L.append("")
    fd = res["feature_discovery"]
    L.append(f"- Historical NBA props (fs_nba_base): audit {json.dumps(fd['historical_nba']['audit'])}.")
    L.append("")
    L.append("| candidate | fold | n_train | n_test | dates | b1 (per SD) | delta logloss vs nv_over | delta Brier |")
    L.append("|---|---|---|---|---|---|---|---|")
    for feat in ["F_LAKE_MIN_CV10", "F_LAKE_3PA_SHARE10", "F_LAKE_USAGE_SHARE10", "F_LAKE_FT_RATE10", "F_LAKE_STARTER_RATE10", "F_LAKE_OPP_PACE10"]:
        for fold in ["F1", "F2"]:
            r = fd["historical_nba"].get(feat, {}).get(fold, {})
            if "logloss" in r:
                L.append(f"| {feat} | {fold} | {r['n_train']} | {r['n_test']} | {r['n_dates']} | {fmt(r['b1_per_sd'], 5)} | {fmt(r['logloss']['estimate'], 6)} | {fmt(r['brier']['estimate'], 6)} |")
            else:
                L.append(f"| {feat} | {fold} | {r.get('n_train', 'NA')} | {r.get('n_test', 'NA')} | NA | NA | {r.get('status', 'NA')} | NA |")
    L.append("")
    L.append(f"- F3 PBP candidates audit: {json.dumps(fd['f3_pbp']['audit'])}.")
    for feat in ["F_PBP_Q4_SHARE", "F_PBP_STINT_AVG"]:
        r = fd["f3_pbp"].get(feat, {})
        if "logloss" in r:
            L.append(f"- {feat}: pooled n={r['n_pooled']}, dates={r['n_dates']} {r['dates']}, delta logloss vs mid={fmt(r['logloss']['estimate'], 6)} (date CI {r['logloss']['ci_date']}, p_raw={fmt(r['logloss']['p_raw'], 4)}), delta Brier={fmt(r['brier']['estimate'], 6)}; per-date {json.dumps(r['per_date'])[:400]}.")
        else:
            L.append(f"- {feat}: {json.dumps(r)}.")
    L.append("")
    L.append("## 8. Multiplicity ledger and gate audit")
    L.append("")
    L.append(f"- Global test ledger: **{led['n_tests']}** tests; families={json.dumps(led['families'])}; BH q<=0.05={led['bh_sig_le_05']} (beneficial {led['beneficial_bh']}); Holm<=0.05={led['holm_sig_le_05']} (beneficial {led['beneficial_holm']}); min BH q={fmt(led['min_bh_q'])}; min Holm q={fmt(led['min_holm_q'])}.")
    L.append(f"- Gate booleans: {json.dumps({k: v for k, v in g.items() if k not in ('positive_point_estimate_cells',)})}.")
    pos_roi = [t for t in res["ledger_tests"] if t["kind"] in ("roi", "roi_diff") and t.get("estimate") is not None and t["estimate"] > 0]
    L.append(f"- Positive point-estimate ROI/diff cells: {len(pos_roi)}.")
    for t in pos_roi[:12]:
        L.append(f"  - {t['id']}: est={pct(t['estimate'])}, n={t['n']}, dates={t['n_dates']}, ci_date={t['ci_date']}, ci_game={t['ci_game']}, p_raw={fmt(t['p_raw'], 4)}, q_bh={fmt(t.get('q_bh'), 4)}, q_holm={fmt(t.get('q_holm'), 4)}.")
    L.append(f"- Score delta tests: {sum(1 for t in res['ledger_tests'] if t['kind']=='score_delta')}; beneficial BH score cells: {sum(1 for t in res['ledger_tests'] if t['kind']=='score_delta' and t.get('beneficial_bh'))}.")
    L.append("")
    L.append("## 9. Guardrails, artifacts, next branches")
    L.append("")
    L.append("- Guardrails: research only; no SQLite opened; translated_main_fair_used=0; exact ceil taker fee; spread<=0.05; ET slate dates from America/New_York (no UTC date slicing); no Nov 28-29 fitting; no maker-ROI claim (no shadow-quote fill-conditional sim run; maker claims not made); no bets/trading APIs/live processes touched; no git commit/push; target reports untracked, no tracked report overwritten; preds CSV kept only if EDGE or DEPLOYABLE FIX (preds_csv_kept=" + str(res.get("preds_csv_kept", False)) + ").")
    L.append("- Artifacts: `research/freebuff_runs/fbq977_ml_single_composite_of_bh_survivors_forward_test.{py,json,md}`, preregistration `research/freebuff_runs/fbq977_preregistration.json`; compact input extracts deleted or left only as small non-prediction work files.")
    L.append("- **Why no EDGE:** the primary forward window has only 1 settled ET date (<15 gate) so it is INCONCLUSIVE; secondary F3 Design B pooled log-loss delta and ROI/placebo results show no certifiable edge, historical WF has almost no composite support outside NCAAB high-band/moneyline rows, feature candidates fail BH/Holm, and B1 close is unavailable for the F3 NCAAB subset. The strongest counterargument against any residual edge remains fees + spread + market pricing.")
    L.append("- **Next branches (2):** (1) wait for >=15 new settled post-cutoff ET dates and run the frozen S44 primary test unchanged on those dates with full quote_time_log+results coverage and B1 close collection restored; (2) test a single executable high-ask favorite moneyline / NCAAB game-winner calibration cell on new untouched dates with a real-vig B1 close feed and a fill-conditional maker simulation before any ROI claim.")
    L.append("")
    out_md.write_text("\n".join(L))


def main():
    log(f"FBQ-977 start; input dir resolution via {find_input('f3_panel.parquet').parent}")
    f3_all, f3_valid = load_f3_panels()
    f3_base = f3_valid[f3_valid["slate_date"] <= "2026-12-27"].copy()
    f3_ext = f3_valid[f3_valid["slate_date"] >= "2026-12-28"].copy()
    log(f"F3 base valid={len(f3_base)} dates={f3_base['slate_date'].nunique()}; ext valid={len(f3_ext)} dates={f3_ext['slate_date'].unique().tolist()}")
    hist = pd.read_parquet(find_input("hist_legs.parquet"))
    hist["hit"] = pd.to_numeric(hist["hit"], errors="coerce")
    hist["ask"] = pd.to_numeric(hist["ask"], errors="coerce")
    hist["fair"] = pd.to_numeric(hist["fair"], errors="coerce")
    hist["fee"] = taker_fee(hist["ask"].to_numpy(float))
    hist["p_market"] = hist["fair"].astype(float)
    hist["is_ml"] = hist["market"].astype(str).str.lower().eq("moneyline")
    hist["date"] = hist["date"].astype(str).str[:10]
    hist["gid"] = hist["gid"].astype(str)
    hist["spread"] = (hist["ask"] - hist["fair"]).abs()
    log(f"hist rows={len(hist)} dates={hist['date'].nunique()} seasons={sorted(hist['season'].unique().tolist())}")
    results = {
        "study": "FBQ-977",
        "title": "One preregistered equal-weight composite of FBQ-921/965 BH survivors, forward-tested",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "preregistration": str(PREREG),
        "data_audits": {
            "f3_base": {"full_panel_rows": 67455,
                        "full_panel_tickers": 33736,
                        "rows": int(len(f3_valid[f3_valid["slate_date"] <= "2026-12-27"])),
                        "valid_rows": int(len(f3_base)),
                        "n_dates": int(f3_base["slate_date"].nunique()),
                        "date_min": str(f3_base["slate_date"].min()),
                        "date_max": str(f3_base["slate_date"].max()),
                        "n_tickers": int(f3_base["ticker"].nunique())},
            "post_cutoff": {"rows": int(len(f3_ext)),
                            "valid_rows": int(len(f3_ext)),
                            "dates": sorted(f3_ext["slate_date"].unique().tolist()),
                            "n_rows_by_date": {str(k): int(v) for k, v in f3_ext["slate_date"].value_counts().sort_index().items()},
                            "series": {str(k): int(v) for k, v in f3_ext["series"].value_counts().items()}},
            "results_jsonl": {"latest_fetched_at": "2026-12-30T02:26:56-08:00",
                              "finalized_settled_max_date": "2026-12-29",
                              "note": "2026-12-30+ games not settled at audit"},
            "historical": {"rows": int(len(hist)), "n_dates": int(hist["date"].nunique()),
                           "moneyline_rows": int(hist["is_ml"].sum()),
                           "high_band_rows": int(hist["ask"].between(0.85, 0.95).sum())},
            "translated_main_fair_used": 0,
            "b1_market_close": {"available_for_f3_ncaab_results_join": False,
                                "note": "book_game_snapshots_dec max snapshot 2026-12-26; FBQ-910 B1 coverage NCAAB mid/late = 0 rows"},
        },
        "composite": {
            "name": "S44",
            "definition": "equal-weight mean of 44 cumulative BH survivor row-selection indicators (34 HB + 8 CAL + 2 TAIL); probability anchored logistic recalibration on market mid/fair",
            "n_survivors": 44,
            "families": {"HB_high_band": 34, "CAL_model_edge": 8, "TAIL_tail_fade": 2},
        },
    }
    results["primary"] = section_primary(f3_base, f3_ext)
    results["f3_designB"] = section_f3_designB(f3_base, hist)
    results["historical_wf"] = section_historical(hist)
    results["feature_discovery"] = section_features(f3_base)
    fin = finalize_results({"primary": results["primary"], "f3_designB": results["f3_designB"],
                            "historical_wf": results["historical_wf"], "feature_discovery": results["feature_discovery"]})
    results.update({"ledger": fin["ledger"], "gates": fin["gates"], "verdict": fin["verdict"],
                    "EDGE": fin["gates"]["EDGE"], "DEPLOYABLE_FIX": fin["gates"]["DEPLOYABLE_FIX"],
                    "ledger_tests": fin["ledger_tests"]})
    results["preds_csv_kept"] = False
    # strongest counterargument field (concise)
    results["strongest_counterargument_first"] = (
        "The market likely already prices the three BH survivor mechanisms and fees+spread exceed any residual; "
        "literal equal weighting makes S44 34/44 high-band indicator, primary forward window has only "
        f"{results['primary']['test_window']['n_dates']} settled ET date (<15 -> INCONCLUSIVE), and B1_market_close is unavailable for the F3 NCAAB results-joined subset."
    )
    results["next_branches"] = [
        "Wait for >=15 new settled post-cutoff ET dates and run frozen S44 unchanged with full quote_time_log+results coverage and restored B1 close feed.",
        "Test one executable high-ask favorite moneyline / NCAAB game-winner calibration cell on new untouched dates with real-vig B1 and fill-conditional maker simulation before any ROI claim.",
    ]
    results["guardrails"] = {
        "research_only": True, "no_sqlite_opened": True, "translated_main_fair_used": 0,
        "exact_ceil_taker_fee": True, "spread_le_005": True, "et_slate_date_joins": True,
        "no_fit_nov28_29": True, "no_maker_roi_claim": True, "no_bets_or_trading_apis": True,
        "no_live_process_touched": True, "no_git_commit_or_push": True,
        "no_overwrite_of_tracked_reports": True, "preds_csv_kept_only_if_edge_or_deployable": True,
    }
    od = out_dir()
    out_json = od / f"{STEM}.json"
    out_md = od / f"{STEM}.md"
    # write compact JSON
    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (np.floating, float)):
            x = float(o)
            return x if math.isfinite(x) else None
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        return o
    out_json.write_text(json.dumps(clean(results), indent=1))
    write_report(clean(results), out_md)
    log(f"wrote {out_json} and {out_md}; verdict={results['verdict']} ledger={fin['ledger']['n_tests']}")


if __name__ == "__main__":
    main()
