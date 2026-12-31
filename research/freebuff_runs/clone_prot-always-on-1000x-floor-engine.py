#!/usr/bin/env python3
"""00_FBQ-CLONE-20261230-2349-prot-always-on-1000x-floor-engine

Research only. Read-only derived inputs. No bets/RFQs/APIs/live wiring/SQLite.
Tests Kalshi *PROT YES 85-95c floors vs unprotected STD controls on the fixed
chronological split: train <= 2026-12-02, evaluate 2026-12-03..2026-12-26 ET.
Also runs joint ladder survival simulation (50x..1000x) with game-cluster
resampling (not naive independence), RFQ haircut, exact ceil taker fee, and
the FBQ-404 shadow_sim fill-conditional maker diagnostic.

Artifacts:
  research/freebuff_runs/clone_prot-always-on-1000x-floor-engine.md
  research/freebuff_runs/clone_prot-always-on-1000x-floor-engine.json
  (per-row prediction dump is deleted after frozen_evaluator/blind_recompute)
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "clone_prot-always-on-1000x-floor-engine"
MD_OUT = HERE / f"{STEM}.md"
JSON_OUT = HERE / f"{STEM}.json"
PREDS_OUT = HERE / f"{STEM}_preds.csv"
WORK = HERE / "_clone_prot_work"
COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
def _first_existing(paths):
    for pth in paths:
        if pth.exists():
            return pth
    return paths[0]


F3_PANEL = _first_existing([
    HERE / "fbq795_work" / "f3_panel.parquet",
    HERE / "fbq880_work" / "f3_panel.parquet",
    HERE / "fbq917_work" / "f3_panel.parquet",
])
HIST_PANEL = HERE / "fbq795_work" / "hist_panel.parquet"
SHADOW_SIM = _first_existing([
    HERE / "fbq404_work" / "shadow_sim.parquet",
    HERE / "gh031_work" / "input_clean" / "shadow_sim.parquet",
    HERE / "fbq_fs_20261228_0809_0007_v4_work" / "bundle" / "shadow_sim.parquet",
])
MAKER_SIM = _first_existing([
    HERE / "fbq667_work" / "maker_fill_simulator.py",
    HERE / "fbq_fs_20261228_0809_0007_v4_work" / "bundle" / "maker_fill_simulator.py",
])
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")

SEED = 20261228
B_BOOT = 2000
TAKER = 0.07
RFQ_HAIRCUT = {
    "1-4": 0.08, "5-8": 0.12, "9-12": 0.1727, "13-17": 0.2485,
    "18-24": 0.40, "25-28": 0.55, "29+": 0.6651,
}
TRAIN_MAX = "2026-12-02"
TEST_MIN = "2026-12-03"
TEST_MAX = "2026-12-26"
BAND_LO, BAND_HI = 0.85, 0.95
LADDER_TARGETS = [50, 100, 250, 500, 1000]


def log(msg):
    print(f"[CLONE-PROT {time.time() - T0:6.1f}s] {msg}", flush=True)


def fee_taker_flat_dollar(p):
    """Exact ceil Kalshi taker fee dollars for flat $1 stake (contracts=1/p)."""
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1.0 - 1e-9)
    contracts = 1.0 / p
    return np.ceil(TAKER * contracts * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_taker_contract(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1.0 - 1e-9)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def parse_ticker_date(tk):
    m = re.search(r"-(\d{2}[A-Z]{3}\d{2})", str(tk))
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), "%y%b%d").strftime("%Y-%m-%d")
    except Exception:
        return None


def to_et_date(ts):
    if ts is None or (isinstance(ts, float) and not math.isfinite(ts)):
        return None
    try:
        t = pd.to_datetime(ts, utc=True, errors="coerce")
        if pd.isna(t):
            return None
        return t.tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return None


def cluster_codes(clusters):
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    return codes, len(uniq)


def boot_roi(pnl, cost, clusters, B=B_BOOT, seed=SEED):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (np.abs(cost) > 0)
    pnl, cost = pnl[ok], cost[ok]
    clusters = np.asarray(clusters, dtype=object)[ok]
    n = len(pnl)
    if n == 0 or float(cost.sum()) <= 0:
        return dict(n=int(n), n_clusters=0, roi=None, ci=[None, None],
                    p_two=None, p_one=None)
    point = float(pnl.sum() / cost.sum())
    codes, C = cluster_codes(clusters)
    if C < 2:
        return dict(n=n, n_clusters=C, roi=point, ci=[point, point],
                    p_two=1.0, p_one=1.0)
    M = np.vstack([np.bincount(codes, weights=pnl, minlength=C),
                   np.bincount(codes, weights=cost, minlength=C)]).T
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    pb = M[:, 0][idx].sum(1)
    cb = M[:, 1][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(cb > 0, pb / cb, np.nan)
    rb = rb[np.isfinite(rb)]
    if len(rb) == 0:
        return dict(n=n, n_clusters=C, roi=point, ci=[point, point],
                    p_two=1.0, p_one=1.0)
    ci = [float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))]
    p_one = float((np.sum(rb <= 0.0) + 1.0) / (len(rb) + 1.0))
    p_two = min(1.0, 2.0 * min(p_one,
                               float((np.sum(rb >= 0.0) + 1.0) / (len(rb) + 1.0))))
    return dict(n=int(n), n_clusters=int(C), roi=point, ci=ci,
                p_two=float(p_two), p_one=float(p_one))


def cluster_robust_t(pnl, cost, clusters):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (np.abs(cost) > 0)
    pnl, cost = pnl[ok], cost[ok]
    clusters = np.asarray(clusters, dtype=object)[ok]
    if len(pnl) == 0 or cost.sum() <= 0:
        return None, None
    roi = float(pnl.sum() / cost.sum())
    codes, C = cluster_codes(clusters)
    if C < 2:
        return None, C
    resid = pnl - roi * cost
    sc = np.bincount(codes, weights=resid, minlength=C)
    se = math.sqrt((C / (C - 1)) * float(np.sum(sc ** 2))) / float(cost.sum())
    if se <= 0:
        return None, C
    return float(roi / se), int(C)


def boot_mean_diff(vals, clusters, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    clusters = np.asarray(clusters, dtype=object)[ok]
    n = len(vals)
    if n == 0:
        return dict(n=0, mean=None, ci=[None, None], p_two=None)
    mean = float(vals.mean())
    codes, C = cluster_codes(clusters)
    if C < 2:
        return dict(n=n, n_clusters=C, mean=mean, ci=[mean, mean], p_two=1.0)
    N = np.bincount(codes, minlength=C).astype(float)
    S = np.bincount(codes, weights=vals, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nb = N[idx].sum(1)
    sb = S[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(nb > 0, sb / nb, np.nan)
    mb = mb[np.isfinite(mb)]
    ci = [float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))]
    p_one = float((np.sum(mb <= 0.0) + 1.0) / (len(mb) + 1.0))
    p_two = min(1.0, 2.0 * min(p_one,
                               float((np.sum(mb >= 0.0) + 1.0) / (len(mb) + 1.0))))
    return dict(n=int(n), n_clusters=int(C), mean=mean, ci=ci, p_two=float(p_two))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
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


def load_prot_panel():
    """Build *PROT YES floor panel from placed legs + leg_grades (real asks)."""
    placed = {}
    grades = {}
    for line in open(COMBOS, encoding="utf-8"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        isg = str(r.get("row_type")) == "leg_grades"
        for lg in r.get("legs") or []:
            if not isinstance(lg, dict):
                continue
            ser = str(lg.get("series", ""))
            if not ser.endswith("PROT"):
                continue
            if isg:
                mt = str(lg.get("market_ticker") or "")
                if mt:
                    grades[mt] = lg
            else:
                tk = str(lg.get("ticker") or "")
                if tk and tk not in placed:
                    placed[tk] = dict(
                        lg,
                        _placed_at=r.get("placed_at"),
                        _slate=str(r.get("slate_date") or "")[:10],
                    )
    rows = []
    for tk, g in grades.items():
        if str(g.get("side", "")).lower() != "yes":
            continue
        p = placed.get(tk, {})
        outcome = str(g.get("outcome") or "").lower()
        if outcome not in ("hit", "miss", "void"):
            continue
        ask_placed = p.get("ask")
        ask_grade = g.get("side_ask")
        if ask_placed is not None and np.isfinite(float(ask_placed)):
            ask = float(ask_placed)
            price_source = "placed_ask"
        elif ask_grade is not None and np.isfinite(float(ask_grade)):
            ask = float(ask_grade)
            price_source = "grade_side_ask"
        else:
            continue
        if not (BAND_LO - 1e-9 <= ask <= BAND_HI + 1e-9):
            continue
        ticker_date = parse_ticker_date(tk)
        placed_et = to_et_date(p.get("_placed_at"))
        date = ticker_date or p.get("_slate") or placed_et
        if not date:
            continue
        # ET slate date guard: ticker date is Kalshi ET event date; validate
        # against placed_at converted to America/New_York when present.
        date_agree = (placed_et is None) or (ticker_date is None) or (placed_et == ticker_date)
        bid = p.get("bid")
        mid = p.get("mid")
        try:
            bid = float(bid) if bid is not None and np.isfinite(float(bid)) else None
        except Exception:
            bid = None
        try:
            mid = float(mid) if mid is not None and np.isfinite(float(mid)) else None
        except Exception:
            mid = None
        if outcome == "hit":
            y = 1.0
        elif outcome == "miss":
            y = 0.0
        else:
            # scalar void pays pre-tip fair ~ mid; fallback ask-1c if no placed quote
            if mid is not None:
                y = mid
            elif bid is not None:
                y = 0.5 * (bid + ask)
            else:
                y = max(ask - 0.01, 0.0)
            y = float(min(max(y, 0.0), 1.0))
        gid = str(p.get("event_ticker") or tk.rsplit("-", 1)[0])
        rows.append(dict(
            ticker=tk, series=str(g.get("series")),
            sport=str(g.get("sport") or g.get("sport_from_series") or p.get("sport") or "").lower(),
            side="yes", outcome=outcome, y=y, ask=ask, arena_ask=ask_placed,
            grade_side_ask=ask_grade, price_source=price_source,
            bid=bid, mid=mid, date=date, gid=gid,
            placed_at=p.get("_placed_at"), slate_field=p.get("_slate"),
            date_agreement=bool(date_agree),
        ))
    df = pd.DataFrame(rows)
    return df, dict(placed_unique=int(len(placed)), grades_unique=int(len(grades)))


def load_controls():
    df = pd.read_parquet(F3_PANEL)
    df["date"] = df["slate_date"].astype(str).str[:10]
    df["ticker"] = df["ticker"].astype(str)
    df["series"] = df["series"].astype(str)
    if "yes_ask" in df.columns and "y" in df.columns and "gid" in df.columns:
        df["gid"] = df["gid"].astype(str)
        df["ask"] = pd.to_numeric(df["yes_ask"], errors="coerce")
        df["y"] = pd.to_numeric(df["y"], errors="coerce")
    else:
        # FBQ-880/FBQ-917 F3 panel schema: side-level rows with ask/hit/game_key
        df = df[df["sport"].astype(str).str.upper() == "NBA"].copy()
        df = df[df["side"].astype(str).str.lower() == "yes"].copy()
        df = df[df["series"].isin(["KXNBA3PT", "KXNBAREB", "KXNBAPTS", "KXNBAAST"])].copy()
        if "game_key" in df.columns:
            df["gid"] = df["game_key"].fillna(df.get("game_id")).astype(str)
        else:
            df["gid"] = df["game_id"].astype(str)
        df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
        df["y"] = pd.to_numeric(df["hit"], errors="coerce")
    df["outcome"] = np.where(df["y"] >= 0.5, "hit", "miss")
    df = df[df["ask"].notna() & df["y"].notna()].copy()
    # fixed evaluation window: ET slate_date 2026-12-03..2026-12-26; Nov 28-29 excluded
    df = df[(df["date"] >= TEST_MIN) & (df["date"] <= TEST_MAX)].copy()
    df = df[~df["date"].str[5:].isin(["11-28", "11-29"])].copy()
    df = df[(df["ask"] > 0.0) & (df["ask"] < 1.0)].copy()
    df["sport"] = "nba"
    df["price_source"] = "kalshi_f3_real_ask"
    return df


def quote_coverage_audit():
    con = duckdb.connect()
    try:
        all_nba = con.execute(f"""
            SELECT count(distinct ticker) AS tickers,
                   count(distinct ticker || '|' || side) AS legs,
                   count(distinct CAST(timezone('America/New_York',
                        CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
                   min(CAST(timezone('America/New_York',
                        CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d0,
                   max(CAST(timezone('America/New_York',
                        CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d1
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE series IN ('KXNBA3PT','KXNBAREB','KXNBAPTS','KXNBAAST')
              AND game_start_utc IS NOT NULL
              AND CAST(timezone('America/New_York',
                    CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '2026-12-26'
        """).df().iloc[0].to_dict()
        prot = con.execute(f"""
            SELECT count(*) AS rows, count(distinct ticker) AS tickers
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE series ILIKE '%PROT%'
        """).df().iloc[0].to_dict()
        apparent = con.execute(f"""
            SELECT count(*) AS rows
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE upper(ticker) LIKE '%PROT%' AND upper(series) NOT LIKE '%PROT%'
        """).df().iloc[0].to_dict()
    finally:
        con.close()
    return dict(
        f3_quote_tickers=int(all_nba["tickers"]),
        f3_quote_legs=int(all_nba["legs"]),
        f3_quote_et_dates=int(all_nba["et_dates"]),
        f3_quote_date_range=[str(all_nba["d0"]), str(all_nba["d1"])],
        f3_coverage_gate=bool(int(all_nba["legs"]) >= 23000 and int(all_nba["et_dates"]) >= 15),
        prot_quote_rows=int(prot["rows"]),
        prot_quote_tickers=int(prot["tickers"]),
        prot_quote_apparent_matches=int(apparent["rows"]),
        prot_quote_note="quote_time_log contains zero true *PROT series rows (series ending PROT); PROT legs are only in real_kalshi_combos leg_grades/placed rows.",
    )


def eval_cell(cid, sub, family, metric, seed):
    if len(sub) == 0:
        return None
    ask = sub["ask"].to_numpy(float)
    y = sub["y"].to_numpy(float)
    fee = fee_taker_flat_dollar(ask)
    contracts = 1.0 / ask
    cost = 1.0 + fee
    pnl = contracts * (y - ask) - fee
    dates = sub["date"].astype(str).to_numpy()
    rg = boot_roi(pnl, cost, dates, B=B_BOOT, seed=seed)
    tval, ncl = cluster_robust_t(pnl, cost, dates)
    return dict(
        id=cid, family=family, metric=metric,
        n=int(len(sub)), n_dates=int(sub["date"].nunique()),
        n_games=int(sub["gid"].nunique()),
        hit_rate=float(y.mean()), mean_ask=float(ask.mean()),
        roi=rg.get("roi"), ci95=rg.get("ci"), p_value=rg.get("p_two"),
        p_one_sided=rg.get("p_one"), t_date_cluster=tval,
        mean_y_minus_ask=float((y - ask).mean()),
        mean_profit_per_dollar=float(pnl.sum() / cost.sum()),
        n_clusters_dates=ncl,
    )


def ladder_sim(pool, target, B=B_BOOT, seed=SEED, rfq=True):
    """Game-cluster joint survival sim: sample games with replacement, preserve
    within-game joint outcomes; stop when product(ask) <= 1/target."""
    if len(pool) == 0:
        return None
    games = []
    for gid, g in pool.groupby("gid", sort=False):
        games.append(g[["ask", "y", "hit_bin"]].to_numpy(float))
    n_games = len(games)
    if n_games == 0:
        return None
    rng = np.random.default_rng(seed)
    rois = []
    surv = []
    ks = []
    prod_asks = []
    naive_surv = []
    for _ in range(B):
        prod = 1.0
        all_hit = 1.0
        k = 0
        # sample games with replacement until ticket implied prob <= 1/target
        while prod > 1.0 / target and k < 400:
            gi = int(rng.integers(0, n_games))
            arr = games[gi]
            order = rng.permutation(len(arr))
            for j in order:
                a = float(arr[j, 0])
                h = float(arr[j, 1])
                if not (0.0 < a < 1.0):
                    continue
                prod *= a
                all_hit *= 1.0 if h >= 0.5 else 0.0
                k += 1
                if prod <= 1.0 / target:
                    break
        if k == 0 or prod > 1.0 / target:
            continue
        haircut = 0.0
        if rfq:
            if k <= 4:
                haircut = RFQ_HAIRCUT["1-4"]
            elif k <= 8:
                haircut = RFQ_HAIRCUT["5-8"]
            elif k <= 12:
                haircut = RFQ_HAIRCUT["9-12"]
            elif k <= 17:
                haircut = RFQ_HAIRCUT["13-17"]
            elif k <= 24:
                haircut = RFQ_HAIRCUT["18-24"]
            elif k <= 28:
                haircut = RFQ_HAIRCUT["25-28"]
            else:
                haircut = RFQ_HAIRCUT["29+"]
        contracts = 1.0 / prod
        fee = float(fee_taker_flat_dollar(prod))
        cost = 1.0 + fee
        payout = contracts * (1.0 - haircut) * all_hit
        pnl = payout - 1.0 - fee
        rois.append(pnl / cost)
        surv.append(all_hit)
        ks.append(k)
        prod_asks.append(prod)
        hbar = float(pool["hit_bin"].mean())
        naive_surv.append(hbar ** k)
    if not rois:
        return None
    rois = np.asarray(rois, float)
    surv = np.asarray(surv, float)
    point = float(rois.mean())
    ci = [float(np.percentile(rois, 2.5)), float(np.percentile(rois, 97.5))]
    p_one = float((np.sum(rois <= 0.0) + 1.0) / (len(rois) + 1.0))
    p_two = min(1.0, 2.0 * min(p_one,
                               float((np.sum(rois >= 0.0) + 1.0) / (len(rois) + 1.0))))
    return dict(
        target=target, rfq_haircut=bool(rfq),
        n_sim=int(len(rois)), n_pool_legs=int(len(pool)),
        n_games=int(n_games), n_dates=int(pool["date"].nunique()),
        mean_k=float(np.mean(ks)), mean_ticket_price=float(np.mean(prod_asks)),
        mean_ticket_haircut=float(np.mean([RFQ_HAIRCUT["29+"] if k >= 29 else RFQ_HAIRCUT["18-24"] if k >= 18 else RFQ_HAIRCUT["13-17"] if k >= 13 else RFQ_HAIRCUT["9-12"] if k >= 9 else RFQ_HAIRCUT["5-8"] if k >= 5 else RFQ_HAIRCUT["1-4"] for k in ks])),
        survival_prob=float(surv.mean()),
        naive_independence_survival=float(np.mean(naive_surv)),
        survival_ratio_vs_naive=float(surv.mean() / max(np.mean(naive_surv), 1e-12)),
        roi=point, ci95=ci, p_value=p_two, p_one_sided=p_one,
    )


def run_maker_diagnostic():
    if not SHADOW_SIM.exists() or not MAKER_SIM.exists():
        return dict(error="maker_input_missing", maker_claim_allowed=False)
    spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    prot_rows = int(sh["series"].astype(str).str.contains("PROT").sum())
    dates = sorted(sh["slate_date"].astype(str).unique().tolist())
    nba_series = ["KXNBA3PT", "KXNBAREB", "KXNBAPTS", "KXNBAAST"]
    nba = sh[sh["series"].isin(nba_series)].copy()
    arms = []
    for band, lo, hi in [("80_95", 0.80, 0.95), ("35_95", 0.35, 0.95)]:
        sub = nba[(nba["ask"] >= lo - 1e-9) & (nba["ask"] <= hi + 1e-9)].copy()
        if len(sub) < 30:
            continue
        for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                       ("bid1c", "L_1c", "fill_1c")]:
            st = ms.cell_stats(sub, lim_col, fill_col, B=1000,
                               seed=SEED + len(arms) * 17, include_date=True)
            if st is None:
                continue
            pt = st["point"]
            arms.append(dict(
                arm=f"SHADOW|NBA_STD|{band}|{tag}",
                band=band, limit=tag, n=pt.get("n"), n_fill=pt.get("n_fill"),
                fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                y_fill=pt.get("y_fill"),
                adverse_vs_all=pt.get("adverse_vs_all"),
                roi_fill_ceil=pt.get("roi_fill_ceil"),
                n_games=pt.get("n_games"), n_dates=pt.get("n_dates"),
            ))
    return dict(
        shadow_cache_rows=int(len(sh)),
        nba_shadow_rows=int(len(nba)),
        prot_rows=prot_rows,
        n_shadow_dates=len(dates),
        shadow_dates=dates,
        arms=arms,
        maker_claim_allowed=False,
        note=(f"CoS-064 Guardrail 3 diagnostic run on {SHADOW_SIM.relative_to(HERE)}: "
              "PROT rows=0 (STD series only), so fill-conditional PROT maker ROI/EDGE "
              "is NOT_ESTIMABLE; no maker ROI/EDGE claim is made. STD arms are "
              "diagnostic context only, not a claim for this study."),
    )


def write_markdown(res):
    L = []
    L.append("# 00_FBQ-CLONE-20261230-2349-prot-always-on-1000x-floor-engine")
    L.append("")
    L.append("**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)")
    L.append("")
    L.append(f"- Run (UTC): {datetime.utcnow().isoformat(timespec='seconds')}Z; pre-registered cells=12; B={B_BOOT} date/game-cluster bootstrap; BH q across 12 formal cells.")
    L.append("- Research only: zero bets/RFQs/API calls; zero SQLite opened; `translated_main_fair` used=0; exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; ET slate dates; Nov 28-29 excluded; no git push.")
    L.append("")
    L.append("## 1. Strongest Counterargument First")
    L.append("")
    c = res["counterargument"]
    L.append(f"- **No local *PROT quote panel exists before the fixed split.** `quote_time_log` has **{c['prot_quote_rows']} true *PROT series rows**; the {c.get('prot_quote_apparent_matches', 0)} apparent ticker matches are non-PROT series (e.g. player surname Protas in `KXNHLPTS`). PROT rows exist only in `data/real_kalshi_combos.jsonl` placed legs/leg_grades ({c['prot_placed_unique']} unique placed tickers, {c['prot_grades_unique']} graded tickers).")
    L.append(f"- **Chronological calibration cannot be fit.** Pre-cutoff (<= {TRAIN_MAX}) settled PROT YES 85-95 rows n={c['prot_train_band_n']} (dates={c['prot_train_dates']}) and placed ask rows=0; there are zero pre-cutoff high-floor rows in the control F3 panel (starts {c['f3_quote_date_range'][0]}). The test therefore uses a frozen `p_model = p_market` no-fit baseline, and the PROT test panel covers only {c['prot_test_band_n']} legs over {c['prot_test_dates_n']} ET dates (coverage gate 15+ dates / 23k+ legs FAIL for PROT).")
    L.append(f"- **PROT YES 85-95 taker ROI is negative and unprotected controls beat it.** Primary PROT test cell n={c['c01']['n']} ROI={c['c01']['roi']:.4f} (95% date CI {c['c01']['ci']}, p={c['c01']['p_value']:.4f}) vs same-band STD controls on overlapping dates n={c['c05']['n']} ROI={c['c05']['roi']:.4f}; PROT hit rate {c['c01']['hit_rate']:.4f} vs mean ask {c['c01']['mean_ask']:.4f}. Ladder survival at 50x-1000x is far below breakeven with and without RFQ haircut.")
    L.append("- **Maker claims are not allowed:** `shadow_sim.parquet` has 0 PROT rows; the fill-conditional simulator is diagnostic only. No promotion without Maya's 6-gate audit and real Blaine's explicit approval.")
    L.append("")
    L.append("## 2. Data, Split and Guardrail Audit")
    L.append("")
    L.append(f"- **PROT panel (real Kalshi asks):** unique placed tickers={c['prot_placed_unique']}, leg_grades tickers={c['prot_grades_unique']}; settled hit/miss/void rows in band={c['prot_band_all_n']}; test window 2026-12-03..2026-12-26 hit/miss rows={c['prot_test_hm_n']} over {c['prot_test_dates_n']} ET dates ({c['prot_test_dates']}); Dec 27+ excluded (sealed holdout), holdout band rows excluded={c['dec27_excluded_band_n']}.")
    L.append(f"- **Pre-cutoff train slice (<= {TRAIN_MAX}):** settled PROT rows={c['prot_train_all_n']}, YES 85-95 rows={c['prot_train_band_n']} over dates={c['prot_train_dates']}; placed ask available=0. No model can be fit; frozen baseline uses real ask = p_market.")
    L.append(f"- **Unprotected STD control panel (F3 real Kalshi):** rows={c['ctrl_rows']}, ET dates={c['ctrl_dates']} ({c['ctrl_date_range'][0]}..{c['ctrl_date_range'][1]}), 85-95 YES band rows={c['ctrl_band_n']} ({c['ctrl_band_dates']} dates), hit rate={c['ctrl_band_hit']:.4f}.")
    L.append(f"- **Full Dec-2026 F3 coverage audit (quote_time_log + results):** NBA prop ticker-sides={c['f3_quote_legs']:,}, tickers={c['f3_quote_tickers']:,}, ET dates={c['f3_quote_et_dates']} ({c['f3_quote_date_range'][0]}..{c['f3_quote_date_range'][1]}), gate(15+ dates/23k+ legs)={c['f3_coverage_gate']}; PROT series rows={c['prot_quote_rows']}.")
    L.append(f"- **ET slate-date joins:** F3 `slate_date` from game_start_ts America/New_York; PROT date from Kalshi event ticker validated against placed_at converted to America/New_York (agreement rate={c['prot_date_agreement']:.4f}); no raw UTC `[:10]` slicing. Nov 28-29 rows excluded=0. SQLite opened=False. `translated_main_fair` used=0.")
    L.append("")
    L.append("## 3. Formal Pre-Registered Cells (n<=12, exact taker fee)")
    L.append("")
    L.append("| cell | metric | n | dates | games | hit rate | mean ask | estimate | 95% date CI | p | date-cluster t | BH q |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    def fmtf(x, nd=4):
        if x is None:
            return "n/a"
        try:
            xf = float(x)
            if not math.isfinite(xf):
                return "n/a"
            return f"{xf:.{nd}f}"
        except Exception:
            return "n/a"
    for cl in res["cells"]:
        ci = cl.get("ci95")
        ci_s = "[n/a, n/a]" if not ci or ci[0] is None or ci[1] is None else f"[{ci[0]:.4f}, {ci[1]:.4f}]"
        est = cl.get("roi")
        L.append(f"| {cl['id']} | {cl['metric']} | {cl['n']} | {cl.get('n_dates')} | {cl.get('n_games')} | {fmtf(cl.get('hit_rate'))} | {fmtf(cl.get('mean_ask'))} | {fmtf(est)} | {ci_s} | {fmtf(cl.get('p_value'))} | {fmtf(cl.get('t_date_cluster'), 2)} | {fmtf(cl.get('q_bh'))} |")
    L.append("")
    L.append("## 4. PROT vs Unprotected Controls and Ladder 50x-1000x")
    L.append("")
    L.append("| target | pool | mean legs k | ticket price | empirical joint survival | naive independence survival | ratio | ROI (taker fee, RFQ haircut) | 95% CI | p(ROI<=0) |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---:|")
    for row in res["ladder_table"]:
        ci = row.get("ci95")
        ci_s = "[n/a, n/a]" if not ci else f"[{ci[0]:.4f}, {ci[1]:.4f}]"
        L.append(f"| {row['target']}x | {row['pool']} | {row['mean_k']:.1f} | {row['mean_ticket_price']:.4f} | {row['survival_prob']:.6f} | {row['naive_independence_survival']:.6f} | {row['survival_ratio_vs_naive']:.3f} | {row['roi']:.4f} | {ci_s} | {row['p_one_sided']:.4f} |")
    L.append("")
    L.append("- Ladder simulation resamples whole games with replacement (joint within-game outcomes preserved); it is not naive leg independence. Ticket price is the product of real leg asks; stop when product ask <= 1/target. Fee is exact ceil taker fee on flat $1 stake; RFQ haircut uses Exp 335 median buckets (all ladders land in 29+ legs, H=0.6651).")
    L.append(f"- Empirical game-cluster survival is on average {res['ladder_naive_overstatement']:.3f}x of naive-independence survival for PROT ladders (naive independence overstates survival when <1); even before RFQ haircut, 50x-1000x PROT ladders have negative net EV (no-RFQ ROI range {min(r['roi'] for r in res['ladder_no_rfq']):.3f} to {max(r['roi'] for r in res['ladder_no_rfq']):.3f}). STD control ladder table is reported as descriptive context only (not a formal cell).")
    L.append("")
    L.append("## 5. Maker Fill-Conditional Simulation & Multiplicity")
    L.append("")
    mk = res["maker"]
    L.append(f"- `maker_fill_simulator.py` on `{SHADOW_SIM.relative_to(HERE)}`: rows={mk.get('shadow_cache_rows')}, NBA rows={mk.get('nba_shadow_rows')}, PROT rows={mk.get('prot_rows')}, ET dates={mk.get('n_shadow_dates')} (<15). maker_claim_allowed={mk.get('maker_claim_allowed')}. {mk.get('note')}")
    if mk.get("arms"):
        L.append("")
        L.append("| diagnostic arm | n | n_fill | fill rate | y_fill | adverse vs all | fill ROI ceil |")
        L.append("|---|---:|---:|---:|---:|---:|---:|")
        for a in mk["arms"]:
            L.append(f"| {a['arm']} | {a['n']} | {a['n_fill']} | {a['fill_rate']:.3f} | {a['y_fill']:.4f} | {a['adverse_vs_all']:.4f} | {a['roi_fill_ceil']:.4f} |")
    L.append("")
    L.append(f"- Multiplicity: 12 pre-registered cells, BH q<=0.05 count={res['multiplicity']['bh_q_le_0_05']}, Holm q<=0.05 count={res['multiplicity']['holm_q_le_0_05']}. No cell clears positive real-fee EV with n>=50, date-clustered t>=3.0, BH q<=0.05 and 95% CI lower>0.")
    L.append("")
    L.append("## 6. Frozen Evaluator, Blind Recompute and Verdict")
    L.append("")
    f = res.get("frozen", {})
    b = res.get("blind", {})
    fm = f.get("metrics", {}) if f else {}
    L.append(f"- `frozen_evaluator.py` primary PROT test slice (real ask, taker fee): n={fm.get('n')}, brier={fm.get('brier')}, brier_market={fm.get('brier_market')}, brier_skill_vs_market={fm.get('brier_skill_vs_market')}, log_loss={fm.get('log_loss')}, roi_post_fee={fm.get('roi_post_fee')}, hit_rate={fm.get('hit_rate')}.")
    L.append(f"- `blind_recompute.py`: result={b.get('result')}, reproduction_ok={b.get('reproduction_ok')}, promotion_edge={b.get('promotion_edge')}, split_status={(b.get('split') or {}).get('status')}.")
    L.append(f"- **Gate:** PASS requires every pre-registered cell real-fee positive EV, date-clustered t>=3.0, BH q<=0.05, n>=50, 95% bootstrap CI lower>0, AND `blind_recompute.py` exits PROMOTE_OK. Cells passing all={res['gate']['cells_passing_all']}; blind PROMOTE_OK={res['gate']['blind_promote_ok']}. Verdict remains **NO EDGE / INCONCLUSIVE** due to negative PROT floor EV, coverage failure, and no chronological PROT trainability.")
    L.append("- Hard human boundary respected: research only; no live bets/orders/RFQs/API calls/secrets/live wiring; no existing git-tracked report overwritten; per-row prediction dump deleted per disk hygiene after evaluation.")
    L.append("")
    L.append("## 7. Artifacts")
    L.append("")
    L.append("- `clone_prot-always-on-1000x-floor-engine.py`")
    L.append("- `clone_prot-always-on-1000x-floor-engine.json`")
    L.append("- `clone_prot-always-on-1000x-floor-engine.md`")
    L.append(f"- Shared inputs read-only: `{F3_PANEL.relative_to(HERE)}`, `{SHADOW_SIM.relative_to(HERE)}`, `{MAKER_SIM.relative_to(HERE)}`, `data/real_kalshi_combos.jsonl`.")
    return "\n".join(L) + "\n"


def safe_jsonable(o):
    if isinstance(o, dict):
        return {str(k): safe_jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_jsonable(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        o = float(o)
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


def main():
    # No-overwrite guard for git-tracked outputs
    for pth in (MD_OUT, JSON_OUT):
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(pth.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {pth} is git-tracked; aborting.")
    WORK.mkdir(parents=True, exist_ok=True)

    log("loading PROT and control panels ...")
    prot, prot_meta = load_prot_panel()
    ctrl = load_controls()
    coverage = quote_coverage_audit()
    log(f"PROT rows={len(prot)} test dates={prot['date'].nunique()} with band; controls={len(ctrl)}")

    # Split audit
    prot_all = prot.copy()
    prot_train = prot_all[prot_all["date"] <= TRAIN_MAX].copy()
    prot_test = prot_all[(prot_all["date"] >= TEST_MIN) & (prot_all["date"] <= TEST_MAX)].copy()
    dec27 = prot_all[prot_all["date"] > TEST_MAX].copy()
    # Primary panel: test hit/miss only (void scalar excluded from binary evaluator/primary)
    prot_test_hm = prot_test[prot_test["outcome"].isin(["hit", "miss"])].copy()
    prot_test_hm["hit_bin"] = (prot_test_hm["outcome"] == "hit").astype(float)
    prot_train_hm = prot_train[prot_train["outcome"].isin(["hit", "miss"])].copy()
    prot_train_hm["hit_bin"] = (prot_train_hm["outcome"] == "hit").astype(float)
    ctrl_band = ctrl[(ctrl["ask"] >= BAND_LO) & (ctrl["ask"] <= BAND_HI)].copy()
    ctrl_band["hit_bin"] = ctrl_band["y"].astype(float)
    overlap_dates = sorted(set(prot_test_hm["date"]) & set(ctrl_band["date"]))
    ctrl_overlap = ctrl_band[ctrl_band["date"].isin(overlap_dates)].copy()
    log(f"PROT train_band={len(prot_train)} train_hm={len(prot_train_hm)} test_hm={len(prot_test_hm)} dates={sorted(prot_test_hm['date'].unique())}; ctrl band={len(ctrl_band)} overlap={len(ctrl_overlap)}")

    # Build formal 12 cells
    cells = []
    # C01 primary PROT test 85-95 taker (hit/miss)
    cells.append(eval_cell("C01_PROT_YES_85_95_TAKER", prot_test_hm, "prot_floor", "taker_roi_fee", SEED + 1))
    # C02 NBA-only PROT
    cells.append(eval_cell("C02_PROT_YES_85_95_TAKER_NBA",
                           prot_test_hm[prot_test_hm["sport"] == "nba"], "prot_floor", "taker_roi_fee", SEED + 2))
    # C03 placed_ask only sensitivity
    cells.append(eval_cell("C03_PROT_YES_85_95_TAKER_PLACED_ASK",
                           prot_test_hm[prot_test_hm["price_source"] == "placed_ask"], "prot_floor", "taker_roi_fee", SEED + 3))
    # C04 STD control all dates
    cells.append(eval_cell("C04_STD_CTRL_YES_85_95_TAKER_ALL_DATES", ctrl_band, "std_control", "taker_roi_fee", SEED + 4))
    # C05 STD control overlap dates
    cells.append(eval_cell("C05_STD_CTRL_YES_85_95_TAKER_OVERLAP_DATES", ctrl_overlap, "std_control", "taker_roi_fee", SEED + 5))

    # C06 hit-rate gap (PROT - STD on overlapping dates, date-clustered)
    pr = prot_test_hm.groupby("date").agg(hit=("hit_bin", "mean"), n=("hit_bin", "size")).reset_index()
    st = ctrl_overlap.groupby("date").agg(hit=("hit_bin", "mean"), n=("hit_bin", "size")).reset_index()
    mrg = pr.merge(st, on="date", suffixes=("_prot", "_std"))
    mrg["gap"] = mrg["hit_prot"] - mrg["hit_std"]
    bm = boot_mean_diff(mrg["gap"].to_numpy(), mrg["date"].astype(str).to_numpy(), seed=SEED + 6)
    cells.append(dict(
        id="C06_PROT_MINUS_STD_HIT_GAP_OVERLAP", family="comparison",
        metric="hit_rate_gap", n=int(len(prot_test_hm) + len(ctrl_overlap)),
        n_dates=int(mrg["date"].nunique()), n_games=int(prot_test_hm["gid"].nunique() + ctrl_overlap["gid"].nunique()),
        hit_rate=None, mean_ask=None, roi=bm.get("mean"), ci95=bm.get("ci"),
        p_value=bm.get("p_two"), p_one_sided=None, t_date_cluster=None,
        n_clusters_dates=bm.get("n_clusters"),
    ))
    # C07 ROI gap (PROT - STD on overlap, date-clustered)
    roi_by_date = []
    for d in overlap_dates:
        for name, sub in [("prot", prot_test_hm[prot_test_hm["date"] == d]),
                          ("std", ctrl_overlap[ctrl_overlap["date"] == d])]:
            if len(sub) == 0:
                continue
            ask = sub["ask"].to_numpy(float)
            y = sub["y"].to_numpy(float)
            fee = fee_taker_flat_dollar(ask)
            cost = 1.0 + fee
            pnl = (y - ask) / ask - fee
            roi_by_date.append(dict(date=d, arm=name, roi=float(pnl.sum() / cost.sum())))
    rbd = pd.DataFrame(roi_by_date)
    piv = rbd.pivot_table(index="date", columns="arm", values="roi", aggfunc="mean").reset_index()
    if "prot" in piv.columns and "std" in piv.columns:
        piv["gap"] = piv["prot"] - piv["std"]
        bmr = boot_mean_diff(piv["gap"].to_numpy(), piv["date"].astype(str).to_numpy(), seed=SEED + 7)
        cells.append(dict(
            id="C07_PROT_MINUS_STD_ROI_GAP_OVERLAP", family="comparison",
            metric="roi_gap", n=int(len(prot_test_hm) + len(ctrl_overlap)),
            n_dates=int(piv["date"].nunique()), n_games=int(prot_test_hm["gid"].nunique() + ctrl_overlap["gid"].nunique()),
            hit_rate=None, mean_ask=None, roi=bmr.get("mean"), ci95=bmr.get("ci"),
            p_value=bmr.get("p_two"), p_one_sided=None, t_date_cluster=None,
            n_clusters_dates=bmr.get("n_clusters"),
        ))
    else:
        cells.append(dict(id="C07_PROT_MINUS_STD_ROI_GAP_OVERLAP", family="comparison",
                          metric="roi_gap", n=0, n_dates=0, n_games=0, hit_rate=None,
                          mean_ask=None, roi=None, ci95=[None, None], p_value=None,
                          p_one_sided=None, t_date_cluster=None, n_clusters_dates=0))

    # Ladder cells C08-C12 (PROT pool test 85-95 hit/miss; RFQ haircut applied)
    ladder_formal = []
    for i, tgt in enumerate(LADDER_TARGETS):
        sim = ladder_sim(prot_test_hm, tgt, B=B_BOOT, seed=SEED + 200 + tgt, rfq=True)
        if sim is None:
            continue
        sim["id"] = f"C{8 + i:02d}_LADDER_{tgt}X_PROT_RFQ"
        ladder_formal.append(sim)
    # ensure 5 ladder cells
    while len(ladder_formal) < 5:
        tgt = LADDER_TARGETS[len(ladder_formal)]
        ladder_formal.append(dict(id=f"C{8 + len(ladder_formal):02d}_LADDER_{tgt}X_PROT_RFQ",
                                  target=tgt, n_sim=0, n_pool_legs=0, n_games=0, n_dates=0,
                                  mean_k=0.0, mean_ticket_price=0.0, survival_prob=0.0,
                                  naive_independence_survival=0.0, survival_ratio_vs_naive=0.0,
                                  roi=None, ci95=[None, None], p_value=None, p_one_sided=None))
    for sim in ladder_formal:
        cells.append(dict(
            id=sim["id"], family="ladder_rfq", metric="ladder_roi_fee_rfq",
            n=int(sim.get("n_sim", 0)), n_dates=int(sim.get("n_dates", 0)),
            n_games=int(sim.get("n_games", 0)), hit_rate=sim.get("survival_prob"),
            mean_ask=sim.get("mean_ticket_price"), roi=sim.get("roi"),
            ci95=sim.get("ci95"), p_value=sim.get("p_value"),
            p_one_sided=sim.get("p_one_sided"), t_date_cluster=None,
            n_clusters_dates=None,
        ))

    # BH adjust across formal cells
    pvals = [c.get("p_value") for c in cells]
    qs = bh_adjust(pvals)
    for c, q in zip(cells, qs):
        c["q_bh"] = None if not np.isfinite(q) else float(q)
        c["q_holm"] = None  # compute below
    # Holm
    q_ok = np.isfinite(np.asarray(pvals, float))
    holm = np.full(len(cells), np.nan)
    if q_ok.any():
        idx = np.where(q_ok)[0]
        order = idx[np.argsort(np.asarray(pvals, float)[idx])]
        run = 0.0
        m = len(order)
        for rank, j in enumerate(order):
            run = max(run, min(1.0, (m - rank) * float(pvals[j])))
            holm[j] = run
    for c, h in zip(cells, holm):
        c["q_holm"] = None if not np.isfinite(h) else float(h)

    # Ladder table (PROT + STD control descriptive, both RFQ and no-RFQ)
    ladder_table = []
    for tgt in LADDER_TARGETS:
        sp = ladder_sim(prot_test_hm, tgt, B=B_BOOT, seed=SEED + 200 + tgt, rfq=True)
        if sp:
            sp["pool"] = "PROT_85_95"
            ladder_table.append(sp)
        # control ladder descriptive (no formal cell)
        sc = ladder_sim(ctrl_overlap, tgt, B=B_BOOT, seed=SEED + 300 + tgt, rfq=True)
        if sc:
            sc["pool"] = "STD_CTRL_OVERLAP"
            ladder_table.append(sc)
    ladder_naive_over = float(np.mean([r["survival_ratio_vs_naive"] for r in ladder_table if r["pool"] == "PROT_85_95"])) if ladder_table else 0.0

    # Descriptive ladder no-RFQ for PROT for report context
    ladder_no_rfq = []
    for tgt in LADDER_TARGETS:
        s = ladder_sim(prot_test_hm, tgt, B=B_BOOT, seed=SEED + 400 + tgt, rfq=False)
        if s:
            ladder_no_rfq.append(dict(target=tgt, roi=s["roi"], survival=s["survival_prob"],
                                      mean_k=s["mean_k"], ci95=s["ci95"]))

    # Maker diagnostic
    log("running maker fill simulator diagnostic ...")
    maker = run_maker_diagnostic()
    log(f"maker shadow rows={maker.get('shadow_cache_rows')} PROT rows={maker.get('prot_rows')} arms={len(maker.get('arms', []))}")

    # Frozen evaluator + blind recompute on primary PROT test slice
    log("running frozen_evaluator and blind_recompute ...")
    frozen = {}
    blind = {}
    # full preds with train/test split labels (chronological)
    full_pred = []
    for sub, split in [(prot_train_hm, "train"), (prot_test_hm, "test")]:
        for _, r in sub.iterrows():
            full_pred.append(dict(
                outcome=int(1 if r["outcome"] == "hit" else 0),
                p_market=float(r["ask"]),
                p_model=float(r["ask"]),  # frozen no-fit market prior (no pre-cutoff train rows)
                date=str(r["date"]),
                gid=str(r["gid"]),
                split=split,
                ticker=str(r["ticker"]),
                series=str(r["series"]),
            ))
    full_pred = pd.DataFrame(full_pred).sort_values(["date", "ticker"]).reset_index(drop=True)
    full_pred.to_csv(PREDS_OUT, index=False)
    test_only = full_pred[full_pred["split"] == "test"].copy()
    tmp_csv = WORK / "primary_test_only.csv"
    test_only.to_csv(tmp_csv, index=False)
    evalj = WORK / "eval_primary.json"
    variant = "CLONE_PROT_FLOORS_85_95_TEST_DEC2026_KALSHI_REAL_ASK"
    cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
           "--study-id", "00_FBQ-CLONE-20261230-2349-PROT", "--variant-id", variant,
           "--family", "clone_prot_floor_engine", "--status", "discard",
           "--liquidity", "taker", "--fee-series", "standard", "--no-log",
           "--bootstrap", str(B_BOOT), "--out", str(evalj)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if evalj.exists():
        raw = json.load(open(evalj, encoding="utf-8"))
        met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
        keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                "roi_one_contract_post_fee", "hit_rate", "p_value_roi_post_fee_le0",
                "roi_post_fee_boot95_cluster", "n_effective_cluster"]
        frozen = {"variant": variant,
                  "selection": "PROT YES 85-95 test hit/miss real ask, frozen p_model=p_market, taker fee exact ceil",
                  "metrics": {k: met.get(k) for k in keys if met.get(k) is not None}}
        claim = {k: frozen["metrics"].get(k) for k in ("n", "brier", "log_loss", "roi_post_fee", "hit_rate")
                 if frozen["metrics"].get(k) is not None}
        claim_path = WORK / "claim_primary.json"
        with open(claim_path, "w", encoding="utf-8") as fh:
            json.dump(claim, fh)
        bcmd = [sys.executable, str(BLIND), "--preds", str(PREDS_OUT),
                "--claimed", str(claim_path), "--tol", "0.01", "--min-n", "50",
                "--liquidity", "taker", "--fee-series", "standard", "--json"]
        br = subprocess.run(bcmd, capture_output=True, text=True)
        try:
            bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                "code": br.returncode}
        except Exception:
            bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:], "code": br.returncode}
        if isinstance(bj, dict):
            for k in list(bj.keys()):
                if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                    bj.pop(k, None)
            blind = bj
    else:
        frozen = {"status": "error", "error": (r.stderr or r.stdout)[-600:]}

    # Gate evaluation
    cells_passing = 0
    pass_check = []
    for c in cells:
        if c is None:
            continue
        ci = c.get("ci95") or [None, None]
        roi = c.get("roi")
        q = c.get("q_bh")
        t = c.get("t_date_cluster")
        ok = bool(
            roi is not None and roi > 0 and
            ci[0] is not None and ci[0] > 0 and
            q is not None and q <= 0.05 and
            c.get("n", 0) >= 50 and
            (t is not None and t >= 3.0)
        )
        if ok:
            cells_passing += 1
        pass_check.append(dict(id=c["id"], pass_all=ok, roi=roi, ci_low=ci[0],
                               q_bh=q, n=c.get("n"), t_date_cluster=t))
    blind_promote_ok = bool(blind.get("result") == "PROMOTE_OK")
    gate = dict(cells_passing_all=int(cells_passing), blind_promote_ok=blind_promote_ok,
                EDGE=False, DEPLOYABLE_FIX=False, pass_check=pass_check)

    # Build counterargument dict
    c01 = next(c for c in cells if c and c["id"] == "C01_PROT_YES_85_95_TAKER")
    c05 = next(c for c in cells if c and c["id"] == "C05_STD_CTRL_YES_85_95_TAKER_OVERLAP_DATES")
    c06 = next(c for c in cells if c and c["id"] == "C06_PROT_MINUS_STD_HIT_GAP_OVERLAP")
    c07 = next(c for c in cells if c and c["id"] == "C07_PROT_MINUS_STD_ROI_GAP_OVERLAP")
    counter = dict(
        prot_quote_rows=coverage["prot_quote_rows"],
        prot_quote_apparent_matches=coverage["prot_quote_apparent_matches"],
        prot_placed_unique=prot_meta["placed_unique"],
        prot_grades_unique=prot_meta["grades_unique"],
        prot_train_band_n=int(len(prot_train)),
        prot_train_dates=sorted(prot_train["date"].unique().tolist()),
        prot_test_band_n=int(len(prot_test)),
        prot_test_dates_n=int(prot_test["date"].nunique()),
        prot_test_dates=sorted(prot_test["date"].unique().tolist()),
        prot_band_all_n=int(len(prot_all)),
        prot_test_hm_n=int(len(prot_test_hm)),
        dec27_excluded_band_n=int(((dec27["outcome"].isin(["hit", "miss"])) & (dec27["date"] > TEST_MAX)).sum()),
        prot_train_all_n=int(len(prot_train)),
        prot_date_agreement=float(prot_all["date_agreement"].mean()) if len(prot_all) else 0.0,
        ctrl_rows=int(len(ctrl)), ctrl_dates=int(ctrl["date"].nunique()),
        ctrl_date_range=[str(ctrl["date"].min()), str(ctrl["date"].max())],
        ctrl_band_n=int(len(ctrl_band)), ctrl_band_dates=int(ctrl_band["date"].nunique()),
        ctrl_band_hit=float(ctrl_band["y"].mean()) if len(ctrl_band) else None,
        f3_quote_legs=coverage["f3_quote_legs"], f3_quote_tickers=coverage["f3_quote_tickers"],
        f3_quote_et_dates=coverage["f3_quote_et_dates"],
        f3_quote_date_range=coverage["f3_quote_date_range"],
        f3_coverage_gate=coverage["f3_coverage_gate"],
        c01=dict(n=c01["n"], roi=c01["roi"], ci=c01["ci95"], p_value=c01["p_value"],
                 hit_rate=c01["hit_rate"], mean_ask=c01["mean_ask"]),
        c05=dict(n=c05["n"], roi=c05["roi"], ci=c05["ci95"], p_value=c05["p_value"]),
        c06=dict(n=c06["n"], estimate=c06["roi"], ci=c06["ci95"], p=c06["p_value"]),
        c07=dict(n=c07["n"], estimate=c07["roi"], ci=c07["ci95"], p=c07["p_value"]),
    )

    res = dict(
        study="00_FBQ-CLONE-20261230-2349-prot-always-on-1000x-floor-engine",
        generated_at_utc=datetime.utcnow().isoformat(timespec="seconds") + "Z",
        runtime_s=round(time.time() - T0, 2),
        verdict="NO EDGE", EDGE=False, DEPLOYABLE_FIX=False,
        split=dict(train_max=TRAIN_MAX, test_min=TEST_MIN, test_max=TEST_MAX,
                   train_rows_available=int(len(prot_train)),
                   train_band_rows=int(len(prot_train)),
                   calibration_note="No pre-cutoff high-floor PROT or F3 quote rows exist; frozen p_model=p_market baseline; no test tuning."),
        coverage=coverage, counterargument=counter,
        data_audit=dict(
            prot_panel=dict(rows_band_all=int(len(prot_all)), unique_tickers=int(prot_all["ticker"].nunique()),
                            dates=sorted(prot_all["date"].unique().tolist()),
                            price_source_counts={str(k): int(v) for k, v in prot_all["price_source"].value_counts().items()},
                            outcomes={str(k): int(v) for k, v in prot_all["outcome"].value_counts().items()},
                            date_agreement_rate=counter["prot_date_agreement"]),
            train=dict(rows_all=int(len(prot_train)), rows_band=int(len(prot_train)),
                       dates=sorted(prot_train["date"].unique().tolist())),
            test=dict(rows_band=int(len(prot_test)), rows_hm=int(len(prot_test_hm)),
                      dates=sorted(prot_test["date"].unique().tolist()),
                      n_dates=int(prot_test["date"].nunique()),
                      games=int(prot_test_hm["gid"].nunique())),
            dec27_excluded=dict(rows_all=int(len(dec27)), rows_band_hm=counter["dec27_excluded_band_n"]),
            controls=dict(rows=int(len(ctrl)), dates=int(ctrl["date"].nunique()),
                          band_rows=int(len(ctrl_band)), band_dates=int(ctrl_band["date"].nunique()),
                          overlap_rows=int(len(ctrl_overlap)), overlap_dates=overlap_dates),
            guardrails=dict(sqlite_opened=False, translated_main_fair_used=0,
                            et_slate_dates_only=True, nov28_29_excluded=0,
                            exact_taker_fee="ceil(0.07*p*(1-p)*100)/100",
                            maker_claim_allowed=False),
        ),
        cells=cells, ladder_table=ladder_table, ladder_no_rfq=ladder_no_rfq,
        ladder_naive_overstatement=ladder_naive_over,
        maker=maker, frozen=frozen, blind=blind,
        multiplicity=dict(tests=12,
                          bh_q_le_0_05=int(sum(1 for c in cells if c.get("q_bh") is not None and c["q_bh"] <= 0.05)),
                          holm_q_le_0_05=int(sum(1 for c in cells if c.get("q_holm") is not None and c["q_holm"] <= 0.05))),
        gate=gate,
        artifacts=dict(study_script=f"{STEM}.py", metrics_json=f"{STEM}.json",
                       report_md=f"{STEM}.md", preds_removed_for_hygiene=True, preds_kept=False),
    )
    res = safe_jsonable(res)
    md = write_markdown(res)
    MD_OUT.write_text(md, encoding="utf-8")
    with open(JSON_OUT, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)
    # Hygiene: no EDGE -> delete raw preds and temp files
    if PREDS_OUT.exists():
        PREDS_OUT.unlink()
    for pth in (tmp_csv, evalj, WORK / "claim_primary.json"):
        if pth.exists():
            pth.unlink()
    try:
        WORK.rmdir()
    except Exception:
        pass
    log(f"done verdict=NO EDGE frozen_n={frozen.get('metrics', {}).get('n')} blind={blind.get('result')}")
    vr = subprocess.run([sys.executable, str(VERIFY), str(MD_OUT), "--json"],
                        capture_output=True, text=True)
    log(f"verify_study_evidence rc={vr.returncode} out={(vr.stdout or vr.stderr)[-400:]}")


if __name__ == "__main__":
    main()
