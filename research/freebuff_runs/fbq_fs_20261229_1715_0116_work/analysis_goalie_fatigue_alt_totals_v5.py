#!/usr/bin/env python3
"""FBQ-FS-20261229-1715-0116: goalie_fatigue_alt_totals NEW variants V5 (walk-forward, ALL focus).

Proposes and tests NEW preregistered variants (T1..T12) plus three prior anchor controls
(V0_baseline_ge35_le2, N17_rest_le2_sa25, Q7_fatigue_team_lowsave) on NHL alt-total markets:
  - F1 train 2023-24 -> test 2024-25 (real sportsbook alt odds)
  - F2 train 2023-24+2024-25 -> test 2025-26 (real sportsbook alt odds)
  - F3 train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real Kalshi asks (<=2026-12-26)
NEW interaction axes: opponent expected-goals (xG / high-danger xG) quality, own team xG,
pace volatility (pace_cv), schedule density, rolling scoring environment (total_mean),
team/opponent PDO (cold/hot), prior-game save% / GSAA hot form, opposing starter short rest,
and own team low shooting%.
Also evaluates near-miss lines and the inverse (UNDER) side, and line-regime universes
(near_main / above_main / below_main).

Research only. Reads compact derived panels only. No bets/orders/APIs/DB writes/live edits.
"""
from __future__ import annotations
import json, math, os, sys, time
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import numpy as np
import pandas as pd

T0 = time.time()
ET = ZoneInfo("America/New_York")
SEED = 20261231
B_BOOT = 2000
LAM_RIDGE = 50.0
FEE_TAKER = 0.07
TOTAL_LINES = [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]
PRIMARY_VARIANT = "T1_fatigue_x_high_xgf_opp"

def log(msg):
    import resource
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time()-T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)

IN_ENV = os.environ.get("AGENT37_INPUT_DIR")
OUT_ENV = os.environ.get("AGENT37_OUTPUT_DIR")
if IN_ENV:
    IN_DIR = Path(IN_ENV)
else:
    IN_DIR = Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1715_0116_work/inputs")
if OUT_ENV:
    OUT_DIR = Path(OUT_ENV)
else:
    OUT_DIR = Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1715_0116_work/local_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)

def find_input(name):
    p = IN_DIR / name
    if p.exists():
        return p
    hits = list(IN_DIR.rglob(name))
    if not hits:
        raise FileNotFoundError(f"missing input {name} under {IN_DIR}")
    return hits[0]

# ---------------------------------------------------------------- helpers
def sp_logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))

def sp_expit(x):
    x = np.asarray(x, dtype=float)
    return np.where(x >= 0, 1.0 / (1.0 + np.exp(-x)), np.exp(x) / (1.0 + np.exp(x)))

def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def safe(x, nd=8):
    try:
        v = float(x)
        if not np.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None

def _codes(cl):
    cl = pd.Series(cl).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    return codes, len(uniq)

def boot_mean(vals, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    v = np.asarray(vals, dtype=float)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(v)
    v, cl = v[ok], cl[ok]
    n = len(v)
    if n == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    codes, C = _codes(cl)
    mean = float(v.mean())
    if C < 2:
        return {"n": n, "mean": mean, "ci95": [None, None], "p": None, "n_clusters": C}
    s = np.bincount(codes, weights=v, minlength=C)
    c = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    draws = s[idx].sum(1) / c[idx].sum(1)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (B + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (B + 1))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1) / (B + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (B + 1))))
    return {"n": n, "mean": mean, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}

def boot_ratio(profit, cost, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    profit = np.asarray(profit, dtype=float)
    cost = np.asarray(cost, dtype=float)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(profit) & np.isfinite(cost)
    profit, cost, cl = profit[ok], cost[ok], cl[ok]
    n = len(profit)
    tot_c = float(cost.sum())
    if n == 0 or tot_c <= 0:
        return {"n": n, "roi": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    codes, C = _codes(cl)
    roi = float(profit.sum() / tot_c)
    if C < 2:
        return {"n": n, "roi": roi, "ci95": [None, None], "p": None, "n_clusters": C}
    pc = np.bincount(codes, weights=profit, minlength=C)
    cc = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = pc[idx].sum(1)
    den = cc[idx].sum(1)
    okd = den > 0
    draws = num[okd] / den[okd]
    if len(draws) == 0:
        return {"n": n, "roi": roi, "ci95": [None, None], "p": None, "n_clusters": C}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (len(draws) + 1))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (len(draws) + 1))))
    return {"n": n, "roi": roi, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}

def boot_diff_share(g, m, cl, B=B_BOOT, seed=SEED):
    """Cluster-bootstrap difference in mean g between trigger (m=1) and non-trigger (m=0)."""
    g = np.asarray(g, dtype=float); m = np.asarray(m, dtype=bool)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(g)
    g, m, cl = g[ok], m[ok], cl[ok]
    n1, n0 = int(m.sum()), int((~m).sum())
    if n1 == 0 or n0 == 0:
        return {"diff": None, "ci95": [None, None], "p": None}
    diff = float(g[m].mean() - g[~m].mean())
    codes, C = _codes(cl)
    if C < 2:
        return {"diff": diff, "ci95": [None, None], "p": None}
    s1 = np.bincount(codes, weights=np.where(m, g, 0.0), minlength=C)
    c1 = np.bincount(codes, weights=m.astype(float), minlength=C)
    s0 = np.bincount(codes, weights=np.where(~m, g, 0.0), minlength=C)
    c0 = np.bincount(codes, weights=(~m).astype(float), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n1b = c1[idx].sum(1); n0b = c0[idx].sum(1)
    okd = (n1b > 0) & (n0b > 0)
    draws = s1[idx].sum(1)[okd] / n1b[okd] - s0[idx].sum(1)[okd] / n0b[okd]
    if len(draws) == 0:
        return {"diff": diff, "ci95": [None, None], "p": None}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (len(draws) + 1))))
    return {"diff": diff, "ci95": [float(lo), float(hi)], "p": p}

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

def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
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

def ece_10bin(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    if len(p) == 0:
        return None, []
    bins = np.clip((p * 10).astype(int), 0, 9)
    tot = 0.0; rows = []
    for b in range(10):
        m = bins == b
        if m.sum() == 0:
            continue
        mp = float(p[m].mean()); my = float(y[m].mean()); n = int(m.sum())
        tot += (n / len(p)) * abs(mp - my)
        rows.append({"bin": b / 10.0, "n": n, "mean_p": safe(mp), "y_rate": safe(my)})
    return float(tot), rows

def fit_logit_offset_1d(f, y, offset, lam=LAM_RIDGE):
    f = np.asarray(f, float); y = np.asarray(y, float); offset = np.asarray(offset, float)
    ok = np.isfinite(f) & np.isfinite(y) & np.isfinite(offset)
    f, y, offset = f[ok], y[ok], offset[ok]
    if len(f) == 0 or f.std() < 1e-12:
        return 0.0
    b = 0.0
    for _ in range(30):
        p = sp_expit(offset + b * f)
        g = float(np.sum((p - y) * f) + lam * b)
        h = float(np.sum(p * (1 - p) * f * f) + lam)
        if h <= 0:
            break
        step = g / h
        b -= step
        if abs(step) < 1e-9:
            break
    return float(b)

def fit_b1_market(tr):
    tr = tr.copy()
    Xt = np.column_stack([np.ones(len(tr)), tr["close_tot"].to_numpy(float),
                          sp_logit(tr["close_p_over"].to_numpy(float))])
    yt = tr["total"].to_numpy(float)
    bt = np.linalg.lstsq(Xt, yt, rcond=None)[0]
    rt = yt - Xt @ bt
    return {"bt": bt, "rt": rt, "res_sd": float(rt.std(ddof=0))}

def predict_b1_lines(mod, games, lines=TOTAL_LINES):
    g = games.copy()
    Xt = np.column_stack([np.ones(len(g)), g["close_tot"].to_numpy(float),
                          sp_logit(g["close_p_over"].to_numpy(float))])
    mu = Xt @ mod["bt"]
    rt = mod["rt"]
    out = {}
    for L in lines:
        out[L] = np.array([np.mean(rt > (L - m)) for m in mu], dtype=float)
    out["_mu"] = mu
    return out

# ---------------------------------------------------------------- variant definitions
VARIANT_DEFS = [
 ("V0_baseline_ge35_le2", "ANCHOR (prior 0020 baseline): either starter prev SA>=35 and rest<=2"),
 ("N17_rest_le2_sa25", "ANCHOR (prior 0044 primary): either starter rest<=2 AND prev SA>=25"),
 ("Q7_fatigue_team_lowsave", "ANCHOR (prior 0068 primary): (tired home starter & home save_pct<0.90) OR (tired away starter & away save_pct<0.90)"),
 ("T1_fatigue_x_high_xgf_opp", "PRIMARY: (tired home starter & away team_xgf>=0.66) OR (tired away starter & home team_xgf>=0.66) (tired goalie faces high-xG opponent)"),
 ("T2_fatigue_x_high_hdxgf_opp", "NEW: (tired home starter & away team_hd_xgf>=0.26) OR (tired away starter & home team_hd_xgf>=0.26) (tired goalie faces high-danger xG opponent)"),
 ("T3_fatigue_x_low_xgf_own", "NEW: (tired home starter & home team_xgf<=0.59) OR (tired away starter & away team_xgf<=0.59) (tired goalie's own team low xG)"),
 ("T4_fatigue_x_pace_cv_high", "NEW: N17-trigger AND pace_cv>=0.14 (high game-to-game pace volatility)"),
 ("T5_fatigue_x_schedule_density_ge35", "NEW: N17-trigger AND schedule_density>=3.5 (congested schedule beyond 3-in-4)"),
 ("T6_fatigue_x_total_mean_ge66", "NEW: N17-trigger AND total_mean>=6.6 (high rolling scoring environment)"),
 ("T7_fatigue_x_team_pdo_low", "NEW: (tired home starter & home pdo<=0.98) OR (tired away starter & away pdo<=0.98) (tired goalie's team cold PDO)"),
 ("T8_fatigue_x_opp_pdo_high", "NEW: (tired home starter & away pdo>=1.02) OR (tired away starter & home pdo>=1.02) (opponent hot PDO)"),
 ("T9_fatigue_x_prev_save_hot", "NEW: (tired home starter & gw_prev_save_pct_h>=0.95) OR (tired away starter & gw_prev_save_pct_a>=0.95) (tired starter coming off a high-save% game)"),
 ("T10_fatigue_x_prev_gsaa_hot", "NEW: (tired home starter & gw_prev_gsaa1_h>=1.0) OR (tired away starter & gw_prev_gsaa1_a>=1.0) (tired starter coming off a standout GSAA game)"),
 ("T11_fatigue_x_opp_short_rest", "NEW: (tired home starter & away starter rest<=2) OR (tired away starter & home starter rest<=2) (N17-trigger side faces opposing starter also on short rest)"),
 ("T12_fatigue_x_team_shoot_low", "NEW: (tired home starter & home shooting_pct<=0.10) OR (tired away starter & away shooting_pct<=0.10) (tired goalie's team low shooting%)"),
]
VARIANT_IDS = [v[0] for v in VARIANT_DEFS]

def add_variant_flags(g):
    d = g.copy()
    def _num(name, default):
        if name not in d.columns:
            return pd.Series(default, index=d.index, dtype=float)
        return pd.to_numeric(d[name], errors="coerce").fillna(default)
    sa_h = _num("gw_prev_sa_h", 27); sa_a = _num("gw_prev_sa_a", 27)
    r_h = _num("gw_prev_rest_h", 30); r_a = _num("gw_prev_rest_a", 30)
    sv3_h = _num("gw_prev_sv3_h", 0.9); sv3_a = _num("gw_prev_sv3_a", 0.9)
    sev_h = _num("gw_fatigue_severity_h", 0); sev_a = _num("gw_fatigue_severity_a", 0)
    fat_h = _num("gw_fatigue_h", 0); fat_a = _num("gw_fatigue_a", 0)
    tif = _num("three_in_four_any", 0)
    cr = _num("close_rate", 0.40)
    sd = _num("total_sd", 2.08)
    pf_h = _num("ppg_for_h", 0.67); pf_a = _num("ppg_for_a", 0.67)
    pa_h = _num("ppg_against_h", 0.67); pa_a = _num("ppg_against_a", 0.67)
    sp_h = _num("save_pct_h", 0.89); sp_a = _num("save_pct_a", 0.89)
    sl_h = _num("shots_allowed_h", 28.8); sl_a = _num("shots_allowed_a", 28.8)
    msd = _num("margin_sd", 2.35)
    pdo_h = _num("pdo_h", 1.0); pdo_a = _num("pdo_a", 1.0)
    xgf_h = _num("team_xgf_h", 0.63); xgf_a = _num("team_xgf_a", 0.63)
    hdx_h = _num("team_hd_xgf_h", 0.25); hdx_a = _num("team_hd_xgf_a", 0.25)
    pcv = _num("pace_cv", 0.127)
    schem = _num("schedule_density", 3.0)
    tmean = _num("total_mean", 6.2)
    prevsv_h = _num("gw_prev_save_pct_h", 0.90); prevsv_a = _num("gw_prev_save_pct_a", 0.90)
    gsaa_h = _num("gw_prev_gsaa1_h", 0.0); gsaa_a = _num("gw_prev_gsaa1_a", 0.0)
    shp_h = _num("shooting_pct_h", 0.108); shp_a = _num("shooting_pct_a", 0.108)
    d["V0_baseline_ge35_le2"] = ((fat_h > 0) | (fat_a > 0)).astype(float)
    t_h = (r_h <= 2) & (sa_h >= 25)
    t_a = (r_a <= 2) & (sa_a >= 25)
    t = t_h | t_a
    d["N17_rest_le2_sa25"] = t.astype(float)
    d["Q7_fatigue_team_lowsave"] = ((t_h & (sp_h < 0.90)) | (t_a & (sp_a < 0.90))).astype(float)
    d["T1_fatigue_x_high_xgf_opp"] = ((t_h & (xgf_a >= 0.66)) | (t_a & (xgf_h >= 0.66))).astype(float)
    d["T2_fatigue_x_high_hdxgf_opp"] = ((t_h & (hdx_a >= 0.26)) | (t_a & (hdx_h >= 0.26))).astype(float)
    d["T3_fatigue_x_low_xgf_own"] = ((t_h & (xgf_h <= 0.59)) | (t_a & (xgf_a <= 0.59))).astype(float)
    d["T4_fatigue_x_pace_cv_high"] = (t & (pcv >= 0.14)).astype(float)
    d["T5_fatigue_x_schedule_density_ge35"] = (t & (schem >= 3.5)).astype(float)
    d["T6_fatigue_x_total_mean_ge66"] = (t & (tmean >= 6.6)).astype(float)
    d["T7_fatigue_x_team_pdo_low"] = ((t_h & (pdo_h <= 0.98)) | (t_a & (pdo_a <= 0.98))).astype(float)
    d["T8_fatigue_x_opp_pdo_high"] = ((t_h & (pdo_a >= 1.02)) | (t_a & (pdo_h >= 1.02))).astype(float)
    d["T9_fatigue_x_prev_save_hot"] = ((t_h & (prevsv_h >= 0.95)) | (t_a & (prevsv_a >= 0.95))).astype(float)
    d["T10_fatigue_x_prev_gsaa_hot"] = ((t_h & (gsaa_h >= 1.0)) | (t_a & (gsaa_a >= 1.0))).astype(float)
    d["T11_fatigue_x_opp_short_rest"] = ((t_h & (r_a <= 2)) | (t_a & (r_h <= 2))).astype(float)
    d["T12_fatigue_x_team_shoot_low"] = ((t_h & (shp_h <= 0.10)) | (t_a & (shp_a <= 0.10))).astype(float)
    return d

# ledger
LEDGER = []

def add_test(variant, family, fold, universe, side, metric, n, n_games, n_dates,
             effect, ci_gid, ci_date, p_gid, p_date, formal=True, note=""):
    LEDGER.append({
        "variant_id": variant, "family": family, "fold": fold,
        "universe": universe, "side": side, "metric": metric,
        "n": int(n), "n_games": int(n_games), "n_dates": int(n_dates),
        "effect": safe(effect), "ci_gid_lo": safe((ci_gid or [None, None])[0]),
        "ci_gid_hi": safe((ci_gid or [None, None])[1]),
        "ci_date_lo": safe((ci_date or [None, None])[0]),
        "ci_date_hi": safe((ci_date or [None, None])[1]),
        "p_gid": safe(p_gid), "p_date": safe(p_date),
        "formal": bool(formal), "note": note,
    })

def descriptive_variant(games, vid, fold):
    m = games[vid].to_numpy(float) >= 1
    y = games["total"].to_numpy(float)
    if m.sum() == 0 or (~m).sum() == 0:
        return {"trigger_games": int(m.sum()), "n_games": int(len(games)),
                "mean_total_trigger": None, "mean_total_non": None, "diff": None,
                "ci_gid": [None, None], "ci_date": [None, None], "p_gid": None, "p_date": None}
    gid = games["gid"].astype(str).to_numpy()
    date = games["date"].astype(str).to_numpy()
    diff = float(y[m].mean() - y[~m].mean())
    n1, n0 = int(m.sum()), int((~m).sum())
    w = np.where(m, 1.0 / n1, -1.0 / n0)
    contrib = w * (y - np.where(m, y[m].mean(), y[~m].mean()))
    def boot_contrib(cl):
        codes, C = _codes(cl)
        if C < 2:
            return [None, None], None
        s = np.bincount(codes, weights=contrib, minlength=C)
        rng = np.random.default_rng(SEED + (abs(hash((vid, fold))) % 10000))
        idx = rng.integers(0, C, size=(B_BOOT, C))
        draws = s[idx].sum(1)
        lo, hi = np.quantile(draws, [0.025, 0.975])
        p0 = float((np.sum(draws <= 0.0) + 1) / (B_BOOT + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (B_BOOT + 1))))
        return [float(lo), float(hi)], p
    cig, pg = boot_contrib(gid)
    cid, pd_ = boot_contrib(date)
    add_test(vid, "DESC", fold, "all_games", "mean_total", "diff_total", len(games),
             games["gid"].nunique(), games["date"].nunique(), diff, cig, cid, pg, pd_,
             formal=(n1 >= 10 and len(games) >= 20),
             note=f"trigger_games={n1}; non={n0}")
    return {"trigger_games": n1, "n_games": int(len(games)),
            "trigger_share": safe(n1 / len(games)),
            "mean_total_trigger": safe(y[m].mean()), "mean_total_non": safe(y[~m].mean()),
            "diff": safe(diff), "ci_gid": cig, "ci_date": cid, "p_gid": safe(pg), "p_date": safe(pd_)}

def eval_roi_cells(df, vid, fold, price_mode):
    out = {}
    if len(df) == 0:
        return out
    m = df[vid].to_numpy(float) >= 1
    if m.sum() == 0:
        return out
    d = df[m].copy()
    rel = d["line"].to_numpy(float) - d["main_line"].to_numpy(float)
    universes = [
        ("all", np.ones(len(d), bool)),
        ("near_main", np.abs(rel) <= 1.0 + 1e-9),
        ("above_main", rel >= 1.5 - 1e-9),
        ("below_main", rel <= -1.5 + 1e-9),
    ]
    for universe, umask in universes:
        for side in ["over", "under"]:
            msg = d[umask].copy()
            if len(msg) == 0:
                continue
            if price_mode == "hist_sportsbook":
                y = (msg["total"].to_numpy(float) > msg["line"].to_numpy(float)).astype(float)
                if side == "under":
                    y = 1.0 - y
                dec = msg["best_dec_over" if side == "over" else "best_dec_under"].to_numpy(float)
                profit = np.where(y == 1.0, dec - 1.0, -1.0)
                cost = np.ones_like(profit)
            else:
                y_yes = msg["y_yes"].to_numpy(float)
                y = y_yes if side == "over" else 1.0 - y_yes
                ask = (msg["ya"] if side == "over" else msg["na"]).to_numpy(float)
                fee = fee_taker_ceil(ask)
                profit = y - ask - fee
                cost = ask + fee
            gid = msg["gid"].astype(str).to_numpy()
            date = msg["date"].astype(str).to_numpy()
            bg = boot_ratio(profit, cost, gid, B=B_BOOT, seed=SEED + 11, direction="gt0")
            bd = boot_ratio(profit, cost, date, B=B_BOOT, seed=SEED + 12, direction="gt0")
            key = f"{universe}_{side}"
            rec = {"n": int(len(msg)), "n_games": int(pd.Series(gid).nunique()),
                   "n_dates": int(pd.Series(date).nunique()),
                   "hit": safe(float(y.mean())),
                   "mean_cost": safe(float(cost.mean())),
                   "roi": safe(bg.get("roi")),
                   "roi_ci_gid": [safe(x) for x in (bg.get("ci95") or [None, None])],
                   "roi_ci_date": [safe(x) for x in (bd.get("ci95") or [None, None])],
                   "p_gid": safe(bg.get("p")), "p_date": safe(bd.get("p"))}
            out[key] = rec
            add_test(vid, "ROI", fold, universe, side, "roi", len(msg),
                     pd.Series(gid).nunique(), pd.Series(date).nunique(),
                     bg.get("roi"), bg.get("ci95"), bd.get("ci95"), bg.get("p"), bd.get("p"),
                     formal=(len(msg) >= 20 and pd.Series(gid).nunique() >= 10),
                     note=f"price_mode={price_mode}")
    return out

def _near_group_stats(z, price_mode, seed_base):
    rec = {}
    if len(z) == 0:
        return {"n_lines": 0}
    near = z[z["near_miss"] == 1].copy()
    rec.update({
        "n_lines": int(len(z)),
        "n_games": int(z["gid"].nunique()),
        "near_miss_share": safe(float(z["near_miss"].mean())),
        "just_miss_over_share": safe(float(z["just_miss_over"].mean())),
        "just_make_over_share": safe(float(z["just_make_over"].mean())),
        "n_near_miss": int(len(near)),
    })
    if len(near) > 0:
        y_over = (near["total"].to_numpy(float) > near["line"].to_numpy(float)).astype(float)
        rec["near_miss_over_hit"] = safe(float(y_over.mean()))
        if price_mode == "hist_sportsbook":
            profit_over = np.where(y_over == 1.0, near["best_dec_over"].to_numpy(float) - 1.0, -1.0)
            profit_under = np.where(y_over == 0.0, near["best_dec_under"].to_numpy(float) - 1.0, -1.0)
            cost = np.ones_like(profit_over); cost_u = cost.copy()
        else:
            ask_o = near["ya"].to_numpy(float); ask_u = near["na"].to_numpy(float)
            fee_o = fee_taker_ceil(ask_o); fee_u = fee_taker_ceil(ask_u)
            profit_over = y_over - ask_o - fee_o
            profit_under = (1.0 - y_over) - ask_u - fee_u
            cost = ask_o + fee_o; cost_u = ask_u + fee_u
        gid = near["gid"].astype(str).to_numpy(); date = near["date"].astype(str).to_numpy()
        bg = boot_ratio(profit_over, cost, gid, B=min(B_BOOT, 1000), seed=seed_base + 1, direction="gt0")
        bd = boot_ratio(profit_over, cost, date, B=min(B_BOOT, 1000), seed=seed_base + 2, direction="gt0")
        bgu = boot_ratio(profit_under, cost_u, gid, B=min(B_BOOT, 1000), seed=seed_base + 3, direction="gt0")
        bdu = boot_ratio(profit_under, cost_u, date, B=min(B_BOOT, 1000), seed=seed_base + 4, direction="gt0")
        rec["near_miss_over_roi"] = safe(bg.get("roi"))
        rec["near_miss_over_roi_ci_gid"] = [safe(x) for x in (bg.get("ci95") or [None, None])]
        rec["near_miss_over_roi_p_gid"] = safe(bg.get("p"))
        rec["near_miss_over_roi_ci_date"] = [safe(x) for x in (bd.get("ci95") or [None, None])]
        rec["near_miss_over_roi_p_date"] = safe(bd.get("p"))
        rec["near_miss_under_roi"] = safe(bgu.get("roi"))
        rec["near_miss_under_roi_ci_gid"] = [safe(x) for x in (bgu.get("ci95") or [None, None])]
        rec["near_miss_under_roi_p_gid"] = safe(bgu.get("p"))
        rec["near_miss_under_roi_ci_date"] = [safe(x) for x in (bdu.get("ci95") or [None, None])]
        rec["near_miss_under_roi_p_date"] = safe(bdu.get("p"))
    return rec

def near_miss_stats(df, vid, fold, price_mode):
    if len(df) == 0:
        return {}
    d = df.copy()
    total = d["total"].to_numpy(float); line = d["line"].to_numpy(float)
    d["near_miss"] = (np.abs(total - line) == 0.5).astype(float)
    d["just_miss_over"] = (total == line - 0.5).astype(float)
    d["just_make_over"] = (total == line + 0.5).astype(float)
    m_trig = d[vid].to_numpy(float) >= 1
    res = {}
    seed_base = SEED + 500 + (abs(hash((vid, fold))) % 5000)
    for grp_name, gm in [("trigger", m_trig), ("non_trigger", ~m_trig)]:
        z = d[gm]
        rec = _near_group_stats(z, price_mode, seed_base + (0 if grp_name == "trigger" else 50))
        res[grp_name] = rec
        if grp_name == "trigger" and rec.get("n_near_miss", 0) > 0:
            for side_key in ["near_miss_over_roi", "near_miss_under_roi"]:
                add_test(vid, "NEAR_MISS", fold, "near_miss", side_key.replace("near_miss_", "").replace("_roi", ""),
                         "roi", rec["n_near_miss"], rec["n_games"], 0,
                         rec.get(side_key), rec.get(side_key + "_ci_gid"), rec.get(side_key + "_ci_date"),
                         rec.get(side_key + "_p_gid"), rec.get(side_key + "_p_date"),
                         formal=False, note=f"price_mode={price_mode}; ex-post near-miss subset diagnostic only (selection-biased)")
    # near-miss share difference trigger vs non-trigger (outcome-based diagnostic, formal=False)
    bs = boot_diff_share(d["near_miss"].to_numpy(float), m_trig,
                         d["gid"].astype(str).to_numpy(), B=min(B_BOOT, 1000), seed=seed_base + 99)
    bsd = boot_diff_share(d["near_miss"].to_numpy(float), m_trig,
                          d["date"].astype(str).to_numpy(), B=min(B_BOOT, 1000), seed=seed_base + 98)
    add_test(vid, "NEAR_MISS", fold, "all", "over", "near_miss_share_diff",
             len(d), d["gid"].nunique(), d["date"].nunique(),
             bs.get("diff"), bs.get("ci95"), bsd.get("ci95"), bs.get("p"), bsd.get("p"),
             formal=False, note=f"price_mode={price_mode}; trigger minus non-trigger near-miss share (ex-post diagnostic)")
    res["near_miss_share_diff"] = {"trigger_minus_non": safe(bs.get("diff")),
                                   "ci_gid": [safe(x) for x in (bs.get("ci95") or [None, None])],
                                   "p_gid": safe(bs.get("p")),
                                   "ci_date": [safe(x) for x in (bsd.get("ci95") or [None, None])],
                                   "p_date": safe(bsd.get("p"))}
    return res

# ---------------------------------------------------------------- load inputs
log(f"loading compact inputs from {IN_DIR}")
hg = pd.read_parquet(find_input("hist_games.parquet"))
hg["gid"] = hg["gid"].astype(str); hg["date"] = hg["date"].astype(str)
hist_alt = pd.read_parquet(find_input("hist_alt_totals.parquet"))
hist_alt["gid"] = hist_alt["gid"].astype(str); hist_alt["date"] = hist_alt["date"].astype(str)
f3 = pd.read_parquet(find_input("f3_panel.parquet"))
if "total" not in f3.columns:
    if "total_map" in f3.columns:
        f3["total"] = pd.to_numeric(f3["total_map"], errors="coerce")
    else:
        f3["total"] = pd.to_numeric(f3["home_score_map"], errors="coerce") + pd.to_numeric(f3["away_score_map"], errors="coerce")
f3["gid"] = f3["gid"].astype(str); f3["date"] = f3["date"].astype(str); f3["sd"] = f3["sd"].astype(str)
coverage = json.load(open(find_input("coverage_audit.json")))
maker_sim = json.load(open(find_input("maker_sim.json")))

hg = add_variant_flags(hg)
f3_tot = f3[f3["market"] == "total"].copy().reset_index(drop=True)
f3_tot = add_variant_flags(f3_tot)
f3_games = f3_tot.drop_duplicates("gid").copy().reset_index(drop=True)
log(f"loaded hist={hg.shape} alt={hist_alt.shape} f3_total={f3_tot.shape} f3_games={len(f3_games)}")

FOLDS = {
    "F1": {"train": ["2023-24"], "test": ["2024-25"]},
    "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]},
    "F3": {"train": ["2023-24", "2024-25", "2025-26"], "test": ["2026-27_dec"]},
}

results = {
    "study": "FBQ-FS-20261229-1715-0116",
    "family": "goalie_fatigue_alt_totals",
    "title": "Goalie fatigue alternate-total NEW interaction variants V5 (NHL real alt odds + Dec-2026 Kalshi real asks)",
    "generated": datetime.now(ET).isoformat(timespec="seconds"),
    "seed": SEED, "bootstrap_B": B_BOOT,
    "primary_variant": PRIMARY_VARIANT,
    "variants": [{"id": a, "description": b} for a, b in VARIANT_DEFS],
    "data_coverage": coverage,
    "maker_sim": maker_sim,
    "hist_results": {"folds": {}},
    "f3_results": {},
}

# ---------------------------------------------------------------- historical folds
for fold, fdef in [("F1", FOLDS["F1"]), ("F2", FOLDS["F2"])]:
    log(f"=== {fold} train={fdef['train']} test={fdef['test']}")
    tr_g = hg[hg["season"].isin(fdef["train"])].copy().reset_index(drop=True)
    te_g = hg[hg["season"].isin(fdef["test"])].copy().reset_index(drop=True)
    b1 = fit_b1_market(tr_g)
    tr_pred = predict_b1_lines(b1, tr_g)
    te_pred = predict_b1_lines(b1, te_g)
    def make_tickers(games, pred):
        parts = []
        for L in TOTAL_LINES:
            z = games[["gid", "date", "season", "total", "close_tot", "close_p_over"] + VARIANT_IDS].copy()
            z["line"] = L
            z["main_line"] = z["close_tot"].to_numpy(float)
            z["y_yes"] = (z["total"].to_numpy(float) > L).astype(float)
            z["fair_b1_yes"] = np.clip(pred[L], 0.005, 0.995)
            z["offset_logit"] = sp_logit(z["fair_b1_yes"].to_numpy(float))
            parts.append(z)
        return pd.concat(parts, ignore_index=True)
    tr_tick = make_tickers(tr_g, tr_pred)
    te_tick = make_tickers(te_g, te_pred)
    alt = hist_alt[hist_alt["season"].isin(fdef["test"])].copy()
    alt = alt.merge(te_g[["gid"] + VARIANT_IDS], on="gid", how="left")
    log(f"{fold}: train_games={len(tr_g)} test_games={len(te_g)} tr_tick={len(tr_tick)} te_tick={len(te_tick)} alt_test={len(alt)} alt_games={alt['gid'].nunique()}")
    fold_out = {
        "train_seasons": fdef["train"], "test_season": fdef["test"],
        "train_games": int(len(tr_g)), "test_games": int(len(te_g)),
        "alt_rows_test": int(len(alt)), "alt_games_test": int(alt["gid"].nunique()),
        "b1_coef": {"const": safe(b1["bt"][0]), "close_tot": safe(b1["bt"][1]),
                    "logit_close_p_over": safe(b1["bt"][2]), "res_sd": safe(b1["res_sd"])},
        "variants": {}
    }
    cal_mask = (te_tick["fair_b1_yes"] >= 0.10) & (te_tick["fair_b1_yes"] <= 0.90)
    cal_df = te_tick[cal_mask].copy()
    for vid in VARIANT_IDS:
        trm = tr_tick[(tr_tick["fair_b1_yes"] >= 0.10) & (tr_tick["fair_b1_yes"] <= 0.90)].copy()
        b_coef = fit_logit_offset_1d(trm[vid].to_numpy(float), trm["y_yes"].to_numpy(float),
                                     trm["offset_logit"].to_numpy(float), LAM_RIDGE)
        p_var = np.clip(sp_expit(cal_df["offset_logit"].to_numpy(float) + b_coef * cal_df[vid].to_numpy(float)), 0.005, 0.995)
        y_cal = cal_df["y_yes"].to_numpy(float)
        p_b1 = np.clip(cal_df["fair_b1_yes"].to_numpy(float), 0.005, 0.995)
        db = (p_b1 - y_cal) ** 2 - (p_var - y_cal) ** 2
        dl = (-(y_cal * np.log(p_b1) + (1 - y_cal) * np.log(1 - p_b1))
              + (y_cal * np.log(p_var) + (1 - y_cal) * np.log(1 - p_var)))
        gid_c = cal_df["gid"].astype(str).to_numpy(); date_c = cal_df["date"].astype(str).to_numpy()
        bg = boot_mean(db, gid_c, B=B_BOOT, seed=SEED + 31, direction="gt0")
        bd = boot_mean(db, date_c, B=B_BOOT, seed=SEED + 32, direction="gt0")
        lg = boot_mean(dl, gid_c, B=B_BOOT, seed=SEED + 33, direction="gt0")
        ld = boot_mean(dl, date_c, B=B_BOOT, seed=SEED + 34, direction="gt0")
        cal_rec = {
            "n": int(len(cal_df)), "n_games": int(pd.Series(gid_c).nunique()),
            "n_dates": int(pd.Series(date_c).nunique()),
            "coef_b": safe(b_coef),
            "brier_b1": safe(float(((p_b1 - y_cal) ** 2).mean())),
            "brier_model": safe(float(((p_var - y_cal) ** 2).mean())),
            "logloss_b1": safe(float((-(y_cal * np.log(p_b1) + (1 - y_cal) * np.log(1 - p_b1))).mean())),
            "logloss_model": safe(float((-(y_cal * np.log(p_var) + (1 - y_cal) * np.log(1 - p_var))).mean())),
            "dBrier": safe(bg.get("mean")), "dLogLoss": safe(lg.get("mean")),
            "dBrier_ci_gid": [safe(x) for x in (bg.get("ci95") or [None, None])],
            "dBrier_ci_date": [safe(x) for x in (bd.get("ci95") or [None, None])],
            "dLogLoss_ci_gid": [safe(x) for x in (lg.get("ci95") or [None, None])],
            "dLogLoss_ci_date": [safe(x) for x in (ld.get("ci95") or [None, None])],
            "p_dBrier_gid": safe(bg.get("p")), "p_dBrier_date": safe(bd.get("p")),
            "p_dLogLoss_gid": safe(lg.get("p")), "p_dLogLoss_date": safe(ld.get("p")),
            "ece_b1": safe(ece_10bin(p_b1, y_cal)[0]), "ece_model": safe(ece_10bin(p_var, y_cal)[0]),
        }
        calib_formal = bool(len(cal_df) >= 20 and int((tr_g[vid] >= 1).sum()) >= 20 and int((te_g[vid] >= 1).sum()) >= 10)
        add_test(vid, "CALIB", fold, "tickers_10_90", "yes", "dBrier", len(cal_df),
                 cal_rec["n_games"], cal_rec["n_dates"], bg.get("mean"), bg.get("ci95"), bd.get("ci95"),
                 bg.get("p"), bd.get("p"), formal=calib_formal, note=f"coef_b={b_coef:.5f}")
        add_test(vid, "CALIB", fold, "tickers_10_90", "yes", "dLogLoss", len(cal_df),
                 cal_rec["n_games"], cal_rec["n_dates"], lg.get("mean"), lg.get("ci95"), ld.get("ci95"),
                 lg.get("p"), ld.get("p"), formal=calib_formal, note=f"coef_b={b_coef:.5f}")
        alt_m = alt.copy()
        lut = te_tick.set_index(["gid", "line"])[["fair_b1_yes", "offset_logit"]]
        alt_m = alt_m.join(lut, on=["gid", "line"])
        alt_m["p_var_yes"] = np.clip(sp_expit(alt_m["offset_logit"].to_numpy(float) + b_coef * alt_m[vid].to_numpy(float)), 0.005, 0.995)
        alt_m["y_over"] = (alt_m["total"].to_numpy(float) > alt_m["line"].to_numpy(float)).astype(float)
        am_ok = alt_m["fair_p_over"].notna() & alt_m["p_var_yes"].notna()
        am = alt_m[am_ok]
        real_cal = {}
        if len(am) > 0:
            y_o = am["y_over"].to_numpy(float)
            p_mkt = np.clip(am["fair_p_over"].to_numpy(float), 0.005, 0.995)
            p_b1a = np.clip(am["fair_b1_yes"].to_numpy(float), 0.005, 0.995)
            p_va = np.clip(am["p_var_yes"].to_numpy(float), 0.005, 0.995)
            real_cal = {
                "n": int(len(am)),
                "brier_market_consensus": safe(float(((p_mkt - y_o) ** 2).mean())),
                "brier_b1": safe(float(((p_b1a - y_o) ** 2).mean())),
                "brier_model": safe(float(((p_va - y_o) ** 2).mean())),
                "logloss_market_consensus": safe(float((-(y_o * np.log(p_mkt) + (1 - y_o) * np.log(1 - p_mkt))).mean())),
                "logloss_b1": safe(float((-(y_o * np.log(p_b1a) + (1 - y_o) * np.log(1 - p_b1a))).mean())),
                "logloss_model": safe(float((-(y_o * np.log(p_va) + (1 - y_o) * np.log(1 - p_va))).mean())),
            }
        desc = descriptive_variant(te_g, vid, fold)
        alt_roi = alt_m.copy()
        alt_roi["main_line"] = alt_roi["close_tot"].astype(float)
        roi = eval_roi_cells(alt_roi, vid, fold, "hist_sportsbook")
        nm = near_miss_stats(alt_m, vid, fold, "hist_sportsbook")
        fold_out["variants"][vid] = {
            "trigger_train_games": int((tr_g[vid] >= 1).sum()),
            "trigger_test_games": int((te_g[vid] >= 1).sum()),
            "trigger_test_share": safe(float((te_g[vid] >= 1).mean())),
            "descriptive": desc, "calibration_ticker": cal_rec,
            "calibration_real_alt": real_cal, "roi": roi, "near_miss": nm,
        }
    results["hist_results"]["folds"][fold] = fold_out
    log(f"{fold} done; ledger rows={len(LEDGER)}")

# ---------------------------------------------------------------- F3 Dec-2026
log("=== F3 Dec-2026 KXNHLTOTAL real asks")
tr_g = hg[hg["season"].isin(FOLDS["F3"]["train"])].copy().reset_index(drop=True)
b1_f3 = fit_b1_market(tr_g)
tr_pred_f3 = predict_b1_lines(b1_f3, tr_g)
tr_tick_f3 = []
for L in TOTAL_LINES:
    z = tr_g[["gid", "date", "season", "total", "close_tot", "close_p_over"] + VARIANT_IDS].copy()
    z["line"] = L
    z["y_yes"] = (z["total"].to_numpy(float) > L).astype(float)
    z["fair_b1_yes"] = np.clip(tr_pred_f3[L], 0.005, 0.995)
    z["offset_logit"] = sp_logit(z["fair_b1_yes"].to_numpy(float))
    tr_tick_f3.append(z)
tr_tick_f3 = pd.concat(tr_tick_f3, ignore_index=True)
trm_f3 = tr_tick_f3[(tr_tick_f3["fair_b1_yes"] >= 0.10) & (tr_tick_f3["fair_b1_yes"] <= 0.90)].copy()
f3["line"] = pd.to_numeric(f3["line"], errors="coerce")
f3["main_line"] = pd.to_numeric(f3["main_line"], errors="coerce")
f3["y_yes"] = pd.to_numeric(f3["y_yes"], errors="coerce")
f3["fair_b1_yes"] = pd.to_numeric(f3["fair_b1_yes"], errors="coerce").clip(0.005, 0.995)
f3["offset_logit"] = sp_logit(f3["fair_b1_yes"].to_numpy(float))
f3_tot = f3[f3["market"] == "total"].copy().reset_index(drop=True)
f3_tot = add_variant_flags(f3_tot)
f3_tot["date"] = f3_tot["date"].astype(str)
f3_tot["main_line"] = pd.to_numeric(f3_tot["main_line"], errors="coerce")
f3_games = f3_tot.drop_duplicates("gid").copy().reset_index(drop=True)
cal_mask_f3 = (f3_tot["fair_b1_yes"] >= 0.10) & (f3_tot["fair_b1_yes"] <= 0.90)
cal_df_f3 = f3_tot[cal_mask_f3].copy()
f3_out = {
    "dates": int(f3_tot["sd"].nunique()) if "sd" in f3_tot.columns else int(f3_tot["date"].nunique()),
    "games": int(f3_tot["gid"].nunique()),
    "tickers": int(f3_tot["ticker"].nunique()),
    "rows": int(len(f3_tot)),
    "b1_coef": {"const": safe(b1_f3["bt"][0]), "close_tot": safe(b1_f3["bt"][1]),
                "logit_close_p_over": safe(b1_f3["bt"][2]), "res_sd": safe(b1_f3["res_sd"])},
    "variants": {}
}
for vid in VARIANT_IDS:
    b_coef = fit_logit_offset_1d(trm_f3[vid].to_numpy(float), trm_f3["y_yes"].to_numpy(float),
                                 trm_f3["offset_logit"].to_numpy(float), LAM_RIDGE)
    p_var = np.clip(sp_expit(cal_df_f3["offset_logit"].to_numpy(float) + b_coef * cal_df_f3[vid].to_numpy(float)), 0.005, 0.995)
    y_cal = cal_df_f3["y_yes"].to_numpy(float)
    p_b1 = np.clip(cal_df_f3["fair_b1_yes"].to_numpy(float), 0.005, 0.995)
    db = (p_b1 - y_cal) ** 2 - (p_var - y_cal) ** 2
    dl = (-(y_cal * np.log(p_b1) + (1 - y_cal) * np.log(1 - p_b1))
          + (y_cal * np.log(p_var) + (1 - y_cal) * np.log(1 - p_var)))
    gid_c = cal_df_f3["gid"].astype(str).to_numpy(); date_c = cal_df_f3["date"].astype(str).to_numpy()
    bg = boot_mean(db, gid_c, B=B_BOOT, seed=SEED + 41, direction="gt0")
    bd = boot_mean(db, date_c, B=B_BOOT, seed=SEED + 42, direction="gt0")
    lg = boot_mean(dl, gid_c, B=B_BOOT, seed=SEED + 43, direction="gt0")
    ld = boot_mean(dl, date_c, B=B_BOOT, seed=SEED + 44, direction="gt0")
    cal_rec = {
        "n": int(len(cal_df_f3)), "n_games": int(pd.Series(gid_c).nunique()),
        "n_dates": int(pd.Series(date_c).nunique()),
        "coef_b": safe(b_coef),
        "brier_market_mid": safe(float(((p_b1 - y_cal) ** 2).mean())),
        "brier_model": safe(float(((p_var - y_cal) ** 2).mean())),
        "logloss_market_mid": safe(float((-(y_cal * np.log(p_b1) + (1 - y_cal) * np.log(1 - p_b1))).mean())),
        "logloss_model": safe(float((-(y_cal * np.log(p_var) + (1 - y_cal) * np.log(1 - p_var))).mean())),
        "dBrier": safe(bg.get("mean")), "dLogLoss": safe(lg.get("mean")),
        "dBrier_ci_gid": [safe(x) for x in (bg.get("ci95") or [None, None])],
        "dBrier_ci_date": [safe(x) for x in (bd.get("ci95") or [None, None])],
        "dLogLoss_ci_gid": [safe(x) for x in (lg.get("ci95") or [None, None])],
        "dLogLoss_ci_date": [safe(x) for x in (ld.get("ci95") or [None, None])],
        "p_dBrier_gid": safe(bg.get("p")), "p_dBrier_date": safe(bd.get("p")),
        "p_dLogLoss_gid": safe(lg.get("p")), "p_dLogLoss_date": safe(ld.get("p")),
        "ece_market_mid": safe(ece_10bin(p_b1, y_cal)[0]), "ece_model": safe(ece_10bin(p_var, y_cal)[0]),
    }
    calib_formal_f3 = bool(len(cal_df_f3) >= 20 and int((tr_g[vid] >= 1).sum()) >= 20 and int((f3_games[vid] >= 1).sum()) >= 10)
    add_test(vid, "CALIB", "F3", "tickers_10_90", "yes", "dBrier", len(cal_df_f3),
             cal_rec["n_games"], cal_rec["n_dates"], bg.get("mean"), bg.get("ci95"), bd.get("ci95"),
             bg.get("p"), bd.get("p"), formal=calib_formal_f3, note=f"coef_b={b_coef:.5f}")
    add_test(vid, "CALIB", "F3", "tickers_10_90", "yes", "dLogLoss", len(cal_df_f3),
             cal_rec["n_games"], cal_rec["n_dates"], lg.get("mean"), lg.get("ci95"), ld.get("ci95"),
             lg.get("p"), ld.get("p"), formal=calib_formal_f3, note=f"coef_b={b_coef:.5f}")
    desc = descriptive_variant(f3_games, vid, "F3")
    roi = eval_roi_cells(f3_tot, vid, "F3", "f3_kalshi")
    nm = near_miss_stats(f3_tot, vid, "F3", "f3_kalshi")
    bins = []
    if vid in ("V0_baseline_ge35_le2", PRIMARY_VARIANT):
        _, bins = ece_10bin(p_var, y_cal)
    f3_out["variants"][vid] = {
        "trigger_games": int((f3_games[vid] >= 1).sum()),
        "trigger_share": safe(float((f3_games[vid] >= 1).mean())),
        "descriptive": desc, "calibration_ticker": cal_rec, "roi": roi,
        "near_miss": nm, "calibration_bins_primary_or_baseline": bins,
    }
results["f3_results"] = f3_out
log(f"F3 done; ledger rows={len(LEDGER)}")

# ---------------------------------------------------------------- multiplicity
ledger = pd.DataFrame(LEDGER)
if len(ledger) > 0:
    for col in ["q_bh_gid", "q_bh_date", "p_holm_gid", "p_holm_date", "q_fam_bh_gid", "q_fam_bh_date"]:
        ledger[col] = np.nan
    formal_mask = ledger["formal"].astype(bool).to_numpy()
    if formal_mask.sum() > 0:
        sub = ledger.loc[formal_mask, :].copy()
        ledger.loc[formal_mask, "q_bh_gid"] = bh_adjust(sub["p_gid"].to_numpy(float))
        ledger.loc[formal_mask, "q_bh_date"] = bh_adjust(sub["p_date"].to_numpy(float))
        ledger.loc[formal_mask, "p_holm_gid"] = holm_adjust(sub["p_gid"].to_numpy(float))
        ledger.loc[formal_mask, "p_holm_date"] = holm_adjust(sub["p_date"].to_numpy(float))
        for fam, idx in sub.groupby("family").groups.items():
            idx = list(idx)
            ledger.loc[idx, "q_fam_bh_gid"] = bh_adjust(ledger.loc[idx, "p_gid"].to_numpy(float))
            ledger.loc[idx, "q_fam_bh_date"] = bh_adjust(ledger.loc[idx, "p_date"].to_numpy(float))
    ledger.to_csv(OUT_DIR / "ledger.csv", index=False)
log(f"multiplicity applied; formal={int(ledger['formal'].sum()) if len(ledger) else 0}")

# variant summary csv
summary_rows = []
for fold in ["F1", "F2"]:
    fo = results["hist_results"]["folds"][fold]
    for vid in VARIANT_IDS:
        v = fo["variants"][vid]
        summary_rows.append({
            "fold": fold, "variant_id": vid,
            "trigger_train_games": v["trigger_train_games"],
            "trigger_test_games": v["trigger_test_games"],
            "trigger_test_share": v["trigger_test_share"],
            "mean_total_diff_test": (v["descriptive"] or {}).get("diff"),
            "coef_b": (v["calibration_ticker"] or {}).get("coef_b"),
            "dBrier_vs_B1": (v["calibration_ticker"] or {}).get("dBrier"),
            "dLogLoss_vs_B1": (v["calibration_ticker"] or {}).get("dLogLoss"),
            "roi_over_all": (v["roi"].get("all_over") or {}).get("roi"),
            "roi_under_all": (v["roi"].get("all_under") or {}).get("roi"),
            "roi_over_near": (v["roi"].get("near_main_over") or {}).get("roi"),
            "roi_under_near": (v["roi"].get("near_main_under") or {}).get("roi"),
            "roi_over_above": (v["roi"].get("above_main_over") or {}).get("roi"),
            "roi_under_above": (v["roi"].get("above_main_under") or {}).get("roi"),
            "roi_over_below": (v["roi"].get("below_main_over") or {}).get("roi"),
            "roi_under_below": (v["roi"].get("below_main_under") or {}).get("roi"),
        })
for vid in VARIANT_IDS:
    v = results["f3_results"]["variants"][vid]
    summary_rows.append({
        "fold": "F3", "variant_id": vid,
        "trigger_train_games": None,
        "trigger_test_games": v["trigger_games"],
        "trigger_test_share": v["trigger_share"],
        "mean_total_diff_test": (v["descriptive"] or {}).get("diff"),
        "coef_b": (v["calibration_ticker"] or {}).get("coef_b"),
        "dBrier_vs_B1": (v["calibration_ticker"] or {}).get("dBrier"),
        "dLogLoss_vs_B1": (v["calibration_ticker"] or {}).get("dLogLoss"),
        "roi_over_all": (v["roi"].get("all_over") or {}).get("roi"),
        "roi_under_all": (v["roi"].get("all_under") or {}).get("roi"),
        "roi_over_near": (v["roi"].get("near_main_over") or {}).get("roi"),
        "roi_under_near": (v["roi"].get("near_main_under") or {}).get("roi"),
        "roi_over_above": (v["roi"].get("above_main_over") or {}).get("roi"),
        "roi_under_above": (v["roi"].get("above_main_under") or {}).get("roi"),
        "roi_over_below": (v["roi"].get("below_main_over") or {}).get("roi"),
        "roi_under_below": (v["roi"].get("below_main_under") or {}).get("roi"),
    })
summary_df = pd.DataFrame(summary_rows)
summary_df.to_csv(OUT_DIR / "variant_summary.csv", index=False)

# ---------------------------------------------------------------- gates
formal_ledger = ledger[ledger["formal"].astype(bool)].copy() if len(ledger) else pd.DataFrame()
def sig_improve(row):
    return ((row.get("q_bh_gid") or 1) <= 0.05 and (row.get("q_bh_date") or 1) <= 0.05
            and (row.get("ci_gid_lo") or -1) > 0 and (row.get("ci_date_lo") or -1) > 0)
edge_hits = []
if len(formal_ledger) > 0:
    for vid in VARIANT_IDS:
        rows = formal_ledger[(formal_ledger["variant_id"] == vid) & (formal_ledger["family"] == "CALIB")
                             & (formal_ledger["metric"].isin(["dBrier", "dLogLoss"]))]
        f1 = rows[rows["fold"] == "F1"]; f2 = rows[rows["fold"] == "F2"]
        if len(f1) > 0 and len(f2) > 0:
            if all(sig_improve(r) for _, r in f1.iterrows()) and all(sig_improve(r) for _, r in f2.iterrows()):
                edge_hits.append({"variant": vid, "evidence": "CALIB F1+F2 BH-significant positive dBrier/dLogLoss"})
    roi_rows = formal_ledger[(formal_ledger["family"] == "ROI")]
    for _, r in roi_rows.iterrows():
        if (r.get("q_bh_gid") or 1) <= 0.05 and (r.get("q_bh_date") or 1) <= 0.05 \
           and (r.get("ci_gid_lo") or -1) > 0 and (r.get("ci_date_lo") or -1) > 0 and (r.get("n_dates") or 0) >= 15:
            edge_hits.append({"variant": r["variant_id"], "evidence": f"ROI {r['fold']} {r['universe']} {r['side']}"})

formal_summary = {
    "n_tests_total": int(len(ledger)),
    "n_tests_formal": int(formal_ledger.shape[0]) if len(formal_ledger) else 0,
    "n_q_bh_gid_le05": int((formal_ledger.get("q_bh_gid", pd.Series([], dtype=float)) <= 0.05).sum()) if len(formal_ledger) else 0,
    "n_q_bh_date_le05": int((formal_ledger.get("q_bh_date", pd.Series([], dtype=float)) <= 0.05).sum()) if len(formal_ledger) else 0,
    "n_holm_gid_le05": int((formal_ledger.get("p_holm_gid", pd.Series([], dtype=float)) <= 0.05).sum()) if len(formal_ledger) else 0,
    "n_q_fam_gid_le05": int((formal_ledger.get("q_fam_bh_gid", pd.Series([], dtype=float)) <= 0.05).sum()) if len(formal_ledger) else 0,
    "n_tests_by_family": {str(k): int(v) for k, v in ledger["family"].value_counts().items()} if len(ledger) else {},
}
results["multiple_testing"] = formal_summary
results["ledger_path"] = "ledger.csv"
results["variant_summary_path"] = "variant_summary.csv"

gates = {
    "EDGE": False, "DEPLOYABLE_FIX": False, "verdict": "NO EDGE",
    "edge_hits_certified": [], "deployable_hits_certified": [],
    "edge_hits_candidate_unverified_dual": edge_hits[:50],
    "hist_kalshi_mid_available": False,
    "dual_baseline_verified": False,
    "f3_coverage_gate": bool(coverage.get("full_f3_coverage_gate")),
    "note": ("Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 "
             "(clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI "
             "(15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent "
             "locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable "
             "and EDGE/DEPLOYABLE_FIX cannot be certified -> NO EDGE (fail-closed)."),
}
results["gates"] = gates
results["guardrails"] = {
    "translated_main_fair_rows_used": 0,
    "realvig_f1_f2_anchor": "games_analysis.pkl close_tot/close_p_over (B1) + real sportsbook alternate_totals best decimal odds/fair consensus from fbq797_nhl_alts_raw.parquet",
    "f3_real_asks": "quote_time_log KXNHLTOTAL spread<=0.05 exact ceil taker fee",
    "f3_full_coverage_gate": bool(coverage.get("full_f3_coverage_gate")),
    "et_slate_date_joins": True,
    "f3_cutoff_date": "<=2026-12-26",
    "maker_fill_simulator_run": True,
    "maker_claim": bool(maker_sim.get("maker_claim_allowed")),
    "sqlite_opened": False,
    "live_wiring": False,
    "sgp_rfq_claims": False,
    "nth_root_smearing": False,
}

# Save F3 primary variant side-level predictions for frozen_evaluator (temporary; deleted after eval)
try:
    vid = PRIMARY_VARIANT
    trm = trm_f3
    b_coef = fit_logit_offset_1d(trm[vid].to_numpy(float), trm["y_yes"].to_numpy(float),
                                 trm["offset_logit"].to_numpy(float), LAM_RIDGE)
    f3p = f3_tot.copy()
    f3p["p_var_yes"] = np.clip(sp_expit(f3p["offset_logit"].to_numpy(float) + b_coef * f3p[vid].to_numpy(float)), 0.005, 0.995)
    rows = []
    for _, r in f3p.iterrows():
        for side_yes in [1, 0]:
            ask = r["ya"] if side_yes == 1 else r["na"]
            hit = r["y_yes"] if side_yes == 1 else 1.0 - r["y_yes"]
            p_mod = r["p_var_yes"] if side_yes == 1 else 1.0 - r["p_var_yes"]
            p_mid = r["fair_b1_yes"] if side_yes == 1 else 1.0 - r["fair_b1_yes"]
            rows.append({"outcome": int(hit), "p_market": float(ask), "p_model": float(p_mod),
                         "p_close": float(p_mid), "date": str(r["date"]), "gid": str(r["gid"]),
                         "split": "F3_OOS", "line": float(r["line"]), "side": "yes" if side_yes == 1 else "no",
                         "trigger": float(r[vid])})
    pd.DataFrame(rows).to_csv(OUT_DIR / "f3_primary_preds.csv", index=False)
    results["frozen_eval_hint"] = {"variant": f"FBQGFAT5_F3_{PRIMARY_VARIANT}", "rows": len(rows),
                                   "n_dates": int(f3_tot["date"].nunique())}
except Exception as e:
    results["frozen_eval_hint"] = {"error": str(e)}

# Clean JSON
def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return v if np.isfinite(v) else None
    if isinstance(o, float):
        return o if np.isfinite(o) else None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o
with open(OUT_DIR / "results.json", "w") as fh:
    json.dump(_clean(results), fh, indent=2, default=str)
log(f"DONE results -> {OUT_DIR}/results.json")
