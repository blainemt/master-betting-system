#!/usr/bin/env python3
"""CLA-258 walk-forward for the quick-hook index: existence, mechanism, model legs and real Kalshi legs.

Read-only on inputs; writes only into --out. No database, no production module, no order path.

  python3 run_qh3_walkforward.py --src research/freebuff_runs/fbq529_work \
          --out research/claude_architect/reports/CLA-258_scripts/out

Sections of out/wf_results.json
  desc       label rates, league drift of the raw index, flag rates by season
  g0         does a team/manager tendency exist: year-over-year, new arms only, split-pitcher reliability
  mechanism  does the index predict the next quick hook / long outing out of sample (eligible starts)
  legs_model four-arm walk-forward on outs and strikeout ladders (model probabilities, no prices)
  kalshi     2026 Kalshi strikeout-ladder legs at the last pre-game quote: hit vs ask and mid by index
Every feature of a start uses dates strictly before it (qh3_index.build_asof). Tercile cuts and the
standardisation of features are fitted on seasons before the scored one.
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qh3_index as q  # noqa: E402

RNG = np.random.default_rng(258)
BOOT = 400
TEST = [2024, 2025, 2026]
OUT_RUNGS = list(range(10, 22))
K_RUNGS = list(range(2, 11))
BASE = ["p_outs", "p_bf", "p_pit", "p_k_bf", "p_r_bf", "p_nlog", "home"]
ARMS = {
    "base": BASE,
    "cond_prereg": BASE + ["log_qh3", "log_long3"],            # CLA-168 wording, uncentred
    "cond": BASE + ["log_qh3_c", "log_long3_c"],               # centred team index
    "pit": BASE + ["log_p_qh3_c", "log_p_long3_c"],            # the pitcher's own ratio only
    "pit_lpo": BASE + ["log_p_qh3_c", "log_p_long3_c", "log_qh3_lpo_c", "log_long3_lpo_c"],
    "uncond": BASE + ["u_outs", "u_tto3", "u_short10"],        # the specialist v3 idea
}


def r4(x):
    return None if x is None else round(float(x), 4)


def codes_of(dates):
    c, _ = pd.factorize(np.asarray(dates))
    return c, int(c.max()) + 1


def cboot_mean(x, dates):
    """Mean and date-clustered bootstrap SE."""
    x = np.asarray(x, float)
    if len(x) == 0:
        return None, None
    c, k = codes_of(dates)
    s = np.bincount(c, weights=x, minlength=k)
    n = np.bincount(c, minlength=k).astype(float)
    idx = RNG.integers(0, k, size=(BOOT, k))
    bs = s[idx].sum(1) / np.maximum(n[idx].sum(1), 1.0)
    return float(x.mean()), float(bs.std(ddof=1))


def cboot_diff(x, a, b, dates):
    """mean(x[a]) - mean(x[b]); dates are resampled jointly so shared slates stay paired."""
    x = np.asarray(x, float)
    a = np.asarray(a, bool)
    b = np.asarray(b, bool)
    if a.sum() == 0 or b.sum() == 0:
        return None, None
    c, k = codes_of(dates)
    sa = np.bincount(c[a], weights=x[a], minlength=k); na = np.bincount(c[a], minlength=k).astype(float)
    sb = np.bincount(c[b], weights=x[b], minlength=k); nb = np.bincount(c[b], minlength=k).astype(float)
    idx = RNG.integers(0, k, size=(BOOT, k))
    bs = sa[idx].sum(1) / np.maximum(na[idx].sum(1), 1.0) - sb[idx].sum(1) / np.maximum(nb[idx].sum(1), 1.0)
    return float(sa.sum() / na.sum() - sb.sum() / nb.sum()), float(bs.std(ddof=1))


def fit_logit(X, y, lam=1.0, iters=40):
    X1 = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(X1.shape[1])
    R = lam * np.eye(X1.shape[1]); R[0, 0] = 0.0
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-np.clip(X1 @ w, -30, 30)))
        W = p * (1 - p) + 1e-9
        step = np.linalg.solve((X1 * W[:, None]).T @ X1 + R, X1.T @ (y - p) - R @ w)
        w = w + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def predict(w, X):
    return 1.0 / (1.0 + np.exp(-np.clip(np.column_stack([np.ones(len(X)), X]) @ w, -30, 30)))


def offset_logit(y, off, X, clusters):
    """logit P(y) = off + a + X b, Newton fit, cluster-robust (sandwich) SE. Returns (coef, se) incl. intercept."""
    y = np.asarray(y, float)
    X1 = np.column_stack([np.ones(len(y)), np.asarray(X, float)])
    b = np.zeros(X1.shape[1])
    for _ in range(60):
        p = 1.0 / (1.0 + np.exp(-np.clip(off + X1 @ b, -30, 30)))
        H = (X1 * (p * (1 - p))[:, None]).T @ X1 + 1e-9 * np.eye(len(b))
        step = np.linalg.solve(H, X1.T @ (y - p))
        b = b + step
        if np.max(np.abs(step)) < 1e-10:
            break
    p = 1.0 / (1.0 + np.exp(-np.clip(off + X1 @ b, -30, 30)))
    H = (X1 * (p * (1 - p))[:, None]).T @ X1
    c, k = codes_of(clusters)
    S = np.zeros((k, len(b)))
    np.add.at(S, c, X1 * (y - p)[:, None])
    Hi = np.linalg.inv(H)
    V = Hi @ (S.T @ S * (k / (k - 1.0))) @ Hi
    return b, np.sqrt(np.diag(V))


def logit(p):
    p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return np.log(p / (1 - p))


def corr_pair(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    if len(x) < 3:
        return None, None
    rs = pd.Series(x).rank().corr(pd.Series(y).rank())
    return float(np.corrcoef(x, y)[0, 1]), float(rs)


def team_boot_corr(df, xcol, ycol, B=2000):
    """Percentile interval of a pooled correlation, resampling whole teams."""
    teams = df.team_id.unique()
    parts = {t: df[df.team_id == t][[xcol, ycol]].values for t in teams}
    out = []
    for _ in range(B):
        pick = RNG.choice(teams, size=len(teams), replace=True)
        m = np.vstack([parts[t] for t in pick])
        if m[:, 0].std() > 0 and m[:, 1].std() > 0:
            out.append(np.corrcoef(m[:, 0], m[:, 1])[0, 1])
    return [float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975))]


# ---- sections ----------------------------------------------------------------------------------------------
def sec_desc(d, rows):
    el = d[d.elig == 1]
    g = el.groupby("season")
    lab = d.groupby("season")[["opener", "elig", "qh3", "ko3", "pc3", "long3", "short10"]].mean().round(4)
    lab["n"] = d.groupby("season").size()
    drift = pd.DataFrame({
        "n_elig": g.size(), "qh3_rate_elig": g.qh3.mean(), "long3_rate_elig": g.long3.mean(),
        "oe_qh_raw": g.qh3.sum() / g.e_qh.sum(), "oe_qh_centred": g.qh3.sum() / g.e_qh_c.sum(),
        "oe_long_raw": g.long3.sum() / g.e_long.sum(), "oe_long_centred": g.long3.sum() / g.e_long_c.sum()}).round(4)
    means = d.groupby("season")[["qh3_idx", "qh3_idx_c", "long3_idx", "long3_idx_c", "log_qh3", "log_qh3_c",
                                 "log_long3", "log_long3_c"]].mean().round(4)
    sds = d.groupby("season")[["log_qh3_c", "log_long3_c", "log_p_qh3_c", "log_p_long3_c"]].std().round(4)
    terc, flags = {}, {}
    for T in TEST:
        cuts = q.make_cuts(rows, T - 1)
        te = d[d.season == T]
        terc[T] = {nm: [round(float(x), 3) for x in np.bincount(np.digitize(te[nm].values, cuts[nm], right=True),
                                                               minlength=3) / len(te)]
                   for nm in ("log_qh3", "log_qh3_c", "log_long3", "log_long3_c")}
        terc[T]["rank_qh3"] = [round(float(x), 3) for x in np.bincount(te.tq.values, minlength=3) / len(te)]
        terc[T]["rank_long3"] = [round(float(x), 3) for x in np.bincount(te.tl.values, minlength=3) / len(te)]
        ter = te.to_dict("records")
        flags[T] = {}
        for label, cen in (("rank", True), ("uncentred_prereg", False)):
            fl = [q.flags_for(r) if cen else q.flags_for(r, cuts, prereg=True) for r in ter]
            flags[T][label] = {k: round(sum(k in f for f in fl) / len(ter), 4) for k in (q.FLAG_LONG, q.FLAG_QUICK, q.FLAG_SHORT)}
    exitc = (d.groupby("season").exit_class.value_counts(normalize=True).unstack().round(4)).to_dict("index")
    return {"labels_by_season": lab.reset_index().to_dict("records"),
            "league_drift": drift.reset_index().to_dict("records"),
            "index_means": means.reset_index().to_dict("records"),
            "index_sd_log": sds.reset_index().to_dict("records"),
            "tercile_shares_vs_prior_cuts": terc, "flag_rates": flags, "exit_class_share": exitc}


def sec_g0(d):
    el = d[d.elig == 1].copy()

    def agg(x):
        t = x.groupby(["team_id", "season"]).agg(n=("qh3", "size"), o_qh=("qh3", "sum"), e_qh=("e_qh_c", "sum"),
                                                 o_long=("long3", "sum"), e_long=("e_long_c", "sum")).reset_index()
        t["qh_rate"] = t.o_qh / t.n; t["qh_oe"] = t.o_qh / t.e_qh
        t["long_rate"] = t.o_long / t.n; t["long_oe"] = t.o_long / t.e_long
        return t
    ts = agg(el)
    prev = ts.assign(season=ts.season + 1)
    pairs = ts.merge(prev, on=["team_id", "season"], suffixes=("", "_prev"))
    out = {"team_seasons": int(len(ts)), "pairs": int(len(pairs)), "mean_elig_per_team_season": r4(ts.n.mean()),
           "sd_between_team_seasons": {m: r4(ts[m].std()) for m in ("qh_rate", "qh_oe", "long_rate", "long_oe")},
           "yoy": {}}
    for m in ("qh_rate", "qh_oe", "long_rate", "long_oe"):
        r, rs = corr_pair(pairs[m + "_prev"], pairs[m])
        by = {}
        for T in TEST:
            pp = pairs[pairs.season == T]
            by["%d->%d" % (T - 1, T)] = r4(corr_pair(pp[m + "_prev"], pp[m])[0])
        out["yoy"][m] = {"pearson": r4(r), "spearman": r4(rs), "ci95_team_boot": [r4(x) for x in team_boot_corr(pairs, m + "_prev", m)],
                         "by_pair": by}
    # new arms: pitchers who did not start for this team the season before. A manager effect must show on them.
    allst = d[["team_id", "season", "pitcher_id"]].drop_duplicates()
    prevp = allst.assign(season=allst.season + 1, returning=1)
    el2 = el.merge(prevp, on=["team_id", "season", "pitcher_id"], how="left")
    el2["returning"] = el2.returning.fillna(0).astype(int)
    out["new_arms"] = {}
    for lab, sub in (("new_arms", el2[el2.returning == 0]), ("returning_arms", el2[el2.returning == 1])):
        t = agg(sub)
        t = t[t.n >= 15]
        pp = t.merge(prev, on=["team_id", "season"], suffixes=("", "_prev"))
        res = {"pairs": int(len(pp)), "mean_n": r4(pp.n.mean()) if len(pp) else None}
        for m in ("qh_oe", "long_oe"):
            r, rs = corr_pair(pp[m + "_prev"], pp[m])
            res[m] = {"pearson": r4(r), "spearman": r4(rs),
                      "ci95_team_boot": [r4(x) for x in team_boot_corr(pp, m + "_prev", m)] if len(pp) > 10 else None}
        out["new_arms"][lab] = res
    # split-pitcher reliability inside a season: two disjoint sets of pitchers under the same manager
    el["half"] = el.pitcher_id % 2
    h = el.groupby(["team_id", "season", "half"]).agg(n=("qh3", "size"), o_qh=("qh3", "sum"), e_qh=("e_qh_c", "sum"),
                                                      o_long=("long3", "sum"), e_long=("e_long_c", "sum")).reset_index()
    h["qh_oe"] = h.o_qh / h.e_qh; h["long_oe"] = h.o_long / h.e_long
    a = h[h.half == 0].merge(h[h.half == 1], on=["team_id", "season"], suffixes=("_a", "_b"))
    a = a[(a.n_a >= 20) & (a.n_b >= 20)]
    sp = {"team_seasons": int(len(a)), "mean_n_half": r4((a.n_a.mean() + a.n_b.mean()) / 2)}
    for m in ("qh_oe", "long_oe"):
        r, rs = corr_pair(a[m + "_a"], a[m + "_b"])
        cov = float(np.cov(a[m + "_a"], a[m + "_b"])[0, 1])
        sp[m] = {"pearson": r4(r), "spearman": r4(rs), "ci95_team_boot": [r4(x) for x in team_boot_corr(a, m + "_a", m + "_b")],
                 "implied_true_sd_of_ratio": r4(np.sqrt(cov)) if cov > 0 else 0.0}
    out["split_pitcher_same_season"] = sp
    return out, ts


def sec_mechanism(d, rows):
    el = d[d.elig == 1].copy()
    res = {"by_season": [], "pooled": {}}
    acc = []
    for T in TEST:
        cuts = q.make_cuts(rows, T - 1)
        te = el[el.season == T].copy()
        tr = el[el.season < T]
        for ev, e, team, lpo, pit in (("qh3", "e_qh_c", "qh3_idx_c", "qh3_idx_lpo_c", "p_qh3_idx_c"),
                                      ("long3", "e_long_c", "long3_idx_c", "long3_idx_lpo_c", "p_long3_idx_c")):
            y = te[ev].values.astype(float)
            cl = lambda p: np.clip(p, 0.005, 0.95)
            preds = {"league": cl(te[e].values), "team": cl(te[e].values * te[team].values),
                     "team_lpo": cl(te[e].values * te[lpo].values), "pitcher": cl(te[e].values * te[pit].values)}
            # fitted combination: train on earlier seasons only
            cols = ["log_" + lpo.replace("_idx", ""), "log_" + pit.replace("_idx", "")]
            Xtr = np.column_stack([logit(tr[e].values)] + [tr[c].values for c in cols])
            Xte = np.column_stack([logit(te[e].values)] + [te[c].values for c in cols])
            w = fit_logit(Xtr, tr[ev].values.astype(float), lam=0.0)
            preds["fit_lpo_plus_pitcher"] = predict(w, Xte)
            row = {"season": T, "event": ev, "n": int(len(te)), "rate": r4(y.mean()),
                   "fit_coef_[int,logit_e,log_team_lpo,log_pitcher]": [r4(x) for x in w]}
            for nm, p in preds.items():
                row["brier_" + nm] = r4(((p - y) ** 2).mean())
                if nm != "league":
                    m, se = cboot_mean((p - y) ** 2 - (preds["league"] - y) ** 2, te.date.values)
                    row["dbrier_" + nm] = {"mean_x1e4": r4(m * 1e4), "se_x1e4": r4(se * 1e4)}
            t = te.tq.values if ev == "qh3" else te.tl.values      # cross-team rank third, as of the date
            row["by_team_tercile"] = [{"tercile": j, "n": int((t == j).sum()), "rate": r4(y[t == j].mean()),
                                       "expected": r4(te[e].values[t == j].mean()),
                                       "oe": r4(y[t == j].sum() / te[e].values[t == j].sum())} for j in range(3)]
            dd, se = cboot_diff(y - te[e].values, t == 2, t == 0, te.date.values)
            row["top_minus_bottom_resid"] = {"diff": r4(dd), "se": r4(se), "z": r4(dd / se)}
            res["by_season"].append(row)
            acc.append(pd.DataFrame({"ev": ev, "y": y, "e": te[e].values, "t": t, "date": te.date.values,
                                     "team": preds["team"], "league": preds["league"], "lpo": preds["team_lpo"],
                                     "pit": preds["pitcher"], "fit": preds["fit_lpo_plus_pitcher"]}))
    A = pd.concat(acc)
    for ev in ("qh3", "long3"):
        x = A[A.ev == ev]
        y = x.y.values
        o = {"n": int(len(x)), "rate": r4(y.mean()), "brier_league": r4(((x.league - y) ** 2).mean())}
        for nm in ("team", "lpo", "pit", "fit"):
            m, se = cboot_mean((x[nm].values - y) ** 2 - (x.league.values - y) ** 2, x.date.values)
            o["dbrier_" + nm] = {"mean_x1e4": r4(m * 1e4), "se_x1e4": r4(se * 1e4), "z": r4(m / se)}
        dd, se = cboot_diff(y - x.e.values, x.t.values == 2, x.t.values == 0, x.date.values)
        o["top_minus_bottom_resid"] = {"diff": r4(dd), "se": r4(se), "z": r4(dd / se)}
        o["by_team_tercile"] = [{"tercile": j, "n": int((x.t == j).sum()), "rate": r4(y[x.t.values == j].mean()),
                                 "expected": r4(x.e.values[x.t.values == j].mean())} for j in range(3)]
        res["pooled"][ev] = o
    return res


def leg_cls(stat, k):
    if stat == "outs":
        return "A_outs10_12" if k <= 12 else "B_outs13_15" if k <= 15 else "C_outs16_18" if k <= 18 else "D_outs19_21"
    return "K_floor2_3" if k <= 3 else "K_mid4_7" if k <= 7 else "K_ceil8_10"


def sec_legs_model(d, rows):
    recs = []
    for T in TEST:
        cuts = q.make_cuts(rows, T - 1)
        tr, te = d[d.season < T], d[d.season == T]
        tq, tl = te.tq.values, te.tl.values                        # cross-team rank thirds, as of the date
        Xs = {}
        for arm, cols in ARMS.items():
            mu, sd = tr[cols].mean().values, tr[cols].std().replace(0, 1).values
            Xs[arm] = ((tr[cols].values - mu) / sd, (te[cols].values - mu) / sd)
        for stat, rungs in (("outs", OUT_RUNGS), ("k", K_RUNGS)):
            for kk in rungs:
                ytr = (tr[stat] >= kk).astype(float).values
                yte = (te[stat] >= kk).astype(float).values
                rec = pd.DataFrame({"season": T, "stat": stat, "rung": kk, "cls": leg_cls(stat, kk), "y": yte,
                                    "date": te.date.values, "tq": tq, "tl": tl})
                for arm in ARMS:
                    rec["p_" + arm] = predict(fit_logit(Xs[arm][0], ytr), Xs[arm][1])
                recs.append(rec)
    L = pd.concat(recs, ignore_index=True)
    out = {"n_leg_rows": int(len(L)), "starts_scored": int(d[d.season.isin(TEST)].shape[0]), "by_class": {}, "by_class_season": []}
    arms = [a for a in ARMS if a != "base"]
    for cls, x in L.groupby("cls"):
        y = x.y.values
        lock = np.maximum(x.p_base.values, 1 - x.p_base.values) >= 0.90
        o = {"n": int(len(x)), "base_rate": r4(y.mean()), "brier_base": r4(((x.p_base - y) ** 2).mean()), "n_lock_base": int(lock.sum())}
        for arm in arms:
            dbr = (x["p_" + arm].values - y) ** 2 - (x.p_base.values - y) ** 2
            m, se = cboot_mean(dbr, x.date.values)
            o["dbrier_" + arm] = {"mean_x1e4": r4(m * 1e4), "se_x1e4": r4(se * 1e4), "z": r4(m / se)}
            if lock.sum() > 50:
                m2, se2 = cboot_mean(dbr[lock], x.date.values[lock])
                o["dbrier_lock_" + arm] = {"mean_x1e4": r4(m2 * 1e4), "se_x1e4": r4(se2 * 1e4), "z": r4(m2 / se2)}
        # lock-zone calibration, not folded: YES legs rated >= 90% and NO legs rated >= 90%
        o["lock_calibration"] = {}
        for arm in ["base"] + arms:
            p = x["p_" + arm].values
            for side, sp, hit in (("yes", p, y), ("no", 1 - p, 1 - y)):
                m_ = sp >= 0.90
                if m_.sum() < 200:
                    continue
                gap, se = cboot_mean((hit - sp)[m_], x.date.values[m_])
                o["lock_calibration"]["%s_%s" % (arm, side)] = {
                    "n": int(m_.sum()), "pred": r4(sp[m_].mean()), "hit": r4(hit[m_].mean()), "gap_pp": r4(gap * 100),
                    "se_pp": r4(se * 100), "brier": r4(((sp[m_] - hit[m_]) ** 2).mean())}
        # sorting test on base-arm 90%+ legs: residual in the top index third minus the bottom third
        o["sorting"] = {}
        for side, sp, hit in (("yes", x.p_base.values, y), ("no", 1 - x.p_base.values, 1 - y)):
            m_ = sp >= 0.90
            if m_.sum() < 600:
                continue
            for nm, t in (("qh3", x.tq.values), ("long3", x.tl.values)):
                dd, se = cboot_diff(hit - sp, m_ & (t == 2), m_ & (t == 0), x.date.values)
                per = {}
                for T in TEST:
                    ms = m_ & (x.season.values == T)
                    d2, s2 = cboot_diff(hit - sp, ms & (t == 2), ms & (t == 0), x.date.values)
                    per[T] = r4(None if d2 is None else d2 * 100)
                o["sorting"]["%s_by_%s" % (side, nm)] = {
                    "n_top": int((m_ & (t == 2)).sum()), "n_bottom": int((m_ & (t == 0)).sum()),
                    "hit_top": r4(hit[m_ & (t == 2)].mean()), "hit_bottom": r4(hit[m_ & (t == 0)].mean()),
                    "resid_top_minus_bottom_pp": r4(dd * 100), "se_pp": r4(se * 100), "z": r4(dd / se), "by_season_pp": per}
        out["by_class"][cls] = o
    for (cls, T), x in L.groupby(["cls", "season"]):
        y = x.y.values
        row = {"cls": cls, "season": int(T), "n": int(len(x))}
        for arm in arms:
            m, se = cboot_mean((x["p_" + arm].values - y) ** 2 - (x.p_base.values - y) ** 2, x.date.values)
            row["dbrier_" + arm + "_x1e4"] = r4(m * 1e4)
            row["se_" + arm + "_x1e4"] = r4(se * 1e4)
        out["by_class_season"].append(row)
    return out


def sec_kalshi(d, rows, src, outdir):
    qd = pd.read_parquet("%s/kalshi_k_quotes.parquet" % src)
    n0 = len(qd)
    qd = qd[qd.result.isin(["yes", "no"]) & qd.yes_bid_pre.notna() & qd.yes_ask_pre.notna() & (qd.quote_ts < qd.tip_ts)].copy()
    qd["game_pk"] = qd.game_pk.astype(int)
    qd["player_norm"] = [q.norm_name(t.split(":")[0]) for t in qd.title]
    qd["rung"] = (qd.floor_strike + 0.5).astype(int)
    s26 = d[d.season == 2026].copy()
    s26["player_norm"] = [q.norm_name(n) for n in s26.name]
    feats = ["team_id", "pitcher_id", "date", "outs", "bf", "pit", "runs", "k", "exit_class", "u_short10", "u_tto3",
             "u_outs", "p_pit", "p_bf", "leash_bucket", "tq", "tl"] + list(q.LOG_NAMES)
    j = qd.merge(s26[["game_pk", "player_norm"] + feats], on=["game_pk", "player_norm"], how="left")
    matched = j.pitcher_id.notna()
    cov = {"quote_rows": int(n0), "usable_pre_game_two_sided": int(len(qd)), "joined_to_actual_starter": int(matched.sum()),
           "unmatched": int((~matched).sum()), "pitcher_games": int(j[matched].groupby(["game_pk", "pitcher_id"]).ngroups),
           "dates": int(j[matched].date.nunique()),
           "graded_k_matches_box": r4(((j[matched].k >= j[matched].rung) == (j[matched].result == "yes")).mean())}
    j = j[matched].copy()
    cuts = q.make_cuts(rows, 2025)
    tr = d[d.season < 2026]
    srec = {(int(r["game_pk"]), int(r["pitcher_id"])): r for r in rows if int(r["season"]) == 2026}
    legs = []
    for r in j.itertuples():
        f = srec[(int(r.game_pk), int(r.pitcher_id))]
        sh = q.shadow_row(r.date, r.game_pk, r.team_id, r.pitcher_id, f["name"], f, cuts, None, None, "research")
        for side in ("yes", "no"):
            a = q.annotate_leg(sh, "k", r.rung, side, yes_bid=float(r.yes_bid_pre), yes_ask=float(r.yes_ask_pre), ticker=r.ticker)
            a["hit"] = int((r.result == "yes") == (side == "yes"))
            a["flags_uncentred_prereg"] = sh["flags_uncentred_prereg"]
            a["lead_min"] = round(float(r.tip_ts - r.quote_ts) / 60.0, 1)
            a["k_actual"] = int(r.k); a["bf_actual"] = int(r.bf); a["exit_class"] = r.exit_class
            for nm in q.LOG_NAMES + ("u_short10", "u_tto3"):
                a[nm] = round(float(getattr(r, nm)), 5)
            legs.append(a)
    # saved extract: only the legs this program buys (85c+ on the side bought), without the 12 log columns
    drop = set(q.LOG_NAMES) - {"log_long3_c", "log_qh3_c"}
    q.write_jsonl("%s/kalshi_k_legs_2026_85c_plus.jsonl" % outdir,
                  [{k: v for k, v in a.items() if k not in drop} for a in legs if a["side_ask"] >= 0.85])
    Lg = pd.DataFrame(legs)
    Lg["resid_ask"] = Lg.hit - Lg.side_ask
    Lg["resid_mid"] = Lg.hit - Lg.side_mid
    Lg["band"] = np.where(Lg.side_ask >= 0.90, "90+", np.where(Lg.side_ask >= 0.85, "85-90", "other"))
    Lg["long_flag_prereg"] = [q.FLAG_LONG in f for f in Lg.flags_uncentred_prereg]
    Lg["long_flag"] = [q.FLAG_LONG in f for f in Lg["flags"]]       # Lg.flags is a pandas attribute
    Lg["quick_flag"] = [q.FLAG_QUICK in f for f in Lg["flags"]]
    Lg["short_flag"] = [q.FLAG_SHORT in f for f in Lg["flags"]]
    z = {nm: (float(tr[nm].mean()), float(tr[nm].std())) for nm in list(q.LOG_NAMES) + ["u_short10", "u_tto3"]}
    out = {"coverage": cov, "cuts_fit_through": 2025, "cells": {}, "ladder": {}}

    def summ(x):
        if len(x) == 0:
            return {"n": 0}
        ra, sa = cboot_mean(x.resid_ask.values, x.slate_date.values)
        rm, sm = cboot_mean(x.resid_mid.values, x.slate_date.values)
        return {"n": int(len(x)), "dates": int(x.slate_date.nunique()), "pitcher_games": int(x.groupby(["game_pk", "pitcher_id"]).ngroups),
                "hit": r4(x.hit.mean()), "ask": r4(x.side_ask.mean()), "mid": r4(x.side_mid.mean()),
                "hit_minus_ask_pp": r4(ra * 100), "se_ask_pp": r4(sa * 100), "hit_minus_mid_pp": r4(rm * 100),
                "se_mid_pp": r4(sm * 100), "brier_mid": r4(((x.side_mid - x.hit) ** 2).mean())}

    for side, cname in (("no", "no_ceiling"), ("yes", "yes_floor")):
        for band in ("90+", "85-90", "85+"):
            for tight in (True, False):
                x = Lg[(Lg.side == side) & (Lg.band.isin(["90+", "85-90"] if band == "85+" else [band]))]
                if tight:
                    x = x[x.tight]
                if len(x) < 150:
                    continue
                cell = {"all": summ(x), "by_rung": {int(k): summ(v) for k, v in x.groupby("rung") if len(v) >= 100}}
                for nm in ("long3", "qh3"):
                    t = x["%s_tercile" % nm].values                # rank third carried on the leg annotation
                    cell["by_%s_tercile" % nm] = [summ(x[t == jx]) for jx in range(3)]
                    dd, se = cboot_diff(x.resid_mid.values, t == 2, t == 0, x.slate_date.values)
                    cell["%s_top_minus_bottom_resid_mid_pp" % nm] = None if dd is None else {"diff": r4(dd * 100), "se": r4(se * 100), "z": r4(dd / se)}
                for fl in ("long_flag", "long_flag_prereg", "quick_flag", "short_flag"):
                    m_ = x[fl].values.astype(bool)
                    dd, se = cboot_diff(x.resid_ask.values, m_, ~m_, x.slate_date.values)
                    cell[fl] = {"flagged": summ(x[m_]), "unflagged": summ(x[~m_]),
                                "flagged_minus_unflagged_resid_ask_pp": None if dd is None else {"diff": r4(dd * 100), "se": r4(se * 100), "z": r4(dd / se)}}
                sl = {}
                for nm in list(q.LOG_NAMES) + ["u_short10", "u_tto3"]:
                    zz = (x[nm].values - z[nm][0]) / z[nm][1]
                    b, se = offset_logit(x.hit.values, logit(x.side_mid.values), zz, x.slate_date.values)
                    sl[nm] = {"b_per_sd": r4(b[1]), "se": r4(se[1]), "z": r4(b[1] / se[1]), "intercept": r4(b[0])}
                cell["offset_logit_slopes_on_mid"] = sl
                out["cells"]["%s_%s_%s" % (cname, band, "tight" if tight else "anywidth")] = cell
    # whole ladder, YES result against the YES mid: does the index move strikeouts at all beyond the price?
    yes = Lg[(Lg.side == "yes") & Lg.tight]
    for lab, x in (("all_rungs", yes), ("rungs_2_3", yes[yes.rung <= 3]), ("rungs_4_6", yes[(yes.rung >= 4) & (yes.rung <= 6)]),
                   ("rungs_7_plus", yes[yes.rung >= 7])):
        sl = {"n": int(len(x)), "hit": r4(x.hit.mean()), "mid": r4(x.side_mid.mean()), "brier_mid": r4(((x.side_mid - x.hit) ** 2).mean())}
        for nm in ("log_long3_c", "log_qh3_c", "log_long3", "log_qh3", "log_long3_lpo_c", "log_qh3_lpo_c", "log_p_long3_c",
                   "log_p_qh3_c", "u_short10", "u_tto3"):
            zz = (x[nm].values - z[nm][0]) / z[nm][1]
            b, se = offset_logit(x.hit.values, logit(x.side_mid.values), zz, x.slate_date.values)
            sl[nm] = {"b_per_sd": r4(b[1]), "se": r4(se[1]), "z": r4(b[1] / se[1])}
        out["ladder"][lab] = sl
    # how a NO ceiling loses: exit class of the start behind each losing 90%+ NO leg (post-mortem use)
    no90 = Lg[(Lg.side == "no") & (Lg.band == "90+") & Lg.tight]
    pg = no90.sort_values("rung").drop_duplicates(["game_pk", "pitcher_id"])
    out["no_ceiling_postmortem"] = {
        "pitcher_games": int(len(pg)), "lost": int((pg.hit == 0).sum()),
        "exit_class_share_all": {k: r4(v) for k, v in pg.exit_class.value_counts(normalize=True).items()},
        "exit_class_share_lost": {k: r4(v) for k, v in pg[pg.hit == 0].exit_class.value_counts(normalize=True).items()},
        "loss_rate_by_exit_class": {k: {"n": int(len(v)), "lost": r4(1 - v.hit.mean())} for k, v in pg.groupby("exit_class")}}
    yes90 = Lg[(Lg.side == "yes") & (Lg.band == "90+") & Lg.tight]
    pg = yes90.sort_values("rung", ascending=False).drop_duplicates(["game_pk", "pitcher_id"])
    out["yes_floor_postmortem"] = {
        "pitcher_games": int(len(pg)), "lost": int((pg.hit == 0).sum()),
        "exit_class_share_all": {k: r4(v) for k, v in pg.exit_class.value_counts(normalize=True).items()},
        "exit_class_share_lost": {k: r4(v) for k, v in pg[pg.hit == 0].exit_class.value_counts(normalize=True).items()},
        "loss_rate_by_exit_class": {k: {"n": int(len(v)), "lost": r4(1 - v.hit.mean())} for k, v in pg.groupby("exit_class")}}
    return out


def team_open_rows(state, rows, src):
    """Opening index of every team for the season after the last one on disk (what a 2027 slate would read)."""
    gm = pd.read_parquet("%s/games_2026.parquet" % src)[["home_id", "home"]].drop_duplicates()
    names = dict(zip(gm.home_id.astype(int), gm.home))
    last = max(int(r["season"]) for r in rows)
    pct = state.team_pct_table(last + 1)
    out = []
    for t in sorted(names):
        f = state.features(t, 0, last + 1, None, pct)
        out.append({"team_id": int(t), "team": names[t], "season": last + 1, "mgr_source": f["mgr_source"],
                    "qh3_idx": r4(f["qh3_idx_c"]), "long3_idx": r4(f["long3_idx_c"]),
                    "qh3_pct": r4(f["qh3_pct"]), "long3_pct": r4(f["long3_pct"]),
                    "qh3_tercile": q.pct_tercile(f["qh3_pct"]), "long3_tercile": q.pct_tercile(f["long3_pct"]),
                    "qh3_obs_prev": f["qh3_num_prev"], "long3_obs_prev": f["long3_num_prev"],
                    "u_short10": r4(f["u_short10"]), "u_tto3": r4(f["u_tto3"]), "flags": q.flags_for(f),
                    "note": "previous-season ratio shrunk toward 1; resets if the manager changed"})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--managers", default=None)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    look = q.manager_lookup_from_csv(a.managers) if a.managers else None
    rows, state = q.build_asof(q.load_starts(a.src), look)
    d = pd.DataFrame(rows)
    d["tq"] = [q.pct_tercile(p) for p in d.qh3_pct]
    d["tl"] = [q.pct_tercile(p) for p in d.long3_pct]
    res = {"inputs": {"src": a.src, "starts": int(len(d)), "mgr_source": "manager" if look else "team_proxy",
                      "boot_reps": BOOT, "seed": 258}}
    res["desc"] = sec_desc(d, rows)
    res["g0"], ts = sec_g0(d)
    res["mechanism"] = sec_mechanism(d, rows)
    res["legs_model"] = sec_legs_model(d, rows)
    res["kalshi"] = sec_kalshi(d, rows, a.src, a.out)
    q.write_jsonl("%s/team_season_oe.jsonl" % a.out, json.loads(ts.round(5).to_json(orient="records")))
    q.write_jsonl("%s/team_open_2027.jsonl" % a.out, team_open_rows(state, rows, a.src))
    with open("%s/wf_results.json" % a.out, "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    print(json.dumps({"ok": True, "starts": int(len(d)), "kalshi": res["kalshi"]["coverage"]}))


if __name__ == "__main__":
    main()
