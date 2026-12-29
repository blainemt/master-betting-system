#!/usr/bin/env python3
"""SLQ-054 stage 2: (sigma, nu_df) regime x ticket-architecture matrix, real-ask taker ROI,
discrete $1-unit bankroll compounding shootout (paired circular block bootstrap), multiplicity,
XRES-033 noise-floor check, maker adverse-selection sensitivity, frozen_evaluator diagnostic.

Inputs (all new/derived, read-only):
  slq054_work/f3_panel.parquet, hist_nba_oos.parquet,
  slq054_work/train_insample_preds_for_cutoffs.parquet, hist_trainfold_insample_for_cutoffs.parquet
Output: slq054_work/stage2_results.json (compact summary; no raw row dumps).
"""
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
WORK = HERE / "slq054_work"
SEED = 54054
B_BOOT = 2000
BLOCK = 5
M_BASE = 0.25          # standard fractional Kelly
DAY_CAP = 0.25         # total daily exposure cap, fraction of start-of-day bankroll
B0_LIST = [10, 25, 50, 100, 250]
SYN_EDGE = 0.03        # synthetic positive-EV stress (labelled synthetic everywhere)
NOV = ["11-28", "11-29"]
rng = np.random.default_rng(SEED)
res = {"study": "SLQ-054", "seed": SEED, "B": B_BOOT, "block_len": BLOCK}


def fee(p):
    """Exact Kalshi taker fee: ceil(0.07 * p * (1-p) * 100) / 100 (per contract)."""
    p = np.asarray(p, float)
    return np.ceil(np.round(0.07 * p * (1 - p) * 100.0, 9)) / 100.0


# ----------------------------- load -----------------------------
f3 = pd.read_parquet(WORK / "f3_panel.parquet")
hist = pd.read_parquet(WORK / "hist_nba_oos.parquet")
cut_f3 = pd.read_parquet(WORK / "train_insample_preds_for_cutoffs.parquet")
cut_h = pd.read_parquet(WORK / "hist_trainfold_insample_for_cutoffs.parquet")

n_nov_f3 = int(f3["sd"].astype(str).str[5:10].isin(NOV).sum())
n_nov_hist = int(hist["date"].astype(str).str[5:10].isin(NOV).sum())
res["nov28_29_excluded"] = dict(f3_rows_in_scope=n_nov_f3, hist_rows_in_scope=n_nov_hist,
                                note="rows removed before any fit/score in stage1; residual count shown")


def cutoffs(cdf):
    out = {}
    for g, z in cdf.groupby("group"):
        out[g] = dict(sig_lo=float(np.quantile(z.sig, 1 / 3)), sig_hi=float(np.quantile(z.sig, 2 / 3)),
                      df_lo=float(np.quantile(z.df, 1 / 3)), df_hi=float(np.quantile(z.df, 2 / 3)),
                      sig_ref=float(np.median(z.sig)), n_train_insample=int(len(z)))
    return out


CUT_F3 = cutoffs(cut_f3)
CUT_H = {f: cutoffs(cut_h[cut_h.fold == f].rename(columns={"group": "group"})) for f in ["F1", "F2"]}


def regime(df_group, sig, dfv, cut):
    """Return (sigB, dfB, cell, sig_ref) with TRAINING-fold cutoffs. sigB 0=low sigma, dfB 0=low df (fat)."""
    sigB = np.zeros(len(sig), int)
    dfB = np.zeros(len(sig), int)
    sref = np.zeros(len(sig))
    for g in np.unique(df_group):
        m = df_group == g
        c = cut[g]
        sigB[m] = np.where(sig[m] <= c["sig_lo"], 0, np.where(sig[m] > c["sig_hi"], 2, 1))
        dfB[m] = np.where(dfv[m] <= c["df_lo"], 0, np.where(dfv[m] > c["df_hi"], 2, 1))
        sref[m] = c["sig_ref"]
    cell = np.array([f"sig{'LMH'[s]}_df{'LMH'[d]}" for s, d in zip(sigB, dfB)])
    return sigB, dfB, cell, sref


# ----------------------------- bet tables -----------------------------
# F3: both sides priced at real Kalshi asks; choose side with larger model EV after fee.
ya = f3["ya"].to_numpy(float)
na = f3["na"].to_numpy(float)
p = f3["p_model"].to_numpy(float)
y = f3["y_yes"].to_numpy(float)
cy = ya + fee(ya)
cn = na + fee(na)
ey = p - cy
en = (1 - p) - cn
side_yes = ey >= en
best = np.maximum(ey, en)
c = np.where(side_yes, cy, cn)
ps = np.where(side_yes, p, 1 - p)
hit = np.where(side_yes, y, 1 - y)
ask_side = np.where(side_yes, ya, na)
cand = (best > 0) & (c > 0) & (c < 1)
sig = f3["sig_g"].to_numpy(float)
dfv = f3["df_g"].to_numpy(float)
sigB, dfB, cell, sref = regime(f3["stat_group"].to_numpy(), sig, dfv, CUT_F3)
fat = (dfB == 0) & (sigB == 2)
thin = (dfB == 2) & (sigB == 0)
B3 = pd.DataFrame(dict(
    sd=f3["sd"].astype(str).to_numpy(), gid=f3["gid"].astype(str).to_numpy(),
    sport=f3["sport"].to_numpy(), group=f3["stat_group"].to_numpy(), cell=cell,
    yes=side_yes, ps=ps, c=c, hit=hit, ask_side=ask_side, ya=ya, na=na, p_yes=p,
    cand=cand, fat=fat, thin=thin, alt=f3["alt"].to_numpy(bool), ev=best,
    sig=sig, df=dfv, sref=sref, sigB=sigB, dfB=dfB,
    series=f3["series"].astype(str).to_numpy(), mid=f3["mid_yes"].to_numpy(float),
))
B3 = B3[np.isfinite(B3["c"])].reset_index(drop=True)
B3["n_legs_all"] = len(B3)
c3 = B3[B3.cand].copy()

# Historical NBA F1/F2: YES side only (only real-vig YES ask exists in fs_parlay_legs consensus_main).
hc = np.clip(hist["ask"].to_numpy(float), 0.0, 1.0)
hcost = hc + fee(hc)
hp = hist["p_yes"].to_numpy(float)
hev = hp - hcost
hgroup = ("NBA_" + hist["stat"].str.upper()).to_numpy()
H = hist.copy()
H["group"] = hgroup
H["cost"] = hcost
H["ev"] = hev
H["cand"] = (hev > 0) & (hcost > 0) & (hcost < 1)
for f in ["F1", "F2"]:
    m = (H.fold == f).to_numpy()
    sb, db, cl, sr = regime(H.loc[m, "group"].to_numpy(), H.loc[m, "sig"].to_numpy(float),
                            H.loc[m, "df"].to_numpy(float), CUT_H[f])
    H.loc[m, "cell"] = cl
    H.loc[m, "sigB"] = sb
    H.loc[m, "dfB"] = db
    H.loc[m, "sref"] = sr
H["fat"] = (H.dfB == 0) & (H.sigB == 2)
H["thin"] = (H.dfB == 2) & (H.sigB == 0)
H["ps"] = hp
H["hitv"] = H["hit"].astype(float)


# ----------------------------- clustered ROI bootstrap -----------------------------
def roi_boot(num, den, clusters, B=B_BOOT, rng=rng):
    labels, inv = np.unique(clusters, return_inverse=True)
    G = len(labels)
    cn = np.bincount(inv, weights=num, minlength=G)
    cd = np.bincount(inv, weights=den, minlength=G)
    idx = rng.integers(0, G, (B, G))
    rb = cn[idx].sum(1) / np.maximum(cd[idx].sum(1), 1e-12)
    pt = num.sum() / max(den.sum(), 1e-12)
    lo, hi = np.percentile(rb, [2.5, 97.5])
    return float(pt), float(lo), float(hi), float((rb <= 0).mean()), G, rb


def arm_stats(z, name, family):
    if len(z) < 20:
        return None
    num = (z["hit"].to_numpy(float) - z["c"].to_numpy(float))
    den = z["c"].to_numpy(float)
    pt, glo, ghi, pg, G, _ = roi_boot(num, den, z["gid"].to_numpy(str))
    _, dlo, dhi, pd_, D, _ = roi_boot(num, den, z["sd"].to_numpy(str))
    return dict(arm=name, family=family, n=int(len(z)), n_games=G, n_dates=int(z["sd"].nunique()),
                date_min=str(z["sd"].min()), date_max=str(z["sd"].max()),
                avg_cost=float(den.mean()), roi=pt,
                ci_game=[glo, ghi], p_game_le0=pg, ci_date=[dlo, dhi], p_date_le0=pd_,
                TOO_SHORT=bool(z["sd"].nunique() < 14))


ROI_ARMS = []
for cl in sorted(c3.cell.unique()):
    zc = c3[c3.cell == cl]
    ROI_ARMS.append(arm_stats(zc, f"F3|cell={cl}|ALL", "F3_ROI"))
    ROI_ARMS.append(arm_stats(zc[zc.yes], f"F3|cell={cl}|YES", "F3_ROI"))
    ROI_ARMS.append(arm_stats(zc[~zc.yes], f"F3|cell={cl}|NO", "F3_ROI"))
ROI_ARMS.append(arm_stats(c3, "F3|UNCONDITIONED_flat_all_pos_ev", "F3_ROI"))
ROI_ARMS.append(arm_stats(c3[c3.sport == "NBA"], "F3|sport=NBA|ALL", "F3_ROI"))
ROI_ARMS.append(arm_stats(c3[c3.sport == "NCAAB"], "F3|sport=NCAAB|ALL", "F3_ROI"))
# routed architectures (test arms)
ROUTE_ARMS = {
    "ROUTE_thin_lowsig_p>=0.70": c3[c3.thin & (c3.ps >= 0.70)],
    "ROUTE_fat_highsig_YES_ask[0.10,0.35]": c3[c3.fat & c3.yes & (c3.ya >= 0.10) & (c3.ya <= 0.35)],
    "ROUTE_fat_highsig_NO (veto test)": c3[c3.fat & (~c3.yes)],
    "ROUTE_fat_highsig_ALL (no veto)": c3[c3.fat],
}
for k, zz in ROUTE_ARMS.items():
    ROI_ARMS.append(arm_stats(zz, f"F3|{k}", "F3_ROUTE"))
ROI_ARMS = [a for a in ROI_ARMS if a is not None]

# historical NBA F1/F2 (YES side, real-vig consensus ask)
HIST_ROI = []
for f in ["F1", "F2"]:
    hf = H[(H.fold == f) & H.cand]
    for cl in sorted(H[H.fold == f].cell.unique()):
        zc = hf[hf.cell == cl]
        if len(zc) < 20:  # hard gate: cells with n<20 are not tested
            continue
        num = zc["hitv"].to_numpy(float) - zc["cost"].to_numpy(float)
        den = zc["cost"].to_numpy(float)
        pt, glo, ghi, pg, G, _ = roi_boot(num, den, zc["gid"].to_numpy(str))
        _, dlo, dhi, pdd, D, _ = roi_boot(num, den, zc["date"].to_numpy(str))
        HIST_ROI.append(dict(arm=f"HIST_{f}|cell={cl}|YES", n=int(len(zc)), n_games=G,
                             n_dates=int(zc["date"].nunique()), roi=pt, ci_game=[glo, ghi],
                             p_game_le0=pg, ci_date=[dlo, dhi], p_date_le0=pdd,
                             TOO_SHORT=bool(zc["date"].nunique() < 14)))
    # unconditioned flat benchmark
    num = hf["hitv"].to_numpy(float) - hf["cost"].to_numpy(float)
    den = hf["cost"].to_numpy(float)
    pt, glo, ghi, pg, G, _ = roi_boot(num, den, hf["gid"].to_numpy(str))
    _, dlo, dhi, pdd, D, _ = roi_boot(num, den, hf["date"].to_numpy(str))
    HIST_ROI.append(dict(arm=f"HIST_{f}|UNCONDITIONED_flat_YES_pos_ev", n=int(len(hf)), n_games=G,
                         n_dates=int(hf["date"].nunique()), roi=pt, ci_game=[glo, ghi], p_game_le0=pg,
                         ci_date=[dlo, dhi], p_date_le0=pdd, TOO_SHORT=bool(hf["date"].nunique() < 14)))

# historical Brier / log-loss of FBQ-474 head vs B1 and vs zero-vig market fair, per cell & overall
HIST_SCORE = []
for (f, stat), z in H.groupby(["fold", "stat"]):
    lm = (z.p_yes - z.hitv) ** 2
    lb = (z.p_b1 - z.hitv) ** 2
    lf = (np.clip(z.fair, 1e-6, 1 - 1e-6) - z.hitv) ** 2
    dd = (lm - lb).to_numpy(float)
    dfm = (lm - lf).to_numpy(float)
    _, lo, hi, _, G, rb = roi_boot(dd, np.ones(len(dd)), z.gid.to_numpy(str))
    # rb = game-cluster bootstrap distribution of mean loss difference (model - B1)
    pg = float((rb >= 0).mean())  # P(model NOT better than B1)
    HIST_SCORE.append(dict(fold=f, stat=stat, n=int(len(z)), n_games=G,
                           brier_model=float(lm.mean()), brier_b1=float(lb.mean()),
                           brier_fair=float(lf.mean()),
                           dBrier_model_minus_b1=float(dd.mean()), ci_game=[lo, hi],
                           p_model_not_better_than_b1=pg,
                           dBrier_model_minus_fair=float(dfm.mean())))

# ----------------------------- compounding shootout -----------------------------
# Day ordering for F3 (ET slate dates). Bets per date padded to K.
dates = sorted(c3["sd"].unique())
D = len(dates)
didx = {d: i for i, d in enumerate(dates)}
K = int(c3.groupby("sd").size().max())
cc = c3.copy()
cc["di"] = cc["sd"].map(didx)
cc = cc.sort_values(["di", "ev"], ascending=[True, False]).reset_index(drop=True)
cc["rank"] = cc.groupby("di").cumcount()
tail = np.clip((cc.df.to_numpy(float) - 2.0) / cc.df.to_numpy(float), 0.1, 1.0)
scale = np.clip(cc.sref.to_numpy(float) / np.maximum(cc.sig.to_numpy(float), 1e-9), 0.5, 1.0)
fk = np.maximum(0.0, (cc.ps.to_numpy(float) - cc.c.to_numpy(float)) / (1 - cc.c.to_numpy(float)))
veto = cc.fat.to_numpy(bool) & (~cc.yes.to_numpy(bool))
base = {
    "S1_fracKelly": fk,
    "S2_tailDisc": fk * tail,
    "S3_tail+scale+fatNOveto": fk * tail * scale,
}
mask = {
    "S0_flat$1": np.ones(len(cc), bool),
    "S1_fracKelly": np.ones(len(cc), bool),
    "S2_tailDisc": np.ones(len(cc), bool),
    "S3_tail+scale+fatNOveto": ~veto,
}


def to_mat(vec, fill=0.0):
    M = np.full((D, K), fill, float)
    M[cc["di"].to_numpy(int), cc["rank"].to_numpy(int)] = vec
    return M


Cmat = to_mat(cc.c.to_numpy(float), 1.0)
RANKm = to_mat(cc["rank"].to_numpy(float), 1e9)
HITreal = to_mat(cc.hit.to_numpy(float), 0.0)
# synthetic world: outcome ~ Bernoulli(clip(ps + 3pp)) per bet; labelled synthetic
ps_syn = np.clip(cc.ps.to_numpy(float) + SYN_EDGE, 0, 1)
hit_syn = (rng.random(len(cc)) < ps_syn).astype(float)
HITsyn = to_mat(hit_syn, 0.0)
MASKm = {k: to_mat(v.astype(float), 0.0) > 0.5 for k, v in mask.items()}
BASEm = {k: to_mat(v, 0.0) for k, v in base.items()}

# paired circular block bootstrap of dates (same index path for every strategy & world)
nblk = math.ceil(D / BLOCK)
starts = rng.integers(0, D, (B_BOOT, nblk))
IDX = np.zeros((B_BOOT, D), int)
for b in range(B_BOOT):
    seq = np.concatenate([(s + np.arange(BLOCK)) % D for s in starts[b]])
    IDX[b] = seq[:D]


def sim(strategy, hitM, B0, m=M_BASE, cap_frac=DAY_CAP):
    Bc = np.full(B_BOOT, float(B0))
    peak = Bc.copy()
    maxdd = np.zeros(B_BOOT)
    nbets = np.zeros(B_BOOT)
    for t in range(D):
        d = IDX[:, t]
        Mk = MASKm[strategy][d]
        Cm = Cmat[d]
        Hm = hitM[d]
        if strategy == "S0_flat$1":
            cap = np.floor(DAY_CAP * Bc)
            take = Mk & (RANKm[d] < cap[:, None])
            stake = take.astype(float)
        else:
            fe = BASEm[strategy][d] * m * Mk
            tot = fe.sum(1)
            sc = np.where(tot > 0, np.minimum(1.0, cap_frac / np.maximum(tot, 1e-12)), 0.0)
            stake = np.round(fe * sc[:, None] * Bc[:, None])
            stake[stake < 1] = 0.0
        pnl = (stake * (Hm / Cm - 1.0)).sum(1)
        Bc = Bc + pnl
        nbets += (stake > 0).sum(1)
        peak = np.maximum(peak, Bc)
        maxdd = np.maximum(maxdd, 1 - Bc / np.maximum(peak, 1e-12))
    return Bc, maxdd, nbets


def summ(Bc, maxdd, nb, B0):
    lw = np.log(np.maximum(Bc, 1e-9) / B0)
    return dict(median_terminal=float(np.median(Bc)), ci_terminal=[float(np.percentile(Bc, 2.5)),
                float(np.percentile(Bc, 97.5))], mean_log_growth_per_day=float(lw.mean() / D),
                p_terminal_gt_B0=float((Bc > B0).mean()), p_terminal_lt_half_B0=float((Bc < B0 / 2).mean()),
                median_maxDD=float(np.median(maxdd)), p_maxDD_gt_50pct=float((maxdd > 0.5).mean()),
                mean_bets_per_path=float(nb.mean()), ruin_p_below_1usd=float((Bc < 1).mean()))


SHOOT = {}
GROWTH_TESTS = []
MATCHED_DD = {}
for world, hitM in [("REAL_ASK_edge0", HITreal), ("SYNTHETIC_+3pp_edge_stress", HITsyn)]:
    SHOOT[world] = {}
    MATCHED_DD[world] = {}
    for B0 in B0_LIST:
        out = {}
        paths = {}
        for s in MASKm:
            Bc, mdd, nb = sim(s, hitM, B0)
            out[s] = summ(Bc, mdd, nb, B0)
            paths[s] = (Bc, mdd)
        ctrl = paths["S0_flat$1"][0]
        lc = np.log(np.maximum(ctrl, 1e-9))
        ctrl_se_ci_half = float((np.percentile(lc, 97.5) - np.percentile(lc, 2.5)) / 2.0)
        for s in ["S1_fracKelly", "S2_tailDisc", "S3_tail+scale+fatNOveto"]:
            ls = np.log(np.maximum(paths[s][0], 1e-9))
            dlt = ls - lc
            p_le0 = float((dlt <= 0).mean())
            out[s]["paired_dlog_vs_S0_mean"] = float(dlt.mean())
            out[s]["paired_dlog_vs_S0_ci"] = [float(np.percentile(dlt, 2.5)), float(np.percentile(dlt, 97.5))]
            out[s]["p_not_better_than_S0"] = p_le0
            out[s]["XRES033_noise_floor_pass"] = bool(dlt.mean() > 2 * ctrl_se_ci_half)
            out[s]["XRES033_threshold_2xDelta_control"] = float(2 * ctrl_se_ci_half)
            GROWTH_TESTS.append(dict(id=f"GROWTH|{world}|B0={B0}|{s}_vs_S0", p=p_le0,
                                     delta=float(dlt.mean()), ci=out[s]["paired_dlog_vs_S0_ci"],
                                     world=world, B0=B0, strat=s))
        out["S0_flat$1"]["ctrl_log_halfwidth_Delta"] = ctrl_se_ci_half
        SHOOT[world][f"B0={B0}"] = out
        # matched-drawdown: pick fractional-Kelly multiplier whose median maxDD best matches S0
        target = out["S0_flat$1"]["median_maxDD"]
        md = {}
        for s in ["S1_fracKelly", "S2_tailDisc", "S3_tail+scale+fatNOveto"]:
            # matched-DD knob = daily exposure budget (per-bet fraction m=0.25 is non-binding under the cap)
            best = None
            ddcurve = {}
            for cap_ in [0.01, 0.02, 0.03, 0.05, 0.075, 0.10, 0.15, 0.20, 0.25, 0.35, 0.50]:
                Bc, mdd, nb = sim(s, hitM, B0, cap_frac=cap_)
                ddcurve[str(cap_)] = float(np.median(mdd))
                gap = abs(float(np.median(mdd)) - target)
                if best is None or gap < best[0]:
                    best = (gap, cap_, summ(Bc, mdd, nb, B0))
            md[s] = dict(matched_daily_cap=best[1], dd_gap=best[0], median_maxDD_by_cap=ddcurve,
                         matched_within_0p02=bool(best[0] <= 0.02),
                         **{k: best[2][k] for k in
                          ["median_terminal", "mean_log_growth_per_day", "median_maxDD", "p_terminal_gt_B0"]})
        md["S0_flat$1"] = dict(median_maxDD=target, mean_log_growth_per_day=out["S0_flat$1"]["mean_log_growth_per_day"])
        MATCHED_DD[world][f"B0={B0}"] = md

res["shootout"] = SHOOT
res["matched_drawdown"] = MATCHED_DD
res["shootout_design"] = dict(
    dates=D, date_min=dates[0], date_max=dates[-1], K_max_bets_per_date=K,
    n_bets_candidates=int(len(cc)), kelly="f*=(p-c)/(1-c), c=ask+ceil_fee", stake="whole-dollar, round(f*B_d*scale_d), dropped if <$1",
    day_cap="sum of stake fractions capped at 0.25 of start-of-day bankroll (pro-rata)",
    flat="S0: $1 per bet, bets ranked by EV, count capped at floor(0.25*B_d)",
    tail_disc="clip((df-2)/df, 0.1, 1)", scale_disc="clip(sig_ref/sig,0.5,1), sig_ref=training in-sample median",
    fat_NO_veto="drop NO bets in fat-tail (low df & high sigma) cell",
    bootstrap=f"paired circular block (len {BLOCK}) over {D} ET dates, B={B_BOOT}",
    synthetic=f"outcomes redrawn Bernoulli(clip(ps+{SYN_EDGE})); labelled SYNTHETIC, never an ROI claim",
)

# ----------------------------- multiplicity -----------------------------
fam = []
for a in ROI_ARMS + HIST_ROI:
    if a is None:
        continue
    fam.append(dict(id=a["arm"], family="ROI", p=a["p_game_le0"], roi=a["roi"]))
for h in HIST_SCORE:
    fam.append(dict(id=f"HIST_BRIER|{h['fold']}|{h['stat']}|model_minus_b1", family="BRIER",
                    p=h["p_model_not_better_than_b1"], delta=h["dBrier_model_minus_b1"]))
for g in GROWTH_TESTS:
    fam.append(dict(id=g["id"], family="GROWTH", p=g["p"], delta=g["delta"]))


def bh(pv):
    pv = np.asarray(pv, float)
    m = len(pv)
    o = np.argsort(pv)
    q = np.empty(m)
    run = 1.0
    for rank in range(m - 1, -1, -1):
        i = o[rank]
        run = min(run, pv[i] * m / (rank + 1))
        q[i] = run
    return np.minimum(q, 1.0)


def holm(pv):
    pv = np.asarray(pv, float)
    m = len(pv)
    o = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, i in enumerate(o):
        run = max(run, min(1.0, (m - rank) * pv[i]))
        adj[i] = run
    return adj


pvals = [f["p"] for f in fam]
qb = bh(pvals)
ph = holm(pvals)
for f, a, b in zip(fam, qb, ph):
    f["q_bh"] = float(a)
    f["p_holm"] = float(b)
res["multiplicity"] = dict(family_size=len(fam), method="exact BH (q) and Holm over full grid",
                           bh_le_005=int(sum(f["q_bh"] <= 0.05 for f in fam)),
                           holm_le_005=int(sum(f["p_holm"] <= 0.05 for f in fam)),
                           tests=fam)

# calibration / cost-bucket diagnostic on F3 candidate bets (explains compounding fragility)
BUCK = []
for lo, hi in [(0.0, 0.5), (0.5, 0.8), (0.8, 0.95), (0.95, 0.99), (0.99, 1.01)]:
    z = c3[(c3.ps >= lo) & (c3.ps < hi)]
    if len(z):
        BUCK.append(dict(ps_bucket=f"[{lo},{min(hi,1.0)})", n=int(len(z)), n_dates=int(z.sd.nunique()),
                         mean_ps=float(z.ps.mean()), hit_rate=float(z.hit.mean()), mean_cost=float(z.c.mean()),
                         roi=float((z.hit - z.c).sum() / z.c.sum())))
res["ps_bucket_diagnostic_F3"] = BUCK
res["roi_arms_F3"] = [a for a in ROI_ARMS if a["family"] in ("F3_ROI", "F3_ROUTE")]
res["roi_arms_hist_NBA_F1F2_YES"] = HIST_ROI
res["hist_brier_vs_B1_and_fair"] = HIST_SCORE
res["cutoffs_F3"] = CUT_F3
res["cutoffs_hist"] = CUT_H
res["f3_candidate_bets"] = int(len(c3))
res["f3_taker_fee_formula"] = "ceil(0.07*p*(1-p)*100)/100"

# ----------------------------- maker + frozen evaluator -----------------------------
ref_spec = importlib.util.spec_from_file_location("fbq474ref2", HERE / "fbq474_ml_distributional_ngboost_student_t_residual.py")
ref = importlib.util.module_from_spec(ref_spec)
ref_spec.loader.exec_module(ref)
f3_for_maker = f3.copy()
maker = ref.run_maker_audit(f3_for_maker)
res["maker_sensitivity_fill_conditional"] = dict(
    note="FBQ-400 maker_fill_simulator on shadow_sim.parquet; full F3 model p (not regime-routed). "
         "Adverse-selection diagnostic ONLY; no maker ROI/EDGE claim made.",
    shadow_rows=maker.get("n_shadow_rows"), matched_rows=maker.get("n_matched_rows"),
    cells=maker.get("cells_list"), as_reduction=maker.get("as_reduction"))
wd = HERE / "fbq474_work"
if wd.exists() and not any(wd.iterdir()):
    wd.rmdir()

# frozen_evaluator on primary F3 diagnostic (temp files inside slq054_work, deleted after)
import subprocess
pdf = pd.DataFrame({"outcome": f3["y_yes"].astype(int).to_numpy(), "p_market": f3["ya"].to_numpy(float),
                    "p_model": f3["p_model"].to_numpy(float), "date": f3["sd"].astype(str).to_numpy(),
                    "gid": f3["gid"].astype(str).to_numpy(), "split": "F3",
                    "ticker": f3["ticker"].astype(str).to_numpy(), "series": f3["series"].astype(str).to_numpy()})
tmp_csv = WORK / "tmp_preds_F3_slq054.csv"
outj = WORK / "tmp_eval_F3_slq054.json"
pdf.to_csv(tmp_csv, index=False)
cmd = ["python3", str(HERE / "frozen_evaluator.py"), "eval", "--preds", str(tmp_csv),
       "--study-id", "SLQ-054", "--variant-id", "F3_FBQ474_PRIMARY_DIAGNOSTIC",
       "--family", "slq054_student_t_regime", "--status", "discard", "--liquidity", "taker",
       "--fee-series", "standard", "--no-log", "--out", str(outj)]
r = subprocess.run(cmd, capture_output=True, text=True)
fe = {}
if outj.exists():
    raw = json.load(open(outj))
    met = raw.get("metrics", {})
    fe = {k: met.get(k) for k in ["n", "brier", "brier_model", "brier_market", "log_loss",
                                   "roi_pre_fee", "roi_post_fee", "hit_rate", "p_value_roi_post_fee_le0"]}
else:
    fe = {"error": (r.stderr or r.stdout)[-300:]}
for pth in (tmp_csv, outj):
    try:
        pth.unlink()
    except Exception:
        pass
res["frozen_evaluator_F3_diagnostic"] = fe

json.dump(res, open(WORK / "stage2_results.json", "w"), indent=1, default=lambda o: float(o) if isinstance(o, (np.floating,)) else (int(o) if isinstance(o, (np.integer,)) else str(o)))

# compact console summary
print("F3 candidates", len(c3), "dates", D, "K", K)
for a in res["roi_arms_F3"]:
    print(f"{a['arm'][:60]:60s} n={a['n']:5d} g={a['n_games']:4d} roi={a['roi']:+.4f} "
          f"ci_g=[{a['ci_game'][0]:+.3f},{a['ci_game'][1]:+.3f}] p_le0={a['p_game_le0']:.3f}")
for a in HIST_ROI:
    print(f"{a['arm'][:60]:60s} n={a['n']:5d} roi={a['roi']:+.4f} ci_g=[{a['ci_game'][0]:+.3f},{a['ci_game'][1]:+.3f}] p={a['p_game_le0']:.3f}")
for h in HIST_SCORE:
    print(h["fold"], h["stat"], "dBrier(model-b1)=%+.5f" % h["dBrier_model_minus_b1"], "ci", [round(x, 5) for x in h["ci_game"]], "dBrier(model-fair)=%+.5f" % h["dBrier_model_minus_fair"])
print("multiplicity", res["multiplicity"]["family_size"], "BH<=.05", res["multiplicity"]["bh_le_005"], "Holm<=.05", res["multiplicity"]["holm_le_005"])
print("frozen", fe)
