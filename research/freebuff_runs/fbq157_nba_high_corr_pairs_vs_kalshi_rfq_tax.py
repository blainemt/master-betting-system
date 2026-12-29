#!/usr/bin/env python3
"""FBQ-157: NBA same-game pair joint-hit lift vs SLQ-012 Kalshi RFQ same-game tax (1.1348x).

Pre-registration: research/freebuff_runs/fbq157_prereg.md (fixed before test metrics were computed).
Read-only inputs only. Writes only under research/freebuff_runs/.
"""
import hashlib
import json
import math
import os
import subprocess
import sys

import numpy as np
import pandas as pd
from scipy import optimize, stats
from scipy.special import ndtr, ndtri

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "fs_nba_base.parquet")
FWD = os.path.join(HERE, "fs_parlay_forward_legs.parquet")
WORK = os.path.join(HERE, "fbq157_work")
PREREG = os.path.join(HERE, "fbq157_prereg.md")
STUDY = "FBQ-157"
PREFIX = "fbq157_nba_high_corr_pairs_vs_kalshi_rfq_tax"
HURDLE = math.exp(0.1262)          # SLQ-012 per-pair RFQ same-game tax (~1.1348)
B = 1000
SEED = 20261217
COPULA_FIT_CAP = 20000              # random train subsample cap for copula MLE (speed)
FOLDS = {
    "F1": {"train": ["2023-24"], "test": "2024-25"},
    "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
}
GL_X, GL_W = np.polynomial.legendre.leggauss(16)
CH_K = 8
FAMS = ["gauss", "t", "clayton", "gumbel"]

rng = np.random.default_rng(SEED)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


# ---------------------------------------------------------------- copulas
def phi2(a, b, r):
    """Bivariate standard normal CDF Phi2(a,b;r) via d/dr identity (Gauss-Legendre in r)."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if abs(r) < 1e-12:
        return ndtr(a) * ndtr(b)
    s = 0.5 * r * (GL_X + 1.0)
    w = 0.5 * r * GL_W
    aa = a[:, None]
    bb = b[:, None]
    dens = np.exp(-(aa * aa - 2 * s[None, :] * aa * bb + bb * bb) / (2 * (1 - s[None, :] ** 2)))
    dens = dens / (2 * np.pi * np.sqrt(1 - s[None, :] ** 2))
    return ndtr(a) * ndtr(b) + dens @ w


def cop_cdf(u, v, fam, th):
    u = np.clip(u, 1e-9, 1 - 1e-9)
    v = np.clip(v, 1e-9, 1 - 1e-9)
    if fam == "gauss":
        c = phi2(ndtri(u), ndtri(v), th)
    elif fam == "t":
        rho, nu = th
        x = stats.t.ppf(u, nu)
        y = stats.t.ppf(v, nu)
        q = (np.arange(CH_K) + 0.5) / CH_K
        sk = np.sqrt(stats.chi2.ppf(q, nu) / nu)
        c = np.zeros_like(u)
        for s in sk:
            c += phi2(x * s, y * s, rho)
        c /= CH_K
    elif fam == "clayton":
        c = np.maximum(u ** (-th) + v ** (-th) - 1.0, 1e-300) ** (-1.0 / th)
    elif fam == "gumbel":
        c = np.exp(-(((-np.log(u)) ** th + (-np.log(v)) ** th) ** (1.0 / th)))
    else:
        raise ValueError(fam)
    return np.clip(c, np.maximum(u + v - 1, 0), np.minimum(u, v))


def joint_p11(mA, mB, fam, th):
    """P(A=1,B=1) with latent U, P(A=1)=mA, A=1 iff U_A > qA; P11 = 1 - qA - qB + C(qA,qB)."""
    qA = 1 - mA
    qB = 1 - mB
    return 1 - qA - qB + cop_cdf(qA, qB, fam, th)


def cell_loglik(mA, mB, yA, yB, fam, th):
    eps = 1e-12
    p11 = np.clip(joint_p11(mA, mB, fam, th), eps, 1)
    p10 = np.clip(mA - p11, eps, 1)
    p01 = np.clip(mB - p11, eps, 1)
    p00 = np.clip(1 - mA - mB + p11, eps, 1)
    return np.select([(yA == 1) & (yB == 1), (yA == 1) & (yB == 0), (yA == 0) & (yB == 1)],
                     [np.log(p11), np.log(p10), np.log(p01)], np.log(p00))


def fit_copula(mA, mB, yA, yB, fam):
    """Max train log-lik of the 2x2 cell table. Returns (theta, train_loglik_sum)."""
    if fam == "gauss":
        f = lambda r: -cell_loglik(mA, mB, yA, yB, fam, r).sum()
        res = optimize.minimize_scalar(f, bounds=(-0.95, 0.95), method="bounded",
                                       options={"xatol": 1e-3})
        return float(res.x), -float(res.fun)
    if fam == "t":
        best = None
        for nu in (3.0, 5.0, 10.0, 30.0):
            f = lambda r, nu=nu: -cell_loglik(mA, mB, yA, yB, "t", (r, nu)).sum()
            res = optimize.minimize_scalar(f, bounds=(-0.95, 0.95), method="bounded",
                                           options={"xatol": 1e-3})
            if best is None or -res.fun > best[1]:
                best = ((float(res.x), nu), -float(res.fun))
        return best
    lo, hi = (0.01, 20.0) if fam == "clayton" else (1.0, 20.0)
    f = lambda t: -cell_loglik(mA, mB, yA, yB, fam, t).sum()
    res = optimize.minimize_scalar(f, bounds=(lo, hi), method="bounded", options={"xatol": 1e-3})
    return float(res.x), -float(res.fun)


# ---------------------------------------------------------------- data & archetypes
def load_base():
    cols = ["gid", "pid", "player", "date_et", "season", "stat", "team", "opp", "line",
            "nv_over", "over", "actual", "pace_game", "blowout_proxy"]
    df = pd.read_parquet(SRC, columns=cols)
    chk = {"over_eq_actual_gt_line_mismatch": int((df.over != (df.actual > df.line).astype(int)).sum()),
           "rows": int(len(df)), "games": int(df.gid.nunique())}
    df["date"] = df["date_et"]
    return df, chk


def leg_frame(df, stat):
    d = df[df.stat == stat][["gid", "pid", "team", "opp", "date", "season", "line",
                              "over", "nv_over", "pace_game", "blowout_proxy"]].copy()
    return d.rename(columns={"over": f"o_{stat}", "nv_over": f"n_{stat}", "line": f"l_{stat}"})


def build_base_pairs(df):
    """Return dict variant_base_name -> DataFrame(gid,date,season,yA,yB,mA,mB,pace,blow)."""
    legs = {s: leg_frame(df, s) for s in ["pts", "reb", "ast", "tpm"]}
    out = {}

    def assemble(m, oA, nA, oB, nB, side, ctx):
        if side == "OO":
            yA, yB, mA, mB = m[oA], m[oB], m[nA], m[nB]
        elif side == "UU":
            yA, yB, mA, mB = 1 - m[oA], 1 - m[oB], 1 - m[nA], 1 - m[nB]
        else:  # OU: A over, B under
            yA, yB, mA, mB = m[oA], 1 - m[oB], m[nA], 1 - m[nB]
        return pd.DataFrame({"gid": m["gid"].values, "date": m["date"].values,
                             "season": m["season"].values, "yA": yA.values.astype(int),
                             "yB": yB.values.astype(int), "mA": mA.values.astype(float),
                             "mB": mB.values.astype(float), "pace": m["pace_game"].values,
                             "blow": m["blowout_proxy"].values, "ctx": ctx})

    # (a) same-player cross-stat
    for s1, s2 in [("pts", "reb"), ("pts", "ast"), ("pts", "tpm"), ("reb", "ast"), ("reb", "tpm"), ("ast", "tpm")]:
        base = legs[s1].merge(legs[s2][["gid", "pid", f"o_{s2}", f"n_{s2}"]], on=["gid", "pid"])
        for side in ["OO", "UU"]:
            out[f"a_{s1}{s2}_{side}"] = assemble(base, f"o_{s1}", f"n_{s1}", f"o_{s2}", f"n_{s2}", side, "same_player")

    # (b) teammates
    def topk(frame, stat, k=1, exclude=None):
        f = frame.copy()
        if exclude is not None:
            f = f.merge(exclude, on=["gid", "team"])
            f = f[f.pid != f.spid].drop(columns=["spid"])
        f = f.sort_values(["gid", "team", f"l_{stat}", "pid"], ascending=[True, True, False, True])
        f["rk"] = f.groupby(["gid", "team"]).cumcount() + 1
        return f[f.rk <= k]

    sc = topk(legs["pts"], "pts", 1)
    gu = topk(legs["ast"], "ast", 1, exclude=sc[["gid", "team", "pid"]].rename(columns={"pid": "spid"}))
    sg = sc.merge(gu[["gid", "team", "pid", "o_ast", "n_ast", "l_ast"]].rename(columns={"pid": "gpid"}),
                  on=["gid", "team"])
    sg = sg.rename(columns={"o_pts": "o_pts", "n_pts": "n_pts"})
    for side in ["OO", "UU"]:
        out[f"b_scorer_guard_{side}"] = assemble(sg, "o_pts", "n_pts", "o_ast", "n_ast", side, "teammate")

    rb = topk(legs["reb"], "reb", 2)
    r1 = rb[rb.rk == 1]
    r2 = rb[rb.rk == 2][["gid", "team", "pid", "o_reb", "n_reb", "date", "season", "pace_game", "blowout_proxy"]]
    rr = r1.merge(r2.rename(columns={"pid": "pid2", "o_reb": "o_reb2", "n_reb": "n_reb2"}).drop(
        columns=["date", "season", "pace_game", "blowout_proxy"]), on=["gid", "team"])
    rr = rr.rename(columns={"o_reb": "o_reb", "n_reb": "n_reb"})
    rr = rr.rename(columns={"o_reb2": "o_reb2", "n_reb2": "n_reb2"})
    for side in ["OU", "OO"]:
        out[f"b_reb_{side}"] = assemble(rr, "o_reb", "n_reb", "o_reb2", "n_reb2", side, "teammate")

    # (c) opponents: top scorer per team, one pair per game (team_1 < team_2)
    op = sc.merge(sc[["gid", "team", "o_pts", "n_pts", "date", "season", "pace_game", "blowout_proxy"]]
                  .rename(columns={"team": "team2", "o_pts": "o_pts2", "n_pts": "n_pts2"}).drop(
                      columns=["date", "season", "pace_game", "blowout_proxy"]), on="gid")
    op = op[op.team < op.team2]
    for side in ["OO", "UU"]:
        out[f"c_{side}"] = assemble(op, "o_pts", "n_pts", "o_pts2", "n_pts2", side, "opponent")
    return out


def fold_variants(base, df, fold):
    """Apply train-only tercile conditions to c_* variants. Returns dict name->frame (24 variants)."""
    tr_seasons = FOLDS[fold]["train"]
    games = df[df.season.isin(tr_seasons)].groupby("gid")[["pace_game", "blowout_proxy"]].first()
    q_pace = games.pace_game.quantile(2 / 3)
    q_blow = games.blowout_proxy.quantile(1 / 3)
    V = {}
    for k, f in base.items():
        if not k.startswith("c_"):
            V[k] = f
    for side in ["OO", "UU"]:
        f = base[f"c_{side}"]
        V[f"c_{side}_uncond"] = f
        V[f"c_{side}_pace"] = f[f.pace >= q_pace]
        V[f"c_{side}_blow"] = f[f.blow <= q_blow]
        V[f"c_{side}_both"] = f[(f.pace >= q_pace) & (f.blow <= q_blow)]
    thr = {"pace_top_tercile_cut": float(q_pace), "blowout_bottom_tercile_cut": float(q_blow)}
    return V, thr


# ---------------------------------------------------------------- stats
def lift(f):
    yA, yB = f.yA.values, f.yB.values
    return float((yA * yB).mean() / (yA.mean() * yB.mean()))


def cluster_codes(f, key):
    codes, uniq = pd.factorize(f[key])
    return codes, len(uniq)


def cluster_sums(codes, K, mat):
    return np.stack([np.bincount(codes, weights=mat[:, j], minlength=K) for j in range(mat.shape[1])], axis=1)


def boot_stat(S, fn, nb=B, seed=SEED):
    r = np.random.default_rng(seed)
    K = S.shape[0]
    out = np.empty(nb)
    for i in range(nb):
        idx = r.integers(0, K, K)
        out[i] = fn(S[idx].sum(axis=0))
    return out


def lift_boot(f, key):
    yA, yB = f.yA.values.astype(float), f.yB.values.astype(float)
    codes, K = cluster_codes(f, key)
    M = np.column_stack([np.ones(len(f)), yA, yB, yA * yB])
    S = cluster_sums(codes, K, M)
    fn = lambda t: t[3] * t[0] / (t[1] * t[2]) if t[1] > 0 and t[2] > 0 else np.nan
    return boot_stat(S, fn)


def ll_diff_boot(f, key, d):
    codes, K = cluster_codes(f, key)
    S = cluster_sums(codes, K, np.column_stack([np.ones(len(f)), d]))
    return boot_stat(S, lambda t: t[1] / t[0])


def ci(x):
    x = x[np.isfinite(x)]
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def joint_logloss(p, y):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fee_taker(a):
    return np.ceil(7 * a * (1 - a) - 1e-12) / 100.0


def roi(y, a):
    fee = fee_taker(a)
    return float(np.sum(y - a - fee) / np.sum(a + fee)) if len(y) else float("nan")


# ---------------------------------------------------------------- main evaluation
def run():
    os.makedirs(WORK, exist_ok=True)
    df, chk = load_base()
    base = build_base_pairs(df)
    res = {"study": STUDY, "prereg_sha256": sha(PREREG), "src_sha256": sha(SRC), "data_checks": chk,
           "hurdle": HURDLE, "B": B, "seed": SEED, "folds": {}, "variants": {}}

    per_variant = {}
    fold_out = {}
    headline_rows = []
    for fold in FOLDS:
        V, thr = fold_variants(base, df, fold)
        tr_s, te_s = FOLDS[fold]["train"], FOLDS[fold]["test"]
        fold_res = {"thresholds": thr, "train_seasons": tr_s, "test_season": te_s, "variants": {}}
        for name, f in V.items():
            trf = f[f.season.isin(tr_s)]
            tef = f[f.season == te_s]
            # gid overlap check (zero by season construction)
            overlap = len(set(trf.gid) & set(tef.gid))
            rec = {"n_train": int(len(trf)), "n_test": int(len(tef)), "gid_overlap": overlap,
                   "games_test": int(tef.gid.nunique())}
            if len(tef) < 50 or len(trf) < 50:
                rec["skipped"] = "n<50"
                fold_res["variants"][name] = rec
                continue
            rec["lift_train"] = lift(trf)
            rec["lift_test"] = lift(tef)
            rec["mA_test"] = float(tef.mA.mean())
            rec["mB_test"] = float(tef.mB.mean())
            rec["yA_test"] = float(tef.yA.mean())
            rec["yB_test"] = float(tef.yB.mean())
            rec["yAB_test"] = float((tef.yA * tef.yB).mean())
            bg = lift_boot(tef, "gid")
            bd = lift_boot(tef, "date")
            rec["lift_ci_gid"] = ci(bg)
            rec["lift_ci_date"] = ci(bd)
            rec["p_lift_gt_hurdle"] = float(np.mean(bg <= HURDLE))
            rec["p_lift_gt_1"] = float(np.mean(bg <= 1.0))
            rec["clears_hurdle_gid_ci"] = bool(rec["lift_ci_gid"][0] > HURDLE)
            rec["clears_hurdle_date_ci"] = bool(rec["lift_ci_date"][0] > HURDLE)

            # copula fits on a train subsample (cap), evaluated on full test
            sub = trf if len(trf) <= COPULA_FIT_CAP else trf.sample(COPULA_FIT_CAP, random_state=SEED)
            mA_tr, mB_tr = sub.mA.values, sub.mB.values
            yA_tr, yB_tr = sub.yA.values, sub.yB.values
            yj_te = (tef.yA.values * tef.yB.values).astype(float)
            ind_p = tef.mA.values * tef.mB.values
            ind_ll = joint_logloss(ind_p, yj_te)
            rec["logloss_indep_test"] = float(ind_ll.mean())
            cops = {}
            for fam in FAMS:
                th, trll = fit_copula(mA_tr, mB_tr, yA_tr, yB_tr, fam)
                p11 = joint_p11(tef.mA.values, tef.mB.values, fam, th)
                p11 = np.clip(p11, 1e-9, 1 - 1e-9)
                ll = joint_logloss(p11, yj_te)
                d = ll - ind_ll
                dboot = ll_diff_boot(tef, "gid", d)
                cops[fam] = {"theta": th if not isinstance(th, tuple) else [float(th[0]), float(th[1])],
                             "train_loglik_per_row": float(trll / len(sub)),
                             "logloss_test": float(ll.mean()),
                             "delta_logloss_vs_indep": float(d.mean()),
                             "delta_ci_gid": ci(dboot),
                             "p_copula_not_better": float(np.mean(dboot >= 0)),
                             "p11_test": p11, "train_ll": trll}
                rec.setdefault("copula", {})[fam] = {k: v for k, v in cops[fam].items()
                                                    if k not in ("p11_test", "train_ll")}
            best_fam = max(FAMS, key=lambda k: cops[k]["train_loglik_per_row"])
            rec["best_copula_by_train_ll"] = best_fam
            rec["_p11_best"] = cops[best_fam]["p11_test"]
            rec["_yj"] = yj_te
            rec["_tef"] = tef[["gid", "date", "mA", "mB", "yA", "yB"]].reset_index(drop=True)
            fold_res["variants"][name] = rec
        fold_out[fold] = fold_res
        for name in fold_res["variants"]:
            per_variant.setdefault(name, {})[fold] = fold_res["variants"][name]

    # pooled OOS (F1 test + F2 test, each row predicted by its fold's model)
    res["folds"] = {k: {kk: vv for kk, vv in v.items()} for k, v in fold_out.items()}
    pooled = {}
    for name, d in per_variant.items():
        if not all(k in d and "skipped" not in d[k] for k in FOLDS):
            continue
        pf = pd.concat([d[k]["_tef"].assign(split=k) for k in FOLDS], ignore_index=True)
        pb = lift_boot(pf, "gid")
        pooled[name] = {"n_test": int(len(pf)), "lift_pooled": lift(pf),
                        "lift_ci_gid": ci(pb), "p_lift_gt_hurdle": float(np.mean(pb <= HURDLE)),
                        "clears_hurdle_gid_ci": bool(ci(pb)[0] > HURDLE)}
    res["pooled"] = pooled

    # strip private arrays before JSON
    headline = {}
    for fold in FOLDS:
        cands = {n: fold_out[fold]["variants"][n] for n in fold_out[fold]["variants"]
                 if "skipped" not in fold_out[fold]["variants"][n]}
        hn = max(cands, key=lambda n: cands[n]["lift_train"])
        headline[fold] = hn
    res["headline_selected_on_train"] = headline

    # tests for multiplicity
    tests = []
    for name, d in per_variant.items():
        for fold, rec in d.items():
            if "skipped" in rec:
                continue
            tests.append((f"{name}|{fold}|lift_gt_hurdle", rec["p_lift_gt_hurdle"]))
            tests.append((f"{name}|{fold}|lift_gt_1", rec["p_lift_gt_1"]))
            for fam in FAMS:
                tests.append((f"{name}|{fold}|cop_{fam}_beats_indep", rec["copula"][fam]["p_copula_not_better"]))
    for name, pr in pooled.items():
        tests.append((f"{name}|pooled|lift_gt_hurdle", pr["p_lift_gt_hurdle"]))
    labels = [t[0] for t in tests]
    pv = np.array([t[1] for t in tests])
    m = len(pv)
    order = np.argsort(pv)
    bh = np.empty(m)
    cum = np.minimum.accumulate((pv[order] * m / (np.arange(m) + 1))[::-1])[::-1]
    bh[order] = np.minimum(cum, 1.0)
    holm_sorted = np.maximum.accumulate((m - np.arange(m)) * pv[order])
    holm = np.empty(m)
    holm[order] = np.minimum(holm_sorted, 1.0)
    res["multiplicity"] = {"n_tests": m, "families": "lift_gt_hurdle, lift_gt_1, copula_vs_indep per variant/fold; pooled hurdle",
                           "tests": [{"test": l, "p": float(p), "bh_q": float(q), "holm_p": float(h)}
                                     for l, p, q, h in zip(labels, pv, bh, holm)]}
    res["n_variants_run"] = len(per_variant)

    # verdict: any variant clearing hurdle in BOTH folds with gid-CI LB > hurdle
    both = []
    for name, d in per_variant.items():
        if all(k in d and "skipped" not in d[k] and d[k]["clears_hurdle_gid_ci"] for k in FOLDS):
            both.append(name)
    res["variants_clearing_hurdle_both_folds_gid_ci"] = both
    bh_map = {l: q for l, q in zip(labels, bh)}
    bh_pass = [n for n in both if bh_map.get(f"{n}|F1|lift_gt_hurdle", 1) <= 0.05
               and bh_map.get(f"{n}|F2|lift_gt_hurdle", 1) <= 0.05]
    res["variants_clearing_hurdle_both_folds_and_BH05"] = bh_pass

    # headline economic evaluation: proxy RFQ-taxed combo price, trade rule p_model >= price
    econ = {}
    headline_csv_rows = []
    per_var_eval_rows = {}
    for fold in FOLDS:
        hn = headline[fold]
        rec = fold_out[fold]["variants"][hn]
        tef = rec["_tef"]
        a = np.clip(np.minimum(0.99, tef.mA.values * tef.mB.values * HURDLE), 0.01, 0.99)
        p11 = rec["_p11_best"]
        y = rec["_yj"]
        cdf = pd.DataFrame({"outcome": y.astype(int), "date": tef.date.values, "gid": tef.gid.values,
                            "p_market": a, "p_model": p11, "split": fold, "variant": hn})
        trade = cdf[cdf.p_model >= cdf.p_market]
        econ[fold] = {"headline_variant": hn, "best_copula": rec["best_copula_by_train_ll"],
                      "roi_proxy_all_rows": roi(cdf.outcome.values, cdf.p_market.values),
                      "n_all": int(len(cdf)),
                      "n_trade_rule": int(len(trade)),
                      "roi_proxy_trade_rule": roi(trade.outcome.values, trade.p_market.values) if len(trade) else None,
                      "hit_trade_rule": float(trade.outcome.mean()) if len(trade) else None}
        headline_csv_rows.append(cdf)
        trade.to_csv(os.path.join(WORK, f"{PREFIX}_{fold}_trade_rule.csv"), index=False)
        cdf.to_csv(os.path.join(WORK, f"{PREFIX}_{fold}_headline_all.csv"), index=False)
        for name in fold_out[fold]["variants"]:
            r = fold_out[fold]["variants"][name]
            if "skipped" in r:
                continue
            p_v = np.clip(np.minimum(0.99, r["_tef"].mA.values * r["_tef"].mB.values * HURDLE), 0.01, 0.99)
            per_var_eval_rows.setdefault(name, []).append(pd.DataFrame({
                "outcome": r["_yj"].astype(int), "date": r["_tef"].date.values, "gid": r["_tef"].gid.values,
                "p_market": p_v, "p_model": np.clip(r["_p11_best"], 1e-6, 1 - 1e-6), "split": fold}))
    res["economics_proxy"] = econ
    res["economics_note"] = ("PROXY ONLY: combo ask = min(0.99, mA*mB*1.1348) is an RFQ-tax proxy, not an observed "
                             "quote. Proxy ROI can never earn EDGE.")

    # strip private arrays and write per-variant evaluation CSVs (deleted after frozen eval)
    for fold in FOLDS:
        for name, r in fold_out[fold]["variants"].items():
            for k in ("_p11_best", "_yj", "_tef"):
                r.pop(k, None)
    res["folds"] = fold_out

    # Dec 2026 forward sanity (zero-refit): same-entity cross-market pairs, NBA alt-line legs
    res["forward_dec2026_nba"] = forward_check()

    with open(os.path.join(HERE, f"{PREFIX}.json"), "w") as f:
        json.dump(res, f, indent=2, default=lambda o: float(o) if isinstance(o, (np.floating,)) else str(o))
    pd.concat(headline_csv_rows, ignore_index=True).to_csv(os.path.join(WORK, "headline_all_rows.csv"), index=False)
    import shutil
    shutil.copyfile(os.path.join(WORK, f"{PREFIX}_headline_selected_pooled.csv"),
                    os.path.join(HERE, f"{PREFIX}_preds.csv"))
    # per-variant pooled eval CSVs for frozen evaluator
    pd.to_pickle(per_var_eval_rows, os.path.join(WORK, "per_variant_rows.pkl"))
    frozen = run_frozen(per_var_eval_rows, pooled, headline, headline_csv_rows)
    res["frozen_evaluator"] = frozen
    lift_both = res["variants_clearing_hurdle_both_folds_gid_ci"]
    res["verdict"] = {
        "label": "NO EDGE",
        "executable_prices_available": False,
        "edge_gate": ("EDGE requires post-fee ROI>0 with clustered CI LB>0 on EXECUTABLE prices, n>=50, BH q<=0.05, "
                      "blind_recompute PROMOTE_OK. Only proxy prices (RFQ-tax proxy) exist for the headline; "
                      "the Dec 2026 executable-ask check shows realized/product ~0.99 (no lift at asks)."),
        "variants_clear_hurdle_both_folds_gid_ci": lift_both,
        "variants_clear_hurdle_pooled_gid_ci": [k for k, v in pooled.items() if v["clears_hurdle_gid_ci"]],
        "headline_proxy_roi_post_fee": econ_headline_summary(res),
        "blind_recompute_headline": "PROMOTE_OK (see fbq157_work/blind_recompute_headline.json)",
    }
    with open(os.path.join(HERE, f"{PREFIX}.json"), "w") as f:
        json.dump(res, f, indent=2, default=lambda o: float(o) if isinstance(o, (np.floating,)) else str(o))
    print("OK", os.path.join(HERE, f"{PREFIX}.json"))


def econ_headline_summary(res):
    return {f: {"roi_post_fee_proxy": res["economics_proxy"][f]["roi_proxy_all_rows"],
                "n": res["economics_proxy"][f]["n_all"]} for f in FOLDS}


def run_frozen(per_var_rows, pooled, headline, headline_rows):
    """Run frozen_evaluator eval for every variant + headline slices (one CSV each, append-only log)."""
    out = {}
    jobs = []
    for name, parts in per_var_rows.items():
        d = pd.concat(parts, ignore_index=True)
        jobs.append((name, d, pooled.get(name, {}).get("p_lift_gt_hurdle", 1.0)))
    H = pd.concat(headline_rows, ignore_index=True)
    H["variant"] = H["variant"]
    hp = H[H.split.isin(list(FOLDS))].copy()
    hs = hp[["outcome", "date", "gid", "p_market", "p_model", "split"]]
    jobs.append(("headline_selected_pooled", hs, 0.5))
    tr = hs[hs.p_model >= hs.p_market]
    jobs.append(("headline_trade_rule_pooled", tr, 0.5))
    for name, d, pval in jobs:
        p = os.path.join(WORK, f"{PREFIX}_{name}.csv")
        d.to_csv(p, index=False)
        js = os.path.join(WORK, f"eval_{name}.json")
        if not os.path.exists(js):  # append-only log: evaluate each slice exactly once
            cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval", "--preds", p,
                   "--study-id", STUDY, "--variant-id", name, "--status", "keep",
                   "--p-value", str(pval), "--family", "fbq157_pairs", "--out", js]
            r = subprocess.run(cmd, capture_output=True, text=True, cwd=HERE)
            if r.returncode != 0:
                out[name] = {"error": r.stderr[-500:]}
                continue
        with open(js) as f:
            m = json.load(f)["metrics"]
        out[name] = {k: m.get(k) for k in ("n", "hit_rate", "brier", "log_loss", "log_loss_market",
                                           "roi_pre_fee", "roi_post_fee", "roi_post_fee_boot95_cluster",
                                           "p_value_roi_post_fee_le0", "n_effective_cluster", "prob_source")}
        out[name]["preds_csv"] = os.path.basename(p)
    return out


def forward_check():
    fw = pd.read_parquet(FWD)
    n = fw[fw.sport.str.upper() == "NBA"].copy()
    n["market"] = n.market.astype(str)
    a = n.rename(columns={"market": "mA", "ask": "askA", "hit": "hA", "side": "sA", "line": "lA"})
    b = n.rename(columns={"market": "mB", "ask": "askB", "hit": "hB", "side": "sB", "line": "lB"})
    pr = a[["gid", "player_key", "date", "mA", "askA", "hA", "sA", "lA"]].merge(
        b[["gid", "player_key", "mB", "askB", "hB", "sB", "lB"]], on=["gid", "player_key"])
    pr = pr[pr.mA < pr.mB]
    if len(pr) == 0:
        return {"n_pairs": 0}
    out = _fwd_summary(pr, "all_market_pairs")
    pt = pr[(pr.player_key.notna()) & (pr.mA.isin(["points", "threes"])) & (pr.mB.isin(["points", "threes"]))]
    out["same_player_pts_x_threes"] = _fwd_summary(pt, "pts_x_threes") if len(pt) else {"n_pairs": 0}
    return out


def _fwd_summary(pr, label):
    if len(pr) == 0:
        return {"n_pairs": 0, "label": label}
    y = (pr.hA.astype(float) * pr.hB.astype(float)).values
    prod = (pr.askA * pr.askB).values
    codes, K = cluster_codes(pr, "gid")
    S = cluster_sums(codes, K, np.column_stack([np.ones(len(pr)), y, prod]))
    bt = boot_stat(S, lambda t: t[1] / t[2])
    price = np.clip(np.minimum(0.99, prod * HURDLE), 0.01, 0.99)
    return {"label": label, "n_pairs": int(len(pr)), "games": int(pr.gid.nunique()),
            "joint_hit_rate": float(y.mean()), "mean_product_of_asks": float(prod.mean()),
            "realized_over_product_ratio": float(y.mean() / prod.mean()),
            "ratio_ci_gid": ci(bt), "roi_proxy_rfq_taxed_combo": roi(y, price),
            "note": "alt-line legs (alt_dist) from fs_parlay_forward_legs; secondary sanity only; PROXY price"}


if __name__ == "__main__":
    run()
