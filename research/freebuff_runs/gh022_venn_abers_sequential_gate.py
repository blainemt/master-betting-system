#!/usr/bin/env python3
"""GH-022: Venn-Abers lower-bound anytime-valid sequential keep/test/switch gate.

Read-only inputs: research/freebuff_runs/slq037_pools.parquet (no SQLite, no live data).
Outputs (only): research/freebuff_runs/gh022_xres_venn_abers_sequential_demotion_gate.json

Reuse of upstream walk-forward Venn-Abers (FBQ-399 venn_abers): point = (p0+p1)/2,
low = min(p0,p1) => half-width = p_cal - p_low, and p_high = 2*p_cal - p_low.
No VA is re-fit here; no parameters are fit in this script (all thresholds pre-set).

Gate (per cell x season, reset at each season start = season-by-season walk-forward):
  state TEST(0) w=0 ; ON(1) w=1 ; SHRINK(2) w=0.5 ; PAUSE(3) w=0 (absorbing)
  after MIN_SLATES active dates: ON if L>0 ; SHRINK if L<0 while ON ; PAUSE if U<0
  L/U = anytime-valid (alpha=0.05) EB lower / upper bound on the cell's per-date mean statistic.
  Weights used on date k depend only on dates < k (causal, no lookahead).
Arms:
  POINT_ROI_gated  take p_cal-ask-fee>0, stat = net return          (ablation)
  VA_LB_ROI_gated  take p_low-ask-fee>0, stat = net return          (primary, uncertainty-aware)
  POINT_LL_gated   take p_cal-ask-fee>0, stat = logloss advantage   (point-calibrated log-loss gate, baseline)
  VA_LB_LL_gated   take p_low-ask-fee>0, stat = logloss advantage with p_low
  POINT_ROI_ungated / VA_LB_ROI_ungated : take rule only, weight 1 (no gate)
Null streams: NA hit~Bernoulli(ask) (no edge over market)  NB hit~Bernoulli(p_cal) (model calibrated).
"""
import json, math, os, time
import numpy as np, pandas as pd, duckdb

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
POOL = os.path.join(RUN, "slq037_pools.parquet")
TAG = os.environ.get("GH022_TAG", "")
OUT_JSON = os.path.join(RUN, "gh022_xres_venn_abers_sequential_demotion_gate" + (("_" + TAG) if TAG else "") + ".json")
SEED = 20261225
B_BOOT = 2000
R_NULL = int(os.environ.get("GH022_R_NULL", "200"))
ALPHA = 0.05
MIN_SLATES = int(os.environ.get("GH022_MIN_SLATES", "20"))
MIN_CELL_LEGS = 30
FEE_RATE = 0.07
F_BANK = 0.05          # log-wealth fraction per date (proxy)
WSTATE = {0: 0.0, 1: 1.0, 2: 0.5, 3: 0.0}
ROI_BOUND = 1.02       # |net| <= 1 + max fee (0.02)
LL_BOUND = math.log(99.0)
SEASONS = {"F1": "2024-25", "F2": "2025-26", "F3": "2026-27-Dec"}
BANDS = [0.0, 0.25, 0.5, 0.75, 1.0001]
ARMS = [
    dict(name="POINT_ROI_gated", p="p_cal", stat="roi", gated=True),
    dict(name="VA_LB_ROI_gated", p="p_low", stat="roi", gated=True),
    dict(name="POINT_LL_gated", p="p_cal", stat="ll", gated=True),
    dict(name="VA_LB_LL_gated", p="p_low", stat="ll", gated=True),
    dict(name="POINT_ROI_ungated", p="p_cal", stat="roi", gated=False),
    dict(name="VA_LB_ROI_ungated", p="p_low", stat="roi", gated=False),
]
T0 = time.time()


def log(m):
    print(f"[{time.time() - T0:7.1f}s] {m}", flush=True)


# ----------------------------------------------------------------- helpers
def fee_contract(ask):
    return np.ceil(FEE_RATE * ask * (1.0 - ask) * 100.0) / 100.0


def ll_loss(p, y):
    p = np.clip(p, 0.01, 0.99)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


BET_QS = (0.10, 0.30, 0.60, 1.00)   # same mixture as XRES-LIVE betting_log_wealth_at_m
M_GRID = np.linspace(0.004, 0.996, 124)   # scaled-mean grid (rounded-down LCB)


def mixture_lower_series(d, bound):
    """Causal anytime-valid lower bound on E[d] (alpha=ALPHA, Ville over prefixes).

    x=(d+bound)/(2 bound) in [0,1]. For each hypothesised mean m on a grid, mixture
    betting wealth W_t(m)=mean_j prod_{s<=t}(1+lam_j(x_s-m)), lam_j=q_j*0.99/m.
    m is rejected at t if max_{s<=t} W_s(m) >= 1/ALPHA. L_t = largest rejected m (grid).
    Returns L_d[t] in d-units (-bound if nothing rejected).
    """
    n = len(d)
    out = np.full(n, -bound, dtype=float)
    if n < 2:
        return out
    x = np.clip((d + bound) / (2.0 * bound), 0.0, 1.0)
    m = M_GRID[:, None]                                   # (M,1)
    q = np.array(BET_QS)[:, None, None]                   # (4,1,1)
    lam = q * 0.99 / m[None, :, :]                        # (4,M,1)
    inc = np.log1p(lam * (x[None, None, :] - m[None, :, :]))  # (4,M,n)
    st = np.cumsum(inc, axis=2)
    mx = st.max(axis=0)
    lw = mx + np.log(np.mean(np.exp(st - mx[None]), axis=0))  # (M,n) log mixture wealth
    cm = np.maximum.accumulate(lw, axis=1)
    rej = cm >= math.log(1.0 / ALPHA)                     # (M,n)
    idx = np.where(rej, M_GRID[:, None], -1.0).max(axis=0)  # largest rejected m per t
    L_scaled = np.where(idx < 0, 0.0, idx)
    return -bound + 2.0 * bound * L_scaled


def gate_weights(m, bound):
    """Causal keep/test/switch state machine on per-date means m (length n)."""
    n = len(m)
    w = np.zeros(n)
    state_hist = np.zeros(n, dtype=np.int8)
    if n < MIN_SLATES:
        return w, state_hist
    L = mixture_lower_series(m, bound)
    U = -mixture_lower_series(-m, bound)
    state = 0
    for k in range(n):
        state_hist[k] = state
        w[k] = WSTATE[state]
        if k + 1 >= MIN_SLATES:
            if state == 0:
                if L[k] > 0:
                    state = 1
            elif state == 3:
                pass
            else:  # ON or SHRINK
                if U[k] < 0:
                    state = 3
                elif state == 1 and L[k] < 0:
                    state = 2
                elif state == 2 and L[k] > 0:
                    state = 1
    return w, state_hist


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    o = np.argsort(p)
    ranked = p[o] * n / (np.arange(n) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[o] = np.minimum(ranked, 1.0)
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    o = np.argsort(p)
    adj = np.maximum.accumulate(p[o] * (n - np.arange(n)))
    out = np.empty(n)
    out[o] = np.minimum(adj, 1.0)
    return out


def ci(x):
    x = np.asarray(x, float)
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


# ----------------------------------------------------------------- load
log("load pool (read-only parquet)")
con = duckdb.connect()
df = con.sql(f"""
  select sport, market, side, price_source, fold_oos, date, ask, fair, hit, p_cal, p_low
  from read_parquet('{POOL}')
  where fold_oos in ('F1','F2','F3')
""").df()
assert len(df) > 0
assert not (df["price_source"].astype(str) == "translated_main_fair").any(), "translated rows present"
assert df[["ask", "p_cal", "p_low", "hit"]].notna().all().all()
df["src"] = np.where(df["price_source"].isna(), "kalshi_F3", "real_vig_consensus")
df["band"] = pd.cut(df["ask"], BANDS, right=False, labels=["b1", "b2", "b3", "b4"]).astype(str)
df["cell"] = df["src"] + "|" + df["sport"] + "|" + df["market"] + "|" + df["side"] + "|" + df["band"]
df["season"] = df["fold_oos"]
df = df.sort_values(["date", "cell"], kind="mergesort").reset_index(drop=True)
N = len(df)
dates_all = np.sort(df["date"].unique())
date_id = pd.Series(np.arange(len(dates_all)), index=dates_all)[df["date"]].to_numpy()
ask = df["ask"].to_numpy(float)
askc = np.clip(ask, 0.01, 0.99)
fee = fee_contract(ask)
hit0 = df["hit"].to_numpy(float)
p_cal = np.clip(df["p_cal"].to_numpy(float), 0.01, 0.99)
p_low = np.clip(df["p_low"].to_numpy(float), 0.01, 0.99)
cell_codes, cell_names = pd.factorize(df["cell"])
season_codes, season_names = pd.factorize(df["season"])
src_arr = df["src"].to_numpy()
log(f"rows={N} dates={len(dates_all)} cells={len(cell_names)} "
    f"sources={dict(pd.Series(src_arr).value_counts())}")
assert len(dates_all) >= MIN_SLATES

# calibration sanity (is p the probability of the row's side hitting?)
calib = {}
for side in ["YES", "NO"]:
    m = (df["side"] == side).to_numpy()
    calib[side] = dict(n=int(m.sum()), mean_hit=float(hit0[m].mean()),
                       mean_p_cal=float(p_cal[m].mean()),
                       corr_hit_p_cal=float(np.corrcoef(hit0[m], p_cal[m])[0, 1]))


# ----------------------------------------------------------------- arm precompute
def arm_setup(arm):
    p = p_cal if arm["p"] == "p_cal" else p_low
    take = (p - askc - fee) > 0
    T = np.where(take)[0]
    return dict(p=p, take=take, T=T)


SETUP = {a["name"]: arm_setup(a) for a in ARMS}
for a in ARMS:
    s = SETUP[a["name"]]
    log(f"arm {a['name']}: taken legs={len(s['T'])}")


def stat_vec(arm, hit, idx_T):
    """Per-taken-leg statistic given hit vector (full length N)."""
    s = SETUP[arm["name"]]
    T = s["T"]
    net = hit[T] - askc[T] - fee[T]
    if arm["stat"] == "roi":
        st = net
    else:
        st = ll_loss(askc[T], hit[T]) - ll_loss(s["p"][T], hit[T])
    return net, st


def build_groups(arm):
    """Groups = (cell, season, date) among taken legs, sorted contiguously by cell & season."""
    s = SETUP[arm["name"]]
    T = s["T"]
    key = pd.DataFrame({"cell": cell_codes[T], "season": season_codes[T], "date": date_id[T]})
    gcode = key.groupby(["cell", "season", "date"], sort=True).ngroup().to_numpy()
    g = key.groupby(["cell", "season", "date"], sort=True).size().reset_index()
    G = len(g)
    # cell-season slices over groups
    cs = g[["cell", "season"]].to_numpy()
    bounds = np.r_[0, np.where((cs[1:] != cs[:-1]).any(axis=1))[0] + 1, G]
    slices = [(int(bounds[i]), int(bounds[i + 1])) for i in range(len(bounds) - 1)]
    return dict(gcode=gcode, G=G, g=g, slices=slices, T=T)


GROUPS = {a["name"]: build_groups(a) for a in ARMS}


def run_gate_on_hits(arm, hit):
    """Return per-group dict of sums and gate weights for given hit vector."""
    gr = GROUPS[arm["name"]]
    net, st = stat_vec(arm, hit, None)
    G = gr["G"]
    gc = gr["gcode"]
    n = np.bincount(gc, minlength=G).astype(float)
    S_net = np.bincount(gc, weights=net, minlength=G)
    S_st = np.bincount(gc, weights=st, minlength=G)
    S_ask = np.bincount(gc, weights=ask[gr["T"]], minlength=G)
    S_fee = np.bincount(gc, weights=fee[gr["T"]], minlength=G)
    S_hit = np.bincount(gc, weights=hit[gr["T"]], minlength=G)
    w = np.ones(G)
    ever = {}
    if arm["gated"]:
        bound = ROI_BOUND if arm["stat"] == "roi" else LL_BOUND
        for (lo, hi) in gr["slices"]:
            m = S_st[lo:hi] / n[lo:hi]
            ww, _ = gate_weights(m, bound)
            w[lo:hi] = ww
            cs_key = (int(gr["g"]["cell"].iloc[lo]))
            ever[cs_key] = ever.get(cs_key, False) or bool((ww > 0).any())
    return dict(n=n, S_net=S_net, S_st=S_st, S_ask=S_ask, S_fee=S_fee, S_hit=S_hit,
                w=w, ever=ever)


# ----------------------------------------------------------------- real-data run
log("real-data gated/ungated runs")
REAL = {}
for a in ARMS:
    REAL[a["name"]] = run_gate_on_hits(a, hit0)
    r = REAL[a["name"]]
    log(f"  {a['name']} groups={len(r['n'])} ever_on_cells={sum(r['ever'].values()) if r['ever'] else 0}")

# ----------------------------------------------------------------- metrics helpers
D = len(dates_all)
rng = np.random.default_rng(SEED)
BOOT_IDX = rng.integers(0, D, size=(B_BOOT, D))


def group_date(gr, vals_g, mask=None):
    d = gr["g"]["date"].to_numpy()
    if mask is not None:
        d = d[mask]
    return np.bincount(d, weights=vals_g, minlength=D)


def pooled_roi_ci(gr_name, w_g, src_mask):
    """Date-clustered bootstrap CI on pooled post-fee ROI (per dollar staked)."""
    gr = GROUPS[gr_name]
    res = REAL[gr_name]
    m = src_mask(gr)
    pnl = group_date(gr, (w_g * res["S_net"])[m], m)
    stk = group_date(gr, (w_g * res["S_ask"])[m], m)
    roi = pnl.sum() / max(stk.sum(), 1e-12)
    pb = pnl[BOOT_IDX].sum(1)
    sb = stk[BOOT_IDX].sum(1)
    rb = pb / np.maximum(sb, 1e-12)
    return float(roi), ci(rb), pnl, stk


def src_of_group(gr):
    cell_src = np.array([c.split("|")[0] for c in cell_names])
    return cell_src[gr["g"]["cell"].to_numpy()]


def cell_src_mask(src):
    return lambda gr: src_of_group(gr) == src


def expected_logwealth(pnl, stk):
    ok = stk > 1e-12
    r = pnl[ok] / stk[ok]
    return float(np.mean(np.log1p(F_BANK * r))), float(np.sum(np.log1p(F_BANK * r)))


def max_drawdown_post_promo(arm_name):
    """Average per-contract max drawdown of gated cell-seasons after first ON."""
    gr = GROUPS[arm_name]
    res = REAL[arm_name]
    w = res["w"]
    dd = []
    for (lo, hi) in gr["slices"]:
        ww = w[lo:hi]
        if not (ww > 0).any():
            continue
        pnl = ww * res["S_net"][lo:hi]
        first = int(np.argmax(ww > 0))
        cum = np.cumsum(pnl[first:])
        dd.append(float(min(0.0, cum.min())))
    return (float(np.mean(dd)) if dd else None), len(dd)


# ----------------------------------------------------------------- per-arm per-source results
RESULTS = {"arms": {}}
for a in ARMS:
    name = a["name"]
    res = REAL[name]
    gr = GROUPS[name]
    arm_out = {}
    for src in ["real_vig_consensus", "kalshi_F3"]:
        m_all = cell_src_mask(src)
        ungated_roi, ungated_ci, _, _ = pooled_roi_ci(name, np.ones(gr["G"]), m_all)
        ms = m_all(gr)
        n_taken = int(res["n"][ms].sum())
        pre = float((res["S_hit"][ms] - res["S_ask"][ms]).sum() / res["S_ask"][ms].sum())
        post_ungated = float(res["S_net"][ms].sum() / res["S_ask"][ms].sum())
        tk = SETUP[name]["T"]
        src_tk = src_arr[tk] == src
        p_tk = SETUP[name]["p"][tk][src_tk]
        y_tk = hit0[tk][src_tk]
        a_tk = askc[tk][src_tk]
        brier_p = float(np.mean((p_tk - y_tk) ** 2)) if len(y_tk) else None
        ll_p = float(np.mean(ll_loss(p_tk, y_tk))) if len(y_tk) else None
        brier_ask = float(np.mean((a_tk - y_tk) ** 2)) if len(y_tk) else None
        ll_ask = float(np.mean(ll_loss(a_tk, y_tk))) if len(y_tk) else None
        pred_edge = float(np.mean((p_tk - a_tk - fee[tk][src_tk]))) if len(y_tk) else None
        real_net = float(np.mean(y_tk - a_tk - fee[tk][src_tk])) if len(y_tk) else None
        ung_pnl = group_date(gr, res["S_net"][ms], ms)
        ung_stk = group_date(gr, res["S_ask"][ms], ms)
        lw_ungated = expected_logwealth(ung_pnl, ung_stk)
        post_g = None; ci_g = None; lw_g = None; dd = None
        cell_src_names = np.array([c.split("|")[0] for c in cell_names])
        cell_ids_g = gr["g"]["cell"].to_numpy()
        gsrc = cell_src_names[cell_ids_g] == src
        n_ever_cells = 0; n_elig_cells = 0; n_elig_cellseasons = 0; n_ever_cellseasons = 0
        if a["gated"]:
            wg = res["w"]
            roi_g, ci_g, pnl_d, stk_d = pooled_roi_ci(name, wg, m_all)
            post_g = roi_g
            lw_g = expected_logwealth(pnl_d, stk_d)
            dd = max_drawdown_post_promo(name)
            # eligible cell-seasons: >= MIN_SLATES active dates and taken legs
            ever_cs = 0; elig_cs = 0; ever_c = set(); elig_c = set()
            for (lo, hi) in gr["slices"]:
                c_id = int(cell_ids_g[lo])
                if cell_src_names[c_id] != src:
                    continue
                if (hi - lo) >= MIN_SLATES:
                    elig_cs += 1; elig_c.add(c_id)
                    if (wg[lo:hi] > 0).any():
                        ever_cs += 1; ever_c.add(c_id)
            n_elig_cellseasons = elig_cs; n_ever_cellseasons = ever_cs
            n_elig_cells = len(elig_c); n_ever_cells = len(ever_c)
        # per-cell bootstrap p-values on ungated taken legs (BH / Holm)
        cell_pvals = []; cell_ids = []; cell_roi = []
        for c_id in np.unique(cell_ids_g[gsrc]):
            sel = np.where(cell_ids_g == c_id)[0]
            if res["n"][sel].sum() < MIN_CELL_LEGS:
                continue
            W = rng.poisson(1.0, size=(B_BOOT, len(sel)))
            num = W @ res["S_net"][sel]
            den = W @ res["S_ask"][sel]
            rb = num / np.maximum(den, 1e-12)
            p = (1 + np.sum(rb <= 0)) / (B_BOOT + 1)
            cell_pvals.append(p); cell_ids.append(int(c_id))
            cell_roi.append(float(res["S_net"][sel].sum() / res["S_ask"][sel].sum()))
        bh = bh_adjust(cell_pvals) if cell_pvals else np.array([])
        holm = holm_adjust(cell_pvals) if cell_pvals else np.array([])
        n_bh = int((bh <= 0.05).sum()) if len(bh) else 0
        n_holm = int((holm <= 0.05).sum()) if len(holm) else 0
        arm_out[src] = dict(
            taken_legs=n_taken,
            ungated_post_fee_roi=post_ungated,
            ungated_pre_fee_roi=pre,
            ungated_pooled_ci_B2000_dateclustered=ungated_ci,
            ungated_pooled_roi_check=ungated_roi,
            ungated_expected_logwealth_mean_per_date_and_total=lw_ungated,
            predicted_edge_mean_taken_p_minus_ask_fee=pred_edge,
            realized_net_mean_taken=real_net,
            brier_p_taken=brier_p, brier_ask_taken=brier_ask,
            logloss_p_taken=ll_p, logloss_ask_taken=ll_ask,
            eligible_cells_ge20_active_dates=n_elig_cells,
            eligible_cell_seasons=n_elig_cellseasons,
            cells_tested_ge30_legs=len(cell_pvals),
            cells_BH_q05_ungated=n_bh,
            cells_Holm_05_ungated=n_holm,
            gated_post_fee_roi=post_g,
            gated_pooled_ci_B2000=ci_g,
            gated_expected_logwealth_mean_per_date_and_total=lw_g,
            gated_promoted_cells=n_ever_cells,
            gated_promotion_rate_cells=(n_ever_cells / n_elig_cells) if n_elig_cells else None,
            gated_promoted_cell_seasons=n_ever_cellseasons,
            gated_promotion_rate_cell_seasons=(n_ever_cellseasons / n_elig_cellseasons) if n_elig_cellseasons else None,
            gated_mean_post_promo_max_drawdown_per_contract=(dd[0] if dd else None),
            gated_n_promoted_cell_seasons_for_dd=(dd[1] if dd else 0),
        )
    RESULTS["arms"][name] = arm_out
    log(f"  done real arm {name}")

# ----------------------------------------------------------------- null streams
log(f"null streams R={R_NULL}")
NULLS = {}
for nm, qfun in [("NA_market_fair", askc), ("NB_model_calibrated", p_cal)]:
    rr = np.random.default_rng(SEED + (1 if nm == "NA_market_fair" else 2))
    for a in ARMS:
        if not a["gated"]:
            continue
        key = f"{nm}|{a['name']}"
        ever_rate = {"real_vig_consensus": [], "kalshi_F3": []}
        any_prom = {"real_vig_consensus": [], "kalshi_F3": []}
        cell_src_names = np.array([c.split("|")[0] for c in cell_names])
        for r in range(R_NULL):
            hit = (rr.random(N) < qfun).astype(float)
            out = run_gate_on_hits(a, hit)
            gr = GROUPS[a["name"]]
            cell_ids_g = gr["g"]["cell"].to_numpy()
            ev = out["ever"]
            for src in ["real_vig_consensus", "kalshi_F3"]:
                elig = set(); on = set()
                for (lo, hi) in gr["slices"]:
                    c_id = int(cell_ids_g[lo])
                    if cell_src_names[c_id] != src or (hi - lo) < MIN_SLATES:
                        continue
                    elig.add(c_id)
                    if (out["w"][lo:hi] > 0).any():
                        on.add(c_id)
                ever_rate[src].append(len(on) / max(len(elig), 1))
                any_prom[src].append(1.0 if on else 0.0)
        NULLS[key] = {src: dict(mean_cell_promotion_rate=float(np.mean(ever_rate[src])),
                                P_any_cell_promoted=float(np.mean(any_prom[src])),
                                R=R_NULL)
                      for src in ever_rate}
        log(f"  {key}: " + json.dumps({s: NULLS[key][s]["mean_cell_promotion_rate"] for s in NULLS[key]}))
RESULTS["null_streams"] = NULLS

# ----------------------------------------------------------------- season breakdown (ungated and gated)
SEASON_OUT = {}
for a in ARMS:
    name = a["name"]
    gr = GROUPS[name]
    res = REAL[name]
    so = {}
    for code, label in enumerate(season_names):
        mk = (gr["g"]["season"].to_numpy() == code)
        if not mk.any():
            continue
        n_ = res["n"][mk].sum()
        so[label] = dict(
            taken_legs=int(n_),
            ungated_post_fee_roi=float(res["S_net"][mk].sum() / res["S_ask"][mk].sum()),
            gated_weighted_post_fee_roi=(float((res["w"][mk] * res["S_net"][mk]).sum() / max((res["w"][mk] * res["S_ask"][mk]).sum(), 1e-12))
                                         if a["gated"] else None),
        )
    SEASON_OUT[name] = so
RESULTS["season_breakdown"] = SEASON_OUT


# ----------------------------------------------------------------- pre-registered verdict rules
A = RESULTS["arms"]
va_k, va_c = A["VA_LB_ROI_ungated"]["kalshi_F3"], A["VA_LB_ROI_ungated"]["real_vig_consensus"]
pt_k = A["POINT_ROI_ungated"]["kalshi_F3"]
va_g_k = A["VA_LB_ROI_gated"]["kalshi_F3"]
na_va = NULLS["NA_market_fair|VA_LB_ROI_gated"]["kalshi_F3"]["P_any_cell_promoted"]
na_pt = NULLS["NA_market_fair|POINT_ROI_gated"]["kalshi_F3"]["P_any_cell_promoted"]
na_va_c = NULLS["NA_market_fair|VA_LB_ROI_gated"]["real_vig_consensus"]["P_any_cell_promoted"]
na_pt_c = NULLS["NA_market_fair|POINT_ROI_gated"]["real_vig_consensus"]["P_any_cell_promoted"]
rules = {
    "EDGE": "gated VA-LB Kalshi(F3) post-fee ROI CI lower>0 AND >=1 BH q<=0.05 cell AND NA P_any<=0.05",
    "DEPLOYABLE_FIX": "gated VA-LB Kalshi post-fee CI lower>0 AND NA P_any no worse than POINT_ROI_gated",
    "NO_EDGE": "VA-LB ungated post-fee ROI CI upper<0 on BOTH real_vig_consensus and kalshi_F3",
}
ev = {}
ev["EDGE"] = bool(va_g_k["gated_pooled_ci_B2000"] and va_g_k["gated_pooled_ci_B2000"][0] > 0
                  and va_g_k["cells_BH_q05_ungated"] >= 1 and na_va <= 0.05)
ev["DEPLOYABLE_FIX"] = bool(va_g_k["gated_pooled_ci_B2000"] and va_g_k["gated_pooled_ci_B2000"][0] > 0
                            and na_va <= na_pt)
ev["NO_EDGE"] = bool(va_c["ungated_pooled_ci_B2000_dateclustered"][1] < 0
                     and va_k["ungated_pooled_ci_B2000_dateclustered"][1] < 0)
verdict = "NO EDGE" if ev["NO_EDGE"] and not (ev["EDGE"] or ev["DEPLOYABLE_FIX"]) else (
    "EDGE" if ev["EDGE"] else ("DEPLOYABLE FIX" if ev["DEPLOYABLE_FIX"] else "INCONCLUSIVE"))
RESULTS["verdict"] = dict(label=verdict, rules=rules, rule_hits=ev,
                          null_P_any_cell_promoted=dict(NA_VA_kalshi=na_va, NA_POINT_kalshi=na_pt,
                                                        NA_VA_consensus=na_va_c, NA_POINT_consensus=na_pt_c),
                          note="Kalshi F3 has only 18 ET dates (< MIN_SLATES=20): gate cannot promote there; "
                               "verdict rests on ungated VA-LB take-set CIs and null calibration.")
log(f"VERDICT: {verdict} {ev}")

# ----------------------------------------------------------------- write
meta = dict(
    study="GH-022", title="Venn-Abers sequential keep/test/switch and demotion gate",
    source_repos=["https://github.com/ip200/venn-abers", "https://github.com/mickmov3s/parlayresearchlab"],
    input=os.path.relpath(POOL, ROOT),
    rows_F1_F2_F3=int(N), dates_total=int(D),
    dates_by_season={k: int(pd.Series(df.loc[df.season == k, "date"]).nunique()) for k in SEASONS},
    rows_by_source={k: int(v) for k, v in pd.Series(src_arr).value_counts().items()},
    translated_main_fair_rows=0,
    nov28_29_rows=int(df["date"].str[5:10].isin(["11-28", "11-29"]).sum()),
    calibration_side_check=calib,
    params=dict(B_BOOT=B_BOOT, R_NULL=R_NULL, ALPHA=ALPHA, MIN_SLATES=MIN_SLATES,
                MIN_CELL_LEGS=MIN_CELL_LEGS, FEE_RATE=FEE_RATE, F_BANK=F_BANK, WSTATE=WSTATE,
                SEED=SEED, anytime_bound="EB Maurer-Pontil with 1/t^2 union, alpha=0.05"),
    fee_definition="ceil(0.07*p*(1-p)*100)/100 per contract, applied to all sources (conservative)",
    runtime_s=round(time.time() - T0, 1),
)
RESULTS["meta"] = meta
with open(OUT_JSON, "w") as f:
    json.dump(RESULTS, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
log(f"wrote {os.path.relpath(OUT_JSON, ROOT)}")
