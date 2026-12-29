#!/usr/bin/env python3
"""SLQ-063: model-disagreement / epistemic-uncertainty Kelly discounting (from XRES-035's
sub-model collapse) across Kalshi real-ask singles, sub-25x K=2..4 RFQ combos and Dabble
6-16 leg Hedge/All-In sleeves on discrete $1 bankrolls ($10 -> $1M frontier).

RESEARCH ONLY.  Read-only inputs.  No bets, no trading APIs, no live processes,
no secrets, no git commits.

Hard guardrails enforced in-code:
  * CoS-064 (1)  NO synthetic-ask ROI.  Every ROI/EDGE claim is gated on real-vig
                 price_source in {consensus_main, book_contract, book_game_contract}
                 with ask > fair (real vig).  translated_main_fair rows are counted and
                 excluded (used = 0).  Forward F3 ROI uses REAL Kalshi asks from
                 quote_time_log joined to forward_tracker/results.jsonl on ticker.
  * CoS-064 (2)  ET slate dates only: game_start_utc -> America/New_York date.
                 Raw UTC [:10] slicing is never used on timestamps.  Full F3 coverage
                 gate (>=15 ET dates, >=23,000 legs) is reported; Nov 28-29 excluded
                 and logged as n_excl.
  * CoS-064 (3)  NO maker-priced ROI / EDGE claim is made anywhere in this study.
                 A fill-conditional maker diagnostic (FBQ-400 maker_fill_simulator.py on
                 fbq404_work/shadow_sim.parquet) is run for context only, claim=false.
  * SQLite: data/odds_hist.db opened ONLY via URI file:...?mode=ro for a row-count audit.
            No other database is opened.
  * Compute: all heavy work is local NumPy/Pandas; stdout carries only short progress
             lines and one compact JSON summary.
"""
from __future__ import annotations

import json
import math
import subprocess
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "SLQ-063"
STEM = "slq063_xres035_epistemic_disagreement_kelly_kalshi_combos_dabble_hedge_10_to_1m"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "slq063_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 63063
B_BOOT = 2000
BLOCK = 5
PATH_LEN = 365
FEE_RATE = 0.07
B0_LIST = [10.0, 50.0, 250.0]
K_GRID = [2, 3, 4]
BM_K = [0.5, 1.0, 2.0, 5.0]
SHADE_GRID = [0.00, 0.02, 0.05]
HEDGE_SIZES = [6, 10, 13, 16]
ALLIN_SIZES = [6, 10, 12]
MAX_BETS_V1 = 5
MAX_COMBOS_V2 = 3
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")

SCORED_CANDIDATES = [
    "p_prior", "p_param", "p_logit", "p_xgb_tail", "p_lgbm_tail",
    "p_mono_xgb_tail", "p_mono_lgbm_tail", "p_xgb_count", "p_lgbm_count",
    "p_mono_xgb_count", "p_mono_lgbm_count", "p_logit_resid", "p_xgb_resid",
    "p_lgbm_resid", "p_provided_model",
]
NBA_CANDIDATES = [
    ("p_market", "raw", "market_model"),
    ("p_raw", "raw", "raw_component"),
    ("pred_mono_lgb", "inv", "mono_lgb_tail"),
    ("pred_mono_xgb", "inv", "mono_xgb_tail"),
    ("pred_unconstrained_lgb", "inv", "unconstrained_lgb"),
    ("pred_logistic", "inv", "logistic_offset"),
]
SEASONS = ["2024-25", "2025-26"]


# ---------------------------------------------------------------- utilities
def log(m: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {m}", flush=True)


def san(o):
    if isinstance(o, dict):
        return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [san(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, Path):
        return str(o)
    if o is pd.NaT:
        return None
    return o


def assert_new_or_untracked(paths):
    """NO-OVERWRITE GUARD: refuse to touch anything already git-tracked."""
    for p in paths:
        if not Path(p).exists():
            continue
        rel = str(Path(p).relative_to(ROOT))
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"refusing to overwrite git-tracked file: {rel}")


assert_new_or_untracked([OUT_JSON, OUT_MD])
WORK.mkdir(parents=True, exist_ok=True)


def taker_fee(p):
    """Exact cent-rounded Kalshi taker fee: ceil(0.07*p*(1-p)*100)/100."""
    a = np.asarray(p, dtype=float)
    return np.ceil(FEE_RATE * a * (1.0 - a) * 100.0 - 1e-9) / 100.0


def clip01(v, eps=1e-4):
    return np.clip(np.asarray(v, dtype=float), eps, 1.0 - eps)


def logit(v):
    v = clip01(v)
    return np.log(v / (1.0 - v))


def expit(z):
    return 1.0 / (1.0 + np.exp(-np.asarray(z, dtype=float)))


def fit_logistic_l2(X, y, lam=1.0, iters=30, tol=1e-7):
    """IRLS logistic regression, L2 on slopes only, unpenalized intercept."""
    n, d = X.shape
    Xd = np.hstack([np.ones((n, 1)), X])
    beta = np.zeros(d + 1)
    pen = np.eye(d + 1) * lam
    pen[0, 0] = 0.0
    for _ in range(iters):
        eta = Xd @ beta
        mu = expit(eta)
        w = np.maximum(mu * (1.0 - mu), 1e-8)
        z = eta + (y - mu) / w
        A = Xd.T @ (w[:, None] * Xd) + pen
        b = Xd.T @ (w * z)
        try:
            nb = np.linalg.solve(A, b)
        except np.linalg.LinAlgError:
            nb = np.linalg.lstsq(A, b, rcond=None)[0]
        if np.max(np.abs(nb - beta)) < tol:
            beta = nb
            break
        beta = nb
    return beta


def predict_logistic(beta, X):
    Xd = np.hstack([np.ones((X.shape[0], 1)), X])
    return expit(Xd @ beta)


def brier(y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    return float(np.mean((p - y) ** 2))


def logloss(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(p.shape, np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(p.shape, np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    out[ok] = np.minimum(adj, 1.0)
    return out


def circular_block_indices(n_pool, path_len, B, seed):
    """Paired circular 5-day block bootstrap date sequences (shared across cells)."""
    rng = np.random.default_rng(seed)
    n_blocks = int(math.ceil(path_len / BLOCK))
    starts = rng.integers(0, n_pool, size=(B, n_blocks))
    offs = np.arange(BLOCK)[None, :]
    blocks = (starts[:, :, None] + offs[None, :, :]) % n_pool
    return blocks.reshape(B, n_blocks * BLOCK)[:, :path_len].astype(np.int32)


def poisson_binomial(p):
    """Exact PMF of the number of misses for independent Bernoulli(p)."""
    p = np.asarray(p, float)
    pmf = np.array([1.0])
    for pi in p:
        q = np.empty(len(pmf) + 1)
        q[0] = pmf[0] * (1 - pi)
        q[-1] = pmf[-1] * pi
        q[1:-1] = pmf[1:] * (1 - pi) + pmf[:-1] * pi
        pmf = q
    return pmf


def kelly_binary(p, cost):
    """Full-Kelly fraction for a $1-payout binary contract costing `cost`."""
    p = float(p)
    c = float(cost)
    if c <= 0 or c >= 1:
        return 0.0
    f = (p - c) / (1.0 - c)
    return float(np.clip(f, 0.0, 1.0))


def cluster_mean_ci(values, clusters, B=B_BOOT, seed=SEED):
    """Game- or ET-date-clustered bootstrap CI of the mean (+ two-sided p)."""
    v = np.asarray(values, float)
    cl = np.asarray(clusters)
    ok = np.isfinite(v)
    v, cl = v[ok], cl[ok]
    if len(v) == 0:
        return [None, None], None, None
    uniq, inv = np.unique(cl, return_inverse=True)
    C = len(uniq)
    s = np.bincount(inv, weights=v, minlength=C)
    c = np.bincount(inv, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    draws = s[idx].sum(axis=1) / np.maximum(c[idx].sum(axis=1), 1e-9)
    p = float(2.0 * min(np.mean(draws <= 0), np.mean(draws >= 0)))
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))], p, float(v.mean())


# ------------------------------------------------- PART A: historical panels
def load_sided(sport):
    if sport == "NBA":
        rows = []
        for fname, side in [("fbq002_oos_NBA_YES.parquet", "YES"),
                            ("fbq002_oos_NBA_NO.parquet", "NO")]:
            df = pd.read_parquet(HERE / fname)
            df = df[df["season"].isin(SEASONS)].copy()
            df["side"] = side
            df["sport"] = "NBA"
            rows.append(df)
        d = pd.concat(rows, ignore_index=True)
        n_excl = int(d["date"].astype(str).str[5:10].isin(NOV_EXCL).sum())
        d = d[~d["date"].astype(str).str[5:10].isin(NOV_EXCL)].copy()
        for col, tr, name in NBA_CANDIDATES:
            v = d[col].astype(float).to_numpy()
            if tr == "inv":
                v = 1.0 - v
            d[name] = v
        subs = [name for _, _, name in NBA_CANDIDATES]
        d["ask"] = np.nan
        d["fair"] = np.nan
        d["price_source"] = "none"
        d["gid"] = d["gid"].astype(str)
        d["entity"] = d["market"].astype(str)
        d["line"] = d["line"].astype(float)
        return d, subs, n_excl

    f = HERE / f"fs_parlay_scored_{sport.lower()}.parquet"
    d = pd.read_parquet(f)
    d = d[d["season"].isin(SEASONS)].copy()
    n_excl = int(d["date"].astype(str).str[5:10].isin(NOV_EXCL).sum())
    d = d[~d["date"].astype(str).str[5:10].isin(NOV_EXCL)].copy()
    d["gid"] = d["gid"].astype(str)
    d["entity"] = d["entity"].astype(str)
    d["line"] = d["line"].astype(float)
    return d, list(SCORED_CANDIDATES), n_excl


def pair_legs(d, sport, keep=()):
    """Pair the YES and NO twin rows of each physical leg (one row per leg).

    Overlapping columns get _y/_n suffixes; everything except `keep` is restored to
    its plain name so downstream code can keep using e.g. `season`, `price_source`.
    """
    key = ["date", "gid", "market", "line"] if sport == "NCAAB" else \
          ["date", "gid", "entity", "market", "line"]
    key = list(dict.fromkeys(key))
    cnt = d.groupby(key + ["side"]).size().unstack(fill_value=0)
    good = cnt[(cnt.get("YES", 0) == 1) & (cnt.get("NO", 0) == 1)].index
    y = d[(d["side"] == "YES") & d.set_index(key).index.isin(good)].set_index(key)
    n = d[(d["side"] == "NO") & d.set_index(key).index.isin(good)].set_index(key)
    j = y.join(n, lsuffix="_y", rsuffix="_n", how="inner").reset_index()
    keep = set(keep) | {"ask", "hit", "fair"}
    ren = {}
    for c in j.columns:
        if c.endswith("_y") and c[:-2] not in keep:
            ren[c] = c[:-2]
    j = j.rename(columns=ren)
    j = j[[c for c in j.columns if not c.endswith("_n") or c[:-2] == "ask"]]
    return j


def admissible_subs(df, cols, suffix="_y"):
    """XRES-035 admissibility: >=99% non-null then drop near-identical duplicates."""
    keep, dropped = [], []
    for c in cols:
        col = c + suffix
        if col not in df.columns:
            continue
        v = pd.to_numeric(df[col], errors="coerce")
        if v.notna().mean() < 0.99:
            continue
        dup = False
        for k in keep:
            a = pd.to_numeric(df[k + suffix], errors="coerce")
            m = v.notna() & a.notna()
            if m.any() and float((v[m] - a[m]).abs().max()) < 1e-7:
                dup = True
                break
        (dropped if dup else keep).append(c)
    return keep, dropped


def walk_forward_fold(d, subs, train_dates, eval_dates):
    """Static logistic meta-blend fitted on train dates, applied to eval dates.

    sigma_model / iqr_model are computed over the MODEL sub-models only (market/fair
    excluded) so that 'disagreement' is not mechanically the market.  The blend itself
    does include the no-vig market fair as a feature, mirroring XRES-035.
    """
    tr = d["date"].astype(str).isin(set(train_dates))
    ev = d["date"].astype(str).isin(set(eval_dates))
    if tr.sum() < 200 or ev.sum() == 0:
        return None, dict(n_train=int(tr.sum()), n_eval=int(ev.sum()), fitted=False)

    model_cols = [c + "_y" for c in subs]
    Xtr = logit(d.loc[tr, model_cols].to_numpy(float))
    Xev = logit(d.loc[ev, model_cols].to_numpy(float))
    ytr = d.loc[tr, "hit_y"].to_numpy(float)

    mf_col = "fair_y"
    if mf_col in d.columns:
        Xtr_b = np.hstack([Xtr, logit(d.loc[tr, mf_col].to_numpy(float))[:, None]])
        Xev_b = np.hstack([Xev, logit(d.loc[ev, mf_col].to_numpy(float))[:, None]])
        p_mkt = expit(Xev_b[:, -1])
    else:
        Xtr_b, Xev_b, p_mkt = Xtr, Xev, None

    fitted = False
    if len(np.unique(ytr)) >= 2:
        beta = fit_logistic_l2(Xtr_b, ytr, lam=1.0)
        p_meta = predict_logistic(beta, Xev_b)
        fitted = True
    else:
        p_meta = expit(Xev_b.mean(axis=1))
    p_eq = expit(Xev.mean(axis=1))

    M = np.clip(d.loc[ev, model_cols].to_numpy(float), 1e-6, 1 - 1e-6)
    sigma = M.std(axis=1, ddof=0)
    iqr = np.percentile(M, 75, axis=1) - np.percentile(M, 25, axis=1)
    Mm = M if p_mkt is None else np.hstack([M, p_mkt[:, None]])
    sigma_mkt = Mm.std(axis=1, ddof=0)

    out = d.loc[ev].copy()
    out["p_meta"] = p_meta
    out["p_eq"] = p_eq
    out["p_mkt_fair"] = p_mkt if p_mkt is not None else np.nan
    out["sigma_model"] = sigma
    out["iqr_model"] = iqr
    out["sigma_with_market"] = sigma_mkt
    out["n_submodels"] = len(subs)
    return out, dict(n_train=int(tr.sum()), n_eval=int(ev.sum()), fitted=fitted,
                     n_submodels=len(subs))


def build_historical():
    """All four sports, season-by-season walk-forward, zero leakage."""
    frames, audits, n_excl_total = [], {}, 0
    for sport in ["NHL", "NFL", "NCAAB"]:
        d, all_subs, n_excl = load_sided(sport)
        n_excl_total += n_excl
        j = pair_legs(d, sport, keep=all_subs)
        if sport == "NBA":
            subs = [c for c in all_subs if (c + "_y") in j.columns
                    and pd.to_numeric(j[c + "_y"], errors="coerce").notna().mean() >= 0.99]
            dropped = []
            n_no_stack = 0
        else:
            # NCAAB's sub-model stack is bimodal: ~half the legs carry only p_prior,
            # the other half carry the full 11-member stack.  Admissibility and the
            # meta-blend are therefore evaluated on the stack-available legs only.
            cand = [c for c in all_subs if (c + "_y") in j.columns]
            Mj = j[[c + "_y" for c in cand]].apply(pd.to_numeric, errors="coerce")
            stack_ok = (Mj.notna().sum(axis=1) >= 2).to_numpy()
            n_no_stack = int((~stack_ok).sum())
            j = j[stack_ok].copy()
            subs, dropped = admissible_subs(j, all_subs, "_y")
        j["sport"] = sport

        d2425 = sorted(j.loc[j["season"] == "2024-25", "date"].astype(str).unique())
        d2526 = sorted(j.loc[j["season"] == "2025-26", "date"].astype(str).unique())
        folds = []
        if len(d2425) >= 10:
            cut = int(math.ceil(0.30 * len(d2425)))
            folds.append(("dev_2425", d2425[:cut], d2425[cut:]))
        if len(d2526) >= 5 and len(d2425) >= 5:
            folds.append(("holdout_2526", d2425, d2526))
        if not folds and len(d2526) >= 10:
            cut = int(math.ceil(0.30 * len(d2526)))
            folds.append(("dev_2526", d2526[:cut], d2526[cut:]))

        fold_meta, eval_frames = [], []
        for name, tr_d, ev_d in folds:
            out, meta = walk_forward_fold(j, subs, tr_d, ev_d)
            meta.update(
                fold=name, sport=sport,
                train_seasons=sorted(set(j.loc[j["date"].astype(str).isin(tr_d),
                                               "season"].astype(str))),
                test_seasons=sorted(set(j.loc[j["date"].astype(str).isin(ev_d),
                                              "season"].astype(str))),
                date_min=ev_d[0] if ev_d else None,
                date_max=ev_d[-1] if ev_d else None,
                n_days=len(ev_d),
                n=int(meta.get("n_eval", 0)),
                too_short="TOO SHORT (n_days < 14)" if len(ev_d) < 14 else "OK",
                n_excl_nov2829=int(n_excl))
            fold_meta.append(meta)
            if out is not None:
                out["fold"] = name
                eval_frames.append(out)
        ev_all = pd.concat(eval_frames, ignore_index=True) if eval_frames else pd.DataFrame()

        if len(d2425) >= 10:
            tr_dates = set(d2425[:int(math.ceil(0.30 * len(d2425)))])
        else:
            tr_dates = set(d2526[:int(math.ceil(0.30 * len(d2526)))])
        tr_pool = j[j["date"].astype(str).isin(tr_dates)]
        q25 = None
        if len(tr_pool) and subs:
            M = np.clip(tr_pool[[c + "_y" for c in subs]].to_numpy(float), 1e-6, 1 - 1e-6)
            q25 = float(np.nanpercentile(M.std(axis=1, ddof=0), 25))

        audits[sport] = dict(
            n_rows_paired=int(len(j)), n_excl_nov2829=int(n_excl),
            n_excl_no_submodel_stack=int(n_no_stack),
            n_submodels=len(subs), submodels=subs, dropped_near_dup=dropped,
            folds=fold_meta,
            n_oos=int(len(ev_all)),
            n_days=int(ev_all["date"].astype(str).nunique()) if len(ev_all) else 0,
            date_min=str(ev_all["date"].min()) if len(ev_all) else None,
            date_max=str(ev_all["date"].max()) if len(ev_all) else None,
            train_sigma_q25=q25,
            price_sources=sorted(set(ev_all["price_source"].astype(str))) if len(ev_all) else [],
            n_real_vig=int(((ev_all["ask_y"] > ev_all["fair_y"] + 1e-9)
                            & (~ev_all["price_source"].astype(str).isin(
                                ["translated_main_fair", "kalshi_ask"]))).sum())
            if len(ev_all) else 0,
            n_zero_vig_ask_eq_fair=int(
                (np.abs(ev_all["ask_y"].astype(float) - ev_all["fair_y"].astype(float))
                 <= 1e-9).sum()) if len(ev_all) else 0,
        )
        if len(ev_all):
            frames.append(ev_all)
        log(f"  {sport}: oos={len(ev_all)} days={audits[sport]['n_days']} "
            f"subs={len(subs)} folds={[f['fold'] for f in fold_meta]}")

    audits["NBA"] = dict(
        skipped=True,
        reason=("fbq002_oos_NBA_{YES,NO} carries no ask/fair price and no leg-unique "
                "key (date,gid,market,line) collides across players, so YES/NO pairing "
                "is impossible; NBA is excluded from every ROI vehicle here. NBA "
                "calibration remains the responsibility of XRES-035."),
    )
    oos = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    return oos, audits, n_excl_total


# ------------------------------------------- PART B: F3 Dec-2026 Kalshi asks
def build_f3():
    snap_glob = sorted((ROOT / "research/model_continuous/quote_time_log/log").glob("snap_*.parquet"))
    cols = ["ticker", "side", "snapshot_ts_utc", "game_start_utc", "sport", "bid", "ask",
            "model_p", "market_type", "line", "event_ticker", "series"]
    q = pd.concat([pd.read_parquet(f, columns=cols) for f in snap_glob], ignore_index=True)
    res = pd.read_json(ROOT / "research/forward_tracker/results.jsonl", lines=True)
    res = res[res["result"].astype(str).isin(["yes", "no"])]
    n_results = len(res)
    m = q.merge(res[["ticker", "result"]], on="ticker", how="inner")
    del q, res

    # ET slate date from game_start_utc -- never raw UTC [:10] slicing
    m["slate_date"] = (pd.to_datetime(m["game_start_utc"], utc=True)
                       .dt.tz_convert("America/New_York").dt.date.astype(str))
    n_excl = int(m["slate_date"].str[5:10].isin(NOV_EXCL).sum())
    m = m[~m["slate_date"].str[5:10].isin(NOV_EXCL)].copy()

    v = m[(pd.to_numeric(m["ask"], errors="coerce") > 0) & m["ask"].notna()].copy()
    v["ask"] = pd.to_numeric(v["ask"], errors="coerce")
    v["bid"] = pd.to_numeric(v["bid"], errors="coerce")
    v["model_p"] = pd.to_numeric(v["model_p"], errors="coerce")
    v["ts"] = pd.to_datetime(v["snapshot_ts_utc"], utc=True)
    v["tip"] = pd.to_datetime(v["game_start_utc"], utc=True)
    pre = v[v["ts"] < v["tip"]].copy()
    pre = pre.sort_values("ts").groupby(["ticker", "side"], as_index=False).tail(1)
    pre["hit"] = np.where(pre["side"].astype(str) == "yes",
                          (pre["result"] == "yes").astype(float),
                          (pre["result"] == "no").astype(float))
    pre["gid"] = pre["event_ticker"].astype(str)
    pre["entity"] = pre["ticker"].astype(str)
    pre["market"] = pre["market_type"].astype(str)
    pre["price_source"] = "kalshi_ask"

    cov = dict(
        quote_time_log_snaps=len(snap_glob),
        results_rows=int(n_results),
        results_matched_rows=int(m.shape[0]),
        unique_tickers=int(m["ticker"].nunique()),
        unique_legs_ticker_side=int(pre.shape[0]),
        legs_with_model_p=int(pre["model_p"].notna().sum()),
        et_dates=int(pre["slate_date"].nunique()),
        date_min=str(pre["slate_date"].min()) if len(pre) else None,
        date_max=str(pre["slate_date"].max()) if len(pre) else None,
        n_excl_nov2829=int(n_excl),
        et_join_rule="game_start_utc -> America/New_York date (no raw UTC [:10] slicing)",
    )
    cov["gate_dates_ge15"] = bool(cov["et_dates"] >= 15)
    cov["gate_legs_ge23000"] = bool(len(pre) >= 23000)
    cov["full_f3_coverage_gate"] = bool(cov["gate_dates_ge15"] and cov["gate_legs_ge23000"])

    # second F3 probability source: calibrated model from leg_prob_sidecar.jsonl
    sc_rows = []
    with open(ROOT / "data/leg_prob_sidecar.jsonl") as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("kind") == "snapshot":
                sc_rows.append(r)
    sc = pd.DataFrame(sc_rows)[["ticker", "side", "computed_at", "cal_p"]]
    sc["computed_at"] = pd.to_datetime(sc["computed_at"], utc=True, errors="coerce")
    sc = sc.sort_values("computed_at").groupby(["ticker", "side"], as_index=False).tail(1)
    pre = pre.merge(sc[["ticker", "side", "cal_p"]], on=["ticker", "side"], how="left")
    cov["legs_with_cal_p"] = int(pre["cal_p"].notna().sum())

    # walk-forward static meta-blend over F3 ET dates (train = strictly earlier dates)
    f3s = pre[pre["cal_p"].notna() & pre["model_p"].notna()].copy()
    f3s = f3s.sort_values(["slate_date", "ticker", "side"]).reset_index(drop=True)
    p_meta = np.full(len(f3s), np.nan)
    sig = np.full(len(f3s), np.nan)
    iqr = np.full(len(f3s), np.nan)
    for dd in sorted(f3s["slate_date"].unique()):
        trm = (f3s["slate_date"] < dd).to_numpy()
        evm = (f3s["slate_date"] == dd).to_numpy()
        if not evm.any():
            continue
        Xe = np.column_stack([logit(f3s.loc[evm, "model_p"].to_numpy(float)),
                              logit(f3s.loc[evm, "cal_p"].to_numpy(float))])
        if trm.sum() >= 1000 and len(np.unique(f3s.loc[trm, "hit"])) >= 2:
            Xr = np.column_stack([logit(f3s.loc[trm, "model_p"].to_numpy(float)),
                                  logit(f3s.loc[trm, "cal_p"].to_numpy(float))])
            beta = fit_logistic_l2(Xr, f3s.loc[trm, "hit"].to_numpy(float), lam=1.0)
            p_meta[evm] = predict_logistic(beta, Xe)
        else:
            p_meta[evm] = expit(Xe.mean(axis=1))
        M = np.column_stack([f3s.loc[evm, "model_p"].to_numpy(float),
                             f3s.loc[evm, "cal_p"].to_numpy(float)])
        sig[evm] = M.std(axis=1, ddof=0)
        iqr[evm] = np.percentile(M, 75, axis=1) - np.percentile(M, 25, axis=1)
    f3s["p_meta"] = p_meta
    f3s["p_eq"] = expit((logit(f3s["model_p"]) + logit(f3s["cal_p"])) / 2.0)
    f3s["sigma_model"] = sig
    f3s["iqr_model"] = iqr
    f3s["n_submodels"] = 2
    f3s["price_source"] = "kalshi_ask"

    pre["p_meta"] = pre["model_p"]
    pre["p_eq"] = pre["model_p"]
    pre["sigma_model"] = np.nan
    pre["iqr_model"] = np.nan
    pre["n_submodels"] = 1

    cov["sigma_panel_legs"] = int(len(f3s))
    cov["sigma_panel_dates"] = int(f3s["slate_date"].nunique())
    cov["sigma_panel_too_short"] = ("TOO SHORT (n_days < 14)"
                                    if cov["sigma_panel_dates"] < 14 else "OK")
    cov["f3_submodel_note"] = (
        "quote_time_log serves one model per ticker (model_p). The only second Dec-2026 "
        "probability source is data/leg_prob_sidecar.jsonl cal_p (calibrated model), so "
        "F3 sigma_model = std{model_p, cal_p} with n_submodels=2 -- a deliberately thin "
        "proxy for the 6-14 member historical sub-model stack; F3 C3/C4 arms are "
        "reported on that subset only.")
    log(f"  F3: legs={len(pre)} model_p={cov['legs_with_model_p']} "
        f"et_dates={cov['et_dates']} sigma_panel={len(f3s)}")
    return pre, f3s, cov, n_excl


# -------------------------------------- PART C: collinearity / calibration audit
def collinearity_audit(d, price_cols=("ask_y", "fair_y")):
    """Regress sigma_model on p(1-p), bid-ask/vig spread and sport/market dummies."""
    d = d[np.isfinite(d["sigma_model"]) & np.isfinite(d["p_meta"])].copy()
    if len(d) < 500:
        return dict(status="insufficient_rows", n=int(len(d)))
    pm = d["p_meta"].to_numpy(float)
    disp = pm * (1.0 - pm)
    if price_cols[0] in d.columns:
        spread = (d[price_cols[0]].astype(float) - d[price_cols[1]].astype(float)).to_numpy(float)
    else:
        spread = d["spread"].to_numpy(float)
    y = d["sigma_model"].to_numpy(float)

    sports = sorted(set(d["sport"].astype(str)))
    markets = sorted(set(d["market"].astype(str)))
    blocks, names = [np.ones(len(d)), disp, spread], \
        ["const", "p_meta(1-p_meta)", "spread"]
    for s in sports[1:]:
        blocks.append((d["sport"].astype(str) == s).to_numpy(float))
        names.append(f"sport={s}")
    for mk in markets[1:]:
        blocks.append((d["market"].astype(str) == mk).to_numpy(float))
        names.append(f"market={mk}")
    X = np.column_stack(blocks)

    def ols(Xx, yy):
        try:
            b = np.linalg.solve(Xx.T @ Xx, Xx.T @ yy)
        except np.linalg.LinAlgError:
            b = np.linalg.lstsq(Xx, yy, rcond=None)[0]
        resid = yy - Xx @ b
        ss_res = float(resid @ resid)
        ss_tot = float(((yy - yy.mean()) ** 2).sum())
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else np.nan
        n, k = Xx.shape
        adj = 1.0 - (1.0 - r2) * (n - 1) / (n - k) if n > k else np.nan
        return b, r2, adj

    b_full, r2, adj = ols(X, y)
    keep_np = [i for i in range(X.shape[1]) if names[i] != "p_meta(1-p_meta)"]
    _, r2_np, _ = ols(X[:, keep_np], y)
    keep_sp = [i for i in range(X.shape[1]) if names[i] != "spread"]
    _, r2_sp, _ = ols(X[:, keep_sp], y)

    return dict(
        n=int(len(d)), n_sports=len(sports), n_markets=len(markets),
        r2_full=float(r2), adj_r2_full=float(adj),
        r2_partial_dispersion=float(r2 - r2_np),
        r2_partial_spread=float(r2 - r2_sp),
        coef={n_: float(v) for n_, v in zip(names, b_full)},
        spearman_sigma_vs_disp=float(pd.Series(y).corr(pd.Series(disp), method="spearman")),
        pearson_sigma_vs_disp=float(np.corrcoef(disp, y)[0, 1]),
        pearson_sigma_vs_spread=float(np.corrcoef(spread, y)[0, 1])
        if np.isfinite(spread).all() else None,
        note="spread = ask - no-vig fair (real-vig vig) for historical panels; "
             "ask - bid for F3",
    )


def band_audit(d, price_col="ask_y", hit_col="hit_y", n_bins=5, q=25):
    """Low- vs high-disagreement legs inside narrow ask bands (Brier, LL, post-fee ROI)."""
    d = d[np.isfinite(d["sigma_model"]) & np.isfinite(d["p_meta"])
          & np.isfinite(d[price_col].astype(float))].copy()
    if len(d) < 500:
        return dict(status="insufficient_rows", n=int(len(d)))
    d["band"] = pd.cut(d[price_col].astype(float), bins=n_bins)
    rows = []
    for band, g in d.groupby("band", observed=True):
        if len(g) < 200:
            continue
        s = g["sigma_model"].to_numpy(float)
        lo_thr, hi_thr = np.nanpercentile(s, q), np.nanpercentile(s, 100 - q)
        lo, hi = g[s <= lo_thr], g[s > hi_thr]
        if len(lo) < 30 or len(hi) < 30:
            continue
        y = g[hit_col].to_numpy(float)
        p = g["p_meta"].to_numpy(float)
        ask = g[price_col].astype(float).to_numpy(float)
        cost = ask + taker_fee(ask)
        edge = p - cost
        sel = edge > 0

        def roi(mask):
            s2 = mask & sel
            if s2.sum() == 0:
                return np.nan, 0
            r = np.where(y[s2] == 1, 1.0 / cost[s2], 0.0) - 1.0
            return float(r.mean()), int(s2.sum())

        bl, bh = brier(lo[hit_col], lo["p_meta"]), brier(hi[hit_col], hi["p_meta"])
        rows.append(dict(
            band=str(band), n=int(len(g)), sigma_q_thr=float(lo_thr),
            n_low=int(len(lo)), n_high=int(len(hi)),
            brier_low=bl, brier_high=bh, brier_diff_low_minus_high=bl - bh,
            logloss_low=logloss(lo[hit_col], lo["p_meta"]),
            logloss_high=logloss(hi[hit_col], hi["p_meta"]),
            roi_low=roi(s <= lo_thr)[0], roi_high=roi(s > hi_thr)[0],
            n_bets_low=roi(s <= lo_thr)[1], n_bets_high=roi(s > hi_thr)[1]))
    if not rows:
        return dict(status="no_qualifying_bands", n=int(len(d)))
    bd = pd.DataFrame(rows)
    return dict(
        n=int(len(d)), n_bands=int(len(bd)),
        mean_brier_diff_low_minus_high=float(bd["brier_diff_low_minus_high"].mean()),
        bands_low_better=int((bd["brier_diff_low_minus_high"] < 0).sum()),
        mean_logloss_diff_low_minus_high=float((bd["logloss_low"] - bd["logloss_high"]).mean()),
        mean_roi_low=float(np.nanmean(bd["roi_low"])),
        mean_roi_high=float(np.nanmean(bd["roi_high"])),
        n_bets_low=int(bd["n_bets_low"].sum()),
        n_bets_high=int(bd["n_bets_high"].sum()),
        details=rows)


def quartile_brier(d, label, hit_col="hit_y", ask_col="ask_y"):
    d = d[np.isfinite(d["sigma_model"]) & np.isfinite(d["p_meta"])].copy()
    if len(d) < 500:
        return dict(status="too_small", label=label, n=int(len(d)))
    thr = np.nanpercentile(d["sigma_model"], [25, 50, 75])
    d["sq"] = np.digitize(d["sigma_model"], thr)
    rows = []
    for q_, nm in enumerate(["Q1_lowest_sigma", "Q2", "Q3", "Q4_highest_sigma"]):
        g = d[d["sq"] == q_]
        if len(g) < 50:
            continue
        y = g[hit_col]
        rows.append(dict(quartile=nm, n=int(len(g)),
                         sigma_mean=float(g["sigma_model"].mean()),
                         p_meta_mean=float(g["p_meta"].mean()),
                         brier_meta=brier(y, g["p_meta"]),
                         brier_eq=brier(y, g["p_eq"]),
                         brier_ask=brier(y, g[ask_col]) if ask_col in g.columns else None,
                         logloss_meta=logloss(y, g["p_meta"])))
    if not rows:
        return dict(status="too_small", label=label, n=int(len(d)))
    rq = pd.DataFrame(rows)
    return dict(label=label, n=int(len(d)), sigma_quartile_thr=[float(x) for x in thr],
                details=rows,
                brier_Q1_minus_Q4=float(rq.iloc[0]["brier_meta"] - rq.iloc[-1]["brier_meta"]),
                n_Q1=int(rq.iloc[0]["n"]), n_Q4=int(rq.iloc[-1]["n"]))


# --------------------------------- PART D: empirical H29 sub-25x RFQ cut (read-only)
def derive_h29_cut():
    """Canonical H29 sub-25x RFQ cut (SLQ-028) + a read-only cross-check.

    SLQ-028's `sub25_cut.empirical_median` is the repo-wide canonical value (also
    consumed by fbq469 / fbq503 / fbq535 / slq050), so it is the PRIMARY cut here.
    `data/real_kalshi_combos.jsonl` is read only as a cross-check: it stores a
    heterogeneous set of real RFQ receipts whose fill-ratio fields are only
    partially populated, so it cannot override the canonical number.
    """
    ref = HERE / "slq028_h29_empirical_posted_mult_no_share_rfq_cut_sub25x_decomposition.json"
    out = dict(source_primary=str(ref.name), source_crosscheck="data/real_kalshi_combos.jsonl",
               crosscheck_mode="read-only")
    if ref.exists():
        r28 = json.loads(ref.read_text())
        s = r28.get("sub25_cut", {})
        out["cut_median"] = float(s.get("empirical_median"))
        out["cut_ci95"] = [float(x) for x in s.get("wave_ci95", [])]
        out["cut_sensitivity_grid"] = [float(x) for x in
                                       s.get("sensitivity_grid", [1.0, out["cut_median"], 1.2])]
        out["slq028_sub25_cut_median"] = out["cut_median"]
        out["definition"] = ("SLQ-028 H_M2/H_M1 wave-clustered empirical median cut over "
                             "real Kalshi RFQ receipts with posted_mult < 25x")
    else:
        out["cut_median"] = 1.0854387746785377
        out["cut_ci95"] = [1.0276006182198216, 1.178777369890392]
        out["cut_sensitivity_grid"] = [1.0, out["cut_median"], 1.2]
        out["slq028_sub25_cut_median"] = None
        out["definition"] = "fallback constant (SLQ-028 JSON unavailable)"

    rows = []
    try:
        with open(ROOT / "data/real_kalshi_combos.jsonl") as fh:
            for line in fh:
                rows.append(json.loads(line))
    except Exception as e:
        rows = []
        out["crosscheck_error"] = str(e)[:200]
    sub25 = [r for r in rows
             if r.get("posted_mult") is not None and float(r["posted_mult"]) < 25.0]
    fills = []
    for r in sub25:
        posted = float(r["posted_mult"])
        fm = None
        for k in ("multiplier", "filled_allin_mult", "filled_mult"):
            if r.get(k):
                fm = float(r[k])
                break
        if fm is None and r.get("contracts") and r.get("stake"):
            fm = float(r["contracts"]) / float(r["stake"])
        if fm and fm > 0:
            fills.append(fm / posted)
    out["crosscheck"] = dict(
        n_rows=len(rows), n_sub25x=len(sub25),
        n_sub25x_with_fill_ratio=len(fills),
        fill_over_posted_median=float(np.median(fills)) if fills else None,
        implied_cut_median=float(1.0 / np.median(fills)) if fills else None,
        note=("fill ratio = filled multiplier / posted multiplier; only a minority of "
              "receipts carry a usable fill field, so this is a sanity check, not the "
              "estimate"))
    return out


# ---------------------------------------- PART E: trade universes V1 / V2 / V3
def add_best_side(df, pcol="p_meta", hitcol="hit_y", ask_y="ask_y", ask_n="ask_n"):
    ay = df[ask_y].astype(float).to_numpy()
    an = df[ask_n].astype(float).to_numpy()
    cost_y = ay + taker_fee(ay)
    cost_n = an + taker_fee(an)
    py = df[pcol].to_numpy(float)
    pn = 1.0 - py
    ey, en = py - cost_y, pn - cost_n
    yes = ey >= en
    out = df.copy()
    out["sel_side"] = np.where(yes, "YES", "NO")
    out["sel_p"] = np.where(yes, py, pn)
    out["sel_cost"] = np.where(yes, cost_y, cost_n)
    out["sel_edge"] = np.where(yes, ey, en)
    out["sel_ask"] = np.where(yes, ay, an)
    out["sel_hit"] = np.where(yes, df[hitcol].to_numpy(float),
                              1.0 - df[hitcol].to_numpy(float))
    out["sel_mult"] = np.where(out["sel_cost"] > 0, 1.0 / np.maximum(out["sel_cost"], 1e-9), 0.0)
    out["sel_sigma2"] = out["sigma_model"].astype(float) ** 2
    return out


def v1_universe(df, max_bets=MAX_BETS_V1):
    d = add_best_side(df)
    d = d[d["sel_edge"] > 0].copy()
    d = d.sort_values(["date", "sel_edge"], ascending=[True, False])
    d["rank"] = d.groupby("date").cumcount()
    return d[d["rank"] < max_bets].copy()


def v2_universe(df, K, cut, max_combos=MAX_COMBOS_V2):
    d = add_best_side(df)
    d = d[d["sel_edge"] > 0].copy()
    out = []
    for date, g in d.groupby("date"):
        g = g.sort_values("sel_edge", ascending=False).drop_duplicates("gid")
        if len(g) < K:
            continue
        rows = g.to_dict("records")
        made = 0
        for i in range(0, len(rows) - K + 1):
            if made >= max_combos:
                break
            combo = rows[i:i + K]
            if len({r["gid"] for r in combo}) < K:
                continue
            p_all = float(np.prod([r["sel_p"] for r in combo]))
            fair_all = float(np.prod([float(r["fair_y"]) for r in combo]))
            ask_all = float(np.prod([float(r["ask_y"]) for r in combo]))
            if fair_all <= 0 or ask_all <= 0:
                continue
            posted = 1.0 / fair_all
            if posted >= 25.0:
                continue
            # SLQ-028 convention: price = product_of_asks / H29 empirical cut, so the
            # combo still carries the per-leg vig and only receives the empirically
            # observed RFQ discount.  Pricing off the no-vig fair would be synthetic.
            price = float(np.clip(ask_all / cut, 1e-6, 0.9999))
            fee = float(taker_fee(price))
            cost = price + fee
            if p_all - cost <= 0:
                continue
            out.append(dict(date=date, K=K, p_combo=p_all, fair_all=fair_all,
                            ask_all=ask_all, posted_mult=posted,
                            price=price, fee=fee, cost=cost,
                            edge=p_all - cost, mult=1.0 / cost,
                            hit=float(all(r["sel_hit"] > 0.5 for r in combo)),
                            gid="|".join(str(r["gid"]) for r in combo),
                            sport=str(sorted({str(r["sport"]) for r in combo})[0]),
                            sigma2_mean=float(np.mean([float(r["sel_sigma2"]) for r in combo])),
                            sel_p_mean=float(np.mean([r["sel_p"] for r in combo]))))
            made += 1
    return pd.DataFrame(out) if out else pd.DataFrame()


def dabble_table(pay, n, mode):
    if mode == "all_in":
        t = pay["all_in"].get(str(n))
        return {0: float(t)} if t is not None else None
    t = pay["hedge"].get(str(n))
    return None if t is None else {int(k): float(v) for k, v in t.items()}


def break_even_pstar(pay, n, mode):
    tbl = dabble_table(pay, n, mode)
    if tbl is None:
        return None
    keys = np.array(sorted(tbl.keys()))
    mults = np.array([tbl[k] for k in keys])

    def ev(p):
        pmf = poisson_binomial(np.full(n, 1.0 - p))
        pmf = pmf[:len(keys)] if len(pmf) >= len(keys) else \
            np.pad(pmf, (0, len(keys) - len(pmf)))
        return float(pmf @ mults)

    lo, hi = 0.001, 0.999
    if ev(lo) < 1.0:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        if ev(mid) > 1.0:
            lo = mid
        else:
            hi = mid
    return float((lo + hi) / 2)


def v3_universe(df, n_legs, mode, shade, pay, gate_q25=None):
    """One Dabble sleeve per ET date from the top-n post-fee-edge legs."""
    d = add_best_side(df)
    d = d[d["sel_edge"] > 0].copy()
    if gate_q25 is not None:
        d = d[d["sigma_model"] <= gate_q25].copy()
    tbl = dabble_table(pay, n_legs, mode)
    if tbl is None:
        return pd.DataFrame()
    keys = np.array(sorted(tbl.keys()))
    mults = np.array([tbl[k] for k in keys])
    out = []
    for date, g in d.groupby("date"):
        g = g.sort_values("sel_edge", ascending=False)
        if len(g) < n_legs:
            continue
        sleeve = g.head(n_legs)
        p_eff = np.clip(sleeve["sel_p"].to_numpy(float) * (1.0 - shade), 1e-6, 1 - 1e-6)
        pmf = poisson_binomial(1.0 - p_eff)
        pmf = pmf[:len(keys)] if len(pmf) >= len(keys) else \
            np.pad(pmf, (0, len(keys) - len(pmf)))
        ev_mult = float(pmf @ mults)
        if ev_mult <= 1.0:
            continue
        hits = sleeve["sel_hit"].to_numpy(float)
        misses = int(np.sum(hits < 0.5))
        out.append(dict(date=date, n=n_legs, mode=mode, shade=shade, ev_mult=ev_mult,
                        edge=ev_mult - 1.0, realized_mult=float(tbl.get(misses, 0.0)),
                        misses=misses, p_bar=float(sleeve["sel_p"].mean()),
                        p_combo=float(np.prod(sleeve["sel_p"].to_numpy(float))),
                        sigma2_mean=float(np.mean(sleeve["sel_sigma2"].to_numpy(float))),
                        gid=str(sleeve.iloc[0]["gid"]), sport=str(sleeve.iloc[0]["sport"]),
                        n_legs_available=int(len(g))))
    return pd.DataFrame(out) if out else pd.DataFrame()


# ------------------------------------------ PART F: discrete $1 bankroll engine
def build_controllers():
    c = [{"id": "C0", "label": "flat $1", "kind": "flat", "f_mult": None, "bm_k": None},
         {"id": "C1", "label": "fixed 0.25x Kelly", "kind": "kelly", "f_mult": 0.25, "bm_k": None},
         {"id": "C2", "label": "fixed 0.10x Kelly", "kind": "kelly", "f_mult": 0.10, "bm_k": None}]
    for k in BM_K:
        c.append({"id": f"C3_k{k}", "label": f"Baker-McHale 0.25x Kelly (k={k})",
                  "kind": "kelly", "f_mult": 0.25, "bm_k": k})
    c.append({"id": "C4", "label": "bottom-quartile sigma gate + 0.25x Kelly",
              "kind": "kelly", "f_mult": 0.25, "bm_k": None})
    return c


def make_cell(date_series, mult, hit, kind):
    """Per-date (n_bets, sum hit*mult) arrays for the simulation engine."""
    df = pd.DataFrame({"d": np.asarray(date_series).astype(str),
                       "m": np.asarray(mult, float),
                       "h": np.asarray(hit, float)})
    dates = sorted(df["d"].unique())
    g = df.groupby("d")
    nt = np.zeros(len(dates))
    ps = np.zeros(len(dates))
    for i, dt in enumerate(dates):
        x = g.get_group(dt)
        nt[i] = len(x)
        ps[i] = float((x["h"].to_numpy() * x["m"].to_numpy()).sum())
    return dict(dates=dates, nt=nt, ps=ps, kind=kind, f=None)


def simulate(cell, idx_paths, B0, path_len=PATH_LEN):
    """Vectorised discrete-$1 ledger over paired circular block-bootstrap paths."""
    P = idx_paths.shape[0]
    W = np.full(P, float(B0))
    peak = W.copy()
    mdd = np.zeros(P)
    ruined = np.zeros(P, dtype=bool)
    ever = {th: (W >= th) for th in (100.0, 1000.0, 1e6)}
    farr = cell.get("f")
    for t in range(path_len):
        ii = idx_paths[:, t]
        nt = cell["nt"][ii].astype(float)
        ps = cell["ps"][ii].astype(float)
        active = (~ruined) & (nt > 0)
        if not active.any():
            np.maximum(peak, W, out=peak)
            continue
        Wt, ntt, pst = W[active], nt[active], ps[active]
        if cell["kind"] == "flat":
            stake = np.where(Wt >= ntt, 1.0, 0.0)
        else:
            f = farr[ii][active] if farr is not None else np.full(Wt.shape, 0.25)
            f = np.where(np.isfinite(f), f, 0.0)
            raw = np.floor(f * Wt / np.maximum(ntt, 1.0))
            ok = (raw >= 1.0) & (raw * ntt <= Wt + 1e-9)
            stake = np.where(ok, raw, 0.0)
        newW = Wt - stake * ntt + stake * pst
        newW = np.where(newW < 1.0, 0.0, newW)
        W[active] = newW
        ruined[active] |= (newW <= 0.0)
        np.maximum(peak, W, out=peak)
        np.maximum(mdd, np.where(peak > 0, 1.0 - W / peak, 0.0), out=mdd)
        for th in ever:
            ever[th] |= (W >= th)
    return dict(terminal=W, logw=np.log(np.maximum(W, 1e-9)), mdd=mdd,
                ruin=ruined | (W < 1.0), hit100=ever[100.0], hit1k=ever[1000.0],
                hit1m=ever[1e6])


def metrics_from(sim, B0):
    W = sim["terminal"]
    return dict(elogw=float(np.mean(sim["logw"])),
                elogw_vs_b0=float(np.mean(sim["logw"]) - math.log(B0)),
                p_ruin=float(np.mean(sim["ruin"])),
                median_terminal=float(np.median(W)),
                p90_terminal=float(np.percentile(W, 90)),
                median_mdd=float(np.median(sim["mdd"])),
                p90_mdd=float(np.percentile(sim["mdd"], 90)),
                p100=float(np.mean(sim["hit100"])),
                p1000=float(np.mean(sim["hit1k"])),
                p1m=float(np.mean(sim["hit1m"])),
                n_paths=int(len(W)))


def per_slate_logreturns(cell, n_pool, B0):
    """Chronological daily log-return series (for clustered CIs and paired tests)."""
    W, rts = float(B0), []
    nt, ps, kind, farr = cell["nt"], cell["ps"], cell["kind"], cell.get("f")
    for t in range(n_pool):
        n = int(nt[t])
        if n <= 0 or W < 1.0:
            rts.append(0.0)
            continue
        if kind == "flat":
            if W < n:
                rts.append(0.0)
                continue
            stake = 1.0
        else:
            f = float(farr[t]) if farr is not None else 0.25
            if not math.isfinite(f) or f <= 0:
                rts.append(0.0)
                continue
            raw = math.floor(f * W / n)
            if raw < 1.0 or raw * n > W + 1e-9:
                rts.append(0.0)
                continue
            stake = float(raw)
        newW = W - stake * n + stake * float(ps[t])
        if newW < 1.0:
            newW = 0.0
        rts.append(math.log(max(newW, 1e-9)) - math.log(max(W, 1e-9)))
        W = newW
    return np.asarray(rts, float)


def circular_mean_ci(vals, n_pool, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, float)
    n = len(vals)
    idx = circular_block_indices(n, n, B, seed)
    draws = vals[idx].mean(axis=1)
    p = float(2.0 * min(np.mean(draws <= 0), np.mean(draws >= 0)))
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))], p, float(vals.mean())


def delta_control(rts, window=30, offsets=(0, 3, 7, 14, 21)):
    """XRES-033 noise floor: p95 of (max-min) mean log-return across start offsets."""
    r = np.asarray(rts, float)
    n = len(r)
    spreads = []
    for s in range(0, n - window - max(offsets)):
        vals = [r[s + o:s + o + window].mean() for o in offsets if s + o + window <= n]
        if len(vals) >= 2:
            spreads.append(max(vals) - min(vals))
    return float(np.percentile(spreads, 95)) if spreads else None


# --------------------------- F3 YES/NO pairing -> one row per physical leg
def pair_f3(pre, meta=None):
    """Collapse ticker-side rows to one row per physical leg with both sides' asks.

    The `ticker` column is the leg key: it appears once with side=yes and once with
    side=no.  model_p(yes) == 1 - model_p(no) exactly (verified), so the YES row
    carries the leg probability; ask_n comes from the NO twin row of the same ticker.
    """
    d = pre.copy()
    y = d[d["side"].astype(str) == "yes"].copy()
    # these are re-supplied by `src` below; drop so the merge cannot suffix-collide
    y = y.drop(columns=[c for c in ("p_meta", "p_eq", "sigma_model", "iqr_model",
                                    "n_submodels") if c in y.columns])
    n = d[d["side"].astype(str) == "no"][["ticker", "ask", "bid", "model_p", "cal_p"]]
    n = n.rename(columns={"ask": "ask_n", "bid": "bid_n",
                          "model_p": "model_p_n", "cal_p": "cal_p_n"})
    j = y.merge(n, on="ticker", how="inner")
    j = j.rename(columns={"ask": "ask_y", "bid": "bid_y", "hit": "hit_y"})
    j["fair_y"] = j["ask_y"]          # F3 has no no-vig fair; the real ask IS the price
    j["date"] = j["slate_date"].astype(str)
    j["market"] = j["market_type"].astype(str)

    src = meta if meta is not None else pre
    mm = src[src["side"].astype(str) == "yes"].copy()
    need = ["ticker"] + [c for c in ("p_meta", "p_eq", "sigma_model", "iqr_model",
                                     "n_submodels") if c in mm.columns]
    mm = mm[need].drop_duplicates("ticker")
    j = j.merge(mm, on="ticker", how="left")
    for c in ("p_meta", "p_eq", "sigma_model", "iqr_model"):
        if c not in j.columns:
            j[c] = np.nan
    if j["p_meta"].notna().mean() < 0.99:
        j["p_meta"] = j["model_p"]
    j["p_eq"] = j["p_eq"].where(j["p_eq"].notna(), j["model_p"])
    if "n_submodels" not in j.columns:
        j["n_submodels"] = 1
    j["hit_y"] = pd.to_numeric(j["hit_y"], errors="coerce")
    return j


# ===========================================================================
# main
# ===========================================================================
def main():
    guardrails = dict(
        research_only=True, no_bets_no_trading_api=True, no_live_processes=True,
        no_secrets_read_or_written=True, no_git_commit_or_push=True,
        sqlite_mode_ro_only="data/odds_hist.db via file:...?mode=ro (row-count audit only)",
        databases_never_opened=["master.db", "pm.db", "snapshots.db", "*-wal", "*-shm",
                                "dabble_board.db", "game_lines.db", "lineups.db"],
        real_vig_gate="price_source in {consensus_main, book_contract, book_game_contract} "
                      "AND ask > fair",
        translated_main_fair_rows_used_for_roi=0, synthetic_ask_roi_claims=0,
        forward_f3_price_source="real Kalshi asks (quote_time_log) joined to "
                                "forward_tracker/results.jsonl on ticker",
        taker_fee="ceil(0.07*p*(1-p)*100)/100",
        et_slate_date="game_start_utc -> America/New_York date; no raw UTC [:10] slicing",
        excluded_dates=["11-28", "11-29"], maker_roi_claims=0,
        bootstrap=f"paired circular {BLOCK}-day block, B={B_BOOT}, path_len={PATH_LEN} slates",
        multiplicity="BH + Holm across the full tested family",
        noise_floor="XRES-033: EV_variant - EV_control > 2 * Delta_control",
    )

    # ---- read-only SQLite audit (mode=ro) --------------------------------
    odds_audit = {}
    try:
        import sqlite3
        con = sqlite3.connect(f"file:{ROOT / 'data/odds_hist.db'}?mode=ro", uri=True)
        cur = con.cursor()
        for t in ["events", "prop_lines", "ledger", "runs"]:
            odds_audit[t] = int(cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
        odds_audit["distinct_books"] = int(
            cur.execute("SELECT COUNT(DISTINCT book) FROM prop_lines").fetchone()[0])
        odds_audit["open_mode"] = "ro (URI mode=ro); no writes executed"
        con.close()
        log(f"odds_hist.db mode=ro audit: {odds_audit}")
    except Exception as e:
        odds_audit = {"error": str(e)[:200]}
        log(f"odds_hist.db audit failed: {e}")

    # ---- Part A ----------------------------------------------------------
    log("building historical walk-forward OOS panels ...")
    oos, hist_audit, n_excl_hist = build_historical()
    n_excl_total = n_excl_hist
    n_zero_vig = int((np.abs(oos["ask_y"].astype(float) - oos["fair_y"].astype(float))
                      <= 1e-9).sum()) if len(oos) else 0
    n_translated = int((oos["price_source"].astype(str) == "translated_main_fair").sum()) \
        if len(oos) else 0
    real_vig = ((oos["ask_y"].astype(float) > oos["fair_y"].astype(float) + 1e-9)
                & (~oos["price_source"].astype(str).isin(["translated_main_fair", "kalshi_ask"])))
    oos = oos[real_vig].copy()
    oos["spread"] = oos["ask_y"].astype(float) - oos["fair_y"].astype(float)
    oos["pdisp"] = oos["p_meta"] * (1.0 - oos["p_meta"])
    log(f"  historical OOS after real-vig gate: {len(oos)} legs, "
        f"zero-vig dropped={n_zero_vig}, translated_main_fair rows={n_translated}")

    # ---- Part B ----------------------------------------------------------
    log("building F3 Dec-2026 real-Kalshi-ask panel ...")
    f3_pre, f3_sigma_pre, f3_cov, n_excl_f3 = build_f3()
    n_excl_total += n_excl_f3
    f3 = pair_f3(f3_pre, f3_pre)
    f3_sigma = pair_f3(f3_pre, f3_sigma_pre)
    f3_sigma = f3_sigma[np.isfinite(f3_sigma["sigma_model"].astype(float))].copy()
    for df_ in (f3, f3_sigma):
        df_["spread"] = df_["ask_y"].astype(float) - df_["bid_y"].astype(float)
        df_["pdisp"] = df_["p_meta"] * (1.0 - df_["p_meta"])
    f3_cov["n_legs_final"] = int(len(f3))
    f3_cov["n_legs_sigma_panel"] = int(len(f3_sigma))
    log(f"  F3 paired legs={len(f3)} (sigma panel {len(f3_sigma)})")

    # ---- Part C ----------------------------------------------------------
    log("collinearity + calibration audit ...")
    coll_hist = collinearity_audit(oos)
    coll_f3 = (collinearity_audit(f3_sigma, price_cols=("ask_y", "bid_y"))
               if len(f3_sigma) >= 500 else dict(status="too_small"))
    band_hist = band_audit(oos)
    band_f3 = band_audit(f3_sigma) if len(f3_sigma) >= 500 else dict(status="too_small")
    qb_hist = quartile_brier(oos, "historical_oos")
    qb_f3 = quartile_brier(f3_sigma, "f3_sigma_panel", ask_col="ask_y")
    log(f"  collinearity R2={coll_hist.get('r2_full')} "
        f"partial_disp={coll_hist.get('r2_partial_dispersion')}")

    # ---- Part D ----------------------------------------------------------
    h29 = derive_h29_cut()
    cut = h29.get("cut_median") or 1.0854
    log(f"H29 sub-25x empirical cut = {cut:.4f} "
        f"(crosscheck n={h29['crosscheck'].get('n_sub25x_with_fill_ratio')})")

    # ---- Part E ----------------------------------------------------------
    log("building V1/V2/V3 trade universes ...")
    v1_hist = v1_universe(oos)
    v1_f3_full = v1_universe(f3.assign(sigma_model=np.nan))
    v1_f3_sig = v1_universe(f3_sigma)
    v2_hist = {K: v2_universe(oos, K, cut) for K in K_GRID}
    pay = json.loads((ROOT / "data/dabble_payouts.json").read_text())
    v3_hist = {}
    for mode, sizes in [("hedge", HEDGE_SIZES), ("all_in", ALLIN_SIZES)]:
        for n in sizes:
            for sh in SHADE_GRID:
                v3_hist[(mode, n, sh)] = v3_universe(oos, n, mode, sh, pay)
    log(f"  V1 hist bets={len(v1_hist)} dates={v1_hist['date'].astype(str).nunique()}; "
        f"V1 F3 full={len(v1_f3_full)} sigma={len(v1_f3_sig)}; "
        f"V2 n={{K:{[len(v2_hist[k]) for k in K_GRID]}}}; "
        f"V3 non-empty={sum(1 for v in v3_hist.values() if len(v))}/{len(v3_hist)}")

    gate_thr = {s: a.get("train_sigma_q25") for s, a in hist_audit.items()}
    gate_thr = {k: v for k, v in gate_thr.items() if v is not None}
    gate_global = float(np.median(list(gate_thr.values()))) if gate_thr else None
    f3_gate_thr = (float(np.nanpercentile(f3_sigma["sigma_model"], 25))
                   if len(f3_sigma) and np.isfinite(f3_sigma["sigma_model"]).any() else None)
    controllers = build_controllers()

    hist_dates = sorted(oos["date"].astype(str).unique())
    f3_dates = sorted(f3["slate_date"].astype(str).unique())
    f3s_dates = sorted(f3_sigma["slate_date"].astype(str).unique())
    pools = {k: v for k, v in {
        "historical_real_vig_oos": (hist_dates, SEED + 1),
        "f3_full_real_kalshi_ask": (f3_dates, SEED + 2),
        "f3_sigma_panel": (f3s_dates, SEED + 3),
    }.items() if len(v[0]) > 0}
    idx_cache = {k: circular_block_indices(len(v[0]), PATH_LEN, B_BOOT, v[1])
                 for k, v in pools.items()}
    log(f"date pools: " + ", ".join(f"{k}={len(v[0])}" for k, v in pools.items()))

    # ---- cell registry ---------------------------------------------------
    CELLS = []

    def register(vehicle, config, ctrl, base, datecol, multcol, hitcol,
                 panel, edgecol, costcol, varcol, extra=None, f_mode="binary"):
        kind = "flat" if ctrl["id"] == "C0" else "kelly"
        if base is None or len(base) == 0:
            return
        cell = make_cell(base[datecol].astype(str), base[multcol], base[hitcol], kind)
        if kind == "kelly":
            farr = np.zeros(len(cell["dates"]))
            for i, dt in enumerate(cell["dates"]):
                g = base[base[datecol].astype(str) == dt]
                edge = g[edgecol].to_numpy(float)
                if f_mode == "parlay":
                    # pay 1 stake, receive ev_mult; Kelly f = (p*R - 1)/(R - 1)
                    R = np.maximum(g[costcol].to_numpy(float), 1.0 + 1e-9)
                    pR = g["p_combo"].to_numpy(float) * R
                    bet_edge = pR - 1.0
                    ffull = np.where(bet_edge > 0,
                                     bet_edge / np.maximum(R - 1.0, 1e-9), 0.0)
                    edge_for_bm = bet_edge
                else:
                    cost = np.clip(g[costcol].to_numpy(float), 1e-9, 0.9999)
                    ffull = np.where(edge > 0, edge / np.maximum(1.0 - cost, 1e-9), 0.0)
                    edge_for_bm = edge
                ffull = np.clip(np.where(np.isfinite(ffull), ffull, 0.0), 0.0, 1.0)
                f = ctrl["f_mult"] * ffull
                if ctrl["bm_k"] is not None:
                    var = g[varcol].to_numpy(float)
                    f = f / (1.0 + ctrl["bm_k"] * var
                             / np.maximum(edge_for_bm ** 2, 1e-12))
                f = np.where(np.isfinite(f), f, 0.0)
                farr[i] = float(np.mean(f)) if len(f) else 0.0
            cell["f"] = farr
        CELLS.append(dict(vehicle=vehicle, config=config, controller=ctrl["id"],
                          controller_label=ctrl["label"], B0=None, panel=panel,
                          cell=cell, extra=extra or {}))

    def gated(df, by_sport=True, global_thr=None, col="sigma_model"):
        if by_sport and gate_thr:
            m = np.array([float(s) <= float(gate_thr.get(str(sp), np.inf))
                          for s, sp in zip(df[col], df["sport"])])
            return df[m]
        if global_thr is not None:
            return df[df[col] <= global_thr]
        return df

    # V1 historical
    for ctrl in controllers:
        base = v1_hist
        if ctrl["id"] == "C4":
            base = gated(v1_hist)
        register("V1_kalshi_real_ask_singles", "top5_post_fee_edge", ctrl, base,
                 "date", "sel_mult", "sel_hit", "historical_real_vig_oos",
                 "sel_edge", "sel_cost", "sel_sigma2")

    # V2 historical
    for K in K_GRID:
        dfk = v2_hist[K]
        if len(dfk) == 0:
            continue
        for ctrl in controllers:
            base = dfk
            if ctrl["id"] == "C4" and gate_global is not None:
                base = dfk[np.sqrt(dfk["sigma2_mean"].astype(float)) <= gate_global]
            register("V2_kalshi_sub25x_rfq_combo", f"K={K}", ctrl, base,
                     "date", "mult", "hit", "historical_real_vig_oos",
                     "edge", "cost", "sigma2_mean",
                     extra=dict(K=K, h29_cut=cut,
                                combo_fee="ceil(0.07*C*(1-C)*100)/100"))

    # V3 historical
    for (mode, n, sh), dfv in v3_hist.items():
        if len(dfv) == 0:
            continue
        for ctrl in controllers:
            base = dfv
            if ctrl["id"] == "C4" and gate_global is not None:
                base = dfv[np.sqrt(dfv["sigma2_mean"].astype(float)) <= gate_global]
            b = base.copy()
            b["_one"] = 1.0
            register("V3_dabble_sleeve", f"{mode}_n{n}_shade{int(sh*100)}pct", ctrl, b,
                     "date", "realized_mult", "_one", "historical_real_vig_oos",
                     "edge", "ev_mult", "sigma2_mean", f_mode="parlay",
                     extra=dict(mode=mode, n_legs=n, shade=sh,
                                break_even_pstar=break_even_pstar(pay, n, mode)))

    # F3 V1 (real Kalshi asks)
    for panel, frame, dates in [("f3_full_real_kalshi_ask", v1_f3_full, f3_dates),
                                ("f3_sigma_panel", v1_f3_sig, f3s_dates)]:
        if len(frame) == 0:
            continue
        for ctrl in controllers:
            if ctrl["id"] == "C4" and panel == "f3_full_real_kalshi_ask":
                continue
            if ctrl["bm_k"] is not None and panel == "f3_full_real_kalshi_ask":
                continue
            base = frame
            if ctrl["id"] == "C4" and f3_gate_thr is not None:
                base = frame[frame["sigma_model"].astype(float) <= f3_gate_thr]
            register("V1_f3_real_kalshi_singles", "top5_post_fee_edge", ctrl, base,
                     "slate_date", "sel_mult", "sel_hit", panel,
                     "sel_edge", "sel_cost", "sel_sigma2")

    log(f"cells registered: {len(CELLS)}")

    # ---- simulate + observed series -------------------------------------
    results, rts_store, sim_store = [], {}, {}
    for c in CELLS:
        if c["panel"] not in pools:
            continue
        dates, seed_off = pools[c["panel"]]
        n_pool = len(dates)
        if n_pool == 0:
            continue
        # ensure cell date axis matches the pool ordering
        if c["cell"]["dates"] != sorted(c["cell"]["dates"]):
            pass
        # align: map cell dates onto the pool index space
        cell = c["cell"]
        if cell["dates"] != dates:
            nt = np.zeros(n_pool)
            ps = np.zeros(n_pool)
            f = np.zeros(n_pool) if cell.get("f") is not None else None
            lut = {d: i for i, d in enumerate(cell["dates"])}
            for i, d in enumerate(dates):
                if d in lut:
                    j = lut[d]
                    nt[i] = cell["nt"][j]
                    ps[i] = cell["ps"][j]
                    if f is not None:
                        f[i] = cell["f"][j]
            cell = dict(dates=dates, nt=nt, ps=ps, kind=cell["kind"], f=f)
        idx = idx_cache[c["panel"]]
        for B0 in B0_LIST:
            sim = simulate(cell, idx, B0, PATH_LEN)
            met = metrics_from(sim, B0)
            rts = per_slate_logreturns(cell, n_pool, B0)
            ci, p_zero, obs = circular_mean_ci(rts, n_pool, B_BOOT, SEED + 7)
            row = dict(vehicle=c["vehicle"], config=c["config"],
                       controller=c["controller"], controller_label=c["controller_label"],
                       B0=B0, panel=c["panel"], n_days=n_pool,
                       n_days_with_bets=int((cell["nt"] > 0).sum()),
                       too_short=("TOO SHORT (n_days < 14)" if n_pool < 14 else "OK"),
                       observed_elogw_per_slate=obs, observed_elogw_ci95=ci,
                       observed_p_vs_zero=p_zero, **met)
            row.update(c["extra"])
            results.append(row)
            key = (c["vehicle"], c["config"], c["controller"], B0, c["panel"])
            rts_store[key] = rts
            sim_store[key] = sim
            del sim
    log(f"cells simulated: {len(results)}")

    res_df = pd.DataFrame(results)

    # ---- paired tests + BH/Holm -----------------------------------------
    log("paired controller-vs-C1 bootstrap tests ...")
    fam = []
    for (veh, cfg, panel, B0), grp in res_df.groupby(["vehicle", "config", "panel", "B0"]):
        if (grp["controller"] == "C1").sum() == 0:
            continue
        c1_key = (veh, cfg, "C1", B0, panel)
        r1 = rts_store.get(c1_key)
        if r1 is None:
            continue
        n = len(r1)
        idx = idx_cache[panel]
        d1 = r1[idx].mean(axis=1)
        for _, r in grp.iterrows():
            key = (veh, cfg, r["controller"], B0, panel)
            rv = rts_store.get(key)
            if rv is None or len(rv) != n:
                continue
            draws_v = rv[idx].mean(axis=1)
            if r["controller"] == "C1":
                continue
            d = rv - r1
            dd = d[idx].mean(axis=1)
            fam.append(dict(kind="vs_C1", vehicle=veh, config=cfg, panel=panel, B0=B0,
                            n_days=int(r.get("n_days", 0)),
                            too_short=str(r.get("too_short", "")),
                            controller=r["controller"],
                            gain_per_slate=float(rv.mean() - r1.mean()),
                            obs_variant=float(rv.mean()), obs_control=float(r1.mean()),
                            ci95=[float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))],
                            p_boot=float(2.0 * min(np.mean(dd <= 0), np.mean(dd >= 0)))))
        for _, r in grp.iterrows():
            key = (veh, cfg, r["controller"], B0, panel)
            rv = rts_store.get(key)
            if rv is None:
                continue
            draws_v = rv[idx].mean(axis=1)
            fam.append(dict(kind="vs_zero", vehicle=veh, config=cfg, panel=panel, B0=B0,
                            n_days=int(r.get("n_days", 0)),
                            too_short=str(r.get("too_short", "")),
                            controller=r["controller"],
                            gain_per_slate=float(rv.mean()),
                            obs_variant=float(rv.mean()), obs_control=0.0,
                            ci95=[float(np.percentile(draws_v, 2.5)),
                                  float(np.percentile(draws_v, 97.5))],
                            p_boot=float(2.0 * min(np.mean(draws_v <= 0),
                                                   np.mean(draws_v >= 0)))))

    def _is_c34(cid):
        return str(cid).startswith("C3_") or str(cid) == "C4"

    pvec = np.array([f["p_boot"] for f in fam], float)
    qb, ho = bh_adjust(pvec), holm_adjust(pvec)
    _sel = [i for i, f in enumerate(fam)
            if f["kind"] == "vs_C1" and _is_c34(f["controller"])
            and f.get("too_short", "") == "OK"]
    _pv2 = pvec[_sel]
    _q2 = bh_adjust(_pv2) if len(_pv2) else np.array([])
    _h2 = holm_adjust(_pv2) if len(_pv2) else np.array([])
    restricted_family = dict(
        definition="C3/C4 (Baker-McHale + sigma-gate) vs fixed 0.25x Kelly only, "
                   "long panels (n_days >= 14); reported alongside the full family, "
                   "the FULL family remains the verdict authority",
        n_tests=int(len(_pv2)),
        n_q_le_0_05=int(np.nansum(_q2 <= 0.05)) if len(_q2) else 0,
        n_holm_le_0_05=int(np.nansum(_h2 <= 0.05)) if len(_h2) else 0,
        min_p=float(np.nanmin(_pv2)) if len(_pv2) else None)
    for i, f in enumerate(fam):
        f["q_bh"] = None if not np.isfinite(qb[i]) else float(qb[i])
        f["p_holm"] = None if not np.isfinite(ho[i]) else float(ho[i])
    multiplicity = dict(
        n_tests=len(fam), n_with_p=int(np.isfinite(pvec).sum()),
        n_q_le_0_05=int(np.nansum(qb <= 0.05)), n_holm_le_0_05=int(np.nansum(ho <= 0.05)),
        min_p=float(np.nanmin(pvec)) if np.isfinite(pvec).any() else None,
        min_q=float(np.nanmin(qb)) if np.isfinite(qb).any() else None,
        min_holm=float(np.nanmin(ho)) if np.isfinite(ho).any() else None,
        restricted_C3_C4_family=restricted_family,
        family="every (vehicle, config, panel, B0, controller) contrast vs C1 and vs 0 "
               "on observed E[log W]/slate from the paired circular 5-day block bootstrap")

    # ---- XRES-033 noise floor -------------------------------------------
    log("XRES-033 noise floor ...")
    noise = {}
    for (veh, cfg, panel), grp in res_df.groupby(["vehicle", "config", "panel"]):
        B0r = float(grp["B0"].iloc[0])
        r1 = rts_store.get((veh, cfg, "C1", B0r, panel))
        if r1 is None:
            continue
        dc = delta_control(r1)
        if dc is None:
            continue
        thr = 2.0 * dc
        for _, r in grp.iterrows():
            if r["controller"] == "C1":
                continue
            rv = rts_store.get((veh, cfg, r["controller"], float(r["B0"]), panel))
            if rv is None or len(rv) != len(r1):
                continue
            gain = float(rv.mean() - r1.mean())
            noise[f"{veh}|{cfg}|{panel}|{r['B0']}|{r['controller']}"] = dict(
                delta_control=dc, threshold_2x=thr, gain=gain, exceeds=bool(gain > thr))
    n_exceed = sum(1 for v in noise.values() if v["exceeds"])
    noise_floor = dict(definition="EV_variant - EV_control > 2 * Delta_control (XRES-033)",
                       n_comparisons=len(noise), n_exceeding=n_exceed, by_cell=noise)

    # ---- game- and date-clustered ROI CIs --------------------------------
    cluster_cis = []
    for veh, frame, pcol, hcol, ccol, gcol, dcol in [
            ("V1_kalshi_real_ask_singles_hist", v1_hist, "sel_p", "sel_hit", "sel_cost",
             "gid", "date"),
            ("V1_f3_real_kalshi_singles_full", v1_f3_full, "sel_p", "sel_hit", "sel_cost",
             "gid", "slate_date"),
            ("V1_f3_real_kalshi_singles_sigma", v1_f3_sig, "sel_p", "sel_hit", "sel_cost",
             "gid", "slate_date")]:
        if len(frame) == 0:
            continue
        cost = frame[ccol].to_numpy(float)
        hit = frame[hcol].to_numpy(float)
        roi = np.where(hit == 1, 1.0 / cost, 0.0) - 1.0
        ci_d, p_d, m_d = cluster_mean_ci(roi, frame[dcol].astype(str).to_numpy(), seed=SEED + 31)
        ci_g, p_g, _ = cluster_mean_ci(roi, frame[gcol].astype(str).to_numpy(), seed=SEED + 32)
        cluster_cis.append(dict(vehicle=veh, n=int(len(frame)),
                                n_dates=int(frame[dcol].astype(str).nunique()),
                                n_games=int(frame[gcol].astype(str).nunique()),
                                roi_post_fee=float(m_d), roi_ci95_date=ci_d, p_date=p_d,
                                roi_ci95_game=ci_g, p_game=p_g))
    for K, dfk in v2_hist.items():
        if len(dfk) == 0:
            continue
        roi = np.where(dfk["hit"].to_numpy(float) == 1, dfk["mult"].to_numpy(float), 0.0) - 1.0
        ci_d, p_d, m_d = cluster_mean_ci(roi, dfk["date"].astype(str).to_numpy(), seed=SEED + 33)
        ci_g, p_g, _ = cluster_mean_ci(roi, dfk["gid"].astype(str).to_numpy(), seed=SEED + 34)
        cluster_cis.append(dict(vehicle=f"V2_K{K}", n=int(len(dfk)),
                                n_dates=int(dfk["date"].astype(str).nunique()),
                                n_games=int(dfk["gid"].astype(str).nunique()),
                                roi_post_fee=float(m_d), roi_ci95_date=ci_d, p_date=p_d,
                                roi_ci95_game=ci_g, p_game=p_g))

    # ---- maker diagnostic (NO ROI CLAIM) ---------------------------------
    maker = dict(claim=False,
                 note="diagnostic only; no maker-priced ROI/EDGE claim is made in this "
                      "study (every reported ROI above is taker).")
    try:
        import importlib.util
        spec_m = importlib.util.spec_from_file_location(
            "maker_fill_simulator", HERE / "maker_fill_simulator.py")
        MFS = importlib.util.module_from_spec(spec_m)
        spec_m.loader.exec_module(MFS)
        shadow = HERE / "fbq404_work/shadow_sim.parquet"
        if shadow.exists():
            sdf = MFS.standardize_shadow_cache(shadow)
            cs = MFS.cell_stats(sdf, "L_bid", "fill_bid", B=1000, seed=SEED + 21)
            maker.update(run=True, source=str(shadow.relative_to(ROOT)),
                         n_rows=int(len(sdf)), n_dates=int(sdf["slate_date"].nunique()),
                         fill_conditional=cs)
            if "ask_crosses_bid_pretip" in sdf.columns:
                f = sdf[sdf["ask_crosses_bid_pretip"] == 1]
                u = sdf[sdf["ask_crosses_bid_pretip"] == 0]
                if len(f) and len(u):
                    maker["adverse_selection_pp"] = float((f["hit"].mean() - u["hit"].mean()) * 100)
                    maker["n_filled"] = int(len(f))
                    maker["n_unfilled"] = int(len(u))
        else:
            maker.update(run=False, reason="shadow_sim.parquet missing")
    except Exception as e:
        maker.update(run=False, reason=str(e)[:300])

    # ---- P(reach) gating on E[log W] -------------------------------------
    for r in results:
        e = r["observed_elogw_per_slate"]
        if e is not None and e > 0:
            r["asymptotic_reach_rule"] = ("E[log W]/slate > 0 -> stationary block-bootstrap "
                                          "extrapolation to 365 slates reported")
        else:
            r["p100"] = 0.0
            r["p1000"] = 0.0
            r["p1m"] = 0.0
            r["asymptotic_reach_rule"] = ("E[log W]/slate <= 0 => P($1M) = 0 asymptotically; "
                                          "bootstrap reach probabilities forced to 0")

    # ---- verdict ----------------------------------------------------------
    # The claim under test is specifically the disagreement-discounting interventions
    # (Baker-McHale C3 / unanimous-sigma gate C4) vs the fixed-0.25x-Kelly control.
    # C0/C2 are descriptive controls and must never drive the verdict.
    def _vs_c1(f):
        return (f["kind"] == "vs_C1" and _is_c34(f["controller"])
                and f.get("too_short", "") == "OK"
                and f["gain_per_slate"] > 0
                and f.get("q_bh") is not None and f["q_bh"] <= 0.05)

    sig_bh = [f for f in fam if _vs_c1(f)]
    sig = [f for f in sig_bh
           if f.get("p_holm") is not None and f["p_holm"] <= 0.05]
    sig_any_ctrl_bh = [f for f in fam if f["kind"] == "vs_C1"
                       and f["gain_per_slate"] > 0
                       and f.get("q_bh") is not None and f["q_bh"] <= 0.05]
    n_exceed_c34 = sum(1 for k, v in noise.items()
                       if v["exceeds"] and _is_c34(str(k).split("|")[-1]))

    def _noise_key(f):
        return f"{f['vehicle']}|{f['config']}|{f['panel']}|{f['B0']}|{f['controller']}"

    n_sig_exceed = sum(1 for f in sig_bh
                       if noise.get(_noise_key(f), {}).get("exceeds", False))
    if sig and n_sig_exceed > 0:
        verdict, conf = "EDGE", "moderate"
    elif sig:
        verdict, conf = "DEPLOYABLE FIX", "low"
    elif sig_bh:
        verdict, conf = "WEAK EDGE (BH only, fails Holm)", "low"
    else:
        verdict, conf = "NO EDGE", "high"

    vs_c1_summary, vs_c34_summary = {}, {}
    for f in fam:
        if f["kind"] != "vs_C1":
            continue
        k = f"{f['vehicle']}|{f['config']}|{f['controller']}|{f['panel']}"
        tgts = [vs_c1_summary] + ([vs_c34_summary] if _is_c34(f["controller"]) else [])
        for tgt in tgts:
            cur = tgt.get(k)
            if cur is None or f["gain_per_slate"] > cur["best_gain_per_slate"]:
                tgt[k] = dict(
                    best_gain_per_slate=f["gain_per_slate"],
                    best_B0=f["B0"], best_ci95=f["ci95"], best_p=f["p_boot"],
                    best_q_bh=f.get("q_bh"), best_p_holm=f.get("p_holm"))

    counter = dict(
        statement=("sigma_model is collinear with p*(1-p)/market spread and adds zero "
                   "incremental E[log W] over fixed 0.10x/0.25x Kelly once tested against "
                   "XRES-033's >2*Delta_control noise floor -- or it merely shrinks bet "
                   "volume on negative-EV markets so bankrolls bleed more slowly rather "
                   "than achieving positive E[log W]."),
        tested_head_on=True,
        collinearity_r2_full=coll_hist.get("r2_full"),
        collinearity_r2_partial_dispersion=coll_hist.get("r2_partial_dispersion"),
        collinearity_r2_partial_spread=coll_hist.get("r2_partial_spread"),
        spearman_sigma_vs_disp=coll_hist.get("spearman_sigma_vs_disp"),
        band_audit_bands=band_hist.get("n_bands"),
        band_audit_low_sigma_better_brier=band_hist.get("bands_low_better"),
        band_mean_roi_low=band_hist.get("mean_roi_low"),
        band_mean_roi_high=band_hist.get("mean_roi_high"),
        n_vs_C1_significant_after_BH=len(sig_bh),
        n_vs_C1_significant_after_BH_Holm=len(sig),
        n_vs_C1_any_controller_significant_after_BH=len(sig_any_ctrl_bh),
        n_vs_C1_C3C4_short_panel_excluded=int(sum(
            1 for f in fam if f["kind"] == "vs_C1" and _is_c34(f["controller"])
            and f.get("too_short", "") != "OK"
            and f.get("q_bh") is not None and f["q_bh"] <= 0.05
            and f["gain_per_slate"] > 0)),
        n_vs_C1_exceeding_2x_delta_control=n_exceed,
        n_C3_C4_cells_exceeding_2x_delta_control=n_exceed_c34,
        n_C3_C4_significant_cells_exceeding_2x_delta_control=n_sig_exceed,
        vs_C3_C4_best_gain_by_cell=vs_c34_summary,
        vs_C1_best_gain_by_cell=vs_c1_summary,
        verdict_on_counterargument=("SUPPORTED" if verdict == "NO EDGE"
                                    else "REJECTED" if verdict in ("EDGE", "DEPLOYABLE FIX")
                                    else "PARTIALLY SUPPORTED"),
    )

    headline = {}
    for veh in sorted(res_df["vehicle"].unique()):
        sub = res_df[res_df["vehicle"] == veh]
        sub = sub.sort_values("observed_elogw_per_slate", ascending=False)
        headline[veh] = sub.iloc[0].to_dict()

    metadata = dict(
        study=STUDY,
        title=("Model-disagreement & epistemic-uncertainty Kelly discounting (from "
               "XRES-035 sub-model collapse) across Kalshi singles, sub-25x H29 RFQ "
               "combos & Dabble 6-16 leg Hedge sleeves"),
        generated_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        runtime_seconds=round(time.time() - T0, 1), seed=SEED,
        train_seasons=SEASONS[:1], test_seasons=SEASONS,
        walk_forward=("per sport: fold dev_2425 = first 30% of 2024-25 dates train / "
                      "last 70% test; fold holdout_2526 = all 2024-25 train / all 2025-26 "
                      "test (NCAAB also has 2024-25); F3 blend trained on strictly earlier "
                      "ET dates only"),
        n_excl_nov2829=int(n_excl_total),
        excluded_dates=sorted(NOV_EXCL),
        B_boot=B_BOOT, block_days=BLOCK, path_len_slates=PATH_LEN,
        B0_list=B0_LIST, K_grid=K_GRID, bm_k_grid=BM_K, shade_grid=SHADE_GRID,
        hedge_sizes=HEDGE_SIZES, all_in_sizes=ALLIN_SIZES,
        controllers=[{"id": c["id"], "label": c["label"]} for c in controllers],
        max_bets_per_date_v1=MAX_BETS_V1, max_combos_per_date_v2=MAX_COMBOS_V2,
        gate_thresholds_train_sigma_q25=gate_thr,
        gate_threshold_global_median=gate_global,
        f3_gate_threshold_sigma_q25=f3_gate_thr,
        n_historical_oos_legs=int(len(oos)),
        n_historical_oos_days=int(oos["date"].astype(str).nunique()) if len(oos) else 0,
        date_min=str(oos["date"].min()) if len(oos) else None,
        date_max=str(oos["date"].max()) if len(oos) else None,
        translated_main_fair_rows_excluded=n_translated,
        zero_vig_rows_excluded=n_zero_vig,
        n_roi_claims_on_synthetic_ask=0,
    )

    out = dict(
        study=STUDY, title=metadata["title"], generated_utc=metadata["generated_utc"],
        runtime_seconds=metadata["runtime_seconds"], seed=SEED, research_only=True,
        guardrails=guardrails, metadata=metadata,
        data_sources=dict(
            historical_panels=["research/freebuff_runs/fs_parlay_scored_nfl.parquet",
                               "research/freebuff_runs/fs_parlay_scored_ncaab.parquet",
                               "research/freebuff_runs/fs_parlay_scored_nhl.parquet",
                               "research/freebuff_runs/fbq002_oos_NBA_YES.parquet",
                               "research/freebuff_runs/fbq002_oos_NBA_NO.parquet"],
            f3=["research/model_continuous/quote_time_log/log/snap_*.parquet",
                "research/forward_tracker/results.jsonl",
                "data/leg_prob_sidecar.jsonl"],
            combos="data/real_kalshi_combos.jsonl (read-only)",
            dabble_payouts="data/dabble_payouts.json",
            sqlite_audit=odds_audit,
            maker_diagnostic_inputs=["research/freebuff_runs/maker_fill_simulator.py",
                                     "research/freebuff_runs/fbq404_work/shadow_sim.parquet"]),
        historical_audit=hist_audit, f3_coverage=f3_cov, h29_sub25x_cut=h29,
        collinearity=dict(historical=coll_hist, f3=coll_f3),
        band_audit=dict(historical=band_hist, f3=band_f3),
        quartile_brier=dict(historical=qb_hist, f3=qb_f3),
        cluster_roi_cis=cluster_cis, cells=results,
        multiplicity=multiplicity, xres033_noise_floor=noise_floor,
        maker_diagnostic=maker, counterargument=counter, headline_cells=headline,
        verdict=dict(label=verdict, confidence=conf,
                     controllers_under_test=["C3_k*", "C4"],
                     n_vs_C1_bh_significant=len(sig_bh),
                     n_vs_C1_bh_holm_significant=len(sig),
                     n_vs_C1_any_controller_bh_significant=len(sig_any_ctrl_bh),
                     n_vs_C1_exceeding_2x_delta_control=n_exceed,
                     n_C3_C4_exceeding_2x_delta_control=n_exceed_c34,
                     n_C3_C4_significant_exceeding_2x_delta=n_sig_exceed,
                     n_cells=len(results), n_family_tests=len(fam),
                     statement=("Static disagreement discounting (Baker-McHale C3 / "
                                "unanimous-gate C4) does not beat fixed 0.25x Kelly after "
                                "BH+Holm and the XRES-033 2*Delta_control noise floor."
                                if verdict == "NO EDGE" else
                                "A disagreement-discounted controller beats 0.25x Kelly "
                                "after multiplicity correction and the 2x noise floor."
                                if verdict in ("EDGE", "DEPLOYABLE FIX") else
                                "At least one disagreement-discounted controller beats "
                                "0.25x Kelly under BH but not under Holm, so the effect "
                                "does not survive the full family-wise correction.")),
        vs_C3_C4_best_gain_by_cell=vs_c34_summary,
        vs_C1_best_gain_by_cell=vs_c1_summary,
        artifacts=dict(script=f"research/freebuff_runs/{STEM}.py",
                       json=f"research/freebuff_runs/{STEM}.json",
                       md=f"research/freebuff_runs/{STEM}.md",
                       work_dir="research/freebuff_runs/slq063_work/"),
    )

    OUT_JSON.write_text(json.dumps(san(out), indent=1))
    log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size/1e6:.2f} MB)")

    write_md(out)
    append_master(out)

    log(f"DONE verdict={verdict} conf={conf} cells={len(results)} family={len(fam)}")
    print(json.dumps(san(dict(
        verdict=verdict, confidence=conf, cells=len(results), family_tests=len(fam),
        q_le_005=multiplicity["n_q_le_0_05"], holm_le_005=multiplicity["n_holm_le_0_05"],
        vs_c34_bh=len(sig_bh), vs_c34_bh_holm=len(sig),
        vs_c34_sig_and_exceed=n_sig_exceed,
        vs_c34_exceed_2x_delta=n_exceed_c34,
        n_exceed_2x_delta_all=n_exceed, hist_oos_legs=int(len(oos)),
        hist_oos_days=metadata["n_historical_oos_days"],
        f3_legs=int(len(f3)), f3_gate=f3_cov.get("full_f3_coverage_gate"),
        h29_cut=cut, maker_claim=maker.get("claim"),
        r2_full=coll_hist.get("r2_full"),
        r2_partial_disp=coll_hist.get("r2_partial_dispersion"),
    )), indent=1))


# ===========================================================================
def write_md(out):
    m = out["metadata"]
    md = []
    md.append(f"# {out['title']}\n")
    md.append(f"- **Study**: `{STUDY}` · generated `{out['generated_utc']}` · "
              f"runtime `{out['runtime_seconds']}s` · seed `{out['seed']}`")
    md.append(f"- **Verdict**: **{out['verdict']['label']}** "
              f"(confidence: {out['verdict']['confidence']}) — "
              f"{out['verdict']['statement']}")
    md.append(f"- **Research only**: no bets, no trading APIs, no live processes, no git "
              f"commit. All DBs read-only; `odds_hist.db` opened only as "
              f"`file:...?mode=ro` for a row-count audit.")
    md.append(f"- **Coverage**: historical OOS `{m['n_historical_oos_legs']}` real-vig legs / "
              f"`{m['n_historical_oos_days']}` ET dates "
              f"(`{m['date_min']}`..`{m['date_max']}`); "
              f"F3 `{out['f3_coverage'].get('n_legs_final')}` real-Kalshi-ask legs / "
              f"`{out['f3_coverage'].get('et_dates')}` ET dates "
              f"(gate {out['f3_coverage'].get('full_f3_coverage_gate')}); "
              f"Nov-28/29 excluded = `{m['n_excl_nov2829']}` rows.")
    md.append(f"- **Real-vig gate**: 0 synthetic-ask ROI rows; "
              f"`translated_main_fair` rows excluded = "
              f"`{m['translated_main_fair_rows_excluded']}`; "
              f"zero-vig rows excluded = `{m['zero_vig_rows_excluded']}`.")
    md.append("")

    md.append("## 1. Inputs & audit\n")
    md.append(f"- `odds_hist.db` (mode=ro): `{json.dumps(out['data_sources']['sqlite_audit'])}`")
    hc = out["h29_sub25x_cut"]
    md.append(f"- H29 sub-25x RFQ cut (**primary**: {hc.get('definition')}): "
              f"**{hc.get('cut_median')}** (wave 95% CI {hc.get('cut_ci95')}); "
              f"combo price = `prod(ask) / cut` (SLQ-028 convention, keeps per-leg vig). "
              f"Read-only cross-check `data/real_kalshi_combos.jsonl`: "
              f"n_sub25x={hc['crosscheck'].get('n_sub25x')}, "
              f"n_with_fill_ratio={hc['crosscheck'].get('n_sub25x_with_fill_ratio')}, "
              f"implied cut={hc['crosscheck'].get('implied_cut_median')} "
              f"({hc['crosscheck'].get('note')})")
    md.append(f"- Train-only sigma gate (bottom-quartile, first-30%-of-2024-25 dates): "
              f"`{json.dumps(m['gate_thresholds_train_sigma_q25'])}` "
              f"(global median `{m['gate_threshold_global_median']}`); "
              f"F3 gate `{m['f3_gate_threshold_sigma_q25']}`")
    md.append("")

    md.append("## 2. XRES-035 counterargument tested head-on\n")
    md.append(f"> {out['counterargument']['statement']}\n")
    md.append(f"- **Collinearity (historical OOS)**: R²(`sigma_model` ~ "
              f"p(1-p) + spread + sport + market) = "
              f"`{out['counterargument']['collinearity_r2_full']}`; "
              f"partial R² of dispersion = "
              f"`{out['counterargument']['collinearity_r2_partial_dispersion']}`; "
              f"partial R² of spread = "
              f"`{out['counterargument']['collinearity_r2_partial_spread']}`; "
              f"Spearman(`sigma_model`, p(1-p)) = "
              f"`{out['counterargument']['spearman_sigma_vs_disp']}`.")
    md.append(f"- **Band audit**: `{out['counterargument']['band_audit_bands']}` ask bands, "
              f"low-sigma band beats high-sigma band on Brier in "
              f"`{out['counterargument']['band_audit_low_sigma_better_brier']}`; "
              f"mean post-fee ROI low-sigma "
              f"`{out['counterargument']['band_mean_roi_low']}` vs high-sigma "
              f"`{out['counterargument']['band_mean_roi_high']}`.")
    md.append(f"- **Paired controller tests, C3/C4 (the interventions) vs C1**: "
              f"`{out['counterargument']['n_vs_C1_significant_after_BH']}` beat 0.25×Kelly "
              f"at BH q≤0.05; "
              f"`{out['counterargument']['n_vs_C1_significant_after_BH_Holm']}` of those "
              f"also survive Holm; "
              f"`{out['counterargument'].get('n_C3_C4_significant_cells_exceeding_2x_delta_control')}` "
              f"of those significant cells ALSO clear the XRES-033 `>2×Δ_control` noise "
              f"floor (C3/C4 cells clearing it in total = "
              f"`{out['counterargument'].get('n_C3_C4_cells_exceeding_2x_delta_control')}`, "
              f"all-controller = "
              f"`{out['counterargument']['n_vs_C1_exceeding_2x_delta_control']}`). "
              f"C0/C2 are descriptive controls and never drive the verdict.")
    best = sorted(out.get("vs_C3_C4_best_gain_by_cell", {}).items(),
                  key=lambda kv: -kv[1]["best_gain_per_slate"])[:8]
    if best:
        md.append("- **Best C3/C4 vs 0.25×Kelly gains (per slate)**:")
        for k, v in best:
            md.append(f"  - `{k}`: gain={v['best_gain_per_slate']:.4f} "
                      f"(B0=${v['best_B0']}) CI95={v['best_ci95']} "
                      f"p={v['best_p']:.4g} q_BH={v['best_q_bh']} "
                      f"p_Holm={v['best_p_holm']}")
    md.append(f"- **XRES-033 noise floor**: "
              f"{out['xres033_noise_floor']['n_exceeding']} / "
              f"{out['xres033_noise_floor']['n_comparisons']} controller cells "
              f"(any controller) exceed 2×Δ_control.")
    md.append(f"- **Counterargument verdict**: "
              f"**{out['counterargument']['verdict_on_counterargument']}**")
    md.append("")

    md.append("## 3. Calibration by disagreement quartile\n")
    for side, qb in out["quartile_brier"].items():
        if qb.get("details"):
            md.append(f"- **{qb.get('label')}** (n={qb.get('n')}): "
                      f"Brier(meta) Q1−Q4 = `{qb.get('brier_Q1_minus_Q4')}`")
            for r in qb["details"]:
                md.append(f"  - {r['quartile']}: n={r['n']} "
                          f"σ̄={r['sigma_mean']:.5f} p̄={r['p_meta_mean']:.4f} "
                          f"Brier_meta={r['brier_meta']:.5f} "
                          f"Brier_eq={r['brier_eq']:.5f} "
                          f"Brier_ask={r['brier_ask']}")
    md.append("")

    md.append("## 4. Controllers × vehicles × bankrolls (discrete $1)\n")
    md.append(f"- Controllers: " + "; ".join(
        f"`{c['id']}` {c['label']}" for c in
        [{"id": "C0", "label": "flat $1"},
         {"id": "C1", "label": "fixed 0.25×Kelly"},
         {"id": "C2", "label": "fixed 0.10×Kelly"}] +
        [{"id": f"C3_k{k}", "label": f"Baker-McHale 0.25×Kelly k={k}"} for k in BM_K] +
        [{"id": "C4", "label": "bottom-quartile-σ gate + 0.25×Kelly"}]))
    md.append(f"- B0 ∈ {m['B0_list']} → $1M; path length {m['path_len_slates']} slates; "
              f"bootstrap B={m['B_boot']} circular {m['block_days']}-day blocks; "
              f"paired across controllers.")
    md.append("")
    for veh, r in out["headline_cells"].items():
        md.append(f"- **{veh}** best cell → `{r['config']}` × `{r['controller']}` "
                  f"× B0=${r['B0']} [{r['panel']}]: "
                  f"E[logW]/slate={r['observed_elogw_per_slate']:.4f} "
                  f"CI95={r['observed_elogw_ci95']} "
                  f"medMDD={r['median_mdd']:.3f} P(ruin)={r['p_ruin']:.3f} "
                  f"P($100)={r['p100']:.3f} P($1k)={r['p1000']:.3f} "
                  f"P($1M)={r['p1m']:.3f} [{r['too_short']}]")
    md.append("")

    md.append("## 5. Multiplicity (BH + Holm, full family)\n")
    mm = out["multiplicity"]
    md.append(f"- family = `{mm['family']}`")
    md.append(f"- n_tests={mm['n_tests']} · min p={mm['min_p']} · "
              f"min BH q={mm['min_q']} · min Holm={mm['min_holm']} · "
              f"q≤0.05: {mm['n_q_le_0_05']} · Holm≤0.05: {mm['n_holm_le_0_05']}")
    rf = mm.get("restricted_C3_C4_family") or {}
    md.append(f"- secondary family ({rf.get('definition')}): "
              f"n_tests={rf.get('n_tests')} · q≤0.05: {rf.get('n_q_le_0_05')} · "
              f"Holm≤0.05: {rf.get('n_holm_le_0_05')} · min p={rf.get('min_p')}")
    md.append("")

    md.append("## 6. Taker ROI, game- & date-clustered 95% CIs\n")
    for c in out["cluster_roi_cis"]:
        md.append(f"- **{c['vehicle']}**: n={c['n']} dates={c['n_dates']} "
                  f"games={c['n_games']} · post-fee ROI={c['roi_post_fee']:.4f} · "
                  f"date-cluster CI {c['roi_ci95_date']} p={c['p_date']:.4f} · "
                  f"game-cluster CI {c['roi_ci95_game']} p={c['p_game']:.4f}")
    md.append("")

    mk = out["maker_diagnostic"]
    md.append("## 7. Maker-fill simulator diagnostic (no ROI claim)\n")
    md.append(f"- `claim=false` · {mk.get('note','')}")
    md.append(f"- run={mk.get('run')} source={mk.get('source')} rows={mk.get('n_rows')} "
              f"dates={mk.get('n_dates')} adverse-selection_pp="
              f"{mk.get('adverse_selection_pp')}")
    md.append("")

    md.append("## 8. Reproduction\n")
    md.append("```bash\npython3 research/freebuff_runs/" + STEM + ".py\n```")
    md.append("")
    md.append(f"Artifacts: `{out['artifacts']['json']}`, `{out['artifacts']['md']}`, "
              f"scratch `{out['artifacts']['work_dir']}`.\n")
    OUT_MD.write_text("\n".join(md))
    log(f"wrote {OUT_MD.name} ({OUT_MD.stat().st_size/1024:.1f} KB)")


def append_master(out):
    if not MASTER.exists():
        log(f"MASTER_FINDINGS.md absent; skipping append")
        return
    txt = MASTER.read_text()
    if STEM in txt:
        log("MASTER_FINDINGS.md already contains this study; skipping append")
        return
    m = out["metadata"]
    lines = [
        "",
        f"## {STUDY} — model-disagreement / epistemic-uncertainty Kelly discounting "
        "(from XRES-035 sub-model collapse)",
        f"- **{out['verdict']['label']}** (confidence {out['verdict']['confidence']}) — "
        f"{out['verdict']['statement']}",
        f"- Data: `{m['n_historical_oos_legs']}` real-vig OOS legs / "
        f"`{m['n_historical_oos_days']}` ET dates (Nov-28/29 excluded, "
        f"0 synthetic-ask ROI rows, 0 translated_main_fair ROI rows) + "
        f"`{out['f3_coverage'].get('n_legs_final')}` real-Kalshi-ask F3 legs; "
        f"H29 sub-25x cut={out['h29_sub25x_cut'].get('cut_median')} "
        f"(SLQ-028 ref {out['h29_sub25x_cut'].get('slq028_sub25_cut_median')}).",
        f"- Counterargument: R²_full={out['counterargument']['collinearity_r2_full']} "
        f"(partial p(1-p)={out['counterargument']['collinearity_r2_partial_dispersion']}, "
        f"partial spread={out['counterargument']['collinearity_r2_partial_spread']}, "
        f"Spearman(σ,p(1-p))={out['counterargument']['spearman_sigma_vs_disp']}); "
        f"C3/C4-vs-0.25×Kelly: BH q≤0.05 "
        f"{out['counterargument']['n_vs_C1_significant_after_BH']} and Holm "
        f"{out['counterargument']['n_vs_C1_significant_after_BH_Holm']} of "
        f"{out['multiplicity']['n_tests']} full-family tests "
        f"(scoped intervention family Holm≤0.05 "
        f"{out['multiplicity']['restricted_C3_C4_family']['n_holm_le_0_05']}/"
        f"{out['multiplicity']['restricted_C3_C4_family']['n_tests']}), "
        f"{out['counterargument']['n_C3_C4_significant_cells_exceeding_2x_delta_control']} "
        f"of them also clear >2×Δ_control (XRES-033) → "
        f"**{out['counterargument']['verdict_on_counterargument']}**.",
        f"- Bootstrap: paired circular {m['block_days']}-day blocks, B={m['B_boot']}, "
        f"path={m['path_len_slates']} slates, B0∈{m['B0_list']}, discrete $1 bankrolls; "
        f"maker simulator run with `claim=false` (no maker ROI/EDGE claim). "
        f"→ `{out['artifacts']['md']}`",
        "",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines))
    log(f"appended {len(lines)-2} lines to MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
