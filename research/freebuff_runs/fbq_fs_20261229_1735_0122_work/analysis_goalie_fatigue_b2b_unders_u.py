#!/usr/bin/env python3
"""FBQ-FS-20261229-1735-0122: goalie fatigue / back-to-back unders NEW variants S1-S12 (NHL).

Walk-forward analysis of backup / back-to-back goalie spots on NHL team totals
(real sportsbook alt odds 2024-26 + Dec-2026 KXNHLTOTAL real Kalshi asks),
plus real Dabble saves-prop lines (Nov 2026) and large-sample saves outcome
diagnostics. Data cutoff <= 2026-12-26. Research only. No bets/orders/APIs/live
wiring/DB writes/git push.

Runs in Agent37 sandbox (AGENT37_INPUT_DIR / AGENT37_OUTPUT_DIR) or locally.
"""
from __future__ import annotations
import json, math, os, time
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import numpy as np
import pandas as pd

T0 = time.time()
ET = ZoneInfo("America/New_York")
SEED = 20261229
B_BOOT = 2000
LAM_RIDGE = 50.0
FEE_TAKER = 0.07
TOTAL_LINES = [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]
PRIMARY_VARIANT = "U1_tb_backup_3in4"

def log(msg):
    import resource
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time()-T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)

IN_ENV = os.environ.get("AGENT37_INPUT_DIR")
OUT_ENV = os.environ.get("AGENT37_OUTPUT_DIR")
IN_DIR = Path(IN_ENV) if IN_ENV else Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1735_0122_work/inputs")
OUT_DIR = Path(OUT_ENV) if OUT_ENV else Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1735_0122_work/local_out")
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

def boot_diff_means(vals, mask, cl, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    mask = np.asarray(mask, dtype=bool)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(vals)
    vals, mask, cl = vals[ok], mask[ok], cl[ok]
    n = len(vals); n1 = int(mask.sum()); n0 = int((~mask).sum())
    if n == 0 or n1 == 0 or n0 == 0:
        return {"n": n, "n1": n1, "n0": n0, "mean1": None, "mean0": None,
                "diff": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    codes, C = _codes(cl)
    mean1 = float(vals[mask].mean()); mean0 = float(vals[~mask].mean())
    diff = mean1 - mean0
    if C < 2:
        return {"n": n, "n1": n1, "n0": n0, "mean1": mean1, "mean0": mean0,
                "diff": diff, "ci95": [None, None], "p": None, "n_clusters": C}
    s1 = np.bincount(codes[mask], weights=vals[mask], minlength=C)
    d1 = np.bincount(codes[mask], minlength=C).astype(float)
    s0 = np.bincount(codes[~mask], weights=vals[~mask], minlength=C)
    d0 = np.bincount(codes[~mask], minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num1 = s1[idx].sum(1); den1 = d1[idx].sum(1)
    num0 = s0[idx].sum(1); den0 = d0[idx].sum(1)
    okd = (den1 > 0) & (den0 > 0)
    draws = num1[okd] / den1[okd] - num0[okd] / den0[okd]
    if len(draws) == 0:
        return {"n": n, "n1": n1, "n0": n0, "mean1": mean1, "mean0": mean0,
                "diff": diff, "ci95": [None, None], "p": None, "n_clusters": C}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (len(draws) + 1))))
    return {"n": n, "n1": n1, "n0": n0, "mean1": mean1, "mean0": mean0,
            "diff": diff, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}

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
 ("V0_b2b_goalie", "ANCHOR (prior 0050 baseline): either starter played on the previous calendar day (g_b2b=1)"),
 ("S1_b2b_backup_fresh_opp", "ANCHOR (prior 1554 primary): either side on team_b2b with backup starter AND opposing starter rest>=3"),
 ("U1_tb_backup_3in4", "PRIMARY: either team on team_b2b with backup starter AND same team also played 3 games in 4 days (three_in_four)"),
 ("U2_tb_backup_opp3in4", "NEW: either team on team_b2b with backup starter AND opponent also played 3 games in 4 days"),
 ("U3_starter_sa3_ge32", "NEW: either starter prior-3-start mean shotsAgainst >= 32 (heavy recent workload)"),
 ("U4_starter_sa5_ge31", "NEW: either starter prior-5-start mean shotsAgainst >= 31 (heavy recent 5-start workload)"),
 ("U5_starter_highsa_cnt3_ge2", "NEW: either starter had >=2 games with 35+ shotsAgainst in last 3 starts"),
 ("U6_starter_fatigue_sev_ge5", "NEW: either starter gw_fatigue_severity >= 5 (scheduled fatigue severity flag)"),
 ("U7_tb_backup_bothbackup", "NEW: either team on team_b2b with backup starter AND opposing starter is also a backup"),
 ("U8_tb_nonbackup_3in4", "NEW: either team on team_b2b with non-backup starter AND same team also played 3 games in 4 days"),
 ("U9_tb_backup_opp_save_lt88", "NEW: team_b2b + backup starter AND opponent team season save_pct < 0.88"),
 ("U10_starter_sv3_le88", "NEW: either starter prior-3-start save pct <= 0.88 (cold recent form)"),
 ("U11_tb_backup_totalmean_le59", "NEW: team_b2b + backup starter AND rolling game total_mean <= 5.9 (low-scoring environment)"),
 ("U12_backup_opp_tb", "NEW: either backup starter facing an opponent on team_b2b (fresh team backup vs tired opponent)"),
]
VARIANT_IDS = [v[0] for v in VARIANT_DEFS]

def add_variant_flags(g):
    d = g.copy()
    def _num(name, default):
        if name not in d.columns:
            return pd.Series(default, index=d.index, dtype=float)
        return pd.to_numeric(d[name], errors="coerce").fillna(default)
    bh = _num("bk_backup_h", 0.0).to_numpy(float); ba = _num("bk_backup_a", 0.0).to_numpy(float)
    th = _num("bk_team_b2b_h", 0.0).to_numpy(float); ta = _num("bk_team_b2b_a", 0.0).to_numpy(float)
    gh = _num("bk_gb2b_h", 0.0).to_numpy(float); ga = _num("bk_gb2b_a", 0.0).to_numpy(float)
    rh = _num("bk_rest_h", 30.0).to_numpy(float); ra = _num("bk_rest_a", 30.0).to_numpy(float)
    tfh = _num("three_in_four_h", 0.0).to_numpy(float); tfa = _num("three_in_four_a", 0.0).to_numpy(float)
    s3h = _num("gw_prev_sa3_h", 27.0).to_numpy(float); s3a = _num("gw_prev_sa3_a", 27.0).to_numpy(float)
    s5h = _num("gw_prev_sa5_h", 27.0).to_numpy(float); s5a = _num("gw_prev_sa5_a", 27.0).to_numpy(float)
    hc3h = _num("gw_high_sa_cnt3_h", 0.0).to_numpy(float); hc3a = _num("gw_high_sa_cnt3_a", 0.0).to_numpy(float)
    sevh = _num("gw_fatigue_severity_h", 0.0).to_numpy(float); seva = _num("gw_fatigue_severity_a", 0.0).to_numpy(float)
    sph = _num("save_pct_h", 0.89).to_numpy(float); spa = _num("save_pct_a", 0.89).to_numpy(float)
    tm = _num("total_mean", 6.2).to_numpy(float)
    sv3h = _num("gw_prev_sv3_h", 0.90).to_numpy(float); sv3a = _num("gw_prev_sv3_a", 0.90).to_numpy(float)
    tb_h = (th >= 1) & (bh >= 1)
    tb_a = (ta >= 1) & (ba >= 1)
    d["V0_b2b_goalie"] = ((gh >= 1) | (ga >= 1)).astype(float)
    d["S1_b2b_backup_fresh_opp"] = ((tb_h & (ra >= 3)) | (tb_a & (rh >= 3))).astype(float)
    d["U1_tb_backup_3in4"] = ((tb_h & (tfh >= 1)) | (tb_a & (tfa >= 1))).astype(float)
    d["U2_tb_backup_opp3in4"] = ((tb_h & (tfa >= 1)) | (tb_a & (tfh >= 1))).astype(float)
    d["U3_starter_sa3_ge32"] = ((s3h >= 32) | (s3a >= 32)).astype(float)
    d["U4_starter_sa5_ge31"] = ((s5h >= 31) | (s5a >= 31)).astype(float)
    d["U5_starter_highsa_cnt3_ge2"] = ((hc3h >= 2) | (hc3a >= 2)).astype(float)
    d["U6_starter_fatigue_sev_ge5"] = ((sevh >= 5) | (seva >= 5)).astype(float)
    d["U7_tb_backup_bothbackup"] = (((tb_h | tb_a) & (bh >= 1) & (ba >= 1))).astype(float)
    d["U8_tb_nonbackup_3in4"] = ((((th >= 1) & (bh < 1) & (tfh >= 1)) | ((ta >= 1) & (ba < 1) & (tfa >= 1)))).astype(float)
    d["U9_tb_backup_opp_save_lt88"] = ((tb_h & (spa < 0.88)) | (tb_a & (sph < 0.88))).astype(float)
    d["U10_starter_sv3_le88"] = ((sv3h <= 0.88) | (sv3a <= 0.88)).astype(float)
    d["U11_tb_backup_totalmean_le59"] = ((tb_h | tb_a) & (tm <= 5.9)).astype(float)
    d["U12_backup_opp_tb"] = (((bh >= 1) & (ta >= 1)) | ((ba >= 1) & (th >= 1))).astype(float)
    return d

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

# ---------------------------------------------------------------- descriptive (game level)
def descriptive_variant(games, vid, fold, line_col):
    m = games[vid].to_numpy(float) >= 1
    y = pd.to_numeric(games["total"], errors="coerce").to_numpy(float)
    line = pd.to_numeric(games[line_col], errors="coerce").to_numpy(float)
    bias = y - line
    gid = games["gid"].astype(str).to_numpy()
    date = games["date"].astype(str).to_numpy()
    n1 = int(m.sum()); n0 = int((~m).sum())
    if n1 == 0 or n0 == 0:
        return {"trigger_games": n1, "n_games": int(len(games)), "trigger_share": safe(n1 / len(games)),
                "note": "no split"}
    b_tot = boot_diff_means(y, m, gid, B=B_BOOT, seed=SEED + 1)
    b_tot_d = boot_diff_means(y, m, date, B=B_BOOT, seed=SEED + 2)
    b_bias = boot_diff_means(bias, m, gid, B=B_BOOT, seed=SEED + 3)
    b_bias_d = boot_diff_means(bias, m, date, B=B_BOOT, seed=SEED + 4)
    nonpush = (y != line)
    y_under = (y < line).astype(float)
    mask_np = m[nonpush]
    b_under = boot_diff_means(y_under[nonpush], mask_np, gid[nonpush], B=B_BOOT, seed=SEED + 5)
    b_under_d = boot_diff_means(y_under[nonpush], mask_np, date[nonpush], B=B_BOOT, seed=SEED + 6)
    form = bool(n1 >= 10 and len(games) >= 20)
    add_test(vid, "DESC", fold, "all_games", "mean_total", "diff_total", len(games),
             games["gid"].nunique(), games["date"].nunique(), b_tot.get("diff"),
             b_tot.get("ci95"), b_tot_d.get("ci95"), b_tot.get("p"), b_tot_d.get("p"),
             formal=form, note=f"trigger_games={n1}; non={n0}")
    add_test(vid, "DESC", fold, "all_games", "bias_vs_line", "diff_bias", len(games),
             games["gid"].nunique(), games["date"].nunique(), b_bias.get("diff"),
             b_bias.get("ci95"), b_bias_d.get("ci95"), b_bias.get("p"), b_bias_d.get("p"),
             formal=form, note=f"line_col={line_col}; positive=trigger higher than non")
    add_test(vid, "DESC", fold, "all_games", "under_rate", "diff_under_rate", int(nonpush.sum()),
             games["gid"].nunique(), games["date"].nunique(), b_under.get("diff"),
             b_under.get("ci95"), b_under_d.get("ci95"), b_under.get("p"), b_under_d.get("p"),
             formal=form, note=f"pushes_excluded={int((~nonpush).sum())}; line_col={line_col}")
    return {
        "trigger_games": n1, "n_games": int(len(games)), "trigger_share": safe(n1 / len(games)),
        "mean_total_trigger": safe(float(y[m].mean())), "mean_total_non": safe(float(y[~m].mean())),
        "diff_total": safe(b_tot.get("diff")), "diff_total_ci_gid": [safe(x) for x in b_tot["ci95"]],
        "diff_total_ci_date": [safe(x) for x in b_tot_d["ci95"]],
        "p_diff_total_gid": safe(b_tot.get("p")), "p_diff_total_date": safe(b_tot_d.get("p")),
        "mean_bias_trigger": safe(float(bias[m].mean())), "mean_bias_non": safe(float(bias[~m].mean())),
        "diff_bias": safe(b_bias.get("diff")), "diff_bias_ci_gid": [safe(x) for x in b_bias["ci95"]],
        "diff_bias_ci_date": [safe(x) for x in b_bias_d["ci95"]],
        "p_diff_bias_gid": safe(b_bias.get("p")), "p_diff_bias_date": safe(b_bias_d.get("p")),
        "under_rate_trigger": safe(float(y_under[nonpush][mask_np].mean())),
        "under_rate_non": safe(float(y_under[nonpush][~mask_np].mean())),
        "push_share": safe(float((~nonpush).mean())),
        "diff_under_rate": safe(b_under.get("diff")),
        "diff_under_rate_ci_gid": [safe(x) for x in b_under["ci95"]],
        "diff_under_rate_ci_date": [safe(x) for x in b_under_d["ci95"]],
        "p_diff_under_rate_gid": safe(b_under.get("p")),
        "p_diff_under_rate_date": safe(b_under_d.get("p")),
    }

# ---------------------------------------------------------------- real-price ROI
def eval_roi_cells(df, vid, fold, price_mode):
    out = {}
    if len(df) == 0:
        return out
    m = df[vid].to_numpy(float) >= 1
    if m.sum() == 0:
        return out
    d = df[m].copy()
    for universe, umask in [("all", np.ones(len(d), bool)),
                            ("near_main", (np.abs(pd.to_numeric(d["line"], errors="coerce").to_numpy(float)
                                               - pd.to_numeric(d["main_line"], errors="coerce").to_numpy(float)) <= 1.0 + 1e-9))]:
        for side in ["over", "under"]:
            msg = d[umask].copy()
            if len(msg) == 0:
                continue
            if price_mode == "hist_sportsbook":
                y = (pd.to_numeric(msg["total"], errors="coerce").to_numpy(float)
                     > pd.to_numeric(msg["line"], errors="coerce").to_numpy(float)).astype(float)
                if side == "under":
                    y = 1.0 - y
                dec = pd.to_numeric(msg["best_dec_over" if side == "over" else "best_dec_under"], errors="coerce").to_numpy(float)
                okp = np.isfinite(dec) & (dec > 1.0)
                y = y[okp]; dec = dec[okp]
                if len(y) == 0:
                    continue
                profit = np.where(y == 1.0, dec - 1.0, -1.0)
                cost = np.ones_like(profit)
                msg = msg.loc[okp].reset_index(drop=True)
            else:
                y_yes = pd.to_numeric(msg["y_yes"], errors="coerce").to_numpy(float)
                y = y_yes if side == "over" else 1.0 - y_yes
                ask = pd.to_numeric(msg["ya" if side == "over" else "na"], errors="coerce").to_numpy(float)
                okp = np.isfinite(ask) & (ask > 0) & (ask < 1) & np.isfinite(y)
                y = y[okp]; ask = ask[okp]
                if len(y) == 0:
                    continue
                fee = fee_taker_ceil(ask)
                profit = y - ask - fee
                cost = ask + fee
                msg = msg.loc[okp].reset_index(drop=True)
            gid = msg["gid"].astype(str).to_numpy()
            date = msg["date"].astype(str).to_numpy()
            bg = boot_ratio(profit, cost, gid, B=B_BOOT, seed=SEED + 11, direction="gt0")
            bd = boot_ratio(profit, cost, date, B=B_BOOT, seed=SEED + 12, direction="gt0")
            key = f"{universe}_{side}"
            rec = {"n": int(len(y)), "n_games": int(pd.Series(gid).nunique()),
                   "n_dates": int(pd.Series(date).nunique()),
                   "hit": safe(float(y.mean())),
                   "mean_cost": safe(float(cost.mean())),
                   "roi": safe(bg.get("roi")),
                   "roi_ci_gid": [safe(x) for x in (bg.get("ci95") or [None, None])],
                   "roi_ci_date": [safe(x) for x in (bd.get("ci95") or [None, None])],
                   "p_gid": safe(bg.get("p")), "p_date": safe(bd.get("p"))}
            out[key] = rec
            add_test(vid, "ROI", fold, universe, side, "roi", len(y),
                     pd.Series(gid).nunique(), pd.Series(date).nunique(),
                     bg.get("roi"), bg.get("ci95"), bd.get("ci95"), bg.get("p"), bd.get("p"),
                     formal=(len(y) >= 20 and pd.Series(gid).nunique() >= 10),
                     note=f"price_mode={price_mode}")
    return out

# ---------------------------------------------------------------- near-miss diagnostics
def near_miss_stats(df, vid, fold, price_mode):
    if len(df) == 0:
        return {}
    d = df.copy()
    total = pd.to_numeric(d["total"], errors="coerce").to_numpy(float)
    line = pd.to_numeric(d["line"], errors="coerce").to_numpy(float)
    d["near_miss"] = (np.abs(total - line) == 0.5).astype(float)
    d["just_miss_over"] = (total == line - 0.5).astype(float)
    d["just_make_over"] = (total == line + 0.5).astype(float)
    res = {}
    for grp_name, gm in [("trigger", d[vid].to_numpy(float) >= 1), ("non_trigger", d[vid].to_numpy(float) < 1)]:
        z = d[gm]
        if len(z) == 0:
            res[grp_name] = {"n_lines": 0}
            continue
        near = z[z["near_miss"] == 1].copy()
        rec = {
            "n_lines": int(len(z)), "n_games": int(z["gid"].nunique()),
            "near_miss_share": safe(float(z["near_miss"].mean())),
            "just_miss_over_share": safe(float(z["just_miss_over"].mean())),
            "just_make_over_share": safe(float(z["just_make_over"].mean())),
            "n_near_miss": int(len(near)),
        }
        if len(near) > 0:
            y_over = (pd.to_numeric(near["total"], errors="coerce").to_numpy(float)
                      > pd.to_numeric(near["line"], errors="coerce").to_numpy(float)).astype(float)
            rec["near_miss_over_hit"] = safe(float(y_over.mean()))
            rec["near_miss_under_hit"] = safe(float((1.0 - y_over).mean()))
            if price_mode == "hist_sportsbook":
                dec_o = pd.to_numeric(near["best_dec_over"], errors="coerce").to_numpy(float)
                dec_u = pd.to_numeric(near["best_dec_under"], errors="coerce").to_numpy(float)
                profit_over = np.where(y_over == 1.0, dec_o - 1.0, -1.0)
                profit_under = np.where(y_over == 0.0, dec_u - 1.0, -1.0)
                cost = np.ones_like(profit_over); cost_u = cost.copy()
            else:
                ask_o = pd.to_numeric(near["ya"], errors="coerce").to_numpy(float)
                ask_u = pd.to_numeric(near["na"], errors="coerce").to_numpy(float)
                fee_o = fee_taker_ceil(ask_o); fee_u = fee_taker_ceil(ask_u)
                profit_over = y_over - ask_o - fee_o
                profit_under = (1.0 - y_over) - ask_u - fee_u
                cost = ask_o + fee_o; cost_u = ask_u + fee_u
            gid = near["gid"].astype(str).to_numpy(); date = near["date"].astype(str).to_numpy()
            if grp_name == "trigger":
                bg = boot_ratio(profit_over, cost, gid, B=min(B_BOOT, 1000), seed=SEED + 21, direction="gt0")
                bd = boot_ratio(profit_over, cost, date, B=min(B_BOOT, 1000), seed=SEED + 22, direction="gt0")
                rec["near_miss_over_roi"] = safe(bg.get("roi"))
                rec["near_miss_over_roi_ci_gid"] = [safe(x) for x in (bg.get("ci95") or [None, None])]
                rec["near_miss_over_roi_p_gid"] = safe(bg.get("p"))
                add_test(vid, "NEAR_MISS", fold, "near_miss", "over", "roi", len(near),
                         pd.Series(gid).nunique(), pd.Series(date).nunique(), bg.get("roi"),
                         bg.get("ci95"), bd.get("ci95"), bg.get("p"), bd.get("p"),
                         formal=False, note=f"price_mode={price_mode}; ex-post near-miss subset diagnostic only (selection-biased)")
                bg2 = boot_ratio(profit_under, cost_u, gid, B=min(B_BOOT, 1000), seed=SEED + 24, direction="gt0")
                bd2 = boot_ratio(profit_under, cost_u, date, B=min(B_BOOT, 1000), seed=SEED + 23, direction="gt0")
                rec["near_miss_under_roi"] = safe(bg2.get("roi"))
                rec["near_miss_under_roi_ci_gid"] = [safe(x) for x in (bg2.get("ci95") or [None, None])]
                rec["near_miss_under_roi_p_gid"] = safe(bg2.get("p"))
                add_test(vid, "NEAR_MISS", fold, "near_miss", "under", "roi", len(near),
                         pd.Series(gid).nunique(), pd.Series(date).nunique(), bg2.get("roi"),
                         bg2.get("ci95"), bd2.get("ci95"), bg2.get("p"), bd2.get("p"),
                         formal=False, note=f"price_mode={price_mode}; inverse-side near-miss diagnostic only (selection-biased)")
        res[grp_name] = rec
    return res

# ---------------------------------------------------------------- load inputs
log(f"loading compact inputs from {IN_DIR}")
hg = pd.read_parquet(find_input("hist_games_merged.parquet"))
hg["gid"] = hg["gid"].astype(str); hg["date"] = hg["date"].astype(str)
hg = add_variant_flags(hg)
ha = pd.read_parquet(find_input("hist_alt_totals_b2b.parquet"))
ha["gid"] = ha["gid"].astype(str); ha["date"] = ha["date"].astype(str)
f3 = pd.read_parquet(find_input("f3_panel_merged.parquet"))
f3["gid"] = f3["gid"].astype(str); f3["date"] = f3["date"].astype(str); f3["sd"] = f3["sd"].astype(str)
if "total" not in f3.columns:
    f3["total"] = pd.to_numeric(f3.get("total_map"), errors="coerce")
f3["total"] = pd.to_numeric(f3["total"], errors="coerce")
f3["line"] = pd.to_numeric(f3["line"], errors="coerce")
f3["main_line"] = pd.to_numeric(f3.get("main_line"), errors="coerce")
f3["y_yes"] = (f3["total"].to_numpy(float) > f3["line"].to_numpy(float)).astype(float)
if "fair_b1_yes" not in f3.columns:
    f3["fair_b1_yes"] = f3.get("fair_mid_yes")
f3["fair_b1_yes"] = pd.to_numeric(f3["fair_b1_yes"], errors="coerce").clip(0.005, 0.995)
f3["offset_logit"] = sp_logit(f3["fair_b1_yes"].to_numpy(float))
f3 = add_variant_flags(f3)
sv = pd.read_parquet(find_input("saves_dabble.parquet"))
so = pd.read_parquet(find_input("saves_outcome.parquet"))
coverage = json.load(open(find_input("coverage_audit.json")))
maker_sim = json.load(open(find_input("maker_sim.json")))
log(f"loaded hist={hg.shape} alt={ha.shape} f3_total={f3.shape} saves_dabble={sv.shape} saves_outcome={so.shape}")

FOLDS = {
    "F1": {"train": ["2023-24"], "test": ["2024-25"]},
    "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]},
    "F3": {"train": ["2023-24", "2024-25", "2025-26"], "test": ["2026-27_dec"]},
}
results = {
    "study": "FBQ-FS-20261229-1735-0122",
    "family": "goalie_fatigue_b2b_unders",
    "title": "Goalie workload/congestion and back-to-back unders NEW variants U1-U12 (NHL team totals + saves props)",
    "generated": datetime.now(ET).isoformat(timespec="seconds"),
    "seed": SEED, "bootstrap_B": B_BOOT,
    "primary_variant": PRIMARY_VARIANT,
    "variants": [{"id": a, "description": b} for a, b in VARIANT_DEFS],
    "data_coverage": coverage,
    "maker_sim": maker_sim,
    "hist_results": {"folds": {}},
    "f3_results": {},
    "saves_results": {},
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
            z["main_line"] = pd.to_numeric(z["close_tot"], errors="coerce")
            z["y_yes"] = (pd.to_numeric(z["total"], errors="coerce").to_numpy(float) > L).astype(float)
            z["fair_b1_yes"] = np.clip(pred[L], 0.005, 0.995)
            z["offset_logit"] = sp_logit(z["fair_b1_yes"].to_numpy(float))
            parts.append(z)
        return pd.concat(parts, ignore_index=True)

    tr_tick = make_tickers(tr_g, tr_pred)
    te_tick = make_tickers(te_g, te_pred)
    alt = ha[ha["season"].isin(fdef["test"])].copy()
    # hist_alt_totals_b2b already carries the variant columns; drop before re-merging
    alt = alt.drop(columns=[v for v in VARIANT_IDS if v in alt.columns])
    alt = alt.merge(te_g[["gid"] + VARIANT_IDS], on="gid", how="left")
    for v in VARIANT_IDS:
        alt[v] = pd.to_numeric(alt[v], errors="coerce").fillna(0.0)
    alt["main_line"] = pd.to_numeric(alt["close_tot"], errors="coerce")
    log(f"{fold}: train_games={len(tr_g)} test_games={len(te_g)} tr_tick={len(tr_tick)} te_tick={len(te_tick)} "
        f"alt_test={len(alt)} alt_games={alt['gid'].nunique()}")
    fold_out = {
        "train_seasons": fdef["train"], "test_season": fdef["test"],
        "train_games": int(len(tr_g)), "test_games": int(len(te_g)),
        "alt_rows_test": int(len(alt)), "alt_games_test": int(alt["gid"].nunique()),
        "b1_coef": {"const": safe(b1["bt"][0]), "close_tot": safe(b1["bt"][1]),
                    "logit_close_p_over": safe(b1["bt"][2]), "res_sd": safe(b1["res_sd"])},
        "variants": {},
    }
    cal_mask = ((te_tick["fair_b1_yes"] >= 0.10) & (te_tick["fair_b1_yes"] <= 0.90))
    cal_df = te_tick[cal_mask].copy()
    trm = tr_tick[(tr_tick["fair_b1_yes"] >= 0.10) & (tr_tick["fair_b1_yes"] <= 0.90)].copy()
    lut = te_tick.set_index(["gid", "line"])[["fair_b1_yes", "offset_logit"]]
    alt_m = alt.join(lut, on=["gid", "line"])
    alt_m["y_over"] = (pd.to_numeric(alt_m["total"], errors="coerce").to_numpy(float)
                       > pd.to_numeric(alt_m["line"], errors="coerce").to_numpy(float)).astype(float)
    for vid in VARIANT_IDS:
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

        # real alt calibration (model vs market consensus)
        alt_m["p_var_yes"] = np.clip(sp_expit(alt_m["offset_logit"].to_numpy(float) + b_coef * alt_m[vid].to_numpy(float)), 0.005, 0.995)
        am = alt_m[alt_m["fair_p_over"].notna() & alt_m["p_var_yes"].notna()].copy()
        real_cal = {}
        if len(am) > 0:
            y_o = am["y_over"].to_numpy(float)
            p_mkt = np.clip(pd.to_numeric(am["fair_p_over"], errors="coerce").to_numpy(float), 0.005, 0.995)
            p_b1a = np.clip(pd.to_numeric(am["fair_b1_yes"], errors="coerce").to_numpy(float), 0.005, 0.995)
            p_va = np.clip(pd.to_numeric(am["p_var_yes"], errors="coerce").to_numpy(float), 0.005, 0.995)
            db_a = (p_mkt - y_o) ** 2 - (p_va - y_o) ** 2
            dl_a = (-(y_o * np.log(p_mkt) + (1 - y_o) * np.log(1 - p_mkt))
                    + (y_o * np.log(p_va) + (1 - y_o) * np.log(1 - p_va)))
            am_gid = am["gid"].astype(str).to_numpy(); am_date = am["date"].astype(str).to_numpy()
            bga = boot_mean(db_a, am_gid, B=B_BOOT, seed=SEED + 35, direction="gt0")
            bda = boot_mean(db_a, am_date, B=B_BOOT, seed=SEED + 36, direction="gt0")
            lga = boot_mean(dl_a, am_gid, B=B_BOOT, seed=SEED + 37, direction="gt0")
            real_cal = {
                "n": int(len(am)), "n_games": int(pd.Series(am_gid).nunique()),
                "n_dates": int(pd.Series(am_date).nunique()),
                "brier_market_consensus": safe(float(((p_mkt - y_o) ** 2).mean())),
                "brier_b1": safe(float(((p_b1a - y_o) ** 2).mean())),
                "brier_model": safe(float(((p_va - y_o) ** 2).mean())),
                "logloss_market_consensus": safe(float((-(y_o * np.log(p_mkt) + (1 - y_o) * np.log(1 - p_mkt))).mean())),
                "logloss_b1": safe(float((-(y_o * np.log(p_b1a) + (1 - y_o) * np.log(1 - p_b1a))).mean())),
                "logloss_model": safe(float((-(y_o * np.log(p_va) + (1 - y_o) * np.log(1 - p_va))).mean())),
                "dBrier_vs_consensus": safe(bga.get("mean")),
                "dLogLoss_vs_consensus": safe(lga.get("mean")),
                "dBrier_ci_gid": [safe(x) for x in (bga.get("ci95") or [None, None])],
                "dBrier_ci_date": [safe(x) for x in (bda.get("ci95") or [None, None])],
                "dLogLoss_ci_gid": [safe(x) for x in (lga.get("ci95") or [None, None])],
            }
            add_test(vid, "CALIB_REAL", fold, "real_alt_lines", "over", "dBrier", len(am),
                     real_cal["n_games"], real_cal["n_dates"], bga.get("mean"), bga.get("ci95"), bda.get("ci95"),
                     bga.get("p"), bda.get("p"), formal=(len(am) >= 50 and real_cal["n_games"] >= 10),
                     note="model vs real sportsbook no-vig consensus")
            add_test(vid, "CALIB_REAL", fold, "real_alt_lines", "over", "dLogLoss", len(am),
                     real_cal["n_games"], real_cal["n_dates"], lga.get("mean"), lga.get("ci95"), None,
                     lga.get("p"), None, formal=(len(am) >= 50 and real_cal["n_games"] >= 10),
                     note="model vs real sportsbook no-vig consensus")
        desc = descriptive_variant(te_g, vid, fold, "close_tot")
        roi = eval_roi_cells(alt_m, vid, fold, "hist_sportsbook")
        nm = near_miss_stats(alt_m, vid, fold, "hist_sportsbook")
        bins = []
        if vid == PRIMARY_VARIANT:
            _, bins = ece_10bin(p_var, y_cal)
        fold_out["variants"][vid] = {
            "trigger_train_games": int((tr_g[vid] >= 1).sum()),
            "trigger_test_games": int((te_g[vid] >= 1).sum()),
            "trigger_test_share": safe(float((te_g[vid] >= 1).mean())),
            "descriptive": desc, "calibration_ticker": cal_rec, "calibration_real_alt": real_cal,
            "roi": roi, "near_miss": nm, "calibration_bins_primary_or_v3": bins,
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
    z["y_yes"] = (pd.to_numeric(z["total"], errors="coerce").to_numpy(float) > L).astype(float)
    z["fair_b1_yes"] = np.clip(tr_pred_f3[L], 0.005, 0.995)
    z["offset_logit"] = sp_logit(z["fair_b1_yes"].to_numpy(float))
    tr_tick_f3.append(z)
tr_tick_f3 = pd.concat(tr_tick_f3, ignore_index=True)
trm_f3 = tr_tick_f3[(tr_tick_f3["fair_b1_yes"] >= 0.10) & (tr_tick_f3["fair_b1_yes"] <= 0.90)].copy()
f3_tot = f3.copy().reset_index(drop=True)
f3_games = f3_tot.drop_duplicates("gid").copy().reset_index(drop=True)
cal_mask_f3 = (f3_tot["fair_b1_yes"] >= 0.10) & (f3_tot["fair_b1_yes"] <= 0.90)
cal_df_f3 = f3_tot[cal_mask_f3].copy()
f3_out = {
    "dates": int(f3_tot["sd"].nunique()), "games": int(f3_tot["gid"].nunique()),
    "tickers": int(f3_tot["ticker"].nunique()), "rows": int(len(f3_tot)),
    "b1_coef": {"const": safe(b1_f3["bt"][0]), "close_tot": safe(b1_f3["bt"][1]),
                "logit_close_p_over": safe(b1_f3["bt"][2]), "res_sd": safe(b1_f3["res_sd"])},
    "variants": {},
}
primary_b_coef_f3 = None
for vid in VARIANT_IDS:
    b_coef = fit_logit_offset_1d(trm_f3[vid].to_numpy(float), trm_f3["y_yes"].to_numpy(float),
                                 trm_f3["offset_logit"].to_numpy(float), LAM_RIDGE)
    if vid == PRIMARY_VARIANT:
        primary_b_coef_f3 = b_coef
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
    desc = descriptive_variant(f3_games, vid, "F3", "main_line")
    roi = eval_roi_cells(f3_tot, vid, "F3", "f3_kalshi")
    nm = near_miss_stats(f3_tot, vid, "F3", "f3_kalshi")
    bins = []
    if vid == PRIMARY_VARIANT:
        _, bins = ece_10bin(p_var, y_cal)
    f3_out["variants"][vid] = {
        "trigger_games": int((f3_games[vid] >= 1).sum()),
        "trigger_share": safe(float((f3_games[vid] >= 1).mean())),
        "descriptive": desc, "calibration_ticker": cal_rec, "roi": roi,
        "near_miss": nm, "calibration_bins_primary_or_v3": bins,
    }
# confirmed pre-tip secondary check for primary variant
try:
    conf = f3_tot.copy()
    conf["conf_ticker"] = pd.to_numeric(conf.get("conf_ticker"), errors="coerce").fillna(0.0)
    cp = conf[(conf["conf_ticker"] >= 1) & (conf[PRIMARY_VARIANT] >= 1)].copy()
    if len(cp) > 0:
        yo = pd.to_numeric(cp["total"], errors="coerce").to_numpy(float) > pd.to_numeric(cp["line"], errors="coerce").to_numpy(float)
        ask_u = pd.to_numeric(cp["na"], errors="coerce").to_numpy(float)
        ask_o = pd.to_numeric(cp["ya"], errors="coerce").to_numpy(float)
        fee_u = fee_taker_ceil(ask_u); fee_o = fee_taker_ceil(ask_o)
        prof_u = (1.0 - yo.astype(float)) - ask_u - fee_u
        prof_o = yo.astype(float) - ask_o - fee_o
        cu = ask_u + fee_u; co = ask_o + fee_o
        gid = cp["gid"].astype(str).to_numpy(); date = cp["date"].astype(str).to_numpy()
        bu = boot_ratio(prof_u, cu, gid, B=min(B_BOOT, 1000), seed=SEED + 51, direction="gt0")
        bo = boot_ratio(prof_o, co, gid, B=min(B_BOOT, 1000), seed=SEED + 52, direction="gt0")
        f3_out["confirmed_pretip_primary"] = {
            "n": int(len(cp)), "n_games": int(cp["gid"].nunique()), "n_dates": int(cp["date"].nunique()),
            "under_roi": safe(bu.get("roi")), "under_roi_ci_gid": [safe(x) for x in bu.get("ci95")],
            "over_roi": safe(bo.get("roi")), "over_roi_ci_gid": [safe(x) for x in bo.get("ci95")],
            "note": "strict pre-tip CONFIRMED both starters subset; small n, diagnostic only",
        }
        add_test(PRIMARY_VARIANT, "ROI_CONF_PRETIP", "F3", "conf_pretip_both", "under", "roi", len(cp),
                 cp["gid"].nunique(), cp["date"].nunique(), bu.get("roi"), bu.get("ci95"), None,
                 bu.get("p"), None, formal=False, note="strict pre-tip confirmed both starters; diagnostic only")
        add_test(PRIMARY_VARIANT, "ROI_CONF_PRETIP", "F3", "conf_pretip_both", "over", "roi", len(cp),
                 cp["gid"].nunique(), cp["date"].nunique(), bo.get("roi"), bo.get("ci95"), None,
                 bo.get("p"), None, formal=False, note="strict pre-tip confirmed both starters; diagnostic only")
    else:
        f3_out["confirmed_pretip_primary"] = {"n": 0, "note": "no confirmed pre-tip primary trigger rows"}
except Exception as e:
    f3_out["confirmed_pretip_primary"] = {"error": str(e)}
results["f3_results"] = f3_out
log(f"F3 done; ledger rows={len(LEDGER)}")

# ---------------------------------------------------------------- saves props (Dabble real lines)
log("=== saves props: Dabble real lines (Nov 2026) + outcome panel")
sv = sv.copy()
for c in ["backup", "g_b2b", "team_b2b", "opp_backup", "opp_g_b2b", "opp_team_b2b"]:
    if c in sv.columns:
        sv[c] = pd.to_numeric(sv[c], errors="coerce").fillna(0.0)
if len(sv) > 0:
    sv["any_b2b"] = ((sv["team_b2b"] >= 1) | (sv["g_b2b"] >= 1)).astype(float)
    sv["team_b2b_backup"] = ((sv["team_b2b"] >= 1) & (sv["backup"] >= 1)).astype(float)
def _sv_num(d, c, default=0.0):
    return pd.to_numeric(d[c], errors="coerce").fillna(default).to_numpy(float) if c in d.columns else np.full(len(d), default)
sv["any_b2b"] = ((sv["team_b2b"] >= 1) | (sv["g_b2b"] >= 1)).astype(float) if len(sv) else np.array([], float)
sv["team_b2b_backup"] = ((sv["team_b2b"] >= 1) & (sv["backup"] >= 1)).astype(float) if len(sv) else np.array([], float)
_sv_bk = _sv_num(sv, "backup"); _sv_gb = _sv_num(sv, "g_b2b"); _sv_tb = _sv_num(sv, "team_b2b")
_sv_rest = _sv_num(sv, "g_rest", 30.0); _sv_sh = pd.to_numeric(sv["start_share"], errors="coerce").to_numpy(float) if "start_share" in sv.columns else np.full(len(sv), np.nan)
_sv_ch = _sv_num(sv, "starter_changed")
trig_dabble = {
    "ALL": np.ones(len(sv), bool),
    "BACKUP_ANY": (_sv_bk >= 1),
    "NON_BACKUP": (_sv_bk < 1),
    "TEAM_B2B": (_sv_tb >= 1),
    "G_B2B": (_sv_gb >= 1),
    "TEAM_B2B_BACKUP": (sv["team_b2b_backup"].to_numpy(float) >= 1) if len(sv) else np.array([], bool),
    "ANY_B2B": (_sv_tb >= 1) | (_sv_gb >= 1),
    "OPP_BACKUP": (_sv_num(sv, "opp_backup") >= 1),
    "OPP_TEAM_B2B": (_sv_num(sv, "opp_team_b2b") >= 1),
    "OPP_G_B2B": (_sv_num(sv, "opp_g_b2b") >= 1),
    "S1_SAVES_BACKUP_LOWSHARE": (_sv_bk >= 1) & (_sv_sh < 0.35),
    "S2_SAVES_BACKUP_REST_GE4": (_sv_bk >= 1) & (_sv_rest >= 4),
    "S3_SAVES_BACKUP_REST_LE2": (_sv_bk >= 1) & (_sv_rest <= 2),
    "S4_SAVES_TEAM_B2B_NONBACKUP": (_sv_tb >= 1) & (_sv_bk < 1),
    "S5_SAVES_STARTER_CHANGED": (_sv_ch >= 1),
    "S8_SAVES_G_B2B_NONBACKUP": (_sv_gb >= 1) & (_sv_bk < 1),
    "S9_SAVES_BACKUP_STARTER_CHANGED": (_sv_bk >= 1) & (_sv_ch >= 1),
    "U1_SAVES_BACKUP_TEAM_B2B_LOWSHARE": (_sv_bk >= 1) & (_sv_tb >= 1) & (_sv_sh < 0.35),
    "U2_SAVES_BACKUP_OPP_TEAM_B2B": (_sv_bk >= 1) & (_sv_num(sv, "opp_team_b2b") >= 1),
    "U3_SAVES_BACKUP_OPP_BACKUP": (_sv_bk >= 1) & (_sv_num(sv, "opp_backup") >= 1),
}
saves_out = {"dabble_real_lines": {}, "outcome_panel": {}}
if len(sv) > 0:
    y_o = sv["y_over"].to_numpy(float)
    fair_o = pd.to_numeric(sv.get("fair_p_over"), errors="coerce").to_numpy(float)
    okf = np.isfinite(fair_o)
    sv_summary = {
        "n_lines": int(len(sv)), "n_games": int(sv["fixture_id"].nunique()),
        "n_dates": int(sv["et_date"].nunique()), "dates": sorted(sv["et_date"].unique().tolist()),
        "mean_bias_saves_minus_line": safe(float(sv["bias_saves_minus_line"].mean())),
        "mean_actual_saves": safe(float(sv["actual_saves"].mean())),
        "under_hit_rate": safe(float(sv["y_under"].mean())),
        "over_hit_rate": safe(float(sv["y_over"].mean())),
        "market_brier_over": safe(float(((np.clip(fair_o[okf], 1e-6, 1 - 1e-6) - y_o[okf]) ** 2).mean())) if okf.any() else None,
        "mean_under_roi": safe(float(sv["under_roi"].mean())),
        "mean_over_roi": safe(float(sv["over_roi"].mean())),
        "near_miss_share_half_line": safe(float((np.abs(sv["actual_saves"].to_numpy(float) - sv["line"].to_numpy(float)) == 0.5).mean())),
        "note": "Real Dabble decimal odds (no Kalshi fee); only 5 ET dates -> diagnostic only, no EDGE claim.",
    }
    for name, mask in trig_dabble.items():
        z = sv[mask].copy()
        if len(z) == 0:
            continue
        bias = z["bias_saves_minus_line"].to_numpy(float)
        cl_g = z["fixture_id"].astype(str).to_numpy()
        cl_d = z["et_date"].astype(str).to_numpy()
        bb = boot_mean(bias, cl_g, B=B_BOOT, seed=SEED + 61, direction="two")
        bb_d = boot_mean(bias, cl_d, B=B_BOOT, seed=SEED + 62, direction="two")
        br_u = boot_mean(z["under_roi"].to_numpy(float), cl_g, B=B_BOOT, seed=SEED + 63, direction="gt0")
        br_u_d = boot_mean(z["under_roi"].to_numpy(float), cl_d, B=B_BOOT, seed=SEED + 64, direction="gt0")
        br_o = boot_mean(z["over_roi"].to_numpy(float), cl_g, B=B_BOOT, seed=SEED + 65, direction="gt0")
        br_o_d = boot_mean(z["over_roi"].to_numpy(float), cl_d, B=B_BOOT, seed=SEED + 66, direction="gt0")
        rec = {
            "n": int(len(z)), "n_games": int(z["fixture_id"].nunique()),
            "n_dates": int(z["et_date"].nunique()),
            "mean_bias": safe(bb.get("mean")), "bias_ci_gid": [safe(x) for x in bb["ci95"]],
            "bias_ci_date": [safe(x) for x in bb_d["ci95"]],
            "p_bias_gid": safe(bb.get("p")), "p_bias_date": safe(bb_d.get("p")),
            "under_hit": safe(float(z["y_under"].mean())), "over_hit": safe(float(z["y_over"].mean())),
            "under_roi": safe(br_u.get("mean")), "under_roi_ci_gid": [safe(x) for x in br_u["ci95"]],
            "under_roi_ci_date": [safe(x) for x in br_u_d["ci95"]],
            "under_roi_p_gid": safe(br_u.get("p")), "under_roi_p_date": safe(br_u_d.get("p")),
            "over_roi": safe(br_o.get("mean")), "over_roi_ci_gid": [safe(x) for x in br_o["ci95"]],
            "over_roi_ci_date": [safe(x) for x in br_o_d["ci95"]],
            "over_roi_p_gid": safe(br_o.get("p")), "over_roi_p_date": safe(br_o_d.get("p")),
            "near_miss_share_half_line": safe(float((np.abs(z["actual_saves"].to_numpy(float) - z["line"].to_numpy(float)) == 0.5).mean())),
        }
        saves_out["dabble_real_lines"][name] = rec
        note = "Dabble real decimal odds; 5 ET dates only; diagnostic only (non-formal)"
        add_test(name, "SAVES_DABBLE", "DABBLE_202611", "saves_prop", "under_focus", "bias_saves_minus_line",
                 len(z), z["fixture_id"].nunique(), z["et_date"].nunique(), bb.get("mean"),
                 bb.get("ci95"), bb_d.get("ci95"), bb.get("p"), bb_d.get("p"), formal=False, note=note)
        add_test(name, "SAVES_DABBLE", "DABBLE_202611", "saves_prop", "under", "roi", len(z),
                 z["fixture_id"].nunique(), z["et_date"].nunique(), br_u.get("mean"),
                 br_u.get("ci95"), br_u_d.get("ci95"), br_u.get("p"), br_u_d.get("p"), formal=False, note=note)
        add_test(name, "SAVES_DABBLE", "DABBLE_202611", "saves_prop", "over", "roi", len(z),
                 z["fixture_id"].nunique(), z["et_date"].nunique(), br_o.get("mean"),
                 br_o.get("ci95"), br_o_d.get("ci95"), br_o.get("p"), br_o_d.get("p"), formal=False, note=note)
    # backup vs nonbackup bias diff
    for tname, tmask in [("BACKUP_ANY", _sv_bk >= 1),
                         ("TEAM_B2B", _sv_tb >= 1),
                         ("OPP_BACKUP", _sv_num(sv, "opp_backup") >= 1),
                         ("S1_SAVES_BACKUP_LOWSHARE", (_sv_bk >= 1) & (_sv_sh < 0.35)),
                         ("S2_SAVES_BACKUP_REST_GE4", (_sv_bk >= 1) & (_sv_rest >= 4)),
                         ("S4_SAVES_TEAM_B2B_NONBACKUP", (_sv_tb >= 1) & (_sv_bk < 1)),
                         ("S5_SAVES_STARTER_CHANGED", (_sv_ch >= 1)),
                         ("U1_SAVES_BACKUP_TEAM_B2B_LOWSHARE", (_sv_bk >= 1) & (_sv_tb >= 1) & (_sv_sh < 0.35)),
                         ("U2_SAVES_BACKUP_OPP_TEAM_B2B", (_sv_bk >= 1) & (_sv_num(sv, "opp_team_b2b") >= 1)),
                         ("U3_SAVES_BACKUP_OPP_BACKUP", (_sv_bk >= 1) & (_sv_num(sv, "opp_backup") >= 1))]:
        bd_ = boot_diff_means(sv["bias_saves_minus_line"].to_numpy(float), tmask,
                              sv["fixture_id"].astype(str).to_numpy(), B=B_BOOT, seed=SEED + 67, direction=None) if False else None
        bd_ = boot_diff_means(sv["bias_saves_minus_line"].to_numpy(float), tmask,
                              sv["fixture_id"].astype(str).to_numpy(), B=B_BOOT, seed=SEED + 67)
        saves_out["dabble_real_lines"][f"DIFF_{tname}_vs_NON"] = {
            "n": bd_["n"], "n1": bd_["n1"], "n0": bd_["n0"], "mean1": safe(bd_["mean1"]),
            "mean0": safe(bd_["mean0"]), "diff": safe(bd_["diff"]),
            "ci_gid": [safe(x) for x in bd_["ci95"]], "p_gid": safe(bd_["p"]),
        }
        add_test(tname, "SAVES_DABBLE_DIFF", "DABBLE_202611", "saves_prop_vs_non", "under_focus", "diff_bias",
                 bd_["n"], int(sv.loc[tmask, "fixture_id"].nunique()) if tmask.any() else 0,
                 int(sv.loc[tmask, "et_date"].nunique()) if tmask.any() else 0,
                 bd_["diff"], bd_["ci95"], None, bd_["p"], None, formal=False,
                 note="trigger minus non-trigger; 5 ET dates only; diagnostic only")
    saves_out["dabble_real_lines"]["summary"] = sv_summary

# saves outcome panel (large sample, no market line)
so = so.copy()
for c in ["backup", "g_b2b", "team_b2b"]:
    so[c] = pd.to_numeric(so[c], errors="coerce").fillna(0.0)
so["saves"] = pd.to_numeric(so["saves"], errors="coerce")
so["shotsAgainst"] = pd.to_numeric(so["shotsAgainst"], errors="coerce")
so["goalsAgainst"] = pd.to_numeric(so["goalsAgainst"], errors="coerce")
so["prev5_saves_mean"] = pd.to_numeric(so["prev5_saves_mean"], errors="coerce")
so["saves_surprise"] = so["saves"] - so["prev5_saves_mean"]
_so_bk = so["backup"].to_numpy(float); _so_gb = so["g_b2b"].to_numpy(float); _so_tb = so["team_b2b"].to_numpy(float)
_so_rest = pd.to_numeric(so.get("g_rest"), errors="coerce").fillna(30.0).to_numpy(float) if "g_rest" in so.columns else np.full(len(so), 30.0)
_so_sh = pd.to_numeric(so["start_share"], errors="coerce").to_numpy(float) if "start_share" in so.columns else np.full(len(so), np.nan)
_so_ch = pd.to_numeric(so.get("starter_changed"), errors="coerce").fillna(0.0).to_numpy(float) if "starter_changed" in so.columns else np.zeros(len(so))
_so_p5 = pd.to_numeric(so["prev5_saves_mean"], errors="coerce").to_numpy(float)
# derive team three-in-four (3 games in 4 days including current) from strictly prior + current schedule rows
so["date_dt"] = pd.to_datetime(so["date"], errors="coerce")
_so_tif = np.zeros(len(so), dtype=bool)
for _team, _idx in so.groupby("team", sort=False).groups.items():
    _loc = list(_idx)
    _dts = so.loc[_loc, "date_dt"].to_numpy()
    _order = np.argsort(_dts, kind="mergesort")
    _sdts = _dts[_order]; _sidx = np.array(_loc)[_order]
    _j = 0
    for _i in range(len(_sdts)):
        while _j < len(_sdts) and (_sdts[_i] - _sdts[_j]) > np.timedelta64(3, "D"):
            _j += 1
        if _i - _j + 1 >= 3:
            _so_tif[_sidx[_i]] = True
so["team_three_in_four"] = _so_tif
_so_tif_a = so["team_three_in_four"].to_numpy(bool)
trig_out = {
    "BACKUP_ANY": (_so_bk >= 1),
    "TEAM_B2B": (_so_tb >= 1),
    "G_B2B": (_so_gb >= 1),
    "TEAM_B2B_BACKUP": ((_so_tb >= 1) & (_so_bk >= 1)),
    "BACKUP_ON_G_B2B": ((_so_bk >= 1) & (_so_gb >= 1)),
    "S1_SAVES_BACKUP_LOWSHARE": (_so_bk >= 1) & (_so_sh < 0.35),
    "S2_SAVES_BACKUP_REST_GE4": (_so_bk >= 1) & (_so_rest >= 4),
    "S3_SAVES_BACKUP_REST_LE2": (_so_bk >= 1) & (_so_rest <= 2),
    "S4_SAVES_TEAM_B2B_NONBACKUP": (_so_tb >= 1) & (_so_bk < 1),
    "S5_SAVES_STARTER_CHANGED": (_so_ch >= 1),
    "S6_SAVES_BACKUP_HOT_PREV5": (_so_bk >= 1) & (_so_p5 >= 26.0),
    "S7_SAVES_BACKUP_COLD_PREV5": (_so_bk >= 1) & (_so_p5 < 23.0),
    "S8_SAVES_G_B2B_NONBACKUP": (_so_gb >= 1) & (_so_bk < 1),
    "S9_SAVES_BACKUP_STARTER_CHANGED": (_so_bk >= 1) & (_so_ch >= 1),
    "U1_SAVES_BACKUP_TEAM_B2B_LOWSHARE": (_so_bk >= 1) & (_so_tb >= 1) & (_so_sh < 0.35),
    "U2_SAVES_TEAM_B2B_3IN4": (_so_tb >= 1) & _so_tif_a,
    "U3_SAVES_BACKUP_TEAM_B2B_3IN4": (_so_bk >= 1) & (_so_tb >= 1) & _so_tif_a,
    "U4_SAVES_TEAM_B2B_NONBACKUP_SHORTREST": (_so_tb >= 1) & (_so_bk < 1) & (_so_rest <= 2),
}
for tname, tmask in trig_out.items():
    rec = {}
    for metric in ["saves", "shotsAgainst", "goalsAgainst", "saves_surprise"]:
        vals = so[metric].to_numpy(float)
        gid = so["gid"].astype(str).to_numpy()
        b = boot_diff_means(vals, tmask, gid, B=B_BOOT, seed=SEED + 71)
        rec[metric] = {"n": b["n"], "n1": b["n1"], "n0": b["n0"],
                       "mean1": safe(b["mean1"]), "mean0": safe(b["mean0"]),
                       "diff": safe(b["diff"]), "ci_gid": [safe(x) for x in b["ci95"]],
                       "p_gid": safe(b["p"])}
        add_test(tname, "SAVES_OUTCOME", "ALL_2024_2026", "all_starts", "outcome", f"diff_{metric}",
                 b["n"], so["gid"].nunique(), so["date"].nunique(), b["diff"], b["ci95"], None,
                 b["p"], None, formal=(b["n1"] >= 50 and b["n0"] >= 50),
                 note="outcome-only diagnostic (no saves-prop line/price exists for this panel)")
    saves_out["outcome_panel"][tname] = rec
results["saves_results"] = saves_out
log(f"saves analysis done; ledger rows={len(LEDGER)}")

# ---------------------------------------------------------------- multiplicity
ledger = pd.DataFrame(LEDGER)
if len(ledger) > 0:
    for col in ["q_bh_gid", "q_bh_date", "p_holm_gid", "p_holm_date", "q_fam_bh_gid"]:
        ledger[col] = np.nan
    fm = ledger["formal"].astype(bool)
    if fm.any():
        for pcol, qcol in [("p_gid", "q_bh_gid"), ("p_date", "q_bh_date")]:
            pv = pd.to_numeric(ledger.loc[fm, pcol], errors="coerce").to_numpy(float)
            ledger.loc[fm, qcol] = bh_adjust(pv)
        ledger.loc[fm, "p_holm_gid"] = holm_adjust(pd.to_numeric(ledger.loc[fm, "p_gid"], errors="coerce").to_numpy(float))
        for fam, idx in ledger[fm].groupby("family").groups.items():
            sub = ledger.loc[idx, "p_gid"]
            ledger.loc[idx, "q_fam_bh_gid"] = bh_adjust(pd.to_numeric(sub, errors="coerce").to_numpy(float))
    ledger.to_csv(OUT_DIR / "ledger.csv", index=False)
log(f"ledger rows={len(ledger)} formal={int(fm.sum())} by_family={ledger['family'].value_counts().to_dict()}")

# variant summary
summary_rows = []
for fold in ["F1", "F2", "F3"]:
    for vid in VARIANT_IDS:
        if fold == "F3":
            v = results["f3_results"]["variants"][vid]
            summary_rows.append({
                "fold": fold, "variant_id": vid,
                "trigger_train_games": None,
                "trigger_test_games": v["trigger_games"],
                "trigger_test_share": v["trigger_share"],
                "mean_total_diff_test": (v["descriptive"] or {}).get("diff_total"),
                "diff_bias_test": (v["descriptive"] or {}).get("diff_bias"),
                "diff_under_rate_test": (v["descriptive"] or {}).get("diff_under_rate"),
                "coef_b": (v["calibration_ticker"] or {}).get("coef_b"),
                "dBrier_vs_B1": (v["calibration_ticker"] or {}).get("dBrier"),
                "dLogLoss_vs_B1": (v["calibration_ticker"] or {}).get("dLogLoss"),
                "roi_over_all": (v["roi"].get("all_over") or {}).get("roi"),
                "roi_under_all": (v["roi"].get("all_under") or {}).get("roi"),
                "roi_over_near": (v["roi"].get("near_main_over") or {}).get("roi"),
                "roi_under_near": (v["roi"].get("near_main_under") or {}).get("roi"),
                "near_miss_share_trigger": (v["near_miss"].get("trigger") or {}).get("near_miss_share"),
                "near_miss_under_roi_trigger": (v["near_miss"].get("trigger") or {}).get("near_miss_under_roi"),
                "near_miss_over_roi_trigger": (v["near_miss"].get("trigger") or {}).get("near_miss_over_roi"),
            })
        else:
            v = results["hist_results"]["folds"][fold]["variants"][vid]
            summary_rows.append({
                "fold": fold, "variant_id": vid,
                "trigger_train_games": v["trigger_train_games"],
                "trigger_test_games": v["trigger_test_games"],
                "trigger_test_share": v["trigger_test_share"],
                "mean_total_diff_test": (v["descriptive"] or {}).get("diff_total"),
                "diff_bias_test": (v["descriptive"] or {}).get("diff_bias"),
                "diff_under_rate_test": (v["descriptive"] or {}).get("diff_under_rate"),
                "coef_b": (v["calibration_ticker"] or {}).get("coef_b"),
                "dBrier_vs_B1": (v["calibration_ticker"] or {}).get("dBrier"),
                "dLogLoss_vs_B1": (v["calibration_ticker"] or {}).get("dLogLoss"),
                "roi_over_all": (v["roi"].get("all_over") or {}).get("roi"),
                "roi_under_all": (v["roi"].get("all_under") or {}).get("roi"),
                "roi_over_near": (v["roi"].get("near_main_over") or {}).get("roi"),
                "roi_under_near": (v["roi"].get("near_main_under") or {}).get("roi"),
                "near_miss_share_trigger": (v["near_miss"].get("trigger") or {}).get("near_miss_share"),
                "near_miss_under_roi_trigger": (v["near_miss"].get("trigger") or {}).get("near_miss_under_roi"),
                "near_miss_over_roi_trigger": (v["near_miss"].get("trigger") or {}).get("near_miss_over_roi"),
            })
pd.DataFrame(summary_rows).to_csv(OUT_DIR / "variant_summary.csv", index=False)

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
    "saves_prop_real_market_dates": int(sv["et_date"].nunique()) if len(sv) else 0,
    "note": ("Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 "
             "(clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI "
             "(15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent "
             "locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable; "
             "real saves-prop history covers only 5 ET dates and maker shadow_sim has zero KXNHLTOTAL rows; "
             "fail-closed -> NO EDGE."),
}
results["gates"] = gates
results["guardrails"] = {
    "translated_main_fair_rows_used": 0,
    "realvig_f1_f2_anchor": "games_analysis.pkl close_tot/close_p_over (B1) + real sportsbook alternate_totals best decimal odds/fair consensus from fbq797_nhl_alts_raw.parquet",
    "f3_real_asks": "quote_time_log KXNHLTOTAL spread<=0.05 exact ceil taker fee, ET slate_date",
    "f3_full_coverage_gate": bool(coverage.get("full_f3_coverage_gate")),
    "et_slate_date_joins": True,
    "f3_cutoff_date": "<=2026-12-26",
    "maker_fill_simulator_run": True,
    "maker_claim": bool(maker_sim.get("maker_claim_allowed")),
    "saves_prop_real_lines": "Dabble board only (Nov 10-14 2026 ET, 5 dates), real decimal odds, no Kalshi fee",
    "saves_prop_kalshi_series": False,
    "sqlite_opened": False,
    "live_wiring": False,
    "sgp_rfq_claims": False,
    "nth_root_smearing": False,
}
# Save F3 primary variant side-level predictions for frozen_evaluator (temporary; deleted after eval)
try:
    vid = PRIMARY_VARIANT
    b_coef = primary_b_coef_f3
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
    results["frozen_eval_hint"] = {"variant": f"FBQGFATU_F3_{PRIMARY_VARIANT}", "rows": len(rows),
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
