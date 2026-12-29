#!/usr/bin/env python3
"""CoS-065 Prospective Shadow-Freeze Logger (paper-only, 0 live wiring).

Frozen spec: PREREG.md (digest in PREREG.sha256). Starts slate_date_et >= 2026-12-24.

Arms logged (one row per selection; dedup key (slate_date_et, arm, ticker, side)):
  ARM1_BASE_YES_GE80            reference pool: NBA prop YES, ask >= 0.80
  ARM1_YES_F_NO_BUST20          Arm 1 candidate
  ARM2_C_BASE_NO_80_92          (C) baseline NO 80-92c, active rotation
  ARM2_A1_FLIP_YES_80_92        (A1) unfiltered flip YES 80-92c
  ARM2_A2_FLIP_YES_F_NO_BUST20  (A2) flip YES + F_no_bust20
  ARM2_A3_FLIP_YES_SL_R4        (A3) flip YES + SL_R4_OVERDISP_CUSHION
  ARM2_B1_NO_NPLUS1_TRAP_DIAG   (B1) NO N+1 rung shift -- DIAGNOSTIC ONLY (pricing trap)

Usage:
  nice -n 15 env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 python3 shadow_logger.py --dry-run --date 2026-12-22
  nice -n 15 env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 python3 shadow_logger.py            # append-only, >= 2026-12-24

Guardrails: reads every upstream file read-only; opens no SQLite DB; never writes outside
this directory's logs/; dry-run writes nothing at all.
"""
from __future__ import annotations

import argparse
import fcntl
import gc
import glob
import hashlib
import json
import math
import os
import pickle
import re
import resource
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
LOG_DIR = HERE / "logs"
PICKS = LOG_DIR / "shadow_picks.jsonl"
SUMMARY = LOG_DIR / "scored_summary.json"
PREREG = HERE / "PREREG.md"
PREREG_SHA = HERE / "PREREG.sha256"

SEED = 20261223
B = 2000
ET = ZoneInfo("America/New_York")
PROSPECTIVE_START = "2026-12-24"
MIN_NIGHTS = 15
MIN_LEGS = 300
SPREAD_MAX = 0.05
MTT_MIN = 5.0
BAD_MMDD = ("11-28", "11-29")  # same exclusion as 9eff1fbe1 panel builder
GATE_ALPHA_Q = 0.05

SERIES_TO_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
STAT_IDX = {"pts": 0, "reb": 1, "ast": 2, "tpm": 3}

ARM_BASE1 = "ARM1_BASE_YES_GE80"
ARM_1 = "ARM1_YES_F_NO_BUST20"
ARM_C = "ARM2_C_BASE_NO_80_92"
ARM_A1 = "ARM2_A1_FLIP_YES_80_92"
ARM_A2 = "ARM2_A2_FLIP_YES_F_NO_BUST20"
ARM_A3 = "ARM2_A3_FLIP_YES_SL_R4"
ARM_B1 = "ARM2_B1_NO_NPLUS1_TRAP_DIAG"
ALL_ARMS = [ARM_BASE1, ARM_1, ARM_C, ARM_A1, ARM_A2, ARM_A3, ARM_B1]

BANDS = [("ge80", 0.80, 1.01), ("80_90", 0.80, 0.90), ("80_85", 0.80, 0.85),
         ("85_90", 0.85, 0.90), ("90_95", 0.90, 0.95), ("ge95", 0.95, 1.01)]

T0 = time.time()


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s | RSS {rss_mb():5.1f}MB] {msg}", file=sys.stderr, flush=True)


def norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    toks = [t for t in re.sub(r"[^a-z ]", " ", s).split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return np.ceil(np.round(7.0 * p * (1.0 - p), 9) - 1e-12) / 100.0


def fee_taker_cont(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return 0.07 * p * (1.0 - p)


def r5(x):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    return round(x, 5) if np.isfinite(x) else None


# ---------------------------------------------------------------------------
# Stats helpers (identical algorithms to run_cos065_track2b.py / 9eff1fbe1)
# ---------------------------------------------------------------------------
def bh_holm(pvals):
    bh = [None] * len(pvals)
    holm = [None] * len(pvals)
    valid = [(i, float(p)) for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    k = len(valid)
    if k == 0:
        return bh, holm
    valid.sort(key=lambda x: x[1])
    running = 1.0
    for rank in range(k, 0, -1):
        idx, pv = valid[rank - 1]
        q = min(running, pv * k / rank)
        running = q
        bh[idx] = float(min(1.0, q))
    running = 0.0
    for rank in range(1, k + 1):
        idx, pv = valid[rank - 1]
        q = max(running, pv * (k - rank + 1))
        running = q
        holm[idx] = float(min(1.0, q))
    return bh, holm


def _ci(d):
    c = d.get("ci95") or [None, None]
    lo = float(c[0]) if c[0] is not None else np.nan
    hi = float(c[1]) if c[1] is not None else np.nan
    return lo, hi


def _pval(d):
    for k in ("p_raw", "p_le0"):
        if k in d and d[k] is not None:
            return float(d[k])
    return np.nan


def cluster_boot_mean(vals, clusters, seed, Bn=B, direction="lt0"):
    vals = np.asarray(vals, dtype=np.float64)
    if len(vals) == 0:
        return {"mean": None, "ci95": [None, None], "p_raw": None, "n_clusters": 0}
    _, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    C = int(inv.max()) + 1
    sums = np.bincount(inv, weights=vals, minlength=C)
    cnts = np.bincount(inv, minlength=C).astype(np.float64)
    est = float(vals.mean())
    if C < 2:
        return {"mean": est, "ci95": [est, est], "p_raw": 1.0, "n_clusters": C}
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn).astype(np.float64)
    draws = (W @ sums) / np.maximum(W @ cnts, 1.0)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    if direction == "lt0":
        p_raw = float((np.sum(draws >= 0.0) + 1) / (Bn + 1))
    else:
        p_raw = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
    return {"mean": est, "ci95": [float(lo), float(hi)], "p_raw": p_raw, "n_clusters": C}


def cluster_boot_diff_two_masks(vals, mask_a, mask_b, clusters, seed, Bn=B, direction="lt0"):
    vals = np.asarray(vals, dtype=np.float64)
    ma = np.asarray(mask_a, dtype=bool)
    mb = np.asarray(mask_b, dtype=bool)
    na, nb = int(ma.sum()), int(mb.sum())
    if na == 0 or nb == 0:
        return {"diff": None, "ci95": [None, None], "p_raw": None}
    est = float(vals[ma].mean() - vals[mb].mean())
    _, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    C = int(inv.max()) + 1
    if C < 2:
        return {"diff": est, "ci95": [est, est], "p_raw": 1.0}
    sa = np.bincount(inv[ma], weights=vals[ma], minlength=C)
    ca = np.bincount(inv[ma], minlength=C).astype(np.float64)
    sb = np.bincount(inv[mb], weights=vals[mb], minlength=C)
    cb = np.bincount(inv[mb], minlength=C).astype(np.float64)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn).astype(np.float64)
    da = (W @ sa) / np.maximum(W @ ca, 1e-12)
    db = (W @ sb) / np.maximum(W @ cb, 1e-12)
    valid = ((W @ ca) > 0) & ((W @ cb) > 0)
    diffs = (da - db)[valid]
    if len(diffs) < 10:
        return {"diff": est, "ci95": [est, est], "p_raw": 1.0}
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    if direction == "lt0":
        p_raw = float((np.sum(diffs >= 0.0) + 1) / (len(diffs) + 1))
    else:
        p_raw = float((np.sum(diffs <= 0.0) + 1) / (len(diffs) + 1))
    return {"diff": est, "ci95": [float(lo), float(hi)], "p_raw": p_raw}


def cluster_boot_roi(y, cost, clusters, seed, Bn=B):
    y = np.asarray(y, dtype=np.float64)
    c = np.asarray(cost, dtype=np.float64)
    if len(y) == 0:
        return {"roi": None, "ci95": [None, None], "p_le0": None}
    prof = y - c
    roi = float(prof.sum() / max(c.sum(), 1e-12))
    _, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    C = int(inv.max()) + 1
    if C < 2:
        return {"roi": roi, "ci95": [roi, roi], "p_le0": 1.0}
    sums = np.bincount(inv, weights=prof, minlength=C)
    caps = np.bincount(inv, weights=c, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn).astype(np.float64)
    draws = (W @ sums) / np.maximum(W @ caps, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
    return {"roi": roi, "ci95": [float(lo), float(hi)], "p_le0": p_le0}


def cluster_boot_roi_diff(prof_a, cost_a, prof_b, cost_b, clusters, seed, Bn=B):
    """ROI(a) - ROI(b) with shared-cluster bootstrap (direction gt0)."""
    prof_a = np.asarray(prof_a, float); cost_a = np.asarray(cost_a, float)
    prof_b = np.asarray(prof_b, float); cost_b = np.asarray(cost_b, float)
    if len(prof_a) == 0 or len(prof_b) == 0:
        return {"diff": None, "ci95": [None, None], "p_raw": None}
    est = float(prof_a.sum() / max(cost_a.sum(), 1e-12) - prof_b.sum() / max(cost_b.sum(), 1e-12))
    _, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    C = int(inv.max()) + 1
    if C < 2:
        return {"diff": est, "ci95": [est, est], "p_raw": 1.0}
    spa = np.bincount(inv, weights=prof_a, minlength=C); sca = np.bincount(inv, weights=cost_a, minlength=C)
    spb = np.bincount(inv, weights=prof_b, minlength=C); scb = np.bincount(inv, weights=cost_b, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn).astype(np.float64)
    diffs = (W @ spa) / np.maximum(W @ sca, 1e-12) - (W @ spb) / np.maximum(W @ scb, 1e-12)
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    p_raw = float((np.sum(diffs <= 0.0) + 1) / (Bn + 1))
    return {"diff": est, "ci95": [float(lo), float(hi)], "p_raw": p_raw}


# ---------------------------------------------------------------------------
# History loaders (read-only)
# ---------------------------------------------------------------------------
def parse_nba_box_et():
    name_to_pid = {}
    rows = []
    for p in sorted(glob.glob(str(REPO / "data/raw/nba_box/*.json"))):
        try:
            with open(p) as fh:
                d = json.load(fh)
        except Exception:
            continue
        raw_dt = str(d.get("date", ""))
        try:
            date_et = datetime.fromisoformat(raw_dt.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw_dt[:10]
        gid = str(d.get("id", ""))
        comps = d.get("competitors", []) or []
        home = away = None
        for c in comps:
            if c.get("homeAway") == "home":
                home = c.get("abbr")
            else:
                away = c.get("abbr")
        players_list = d.get("players", []) or []
        if not players_list:
            continue
        teams_in_box = [tobj["team"]["abbreviation"] for tobj in players_list if tobj.get("team")]
        for tobj in players_list:
            team = tobj["team"]["abbreviation"]
            if home is not None and away is not None:
                opp = away if team == home else home
                is_home = int(team == home)
            else:
                others = [t for t in teams_in_box if t != team]
                opp = others[0] if others else ""
                is_home = 0
            for st in tobj.get("statistics", []):
                names = st.get("names", [])
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []):
                    ath = a.get("athlete", {})
                    nm = ath.get("displayName", "")
                    nk = norm_name(nm)
                    pid = str(ath.get("id", ""))
                    if pid and nk:
                        name_to_pid.setdefault(nk, pid)
                    vals = a.get("stats", [])

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    def num(x):
                        try:
                            return float(x)
                        except Exception:
                            return np.nan

                    mins = num(gv("MIN", "minutes"))
                    tp = gv("3PT")
                    tpm = np.nan
                    if tp is not None:
                        try:
                            tpm = float(str(tp).split("-")[0])
                        except Exception:
                            tpm = np.nan
                    dnp = int(bool(a.get("didNotPlay")) or (not np.isfinite(mins)) or mins <= 0)
                    rows.append({
                        "gid": gid, "date": date_et, "pid": pid, "name_norm": nk,
                        "team": team, "opp": opp, "home": is_home,
                        "starter": int(bool(a.get("starter"))), "dnp": dnp,
                        "min": 0.0 if dnp else mins,
                        "pts": np.nan if dnp else num(gv("PTS", "points")),
                        "reb": np.nan if dnp else num(gv("REB", "rebounds")),
                        "ast": np.nan if dnp else num(gv("AST", "assists")),
                        "tpm": np.nan if dnp else tpm,
                    })
    return pd.DataFrame(rows), name_to_pid


def load_history():
    cols = ["gid", "pid", "date", "team", "opp", "home", "starter", "dnp", "min", "pts", "reb", "ast", "tpm"]
    pf = pickle.load(open(REPO / "data/nba_factors/player_features.pkl", "rb"))[cols].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date"] = pd.to_datetime(pf["date"]).dt.strftime("%Y-%m-%d")
    pf["dnp"] = ((pf["dnp"].fillna(0).astype(int) == 1) | (~np.isfinite(pf["min"])) | (pf["min"] <= 0)).astype(int)
    box_et, name_to_pid = parse_nba_box_et()
    base = pq.read_table(REPO / "research/freebuff_runs/fs_nba_base.parquet", columns=["gid", "pid", "player"]).to_pandas()
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["nn"] = base["player"].map(norm_name)
    gid_nn_to_pid = dict(zip(zip(base["gid"], base["nn"]), base["pid"]))
    for nn, pid in zip(base["nn"], base["pid"]):
        name_to_pid.setdefault(nn, pid)
    del base
    all_p = pd.concat([pf[cols], box_et[cols]], ignore_index=True)
    all_p = all_p.drop_duplicates(["pid", "date", "gid"]).sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    del pf
    gc.collect()
    log(f"History: {len(all_p)} player-games, {all_p['date'].min()}..{all_p['date'].max()}; box_et rows {len(box_et)}")
    return all_p, box_et, gid_nn_to_pid, name_to_pid


class CausalPlayerHistory:
    def __init__(self, all_p: pd.DataFrame):
        self.hist = {}
        date_ord = pd.to_datetime(all_p["date"]).map(datetime.toordinal).to_numpy(dtype=np.int32)
        pids = all_p["pid"].to_numpy()
        dnp = all_p["dnp"].to_numpy(dtype=np.int8)
        mins = all_p["min"].to_numpy(dtype=np.float32)
        stats = [all_p[s].to_numpy(dtype=np.float32) for s in ("pts", "reb", "ast", "tpm")]
        changes = np.flatnonzero(pids[1:] != pids[:-1]) + 1
        starts = np.concatenate([[0], changes])
        ends = np.concatenate([changes, [len(pids)]])
        for s, e in zip(starts, ends):
            pid = str(pids[s])
            d_all = date_ord[s:e]
            played = (dnp[s:e] == 0) & np.isfinite(mins[s:e]) & (mins[s:e] > 0)
            self.hist[pid] = {
                "d_pl": d_all[played],
                "min": mins[s:e][played],
                "stats": tuple(x[s:e][played] for x in stats),
            }


# ---------------------------------------------------------------------------
# Real-Kalshi settled panel (quote_time_log + results.jsonl), ET slate dates
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    with open(REPO / "research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            rr = str(d.get("result", "")).lower()
            if rr in ("yes", "no"):
                res[t] = 1 if rr == "yes" else 0
    return res


def et_date_from_ticker(ticker: str) -> str:
    try:
        tok = ticker.split("-")[1][:7]
        return datetime.strptime(tok, "%y%b%d").strftime("%Y-%m-%d")
    except Exception:
        return ""


def build_panel(box_et, name_to_pid, want_dates: set | None, min_date: str | None):
    """One row per settled (ticker, side): latest pregame snapshot with minutes_to_tip >= 5,
    0 <= spread <= 0.05, 0.01 <= bid, ask <= 0.99. Played-only (dnp == 0), matching 9eff1fbe1 F3."""
    res_map = load_results_map()
    box_key = {(r.date, r.name_norm): r for r in box_et.itertuples(index=False)}
    snaps = sorted(glob.glob(str(REPO / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = ["ticker", "series", "game_start_utc", "game_date_pt", "minutes_to_tip", "pregame",
            "player", "line", "side", "bid", "ask"]
    best = {}
    n_files = 0
    for p in snaps:
        try:
            s = pq.read_table(p, columns=cols).to_pandas()
        except Exception:
            continue
        n_files += 1
        s = s[s["series"].isin(SERIES_TO_STAT.keys()) & (s["pregame"] == True)]  # noqa: E712
        if len(s) == 0:
            continue
        s = s[s["ticker"].isin(res_map)]
        if len(s) == 0:
            continue
        st_utc = pd.to_datetime(s["game_start_utc"], utc=True, errors="coerce")
        s = s.assign(slate_et=st_utc.dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
        s["slate_et"] = [e if isinstance(e, str) else et_date_from_ticker(t) for e, t in zip(s["slate_et"], s["ticker"])]
        if want_dates is not None:
            s = s[s["slate_et"].isin(want_dates)]
        if min_date is not None:
            s = s[s["slate_et"] >= min_date]
        if len(s) == 0:
            continue
        mtt = pd.to_numeric(s["minutes_to_tip"], errors="coerce")
        ask = pd.to_numeric(s["ask"], errors="coerce")
        bid = pd.to_numeric(s["bid"], errors="coerce")
        sp = ask - bid
        ok = (mtt >= MTT_MIN) & (ask >= 0.01) & (ask <= 0.99) & (bid >= 0.01) & (bid <= 0.99) & (sp >= 0.0) & (sp <= SPREAD_MAX + 1e-9)
        s = s[ok]
        for r in s.itertuples(index=False):
            key = (r.ticker, str(r.side).lower())
            cur = best.get(key)
            if cur is None or float(r.minutes_to_tip) < cur[0]:
                best[key] = (float(r.minutes_to_tip), r.slate_et, str(r.game_date_pt)[:10], r.series, r.player,
                             float(r.line), float(r.bid), float(r.ask))
    recs = []
    n_dnp = 0
    for (ticker, side), (mtt, slate_et, gdpt, ser, player, line_val, bid, ask) in best.items():
        if side not in ("yes", "no"):
            continue
        nk = norm_name(player)
        # join on ET slate date first; fall back to game_date_pt (identical for all Dec-2026 NBA props to date)
        br = box_key.get((slate_et, nk))
        if br is None:
            br = box_key.get((gdpt, nk))
        if br is None:
            n_dnp += 1
            continue  # not in box (scratched/inactive) -> DNP, excluded (played-only panel)
        if int(br.dnp) == 1:
            n_dnp += 1
            continue
        y_yes = res_map[ticker]
        y = y_yes if side == "yes" else (1 - y_yes)
        recs.append({
            "ticker": ticker, "date": slate_et, "gid": str(br.gid), "pid": str(br.pid), "player": player,
            "team": str(br.team), "opp": str(br.opp), "home": int(br.home),
            "stat": SERIES_TO_STAT[ser], "line": line_val, "side": side, "side_yes": int(side == "yes"),
            "y": int(y), "ask": ask, "bid": bid, "mid": float(np.clip((ask + bid) / 2.0, 0.005, 0.995)),
            "spread": ask - bid, "minutes_to_tip": mtt,
        })
    df = pd.DataFrame(recs)
    if len(df):
        df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].sort_values(["date", "gid", "ticker", "side_yes"]).reset_index(drop=True)
    log(f"Panel: {n_files} snaps -> {len(df)} played settled legs ({n_dnp} DNP excluded) across {df['date'].nunique() if len(df) else 0} ET dates")
    return df


def causal_features(df: pd.DataFrame, phist: CausalPlayerHistory) -> pd.DataFrame:
    """Strictly causal (< slate date) features; mirrors extract_rule_features in 9eff1fbe1."""
    n = len(df)
    out = {k: np.full(n, np.nan) for k in ("prior_n", "prior_mean_l20", "prior_sd_l20", "prior_min_l20", "ever_busted_20")}
    out["prior_n"] = np.zeros(n)
    if n == 0:
        return pd.DataFrame(out, index=df.index)
    pids = df["pid"].astype(str).to_numpy()
    dords = pd.to_datetime(df["date"].astype(str).str[:10]).map(datetime.toordinal).to_numpy()
    stats = df["stat"].astype(str).to_numpy()
    Ks = np.ceil(df["line"].to_numpy(dtype=np.float64) - 1e-9).astype(np.int64)
    sy = df["side_yes"].to_numpy(dtype=int)
    for i in range(n):
        h = phist.hist.get(pids[i])
        if h is None:
            continue
        idx = int(np.searchsorted(h["d_pl"], int(dords[i]), side="left"))
        if idx <= 0:
            continue
        out["prior_n"][i] = float(idx)
        s_all = h["stats"][STAT_IDX.get(stats[i], 0)][:idx]
        s20 = s_all[max(0, idx - 20):idx]
        m20 = h["min"][max(0, idx - 20):idx]
        out["prior_mean_l20"][i] = float(s20.mean())
        out["prior_sd_l20"][i] = max(float(s20.std(ddof=0)) if len(s20) >= 2 else 0.5, 0.1)
        out["prior_min_l20"][i] = float(m20.mean())
        bust20 = (s20 < Ks[i]) if sy[i] == 1 else (s20 >= Ks[i])
        out["ever_busted_20"][i] = 1.0 if bool(bust20.any()) else 0.0
    f = pd.DataFrame(out, index=df.index)
    pn = f["prior_n"].to_numpy(); eb = f["ever_busted_20"].to_numpy()
    f["keep_f_nobust20"] = (pn >= 10.0) & np.isfinite(eb) & (eb == 0.0)
    # SL_R4_OVERDISP_CUSHION, YES side (Exp 320 c06bd6a54 / 9eff1fbe1):
    #   exclude if (prior_mean_l20 - line)/max(prior_sd_l20, .5) < 1.2 OR prior_min_l20 < 24
    pm = f["prior_mean_l20"].to_numpy(); ps = f["prior_sd_l20"].to_numpy(); mm = f["prior_min_l20"].to_numpy()
    line = df["line"].to_numpy(dtype=np.float64)
    denom_s = np.maximum(np.nan_to_num(ps, nan=0.5), 0.5)
    ex_yes = (((np.nan_to_num(pm, nan=0.0) - line) / denom_s) < 1.2) | (np.nan_to_num(mm, nan=0.0) < 24.0)
    f["keep_sl_r4_yes"] = ~ex_yes
    return f


# ---------------------------------------------------------------------------
# Arm construction
# ---------------------------------------------------------------------------
def build_arms(df: pd.DataFrame, f: pd.DataFrame) -> list[dict]:
    rows = []
    if len(df) == 0:
        return rows
    d = df.copy()
    for c in f.columns:
        d[c] = f[c].to_numpy()
    d["fee_ceil"] = fee_taker_ceil(d["ask"].to_numpy())
    d["fee_cont"] = fee_taker_cont(d["ask"].to_numpy())

    def mk(r, arm, pair_id=None, paired=None, sel_rank=None):
        rec = {
            "slate_date_et": r.date, "arm": arm, "ticker": r.ticker, "side": r.side,
            "gid": r.gid, "pid": r.pid, "player": r.player, "stat": r.stat, "line": float(r.line),
            "ask": float(r.ask), "bid": float(r.bid), "mid": float(r.mid), "spread": float(r.spread),
            "minutes_to_tip": float(r.minutes_to_tip),
            "fee_ceil": float(r.fee_ceil), "fee_cont": float(r.fee_cont),
            "cost_ceil": float(r.ask + r.fee_ceil),
            "prior_n": r5(r.prior_n), "prior_min_l20": r5(r.prior_min_l20),
            "prior_mean_l20": r5(r.prior_mean_l20), "prior_sd_l20": r5(r.prior_sd_l20),
            "ever_busted_20": r5(r.ever_busted_20),
            "keep_f_nobust20": bool(r.keep_f_nobust20), "keep_sl_r4_yes": bool(r.keep_sl_r4_yes),
            "y": int(r.y),
        }
        rec["pnl_ceil"] = float(rec["y"] - rec["cost_ceil"])
        if pair_id is not None:
            rec["pair_id"] = pair_id
            rec["sel_rank"] = sel_rank
        if paired is not None:
            pc = float(paired.ask + paired.fee_ceil)
            rec["paired_c_ticker"] = paired.ticker
            rec["paired_c_side"] = paired.side
            rec["paired_c_line"] = float(paired.line)
            rec["paired_c_ask"] = float(paired.ask)
            rec["paired_c_mid"] = float(paired.mid)
            rec["paired_c_y"] = int(paired.y)
            rec["paired_c_cost_ceil"] = pc
            rec["paired_c_pnl_ceil"] = float(paired.y - pc)
        return rec

    # Arm 1
    yes80 = d[(d["side_yes"] == 1) & (d["ask"] >= 0.80)]
    for r in yes80.itertuples(index=False):
        rows.append(mk(r, ARM_BASE1))
        if r.keep_f_nobust20:
            rows.append(mk(r, ARM_1))

    # Arm 2 cohort
    active = (d["prior_min_l20"] >= 20.0) & (d["prior_n"] >= 10.0)
    wa = d[active]
    c_df = wa[(wa["side_yes"] == 0) & (wa["ask"] >= 0.80) & (wa["ask"] <= 0.92)]
    c_keys = set(zip(c_df["gid"], c_df["pid"], c_df["stat"]))
    yes_by, no_by = {}, {}
    for r in wa.itertuples(index=False):
        k = (r.gid, r.pid, r.stat)
        if k not in c_keys:
            continue
        (yes_by if r.side_yes == 1 else no_by).setdefault(k, []).append(r)
    for dct in (yes_by, no_by):
        for k in dct:
            dct[k].sort(key=lambda r: (r.line, r.ticker))
    for c in c_df.itertuples(index=False):
        k = (c.gid, c.pid, c.stat)
        pid_pair = f"{c.date}|{c.ticker}|{c.side}"
        rows.append(mk(c, ARM_C, pid_pair, None, 0))
        yl = [r for r in yes_by.get(k, []) if 0.80 <= r.ask <= 0.92]
        if yl:
            rows.append(mk(min(yl, key=lambda r: abs(r.ask - c.ask)), ARM_A1, pid_pair, c, 0))
            nb = [r for r in yl if r.keep_f_nobust20]
            if nb:
                rows.append(mk(min(nb, key=lambda r: abs(r.ask - c.ask)), ARM_A2, pid_pair, c, 0))
            r4 = [r for r in yl if r.keep_sl_r4_yes]
            if r4:
                rows.append(mk(min(r4, key=lambda r: abs(r.ask - c.ask)), ARM_A3, pid_pair, c, 0))
        higher = [r for r in no_by.get(k, []) if r.line > c.line + 1e-6]
        if higher:
            rows.append(mk(higher[0], ARM_B1, pid_pair, c, 0))
    return rows


def dedup_key(rec):
    return (rec["slate_date_et"], rec["arm"], rec["ticker"], rec["side"])


def dedup_rows(rows: list[dict]) -> tuple[list[dict], dict]:
    """Collapse repeated selections of the same (slate, arm, ticker, side). Keeps the first
    occurrence in deterministic order and records selection_count + all pair_ids."""
    order = sorted(range(len(rows)), key=lambda i: (rows[i]["slate_date_et"], rows[i]["arm"], rows[i]["ticker"],
                                                    rows[i]["side"], rows[i].get("pair_id") or ""))
    out = {}
    raw_counts = {a: 0 for a in ALL_ARMS}
    for i in order:
        rec = rows[i]
        raw_counts[rec["arm"]] = raw_counts.get(rec["arm"], 0) + 1
        k = dedup_key(rec)
        if k in out:
            out[k]["selection_count"] += 1
            if rec.get("pair_id"):
                out[k]["pair_ids"].append(rec["pair_id"])
            continue
        rec = dict(rec)
        rec["selection_count"] = 1
        rec["pair_ids"] = [rec["pair_id"]] if rec.get("pair_id") else []
        out[k] = rec
    return list(out.values()), raw_counts


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------
def _arr(rows, key, dtype=float):
    return np.array([r[key] for r in rows], dtype=dtype)


def score_arm1(base_rows, arm_rows, seed):
    res = {"bands": {}}
    for bi, (bn, lo, hi) in enumerate(BANDS):
        b = [r for r in base_rows if lo <= r["ask"] < hi]
        k = [r for r in arm_rows if lo <= r["ask"] < hi]
        e = {"n_base": len(b), "n_legs": len(k),
             "n_nights": len({r["slate_date_et"] for r in k}), "n_games": len({r["gid"] for r in k})}
        if not b or not k:
            e["status"] = "EMPTY"
            res["bands"][bn] = e
            continue
        yb = _arr(b, "y"); yk = _arr(k, "y")
        e["base_hit"] = r5(yb.mean()); e["hit_rate"] = r5(yk.mean())
        e["delta_bust_vs_base_pp"] = r5(100 * ((1 - yk.mean()) - (1 - yb.mean())))
        e["base_mean_ask"] = r5(_arr(b, "ask").mean()); e["mean_ask"] = r5(_arr(k, "ask").mean())
        cc = _arr(k, "cost_ceil")
        e["roi_ceil"] = r5((yk - cc).sum() / cc.sum())
        ccb = _arr(b, "cost_ceil")
        e["base_roi_ceil"] = r5((yb - ccb).sum() / ccb.sum())
        ct = _arr(k, "ask") + _arr(k, "fee_cont")
        e["roi_cont"] = r5((yk - ct).sum() / ct.sum())
        ex = yk - _arr(k, "mid")
        e["excess_vs_B1_mid_pp"] = r5(100 * ex.mean())
        # combined arrays for two-mask bust diff
        allr = b + k
        bust = 1 - _arr(allr, "y")
        inb = np.array([False] * len(b) + [True] * len(k))
        inbase = np.array([True] * len(b) + [False] * len(k))
        g_all = [r["gid"] for r in allr]; d_all = [r["slate_date_et"] for r in allr]
        gk = [r["gid"] for r in k]; dk = [r["slate_date_et"] for r in k]
        s = seed + 7 * bi
        dg = cluster_boot_diff_two_masks(bust, inb, inbase, g_all, s)
        dd = cluster_boot_diff_two_masks(bust, inb, inbase, d_all, s + 1)
        e["delta_bust_gid_ci_pp"] = [r5(100 * x) for x in _ci(dg)]
        e["delta_bust_date_ci_pp"] = [r5(100 * x) for x in _ci(dd)]
        rg = cluster_boot_roi(yk, cc, gk, s + 2); rd = cluster_boot_roi(yk, cc, dk, s + 3)
        e["roi_ceil_gid_ci"] = [r5(x) for x in _ci(rg)]; e["roi_ceil_date_ci"] = [r5(x) for x in _ci(rd)]
        e["p_roi_gid"] = r5(_pval(rg))
        xg = cluster_boot_mean(ex, gk, s + 4, direction="gt0"); xd = cluster_boot_mean(ex, dk, s + 5, direction="gt0")
        e["excess_vs_B1_gid_ci_pp"] = [r5(100 * x) for x in _ci(xg)]
        e["excess_vs_B1_date_ci_pp"] = [r5(100 * x) for x in _ci(xd)]
        e["p_beat_B1_gid"] = r5(_pval(xg)); e["p_bust_gid"] = r5(_pval(dg))
        res["bands"][bn] = e
    return res


def score_paired(arm_rows, seed, roi_lift=True):
    rows = [r for r in arm_rows if "paired_c_y" in r]
    e = {"n_legs": len(rows), "n_nights": len({r["slate_date_et"] for r in rows}), "n_games": len({r["gid"] for r in rows})}
    if not rows:
        e["status"] = "EMPTY"
        return e
    y = _arr(rows, "y"); pc_y = _arr(rows, "paired_c_y")
    ask = _arr(rows, "ask"); cc = _arr(rows, "cost_ceil"); pcc = _arr(rows, "paired_c_cost_ceil")
    g = [r["gid"] for r in rows]; d = [r["slate_date_et"] for r in rows]
    e["hit_rate"] = r5(y.mean()); e["paired_c_hit_rate"] = r5(pc_y.mean())
    e["mean_ask"] = r5(ask.mean()); e["paired_c_mean_ask"] = r5(_arr(rows, "paired_c_ask").mean())
    dbust = (1 - y) - (1 - pc_y)
    e["paired_delta_bust_pp"] = r5(100 * dbust.mean())
    dg = cluster_boot_mean(dbust, g, seed + 2); dd = cluster_boot_mean(dbust, d, seed + 3)
    e["paired_delta_bust_gid_ci_pp"] = [r5(100 * x) for x in _ci(dg)]
    e["paired_delta_bust_date_ci_pp"] = [r5(100 * x) for x in _ci(dd)]
    e["p_paired_bust_gid"] = r5(_pval(dg))
    e["roi_ceil"] = r5((y - cc).sum() / cc.sum())
    ct = ask + _arr(rows, "fee_cont")
    e["roi_cont"] = r5((y - ct).sum() / ct.sum())
    e["paired_c_roi_ceil"] = r5((pc_y - pcc).sum() / pcc.sum())
    rg = cluster_boot_roi(y, cc, g, seed); rd = cluster_boot_roi(y, cc, d, seed + 1)
    e["roi_ceil_gid_ci"] = [r5(x) for x in _ci(rg)]; e["roi_ceil_date_ci"] = [r5(x) for x in _ci(rd)]
    e["p_roi_gid"] = r5(_pval(rg))
    ex = y - _arr(rows, "mid")
    e["excess_vs_B1_mid_pp"] = r5(100 * ex.mean())
    xg = cluster_boot_mean(ex, g, seed + 6, direction="gt0"); xd = cluster_boot_mean(ex, d, seed + 7, direction="gt0")
    e["excess_vs_B1_gid_ci_pp"] = [r5(100 * x) for x in _ci(xg)]
    e["excess_vs_B1_date_ci_pp"] = [r5(100 * x) for x in _ci(xd)]
    e["p_beat_B1_gid"] = r5(_pval(xg))
    if roi_lift:
        prof_diff = (y - cc) - (pc_y - pcc)
        pg = cluster_boot_mean(prof_diff, g, seed + 4, direction="gt0")
        pd_ = cluster_boot_mean(prof_diff, d, seed + 5, direction="gt0")
        e["paired_profit_diff_per_contract_pp"] = r5(100 * prof_diff.mean())
        e["paired_profit_diff_gid_ci_pp"] = [r5(100 * x) for x in _ci(pg)]
        e["paired_profit_diff_date_ci_pp"] = [r5(100 * x) for x in _ci(pd_)]
        lg = cluster_boot_roi_diff(y - cc, cc, pc_y - pcc, pcc, g, seed + 8)
        ld = cluster_boot_roi_diff(y - cc, cc, pc_y - pcc, pcc, d, seed + 9)
        e["paired_roi_lift_pp"] = r5(100 * (e["roi_ceil"] - e["paired_c_roi_ceil"]))
        e["paired_roi_lift_gid_ci_pp"] = [r5(100 * x) for x in _ci(lg)]
        e["paired_roi_lift_date_ci_pp"] = [r5(100 * x) for x in _ci(ld)]
        e["p_paired_roi_lift_gid"] = r5(_pval(lg))
    return e


def score_c(rows, seed):
    e = {"n_legs": len(rows), "n_nights": len({r["slate_date_et"] for r in rows}), "n_games": len({r["gid"] for r in rows})}
    if not rows:
        e["status"] = "EMPTY"
        return e
    y = _arr(rows, "y"); cc = _arr(rows, "cost_ceil")
    e["hit_rate"] = r5(y.mean()); e["mean_ask"] = r5(_arr(rows, "ask").mean())
    e["roi_ceil"] = r5((y - cc).sum() / cc.sum())
    rg = cluster_boot_roi(y, cc, [r["gid"] for r in rows], seed)
    rd = cluster_boot_roi(y, cc, [r["slate_date_et"] for r in rows], seed + 1)
    e["roi_ceil_gid_ci"] = [r5(x) for x in _ci(rg)]; e["roi_ceil_date_ci"] = [r5(x) for x in _ci(rd)]
    ex = y - _arr(rows, "mid")
    e["excess_vs_B1_mid_pp"] = r5(100 * ex.mean())
    return e


def _lo(ci):
    return ci[0] if ci and ci[0] is not None else np.nan


def _hi(ci):
    return ci[1] if ci and ci[1] is not None else np.nan


def decide_arm1(e, qmap):
    ready = e.get("n_nights", 0) >= MIN_NIGHTS and e.get("n_legs", 0) >= MIN_LEGS
    out = {"gate_ready": bool(ready)}
    if e.get("status") == "EMPTY":
        out["decision"] = "PENDING_NO_DATA"
        return out
    beat = (e["excess_vs_B1_mid_pp"] or 0) > 0 and _lo(e["excess_vs_B1_gid_ci_pp"]) > 0
    roi_pos = (e["roi_ceil"] or 0) > 0 and _lo(e["roi_ceil_gid_ci"]) > 0
    kill_roi = _hi(e["roi_ceil_gid_ci"]) < 0
    kill_cal = (e["excess_vs_B1_mid_pp"] or 0) <= 0
    out.update({"beats_B1_mid": bool(beat), "roi_ci_above_0": bool(roi_pos),
                "kill_roi_ci_below_0": bool(kill_roi), "kill_excess_vs_B1_le_0": bool(kill_cal)})
    if not ready:
        out["decision"] = "PENDING_GATE"
    elif kill_roi or kill_cal:
        out["decision"] = "KILL"
    elif beat and roi_pos:
        q_ok = all((qmap.get(k) is not None and qmap.get(k) < GATE_ALPHA_Q) for k in ("arm1_beat_B1", "arm1_roi"))
        out["decision"] = "PASS_PROMOTE_CANDIDATE" if q_ok else "PASS_RAW_BUT_BH_NOT_CONFIRMED"
    else:
        out["decision"] = "INCONCLUSIVE_CONTINUE"
    return out


def decide_arm2(e, qmap, tag):
    ready = e.get("n_nights", 0) >= MIN_NIGHTS and e.get("n_legs", 0) >= MIN_LEGS
    out = {"gate_ready": bool(ready)}
    if e.get("status") == "EMPTY":
        out["decision"] = "PENDING_NO_DATA"
        return out
    beat = (e["excess_vs_B1_mid_pp"] or 0) > 0 and _lo(e["excess_vs_B1_gid_ci_pp"]) > 0
    roi_pos = (e["roi_ceil"] or 0) > 0 and _lo(e["roi_ceil_gid_ci"]) > 0
    lift = (e.get("paired_roi_lift_pp") or 0) > 2.0 and _lo(e.get("paired_roi_lift_gid_ci_pp")) > 0
    kill_roi = _hi(e["roi_ceil_gid_ci"]) < 0
    kill_bust = (e["paired_delta_bust_pp"] or 0) >= 0
    out.update({"beats_B1_mid": bool(beat), "roi_ci_above_0": bool(roi_pos), "paired_roi_lift_gt_2pp": bool(lift),
                "kill_roi_ci_below_0": bool(kill_roi), "kill_paired_dbust_ge_0": bool(kill_bust)})
    if not ready:
        out["decision"] = "PENDING_GATE"
    elif kill_roi or kill_bust:
        out["decision"] = "KILL"
    elif beat and (roi_pos or lift):
        keys = [f"{tag}_beat_B1", f"{tag}_roi"] if roi_pos else [f"{tag}_beat_B1", f"{tag}_roi_lift"]
        q_ok = all((qmap.get(k) is not None and qmap.get(k) < GATE_ALPHA_Q) for k in keys)
        out["decision"] = "PASS_PROMOTE_CANDIDATE" if q_ok else "PASS_RAW_BUT_BH_NOT_CONFIRMED"
    else:
        out["decision"] = "INCONCLUSIVE_CONTINUE"
    return out


def score_all(rows: list[dict]) -> dict:
    by = {a: [r for r in rows if r["arm"] == a] for a in ALL_ARMS}
    a1 = score_arm1(by[ARM_BASE1], by[ARM_1], SEED + 100)
    c = score_c(by[ARM_C], SEED + 300)
    a1f = score_paired(by[ARM_A1], SEED + 320)
    a2 = score_paired(by[ARM_A2], SEED + 340)
    a3 = score_paired(by[ARM_A3], SEED + 360)
    b1 = score_paired(by[ARM_B1], SEED + 380)
    g = a1["bands"].get("ge80", {})
    tests = [
        ("arm1_beat_B1", g.get("p_beat_B1_gid")), ("arm1_roi", g.get("p_roi_gid")),
        ("A2_beat_B1", a2.get("p_beat_B1_gid")), ("A2_roi", a2.get("p_roi_gid")),
        ("A2_roi_lift", a2.get("p_paired_roi_lift_gid")), ("A2_paired_bust", a2.get("p_paired_bust_gid")),
        ("A3_beat_B1", a3.get("p_beat_B1_gid")), ("A3_roi", a3.get("p_roi_gid")),
        ("A3_roi_lift", a3.get("p_paired_roi_lift_gid")), ("A3_paired_bust", a3.get("p_paired_bust_gid")),
    ]
    q, h = bh_holm([t[1] for t in tests])
    mult = {k: {"p_gid": r5(p), "q_bh": r5(qq), "p_holm": r5(hh)} for (k, p), qq, hh in zip(tests, q, h)}
    qmap = {k: v["q_bh"] for k, v in mult.items()}
    decisions = {
        ARM_1: decide_arm1(g, qmap),
        ARM_A2: decide_arm2(a2, qmap, "A2"),
        ARM_A3: decide_arm2(a3, qmap, "A3"),
    }
    nights = sorted({r["slate_date_et"] for r in rows})
    return {
        "n_rows_logged": len(rows),
        "slate_dates_et": nights,
        "arms": {
            ARM_BASE1: {"n_legs": len(by[ARM_BASE1]), "n_nights": len({r["slate_date_et"] for r in by[ARM_BASE1]})},
            ARM_1: a1,
            ARM_C: c,
            ARM_A1: a1f,
            ARM_A2: a2,
            ARM_A3: a3,
            ARM_B1: dict(b1, note="DIAGNOSTIC ONLY - NO N+1 real-ask pricing trap; never a candidate"),
        },
        "multiplicity_bh_holm": mult,
        "decisions": decisions,
    }


# ---------------------------------------------------------------------------
# IO
# ---------------------------------------------------------------------------
def prereg_status() -> dict:
    st = {"prereg_sha256": None, "prereg_frozen_sha256": None, "prereg_intact": None}
    if PREREG.exists():
        st["prereg_sha256"] = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    if PREREG_SHA.exists():
        st["prereg_frozen_sha256"] = PREREG_SHA.read_text().split()[0]
    if st["prereg_sha256"] and st["prereg_frozen_sha256"]:
        st["prereg_intact"] = st["prereg_sha256"] == st["prereg_frozen_sha256"]
    return st


def read_logged() -> tuple[list[dict], set]:
    rows, keys = [], set()
    if PICKS.exists():
        with open(PICKS) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                rows.append(r)
                keys.add(dedup_key(r))
    return rows, keys


def atomic_write_json(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=1, sort_keys=False)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser(description="CoS-065 prospective shadow-freeze logger (paper-only)")
    ap.add_argument("--dry-run", action="store_true", help="print summary to stdout; write nothing")
    ap.add_argument("--date", default=None, help="score a single ET slate date (dry-run verification)")
    ap.add_argument("--start-date", default=PROSPECTIVE_START, help="first ET slate date to log (default 2026-12-24)")
    args = ap.parse_args()

    if args.start_date < PROSPECTIVE_START and not args.dry_run:
        sys.exit(f"REFUSED: --start-date {args.start_date} < {PROSPECTIVE_START} would log pre-prospective rows.")
    if not args.dry_run and args.date is not None and args.date < PROSPECTIVE_START:
        sys.exit(f"REFUSED: --date {args.date} < {PROSPECTIVE_START} is only allowed with --dry-run.")

    pst = prereg_status()
    if pst["prereg_intact"] is False:
        log("WARNING: PREREG.md digest does not match PREREG.sha256 -- spec changed after freeze!")

    all_p, box_et, gid_nn_to_pid, name_to_pid = load_history()
    phist = CausalPlayerHistory(all_p)
    del all_p
    gc.collect()

    if args.dry_run and args.date:
        df = build_panel(box_et, name_to_pid, {args.date}, None)
    elif args.dry_run:
        df = build_panel(box_et, name_to_pid, None, args.start_date)
    else:
        df = build_panel(box_et, name_to_pid, None, max(args.start_date, PROSPECTIVE_START))
    del box_et
    gc.collect()

    f = causal_features(df, phist)
    raw = build_arms(df, f)
    rows, raw_counts = dedup_rows(raw)
    panel_info = {
        "panel_played_settled_legs": int(len(df)),
        "panel_dates_et": sorted(df["date"].unique().tolist()) if len(df) else [],
        "raw_selection_counts_before_dedup": raw_counts,
        "dedup_counts": {a: sum(1 for r in rows if r["arm"] == a) for a in ALL_ARMS},
    }

    if args.dry_run:
        summ = score_all(rows)
        out = {"mode": "dry-run (nothing written)", "date": args.date, "start_date": args.start_date,
               "prereg": pst, "panel": panel_info, "summary": summ, "peak_rss_mb": None}
        out["peak_rss_mb"] = round(rss_mb(), 1)
        print(json.dumps(out, indent=1))
        return

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    lock_fh = open(LOG_DIR / ".shadow_logger.lock", "w")
    fcntl.flock(lock_fh, fcntl.LOCK_EX)
    existing, keys = read_logged()
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    new = []
    for r in rows:
        if r["slate_date_et"] < PROSPECTIVE_START:
            continue
        if dedup_key(r) in keys:
            continue
        r = dict(r)
        r["logged_at"] = now
        r["prereg_sha256"] = pst["prereg_sha256"]
        new.append(r)
        keys.add(dedup_key(r))
    if new:
        with open(PICKS, "a") as fh:  # append-only
            for r in new:
                fh.write(json.dumps(r, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    allrows, _ = read_logged()
    allrows = [r for r in allrows if r["slate_date_et"] >= PROSPECTIVE_START]
    summ = score_all(allrows)
    summ_out = {
        "generated_at": now, "mode": "append-only prospective", "prospective_start_et": PROSPECTIVE_START,
        "min_gate": {"nights": MIN_NIGHTS, "legs_per_arm": MIN_LEGS},
        "seed": SEED, "bootstrap_B": B, "fee": "ceil(7*ask*(1-ask))/100 taker",
        "new_rows_appended": len(new), "prereg": pst, "panel_this_run": panel_info,
        "summary": summ, "peak_rss_mb": round(rss_mb(), 1),
        "warning_no_nplus1_trap": "Pushing NO to N+1 averaged 95.79c ask + 1c ceil fee -> -3.24% ROI (n=930), worse than baseline NO -2.70%. Not a fix.",
    }
    atomic_write_json(SUMMARY, summ_out)
    fcntl.flock(lock_fh, fcntl.LOCK_UN)
    print(json.dumps({"new_rows_appended": len(new), "total_rows": len(allrows),
                      "decisions": summ["decisions"], "peak_rss_mb": summ_out["peak_rss_mb"]}, indent=1))


if __name__ == "__main__":
    main()
