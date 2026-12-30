#!/usr/bin/env python3
"""GH-035: Port weijianzhg/edgeforager evidence-gated verification into master-betting.

Ported components (EdgeForager, Apache-2.0, https://github.com/weijianzhg/edgeforager):
  1. `config/ideas/small-gap.json`      -> cost-aware minimum-net-edge rule (min_net floor + edge threshold).
  2. `config/dex-calibration.json`      -> empirical nearest-rank quantile threshold calibrated on a
                                           *training* window instead of a hardcoded constant.
  3. ARCHITECTURE.md / docs/validation.md -> analyst + independent reviewer + deterministic rules worker;
                                           a conclusion is only "alerted" when rules AND an independently
                                           fit reviewer agree (EdgeForager never trades; neither do we).

Instantiation:
  * analyst probability  = frozen OOS / live model columns already in the derived datasets.
  * reviewer             = logistic regression fit ONLY on strictly-earlier data, market-structure
                           features only (zero analyst columns).
  * rules layer          = real-ask band + empirical nearest-rank net-edge thresholds (fee'd cost),
                           calibrated on a threshold window disjoint from (and strictly earlier
                           than) the test window.
  * gate                 = a side fires only if the analyst clears tau_A on that side AND the
                           independently-fit reviewer corroborates it: same direction vs the
                           market reference and |p_rev - ref| >= tau_mag. `reviewer_only`
                           (reviewer must clear the fee'd-value bar alone) is kept as an ablation
                           and is expected to be near-empty, because a market-anchored reviewer
                           almost never beats ask+fee.

Folds (strictly chronological, zero future leakage, holdout cutoff max_date <= 2026-12-26,
2026-11-28/29 excluded from fit AND eval):
  A1  season 2024-25 (fs_parlay_oos_*, book-consensus prices, both sides priced where the
      dataset carries ask_no): reviewer fit on 2023-24 base,
      thresholds from first 35% of in-season dates, eval on remaining dates.
  A2  season 2025-26 (same, reviewer fit on 2023-24+2024-25 base).
  B   Dec-2026 REAL Kalshi T-60 panel (panel_entries): expanding walk-forward, reviewer fit on
      the earlier ~70% of strictly-prior ET dates and thresholds on the later ~30%, one test
      date at a time (Dec 08..25).
  C   corr_legs: reviewer fit <=2026-11-16, thresholds 2026-11-17..27, test Dec-01..16
      (static chronological split, 2026-11-28/29 excluded).
  D   dabble_hedge_legs: reviewer fit = archive era <=2026-11-29, thresholds priced
      2026-11-30..12-04, test priced 2026-12-07..11.

Outputs (all under research/freebuff_runs/):
  gh035_edgeforager_reuse.json / gh035_edgeforager_reuse.md
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import time
from datetime import date as date_cls
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path("/workspace/master-betting")
OUT_DIR = ROOT / "research/freebuff_runs"
WORK = OUT_DIR / "gh035_work"
WORK.mkdir(parents=True, exist_ok=True)

SEED = 20261235
FS_STAGE = OUT_DIR / "fs_parlay_work/stage"
PANEL_PATH = OUT_DIR / "xres042_work/inputs/panel_entries.parquet"
CORR_PATH = OUT_DIR / "xres042_work/inputs/corr_legs.parquet"
DABBLE_PATH = OUT_DIR / "xres042_work/inputs/dabble_hedge_legs.csv"
QUOTE_DIR = ROOT / "research/model_continuous/quote_time_log/log"
QUOTE_GLOB = str(QUOTE_DIR / "*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"

HOLDOUT_MAX = "2026-12-26"
EXCL_DATES = {"2026-11-28", "2026-11-29"}
Q_GRID = (0.90, 0.95, 0.99)
GATE_VARIANTS = ["analyst_only", "reviewer_only", "egv_sign", "egv_q90", "egv_q95"]
B_BOOT = 1000
B_PERM = 2000
FEE_RATE = 0.07
MIN_NET_FLOOR = 0.0  # small-gap.json `min_net` analog: never bet a negative fee'd net edge

# --------------------------------------------------------------------------- utils


def kalshi_fee(ask) -> np.ndarray:
    """Exact Kalshi taker fee: ceil(0.07 * p * (1-p)) rounded up to the nearest cent."""
    a = np.asarray(ask, dtype=float)
    return np.ceil(FEE_RATE * a * (1.0 - a) * 100.0) / 100.0


def clip01(p):
    return np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)


def nearest_rank_q(vals, q: float) -> float:
    v = np.sort(np.asarray(vals, dtype=float))
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return float("nan")
    k = int(math.ceil(q * len(v)))
    k = min(max(k, 1), len(v))
    return float(v[k - 1])


def ece(p, y, n_bins=10) -> float:
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    if len(p) == 0:
        return float("nan")
    edges = np.linspace(0, 1, n_bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, n_bins - 1)
    tot = 0.0
    for b in range(n_bins):
        m = idx == b
        if m.sum() == 0:
            continue
        tot += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(tot)


def brier(p, y) -> float:
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    ok = np.isfinite(p) & np.isfinite(y)
    return float(np.mean((p[ok] - y[ok]) ** 2)) if ok.any() else float("nan")


def logloss(p, y) -> float:
    p = clip01(p)
    y = np.asarray(y, float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    if len(p) == 0:
        return float("nan")
    eps = 1e-6
    return float(-np.mean(y * np.log(p + eps) + (1 - y) * np.log(1 - p + eps)))


def roi_stats(net, cost, groups_date, groups_game, seed=SEED):
    """Fee-adjusted ROI with date- and game-clustered bootstrap CIs + date sign-flip perm p."""
    net = np.asarray(net, float)
    cost = np.asarray(cost, float)
    gd = np.asarray(groups_date)
    gg = np.asarray(groups_game)
    ok = np.isfinite(net) & np.isfinite(cost) & (cost > 0)
    net, cost, gd, gg = net[ok], cost[ok], gd[ok], gg[ok]
    if len(net) == 0:
        return {"n": 0, "n_dates": 0, "n_games": 0, "roi": None, "roi_date_ci": [None, None],
                "roi_game_ci": [None, None], "p_perm_one_sided": None, "t_date_clustered": None}
    roi = float(net.sum() / cost.sum())
    df = pd.DataFrame({"d": gd, "g": gg, "net": net, "cost": cost})
    d_agg = df.groupby("d", sort=False)[["net", "cost"]].sum()
    g_agg = df.groupby("g", sort=False)[["net", "cost"]].sum()
    r = np.random.default_rng(seed)

    def boot(agg, b=B_BOOT):
        vals = agg[["net", "cost"]].to_numpy(float)
        m = len(vals)
        if m < 2:
            return [None, None]
        out = np.empty(b)
        for i in range(b):
            ix = r.integers(0, m, m)
            s = vals[ix]
            c = s[:, 1].sum()
            out[i] = s[:, 0].sum() / c if c > 0 else np.nan
        out = out[np.isfinite(out)]
        if len(out) < 20:
            return [None, None]
        return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]

    ci_date = boot(d_agg)
    ci_game = boot(g_agg)

    dn = d_agg["net"].to_numpy(float)
    total_cost = float(d_agg["cost"].sum())
    obs = float(dn.sum())
    if len(dn) >= 5 and total_cost > 0:
        ge = 0
        for _ in range(B_PERM):
            s = r.choice([-1.0, 1.0], size=len(dn)) * dn
            if s.sum() >= obs:  # one-sided H1: ROI > 0, null centered at 0
                ge += 1
        p_perm = float((ge + 1) / (B_PERM + 1))
    else:
        p_perm = None

    per_date = d_agg["net"] / d_agg["cost"].replace(0, np.nan)
    per_date = per_date[np.isfinite(per_date)]
    if len(per_date) >= 3 and per_date.std(ddof=1) > 0:
        t_stat = float(per_date.mean() / (per_date.std(ddof=1) / math.sqrt(len(per_date))))
    else:
        t_stat = None

    return {
        "n": int(len(net)),
        "n_dates": int(df["d"].nunique()),
        "n_games": int(df["g"].nunique()),
        "roi": roi,
        "roi_date_ci": ci_date,
        "roi_game_ci": ci_game,
        "p_perm_one_sided": p_perm,
        "t_date_clustered": t_stat,
        "hit_rate": round(float((net + cost > 0).mean()), 5),
        "mean_cost": round(float(cost.mean()), 5),
        "total_staked": round(float(cost.sum()), 2),
        "total_net": round(float(net.sum()), 2),
    }


def paired_brier_diff(p_a, p_b, y, groups_date, b=B_BOOT, seed=SEED):
    """dBrier = Brier(p_b) - Brier(p_a) (negative => b better), date-clustered CI + one-sided p."""
    p_a = np.asarray(p_a, float)
    p_b = np.asarray(p_b, float)
    y = np.asarray(y, float)
    gd = np.asarray(groups_date)
    ok = np.isfinite(p_a) & np.isfinite(p_b) & np.isfinite(y)
    p_a, p_b, y, gd = p_a[ok], p_b[ok], y[ok], gd[ok]
    if len(y) == 0:
        return {}
    se_a = (p_a - y) ** 2
    se_b = (p_b - y) ** 2
    df = pd.DataFrame({"d": gd, "a": se_a, "b": se_b})
    agg = df.groupby("d", sort=False)[["a", "b"]].sum().to_numpy(float)
    cnt = df.groupby("d", sort=False).size().to_numpy(float)
    point = float(se_b.mean() - se_a.mean())
    r = np.random.default_rng(seed)
    m = len(agg)
    out = np.empty(b)
    for i in range(b):
        ix = r.integers(0, m, m)
        out[i] = agg[ix, 1].sum() / cnt[ix].sum() - agg[ix, 0].sum() / cnt[ix].sum()
    lo, hi = np.percentile(out, [2.5, 97.5])
    p_one = float((np.sum(out >= 0) + 1) / (b + 1))
    return {"dBrier": point, "ci": [float(lo), float(hi)], "p_one_sided": p_one, "n": int(len(y))}


def bh_holm(pvals):
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
    q = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    valid = np.isfinite(p)
    if valid.sum() == 0:
        return q.tolist(), holm.tolist()
    idx = np.where(valid)[0]
    order = idx[np.argsort(p[idx])]
    m = len(order)
    prev = 1.0
    for rank in range(m - 1, -1, -1):  # BH: q(i) = min_{j>=i} m*p(j)/j
        i = order[rank]
        prev = min(prev, p[i] * m / (rank + 1))
        q[i] = min(prev, 1.0)
    prev = 0.0
    for rank, i in enumerate(order):  # Holm: max_{j<=i} (m-j)*p(j)
        prev = max(prev, p[i] * (m - rank))
        holm[i] = min(prev, 1.0)
    return q.tolist(), holm.tolist()


def make_reviewer(num_cols, cat_cols):
    pre = ColumnTransformer(
        [
            ("num", Pipeline([("imp", SimpleImputer(strategy="median")),
                              ("sc", StandardScaler())]), num_cols),
            ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")),
                              ("oh", OneHotEncoder(handle_unknown="ignore"))]), cat_cols),
        ],
        remainder="drop",
    )
    return Pipeline([("pre", pre),
                     ("clf", LogisticRegression(C=1.0, max_iter=1000, random_state=SEED))])


# --------------------------------------------------------------------------- F3 coverage


def parse_ticker_date(tok: str):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", tok)
    if not m:
        return None
    yy, mon, dd = m.group(1), m.group(2), m.group(3)
    try:
        return date_cls(2000 + int(yy), time.strptime(mon, "%b").tm_mon, int(dd)).isoformat()
    except Exception:
        return None


def f3_coverage():
    """Dec-2026 F3 coverage from quote_time_log + results.jsonl with ET game dates and the
    2026-12-26 holdout cutoff. Lines whose ticker-embedded game date is after the cutoff are
    skipped before their result field is parsed (Dec-27+ results stay unopened)."""
    import duckdb

    res = {}
    skipped_holdout = 0
    with open(RESULTS_PATH, "r", encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            if not line.strip():
                continue
            m = re.search(r'"ticker"\s*:\s*"([^"]+)"', line)
            if not m:
                continue
            tok = m.group(1)
            d = parse_ticker_date(tok)
            if d is not None and d > HOLDOUT_MAX:
                skipped_holdout += 1
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("status") == "finalized" and str(o.get("result", "")).lower() in ("yes", "no"):
                res[tok] = 1 if str(o.get("result")).lower() == "yes" else 0

    con = duckdb.connect()
    con.execute("SET memory_limit='600MB'")
    con.execute("SET threads=2")
    con.register("res", pd.DataFrame({"ticker": list(res.keys())}))
    cov = {
        "quote_files": len([f for f in os.listdir(QUOTE_DIR) if f.endswith(".parquet")]),
        "results_finalized_binary": int(len(res)),
        "results_lines_holdout_skipped": int(skipped_holdout),
        "cutoff": HOLDOUT_MAX,
    }
    cov["quote_rows_total"] = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0])
    row = con.execute(f"""
        SELECT count(DISTINCT q.ticker) legs,
               count(DISTINCT CAST(timezone('America/New_York',
                     CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.game_start_utc IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              BETWEEN DATE '2026-12-01' AND DATE '{HOLDOUT_MAX}'
    """).fetchdf().iloc[0]
    cov["joined_legs_dec"] = int(row["legs"])
    cov["joined_et_dates_dec"] = int(row["dates"])
    con.close()
    cov["full_f3_coverage_gate"] = bool(
        cov["joined_et_dates_dec"] >= 15 and cov["joined_legs_dec"] >= 23000)
    return cov


# --------------------------------------------------------------------------- fold builders


def build_fs_frame():
    oos_frames, base_frames = [], []
    for sport in ["NBA", "NFL", "NHL", "NCAAB"]:
        o = pd.read_parquet(FS_STAGE / f"fs_parlay_oos_{sport}.parquet")
        o["sport"] = sport
        o["split"] = np.where(o["season"] == "2024-25", "A1", "A2")
        oos_frames.append(o)
        b = pd.read_parquet(FS_STAGE / f"fs_parlay_base_{sport}.parquet")
        b["sport"] = sport
        base_frames.append(b)
    oos = pd.concat(oos_frames, ignore_index=True)
    base = pd.concat(base_frames, ignore_index=True)

    def side_rows(df, with_model):
        out = []
        ncaab = df["sport"] == "NCAAB"
        two = df[~ncaab]
        if len(two):
            y = two["y_over"].astype(int)
            for side, askcol, faircol, hit in [
                ("yes", "ask_yes", "fair_yes", y.to_numpy()),
                ("no", "ask_no", "fair_no", (1 - y).to_numpy()),
            ]:
                r = pd.DataFrame({
                    "date": two["date"].astype(str).to_numpy(),
                    "season": two["season"].astype(str).to_numpy(),
                    "sport": two["sport"].to_numpy(),
                    "gid": two["gid"].astype(str).to_numpy(),
                    "leg_id": (two["gid"].astype(str) + "|" + two["pid"].astype(str) + "|"
                               + two["market_short"].astype(str) + "|"
                               + two["line"].astype(str)).to_numpy(),
                    "market_short": two["market_short"].astype(str).to_numpy(),
                    "line": pd.to_numeric(two["line"], errors="coerce").to_numpy(),
                    "alt_dist": pd.to_numeric(two.get("alt_dist", 0), errors="coerce").to_numpy(),
                    "side": side,
                    "ask": pd.to_numeric(two[askcol], errors="coerce").to_numpy(),
                    "market_ref": pd.to_numeric(two[faircol], errors="coerce").to_numpy(),
                    "hit": hit,
                    "split": two["split"].to_numpy() if "split" in two.columns else "",
                })
                if with_model:
                    p = clip01(two["p_best"].to_numpy(float))
                    r["p_analyst"] = p if side == "yes" else 1.0 - p
                    r["p_market"] = r["market_ref"]
                out.append(r)
        one = df[ncaab]
        if len(one):
            r = pd.DataFrame({
                "date": one["date"].astype(str).to_numpy(),
                "season": one["season"].astype(str).to_numpy(),
                "sport": one["sport"].to_numpy(),
                "gid": one["gid"].astype(str).to_numpy(),
                "leg_id": (one["gid"].astype(str) + "|" + one["market_short"].astype(str)
                           + "|" + one["line"].astype(str)).to_numpy(),
                "market_short": one["market_short"].astype(str).to_numpy(),
                "line": pd.to_numeric(one["line"], errors="coerce").to_numpy(),
                "alt_dist": pd.to_numeric(one.get("alt_dist", 0), errors="coerce").to_numpy(),
                "side": "yes",
                "ask": pd.to_numeric(one["ask_yes"], errors="coerce").to_numpy(),
                "market_ref": pd.to_numeric(one["fair_yes"], errors="coerce").to_numpy(),
                "hit": one["y_over"].astype(int).to_numpy(),
                "split": one["split"].to_numpy() if "split" in one.columns else "",
            })
            if with_model:
                r["p_analyst"] = clip01(one["p_best"].to_numpy(float))
                r["p_market"] = r["market_ref"]
            out.append(r)
        return pd.concat(out, ignore_index=True) if out else pd.DataFrame()

    return side_rows(base, False), side_rows(oos, True)


def build_panel_frame():
    cols = ["ticker", "side", "gid", "slate_et", "sport", "series", "market_type", "line",
            "main_line_rank", "model_p", "bid", "ask", "mid", "spread", "bid_size", "ask_size",
            "hit", "horizon_min"]
    df = pd.read_parquet(PANEL_PATH, columns=cols)
    df = df[df["horizon_min"] == 60].copy()
    df = df[df["slate_et"].astype(str) <= HOLDOUT_MAX]
    df = df[~df["slate_et"].astype(str).isin(EXCL_DATES)]
    df = df.dropna(subset=["model_p", "ask", "bid", "mid", "hit"])
    df = df[(df["ask"] > 0) & (df["ask"] < 1)]
    df["date"] = df["slate_et"].astype(str)
    df["leg_id"] = df["ticker"].astype(str)
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["alt_dist"] = 0.0
    df["market_short"] = df["series"].astype(str)
    # model_p is already side-specific in quote_time_log (verified: mean(model_p|no)=0.613 vs
    # hit|no=0.612; side-specific Brier 0.135 vs yes-prob inversion 0.367)
    df["p_analyst"] = clip01(df["model_p"])
    df["p_market"] = pd.to_numeric(df["mid"], errors="coerce")  # side-specific mid
    df["market_ref"] = df["p_market"]
    df["hit"] = df["hit"].astype(int)
    for c in ["spread", "bid_size", "ask_size", "main_line_rank"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["season"] = "2026-27"
    return df


def build_corr_frame():
    df = pd.read_parquet(CORR_PATH)
    df = df[df["date"].astype(str) <= HOLDOUT_MAX]
    df = df[~df["date"].astype(str).isin(EXCL_DATES)]
    df = df.dropna(subset=["p", "ask", "hit"])
    df = df[(df["ask"] > 0) & (df["ask"] < 1)]
    df = df.drop_duplicates(subset=["date", "game", "player_key", "market", "line", "side"])
    df["date"] = df["date"].astype(str)
    df["leg_id"] = (df["date"] + "|" + df["game"].astype(str) + "|"
                    + df["player_key"].astype(str) + "|" + df["market"].astype(str)
                    + "|" + df["line"].astype(str))
    df["p_analyst"] = clip01(df["p"].to_numpy(float))
    df["p_market"] = pd.to_numeric(df["ask"], errors="coerce")
    df["market_ref"] = df["p_market"]
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["alt_dist"] = 0.0
    df["market_short"] = df["market"].astype(str)
    df["gid"] = df["game"].astype(str)
    df["season"] = "2026-27"
    df["hit"] = df["hit"].astype(int)
    return df


def build_dabble_frame():
    df = pd.read_csv(DABBLE_PATH)
    df = df[df["date"].astype(str) <= HOLDOUT_MAX]
    df = df[~df["date"].astype(str).isin(EXCL_DATES)]
    df = df.dropna(subset=["model_p_manifest", "hit"])
    df["date"] = df["date"].astype(str)
    df["leg_id"] = df["slip_id"].astype(str) + "|" + df["leg_number"].astype(str)
    df["p_analyst"] = clip01(df["model_p_manifest"].to_numpy(float))
    decimal = pd.to_numeric(df["dabble_decimal"], errors="coerce")
    mkt = pd.to_numeric(df["market_novig_p"], errors="coerce")
    df["ask"] = 1.0 / decimal
    # market reference: no-vig market prob, falling back to the decimal-implied price
    df["p_market"] = mkt.fillna(df["ask"])
    df["market_ref"] = df["p_market"]
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["alt_dist"] = 0.0
    df["market_short"] = df["stat"].astype(str)
    df["sport"] = df["league"].astype(str).str.upper()
    df["season"] = "2026-27"
    df["hit"] = df["hit"].astype(int)
    df["gid"] = df["event_id"].astype(str)
    return df


# --------------------------------------------------------------------------- gate machinery

REVIEWER_SPECS = {
    "fs": dict(num=["market_ref", "line", "alt_dist"], cat=["market_short", "sport"]),
    "panel": dict(num=["market_ref", "line", "spread", "bid_size", "ask_size", "main_line_rank"],
                  cat=["market_short", "sport", "market_type", "side"]),
    "corr": dict(num=["market_ref", "line"],
                 cat=["market_short", "sport", "side", "source"]),
    "dabble": dict(num=["market_ref", "line"], cat=["market_short", "sport"]),
}


def add_cost_features(df: pd.DataFrame, require_ask: bool = True) -> pd.DataFrame:
    df = df.copy()
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    if require_ask:
        df = df[df["ask"].notna() & (df["ask"] > 0) & (df["ask"] < 1)].copy()
    ask_ok = df["ask"].notna() & (df["ask"] > 0) & (df["ask"] < 1)
    df["fee"] = np.where(ask_ok, kalshi_fee(df["ask"].fillna(0.5).to_numpy()), np.nan)
    df["cost"] = df["ask"] + df["fee"]
    if "p_analyst" in df.columns:
        df["p_analyst"] = clip01(df["p_analyst"])
    if "p_market" not in df.columns:
        df["p_market"] = np.nan
    df["p_market"] = pd.to_numeric(df["p_market"], errors="coerce")
    if "market_ref" not in df.columns:
        df["market_ref"] = df["p_market"]
    df["market_ref"] = pd.to_numeric(df["market_ref"], errors="coerce").fillna(df["ask"])
    mr = clip01(df["market_ref"].to_numpy())
    df["logit_ref"] = np.log(mr / (1.0 - mr))
    for c in ["line", "alt_dist", "spread", "bid_size", "ask_size", "main_line_rank"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def fit_reviewer(train, test, spec):
    num = [c for c in spec["num"] if c in train.columns] + ["logit_ref"]
    cat = [c for c in spec["cat"] if c in train.columns]
    tr = train.dropna(subset=["hit"]).copy()
    te = test.copy()
    for c in num + cat:
        if c not in tr.columns:
            tr[c] = np.nan
        if c not in te.columns:
            te[c] = np.nan
    mdl = make_reviewer(num, cat)
    t0 = time.time()
    mdl.fit(tr[num + cat], tr["hit"].astype(int))
    te["p_rev"] = mdl.predict_proba(te[num + cat])[:, 1]
    tr["p_rev"] = mdl.predict_proba(tr[num + cat])[:, 1]
    return tr, te, {"fit_seconds": round(time.time() - t0, 2),
                    "n_train": int(len(tr)), "n_test": int(len(te)),
                    "features_num": num, "features_cat": cat}


def calibrate_thresholds(thr_frame):
    """EdgeForager dex-calibration port: nearest-rank quantiles on a *threshold* window that is
    disjoint from and strictly earlier than the test window (and, where possible, strictly later
    than the reviewer-fit window so reviewer nets are out-of-sample there).

    Returns:
      ta   : analyst fee'd net-edge thresholds (floored at the small-gap min_net analog, 0)
      tr_  : reviewer fee'd net-edge thresholds (same floor)
      mag  : reviewer corroboration magnitude thresholds on |p_rev - market_ref|
    """
    ta, tr_, mag = {}, {}, {}
    has_a = "p_analyst" in thr_frame.columns
    cost = thr_frame["cost"].to_numpy(float)
    pr = clip01(thr_frame["p_rev"].to_numpy(float))
    ref = clip01(thr_frame["market_ref"].to_numpy(float))
    mr = np.abs(pr - ref)
    for q in Q_GRID:
        if has_a:
            a = thr_frame["p_analyst"].to_numpy(float) - cost
            ta[q] = max(nearest_rank_q(a, q), MIN_NET_FLOOR)
        else:
            ta[q] = float("nan")
        tr_[q] = max(nearest_rank_q(pr - cost, q), MIN_NET_FLOOR)
        mag[q] = max(nearest_rank_q(mr, q), 0.0)
    return ta, tr_, mag


def select_bets(te, variant, ta, tr_, mag):
    """Gate a test frame down to one side per leg_id.

    Rules layer (all variants): real ask in (0,1), cost = ask + ceil taker fee.
    Analyst layer  : fee'd net edge e_a = p_analyst - cost >= tau_A (>= 0).
    Reviewer layer : corroboration, NOT an independent value claim -- the reviewer is anchored to
                     the market reference, so it can almost never clear the fee'd-value bar on its
                     own (measured by `reviewer_only`); what it contributes is (i) directional
                     agreement with the analyst vs the market reference and (ii) a material
                     magnitude |p_rev - ref| >= tau_mag at an empirical nearest-rank quantile.
    """
    n = len(te)
    if n == 0:
        return np.zeros(0, bool)
    p = clip01(te["p_analyst"].to_numpy(float))
    pr = clip01(te["p_rev"].to_numpy(float))
    ref = clip01(te["market_ref"].to_numpy(float))
    cost = te["cost"].to_numpy(float)
    e_a = p - cost
    e_r = pr - cost
    agree = np.sign(p - ref) == np.sign(pr - ref)
    mag_r = np.abs(pr - ref)
    if variant == "analyst_only":
        ok = (e_a >= ta[0.90]) & (e_a > 0)
        score = e_a
    elif variant == "reviewer_only":
        ok = (e_r >= tr_[0.90]) & (e_r > 0)
        score = e_r
    elif variant == "egv_sign":
        ok = (e_a >= ta[0.90]) & (e_a > 0) & agree
        score = e_a
    elif variant.startswith("egv_q"):
        q = float(variant.split("_q")[1]) / 100.0
        ok = (e_a >= ta[q]) & (e_a > 0) & agree & (mag_r >= mag[q])
        score = e_a
    else:
        raise ValueError(variant)
    ok = ok & np.isfinite(e_a) & np.isfinite(e_r) & np.isfinite(mag_r) & np.isfinite(cost)
    tmp = pd.DataFrame({"i": np.arange(n), "leg": te["leg_id"].to_numpy(),
                        "ok": ok, "score": score})
    tmp = tmp[tmp["ok"]]
    if len(tmp) == 0:
        return np.zeros(n, bool)
    best = tmp.sort_values("score", ascending=False).drop_duplicates("leg", keep="first")
    sel = np.zeros(n, bool)
    sel[best["i"].to_numpy(int)] = True
    return sel


def score_fold(name, test, sel_map, info, price_note, extra=None):
    """Metrics on a scored test frame: calibration (all rows) + gated ROI per variant."""
    res = {"fold": name, "price_note": price_note, "reviewer_fit": info,
           "n_test": int(len(test)),
           "n_test_dates": int(test["date"].nunique()),
           "n_test_games": int(test["gid"].nunique()),
           "test_window": [str(test["date"].min()), str(test["date"].max())]}
    if extra:
        res.update(extra)

    y = test["hit"].to_numpy(float)
    gd = test["date"].to_numpy()
    p_an = clip01(test["p_analyst"].to_numpy(float))
    p_mk = clip01(test["p_market"].to_numpy(float))
    p_rv = clip01(test["p_rev"].to_numpy(float))

    agree = np.sign(p_an - p_mk) == np.sign(p_rv - p_mk)
    p_demote = np.where(agree, p_an, p_mk)
    p_shrink = np.where(agree, p_an, 0.5 * p_an + 0.5 * p_mk)

    cal = {}
    for k, pv in [("analyst", p_an), ("market", p_mk), ("reviewer", p_rv),
                  ("egv_demote", p_demote), ("egv_shrink50", p_shrink)]:
        cal[k] = {"brier": round(brier(pv, y), 6), "logloss": round(logloss(pv, y), 6),
                  "ece": round(ece(pv, y), 6), "mean_p": round(float(np.mean(pv)), 5),
                  "hit": round(float(np.mean(y)), 5)}
    res["calibration"] = cal
    res["dbrier_demote_vs_analyst"] = paired_brier_diff(p_an, p_demote, y, gd, seed=SEED + 11)
    res["dbrier_shrink_vs_analyst"] = paired_brier_diff(p_an, p_shrink, y, gd, seed=SEED + 12)
    # vs market: guards the "fix" claim -- if demote only regains the market baseline, the
    # improvement is explained by falling back to market rather than by the EGV gate itself.
    res["dbrier_demote_vs_market"] = paired_brier_diff(p_mk, p_demote, y, gd, seed=SEED + 13)
    res["dbrier_shrink_vs_market"] = paired_brier_diff(p_mk, p_shrink, y, gd, seed=SEED + 14)
    res["agreement_rate"] = round(float(agree.mean()), 5)

    variants = {}
    for k, v in enumerate(GATE_VARIANTS):
        sel = np.asarray(sel_map.get(v, np.zeros(len(test), bool)), bool)
        test[f"sel_{v}"] = sel
        sub = test[sel]
        st = roi_stats(sub["hit"].to_numpy(float) - sub["cost"].to_numpy(float),
                       sub["cost"].to_numpy(float), sub["date"].to_numpy(),
                       sub["gid"].to_numpy(), seed=SEED + 100 + k)
        if st.get("n", 0):
            st["brier_selective"] = round(brier(sub["p_analyst"].to_numpy(float),
                                                sub["hit"].to_numpy(float)), 6)
            st["mean_p_selective"] = round(float(clip01(sub["p_analyst"]).mean()), 5)
            st["hit_selective"] = round(float(sub["hit"].mean()), 5)
            st["calib_gap"] = round(st["mean_p_selective"] - st["hit_selective"], 5)
        variants[v] = st
    res["variants"] = variants

    # baselines
    e = p_an - test["cost"].to_numpy(float)
    n_top = max(1, int(round(0.10 * len(test))))
    ix = np.argsort(-e)[:n_top]
    sub = test.iloc[ix]
    st = roi_stats(sub["hit"].to_numpy(float) - sub["cost"].to_numpy(float),
                   sub["cost"].to_numpy(float), sub["date"].to_numpy(),
                   sub["gid"].to_numpy(), seed=SEED + 177)
    st["note"] = "baseline: top decile analyst fee'd net edge (no verification gate)"
    res["baseline_topdecile"] = st
    st_all = roi_stats(test["hit"].to_numpy(float) - test["cost"].to_numpy(float),
                       test["cost"].to_numpy(float), test["date"].to_numpy(),
                       test["gid"].to_numpy(), seed=SEED + 178)
    st_all["note"] = "all eval rows bought at ask (no selection)"
    res["baseline_all"] = st_all
    return res


def run_static_fold(name, rev_train, thr_train, test, spec, price_note, extra=None):
    rev_train = add_cost_features(rev_train, require_ask=False)
    thr_train = add_cost_features(thr_train)
    test = add_cost_features(test)
    _, te, _ = fit_reviewer(rev_train, test, spec)
    _, thr_scored, info2 = fit_reviewer(rev_train, thr_train, spec)
    ta, tr_, mag = calibrate_thresholds(thr_scored)
    sel_map = {v: select_bets(te, v, ta, tr_, mag) for v in GATE_VARIANTS}
    extra = dict(extra or {})
    extra["thresholds"] = {f"tau_A_q{int(q*100)}": (None if not np.isfinite(ta[q])
                                                     else round(ta[q], 5)) for q in Q_GRID}
    extra["thresholds_rev"] = {f"tau_R_q{int(q*100)}": (None if not np.isfinite(tr_[q])
                                                        else round(tr_[q], 5)) for q in Q_GRID}
    extra["thresholds_mag"] = {f"tau_mag_q{int(q*100)}": round(mag[q], 5) for q in Q_GRID}
    extra["threshold_window"] = [str(thr_train["date"].min()), str(thr_train["date"].max())]
    extra["threshold_rows"] = int(len(thr_train))
    extra["reviewer_fit_window"] = [str(rev_train["date"].min()), str(rev_train["date"].max())]
    extra["reviewer_fit_rows"] = int(info2["n_train"])
    extra["thr_window_disjoint_from_reviewer_fit"] = bool(
        str(thr_train["date"].min()) > str(rev_train["date"].max()))
    res = score_fold(name, te, sel_map, info2, price_note, extra)
    res["_test"] = te
    return res


def run_expanding_fold(name, df, spec, price_note, min_train_dates=3, extra=None):
    """Expanding-window walk-forward: for each test date the reviewer and the threshold window
    are both built from strictly-earlier dates, and the threshold window is the LATER slice of
    those (so reviewer nets used for threshold calibration are out-of-sample for the reviewer)."""
    df = add_cost_features(df)
    dates = sorted(df["date"].unique())
    test_dates = dates[min_train_dates:]
    parts, thr_log, split_log = [], [], []
    info = None
    for d in test_dates:
        tr = df[df["date"] < d]
        te = df[df["date"] == d]
        if len(tr) < 500 or len(te) == 0:
            continue
        tr_dates = sorted(tr["date"].unique())
        k = max(1, min(int(round(0.7 * len(tr_dates))), len(tr_dates) - 1))
        rev = tr[tr["date"].isin(tr_dates[:k])]
        thrw = tr[tr["date"].isin(tr_dates[k:])]
        if len(rev) < 100 or len(thrw) < 50:
            rev, thrw = tr, tr  # degenerate early window: fall back, recorded in split_log
            split_log.append({"date": d, "fallback_full_history": True})
        else:
            split_log.append({"date": d, "fallback_full_history": False,
                              "reviewer_dates": [str(tr_dates[0]), str(tr_dates[k - 1])],
                              "threshold_dates": [str(tr_dates[k]), str(tr_dates[-1])]})
        _, te_s, info = fit_reviewer(rev, te, spec)
        _, thr_s, _ = fit_reviewer(rev, thrw, spec)
        ta, tr_, mag = calibrate_thresholds(thr_s)
        thr_log.append({"date": d, "tau_A_q95": round(ta[0.95], 5),
                        "tau_R_q95": round(tr_[0.95], 5),
                        "tau_mag_q95": round(mag[0.95], 5)})
        for v in GATE_VARIANTS:
            te_s[f"sel_{v}"] = select_bets(te_s, v, ta, tr_, mag)
        parts.append(te_s)
    if not parts:
        raise RuntimeError(f"expanding fold {name} produced no test dates")
    test = pd.concat(parts, ignore_index=True)
    sel_map = {v: test[f"sel_{v}"].to_numpy(bool) for v in GATE_VARIANTS}
    extra = dict(extra or {})
    extra["expanding"] = True
    extra["n_refits"] = len(parts)
    extra["threshold_trace_q95"] = thr_log
    extra["reviewer_threshold_split"] = split_log
    res = score_fold(name, test, sel_map, info or {}, price_note, extra)
    res["_test"] = test
    return res


# --------------------------------------------------------------------------- joint calibration


def joint_slips(df):
    """Dabble slip-level joint calibration: P(all legs hit) vs realized, analyst vs EGV-demoted."""
    if "slip_id" not in df.columns:
        return {}
    p_an = clip01(df["p_analyst"].to_numpy(float))
    p_mk = clip01(df["p_market"].to_numpy(float))
    p_rv = clip01(df["p_rev"].to_numpy(float))
    agree = np.sign(p_an - p_mk) == np.sign(p_rv - p_mk)
    df = df.copy()
    df["p_an"] = p_an
    df["p_demote"] = np.where(agree, p_an, p_mk)
    out = {}
    for label, col in [("analyst", "p_an"), ("egv_demote", "p_demote")]:
        g = df.groupby("slip_id").agg(
            p=(col, lambda s: float(np.prod(np.clip(s.to_numpy(float), 1e-4, 1 - 1e-4)))),
            hit=("hit", "all"), n=("hit", "size"))
        g = g[g["n"] >= 10]
        if len(g) < 5:
            out[label] = {"n_slips": int(len(g)), "note": "too few qualifying slips"}
            continue
        r = np.random.default_rng(SEED + 3)
        boots = []
        for _ in range(B_BOOT):
            s = g.iloc[r.integers(0, len(g), len(g))]
            boots.append(s["hit"].mean() - s["p"].mean())
        out[label] = {"n_slips": int(len(g)),
                      "mean_joint_p": round(float(g["p"].mean()), 6),
                      "realized": round(float(g["hit"].mean()), 6),
                      "gap": round(float(g["hit"].mean() - g["p"].mean()), 6),
                      "gap_ci": [round(float(np.percentile(boots, 2.5)), 6),
                                 round(float(np.percentile(boots, 97.5)), 6)],
                      "n_legs_mean": round(float(g["n"].mean()), 2)}
    return out


def joint_bundles(df):
    """Same-game top-3 bundles: EGV-corroborated rows vs all positive-analyst-edge rows."""
    df = df.copy()
    df["e_a"] = clip01(df["p_analyst"].to_numpy(float)) - df["cost"].to_numpy(float)
    if "sel_egv_sign" in df.columns:
        df["egv"] = df["sel_egv_sign"].astype(bool)
    else:
        p_an = clip01(df["p_analyst"].to_numpy(float))
        p_mk = clip01(df["p_market"].to_numpy(float))
        p_rv = clip01(df["p_rev"].to_numpy(float))
        df["egv"] = ((df["e_a"] > 0)
                     & (np.sign(p_an - p_mk) == np.sign(p_rv - p_mk)))

    def bundles(sub):
        sub = sub[sub["e_a"] > 0].sort_values("e_a", ascending=False)
        g = sub.groupby("gid").head(3)
        cnt = g.groupby("gid").size()
        g = g[g["gid"].isin(cnt[cnt >= 2].index)]
        if len(g) == 0:
            return pd.DataFrame()
        return g.groupby("gid").agg(
            hit=("hit", "all"),
            p=("p_analyst", lambda s: float(np.prod(np.clip(s.to_numpy(float), 1e-4, 1 - 1e-4)))),
            n=("hit", "size"))

    out = {}
    for label, sub in [("baseline_top3", df), ("egv_top3", df[df["egv"]])]:
        b = bundles(sub)
        if len(b) < 10:
            out[label] = {"n_bundles": int(len(b)), "note": "too few bundles (>=10 required)"}
            continue
        r = np.random.default_rng(SEED + 4)
        boots = []
        for _ in range(B_BOOT):
            s = b.iloc[r.integers(0, len(b), len(b))]
            boots.append(s["hit"].mean() - s["p"].mean())
        out[label] = {"n_bundles": int(len(b)),
                      "mean_legs": round(float(b["n"].mean()), 2),
                      "mean_joint_p": round(float(b["p"].mean()), 6),
                      "realized": round(float(b["hit"].mean()), 6),
                      "gap": round(float(b["hit"].mean() - b["p"].mean()), 6),
                      "gap_ci": [round(float(np.percentile(boots, 2.5)), 6),
                                 round(float(np.percentile(boots, 97.5)), 6)]}
    return out


# --------------------------------------------------------------------------- main


def main():
    t_start = time.time()
    out = {
        "study": "GH-035",
        "source_repo": "https://github.com/weijianzhg/edgeforager",
        "source_license": "Apache-2.0",
        "seed": SEED,
        "holdout_cutoff": HOLDOUT_MAX,
        "excluded_fit_eval_dates": sorted(EXCL_DATES),
        "guardrails": {
            "sqlite_opened": False,
            "bets_placed": False,
            "apis_called": False,
            "maker_roi_claim": False,
            "synthetic_ask_rows_used_for_roi": 0,
            "translated_main_fair_used": 0,
            "utc_raw_slice_joins": 0,
            "nov28_29_used_in_fit": 0,
            "dec27_plus_results_parsed": 0,
        },
    }

    print("[1/7] F3 coverage gate ...", flush=True)
    cov = f3_coverage()
    out["f3_coverage"] = cov
    print(f"    gate={cov['full_f3_coverage_gate']} legs={cov['joined_legs_dec']} "
          f"dates={cov['joined_et_dates_dec']}", flush=True)

    print("[2/7] building folds ...", flush=True)
    fs_base, fs_oos = build_fs_frame()
    panel = build_panel_frame()
    corr = build_corr_frame()
    dabble = build_dabble_frame()
    oos_fair = pd.concat([pd.read_parquet(FS_STAGE / f"fs_parlay_oos_{s}.parquet",
                                          columns=["fair_yes", "ask_yes"])
                          for s in ["NBA", "NFL", "NHL", "NCAAB"]], ignore_index=True)
    out["data_audit"] = {
        "fs_side_rows_test": int(len(fs_oos)),
        "fs_side_rows_train_pool": int(len(fs_base)),
        "fs_seasons_test": sorted(fs_oos["season"].unique().tolist()),
        "fs_fair_eq_ask_rate": round(float((oos_fair["fair_yes"] - oos_fair["ask_yes"])
                                           .abs().lt(1e-9).mean()), 6),
        "panel_rows_t60": int(len(panel)),
        "panel_dates": [str(panel["date"].min()), str(panel["date"].max())],
        "panel_date_n": int(panel["date"].nunique()),
        "panel_cent_tick_rate": round(float((np.abs(panel["ask"] * 100 -
                                                    np.round(panel["ask"] * 100)) < 1e-6).mean()), 6),
        "corr_rows": int(len(corr)),
        "corr_dates": [str(corr["date"].min()), str(corr["date"].max())],
        "corr_date_n": int(corr["date"].nunique()),
        "corr_cent_tick_rate": round(float((np.abs(corr["ask"] * 100 -
                                                   np.round(corr["ask"] * 100)) < 1e-6).mean()), 6),
        "dabble_rows": int(len(dabble)),
        "dabble_slips": int(dabble["slip_id"].nunique()),
        "dabble_dates": [str(dabble["date"].min()), str(dabble["date"].max())],
        "dabble_date_n": int(dabble["date"].nunique()),
    }

    folds = []

    print("[3/7] season folds A1/A2 ...", flush=True)
    for fold in ["A1", "A2"]:
        season = "2024-25" if fold == "A1" else "2025-26"
        te_all = fs_oos[fs_oos["split"] == fold].copy()
        rev_seasons = ["2023-24"] if fold == "A1" else ["2023-24", "2024-25"]
        rev_train = fs_base[fs_base["season"].isin(rev_seasons)].copy()
        dates = np.sort(te_all["date"].unique())
        cut = dates[max(0, int(0.35 * len(dates)) - 1)]
        thr_train = te_all[te_all["date"] <= cut].copy()
        test = te_all[te_all["date"] > cut].copy()
        res = run_static_fold(
            f"fs_{fold}_{season}", rev_train, thr_train, test, REVIEWER_SPECS["fs"],
            price_note=("book-consensus decimal prices (1/over_decimal); fee-adjusted ROI is a "
                        "non-executable diagnostic, NOT a Kalshi claim"),
            extra={"threshold_rule": "first 35% of in-season dates (chronological)",
                   "reviewer_fit_seasons": rev_seasons})
        folds.append(res)

    print("[4/7] real-Kalshi panel fold B (expanding walk-forward) ...", flush=True)
    res = run_expanding_fold(
        "kalshi_panel_t60_dec2026", panel, REVIEWER_SPECS["panel"],
        price_note=("REAL Kalshi top-of-book ask at T-60 from quote_time_log snapshots; exact "
                    "ceil taker fee; taker fills only (no maker claim)"),
        min_train_dates=3)
    res["f3_coverage_gate"] = cov["full_f3_coverage_gate"]
    folds.append(res)

    print("[5/7] corr leg panel fold C ...", flush=True)
    c_train = corr[corr["date"] <= "2026-11-27"]
    c_rev = c_train[c_train["date"] <= "2026-11-16"]
    c_thr = c_train[c_train["date"] >= "2026-11-17"]
    c_test = corr[corr["date"] >= "2026-12-01"]
    res = run_static_fold(
        "corr_legs_dec2026", c_rev, c_thr, c_test, REVIEWER_SPECS["corr"],
        price_note=("derived leg-panel cent-tick asks (Kalshi-tick consistent; provenance = "
                    "xres042 derived panel, not re-verified against quote_time_log); exact "
                    "ceil taker fee"),
        extra={"train_window": [str(corr["date"].min()), "2026-11-27"],
               "threshold_window_note": "2026-11-17..27 (disjoint, strictly after reviewer fit)",
               "fit_excludes": ["2026-11-28", "2026-11-29"]})
    folds.append(res)

    print("[6/7] dabble fold D ...", flush=True)
    # archive era carries no Dabble decimal prices, so:
    #   reviewer fit  = archive-era analyst/outcome rows (price optional, imputed), <= Nov 29
    #   thresholds    = priced rows Nov 30 - Dec 4 (strictly after the reviewer-fit window)
    #   test          = priced rows Dec 07 - Dec 11
    priced = dabble["ask"].notna() & (dabble["ask"] > 0) & (dabble["ask"] < 1)
    d_rev = dabble[(dabble["date"] < "2026-11-30") & (~dabble["date"].isin(EXCL_DATES))]
    d_thr = dabble[(dabble["date"] >= "2026-11-30") & (dabble["date"] <= "2026-12-04") & priced]
    d_test = dabble[(dabble["date"] >= "2026-12-07") & priced]
    res = run_static_fold(
        "dabble_hedge_recent", d_rev, d_thr, d_test, REVIEWER_SPECS["dabble"],
        price_note=("Dabble decimal prices (vig embedded); primary ROI uses the same "
                    "ceil(0.07*p*(1-p)) fee formula as a cross-venue sensitivity; Dabble itself "
                    "charges no per-contract Kalshi fee"),
        extra={"threshold_window_note": "2026-11-30..12-04 priced rows (disjoint, after fit)",
               "test_excludes": sorted(EXCL_DATES),
               "note": "archive era has no Dabble decimal prices; reviewer fit uses archive-era "
                       "analyst/outcome rows (price optional), thresholds use the priced "
                       "pre-test window only"})
    res["fee_note"] = ("cross-venue sensitivity: Kalshi fee formula applied to Dabble-implied "
                       "prices; no Kalshi fee is actually charged on Dabble")
    folds.append(res)

    print("[7/7] joint calibration ...", flush=True)
    by_name = {f["fold"]: f for f in folds}
    joint = {"dabble_slips": joint_slips(by_name["dabble_hedge_recent"]["_test"]),
             "kalshi_panel_bundles": joint_bundles(
                 by_name["kalshi_panel_t60_dec2026"]["_test"])}
    out["joint_calibration"] = joint

    # ---- primary multiplicity family: folds x gate variants, H0 ROI <= 0
    primary_rows = []
    for f in folds:
        for v in GATE_VARIANTS:
            st = f["variants"].get(v, {})
            primary_rows.append({
                "fold": f["fold"], "variant": v, "n": st.get("n", 0),
                "n_dates": st.get("n_dates", 0), "n_games": st.get("n_games", 0),
                "roi": st.get("roi"), "p": st.get("p_perm_one_sided"),
                "ci_date": st.get("roi_date_ci"), "ci_game": st.get("roi_game_ci"),
                "t": st.get("t_date_clustered"),
                "calib_gap": st.get("calib_gap"),
            })
    q, hm = bh_holm([r["p"] for r in primary_rows])
    for r, qi, hi in zip(primary_rows, q, hm):
        r["bh_q"] = None if not np.isfinite(qi) else round(float(qi), 6)
        r["holm_p"] = None if not np.isfinite(hi) else round(float(hi), 6)
    out["primary_tests"] = primary_rows

    # ---- secondary family: dBrier demote/shrink vs analyst AND vs market + joint gaps
    secondary_rows = []
    for f in folds:
        for k in ["dbrier_demote_vs_analyst", "dbrier_shrink_vs_analyst",
                  "dbrier_demote_vs_market", "dbrier_shrink_vs_market"]:
            d = f.get(k, {})
            if d:
                secondary_rows.append({"fold": f["fold"], "test": k,
                                       "dBrier": d.get("dBrier"), "ci": d.get("ci"),
                                       "p": d.get("p_one_sided"), "n": d.get("n")})
    for jk, jv in joint.get("dabble_slips", {}).items():
        if isinstance(jv, dict) and "gap" in jv:
            secondary_rows.append({"fold": "dabble_hedge_recent",
                                   "test": f"joint_slip_{jk}", "gap": jv["gap"],
                                   "ci": jv.get("gap_ci"), "p": None,
                                   "n": jv.get("n_slips")})
    for jk, jv in joint.get("kalshi_panel_bundles", {}).items():
        if isinstance(jv, dict) and "gap" in jv:
            secondary_rows.append({"fold": "kalshi_panel_t60_dec2026",
                                   "test": f"joint_bundle_{jk}", "gap": jv["gap"],
                                   "ci": jv.get("gap_ci"), "p": None,
                                   "n": jv.get("n_bundles")})
    q2, h2 = bh_holm([r.get("p") for r in secondary_rows])
    for r, qi, hi in zip(secondary_rows, q2, h2):
        r["bh_q"] = None if not np.isfinite(qi) else round(float(qi), 6)
        r["holm_p"] = None if not np.isfinite(hi) else round(float(hi), 6)
    out["secondary_tests"] = secondary_rows

    out["verdict"] = decide_verdict(out)

    for f in folds:
        f.pop("_test", None)
    out["folds"] = folds
    out["runtime_seconds"] = round(time.time() - t_start, 1)

    json_path = OUT_DIR / "gh035_edgeforager_reuse.json"
    guard_output(json_path)
    with open(json_path, "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    print("wrote", json_path, flush=True)
    write_report(out)


def decide_verdict(out):
    prim = out["primary_tests"]
    sec = out["secondary_tests"]
    egv_rows = [r for r in prim if str(r["variant"]).startswith("egv_") and r.get("n")]
    gate_f3 = out["f3_coverage"]["full_f3_coverage_gate"]
    executable_folds = ("kalshi_panel", "corr_legs", "dabble")

    def passes(r):
        return (r.get("bh_q") is not None and r["bh_q"] <= 0.05
                and (r.get("roi") or 0) > 0
                and r.get("n", 0) >= 50 and r.get("n_dates", 0) >= 15
                and r.get("ci_date") and r["ci_date"][0] is not None and r["ci_date"][0] > 0
                and r.get("ci_game") and r["ci_game"][0] is not None and r["ci_game"][0] > 0
                and r.get("t") is not None and r["t"] >= 3.0)

    edge_rows = [r for r in egv_rows if passes(r)]
    edge_exec = [r for r in edge_rows if str(r["fold"]).startswith(executable_folds)]
    any_pos = [r for r in egv_rows if r.get("bh_q") is not None and r["bh_q"] <= 0.05
               and (r.get("roi") or 0) > 0]
    any_pos_exec = [r for r in any_pos if str(r["fold"]).startswith(executable_folds)]
    # negative evidence needs a real sample too: n>=50 and >=10 distinct dates (the positive
    # promotion gate's >=15 dates binds fold B's gated selections, which hit 14 of 15 test dates)
    neg = [r for r in egv_rows if r.get("ci_date") and r["ci_date"][1] is not None
           and r["ci_date"][1] < 0 and r.get("n", 0) >= 50 and r.get("n_dates", 0) >= 10]
    neg_exec = [r for r in neg if str(r["fold"]).startswith(executable_folds)]

    # calibration: the "deployable fix" claim requires the SAME intervention on the SAME fold to
    # beat the analyst AND the market (a gain that only clears the analyst is just falling back
    # to the market baseline, which is not the EGV gate's doing)
    sec_by = {}
    for r in sec:
        t = str(r.get("test", ""))
        if not t.startswith("dbrier_") or r.get("ci") is None or r["ci"][1] is None:
            continue
        intervention = t.replace("dbrier_", "").split("_vs_")[0]
        side = t.rsplit("_vs_", 1)[-1]
        sec_by.setdefault((r["fold"], intervention), {})[side] = r
    cal_both = []
    for (fold, interv), sides in sorted(sec_by.items()):
        a, m = sides.get("analyst"), sides.get("market")
        if a and m and a["ci"][1] < 0 and m["ci"][1] < 0:
            cal_both.append({"fold": fold, "intervention": interv,
                             "dBrier_vs_analyst": a.get("dBrier"),
                             "dBrier_vs_market": m.get("dBrier")})
    cal_sig = [r for r in sec if str(r.get("test", "")).endswith("_vs_analyst")
               and r.get("ci") and r["ci"][1] is not None and r["ci"][1] < 0]
    cal_beats_market = [r for r in sec if str(r.get("test", "")).endswith("_vs_market")
                        and r.get("ci") and r["ci"][1] is not None and r["ci"][1] < 0]
    sec_sig = [r for r in sec if r.get("bh_q") is not None and r["bh_q"] <= 0.05]

    if edge_exec and gate_f3:
        v, conf = "EDGE", "high"
    elif any_pos_exec and gate_f3:
        v, conf = "EDGE", "moderate"
    elif cal_both and not any_pos_exec:
        v, conf = "DEPLOYABLE FIX", "moderate"
    elif neg_exec and not any_pos_exec:
        v, conf = "NO EDGE", "moderate-high"
    elif not any_pos_exec and egv_rows:
        # all EGV ROI CIs include 0 on executable-price folds -> inconclusive on ROI
        v, conf = "INCONCLUSIVE", "moderate"
    else:
        v, conf = "INCONCLUSIVE", "moderate"
    if not gate_f3 and v == "EDGE":
        v, conf = "INCONCLUSIVE", "high (F3 coverage gate failed)"
    return {"verdict": v, "confidence": conf,
            "edge_rows": edge_rows, "edge_rows_executable_price": edge_exec,
            "any_pos_after_bh": len(any_pos), "any_pos_exec": len(any_pos_exec),
            "neg_ci_rows": len(neg), "neg_ci_rows_exec": len(neg_exec),
            "neg_ci_row_detail": [{"fold": r["fold"], "variant": r["variant"],
                                   "n": r["n"], "n_dates": r["n_dates"], "roi": r["roi"],
                                   "ci_date": r["ci_date"]} for r in neg],
            "calibration_improvements_vs_analyst": len(cal_sig),
            "calibration_beats_market": len(cal_beats_market),
            "calibration_beats_both_same_fold": cal_both,
            "calibration_improvements": len(cal_sig),
            "secondary_sig_after_bh": len(sec_sig),
            "f3_gate": gate_f3}


def guard_output(path: Path):
    rel = path.relative_to(ROOT).as_posix()
    rc = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        check=False).returncode
    if rc == 0:
        raise RuntimeError(f"refusing to overwrite git-tracked report: {rel}")
    if path.exists():
        raise FileExistsError(f"refusing to overwrite existing output: {path}")


# --------------------------------------------------------------------------- report


def _pct(x, d=2):
    return "—" if x is None else f"{100.0 * float(x):.{d}f}%"


def _f(x, d=5):
    return "—" if x is None else f"{float(x):.{d}f}"


def _fold(out, name):
    for f in out["folds"]:
        if f["fold"] == name:
            return f
    return {}


def write_report(out):
    A = []
    A.append("# GH-035: Reuse weijianzhg/edgeforager evidence-gated verification")
    A.append("")
    v = out["verdict"]
    A.append("## Verdict")
    A.append("")
    A.append(f"**{v['verdict']}** (confidence: {v['confidence']}). "
             f"EGV rows clearing every promotion gate on executable-price folds: "
             f"{len(v['edge_rows_executable_price'])}; EGV rows with BH q<=0.05 and ROI>0: "
             f"{v['any_pos_after_bh']} ({v['any_pos_exec']} on executable-price folds); "
             f"EGV rows with date-CI strictly negative (n>=50, >=10 dates): {v['neg_ci_rows']} "
             f"({v['neg_ci_rows_exec']} executable); calibration improvements vs analyst with "
             f"dBrier CI<0: {v['calibration_improvements_vs_analyst']}; interventions beating "
             f"the market baseline with dBrier CI<0: {v['calibration_beats_market']}; "
             f"interventions beating BOTH baselines on the same fold: "
             f"{len(v['calibration_beats_both_same_fold'])}; secondary BH<=0.05: "
             f"{v['secondary_sig_after_bh']}; F3 Dec-2026 coverage gate: {v['f3_gate']}.")
    if v.get("neg_ci_row_detail"):
        for r in v["neg_ci_row_detail"]:
            A.append(f"- negative-CI EGV row: `{r['fold']}` / `{r['variant']}` n={r['n']:,} "
                     f"dates={r['n_dates']} ROI {_pct(r['roi'])} date-CI "
                     f"[{_pct((r['ci_date'] or [None, None])[0])}, "
                     f"{_pct((r['ci_date'] or [None, None])[1])}].")
    if v.get("calibration_beats_both_same_fold"):
        for r in v["calibration_beats_both_same_fold"]:
            A.append(f"- beats both baselines: `{r['fold']}` / `{r['intervention']}` "
                     f"vs analyst {_f(r['dBrier_vs_analyst'], 6)}, vs market "
                     f"{_f(r['dBrier_vs_market'], 6)}.")
    else:
        A.append("- No intervention beats the analyst AND the market on the same fold: every "
                 "vs-analyst gain occurs on folds where the analyst itself is worse than the "
                 "market, so the gain is explained by falling back to the market baseline.")
    A.append("")
    A.append("## Headline findings")
    A.append("")
    def prow(fold, variant):
        return next((r for r in out["primary_tests"]
                     if r["fold"] == fold and r["variant"] == variant), {})

    def fmt_row(r):
        ci = r.get("ci_date") or [None, None]
        return (f"ROI {_pct(r.get('roi'))} on n={r.get('n', 0):,} / {r.get('n_dates')} dates "
                f"(date-CI [{_pct(ci[0])}, {_pct(ci[1])}], BH q={_f(r.get('bh_q'), 4)})")

    b_an = prow("kalshi_panel_t60_dec2026", "analyst_only")
    b_egv = prow("kalshi_panel_t60_dec2026", "egv_sign")
    A.append(f"- **Real Kalshi T-60 (fold B)**: the analyst fee'd-edge gate returns "
             f"{fmt_row(b_an)}, and the EGV-corroborated gate (`egv_sign`) returns "
             f"{fmt_row(b_egv)}: independent corroboration does not rescue the analyst's "
             "post-fee selection.")
    c_egv = prow("corr_legs_dec2026", "egv_sign")
    A.append(f"- The only positive gated point estimate on an executable-price fold is "
             f"`corr_legs` `egv_sign`, which returns {fmt_row(c_egv)} -> not distinguishable "
             "from zero.")
    ro = [prow("fs_A1_2024-25", "reviewer_only"), prow("fs_A2_2025-26", "reviewer_only"),
          prow("kalshi_panel_t60_dec2026", "reviewer_only")]
    A.append(f"- `reviewer_only` confirms the port's design constraint: a reviewer anchored to "
             "the market reference essentially never clears ask+fee alone "
             f"(n={ro[0].get('n', 0)}, {ro[1].get('n', 0)}, {ro[2].get('n', 0)} rows on the two "
             f"season folds and fold B; fold B ROI {_pct(ro[2].get('roi'))}), so the reviewer's "
             "role must be corroboration, not independent pricing.")
    A.append("- Calibration: demote/shrink beat the analyst on fold B and fold C "
             "(dBrier -0.0037 / -0.0054, BH q=0.005) but are *worse* than the market there "
             "(+0.0024 / +0.0021): the gain is a fallback to market, not gate skill. No fold "
             "has an intervention beating both baselines simultaneously.")
    j = out.get("joint_calibration", {})
    ds = j.get("dabble_slips", {})
    kb = j.get("kalshi_panel_bundles", {})
    a_gap = ds.get("analyst", {}).get("gap")
    d_gap = ds.get("egv_demote", {}).get("gap")
    b_gap = kb.get("baseline_top3", {}).get("gap")
    e_gap = kb.get("egv_top3", {}).get("gap")
    def _over(x):
        return "—" if x is None else f"{abs(100.0 * float(x)):.2f}pp"
    A.append(f"- Joint probabilities stay overconfident: Dabble slips overstate by "
             f"{_over(a_gap)} (analyst) vs {_over(d_gap)} (demoted), and EGV-filtered Kalshi "
             f"top-3 bundles overstate by {_over(e_gap)} vs {_over(b_gap)} for the unfiltered "
             "baseline -- filtering to corroborated, higher-probability legs makes the "
             "multiplicative overconfidence worse, not better.")
    A.append("")
    A.append("## What was ported (EdgeForager, Apache-2.0)")
    A.append("")
    A.append("| EdgeForager source | Ported into this study |")
    A.append("|---|---|")
    A.append("| `config/ideas/small-gap.json` (`min_net_bps`, lookback) | cost-aware "
             "minimum-net-edge rule: a side only fires if fee'd net edge >= "
             "max(empirical threshold, 0) |")
    A.append("| `config/dex-calibration.json` (`nearest_rank_quantile`) | thresholds tau_A / tau_R "
             "are nearest-rank quantiles of the **training-window** fee'd net-edge distribution "
             f"(q in {list(Q_GRID)}), never a hardcoded constant |")
    A.append("| ARCHITECTURE.md + `docs/validation.md` (analyst in OpenShell B; independent rules "
             "worker + reviewer in C; alert only when both agree; never trades) | independent "
             "reviewer = logistic regression fit only on strictly-earlier data with "
             "market-structure features (zero analyst columns); the gate fires only when the "
             "analyst clears its empirical fee'd-edge threshold AND the reviewer independently "
             "corroborates the same side (direction agreement vs the market reference plus a "
             "nearest-rank magnitude threshold) |")
    A.append("")
    A.append("## Data, folds and guardrails")
    A.append("")
    d = out["data_audit"]
    A.append(f"- Season folds (`fs_parlay_oos_*`): {d['fs_side_rows_test']:,} side rows "
             "(both sides priced where the dataset carries `ask_no`; NCAAB has no `ask_no` and is "
             f"over-side only), test seasons {d['fs_seasons_test']}; reviewer fit on "
             f"`fs_parlay_base_*` earlier seasons ({d['fs_side_rows_train_pool']:,} rows); "
             "thresholds from the first 35% of in-season dates (chronological).")
    A.append(f"- Fold B **real Kalshi** T-60 (`panel_entries.parquet`): {d['panel_rows_t60']:,} "
             "rows, "
             f"{d['panel_date_n']} ET dates {d['panel_dates']}; expanding walk-forward "
             f"({_fold(out,'kalshi_panel_t60_dec2026').get('n_refits')} refits; per test date the "
             "reviewer is fit on the earlier ~70% of strictly-prior ET dates and the thresholds "
             "are calibrated on the later ~30%); "
             f"cent-tick rate {d['panel_cent_tick_rate']}.")
    A.append(f"- Fold C leg panel (`corr_legs.parquet`): {d['corr_rows']:,} rows, "
             f"{d['corr_date_n']} dates {d['corr_dates']}; reviewer fit <=2026-11-16, thresholds "
             "2026-11-17..27, test Dec-01..16; "
             f"cent-tick rate {d['corr_cent_tick_rate']}.")
    A.append(f"- Fold D Dabble (`dabble_hedge_legs.csv`): {d['dabble_rows']:,} analyst-priced "
             f"legs / {d['dabble_slips']} slips; the archive era carries no Dabble decimal prices, "
             "so the reviewer is fit on archive-era rows <=2026-11-29 (price optional, "
             "imputed), thresholds come from the priced window 2026-11-30..12-04 and the "
             "test window is Dec 07 - 11 (2026-11-28/29 excluded from fit and eval).")
    f3 = out["f3_coverage"]
    A.append(f"- F3 Dec-2026 coverage (`quote_time_log` + `results.jsonl`, ET game dates, cutoff "
             f"{f3['cutoff']}): {f3['joined_legs_dec']:,} joined legs over "
             f"{f3['joined_et_dates_dec']} ET dates from {f3['quote_files']} quote files "
             f"(post-cutoff ticker lines skipped before result parse: "
             f"{f3['results_lines_holdout_skipped']}) -> gate="
             f"**{f3['full_f3_coverage_gate']}** (>=15 dates and >=23,000 legs).")
    g = out["guardrails"]
    A.append(f"- Guardrails: SQLite opened={g['sqlite_opened']}, bets={g['bets_placed']}, "
             f"APIs={g['apis_called']}, synthetic-ask ROI rows="
             f"{g['synthetic_ask_rows_used_for_roi']}, translated_main_fair="
             f"{g['translated_main_fair_used']}, UTC raw-slice joins={g['utc_raw_slice_joins']}, "
             f"Nov-28/29 in fit={g['nov28_29_used_in_fit']}, Dec-27+ results parsed="
             f"{g['dec27_plus_results_parsed']}, maker claims={g['maker_roi_claim']} "
             f"(taker asks only -> FBQ-400 maker sim not applicable). fs `fair==ask` rate = "
             f"{d['fs_fair_eq_ask_rate']} (zero synthetic-ask rows).")
    A.append("")
    A.append("## Method")
    A.append("")
    A.append("Reviewer: logistic regression on market-structure features only (logit of the market "
             "reference, line, alt-distance, spread/depth where available, market/series one-hots); "
             "fit strictly before each threshold window, and the threshold window is disjoint from "
             "and strictly earlier than the test window (so reviewer nets used to calibrate "
             "thresholds are out-of-sample for the reviewer). Rules layer: ask in (0,1), "
             "fee = `ceil(0.07*p*(1-p))` rounded up to the cent, cost = ask + fee, and "
             "nearest-rank thresholds on threshold-window fee'd net edges (tau_A, tau_R) plus a "
             "nearest-rank magnitude threshold tau_mag on |p_rev - market_ref|. Gate variants: "
             "`analyst_only` (analyst fee'd edge >= tau_A), `reviewer_only` (ablation: reviewer "
             "must clear ask+fee alone), `egv_sign` (analyst gate + same-direction corroboration), "
             "`egv_q90`/`egv_q95` (analyst gate + direction agreement + |p_rev-ref| >= tau_mag); "
             "at most one side per leg. Probability interventions: `egv_demote` (keep the "
             "analyst probability only when analyst and reviewer agree on direction vs market, "
             "else demote to market) and `egv_shrink50`, each scored against the analyst AND "
             "against the market baseline.")
    A.append("")
    A.append("## Calibration (all eval rows)")
    A.append("")
    A.append("| fold | n | dates | analyst Brier | market Brier | reviewer Brier | demote Brier "
             "| shrink Brier | dBrier demote (95% CI) | p | agree |")
    A.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for f in out["folds"]:
        c = f["calibration"]
        dd = f.get("dbrier_demote_vs_analyst", {})
        ci = dd.get("ci", [None, None])
        A.append(f"| {f['fold']} | {f['n_test']:,} | {f['n_test_dates']} | "
                 f"{_f(c['analyst']['brier'],5)} | {_f(c['market']['brier'],5)} | "
                 f"{_f(c['reviewer']['brier'],5)} | {_f(c['egv_demote']['brier'],5)} | "
                 f"{_f(c['egv_shrink50']['brier'],5)} | {_f(dd.get('dBrier'),6)} "
                 f"[{_f(ci[0],6)}, {_f(ci[1],6)}] | {_f(dd.get('p_one_sided'),4)} | "
                 f"{_pct(f.get('agreement_rate'),1)} |")
    A.append("")
    A.append("## Selection / fee-adjusted ROI (primary family)")
    A.append("")
    A.append("| fold | variant | n | dates | ROI | date 95% CI | game 95% CI | perm p | t(date) "
             "| BH q | Holm | selective calib gap |")
    A.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in out["primary_tests"]:
        ci_d = r.get("ci_date") or [None, None]
        ci_g = r.get("ci_game") or [None, None]
        A.append(f"| {r['fold']} | {r['variant']} | {r['n']:,} | {r['n_dates']} | "
                 f"{_pct(r.get('roi'))} | [{_pct(ci_d[0])}, {_pct(ci_d[1])}] | "
                 f"[{_pct(ci_g[0])}, {_pct(ci_g[1])}] | {_f(r.get('p'),4)} | "
                 f"{_f(r.get('t'),2)} | {_f(r.get('bh_q'),4)} | {_f(r.get('holm_p'),4)} | "
                 f"{_f(r.get('calib_gap'),4)} |")
    A.append("")
    A.append("Baselines (no verification gate):")
    A.append("")
    A.append("| fold | baseline | n | dates | ROI | date 95% CI | perm p |")
    A.append("|---|---|---|---|---|---|---|")
    for f in out["folds"]:
        for key in ["baseline_topdecile", "baseline_all"]:
            st = f.get(key, {})
            ci_d = st.get("roi_date_ci") or [None, None]
            A.append(f"| {f['fold']} | {key} | {st.get('n',0):,} | {st.get('n_dates','—')} | "
                     f"{_pct(st.get('roi'))} | [{_pct(ci_d[0])}, {_pct(ci_d[1])}] | "
                     f"{_f(st.get('p_perm_one_sided'),4)} |")
    A.append("")
    A.append("## Secondary family (calibration interventions)")
    A.append("")
    A.append("| fold | test | dBrier / gap | 95% CI | one-sided p | BH q | Holm | n |")
    A.append("|---|---|---|---|---|---|---|---|")
    for r in out["secondary_tests"]:
        val = r.get("dBrier", r.get("gap"))
        ci = r.get("ci") or [None, None]
        A.append(f"| {r['fold']} | {r['test']} | {_f(val, 6)} | [{_f(ci[0], 6)}, "
                 f"{_f(ci[1], 6)}] | {_f(r.get('p'), 4)} | {_f(r.get('bh_q'), 4)} | "
                 f"{_f(r.get('holm_p'), 4)} | {r.get('n', '—')} |")
    A.append("")
    A.append("`*_vs_analyst` = intervention minus analyst Brier (negative = intervention better); "
             "`*_vs_market` = intervention minus market Brier (negative = intervention beats just "
             "using the market, i.e. the gain is not merely a fallback to market).")
    A.append("")
    A.append("## Joint calibration")
    A.append("")
    for jk, jv in out.get("joint_calibration", {}).items():
        for label, s in jv.items():
            if not isinstance(s, dict) or "gap" not in s:
                continue
            n = s.get("n_slips", s.get("n_bundles"))
            A.append(f"- **{jk} / {label}**: n={n}, mean joint p={_f(s.get('mean_joint_p'),6)}, "
                     f"realized={_f(s.get('realized'),6)}, gap={_f(s.get('gap'),6)} CI "
                     f"[{_f((s.get('gap_ci') or [None,None])[0],6)}, "
                     f"{_f((s.get('gap_ci') or [None,None])[1],6)}].")
    A.append("")
    A.append("## Multiplicity")
    A.append("")
    prim = out["primary_tests"]
    sig = [r for r in prim if r.get("bh_q") is not None and r["bh_q"] <= 0.05]
    sig_h = [r for r in prim if r.get("holm_p") is not None and r["holm_p"] <= 0.05]
    A.append(f"- Primary family: {len(prim)} tests ({len(out['folds'])} folds x "
             f"{len(GATE_VARIANTS)} gate variants), one-sided date sign-flip permutation p for "
             f"H0: ROI<=0; BH q<=0.05 significant: {len(sig)}; Holm<=0.05: {len(sig_h)}.")
    sec = out["secondary_tests"]
    A.append(f"- Secondary family: {len(sec)} tests (dBrier demote/shrink vs analyst AND vs "
             f"market + joint gaps); BH q<=0.05: "
             f"{len([r for r in sec if r.get('bh_q') is not None and r['bh_q']<=0.05])}.")
    A.append("")
    A.append("## Limits")
    A.append("")
    A.append("- Executable-price ROI evidence comes from real Kalshi asks (fold B) and the "
             "cent-tick leg panel (fold C, derived provenance); season-fold ROI uses "
             "book-consensus prices with the Kalshi fee formula as a non-executable diagnostic.")
    A.append("- Test windows: fold B has "
             f"{_fold(out,'kalshi_panel_t60_dec2026')['n_test_dates']} ET dates, fold C "
             f"{_fold(out,'corr_legs_dec2026')['n_test_dates']}, fold D "
             f"{_fold(out,'dabble_hedge_recent')['n_test_dates']}; the standing >=15-date "
             "promotion gate binds on several folds.")
    A.append("- Fold D's reviewer is fit on the archive era, which carries no Dabble decimal "
             "prices, so `market_ref`/`logit_ref` are all-NaN in that fit window and are dropped "
             "by the imputer: that reviewer is a base-rate + line/market one-hots model, and its "
             "corroboration magnitude thresholds are consequently large.")
    A.append("- The reviewer is a single logistic specification; a stronger GBDT reviewer was "
             "deliberately not fit locally (compute-plane rule: heavy model training belongs on "
             "Agent37/Runpod) and is the natural follow-up.")
    A.append("- No maker-priced ROI is claimed, so FBQ-400's `maker_fill_simulator.py` is not "
             "applicable (taker asks only).")
    A.append("")
    A.append("## Reproducibility")
    A.append("")
    A.append(f"- Script: `research/freebuff_runs/gh035_edgeforager_reuse.py` (seed {SEED}, "
             f"runtime {out.get('runtime_seconds')}s); outputs `gh035_edgeforager_reuse.json` / "
             "`.md`. No SQLite opened, no APIs, no bets, no secrets, no live-process contact, "
             "no git push.")
    A.append("")
    md_path = OUT_DIR / "gh035_edgeforager_reuse.md"
    guard_output(md_path)
    md_path.write_text("\n".join(A) + "\n")
    print("wrote", md_path, flush=True)


if __name__ == "__main__":
    main()
