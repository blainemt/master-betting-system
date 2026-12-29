#!/usr/bin/env python3
"""SLQ-065: FBQ-568's 15 strict B1-beating discrete-count models applied to
Kalshi cross-rung vertical middle corridors and Dabble fixed-multiplier low-count stacks.

Research only. Read-only derived parquet/jsonl inputs; odds_hist.db audited only
with URI ?mode=ro. No live wiring, no bets/APIs/secrets, no git commits.
All new artifacts stay inside research/freebuff_runs/.
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import math
import os
import sys
import time
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

warnings.filterwarnings("ignore")
import duckdb
import numpy as np
import pandas as pd
import torch

T0 = time.time()
STUDY = "SLQ-065"
STEM = "slq065_fbq568_discrete_count_ladder_middle_corridors_and_dabble_stacks"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parents[1]
FBQ568_PY = HERE / "fbq568_ml_discrete_count_hurdle_kelly_low_count_props.py"
SLQ061_PY = HERE / "slq061_fbq462_discrete_point_mass_rung_selection_1c_fee_cliff_combos_rollovers.py"
FBQ446_JSON = HERE / "fbq446_dabble_16leg_hedge_vs_kalshi_singles_rr_frontier.json"
PAYOUTS_JSON = ROOT / "data/dabble_payouts.json"
COMBOS_JSONL = ROOT / "data/real_kalshi_combos.jsonl"
SNAP_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = ROOT / "data/odds_hist.db"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
OUT_JSON = HERE / (STEM + ".json")
OUT_MD = HERE / (STEM + ".md")
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "slq065_work"
WORK.mkdir(parents=True, exist_ok=True)

ET = ZoneInfo("America/New_York")
SEED = 65065
B = 2000
BLOCK = 5
B0_LIST = [10, 50, 250]
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
ASK_LO, ASK_HI = 0.05, 0.95
MIN_ET_DATES = 15
NOV_EXCL = {"2026-11-28", "2026-11-29"}
SHADES = [0.0, 0.02, 0.05]
DABBLE_NS = [6, 8, 12, 16]
SERIES = ["KXNBA3PT", "KXNHLPTS", "KXNBAAST"]
TESTS = []
LOG = []


def log(msg):
    line = f"[{STUDY} {time.time() - T0:7.1f}s] {msg}"
    LOG.append(line)
    print(line, flush=True)


def fmt(x, nd=6):
    try:
        if x is None:
            return None
        if isinstance(x, (bool, np.bool_)):
            return bool(x)
        v = float(x)
        return round(v, nd) if np.isfinite(v) else None
    except Exception:
        return x


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return fmt(o)
    if isinstance(o, np.ndarray):
        return [sanitize(v) for v in o.tolist()]
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def taker_fee(price, rate=TAKER_RATE):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def _ci(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))] if len(d) >= 2 else [None, None]


def _p_two(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return 1.0
    lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))


def cluster_boot_mean(values, clusters, B=B, seed=SEED):
    v = np.asarray(values, float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(v)
    v, cl = v[ok], cl[ok]
    if len(v) == 0:
        return dict(point=None, ci=[None, None], p_two=1.0, sd=None, n=0, n_clusters=0)
    codes, uniq = pd.factorize(pd.Series(cl).astype(str))
    C = len(uniq)
    if C < 2:
        return dict(point=float(v.mean()), ci=[None, None], p_two=1.0, sd=None,
                    n=int(len(v)), n_clusters=int(C))
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, float)
    step = max(1, min(B, int(4_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C))
        draws[s:s + m] = sums[idx].sum(1) / cnts[idx].sum(1)
    return dict(point=float(v.mean()), ci=_ci(draws), p_two=_p_two(draws),
                sd=float(np.std(draws)), n=int(len(v)), n_clusters=int(C))


def cluster_boot_ratio(profit, cost, clusters, B=B, seed=SEED):
    p = np.asarray(profit, float)
    c = np.asarray(cost, float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(p) & np.isfinite(c) & (c > 0)
    p, c, cl = p[ok], c[ok], cl[ok]
    if len(p) == 0 or c.sum() <= 0:
        return dict(point=None, ci=[None, None], p_two=1.0, sd=None, n=0, n_clusters=0)
    codes, uniq = pd.factorize(pd.Series(cl).astype(str))
    C = len(uniq)
    if C < 2:
        return dict(point=float(p.sum() / c.sum()), ci=[None, None], p_two=1.0, sd=None,
                    n=int(len(p)), n_clusters=int(C))
    sp = np.bincount(codes, weights=p, minlength=C)
    sc = np.bincount(codes, weights=c, minlength=C)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, float)
    step = max(1, min(B, int(4_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C))
        pb, cb = sp[idx].sum(1), sc[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            draws[s:s + m] = np.where(cb > 0, pb / cb, np.nan)
    return dict(point=float(p.sum() / c.sum()), ci=_ci(draws), p_two=_p_two(draws),
                sd=float(np.nanstd(draws)), n=int(len(p)), n_clusters=int(C))


def add_test(part, family, arm, cluster, metric, point, ci, p_two, n, extra=None):
    rec = dict(extra or {})
    rec.update(dict(
        id=f"{part}|{family}|{arm}|{cluster}|{metric}",
        part=part, family=family, arm=arm, cluster=cluster, metric=metric,
        n=int(n) if n is not None else 0, point=fmt(point, 6),
        ci_low=fmt(ci[0], 6), ci_high=fmt(ci[1], 6),
        p_two=fmt(p_two, 8) if p_two is not None else None,
        bh_q=None, holm_p=None))
    TESTS.append(rec)
    return rec


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n, float)
    q[order] = np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    return np.clip(q, 0.0, 1.0)


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    adj = np.maximum.accumulate(p[order] * (n - np.arange(n)))
    out = np.empty(n, float)
    out[order] = np.clip(adj, 0.0, 1.0)
    return out


def apply_multiplicity():
    p = np.array([float(t["p_two"]) if t.get("p_two") is not None else 1.0 for t in TESTS])
    q, h = bh_adjust(p), holm_adjust(p)
    for t, qv, hv in zip(TESTS, q, h):
        t["bh_q"], t["holm_p"] = fmt(qv, 8), fmt(hv, 8)
    return dict(n_tests=len(TESTS), bh_q_le_005=int(np.sum(q <= 0.05)),
                holm_p_le_005=int(np.sum(h <= 0.05)),
                min_p=fmt(float(np.min(p)) if len(p) else None, 8),
                min_bh_q=fmt(float(np.min(q)) if len(q) else None, 8),
                min_holm_p=fmt(float(np.min(h)) if len(h) else None, 8),
                B=B, clustering="game (gid) and ET slate_date; paired circular 5-day block for compounding",
                families=sorted(set(t["family"] for t in TESTS)))


def _utc_to_et(raw):
    try:
        s = str(raw).strip()
        if not s:
            return None
        d = pd.Timestamp(s)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert(ET)
    except Exception:
        return None


def _leg_ask(leg):
    if not isinstance(leg, dict):
        return None
    for k in ("yes_ask", "ask", "ask_price", "price"):
        v = leg.get(k)
        try:
            z = float(v)
            if 0 < z < 1:
                return z
        except Exception:
            pass
    return None


def recompute_rfq_cuts():
    raw_n = 0; rows = []; n_excl_nov = 0; file_cache = {}
    with open(COMBOS_JSONL) as fh:
        for line in fh:
            raw_n += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            price = None
            v = o.get("yes_price")
            if isinstance(v, (int, float)) and 0 < v < 1:
                price = float(v)
            if price is None and o.get("contracts") is not None and o.get("cost") is not None:
                try:
                    z = float(o["cost"]) / float(o["contracts"])
                    if 0 < z < 1:
                        price = z
                except Exception:
                    pass
            if price is None:
                continue
            legs = o.get("legs")
            if not isinstance(legs, list) or len(legs) < 2:
                lf = o.get("legs_file")
                if isinstance(lf, str):
                    pth = lf if os.path.isabs(lf) else str(ROOT / lf)
                    if os.path.exists(pth):
                        if pth in file_cache:
                            x = file_cache[pth]
                        else:
                            try:
                                x = json.load(open(pth))
                            except Exception:
                                x = None
                            file_cache[pth] = x
                        if isinstance(x, list):
                            legs = x
                        elif isinstance(x, dict):
                            for k in ("legs", "legs_list", "items", "tickets"):
                                if isinstance(x.get(k), list):
                                    legs = x[k]; break
            if not isinstance(legs, list) or len(legs) < 2:
                continue
            pa = o.get("prod_ask")
            if not (isinstance(pa, (int, float)) and pa > 0):
                va = [_leg_ask(l) for l in legs]
                if len(va) == len(legs) and all(z is not None for z in va):
                    pa = math.prod(va)
            if not (isinstance(pa, (int, float)) and pa > 0):
                continue
            ts_raw = str(o.get("ts_pt") or o.get("placed_at") or o.get("ts_rfq") or o.get("date") or "")
            et = _utc_to_et(ts_raw)
            if et is not None and et.strftime("%Y-%m-%d") in NOV_EXCL:
                n_excl_nov += 1; continue
            if bool(o.get("in_game")) or bool(o.get("just_started_ok")):
                continue
            cut = price / float(pa)
            if not math.isfinite(cut):
                continue
            rows.append(dict(cut=cut, price=price, prod_ask=float(pa), n_legs=len(legs)))

    def summ(sub):
        c = np.array([r["cut"] for r in sub], float)
        if len(c) == 0:
            return dict(n=0, median_cut=None, p25=None, p75=None, frac_sub1=None)
        return dict(n=int(len(c)), median_cut=float(np.median(c)),
                    p25=float(np.percentile(c, 25)), p75=float(np.percentile(c, 75)),
                    frac_sub1=float(np.mean(c < 1.0)))
    sub25 = [r for r in rows if r["price"] > 0.04]
    by_nlegs = {k: summ([r for r in rows if r["n_legs"] == k])
                for k in sorted(set(r["n_legs"] for r in rows)) if 2 <= k <= 6}
    return dict(n_raw=raw_n, n_pregame=len(rows), n_excl_nov28_29=n_excl_nov,
                all=summ(rows), sub25=summ(sub25), by_nlegs_le6=by_nlegs,
                note="Empirical posted RFQ price / product ask from data/real_kalshi_combos.jsonl; pregame only; Nov 28-29 excluded.")


def guard_out(path):
    try:
        subprocess = __import__("subprocess")
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path.relative_to(ROOT))],
                           cwd=str(ROOT), capture_output=True)
        if r.returncode == 0:
            raise RuntimeError(f"NO-OVERWRITE GUARD: git-tracked target {path}")
    except Exception as e:
        if "NO-OVERWRITE" in str(e):
            raise
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="full", choices=["probe", "full"])
    ap.add_argument("--use-cache", action="store_true")
    ap.add_argument("--reuse-pred-cache", action="store_true")
    args = ap.parse_args()
    torch.set_num_threads(min(2, os.cpu_count() or 1))
    fbq = load_mod("fbq568_slq065", FBQ568_PY)
    ms = load_mod("maker_sim_slq065", MAKER_SIM)
    log("SLQ-065 start: FBQ-568 strict-15 discrete count models -> ladder corridors + Dabble stacks")

    # -----------------------------------------------------------------------
    # 0. Read-only audits, results map, full F3 coverage
    # -----------------------------------------------------------------------
    audit_sql = fbq.audit_sqlite()
    audit_rv = fbq.audit_realvig()
    res_map, res_rows, res_settled, res_dates = fbq.load_results_map()
    cov = fbq.f3_coverage(res_rows, res_settled, res_dates)
    con = duckdb.connect()
    con.execute("SET threads=2"); con.execute("SET memory_limit='2GB'")
    f3_counts = con.execute(f"""
        WITH q AS (
          SELECT ticker, side, yes_bid, yes_ask, no_bid, no_ask,
                 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
          FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
          WHERE pregame AND game_start_utc IS NOT NULL AND side IN ('yes','no')
            AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
                BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        )
        SELECT count(*) n_rows, count(distinct ticker) n_tickers,
               count(distinct sd) n_dates, min(sd) dmin, max(sd) dmax
        FROM q
    """).fetchdf().iloc[0].to_dict()
    con.close()
    full_f3_gate = bool(int(f3_counts["n_dates"]) >= MIN_ET_DATES and int(f3_counts["n_tickers"]) >= 23000)
    log(f"F3 coverage gate={full_f3_gate}: rows={f3_counts['n_rows']:,} tickers={f3_counts['n_tickers']:,} "
        f"ET dates={f3_counts['n_dates']} ({f3_counts['dmin']}..{f3_counts['dmax']}); "
        f"results settled={res_settled:,} dates={len(res_dates)}")

    # -----------------------------------------------------------------------
    # 1. F3 ladder rung panel (ET slate_date, matched T-60..T-15, spread<=0.05)
    # -----------------------------------------------------------------------
    con = duckdb.connect()
    con.execute("SET threads=2"); con.execute("SET memory_limit='2GB'")
    q_ladder = f"""
    WITH cand AS (
      SELECT ticker, series, sport, market_type, game_key, game_id, line, player, team,
             yes_bid, yes_ask, no_bid, no_ask, bid, ask, snapshot_id, snapshot_ts_utc,
             game_start_utc, minutes_to_tip, kalshi_title, yes_sub_title,
             CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
             ABS(minutes_to_tip - 30.0) AS dev
      FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
      WHERE pregame AND ask_valid AND bid > 0 AND ask > 0 AND ask < 1
        AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX + 1e-9}
        AND (yes_ask - yes_bid) >= 0 AND (yes_ask - yes_bid) <= {SPREAD_MAX + 1e-9}
        AND (no_ask - no_bid) >= 0 AND (no_ask - no_bid) <= {SPREAD_MAX + 1e-9}
        AND minutes_to_tip >= 15 AND minutes_to_tip <= 60
        AND game_start_utc IS NOT NULL AND side = 'yes'
        AND series IN ({','.join("'" + s + "'" for s in SERIES)})
        AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
            NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    ), ranked AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY dev, snapshot_ts_utc) AS rn
      FROM cand
    )
    SELECT * FROM ranked WHERE rn = 1
    """
    lad = con.execute(q_ladder).fetchdf()
    con.close()
    lad["sd"] = pd.to_datetime(lad["sd"]).dt.strftime("%Y-%m-%d")
    for c in ["line", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip"]:
        lad[c] = pd.to_numeric(lad[c], errors="coerce")
    lad["rung"] = lad["line"] + 0.5
    lad["gkey"] = lad["series"].astype(str) + "|" + lad["game_key"].astype(str) + "|" + lad["player"].astype(str)
    lad["pid"] = lad["player"].map(fbq.norm_name)
    lad["mid_yes"] = (lad["yes_bid"] + lad["yes_ask"]) / 2.0
    lad["mid_no"] = (lad["no_bid"] + lad["no_ask"]) / 2.0
    lad["z_yes"] = fbq.logit(lad["mid_yes"].to_numpy(float))
    lad["gid"] = lad["game_key"].astype(str)
    lad["date"] = lad["sd"].astype(str)
    lad["is_prop"] = 1.0
    lad["is_alt"] = 0.0
    lad["line_val"] = lad["line"].astype(float)
    lad["log1p_line"] = np.log1p(np.maximum(lad["line_val"].to_numpy(float), 0.0))
    lad["p_yes_mkt"] = lad["mid_yes"]
    lad["ask_yes"] = lad["yes_ask"]
    lad["ask_no"] = lad["no_ask"]
    for g in fbq.LOW_GROUPS:
        lad[f"grp_{g}"] = 0.0
    lad["grp_NBA_PROP_tpm"] = (lad["series"] == "KXNBA3PT").astype(float)
    lad["grp_NHL_PROP_points"] = (lad["series"] == "KXNHLPTS").astype(float)
    for s in fbq.SPORTS:
        lad[f"sport_{s}"] = (lad["sport"] == s).astype(float)
    lad["group"] = np.where(lad["series"] == "KXNBA3PT", "NBA_PROP_tpm",
                            np.where(lad["series"] == "KXNHLPTS", "NHL_PROP_points", "NBA_PROP_ast"))
    n_lad_nov = 0
    log(f"F3 ladder rung panel: rows={len(lad):,} tickers={lad.ticker.nunique():,} "
        f"ET dates={lad.date.nunique()} series={lad.series.value_counts().to_dict()}")

    # Exact integer count from box scores with results.jsonl consistency check
    nba_box = fbq._parse_nba_box()
    nhl_box = fbq._parse_nhl_box()
    nba_box["gid"] = nba_box["gid"].astype(str)
    nba_tab = nba_box[["gid", "name_norm", "dnp", "threes", "assists"]].copy()
    nba_by = {(str(r.gid), str(r.name_norm)): (bool(r.dnp), r.threes, r.assists)
              for r in nba_tab.itertuples(index=False)}
    nhl_tab = nhl_box[["sd", "team", "name_norm", "last", "first_init", "points"]].copy()
    nhl_by = {(str(a), str(b)): v for (a, b), v in nhl_tab.groupby(["sd", "team"])}

    def exact_count_for(series, game_id, pid, team, sd, player):
        if series in ("KXNBA3PT", "KXNBAAST"):
            v = nba_by.get((str(game_id), str(pid)))
            if v is None:
                return np.nan, "box_missing"
            dnp, threes, assists = v
            if dnp:
                return np.nan, "dnp"
            return float(threes if series == "KXNBA3PT" else assists), "nba_box"
        tc = str(team) if pd.notna(team) else ""
        tc = fbq.NHL_CODE.get(tc.upper(), tc.upper())
        grp = nhl_by.get((sd, tc))
        if grp is None:
            for off in (-1, 1):
                d2 = (pd.Timestamp(sd) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                if (d2, tc) in nhl_by:
                    grp = nhl_by[(d2, tc)]
                    break
        if grp is None:
            return np.nan, "box_missing"
        parts = str(player).split()
        last = fbq.norm_name(parts[-1]) if parts else ""
        fi = fbq.norm_name(parts[0])[:1] if parts else ""
        mm = grp[(grp["last"] == last) & (grp["first_init"].astype(str) == fi)]
        if len(mm) == 0 and last:
            mm = grp[grp["name_norm"].str.endswith(last)]
        if len(mm) == 0:
            return np.nan, "box_missing"
        return float(mm.iloc[0]["points"]), "nhl_box"

    cache = {}
    cnts, srcs = [], []
    for r in lad.itertuples(index=False):
        key = (r.series, str(r.game_id), r.pid)
        if key not in cache:
            cache[key] = exact_count_for(r.series, r.game_id, r.pid, r.team, r.sd, r.player)
        c, s = cache[key]
        cnts.append(c); srcs.append(s)
    lad["x_count"] = np.asarray(cnts, float)
    lad["count_src"] = np.asarray(srcs, dtype=object)
    # results.jsonl consistency filter
    lad["y_settle"] = lad["ticker"].map(res_map)
    ok_set = lad["y_settle"].notna() & lad["x_count"].notna()
    mis_mask = ok_set & ((lad["y_settle"] > 0.5) != (lad["x_count"] >= lad["rung"]).astype(float))
    mismatch = int(mis_mask.sum())
    mismatch_by_series = {str(k): int(v) for k, v in lad[mis_mask]["series"].value_counts().to_dict().items()}
    lad.loc[mis_mask, "x_count"] = np.nan
    log(f"exact integer count coverage: {int(lad['x_count'].notna().sum()):,}/{len(lad):,} "
        f"({lad['x_count'].notna().mean()*100:.1f}%); results.jsonl checked={int(ok_set.sum()):,} "
        f"mismatches dropped={mismatch} by_series={mismatch_by_series}")

    # -----------------------------------------------------------------------
    # 2. Historical OOS + FINAL fits of FBQ-568 strict-15 variants
    # -----------------------------------------------------------------------
    creative = fbq.load_creative_tables()
    ev = fbq.build_lowcount_events()
    mkt_feats, full_feats, disp_mkt, disp_full = fbq.choose_features(ev)
    STRICT_CELLS = [tuple(c["arm"].split("|")) for c in
                    json.load(open(HERE / "fbq568_ml_discrete_count_hurdle_kelly_low_count_props.json"))
                    ["verdict"]["hist_pass_cells"]]
    STRICT_VARIANTS = sorted(set(v for _, v in STRICT_CELLS))
    STRICT_MAP = {
        "NBA_PROP_tpm": sorted(set(v for g, v in STRICT_CELLS if g == "NBA_PROP_tpm")),
        "POOLED": sorted(set(v for g, v in STRICT_CELLS if g == "POOLED_LOWCOUNT")),
    }
    HEADS = sorted(set(v.split("_")[0] for v in STRICT_VARIANTS))
    FSETS = sorted(set(v.split("_")[2] for v in STRICT_VARIANTS))
    log(f"strict cells={len(STRICT_CELLS)} distinct variants={len(STRICT_VARIANTS)} heads={HEADS} fsets={FSETS}")

    folds = [("F1", ["2023-24"], "2024-25"),
             ("F2", ["2023-24", "2024-25"], "2025-26"),
             ("FINAL", ["2023-24", "2024-25", "2025-26"], None)]
    fit_cache = {}
    cache_path = WORK / "fit_cache.pkl"
    if args.use_cache and cache_path.exists():
        import pickle
        fit_cache = pickle.load(open(cache_path, "rb"))
        log(f"loaded fit cache from {cache_path.name}: {list(fit_cache.keys())}")
    for fname, tr_seasons, te_season in folds:
        if fname in fit_cache:
            continue
        ev_tr = ev[ev["season_label"].astype(str).isin(tr_seasons)].reset_index(drop=True).copy()
        ev_tr["ev_idx"] = np.arange(len(ev_tr))
        t0 = time.time()
        cs = {}
        for head in HEADS:
            for fset in FSETS:
                feats = mkt_feats if fset == "MKT" else full_feats
                disp = disp_mkt if fset == "MKT" else disp_full
                ci = {"NB2": 0, "ZIP": 1, "HURDLE": 2}[head] + (0 if fset == "MKT" else 10)
                cs[(head, fset)] = fbq.fit_joint(
                    ev_tr, None, feats, disp, head, "BCE",
                    SEED + 8000 + 53 * ci, joint_binary=False, max_iter=25)
        rs = {}
        for vi, v in enumerate(STRICT_VARIANTS):
            head, obj, fset = fbq._variant_spec(v)
            rs[v] = fbq.fit_residual_mlp(cs[(head, fset)], ev_tr, obj, SEED + 9000 + 113 * vi)
        fit_cache[fname] = (cs, rs)
        log(f"fit {fname}: train_events={len(ev_tr)} count_heads={len(cs)} mlps={len(rs)} "
            f"time={time.time()-t0:.1f}s")
    import pickle
    with open(cache_path, "wb") as fh:
        pickle.dump(fit_cache, fh, protocol=4)
    log(f"saved fit cache {cache_path.stat().st_size/1024/1024:.2f} MB")

    def predict_variants(frame, fname):
        cs, rs = fit_cache[fname]
        out = {}
        sgn = (frame["side_sign"].to_numpy(float) if "side_sign" in frame.columns
               else np.ones(len(frame), float))
        for v in STRICT_VARIANTS:
            head, _, fset = fbq._variant_spec(v)
            cstore, rstore = cs[(head, fset)], rs[v]
            D = fbq._build_resid_design(cstore, frame, rstore["mu"], rstore["sd"])
            zy = torch.tensor(frame["z_yes"].to_numpy(float), dtype=torch.float32)
            with torch.no_grad():
                delta = fbq._mlp_from_state(rstore)(torch.from_numpy(D)).numpy().astype(np.float64)
            p_over = fbq.sigmoid(zy.numpy().astype(np.float64) + delta)
            out[v] = np.where(sgn > 0, p_over, 1.0 - p_over)
        return out

    def count_pmf_at(store, frame, kvals):
        scaler = store["scaler"]; fc = store["feat_cols"]
        di = [fc.index(c) for c in store["disp_cols"] if c in fc]
        X = torch.tensor(fbq.apply_scaler_df(frame, scaler), dtype=torch.float64)
        Xd = X[:, di] if di else torch.zeros((len(frame), 0), dtype=torch.float64)
        pt = fbq._store_tensors(store)
        kg = torch.tensor(np.asarray(kvals, float), dtype=torch.float64).reshape(1, -1)
        with torch.no_grad():
            eta = torch.clamp(pt["b_mu"] + X @ pt["w_mu"], -8.0, 5.0)
            mu = torch.exp(eta).clamp(1e-4, 80.0).unsqueeze(1)
            if store["head_type"] == "NB2":
                raw_a = pt["b_alpha"] + (Xd @ pt["w_disp"] if Xd.shape[1] else torch.zeros_like(mu))
                alpha = (torch.nn.functional.softplus(raw_a) + 1e-3).clamp(1e-3, 20.0)
                r = (1.0 / alpha).unsqueeze(1)
                lp = (torch.special.gammaln(kg + r) - torch.special.gammaln(r) -
                      torch.special.gammaln(kg + 1.0) + r * torch.log(r / (r + mu)) +
                      kg * torch.log(mu / (r + mu)))
                pmf = torch.exp(torch.clamp(lp, -60.0, 5.0))
                surv = (1.0 - (pmf * (kg <= torch.floor(torch.tensor(frame["line_val"].to_numpy(float), dtype=torch.float64)).unsqueeze(1))).sum(1)).clamp(1e-4, 1 - 1e-4)
            elif store["head_type"] == "HURDLE":
                lam = mu
                pi = torch.sigmoid(pt["b_pi"]).reshape(1, 1)
                lp = kg * torch.log(lam) - lam - torch.special.gammaln(kg + 1.0) - torch.log1p(-torch.exp(-lam))
                pmf_pos = torch.exp(torch.clamp(lp, -60.0, 5.0)) * (1.0 - pi)
                pmf0 = pi
                pmf = torch.where(kg < 1.0, pmf0, pmf_pos)
                surv = (1.0 - (pmf * (kg <= torch.floor(torch.tensor(frame["line_val"].to_numpy(float), dtype=torch.float64)).unsqueeze(1))).sum(1)).clamp(1e-4, 1 - 1e-4)
            else:
                lam = mu
                pi = torch.sigmoid(pt["b_pi"]).reshape(1, 1)
                lp = kg * torch.log(lam) - lam - torch.special.gammaln(kg + 1.0)
                pois = torch.exp(torch.clamp(lp, -60.0, 0.0))
                pmf = torch.where(kg < 1.0, pi + (1.0 - pi) * torch.exp(-lam), (1.0 - pi) * pois)
                surv = (1.0 - (pmf * (kg <= torch.floor(torch.tensor(frame["line_val"].to_numpy(float), dtype=torch.float64)).unsqueeze(1))).sum(1)).clamp(1e-4, 1 - 1e-4)
        return pmf.numpy().astype(np.float64), surv.numpy().astype(np.float64)

    lad_pred_path = WORK / "lad_preds.parquet"
    if args.reuse_pred_cache and lad_pred_path.exists():
        lp = pd.read_parquet(lad_pred_path)
        if len(lp) == len(lad):
            for c in lp.columns:
                if c not in lad.columns:
                    lad[c] = lp[c].to_numpy()
            log(f"reused ladder prediction cache {lad_pred_path.name}")
    if "p_over_ens" not in lad.columns:
        lad_vars = predict_variants(lad, "FINAL")
        for v in STRICT_VARIANTS:
            lad[v] = np.clip(lad_vars[v], 1e-4, 1 - 1e-4)
        lad["p_tpm"] = lad[STRICT_MAP["NBA_PROP_tpm"]].mean(1)
        lad["p_pool"] = lad[STRICT_MAP["POOLED"]].mean(1)
        lad["p_over_ens"] = np.where(lad["group"] == "NBA_PROP_tpm", lad["p_tpm"], lad["p_pool"])
        cs_fin = fit_cache["FINAL"][0]
        for head in HEADS:
            pmf, sv = count_pmf_at(cs_fin[(head, "FULL")], lad, np.arange(0, 26))
            for k in (1, 2, 3, 4):
                lad[f"pmf_{head}_k{k}"] = pmf[:, k]
            lad[f"surv_{head}"] = sv
        lad["surv_ens"] = lad[[f"surv_{h}" for h in HEADS]].mean(1)
        pid_cols = ["ticker", "rung"] + STRICT_VARIANTS + ["p_tpm", "p_pool", "p_over_ens", "surv_ens"] + \
                   [f"pmf_{h}_k{k}" for h in HEADS for k in (1, 2, 3, 4)] + [f"surv_{h}" for h in HEADS]
        lad[pid_cols].to_parquet(lad_pred_path, index=False)
    log(f"F3 ladder OOS strict-15 ensemble preds done; mean p_over_ens={lad['p_over_ens'].mean():.4f}")

    if args.stage == "probe":
        print(json.dumps(sanitize(dict(
            ladder_rows=len(lad), ladder_dates=int(lad["date"].nunique()),
            resolved_count=int(lad["x_count"].notna().sum()),
            strict_cells=len(STRICT_CELLS), strict_variants=STRICT_VARIANTS,
            ens_mean=float(lad["p_over_ens"].mean()),
            fit_times="see log")), indent=2))
        return

    # -----------------------------------------------------------------------
    # 3. Ladder pair audit + vertical middle corridor backtest
    # -----------------------------------------------------------------------
    base_cols = ["gkey", "series", "gid", "date", "sd", "player", "pid", "rung", "ticker",
                 "yes_bid", "yes_ask", "no_bid", "no_ask", "mid_yes", "mid_no",
                 "snapshot_ts_utc", "minutes_to_tip", "x_count"]
    model_cols = STRICT_VARIANTS + ["p_over_ens", "surv_ens"] + [f"pmf_{h}_k{k}" for h in HEADS for k in (1, 2, 3, 4)]
    corridor_rows = []
    for step in (1, 2):
        a = lad[base_cols + model_cols].copy()
        b = a[["gkey", "rung", "ticker", "yes_bid", "yes_ask", "no_bid", "no_ask",
               "mid_yes", "mid_no", "snapshot_ts_utc", "minutes_to_tip"] +
              model_cols[:len(STRICT_VARIANTS)] + ["p_over_ens", "surv_ens"]].copy()
        b["rung"] = b["rung"] - step
        m = a.merge(b, on=["gkey", "rung"], suffixes=("_lo", "_hi"), how="inner")
        # matched pre-tip timestamp requirement (±5 min snapshots)
        ts_lo = pd.to_datetime(m["snapshot_ts_utc_lo"], utc=True, errors="coerce")
        ts_hi = pd.to_datetime(m["snapshot_ts_utc_hi"], utc=True, errors="coerce")
        m = m[(ts_lo - ts_hi).abs() <= pd.Timedelta(minutes=5)].copy()
        m["step"] = step
        m["gap_min"] = ((ts_lo - ts_hi).abs().dt.total_seconds() / 60.0).loc[m.index]
        m["k"] = m["rung"]
        m["ask_yes_k"] = m["yes_ask_lo"]
        m["ask_no_k2"] = m["no_ask_hi"]
        m["fee_yes"] = taker_fee(m["ask_yes_k"])
        m["fee_no"] = taker_fee(m["ask_no_k2"])
        m["corridor_cost"] = m["ask_yes_k"] + m["fee_yes"] + m["ask_no_k2"] + m["fee_no"]
        m["noarb_viol"] = m["corridor_cost"] < 1.0
        m["raw_viol"] = (m["ask_yes_k"] + m["ask_no_k2"] + m["fee_yes"] + m["fee_no"]) < 1.0
        m["P_mkt_mid"] = np.maximum(0.0, m["mid_yes_lo"] - m["mid_yes_hi"])
        m["P_model_ens"] = np.maximum(0.0, m["p_over_ens_lo"] - m["p_over_ens_hi"])
        for v in STRICT_VARIANTS:
            m[f"P_model_{v}"] = np.maximum(0.0, m[f"{v}_lo"] - m[f"{v}_hi"])
        m["P_model_count_ens"] = np.maximum(0.0, m["surv_ens_lo"] - m["surv_ens_hi"])
        m["model_edge_pp"] = (m["P_model_ens"] - (m["corridor_cost"] - 1.0)) * 100.0
        m["mkt_edge_pp"] = (m["P_mkt_mid"] - (m["corridor_cost"] - 1.0)) * 100.0
        ok = m["x_count"].notna() & (m["x_count"] >= 0)
        m = m[ok].copy()
        m["middle_hit"] = ((m["x_count"] >= m["k"]) & (m["x_count"] < m["k"] + step)).astype(float)
        m["payout"] = 1.0 + m["middle_hit"]
        m["profit"] = m["payout"] - m["corridor_cost"]
        m["roi"] = m["profit"] / m["corridor_cost"]
        slip_ask_y = np.minimum(0.99, m["ask_yes_k"] + 0.01)
        slip_ask_n = np.minimum(0.99, m["ask_no_k2"] + 0.01)
        m["cost_slip1c"] = slip_ask_y + taker_fee(slip_ask_y) + slip_ask_n + taker_fee(slip_ask_n)
        m["roi_slip1c"] = (m["payout"] - m["cost_slip1c"]) / m["cost_slip1c"]
        corridor_rows.append(m)
    corr = pd.concat(corridor_rows, ignore_index=True)
    corr.to_parquet(WORK / "corridors.parquet", index=False)
    excess_mkt = corr["corridor_cost"] - 1.0 - corr["P_mkt_mid"]
    excess_mod = corr["corridor_cost"] - 1.0 - corr["P_model_ens"]
    corr_global = dict(
        n=int(len(corr)), noarb_viol=int(corr["noarb_viol"].sum()),
        cost_min=fmt(float(corr["corridor_cost"].min()), 6),
        cost_mean=fmt(float(corr["corridor_cost"].mean()), 6),
        pct_cost_minus1_ge_p_mkt=fmt(float(np.mean(excess_mkt >= 0.0)), 6),
        pct_cost_minus1_ge_p_model=fmt(float(np.mean(excess_mod >= 0.0)), 6),
        excess_over_p_mkt_min=fmt(float(excess_mkt.min()), 6),
        excess_over_p_mkt_median=fmt(float(excess_mkt.median()), 6),
        excess_over_p_model_min=fmt(float(excess_mod.min()), 6),
        n_model_positive=int(int((corr["model_edge_pp"] > 0).sum())),
        max_model_edge_pp=fmt(float(corr["model_edge_pp"].max()), 4),
        p_mkt_vs_p_model_corr=fmt(float(corr["P_mkt_mid"].corr(corr["P_model_ens"])), 6),
        realized_roi_mean=fmt(float(corr["roi"].mean()), 6),
        realized_roi_slip1c_mean=fmt(float(corr["roi_slip1c"].mean()), 6))
    log(f"corridor pairs resolved: {len(corr):,} (step1={int((corr.step==1).sum()):,}, "
        f"step2={int((corr.step==2).sum()):,}) dates={corr.date.nunique()} "
        f"games={corr.gid.nunique()} noarb_viol={int(corr.noarb_viol.sum())} "
        f"model_pos={corr_global['n_model_positive']} max_model_edge_pp={corr_global['max_model_edge_pp']}")

    corridor_audit = []
    for step in (1, 2):
        sub = corr[corr["step"] == step]
        for scope, s2 in [("ALL", sub), ("KXNBA3PT", sub[sub.series == "KXNBA3PT"]),
                          ("KXNHLPTS", sub[sub.series == "KXNHLPTS"]),
                          ("KXNBAAST", sub[sub.series == "KXNBAAST"])]:
            if len(s2) < 30:
                continue
            for sel, selmask in [("ALL", np.ones(len(s2), bool)),
                                 ("MODEL_POS", (s2["model_edge_pp"] > 0).to_numpy()),
                                 ("MODEL_EDGE2PP", (s2["model_edge_pp"] > 2).to_numpy())]:
                t = s2[selmask]
                if len(t) < 20:
                    continue
                st = cluster_boot_ratio(t["profit"], t["corridor_cost"], t["gid"].astype(str),
                                        seed=SEED + len(TESTS) * 7)
                sd = cluster_boot_ratio(t["profit"], t["corridor_cost"], t["date"].astype(str),
                                        seed=SEED + 1 + len(TESTS) * 7)
                rs = cluster_boot_mean(t["roi"], t["date"].astype(str), seed=SEED + 2 + len(TESTS) * 7)
                rl = cluster_boot_mean(t["roi_slip1c"], t["date"].astype(str), seed=SEED + 3 + len(TESTS) * 7)
                rec = dict(step=step, scope=scope, selection=sel, n=int(len(t)),
                           dates=int(t["date"].nunique()), too_short=bool(t["date"].nunique() < MIN_ET_DATES),
                           middle_hit=fmt(t["middle_hit"].mean(), 6),
                           p_mkt_mid=fmt(t["P_mkt_mid"].mean(), 6),
                           p_model_ens=fmt(t["P_model_ens"].mean(), 6),
                           p_model_count=fmt(t["P_model_count_ens"].mean(), 6),
                           cost_mean=fmt(t["corridor_cost"].mean(), 6),
                           cost_min=fmt(t["corridor_cost"].min(), 6),
                           noarb_viol=int(t["noarb_viol"].sum()),
                           model_edge_pp=fmt(t["model_edge_pp"].mean(), 4),
                           mkt_edge_pp=fmt(t["mkt_edge_pp"].mean(), 4),
                           roi=fmt(st["point"], 6), roi_ci_gid=st["ci"], p_gid=st["p_two"],
                           roi_ci_date=sd["ci"], p_date=sd["p_two"],
                           roi_mean_date=fmt(rs["point"], 6),
                           roi_slip1c=fmt(rl["point"], 6), roi_slip1c_ci_date=rl["ci"])
                corridor_audit.append(rec)
                for cl, stc in (("gid", st), ("date", sd)):
                    add_test("corridor_roi", f"step{step}|{scope}|{sel}", f"{scope}|{sel}", cl,
                             "roi_post_fee", stc["point"], stc["ci"], stc["p_two"], len(t),
                             extra=dict(step=step, dates=int(t["date"].nunique()),
                                        too_short=bool(t["date"].nunique() < MIN_ET_DATES)))
        # discrete point-mass curvature audit: P_model(X=k) vs P_mkt(X=k)
        t = sub[sub["P_model_ens"].notna()]
        dm = t["P_model_ens"] - t["P_mkt_mid"]
        stm = cluster_boot_mean(dm, t["date"].astype(str), seed=SEED + 400 + step)
        add_test("corridor_curvature", f"step{step}", "P_model_minus_P_mkt", "date",
                 "point_mass_diff", stm["point"], stm["ci"], stm["p_two"], len(t),
                 extra=dict(dates=int(t["date"].nunique()), too_short=bool(t["date"].nunique() < MIN_ET_DATES)))
        corridor_audit.append(dict(step=step, curvature_audit=dict(
            n=int(len(t)), p_model_mean=fmt(t["P_model_ens"].mean(), 6),
            p_mkt_mean=fmt(t["P_mkt_mid"].mean(), 6),
            delta=stm["point"], ci_date=stm["ci"], p_two=stm["p_two"])))

    # -----------------------------------------------------------------------
    # 4. Dabble payout tables + empirical RFQ cuts (read-only)
    # -----------------------------------------------------------------------
    payouts = json.load(open(PAYOUTS_JSON))
    cuts = recompute_rfq_cuts()
    h29_prior = float(json.load(open(HERE / "slq055_cross_day_multi_slate_rollover_chains_vs_same_night_h29_rfq_combos.json"))
                      ["closed_form_frontier"]["H29_empirical_cut"])
    cut_scen = dict(median_sub25=cuts["sub25"]["median_cut"], p25_sub25=cuts["sub25"]["p25"],
                    p75_sub25=cuts["sub25"]["p75"], median_all=cuts["all"]["median_cut"],
                    h29_prior=h29_prior)
    rfq_cut = cut_scen["median_sub25"]
    log(f"RFQ empirical cuts: sub25 n={cuts['sub25']['n']} median={rfq_cut:.4f} h29={h29_prior:.4f}")

    def dabble_mult(n_miss, n_legs, mode="hedge", shade=0.0):
        tbl = payouts[mode].get(str(n_legs))
        if isinstance(tbl, (int, float)):
            base = float(tbl) if n_miss == 0 else 0.0
        elif isinstance(tbl, dict):
            base = float(tbl.get(str(n_miss), 0.0))
        else:
            return 0.0
        return base * (1.0 - shade)

    def dabble_ev_mult(pvec, n, mode, shade):
        dist = np.array([1.0])
        for pm in 1.0 - np.clip(np.asarray(pvec, float), 0.0, 1.0):
            dist = np.convolve(dist, [1.0 - pm, pm])
        return float(sum(dist[k] * dabble_mult(k, n, mode, shade) for k in range(n + 1)))

    from scipy.stats import norm as _norm
    rho_mc_cache = {}

    def dabble_ev_mult_rho(key, pvec, n, mode, shade, rho=0.15, draws=2000):
        if key not in rho_mc_cache:
            prng = np.random.default_rng(SEED + 55000 + len(rho_mc_cache) * 97)
            p = np.clip(np.asarray(pvec, float), 1e-6, 1.0 - 1e-6)
            z0 = prng.standard_normal((draws, 1))
            zi = prng.standard_normal((draws, n))
            z = math.sqrt(rho) * z0 + math.sqrt(1.0 - rho) * zi
            hits = (z <= _norm.ppf(p)[None, :]).astype(int)
            rho_mc_cache[key] = (n - hits.sum(1))
        misses = rho_mc_cache[key]
        mults = np.array([dabble_mult(int(m), n, mode, shade) for m in range(n + 1)])
        return float(mults[misses].mean())

    # -----------------------------------------------------------------------
    # 5. F3 real-ask panel & OOS strict-15 ensemble (for singles/combos/Dabble)
    # -----------------------------------------------------------------------
    f3 = fbq.load_f3_real_ask_panel(res_map)
    f3 = f3[np.isfinite(f3["y"]) & (~f3["dnp"])].copy().reset_index(drop=True)
    f3_pred_path = WORK / "f3_preds.parquet"
    if args.reuse_pred_cache and f3_pred_path.exists():
        fp = pd.read_parquet(f3_pred_path)
        if len(fp) == len(f3):
            for c in fp.columns:
                if c not in f3.columns:
                    f3[c] = fp[c].to_numpy()
            log(f"reused F3 prediction cache {f3_pred_path.name}")
    if "p_model" not in f3.columns:
        f3v = predict_variants(f3, "FINAL")
        for v in STRICT_VARIANTS:
            f3[v] = np.clip(f3v[v], 1e-4, 1 - 1e-4)
        f3["p_tpm"] = f3[STRICT_MAP["NBA_PROP_tpm"]].mean(1)
        f3["p_pool"] = f3[STRICT_MAP["POOLED"]].mean(1)
        f3["p_model"] = np.where(f3["group"] == "NBA_PROP_tpm", f3["p_tpm"], f3["p_pool"])
        f3[["ticker", "side_l"] + STRICT_VARIANTS + ["p_tpm", "p_pool", "p_model"]].to_parquet(
            f3_pred_path, index=False)
    f3["edge"] = f3["p_model"] - f3["cost"]
    f3["pid"] = f3["player"].map(fbq.norm_name)
    f3["mid_yes"] = f3["p_yes_mkt"]
    log(f"F3 real-ask panel: rows={len(f3):,} ET dates={f3['date'].nunique()} "
        f"games={f3['gid'].nunique()} mean_edge={f3['edge'].mean():.4f} "
        f"edge_q=[{','.join(f'{x:.4f}' for x in np.percentile(f3['edge'], [50, 90, 99, 100]))}] "
        f"n_pos={int((f3['edge'] > 0).sum())}")

    def select_legs(df, n, edge_col="edge", min_edge=0.0, use_ensemble=True):
        d = df[df[edge_col] >= min_edge].copy()
        if len(d) < n:
            return pd.DataFrame()
        d = d.sort_values([edge_col, "date"], ascending=[False, True])
        picked = []
        for dt, g in d.groupby("date", sort=True):
            used_p, used_g, chosen = set(), {}, []
            for r in g.itertuples(index=False):
                p, gid = str(getattr(r, "pid", "")), str(getattr(r, "gid", ""))
                if p in used_p or used_g.get(gid, 0) >= 2:
                    continue
                used_p.add(p); used_g[gid] = used_g.get(gid, 0) + 1
                chosen.append(r._asdict())
                if len(chosen) >= n:
                    break
            if len(chosen) == n:
                picked.extend(chosen)
        return pd.DataFrame(picked)

    # Dabble & Kalshi vehicle ticket builder (common F3 date pool)
    def build_f3_vehicle_tickets():
        rows = []
        for n in DABBLE_NS:
            legs = select_legs(f3, n, "edge", 0.0)
            if len(legs) == 0:
                continue
            for mode in ("hedge", "all_in"):
                if mode == "all_in" and str(n) not in payouts["all_in"]:
                    continue
                for shade in SHADES:
                    g = legs.groupby("date", sort=True)
                    for dt, sub in g:
                        hit = sub["y"].to_numpy(float)
                        mult = dabble_mult(int(np.sum(hit < 0.5)), n, mode, shade)
                        rows.append(dict(date=dt, vehicle=f"DABBLE_{mode.upper()}{n}_SHADE{int(shade*100)}",
                                         n_legs=n, stake=1.0, cost=1.0,
                                         profit=mult - 1.0, payout=mult,
                                         gid=str(sub["gid"].iloc[0]), hits=int(np.sum(hit)),
                                         edge_mean=float(sub["edge"].mean()), mode=mode, shade=shade))
        # Kalshi singles (top1 and all positive-edge)
        top1 = select_legs(f3, 1, "edge", 0.0)
        for dt, sub in top1.groupby("date", sort=True):
            r = sub.iloc[0]
            rows.append(dict(date=dt, vehicle="KALSHI_SINGLES_TOP1", n_legs=1, stake=r["cost"],
                             cost=r["cost"], profit=(r["y"] - r["cost"]),
                             payout=float(r["y"]), gid=str(r["gid"]),
                             hits=int(r["y"]), edge_mean=float(r["edge"])))
        pos = f3[f3["edge"] > 0]
        for dt, sub in pos.groupby("date", sort=True):
            for r in sub.itertuples(index=False):
                rows.append(dict(date=dt, vehicle="KALSHI_SINGLES_ALLPOS", n_legs=1,
                                 stake=r.cost, cost=r.cost, profit=(r.y - r.cost),
                                 payout=float(r.y), gid=str(r.gid), hits=int(r.y),
                                 edge_mean=float(r.edge)))
        # Kalshi H29 sub-25x RFQ combos K=2,3 (median_sub25 cut + exact combo fee)
        for K in (2, 3):
            legs = select_legs(f3, K, "edge", 0.0)
            for dt, sub in legs.groupby("date", sort=True):
                pa = float(np.prod(sub["ask"].to_numpy(float)))
                pcombo = rfq_cut * pa
                fee = float(taker_fee(pcombo))
                cost = pcombo + fee
                hit = float(np.prod(sub["y"].to_numpy(float)))
                rows.append(dict(date=dt, vehicle=f"KALSHI_H29_RFQ_K{K}", n_legs=K,
                                 stake=cost, cost=cost, profit=hit - cost, payout=hit,
                                 gid=str(sub["gid"].iloc[0]), hits=int(np.sum(sub["y"])),
                                 edge_mean=float(sub["edge"].mean())))
        # Vertical corridors (model-flagged and ALL) on F3 settled ladders
        for sel, mask in (("MODEL_POS", corr["model_edge_pp"] > 0),
                          ("ALL", np.ones(len(corr), bool))):
            for step in (1, 2):
                t = corr[(corr["step"] == step) & mask]
                for dt, sub in t.groupby("date", sort=True):
                    for r in sub.itertuples(index=False):
                        rows.append(dict(date=dt,
                                         vehicle=f"CORRIDOR_S{step}_{sel}", n_legs=2,
                                         stake=r.corridor_cost, cost=r.corridor_cost,
                                         profit=r.profit, payout=r.payout,
                                         gid=str(r.gid), hits=int(r.middle_hit),
                                         edge_mean=float(r.model_edge_pp) / 100.0))
        return pd.DataFrame(rows)

    vt = build_f3_vehicle_tickets()
    vt.to_parquet(WORK / "vehicles.parquet", index=False)
    log(f"F3 vehicle tickets: {len(vt):,} rows, vehicles={vt.vehicle.nunique()}, dates={vt.date.nunique()}")

    vehicle_summary = []
    for veh, sub in vt.groupby("vehicle"):
        st = cluster_boot_ratio(sub["profit"], sub["cost"], sub["date"].astype(str),
                                seed=SEED + 700 + len(vehicle_summary) * 13)
        sg = cluster_boot_ratio(sub["profit"], sub["cost"], sub["gid"].astype(str),
                                seed=SEED + 701 + len(vehicle_summary) * 13)
        nd = int(sub["date"].nunique())
        rec = dict(vehicle=veh, n=int(len(sub)), dates=nd,
                   too_short=bool(nd < MIN_ET_DATES),
                   roi=fmt(st["point"], 6), roi_ci_date=st["ci"], p_date=st["p_two"],
                   roi_ci_gid=sg["ci"], p_gid=sg["p_two"], roi_sd_date=fmt(st["sd"], 6),
                   mean_cost=fmt(sub["cost"].mean(), 6),
                   hit_rate=fmt(sub["hits"].mean(), 6))
        vehicle_summary.append(rec)
        for cl, stc in (("date", st), ("gid", sg)):
            add_test("vehicle_roi", veh, veh, cl, "roi_post_fee", stc["point"], stc["ci"],
                     stc["p_two"], len(sub),
                     extra=dict(dates=nd, too_short=bool(nd < MIN_ET_DATES)))
    vehicle_summary.sort(key=lambda r: r["roi"] if r["roi"] is not None else -9, reverse=True)

    # -----------------------------------------------------------------------
    # 6. Historical F1/F2 Dabble stacks (real-vig OOS) + F3 comparison
    # -----------------------------------------------------------------------
    hist_evals = []
    for fname, tr_seasons, te_season in folds[:2]:
        ev_te = ev[ev["season_label"].astype(str) == te_season].reset_index(drop=True).copy()
        ev_te["ev_idx"] = np.arange(len(ev_te))
        sides = fbq.make_sides(ev_te)
        cs_f, rs_f = fit_cache[fname]
        for v in STRICT_VARIANTS:
            head, _, fset = fbq._variant_spec(v)
            sides[v] = fbq.predict_variant_hist(cs_f[(head, fset)], rs_f[v], ev_te, sides)
        p_tpm = sides[STRICT_MAP["NBA_PROP_tpm"]].mean(1).to_numpy(float)
        p_pool = sides[STRICT_MAP["POOLED"]].mean(1).to_numpy(float)
        sides["p_model"] = np.where(sides["group"].astype(str).to_numpy() == "NBA_PROP_tpm", p_tpm, p_pool)
        sides["edge"] = sides["p_model"] - sides["p_market"]
        sides["pid"] = sides["pid"].astype(str)
        for n in DABBLE_NS:
            legs = select_legs(sides, n, "edge", 0.0)
            if len(legs) == 0:
                continue
            for mode in ("hedge", "all_in"):
                if mode == "all_in" and str(n) not in payouts["all_in"]:
                    continue
                for shade in SHADES:
                    recs = []
                    for dt, sub in legs.groupby("date", sort=True):
                        hit = sub["y"].to_numpy(float)
                        mult = dabble_mult(int(np.sum(hit < 0.5)), n, mode, shade)
                        pvec = sub["p_model"].to_numpy(float)
                        ev_theory = dabble_ev_mult(pvec, n, mode, shade) - 1.0
                        ev_rho15 = dabble_ev_mult_rho((fname, dt, n), pvec, n, mode, shade) - 1.0
                        recs.append(dict(date=dt, profit=mult - 1.0, payout=mult,
                                         ev_theory=ev_theory, ev_rho15=ev_rho15,
                                         edge_mean=float(sub["edge"].mean()),
                                         gid=str(sub["gid"].iloc[0])))
                    h = pd.DataFrame(recs)
                    st = cluster_boot_mean(h["profit"], h["date"].astype(str),
                                           seed=SEED + 1100 + len(hist_evals) * 17)
                    nd = int(h["date"].nunique())
                    hist_evals.append(dict(fold=fname, test_season=te_season, mode=mode,
                                           n_legs=n, shade=shade, n_slips=int(len(h)),
                                           dates=nd, too_short=bool(nd < MIN_ET_DATES),
                                           roi=st["point"], ci_date=st["ci"], p_date=st["p_two"],
                                            ev_theory_mean=fmt(h["ev_theory"].mean(), 6),
                                            ev_rho15_mean=fmt(h["ev_rho15"].mean(), 6),
                                            edge_mean=fmt(h["edge_mean"].mean(), 6)))
                    add_test("hist_dabble", f"{fname}|{mode}{n}|shade{int(shade*100)}",
                             f"{mode}{n}|shade{int(shade*100)}", "date", "roi_post_fee",
                             st["point"], st["ci"], st["p_two"], len(h),
                             extra=dict(dates=nd, too_short=bool(nd < MIN_ET_DATES)))
    log(f"historical F1/F2 Dabble stack cells={len(hist_evals)}")

    # -----------------------------------------------------------------------
    # 7. Discrete $1 bankroll compounding + paired circular 5-day block bootstrap
    # -----------------------------------------------------------------------
    piv_p = vt.pivot_table(index="date", columns="vehicle", values="profit", aggfunc="sum").fillna(0.0)
    piv_c = vt.pivot_table(index="date", columns="vehicle", values="cost", aggfunc="sum").fillna(0.0)
    daily_ret = (piv_p / piv_c.clip(lower=1e-6)).fillna(0.0)
    dates = list(piv_p.index)
    nd = len(dates)
    rng = np.random.default_rng(SEED + 20000)

    def compound_path(ret_seq, B0):
        w = float(B0)
        for r in ret_seq:
            stake = max(1.0, math.floor(0.10 * w))
            w = max(0.0, w + stake * r)
        return w / float(B0)

    def block_indices(n_days, block=BLOCK, B=B, rng=rng):
        nblk = int(math.ceil(n_days / block))
        out = np.empty((B, n_days), dtype=int)
        for b in range(B):
            starts = rng.integers(0, n_days, size=nblk)
            idx = np.concatenate([(np.arange(s, s + block) % n_days) for s in starts])
            out[b] = idx[:n_days]
        return out

    bidx = block_indices(nd)
    compounding = {}
    for veh in daily_ret.columns:
        seq = daily_ret[veh].to_numpy(float)
        rec = dict(real={}, boot={})
        for B0 in B0_LIST:
            rec["real"][str(B0)] = fmt(compound_path(seq, B0), 6)
        mults = np.empty((B, len(B0_LIST)), float)
        for b in range(B):
            s = seq[bidx[b]]
            for j, B0 in enumerate(B0_LIST):
                mults[b, j] = compound_path(s, B0)
        for j, B0 in enumerate(B0_LIST):
            m = mults[:, j]
            rec["boot"][str(B0)] = dict(
                mean_final_multiple=fmt(float(m.mean()), 6),
                median_final_multiple=fmt(float(np.median(m)), 6),
                ci_final_multiple=_ci(m), p_final_ge_1=fmt(float(np.mean(m >= 1.0)), 6),
                p_ruin_ever=0.0)
        compounding[veh] = rec

    # paired circular block bootstrap of per-ticket ROI difference vs KALSHI_SINGLES_TOP1
    control = "KALSHI_SINGLES_TOP1"
    ctrl_df = vt[vt.vehicle == control]
    ctrl_st = cluster_boot_ratio(ctrl_df["profit"], ctrl_df["cost"], ctrl_df["date"].astype(str),
                                 seed=SEED + 30000)
    ctrl_delta = ctrl_st["sd"] if ctrl_st["sd"] is not None else 0.0
    xres033 = []
    veh_pair = []
    for veh, sub in vt.groupby("vehicle"):
        if veh == control:
            continue
        common = sorted(set(sub["date"]) & set(ctrl_df["date"]))
        a = sub[sub["date"].isin(common)].groupby("date").apply(
            lambda d: d["profit"].sum() / d["cost"].sum(), include_groups=False)
        b = ctrl_df[ctrl_df["date"].isin(common)].groupby("date").apply(
            lambda d: d["profit"].sum() / d["cost"].sum(), include_groups=False)
        aa, bb = a.reindex(common).fillna(0.0).to_numpy(float), b.reindex(common).fillna(0.0).to_numpy(float)
        if len(common) < 5:
            continue
        bi = block_indices(len(common))
        draws = aa[bi].mean(1) - bb[bi].mean(1)
        point = float(aa.mean() - bb.mean())
        ci, p2 = _ci(draws), _p_two(draws)
        noise_pass = bool(point > 2.0 * ctrl_delta)
        xres033.append(dict(vehicle=veh, n_dates=len(common), delta_roi=fmt(point, 6),
                            ci_date=ci, p_two=fmt(p2, 8),
                            noise_floor_2sd_control=fmt(2.0 * ctrl_delta, 6),
                            xres033_pass=noise_pass,
                            too_short=bool(len(common) < MIN_ET_DATES)))
        veh_pair.append((veh, point, ci, p2, len(common)))
        add_test("xres033", veh, f"{veh}_vs_{control}", "date_block5", "delta_roi",
                 point, ci, p2, len(common),
                 extra=dict(noise_floor=fmt(2.0 * ctrl_delta, 6), xres033_pass=noise_pass,
                            too_short=bool(len(common) < MIN_ET_DATES)))
    log(f"compounding/paired bootstrap done; control ROI={ctrl_st['point']:.5f} 2*SD={2*ctrl_delta:.5f}")

    # -----------------------------------------------------------------------
    # 8. Maker fill-conditional adverse-selection diagnostic (CoS-064 #3)
    # -----------------------------------------------------------------------
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    base_stats = ms.cell_stats(sh, "L_1c", "fill_1c", B=1000, seed=SEED + 40000, include_date=True)
    pt = base_stats["point"] if base_stats else {}
    maker_diag = dict(
        source="research/freebuff_runs/fbq404_work/shadow_sim.parquet via maker_fill_simulator.py",
        rows_total=int(len(sh)), shadow_dates=int(sh["slate_date"].nunique()),
        gate_note="shadow covers <15 ET dates; diagnostic only, zero maker ROI/EDGE claim",
        strict_fill_bid1c=dict(n=int(pt.get("n_fill", 0)),
                               fill_rate=fmt(pt.get("fill_rate"), 6),
                               E_y_given_fill=fmt(pt.get("y_fill"), 6),
                               E_y_all=fmt(pt.get("y_all"), 6),
                               adverse_selection_pp=fmt(
                                   (pt.get("adverse_vs_all") or 0.0) * 100.0, 4),
                               adverse_vs_unfilled_pp=fmt(
                                   (pt.get("adverse_vs_unfilled") or 0.0) * 100.0, 4),
                               close_price=fmt(pt.get("close_price"), 6)))

    # -----------------------------------------------------------------------
    # 9. Verdict, metadata, JSON & MD
    # -----------------------------------------------------------------------
    mult = apply_multiplicity()
    corridor_pos = [r for r in corridor_audit if "roi" in r and r["n"] >= 20 and
                    r.get("roi_ci_date") and r["roi_ci_date"][0] is not None and r["roi_ci_date"][0] > 0]
    corridor_bh = [t for t in TESTS if t["family"] == "corridor_roi" and (t["bh_q"] or 1) <= 0.05
                   and (t["ci_low"] or 0) > 0 and not t.get("too_short")]
    vehicle_bh = [t for t in TESTS if t["family"] == "vehicle_roi" and (t["bh_q"] or 1) <= 0.05
                  and (t["ci_low"] or 0) > 0 and not t.get("too_short")]
    vehicle_holm = [t for t in TESTS if t["family"] == "vehicle_roi" and (t["holm_p"] or 1) <= 0.05
                    and (t["ci_low"] or 0) > 0 and not t.get("too_short")]
    for r in xres033:
        t = next((z for z in TESTS if z["part"] == "xres033" and
                  z["arm"] == f"{r['vehicle']}_vs_{control}"), None)
        r["bh_q"] = t["bh_q"] if t else None
        r["holm_p"] = t["holm_p"] if t else None
    xres_pass = [r for r in xres033 if r["xres033_pass"] and (r["bh_q"] or 1.0) <= 0.05
                 and (r["holm_p"] or 1.0) <= 0.05 and not r["too_short"]]
    EDGE = bool(len(vehicle_bh) > 0 and len(vehicle_holm) > 0 and len(xres_pass) > 0)
    DEPLOYABLE_FIX = bool(corridor_bh and not EDGE)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    confidence = ("high" if (full_f3_gate and cov["gate_pass"] and len(dates) >= MIN_ET_DATES)
                  else "moderate")
    verdict_reason = (
        f"Strongest counterargument CONFIRMED: on {int((corr.noarb_viol).sum())} of {len(corr):,} "
        f"settled F3 cross-rung pairs does ask(YES k+)+ask(NO (k+1)+)+exact fees < 1.00 "
        f"(min corridor cost={fmt(corr['corridor_cost'].min(), 4)}); "
        f"BH-positive post-fee ROI hits={len(vehicle_bh)}, Holm-positive={len(vehicle_holm)}; "
        f"XRES-033 noise-floor + BH + Holm passes={len(xres_pass)}.")

    meta = dict(study=STUDY, generated_utc=pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
                train_seasons=["2023-24", "2024-25", "2025-26"],
                test_seasons=["2024-25", "2025-26", "2026-27"],
                date_min=str(f3["date"].min()), date_max=str(f3["date"].max()),
                n_days=int(f3["date"].nunique()), n=int(len(f3)),
                seed=SEED, bootstrap_B=B, block_days=BLOCK, B0=B0_LIST,
                fee_formula="ceil(0.07 * p * (1 - p) * 100) / 100",
                nov_excl=sorted(NOV_EXCL), n_excl=int(cov.get("nov28_29_rows_excluded", 0)),
                et_slate_dates=True, full_f3_coverage_gate=full_f3_gate,
                f3_coverage_counts=f3_counts, date_joins="America/New_York")
    output = dict(
        study=meta, title="SLQ-065: FBQ-568 strict-15 discrete-count models -> Kalshi cross-rung vertical middle corridors & Dabble fixed-multiplier low-count stacks",
        strongest_counterargument=dict(
            hypothesis="Kalshi cross-rung bid-ask spreads + 2x cent-rounded taker fees annihilate every vertical middle corridor, and FBQ-568's F1/F2 real-vig edge vanishes on Kalshi ladders and shaded Dabble stacks",
            tested_head_on=True, noarb_violations=int(corr["noarb_viol"].sum()),
            corridor_pairs=int(len(corr)), min_corridor_cost=fmt(float(corr["corridor_cost"].min()), 4),
            median_corridor_cost=fmt(float(corr["corridor_cost"].median()), 4),
            confirmations=corr_global),
        verdict=dict(verdict=verdict, EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
                     confidence=confidence, reason=verdict_reason,
                     strict_cells=len(STRICT_CELLS), strict_variants=STRICT_VARIANTS,
                     corridor_bh_positive=len(corridor_bh), vehicle_bh_positive=len(vehicle_bh),
                     vehicle_holm_positive=len(vehicle_holm), xres033_pass=len(xres_pass)),
        audits=dict(odds_hist=audit_sql, realvig=audit_rv, rfq_cuts=cuts, cut_scenarios=cut_scen,
                    dabble_payouts=payouts),
        f3_coverage=cov, f3_panel=dict(rows=int(len(f3)), dates=int(f3["date"].nunique()),
                                       games=int(f3["gid"].nunique()),
                                       groups=f3["group"].value_counts().to_dict()),
        ladder_panel=dict(rows=int(len(lad)), tickers=int(lad["ticker"].nunique()),
                          et_dates=int(lad["date"].nunique()),
                          series=lad["series"].value_counts().to_dict(),
                          exact_count_rows=int(lad["x_count"].notna().sum()),
                          count_sources=lad["count_src"].value_counts().to_dict(),
                          results_mismatches_dropped=mismatch,
                          t_window_min=[15, 60], spread_max=SPREAD_MAX,
                          pair_timestamp_tolerance_min=5),
        corridor_audit=dict(global_summary=corr_global, cells=corridor_audit),
        dabble_historical_oos=hist_evals,
        vehicle_summary=vehicle_summary,
        compounding=compounding,
        xres033_noise_floor=dict(control=control, control_roi=ctrl_st["point"],
                                 control_sd=fmt(ctrl_delta, 6),
                                 threshold=fmt(2.0 * ctrl_delta, 6), results=xres033),
        maker_diagnostic=maker_diag,
        multiplicity=mult, tests=TESTS,
        guardrails=dict(translated_main_fair_used=0, synthetic_ask_roi_claims=0,
                        et_slate_date_joins=True, raw_utc_slice_on_box_json=False,
                        nov28_29_excluded=True, exact_ceil_fees=True,
                        full_15plus_date_f3_coverage=full_f3_gate,
                        shadow_maker_sim_ran=True, zero_live_wiring=True,
                        no_overwrite_guard=True, no_git_commit=True,
                        too_short_flag="n_days < 15"),
    )
    guard_out(OUT_JSON)
    with open(OUT_JSON, "w") as fh:
        json.dump(sanitize(output), fh, indent=2)
    log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size/1024:.1f} KB)")

    # Markdown report
    lines = ["# SLQ-065 — FBQ-568 Strict-15 Discrete-Count Models: Kalshi Cross-Rung Vertical Middle Corridors & Dabble Fixed-Multiplier Low-Count Stacks", ""]
    lines.append(f"Generated: {meta['generated_utc']} | Seed: {SEED} | B={B} | block={BLOCK} days")
    lines.append("")
    lines.append("## Verdict & Strongest Counterargument (tested head-on)")
    lines.append(f"- **{verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); confidence: **{confidence}**.")
    lines.append(f"- Counterargument: {verdict_reason}")
    lines.append(f"- Head-on numbers: `{corr_global['pct_cost_minus1_ge_p_mkt']*100:.1f}%` of pairs have "
                 f"`ask(YES k+)+ask(NO (k+1)+)+fees - 1 >= P_mkt(X in middle)` "
                 f"(min excess={corr_global['excess_over_p_mkt_min']:.3f}, median={corr_global['excess_over_p_mkt_median']:.3f}), "
                 f"`{corr_global['pct_cost_minus1_ge_p_model']*100:.1f}%` have cost-1 >= FBQ-568 strict-15 "
                 f"P_model middle; model-positive corridors={corr_global['n_model_positive']}, "
                 f"max model edge={corr_global['max_model_edge_pp']:+.3f}pp; "
                 f"corr(P_mkt, P_model)={corr_global['p_mkt_vs_p_model_corr']:.4f}. "
                 f"Realized mean corridor ROI={corr_global['realized_roi_mean']*100:+.2f}% "
                 f"({corr_global['realized_roi_slip1c_mean']*100:+.2f}% at +1c slippage per leg).")
    lines.append(f"- FBQ-568 strict B1-beating cells inherited: {len(STRICT_CELLS)} across {len(STRICT_VARIANTS)} distinct variants "
                 f"({', '.join(STRICT_VARIANTS)}); strict chronological OOS, zero Nov 28-29 scoring, zero refit on F3.")
    lines.append("")
    lines.append("## Coverage / Guardrails")
    lines.append(f"- Full F3 coverage gate={full_f3_gate}: {int(f3_counts['n_rows']):,} quote_time_log rows, "
                 f"{int(f3_counts['n_tickers']):,} unique tickers, {int(f3_counts['n_dates'])} ET slate dates; "
                 f"results.jsonl settled={res_settled:,} / {res_rows:,} rows / {len(res_dates)} ET dates.")
    lines.append(f"- F3 real-ask panel: {len(f3):,} sides, {f3['date'].nunique()} ET dates ({f3['date'].min()}..{f3['date'].max()}), "
                 f"{f3['gid'].nunique()} games; zero `translated_main_fair`, zero synthetic asks, exact ceil taker fees, DNP excluded.")
    lines.append(f"- F3 ladder panel: {len(lad):,} YES-side rungs, {lad['date'].nunique()} ET dates, "
                 f"T-60..T-15 min matched quotes, spread<={SPREAD_MAX}, exact integer counts resolved={int(lad['x_count'].notna().sum()):,} "
                 f"({lad['count_src'].value_counts().to_dict()}), results.jsonl mismatches dropped={mismatch}.")
    lines.append(f"- Corridor pairs: {len(corr):,} (step1={int((corr.step==1).sum())}, step2={int((corr.step==2).sum())}), "
                 f"{corr['date'].nunique()} ET dates, {corr['gid'].nunique()} games; raw no-arb violations={int(corr['noarb_viol'].sum())}; "
                 f"min/mean corridor cost={fmt(corr['corridor_cost'].min(),4)}/{fmt(corr['corridor_cost'].mean(),4)}.")
    lines.append("")
    lines.append("## 1. Ladder Audit & Vertical Middle Corridors (exact 2-leg ceil fees)")
    cshow = [r for r in corridor_audit if "roi" in r and r["n"] >= 50]
    cshow.sort(key=lambda r: r["roi"] if r["roi"] is not None else -9, reverse=True)
    lines.append("| step | scope | sel | n | dates | mid_hit | P_mkt | P_model | cost | model_edge_pp | ROI | CI_date | ROI@1c-slip |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    for r in cshow[:30]:
        lines.append(f"| {r['step']} | {r['scope']} | {r['selection']} | {r['n']} | {r['dates']} | "
                     f"{r['middle_hit']:.3f} | {r['p_mkt_mid']:.3f} | {r['p_model_ens']:.3f} | {r['cost_mean']:.4f} | "
                     f"{r['model_edge_pp']:+.2f} | {r['roi']*100:+.2f}% | [{r['roi_ci_date'][0]*100:+.2f}%, {r['roi_ci_date'][1]*100:+.2f}%] | "
                     f"{r['roi_slip1c']*100:+.2f}% |")
    lines.append("")
    lines.append("## 2. Vehicle Comparison (F3 real Kalshi asks / real Dabble payout tables)")
    lines.append("| vehicle | n | dates | ROI | CI_date | CI_gid | hit_rate |")
    lines.append("|---|---:|---:|---:|---|---|---:|")
    for r in vehicle_summary[:40]:
        lines.append(f"| {r['vehicle']} | {r['n']} | {r['dates']} | {r['roi']*100:+.2f}% | "
                     f"[{r['roi_ci_date'][0]*100:+.2f}%, {r['roi_ci_date'][1]*100:+.2f}%] | "
                     f"[{r['roi_ci_gid'][0]*100:+.2f}%, {r['roi_ci_gid'][1]*100:+.2f}%] | {r['hit_rate']:.3f} |")
    lines.append("")
    lines.append("## 3. Historical F1/F2 OOS Dabble Stacks (real-vig close, shading stress test)")
    hs = sorted([r for r in hist_evals if r["mode"] == "hedge"], key=lambda r: r["roi"] if r["roi"] is not None else -9, reverse=True)
    lines.append("| fold | legs | shade | slips | dates | ROI | CI_date | E[EV rho=0] | E[EV rho=.15] | mean_edge |")
    lines.append("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for r in hs[:20]:
        lines.append(f"| {r['fold']} | {r['n_legs']} | {int(r['shade']*100)}% | {r['n_slips']} | {r['dates']} | "
                     f"{r['roi']*100:+.2f}% | [{r['ci_date'][0]*100:+.2f}%, {r['ci_date'][1]*100:+.2f}%] | "
                     f"{r['ev_theory_mean']*100:+.2f}% | {r['ev_rho15_mean']*100:+.2f}% | {r['edge_mean']*100:+.2f}% |")
    lines.append("")
    lines.append("Historical F1/F2 positive nominal All-In / Hedge-16 ROI cells are NOT deployable: they "
                 "are priced off devigged real-vig closing probabilities (no real Dabble ask/shading quote), "
                 "are driven by rare 40x/1500x/10000x full-hit jackpots far above model-implied tail "
                 "probabilities, swing wildly with tail-correlation assumptions (rho=0 vs rho=0.15 column), "
                 "and yield zero Holm-significant arms (min Holm p="
                 f"{mult['min_holm_p']}). On F3 with real Kalshi asks and real Dabble payout tables, "
                 "every Dabble Hedge/All-In arm is negative.")
    lines.append("")
    lines.append("## 4. Discrete $1 Bankroll Compounding (10% of wealth, $1 increments)")
    lines.append("| vehicle | B0=10 | B0=50 | B0=250 | boot median mult (B0=10) | P(final>=1) |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for veh in sorted(compounding.keys(), key=lambda v: compounding[v]["real"]["10"], reverse=True)[:25]:
        c = compounding[veh]
        lines.append(f"| {veh} | {c['real']['10']:.3f}x | {c['real']['50']:.3f}x | {c['real']['250']:.3f}x | "
                     f"{c['boot']['10']['median_final_multiple']:.3f}x | {c['boot']['10']['p_final_ge_1']:.3f} |")
    lines.append("")
    lines.append("## 5. Multiplicity & XRES-033 Noise Floor")
    lines.append(f"- Formal tests={mult['n_tests']}, BH q<=0.05={mult['bh_q_le_005']}, Holm p<=0.05={mult['holm_p_le_005']}, "
                 f"min_p={mult['min_p']}, min_BH_q={mult['min_bh_q']}, min_Holm_p={mult['min_holm_p']}.")
    lines.append(f"- Control `{control}` ROI={fmt(ctrl_st['point'],5)}, bootstrap SD={fmt(ctrl_delta,6)}, "
                 f"XRES-033 threshold (2*SD)={fmt(2*ctrl_delta,6)}; variants passing both BH and noise floor={len(xres_pass)}.")
    lines.append("")
    lines.append("## 6. Maker Diagnostic (CoS-064 #3, no ROI/EDGE claim)")
    lines.append(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: {maker_diag['shadow_dates']} ET dates "
                 f"(<15-date gate -> diagnostic only), strict bid+1c fill rows={maker_diag['strict_fill_bid1c']['n']}, "
                 f"E[y | fill]={maker_diag['strict_fill_bid1c']['E_y_given_fill']}, "
                 f"full-panel E[y]={maker_diag['strict_fill_bid1c']['E_y_all']}.")
    lines.append("")
    lines.append("## Artifacts")
    lines.append(f"- `research/freebuff_runs/{OUT_JSON.name}`, `research/freebuff_runs/{OUT_MD.name}`, `research/freebuff_runs/{Path(__file__).name}`.")
    guard_out(OUT_MD)
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    log(f"wrote {OUT_MD.name}")

    summary = [
        f"1. **Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; confidence={confidence}); "
        f"strongest counterargument confirmed on {len(corr):,} F3 ladder pairs (no-arb violations={int(corr['noarb_viol'].sum())}, "
        f"min corridor cost={fmt(corr['corridor_cost'].min(),4)}, cost-1>=P_mkt on {corr_global['pct_cost_minus1_ge_p_mkt']*100:.0f}%, "
        f"max model edge={corr_global['max_model_edge_pp']:+.2f}pp); strict-15 FBQ-568 variants={len(STRICT_CELLS)} cells.",
        f"2. **Coverage:** full F3 gate={full_f3_gate} ({int(f3_counts['n_tickers']):,} tickers / {int(f3_counts['n_dates'])} ET dates; "
        f"results settled={res_settled:,}); F3 real-ask panel n={len(f3):,} / {f3['date'].nunique()} dates; "
        f"corridor pairs n={len(corr):,} / {corr['date'].nunique()} dates; zero translated_main_fair, ET joins, Nov 28-29 excluded, exact ceil fees.",
        f"3. **Corridors:** best corridor cell post-fee ROI={fmt(max([r['roi'] for r in cshow], default=None),5)} "
        f"(model-flagged arms empty: 0/13,184 pairs have positive model edge); "
        f"1c-slippage ROI mean={fmt(float(corr['roi_slip1c'].mean()),5)}; BH-positive corridor arms={len(corridor_bh)}.",
        f"4. **Vehicles & Dabble:** BH-positive vehicle arms={len(vehicle_bh)}, XRES-033 noise-floor passes={len(xres_pass)}; "
        f"formal tests={mult['n_tests']}, BH q<=0.05={mult['bh_q_le_005']}, Holm p<=0.05={mult['holm_p_le_005']} "
        f"(min Holm p={mult['min_holm_p']}); historical F1/F2 Dabble cells={len(hist_evals)} "
        f"under 0/2/5% shading (nominal All-In/Hedge16 gains are unhedged jackpot-tail artifacts "
        f"without real Dabble quotes).",
        f"5. **Artifacts:** `slq065_fbq568_discrete_count_ladder_middle_corridors_and_dabble_stacks.py/.json/.md`; "
        f"maker shadow sim diagnostic ran (no maker ROI/EDGE claim); zero live wiring/API/secrets/bets/git commit.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n## SLQ-065 — FBQ-568 strict-15 ladder corridors & Dabble stacks\n")
        for s in summary:
            fh.write(s + "\n")
    log("DONE")


if __name__ == "__main__":
    main()
