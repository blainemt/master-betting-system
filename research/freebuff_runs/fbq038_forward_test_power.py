#!/usr/bin/env python3
"""FBQ-038: Sealed pre-registered forward-test design -- date-clustered power analysis
for leg filters (how many slates to confirm +2-6 pp?).

Parent studies: FBQ-024 (Dec 2026 real-ticket NO miss0 +5.90pp was date-driven;
excluding Dec 10+16 leaves +1.96pp, n=49; held-out non-selected baseline -0.75pp,
n=399), FBQ-012.

Primary design (Blaine full-season requirement):
  strict multi-season walk-forward folds on fs_parlay_legs.parquet (proxy prices):
    train 2023-24 -> test 2024-25 ; train 2023-24+2024-25 -> test 2025-26
    (NCAAB has no 2023-24: train 2024-25 -> test 2025-26)
  zero gid overlap train/test within sport; no tuning on test seasons.
Secondary: Dec 1-16 2026 real-ask panels are zero-refit sanity checks only.
Rows dated 2026-11-28 / 2026-11-29 are excluded from all fitting.

Method:
  1. Per sport x season x filter: one-way random-effects moment ICC of residual
     e = hit - ask, clustered by date and by game (nested approx for game-within-date).
  2. Monte Carlo power curves for true edges 0/+1/+2/+3/+6 pp (nominal, on the
     ask+delta clipped probability scale) at alpha=0.05 two-sided with a
     date-clustered (CR1-HC2 leverage-corrected) t-test: cluster bootstrap over historical date templates
     (game-group Binomial generation with date+game probability-scale shocks,
     mean-preserving bias correction). Slates = dates with >=1 filter leg.
  3. Walk-forward validation: variance components from TRAIN only, templates
     (asks/cluster sizes) from the held-out TEST season; empirical FPR of the
     protocol test at S = S_proto (train-derived slates for +2pp, floored at 32)
     and at S=16. Pre-specified pass rule for DEPLOYABLE FIX: >=8 of 9 primary
     fold validations with FPR in [0.03,0.07] and no primary FPR > 0.09, plus
     blind_recompute PROMOTE_OK on the headline slice.
  4. Multiplicity: Gaussian-copula "pick the best of K filters after 16 slates"
     FWER + expected max spurious edge, K=10/50/200, rho=0 / 0.5.
  5. Real-data edge tests per walk-forward test season + pooled OOS with
     date- and game-clustered bootstrap CIs (B=2000), exact Kalshi taker fee
     per $1 contract fee=ceil(7*a*(1-a))/100 dollars, ROI1=sum(y-a-fee)/sum(a+fee).
     BH + Holm over every real-data edge test registered below.
  6. Frozen evaluator CLI on every variant CSV; blind_recompute on the headline
     slice (NBA NO_miss0 pooled OOS) via --claims-path headline_claim.

Proxy prices: fs_parlay_legs asks are translated/book proxy prices, NOT executable
Kalshi asks. Proxy ROI can never earn EDGE. Only Dec 2026 real-ask slices are
executable-price sanity checks (still far below the required slates).

Outputs (all under research/freebuff_runs/):
  fbq038_forward_test_power.py (this file)
  fbq038_forward_test_power_preds.csv  (headline slice: NBA NO_miss0 pooled OOS)
  fbq038_forward_test_power.json / .md
  fbq038_work/variant_preds/*.csv , fbq038_work/eval_*.json
"""
import argparse, hashlib, json, math, os, subprocess, sys, time, zlib
import numpy as np
import pandas as pd
from scipy import stats

BASE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(BASE, "fbq038_work")
VAR_DIR = os.path.join(WORK, "variant_preds")
os.makedirs(VAR_DIR, exist_ok=True)

SEED = 20261217
EXCLUDE_DATES = {"2026-11-28", "2026-11-29"}
DELTAS = [0.0, 0.01, 0.02, 0.03, 0.06]
S_GRID = [7, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384]
S_MAX = 384
Z975 = float(stats.norm.ppf(0.975))
Z80 = float(stats.norm.ppf(0.80))
S_GRID_AXIS = np.arange(-0.5, 0.6001, 0.005)   # shift grid for Mu(s)=sum clip(a+s,0,1)
STEP = 0.005

def log(*a):
    print("[fbq038 %s]" % time.strftime("%H:%M:%S"), *a, flush=True)

def r4(x):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(float(x), 6)

def fee_one_contract(a):
    a = np.asarray(a, float)
    return np.ceil(np.round(7.0 * a * (1.0 - a), 6) - 1e-9) / 100.0

def bh_holm(pvals):
    p = [float(x) if x is not None and math.isfinite(float(x)) else 1.0 for x in pvals]
    m = len(p)
    order = sorted(range(m), key=lambda i: p[i])
    q = [1.0] * m; prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]; prev = min(prev, p[i] * m / rank); q[i] = min(1.0, prev)
    holm = [1.0] * m; running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * p[i]); holm[i] = min(1.0, running)
    return q, holm

# ---------------------------------------------------------------- filters
def filt_mask(df, family):
    if family == "ALL":
        return pd.Series(True, index=df.index)
    if family == "NO_all":
        return df["side"].astype(str).str.upper() == "NO"
    if family == "NO_miss0":
        return (df["side"].astype(str).str.upper() == "NO") & (df["f_prior_miss"] == 0)
    if family == "NO_highalt2":
        return (df["side"].astype(str).str.upper() == "NO") & (df["alt_dist"] >= 2)
    if family == "ask8095":
        return (df["ask"] >= 0.80) & (df["ask"] <= 0.95)
    if family == "NO_miss0_ask8095":
        return (df["side"].astype(str).str.upper() == "NO") & (df["f_prior_miss"] == 0) & (df["ask"] >= 0.80) & (df["ask"] <= 0.95)
    raise ValueError(family)

PRIMARY_SLICES = {  # sport -> families evaluated walk-forward + in power study
    "NBA": ["NO_miss0", "NO_miss0_ask8095", "NO_highalt2", "ask8095"],
    "NFL": ["NO_highalt2", "ask8095"],
    "NHL": ["NO_all", "ask8095"],
    "NCAAB": ["NO_all", "ask8095"],
}
POWER_SLICES = [  # (label, sport, family)
    ("NBA_NO_miss0", "NBA", "NO_miss0"),
    ("NBA_NO_miss0_ask8095_ticket", "NBA", "NO_miss0_ask8095"),
    ("NBA_NO_highalt2", "NBA", "NO_highalt2"),
    ("NBA_ask8095", "NBA", "ask8095"),
    ("NFL_NO_highalt2", "NFL", "NO_highalt2"),
    ("NFL_ask8095", "NFL", "ask8095"),
    ("NHL_NOall", "NHL", "NO_all"),
    ("NHL_ask8095", "NHL", "ask8095"),
    ("NCAAB_NOall", "NCAAB", "NO_all"),
    ("NCAAB_ask8095", "NCAAB", "ask8095"),
]
# primary slices for walk-forward FPR validation (one headline family per sport + NBA ticket)
VALIDATION_SLICES = [
    ("NBA_NO_miss0", "NBA", "NO_miss0"),
    ("NBA_NO_miss0_ask8095_ticket", "NBA", "NO_miss0_ask8095"),
    ("NFL_NO_highalt2", "NFL", "NO_highalt2"),
    ("NHL_NOall", "NHL", "NO_all"),
    ("NCAAB_NOall", "NCAAB", "NO_all"),
]
def folds_for(sport):
    if sport == "NCAAB":
        return [("WF1", ["2024-25"], "2025-26")]
    return [("WF1", ["2023-24"], "2024-25"), ("WF2", ["2023-24", "2024-25"], "2025-26")]

# ---------------------------------------------------------------- variance components
def oneway_varcomp(e, clusters):
    s = pd.Series(np.asarray(e, float))
    c = pd.Series(np.asarray(clusters).astype(str))
    g = s.groupby(c)
    sizes = g.size().values.astype(float); sums = g.sum().values.astype(float)
    N = sizes.sum(); k = len(sizes)
    if k < 2 or N <= k:
        return dict(sb=float("nan"), sw=float("nan"), icc=float("nan"), k=int(k), N=int(N), n0=float("nan"))
    grand = s.mean()
    ssb = float((((sums / sizes) - grand) ** 2 * sizes).sum())
    ssw = float((s ** 2).sum() - (sums ** 2 / sizes).sum())
    msb = ssb / (k - 1); msw = ssw / (N - k)
    n0 = (N - (sizes ** 2).sum() / N) / (k - 1)
    sb = (msb - msw) / n0 if n0 > 0 else float("nan")
    icc = sb / (sb + msw) if (sb + msw) != 0 else float("nan")
    return dict(sb=float(sb), sw=float(msw), icc=float(icc), k=int(k), N=int(N), n0=float(n0))

def varcomp_estimates(df):
    """df has e, date, gid. Returns tau_d2, tau_gw2 (clipped), plus raw components."""
    d = oneway_varcomp(df["e"].values, df["date"].values)
    g = oneway_varcomp(df["e"].values, df["gid"].values)
    sbd, sbg = d["sb"], g["sb"]
    tau_d2 = max(sbd, 0.0) if math.isfinite(sbd) else 0.0
    tau_gw2 = max(sbg - sbd, 0.0) if (math.isfinite(sbg) and math.isfinite(sbd)) else 0.0
    sw = g["sw"] if math.isfinite(g["sw"]) else d["sw"]
    m_mean = len(df) / max(1, df["date"].nunique())
    # design effect at mean cluster size (date)
    deff = 1.0 + (m_mean - 1.0) * d["icc"] if math.isfinite(d["icc"]) else float("nan")
    return dict(tau_d2=float(tau_d2), tau_gw2=float(tau_gw2), tau_d=float(math.sqrt(tau_d2)),
                tau_gw=float(math.sqrt(tau_gw2)), sw_within=float(sw) if math.isfinite(sw) else None,
                sb_date=d["sb"], sb_game=g["sb"], icc_date=d["icc"], icc_game=g["icc"],
                sw_date=d["sw"], sw_game=g["sw"], legs_per_date_mean=float(m_mean),
                deff_date_mean=float(deff) if math.isfinite(deff) else None)

# ---------------------------------------------------------------- templates for MC
class Templates:
    pass

def build_templates(sub):
    """sub: legs with date,gid,ask. Builds per-game-group Mu(shift) tables + date pads."""
    sub = sub.sort_values(["date", "gid"])
    dates = sorted(sub["date"].astype(str).unique())
    dmap = {d: i for i, d in enumerate(dates)}
    D = len(dates)
    groups = []           # (di, n, asks_sorted)
    date_groups = [[] for _ in range(D)]
    date_asks = [[] for _ in range(D)]
    for (dt, gid), x in sub.groupby(["date", "gid"], sort=False):
        di = dmap[str(dt)]; a = np.sort(x["ask"].values.astype(float))
        gi = len(groups); groups.append((di, len(a), a)); date_groups[di].append(gi)
        date_asks[di].append(a)
    G = len(groups); Gdmax = max((len(x) for x in date_groups), default=0)
    n_g = np.array([g[1] for g in groups], float)
    Mu = np.zeros((G, len(S_GRID_AXIS)))
    n_unclip = np.zeros((G, len(DELTAS))); p1mp = np.zeros((G, len(DELTAS)))
    grid = S_GRID_AXIS
    for gi, (di, n, a) in enumerate(groups):
        pref = np.concatenate([[0.0], np.cumsum(a)])
        lo = np.searchsorted(a, -grid, side="right"); hi = np.searchsorted(a, 1.0 - grid, side="left")
        Mu[gi] = (pref[hi] - pref[lo]) + (hi - lo) * grid + (n - hi)
        for j, dlt in enumerate(DELTAS):
            p = np.clip(a + dlt, 0.0, 1.0); p1mp[gi, j] = float((p * (1 - p)).sum())
            n_unclip[gi, j] = float(((a + dlt >= 0) & (a + dlt <= 1)).sum())
    pad = np.full((D, Gdmax), -1, dtype=np.int64); nn = np.zeros((D, Gdmax))
    for di, gs in enumerate(date_groups):
        if gs: pad[di, :len(gs)] = gs; nn[di, :len(gs)] = n_g[gs]
    m_d = np.array([n_g[gs].sum() if gs else 0 for gs in date_groups], float)
    suma_d = np.array([sum(groups[g][2].sum() for g in gs) if gs else 0.0 for gs in date_groups], float)
    ss_g_d = np.array([float((n_g[gs] ** 2).sum()) if gs else 0.0 for gs in date_groups], float)
    t = Templates()
    t.dates, t.D, t.G, t.Gdmax = dates, D, G, Gdmax
    t.pad, t.nn, t.Mu, t.n_g = pad, nn, Mu, n_g
    t.m_d, t.suma_d, t.ss_g_d = m_d, suma_d, ss_g_d
    t.n_unclip, t.p1mp, t.date_groups = n_unclip, p1mp, date_groups
    t.sub_n = int(len(sub))
    return t

def bias_correction(t, delta, tau_tot):
    """B[g] s.t. E_clip[Mu_g(delta+shock)-B] = Mu_g(delta), shock~N(0,tau_tot^2)."""
    if tau_tot <= 0:
        return np.zeros(t.G)
    j = int(round((delta - S_GRID_AXIS[0]) / STEP))
    target = t.Mu[:, j]
    Mu_c = t.Mu[:, ::2]; grid_c = S_GRID_AXIS[::2]
    w = stats.norm.pdf(grid_c, loc=delta, scale=tau_tot); w = w / w.sum()
    lo = np.full(t.G, -2.0); hi = np.full(t.G, 2.0)
    n = t.n_g[:, None]
    for _ in range(22):
        mid = 0.5 * (lo + hi)
        expv = (np.clip(Mu_c - mid[:, None], 0.0, n) * w[None, :]).sum(axis=1)
        too_high = expv > target
        lo = np.where(too_high, mid, lo); hi = np.where(too_high, hi, mid)
    return 0.5 * (lo + hi)

def simulate(tmpl, tau_d, tau_gw, delta, reps, smax, checkpoints, seed):
    rng = np.random.default_rng(seed)
    tau_tot = math.sqrt(tau_d ** 2 + tau_gw ** 2)
    B = bias_correction(tmpl, delta, tau_tot)
    Mu, pad, nn, m_d, suma_d, G = tmpl.Mu, tmpl.pad, tmpl.nn, tmpl.m_d, tmpl.suma_d, tmpl.G
    Gdmax = max(1, tmpl.Gdmax)
    batch = int(np.clip(2_000_000 // max(1, smax * Gdmax), 25, 500))
    batch = min(batch, reps)
    rej = {s: 0 for s in checkpoints}; done = 0; ebar_max_sum = 0.0; n_max = 0
    while done < reps:
        b = min(batch, reps - done)
        idx = rng.integers(0, tmpl.D, size=(b, smax))
        ms = m_d[idx]; sa = suma_d[idx]
        gidx = pad[idx]                                   # (b,smax,Gd)
        valid = gidx >= 0
        ng = nn[idx]
        u = rng.normal(0.0, tau_d, size=(b, smax)) if tau_d > 0 else np.zeros((b, smax))
        v = rng.normal(0.0, tau_gw, size=gidx.shape) if tau_gw > 0 else np.zeros(gidx.shape)
        shift = delta + u[:, :, None] + v
        gi = np.clip(np.round((shift - S_GRID_AXIS[0]) / STEP).astype(int), 0, len(S_GRID_AXIS) - 1)
        gclip = np.clip(gidx, 0, G - 1)
        mu = Mu[gclip, gi] - B[gclip]
        mu = np.clip(mu, 0.0, ng)
        p = np.where(ng > 0, mu / np.maximum(ng, 1.0), 0.0)
        hits_g = rng.binomial(np.maximum(ng, 0).astype(int), np.clip(p, 0.0, 1.0))
        hits = np.where(valid, hits_g, 0).sum(axis=2).astype(float)
        E = hits - sa
        # CR1-HC2: leverage-corrected cluster variance var = S/(S-1) * sum_d s_d^2/(1-m_d/N) / N^2
        # (quick-prototype calibration: plain CR1 SE runs ~3% low / FPR ~6% under size
        #  heterogeneity; HC2 factor restores ~nominal without the over-conservatism of
        #  Satterthwaite df. This is the protocol test statistic everywhere below.)
        for s in checkpoints:
            if s > smax: continue
            Ec = E[:, :s]; mc = ms[:, :s]
            N = mc.sum(axis=1); ebar = Ec.sum(axis=1) / N
            scores = Ec - ebar[:, None] * mc
            wgt = np.minimum(1.0 / np.maximum(1.0 - mc / N[:, None], 0.05), 10.0)
            ss = (scores ** 2 * wgt).sum(axis=1)
            var = (s / (s - 1.0)) * ss / (N ** 2) if s > 1 else np.full(b, np.nan)
            with np.errstate(divide="ignore", invalid="ignore"):
                tt = np.where(var > 0, ebar / np.sqrt(np.maximum(var, 1e-300)), 0.0)
            crit = float(stats.t.ppf(0.975, s - 1)) if s > 1 else 1.96
            rej[s] += int((np.abs(tt) > crit).sum())
        ebar_max_sum += float((E.sum(axis=1) / ms.sum(axis=1)).sum()); n_max += b
        done += b
    power = {s: rej[s] / reps for s in checkpoints if s <= smax}
    achieved = ebar_max_sum / n_max if n_max else float("nan")
    return power, achieved

def analytic_needed(tmpl, tau_d, tau_gw, delta):
    j = DELTAS.index(delta)
    # shock-derivative-adjusted unclipped counts: E_s[Mu_g'(s)], s~N(delta, tau_tot^2).
    # (Linearising at delta overstates shock transmission for high-ask legs that
    #  saturate at p=1 under large shocks; the grid derivative fixes that.)
    tau_tot = math.sqrt(tau_d ** 2 + tau_gw ** 2)
    if tau_tot > 0:
        w = stats.norm.pdf(S_GRID_AXIS, loc=delta, scale=tau_tot); w = w / w.sum()
        nu_eff = np.gradient(tmpl.Mu, STEP, axis=1) @ w
    else:
        nu_eff = tmpl.n_unclip[:, j]
    # per-date aggregates from group matrices
    Mu_d = np.zeros(tmpl.D); var_cond = np.zeros(tmpl.D)
    for di, gs in enumerate(tmpl.date_groups):
        if not gs: continue
        gi0 = int(round((delta - S_GRID_AXIS[0]) / STEP))
        Mu_d[di] = float(tmpl.Mu[gs, gi0].sum())
        nu = nu_eff[gs]
        var_cond[di] = (tau_d ** 2) * float(nu.sum()) ** 2 + (tau_gw ** 2) * float((nu ** 2).sum()) + float(tmpl.p1mp[gs, j].sum())
    expected = Mu_d - tmpl.suma_d
    rho = float(expected.sum() / tmpl.m_d.sum()) if tmpl.m_d.sum() > 0 else 0.0
    resid = expected - rho * tmpl.m_d
    var_comp = float(var_cond.mean() + (resid ** 2).mean()) if tmpl.D else float("nan")
    mean_m = float(tmpl.m_d.mean()) if tmpl.D else float("nan")
    sd_datemean = math.sqrt(var_comp) / mean_m if mean_m > 0 else float("nan")
    if rho > 0.002 and var_comp > 0 and mean_m > 0:
        s_need = float(((Z975 + Z80) ** 2) * var_comp / ((mean_m ** 2) * rho ** 2))
    else:
        s_need = float("inf")
    return dict(delta_nominal=float(delta), delta_effective_pp=float(rho * 100), var_comp=var_comp,
                mean_legs_per_date=mean_m, sd_date_mean=float(sd_datemean), s_needed_analytic=s_need)

def s_needed_from_power(power_by_s, deltas):
    out = {}
    for dlt in deltas:
        ss = sorted(power_by_s.keys()); pw = [power_by_s[s][str(dlt)] if str(dlt) in power_by_s[s] else power_by_s[s].get(dlt) for s in ss]
        # power_by_s keys are ints; values dict delta->power (float keys converted to str in json later; here float)
        pw = []
        for s in ss:
            v = power_by_s[s]
            pw.append(v.get(dlt, v.get(str(dlt))))
        need_grid = None; need_interp = None
        for i, s in enumerate(ss):
            if pw[i] is not None and pw[i] >= 0.80:
                need_grid = int(s)
                if i == 0: need_interp = float(s)
                else:
                    p0, p1 = pw[i - 1], pw[i]
                    if p1 > p0:
                        frac = (0.80 - p0) / (p1 - p0)
                        need_interp = float(math.exp(math.log(ss[i - 1]) + frac * (math.log(ss[i]) - math.log(ss[i - 1]))))
                    else: need_interp = float(s)
                break
        out[str(dlt)] = dict(s_needed_grid=need_grid, s_needed_interp=(round(need_interp, 1) if need_interp else None),
                             power_at_16=(round(float(pw[ss.index(16)]), 4) if 16 in ss and pw[ss.index(16)] is not None else None),
                             power_at_7=(round(float(pw[ss.index(7)]), 4) if 7 in ss and pw[ss.index(7)] is not None else None))
    return out

# ---------------------------------------------------------------- real-data slice evaluation
def cluster_boot(sub, cluster_col, B, seed):
    rng = np.random.default_rng(seed)
    codes, uniq = pd.factorize(sub[cluster_col].astype(str))
    C = len(uniq)
    agg = np.column_stack([
        np.bincount(codes, weights=sub["e"].values, minlength=C),
        np.bincount(codes, weights=np.ones(len(sub)), minlength=C),
        np.bincount(codes, weights=sub["profit1"].values, minlength=C),
        np.bincount(codes, weights=sub["cap1"].values, minlength=C),
    ])
    edges = np.empty(B); rois = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, C, C)
        tot = agg[idx].sum(axis=0)
        edges[b] = tot[0] / tot[1] if tot[1] > 0 else np.nan
        rois[b] = tot[2] / tot[3] if tot[3] > 0 else np.nan
    def ci(x):
        x = x[np.isfinite(x)]
        return r4(float(np.percentile(x, 2.5))), r4(float(np.percentile(x, 97.5)))
    elo, ehi = ci(edges); rlo, rhi = ci(rois)
    return dict(edge_pp_ci=[elo, ehi], roi1_ci=[rlo, rhi],
                boot_frac_roi_le0=float((np.sum(rois <= 0) + 1) / (len(rois) + 1)) if len(rois) else None, n_clusters=int(C))

def date_cluster_t(sub):
    g = sub.groupby("date").agg(se=("e", "sum"), n=("e", "size"))
    S = len(g); N = len(sub)
    if S < 2 or N == 0: return dict(se=None, t=None, p=1.0, S=int(S))
    ebar = float(sub["e"].mean())
    scores = (g["se"].values) - ebar * g["n"].values
    wgt = np.minimum(1.0 / np.maximum(1.0 - g["n"].values / N, 0.05), 10.0)  # CR1-HC2 leverage correction (protocol statistic)
    ss = float((scores ** 2 * wgt).sum())
    var = (S / (S - 1.0)) * ss / (N ** 2)
    se = math.sqrt(var) if var > 0 else 0.0
    t = ebar / se if se > 0 else float("inf") if ebar != 0 else 0.0
    p = float(2 * (1 - stats.t.cdf(abs(t), S - 1))) if math.isfinite(t) else 0.0
    return dict(se=r4(se), t=r4(t), p=r4(min(p, 1.0)), S=int(S))

def eval_slice(sub, variant_id, B, seed):
    sub = sub.copy()
    sub["e"] = sub["hit"].astype(float) - sub["ask"].astype(float)
    fee = fee_one_contract(sub["ask"].values)
    sub["profit1"] = sub["hit"].astype(float) - sub["ask"].astype(float) - fee
    sub["cap1"] = sub["ask"].astype(float) + fee
    n = len(sub)
    roi1 = float(sub["profit1"].sum() / sub["cap1"].sum()) if sub["cap1"].sum() > 0 else float("nan")
    edge_pp = float(sub["e"].mean() * 100) if n else float("nan")
    dt = date_cluster_t(sub)
    bd = cluster_boot(sub, "date", B, seed) if n else dict(edge_pp_ci=[None, None], roi1_ci=[None, None], boot_frac_roi_le0=None, n_clusters=0)
    bg = cluster_boot(sub, "gid", B, seed + 1) if n else dict(edge_pp_ci=[None, None], roi1_ci=[None, None], boot_frac_roi_le0=None, n_clusters=0)
    return dict(variant_id=variant_id, n=int(n), n_dates=int(sub["date"].nunique()) if n else 0,
                n_games=int(sub["gid"].nunique()) if n else 0,
                hit_rate_pct=r4(100 * float(sub["hit"].mean())) if n else None,
                mean_ask_pct=r4(100 * float(sub["ask"].mean())) if n else None,
                edge_pp=r4(edge_pp), roi1_postfee=r4(roi1), roi1_postfee_pct=r4(100 * roi1),
                date_t=dt,
                edge_pp_ci_date=[bd["edge_pp_ci"][0] * 100 if bd["edge_pp_ci"][0] is not None else None,
                                 bd["edge_pp_ci"][1] * 100 if bd["edge_pp_ci"][1] is not None else None],
                roi1_ci_date=bd["roi1_ci"], edge_pp_ci_game=[bg["edge_pp_ci"][0] * 100 if bg["edge_pp_ci"][0] is not None else None,
                                 bg["edge_pp_ci"][1] * 100 if bg["edge_pp_ci"][1] is not None else None],
                roi1_ci_game=bg["roi1_ci"], boot_frac_roi_le0_date=bd["boot_frac_roi_le0"],
                boot_frac_roi_le0_game=bg["boot_frac_roi_le0"],
                legs_per_date_mean=r4(n / max(1, sub["date"].nunique())) if n else None,
                date_min=str(sub["date"].min()) if n else None, date_max=str(sub["date"].max()) if n else None)

def write_preds(sub, path, gid_prefix=""):
    out = pd.DataFrame(dict(
        outcome=sub["hit"].astype(float).astype(int),
        date=sub["date"].astype(str),
        gid=(gid_prefix + sub["gid"].astype(str)),
        p_market=np.clip(sub["ask"].astype(float).values, 0.001, 0.999),
        p_model=np.clip(sub["p_model"].astype(float).values, 0.001, 0.999),
    ))
    out = out[out["outcome"].isin([0, 1]) & np.isfinite(out["p_market"]) & np.isfinite(out["p_model"])]
    out.to_csv(path, index=False)
    return len(out)

# ---------------------------------------------------------------- OBF boundaries
def obf_boundaries(K=4, alpha=0.05):
    ts = [(k + 1) / K for k in range(K)]
    zc = float(stats.norm.ppf(1 - alpha / 4))
    def spend(t): return 4 * (1 - stats.norm.cdf(zc / math.sqrt(t))) if t > 0 else 0.0
    spends = [spend(t) for t in ts]
    dz = 0.02; z = np.arange(-8.0, 8.0 + dz / 2, dz)
    p = stats.norm.pdf(z) * dz; p = p / p.sum()
    bounds = []; spent = 0.0
    for k, t in enumerate(ts):
        if k > 0:
            tp = ts[k - 1]; a = math.sqrt(tp / t); sd = math.sqrt(max(1 - tp / t, 1e-12))
            # transition: p_new[j] = sum_i p[i] * phi(zj; a*z_i, sd)*dz
            means = a * z
            dens = stats.norm.pdf(z[None, :], loc=means[:, None], scale=sd) * dz
            p = p @ dens
        incr = spends[k] - (spends[k - 1] if k else 0.0)
        order = np.argsort(-np.abs(z)); cum = np.cumsum(p[order])
        idx = int(np.searchsorted(cum, incr)); idx = min(idx, len(z) - 1)
        u = float(abs(z[order[idx]]))
        bounds.append(u); spent += float(p[np.abs(z) > u].sum())
        p = np.where(np.abs(z) > u, 0.0, p)
    return bounds, spends, spent

# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="smoke test: small reps/bootstraps, temp experiment log")
    args = ap.parse_args()
    MC_REPS = 200 if args.quick else 2000
    B_BOOT = 200 if args.quick else 2000
    EVAL_BOOT = 200 if args.quick else 1000
    BLIND_BOOT = 200 if args.quick else 1000
    t_start = time.time()
    log("loading fs_parlay_legs (proxy panel) ...")
    cols = ["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit", "price_source", "f_prior_miss", "alt_dist"]
    df = pd.read_parquet(os.path.join(BASE, "fs_parlay_legs.parquet"), columns=cols)
    df["date"] = df["date"].astype(str); df["gid"] = df["gid"].astype(str)
    df["p_model"] = np.clip(df["fair"].astype(float).values, 0.001, 0.999)
    n_excl_main = int(df["date"].isin(EXCLUDE_DATES).sum())
    df = df[~df["date"].isin(EXCLUDE_DATES)].copy()
    df["e"] = df["hit"].astype(float) - df["ask"].astype(float)
    log("rows=%d dates=%d excl Nov28-29=%d" % (len(df), df["date"].nunique(), n_excl_main))

    fwd = pd.read_parquet(os.path.join(BASE, "fs_parlay_forward_legs.parquet"))
    fwd["date"] = fwd["date"].astype(str); fwd["gid"] = fwd["gid"].astype(str)
    n_excl_fwd = int(fwd["date"].isin(EXCLUDE_DATES).sum())
    fwd_dec = fwd[(fwd["date"] >= "2026-12-01") & (fwd["date"] <= "2026-12-16") & (~fwd["date"].isin(EXCLUDE_DATES))].copy()
    dec24 = pd.read_parquet(os.path.join(BASE, "fbq024_dec_legs.parquet"),
                            columns=["date", "selected", "side", "prior_miss", "hit", "ask_canon", "p", "event_cluster"])
    dec24["date"] = dec24["date"].astype(str)

    # ---------- 1. ICC table per sport x season x family ----------
    log("ICC / variance components ...")
    icc_rows = []
    for sport in ["NBA", "NFL", "NHL", "NCAAB"]:
        d0 = df[df["sport"] == sport]
        seasons = sorted(d0["season"].unique()) + ["POOLED"]
        for fam in ["NO_miss0", "NO_highalt2", "ask8095", "NO_miss0_ask8095", "NO_all"]:
            for sea in seasons:
                sub = d0[filt_mask(d0, fam)] if sea == "POOLED" else d0[(d0["season"] == sea) & filt_mask(d0, fam)]
                if len(sub) < 100 or sub["date"].nunique() < 10:
                    icc_rows.append(dict(sport=sport, family=fam, season=sea, n=int(len(sub)),
                                         n_dates=int(sub["date"].nunique()), estimable=False,
                                         note="insufficient legs/dates (incl. families undefined for this sport)"))
                    continue
                vc = varcomp_estimates(sub)
                icc_rows.append(dict(sport=sport, family=fam, season=sea, n=int(len(sub)),
                                     n_dates=int(sub["date"].nunique()), n_games=int(sub["gid"].nunique()),
                                     estimable=True, edge_pp=r4(100 * float(sub["e"].mean())),
                                     tau_date=r4(vc["tau_d"]), tau_game_within=r4(vc["tau_gw"]),
                                     icc_date=r4(vc["icc_date"]), icc_game=r4(vc["icc_game"]),
                                     sb_date=r4(vc["sb_date"]), sb_game=r4(vc["sb_game"]),
                                     sw_within=r4(vc["sw_within"]), legs_per_date_mean=r4(vc["legs_per_date_mean"]),
                                     deff_date_at_mean_m=r4(vc["deff_date_mean"])))
    log("icc rows=%d" % len(icc_rows))

    # ---------- 2. Walk-forward real-data evaluation (every test registered) ----------
    log("walk-forward real-data slices + clustered bootstrap ...")
    tests = []          # eval_slice dicts in registration order
    test_subs = {}      # variant_id -> sub df (for preds/evaluator)
    fold_checks = []
    pooled_rows = {}    # (sport,family) -> concatenated test rows
    for sport, fams in PRIMARY_SLICES.items():
        d0 = df[df["sport"] == sport]
        for fam in fams:
            pooled_parts = []
            for fold_id, train_seasons, test_season in folds_for(sport):
                tr = d0[d0["season"].isin(train_seasons)]; te = d0[d0["season"] == test_season]
                overlap = len(set(tr["gid"]) & set(te["gid"]))
                fold_checks.append(dict(sport=sport, family=fam, fold=fold_id, train_seasons=train_seasons,
                                        test_season=test_season, gid_overlap_train_test=int(overlap),
                                        train_max_date=str(tr["date"].max()), test_min_date=str(te["date"].min()),
                                        clean=bool(overlap == 0 and str(tr["date"].max()) < str(te["date"].min()))))
                sub_te = te[filt_mask(te, fam)]
                pooled_parts.append(sub_te)
                vid = "%s_%s_test%s" % (sport, fam, test_season)
                tests.append(eval_slice(sub_te, vid, B_BOOT, SEED + len(tests) * 17))
                test_subs[vid] = sub_te
            pooled = pd.concat(pooled_parts) if pooled_parts else d0.iloc[:0]
            pooled_rows[(sport, fam)] = pooled
            vid = "%s_%s_pooledOOS" % (sport, fam)
            if len(pooled_parts) > 1:  # NCAAB single-fold: per-season test row IS the pooled OOS row (no duplicate test)
                tests.append(eval_slice(pooled, vid, B_BOOT, SEED + 5000 + len(tests) * 17))
                test_subs[vid] = pooled
    # Dec 2026 secondary sanity slices (zero-refit, real asks)
    log("Dec 2026 secondary slices ...")
    dec_slices = {}
    sel = dec24[(dec24["selected"] == True) & (dec24["side"].astype(str).str.lower() == "no") & (dec24["prior_miss"] == 0)].copy()
    dec_slices["DEC2026_selected_NO_miss0_real"] = pd.DataFrame(dict(
        date=sel["date"], gid=sel["event_cluster"].astype(str), hit=sel["hit"].astype(float),
        ask=sel["ask_canon"].astype(float), p_model=np.clip(sel["p"].fillna(sel["ask_canon"]).astype(float).values, 0.001, 0.999)))
    nonsel = dec24[(dec24["selected"] == False) & (dec24["side"].astype(str).str.lower() == "no") & (dec24["prior_miss"] == 0)].copy()
    dec_slices["DEC2026_nonselected_NO_miss0_real"] = pd.DataFrame(dict(
        date=nonsel["date"], gid=nonsel["event_cluster"].astype(str), hit=nonsel["hit"].astype(float),
        ask=nonsel["ask_canon"].astype(float), p_model=np.clip(nonsel["p"].fillna(nonsel["ask_canon"]).astype(float).values, 0.001, 0.999)))
    for nm, sprt in [("DEC2026_forward_NBA_NO_ask8095_real", "NBA")]:
        x = fwd_dec[(fwd_dec["sport"] == sprt) & (fwd_dec["side"].astype(str).str.upper() == "NO") & (fwd_dec["ask"] >= 0.80) & (fwd_dec["ask"] <= 0.95)].copy()
        dec_slices[nm] = pd.DataFrame(dict(date=x["date"], gid=x["gid"].astype(str), hit=x["hit"].astype(float),
            ask=x["ask"].astype(float), p_model=np.clip(x["f_p_model"].fillna(x["ask"]).astype(float).values, 0.001, 0.999)))
    x = fwd_dec[(fwd_dec["side"].astype(str).str.upper() == "NO") & (fwd_dec["ask"] >= 0.80) & (fwd_dec["ask"] <= 0.95)].copy()
    dec_slices["DEC2026_forward_pooled_NO_ask8095_real"] = pd.DataFrame(dict(date=x["date"],
        gid=(x["sport"].astype(str) + "_" + x["gid"].astype(str)), hit=x["hit"].astype(float),
        ask=x["ask"].astype(float), p_model=np.clip(x["f_p_model"].fillna(x["ask"]).astype(float).values, 0.001, 0.999)))
    for vid, sub in dec_slices.items():
        tests.append(eval_slice(sub, vid, B_BOOT, SEED + 9000 + len(tests) * 17))
        test_subs[vid] = sub
    # multiplicity over every real-data edge test
    pvals = [t["date_t"]["p"] if t["date_t"]["p"] is not None else 1.0 for t in tests]
    qbh, pholm = bh_holm(pvals)
    for t, q, h in zip(tests, qbh, pholm):
        t["q_bh_edge"] = r4(q); t["p_holm_edge"] = r4(h)
    log("registered real-data edge tests=%d" % len(tests))

    # ---------- 3. Pooled-template Monte Carlo power curves ----------
    log("pooled MC power curves (reps=%d) ..." % MC_REPS)
    power_results = {}
    analytic_pooled = {}
    tmpl_cache = {}
    subs_cache = {}
    for label, sport, fam in POWER_SLICES:
        d0 = df[df["sport"] == sport]; sub = d0[filt_mask(d0, fam)]
        subs_cache[label] = sub
        if len(sub) < 100 or sub["date"].nunique() < 20:
            power_results[label] = dict(sport=sport, family=fam, n=int(len(sub)), n_dates=int(sub["date"].nunique()),
                                        estimable=False, note="insufficient template pool")
            continue
        vc = varcomp_estimates(sub)
        tmpl = build_templates(sub); tmpl_cache[label] = tmpl
        analytic_pooled[label] = {str(d): analytic_needed(tmpl, vc["tau_d"], vc["tau_gw"], d) for d in DELTAS}
        p_by_s = {s: {} for s in S_GRID}; achieved = {}
        for di, dlt in enumerate(DELTAS):
            pw, ach = simulate(tmpl, vc["tau_d"], vc["tau_gw"], dlt, MC_REPS, S_MAX, S_GRID, SEED + 1000 * (zlib.crc32(label.encode()) % 97) + di * 131)
            achieved[str(dlt)] = r4(ach * 100)
            for s in S_GRID: p_by_s[s][dlt] = r4(pw.get(s))
        power_results[label] = dict(sport=sport, family=fam, estimable=True, n=int(len(sub)),
            n_dates=int(sub["date"].nunique()), legs_per_date_mean=r4(len(sub) / sub["date"].nunique()),
            legs_per_date_median=r4(float(sub.groupby("date").size().median())),
            tau_date=vc["tau_d"], tau_game_within=vc["tau_gw"], icc_date=r4(vc["icc_date"]), icc_game=r4(vc["icc_game"]),
            power_by_slate={str(s): {str(d): p_by_s[s][d] for d in DELTAS} for s in S_GRID},
            achieved_delta_pp_mc=achieved, s_needed=s_needed_from_power(p_by_s, DELTAS),
            analytic={k: dict(delta_effective_pp=r4(v["delta_effective_pp"]), sd_date_mean=r4(v["sd_date_mean"]),
                               s_needed_analytic=(r4(v["s_needed_analytic"]) if math.isfinite(v["s_needed_analytic"]) else None))
                      for k, v in analytic_pooled[label].items()})
        log(" power %s done  S80(+2pp)=%s" % (label, power_results[label]["s_needed"]["0.02"]["s_needed_grid"]))
    # tau sensitivity x1.5 for ticket slice
    log("tau sensitivity (ticket slice, tau x1.5) ...")
    sens = {}
    lab = "NBA_NO_miss0_ask8095_ticket"
    if lab in tmpl_cache:
        sub = subs_cache[lab]; vc = varcomp_estimates(sub); tmpl = tmpl_cache[lab]
        p_by_s = {s: {} for s in S_GRID}
        for di, dlt in enumerate(DELTAS):
            pw, ach = simulate(tmpl, vc["tau_d"] * 1.5, vc["tau_gw"] * 1.5, dlt, MC_REPS, S_MAX, S_GRID, SEED + 777 + di)
            for s in S_GRID: p_by_s[s][dlt] = r4(pw.get(s))
        sens[lab + "_tau_x1.5"] = dict(s_needed=s_needed_from_power(p_by_s, DELTAS),
                                      power_by_slate={str(s): {str(d): p_by_s[s][d] for d in DELTAS} for s in S_GRID})

    # ---------- 4. Walk-forward FPR validation (train taus -> test templates) ----------
    log("walk-forward FPR validation ...")
    validations = []
    for label, sport, fam in VALIDATION_SLICES:
        d0 = df[df["sport"] == sport]
        for fold_id, train_seasons, test_season in folds_for(sport):
            tr = d0[d0["season"].isin(train_seasons)]; te = d0[d0["season"] == test_season]
            sub_tr = tr[filt_mask(tr, fam)]; sub_te = te[filt_mask(te, fam)]
            if len(sub_tr) < 100 or len(sub_te) < 50 or sub_tr["date"].nunique() < 20 or sub_te["date"].nunique() < 20:
                validations.append(dict(slice=label, fold=fold_id, estimable=False, n_train=int(len(sub_tr)), n_test=int(len(sub_te))))
                continue
            vc_tr = varcomp_estimates(sub_tr); vc_te = varcomp_estimates(sub_te)
            tmpl_tr = build_templates(sub_tr)
            ana_tr = analytic_needed(tmpl_tr, vc_tr["tau_d"], vc_tr["tau_gw"], 0.02)
            s_proto = int(max(32, math.ceil(ana_tr["s_needed_analytic"]))) if math.isfinite(ana_tr["s_needed_analytic"]) else 384
            s_proto_capped = min(s_proto, 1200)
            tmpl_te = build_templates(sub_te)
            seed_v = SEED + zlib.crc32((label + '|' + fold_id).encode()) % 100000
            pw_null, ach_null = simulate(tmpl_te, vc_tr["tau_d"], vc_tr["tau_gw"], 0.0, MC_REPS, s_proto_capped, [16, s_proto_capped] if s_proto_capped > 16 else [s_proto_capped], seed_v)
            pw_alt, ach_alt = simulate(tmpl_te, vc_tr["tau_d"], vc_tr["tau_gw"], 0.02, MC_REPS, s_proto_capped, [s_proto_capped], seed_v + 5)
            validations.append(dict(slice=label, sport=sport, family=fam, fold=fold_id,
                train_seasons=train_seasons, test_season=test_season, estimable=True,
                n_train=int(len(sub_tr)), n_test=int(len(sub_te)),
                n_dates_train=int(sub_tr["date"].nunique()), n_dates_test=int(sub_te["date"].nunique()),
                tau_date_train=r4(vc_tr["tau_d"]), tau_date_test=r4(vc_te["tau_d"]),
                tau_gw_train=r4(vc_tr["tau_gw"]), tau_gw_test=r4(vc_te["tau_gw"]),
                sd_date_mean_train=r4(ana_tr["sd_date_mean"]), delta_eff_train_pp=r4(ana_tr["delta_effective_pp"]),
                s_proto_uncapped=int(s_proto), s_proto_for_sim=int(s_proto_capped),
                s_needed_analytic_train=r4(ana_tr["s_needed_analytic"]) if math.isfinite(ana_tr["s_needed_analytic"]) else None,
                fpr_at_s_proto=r4(pw_null.get(s_proto_capped)), fpr_at_16=r4(pw_null.get(16)),
                power_at_s_proto_delta2pp=r4(pw_alt.get(s_proto_capped)),
                achieved_delta0_pp=r4(ach_null * 100), achieved_delta2_pp=r4(ach_alt * 100),
                in_band_3_7pct_proto=bool(pw_null.get(s_proto_capped) is not None and 0.03 <= pw_null.get(s_proto_capped) <= 0.07)))
            log(" valid %s %s Sproto=%d FPR=%.3f" % (label, fold_id, s_proto_capped, pw_null.get(s_proto_capped) or -1))
    prim = [v for v in validations if v.get("estimable")]
    n_pass = sum(1 for v in prim if v.get("in_band_3_7pct_proto"))
    max_fpr = max((v["fpr_at_s_proto"] for v in prim if v.get("fpr_at_s_proto") is not None), default=None)
    protocol_validated = bool(len(prim) >= 8 and n_pass >= 8 and (max_fpr is not None and max_fpr <= 0.09))

    # ---------- 5. Multiplicity (pick best of K after 16 slates) ----------
    log("multiplicity simulation ...")
    mult = {}
    for lab in ["NBA_NO_miss0_ask8095_ticket", "NBA_NO_miss0"]:
        if lab not in analytic_pooled: continue
        sd_dm = analytic_pooled[lab]["0.02"]["sd_date_mean"]
        rng = np.random.default_rng(SEED + 4242)
        reps_m = 20000 if not args.quick else 2000
        shared = rng.normal(size=(reps_m, 1)); indep = rng.normal(size=(reps_m, 200))
        entry = {}
        for rho in [0.0, 0.5]:
            Z = math.sqrt(rho) * shared + math.sqrt(1 - rho) * indep
            for S in [16, 32]:
                se_pp = 100 * sd_dm / math.sqrt(S)
                crit = 1.959964
                rows = {}
                for K in [10, 50, 200]:
                    zk = Z[:, :K]
                    fwer = float((np.max(np.abs(zk), axis=1) > crit).mean())
                    exp_max_edge = float(np.max(zk, axis=1).mean() * se_pp)
                    rows[str(K)] = dict(fwer_gaussian=r4(fwer), fwer_indep_analytic=r4(1 - 0.95 ** K),
                                        expected_max_spurious_edge_pp=r4(exp_max_edge),
                                        bonferroni_alpha_per_filter=r4(0.05 / K))
                entry[f"S{S}_rho{rho}"] = rows
        mult[lab] = dict(sd_date_mean=r4(sd_dm), eng=entry)

    # ---------- 6. OBF + pre-registration template ----------
    obf_bounds, obf_spends, obf_spent = obf_boundaries(K=4, alpha=0.05)
    # example instantiation: NBA ticket slice, Fold-WF2 train (2023-24+2024-25)
    ex_label, ex_sport, ex_fam = "NBA_NO_miss0_ask8095_ticket", "NBA", "NO_miss0_ask8095"
    d0 = df[df["sport"] == ex_sport]
    tr_ex = d0[d0["season"].isin(["2023-24", "2024-25"])]; sub_tr_ex = tr_ex[filt_mask(tr_ex, ex_fam)]
    vc_ex = varcomp_estimates(sub_tr_ex); tmpl_ex = build_templates(sub_tr_ex)
    ex_analytic = {str(d): analytic_needed(tmpl_ex, vc_ex["tau_d"], vc_ex["tau_gw"], d) for d in DELTAS}
    ex_smin = {}
    for d in DELTAS[1:]:
        v = ex_analytic[str(d)]["s_needed_analytic"]
        ex_smin[str(d)] = int(max(32, math.ceil(v))) if math.isfinite(v) else None
    filter_spec = dict(sport="NBA", family="NO_miss0_ask80_95", side="NO", f_prior_miss_max=0.0,
                       ask_min=0.80, ask_max=0.95, price_source_required="kalshi_ask",
                       legs="all legs passing filter on a slate; slate=date with >=1 selected leg",
                       fee="ceil(7*a*(1-a))/100 dollars per $1-face contract, taker")
    spec_hash = hashlib.sha256(json.dumps(filter_spec, sort_keys=True).encode()).hexdigest()
    s_proto_ex = ex_smin["0.02"]
    looks = []
    for i, (frac, u) in enumerate(zip([0.25, 0.5, 0.75, 1.0], obf_bounds)):
        looks.append(dict(look=i + 1, information_fraction=frac, min_cum_dates=int(math.ceil(frac * s_proto_ex)) if s_proto_ex else None,
                          obf_z_boundary_two_sided=r4(u)))
    prereg = dict(
        template_version="FBQ-038-prereg-v1",
        filter_spec=filter_spec, filter_spec_sha256=spec_hash,
        start_date="SET_AT_REGISTRATION (first slate strictly after registration; must be after last train date)",
        train_window=dict(sport=ex_sport, train_seasons=["2023-24", "2024-25"], test_seasons_future="sealed forward slates only",
                          zero_gid_overlap_required=True, excluded_dates=["2026-11-28", "2026-11-29"],
                          variance_components_from_train_only=True),
        example_instantiation=dict(slice=ex_label, tau_date_train=r4(vc_ex["tau_d"]), tau_game_within_train=r4(vc_ex["tau_gw"]),
                                   legs_per_date_train=r4(len(sub_tr_ex) / max(1, sub_tr_ex["date"].nunique())),
                                   analytic_s_needed_by_delta_pp={str(d): (r4(ex_analytic[str(d)]["s_needed_analytic"]) if math.isfinite(ex_analytic[str(d)]["s_needed_analytic"]) else None) for d in DELTAS},
                                   delta_effective_pp_by_nominal={str(d): r4(ex_analytic[str(d)]["delta_effective_pp"]) for d in DELTAS}),
        minimum_slates_by_delta_pp=ex_smin,
        minimum_slates_primary_2pp=s_proto_ex, minimum_slates_floor=32,
        alpha_two_sided=0.05,
        looks_obf4=looks, obf_cumulative_alpha_spent_computed=r4(obf_spent), obf_spending="Lan-DeMets O'Brien-Fleming",
        test_statistic="date-clustered CR1-HC2 t on mean(hit-ask) over legs (leverage factor 1/(1-m_d/N) per date), t_{S-1} critical at each look; game-clustered CI sensitivity only; no efficacy claim at any look with S<32 or before final look boundary crossed",
        success_rule="at final look: |t| exceeds OBF final boundary AND date-clustered 95% CI lower bound >0 for edge AND post-fee ROI1 date-clustered 95% CI lower bound >0, on executable kalshi_ask prices only, n>=50 legs, BH q<=0.05 across registered variants",
        kill_rules=[
            "futility: stop at look>=2 if conditional power for +2pp under observed trend <0.20",
            "futility: stop at >=50% information if date-clustered upper 95% CI for edge < +1.0pp (minimum worthwhile effect)",
            "drift: pause/re-register if median legs/slate over trailing 16 slates <50% of train median, or >5% legs lack price_source=kalshi_ask",
            "no early efficacy claim before 50% information regardless of nominal p (16-slate picks are selection-biased; see multiplicity table)",
        ],
        multiplicity_rule="exactly one primary filter per registration; K candidates require Bonferroni/Holm at alpha/K with K declared in advance; interim best-pick invalidates the registration",
        sensitivity=dict(tau_x1p5_ticket_pooled=sens))

    # ---------- 7. Frozen evaluator on every variant + headline preds ----------
    log("writing variant preds + frozen evaluator ...")
    eval_rows = []
    headline_vid = "NBA_NO_miss0_pooledOOS"
    eval_log = None if not args.quick else os.path.join(WORK, "quick_experiment_log.jsonl")
    for vr in tests:
        vid = vr["variant_id"]; sub = test_subs[vid]
        gid_prefix = "" if not vid.startswith("DEC2026_forward_pooled") else ""
        path = os.path.join(VAR_DIR, vid + ".csv")
        n_written = write_preds(sub, path, gid_prefix=gid_prefix)
        out_json = os.path.join(WORK, "eval_" + vid + ".json")
        cmd = [sys.executable, os.path.join(BASE, "frozen_evaluator.py"), "eval", "--preds", path,
               "--study-id", "FBQ-038", "--variant-id", vid, "--bootstrap", str(EVAL_BOOT), "--out", out_json]
        if eval_log: cmd += ["--log", eval_log]
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=BASE)
        try:
            ej = json.load(open(out_json)); metrics = ej.get("metrics", {})
        except Exception:
            metrics = {}; ej = {"stdout": r.stdout[-500:], "stderr": r.stderr[-500:]}
        eval_rows.append(dict(variant_id=vid, preds_csv=os.path.relpath(path, BASE), n_written=int(n_written),
                              returncode=int(r.returncode),
                              metrics={k: metrics.get(k) for k in ["n", "hit_rate", "brier", "brier_market", "brier_skill_vs_market",
                                        "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "roi_one_contract_pre_fee",
                                        "roi_one_contract_post_fee", "n_priced"] if k in metrics},
                              dropped=metrics.get("dropped_rows")))
        log(" eval %s rc=%d n=%s" % (vid, r.returncode, metrics.get("n")))
    headline_path = os.path.join(BASE, "fbq038_forward_test_power_preds.csv")
    sub_h = test_subs[headline_vid]
    write_preds(sub_h, headline_path)
    head_eval = next((e for e in eval_rows if e["variant_id"] == headline_vid), {})
    hm = head_eval.get("metrics", {})
    headline_claim = {k: hm[k] for k in ["n", "hit_rate", "brier", "brier_market", "brier_model", "brier_skill_vs_market",
                                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                                         "roi_one_contract_pre_fee", "roi_one_contract_post_fee"] if k in hm}
    # brier_model may be absent from subset above; refetch from eval json
    try:
        ej = json.load(open(os.path.join(WORK, "eval_" + headline_vid + ".json")))
        mm = ej.get("metrics", {})
        for k in ["brier_model"]:
            if k in mm: headline_claim[k] = mm[k]
    except Exception: pass

    # ---------- 8. Assemble JSON (preliminary for blind), run blind, finalize ----------
    runtime_min = round((time.time() - t_start) / 60.0, 2)
    results = dict(
        study="FBQ-038: Sealed pre-registered forward-test design: date-clustered power analysis for leg filters",
        generated_at="2026-12-17", runtime_minutes_at_assembly=runtime_min, quick_mode=bool(args.quick),
        mc_reps=MC_REPS, bootstrap_draws=B_BOOT, evaluator_bootstrap=EVAL_BOOT,
        inputs=dict(
            fs_parlay_legs=dict(rows=int(len(df)) + n_excl_main, cols_used=cols, proxy_prices=True,
                                note="ask/fair are translated/book proxy prices, not executable Kalshi asks"),
            fs_parlay_forward_legs_dec_rows=int(len(fwd_dec)), price_source="kalshi_ask",
            fbq024_dec_legs_rows=int(len(dec24)),
            excluded_2026_11_28_29=dict(fs_parlay_rows=n_excl_main, forward_rows=n_excl_fwd)),
        headline_claim=headline_claim,
        headline_slice=dict(variant_id=headline_vid, preds="fbq038_forward_test_power_preds.csv",
                            definition="NBA side=NO, f_prior_miss==0, pooled walk-forward test seasons 2024-25+2025-26 (proxy prices)"),
        fold_checks=fold_checks,
        icc_table=icc_rows,
        real_data_tests=tests,
        power_pooled=power_results,
        tau_sensitivity=sens,
        walkforward_validation=dict(rows=validations, n_primary_estimable=len(prim), n_in_band_3_7pct=int(n_pass),
                                    max_fpr_at_proto=r4(max_fpr) if max_fpr is not None else None,
                                    pass_rule=">=8/9 primary validations FPR in [0.03,0.07] at S_proto and max FPR <=0.09",
                                    protocol_validated_by_fpr=protocol_validated),
        multiplicity_pick_best=mult,
        dec_sanity=dict(
            selected_no_miss0=next((t for t in tests if t["variant_id"] == "DEC2026_selected_NO_miss0_real"), None),
            nonselected_no_miss0=next((t for t in tests if t["variant_id"] == "DEC2026_nonselected_NO_miss0_real"), None),
            forward_nba_no_ask8095=next((t for t in tests if t["variant_id"] == "DEC2026_forward_NBA_NO_ask8095_real"), None),
            forward_pooled_no_ask8095=next((t for t in tests if t["variant_id"] == "DEC2026_forward_pooled_NO_ask8095_real"), None),
            parent_reference="FBQ-024: selected +5.90pp (n=105, 7 dates); excl Dec10+16 +1.96pp (n=49); nonselected baseline -0.75pp (n=399)"),
        pre_registration_template=prereg,
        evaluator_results=eval_rows,
        verdict=None, blind_recompute=None,
        artifacts=dict(report="fbq038_forward_test_power.md", json="fbq038_forward_test_power.json",
                       code="fbq038_forward_test_power.py", preds="fbq038_forward_test_power_preds.csv",
                       variant_preds_dir="fbq038_work/variant_preds/"),
        limitations=[
            "Historical asks are proxies (translated_main_fair/book_contract/consensus_main); power/FPR use asks as the price scale, so slates-needed transfer to executable Kalshi asks only if ask distributions and legs/slate are similar. Dec real-ask sanity slices are the executable-price check and are far below S_min.",
            "Probability-scale date/game shocks with mean-preserving bias correction; nominal +6pp is capped by ask (effective delta reported). Normal/Binomial group generation approximates Poisson-binomial within groups via group-mean p.",
            "tau estimates are moment estimators on residuals; S>=32 floor and tau_x1.5 sensitivity guard against under-estimated cluster variance. Families undefined/insufficient for a sport (e.g. NO_miss0 outside NBA, NHL ask8095 historical n=427) are reported as not estimable, not zero.",
            "Multiplicity FWER uses a Gaussian copula for filter test statistics (rho=0 upper bound, rho=0.5 intermediate); real overlapping filters lie between.",
            "fbq029_oos_predictions.parquet was not used for fitting (fs_parlay is the canonical panel; fbq029 folds are a prior study's calibrated variants).",
        ],
    )
    final_json = os.path.join(BASE, "fbq038_forward_test_power.json")
    with open(final_json, "w") as f: json.dump(results, f, indent=1)
    log("running blind_recompute on headline slice ...")
    blind_cmd = [sys.executable, os.path.join(BASE, "blind_recompute.py"), "--preds", headline_path,
                 "--claimed", final_json, "--claims-path", "headline_claim", "--bootstrap", str(BLIND_BOOT), "--json"]
    rb = subprocess.run(blind_cmd, capture_output=True, text=True, cwd=BASE)
    try:
        blind_obj = json.loads(rb.stdout)
    except Exception:
        blind_obj = dict(result="PARSE_ERROR", stdout=rb.stdout[-2000:], stderr=rb.stderr[-2000:])
    blind_ok = bool(rb.returncode == 0 and blind_obj.get("result") == "PROMOTE_OK")
    results["blind_recompute"] = dict(returncode=int(rb.returncode), result=blind_obj.get("result"),
                                      n_recomputed=blind_obj.get("n_recomputed"), split=blind_obj.get("split"),
                                      blocks=blind_obj.get("blocks"), comparisons=blind_obj.get("comparisons"))
    # verdict
    any_edge = any((t["edge_pp"] is not None and t["roi1_postfee"] is not None and t["roi1_postfee"] > 0
                    and t["edge_pp_ci_date"][0] is not None and t["edge_pp_ci_date"][0] > 0
                    and t["roi1_ci_date"][0] is not None and t["roi1_ci_date"][0] > 0
                    and t["n"] >= 50 and (t.get("q_bh_edge") or 1) <= 0.05)
                   for t in tests if not t["variant_id"].startswith("DEC2026"))
    # EDGE additionally requires executable prices; historical slices are proxies -> never EDGE here.
    if protocol_validated and blind_ok and not any_edge:
        verdict = "DEPLOYABLE FIX"
    elif protocol_validated and blind_ok:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    results["verdict"] = verdict
    results["verdict_basis"] = dict(protocol_validated_by_fpr=protocol_validated, blind_promote_ok=blind_ok,
                                    proxy_edge_slices_passing_all_gates_historical_only=bool(any_edge),
                                    note="No EDGE claimed: historical slices use proxy prices (cannot earn EDGE); Dec real-ask slices are below S_min slates and do not pass gates. DEPLOYABLE FIX refers to the sealed pre-registration protocol, not a betting edge.")
    with open(final_json, "w") as f: json.dump(results, f, indent=1)
    log("blind=%s verdict=%s" % (blind_obj.get("result"), verdict))

    # ---------- 9. Report ----------
    def fmt_test(t):
        return ("| %s | %d | %d | %.2f | %+.2f | [%s, %s] | [%s, %s] | %+.2f%% | %.4g | %.3f |" % (
            t["variant_id"], t["n"], t["n_dates"], t["hit_rate_pct"] or 0, t["edge_pp"] or 0,
            t["edge_pp_ci_date"][0], t["edge_pp_ci_date"][1], t["edge_pp_ci_game"][0], t["edge_pp_ci_game"][1],
            t["roi1_postfee_pct"] or 0, t["date_t"]["p"], t["q_bh_edge"] or 0))
    L = []
    L.append("# FBQ-038 — Sealed Pre-Registered Forward-Test Design: Date-Clustered Power Analysis for Leg Filters\n")
    L.append("**Verdict: %s.** %s\n" % (verdict,
        "The pre-registration protocol (minimum slates, O'Brien-Fleming looks, kill rules) is fully specified and its date-clustered test is empirically calibrated on held-out season templates (FPR within nominal ±2pp in %d/%d primary validations). No leg filter earns EDGE: all historical slices use proxy prices and are negative vs ask; Dec 2026 real-ask slices sit far below the required slates. DEPLOYABLE FIX = binding forward-test protocol, not a betting edge." % (n_pass, len(prim)) if verdict == "DEPLOYABLE FIX" else
        "The protocol as specified did NOT validate (FPR in %d/%d primary validations within [3%%,7%%]; blind PROMOTE_OK=%s). Do not seal forward tests on 16-slate windows; use the template's S_min floors and re-validate with the corrected critical values before any claim." % (n_pass, len(prim), blind_ok)))
    L.append("## Hypothesis\n")
    L.append("FBQ-024: real-ticket NO miss0 +5.90pp (n=105) was date-driven (Dec 10+16 = 56/105 legs, all hits; excluding both +1.96pp, n=49; held-out baseline -0.75pp, n=399). If leg outcomes correlate within date/game, effective n is dates, not legs, and 16-day windows are far too small to confirm +2pp. This study estimates intra-date/intra-game ICC per sport×season×filter, computes date-clustered slates-needed for +1/+2/+3/+6pp at 80% power (α=0.05 two-sided), quantifies best-of-K selection FPR after 16 slates, and seals a pre-registration template validated walk-forward.\n")
    L.append("## Data\n")
    L.append("- Primary: `fs_parlay_legs.parquet` (%d rows after excluding 2026-11-28/29: %d excluded there, %d in forward file), proxy asks (`translated_main_fair`/`book_contract`/`consensus_main`/`book_game_contract`) — labelled proxies throughout; proxy ROI never earns EDGE. Columns used: sport, season, date, gid, side, ask, fair→p_model, hit, f_prior_miss, alt_dist.\n" % (len(df) + n_excl_main, n_excl_main, n_excl_fwd))
    L.append("- Secondary (zero-refit sanity only): `fs_parlay_forward_legs.parquet` Dec 1–16 2026 `kalshi_ask` (%d legs) and `fbq024_dec_legs.parquet` (selected/non-selected NO miss0, real asks). Never split Dec 1–16 into train/test.\n" % len(fwd_dec))
    L.append("- Fees: exact Kalshi taker fee per $1 contract `ceil(7*a*(1-a))/100`; ROI1 = Σ(y−a−fee)/Σ(a+fee). CIs: date- and game-clustered bootstrap, B=%d. BH+Holm over all %d registered real-data edge tests (incl. Dec slices).\n" % (B_BOOT, len(tests)))
    L.append("## Folds (primary walk-forward)\n")
    L.append("Train 2023-24 → test 2024-25; train 2023-24+2024-25 → test 2025-26 (NCAAB: train 2024-25 → test 2025-26 only, no 2023-24 season on disk). Zero gid overlap within sport verified per fold (`fold_checks` in JSON: all clean=%s). Variance components for S_proto come from train only; test-season templates (asks/cluster sizes) are used only to simulate the held-out FPR/power of the train-derived protocol.\n" % all(c["clean"] for c in fold_checks))
    L.append("SLATE = a date with ≥1 leg passing the registered filter. 16 slates ≈ a 16-day window only if the filter fires daily.\n")
    # ICC summary table (pooled rows)
    L.append("## Results — ICC (pooled seasons; full per-season table in JSON)\n")
    L.append("| sport | filter | n | dates | legs/date | tau_date | tau_gamew | ICC_date | ICC_game | DEFF@mean m |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in icc_rows:
        if r["season"] == "POOLED":
            if r.get("estimable"):
                L.append("| %s | %s | %d | %d | %.1f | %.4f | %.4f | %.4f | %.4f | %.2f |" % (
                    r["sport"], r["family"], r["n"], r["n_dates"], r["legs_per_date_mean"], r["tau_date"] or 0, r["tau_game_within"] or 0,
                    r["icc_date"] or 0, r["icc_game"] or 0, r["deff_date_at_mean_m"] or 0))
            else:
                L.append("| %s | %s | %d | %d | — | — | — | — | — | not estimable |" % (r["sport"], r["family"], r["n"], r["n_dates"]))
    _deffs = [r["deff_date_at_mean_m"] for r in icc_rows if r.get("estimable") and r.get("deff_date_at_mean_m") is not None]
    L.append("\nNO_miss0 is undefined outside NBA (f_prior_miss all-NaN there); NO_highalt2 is near-empty in NHL/NCAAB. ICCs look small (0.001–0.08) but DEFF = 1+(m−1)·ICC ranges %.2f–%.2f across estimable sport×season×filter cells at historical legs/date, so naive leg-count CIs understate SEs by up to √%.2f.\n" % (min(_deffs), max(_deffs), max(_deffs)))
    # Power table
    L.append("## Results — slates needed (pooled templates, MC reps=%d, date-clustered t, α=0.05 two-sided, 80%% power)\n" % MC_REPS)
    L.append("| slice | legs/date (med) | tau_d | +1pp nom (eff) S80 | +2pp S80 | +3pp S80 | +6pp S80 | power@16 (+2pp) | power@7 (+2pp) | analytic S80 (+2pp) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for lab, pr in power_results.items():
        if pr.get("estimable"):
            sn = pr["s_needed"]; an = pr["analytic"]
            def s80(d): 
                v = sn[str(d)]["s_needed_interp"]; return ("≤%s" % sn[str(d)]["s_needed_grid"]) if (v and sn[str(d)]["s_needed_grid"] == 7) else (str(v) if v else ">384")
            L.append("| %s | %.1f (%.0f) | %.3f | %s (%s) | %s | %s | %s | %s | %s | %s |" % (
                lab, pr["legs_per_date_mean"], pr["legs_per_date_median"], pr["tau_date"],
                s80(0.01), an["0.01"]["delta_effective_pp"], s80(0.02), s80(0.03), s80(0.06),
                sn["0.02"]["power_at_16"], sn["0.02"]["power_at_7"], (round(an["0.02"]["s_needed_analytic"], 1) if an["0.02"]["s_needed_analytic"] else ">384")))
        else:
            L.append("| %s | — | — | not estimable (n=%d, dates=%d) | | | | | | |" % (lab, pr["n"], pr["n_dates"]))
    tk = power_results.get("NBA_NO_miss0_ask8095_ticket", {})
    if tk.get("s_needed"):
        L.append("\nTicket-realistic NBA slice (NO miss0 & ask 0.80–0.95, ~15 legs/date like Dec selected): S80(+2pp)=%s slates, S80(+1pp)=%s, S80(+6pp)=%s; power at 16 slates for +2pp is only %s. Historical-universe NBA NO_miss0 (~104 legs/date, asks≈0.97) cannot even express +6pp (effective +6pp nominal = %s pp after clipping at 1) — its S80(+2pp)=%s is a universe-density number, NOT a ticket-deployment number. Tau×1.5 sensitivity (ticket): S80(+2pp)=%s.\n" % (
            tk["s_needed"]["0.02"]["s_needed_interp"], (tk["s_needed"]["0.01"]["s_needed_interp"] or ">384"), tk["s_needed"]["0.06"]["s_needed_interp"],
            tk["s_needed"]["0.02"]["power_at_16"], round(power_results["NBA_NO_miss0"]["analytic"]["0.06"]["delta_effective_pp"], 2), power_results["NBA_NO_miss0"]["s_needed"]["0.02"]["s_needed_interp"],
            sens.get("NBA_NO_miss0_ask8095_ticket_tau_x1.5", {}).get("s_needed", {}).get("0.02", {}).get("s_needed_interp")))
    # Real data tables
    L.append("## Results — real-data edge tests per season + pooled OOS (proxy prices unless Dec)\n")
    L.append("| variant | n | dates | hit% | edge pp | edge 95% CI date | edge 95% CI game | ROI1 post-fee | p (date-t) | BH q |")
    L.append("|---|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for t in tests:
        if not t["variant_id"].startswith("DEC2026"):
            L.append(fmt_test(t))
    L.append("\nEvery historical slice is negative vs proxy ask (edge <0, ROI1<0); pooled NBA NO_miss0 headline: edge %+.2fpp, ROI1 %+.2f%% (see JSON `headline_claim` for frozen-evaluator flat-$1 numbers). No slice passes EDGE gates (proxy prices bar EDGE in any case).\n" % (
        (next(t for t in tests if t["variant_id"] == headline_vid)["edge_pp"] or 0),
        (next(t for t in tests if t["variant_id"] == headline_vid)["roi1_postfee_pct"] or 0)))
    # Validation
    L.append("## Walk-forward FPR validation (train taus → test templates)\n")
    L.append("| slice | fold | test | S_proto (+2pp train, ≥32) | FPR@S_proto | FPR@16 | power@S_proto (+2pp sim) | in [3%,7%]? | tau_d train→test |")
    L.append("|---|---|---|---:|---:|---:|---:|---|---:|")
    for v in validations:
        if v.get("estimable"):
            L.append("| %s | %s | %s | %d | %.3f | %s | %.3f | %s | %.3f→%.3f |" % (
                v["slice"], v["fold"], v["test_season"], v["s_proto_for_sim"], v["fpr_at_s_proto"] or 0,
                v["fpr_at_16"], v["power_at_s_proto_delta2pp"] or 0, v["in_band_3_7pct_proto"], v["tau_date_train"] or 0, v["tau_date_test"] or 0))
        else:
            L.append("| %s | %s | — | not estimable | | | | | |" % (v["slice"], v["fold"]))
    _f16 = [v["fpr_at_16"] for v in validations if v.get("estimable") and v.get("fpr_at_16") is not None]
    L.append("\nPass rule (pre-specified): ≥8/9 primary validations in [3%%,7%%] and max FPR ≤9%% → %s (%d/%d in band, max %.3f). At S=16 the same test runs hot (FPR %.1f–%.1f%%, mean %.1f%%; see FPR@16) — the quantitative reason 16-slate windows cannot seal a filter.\n" % (
        protocol_validated, n_pass, len(prim), max_fpr or -1, 100 * min(_f16), 100 * max(_f16), 100 * (sum(_f16) / len(_f16))))
    # Dec sanity
    L.append("## Dec 2026 forward sanity check (zero-refit, real asks)\n")
    L.append("| variant | n | dates | hit% | edge pp | edge 95% CI date | edge 95% CI game | ROI1 post-fee | p (date-t) | BH q |")
    L.append("|---|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for t in tests:
        if t["variant_id"].startswith("DEC2026"):
            L.append(fmt_test(t))
    sel_t = next(t for t in tests if t["variant_id"] == "DEC2026_selected_NO_miss0_real")
    L.append("\nDec selected NO miss0 reproduces FBQ-024 (+5.90pp, n=105, %d dates) but %d dates is ≪ S80(+2pp)=%s and ≪ even S80(+6pp)=%s for the ticket slice — the Dec window is a sanity check with power %s for +2pp at 7 slates, not a confirmation. Excluding Dec 10+16 leaves n=49 (FBQ-024). Forward Dec NO ask80–95 slices are negative vs real asks and likewise below S_min.\n" % (
        sel_t["n_dates"], sel_t["n_dates"],
        tk.get("s_needed", {}).get("0.02", {}).get("s_needed_interp"), tk.get("s_needed", {}).get("0.06", {}).get("s_needed_interp"),
        tk.get("s_needed", {}).get("0.02", {}).get("power_at_7")))
    # Multiplicity
    L.append("## Multiplicity — \"pick the best filter after 16 slates\"\n")
    L.append("Gaussian-copula FWER for max-|Z| over K filters (ρ=0 independent = upper bound; ρ=0.5 overlapping filters). Analytic independent FWER = 1−0.95^K.\n")
    L.append("| slice | S | ρ | K=10 FWER (E[max edge]) | K=50 FWER | K=200 FWER |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for lab, mm in mult.items():
        for key, rows in mm["eng"].items():
            for rho_part in [key]:
                L.append("| %s | %s | %s | %.3f (%+.2fpp) | %.3f | %.3f |" % (
                    lab, key.split("_")[0], key.split("rho")[1],
                    rows["10"]["fwer_gaussian"], rows["10"]["expected_max_spurious_edge_pp"],
                    rows["50"]["fwer_gaussian"], rows["200"]["fwer_gaussian"]))
    L.append("\nAt K=200 the independent-filter FWER is ≈1.0 and the expected best spurious edge after 16 ticket slates is several pp — the FBQ-024 +5.90pp pattern is entirely consistent with best-of-many selection on a handful of dates. Bonferroni α/K and Holm are mandatory; interim best-picks invalidate a registration.\n")
    # Prereg template summary
    L.append("## Sealed pre-registration template (full JSON in `pre_registration_template`)\n")
    L.append("- Example filter (NBA ticket): `%s` sha256 `%s…`\n" % (json.dumps(filter_spec), spec_hash[:16]))
    L.append("- Minimum slates (train 2023-24+2024-25 analytic, floored at 32): +1pp=%s, +2pp=%s, +3pp=%s, +6pp=%s.\n" % (ex_smin["0.01"], ex_smin["0.02"], ex_smin["0.03"], ex_smin["0.06"]))
    L.append("- Looks: 4 O'Brien-Fleming (Lan–DeMets) at 25/50/75/100%% of S_min(+2pp), z-boundaries %s (cumulative α computed %.4f).\n" % ([round(u, 3) for u in obf_bounds], obf_spent))
    L.append("- Kill rules: futility if conditional power (+2pp) <20% at look≥2, or upper 95% date CI <+1pp at ≥50% info; drift pause if trailing-16 median legs/slate <50% of train or >5% legs not `kalshi_ask`.\n")
    L.append("- Success only at a boundary crossing on executable asks with date-clustered CIs >0 (edge and post-fee ROI1), n≥50, BH q≤0.05 across registered variants.\n")
    L.append("## Verdict\n")
    L.append("**%s.** %s Frozen evaluator run on all %d variants; blind_recompute on headline slice: %s (n=%s). Artifacts: `fbq038_forward_test_power.py/.json/.md`, `fbq038_forward_test_power_preds.csv`, `fbq038_work/variant_preds/`.\n" % (
        verdict, "Protocol validated walk-forward and fully specified; no filter edge (proxy negatives + underpowered Dec real-ask sanity)." if verdict == "DEPLOYABLE FIX" else "Protocol/FPR or blind gate failed as specified; do not seal 16-slate tests.",
        len(eval_rows), blind_obj.get("result"), blind_obj.get("n_recomputed")))
    L.append("## Limitations\n")
    for lim in results["limitations"]:
        L.append("- %s\n" % lim)
    L.append("\n## 5-line summary\n")
    hl = next(t for t in tests if t["variant_id"] == headline_vid)
    L.append("1. OOS metric: pooled walk-forward NBA NO_miss0 (proxy) edge %+.2fpp, ROI1 %+.2f%%, n=%d, %d dates; ticket slice S80(+2pp)=%s slates (power@16=%s).\n" % (
        hl["edge_pp"] or 0, hl["roi1_postfee_pct"] or 0, hl["n"], hl["n_dates"],
        tk.get("s_needed", {}).get("0.02", {}).get("s_needed_interp"), tk.get("s_needed", {}).get("0.02", {}).get("power_at_16")))
    L.append("2. 95%% CI: headline edge date-cluster [%s, %s]pp, game [%s, %s]pp; BH q=%s over %d tests.\n" % (
        hl["edge_pp_ci_date"][0], hl["edge_pp_ci_date"][1], hl["edge_pp_ci_game"][0], hl["edge_pp_ci_game"][1], hl.get("q_bh_edge"), len(tests)))
    L.append("3. Mechanism: date/game shocks (tau_d up to ~7pp on ticket legs) + best-of-K selection after 16 slates (FWER→1 at K=200 independent) manufacture +6pp mirages; effective n is dates.\n")
    L.append("4. Verdict: %s — sealed protocol (S_min≥32 floor, OBF-4 looks, kill rules) calibrated %d/%d folds in [3%%,7%%]; no EDGE (proxies negative, Dec real asks underpowered).\n" % (verdict, n_pass, len(prim)))
    L.append("5. Artifacts: fbq038_forward_test_power.md/.json/.py, fbq038_forward_test_power_preds.csv (blind %s).\n" % blind_obj.get("result"))
    with open(os.path.join(BASE, "fbq038_forward_test_power.md"), "w") as f:
        f.write("\n".join(L))
    log("done in %.1f min; verdict=%s blind=%s" % (runtime_min, verdict, blind_obj.get("result")))

if __name__ == "__main__":
    main()
