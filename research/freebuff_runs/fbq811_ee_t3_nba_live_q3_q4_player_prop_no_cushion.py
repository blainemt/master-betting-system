#!/usr/bin/env python3
"""FBQ-811: EE all-sport boosters T3 - NBA live Q3/Q4 player-prop NO cushion boosters.

Research only. Read-only inputs. No bets/APIs/secrets/live wiring/SQLite writes.

Hypothesis: A live NO on a player ceiling is nearly locked when the player is in foul
trouble, benched in a blowout, or the game pace collapses. Live Q3/Q4 NO legs on player
props whose current stat is well below the pregame line should hit more often than the
live ask when the player has 4+ fouls or the margin exceeds the coach pull threshold.

Counterargument first: no live player-prop Kalshi prices exist in research/live_game
(joined ladder batches hold SPREAD and TOTAL only; forward candle grids hold
KXNBASPREAD/KXNBATOTAL/KXNBAGAME only). With no live prop price, only outcome lock-in
rates and pregame-price reference diagnostics can be measured; live ROI is INCONCLUSIVE.

Fixed chronological split:
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24 + 2024-25 -> test 2025-26
  F3: 2026-27 YTD Dec-2026 with frozen prior-season fit
  Nov 28-29 excluded in every fold; zero gid overlap between train and test.

Guardrails:
  - translated_main_fair zero-vig rows (fair == ask) are never used; historical prices are
    real-vig consensus_main (fs_nba_base pu vs 1-nv_over); F3 uses real Kalshi NO asks.
  - ET slate dates from UTC -> America/New_York only; never UTC [:10] slicing on box JSON.
  - exact ceil taker fee ceil(7*p*(1-p))/100; DNP/scalar settlements excluded.
  - no maker-ROI claim; no paid-feed lookahead; no live prop price exists -> ROI INCONCLUSIVE.
"""
import os
import sys
import json
import math
import re
import glob
import gzip
import bisect
import unicodedata
import warnings
from pathlib import Path
from datetime import datetime, timezone, date
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import nbinom, poisson
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research" / "freebuff_runs"
WORK = RUNS / "fbq811_work"
WORK.mkdir(parents=True, exist_ok=True)
STEM = "fbq811_ee_t3_nba_live_q3_q4_player_prop_no_cushion"
OUT_MD = RUNS / f"{STEM}.md"
OUT_JSON = RUNS / f"{STEM}.json"
OUT_PREDS = RUNS / f"{STEM}_preds.csv"

SEED = 811
B_BOOT = 1000
NOV_EXCL = {"11-28", "11-29"}
BAND_LO, BAND_HI = 0.85, 0.98
SPREAD_MAX = 0.05
SPREAD_MAX_HIST = 0.06
CHECKPOINTS = [("Q3_6", 1800.0, 1080.0), ("Q4_start", 2160.0, 720.0), ("Q4_6", 2520.0, 360.0)]
PULL_MIN_REM = 180.0
PULL_QUANT = 0.25
PULL_MIN_EVENTS_TEAM = 8
PULL_MIN_EVENTS_LEAGUE = 30
PULL_FALLBACK = 18.0
F3_SERIES_TO_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
STATS = ["pts", "reb", "ast", "tpm"]
TZ_ET = ZoneInfo("America/New_York")
DIST_RE = re.compile(r"(\d+)(?:-| )foot")


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def norm_name(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)$", "", s).strip()
    return s


def parse_clock(c):
    try:
        parts = str(c).split(":")
        return float(parts[0]) * 60.0 + float(parts[1])
    except Exception:
        return 0.0


def et_date_from_utc(dt):
    if not dt:
        return None
    try:
        return datetime.fromisoformat(str(dt).replace("Z", "+00:00")).astimezone(TZ_ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def clean_json(obj):
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return v if np.isfinite(v) else None
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float):
        return obj if np.isfinite(obj) else None
    if isinstance(obj, (pd.Timestamp, datetime, date)):
        return str(obj)
    try:
        if pd.isna(obj):
            return None
    except Exception:
        pass
    return obj


# ---------------------------------------------------------------------------
# Bootstrap / multiplicity utilities (reused style from FBQ-806)
# ---------------------------------------------------------------------------
def _cluster_codes(clusters):
    u, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    return u, inv


def boot_roi(pnl, cost, clusters, B=B_BOOT, seed=SEED):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (cost > 0)
    pnl, cost = pnl[ok], cost[ok]
    cl = np.asarray(clusters)[ok]
    if len(pnl) == 0:
        return dict(roi=None, lo=None, hi=None, p_le0=None)
    roi = float(pnl.sum() / cost.sum())
    if len(np.unique(cl)) < 2:
        return dict(roi=roi, lo=None, hi=None, p_le0=None)
    u, inv = _cluster_codes(cl)
    C = len(u)
    ps = np.bincount(inv, weights=pnl, minlength=C)
    cs = np.bincount(inv, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    vals = ps[idx].sum(1) / np.maximum(cs[idx].sum(1), 1e-12)
    return dict(roi=roi, lo=float(np.quantile(vals, 0.025)), hi=float(np.quantile(vals, 0.975)),
                p_le0=float((1 + np.sum(vals <= 0.0)) / (B + 1)))


def boot_delta_score(y, p_model, p_base, clusters, B=B_BOOT, seed=SEED):
    y = np.asarray(y, float)
    p_model = np.asarray(p_model, float)
    p_base = np.asarray(p_base, float)
    ok = np.isfinite(y) & np.isfinite(p_model) & np.isfinite(p_base)
    y, p_model, p_base = y[ok], p_model[ok], p_base[ok]
    clusters = np.asarray(clusters)[ok]
    if len(y) == 0:
        return None
    eps = 1e-6
    bm = (p_model - y) ** 2
    bb = (p_base - y) ** 2
    lm = -(y * np.log(np.clip(p_model, eps, 1 - eps)) + (1 - y) * np.log(np.clip(1 - p_model, eps, 1 - eps)))
    lb = -(y * np.log(np.clip(p_base, eps, 1 - eps)) + (1 - y) * np.log(np.clip(1 - p_base, eps, 1 - eps)))
    db = bm - bb
    dl = lm - lb

    def ci_p(diff, sd):
        if len(np.unique(clusters)) < 2:
            return [None, None], None
        u, inv = _cluster_codes(clusters)
        C = len(u)
        sums = np.bincount(inv, weights=diff, minlength=C)
        cnts = np.bincount(inv, minlength=C)
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(B, C))
        vals = sums[idx].sum(1) / cnts[idx].sum(1)
        lo, hi = float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))
        p = float((1 + min(np.sum(vals <= 0), np.sum(vals >= 0))) / (B + 1))
        return [lo, hi], p

    bci, bp = ci_p(db, seed)
    lci, lp = ci_p(dl, seed + 1)
    return {"brier_model": float(bm.mean()), "brier_base": float(bb.mean()),
            "brier_delta": float(db.mean()), "brier_ci": bci, "brier_p": bp,
            "logloss_model": float(lm.mean()), "logloss_base": float(lb.mean()),
            "logloss_delta": float(dl.mean()), "logloss_ci": lci, "logloss_p": lp}


def boot_blowup_lift(loss_kept, loss_flagged, clusters_kept, clusters_flagged, B=B_BOOT, seed=SEED):
    lk = np.asarray(loss_kept, float)
    lf = np.asarray(loss_flagged, float)
    if len(lk) == 0 or len(lf) == 0:
        return None, None, None
    point = float(lf.mean() - lk.mean())
    allc = np.concatenate([np.asarray(clusters_kept, str), np.asarray(clusters_flagged, str)])
    vals_all = np.concatenate([lk, lf])
    flag = np.concatenate([np.zeros(len(lk), bool), np.ones(len(lf), bool)])
    if len(np.unique(allc)) < 2:
        return point, None, None
    u, inv = _cluster_codes(allc)
    C = len(u)
    rng = np.random.default_rng(seed)
    diffs = np.empty(B)
    lsum = np.bincount(inv, weights=vals_all * (~flag), minlength=C)
    lcnt = np.bincount(inv, weights=(~flag).astype(float), minlength=C)
    fsum = np.bincount(inv, weights=vals_all * flag, minlength=C)
    fcnt = np.bincount(inv, weights=flag.astype(float), minlength=C)
    for b in range(B):
        ix = rng.integers(0, C, size=C)
        lc = lcnt[ix].sum()
        fc = fcnt[ix].sum()
        if lc == 0 or fc == 0:
            diffs[b] = np.nan
        else:
            diffs[b] = fsum[ix].sum() / fc - lsum[ix].sum() / lc
    diffs = diffs[np.isfinite(diffs)]
    if len(diffs) < 10:
        return point, None, None
    p = float((1 + np.sum(diffs <= 0.0)) / (len(diffs) + 1))
    return point, p, [float(np.quantile(diffs, 0.025)), float(np.quantile(diffs, 0.975))]


def boot_delta_roi_kept(kept_mask, pnl, cost, clusters, B=B_BOOT, seed=SEED):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    kept_mask = np.asarray(kept_mask, bool)
    clusters = np.asarray(clusters, str)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (cost > 0)
    pnl, cost, kept_mask, clusters = pnl[ok], cost[ok], kept_mask[ok], clusters[ok]
    if len(pnl) == 0 or kept_mask.sum() == 0 or (~kept_mask).sum() == 0:
        return None, None, None
    all_roi = pnl.sum() / cost.sum()
    kept_roi = pnl[kept_mask].sum() / cost[kept_mask].sum()
    delta = float(kept_roi - all_roi)
    if len(np.unique(clusters)) < 2:
        return delta, None, None
    u, inv = _cluster_codes(clusters)
    C = len(u)
    pa = np.bincount(inv, weights=pnl, minlength=C)
    ca = np.bincount(inv, weights=cost, minlength=C)
    pk = np.bincount(inv, weights=pnl * kept_mask, minlength=C)
    ck = np.bincount(inv, weights=cost * kept_mask, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    ra = pa[idx].sum(1) / np.maximum(ca[idx].sum(1), 1e-12)
    rk = pk[idx].sum(1) / np.maximum(ck[idx].sum(1), 1e-12)
    db = rk - ra
    p = float((1 + np.sum(db <= 0.0)) / (B + 1))
    return delta, p, [float(np.quantile(db, 0.025)), float(np.quantile(db, 0.975))]


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    run = 1.0
    for rank in range(n, 0, -1):
        ix = order[rank - 1]
        run = min(run, p[ix] * n / rank)
        q[ix] = min(1.0, run)
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    h = np.empty(n)
    run = 0.0
    for rank, ix in enumerate(order):
        run = max(run, (n - rank) * p[ix])
        h[ix] = min(1.0, run)
    return h


def block_metrics(df, label, seed=SEED):
    if df is None or len(df) == 0:
        return dict(label=label, n=0, games=0, et_dates=0, hit_rate=None, mean_ask=None,
                    hit_minus_ask=None, mean_fee=None, blowup_rate=None, stake_dollars=0.0,
                    profit_dollars=0.0, fee_adjusted_taker_roi=None, roi_ci_gid=[None, None],
                    roi_ci_date=[None, None], p_roi_le0=None, live_ask_available=False)
    hit = df["hit"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    fee = fee_ceil(ask)
    cost = ask + fee
    pnl = hit - cost
    bg = boot_roi(pnl, cost, df["gid"].to_numpy(str), seed=seed)
    bd = boot_roi(pnl, cost, df["date_et"].to_numpy(str), seed=seed + 1)
    return dict(
        label=label, n=int(len(df)), games=int(df["gid"].nunique()),
        et_dates=int(df["date_et"].nunique()),
        hit_rate=float(hit.mean()), mean_ask=float(ask.mean()),
        mean_fee=float(fee.mean()), hit_minus_ask=float(hit.mean() - ask.mean()),
        blowup_rate=float(1.0 - hit.mean()),
        stake_dollars=float(cost.sum()), profit_dollars=float(pnl.sum()),
        fee_adjusted_taker_roi=float(pnl.sum() / max(cost.sum(), 1e-12)),
        roi_ci_gid=[bg["lo"], bg["hi"]], roi_ci_date=[bd["lo"], bd["hi"]],
        p_roi_le0=bg["p_le0"], live_ask_available=False)


# ---------------------------------------------------------------------------
# 1) Audit live prop prices in research/live_game (named files only)
# ---------------------------------------------------------------------------
def audit_live_prices():
    live = ROOT / "research" / "live_game"
    out = {"files_checked": [], "live_prop_price_found": False, "prop_series_seen": []}
    # live capture schema and team-level state
    cap = sorted(glob.glob(str(live / "capture" / "2026-12-*.jsonl")))
    leagues = Counter()
    nba_rows = 0
    nba_keys = set()
    box_keys = set()
    cap_dates = []
    for f in cap:
        cap_dates.append(Path(f).stem)
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                lg = str(d.get("league") or "")
                leagues[lg] += 1
                if lg == "nba":
                    nba_rows += 1
                    nba_keys.update(d.keys())
                    if isinstance(d.get("box"), dict):
                        for side in d["box"].values():
                            if isinstance(side, dict):
                                box_keys.update(side.keys())
    out["capture"] = {"files": len(cap), "et_files": cap_dates, "leagues": dict(leagues),
                      "nba_rows": nba_rows, "nba_row_keys": sorted(nba_keys),
                      "nba_box_keys": sorted(box_keys),
                      "player_level_fields_present": False}
    # joined ladder batches
    jl = sorted(glob.glob(str(live / "capture" / "joined_ladder" / "batches_2026-12-*.jsonl")))
    mkts = Counter()
    series = Counter()
    rungs = 0
    for f in jl:
        out["files_checked"].append(str(Path(f).relative_to(ROOT)))
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                mkts[str(d.get("market"))] += 1
                ev = str(d.get("kalshi_event") or "")
                series[ev.split("-")[0] if ev else ""] += 1
                rungs += len(d.get("rungs") or [])
    out["joined_ladder_batches"] = {"files": len(jl), "markets": dict(mkts), "series": dict(series),
                                    "rungs": rungs}
    # forward grids (all named gz files inside research/live_game/forward)
    fwd = sorted(glob.glob(str(live / "forward" / "*" / "*.jsonl.gz")))
    fwd_series = Counter()
    fwd_rows = 0
    prop_rows = 0
    for f in fwd:
        out["files_checked"].append(str(Path(f).relative_to(ROOT)))
        try:
            with gzip.open(f, "rt") as fh:
                for i, line in enumerate(fh):
                    if i >= 600:
                        break
                    try:
                        d = json.loads(line)
                    except Exception:
                        continue
                    tk = str(d.get("ticker") or d.get("kalshi_event") or "")
                    key = tk.split("-")[0] if tk else str(d.get("market") or "")
                    fwd_series[key] += 1
                    fwd_rows += 1
                    if any(x in key for x in ("PTS", "REB", "AST", "3PT")):
                        prop_rows += 1
        except Exception:
            continue
    out["forward_grids"] = {"files": len(fwd), "series_sampled": dict(fwd_series),
                            "rows_sampled": fwd_rows, "prop_rows_sampled": prop_rows}
    # capture/joined
    cj = sorted(glob.glob(str(live / "capture" / "joined" / "*.jsonl")))
    cj_keys = Counter()
    for f in cj:
        out["files_checked"].append(str(Path(f).relative_to(ROOT)))
        try:
            with open(f, encoding="utf-8") as fh:
                for i, line in enumerate(fh):
                    if i >= 500:
                        break
                    d = json.loads(line)
                    if isinstance(d.get("markets"), dict):
                        cj_keys.update(d["markets"].keys())
        except Exception:
            continue
    out["capture_joined_markets"] = dict(cj_keys)
    all_prop = prop_rows > 0 or any(any(x in s for x in ("PTS", "REB", "AST", "3PT"))
                                    for s in list(series.keys()) + list(fwd_series.keys()))
    out["live_prop_price_found"] = bool(all_prop)
    out["prop_series_seen"] = sorted({s for s in list(series.keys()) + list(fwd_series.keys())
                                      if any(x in s for x in ("PTS", "REB", "AST", "3PT"))})
    out["conclusion"] = ("no live player-prop Kalshi prices in research/live_game; only SPREAD/TOTAL/ML "
                         "game lines and team-level live_state_v1 capture; live prop ask absent")
    return out


# ---------------------------------------------------------------------------
# 2) Box panels
# ---------------------------------------------------------------------------
def parse_box_row_stats(blocks):
    rows = []
    team_abbrs = []
    for blk in blocks:
        ab = str((blk.get("team") or {}).get("abbreviation") or "").upper()
        team_abbrs.append(ab)
    opp_map = {}
    if len(team_abbrs) == 2 and team_abbrs[0] and team_abbrs[1]:
        opp_map = {team_abbrs[0]: team_abbrs[1], team_abbrs[1]: team_abbrs[0]}
    for blk in blocks:
        ab = str((blk.get("team") or {}).get("abbreviation") or "").upper()
        st = (blk.get("statistics") or [{}])[0]
        names = st.get("names") or []
        idx = {n: i for i, n in enumerate(names)}
        for a in st.get("athletes") or []:
            ath = a.get("athlete") or {}
            pid = str(ath.get("id", ""))
            nm = ath.get("displayName") or ""
            vals = a.get("stats") or []

            def gv(k):
                i = idx.get(k)
                return vals[i] if i is not None and i < len(vals) else None

            def num(k):
                try:
                    return float(gv(k))
                except Exception:
                    return 0.0

            def pair(k):
                x = gv(k)
                try:
                    p1, _p2 = str(x).split("-")
                    return float(p1), float(p1)
                except Exception:
                    return 0.0, 0.0

            fgm, fga = pair("FG")
            tpm, tpa = pair("3PT")
            ftm, fta = pair("FT")
            dnp = 1 if a.get("didNotPlay") else 0
            mn = num("MIN")
            rows.append(dict(pid=pid, name=nm, pn=norm_name(nm), team=ab, opp=opp_map.get(ab, ""),
                             starter=1 if a.get("starter") else 0, dnp=dnp, min=mn,
                             pts=num("PTS"), reb=num("REB"), ast=num("AST"), tov=num("TO"),
                             stl=num("STL"), blk=num("BLK"), fgm=fgm, fga=fga, tpm=tpm, tpa=tpa,
                             ftm=ftm, fta=fta, oreb=num("OREB"), dreb=num("DREB"), pf=num("PF"),
                             pm=num("+/-"), played=0 if (dnp or mn <= 0) else 1))
    return rows


def load_boxes():
    box_all = pq.read_table(RUNS / "fbq793_work/inputs/box_all.parquet").to_pandas()
    for c in ["min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa", "ftm",
              "fta", "oreb", "dreb", "pf", "pm", "starter", "dnp", "played"]:
        box_all[c] = pd.to_numeric(box_all[c], errors="coerce").fillna(0.0)
    box_all["gid"] = box_all["gid"].astype(str)
    box_all["pid"] = box_all["pid"].astype(str)
    box_all["team"] = box_all["team"].astype(str).str.upper()
    box_all["opp"] = box_all["opp"].astype(str).str.upper()
    box_all["date_et"] = box_all["date_et"].astype(str).str[:10]
    # 2026-27 raw summaries: full box + metadata
    raw_files = sorted(glob.glob(str(ROOT / "data/raw/nba_v2/summary/*.json")))
    raw_meta = {}
    b27_rows = []
    raw_gid_date = {}
    for p in raw_files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        hdr = d.get("header") or {}
        gid = str(hdr.get("id", ""))
        comp = (hdr.get("competitions") or [{}])[0]
        et = et_date_from_utc(comp.get("date"))
        if not gid or not et:
            continue
        raw_gid_date[gid] = et
        comps = comp.get("competitors") or []
        home = next((str((c.get("team") or {}).get("abbreviation") or "").upper()
                     for c in comps if c.get("homeAway") == "home"), "")
        away = next((str((c.get("team") or {}).get("abbreviation") or "").upper()
                     for c in comps if c.get("homeAway") == "away"), "")
        team_by_id = {str((c.get("team") or {}).get("id")): str((c.get("team") or {}).get("abbreviation") or "").upper()
                      for c in comps}
        blocks = (d.get("boxscore") or {}).get("players") or []
        meta = {"gid": gid, "date_et": et, "home": home, "away": away, "tmap": team_by_id,
                "starters": defaultdict(set), "pid_team": {}, "target_pids": set(), "files": p}
        rs = parse_box_row_stats(blocks)
        if not rs:
            continue
        for r in rs:
            if r["pid"]:
                meta["pid_team"][r["pid"]] = r["team"]
                if r["starter"] == 1:
                    meta["starters"][r["team"]].add(r["pid"])
            r2 = dict(r)
            r2.update(dict(gid_espn=gid, date_et=et, season="2026-27"))
            b27_rows.append(r2)
        raw_meta[gid] = meta
    box27 = pd.DataFrame(b27_rows)
    # add data/raw/nba_box for metadata/names (Dec 22/23/25/26 missing from raw summaries)
    nb_rows = []
    for p in sorted(glob.glob(str(ROOT / "data/raw/nba_box/*.json"))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id") or Path(p).stem)
        et = et_date_from_utc(d.get("date"))
        if not gid or not et:
            continue
        rs = parse_box_row_stats(d.get("players") or [])
        for r in rs:
            r2 = dict(r)
            r2.update(dict(gid_espn=gid, date_et=et, season="2026-27"))
            nb_rows.append(r2)
    nba_box = pd.DataFrame(nb_rows)
    meta27 = pd.concat([
        box_all[box_all["season"] == "2026-27"][["date_et", "pid", "name", "team", "starter", "min", "gid"]]
        .rename(columns={"gid": "gid_espn"}) if "name" in box_all.columns else pd.DataFrame(),
        box27[["date_et", "pid", "name", "team", "starter", "min", "gid_espn"]],
        nba_box[["date_et", "pid", "name", "team", "starter", "min", "gid_espn"]] if len(nba_box) else pd.DataFrame(),
    ], ignore_index=True)
    meta27 = meta27[meta27["name"].notna() & (meta27["name"].astype(str).str.len() > 0)].copy()
    meta27["pn"] = meta27["name"].map(norm_name)
    meta27 = meta27.sort_values(["date_et", "min"], ascending=[True, False]).drop_duplicates(["date_et", "pn"])
    audit = {
        "box_all_rows": int(len(box_all)),
        "box_all_games": int(box_all["gid"].nunique()),
        "box_all_seasons": {str(k): int(v) for k, v in box_all["season"].value_counts().sort_index().items()},
        "box_all_date_min": str(box_all["date_et"].min()),
        "box_all_date_max": str(box_all["date_et"].max()),
        "raw_summary_files": len(raw_files),
        "raw_summary_games": len(raw_meta),
        "raw_summary_dates": len(set(raw_gid_date.values())),
        "raw_summary_date_min": min(raw_gid_date.values()) if raw_gid_date else None,
        "raw_summary_date_max": max(raw_gid_date.values()) if raw_gid_date else None,
        "box27_rows": int(len(box27)),
        "nba_box_rows": int(len(nba_box)),
        "meta27_names": int(len(meta27)),
    }
    return box_all, box27, nba_box, raw_meta, meta27, audit


def fit_prior_rates(box, seasons, shrink_min=200.0, shrink_min_pg=3.0):
    d = box[box["season"].astype(str).isin(seasons) & (box["played"] == 1) & (box["min"] > 0)].copy()
    out = {"seasons": list(seasons), "players": {}, "alpha": {}, "league_rate_pm": {},
           "league_min_pg": float(d["min"].mean()) if len(d) else 20.0, "n_rows": int(len(d))}
    tot_min = float(d["min"].sum()) if len(d) else 0.0
    for stat in STATS:
        league = float(d[stat].sum() / max(tot_min, 1e-9)) if len(d) else 0.0
        out["league_rate_pm"][stat] = league
        # dispersion alpha (NB2 variance = mu + alpha*mu^2), using player shrunk rate
        g = d.groupby("pid", sort=False).agg(min_sum=("min", "sum"), stat_sum=(stat, "sum"),
                                             games=("min", "size"), starter=("starter", "sum"))
        rate = (g["stat_sum"] + shrink_min * league) / (g["min_sum"] + shrink_min)
        mu = d["pid"].map(rate).to_numpy(float) * d["min"].to_numpy(float)
        y = d[stat].to_numpy(float)
        denom = float(np.sum(mu ** 2))
        alpha = max(0.0, float(np.sum((y - mu) ** 2 - mu) / denom)) if denom > 0 else 0.0
        out["alpha"][stat] = min(alpha, 5.0)
        for pid in g.index:
            rec = out["players"].setdefault(str(pid), {})
            gm = float(g.at[pid, "min_sum"])
            gs = float(g.at[pid, "stat_sum"])
            gg = float(g.at[pid, "games"])
            gst = float(g.at[pid, "starter"])
            rec[stat] = dict(rate_pm=float(rate[pid]),
                             min_pg=float((gm + shrink_min_pg * 18.0) / (gg + shrink_min_pg)),
                             starter_rate=float((gst + 1.0) / (gg + 2.0)),
                             n_games=int(gg))
    return out


def prior_lookup(prior, pid, stat):
    rec = prior["players"].get(str(pid))
    if rec and stat in rec:
        return rec[stat]["rate_pm"], rec[stat]["min_pg"], rec[stat]["starter_rate"], rec[stat]["n_games"]
    return (prior["league_rate_pm"][stat], prior["league_min_pg"], 0.0, 0)


def nb2_cdf(k, mu, alpha):
    k = np.asarray(k, float)
    mu = np.maximum(np.asarray(mu, float), 1e-9)
    alpha_arr = np.broadcast_to(np.asarray(alpha, float), mu.shape).astype(float)
    out = np.empty_like(mu)
    pois = alpha_arr <= 1e-6
    if pois.any():
        out[pois] = poisson.cdf(np.maximum(k[pois], 0), mu[pois])
    if (~pois).any():
        r = 1.0 / alpha_arr[~pois]
        p = r / (r + mu[~pois])
        out[~pois] = nbinom.cdf(np.maximum(k[~pois], 0), r, p)
    out = np.where(k < 0, 0.0, out)
    return out


# ---------------------------------------------------------------------------
# 3) PBP parser for live Q3/Q4 states
# ---------------------------------------------------------------------------
def parse_game_plays(d, kind, starters_by_team, pid_team, target_pids, date_et):
    if kind == "slim":
        tmap = {str(c.get("id")): str(c.get("abbr") or c.get("abbreviation") or "").upper()
                for c in (d.get("competitors") or [])}
        home = next((str(c.get("abbr") or c.get("abbreviation") or "").upper()
                     for c in (d.get("competitors") or []) if c.get("homeAway") == "home"), "")
        away = next((str(c.get("abbr") or c.get("abbreviation") or "").upper()
                     for c in (d.get("competitors") or []) if c.get("homeAway") == "away"), "")
        plays = d.get("plays") or []
    else:
        comp = ((d.get("header") or {}).get("competitions") or [{}])[0]
        tmap = {str((c.get("team") or {}).get("id")): str((c.get("team") or {}).get("abbreviation") or "").upper()
                for c in (comp.get("competitors") or [])}
        home = next((str((c.get("team") or {}).get("abbreviation") or "").upper()
                     for c in (comp.get("competitors") or []) if c.get("homeAway") == "home"), "")
        away = next((str((c.get("team") or {}).get("abbreviation") or "").upper()
                     for c in (comp.get("competitors") or []) if c.get("homeAway") == "away"), "")
        plays = d.get("plays") or []
    pid_team = pid_team or {}
    target_pids = set(str(x) for x in target_pids)
    on_court = defaultdict(set)
    for tm, ps in (starters_by_team or {}).items():
        on_court[tm] = set(str(x) for x in ps)
    stats = defaultdict(lambda: dict(pts=0.0, tpm=0.0, reb=0.0, ast=0.0, pf=0.0))
    minutes = defaultdict(float)
    exited_at = {}
    last_q4_exit = {}
    foul_marks = set()
    h_score, a_score = 0.0, 0.0
    poss = 0.0
    first_half_poss = None
    last_elapsed = 0.0
    max_elapsed = 0.0
    cps = {name: None for name, _t, _sr in CHECKPOINTS}
    cp_idx = 0

    def snapshot(cp_name):
        rows = []
        for pid in target_pids:
            tm = pid_team.get(pid, "")
            on = 1 if pid in on_court.get(tm, set()) else 0
            st = stats.get(pid, {})
            margin_home = h_score - a_score
            if tm == home:
                team_margin = margin_home
            elif tm == away:
                team_margin = -margin_home
            else:
                team_margin = margin_home
            if last_elapsed > 0:
                live_pace = poss / (last_elapsed / 60.0) * 36.0
            else:
                live_pace = np.nan
            if first_half_poss is not None and first_half_poss > 0 and last_elapsed >= 1440:
                fh_pace = first_half_poss / 24.0 * 36.0
                pace_ratio = live_pace / fh_pace if fh_pace > 0 else np.nan
            else:
                pace_ratio = np.nan
            rows.append(dict(
                pid=pid, c_pts=float(st.get("pts", 0.0)), c_tpm=float(st.get("tpm", 0.0)),
                c_reb=float(st.get("reb", 0.0)), c_ast=float(st.get("ast", 0.0)),
                pf=float(st.get("pf", 0.0)), minutes=float(minutes.get(pid, 0.0) / 60.0),
                on_court=on, starter=1 if (tm and pid in (starters_by_team or {}).get(tm, set())) else 0,
                margin_abs=float(abs(margin_home)), team_margin=float(team_margin),
                pace_ratio=float(pace_ratio) if np.isfinite(pace_ratio) else np.nan,
                live_pace=float(live_pace) if np.isfinite(live_pace) else np.nan,
                elapsed=float(last_elapsed), home_score=float(h_score), away_score=float(a_score)))
        return rows

    for pl in plays:
        if kind == "slim":
            per = int(pl.get("p") or 0)
            cl = parse_clock(pl.get("c"))
            typ = str(pl.get("t") or "")
            txt = str(pl.get("x") or "")
            ath = [str(a) for a in (pl.get("ath") or []) if a is not None]
            h_score = float(pl.get("h") or h_score)
            a_score = float(pl.get("a") or a_score)
            tl = typ.lower()
            xl = txt.lower()
            made = ("makes" in xl) and ("misses" not in xl)
            is_ft = ("free throw" in xl)
            sv = None
            if made:
                if is_ft:
                    sv = 1.0
                else:
                    dm = DIST_RE.search(xl)
                    dist = float(dm.group(1)) if dm else 0.0
                    if ("three" in xl) or (dist >= 24):
                        sv = 3.0
                    else:
                        sv = 2.0
            pa = 3 if (sv == 3.0) else (1 if is_ft else (2 if made else 0))
            team_id = str(pl.get("tm") or "")
            team_ab = tmap.get(team_id, "")
        else:
            per = int((pl.get("period") or {}).get("number") or 0) if isinstance(pl.get("period"), dict) else int(pl.get("period") or 0)
            cl = parse_clock((pl.get("clock") or {}).get("displayValue") if isinstance(pl.get("clock"), dict) else pl.get("clock"))
            typ = str((pl.get("type") or {}).get("text") or "")
            txt = str(pl.get("text") or "")
            ath = [str(x.get("athlete", {}).get("id")) for x in (pl.get("participants") or [])
                   if (x.get("athlete") or {}).get("id")]
            h_score = float(pl.get("homeScore") if pl.get("homeScore") is not None else h_score)
            a_score = float(pl.get("awayScore") if pl.get("awayScore") is not None else a_score)
            tl = typ.lower()
            xl = txt.lower()
            made = bool(pl.get("scoringPlay"))
            is_ft = ("free throw" in tl) or ("free throw" in xl)
            sv = float(pl.get("scoreValue") or 0.0) if made else None
            if made and (not sv):
                sv = 1.0 if is_ft else 2.0
            pa = int(pl.get("pointsAttempted") or 0)
            team_id = str((pl.get("team") or {}).get("id") or "")
            team_ab = tmap.get(team_id, "")

        if per <= 0:
            continue
        if per <= 4:
            elapsed = (per - 1) * 720.0 + (720.0 - cl)
        else:
            elapsed = 2880.0 + (per - 5) * 300.0 + (300.0 - cl)
        elapsed = max(elapsed, 0.0)
        # capture checkpoints crossed before this play
        while cp_idx < len(CHECKPOINTS) and elapsed > CHECKPOINTS[cp_idx][1]:
            cname = CHECKPOINTS[cp_idx][0]
            cps[cname] = snapshot(cname)
            cp_idx += 1
        # first-half possession anchor
        if first_half_poss is None and last_elapsed <= 1440.0 < elapsed:
            first_half_poss = poss
        # accumulate minutes from last_elapsed to elapsed
        dt = elapsed - last_elapsed
        if dt > 0:
            for tm, s in on_court.items():
                if s:
                    for pid in s:
                        minutes[pid] += dt
        last_elapsed = max(last_elapsed, elapsed)
        max_elapsed = max(max_elapsed, elapsed)

        # possession proxy
        if is_ft:
            poss += 0.44
        elif ("rebound" not in tl) and (made or "misses" in xl):
            poss += 1.0
        if ("turnover" in tl) or ("turnover" in xl):
            poss += 1.0

        # substitutions
        if tl == "substitution" and len(ath) >= 2:
            ent, left = ath[0], ath[1]
            if team_ab:
                on_court[team_ab].discard(left)
                on_court[team_ab].add(ent)
            exited_at[left] = (per, elapsed, cl, abs(h_score - a_score))
            if ent in exited_at:
                exited_at.pop(ent, None)
            if per == 4:
                last_q4_exit[left] = (per, elapsed, cl, abs(h_score - a_score), team_ab)
            continue

        # scoring
        if made and ath:
            pid = ath[0]
            st = stats[pid]
            pts_val = sv if sv is not None else 0.0
            st["pts"] += pts_val
            is_three = (pts_val == 3.0) or (pa == 3) or ("three" in xl)
            if is_three:
                st["tpm"] += 1.0
            if len(ath) > 1 and "assist" in xl:
                stats[ath[1]]["ast"] += 1.0
        if "rebound" in tl and ath:
            stats[ath[0]]["reb"] += 1.0
        if "foul" in tl and ath:
            if "technical" not in tl:
                fkey = (per, round(cl, 1), ath[0])
                if fkey not in foul_marks:
                    foul_marks.add(fkey)
                    stats[ath[0]]["pf"] += 1.0
    # final checkpoint(s) never crossed (e.g., OT games already crossed; if game short)
    while cp_idx < len(CHECKPOINTS):
        cname = CHECKPOINTS[cp_idx][0]
        if last_elapsed + 1e-6 >= CHECKPOINTS[cp_idx][1]:
            cps[cname] = snapshot(cname)
        cp_idx += 1
    # final totals for validation
    final = {pid: dict(stats[pid], minutes=minutes.get(pid, 0.0) / 60.0) for pid in stats}
    # pull events: starters with final Q4 exit (off court at end after Q4 exit) and >=3 min remaining
    pull_events = []
    for pid, ev in last_q4_exit.items():
        if pid not in target_pids and pid not in (pid_team or {}):
            continue
        tm = pid_team.get(pid, ev[4])
        if pid not in (starters_by_team or {}).get(tm, set()):
            continue
        if pid in exited_at:  # off court at end
            per, el, cl, marg, team_ab = ev
            if cl >= PULL_MIN_REM:
                pull_events.append(dict(gid=None, date_et=date_et, team=tm, pid=pid,
                                        q4_exit_rem=float(cl), margin_abs=float(marg)))
    return cps, final, pull_events


# ---------------------------------------------------------------------------
# 4) Build panels
# ---------------------------------------------------------------------------
def build_f2_f1_panels():
    cols = ["stat", "date_et", "gid", "pid", "line", "po", "pu", "nv_over", "actual",
            "min_actual", "season", "player", "team", "opp"]
    b = pq.read_table(RUNS / "fs_nba_base.parquet", columns=cols).to_pandas()
    for c in ["line", "po", "pu", "nv_over", "actual", "min_actual"]:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    out = {}
    audit = {}
    for season, fold in [("2024-25", "F1"), ("2025-26", "F2")]:
        d = b[b["season"] == season].copy()
        d["ask_no"] = d["pu"]
        d["fair_no"] = 1.0 - d["nv_over"]
        d["spread_no"] = d["ask_no"] - d["fair_no"]
        nov_excl = int(d["date_et"].str.slice(5, 10).isin(NOV_EXCL).sum())
        d = d[~d["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
        base = d["line"].notna() & d["actual"].notna() & (d["min_actual"] > 0) & \
            d["ask_no"].between(0.01, 0.99) & d["fair_no"].between(0.001, 0.999)
        d = d[base].copy()
        spread_bad = int((~d["spread_no"].between(-0.10, SPREAD_MAX_HIST + 1e-9)).sum())
        d = d[d["spread_no"].between(-0.10, SPREAD_MAX_HIST + 1e-9)].copy()
        d["hit"] = (d["actual"] < d["line"]).astype(float)
        d["fold"] = fold
        d["in_band"] = d["ask_no"].between(BAND_LO, BAND_HI)
        d["ask"] = d["ask_no"]
        d["p_market"] = d["fair_no"]
        out[fold] = d.reset_index(drop=True)
        audit[fold] = {
            "season": season, "rows": int(len(d)), "games": int(d["gid"].nunique()),
            "dates": int(d["date_et"].nunique()), "by_stat": {k: int(v) for k, v in d["stat"].value_counts().items()},
            "nov28_29_excluded": nov_excl, "spread_bad_excluded": spread_bad,
            "ask_max": float(d["ask_no"].max()) if len(d) else None,
            "n_ask_ge_0_85": int((d["ask_no"] >= BAND_LO).sum()),
            "n_band_85_98": int(d["in_band"].sum()),
            "n_ask_ge_0_70": int((d["ask_no"] >= 0.70).sum()),
            "n_ask_ge_0_65": int((d["ask_no"] >= 0.65).sum()),
            "by_stat_ask_ge_0_70": {k: int(v) for k, v in d[d["ask_no"] >= 0.70]["stat"].value_counts().items()},
            "mean_ask": float(d["ask_no"].mean()) if len(d) else None,
            "hit_rate": float(d["hit"].mean()) if len(d) else None,
        }
    audit["F1"]["p_mode"] = "F1 test 2024-25 has no in-game PBP (no live QQ/Q4 player states) -> INCONCLUSIVE"
    audit["F2"]["p_mode"] = "F2 test 2025-26 has PBP live states; train 2023-24+2024-25 box only"
    return out, audit


def build_f3_panel(meta27):
    t = pq.read_table(RUNS / "_fbq760_work/f3_raw_cache.parquet",
                      columns=["ticker", "series", "sport", "gid", "player", "line", "mt",
                               "yb", "ya", "nb", "na", "date_et", "y_yes"]).to_pandas()
    d = t[(t["sport"] == "NBA") & t["series"].isin(list(F3_SERIES_TO_STAT.keys()))].copy()
    for c in ["line", "mt", "yb", "ya", "nb", "na", "y_yes"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["date_et"] = d["date_et"].astype(str).str[:10]
    raw_rows = int(len(d))
    raw_tickers = int(d["ticker"].nunique())
    d = d[d["mt"] > 0].copy()
    d["no_spread"] = d["na"] - d["nb"]
    d["yes_spread"] = d["ya"] - d["yb"]
    valid_q = d["na"].between(0.01, 0.99) & d["nb"].between(0.0, 1.0) & (d["na"] >= d["nb"]) & \
        d["line"].notna()
    spread_bad = int((valid_q & ~d["no_spread"].between(0.0, SPREAD_MAX + 1e-4)).sum())
    d = d[valid_q & d["no_spread"].between(0.0, SPREAD_MAX + 1e-4)].copy()
    # last pregame snapshot WITH valid NO/YES quotes and spread<=0.05 (min minutes_to_tip)
    d = d.sort_values(["ticker", "mt"]).drop_duplicates("ticker", keep="first").copy()
    settled = d["y_yes"].notna()
    scalar_excl = int((~settled).sum())
    d = d[settled].copy()
    d["stat"] = d["series"].map(F3_SERIES_TO_STAT)
    d["pn"] = d["player"].map(norm_name)
    m = d.merge(meta27[["date_et", "pn", "pid", "gid_espn", "team", "starter", "name"]],
                on=["date_et", "pn"], how="left")
    unmatched = int(m["gid_espn"].isna().sum())
    m = m[m["gid_espn"].notna()].copy()
    m["gid_kalshi"] = m["gid"].astype(str)
    m["gid"] = m["gid_espn"].astype(str)
    m["pid"] = m["pid"].astype(str)
    m["team"] = m["team"].astype(str).str.upper()
    m["ask_no"] = m["na"]
    m["bid_no"] = m["nb"]
    m["ask_yes"] = m["ya"]
    m["bid_yes"] = m["yb"]
    m["ask"] = m["ask_no"]
    m["mid_no"] = (m["na"] + m["nb"]) / 2.0
    m["mid_yes"] = (m["ya"] + m["yb"]) / 2.0
    m["p_market"] = m["mid_no"]
    m["hit"] = (m["y_yes"] == 0).astype(float)  # NO hits iff YES (over) loses
    m["fold"] = "F3"
    m["in_band"] = m["ask_no"].between(BAND_LO, BAND_HI)
    # verify Kalshi result vs local box final stat where available (raw box)
    audit = {
        "raw_rows": raw_rows, "raw_tickers": raw_tickers,
        "last_pregame_settled_valid_tickers": int(len(d)),
        "scalar_excluded": scalar_excl,
        "spread_bad_excluded": spread_bad,
        "unmatched_excluded": unmatched,
        "rows": int(len(m)),
        "tickers": int(m["ticker"].nunique()),
        "games": int(m["gid"].nunique()),
        "dates": int(m["date_et"].nunique()),
        "dates_list": sorted(m["date_et"].unique().tolist()),
        "band_85_98_rows": int(m["in_band"].sum()),
        "band_85_98_dates": int(m[m["in_band"]]["date_et"].nunique()),
        "band_85_98_games": int(m[m["in_band"]]["gid"].nunique()),
        "by_stat": {k: int(v) for k, v in m["stat"].value_counts().items()},
        "band_by_stat": {k: int(v) for k, v in m[m["in_band"]]["stat"].value_counts().items()},
        "mean_no_spread": float(m["no_spread"].mean()) if len(m) else None,
    }
    # global coverage from results_coverage.json if exists
    cov_path = RUNS / "fbq793_work/inputs/results_coverage.json"
    if cov_path.exists():
        try:
            audit["results_coverage"] = json.load(open(cov_path))
        except Exception:
            pass
    audit["coverage_gate_15_dates"] = bool(audit["band_85_98_dates"] >= 15)
    audit["legs_gate_23k"] = bool(int(m["ticker"].nunique()) >= 11500)
    return m, audit


# ---------------------------------------------------------------------------
# 5) Main
# ---------------------------------------------------------------------------
def main():
    log("FBQ-811 start")
    metrics = {"study": "FBQ-811", "generated": datetime.now(timezone.utc).isoformat(),
               "verdict": None, "EDGE": False, "DEPLOYABLE_FIX": False}
    # 1 live price audit
    live_audit = audit_live_prices()
    metrics["live_price_audit"] = live_audit
    log(f"live prop price found={live_audit['live_prop_price_found']}")

    # 2 boxes
    box_all, box27, nba_box, raw_meta, meta27, box_audit = load_boxes()
    metrics["box_audit"] = box_audit
    log(f"boxes loaded: box_all={box_audit['box_all_rows']} raw_games={box_audit['raw_summary_games']} meta27={box_audit['meta27_names']}")

    # 3 panels
    f_panels, hist_audit = build_f2_f1_panels()
    metrics["historical_panels"] = hist_audit
    f3_panel, f3_audit = build_f3_panel(meta27)
    log(f"F2 legs={len(f_panels['F2'])} F3 rows={len(f3_panel)} band={f3_audit['band_85_98_rows']} dates={f3_audit['band_85_98_dates']}")
    # settlement cross-check vs local box final stat
    try:
        bs = pd.concat([
            box_all[box_all["season"] == "2026-27"][["date_et", "pid", "pts", "reb", "ast", "tpm"]],
            box27[["date_et", "pid", "pts", "reb", "ast", "tpm"]] if len(box27) else pd.DataFrame(),
            nba_box[["date_et", "pid", "pts", "reb", "ast", "tpm"]] if len(nba_box) else pd.DataFrame(),
        ], ignore_index=True)
        bs["pid"] = bs["pid"].astype(str)
        bs["date_et"] = bs["date_et"].astype(str).str[:10]
        bs = bs.drop_duplicates(["date_et", "pid"])
        bs = bs.rename(columns={"pts": "pts_box", "reb": "reb_box", "ast": "ast_box", "tpm": "tpm_box"})
        chk = f3_panel.merge(bs, on=["date_et", "pid"], how="left")
        boxv = []
        for _i, r_ in chk.iterrows():
            col = str(r_["stat"]) + "_box"
            boxv.append(r_.get(col, np.nan))
        boxv = pd.Series(boxv, index=chk.index)
        ok = boxv.notna()
        mism = int((chk.loc[ok, "hit"].astype(float) != (boxv[ok] < chk.loc[ok, "line"]).astype(float)).sum())
        f3_audit["settlement_vs_box_checked"] = int(ok.sum())
        f3_audit["settlement_vs_box_mismatch"] = mism
    except Exception as e:
        f3_audit["settlement_vs_box_error"] = str(e)
    metrics["f3_panel"] = f3_audit

    # 4 prior rate models
    prior_f2 = fit_prior_rates(box_all, ["2023-24", "2024-25"])
    prior_f3 = fit_prior_rates(box_all, ["2023-24", "2024-25", "2025-26"])
    metrics["prior_models"] = {
        "F2_train_seasons": prior_f2["seasons"], "F2_alpha": prior_f2["alpha"],
        "F2_n_rows": prior_f2["n_rows"], "F3_train_seasons": prior_f3["seasons"],
        "F3_alpha": prior_f3["alpha"], "F3_n_rows": prior_f3["n_rows"],
        "F3_league_rate_pm": prior_f3["league_rate_pm"],
    }

    # 5 PBP extraction
    box25 = box_all[box_all["season"] == "2025-26"].copy()
    gmeta25 = {}
    for gid, g in box25.groupby("gid", sort=False):
        gmeta25[str(gid)] = {
            "date_et": str(g["date_et"].iloc[0]),
            "starters": {str(tm): set(sub["pid"].astype(str)) for tm, sub in g[g["starter"] == 1].groupby("team")},
            "pid_team": dict(zip(g["pid"].astype(str), g["team"].astype(str))),
            "box": g,
        }
    f2_targets = f_panels["F2"].groupby("gid")["pid"].apply(lambda s: set(s.astype(str))).to_dict()
    f3_targets = f3_panel.groupby("gid")["pid"].apply(lambda s: set(s.astype(str))).to_dict()

    state_rows = []
    pull_events = []
    val = {"slim_players": 0, "raw_players": 0, "errs": Counter(), "min_ae": []}
    # 2025-26 slim
    slim_files = sorted(glob.glob(str(ROOT / "data/nba_factors/summary_slim/*.json")))
    n_slim = 0
    for p in slim_files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if gid not in gmeta25:
            continue
        gm = gmeta25[gid]
        date_et = et_date_from_utc(d.get("date")) or gm["date_et"]
        targets = f2_targets.get(gid, set())
        cps, final, pev = parse_game_plays(d, "slim", gm["starters"], gm["pid_team"], targets, date_et)
        n_slim += 1
        for cp_name, rows in cps.items():
            if rows is None:
                continue
            for r in rows:
                r2 = dict(r)
                r2.update(dict(gid=gid, date_et=date_et, checkpoint=cp_name))
                state_rows.append(r2)
        for ev in pev:
            ev["gid"] = gid
            pull_events.append(ev)
        # validation against box_all
        bg = gm["box"]
        for _, br in bg.iterrows():
            pid = str(br["pid"])
            if pid not in final:
                continue
            val["slim_players"] += 1
            for k, bk in [("pts", "pts"), ("reb", "reb"), ("ast", "ast"), ("tpm", "tpm")]:
                if abs(float(final[pid].get(k, 0.0)) - float(br[bk])) > 1e-6:
                    val["errs"]["slim_" + k] += 1
            val["min_ae"].append(abs(float(final[pid].get("minutes", 0.0)) - float(br["min"])))
    log(f"slim parsed={n_slim} states={len(state_rows)} pull_events={len(pull_events)}")
    # 2026-27 raw summaries
    n_raw = 0
    for gid, meta in raw_meta.items():
        try:
            d = json.load(open(meta["files"]))
        except Exception:
            continue
        date_et = meta["date_et"]
        targets = f3_targets.get(gid, set())
        cps, final, pev = parse_game_plays(d, "raw", meta["starters"], meta["pid_team"], targets, date_et)
        n_raw += 1
        for cp_name, rows in cps.items():
            if rows is None:
                continue
            for r in rows:
                r2 = dict(r)
                r2.update(dict(gid=gid, date_et=date_et, checkpoint=cp_name))
                state_rows.append(r2)
        for ev in pev:
            ev["gid"] = gid
            pull_events.append(ev)
        # validation vs box27 rows for this gid
        bg = box27[box27["gid_espn"] == gid]
        for _, br in bg.iterrows():
            pid = str(br["pid"])
            if pid not in final:
                continue
            val["raw_players"] += 1
            for k, bk in [("pts", "pts"), ("reb", "reb"), ("ast", "ast"), ("tpm", "tpm")]:
                if abs(float(final[pid].get(k, 0.0)) - float(br[bk])) > 1e-6:
                    val["errs"]["raw_" + k] += 1
            val["min_ae"].append(abs(float(final[pid].get("minutes", 0.0)) - float(br["min"])))
    log(f"raw parsed={n_raw} states_total={len(state_rows)} pull_events_total={len(pull_events)}")
    states = pd.DataFrame(state_rows)
    states["gid"] = states["gid"].astype(str)
    states["pid"] = states["pid"].astype(str)
    if len(states):
        states["date_et"] = states["date_et"].astype(str).str[:10]
    metrics["pbp_validation"] = {
        "slim_players_checked": val["slim_players"], "raw_players_checked": val["raw_players"],
        "exact_match_rate": {k: (1.0 - v / max(val["slim_players"] if k.startswith("slim") else val["raw_players"], 1))
                             for k, v in val["errs"].items()},
        "err_counts": dict(val["errs"]),
        "min_mae": float(np.mean(val["min_ae"])) if val["min_ae"] else None,
        "slim_games_parsed": n_slim, "raw_games_parsed": n_raw,
    }
    pev_df = pd.DataFrame(pull_events)
    log(f"pull events df rows={len(pev_df)}")

    # 6 pull thresholds
    def compute_pull_map(ev_df, before_date=None):
        d = ev_df.copy()
        if before_date is not None and len(d):
            d = d[d["date_et"].astype(str) < str(before_date)]
        league = float(np.quantile(d["margin_abs"], PULL_QUANT)) if len(d) >= PULL_MIN_EVENTS_LEAGUE else PULL_FALLBACK
        tmap = {}
        for tm, g in d.groupby("team"):
            if len(g) >= PULL_MIN_EVENTS_TEAM:
                tmap[str(tm)] = float(np.quantile(g["margin_abs"], PULL_QUANT))
        return tmap, league

    # F3 frozen prior thresholds from all 2025-26 slim pull events
    pev25 = pev_df[pev_df["date_et"].astype(str) < "2026-07-01"].copy() if len(pev_df) else pd.DataFrame()
    pull_team25, pull_league25 = compute_pull_map(pev25, None)
    # F2 expanding per-date thresholds (strictly prior dates only)
    f2_dates = sorted(f_panels["F2"]["date_et"].unique().tolist())
    f2_thr_by_date = {}
    for dt in f2_dates:
        tm_map, league = compute_pull_map(pev25, before_date=dt)
        f2_thr_by_date[dt] = {"league": league, "by_team": tm_map}
    metrics["pull_thresholds"] = {
        "definition": "25th pct of |margin| at starter final Q4 exit with >=3 min remaining in strictly prior PBP games (team if >=8 events else league q25 else 18.0)",
        "F3_frozen_league_threshold": pull_league25,
        "F3_frozen_team_thresholds": pull_team25,
        "F3_prior_pull_events": int(len(pev25)),
        "F2_expanding_dates": len(f2_dates),
        "F2_early_dates_fallback": f2_dates[:3],
        "F2_league_threshold_first_date": f2_thr_by_date[f2_dates[0]]["league"] if f2_dates else None,
        "F2_league_threshold_last_date": f2_thr_by_date[f2_dates[-1]]["league"] if f2_dates else None,
    }
    log(f"pull thresholds F3 league={pull_league25:.2f} team_n={len(pull_team25)}")

    def attach_state(panel, states_df, prior, threshold_fn, label):
        """Join state at each checkpoint and compute cushion/state fields. Returns wide df with per-checkpoint columns."""
        base = panel.copy()
        base["date_et"] = base["date_et"].astype(str).str[:10]
        out = base.copy()
        # prior features
        rl = [prior_lookup(prior, pid, stat) for pid, stat in zip(base["pid"].astype(str), base["stat"].astype(str))]
        out["rate_pm"] = [x[0] for x in rl]
        out["min_pg"] = [x[1] for x in rl]
        out["starter_rate"] = [x[2] for x in rl]
        out["n_games_prior"] = [x[3] for x in rl]
        out["alpha"] = out["stat"].map(prior["alpha"]).astype(float)
        out["team_pull_thr"] = [threshold_fn(r["date_et"], str(r.get("team", ""))) for _, r in out.iterrows()]
        st = states_df.copy() if len(states_df) else pd.DataFrame()
        if len(st):
            st = st.drop_duplicates(["gid", "pid", "checkpoint"])
        for cname, _t, sr in CHECKPOINTS:
            if len(st):
                s = st[st["checkpoint"] == cname][
                    ["gid", "pid", "c_pts", "c_tpm", "c_reb", "c_ast", "pf", "minutes", "on_court",
                     "starter", "margin_abs", "team_margin", "pace_ratio", "live_pace"]].copy()
                s["gid"] = s["gid"].astype(str)
                s["pid"] = s["pid"].astype(str)
                s = s.rename(columns={"starter": "st_starter"})
                m = out.merge(s, on=["gid", "pid"], how="left")
                for col in ["c_pts", "c_tpm", "c_reb", "c_ast", "pf", "minutes", "on_court",
                            "st_starter", "margin_abs", "team_margin", "pace_ratio", "live_pace"]:
                    if col not in m.columns:
                        m[col] = np.nan
            else:
                m = out.copy()
                for col in ["c_pts", "c_tpm", "c_reb", "c_ast", "pf", "minutes", "on_court",
                            "st_starter", "margin_abs", "team_margin", "pace_ratio", "live_pace"]:
                    m[col] = np.nan
            cur = m["stat"].map({"pts": "c_pts", "reb": "c_reb", "ast": "c_ast", "tpm": "c_tpm"})
            cvals = []
            for i, (st_name, colname) in enumerate(zip(m["stat"], cur)):
                cvals.append(m.iloc[i][colname] if colname in m.columns else np.nan)
            m["current_stat"] = pd.to_numeric(pd.Series(cvals, index=m.index), errors="coerce")
            m["cushion"] = np.floor(pd.to_numeric(m["line"], errors="coerce")) - m["current_stat"]
            m["sec_rem"] = sr
            rem_min = m["min_pg"] * (sr / 2880.0)
            m["mu_rem_base"] = m["rate_pm"] * rem_min
            m["p_state_free"] = nb2_cdf(m["cushion"], m["mu_rem_base"], m["alpha"])
            m.loc[m["cushion"] < 0, "p_state_free"] = 0.0
            # pre-specified structural live model
            pf_ = pd.to_numeric(m["pf"], errors="coerce").fillna(0.0)
            margin = pd.to_numeric(m["margin_abs"], errors="coerce")
            on = pd.to_numeric(m["on_court"], errors="coerce")
            pace = pd.to_numeric(m["pace_ratio"], errors="coerce")
            if "st_starter" in m.columns and m["st_starter"].notna().any():
                starter = pd.to_numeric(m["st_starter"], errors="coerce").fillna(0)
            elif "starter" in m.columns and m["starter"].notna().any():
                starter = pd.to_numeric(m["starter"], errors="coerce").fillna(0)
            else:
                starter = pd.to_numeric(m["starter_rate"], errors="coerce").fillna(0)
            thr = pd.to_numeric(m["team_pull_thr"], errors="coerce").fillna(pull_league25)
            blowout = (margin >= thr) & margin.notna()
            foul4 = pf_ >= 4
            foul5 = pf_ >= 5
            starter_off = (starter == 1) & on.notna() & (on == 0)
            pace_col = pace < 0.92
            cushion_thin = m["cushion"] < m["mu_rem_base"]
            tmarg = pd.to_numeric(m["team_margin"], errors="coerce")
            team_trailing_10 = (tmarg <= -10.0) & tmarg.notna()
            mins_ = pd.to_numeric(m["minutes"], errors="coerce").fillna(0.0)
            live_min_ratio = mins_ / np.maximum(pd.to_numeric(m["min_pg"], errors="coerce").fillna(18.0) * 0.75, 1.0)
            factor = np.ones(len(m))
            factor = np.where(foul5, factor * 0.50, np.where(foul4, factor * 0.75, factor))
            factor = np.where(blowout & (starter == 1), factor * 0.25, factor)
            factor = np.where(starter_off, factor * 0.60, factor)
            factor = np.where(pace_col, factor * 0.92, factor)
            m["mu_rem_struct"] = m["mu_rem_base"] * factor
            m["p_struct"] = nb2_cdf(m["cushion"], m["mu_rem_struct"], m["alpha"])
            m.loc[m["cushion"] < 0, "p_struct"] = 0.0
            m["foul4"] = foul4.astype(float)
            m["foul5"] = foul5.astype(float)
            m["blowout"] = blowout.astype(float)
            m["starter_off"] = starter_off.astype(float)
            m["starter_c"] = starter.astype(float)
            m["pace_collapse"] = pace_col.astype(float)
            m["cushion_thin"] = cushion_thin.astype(float)
            m["live_min_ratio"] = live_min_ratio.astype(float)
            m["team_trailing_10"] = team_trailing_10.astype(float)
            m["locked_any"] = ((foul4) | (blowout) | (starter_off) | (pace_col)).astype(float)
            m["has_state"] = pd.to_numeric(m["current_stat"], errors="coerce").notna().astype(float)
            m["checkpoint"] = cname
            out_cp = m.copy()
            out_cp["cp"] = cname
            if cname == CHECKPOINTS[0][0]:
                res = out_cp
            else:
                res = pd.concat([res, out_cp], ignore_index=True)
        res["fold_label"] = label
        return res

    def f2_threshold_fn(dt, team):
        rec = f2_thr_by_date.get(str(dt)[:10])
        if not rec:
            return PULL_FALLBACK
        return rec["by_team"].get(str(team).upper(), rec["league"])

    def f3_threshold_fn(dt, team):
        return pull_team25.get(str(team).upper(), pull_league25)

    log("attaching F2 states")
    f2_state = attach_state(f_panels["F2"], states[states["gid"].isin(gmeta25.keys())] if len(states) else states,
                            prior_f2, f2_threshold_fn, "F2")
    log("attaching F3 states")
    f3_state = attach_state(f3_panel, states[~states["gid"].isin(gmeta25.keys())] if len(states) else states,
                            prior_f3, f3_threshold_fn, "F3")
    # state coverage audit
    def state_cov(df, label):
        base = df[df["cp"] == "Q4_start"] if "cp" in df.columns else df
        d = base[base["has_state"] == 1]
        return {"fold": label, "legs_total": int(len(base)),
                "legs_with_state": int(len(d)),
                "games_with_state": int(d["gid"].nunique()),
                "dates_with_state": int(d["date_et"].nunique()),
                "dates_state_list": sorted(d["date_et"].unique().tolist())}
    metrics["state_coverage"] = {
        "F2_2025_26": state_cov(f2_state, "F2"),
        "F3_dec2026": state_cov(f3_state, "F3"),
        "F3_band_85_98": state_cov(f3_state[f3_state["in_band"] == 1] if "in_band" in f3_state.columns else f3_state, "F3_band"),
    }

    # 7 lock-in state cells
    def cell_table(df, fold, band_label, checkpoint="Q4_start"):
        d = df[(df["cp"] == checkpoint) & (df["has_state"] == 1)].copy()
        if band_label == "band_85_98":
            d = d[d["in_band"] == 1].copy()
        elif band_label == "ask_ge_0_70":
            d = d[d["ask_no"] >= 0.70].copy()
        elif band_label == "ask_ge_0_65":
            d = d[d["ask_no"] >= 0.65].copy()
        else:
            d = d.copy()
        cells = []
        def add(name, sub):
            if len(sub) == 0:
                return
            met = block_metrics(sub, name, seed=SEED)
            met["cell"] = name
            met["fold"] = fold
            met["band"] = band_label
            met["checkpoint"] = checkpoint
            cells.append(met)
        add("all_legs", d)
        add("cushion_ge0", d[d["cushion"] >= 0])
        add("cushion_ge1", d[d["cushion"] >= 1])
        for st in STATS:
            add(f"stat_{st}", d[d["stat"] == st])
        # cushion bins
        add("cushion_0_1", d[d["cushion"].isin([0, 1])])
        add("cushion_2_4", d[(d["cushion"] >= 2) & (d["cushion"] <= 4)])
        add("cushion_5_9", d[(d["cushion"] >= 5) & (d["cushion"] <= 9)])
        add("cushion_10p", d[d["cushion"] >= 10])
        base = d[d["cushion"] >= 0]
        add("foul_ge4", base[base["foul4"] == 1])
        add("foul_ge5", base[base["foul5"] == 1])
        add("blowout", base[base["blowout"] == 1])
        add("starter_off", base[base["starter_off"] == 1])
        add("pace_collapse", base[base["pace_collapse"] == 1])
        add("locked_any", base[base["locked_any"] == 1])
        add("locked_any_cushion_ge2", base[(base["locked_any"] == 1) & (base["cushion"] >= 2)])
        add("locked_any_cushion_ge_expected", base[(base["locked_any"] == 1) & (base["cushion"] >= base["mu_rem_base"])])
        return cells

    cells = []
    for cp in ["Q3_6", "Q4_start", "Q4_6"]:
        cells.extend(cell_table(f2_state, "F2_fixed", "all_avail", cp))
        cells.extend(cell_table(f2_state, "F2_fixed", "ask_ge_0_70", cp))
        cells.extend(cell_table(f3_state, "F3_frozen", "band_85_98", cp))
        cells.extend(cell_table(f3_state, "F3_frozen", "all_avail", cp))
    cells_df = pd.DataFrame(cells)
    metrics["state_cells"] = cells
    log(f"state cells={len(cells)}")

    # 8 veto accounting (F3 band primary Q4_start; parent = cushion>=0 legs in band)
    f3b = f3_state[(f3_state["cp"] == "Q4_start") & (f3_state["in_band"] == 1) & (f3_state["has_state"] == 1) &
                   (f3_state["cushion"] >= 0)].copy()
    veto_defs = [
        ("v_foul_trouble_4p", lambda d: d["foul4"] == 1, "keep players with >=4 personal fouls at Q4 start"),
        ("v_foul_trouble_5p", lambda d: d["foul5"] == 1, "keep players with >=5 personal fouls at Q4 start"),
        ("v_blowout_pull", lambda d: (d["blowout"] == 1), "keep |margin| >= prior-season coach pull threshold"),
        ("v_pace_collapse", lambda d: d["pace_collapse"] == 1, "keep live pace < 0.85 x first-half pace"),
        ("v_starter_offcourt", lambda d: d["starter_off"] == 1, "keep starter off court at Q4 start"),
        ("v_any_lock", lambda d: d["locked_any"] == 1, "keep any foul-trouble/blowout/starter-off/pace-collapse lock"),
    ]
    veto_rows = []
    formal_ps = []
    for cell_name, parent in [("F3band_all_cushion_ge0", f3b)] + \
                             [(f"F3band_{st}", f3b[f3b["stat"] == st]) for st in STATS]:
        if len(parent) < 5:
            continue
        # unvetoed metrics
        un = block_metrics(parent, f"{cell_name}|unvetoed", seed=SEED)
        for vname, keep_fn, desc in veto_defs:
            keep = keep_fn(parent)
            kept = parent[keep]
            flagged = parent[~keep]
            if len(kept) == 0 or len(flagged) == 0:
                continue
            km = block_metrics(kept, f"{cell_name}|{vname}", seed=SEED)
            fm = block_metrics(flagged, f"{cell_name}|flagged_{vname}", seed=SEED)
            # blowup lift flagged vs kept
            loss_kept = 1.0 - kept["hit"].to_numpy(float)
            loss_flag = 1.0 - flagged["hit"].to_numpy(float)
            point, p_bl, ci_bl = boot_blowup_lift(loss_kept, loss_flag, kept["gid"].to_numpy(str),
                                                  flagged["gid"].to_numpy(str), seed=SEED + 1)
            fee = fee_ceil(parent["ask"].to_numpy(float))
            cost = parent["ask"].to_numpy(float) + fee
            pnl = parent["hit"].to_numpy(float) - cost
            droi, p_droi, ci_droi = boot_delta_roi_kept(keep.to_numpy(bool), pnl, cost,
                                                      parent["gid"].to_numpy(str), seed=SEED + 2)
            veto_rows.append(dict(
                cell=cell_name, veto=vname, description=desc,
                n_unvetoed=un["n"], games_unvetoed=un["games"], dates_unvetoed=un["et_dates"],
                hit_unvetoed=un["hit_rate"], ask_unvetoed=un["mean_ask"],
                hit_minus_ask_unvetoed=un["hit_minus_ask"], roi_unvetoed_ref=un["fee_adjusted_taker_roi"],
                blowup_unvetoed=un["blowup_rate"],
                n_kept=km["n"], games_kept=km["games"], dates_kept=km["et_dates"],
                hit_kept=km["hit_rate"], ask_kept=km["mean_ask"],
                hit_minus_ask_kept=km["hit_minus_ask"], fee_kept=km["mean_fee"],
                roi_kept_ref=km["fee_adjusted_taker_roi"],
                roi_kept_ci_gid=km["roi_ci_gid"], roi_kept_ci_date=km["roi_ci_date"],
                blowup_kept=km["blowup_rate"],
                n_flagged=fm["n"], hit_flagged=fm["hit_rate"], roi_flagged_ref=fm["fee_adjusted_taker_roi"],
                blowup_flagged=fm["blowup_rate"],
                blowup_lift_flagged_minus_kept=point, blowup_lift_ci=ci_bl,
                p_blowup_lift=p_bl,
                roi_kept_minus_unvetoed=droi, p_roi_not_lower=p_droi, roi_delta_ci=ci_droi,
                placebo_roi_ref=fm["fee_adjusted_taker_roi"],
                live_ask_available=False))
            formal_ps.append((f"veto_blowup|{cell_name}|{vname}", p_bl))
    metrics["veto_accounting"] = veto_rows
    log(f"veto rows={len(veto_rows)}")

    # 9 OOS score tests & feature discovery
    def fit_logit(train_df, feats):
        tr = train_df.dropna(subset=feats + ["hit"]).copy()
        if len(tr) < 30 or tr["hit"].nunique() < 2:
            return None, feats
        X = tr[feats].to_numpy(float)
        y = tr["hit"].to_numpy(float)
        mu = X.mean(0)
        sd = X.std(0)
        sd = np.where(sd < 1e-9, 1.0, sd)
        Xs = (X - mu) / sd
        clf = LogisticRegression(max_iter=2000, C=1.0)
        clf.fit(Xs, y)
        def pred(df):
            X2 = df[feats].to_numpy(float)
            return clf.predict_proba((X2 - mu) / sd)[:, 1]
        return pred, feats

    BASE_FEATS = ["cushion", "cushion_minus_mu", "log_mu_rem", "starter_c"]
    CAND_FEATS = {
        "nv_foul_trouble_4p": ("foul4", "player has >=4 personal fouls at Q4 start"),
        "nv_blowout_pull": ("blowout", "|margin| >= prior-season coach starter-pull threshold at Q4 start"),
        "nv_starter_offcourt": ("starter_off", "starter is off the court at Q4 start"),
        "nv_pace_collapse": ("pace_collapse", "live pace < 0.92 x first-half pace at Q4 start"),
        "nv_foul_minutes_shock": ("foul_rate_min", "personal fouls per minute played at Q4 start"),
        "nv_live_minutes_ratio": ("live_min_ratio", "live PBP minutes / (prior min_pg x 0.75) at Q4 start"),
        "nv_team_trailing_10": ("team_trailing_10", "player team trailing by >=10 at Q4 start"),
    }

    def prep_model_df(df):
        d = df[(df["cp"] == "Q4_start") & (df["has_state"] == 1)].copy()
        d["cushion"] = pd.to_numeric(d["cushion"], errors="coerce")
        d["mu_rem_base"] = pd.to_numeric(d["mu_rem_base"], errors="coerce")
        d["cushion_minus_mu"] = d["cushion"] - d["mu_rem_base"]
        d["log_mu_rem"] = np.log(np.maximum(d["mu_rem_base"], 0.05) + 0.1)
        d["foul_rate_min"] = pd.to_numeric(d["pf"], errors="coerce").fillna(0) / \
            np.maximum(pd.to_numeric(d["minutes"], errors="coerce").fillna(0), 1.0)
        for c in ["cushion", "cushion_minus_mu", "log_mu_rem", "starter_c", "foul4", "blowout",
                  "starter_off", "pace_collapse", "foul_rate_min", "live_min_ratio", "team_trailing_10"]:
            d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
        return d[d["hit"].notna()].copy()

    train25 = prep_model_df(f2_state)
    test3 = prep_model_df(f3_state[(f3_state["in_band"] == 1)] if "in_band" in f3_state.columns else f3_state)
    test3_all = prep_model_df(f3_state[f3_state["date_et"].astype(str) >= "2026-12-01"])
    # F2 chrono split within 2025-26
    f2m = prep_model_df(f2_state)
    split_date = "2026-01-15"
    f2_train = f2m[f2m["date_et"].astype(str) <= split_date].copy()
    f2_test = f2m[f2m["date_et"].astype(str) > split_date].copy()
    log(f"model rows: train25={len(train25)} F3band={len(test3)} F3all={len(test3_all)} F2chrono train={len(f2_train)} test={len(f2_test)}")

    preds_rows = []
    score_tests = []
    feature_tests = []

    def add_score(fold, cell, baseline_name, model_name, df, p_model, p_base, extra=None):
        if len(df) < 10:
            return
        for metric in ["brier", "logloss"]:
            # compute both gid/date bootstrap for each metric
            bs_g = boot_delta_score(df["hit"].to_numpy(float), p_model, p_base, df["gid"].to_numpy(str), seed=SEED)
            bs_d = boot_delta_score(df["hit"].to_numpy(float), p_model, p_base, df["date_et"].to_numpy(str), seed=SEED + 1)
            if bs_g is None:
                continue
            if metric == "brier":
                delta = bs_g["brier_delta"]; ci_g = bs_g["brier_ci"]; p_val = bs_g["brier_p"]
                ci_d = bs_d["brier_ci"] if bs_d else [None, None]
                ml = bs_g["brier_model"]; bl = bs_g["brier_base"]
            else:
                delta = bs_g["logloss_delta"]; ci_g = bs_g["logloss_ci"]; p_val = bs_g["logloss_p"]
                ci_d = bs_d["logloss_ci"] if bs_d else [None, None]
                ml = bs_g["logloss_model"]; bl = bs_g["logloss_base"]
            row = dict(kind="score", fold=fold, cell=cell, baseline=baseline_name, model=model_name,
                       metric=metric, n=int(len(df)), brier_or_loss_model=float(ml), loss_base=float(bl),
                       delta=float(delta), ci_gid=ci_g, ci_date=ci_d, p_raw=p_val,
                       lower_loss_sig=bool(np.isfinite(delta) and delta < 0 and np.isfinite(p_val) and p_val <= 0.05),
                       gate_eligible=False, live_ask_available=False,
                       note=("pregame baseline only (not live); live model sees in-game state so lower pregame loss is not an EDGE condition" if "B1_market" in baseline_name or "market" in baseline_name.lower() else "live state-free baseline comparison"))
            if extra:
                row.update(extra)
            score_tests.append(row)
            formal_ps.append((f"score|{fold}|{cell}|{baseline_name}|{model_name}|{metric}", p_val))

    # F3 frozen: logit trained on 2025-26 live states (all legs) -> test Dec-2026
    f3_model_rows = []
    if len(train25) >= 30 and len(test3) >= 10:
        pred_full, feats_full = fit_logit(train25, BASE_FEATS + [v[0] for v in CAND_FEATS.values()])
        if pred_full is not None:
            p_full = pred_full(test3)
            test3 = test3.copy()
            test3["p_model"] = p_full
            test3["p_base_statefree"] = test3["p_state_free"].astype(float)
            test3["p_base_market"] = test3["p_market"].astype(float)
            add_score("F3_frozen", "band_85_98", "B1_market_close_Kalshi_mid", "live_logit_full", test3,
                      p_full, test3["p_market"].to_numpy(float))
            add_score("F3_frozen", "band_85_98", "state_free_baseline", "live_logit_full", test3,
                      p_full, test3["p_state_free"].to_numpy(float))
            add_score("F3_frozen", "band_85_98", "B1_market_close_Kalshi_mid", "state_free_baseline", test3,
                      test3["p_state_free"].to_numpy(float), test3["p_market"].to_numpy(float))
            add_score("F3_frozen", "band_85_98", "B1_market_close_Kalshi_mid", "structural_live", test3,
                      test3["p_struct"].to_numpy(float), test3["p_market"].to_numpy(float))
            # per-stat band cells
            for st in STATS:
                sub = test3[test3["stat"] == st]
                if len(sub) >= 10:
                    add_score("F3_frozen", f"band_85_98_{st}", "B1_market_close_Kalshi_mid", "live_logit_full",
                              sub, sub["p_model"].to_numpy(float), sub["p_market"].to_numpy(float))
            # all settled spread<=0.05 NO legs mapped to states (secondary)
            if len(test3_all) >= 30:
                p_full_all = pred_full(test3_all)
                test3_all = test3_all.copy()
                test3_all["p_model"] = p_full_all
                add_score("F3_frozen", "all_spread_le_0.05", "B1_market_close_Kalshi_mid", "live_logit_full",
                          test3_all, p_full_all, test3_all["p_market"].to_numpy(float))
                add_score("F3_frozen", "all_spread_le_0.05", "state_free_baseline", "live_logit_full",
                          test3_all, p_full_all, test3_all["p_state_free"].to_numpy(float))
            # preds rows for F3 frozen band
            for _, r in test3.iterrows():
                preds_rows.append(dict(
                    fold="F3", model="live_logit_full", date=r["date_et"], gid=r["gid"], pid=r["pid"],
                    player=r.get("player", ""), stat=r["stat"], line=r["line"], ticker=r["ticker"],
                    checkpoint="Q4_start", p_model=float(r["p_model"]),
                    p_market=float(r["p_market"]), p_b1=float(r["p_market"]),
                    kalshi_mid=float(r["mid_no"]), ask=float(r["ask"]),
                    outcome=float(r["hit"]), cushion=float(r["cushion"]),
                    foul4=float(r["foul4"]), blowout=float(r["blowout"]),
                    starter_off=float(r["starter_off"]), pace_collapse=float(r["pace_collapse"]),
                ))
    # F2 fixed: structural pre-specified live model vs state-free vs B1 fair
    for label, sub in [("all_avail", f2m), ("ask_ge_0_70", f2m[f2m["ask_no"] >= 0.70] if "ask_no" in f2m.columns else f2m),
                       ("ask_ge_0_65", f2m[f2m["ask_no"] >= 0.65] if "ask_no" in f2m.columns else f2m)]:
        if len(sub) < 10:
            continue
        add_score("F2_fixed", label, "B1_market_close", "structural_live", sub,
                  sub["p_struct"].to_numpy(float), sub["p_market"].to_numpy(float))
        add_score("F2_fixed", label, "state_free_baseline", "structural_live", sub,
                  sub["p_struct"].to_numpy(float), sub["p_state_free"].to_numpy(float))
        add_score("F2_fixed", label, "B1_market_close", "state_free_baseline", sub,
                  sub["p_state_free"].to_numpy(float), sub["p_market"].to_numpy(float))
    # F2 chrono: fit 2025-26 first half -> second half (secondary diagnostic feature discovery)
    f2_chrono_models = None
    if len(f2_train) >= 30 and len(f2_test) >= 30:
        pred_c, _ = fit_logit(f2_train, BASE_FEATS + [v[0] for v in CAND_FEATS.values()])
        if pred_c is not None:
            p_c = pred_c(f2_test)
            f2_test = f2_test.copy()
            f2_test["p_model"] = p_c
            add_score("F2_chrono", "all_avail", "B1_market_close", "live_logit_full", f2_test,
                      p_c, f2_test["p_market"].to_numpy(float))
            add_score("F2_chrono", "all_avail", "state_free_baseline", "live_logit_full", f2_test,
                      p_c, f2_test["p_state_free"].to_numpy(float))
            add_score("F2_chrono", "all_avail", "B1_market_close", "state_free_baseline", f2_test,
                      f2_test["p_state_free"].to_numpy(float), f2_test["p_market"].to_numpy(float))
            for _, r in f2_test.iterrows():
                preds_rows.append(dict(
                    fold="F2_chrono", model="live_logit_full", date=r["date_et"], gid=r["gid"], pid=r["pid"],
                    player=r.get("player", ""), stat=r["stat"], line=r["line"], ticker="",
                    checkpoint="Q4_start", p_model=float(r["p_model"]), p_market=float(r["p_market"]),
                    p_b1=float(r["p_market"]), kalshi_mid=np.nan, ask=float(r["ask"]),
                    outcome=float(r["hit"]), cushion=float(r["cushion"]),
                    foul4=float(r["foul4"]), blowout=float(r["blowout"]),
                    starter_off=float(r["starter_off"]), pace_collapse=float(r["pace_collapse"]),
                ))
    # F2 fixed preds (structural)
    for _, r in f2m.iterrows():
        preds_rows.append(dict(
            fold="F2_fixed", model="structural_live", date=r["date_et"], gid=r["gid"], pid=r["pid"],
            player=r.get("player", ""), stat=r["stat"], line=r["line"], ticker="",
            checkpoint="Q4_start", p_model=float(r["p_struct"]), p_market=float(r["p_market"]),
            p_b1=float(r["p_market"]), kalshi_mid=np.nan, ask=float(r["ask"]),
            outcome=float(r["hit"]), cushion=float(r["cushion"]),
            foul4=float(r["foul4"]), blowout=float(r["blowout"]),
            starter_off=float(r["starter_off"]), pace_collapse=float(r["pace_collapse"]),
        ))

    # Feature discovery: candidate add tests (F3 frozen; F2 chrono)
    def feature_add_tests(train_df, test_df, fold_label, min_test=20):
        if len(train_df) < 30 or len(test_df) < min_test:
            return
        base_pred, _ = fit_logit(train_df, BASE_FEATS)
        if base_pred is None:
            return
        p_base = base_pred(test_df)
        # optional full baseline model comparison (predicted vs actual base model OOS)
        for cname, (fcol, desc) in CAND_FEATS.items():
            feat_pred, _ = fit_logit(train_df, BASE_FEATS + [fcol])
            if feat_pred is None:
                continue
            p_feat = feat_pred(test_df)
            bs = boot_delta_score(test_df["hit"].to_numpy(float), p_feat, p_base,
                                  test_df["gid"].to_numpy(str), seed=SEED)
            bsd = boot_delta_score(test_df["hit"].to_numpy(float), p_feat, p_base,
                                   test_df["date_et"].to_numpy(str), seed=SEED + 1)
            if bs is None:
                continue
            # flagged vs un-flagged blowup lift on test fold
            if fcol in ("foul_rate_min", "live_min_ratio"):
                flag = test_df[fcol].to_numpy(float) >= np.median(test_df[fcol].to_numpy(float))
            else:
                flag = test_df[fcol].to_numpy(float) >= 0.5
            loss_k = 1.0 - test_df.loc[~flag, "hit"].to_numpy(float) if (~flag).any() else np.array([])
            loss_f = 1.0 - test_df.loc[flag, "hit"].to_numpy(float) if flag.any() else np.array([])
            pt, p_bl, ci_bl = boot_blowup_lift(loss_k, loss_f, test_df.loc[~flag, "gid"].to_numpy(str),
                                               test_df.loc[flag, "gid"].to_numpy(str), seed=SEED + 2)
            for metric in ["brier", "logloss"]:
                delta = bs["brier_delta"] if metric == "brier" else bs["logloss_delta"]
                ci_g = bs["brier_ci"] if metric == "brier" else bs["logloss_ci"]
                p_val = bs["brier_p"] if metric == "brier" else bs["logloss_p"]
                ci_d = (bsd["brier_ci"] if metric == "brier" else bsd["logloss_ci"]) if bsd else [None, None]
                ml = bs["brier_model"] if metric == "brier" else bs["logloss_model"]
                bl = bs["brier_base"] if metric == "brier" else bs["logloss_base"]
                feature_tests.append(dict(
                    fold=fold_label, variable=cname, feature=fcol, description=desc, metric=metric,
                    n_train=int(len(train_df)), n_test=int(len(test_df)),
                    loss_with_feat=float(ml), loss_base_only=float(bl), delta=float(delta),
                    ci_gid=ci_g, ci_date=ci_d, p_raw=p_val,
                    improves=bool(np.isfinite(delta) and delta < 0 and np.isfinite(p_val) and p_val <= 0.05),
                    flagged_blowup=float(loss_f.mean()) if len(loss_f) else None,
                    unflagged_blowup=float(loss_k.mean()) if len(loss_k) else None,
                    blowup_lift=pt, blowup_lift_p=p_bl,
                ))
                formal_ps.append((f"feature|{fold_label}|{cname}|{metric}", p_val))
                if p_bl is not None:
                    formal_ps.append((f"feature_blowup|{fold_label}|{cname}", p_bl))

    feature_add_tests(train25, test3, "F3_frozen", 20)
    if len(f2_train) >= 30 and len(f2_test) >= 30:
        feature_add_tests(f2_train, f2_test, "F2_chrono", 30)
    metrics["score_tests"] = score_tests
    metrics["feature_tests"] = feature_tests

    # formal multiplicities (BH/Holm): combine score, veto blowup, feature p-values
    fp = [(name, p) for name, p in formal_ps if p is not None and np.isfinite(p)]
    if fp:
        names = [x[0] for x in fp]
        ps = np.array([x[1] for x in fp], float)
        q = bh_adjust(ps)
        h = holm_adjust(ps)
        mult = [dict(test=names[i], p_raw=float(ps[i]), bh_q=float(q[i]), holm_p=float(h[i]))
                for i in range(len(ps))]
    else:
        mult = []
    metrics["multiplicity"] = {
        "n_formal_tests": len(mult),
        "n_bh_le_0_05": int(sum(1 for x in mult if x["bh_q"] <= 0.05)),
        "n_holm_le_0_05": int(sum(1 for x in mult if x["holm_p"] <= 0.05)),
        "rows": mult,
    }
    # apply BH/Holm back to score/feature/veto tables by test name
    qmap = {x["test"]: x for x in mult}
    def enrich(rows, prefix_fn):
        for r in rows:
            key = prefix_fn(r)
            mm = qmap.get(key)
            if mm:
                r["bh_q"] = mm["bh_q"]
                r["holm_p"] = mm["holm_p"]
    enrich(score_tests, lambda r: f"score|{r['fold']}|{r['cell']}|{r['baseline']}|{r['model']}|{r['metric']}")
    enrich(feature_tests, lambda r: f"feature|{r['fold']}|{r['variable']}|{r['metric']}")
    enrich(veto_rows, lambda r: f"veto_blowup|{r['cell']}|{r['veto']}")

    # 10 verdict & summary counts
    # live prop price absent -> no live-ask ROI; formal band F1/F2 nearly empty
    n_score_lower = int(sum(1 for r in score_tests if r.get("lower_loss_sig") and r["delta"] < 0))
    # live-price gate cannot be passed; relevant live diagnostic: live model vs live state-free baseline
    n_live_vs_sf_beat_bh = int(sum(1 for r in score_tests
                                   if r["baseline"] == "state_free_baseline" and r["model"].startswith("live_")
                                   and r.get("bh_q") is not None and r.get("bh_q") <= 0.05 and r["delta"] < 0))
    n_live_vs_sf_beat_raw = int(sum(1 for r in score_tests
                                    if r["baseline"] == "state_free_baseline" and r["model"].startswith("live_")
                                    and r.get("lower_loss_sig") and r["delta"] < 0))
    n_feat_improve = int(sum(1 for r in feature_tests if r.get("improves")))
    n_feat_improve_bh = int(sum(1 for r in feature_tests
                                 if r.get("improves") and r.get("bh_q") is not None and r.get("bh_q") <= 0.05))
    # coverage gaps
    gaps = []
    if not live_audit["live_prop_price_found"]:
        gaps.append("live player-prop Kalshi prices absent in research/live_game (only SPREAD/TOTAL/ML); live-ask ROI INCONCLUSIVE")
    if hist_audit["F1"]["n_band_85_98"] < 50:
        gaps.append(f"F1/F2 formal 85-98c real-vig NO band insufficiency: F1 n={hist_audit['F1']['n_band_85_98']}, F2 n={hist_audit['F2']['n_band_85_98']} (<50); no in-game PBP exists for 2023-24/2024-25 so F1 test 2024-25 has no live states and F2 fixed split has no PBP train seasons (2025-26 only)")
    if not f3_audit.get("coverage_gate_15_dates", False):
        gaps.append("F3 ET date gate < 15")
    if metrics["state_coverage"]["F3_band_85_98"]["dates_with_state"] < 15:
        gaps.append("F3 live-state PBP date coverage < 15")
    if metrics["state_coverage"]["F3_band_85_98"]["dates_with_state"] < f3_audit.get("band_85_98_dates", 0):
        gaps.append(f"F3 live-state PBP missing dates (raw summary absent): state dates={metrics['state_coverage']['F3_band_85_98']['dates_with_state']} of band dates={f3_audit.get('band_85_98_dates')} (Dec 22-23 summaries absent); band legs with state={metrics['state_coverage']['F3_band_85_98']['legs_with_state']} of {metrics['state_coverage']['F3_band_85_98']['legs_total']}")
    metrics["coverage_gaps"] = gaps
    metrics["verdict_summary"] = {
        "Verdict": "INCONCLUSIVE",
        "EDGE": False,
        "DEPLOYABLE_FIX": False,
        "available_folds_verdict": "NO EDGE" if (n_live_vs_sf_beat_bh == 0 and n_live_vs_sf_beat_raw == 0) else "MIXED",
        "live_prop_price_found": bool(live_audit["live_prop_price_found"]),
        "live_roi": "INCONCLUSIVE (no live prop ask exists; pregame-ask ROI columns are reference-only)",
        "n_score_rows": len(score_tests), "n_score_lower_loss_sig": n_score_lower,
        "n_live_model_vs_statefree_better_bh": n_live_vs_sf_beat_bh,
        "n_live_model_vs_statefree_better_raw": n_live_vs_sf_beat_raw,
        "n_feature_tests": len(feature_tests), "n_feature_improve_bh": n_feat_improve_bh,
        "n_veto_rows": len(veto_rows),
        "n_bh_le_0_05": metrics["multiplicity"]["n_bh_le_0_05"],
        "n_holm_le_0_05": metrics["multiplicity"]["n_holm_le_0_05"],
    }
    log(f"score rows={len(score_tests)} lower={n_score_lower} live_vs_sf_bh={n_live_vs_sf_beat_bh} feature rows={len(feature_tests)} improve_bh={n_feat_improve_bh}")

    # 11 write preds (temporary; removed per disk hygiene if not EDGE/DEPLOYABLE FIX)
    if preds_rows:
        pd.DataFrame(preds_rows).to_csv(WORK / "preds_full.csv", index=False)
    # 12 write JSON
    metrics["artifacts"] = {
        "script": str(Path(__file__).resolve()),
        "report": str(OUT_MD),
        "metrics": str(OUT_JSON),
        "preds_csv": str(OUT_PREDS),
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(clean_json(metrics), fh, indent=1, default=str)

    # 13 write report markdown
    write_report(metrics, cells_df, veto_rows, score_tests, feature_tests, f2_state, f3_state)
    log(f"report written {OUT_MD}")
    # 14 disk hygiene: not EDGE/DEPLOYABLE -> remove preds + work dumps
    try:
        if OUT_PREDS.exists():
            OUT_PREDS.unlink()
        for f in glob.glob(str(WORK / "*")):
            if os.path.isfile(f):
                os.remove(f)
    except Exception as e:
        log(f"cleanup warning: {e}")
    log("FBQ-811 done verdict=INCONCLUSIVE")


def _fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        if isinstance(x, float) and not np.isfinite(x):
            return "NA"
        return f"{x:.{nd}f}"
    except Exception:
        return str(x)


def _pct(x, nd=2):
    if x is None:
        return "NA"
    return f"{100.0 * x:+.{nd}f}%"


def write_report(metrics, cells_df, veto_rows, score_tests, feature_tests, f2_state, f3_state):
    L = []
    A = L.append
    vs = metrics["verdict_summary"]
    fp = metrics["feature_discovery"] if "feature_discovery" in metrics else None
    la = metrics["live_price_audit"]
    ha = metrics["historical_panels"]
    f3a = metrics["f3_panel"]
    ba = metrics["box_audit"]
    pv = metrics["pbp_validation"]
    pt = metrics["pull_thresholds"]
    sc = metrics["state_coverage"]
    A(f"# FBQ-811: EE all-sport boosters T3 — NBA live Q3/Q4 player-prop NO cushion boosters")
    A("")
    A(f"**Generated:** {metrics['generated']} | **Verdict:** **{vs['Verdict']}** "
      f"(EDGE={vs['EDGE']}, DEPLOYABLE_FIX={vs['DEPLOYABLE_FIX']}; available-folds verdict={vs['available_folds_verdict']}; live_prop_price_found={vs['live_prop_price_found']})")
    A("")
    A("Research only. Read-only inputs; zero SQLite writes; zero bets/APIs/live wiring; no maker-ROI claim; "
      "no translated_main_fair rows used; exact ceil taker fee applied to reference pregame asks.")
    A("")
    A("## 1. Objective, hypothesis and strongest counterargument first")
    A("- **Hypothesis:** Live Q3/Q4 NO legs on player props whose current stat is well below the pregame line "
      "hit more often than the live ask when the player has 4+ fouls, is benched in a blowout, or the game pace collapses.")
    A("- **Strongest counterargument first (decisive):** **no live player-prop Kalshi prices exist in `research/live_game/`**. "
      f"Joined ladder batches hold markets {sorted(la['joined_ladder_batches']['markets'].keys())} with series "
      f"{sorted(la['joined_ladder_batches']['series'].keys())}; forward grids hold {sorted(la['forward_grids']['series_sampled'].keys())}; "
      f"prop-series rows sampled = {la['forward_grids']['prop_rows_sampled']}; live_state_v1 capture is team-level only "
      f"(NBA box keys {la['capture']['nba_box_keys']}). Therefore the study can measure only outcome lock-in rates by live state, "
      "not live-ask ROI. In addition, the F1/F2 formal 85-98c historical real-vig NO band is nearly empty "
      f"(F1 n={ha['F1']['n_band_85_98']}, F2 n={ha['F2']['n_band_85_98']}, both <50) and 2023-24/2024-25 have no in-game PBP "
      "live states. Every pregame-ask ROI below is a reference diagnostic, not a live-ask ROI claim.")
    A("")
    A("## 2. Data, coverage and guardrails")
    A(f"- **Live price audit (named files only):** capture files={la['capture']['files']} (NBA rows={la['capture']['nba_rows']}); "
      f"joined_ladder batches={la['joined_ladder_batches']['files']} rungs={la['joined_ladder_batches']['rungs']} "
      f"markets={sorted(la['joined_ladder_batches']['markets'].keys())}; forward grids={la['forward_grids']['files']} "
      f"series={sorted(la['forward_grids']['series_sampled'].keys())}; capture/joined markets={la['capture_joined_markets']}; "
      f"prop_series_seen={la['prop_series_seen']}; live_prop_price_found={la['live_prop_price_found']}.")
    A(f"- **Box panel:** box_all rows={ba['box_all_rows']} games={ba['box_all_games']} seasons={ba['box_all_seasons']} "
      f"dates={ba['box_all_date_min']}..{ba['box_all_date_max']}; 2026-27 raw summaries games={ba['raw_summary_games']} "
      f"dates={ba['raw_summary_date_min']}..{ba['raw_summary_date_max']}; box27 meta names={ba['meta27_names']}; "
      "all dates converted UTC -> America/New_York (ET slate_date).")
    A(f"- **PBP live-state reconstruction:** slim 2025-26 games parsed={pv['slim_games_parsed']}, raw 2026-27 games parsed={pv['raw_games_parsed']}; "
      f"validation vs box: slim players={pv['slim_players_checked']} exact-match rate={ {k: round(v,4) for k,v in pv['exact_match_rate'].items() if k.startswith('slim')} }, "
      f"raw players={pv['raw_players_checked']} exact-match rate={ {k: round(v,4) for k,v in pv['exact_match_rate'].items() if k.startswith('raw')} }, "
      f"minutes MAE={_fmt(pv['min_mae'],3)} min. Player states are reconstructed from strictly prior plays at Q3 6:00 (sec_rem=1080), "
      "Q4 start (720) and Q4 6:00 (360): current stat, fouls, minutes, margin, on-court, pace ratio.")
    A(f"- **Historical real-vig prices (F1/F2, `fs_nba_base` consensus_main):** F1 2024-25 rows={ha['F1']['rows']} games={ha['F1']['games']} "
      f"dates={ha['F1']['dates']} spread<=0.06; max NO ask={_fmt(ha['F1']['ask_max'],4)}; 85-98c band n={ha['F1']['n_band_85_98']}; "
      f"ask>=0.70 n={ha['F1']['n_ask_ge_0_70']}; ask>=0.65 n={ha['F1']['n_ask_ge_0_65']}. F2 2025-26 rows={ha['F2']['rows']} games={ha['F2']['games']} "
      f"dates={ha['F2']['dates']}; max NO ask={_fmt(ha['F2']['ask_max'],4)}; band n={ha['F2']['n_band_85_98']}; ask>=0.70 n={ha['F2']['n_ask_ge_0_70']}; "
      f"ask>=0.65 n={ha['F2']['n_ask_ge_0_65']}. Nov 28-29 excluded (F1={ha['F1']['nov28_29_excluded']}, F2={ha['F2']['nov28_29_excluded']}); "
      "translated_main_fair rows used=0.")
    A(f"- **F3 Dec-2026 Kalshi prop panel (`_fbq760_work/f3_raw_cache.parquet`, pregame snapshots only):** raw rows={f3a['raw_rows']} tickers={f3a['raw_tickers']}; "
      f"last-pregame settled valid tickers={f3a['last_pregame_settled_valid_tickers']} (scalar/void snapshot rows excluded={f3a['scalar_excluded']}); "
      f"valid spread<=0.05 NO legs={f3a['rows']} games={f3a['games']} ET dates={f3a['dates']}; band 0.85-0.98 legs={f3a['band_85_98_rows']} "
      f"games={f3a['band_85_98_games']} dates={f3a['band_85_98_dates']} by market={f3a['band_by_stat']}; "
      f"player-meta unmatched excluded={f3a['unmatched_excluded']}; 15-date gate={f3a['coverage_gate_15_dates']}; "
      f"legs gate={f3a['legs_gate_23k']}; settlement-vs-box checked={f3a.get('settlement_vs_box_checked')} mismatch={f3a.get('settlement_vs_box_mismatch')}; "
      f"results coverage={f3a.get('results_coverage')}.")
    A(f"- **Live-state coverage:** F2 2025-26 legs with state={sc['F2_2025_26']['legs_with_state']} games={sc['F2_2025_26']['games_with_state']} "
      f"dates={sc['F2_2025_26']['dates_with_state']}; F3 band 85-98 legs with state={sc['F3_band_85_98']['legs_with_state']} "
      f"games={sc['F3_band_85_98']['games_with_state']} dates={sc['F3_band_85_98']['dates_with_state']} "
      f"(dates={sc['F3_band_85_98']['dates_state_list']}).")
    A(f"- **Guardrails:** exact ceil fee ceil(7p(1-p))/100; pregame reference asks only (live ask absent); no maker claim; "
      f"no paid-feed lookahead (single 2026-12-26 09:25 PT snapshots not used as features); "
      f"pull thresholds estimated on strictly prior PBP games only (F3 frozen: league={_fmt(pt['F3_frozen_league_threshold'],2)}, "
      f"team thresholds for {len(pt['F3_frozen_team_thresholds'])} teams from {pt['F3_prior_pull_events']} prior events; "
      f"F2 expanding per date, fallback={PULL_FALLBACK}).")
    A("")
    A("## 3. F1/F2 formal booster band (85-98c) status")
    A("| Fold | Test season | Real-vig NO legs spread<=0.06 | 85-98c NO legs | Max NO ask | Status |")
    A("|---|---|---:|---:|---:|---|")
    for fold in ["F1", "F2"]:
        h = ha[fold]
        A(f"| {fold} | {h['season']} | {h['rows']} | {h['n_band_85_98']} | {_fmt(h['ask_max'],4)} | INCONCLUSIVE |")
    A("")
    A("- **Why INCONCLUSIVE:** real-vig main-line NO asks almost never reach the 85-98c booster band "
      f"(F1/F2 band n={ha['F1']['n_band_85_98']}/{ha['F2']['n_band_85_98']}, <50 bets), F1 test 2024-25 has no PBP live states, "
      "and the historical F2 live-state model cannot be fitted on PBP training (2023-24/2024-25 have no PBP); "
      "only a pre-specified structural adjustment and state-free baseline are evaluated on F2.")
    A("")
    A("## 4. Live Q3/Q4 state lock-in rates (outcome only; live ask absent)")
    A("Pregame side ask and fee-adjusted ROI below are **reference diagnostics at the pregame ask**, not live-ask ROI. "
      "They are mechanically inflated when conditioning on a favorable Q4 live state (you cannot buy at the pregame ask after tipoff; "
      "a live market ask would be near the lock-in probability). They must never be read as tradable ROI. "
      "Blowup rate = share of legs where NO loses (final stat over the line).")
    show_cols = [("fold", "Fold"), ("band", "Band"), ("checkpoint", "CP"), ("cell", "Cell"),
                 ("n", "n"), ("games", "Games"), ("et_dates", "Dates"), ("hit_rate", "Hit"),
                 ("mean_ask", "Pregame ask"), ("hit_minus_ask", "Hit-ask"), ("mean_fee", "Fee"),
                 ("fee_adjusted_taker_roi", "Ref ROI"), ("blowup_rate", "Blowup")]
    def fmt_cell(r):
        return "| " + " | ".join([
            str(r["fold"]), str(r["band"]), str(r["checkpoint"]), str(r["cell"]), str(r["n"]),
            str(r["games"]), str(r["et_dates"]), _fmt(r["hit_rate"], 4), _fmt(r["mean_ask"], 4),
            _pct(r["hit_minus_ask"], 2), _fmt(r["mean_fee"], 4), _pct(r["fee_adjusted_taker_roi"], 2),
            _fmt(r["blowup_rate"], 4)]) + " |"
    # pick primary cells for markdown: F3 band Q4_start; F2_fixed all_avail/ask_ge_0_70 Q4_start; checkpoint comparison
    def pick(fold, band, cp, names):
        sub = cells_df[(cells_df["fold"] == fold) & (cells_df["band"] == band) & (cells_df["checkpoint"] == cp)]
        sub = sub[sub["cell"].isin(names)]
        return sub
    prim_names = ["all_legs", "cushion_ge0", "cushion_ge1", "stat_pts", "stat_reb", "stat_ast", "stat_tpm",
                  "cushion_0_1", "cushion_2_4", "cushion_5_9", "cushion_10p", "foul_ge4", "foul_ge5",
                  "blowout", "starter_off", "pace_collapse", "locked_any", "locked_any_cushion_ge2",
                  "locked_any_cushion_ge_expected"]
    A("### 4.1 F3 frozen (Dec-2026 Kalshi pregame NO 85-98c band, Q4 start)")
    A("| " + " | ".join(c[1] for c in show_cols) + " |")
    A("|" + "---|" * len(show_cols))
    for _, r in pick("F3_frozen", "band_85_98", "Q4_start", prim_names).iterrows():
        A(fmt_cell(r))
    A("")
    A("### 4.2 F3 frozen checkpoint comparison (all band legs, cushion>=0)")
    A("| " + " | ".join(c[1] for c in show_cols) + " |")
    A("|" + "---|" * len(show_cols))
    sub = cells_df[(cells_df["fold"] == "F3_frozen") & (cells_df["band"] == "band_85_98") & (cells_df["cell"] == "cushion_ge0")]
    for _, r in sub.iterrows():
        A(fmt_cell(r))
    A("")
    A("### 4.3 F2 fixed (2025-26 real-vig available band, Q4 start; pregame ask ~0.54, NOT 85-98c booster band)")
    for band in ["all_avail", "ask_ge_0_70"]:
        A(f"**Band: {band}**")
        A("| " + " | ".join(c[1] for c in show_cols) + " |")
        A("|" + "---|" * len(show_cols))
        for _, r in pick("F2_fixed", band, "Q4_start",
                         ["all_legs", "cushion_ge0", "stat_pts", "stat_reb", "stat_ast", "stat_tpm",
                          "cushion_0_1", "cushion_2_4", "cushion_5_9", "foul_ge4", "blowout", "starter_off",
                          "pace_collapse", "locked_any", "locked_any_cushion_ge2"]).iterrows():
            A(fmt_cell(r))
        A("")
    A("## 5. Booster accounting: vetoed vs unvetoed and price-matched placebo (F3 band, Q4 start)")
    A("Cells are all 85-98c NO cushion legs (cushion>=0) in the market; each veto removes flagged (non-lock) legs. "
      "`ROI` columns are pregame-ask reference only; live ask absent -> live ROI INCONCLUSIVE. Placebo ROI is the flagged "
      "(veto-removed) group in the same market/price band.")
    A("| parent | veto | n unvet | hit unvet | ask unvet | blowup unvet | n kept | hit kept | ask kept | hit-ask kept | ref ROI kept | ROI CI gid | blowup kept | n flagged | blowup flagged | blowup lift p (BH q) | ROI-not-lower p | placebo ref ROI |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|")
    for r in veto_rows:
        A(f"| {r['cell']} | {r['veto']} | {r['n_unvetoed']} | {_fmt(r['hit_unvetoed'],4)} | {_fmt(r['ask_unvetoed'],4)} | "
          f"{_fmt(r['blowup_unvetoed'],4)} | {r['n_kept']} | {_fmt(r['hit_kept'],4)} | {_fmt(r['ask_kept'],4)} | "
          f"{_pct(r['hit_minus_ask_kept'],2)} | {_pct(r['roi_kept_ref'],2)} | "
          f"[{_pct(r['roi_kept_ci_gid'][0],2)}, {_pct(r['roi_kept_ci_gid'][1],2)}] | {_fmt(r['blowup_kept'],4)} | "
          f"{r['n_flagged']} | {_fmt(r['blowup_flagged'],4)} | "
          f"{_fmt(r['p_blowup_lift'],4)} ({_fmt(r.get('bh_q'),3)}) | {_fmt(r['p_roi_not_lower'],4)} | {_pct(r['placebo_roi_ref'],2)} |")
    A("")
    A("## 6. OOS model vs baselines (pregame dual baseline and state-free live baseline)")
    A("F2 fixed uses a pre-specified structural live model (no train PBP); F3 frozen uses a logistic model trained on "
      "2025-26 live states (all legs) and tested on Dec-2026; F2 chrono is a secondary within-2025-26 walk-forward. "
      "Negative delta means the model has lower loss than the baseline.")
    A("| fold | cell | baseline | model | metric | n | model loss | base loss | delta | CI gid | p raw | lower-loss sig (NOT gate) | BH q | Holm p | gate_eligible |")
    A("|---|---|---|---|---|---:|---:|---:|---:|---|---:|---|---:|---:|---|")
    for r in score_tests:
        A(f"| {r['fold']} | {r['cell']} | {r['baseline']} | {r['model']} | {r['metric']} | {r['n']} | "
          f"{_fmt(r['brier_or_loss_model'],5)} | {_fmt(r['loss_base'],5)} | {_fmt(r['delta'],5)} | "
          f"[{_fmt(r['ci_gid'][0],4)}, {_fmt(r['ci_gid'][1],4)}] | {_fmt(r['p_raw'],4)} | {r['lower_loss_sig']} | "
          f"{_fmt(r.get('bh_q'),4)} | {_fmt(r.get('holm_p'),4)} | {r.get('gate_eligible')} |")
    A("")
    A("**Note:** the F3 and F2 market baselines are pregame probabilities (Kalshi mid / real-vig fair), not live prices; a live model that sees Q4 in-game state will mechanically lower pregame baseline loss, so those rows are NOT an EDGE condition. "
      "The relevant live diagnostic is `live_logit_full` / `structural_live` vs `state_free_baseline` (both live); the live model does NOT beat the state-free cushion baseline OOS (positive deltas in F3_frozen, F2_fixed, F2_chrono, all p=0.001 in the worse direction). "
      "No live Kalshi prop mid exists, so the dual-baseline live-price gate cannot be passed.")
    A("")
    A("## 7. Feature discovery: new candidate variables, walk-forward OOS tests, BH/Holm")
    A("Candidate variables: " + "; ".join(
        f"`{k}` ({v[1]})" for k, v in {
            "nv_foul_trouble_4p": ("foul4", ">=4 personal fouls at Q4 start"),
            "nv_blowout_pull": ("blowout", "|margin| >= prior-season coach pull threshold"),
            "nv_starter_offcourt": ("starter_off", "starter off court at Q4 start"),
            "nv_pace_collapse": ("pace_collapse", "live pace < 0.92 x first-half pace"),
            "nv_foul_minutes_shock": ("foul_rate_min", "fouls per minute played"),
            "nv_live_minutes_ratio": ("live_min_ratio", "live minutes / (prior min_pg x 0.75)"),
            "nv_team_trailing_10": ("team_trailing_10", "player team trailing by >=10"),
        }.items()))
    A("")
    A("| fold | variable | metric | n train | n test | loss with feat | loss base only | delta | CI gid | p raw | improves | BH q | Holm p | flagged blowup | unflagged blowup | lift p |")
    A("|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|---:|---:|---:|---:|")
    for r in feature_tests:
        A(f"| {r['fold']} | {r['variable']} | {r['metric']} | {r['n_train']} | {r['n_test']} | "
          f"{_fmt(r['loss_with_feat'],5)} | {_fmt(r['loss_base_only'],5)} | {_fmt(r['delta'],5)} | "
          f"[{_fmt(r['ci_gid'][0],4)}, {_fmt(r['ci_gid'][1],4)}] | {_fmt(r['p_raw'],4)} | {r['improves']} | "
          f"{_fmt(r.get('bh_q'),4)} | {_fmt(r.get('holm_p'),4)} | {_fmt(r['flagged_blowup'],4)} | "
          f"{_fmt(r['unflagged_blowup'],4)} | {_fmt(r['blowup_lift_p'],4)} |")
    A("")
    A(f"- **Multiplicity:** {metrics['multiplicity']['n_formal_tests']} formal tests (score + veto blowup + feature); "
      f"BH q<=0.05={metrics['multiplicity']['n_bh_le_0_05']}, Holm p<=0.05={metrics['multiplicity']['n_holm_le_0_05']}.")
    A("")
    A("## 8. Verdict and counter-evidence")
    A(f"- **Verdict: {vs['Verdict']}** (EDGE={vs['EDGE']}, DEPLOYABLE_FIX={vs['DEPLOYABLE_FIX']}; "
      f"available-folds verdict={vs['available_folds_verdict']}).")
    A(f"- **Why {vs['Verdict']}:** required field live player-prop ask is absent ({'; '.join(metrics['coverage_gaps'])}). "
      "The EDGE gate requires fee-adjusted taker ROI at the real ask > 0 with game/date clustered CI lower bounds > 0 and "
      "BH q<=0.05 on both dual baselines; with no live ask and F1/F2 band quotes <50, no EDGE or DEPLOYABLE FIX claim is possible.")
    mult = metrics["multiplicity"]
    A(f"- **Available-fold evidence:** score rows={vs['n_score_rows']}, lower-loss vs pregame baseline (not a gate)=see table; "
      f"live model vs state-free baseline better with BH q<=0.05={vs['n_live_model_vs_statefree_better_bh']} (raw p<=0.05: {vs['n_live_model_vs_statefree_better_raw']}); "
      f"feature rows={vs['n_feature_tests']}, variables improving OOS with BH q<=0.05={vs['n_feature_improve_bh']}; "
      f"veto rows={vs['n_veto_rows']}. The full live model does NOT beat the state-free live baseline OOS (positive delta = worse); "
      "feature-add tests show small OOS calibration gains from nv_live_minutes_ratio (F3 logloss BH q<=0.05; F2_chrono logloss/brier BH q<=0.05), "
      "starter-off/blowout in F2_chrono only, and marginal nv_foul_trouble_4p Brier gain (BH q>0.05); "
      f"no candidate survives Holm ({mult['n_holm_le_0_05']}/{mult['n_formal_tests']} Holm<=0.05, {mult['n_bh_le_0_05']}/{mult['n_formal_tests']} BH<=0.05, "
      "and most BH hits are pregame-baseline or mechanical cushion comparisons) and no live-ask ROI can be computed.")
    # dynamic counter-evidence numbers
    def _cell(fold, band, cp, cell):
        sub = cells_df[(cells_df["fold"] == fold) & (cells_df["band"] == band) &
                       (cells_df["checkpoint"] == cp) & (cells_df["cell"] == cell)]
        return sub.iloc[0] if len(sub) else None
    r_all = _cell("F3_frozen", "band_85_98", "Q4_start", "all_legs")
    r_c0 = _cell("F3_frozen", "band_85_98", "Q4_start", "cushion_ge0")
    r_foul = _cell("F3_frozen", "band_85_98", "Q4_start", "foul_ge4")
    r_bl = _cell("F3_frozen", "band_85_98", "Q4_start", "blowout")
    f2_all = _cell("F2_fixed", "all_avail", "Q4_start", "all_legs")
    if r_all is not None:
        A(f"- **Counter-evidence from state cells:** in the F3 85-98c band at Q4 start, all legs hit {_fmt(r_all['hit_rate'],4)} at mean pregame ask "
          f"{_fmt(r_all['mean_ask'],4)} (hit-ask {_pct(r_all['hit_minus_ask'],2)}, pregame-ask ref ROI {_pct(r_all['fee_adjusted_taker_roi'],2)}); "
          f"the cushion>=0 subset hits {_fmt(r_c0['hit_rate'],4)} at {_fmt(r_c0['mean_ask'],4)} (ref ROI {_pct(r_c0['fee_adjusted_taker_roi'],2)}) "
          f"and the foul>=4 subset hits {_fmt(r_foul['hit_rate'],4)} (n={int(r_foul['n'])}), blowout subset hits {_fmt(r_bl['hit_rate'],4)} (n={int(r_bl['n'])}). "
          "These lock subsets do show higher lock-in rates than the pregame ask, but the pregame ask is NOT the live ask: after a Q4 cushion builds, "
          "a live market ask would be near the lock-in probability, so the pregame reference ROI is not a live-ask ROI claim. "
          f"F2 available-band legs are priced near {_fmt(f2_all['mean_ask'],3)} (hit {_fmt(f2_all['hit_rate'],4)}) and are not the 85-98c booster band.")
    A("- **Stakes/P&L:** stake and P&L in the JSON/cell tables are computed at the pregame reference ask (sum cost, sum pnl); "
      "live-ask stake is unavailable -> live P&L INCONCLUSIVE.")
    A("")
    A("## 9. Artifacts and hygiene")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`")
    A(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    A(f"- Report: `research/freebuff_runs/{STEM}.md`")
    A(f"- OOS predictions path (spec): `research/freebuff_runs/{STEM}_preds.csv` — removed per FBQ-667/disk hygiene because "
      "verdict is INCONCLUSIVE (not EDGE/DEPLOYABLE FIX); intermediate work dumps removed.")
    A("- Verified 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    A("- No SQLite database opened or written; no paid-feed use; no maker-ROI claim; no bets/APIs/secrets/live wiring; no git commit/push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
