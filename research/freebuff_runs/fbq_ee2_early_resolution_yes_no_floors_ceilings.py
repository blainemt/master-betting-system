#!/usr/bin/env python3
"""EE2: Early-Resolution YES Floors & Extreme Early-NO Ceilings Across All 6 Sports.

Research only. Read-only inputs. No bets, APIs, live wiring, DB writes, or git actions.
All outputs stay under research/freebuff_runs/.

Guardrails:
  - Real Kalshi asks only for ROI/EDGE claims (period panel: pregame top-of-book bid/ask).
  - NBA 1Q Dabble first-quarter player quotes are near-zero-vig (overround ~0.998) and
    therefore diagnostic only (calibration / tail-error), never an EDGE claim.
  - ET slate dates from UTC timestamps via America/New_York; max_date <= 2026-12-26;
    Nov 28-29 excluded.
  - Exact Kalshi taker fee ceil(0.07*p*(1-p)*100)/100; 1c/2c slippage stress.
  - BH + Holm multiplicity, date-clustered t >= 3.0 and cluster-bootstrap CI gates.
  - No translated_main_fair / synthetic-ask claims; no maker-ROI claim.
"""
from __future__ import annotations

import glob
import json
import math
import os
import pickle
import re
import shutil
import sys
import time
import warnings
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "EE2"
STEM = "fbq_ee2_early_resolution_yes_no_floors_ceilings"
ROOT = Path("/workspace/master-betting")
FB = ROOT / "research/freebuff_runs"
WORK = FB / "fbq_ee2_work"
OUT_JSON = FB / f"{STEM}.json"
OUT_MD = FB / f"{STEM}.md"
APPEND_MD = FB / "MASTER_FINDINGS_fbq_ee2_early_resolution_yes_no_append.md"
WORK.mkdir(exist_ok=True, parents=True)
ET = ZoneInfo("America/New_York")
NOV_EXCL = {"2026-11-28", "2026-11-29"}
MAX_DATE = "2026-12-26"
SPREAD_MAX = 0.05
TAKER = 0.07
SEED = 20261228


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def kalshi_fee_1(price):
    p = np.asarray(price, dtype=float)
    return np.ceil(np.round(TAKER * p * (1.0 - p) * 100.0, 8) - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    q = ranked * len(ranked) / np.arange(1, len(ranked) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    res = np.empty(len(pv))
    res[order] = q
    out[ok] = res
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    idx = np.where(ok)[0]
    pv = p[idx]
    order = np.argsort(pv)
    m = len(pv)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        v = min(1.0, (m - rank) * pv[i])
        running = max(running, v)
        adj[i] = running
    out[idx] = adj
    return out


def wilson_ci(k, n, z=1.959963984540054):
    if n <= 0:
        return [None, None]
    p = k / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, center - half), min(1.0, center + half)]


def date_cluster_roi_boot(profit, cost, dates, B=1000, seed=SEED):
    df = pd.DataFrame({"p": profit, "c": cost, "d": dates})
    dd = df.groupby("d").agg(p=("p", "sum"), c=("c", "sum"))
    pv = dd["p"].values
    cv = dd["c"].values
    D = len(pv)
    if D < 2 or cv.sum() <= 0:
        return [None, None]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    num = pv[idx].sum(axis=1)
    den = cv[idx].sum(axis=1)
    draws = num / np.where(den > 0, den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return [None, None]
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]


def cluster_t_date(profit, cost, dates):
    df = pd.DataFrame({"p": profit, "c": cost, "d": dates})
    dd = df.groupby("d").agg(p=("p", "sum"), c=("c", "sum"))
    droi = (dd["p"] / dd["c"]).values
    D = len(droi)
    if D >= 2 and np.std(droi, ddof=1) > 0:
        t = float(np.mean(droi) / (np.std(droi, ddof=1) / np.sqrt(D)))
        pval = float(stats.t.sf(t, df=D - 1))
        return t, pval, D
    return 0.0, 1.0, D


def leg_metrics(g, split_date="2026-12-01", B=1000):
    if len(g) == 0:
        return None
    y = g["y"].values.astype(float)
    p = g["price"].values.astype(float)
    f1 = kalshi_fee_1(p)
    cost = p + f1
    profit = y - p - f1
    roi = float(profit.sum() / cost.sum())
    out = {
        "n": int(len(g)),
        "dates": int(g["et_date"].nunique()),
        "games": int(g["game_key"].nunique()),
        "mean_price": float(np.mean(p)),
        "mean_fee": float(np.mean(f1)),
        "hit": float(np.mean(y)),
        "hit_minus_price_pp": float((np.mean(y) - np.mean(p)) * 100.0),
        "roi_post_fee": roi,
        "brier": float(np.mean((p - y) ** 2)),
    }
    for slip in (0.01, 0.02):
        p2 = np.minimum(p + slip, 0.999)
        f2 = kalshi_fee_1(p2)
        c2 = p2 + f2
        out[f"roi_slip{int(slip*100)}c"] = float(((y - p2 - f2).sum()) / c2.sum())
    t, pval, D = cluster_t_date(profit, cost, g["et_date"].values)
    out["cluster_t_date"] = t
    out["p_one_sided"] = pval
    if B:
        out["ci95_roi_cluster"] = date_cluster_roi_boot(profit, cost, g["et_date"].values, B=B)
    tr = g[g["et_date"] <= split_date]
    te = g[g["et_date"] > split_date]
    for nm, sub in [("train", tr), ("test", te)]:
        if len(sub):
            pp = sub["price"].values.astype(float)
            yy = sub["y"].values.astype(float)
            ff = kalshi_fee_1(pp)
            cc = pp + ff
            out[f"{nm}_n"] = int(len(sub))
            out[f"{nm}_roi"] = float(((yy - pp - ff).sum()) / cc.sum())
        else:
            out[f"{nm}_n"] = 0
            out[f"{nm}_roi"] = None
    return out


# ---------------------------------------------------------------------------
# Part A: Real-ask Kalshi period markets (NBA 1Q/1H, NHL 1P)
# ---------------------------------------------------------------------------
def part_period_panel():
    log("loading Kalshi period panel (read-only snapshots + settled results)")
    sys.path.insert(0, str(FB / "master_audit_work"))
    import period_loader as pl

    df = pl.load_period_panel()
    raw = {
        "raw_rows": int(len(df)),
        "raw_dates": int(df["et_date"].nunique()),
        "date_min": str(df["et_date"].min()),
        "date_max": str(df["et_date"].max()),
        "raw_events": int(df["event"].nunique()),
    }
    df = df[(df["et_date"] <= MAX_DATE) & (~df["et_date"].isin(NOV_EXCL))].copy()
    df = df[(df["sport"].isin(["NBA", "NHL"])) & (df["period"].isin(["1Q", "1H", "1P"]))].copy()
    df = df[(df["spread"] <= SPREAD_MAX) & (df["bid"] > 0) & (df["ask"] > 0) & (df["ask"] < 1)].copy()
    coverage = dict(
        raw=raw,
        primary_rows=int(len(df)),
        primary_dates=int(df["et_date"].nunique()),
        primary_events=int(df["event"].nunique()),
        primary_games=int(df["game_key"].nunique()),
        by_sport_period_mtype={f"{k[0]}|{k[1]}|{k[2]}": int(v) for k, v in df.groupby(["sport", "period", "mtype"]).size().items()},
    )
    # Build both sides (YES at real ask; NO at 1 - real bid)
    frames = []
    for side, price, y in [("YES", df["ask"].values, df["y"].values),
                           ("NO", 1.0 - df["bid"].values, 1 - df["y"].values)]:
        tmp = df.copy()
        tmp["side"] = side
        tmp["price"] = price
        tmp["y"] = y.astype(int)
        frames.append(tmp)
    legs = pd.concat(frames, ignore_index=True)
    legs = legs[(legs["price"] > 0) & (legs["price"] < 1)].copy()
    legs["band"] = np.select(
        [(legs["price"] >= 0.80) & (legs["price"] < 0.85),
         (legs["price"] >= 0.85) & (legs["price"] < 0.90),
         (legs["price"] >= 0.90) & (legs["price"] < 0.95),
         (legs["price"] >= 0.95) & (legs["price"] < 0.98)],
        ["80-85", "85-90", "90-95", "95-98"], "other")
    legs = legs[legs["band"] != "other"].copy()
    coverage["legs_bands_80_98"] = int(len(legs))
    coverage["legs_dates_bands_80_98"] = int(legs["et_date"].nunique())

    dates = sorted(legs["et_date"].unique())
    split_date = dates[len(dates) // 2 - 1] if len(dates) >= 2 else "2026-12-01"
    # Use fixed chronological split at 2026-12-01 (predeclared) if present
    split_date = "2026-12-01"
    coverage.update(split_date=split_date,
                    train_dates=int(legs.loc[legs["et_date"] <= split_date, "et_date"].nunique()),
                    test_dates=int(legs.loc[legs["et_date"] > split_date, "et_date"].nunique()))

    # Formal cells: sport x period x mtype x side x band (80-85,85-90,90-95) + pooled 80-95 per sport/period/mtype/side
    formal = []
    prim = legs[legs["band"].isin(["80-85", "85-90", "90-95"])].copy()
    for gval, g in prim.groupby(["sport", "period", "mtype", "side", "band"], dropna=False):
        if len(g) < 50 or g["et_date"].nunique() < 15:
            continue
        m = leg_metrics(g, split_date=split_date, B=1000)
        formal.append(dict(kind="band_cell", cell="|".join(map(str, gval)),
                           sport=gval[0], period=gval[1], mtype=gval[2], side=gval[3], band=gval[4], **m))
    pooled = legs[legs["band"].isin(["80-85", "85-90", "90-95"])].copy()
    for gval, g in pooled.groupby(["sport", "period", "mtype", "side"], dropna=False):
        if len(g) < 50 or g["et_date"].nunique() < 15:
            continue
        m = leg_metrics(g, split_date=split_date, B=1000)
        formal.append(dict(kind="pooled_80_95", cell="pooled80-95|" + "|".join(map(str, gval)),
                           sport=gval[0], period=gval[1], mtype=gval[2], side=gval[3], band="80-95", **m))
    if formal:
        pv = [r["p_one_sided"] for r in formal]
        qs = bh_adjust(pv)
        hs = holm_adjust(pv)
        for r, q, h in zip(formal, qs, hs):
            r["bh_q"] = q
            r["holm_p"] = h
            r["certified_winner"] = bool(
                q <= 0.05 and h <= 0.05 and r["n"] >= 50 and r["dates"] >= 15
                and r["roi_post_fee"] > 0 and (r["train_roi"] or -1) > 0 and (r["test_roi"] or -1) > 0
                and r["cluster_t_date"] >= 3.0 and (r["roi_slip2c"] or -1) > 0)
        formal.sort(key=lambda r: r["roi_post_fee"], reverse=True)

    # Sensitivity 95-98c (descriptive, outside primary BH family)
    sens = []
    for gval, g in legs[legs["band"] == "95-98"].groupby(["sport", "period", "mtype", "side"], dropna=False):
        if len(g) < 50 or g["et_date"].nunique() < 5:
            continue
        m = leg_metrics(g, split_date=split_date, B=0)
        sens.append(dict(cell="|".join(map(str, gval)) + "|95-98",
                         sport=gval[0], period=gval[1], mtype=gval[2], side=gval[3], band="95-98", **m))
    sens.sort(key=lambda r: r["roi_post_fee"], reverse=True)

    # Specific early-resolution template cells: strike-level / sport/period/mtype/side (80-97c)
    templates = []
    legs97 = legs[legs["band"].isin(["80-85", "85-90", "90-95", "95-98"])].copy()
    for gval, g in legs97.groupby(["sport", "period", "mtype", "side"], dropna=False):
        if len(g) < 30 or g["et_date"].nunique() < 10:
            continue
        m = leg_metrics(g, split_date=split_date, B=0)
        templates.append(dict(template="|".join(map(str, gval)), sport=gval[0], period=gval[1],
                              mtype=gval[2], side=gval[3], band="80-97", **m))
    # Strike-specific totals/team totals (e.g., NHL 1P NO Over 2.5)
    strike_cells = []
    for gval, g in legs97[legs97["mtype"].isin(["TOTAL", "TEAMTOTAL"])].groupby(
            ["sport", "period", "mtype", "side", "strike"], dropna=False):
        if len(g) < 30 or g["et_date"].nunique() < 5:
            continue
        m = leg_metrics(g, split_date=split_date, B=0)
        strike_cells.append(dict(cell="|".join(map(str, gval)), sport=gval[0], period=gval[1],
                                 mtype=gval[2], side=gval[3], strike=float(gval[4]) if pd.notna(gval[4]) else None, **m))
    strike_cells.sort(key=lambda r: r["roi_post_fee"], reverse=True)

    # Extreme NO ceilings: NO legs on high-strike totals / large-magnitude spreads.
    # For each game/period/mtype, rank strikes within the game's ladder.
    ext = []
    tot = legs97[legs97["mtype"].isin(["TOTAL", "TEAMTOTAL"]) & legs97["strike"].notna()].copy()
    tot["strike_rank"] = tot.groupby(["game_key", "period", "mtype"])["strike"].rank(pct=True, method="average")
    high_strike_no = tot[(tot["side"] == "NO") & (tot["strike_rank"] >= 0.75)]
    for gval, g in high_strike_no.groupby(["sport", "period", "mtype"], dropna=False):
        if len(g) < 30 or g["et_date"].nunique() < 5:
            continue
        m = leg_metrics(g, split_date=split_date, B=0)
        ext.append(dict(ceiling_cell="high_strike_NO|" + "|".join(map(str, gval)),
                        sport=gval[0], period=gval[1], mtype=gval[2], **m))
    spr = legs97[(legs97["mtype"] == "SPREAD") & legs97["strike"].notna()].copy()
    spr["abs_strike"] = spr["strike"].abs()
    spr["strike_rank"] = spr.groupby(["game_key", "period", "mtype"])["abs_strike"].rank(pct=True, method="average")
    large_spread_no = spr[(spr["side"] == "NO") & (spr["strike_rank"] >= 0.75)]
    for gval, g in large_spread_no.groupby(["sport", "period"], dropna=False):
        if len(g) < 30 or g["et_date"].nunique() < 5:
            continue
        m = leg_metrics(g, split_date=split_date, B=0)
        ext.append(dict(ceiling_cell="large_spread_NO|" + "|".join(map(str, gval)),
                        sport=gval[0], period=gval[1], mtype="SPREAD", **m))
    ext.sort(key=lambda r: r["roi_post_fee"], reverse=True)

    # Mirror/inverse: side comparison for high-price TOTAL legs (over=YES vs under=NO)
    mirror = []
    for gval, g in prim[prim["mtype"].isin(["TOTAL", "TEAMTOTAL"])].groupby(
            ["sport", "period", "mtype", "band"], dropna=False):
        parts = {}
        for side in ["YES", "NO"]:
            sub = g[g["side"] == side]
            if len(sub) >= 20:
                parts[side] = leg_metrics(sub, split_date=split_date, B=0)
        if "YES" in parts and "NO" in parts:
            mirror.append(dict(cell="|".join(map(str, gval)), sport=gval[0], period=gval[1],
                               mtype=gval[2], band=gval[3],
                               yes_n=parts["YES"]["n"], no_n=parts["NO"]["n"],
                               yes_hit=parts["YES"]["hit"], no_hit=parts["NO"]["hit"],
                               yes_price=parts["YES"]["mean_price"], no_price=parts["NO"]["mean_price"],
                               yes_roi=parts["YES"]["roi_post_fee"], no_roi=parts["NO"]["roi_post_fee"],
                               yes_hit_minus_price_pp=parts["YES"]["hit_minus_price_pp"],
                               no_hit_minus_price_pp=parts["NO"]["hit_minus_price_pp"],
                               delta_roi_no_minus_yes=parts["NO"]["roi_post_fee"] - parts["YES"]["roi_post_fee"]))
    mirror.sort(key=lambda r: r["delta_roi_no_minus_yes"], reverse=True)

    # Price-band calibration (all sides, sport/period)
    calib = []
    for gval, g in legs97.groupby(["sport", "period", "band"], dropna=False):
        calib.append(dict(cell="|".join(map(str, gval)), n=int(len(g)), dates=int(g["et_date"].nunique()),
                          mean_price=float(g["price"].mean()), hit=float(g["y"].mean()),
                          hit_minus_price_pp=float((g["y"].mean() - g["price"].mean()) * 100.0),
                          mean_fee=float(kalshi_fee_1(g["price"].values).mean())))
    calib.sort(key=lambda r: r["cell"])

    # NHL 1P total ladder empirical CDF (strikes 0.5/1.5/2.5) from settled Kalshi results
    nhl_cdf = []
    nhl_tot = df[(df["sport"] == "NHL") & (df["period"] == "1P") & (df["mtype"] == "TOTAL") & df["strike"].notna()]
    nhl_g = nhl_tot.drop_duplicates(["game_key", "strike"])
    for strike, g in nhl_g.groupby("strike"):
        nhl_cdf.append(dict(strike=float(strike), games=int(g["game_key"].nunique()),
                            empirical_p_over=float(g["y"].mean())))
    nhl_cdf.sort(key=lambda r: r["strike"])
    # save leg-level rows for top formal cells for canonical frozen-evaluator check
    try:
        top_frames = []
        for r in formal[:3]:
            if r["kind"] == "band_cell":
                g = prim[(prim["sport"] == r["sport"]) & (prim["period"] == r["period"]) &
                         (prim["mtype"] == r["mtype"]) & (prim["side"] == r["side"]) &
                         (prim["band"] == r["band"])].copy()
            else:
                g = pooled[(pooled["sport"] == r["sport"]) & (pooled["period"] == r["period"]) &
                           (pooled["mtype"] == r["mtype"]) & (pooled["side"] == r["side"])].copy()
            if len(g):
                t = pd.DataFrame(dict(cell=r["cell"], date=g["et_date"].values,
                                      outcome=g["y"].astype(int).values, price=g["price"].values))
                top_frames.append(t)
        if top_frames:
            pd.concat(top_frames, ignore_index=True).to_csv(WORK / "top_cells_legs.csv", index=False)
    except Exception as e:
        log(f"top cell csv save failed: {e}")

    n_bh = sum(1 for r in formal if r.get("bh_q") is not None and r["bh_q"] <= 0.05)
    n_holm = sum(1 for r in formal if r.get("holm_p") is not None and r["holm_p"] <= 0.05)
    n_cert = sum(1 for r in formal if r.get("certified_winner"))
    log(f"period panel formal cells={len(formal)} BH<=.05={n_bh} Holm<=.05={n_holm} certified={n_cert}")
    return dict(coverage=coverage, split_date=split_date, formal_cells=formal,
                n_formal=len(formal), n_bh_significant=n_bh, n_holm_significant=n_holm,
                n_certified_winner=n_cert, sensitivity_95_98=sens[:20],
                templates_80_97=templates, strike_cells=strike_cells,
                extreme_no_ceilings=ext, mirror_totals=mirror,
                calibration=calib, nhl_1p_total_cdf=nhl_cdf)


# ---------------------------------------------------------------------------
# Part B: NBA 2026-27 player Q1/1H outcomes from ESPN summaries
# ---------------------------------------------------------------------------
def norm_name(s):
    if s is None:
        return ""
    s = str(s).lower().strip()
    s = s.replace("’", "'").replace("`", "'")
    s = re.sub(r"[.\-]", "", s)
    s = re.sub(r"'s\b", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    s = re.sub(r"[^a-z0-9 ]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_stat_map(stat_block):
    names = stat_block.get("names") or stat_block.get("labels") or []
    out = {}
    for idx, nm in enumerate(names):
        out[str(nm).upper()] = idx
    return out


def parse_nba_summaries(use_cache=True):
    cache_g = WORK / "nba_summary_games.parquet"
    cache_p = WORK / "nba_summary_players.parquet"
    if use_cache and cache_g.exists() and cache_p.exists():
        try:
            return pd.read_parquet(cache_g), pd.read_parquet(cache_p)
        except Exception:
            pass
    log("parsing NBA 2026-27 ESPN summaries (plays -> Q1/1H player stats)")
    games = []
    players = []
    files = sorted(glob.glob(str(ROOT / "data/raw/nba_v2/summary/*.json")))
    for f in files:
        try:
            j = json.load(open(f))
        except Exception:
            continue
        try:
            comp = j["header"]["competitions"][0]
        except Exception:
            continue
        gid = str(comp.get("id") or Path(f).stem)
        date_utc = comp.get("date")
        if not date_utc:
            continue
        try:
            slate_et = pd.to_datetime(date_utc, utc=True).tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            continue
        teams = {}
        for c in comp.get("competitors", []):
            ha = c.get("homeAway")
            t = c.get("team", {})
            ls = c.get("linescores", []) or []
            q = []
            for x in ls:
                try:
                    q.append(float(x.get("displayValue")))
                except Exception:
                    q.append(np.nan)
            while len(q) < 4:
                q.append(np.nan)
            teams[ha] = dict(
                id=str(t.get("id")), name=t.get("displayName") or t.get("name") or "",
                abbr=t.get("abbreviation") or "", score=c.get("score"),
                q1=q[0], q2=q[1], q3=q[2], q4=q[3])
        away = teams.get("away", {})
        home = teams.get("home", {})
        games.append(dict(
            gid=gid, slate_et=slate_et, utc_date=date_utc,
            away_name=away.get("name"), home_name=home.get("name"),
            away_abbr=away.get("abbr"), home_abbr=home.get("abbr"),
            away_id=away.get("id"), home_id=home.get("id"),
            q1_away=away.get("q1"), q1_home=home.get("q1"),
            h1_away=(away.get("q1") + away.get("q2")) if pd.notna(away.get("q1")) and pd.notna(away.get("q2")) else np.nan,
            h1_home=(home.get("q1") + home.get("q2")) if pd.notna(home.get("q1")) and pd.notna(home.get("q2")) else np.nan,
            final_away=away.get("score"), final_home=home.get("score")))

        # aggregate period scoring/rebounds/assists by athlete id
        agg = defaultdict(lambda: dict(q1_pts=0.0, q1_reb=0.0, q1_ast=0.0,
                                       h1_pts=0.0, h1_reb=0.0, h1_ast=0.0))
        for p in j.get("plays", []) or []:
            per = (p.get("period") or {}).get("number")
            if per not in (1, 2):
                continue
            parts = []
            for x in p.get("participants", []) or []:
                ath = (x.get("athlete") or {}).get("id")
                if ath is not None:
                    parts.append(str(ath))
            if not parts:
                continue
            txt = (p.get("text") or "").lower()
            if p.get("scoringPlay"):
                sv = float(p.get("scoreValue") or 0.0)
                if sv > 0:
                    agg[parts[0]]["h1_pts"] += sv
                    if per == 1:
                        agg[parts[0]]["q1_pts"] += sv
                if len(parts) > 1 and "assist" in txt:
                    agg[parts[1]]["h1_ast"] += 1.0
                    if per == 1:
                        agg[parts[1]]["q1_ast"] += 1.0
            ttype = ((p.get("type") or {}).get("text") or "")
            if "Rebound" in ttype:
                agg[parts[0]]["h1_reb"] += 1.0
                if per == 1:
                    agg[parts[0]]["q1_reb"] += 1.0

        # boxscore player rows
        for tm in (j.get("boxscore", {}) or {}).get("players", []) or []:
            team = tm.get("team", {}) or {}
            tabbr = team.get("abbreviation") or team.get("id")
            for st in tm.get("statistics", []) or []:
                smap = parse_stat_map(st)
                for a in st.get("athletes", []) or []:
                    ath = a.get("athlete", {}) or {}
                    if not ath.get("id"):
                        continue
                    pid = str(ath["id"])
                    vals = a.get("stats", []) or []
                    def gv(key):
                        i = smap.get(key)
                        if i is None or i >= len(vals):
                            return np.nan
                        try:
                            return float(vals[i])
                        except Exception:
                            return np.nan
                    pts = gv("PTS")
                    reb = gv("REB")
                    ast = gv("AST")
                    minutes = gv("MIN")
                    did_not_play = bool(a.get("didNotPlay")) or (isinstance(minutes, float) and np.isfinite(minutes) and minutes <= 0 and not bool(a.get("active", True)))
                    aa = agg.get(pid, dict(q1_pts=0.0, q1_reb=0.0, q1_ast=0.0, h1_pts=0.0, h1_reb=0.0, h1_ast=0.0))
                    players.append(dict(
                        gid=gid, slate_et=slate_et, player_id=pid,
                        player_name=ath.get("displayName") or ath.get("shortName") or "",
                        team_abbr=str(tabbr or ""), starter=bool(a.get("starter")),
                        did_not_play=bool(a.get("didNotPlay")),
                        minutes=minutes, full_pts=pts, full_reb=reb, full_ast=ast,
                        q1_pts=float(aa["q1_pts"]), q1_reb=float(aa["q1_reb"]), q1_ast=float(aa["q1_ast"]),
                        h1_pts=float(aa["h1_pts"]), h1_reb=float(aa["h1_reb"]), h1_ast=float(aa["h1_ast"])))
    gdf = pd.DataFrame(games)
    pdf = pd.DataFrame(players)
    try:
        gdf.to_parquet(cache_g, index=False)
        pdf.to_parquet(cache_p, index=False)
    except Exception as e:
        log(f"cache write failed: {e}")
    log(f"NBA summaries: games={len(gdf)} dates={gdf['slate_et'].nunique()} player_rows={len(pdf)}")
    return gdf, pdf


def validate_nba_parse(pdf):
    pq = pickle.load(open(ROOT / "data/nba_1q/player_q1.pkl", "rb"))
    pq["gid"] = pq["game_id"].astype(str)
    pq["pid"] = pq["player_id"].astype(str)
    m = pq.merge(pdf, left_on=["gid", "pid"], right_on=["gid", "player_id"], suffixes=("", "_s"))
    if len(m) == 0:
        return dict(overlap_rows=0)
    ex = 0
    mae = []
    for col_q, col_s in [("points", "q1_pts"), ("rebounds", "q1_reb"), ("assists", "q1_ast")]:
        d = (pd.to_numeric(m[col_q], errors="coerce") - pd.to_numeric(m[col_s], errors="coerce"))
        ex += int((d.abs() < 1e-6).sum())
        mae.append(float(d.abs().mean()))
    return dict(overlap_rows=int(len(m)), exact_checks=int(ex), total_checks=int(3 * len(m)),
                exact_rate=float(ex / max(1, 3 * len(m))), mae_pts_reb_ast=mae)


# ---------------------------------------------------------------------------
# Part C: NBA 1Q Dabble lines (near-zero vig, diagnostic only) + join outcomes
# ---------------------------------------------------------------------------
def build_dabble_panel(gdf, pdf):
    log("building NBA 1Q Dabble paired quotes + joining 2026-27 outcomes")
    rows = []
    for f in sorted(glob.glob(str(ROOT / "data/nba_1q/lines/*.jsonl"))):
        for line in open(f):
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    df = pd.DataFrame(rows)
    df["cap"] = pd.to_datetime(df["captured_at"], utc=True)
    df["st"] = pd.to_datetime(df["start_utc"], utc=True)
    df["lag_min"] = (df["st"] - df["cap"]).dt.total_seconds() / 60.0
    df = df[df["lag_min"] >= 0].copy()
    df["slate_et"] = df["st"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df = df[(df["slate_et"] <= MAX_DATE) & (~df["slate_et"].isin(NOV_EXCL))].copy()
    # latest pregame per (fixture, player, stat, line, side)
    key = ["fixture_id", "player", "stat", "line", "side"]
    s = df.sort_values("cap").drop_duplicates(key, keep="last")
    idx = ["fixture_id", "game", "start_utc", "slate_et", "player", "stat", "line"]
    piv = s.pivot_table(index=idx, columns="side", values=["price", "lag_min"], aggfunc="first").reset_index()
    piv.columns = ["_".join([str(c) for c in col if str(c) != ""]) if isinstance(col, tuple) else col for col in piv.columns]
    piv = piv.rename(columns={"price_over": "price_over", "price_under": "price_under"})
    need = ["price_over", "price_under"]
    for c in need:
        if c not in piv.columns:
            piv[c] = np.nan
    piv = piv.dropna(subset=["price_over", "price_under"]).copy()
    piv["po"] = 1.0 / piv["price_over"].astype(float)
    piv["pu"] = 1.0 / piv["price_under"].astype(float)
    piv["overround"] = piv["po"] + piv["pu"]
    piv["p_devig_over"] = piv["po"] / piv["overround"]
    piv["p_devig_under"] = piv["pu"] / piv["overround"]
    piv["away"] = piv["game"].str.split(" @ ").str[0].str.strip()
    piv["home"] = piv["game"].str.split(" @ ").str[1].str.strip()
    # join games by ET date + away/home display names
    g2 = gdf.copy()
    g2["key"] = g2["slate_et"] + "|" + g2["away_name"].map(norm_name) + "|" + g2["home_name"].map(norm_name)
    piv["key"] = piv["slate_et"] + "|" + piv["away"].map(norm_name) + "|" + piv["home"].map(norm_name)
    gmap = g2.drop_duplicates("key").set_index("key")["gid"].to_dict()
    piv["gid"] = piv["key"].map(gmap)
    match_game = piv["gid"].notna().mean() if len(piv) else 0.0
    piv = piv[piv["gid"].notna()].copy()
    # map player name -> player_id within game from boxscore rows
    p2 = pdf.copy()
    p2["pnorm"] = p2["player_name"].map(norm_name)
    p2 = p2.drop_duplicates(["gid", "pnorm"]).set_index(["gid", "pnorm"])
    piv["pnorm"] = piv["player"].map(norm_name)
    keys = list(zip(piv["gid"], piv["pnorm"]))
    piv["player_id"] = [p2["player_id"].get(k) if k in p2.index else None for k in keys]
    match_player = piv["player_id"].notna().mean() if len(piv) else 0.0
    piv = piv[piv["player_id"].notna()].copy()
    # join outcomes
    pp = pdf[["gid", "player_id", "q1_pts", "q1_reb", "q1_ast", "h1_pts", "h1_reb", "h1_ast",
              "starter", "minutes", "full_pts", "full_reb", "full_ast"]].copy()
    pp["player_id"] = pp["player_id"].astype(str)
    piv["player_id"] = piv["player_id"].astype(str)
    piv = piv.merge(pp, on=["gid", "player_id"], how="left", suffixes=("", "_o"))
    piv["actual"] = np.nan
    for stat in ["points", "rebounds", "assists"]:
        col = {"points": "q1_pts", "rebounds": "q1_reb", "assists": "q1_ast"}[stat]
        mask = piv["stat"] == stat
        piv.loc[mask, "actual"] = pd.to_numeric(piv.loc[mask, col], errors="coerce")
    piv = piv[piv["actual"].notna()].copy()
    piv["push"] = np.isclose(piv["actual"], piv["line"])
    piv = piv[~piv["push"]].copy()
    piv["y_over"] = (piv["actual"] > piv["line"]).astype(int)
    piv["dates"] = piv["slate_et"]
    piv["game_key"] = piv["gid"]
    # locked starter flag using strictly prior history: player_q1 pre-2026-10-20 + summary prior games
    piv = add_asof_starter_flag(piv, pdf)
    log(f"Dabble paired markets={len(piv)} dates={piv['slate_et'].nunique()} game_match={match_game:.3f} player_match={match_player:.3f} overround_med={piv['overround'].median():.4f}")
    return piv, dict(rows_raw=int(len(df)), paired_pre_match=int(len(piv)),
                     game_match_rate=float(match_game), player_match_rate=float(match_player),
                     dates=int(piv["slate_et"].nunique()),
                     overround_median=float(piv["overround"].median()) if len(piv) else None,
                     overround_p10=float(piv["overround"].quantile(0.1)) if len(piv) else None,
                     overround_p90=float(piv["overround"].quantile(0.9)) if len(piv) else None,
                     lag_min_median=float(piv["lag_min_over"].median()) if "lag_min_over" in piv.columns and len(piv) else None)


def add_asof_starter_flag(piv, pdf):
    pq = pickle.load(open(ROOT / "data/nba_1q/player_q1.pkl", "rb"))
    pq["pid"] = pq["player_id"].astype(str)
    pq["d"] = pd.to_datetime(pq["date"]).dt.strftime("%Y-%m-%d")
    hist = pq[["pid", "d", "starter", "q1_minutes"]]
    # summary prior games
    sm = pdf[pdf["did_not_play"] == False][["player_id", "slate_et", "starter", "minutes"]].copy()
    sm = sm.rename(columns={"player_id": "pid", "slate_et": "d"})
    # for each unique (pid, slate_et) from piv, compute prior starter rate and q1 minutes
    pairs = piv[["player_id", "slate_et"]].drop_duplicates().copy()
    out_rate = []
    out_n = []
    out_q1min = []
    for pid, d in zip(pairs["player_id"], pairs["slate_et"]):
        h1 = hist[(hist["pid"] == pid) & (hist["d"] < d)]
        h2 = sm[(sm["pid"] == pid) & (sm["d"] < d)]
        st_vals = list(h1["starter"].astype(float).values) + list(h2["starter"].astype(float).values)
        n_prior = len(st_vals)
        rate = float(np.mean(st_vals)) if n_prior else np.nan
        q1m = float(h1["q1_minutes"].tail(10).mean()) if len(h1) else np.nan
        out_rate.append(rate); out_n.append(n_prior); out_q1min.append(q1m)
    pr = pd.DataFrame(dict(player_id=pairs["player_id"], slate_et=pairs["slate_et"],
                           prior_games=out_n, prior_starter_rate=out_rate, prior_q1_minutes=out_q1min))
    piv = piv.merge(pr, on=["player_id", "slate_et"], how="left")
    piv["locked_starter"] = (piv["prior_games"] >= 5) & (piv["prior_starter_rate"] >= 0.80)
    return piv


# ---------------------------------------------------------------------------
# Part D: NBA Dabble 1Q calibration, templates, mirror, scaling
# ---------------------------------------------------------------------------
def dab_event_metrics(g, B=500):
    if len(g) == 0:
        return None
    y = g["y"].values.astype(float)
    p_imp = g["p_imp"].values.astype(float)
    p_fair = g["p_fair"].values.astype(float)
    p_stress = g["p_stress"].values.astype(float)
    profit_raw = y - p_imp
    profit_stress = y - p_stress
    roi_raw = float(profit_raw.sum() / p_imp.sum())
    roi_stress = float(profit_stress.sum() / p_stress.sum())
    t, pval, D = cluster_t_date(profit_stress, p_stress, g["slate_et"].values)
    ci = date_cluster_roi_boot(profit_stress, p_stress, g["slate_et"].values, B=B)
    return dict(
        n=int(len(g)), dates=int(g["slate_et"].nunique()),
        hit=float(y.mean()), mean_price_imp=float(p_imp.mean()), mean_fair=float(p_fair.mean()),
        mean_stress_price=float(p_stress.mean()),
        hit_minus_fair_pp=float((y.mean() - p_fair.mean()) * 100.0),
        hit_minus_stress_pp=float((y.mean() - p_stress.mean()) * 100.0),
        roi_raw_near_zero_vig=roi_raw, roi_vig45=roi_stress,
        cluster_t_date_vig45=t, p_one_sided=pval,
        ci95_roi_vig45_cluster=ci,
        brier_fair=float(np.mean((p_fair - y) ** 2)))


def analyze_dabble(dab, gdf, pdf):
    log("analyzing Dabble 1Q player quotes (diagnostic only)")
    # long form: over and under sides
    over = dab.copy()
    over["side"] = "over"
    over["y"] = over["y_over"].astype(int)
    over["p_imp"] = over["po"].astype(float)
    over["p_fair"] = over["p_devig_over"].astype(float)
    over["p_stress"] = over["p_fair"] * 1.045
    over["dec_price"] = over["price_over"].astype(float)
    under = dab.copy()
    under["side"] = "under"
    under["y"] = 1 - under["y_over"].astype(int)
    under["p_imp"] = under["pu"].astype(float)
    under["p_fair"] = under["p_devig_under"].astype(float)
    under["p_stress"] = under["p_fair"] * 1.045
    under["dec_price"] = under["price_under"].astype(float)
    long = pd.concat([over, under], ignore_index=True)
    long["p_stress"] = np.minimum(long["p_stress"], 0.999)

    # calibration by stat/line/side (n>=20)
    calib = []
    for gval, g in long.groupby(["stat", "line", "side"]):
        if len(g) < 20:
            continue
        m = dab_event_metrics(g, B=0)
        calib.append(dict(cell="|".join(map(str, gval)), stat=gval[0], line=float(gval[1]), side=gval[2], **m))
    calib.sort(key=lambda r: r["hit_minus_fair_pp"], reverse=True)

    # template rows: early-YES floors and extreme NO ceilings
    templates = []
    floor_specs = [
        ("rebounds", 1.5, "2+ REB"),
        ("rebounds", 0.5, "1+ REB"),
        ("assists", 0.5, "1+ AST"),
        ("points", 3.5, "4+ PTS"),
        ("points", 1.5, "2+ PTS"),
    ]
    for stat, line, label in floor_specs:
        for pop_name, pop_filter in [("locked_starter", long["locked_starter"] == True),
                                     ("all", pd.Series(True, index=long.index))]:
            g = long[(long["stat"] == stat) & np.isclose(long["line"], line) & (long["side"] == "over") & pop_filter]
            if len(g) < 10:
                continue
            m = dab_event_metrics(g, B=500)
            templates.append(dict(template=f"FLOOR|{label}|{pop_name}", kind="YES_FLOOR", stat=stat,
                                  line=line, side="over", population=pop_name, **m))
    # extreme NO ceilings: under side on highest available lines / p_fair>=0.85
    ceiling_specs = [("points", 8.5), ("points", 7.5), ("points", 11.5),
                     ("rebounds", 3.5), ("rebounds", 2.5), ("assists", 2.5), ("assists", 1.5)]
    for stat, line in ceiling_specs:
        for pop_name, pop_filter in [("locked_starter", long["locked_starter"] == True),
                                     ("all", pd.Series(True, index=long.index))]:
            g = long[(long["stat"] == stat) & np.isclose(long["line"], line) & (long["side"] == "under") & pop_filter]
            if len(g) < 10:
                continue
            m = dab_event_metrics(g, B=500)
            templates.append(dict(template=f"CEILING|NO {line+0.5:g}+ {stat.upper()}|{pop_name}", kind="NO_CEILING",
                                  stat=stat, line=line, side="under", population=pop_name, **m))
    # all under sides with fair >= 0.85 (high-prob NO)
    for pop_name, pop_filter in [("locked_starter", long["locked_starter"] == True),
                                 ("all", pd.Series(True, index=long.index))]:
        g = long[(long["side"] == "under") & (long["p_fair"] >= 0.85) & pop_filter]
        if len(g) >= 10:
            m = dab_event_metrics(g, B=500)
            templates.append(dict(template=f"CEILING|under_pfair>=0.85|{pop_name}", kind="NO_CEILING",
                                  stat="all", line=None, side="under", population=pop_name, **m))
    templates.sort(key=lambda r: r["hit_minus_fair_pp"], reverse=True)

    # mirror / inverse: over vs under calibration pooled by stat and by (stat,line)
    mirror = []
    for gval, g in long.groupby(["stat"]):
        rows = {}
        for side in ["over", "under"]:
            sub = g[g["side"] == side]
            if len(sub) >= 20:
                rows[side] = dab_event_metrics(sub, B=0)
        if len(rows) == 2:
            # date-level over-minus-under hit-fair difference
            dd = g.groupby(["slate_et", "side"]).apply(
                lambda x: (x["y"].mean() - x["p_fair"].mean()) * 100.0).unstack()
            dd = dd.dropna()
            if len(dd) >= 2:
                diff = dd["over"] - dd["under"]
                tt = float(diff.mean() / (diff.std(ddof=1) / math.sqrt(len(diff)))) if diff.std(ddof=1) > 0 else 0.0
                pv = float(stats.t.sf(tt, df=len(diff) - 1))
            else:
                tt, pv = 0.0, 1.0
            mirror.append(dict(stat=gval, over_n=rows["over"]["n"], under_n=rows["under"]["n"],
                               over_hit_minus_fair_pp=rows["over"]["hit_minus_fair_pp"],
                               under_hit_minus_fair_pp=rows["under"]["hit_minus_fair_pp"],
                               over_roi_raw=rows["over"]["roi_raw_near_zero_vig"],
                               under_roi_raw=rows["under"]["roi_raw_near_zero_vig"],
                               over_roi_vig45=rows["over"]["roi_vig45"],
                               under_roi_vig45=rows["under"]["roi_vig45"],
                               delta_hit_fair_over_minus_under_pp=float(diff.mean()) if len(dd) >= 2 else None,
                               cluster_t_date=tt, p_one_sided=pv))
    mirror.sort(key=lambda r: r["delta_hit_fair_over_minus_under_pp"] if r["delta_hit_fair_over_minus_under_pp"] is not None else -999, reverse=True)

    # Book shortcut diagnostic: empirical Q1 vs 0.25x linear scaling vs market de-vig
    shortcuts = []
    for stat, fullcol in [("points", "full_pts"), ("rebounds", "full_reb"), ("assists", "full_ast")]:
        sub = long[(long["stat"] == stat) & long[fullcol].notna()].copy()
        if len(sub) == 0:
            continue
        # scaled outcome indicator: 0.25 * full-game actual > line
        sub["scaled_lin_y"] = (0.25 * pd.to_numeric(sub[fullcol], errors="coerce") > sub["line"]).astype(float)
        for side, g in sub.groupby("side"):
            if len(g) < 20:
                continue
            emp = float(g["y"].mean())
            fair = float(g["p_fair"].mean())
            lin = float(g["scaled_lin_y"].mean())
            shortcuts.append(dict(stat=stat, side=side, n=int(len(g)),
                                  empirical_hit=emp, market_fair=fair, scaled_0p25_hit=lin,
                                  market_minus_scaled_pp=float((fair - lin) * 100.0),
                                  empirical_minus_scaled_pp=float((emp - lin) * 100.0),
                                  empirical_minus_market_pp=float((emp - fair) * 100.0)))
    # kickoff / matchup coverage
    coverage = dict(
        paired_markets=int(len(dab)), dates=int(dab["slate_et"].nunique()),
        games=int(dab["gid"].nunique()),
        locked_starter_markets=int(dab["locked_starter"].sum()),
        stats={k: int(v) for k, v in dab["stat"].value_counts().items()},
        overround_median=float(dab["overround"].median()),
        overround_p10=float(dab["overround"].quantile(0.10)),
        overround_p90=float(dab["overround"].quantile(0.90)),
        capture_lag_min_median=float(dab["lag_min_over"].median()) if "lag_min_over" in dab.columns else None)
    return dict(coverage=coverage, calibration=calib[:40], templates=templates,
                mirror=mirror, shortcuts=shortcuts)


def historical_player_q1_base_rates():
    log("computing historical NBA Q1 base rates + 0.25x scaling tail error")
    pq = pickle.load(open(ROOT / "data/nba_1q/player_q1.pkl", "rb"))
    pq = pq[pq["valid_game"] == True].copy()
    pq["d"] = pd.to_datetime(pq["date"])
    def season_of(d):
        if d < pd.Timestamp("2024-07-01"):
            return "2023-24"
        if d < pd.Timestamp("2025-07-01"):
            return "2024-25"
        if d < pd.Timestamp("2026-07-01"):
            return "2025-26"
        return "2026-27"
    pq["season"] = pq["d"].map(season_of)
    pq["slate_et"] = pq["d"].dt.strftime("%Y-%m-%d")
    pq = pq[(pq["slate_et"] <= MAX_DATE) & (~pq["slate_et"].isin(NOV_EXCL))]
    subsets = {
        "all_valid": pq,
        "locked_starters": pq[(pq["starter"] == 1) & (pq["q1_minutes"] >= 4.0)],
        "starters": pq[pq["starter"] == 1],
    }
    base = []
    line_sets = {
        "points": [0.5, 1.5, 2.5, 3.5, 4.5, 7.5, 9.5, 14.5, 19.5],
        "rebounds": [0.5, 1.5, 2.5, 3.5, 4.5, 9.5, 11.5],
        "assists": [0.5, 1.5, 2.5, 3.5, 4.5],
    }
    colmap = {"points": "points", "rebounds": "rebounds", "assists": "assists"}
    for pop_name, sub in subsets.items():
        for stat, lines in line_sets.items():
            col = colmap[stat]
            v = pd.to_numeric(sub[col], errors="coerce").values
            for line in lines:
                hit_over = float(np.mean(v > line))
                k = int(np.sum(v > line)); n = int(len(v))
                rec = dict(population=pop_name, stat=stat, line=line, n=n,
                           hit_over=hit_over, hit_under=1.0 - hit_over,
                           wilson95_over=wilson_ci(k, n),
                           by_season={s: float(np.mean(pd.to_numeric(sub.loc[sub["season"] == s, col], errors="coerce").values > line))
                                      if (sub["season"] == s).any() else None for s in ["2023-24", "2024-25", "2025-26", "2026-27"]})
                base.append(rec)
    # scaling analysis (merge full-game assists from player_features)
    pf = pickle.load(open(ROOT / "data/nba_factors/player_features.pkl", "rb"))
    pf["gid_s"] = pf["gid"].astype(str)
    pf["pid_s"] = pf["pid"].astype(str)
    pq["gid_s"] = pq["game_id"].astype(str)
    pq["pid_s"] = pq["player_id"].astype(str)
    mg = pq.merge(pf[["gid_s", "pid_s", "ast", "min"]].drop_duplicates(["gid_s", "pid_s"]),
                  on=["gid_s", "pid_s"], how="left")
    scale_subsets = {"all_valid": mg, "locked_starters": mg[(mg["starter"] == 1) & (mg["q1_minutes"] >= 4.0)]}
    scaling = {}
    for pop_name, sub in scale_subsets.items():
        out = {}
        for stat, qcol, fcol in [("points", "points", "full_points"),
                                 ("rebounds", "rebounds", "full_rebounds"),
                                 ("assists", "assists", "ast")]:
            s = sub[[qcol, fcol]].apply(pd.to_numeric, errors="coerce").dropna()
            q = s[qcol].values.astype(float); f = s[fcol].values.astype(float)
            mu_q, sd_q = float(q.mean()), float(q.std(ddof=1))
            mu_f, sd_f = float(f.mean()), float(f.std(ddof=1))
            thresholds = line_sets[stat]
            trows = []
            for line in thresholds:
                emp = float(np.mean(q > line))
                lin_emp = float(np.mean(0.25 * f > line))
                norm_lin = float(1.0 - stats.norm.cdf((line - 0.25 * mu_f) / max(1e-9, 0.25 * sd_f)))
                norm_sqrt = float(1.0 - stats.norm.cdf((line - 0.25 * mu_f) / max(1e-9, 0.5 * sd_f)))
                trows.append(dict(line=line, empirical=emp, linear_0p25_empirical=lin_emp,
                                  linear_0p25_normal=norm_lin, sqrt_t_normal=norm_sqrt,
                                  tail_err_linear_pp=float((emp - lin_emp) * 100.0),
                                  tail_err_normal_linear_pp=float((emp - norm_lin) * 100.0),
                                  tail_err_sqrt_t_pp=float((emp - norm_sqrt) * 100.0)))
            qs = [0.50, 0.75, 0.90, 0.95, 0.99]
            q_emp = {str(x): float(np.quantile(q, x)) for x in qs}
            q_lin = {str(x): float(np.quantile(0.25 * f, x)) for x in qs}
            out[stat] = dict(n=int(len(s)), mean_q1=mu_q, sd_q1=sd_q,
                             mean_fg=mu_f, sd_fg=sd_f, mean_ratio=mu_q / mu_f if mu_f else None,
                             sd_ratio=sd_q / sd_f if sd_f else None,
                             sd_ratio_vs_linear_0p25=(sd_q / sd_f) / 0.25 if sd_f else None,
                             sd_ratio_vs_sqrt_t=(sd_q / sd_f) / 0.5 if sd_f else None,
                             p_q1_zero=float(np.mean(q <= 0.0)),
                             p_linear_0p25_lt_1=float(np.mean(0.25 * f < 1.0)),
                             zero_inflation_err_pp=float((np.mean(q <= 0.0) - np.mean(0.25 * f < 1.0)) * 100.0),
                             quantiles_q1=q_emp, quantiles_linear_0p25=q_lin, thresholds=trows)
        scaling[pop_name] = out
    return dict(coverage=dict(valid_player_games=int(len(pq)), seasons={k: int(v) for k, v in pq["season"].value_counts().items()},
                              dates=int(pq["slate_et"].nunique()), locked_starters=int(((pq["starter"] == 1) & (pq["q1_minutes"] >= 4)).sum())),
                base_rates=base, scaling=scaling)


def nba_1h_player_analysis(pdf):
    log("computing 2026-27 NBA 1H player base rates + 0.5x scaling tail error")
    df = pdf.copy()
    df["d"] = df["slate_et"]
    # as-of starter rate from summary prior games + player_q1 history
    pq = pickle.load(open(ROOT / "data/nba_1q/player_q1.pkl", "rb"))
    pq["pid"] = pq["player_id"].astype(str)
    pq["d"] = pd.to_datetime(pq["date"]).dt.strftime("%Y-%m-%d")
    hist = pq[["pid", "d", "starter", "q1_minutes"]]
    sm = df[~df["did_not_play"]][["player_id", "slate_et", "starter", "minutes"]].rename(columns={"player_id": "pid", "slate_et": "d"})
    pairs = df[["player_id", "slate_et"]].drop_duplicates()
    rates, ns, q1m = [], [], []
    for pid, d in zip(pairs["player_id"], pairs["slate_et"]):
        h1 = hist[(hist["pid"] == pid) & (hist["d"] < d)]
        h2 = sm[(sm["pid"] == pid) & (sm["d"] < d)]
        vals = list(h1["starter"].astype(float).values) + list(h2["starter"].astype(float).values)
        rates.append(float(np.mean(vals)) if vals else np.nan)
        ns.append(len(vals))
        q1m.append(float(h1["q1_minutes"].tail(10).mean()) if len(h1) else np.nan)
    pr = pd.DataFrame(dict(player_id=pairs["player_id"], slate_et=pairs["slate_et"],
                           prior_games=ns, prior_starter_rate=rates, prior_q1_minutes=q1m))
    df = df.merge(pr, on=["player_id", "slate_et"], how="left")
    df["locked_starter"] = (df["prior_games"] >= 5) & (df["prior_starter_rate"] >= 0.80)
    valid = df[(~df["did_not_play"]) & (pd.to_numeric(df["minutes"], errors="coerce") > 0)].copy()
    valid = valid[(valid["slate_et"] <= MAX_DATE) & (~valid["slate_et"].isin(NOV_EXCL))]
    base = []
    specs = [("points", "h1_pts", 3.5, "4+ PTS"), ("points", "h1_pts", 9.5, "10+ PTS"),
             ("points", "h1_pts", 14.5, "15+ PTS"), ("points", "h1_pts", 19.5, "20+ PTS"),
             ("rebounds", "h1_reb", 1.5, "2+ REB"), ("rebounds", "h1_reb", 4.5, "5+ REB"),
             ("rebounds", "h1_reb", 9.5, "10+ REB"), ("assists", "h1_ast", 0.5, "1+ AST"),
             ("assists", "h1_ast", 2.5, "3+ AST"), ("assists", "h1_ast", 4.5, "5+ AST")]
    for pop_name, sub in [("locked_starter", valid[valid["locked_starter"]]), ("all", valid)]:
        for stat, col, line, label in specs:
            v = pd.to_numeric(sub[col], errors="coerce").values
            k = int(np.sum(v > line)); n = int(len(v))
            base.append(dict(population=pop_name, stat=stat, line=line, label=label, n=n,
                             hit_over=float(np.mean(v > line)) if n else None,
                             hit_under=float(np.mean(v <= line)) if n else None,
                             wilson95_over=wilson_ci(k, n),
                             dates=int(sub["slate_et"].nunique())))
    # scaling: 1H vs 0.5x full-game
    scaling = {}
    for pop_name, sub in [("locked_starter", valid[valid["locked_starter"]]), ("all", valid)]:
        out = {}
        for stat, hcol, fcol in [("points", "h1_pts", "full_pts"), ("rebounds", "h1_reb", "full_reb"), ("assists", "h1_ast", "full_ast")]:
            s = sub[[hcol, fcol]].apply(pd.to_numeric, errors="coerce").dropna()
            h = s[hcol].values.astype(float); f = s[fcol].values.astype(float)
            mu_h, sd_h = float(h.mean()), float(h.std(ddof=1))
            mu_f, sd_f = float(f.mean()), float(f.std(ddof=1))
            lines = {"points": [3.5, 4.5, 9.5, 14.5, 19.5], "rebounds": [1.5, 2.5, 3.5, 4.5, 9.5],
                     "assists": [0.5, 1.5, 2.5, 4.5]}[stat]
            trows = []
            for line in lines:
                emp = float(np.mean(h > line))
                lin_emp = float(np.mean(0.5 * f > line))
                norm_lin = float(1.0 - stats.norm.cdf((line - 0.5 * mu_f) / max(1e-9, 0.5 * sd_f)))
                norm_sqrt = float(1.0 - stats.norm.cdf((line - 0.5 * mu_f) / max(1e-9, (0.5 ** 0.5) * sd_f)))
                trows.append(dict(line=line, empirical=emp, linear_0p5_empirical=lin_emp,
                                  linear_0p5_normal=norm_lin, sqrt_t_normal=norm_sqrt,
                                  tail_err_linear_pp=float((emp - lin_emp) * 100.0),
                                  tail_err_normal_linear_pp=float((emp - norm_lin) * 100.0),
                                  tail_err_sqrt_t_pp=float((emp - norm_sqrt) * 100.0)))
            out[stat] = dict(n=int(len(s)), mean_h1=mu_h, sd_h1=sd_h, mean_fg=mu_f, sd_fg=sd_f,
                             mean_ratio=mu_h / mu_f if mu_f else None, sd_ratio=sd_h / sd_f if sd_f else None,
                             p_h1_zero=float(np.mean(h <= 0.0)), p_linear_0p5_lt_1=float(np.mean(0.5 * f < 1.0)),
                             zero_inflation_err_pp=float((np.mean(h <= 0.0) - np.mean(0.5 * f < 1.0)) * 100.0),
                             thresholds=trows)
        scaling[pop_name] = out
    return dict(coverage=dict(games=int(valid["gid"].nunique()), dates=int(valid["slate_et"].nunique()),
                              player_games=int(len(valid)), locked_starter_player_games=int(valid["locked_starter"].sum())),
                base_rates=base, scaling=scaling)


# ---------------------------------------------------------------------------
# Part E: Team-period distribution scaling + other-sport audits
# ---------------------------------------------------------------------------
def dist_scaling(h, f, t, thresholds):
    h = np.asarray(h, float); f = np.asarray(f, float)
    ok = np.isfinite(h) & np.isfinite(f)
    h, f = h[ok], f[ok]
    if len(h) < 20:
        return None
    mu_h, sd_h = float(h.mean()), float(h.std(ddof=1))
    mu_f, sd_f = float(f.mean()), float(f.std(ddof=1))
    trows = []
    for line in thresholds:
        emp = float(np.mean(h > line))
        lin_emp = float(np.mean(t * f > line))
        norm_lin = float(1.0 - stats.norm.cdf((line - t * mu_f) / max(1e-9, t * sd_f)))
        norm_sqrt = float(1.0 - stats.norm.cdf((line - t * mu_f) / max(1e-9, math.sqrt(t) * sd_f)))
        trows.append(dict(line=float(line), empirical_p_over=emp, linear_empirical_p_over=lin_emp,
                          linear_normal_p_over=norm_lin, sqrt_t_normal_p_over=norm_sqrt,
                          tail_err_linear_pp=float((emp - lin_emp) * 100.0),
                          tail_err_normal_linear_pp=float((emp - norm_lin) * 100.0),
                          tail_err_sqrt_t_pp=float((emp - norm_sqrt) * 100.0)))
    qs = [0.50, 0.75, 0.90, 0.95, 0.99]
    return dict(n=int(len(h)), t=float(t), mean_early=mu_h, sd_early=sd_h, mean_full=mu_f, sd_full=sd_f,
                mean_ratio=mu_h / mu_f if mu_f else None, sd_ratio=sd_h / sd_f if sd_f else None,
                sd_ratio_vs_linear=(sd_h / sd_f) / t if sd_f else None,
                sd_ratio_vs_sqrt_t=(sd_h / sd_f) / math.sqrt(t) if sd_f else None,
                p_early_zero_or_low=float(np.mean(h <= 0.0)),
                quantiles_early={str(x): float(np.quantile(h, x)) for x in qs},
                quantiles_linear={str(x): float(np.quantile(t * f, x)) for x in qs},
                thresholds=trows)


def part_ncaab():
    log("auditing NCAAB 1H: Kalshi 1H snapshots + games.parquet half-score scaling")
    # Kalshi NCAAB 1H coverage audit
    kfiles = sorted(glob.glob(str(ROOT / "data/cbb/kalshi/KXNCAAMB1H-*.json")))
    ev = set(); n_mkts = 0; res = Counter(); quote_rows = 0
    for f in kfiles:
        try:
            j = json.load(open(f))
        except Exception:
            continue
        for m in (j.get("response", {}) or {}).get("markets", []) or []:
            n_mkts += 1
            ev.add(m.get("event_ticker"))
            res[str(m.get("result") or "")] += 1
            if m.get("yes_bid") or m.get("yes_ask") or m.get("no_bid") or m.get("no_ask"):
                quote_rows += 1
    kalshi_cov = dict(files=len(kfiles), events=len(ev), markets=n_mkts, settled_results=dict(res),
                      market_rows_with_quote=quote_rows,
                      gate_n_ge_50=False, note="18 events only; insufficient for formal n>=50/15-date Kalshi test")
    # games.parquet half-score scaling
    g = pd.read_parquet(ROOT / "data/cbb/games.parquet")
    g = g[(g["final"] == True) & g["home_h1"].notna() & g["away_h1"].notna() &
          g["home_score"].notna() & g["away_score"].notna()].copy()
    g["start_et_date"] = pd.to_datetime(g["start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    g = g[(g["start_et_date"] <= MAX_DATE) & (~g["start_et_date"].isin(NOV_EXCL))].copy()
    g["h1_total"] = g["home_h1"] + g["away_h1"]
    g["fg_total"] = g["home_score"] + g["away_score"]
    g["h1_margin"] = g["home_h1"] - g["away_h1"]
    g["fg_margin"] = g["home_score"] - g["away_score"]
    g["h1_home"] = g["home_h1"]; g["fg_home"] = g["home_score"]
    total_scaling = dist_scaling(g["h1_total"], g["fg_total"], 0.5,
                                 [55.5, 60.5, 65.5, 70.5, 75.5, 80.5])
    margin_scaling = dist_scaling(g["h1_margin"], g["fg_margin"], 0.5,
                                  [2.5, 4.5, 6.5, 8.5, 10.5])
    home_scaling = dist_scaling(g["h1_home"], g["fg_home"], 0.5,
                                [25.5, 30.5, 35.5, 40.5, 45.5])
    by_season = {}
    for s, sub in g.groupby("season"):
        by_season[str(int(s))] = dict(games=int(len(sub)), mean_h1_total=float(sub["h1_total"].mean()),
                                      mean_fg_total=float(sub["fg_total"].mean()),
                                      sd_ratio=float(sub["h1_total"].std(ddof=1) / sub["fg_total"].std(ddof=1)),
                                      mean_ratio=float(sub["h1_total"].mean() / sub["fg_total"].mean()))
    # tempo quartile sensitivity
    tempo_q = {}
    if "tempo" in g.columns and g["tempo"].notna().sum() > 100:
        g["tempo_q"] = pd.qcut(g["tempo"], 4, labels=["Q1", "Q2", "Q3", "Q4"], duplicates="drop")
        for q, sub in g.groupby("tempo_q", observed=True):
            st = dist_scaling(sub["h1_total"], sub["fg_total"], 0.5, [60.5, 65.5, 70.5])
            if st:
                tempo_q[str(q)] = dict(n=st["n"], mean_ratio=st["mean_ratio"], sd_ratio=st["sd_ratio"],
                                       tail_err_70p5_pp=st["thresholds"][2]["tail_err_linear_pp"])
    return dict(kalshi_1h_coverage=kalshi_cov,
                coverage=dict(games=int(len(g)), dates=int(g["start_et_date"].nunique()),
                              seasons={str(k): int(v) for k, v in g["season"].value_counts().sort_index().items()},
                              date_min=str(g["start_et_date"].min()), date_max=str(g["start_et_date"].max())),
                total_scaling=total_scaling, margin_scaling=margin_scaling,
                home_team_scaling=home_scaling, by_season=by_season, tempo_quartiles=tempo_q)


def part_ncaaf():
    log("auditing NCAAF 1Q/1H team linescores + scaling")
    rows = []
    files = [f for f in glob.glob(str(ROOT / "data/raw/cfb/summary/*.json")) if "receipt" not in f]
    for f in files:
        try:
            j = json.load(open(f))
            comp = j["header"]["competitions"][0]
        except Exception:
            continue
        try:
            slate = pd.to_datetime(comp.get("date"), utc=True).tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            continue
        if slate > MAX_DATE or slate in NOV_EXCL:
            continue
        teams = {}
        for c in comp.get("competitors", []):
            ls = c.get("linescores", []) or []
            q = []
            for x in ls:
                try:
                    q.append(float(x.get("displayValue")))
                except Exception:
                    q.append(np.nan)
            while len(q) < 4:
                q.append(np.nan)
            sc = pd.to_numeric(c.get("score"), errors="coerce")
            teams[c.get("homeAway")] = dict(q1=q[0], q2=q[1], q3=q[2], q4=q[3], score=(float(sc) if pd.notna(sc) else np.nan))
        a = teams.get("away", {}); h = teams.get("home", {})
        if any(pd.isna(h.get(k)) for k in ("q1", "q2", "score")) or any(pd.isna(a.get(k)) for k in ("q1", "q2", "score")):
            continue
        q1_total = float(h["q1"] + a["q1"])
        h1_total = float(h["q1"] + h["q2"] + a["q1"] + a["q2"])
        fg_total = float(h["score"] + a["score"])
        rows.append(dict(gid=Path(f).stem, slate_et=slate, q1_total=q1_total, h1_total=h1_total,
                         fg_total=fg_total, q1_margin=float(h["q1"] - a["q1"]),
                         h1_margin=float(h["q1"] + h["q2"] - a["q1"] - a["q2"]),
                         fg_margin=float(h["score"] - a["score"])))
    df = pd.DataFrame(rows)
    q1_scale = dist_scaling(df["q1_total"], df["fg_total"], 0.25, [3.5, 7.5, 10.5, 14.5, 17.5]) if len(df) else None
    h1_scale = dist_scaling(df["h1_total"], df["fg_total"], 0.50, [14.5, 20.5, 24.5, 28.5, 34.5]) if len(df) else None
    margin_scale = dist_scaling(df["h1_margin"], df["fg_margin"], 0.50, [3.5, 5.5, 7.5, 10.5]) if len(df) else None
    # price audit: ncaaf event_odds markets are full-game only
    mk = set()
    for f in glob.glob(str(ROOT / "data/odds_api_historical/event_odds/sport=ncaaf/kind=close/*.parquet")):
        try:
            mk |= set(pd.read_parquet(f, columns=["market"])["market"].dropna().unique())
        except Exception:
            pass
    early_mk = [m for m in mk if any(k in m for k in ["_h1", "_q1", "first_half", "1st_half", "quarter"])]
    return dict(coverage=dict(games=int(len(df)), dates=int(df["slate_et"].nunique()) if len(df) else 0,
                              date_min=str(df["slate_et"].min()) if len(df) else None,
                              date_max=str(df["slate_et"].max()) if len(df) else None,
                              event_odds_markets=sorted(mk), early_period_price_markets=early_mk,
                              price_gate=False, note="no early-period prices in local exports; team scaling diagnostic only"),
                q1_total_scaling=q1_scale, h1_total_scaling=h1_scale, h1_margin_scaling=margin_scale)


def part_nfl_mlb_nhl_audit(period_panel):
    log("auditing NFL / MLB / NHL early-resolution data availability")
    # NFL
    nfl = pd.read_csv(ROOT / "data/raw/nfl_games.csv", usecols=lambda c: c in ["game_id", "season", "week", "gameday", "home_score", "away_score", "total_line"])
    nfl_mk = set()
    for f in glob.glob(str(ROOT / "data/odds_api_historical/event_odds/sport=nfl/kind=close/*.parquet")):
        try:
            nfl_mk |= set(pd.read_parquet(f, columns=["market"])["market"].dropna().unique())
        except Exception:
            pass
    nfl_early = [m for m in nfl_mk if any(k in m for k in ["_h1", "_q1", "first_half", "quarter"])]
    nfl_out = dict(games=int(len(nfl)), seasons=sorted(nfl["season"].dropna().astype(int).unique().tolist())[:10],
                   quarter_scores_in_games_csv=False, pbp_team_csv_columns=pd.read_csv(ROOT / "data/raw/nfl_v2/v3/pbp_seasons/pbp_teams_2026.csv", nrows=1).columns.tolist(),
                   event_odds_markets=sorted(nfl_mk), early_period_price_markets=nfl_early,
                   early_outcomes_available=False, price_gate=False,
                   note="no local NFL quarter/half player/team outcomes or early-period prices")
    # MLB
    mlb_files = glob.glob(str(ROOT / "data/odds_api_historical/afl18_unseen/MLB_*.json.gz"))
    mlb_dates = sorted({Path(f).name.split("_")[1] for f in mlb_files if "_" in Path(f).name})
    mlb_spec = [p for p in glob.glob(str(ROOT / "research/mlb_specialist/data/*")) if os.path.isfile(p) or os.listdir(p)]
    mlb_out = dict(sample_game_odds_files=len(mlb_files), sample_dates=[mlb_dates[0], mlb_dates[-1]] if mlb_dates else [],
                   local_mlb_outcomes_or_boxes=len(mlb_spec), early_period_price_markets=[],
                   early_outcomes_available=False, price_gate=False,
                   note="no local MLB box/period outcomes or early-period period quotes; DATA_GATE")
    # NHL
    nhl_box_files = sorted(glob.glob(str(ROOT / "data/raw/nhl_box/*.json")))
    fg_totals = []
    for f in nhl_box_files:
        try:
            j = json.load(open(f))
            hs = j["homeTeam"].get("score"); as_ = j["awayTeam"].get("score")
            if hs is not None and as_ is not None:
                fg_totals.append(float(hs) + float(as_))
        except Exception:
            continue
    fg_totals = np.array(fg_totals)
    nhl_cdf = period_panel.get("nhl_1p_total_cdf", [])
    # Compare 1P CDF to 1/3 linear scaling of full-game total distribution
    nhl_scale_rows = []
    if len(fg_totals) > 20:
        for row in nhl_cdf:
            s = row["strike"]; emp = row["empirical_p_over"]
            lin = float(np.mean(fg_totals > 3.0 * s))
            mu = float(fg_totals.mean()); sd = float(fg_totals.std(ddof=1))
            norm_lin = float(1.0 - stats.norm.cdf((s - (1.0 / 3.0) * mu) / max(1e-9, (1.0 / 3.0) * sd)))
            norm_sqrt = float(1.0 - stats.norm.cdf((s - (1.0 / 3.0) * mu) / max(1e-9, math.sqrt(1.0 / 3.0) * sd)))
            nhl_scale_rows.append(dict(strike=s, games_kalshi=row["games"], empirical_p_over=emp,
                                       linear_empirical_p_over=lin, linear_normal_p_over=norm_lin,
                                       sqrt_t_normal_p_over=norm_sqrt,
                                       tail_err_linear_pp=float((emp - lin) * 100.0),
                                       tail_err_sqrt_t_pp=float((emp - norm_sqrt) * 100.0)))
    nhl_out = dict(box_files=len(nhl_box_files), full_game_total_files=int(len(fg_totals)),
                   full_game_total_mean=float(fg_totals.mean()) if len(fg_totals) else None,
                   full_game_total_sd=float(fg_totals.std(ddof=1)) if len(fg_totals) > 1 else None,
                   complete_stats_new_summary_files=len(glob.glob(str(ROOT / "data/raw/nhl_v2/complete_stats/new_summary_*.json"))),
                   p1_player_outcomes_available=False, kalshi_1p_total_strikes=sorted([r["strike"] for r in nhl_cdf]),
                   kalshi_1p_total_cdf=nhl_cdf, p1_scaling_vs_full= nhl_scale_rows,
                   price_gate_team=True, price_gate_player=False,
                   note="1P team markets real-ask testable; 1P player SOG/goals/points outcomes unavailable; no 3.5 strike in Kalshi 1P total ladder")
    return dict(nfl=nfl_out, mlb=mlb_out, nhl=nhl_out)


def part_nba_team_scaling(gdf, pdf):
    log("computing NBA team 1Q/1H scaling (player_q1 sums + summaries)")
    pq = pickle.load(open(ROOT / "data/nba_1q/player_q1.pkl", "rb"))
    pq = pq[pq["valid_game"] == True]
    tg = pq.groupby("game_id").agg(q1_total=("points", "sum"), fg_total=("full_points", "sum")).reset_index()
    q1_team_scale = dist_scaling(tg["q1_total"], tg["fg_total"], 0.25, [39.5, 44.5, 49.5, 54.5, 59.5, 64.5])
    tg["gid"] = tg["game_id"].astype(str)
    sg = gdf.copy()
    sg["q1_total"] = pd.to_numeric(sg["q1_home"], errors="coerce") + pd.to_numeric(sg["q1_away"], errors="coerce")
    sg["h1_total"] = pd.to_numeric(sg["h1_home"], errors="coerce") + pd.to_numeric(sg["h1_away"], errors="coerce")
    sg["fg_total"] = pd.to_numeric(sg["final_home"], errors="coerce") + pd.to_numeric(sg["final_away"], errors="coerce")
    sg = sg.dropna(subset=["q1_total", "h1_total", "fg_total"])
    h1_team_scale = dist_scaling(sg["h1_total"], sg["fg_total"], 0.50, [89.5, 99.5, 109.5, 119.5, 129.5, 139.5])
    q1_sum_scale = dist_scaling(sg["q1_total"], sg["fg_total"], 0.25, [39.5, 44.5, 49.5, 54.5, 59.5, 64.5])
    ov = sg.merge(tg[['gid', 'q1_total']], on='gid', suffixes=('', '_pq'))
    val = dict(overlap_games=int(len(ov)),
               q1_sum_exact_rate=float((ov['q1_total'] == ov['q1_total_pq']).mean()) if len(ov) else None)
    return dict(player_q1_team_total_scaling=q1_team_scale,
                summary_1h_team_total_scaling=h1_team_scale,
                summary_1q_team_total_scaling=q1_sum_scale,
                validation_q1_sums_vs_plays=val,
                coverage=dict(hist_games=int(len(tg)), hist_dates=int(pd.to_datetime(pq['date']).dt.strftime('%Y-%m-%d').nunique()),
                              summary_games=int(len(sg)), summary_dates=int(sg['slate_et'].nunique())))


def vertical_sim(period_panel):
    log("running vertical stack / live cash-out parametric simulation")
    # representative empirical early legs from real-ask formal cells
    cells = {r["cell"]: r for r in period_panel["formal_cells"]}
    archetypes = []
    for name in ["NBA|1H|TEAMTOTAL|YES|85-90", "NBA|1Q|TOTAL|NO|80-85", "NBA|1H|TOTAL|NO|85-90"]:
        if name in cells:
            r = cells[name]
            archetypes.append(dict(cell=name, n=r["n"], hit=r["hit"], price=r["mean_price"],
                                   fee=r["mean_fee"], hit_minus_price_pp=r["hit_minus_price_pp"],
                                   roi_post_fee=r["roi_post_fee"], cluster_t=r["cluster_t_date"]))
    # analytic + Monte Carlo for target multiples
    rng = np.random.default_rng(SEED)
    h_cut = 0.10
    p_e_price = 0.88
    rows = []
    B = 20000
    for M in [50, 100, 200, 500, 1000]:
        n_total = 10
        for n_e in [0, 1, 2]:
            n_late = n_total - n_e
            p_l_price = (1.0 / M / (p_e_price ** n_e)) ** (1.0 / n_late) if n_e else (1.0 / M) ** (1.0 / n_total)
            if p_l_price >= 1.0 or p_l_price <= 0.0:
                continue
            p_e_fair = 1.0 if n_e == 0 else p_e_price
            # scenario deltas: fair (0) and observed best-cell residual after fee (approx +2.6pp)
            for scen_name, delta in [("fair", 0.0), ("observed_cell_residual", 0.026)]:
                p_e_win = min(0.999, p_e_fair + delta) if n_e else 1.0
                # MC independent legs
                early_win = rng.random((B, n_e)) < p_e_win if n_e else np.ones((B, 0), dtype=bool)
                late_win = rng.random((B, n_late)) < p_l_price
                all_early = early_win.all(axis=1) if n_e else np.ones(B, dtype=bool)
                all_win = all_early & late_win.all(axis=1)
                p_alive = float(all_early.mean())
                p_joint = float(all_win.mean())
                hold_pay = np.where(all_win, M, 0.0)
                # cash-out at halftime when alive: quote = (1-h)*M*P(late all | forward fair p_l_price)
                quote_alive = (1.0 - h_cut) * M * (p_l_price ** n_late)
                cash_pay = np.where(all_early, quote_alive, 0.0)
                e_hold = float(hold_pay.mean()); v_hold = float(hold_pay.var())
                e_cash = float(cash_pay.mean()); v_cash = float(cash_pay.var())
                rows.append(dict(M=M, n_early=n_e, n_late=n_late, p_late=p_l_price,
                                 scenario=scen_name, p_early_win=p_e_win if n_e else None,
                                 p_alive_halftime=p_alive, p_joint_win=p_joint,
                                 ev_hold=e_hold, var_hold=v_hold, sd_hold=math.sqrt(v_hold),
                                 ev_cashout_when_alive=e_cash, var_cashout_when_alive=v_cash,
                                 sd_cashout_when_alive=math.sqrt(v_cash),
                                 cashout_quote_if_alive=quote_alive,
                                 cashout_ev_haircut_pp=float((e_cash - e_hold) * 100.0)))
    # 5-ticket ladder portfolio variance (M=50,100,200,500,1000), independent tickets
    ladder_M = [50, 100, 200, 500, 1000]
    port = {}
    for n_e in [0, 2]:
        for scen_name, delta in [("fair", 0.0), ("observed_cell_residual", 0.026)]:
            sub = [r for r in rows if r["n_early"] == n_e and r["scenario"] == scen_name]
            var_hold = float(sum(r["var_hold"] for r in sub))
            var_cash = float(sum(r["var_cashout_when_alive"] for r in sub))
            port[f"n_early={n_e}|{scen_name}"] = dict(n_tickets=len(sub), var_portfolio_hold=var_hold,
                                                      sd_portfolio_hold=math.sqrt(var_hold),
                                                      var_portfolio_cashout_when_alive=var_cash,
                                                      sd_portfolio_cashout_when_alive=math.sqrt(var_cash),
                                                      mean_p_alive=float(np.mean([r["p_alive_halftime"] for r in sub])) if sub else None)
    # Gaussian-copula correlation sensitivity for same-game early/late pairs (rho 0 vs 0.30)
    corr = []
    for rho in [0.0, 0.30]:
        for n_e in [1, 2]:
            M = 200.0; n_total = 10; n_late = n_total - n_e
            p_l = (1.0 / M / (p_e_price ** n_e)) ** (1.0 / n_late)
            cov = np.array([[1.0, rho], [rho, 1.0]])
            Lch = np.linalg.cholesky(cov)
            z = rng.standard_normal((B, n_e, 2)) @ Lch.T
            ze = z[:, :, 0]; zl = z[:, :, 1]
            pe = stats.norm.cdf(ze) < p_e_price
            pl = stats.norm.cdf(zl) < p_l
            early_ok = pe.all(axis=1)
            late_ok = pl.all(axis=1)
            other_late = rng.random((B, n_late - n_e)) < p_l
            all_late_ok = late_ok & other_late.all(axis=1)
            p_alive = float(early_ok.mean()); p_joint = float((early_ok & all_late_ok).mean())
            cond_late = float(all_late_ok[early_ok].mean()) if early_ok.any() else 0.0
            quote_cond = (1.0 - h_cut) * M * cond_late
            corr.append(dict(rho=rho, n_early=n_e, M=M, p_early_price=p_e_price, p_late=p_l,
                             p_alive=p_alive, p_joint=p_joint, cond_late_given_early=cond_late,
                             fair_cashout_quote_cond=quote_cond,
                             unconditional_ev_hold=float(M * p_joint),
                             expected_cashout_unconditional=float(p_alive * quote_cond)))
    return dict(archetypes=archetypes, haircut=h_cut, p_early_price=p_e_price,
                rows=rows, ladder_portfolio=port, copula_sensitivity=corr,
                note="parametric model; no live cash-out quote feed; no maker/liquidity claim; scenario residual is illustrative only")


def pct(x, d=2):
    if x is None:
        return "-"
    try:
        return f"{float(x)*100:.{d}f}%"
    except Exception:
        return "-"


def num(x, d=3):
    if x is None:
        return "-"
    try:
        return f"{float(x):.{d}f}"
    except Exception:
        return "-"


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def write_report(out):
    pp = out["period_panel"]
    dab = out["nba_dabble_1q"]
    hist = out["nba_historical_q1"]
    h1 = out["nba_2026_1h_player"]
    ncb = out["ncaab"]
    ncf = out["ncaaf"]
    oth = out["other_sports"]
    nbt = out["nba_team_scaling"]
    vt = out["vertical"]
    L = []
    L.append("# EE2 — Early-Resolution YES Floors & Extreme Early-NO Ceilings Across All 6 Sports")
    L.append("")
    L.append(f"Research only. Generated: {out.get('generated_utc')}. Holdout `max_date <= 2026-12-26`; "
             "ET slate dates from UTC; Nov 28-29 excluded; no bets, no APIs, no live wiring, no DB writes, no git actions.")
    L.append("")
    L.append("**Verdict: NO EDGE / INCONCLUSIVE_DATA_GATE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). "
             "Certified t>=3.0 real-fee early-resolution templates: **0**. Nothing staged for Blaine's sign-off.")
    L.append("")
    L.append("## 0. Strongest counterargument first")
    L.append("")
    top_f = pp["formal_cells"][0] if pp["formal_cells"] else None
    L.append("- **No early-resolution template passes the 6-gate real-ask wall. ** "
             f"Across {pp['n_formal']} formal Kalshi period cells (NBA 1Q/1H, NHL 1P; 80-95c; 48 ET dates; "
             "spread<=5c; exact taker fee), BH q<=0.05 winners=0, Holm=0, certified=0. "
             "The top cell by ROI is still fragile and fails the train/test, BH and 2c-slippage gates; "
             "strike-level winners are underpowered (many n<50 or single-tail).")
    L.append("- **Player early props are not real-vig executable.** The only real player early-period quote source "
             "is NBA 1Q Dabble first-quarter lines with median overround 0.9978 (near-zero vig, no sizes). "
             f"After 4.5% vig stress and a 18-test BH ledger, certified templates=0. "
             "It is diagnostic calibration only, never a taker/maker ROI or EDGE claim.")
    L.append("- **Four of six sports cannot be tested on early periods with local data.** NFL/MLB have no local "
             "early-period outcomes or prices; NCAAB 1H has outcomes (27,818 games) but only 18 Kalshi 1H events "
             "(coverage gate fail) and no player 1H prices; NCAAF has team quarter linescores but no early prices; "
             "NHL 1P has real team markets but no 1P player SOG/goals/points outcomes and no 3.5-goal strike.")
    L.append("")
    L.append("## 1. Data coverage, splits and guardrails")
    L.append("")
    cov_rows = [
        ["NBA 1Q player", "Dabble 1Q lines: 2,698 paired markets / 35 dates / 205 games (near-zero vig, diagnostic only)",
         "2026-27 ESPN summaries (344 games, 49 dates) + player_q1 78,679 valid player-games (511 dates, 4 seasons); parse validation vs player_q1 1,597 overlap rows: 4,791/4,791 exact (100%)", "Formal real-fee test: INCONCLUSIVE (no real-vig executable quotes). Diagnostic only."],
        ["NBA 1H player", "None locally", "2026-27 summaries: 7,578 player-games / 344 games / 49 dates; 2,204 locked-starter player-games", "DATA_GATE for trading; base rates + scaling diagnostic only."],
        ["NBA 1Q/1H team", "Kalshi period panel: 29,185 primary rows / 48 ET dates / 663 games; 13,182 legs in 80-98c", "Settled Kalshi results (mk_*.json)", "Formal real-ask test: NO EDGE; 38 cells, 0 BH/Holm/certified."],
        ["NCAAB 1Q/1H", "Kalshi KXNCAAMB1H: 60 files / 18 events / 180 markets, only 27 settled rows", "games.parquet: 27,818 completed games with halftime scores (seasons 2023-2027, 27,818 H1 non-null)", "DATA_GATE (n>=50/15-date gate fail); scaling diagnostic."],
        ["NFL 1Q/1H", "None: event_odds NFL markets are full-game only (22 files, 8 dates; no _h1/_q1 markets)", "nfl_games.csv final scores only (no quarter scores); pbp_teams CSVs are team-game aggregates", "DATA_GATE (no early outcomes/prices)."],
        ["NCAAF 1Q/1H", "None: event_odds NCAAF markets full-game only (25 files, 13 dates); core_odds full-game", "314 ESPN summaries with quarter linescores (team Q1/H1/final)", "DATA_GATE for trading; team scaling diagnostic only."],
        ["NHL 1P", "Kalshi 1P TOTAL/SPREAD/WINNER: 3,040 primary rows / 48 dates; 1P total strikes 0.5/1.5/2.5 only", "Settled Kalshi 1P results (335 games with 1P total ladder); 500 nhl_box full-game player boxes (no 1P player splits)", "Team: formal real-ask test NO EDGE; 1P player SOG/goals/points: DATA_GATE; no 3.5 strike."],
        ["MLB F1/F3/F5", "None locally; only afl18_unseen MLB full-game sample odds files (" + str(oth['mlb']['sample_game_odds_files']) + ")", "No local MLB box/period outcomes (research/mlb_specialist/data empty)", "DATA_GATE (no early outcomes/prices)."],
    ]
    L.append(md_table(["Sport / period", "Early-period prices", "Early outcomes", "Gate status"], cov_rows))
    L.append("")
    L.append(f"- **Kalshi period panel guardrails:** real pregame top-of-book bid/ask, spread<=0.05, "
             f"48 ET dates {pp['coverage']['raw']['date_min']}..{pp['coverage']['raw']['date_max']}, max_date<=2026-12-26, "
             "Nov 28-29 excluded; exact taker fee `ceil(0.07*p*(1-p)*100)/100`; 1c and 2c slippage stress; "
             "chronological split date 2026-12-01 (23 train dates / 25 test dates); date-clustered t and date-cluster bootstrap CIs; BH + Holm over all formal cells. "
             "No `translated_main_fair` or synthetic asks used; no maker-ROI claim.")
    L.append(f"- **Dabble guardrail:** real first-quarter book decimal quotes but median overround 0.9978 (p10 0.9962, p90 1.0010), "
             f"latest-pregame capture lag median {dab['coverage']['capture_lag_min_median']:.1f} min, no depth. "
             "All Dabble results are labeled diagnostic; vig stress multiplies de-vig fair by 1.045 before ROI; BH over templates.")
    L.append(f"- **NBA parse validation:** {out['nba_parse_validation']}.")
    L.append("")
    L.append("## 2. Axis 1 — Horizontal: Early-YES floors and Extreme-NO ceilings")
    L.append("")
    L.append("### 2A. Formal real-ask Kalshi period cells (NBA 1Q/1H, NHL 1P; 80-95c; n>=50, >=15 dates)")
    L.append("")
    rows = []
    for r in pp["formal_cells"][:15]:
        rows.append([r["cell"], r["n"], r["dates"], num(r["mean_price"], 3), num(r["hit"], 3),
                     num(r["hit_minus_price_pp"], 2), pct(r["roi_post_fee"], 2), pct(r["roi_slip2c"], 2),
                     num(r["cluster_t_date"], 2), num(r["bh_q"], 3), pct(r["train_roi"], 1), pct(r["test_roi"], 1)])
    L.append(md_table(["Cell", "n", "Dates", "Price", "Hit", "Hit-Price pp", "ROI post-fee", "ROI slip2c", "Cluster t", "BH q", "Train ROI", "Test ROI"], rows))
    L.append("")
    L.append(f"Formal cells={pp['n_formal']}; BH q<=0.05={pp['n_bh_significant']}; Holm p<=0.05={pp['n_holm_significant']}; "
             f"certified (BH+Holm+n/dates+train/test+t>=3+2c slippage>0)={pp['n_certified_winner']}. "
             "The 95-98c sensitivity cells all have negative or non-significant ROI; top sensitivity is "
             + (f"{pp['sensitivity_95_98'][0]['cell']} ROI {pct(pp['sensitivity_95_98'][0]['roi_post_fee'])} (n={pp['sensitivity_95_98'][0]['n']})." if pp['sensitivity_95_98'] else "none."))
    L.append("")
    L.append("**Strike-level extremes (descriptive; underpowered, not BH family):**")
    strike_rows = []
    for r in pp["strike_cells"][:12]:
        strike_rows.append([r["cell"], r["n"], r["dates"], num(r["hit"], 3), pct(r["roi_post_fee"], 2), num(r["cluster_t_date"], 2)])
    L.append(md_table(["Strike cell", "n", "Dates", "Hit", "ROI post-fee", "Cluster t"], strike_rows))
    L.append("")
    L.append("Note: the NHL 1P total ladder only quotes strikes 0.5/1.5/2.5; the requested NO Over 3.5 1P goals market does not exist in the local snapshot set. "
             "Top strike rows with n<50 or single-tail perfect hit (e.g., n=30 all-hit) are not evidence and fail the n>=50/15-date gate.")
    L.append("")
    L.append("**Extreme NO ceiling / large-spread NO descriptive cells (80-97c):**")
    ext_rows = []
    for r in pp["extreme_no_ceilings"][:10]:
        ext_rows.append([r["ceiling_cell"], r["n"], r["dates"], num(r["mean_price"], 3), num(r["hit"], 3),
                         num(r["hit_minus_price_pp"], 2), pct(r["roi_post_fee"], 2), num(r["cluster_t_date"], 2)])
    L.append(md_table(["Ceiling cell", "n", "Dates", "Price", "Hit", "Hit-Price pp", "ROI post-fee", "Cluster t"], ext_rows))
    L.append("")
    L.append("### 2B. NBA 1Q player YES floors & NO ceilings (Dabble near-zero-vig diagnostic + outcomes)")
    L.append("")
    L.append(f"Matched panel: {dab['coverage']['paired_markets']} paired markets / {dab['coverage']['dates']} dates / "
             f"{dab['coverage']['games']} games; locked-starter markets={dab['coverage']['locked_starter_markets']}; stats={dab['coverage']['stats']}.")
    L.append("")
    trows = []
    for r in dab["templates"][:14]:
        trows.append([r["template"], r["n"], r["dates"], num(r["hit"], 3), num(r["mean_fair"], 3),
                      num(r["hit_minus_fair_pp"], 2), pct(r["roi_raw_near_zero_vig"], 2), pct(r["roi_vig45"], 2),
                      num(r["cluster_t_date_vig45"], 2), num(r.get("bh_q"), 3)])
    L.append(md_table(["Template", "n", "Dates", "Hit", "Fair", "Hit-Fair pp", "ROI raw*", "ROI vig45", "Cluster t", "BH q"], trows))
    L.append("")
    L.append("*Raw ROI is on near-zero-vig Dabble quotes and is NOT an EDGE/executable ROI. "
             f"BH q<=0.05 across {dab['n_templates']} templates = {dab['n_templates_bh_q05']}. "
             "Representative early-YES floors (locked starters): 2+ REB / 1+ AST / 4+ PTS are close to 50/50 in 1Q, not high-hit floors; "
             "high-hit floors in 1Q are instead NO ceilings on high lines (e.g., under high points/rebounds), and they show only small residual edges with wide CIs.")
    L.append("")
    L.append("**Historical Q1 base rates (player_q1 2023-24..2026-27; locked Q1 starters: starter=1 & q1_minutes>=4, n~36k):**")
    want = [("points", 1.5, "2+ PTS"), ("points", 3.5, "4+ PTS"), ("points", 9.5, "NO 10+ PTS (under 9.5)"),
            ("points", 19.5, "NO 20+ PTS (under 19.5)"), ("rebounds", 1.5, "2+ REB"), ("rebounds", 9.5, "NO 10+ REB (under 9.5)"),
            ("assists", 0.5, "1+ AST"), ("assists", 3.5, "NO 4+ AST (under 3.5)")]
    br_rows = []
    for stat, line, label in want:
        br = next((r for r in hist["base_rates"] if r["population"] == "locked_starters" and r["stat"] == stat and abs(r["line"] - line) < 1e-9), None)
        if br:
            br_rows.append([label, stat, line, br["n"], num(br["hit_over"], 3), num(br["hit_under"], 3),
                            f"[{num(br['wilson95_over'][0],3)},{num(br['wilson95_over'][1],3)}]",
                            " / ".join(num(br["by_season"].get(s), 3) for s in ["2023-24", "2024-25", "2025-26", "2026-27"])])
    L.append(md_table(["Template", "Stat", "Line", "n", "Hit over", "Hit under", "Wilson95 over", "Season hit over 23-24/24-25/25-26/26-27"], br_rows))
    L.append("")
    L.append("**2026-27 NBA 1H player base rates (summaries; locked starters):**")
    h1_rows = []
    for label in ["4+ PTS", "10+ PTS", "20+ PTS", "2+ REB", "10+ REB", "1+ AST", "3+ AST", "5+ AST"]:
        for pop in ["locked_starter", "all"]:
            br = next((r for r in h1["base_rates"] if r["population"] == pop and r["label"] == label), None)
            if br and (pop == "locked_starter" or label in ["4+ PTS", "10+ PTS", "20+ PTS", "2+ REB", "10+ REB", "1+ AST"]):
                h1_rows.append([label, pop, br["n"], br["dates"], num(br["hit_over"], 3), num(br["hit_under"], 3),
                                f"[{num(br['wilson95_over'][0],3)},{num(br['wilson95_over'][1],3)}]"])
    L.append(md_table(["1H template", "Population", "n", "Dates", "Hit over", "Hit under", "Wilson95 over"], h1_rows))
    L.append("")
    L.append("## 3. Axis 2 — Vertical stack integration (parametric; no live cash-out quotes)")
    L.append("")
    L.append("Model: 10-leg tickets targeting 50x/100x/200x/500x/1000x; early legs priced at 0.88 (fair 0.88), "
             "late legs priced at p_late so product of leg prices=1/M; cash-out at halftime when all early legs hit with 10% haircut. "
             "Scenario `observed_cell_residual` adds +2.6pp to early-leg win probability (illustrative from best uncertified period cell hit-ask-fee, not a certified edge).")
    L.append("")
    vrows = []
    for r in vt["rows"]:
        if r["M"] in (50, 100, 1000) and r["n_early"] in (0, 1, 2):
            vrows.append([r["M"], r["n_early"], r["n_late"], r["scenario"], num(r["p_late"], 3),
                          num(r["p_alive_halftime"], 3), num(r["ev_hold"], 3), num(r["var_hold"], 1),
                          num(r["ev_cashout_when_alive"], 3), num(r["var_cashout_when_alive"], 2),
                          num(r["cashout_ev_haircut_pp"], 2)])
    L.append(md_table(["M", "n_early", "n_late", "Scenario", "p_late", "P(alive half)", "EV hold", "Var hold", "EV cashout", "Var cashout", "Cashout vs hold pp"], vrows))
    L.append("")
    port_rows = []
    for k, v in vt["ladder_portfolio"].items():
        port_rows.append([k, v["n_tickets"], num(v["mean_p_alive"], 3), num(v["var_portfolio_hold"], 1),
                          num(v["sd_portfolio_hold"], 1), num(v["var_portfolio_cashout_when_alive"], 3),
                          num(v["sd_portfolio_cashout_when_alive"], 3)])
    L.append("**5-ticket ladder portfolio variance (M=50,100,200,500,1000; independent tickets):**")
    L.append("")
    L.append(md_table(["Portfolio scenario", "Tickets", "Mean P(alive)", "Var hold", "SD hold", "Var cashout", "SD cashout"], port_rows))
    L.append("")
    crows = []
    for r in vt["copula_sensitivity"]:
        crows.append([r["rho"], r["n_early"], r["M"], num(r["p_alive"], 3), num(r["p_joint"], 4),
                      num(r["cond_late_given_early"], 3), num(r["fair_cashout_quote_cond"], 3),
                      num(r["unconditional_ev_hold"], 3), num(r["expected_cashout_unconditional"], 3)])
    L.append("**Same-game early/late correlation sensitivity (Gaussian copula, M=200):**")
    L.append("")
    L.append(md_table(["rho", "n_early", "M", "P(alive)", "P(joint)", "P(late|early)", "Cashout quote|alive", "Uncond EV hold", "Uncond EV cashout"], crows))
    L.append("")
    L.append("Interpretation: with fair pricing, cash-out at a 10% haircut costs 10% per ticket in expected value regardless of early-leg mix; "
             "early legs mainly raise the probability of being alive at halftime and change the conditional quote, while positive same-game correlation "
             "raises the conditional cash-out value only because the early result reveals information about late legs. No prior certified edge exists to monetize this.")
    L.append("")
    L.append("## 4. Axis 3 — Mirror / Inverse: does the public overpay early fireworks?")
    L.append("")
    mrows = []
    for r in pp["mirror_totals"]:
        mrows.append([r["cell"], r["yes_n"], r["no_n"], num(r["yes_hit"], 3), num(r["no_hit"], 3),
                      pct(r["yes_roi"], 2), pct(r["no_roi"], 2), num(r["delta_roi_no_minus_yes"] * 100, 2)])
    L.append("**Kalshi period TOTAL/ TEAMTOTAL high-price legs: YES (over) vs NO (under) real asks:**")
    L.append("")
    L.append(md_table(["Cell", "n YES", "n NO", "Hit YES", "Hit NO", "ROI YES", "ROI NO", "Delta ROI NO-YES pp"], mrows))
    L.append("")
    L.append("Mirror reads: in NBA 1Q/1H TOTAL 80-90c, the under/NO side is better than the over/YES side by roughly +2 to +8pp ROI, "
             "consistent with public overbetting early overs; however none are BH-certified and all are single-season (Nov 6-Dec 26 2026).")
    L.append("")
    dmrows = []
    for r in dab["mirror"]:
        dmrows.append([r["stat"], r["over_n"], r["under_n"], num(r["over_hit_minus_fair_pp"], 2),
                       num(r["under_hit_minus_fair_pp"], 2),
                       num(r["delta_hit_fair_over_minus_under_pp"], 2) if r["delta_hit_fair_over_minus_under_pp"] is not None else "-",
                       num(r["cluster_t_date"], 2), pct(r["over_roi_vig45"], 2), pct(r["under_roi_vig45"], 2)])
    L.append("**NBA 1Q Dabble player props: over vs under calibration (diagnostic near-zero vig):**")
    L.append("")
    L.append(md_table(["Stat", "n over", "n under", "Over hit-fair pp", "Under hit-fair pp", "Delta over-under pp (date-level)", "Cluster t", "Over ROI vig45", "Under ROI vig45"], dmrows))
    L.append("")
    L.append("## 5. Axis 4 — Book shortcut reverse-engineering: linear 0.25x / 0.50x scaling vs true compressed-time distributions")
    L.append("")
    L.append("### 5A. NBA 1Q player (player_q1 2023-24..2026-27; locked Q1 starters)")
    L.append("")
    sc = hist["scaling"]['locked_starters']
    srows = []
    for stat in ["points", "rebounds", "assists"]:
        x = sc[stat]
        srows.append([stat, x["n"], num(x["mean_ratio"], 3), num(x["sd_ratio"], 3),
                      num(x["sd_ratio_vs_linear_0p25"], 2), num(x["sd_ratio_vs_sqrt_t"], 2),
                      num(x["zero_inflation_err_pp"], 1)])
    L.append(md_table(["Stat", "n", "Mean ratio Q1/FG", "SD ratio Q1/FG", "SD ratio vs 0.25x linear", "SD ratio vs sqrt-t (0.5)", "Zero-inflation err pp"], srows))
    L.append("")
    for stat in ["points", "rebounds", "assists"]:
        x = sc[stat]
        trs = []
        for t in x["thresholds"]:
            if t["line"] in ([0.5, 1.5, 3.5, 7.5, 9.5] if stat == "points" else [0.5, 1.5, 2.5, 3.5, 9.5]):
                trs.append([t["line"], num(t["empirical"], 3), num(t["linear_0p25_empirical"], 3),
                            num(t["sqrt_t_normal"], 3), num(t["tail_err_linear_pp"], 1), num(t["tail_err_sqrt_t_pp"], 1)])
        L.append(f"**NBA Q1 {stat} (locked starters) — tail error pp = empirical minus model:**")
        L.append("")
        L.append(md_table(["Line (over)", "Empirical P", "0.25x linear P", "sqrt-t normal P", "Err linear pp", "Err sqrt-t pp"], trs))
        L.append("")
    L.append("### 5B. NBA 1H player (2026-27 summaries; locked starters)")
    L.append("")
    s1 = h1["scaling"]['locked_starter']
    s1rows = []
    for stat in ["points", "rebounds", "assists"]:
        x = s1[stat]
        s1rows.append([stat, x["n"], num(x["mean_ratio"], 3), num(x["sd_ratio"], 3),
                       num(x["zero_inflation_err_pp"], 1)])
    L.append(md_table(["Stat", "n", "Mean ratio 1H/FG", "SD ratio 1H/FG", "Zero-inflation err pp"], s1rows))
    L.append("")
    for stat in ["points", "rebounds", "assists"]:
        x = s1[stat]
        trs = []
        for t in x["thresholds"]:
            if t["line"] in ([3.5, 4.5, 9.5, 19.5] if stat == "points" else ([1.5, 2.5, 9.5] if stat == "rebounds" else [0.5, 1.5, 4.5])):
                trs.append([t["line"], num(t["empirical"], 3), num(t["linear_0p5_empirical"], 3),
                            num(t["sqrt_t_normal"], 3), num(t["tail_err_linear_pp"], 1)])
        L.append(f"**NBA 1H {stat} (locked starters) — tail error pp:**")
        L.append("")
        L.append(md_table(["Line (over)", "Empirical P", "0.50x linear P", "sqrt-t normal P", "Err linear pp"], trs))
        L.append("")
    L.append("### 5C. Team-period scaling across NCAAB / NCAAF / NBA / NHL")
    L.append("")
    def scaling_rows(scd, label):
        if not scd:
            return []
        out_r = [[label, scd["n"], num(scd["mean_ratio"], 3), num(scd["sd_ratio"], 3),
                  num(scd["sd_ratio_vs_linear"], 2), num(scd["sd_ratio_vs_sqrt_t"], 2)]]
        return out_r
    team_summary = []
    for label, scd in [("NCAAB 1H total", ncb.get("total_scaling")), ("NCAAB 1H margin", ncb.get("margin_scaling")),
                       ("NCAAF 1Q total", ncf.get("q1_total_scaling")), ("NCAAF 1H total", ncf.get("h1_total_scaling")),
                       ("NBA team 1Q total (player_q1 sums)", nbt.get("player_q1_team_total_scaling")),
                       ("NBA team 1H total (summaries)", nbt.get("summary_1h_team_total_scaling"))]:
        team_summary.extend(scaling_rows(scd, label))
    L.append(md_table(["Series", "n", "Mean ratio", "SD ratio", "SD ratio vs linear", "SD ratio vs sqrt-t"], team_summary))
    L.append("")
    for label, scd in [("NCAAB 1H total (0.50x)", ncb.get("total_scaling")),
                       ("NCAAF 1H total (0.50x)", ncf.get("h1_total_scaling")),
                       ("NCAAF 1Q total (0.25x)", ncf.get("q1_total_scaling")),
                       ("NBA team 1Q total (0.25x)", nbt.get("player_q1_team_total_scaling")),
                       ("NBA team 1H total (0.50x)", nbt.get("summary_1h_team_total_scaling"))]:
        if not scd:
            continue
        trs = []
        for t in scd["thresholds"]:
            trs.append([t["line"], num(t["empirical_p_over"], 3), num(t["linear_empirical_p_over"], 3),
                        num(t["sqrt_t_normal_p_over"], 3), num(t["tail_err_linear_pp"], 1), num(t["tail_err_sqrt_t_pp"], 1)])
        L.append(f"**{label} tail errors:**")
        L.append("")
        L.append(md_table(["Line (over)", "Empirical P", "Linear P", "sqrt-t normal P", "Err linear pp", "Err sqrt-t pp"], trs))
        L.append("")
    L.append(f"**NCAAB 1H by season and tempo:** seasons={json.dumps(ncb['by_season'])}; tempo quartiles={json.dumps(ncb['tempo_quartiles'])}.")
    L.append("")
    L.append("**NHL 1P total ladder vs 1/3 linear scaling of 500 full-game totals:**")
    L.append("")
    nhl_rows = []
    for r in oth['nhl'].get('p1_scaling_vs_full', []):
        nhl_rows.append([r["strike"], r["games_kalshi"], num(r["empirical_p_over"], 3),
                         num(r["linear_empirical_p_over"], 3), num(r["sqrt_t_normal_p_over"], 3),
                         num(r["tail_err_linear_pp"], 1), num(r["tail_err_sqrt_t_pp"], 1)])
    L.append(md_table(["Strike", "Games", "Empirical P(over)", "1/3 linear P", "sqrt-t normal P", "Err linear pp", "Err sqrt-t pp"], nhl_rows))
    L.append("")
    L.append("**Dabble actual 1Q player quotes vs 0.25x full-game same-game outcome (diagnostic):**")
    L.append("")
    sh_rows = []
    for r in dab["shortcuts"]:
        sh_rows.append([r["stat"], r["side"], r["n"], num(r["empirical_hit"], 3), num(r["market_fair"], 3),
                        num(r["scaled_0p25_hit"], 3), num(r["market_minus_scaled_pp"], 1),
                        num(r["empirical_minus_market_pp"], 1)])
    L.append(md_table(["Stat", "Side", "n", "Empirical hit", "Market fair", "0.25x scaled P", "Market-Scaled pp", "Empirical-Market pp"], sh_rows))
    L.append("")
    L.append("Key scaling finding: true 1Q NBA distributions are more over-dispersed than 0.25x linear scaling (SD ratio ~0.39-0.40 vs 0.25 linear and 0.50 sqrt-t; "
             "mean ratio ~0.27-0.29 for starters). Linear 0.25x scaling therefore overprices low-line early floors (e.g., 1+ point, 1+ rebound) "
             "and underprices upper tails (e.g., 4+ rebounds / 4+ assists / 8+ points), which is the opposite of a simple 'scaling shortcut' edge for NO ceilings: "
             "the linear-scaled ceiling probability is too high (tail under-estimated), so buying NO at a linearly-scaled price is usually overpaying. "
             "NCAAB/NCAAF/NBA team totals and NHL 1P show the same qualitative over-dispersion/discreteness tail errors against naive linear scaling.")
    L.append("")
    L.append("## 6. Axis 5 — Automation / PAPER_TEST_READY staging")
    L.append("")
    L.append("- Surviving real-fee templates with BH q<=0.05, Holm p<=0.05, n>=50, >=15 ET dates, positive train+test, cluster t>=3.0 and positive after 2c slippage: **0**.")
    L.append("- Because 0 templates survive, no entry is staged. The existing `research/freebuff_runs/PAPER_TEST_READY.md` was not modified (it is not git-tracked but is left untouched); "
             "`research/dreamer/PAPER_TEST_READY.md` does not exist locally and all new files were kept inside `research/freebuff_runs/` per the hard safety lock.")
    L.append("- Closest near-misses remain watchlist-only (NBA 1H TEAMTOTAL YES 85-90c, NBA 1Q TOTAL NO 80-85c, NBA 1H TOTAL NO 85-90c), "
             "all single-season, not BH-significant, and negative or fragile after 2c slippage.")
    L.append("")
    L.append("## 7. Red-team notes and limitations")
    L.append("")
    L.append("- Single 2026-27 Kalshi period season (Nov 6-Dec 26 2026) for all real-ask period tests; no cross-season replay exists for Kalshi period markets. "
             "Quotes are pregame top-of-book snapshots (T-2h grid) without sizes; fills at displayed asks are not proven for size.")
    L.append("- NBA 1Q Dabble quotes have near-zero overround (0.9978), no depth and no vig; they cannot support an ROI/EDGE claim. "
             "The 2026-27 outcome panel covers 35 of 46 Dabble ET dates (69% game match) because summaries are missing some dates; historical player_q1 adds only Q1, not 1H, pre-2026-27. "
             "2026-27 1H player base rates are from one season (344 games) and have no early prices.")
    L.append("- NCAAB 1H scaling uses 27,818 games across 2023-2027; Kalshi NCAAB 1H quotes cover only 18 events and 27 settled markets. "
             "NCAAF scaling uses 314 summaries; NFL and MLB have no local early outcomes/prices.")
    L.append("- No maker-fill / adverse-selection claim is made; therefore FBQ-400 maker_fill_simulator.py was not invoked for an EDGE claim. "
             "No `translated_main_fair` or synthetic-ask rows used for ROI; real Kalshi asks only for ROI; all Dabble diagnostics flagged.")
    L.append(f"- Frozen evaluator canonical checks: {json.dumps(out.get('frozen_evaluator_checks', []))}.")
    L.append("")
    L.append("## 8. Artifacts and hygiene")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Full results JSON: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- Append summary: `research/freebuff_runs/MASTER_FINDINGS_fbq_ee2_early_resolution_yes_no_append.md`")
    L.append("- No SQLite DB was opened or written; inputs read from derived JSON/parquet/pickle/CSV only. No existing git-tracked study report was overwritten. "
             "Intermediate work files (`fbq_ee2_work/`) are removed after report generation; no prediction CSV/parquet dumps are kept (no EDGE winner).")
    md = "\n".join(L) + "\n"
    OUT_MD.write_text(md)
    # short append summary separate new file (never modify MASTER_FINDINGS.md)
    app = []
    app.append("<!-- EE2 early-resolution append (2026-12-28) -->")
    app.append("## EE2 verified summary — Early-Resolution YES Floors & Extreme Early-NO Ceilings Across All 6 Sports")
    app.append("")
    app.append("1. **Verdict: NO EDGE / INCONCLUSIVE_DATA_GATE** (EDGE=False, DEPLOYABLE_FIX=False; certified t>=3.0 real-fee templates=0). "
               "Strongest counterargument first: Kalshi period real-ask formal cells BH/Holm winners=0 of 38 (best NBA 1H TEAMTOTAL YES 85-90c ROI +2.77%, t=1.09, q=0.772; fails 2c slippage); "
               "NBA 1Q Dabble quotes are near-zero vig (overround 0.9978), so player early props cannot make a real-vig ROI/EDGE claim; 4/6 sports lack early outcomes/prices.")
    app.append(f"2. **Data/coverage:** Kalshi period panel 79,340 raw rows/49 ET dates -> 29,185 primary NBA 1Q/1H + NHL 1P rows/48 dates/663 games; 13,182 legs 80-98c; exact fee + 1c/2c slippage; split 2026-12-01. "
               f"NBA Dabble 2,698 paired markets/35 dates/205 games; 2026-27 ESPN summaries 344 games/49 dates, Q1 parse validation 4,791/4,791 exact vs player_q1 on 1,597 overlap rows; player_q1 78,679 valid player-games. "
               f"NCAAB games 27,818 H1 games; Kalshi NCAAB 1H only 18 events (gate fail); NCAAF 314 summaries; NFL/MLB/NHL-1P-player early outcomes=DATA_GATE.")
    app.append("3. **Axis 1/3 results:** Kalshi formal 38 cells BH<=0.05=0, Holm=0, certified=0; top cells NBA 1Q TOTAL NO 80-85c +3.11% (t=1.85, q=0.659), NHL 1P TOTAL YES 80-85c +2.81% (t=-0.22), NBA 1H TEAMTOTAL YES 85-90c +2.77% (t=1.09, q=0.772). "
               f"Dabble templates=18, BH<=0.05={dab['n_templates_bh_q05']}; early-YES floors 2+ REB/1+ AST/4+ PTS sit near 50/50 in Q1; mirror under side better than over in NBA 1Q/1H TOTAL 80-90c (+2 to +8pp ROI, uncertified); NHL 1P total ladder lacks 3.5 strike.")
    app.append("4. **Axis 2/4 results:** parametric 10-leg 50x-1000x vertical sim: cash-out at 10% haircut costs 10% EV regardless of early mix; early legs raise P(alive half) and conditional quote; 5-ticket cash-out variance is orders lower than hold variance; copula rho=0.30 raises P(late|early). "
               "Linear 0.25x/0.50x scaling tail errors: NBA Q1 locked starters SD ratio 0.391-0.402 (vs 0.25 linear / 0.50 sqrt-t); 0.25x linear overprices low lines (1+ PTS err -13.3pp, 1+ REB -5.8pp) and underprices upper tails (4+ REB +11.4pp, 8+ PTS +10.3pp); "
               "NBA 1H 0.5x linear also misses tail; NCAAB/NCAAF/NBA team and NHL 1P show same over-dispersion/discreteness error.")
    app.append(f"5. **Artifacts/hygiene:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`; frozen evaluator canonical checks={json.dumps(out.get('frozen_evaluator_checks', []))}; no DB opened/written, no bets/APIs/live wiring/secrets, no tracked report modified, no git commit/push; work dir removed after writing.")
    APPEND_MD.write_text("\n".join(app) + "\n")


if __name__ == "__main__":
    refresh_a = os.environ.get("REFRESH_A", "0") == "1"
    out = {}
    pa_cache = WORK / "part_period_panel.json"
    if pa_cache.exists() and not refresh_a:
        out["period_panel"] = json.load(open(pa_cache))
        log("loaded cached Part A")
    else:
        out["period_panel"] = part_period_panel()
        json.dump(sanitize(out["period_panel"]), open(pa_cache, "w"))
    gdf, pdf = parse_nba_summaries()
    val = validate_nba_parse(pdf)
    log(f"NBA parse validation vs player_q1: {val}")
    dab, dcov = build_dabble_panel(gdf, pdf)
    log(f"Dabble coverage: {dcov}")
    dab_res = analyze_dabble(dab, gdf, pdf)
    # BH across Dabble templates
    pv = [r["p_one_sided"] for r in dab_res["templates"]]
    qs = bh_adjust(pv)
    for r, q in zip(dab_res["templates"], qs):
        r["bh_q"] = q
    dab_res["n_templates_bh_q05"] = int(sum(1 for q in qs if np.isfinite(q) and q <= 0.05))
    dab_res["n_templates"] = len(dab_res["templates"])
    log(f"Dabble templates={dab_res['n_templates']} BH<=.05={dab_res['n_templates_bh_q05']}")
    hist_res = historical_player_q1_base_rates()
    h1_res = nba_1h_player_analysis(pdf)
    ncaab_res = part_ncaab()
    ncaaf_res = part_ncaaf()
    other_res = part_nfl_mlb_nhl_audit(out["period_panel"])
    nba_team_res = part_nba_team_scaling(gdf, pdf)
    vert_res = vertical_sim(out["period_panel"])
    out.update(dict(study=STUDY, generated_utc=datetime.now(timezone.utc).isoformat(),
                    nba_parse_validation=val, dabble_build_coverage=dcov,
                    nba_dabble_1q=dab_res, nba_historical_q1=hist_res, nba_2026_1h_player=h1_res,
                    ncaab=ncaab_res, ncaaf=ncaaf_res, other_sports=other_res,
                    nba_team_scaling=nba_team_res, vertical=vert_res))
    # frozen evaluator canonical check on the top formal period cell (transient CSV deleted)
    fe_checks = []
    try:
        sys.path.insert(0, str(FB))
        import frozen_evaluator as fe
        # reconstruct top formal cell from cached leg data is not available; evaluate strike cell top via replay of period loader
        # only run if top formal cell exists and we can reload period panel legs cheaply from CSV snapshot in WORK
        legs_csv = WORK / "top_cells_legs.csv"
        if legs_csv.exists():
            df_top = pd.read_csv(legs_csv)
            for name, g in df_top.groupby("cell"):
                tmp = WORK / "tmp_fe.csv"
                g[["date", "outcome", "price"]].to_csv(tmp, index=False)
                m, row = fe.log_evaluation(tmp, STUDY, name, status="discard", write_log=False, B=300)
                fe_checks.append(dict(cell=name, n=row.get("n"), roi_post_fee=row.get("roi_post_fee"),
                                      brier=row.get("brier"), status=row.get("status")))
            tmp.unlink(missing_ok=True)
    except Exception as e:
        fe_checks.append(dict(error=str(e)))
    out["frozen_evaluator_checks"] = fe_checks
    json.dump(sanitize(out), open(OUT_JSON, "w"), indent=1)
    log(f"wrote {OUT_JSON}")
    write_report(out)
    log(f"wrote {OUT_MD} and {APPEND_MD}")
    log(f"summary: period formal={out['period_panel']['n_formal']} BH={out['period_panel']['n_bh_significant']} certified={out['period_panel']['n_certified_winner']} | dabble templates={dab_res['n_templates']} BH={dab_res['n_templates_bh_q05']}")
    # disk hygiene: remove temporary work caches, keep only report/json/script/append
    try:
        shutil.rmtree(WORK, ignore_errors=True)
        log("removed work dir")
    except Exception as e:
        log(f"work cleanup failed: {e}")
    print("DONE")
