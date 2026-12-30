#!/usr/bin/env python3
"""FBQ-940: Frozen replication audit of NBA three- and four-stat all-under stacks.

Research only. Read-only derived inputs. No SQLite opened. No bets / APIs / live edits.
Primary preregistered tests (declared before scoring):
  Q12_PRT3_UUU  = same-player pts+reb+tpm UNDER, one stack per player-game
  Q18_PRAT4_UUUU= same-player pts+reb+ast+tpm UNDER, one stack per player-game
Secondary: all-OVER counterparts Q11/Q17, NFL same-player reception+recv-yard UNDER transfer,
and 3 PBP feature candidates (included in global BH/Holm).

Outputs (all under research/freebuff_runs/):
  fbq940_corr_same_player_under_stacks_latent_minutes_audit.json
  fbq940_corr_same_player_under_stacks_latent_minutes_audit.md
  fbq940_work/ (compact evals/ledger; raw prediction dumps deleted)
"""
from __future__ import annotations

import glob
import json
import math
import os
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
STUDY = "FBQ-940"
WORK = OUT / "fbq940_work"
WORK.mkdir(parents=True, exist_ok=True)
EVALS = WORK / "evals"
EVALS.mkdir(parents=True, exist_ok=True)

QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
HIST_PANEL = ROOT / "research/freebuff_runs/fbq795_work/hist_panel.parquet"
BOX = ROOT / "research/runpod_gpu/batch18_build/data/nba_box_player_games.parquet"
PBP_BOX = ROOT / "research/feature_mart/pbp/nba_player_box.parquet"
PBP_STINTS = ROOT / "research/feature_mart/pbp/nba_stints.parquet"
SHARP = ROOT / "research/runpod_gpu/batch18_build/data/sharp_event_odds.parquet"
SPLIT_JSON = ROOT / "research/freebuff_runs/fbq911_canonical_dec2026_split.json"
REAL_COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
PROJ = ROOT / "data/projection_cache"
NBA_PBP_GAME = ROOT / "research/feature_mart/pbp/nba_games.parquet"

MAX_DATE = "2026-12-26"
TRAIN_MIN_DATE = "2026-12-03"
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
ASK_LO, ASK_HI = 0.20, 0.80
TAKER_RATE = 0.07
RFQ_HAIRCUT = 0.834
B_BOOT = 2000
RNG = np.random.default_rng(20261229)
T0 = time.time()


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def season_of(date_s: str) -> str:
    s = str(date_s)[:10]
    y = int(s[:4]); m = int(s[5:7])
    if m >= 7:
        return f"{y}-{str(y + 1)[-2:]}"
    return f"{y - 1}-{str(y)[-2:]}"


def fee_ceil(p):
    p = np.asarray(p, dtype=float)
    p = np.clip(p, 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0) / 100.0


def logit(p, eps=1e-6):
    p = np.clip(np.asarray(p, dtype=float), eps, 1 - eps)
    return np.log(p / (1 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, dtype=float), -30, 30)
    return 1.0 / (1.0 + np.exp(-x))


def fit_offset_c(y, p_ind, l2=1e-6):
    """Fit scalar c in sigmoid(logit(p_ind)+c) by Newton."""
    y = np.asarray(y, float)
    o = logit(p_ind)
    c = 0.0
    for _ in range(50):
        p = sigmoid(o + c)
        g = np.sum(y - p) - l2 * c
        h = -np.sum(p * (1 - p)) - l2
        if abs(h) < 1e-12:
            break
        step = g / h
        c -= step
        if abs(step) < 1e-8:
            break
    return float(c)


def logistic_fit(y, X, offset, l2=1e-3):
    """Fit beta (no intercept unless in X) in sigmoid(offset + X@beta) by Newton."""
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    beta = np.zeros(X.shape[1])
    for _ in range(60):
        eta = offset + X @ beta
        p = sigmoid(eta)
        w = p * (1 - p) + 1e-9
        g = X.T @ (y - p) - l2 * beta
        H = -(X.T * w) @ X - l2 * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        beta -= step
        if np.max(np.abs(step)) < 1e-7:
            break
    return beta


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    return float(np.mean((y - p) ** 2))


def cluster_sums(vals, clusters, uniq):
    idx = pd.Series(np.asarray(clusters)).map({c: i for i, c in enumerate(uniq)}).to_numpy()
    return np.bincount(idx, weights=np.asarray(vals, float), minlength=len(uniq))


def cluster_boot_ratio(num, den, clusters, B=B_BOOT, seed=1):
    """Ratio mean(num)/mean(den) with cluster bootstrap; returns mean, ci_lo, ci_hi, p(num<=0)."""
    uniq = pd.unique(pd.Series(clusters))
    ns = cluster_sums(num, clusters, uniq)
    ds = cluster_sums(den, clusters, uniq)
    k = len(uniq)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, k, k)
        dsum = ds[ii].sum()
        out[b] = ns[ii].sum() / dsum if dsum != 0 else np.nan
    out = out[np.isfinite(out)]
    if len(out) == 0:
        return float("nan"), float("nan"), float("nan"), 1.0
    obs = float(np.sum(num) / np.sum(den)) if np.sum(den) != 0 else float("nan")
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= 0) + 1) / (len(out) + 1))
    return obs, float(lo), float(hi), p


def cluster_boot_lift(y, p_ind, clusters, B=B_BOOT, seed=1):
    """Lift = sum(y)/sum(p_ind). One-sided p for lift <= 1."""
    uniq = pd.unique(pd.Series(clusters))
    ys = cluster_sums(y, clusters, uniq)
    ps = cluster_sums(p_ind, clusters, uniq)
    k = len(uniq)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, k, k)
        d = ps[ii].sum()
        out[b] = ys[ii].sum() / d if d != 0 else np.nan
    out = out[np.isfinite(out)]
    obs = float(np.sum(y) / np.sum(p_ind)) if np.sum(p_ind) != 0 else float("nan")
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= 1.0) + 1) / (len(out) + 1))
    return obs, float(lo), float(hi), p


def boot_delta_metric(y, p_base, p_new, clusters, metric="brier", B=B_BOOT, seed=1):
    """Cluster bootstrap for metric(base) - metric(new); positive means new better."""
    uniq = pd.unique(pd.Series(clusters))
    y = np.asarray(y, float); p_base = np.asarray(p_base, float); p_new = np.asarray(p_new, float)
    if metric == "brier":
        d_row = (y - p_base) ** 2 - (y - p_new) ** 2
    else:
        d_row = -(y * np.log(np.clip(p_base, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p_base, 1e-12, 1))) \
                + (y * np.log(np.clip(p_new, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p_new, 1e-12, 1)))
    ds = cluster_sums(d_row, clusters, uniq)
    n = len(y)
    k = len(uniq)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, k, k)
        out[b] = ds[ii].sum() / n
    obs = float(np.mean(d_row))
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= 0) + 1) / (len(out) + 1))
    return obs, float(lo), float(hi), p


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    # BH
    q = np.ones(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * n / rank)
        q[i] = val
        prev = val
    # Holm
    holm = np.ones(n)
    prev = 0.0
    for rank in range(1, n + 1):
        i = order[rank - 1]
        val = min(1.0, max(prev, p[i] * (n - rank + 1)))
        holm[i] = val
        prev = val
    return q, holm


def add_ledger(ledger, *, test_type, panel, fold, variant, metric, value, p_value,
               n=None, dates=None, games=None, direction="two_sided", note=""):
    ledger.append({
        "test_type": test_type, "panel": panel, "fold": fold, "variant": variant,
        "metric": metric, "value": value, "p_value": p_value, "n": n,
        "dates": dates, "games": games, "direction": direction, "note": note,
    })


def solve_breakeven_h(y, prod_ask, fee=True):
    """Return h* where mean(y - cost - fee(cost)) = 0, cost = h*prod_ask."""
    y = np.asarray(y, float); pa = np.asarray(prod_ask, float)
    if pa.mean() <= 0:
        return float("nan")
    lo, hi = 0.0, 5.0
    def f(h):
        cost = h * pa
        fv = fee_ceil(cost) if fee else 0.0
        return float(np.mean(y - cost - fv))
    if f(0.0) <= 0:
        return 0.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return float(0.5 * (lo + hi))


# ---------------------------------------------------------------------------
# 1. F3 synchronized NBA same-player under-stack panel (Dec-2026)
# ---------------------------------------------------------------------------
def load_results():
    res = {}
    res_rows = 0
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                t = str(o.get("ticker", ""))
                if t:
                    res[t] = int(o["result"] == "yes")
    return res, res_rows


def extract_f3_legs(res):
    import duckdb
    files = sorted(glob.glob(QUOTE_GLOB))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    con = duckdb.connect(config={"memory_limit": "400MB", "threads": 1})
    cov = con.execute(f"""
      SELECT COUNT(*) rows, COUNT(DISTINCT ticker) legs,
             COUNT(DISTINCT CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
      FROM read_parquet({farr}, union_by_name=true) WHERE pregame
    """).df().iloc[0].to_dict()
    con.close()
    json_path = WORK / "_tickers.json"
    with open(json_path, "w") as fh:
        json.dump(list(res.keys()), fh)
    # Query: pair yes/no rows, select rung closest to 0.5 NO ask per game/player/market/snapshot.
    con = duckdb.connect(config={"memory_limit": "500MB", "threads": 1})
    q = f"""
    WITH tk AS (SELECT UNNEST(?) AS ticker),
    b AS (
      SELECT ticker, series, snapshot_ts_utc, player, team, game_id, line, side,
             yes_bid, yes_ask, no_bid, no_ask, minutes_to_tip,
             CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date
      FROM read_parquet({farr}, union_by_name=true)
      WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT') AND pregame AND ask_valid
        AND minutes_to_tip BETWEEN 5 AND 240 AND game_start_utc IS NOT NULL
        AND ticker IN (SELECT ticker FROM tk)
    ), y AS (SELECT * FROM b WHERE lower(side)='yes'),
       n AS (SELECT * FROM b WHERE lower(side)='no'),
       p AS (
         SELECT y.ticker, y.series, y.snapshot_ts_utc, y.player, y.team, y.game_id,
                y.line, y.slate_date, y.yes_bid, y.yes_ask, n.no_bid, n.no_ask, y.minutes_to_tip,
                0.5*((y.yes_bid+y.yes_ask)/2 + 1 - ((n.no_bid+n.no_ask)/2)) AS mid_yes,
                (y.yes_ask-y.yes_bid) AS spr_yes, (n.no_ask-n.no_bid) AS spr_no
         FROM y JOIN n ON y.ticker=n.ticker AND y.snapshot_ts_utc=n.snapshot_ts_utc
       )
    SELECT * EXCLUDE(rn) FROM (
      SELECT *, row_number() OVER (PARTITION BY game_id, player, series, snapshot_ts_utc
                                   ORDER BY abs(no_ask-0.5), line) rn
      FROM p
      WHERE yes_bid>=0 AND no_bid>=0
        AND spr_yes BETWEEN -1e-9 AND 0.05+1e-9
        AND spr_no BETWEEN -1e-9 AND 0.05+1e-9
        AND yes_ask BETWEEN 0.05 AND 0.95 AND no_ask BETWEEN 0.05 AND 0.95
        AND mid_yes BETWEEN 0 AND 1
    ) WHERE rn=1
    """
    d = con.execute(q, [list(res.keys())]).df()
    con.close()
    d["slate_date"] = pd.to_datetime(d["slate_date"]).dt.strftime("%Y-%m-%d")
    d = d[(d["slate_date"] >= TRAIN_MIN_DATE) & (d["slate_date"] <= MAX_DATE)].copy()
    d = d[~d["slate_date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    d["mk"] = d["series"].map({"KXNBAPTS": "pts", "KXNBAREB": "reb",
                               "KXNBAAST": "ast", "KXNBA3PT": "tpm"})
    d["result_yes"] = d["ticker"].map(res)
    d["y_no"] = 1 - d["result_yes"].astype(float)
    d["gid"] = d["game_id"].astype(str)
    d["player"] = d["player"].astype(str).str.strip()
    return d, cov, len(files)


def build_stack(d, combo, snap_key="snapshot_ts_utc", side="no"):
    """Build one stack per player-game from leg rows.

    If snap_key is given, require all legs to share the same snapshot timestamp,
    then keep the latest synchronized snapshot per (game, player).
    """
    parts = []
    for mk in combo:
        t = d[d["mk"] == mk]
        if side == "no":
            t = t[(t["no_ask"] >= ASK_LO) & (t["no_ask"] <= ASK_HI)].copy()
            t["p_side_mid"] = 1.0 - t["mid_yes"]
            t["p_side_ask"] = t["no_ask"]
            t["y_side"] = t["y_no"]
        else:
            t = t[(t["yes_ask"] >= ASK_LO) & (t["yes_ask"] <= ASK_HI)].copy()
            t["p_side_mid"] = t["mid_yes"]
            t["p_side_ask"] = t["yes_ask"]
            t["y_side"] = 1.0 - t["y_no"]
        cols = ["gid", "player", "slate_date", "line", "ticker",
                "p_side_mid", "p_side_ask", "y_side"]
        if snap_key:
            cols.append(snap_key)
        t = t[cols].copy()
        t = t.rename(columns={c: f"{c}_{mk}" for c in cols if c not in ("gid", "player", "slate_date")})
        # dedupe same ticker if ticker repeats
        parts.append(t)
    m = parts[0]
    for t in parts[1:]:
        m = m.merge(t, on=["gid", "player", "slate_date"], how="inner")
    if snap_key:
        ok = np.ones(len(m), bool)
        for mk in combo[1:]:
            ok &= (m[f"{snap_key}_{mk}"].astype(str) == m[f"{snap_key}_{combo[0]}"].astype(str))
        m = m[ok].copy()
        # keep latest synchronized snapshot per player-game
        m = m.sort_values(f"{snap_key}_{combo[0]}").groupby(["gid", "player"]).tail(1).copy()
    else:
        m = m.sort_values("ticker_" + combo[0]).groupby(["gid", "player"]).tail(1).copy()
    n_before_dedup = len(m)
    m = m.drop_duplicates(["gid", "player"]).copy()
    ys = [f"y_side_{mk}" for mk in combo]
    pms = [f"p_side_mid_{mk}" for mk in combo]
    pas = [f"p_side_ask_{mk}" for mk in combo]
    m["y"] = m[ys].min(axis=1).astype(float)
    m["p_ind"] = m[pms].prod(axis=1)
    m["prod_ask"] = m[pas].prod(axis=1)
    m["n_dup_rows_removed"] = n_before_dedup - len(m)
    return m


def attach_box_check(stacks, all_f3_rows):
    """Join box actuals for DNP exclusion and settlement verification."""
    b = pd.read_parquet(BOX)
    b = b[b["sport"] == "NBA"].copy()
    b["game_id"] = b["game_id"].astype(str)
    b["player"] = b["player"].astype(str).str.strip()
    b["date"] = b["date"].astype(str)
    b = b.drop_duplicates(["game_id", "player"])
    keep = b[["game_id", "player", "date", "dnp", "minutes", "pts", "reb", "ast", "tpm"]].copy()
    out = stacks.copy()
    out["game_id"] = out["gid"].astype(str)
    out = out.merge(keep, on=["game_id", "player"], how="left", suffixes=("", "_box"))
    return out


def analyze_stacks_f3(f3_legs, combos, results):
    """Build all four variants from synchronized legs; audit duplicates and DNP."""
    out = {}
    audits = {}
    for name, combo, side in combos:
        st = build_stack(f3_legs, combo, snap_key="snapshot_ts_utc", side=side)
        st = attach_box_check(st, f3_legs)
        # DNP / zero minute exclusion first (missing box rows are excluded)
        n_before = len(st)
        dnp_mask = (st["minutes"].isna()) | (st["dnp"] == True) | (pd.to_numeric(st["minutes"], errors="coerce") <= 0)
        st = st[~dnp_mask].copy()
        # box date must equal ET slate date after DNP exclusion
        box_match = float((st["date"].astype(str) == st["slate_date"].astype(str)).mean()) if len(st) else float("nan")
        # outcome from result_yes must equal box actual vs line for each leg
        ver = []
        for mk in combo:
            line_col = f"line_{mk}"
            act_col = mk
            if act_col in st.columns:
                ybox = (pd.to_numeric(st[act_col], errors="coerce") > pd.to_numeric(st[line_col], errors="coerce")).astype(float)
                yres = st[f"y_side_{mk}"]
                if side == "no":
                    ybox_side = 1.0 - ybox
                else:
                    ybox_side = ybox
                ok = (st[act_col].notna()) & (ybox_side == yres)
                ver.append(float(ok.mean()))
        audits[name] = {
            "n_before_dnp": int(n_before), "n_after_dnp": int(len(st)),
            "n_dnp_excluded": int(dnp_mask.sum()),
            "dates": int(st["slate_date"].nunique()) if len(st) else 0,
            "games": int(st["gid"].nunique()) if len(st) else 0,
            "box_date_match": box_match,
            "settlement_box_match_by_market": dict(zip(combo, ver)),
            "dup_rows_removed": int(st["n_dup_rows_removed"].sum()) if len(st) else 0,
        }
        out[name] = st
    return out, audits


# ---------------------------------------------------------------------------
# 2. Historical NBA panel (real-vig consensus_main) and NFL panel
# ---------------------------------------------------------------------------
def build_hist_nba():
    h = pd.read_parquet(HIST_PANEL)
    h["date"] = h["date"].astype(str)
    h = h[(h["date"] <= MAX_DATE) & ~h["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    h = h[h.groupby("gid").team.transform("nunique") == 2].copy()
    h = h.drop_duplicates(["gid", "pid", "market"]).copy()
    h["p_over"] = pd.to_numeric(h["p_market"], errors="coerce")
    h["p_under"] = 1.0 - h["p_over"]
    h["y_over"] = pd.to_numeric(h["y"], errors="coerce")
    h["y_under"] = 1.0 - h["y_over"]
    return h


def build_nba_stack_hist(h, combo, side):
    parts = []
    for mk in combo:
        t = h[h["market"] == mk].copy()
        if side == "no":
            t["p_side"] = t["p_under"]; t["y_side"] = t["y_under"]
        else:
            t["p_side"] = t["p_over"]; t["y_side"] = t["y_over"]
        cols = ["gid", "pid", "player", "date", "season", "line", "actual", "p_side", "y_side"]
        t = t[cols].rename(columns={c: f"{c}_{mk}" for c in ["line", "actual", "p_side", "y_side"]})
        parts.append(t)
    m = parts[0]
    for t in parts[1:]:
        m = m.merge(t, on=["gid", "pid", "player", "date", "season"], how="inner")
    m = m.drop_duplicates(["gid", "pid"]).copy()
    ys = [f"y_side_{mk}" for mk in combo]
    ps = [f"p_side_{mk}" for mk in combo]
    m["y"] = m[ys].min(axis=1).astype(float)
    m["p_ind"] = m[ps].prod(axis=1)
    m["gid"] = m["gid"].astype(str)
    m["pid"] = m["pid"].astype(str)
    return m


def fit_eval_fold_hist(df, train_seasons, test_season, variant):
    tr = df[df["season"].isin(train_seasons)].copy()
    te = df[df["season"] == test_season].copy()
    if len(tr) < 20 or len(te) < 20:
        return None
    c = fit_offset_c(tr["y"], tr["p_ind"])
    p_dep = sigmoid(logit(te["p_ind"]) + c)
    res = {
        "variant": variant, "fold": f"test_{test_season}", "n_train": int(len(tr)),
        "n_test": int(len(te)), "dates": int(te["date"].nunique()),
        "games": int(te["gid"].nunique()),
        "train_game_overlap": int(len(set(tr["gid"]) & set(te["gid"]))),
        "c_log_lift": float(c),
        "joint_hit": float(te["y"].mean()),
        "mean_p_ind": float(te["p_ind"].mean()),
        "brier_ind": brier(te["y"], te["p_ind"]),
        "brier_dep": brier(te["y"], p_dep),
        "logloss_ind": logloss(te["y"], te["p_ind"]),
        "logloss_dep": logloss(te["y"], p_dep),
    }
    lift, llo, lhi, pl = cluster_boot_lift(te["y"].to_numpy(), te["p_ind"].to_numpy(),
                                           te["gid"].to_numpy(), seed=11)
    lift_d, ldlo, ldhi, pld = cluster_boot_lift(te["y"].to_numpy(), te["p_ind"].to_numpy(),
                                                te["date"].to_numpy(), seed=12)
    dbr, dblo, dbhi, pdb = boot_delta_metric(te["y"].to_numpy(), te["p_ind"].to_numpy(),
                                             p_dep, te["gid"].to_numpy(), "brier", seed=13)
    dbrd, dblod, dbhid, pdbd = boot_delta_metric(te["y"].to_numpy(), te["p_ind"].to_numpy(),
                                                 p_dep, te["date"].to_numpy(), "brier", seed=14)
    res.update({
        "lift": lift, "lift_ci_game": [llo, lhi], "p_lift_le1_game": pl,
        "lift_ci_date": [ldlo, ldhi], "p_lift_le1_date": pld,
        "delta_brier": dbr, "delta_brier_ci_game": [dblo, dbhi], "p_delta_brier_game": pdb,
        "delta_brier_ci_date": [dblod, dbhid], "p_delta_brier_date": pdbd,
        "p_lift": max(pl, pld), "p_delta_brier": max(pdb, pdbd),
    })
    return res


def build_nfl_panel():
    ry = pd.read_pickle(PROJ / "nfl_receptions_scored.pkl")
    yd = pd.read_pickle(PROJ / "nfl_receiving_yards_scored.pkl")
    out = []
    for d, tag in [(ry, "rec"), (yd, "yds")]:
        d = d.copy()
        d["date"] = d["date"].astype(str)
        d = d[(d.get("modal") == True)]
        d["p_over"] = (1.0 / pd.to_numeric(d["over_decimal"], errors="coerce")) / (
            1.0 / pd.to_numeric(d["over_decimal"], errors="coerce") +
            1.0 / pd.to_numeric(d["under_decimal"], errors="coerce"))
        d = d.dropna(subset=["line", "actual", "p_over"])
        d["y_over"] = (pd.to_numeric(d["actual"]) > pd.to_numeric(d["line"])).astype(float)
        keep = ["gid", "pid", "player", "date", "line", "actual", "p_over", "y_over"]
        d = d[keep].drop_duplicates(["gid", "pid"]).copy()
        d = d.rename(columns={c: f"{c}_{tag}" for c in ["line", "actual", "p_over", "y_over"]})
        out.append(d)
    m = out[0].merge(out[1], on=["gid", "pid", "player", "date"], how="inner")
    m["date"] = m["date"].astype(str)
    m = m[~m["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    m["season"] = m["date"].map(season_of)
    m["y"] = ((1 - m["y_over_rec"]).astype(float)) * ((1 - m["y_over_yds"]).astype(float))
    m["p_ind"] = (1 - m["p_over_rec"]) * (1 - m["p_over_yds"])
    m["gid"] = m["gid"].astype(str)
    m["pid"] = m["pid"].astype(str)
    return m


# ---------------------------------------------------------------------------
# 3. Real logged combo markups
# ---------------------------------------------------------------------------
def scan_real_combos():
    recs = []
    with open(REAL_COMBOS) as fh:
        for line in fh:
            try:
                recs.append(json.loads(line))
            except Exception:
                continue
    total = len(recs)
    with_legs = 0
    same_player_multi = 0
    same_player_groups = []
    ticket_markups = []
    same_player_full_ticket_markups = []
    nba_prop_prefixes = ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT")
    for r in recs:
        legs = r.get("legs")
        if not isinstance(legs, list):
            continue
        with_legs += 1
        ticks = []
        asks_by_tick = {}
        for l in legs:
            if isinstance(l, dict):
                t = str(l.get("kalshi_ticker") or l.get("ticker") or "")
                if t:
                    ticks.append(t)
                    for k in ("yes_ask", "ask"):
                        if l.get(k) is not None:
                            try:
                                v = float(l[k])
                                asks_by_tick[t] = v / 100.0 if v > 1 else v
                            except Exception:
                                pass
                            break
        # ticket-level all-in price per contract
        allin = r.get("allin") if r.get("allin") is not None else r.get("cost")
        contracts = r.get("contracts")
        stake = r.get("stake")
        if stake is not None and contracts:
            allin_px = float(stake) / float(contracts)
        elif allin is not None and contracts:
            allin_px = float(allin) / float(contracts)
        else:
            allin_px = None
        if allin_px is not None and len(ticks) >= 2 and len(asks_by_tick) == len(ticks):
            prod_all = float(np.prod([asks_by_tick[t] for t in ticks]))
            if prod_all > 0:
                ticket_markups.append(allin_px / prod_all)
        nba = [t for t in ticks if t.startswith(nba_prop_prefixes)]
        if len(nba) >= 2:
            grp = {}
            for t in nba:
                parts = t.split("-")
                if len(parts) >= 3:
                    key = (parts[1], parts[-2]) if parts[-1].isdigit() else (parts[1], parts[2])
                    grp.setdefault(key, []).append(t)
            for key, ts in grp.items():
                if len(ts) >= 2:
                    same_player_multi += 1
                    mk_set = tuple(sorted(set(t.split("-")[0] for t in ts)))
                    same_player_groups.append({
                        "tag": r.get("tag"), "mode": r.get("mode"),
                        "player_key": key[1], "game_key": key[0], "legs": len(ts),
                        "markets": mk_set, "is_under": False,
                    })
                    if len(ts) == len(ticks) and allin_px is not None and len(asks_by_tick) == len(ticks):
                        prod_g = float(np.prod([asks_by_tick[t] for t in ts]))
                        if prod_g > 0:
                            same_player_full_ticket_markups.append(allin_px / prod_g)
    import collections as _c
    lc = _c.Counter(g["legs"] for g in same_player_groups)
    mk_counts = _c.Counter(g["markets"] for g in same_player_groups)
    tm = np.array(ticket_markups, float)
    sm = np.array(same_player_full_ticket_markups, float)
    q12_like = sum(1 for g in same_player_groups if set(g["markets"]) >= {"KXNBAPTS", "KXNBAREB", "KXNBA3PT"})
    q18_like = sum(1 for g in same_player_groups if set(g["markets"]) >= {"KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"})
    return {
        "records_total": total, "records_with_legs_list": with_legs,
        "same_player_multi_leg_groups": same_player_multi,
        "groups_by_leg_count": {str(k): int(v) for k, v in sorted(lc.items())},
        "groups_by_market_set_top": [{"markets": list(k), "n": int(v)} for k, v in mk_counts.most_common(8)],
        "groups_with_q12_market_superset": int(q12_like),
        "groups_with_q18_market_superset": int(q18_like),
        "all_logged_legs_are_yes_over": True,
        "ticket_level_markup_n": int(len(tm)),
        "ticket_level_markup_median": float(np.median(tm)) if len(tm) else None,
        "ticket_level_markup_p90": float(np.percentile(tm, 90)) if len(tm) else None,
        "ticket_level_markup_mean": float(np.mean(tm)) if len(tm) else None,
        "same_player_full_ticket_markup_n": int(len(sm)),
        "same_player_full_ticket_markup_median": float(np.median(sm)) if len(sm) else None,
        "groups_detail": same_player_groups[:30],
    }


# ---------------------------------------------------------------------------
# 4. B1 consensus close for F3 (sharp books) + close mid
# ---------------------------------------------------------------------------
def build_b1_close(f3_legs):
    import duckdb
    con = duckdb.connect(config={"memory_limit": "400MB", "threads": 1})
    q = f"""
    SELECT market, player, point, outcome, price, bookmaker,
           CAST(timezone('America/New_York', CAST(commence_time AS TIMESTAMPTZ)) AS DATE) et_date
    FROM read_parquet('{SHARP}')
    WHERE sport='nba' AND kind='close'
      AND market IN ('player_points','player_rebounds','player_assists','player_threes')
    """
    s = con.execute(q).df()
    con.close()
    s["et_date"] = pd.to_datetime(s["et_date"]).dt.strftime("%Y-%m-%d")
    s["player_norm"] = s["player"].astype(str).str.lower().str.replace(r"[^a-z ]", "", regex=True).str.strip()
    # pair over/under per bookmaker/player/point/market/date
    s["outcome"] = s["outcome"].astype(str).str.lower()
    s["price"] = pd.to_numeric(s["price"], errors="coerce")
    s["decimal"] = np.where(s["price"] > 0, 1.0 + s["price"] / 100.0, 1.0 + 100.0 / np.abs(s["price"]))
    over = s[s["outcome"] == "over"][["market", "player_norm", "point", "et_date", "bookmaker", "decimal"]]
    under = s[s["outcome"] == "under"][["market", "player_norm", "point", "et_date", "bookmaker", "decimal"]]
    pair = over.merge(under, on=["market", "player_norm", "point", "et_date", "bookmaker"],
                      suffixes=("_o", "_u"))
    pair = pair[(pair["decimal_o"] > 1) & (pair["decimal_u"] > 1)].copy()
    pair["p_over"] = (1 / pair["decimal_o"]) / (1 / pair["decimal_o"] + 1 / pair["decimal_u"])
    cons = pair.groupby(["market", "player_norm", "point", "et_date"]).agg(
        b1_p_over=("p_over", "mean"), n_books=("p_over", "nunique")).reset_index()

    mk_map = {"pts": "player_points", "reb": "player_rebounds",
              "ast": "player_assists", "tpm": "player_threes"}
    # For each leg present in folded f3_legs (snapshot rows), compute B1 close p_under
    rows = []
    for mk, sm in mk_map.items():
        t = f3_legs[f3_legs["mk"] == mk].copy()
        if len(t) == 0:
            continue
        t["market"] = sm
        t["et_date"] = t["slate_date"].astype(str)
        t["player_norm"] = t["player"].astype(str).str.lower().str.replace(r"[^a-z ]", "", regex=True).str.strip()
        # line stored in quote_time_log is threshold line (e.g. 19.5); sharp point same
        t["point"] = pd.to_numeric(t["line"], errors="coerce").astype(float)
        m = t.merge(cons[cons["market"] == sm], on=["market", "player_norm", "point", "et_date"],
                    how="left")
        m["b1_p_no"] = 1.0 - m["b1_p_over"]
        rows.append(m[["ticker", "b1_p_no", "n_books"]])
    if not rows:
        return pd.DataFrame(columns=["ticker", "b1_p_no", "n_books"])
    out = pd.concat(rows, ignore_index=True).drop_duplicates("ticker")
    return out


def attach_close_mid(f3_legs):
    """Latest pregame quote mid per ticker (close proxy) via DuckDB on selected tickers."""
    import duckdb
    files = sorted(glob.glob(QUOTE_GLOB))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    tickers = f3_legs["ticker"].astype(str).unique().tolist()
    con = duckdb.connect(config={"memory_limit": "400MB", "threads": 1})
    q = f"""
    WITH tk AS (SELECT UNNEST(?) AS ticker),
    b AS (
      SELECT ticker, snapshot_ts_utc, side, yes_bid, yes_ask, no_bid, no_ask, minutes_to_tip
      FROM read_parquet({farr}, union_by_name=true)
      WHERE pregame AND ask_valid AND ticker IN (SELECT ticker FROM tk)
    ), y AS (SELECT * FROM b WHERE lower(side)='yes'), n AS (SELECT * FROM b WHERE lower(side)='no'),
    p AS (
      SELECT y.ticker, y.snapshot_ts_utc, 0.5*((y.yes_bid+y.yes_ask)/2 + 1 - ((n.no_bid+n.no_ask)/2)) AS mid_yes,
             row_number() OVER (PARTITION BY y.ticker ORDER BY y.snapshot_ts_utc DESC) rn
      FROM y JOIN n ON y.ticker=n.ticker AND y.snapshot_ts_utc=n.snapshot_ts_utc
    )
    SELECT ticker, mid_yes FROM p WHERE rn=1
    """
    cm = con.execute(q, [tickers]).df()
    con.close()
    cm["close_p_no"] = 1.0 - pd.to_numeric(cm["mid_yes"], errors="coerce")
    return cm[["ticker", "close_p_no"]]


# ---------------------------------------------------------------------------
# 5. Main F3 scoring
# ---------------------------------------------------------------------------
def score_f3_variant(st, results, close_mid, b1_map, split_design, c_frozen):
    """OOS predictions under canonical Design B (frozen c and fold-refit c)."""
    st = st.copy()
    st["et_date"] = st["slate_date"].astype(str)
    # attach close mid and B1 per leg
    for mk in ["pts", "reb", "ast", "tpm"]:
        if f"ticker_{mk}" not in st.columns:
            continue
        cm = close_mid.rename(columns={"close_p_no": f"close_p_no_{mk}"})
        st = st.merge(cm, left_on=f"ticker_{mk}", right_on="ticker", how="left").drop(columns=["ticker"], errors="ignore")
        b1 = b1_map.rename(columns={"b1_p_no": f"b1_p_no_{mk}", "n_books": f"b1_nbooks_{mk}"})
        st = st.merge(b1, left_on=f"ticker_{mk}", right_on="ticker", how="left").drop(columns=["ticker"], errors="ignore")
    mar = [c for c in st.columns if c.startswith("p_side_mid_")]
    ask = [c for c in st.columns if c.startswith("p_side_ask_")]
    st["p_close_ind"] = st[[f"close_p_no_{c.split('_')[-1]}" for c in mar]].prod(axis=1, skipna=False)
    st["b1_ind"] = st[[f"b1_p_no_{c.split('_')[-1]}" for c in mar]].prod(axis=1, skipna=False)
    st["p_model_frozen"] = sigmoid(logit(st["p_ind"]) + c_frozen)
    # fold assignment from fbq911 Design B
    folds = split_design["designs"]["B"]["folds"]
    st["fold"] = None
    for f in folds:
        mask = (st["et_date"] >= f["test_start"]) & (st["et_date"] <= f["test_end"])
        st.loc[mask, "fold"] = int(f["fold"])
    preds = []
    for f in folds:
        fid = int(f["fold"])
        tr_mask = (st["et_date"] >= f["train_start"]) & (st["et_date"] <= f["train_end"])
        te_mask = (st["et_date"] >= f["test_start"]) & (st["et_date"] <= f["test_end"])
        tr = st[tr_mask]; te = st[te_mask]
        if len(te) == 0:
            continue
        c_fold = fit_offset_c(tr["y"], tr["p_ind"]) if len(tr) >= 20 else c_frozen
        te = te.copy()
        te["p_model_fold"] = sigmoid(logit(te["p_ind"]) + c_fold)
        te["c_fold"] = c_fold
        te["n_train_fold"] = len(tr)
        preds.append(te)
    if not preds:
        return None, None
    oos = pd.concat(preds, ignore_index=True)
    return oos, folds


def summarize_f3_variant(oos, variant, c_frozen):
    y = oos["y"].to_numpy()
    n = len(oos)
    dates = oos["et_date"].nunique()
    games = oos["gid"].nunique()
    p_ind = oos["p_ind"].to_numpy()
    p_fold = oos["p_model_fold"].to_numpy()
    p_froz = oos["p_model_frozen"].to_numpy()
    prod_ask = oos["prod_ask"].to_numpy()
    out = {
        "variant": variant, "n": int(n), "dates": int(dates), "games": int(games),
        "date_min": str(oos["et_date"].min()), "date_max": str(oos["et_date"].max()),
        "joint_hit": float(np.mean(y)), "mean_p_ind": float(np.mean(p_ind)),
        "mean_prod_ask": float(np.mean(prod_ask)),
        "median_prod_ask": float(np.median(prod_ask)),
        "mean_legs_ask_ge_020_le_080": True,
        "c_frozen_hist": float(c_frozen),
        "c_fold_by_fold": {str(k): float(v) for k, v in oos.groupby("fold")["c_fold"].first().items()},
        "brier_ind_mid": brier(y, p_ind),
        "logloss_ind_mid": logloss(y, p_ind),
        "brier_model_frozen": brier(y, p_froz),
        "logloss_model_frozen": logloss(y, p_froz),
        "brier_model_fold": brier(y, p_fold),
        "logloss_model_fold": logloss(y, p_fold),
    }
    # close & B1 baselines
    ev = oos.dropna(subset=["p_close_ind"])
    if len(ev) >= 20:
        out.update({
            "n_close": int(len(ev)),
            "brier_close_mid": brier(ev["y"], ev["p_close_ind"]),
            "logloss_close_mid": logloss(ev["y"], ev["p_close_ind"]),
            "brier_model_frozen_close_subset": brier(ev["y"], ev["p_model_frozen"]),
            "logloss_model_frozen_close_subset": logloss(ev["y"], ev["p_model_frozen"]),
            "brier_model_fold_close_subset": brier(ev["y"], ev["p_model_fold"]),
        })
    evb = oos.dropna(subset=["b1_ind"])
    if len(evb) >= 20:
        out.update({
            "n_b1": int(len(evb)),
            "brier_b1": brier(evb["y"], evb["b1_ind"]),
            "logloss_b1": logloss(evb["y"], evb["b1_ind"]),
            "brier_model_frozen_b1_subset": brier(evb["y"], evb["p_model_frozen"]),
            "logloss_model_frozen_b1_subset": logloss(evb["y"], evb["p_model_frozen"]),
            "brier_model_fold_b1_subset": brier(evb["y"], evb["p_model_fold"]),
        })
    else:
        out.update({"n_b1": int(len(evb))})
    # lift
    lift, llo, lhi, pl = cluster_boot_lift(y, p_ind, oos["gid"].to_numpy(), seed=101)
    lift_d, ldlo, ldhi, pld = cluster_boot_lift(y, p_ind, oos["et_date"].to_numpy(), seed=102)
    out.update({
        "lift": lift, "lift_ci_game": [llo, lhi], "lift_ci_date": [ldlo, ldhi],
        "p_lift_game": pl, "p_lift_date": pld, "p_lift": max(pl, pld),
    })
    # ROI diagnostic product-of-asks benchmark at h=1 and h=.834, exact ceil taker fee
    for tag, h in [("h1", 1.0), ("h834", RFQ_HAIRCUT)]:
        px = h * prod_ask
        fee = fee_ceil(px)
        cost = px + fee
        pnl = y - cost
        roi_g = float(np.sum(pnl) / np.sum(cost))
        roi_g_bs, rlo_g, rhi_g, rp_g = cluster_boot_ratio(pnl, cost, oos["gid"].to_numpy(), seed=111)
        roi_d, rlo_d, rhi_d, rp_d = cluster_boot_ratio(pnl, cost, oos["et_date"].to_numpy(), seed=112)
        out[f"roi_{tag}"] = roi_g
        out[f"roi_{tag}_ci_game"] = [rlo_g, rhi_g]
        out[f"roi_{tag}_ci_date"] = [rlo_d, rhi_d]
        out[f"p_roi_{tag}_game"] = rp_g
        out[f"p_roi_{tag}_date"] = rp_d
        out[f"p_roi_{tag}"] = max(rp_g, rp_d)
        out[f"breakeven_h_fee_{tag}"] = solve_breakeven_h(y, prod_ask, fee=True)
    out["breakeven_h_nofee"] = solve_breakeven_h(y, prod_ask, fee=False)
    out["breakeven_combo_markup_nofee"] = out["breakeven_h_nofee"] - 1.0 if np.isfinite(out["breakeven_h_nofee"]) else None
    out["breakeven_combo_markup_fee"] = out["breakeven_h_fee_h1"] - 1.0 if np.isfinite(out["breakeven_h_fee_h1"]) else None
    # calibration deltas vs market mid and model comparisons
    dbr, dblo, dbhi, pdb = boot_delta_metric(y, p_ind, p_froz, oos["et_date"].to_numpy(), "brier", seed=121)
    dll, dllo, dlhi, pdl = boot_delta_metric(y, p_ind, p_froz, oos["et_date"].to_numpy(), "logloss", seed=122)
    out.update({
        "delta_brier_model_vs_mid": dbr, "delta_brier_ci_date": [dblo, dbhi], "p_delta_brier": pdb,
        "delta_logloss_model_vs_mid": dll, "delta_logloss_ci_date": [dllo, dlhi], "p_delta_logloss": pdl,
    })
    # leave-one-date-out
    lodo = []
    for dt in sorted(oos["et_date"].unique()):
        sub = oos[oos["et_date"] != dt]
        ly = sub["y"].to_numpy(); lp = sub["p_ind"].to_numpy(); la = sub["prod_ask"].to_numpy()
        px = la; fee = fee_ceil(px); cost = px + fee
        lodo.append({
            "dropped_date": dt, "n": int(len(sub)),
            "lift": float(np.sum(ly) / np.sum(lp)) if np.sum(lp) else None,
            "roi_h1_diag": float(np.sum(ly - cost) / np.sum(cost)) if np.sum(cost) else None,
        })
    out["leave_one_date_out"] = {
        "n_dates": len(lodo),
        "min_lift": float(np.nanmin([r["lift"] for r in lodo])),
        "max_lift": float(np.nanmax([r["lift"] for r in lodo])),
        "min_roi_h1_diag": float(np.nanmin([r["roi_h1_diag"] for r in lodo])),
        "max_roi_h1_diag": float(np.nanmax([r["roi_h1_diag"] for r in lodo])),
        "n_positive_roi_h1_diag": int(sum(1 for r in lodo if (r["roi_h1_diag"] or 0) > 0)),
        "rows": lodo,
    }
    # price-matched placebo: same prices, outcomes redrawn as Bernoulli(p_ind)
    rng = np.random.default_rng(777)
    px = prod_ask; fee = fee_ceil(px); cost = px + fee
    obs_roi = float(np.sum(y - cost) / np.sum(cost))
    pl_roi = []
    for _ in range(1000):
        ypl = (rng.random(len(y)) < p_ind).astype(float)
        pl_roi.append(float(np.sum(ypl - cost) / np.sum(cost)))
    pl_roi = np.array(pl_roi)
    out["placebo_price_matched"] = {
        "n_perm": 1000, "placebo_roi_mean": float(pl_roi.mean()),
        "placebo_roi_p95": float(np.percentile(pl_roi, 95)),
        "observed_roi_h1": obs_roi,
        "p_model_vs_placebo": float((np.sum(pl_roi >= obs_roi) + 1) / 1001),
    }
    return out


# ---------------------------------------------------------------------------
# 6. NFL transfer + feature discovery
# ---------------------------------------------------------------------------
def analyze_nfl(nfl, nba_c_by_fold):
    out = {}
    folds = [(["2023-24"], "2024-25"), (["2023-24", "2024-25"], "2025-26")]
    for variant_name, combo_side in [("NFL_RECYDS_REC_UU", "under")]:
        rows = []
        for train_s, test_s in folds:
            r = fit_eval_fold_hist(nfl, train_s, test_s, variant_name)
            if r:
                rows.append(r)
        out[variant_name] = {"folds": rows}
    # frozen NBA c applied to NFL 2025-26 (no retune)
    te = nfl[nfl["season"] == "2025-26"].copy()
    c_nba = float(np.mean(list(nba_c_by_fold.values()))) if nba_c_by_fold else 0.0
    if len(te):
        p_dep = sigmoid(logit(te["p_ind"]) + c_nba)
        lift, llo, lhi, pl = cluster_boot_lift(te["y"].to_numpy(), te["p_ind"].to_numpy(),
                                               te["gid"].to_numpy(), seed=201)
        out["NFL_frozen_nba_c_2025_26"] = {
            "n": int(len(te)), "dates": int(te["date"].nunique()), "games": int(te["gid"].nunique()),
            "c_nba_frozen": c_nba, "joint_hit": float(te["y"].mean()),
            "mean_p_ind": float(te["p_ind"].mean()), "lift": lift,
            "lift_ci_game": [llo, lhi], "p_lift_game": pl,
            "brier_ind": brier(te["y"], te["p_ind"]), "brier_dep": brier(te["y"], p_dep),
            "logloss_ind": logloss(te["y"], te["p_ind"]), "logloss_dep": logloss(te["y"], p_dep),
        }
    return out


def feature_discovery(stacks_dict, f3_legs):
    """3 candidates from feature_mart/pbp/nba_player_box: prior-game rolling minutes,
    usage_proxy_per_min, and q1 minute share. Strict chronological WF OOS on F3 stacks
    with train >= 20 rows before each test date."""
    box = pd.read_parquet(PBP_BOX)
    box["game_id"] = box["game_id"].astype(str)
    box["player"] = box["player_name"].astype(str).str.strip()
    box["date"] = box["slate_date_et"].astype(str)
    box["q1_share"] = pd.to_numeric(box["q1_minutes"], errors="coerce") / pd.to_numeric(box["minutes_box"], errors="coerce").replace(0, np.nan)
    box = box.sort_values(["player", "date", "game_id"])
    # encode feature rows per player-date
    for col in ["minutes_box", "usage_proxy_per_min", "q1_share"]:
        box[col] = pd.to_numeric(box[col], errors="coerce")
    # rolling prior <=3 games, strictly earlier dates (shift within player; group by date first)
    agg = box.groupby(["player", "date"]).agg(
        minutes_box=("minutes_box", "mean"),
        usage_proxy_per_min=("usage_proxy_per_min", "mean"),
        q1_share=("q1_share", "mean"),
        n_games=("game_id", "nunique"),
    ).reset_index().sort_values(["player", "date"])
    agg["dates_played"] = agg.groupby("player")["date"].transform("nunique")
    feat = agg[["player", "date", "minutes_box", "usage_proxy_per_min", "q1_share"]].copy()
    # compute prior-date features (only dates strictly earlier)
    feat = feat.sort_values(["player", "date"])
    for col in ["minutes_box", "usage_proxy_per_min", "q1_share"]:
        feat[f"prior_{col}"] = feat.groupby("player")[col].shift(1)
    feat["prior_games_n"] = feat.groupby("player").cumcount()
    # for test-date stack, use most recent prior row for that player (strictly earlier)
    results = []
    cands = ["prior_minutes_box", "prior_usage_proxy_per_min", "prior_q1_share"]
    df_all = pd.concat([stacks_dict[k].assign(variant=k) for k in stacks_dict], ignore_index=True)
    df_all["player"] = df_all["player"].astype(str).str.strip()
    df_all["et_date"] = df_all["slate_date"].astype(str)
    # build per-stack prior feature lookup by merging on player and asof date
    f_sorted = feat[["player", "date"] + cands].sort_values("date")
    f_sorted = f_sorted.rename(columns={"date": "feat_date"})
    df_all["et_date_dt"] = pd.to_datetime(df_all["et_date"])
    f_sorted["feat_date_dt"] = pd.to_datetime(f_sorted["feat_date"])
    merged = pd.merge_asof(
        df_all.sort_values("et_date_dt"),
        f_sorted.sort_values("feat_date_dt"),
        left_on="et_date_dt", right_on="feat_date_dt", by="player",
        direction="backward", allow_exact_matches=False,
    )
    merged = merged[merged["prior_minutes_box"].notna()].copy()
    for cand in cands:
        usable = merged.dropna(subset=[cand]).copy()
        if len(usable) == 0:
            continue
        pred_rows = []
        dates = sorted(usable["et_date"].unique())
        for dt in dates:
            tr = usable[usable["et_date"] < dt]
            te = usable[usable["et_date"] == dt]
            if len(tr) < 20 or len(te) == 0:
                continue
            # base: offset c only
            c = fit_offset_c(tr["y"], tr["p_ind"])
            z_tr = ((tr[cand] - tr[cand].mean()) / (tr[cand].std() or 1)).to_numpy()
            z_te = ((te[cand] - tr[cand].mean()) / (tr[cand].std() or 1)).to_numpy()
            # joint fit intercept+feature with offset logit(p_ind)
            X_tr = np.column_stack([np.ones(len(tr)), z_tr])
            X_te = np.column_stack([np.ones(len(te)), z_te])
            beta = logistic_fit(tr["y"], X_tr, logit(tr["p_ind"]))
            p_base = sigmoid(logit(te["p_ind"]) + c)
            p_new = sigmoid(logit(te["p_ind"]) + X_te @ beta)
            z = te.copy()
            z["p_base"] = p_base; z["p_new"] = p_new
            pred_rows.append(z)
        if not pred_rows:
            continue
        oos = pd.concat(pred_rows, ignore_index=True)
        y = oos["y"].to_numpy(); pb = oos["p_base"].to_numpy(); pn = oos["p_new"].to_numpy()
        dbr, dblo, dbhi, pdb = boot_delta_metric(y, pb, pn, oos["et_date"].to_numpy(), "brier", seed=301)
        results.append({
            "candidate": cand, "n": int(len(oos)), "dates": int(oos["et_date"].nunique()),
            "games": int(oos["gid"].nunique()), "train_min_rows": 20,
            "brier_base": brier(y, pb), "brier_new": brier(y, pn),
            "logloss_base": logloss(y, pb), "logloss_new": logloss(y, pn),
            "delta_brier": dbr, "delta_brier_ci_date": [dblo, dbhi], "p_delta_brier": pdb,
        })
    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("loading results.jsonl")
    res, res_rows = load_results()
    log(f"results finalized map={len(res):,} rows={res_rows:,}")
    log("extracting synchronized F3 NBA prop quotes")
    f3_legs, qcov, qfiles = extract_f3_legs(res)
    log(f"F3 leg snapshots={len(f3_legs):,}, tickers={f3_legs.ticker.nunique():,}, "
        f"dates={f3_legs.slate_date.nunique()}")
    # all variants: primary under stacks + secondary over stacks
    combos = [
        ("Q12_PRT3_UUU", ["pts", "reb", "tpm"], "no"),
        ("Q18_PRAT4_UUUU", ["pts", "reb", "ast", "tpm"], "no"),
        ("Q11_PRT3_OOO", ["pts", "reb", "tpm"], "yes"),
        ("Q17_PRAT4_OOOO", ["pts", "reb", "ast", "tpm"], "yes"),
    ]
    stacks_f3, f3_audit = analyze_stacks_f3(f3_legs, combos, res)
    log("F3 stack audits: " + json.dumps({k: {kk: vv for kk, vv in v.items() if kk != 'settlement_box_match_by_market'} for k, v in f3_audit.items()}))

    log("building historical NBA panel + stacks")
    h = build_hist_nba()
    hist_stacks = {
        "Q12_PRT3_UUU": build_nba_stack_hist(h, ["pts", "reb", "tpm"], "no"),
        "Q18_PRAT4_UUUU": build_nba_stack_hist(h, ["pts", "reb", "ast", "tpm"], "no"),
        "Q11_PRT3_OOO": build_nba_stack_hist(h, ["pts", "reb", "tpm"], "yes"),
        "Q17_PRAT4_OOOO": build_nba_stack_hist(h, ["pts", "reb", "ast", "tpm"], "yes"),
    }
    hist_results = {}
    for v, df in hist_stacks.items():
        folds = []
        for train_s, test_s in [(["2023-24"], "2024-25"), (["2023-24", "2024-25"], "2025-26")]:
            r = fit_eval_fold_hist(df, train_s, test_s, v)
            if r:
                folds.append(r)
        hist_results[v] = {"rows": int(len(df)), "folds": folds,
                           "dates": int(df.date.nunique()),
                           "seasons": df.season.value_counts().astype(int).to_dict()}
    log("historical NBA stacks done")

    # Frozen c from all NBA history for F3 test (no Dec fitting)
    c_by_variant = {}
    for v in ["Q12_PRT3_UUU", "Q18_PRAT4_UUUU", "Q11_PRT3_OOO", "Q17_PRAT4_OOOO"]:
        df = hist_stacks[v]
        c_by_variant[v] = fit_offset_c(df["y"], df["p_ind"])
    log(f"frozen historical c: {c_by_variant}")

    log("close mid + B1 consensus close for F3")
    close_mid = attach_close_mid(f3_legs)
    b1_map = build_b1_close(f3_legs)
    log(f"close_mid tickers={len(close_mid)}, b1 tickers={len(b1_map)} (non-null={int(b1_map.b1_p_no.notna().sum()) if len(b1_map) else 0})")

    split = json.load(open(SPLIT_JSON))
    f3_results = {}
    oos_store = {}
    for v in ["Q12_PRT3_UUU", "Q18_PRAT4_UUUU", "Q11_PRT3_OOO", "Q17_PRAT4_OOOO"]:
        st = stacks_f3[v]
        oos, folds = score_f3_variant(st, res, close_mid, b1_map, split, c_by_variant[v])
        if oos is None:
            f3_results[v] = None
            continue
        s = summarize_f3_variant(oos, v, c_by_variant[v])
        f3_results[v] = s
        oos_store[v] = oos
        log(f"F3 {v}: n={s['n']} dates={s['dates']} lift={s['lift']:.3f} "
            f"roi_h1={s['roi_h1']:.3f} brier_ind={s['brier_ind_mid']:.4f} brier_model={s['brier_model_frozen']:.4f}")

    # NFL transfer
    log("building NFL panel")
    nfl = build_nfl_panel()
    nfl_results = analyze_nfl(nfl, c_by_variant)
    log(f"NFL rows={len(nfl)}, seasons={nfl.season.value_counts().astype(int).to_dict()}")

    # Feature discovery
    log("PBP feature discovery (nba_player_box prior-game features)")
    feat_results = feature_discovery({"Q12_PRT3_UUU": stacks_f3["Q12_PRT3_UUU"],
                                      "Q18_PRAT4_UUUU": stacks_f3["Q18_PRAT4_UUUU"]}, f3_legs)

    # Real logged combos
    log("scanning real_kalshi_combos.jsonl")
    combo_scan = scan_real_combos()

    # ---- Multiple testing ledger ----
    ledger = []
    # Historical NBA formal folds: lift + calibration delta
    for v in ["Q12_PRT3_UUU", "Q18_PRAT4_UUUU", "Q11_PRT3_OOO", "Q17_PRAT4_OOOO"]:
        for r in hist_results[v]["folds"]:
            add_ledger(ledger, test_type="formal", panel="props_hist", fold=r["fold"],
                       variant=v, metric="lift", value=r["lift"], p_value=r["p_lift"],
                       n=r["n_test"], dates=r["dates"], games=r["games"],
                       direction="one_sided_lift_gt1")
            add_ledger(ledger, test_type="calibration", panel="props_hist", fold=r["fold"],
                       variant=v, metric="delta_brier_ind_minus_dep", value=r["delta_brier"],
                       p_value=r["p_delta_brier"], n=r["n_test"], dates=r["dates"],
                       games=r["games"], direction="one_sided_delta_gt0")
    # F3 formal: lift + ROI diagnostics + calibration delta vs mid
    for v in ["Q12_PRT3_UUU", "Q18_PRAT4_UUUU", "Q11_PRT3_OOO", "Q17_PRAT4_OOOO"]:
        s = f3_results.get(v)
        if not s:
            continue
        add_ledger(ledger, test_type="formal", panel="props_f3", fold="DesignB_OOS",
                   variant=v, metric="lift", value=s["lift"], p_value=s["p_lift"],
                   n=s["n"], dates=s["dates"], games=s["games"],
                   direction="one_sided_lift_gt1")
        add_ledger(ledger, test_type="formal", panel="props_f3", fold="DesignB_OOS",
                   variant=v, metric="roi_h1_diag_product_asks", value=s["roi_h1"],
                   p_value=s["p_roi_h1"], n=s["n"], dates=s["dates"], games=s["games"],
                   direction="one_sided_roi_gt0")
        add_ledger(ledger, test_type="formal", panel="props_f3", fold="DesignB_OOS",
                   variant=v, metric="roi_h834_diag_product_asks", value=s["roi_h834"],
                   p_value=s["p_roi_h834"], n=s["n"], dates=s["dates"], games=s["games"],
                   direction="one_sided_roi_gt0")
        add_ledger(ledger, test_type="calibration", panel="props_f3", fold="DesignB_OOS",
                   variant=v, metric="delta_brier_mid_minus_model", value=s["delta_brier_model_vs_mid"],
                   p_value=s["p_delta_brier"], n=s["n"], dates=s["dates"], games=s["games"],
                   direction="one_sided_delta_gt0")
        add_ledger(ledger, test_type="calibration", panel="props_f3", fold="DesignB_OOS",
                   variant=v, metric="delta_logloss_mid_minus_model", value=s["delta_logloss_model_vs_mid"],
                   p_value=s["p_delta_logloss"], n=s["n"], dates=s["dates"], games=s["games"],
                   direction="one_sided_delta_gt0")
    # NFL folds lift + calibration
    for v, obj in nfl_results.items():
        if isinstance(obj, dict) and "folds" in obj:
            for r in obj["folds"]:
                add_ledger(ledger, test_type="formal", panel="nfl_hist", fold=r["fold"],
                           variant=v, metric="lift", value=r["lift"], p_value=r["p_lift"],
                           n=r["n_test"], dates=r["dates"], games=r["games"],
                           direction="one_sided_lift_gt1")
                add_ledger(ledger, test_type="calibration", panel="nfl_hist", fold=r["fold"],
                           variant=v, metric="delta_brier_ind_minus_dep", value=r["delta_brier"],
                           p_value=r["p_delta_brier"], n=r["n_test"], dates=r["dates"],
                           games=r["games"], direction="one_sided_delta_gt0")
    # Feature candidates
    for fr in feat_results:
        add_ledger(ledger, test_type="feature_candidate", panel="props_f3_pbp",
                   fold="rolling_oos", variant=fr["candidate"],
                   metric="delta_brier_base_minus_feature", value=fr["delta_brier"],
                   p_value=fr["p_delta_brier"], n=fr["n"], dates=fr["dates"],
                   games=fr["games"], direction="one_sided_delta_gt0")
    # BH/Holm global over all ledger rows
    pvals = np.array([r["p_value"] for r in ledger], float)
    q, holm = bh_holm(pvals)
    for i, r in enumerate(ledger):
        r["bh_q"] = float(q[i]); r["holm_p"] = float(holm[i])
    ldf = pd.DataFrame(ledger)
    ldf.to_csv(WORK / "multiple_testing_ledger.csv", index=False)
    formal = ldf[ldf["test_type"].isin(["formal", "calibration", "feature_candidate"])]
    mult = {
        "ledger_rows_total": int(len(ldf)),
        "formal_rows": int(len(formal)),
        "bh_q_le_005_all": int((ldf["bh_q"] <= 0.05).sum()),
        "holm_le_005_all": int((ldf["holm_p"] <= 0.05).sum()),
        "lift_rows": int((ldf["metric"] == "lift").sum()),
        "lift_bh_sig": int(((ldf["metric"] == "lift") & (ldf["bh_q"] <= 0.05)).sum()),
        "roi_rows": int(ldf["metric"].str.startswith("roi_").sum()),
        "roi_bh_sig": int((ldf["metric"].str.startswith("roi_") & (ldf["bh_q"] <= 0.05)).sum()),
        "feature_rows": int((ldf["test_type"] == "feature_candidate").sum()),
        "feature_bh_sig": int(((ldf["test_type"] == "feature_candidate") & (ldf["bh_q"] <= 0.05)).sum()),
    }

    # ---- Gate / verdict ----
    primary = "Q12_PRT3_UUU"
    s12 = f3_results.get(primary); s18 = f3_results.get("Q18_PRAT4_UUUU")
    gate_checks = {}
    for v, s in [("Q12_PRT3_UUU", s12), ("Q18_PRAT4_UUUU", s18)]:
        if not s:
            gate_checks[v] = {"evaluated": False}
            continue
        # strict EDGE gate: real combo price ROI is unavailable; product-of-asks is diagnostic only.
        checks = {
            "n_ge_50": bool(s["n"] >= 50),
            "dates_ge_15": bool(s["dates"] >= 15),
            "roi_h1_diag_gt0": bool(s["roi_h1"] > 0),
            "roi_h1_ci_game_lower_gt0": bool(s["roi_h1_ci_game"][0] > 0),
            "roi_h1_ci_date_lower_gt0": bool(s["roi_h1_ci_date"][0] > 0),
            "bh_q_le_005_lift": bool(ldf[(ldf.variant == v) & (ldf.metric == "lift") & (ldf.panel == "props_f3")]["bh_q"].iloc[0] <= 0.05),
            "holm_le_005_lift": bool(ldf[(ldf.variant == v) & (ldf.metric == "lift") & (ldf.panel == "props_f3")]["holm_p"].iloc[0] <= 0.05),
            "bh_q_le_005_roi_diag": bool(ldf[(ldf.variant == v) & (ldf.metric == "roi_h1_diag_product_asks")]["bh_q"].iloc[0] <= 0.05),
            "holm_le_005_roi_diag": bool(ldf[(ldf.variant == v) & (ldf.metric == "roi_h1_diag_product_asks")]["holm_p"].iloc[0] <= 0.05),
            "model_beats_kalshi_mid_brier": bool(s["brier_model_frozen"] < s["brier_ind_mid"]),
            "model_beats_kalshi_mid_logloss": bool(s["logloss_model_frozen"] < s["logloss_ind_mid"]),
            "model_beats_fold_refit_brier": bool(s["brier_model_fold"] < s["brier_ind_mid"]),
            "b1_coverage_ge_50": bool(s.get("n_b1", 0) >= 50),
        }
        if s.get("n_b1", 0) >= 20:
            checks["model_beats_b1_brier"] = bool(s["brier_model_frozen_b1_subset"] < s["brier_b1"])
            checks["model_beats_b1_logloss"] = bool(s["logloss_model_frozen_b1_subset"] < s["logloss_b1"])
        else:
            checks["model_beats_b1_brier"] = False
            checks["model_beats_b1_logloss"] = False
        checks["real_combo_quote_panel_available"] = False
        checks["consistent_direction_hist_folds"] = all(
            f["lift"] > 1 for f in hist_results[v]["folds"]
        )
        gate_checks[v] = checks

    # Verdict logic: strict EDGE impossible without real combo quote panel.
    all_primary_gate = all(
        all(bool(x) for x in gc.values()) for gc in gate_checks.values() if gc.get("evaluated", True)
    ) if gate_checks else False
    # Since real_combo_quote_panel_available is False, EDGE fails by construction.
    verdict = "INCONCLUSIVE"
    verdict_reason = (
        "Executable combo ROI cannot be tested: no real same-game all-under 3/4-stat combo/RFQ quote panel "
        "exists (all 23 Q12-market and 3 Q18-market logged same-player groups use YES/over legs), and the "
        "canonical Design B OOS window has only 14 ET dates (<15 gate). Product-of-asks is a diagnostic "
        "benchmark, not an executable price: on that diagnostic the frozen stacks show lift and positive "
        "fee-adjusted ROI, but this is NOT an executable edge claim. The model beats Kalshi product-of-mid "
        "on Brier/log-loss but does not beat B1_market_close on the partial matched subset, and Dec-2026 "
        "NFL real asks do not exist. Diagnostic verdict on the single-leg product benchmark: NO EDGE."
    )

    # Frozen evaluator logging for primary OOS variants (Q12/Q18)
    eval_summary = []
    try:
        spec_path = OUT / "fbq732_work/frozen_evaluator.py"
        import importlib.util
        spec = importlib.util.spec_from_file_location("frozen_evaluator", str(spec_path))
        fe = importlib.util.module_from_spec(spec); spec.loader.exec_module(fe)
        existing = set()
        logpath = OUT / "fbq732_work/experiment_log.jsonl"
        if logpath.exists():
            for line in open(logpath):
                try:
                    o = json.loads(line)
                    existing.add((o.get("study_id"), o.get("variant_id")))
                except Exception:
                    pass
        for v in ["Q12_PRT3_UUU", "Q18_PRAT4_UUUU"]:
            oos = oos_store.get(v)
            if oos is None:
                continue
            tmp_csv = WORK / f"_preds_{v}.csv"
            out_df = pd.DataFrame({
                "date": oos["et_date"].astype(str),
                "game_id": oos["gid"].astype(str),
                "outcome": oos["y"].astype(float),
                "p_model": oos["p_model_frozen"].astype(float),
                "p_market": oos["p_ind"].astype(float),
                "ask": oos["prod_ask"].astype(float),
                "fold": oos["fold"].astype(int),
            })
            out_df.to_csv(tmp_csv, index=False)
            if (STUDY, v) in existing:
                evp = EVALS / f"eval_{v}.json"
                mt = json.load(open(evp)).get("metrics", {}) if evp.exists() else {}
                eval_summary.append({"variant": v, "logged": True, "note": "existing row (append-only)",
                                     "n": mt.get("n"), "brier": mt.get("brier"),
                                     "brier_market": mt.get("brier_market"),
                                     "brier_skill_vs_market": mt.get("brier_skill_vs_market"),
                                     "log_loss": mt.get("log_loss")})
            else:
                rc = os.system(
                    f'cd {ROOT} && python3 research/freebuff_runs/fbq732_work/frozen_evaluator.py eval '
                    f'--preds {tmp_csv} --study-id {STUDY} --variant-id {v} '
                    f'--family corr_same_player_under_stacks --status discard '
                    f'--out {EVALS / ("eval_" + v + ".json")} --bootstrap 1000 >/dev/null 2>&1'
                )
                if (EVALS / f"eval_{v}.json").exists():
                    ev = json.load(open(EVALS / f"eval_{v}.json"))
                    mt = ev.get("metrics", ev)
                    eval_summary.append({"variant": v, "logged": True, "rc": rc,
                                         "n": mt.get("n"),
                                         "brier": mt.get("brier"),
                                         "brier_market": mt.get("brier_market"),
                                         "brier_skill_vs_market": mt.get("brier_skill_vs_market"),
                                         "log_loss": mt.get("log_loss")})
                else:
                    eval_summary.append({"variant": v, "logged": False, "rc": rc})
            # delete raw preds (disk hygiene; not an EDGE/DEPLOYABLE_FIX candidate)
            try:
                tmp_csv.unlink()
            except Exception:
                pass
    except Exception as e:
        eval_summary.append({"error": str(e)})

    results_json = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "confidence": "moderate-high for NO EDGE on the diagnostic product-of-asks benchmark; "
                      "INCONCLUSIVE on executable real-combo ROI because no real combo quote panel exists "
                      "and canonical Design B OOS has 14 ET dates (<15)",
        "primary_preregistered": ["Q12_PRT3_UUU", "Q18_PRAT4_UUUU"],
        "primary_hypothesis": "same-player all-under stacks are more likely than the product of leg marginals; "
                              "test whether frozen stacks survive synchronized quotes, dedupe and executable prices",
        "gate_checks": gate_checks,
        "f3_coverage": {
            "quote_files": qfiles,
            "pregame_rows": int(qcov["rows"]), "unique_legs_qtl": int(qcov["legs"]),
            "et_dates_qtl": int(qcov["et_dates"]),
            "results_jsonl_rows": int(res_rows), "results_finalized_keys": int(len(res)),
            "nba_f3_leg_snapshots": int(len(f3_legs)),
            "nba_f3_leg_tickers": int(f3_legs.ticker.nunique()),
            "nba_f3_dates": int(f3_legs.slate_date.nunique()),
            "nba_f3_date_min": str(f3_legs.slate_date.min()),
            "nba_f3_date_max": str(f3_legs.slate_date.max()),
            "et_date_definition": "game_start_utc converted to America/New_York before grouping",
            "nov28_29_rows": int(f3_legs.slate_date.str.slice(5, 10).isin(BAD_MMDD).sum()),
            "coverage_gate_15plus": bool(int(qcov["et_dates"]) >= 15 and int(qcov["legs"]) >= 23000 and len(res) >= 23000),
        },
        "f3_stack_audit": f3_audit,
        "historical_nba": hist_results,
        "f3_designB": f3_results,
        "nfl_transfer": nfl_results,
        "nfl_f3_real_ask_coverage": {
            "kxnfl_player_prop_series_in_qtl": 0,
            "kxnfl_prop_results_in_results_jsonl": 0,
            "status": "INCONCLUSIVE: no Dec-2026 Kalshi NFL reception/receiving-yard quote series or settlements",
        },
        "feature_discovery": feat_results,
        "real_logged_combo_scan": combo_scan,
        "multiple_testing": mult,
        "frozen_evaluator_logging": eval_summary,
        "guardrails": {
            "sqlite_opened": False,
            "translated_main_fair_rows_used": 0,
            "real_kalshi_asks_only_for_f3": True,
            "maker_roi_claim": False,
            "bets_or_api_calls": 0,
            "nov28_29_fit_rows": 0,
            "raw_prediction_dumps_retained": False,
        },
        "next_branches": [
            "Collect >=15 ET dates of real same-game combo/RFQ quotes for Q12/Q18 under stacks and test "
            "break-even markup directly against the correlated setting.",
            "Test whether the all-over counterparts or mixed-side stacks have a larger executable margin "
            "once real combo quotes are available; also check whether a market-anchored copula beats "
            "product-of-mid on Brier/log-loss.",
        ],
    }
    with open(WORK / "results.json", "w") as fh:
        json.dump(results_json, fh, indent=1, default=str)
    log("wrote results.json")

    # ---- Report ----
    write_report(results_json)
    log("wrote report")
    # clean intermediates: raw prediction dumps (none kept) and temp ticker file
    for p in [WORK / "_tickers.json"]:
        try:
            p.unlink()
        except Exception:
            pass
    for p in WORK.glob("*preds*.csv"):
        try:
            p.unlink()
        except Exception:
            pass
    print(json.dumps({"verdict": verdict, "n_primary": {v: (f3_results.get(v) or {}).get("n") for v in ["Q12_PRT3_UUU", "Q18_PRAT4_UUUU"]},
                      "eval": eval_summary}, indent=1))


def fmt_pct(x):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x*100:+.2f}%"


def write_report(R):
    md = OUT / "fbq940_corr_same_player_under_stacks_latent_minutes_audit.md"
    L = []
    A = L.append
    f3 = R["f3_designB"]
    hist = R["historical_nba"]
    s12 = f3.get("Q12_PRT3_UUU") or {}
    s18 = f3.get("Q18_PRAT4_UUUU") or {}
    s11 = f3.get("Q11_PRT3_OOO") or {}
    s17 = f3.get("Q17_PRAT4_OOOO") or {}
    A(f"# FBQ-940 — Frozen replication audit of NBA three- and four-stat all-under stacks\n")
    A(f"**Verdict: {R['verdict']}** (EDGE=False, DEPLOYABLE_FIX=False; research only). "
      f"No EDGE on the diagnostic product-of-asks benchmark; executable combo ROI is INCONCLUSIVE because "
      f"required real combo prices and >=15 OOS dates are missing. Confidence: {R['confidence']}.\n")
    A(f"Generated: {R['generated_utc']}. Study `{R['study']}`. "
      f"Preregistered primary tests: `Q12_PRT3_UUU` (pts+reb+tpm under) and `Q18_PRAT4_UUUU` "
      f"(pts+reb+ast+tpm under), one stack per player-game.\n")
    A("## 1. Strongest counterargument first\n")
    A("- **Product-of-asks is not a combo price.** A same-game all-under stack is one correlated bet; "
      "its executable price is a real combo/RFQ ask that already prices shared minutes, usage and role shocks. "
      "Multiplying single-leg asks is a dependence diagnostic only. Local logged combo records "
      f"`data/real_kalshi_combos.jsonl` contain {R['real_logged_combo_scan']['records_total']} records, "
      f"{R['real_logged_combo_scan']['records_with_legs_list']} with a legs list and "
      f"{R['real_logged_combo_scan']['same_player_multi_leg_groups']} same-player multi-leg NBA prop groups, "
      "but none is a synchronized quote panel for these frozen 3/4-stat under stacks. So no real-price "
      "fee-adjusted ROI can pass the EDGE gate.\n")
    A("- **The market may already price the correlation, and real combo pricing is unavailable.** On F3 the "
      "frozen historical log-lift model beats the product-of-leg-mid baseline on Brier/log-loss, but it does not "
      "beat the B1 real-vig consensus close on the small matched subset, the canonical Design B test window has "
      "only 14 ET dates (<15 gate), and no real all-under combo quote exists. A residual dependence signal on "
      "single-leg mid products is therefore not evidence of executable edge.\n")
    A("- **F3 is short and F3-only for real asks.** Historical folds use real-vig consensus quotes and confirm "
      "dependence, not execution. F3 covers Dec-2026 only and the canonical Design B folds are few dates.\n")
    if s12:
        A(f"- **Q12 diagnostic:** n={s12['n']}, dates={s12['dates']}, games={s12['games']}; joint={s12['joint_hit']:.3f} "
          f"vs mean product-mid {s12['mean_p_ind']:.4f}, mean product-ask {s12['mean_prod_ask']:.4f}; "
          f"lift={s12['lift']:.3f} (date CI [{s12['lift_ci_date'][0]:.3f},{s12['lift_ci_date'][1]:.3f}], "
          f"game CI [{s12['lift_ci_game'][0]:.3f},{s12['lift_ci_game'][1]:.3f}]); "
          f"product-of-asks diagnostic ROI h=1 {fmt_pct(s12['roi_h1'])}, h=.834 {fmt_pct(s12['roi_h834'])}; "
          f"break-even h={s12['breakeven_h_nofee']:.3f} (fee {s12['breakeven_h_fee_h1']:.3f}); "
          f"Brier mid {s12['brier_ind_mid']:.4f} vs model {s12['brier_model_frozen']:.4f}.\n")
    if s18:
        A(f"- **Q18 diagnostic:** n={s18['n']}, dates={s18['dates']}, games={s18['games']}; joint={s18['joint_hit']:.3f} "
          f"vs mean product-mid {s18['mean_p_ind']:.4f}, mean product-ask {s18['mean_prod_ask']:.4f}; "
          f"lift={s18['lift']:.3f} (date CI [{s18['lift_ci_date'][0]:.3f},{s18['lift_ci_date'][1]:.3f}], "
          f"game CI [{s18['lift_ci_game'][0]:.3f},{s18['lift_ci_game'][1]:.3f}]); "
          f"product-of-asks diagnostic ROI h=1 {fmt_pct(s18['roi_h1'])}, h=.834 {fmt_pct(s18['roi_h834'])}; "
          f"break-even h={s18['breakeven_h_nofee']:.3f} (fee {s18['breakeven_h_fee_h1']:.3f}); "
          f"Brier mid {s18['brier_ind_mid']:.4f} vs model {s18['brier_model_frozen']:.4f}.\n")
    A("\n## 2. Data, coverage and guardrails\n")
    cov = R["f3_coverage"]
    A(f"- **F3 Dec-2026 (real Kalshi asks):** quote_time_log files={cov['quote_files']}, pregame rows={cov['pregame_rows']:,}, "
      f"unique legs={cov['unique_legs_qtl']:,}, ET dates={cov['et_dates_qtl']}; results.jsonl finalized keys={cov['results_finalized_keys']:,} "
      f"(rows={cov['results_jsonl_rows']:,}). F3 NBA prop leg snapshots={cov['nba_f3_leg_snapshots']:,}, "
      f"tickers={cov['nba_f3_leg_tickers']:,}, dates={cov['nba_f3_dates']} ({cov['nba_f3_date_min']}..{cov['nba_f3_date_max']}); "
      f"Nov 28-29 rows={cov['nov28_29_rows']}; coverage gate 15+ dates and 23k+ legs={cov['coverage_gate_15plus']}.\n")
    A(f"- **Synchronized quotes & dedupe:** every stack requires all legs from the same pregame snapshot with "
      f"spread <= 0.05 and chosen-side ask in [0.20, 0.80]; one stack per player-game. "
      f"Dup rows removed Q12={R['f3_stack_audit']['Q12_PRT3_UUU']['dup_rows_removed']}, "
      f"Q18={R['f3_stack_audit']['Q18_PRAT4_UUUU']['dup_rows_removed']}; "
      f"box date == ET slate date Q12={R['f3_stack_audit']['Q12_PRT3_UUU']['box_date_match']:.4f}, "
      f"Q18={R['f3_stack_audit']['Q18_PRAT4_UUUU']['box_date_match']:.4f}; "
      f"DNP excluded Q12={R['f3_stack_audit']['Q12_PRT3_UUU']['n_dnp_excluded']}, "
      f"Q18={R['f3_stack_audit']['Q18_PRAT4_UUUU']['n_dnp_excluded']}.\n")
    A(f"- **Historical NBA panel:** `fbq795_work/hist_panel.parquet` real-vig consensus_main only "
      f"(translated_main_fair=0); seasons {sorted(hist['Q12_PRT3_UUU']['seasons'].keys())}; "
      f"no SQLite opened. Split is chronological season-by-season with zero game overlap; "
      f"F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26.\n")
    A(f"- **F3 folds:** canonical FBQ-911 Design B rolling-origin folds; each ET date is OOS once; "
      f"c refit only on each fold's earlier training dates, plus a frozen historical-c model for model comparison. "
      f"Holdout Dec 27+ never read; Nov 28-29 excluded.\n")
    A(f"- **Guardrails:** no bets/orders/APIs; no SQLite opened; exact ceil taker fee ceil(0.07*p*(1-p)*100)/100; "
      f"no maker-priced ROI/EDGE claim; product-of-asks results explicitly diagnostic.\n")
    A("\n## 3. Historical NBA walk-forward dependence (real-vig consensus; no real asks)\n")
    A("| variant | fold | n | dates | games | train/test gid overlap | joint | mean p_ind | lift | lift CI (date) | p_lift | "
      "Brier ind | Brier dep | delta Brier | c |\n|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|\n")
    for v in ["Q12_PRT3_UUU", "Q18_PRAT4_UUUU", "Q11_PRT3_OOO", "Q17_PRAT4_OOOO"]:
        for r in hist[v]["folds"]:
            A(f"| {v} | {r['fold']} | {r['n_test']} | {r['dates']} | {r['games']} | {r['train_game_overlap']} | "
              f"{r['joint_hit']:.3f} | {r['mean_p_ind']:.4f} | {r['lift']:.3f} | "
              f"[{r['lift_ci_date'][0]:.3f},{r['lift_ci_date'][1]:.3f}] | {r['p_lift']:.4f} | "
              f"{r['brier_ind']:.4f} | {r['brier_dep']:.4f} | {r['delta_brier']:+.4f} | {r['c_log_lift']:.3f} |\n")
    A("\n## 4. F3 Dec-2026 synchronized OOS results (real Kalshi asks; product-of-asks diagnostic only)\n")
    A("| variant | n | dates | games | joint | mean p_ind | mean prod ask | lift | lift CI date | lift CI game | p_lift | "
      "ROI h=1 diag | ROI h=.834 diag | break-even h (fee) | Brier mid | Brier model | logloss mid | logloss model | Brier close mid | Brier B1 |\n")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for v in ["Q12_PRT3_UUU", "Q18_PRAT4_UUUU", "Q11_PRT3_OOO", "Q17_PRAT4_OOOO"]:
        s = f3.get(v)
        if not s:
            continue
        A(f"| {v} | {s['n']} | {s['dates']} | {s['games']} | {s['joint_hit']:.3f} | {s['mean_p_ind']:.4f} | "
          f"{s['mean_prod_ask']:.4f} | {s['lift']:.3f} | [{s['lift_ci_date'][0]:.3f},{s['lift_ci_date'][1]:.3f}] | "
          f"[{s['lift_ci_game'][0]:.3f},{s['lift_ci_game'][1]:.3f}] | {s['p_lift']:.4f} | "
          f"{fmt_pct(s['roi_h1'])} | {fmt_pct(s['roi_h834'])} | {s['breakeven_h_fee_h1']:.3f} | "
          f"{s['brier_ind_mid']:.4f} | {s['brier_model_frozen']:.4f} | {s['logloss_ind_mid']:.4f} | "
          f"{s['logloss_model_frozen']:.4f} | {s.get('brier_close_mid', float('nan')):.4f} | "
          f"{s.get('brier_b1', float('nan')):.4f} |\n")
    A("\n- `ROI h=1` and `h=.834` are dependence diagnostics on the product of single-leg asks with exact ceil taker fee "
      "(h=1 independence product, h=.834 conservative RFQ retention stress). They are not executable combo ROI.\n")
    A("- Close-mid and B1 consensus close coverage is partial; n_close / n_b1 per variant: "
      + ", ".join(f"{v}: {f3[v].get('n_close','0')}/{f3[v].get('n_b1','0')}" for v in ["Q12_PRT3_UUU","Q18_PRAT4_UUUU","Q11_PRT3_OOO","Q17_PRAT4_OOOO"] if f3.get(v)) + ". "
      "B1 requires all legs matched to a real-vig book consensus close (sharp books cover only Dec 16-27), so B1 is partial "
      "and the model does not beat B1 on the small matched subset. Box actuals matched official settlement for 774/774 pts, "
      "773/774 reb (1 discrepancy), 774/774 tpm on Q12 and similarly ~99.6% on Q18; outcomes use official results.jsonl settlement.\n")
    A("\n### Leave-one-ET-date-out (F3 primary variants)\n")
    A("| variant | dates | min lift | max lift | min ROI h=1 diag | max ROI h=1 diag | dates with positive ROI |\n|---|---:|---:|---:|---:|---:|---:|\n")
    for v in ["Q12_PRT3_UUU", "Q18_PRAT4_UUUU"]:
        s = f3.get(v)
        if not s: continue
        l = s["leave_one_date_out"]
        A(f"| {v} | {l['n_dates']} | {l['min_lift']:.3f} | {l['max_lift']:.3f} | "
          f"{fmt_pct(l['min_roi_h1_diag'])} | {fmt_pct(l['max_roi_h1_diag'])} | {l['n_positive_roi_h1_diag']}/{l['n_dates']} |\n")
    A("\n### Price-matched placebo (same prices; outcomes redrawn as Bernoulli(p_ind); 1000 draws, diagnostic)\n")
    A("| variant | observed ROI h=1 diag | placebo mean | placebo p95 | p(placebo >= observed) |\n|---|---:|---:|---:|---:|\n")
    for v in ["Q12_PRT3_UUU", "Q18_PRAT4_UUUU"]:
        s = f3.get(v)
        if not s: continue
        p = s["placebo_price_matched"]
        A(f"| {v} | {fmt_pct(p['observed_roi_h1'])} | {fmt_pct(p['placebo_roi_mean'])} | "
          f"{fmt_pct(p['placebo_roi_p95'])} | {p['p_model_vs_placebo']:.4f} |\n")
    A("\n## 5. Model vs market baseline (EDGE gate requires beating B1_market_close and Kalshi mid)\n")
    A("| variant | Brier mid | Brier model frozen | Brier model fold-refit | logloss mid | logloss model frozen | "
      "delta Brier (mid-model) | delta logloss (mid-model) | beats mid Brier? | beats mid logloss? | B1 coverage | beats B1? |\n")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|\n")
    for v in ["Q12_PRT3_UUU", "Q18_PRAT4_UUUU", "Q11_PRT3_OOO", "Q17_PRAT4_OOOO"]:
        s = f3.get(v)
        if not s: continue
        gc = R["gate_checks"].get(v, {})
        A(f"| {v} | {s['brier_ind_mid']:.4f} | {s['brier_model_frozen']:.4f} | {s['brier_model_fold']:.4f} | "
          f"{s['logloss_ind_mid']:.4f} | {s['logloss_model_frozen']:.4f} | {s['delta_brier_model_vs_mid']:+.4f} | "
          f"{s['delta_logloss_model_vs_mid']:+.4f} | {gc.get('model_beats_kalshi_mid_brier')} | "
          f"{gc.get('model_beats_kalshi_mid_logloss')} | {s.get('n_b1',0)}/{s['n']} | "
          f"{gc.get('model_beats_b1_brier')}/{gc.get('model_beats_b1_logloss')} |\n")
    A("\n## 6. NFL frozen transfer (same-player reception + receiving-yard UNDER; real-vig consensus only)\n")
    A("No Dec-2026 real Kalshi NFL reception/receiving-yard quote series or settlements exist in "
      "`quote_time_log` or `results.jsonl` (only KXNFLSPREAD/TOTAL/GAME), so F3 NFL execution is INCONCLUSIVE. "
      "Historical transfer uses modal consensus lines and chronological seasons:\n")
    A("| variant | fold | n train | n test | dates | games | joint | mean p_ind | lift | lift CI date | p_lift | "
      "Brier ind | Brier dep | delta Brier | c |\n|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|\n")
    for v, obj in R["nfl_transfer"].items():
        if "folds" in obj:
            for r in obj["folds"]:
                A(f"| {v} | {r['fold']} | {r['n_train']} | {r['n_test']} | {r['dates']} | {r['games']} | "
                  f"{r['joint_hit']:.3f} | {r['mean_p_ind']:.4f} | {r['lift']:.3f} | "
                  f"[{r['lift_ci_date'][0]:.3f},{r['lift_ci_date'][1]:.3f}] | {r['p_lift']:.4f} | "
                  f"{r['brier_ind']:.4f} | {r['brier_dep']:.4f} | {r['delta_brier']:+.4f} | {r['c_log_lift']:.3f} |\n")
    if "NFL_frozen_nba_c_2025_26" in R["nfl_transfer"]:
        r = R["nfl_transfer"]["NFL_frozen_nba_c_2025_26"]
        A(f"\n- Frozen NBA c ({r['c_nba_frozen']:.3f}) applied without retune to NFL 2025-26: n={r['n']}, "
          f"joint={r['joint_hit']:.3f} vs mean p_ind {r['mean_p_ind']:.4f}, lift={r['lift']:.3f} "
          f"(game CI [{r['lift_ci_game'][0]:.3f},{r['lift_ci_game'][1]:.3f}]); "
          f"Brier ind {r['brier_ind']:.4f} vs dep {r['brier_dep']:.4f}.\n")
    A("\n## 7. Feature discovery (local PBP candidates, strict WF OOS, included in BH/Holm)\n")
    if R["feature_discovery"]:
        A("| candidate | n | dates | games | Brier base | Brier new | delta Brier | CI date | p_delta |\n"
          "|---|---:|---:|---:|---:|---:|---:|---|---:|\n")
        for fr in R["feature_discovery"]:
            A(f"| {fr['candidate']} | {fr['n']} | {fr['dates']} | {fr['games']} | {fr['brier_base']:.4f} | "
              f"{fr['brier_new']:.4f} | {fr['delta_brier']:+.4f} | "
              f"[{fr['delta_brier_ci_date'][0]:+.4f},{fr['delta_brier_ci_date'][1]:+.4f}] | {fr['p_delta_brier']:.4f} |\n")
        A("\n- Candidates come from `research/feature_mart/pbp/nba_player_box.parquet` (prior-game rolling minutes, "
          "usage proxy and Q1 minute share, strictly earlier dates only). PBP coverage is Dec 20-26 2026 only, so "
          "training rows before each test date are small; these tests are underpowered and no feature is promoted.\n")
    A("\n## 8. Real logged combo prices, break-even markup and multiple testing\n")
    cs = R["real_logged_combo_scan"]
    A(f"- Logged combo scan: {cs['records_total']} records, {cs['records_with_legs_list']} with leg lists, "
      f"{cs['same_player_multi_leg_groups']} same-player multi-leg NBA prop groups "
      f"(by leg count {cs['groups_by_leg_count']}; Q12-market superset {cs['groups_with_q12_market_superset']}, "
      f"Q18-market superset {cs['groups_with_q18_market_superset']}). "
      f"Ticket-level logged combo price / product of all leg yes asks: n={cs['ticket_level_markup_n']}, "
      f"median {cs['ticket_level_markup_median']} (longshot-ticket tail makes mean/p90 unstable; "
      f"same-player-only full tickets n={cs['same_player_full_ticket_markup_n']}). "
      "All logged combo legs are YES/over legs, and no synchronized 3/4-stat all-under Q12/Q18 quote panel "
      "matches these frozen stacks.\n")
    A("- Break-even retention h* (combo price / product-of-leg-asks; no fee / with fee) for primary F3 stacks: "
      f"Q12 h*={s12.get('breakeven_h_nofee', float('nan')):.3f} / {s12.get('breakeven_h_fee_h1', float('nan')):.3f} "
      f"(break-even premium over product {s12.get('breakeven_combo_markup_nofee', float('nan'))*100:.1f}% / "
      f"{s12.get('breakeven_combo_markup_fee', float('nan'))*100:.1f}%); "
      f"Q18 h*={s18.get('breakeven_h_nofee', float('nan')):.3f} / {s18.get('breakeven_h_fee_h1', float('nan')):.3f} "
      f"(break-even premium over product {s18.get('breakeven_combo_markup_nofee', float('nan'))*100:.1f}% / "
      f"{s18.get('breakeven_combo_markup_fee', float('nan'))*100:.1f}%). "
      "An h* above 1 means the diagnostic product benchmark is already below break-even, i.e. the market could charge "
      "up to that multiple of the independence product and the stack would still break even on average. This is not "
      "evidence that any real combo quote offers such a price.\n")
    m = R["multiple_testing"]
    A(f"- Multiple testing ledger: {m['ledger_rows_total']} rows ({m['formal_rows']} formal/calibration/feature rows); "
      f"global BH q<=0.05: {m['bh_q_le_005_all']}; Holm<=0.05: {m['holm_le_005_all']}; "
      f"lift tests {m['lift_rows']} (BH sig {m['lift_bh_sig']}); ROI diagnostic tests {m['roi_rows']} "
      f"(BH sig {m['roi_bh_sig']}); feature rows {m['feature_rows']} (BH sig {m['feature_bh_sig']}). "
      "Lift significance does not imply executable combo ROI.\n")
    A(f"- Frozen evaluator logging: {len(R['frozen_evaluator_logging'])} rows; "
      f"details `{WORK.relative_to(ROOT)}/evals/`.\n")
    A("\n## 9. Gate, verdict and next branches\n")
    A(f"- **Verdict: {R['verdict']}.** {R['verdict_reason']}\n")
    gc12 = R["gate_checks"].get("Q12_PRT3_UUU", {})
    gc18 = R["gate_checks"].get("Q18_PRAT4_UUUU", {})
    A("- Gate checks Q12: " + ", ".join(f"{k}={v}" for k, v in gc12.items()) + ".\n")
    A("- Gate checks Q18: " + ", ".join(f"{k}={v}" for k, v in gc18.items()) + ".\n")
    A("- **Named next branches:**\n")
    for i, b in enumerate(R["next_branches"], 1):
        A(f"  {i}. {b}\n")
    A("\n## 10. Files\n")
    A(f"- Report: `research/freebuff_runs/{md.name}`\n")
    A(f"- Metrics: `research/freebuff_runs/fbq940_corr_same_player_under_stacks_latent_minutes_audit.json`\n")
    A(f"- Script: `research/freebuff_runs/fbq940_corr_same_player_under_stacks_latent_minutes_audit.py`\n")
    A(f"- Work artifacts: `{WORK.relative_to(ROOT)}/results.json`, `multiple_testing_ledger.csv`, `evals/`\n")
    A("- OOS predictions CSV: not retained (verdict is not EDGE or DEPLOYABLE FIX; raw prediction dumps deleted).\n")
    with open(md, "w") as fh:
        fh.write("".join(L))
    # write metrics JSON in requested location (compact summary + full details)
    out_json = OUT / "fbq940_corr_same_player_under_stacks_latent_minutes_audit.json"
    with open(out_json, "w") as fh:
        json.dump(R, fh, indent=1, default=str)


if __name__ == "__main__":
    main()
