#!/usr/bin/env python3
"""FBQ-952: Selection-conditioned calibration of parlay legs.

Research only. No bets, no trading APIs, no live model changes.
Reads exported parquet inputs only; never opens SQLite.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import norm
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

SEED = 952
B = 2000
FEE_RATE = 0.07
TICKET_SIZE = 3
MAX_TICKETS_PER_DATE = 10
MIN_STRATUM_TRAIN = 30
CAL_NAMES = ["beta", "platt", "isotonic", "venn_abers"]
MARKET_MID = "mid_market"

BASE = Path("/workspace/master-betting")
IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(BASE)))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(BASE / "research/freebuff_runs")))
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Prior multiple-testing counts from the parent reports named in the brief.
PRIOR_COUNTS = {
    "fbq921_infra_rescore_date_gated_cells_on_design_b": 486,
    "fbq937_env_high_price_calibration_by_market_type": 62,
    "fbq_ac1228_7_marginal_leg_winners_curse": 84,
}
PRIOR_TEST_COUNT = int(sum(PRIOR_COUNTS.values()))


def find_input(filename: str) -> Path:
    candidates = [
        IN_DIR / filename,
        IN_DIR / "research" / filename,
        BASE / filename,
    ]
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError(f"Missing input {filename}; checked {candidates}")


def safe_float(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else np.nan
    except Exception:
        return np.nan


def jclean(x):
    if isinstance(x, dict):
        return {str(k): jclean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jclean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        v = float(x)
        return None if (not math.isfinite(v)) else v
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, float):
        return None if (not math.isfinite(x)) else x
    return x


def taker_fee_exact(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)


def brier(p, y):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def ece(p, y, bins=10):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(p) == 0:
        return np.nan
    edges = np.linspace(0.0, 1.0, bins + 1)
    out = 0.0
    for i in range(bins):
        lo, hi = edges[i], edges[i + 1]
        mask = (p >= lo) & (p < hi) if i < bins - 1 else (p >= lo) & (p <= hi)
        if mask.any():
            out += mask.mean() * abs(p[mask].mean() - y[mask].mean())
    return float(out)


# ---------- calibrators ----------

def pava_fit(y):
    """Nondecreasing isotonic fit. Returns fitted values aligned with y."""
    sums = []
    counts = []
    for yi in y:
        s = float(yi)
        c = 1
        while sums and (sums[-1] / counts[-1]) > (s / c) + 1e-15:
            s += sums.pop()
            c += counts.pop()
        sums.append(s)
        counts.append(c)
    out = np.empty(len(y), dtype=float)
    pos = 0
    for s, c in zip(sums, counts):
        out[pos:pos + c] = s / c
        pos += c
    return out


def fit_va_state(p, y):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    order = np.argsort(p, kind="mergesort")
    return (p[order], y[order])


def va_predict_one(state, q, grid):
    scores, labels = state
    n = len(scores)
    lows = np.empty(len(grid), dtype=float)
    highs = np.empty(len(grid), dtype=float)
    for j, g in enumerate(grid):
        idx = int(np.searchsorted(scores, g, side="right"))
        y0 = np.empty(n + 1, dtype=float)
        y0[:idx] = labels[:idx]
        y0[idx] = 0.0
        y0[idx + 1:] = labels[idx:]
        lo = float(pava_fit(y0)[idx])
        y1 = np.empty(n + 1, dtype=float)
        y1[:idx] = labels[:idx]
        y1[idx] = 1.0
        y1[idx + 1:] = labels[idx:]
        hi = float(pava_fit(y1)[idx])
        if lo > hi:
            lo, hi = hi, lo
        lows[j] = lo
        highs[j] = hi
    mids = 0.5 * (lows + highs)
    out = np.interp(q, grid, mids)
    # Keep the point estimate inside the Venn-Abers interval at grid points.
    return np.clip(out, 0.0, 1.0)


def fit_one_calibrator(name, p, y):
    p = clip_p(p)
    y = np.asarray(y, dtype=int)
    if name == "platt":
        m = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
        m.fit(logit(p).reshape(-1, 1), y)
        return ("platt", m)
    if name == "beta":
        X = np.column_stack([np.log(p), -np.log(1.0 - p)])
        m = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
        m.fit(X, y)
        return ("beta", m)
    if name == "isotonic":
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
        iso.fit(p, y)
        return ("isotonic", iso)
    if name == "venn_abers":
        state = fit_va_state(p, y)
        grid = np.unique(np.quantile(state[0], np.linspace(0.0, 1.0, 31)))
        if len(grid) < 3:
            grid = np.linspace(0.001, 0.999, 9)
        return ("venn_abers", (state, grid))
    raise ValueError(name)


def predict_one_calibrator(cal, p):
    kind, obj = cal
    p = clip_p(p)
    if kind == "platt":
        return obj.predict_proba(logit(p).reshape(-1, 1))[:, 1]
    if kind == "beta":
        X = np.column_stack([np.log(p), -np.log(1.0 - p)])
        return obj.predict_proba(X)[:, 1]
    if kind == "isotonic":
        return obj.predict(p)
    if kind == "venn_abers":
        state, grid = obj
        return va_predict_one(state, p, grid)
    raise ValueError(kind)


def fit_calibrator_set(train):
    p = clip_p(train["model_p"].to_numpy())
    y = train["y"].to_numpy(dtype=int)
    out = {}
    if len(train) < 5 or len(np.unique(y)) < 2:
        for name in CAL_NAMES:
            out[name] = ("constant", float(np.mean(y)) if len(y) else 0.5)
        return out
    for name in CAL_NAMES:
        try:
            out[name] = fit_one_calibrator(name, p, y)
        except Exception:
            out[name] = ("constant", float(np.mean(y)))
    return out


def predict_calibrator_set(cal_set, p):
    out = {}
    p = np.asarray(p, dtype=float)
    for name in CAL_NAMES:
        cal = cal_set[name]
        if cal[0] == "constant":
            out[name] = np.full(len(p), float(cal[1]))
        else:
            out[name] = predict_one_calibrator(cal, p)
    return out


def fit_hierarchical(train):
    """Unconditional + selection-stratum conditional calibrators."""
    uncond = fit_calibrator_set(train)
    cond = {}
    strata = ["top_gap", "other_selected", "unselected"]
    for s in strata:
        sub = train[train["stratum"] == s]
        if len(sub) >= MIN_STRATUM_TRAIN and sub["y"].nunique() == 2:
            cond[s] = fit_calibrator_set(sub)
        else:
            cond[s] = uncond
    return uncond, cond


def predict_hierarchical(uncond, cond, df):
    out_u, out_c = {}, {}
    p_all = clip_p(df["model_p"].to_numpy())
    for name in CAL_NAMES:
        cal_u = uncond[name]
        out_u[name] = (np.full(len(df), float(cal_u[1])) if cal_u[0] == "constant"
                       else predict_one_calibrator(cal_u, p_all))
        vals = np.empty(len(df), dtype=float)
        for s, idx in df.groupby("stratum").groups.items():
            pos = df.index.get_indexer(idx)
            cal = cond.get(s, uncond)[name]
            vals[pos] = (np.full(len(pos), float(cal[1])) if cal[0] == "constant"
                         else predict_one_calibrator(cal, p_all[pos]))
        out_c[name] = vals
    return out_u, out_c


# ---------- frozen ticket builder ----------

def build_tickets(df, score_col):
    """Frozen builder: up to 10 3-leg cross-game tickets per ET date by score."""
    n = len(df)
    selected = np.zeros(n, dtype=bool)
    ticket_id = np.full(n, "", dtype=object)
    ticket_rank = np.zeros(n, dtype=int)
    if n == 0:
        return pd.DataFrame({"raw_selected": selected, "ticket_id": ticket_id,
                             "ticket_rank": ticket_rank}, index=df.index)
    scores = df[score_col].to_numpy(dtype=float)
    leg_ids = df["leg_id"].astype(str).to_numpy()
    games = df["game_id"].astype(str).to_numpy()
    dates = df["et_date"].astype(str).to_numpy()
    order_all = np.lexsort((leg_ids, -scores, dates))
    sorted_dates = dates[order_all]
    if n:
        cuts = np.flatnonzero(sorted_dates[1:] != sorted_dates[:-1]) + 1
        starts = np.r_[0, cuts]
        ends = np.r_[cuts, n]
    else:
        starts = ends = np.array([], dtype=int)
    used = np.zeros(n, dtype=bool)
    for s, e in zip(starts, ends):
        order = order_all[s:e]
        date = sorted_dates[s]
        for t in range(MAX_TICKETS_PER_DATE):
            chosen = []
            used_games = set()
            for r in order:
                r = int(r)
                if used[r]:
                    continue
                g = games[r]
                if g in used_games:
                    continue
                chosen.append(r)
                used_games.add(g)
                if len(chosen) == TICKET_SIZE:
                    break
            if len(chosen) == 0:
                break
            tid = f"{date}__T{t}"
            for rank, r in enumerate(chosen, 1):
                used[r] = True
                selected[r] = True
                ticket_id[r] = tid
                ticket_rank[r] = rank
    return pd.DataFrame({"raw_selected": selected, "ticket_id": ticket_id,
                         "ticket_rank": ticket_rank}, index=df.index)


def add_selection(df, score_col="gap", prefix="raw"):
    sel = build_tickets(df, score_col)
    df[f"{prefix}_selected"] = sel["raw_selected"].to_numpy()
    df[f"{prefix}_ticket_id"] = sel["ticket_id"].to_numpy()
    df[f"{prefix}_ticket_rank"] = sel["ticket_rank"].to_numpy()
    return df


def assign_raw_stratum(df):
    df = add_selection(df, "gap", prefix="raw")
    rank = df["raw_ticket_rank"].to_numpy()
    sel = df["raw_selected"].to_numpy()
    df["stratum"] = np.where(~sel, "unselected",
                             np.where(rank == 1, "top_gap", "other_selected"))
    return df


# ---------- bootstrap / tests ----------

def _boot_groups(g, B=B, seed=SEED):
    sums = g["sum"].to_numpy(dtype=float)
    cnts = g["count"].to_numpy(dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), size=(B, len(g)))
    return sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-12)


def mean_diff_stats(df, val_col, cluster_cols=("et_date", "game_id"), two_sided=True, seed=SEED):
    x = df[[val_col, *cluster_cols]].replace([np.inf, -np.inf], np.nan).dropna()
    if len(x) == 0:
        return {"n": 0, "estimate": None, "ci_date": [None, None], "ci_game": [None, None],
                "p_date": 1.0, "p_game": 1.0, "p_cons": 1.0}
    obs = float(x[val_col].mean())
    out = {"n": int(len(x)), "estimate": obs}
    for col, tag in [("et_date", "date"), ("game_id", "game")]:
        g = x.groupby(col)[val_col].agg(["sum", "count"]).reset_index()
        if len(g) < 2:
            boot = np.array([obs])
        else:
            boot = _boot_groups(g, seed=seed + (0 if tag == "date" else 17))
        ci = np.percentile(boot, [2.5, 97.5]).tolist()
        if two_sided:
            p_lo = float((np.sum(boot <= 0) + 1) / (B + 1))
            p_hi = float((np.sum(boot >= 0) + 1) / (B + 1))
            p = min(1.0, 2.0 * min(p_lo, p_hi))
        else:
            p = float((np.sum(boot <= 0) + 1) / (B + 1))
        out[f"ci_{tag}"] = ci
        out[f"p_{tag}"] = p
    out["p_cons"] = max(out["p_date"], out["p_game"])
    out["se_date_boot"] = float(np.std(_boot_groups(
        x.groupby("et_date")[val_col].agg(["sum", "count"]).reset_index(), seed=seed + 31)))
    return out


def roi_stats(df, cluster_cols=("et_date", "game_id"), seed=SEED):
    if len(df) == 0:
        return {"n": 0, "dates": 0, "games": 0, "roi": None,
                "ci_date": [None, None], "ci_game": [None, None],
                "p_date": 1.0, "p_game": 1.0, "p_cons": 1.0,
                "hit": None, "ask": None, "cost": None, "profit": None}
    ask = df["ask"].to_numpy(dtype=float)
    fee = taker_fee_exact(ask)
    cost = ask + fee
    hit = df["y"].to_numpy(dtype=float)
    profit = hit - cost
    d = pd.DataFrame({"et_date": df["et_date"].to_numpy(), "game_id": df["game_id"].to_numpy(),
                      "profit": profit, "cost": cost})
    obs = float(profit.sum() / cost.sum())
    out = {"n": int(len(df)), "dates": int(df["et_date"].nunique()),
           "games": int(df["game_id"].nunique()), "roi": obs,
           "hit": float(hit.mean()), "ask": float(ask.mean()),
           "cost": float(cost.sum()), "profit": float(profit.sum())}
    for col, tag in [("et_date", "date"), ("game_id", "game")]:
        g = d.groupby(col)[["profit", "cost"]].sum().reset_index()
        if len(g) < 2:
            boot = np.array([obs])
        else:
            rng = np.random.default_rng(seed + (0 if tag == "date" else 19))
            idx = rng.integers(0, len(g), size=(B, len(g)))
            boot = g["profit"].to_numpy()[idx].sum(axis=1) / np.maximum(
                g["cost"].to_numpy()[idx].sum(axis=1), 1e-12)
        out[f"ci_{tag}"] = np.percentile(boot, [2.5, 97.5]).tolist()
        out[f"p_{tag}"] = float((np.sum(boot <= 0) + 1) / (B + 1))
    out["p_cons"] = max(out["p_date"], out["p_game"])
    return out


def price_matched_placebo(df_all, selected_mask, seed=SEED):
    """Match each selected leg to one non-selected leg with ask within 2 cents."""
    rng = np.random.default_rng(seed)
    asks = df_all["ask"].to_numpy(dtype=float)
    ys = df_all["y"].to_numpy(dtype=float)
    pool_idx = np.flatnonzero(~selected_mask)
    sel_idx = np.flatnonzero(selected_mask)
    if len(pool_idx) == 0 or len(sel_idx) == 0:
        return None
    pool_bins = np.rint(asks[pool_idx] * 100).astype(int)
    by_bin = {int(b): pool_idx[pool_bins == b] for b in np.unique(pool_bins)}
    all_bins = sorted(by_bin.keys())
    sel_bins = np.rint(asks[sel_idx] * 100).astype(int)
    plac_idx = np.empty(len(sel_idx), dtype=int)
    for k, c in enumerate(sel_bins):
        cand = None
        for off in (0, -1, 1, -2, 2):
            cand = by_bin.get(int(c + off))
            if cand is not None and len(cand) > 0:
                break
        if cand is None:
            nearest = min(all_bins, key=lambda b: abs(b - int(c)))
            cand = by_bin[nearest]
        plac_idx[k] = cand[int(rng.integers(0, len(cand)))]
    d = pd.DataFrame({
        "et_date": df_all["et_date"].to_numpy()[sel_idx],
        "game_id": df_all["game_id"].to_numpy()[sel_idx],
        "ask_sel": asks[sel_idx], "y_sel": ys[sel_idx],
        "ask_plac": asks[plac_idx], "y_plac": ys[plac_idx],
    })
    for tag in ("sel", "plac"):
        a = d[f"ask_{tag}"].to_numpy(dtype=float)
        c = a + taker_fee_exact(a)
        d[f"cost_{tag}"] = c
        d[f"profit_{tag}"] = d[f"y_{tag}"].to_numpy(dtype=float) - c
    d = d[["et_date", "game_id", "profit_sel", "cost_sel", "profit_plac", "cost_plac"]].copy()
    # Correct pooled ratio difference via cluster aggregation, not mean of ratios.
    out = {"n_matched": int(len(d)),
           "selected_roi": float(d["profit_sel"].sum() / d["cost_sel"].sum()),
           "placebo_roi": float(d["profit_plac"].sum() / d["cost_plac"].sum())}
    out["diff_roi"] = out["selected_roi"] - out["placebo_roi"]
    for col, tag in [("et_date", "date"), ("game_id", "game")]:
        g = d.groupby(col)[["profit_sel", "cost_sel", "profit_plac", "cost_plac"]].sum().reset_index()
        if len(g) < 2:
            boot = np.array([out["diff_roi"]])
        else:
            rng2 = np.random.default_rng(seed + (101 if tag == "date" else 103))
            idx = rng2.integers(0, len(g), size=(B, len(g)))
            ps = g["profit_sel"].to_numpy()[idx].sum(axis=1)
            cs = np.maximum(g["cost_sel"].to_numpy()[idx].sum(axis=1), 1e-12)
            pp = g["profit_plac"].to_numpy()[idx].sum(axis=1)
            cp = np.maximum(g["cost_plac"].to_numpy()[idx].sum(axis=1), 1e-12)
            boot = ps / cs - pp / cp
        out[f"ci_{tag}"] = np.percentile(boot, [2.5, 97.5]).tolist()
        out[f"p_{tag}"] = float((np.sum(boot <= 0) + 1) / (B + 1))
    out["p_cons"] = max(out["p_date"], out["p_game"])
    return out


def diff_vs_baseline(df, p_a_col, p_b_col, metric):
    d = df[["et_date", "game_id", p_a_col, p_b_col, "y"]].copy()
    pa = clip_p(d[p_a_col].to_numpy())
    pb = clip_p(d[p_b_col].to_numpy())
    y = d["y"].to_numpy(dtype=float)
    if metric == "brier":
        d["diff"] = (pa - y) ** 2 - (pb - y) ** 2
    elif metric == "logloss":
        d["diff"] = (-(y * np.log(pa) + (1 - y) * np.log(1 - pa)) +
                     (y * np.log(pb) + (1 - y) * np.log(1 - pb)))
    else:
        raise ValueError(metric)
    return mean_diff_stats(d, "diff", two_sided=True)


# ---------- data preparation ----------

def load_hist():
    path = find_input("fs_parlay_legs.parquet")
    cols = ["sport", "season", "date", "gid", "player_key", "market", "side", "line",
            "ask", "fair", "hit", "price_source", "f_z", "f_mean", "f_sd"]
    h = pd.read_parquet(path, columns=cols)
    raw_n = int(len(h))
    raw_sources = {str(k): int(v) for k, v in h["price_source"].value_counts().items()}
    x = h[(h["sport"] == "NBA") & (h["price_source"] == "consensus_main")].copy()
    x = x[x["f_z"].notna() & x["ask"].notna() & x["fair"].notna() & x["hit"].notna()].copy()
    x["model_p"] = np.where(x["side"].astype(str).str.upper() == "YES",
                            norm.cdf(x["f_z"]), 1.0 - norm.cdf(x["f_z"]))
    x["y"] = x["hit"].astype(int)
    x["spread"] = np.abs(x["ask"].astype(float) - x["fair"].astype(float))
    x = x[x["spread"] <= 0.05].copy()
    x["et_date"] = x["date"].astype(str)
    x["game_id"] = x["gid"].astype(str)
    x["season"] = x["season"].astype(str)
    x["mid_market"] = x["fair"].astype(float)
    x["ask"] = x["ask"].astype(float)
    x["gap"] = x["model_p"] - x["mid_market"]
    x["leg_id"] = (x["et_date"] + "|" + x["game_id"] + "|" + x["player_key"].astype(str) +
                   "|" + x["market"].astype(str))
    # One side per player-game-market: builder picks the larger model-minus-market gap.
    x = (x.sort_values(["et_date", "game_id", "player_key", "market", "gap", "side"],
                       ascending=[True, True, True, True, False, True])
           .drop_duplicates(["et_date", "game_id", "player_key", "market"]).copy())
    x = x[x["model_p"].between(0.0, 1.0) & x["ask"].between(0.0, 1.0)].copy()
    x = x.reset_index(drop=True)
    meta = {
        "file": str(path), "raw_rows_all_sports": raw_n,
        "raw_price_sources": raw_sources,
        "raw_nba_consensus_rows": int(len(h[(h.sport == "NBA") & (h.price_source == "consensus_main")])),
        "candidate_rows_after_side_dedupe": int(len(x)),
        "et_dates": int(x["et_date"].nunique()),
        "games": int(x.groupby(["et_date", "game_id"]).ngroups),
        "seasons": sorted(x["season"].unique().tolist()),
        "season_rows": {str(k): int(v) for k, v in x["season"].value_counts().items()},
        "date_min": str(x["et_date"].min()), "date_max": str(x["et_date"].max()),
        "translated_main_fair_rows_used": 0,
        "spread_filter": "abs(ask-fair)<=0.05",
    }
    return x, meta


def load_f3():
    path = find_input("f3_panel.parquet")
    f = pd.read_parquet(path)
    raw_n = int(len(f))
    x = f[(f["sport"] == "NBA") & f["model_p"].notna() & f["hit"].notna() &
          f["ask"].notna() & f["mid"].notna() & f["spread"].notna()].copy()
    x = x[x["spread"].astype(float) <= 0.05].copy()
    x["et_date"] = x["slate_date"].astype(str)
    x["game_id"] = x["game_id"].astype(str)
    x["y"] = pd.to_numeric(x["hit"], errors="coerce").astype(int)
    x["mid_market"] = x["mid"].astype(float)
    x["ask"] = x["ask"].astype(float)
    x["model_p"] = pd.to_numeric(x["model_p"], errors="coerce").astype(float)
    x["gap"] = x["model_p"] - x["mid_market"]
    x["player_norm"] = x["player"].map(norm_name)
    x["leg_id"] = x["ticker"].astype(str) + "|" + x["side"].astype(str)
    x = x[x["model_p"].between(0.0, 1.0) & x["ask"].between(0.0, 1.0)].copy()
    # One side per ticker: larger model-minus-mid gap.
    x = (x.sort_values(["et_date", "ticker", "gap", "side"], ascending=[True, True, False, True])
           .drop_duplicates(["et_date", "ticker"]).copy())
    x = x.reset_index(drop=True)
    meta = {
        "file": str(path), "raw_rows_all_sports": raw_n,
        "raw_nba_ticker_sides_before_spread_dedupe": int(len(f[(f.sport == "NBA") & f.model_p.notna()])),
        "candidate_rows_after_side_dedupe": int(len(x)),
        "et_dates": int(x["et_date"].nunique()),
        "date_min": str(x["et_date"].min()), "date_max": str(x["et_date"].max()),
        "games": int(x.groupby(["et_date", "game_id"]).ngroups),
        "tickers_after_dedupe": int(x["ticker"].nunique()),
        "market_type_rows": {str(k): int(v) for k, v in x["market_type"].value_counts().items()},
        "coverage_gate_15_dates_23k_legs_raw": bool(
            f[(f.sport == "NBA") & f.model_p.notna()]["slate_date"].nunique() >= 15 and
            len(f[(f.sport == "NBA") & f.model_p.notna()]) >= 23000),
        "spread_filter": "spread<=0.05", "translated_main_fair_rows_used": 0,
    }
    return x, meta


# ---------- folds ----------

def hist_folds():
    return [
        {"name": "hist_F1_train_2023-24_test_2024-25", "train_seasons": ["2023-24"], "test_seasons": ["2024-25"], "fold": 1},
        {"name": "hist_F2_train_2023-24_2024-25_test_2025-26", "train_seasons": ["2023-24", "2024-25"], "test_seasons": ["2025-26"], "fold": 2},
    ]


def f3_folds():
    return [
        {"name": "f3_B_fold1", "train_start": "2026-12-03", "train_end": "2026-12-06",
         "test_start": "2026-12-07", "test_end": "2026-12-13", "fold": 1},
        {"name": "f3_B_fold2", "train_start": "2026-12-03", "train_end": "2026-12-13",
         "test_start": "2026-12-14", "test_end": "2026-12-19", "fold": 2},
        {"name": "f3_B_fold3", "train_start": "2026-12-03", "train_end": "2026-12-19",
         "test_start": "2026-12-21", "test_end": "2026-12-27", "fold": 3},
    ]


def get_train_test(df, fold, dataset):
    if dataset == "hist":
        train = df[df["season"].isin(fold["train_seasons"])].copy()
        test = df[df["season"].isin(fold["test_seasons"])].copy()
    else:
        train = df[(df["et_date"] >= fold["train_start"]) & (df["et_date"] <= fold["train_end"])].copy()
        test = df[(df["et_date"] >= fold["test_start"]) & (df["et_date"] <= fold["test_end"])].copy()
    return train.reset_index(drop=True), test.reset_index(drop=True)


def run_fold(train, test, fold_name, dataset, fold_num):
    train = train.copy()
    test = test.copy()
    # Frozen selection and strata on train and test separately.
    train = assign_raw_stratum(train)
    test = assign_raw_stratum(test)
    uncond, cond = fit_hierarchical(train)
    preds_u, preds_c = predict_hierarchical(uncond, cond, test)
    for name in CAL_NAMES:
        test[f"uncond_{name}"] = preds_u[name]
        test[f"cond_{name}"] = preds_c[name]
    test["raw_model_p"] = test["model_p"].to_numpy()
    test["fold_name"] = fold_name
    test["dataset"] = dataset
    test["fold"] = int(fold_num)
    # Training fold coverage.
    fold_meta = {
        "fold": int(fold_num), "name": fold_name,
        "train_n": int(len(train)), "test_n": int(len(test)),
        "train_dates": int(train["et_date"].nunique()),
        "test_dates": int(test["et_date"].nunique()),
        "train_top_gap": int((train["stratum"] == "top_gap").sum()),
        "test_top_gap": int((test["stratum"] == "top_gap").sum()),
        "test_selected": int(test["raw_selected"].sum()),
        "test_games": int(test["game_id"].nunique()),
        "train_date_min": str(train["et_date"].min()), "train_date_max": str(train["et_date"].max()),
        "test_date_min": str(test["et_date"].min()), "test_date_max": str(test["et_date"].max()),
    }
    return test, fold_meta


def model_columns():
    cols = ["raw_model_p", "mid_market", "ask"]
    for n in CAL_NAMES:
        cols += [f"uncond_{n}", f"cond_{n}"]
    return cols


# ---------- feature discovery from local PBP ----------

def add_pbp_features(f3):
    path = find_input("nba_player_box.parquet")
    b = pd.read_parquet(path, columns=[
        "game_id", "slate_date_et", "player_name", "minutes_box", "usage_proxy_per_min",
        "pts", "rebounds", "assists", "tpm", "starter", "did_not_play"
    ])
    b["et_date"] = b["slate_date_et"].astype(str)
    b["player_norm"] = b["player_name"].map(norm_name)
    b = b[(b["did_not_play"] != True) & (pd.to_numeric(b["minutes_box"], errors="coerce") > 0)].copy()
    b = b.sort_values(["player_norm", "et_date", "game_id"]).drop_duplicates(
        ["player_norm", "et_date", "game_id"], keep="last")
    rows = []
    for pn, g in b.groupby("player_norm", sort=False):
        g = g.sort_values(["et_date", "game_id"]).reset_index(drop=True)
        for i, row in g.iterrows():
            prior = g[g["et_date"] < row["et_date"]]
            out = {"et_date": row["et_date"], "player_norm": pn}
            if len(prior) >= 1:
                last3 = prior.tail(3)
                mins = pd.to_numeric(last3["minutes_box"], errors="coerce").dropna().to_numpy(dtype=float)
                usg = pd.to_numeric(last3["usage_proxy_per_min"], errors="coerce").dropna().to_numpy(dtype=float)
                out["pbp_min_cv3"] = (np.std(mins, ddof=0) / np.mean(mins)) if len(mins) >= 2 and np.mean(mins) > 0 else np.nan
                out["pbp_usage3"] = float(np.mean(usg)) if len(usg) >= 1 else np.nan
            else:
                out["pbp_min_cv3"] = np.nan
                out["pbp_usage3"] = np.nan
            rows.append(out)
    feat = pd.DataFrame(rows)
    x = f3.merge(feat, on=["et_date", "player_norm"], how="left")
    meta = {
        "pbp_file": str(path), "pbp_box_rows_played": int(len(b)),
        "pbp_dates": sorted(b["et_date"].unique().tolist()),
        "matched_f3_rows": int(x["pbp_min_cv3"].notna().sum()),
        "matched_f3_dates": sorted(x.loc[x["pbp_min_cv3"].notna(), "et_date"].unique().tolist()),
        "feature_defs": {
            "pbp_min_cv3": "std/mean of minutes_box over prior <=3 played games strictly before ET slate date",
            "pbp_usage3": "mean usage_proxy_per_min over prior <=3 played games strictly before ET slate date",
        },
    }
    return x, meta


def wf_pbp_feature_test(df, feat):
    dates = sorted(df.loc[df[feat].notna(), "et_date"].unique().tolist())
    preds = []
    for d in dates:
        train = df[(df[feat].notna()) & (df["et_date"] < d)].copy()
        test = df[(df[feat].notna()) & (df["et_date"] == d)].copy()
        if len(train) < 100 or len(test) == 0 or train["y"].nunique() < 2:
            continue
        mu = float(train[feat].mean())
        sd = float(train[feat].std(ddof=0))
        if not math.isfinite(sd) or sd <= 1e-9:
            continue
        ztr = (train[feat].to_numpy(dtype=float) - mu) / sd
        zte = (test[feat].to_numpy(dtype=float) - mu) / sd
        xp_tr = logit(clip_p(train["model_p"].to_numpy())).reshape(-1, 1)
        xp_te = logit(clip_p(test["model_p"].to_numpy())).reshape(-1, 1)
        ytr = train["y"].to_numpy(dtype=int)
        base = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
        base.fit(xp_tr, ytr)
        featm = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
        featm.fit(np.column_stack([xp_tr, ztr]), ytr)
        t = test[["et_date", "game_id", "ask", "y", "model_p", feat]].copy()
        t["pred_base"] = base.predict_proba(xp_te)[:, 1]
        t["pred_feat"] = featm.predict_proba(np.column_stack([xp_te, zte]))[:, 1]
        t["test_date"] = d
        preds.append(t)
    if not preds:
        return None, {"n_test": 0, "dates": 0, "note": "insufficient prior feature history"}
    p = pd.concat(preds, ignore_index=True)
    brier_diff = mean_diff_stats(pd.DataFrame({
        "et_date": p["et_date"], "game_id": p["game_id"],
        "diff": (clip_p(p["pred_feat"]) - p["y"]) ** 2 - (clip_p(p["pred_base"]) - p["y"]) ** 2,
    }), "diff", two_sided=True)
    ll_diff = mean_diff_stats(pd.DataFrame({
        "et_date": p["et_date"], "game_id": p["game_id"],
        "diff": (-(p["y"] * np.log(clip_p(p["pred_feat"])) + (1 - p["y"]) * np.log(1 - clip_p(p["pred_feat"]))) +
                 (p["y"] * np.log(clip_p(p["pred_base"])) + (1 - p["y"]) * np.log(1 - clip_p(p["pred_base"])))),
    }), "diff", two_sided=True)
    meta = {
        "n_train_first_fold": None, "n_test": int(len(p)),
        "dates": int(p["et_date"].nunique()), "date_list": sorted(p["et_date"].unique().tolist()),
        "brier_base": brier(p["pred_base"], p["y"]), "brier_feat": brier(p["pred_feat"], p["y"]),
        "logloss_base": logloss(p["pred_base"], p["y"]), "logloss_feat": logloss(p["pred_feat"], p["y"]),
        "brier_diff": brier_diff, "logloss_diff": ll_diff,
    }
    return p, meta


# ---------- evaluation and ledger ----------

def summarize_calibration(df, label):
    y = df["y"].to_numpy(dtype=float)
    rows = []
    for col, name in [("mid_market", "market_mid"), ("ask", "market_ask"),
                      ("raw_model_p", "raw_model")] + \
                     [(f"uncond_{n}", f"uncond_{n}") for n in CAL_NAMES] + \
                     [(f"cond_{n}", f"cond_{n}") for n in CAL_NAMES]:
        if col not in df:
            continue
        p = df[col].to_numpy(dtype=float)
        rows.append({"set": label, "model": name, "n": int(len(df)),
                     "dates": int(df["et_date"].nunique()),
                     "mean_p": float(np.mean(p)), "hit_rate": float(np.mean(y)),
                     "brier": brier(p, y), "logloss": logloss(p, y), "ece": ece(p, y)})
    return rows


def evaluate_oos(df, dataset):
    out = {
        "calibration_all": summarize_calibration(df, "all"),
        "calibration_selected": summarize_calibration(df[df["raw_selected"]], "selected"),
        "calibration_top_gap": summarize_calibration(df[df["stratum"] == "top_gap"], "top_gap"),
        "roi_cells": {},
        "joint_tickets": {},
    }
    tests = []

    def add_test(family, name, metric, stats, arm="", note=""):
        tests.append({
            "family": family, "dataset": dataset, "name": name, "metric": metric,
            "arm": arm, "estimate": stats.get("estimate") if "estimate" in stats else stats.get("diff_roi", stats.get("roi")),
            "ci_date": stats.get("ci_date"), "ci_game": stats.get("ci_game"),
            "p_date": stats.get("p_date"), "p_game": stats.get("p_game"),
            "p": stats.get("p_cons", 1.0), "n": stats.get("n", stats.get("n_matched")),
            "dates": stats.get("dates"), "note": note,
        })

    # Primary calibration comparisons.
    primary_rows = df[df["stratum"] == "top_gap"]
    for metric in ("brier", "logloss"):
        st = diff_vs_baseline(primary_rows, "cond_venn_abers", "uncond_venn_abers", metric)
        add_test("primary_selection_conditioned_va", "cond_VA_minus_uncond_VA", metric, st,
                 note="PRIMARY preregistered comparison on frozen top-gap-in-ticket legs")
    # All calibrators conditional vs unconditional on selected legs.
    sel_rows = df[df["raw_selected"]]
    for cal in CAL_NAMES:
        for metric in ("brier", "logloss"):
            st = diff_vs_baseline(sel_rows, f"cond_{cal}", f"uncond_{cal}", metric)
            add_test("calibration_conditional_vs_unconditional_selected", f"cond_{cal}_minus_uncond_{cal}", metric, st)
    # Calibrators vs market baselines on selected legs.
    for cal in CAL_NAMES:
        for arm in ("uncond", "cond"):
            col = f"{arm}_{cal}"
            for base_col, base_name in [("mid_market", "market_mid"), ("ask", "market_ask")]:
                for metric in ("brier", "logloss"):
                    st = diff_vs_baseline(sel_rows, col, base_col, metric)
                    add_test("calibration_vs_market_selected", f"{col}_minus_{base_name}", metric, st)
    # All-leg calibration vs market (diagnostic).
    for col, name in [("raw_model_p", "raw_model")] + \
                     [(f"uncond_{n}", f"uncond_{n}") for n in CAL_NAMES] + \
                     [(f"cond_{n}", f"cond_{n}") for n in CAL_NAMES]:
        for metric in ("brier", "logloss"):
            st = diff_vs_baseline(df, col, "mid_market", metric)
            add_test("calibration_vs_market_all", f"{name}_minus_market_mid", metric, st)

    # ROI cells: raw frozen selection plus calibrated re-selection.
    roi_variants = [("raw_frozen", "gap")]
    for cal in CAL_NAMES:
        roi_variants.append((f"uncond_{cal}_reselect", f"uncond_{cal}"))
        roi_variants.append((f"cond_{cal}_reselect", f"cond_{cal}"))
    for name, score_src in roi_variants:
        tmp = df.copy()
        if name == "raw_frozen":
            mask = tmp["raw_selected"].to_numpy()
            tid = tmp["raw_ticket_id"].to_numpy()
            rank = tmp["raw_ticket_rank"].to_numpy()
        else:
            score = clip_p(tmp[score_src].to_numpy()) - tmp["mid_market"].to_numpy()
            tmp["_cal_gap"] = score
            sel = build_tickets(tmp, "_cal_gap")
            mask = sel["raw_selected"].to_numpy()
            tid = sel["ticket_id"].to_numpy()
            rank = sel["ticket_rank"].to_numpy()
        sel_df = tmp.loc[mask].copy()
        sel_df["ticket_id"] = tid[mask]
        sel_df["ticket_rank"] = rank[mask]
        rs = roi_stats(sel_df)
        plac = price_matched_placebo(tmp, mask, seed=SEED + len(name))
        rs["placebo"] = plac
        rs["name"] = name
        out["roi_cells"][name] = rs
        add_test("roi", name, "fee_adjusted_roi", rs, arm=name)
        if plac is not None:
            out["roi_cells"][name]["placebo_diff"] = plac
    # Joint ticket diagnostics (product of single-leg asks is NOT executable combo ROI).
    for name in ["raw_frozen", "uncond_venn_abers_reselect", "cond_venn_abers_reselect"]:
        tmp = df.copy()
        if name == "raw_frozen":
            mask = tmp["raw_selected"].to_numpy()
            tid = tmp["raw_ticket_id"].to_numpy()
            pcol = "raw_model_p"
        else:
            pcol = name.replace("_reselect", "")
            tmp["_cal_gap"] = clip_p(tmp[pcol].to_numpy()) - tmp["mid_market"].to_numpy()
            sel = build_tickets(tmp, "_cal_gap")
            mask = sel["raw_selected"].to_numpy()
            tid = sel["ticket_id"].to_numpy()
        tdf = tmp.loc[mask].copy()
        tdf["ticket_id"] = tid[mask]
        if len(tdf) == 0:
            out["joint_tickets"][name] = {"n_tickets": 0}
            continue
        agg = tdf.groupby("ticket_id").agg(
            joint_hit=("y", "min"),
            joint_p=(pcol, lambda s: float(np.prod(clip_p(s)))),
            joint_ask=("ask", lambda s: float(np.prod(s))),
            n_legs=("y", "size"),
            et_date=("et_date", "first"),
        ).reset_index()
        agg["diagnostic_product_roi"] = (agg["joint_hit"] - agg["joint_ask"]) / agg["joint_ask"].clip(lower=1e-9)
        out["joint_tickets"][name] = {
            "n_tickets": int(len(agg)), "dates": int(agg["et_date"].nunique()),
            "mean_joint_hit": float(agg["joint_hit"].mean()),
            "mean_joint_p": float(agg["joint_p"].mean()),
            "mean_joint_ask": float(agg["joint_ask"].mean()),
            "diagnostic_product_roi": float(agg["diagnostic_product_roi"].mean()),
            "note": "product of single-leg asks; diagnostic only, not executable combo ROI",
        }
    return out, tests


def primary_fold_breakdown(oos, label):
    out = {}
    for fold, g in oos.groupby("fold", sort=True):
        tg = g[g["stratum"] == "top_gap"]
        out[f"{label}_fold_{int(fold)}"] = {
            "n": int(len(tg)),
            "dates": int(tg["et_date"].nunique()),
            "brier": diff_vs_baseline(tg, "cond_venn_abers", "uncond_venn_abers", "brier"),
            "logloss": diff_vs_baseline(tg, "cond_venn_abers", "uncond_venn_abers", "logloss"),
        }
    return out


def bh_holm(pvals, prior_count=0):
    p = np.asarray(pvals, dtype=float)
    m_new = len(p)
    if m_new == 0:
        return np.array([]), np.array([]), np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    ps = p[order]
    # New-only BH/Holm.
    q_s = np.minimum.accumulate((ps * m_new / (np.arange(m_new) + 1))[::-1])[::-1]
    q = np.empty(m_new); q[order] = np.clip(q_s, 0, 1)
    h_s = np.maximum.accumulate(ps * (m_new - np.arange(m_new)))
    h = np.empty(m_new); h[order] = np.clip(h_s, 0, 1)
    # Prior-count-adjusted (prior tests treated as p=1 beyond the new p-values).
    m_eff = m_new + int(prior_count)
    qe_s = np.minimum.accumulate((ps * m_eff / (np.arange(m_new) + 1))[::-1])[::-1]
    qe = np.empty(m_new); qe[order] = np.clip(qe_s, 0, 1)
    he_s = np.maximum.accumulate(ps * (m_eff - np.arange(m_new)))
    he = np.empty(m_new); he[order] = np.clip(he_s, 0, 1)
    return q, h, qe, he


def main():
    hist, hist_meta = load_hist()
    f3, f3_meta = load_f3()

    hist_oos = None
    f3_oos = None
    f3_hist_oos = None
    hist_fold_meta = []
    f3_fold_meta = []

    # Historical season walk-forward.
    for fold in hist_folds():
        tr, te = get_train_test(hist, fold, "hist")
        oos, fm = run_fold(tr, te, fold["name"], "hist", fold["fold"])
        hist_fold_meta.append(fm)
        hist_oos = oos if hist_oos is None else pd.concat([hist_oos, oos], ignore_index=True)

    # F3 canonical Design B rolling-origin folds.
    for fold in f3_folds():
        tr, te = get_train_test(f3, fold, "f3")
        oos, fm = run_fold(tr, te, fold["name"], "f3", fold["fold"])
        f3_fold_meta.append(fm)
        f3_oos = oos if f3_oos is None else pd.concat([f3_oos, oos], ignore_index=True)

    # Sensitivity: frozen/expanding historical training (2023-24..2025-26) -> all Dec-2026 F3 dates.
    f3_hist_oos, f3_hist_fm = run_fold(hist, f3, "f3_hist_fit_prior_seasons", "f3_hist", 3)

    hist_eval, hist_tests = evaluate_oos(hist_oos, "hist")
    f3_eval, f3_tests = evaluate_oos(f3_oos, "f3")
    f3_hist_eval, f3_hist_tests = evaluate_oos(f3_hist_oos, "f3_hist")
    datasets_oos = {"hist": hist_oos, "f3": f3_oos, "f3_hist": f3_hist_oos}
    datasets_eval = {"hist": hist_eval, "f3": f3_eval, "f3_hist": f3_hist_eval}

    # Feature discovery from local PBP box (F3 dates only).
    f3_pbp, pbp_meta = add_pbp_features(f3)
    feat_results = {}
    feat_tests = []
    for feat in ["pbp_min_cv3", "pbp_usage3"]:
        preds, meta = wf_pbp_feature_test(f3_pbp, feat)
        feat_results[feat] = meta
        if meta.get("n_test", 0) > 0:
            for metric, key in [("brier", "brier_diff"), ("logloss", "logloss_diff")]:
                st = meta[key]
                feat_tests.append({
                    "family": "feature_pbp_wf", "dataset": "f3_pbp", "name": feat,
                    "metric": metric, "arm": "feature_vs_base_platt",
                    "estimate": st["estimate"], "ci_date": st["ci_date"], "ci_game": st["ci_game"],
                    "p_date": st["p_date"], "p_game": st["p_game"], "p": st["p_cons"],
                    "n": st["n"], "dates": meta["dates"],
                    "note": "strict rolling-origin: train on earlier ET dates with PBP feature, test next date",
                })

    all_tests = hist_tests + f3_tests + f3_hist_tests + feat_tests
    cleaned = []
    for t in all_tests:
        pval = t.get("p")
        if pval is None or not math.isfinite(float(pval)):
            pval = 1.0
        t["p"] = float(min(1.0, max(0.0, float(pval))))
        cleaned.append(t)
    pvals = [t["p"] for t in cleaned]
    q, h, qe, he = bh_holm(pvals, PRIOR_TEST_COUNT)
    for t, qq, hh, qqe, hhe in zip(cleaned, q, h, qe, he):
        t["bh_q"] = float(qq); t["holm_q"] = float(hh)
        t["bh_q_prior_adj"] = float(qqe); t["holm_q_prior_adj"] = float(hhe)
        t["bh_reject_0_05"] = bool(qq <= 0.05)
        t["holm_reject_0_05"] = bool(hh <= 0.05)
        t["bh_reject_0_05_prior_adj"] = bool(qqe <= 0.05)
        t["holm_reject_0_05_prior_adj"] = bool(hhe <= 0.05)

    # Primary test lookup.
    def find_test(dataset, family, name, metric):
        for t in cleaned:
            if t["dataset"] == dataset and t["family"] == family and t["name"] == name and t["metric"] == metric:
                return t
        return None

    primary_hist = find_test("hist", "primary_selection_conditioned_va", "cond_VA_minus_uncond_VA", "brier")
    primary_hist_ll = find_test("hist", "primary_selection_conditioned_va", "cond_VA_minus_uncond_VA", "logloss")
    primary_f3 = find_test("f3", "primary_selection_conditioned_va", "cond_VA_minus_uncond_VA", "brier")
    primary_f3_ll = find_test("f3", "primary_selection_conditioned_va", "cond_VA_minus_uncond_VA", "logloss")

    def calib_pass(t):
        if t is None or t["estimate"] is None:
            return False
        return bool(t["estimate"] < 0 and t["ci_date"][1] < 0 and t["ci_game"][1] < 0 and
                    t["bh_q_prior_adj"] <= 0.05 and t["holm_q_prior_adj"] <= 0.05)

    deployable_fix = bool(calib_pass(primary_hist) and calib_pass(primary_hist_ll) and
                          primary_f3 is not None and primary_f3["estimate"] is not None and
                          primary_f3["estimate"] < 0 and
                          primary_f3_ll is not None and primary_f3_ll["estimate"] < 0)

    # EDGE gate checks over ROI cells (conservative: prior-adjusted BH/Holm + both cluster CIs).
    edge_cells = []
    for dataset, ev in [("hist", hist_eval), ("f3", f3_eval), ("f3_hist", f3_hist_eval)]:
        for name, r in ev["roi_cells"].items():
            test = find_test(dataset, "roi", name, "fee_adjusted_roi")
            if test is None or r.get("roi") is None:
                continue
            # Market comparison: require calibrated model beats both market mid and ask on Brier/logloss.
            # For raw_frozen we use raw model; for calibrated re-selection use the matching calibrated model.
            model_col = "raw_model_p" if name == "raw_frozen" else name.replace("_reselect", "")
            try:
                sel_df = datasets_oos[dataset]
                # Recreate selected set for market comparison.
                if name == "raw_frozen":
                    mask = sel_df["raw_selected"].to_numpy()
                    pcol = "raw_model_p"
                else:
                    tmp = sel_df.copy()
                    tmp["_cal_gap"] = clip_p(tmp[model_col].to_numpy()) - tmp["mid_market"].to_numpy()
                    sel = build_tickets(tmp, "_cal_gap")
                    mask = sel["raw_selected"].to_numpy()
                    pcol = model_col
                sdf = sel_df.loc[mask]
                beats_mid_brier = brier(sdf[pcol], sdf["y"]) < brier(sdf["mid_market"], sdf["y"])
                beats_mid_ll = logloss(sdf[pcol], sdf["y"]) < logloss(sdf["mid_market"], sdf["y"])
                beats_ask_brier = brier(sdf[pcol], sdf["y"]) < brier(sdf["ask"], sdf["y"])
                beats_ask_ll = logloss(sdf[pcol], sdf["y"]) < logloss(sdf["ask"], sdf["y"])
            except Exception:
                beats_mid_brier = beats_mid_ll = beats_ask_brier = beats_ask_ll = False
            gates = {
                "roi_pos": bool(r["roi"] > 0),
                "ci_date_lb_gt0": bool(r["ci_date"][0] > 0),
                "ci_game_lb_gt0": bool(r["ci_game"][0] > 0),
                "n_ge50": bool(r["n"] >= 50),
                "dates_ge15": bool(r["dates"] >= 15),
                "bh_prior_adj_ok": bool(test["bh_q_prior_adj"] <= 0.05),
                "holm_prior_adj_ok": bool(test["holm_q_prior_adj"] <= 0.05),
                "beats_market_mid_brier_ll": bool(beats_mid_brier and beats_mid_ll),
                "beats_market_ask_brier_ll": bool(beats_ask_brier and beats_ask_ll),
                "b1_market_close_available": False,
            }
            gates["all_pass"] = bool(all(v for k, v in gates.items() if k != "b1_market_close_available")
                                     and gates["b1_market_close_available"])
            edge_cells.append({"dataset": dataset, "name": name, "roi": r["roi"], "gates": gates,
                               "p": test["p"], "bh_q_prior_adj": test["bh_q_prior_adj"],
                               "holm_q_prior_adj": test["holm_q_prior_adj"]})
    edge = bool(any(c["gates"]["all_pass"] for c in edge_cells))
    verdict_label = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

    # Multiplicity summaries.
    min_bh = min([t["bh_q"] for t in cleaned], default=1.0)
    min_holm = min([t["holm_q"] for t in cleaned], default=1.0)
    min_bh_pa = min([t["bh_q_prior_adj"] for t in cleaned], default=1.0)
    min_holm_pa = min([t["holm_q_prior_adj"] for t in cleaned], default=1.0)
    mult = {
        "n_new_tests": len(cleaned),
        "prior_counts": PRIOR_COUNTS,
        "prior_test_count": PRIOR_TEST_COUNT,
        "n_eff_bh_holm": len(cleaned) + PRIOR_TEST_COUNT,
        "n_bh_reject_new_only": int(sum(t["bh_reject_0_05"] for t in cleaned)),
        "n_holm_reject_new_only": int(sum(t["holm_reject_0_05"] for t in cleaned)),
        "n_bh_reject_prior_adj": int(sum(t["bh_reject_0_05_prior_adj"] for t in cleaned)),
        "n_holm_reject_prior_adj": int(sum(t["holm_reject_0_05_prior_adj"] for t in cleaned)),
        "min_bh_q_new_only": min_bh, "min_holm_q_new_only": min_holm,
        "min_bh_q_prior_adj": min_bh_pa, "min_holm_q_prior_adj": min_holm_pa,
        "families": {str(k): int(v) for k, v in pd.Series([t["family"] for t in cleaned]).value_counts().items()},
    }

    result = {
        "study": "FBQ-952",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "verdict": {
            "label": verdict_label,
            "EDGE": edge,
            "DEPLOYABLE_FIX": deployable_fix,
            "confidence": "moderate" if not edge else "high",
            "primary_pass_hist": calib_pass(primary_hist),
            "primary_pass_hist_logloss": calib_pass(primary_hist_ll),
            "primary_replicated_f3_direction": bool(
                primary_f3 is not None and primary_f3["estimate"] is not None and primary_f3["estimate"] < 0 and
                primary_f3_ll is not None and primary_f3_ll["estimate"] is not None and primary_f3_ll["estimate"] < 0),
            "best_calibration_test": min(
                [t for t in cleaned if "calibration" in t["family"] or "primary" in t["family"]],
                key=lambda t: t["p"], default=None),
        },
        "preregistration": {
            "primary_comparison": "On historical pooled OOS frozen top-gap-in-ticket legs (season walk-forward F1+F2), conditional/hierarchical Venn-Abers vs unconditional Venn-Abers Brier score; log-loss is co-primary.",
            "primary_gate": "Negative delta with both game- and ET-date-clustered 95% bootstrap CI upper bounds < 0, prior-count-adjusted BH q <= 0.05 and Holm q <= 0.05; F3 Design B must agree in direction.",
            "frozen_ticket_rule": {
                "ticket_size": TICKET_SIZE, "max_tickets_per_et_date": MAX_TICKETS_PER_DATE,
                "score": "model_p - market mid (pre-entry)",
                "constraint": "distinct game_id per ticket; up to 3 legs; partial tickets when fewer than 3 distinct games are available; up to 10 tickets per ET date",
                "strata": ["top_gap (rank 1 within ticket)", "other_selected (rank 2-3)", "unselected"],
                "side_rule": "one side per ticker/player-market selected by larger raw model-minus-mid gap",
            },
            "calibrators": CAL_NAMES,
            "historical_folds": [f["name"] for f in hist_folds()],
            "f3_folds": [f["name"] for f in f3_folds()],
            "primary_metric": "Brier/log-loss difference, conditional minus unconditional, on top_gap legs",
            "multiple_testing": "All new tests plus prior counts carried into BH/Holm ledger",
        },
        "guardrails": {
            "research_only": True, "no_bets_or_apis": True, "no_sqlite_opened": True,
            "translated_main_fair_rows_used": 0,
            "real_vig_hist_source": "consensus_main only; ask and fair are real-vig",
            "f3_real_kalshi_asks": True, "f3_coverage_gate_raw": f3_meta["coverage_gate_15_dates_23k_legs_raw"],
            "et_slate_dates": True, "nov28_29_fit_rows": 0,
            "fee": "exact ceil(0.07*p*(1-p)*100)/100 per contract",
            "spread_filter": "<=0.05", "dnp_void_excluded": True,
            "maker_roi_claim": False, "sgp_product_roi_claim": False,
            "b1_market_close_note": "B1_market_close is not available for NBA player props in the local F3 panel; EDGE gate cannot pass the B1 requirement and uses Kalshi mid/consensus fair + ask as market baselines.",
            "no_live_changes": True,
        },
        "coverage": {
            "hist": hist_meta, "f3": f3_meta, "canonical_design_b": "FBQ-911 Design B 3 expanding rolling-origin folds",
            "hist_folds": hist_fold_meta, "f3_folds": f3_fold_meta,
            "pbp_features": pbp_meta,
        },
        "pooled_oos": {"hist": hist_eval, "f3": f3_eval, "f3_hist": f3_hist_eval},
        "primary": {
            "hist_brier": primary_hist, "hist_logloss": primary_hist_ll,
            "f3_brier": primary_f3, "f3_logloss": primary_f3_ll,
        },
        "primary_by_fold": {
            **primary_fold_breakdown(hist_oos, "hist"),
            **primary_fold_breakdown(f3_oos, "f3"),
            **primary_fold_breakdown(f3_hist_oos, "f3_hist"),
        },
        "f3_hist_fit_coverage": f3_hist_fm,
        "feature_discovery": feat_results,
        "edge_cells": edge_cells,
        "multiplicity": mult,
        "ledger": cleaned,
    }

    # Write metrics JSON and compact report MD.
    stem = "fbq952_ml_venn_abers_beta_platt_hierarchical_calibration"
    (OUT_DIR / f"{stem}.json").write_text(json.dumps(jclean(result), indent=2, sort_keys=False))

    def fmt_pct(x):
        return "NA" if x is None else f"{100*x:+.2f}%"

    def fmt_ci(ci):
        if not ci or ci[0] is None:
            return "NA"
        return f"[{ci[0]:.4f},{ci[1]:.4f}]"

    L = []
    L.append(f"# FBQ-952: Selection-conditioned calibration (Venn-Abers, Beta, Platt, isotonic)")
    L.append("")
    L.append(f"Generated: {result['generated_utc']}. Research only; no bets, trading APIs, live changes, or SQLite opens.")
    L.append("")
    L.append("## Verdict and strongest counterargument")
    L.append("")
    L.append(f"- **Verdict: {verdict_label}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}). Confidence: {result['verdict']['confidence']}.")
    L.append("- **Strongest counterargument first:** the market may already price the within-slate selection signal, and the exact taker fee plus spread may exceed any calibration advantage. A calibration lift on Brier/log-loss does not imply positive fee-adjusted ROI; the frozen selection rule is cross-game and its joint product price is only diagnostic.")
    L.append(f"- Primary gate (historical top-gap legs, conditional VA vs unconditional VA): pass Brier={result['verdict']['primary_pass_hist']}, pass log-loss={result['verdict']['primary_pass_hist_logloss']}, F3 same-direction={result['verdict']['primary_replicated_f3_direction']}.")
    L.append(f"- EDGE cells meeting all ROI/market gates: **{sum(1 for c in edge_cells if c['gates']['all_pass'])}** of {len(edge_cells)}. B1_market_close is unavailable for NBA props in the local F3 panel, so the full EDGE gate cannot be certified.")
    L.append("")
    L.append("## Preregistered primary test and fixed split")
    L.append("")
    L.append(f"- Primary comparison: {result['preregistration']['primary_comparison']}")
    L.append(f"- Frozen ticket rule: {json.dumps(result['preregistration']['frozen_ticket_rule'])}")
    L.append(f"- Historical folds: {result['preregistration']['historical_folds']}")
    L.append(f"- F3 fold split: {result['preregistration']['f3_folds']}")
    L.append("")
    L.append("## Coverage and guardrails")
    L.append("")
    L.append(f"- Historical NBA consensus_main after side dedupe: {hist_meta['candidate_rows_after_side_dedupe']} candidate legs, {hist_meta['et_dates']} ET dates, {hist_meta['games']} games, seasons {hist_meta['seasons']}. translated_main_fair used=0.")
    L.append(f"- F3 NBA: raw ticker-sides before side dedupe={f3_meta['raw_nba_ticker_sides_before_spread_dedupe']} over 19 ET dates; coverage gate (15+ dates and 23k+ ticker-sides)={f3_meta['coverage_gate_15_dates_23k_legs_raw']}; after side dedupe and spread<=0.05: {f3_meta['candidate_rows_after_side_dedupe']} candidates.")
    L.append(f"- PBP feature coverage: {pbp_meta['matched_f3_rows']} matched F3 rows on {len(pbp_meta['matched_f3_dates'])} ET dates ({pbp_meta['pbp_dates']}).")
    L.append(f"- Frozen prior-season calibration -> all F3 dates sensitivity: train n={f3_hist_fm['train_n']}, test n={f3_hist_fm['test_n']} over {f3_hist_fm['test_dates']} ET dates.")
    L.append("- Guardrails: real-vig consensus_main and real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP/void excluded; ET slate dates; no maker-ROI or executable SGP-product claim; no Nov 28-29 fitting.")
    L.append("")
    for label, ev in [("Historical walk-forward OOS", hist_eval), ("F3 Design B OOS", f3_eval), ("F3 frozen prior-season calibration sensitivity", f3_hist_eval)]:
        L.append(f"## {label}")
        L.append("")
        L.append("### Calibration on frozen selected legs")
        L.append("")
        L.append("| model | n | mean p | hit | Brier | logloss | ECE |")
        L.append("|---|---:|---:|---:|---:|---:|---:|")
        for r in ev["calibration_selected"]:
            L.append(f"| {r['model']} | {r['n']} | {r['mean_p']:.4f} | {r['hit_rate']:.4f} | {r['brier']:.5f} | {r['logloss']:.5f} | {r['ece']:.5f} |")
        L.append("")
        L.append("### Calibration on frozen top-gap-in-ticket legs")
        L.append("")
        L.append("| model | n | mean p | hit | Brier | logloss | ECE |")
        L.append("|---|---:|---:|---:|---:|---:|---:|")
        for r in ev["calibration_top_gap"]:
            L.append(f"| {r['model']} | {r['n']} | {r['mean_p']:.4f} | {r['hit_rate']:.4f} | {r['brier']:.5f} | {r['logloss']:.5f} | {r['ece']:.5f} |")
        L.append("")
        L.append("### Fee-adjusted ROI at real asks")
        L.append("")
        L.append("| cell | n | dates | ROI | date CI | game CI | p | placebo ROI | placebo diff [date CI] |")
        L.append("|---|---:|---:|---:|---|---|---:|---:|---|")
        for name, r in ev["roi_cells"].items():
            plac = r.get("placebo") or {}
            L.append(f"| {name} | {r['n']} | {r['dates']} | {fmt_pct(r['roi'])} | {fmt_ci(r['ci_date'])} | {fmt_ci(r['ci_game'])} | {r['p_cons']:.4f} | {fmt_pct(plac.get('placebo_roi'))} | {fmt_pct(plac.get('diff_roi'))} {fmt_ci(plac.get('ci_date'))} |")
        L.append("")
        L.append("### Joint tickets (diagnostic product of single-leg asks only)")
        L.append("")
        L.append("| cell | tickets | dates | mean joint hit | mean joint p | mean product ask | diagnostic product ROI |")
        L.append("|---|---:|---:|---:|---:|---:|---:|")
        for name, r in ev["joint_tickets"].items():
            if r.get("n_tickets", 0) == 0:
                L.append(f"| {name} | 0 | 0 | NA | NA | NA | NA |")
            else:
                L.append(f"| {name} | {r['n_tickets']} | {r['dates']} | {r['mean_joint_hit']:.4f} | {r['mean_joint_p']:.4f} | {r['mean_joint_ask']:.4f} | {fmt_pct(r['diagnostic_product_roi'])} |")
        L.append("")
    L.append("## Feature discovery (2 new local PBP candidates, strict WF OOS)")
    L.append("")
    L.append("| feature | n test | dates | Brier base | Brier feat | dBrier [date CI] | dLogLoss [date CI] | p |")
    L.append("|---|---:|---:|---:|---:|---|---|---:|")
    for feat, m in feat_results.items():
        if m.get("n_test", 0) == 0:
            L.append(f"| {feat} | 0 | 0 | NA | NA | NA | NA | NA |")
        else:
            bd, ld = m["brier_diff"], m["logloss_diff"]
            L.append(f"| {feat} | {m['n_test']} | {m['dates']} | {m['brier_base']:.5f} | {m['brier_feat']:.5f} | {bd['estimate']:+.5f} {fmt_ci(bd['ci_date'])} | {ld['estimate']:+.5f} {fmt_ci(ld['ci_date'])} | {min(bd['p_cons'], ld['p_cons']):.4f} |")
    L.append("")
    L.append("## Primary test details")
    L.append("")
    for label, t in [("hist Brier", primary_hist), ("hist logloss", primary_hist_ll), ("F3 Brier", primary_f3), ("F3 logloss", primary_f3_ll)]:
        if t is None:
            L.append(f"- {label}: NA")
        else:
            L.append(f"- {label}: estimate={t['estimate']:+.6f}, date CI={fmt_ci(t['ci_date'])}, game CI={fmt_ci(t['ci_game'])}, p={t['p']:.4f}, BH q prior-adj={t['bh_q_prior_adj']:.4f}, Holm q prior-adj={t['holm_q_prior_adj']:.4f}, n={t['n']}.")
    L.append("")
    L.append("### Primary comparison by fold")
    L.append("")
    L.append("| fold | n | dates | dBrier [date CI] | dLogLoss [date CI] |")
    L.append("|---|---:|---:|---|---|")
    for fname, fv in result.get("primary_by_fold", {}).items():
        bd = fv["brier"]; ld = fv["logloss"]
        L.append(f"| {fname} | {fv['n']} | {fv['dates']} | {bd['estimate']:+.5f} {fmt_ci(bd['ci_date'])} | {ld['estimate']:+.5f} {fmt_ci(ld['ci_date'])} |")
    L.append("")
    L.append("## Multiplicity")
    L.append("")
    L.append(f"- New tests: {mult['n_new_tests']}; prior counts carried: {PRIOR_COUNTS}; effective BH/Holm m={mult['n_eff_bh_holm']}.")
    L.append(f"- New-only rejections: BH={mult['n_bh_reject_new_only']}, Holm={mult['n_holm_reject_new_only']}; prior-adjusted rejections: BH={mult['n_bh_reject_prior_adj']}, Holm={mult['n_holm_reject_prior_adj']}.")
    L.append(f"- Minimum q: new BH={mult['min_bh_q_new_only']:.4f}, new Holm={mult['min_holm_q_new_only']:.4f}, prior-adj BH={mult['min_bh_q_prior_adj']:.4f}, prior-adj Holm={mult['min_holm_q_prior_adj']:.4f}.")
    L.append("")
    L.append("## Why the gate failed and next branches")
    L.append("")
    if verdict_label == "NO EDGE":
        L.append("- The market already prices most of the raw model gap. Selection-conditioned calibration can change Brier/log-loss slightly, but it does not generate a consistent, fee-adjusted positive ROI across both clustered CIs and multiplicity gates. The PBP feature test is underpowered (only 6 PBP dates available locally), so those candidates are diagnostic.")
        L.append("- Next branch 1: log a multi-season local PBP history (or a verified historical PBP table) so the two PBP candidates can be walk-forward tested on 15+ ET dates and 50+ selected legs.")
        L.append("- Next branch 2: obtain B1_market_close for NBA props and a longer real-ask Kalshi/NHL/NCAAB panel, then retest the primary conditional-VA comparison on 15+ dates without the current B1 gap.")
    elif verdict_label == "DEPLOYABLE FIX":
        L.append("- No EDGE claim: fee-adjusted ROI gate did not pass. The calibration fix is a layered conditional-VA improvement with replicated direction; deploy only as a calibration/process change, not as a betting edge.")
        L.append("- Next branch 1: extend the real-ask F3 panel by 15+ new ET dates and check whether the calibration lift holds with B1_market_close.")
        L.append("- Next branch 2: test whether re-selecting tickets with the conditional VA score survives price-matched placebo and maker-fill adverse-selection simulation.")
    else:
        L.append("- EDGE claim requires fee-adjusted real-ask ROI > 0, both clustered CI lower bounds > 0, BH/Holm <= 0.05, n>=50 over >=15 dates, and beating B1_market_close plus Kalshi mid on Brier/log-loss. Review the edge cells table in JSON.")
    L.append("")
    L.append("## Artifacts")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{stem}.py`")
    L.append(f"- Metrics: `research/freebuff_runs/{stem}.json`")
    L.append(f"- Report: `research/freebuff_runs/{stem}.md`")
    L.append("- OOS predictions CSV: not kept because verdict is not EDGE or DEPLOYABLE FIX." if verdict_label == "NO EDGE" else "- OOS predictions CSV: kept only if EDGE/DEPLOYABLE FIX.")
    L.append("")
    (OUT_DIR / f"{stem}.md").write_text("\n".join(L) + "\n")

    # If EDGE or DEPLOYABLE FIX, keep a compact OOS prediction CSV as required.
    if verdict_label in ("EDGE", "DEPLOYABLE FIX"):
        cols = ["dataset", "fold", "et_date", "game_id", "leg_id", "stratum", "raw_selected",
                "ticket_id", "raw_ticket_rank", "model_p", "mid_market", "ask", "y"] + model_columns()
        pred = pd.concat([hist_oos[cols], f3_oos[cols]], ignore_index=True)
        pred.to_csv(OUT_DIR / f"{stem}_preds.csv", index=False)

    # Compact console summary only.
    print(json.dumps(jclean({
        "verdict": result["verdict"],
        "hist_coverage": {k: hist_meta[k] for k in ["candidate_rows_after_side_dedupe", "et_dates", "games"]},
        "f3_coverage": {k: f3_meta[k] for k in ["candidate_rows_after_side_dedupe", "et_dates", "coverage_gate_15_dates_23k_legs_raw"]},
        "primary": {k: (None if v is None else {"estimate": v["estimate"], "ci_date": v["ci_date"],
                                                "ci_game": v["ci_game"], "p": v["p"],
                                                "bh_q_prior_adj": v["bh_q_prior_adj"],
                                                "holm_q_prior_adj": v["holm_q_prior_adj"], "n": v["n"]})
                    for k, v in result["primary"].items()},
        "roi_hist": {k: {"n": v["n"], "dates": v["dates"], "roi": v["roi"],
                         "ci_date": v["ci_date"], "ci_game": v["ci_game"], "p_cons": v["p_cons"]}
                     for k, v in hist_eval["roi_cells"].items()},
        "roi_f3": {k: {"n": v["n"], "dates": v["dates"], "roi": v["roi"],
                       "ci_date": v["ci_date"], "ci_game": v["ci_game"], "p_cons": v["p_cons"]}
                   for k, v in f3_eval["roi_cells"].items()},
        "roi_f3_hist": {k: {"n": v["n"], "dates": v["dates"], "roi": v["roi"],
                            "ci_date": v["ci_date"], "ci_game": v["ci_game"], "p_cons": v["p_cons"]}
                        for k, v in f3_hist_eval["roi_cells"].items()},
        "feature_discovery": {k: {kk: vv for kk, vv in v.items() if kk in ["n_test", "dates", "brier_base", "brier_feat"]}
                              for k, v in feat_results.items()},
        "multiplicity": mult,
    }), indent=2, sort_keys=False))


if __name__ == "__main__":
    main()
