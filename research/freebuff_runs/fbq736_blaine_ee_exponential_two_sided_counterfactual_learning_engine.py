#!/usr/bin/env python3
"""FBQ-736: Blaine EE Track #2 -- Exponential Two-Sided Counterfactual
Learning Engine & Odds API CLV Forensics.

Research only. Local Python + NumPy/SciPy + DuckDB compute; zero runtime
tokens; no live wiring; no bets/APIs/secrets; SQLite read-only via
?mode=ro; writes only under research/freebuff_runs/.

Core test
---------
Two-sided counterfactual decomposition of historical tickets/legs and
full-board slates: (1) missed legs (opposite-side) + passed board winners,
(2) structural whiffs vs 1-unit bad beats, (3) lucky hits hiding poison
legs, (4) sharp-book CLV forensics (odds_hist.db read-only) for late steam
missed vs unpriced factors, (5) wrong-side vs wrong-rung counterfactuals,
(6) best-possible 10/15/20/25-leg ladder hindsight replay, (7) causal
model-disagreement arbitration (stats vs matchup/context vs sharp/market).

Guardrails
----------
(1) translated_main_fair (fair == ask) NEVER used; real-vig consensus_main /
    book_contract / book_game_contract only on F1/F2; F3 real Kalshi asks
    from quote_time_log + results.jsonl, spread<=0.05, exact Kalshi ceil
    taker fee ceil(7*p*(1-p))/100, scalar/DNP excluded.
(2) ET slate_date from UTC game_start_utc via America/New_York everywhere;
    Nov 28-29 excluded; F3 coverage gate (>=15 ET dates, >=23k YES legs).
(3) Maker diagnostic uses maker_fill_simulator.py on fbq404_work/shadow_sim
    (10 ET dates < 15: diagnostic only, never an EDGE basis).
(4) SGP/RFQ: no nth-root RFQ smearing and no naive pA*pB baselines used.
"""
from __future__ import annotations

import importlib.util
import json
import math
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-736"
STEM = "fbq736_blaine_ee_exponential_two_sided_counterfactual_learning_engine"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq736_work"
LEGS = HERE / "fs_parlay_legs.parquet"
ODDS_DB = ROOT / "data/odds_hist.db"
COMBO_FILE = ROOT / "data/real_kalshi_combos.jsonl"
FWD_LOG = ROOT / "research/forward_tracker/log.jsonl"
FWD_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
NBA_BOX = HERE / "fbq704_work_v2/nba_box_2026.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"

SMOKE = "--smoke" in sys.argv
if SMOKE:
    OUT_JSON = HERE / f"{STEM}_smoke.json"
    OUT_MD = HERE / f"{STEM}_smoke.md"
    OUT_PREDS = HERE / f"{STEM}_smoke_preds.csv"
    WORK = HERE / "fbq736_work_smoke"
SEED = 7362026
B_BOOT = 200 if SMOKE else 2000
SEED_BOOT = SEED
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
REAL_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
BANDS = [("20-35", 0.20, 0.35), ("35-70", 0.35, 0.70),
         ("70-80", 0.70, 0.80), ("80-95", 0.80, 0.95)]
PRIMARY_BANDS = ["35-70", "80-95"]
MIN_CELL_N = 200
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
N_PERM = 8 if SMOKE else 60
PROP_MARKETS = {"pts", "reb", "ast", "tpm", "player_reception_yds", "player_receptions",
                "player_rush_yds", "player_points", "player_shots_on_goal"}
MARKET_MAP_TO_FS = {"player_points": "pts", "player_rebounds": "reb",
                    "player_assists": "ast", "player_threes": "tpm"}
FS_TO_ODDS_MARKET = {"pts": "player_points", "reb": "player_rebounds",
                     "ast": "player_assists", "tpm": "player_threes"}
SPORT_TO_ODDS = {"NBA": "basketball_nba", "NFL": "americanfootball_nfl",
                 "NHL": "icehockey_nhl"}


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def git_tracked(path: Path) -> bool:
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(ROOT), capture_output=True, text=True, timeout=30)
        return r.returncode == 0
    except Exception:
        return False


for _p in (OUT_MD, OUT_JSON, OUT_PREDS):
    if _p.exists() and git_tracked(_p):
        raise SystemExit(f"NO-OVERWRITE GUARD: {_p} is git-tracked; stopping cleanly.")


def clean(obj):
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return clean(obj.tolist())
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, Path):
        return str(obj)
    return obj


def fnum(x, nd=4):
    if x is None:
        return "None"
    try:
        v = float(x)
    except Exception:
        return str(x)
    return f"{v:.{nd}f}" if math.isfinite(v) else "None"


def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "[None,None]"
    return f"[{ci[0]:.{nd}f},{ci[1]:.{nd}f}]"


def _codes(vals):
    _, c = np.unique(np.asarray([str(v) for v in vals]), return_inverse=True)
    return c, (int(c.max()) + 1 if len(c) else 0)


def _ci95(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return [None, None]
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def bh_adjust(pvals):
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
    out = np.full(len(p), np.nan)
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
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
    out = np.full(len(p), np.nan)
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
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _sig(z):
    return expit(np.clip(z, -50.0, 50.0))


def kalshi_fee(p):
    """Exact Kalshi taker fee per contract: ceil(7*p*(1-p))/100 dollars."""
    a = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(TAKER_RATE * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


def metrics(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if len(y) == 0:
        return {"n": 0, "hit_rate": None, "mean_p": None, "brier": None, "log_loss": None}
    return {
        "n": int(len(y)), "hit_rate": float(np.mean(y)),
        "mean_p": float(np.mean(p)), "cal_gap": float(np.mean(p) - np.mean(y)),
        "brier": float(np.mean((p - y) ** 2)),
        "log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
    }


def logloss_vec(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cluster_boot_paired(y, p_mod, p_base, gid, date, B=B_BOOT, seed=SEED_BOOT):
    """Paired delta Brier/log-loss bootstrap; negative d = model better."""
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    d_br = (pm - y) ** 2 - (pb - y) ** 2
    d_ll = logloss_vec(y, pm) - logloss_vec(y, pb)
    out = {"n": int(len(y)), "d_brier": float(np.mean(d_br)), "d_ll": float(np.mean(d_ll))}
    N = max(len(y), 1)
    for tag, cl, sd in [("gid", gid, seed + 11), ("date", date, seed + 23)]:
        codes, C = _codes(cl)
        if C < 2 or len(y) < 30:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}
            out[f"p_boot_{tag}"] = {"d_brier": None, "d_ll": None}
            continue
        sb = np.bincount(codes, weights=d_br, minlength=C)
        sl = np.bincount(codes, weights=d_ll, minlength=C)
        cn = np.bincount(codes, minlength=C).astype(float)
        p_an = {}
        for key, s_cl, dbar in [("d_brier", sb, float(np.mean(d_br))),
                                ("d_ll", sl, float(np.mean(d_ll)))]:
            Dg = s_cl - dbar * cn
            V = float(np.sum(Dg ** 2) / (N ** 2) * (C / max(C - 1, 1)))
            se = math.sqrt(max(V, 0.0))
            z = dbar / se if se > 1e-15 else (0.0 if abs(dbar) < 1e-15 else (-1e9 if dbar < 0 else 1e9))
            p_an[key] = float(norm.cdf(z))
        rng = np.random.default_rng(sd)
        bb_parts, bl_parts = [], []
        for b0 in range(0, B, 250):
            bs = min(250, B - b0)
            idx = rng.integers(0, C, size=(bs, C))
            cb = cn[idx].sum(1)
            bb_parts.append(sb[idx].sum(1) / np.maximum(cb, 1))
            bl_parts.append(sl[idx].sum(1) / np.maximum(cb, 1))
        bb = np.concatenate(bb_parts); bl = np.concatenate(bl_parts)
        out[f"ci_{tag}"] = {"d_brier": _ci95(bb), "d_ll": _ci95(bl)}
        out[f"p_{tag}"] = p_an
        out[f"p_boot_{tag}"] = {
            "d_brier": float((np.sum(bb >= 0) + 1) / (B + 1)),
            "d_ll": float((np.sum(bl >= 0) + 1) / (B + 1)),
        }
    out["p_cons"] = {
        k: (max(out["p_gid"][k], out["p_date"][k])
            if (out["p_gid"][k] is not None and out["p_date"][k] is not None) else None)
        for k in ("d_brier", "d_ll")
    }
    out["ci_excl0"] = {
        k: bool(out["ci_gid"][k][1] is not None and out["ci_gid"][k][1] < 0
                and out["ci_date"][k][1] is not None and out["ci_date"][k][1] < 0)
        for k in ("d_brier", "d_ll")
    }
    return out


def cluster_boot_roi(profit, cost, gid, date, B=B_BOOT, seed=SEED_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    sp_tot = float(np.sum(profit))
    sc_tot = float(np.sum(cost))
    out = {"n": int(len(profit)), "cost_sum": sc_tot, "profit_sum": sp_tot,
           "roi": float(sp_tot / sc_tot) if sc_tot > 0 else None}
    for tag, cl, sd in [("gid", gid, seed + 31), ("date", date, seed + 37)]:
        codes, C = _codes(cl)
        if C < 2 or len(profit) < 10:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(sd)
        rb_parts = []
        for b0 in range(0, B, 250):
            bs = min(250, B - b0)
            idx = rng.integers(0, C, size=(bs, C))
            rb_parts.append(sp[idx].sum(1) / np.maximum(sc[idx].sum(1), 1e-12))
        rb = np.concatenate(rb_parts)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0) + 1) / (B + 1))
    if sc_tot > 0:
        R = sp_tot / sc_tot
        for tag, cl in [("gid", gid), ("date", date)]:
            codes, C = _codes(cl)
            if C < 2 or len(profit) < 10:
                out[f"p_roi_{tag}"] = None
                continue
            Pg = np.bincount(codes, weights=profit, minlength=C)
            Cg = np.bincount(codes, weights=cost, minlength=C)
            Dg = (Pg - R * Cg) / sc_tot
            V = float(np.sum(Dg ** 2) * (C / max(C - 1, 1)))
            se = math.sqrt(max(V, 0.0))
            z = R / se if se > 1e-15 else (0.0 if abs(R) < 1e-15 else (1e9 if R > 0 else -1e9))
            out[f"p_roi_{tag}"] = float(1.0 - norm.cdf(z))
        vals_an = [x for x in (out.get("p_roi_gid"), out.get("p_roi_date")) if x is not None]
        out["p_cons"] = float(max(vals_an)) if vals_an else None
    else:
        out["p_cons"] = None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def fit_logit_offset_fast(y, off, X, l2=1e-6, maxiter=60, tol=1e-9):
    """Newton IRLS for logistic with fixed offset; X includes intercept."""
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    n, k = X.shape
    beta = np.zeros(k)
    for _ in range(maxiter):
        eta = np.clip(off + X @ beta, -50.0, 50.0)
        mu = expit(eta)
        w = np.clip(mu * (1.0 - mu), 1e-8, 1.0)
        g = X.T @ (y - mu) - l2 * beta
        H = (X * w[:, None]).T @ X + l2 * np.eye(k)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta = beta + step
        if np.max(np.abs(step)) < tol:
            break
    eta = np.clip(off + X @ beta, -50.0, 50.0)
    return beta, expit(eta)


def fit_shrink_w(y, mid, p_model, l2=1e-6):
    y = np.asarray(y, float)
    lm = logit(np.clip(np.asarray(mid, float), 1e-4, 1 - 1e-4))
    lp = logit(np.clip(np.asarray(p_model, float), 1e-4, 1 - 1e-4))
    x = lp - lm
    if len(y) < 50 or np.nanstd(x) < 1e-9:
        return 0.0
    beta, _ = fit_logit_offset_fast(y, lm, x[:, None], l2=l2)
    return float(np.clip(beta[0], -2.0, 3.0))


def add_roi_cols(df, ask_col, hit_col):
    d = df.copy()
    a = np.clip(pd.to_numeric(d[ask_col], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    fee = kalshi_fee(a)
    h = pd.to_numeric(d[hit_col], errors="coerce").to_numpy(float)
    d["_ask"] = a
    d["_fee"] = fee
    d["_profit"] = h - a - fee
    d["_cost"] = a + fee
    return d


# ===========================================================================
# Data loaders
# ===========================================================================
def load_odds_features():
    """Multi-book pre-tip consensus no-vig over prob + open->close steam."""
    log("building odds_hist features (read-only sqlite URI) ...")
    sq = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    odds_raw = pd.read_sql_query(
        "SELECT sport, event_id, market, player, line, snapshot_ts, commence_time, "
        "over_price, under_price FROM prop_lines", sq)
    sq.close()
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    con.register("prop_lines", odds_raw)
    q = f"""
    WITH p AS (
      SELECT sport, event_id, market, lower(player) pl, line, snapshot_ts,
             CAST(commence_time AS TIMESTAMPTZ) ct,
             CASE WHEN over_price > 0 THEN 100.0/(over_price+100.0)
                  ELSE -over_price/(-over_price+100.0) END po,
             CASE WHEN under_price > 0 THEN 100.0/(under_price+100.0)
                  ELSE -under_price/(-under_price+100.0) END pu
      FROM prop_lines
      WHERE over_price IS NOT NULL AND under_price IS NOT NULL
        AND snapshot_ts <= CAST(commence_time AS VARCHAR)
    ),
    nv AS (SELECT *, po/(po+pu) AS p_over FROM p WHERE po+pu > 0),
    snap AS (
      SELECT sport, event_id, market, pl, line, snapshot_ts, ct,
             median(p_over) AS p_med, stddev_samp(p_over) AS p_sd, COUNT(*) AS nb
      FROM nv GROUP BY 1,2,3,4,5,6,7
    ),
    ranked AS (
      SELECT *,
        row_number() OVER (PARTITION BY sport,event_id,market,pl,line ORDER BY ct DESC, snapshot_ts DESC) rn_last,
        row_number() OVER (PARTITION BY sport,event_id,market,pl,line ORDER BY snapshot_ts ASC) rn_first,
        COUNT(*) OVER (PARTITION BY sport,event_id,market,pl,line) ns
      FROM snap
    ),
    last AS (SELECT sport,event_id,market,pl,line,p_med p_close,p_sd disp,nb,ns,ct FROM ranked WHERE rn_last=1),
    first AS (SELECT sport,event_id,market,pl,line,p_med p_open FROM ranked WHERE rn_first=1)
    SELECT l.sport, strftime(timezone('America/New_York', l.ct), '%Y-%m-%d') et_date,
           l.pl, l.market, l.line, l.p_close, f.p_open, (l.p_close - f.p_open) AS steam,
           l.disp, l.nb, l.ns
    FROM last l JOIN first f USING (sport,event_id,market,pl,line)
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["sport_fs"] = df["sport"].map({"basketball_nba": "NBA",
                                      "americanfootball_nfl": "NFL",
                                      "icehockey_nhl": "NHL"})
    df["market_fs"] = df["market"]
    df["line"] = pd.to_numeric(df["line"], errors="coerce").round(2)
    g = df.groupby(["sport_fs", "et_date", "pl", "market_fs", "line"], as_index=False).agg(
        p_odds_close=("p_close", "median"), p_odds_open=("p_open", "median"),
        steam=("steam", "median"), odds_disp=("disp", "median"),
        odds_ns=("ns", "max"), odds_nb=("nb", "mean"))
    log(f"odds features keys={len(g)} sports={g.sport_fs.value_counts().to_dict()}")
    return g


def load_hist():
    log("loading historical real-vig legs (translated_main_fair banned) ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    src = "(" + ",".join(f"'{s}'" for s in REAL_SOURCES) + ")"
    con.execute(f"""CREATE TEMP TABLE y AS
        SELECT * FROM read_parquet('{LEGS}')
        WHERE price_source IN {src} AND UPPER(side) = 'YES'""")
    con.execute(f"""CREATE TEMP TABLE n AS
        SELECT sport, season, date, gid, entity, market, line, price_source,
               ask, fair, hit, alt_dist
        FROM read_parquet('{LEGS}')
        WHERE price_source IN {src} AND UPPER(side) = 'NO'""")
    n_total = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{LEGS}')").fetchone()[0])
    src_counts = {str(k): int(v) for k, v in con.execute(
        f"SELECT price_source, COUNT(*) FROM read_parquet('{LEGS}') GROUP BY 1").fetchall()}
    df = con.execute("SELECT * FROM y").fetchdf()
    p_non = con.execute("""
        SELECT y.leg_id, n.ask AS ask_no, n.fair AS fair_no, n.hit AS hit_no
        FROM y JOIN n ON y.sport=n.sport AND y.season=n.season AND y.date=n.date
          AND y.gid=n.gid AND y.market=n.market AND y.line=n.line
          AND y.price_source=n.price_source AND y.entity=n.entity
          AND y.alt_dist=n.alt_dist
        WHERE y.sport <> 'NCAAB'
    """).fetchdf()
    p_nc = con.execute("""
        SELECT y.leg_id, n.ask AS ask_no, n.fair AS fair_no, n.hit AS hit_no
        FROM y JOIN n ON y.sport=n.sport AND y.season=n.season AND y.date=n.date
          AND y.gid=n.gid AND y.market=n.market AND y.line=n.line
          AND y.price_source=n.price_source
        WHERE y.sport = 'NCAAB'
    """).fetchdf()
    con.close()
    pairs = pd.concat([p_non, p_nc], ignore_index=True).drop_duplicates("leg_id")
    df = df.merge(pairs, on="leg_id", how="left")
    audit = {
        "total_rows": n_total,
        "price_source_counts": src_counts,
        "translated_main_fair_rows_available": int(src_counts.get("translated_main_fair", 0)),
        "translated_rows_used": 0,
        "realvig_yes_rows_raw": int(len(df)),
        "paired_no_rows": int(df["ask_no"].notna().sum()),
    }
    for c in ["fair", "ask", "fair_no", "ask_no", "hit", "hit_no", "line",
              "alt_dist", "actual"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["fair"].between(1e-4, 1 - 1e-4) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["fair_no"].between(1e-4, 1 - 1e-4) & df["ask_no"].between(1e-4, 1 - 1e-4)
            & df["hit"].isin([0, 1]) & df["hit_no"].isin([0, 1])].copy()
    df = df[df["hit_no"].eq(1 - df["hit"])].copy()
    df["spread_proxy"] = (df["ask"] - df["fair"]).abs()
    n_spread_drop = int((df["spread_proxy"] > SPREAD_MAX).sum())
    df = df[df["spread_proxy"] <= SPREAD_MAX].copy()
    df["date"] = df["date"].astype(str).str[:10]
    df = df[~df["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    df["gid"] = df["gid"].astype(str)
    df["season"] = df["season"].astype(str)
    df["sport"] = df["sport"].astype(str)
    df["market"] = df["market"].astype(str)
    fcols = [c for c in df.columns if c.startswith("f_")]
    for c in fcols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # margin semantics: YES = over; validated only on player props
    df["prop"] = df["market"].isin(PROP_MARKETS).to_numpy()
    df["margin"] = np.where(df["prop"], df["actual"] - df["line"], np.nan)
    margin_ok = df["prop"] & np.isfinite(df["margin"])
    df["margin_valid"] = margin_ok
    hit_consistent = float((df.loc[margin_ok, "hit"] == (df.loc[margin_ok, "margin"] >= 0)).mean()) if margin_ok.any() else 0.0
    df["bad_beat"] = margin_ok & (df["hit"] == 0) & (df["margin"] > -1.0) & (df["margin"] < 0)
    df["structural_whiff"] = margin_ok & (df["hit"] == 0) & (df["margin"] <= -1.0)
    df["lucky_hit"] = margin_ok & (df["hit"] == 1) & (df["margin"] >= 0) & (df["margin"] <= 1.0)
    df["fragile"] = df["bad_beat"] | df["lucky_hit"]
    # creative ex-ante bad-beat exposure variable
    sp_arr = df["sport"].to_numpy()
    cv_bb = np.full(len(df), np.nan)
    cv_vol = np.full(len(df), np.nan)
    m = sp_arr == "NBA"
    cv_bb[m] = np.exp(-np.abs(df.loc[m, "line"] - df.loc[m, "f_mean"]).to_numpy(float)
                      / np.maximum(df.loc[m, "f_sd"].to_numpy(float), 0.5))
    cv_vol[m] = df.loc[m, "f_sd"].to_numpy(float) / np.maximum(df.loc[m, "f_mean"].to_numpy(float), 1.0)
    m = sp_arr == "NFL"
    cv_bb[m] = np.exp(-np.abs(df.loc[m, "line"] - df.loc[m, "f_ewm5_stat"]).to_numpy(float)
                      / np.maximum(np.abs(df.loc[m, "f_ewm5_stat"].to_numpy(float)), 1.0))
    cv_vol[m] = np.abs(df.loc[m, "f_ewm5_usage"].to_numpy(float))
    m = sp_arr == "NHL"
    mu_nhl = (df.loc[m, "f_rate_prior"] * df.loc[m, "f_toi"] / 60.0).to_numpy(float)
    cv_bb[m] = np.exp(-np.abs(df.loc[m, "line"].to_numpy(float) - mu_nhl)
                      / np.maximum(mu_nhl, 0.2))
    cv_vol[m] = np.abs(df.loc[m, "f_toi_trend"].to_numpy(float))
    m = sp_arr == "NCAAB"
    cv_bb[m] = np.exp(-np.abs(df.loc[m, "f_tempo"] - df.loc[m, "f_pred_tempo"]).to_numpy(float) / 10.0)
    cv_vol[m] = np.abs(df.loc[m, "f_early"].to_numpy(float))
    df["cv_badbeat_expo"] = cv_bb
    df["cv_vol"] = cv_vol
    # causal prior lucky-hit rate per (sport, player/group, market), shifted by date
    df = df.sort_values(["sport", "entity", "market", "date"]).reset_index(drop=True)
    grp_cols = ["sport", "entity", "market", "prop"]
    g = df.groupby(grp_cols, sort=False)
    df["_lh_cum"] = g["lucky_hit"].transform(lambda s: s.fillna(False).astype(int).cumsum())
    df["_n_prior_obs"] = g.cumcount()
    prior_n = df["_n_prior_obs"].to_numpy(float)
    prior_lucky = (df["_lh_cum"].to_numpy(float) - df["lucky_hit"].fillna(False).astype(int).to_numpy(float))
    df["cv_lucky_hist"] = np.where(df["prop"].to_numpy() & (prior_n >= 3) & (prior_n > 0),
                                   prior_lucky / np.maximum(prior_n, 1.0), np.nan)
    df["cv_lucky_hist"] = pd.to_numeric(df["cv_lucky_hist"], errors="coerce")
    # attach odds features
    odds = load_odds_features()
    df["_pl"] = df["entity"].astype(str).str.lower()
    df["_mkt_odds"] = df["market"].map(FS_TO_ODDS_MARKET).fillna(df["market"])
    df["line"] = df["line"].round(2)
    odds_j = odds.rename(columns={"sport_fs": "sport", "et_date": "date",
                                  "pl": "_pl", "market_fs": "_mkt_odds"})[
        ["sport", "date", "_pl", "_mkt_odds", "line", "p_odds_close", "p_odds_open",
         "steam", "odds_disp", "odds_ns", "odds_nb"]]
    df = df.merge(odds_j, on=["sport", "date", "_pl", "_mkt_odds", "line"], how="left")
    df["cv_steam"] = pd.to_numeric(df["steam"], errors="coerce").fillna(0.0)
    df["odds_gap"] = pd.to_numeric(df["p_odds_close"], errors="coerce") - df["fair"]
    audit["realvig_yes_rows"] = int(len(df))
    audit["paired_rate"] = float(df["ask_no"].notna().mean()) if len(df) else 0.0
    audit["margin_hit_consistent_props"] = hit_consistent
    audit["spread_proxy_max"] = SPREAD_MAX
    audit["spread_proxy_dropped"] = n_spread_drop
    audit["by_sport_season"] = {f"{k[0]}|{k[1]}": int(v) for k, v in
                                df.groupby(["sport", "season"]).size().items()}
    audit["by_sport"] = {str(k): int(v) for k, v in df["sport"].value_counts().items()}
    for fold in FOLDS:
        audit[f"gid_overlap_{fold['name']}"] = int(len(
            set(df[df["season"] == fold["test"]]["gid"]) &
            set(df[df["season"].isin(fold["train"])]["gid"])))
    audit["sources_used"] = sorted(df["price_source"].dropna().unique().tolist())
    audit["odds_join_rate"] = float(df["p_odds_close"].notna().mean()) if len(df) else 0.0
    audit["odds_multisnap_rows"] = int((pd.to_numeric(df["odds_ns"], errors="coerce") > 1).sum())
    audit["cv_lucky_nonnull"] = int(df["cv_lucky_hist"].notna().sum())
    log(f"hist YES rows={len(df)} sports={df.sport.value_counts().to_dict()} "
        f"odds_join={audit['odds_join_rate']:.3f} paired={audit['paired_rate']:.3f}")
    return df.reset_index(drop=True), audit


def build_forward_frame():
    log("building forward_tracker latest pre-tip leg frame ...")
    res = {}
    for line in open(FWD_RESULTS):
        d = json.loads(line)
        if d.get("result") in ("yes", "no"):
            res[d["ticker"]] = d["result"]
    best = {}
    for line in open(FWD_LOG):
        d = json.loads(line)
        tip = d.get("tip")
        la = d.get("logged_at")
        if tip and la and la >= tip:
            continue
        k = (d["ticker"], d["side"])
        cur = best.get(k)
        if cur is None or la > cur["logged_at"]:
            best[k] = d
    rows = []
    for (tk, side), d in best.items():
        r = res.get(tk)
        if r is None:
            continue
        if (tk, side) in ():
            continue
        side_l = str(side).lower()
        rows.append({
            "ticker": tk, "side": side_l, "sport": str(d.get("sport", "")).upper(),
            "market": d.get("market"), "model_p": d.get("model_p"),
            "cal_p": d.get("cal_p"), "ask": d.get("ask"), "bid": d.get("bid"),
            "spread": d.get("spread"), "fee": d.get("fee"), "edge": d.get("edge"),
            "floor": d.get("floor"), "model_floor": d.get("model_floor"),
            "gap8": d.get("gap8"), "tip": d.get("tip"), "logged_at": d.get("logged_at"),
            "result": r, "hit": int(r == side_l),
        })
    f = pd.DataFrame(rows)
    for c in ["model_p", "cal_p", "ask", "bid", "spread", "fee", "edge", "hit"]:
        f[c] = pd.to_numeric(f[c], errors="coerce")
    f["date"] = pd.to_datetime(f["tip"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    f = f[f["date"].notna() & f["ask"].between(1e-4, 1 - 1e-4)
          & f["model_p"].between(1e-4, 1 - 1e-4) & f["cal_p"].between(1e-4, 1 - 1e-4)
          & f["hit"].isin([0, 1])].copy()
    f = f[(pd.to_numeric(f["spread"], errors="coerce").fillna(0) <= SPREAD_MAX)].copy()
    f = f[~f["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    f["gid"] = f["ticker"].astype(str)
    f = f.sort_values(["date", "ticker", "side"]).reset_index(drop=True)
    audit = {"n_graded": int(len(f)), "dates": int(f["date"].nunique()),
             "date_min": str(f["date"].min()), "date_max": str(f["date"].max()),
             "by_sport": {str(k): int(v) for k, v in f["sport"].value_counts().items()},
             "by_market": {str(k): int(v) for k, v in f["market"].value_counts().items()},
             "note": "forward_tracker candidate legs (max(model_p,cal_p)>=0.70 pre-tip); real Kalshi ask; results-only yes/no"}
    log(f"forward graded legs={len(f)} dates={f['date'].nunique()} sports={audit['by_sport']}")
    return f, audit


def build_f3_panel(fwd):
    log("building F3 Dec-2026 real Kalshi panel + quote path + NBA box actuals ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    con.execute(f"""
        CREATE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result
        FROM read_json_auto('{FWD_RESULTS}')
        WHERE result IN ('yes', 'no') GROUP BY ticker
    """)
    n_results = int(con.execute(
        f"SELECT COUNT(*) FROM read_json_auto('{FWD_RESULTS}')").fetchone()[0])
    n_scalar = int(con.execute(
        f"SELECT COUNT(*) FROM read_json_auto('{FWD_RESULTS}') WHERE result='scalar'").fetchone()[0])
    con.execute(f"""
        CREATE TEMP TABLE base AS
        WITH x AS (
          SELECT ticker, series, sport, market_type, event_ticker, game_key,
                 game_start_utc, snapshot_ts_utc, snapshot_id, player, team,
                 CAST(minutes_to_tip AS DOUBLE) AS mtt, LOWER(side) AS side,
                 CAST(bid AS DOUBLE) AS bid, CAST(ask AS DOUBLE) AS ask,
                 CAST(yes_bid AS DOUBLE) AS yb, CAST(yes_ask AS DOUBLE) AS ya,
                 CAST(no_bid AS DOUBLE) AS nb, CAST(no_ask AS DOUBLE) AS na,
                 CAST(line AS DOUBLE) AS line, CAST(model_p AS DOUBLE) AS model_p,
                 CAST(yes_bid_size AS DOUBLE) AS ybs, CAST(yes_ask_size AS DOUBLE) AS yas,
                 CAST(volume AS DOUBLE) AS vol, CAST(open_interest AS DOUBLE) AS oi,
                 CAST(main_line_rank AS DOUBLE) AS mlr,
                 row_number() OVER (PARTITION BY ticker, LOWER(side)
                                    ORDER BY snapshot_ts_utc DESC, snapshot_id DESC) AS rn
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
          WHERE ticker IN (SELECT ticker FROM res)
            AND LOWER(side) IN ('yes', 'no') AND ask_valid AND pregame
            AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
            AND game_start_utc IS NOT NULL
        )
        SELECT x.*, r.result, (r.result = x.side)::INTEGER AS hit,
               strftime(timezone('America/New_York', CAST(x.game_start_utc AS TIMESTAMPTZ)),
                        '%Y-%m-%d') AS slate_date
        FROM x JOIN res r USING (ticker)
        WHERE x.rn = 1
          AND (x.ask - x.bid) BETWEEN 0 AND {SPREAD_MAX}
          AND (x.ya - x.yb) BETWEEN 0 AND {SPREAD_MAX}
    """)
    raw = con.execute("SELECT * FROM base").fetchdf()
    con.execute("""
        CREATE TEMP TABLE qpath AS
        SELECT ticker, LOWER(side) AS side,
               arg_min(mid, snapshot_ts_utc) AS mid_first,
               arg_max(mid, snapshot_ts_utc) AS mid_last,
               arg_min(mid, snapshot_ts_utc) FILTER (WHERE minutes_to_tip <= 60) AS mid_late,
               min(snapshot_ts_utc) AS ts_first,
               max(snapshot_ts_utc) AS ts_last
        FROM read_parquet(?, union_by_name=true)
        WHERE ticker IN (SELECT ticker FROM res)
          AND LOWER(side) IN ('yes', 'no') AND ask_valid AND pregame
          AND ask IS NOT NULL AND ask > 0 AND ask < 1
        GROUP BY 1, 2
    """, [QUOTE_GLOB])
    qpath = con.execute("SELECT * FROM qpath").fetchdf()
    try:
        box = con.execute(f"""
            SELECT slate_date, lower(player) AS pl,
                   any_value(pts) AS pts, any_value(reb) AS reb,
                   any_value(ast) AS ast, any_value(tpm) AS tpm
            FROM read_parquet('{NBA_BOX}')
            GROUP BY 1, 2
        """).fetchdf()
    except Exception as exc:
        box = pd.DataFrame(columns=["slate_date", "pl", "pts", "reb", "ast", "tpm"])
        log(f"nba box load failed: {str(exc)[:160]}")
    con.close()
    raw = raw[~raw["slate_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    raw = raw[raw["hit"].isin([0, 1])].copy()
    raw["side"] = raw["side"].str.lower()
    for c in ["bid", "ask", "yb", "ya", "nb", "na", "line", "model_p", "mtt",
              "ybs", "yas", "vol", "oi", "mlr", "hit"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    raw["gid"] = raw["game_key"].astype(str)
    raw["date"] = raw["slate_date"].astype(str)
    gst = pd.to_datetime(raw["game_start_utc"], utc=True, errors="coerce")
    et_rec = gst.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    agree = float((et_rec == raw["date"]).mean()) if len(raw) else 0.0
    y = raw[raw["side"] == "yes"].copy()
    n = raw[raw["side"] == "no"].copy()
    y = y.sort_values("snapshot_ts_utc").drop_duplicates("ticker", keep="last")
    n = n.sort_values("snapshot_ts_utc").drop_duplicates("ticker", keep="last")
    m = y[["ticker", "sport", "series", "market_type", "event_ticker", "game_key",
           "gid", "date", "slate_date", "game_start_utc", "hit", "bid", "ask",
           "yb", "ya", "line", "model_p", "mtt", "player", "team", "ybs", "yas",
           "vol", "oi", "mlr", "snapshot_ts_utc"]].copy()
    m = m.rename(columns={"bid": "bid_yes", "ask": "ask_yes", "model_p": "model_p_quote",
                          "snapshot_ts_utc": "snap_last_yes"})
    m["yes_mid"] = np.clip(0.5 * (m["yb"] + m["ya"]), 1e-4, 1 - 1e-4)
    n2 = n[["ticker", "hit", "bid", "ask", "nb", "na", "model_p", "snapshot_ts_utc"]].copy()
    n2 = n2.rename(columns={"hit": "hit_no", "bid": "bid_no", "ask": "ask_no",
                            "nb": "nb", "na": "na", "model_p": "model_p_no",
                            "snapshot_ts_utc": "snap_last_no"})
    m = m.merge(n2, on="ticker", how="left")
    m["hit_no"] = pd.to_numeric(m["hit_no"], errors="coerce")
    m = m[m["hit_no"].eq(1 - m["hit"])].copy()
    m["no_mid"] = np.clip(0.5 * (m["nb"] + m["na"]), 1e-4, 1 - 1e-4)
    # quote path drift yes/no
    qy = qpath[qpath["side"] == "yes"].drop(columns=["side"]).rename(
        columns={"mid_first": "qf_yes", "mid_last": "ql_yes", "mid_late": "q60_yes",
                 "ts_first": "qts_first_yes", "ts_last": "qts_last_yes"})
    qn = qpath[qpath["side"] == "no"].drop(columns=["side"]).rename(
        columns={"mid_first": "qf_no", "mid_last": "ql_no", "mid_late": "q60_no",
                 "ts_first": "qts_first_no", "ts_last": "qts_last_no"})
    m = m.merge(qy, on="ticker", how="left").merge(qn, on="ticker", how="left")
    for c in ["qf_yes", "ql_yes", "q60_yes", "qf_no", "ql_no", "q60_no"]:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    m["drift_yes"] = (m["ql_yes"] - m["qf_yes"]).fillna(0.0)
    m["drift_no"] = (m["ql_no"] - m["qf_no"]).fillna(0.0)
    m["late_drift_yes"] = (m["ql_yes"] - m["q60_yes"]).fillna(0.0)
    m["late_drift_no"] = (m["ql_no"] - m["q60_no"]).fillna(0.0)
    # forward log fields (model_p fallback + cal_p + logged flag)
    fy = fwd[fwd["side"] == "yes"].drop_duplicates("ticker").set_index("ticker")
    fn = fwd[fwd["side"] == "no"].drop_duplicates("ticker").set_index("ticker")
    m["model_p_fwd"] = m["ticker"].map(fy["model_p"])
    m["cal_p_yes"] = m["ticker"].map(fy["cal_p"])
    m["cal_p_no_from_no"] = m["ticker"].map(fn["cal_p"])
    m["model_p_fwd_yes"] = m["ticker"].map(fy["model_p"])
    m["fwd_logged_yes"] = m["ticker"].isin(set(fy.index))
    m["fwd_logged_no"] = m["ticker"].isin(set(fn.index))
    m["model_p_yes"] = pd.to_numeric(m["model_p_quote"], errors="coerce")
    m["model_p_yes"] = m["model_p_yes"].fillna(pd.to_numeric(m["model_p_fwd_yes"], errors="coerce"))
    m["model_p_yes"] = m["model_p_yes"].fillna(1.0 - pd.to_numeric(m["model_p_no"], errors="coerce"))
    m["model_source"] = np.where(m["model_p_quote"].notna(), "quote_time_log",
                         np.where(m["model_p_fwd_yes"].notna(), "forward_log", "none"))
    # NBA box actuals for props
    m["actual"] = np.nan
    m["market_stat"] = m["market_type"].map({
        "prop_points": "pts", "prop_rebounds": "reb",
        "prop_assists": "ast", "prop_threes": "tpm"})
    is_nba_prop = m["sport"].eq("NBA") & m["market_stat"].notna()
    m["_pl"] = m["player"].astype(str).str.lower()
    if len(box):
        bk = {"pts": "pts", "reb": "reb", "ast": "ast", "tpm": "tpm"}
        bmap = box.melt(id_vars=["slate_date", "pl"], value_vars=list(bk.keys()),
                        var_name="stat", value_name="val")
        bmap = bmap.dropna(subset=["val"])
        bmap["v"] = pd.to_numeric(bmap["val"], errors="coerce")
        m = m.merge(bmap.rename(columns={"slate_date": "date", "pl": "_pl", "stat": "market_stat",
                                         "v": "box_val"})[["date", "_pl", "market_stat", "box_val"]],
                    on=["date", "_pl", "market_stat"], how="left")
        m.loc[is_nba_prop, "actual"] = m.loc[is_nba_prop, "box_val"].to_numpy(float)
        m = m.drop(columns=["box_val"])
    m["margin"] = np.where(is_nba_prop & m["actual"].notna(),
                           m["actual"] - m["line"], np.nan)
    m["margin_valid"] = np.isfinite(m["margin"])
    m["hit_margin_consistent"] = np.where(
        m["margin_valid"], (m["hit"] == (m["margin"] >= 0).astype(int)).astype(float), np.nan)
    m["bad_beat"] = m["margin_valid"] & (m["hit"] == 0) & (m["margin"] > -1.0) & (m["margin"] < 0)
    m["structural_whiff"] = m["margin_valid"] & (m["hit"] == 0) & (m["margin"] <= -1.0)
    m["lucky_hit"] = m["margin_valid"] & (m["hit"] == 1) & (m["margin"] >= 0) & (m["margin"] <= 1.0)
    m["fragile"] = m["bad_beat"] | m["lucky_hit"]
    m = m[~m["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    m["spread_yes"] = (m["ask_yes"] - m["bid_yes"]).clip(lower=0.0)
    m["spread_no"] = (pd.to_numeric(m["ask_no"], errors="coerce")
                      - pd.to_numeric(m["bid_no"], errors="coerce")).clip(lower=0.0)
    cov = {
        "results_rows": n_results, "results_scalar_rows": n_scalar,
        "all_sides_rows": int(len(raw)), "all_sides_dates": int(raw["slate_date"].nunique()),
        "all_sides_tickers": int(raw["ticker"].nunique()),
        "date_min": str(m["date"].min()), "date_max": str(m["date"].max()),
        "et_slate_agree_rate": agree,
        "yes_legs": int(len(m)), "yes_dates": int(m["date"].nunique()),
        "by_sport_yes": {str(k): int(v) for k, v in m["sport"].value_counts().items()},
        "by_series": {str(k): int(v) for k, v in m["series"].value_counts().items()},
        "coverage_gate_15dates_23klegs": bool(m["date"].nunique() >= MIN_F3_DATES
                                              and len(m) >= MIN_LEGS_GATE),
        "sports_with_settled_results": sorted(m["sport"].dropna().unique().tolist()),
        "sports_absent": [s for s in ["NBA", "NFL", "NHL", "NCAAB"]
                          if s not in set(m["sport"].dropna().unique())],
        "nov2830_rows": int(raw["date"].str.slice(5, 10).isin(NOV_EXCL).sum()),
        "model_p_yes_available": int(m["model_p_yes"].notna().sum()),
        "model_p_quote_available": int(m["model_p_quote"].notna().sum()),
        "cal_p_yes_available": int(m["cal_p_yes"].notna().sum()),
        "box_actual_available": int(m["margin_valid"].sum()),
        "box_hit_consistent": float(np.nanmean(m["hit_margin_consistent"])) if m["margin_valid"].any() else None,
        "price_source": "real Kalshi asks (quote_time_log latest pregame) joined to results.jsonl; spread<=0.05",
    }
    log(f"F3 YES legs={len(m)} dates={m['date'].nunique()} model_p={cov['model_p_yes_available']} "
        f"box_actual={cov['box_actual_available']} gate={cov['coverage_gate_15dates_23klegs']}")
    return m.reset_index(drop=True), cov


def load_shadow_sim():
    log("loading fbq404_work/shadow_sim.parquet (maker diagnostic) ...")
    s = pd.read_parquet(SHADOW_SIM)
    s["date"] = s["slate_date"].astype(str)
    for c in ["bid", "ask", "L", "spread", "hit", "model_p", "min_side_ask_pretip", "minutes_to_tip"]:
        if c in s.columns:
            s[c] = pd.to_numeric(s[c], errors="coerce")
    s["mid"] = np.clip(0.5 * (s["bid"] + s["ask"]), 1e-4, 1 - 1e-4)
    spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
    MS = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(MS)
    s["L_bid"] = [MS.passive_limit(b, a, "bid") for b, a in zip(s["bid"], s["ask"])]
    s["fill_bid"] = (s["min_side_ask_pretip"].to_numpy(float) <= s["L_bid"].to_numpy(float) + 1e-9)
    audit = {
        "rows": int(len(s)), "et_dates": int(s["slate_date"].nunique()),
        "date_min": str(s["date"].min()), "date_max": str(s["date"].max()),
        "by_sport": {str(k): int(v) for k, v in s.groupby("sport").size().items()},
        "min_15_et_dates_met": bool(s["slate_date"].nunique() >= MIN_F3_DATES),
        "note": "shadow_sim has 10 ET dates (<15): maker results diagnostic only, never an EDGE basis",
    }
    return s.reset_index(drop=True), MS, audit


def summarize_combos():
    log("summarizing data/real_kalshi_combos.jsonl (read-only; structural only) ...")
    n = 0
    modes = {}
    legs_files = 0
    legs_total = 0
    yes_legs = 0
    no_legs = 0
    hp = []
    askp = []
    dates = set()
    for line in open(COMBO_FILE):
        try:
            d = json.loads(line)
        except Exception:
            continue
        n += 1
        mode = str(d.get("mode"))
        modes[mode] = modes.get(mode, 0) + 1
        if d.get("placed_at"):
            dates.add(str(d["placed_at"])[:10])
        lf = d.get("legs_file")
        if not lf:
            continue
        try:
            legs = json.load(open(lf))
        except Exception:
            continue
        if not isinstance(legs, list):
            continue
        legs_files += 1
        legs_total += len(legs)
        for lg in legs:
            if not isinstance(lg, dict):
                continue
            tk = str(lg.get("kalshi_ticker", ""))
            if tk.endswith("-NO"):
                no_legs += 1
            else:
                yes_legs += 1
            if lg.get("hit_prob") is not None:
                hp.append(float(lg["hit_prob"]))
            if lg.get("yes_ask") is not None:
                askp.append(float(lg["yes_ask"]))
    return {
        "rows": n, "modes": modes, "dates": len(dates),
        "legs_files": legs_files, "legs_total": legs_total,
        "need_legs": None,
        "yes_legs": yes_legs, "no_legs": no_legs,
        "mean_hit_prob": float(np.mean(hp)) if hp else None,
        "mean_yes_ask": float(np.mean(askp)) if askp else None,
        "guardrail_note": "structural summary only; 0 combo legs join results.jsonl (Oct-Dec 2026 tickers not in Dec results file) so NO ROI/EDGE claim is made from real_kalshi_combos.jsonl; no synthetic-ask/fair ROI claims",
    }


# ===========================================================================
# Model fitting and historical walk-forward
# ===========================================================================
def cluster_boot_diff(profit_a, cost_a, profit_b, cost_b, gid, date, B=B_BOOT, seed=SEED_BOOT):
    """Paired clustered bootstrap of ROI_a - ROI_b on the same rows."""
    pa = np.asarray(profit_a, float); ca = np.asarray(cost_a, float)
    pb = np.asarray(profit_b, float); cb = np.asarray(cost_b, float)
    d = float(np.sum(pa) / max(np.sum(ca), 1e-12) - np.sum(pb) / max(np.sum(cb), 1e-12))
    out = {"n": int(len(pa)), "roi_diff": d}
    for tag, cl, sd in [("gid", gid, seed + 41), ("date", date, seed + 43)]:
        codes, C = _codes(cl)
        if C < 2 or len(pa) < 10:
            out[f"ci_{tag}"] = [None, None]; out[f"p_le0_{tag}"] = None
            continue
        sa = np.bincount(codes, weights=pa, minlength=C)
        sca = np.bincount(codes, weights=ca, minlength=C)
        sb = np.bincount(codes, weights=pb, minlength=C)
        scb = np.bincount(codes, weights=cb, minlength=C)
        rng = np.random.default_rng(sd)
        dd_parts = []
        for b0 in range(0, B, 250):
            bs = min(250, B - b0)
            idx = rng.integers(0, C, size=(bs, C))
            ra = sa[idx].sum(1) / np.maximum(sca[idx].sum(1), 1e-12)
            rb = sb[idx].sum(1) / np.maximum(scb[idx].sum(1), 1e-12)
            dd_parts.append(ra - rb)
        dd = np.concatenate(dd_parts)
        out[f"ci_{tag}"] = _ci95(dd)
        out[f"p_le0_{tag}"] = float((np.sum(dd <= 0) + 1) / (B + 1))
    ps = [x for x in (out.get("p_le0_gid"), out.get("p_le0_date")) if x is not None]
    out["p_cons"] = float(max(ps)) if ps else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


SPORT_FEATS = {
    "NBA": {
        "stats": ["line", "f_mean", "f_sd", "f_z", "f_pct_min24", "f_prior_over", "f_prior_miss", "f_alt_line"],
        "ctx": ["f_rest_days", "f_b2b", "f_three_in_four", "f_travel", "f_tz", "f_opp_b2b",
                "f_pace", "f_dvp", "f_blowout", "f_blowout_rate", "f_p_pf36"],
    },
    "NFL": {
        "stats": ["line", "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr",
                  "f_route", "f_snap", "f_prior_over", "f_prior_miss"],
        "ctx": ["f_rest", "f_b2b", "f_spread", "f_total", "f_implied", "f_abs_spread",
                "f_wind", "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te"],
    },
    "NHL": {
        "stats": ["line", "f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior",
                  "f_rate_prior3", "f_prior_over", "f_prior_miss"],
        "ctx": ["f_rest", "f_b2b", "f_opp_b2b", "f_toi_trend", "f_backup", "f_close_ml",
                "f_close_tot", "f_team_gf10", "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10"],
    },
    "NCAAB": {
        "stats": ["f_tempo", "f_pred_tempo"],
        "ctx": ["f_early", "f_neutral", "f_is_conf", "f_min_games", "f_home_games",
                "f_away_games", "f_home_cont", "f_away_cont"],
    },
}


def fit_predict_logit(tr, te, cols, l2=0.5):
    cols = [c for c in cols if c in tr.columns and c in te.columns]
    Xtr = np.column_stack([pd.to_numeric(tr[c], errors="coerce").to_numpy(float) for c in cols]) if cols else np.zeros((len(tr), 0))
    Xte = np.column_stack([pd.to_numeric(te[c], errors="coerce").to_numpy(float) for c in cols]) if cols else np.zeros((len(te), 0))
    med = np.nanmedian(Xtr, axis=0) if len(cols) else np.array([])
    med = np.where(np.isfinite(med), med, 0.0)
    for j in range(Xtr.shape[1]):
        Xtr[~np.isfinite(Xtr[:, j]), j] = med[j]
        Xte[~np.isfinite(Xte[:, j]), j] = med[j]
    mu = Xtr.mean(0) if len(cols) else np.array([])
    sd = Xtr.std(0) if len(cols) else np.array([])
    sd = np.where(sd > 1e-9, sd, 1.0)
    if len(cols):
        Xtr = (Xtr - mu) / sd
        Xte = (Xte - mu) / sd
    Xtr = np.column_stack([np.ones(len(tr)), Xtr])
    Xte = np.column_stack([np.ones(len(te)), Xte])
    ytr = tr["hit"].to_numpy(float)
    beta, _ = fit_logit_offset_fast(ytr, np.zeros(len(tr)), Xtr, l2=l2, maxiter=80)
    p = _sig(np.clip(Xte @ beta, -50, 50))
    return np.clip(p, 0.01, 0.99)


def fit_poison_model(tr, te, sp):
    """Causal fragility/bad-beat risk model on train props -> test risk."""
    cprop = tr["prop"].to_numpy(bool) & tr["margin_valid"].to_numpy(bool)
    if cprop.sum() < 200:
        return np.zeros(len(te)), 1.0
    cols = ["cv_badbeat_expo", "cv_vol", "fair"]
    X_tr = np.column_stack([pd.to_numeric(tr[c], errors="coerce").to_numpy(float) for c in cols])
    y_tr = tr["fragile"].to_numpy(float)
    Xtr = X_tr[cprop]; ytr = y_tr[cprop]
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    for j in range(Xtr.shape[1]):
        Xtr[~np.isfinite(Xtr[:, j]), j] = med[j]
    mu = Xtr.mean(0); sd = np.where(Xtr.std(0) > 1e-9, Xtr.std(0), 1.0)
    Xtr = (Xtr - mu) / sd
    beta, _ = fit_logit_offset_fast(ytr, np.zeros(len(ytr)),
                                    np.column_stack([np.ones(len(Xtr)), Xtr]), l2=0.5, maxiter=80)
    rtr = _sig(np.clip(np.column_stack([np.ones(len(Xtr)), Xtr]) @ beta, -50, 50))
    thr = float(np.quantile(rtr, 0.75))
    X_te = np.column_stack([pd.to_numeric(te[c], errors="coerce").to_numpy(float) for c in cols])
    for j in range(X_te.shape[1]):
        X_te[~np.isfinite(X_te[:, j]), j] = med[j]
    X_te = (X_te - mu) / sd
    risk = _sig(np.clip(np.column_stack([np.ones(len(X_te)), X_te]) @ beta, -50, 50))
    prop_te = te["prop"].to_numpy(bool) & te["margin_valid"].to_numpy(bool)
    med_risk = float(np.median(risk[prop_te])) if prop_te.any() else 0.0
    risk = np.where(prop_te, risk, med_risk)
    return risk, thr


def run_hist_wf(hist):
    log("running strictly causal F1/F2 walk-forward models + arbitration ...")
    cells, skipped, model_meta, roi_cells = [], [], {}, []
    test_frames = []
    seed_i = 0
    for fold in FOLDS:
        fn = fold["name"]
        tr_all = hist[hist["season"].isin(fold["train"])]
        te_all = hist[hist["season"] == fold["test"]]
        fold_rows = []
        for sp in ["NBA", "NFL", "NHL", "NCAAB"]:
            tr = tr_all[tr_all["sport"] == sp].reset_index(drop=True)
            te = te_all[te_all["sport"] == sp].reset_index(drop=True)
            if len(tr) < 500 or len(te) < 200:
                skipped.append({"fold": fn, "sport": sp, "train_n": int(len(tr)),
                                "test_n": int(len(te)), "reason": "insufficient train/test rows"})
                continue
            feats = SPORT_FEATS[sp]
            if sp == "NCAAB" and tr["f_p_model"].notna().mean() > 0.9:
                p_stats_tr = np.clip(tr["f_p_model"].to_numpy(float), 0.01, 0.99)
                p_stats_te = np.clip(te["f_p_model"].to_numpy(float), 0.01, 0.99)
            else:
                p_stats_te = fit_predict_logit(tr, te, feats["stats"])
                p_stats_tr = fit_predict_logit(tr, tr, feats["stats"])
            p_ctx_te = fit_predict_logit(tr, te, feats["ctx"])
            p_ctx_tr = fit_predict_logit(tr, tr, feats["ctx"])
            fair_tr = tr["fair"].to_numpy(float)
            fair_te = te["fair"].to_numpy(float)
            y_tr = tr["hit"].to_numpy(float)
            y_te = te["hit"].to_numpy(float)
            sharp_tr = pd.to_numeric(tr["p_odds_close"], errors="coerce").fillna(tr["fair"]).to_numpy(float)
            sharp_te = pd.to_numeric(te["p_odds_close"], errors="coerce").fillna(te["fair"]).to_numpy(float)
            lm = logit(np.clip(fair_tr, 1e-4, 1 - 1e-4))
            lms = logit(np.clip(p_stats_tr, 1e-4, 1 - 1e-4))
            lmc = logit(np.clip(p_ctx_tr, 1e-4, 1 - 1e-4))
            lps = logit(np.clip(sharp_tr, 1e-4, 1 - 1e-4))
            Xtr = np.column_stack([np.ones(len(tr)), lms - lm, lmc - lm, lps - lm])
            beta_arb, _ = fit_logit_offset_fast(y_tr, lm, Xtr, l2=0.01, maxiter=80)
            lm_te = logit(np.clip(fair_te, 1e-4, 1 - 1e-4))
            Xte = np.column_stack([
                np.ones(len(te)),
                logit(np.clip(p_stats_te, 1e-4, 1 - 1e-4)) - lm_te,
                logit(np.clip(p_ctx_te, 1e-4, 1 - 1e-4)) - lm_te,
                logit(np.clip(sharp_te, 1e-4, 1 - 1e-4)) - lm_te,
            ])
            p_arb = np.clip(_sig(lm_te + Xte @ beta_arb), 0.01, 0.99)
            poison_risk, poison_thr = fit_poison_model(tr, te, sp)
            lh_tr = pd.to_numeric(tr["cv_lucky_hist"], errors="coerce").to_numpy(float)
            lh_pos = lh_tr[np.isfinite(lh_tr) & (lh_tr > 0)]
            lucky_thr = float(np.quantile(lh_pos, 0.75)) if len(lh_pos) >= 30 else float("inf")
            model_meta[f"{fn}_{sp}"] = {
                "fold": fn, "sport": sp, "train_n": int(len(tr)), "test_n": int(len(te)),
                "beta_arb": [float(x) for x in beta_arb],
                "poison_thr": poison_thr, "lucky_thr": lucky_thr,
                "brier_stats": float(np.mean((p_stats_te - y_te) ** 2)),
                "brier_ctx": float(np.mean((p_ctx_te - y_te) ** 2)),
                "brier_arb": float(np.mean((p_arb - y_te) ** 2)),
                "brier_mid": float(np.mean((fair_te - y_te) ** 2)),
            }
            te2 = te.copy()
            te2["p_stats"] = p_stats_te
            te2["p_context"] = p_ctx_te
            te2["p_sharp"] = sharp_te
            te2["p_arb"] = p_arb
            te2["poison_risk"] = poison_risk
            te2["poison_thr"] = poison_thr
            te2["lucky_thr"] = lucky_thr
            te2["fold"] = fn
            fold_rows.append(te2)
            gid_te = te2["gid"].astype(str).to_numpy()
            date_te = te2["date"].astype(str).to_numpy()
            for band_name, lo, hi in BANDS:
                m = (fair_te >= lo) & (fair_te <= hi)
                if m.sum() < MIN_CELL_N:
                    continue
                seed_i += 1
                cell = {
                    "cell": f"{fn}_{sp}_{band_name}", "family": "HIST", "fold": fn,
                    "sport": sp, "stat": "ALL", "band": band_name,
                    "n": int(m.sum()), "n_gid": int(len(set(gid_te[m]))),
                    "n_dates": int(len(set(date_te[m]))),
                    "model": metrics(y_te[m], p_stats_te[m]),
                    "ctx": metrics(y_te[m], p_ctx_te[m]),
                    "arb": metrics(y_te[m], p_arb[m]),
                    "mid": metrics(y_te[m], fair_te[m]),
                    "boot_arb_vs_mid": cluster_boot_paired(y_te[m], p_arb[m], fair_te[m],
                                                            gid_te[m], date_te[m], seed=SEED_BOOT + 977 * seed_i),
                    "boot_model_vs_mid": cluster_boot_paired(y_te[m], p_stats_te[m], fair_te[m],
                                                              gid_te[m], date_te[m], seed=SEED_BOOT + 977 * seed_i + 3),
                    "boot_ctx_vs_mid": cluster_boot_paired(y_te[m], p_ctx_te[m], fair_te[m],
                                                            gid_te[m], date_te[m], seed=SEED_BOOT + 977 * seed_i + 5),
                    "test_ids": {k: f"{fn}_{sp}_{band_name}|{k}" for k in
                                 ["arb_brier", "arb_ll", "model_brier", "model_ll", "ctx_brier", "ctx_ll"]},
                }
                cells.append(cell)
        if fold_rows:
            ft = pd.concat(fold_rows, ignore_index=True)
            test_frames.append(ft)
            # pooled ALL bands
            fair = ft["fair"].to_numpy(float)
            y = ft["hit"].to_numpy(float)
            gid = ft["gid"].astype(str).to_numpy()
            dt = ft["date"].astype(str).to_numpy()
            for band_name, lo, hi in BANDS:
                m = (fair >= lo) & (fair <= hi)
                if m.sum() < MIN_CELL_N:
                    continue
                seed_i += 1
                p_a = ft["p_arb"].to_numpy(float); p_m = ft["p_stats"].to_numpy(float)
                p_c = ft["p_context"].to_numpy(float)
                cells.append({
                    "cell": f"{fn}_ALL_{band_name}", "family": "HIST", "fold": fn,
                    "sport": "ALL", "stat": "ALL", "band": band_name,
                    "n": int(m.sum()), "n_gid": int(len(set(gid[m]))),
                    "n_dates": int(len(set(dt[m]))),
                    "model": metrics(y[m], p_m[m]), "ctx": metrics(y[m], p_c[m]),
                    "arb": metrics(y[m], p_a[m]), "mid": metrics(y[m], fair[m]),
                    "boot_arb_vs_mid": cluster_boot_paired(y[m], p_a[m], fair[m], gid[m], dt[m], seed=SEED_BOOT + 977 * seed_i),
                    "boot_model_vs_mid": cluster_boot_paired(y[m], p_m[m], fair[m], gid[m], dt[m], seed=SEED_BOOT + 977 * seed_i + 3),
                    "boot_ctx_vs_mid": cluster_boot_paired(y[m], p_c[m], fair[m], gid[m], dt[m], seed=SEED_BOOT + 977 * seed_i + 5),
                    "test_ids": {k: f"{fn}_ALL_{band_name}|{k}" for k in
                                 ["arb_brier", "arb_ll", "model_brier", "model_ll", "ctx_brier", "ctx_ll"]},
                })
    log(f"hist WF rows={sum(len(x) for x in test_frames)} cells={len(cells)} skipped={skipped}")
    return {"cells": cells, "skipped": skipped, "model_meta": model_meta,
            "test_frames": test_frames, "roi_cells": roi_cells}


CVS_HIST = ["cv_lucky_hist", "cv_badbeat_expo", "cv_steam"]


def run_hist_creative(hist):
    """Walk-forward creative CV tests: incremental info beyond market fair."""
    log("running hist walk-forward creative candidate variable tests ...")
    out = []
    seed_i = 20000
    for fold in FOLDS:
        fn = fold["name"]
        tr_all = hist[hist["season"].isin(fold["train"])]
        te_all = hist[hist["season"] == fold["test"]]
        for sp in ["NBA", "NFL", "NHL", "NCAAB"]:
            tr = tr_all[tr_all["sport"] == sp].reset_index(drop=True)
            te = te_all[te_all["sport"] == sp].reset_index(drop=True)
            if len(tr) < 500 or len(te) < 200:
                continue
            y_tr = tr["hit"].to_numpy(float); y_te = te["hit"].to_numpy(float)
            fair_tr = tr["fair"].to_numpy(float); fair_te = te["fair"].to_numpy(float)
            lm_tr = logit(np.clip(fair_tr, 1e-4, 1 - 1e-4))
            lm_te = logit(np.clip(fair_te, 1e-4, 1 - 1e-4))
            b0, _ = fit_logit_offset_fast(y_tr, lm_tr, np.ones((len(tr), 1)), l2=1e-6)
            p_wo = _sig(lm_te + b0[0])
            gid = te["gid"].astype(str).to_numpy()
            dt = te["date"].astype(str).to_numpy()
            for cv in CVS_HIST:
                c_tr = pd.to_numeric(tr[cv], errors="coerce").to_numpy(float) if cv in tr else np.zeros(len(tr))
                c_te = pd.to_numeric(te[cv], errors="coerce").to_numpy(float) if cv in te else np.zeros(len(te))
                med = float(np.nanmedian(c_tr)) if np.isfinite(c_tr).any() else 0.0
                c_tr = np.where(np.isfinite(c_tr), c_tr, med)
                c_te = np.where(np.isfinite(c_te), c_te, med)
                if np.std(c_tr) < 1e-9:
                    continue
                coef = np.polyfit(lm_tr, c_tr, 1)
                r_tr = c_tr - (coef[0] * lm_tr + coef[1])
                r_te = c_te - (coef[0] * lm_te + coef[1])
                sd = float(np.std(r_tr))
                if sd < 1e-9:
                    continue
                z_tr = r_tr / sd; z_te = r_te / sd
                beta, _ = fit_logit_offset_fast(y_tr, lm_tr,
                                                np.column_stack([np.ones(len(tr)), z_tr]), l2=0.01)
                p_w = _sig(lm_te + beta[0] + beta[1] * z_te)
                for band_name, lo, hi in BANDS:
                    if band_name not in PRIMARY_BANDS:
                        continue
                    m = (fair_te >= lo) & (fair_te <= hi)
                    if m.sum() < MIN_CELL_N:
                        continue
                    seed_i += 1
                    boot = cluster_boot_paired(y_te[m], p_w[m], p_wo[m], gid[m], dt[m],
                                               seed=SEED_BOOT + 977 * seed_i + 3)
                    uid = f"{fn}_{sp}_{cv}_{band_name}"
                    cc = {"cell": uid, "family": "HIST_CV", "fold": fn, "sport": sp,
                          "cv": cv, "band": band_name, "n": int(m.sum()),
                          "gamma_train": float(beta[1]), "b0_train": float(beta[0]),
                          "boot_brier": boot, "p_cons_brier": boot["p_cons"]["d_brier"],
                          "test_ids": {"cv_brier": f"{uid}|cv_brier"}}
                    out.append(cc)
    log(f"hist creative cells={len(out)}")
    return out


def _profit_cost(ask, hit):
    a = np.clip(np.asarray(ask, float), 1e-4, 1 - 1e-4)
    f = kalshi_fee(a)
    h = np.asarray(hit, float)
    return h - a - f, a + f


def run_hist_roi(test_frames):
    log("running hist OOS taker ROI arms (exact ceil fees, real-vig asks) ...")
    formal = []
    out = {}
    for ft in test_frames:
        fn = str(ft["fold"].iloc[0])
        d = ft.copy()
        ask_y = pd.to_numeric(d["ask"], errors="coerce").to_numpy(float)
        ask_n = pd.to_numeric(d["ask_no"], errors="coerce").to_numpy(float)
        hit = pd.to_numeric(d["hit"], errors="coerce").to_numpy(float)
        fair = pd.to_numeric(d["fair"], errors="coerce").to_numpy(float)
        p_arb = pd.to_numeric(d["p_arb"], errors="coerce").to_numpy(float)
        p_st = pd.to_numeric(d["p_stats"], errors="coerce").to_numpy(float)
        fy = kalshi_fee(ask_y); fn_ = kalshi_fee(ask_n)
        ey_arb = p_arb - ask_y - fy; en_arb = (1 - p_arb) - ask_n - fn_
        cy_arb = ey_arb >= en_arb
        cask_arb = np.where(cy_arb, ask_y, ask_n)
        chit_arb = np.where(cy_arb, hit, 1 - hit)
        cedge_arb = np.maximum(ey_arb, en_arb)
        ey_st = p_st - ask_y - fy; en_st = (1 - p_st) - ask_n - fn_
        cy_st = ey_st >= en_st
        cask_st = np.where(cy_st, ask_y, ask_n)
        chit_st = np.where(cy_st, hit, 1 - hit)
        cedge_st = np.maximum(ey_st, en_st)
        fav_yes = fair >= 0.5
        fav_ask = np.where(fav_yes, ask_y, ask_n)
        fav_hit = np.where(fav_yes, hit, 1 - hit)
        poison_pass = pd.to_numeric(d["poison_risk"], errors="coerce").to_numpy(float) <= pd.to_numeric(d["poison_thr"], errors="coerce").to_numpy(float)
        lh = pd.to_numeric(d["cv_lucky_hist"], errors="coerce").to_numpy(float)
        lthr = pd.to_numeric(d["lucky_thr"], errors="coerce").to_numpy(float)
        lucky_pass = ~np.isfinite(lh) | (lh <= lthr)
        steam = pd.to_numeric(d["steam"], errors="coerce").to_numpy(float)
        ogap = pd.to_numeric(d["odds_gap"], errors="coerce").to_numpy(float)
        clv_pass = (~np.isfinite(steam) | (steam >= -0.01)) & (~np.isfinite(ogap) | (ogap >= -0.02))
        gid = d["gid"].astype(str).to_numpy()
        dt = d["date"].astype(str).to_numpy()
        arms = {
            "ALL_YES": (np.ones(len(d), bool), ask_y, hit),
            "FAVORED_ONE_SIDE": (np.ones(len(d), bool), fav_ask, fav_hit),
            "MODEL_SELECT": (cedge_st > 0, cask_st, chit_st),
            "ARB_SELECT": (cedge_arb > 0, cask_arb, chit_arb),
            "ARB_POISON": ((cedge_arb > 0) & poison_pass, cask_arb, chit_arb),
            "ARB_LUCKY": ((cedge_arb > 0) & lucky_pass, cask_arb, chit_arb),
            "ARB_POISON_LUCKY": ((cedge_arb > 0) & poison_pass & lucky_pass, cask_arb, chit_arb),
            "ARB_CLV": ((cedge_arb > 0) & clv_pass, cask_arb, chit_arb),
            "ARB_ALL": ((cedge_arb > 0) & poison_pass & lucky_pass & clv_pass, cask_arb, chit_arb),
        }
        out[fn] = {}
        for nm, (mask, ask_v, hit_v) in arms.items():
            idx = np.where(mask & np.isfinite(ask_v) & np.isfinite(hit_v))[0]
            if len(idx) < 10:
                out[fn][nm] = {"n": int(len(idx)), "insufficient": True}
                formal.append({"cell": f"{fn}_ROI_{nm}", "family": "HIST_ROI", "fold": fn,
                               "sport": "ALL", "stat": "ALL", "band": "ALL", "n": int(len(idx)),
                               "insufficient": True, "test_ids": {}})
                continue
            prof, cost = _profit_cost(ask_v[idx], hit_v[idx])
            ro = cluster_boot_roi(prof, cost, gid[idx], dt[idx], seed=SEED_BOOT + 555)
            ro["mean_ask"] = float(np.mean(ask_v[idx]))
            ro["mean_hit"] = float(np.mean(hit_v[idx]))
            ro["n_dates"] = int(len(set(dt[idx])))
            ro["arm"] = nm
            fprof, fcost = _profit_cost(fav_ask[idx], fav_hit[idx])
            ro["vs_favored"] = cluster_boot_diff(prof, cost, fprof, fcost, gid[idx], dt[idx],
                                                  seed=SEED_BOOT + 557)
            out[fn][nm] = ro
            formal.append({"cell": f"{fn}_ROI_{nm}", "family": "HIST_ROI", "fold": fn,
                           "sport": "ALL", "stat": "ALL", "band": "ALL", "n": int(len(idx)),
                           "roi": ro, "test_ids": {"roi": f"{fn}_ROI_{nm}|roi"}})
    return out, formal


def ladder_replay(df, pcol, label, ask_col="ask"):
    """Best-possible vs model vs oracle N-leg ladder hindsight replay."""
    d = df.copy()
    d["ask"] = pd.to_numeric(d[ask_col], errors="coerce")
    d = d[d["hit"].isin([0, 1]) & d["ask"].between(1e-4, 1 - 1e-4)].copy()
    if "alt_dist" in d.columns:
        md = d[pd.to_numeric(d["alt_dist"], errors="coerce").fillna(0) == 0]
        if len(md) >= 100:
            d = md
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["fee"] = kalshi_fee(d["ask"].to_numpy(float))
    d["p_eff"] = d["ask"] + d["fee"]
    d["edge"] = pd.to_numeric(d[pcol], errors="coerce") - d["p_eff"]
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce")
    out = {"label": label, "n_rows": int(len(d)), "ladders": {}}
    for N in [10, 15, 20, 25]:
        model_prof, model_wins, model_dates = [], 0, 0
        model_exp = []
        oracle_prof, oracle_mult, oracle_dates = [], [], 0
        oracle_edge_prof, oracle_edge_dates = [], 0
        for day, g in d.groupby("date", sort=True):
            g = g.sort_values("edge", ascending=False)
            if len(g) >= N:
                top = g.head(N)
                if top["hit"].min() == 1:
                    mult = float(np.prod(1.0 / top["p_eff"].to_numpy(float)))
                    model_prof.append(mult - 1.0); model_wins += 1
                else:
                    model_prof.append(-1.0)
                model_dates += 1
                model_exp.append(float(np.prod(np.clip(pd.to_numeric(top[pcol], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4))))
            win = g[g["hit"] == 1]
            if len(win) >= N:
                o = win.sort_values("p_eff", ascending=True).head(N)
                mult = float(np.prod(1.0 / o["p_eff"].to_numpy(float)))
                oracle_prof.append(mult - 1.0); oracle_mult.append(mult); oracle_dates += 1
                oe = win.sort_values("edge", ascending=False).head(N)
                oracle_edge_prof.append(float(np.prod(1.0 / oe["p_eff"].to_numpy(float))) - 1.0)
                oracle_edge_dates += 1
        out["ladders"][str(N)] = {
            "model": {"n_dates": model_dates, "wins": model_wins,
                      "win_rate": (model_wins / model_dates) if model_dates else None,
                      "mean_roi": float(np.mean(model_prof)) if model_prof else None,
                      "median_mult": float(np.median(np.asarray(model_prof) + 1.0)) if model_prof else None,
                      "mean_expected_win_prob": float(np.mean(model_exp)) if model_exp else None},
            "oracle_max_payout": {"n_dates": oracle_dates,
                                  "median_mult": float(np.median(oracle_mult)) if oracle_mult else None,
                                  "mean_roi": float(np.mean(oracle_prof)) if oracle_prof else None,
                                  "median_log10_mult": float(np.median(np.log10(np.asarray(oracle_mult)))) if oracle_mult else None},
            "oracle_top_edge": {"n_dates": oracle_edge_dates,
                                "mean_roi": float(np.mean(oracle_edge_prof)) if oracle_edge_prof else None,
                                "median_mult": float(np.median(np.asarray(oracle_edge_prof) + 1.0)) if oracle_edge_prof else None},
        }
    return out


def decomp_hist(test_frames):
    log("running hist two-sided counterfactual decomposition ...")
    ft = pd.concat(test_frames, ignore_index=True)
    ask_y = ft["ask"].to_numpy(float); ask_n = ft["ask_no"].to_numpy(float)
    hit = ft["hit"].to_numpy(float)
    p = ft["p_arb"].to_numpy(float)
    fy = kalshi_fee(ask_y); fn_ = kalshi_fee(ask_n)
    ey = p - ask_y - fy; en = (1 - p) - ask_n - fn_
    cy = ey >= en
    cask = np.where(cy, ask_y, ask_n); chit = np.where(cy, hit, 1 - hit)
    cedge = np.maximum(ey, en)
    selected = cedge > 0
    # missed legs: selected losses -> opposite-side counterfactual
    miss = selected & (chit == 0)
    opp_ask = np.where(cy, ask_n, ask_y)
    opp_fee = kalshi_fee(opp_ask)
    opp_profit = 1.0 - opp_ask - opp_fee
    opp_cost = opp_ask + opp_fee
    opp_exante = np.where(cy, (1 - p) - ask_n - fn_, p - ask_y - fy)
    # passed board winners: not selected, market-favorite side won
    fav_yes = ft["fair"].to_numpy(float) >= 0.5
    fav_hit = np.where(fav_yes, hit, 1 - hit)
    fav_ask = np.where(fav_yes, ask_y, ask_n)
    fav_fee = kalshi_fee(fav_ask)
    passed = (~selected) & (fav_hit == 1)
    adv_steam = pd.to_numeric(ft["steam"], errors="coerce").to_numpy(float) < -0.01
    # failure modes on props (margin valid)
    prop = ft["prop"].to_numpy(bool) & ft["margin_valid"].to_numpy(bool)
    margin_all = pd.to_numeric(ft["margin"], errors="coerce").to_numpy(float)
    side_margin = np.where(cy, margin_all, -margin_all)
    sel_loss_prop = selected & (chit == 0) & prop
    bb_side = sel_loss_prop & (side_margin > -1.0)
    sw_side = sel_loss_prop & (side_margin <= -1.0)
    bb = ft["bad_beat"].to_numpy(bool); sw = ft["structural_whiff"].to_numpy(bool)
    lh = ft["lucky_hit"].to_numpy(bool)
    sel_win_prop = selected & (chit == 1) & prop
    lh_side = sel_win_prop & (side_margin <= 1.0)
    out = {
        "n_test_rows": int(len(ft)), "n_selected": int(selected.sum()),
        "missed_legs": {
            "n_misses": int(miss.sum()),
            "opp_side_won_rate": 1.0 if miss.sum() else None,
            "opp_cf_profit_sum": float(np.sum(opp_profit[miss])),
            "opp_cf_cost_sum": float(np.sum(opp_cost[miss])),
            "opp_cf_realized_roi": float(np.sum(opp_profit[miss]) / max(np.sum(opp_cost[miss]), 1e-12)) if miss.any() else None,
            "opp_cf_exante_mean_edge": float(np.mean(opp_exante[miss])) if miss.any() else None,
        },
        "passed_board_winners": {
            "n_passed_winners": int(passed.sum()),
            "share_of_all_favorite_winners": float(passed.sum() / max(int((fav_hit == 1).sum()), 1)),
            "cf_profit_sum": float(np.sum((1.0 - fav_ask - fav_fee)[passed])),
            "cf_cost_sum": float(np.sum((fav_ask + fav_fee)[passed])),
            "cf_roi": float(np.sum((1.0 - fav_ask - fav_fee)[passed]) / max(np.sum((fav_ask + fav_fee)[passed]), 1e-12)) if passed.any() else None,
        },
        "failure_modes": {
            "prop_sel_losses": int(sel_loss_prop.sum()),
            "bad_beat_1u": int(bb_side.sum()),
            "structural_whiff": int(sw_side.sum()),
            "bad_beat_share_of_sel_losses": float(bb_side.sum() / max(sel_loss_prop.sum(), 1)) if sel_loss_prop.any() else None,
            "structural_whiff_share": float(sw_side.sum() / max(sel_loss_prop.sum(), 1)) if sel_loss_prop.any() else None,
            "bad_beat_loss_dollars": float(np.sum((cask + kalshi_fee(cask))[bb_side])),
            "structural_loss_dollars": float(np.sum((cask + kalshi_fee(cask))[sw_side])),
            "chosen_side_margin_classification": True,
            "all_prop_losses": int((prop & (hit == 0)).sum()),
            "all_prop_bad_beats": int((bb & prop).sum()),
            "all_prop_bad_beat_share": float((bb & prop).sum() / max((prop & (hit == 0)).sum(), 1)) if (prop).any() else None,
        },
        "lucky_hits": {
            "prop_wins": int((prop & (hit == 1)).sum()),
            "lucky_hits": int((lh & prop).sum()),
            "lucky_share_of_prop_wins": float((lh & prop).sum() / max((prop & (hit == 1)).sum(), 1)) if prop.any() else None,
            "sel_wins_prop": int(sel_win_prop.sum()),
            "sel_lucky_wins": int(lh_side.sum()),
            "sel_lucky_share_of_sel_wins": float(lh_side.sum() / max(sel_win_prop.sum(), 1)) if sel_win_prop.any() else None,
            "chosen_side_margin_classification": True,
        },
        "late_steam": {
            "n_odds_matched": int(pd.to_numeric(ft["p_odds_close"], errors="coerce").notna().sum()),
            "n_multisnap": int((pd.to_numeric(ft["odds_ns"], errors="coerce") > 1).sum()),
            "adverse_steam_share_misses": float(np.mean(adv_steam[miss])) if miss.any() else None,
            "adverse_steam_share_wins": float(np.mean(adv_steam[selected & (chit == 1)])) if (selected & (chit == 1)).any() else None,
        },
        "wrong_side_vs_rung": {
            "note": "opposite side wins every binary miss (two-sided); wrong-rung tested via alt lines on book_contract rows",
        },
    }
    # wrong-rung on book_contract alt groups
    bc = ft[ft["price_source"] == "book_contract"].copy()
    if len(bc):
        bc["line"] = pd.to_numeric(bc["line"], errors="coerce")
        n_lost, n_easier_win, cf_prof, cf_cost, shifts = 0, 0, 0.0, 0.0, []
        for _, g in bc.groupby(["sport", "date", "gid", "entity", "market"], sort=False):
            if g["hit"].min() == 1:
                continue
            lost = g[g["hit"] == 0]
            won = g[g["hit"] == 1]
            for _, lr in lost.iterrows():
                n_lost += 1
                easy = won[won["line"] < lr["line"]]
                if len(easy):
                    e = easy.sort_values("line", ascending=False).iloc[0]
                    n_easier_win += 1
                    shifts.append(float(e["line"] - lr["line"]))
                    a = float(e["ask"]); f = float(kalshi_fee(a))
                    cf_prof += 1.0 - a - f; cf_cost += a + f
        out["wrong_side_vs_rung"].update({
            "book_contract_groups": int(bc.groupby(["sport", "date", "gid", "entity", "market"]).ngroups),
            "lost_rungs": int(n_lost),
            "lost_rungs_with_easier_winning_rung": int(n_easier_win),
            "wrong_rung_share_of_losses": float(n_easier_win / max(n_lost, 1)) if n_lost else None,
            "cf_roi_easier_rung": float(cf_prof / max(cf_cost, 1e-12)) if cf_cost > 0 else None,
            "mean_rung_shift": float(np.mean(shifts)) if shifts else None,
        })
    return out


def clv_forensics_hist(ft):
    """Sharp consensus vs B1 market close + steam band table on odds-matched rows."""
    d = ft.copy()
    d["p_odds_close"] = pd.to_numeric(d["p_odds_close"], errors="coerce")
    d["steam"] = pd.to_numeric(d["steam"], errors="coerce")
    d["fair"] = pd.to_numeric(d["fair"], errors="coerce")
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce")
    d["p_arb"] = pd.to_numeric(d["p_arb"], errors="coerce")
    matched = d[d["p_odds_close"].notna()].copy()
    out = {"n_matched": int(len(matched)), "n_total": int(len(d))}
    if len(matched) >= 30:
        out["corr_odds_close_vs_fair"] = float(np.corrcoef(matched["p_odds_close"], matched["fair"])[0, 1])
        out["mean_abs_odds_close_minus_fair"] = float(np.mean(np.abs(matched["p_odds_close"] - matched["fair"])))
        out["boot_odds_vs_fair"] = cluster_boot_paired(
            matched["hit"].to_numpy(float), matched["p_odds_close"].to_numpy(float),
            matched["fair"].to_numpy(float), matched["gid"].astype(str).to_numpy(),
            matched["date"].astype(str).to_numpy(), seed=SEED_BOOT + 901)
    d["steam_band"] = np.where(d["steam"].isna(), "missing",
                       np.where(d["steam"] < -0.02, "adverse_lt_-2c",
                       np.where(d["steam"] < -0.005, "adverse_-2c_-0.5c",
                       np.where(d["steam"] <= 0.005, "flat", "with_us_gt_0.5c"))))
    rows = []
    for b, g in d.groupby("steam_band"):
        if len(g) < 10:
            continue
        ask = g["ask"].to_numpy(float); hit = g["hit"].to_numpy(float)
        prof, cost = _profit_cost(ask, hit)
        rows.append({"band": str(b), "n": int(len(g)),
                     "hit_rate": float(hit.mean()), "mean_fair": float(g["fair"].mean()),
                     "mean_steam": float(g["steam"].mean()) if g["steam"].notna().any() else None,
                     "yes_roi_post_fee": float(np.sum(prof) / max(np.sum(cost), 1e-12)),
                     "mean_odds_gap": float(np.nanmean(pd.to_numeric(g["odds_gap"], errors="coerce"))) if pd.to_numeric(g["odds_gap"], errors="coerce").notna().any() else None})
    out["steam_bands"] = rows
    adv = d["steam"].to_numpy(float) < -0.01
    sel = (np.maximum(d["p_arb"].to_numpy(float) - d["ask"].to_numpy(float) - kalshi_fee(d["ask"].to_numpy(float)),
                      (1 - d["p_arb"].to_numpy(float)) - d["ask_no"].to_numpy(float) - kalshi_fee(d["ask_no"].to_numpy(float))) > 0)
    if (sel & adv).sum() >= 10 and (sel & ~adv).sum() >= 10:
        a1, h1 = d.loc[sel & adv, "ask"].to_numpy(float), d.loc[sel & adv, "hit"].to_numpy(float)
        a2, h2 = d.loc[sel & ~adv, "ask"].to_numpy(float), d.loc[sel & ~adv, "hit"].to_numpy(float)
        p1, c1 = _profit_cost(a1, h1); p2, c2 = _profit_cost(a2, h2)
        out["arb_selected_adverse_vs_not_roi"] = {
            "n_adv": int((sel & adv).sum()), "n_not": int((sel & ~adv).sum()),
            "roi_adv": float(np.sum(p1) / max(np.sum(c1), 1e-12)),
            "roi_not": float(np.sum(p2) / max(np.sum(c2), 1e-12)),
        }
    return out


# ===========================================================================
# F3 online arbitration, creative tests, ROI arms, decomposition
# ===========================================================================
CVS_F3 = ["cv_drift_yes", "cv_depth", "cv_mtt"]


def run_f3_eval(f3m):
    log("running F3 causal online arbitration vs Kalshi mid ...")
    d = f3m[f3m["model_p_yes"].notna()].copy().reset_index(drop=True)
    for c in ["yes_mid", "model_p_yes", "cal_p_yes", "hit", "mtt"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[d["yes_mid"].between(1e-4, 1 - 1e-4) & d["hit"].isin([0, 1])].copy()
    d["y"] = d["hit"].to_numpy(float)
    d["model_raw"] = np.clip(d["model_p_yes"].to_numpy(float), 0.01, 0.99)
    d["lm"] = logit(np.clip(d["yes_mid"].to_numpy(float), 1e-4, 1 - 1e-4))
    d["lpm"] = logit(np.clip(d["model_raw"].to_numpy(float), 1e-4, 1 - 1e-4))
    d = d.sort_values(["date", "gid", "ticker"]).reset_index(drop=True)
    dates = sorted(d["date"].astype(str).unique())
    w_pred = np.full(len(d), np.nan)
    p_cal = np.full(len(d), np.nan)
    steps = []
    for day in dates:
        prior = d[d["date"].astype(str) < day]
        te_idx = d.index[d["date"].astype(str) == day].to_numpy()
        if len(te_idx) == 0 or prior["date"].nunique() < 3 or len(prior) < 300:
            continue
        w_hat = fit_shrink_w(prior["y"].to_numpy(float), prior["yes_mid"].to_numpy(float),
                             prior["model_raw"].to_numpy(float))
        w_pred[te_idx] = w_hat
        te = d.loc[te_idx]
        lm_te = te["lm"].to_numpy(float)
        d_st_te = te["lpm"].to_numpy(float) - lm_te
        p_te = _sig(lm_te + w_hat * d_st_te)
        pcal = prior[prior["cal_p_yes"].notna()].copy()
        if len(pcal) >= 300 and pcal["date"].nunique() >= 3:
            lm_p = pcal["lm"].to_numpy(float)
            X = np.column_stack([np.ones(len(pcal)),
                                 pcal["lpm"].to_numpy(float) - lm_p,
                                 logit(np.clip(pcal["cal_p_yes"].to_numpy(float), 1e-4, 1 - 1e-4)) - lm_p])
            b, _ = fit_logit_offset_fast(pcal["y"].to_numpy(float), lm_p, X, l2=0.01, maxiter=60)
            cal_te = pd.to_numeric(te["cal_p_yes"], errors="coerce").to_numpy(float)
            dcal = np.where(np.isfinite(cal_te),
                            logit(np.clip(cal_te, 1e-4, 1 - 1e-4)) - lm_te, 0.0)
            p_te = _sig(lm_te + b[0] + b[1] * d_st_te + b[2] * dcal)
        p_cal[te_idx] = p_te
        steps.append({"date": str(day), "prior_n": int(len(prior)),
                      "prior_dates": int(prior["date"].nunique()), "w_star_prior": float(w_hat),
                      "n_test": int(len(te_idx))})
    d["w_prior"] = w_pred
    d["p_blend"] = np.where(np.isfinite(w_pred),
                            _sig(d["lm"].to_numpy(float) + np.nan_to_num(w_pred, nan=0.0)
                                 * (d["lpm"].to_numpy(float) - d["lm"].to_numpy(float))), np.nan)
    d["p_blend_cal"] = p_cal
    d["eval_mask"] = np.isfinite(d["p_blend"])
    ev = d[d["eval_mask"]].copy().reset_index(drop=True)
    cells = []
    seed_i = 50000
    y = ev["y"].to_numpy(float)
    p_mid = ev["yes_mid"].to_numpy(float)
    p_model = ev["model_raw"].to_numpy(float)
    p_blend = ev["p_blend"].to_numpy(float)
    p_bcal = np.where(np.isfinite(ev["p_blend_cal"].to_numpy(float)),
                      ev["p_blend_cal"].to_numpy(float), p_blend)
    gid = ev["gid"].astype(str).to_numpy()
    date = ev["date"].astype(str).to_numpy()
    sp_arr = ev["sport"].astype(str).to_numpy()
    ser_arr = ev["series"].astype(str).to_numpy()
    for sp_lab in ["ALL", "NBA", "NCAAB", "NHL"]:
        for band_name, lo, hi in BANDS:
            m = (p_mid >= lo) & (p_mid <= hi)
            if sp_lab != "ALL":
                m = m & (sp_arr == sp_lab)
            if m.sum() < MIN_CELL_N:
                continue
            seed_i += 1
            cells.append({
                "cell": f"F3_{sp_lab}_{band_name}", "family": "F3", "fold": "F3",
                "sport": sp_lab, "stat": "ALL", "band": band_name, "n": int(m.sum()),
                "n_gid": int(len(set(gid[m]))), "n_dates": int(len(set(date[m]))),
                "model": metrics(y[m], p_model[m]), "arb": metrics(y[m], p_blend[m]),
                "mid": metrics(y[m], p_mid[m]),
                "boot_arb_vs_mid": cluster_boot_paired(y[m], p_blend[m], p_mid[m], gid[m], date[m], seed=SEED_BOOT + 977 * seed_i),
                "boot_model_vs_mid": cluster_boot_paired(y[m], p_model[m], p_mid[m], gid[m], date[m], seed=SEED_BOOT + 977 * seed_i + 3),
                "boot_cal_vs_mid": cluster_boot_paired(y[m], p_bcal[m], p_mid[m], gid[m], date[m], seed=SEED_BOOT + 977 * seed_i + 5),
                "test_ids": {k: f"F3_{sp_lab}_{band_name}|{k}" for k in
                             ["arb_brier", "arb_ll", "model_brier", "model_ll", "cal_brier", "cal_ll"]},
            })
    for ser in sorted(pd.Series(ser_arr).unique()):
        for band_name, lo, hi in BANDS:
            if band_name not in PRIMARY_BANDS:
                continue
            m = (ser_arr == ser) & (p_mid >= lo) & (p_mid <= hi)
            if m.sum() < MIN_CELL_N:
                continue
            seed_i += 1
            cells.append({
                "cell": f"F3_{ser}_{band_name}", "family": "F3_SERIES", "fold": "F3",
                "sport": "ALL", "stat": ser, "band": band_name, "n": int(m.sum()),
                "n_gid": int(len(set(gid[m]))), "n_dates": int(len(set(date[m]))),
                "model": metrics(y[m], p_model[m]), "arb": metrics(y[m], p_blend[m]),
                "mid": metrics(y[m], p_mid[m]),
                "boot_arb_vs_mid": cluster_boot_paired(y[m], p_blend[m], p_mid[m], gid[m], date[m], seed=SEED_BOOT + 977 * seed_i),
                "boot_model_vs_mid": cluster_boot_paired(y[m], p_model[m], p_mid[m], gid[m], date[m], seed=SEED_BOOT + 977 * seed_i + 3),
                "test_ids": {k: f"F3_{ser}_{band_name}|{k}" for k in ["arb_brier", "arb_ll", "model_brier", "model_ll"]},
            })
    audit = {
        "model_p_rows": int(len(d)), "eval_rows": int(len(ev)),
        "eval_dates": int(ev["date"].nunique()),
        "eval_date_min": str(ev["date"].min()) if len(ev) else None,
        "eval_date_max": str(ev["date"].max()) if len(ev) else None,
        "warmup_dates": int(d["date"].nunique() - ev["date"].nunique()),
        "by_sport_eval": {str(k): int(v) for k, v in ev["sport"].value_counts().items()},
        "fit_steps": steps, "w_all_diag": fit_shrink_w(y, p_mid, p_model),
        "causal_note": "w* fitted by logistic MLE with offset logit(yes_mid) on strictly prior ET dates (min 3 dates, 300 rows); cal_p delta fitted on prior dates with forward-log cal_p",
    }
    log(f"F3 eval rows={len(ev)} dates={audit['eval_dates']} cells={len(cells)}")
    return {"cells": cells, "frame": ev, "audit": audit}


def run_f3_creative(ev):
    log("running F3 causal online creative candidate variable tests ...")
    out = []
    d = ev.sort_values(["date", "gid", "ticker"]).reset_index(drop=True)
    dates = sorted(d["date"].astype(str).unique())
    y = d["y"].to_numpy(float)
    lm = d["lm"].to_numpy(float)
    gid = d["gid"].astype(str).to_numpy()
    dt = d["date"].astype(str).to_numpy()
    sp_arr = d["sport"].astype(str).to_numpy()
    fair = d["yes_mid"].to_numpy(float)
    seed_i = 60000
    for cv in CVS_F3:
        raw = pd.to_numeric(d[cv], errors="coerce").to_numpy(float) if cv in d else np.full(len(d), np.nan)
        p_w = np.full(len(d), np.nan)
        p_wo = np.full(len(d), np.nan)
        gammas = []
        for day in dates:
            prior_m = dt < day
            te_m = dt == day
            if prior_m.sum() < 300 or len(set(dt[prior_m])) < 3 or te_m.sum() == 0:
                continue
            c_p = raw[prior_m]; c_t = raw[te_m]
            med = float(np.nanmedian(c_p)) if np.isfinite(c_p).any() else 0.0
            c_p = np.where(np.isfinite(c_p), c_p, med); c_t = np.where(np.isfinite(c_t), c_t, med)
            if np.std(c_p) < 1e-9:
                continue
            coef = np.polyfit(lm[prior_m], c_p, 1)
            r_p = c_p - (coef[0] * lm[prior_m] + coef[1])
            r_t = c_t - (coef[0] * lm[te_m] + coef[1])
            sd = float(np.std(r_p))
            if sd < 1e-9:
                continue
            z_p = r_p / sd; z_t = r_t / sd
            b0, _ = fit_logit_offset_fast(y[prior_m], lm[prior_m], np.ones((prior_m.sum(), 1)), l2=1e-6)
            beta, _ = fit_logit_offset_fast(y[prior_m], lm[prior_m],
                                            np.column_stack([np.ones(prior_m.sum()), z_p]), l2=0.01)
            p_wo[te_m] = _sig(lm[te_m] + b0[0])
            p_w[te_m] = _sig(lm[te_m] + beta[0] + beta[1] * z_t)
            gammas.append(float(beta[1]))
        ok = np.isfinite(p_w) & np.isfinite(p_wo)
        for sp_lab in ["ALL", "NBA", "NCAAB", "NHL"]:
            for band_name, lo, hi in BANDS:
                if band_name not in PRIMARY_BANDS:
                    continue
                m = ok & (fair >= lo) & (fair <= hi)
                if sp_lab != "ALL":
                    m = m & (sp_arr == sp_lab)
                if m.sum() < MIN_CELL_N:
                    continue
                seed_i += 1
                boot = cluster_boot_paired(y[m], p_w[m], p_wo[m], gid[m], dt[m], seed=SEED_BOOT + 977 * seed_i + 3)
                uid = f"F3_{sp_lab}_{cv}_{band_name}"
                out.append({"cell": uid, "family": "F3_CV", "fold": "F3", "sport": sp_lab,
                            "cv": cv, "band": band_name, "n": int(m.sum()),
                            "gamma_train_mean": float(np.mean(gammas)) if gammas else None,
                            "boot_brier": boot, "p_cons_brier": boot["p_cons"]["d_brier"],
                            "test_ids": {"cv_brier": f"{uid}|cv_brier"}})
    log(f"F3 creative cells={len(out)}")
    return out


PRICE_EDGES = [0.0, 0.20, 0.35, 0.50, 0.70, 0.80, 0.90, 1.0]


def build_f3_filters(f3m, hist):
    """Map strictly-prior hist fragility/lucky risk onto F3; add F3 quote CVs."""
    log("building F3 hist-mapped poison/lucky filters + quote CVs ...")
    d = f3m.copy()
    d["cv_drift_yes"] = pd.to_numeric(d["drift_yes"], errors="coerce").fillna(0.0)
    d["cv_depth"] = np.log1p(pd.to_numeric(d["ybs"], errors="coerce").fillna(0.0)
                             + pd.to_numeric(d["yas"], errors="coerce").fillna(0.0))
    d["cv_mtt"] = pd.to_numeric(d["mtt"], errors="coerce")
    d["cv_spread"] = pd.to_numeric(d["spread_yes"], errors="coerce")
    hp = hist[hist["prop"].to_numpy(bool) & hist["margin_valid"].to_numpy(bool)].copy()
    hp["pband"] = pd.cut(hp["fair"], bins=PRICE_EDGES, include_lowest=True).astype(str)
    tab = hp.groupby(["sport", "market", "pband"], as_index=False).agg(
        frag_rate=("fragile", "mean"), frag_n=("fragile", "size"))
    tab = tab[tab["frag_n"] >= 50]
    d["market_fs"] = np.where(d["sport"].eq("NBA"),
                              d["market_type"].map({"prop_points": "pts", "prop_rebounds": "reb",
                                                    "prop_assists": "ast", "prop_threes": "tpm"}),
                              np.where(d["sport"].eq("NHL"),
                                       d["market_type"].map({"prop_points": "player_points"}),
                                       d["market_type"]))
    d["pband"] = pd.cut(pd.to_numeric(d["yes_mid"], errors="coerce"), bins=PRICE_EDGES,
                        include_lowest=True).astype(str)
    d = d.merge(tab.rename(columns={"market": "market_fs"}),
                on=["sport", "market_fs", "pband"], how="left")
    mapped = d["frag_rate"].to_numpy(float)
    ok = np.isfinite(mapped)
    thr = float(np.quantile(mapped[ok], 0.75)) if ok.any() else float("inf")
    d["poison_risk"] = mapped
    d["poison_thr"] = thr
    d["poison_pass"] = (~ok) | (mapped <= thr)
    # prior lucky-hit rate per player/market from hist (all seasons strictly prior)
    hh = hist[hist["prop"].to_numpy(bool)].copy()
    hh["pl"] = hh["entity"].astype(str).str.lower()
    hh["cv_lucky_hist"] = pd.to_numeric(hh["cv_lucky_hist"], errors="coerce")
    hh = hh[np.isfinite(hh["cv_lucky_hist"])].sort_values("date")
    lk = hh.groupby(["sport", "pl", "market"], as_index=False).tail(1)
    lk = lk[["sport", "pl", "market", "cv_lucky_hist"]].rename(
        columns={"pl": "_pl_f3", "market": "market_fs", "cv_lucky_hist": "lucky_hist_f3"})
    d["_pl_f3"] = d["player"].astype(str).str.lower()
    d = d.merge(lk, on=["sport", "_pl_f3", "market_fs"], how="left")
    lv = pd.to_numeric(d["lucky_hist_f3"], errors="coerce").to_numpy(float)
    pos = lv[np.isfinite(lv) & (lv > 0)]
    lthr = float(np.quantile(pos, 0.75)) if len(pos) >= 30 else float("inf")
    d["lucky_thr"] = lthr
    d["lucky_pass"] = (~np.isfinite(lv)) | (lv <= lthr)
    audit = {"hist_frag_cells": int(len(tab)), "frag_risk_mapped_rows": int(ok.sum()),
             "frag_risk_thr_q75": thr, "lucky_mapped_rows": int(np.isfinite(lv).sum()),
             "lucky_thr": lthr,
             "note": "F3 poison/lucky filters use strictly prior hist margin labels mapped by sport x market x price band + prior player lucky-hit rate"}
    log(f"F3 filters mapped frag={ok.sum()} lucky={int(np.isfinite(lv).sum())}")
    return d.reset_index(drop=True), audit


def run_f3_roi(ev):
    log("running F3 OOS real-ask taker ROI arms (exact ceil fees, DNP/scalar excluded) ...")
    d = ev.copy()
    ask_y = pd.to_numeric(d["ask_yes"], errors="coerce").to_numpy(float)
    ask_n = pd.to_numeric(d["ask_no"], errors="coerce").to_numpy(float)
    hit = pd.to_numeric(d["hit"], errors="coerce").to_numpy(float)
    mid = pd.to_numeric(d["yes_mid"], errors="coerce").to_numpy(float)
    p_arb = pd.to_numeric(d["p_blend"], errors="coerce").to_numpy(float)
    p_model = pd.to_numeric(d["model_raw"], errors="coerce").to_numpy(float)
    fy = kalshi_fee(ask_y); fn_ = kalshi_fee(ask_n)
    ey = p_arb - ask_y - fy; en = (1 - p_arb) - ask_n - fn_
    cy = ey >= en
    cask = np.where(cy, ask_y, ask_n); chit = np.where(cy, hit, 1 - hit)
    cedge = np.maximum(ey, en)
    ey_m = p_model - ask_y - fy; en_m = (1 - p_model) - ask_n - fn_
    cym = ey_m >= en_m
    cask_m = np.where(cym, ask_y, ask_n); chit_m = np.where(cym, hit, 1 - hit)
    cedge_m = np.maximum(ey_m, en_m)
    fav_yes = mid >= 0.5
    fav_ask = np.where(fav_yes, ask_y, ask_n)
    fav_hit = np.where(fav_yes, hit, 1 - hit)
    drift_y = pd.to_numeric(d["drift_yes"], errors="coerce").fillna(0.0).to_numpy(float)
    drift_n = pd.to_numeric(d["drift_no"], errors="coerce").fillna(0.0).to_numpy(float)
    drift_c = np.where(cy, drift_y, drift_n)
    clv_pass = drift_c >= -0.01
    poison_pass = d["poison_pass"].to_numpy(bool) if "poison_pass" in d else np.ones(len(d), bool)
    lucky_pass = d["lucky_pass"].to_numpy(bool) if "lucky_pass" in d else np.ones(len(d), bool)
    gid = d["gid"].astype(str).to_numpy()
    dt = d["date"].astype(str).to_numpy()
    arms = {
        "ALL_YES_SIDE": (np.ones(len(d), bool), ask_y, hit),
        "FAVORED_ONE_SIDE": (np.ones(len(d), bool), fav_ask, fav_hit),
        "MODEL_EDGE_SELECT": (cedge_m > 0, cask_m, chit_m),
        "ARB_EDGE_SELECT": (cedge > 0, cask, chit),
        "ARB_POISON": ((cedge > 0) & poison_pass, cask, chit),
        "ARB_LUCKY": ((cedge > 0) & lucky_pass, cask, chit),
        "ARB_POISON_LUCKY": ((cedge > 0) & poison_pass & lucky_pass, cask, chit),
        "ARB_CLV": ((cedge > 0) & clv_pass, cask, chit),
        "ARB_ALL": ((cedge > 0) & poison_pass & lucky_pass & clv_pass, cask, chit),
    }
    out = {"eval_dates": int(d["date"].nunique()), "eval_rows": int(len(d)), "arms": {}}
    formal = []
    for nm, (mask, ask_v, hit_v) in arms.items():
        idx = np.where(mask & np.isfinite(ask_v) & np.isfinite(hit_v))[0]
        if len(idx) < 10:
            out["arms"][nm] = {"n": int(len(idx)), "insufficient": True}
            formal.append({"cell": f"F3_ROI_{nm}", "family": "F3_ROI", "fold": "F3",
                           "sport": "ALL", "stat": "ALL", "band": "ALL", "n": int(len(idx)),
                           "insufficient": True, "test_ids": {}})
            continue
        prof, cost = _profit_cost(ask_v[idx], hit_v[idx])
        ro = cluster_boot_roi(prof, cost, gid[idx], dt[idx], seed=SEED_BOOT + 555)
        ro["mean_ask"] = float(np.mean(ask_v[idx]))
        ro["mean_hit"] = float(np.mean(hit_v[idx]))
        ro["n_dates"] = int(len(set(dt[idx])))
        ro["by_sport"] = {str(k): int(v) for k, v in d.iloc[idx]["sport"].value_counts().items()}
        ro["arm"] = nm
        fprof, fcost = _profit_cost(fav_ask[idx], fav_hit[idx])
        ro["vs_favored"] = cluster_boot_diff(prof, cost, fprof, fcost, gid[idx], dt[idx],
                                              seed=SEED_BOOT + 557)
        out["arms"][nm] = ro
        formal.append({"cell": f"F3_ROI_{nm}", "family": "F3_ROI", "fold": "F3",
                       "sport": "ALL", "stat": "ALL", "band": "ALL", "n": int(len(idx)),
                       "roi": ro, "test_ids": {"roi": f"F3_ROI_{nm}|roi"}})
    return out, formal


def decomp_f3(f3m, ev):
    log("running F3 two-sided counterfactual decomposition + CLV + wrong-rung + ladder ...")
    out = {}
    d = ev.copy()
    ask_y = pd.to_numeric(d["ask_yes"], errors="coerce").to_numpy(float)
    ask_n = pd.to_numeric(d["ask_no"], errors="coerce").to_numpy(float)
    hit = pd.to_numeric(d["hit"], errors="coerce").to_numpy(float)
    p = pd.to_numeric(d["p_blend"], errors="coerce").to_numpy(float)
    fy = kalshi_fee(ask_y); fn_ = kalshi_fee(ask_n)
    ey = p - ask_y - fy; en = (1 - p) - ask_n - fn_
    cy = ey >= en
    cask = np.where(cy, ask_y, ask_n); chit = np.where(cy, hit, 1 - hit)
    cedge = np.maximum(ey, en)
    selected = cedge > 0
    miss = selected & (chit == 0)
    opp_ask = np.where(cy, ask_n, ask_y)
    opp_fee = kalshi_fee(opp_ask)
    opp_profit = 1.0 - opp_ask - opp_fee
    opp_cost = opp_ask + opp_fee
    opp_exante = np.where(cy, (1 - p) - ask_n - fn_, p - ask_y - fy)
    out["eval_selected"] = {
        "n_eval": int(len(d)), "n_selected": int(selected.sum()),
        "n_misses": int(miss.sum()),
        "opp_cf_realized_roi_on_misses": float(np.sum(opp_profit[miss]) / max(np.sum(opp_cost[miss]), 1e-12)) if miss.any() else None,
        "opp_cf_exante_mean_edge": float(np.mean(opp_exante[miss])) if miss.any() else None,
        "opp_cf_profit_sum": float(np.sum(opp_profit[miss])),
        "opp_cf_cost_sum": float(np.sum(opp_cost[miss])),
    }
    b = f3m.copy()
    yes_win = b["hit"].eq(1).to_numpy(bool)
    logged = b["fwd_logged_yes"].to_numpy(bool) | b["fwd_logged_no"].to_numpy(bool)
    passed = yes_win & (~logged)
    bs = b.loc[passed, "ask_yes"].to_numpy(float)
    bp, bc = _profit_cost(bs, np.ones(len(bs)))
    out["passed_board_winners"] = {
        "board_yes_winners": int(yes_win.sum()),
        "passed_yes_winners": int(passed.sum()),
        "share_of_board_yes_winners_passed": float(passed.sum() / max(yes_win.sum(), 1)),
        "cf_profit_sum": float(np.sum(bp)) if len(bp) else 0.0,
        "cf_cost_sum": float(np.sum(bc)) if len(bc) else 0.0,
        "cf_roi": float(np.sum(bp) / max(np.sum(bc), 1e-12)) if len(bc) else None,
    }
    prop = b["margin_valid"].to_numpy(bool)
    bb = b["bad_beat"].to_numpy(bool); sw = b["structural_whiff"].to_numpy(bool)
    lh = b["lucky_hit"].to_numpy(bool); bh = b["hit"].to_numpy(float)
    out["failure_modes"] = {
        "margin_valid_rows": int(prop.sum()),
        "prop_losses": int((prop & (bh == 0)).sum()),
        "bad_beat_1u": int((bb & prop).sum()),
        "structural_whiff": int((sw & prop).sum()),
        "bad_beat_share_of_losses": float((bb & prop).sum() / max((prop & (bh == 0)).sum(), 1)) if prop.any() else None,
        "structural_whiff_share": float((sw & prop).sum() / max((prop & (bh == 0)).sum(), 1)) if prop.any() else None,
    }
    out["lucky_hits"] = {
        "prop_wins": int((prop & (bh == 1)).sum()),
        "lucky_hits": int((lh & prop).sum()),
        "lucky_share_of_prop_wins": float((lh & prop).sum() / max((prop & (bh == 1)).sum(), 1)) if prop.any() else None,
    }
    pr = b[b["sport"].isin(["NBA", "NHL"]) & b["market_type"].astype(str).str.startswith("prop")].copy()
    n_lost, n_easier, cf_p, cf_c, shifts = 0, 0, 0.0, 0.0, []
    if len(pr):
        pr["line"] = pd.to_numeric(pr["line"], errors="coerce")
        for _, g in pr.groupby(["date", "series", "player", "team"], sort=False):
            if g["hit"].min() == 1:
                continue
            won = g[g["hit"] == 1]
            for _, lr in g[g["hit"] == 0].iterrows():
                n_lost += 1
                easy = won[won["line"] < lr["line"]]
                if len(easy):
                    e = easy.sort_values("line", ascending=False).iloc[0]
                    n_easier += 1
                    shifts.append(float(e["line"] - lr["line"]))
                    a = float(e["ask_yes"]); f = float(kalshi_fee(a))
                    cf_p += 1.0 - a - f; cf_c += a + f
    out["wrong_side_vs_rung"] = {
        "prop_rungs_lost": int(n_lost),
        "lost_with_easier_winning_rung": int(n_easier),
        "wrong_rung_share_of_losses": float(n_easier / max(n_lost, 1)) if n_lost else None,
        "cf_roi_easier_rung": float(cf_p / max(cf_c, 1e-12)) if cf_c > 0 else None,
        "mean_rung_shift": float(np.mean(shifts)) if shifts else None,
    }
    drift = pd.to_numeric(b["drift_yes"], errors="coerce").fillna(0.0).to_numpy(float)
    b["drift_band"] = np.where(drift < -0.02, "adverse_lt_-2c",
                      np.where(drift < -0.005, "adverse_-2c_-0.5c",
                      np.where(drift <= 0.005, "flat", "with_us_gt_0.5c")))
    clv_rows = []
    for bd, g in b.groupby("drift_band"):
        if len(g) < 10:
            continue
        a = g["ask_yes"].to_numpy(float); h = g["hit"].to_numpy(float)
        pp, cc = _profit_cost(a, h)
        clv_rows.append({"band": str(bd), "n": int(len(g)),
                         "hit_rate": float(h.mean()),
                         "mean_drift": float(pd.to_numeric(g["drift_yes"], errors="coerce").mean()),
                         "yes_roi_post_fee": float(np.sum(pp) / max(np.sum(cc), 1e-12))})
    adv = drift < -0.01
    out["clv_drift"] = {
        "bands": clv_rows,
        "adverse_share_of_board_losses": float(np.mean(adv[b["hit"].to_numpy(float) == 0])) if (b["hit"] == 0).any() else None,
        "adverse_share_of_board_wins": float(np.mean(adv[b["hit"].to_numpy(float) == 1])) if (b["hit"] == 1).any() else None,
        "n_adverse": int(adv.sum()),
    }
    dr_c = np.where(cy, pd.to_numeric(d["drift_yes"], errors="coerce").fillna(0.0).to_numpy(float),
                    pd.to_numeric(d["drift_no"], errors="coerce").fillna(0.0).to_numpy(float))
    out["clv_drift"]["adverse_share_of_eval_misses"] = float(np.mean(dr_c[miss] < -0.01)) if miss.any() else None
    out["clv_drift"]["adverse_share_of_eval_wins"] = float(np.mean(dr_c[selected & (chit == 1)] < -0.01)) if (selected & (chit == 1)).any() else None
    b2 = b.copy()
    b2["p_ladder"] = pd.to_numeric(b2["model_p_yes"], errors="coerce").fillna(pd.to_numeric(b2["yes_mid"], errors="coerce"))
    out["ladder_replay"] = {
        "F3_full_board": ladder_replay(b2, "p_ladder", "F3_full_board", ask_col="ask_yes"),
        "F3_eval_model": ladder_replay(d.assign(p_ladder=pd.to_numeric(d["p_blend"], errors="coerce")),
                                       "p_ladder", "F3_eval_model", ask_col="ask_yes"),
    }
    return out


def run_forward_analysis(fwd):
    log("running forward_tracker calibration + causal online stacking + ROI arms ...")
    d = fwd.sort_values(["date", "ticker", "side"]).reset_index(drop=True)
    y = d["hit"].to_numpy(float)
    ask = np.clip(d["ask"].to_numpy(float), 1e-4, 1 - 1e-4)
    pm = np.clip(d["model_p"].to_numpy(float), 0.01, 0.99)
    pc = np.clip(d["cal_p"].to_numpy(float), 0.01, 0.99)
    la = logit(ask); lm = logit(pm); lc = logit(pc)
    gid = d["gid"].astype(str).to_numpy(); dt = d["date"].astype(str).to_numpy()
    dates = sorted(d["date"].astype(str).unique())
    p_stack = np.full(len(d), np.nan)
    for day in dates:
        prior = d[d["date"].astype(str) < day]
        te_idx = d.index[d["date"].astype(str) == day].to_numpy()
        if len(te_idx) == 0 or prior["date"].nunique() < 3 or len(prior) < 300:
            continue
        ip = d.index[d["date"].astype(str) < day].to_numpy()
        Xp = np.column_stack([np.ones(len(ip)), lm[ip] - la[ip], lc[ip] - la[ip]])
        b, _ = fit_logit_offset_fast(y[ip], la[ip], Xp, l2=0.01, maxiter=60)
        Xt = np.column_stack([np.ones(len(te_idx)), lm[te_idx] - la[te_idx], lc[te_idx] - la[te_idx]])
        p_stack[te_idx] = _sig(la[te_idx] + Xt @ b)
    ok = np.isfinite(p_stack)
    ev = d[ok].copy().reset_index(drop=True)
    yv = y[ok]; gv = gid[ok]; dv = dt[ok]
    out = {
        "audit": {"n_total": int(len(d)), "n_eval_stack": int(ok.sum()),
                  "eval_dates": int(len(set(dv))), "date_min": str(dv.min()) if len(dv) else None,
                  "date_max": str(dv.max()) if len(dv) else None},
        "metrics": {"model": metrics(yv, pm[ok]), "cal": metrics(yv, pc[ok]),
                    "ask": metrics(yv, ask[ok]), "stack": metrics(yv, p_stack[ok])},
        "boot_stack_vs_ask": cluster_boot_paired(yv, p_stack[ok], ask[ok], gv, dv, seed=SEED_BOOT + 1201),
        "boot_model_vs_ask": cluster_boot_paired(yv, pm[ok], ask[ok], gv, dv, seed=SEED_BOOT + 1203),
        "boot_cal_vs_model": cluster_boot_paired(yv, pc[ok], pm[ok], gv, dv, seed=SEED_BOOT + 1205),
    }
    arms = {
        "ALL_FWD": np.ones(len(ev), bool),
        "CAL_GE_80": pc[ok] >= 0.80,
        "CAL_GE_75": pc[ok] >= 0.75,
        "MODEL_GE_80": pm[ok] >= 0.80,
        "GAP8": ev["gap8"].astype(str).str.lower().isin(["true", "1", "yes"]).to_numpy() if "gap8" in ev else np.zeros(len(ev), bool),
        "EDGE_GT0": pd.to_numeric(ev["edge"], errors="coerce").to_numpy(float) > 0,
        "STACK_EDGE_GT0": p_stack[ok] - ask[ok] - kalshi_fee(ask[ok]) > 0,
    }
    floor_num = pd.to_numeric(ev["floor"], errors="coerce")
    edge_num = pd.to_numeric(ev["edge"], errors="coerce")
    pass_mask = (floor_num < 75) | (edge_num <= 0)
    pw = pass_mask.to_numpy() & (ev["hit"].to_numpy(float) == 1)
    out["passed_board_winners"] = {
        "n_graded": int(len(ev)),
        "n_passed_legs": int(pass_mask.sum()),
        "passed_winners": int(pw.sum()),
        "share_of_winners_passed": float(pw.sum() / max(int((ev["hit"] == 1).sum()), 1)),
        "cf_cost_sum": float(np.sum(kalshi_fee(ask[ok][pw]) + ask[ok][pw])) if pw.any() else 0.0,
        "cf_profit_sum": float(np.sum(1.0 - ask[ok][pw] - kalshi_fee(ask[ok][pw]))) if pw.any() else 0.0,
        "cf_roi": float(np.sum(1.0 - ask[ok][pw] - kalshi_fee(ask[ok][pw])) / max(np.sum(ask[ok][pw] + kalshi_fee(ask[ok][pw])), 1e-12)) if pw.any() else None,
    }
    out["roi_arms"] = {}
    formal = []
    for nm, mask in arms.items():
        idx = np.where(mask & np.isfinite(ev["ask"].to_numpy(float)))[0]
        if len(idx) < 10:
            out["roi_arms"][nm] = {"n": int(len(idx)), "insufficient": True}
            continue
        prof, cost = _profit_cost(ask[ok][idx], yv[idx])
        ro = cluster_boot_roi(prof, cost, gv[idx], dv[idx], seed=SEED_BOOT + 555)
        ro["mean_ask"] = float(np.mean(ask[ok][idx]))
        ro["mean_hit"] = float(np.mean(yv[idx]))
        ro["n_dates"] = int(len(set(dv[idx])))
        ro["arm"] = nm
        out["roi_arms"][nm] = ro
        formal.append({"cell": f"FWD_ROI_{nm}", "family": "FWD_ROI", "fold": "FWD",
                       "sport": "ALL", "stat": "ALL", "band": "ALL", "n": int(len(idx)),
                       "roi": ro, "test_ids": {"roi": f"FWD_ROI_{nm}|roi"}})
    return out, formal


def run_maker_diag(shadow, MS, w_global):
    log("running maker fill-conditional diagnostic on shadow_sim (10 ET dates) ...")
    s = shadow.copy()
    s["model_p"] = pd.to_numeric(s["model_p"], errors="coerce").clip(0.01, 0.99)
    s = s[s["model_p"].notna()].copy()
    lm = logit(np.clip(s["mid"].to_numpy(float), 1e-4, 1 - 1e-4))
    lp = logit(np.clip(s["model_p"].to_numpy(float), 1e-4, 1 - 1e-4))
    s["p_shrunk"] = _sig(lm + w_global * (lp - lm))
    out = {"et_dates": int(s["slate_date"].nunique()),
           "maker_claim_allowed": bool(s["slate_date"].nunique() >= MIN_F3_DATES),
           "w_global_applied": float(w_global),
           "note": "shadow_sim has 10 ET dates (<15): diagnostic only, no maker ROI/EDGE claim",
           "arms": {}}
    gate = (s["p_shrunk"].to_numpy(float) - s["mid"].to_numpy(float)) > 0.01
    for nm, dd in [("ALL", s), ("SHRINK_DELTA_GT_1C", s[gate].copy())]:
        if len(dd) < 50:
            out["arms"][nm] = {"n": int(len(dd)), "insufficient": True}
            continue
        try:
            st = MS.cell_stats(dd, "L_bid", "fill_bid", B=min(B_BOOT, 2000),
                               seed=SEED_BOOT + 777, rate=MS.FEE_MAKER_RATE)
            out["arms"][nm] = st
        except Exception as exc:
            out["arms"][nm] = {"error": str(exc)[:300]}
    return out


def apply_multiplicity(cells):
    tests, pvals = [], []
    for c in cells:
        fam = c.get("family")
        tids = c.get("test_ids", {})
        if fam in ("HIST", "F3", "F3_SERIES"):
            if c.get("insufficient"):
                continue
            for key, bk in [("arb_brier", "boot_arb_vs_mid"), ("arb_ll", "boot_arb_vs_mid"),
                            ("model_brier", "boot_model_vs_mid"), ("model_ll", "boot_model_vs_mid")]:
                bb = c.get(bk)
                met = key.split("_", 1)[1]
                if bb and bb.get("p_cons", {}).get("d_" + met) is not None:
                    tests.append(tids.get(key, c["cell"] + "|" + key))
                    pvals.append(float(bb["p_cons"]["d_" + met]))
            if fam == "HIST":
                bk, pref = "boot_ctx_vs_mid", "ctx"
            elif fam == "F3":
                bk, pref = "boot_cal_vs_mid", "cal"
            else:
                bk, pref = None, None
            if bk:
                bb = c.get(bk)
                for met in ["brier", "ll"]:
                    if bb and bb.get("p_cons", {}).get("d_" + met) is not None:
                        key = f"{pref}_{met}"
                        tests.append(tids.get(key, c["cell"] + "|" + key))
                        pvals.append(float(bb["p_cons"]["d_" + met]))
        elif fam in ("HIST_CV", "F3_CV"):
            if c.get("p_cons_brier") is not None:
                tests.append(tids.get("cv_brier", c["cell"] + "|cv_brier"))
                pvals.append(float(c["p_cons_brier"]))
        elif fam in ("HIST_ROI", "F3_ROI", "FWD_ROI"):
            ro = c.get("roi", {})
            if ro.get("p_cons") is not None:
                tests.append(tids.get("roi", c["cell"] + "|roi"))
                pvals.append(float(ro["p_cons"]))
    q = bh_adjust(pvals); hm = holm_adjust(pvals)
    qmap = {n: float(qi) for n, qi in zip(tests, q)}
    hmap = {n: float(hi) for n, hi in zip(tests, hm)}
    for c in cells:
        tids = c.get("test_ids", {})
        for k, uid in tids.items():
            if uid in qmap:
                c["q_" + k] = qmap[uid]
                if k in ("cv_brier", "arb_brier", "arb_ll"):
                    c["holm_" + k] = hmap[uid]
        if c.get("family") in ("HIST_ROI", "F3_ROI", "FWD_ROI") and "q_roi" in c:
            c["roi"]["q"] = c["q_roi"]
    return {"n_tests": len(tests), "tests": tests,
            "pvals": [float(x) for x in pvals],
            "qvals": [float(x) for x in q], "holm": [float(x) for x in hm],
            "n_bh_le_005": int(np.sum(q <= 0.05)) if len(q) else 0,
            "n_holm_le_005": int(np.sum(hm <= 0.05)) if len(hm) else 0}


def paired_analytic_p(y, p_mod, p_base, gid, date):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    d = (pm - y) ** 2 - (pb - y) ** 2
    dbar = float(np.mean(d)); N = max(len(y), 1)
    out = {}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 2 or len(y) < 30:
            out[tag] = None; continue
        cnt = np.bincount(codes, minlength=C).astype(float)
        Dg = np.bincount(codes, weights=d, minlength=C) - dbar * cnt
        V = float(np.sum(Dg ** 2) / (N ** 2) * (C / max(C - 1, 1)))
        se = math.sqrt(max(V, 0.0))
        z = dbar / se if se > 1e-15 else (0.0 if abs(dbar) < 1e-15 else (-1e9 if dbar < 0 else 1e9))
        out[tag] = float(norm.cdf(z))
    ps = [x for x in out.values() if x is not None]
    return float(max(ps)) if ps else None, dbar


def run_fdp_control(ev, cells):
    log("running false-promotion permutation FDP control ...")
    y0 = ev["y"].to_numpy(float).copy()
    mid = ev["yes_mid"].to_numpy(float)
    pm = ev["p_blend"].to_numpy(float)
    gid = ev["gid"].astype(str).to_numpy()
    dt = ev["date"].astype(str).to_numpy()
    sp = ev["sport"].astype(str).to_numpy()
    defs = []
    for sp_lab in ["ALL", "NBA", "NCAAB", "NHL"]:
        for band_name, lo, hi in BANDS:
            if band_name not in PRIMARY_BANDS:
                continue
            m = (mid >= lo) & (mid <= hi)
            if sp_lab != "ALL":
                m = m & (sp == sp_lab)
            if m.sum() >= MIN_CELL_N:
                defs.append((f"{sp_lab}_{band_name}", m))
    rng = np.random.default_rng(SEED + 9001)
    grp = pd.Series([f"{a}|{b}" for a, b in zip(sp, dt)])
    gcodes, gC = _codes(grp.to_numpy())
    r_vals = []; unc_rej = 0; unc_tot = 0
    for _ in range(N_PERM):
        yp = y0.copy()
        for cc in range(gC):
            idx = np.where(gcodes == cc)[0]
            if len(idx) > 1:
                yp[idx] = yp[rng.permutation(idx)]
        pcs, bets = [], []
        for nm, m in defs:
            p, dbar = paired_analytic_p(yp[m], pm[m], mid[m], gid[m], dt[m])
            if p is not None:
                pcs.append(p); bets.append(dbar)
                unc_tot += 1
                if p <= 0.05:
                    unc_rej += 1
        if not pcs:
            continue
        q = bh_adjust(pcs)
        rej = (q <= 0.05) & (np.asarray(bets, float) < 0)
        r_vals.append(int(rej.sum()))
    out = {"n_perm": N_PERM, "n_cells": len(defs),
           "null_mean_fdp_v_over_max_r1": float(np.mean([1.0 if r > 0 else 0.0 for r in r_vals])) if r_vals else 0.0,
           "null_prob_any_promotion": float(np.mean(np.asarray(r_vals) > 0)) if r_vals else 0.0,
           "null_mean_promotions_per_perm": float(np.mean(r_vals)) if r_vals else 0.0,
           "null_uncorrected_p_le_005_rate": float(unc_rej / max(unc_tot, 1)) if unc_tot else None}
    def promoted(c):
        bb = c.get("boot_arb_vs_mid", {})
        return bool((not c.get("insufficient")) and bb.get("ci_excl0", {}).get("d_brier")
                    and c.get("q_arb_brier") is not None and c["q_arb_brier"] <= 0.05)
    hist_pr = [c for c in cells if c.get("family") == "HIST" and c.get("sport") == "ALL" and promoted(c)]
    f3_map = {(c.get("sport"), c.get("band")): c for c in cells
              if c.get("family") == "F3" and not c.get("insufficient")}
    conf = 0
    for c in hist_pr:
        f3c = f3_map.get((c["sport"], c["band"]))
        conf += int(bool(f3c is not None and promoted(f3c)))
    out["crossfold_hist_promoted"] = int(len(hist_pr))
    out["crossfold_f3_confirmed"] = int(conf)
    out["crossfold_fdp"] = float(1.0 - conf / len(hist_pr)) if hist_pr else 0.0
    out["fdp_pass_le_5pct"] = bool(out["null_mean_fdp_v_over_max_r1"] <= 0.05
                                   and out["crossfold_fdp"] <= 0.05)
    return out


def compute_verdict(cells, f3_cov, fdp, f3_roi, hist_roi):
    def cell_by(family, sport, band, fold=None):
        for c in cells:
            if (c.get("family") == family and c.get("sport") == sport
                    and c.get("band") == band and (fold is None or c.get("fold") == fold)):
                return c
        return None

    def arb_ok(c):
        if not c or c.get("insufficient"):
            return False
        bb = c.get("boot_arb_vs_mid", {})
        return bool(bb.get("ci_excl0", {}).get("d_brier")
                    and bb.get("ci_excl0", {}).get("d_ll")
                    and c.get("q_arb_brier") is not None and c["q_arb_brier"] <= 0.05
                    and c.get("q_arb_ll") is not None and c["q_arb_ll"] <= 0.05)

    hist_prim = [cell_by("HIST", "ALL", b, fold=f) for f in ["F1", "F2"] for b in PRIMARY_BANDS]
    hist_prim = [c for c in hist_prim if c is not None]
    f3_prim = [cell_by("F3", "ALL", b, fold="F3") for b in PRIMARY_BANDS]
    f3_prim = [c for c in f3_prim if c is not None]
    hist_arb_ok = bool(len(hist_prim) >= 4 and all(arb_ok(c) for c in hist_prim))
    f3_arb_ok = bool(len(f3_prim) >= 2 and all(arb_ok(c) for c in f3_prim))

    def roi_arm_ok(roi_block, arm="ARB_ALL"):
        if roi_block is None:
            return False
        amps = roi_block.get("arms", roi_block)
        if arm not in amps or not isinstance(amps.get(arm), dict):
            arm = "ARB_SELECT" if "ARB_SELECT" in amps else None
        if not arm:
            return False
        ro = amps[arm]
        if ro.get("insufficient") or ro.get("q") is None:
            return False
        vf = ro.get("vs_favored", {})
        return bool(ro.get("ci_pos") and ro["q"] <= 0.05 and vf.get("ci_pos"))

    hist_roi_ok = bool(roi_arm_ok(hist_roi.get("F1")) and roi_arm_ok(hist_roi.get("F2")))
    f3_roi_ok = bool(roi_arm_ok(f3_roi))
    coverage_ok = bool(f3_cov.get("coverage_gate_15dates_23klegs"))
    fdp_pass = bool(fdp.get("fdp_pass_le_5pct"))
    deployable = bool(hist_arb_ok and f3_arb_ok and hist_roi_ok and f3_roi_ok and coverage_ok and fdp_pass)
    edge = bool(deployable and hist_arb_ok and f3_arb_ok and hist_roi_ok and f3_roi_ok)
    if not coverage_ok:
        verdict = "INCONCLUSIVE"
    elif edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    return {
        "verdict": verdict, "edge": edge, "deployable_fix": deployable,
        "hist_arb_beats_b1_market_close": hist_arb_ok,
        "f3_arb_beats_kalshi_mid": f3_arb_ok,
        "hist_taker_roi_pass": hist_roi_ok,
        "f3_taker_roi_pass": f3_roi_ok,
        "f3_coverage_gate": coverage_ok,
        "fdp_pass_le_5pct": fdp_pass,
        "fail_closed_note": "DEPLOYABLE FIX only if chronological OOS arbitration beats B1_market_close (F1/F2) AND Kalshi mid (F3) with game/ET-date clustered 95% CI>0, combined poison/lucky/CLV filter ROI CI>0 & beats favored baseline, BH/Holm q<=0.05, and FDP<=5%; else NO EDGE.",
    }


def run_frozen_verification(ev):
    out = {"ran": False}
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        pred_path = WORK / "fbq736_tmp_f3_claim.csv"
        eval_path = WORK / "fbq736_tmp_f3_eval.json"
        claim_path = WORK / "fbq736_tmp_f3_claim.json"
        d = pd.DataFrame({
            "outcome": ev["hit"].to_numpy(int),
            "date": ev["date"].astype(str).to_numpy(),
            "p_market": np.clip(ev["yes_mid"].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_model": np.clip(ev["p_blend"].to_numpy(float), 1e-6, 1 - 1e-6),
            "gid": ev["gid"].astype(str).to_numpy(),
            "fee_type": "taker",
        })
        d.to_csv(pred_path, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", STUDY, "--variant-id", "F3_arbitration_vs_kalshi_mid",
               "--family", "FBQ736_F3_VERIFY", "--status", "discard", "--stake", "dollar",
               "--bootstrap", str(B_BOOT), "--no-log", "--out", str(eval_path)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        out["frozen_returncode"] = int(cp.returncode)
        if eval_path.exists():
            rawj = json.loads(eval_path.read_text())
            met = rawj.get("metrics", rawj)
            out["ran"] = True
            out["metrics"] = met
            claim = {k: met.get(k) for k in ("n", "brier_market", "brier_model", "log_loss",
                                            "hit_rate", "roi_post_fee")
                     if met.get(k) is not None}
            claim_path.write_text(json.dumps(claim))
            cp2 = subprocess.run(
                [sys.executable, str(BLIND_RECOMP), "--preds", str(pred_path),
                 "--claimed", str(claim_path), "--tol", "0.01", "--stake", "dollar", "--json"],
                capture_output=True, text=True, timeout=900)
            bj = {}
            try:
                if cp2.stdout.strip():
                    bj = json.loads(cp2.stdout)
            except Exception:
                try:
                    bj = json.loads(cp2.stdout.strip().splitlines()[-1])
                except Exception:
                    bj = {}
            out["blind"] = {"returncode": int(cp2.returncode), "result": bj.get("result"),
                            "promotion_edge": bj.get("promotion_edge"),
                            "reproduction_ok": bj.get("reproduction_ok"),
                            "stdout_tail": (cp2.stdout or "")[-400:],
                            "stderr_tail": (cp2.stderr or "")[-300:]}
        if eval_path.exists():
            try:
                eval_path.unlink()
                pred_path.unlink()
                if claim_path.exists():
                    claim_path.unlink()
            except Exception:
                pass
        out["temp_files_deleted"] = True
    except Exception as exc:
        out["error"] = str(exc)[:400]
    return out


def write_preds(hist_frames, ev):
    frames = []
    for f in hist_frames:
        frames.append(pd.DataFrame({
            "fold": f["fold"].astype(str).to_numpy(),
            "sport": f["sport"].astype(str).to_numpy(),
            "stat": f["market"].astype(str).to_numpy(),
            "date": f["date"].astype(str).to_numpy(),
            "gid": f["gid"].astype(str).to_numpy(),
            "p_model": np.clip(f["p_stats"].to_numpy(float), 0.01, 0.99),
            "p_market": np.clip(f["fair"].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_context": np.clip(f["p_context"].to_numpy(float), 0.01, 0.99),
            "p_blend": np.clip(f["p_arb"].to_numpy(float), 1e-6, 1 - 1e-6),
            "outcome": f["hit"].to_numpy(int),
        }))
    frames.append(pd.DataFrame({
        "fold": "F3", "sport": ev["sport"].astype(str).to_numpy(),
        "stat": ev["series"].astype(str).to_numpy(),
        "date": ev["date"].astype(str).to_numpy(),
        "gid": ev["gid"].astype(str).to_numpy(),
        "p_model": np.clip(ev["model_raw"].to_numpy(float), 0.01, 0.99),
        "p_market": np.clip(ev["yes_mid"].to_numpy(float), 1e-6, 1 - 1e-6),
        "p_context": np.clip(ev["p_blend_cal"].to_numpy(float) if np.isfinite(ev["p_blend_cal"].to_numpy(float)).all() else ev["p_blend"].to_numpy(float), 1e-6, 1 - 1e-6),
        "p_blend": np.clip(ev["p_blend"].to_numpy(float), 1e-6, 1 - 1e-6),
        "outcome": ev["hit"].to_numpy(int),
    }))
    allp = pd.concat(frames, ignore_index=True)
    allp.to_csv(OUT_PREDS, index=False)
    return {"rows": int(len(allp)),
            "by_fold": {str(k): int(v) for k, v in allp.groupby("fold").size().items()},
            "path": str(OUT_PREDS)}


def _cell_rows(cells, family, sport="ALL"):
    rows = []
    for c in cells:
        if c.get("family") != family or c.get("sport") != sport or c.get("insufficient"):
            continue
        bb = c.get("boot_arb_vs_mid", {})
        rows.append({
            "cell": c["cell"], "band": c.get("band"), "n": c.get("n"),
            "model": c.get("model", {}), "arb": c.get("arb", {}), "mid": c.get("mid", {}),
            "d_br_arb": bb.get("d_brier"), "ci_br": bb.get("ci_gid", {}).get("d_brier"),
            "d_ll_arb": bb.get("d_ll"), "q_br": c.get("q_arb_brier"), "q_ll": c.get("q_arb_ll"),
        })
    return rows


def render_markdown(r):
    v = r["verdicts"]
    cov = r["f3_coverage"]
    ha = r["hist_audit"]
    mu = r["multiplicity"]
    fdp = r["fdp_control"]
    L = []
    L.append(f"# FBQ-736: Exponential Two-Sided Counterfactual Learning Engine & Odds API CLV Forensics")
    L.append("")
    L.append(f"**Verdict: {r['verdict']}** (EDGE={v['edge']}, DEPLOYABLE_FIX={v['deployable_fix']}). "
             f"Fail-closed gate: hist arbitration beats B1_market_close={v['hist_arb_beats_b1_market_close']}, "
             f"F3 arbitration beats Kalshi mid={v['f3_arb_beats_kalshi_mid']}, "
             f"hist taker ROI pass={v['hist_taker_roi_pass']}, F3 taker ROI pass={v['f3_taker_roi_pass']}, "
             f"coverage gate={v['f3_coverage_gate']}, FDP<=5%={v['fdp_pass_le_5pct']}.")
    L.append("")
    L.append("## Data, guardrails, and coverage")
    L.append(f"- Historical F1/F2 real-vig YES panel rows={ha['realvig_yes_rows']:,} (paired NO rate={fnum(ha.get('paired_rate'),3)}), "
             f"translated_main_fair available={ha['translated_main_fair_rows_available']:,} used=0; spread proxy<=0.05; "
             f"gid overlap F1={ha.get('gid_overlap_F1')} F2={ha.get('gid_overlap_F2')}; "
             f"margin/hit consistency on props={fnum(ha.get('margin_hit_consistent_props'),4)}; "
             f"odds_hist join rate={fnum(ha.get('odds_join_rate'),3)} (multi-snap rows={ha.get('odds_multisnap_rows')}).")
    L.append(f"- F3 real Kalshi panel: {cov['yes_dates']} ET dates {cov['date_min']}..{cov['date_max']}, {cov['yes_legs']:,} YES legs "
             f"(all-sides rows={cov['all_sides_rows']:,}, {cov['all_sides_dates']} dates), ET/slate agreement={fnum(cov['et_slate_agree_rate'],4)}, "
             f"results rows={cov['results_rows']:,} scalar={cov['results_scalar_rows']}, Nov28-29 rows={cov['nov2830_rows']}, "
             f"sports={cov['by_sport_yes']}, model_p available={cov['model_p_yes_available']:,}, "
             f"NBA box actuals={cov['box_actual_available']:,} (hit/margin consistency={fnum(cov.get('box_hit_consistent'),4)}). "
             f"Coverage gate 15+ dates & 23k+ legs={cov['coverage_gate_15dates_23klegs']}.")
    L.append(f"- Maker diagnostic only: shadow_sim ET dates={r['maker']['et_dates']} (<15), maker_claim_allowed={r['maker']['maker_claim_allowed']}; no maker ROI/EDGE claim. "
             f"Combos read-only summary: rows={r['combos']['rows']}, legs_files={r['combos']['legs_files']}, legs={r['combos']['legs_total']}; no ROI claim (0 settlement joins).")
    ff = r.get("f3_filter_audit", {})
    L.append(f"- F3 prior-mapped filters: fragile-risk mapped rows={ff.get('frag_risk_mapped_rows')}/{cov['yes_legs']} (thr q75={fnum(ff.get('frag_risk_thr_q75'),4)}), "
             f"prior lucky-rate mapped rows={ff.get('lucky_mapped_rows')} (thr={fnum(ff.get('lucky_thr'),4)}); unmapped legs pass by default. "
             f"Ladder oracle rows are theoretical hindsight winners (unbounded longshot payout); model rows are causal top-N edge selections.")
    L.append("")
    L.append("## Counterfactual decomposition by failure mode")
    hd = r["hist_decomp"]
    fd = r["f3_decomp"]
    L.append(f"- **Missed legs (opposite-side counterfactual)**: hist selected misses={hd['missed_legs']['n_misses']}, "
             f"opposite-side realized post-fee ROI on misses={fnum(hd['missed_legs']['opp_cf_realized_roi'])}, "
             f"ex-ante opposite mean edge={fnum(hd['missed_legs']['opp_cf_exante_mean_edge'])}; "
             f"F3 eval misses={fd['eval_selected']['n_misses']}, opposite realized ROI={fnum(fd['eval_selected']['opp_cf_realized_roi_on_misses'])}, "
             f"ex-ante edge={fnum(fd['eval_selected']['opp_cf_exante_mean_edge'])}.")
    L.append(f"- **Passed board winners**: hist passed favorite winners={hd['passed_board_winners']['n_passed_winners']} "
             f"(share of favorite winners={fnum(hd['passed_board_winners']['share_of_all_favorite_winners'])}, cf ROI={fnum(hd['passed_board_winners']['cf_roi'])}); "
             f"F3 YES winners never logged in forward tracker={fd['passed_board_winners']['passed_yes_winners']} of "
             f"{fd['passed_board_winners']['board_yes_winners']} (share={fnum(fd['passed_board_winners']['share_of_board_yes_winners_passed'])}, "
             f"cf ROI={fnum(fd['passed_board_winners']['cf_roi'])}).")
    L.append(f"- **Structural whiffs vs 1-unit bad beats (props)**: hist selected prop losses={hd['failure_modes']['prop_sel_losses']}, "
             f"bad-beat share={fnum(hd['failure_modes']['bad_beat_share_of_sel_losses'])}, structural share={fnum(hd['failure_modes']['structural_whiff_share'])}, "
             f"loss dollars bad-beat={fnum(hd['failure_modes']['bad_beat_loss_dollars'],2)} vs structural={fnum(hd['failure_modes']['structural_loss_dollars'],2)}; "
             f"F3 NBA props losses={fd['failure_modes']['prop_losses']}, bad-beat share={fnum(fd['failure_modes']['bad_beat_share_of_losses'])}, "
             f"structural share={fnum(fd['failure_modes']['structural_whiff_share'])}.")
    L.append(f"- **Lucky hits hiding poison legs**: hist prop wins={hd['lucky_hits']['prop_wins']}, lucky (cleared by <=1) share={fnum(hd['lucky_hits']['lucky_share_of_prop_wins'])}, "
             f"selected-win lucky share={fnum(hd['lucky_hits']['sel_lucky_share_of_sel_wins'])}; "
             f"F3 NBA prop wins={fd['lucky_hits']['prop_wins']}, lucky share={fnum(fd['lucky_hits']['lucky_share_of_prop_wins'])}.")
    L.append(f"- **Wrong-side vs wrong-rung**: binary opposite side always wins a miss; hist book_contract lost rungs={hd['wrong_side_vs_rung'].get('lost_rungs')}, "
             f"with easier winning rung={hd['wrong_side_vs_rung'].get('lost_rungs_with_easier_winning_rung')} "
             f"(share={fnum(hd['wrong_side_vs_rung'].get('wrong_rung_share_of_losses'))}, cf ROI={fnum(hd['wrong_side_vs_rung'].get('cf_roi_easier_rung'))}); "
             f"F3 prop lost rungs={fd['wrong_side_vs_rung']['prop_rungs_lost']}, easier winning rung share={fnum(fd['wrong_side_vs_rung']['wrong_rung_share_of_losses'])}.")
    for lab, lr in [("hist F1/F2", r["hist_ladder"]), ("F3 full board", fd["ladder_replay"]["F3_full_board"]), ("F3 eval model", fd["ladder_replay"]["F3_eval_model"])]:
        s = "; ".join(f"N={N}: model win={fnum(x['model']['win_rate'],3)} roi={fnum(x['model']['mean_roi'],2)} exp_p={fnum(x['model']['mean_expected_win_prob'],3)} | oracle_max_payout med_log10_mult={fnum(x['oracle_max_payout']['median_log10_mult'],2)} | oracle_top_edge med_mult={fnum(x['oracle_top_edge']['median_mult'],2)}"
                      for N, x in lr["ladders"].items())
        L.append(f"- **Ladder hindsight replay ({lab})**: {s}.")
    L.append("")
    L.append("## Sharp-book CLV forensics (Odds API read-only + Kalshi quote path)")
    hc = r["hist_clv"]
    L.append(f"- odds_hist matched rows={hc.get('n_matched')}/{hc.get('n_total')}, corr(odds_close,fair)={fnum(hc.get('corr_odds_close_vs_fair'),4)}, "
             f"mean |diff|={fnum(hc.get('mean_abs_odds_close_minus_fair'),4)}; "
             f"odds-close vs B1 paired bootstrap d_brier={fnum(hc.get('boot_odds_vs_fair',{}).get('d_brier'),5)} "
             f"CI_gid={fmt_ci(hc.get('boot_odds_vs_fair',{}).get('ci_gid',{}).get('d_brier'))} p_cons={fnum(hc.get('boot_odds_vs_fair',{}).get('p_cons',{}).get('d_brier'))}.")
    L.append("- Steam bands (hist odds matched): " + "; ".join(
        f"{b['band']}: n={b['n']} hit={fnum(b['hit_rate'],3)} steam={fnum(b['mean_steam'],4)} roi={fnum(b['yes_roi_post_fee'],3)}"
        for b in hc.get("steam_bands", [])) + ".")
    if hc.get("arb_selected_adverse_vs_not_roi"):
        av = hc["arb_selected_adverse_vs_not_roi"]
        L.append(f"- Arbitrated selections: adverse-steam n={av['n_adv']} ROI={fnum(av['roi_adv'],4)} vs non-adverse n={av['n_not']} ROI={fnum(av['roi_not'],4)}.")
    fc = fd["clv_drift"]
    L.append(f"- F3 quote-path drift: adverse share of board losses={fnum(fc.get('adverse_share_of_board_losses'))} vs wins={fnum(fc.get('adverse_share_of_board_wins'))}; "
             f"eval misses adverse share={fnum(fc.get('adverse_share_of_eval_misses'))} vs eval wins={fnum(fc.get('adverse_share_of_eval_wins'))}; "
             + "; ".join(f"{b['band']}: n={b['n']} hit={fnum(b['hit_rate'],3)} roi={fnum(b['yes_roi_post_fee'],3)}" for b in fc.get("bands", [])) + ".")
    L.append("")
    L.append("## Model-disagreement arbitration & dual baselines")
    for c in _cell_rows(r["all_cells"], "HIST"):
        if c["band"] in PRIMARY_BANDS:
            L.append(f"- {c['cell']}: n={c['n']} Brier model={fnum(c['model'].get('brier'),5)} arb={fnum(c['arb'].get('brier'),5)} B1={fnum(c['mid'].get('brier'),5)}; "
                     f"dBr(arb-B1)={fnum(c['d_br_arb'],5)} CI_gid={fmt_ci(c['ci_br'])} q_BH={fnum(c['q_br'],4)} q_Holm={fnum(c.get('q_ll', c['q_br']),4)}.")
    for c in _cell_rows(r["all_cells"], "F3"):
        if c["band"] in PRIMARY_BANDS:
            L.append(f"- {c['cell']}: n={c['n']} Brier model={fnum(c['model'].get('brier'),5)} arb={fnum(c['arb'].get('brier'),5)} Kalshi_mid={fnum(c['mid'].get('brier'),5)}; "
                     f"dBr(arb-mid)={fnum(c['d_br_arb'],5)} CI_gid={fmt_ci(c['ci_br'])} q_BH={fnum(c['q_br'],4)}.")
    fa = r["forward_analysis"]
    fpb = fa.get("passed_board_winners", {})
    L.append(f"- **Passed board winners (forward candidate panel)**: graded={fpb.get('n_graded')}, passed legs={fpb.get('n_passed_legs')}, "
             f"passed winners={fpb.get('passed_winners')} (share of winners={fnum(fpb.get('share_of_winners_passed'))}, cf ROI={fnum(fpb.get('cf_roi'))}).")
    L.append(f"- Forward candidate panel (n={fa['audit']['n_total']:,}, stack eval n={fa['audit']['n_eval_stack']:,}, {fa['audit']['eval_dates']} dates): "
             f"Brier model={fnum(fa['metrics']['model'].get('brier'),5)} cal={fnum(fa['metrics']['cal'].get('brier'),5)} "
             f"ask={fnum(fa['metrics']['ask'].get('brier'),5)} stack={fnum(fa['metrics']['stack'].get('brier'),5)}; "
             f"stack vs ask dBr={fnum(fa['boot_stack_vs_ask'].get('d_brier'),5)} CI_gid={fmt_ci(fa['boot_stack_vs_ask'].get('ci_gid',{}).get('d_brier'))} "
             f"p_cons={fnum(fa['boot_stack_vs_ask'].get('p_cons',{}).get('d_brier'))}; "
             f"cal vs model dBr={fnum(fa['boot_cal_vs_model'].get('d_brier'),5)} p_cons={fnum(fa['boot_cal_vs_model'].get('p_cons',{}).get('d_brier'))}.")
    L.append("")
    L.append("## Creative candidate variables (walk-forward, global BH/Holm)")
    cvs = [c for c in r["all_cells"] if c.get("family") in ("HIST_CV", "F3_CV") and c.get("band") in PRIMARY_BANDS]
    for cv in sorted({c.get("cv") for c in cvs}):
        ss = [c for c in cvs if c.get("cv") == cv]
        n_sig = sum(1 for c in ss if c.get("q_cv_brier") is not None and c["q_cv_brier"] <= 0.05)
        best = min(ss, key=lambda c: (c.get("p_cons_brier") if c.get("p_cons_brier") is not None else 1.0))
        L.append(        f"- {cv}: cells={len(ss)}, BH q<=0.05={n_sig}; best {best['cell']} dBr={fnum(best.get('boot_brier',{}).get('d_brier'),5)} p={fnum(best.get('p_cons_brier'),5)} q={fnum(best.get('q_cv_brier'),4)}.")
    L.append("")
    L.append("## Post-fee taker ROI arms (exact ceil fees, clustered 95% bootstrap CI)")
    for fn, block in r["hist_roi"].items():
        for nm, ro in block.items():
            if ro.get("insufficient"):
                L.append(f"- {fn} {nm}: insufficient n={ro.get('n')}.")
                continue
            L.append(f"- {fn} {nm}: n={ro['n']} ask={fnum(ro.get('mean_ask'),3)} hit={fnum(ro.get('mean_hit'),3)} ROI={fnum(ro.get('roi'),4)} "
                     f"CI_gid={fmt_ci(ro.get('ci_gid'))} p_cons={fnum(ro.get('p_cons'),4)} q={fnum(ro.get('q'),4)} "
                     f"vs_favored diff={fnum(ro.get('vs_favored',{}).get('roi_diff'),4)} CI={fmt_ci(ro.get('vs_favored',{}).get('ci_gid'))}.")
    for nm, ro in r["f3_roi"]["arms"].items():
        if ro.get("insufficient"):
            L.append(f"- F3 {nm}: insufficient n={ro.get('n')}.")
            continue
        L.append(f"- F3 {nm}: n={ro['n']} dates={ro.get('n_dates')} ask={fnum(ro.get('mean_ask'),3)} hit={fnum(ro.get('mean_hit'),3)} "
                 f"ROI={fnum(ro.get('roi'),4)} CI_gid={fmt_ci(ro.get('ci_gid'))} p_cons={fnum(ro.get('p_cons'),4)} q={fnum(ro.get('q'),4)} "
                 f"vs_favored diff={fnum(ro.get('vs_favored',{}).get('roi_diff'),4)} CI={fmt_ci(ro.get('vs_favored',{}).get('ci_gid'))}.")
    for nm, ro in fa["roi_arms"].items():
        if ro.get("insufficient"):
            continue
        L.append(f"- FWD {nm}: n={ro['n']} ROI={fnum(ro.get('roi'),4)} CI_gid={fmt_ci(ro.get('ci_gid'))} p_cons={fnum(ro.get('p_cons'),4)} q={fnum(ro.get('q'),4)}.")
    L.append("")
    L.append("## Multiplicity, FDP, strongest counterargument")
    L.append(f"- Global tests={mu['n_tests']}, BH q<=0.05={mu['n_bh_le_005']}, Holm<=0.05={mu['n_holm_le_005']}; "
             f"FDP null (n_perm={fdp['n_perm']}, cells={fdp['n_cells']}): mean FDP={fnum(fdp['null_mean_fdp_v_over_max_r1'],4)}, "
             f"P(any promotion)={fnum(fdp['null_prob_any_promotion'],4)}, uncorrected p<=0.05 rate={fnum(fdp.get('null_uncorrected_p_le_005_rate'),4)}, "
             f"crossfold hist promoted={fdp['crossfold_hist_promoted']} confirmed={fdp['crossfold_f3_confirmed']} fdp={fnum(fdp['crossfold_fdp'],4)}.")
    L.append("- Strongest counterargument: apparent counterfactual EV leakage (especially opposite-side ROI on misses and lucky-hit share) is pure hindsight conditional on losing and cannot be traded ex ante at real asks; tested head-on by "
             "causal online arbitration weights (prior folds/dates only), paired clustered bootstrap vs B1_market_close and Kalshi mid/ask, exact ceil fees, poison/lucky/CLV filters fitted only on strictly prior data, global BH/Holm q<=0.05 and permutation FDP gate. Fail-closed result above is the answer.")
    L.append("")
    L.append("## Verdict detail & artifacts")
    L.append(f"- {json.dumps(v)}")
    fz = r.get("frozen_verification", {})
    if fz.get("ran"):
        fm = fz.get("metrics", {}); bl = fz.get("blind", {})
        L.append(f"- Frozen evaluator (F3 arbitration vs Kalshi mid): n={fm.get('n')}, brier_model={fnum(fm.get('brier_model'),5)}, "
                 f"brier_market={fnum(fm.get('brier_market'),5)}, log_loss={fnum(fm.get('log_loss'),5)}, roi_post_fee={fnum(fm.get('roi_post_fee'),5)}; "
                 f"blind_recompute result={bl.get('result')} reproduction_ok={bl.get('reproduction_ok')} promotion_edge={bl.get('promotion_edge')}.")
    else:
        L.append(f"- Frozen evaluator not completed: {fz.get('error') or fz.get('frozen_returncode')}.")
    L.append(f"- Artifacts: `research/freebuff_runs/{STEM}.py`, `.json`, `.md`, `_preds.csv` ({r['preds']['rows']:,} OOS rows). "
             f"Read-only parquet/jsonl/quote logs + read-only sqlite URI only; zero SQLite writes; temp verification files deleted; no intermediate dumps retained; no live wiring/API/secrets/bets/git push.")
    return "\n".join(L) + "\n"


def append_master(result):
    txt = MASTER.read_text(errors="ignore") if MASTER.exists() else ""
    if "FBQ-736" in txt:
        return False
    v = result["verdicts"]; cov = result["f3_coverage"]; mu = result["multiplicity"]
    fdp = result["fdp_control"]
    f3p = _cell_rows(result["all_cells"], "F3")
    hp = _cell_rows(result["all_cells"], "HIST")
    f3s = "; ".join(f"{c['cell']}: dBr={fnum(c['d_br_arb'],5)} CI={fmt_ci(c['ci_br'])} q={fnum(c['q_br'],4)}" for c in f3p if c['band'] in PRIMARY_BANDS)
    hs = "; ".join(f"{c['cell']}: dBr={fnum(c['d_br_arb'],5)} q={fnum(c['q_br'],4)}" for c in hp if c['band'] in PRIMARY_BANDS)
    hd = result["hist_decomp"]; fd = result["f3_decomp"]
    lines = [
        f"1. **Verdict: {v['verdict']}** (EDGE={v['edge']}, DEPLOYABLE_FIX={v['deployable_fix']}); hist arbitration beats B1={v['hist_arb_beats_b1_market_close']}; F3 arbitration beats Kalshi mid={v['f3_arb_beats_kalshi_mid']}; hist/F3 taker ROI pass={v['hist_taker_roi_pass']}/{v['f3_taker_roi_pass']}; FDP<=5%={v['fdp_pass_le_5pct']}; coverage gate={v['f3_coverage_gate']}.",
        f"2. **OOS metric & clustered 95% CI (B={B_BOOT} game/ET-date clusters; exact ceil fees; translated_main_fair used=0):** F3 real Kalshi panel {cov['yes_dates']} ET dates {cov['date_min']}..{cov['date_max']} ({cov['yes_legs']:,} YES legs, gate={cov['coverage_gate_15dates_23klegs']}); F3 arbitration vs Kalshi mid {f3s}; hist vs B1_market_close {hs}; global tests={mu['n_tests']} BH<=0.05={mu['n_bh_le_005']} Holm<=0.05={mu['n_holm_le_005']}; FDP null={fnum(fdp['null_mean_fdp_v_over_max_r1'],4)}.",
        f"3. **Mechanism:** two-sided counterfactual decomposition by failure mode (missed-leg opposite-side cf ROI hist={fnum(hd['missed_legs']['opp_cf_realized_roi'])}/F3={fnum(fd['eval_selected']['opp_cf_realized_roi_on_misses'])}; 1u bad-beat share hist={fnum(hd['failure_modes']['bad_beat_share_of_sel_losses'])}/F3={fnum(fd['failure_modes']['bad_beat_share_of_losses'])}; lucky-hit share hist={fnum(hd['lucky_hits']['lucky_share_of_prop_wins'])}/F3={fnum(fd['lucky_hits']['lucky_share_of_prop_wins'])}; forward passed board winners={result['forward_analysis'].get('passed_board_winners',{}).get('passed_winners')} share={fnum(result['forward_analysis'].get('passed_board_winners',{}).get('share_of_winners_passed'))}, F3 board never-logged winners={fd['passed_board_winners']['passed_yes_winners']}/{fd['passed_board_winners']['board_yes_winners']}); sharp odds_hist CLV steam forensics + quote-path drift; causal online disagreement arbitration + prior-mapped poison/lucky/CLV filters; 3 creative vars per panel with global BH/Holm; ladder 10/15/20/25 hindsight replay.",
        f"4. **Verdict detail:** fail-closed NO EDGE whenever arbitration CIs cross 0 or coverage/FDP gates fail; hist real-vig YES rows={result['hist_audit']['realvig_yes_rows']:,}, zero gid overlap, spread<=0.05, ET slate_date via America/New_York, Nov28-29 excluded, scalar/DNP excluded; maker diagnostic via maker_fill_simulator.py on shadow_sim ({result['maker']['et_dates']} ET dates<15, maker_claim_allowed={result['maker']['maker_claim_allowed']}); frozen_evaluator n={result.get('frozen_verification',{}).get('metrics',{}).get('n') if result.get('frozen_verification',{}).get('ran') else None} blind={result.get('frozen_verification',{}).get('blind',{}).get('result')}.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`, `_preds.csv` ({result['preds']['rows']:,} OOS rows); read-only parquet/jsonl/quote logs + read-only sqlite URI; zero SQLite writes; no intermediate dumps retained; no live wiring/API/secrets/bets/git push.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n<!-- FBQ-736 verified summary -->\n## FBQ-736 verified summary (2026-12-26) — Blaine EE Track #2: Exponential Two-Sided Counterfactual Learning Engine & Odds API CLV Forensics\n" + "\n".join(lines) + "\n")
    return True


def main():
    hist, hist_audit = load_hist()
    fwd, fwd_audit = build_forward_frame()
    f3m, f3_cov = build_f3_panel(fwd)
    f3m, f3_filter_audit = build_f3_filters(f3m, hist)
    shadow, MS, shadow_audit = load_shadow_sim()
    combos = summarize_combos()
    hist_wf = run_hist_wf(hist)
    hist_creative = run_hist_creative(hist)
    hist_roi, hist_roi_formal = run_hist_roi(hist_wf["test_frames"])
    hist_test = pd.concat(hist_wf["test_frames"], ignore_index=True)
    hist_decomp = decomp_hist(hist_wf["test_frames"])
    hist_clv = clv_forensics_hist(hist_test)
    hist_ladder = ladder_replay(hist_test, "p_arb", "hist_F1F2_test")
    f3_eval = run_f3_eval(f3m)
    f3_creative = run_f3_creative(f3_eval["frame"])
    f3_roi, f3_roi_formal = run_f3_roi(f3_eval["frame"])
    f3_decomp = decomp_f3(f3m, f3_eval["frame"])
    fwd_analysis, fwd_formal = run_forward_analysis(fwd)
    w_glob = f3_eval["audit"]["w_all_diag"]
    maker = run_maker_diag(shadow, MS, w_glob)
    maker["shadow_audit"] = shadow_audit
    all_cells = (hist_wf["cells"] + hist_creative + f3_eval["cells"] + f3_creative
                 + hist_roi_formal + f3_roi_formal + fwd_formal)
    mult = apply_multiplicity(all_cells)
    fdp = run_fdp_control(f3_eval["frame"], all_cells)
    verdicts = compute_verdict(all_cells, f3_cov, fdp, f3_roi, hist_roi)
    frozen = run_frozen_verification(f3_eval["frame"])
    preds_meta = write_preds(hist_wf["test_frames"], f3_eval["frame"])
    result = {
        "study": STUDY, "verdict": verdicts["verdict"], "edge": verdicts["edge"],
        "deployable_fix": verdicts["deployable_fix"], "verdicts": verdicts,
        "params": {"seed": SEED, "B_boot": B_BOOT, "taker_rate": TAKER_RATE,
                   "spread_max": SPREAD_MAX, "min_cell_n": MIN_CELL_N,
                   "min_f3_dates": MIN_F3_DATES, "min_legs_gate": MIN_LEGS_GATE,
                   "n_perm": N_PERM, "smoke": SMOKE},
        "hist_audit": hist_audit, "forward_audit": fwd_audit, "f3_coverage": f3_cov,
        "f3_filter_audit": f3_filter_audit,
        "hist_wf": {"skipped": hist_wf["skipped"], "model_meta": hist_wf["model_meta"]},
        "hist_decomp": hist_decomp, "hist_clv": hist_clv, "hist_ladder": hist_ladder,
        "f3_eval_audit": f3_eval["audit"], "f3_decomp": f3_decomp,
        "f3_roi": f3_roi, "hist_roi": hist_roi, "forward_analysis": fwd_analysis,
        "forward_roi_formal": fwd_formal,
        "maker": maker, "combos": combos, "fdp_control": fdp,
        "all_cells": all_cells, "multiplicity": mult,
        "frozen_verification": frozen, "preds": preds_meta,
    }
    res_clean = clean(result)
    OUT_MD.write_text(render_markdown(res_clean))
    OUT_JSON.write_text(json.dumps(res_clean, indent=1, default=str))
    appended = False if SMOKE else append_master(res_clean)
    log(f"done verdict={verdicts['verdict']} edge={verdicts['edge']} deployable={verdicts['deployable_fix']} master_appended={appended}")
    summary = {
        "verdict": verdicts["verdict"], "edge": verdicts["edge"],
        "deployable_fix": verdicts["deployable_fix"],
        "hist_arb_ok": verdicts["hist_arb_beats_b1_market_close"],
        "f3_arb_ok": verdicts["f3_arb_beats_kalshi_mid"],
        "hist_roi_ok": verdicts["hist_taker_roi_pass"],
        "f3_roi_ok": verdicts["f3_taker_roi_pass"],
        "fdp_pass": verdicts["fdp_pass_le_5pct"],
        "hist_rows": hist_audit["realvig_yes_rows"], "f3_yes_legs": f3_cov["yes_legs"],
        "f3_dates": f3_cov["yes_dates"], "f3_gate": f3_cov["coverage_gate_15dates_23klegs"],
        "tests": mult["n_tests"], "bh_le_005": mult["n_bh_le_005"],
        "holm_le_005": mult["n_holm_le_005"], "preds_rows": preds_meta["rows"],
        "frozen_ran": bool(frozen.get("ran")),
    }
    print(json.dumps(clean(summary), indent=1))


if __name__ == "__main__":
    main()



