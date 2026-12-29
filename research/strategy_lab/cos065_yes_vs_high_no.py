#!/usr/bin/env python3
"""
CoS-065 Addendum: Lowered YES Alt Rungs (F_no_bust20, R4_OVERDISP_CUSHION, Combined)
vs Pushed-Higher Tail NO Rungs on Active Rotation Players.

Spec: research/strategy_lab/cos065_yes_vs_high_no_spec.md
Strict CoS-064 guardrails:
  1. NO synthetic-ask ROI claims on Hist OOS (F1+F2, fs_parlay_legs.parquet) -> hit/bust/exact-on-N/cal ONLY.
  2. Full Dec-2026 real-Kalshi panel (quote_time_log + results.jsonl + ET nba_box),
     explicitly dropping scalar/void_scalar & DNP legs (with binary-DNP sensitivity check).
  3. shadow_quotes.db (?mode=ro) empirical fill-conditional maker adverse-selection sim.
  4. Exact & ceil Kalshi fees, game/date-clustered 95% CIs (B=2000), BH & Holm across N_cells=110.
Read-only on all files/DBs. Zero live wiring.
"""
from __future__ import annotations

import gc
import glob
import hashlib
import json
import math
import pickle
import re
import resource
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

REPO = Path("/workspace/master-betting")
SPEC_PATH = REPO / "research/strategy_lab/cos065_yes_vs_high_no_spec.md"
OUT_JSON = REPO / "research/strategy_lab/cos065_yes_vs_high_no.json"

SEED = 20261223
B = 2000
ET = ZoneInfo("America/New_York")
BAD_MMDD = ("11-28", "11-29")
SPREAD_MAX = 0.05
STATS = ("pts", "reb", "ast", "tpm")
STAT_IDX = {s: i for i, s in enumerate(STATS)}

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
        idx, p = valid[rank - 1]
        running = min(running, p * k / rank)
        bh[idx] = float(min(1.0, running))
    running_h = 0.0
    for rank in range(1, k + 1):
        idx, p = valid[rank - 1]
        running_h = max(running_h, p * (k - rank + 1))
        holm[idx] = float(min(1.0, running_h))
    return bh, holm


def _cluster_codes(clusters):
    _, inv = np.unique(np.asarray(clusters, dtype=object), return_inverse=True)
    return inv, int(inv.max()) + 1 if len(inv) else 0


def cluster_boot_roi(y, cost, mask, clusters, seed, Bn=B):
    m = np.asarray(mask, dtype=bool)
    n_tr = int(m.sum())
    if n_tr == 0:
        return {"n": 0, "roi": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0}
    y_m = np.asarray(y, dtype=np.float64)[m]
    c_m = np.asarray(cost, dtype=np.float64)[m]
    tot_c = float(c_m.sum())
    roi = float((y_m.sum() - tot_c) / tot_c) if tot_c > 0 else None
    inv, C = _cluster_codes(np.asarray(clusters)[m])
    if C < 2:
        return {"n": n_tr, "roi": roi, "ci95": [None, None], "p_le0": None, "n_clusters": C}
    prof_c = np.bincount(inv, weights=(y_m - c_m), minlength=C)
    cost_c = np.bincount(inv, weights=c_m, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(Bn, C))
    num = prof_c[idx].sum(axis=1)
    den = cost_c[idx].sum(axis=1)
    draws = np.where(den > 0, num / den, 0.0)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
    return {"n": n_tr, "roi": roi, "ci95": [float(lo), float(hi)], "p_le0": p_le0, "n_clusters": C}


def cluster_boot_bust_diff(bust, mask_sub, mask_base, clusters, seed, Bn=B):
    """Test bust(sub) - bust(base) < 0 (1-sided p_ge0)."""
    ms = np.asarray(mask_sub, dtype=bool)
    mb = np.asarray(mask_base, dtype=bool)
    ns = int(ms.sum())
    nb = int(mb.sum())
    if ns == 0 or nb == 0:
        return {"n_sub": ns, "n_base": nb, "diff": None, "ci95": [None, None], "p_ge0": None, "n_clusters": 0}
    b_arr = np.asarray(bust, dtype=np.float64)
    diff = float(b_arr[ms].mean() - b_arr[mb].mean())
    union = ms | mb
    inv, C = _cluster_codes(np.asarray(clusters)[union])
    if C < 2:
        return {"n_sub": ns, "n_base": nb, "diff": diff, "ci95": [None, None], "p_ge0": None, "n_clusters": C}
    ms_u = ms[union].astype(np.float64)
    mb_u = mb[union].astype(np.float64)
    b_u = b_arr[union]
    bs_c = np.bincount(inv, weights=b_u * ms_u, minlength=C)
    ns_c = np.bincount(inv, weights=ms_u, minlength=C)
    bb_c = np.bincount(inv, weights=b_u * mb_u, minlength=C)
    nb_c = np.bincount(inv, weights=mb_u, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(Bn, C))
    ns_d = ns_c[idx].sum(axis=1)
    nb_d = nb_c[idx].sum(axis=1)
    ok = (ns_d > 0) & (nb_d > 0)
    if ok.sum() < 50:
        return {"n_sub": ns, "n_base": nb, "diff": diff, "ci95": [None, None], "p_ge0": None, "n_clusters": C}
    draws = (bs_c[idx].sum(axis=1)[ok] / ns_d[ok]) - (bb_c[idx].sum(axis=1)[ok] / nb_d[ok])
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p_ge0 = float((np.sum(draws >= 0.0) + 1) / (len(draws) + 1))
    return {"n_sub": ns, "n_base": nb, "diff": diff, "ci95": [float(lo), float(hi)], "p_ge0": p_ge0, "n_clusters": C}


def cluster_boot_paired_diff(vals_a, vals_b, clusters, seed, Bn=B, test_positive=True):
    """Paired difference mean(a - b) clustered by game."""
    a = np.asarray(vals_a, dtype=np.float64)
    b = np.asarray(vals_b, dtype=np.float64)
    n = len(a)
    if n == 0:
        return {"n": 0, "diff": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    d = a - b
    diff = float(d.mean())
    inv, C = _cluster_codes(clusters)
    if C < 2:
        return {"n": n, "diff": diff, "ci95": [None, None], "p": None, "n_clusters": C}
    sum_c = np.bincount(inv, weights=d, minlength=C)
    cnt_c = np.bincount(inv, minlength=C).astype(np.float64)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(Bn, C))
    draws = sum_c[idx].sum(axis=1) / cnt_c[idx].sum(axis=1)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if test_positive:
        p = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
    else:
        p = float((np.sum(draws >= 0.0) + 1) / (Bn + 1))
    return {"n": n, "diff": diff, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


# ---------------------------------------------------------------------------
# 1. Unified Causal Player Log (player_features.pkl + ET nba_box)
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
                    pid = str(ath.get("id", "") or "")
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
                    dnp = int(bool(a.get("didNotPlay")) or (not np.isfinite(mins)) or (mins <= 0))
                    starter = int(bool(a.get("starter")))
                    rows.append({
                        "gid": gid, "pid": pid, "date": date_et, "name_norm": nk, "player": nm,
                        "team": team, "opp": opp, "home": is_home,
                        "starter": starter, "dnp": dnp,
                        "min": mins, "pts": pts, "reb": reb, "ast": ast, "tpm": tpm,
                    })
    box = pd.DataFrame(rows)
    tbox = pd.DataFrame(team_rows).drop_duplicates(["gid", "team"]).sort_values(["team", "date", "gid"]).reset_index(drop=True)
    tbox["prior_rating"] = tbox.groupby("team")["margin"].transform(lambda s: s.expanding().mean().shift(1)).fillna(0.0)
    team_prior = tbox[["date", "team", "prior_rating"]].drop_duplicates(["date", "team"])

    played = box[(box["dnp"] == 0) & (box["min"] > 0)].sort_values(["name_norm", "date", "gid"]).copy()
    g = played.groupby("name_norm", sort=False)
    played["prior_n"] = g.cumcount().astype(float)
    played["prior_min_mean"] = g["min"].transform(lambda s: s.expanding().mean().shift(1))
    played["prior_min_sd"] = g["min"].transform(lambda s: s.expanding().std(ddof=0).shift(1))
    played["prior_starter_rate"] = g["starter"].transform(lambda s: s.expanding().mean().shift(1))
    for st in STATS:
        played[f"prior_mean_{st}"] = g[st].transform(lambda s: s.expanding().mean().shift(1))
        played[f"prior_sd_{st}"] = g[st].transform(lambda s: s.expanding().std(ddof=0).shift(1))

    played = played.merge(team_prior, on=["date", "team"], how="left")
    played = played.merge(team_prior.rename(columns={"team": "opp", "prior_rating": "opp_prior_rating"}), on=["date", "opp"], how="left")
    pr = played["prior_rating"].fillna(0.0).to_numpy()
    opr = played["opp_prior_rating"].fillna(0.0).to_numpy()
    home = played["home"].fillna(0).to_numpy()
    h_rat = np.where(home == 1, pr, opr)
    a_rat = np.where(home == 1, opr, pr)
    played["abs_spread"] = np.abs((h_rat - a_rat) + 2.5)

    log(f"Parsed nba_box (ET): {len(box):,} rows, {box['gid'].nunique()} games, {box['date'].min()}..{box['date'].max()}")
    return box, played


def build_unified_causal_history(box_et: pd.DataFrame):
    """Exact 7cba1bb9f unified causal played-game history (player_features.pkl + nba_box ET)."""
    pf = pickle.load(open(REPO / "data/nba_factors/player_features.pkl", "rb"))[
        ["gid", "pid", "date", "dnp", "min", "pts", "reb", "ast", "tpm"]
    ].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date"] = pd.to_datetime(pf["date"]).dt.strftime("%Y-%m-%d")
    pf["dnp"] = ((pf["dnp"].fillna(0).astype(int) == 1) | (~np.isfinite(pf["min"])) | (pf["min"] <= 0)).astype(int)

    cols = ["gid", "pid", "date", "dnp", "min", "pts", "reb", "ast", "tpm"]
    all_p = pd.concat([pf[cols], box_et[cols]], ignore_index=True)
    all_p = all_p.drop_duplicates(["pid", "date", "gid"]).sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    pl = all_p[(all_p["dnp"] == 0) & (all_p["min"] > 0)].copy()

    hist = {}
    d_ords = pd.to_datetime(pl["date"]).map(datetime.toordinal).to_numpy(dtype=np.int32)
    pl_pids = pl["pid"].to_numpy()
    pts = pl["pts"].to_numpy(dtype=np.float32)
    reb = pl["reb"].to_numpy(dtype=np.float32)
    ast = pl["ast"].to_numpy(dtype=np.float32)
    tpm = pl["tpm"].to_numpy(dtype=np.float32)

    # Group contiguous slices by pid
    _, idx_start, counts = np.unique(pl_pids, return_index=True, return_counts=True)
    # np.unique sorts; use groupby on sorted pl
    pl_sorted = pl.assign(_ord=d_ords).sort_values(["pid", "_ord", "gid"])
    pids_s = pl_sorted["pid"].to_numpy()
    ords_s = pl_sorted["_ord"].to_numpy(dtype=np.int32)
    s_arr = [pl_sorted[c].to_numpy(dtype=np.float32) for c in STATS]
    boundaries = np.flatnonzero(np.concatenate(([True], pids_s[1:] != pids_s[:-1], [True])))
    for bi in range(len(boundaries) - 1):
        s, e = int(boundaries[bi]), int(boundaries[bi + 1])
        pid = str(pids_s[s])
        hist[pid] = (ords_s[s:e], [a[s:e] for a in s_arr])

    # Name -> pid maps (exact 7cba1bb9f)
    name_to_pid = {}
    for r in box_et[["name_norm", "pid"]].drop_duplicates().itertuples(index=False):
        if r.pid:
            name_to_pid[r.name_norm] = str(r.pid)
    base = pd.read_parquet(REPO / "research/freebuff_runs/fs_nba_base.parquet", columns=["gid", "pid", "player"])
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["nn"] = base["player"].map(norm_name)
    gid_nn_to_pid = dict(zip(zip(base["gid"], base["nn"]), base["pid"]))
    for nn, pid in zip(base["nn"], base["pid"]):
        name_to_pid.setdefault(nn, pid)
    del pf, all_p, pl, pl_sorted, base
    gc.collect()
    log(f"Built unified causal history: {len(hist):,} pids, {len(gid_nn_to_pid):,} (gid,name) maps")
    return hist, gid_nn_to_pid, name_to_pid


def compute_f_no_bust20(df: pd.DataFrame, hist: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact 7cba1bb9f F_no_bust20: prior_n >= 10 & ever_busted_20 == 0."""
    n = len(df)
    prior_n_out = np.zeros(n, dtype=np.int32)
    ever_b20 = np.ones(n, dtype=np.int8)
    pids = df["pid"].astype(str).to_numpy()
    d_ords = pd.to_datetime(df["date"].astype(str).str[:10]).map(datetime.toordinal).to_numpy(dtype=np.int32)
    stats = df["stat"].astype(str).to_numpy()
    K_arr = np.ceil(df["line"].to_numpy(dtype=np.float64) - 1e-9).astype(np.int32)
    sy_arr = df["side_yes"].to_numpy(dtype=np.int8)

    cache = {}
    for i in range(n):
        pid = pids[i]
        d_ord = int(d_ords[i])
        si = STAT_IDX.get(stats[i], -1)
        if si < 0 or not pid:
            continue
        ck = (pid, d_ord, si)
        v20_info = cache.get(ck)
        if v20_info is None:
            h = hist.get(pid)
            if h is None:
                v20_info = (0, None, None)
            else:
                ords, s_list = h
                idx = int(np.searchsorted(ords, d_ord, side="left"))
                if idx == 0:
                    v20_info = (0, None, None)
                else:
                    vals = s_list[si][:idx]
                    if not np.isfinite(vals).all():
                        vals = vals[np.isfinite(vals)]
                    n_pl = len(vals)
                    if n_pl == 0:
                        v20_info = (0, None, None)
                    else:
                        v20 = vals[max(0, n_pl - 20):n_pl]
                        v20_info = (n_pl, float(v20.min()), float(v20.max()))
            cache[ck] = v20_info
        n_pl, vmin, vmax = v20_info
        prior_n_out[i] = n_pl
        if n_pl > 0 and vmin is not None:
            K = int(K_arr[i])
            if sy_arr[i] == 1:
                ever_b20[i] = 0 if vmin >= K else 1
            else:
                ever_b20[i] = 0 if vmax < K else 1
    mask = (prior_n_out >= 10) & (ever_b20 == 0)
    return mask, prior_n_out, ever_b20


def compute_exclusions_r4_r5(df: pd.DataFrame, is_f3: bool):
    """Exact Exp 320 R4_OVERDISP_CUSHION & R5_CORE (True == EXCLUDED)."""
    st = df["stat"].astype(str).to_numpy()
    line = df["line"].to_numpy(dtype=np.float64)
    sy = df["side_yes"].to_numpy(dtype=int) == 1
    pm = df["prior_mean"].to_numpy(dtype=np.float64)
    ps = df["prior_sd"].to_numpy(dtype=np.float64)
    mm = df["prior_min_mean"].to_numpy(dtype=np.float64)
    ms = df["prior_min_sd"].to_numpy(dtype=np.float64)
    rr = df["prior_role_rate"].to_numpy(dtype=np.float64)
    pn = df["prior_n"].to_numpy(dtype=np.float64)

    denom_m = np.maximum(pm, 0.5)
    denom_s = np.maximum(ps, 0.5)

    r1_no = ((st == "ast") & (line <= 3.5)) | ((st == "tpm") & (line <= 1.5)) | ((st == "reb") & (line <= 3.5))
    r1_yes = np.isin(st, ["ast", "tpm"]) & ((ps / denom_m) >= 0.65)
    r1 = np.where(sy, r1_yes, r1_no)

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

    r4_no = ((ps * ps / denom_m) >= 1.8) | (((line - pm) / denom_s) < 1.5)
    r4_yes = (((pm - line) / denom_s) < 1.2) | (mm < 24.0)
    r4 = np.where(sy, r4_yes, r4_no)

    return r4, (r1 | r2)


# ---------------------------------------------------------------------------
# 2. Load Historical OOS (F1 2024-25 + F2 2025-26) — NO synthetic-ask ROI!
# ---------------------------------------------------------------------------
def load_hist_nba(hist, gid_nn_to_pid, name_to_pid):
    cols = [
        "sport", "season", "date", "gid", "entity", "market", "side", "line", "fair", "hit", "actual",
        "f_mean", "f_sd", "f_min_mean", "f_min_sd", "f_pct_min24", "f_blowout", "f_n_prior",
    ]
    df = pd.read_parquet(REPO / "research/freebuff_runs/fs_parlay_legs.parquet", columns=cols)
    df = df[(df["sport"] == "NBA") & (df["market"].isin(STATS))].copy()
    df["date"] = df["date"].astype(str).str[:10]
    df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    df["season"] = df["season"].astype(str)
    df = df[df["season"].isin(["2024-25", "2025-26"])].copy()
    df["gid"] = df["gid"].astype(str)
    df["stat"] = df["market"].astype(str)
    df["side_yes"] = (df["side"].astype(str).str.upper().isin(["YES", "OVER"])).astype(int)
    df["y"] = pd.to_numeric(df["hit"], errors="coerce")
    df["p_ref"] = pd.to_numeric(df["fair"], errors="coerce")
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["actual"] = pd.to_numeric(df["actual"], errors="coerce")
    df["prior_mean"] = pd.to_numeric(df["f_mean"], errors="coerce")
    df["prior_sd"] = pd.to_numeric(df["f_sd"], errors="coerce")
    df["prior_min_mean"] = pd.to_numeric(df["f_min_mean"], errors="coerce")
    df["prior_min_sd"] = pd.to_numeric(df["f_min_sd"], errors="coerce")
    df["prior_role_rate"] = pd.to_numeric(df["f_pct_min24"], errors="coerce")
    df["abs_spread"] = pd.to_numeric(df["f_blowout"], errors="coerce").abs()
    df["prior_n"] = pd.to_numeric(df["f_n_prior"], errors="coerce")
    df = df.dropna(subset=["y", "p_ref", "line", "prior_mean", "prior_sd", "prior_min_mean", "prior_min_sd", "prior_role_rate", "prior_n"]).reset_index(drop=True)
    df["y"] = df["y"].astype(int)
    df["name_norm"] = df["entity"].map(norm_name)
    df["pid"] = [
        gid_nn_to_pid.get((g, nn), name_to_pid.get(nn, ""))
        for g, nn in zip(df["gid"], df["name_norm"])
    ]
    f_nb20, pn_c, eb20 = compute_f_no_bust20(df, hist)
    df["f_no_bust20"] = f_nb20
    df["prior_n_causal"] = pn_c
    df["ever_busted_20"] = eb20
    r4, r5 = compute_exclusions_r4_r5(df, is_f3=False)
    df["yes_r4_keep"] = ~r4
    df["r5_keep"] = ~r5
    df["z_no"] = (df["line"] - df["prior_mean"]) / np.maximum(df["prior_sd"], 0.5)
    df["rot20"] = (df["prior_min_mean"] >= 20.0) & (df["prior_n"] >= 10.0)
    log(f"Loaded Hist OOS NBA (F1+F2): n={len(df):,}, pid_matched={(df['pid']!='').mean():.1%}, seasons={df['season'].value_counts().sort_index().to_dict()}")
    return df


# ---------------------------------------------------------------------------
# 3. Load Dec-2026 Real-Kalshi Panel (quote_time_log + results.jsonl + ET box)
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
            if t.split("-")[0] not in SERIES_TO_STAT:
                continue
            r = str(d.get("result", "")).lower()
            if r in ("yes", "no"):
                res[t] = 1 if r == "yes" else 0
            elif "scalar" in r:
                n_scalar += 1
    log(f"results.jsonl NBA binary: {len(res):,} (dropped {n_scalar} scalar/void_scalar)")
    return res, n_scalar


def build_f3_qtl(box_et, played_priors, res_map, hist, name_to_pid):
    prior_key = {(r.date, r.name_norm): r for r in played_priors.itertuples(index=False)}
    box_key = {(r.date, r.name_norm): r for r in box_et.itertuples(index=False)}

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

    recs_played = []
    recs_all_inc_dnp = []
    for (ticker, side), (mtt, gdate, ser, player, line_val, _, bid, ask, pm, inj) in best.items():
        if side not in ("yes", "no") or gdate[5:10] in BAD_MMDD:
            continue
        nk = norm_name(player)
        st = SERIES_TO_STAT[ser]
        y_yes = res_map[ticker]
        y = y_yes if side == "yes" else (1 - y_yes)

        br = box_key.get((gdate, nk))
        pr = prior_key.get((gdate, nk))
        dnp_flag = 0 if (br is not None and br.dnp == 0) else 1
        pid = str(br.pid) if (br is not None and br.pid) else name_to_pid.get(nk, "")
        gid = str(br.gid) if br is not None else f"unmatched_{gdate}_{ticker.split('-')[1] if '-' in ticker else ''}"
        actual_val = float(getattr(br, st)) if (br is not None and br.dnp == 0 and np.isfinite(getattr(br, st))) else np.nan

        recs_all_inc_dnp.append({
            "ticker": ticker, "date": gdate, "gid": gid, "pid": pid, "player": player, "name_norm": nk,
            "stat": st, "line": line_val, "side_yes": int(side == "yes"), "y": int(y), "dnp": dnp_flag,
            "bid": bid, "ask": ask, "fair": float(np.clip((ask + bid) / 2.0, 0.005, 0.995)),
            "spread": ask - bid, "actual": actual_val,
        })

        if pr is None:
            continue
        p_mean = getattr(pr, f"prior_mean_{st}")
        p_sd = getattr(pr, f"prior_sd_{st}")
        if not (np.isfinite(p_mean) and np.isfinite(p_sd) and np.isfinite(pr.prior_min_mean) and np.isfinite(pr.prior_min_sd)):
            continue
        recs_played.append({
            "ticker": ticker, "date": gdate, "gid": str(pr.gid), "pid": str(pr.pid) if pr.pid else pid,
            "player": player, "name_norm": nk, "team": pr.team,
            "stat": st, "line": line_val, "side_yes": int(side == "yes"), "y": int(y), "dnp": 0,
            "bid": bid, "ask": ask, "p_ref": ask, "fair": float(np.clip((ask + bid) / 2.0, 0.005, 0.995)),
            "spread": ask - bid, "minutes_to_tip": mtt, "actual": actual_val,
            "prior_mean": float(p_mean), "prior_sd": float(max(p_sd, 0.1)),
            "prior_min_mean": float(pr.prior_min_mean), "prior_min_sd": float(pr.prior_min_sd),
            "prior_role_rate": float(pr.prior_starter_rate), "prior_n": float(pr.prior_n),
            "abs_spread": float(pr.abs_spread),
            "proj_minutes": pm, "injury_status": inj,
        })

    df_pl = pd.DataFrame(recs_played).sort_values(["date", "gid", "ticker", "side_yes"]).reset_index(drop=True)
    f_nb20, pn_c, eb20 = compute_f_no_bust20(df_pl, hist)
    df_pl["f_no_bust20"] = f_nb20
    df_pl["prior_n_causal"] = pn_c
    df_pl["ever_busted_20"] = eb20
    r4, r5 = compute_exclusions_r4_r5(df_pl, is_f3=True)
    df_pl["yes_r4_keep"] = ~r4
    df_pl["r5_keep"] = ~r5
    df_pl["z_no"] = (df_pl["line"] - df_pl["prior_mean"]) / np.maximum(df_pl["prior_sd"], 0.5)
    df_pl["rot20"] = (df_pl["prior_min_mean"] >= 20.0) & (df_pl["prior_n"] >= 10.0)

    df_inc = pd.DataFrame(recs_all_inc_dnp).sort_values(["date", "gid", "ticker", "side_yes"]).reset_index(drop=True)
    f_nb20_i, pn_ci, eb20_i = compute_f_no_bust20(df_inc, hist)
    df_inc["f_no_bust20"] = f_nb20_i
    df_inc["prior_n_causal"] = pn_ci
    df_inc["ever_busted_20"] = eb20_i

    log(f"Built F3 played: n={len(df_pl):,}, dates={df_pl['date'].nunique()} ({df_pl['date'].min()}..{df_pl['date'].max()}), games={df_pl['gid'].nunique()}; inc-DNP sensitivity: n={len(df_inc):,} (dnp={int(df_inc['dnp'].sum())})")
    return df_pl, df_inc


# ---------------------------------------------------------------------------
# 4. Arm Evaluation Helpers
# ---------------------------------------------------------------------------
def build_arm_masks(df: pd.DataFrame, univ_mask: np.ndarray, price_col: str):
    p = df[price_col].to_numpy(dtype=np.float64)
    sy = df["side_yes"].to_numpy(dtype=int) == 1
    fnb = df["f_no_bust20"].to_numpy(dtype=bool)
    r4k = df["yes_r4_keep"].to_numpy(dtype=bool)
    r5k = df["r5_keep"].to_numpy(dtype=bool)
    zno = df["z_no"].to_numpy(dtype=np.float64)
    u = univ_mask

    arms = {}
    # NO baselines
    arms["BASE_NO_80_90"] = u & (~sy) & (p >= 0.80) & (p <= 0.90)
    arms["BASE_NO_85_93"] = u & (~sy) & (p >= 0.85) & (p <= 0.93)

    # YES bands
    for bname, lo, hi in [("80_90", 0.80, 0.90), ("85_93", 0.85, 0.93), ("GE85", 0.85, 0.99), ("GE90", 0.90, 0.99)]:
        yb = u & sy & (p >= lo) & (p <= hi)
        arms[f"YES_{bname}_BASE"] = yb
        arms[f"YES_{bname}_F_NO_BUST20"] = yb & fnb
        arms[f"YES_{bname}_R4"] = yb & r4k
        arms[f"YES_{bname}_BOTH"] = yb & fnb & r4k
        arms[f"YES_{bname}_UNION"] = yb & (fnb | r4k)

    # High-NO arms
    arms["NO_HIGH_92"] = u & (~sy) & (p >= 0.92)
    arms["NO_HIGH_94"] = u & (~sy) & (p >= 0.94)
    arms["NO_HIGH_95"] = u & (~sy) & (p >= 0.95)
    arms["NO_Z20"] = u & (~sy) & (p >= 0.80) & (zno >= 2.0)
    arms["NO_Z25"] = u & (~sy) & (p >= 0.80) & (zno >= 2.5)
    arms["NO_HIGH_92_R5"] = arms["NO_HIGH_92"] & r5k
    arms["NO_HIGH_94_R5"] = arms["NO_HIGH_94"] & r5k
    arms["NO_Z20_R5"] = arms["NO_Z20"] & r5k
    return arms


def exact_on_n_stats(df: pd.DataFrame, mask: np.ndarray):
    sub = df[mask]
    busts = sub[(sub["y"] == 0) & sub["actual"].notna()]
    nb = len(busts)
    if nb == 0:
        return {"n_busts": 0, "exact_n": None, "off_by_1": None, "deep_2plus": None}
    K = np.ceil(busts["line"].to_numpy(dtype=np.float64) - 1e-9)
    act = busts["actual"].to_numpy(dtype=np.float64)
    sy = busts["side_yes"].to_numpy(dtype=int)
    # NO bust: act >= K -> margin = act - K (0 == exact on N)
    # YES bust: act < K -> margin = (K - 1) - act (0 == exact on N-1)
    margin = np.where(sy == 0, act - K, (K - 1.0) - act)
    return {
        "n_busts": int(nb),
        "exact_n": float(np.mean(margin == 0)),
        "off_by_1": float(np.mean(margin == 1)),
        "deep_2plus": float(np.mean(margin >= 2)),
    }


def eval_hist_cell(df, mask_sub, mask_base, seed):
    n = int(mask_sub.sum())
    if n == 0:
        return {"n": 0}
    sub = df[mask_sub]
    y = sub["y"].to_numpy(dtype=np.float64)
    fair = sub["p_ref"].to_numpy(dtype=np.float64)
    hit = float(y.mean())
    bust = 1.0 - hit
    base_bust = float(1.0 - df.loc[mask_base, "y"].mean()) if mask_base.sum() else None
    bd_gid = cluster_boot_bust_diff(1.0 - df["y"].to_numpy(dtype=np.float64), mask_sub, mask_base, df["gid"].to_numpy(), seed)
    bd_dt = cluster_boot_bust_diff(1.0 - df["y"].to_numpy(dtype=np.float64), mask_sub, mask_base, df["date"].to_numpy(), seed + 1)
    return {
        "n": n, "n_games": int(sub["gid"].nunique()), "n_days": int(sub["date"].nunique()),
        "hit_rate": hit, "hit_wilson95": wilson_ci(int(y.sum()), n),
        "bust_rate": bust, "base_bust_rate": base_bust,
        "bust_diff_pp": float((bust - base_bust) * 100.0) if base_bust is not None else None,
        "bust_rel_red_pct": float((base_bust - bust) / base_bust * 100.0) if (base_bust and base_bust > 0) else None,
        "mean_fair": float(fair.mean()), "cal_lift_pp": float((hit - fair.mean()) * 100.0),
        "bust_diff_gid": bd_gid, "bust_diff_date": bd_dt,
        "exact_on_n": exact_on_n_stats(df, mask_sub),
    }


def eval_f3_cell(df, mask_sub, mask_base, seed):
    n = int(mask_sub.sum())
    if n == 0:
        return {"n": 0}
    sub = df[mask_sub]
    y_all = df["y"].to_numpy(dtype=np.float64)
    ask_all = df["ask"].to_numpy(dtype=np.float64)
    c_ex = ask_all + fee_taker_exact(ask_all)
    c_cl = ask_all + fee_taker_ceil(ask_all)
    y = sub["y"].to_numpy(dtype=np.float64)
    ask = sub["ask"].to_numpy(dtype=np.float64)
    hit = float(y.mean())
    bust = 1.0 - hit
    base_bust = float(1.0 - df.loc[mask_base, "y"].mean()) if (mask_base is not None and mask_base.sum()) else None

    r_cl_gid = cluster_boot_roi(y_all, c_cl, mask_sub, df["gid"].to_numpy(), seed)
    r_cl_dt = cluster_boot_roi(y_all, c_cl, mask_sub, df["date"].to_numpy(), seed + 1)
    r_ex_gid = cluster_boot_roi(y_all, c_ex, mask_sub, df["gid"].to_numpy(), seed + 2)
    bd_gid = cluster_boot_bust_diff(1.0 - y_all, mask_sub, mask_base, df["gid"].to_numpy(), seed + 3) if mask_base is not None else None

    n_days = int(sub["date"].nunique())
    return {
        "n": n, "n_games": int(sub["gid"].nunique()), "n_days": n_days,
        "too_short_flag": n_days < 14,
        "date_min": str(sub["date"].min()), "date_max": str(sub["date"].max()),
        "hit_rate": hit, "hit_wilson95": wilson_ci(int(y.sum()), n),
        "bust_rate": bust, "base_bust_rate": base_bust,
        "bust_diff_pp": float((bust - base_bust) * 100.0) if base_bust is not None else None,
        "mean_ask": float(ask.mean()), "mean_fair": float(sub["fair"].mean()),
        "roi_exact_gid": r_ex_gid, "roi_ceil_gid": r_cl_gid, "roi_ceil_date": r_cl_dt,
        "bust_diff_gid": bd_gid,
        "exact_on_n": exact_on_n_stats(df, mask_sub),
    }


# ---------------------------------------------------------------------------
# 5. Matched-Player / Matched-Game Swap Test (ROT20)
# ---------------------------------------------------------------------------
def run_matched_swaps(df: pd.DataFrame, price_col: str, is_f3: bool, seed_base: int):
    rot = df[df["rot20"]].copy()
    p = rot[price_col].to_numpy(dtype=np.float64)
    rot["_p"] = p
    if is_f3:
        rot["_roi_ceil"] = (rot["y"] - (rot["ask"] + fee_taker_ceil(rot["ask"]))) / (rot["ask"] + fee_taker_ceil(rot["ask"]))
        rot["_roi_exact"] = (rot["y"] - (rot["ask"] + fee_taker_exact(rot["ask"]))) / (rot["ask"] + fee_taker_exact(rot["ask"]))

    # Index baseline low/mid NO per (date, gid, name_norm, stat): closest to 0.85
    base_no = rot[(rot["side_yes"] == 0) & (rot["_p"] >= 0.80) & (rot["_p"] <= 0.90)].copy()
    base_no["_dist85"] = (base_no["_p"] - 0.85).abs()
    base_no = base_no.sort_values("_dist85").drop_duplicates(["date", "gid", "name_norm", "stat"])
    key_cols = ["date", "gid", "name_norm", "stat"]

    yes_pool = rot[(rot["side_yes"] == 1) & (rot["_p"] >= 0.80) & (rot["_p"] <= 0.95)].copy()
    no92_pool = rot[(rot["side_yes"] == 0) & (rot["_p"] >= 0.92)].copy()
    no94_pool = rot[(rot["side_yes"] == 0) & (rot["_p"] >= 0.94)].copy()

    swap_specs = [
        ("SWAP_YES_BASE", yes_pool, True),
        ("SWAP_YES_F_NO_BUST20", yes_pool[yes_pool["f_no_bust20"]], True),
        ("SWAP_YES_R4", yes_pool[yes_pool["yes_r4_keep"]], True),
        ("SWAP_YES_BOTH", yes_pool[yes_pool["f_no_bust20"] & yes_pool["yes_r4_keep"]], True),
        ("SWAP_NO_HIGH_92", no92_pool, False),
        ("SWAP_NO_HIGH_94", no94_pool, False),
    ]
    out = {}
    for idx, (sname, pool, closest_price) in enumerate(swap_specs):
        m = base_no.merge(pool, on=key_cols, suffixes=("_no", "_alt"))
        if len(m) == 0:
            out[sname] = {"n": 0}
            continue
        if closest_price:
            m["_ord"] = (m["_p_alt"] - m["_p_no"]).abs()
        else:
            m["_ord"] = m["_p_alt"]
        m = m.sort_values("_ord").drop_duplicates(key_cols)

        bust_no = 1.0 - m["y_no"].to_numpy(dtype=np.float64)
        bust_alt = 1.0 - m["y_alt"].to_numpy(dtype=np.float64)
        gids = m["gid"].to_numpy()
        bd = cluster_boot_paired_diff(bust_alt, bust_no, gids, seed_base + idx * 10, test_positive=False)

        rec = {
            "n": int(len(m)), "n_games": int(m["gid"].nunique()), "n_days": int(m["date"].nunique()),
            "no_bust_rate": float(bust_no.mean()), "alt_bust_rate": float(bust_alt.mean()),
            "delta_bust_pp": float((bust_alt.mean() - bust_no.mean()) * 100.0),
            "no_mean_p": float(m["_p_no"].mean()), "alt_mean_p": float(m["_p_alt"].mean()),
            "bust_diff_gid": bd,
        }
        if is_f3:
            r_no = m["_roi_ceil_no"].to_numpy(dtype=np.float64)
            r_alt = m["_roi_ceil_alt"].to_numpy(dtype=np.float64)
            rd = cluster_boot_paired_diff(r_alt, r_no, gids, seed_base + idx * 10 + 1, test_positive=True)
            rec["no_roi_ceil"] = float(r_no.mean())
            rec["alt_roi_ceil"] = float(r_alt.mean())
            rec["delta_roi_ceil_pp"] = float((r_alt.mean() - r_no.mean()) * 100.0)
            rec["roi_diff_gid"] = rd
        out[sname] = rec
    return out


# ---------------------------------------------------------------------------
# 6. shadow_quotes.db (?mode=ro) Empirical Maker Adverse-Selection Sim
# ---------------------------------------------------------------------------
def run_shadow_maker_sim(played_priors, res_map, hist, name_to_pid):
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
            "pid": str(pr.pid) if pr.pid else name_to_pid.get(r.name_norm, ""),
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
                        "date": r.date, "gid": r.gid, "pid": r.pid, "player": r.player,
                        "stat": r.stat, "line": r.line, "side_yes": side_yes, "y": int(y_val),
                        "bid": float(b0), "ask": float(a0), "spread": float(sp0),
                        "fut_ask_min": fa_min,
                        "prior_mean": r.prior_mean, "prior_sd": r.prior_sd,
                        "prior_min_mean": r.prior_min_mean, "prior_min_sd": r.prior_min_sd,
                        "prior_role_rate": r.prior_role_rate, "prior_n": r.prior_n,
                        "abs_spread": r.abs_spread,
                    })
    con.close()

    sim_out = {}
    formal_cells = []
    seed_i = 80000
    for h in horizons:
        hdf = pd.DataFrame(h_recs[h])
        if len(hdf) == 0:
            sim_out[f"T-{h}m"] = {"n": 0}
            continue
        f_nb20, _, _ = compute_f_no_bust20(hdf, hist)
        r4, _ = compute_exclusions_r4_r5(hdf, is_f3=False)
        hdf["f_no_bust20"] = f_nb20
        hdf["yes_r4_keep"] = ~r4

        y = hdf["y"].to_numpy(dtype=np.float64)
        bid = hdf["bid"].to_numpy(dtype=np.float64)
        ask = hdf["ask"].to_numpy(dtype=np.float64)
        fam = hdf["fut_ask_min"].to_numpy(dtype=np.float64)
        gids = hdf["gid"].to_numpy()
        dates = hdf["date"].to_numpy()
        sy = hdf["side_yes"].to_numpy(dtype=int) == 1

        arm_defs = [
            ("YES_80_90_BASE", sy & (ask >= 0.80) & (ask <= 0.90)),
            ("YES_80_90_F_NO_BUST20", sy & (ask >= 0.80) & (ask <= 0.90) & f_nb20),
            ("YES_80_90_R4", sy & (ask >= 0.80) & (ask <= 0.90) & (~r4)),
            ("YES_80_90_BOTH", sy & (ask >= 0.80) & (ask <= 0.90) & f_nb20 & (~r4)),
            ("NO_HIGH_92", (~sy) & (ask >= 0.92)),
            ("NO_HIGH_94", (~sy) & (ask >= 0.94)),
        ]
        h_res = {
            "n_legs": int(len(hdf)), "n_days": int(hdf["date"].nunique()),
            "date_min": str(hdf["date"].min()), "date_max": str(hdf["date"].max()),
            "too_short_flag": int(hdf["date"].nunique()) < 14,
            "cells": {},
        }
        for style in ("passive_bid", "penny+1c"):
            p_post = bid if style == "passive_bid" else np.minimum(bid + 0.01, ask - 0.01)
            c_ex = p_post + fee_maker_exact(p_post)
            c_cl = p_post + fee_maker_ceil(p_post)
            filled = fam <= p_post + 1e-9
            for aname, amask in arm_defs:
                seed_i += 5
                n_post = int(amask.sum())
                fm = amask & filled
                um = amask & (~filled)
                n_fill = int(fm.sum())
                ey_all = float(y[amask].mean()) if n_post else None
                ey_fill = float(y[fm].mean()) if n_fill else None
                ey_unf = float(y[um].mean()) if um.sum() else None
                adv_all = float((ey_fill - ey_all) * 100.0) if (ey_fill is not None and ey_all is not None) else None
                adv_unf = float((ey_fill - ey_unf) * 100.0) if (ey_fill is not None and ey_unf is not None) else None
                r_cl = cluster_boot_roi(y, c_cl, fm, gids, seed_i)
                r_ex = cluster_boot_roi(y, c_ex, fm, gids, seed_i + 1)
                r_naive = cluster_boot_roi(y, c_cl, amask, gids, seed_i + 2)
                key = f"{style}__{aname}"
                cell = {
                    "n_post": n_post, "n_fill": n_fill,
                    "fill_rate": float(n_fill / n_post) if n_post else None,
                    "ey_all": ey_all, "ey_fill": ey_fill, "ey_unfilled": ey_unf,
                    "adv_gap_vs_all_pp": adv_all, "adv_gap_vs_unfilled_pp": adv_unf,
                    "naive_ceil_roi": r_naive["roi"],
                    "fill_cond_exact_gid": r_ex, "fill_cond_ceil_gid": r_cl,
                }
                h_res["cells"][key] = cell
                formal_cells.append({
                    "id": f"F4_MAKER__T-{h}m__{key}",
                    "family": "F4_MAKER",
                    "p_raw": r_cl["p_le0"],
                    "metric": r_cl["roi"],
                    "n": n_fill,
                })
        sim_out[f"T-{h}m"] = h_res
    return sim_out, formal_cells


# ---------------------------------------------------------------------------
# 7. Main
# ---------------------------------------------------------------------------
def main():
    spec_sha = hashlib.sha256(SPEC_PATH.read_bytes()).hexdigest()
    log(f"Spec SHA-256: {spec_sha}")

    box_et, played_priors = parse_box_et_and_priors()
    hist_log, gid_nn_to_pid, name_to_pid = build_unified_causal_history(box_et)
    res_map, n_scalar = load_results_map()

    hist_df = load_hist_nba(hist_log, gid_nn_to_pid, name_to_pid)
    f3_df, f3_inc_dnp = build_f3_qtl(box_et, played_priors, res_map, hist_log, name_to_pid)

    formal_cells = []
    out = {
        "spec_path": str(SPEC_PATH.relative_to(REPO)),
        "spec_sha256": spec_sha,
        "seed": SEED, "bootstrap_B": B,
        "f3_meta": {
            "n_legs_played": int(len(f3_df)),
            "n_games": int(f3_df["gid"].nunique()),
            "n_days": int(f3_df["date"].nunique()),
            "date_min": str(f3_df["date"].min()),
            "date_max": str(f3_df["date"].max()),
            "too_short_flag": int(f3_df["date"].nunique()) < 14,
            "n_scalar_dropped": int(n_scalar),
            "n_inc_dnp_sensitivity": int(len(f3_inc_dnp)),
            "n_binary_dnp_rows": int(f3_inc_dnp["dnp"].sum()),
        },
        "hist_meta": {
            "n_legs": int(len(hist_df)),
            "n_games": int(hist_df["gid"].nunique()),
            "n_days": int(hist_df["date"].nunique()),
            "seasons": {str(k): int(v) for k, v in hist_df["season"].value_counts().sort_index().items()},
        },
    }

    # --- Family 1: Hist OOS (F1+F2) — NO synthetic-ask ROI! ---
    log("Evaluating Family 1: Hist OOS (F1+F2)...")
    hist_res = {}
    seed_i = 10000
    for uname, umask in [("ALL", np.ones(len(hist_df), dtype=bool)), ("ROT20", hist_df["rot20"].to_numpy(dtype=bool))]:
        arms = build_arm_masks(hist_df, umask, "p_ref")
        u_out = {}
        # Store baselines first (informational)
        for bk in ["BASE_NO_80_90", "BASE_NO_85_93", "YES_80_90_BASE", "YES_85_93_BASE", "YES_GE85_BASE", "YES_GE90_BASE"]:
            seed_i += 5
            u_out[bk] = eval_hist_cell(hist_df, arms[bk], arms[bk], seed_i)
        # Formal YES filters (2 bands x 4 filters = 8)
        for bname in ("80_90", "85_93"):
            base_m = arms[f"YES_{bname}_BASE"]
            for fkey in ("F_NO_BUST20", "R4", "BOTH", "UNION"):
                seed_i += 5
                ak = f"YES_{bname}_{fkey}"
                r = eval_hist_cell(hist_df, arms[ak], base_m, seed_i)
                u_out[ak] = r
                formal_cells.append({
                    "id": f"F1_HIST__{uname}__{ak}", "family": "F1_HIST",
                    "p_raw": r.get("bust_diff_gid", {}).get("p_ge0") if r.get("n", 0) else None,
                    "metric": r.get("bust_diff_pp"), "n": r.get("n", 0),
                })
        # Formal High-NO arms vs BASE_NO_80_90 (8)
        for ak in ("NO_HIGH_92", "NO_HIGH_94", "NO_HIGH_95", "NO_Z20", "NO_Z25", "NO_HIGH_92_R5", "NO_HIGH_94_R5", "NO_Z20_R5"):
            seed_i += 5
            r = eval_hist_cell(hist_df, arms[ak], arms["BASE_NO_80_90"], seed_i)
            u_out[ak] = r
            formal_cells.append({
                "id": f"F1_HIST__{uname}__{ak}", "family": "F1_HIST",
                "p_raw": r.get("bust_diff_gid", {}).get("p_ge0") if r.get("n", 0) else None,
                "metric": r.get("bust_diff_pp"), "n": r.get("n", 0),
            })
        hist_res[uname] = u_out
    out["hist_oos"] = hist_res

    # --- Family 2: F3 Dec-2026 Real-Kalshi Taker ---
    log("Evaluating Family 2: F3 Dec-2026 Real-Kalshi Taker...")
    f3_res = {}
    seed_i = 30000
    for uname, umask in [("ALL", np.ones(len(f3_df), dtype=bool)), ("ROT20", f3_df["rot20"].to_numpy(dtype=bool))]:
        arms = build_arm_masks(f3_df, umask, "ask")
        u_out = {}
        # 2 NO baselines
        for bk in ("BASE_NO_80_90", "BASE_NO_85_93"):
            seed_i += 5
            r = eval_f3_cell(f3_df, arms[bk], arms[bk], seed_i)
            u_out[bk] = r
            formal_cells.append({
                "id": f"F2_F3__{uname}__{bk}", "family": "F2_F3",
                "p_raw": r.get("roi_ceil_gid", {}).get("p_le0") if r.get("n", 0) else None,
                "metric": r.get("roi_ceil_gid", {}).get("roi") if r.get("n", 0) else None,
                "n": r.get("n", 0),
            })
        # 2 YES bands x 5 arms = 10
        for bname in ("80_90", "85_93"):
            base_m = arms[f"YES_{bname}_BASE"]
            for fkey in ("BASE", "F_NO_BUST20", "R4", "BOTH", "UNION"):
                seed_i += 5
                ak = f"YES_{bname}_{fkey}"
                r = eval_f3_cell(f3_df, arms[ak], base_m, seed_i)
                u_out[ak] = r
                formal_cells.append({
                    "id": f"F2_F3__{uname}__{ak}", "family": "F2_F3",
                    "p_raw": r.get("roi_ceil_gid", {}).get("p_le0") if r.get("n", 0) else None,
                    "metric": r.get("roi_ceil_gid", {}).get("roi") if r.get("n", 0) else None,
                    "n": r.get("n", 0),
                })
        # 8 High-NO arms
        for ak in ("NO_HIGH_92", "NO_HIGH_94", "NO_HIGH_95", "NO_Z20", "NO_Z25", "NO_HIGH_92_R5", "NO_HIGH_94_R5", "NO_Z20_R5"):
            seed_i += 5
            r = eval_f3_cell(f3_df, arms[ak], arms["BASE_NO_80_90"], seed_i)
            u_out[ak] = r
            formal_cells.append({
                "id": f"F2_F3__{uname}__{ak}", "family": "F2_F3",
                "p_raw": r.get("roi_ceil_gid", {}).get("p_le0") if r.get("n", 0) else None,
                "metric": r.get("roi_ceil_gid", {}).get("roi") if r.get("n", 0) else None,
                "n": r.get("n", 0),
            })
        # 2 wider YES bands on ALL x 4 filters = 8
        if uname == "ALL":
            for bname in ("GE85", "GE90"):
                base_m = arms[f"YES_{bname}_BASE"]
                u_out[f"YES_{bname}_BASE"] = eval_f3_cell(f3_df, base_m, base_m, seed_i + 1)
                for fkey in ("F_NO_BUST20", "R4", "BOTH", "UNION"):
                    seed_i += 5
                    ak = f"YES_{bname}_{fkey}"
                    r = eval_f3_cell(f3_df, arms[ak], base_m, seed_i)
                    u_out[ak] = r
                    formal_cells.append({
                        "id": f"F2_F3__{uname}__{ak}", "family": "F2_F3",
                        "p_raw": r.get("roi_ceil_gid", {}).get("p_le0") if r.get("n", 0) else None,
                        "metric": r.get("roi_ceil_gid", {}).get("roi") if r.get("n", 0) else None,
                        "n": r.get("n", 0),
                    })
        f3_res[uname] = u_out
    out["f3_taker"] = f3_res

    # Sensitivity check: exact 7cba1bb9f replication (both closed [0.80,0.90] and half-open [0.80,0.90) inc-DNP)
    sy_i = f3_inc_dnp["side_yes"].to_numpy() == 1
    ask_i = f3_inc_dnp["ask"].to_numpy()
    m_base_i = sy_i & (ask_i >= 0.80) & (ask_i <= 0.90)
    m_fnb_i = m_base_i & f3_inc_dnp["f_no_bust20"].to_numpy(dtype=bool)
    m_base_ho = sy_i & (ask_i >= 0.80) & (ask_i < 0.90)
    m_fnb_ho = m_base_ho & f3_inc_dnp["f_no_bust20"].to_numpy(dtype=bool)
    out["f3_mr75_inc_dnp_sensitivity"] = {
        "YES_80_90_BASE": eval_f3_cell(f3_inc_dnp, m_base_i, m_base_i, 55000),
        "YES_80_90_F_NO_BUST20": eval_f3_cell(f3_inc_dnp, m_fnb_i, m_base_i, 55010),
        "YES_80_90_HALFOPEN_BASE": eval_f3_cell(f3_inc_dnp, m_base_ho, m_base_ho, 55020),
        "YES_80_90_HALFOPEN_F_NO_BUST20": eval_f3_cell(f3_inc_dnp, m_fnb_ho, m_base_ho, 55030),
    }

    # --- Family 3: Matched-Player / Matched-Game Swaps ---
    log("Evaluating Family 3: Matched-Player / Matched-Game Swaps...")
    out["matched_swaps_hist"] = run_matched_swaps(hist_df, "p_ref", is_f3=False, seed_base=60000)
    swaps_f3 = run_matched_swaps(f3_df, "ask", is_f3=True, seed_base=65000)
    out["matched_swaps_f3"] = swaps_f3
    for sname in ("SWAP_YES_BASE", "SWAP_YES_F_NO_BUST20", "SWAP_YES_R4", "SWAP_YES_BOTH", "SWAP_NO_HIGH_92", "SWAP_NO_HIGH_94"):
        r = swaps_f3.get(sname, {"n": 0})
        formal_cells.append({
            "id": f"F3_SWAP__{sname}", "family": "F3_SWAP",
            "p_raw": r.get("roi_diff_gid", {}).get("p") if r.get("n", 0) else None,
            "metric": r.get("delta_roi_ceil_pp"), "n": r.get("n", 0),
        })

    # --- Exact-on-N Diagnostic by Stat ---
    log("Computing Exact-on-N boundary bust diagnostics...")
    eon = {}
    for pname, pdf, pcol in [("HIST_F1F2", hist_df, "p_ref"), ("F3_DEC2026", f3_df, "ask")]:
        p_out = {}
        for sname, sval in [("NO_80_90", (0, 0.80, 0.90)), ("NO_GE92", (0, 0.92, 0.99)), ("YES_80_90", (1, 0.80, 0.90)), ("YES_GE92", (1, 0.92, 0.99))]:
            sy_v, lo, hi = sval
            m_all = (pdf["side_yes"] == sy_v) & (pdf[pcol] >= lo) & (pdf[pcol] <= hi)
            by_st = {"ALL": exact_on_n_stats(pdf, m_all.to_numpy())}
            for st in STATS:
                by_st[st] = exact_on_n_stats(pdf, (m_all & (pdf["stat"] == st)).to_numpy())
            p_out[sname] = by_st
        eon[pname] = p_out
    out["exact_on_n_diagnostic"] = eon

    # --- Family 4: shadow_quotes.db Maker Adverse-Selection Sim ---
    log("Evaluating Family 4: shadow_quotes.db Maker Adverse-Selection Sim...")
    maker_res, maker_cells = run_shadow_maker_sim(played_priors, res_map, hist_log, name_to_pid)
    out["shadow_maker_sim"] = maker_res
    formal_cells.extend(maker_cells)

    # --- Multiplicity (BH & Holm across all N_cells=110) ---
    assert len(formal_cells) == 110, f"Expected 110 formal cells, got {len(formal_cells)}"
    bh, holm = bh_holm([c["p_raw"] for c in formal_cells])
    for i, c in enumerate(formal_cells):
        c["q_bh"] = bh[i]
        c["p_holm"] = holm[i]
    out["n_formal_cells"] = len(formal_cells)
    out["formal_cells"] = formal_cells

    OUT_JSON.write_text(json.dumps(out, indent=2))
    log(f"Wrote {OUT_JSON} ({OUT_JSON.stat().st_size/1024:.1f} KB), N_cells={len(formal_cells)}")

    # Print concise highlights
    print("\n=== MR-75 REPLICATION (YES 0.80-0.90 F_NO_BUST20) ===")
    for lbl, r in [
        ("F3_PLAYED_ALL", f3_res["ALL"]["YES_80_90_F_NO_BUST20"]),
        ("F3_INC_DNP_SENS", out["f3_mr75_inc_dnp_sensitivity"]["YES_80_90_F_NO_BUST20"]),
        ("F3_PLAYED_ROT20", f3_res["ROT20"]["YES_80_90_F_NO_BUST20"]),
    ]:
        rc = r.get("roi_ceil_gid", {})
        print(f"  {lbl}: n={r.get('n')}, games={r.get('n_games')}, days={r.get('n_days')}, bust={r.get('bust_rate',0)*100:.2f}% (diff {r.get('bust_diff_pp',0):+.2f}pp), ROI_ceil={rc.get('roi',0)*100:+.2f}% CI={rc.get('ci95')}")

    print("\n=== SIGNIFICANT FORMAL CELLS (q_bh <= 0.15) ===")
    for c in sorted([x for x in formal_cells if x["q_bh"] is not None and x["q_bh"] <= 0.15], key=lambda x: x["p_raw"]):
        print(f"  {c['id']}: n={c['n']}, metric={c['metric']}, p={c['p_raw']:.4f}, q_bh={c['q_bh']:.4f}, p_holm={c['p_holm']:.4f}")


if __name__ == "__main__":
    main()
