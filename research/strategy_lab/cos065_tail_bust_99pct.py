#!/usr/bin/env python3
"""
CoS-065 Track 3: Preregistered Tail-Bust Exclusion Rules & Empirical 99%+ Leg Filters (YES & NO).
Spec: research/strategy_lab/cos065_tail_bust_99pct_spec.md
Strict CoS-064 guardrails:
  1. NO synthetic-ask ROI claims from fs_parlay_legs.parquet (hit/bust/calibration/CIs ONLY).
  2. Full multi-date Dec-2026 real-Kalshi panel (quote_time_log + results.jsonl + ET nba_box),
     explicitly dropping scalar/void_scalar & DNP legs, excluding 11-28/11-29.
  3. Empirical maker fill-conditional adverse-selection simulation on shadow_quotes.db (?mode=ro).
  4. Exact & ceil Kalshi fees, game/date-clustered 95% CIs (B=2000), BH FDR & Holm across N_cells=120.
Read-only on all files/DBs. Zero live wiring.
"""
from __future__ import annotations

import gc
import glob
import hashlib
import json
import math
import os
import re
import resource
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

REPO = Path("/workspace/master-betting")
OUT_JSON = REPO / "research/strategy_lab/cos065_tail_bust_99pct.json"
SPEC_PATH = REPO / "research/strategy_lab/cos065_tail_bust_99pct_spec.md"

SEED = 20261223
B = 2000
ET = ZoneInfo("America/New_York")
PT = ZoneInfo("America/Los_Angeles")
BAD_MMDD = ("11-28", "11-29")
SPREAD_MAX = 0.05
STATS = ("pts", "reb", "ast", "tpm")

SERIES_TO_STAT = {
    "KXNBAPTS": "pts", "KXNBAPTSPROT": "pts",
    "KXNBAREB": "reb", "KXNBAREBPROT": "reb",
    "KXNBAAST": "ast", "KXNBAASTPROT": "ast",
    "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm",
}

T0 = time.time()


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s | RSS {rss_mb():5.1f}MB] {msg}", flush=True)


def norm_name(s: str) -> str:
    s = str(s or "").lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def logit(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def fee_taker_exact(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return 0.07 * p * (1.0 - p)


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def fee_maker_exact(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return 0.0175 * p * (1.0 - p)


def fee_maker_ceil(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return np.ceil(1.75 * p * (1.0 - p) - 1e-12) / 100.0


def wilson_ci(k: int, n: int, z: float = 1.959963984540054):
    if n <= 0:
        return [None, None]
    phat = k / n
    denom = 1.0 + z * z / n
    center = (phat + z * z / (2.0 * n)) / denom
    half = (z / denom) * math.sqrt((phat * (1.0 - phat) / n) + (z * z / (4.0 * n * n)))
    return [float(max(0.0, center - half)), float(min(1.0, center + half))]


def bh_holm(pvals):
    m = len(pvals)
    bh = [None] * m
    holm = [None] * m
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


def cluster_boot_mean(vals, clusters, seed, Bn=B):
    vals = np.asarray(vals, dtype=np.float64)
    if len(vals) == 0:
        return {"mean": None, "ci95": [None, None], "n_clusters": 0}
    est = float(vals.mean())
    _, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    C = int(inv.max()) + 1
    if C < 2:
        return {"mean": est, "ci95": [est, est], "n_clusters": C}
    sums = np.bincount(inv, weights=vals, minlength=C)
    cnts = np.bincount(inv, minlength=C).astype(np.float64)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn).astype(np.float64)
    draws = (W @ sums) / np.maximum(W @ cnts, 1.0)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"mean": est, "ci95": [float(lo), float(hi)], "n_clusters": C}


def cluster_boot_rate_lift(y, keep_mask, clusters, seed, Bn=B):
    """Paired cluster-bootstrap test of H1: E[y | keep] > E[y | all]."""
    y = np.asarray(y, dtype=np.float64)
    keep = np.asarray(keep_mask, dtype=bool)
    n_all = len(y)
    n_kept = int(keep.sum())
    if n_all == 0 or n_kept == 0:
        return {"delta": None, "ci95": [None, None], "p_raw": None, "n_clusters": 0}
    est = float(y[keep].mean() - y.mean())
    _, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    C = int(inv.max()) + 1
    if C < 2:
        return {"delta": est, "ci95": [est, est], "p_raw": 1.0, "n_clusters": C}
    s_all = np.bincount(inv, weights=y, minlength=C)
    c_all = np.bincount(inv, minlength=C).astype(np.float64)
    s_k = np.bincount(inv, weights=np.where(keep, y, 0.0), minlength=C)
    c_k = np.bincount(inv, weights=keep.astype(np.float64), minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn).astype(np.float64)
    num_k = W @ s_k
    den_k = W @ c_k
    valid = den_k > 0
    if not valid.any():
        return {"delta": est, "ci95": [None, None], "p_raw": 1.0, "n_clusters": C}
    draws = (num_k[valid] / den_k[valid]) - ((W[valid] @ s_all) / np.maximum(W[valid] @ c_all, 1.0))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_raw = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return {"delta": est, "ci95": [float(lo), float(hi)], "p_raw": p_raw, "n_clusters": C}


def cluster_boot_roi(y, cost, trade, clusters, seed, Bn=B):
    trade = np.asarray(trade, dtype=bool)
    n_tr = int(trade.sum())
    if n_tr == 0:
        return {"n_traded": 0, "roi": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0, "win_rate": None, "avg_cost": None}
    y_m = np.asarray(y, dtype=np.float64)[trade]
    c_m = np.asarray(cost, dtype=np.float64)[trade]
    prof = y_m - c_m
    roi = float(prof.sum() / c_m.sum())
    _, inv = np.unique(np.asarray(clusters, dtype=str)[trade], return_inverse=True)
    C = int(inv.max()) + 1
    if C < 2:
        return {
            "n_traded": n_tr, "roi": roi, "ci95": [roi, roi], "p_le0": 1.0,
            "n_clusters": C, "win_rate": float(y_m.mean()), "avg_cost": float(c_m.mean()),
        }
    sums = np.bincount(inv, weights=prof, minlength=C)
    caps = np.bincount(inv, weights=c_m, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn).astype(np.float64)
    draws = (W @ sums) / np.maximum(W @ caps, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
    return {
        "n_traded": n_tr, "roi": roi, "ci95": [float(lo), float(hi)], "p_le0": p_le0,
        "n_clusters": C, "win_rate": float(y_m.mean()), "avg_cost": float(c_m.mean()),
    }


# ---------------------------------------------------------------------------
# 1. Load & Prepare Historical Multi-Season NBA Panel (NO synthetic-ask ROI!)
# ---------------------------------------------------------------------------
def load_hist_nba():
    cols = [
        "sport", "season", "date", "gid", "market", "side", "line", "fair", "hit",
        "price_source", "f_mean", "f_sd", "f_min_mean", "f_min_sd",
        "f_pct_min24", "f_blowout", "f_n_prior",
    ]
    df = pd.read_parquet(REPO / "research/freebuff_runs/fs_parlay_legs.parquet", columns=cols)
    df = df[df["sport"] == "NBA"].copy()
    df["date"] = df["date"].astype(str).str[:10]
    df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    df["stat"] = df["market"].astype(str)
    df["side_yes"] = (df["side"].astype(str).str.upper() == "YES").astype(int)
    df["y"] = pd.to_numeric(df["hit"], errors="coerce")
    df["p_ref"] = pd.to_numeric(df["fair"], errors="coerce")
    df["prior_mean"] = pd.to_numeric(df["f_mean"], errors="coerce")
    df["prior_sd"] = pd.to_numeric(df["f_sd"], errors="coerce")
    df["prior_min_mean"] = pd.to_numeric(df["f_min_mean"], errors="coerce")
    df["prior_min_sd"] = pd.to_numeric(df["f_min_sd"], errors="coerce")
    df["prior_role_rate"] = pd.to_numeric(df["f_pct_min24"], errors="coerce")
    df["abs_spread"] = pd.to_numeric(df["f_blowout"], errors="coerce").abs()
    df["prior_n"] = pd.to_numeric(df["f_n_prior"], errors="coerce")
    req = ["y", "p_ref", "line", "prior_mean", "prior_sd", "prior_min_mean", "prior_min_sd", "prior_role_rate", "abs_spread", "prior_n"]
    df = df.dropna(subset=req).reset_index(drop=True)
    df["y"] = df["y"].astype(int)
    log(f"Loaded Historical NBA: n={len(df):,}, seasons={df['season'].value_counts().sort_index().to_dict()}")
    return df


# ---------------------------------------------------------------------------
# 2. Parse Dec-2026 NBA Box Scores (ET Date) & Build Strictly Causal Priors
# ---------------------------------------------------------------------------
def parse_box_et_and_priors():
    rows = []
    team_rows = []
    for p in sorted(glob.glob(str(REPO / "data/raw/nba_box/*.json"))):
        try:
            d = json.load(open(p))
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
        score = {}
        for c in comps:
            abbr = c.get("abbr")
            score[abbr] = float(c.get("score", 0) or 0)
            if c.get("homeAway") == "home":
                home = abbr
            else:
                away = abbr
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
                opp = others[0] if others else None
                is_home = 0
            tmargin = score.get(team, 0.0) - score.get(opp, 0.0) if (team in score and opp in score) else np.nan
            team_rows.append({"gid": gid, "date": date_et, "team": team, "opp": opp, "home": is_home, "margin": tmargin})
            for st in tobj.get("statistics", []):
                names = st.get("names", [])
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []):
                    ath = a.get("athlete", {})
                    nm = ath.get("displayName", "")
                    nk = norm_name(nm)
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
                    pts = num(gv("PTS", "points"))
                    reb = num(gv("REB", "rebounds"))
                    ast = num(gv("AST", "assists"))
                    tp = gv("3PT")
                    tpm = np.nan
                    if tp is not None:
                        try:
                            tpm = float(str(tp).split("-")[0])
                        except Exception:
                            tpm = np.nan
                    dnp = int(bool(a.get("didNotPlay")))
                    starter = int(bool(a.get("starter")))
                    rows.append({
                        "gid": gid, "date": date_et, "name_norm": nk, "player": nm,
                        "team": team, "opp": opp, "home": is_home,
                        "starter": starter, "dnp": dnp,
                        "min": mins, "pts": pts, "reb": reb, "ast": ast, "tpm": tpm,
                    })
    box = pd.DataFrame(rows)
    tbox = pd.DataFrame(team_rows).drop_duplicates(["gid", "team"]).sort_values(["team", "date", "gid"]).reset_index(drop=True)

    # Strictly causal team net rating prior -> pregame spread proxy
    tbox["prior_rating"] = tbox.groupby("team")["margin"].transform(lambda s: s.expanding().mean().shift(1)).fillna(0.0)
    team_prior = tbox[["date", "team", "prior_rating"]].drop_duplicates(["date", "team"])

    # Strictly causal player priors (played games only, .shift(1))
    played = box[(box["dnp"] == 0) & (box["min"] > 0)].sort_values(["name_norm", "date", "gid"]).copy()
    g = played.groupby("name_norm", sort=False)
    played["prior_n"] = g.cumcount().astype(float)
    played["prior_min_mean"] = g["min"].transform(lambda s: s.expanding().mean().shift(1))
    played["prior_min_sd"] = g["min"].transform(lambda s: s.expanding().std(ddof=0).shift(1))
    played["prior_starter_rate"] = g["starter"].transform(lambda s: s.expanding().mean().shift(1))
    for st in STATS:
        played[f"prior_mean_{st}"] = g[st].transform(lambda s: s.expanding().mean().shift(1))
        played[f"prior_sd_{st}"] = g[st].transform(lambda s: s.expanding().std(ddof=0).shift(1))

    # Attach opponent prior rating for abs_spread proxy
    played = played.merge(team_prior, on=["date", "team"], how="left")
    played = played.merge(team_prior.rename(columns={"team": "opp", "prior_rating": "opp_prior_rating"}), on=["date", "opp"], how="left")
    pr = played["prior_rating"].fillna(0.0).to_numpy()
    opr = played["opp_prior_rating"].fillna(0.0).to_numpy()
    home = played["home"].fillna(0).to_numpy()
    h_rat = np.where(home == 1, pr, opr)
    a_rat = np.where(home == 1, opr, pr)
    sp_home = (h_rat - a_rat) + 2.5
    played["abs_spread"] = np.abs(sp_home)

    log(f"Parsed nba_box (ET): {len(box):,} player-game rows, {box['gid'].nunique()} games, dates {box['date'].min()}..{box['date'].max()}")
    return box, played


# ---------------------------------------------------------------------------
# 3. Load Dec-2026 Real-Kalshi Panel (quote_time_log + results.jsonl)
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    n_scalar = 0
    with open(REPO / "research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            ser = t.split("-")[0]
            if ser not in SERIES_TO_STAT:
                continue
            r = str(d.get("result", "")).lower()
            if r in ("yes", "no"):
                res[t] = 1 if r == "yes" else 0
            elif "scalar" in r:
                n_scalar += 1
    log(f"Loaded results.jsonl NBA binary outcomes: {len(res):,} (explicitly dropped {n_scalar} scalar/void_scalar)")
    return res, n_scalar


def build_f3_qtl(played_priors, res_map):
    prior_key = {}
    for r in played_priors.itertuples(index=False):
        prior_key[(r.date, r.name_norm)] = r

    snaps = sorted(glob.glob(str(REPO / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = [
        "ticker", "series", "game_date_pt", "minutes_to_tip", "pregame",
        "player", "line", "side", "bid", "ask", "proj_minutes", "injury_status",
    ]
    best = {}
    n_files = 0
    for p in snaps:
        try:
            s = pd.read_parquet(p, columns=cols)
        except Exception:
            continue
        n_files += 1
        s = s[s["series"].isin(SERIES_TO_STAT.keys()) & (s["pregame"] == True)]
        if len(s) == 0:
            continue
        s = s[s["ticker"].isin(res_map)]
        if len(s) == 0:
            continue
        mtt = pd.to_numeric(s["minutes_to_tip"], errors="coerce")
        ask = pd.to_numeric(s["ask"], errors="coerce")
        bid = pd.to_numeric(s["bid"], errors="coerce")
        sp = ask - bid
        ok = (mtt >= 5.0) & (ask >= 0.01) & (ask <= 0.99) & (bid >= 0.01) & (bid <= 0.99) & (sp >= 0.0) & (sp <= SPREAD_MAX + 1e-9)
        s = s[ok]
        if len(s) == 0:
            continue
        for r in s.itertuples(index=False):
            side_l = str(r.side).lower()
            key = (r.ticker, side_l)
            cur = best.get(key)
            if cur is None or float(r.minutes_to_tip) < cur[0]:
                pm = float(r.proj_minutes) if pd.notna(r.proj_minutes) else np.nan
                inj = str(r.injury_status) if pd.notna(r.injury_status) else "Not listed"
                best[key] = (
                    float(r.minutes_to_tip), str(r.game_date_pt)[:10], r.series,
                    r.player, float(r.line), side_l, float(r.bid), float(r.ask), pm, inj
                )

    recs = []
    for (ticker, side), (mtt, gdate, ser, player, line_val, s_str, bid, ask, pm, inj) in best.items():
        if side not in ("yes", "no"):
            continue
        if gdate[5:10] in BAD_MMDD:
            continue
        nk = norm_name(player)
        pr = prior_key.get((gdate, nk))
        if pr is None:
            continue
        st = SERIES_TO_STAT[ser]
        p_mean = getattr(pr, f"prior_mean_{st}")
        p_sd = getattr(pr, f"prior_sd_{st}")
        if not (np.isfinite(p_mean) and np.isfinite(p_sd) and np.isfinite(pr.prior_min_mean) and np.isfinite(pr.prior_min_sd)):
            continue
        y_yes = res_map[ticker]
        y = y_yes if side == "yes" else (1 - y_yes)
        recs.append({
            "ticker": ticker, "date": gdate, "gid": str(pr.gid), "player": player, "team": pr.team,
            "stat": st, "line": line_val, "side_yes": int(side == "yes"), "y": int(y),
            "bid": bid, "ask": ask, "p_ref": ask, "fair": float(np.clip((ask + bid) / 2.0, 0.005, 0.995)),
            "spread": ask - bid, "minutes_to_tip": mtt,
            "prior_mean": float(p_mean), "prior_sd": float(max(p_sd, 0.1)),
            "prior_min_mean": float(pr.prior_min_mean), "prior_min_sd": float(pr.prior_min_sd),
            "prior_role_rate": float(pr.prior_starter_rate), "prior_n": float(pr.prior_n),
            "abs_spread": float(pr.abs_spread),
            "proj_minutes": pm, "injury_status": inj,
        })
    df = pd.DataFrame(recs).sort_values(["date", "gid", "ticker", "side_yes"]).reset_index(drop=True)
    log(f"Built F3 Real-Kalshi QTL: {len(df):,} liquid settled legs across {df['date'].nunique()} dates ({df['date'].min()}..{df['date'].max()}), {df['gid'].nunique()} games (scanned {n_files} snaps)")
    return df


# ---------------------------------------------------------------------------
# 4. Preregistered Rules & Walk-Forward Logistic Classifier
# ---------------------------------------------------------------------------
def compute_exclusions(df: pd.DataFrame, is_f3: bool) -> dict[str, np.ndarray]:
    """Return boolean masks where True == EXCLUDED by the rule (side-specific)."""
    st = df["stat"].astype(str).to_numpy()
    line = df["line"].to_numpy(dtype=np.float64)
    sy = df["side_yes"].to_numpy(dtype=int) == 1
    pm = df["prior_mean"].to_numpy(dtype=np.float64)
    ps = df["prior_sd"].to_numpy(dtype=np.float64)
    mm = df["prior_min_mean"].to_numpy(dtype=np.float64)
    ms = df["prior_min_sd"].to_numpy(dtype=np.float64)
    rr = df["prior_role_rate"].to_numpy(dtype=np.float64)
    pn = df["prior_n"].to_numpy(dtype=np.float64)
    asp = df["abs_spread"].to_numpy(dtype=np.float64)

    denom_m = np.maximum(pm, 0.5)
    denom_s = np.maximum(ps, 0.5)

    # R1: Low-count discrete stat variance
    r1_no = ((st == "ast") & (line <= 3.5)) | ((st == "tpm") & (line <= 1.5)) | ((st == "reb") & (line <= 3.5))
    r1_yes = np.isin(st, ["ast", "tpm"]) & ((ps / denom_m) >= 0.65)
    r1 = np.where(sy, r1_yes, r1_no)

    # R2: Usage / role-flip / teammate-out spike
    r2_base = (ms >= 6.5) | ((rr >= 0.15) & (rr <= 0.85)) | (pn < 10.0)
    if is_f3 and "proj_minutes" in df.columns:
        proj_m = df["proj_minutes"].to_numpy(dtype=np.float64)
        inj = df["injury_status"].fillna("Not listed").astype(str).to_numpy()
        dm = proj_m - mm
        r2_no_extra = np.isfinite(dm) & (dm >= 3.5)
        r2_yes_extra = (np.isfinite(dm) & (dm <= -3.5)) | (~np.isin(inj, ["Not listed", "", "None", "nan"]))
        r2 = np.where(sy, r2_base | r2_yes_extra, r2_base | r2_no_extra)
    else:
        r2 = r2_base

    # R3: OT / blowout risk
    r3_no = (asp <= 3.5) | ((asp >= 10.5) & (mm < 24.0))
    r3_yes = asp >= 9.5
    r3 = np.where(sy, r3_yes, r3_no)

    # R4: Overdispersion / thin cushion
    r4_no = ((ps * ps / denom_m) >= 1.8) | (((line - pm) / denom_s) < 1.5)
    r4_yes = (((pm - line) / denom_s) < 1.2) | (mm < 24.0)
    r4 = np.where(sy, r4_yes, r4_no)

    return {
        "R1_LOW_COUNT": r1,
        "R2_USAGE_ROLE": r2,
        "R3_OT_BLOWOUT": r3,
        "R4_OVERDISP_CUSHION": r4,
        "R5_CORE": r1 | r2,
        "R5_COMPOSITE": r1 | r2 | r3 | r4,
    }


def build_classifier_X(df: pd.DataFrame) -> np.ndarray:
    st = df["stat"].astype(str).to_numpy()
    line = df["line"].to_numpy(dtype=np.float64)
    sy = df["side_yes"].to_numpy(dtype=int) == 1
    pm = df["prior_mean"].to_numpy(dtype=np.float64)
    ps = df["prior_sd"].to_numpy(dtype=np.float64)
    mm = df["prior_min_mean"].to_numpy(dtype=np.float64)
    ms = df["prior_min_sd"].to_numpy(dtype=np.float64)
    rr = df["prior_role_rate"].to_numpy(dtype=np.float64)
    asp = df["abs_spread"].to_numpy(dtype=np.float64)
    pref = df["p_ref"].to_numpy(dtype=np.float64)

    z_cush = np.where(sy, (pm - line) / np.maximum(ps, 0.5), (line - pm) / np.maximum(ps, 0.5))
    cv = ps / np.maximum(pm, 0.5)
    overdisp = (ps * ps) / np.maximum(pm, 0.5)
    is_low = (((st == "ast") & (line <= 3.5)) | ((st == "tpm") & (line <= 1.5)) | ((st == "reb") & (line <= 3.5))).astype(float)
    X = np.column_stack([
        logit(pref),
        np.clip(z_cush, -10, 15),
        np.clip(cv, 0, 10),
        np.clip(overdisp, 0, 20),
        mm,
        ms,
        rr,
        asp,
        is_low,
        (st == "pts").astype(float),
        (st == "reb").astype(float),
        (st == "ast").astype(float),
    ])
    return np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)


def fit_predict_logit(train_df: pd.DataFrame, test_df: pd.DataFrame, side_yes: int) -> np.ndarray:
    tr = train_df[train_df["side_yes"] == side_yes]
    te = test_df[test_df["side_yes"] == side_yes]
    if len(tr) < 100 or len(te) == 0:
        return np.full(len(te), np.nan)
    Xtr = build_classifier_X(tr)
    ytr = tr["y"].to_numpy(dtype=int)
    Xte = build_classifier_X(te)
    scaler = StandardScaler()
    Xtr_s = scaler.fit_transform(Xtr)
    Xte_s = scaler.transform(Xte)
    clf = LogisticRegression(C=0.5, max_iter=300, random_state=SEED)
    clf.fit(Xtr_s, ytr)
    return clf.predict_proba(Xte_s)[:, 1]


def eval_filter_99_stats(sub: pd.DataFrame, mask: np.ndarray, is_f3: bool, seed_base: int, base_hit_95: float | None = None):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "n_games": 0, "n_dates": 0, "hit_rate": None, "bust_rate": None, "wilson_ci95": [None, None], "gid_ci95": [None, None], "date_ci95": [None, None]}
    d = sub.loc[mask]
    y = d["y"].to_numpy(dtype=np.float64)
    k = int(y.sum())
    hr = float(k / n)
    wci = wilson_ci(k, n)
    g_boot = cluster_boot_mean(y, d["gid"].astype(str).to_numpy(), seed_base + 1)
    d_boot = cluster_boot_mean(y, d["date"].astype(str).to_numpy(), seed_base + 2)
    res = {
        "n": n,
        "n_wins": k,
        "n_busts": n - k,
        "n_games": int(d["gid"].nunique()),
        "n_dates": int(d["date"].nunique()),
        "hit_rate": hr,
        "bust_rate": 1.0 - hr,
        "avg_p_ref": float(d["p_ref"].mean()),
        "cal_edge_pp": float((hr - d["p_ref"].mean()) * 100.0),
        "wilson_ci95": wci,
        "gid_ci95": g_boot["ci95"],
        "date_ci95": d_boot["ci95"],
        "passes_99_point": bool(hr >= 0.990),
        "passes_99_wilson_lo": bool(wci[0] is not None and wci[0] >= 0.990),
        "passes_99_gid_lo": bool(g_boot["ci95"][0] is not None and g_boot["ci95"][0] >= 0.990),
    }
    if base_hit_95 is not None:
        # One-sided cluster bootstrap p-value for H1: hit_rate > base_hit_95
        diff_arr = y - base_hit_95
        _, inv = np.unique(d["gid"].astype(str).to_numpy(), return_inverse=True)
        C = int(inv.max()) + 1
        if C >= 2:
            sums = np.bincount(inv, weights=diff_arr, minlength=C)
            cnts = np.bincount(inv, minlength=C).astype(np.float64)
            rng = np.random.default_rng(seed_base + 3)
            W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(np.float64)
            draws = (W @ sums) / np.maximum(W @ cnts, 1.0)
            res["p_gt_base95_gid"] = float((np.sum(draws <= 0.0) + 1) / (B + 1))
        else:
            res["p_gt_base95_gid"] = 1.0
    if is_f3:
        ask = d["ask"].to_numpy(dtype=np.float64)
        c_ex = ask + fee_taker_exact(ask)
        c_cl = ask + fee_taker_ceil(ask)
        ones = np.ones(n, dtype=bool)
        gids = d["gid"].astype(str).to_numpy()
        dates = d["date"].astype(str).to_numpy()
        res["taker_exact_gid"] = cluster_boot_roi(y, c_ex, ones, gids, seed_base + 11)
        res["taker_ceil_gid"] = cluster_boot_roi(y, c_cl, ones, gids, seed_base + 12)
        res["taker_ceil_date"] = cluster_boot_roi(y, c_cl, ones, dates, seed_base + 13)
    return res


# ---------------------------------------------------------------------------
# 5. Track 3: shadow_quotes.db (?mode=ro) Empirical Maker Adverse-Selection Sim
# ---------------------------------------------------------------------------
def run_shadow_maker_sim(played_priors, res_map):
    con = sqlite3.connect("file:research/line_movement/shadow_logger/shadow_quotes.db?mode=ro", uri=True, timeout=15.0)
    mt = pd.read_sql_query("""
        SELECT tid, ticker, series, tip_ts, night, title, strike
        FROM meta_ticker
        WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
    """, con)
    mt["y_yes"] = mt["ticker"].map(res_map)
    mt = mt[mt["y_yes"].notna() & mt["tip_ts"].notna()].copy()
    mt["y_yes"] = mt["y_yes"].astype(int)
    mt["player"] = mt["title"].map(lambda s: str(s or "").split(":")[0].strip())
    mt["name_norm"] = mt["player"].map(norm_name)
    mt["line"] = pd.to_numeric(mt["strike"], errors="coerce") - 0.5

    prior_key = {(r.date, r.name_norm): r for r in played_priors.itertuples(index=False)}
    matched = []
    for r in mt.itertuples(index=False):
        dt = str(r.night)[:10]
        if dt[5:10] in BAD_MMDD:
            continue
        pr = prior_key.get((dt, r.name_norm))
        if pr is None or not np.isfinite(r.line):
            continue
        st = SERIES_TO_STAT[r.series]
        p_mean = getattr(pr, f"prior_mean_{st}")
        p_sd = getattr(pr, f"prior_sd_{st}")
        if not (np.isfinite(p_mean) and np.isfinite(p_sd) and np.isfinite(pr.prior_min_mean) and np.isfinite(pr.prior_min_sd)):
            continue
        matched.append({
            "tid": int(r.tid), "ticker": r.ticker, "date": dt, "gid": str(pr.gid),
            "player": r.player, "team": pr.team, "stat": st, "line": float(r.line),
            "tip_ts": float(r.tip_ts), "y_yes": int(r.y_yes),
            "prior_mean": float(p_mean), "prior_sd": float(max(p_sd, 0.1)),
            "prior_min_mean": float(pr.prior_min_mean), "prior_min_sd": float(pr.prior_min_sd),
            "prior_role_rate": float(pr.prior_starter_rate), "prior_n": float(pr.prior_n),
            "abs_spread": float(pr.abs_spread),
        })
    meta_df = pd.DataFrame(matched)
    horizons = [60, 30]
    h_recs = {h: [] for h in horizons}

    log(f"Shadow meta matched: {len(meta_df)} tickers across {meta_df['date'].nunique()} nights")
    for night, grp in meta_df.groupby("date"):
        log(f"  querying shadow night {night} ({len(grp)} tids)...")
        t_list = grp["tid"].tolist()
        ph = ",".join("?" for _ in t_list)
        qdf = pd.read_sql_query(f"""
            SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask
            FROM kalshi_quotes
            WHERE tid IN ({ph})
              AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
              AND no_bid IS NOT NULL AND no_ask IS NOT NULL
            ORDER BY tid, ts
        """, con, params=t_list)
        if len(qdf) == 0:
            continue
        rmap = {r.tid: r for r in grp.itertuples(index=False)}
        for tid, qg in qdf.groupby("tid", sort=False):
            r = rmap[tid]
            qg = qg[qg["ts"] < r.tip_ts]
            if len(qg) < 2:
                continue
            ts_arr = qg["ts"].to_numpy(dtype=np.float64)
            yb = qg["yes_bid"].to_numpy(dtype=np.float64)
            ya = qg["yes_ask"].to_numpy(dtype=np.float64)
            nb = qg["no_bid"].to_numpy(dtype=np.float64)
            na = qg["no_ask"].to_numpy(dtype=np.float64)
            for h in horizons:
                target_ts = r.tip_ts - h * 60.0
                idx_c = np.where((ts_arr >= target_ts - 1800.0) & (ts_arr <= target_ts + 300.0))[0]
                if len(idx_c) == 0:
                    continue
                i0 = idx_c[np.argmin(np.abs(ts_arr[idx_c] - target_ts))]
                if i0 >= len(ts_arr) - 1:
                    continue
                fut_ya_min = float(np.nanmin(ya[i0 + 1:]))
                fut_na_min = float(np.nanmin(na[i0 + 1:]))
                for side_yes, b0, a0, fa_min, y_val in [
                    (1, yb[i0], ya[i0], fut_ya_min, r.y_yes),
                    (0, nb[i0], na[i0], fut_na_min, 1 - r.y_yes),
                ]:
                    sp0 = a0 - b0
                    if b0 < 0.01 or a0 > 0.99 or sp0 < 0.0 or sp0 > SPREAD_MAX + 1e-9:
                        continue
                    h_recs[h].append({
                        "date": r.date, "gid": r.gid, "player": r.player, "team": r.team,
                        "stat": r.stat, "line": r.line, "side_yes": side_yes, "y": int(y_val),
                        "bid": float(b0), "ask": float(a0), "p_ref": float(a0), "spread": float(sp0),
                        "fut_ask_min": fa_min,
                        "prior_mean": r.prior_mean, "prior_sd": r.prior_sd,
                        "prior_min_mean": r.prior_min_mean, "prior_min_sd": r.prior_min_sd,
                        "prior_role_rate": r.prior_role_rate, "prior_n": r.prior_n,
                        "abs_spread": r.abs_spread,
                    })
    con.close()

    sim_results = {}
    formal_maker_cells = []
    seed_i = 90000
    for h in horizons:
        hdf = pd.DataFrame(h_recs[h])
        if len(hdf) == 0:
            sim_results[f"T-{h}m"] = {"n": 0}
            continue
        excl = compute_exclusions(hdf, is_f3=False)
        y = hdf["y"].to_numpy(dtype=np.float64)
        bid = hdf["bid"].to_numpy(dtype=np.float64)
        ask = hdf["ask"].to_numpy(dtype=np.float64)
        fam = hdf["fut_ask_min"].to_numpy(dtype=np.float64)
        gids = hdf["gid"].astype(str).to_numpy()
        dates = hdf["date"].astype(str).to_numpy()
        sy = hdf["side_yes"].to_numpy(dtype=int)

        h_out = {
            "n_legs": int(len(hdf)),
            "n_dates": int(hdf["date"].nunique()),
            "n_games": int(hdf["gid"].nunique()),
            "date_min": str(hdf["date"].min()),
            "date_max": str(hdf["date"].max()),
            "too_short_flag": bool(hdf["date"].nunique() < 14),
            "cells": {},
        }
        for style, L in [
            ("passive_bid", np.clip(bid, 0.01, 0.99)),
            ("penny_bid_plus_1c", np.minimum(np.clip(bid + 0.01, 0.01, 0.99), np.maximum(0.01, ask - 0.01))),
        ]:
            c_ex = L + fee_maker_exact(L)
            c_cl = L + fee_maker_ceil(L)
            filled = fam <= (L + 1e-9)
            for side_name, side_val in [("NO", 0), ("YES", 1)]:
                s_mask = (sy == side_val) & (ask >= 0.85)
                for strat_name, keep_m in [
                    ("BASE", s_mask),
                    ("R5_CORE", s_mask & (~excl["R5_CORE"])),
                    ("R5_COMPOSITE", s_mask & (~excl["R5_COMPOSITE"])),
                ]:
                    seed_i += 10
                    n_post = int(keep_m.sum())
                    f_m = keep_m & filled
                    u_m = keep_m & (~filled)
                    n_fill = int(f_m.sum())
                    ey_all = float(y[keep_m].mean()) if n_post > 0 else None
                    ey_fill = float(y[f_m].mean()) if n_fill > 0 else None
                    ey_unf = float(y[u_m].mean()) if u_m.any() else None
                    adv_vs_all = float((ey_fill - ey_all) * 100.0) if (ey_fill is not None and ey_all is not None) else None
                    adv_vs_unf = float((ey_fill - ey_unf) * 100.0) if (ey_fill is not None and ey_unf is not None) else None

                    roi_ex_gid = cluster_boot_roi(y, c_ex, f_m, gids, seed_i + 1)
                    roi_cl_gid = cluster_boot_roi(y, c_cl, f_m, gids, seed_i + 2)
                    roi_cl_date = cluster_boot_roi(y, c_cl, f_m, dates, seed_i + 3)
                    naive_cl_gid = cluster_boot_roi(y, c_cl, keep_m, gids, seed_i + 4)

                    key = f"T-{h}m|{style}|{side_name}|{strat_name}|ask>=0.85"
                    rec = {
                        "n_posted": n_post,
                        "n_filled": n_fill,
                        "fill_rate": float(n_fill / n_post) if n_post > 0 else None,
                        "E_y_all": ey_all,
                        "E_y_filled": ey_fill,
                        "E_y_unfilled": ey_unf,
                        "adverse_gap_vs_all_pp": adv_vs_all,
                        "adverse_gap_vs_unfilled_pp": adv_vs_unf,
                        "naive_100pct_maker_ceil_gid": naive_cl_gid,
                        "fill_cond_maker_exact_gid": roi_ex_gid,
                        "fill_cond_maker_ceil_gid": roi_cl_gid,
                        "fill_cond_maker_ceil_date": roi_cl_date,
                    }
                    h_out["cells"][key] = rec
                    formal_maker_cells.append({
                        "cell_id": f"T3|{key}",
                        "track": "Track3_Maker_AdverseSel",
                        "p_raw": roi_cl_gid["p_le0"],
                        "metric": "fill_cond_maker_ceil_roi",
                        "estimate": roi_cl_gid["roi"],
                        "n": n_fill,
                    })
        sim_results[f"T-{h}m"] = h_out
        log(f"Shadow Maker T-{h}m: {len(hdf):,} legs, {hdf['date'].nunique()} dates, {hdf['gid'].nunique()} games")
    return sim_results, formal_maker_cells


# ---------------------------------------------------------------------------
# Main Runner
# ---------------------------------------------------------------------------
def main():
    spec_sha = hashlib.sha256(SPEC_PATH.read_bytes()).hexdigest()
    log(f"Starting CoS-065 Track 3 | Spec SHA-256: {spec_sha}")

    hist_df = load_hist_nba()
    box_et, played_priors = parse_box_et_and_priors()
    res_map, n_scalar_dropped = load_results_map()
    f3_df = build_f3_qtl(played_priors, res_map)

    formal_cells = []

    # =======================================================================
    # TRACK 1A: Historical Multi-Season OOS (F1: 2024-25, F2: 2025-26, Pooled)
    # NO synthetic-ask ROI! Hit rate, bust rate, bust-reduction %, cal edge ONLY.
    # =======================================================================
    log("=== Running Track 1A: Historical Multi-Season OOS (F1+F2) ===")
    oos_hist = hist_df[hist_df["season"].isin(["2024-25", "2025-26"])].reset_index(drop=True)
    excl_hist = compute_exclusions(oos_hist, is_f3=False)
    track1_hist = {
        "panel_info": {
            "seasons": ["2024-25", "2025-26"],
            "date_min": str(oos_hist["date"].min()),
            "date_max": str(oos_hist["date"].max()),
            "n_days": int(oos_hist["date"].nunique()),
            "n_games": int(oos_hist["gid"].nunique()),
            "n_legs": int(len(oos_hist)),
            "note": "HIT/BUST/CALIBRATION ONLY — zero synthetic-ask ROI claims (CoS-064 Guardrail 1).",
        },
        "cells": {},
    }
    seed_i = 10000
    for side_name, side_val in [("NO", 0), ("YES", 1)]:
        for band in [0.85, 0.90, 0.93]:
            bmask = (oos_hist["side_yes"].to_numpy() == side_val) & (oos_hist["p_ref"].to_numpy() >= band)
            sub = oos_hist.loc[bmask].reset_index(drop=True)
            y = sub["y"].to_numpy(dtype=np.float64)
            pref = sub["p_ref"].to_numpy(dtype=np.float64)
            gids = sub["gid"].astype(str).to_numpy()
            dates = sub["date"].astype(str).to_numpy()
            base_hit = float(y.mean()) if len(y) else None
            base_bust = 1.0 - base_hit if base_hit is not None else None
            base_pref = float(pref.mean()) if len(y) else None
            for rname, ex_full in excl_hist.items():
                seed_i += 10
                keep = ~ex_full[bmask]
                n_kept = int(keep.sum())
                n_base = int(len(y))
                if n_kept > 0:
                    f_hit = float(y[keep].mean())
                    f_bust = 1.0 - f_hit
                    f_pref = float(pref[keep].mean())
                    bust_red = float(1.0 - (f_bust / base_bust)) if base_bust and base_bust > 0 else None
                    cal_lift_pp = float(((f_hit - f_pref) - (base_hit - base_pref)) * 100.0)
                    lift_g = cluster_boot_rate_lift(y, keep, gids, seed_i + 1)
                    lift_d = cluster_boot_rate_lift(y, keep, dates, seed_i + 2)
                else:
                    f_hit = f_bust = f_pref = bust_red = cal_lift_pp = None
                    lift_g = {"delta": None, "ci95": [None, None], "p_raw": None, "n_clusters": 0}
                    lift_d = {"delta": None, "ci95": [None, None], "p_raw": None, "n_clusters": 0}
                key = f"{side_name}|fair>={band:.2f}|{rname}"
                track1_hist["cells"][key] = {
                    "n_base": n_base, "n_kept": n_kept,
                    "retention_pct": round(100.0 * n_kept / n_base, 2) if n_base else 0.0,
                    "base_hit": base_hit, "base_bust": base_bust, "base_avg_fair": base_pref,
                    "filt_hit": f_hit, "filt_bust": f_bust, "filt_avg_fair": f_pref,
                    "bust_reduction_pct": round(bust_red * 100.0, 2) if bust_red is not None else None,
                    "delta_hit_pp": round(lift_g["delta"] * 100.0, 3) if lift_g["delta"] is not None else None,
                    "cal_edge_lift_pp": round(cal_lift_pp, 3) if cal_lift_pp is not None else None,
                    "lift_gid": lift_g, "lift_date": lift_d,
                }
                formal_cells.append({
                    "cell_id": f"T1A|{key}",
                    "track": "Track1A_Hist_BustExclusion",
                    "p_raw": lift_g["p_raw"],
                    "metric": "delta_hit_rate",
                    "estimate": lift_g["delta"],
                    "n": n_kept,
                })

    # =======================================================================
    # TRACK 1B: Dec-2026 Real-Kalshi Panel (F3: quote_time_log + results.jsonl)
    # =======================================================================
    log("=== Running Track 1B: Dec-2026 Real-Kalshi F3 ===")
    excl_f3 = compute_exclusions(f3_df, is_f3=True)
    track1_f3 = {
        "panel_info": {
            "date_min": str(f3_df["date"].min()),
            "date_max": str(f3_df["date"].max()),
            "n_days": int(f3_df["date"].nunique()),
            "too_short_flag": bool(f3_df["date"].nunique() < 14),
            "n_games": int(f3_df["gid"].nunique()),
            "n_legs": int(len(f3_df)),
            "scalar_settlements_dropped": int(n_scalar_dropped),
        },
        "baselines": {},
        "cells": {},
    }
    seed_i = 30000
    for side_name, side_val in [("NO", 0), ("YES", 1)]:
        for band in [0.85, 0.90]:
            bmask = (f3_df["side_yes"].to_numpy() == side_val) & (f3_df["ask"].to_numpy() >= band)
            sub = f3_df.loc[bmask].reset_index(drop=True)
            y = sub["y"].to_numpy(dtype=np.float64)
            ask = sub["ask"].to_numpy(dtype=np.float64)
            gids = sub["gid"].astype(str).to_numpy()
            dates = sub["date"].astype(str).to_numpy()
            c_ex = ask + fee_taker_exact(ask)
            c_cl = ask + fee_taker_ceil(ask)
            ones = np.ones(len(y), dtype=bool)
            base_hit = float(y.mean()) if len(y) else None
            base_bust = 1.0 - base_hit if base_hit is not None else None
            base_ask = float(ask.mean()) if len(y) else None
            bkey = f"{side_name}|ask>={band:.2f}"
            track1_f3["baselines"][bkey] = {
                "n": int(len(y)),
                "n_games": int(sub["gid"].nunique()),
                "n_dates": int(sub["date"].nunique()),
                "hit_rate": base_hit,
                "bust_rate": base_bust,
                "avg_ask": base_ask,
                "taker_exact_gid": cluster_boot_roi(y, c_ex, ones, gids, seed_i + 1),
                "taker_ceil_gid": cluster_boot_roi(y, c_cl, ones, gids, seed_i + 2),
                "taker_ceil_date": cluster_boot_roi(y, c_cl, ones, dates, seed_i + 3),
            }
            for rname, ex_full in excl_f3.items():
                seed_i += 20
                keep = ~ex_full[bmask]
                n_kept = int(keep.sum())
                n_base = int(len(y))
                if n_kept > 0:
                    f_hit = float(y[keep].mean())
                    f_bust = 1.0 - f_hit
                    f_ask = float(ask[keep].mean())
                    bust_red = float(1.0 - (f_bust / base_bust)) if base_bust and base_bust > 0 else None
                    cal_lift_pp = float(((f_hit - f_ask) - (base_hit - base_ask)) * 100.0)
                    lift_g = cluster_boot_rate_lift(y, keep, gids, seed_i + 1)
                    lift_d = cluster_boot_rate_lift(y, keep, dates, seed_i + 2)
                    roi_ex_g = cluster_boot_roi(y, c_ex, keep, gids, seed_i + 3)
                    roi_cl_g = cluster_boot_roi(y, c_cl, keep, gids, seed_i + 4)
                    roi_cl_d = cluster_boot_roi(y, c_cl, keep, dates, seed_i + 5)
                else:
                    f_hit = f_bust = f_ask = bust_red = cal_lift_pp = None
                    lift_g = {"delta": None, "ci95": [None, None], "p_raw": None, "n_clusters": 0}
                    lift_d = {"delta": None, "ci95": [None, None], "p_raw": None, "n_clusters": 0}
                    roi_ex_g = roi_cl_g = roi_cl_d = {"n_traded": 0, "roi": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0}
                key = f"{side_name}|ask>={band:.2f}|{rname}"
                track1_f3["cells"][key] = {
                    "n_base": n_base, "n_kept": n_kept,
                    "retention_pct": round(100.0 * n_kept / n_base, 2) if n_base else 0.0,
                    "base_hit": base_hit, "base_bust": base_bust, "base_avg_ask": base_ask,
                    "filt_hit": f_hit, "filt_bust": f_bust, "filt_avg_ask": f_ask,
                    "bust_reduction_pct": round(bust_red * 100.0, 2) if bust_red is not None else None,
                    "delta_hit_pp": round(lift_g["delta"] * 100.0, 3) if lift_g["delta"] is not None else None,
                    "cal_edge_lift_pp": round(cal_lift_pp, 3) if cal_lift_pp is not None else None,
                    "lift_gid": lift_g, "lift_date": lift_d,
                    "taker_exact_gid": roi_ex_g, "taker_ceil_gid": roi_cl_g, "taker_ceil_date": roi_cl_d,
                }
                formal_cells.append({
                    "cell_id": f"T1B_LIFT|{key}",
                    "track": "Track1B_F3_HitLift",
                    "p_raw": lift_g["p_raw"],
                    "metric": "delta_hit_rate",
                    "estimate": lift_g["delta"],
                    "n": n_kept,
                })
                formal_cells.append({
                    "cell_id": f"T1B_ROI|{key}",
                    "track": "Track1B_F3_TakerCeilROI",
                    "p_raw": roi_cl_g["p_le0"],
                    "metric": "taker_ceil_roi",
                    "estimate": roi_cl_g["roi"],
                    "n": n_kept,
                })

    # =======================================================================
    # TRACK 2: Empirical 99%+ Leg Filters (YES & NO) — Walk-Forward OOS + F3
    # =======================================================================
    log("=== Running Track 2: Empirical 99%+ Leg Filters (YES & NO) ===")
    # Strictly chronological walk-forward predictions for LOGIT_99
    phat_hist = np.full(len(oos_hist), np.nan)
    for fold_train, fold_test in [(["2023-24"], "2024-25"), (["2023-24", "2024-25"], "2025-26")]:
        tr_df = hist_df[hist_df["season"].isin(fold_train)]
        te_mask = (oos_hist["season"] == fold_test).to_numpy()
        te_df = oos_hist.loc[te_mask]
        for sv in (0, 1):
            preds = fit_predict_logit(tr_df, te_df, sv)
            sub_idx = np.where(te_mask & (oos_hist["side_yes"].to_numpy() == sv))[0]
            phat_hist[sub_idx] = preds

    phat_f3 = np.full(len(f3_df), np.nan)
    for sv in (0, 1):
        preds = fit_predict_logit(hist_df, f3_df, sv)
        sub_idx = np.where(f3_df["side_yes"].to_numpy() == sv)[0]
        phat_f3[sub_idx] = preds

    def build_f99_masks(df: pd.DataFrame, excl: dict, phat: np.ndarray) -> dict[str, np.ndarray]:
        st = df["stat"].astype(str).to_numpy()
        sy = df["side_yes"].to_numpy(dtype=int)
        pref = df["p_ref"].to_numpy(dtype=np.float64)
        line = df["line"].to_numpy(dtype=np.float64)
        pm = df["prior_mean"].to_numpy(dtype=np.float64)
        ps = df["prior_sd"].to_numpy(dtype=np.float64)
        mm = df["prior_min_mean"].to_numpy(dtype=np.float64)
        ms = df["prior_min_sd"].to_numpy(dtype=np.float64)
        rr = df["prior_role_rate"].to_numpy(dtype=np.float64)
        asp = df["abs_spread"].to_numpy(dtype=np.float64)
        pass_r1 = ~excl["R1_LOW_COUNT"]
        pass_r2 = ~excl["R2_USAGE_ROLE"]
        return {
            "F99_NO_EXTREME_PTS_ROLE": (sy == 0) & (st == "pts") & (pref >= 0.95) & (line >= 19.5) & (mm <= 28.0) & (((line - pm) / np.maximum(ps, 1.0)) >= 2.2) & pass_r2,
            "F99_NO_MULTI_STAT_SAFE": (sy == 0) & (pref >= 0.95) & pass_r1 & pass_r2 & (((line - pm) / np.maximum(ps, 0.5)) >= 2.0),
            "F99_NO_LOGIT_99": (sy == 0) & np.isfinite(phat) & (phat >= 0.990),
            "F99_YES_STAR_FLOOR_PTS": (sy == 1) & (st == "pts") & (pref >= 0.93) & (mm >= 32.0) & (ms <= 5.5) & (rr >= 0.90) & (asp <= 9.0) & (((pm - line) / np.maximum(ps, 1.0)) >= 1.8),
            "F99_YES_MULTI_STAT_SAFE": (sy == 1) & (pref >= 0.95) & (mm >= 30.0) & (ms <= 5.5) & (asp <= 9.0) & (((pm - line) / np.maximum(ps, 0.5)) >= 1.8) & pass_r2,
            "F99_YES_LOGIT_99": (sy == 1) & np.isfinite(phat) & (phat >= 0.990),
        }

    f99_hist_masks = build_f99_masks(oos_hist, excl_hist, phat_hist)
    f99_f3_masks = build_f99_masks(f3_df, excl_f3, phat_f3)

    # Baselines at >=0.95 on Hist OOS for formal comparison
    base95_hist = {
        0: float(oos_hist.loc[(oos_hist["side_yes"] == 0) & (oos_hist["p_ref"] >= 0.95), "y"].mean()),
        1: float(oos_hist.loc[(oos_hist["side_yes"] == 1) & (oos_hist["p_ref"] >= 0.95), "y"].mean()),
    }
    track2 = {"hist_base95_hit": {"NO": base95_hist[0], "YES": base95_hist[1]}, "hist_oos": {}, "hist_by_season": {}, "f3_real_kalshi": {}, "diagnostics": {}}
    seed_i = 60000
    for fname in f99_hist_masks.keys():
        seed_i += 30
        sv = 1 if "_YES_" in fname else 0
        h_res = eval_filter_99_stats(oos_hist, f99_hist_masks[fname], is_f3=False, seed_base=seed_i, base_hit_95=base95_hist[sv])
        f_res = eval_filter_99_stats(f3_df, f99_f3_masks[fname], is_f3=True, seed_base=seed_i + 15)
        track2["hist_oos"][fname] = h_res
        track2["f3_real_kalshi"][fname] = f_res
        # Season breakdown (F1 2024-25 vs F2 2025-26)
        by_s = {}
        for s_name in ["2024-25", "2025-26"]:
            sm = f99_hist_masks[fname] & (oos_hist["season"].to_numpy() == s_name)
            by_s[s_name] = eval_filter_99_stats(oos_hist, sm, is_f3=False, seed_base=seed_i + 5)
        track2["hist_by_season"][fname] = by_s

        formal_cells.append({
            "cell_id": f"T2_HIST|{fname}",
            "track": "Track2_Hist_99Filter",
            "p_raw": h_res.get("p_gt_base95_gid"),
            "metric": "hit_gt_base95",
            "estimate": h_res["hit_rate"],
            "n": h_res["n"],
        })
        formal_cells.append({
            "cell_id": f"T2_F3|{fname}",
            "track": "Track2_F3_99Filter_ROI",
            "p_raw": f_res.get("taker_ceil_gid", {}).get("p_le0") if f_res["n"] > 0 else None,
            "metric": "taker_ceil_roi",
            "estimate": f_res.get("taker_ceil_gid", {}).get("roi") if f_res["n"] > 0 else None,
            "n": f_res["n"],
        })

    # Diagnostic YES_LOGIT_98 if YES_LOGIT_99 has n==0
    for lbl, df_cur, ph in [("hist_oos", oos_hist, phat_hist), ("f3_real_kalshi", f3_df, phat_f3)]:
        m98 = (df_cur["side_yes"].to_numpy() == 1) & np.isfinite(ph) & (ph >= 0.980)
        track2["diagnostics"][f"F98_YES_LOGIT_98_{lbl}"] = eval_filter_99_stats(df_cur, m98, is_f3=(lbl == "f3_real_kalshi"), seed_base=77700)

    # =======================================================================
    # TRACK 3: shadow_quotes.db (?mode=ro) Empirical Maker Adverse-Selection
    # =======================================================================
    del hist_df, oos_hist, excl_hist, f99_hist_masks
    gc.collect()
    log("=== Running Track 3: shadow_quotes.db Empirical Maker Adverse-Selection ===")
    shadow_sim, formal_maker_cells = run_shadow_maker_sim(played_priors, res_map)
    formal_cells.extend(formal_maker_cells)

    # =======================================================================
    # Multiplicity Control: BH FDR & Holm-Bonferroni across EXACT N_cells=120
    # =======================================================================
    pvals = [c["p_raw"] for c in formal_cells]
    bh_q, holm_p = bh_holm(pvals)
    for i, c in enumerate(formal_cells):
        c["bh_q"] = bh_q[i]
        c["holm_p"] = holm_p[i]

    n_valid_p = sum(1 for p in pvals if p is not None and np.isfinite(p))
    n_bh_pass = sum(1 for q in bh_q if q is not None and q <= 0.05)
    n_holm_pass = sum(1 for p in holm_p if p is not None and p <= 0.05)
    roi_tracks = {"Track1B_F3_TakerCeilROI", "Track2_F3_99Filter_ROI", "Track3_Maker_AdverseSel"}
    n_roi_bh = sum(1 for c in formal_cells if c["track"] in roi_tracks and c["bh_q"] is not None and c["bh_q"] <= 0.05)
    n_roi_holm = sum(1 for c in formal_cells if c["track"] in roi_tracks and c["holm_p"] is not None and c["holm_p"] <= 0.05)

    out = {
        "meta": {
            "spec_path": str(SPEC_PATH.relative_to(REPO)),
            "spec_sha256": spec_sha,
            "generated_pt": datetime.now(PT).isoformat(),
            "seed": SEED,
            "B": B,
            "N_cells": len(formal_cells),
            "N_valid_pvals": n_valid_p,
            "BH_q_le_005_total": n_bh_pass,
            "Holm_p_le_005_total": n_holm_pass,
            "BH_q_le_005_ROI_cells": n_roi_bh,
            "Holm_p_le_005_ROI_cells": n_roi_holm,
        },
        "track1_hist_oos": track1_hist,
        "track1_f3_real_kalshi": track1_f3,
        "track2_99pct_filters": track2,
        "track3_shadow_maker": shadow_sim,
        "formal_cells": formal_cells,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2))
    log(f"DONE! Wrote {OUT_JSON} ({OUT_JSON.stat().st_size/1024:.1f} KB) | N_cells={len(formal_cells)}, BH_total={n_bh_pass}, Holm_total={n_holm_pass}, BH_ROI={n_roi_bh}, Holm_ROI={n_roi_holm}")


if __name__ == "__main__":
    main()
