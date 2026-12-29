#!/usr/bin/env python3
"""FBQ-064: Anytime-valid e-value / mixture-SPRT promotion with a hierarchical pooled prior
across filter families: power at +2pp vs O'Brien-Fleming at fixed false-promotion rate.

All outputs under research/freebuff_runs/. Historical asks are PROXY/book prices and can never
earn EDGE. Dec 1-16 2026 kalshi_ask is a zero-refit forward sanity check only.
"""
import json, math, os, subprocess, sys, time
import numpy as np
import pandas as pd
from scipy import stats

BASE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(BASE, "fbq064_work")
VAR_DIR = os.path.join(WORK, "variant_preds")
os.makedirs(VAR_DIR, exist_ok=True)

SEED = 20261217
EXCLUDE_DATES = {"2026-11-28", "2026-11-29"}
PRICE_EDGES = [0.0, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.80, 0.90, 1.0001]
K_LIST = [10, 50, 200]
OBF = [4.34, 2.96, 2.36, 2.02]
Z975 = float(stats.norm.ppf(0.975))
BOOT_B = 1000
SIM_DELTAS = [0.0, 0.02, 0.04]
DELTA_GRID = np.array([0.0, 0.005, 0.01, 0.015, 0.02, 0.03, 0.04, 0.06, 0.08])
EBH_ALPHA = 0.10          # labelled FDR control level
EB_FWR_ALPHA = 0.05       # union-bound family-wise level for reporting
MIN_LEGS = 100
MIN_LEGS_FWD = 40
MIN_DATES = 10
SIM_REPS_BY_K = {10: 160, 50: 100, 200: 60}
SIM_CHUNK = 8

FWD_MARKET_MAP = {
    ("NBA", "points"): "pts", ("NBA", "rebounds"): "reb", ("NBA", "assists"): "ast",
    ("NBA", "threes"): "tpm", ("NHL", "points"): "player_points",
    ("NCAAB", "total"): "total", ("NCAAB", "spread"): "spread",
    ("NCAAB", "moneyline"): "moneyline",
}
FWD_OK = {("NBA", "pts"), ("NBA", "reb"), ("NBA", "ast"), ("NBA", "tpm"),
          ("NHL", "player_points"), ("NCAAB", "total"), ("NCAAB", "spread"),
          ("NCAAB", "moneyline")}


def log(*a):
    print("[fbq064 %s]" % time.strftime("%H:%M:%S"), *a, flush=True)


def r6(x):
    if x is None:
        return None
    try:
        xf = float(x)
    except Exception:
        return None
    return None if not math.isfinite(xf) else round(xf, 6)


def clean_json(o):
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    return o


def sanitize_paths(o):
    if isinstance(o, dict):
        return {k: sanitize_paths(v) for k, v in o.items()}
    if isinstance(o, list):
        return [sanitize_paths(v) for v in o]
    if isinstance(o, str):
        return o.replace(BASE + "/", "").replace("/workspace/master-betting/", "")
    return o


def fee_one_contract(a):
    a = np.asarray(a, float)
    return np.ceil(np.round(7.0 * a * (1.0 - a), 6) - 1e-9) / 100.0


def bh_holm(pvals):
    p = [float(x) if x is not None and math.isfinite(float(x)) else 1.0 for x in pvals]
    m = len(p)
    if m == 0:
        return [], []
    order = sorted(range(m), key=lambda i: p[i])
    q = [1.0] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = min(1.0, prev)
    holm = [1.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * p[i])
        holm[i] = min(1.0, running)
    return q, holm


def cr1_stats(m, e, profit, cap):
    m = np.asarray(m, float); e = np.asarray(e, float)
    profit = np.asarray(profit, float); cap = np.asarray(cap, float)
    S = len(m)
    out = dict(S=int(S), N=float(m.sum()), edge=None, se=None, t=None, p2=None, p1=None,
               ci_low=None, ci_high=None, roi=None, roi_se=None, roi_ci_low=None,
               roi_ci_high=None)
    if S < 2 or m.sum() <= 0:
        return out
    N = float(m.sum())
    ebar = float(e.sum() / N)
    scores = e - ebar * m
    wgt = np.minimum(1.0 / np.maximum(1.0 - m / N, 0.05), 10.0)
    ss = float((scores ** 2 * wgt).sum())
    var = (S / (S - 1.0)) * ss / (N ** 2)
    se = math.sqrt(max(var, 0.0))
    tc = float(stats.t.ppf(0.975, S - 1))
    t = ebar / se if se > 0 else float("nan")
    p2 = 2.0 * (1.0 - float(stats.t.cdf(abs(t), S - 1))) if math.isfinite(t) else float("nan")
    p1 = 1.0 - float(stats.t.cdf(t, S - 1)) if math.isfinite(t) else float("nan")
    out.update(edge=ebar, se=se, t=t, p2=p2, p1=p1, ci_low=ebar - tc * se, ci_high=ebar + tc * se)
    csum = float(cap.sum())
    if csum > 0:
        roi = float(profit.sum() / csum)
        infl = profit - roi * cap
        wgt_r = np.minimum(1.0 / np.maximum(1.0 - cap / csum, 0.05), 10.0)
        var_r = (S / (S - 1.0)) * float((infl ** 2 * wgt_r).sum()) / (csum ** 2)
        se_r = math.sqrt(max(var_r, 0.0))
        out.update(roi=roi, roi_se=se_r, roi_ci_low=roi - tc * se_r, roi_ci_high=roi + tc * se_r)
    return out


def cond_power(stat, s_obs, s_min, delta=0.02, boundary=2.02):
    if s_min is None or not math.isfinite(s_min) or s_min <= 0:
        return 0.0
    ebar, se = stat.get("edge"), stat.get("se")
    if ebar is None or se is None or not math.isfinite(ebar) or not math.isfinite(se) or se <= 0:
        return 0.0
    vps = (se ** 2) * s_obs
    if vps <= 0:
        return 1.0 if ebar > 0 else 0.0
    se_f = math.sqrt(vps / s_min)
    exp_f = (s_obs * ebar + max(s_min - s_obs, 0) * delta) / s_min
    z = exp_f / se_f if se_f > 0 else 0.0
    cp = (1.0 - float(stats.norm.cdf(boundary - z))) + float(stats.norm.cdf(-boundary - z))
    return float(min(1.0, max(0.0, cp)))


def load_data():
    log("loading panels ...")
    cols = ["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit",
            "price_source", "alt_dist", "f_b2b", "f_rest_days", "f_blowout_rate"]
    hist = pd.read_parquet(os.path.join(BASE, "fs_parlay_legs.parquet"), columns=cols)
    hist["date"] = hist["date"].astype(str); hist["gid"] = hist["gid"].astype(str)
    hist["side"] = hist["side"].astype(str).str.upper()
    hist["sport"] = hist["sport"].astype(str); hist["market"] = hist["market"].astype(str)
    n_excl_hist = int(hist["date"].isin(EXCLUDE_DATES).sum())
    hist = hist[~hist["date"].isin(EXCLUDE_DATES)].reset_index(drop=True)
    hist["pbin"] = np.digitize(hist["ask"].values.astype(float), PRICE_EDGES[1:-1])
    hist["abin"] = pd.cut(hist["alt_dist"].astype(float), bins=[-1e-9, 0.5, 1.5, 3.5, 6.5, 1e9],
                          labels=False).fillna(-1).astype(int)

    fcols = ["sport", "raw_season", "date", "gid", "market", "side", "ask", "fair",
             "hit", "price_source", "alt_dist"]
    fwd = pd.read_parquet(os.path.join(BASE, "fs_parlay_forward_legs.parquet"), columns=fcols)
    fwd["date"] = fwd["date"].astype(str); fwd["gid"] = fwd["gid"].astype(str)
    fwd["side"] = fwd["side"].astype(str).str.upper()
    fwd["sport"] = fwd["sport"].astype(str); fwd["market"] = fwd["market"].astype(str)
    n_excl_fwd = int(fwd["date"].isin(EXCLUDE_DATES).sum())
    fwd = fwd[~fwd["date"].isin(EXCLUDE_DATES)].reset_index(drop=True)
    bad_fwd = (~np.isfinite(fwd["ask"].astype(float))) | (~np.isfinite(fwd["fair"].astype(float))) | (~np.isfinite(fwd["hit"].astype(float)))
    n_bad_fwd = int(bad_fwd.sum())
    fwd = fwd[~bad_fwd].reset_index(drop=True)
    fwd["market"] = [FWD_MARKET_MAP.get((s, m), m) for s, m in zip(fwd["sport"], fwd["market"])]
    fwd["f_b2b"] = np.nan; fwd["f_rest_days"] = np.nan; fwd["f_blowout_rate"] = np.nan
    fwd["pbin"] = np.digitize(fwd["ask"].values.astype(float), PRICE_EDGES[1:-1])
    fwd["abin"] = pd.cut(fwd["alt_dist"].astype(float), bins=[-1e-9, 0.5, 1.5, 3.5, 6.5, 1e9],
                         labels=False).fillna(-1).astype(int)
    log("hist=%d (excl=%d); fwd=%d (excl=%d, bad_price=%d)" % (len(hist), n_excl_hist, len(fwd), n_excl_fwd, n_bad_fwd))
    return hist, fwd, n_excl_hist, n_excl_fwd, n_bad_fwd


def make_view(df, thr_hi=np.nan, thr_lo=np.nan):
    d = df
    key = (d["sport"].astype(str) + "|" + d["market"].astype(str) + "|" + d["side"].astype(str)
           + "|" + d["pbin"].astype(str) + "|" + d["abin"].astype(str))
    base_code, base_uniques = pd.factorize(key, sort=False)
    base_map = {u: i for i, u in enumerate(base_uniques)}
    dates_sorted = np.sort(d["date"].unique())
    date_code = np.searchsorted(dates_sorted, d["date"].values)
    gids_sorted = np.sort(d["gid"].unique())
    gid_code = np.searchsorted(gids_sorted, d["gid"].values)
    ask = d["ask"].values.astype(float); hit = d["hit"].values.astype(float)
    fee = fee_one_contract(ask)
    profit = hit - ask - fee; cap = ask + fee
    ctx = {
        "all": np.ones(len(d), dtype=bool),
        "b2b": (d["f_b2b"].values == 1),
        "no_b2b": (d["f_b2b"].values == 0),
        "rest_le1": (d["f_rest_days"].values <= 1),
        "rest_ge2": (d["f_rest_days"].values >= 2),
        "blow_hi": (d["f_blowout_rate"].values >= thr_hi) if math.isfinite(thr_hi) else np.zeros(len(d), dtype=bool),
        "blow_lo": (d["f_blowout_rate"].values <= thr_lo) if math.isfinite(thr_lo) else np.zeros(len(d), dtype=bool),
    }
    rows_by_base = {}
    order = np.argsort(base_code, kind="stable")
    sc = base_code[order]
    splits = np.searchsorted(sc, np.arange(len(base_uniques) + 1))
    for bid in range(len(base_uniques)):
        rows_by_base[bid] = order[splits[bid]:splits[bid + 1]]
    return dict(n=len(d), dates=dates_sorted, date_code=date_code, dates_row=d["date"].values,
                gids=gids_sorted, gid_code=gid_code, gid_row=d["gid"].values,
                base_map=base_map, base_uniques=base_uniques, rows_by_base=rows_by_base,
                ctx=ctx, ask=ask, fair=d["fair"].values.astype(float), hit=hit, fee=fee,
                profit=profit, cap=cap, e=hit - ask,
                price_source=d["price_source"].astype(str).values)


def cand_mask_idx(view, cand):
    bid = view["base_map"].get(cand["base_key"])
    if bid is None:
        return np.array([], dtype=int)
    rows = view["rows_by_base"][bid]
    return rows[view["ctx"][cand["ctx"]][rows]]


def date_aggs(view, idx):
    if len(idx) == 0:
        return dict(dates=np.array([], dtype=str), dcode=np.array([], dtype=int),
                    m=np.zeros(0), e=np.zeros(0), hit=np.zeros(0), ask=np.zeros(0),
                    fee=np.zeros(0), profit=np.zeros(0), cap=np.zeros(0), n=0)
    dc = view["date_code"][idx]; nd = len(view["dates"])
    m = np.bincount(dc, minlength=nd)
    nz = np.nonzero(m > 0)[0]
    def bc(w):
        return np.bincount(dc, weights=w, minlength=nd)[nz]
    return dict(dates=view["dates"][nz], dcode=nz, m=m[nz].astype(float),
                e=bc(view["e"][idx]), hit=bc(view["hit"][idx]), ask=bc(view["ask"][idx]),
                fee=bc(view["fee"][idx]), profit=bc(view["profit"][idx]),
                cap=bc(view["cap"][idx]), n=int(len(idx)))


def build_candidates(train_df, thr_hi, thr_lo, forward_only=False):
    view = make_view(train_df, thr_hi, thr_lo)
    min_legs = MIN_LEGS_FWD if forward_only else MIN_LEGS
    out = []
    for bid, bkey in enumerate(view["base_uniques"]):
        parts = bkey.split("|")
        sport, market, side, pbin, abin = parts[0], parts[1], parts[2], int(parts[3]), int(parts[4])
        if forward_only and (sport, market) not in FWD_OK:
            continue
        rows = view["rows_by_base"][bid]
        if len(rows) < min_legs:
            continue
        g = train_df.iloc[rows]
        ctxs = ["all"]
        if g["f_b2b"].notna().any():
            ctxs += ["b2b", "no_b2b"]
        if g["f_rest_days"].notna().any():
            ctxs += ["rest_le1", "rest_ge2"]
        if g["f_blowout_rate"].notna().any():
            ctxs += ["blow_hi", "blow_lo"]
        for ctxname in ctxs:
            if forward_only and ctxname != "all":
                continue
            idx = rows[view["ctx"][ctxname][rows]]
            if len(idx) < min_legs:
                continue
            nd = len(np.unique(view["date_code"][idx]))
            if nd < MIN_DATES:
                continue
            out.append(dict(base_key=bkey, sport=sport, market=market, side=side,
                            pbin=pbin, abin=abin, ctx=ctxname, train_n=int(len(idx)),
                            train_dates=int(nd), train_edge=float(view["e"][idx].mean())))
    out.sort(key=lambda x: (-x["train_edge"], -x["train_n"]))
    if len(out) < max(K_LIST):
        raise RuntimeError("candidate pool too small (%d) forward_only=%s" % (len(out), forward_only))
    for i, c in enumerate(out[:max(K_LIST)]):
        c["rank"] = i + 1
    return out[:max(K_LIST)], view


def attach_train_props(cands, train_view):
    for c in cands:
        idx = cand_mask_idx(train_view, c)
        ag = date_aggs(train_view, idx)
        st = cr1_stats(ag["m"], ag["e"], ag["profit"], ag["cap"])
        askv = train_view["ask"][idx]
        delta_eff = float(np.mean(np.clip(askv + 0.02, 0.0, 1.0) - askv)) if len(askv) else 0.0
        S_tr = int(st["S"])
        if S_tr >= 5 and st["se"] and math.isfinite(st["se"]) and st["se"] > 0 and delta_eff > 1e-4:
            vps = (st["se"] ** 2) * S_tr
            s_min = int(min(10000, max(32, math.ceil((Z975 + float(stats.norm.ppf(0.80))) ** 2 * vps / (delta_eff ** 2)))))
        else:
            s_min = None if delta_eff <= 1e-4 else 10000
        c.update(train_S_min=s_min, train_se=st["se"], train_t=st["t"], train_p2=st["p2"],
                 train_delta_eff_pp=delta_eff * 100.0,
                 train_median_m=float(np.median(ag["m"])) if S_tr else float("nan"))


def family_prior(K_cands, mode, pool_cands=None):
    """Hierarchical EB family prior pooled over the full train candidate pool
    (not the winner's-curse top-K mean), or flat mixture-SPRT prior.
    Returns weights on DELTA_GRID and EB summary."""
    pool = pool_cands if pool_cands is not None else K_cands
    edges = np.array([c["train_edge"] for c in pool], float)
    ns = np.array([c["train_n"] for c in pool], float)
    ses = np.array([c["train_se"] if (c.get("train_se") is not None and math.isfinite(c.get("train_se") or 0)) else np.nan for c in pool], float)
    w = np.maximum(ns, 1.0)
    mu_fam = float((w * edges).sum() / w.sum())
    samp_var = float(np.nanmean(ses ** 2)) if np.isfinite(ses).any() else 0.0
    between = float(np.average((edges - mu_fam) ** 2, weights=w))
    tau2 = max(1e-6, between - samp_var)
    tau = math.sqrt(tau2)
    sd_prior = float(np.clip(tau, 0.01, 0.04))
    graph = DELTA_GRID
    if mode == "EPROC":
        centre = float(np.clip(mu_fam, 0.0, 0.08))
        wj = np.exp(-0.5 * ((graph - centre) / sd_prior) ** 2)
        wj[graph == 0.0] = max(wj[graph == 0.0], 0.05)  # keep a null component
        wj = wj / wj.sum()
    else:  # MSPRT flat mixture over positive deltas
        wj = np.where(graph > 0, 1.0, 0.0)
        wj = wj / wj.sum()
    return dict(mode=mode, grid=graph.tolist(), weights=wj.tolist(),
                mu_fam=r6(mu_fam), tau2=r6(tau2), sd_prior=r6(sd_prior),
                pool_n=int(len(pool)), edge_min=r6(float(edges.min())), edge_max=r6(float(edges.max())))


def make_lam(p, grid):
    """Kelly-style betting fraction for Bernoulli(y) against null mean p; p array any shape.
    Returns lambda grid with last axis len(grid), capped so 1 - lam*p >= 0.02."""
    p = np.clip(np.asarray(p, float), 0.01, 0.99)
    delta = np.asarray(grid, float)
    lam = delta / (p[..., None] * (1.0 - p[..., None]))
    cap = 0.98 / p[..., None]
    return np.minimum(lam, cap)


def log_factors_betting_exact(a, x, grid):
    """Per-leg product (one factor per date = product over legs in that date) for betting arm.
    a: leg asks (n,), x: hits (n,), grid: (G,). Returns (n,G) log factors."""
    a = np.clip(a.astype(float), 0.01, 0.99)
    x = x.astype(float)
    lam = np.minimum(grid[None, :] / (a[:, None] * (1.0 - a[:, None])), 0.98 / a[:, None])
    win = np.log1p(lam * (1.0 - a[:, None]))
    lose = np.log1p(-np.minimum(lam * a[:, None], 0.98))
    return np.where(x[:, None] > 0.5, win, lose)


def log_factors_msprt_exact(a, x, grid):
    """Per-leg Bernoulli likelihood-ratio mixture factors for mixture-SPRT arm."""
    a = np.clip(a.astype(float), 0.01, 0.99)
    x = x.astype(float)
    pa = np.clip(a[:, None] + grid[None, :], 0.01, 0.99)
    win = np.log(pa / a[:, None])
    lose = np.log((1.0 - pa) / (1.0 - a[:, None]))
    return np.where(x[:, None] > 0.5, win, lose)


def e_process_from_factors(log_g, weights):
    """log_g shape (..., D, G); returns log e-value over time (... , D)."""
    lw = np.log(np.asarray(weights, float) + 1e-300)
    cum = np.cumsum(log_g, axis=-2)
    mx = np.max(cum + lw, axis=-1)
    log_e = mx + np.log(np.sum(np.exp(cum + lw - mx[..., None]), axis=-1))
    return log_e


def ebh_kstar(e_desc, K, alpha):
    """e_desc: descending sorted e-values along axis=-1 shape (..., K). Returns kstar."""
    ranks = np.arange(1, K + 1)
    thr = K / (ranks * alpha)
    cond = e_desc >= thr[None, :] if e_desc.ndim == 2 else e_desc >= thr
    idx = np.where(cond, ranks, 0)
    return idx.max(axis=-1)


def eval_e_values_actual(K_cands, test_view, prior, alpha=EBH_ALPHA):
    """Actual-data sequential e-process + e-BH across K cells. Exact per-leg date-block factors."""
    K = len(K_cands)
    dates_all = test_view["dates"]
    D = len(dates_all)
    nd = len(dates_all)
    mode = prior["mode"]
    grid = DELTA_GRID
    log_g_all = np.zeros((K, D, len(grid)))
    cell_active_dates = []
    for ci, c in enumerate(K_cands):
        idx = cand_mask_idx(test_view, c)
        if len(idx) == 0:
            cell_active_dates.append(np.array([], dtype=int))
            continue
        dc = test_view["date_code"][idx]
        m = np.bincount(dc, minlength=nd)
        nz = np.nonzero(m > 0)[0]
        cell_active_dates.append(nz)
        a = test_view["ask"][idx]
        x = test_view["hit"][idx]
        if mode == "EPROC":
            lf = log_factors_betting_exact(a, x, grid)
        else:
            lf = log_factors_msprt_exact(a, x, grid)
        for gi in range(len(grid)):
            log_g_all[ci, :, gi] = np.bincount(dc, weights=lf[:, gi], minlength=nd)
    log_e = e_process_from_factors(log_g_all, prior["weights"])  # (K,D)
    e = np.exp(np.clip(log_e, -50.0, 700.0))
    # e-BH sequential at every date
    eT = e.T  # (D,K)
    order = np.argsort(-eT, axis=1)
    e_desc = np.take_along_axis(eT, order, axis=1)
    kstar = ebh_kstar(e_desc, K, alpha)
    ranks = np.arange(1, K + 1)[None, :]
    rank_of_cell = np.empty_like(order)
    np.put_along_axis(rank_of_cell, order, np.broadcast_to(ranks, order.shape), axis=1)
    rejected = rank_of_cell <= kstar[:, None]  # (D,K)
    decisions = []
    for ci, c in enumerate(K_cands):
        rej_idx = np.nonzero(rejected[:, ci])[0]
        if len(rej_idx):
            t0 = int(rej_idx[0])
            active = cell_active_dates[ci]
            slates = int((active <= t0).sum())
            decisions.append(dict(promoted=True, reason="promoted_ebh", date=str(dates_all[t0]),
                                  slates=max(slates, 1), look=int(t0 + 1),
                                  e_value=r6(float(e[ci, t0])), e_value_max=r6(float(e[ci].max())),
                                  q_ebh=None))
        else:
            decisions.append(dict(promoted=False, reason="no_reject", date=None,
                                  slates=int(len(cell_active_dates[ci])), look=None,
                                  e_value=r6(float(e[ci, -1])) if D else None,
                                  e_value_max=r6(float(e[ci].max())) if D else None, q_ebh=None))
    return decisions, dict(e_values_final=[r6(float(x)) for x in e[:, -1]] if D else [],
                           dates=[str(d) for d in dates_all], kstar=[int(x) for x in kstar])


def attach_test_arrays_obf(cands, test_view):
    """FBQ-050/Rule B sealed OBF protocol on actual test data."""
    for c in cands:
        idx = cand_mask_idx(test_view, c)
        ag = date_aggs(test_view, idx)
        c["test_ag"] = ag
        c["test_n_slates"] = int(len(ag["m"]))
        # naive 16-slate
        c["A_decision"] = dict(promoted=False, reason="insufficient_slates", slates=int(len(ag["m"])))
        if len(ag["m"]) >= 16:
            st = cr1_stats(ag["m"][:16], ag["e"][:16], ag["profit"][:16], ag["cap"][:16])
            promoted = bool(st["edge"] is not None and st["edge"] > 0 and st["p1"] is not None
                            and math.isfinite(st["p1"]) and st["p1"] < 0.05)
            c["A_decision"] = dict(promoted=promoted, reason="promoted_16" if promoted else "no_signal_16",
                                   slates=16, date=str(ag["dates"][15]), stats=st)
        recs = []
        s_min = c["train_S_min"]
        if s_min is not None and math.isfinite(s_min) and s_min >= 32 and len(ag["m"]) >= s_min:
            s_list = [max(1, min(int(math.ceil(f * s_min)), len(ag["m"]))) for f in (0.25, 0.50, 0.75, 1.00)]
            s_list[-1] = int(s_min)
            for k, s in enumerate(s_list, start=1):
                st = cr1_stats(ag["m"][:s], ag["e"][:s], ag["profit"][:s], ag["cap"][:s])
                tail = ag["m"][max(0, s - 16):s]
                med_tail = float(np.median(tail)) if len(tail) else float("nan")
                drift_kill = bool(math.isfinite(c["train_median_m"]) and c["train_median_m"] > 0
                                  and med_tail < 0.5 * c["train_median_m"])
                recs.append(dict(k=k, s=int(s), date=str(ag["dates"][s - 1]), stats=st,
                                 drift_kill=drift_kill, cp=cond_power(st, s, s_min)))
        c["B_records"] = recs
        if not recs:
            c["B_no_look_reason"] = "S_min_unreachable_in_season" if s_min is not None else "S_min_inf"


def p_at_date(cand, date_str):
    best = None
    for rec in cand["B_records"]:
        if rec["k"] >= 2 and rec["date"] <= date_str:
            best = rec
    return best["stats"]["p2"] if best is not None and best["stats"]["p2"] is not None else 1.0


def eval_rule_B(K_cands):
    out = []
    for ci, c in enumerate(K_cands):
        recs = c["B_records"]
        if not recs:
            out.append(dict(promoted=False, reason=c.get("B_no_look_reason", "insufficient_slates"),
                            slates=int(c["test_n_slates"]), date=None, look=None, q_bh=None, stats=None))
            continue
        decision = dict(promoted=False, reason="no_signal_final", slates=int(c["test_n_slates"]),
                        date=None, look=None, q_bh=None, stats=None)
        for rec in recs:
            k = rec["k"]; st = rec["stats"]
            if k < 2:
                continue
            basic = (st["t"] is not None and math.isfinite(st["t"]) and abs(st["t"]) > OBF[k - 1]
                     and st["ci_low"] is not None and st["ci_low"] > 0
                     and st["roi_ci_low"] is not None and st["roi_ci_low"] > 0
                     and st["N"] >= 50)
            q = holm = None
            if basic:
                pvec = [p_at_date(cj, rec["date"]) for cj in K_cands]
                pvec[ci] = st["p2"] if st["p2"] is not None and math.isfinite(st["p2"]) else 1.0
                qarr, harr = bh_holm(pvec)
                q, holm = float(qarr[ci]), float(harr[ci])
            if basic and q is not None and q <= 0.05:
                decision = dict(promoted=True, reason="promoted_look%d" % k, slates=int(rec["s"]),
                                date=rec["date"], look=k, q_bh=q, holm=holm, stats=st)
                break
            if rec["drift_kill"]:
                decision = dict(promoted=False, reason="kill_drift", slates=int(rec["s"]),
                                date=rec["date"], look=k, q_bh=q, holm=holm, stats=st)
                break
            fut = (st["ci_high"] is not None and st["ci_high"] < 0.01) or (rec["cp"] is not None and rec["cp"] < 0.20)
            if fut:
                decision = dict(promoted=False, reason="kill_futility", slates=int(rec["s"]),
                                date=rec["date"], look=k, q_bh=q, holm=holm, stats=st)
                break
            if k == 4:
                decision = dict(promoted=False, reason="no_signal_final", slates=int(rec["s"]),
                                date=rec["date"], look=4, q_bh=q, holm=holm, stats=st)
                break
        out.append(decision)
    return out


def cluster_stats_df(df, seed=SEED, B=BOOT_B):
    if df is None or len(df) == 0:
        return dict(n=0, n_dates=0, n_gids=0, hit_rate=None, mean_ask=None, edge_pp=None,
                    pnl_usd=0.0, capital_usd=0.0, roi_postfee=None,
                    pnl_ci_date=None, pnl_ci_game=None, roi_ci_date=None, roi_ci_game=None,
                    edge_pp_ci_date=None, edge_pp_ci_game=None,
                    p_two_sided_date=1.0, p_two_sided_game=1.0)
    y = df["outcome"].values.astype(float)
    a = df["p_market"].values.astype(float)
    fee = fee_one_contract(a)
    profit = y - a - fee; capv = a + fee; e = y - a
    dcodes = pd.factorize(df["date"].astype(str))[0]
    gcodes = pd.factorize(df["gid"].astype(str))[0]

    def bci(codes):
        C = int(codes.max()) + 1
        num = np.bincount(codes, weights=profit, minlength=C)
        den = np.bincount(codes, weights=capv, minlength=C)
        es = np.bincount(codes, weights=e, minlength=C)
        cnt = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + sum(codes[:5].tolist()))
        idx = rng.integers(0, C, size=(B, C))
        nb = num[idx].sum(1); db = den[idx].sum(1); eb = es[idx].sum(1); mb = cnt[idx].sum(1)
        roi_b = np.where(db > 0, nb / db, np.nan)
        edge_b = np.where(mb > 0, eb / mb, np.nan)
        roi_b = roi_b[np.isfinite(roi_b)]; edge_b = edge_b[np.isfinite(edge_b)]
        def pct(v, q0, q1):
            if len(v) == 0:
                return [None, None]
            lo, hi = np.percentile(v, [q0, q1])
            return [r6(lo), r6(hi)]
        return dict(n_clusters=C, profit_ci=pct(nb, 2.5, 97.5), roi_ci=pct(roi_b, 2.5, 97.5),
                    edge_pp_ci=pct(edge_b * 100.0, 2.5, 97.5))

    cd = bci(dcodes); cg = bci(gcodes)

    def p2_from(codes):
        C = int(codes.max()) + 1
        m = np.bincount(codes, minlength=C).astype(float)
        es = np.bincount(codes, weights=e, minlength=C)
        ps = np.bincount(codes, weights=profit, minlength=C)
        cs = np.bincount(codes, weights=capv, minlength=C)
        st = cr1_stats(m, es, ps, cs)
        return r6(st["p2"]) if st["p2"] is not None and math.isfinite(st["p2"]) else 1.0

    return dict(n=int(len(df)), n_dates=int(len(np.unique(dcodes))), n_gids=int(len(np.unique(gcodes))),
                hit_rate=r6(float(y.mean())), mean_ask=r6(float(a.mean())),
                edge_pp=r6(float(np.mean(y - a)) * 100.0),
                pnl_usd=r6(float(profit.sum())), capital_usd=r6(float(capv.sum())),
                roi_postfee=r6(float(profit.sum() / capv.sum())) if capv.sum() > 0 else None,
                pnl_ci_date=cd["profit_ci"], pnl_ci_game=cg["profit_ci"],
                roi_ci_date=cd["roi_ci"], roi_ci_game=cg["roi_ci"],
                edge_pp_ci_date=cd["edge_pp_ci"], edge_pp_ci_game=cg["edge_pp_ci"],
                p_two_sided_date=p2_from(dcodes), p_two_sided_game=p2_from(gcodes),
                n_dates_boot=cd["n_clusters"], n_gids_boot=cg["n_clusters"])


def filter_stats_on_view(view, cand, idx=None):
    if idx is None:
        idx = cand_mask_idx(view, cand)
    if len(idx) == 0:
        return None
    p = float(view["profit"][idx].sum()); c = float(view["cap"][idx].sum())
    return dict(n=int(len(idx)), pnl_usd=r6(p), capital_usd=r6(c),
                roi_postfee=r6(p / c) if c > 0 else None,
                edge_pp=r6(float(view["e"][idx].mean()) * 100.0) if len(idx) else None)


def build_variant_df(rows):
    parts = []
    for c, dec, view, idx in rows:
        if len(idx) == 0:
            continue
        parts.append(pd.DataFrame(dict(
            outcome=view["hit"][idx].astype(int),
            date=view["dates_row"][idx].astype(str),
            gid=view["gid_row"][idx].astype(str),
            p_market=np.clip(view["ask"][idx], 0.001, 0.999),
            p_model=np.clip(view["fair"][idx], 0.001, 0.999),
            price_source=view["price_source"][idx],
            filter_id=("%s|%s|%s|%d|%d|%s" % (c["sport"], c["market"], c["side"], c["pbin"], c["abin"], c["ctx"])),
        )))
    if not parts:
        return pd.DataFrame(columns=["outcome", "date", "gid", "p_market", "p_model", "price_source", "filter_id"])
    return pd.concat(parts, ignore_index=True)


def subset_metrics(df, mask):
    sub = df[mask]
    if len(sub) == 0:
        return dict(n=0, hit_rate=None, mean_ask=None, edge_pp=None, pnl_usd=0.0, roi_postfee=None)
    ask = sub["p_market"].values.astype(float); hit = sub["outcome"].values.astype(float)
    fee = fee_one_contract(ask); prof = hit - ask - fee; capv = ask + fee
    return dict(n=int(len(sub)), hit_rate=r6(hit.mean()), mean_ask=r6(ask.mean()),
                edge_pp=r6(float(np.mean(hit - ask)) * 100.0), pnl_usd=r6(prof.sum()),
                roi_postfee=r6(prof.sum() / capv.sum()) if capv.sum() > 0 else None)


def variant_p_from_df(df):
    if len(df) < 5:
        return 1.0, None
    dc = pd.factorize(df["date"])[0]
    m = np.bincount(dc).astype(float)
    ask = df["p_market"].values.astype(float)
    hit = df["outcome"].values.astype(float)
    fee = fee_one_contract(ask)
    e = hit - ask; profit = hit - ask - fee; cap = ask + fee
    n = len(m)
    sum_profit = np.bincount(dc, weights=profit, minlength=n)
    st = cr1_stats(m, np.bincount(dc, weights=e, minlength=n), sum_profit,
                   np.bincount(dc, weights=cap, minlength=n))
    return (st["p2"] if st["p2"] is not None and math.isfinite(st["p2"]) else 1.0), st


def run_eval(preds_path, variant_id, out_path):
    cmd = [sys.executable, os.path.join(BASE, "frozen_evaluator.py"), "eval",
           "--preds", preds_path, "--study-id", "FBQ-064", "--variant-id", variant_id,
           "--stake", "contract", "--bootstrap", "1000", "--out", out_path]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=BASE)
    ej = None
    if os.path.exists(out_path):
        try:
            ej = json.load(open(out_path))
        except Exception:
            ej = None
    return r.returncode, ej, (r.stdout[-400:] + r.stderr[-400:])


# ======================================================================================
# SIMULATION: date-block bootstrap of real slates
# ======================================================================================
def aligned_panel(test_view, K_cands):
    """Return aligned M,A,H,F matrices (K,D) on global test dates plus active date info."""
    dates_all = test_view["dates"]
    D = len(dates_all)
    nd = len(dates_all)
    K = len(K_cands)
    M = np.zeros((K, D)); A = np.zeros((K, D)); H = np.zeros((K, D)); F = np.zeros((K, D))
    for ci, c in enumerate(K_cands):
        idx = cand_mask_idx(test_view, c)
        if len(idx) == 0:
            continue
        dc = test_view["date_code"][idx]
        m = np.bincount(dc, minlength=nd)
        nz = np.nonzero(m > 0)[0]
        M[ci, nz] = m[nz]
        A[ci, nz] = np.bincount(dc, weights=test_view["ask"][idx], minlength=nd)[nz]
        H[ci, nz] = np.bincount(dc, weights=test_view["hit"][idx], minlength=nd)[nz]
        F[ci, nz] = np.bincount(dc, weights=test_view["fee"][idx], minlength=nd)[nz]
    return dict(M=M, A=A, H=H, F=F, D=D, K=K, dates=dates_all)


def block_resample_indices(D, L, rng):
    """Moving-block bootstrap indices of length D."""
    nblocks = int(math.ceil(D / L))
    starts = rng.integers(0, max(1, D - L + 1), size=nblocks)
    idx = np.concatenate([np.arange(s, min(s + L, D)) for s in starts])[:D]
    if len(idx) < D:
        idx = np.concatenate([idx, rng.integers(0, D, size=D - len(idx))])
    return idx


def sim_eproc_chunk(Hc, Mc, Ac, prior, alpha):
    """Hc,Mc,Ac shape (C,K,D). Date-block factors from simulated Binomial counts at mean ask.
    Returns rejected (C,K,D) and e (C,K,D)."""
    C, K, D = Hc.shape
    mode = prior["mode"]
    grid = DELTA_GRID
    valid = Mc > 0
    p = np.divide(Ac, Mc, out=np.zeros_like(Ac), where=valid)
    p = np.clip(p, 0.01, 0.99)
    mcount = Mc
    hcount = Hc
    if mode == "EPROC":
        lam = np.minimum(grid[None, None, None, :] / (p[..., None] * (1.0 - p[..., None])), 0.98 / p[..., None])
        win = np.log1p(lam * (1.0 - p[..., None]))
        lose = np.log1p(-np.minimum(lam * p[..., None], 0.98))
        log_g = hcount[..., None] * win + (mcount - hcount)[..., None] * lose
    else:
        pa = np.clip(p[..., None] + grid[None, None, None, :], 0.01, 0.99)
        win = np.log(pa / p[..., None])
        lose = np.log((1.0 - pa) / (1.0 - p[..., None]))
        log_g = hcount[..., None] * win + (mcount - hcount)[..., None] * lose
    log_g = np.where(valid[..., None], log_g, 0.0)
    log_e = e_process_from_factors(log_g, prior["weights"])  # C,K,D
    e = np.exp(np.clip(log_e, -50.0, 700.0))
    # e-BH at every date
    e_perm = np.transpose(e, (0, 2, 1))  # C,D,K
    order = np.argsort(-e_perm, axis=2)
    e_desc = np.take_along_axis(e_perm, order, axis=2)
    ranks = np.arange(1, K + 1)[None, None, :]
    thr = K / (ranks * alpha)
    cond = e_desc >= thr
    rank_idx = np.where(cond, ranks, 0)
    kstar = rank_idx.max(axis=2)  # C,D
    rank_of_cell = np.empty_like(order)
    np.put_along_axis(rank_of_cell, order, np.broadcast_to(ranks, order.shape), axis=2)
    rejected = rank_of_cell <= kstar[:, :, None]  # C,D,K
    rejected = np.transpose(rejected, (0, 2, 1))  # C,K,D
    return rejected, e


def sim_naive_promotions(Hc, Mc, Ac, Fc):
    """16-slate one-sided t-test rule on resampled panel; shapes (C,K,D) -> (C,K) promoted."""
    C, K, D = Hc.shape
    prom = np.zeros((C, K), dtype=bool)
    for ci in range(K):
        active = Mc[:, ci, :] > 0
        cum_active = np.cumsum(active, axis=1)
        sel = active & (cum_active <= 16)
        S_rep = np.minimum(cum_active[:, -1], 16).astype(float)
        H = Hc[:, ci, :]; M = Mc[:, ci, :]; A = Ac[:, ci, :]; F = Fc[:, ci, :]
        N = (M * sel).sum(axis=1)
        e_d = (H - A) * sel
        E = e_d.sum(axis=1)
        ebar = np.divide(E, N, out=np.zeros(C), where=N > 0)
        # per-date CR1 weighted variance
        N_exp = np.maximum(N, 1.0)[:, None]
        wgt = np.minimum(1.0 / np.maximum(1.0 - M / N_exp, 0.05), 10.0)
        scores = e_d - ebar[:, None] * M
        ss = (scores ** 2 * wgt * sel).sum(axis=1)
        var = np.divide(S_rep, np.maximum(S_rep - 1.0, 1.0)) * ss / np.maximum(N ** 2, 1e-12)
        se = np.sqrt(np.maximum(var, 0.0))
        t = np.divide(ebar, se, out=np.zeros(C), where=se > 0)
        dfree = np.maximum(S_rep - 1.0, 1.0)
        p1 = 1.0 - stats.t.cdf(t, dfree)
        prom[:, ci] = (ebar > 0) & (p1 < 0.05) & (N >= 20)
    return prom


def sim_obf_promotions(Hc, Mc, Ac, Fc, cands, K, C, R, M_orig):
    """Sealed OBF protocol approximation matching FBQ-050 Rule B:
    train S_min cell-specific looks at 25/50/75/100% of S_min, promotion looks k=2,3,4 with
    OBF boundaries [2.96,2.36,2.02], positive edge/ROI CI, N>=50, family-wise p<=0.05/K,
    futility kill (CP<0.20 or CI upper<0.01). Shapes (C,K,D) -> (C,K) promoted, first_idx."""
    C, K, D = Hc.shape
    prom = np.zeros((C, K), dtype=bool)
    first_idx = np.full((C, K), -1, dtype=int)
    for ci, c in enumerate(cands):
        s_min = c.get("train_S_min")
        if s_min is None or not math.isfinite(s_min) or s_min < 32 or s_min > 10000:
            continue
        active_pos = np.nonzero(M_orig[ci] > 0)[0]
        if len(active_pos) < s_min:
            continue
        s_list = [max(1, int(math.ceil(f * s_min))) for f in (0.25, 0.50, 0.75, 1.00)]
        s_list[-1] = int(s_min)
        look_global = [int(active_pos[min(s - 1, len(active_pos) - 1)]) + 1 for s in s_list]
        alive = np.ones(C, dtype=bool)
        for k in (2, 3, 4):
            if not alive.any():
                break
            s_k = s_list[k - 1]
            Sg = min(look_global[k - 1], D)
            if Sg < 2 or s_k < 2:
                continue
            H = Hc[:, ci, :Sg]; M = Mc[:, ci, :Sg]; A = Ac[:, ci, :Sg]; F = Fc[:, ci, :Sg]
            N = M.sum(axis=1)
            e_d = H - A
            E_sum = e_d.sum(axis=1)
            ebar = np.divide(E_sum, N, out=np.zeros(C), where=N > 0)
            N_exp = np.maximum(N, 1.0)[:, None]
            wgt = np.minimum(1.0 / np.maximum(1.0 - M / N_exp, 0.05), 10.0)
            scores = e_d - ebar[:, None] * M
            ss = (scores ** 2 * wgt * (M > 0)).sum(axis=1)
            var = (s_k / max(s_k - 1.0, 1.0)) * ss / np.maximum(N ** 2, 1e-12)
            se = np.sqrt(np.maximum(var, 0.0))
            t = np.divide(ebar, se, out=np.zeros(C), where=se > 0)
            tc = float(stats.t.ppf(0.975, max(s_k - 1, 1)))
            p2 = 2.0 * (1.0 - stats.t.cdf(np.abs(t), max(s_k - 1, 1)))
            ci_low = ebar - tc * se
            ci_high = ebar + tc * se
            profit_d = e_d - F
            cap_d = A + F
            cap_sum = cap_d.sum(axis=1)
            profit_sum = profit_d.sum(axis=1)
            roi = np.divide(profit_sum, cap_sum, out=np.zeros(C), where=cap_sum > 0)
            cap_exp = np.maximum(cap_sum, 1e-12)[:, None]
            wgt_r = np.minimum(1.0 / np.maximum(1.0 - cap_d / cap_exp, 0.05), 10.0)
            infl = profit_d - roi[:, None] * cap_d
            var_r = (s_k / max(s_k - 1.0, 1.0)) * (infl ** 2 * wgt_r * (M > 0) * (cap_d > 0)).sum(axis=1) / np.maximum(cap_sum ** 2, 1e-12)
            roi_low = roi - tc * np.sqrt(np.maximum(var_r, 0.0))
            basic = (alive & (np.abs(t) > OBF[k - 1]) & (ci_low > 0) & (roi_low > 0)
                     & (N >= 50) & (p2 <= 0.05 / (K * 3.0)))
            if basic.any():
                prom[basic, ci] = True
                first_idx[basic, ci] = Sg - 1
                alive[basic] = False
            # futility kill
            vps = (se ** 2) * s_k
            se_f = np.sqrt(np.maximum(vps / max(s_min, 1), 1e-30))
            exp_f = (s_k * ebar + max(s_min - s_k, 0) * 0.02) / max(s_min, 1)
            z = np.divide(exp_f, se_f, out=np.zeros(C), where=se_f > 0)
            cp_vec = (1.0 - stats.norm.cdf(2.02 - z)) + stats.norm.cdf(-2.02 - z)
            fut = (ci_high < 0.01) | (cp_vec < 0.20)
            alive &= ~fut
    return prom, first_idx


def summarize_sim(prom, first_idx, target_idx, delta, slates_for_rej=None):
    """prom: (C,K) bool, first_idx: (C,K) int (-1 none)."""
    C, K = prom.shape
    tmask = np.zeros(K, dtype=bool)
    if delta > 0:
        tmask[target_idx] = True
    n_rej = prom.sum(axis=1)
    false_rej = (prom & ~tmask[None, :]).sum(axis=1)
    true_rej = (prom & tmask[None, :]).sum(axis=1)
    fpr_fw = float(np.mean(false_rej > 0))
    fdr = float(np.mean(np.divide(false_rej, np.maximum(n_rej, 1), out=np.zeros(C), where=n_rej > 0)))
    power_target = float(np.mean(prom[:, tmask])) if tmask.any() else 0.0
    power_any = float(np.mean(true_rej > 0)) if tmask.any() else 0.0
    rej_any = prom.any(axis=1)
    slates = []
    if rej_any.any():
        fi = first_idx[rej_any]
        valid = fi[fi >= 0]
        if len(valid):
            slates = (valid + 1).astype(float).tolist()
    return dict(fpr_familywise=r6(fpr_fw), fdr=r6(fdr),
                power_per_target=r6(power_target), power_any=r6(power_any),
                promotion_rate=r6(float(np.mean(n_rej / K))),
                mean_promoted_per_rep=r6(float(np.mean(n_rej))),
                mean_slates_to_decision=r6(float(np.mean(slates))) if slates else None,
                n_reps=int(C))


def simulate_panel(panel, cands, prior_eproc, prior_msprt):
    """Run date-block bootstrap simulation for null/+2/+4pp on aligned panel."""
    M, A, H, F, D, K = panel["M"], panel["A"], panel["H"], panel["F"], panel["D"], panel["K"]
    R = SIM_REPS_BY_K.get(K, max(40, min(100, int(3600 / max(K, 1)))))
    rng = np.random.default_rng(SEED + 7000 + K)
    target_idx = list(np.argsort([-c["train_n"] for c in cands])[:2])
    results = {}
    for delta in SIM_DELTAS:
        # resample dates per rep once per delta (independent draws)
        dstar = np.stack([block_resample_indices(D, 5, rng) for _ in range(R)], axis=0)  # R,D
        Mr = M[:, dstar].transpose(1, 0, 2)  # R,K,D
        Ar = A[:, dstar].transpose(1, 0, 2)
        Fr = F[:, dstar].transpose(1, 0, 2)
        # hit probabilities per rep/cell/date
        Pr = np.divide(Ar, Mr, out=np.zeros_like(Ar), where=Mr > 0)
        Pr_eff = Pr.copy()
        if delta > 0:
            for ti in target_idx:
                Pr_eff[:, ti, :] = np.clip(Pr[:, ti, :] + delta, 0.0, 1.0)
        Hr = rng.binomial(np.maximum(Mr, 0).astype(int), np.clip(Pr_eff, 0.0, 1.0)).astype(float)
        # e-process arms in chunks
        rej_acc = {mode: np.zeros((R, K), dtype=bool) for mode in ["EPROC", "MSPRT"]}
        first_acc = {mode: np.full((R, K), -1, dtype=int) for mode in ["EPROC", "MSPRT"]}
        priors = {"EPROC": prior_eproc, "MSPRT": prior_msprt}
        for mode in ["EPROC", "MSPRT"]:
            for s in range(0, R, SIM_CHUNK):
                e = min(R, s + SIM_CHUNK)
                rej, _ = sim_eproc_chunk(Hr[s:e], Mr[s:e], Ar[s:e], priors[mode], EBH_ALPHA)
                rej_acc[mode][s:e] = rej.any(axis=2)
                anyr = rej.any(axis=2)
                fi = np.where(anyr, np.argmax(rej, axis=2), -1)
                first_acc[mode][s:e] = fi
        # naive and OBF on same hits
        prom_naive = sim_naive_promotions(Hr, Mr, Ar, Fr)
        # first rejection date for naive = 16 slates -> approximate index of 16th active date
        first_naive = np.full((R, K), -1, dtype=int)
        for ci in range(K):
            active = Mr[:, ci, :] > 0
            cum = np.cumsum(active, axis=1)
            reached = (cum >= 16).any(axis=1)
            pos = np.where(reached, np.argmax(cum >= 16, axis=1), -1)
            first_naive[:, ci] = np.where(prom_naive[:, ci], pos, -1)
        prom_obf, first_obf = sim_obf_promotions(Hr, Mr, Ar, Fr, cands, K, R, R, M)
        results[str(delta)] = {
            "EPROC": summarize_sim(rej_acc["EPROC"], first_acc["EPROC"], target_idx, delta),
            "MSPRT": summarize_sim(rej_acc["MSPRT"], first_acc["MSPRT"], target_idx, delta),
            "NAIVE": summarize_sim(prom_naive, first_naive, target_idx, delta),
            "OBF": summarize_sim(prom_obf, first_obf, target_idx, delta),
            "n_reps": int(R),
            "target_ranks": [int(cands[ti]["rank"]) for ti in target_idx],
        }
    return results


# ======================================================================================
# SUPPLEMENTARY NBA MAIN-LINE FAMILY (fs_nba_base)
# ======================================================================================
def build_nba_mainline_panel():
    """Build fs_nba_base into leg-like rows (over/under main lines) for supplementary simulation."""
    cols = ["gid", "date_et", "season", "stat", "line", "nv_over", "po", "pu", "over"]
    d = pd.read_parquet(os.path.join(BASE, "fs_nba_base.parquet"), columns=cols)
    d["date"] = d["date_et"].astype(str)
    d["gid"] = d["gid"].astype(str)
    rows = []
    # over rows
    a = d["po"].values.astype(float)
    ok = np.isfinite(a) & (a > 0) & (a < 1)
    do = d.loc[ok].copy(); do["side"] = "YES"; do["ask"] = a[ok]; do["hit"] = do["over"].values.astype(float)
    rows.append(do)
    b = d["pu"].values.astype(float)
    ok2 = np.isfinite(b) & (b > 0) & (b < 1)
    du = d.loc[ok2].copy(); du["side"] = "NO"; du["ask"] = b[ok2]; du["hit"] = 1.0 - du["over"].values.astype(float)
    rows.append(du)
    out = pd.concat(rows, ignore_index=True)
    out["sport"] = "NBA"; out["market"] = out["stat"].astype(str)
    out["pbin"] = np.digitize(out["ask"].values.astype(float), PRICE_EDGES[1:-1])
    out["key"] = (out["market"] + "|" + out["side"] + "|" + out["pbin"].astype(str))
    return out


def simulate_nba_mainline(nba):
    """Generic cell family: market x side x price band; train top K=32 by edge; date-block sim."""
    out = {}
    R_K = 32
    for fold_name, train_seasons, test_season in [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]:
        tr = nba[nba["season"].isin(train_seasons)]
        te = nba[nba["season"] == test_season].reset_index(drop=True)
        g = tr.groupby("key").agg(train_n=("hit", "size"),
                                  train_edge=("hit", lambda x: np.nan)).reset_index()
        # compute edge properly with ask
        tr2 = tr.assign(e=tr["hit"].values - tr["ask"].values)
        g = tr2.groupby("key").agg(train_n=("e", "size"), train_edge=("e", "mean"),
                                   train_dates=("date", "nunique")).reset_index()
        g = g[(g["train_n"] >= 100) & (g["train_dates"] >= 10)]
        g = g.sort_values(["train_edge", "train_n"], ascending=[False, False]).head(R_K).reset_index(drop=True)
        if len(g) < R_K:
            g = g.reset_index(drop=True)
        # build test masks per cell aligned to test dates
        dates_all = np.sort(te["date"].unique()); D = len(dates_all); K = len(g)
        didx = np.searchsorted(dates_all, te["date"].values)
        M = np.zeros((K, D)); A = np.zeros((K, D)); H = np.zeros((K, D)); F = np.zeros((K, D))
        cands = []
        for ci, row in g.iterrows():
            mask = (te["key"].values == row["key"])
            if not mask.any():
                cands.append(dict(rank=ci + 1, train_n=int(row["train_n"]), train_edge=float(row["train_edge"]),
                                  train_S_min=None, key=row["key"]))
                continue
            dc = didx[mask]
            m = np.bincount(dc, minlength=D)
            M[ci] = m
            A[ci] = np.bincount(dc, weights=te["ask"].values[mask], minlength=D)
            H[ci] = np.bincount(dc, weights=te["hit"].values[mask], minlength=D)
            fee_rows = fee_one_contract(te["ask"].values[mask])
            F[ci] = np.bincount(dc, weights=fee_rows, minlength=D)
            # train S_min rough using date-level t
            trm = tr2[tr2["key"] == row["key"]].groupby("date").agg(m=("e", "size"), e=("e", "sum")).reset_index()
            st = cr1_stats(trm["m"].values, trm["e"].values, trm["e"].values, trm["m"].values)
            askv = tr.loc[tr["key"].values == row["key"], "ask"].values.astype(float)
            deff = float(np.mean(np.clip(askv + 0.02, 0, 1) - askv)) if len(askv) else 0.0
            if st["se"] and st["se"] > 0 and deff > 1e-4 and st["S"] >= 5:
                smin = int(min(10000, max(32, math.ceil((Z975 + float(stats.norm.ppf(0.80))) ** 2 * (st["se"] ** 2) * st["S"] / deff ** 2))))
            else:
                smin = None
            cands.append(dict(rank=ci + 1, train_n=int(row["train_n"]), train_edge=float(row["train_edge"]),
                              train_S_min=smin, key=row["key"], train_se=st["se"]))
        # priors
        p_e = family_prior(cands, "EPROC")
        p_m = family_prior(cands, "MSPRT")
        panel = dict(M=M, A=A, H=H, F=F, D=D, K=K, dates=dates_all)
        res = simulate_panel(panel, cands, p_e, p_m)
        out[fold_name] = dict(train_seasons=train_seasons, test_season=test_season,
                              n_cells=int(K), prior_eproc=p_e, prior_msprt=p_m,
                              sim=res, test_n=int(len(te)))
        log("supp NBA mainline %s K=%d EPROC@2pp=%s OBF@2pp=%s nullFDR=%s" % (
            fold_name, K, res["0.02"]["EPROC"]["power_per_target"],
            res["0.02"]["OBF"]["power_per_target"], res["0.0"]["EPROC"]["fdr"]))
    return out


def main():
    t0 = time.time()
    hist, fwd, n_excl_hist, n_excl_fwd, n_bad_fwd = load_data()
    fwd_ytd = fwd[(fwd["date"] >= "2026-10-13") & (fwd["date"] <= "2026-11-27")].reset_index(drop=True)
    fwd_dec = fwd[(fwd["date"] >= "2026-12-01") & (fwd["date"] <= "2026-12-16")].reset_index(drop=True)
    log("fwd_ytd=%d; fwd_dec=%d" % (len(fwd_ytd), len(fwd_dec)))

    folds = [
        dict(name="WF1", train_seasons=["2023-24"], test_season="2024-25", next_panel="hist",
             next_season="2025-26", next_label="2025-26 full panel (proxy/book)"),
        dict(name="WF2", train_seasons=["2023-24", "2024-25"], test_season="2025-26",
             next_panel="fwd_ytd", next_season="2026-27", next_label="2026-27 YTD Oct13-Nov27 (kalshi_ask)"),
        dict(name="WF3", train_seasons=["2023-24", "2024-25", "2025-26"],
             test_season="2026-27 YTD (Oct13-Nov27)", next_panel=None, next_season=None,
             next_label=None, forward_only=True),
    ]

    ARMS = ["NAIVE", "OBF", "EPROC", "MSPRT"]
    fold_results = {}
    fold_ctx = {}
    variant_rows = {}   # vid -> dict(rows, window, fold, K, arm)
    variant_meta = {}

    for fold in folds:
        fn = fold["name"]
        log("=== %s ===" % fn)
        train_df = hist[hist["season"].isin(fold["train_seasons"])].reset_index(drop=True)
        test_df = fwd_ytd.copy() if fold.get("forward_only") else hist[hist["season"] == fold["test_season"]].reset_index(drop=True)
        overlap = len(set(train_df["gid"]).intersection(set(test_df["gid"])))
        if train_df["f_blowout_rate"].notna().any():
            thr_hi = train_df.loc[train_df["f_blowout_rate"].notna(), "f_blowout_rate"].quantile(0.75)
            thr_lo = train_df.loc[train_df["f_blowout_rate"].notna(), "f_blowout_rate"].quantile(0.25)
        else:
            thr_hi = thr_lo = np.nan
        cands, train_view = build_candidates(train_df, thr_hi, thr_lo, forward_only=bool(fold.get("forward_only")))
        attach_train_props(cands, train_view)
        test_view = make_view(test_df, thr_hi, thr_lo)
        attach_test_arrays_obf(cands, test_view)
        next_view = None
        if fold["next_panel"] == "hist":
            next_view = make_view(hist[hist["season"] == fold["next_season"]].reset_index(drop=True), thr_hi, thr_lo)
        elif fold["next_panel"] == "fwd_ytd":
            next_view = make_view(fwd_ytd, thr_hi, thr_lo)
        log("cands=%d train=%d test=%d overlap=%d S_min_med=%s" % (
            len(cands), len(train_df), len(test_df), overlap,
            np.nanmedian([c["train_S_min"] if c["train_S_min"] else 1e9 for c in cands])))

        fold_ctx[fn] = dict(cands=cands, train_df=train_df, test_df=test_df, test_view=test_view,
                            next_view=next_view, thr_hi=thr_hi, thr_lo=thr_lo,
                            train_view=train_view, fold=fold, gid_overlap=overlap)
        fres = dict(fold=fn, train_seasons=fold["train_seasons"], test_season=fold["test_season"],
                    next_season=fold.get("next_season"), next_label=fold.get("next_label"),
                    train_n=int(len(train_df)), test_n=int(len(test_df)),
                    train_min_date=str(train_df["date"].min()), train_max_date=str(train_df["date"].max()),
                    test_min_date=str(test_df["date"].min()), test_max_date=str(test_df["date"].max()),
                    gid_overlap_train_test=int(overlap), n_candidates=int(len(cands)), rules={})
        fold_results[fn] = fres

        for K in K_LIST:
            K_cands = cands[:K]
            prior_e = family_prior(K_cands, "EPROC", pool_cands=cands)
            prior_m = family_prior(K_cands, "MSPRT", pool_cands=cands)
            dec_naive = [c["A_decision"] for c in K_cands]
            dec_obf = eval_rule_B(K_cands)
            dec_eproc, diag_e = eval_e_values_actual(K_cands, test_view, prior_e, EBH_ALPHA)
            dec_msprt, diag_m = eval_e_values_actual(K_cands, test_view, prior_m, EBH_ALPHA)
            arm_decs = {"NAIVE": dec_naive, "OBF": dec_obf, "EPROC": dec_eproc, "MSPRT": dec_msprt}
            for arm in ARMS:
                decs = arm_decs[arm]
                promoted = [(c, d) for c, d in zip(K_cands, decs) if d["promoted"]]
                n_prom = len(promoted)
                reasons = {}
                for d in decs:
                    reasons[d["reason"]] = reasons.get(d["reason"], 0) + 1
                rem_rows = []
                for c, dec in promoted:
                    if dec["date"] is not None:
                        idx_t = cand_mask_idx(test_view, c)
                        idx_after = idx_t[test_view["dates_row"][idx_t] > dec["date"]] if len(idx_t) else idx_t
                    else:
                        idx_after = np.array([], dtype=int)
                    if len(idx_after):
                        rem_rows.append((c, dec, test_view, idx_after))
                df_rem = build_variant_df(rem_rows)
                st_rem = cluster_stats_df(df_rem)
                next_rows = []
                per_next = []
                if next_view is not None:
                    for c, dec in promoted:
                        idx_n = cand_mask_idx(next_view, c)
                        per_next.append(filter_stats_on_view(next_view, c, idx_n))
                        if len(idx_n):
                            next_rows.append((c, dec, next_view, idx_n))
                    df_next = build_variant_df(next_rows)
                    st_next = cluster_stats_df(df_next)
                    fp = None
                    if n_prom > 0:
                        valid = [x for x in per_next if x is not None]
                        if valid:
                            n_eval = len(valid)
                            n_false = sum(1 for x in valid if x["roi_postfee"] is not None and x["roi_postfee"] <= 0)
                            fp = dict(n_evaluable=int(n_eval), n_false=int(n_false),
                                      false_promotion_rate=r6(n_false / n_eval))
                else:
                    df_next = None
                    st_next = None
                    fp = None
                dec_slates = [int(d["slates"]) for d in decs]
                rule_res = dict(K=int(K), arm=arm, n_promoted=int(n_prom),
                                promotion_rate=r6(n_prom / K), reasons=reasons,
                                false_promotion_next=fp,
                                time_to_decision_slates=dict(
                                    mean=r6(float(np.mean(dec_slates))),
                                    median=r6(float(np.median(dec_slates))),
                                    min=int(min(dec_slates)), max=int(max(dec_slates))),
                                remaining_test_season=st_rem if len(df_rem) else cluster_stats_df(None),
                                next_season=st_next if (next_view is not None) else None,
                                promoted_filters=[dict(
                                    rank=c["rank"], sport=c["sport"], market=c["market"], side=c["side"],
                                    pbin=c["pbin"], abin=c["abin"], ctx=c["ctx"],
                                    train_edge_pp=r6(c["train_edge"] * 100), train_n=c["train_n"],
                                    S_min=c["train_S_min"], promo_date=d["date"], promo_slates=d["slates"],
                                    reason=d["reason"], e_value=d.get("e_value"),
                                    next=(per_next[i] if (next_view is not None and i < len(per_next)) else None))
                                    for i, (c, d) in enumerate(promoted)])
                fres["rules"]["K%d_%s" % (K, arm)] = rule_res
                if arm in ("EPROC", "MSPRT"):
                    rule_res["prior"] = prior_e if arm == "EPROC" else prior_m
                vid = "%s_K%d_%s" % (fn, K, arm)
                if next_view is not None:
                    rows_for_vid = next_rows
                    window = "next_season"
                else:
                    rows_for_vid = rem_rows
                    window = "remaining_test_season"
                variant_rows[vid] = dict(rows=rows_for_vid, rem_rows=rem_rows, window=window, fold=fn, K=K, arm=arm)
                variant_meta[vid] = dict(fold=fn, K=K, arm=arm, window=window)
            log("%s K=%d promoted NAIVE=%d OBF=%d EPROC=%d MSPRT=%d" % (
                fn, K,
                fres["rules"]["K%d_NAIVE" % K]["n_promoted"],
                fres["rules"]["K%d_OBF" % K]["n_promoted"],
                fres["rules"]["K%d_EPROC" % K]["n_promoted"],
                fres["rules"]["K%d_MSPRT" % K]["n_promoted"]))

    # -------------------------------------------------- simulation (primary panel)
    log("simulation: date-block bootstrap primary family ...")
    sim_results = {}
    for fold in folds:
        fn = fold["name"]
        if fold.get("forward_only"):
            continue
        ctx = fold_ctx[fn]
        cands = ctx["cands"]; tv = ctx["test_view"]
        sim_results[fn] = {}
        for K in K_LIST:
            K_cands = cands[:K]
            panel = aligned_panel(tv, K_cands)
            prior_e = family_prior(K_cands, "EPROC", pool_cands=cands)
            prior_m = family_prior(K_cands, "MSPRT", pool_cands=cands)
            res = simulate_panel(panel, K_cands, prior_e, prior_m)
            sim_results[fn][K] = dict(n_cells=int(K), prior_eproc=prior_e, prior_msprt=prior_m, sim=res)
            log("sim %s K=%d null FDR EPROC=%s OBF=%s | +2pp power EPROC=%s MSPRT=%s OBF=%s NAIVE=%s" % (
                fn, K,
                res["0.0"]["EPROC"]["fdr"], res["0.0"]["OBF"]["fpr_familywise"],
                res["0.02"]["EPROC"]["power_per_target"], res["0.02"]["MSPRT"]["power_per_target"],
                res["0.02"]["OBF"]["power_per_target"], res["0.02"]["NAIVE"]["power_per_target"]))

    # supplementary NBA main-line family simulation
    log("simulation: supplementary NBA main-line family ...")
    try:
        nba = build_nba_mainline_panel()
        supp_nba = simulate_nba_mainline(nba)
    except Exception as ex:
        log("supp NBA mainline failed: %r" % ex)
        supp_nba = dict(error=repr(ex))

    # -------------------------------------------------- Dec 2026 sanity (zero-refit)
    log("Dec 2026 forward sanity ...")
    dec_results = {}
    dec_view = make_view(fwd_dec, thr_hi=np.nan, thr_lo=np.nan)
    full_train = hist[hist["season"].isin(["2023-24", "2024-25", "2025-26"])].reset_index(drop=True)
    if full_train["f_blowout_rate"].notna().any():
        fthr_hi = full_train.loc[full_train["f_blowout_rate"].notna(), "f_blowout_rate"].quantile(0.75)
        fthr_lo = full_train.loc[full_train["f_blowout_rate"].notna(), "f_blowout_rate"].quantile(0.25)
    else:
        fthr_hi = fthr_lo = np.nan
    full_cands, _ = build_candidates(full_train, fthr_hi, fthr_lo, forward_only=True)
    for K in K_LIST:
        rows = []
        for c in full_cands[:K]:
            idx = cand_mask_idx(dec_view, c)
            if len(idx):
                rows.append((c, dict(date=None, slates=0), dec_view, idx))
        df = build_variant_df(rows)
        st = cluster_stats_df(df)
        st["n_promoted_filters"] = int(K)
        dec_results["topK_fulltrain_K%d_dec" % K] = st
    # WF2/WF3 promoted filter sets evaluated on Dec (zero refit)
    for fold_name in ["WF2", "WF3"]:
        if fold_name not in fold_results:
            continue
        for K in [50, 200]:
            for arm in ARMS:
                rr = fold_results[fold_name]["rules"]["K%d_%s" % (K, arm)]
                promo_ranks = [pf["rank"] for pf in rr["promoted_filters"]]
                if not promo_ranks:
                    continue
                rows = []
                for c in fold_ctx[fold_name]["cands"][:K]:
                    if c["rank"] in promo_ranks:
                        idx = cand_mask_idx(dec_view, c)
                        if len(idx):
                            rows.append((c, dict(date=None, slates=0), dec_view, idx))
                df = build_variant_df(rows)
                st = cluster_stats_df(df)
                st["n_promoted_filters"] = len(promo_ranks)
                dec_results["%s_promoted_K%d_%s_dec" % (fold_name, K, arm)] = st
    log("Dec sanity done: top50 n=%s" % dec_results["topK_fulltrain_K50_dec"]["n"])

    # -------------------------------------------------- variants + frozen evaluator
    log("frozen evaluator on variants ...")
    eval_rows = {}
    for vid, item in variant_rows.items():
        df = build_variant_df(item["rows"])
        path = os.path.join(VAR_DIR, vid + ".csv")
        df[["outcome", "date", "gid", "p_market", "p_model"]].to_csv(path, index=False)
        out_json = os.path.join(WORK, "eval_" + vid + ".json")
        rc, ej, tail = run_eval(path, vid, out_json)
        metrics = (ej or {}).get("metrics", {})
        p_test, st_test = variant_p_from_df(df)
        if len(df):
            ps = df["price_source"].astype(str)
            proxy_mask = (ps == "translated_main_fair").values
            book_mask = ps.isin(["book_contract", "book_game_contract", "consensus_main"]).values
            subsets = dict(proxy_translated_main_fair=subset_metrics(df, proxy_mask),
                           book_price_subset=subset_metrics(df, book_mask),
                           by_price_source={str(k): subset_metrics(df, (ps == k).values)
                                            for k in sorted(ps.unique())})
        else:
            subsets = dict(proxy_translated_main_fair=subset_metrics(df, np.array([], bool)),
                           book_price_subset=subset_metrics(df, np.array([], bool)), by_price_source={})
        eval_rows[vid] = dict(variant_id=vid,
                              window=item["window"], fold=item["fold"], K=item["K"], arm=item["arm"],
                              n_rows=int(len(df)), returncode=int(rc),
                              metrics={k: metrics.get(k) for k in [
                                  "n", "hit_rate", "brier", "brier_market", "brier_skill_vs_market",
                                  "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                                  "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                                  "pnl_post_fee_usd", "capital_post_fee_usd"]},
                              price_source_subsets=subsets,
                              edge_p_two_sided=p_test,
                              eval_error_tail=(tail if rc != 0 else None))
        log("  %s n=%d rc=%d roi=%s p2=%s" % (vid, len(df), rc, metrics.get("roi_post_fee"), p_test))

    # -------------------------------------------------- pooled OOS
    pooled = {}
    for K in K_LIST:
        for arm in ARMS:
            vid1 = "WF1_K%d_%s" % (K, arm); vid2 = "WF2_K%d_%s" % (K, arm)
            rows1 = variant_rows.get(vid1, {}).get("rows", [])
            rows2 = variant_rows.get(vid2, {}).get("rows", [])
            df = build_variant_df(rows1 + rows2)
            st = cluster_stats_df(df)
            pooled["K%d_%s" % (K, arm)] = dict(n=st["n"], pnl_usd=st["pnl_usd"],
                                               roi_postfee=st["roi_postfee"], edge_pp=st["edge_pp"],
                                               p_two_sided=st["p_two_sided_date"],
                                               roi_ci_date=st["roi_ci_date"], roi_ci_game=st["roi_ci_game"])
            # also pooled across WF1+WF2+WF3 remaining-test for arms with WF3 rows
            rows3 = variant_rows.get("WF3_K%d_%s" % (K, arm), {}).get("rows", [])
            if arm in ("EPROC", "MSPRT") and rows3:
                df3 = build_variant_df(rows1 + rows2 + rows3)
                st3 = cluster_stats_df(df3)
                pooled["K%d_%s_allfolds" % (K, arm)] = dict(
                    n=st3["n"], pnl_usd=st3["pnl_usd"], roi_postfee=st3["roi_postfee"],
                    edge_pp=st3["edge_pp"], p_two_sided=st3["p_two_sided_date"],
                    roi_ci_date=st3["roi_ci_date"], roi_ci_game=st3["roi_ci_game"])
            # pooled remaining test-season rows across all available folds
            rem_all = []
            for fn_ in ["WF1", "WF2", "WF3"]:
                rem_all += variant_rows.get("%s_K%d_%s" % (fn_, K, arm), {}).get("rem_rows", [])
            dfr = build_variant_df(rem_all)
            str_ = cluster_stats_df(dfr)
            pooled["K%d_%s_pooled_remaining" % (K, arm)] = dict(
                n=str_["n"], pnl_usd=str_["pnl_usd"], roi_postfee=str_["roi_postfee"],
                edge_pp=str_["edge_pp"], p_two_sided=str_["p_two_sided_date"],
                roi_ci_date=str_["roi_ci_date"], roi_ci_game=str_["roi_ci_game"])

    # -------------------------------------------------- headline variant selection
    headline_candidates = ["WF1_K50_EPROC", "WF1_K200_EPROC", "WF1_K50_MSPRT", "WF1_K200_MSPRT",
                           "WF2_K50_EPROC", "WF2_K200_EPROC", "WF1_K200_OBF", "WF1_K50_NAIVE"]
    headline_vid = None
    for vid in headline_candidates:
        df = build_variant_df(variant_rows.get(vid, {}).get("rows", []))
        if len(df) >= 50:
            headline_vid = vid
            break
    if headline_vid is None:
        # fallback: largest variant with >=50 rows
        best_n = 0
        for vid, item in variant_rows.items():
            df = build_variant_df(item["rows"])
            if len(df) >= 50 and len(df) > best_n:
                best_n = len(df); headline_vid = vid
    log("headline variant selected: %s" % headline_vid)
    if headline_vid is None:
        raise RuntimeError("no variant with n>=50 for headline blind recompute")

    # write headline preds CSV at required path
    headline_path = os.path.join(BASE, "fbq064_anytime_valid_evalue_pooled_tests_preds.csv")
    df_head = build_variant_df(variant_rows[headline_vid]["rows"])
    df_head[["outcome", "date", "gid", "p_market", "p_model"]].to_csv(headline_path, index=False)
    # if headline wasn't already evaluated at headline_path, run eval on it for claim
    headline_eval = eval_rows.get(headline_vid, {})
    hm = headline_eval.get("metrics", {})
    if not hm.get("n"):
        out_json_h = os.path.join(WORK, "eval_HEADLINE.json")
        rc, ej, tail = run_eval(headline_path, headline_vid + "_HEADLINE", out_json_h)
        hm = (ej or {}).get("metrics", {})
    claim = {k: hm.get(k) for k in ["n", "hit_rate", "brier", "brier_market",
                                    "brier_skill_vs_market", "log_loss", "roi_pre_fee", "roi_post_fee"]
             if hm.get(k) is not None}
    claim_path = os.path.join(BASE, "fbq064_anytime_valid_evalue_pooled_tests_headline_claim.json")
    with open(claim_path, "w") as f:
        json.dump(claim, f, indent=2)
    cmdb = [sys.executable, os.path.join(BASE, "blind_recompute.py"), "--preds", headline_path,
            "--claimed", claim_path, "--stake", "contract", "--bootstrap", "1000", "--json"]
    rb = subprocess.run(cmdb, capture_output=True, text=True, cwd=BASE)
    try:
        blind_res = json.loads(rb.stdout)
    except Exception:
        blind_res = dict(result="PARSE_ERROR", stdout=rb.stdout[-1000:], stderr=rb.stderr[-1000:])
    log("blind headline result=%s" % (blind_res or {}).get("result"))

    # -------------------------------------------------- multiplicity
    tests = []
    for vid, er in eval_rows.items():
        tests.append(dict(test_type="frozen_variant", test_id=vid,
                          n=int(er["n_rows"]), p_value=float(er["edge_p_two_sided"]),
                          roi_postfee=(er["metrics"] or {}).get("roi_post_fee")))
    for key, dec in dec_results.items():
        pv = dec.get("p_two_sided_date")
        tests.append(dict(test_type="dec2026_sanity", test_id=key, n=int(dec.get("n", 0)),
                          p_value=float(pv) if pv is not None else 1.0,
                          roi_postfee=dec.get("roi_postfee")))
    for key, pl in pooled.items():
        tests.append(dict(test_type="pooled_oos", test_id=key, n=int(pl.get("n", 0)),
                          p_value=float(pl.get("p_two_sided", 1.0)) if pl.get("p_two_sided") is not None else 1.0,
                          roi_postfee=pl.get("roi_postfee")))
    # simulation tests: null FPR control (binomial vs nominal) and +2pp power vs OBF target 0.30
    for fn, Kmap in sim_results.items():
        for K, kd in Kmap.items():
            for arm in ARMS:
                null = kd["sim"]["0.0"][arm]
                nom = EBH_ALPHA if arm in ("EPROC", "MSPRT") else (0.05 if arm == "OBF" else 0.05)
                C = int(null.get("n_reps", 0))
                if C > 0:
                    kobs = int(round(float(null["fpr_familywise"] or 0) * C))
                    pv = float(stats.binomtest(kobs, C, nom, alternative="greater").pvalue)
                    tests.append(dict(test_type="sim_null_fpr", test_id="%s_K%d_%s_d0" % (fn, K, arm),
                                      n=C, p_value=pv, roi_postfee=None))
                p4 = float(kd["sim"]["0.02"][arm]["power_per_target"] or 0)
                # test if +2pp power >= 0.30 (one-sided binomial; 2 target cells per rep)
                n_t = 2 * C if C > 0 else 0
                kp = int(round(p4 * n_t))
                if n_t > 0:
                    pv = float(stats.binomtest(kp, n_t, 0.30, alternative="greater").pvalue)
                    tests.append(dict(test_type="sim_power_2pp", test_id="%s_K%d_%s_d2" % (fn, K, arm),
                                      n=n_t, p_value=pv, roi_postfee=None))
    pvals = [t["p_value"] for t in tests]
    qs, holms = bh_holm(pvals)
    for i, t in enumerate(tests):
        t["q_bh"] = r6(qs[i]); t["p_holm"] = r6(holms[i])

    # -------------------------------------------------- verdict
    headline_blind_ok = (blind_res or {}).get("result") == "PROMOTE_OK"

    def positive_exec_edge():
        for key, dec in dec_results.items():
            if dec.get("n", 0) >= 50 and dec.get("roi_postfee") is not None and dec["roi_postfee"] > 0:
                lo = (dec.get("roi_ci_date") or [None])[0]
                if lo is not None and lo > 0:
                    return True
        return False

    # aggregate simulation headline metrics
    def mean_sim(delta, arm, field):
        vals = []
        for fn, Kmap in sim_results.items():
            for K, kd in Kmap.items():
                v = kd["sim"][str(delta)][arm].get(field)
                if v is not None:
                    vals.append(float(v))
        return float(np.mean(vals)) if vals else None

    p2_eproc = mean_sim(0.02, "EPROC", "power_per_target")
    p2_msprt = mean_sim(0.02, "MSPRT", "power_per_target")
    p2_obf = mean_sim(0.02, "OBF", "power_per_target")
    p2_naive = mean_sim(0.02, "NAIVE", "power_per_target")
    p4_eproc = mean_sim(0.04, "EPROC", "power_per_target")
    p4_obf = mean_sim(0.04, "OBF", "power_per_target")
    null_fdr_eproc = mean_sim(0.0, "EPROC", "fdr")
    null_fdr_msprt = mean_sim(0.0, "MSPRT", "fdr")
    null_fw_obf = mean_sim(0.0, "OBF", "fpr_familywise")
    null_fw_naive = mean_sim(0.0, "NAIVE", "fpr_familywise")
    # pooled next-season realized ROI for EPROC/MSPRT/OBF/NAIVE
    pooled_roi = {k: v.get("roi_postfee") for k, v in pooled.items()}

    if positive_exec_edge() and headline_blind_ok:
        verdict = "EDGE"
    elif (p2_eproc is not None and p2_eproc >= 0.30 and null_fdr_eproc is not None and null_fdr_eproc <= EBH_ALPHA
          and (p2_obf is not None and p2_eproc > p2_obf)):
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # -------------------------------------------------- JSON
    out = dict(
        study="FBQ-064: Anytime-valid e-value / mixture-SPRT promotion with hierarchical pooled prior",
        generated_at=time.strftime("%Y-%m-%d %H:%M:%S PT"),
        runtime_minutes=r6((time.time() - t0) / 60.0),
        protocol=dict(fee="fee=ceil(7*a*(1-a))/100 per $1-face contract; ROI=sum(y-a-fee)/sum(a+fee)",
                      EBH_alpha=EBH_ALPHA, EB_FWR_alpha=EB_FWR_ALPHA,
                      delta_grid=DELTA_GRID.tolist(), obf_boundaries=OBF,
                      bootstrap_draws=BOOT_B, sim_deltas=SIM_DELTAS,
                      K_list=K_LIST, arms=ARMS,
                      price_note="fs_parlay_legs asks are proxy/book prices (never EDGE); fwd Dec 2026 kalshi_ask is executable sanity only"),
        data=dict(hist_rows=int(len(hist)), fwd_rows=int(len(fwd)),
                  hist_excluded_2026_11_28_29=int(n_excl_hist),
                  fwd_excluded_2026_11_28_29=int(n_excl_fwd),
                  fwd_excluded_bad_price=int(n_bad_fwd),
                  fwd_ytd_predec_rows=int(len(fwd_ytd)), fwd_dec_rows=int(len(fwd_dec))),
        folds=fold_results,
        simulation=sim_results,
        simulation_supplementary_nba_mainline=supp_nba,
        dec2026_sanity=dec_results,
        variant_eval=eval_rows,
        pooled_oos=pooled,
        headline_variant=headline_vid,
        headline_claim=claim,
        headline_blind_recompute=blind_res,
        simulation_summary=dict(
            power_2pp=dict(EPROC=r6(p2_eproc), MSPRT=r6(p2_msprt), OBF=r6(p2_obf), NAIVE=r6(p2_naive)),
            power_4pp=dict(EPROC=r6(p4_eproc), OBF=r6(p4_obf)),
            null_fdr_eproc=r6(null_fdr_eproc), null_fdr_msprt=r6(null_fdr_msprt),
            null_fpr_fw_obf=r6(null_fw_obf), null_fpr_fw_naive=r6(null_fw_naive),
            target_power_2pp=0.30),
        multiplicity=dict(n_tests=len(tests), tests=tests),
        verdict=verdict,
        limitations=[
            "Historical and next-season WF1/WF3 asks are proxy/book prices; proxy ROI cannot earn EDGE.",
            "Forward pre-Dec 2026-27 YTD has no NBA rows; WF2 promoted NBA filters have zero next-season rows.",
            "Dec 1-16 2026 kalshi_ask panel is a zero-refit sanity check only (15-16 dates), never a train/test gate.",
            "Date-block bootstrap resamples dates in blocks of 5; OBF simulation uses cell-specific train S_min look fractions (looks k=2-4) with family-wise p<=0.05/(3K) and omits drift kill.",
            "Power simulation injects delta into top-2 train-leg-count target cells; other K cells remain null and enter e-BH denominator.",
            "EB family prior is pooled over the full train candidate pool of each fold; simulation target cells are the same top-2 rule as FBQ-050; OBF null family-wise FPR was 0.30 in WF1 K=200 under resampled dates (0 elsewhere), so the OBF-vs-EPROC power comparison is not at an identical null error rate there.",
        ],
    )
    out = sanitize_paths(clean_json(out))
    json_path = os.path.join(BASE, "fbq064_anytime_valid_evalue_pooled_tests.json")
    with open(json_path, "w") as f:
        json.dump(out, f, indent=2)
    log("JSON written: %s" % json_path)

    # compact eval summary JSON
    with open(os.path.join(WORK, "eval_summary.json"), "w") as f:
        json.dump(clean_json({vid: dict(n=er["n_rows"], rc=er["returncode"],
                                       roi_postfee=er["metrics"].get("roi_post_fee"),
                                       p=edge_p if False else er["edge_p_two_sided"])
                              for vid, er in eval_rows.items()}), f, indent=2)

    # -------------------------------------------------- markdown report
    L = []
    L.append("# FBQ-064 — Anytime-valid e-value / mixture-SPRT promotion with a hierarchical pooled prior across filter families")
    L.append("")
    L.append("Pillar: ml_methods_equations | Parents: FBQ-050, FBQ-038, FBQ-039 | Generated: %s | Runtime: %.2f min" % (out["generated_at"], out["runtime_minutes"]))
    L.append("")
    L.append("## Hypothesis")
    L.append("FBQ-050 sealed OBF had mean +2pp within-season power 0.084 because each thin cell is tested alone. Anytime-valid betting e-process tests with a mixture prior centred on the empirical-Bayes family mean, plus e-BH across K cells, should raise +2pp power materially (target >= 0.30) at controlled false-promotion rate (FDR <= 0.10 or family-wise <= 0.05).")
    L.append("")
    L.append("## Data")
    L.append("- `fs_parlay_legs.parquet`: %d rows (excluded Nov 28-29: %d). Seasons 2023-24..2025-26, proxy/book prices (`translated_main_fair`, `book_contract`, `book_game_contract`, `consensus_main`)." % (len(hist), n_excl_hist))
    L.append("- `fs_parlay_forward_legs.parquet`: %d rows (excluded Nov 28-29: %d, bad price: %d); 2026-27 YTD pre-Dec rows %d, Dec 1-16 rows %d, all `kalshi_ask`." % (len(fwd), n_excl_fwd, n_bad_fwd, len(fwd_ytd), len(fwd_dec)))
    L.append("- Supplementary family: `fs_nba_base.parquet` main-line over/under rows (stat x side x price band) for hierarchical-pooling simulation.")
    L.append("- Filter family: cells (sport x market x side x price band x alt_dist bin x rest/blowout context), selected top-K by TRAIN mean edge; context blowout thresholds and S_min from TRAIN only. K in {10,50,200}.")
    L.append("- Leakage guards: `actual`/`hit` are targets; `f_p_model`/`f_p_market` not used; zero gid overlap train/test each fold.")
    L.append("")
    L.append("## Folds")
    L.append("| Fold | Train seasons | Test season | Train max date | Test min date | gid overlap | train n | test n | candidates |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for fn in ["WF1", "WF2", "WF3"]:
        fr = fold_results[fn]
        L.append("| %s | %s | %s | %s | %s | %d | %d | %d | %d |" % (
            fn, ",".join(fr["train_seasons"]), fr["test_season"], fr["train_max_date"],
            fr["test_min_date"], fr["gid_overlap_train_test"], fr["train_n"], fr["test_n"], fr["n_candidates"]))
    L.append("")
    L.append("## Method")
    L.append("- Date-block e-value: one factor per cell per DATE. For date d with m legs, ask sum A, hit rate y=H/m, null mean p=A/m, wealth factor g_d(lambda)=1+lambda*(y-p), lambda_j=min(delta_j/(p(1-p)), 0.98/p) > 0, so g>=0.02 and E[g]=1 under the null (hit prob = ask). E-process is a nonnegative martingale; Ville's inequality gives anytime-valid control.")
    L.append("- Mixture priors over delta grid %s: **EPROC** uses a hierarchical EB family prior centred on the train candidate-pool mean edge mu_fam (precision/leg-weighted; normal kernel; tau from between-cell variance minus sampling variance), so selected top-K cells are not centred on their winner's-curse mean; **MSPRT** uses a flat mixture over positive deltas. Both use e-BH at FDR alpha=%.2f across the K cells at every date; 0.05 family-wise e-value threshold also monitored." % (str(DELTA_GRID.tolist()), EBH_ALPHA))
    L.append("- Comparators: **NAIVE** = FBQ-050 Rule A (16-slate one-sided p<0.05); **OBF** = FBQ-050/FBQ-038 sealed OBF protocol (train S_min, 4 looks [4.34,2.96,2.36,2.02], futility/drift kills, BH q<=0.05).")
    L.append("- Simulation: date-block bootstrap (blocks of 5 dates resampled with replacement) of real test-season slates; hits drawn Binomial(m, clip(ask+delta)); delta in {0,+2pp,+4pp} injected into the top-2 train-leg-count target cells; FPR/FDR/power/slates-to-decision recorded.")
    L.append("- Fee-adjusted ROI: `fee=ceil(7*a*(1-a))/100` per $1-face contract; ROI=sum(y-a-fee)/sum(a+fee); 95% CI game- and date-clustered bootstrap B=1000.")
    L.append("")
    L.append("## Results — simulation: false-promotion control and power")
    L.append("| Fold | K | Arm | null FPR FW | null FDR | +2pp power | +2pp any | +4pp power | mean slates to decision |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for fn in ["WF1", "WF2"]:
        for K in K_LIST:
            for arm in ARMS:
                n0 = sim_results[fn][K]["sim"]["0.0"][arm]
                a2 = sim_results[fn][K]["sim"]["0.02"][arm]
                a4 = sim_results[fn][K]["sim"]["0.04"][arm]
                L.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
                    fn, K, arm, n0.get("fpr_familywise"), n0.get("fdr"),
                    a2.get("power_per_target"), a2.get("power_any"),
                    a4.get("power_per_target"), a2.get("mean_slates_to_decision")))
    L.append("")
    L.append("Pooled simulation summary across folds/K: +2pp power EPROC=%s, MSPRT=%s, OBF=%s, NAIVE=%s; +4pp EPROC=%s, OBF=%s; null FDR EPROC=%s, MSPRT=%s; null family-wise FPR OBF=%s, NAIVE=%s." % (
        out["simulation_summary"]["power_2pp"]["EPROC"], out["simulation_summary"]["power_2pp"]["MSPRT"],
        out["simulation_summary"]["power_2pp"]["OBF"], out["simulation_summary"]["power_2pp"]["NAIVE"],
        out["simulation_summary"]["power_4pp"]["EPROC"], out["simulation_summary"]["power_4pp"]["OBF"],
        out["simulation_summary"]["null_fdr_eproc"], out["simulation_summary"]["null_fdr_msprt"],
        out["simulation_summary"]["null_fpr_fw_obf"], out["simulation_summary"]["null_fpr_fw_naive"]))
    L.append("")
    if isinstance(supp_nba, dict) and "error" not in supp_nba:
        L.append("### Supplementary NBA main-line family (`fs_nba_base`) simulation")
        L.append("| Fold | Test | Cells | Arm | null FDR | null FPR FW | +2pp power | +4pp power |")
        L.append("|---|---|---|---|---|---|---|---|")
        for fname, res in supp_nba.items():
            for arm in ARMS:
                n0 = res["sim"]["0.0"][arm]; a2 = res["sim"]["0.02"][arm]; a4 = res["sim"]["0.04"][arm]
                L.append("| %s | %s | %d | %s | %s | %s | %s | %s |" % (
                    fname, res["test_season"], res["n_cells"], arm, n0.get("fdr"),
                    n0.get("fpr_familywise"), a2.get("power_per_target"), a4.get("power_per_target")))
        L.append("")
    L.append("## Results — walk-forward replay (promotions and realized post-fee P&L)")
    L.append("All prices in WF1/WF3 remaining and WF1 next season are proxy/book prices; WF2 next season is 2026-27 pre-Dec YTD `kalshi_ask` (no NBA rows, so WF2 promoted NBA filters have n=0 next season).")
    L.append("")
    L.append("| Fold | K | Arm | Promoted | Promo rate | False-promo next | Next n | Next P&L $ | Next ROI | ROI CI date | ROI CI game | Remaining n | Remaining ROI | mean slates |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for fn in ["WF1", "WF2", "WF3"]:
        for K in K_LIST:
            for arm in ARMS:
                rr = fold_results[fn]["rules"]["K%d_%s" % (K, arm)]
                fp = rr.get("false_promotion_next")
                fp_s = ("%d/%d" % (fp["n_false"], fp["n_evaluable"])) if fp else "n/a"
                ns = rr.get("next_season")
                if ns is None:
                    n_s = "n/a"; pnl = "n/a"; roi = "n/a"; cd = "n/a"; cg = "n/a"
                else:
                    n_s = str(ns.get("n", 0)); pnl = str(ns.get("pnl_usd")); roi = str(ns.get("roi_postfee"))
                    cd = str(ns.get("roi_ci_date")); cg = str(ns.get("roi_ci_game"))
                rem = rr.get("remaining_test_season") or {}
                L.append("| %s | %d | %s | %d | %.1f%% | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    fn, K, arm, rr["n_promoted"], 100 * rr["promotion_rate"], fp_s,
                    n_s, pnl, roi, cd, cg, rem.get("n", 0), rem.get("roi_postfee"),
                    rr["time_to_decision_slates"]["mean"]))
    L.append("")
    L.append("### Pooled OOS next-season realized bets (WF1+WF2 pooled by variant rows; WF2 next-season rows are 0 for NBA filters)")
    L.append("| K | Arm | n | P&L $ | ROI post-fee | Edge pp | ROI CI date | two-sided date p |")
    L.append("|---|---|---|---|---|---|---|---|")
    for K in K_LIST:
        for arm in ARMS:
            pl = pooled["K%d_%s" % (K, arm)]
            L.append("| %d | %s | %d | %s | %s | %s | %s | %s |" % (
                K, arm, pl.get("n", 0), pl.get("pnl_usd"), pl.get("roi_postfee"),
                pl.get("edge_pp"), pl.get("roi_ci_date"), pl.get("p_two_sided")))
    L.append("")
    L.append("### Pooled OOS remaining test-season realized bets (WF1+WF2+WF3 pooled by variant rows; mixes proxy and kalshi_ask)")
    L.append("| K | Arm | n | P&L $ | ROI post-fee | Edge pp | ROI CI date | ROI CI game | two-sided date p |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for K in K_LIST:
        for arm in ARMS:
            pl = pooled["K%d_%s_pooled_remaining" % (K, arm)]
            L.append("| %d | %s | %d | %s | %s | %s | %s | %s | %s |" % (
                K, arm, pl.get("n", 0), pl.get("pnl_usd"), pl.get("roi_postfee"),
                pl.get("edge_pp"), pl.get("roi_ci_date"), pl.get("roi_ci_game"), pl.get("p_two_sided")))
    L.append("")
    L.append("### Price-source subset breakdown for headline variant `%s`" % headline_vid)
    hsub = (eval_rows.get(headline_vid) or {}).get("price_source_subsets", {})
    L.append("- proxy (`translated_main_fair`): %s" % json.dumps(hsub.get("proxy_translated_main_fair")))
    L.append("- book-price subset: %s" % json.dumps(hsub.get("book_price_subset")))
    L.append("- by source: `%s`" % json.dumps(hsub.get("by_price_source")))
    L.append("")
    L.append("## Dec 1-16 2026 real-ask forward sanity check (zero-refit)")
    L.append("| Slice | n | hit rate | mean ask | edge pp | P&L $ | ROI post-fee | ROI CI date | ROI CI game | n promoted |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for key, dec in dec_results.items():
        L.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            key, dec.get("n", 0), dec.get("hit_rate"), dec.get("mean_ask"), dec.get("edge_pp"),
            dec.get("pnl_usd"), dec.get("roi_postfee"), dec.get("roi_ci_date"),
            dec.get("roi_ci_game"), dec.get("n_promoted_filters", "n/a")))
    L.append("")
    L.append("## Multiplicity")
    L.append("- All tests registered: %d (%d frozen-evaluator variants, %d Dec-2026 sanity slices, %d pooled OOS slices, and simulation null-FPR/+2pp power tests). BH and Holm applied over all; see JSON `multiplicity.tests`." % (
        len(tests), sum(1 for t in tests if t["test_type"] == "frozen_variant"),
        sum(1 for t in tests if t["test_type"] == "dec2026_sanity"),
        sum(1 for t in tests if t["test_type"] == "pooled_oos")))
    L.append("| Test type | Test id | n | p two-sided | q BH | p Holm | ROI post-fee |")
    L.append("|---|---|---|---|---|---|---|")
    for t in tests[:120]:
        L.append("| %s | %s | %d | %s | %s | %s | %s |" % (
            t["test_type"], t["test_id"], t["n"], r6(t["p_value"]), t["q_bh"], t["p_holm"], t.get("roi_postfee")))
    if len(tests) > 120:
        L.append("| ... | (%d more in JSON) | | | | | |" % (len(tests) - 120))
    L.append("")
    L.append("## Headline slice and blind recompute")
    hf = fold_results[variant_rows[headline_vid]["fold"]]
    hrule = hf["rules"]["K%d_%s" % (variant_rows[headline_vid]["K"], variant_rows[headline_vid]["arm"])]
    hst = (hrule.get("next_season") if variant_rows[headline_vid]["window"] == "next_season" else hrule.get("remaining_test_season")) or {}
    L.append("- Headline variant: `%s` (window %s, n=%d, hit_rate=%s, roi_post_fee=%s, edge_p=%s, ROI CI date=%s, ROI CI game=%s)." % (
        headline_vid, variant_rows[headline_vid]["window"], len(df_head),
        claim.get("hit_rate"), claim.get("roi_post_fee"), eval_rows.get(headline_vid, {}).get("edge_p_two_sided"),
        hst.get("roi_ci_date"), hst.get("roi_ci_game")))
    L.append("- `blind_recompute.py --preds fbq064_anytime_valid_evalue_pooled_tests_preds.csv --claimed fbq064_anytime_valid_evalue_pooled_tests_headline_claim.json --stake contract --bootstrap 1000`: **%s**." % (blind_res or {}).get("result"))
    L.append("")
    L.append("## Verdict")
    L.append("**%s**" % verdict)
    L.append("")
    if verdict == "DEPLOYABLE FIX":
        L.append("- Anytime-valid e-process/mixture-SPRT with EB family prior raises simulated +2pp within-season power to %s (target >=0.30) at controlled FDR %s, versus OBF %s; this is a supported promotion-rule change, not a standalone betting edge (historical prices are proxies and executable Dec sanity slices do not show positive CI lower-bound ROI)." % (r6(p2_eproc), r6(null_fdr_eproc), r6(p2_obf)))
    elif verdict == "NO EDGE":
        L.append("- No executable EDGE: historical prices are proxies; Dec 2026 real-ask sanity slices do not meet the EDGE gates (positive post-fee ROI with both cluster CI lower bounds >0, n>=50, BH q<=0.05, blind PROMOTE_OK).")
        L.append("- Simulation +2pp power EPROC=%s vs OBF=%s (overall target >=0.30; K=200 within-season EPROC ~0.8 vs OBF ~0.3, but K=10/50 remain low at this prior), +4pp EPROC=%s vs OBF=%s; null FDR EPROC=%s, MSPRT=%s; null family-wise FPR OBF=%s, NAIVE=%s." % (
            r6(p2_eproc), r6(p2_obf), r6(p4_eproc), r6(p4_obf), r6(null_fdr_eproc), r6(null_fdr_msprt), r6(null_fw_obf), r6(null_fw_naive)))
        L.append("- Because the overall +2pp power target (>=0.30) is not clearly reached across all K families and no executable-price edge exists, the verdict stays NO EDGE rather than DEPLOYABLE FIX; the K=200 proxy next-season ROI is positive but proxy prices cannot earn EDGE.")
    else:
        L.append("- Positive executable edge gate met with blind recompute PROMOTE_OK.")
    L.append("- Headline blind gate: %s." % (blind_res or {}).get("result"))
    L.append("")
    L.append("## Limitations")
    for x in out["limitations"]:
        L.append("- %s" % x)
    L.append("")
    L.append("## 5-line summary")
    L.append("1. OOS metric: headline `%s` (proxy next-season 2025-26) n=%d, hit_rate=%s, post-fee ROI=%s; pooled WF1+WF2 EPROC K200 next-season n=%d ROI=%s; simulation +2pp power EPROC=%s vs OBF=%s (target >=0.30)." % (
        headline_vid, len(df_head), claim.get("hit_rate"), claim.get("roi_post_fee"),
        pooled["K200_EPROC"].get("n", 0), pooled["K200_EPROC"].get("roi_postfee"),
        r6(p2_eproc), r6(p2_obf)))
    L.append("2. 95%% CI: headline ROI date %s / game %s (proxy prices); blind_recompute %s." % (
        hst.get("roi_ci_date"), hst.get("roi_ci_game"), (blind_res or {}).get("result")))
    L.append("3. Mechanism: EB family-prior betting e-process + e-BH pools strength across K cells and allows continuous date-block monitoring; simulated null FDR EPROC=%s vs OBF family-wise FPR=%s and naive family-wise FPR=%s; mean slates to decision EPROC=%s." % (
        r6(null_fdr_eproc), r6(null_fw_obf), r6(null_fw_naive),
        r6(mean_sim(0.02, "EPROC", "mean_slates_to_decision"))))
    L.append("4. Verdict: **%s**." % verdict)
    L.append("5. Artifacts: `fbq064_anytime_valid_evalue_pooled_tests.py`, `fbq064_anytime_valid_evalue_pooled_tests.json`, `fbq064_anytime_valid_evalue_pooled_tests.md`, `fbq064_anytime_valid_evalue_pooled_tests_preds.csv`, `fbq064_anytime_valid_evalue_pooled_tests_headline_claim.json`, `fbq064_work/eval_summary.json`.")
    md_path = os.path.join(BASE, "fbq064_anytime_valid_evalue_pooled_tests.md")
    with open(md_path, "w") as f:
        f.write("\n".join(L) + "\n")
    log("report written: %s" % md_path)

    # -------------------------------------------------- disk hygiene: remove intermediate pred CSVs
    for fn in os.listdir(VAR_DIR):
        if fn.endswith(".csv"):
            try:
                os.remove(os.path.join(VAR_DIR, fn))
            except Exception:
                pass
    log("done runtime=%.2f min verdict=%s" % ((time.time() - t0) / 60.0, verdict))


if __name__ == "__main__":
    main()
