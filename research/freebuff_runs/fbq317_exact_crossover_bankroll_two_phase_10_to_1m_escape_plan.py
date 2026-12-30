#!/usr/bin/env python3
"""FBQ-317: Exact crossover bankroll ($10..$100) & two-phase small-bankroll
escape architecture ($10 -> $100 -> $1M) under $1 integer stakes & empirical
edge streams.

Research only. Strictly read-only inputs:
  - research/freebuff_runs/fs_parlay_legs.parquet          (F1/F2 empirical streams)
  - research/freebuff_runs/fs_parlay_forward_legs.parquet   (F3 Dec-2026 real-ask check)
  - research/freebuff_runs/fbq303_edge_sensitivity_10_to_1m_compounding_architecture_comparison.json (reference only, not required at runtime)
No SQLite database is opened. No bets, no trading APIs, no credential/env reads,
no git commit/push. All outputs stay in research/freebuff_runs/.

Design (extends FBQ-303):
  - B0 sweep {10,15,20,30,40,60,80,100} x caps {50,250,1000} x taker/maker fees.
  - Streams: parametric edges e in {0,1,2,3,5}pp (p_true=clip(fair+e)) plus three
    empirical walk-forward streams (train-isotonic recalibrated p_true):
    EMP296_NFL (NFL-only universe), EMP299_SHOOT (all legs + banded train-only
    shooting-NO joint lift L for P3 bundles), EMPHC80 (fair in [0.80,0.90]
    high-certainty universe; NHL-80c coverage reported, NHL test legs >=0.80 are
    near-absent in F1/F2 so the band pools all sports).
  - Phase-1 escape policies (B < B_crit): P1 flat $1 singles; P2 $1 daily
    high-certainty rollover p in [0.80,0.90] reset N=3/4/5 with 25% profit-lock
    ratchet; P3 $1 2-5x shooting-coupled NO clusters; P4 $1 10-50x staggered
    tickets with SLQ-017-style final-leg hedge once pre-hedge cash >= <redacted>.
    P5 hybrid: P2_roll4 below B_switch in {30,50,75,100}, 0.50x fractional-Kelly
    singles at/above. References REF_A025/REF_A050 = pure Phase-2 Kelly.
  - $1 integer friction: Kelly desired stake is floored to integer contracts;
    when f>0 a minimum $1 stake (floor(1/cost) contracts, >=1 contract) is
    forced if remaining cash >= <redacted> (FBQ-303 convention) -> overbetting at low B0.
  - N=5000 paired date-resampled paths (same resampled date sequence + same leg
    outcome draws across B0/cap/variants within a batch), horizons 365/730d
    (730d run, 365d snapshot), F1 + F2 walk-forward, Nov 28-29 excluded,
    zero gid overlap asserted. Path bootstrap B=1000; date- and gid-clustered
    bootstrap CIs on stream-conditional ticket ROI (B=1000); full-family BH+Holm.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtri, ndtr
from sklearn.isotonic import IsotonicRegression

HERE = Path("/workspace/master-betting/research/freebuff_runs")
LEGS = HERE / "fs_parlay_legs.parquet"
FWD = HERE / "fs_parlay_forward_legs.parquet"
OUT_JSON = HERE / "fbq317_exact_crossover_bankroll_two_phase_10_to_1m_escape_plan.json"
OUT_MD = HERE / "fbq317_exact_crossover_bankroll_two_phase_10_to_1m_escape_plan.md"
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-317"
SEED = 3172026
SMOKE = os.environ.get("FBQ317_SMOKE", "0") == "1"
N_PATHS = 200 if SMOKE else 5000
DAYS_TO_SIM = 40 if SMOKE else 730
SNAP_DAY = 20 if SMOKE else 365
B_BOOT = 200 if SMOKE else 1000
B_BOOT_ROI = 200 if SMOKE else 1000
HORIZONS = [DAYS_TO_SIM] if SMOKE else [365, 730]

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
BAD_MMDD = {"11-28", "11-29"}
FEE_MODES = ["taker", "maker"]
FEE_RATES = {"taker": 0.07, "maker": 0.0175}
CAPS = [50.0, 250.0, 1000.0]
B0S = [10.0, 15.0, 20.0, 30.0, 40.0, 60.0, 80.0, 100.0]
CFG_B0 = np.array([b for b in B0S for _ in CAPS], float)          # 24 configs
CFG_CAP = np.array(CAPS * len(B0S), float)
NCFG = len(CFG_B0)
RUIN_LEVEL = 1.0
TARGETS_ESC = 100.0
TARGETS = [10_000.0, 100_000.0, 1_000_000.0]
U = 16
J_KELLY = 4
K_STAG_MAX = 6
from scipy.special import roots_hermitenorm as _rhn
GH_Z, _GH_W = _rhn(31)
GH_WN = _GH_W / np.sqrt(2.0 * np.pi)

STREAMS = [
    {"id": "e0.00", "kind": "param", "e": 0.00, "universe": "all"},
    {"id": "e0.01", "kind": "param", "e": 0.01, "universe": "all"},
    {"id": "e0.02", "kind": "param", "e": 0.02, "universe": "all"},
    {"id": "e0.03", "kind": "param", "e": 0.03, "universe": "all"},
    {"id": "e0.05", "kind": "param", "e": 0.05, "universe": "all"},
    {"id": "EMP296_NFL", "kind": "emp", "e": None, "universe": "NFL"},
    {"id": "EMP299_SHOOT", "kind": "emp299", "e": None, "universe": "all"},
    {"id": "EMPHC80", "kind": "emp", "e": None, "universe": "HC80"},
]

VARIANTS = [
    ("P1_flat1", "P1", "Flat $1 singles (best-score leg/day)"),
    ("P2_roll3", "P2", "$1 high-certainty rollover p[0.80,0.90] reset N=3 + 25% profit-lock"),
    ("P2_roll4", "P2", "$1 high-certainty rollover p[0.80,0.90] reset N=4 + 25% profit-lock"),
    ("P2_roll5", "P2", "$1 high-certainty rollover p[0.80,0.90] reset N=5 + 25% profit-lock"),
    ("P3_shootNO", "P3", "$1 2-5x shooting-coupled NO clusters (pts+tpm[+reb/ast])"),
    ("P4_stagHedge", "P4", "$1 10-50x staggered tickets + SLQ-017 final-leg hedge (cash>=5)"),
    ("P5_sw30", "P5", "Hybrid P2_roll4 -> 0.50x Kelly at B_switch=$30"),
    ("P5_sw50", "P5", "Hybrid P2_roll4 -> 0.50x Kelly at B_switch=$50"),
    ("P5_sw75", "P5", "Hybrid P2_roll4 -> 0.50x Kelly at B_switch=$75"),
    ("P5_sw100", "P5", "Hybrid P2_roll4 -> 0.50x Kelly at B_switch=$100"),
    ("REF_A025", "REF", "Phase-2 fractional Kelly singles 0.25x (reference)"),
    ("REF_A050", "REF", "Phase-2 fractional Kelly singles 0.50x (incumbent reference)"),
]
VNAMES = [v[0] for v in VARIANTS]
V_ARCH = {v[0]: v[1] for v in VARIANTS}
V_LABEL = {v[0]: v[2] for v in VARIANTS}
V_INDEX = {v: i for i, v in enumerate(VNAMES)}
ROLL_RESET = {"P2_roll3": 3, "P2_roll4": 4, "P2_roll5": 5}
SWITCHES = {"P5_sw30": 30.0, "P5_sw50": 50.0, "P5_sw75": 75.0, "P5_sw100": 100.0}
GROUP_OF = {}
for _v in VNAMES:
    GROUP_OF[_v] = {"P1": "singles", "P2": "roll", "P3": "cluster", "P4": "stag",
                    "P5": "singles", "REF": "singles"}[V_ARCH[_v]]

T0 = time.time()


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def fee(price, mode):
    r = FEE_RATES[mode]
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(r * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    out = np.full(n, np.nan)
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


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * pv[idx])
        run = max(run, val)
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def p_greater_zero(x):
    n = len(x)
    m = float(np.mean(x))
    s = float(np.std(x, ddof=1)) if n > 1 else 0.0
    if s <= 1e-15:
        return 1.0 if abs(m) < 1e-15 else 0.0
    z = m / (s / math.sqrt(n))
    return float(math.erfc(abs(z) / math.sqrt(2.0)))


def copula_joint(p_arr, rho):
    """Equicorrelated Gaussian copula joint P(all hit) via Gauss-Hermite."""
    p = np.clip(np.asarray(p_arr, float), 1e-6, 1 - 1e-6)
    if len(p) == 1:
        return float(p[0])
    rho = float(np.clip(rho, 0.0, 0.9))
    z = ndtri(p)
    sr = math.sqrt(rho)
    sc = math.sqrt(max(1.0 - rho, 1e-9))
    # (n_nodes, K)
    arg = (z[None, :] - sr * GH_Z[:, None]) / sc
    prod = np.prod(ndtr(arg), axis=1)
    return float(np.sum(GH_WN * prod))


def clustered_roi(roi, clusters, rng, B):
    """Cluster-bootstrap (resample clusters) mean ROI 95% percentile CI."""
    roi = np.asarray(roi, float)
    if len(roi) == 0:
        return {"mean_roi": None, "ci95": [None, None], "n": 0, "n_clusters": 0}
    codes, uniq = pd.factorize(np.asarray(clusters).astype(str))
    C = len(uniq)
    sums = np.bincount(codes, weights=roi, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    mean = float(roi.mean())
    if C < 2 or B <= 0:
        return {"mean_roi": mean, "ci95": [mean, mean], "n": int(len(roi)), "n_clusters": int(C)}
    idx = rng.integers(0, C, size=(B, C))
    bs = sums[idx].sum(axis=1)
    bc = cnts[idx].sum(axis=1)
    boots = bs / np.maximum(bc, 1e-12)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"mean_roi": mean, "ci95": [float(lo), float(hi)],
            "n": int(len(roi)), "n_clusters": int(C)}


# ---------------------------------------------------------------------- data
def load_legs():
    cols = ["sport", "season", "date", "gid", "entity", "market", "side",
            "ask", "fair", "hit", "alt_dist"]
    d = pd.read_parquet(LEGS, columns=cols)
    d = d[~d.date.str[5:10].isin(BAD_MMDD)].copy()
    d = d[d.ask.between(0.05, 0.95) & d.fair.between(0.05, 0.95) & d.hit.isin([0, 1])]
    return d.reset_index(drop=True)


def _sample_pair_corr(df, group_cols, diff_gid=True, diff_col=None, n_try=8000, rng=None):
    """Mean product of standardized residuals for random within-group pairs."""
    p = np.clip(df["_p_iso"].values, 0.01, 0.99)
    z = (df.hit.values - p) / np.sqrt(np.clip(p * (1 - p), 1e-4, 1.0))
    idx_by = df.groupby(group_cols).indices
    keys = list(idx_by.keys())
    if not keys:
        return 0.0
    gids = df.gid.astype(str).values
    mkt = df.market.astype(str).values if diff_col == "market" else None
    vals = []
    tries = 0
    while len(vals) < 2000 and tries < n_try:
        tries += 1
        ix = idx_by[keys[int(rng.integers(0, len(keys)))]]
        if len(ix) < 2:
            continue
        i, j = rng.choice(ix, 2, replace=False)
        if diff_gid and gids[i] == gids[j]:
            continue
        if mkt is not None and mkt[i] == mkt[j]:
            continue
        vals.append(z[i] * z[j])
    return float(np.mean(vals)) if vals else 0.0


def _shooting_bundles(df):
    """Vectorized same-player NBA NO shooting bundles (pts+tpm[+reb/ast])."""
    sub = df[(df.sport == "NBA") & (df.side == "NO") & (df.alt_dist == 0) &
             df.market.isin(["pts", "tpm", "reb", "ast"])]
    if len(sub) == 0:
        return pd.DataFrame(columns=["date", "gid", "entity", "K", "prodfair", "joint"])
    piv_f = sub.pivot_table(index=["date", "gid", "entity"], columns="market",
                            values="fair", aggfunc="first")
    piv_h = sub.pivot_table(index=["date", "gid", "entity"], columns="market",
                            values="hit", aggfunc="first")
    for c in ["pts", "tpm", "reb", "ast"]:
        if c not in piv_f.columns:
            piv_f[c] = np.nan
            piv_h[c] = np.nan
    base = piv_f["pts"].notna() & piv_f["tpm"].notna()
    rows = []
    use3_reb = base & piv_f["reb"].notna()
    use3_ast = base & ~piv_f["reb"].notna() & piv_f["ast"].notna()
    use2 = base & ~piv_f["reb"].notna() & ~piv_f["ast"].notna()
    for mask, K, mkts in [(use3_reb, 3, ["pts", "tpm", "reb"]),
                          (use3_ast, 3, ["pts", "tpm", "ast"]),
                          (use2, 2, ["pts", "tpm"])]:
        if not mask.any():
            continue
        pf = np.prod(piv_f.loc[mask, mkts].values, axis=1)
        jh = np.all(piv_h.loc[mask, mkts].values > 0.5, axis=1).astype(float)
        idx = piv_f.index[mask]
        part = pd.DataFrame({
            "date": [i[0] for i in idx], "gid": [str(i[1]) for i in idx],
            "entity": [i[2] for i in idx], "K": K, "prodfair": pf, "joint": jh})
        rows.append(part)
    if not rows:
        return pd.DataFrame(columns=["date", "gid", "entity", "K", "prodfair", "joint"])
    return pd.concat(rows, ignore_index=True)


def _lift_bins(bundles_train):
    out = {}
    for K in (2, 3):
        b = bundles_train[bundles_train.K == K]
        if len(b) < 50:
            out[K] = {"edges": None, "L": [1.0], "n": int(len(b))}
            continue
        edges = np.quantile(b.prodfair.values, [0, 0.2, 0.4, 0.6, 0.8, 1.0])
        edges = np.unique(edges)
        Ls = []
        for lo, hi in zip(edges[:-1], edges[1:]):
            m = (b.prodfair.values >= lo) & (b.prodfair.values <= hi if hi == edges[-1]
                                             else b.prodfair.values < hi)
            Ls.append(float(np.clip(b.joint.values[m].mean() /
                                    max(b.prodfair.values[m].mean(), 1e-9), 0.2, 3.0))
                        if m.sum() >= 10 else 1.0)
        out[K] = {"edges": [float(x) for x in edges], "L": Ls, "n": int(len(b))}
    return out


def _lift_apply(lift, K, prodfair):
    info = lift.get(K) or lift.get(2)
    if info is None or info["edges"] is None:
        return 1.0
    edges = info["edges"]
    b = int(np.searchsorted(edges[1:-1], prodfair, side="right"))
    b = min(max(b, 0), len(info["L"]) - 1)
    return float(info["L"][b])


def fit_fold(d, fold, fold_id):
    tr = d[d.season.isin(fold["train"])].copy()
    te = d[d.season == fold["test"]].copy()
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.01, y_max=0.99)
    iso.fit(tr.fair.values, tr.hit.values.astype(float))
    tr["_p_iso"] = np.clip(iso.predict(tr.fair.values), 0.01, 0.99)
    te["p_iso"] = np.clip(iso.predict(te.fair.values), 0.01, 0.99)
    gap_map = (tr.ask - tr.fair).groupby(tr.sport).median().to_dict()
    gap_map = {k: float(max(v, 0.0)) for k, v in gap_map.items()}
    gap_map["_global"] = float(max(0.0, np.median((tr.ask - tr.fair).values)))
    overlap = len(set(te.gid.astype(str)) & set(tr.gid.astype(str)))
    rng = np.random.default_rng(SEED + 11 * fold_id)
    rho_date = float(np.clip(_sample_pair_corr(tr, ["date"], diff_gid=True, rng=rng), 0.0, 0.10))
    tr_nb = tr[(tr.sport == "NBA") & (tr.side == "NO")]
    rho_game = float(np.clip(
        _sample_pair_corr(tr_nb.assign(_p_iso=tr_nb["_p_iso"]), ["gid", "entity"],
                          diff_gid=False, diff_col="market", rng=rng), 0.0, 0.5)) if len(tr_nb) else 0.0
    by_date = {}
    for dt, g in te.groupby("date", sort=True):
        by_date[str(dt)] = {
            "fair": g.fair.values.astype(float), "ask": g.ask.values.astype(float),
            "p_iso": g.p_iso.values.astype(float), "hit": g.hit.values.astype(int),
            "gid": g.gid.astype(str).values, "sport": g.sport.astype(str).values,
            "market": g.market.astype(str).values, "side": g.side.astype(str).values,
            "entity": g.entity.astype(str).values,
            "alt_dist": g.alt_dist.values.astype(float),
        }
    dates = sorted(by_date.keys())
    # P3 bundles per test date: local positions into by_date arrays
    pos = {}
    for dt in dates:
        g = by_date[dt]
        for i in range(len(g["fair"])):
            if g["sport"][i] == "NBA" and g["side"][i] == "NO" and g["market"][i] in ("pts", "tpm", "reb", "ast") and g["alt_dist"][i] == 0:
                pos.setdefault((dt, g["gid"][i], g["entity"][i], g["market"][i]), i)
    bundles_by_date = {dt: [] for dt in dates}
    keys = {(dt, gid, ent) for (dt, gid, ent, _m) in pos.keys()}
    for (dt, gid, ent) in keys:
        def ix(m):
            return pos.get((dt, gid, ent, m), -1)
        if ix("pts") < 0 or ix("tpm") < 0:
            continue
        if ix("reb") >= 0:
            idxs = [ix("pts"), ix("tpm"), ix("reb")]
        elif ix("ast") >= 0:
            idxs = [ix("pts"), ix("tpm"), ix("ast")]
        else:
            idxs = [ix("pts"), ix("tpm")]
        bundles_by_date[dt].append({"gid": gid, "idx": idxs, "entity": ent})
    lift = _lift_bins(_shooting_bundles(tr))
    meta = {
        "fold": fold["name"], "train_seasons": fold["train"], "test_season": fold["test"],
        "zero_gid_overlap": bool(overlap == 0), "gid_overlap_n": int(overlap),
        "n_train_legs": int(len(tr)), "n_test_legs": int(len(te)),
        "n_test_dates": int(len(dates)), "n_test_distinct_gids": int(te.gid.nunique()),
        "same_date_cross_game_rho": rho_date, "same_game_shooting_rho": rho_game,
        "train_sport_median_ask_gap": gap_map,
        "excluded_mmdd": sorted(BAD_MMDD),
        "test_brier_isotonic": float(np.mean((te.p_iso.values - te.hit.values) ** 2)),
        "test_brier_fair": float(np.mean((te.fair.values - te.hit.values) ** 2)),
        "emp299_lift_bins": {str(k): {"n": v["n"], "L": v["L"], "edges": v["edges"]}
                             for k, v in lift.items()},
        "nhl80c_test_coverage": {
            "n_legs_fair_ge_0.80": int(((te.sport == "NHL") & (te.fair >= 0.80)).sum()),
            "n_legs_fair_0.80_0.90": int(((te.sport == "NHL") & (te.fair >= 0.80) & (te.fair <= 0.90)).sum()),
            "n_dates_any_sport_fair_0.80_0.90": int(te[(te.fair >= 0.80) & (te.fair <= 0.90)].date.nunique()),
        },
        "nfl_test_dates": int(te[te.sport == "NFL"].date.nunique()),
    }
    store = {"fold": fold, "fold_id": fold_id, "by_date": by_date, "dates": dates,
             "gap_map": gap_map, "rho_date": rho_date, "rho_game": rho_game,
             "iso": iso, "lift": lift, "meta": meta, "bundles_by_date": bundles_by_date}
    return store


# ---------------------------------------------------------------------- plans
def stream_p(store, g, stream):
    if stream["kind"] == "param":
        return np.clip(g["fair"] + stream["e"], 0.005, 0.995)
    return np.clip(g["p_iso"], 0.005, 0.995)


def universe_mask(g, stream):
    if stream["universe"] == "NFL":
        return g["sport"] == "NFL"
    if stream["universe"] == "HC80":
        return (g["fair"] >= 0.80) & (g["fair"] <= 0.90)
    return np.ones(len(g["fair"]), dtype=bool)


def build_plan(store, stream, fee_mode):
    dates = store["dates"]
    D = len(dates)
    plan = {
        "pool_p": np.zeros((D, U)), "pool_cost": np.zeros((D, U)),
        "pool_ppf": np.zeros((D, U)), "pool_f": np.zeros((D, U)),
        "pool_mask": np.zeros((D, U)),
        "single_slot": np.full(D, -1), "roll_slot": np.full(D, -1),
        "kelly_slots": np.full((D, J_KELLY), -1),
        "stag_slots": np.full((D, K_STAG_MAX), -1), "stag_K": np.zeros(D, int),
        "stag_M": np.zeros(D), "stag_avail": np.zeros(D, bool), "stag_ch": np.ones(D),
        "cl_slots": np.full((D, 3), -1), "cl_K": np.zeros(D, int),
        "cl_M": np.zeros(D), "cl_pjoint": np.zeros(D), "cl_avail": np.zeros(D, bool),
    }
    roi_obs = {"singles": [], "roll": [], "cluster": [], "stag": []}  # (roi, date, gid)
    rho_g = store["rho_game"]
    for di, dt in enumerate(dates):
        g = store["by_date"][dt]
        p_all = stream_p(store, g, stream)
        cost_all = g["ask"] + fee(g["ask"], fee_mode)
        umask = universe_mask(g, stream)
        sub = np.where(umask)[0]
        if len(sub) == 0:
            continue
        p_s = p_all[sub]
        c_s = cost_all[sub]
        score = p_s / np.maximum(c_s, 1e-9) - 1.0
        order = np.argsort(-score, kind="stable")
        gid_s = g["gid"][sub]
        sport_s = g["sport"][sub]
        sub_pos_of_local = {int(loc): k for k, loc in enumerate(sub)}
        # --- ticket selections (in subset coords) ---
        single_k = int(order[0])
        roll_mask = (p_s >= 0.80) & (p_s <= 0.90)
        roll_k = int(order[np.argmax(np.where(roll_mask[order], score[order], -1e18))]) \
            if roll_mask.any() else -1
        f_s = (p_s - c_s) / np.clip(1.0 - c_s, 1e-9, None)
        kelly_ks = []
        seen = set()
        for k in order:
            if f_s[k] > 0 and gid_s[k] not in seen:
                kelly_ks.append(int(k)); seen.add(gid_s[k])
            if len(kelly_ks) >= J_KELLY:
                break
        kelly_ks.sort(key=lambda k: -f_s[k])
        # staggered: distinct-gid greedy prefixes
        dist = []
        seen = set()
        for k in order:
            if gid_s[k] not in seen:
                dist.append(int(k)); seen.add(gid_s[k])
            if len(dist) >= K_STAG_MAX:
                break
        stag_ks = []
        if len(dist) >= 2:
            best = None
            for K in range(2, len(dist) + 1):
                M = float(np.prod(1.0 / c_s[dist[:K]]))
                dlog = abs(math.log(max(M, 1e-9)) - math.log(25.0))
                if 10.0 <= M <= 50.0 and (best is None or dlog < best[0]):
                    best = (dlog, K, M)
            if best is None:
                K = 2
                M = float(np.prod(1.0 / c_s[dist[:K]]))
                best = (0.0, K, M)
            stag_ks = dist[:best[1]]
        # P3 cluster bundles (local coords -> subset coords)
        cl_ks = []
        cl_M = 0.0
        cl_pj = 0.0
        cl_gid = ""
        cand = []
        for b in store["bundles_by_date"].get(dt, []):
            if any(i not in sub_pos_of_local for i in b["idx"]):
                continue
            ks = [sub_pos_of_local[i] for i in b["idx"]]
            cs = c_s[ks]
            ps = p_s[ks]
            M = float(np.prod(1.0 / cs))
            pj = float(np.prod(ps))
            cand.append((pj * M - 1.0, M, ks, pj, b["gid"], len(ks)))
        if cand:
            inr = [c for c in cand if 2.0 <= c[1] <= 5.0]
            pool_c = inr if inr else cand
            pool_c.sort(key=lambda c: -c[0])
            _, cl_M, cl_ks, pj_prod, cl_gid, Kcl = pool_c[0]
            if stream["kind"] == "emp299":
                L = _lift_apply(store["lift"], Kcl, pj_prod)
                cl_pj = float(np.clip(pj_prod * L, 0.005, 0.995))
            else:
                cl_pj = copula_joint(p_s[cl_ks], rho_g)
        # --- pool union ---
        priority = []
        for k in [single_k, roll_k] + kelly_ks + stag_ks + list(cl_ks):
            if k is not None and k >= 0 and k not in priority:
                priority.append(int(k))
        sel = list(priority)
        for k in order:
            if len(sel) >= U:
                break
            if int(k) not in sel:
                sel.append(int(k))
        sel = sel[:U]
        slot_of = {k: s for s, k in enumerate(sel)}
        sel_arr = np.asarray(sel, dtype=int)
        plan["pool_p"][di, :len(sel)] = p_s[sel_arr]
        plan["pool_cost"][di, :len(sel)] = c_s[sel_arr]
        plan["pool_f"][di, :len(sel)] = f_s[sel_arr]
        plan["pool_mask"][di, :len(sel)] = 1.0
        plan["pool_ppf"][di, :len(sel)] = ndtri(np.clip(p_s[sel_arr], 0.005, 0.995))
        plan["single_slot"][di] = slot_of.get(single_k, -1)
        plan["roll_slot"][di] = slot_of.get(roll_k, -1) if roll_k >= 0 else -1
        for j, k in enumerate(kelly_ks):
            plan["kelly_slots"][di, j] = slot_of.get(k, -1)
        if stag_ks:
            plan["stag_avail"][di] = True
            plan["stag_K"][di] = len(stag_ks)
            plan["stag_M"][di] = float(np.prod(1.0 / c_s[stag_ks]))
            for j, k in enumerate(stag_ks):
                plan["stag_slots"][di, j] = slot_of.get(k, -1)
            fin = stag_ks[-1]
            gap = float(store["gap_map"].get(str(sport_s[fin]), store["gap_map"]["_global"]))
            q = float(np.clip((1.0 - p_s[fin]) + gap, 0.05, 0.95))
            plan["stag_ch"][di] = q + float(fee(np.array([q]), fee_mode)[0])
        if cl_ks:
            plan["cl_avail"][di] = True
            plan["cl_K"][di] = len(cl_ks)
            plan["cl_M"][di] = cl_M
            plan["cl_pjoint"][di] = cl_pj
            for j, k in enumerate(cl_ks):
                if j < 3:
                    plan["cl_slots"][di, j] = slot_of.get(k, -1)
        # ROI observations (stream-conditional expected net ROI per $1 stake)
        for k in kelly_ks:
            roi_obs["singles"].append((float(p_s[k] / c_s[k] - 1.0), dt, str(gid_s[k])))
        if roll_k >= 0:
            roi_obs["roll"].append((float(p_s[roll_k] / c_s[roll_k] - 1.0), dt, str(gid_s[roll_k])))
        if cl_ks:
            roi_obs["cluster"].append((float(cl_pj * cl_M - 1.0), dt, cl_gid))
        if stag_ks:
            pj_stag = float(np.prod(p_s[stag_ks]))
            roi_obs["stag"].append((float(pj_stag * plan["stag_M"][di] - 1.0), dt, str(gid_s[stag_ks[0]])))
    plan["rho_date"] = store["rho_date"]
    return plan, roi_obs


# ------------------------------------------------------------------ simulate
def kelly_update(Bcur, y_leg_list, Gmat, Fmat, cost_j_list, contr_min_list, cap_contr_list):
    """Fractional-Kelly singles with $1-integer minimum friction. Returns new B.

    Gmat (N,J) normalized fractional-Kelly weights (precomputed per day);
    invalid legs have Fmat=0/Gmat=0.
    """
    delta = np.zeros_like(Bcur)
    remaining = Bcur.copy()
    active0 = Bcur >= RUIN_LEVEL
    for j in range(J_KELLY):
        cost_j = cost_j_list[j][:, None]
        yj = y_leg_list[j][:, None]
        gj = Gmat[:, j][:, None]
        ok = active0 & (Fmat[:, j][:, None] > 0) & (remaining >= 1.0)
        desired = Bcur * gj
        contr = np.floor(desired / np.maximum(cost_j, 1e-9))
        contr = np.where(ok & (contr < 1.0), contr_min_list[j], contr)
        rem_contr = np.floor(remaining / np.maximum(cost_j, 1e-9))
        contr = np.where(ok, np.minimum(contr, np.minimum(cap_contr_list[j], rem_contr)), 0.0)
        contr = np.maximum(contr, 0.0)
        stake = contr * cost_j
        remaining = remaining - stake
        delta = delta + (np.where(yj, contr, 0.0) - stake)
    return Bcur + delta


def roll_update(B, pot, streak, n_reset, y_pay, cost_r, avail, apply_mask, cap_vec):
    """One rollover day. y_pay/cost_r/avail are (N,1). Returns (B,pot,streak)."""
    active = apply_mask & (B >= RUIN_LEVEL) & avail
    src = np.where(streak > 0, pot, B)
    target = np.where(streak > 0, np.minimum(src, cap_vec[None, :]),
                      np.minimum(1.0, cap_vec[None, :]))
    contr = np.floor(target / np.maximum(cost_r, 1e-9))
    contr = np.where(active & (contr < 1.0) & (src >= cost_r), 1.0, contr)
    contr = np.where(active, np.minimum(contr, np.floor(cap_vec[None, :] / np.maximum(cost_r, 1e-9))), 0.0)
    contr = np.maximum(contr, 0.0)
    stake = contr * cost_r
    is_roll = streak > 0
    leftover = np.where(is_roll, np.maximum(src - stake, 0.0), 0.0)
    b_mid = B + np.where(is_roll, leftover, -stake)
    win = active & y_pay
    payout = np.where(win, contr * 1.0, 0.0)
    newstreak = streak + 1
    cashout = win & (newstreak >= n_reset)
    lock = np.where(win & ~cashout, np.floor(0.25 * np.maximum(payout - 1.0, 0.0)), 0.0)
    b_cand = b_mid + np.where(cashout, payout, lock)
    pot_cand = np.where(win & ~cashout, payout - lock, 0.0)
    streak_cand = np.where(win & ~cashout, newstreak, 0)
    Bn = np.where(active, b_cand, B)
    potn = np.where(active, pot_cand, pot)
    streakn = np.where(active, streak_cand, streak)
    return Bn, potn, streakn


def gather_slot(mat2d, di, slots_d):
    """mat2d (D,U); di (N,); slots_d (N,) -> values (N,), valid (N,)"""
    valid = slots_d >= 0
    safe = np.where(valid, slots_d, 0)
    return mat2d[di, safe], valid


def simulate_batch(store, stream, fee_mode, plan, stream_idx, fee_idx):
    fold = store["fold"]
    fold_id = store["fold_id"]
    dates = store["dates"]
    D = len(dates)
    N = N_PATHS
    rng = np.random.default_rng(SEED + fold_id * 1000003 + stream_idx * 10007 + fee_idx * 101)
    date_idx = rng.integers(0, D, size=(DAYS_TO_SIM, N))
    rho = plan["rho_date"]
    sq = math.sqrt(max(rho, 0.0))
    sqc = math.sqrt(max(1.0 - rho, 1e-9))
    cap_vec = CFG_CAP
    B = {v: np.tile(CFG_B0, (N, 1)).astype(float) for v in VNAMES}
    Bmax = {v: B[v].copy() for v in VNAMES}
    ruin = {v: np.zeros((N, NCFG), dtype=bool) for v in VNAMES}
    pot = {}
    streak = {}
    for v in ROLL_RESET:
        pot[v] = np.zeros((N, NCFG)); streak[v] = np.zeros((N, NCFG), int)
    for v in SWITCHES:
        pot[v] = np.zeros((N, NCFG)); streak[v] = np.zeros((N, NCFG), int)
    snaps = []
    rows = np.arange(N)
    for t in range(DAYS_TO_SIM):
        di = date_idx[t]
        zd = rng.standard_normal(N)
        eps = rng.standard_normal((N, U))
        ppf_d = plan["pool_ppf"][di]
        mask_d = plan["pool_mask"][di] > 0.5
        z = sq * zd[:, None] + sqc * eps
        y = (z < ppf_d) & mask_d
        # gathered ticket variables
        s_cost, s_val = gather_slot(plan["pool_cost"], di, plan["single_slot"][di])
        s_y = np.where(s_val, y[rows, np.where(s_val, plan["single_slot"][di], 0)], False)
        r_cost, r_val = gather_slot(plan["pool_cost"], di, plan["roll_slot"][di])
        r_y = np.where(r_val, y[rows, np.where(r_val, plan["roll_slot"][di], 0)], False)
        kelly_cost, kelly_f, kelly_y = [], [], []
        for j in range(J_KELLY):
            sl = plan["kelly_slots"][di, j]
            cj, vj = gather_slot(plan["pool_cost"], di, sl)
            fj, _ = gather_slot(plan["pool_f"], di, sl)
            yj = np.where(vj, y[rows, np.where(vj, sl, 0)], False)
            kelly_cost.append(np.where(vj, cj, 1.0))
            kelly_f.append(np.where(vj, fj, 0.0))
            kelly_y.append(yj)
        # per-day Kelly precomputations (shared across REF/P5 calls)
        Fmat = np.stack(kelly_f, axis=1)
        def _normG(frac):
            G = np.maximum(Fmat, 0.0) * frac
            gs = G.sum(axis=1, keepdims=True)
            return np.where(gs > 1.0, G / np.where(gs > 0, gs, 1.0), G)
        G25 = _normG(0.25); G50 = _normG(0.50)
        contr_min_list = [np.maximum(np.floor(1.0 / np.maximum(c[:, None], 1e-9)), 1.0) for c in kelly_cost]
        cap_contr_list = [np.floor(cap_vec[None, :] / np.maximum(c[:, None], 1e-9)) for c in kelly_cost]
        newB = {}
        # ---- P1 flat $1 ----
        Bc = B["P1_flat1"]
        active = (Bc >= RUIN_LEVEL) & s_val[:, None]
        contr = np.floor(1.0 / np.maximum(s_cost[:, None], 1e-9))
        contr = np.maximum(contr, 1.0)
        contr = np.minimum(contr, np.floor(np.maximum(Bc, 0.0) / np.maximum(s_cost[:, None], 1e-9)))
        contr = np.where(active, np.maximum(contr, 0.0), 0.0)
        stake = contr * s_cost[:, None]
        newB["P1_flat1"] = Bc - stake + np.where(s_y[:, None], contr * 1.0, 0.0)
        # ---- P2 rollovers ----
        for v, nreset in ROLL_RESET.items():
            Bn, pn, sn = roll_update(B[v], pot[v], streak[v], nreset,
                                     r_y[:, None], r_cost[:, None], r_val[:, None],
                                     np.ones_like(B[v], dtype=bool), cap_vec)
            newB[v] = Bn; pot[v] = pn; streak[v] = sn
        # ---- P3 cluster ----
        Bc = B["P3_shootNO"]
        cl_av = plan["cl_avail"][di]
        cl_w = rng.random(N) < plan["cl_pjoint"][di]
        active = (Bc >= RUIN_LEVEL) & cl_av[:, None]
        stake1 = np.where(active, 1.0, 0.0)
        newB["P3_shootNO"] = Bc - stake1 + np.where(active & cl_w[:, None],
                                                    plan["cl_M"][di][:, None] * 1.0, 0.0)
        # ---- P4 staggered + hedge ----
        Bc = B["P4_stagHedge"]
        stag_av = plan["stag_avail"][di]
        Kd = plan["stag_K"][di]
        Md = plan["stag_M"][di]
        chd = plan["stag_ch"][di]
        y_stag = []
        p_stag = []
        for j in range(K_STAG_MAX):
            sl = plan["stag_slots"][di, j]
            pj, vj = gather_slot(plan["pool_p"], di, sl)
            yj = np.where(vj, y[rows, np.where(vj, sl, 0)], False)
            y_stag.append(yj); p_stag.append(pj)
        early_win = np.ones(N, dtype=bool)
        for j in range(K_STAG_MAX):
            early_win &= np.where(j < np.maximum(Kd - 1, 0), y_stag[j], True)
        # final leg = slot K-1 per path
        fin_idx = np.clip(Kd - 1, 0, K_STAG_MAX - 1)
        y_fin = y_stag[0].copy()
        p_fin = p_stag[0].copy()
        for j in range(K_STAG_MAX):
            m = fin_idx == j
            y_fin = np.where(m, y_stag[j], y_fin)
            p_fin = np.where(m, p_stag[j], p_fin)
        active4 = (Bc >= RUIN_LEVEL) & stag_av[:, None] & (Kd[:, None] >= 2)
        stake0 = np.where(active4, 1.0, 0.0)
        cash = Bc - stake0
        # SLQ-017 K-1 hedge sizing (FBQ-303 upd_C formula)
        Bsafe = np.where(Bc > 0, Bc, 1.0)
        s0 = stake0 / Bsafe
        x = s0 * Md[:, None]
        pf = p_fin[:, None]
        ch = chd[:, None]
        num = (1 - pf) * (1 - ch) * (1 - s0 + x) - pf * ch * (1 - s0)
        hfrac = np.clip(num / np.maximum(1 - ch, 1e-9), 0.0, np.maximum(0.0, 1 - s0))
        Hraw = hfrac * Bsafe
        hedge_ok = active4 & early_win[:, None] & (cash >= 5.0) & (Hraw >= ch)
        contr_h = np.floor(Hraw / np.maximum(ch, 1e-9))
        contr_h = np.minimum(contr_h, np.floor(cap_vec[None, :] / np.maximum(ch, 1e-9)))
        contr_h = np.minimum(contr_h, np.floor(np.maximum(cash, 0.0) / np.maximum(ch, 1e-9)))
        contr_h = np.where(hedge_ok, np.maximum(contr_h, 0.0), 0.0)
        Hstake = contr_h * ch
        # final-leg accounting:
        b4 = Bc - stake0 - Hstake
        win_fin_payout = np.where(y_fin[:, None], Md[:, None], 0.0)
        lose_early = active4 & ~early_win[:, None]
        win_early = active4 & early_win[:, None]
        b4 = np.where(win_early, b4 + win_fin_payout + np.where(y_fin[:, None], 0.0, np.where(hedge_ok, contr_h * 1.0, 0.0)), b4)
        b4 = np.where(lose_early, Bc - stake0, b4)
        b4 = np.where(active4, b4, Bc)
        newB["P4_stagHedge"] = b4
        # ---- REF Kelly ----
        for v, frac in [("REF_A025", 0.25), ("REF_A050", 0.50)]:
            newB[v] = kelly_update(B[v], kelly_y, (G25 if frac==0.25 else G50), Fmat, kelly_cost, contr_min_list, cap_contr_list)
        # ---- P5 hybrids ----
        for v, sw in SWITCHES.items():
            Bc = B[v].copy()
            eff = Bc + pot[v]
            mask2 = eff >= sw
            # cash out pot on switch entries, then Kelly there
            Bc2 = np.where(mask2, eff, Bc)
            pot[v] = np.where(mask2, 0.0, pot[v])
            streak[v] = np.where(mask2, 0, streak[v])
            k_new = kelly_update(Bc2, kelly_y, G50, Fmat, kelly_cost, contr_min_list, cap_contr_list)
            # roll4 update on phase-1 entries (apply mask = ~mask2, funds from Bc)
            rB, rp, rs = roll_update(Bc, pot[v], streak[v], 4,
                                     r_y[:, None], r_cost[:, None], r_val[:, None],
                                     ~mask2, cap_vec)
            newB[v] = np.where(mask2, k_new, rB)
            pot[v] = np.where(mask2, pot[v], rp)
            streak[v] = np.where(mask2, streak[v], rs)
        # ---- ruin / max bookkeeping ----
        for v in VNAMES:
            nb = newB[v]
            nb = np.where(np.isfinite(nb), nb, 0.0)
            effv = nb + (pot[v] if v in pot else 0.0)
            hit = effv < RUIN_LEVEL
            ruin[v] |= hit
            nb = np.where(hit, 0.0, nb)
            if v in pot:
                pot[v] = np.where(hit, 0.0, pot[v])
                streak[v] = np.where(hit, 0, streak[v])
            newB[v] = nb
            Bmax[v] = np.maximum(Bmax[v], np.where(hit, Bmax[v], nb + (pot[v] if v in pot else 0.0)))
            B[v] = nb
        if t == SNAP_DAY - 1:
            snaps.append(({v: B[v] + (pot[v] if v in pot else 0.0) for v in VNAMES},
                          {v: Bmax[v].copy() for v in VNAMES},
                          {v: ruin[v].copy() for v in VNAMES}))
    snaps.append(({v: B[v] + (pot[v] if v in pot else 0.0) for v in VNAMES},
                  {v: Bmax[v].copy() for v in VNAMES},
                  {v: ruin[v].copy() for v in VNAMES}))
    # records
    records = []
    boot_rng = np.random.default_rng(SEED + fold_id * 77777 + stream_idx * 131 + fee_idx)
    ref_idx = V_INDEX["REF_A050"]
    for Bt, Bm, Ru in snaps:
        horizon = SNAP_DAY if len(snaps) > 1 and Bt is snaps[0][0] else DAYS_TO_SIM
        # X per cfg: metrics [logw, ruin, esc100, hit10k, hit100k, hit1m]
        # bootstrap weights shared across configs (paired)
        w = boot_rng.multinomial(N, np.full(N, 1.0 / N), size=B_BOOT).astype(float) / N
        for ci in range(NCFG):
            b0 = float(CFG_B0[ci]); capv = float(CFG_CAP[ci])
            X = np.zeros((N, len(VNAMES) * 6))
            for vi, v in enumerate(VNAMES):
                W = Bt[v][:, ci]; Wm = Bm[v][:, ci]
                X[:, vi * 6 + 0] = np.log(np.maximum(W, 1e-6) / b0)
                X[:, vi * 6 + 1] = Ru[v][:, ci].astype(float)
                X[:, vi * 6 + 2] = (Wm >= TARGETS_ESC).astype(float)
                X[:, vi * 6 + 3] = (Wm >= TARGETS[0]).astype(float)
                X[:, vi * 6 + 4] = (Wm >= TARGETS[1]).astype(float)
                X[:, vi * 6 + 5] = (Wm >= TARGETS[2]).astype(float)
            boot_means = w @ X
            lo = np.percentile(boot_means, 2.5, axis=0)
            hi = np.percentile(boot_means, 97.5, axis=0)
            means = X.mean(axis=0)
            logw_ref = X[:, ref_idx * 6]
            for vi, v in enumerate(VNAMES):
                col = vi * 6
                logw = X[:, col]
                p_abs = p_greater_zero(logw)
                W = Bt[v][:, ci]
                rec = {
                    "fold": fold["name"], "stream": stream["id"], "fee_mode": fee_mode,
                    "arch": V_ARCH[v], "variant": v, "arch_label": V_LABEL[v],
                    "B0": b0, "cap": capv, "horizon": int(horizon), "n_paths": int(N),
                    "mean_log_growth": float(means[col]),
                    "mean_log_growth_ci95": [float(lo[col]), float(hi[col])],
                    "median_log_growth": float(np.median(logw)),
                    "p_ruin": float(means[col + 1]),
                    "p_ruin_ci95": [float(lo[col + 1]), float(hi[col + 1])],
                    "p_escape_100": float(means[col + 2]),
                    "p_escape_100_ci95": [float(lo[col + 2]), float(hi[col + 2])],
                    "p_hit_10k": float(means[col + 3]),
                    "p_hit_10k_ci95": [float(lo[col + 3]), float(hi[col + 3])],
                    "p_hit_100k": float(means[col + 4]),
                    "p_hit_100k_ci95": [float(lo[col + 4]), float(hi[col + 4])],
                    "p_hit_1m": float(means[col + 5]),
                    "p_hit_1m_ci95": [float(lo[col + 5]), float(hi[col + 5])],
                    "terminal_p5": float(np.percentile(W, 5)),
                    "terminal_p50": float(np.percentile(W, 50)),
                    "terminal_p95": float(np.percentile(W, 95)),
                    "p_abs": float(p_abs), "p_dom_REF050": None,
                    "mean_diff_vs_REF050": None, "diff_vs_REF050_ci95": None,
                }
                if v != "REF_A050":
                    diff = logw - logw_ref
                    rec["p_dom_REF050"] = float(p_greater_zero(diff))
                    rec["mean_diff_vs_REF050"] = float(diff.mean())
                    bd = boot_means[:, col] - boot_means[:, ref_idx * 6]
                    rec["diff_vs_REF050_ci95"] = [float(np.percentile(bd, 2.5)),
                                                  float(np.percentile(bd, 97.5))]
                records.append(rec)
    return records


def forward_f3_check(d_all):
    if not FWD.exists():
        return {"status": "missing"}
    cols = ["sport", "season", "date", "gid", "ask", "fair", "hit", "alt_dist"]
    fw = pd.read_parquet(FWD, columns=cols)
    fw = fw[~fw.date.str[5:10].isin(BAD_MMDD)].copy()
    fw = fw[fw.ask.between(0.05, 0.95) & fw.fair.between(0.05, 0.95) & fw.hit.isin([0, 1])]
    dec = fw[fw.season == "2026-27-Dec"].copy()
    if len(dec) == 0:
        return {"status": "no_dec_2026_rows", "n_rows_total": int(len(fw))}
    tr = d_all[d_all.season.isin(["2023-24", "2024-25"])]
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.01, y_max=0.99)
    iso.fit(tr.fair.values, tr.hit.values.astype(float))
    dec["p_hat"] = np.clip(iso.predict(dec.fair.values), 0.01, 0.99)
    dec["cost_taker"] = dec.ask + fee(dec.ask.values, "taker")
    dec["cost_maker"] = dec.ask + fee(dec.ask.values, "maker")
    nhl80 = dec[(dec.sport == "NHL") & (dec.fair >= 0.80)]
    return {
        "status": "ok", "season": "2026-27-Dec", "n_rows": int(len(dec)),
        "n_dates": int(dec.date.nunique()), "date_range": [dec.date.min(), dec.date.max()],
        "n_gids": int(dec.gid.nunique()),
        "mean_fair": float(dec.fair.mean()), "mean_ask": float(dec.ask.mean()),
        "mean_p_hat_zero_refit": float(dec.p_hat.mean()), "hit_rate": float(dec.hit.mean()),
        "brier_p_hat": float(np.mean((dec.p_hat - dec.hit) ** 2)),
        "brier_fair": float(np.mean((dec.fair - dec.hit) ** 2)),
        "mean_net_roi_taker_at_e0_fair": float((dec.fair / dec.cost_taker - 1).mean()),
        "mean_net_roi_maker_at_e0_fair": float((dec.fair / dec.cost_maker - 1).mean()),
        "mean_break_even_prob_edge_taker_fair": float((dec.cost_taker - dec.fair).mean()),
        "nhl80c_forward": {"n": int(len(nhl80)),
                           "hit_rate": float(nhl80.hit.mean()) if len(nhl80) else None,
                           "mean_fair": float(nhl80.fair.mean()) if len(nhl80) else None},
        "note": "Zero-refit F2 (2023-24+2024-25) isotonic on Dec-2026 real-ask forward legs; descriptive sanity only.",
    }


def main():
    log(f"start smoke={SMOKE} N={N_PATHS} days={DAYS_TO_SIM} Bboot={B_BOOT}")
    d = load_legs()
    log(f"legs loaded {len(d)} rows")
    stores = {}
    for fi, fold in enumerate(FOLDS):
        stores[fold["name"]] = fit_fold(d, fold, fi + 1)
        m = stores[fold["name"]]["meta"]
        log(f"{fold['name']} dates={m['n_test_dates']} overlap={m['gid_overlap_n']} "
            f"rho_date={m['same_date_cross_game_rho']:.4f} rho_game={m['same_game_shooting_rho']:.4f}")
    all_records = []
    roi_stats = {}
    for fi, fold in enumerate(FOLDS):
        store = stores[fold["name"]]
        for si, stream in enumerate(STREAMS):
            for ei, fee_mode in enumerate(FEE_MODES):
                plan, roi_obs = build_plan(store, stream, fee_mode)
                rng_roi = np.random.default_rng(SEED + fi * 99991 + si * 1009 + ei * 17)
                for grp, obs in roi_obs.items():
                    if obs:
                        roi_v = [o[0] for o in obs]; d_v = [o[1] for o in obs]; g_v = [o[2] for o in obs]
                    else:
                        roi_v, d_v, g_v = [], [], []
                    key = f"{fold['name']}|{stream['id']}|{fee_mode}|{grp}"
                    roi_stats[key] = {
                        "date_clustered": clustered_roi(roi_v, d_v, rng_roi, B_BOOT_ROI),
                        "gid_clustered": clustered_roi(roi_v, g_v, rng_roi, B_BOOT_ROI),
                    }
                recs = simulate_batch(store, stream, fee_mode, plan, si, ei)
                all_records.extend(recs)
                log(f"{fold['name']} stream={stream['id']} fee={fee_mode} cells+={len(recs)}")
    log(f"simulation done: {len(all_records)} cells")
    # multiplicity (full families)
    for r in all_records:
        r.update({"q_abs": None, "holm_abs": None, "q_dom_REF050": None, "holm_dom_REF050": None})
    p_abs_all = np.array([r["p_abs"] for r in all_records], float)
    q_abs = bh_adjust(p_abs_all); h_abs = holm_adjust(p_abs_all)
    for r, q, h in zip(all_records, q_abs, h_abs):
        r["q_abs"] = float(q); r["holm_abs"] = float(h)
    dom_idx = [i for i, r in enumerate(all_records) if r["p_dom_REF050"] is not None]
    if dom_idx:
        p_dom = np.array([all_records[i]["p_dom_REF050"] for i in dom_idx], float)
        q_dom = bh_adjust(p_dom); h_dom = holm_adjust(p_dom)
        for i, q, h in zip(dom_idx, q_dom, h_dom):
            all_records[i]["q_dom_REF050"] = float(q); all_records[i]["holm_dom_REF050"] = float(h)
    # gates
    def roi_pass(fold_name, stream_id, fee_mode, variant):
        grp = GROUP_OF[variant]
        st = roi_stats.get(f"{fold_name}|{stream_id}|{fee_mode}|{grp}")
        if st is None:
            return False
        return (st["date_clustered"]["ci95"][0] is not None and st["date_clustered"]["ci95"][0] > 0
                and st["gid_clustered"]["ci95"][0] is not None and st["gid_clustered"]["ci95"][0] > 0)
    by_key = {}
    for r in all_records:
        key = (r["stream"], r["fee_mode"], r["variant"], r["B0"], r["cap"], r["horizon"])
        by_key.setdefault(key, {})[r["fold"]] = r
    edge_cells, edge_strict_cells, fix_cells = [], [], []
    for key, folds in by_key.items():
        if set(folds) != {"F1", "F2"}:
            continue
        r1, r2 = folds["F1"], folds["F2"]
        ok_abs = all(r["mean_log_growth"] > 0 and r["mean_log_growth_ci95"][0] > 0
                     and r["q_abs"] is not None and r["q_abs"] <= 0.05 for r in (r1, r2))
        if ok_abs:
            edge_cells.append({"key": list(key), "F1_growth": r1["mean_log_growth"],
                               "F2_growth": r2["mean_log_growth"]})
            if all(roi_pass(fn, key[0], key[1], key[2]) for fn in ("F1", "F2")):
                edge_strict_cells.append({"key": list(key)})
        if r1["variant"] != "REF_A050":
            ok_dom = all(r["mean_log_growth"] > 0 and r["mean_log_growth_ci95"][0] > 0
                         and r["q_dom_REF050"] is not None and r["q_dom_REF050"] <= 0.05
                         and r["mean_diff_vs_REF050"] is not None and r["mean_diff_vs_REF050"] > 0
                         and r["diff_vs_REF050_ci95"] is not None and r["diff_vs_REF050_ci95"][0] > 0
                         for r in (r1, r2))
            if ok_dom:
                fix_cells.append({"key": list(key), "F1_diff": r1["mean_diff_vs_REF050"],
                                  "F2_diff": r2["mean_diff_vs_REF050"]})
    verdict = "EDGE" if edge_cells else "NO EDGE"
    # crossover bankroll B_crit tables (taker, cap250, horizon=max)
    def crit_for(variant, mode):
        out = {}
        for stream in STREAMS:
            sid = stream["id"]
            chosen = None
            for b0 in B0S:
                rs = []
                for fn in ("F1", "F2"):
                    m_ = [r for r in all_records if r["fold"] == fn and r["stream"] == sid
                          and r["fee_mode"] == "taker" and r["variant"] == variant
                          and r["B0"] == b0 and r["cap"] == 250.0 and r["horizon"] == HORIZONS[-1]]
                    rs.append(m_[0] if m_ else None)
                if any(r is None for r in rs):
                    continue
                if mode == "growth_sig":
                    ok = all(r["mean_log_growth"] > 0 and r["mean_log_growth_ci95"][0] > 0
                             and r["q_abs"] is not None and r["q_abs"] <= 0.05 for r in rs)
                elif mode == "growth_point":
                    ok = all(r["mean_log_growth"] > 0 for r in rs)
                else:  # escape>=0.5
                    ok = all(r["p_escape_100"] >= 0.5 for r in rs)
                if ok:
                    chosen = float(b0)
                    break
            out[sid] = chosen
        return out
    bcrit = {
        "REF_A050_growth_sig_taker_cap250_maxhorizon": crit_for("REF_A050", "growth_sig"),
        "REF_A050_growth_point_taker_cap250_maxhorizon": crit_for("REF_A050", "growth_point"),
        "REF_A050_escape50_taker_cap250_maxhorizon": crit_for("REF_A050", "escape50"),
        "REF_A025_growth_point_taker_cap250_maxhorizon": crit_for("REF_A025", "growth_point"),
    }
    # per-variant first positive-growth B0 (taker cap250 maxhorizon, both folds point)
    first_pos_b0 = {}
    for v in VNAMES:
        first_pos_b0[v] = crit_for(v, "growth_point")
    f3 = forward_f3_check(d)
    payload = {
        "study": STUDY,
        "title": "FBQ-317 Exact Crossover Bankroll & Two-Phase Small-Bankroll Escape Architecture ($10->$100->$1M)",
        "verdict": verdict,
        "gates": {
            "EDGE": bool(edge_cells), "EDGE_cells_n": len(edge_cells),
            "EDGE_STRICT_CLUSTERED": bool(edge_strict_cells), "EDGE_STRICT_cells_n": len(edge_strict_cells),
            "DEPLOYABLE_FIX": bool(fix_cells), "DEPLOYABLE_FIX_cells_n": len(fix_cells),
            "EDGE_rule": "same (stream,fee,variant,B0,cap,horizon) both folds: mean log growth>0, path-bootstrap 95% CI>0, BH q_abs<=0.05 (full family)",
            "EDGE_STRICT_rule": "EDGE plus stream-conditional ticket ROI date-clustered and gid-clustered 95% CI>0 in both folds (variant ticket group)",
            "DEPLOYABLE_FIX_rule": "non-incumbent variant: growth>0 + CI>0 and paired diff vs REF_A050>0 with diff-CI>0 and BH q_dom<=0.05, both folds",
        },
        "protocol": {
            "seed": SEED, "n_paths": N_PATHS, "smoke": SMOKE,
            "horizons_days": HORIZONS, "days_simulated": DAYS_TO_SIM,
            "paired_date_resampled_paths": "date_idx (days x paths) integers over test-fold dates, shared across B0/cap/variant within batch; leg outcomes via Gaussian copula (train rho_date) on pooled slots",
            "streams": STREAMS,
            "edge_definition_param": "p_true=clip(fair+e,0.005,0.995), e in probability points; empirical streams p_true=train-isotonic(fair) (fit on train seasons only), EMP299 cluster joint = banded train lift L(prod p) x prod(p) clipped",
            "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100", "maker": "ceil(0.0175*p*(1-p)*100)/100"},
            "caps": CAPS, "B0_sweep": B0S, "min_bet": "$1 integer-contract floor: Kelly stake floored to integer contracts, forced $1 minimum (floor(1/cost) contracts >=1) when f>0 and remaining>=$1; P1-P4 stakes $1 units",
            "variants": [{"variant": v, "arch": a, "label": l} for v, a, l in VARIANTS],
            "folds": FOLDS, "nov_28_29_excluded": True,
            "zero_gid_overlap": all(stores[f]["meta"]["zero_gid_overlap"] for f in stores),
            "bootstrap_paths": f"B={B_BOOT} path-level paired percentile bootstrap",
            "bootstrap_roi_clustered": f"B={B_BOOT_ROI} date- and gid-clustered resampling of stream-conditional expected ticket ROI",
            "multiplicity": "BH+Holm across FULL abs family (all cells) and FULL dominance-vs-REF_A050 family; never subset-local",
            "phase2": "0.50x fractional Kelly singles (REF_A050 incumbent; REF_A025 sensitivity), <=4 legs/day distinct gid, f=(p-cost)/(1-cost), normalized to <=100% bankroll, per-leg cap",
            "p5_phase1": "P2_roll4 (reset N=4, 25% profit-lock) below B_switch; pot cashed out on switch day",
            "p4_hedge": "SLQ-017 K-1 hedge (FBQ-303 upd_C sizing) on final leg if early legs all win and pre-hedge cash>=<redacted>; hedge contracts integer-floored, capped",
            "ruin_level": RUIN_LEVEL, "escape_target": TARGETS_ESC, "targets": TARGETS,
            "log_growth_def": "log(max(B_terminal,1e-6)/B0); ruined paths B=0",
            "bcrit_definition": "smallest swept B0 (taker,cap250,max horizon) meeting stated criterion in BOTH folds; null => not reached within {$10..$100} sweep",
        },
        "fold_meta": {k: v["meta"] for k, v in stores.items()},
        "f3_dec2026_zero_refit_sanity": f3,
        "stream_roi_clustered": roi_stats,
        "bcrit": bcrit,
        "first_positive_growth_B0_by_variant_stream": first_pos_b0,
        "multiplicity_summary": {
            "abs_family_n": int(len(p_abs_all)),
            "abs_BH_le_005": int(np.sum(q_abs <= 0.05)) if len(q_abs) else 0,
            "abs_Holm_le_005": int(np.sum(h_abs <= 0.05)) if len(h_abs) else 0,
            "dom_family_n": int(len(dom_idx)),
            "dom_BH_le_005": int(np.sum([all_records[i]["q_dom_REF050"] <= 0.05 for i in dom_idx])) if dom_idx else 0,
            "dom_Holm_le_005": int(np.sum([all_records[i]["holm_dom_REF050"] <= 0.05 for i in dom_idx])) if dom_idx else 0,
        },
        "edge_cells_sample": edge_cells[:20], "edge_strict_cells_sample": edge_strict_cells[:20],
        "deployable_fix_cells_sample": fix_cells[:20],
        "records": all_records,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=1, default=float))
    log(f"wrote JSON {OUT_JSON.stat().st_size/1e6:.2f} MB verdict={verdict} "
        f"EDGE={len(edge_cells)} STRICT={len(edge_strict_cells)} FIX={len(fix_cells)}")
    write_report(payload)
    if not SMOKE:
        append_master(payload)
    log("DONE")


def _fmt(v, nd=4):
    return "NA" if v is None else f"{v:+.{nd}f}"


def _find(p, fold, stream, variant, b0, cap=250.0, fee="taker", horizon=None):
    horizon = HORIZONS[-1] if horizon is None else horizon
    for r in p["records"]:
        if (r["fold"] == fold and r["stream"] == stream and r["variant"] == variant
                and r["B0"] == b0 and r["cap"] == cap and r["fee_mode"] == fee
                and r["horizon"] == horizon):
            return r
    return None


def write_report(p):
    L = [f"# {STUDY} — Exact Crossover Bankroll & Two-Phase Escape Architecture ($10->$100->$1M) under $1 Integer Stakes", "",
         f"**Verdict: {p['verdict']}** — EDGE={p['gates']['EDGE']} ({p['gates']['EDGE_cells_n']} cells), "
         f"strict clustered EDGE={p['gates']['EDGE_STRICT_CLUSTERED']} ({p['gates']['EDGE_STRICT_cells_n']} cells), "
         f"DEPLOYABLE_FIX={p['gates']['DEPLOYABLE_FIX']} ({p['gates']['DEPLOYABLE_FIX_cells_n']} cells).", "",
         "## Design summary",
         f"- Bankrolls B0 {p['protocol']['B0_sweep']}, caps {p['protocol']['caps']}, fees taker+maker, N={p['protocol']['n_paths']} paired date-resampled paths, horizons {p['protocol']['horizons_days']}d.",
         f"- Streams: parametric e in {{0,1,2,3,5}}pp on market fair + EMP296_NFL / EMP299_SHOOT (banded train lift) / EMPHC80 (fair 0.80-0.90; NHL-only >=0.80 legs near-absent in test folds, see fold_meta).",
         f"- Policies: P1 flat $1 singles; P2 rollover N=3/4/5 (+25% profit-lock); P3 shooting-NO $1 clusters; P4 $1 10-50x staggered + SLQ-017 hedge (cash>=5); P5 P2_roll4->0.50x Kelly at <redacted>/<redacted>/$75/$100; REF_A025/A050 pure Phase-2 Kelly. $1-integer minimum friction in Kelly (forced $1 when f>0).",
         f"- Folds F1 (2023-24->2024-25) / F2 (2023-24+2024-25->2025-26), Nov 28-29 excluded, zero gid overlap={p['protocol']['zero_gid_overlap']}; paths resample test dates (paired), leg outcomes Gaussian-copula with train rho_date (F1={p['fold_meta']['F1']['same_date_cross_game_rho']:.4f}, F2={p['fold_meta']['F2']['same_date_cross_game_rho']:.4f}); P3 joint via train rho_game/EMP299 lift.",
         "", "## Fold summary",
         "| Fold | Test dates | Test legs | Distinct gids | rho_date | rho_game | NHL fair>=0.80 legs | Brier iso | Brier fair |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for fn in ("F1", "F2"):
        m = p["fold_meta"][fn]
        L.append(f"| {fn} | {m['n_test_dates']} | {m['n_test_legs']} | {m['n_test_distinct_gids']} | "
                 f"{m['same_date_cross_game_rho']:.4f} | {m['same_game_shooting_rho']:.4f} | "
                 f"{m['nhl80c_test_coverage']['n_legs_fair_ge_0.80']} | {m['test_brier_isotonic']:.5f} | {m['test_brier_fair']:.5f} |")
    L += ["", "## Exact crossover bankroll B_crit (taker, cap $250, max horizon)", "",
          "Smallest swept B0 meeting criterion in BOTH folds (null = not reached within $10..$100).",
          "| Stream | REF_A050 growth>0+CI+BH | REF_A050 growth>0 (point) | REF_A050 P(escape$100)>=0.5 | REF_A025 growth>0 (point) |",
          "|---|---|---|---|---|"]
    bc = p["bcrit"]
    for sid in [s["id"] for s in p["protocol"]["streams"]]:
        L.append(f"| {sid} | {bc['REF_A050_growth_sig_taker_cap250_maxhorizon'][sid]} | "
                 f"{bc['REF_A050_growth_point_taker_cap250_maxhorizon'][sid]} | "
                 f"{bc['REF_A050_escape50_taker_cap250_maxhorizon'][sid]} | "
                 f"{bc['REF_A025_growth_point_taker_cap250_maxhorizon'][sid]} |")
    L += ["", "## Headline cells (taker, cap $250, max horizon): B0=$10 vs $100", "",
          "| Fold | Stream | Variant | B0 | Mean logW (95% CI) | P(ruin) | P(esc$100) | P($10k) | P($100k) | P($1M) | q_abs | q_dom vs REF050 |",
          "|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|"]
    for fold in ("F1", "F2"):
        for sid in ("e0.02", "e0.05", "EMP299_SHOOT"):
            for v in ("P1_flat1", "P2_roll4", "P3_shootNO", "P4_stagHedge", "P5_sw50", "REF_A050"):
                for b0 in (10.0, 100.0):
                    r = _find(p, fold, sid, v, b0)
                    if r is None:
                        continue
                    L.append(f"| {fold} | {sid} | {v} | ${int(b0)} | {_fmt(r['mean_log_growth'])} "
                             f"[{_fmt(r['mean_log_growth_ci95'][0])},{_fmt(r['mean_log_growth_ci95'][1])}] | "
                             f"{r['p_ruin']:.3f} | {r['p_escape_100']:.3f} | {r['p_hit_10k']:.4f} | "
                             f"{r['p_hit_100k']:.4f} | {r['p_hit_1m']:.4f} | {r['q_abs']:.3g} | "
                             f"{'NA' if r['q_dom_REF050'] is None else format(r['q_dom_REF050'], '.3g')} |")
    L += ["", "## B0 sweep for REF_A050 (taker, cap $250, max horizon, F1/F2 mean log growth)", "",
          "| Stream | " + " | ".join(f"B0=${int(b)}" for b in B0S) + " |",
          "|---|" + "---|" * len(B0S)]
    for sid in [s["id"] for s in p["protocol"]["streams"]]:
        cells = []
        for b0 in B0S:
            vals = []
            for fn in ("F1", "F2"):
                r = _find(p, fn, sid, "REF_A050", b0)
                vals.append("NA" if r is None else f"{r['mean_log_growth']:+.2f}")
            cells.append("/".join(vals))
        L.append(f"| {sid} | " + " | ".join(cells) + " |")
    ms = p["multiplicity_summary"]
    L += ["", "## Multiplicity & gates",
          f"- Absolute family: {ms['abs_family_n']} tests; BH<=0.05 {ms['abs_BH_le_005']}; Holm<=0.05 {ms['abs_Holm_le_005']}.",
          f"- Dominance vs REF_A050 family: {ms['dom_family_n']} tests; BH<=0.05 {ms['dom_BH_le_005']}; Holm<=0.05 {ms['dom_Holm_le_005']}.",
          f"- EDGE cells {p['gates']['EDGE_cells_n']}; strict clustered {p['gates']['EDGE_STRICT_cells_n']}; DEPLOYABLE FIX {p['gates']['DEPLOYABLE_FIX_cells_n']}; verdict **{p['verdict']}**.",
          "", "## F3 Dec-2026 zero-refit real-ask sanity check",
          "```json", json.dumps(p["f3_dec2026_zero_refit_sanity"], indent=2), "```",
          "", "## Interpretation",
          "- Parametric streams are scenarios (p_true shifted by e); empirical streams use train-only isotonic recalibration (walk-forward), so their edge is whatever survives on test-fold prices — near-zero marginal edge is the expected honest result on proxy consensus prices, while EMP299_P3 carries the banded train-only shooting lift.",
          "- B_crit is read off the REF_A050 sweep (growth-significant definition primary; point/escape definitions alongside). Phase-1 policies are forced-action $1 escape attempts; Phase-2 Kelly is EV-gated but subject to the $1-integer minimum friction.",
          "- Date-resampled paths repeat the test-fold calendar distribution; 730d paths are horizon stress paths, not new seasons. Leg outcomes use a Gaussian copula with train rho_date; P3 joint outcomes use train rho_game (parametric) or banded lift (EMP299).",
          "", "## Limitations",
          "- Daily pools are capped (U=16 slots; <=4 Kelly legs/day) preserving price/opportunity distribution, not every daily leg. P3 bundles restricted to NBA same-player NO pts+tpm[+reb/ast] at main lines only (alt_dist=0, train/test consistent; alt-line NO legs would be near-certain and non-comparable to the train lift bundles). P4 hedge uses pre-trade p of final leg (staggered-tip approximation).",
          "- EMPHC80 pools all sports with fair in [0.80,0.90] because NHL-only fair>=0.80 test legs are near-absent (see fold_meta); NHL-80c is reported as coverage + F3 forward hit check, not as a standalone F1/F2 stream.",
          "- Ticket ROI clustered CIs are stream-conditional expected ROI (p_true/cost-1) over selected tradable tickets, clustered by date and gid; they gate the strict EDGE variant only.",
          "- No SQLite opened; only derived parquet inputs read. No bets/APIs/secrets/git push.",
          f"- Artifacts: `fbq317_exact_crossover_bankroll_two_phase_10_to_1m_escape_plan.py/.json/.md`."]
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"wrote MD {OUT_MD.stat().st_size/1e6:.2f} MB")


def append_master(p):
    g = p["gates"]; ms = p["multiplicity_summary"]; m = p["fold_meta"]
    bc = p["bcrit"]["REF_A050_growth_point_taker_cap250_maxhorizon"]
    lines = [
        f"## FBQ-317 verified summary (2026-12-23)",
        f"1. **Verdict:** **{p['verdict']}**; B0 sweep {p['protocol']['B0_sweep']} x caps {p['protocol']['caps']} x taker/maker x 5 parametric + 3 empirical streams, N={p['protocol']['n_paths']} paired date-resampled paths, horizons {p['protocol']['horizons_days']}d, $1-integer Kelly friction.",
        f"2. **Folds/inputs:** F1 test 2024-25 ({m['F1']['n_test_dates']} dates), F2 test 2025-26 ({m['F2']['n_test_dates']} dates), zero gid overlap={p['protocol']['zero_gid_overlap']}, Nov28-29 excluded, train-isotonic walk-forward only; rho_date F1={m['F1']['same_date_cross_game_rho']:.4f}/F2={m['F2']['same_date_cross_game_rho']:.4f}.",
        f"3. **B_crit (REF_A050 point-growth, taker cap250):** e0.02=${bc.get('e0.02')}, e0.03=${bc.get('e0.03')}, e0.05=${bc.get('e0.05')}, EMP299=${bc.get('EMP299_SHOOT')} (larger B0 = later crossover; null=not in $10..$100 sweep); policies P1/P2(N3-5)/P3/P4/P5(sw30/50/75/100) vs REF_A025/A050.",
        f"4. **Multiplicity/gates:** abs family {ms['abs_family_n']} (BH<=.05 {ms['abs_BH_le_005']}); dom vs REF050 {ms['dom_family_n']} (BH<=.05 {ms['dom_BH_le_005']}); EDGE cells {g['EDGE_cells_n']}, strict clustered {g['EDGE_STRICT_cells_n']}, DEPLOYABLE FIX {g['DEPLOYABLE_FIX_cells_n']}; date+gid clustered ROI B={p['protocol']['bootstrap_roi_clustered']}.",
        f"5. **Artifacts:** `fbq317_exact_crossover_bankroll_two_phase_10_to_1m_escape_plan.py/.json/.md`; read-only parquet only, no bets/APIs/secrets, no git commit/push.",
    ]
    with MASTER.open("a") as f:
        f.write("\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
