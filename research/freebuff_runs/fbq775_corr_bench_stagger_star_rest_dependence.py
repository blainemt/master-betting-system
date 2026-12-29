#!/usr/bin/env python3
"""FBQ-775: Bench-unit stagger minutes and star stat dependence.

Research only. Read-only inputs (derived parquet/pickle/jsonl + read-only DuckDB
scan of quote_time_log/results.jsonl + read-only JSON raw boxes/summaries).
No SQLite writes, no live APIs, no bets, no secrets, no live wiring.
Writes only under research/freebuff_runs/.

Design
------
Question: when a coach staggers two same-team stars (low minutes overlap), does
the joint distribution of their stat outcomes become less positively/more
negatively dependent?  Does prior bench-unit quality moderate it?

Data:
- PBP substitutions: data/nba_factors/summary_slim/*.json (2025-26) +
  data/raw/nba_v2/summary/*.json (2026-27).
- Box proxy all seasons: research/freebuff_runs/fbq491_work/box_all.pkl.
- Historical market/outcome: fs_parlay_legs.parquet real-vig consensus_main
  (translated_main_fair banned=0), fs_nba_base.parquet, ESPN spread/total.
- F3 Dec-2026: quote_time_log + results.jsonl + real Kalshi asks/mids.
- Archived real tickets: data/real_kalshi_combos.jsonl (read-only).

Fixed folds:
  F1 train 2023-24 -> test 2024-25 (box proxy stagger features)
  F2 train 2023-24+2024-25 -> test 2025-26 (box proxy stagger features)
  PBP_2526 train Oct-Dec 2025 -> test Jan-Apr 2026 (exact PBP stagger features)
  F3 2026-27 Dec-2026 with frozen 2025-26 fit (box + exact PBP arms)
  Nov 28-29 excluded; zero train/test gid overlap.
"""
from __future__ import annotations

import collections
import glob
import importlib.util
import json
import math
import os
import re
import resource
import subprocess
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import ndtr, ndtri

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-775"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq775_corr_bench_stagger_star_rest_dependence"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
PREDS_OUT = HERE / f"{STEM}_preds.csv"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
BOX_ALL = HERE / "fbq491_work" / "box_all.pkl"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
PARENT_PATH = HERE / "fbq658_fbq631_c1_same_team_star1_star2_usage_cannibalization_opposite_pairs.py"
SLIM_SUMMARY_GLOB = str(ROOT / "data" / "nba_factors" / "summary_slim" / "*.json")
RAW_SUMMARY_GLOB = str(ROOT / "data" / "raw" / "nba_v2" / "summary" / "*.json")
COMBO_PATH = ROOT / "data" / "real_kalshi_combos.jsonl"
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
WORK = HERE / "_fbq775_work"
TMP_PREDS = WORK / "_fbq775_tmp_preds.csv"
TMP_EVAL = WORK / "_fbq775_tmp_eval.json"
TMP_CLAIM = WORK / "_fbq775_tmp_claim.json"

ET = ZoneInfo("America/New_York")
SEED = 7752026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
RFQ_CUT = 1.0854
NOV_EXCL = {"11-28", "11-29"}
MIN_PRIOR_GAMES = 3
MIN_PBP_PRIOR = 3
MIN_ROI_N = 50
N3 = 2.0

ALL_CELLS = ["Y1Y2", "Y1N2", "N1Y2", "N1N2"]
CELL_IDX = {c: i for i, c in enumerate(ALL_CELLS)}
TARGET_CELLS = ["Y1Y2", "N1N2", "Y1N2", "N1Y2"]
MODEL_NAMES = ["PARENT_GAUSS", "PARENT_T", "H1_TERC", "H1_CONT", "H1_SPREAD_CTRL", "H2_CONT", "H2_MARG"]
BOX_STAGGER = "stagger_proxy_share"
BOX_BENCH = "bench_net_rating_prior10"
PBP_STAGGER = "pbp_stagger_share_prior"
PBP_BENCH = "bench_net_rating_prior10"
CREATIVE_VARS = [
    "bench_net_rating_prior10", "bench_pts_share_prior10", "bench_min_share_prior10",
    "pbp_first_sub_min_prior", "pbp_bench3_share_prior", "pbp_usg_gap_prior",
]


def log(msg: str) -> None:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{STUDY} {time.time()-T0:7.1f}s | RSS {rss:5.1f}MB] {msg}", flush=True)


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


P = load_mod("P658", PARENT_PATH)
F550 = P.F550
log("Parent FBQ-658 helpers imported")


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, Path):
        return str(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        v = float(x)
        return "-" if not math.isfinite(v) else f"{v:.{nd}f}"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def clip_prob(p):
    return np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)


GL_X, GL_W = np.polynomial.legendre.leggauss(8)


def bvn_cdf_vec(a, b, rho):
    a, b, rho = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float), np.asarray(rho, float))
    aa = a.reshape(-1)
    bb = b.reshape(-1)
    rr = rho.reshape(-1)
    out = np.empty_like(aa)
    small = np.abs(rr) < 1e-12
    out[small] = ndtr(aa[small]) * ndtr(bb[small])
    ok = ~small
    if ok.any():
        A = aa[ok][:, None]
        B = bb[ok][:, None]
        R = rr[ok][:, None]
        s = 0.5 * R * (GL_X[None, :] + 1.0)
        w = 0.5 * R * GL_W[None, :]
        dens = np.exp(-(A * A - 2.0 * s * A * B + B * B) / (2.0 * (1.0 - s * s)))
        dens = dens / (2.0 * np.pi * np.sqrt(1.0 - s * s))
        out[ok] = ndtr(aa[ok]) * ndtr(bb[ok]) + np.sum(dens * w, axis=1)
    return out.reshape(a.shape)


def copula_cells_gauss_rho(p1, p2, rho):
    p1 = clip_prob(p1)
    p2 = clip_prob(p2)
    a = ndtri(p1)
    b = ndtri(p2)
    p11 = np.clip(bvn_cdf_vec(a, b, rho), 1e-7, 1.0 - 1e-7)
    p00 = np.clip(bvn_cdf_vec(-a, -b, rho), 1e-7, 1.0 - 1e-7)
    p10 = np.clip(p1 - p11, 1e-9, 1.0)
    p01 = np.clip(p2 - p11, 1e-9, 1.0)
    cells = np.column_stack([p11, p10, p01, p00])
    cells = np.clip(cells, 1e-9, 1.0)
    return cells / cells.sum(axis=1, keepdims=True)


def taker_fee(price):
    return P.taker_fee(price)


def zscore_fit(x):
    x = np.asarray(x, float)
    med = np.nanmedian(x) if np.isfinite(x).any() else 0.0
    med = float(med) if np.isfinite(med) else 0.0
    xi = np.where(np.isfinite(x), x, med)
    mu = float(np.mean(xi))
    sd = float(np.std(xi))
    if not np.isfinite(sd) or sd < 1e-9:
        sd = 1.0
    return med, mu, sd


def zscore_apply(x, med, mu, sd):
    x = np.asarray(x, float)
    xi = np.where(np.isfinite(x), x, med)
    return np.clip((xi - mu) / sd, -4.0, 4.0)


def cluster_codes(cl):
    vals = pd.Series(cl).astype(str).to_numpy()
    u, inv = np.unique(vals, return_inverse=True)
    return inv, len(u)


def boot_loss_diff(loss_model, loss_base, gid, date, seed=0, B=B_BOOT):
    lm = np.asarray(loss_model, float)
    lb = np.asarray(loss_base, float)
    d = lm - lb
    out = {"n": int(len(d)), "delta": float(np.mean(d)) if len(d) else None,
           "loss_model": float(np.mean(lm)) if len(lm) else None,
           "loss_base": float(np.mean(lb)) if len(lb) else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        sums = np.bincount(codes, weights=d, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (11 if tag == "gid" else 23))
        idx = rng.integers(0, C, size=(B, C))
        cb = cnts[idx].sum(axis=1)
        bb = sums[idx].sum(axis=1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = [float(np.percentile(bb, 2.5)), float(np.percentile(bb, 97.5))]
        out[f"p_{tag}"] = float((np.sum(bb >= 0.0) + 1.0) / (B + 1.0))
    ps = [x for x in [out.get("p_gid"), out.get("p_date")] if x is not None]
    out["p_cons"] = float(max(ps)) if ps else None
    return out


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_box_index():
    b = pd.read_pickle(BOX_ALL)
    pg = b.rename(columns={"season_label": "season"}).copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["date_et"] = pg["date_et"].astype(str).str[:10]
    pg["date_ord"] = pd.to_datetime(pg["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    pg["team"] = pg["team"].map(F550.norm_team)
    pg["opp"] = pg["opp"].map(F550.norm_team)
    pg["played"] = ((pd.to_numeric(pg["dnp"], errors="coerce").fillna(1) == 0) &
                    (pd.to_numeric(pg["min"], errors="coerce").fillna(0) > 0)).astype(int)
    name = pg["name"].fillna("") if "name" in pg.columns else pd.Series("", index=pg.index)
    nk = pg["nk"].fillna("") if "nk" in pg.columns else pd.Series("", index=pg.index)
    pg["nn"] = [nk.iloc[i] if str(nk.iloc[i]).strip() else F550.norm_name(name.iloc[i])
                for i in range(len(pg))]
    for c in ["min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
              "ftm", "fta", "oreb", "dreb", "pf", "pm", "starter"]:
        pg[c] = pd.to_numeric(pg.get(c), errors="coerce").fillna(0.0)
    played = pg[pg["played"] == 1].copy()
    g = played.groupby(["gid", "team"], as_index=False).agg(
        season=("season", "first"), date_et=("date_et", "first"), date_ord=("date_ord", "first"),
        opp=("opp", "first"), pts=("pts", "sum"), fga=("fga", "sum"), fta=("fta", "sum"),
        tov=("tov", "sum"), oreb=("oreb", "sum"), tmin=("min", "sum"), fgm=("fgm", "sum"),
        tpm=("tpm", "sum"), pm=("pm", "sum"))
    bench = played[played["starter"] == 0].groupby(["gid", "team"]).agg(
        bench_min=("min", "sum"), bench_pts=("pts", "sum"), bench_pm=("pm", "sum")).reset_index()
    starter = played[played["starter"] == 1].groupby(["gid", "team"]).agg(
        starter_min=("min", "sum")).reset_index()
    g = g.merge(bench, on=["gid", "team"], how="left").merge(starter, on=["gid", "team"], how="left")
    for c in ["bench_min", "bench_pts", "bench_pm", "starter_min"]:
        g[c] = g[c].fillna(0.0)
    pts_map = {(str(r.gid), str(r.team)): float(r.pts) for r in g.itertuples(index=False)}
    g["opp_pts"] = [pts_map.get((str(r.gid), str(r.opp)), np.nan) for r in g.itertuples(index=False)]
    g["poss"] = g["fga"] + 0.44 * g["fta"] + g["tov"] - g["oreb"]
    g["pace_est"] = (240.0 * g["poss"] / g["tmin"].replace(0, np.nan)).clip(80, 135).fillna(100.0)
    g["bench_share"] = g["bench_min"] / g["tmin"].replace(0, np.nan)
    g["bench_pts_share"] = g["bench_pts"] / g["pts"].replace(0, np.nan)
    g["bench_pm48"] = g["bench_pm"] / g["bench_min"].replace(0, np.nan) * 48.0
    g["team_pm"] = g["pm"]
    g["margin"] = g["pts"] - g["opp_pts"]
    g["blowout"] = (g["margin"].abs() >= 15).astype(int)
    for c in ["bench_share", "bench_pts_share", "bench_pm48", "margin"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    idx = P.build_box_index(pg, g)
    # preserve extended team table
    idx["tg_ext"] = g
    team_ext = {}
    for team, grp in g.groupby("team", sort=False):
        grp = grp.sort_values(["date_ord", "gid"])
        team_ext[str(team)] = {
            "date": grp["date_ord"].to_numpy(float),
            "gid": grp["gid"].astype(str).to_numpy(),
            "bench_pm48": grp["bench_pm48"].to_numpy(float),
            "bench_pts_share": grp["bench_pts_share"].to_numpy(float),
            "bench_share": grp["bench_share"].to_numpy(float),
            "margin": grp["margin"].to_numpy(float),
            "blowout": grp["blowout"].to_numpy(float),
        }
    idx["team_ext"] = team_ext
    log(f"Box index built: team rows={len(g):,}, play rows={len(idx['play']):,}")
    return idx, pg


def parse_pbp_enhanced(pg):
    """Parse substitutions -> intervals + usage events. Mirrors FBQ-658 parser."""
    starters = {}
    for r in pg.itertuples(index=False):
        try:
            played = int(pd.to_numeric(getattr(r, "played", 1), errors="coerce") or 0)
            st = int(pd.to_numeric(getattr(r, "starter", 0), errors="coerce") or 0)
        except Exception:
            continue
        if played == 1 and st == 1:
            starters.setdefault((str(r.gid), F550.norm_team(r.team)), set()).add(str(r.pid))
    files = [(p, "slim") for p in sorted(glob.glob(SLIM_SUMMARY_GLOB))]
    files += [(p, "raw") for p in sorted(glob.glob(RAW_SUMMARY_GLOB))]
    intervals = {}
    usage = {}
    games_seen = set()
    n_ok = 0
    n_sub = 0
    n_usage = 0
    for path, kind in files:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id", ""))
            tmap = {str(c["id"]): F550.norm_team(c["abbr"])
                    for c in (d.get("competitors") or [])
                    if c.get("id") is not None and c.get("abbr")}
            plays = d.get("plays") or []
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            comps = hdr.get("competitions") or [{}]
            comp = comps[0] if comps else {}
            tmap = {}
            for c in (comp.get("competitors") or []):
                tm = c.get("team") or {}
                if tm.get("id") is not None and tm.get("abbreviation"):
                    tmap[str(tm["id"])] = F550.norm_team(tm["abbreviation"])
            plays = d.get("plays") or []
        if not gid or not tmap or not plays:
            continue
        if not any(starters.get((gid, t)) for t in tmap.values()):
            continue
        n_ok += 1
        games_seen.add(gid)
        state = {t: {pid: 0.0 for pid in starters.get((gid, t), set())} for t in tmap.values()}
        last_elapsed = 0.0
        max_period = 4
        for pl in plays:
            if kind == "slim":
                p = pl.get("p")
                c = pl.get("c")
                typ = str(pl.get("t", ""))
                tid = str(pl.get("tm", ""))
                ath = pl.get("ath") or []
                in_pid = str(ath[0]) if len(ath) > 0 and ath[0] is not None else ""
                out_pid = str(ath[1]) if len(ath) > 1 and ath[1] is not None else ""
                txt = str(pl.get("x", "") or "")
                short = typ
            else:
                per = pl.get("period") or {}
                clk = pl.get("clock") or {}
                p = per.get("number") if isinstance(per, dict) else per
                c = clk.get("displayValue") if isinstance(clk, dict) else clk
                typ = str((pl.get("type") or {}).get("text", "") or pl.get("shortDescription", ""))
                tid_raw = pl.get("team")
                tid = str((tid_raw or {}).get("id", "") if isinstance(tid_raw, dict) else (tid_raw or ""))
                parts = pl.get("participants") or []

                def _ath(x):
                    if isinstance(x, dict):
                        return str((x.get("athlete") or {}).get("id", "") or "")
                    return str(x) if x is not None else ""

                in_pid = _ath(parts[0]) if len(parts) > 0 else ""
                out_pid = _ath(parts[1]) if len(parts) > 1 else ""
                txt = str(pl.get("text", "") or "")
                short = str(pl.get("shortDescription", "") or "")
            if p is not None:
                try:
                    max_period = max(max_period, int(p))
                except Exception:
                    pass
            elapsed = P._play_elapsed(p, c)
            if elapsed is None:
                continue
            last_elapsed = max(last_elapsed, float(elapsed))
            team = tmap.get(str(tid))
            if not team:
                continue
            if typ == "Substitution":
                n_sub += 1
                st = state.setdefault(team, {})
                if out_pid and out_pid in st and st[out_pid] is not None:
                    s0 = st[out_pid]
                    if elapsed > s0:
                        intervals.setdefault((gid, team, out_pid), []).append((float(s0), float(elapsed)))
                    st[out_pid] = None
                if in_pid and (in_pid not in st or st[in_pid] is None):
                    st[in_pid] = float(elapsed)
                continue
            # usage-event extraction (FGA=1, FTA=0.44, TOV=1)
            w = 0.0
            low = typ.lower()
            lowtxt = txt.lower()
            if low.startswith("free throw"):
                w = 0.44
            elif ("turnover" in low) or ("turnover" in short.lower()):
                w = 1.0
            elif ("jumpball" not in low and "rebound" not in low and "foul" not in low and
                  "substitution" not in low and "timeout" not in low and
                  any(k in low for k in ("shot", "layup", "dunk", "hook", "tip",
                                         "finger roll", "alley oop", "fade away")) and
                  ("makes" in lowtxt or "misses" in lowtxt or " make" in lowtxt or " miss" in lowtxt)):
                w = 1.0
            if w > 0.0 and in_pid:
                usage.setdefault((gid, team, in_pid), []).append((float(elapsed), w))
                n_usage += 1
        end_elapsed = 2880.0 if max_period <= 4 else 2880.0 + (max_period - 4) * 300.0
        end_elapsed = max(end_elapsed, last_elapsed)
        for team, st in state.items():
            for pid, s0 in st.items():
                if s0 is not None and end_elapsed > s0:
                    intervals.setdefault((gid, team, pid), []).append((float(s0), float(end_elapsed)))
    log(f"PBP enhanced parsed: files_ok={n_ok}, games={len(games_seen)}, subs={n_sub}, "
        f"intervals_keys={len(intervals)}, usage_events={n_usage}")
    return intervals, usage, starters


def build_pbp_player_metrics(intervals, usage, starters):
    """Per (gid,team,pid): on_sec, bench3_sec, first_action_sec, usage events."""
    by_gt = collections.defaultdict(list)
    for (gid, team, pid), ivs in intervals.items():
        by_gt[(gid, team)].append((pid, sorted(ivs)))
    pbp_pm = {}
    for (gid, team), plist in by_gt.items():
        st = starters.get((gid, team), set())
        events = collections.defaultdict(list)
        for pid, ivs in plist:
            for a, b in ivs:
                if b > a:
                    events[a].append((pid, 1))
                    events[b].append((pid, -1))
        times = sorted(events.keys())
        active = set()
        on_tot = collections.defaultdict(float)
        on_b3 = collections.defaultdict(float)
        for i in range(len(times) - 1):
            t = times[i]
            for pid, dlt in events[t]:
                if dlt == 1:
                    active.add(pid)
                else:
                    active.discard(pid)
            t2 = times[i + 1]
            if t2 <= t or not active:
                continue
            dur = t2 - t
            n_bench_active = sum(1 for q in active if q not in st)
            for q in active:
                on_tot[q] += dur
                bench_others = n_bench_active - (0 if q in st else 1)
                if bench_others >= 3:
                    on_b3[q] += dur
        for pid, ivs in plist:
            if not ivs:
                continue
            if pid in st:
                first_sec = ivs[0][1]
            else:
                first_sec = ivs[0][0]
            pbp_pm[(gid, team, pid)] = {
                "on_sec": float(on_tot.get(pid, 0.0)),
                "bench3_sec": float(on_b3.get(pid, 0.0)),
                "first_action_sec": float(first_sec),
                "starter": 1 if pid in st else 0,
            }
    return pbp_pm, by_gt


def in_interval(t, ivs):
    lo, hi = 0, len(ivs) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        a, b = ivs[mid]
        if t < a:
            hi = mid - 1
        elif t >= b:
            lo = mid + 1
        else:
            return True
    return False


def pair_game_pbp(intervals, usage, pbp_pm, gid, team, pid1, pid2):
    i1 = intervals.get((gid, team, pid1))
    i2 = intervals.get((gid, team, pid2))
    if not i1 or not i2:
        return None
    on1 = sum(b - a for a, b in i1) / 60.0
    on2 = sum(b - a for a, b in i2) / 60.0
    ov = P._overlap_seconds(i1, i2) / 60.0
    stg = max(0.0, on1 + on2 - 2.0 * ov)
    denom = on1 + on2
    stagger_share = stg / denom if denom > 1e-6 else np.nan
    overlap_share = 2.0 * ov / denom if denom > 1e-6 else np.nan
    out = {
        "on1_min": on1, "on2_min": on2, "overlap_min": ov, "stagger_min": stg,
        "stagger_share": stagger_share, "overlap_share": overlap_share,
    }
    # bench3 shares
    for tag, pid in [("1", pid1), ("2", pid2)]:
        pm = pbp_pm.get((gid, team, pid))
        if pm and pm["on_sec"] > 0:
            out[f"bench3_share{tag}"] = pm["bench3_sec"] / pm["on_sec"]
            out[f"first_action_min{tag}"] = pm["first_action_sec"] / 60.0
        else:
            out[f"bench3_share{tag}"] = np.nan
            out[f"first_action_min{tag}"] = np.nan
    # usage gap while other star sits
    for tag, pid, other_iv in [("1", pid1, i2), ("2", pid2, i1)]:
        ev = usage.get((gid, team, pid)) or []
        if not ev:
            out[f"usg_gap{tag}"] = np.nan
            continue
        w_on = 0.0
        w_off = 0.0
        for t, w in ev:
            if in_interval(t, other_iv):
                w_on += w
            else:
                w_off += w
        ov_min = ov if pid == pid1 else ov
        own_on = on1 if pid == pid1 else on2
        off_min = max(own_on - ov_min, 1e-6)
        on_min = max(ov_min, 1e-6)
        if off_min > 0.05 and on_min > 0.05:
            out[f"usg_gap{tag}"] = (w_off / off_min) - (w_on / on_min)
        else:
            out[f"usg_gap{tag}"] = np.nan
    return out


def augment_panel(df, idx, pbp, market):
    """Add box-proxy stagger/bench, PBP rolling features, game context."""
    if len(df) == 0:
        return df
    df = df.copy()
    pid1 = df["pid1"].astype(str).to_numpy()
    pid2 = df["pid2"].astype(str).to_numpy()
    team = df["team"].astype(str).to_numpy()
    gid = df["gid"].astype(str).to_numpy()
    date_ord = pd.to_numeric(df["date_ord"], errors="coerce").to_numpy(float)

    # --- box proxy stagger share and bench priors ---
    min1 = pd.to_numeric(df.get("min1"), errors="coerce").to_numpy(float)
    min2 = pd.to_numeric(df.get("min2"), errors="coerce").to_numpy(float)
    ov_p = pd.to_numeric(df.get("min_overlap_proxy"), errors="coerce").to_numpy(float)
    stg_p = pd.to_numeric(df.get("stagger_proxy"), errors="coerce").to_numpy(float)
    denom = np.maximum(min1 + min2, 1e-6)
    df["stagger_proxy_share"] = np.where(min1 + min2 > 1e-6, stg_p / denom, np.nan)
    df["overlap_proxy_share"] = np.where(min1 + min2 > 1e-6, ov_p / (0.5 * denom), np.nan)

    # player prior sd for residual standardization
    stat_key = "pts" if market == "pts" else ("ast" if market == "ast" else "pts")
    prior_sd1 = np.full(len(df), np.nan)
    prior_sd2 = np.full(len(df), np.nan)
    ph = idx["player_hist"]
    for i in range(len(df)):
        for tag, pid in [("1", pid1[i]), ("2", pid2[i])]:
            h = ph.get(str(pid))
            if h is None:
                continue
            e = int(np.searchsorted(h["date"], date_ord[i], side="left"))
            if e < MIN_PRIOR_GAMES:
                continue
            v = h[stat_key][max(0, e - 10):e]
            v = v[np.isfinite(v)]
            if len(v) >= 2 and np.std(v, ddof=1) > 1e-9:
                if tag == "1":
                    prior_sd1[i] = float(np.std(v, ddof=1))
                else:
                    prior_sd2[i] = float(np.std(v, ddof=1))
    df["prior_sd1"] = prior_sd1
    df["prior_sd2"] = prior_sd2
    df["resid1"] = (pd.to_numeric(df["actual1"], errors="coerce") - pd.to_numeric(df["line1"], errors="coerce")) / np.maximum(prior_sd1, 1.0)
    df["resid2"] = (pd.to_numeric(df["actual2"], errors="coerce") - pd.to_numeric(df["line2"], errors="coerce")) / np.maximum(prior_sd2, 1.0)

    # team prior bench features + current-game outcome context
    te = idx["team_ext"]
    bench_pm, bench_pts_sh, bench_min_sh, margin_prior, blow_rate = (
        np.full(len(df), np.nan) for _ in range(5))
    final_margin = np.full(len(df), np.nan)
    is_blowout = np.full(len(df), np.nan)
    for i in range(len(df)):
        h = te.get(str(team[i]))
        if h is None or len(h["date"]) == 0:
            continue
        e = int(np.searchsorted(h["date"], date_ord[i], side="left"))
        sl = slice(max(0, e - 10), e)
        if e >= 1:
            vals = h["bench_pm48"][sl]
            vals = vals[np.isfinite(vals)]
            if len(vals):
                bench_pm[i] = float(np.mean(vals))
            vals = h["bench_pts_share"][sl]
            vals = vals[np.isfinite(vals)]
            if len(vals):
                bench_pts_sh[i] = float(np.mean(vals))
            vals = h["bench_share"][sl]
            vals = vals[np.isfinite(vals)]
            if len(vals):
                bench_min_sh[i] = float(np.mean(vals))
            vals = h["margin"][sl]
            vals = vals[np.isfinite(vals)]
            if len(vals):
                margin_prior[i] = float(np.mean(vals))
            vals = h["blowout"][sl]
            vals = vals[np.isfinite(vals)]
            if len(vals):
                blow_rate[i] = float(np.mean(vals))
        # current game index
        cur = np.where((h["gid"] == str(gid[i])))[0]
        if len(cur):
            j = int(cur[0])
            final_margin[i] = float(h["margin"][j]) if np.isfinite(h["margin"][j]) else np.nan
            is_blowout[i] = float(h["blowout"][j]) if np.isfinite(h["blowout"][j]) else np.nan
    df["bench_net_rating_prior10"] = bench_pm
    df["bench_pts_share_prior10"] = bench_pts_sh
    df["bench_min_share_prior10"] = bench_min_sh
    df["team_margin_prior10"] = margin_prior
    df["blowout_rate_prior10"] = blow_rate
    df["final_margin"] = final_margin
    df["is_blowout"] = is_blowout
    df["non_blowout"] = np.where(np.isfinite(is_blowout), (is_blowout < 0.5).astype(float), np.nan)
    df["abs_spread"] = pd.to_numeric(df.get("abs_spread"), errors="coerce")
    df["close_spread"] = (df["abs_spread"] <= 8.0).astype(float)

    # --- PBP rolling prior features ---
    intervals = pbp["intervals"]
    usage = pbp["usage"]
    pbp_pm = pbp["pbp_pm"]
    team_hist = idx["team_hist"]
    pm_keys = ["stagger_share", "overlap_min", "stagger_min"]
    pm_out = ["bench3_share1", "bench3_share2", "first_action_min1", "first_action_min2",
              "usg_gap1", "usg_gap2"]
    agg = {k: np.full(len(df), np.nan) for k in pm_keys + pm_out}
    n_pair = np.zeros(len(df), dtype=float)
    n_player = np.zeros(len(df), dtype=float)
    # same-game columns (validation)
    sg = {k: np.full(len(df), np.nan) for k in pm_keys + pm_out}
    cache = {}

    def get_pg(g, t, p1, p2):
        key = (g, t, p1, p2)
        if key not in cache:
            cache[key] = pair_game_pbp(intervals, usage, pbp_pm, g, t, p1, p2)
        return cache[key]

    for i in range(len(df)):
        t = str(team[i])
        th = team_hist.get(t)
        if th is None:
            continue
        e = int(np.searchsorted(th["date"], date_ord[i], side="left"))
        gids = th["gid"][max(0, e - 10):e]
        p1, p2 = str(pid1[i]), str(pid2[i])
        vals = {k: [] for k in pm_keys + pm_out}
        had_pair = 0
        had_player = 0
        for gg in gids:
            gg = str(gg)
            r = get_pg(gg, t, p1, p2)
            if r is not None:
                had_pair += 1
                for k in pm_keys:
                    v = r.get(k)
                    if v is not None and np.isfinite(v):
                        vals[k].append(v)
                for k in pm_out:
                    v = r.get(k)
                    if v is not None and np.isfinite(v):
                        vals[k].append(v)
                had_player += 1
            else:
                for k in pm_out:
                    pass
        # player-level priors can exist even if pair intervals missing -> use pbp_pm directly
        for tag, p in [("1", p1), ("2", p2)]:
            b3 = []
            fa = []
            for gg in gids:
                mm = pbp_pm.get((str(gg), t, p))
                if mm and mm["on_sec"] > 0:
                    b3.append(mm["bench3_sec"] / mm["on_sec"])
                    fa.append(mm["first_action_sec"] / 60.0)
            if b3:
                agg[f"bench3_share{tag}"][i] = float(np.mean(b3))
                had_player = max(had_player, 1)
            if fa:
                agg[f"first_action_min{tag}"][i] = float(np.mean(fa))
        for k in pm_keys + pm_out:
            if vals[k]:
                agg[k][i] = float(np.mean(vals[k]))
        n_pair[i] = had_pair
        n_player[i] = had_player
        # same-game (current game)
        rcur = get_pg(str(gid[i]), t, p1, p2)
        if rcur is not None:
            for k in pm_keys + pm_out:
                v = rcur.get(k)
                if v is not None and np.isfinite(v):
                    sg[k][i] = v

    for k in pm_keys + pm_out:
        df[f"pbp_{k}_prior"] = agg[k]
        df[f"pbp_{k}_same"] = sg[k]
    df["pbp_avail_n"] = n_pair
    df["pbp_player_avail_n"] = n_player
    # compact aliases used by models
    df["pbp_stagger_share_prior"] = df["pbp_stagger_share_prior"]
    df["pbp_first_sub_min_prior"] = np.nanmean(
        np.vstack([df["pbp_first_action_min1_prior"].to_numpy(float),
                   df["pbp_first_action_min2_prior"].to_numpy(float)]), axis=0)
    df["pbp_bench3_share_prior"] = np.nanmean(
        np.vstack([df["pbp_bench3_share1_prior"].to_numpy(float),
                   df["pbp_bench3_share2_prior"].to_numpy(float)]), axis=0)
    df["pbp_usg_gap_prior"] = np.nanmean(
        np.vstack([df["pbp_usg_gap1_prior"].to_numpy(float),
                   df["pbp_usg_gap2_prior"].to_numpy(float)]), axis=0)
    return df


def add_hist_asks(frames):
    con = P.duckdb.connect()
    legs = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, lower(trim(entity)) player_key,
               CAST(line AS DOUBLE) line, upper(CAST(side AS VARCHAR)) side,
               CAST(ask AS DOUBLE) ask, CAST(fair AS DOUBLE) fair, market
        FROM read_parquet('{LEGS_PATH}')
        WHERE sport='NBA' AND price_source='consensus_main' AND alt_dist=0
          AND market IN ('pts','ast') AND side IN ('YES','NO')
    """).fetchdf()
    for mk in ("pts", "ast"):
        l = legs[legs["market"] == mk]
        yes = l[l["side"] == "YES"].set_index(["gid", "player_key", "line"])["ask"].to_dict()
        no = l[l["side"] == "NO"].set_index(["gid", "player_key", "line"])["ask"].to_dict()
        df = frames[mk].copy()
        k1 = list(zip(df["gid"].astype(str), df["player1"].astype(str).str.lower().str.strip(),
                      df["line1"].astype(float)))
        k2 = list(zip(df["gid"].astype(str), df["player2"].astype(str).str.lower().str.strip(),
                      df["line2"].astype(float)))
        df["ask_yes1"] = [yes.get(k, np.nan) for k in k1]
        df["ask_no1"] = [no.get(k, np.nan) for k in k1]
        df["ask_yes2"] = [yes.get(k, np.nan) for k in k2]
        df["ask_no2"] = [no.get(k, np.nan) for k in k2]
        frames[mk] = df
    return frames


# ---------------------------------------------------------------------------
# Copula models
# ---------------------------------------------------------------------------

def fit_copula_quick(p1, p2, obs, kind="gauss"):
    return P.fit_copula(p1, p2, obs, kind)


def tercile_bounds(x, min_frac=0.25):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 30:
        return None
    q = np.nanquantile(x, [1.0 / 3.0, 2.0 / 3.0])
    if not np.all(np.isfinite(q)) or q[0] >= q[1]:
        return None
    return float(q[0]), float(q[1])


def assign_tercile(x, bounds):
    x = np.asarray(x, float)
    if bounds is None:
        return np.zeros(len(x), dtype=int)
    q0, q1 = bounds
    out = np.ones(len(x), dtype=int)
    out[~np.isfinite(x)] = 1
    out[x <= q0] = 0
    out[x > q1] = 2
    return out


def fit_tercile_rhos(tr, stagger_feat):
    bounds = tercile_bounds(tr[stagger_feat].to_numpy(float))
    if bounds is None:
        r, _, _ = fit_copula_quick(tr["p1"], tr["p2"], tr["obs_code"], "gauss")
        return bounds, {0: r, 1: r, 2: r}
    g = assign_tercile(tr[stagger_feat].to_numpy(float), bounds)
    rhos = {}
    glob_r, _, _ = fit_copula_quick(tr["p1"], tr["p2"], tr["obs_code"], "gauss")
    for gi in (0, 1, 2):
        sub = tr[g == gi]
        if len(sub) >= 25:
            r, _, _ = fit_copula_quick(sub["p1"], sub["p2"], sub["obs_code"], "gauss")
            rhos[gi] = float(r)
        else:
            rhos[gi] = float(glob_r)
    return bounds, rhos


def predict_tercile_cells(df, bounds, rhos):
    p1 = df["p1"].to_numpy(float)
    p2 = df["p2"].to_numpy(float)
    n = len(df)
    if bounds is None:
        r = rhos.get(1, 0.0)
        return copula_cells_gauss_rho(p1, p2, np.full(n, r))
    group = assign_tercile(df["_stagger_feat"].to_numpy(float), bounds)
    rho_vec = np.array([float(rhos.get(int(gi), 0.0)) for gi in group], float)
    return copula_cells_gauss_rho(p1, p2, rho_vec)


def fit_cont_copula(tr, feats, reg=1e-3):
    p1 = clip_prob(tr["p1"].to_numpy(float))
    p2 = clip_prob(tr["p2"].to_numpy(float))
    obs = tr["obs_code"].to_numpy(int)
    rows = np.arange(len(obs))
    zs, zparams = [], []
    for f in feats:
        med, mu, sd = zscore_fit(tr[f].to_numpy(float))
        zparams.append((med, mu, sd))
        zs.append(zscore_apply(tr[f].to_numpy(float), med, mu, sd))
    Z = np.column_stack(zs) if zs else np.zeros((len(tr), 0))

    def unpack(theta):
        z = theta[0] + Z @ theta[1:]
        rho = 0.9 * np.tanh(z)
        return rho

    def obj(theta):
        rho = unpack(theta)
        cells = copula_cells_gauss_rho(p1, p2, rho)
        pact = cells[rows, obs]
        nll = -float(np.mean(np.log(np.clip(pact, 1e-9, 1.0))))
        pen = reg * float(np.sum(np.asarray(theta[1:]) ** 2)) if len(theta) > 1 else 0.0
        return nll + pen

    init = np.zeros(1 + len(feats))
    init[0] = 0.0
    bounds = [(-3.0, 3.0)] * len(init)
    res = minimize(obj, init, method="L-BFGS-B", bounds=bounds, options={"maxiter": 120})
    theta = np.asarray(res.x, float)
    nll = obj(theta)
    return {"theta": theta, "zparams": zparams, "feats": list(feats), "nll": float(nll),
            "converged": bool(res.success)}


def predict_cont_rho(df, fit):
    z = np.full(len(df), fit["theta"][0], dtype=float)
    for j, f in enumerate(fit["feats"]):
        med, mu, sd = fit["zparams"][j]
        z = z + fit["theta"][1 + j] * zscore_apply(df[f].to_numpy(float), med, mu, sd)
    return 0.9 * np.tanh(z)


def copula_cells_from_rho(p1, p2, rho):
    return copula_cells_gauss_rho(p1, p2, rho)


def fit_marg_offset(tr, feat_cols, p_col, y_col, C=1.0):
    p = clip_prob(tr[p_col].to_numpy(float))
    off = P.logit_arr(p)
    X = tr.reindex(columns=feat_cols).to_numpy(float)
    m = P.OffsetLogit(C=C).fit(X, tr[y_col].to_numpy(float), off)
    return m


def predict_marg_offset(fit, df, feat_cols, p_col):
    p = clip_prob(df[p_col].to_numpy(float))
    off = P.logit_arr(p)
    X = df.reindex(columns=feat_cols).to_numpy(float)
    return fit.predict(X, off)


def fit_predict_models(tr, te, cfg):
    """Fit all dependence models on train and return prediction dict + fits."""
    tr = tr.reset_index(drop=True).copy()
    te = te.reset_index(drop=True).copy()
    stagger_feat = cfg["stagger_feat"]
    bench_feat = cfg["bench_feat"]
    tr["_stagger_feat"] = tr[stagger_feat]
    te["_stagger_feat"] = te[stagger_feat]
    p1_tr = tr["p1"].to_numpy(float)
    p2_tr = tr["p2"].to_numpy(float)
    obs_tr = tr["obs_code"].to_numpy(int)
    p1_te = te["p1"].to_numpy(float)
    p2_te = te["p2"].to_numpy(float)
    base_te = P.independent_cells(p1_te, p2_te)
    base_tr = P.independent_cells(p1_tr, p2_tr)

    preds = {"B1_MARKET": base_te}
    fits = {"B1_MARKET": None}

    # parent constant Gaussian / Student-t
    rho_g, _, _ = fit_copula_quick(p1_tr, p2_tr, obs_tr, "gauss")
    rho_t, _, nu_t = fit_copula_quick(p1_tr, p2_tr, obs_tr, "student_t")
    cells_pg = P.copula_cells(p1_te, p2_te, "gauss", rho_g)
    cells_pt = P.copula_cells(p1_te, p2_te, "student_t", rho_t, nu_t if nu_t else 5.0)
    preds["PARENT_GAUSS"] = cells_pg / cells_pg.sum(axis=1, keepdims=True)
    preds["PARENT_T"] = cells_pt / cells_pt.sum(axis=1, keepdims=True)
    # train H1 cells for creative scan offsets
    rho_h1_tr = predict_cont_rho(tr, fit_cont_copula(tr, [stagger_feat]))
    tr_preds = {"H1_CONT": copula_cells_from_rho(p1_tr, p2_tr, rho_h1_tr)}
    fits["PARENT_GAUSS"] = {"rho_gauss": float(rho_g), "n_train": len(tr)}
    fits["PARENT_T"] = {"rho_t": float(rho_t), "nu_t": nu_t, "n_train": len(tr)}

    # H1 tercile
    bounds, rhos = fit_tercile_rhos(tr, stagger_feat)
    cells_terc = predict_tercile_cells(te, bounds, rhos)
    preds["H1_TERC"] = cells_terc
    fits["H1_TERC"] = {"bounds": bounds, "rhos": {str(k): v for k, v in rhos.items()},
                       "n_train": len(tr),
                       "tercile_n_train": {
                           str(g): int((assign_tercile(tr[stagger_feat].to_numpy(float), bounds) == g).sum())
                           for g in (0, 1, 2)}}

    # H1 continuous
    fit_h1 = fit_cont_copula(tr, [stagger_feat])
    rho_h1 = predict_cont_rho(te, fit_h1)
    cells_h1 = copula_cells_from_rho(p1_te, p2_te, rho_h1)
    preds["H1_CONT"] = cells_h1
    tr_preds["H1_CONT"] = copula_cells_from_rho(p1_tr, p2_tr, predict_cont_rho(tr, fit_h1))
    fits["H1_CONT"] = {k: fit_h1[k] for k in ("theta", "feats", "nll", "converged")}
    fits["H1_CONT"]["zparams"] = fit_h1["zparams"]
    fits["H1_CONT"]["n_train"] = len(tr)

    # H1 with pregame spread control
    fit_sp = fit_cont_copula(tr, [stagger_feat, "abs_spread"])
    rho_sp = predict_cont_rho(te, fit_sp)
    cells_sp = copula_cells_from_rho(p1_te, p2_te, rho_sp)
    preds["H1_SPREAD_CTRL"] = cells_sp
    fits["H1_SPREAD_CTRL"] = {k: fit_sp[k] for k in ("theta", "feats", "nll", "converged")}
    fits["H1_SPREAD_CTRL"]["zparams"] = fit_sp["zparams"]
    fits["H1_SPREAD_CTRL"]["n_train"] = len(tr)

    # H2 continuous interaction stagger x bench
    fit_h2 = fit_cont_copula(tr, [stagger_feat, bench_feat])
    # add explicit interaction term
    med_s, mu_s, sd_s = zscore_fit(tr[stagger_feat].to_numpy(float))
    med_b, mu_b, sd_b = zscore_fit(tr[bench_feat].to_numpy(float))
    tr["_inter"] = zscore_apply(tr[stagger_feat].to_numpy(float), med_s, mu_s, sd_s) * \
                   zscore_apply(tr[bench_feat].to_numpy(float), med_b, mu_b, sd_b)
    te["_inter"] = zscore_apply(te[stagger_feat].to_numpy(float), med_s, mu_s, sd_s) * \
                   zscore_apply(te[bench_feat].to_numpy(float), med_b, mu_b, sd_b)
    fit_h2i = fit_cont_copula(tr, [stagger_feat, bench_feat, "_inter"])
    rho_h2 = predict_cont_rho(te, fit_h2i)
    cells_h2 = copula_cells_from_rho(p1_te, p2_te, rho_h2)
    preds["H2_CONT"] = cells_h2
    fits["H2_CONT"] = {k: fit_h2i[k] for k in ("theta", "feats", "nll", "converged")}
    fits["H2_CONT"]["zparams"] = fit_h2i["zparams"]
    fits["H2_CONT"]["n_train"] = len(tr)

    # H2 marginal offset term (stagger, bench, interaction) + H1 dependence
    tr["_zs"] = zscore_apply(tr[stagger_feat].to_numpy(float), med_s, mu_s, sd_s)
    tr["_zb"] = zscore_apply(tr[bench_feat].to_numpy(float), med_b, mu_b, sd_b)
    te["_zs"] = zscore_apply(te[stagger_feat].to_numpy(float), med_s, mu_s, sd_s)
    te["_zb"] = zscore_apply(te[bench_feat].to_numpy(float), med_b, mu_b, sd_b)
    tr["_zs_zb"] = tr["_zs"] * tr["_zb"]
    te["_zs_zb"] = te["_zs"] * te["_zb"]
    m1 = fit_marg_offset(tr, ["_zs", "_zb", "_zs_zb"], "p1", "y1")
    m2 = fit_marg_offset(tr, ["_zs", "_zb", "_zs_zb"], "p2", "y2")
    p1_adj = predict_marg_offset(m1, te, ["_zs", "_zb", "_zs_zb"], "p1")
    p2_adj = predict_marg_offset(m2, te, ["_zs", "_zb", "_zs_zb"], "p2")
    cells_m = copula_cells_from_rho(p1_adj, p2_adj, rho_h1)
    preds["H2_MARG"] = cells_m
    fits["H2_MARG"] = {"w1": m1.w.tolist(), "w2": m2.w.tolist(), "n_train": len(tr)}

    return preds, fits, base_te, tr, te, tr_preds


def eval_models(te, preds, base_cells):
    obs = te["obs_code"].to_numpy(int)
    gid = te["gid"].astype(str).to_numpy()
    date = te["date"].astype(str).to_numpy()
    rows = np.arange(len(obs))
    out = {}
    for mname, cells in preds.items():
        cells = np.clip(cells, 1e-9, 1.0)
        cells = cells / cells.sum(axis=1, keepdims=True)
        mc = {}
        for cname in TARGET_CELLS:
            ci = CELL_IDX[cname]
            y = (obs == ci).astype(float)
            pm = cells[:, ci]
            pb = base_cells[:, ci]
            ev = F550.boot_two_metrics(y, pm, pb, gid, date,
                                       seed=SEED + 17 * ci + 3 * len(mname), B=B_BOOT)
            mc[cname] = ev
        loss_m = -np.log(np.clip(cells[rows, obs], 1e-9, 1.0))
        loss_b = -np.log(np.clip(base_cells[rows, obs], 1e-9, 1.0))
        jll = boot_loss_diff(loss_m, loss_b, gid, date, seed=SEED + 91 + len(mname), B=B_BOOT)
        out[mname] = {"cells": mc, "joint_logloss": jll}
    return out


def add_formal(formal, family, market, fold, cell, model, metric, ev, claimable=None):
    if metric == "joint_logloss":
        d = ev["delta"]; ci_g = ev["ci_gid"]; ci_d = ev["ci_date"]; p = ev["p_cons"]
        n = ev["n"]
    else:
        d = ev["d_brier"] if metric == "brier" else ev["d_ll"]
        ci_g = ev["ci_gid"]["d_brier"] if metric == "brier" else ev["ci_gid"]["d_ll"]
        ci_d = ev["ci_date"]["d_brier"] if metric == "brier" else ev["ci_date"]["d_ll"]
        p = ev["p_cons"]["d_brier"] if metric == "brier" else ev["p_cons"]["d_ll"]
        n = ev["n"]
    formal.append({
        "family": family, "market": market, "fold": fold, "cell": cell, "model": model,
        "metric": metric, "n": int(n), "delta": float(d) if d is not None else None,
        "ci_gid": ci_g, "ci_date": ci_d, "p": p,
        "pass_ci_both_neg": bool(ci_g[0] is not None and ci_g[1] is not None and ci_g[1] < 0 and
                                 ci_d[0] is not None and ci_d[1] is not None and ci_d[1] < 0),
        "pass_ci_both_pos": bool(ci_g[0] is not None and ci_g[1] is not None and ci_g[0] > 0 and
                                 ci_d[0] is not None and ci_d[1] is not None and ci_d[0] > 0),
        "claimable": claimable,
    })


def eval_fold(tr, te, cfg, formal, market, fold):
    if len(tr) < 40 or len(te) < 20:
        return {"error": "insufficient_rows", "n_train": int(len(tr)), "n_test": int(len(te))}
    preds, fits, base_cells, tr2, te2, tr_preds = fit_predict_models(tr, te, cfg)
    ev = eval_models(te2, preds, base_cells)
    for mname in MODEL_NAMES:
        if mname not in ev:
            continue
        for cname in TARGET_CELLS:
            e = ev[mname]["cells"][cname]
            add_formal(formal, "PROB", market, fold, cname, mname, "brier", e)
            add_formal(formal, "PROB", market, fold, cname, mname, "logloss", e)
        add_formal(formal, "JOINT", market, fold, "ALL4", mname, "joint_logloss",
                   ev[mname]["joint_logloss"])
    return {"n_train": int(len(tr)), "n_test": int(len(te)), "fits": sanitize(fits),
            "eval": sanitize(ev), "preds": {k: v for k, v in preds.items()},
            "preds_train": tr_preds, "base_cells": base_cells, "te": te2}


def residual_corr_by_stagger(df, stagger_feat, bounds=None):
    """Observed residual correlation by stagger tercile (mechanism diagnostic)."""
    d = df.copy()
    if bounds is None:
        bounds = tercile_bounds(d[stagger_feat].to_numpy(float))
    g = assign_tercile(d[stagger_feat].to_numpy(float), bounds)
    out = {"bounds": list(bounds) if bounds else None, "terciles": {}}
    r = d[["resid1", "resid2"]].to_numpy(float)
    for gi in (0, 1, 2):
        m = (g == gi) & np.isfinite(r[:, 0]) & np.isfinite(r[:, 1])
        n = int(m.sum())
        if n >= 10:
            cc = float(np.corrcoef(r[m, 0], r[m, 1])[0, 1])
        else:
            cc = None
        out["terciles"][str(gi)] = {
            "n": n,
            "mean_stagger": float(np.nanmean(d[stagger_feat].to_numpy(float)[m])) if n else None,
            "resid_corr": cc,
            "mean_resid1": float(np.nanmean(r[m, 0])) if n else None,
            "mean_resid2": float(np.nanmean(r[m, 1])) if n else None,
            "both_hit_rate": float(np.mean((d["y1"].to_numpy(int)[m] == 1) &
                                           (d["y2"].to_numpy(int)[m] == 1))) if n else None,
            "both_over_expected_indep": float(np.mean(d["p1"].to_numpy(float)[m] *
                                                      d["p2"].to_numpy(float)[m])) if n else None,
        }
    return out


def creative_scan(tr, te, base_preds, base_train, formal, market, fold):
    """Walk-forward univariate creative variables on top of H1_CONT cells."""
    obs_te = te["obs_code"].to_numpy(int)
    obs_tr = tr["obs_code"].to_numpy(int)
    gid = te["gid"].astype(str).to_numpy()
    date = te["date"].astype(str).to_numpy()
    base_cells_te = base_preds["H1_CONT"]
    base_cells_tr = base_train["H1_CONT"] if isinstance(base_train, dict) and "H1_CONT" in base_train else None
    # refit H1_CONT on train for offsets (already have model preds? use market independent + fitted rho)
    # use in-fold H1_CONT predictions passed via base_preds on train too if available
    summary = {}
    for v in CREATIVE_VARS:
        if v not in tr.columns or v not in te.columns:
            continue
        trv = tr[v].to_numpy(float)
        tev = te[v].to_numpy(float)
        ok_tr = np.isfinite(trv)
        ok_te = np.isfinite(tev)
        if ok_tr.sum() < 50 or ok_te.sum() < 20:
            summary[v] = {"skipped": True, "n_train": int(ok_tr.sum()), "n_test": int(ok_te.sum())}
            continue
        med, mu, sd = zscore_fit(trv)
        tr_z = zscore_apply(trv, med, mu, sd)
        te_z = zscore_apply(tev, med, mu, sd)
        if base_cells_tr is None:
            base_cells_tr = P.independent_cells(tr["p1"].to_numpy(float), tr["p2"].to_numpy(float))
        outv = {"n_train": int(ok_tr.sum()), "n_test": int(ok_te.sum())}
        for cname in TARGET_CELLS:
            ci = CELL_IDX[cname]
            y_tr = (obs_tr == ci).astype(float)
            y_te = (obs_te == ci).astype(float)
            off_tr = P.logit_arr(np.clip(base_cells_tr[:, ci], 1e-6, 1 - 1e-6))
            off_te = P.logit_arr(np.clip(base_cells_te[:, ci], 1e-6, 1 - 1e-6))
            try:
                m = P.OffsetLogit(C=1.0).fit(tr_z.reshape(-1, 1), y_tr, off_tr)
                pm = m.predict(te_z.reshape(-1, 1), off_te)
            except Exception:
                continue
            ev = F550.boot_two_metrics(y_te, pm, base_cells_te[:, ci], gid, date,
                                       seed=SEED + 400 + len(v) * 7 + ci, B=B_BOOT)
            add_formal(formal, "CREATIVE_UNI", market, fold, cname, v, "brier", ev)
            add_formal(formal, "CREATIVE_UNI", market, fold, cname, v, "logloss", ev)
            outv[cname] = {"coef": float(m.w[0]) if len(m.w) else None,
                           "d_brier": ev["d_brier"], "d_ll": ev["d_ll"],
                           "p_cons_brier": ev["p_cons"]["d_brier"],
                           "ci_gid_brier": ev["ci_gid"]["d_brier"]}
        summary[v] = outv
    return summary


# ---------------------------------------------------------------------------
# ROI
# ---------------------------------------------------------------------------

def roi_summary(df, label, seed=0, min_n=MIN_ROI_N):
    if df is None or len(df) == 0:
        return {"label": label, "n": 0, "n_dates": 0, "claimable": False}
    y = df["y_cell"].to_numpy(float)
    ask = np.clip(df["combo_ask"].to_numpy(float), 0.01, 0.98)
    fee = taker_fee(ask)
    cost = ask + fee
    profit = y - cost
    stats = F550.boot_roi(profit, cost, df["gid"].astype(str).to_numpy(),
                          df["date"].astype(str).to_numpy(), seed=seed, B=B_BOOT)
    n_dates = int(df["date"].nunique())
    stake = float(np.sum(cost))
    pnl = float(np.sum(profit))
    return {
        "label": label, "n": int(len(df)), "n_dates": n_dates,
        "n_games": int(df["gid"].nunique()),
        "hit_rate": float(np.mean(y)), "mean_ask": float(np.mean(ask)),
        "mean_fee": float(np.mean(fee)), "mean_cost": float(np.mean(cost)),
        "stake_dollars": stake, "pnl_dollars": pnl,
        "roi_post_fee": stats.get("roi"), "ci_gid": stats.get("ci_gid"),
        "ci_date": stats.get("ci_date"), "p_le0_gid": stats.get("p_le0_gid"),
        "p_le0_date": stats.get("p_le0_date"), "p_le0_cons": stats.get("p_le0_cons"),
        "claimable": bool(n_dates >= 15 and len(df) >= min_n),
    }


def build_roi_panel(df, pred_cells, market, cut, is_f3):
    rows = []
    for cname in TARGET_CELLS:
        ci = CELL_IDX[cname]
        need = {
            "Y1Y2": ("ask_yes1", "ask_yes2"),
            "N1N2": ("ask_no1", "ask_no2"),
            "Y1N2": ("ask_yes1", "ask_no2"),
            "N1Y2": ("ask_no1", "ask_yes2"),
        }[cname]
        a1 = pd.to_numeric(df[need[0]], errors="coerce").to_numpy(float)
        a2 = pd.to_numeric(df[need[1]], errors="coerce").to_numpy(float)
        valid = np.isfinite(a1) & np.isfinite(a2) & (a1 > 0) & (a1 < 1) & (a2 > 0) & (a2 < 1)
        sub = df.loc[valid].copy().reset_index(drop=True)
        if len(sub) == 0:
            continue
        sub["cell"] = cname
        sub["market"] = market
        sub["combo_ask"] = np.clip(a1[valid] * a2[valid] * cut, 0.01, 0.98)
        sub["y_cell"] = (sub["obs_code"].to_numpy(int) == ci).astype(float)
        sub["model_p"] = pred_cells[valid, ci]
        rows.append(sub)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def run_roi_for_fold(df, preds, market, fold, cut, is_f3, formal, winner):
    cells = preds[winner]
    rp = build_roi_panel(df, cells, market, cut, is_f3)
    out = {}
    if len(rp) == 0:
        return out
    stag_med = float(np.nanmedian(df[BOX_STAGGER].to_numpy(float))) if len(df) else 0.5
    if is_f3 and "pbp_stagger_share_prior" in df.columns and np.isfinite(df["pbp_stagger_share_prior"]).sum() > 20:
        stag_med_pbp = float(np.nanmedian(df["pbp_stagger_share_prior"].to_numpy(float)))
    else:
        stag_med_pbp = None
    bench_med = float(np.nanmedian(df[BOX_BENCH].to_numpy(float))) if len(df) else 0.0
    for cname in TARGET_CELLS:
        sub_cell = rp[rp["cell"] == cname]
        if len(sub_cell) == 0:
            continue
        conds = {
            "ALL": sub_cell,
            "STAGGER_HIGH": sub_cell[sub_cell[BOX_STAGGER] > stag_med],
            "STAGGER_LOW": sub_cell[sub_cell[BOX_STAGGER] <= stag_med],
            "WEAK_BENCH": sub_cell[sub_cell[BOX_BENCH] < bench_med],
            "MODEL_EDGE": sub_cell[sub_cell["model_p"] > sub_cell["combo_ask"]],
            "NON_BLOWOUT": sub_cell[sub_cell["non_blowout"] >= 0.5] if "non_blowout" in sub_cell else sub_cell.iloc[0:0],
        }
        if stag_med_pbp is not None:
            conds["PBP_STAGGER_HIGH"] = sub_cell[sub_cell["pbp_stagger_share_prior"] > stag_med_pbp]
        for cname2, sub in conds.items():
            if len(sub) == 0:
                continue
            label = f"{cname}_{cname2}"
            rs = roi_summary(sub, f"{market}|{winner}|{fold}|CUT{cut}|{label}",
                             seed=SEED + 900 + len(market) + len(label))
            out[label] = rs
            formal.append({
                "family": "ROI", "market": market, "fold": fold, "cell": cname,
                "model": winner, "metric": f"roi_{cname2}", "n": int(rs["n"]),
                "delta": rs["roi_post_fee"], "ci_gid": rs["ci_gid"], "ci_date": rs["ci_date"],
                "p": rs["p_le0_cons"],
                "pass_ci_both_pos": bool(rs["ci_gid"][0] is not None and rs["ci_date"][0] is not None and
                                         rs["ci_gid"][0] > 0 and rs["ci_date"][0] > 0),
                "pass_ci_both_neg": False, "claimable": bool(is_f3 and rs["claimable"]),
                "cut": float(cut), "roi_label": label,
                "stake_dollars": rs.get("stake_dollars"), "pnl_dollars": rs.get("pnl_dollars"),
            })
    return out


# ---------------------------------------------------------------------------
# Ticket archive mapping
# ---------------------------------------------------------------------------

def parse_ticker_team(t):
    parts = str(t).split("-")
    if len(parts) < 3:
        return None, None, None
    series, game, suffix = parts[0], parts[1], parts[2]
    if not series.startswith("KXNBA") or series not in ("KXNBAPTS", "KXNBAAST", "KXNBAREB", "KXNBA3PT"):
        return None, None, None
    tm = suffix[:3] if len(suffix) >= 3 else suffix
    return series, game, tm


def map_real_tickets():
    res_map = {}
    if RESULTS_PATH.exists():
        with open(RESULTS_PATH) as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                tk = r.get("ticker")
                rr = str(r.get("result", "")).lower()
                if tk and rr in ("yes", "no"):
                    res_map[str(tk)] = 1 if rr == "yes" else 0
    rows_scanned = 0
    rows_with_nba_pair = 0
    pair_obs = []
    pnl_rows = 0
    pnl_stake = 0.0
    pnl_total = 0.0
    with open(COMBO_PATH) as fh:
        for line in fh:
            rows_scanned += 1
            try:
                r = json.loads(line)
            except Exception:
                continue
            legs = r.get("legs")
            if not isinstance(legs, list) or len(legs) < 2:
                continue
            legs_parsed = []
            for l in legs:
                if not isinstance(l, dict):
                    continue
                tk = l.get("ticker") or l.get("market_ticker")
                if not tk:
                    continue
                series, game, tm = parse_ticker_team(tk)
                if not series:
                    continue
                oc = None
                out = str(l.get("outcome", "")).lower()
                rr = str(l.get("result", "")).lower()
                if out in ("hit", "yes") or rr == "yes":
                    oc = 1
                elif out in ("miss", "no", "void") or rr in ("no", "void"):
                    oc = 0
                elif str(tk) in res_map:
                    oc = res_map[str(tk)]
                # implied price fields
                imp = None
                for kk in ("side_ask", "fill_yes_price", "yes_ask", "ask", "fair", "model_p", "est", "blend"):
                    vv = l.get(kk)
                    if vv is not None:
                        try:
                            fv = float(vv)
                            if 0 < fv < 1:
                                imp = fv
                                break
                        except Exception:
                            pass
                legs_parsed.append({"ticker": str(tk), "series": series, "game": game, "team": tm,
                                    "oc": oc, "imp": imp})
            if len(legs_parsed) < 2:
                continue
            # same-team same-game pairs among player prop legs
            found = False
            for i in range(len(legs_parsed)):
                for j in range(i + 1, len(legs_parsed)):
                    a, b = legs_parsed[i], legs_parsed[j]
                    if a["game"] != b["game"] or a["team"] != b["team"]:
                        continue
                    if a["oc"] is None or b["oc"] is None:
                        continue
                    found = True
                    joint = int(a["oc"] == 1 and b["oc"] == 1)
                    prod = (a["imp"] * b["imp"]) if (a["imp"] is not None and b["imp"] is not None) else None
                    pair_obs.append({"ticker_a": a["ticker"], "ticker_b": b["ticker"],
                                     "game": a["game"], "team": a["team"],
                                     "oc_a": a["oc"], "oc_b": b["oc"], "joint": joint,
                                     "indep_product": prod,
                                     "source": r.get("source"), "tag": r.get("tag")})
            if found:
                rows_with_nba_pair += 1
            # realized P&L if present
            if isinstance(r.get("pnl"), (int, float)) and isinstance(r.get("stake"), (int, float)):
                pnl_rows += 1
                pnl_stake += float(r["stake"])
                pnl_total += float(r["pnl"])
    n_pairs = len(pair_obs)
    if n_pairs:
        ja = np.array([p["joint"] for p in pair_obs], float)
        oa = np.array([p["oc_a"] for p in pair_obs], float)
        ob = np.array([p["oc_b"] for p in pair_obs], float)
        prods = [p["indep_product"] for p in pair_obs if p["indep_product"] is not None]
        out = {
            "rows_scanned": rows_scanned,
            "rows_with_same_team_nba_pair": rows_with_nba_pair,
            "same_team_pair_obs": n_pairs,
            "joint_hit_rate": float(np.mean(ja)),
            "leg_a_hit_rate": float(np.mean(oa)),
            "leg_b_hit_rate": float(np.mean(ob)),
            "mean_indep_product_price": float(np.mean(prods)) if prods else None,
            "n_with_price": len(prods),
            "joint_minus_indep_product": float(np.mean(ja) - np.mean(prods)) if prods else None,
            "pnl_rows": pnl_rows,
            "pnl_stake_dollars": pnl_stake if pnl_rows else None,
            "pnl_dollars": pnl_total if pnl_rows else None,
            "note": "report joint hit rates from archive; pA*pB shown only as a descriptive comparison",
        }
    else:
        out = {"rows_scanned": rows_scanned, "rows_with_same_team_nba_pair": 0,
               "same_team_pair_obs": 0, "note": "no settled same-team same-game NBA pair legs found"}
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator
# ---------------------------------------------------------------------------

def run_frozen_eval(pdf, label):
    fsum = {"preds_rows": 0, "variant": None, "panel": label}
    blind = None
    try:
        if pdf is None or len(pdf) < 50:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind
        WORK.mkdir(parents=True, exist_ok=True)
        pdf.to_csv(TMP_PREDS, index=False)
        variant = f"FBQ775_PRIMARY_{label}"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ775_BENCH_STAGGER", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0",
                    "pnl_post_fee_usd", "capital_pre_fee_usd", "fees_total_usd"]
            fsum["variant"] = variant
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            if claimed:
                json.dump(claimed, open(TMP_CLAIM, "w"))
                bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                        "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                        "--liquidity", "taker", "--fee-series", "standard",
                        "--stake", "contract", "--json"]
                br = subprocess.run(bcmd, capture_output=True, text=True)
                try:
                    bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                        "result": "UNPARSED", "stdout": br.stdout[-600:],
                        "stderr": br.stderr[-300:], "code": br.returncode}
                except Exception:
                    bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                          "stderr": br.stderr[-300:]}
                if isinstance(bj, dict):
                    blind = {k: bj.get(k) for k in
                             ["result", "tol", "n_recomputed", "split", "comparisons",
                              "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.unlink(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    WORK.mkdir(parents=True, exist_ok=True)
    idx, pg = load_box_index()
    intervals, usage, starters = parse_pbp_enhanced(pg)
    pbp_pm, by_gt = build_pbp_player_metrics(intervals, usage, starters)
    pbp = {"intervals": intervals, "usage": usage, "pbp_pm": pbp_pm, "by_gt": by_gt}
    idx["pbp_intervals"] = intervals
    pbp_audit = {"n_games": int(len({k[0] for k in intervals})),
                 "n_intervals_keys": int(len(intervals)),
                 "n_player_game_metrics": int(len(pbp_pm)),
                 "usage_event_players": int(len(usage))}

    frames, hist_audit = P.load_hist_panel(idx)
    frames = add_hist_asks(frames)
    f3obj = P.build_f3(idx)
    f3_frames = f3obj["frames"]
    log("Loaded historical and F3 panels")

    # augment features
    for mk in ("pts", "ast"):
        frames[mk] = augment_panel(frames[mk], idx, pbp, mk)
        log(f"Augmented hist {mk}: rows={len(frames[mk])}")
    frames["all"] = pd.concat([frames["pts"], frames["ast"]], ignore_index=True)
    for mk in ("pts", "ast"):
        f3_frames[mk] = f3_frames[mk].copy()
        f3_frames[mk]["season"] = "2026-27"
        # unified ask columns from Kalshi real asks
        f3_frames[mk]["ask_yes1"] = pd.to_numeric(f3_frames[mk].get("a1_yes"), errors="coerce")
        f3_frames[mk]["ask_no1"] = pd.to_numeric(f3_frames[mk].get("a1_no"), errors="coerce")
        f3_frames[mk]["ask_yes2"] = pd.to_numeric(f3_frames[mk].get("a2_yes"), errors="coerce")
        f3_frames[mk]["ask_no2"] = pd.to_numeric(f3_frames[mk].get("a2_no"), errors="coerce")
        f3_frames[mk] = augment_panel(f3_frames[mk], idx, pbp, mk)
        log(f"Augmented F3 {mk}: rows={len(f3_frames[mk])}")
    f3_frames["all"] = pd.concat([f3_frames["pts"], f3_frames["ast"]], ignore_index=True)

    # map team game context for F3 (final margin/blowout via tg_ext)
    # augment_panel already uses team_ext by gid/date match; check non-null

    # --- PBP proxy validation on 2025-26 ---
    val_rows = frames["all"][(frames["all"]["season"] == "2025-26")].copy()
    val = {}
    for tag, bx, pb in [
        ("same_game_overlap", "min_overlap_proxy", "pbp_overlap_min_same"),
        ("same_game_stagger_share_box_vs_pbp", BOX_STAGGER, "pbp_stagger_share_same"),
        ("prior_overlap", "min_overlap_proxy", "pbp_overlap_min_prior"),
        ("prior_stagger_share", BOX_STAGGER, "pbp_stagger_share_prior"),
    ]:
        a = pd.to_numeric(val_rows.get(bx), errors="coerce").to_numpy(float)
        b = pd.to_numeric(val_rows.get(pb), errors="coerce").to_numpy(float)
        m = np.isfinite(a) & np.isfinite(b)
        if m.sum() >= 10:
            pear = float(np.corrcoef(a[m], b[m])[0, 1])
            spear = float(pd.Series(a[m]).corr(pd.Series(b[m]), method="spearman"))
            mae = float(np.mean(np.abs(a[m] - b[m])))
            val[tag] = {"n": int(m.sum()), "pearson": pear, "spearman": spear, "mae": mae}
        else:
            val[tag] = {"n": int(m.sum())}
    # same-game box overlap uses current game actual player minutes from pg
    pgm = pg[pg["played"] == 1].set_index(["gid", "team", "pid"])["min"].to_dict()
    sg_a, sg_b = [], []
    for r in val_rows.itertuples(index=False):
        m1 = pgm.get((str(r.gid), str(r.team), str(r.pid1)))
        m2 = pgm.get((str(r.gid), str(r.team), str(r.pid2)))
        pbov = getattr(r, "pbp_overlap_min_same", np.nan)
        if m1 is not None and m2 is not None and np.isfinite(pbov):
            sg_a.append((m1 * m2 / 48.0))
            sg_b.append(float(pbov))
    if len(sg_a) >= 10:
        val["same_game_actual_box_overlap_vs_pbp"] = {
            "n": len(sg_a),
            "pearson": float(np.corrcoef(sg_a, sg_b)[0, 1]),
            "spearman": float(pd.Series(sg_a).corr(pd.Series(sg_b), method="spearman")),
            "mae": float(np.mean(np.abs(np.asarray(sg_a) - np.asarray(sg_b)))),
        }
    log(f"Box proxy validation 2025-26: {json.dumps(val, default=str)[:900]}")

    formal = []
    hist_eval = {mk: {} for mk in ("pts", "ast", "all")}
    pbp_eval = {mk: {} for mk in ("pts", "ast", "all")}
    f3_eval = {mk: {} for mk in ("pts", "ast", "all")}
    box_cfg = {"stagger_feat": BOX_STAGGER, "bench_feat": BOX_BENCH}
    pbp_cfg = {"stagger_feat": PBP_STAGGER, "bench_feat": PBP_BENCH}
    creative_summary = {}

    def run_cfg_fold(frames_dict, mk, fold, tr_mask_fn, te_mask_fn, cfg, out_dict, tag):
        panel = frames_dict[mk].copy()
        tr_mask = tr_mask_fn(panel)
        te_mask = te_mask_fn(panel)
        if cfg["stagger_feat"] == PBP_STAGGER:
            tr_mask = tr_mask & (panel["pbp_avail_n"] >= MIN_PBP_PRIOR)
            te_mask = te_mask & (panel["pbp_avail_n"] >= MIN_PBP_PRIOR)
        tr = panel[tr_mask].reset_index(drop=True)
        te = panel[te_mask].reset_index(drop=True)
        gid_overlap = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str))) if len(tr) and len(te) else 0
        res = eval_fold(tr, te, cfg, formal, mk, fold)
        res["gid_overlap"] = int(gid_overlap)
        out_dict[mk][fold] = res
        if "error" in res:
            log(f"{tag} {mk} {fold}: ERROR {res}")
        else:
            log(f"{tag} {mk} {fold}: n_train={res['n_train']} n_test={res['n_test']} "
                f"gid_overlap={gid_overlap} H1theta={res['fits'].get('H1_CONT',{}).get('theta')}")

    # Box model folds F1, F2
    for mk in ("pts", "ast", "all"):
        run_cfg_fold(frames, mk, "F1",
                     lambda p: p["season"] == "2023-24",
                     lambda p: p["season"] == "2024-25", box_cfg, hist_eval, "BOX")
        run_cfg_fold(frames, mk, "F2",
                     lambda p: p["season"].isin(["2023-24", "2024-25"]),
                     lambda p: p["season"] == "2025-26", box_cfg, hist_eval, "BOX")

    # PBP within-2025-26 split
    for mk in ("pts", "ast", "all"):
        run_cfg_fold(frames, mk, "PBP_2526",
                     lambda p: (p["season"] == "2025-26") & (p["date"] < "2026-01-01"),
                     lambda p: (p["season"] == "2025-26") & (p["date"] >= "2026-01-01"),
                     pbp_cfg, pbp_eval, "PBP")

    # F3: frozen prior-season fit (train 2025-26 -> test F3 Dec-2026)
    for mk in ("pts", "ast", "all"):
        # box frozen fit on 2025-26
        panel_tr = frames[mk]
        tr = panel_tr[panel_tr["season"] == "2025-26"].reset_index(drop=True)
        te = f3_frames[mk].reset_index(drop=True)
        res = eval_fold(tr, te, box_cfg, formal, mk, "F3")
        res["gid_overlap"] = int(len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str))))
        f3_eval[mk]["BOX"] = res
        log(f"BOX {mk} F3: n_train={res.get('n_train')} n_test={res.get('n_test')} "
            f"gid_overlap={res.get('gid_overlap')} H1theta={res.get('fits',{}).get('H1_CONT',{}).get('theta')}")
        # PBP frozen fit on 2025-26 PBP rows
        trp = panel_tr[(panel_tr["season"] == "2025-26") &
                       (panel_tr["pbp_avail_n"] >= MIN_PBP_PRIOR)].reset_index(drop=True)
        tep = f3_frames[mk][f3_frames[mk]["pbp_avail_n"] >= MIN_PBP_PRIOR].reset_index(drop=True)
        resp = eval_fold(trp, tep, pbp_cfg, formal, mk, "F3_PBP")
        resp["gid_overlap"] = int(len(set(trp["gid"].astype(str)) & set(tep["gid"].astype(str))))
        f3_eval[mk]["PBP"] = resp
        log(f"PBP {mk} F3: n_train={resp.get('n_train')} n_test={resp.get('n_test')} "
            f"gid_overlap={resp.get('gid_overlap')} H1theta={resp.get('fits',{}).get('H1_CONT',{}).get('theta')}")

    # Winner model selection on historical F1/F2 box folds: mean joint logloss delta (all markets)
    scores = {}
    for m in MODEL_NAMES:
        vals = []
        for fn in ("F1", "F2"):
            rr = hist_eval["all"].get(fn, {})
            if "eval" in rr and m in rr["eval"]:
                vals.append(float(rr["eval"][m]["joint_logloss"]["delta"]))
        scores[m] = float(np.mean(vals)) if vals else 0.0
    winner = min(scores, key=scores.get)
    log(f"Winner by F1/F2 mean joint logloss: {winner} scores={scores}")

    # creative scan on F1/F2/PBP_2526/F3 for each market using in-fold base predictions
    def do_creative(frames_dict, mk, fold, tr, te, base_preds, out_key):
        if "error" in base_preds:
            return
        csum = creative_scan(tr, te, base_preds["preds"], base_preds.get("preds_train"),
                             formal, mk, fold)
        creative_summary[out_key] = csum

    for mk in ("pts", "ast", "all"):
        for fn in ("F1", "F2"):
            rr = hist_eval[mk].get(fn, {})
            if "error" in rr:
                continue
            panel = frames[mk]
            te = rr["te"]
            tr_mask = panel["season"].isin(["2023-24"] if fn == "F1" else ["2023-24", "2024-25"])
            tr = panel[tr_mask].reset_index(drop=True)
            do_creative(frames, mk, fn, tr, te, rr, f"{fn}|{mk}")
        rr = pbp_eval[mk].get("PBP_2526", {})
        if "error" not in rr:
            panel = frames[mk]
            tr = panel[(panel["season"] == "2025-26") & (panel["date"] < "2026-01-01") &
                       (panel["pbp_avail_n"] >= MIN_PBP_PRIOR)].reset_index(drop=True)
            do_creative(frames, mk, "PBP_2526", tr, rr["te"], rr, f"PBP_2526|{mk}")
        for arm in ("BOX", "PBP"):
            rr = f3_eval[mk].get(arm, {})
            if "error" in rr:
                continue
            panel_tr = frames[mk]
            if arm == "BOX":
                tr = panel_tr[panel_tr["season"] == "2025-26"].reset_index(drop=True)
            else:
                tr = panel_tr[(panel_tr["season"] == "2025-26") &
                              (panel_tr["pbp_avail_n"] >= MIN_PBP_PRIOR)].reset_index(drop=True)
            do_creative(frames, mk, f"F3_{arm}", tr, rr["te"], rr, f"F3_{arm}|{mk}")

    # residual dependence by stagger tercile
    resid = {}
    # 2025-26 full season PBP and F3
    for label, dfr, feat in [
        ("2025_26_PBP", frames["all"][(frames["all"]["season"] == "2025-26") &
                                      (frames["all"]["pbp_avail_n"] >= MIN_PBP_PRIOR)], PBP_STAGGER),
        ("2025_26_BOX", frames["all"][frames["all"]["season"] == "2025-26"], BOX_STAGGER),
        ("2023_24_BOX", frames["all"][frames["all"]["season"] == "2023-24"], BOX_STAGGER),
        ("2024_25_BOX", frames["all"][frames["all"]["season"] == "2024-25"], BOX_STAGGER),
        ("F3_BOX", f3_frames["all"], BOX_STAGGER),
        ("F3_PBP", f3_frames["all"][f3_frames["all"]["pbp_avail_n"] >= MIN_PBP_PRIOR], PBP_STAGGER),
    ]:
        if len(dfr) >= 20:
            resid[label] = residual_corr_by_stagger(dfr, feat)
            # spread/blowout stratified
            if "close_spread" in dfr:
                sub = dfr[dfr["close_spread"] >= 0.5]
                if len(sub) >= 20:
                    resid[label]["close_spread"] = residual_corr_by_stagger(sub, feat)
                sub = dfr[dfr["close_spread"] < 0.5]
                if len(sub) >= 20:
                    resid[label]["wide_spread"] = residual_corr_by_stagger(sub, feat)
            if "non_blowout" in dfr:
                sub = dfr[dfr["non_blowout"] >= 0.5]
                if len(sub) >= 20:
                    resid[label]["non_blowout"] = residual_corr_by_stagger(sub, feat)

    # ROI
    roi = {"hist": {}, "f3": {}}
    for mk in ("pts", "ast", "all"):
        for fn, src in [("F1", hist_eval), ("F2", hist_eval)]:
            rr = src[mk].get(fn, {})
            if "error" in rr:
                continue
            roi["hist"][f"{fn}|{mk}"] = run_roi_for_fold(
                rr["te"], rr["preds"], mk, fn, RFQ_CUT, False, formal, winner)
            # sensitivity cut 1.0
            roi["hist"][f"{fn}|{mk}|CUT1.0"] = run_roi_for_fold(
                rr["te"], rr["preds"], mk, fn, 1.0, False, formal, winner)
        rr = pbp_eval[mk].get("PBP_2526", {})
        if "error" not in rr:
            roi["hist"][f"PBP_2526|{mk}"] = run_roi_for_fold(
                rr["te"], rr["preds"], mk, "PBP_2526", RFQ_CUT, False, formal, winner)
            roi["hist"][f"PBP_2526|{mk}|CUT1.0"] = run_roi_for_fold(
                rr["te"], rr["preds"], mk, "PBP_2526", 1.0, False, formal, winner)
        for arm in ("BOX", "PBP"):
            rr = f3_eval[mk].get(arm, {})
            if "error" in rr:
                continue
            roi["f3"][f"F3_{arm}|{mk}"] = run_roi_for_fold(
                rr["te"], rr["preds"], mk, f"F3_{arm}", RFQ_CUT, True, formal, winner)
            roi["f3"][f"F3_{arm}|{mk}|CUT1.0"] = run_roi_for_fold(
                rr["te"], rr["preds"], mk, f"F3_{arm}", 1.0, True, formal, winner)

    # ticket archive mapping
    ticket_map = map_real_tickets()
    log(f"Ticket archive map: {json.dumps(ticket_map, default=str)[:700]}")

    # shadow maker diagnostic (no maker claim)
    shadow = {"maker_claim_allowed": False,
              "note": "no maker-ROI/EDGE claim; shadow_sim has <15 ET dates"}
    try:
        sh = pd.read_parquet(SHADOW_SIM, columns=["slate_date", "sport"])
        shn = sh[sh["sport"] == "NBA"]
        shadow["shadow_rows"] = int(len(sh))
        shadow["shadow_nba_rows"] = int(len(shn))
        shadow["shadow_n_dates"] = int(shn["slate_date"].nunique())
        shadow["shadow_dates_15plus"] = bool(shadow["shadow_n_dates"] >= 15)
    except Exception as e:
        shadow["error"] = str(e)

    # formal multiplicity
    ps = [np.nan if rr.get("p") is None else float(rr["p"]) for rr in formal]
    qbh = F550.bh_adjust(ps)
    qholm = F550.holm_adjust(ps)
    for rr, qb, qh in zip(formal, qbh, qholm):
        rr["q_bh"] = None if not np.isfinite(qb) else float(qb)
        rr["q_holm"] = None if not np.isfinite(qh) else float(qh)
        if rr["family"] == "ROI":
            rr["pass_bh"] = bool(rr.get("claimable") and qb <= 0.05 and rr.get("pass_ci_both_pos"))
            rr["pass_holm"] = bool(rr.get("claimable") and qh <= 0.05 and rr.get("pass_ci_both_pos"))
        else:
            rr["pass_bh"] = bool(rr.get("pass_ci_both_neg") and qb <= 0.05)
            rr["pass_holm"] = bool(rr.get("pass_ci_both_neg") and qh <= 0.05)

    # gate checks
    def lookup(family, market, fold, cell, model, metric):
        for rr in formal:
            if (rr["family"] == family and rr["market"] == market and rr["fold"] == fold and
                    rr["cell"] == cell and rr["model"] == model and rr["metric"] == metric):
                return rr
        return None

    # hist dual baseline gate: winner beats B1 in F1/F2 (all markets? use all-market + per-market)
    # Use all-market target cells joint logloss and per-cell brier/logloss.
    hist_joint_pass = all(
        (lookup("JOINT", mk, fn, "ALL4", winner, "joint_logloss") or {}).get("pass_bh", False)
        for mk in ("pts", "ast", "all") for fn in ("F1", "F2"))
    hist_cell_pass = all(
        (lookup("PROB", mk, fn, c, winner, met) or {}).get("pass_bh", False)
        for mk in ("pts", "ast", "all") for fn in ("F1", "F2")
        for c in TARGET_CELLS for met in ("brier", "logloss"))
    f3_joint_pass = all(
        (lookup("JOINT", mk, "F3_BOX", "ALL4", winner, "joint_logloss") or {}).get("pass_bh", False)
        for mk in ("pts", "ast", "all"))
    f3_cell_pass = all(
        (lookup("PROB", mk, "F3_BOX", c, winner, met) or {}).get("pass_bh", False)
        for mk in ("pts", "ast", "all") for c in TARGET_CELLS for met in ("brier", "logloss"))
    prob_pass_hist = bool(hist_joint_pass or hist_cell_pass)
    prob_pass_f3 = bool(f3_joint_pass or f3_cell_pass)
    roi_rows = [rr for rr in formal if rr["family"] == "ROI" and rr["claimable"]]
    roi_pass_f3 = any(rr.get("pass_bh") for rr in roi_rows)
    # strict per-cell reading
    strict_prob_hist = bool(hist_joint_pass and hist_cell_pass)
    strict_prob_f3 = bool(f3_joint_pass and f3_cell_pass)
    strict_dual_available = True  # B1 on F1/F2 (real-vig consensus_main) + Kalshi mid on F3
    strict_dual_pass = bool(strict_prob_hist and strict_prob_f3)
    edge = bool(strict_dual_pass and roi_pass_f3)
    deployable = bool(strict_dual_pass and not edge)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    if not f3obj["coverage"].get("full_f3_coverage_gate", False):
        verdict = "INCONCLUSIVE"; edge = False; deployable = False
        reason = "F3 coverage gate failed"
    elif edge:
        reason = "strict dual-baseline + real-ask ROI gate passed"
    elif deployable:
        reason = "dual-baseline predictive/calibration improvement passed without ROI claim"
    else:
        reason = (f"dual-baseline gate not met: prob_pass_hist={prob_pass_hist} "
                  f"(joint={hist_joint_pass}, cell={hist_cell_pass}), "
                  f"prob_pass_f3={prob_pass_f3} (joint={f3_joint_pass}, cell={f3_cell_pass}), "
                  f"roi_pass_f3={roi_pass_f3}")

    # primary prediction panel for frozen evaluation: F3 all-market winner, all 4 cells
    # p_market = cell independent mid probability; ask = derived combo ask
    def build_primary_preds():
        rows = []
        rr_box = f3_eval["all"].get("BOX", {})
        rr_pbp = f3_eval["all"].get("PBP", {})
        # combine pts+ast F3 rows (all markets)
        for arm, rr in [("BOX", rr_box)]:
            if "error" in rr or "preds" not in rr:
                continue

            te = rr["te"].copy()
            cells = rr["preds"][winner]
            base_cells = rr["base_cells"]
            asks_map = {
                "Y1Y2": ("ask_yes1", "ask_yes2"),
                "N1N2": ("ask_no1", "ask_no2"),
                "Y1N2": ("ask_yes1", "ask_no2"),
                "N1Y2": ("ask_no1", "ask_yes2"),
            }
            for cname in TARGET_CELLS:
                ci = CELL_IDX[cname]
                a1 = pd.to_numeric(te[asks_map[cname][0]], errors="coerce").to_numpy(float)
                a2 = pd.to_numeric(te[asks_map[cname][1]], errors="coerce").to_numpy(float)
                ask = np.clip(a1 * a2 * RFQ_CUT, 0.01, 0.98)
                p_m = cells[:, ci]
                p_b = base_cells[:, ci]
                y = (te["obs_code"].to_numpy(int) == ci).astype(int)
                for i in range(len(te)):
                    rows.append({
                        "fold": f"F3_{arm}", "market": str(te["market"].iloc[i]),
                        "cell": cname, "date": str(te["date"].iloc[i]),
                        "gid": str(te["gid"].iloc[i]),
                        "outcome": int(y[i]),
                        "p_model": float(p_m[i]),
                        "p_market": float(ask[i]),
                        "p_b1": float(p_b[i]),
                        "kalshi_mid": float(p_b[i]),
                        "ask": float(ask[i]),
                    })
        return pd.DataFrame(rows)

    primary_preds = build_primary_preds()
    frozen = {"note": "skipped"}
    blind = {"result": "skipped"}
    if len(primary_preds) >= 50:
        # frozen_evaluator expects columns outcome, date, p_market, p_model, gid, split
        fpdf = primary_preds.copy()
        fpdf["split"] = fpdf["fold"]
        frozen, blind = run_frozen_eval(fpdf, f"{winner}_F3_ALL4")

    # cross-fold primary OOS panel (one row per pair, primary cell Y1Y2) for artifact
    def build_cross_panel():
        rows = []
        specs = [
            ("F1", hist_eval, box_cfg),
            ("F2", hist_eval, box_cfg),
            ("PBP_2526", pbp_eval, pbp_cfg),
        ]
        for fold in ("F1", "F2"):
            for mk in ("pts", "ast", "all"):
                rr = hist_eval[mk].get(fold, {})
                if "error" in rr or "preds" not in rr:
                    continue
                te = rr["te"].copy()
                cells = rr["preds"][winner][:, CELL_IDX["Y1Y2"]]
                base = rr["base_cells"][:, CELL_IDX["Y1Y2"]]
                a1 = pd.to_numeric(te["ask_yes1"], errors="coerce").to_numpy(float)
                a2 = pd.to_numeric(te["ask_yes2"], errors="coerce").to_numpy(float)
                ask = np.clip(a1 * a2 * RFQ_CUT, 0.01, 0.98)
                y = (te["obs_code"].to_numpy(int) == CELL_IDX["Y1Y2"]).astype(int)
                for i in range(len(te)):
                    rows.append({"fold": fold, "market": mk, "cell": "Y1Y2",
                                 "date": str(te["date"].iloc[i]), "gid": str(te["gid"].iloc[i]),
                                 "outcome": int(y[i]), "p_model": float(cells[i]),
                                 "p_market": float(base[i]), "p_b1": float(base[i]),
                                 "kalshi_mid": np.nan, "ask": float(ask[i])})
        for mk in ("pts", "ast", "all"):
            rr = pbp_eval[mk].get("PBP_2526", {})
            if "error" in rr or "preds" not in rr:
                continue
            te = rr["te"].copy()
            cells = rr["preds"][winner][:, CELL_IDX["Y1Y2"]]
            base = rr["base_cells"][:, CELL_IDX["Y1Y2"]]
            a1 = pd.to_numeric(te["ask_yes1"], errors="coerce").to_numpy(float)
            a2 = pd.to_numeric(te["ask_yes2"], errors="coerce").to_numpy(float)
            ask = np.clip(a1 * a2 * RFQ_CUT, 0.01, 0.98)
            y = (te["obs_code"].to_numpy(int) == CELL_IDX["Y1Y2"]).astype(int)
            for i in range(len(te)):
                rows.append({"fold": "PBP_2526", "market": mk, "cell": "Y1Y2",
                             "date": str(te["date"].iloc[i]), "gid": str(te["gid"].iloc[i]),
                             "outcome": int(y[i]), "p_model": float(cells[i]),
                             "p_market": float(base[i]), "p_b1": float(base[i]),
                             "kalshi_mid": np.nan, "ask": float(ask[i])})
        for mk in ("pts", "ast", "all"):
            for arm in ("BOX", "PBP"):
                rr = f3_eval[mk].get(arm, {})
                if "error" in rr or "preds" not in rr:
                    continue
                te = rr["te"].copy()
                cells = rr["preds"][winner][:, CELL_IDX["Y1Y2"]]
                base = rr["base_cells"][:, CELL_IDX["Y1Y2"]]
                a1 = pd.to_numeric(te["ask_yes1"], errors="coerce").to_numpy(float)
                a2 = pd.to_numeric(te["ask_yes2"], errors="coerce").to_numpy(float)
                ask = np.clip(a1 * a2 * RFQ_CUT, 0.01, 0.98)
                y = (te["obs_code"].to_numpy(int) == CELL_IDX["Y1Y2"]).astype(int)
                for i in range(len(te)):
                    rows.append({"fold": f"F3_{arm}", "market": mk, "cell": "Y1Y2",
                                 "date": str(te["date"].iloc[i]), "gid": str(te["gid"].iloc[i]),
                                 "outcome": int(y[i]), "p_model": float(cells[i]),
                                 "p_market": float(base[i]), "p_b1": float(base[i]),
                                 "kalshi_mid": float(base[i]), "ask": float(ask[i])})
        return pd.DataFrame(rows)

    cross_panel = build_cross_panel()
    cross_panel.to_csv(PREDS_OUT, index=False)

    # compact eval summaries
    def compact_eval(e):
        out = {}
        for mk, folds in e.items():
            out[mk] = {}
            for fn, rr in folds.items():
                if "error" in rr:
                    out[mk][fn] = {"error": rr["error"]}
                    continue
                out[mk][fn] = {
                    "n_train": rr.get("n_train"), "n_test": rr.get("n_test"),
                    "gid_overlap": rr.get("gid_overlap"),
                    "fits": sanitize(rr.get("fits")),
                    "eval": sanitize(rr.get("eval")),
                }
        return out

    results = {
        "study": STUDY,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict, "EDGE": bool(edge), "DEPLOYABLE_FIX": bool(deployable),
        "verdict_reason": reason,
        "prob_pass_hist": bool(prob_pass_hist),
        "prob_pass_f3": bool(prob_pass_f3),
        "strict_prob_hist": bool(strict_prob_hist),
        "strict_prob_f3": bool(strict_prob_f3),
        "strict_dual_available": bool(strict_dual_available),
        "strict_dual_pass": bool(strict_dual_pass),
        "roi_pass_f3": bool(roi_pass_f3),
        "winner": winner,
        "winner_scores_joint_logloss": scores,
        "n_formal": len(formal),
        "config": {
            "seed": SEED, "B_boot": B_BOOT, "taker_fee": TAKER, "spread_max": SPREAD_MAX,
            "rfq_cut": RFQ_CUT, "nov_excl": sorted(NOV_EXCL),
            "target_cells": TARGET_CELLS, "model_names": MODEL_NAMES,
            "creative_vars": CREATIVE_VARS, "min_pbp_prior": MIN_PBP_PRIOR,
        },
        "audit": {
            "legs": hist_audit.get("legs", {}),
            "markets": hist_audit.get("markets", {}),
            "all": hist_audit.get("all", {}),
            "pbp": pbp_audit,
            "box_proxy_validation_2025_26": sanitize(val),
            "f3_coverage": sanitize(f3obj["coverage"]),
            "f3_audit": sanitize({k: {kk: vv for kk, vv in v.items() if kk != "date_list"}
                                  for k, v in f3obj["audit"].items() if isinstance(v, dict)}),
        },
        "residual_dependence_by_stagger": sanitize(resid),
        "hist_eval": compact_eval(hist_eval),
        "pbp_eval": compact_eval(pbp_eval),
        "f3_eval": {mk: {arm: ({"error": rr["error"]} if "error" in rr else
                               {"n_train": rr.get("n_train"), "n_test": rr.get("n_test"),
                                "gid_overlap": rr.get("gid_overlap"),
                                "fits": sanitize(rr.get("fits")),
                                "eval": sanitize(rr.get("eval"))})
                         for arm, rr in arms.items()}
                     for mk, arms in f3_eval.items()},
        "creative_summary": sanitize(creative_summary),
        "roi": sanitize(roi),
        "ticket_archive_mapping": sanitize(ticket_map),
        "shadow": sanitize(shadow),
        "frozen": sanitize(frozen),
        "blind": sanitize(blind),
        "formal": formal,
        "formal_summary": {
            "n": len(formal),
            "pass_bh": int(sum(1 for rr in formal if rr.get("pass_bh"))),
            "pass_holm": int(sum(1 for rr in formal if rr.get("pass_holm"))),
            "by_family": {fam: int(sum(1 for rr in formal if rr["family"] == fam))
                          for fam in sorted({rr["family"] for rr in formal})},
        },
        "preds_panel_rows": int(len(cross_panel)),
        "preds_panel_note": "compact Y1Y2 cross-fold panel; deleted if non-winner per disk hygiene",
    }

    json.dump(sanitize(results), open(OUT_JSON, "w"), indent=2, sort_keys=True, default=str)
    log(f"Wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size/1e6:.2f} MB)")

    md = build_report(results, formal)
    OUT_MD.write_text(md)
    log(f"Wrote {OUT_MD.name} ({OUT_MD.stat().st_size/1024:.1f} KB)")

    # disk hygiene: delete non-winner raw preds
    if not (edge or deployable):
        try:
            os.unlink(PREDS_OUT)
            log("Deleted non-winner OOS preds CSV per disk hygiene")
        except Exception:
            pass
    log(f"Done. verdict={verdict} EDGE={edge} DEPLOYABLE={deployable} winner={winner} "
        f"formal={len(formal)} pass_bh={results['formal_summary']['pass_bh']}")
    print(json.dumps({
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "winner": winner, "prob_pass_hist": bool(prob_pass_hist),
        "prob_pass_f3": bool(prob_pass_f3), "roi_pass_f3": bool(roi_pass_f3),
        "n_formal": len(formal), "pass_bh": results["formal_summary"]["pass_bh"],
        "frozen": frozen, "blind": blind,
    }, indent=2, default=str))


def build_report(r, formal):
    lines = []
    A = lines.append
    A("# FBQ-775 - Bench-unit stagger minutes and star stat dependence")
    A("")
    A(f"- Generated: {r['generated_utc']}")
    A(f"- Verdict: **{r['verdict']}**; EDGE={r['EDGE']}; DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']}")
    A(f"- Winner model (chosen on historical F1/F2 all-market joint log-loss): `{r['winner']}`")
    A("- Scope: research only; no bets/APIs/live wiring; reads are read-only; "
      "no maker-ROI claim (shadow_sim <15 ET dates); `translated_main_fair` used=0.")
    A("")
    A("## Strongest counterargument first: stagger is endogenous to blowouts and foul trouble")
    A("")
    A("Stagger share is not randomized: coaches stagger more when games are already out of hand, "
      "when a star is in foul trouble, or when a bench unit is weak. That can create a mechanical "
      "link between stagger and late-game joint outcomes. We therefore (1) control for pregame "
      "`abs_spread` in `H1_SPREAD_CTRL`, (2) report residual correlations stratified by close vs "
      "wide pregame spread and with/without final-margin blowouts (margin >= 15), and (3) keep "
      "`NON_BLOWOUT` ROI arms. The stratified numbers below show whether the mechanism survives "
      "those controls; any remaining association is still observational.")
    A("")
    A("## Mandatory guardrails / data audit")
    A("")
    cov = r["audit"]["f3_coverage"]
    A(f"- Historical real-vig audit: `{json.dumps(r['audit']['legs'], sort_keys=True)}`")
    A(f"- Historical pairs: pts={r['audit']['markets']['pts']['pairs']} "
      f"({r['audit']['markets']['pts']['games']} games, {r['audit']['markets']['pts']['dates']} dates), "
      f"ast={r['audit']['markets']['ast']['pairs']} "
      f"({r['audit']['markets']['ast']['games']} games, {r['audit']['markets']['ast']['dates']} dates), "
      f"all={r['audit']['all']['pairs']}.")
    A(f"- PBP stagger parse: `{json.dumps(r['audit']['pbp'], sort_keys=True)}`; PBP exists locally only "
      "for 2025-26 and 2026-27, so exact-PBP features are evaluated on a within-2025-26 chronological "
      "split (train Oct-Dec 2025 -> test Jan-Apr 2026) plus Dec-2026 F3; earlier folds use the box proxy.")
    A(f"- F3 global coverage: settled ET dates in Dec-2026={cov.get('settled_et_dates_dec')}, "
      f"valid settled ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, "
      f"multi-date >=15+ gate={cov.get('full_f3_coverage_gate')}; "
      f"NBA series rows={cov.get('nba_series_rows')}.")
    for mk in ("pts", "ast", "all"):
        a = r["audit"]["f3_audit"].get(mk, {})
        A(f"- F3 {mk}: pairs={a.get('pairs')}, games={a.get('games')}, dates={a.get('dates')}; "
          f"skipped total={a.get('pairs_skipped_no_total', 0)}, "
          f"prior={a.get('pairs_skipped_insufficient_prior', 0)}, "
          f"push={a.get('pairs_skipped_push', 0)}.")
    A("- Historical baseline B1_market_close = independent product of real-vig `consensus_main` YES fair "
      "(fair != ask; `translated_main_fair` rows are never used). F3 baseline = independent product of "
      "live Kalshi mids. Historical Kalshi mid is unavailable; F3 has no B1 consensus close, so the "
      "dual-baseline gate is read as B1 on F1/F2 plus Kalshi mid on F3, as specified in the brief; "
      "per-fold missing-baseline limitation is reported.")
    A("- No maker-ROI claim: shadow_sim has only "
      f"{r['shadow'].get('shadow_n_dates')} NBA ET dates (<15), and shadow_quotes.db was offloaded.")
    A("")
    A("## Box proxy validation on 2025-26 (PBP overlap/stagger vs box proxy)")
    A("")
    A("| proxy check | n | Pearson | Spearman | MAE |")
    A("|---|---:|---:|---:|---:|")
    for k, v in r["audit"]["box_proxy_validation_2025_26"].items():
        A(f"| {k} | {v.get('n')} | {fmt(v.get('pearson'),3)} | {fmt(v.get('spearman'),3)} | "
          f"{fmt(v.get('mae'),3)} |")
    A("")
    A("## Observed residual dependence by stagger tercile")
    A("")
    A("Residuals are (actual - line) / prior-10 game SD. This is a mechanism diagnostic: H1 expects "
      "residual correlation to fall (or become more negative) as stagger share rises.")
    A("")
    A("| slice | tercile | n | mean stagger | resid corr | both-over rate | indep expectation |")
    A("|---|---|---:|---:|---:|---:|---:|")
    for label, rd in r["residual_dependence_by_stagger"].items():
        if not isinstance(rd, dict):
            continue
        for tag in ["terciles", "close_spread", "wide_spread", "non_blowout"]:
            block = rd.get(tag) if tag != "terciles" else rd
            if not isinstance(block, dict) or "terciles" not in block:
                continue
            for gi in ("0", "1", "2"):
                t = block["terciles"].get(gi)
                if not t:
                    continue
                A(f"| {label}:{tag} | {gi} | {t.get('n')} | {fmt(t.get('mean_stagger'),3)} | "
                  f"{fmt(t.get('resid_corr'),3)} | {fmt(t.get('both_hit_rate'),3)} | "
                  f"{fmt(t.get('both_over_expected_indep'),3)} |")
    A("")
    A("## Fitted dependence parameters (training folds)")
    A("")
    A("| fold | market | n_train | n_test | parent rho_g | parent rho_t | H1 tercile rhos | H1 cont theta | H2 cont theta |")
    A("|---|---|---:|---:|---:|---:|---|---|---|")
    def add_fit_rows(eval_obj, fold_label):
        for mk in ("pts", "ast", "all"):
            rr = eval_obj.get(mk, {}).get(fold_label, {})
            if "error" in rr:
                continue
            fits = rr.get("fits", {})
            h1t = fits.get("H1_TERC", {})
            rhos = h1t.get("rhos", {})
            A(f"| {fold_label} | {mk} | {rr.get('n_train')} | {rr.get('n_test')} | "
              f"{fmt(fits.get('PARENT_GAUSS',{}).get('rho_gauss'),3)} | "
              f"{fmt(fits.get('PARENT_T',{}).get('rho_t'),3)} | "
              f"[{fmt(rhos.get('0'),3)}, {fmt(rhos.get('1'),3)}, {fmt(rhos.get('2'),3)}] | "
              f"{fits.get('H1_CONT',{}).get('theta')} | {fits.get('H2_CONT',{}).get('theta')} |")
    for fn in ("F1", "F2"):
        add_fit_rows(r["hist_eval"], fn)
    add_fit_rows(r["pbp_eval"], "PBP_2526")
    for arm in ("BOX", "PBP"):
        for mk in ("pts", "ast", "all"):
            rr = r["f3_eval"].get(mk, {}).get(arm, {})
            if "error" in rr:
                continue
            fits = rr.get("fits", {})
            h1t = fits.get("H1_TERC", {})
            rhos = h1t.get("rhos", {})
            A(f"| F3_{arm} | {mk} | {rr.get('n_train')} | {rr.get('n_test')} | "
              f"{fmt(fits.get('PARENT_GAUSS',{}).get('rho_gauss'),3)} | "
              f"{fmt(fits.get('PARENT_T',{}).get('rho_t'),3)} | "
              f"[{fmt(rhos.get('0'),3)}, {fmt(rhos.get('1'),3)}, {fmt(rhos.get('2'),3)}] | "
              f"{fits.get('H1_CONT',{}).get('theta')} | {fits.get('H2_CONT',{}).get('theta')} |")
    A("")
    A("H1 continuous model parameterizes rho = 0.9*tanh(a + b*z_stagger [+ c*z_bench + d*z_stagger*z_bench]); "
      "expected H1 direction is b < 0. H1_SPREAD_CTRL adds z_abs_spread.")
    A("")
    A("## OOS joint log-loss (primary dependence metric, negative delta beats baseline)")
    A("")
    A("| fold | market | model | n | joint NLL model | joint NLL base | delta | CI_gid | CI_date | p | q_BH |")
    A("|---|---|---|---:|---:|---:|---:|---|---|---:|---:|")
    def add_joint_rows(eval_obj, fold_label, label_override=None):
        for mk in ("pts", "ast", "all"):
            rr = eval_obj.get(mk, {}).get(fold_label, {})
            if "error" in rr:
                continue
            ev = rr.get("eval", {})
            for m in MODEL_NAMES:
                e = ev.get(m, {}).get("joint_logloss")
                if not e:
                    continue
                fr = next((x for x in formal if x["family"] == "JOINT" and x["market"] == mk and
                           x["fold"] == fold_label and x["model"] == m), None)
                A(f"| {label_override or fold_label} | {mk} | {m} | {e.get('n')} | "
                  f"{fmt(e.get('loss_model'),4)} | {fmt(e.get('loss_base'),4)} | "
                  f"{fmt(e.get('delta'),4)} | {fmt_ci(e.get('ci_gid'))} | {fmt_ci(e.get('ci_date'))} | "
                  f"{fmt(e.get('p_cons'),3)} | {fmt(fr.get('q_bh') if fr else None,3)} |")
    for fn in ("F1", "F2"):
        add_joint_rows(r["hist_eval"], fn)
    add_joint_rows(r["pbp_eval"], "PBP_2526")
    for arm in ("BOX", "PBP"):
        add_joint_rows(r["f3_eval"], arm, f"F3_{arm}")
    A("")
    A("## OOS per-cell Brier delta for winner (negative beats baseline)")
    A("")
    A("| fold | market | cell | n | hit | Brier model | Brier base | dBrier | CI_gid | CI_date | q_BH |")
    A("|---|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    def add_cell_rows(eval_obj, fold_label, label=None):
        w = r["winner"]
        for mk in ("pts", "ast", "all"):
            rr = eval_obj.get(mk, {}).get(fold_label, {})
            if "error" in rr:
                continue
            ev = rr.get("eval", {}).get(w, {}).get("cells", {})
            for cname in TARGET_CELLS:
                e = ev.get(cname)
                if not e:
                    continue
                fr = next((x for x in formal if x["family"] == "PROB" and x["market"] == mk and
                           x["fold"] == fold_label and x["cell"] == cname and x["model"] == w and
                           x["metric"] == "brier"), None)
                A(f"| {label or fold_label} | {mk} | {cname} | {e.get('n')} | {fmt(e.get('hit_rate'),3)} | "
                  f"{fmt(e.get('brier_model'),4)} | {fmt(e.get('brier_base'),4)} | {fmt(e.get('d_brier'),4)} | "
                  f"{fmt_ci(e.get('ci_gid',{}).get('d_brier'))} | {fmt_ci(e.get('ci_date',{}).get('d_brier'))} | "
                  f"{fmt(fr.get('q_bh') if fr else None,3)} |")
    for fn in ("F1", "F2"):
        add_cell_rows(r["hist_eval"], fn)
    add_cell_rows(r["pbp_eval"], "PBP_2526")
    for arm in ("BOX", "PBP"):
        add_cell_rows(r["f3_eval"], arm, f"F3_{arm}")
    A("")
    A("## Creative rotation variables (walk-forward univariate on top of H1_CONT)")
    A("")
    A("| fold | market | variable | cell | n_test | coef | dBrier | CI_gid | p | q_BH |")
    A("|---|---|---|---|---:|---:|---:|---|---:|---:|")
    for key, csum in r.get("creative_summary", {}).items():
        fold, mk = (key.split("|", 1) + [""])[:2] if "|" in key else (key, "")
        for v, vv in csum.items():
            if not isinstance(vv, dict) or vv.get("skipped"):
                continue
            for cname in TARGET_CELLS:
                cc = vv.get(cname)
                if not isinstance(cc, dict):
                    continue
                fr = next((x for x in formal if x["family"] == "CREATIVE_UNI" and
                           x["market"] == mk and x["fold"] == fold and x["cell"] == cname and
                           x["model"] == v and x["metric"] == "brier"), None)
                A(f"| {fold} | {mk} | {v} | {cname} | {vv.get('n_test')} | {fmt(cc.get('coef'),3)} | "
                  f"{fmt(cc.get('d_brier'),4)} | {fmt_ci(cc.get('ci_gid_brier'))} | "
                  f"{fmt(cc.get('p_cons_brier'),3)} | {fmt(fr.get('q_bh') if fr else None,3)} |")
    A("")
    A("New rotation variables tested across walk-forward folds: `bench_net_rating_prior10`, "
      "`bench_pts_share_prior10`, `bench_min_share_prior10`, and exact-PBP `pbp_first_sub_min_prior`, "
      "`pbp_bench3_share_prior`, `pbp_usg_gap_prior` (first-sub timing, 3+ bench teammates share, and "
      "usage rate while the other star sits).")
    A("")
    A("## ROI / stakes / P&L in dollars (fee-adjusted taker, exact ceil fee)")
    A("")
    A("Derived combo ask = clip(ask_leg1 * ask_leg2 * cut, 0.01, 0.98); cut=1.0854 primary (H29) "
      "with cut=1.0 sensitivity. Historical asks are real-vig `consensus_main` asks; F3 asks are real "
      "Kalshi asks. This is not an archived RFQ quote; no maker claim.")
    A("")
    A("| fold | market | cell_condition | n | dates | hit | mean ask | stake $ | P&L $ | ROI | CI_gid | CI_date | p_le0 | q_BH | claimable |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|")
    roi_rows = [x for x in formal if x["family"] == "ROI"]
    for rr in sorted(roi_rows, key=lambda x: (x["fold"], x["market"], str(x.get("roi_label")))):
        if abs(float(rr.get("cut", 0)) - RFQ_CUT) > 1e-9:
            continue
        A(f"| {rr['fold']} | {rr['market']} | {rr.get('roi_label')} | {rr['n']} | - | - | - | "
          f"{fmt(rr.get('stake_dollars'),2)} | {fmt(rr.get('pnl_dollars'),2)} | "
          f"{fmt(rr.get('delta'),4)} | {fmt_ci(rr.get('ci_gid'))} | {fmt_ci(rr.get('ci_date'))} | "
          f"{fmt(rr.get('p'),3)} | {fmt(rr.get('q_bh'),3)} | {rr.get('claimable')} |")
    A("")
    A("## Archived same-team star-pair tickets (read-only mapping; joint hit rates, not pA*pB)")
    A("")
    tm = r.get("ticket_archive_mapping", {})
    A(f"- `{json.dumps({k: v for k, v in tm.items() if k != 'note'}, sort_keys=True, default=str)}`")
    A(f"- Note: {tm.get('note')}")
    A("")
    A("## Frozen evaluator / blind recompute")
    A("")
    A(f"- frozen_evaluator: `{json.dumps(r.get('frozen', {}), sort_keys=True, default=str)}`")
    A(f"- blind_recompute: `{json.dumps(r.get('blind', {}), sort_keys=True, default=str)}`")
    A("")
    A("## Formal test summary")
    A("")
    fs = r["formal_summary"]
    A(f"- Formal tests={fs['n']}, BH<=0.05={fs['pass_bh']}, Holm<=0.05={fs['pass_holm']}, "
      f"by_family={fs['by_family']}.")
    A(f"- Gate: hist prob pass={r['prob_pass_hist']} (joint={r['strict_prob_hist']}), "
      f"F3 prob pass={r['prob_pass_f3']} (joint={r['strict_prob_f3']}), "
      f"strict dual-baseline pass={r['strict_dual_pass']}, ROI pass F3={r['roi_pass_f3']}.")
    A(f"- Verdict reason: {r['verdict_reason']}.")
    A("")
    A("## Artifacts")
    A("")
    A(f"- `{OUT_JSON.name}` (metrics JSON)")
    A(f"- `{OUT_MD.name}` (this report)")
    A(f"- `{Path(__file__).name}` (script)")
    A("- Non-winner OOS prediction dump was not retained per disk hygiene; F3 frozen/temp dumps deleted.")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
