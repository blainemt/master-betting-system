#!/usr/bin/env python3
"""CLA-144 evaluation on box outcomes (two seasons): points YES floors and NO ceilings.

Chronological walk-forward, expanding window, test blocks by calendar month.
Baseline = shape ladder on the player's own strictly-earlier points and minutes.
Arms = baseline + one self-creation feature group. Paired Brier difference with a
slate-date-clustered standard error. Bucket tables on 90%+ legs.

Reads feat144.jsonl only. Writes eval_box_*.csv beside this script.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"   # the box is oversubscribed; threaded BLAS stalls

import json
import math
import sys
from collections import defaultdict

import numpy as np
import pandas as pd


def logit_fit(X, y, lam=1.0, iters=25):
    """Ridge logistic by Newton steps (intercept unpenalised). X already has no intercept column."""
    n, k = X.shape
    A = np.hstack([np.ones((n, 1)), X])
    w = np.zeros(k + 1)
    yb = min(max(y.mean(), 1e-4), 1 - 1e-4)
    w[0] = math.log(yb / (1 - yb))
    P = np.eye(k + 1) * lam
    P[0, 0] = 0.0
    for _ in range(iters):
        z = np.clip(A @ w, -30, 30)
        p = 1.0 / (1.0 + np.exp(-z))
        g = A.T @ (y - p) - P @ w
        H = (A * (p * (1 - p))[:, None]).T @ A + P
        step = np.linalg.solve(H, g)
        w = w + step
        if np.abs(step).max() < 1e-7:
            break
    return w

OUT = "/workspace/master-betting/research/claude_architect/reports/CLA-144_scripts/"
RUNGS = [5, 10, 15, 20, 25, 30, 35, 40]
FOLDS = [("2025-12-01", "2026-01-01"), ("2026-01-01", "2026-02-01"), ("2026-02-01", "2026-03-01"),
         ("2026-03-01", "2026-08-01"), ("2026-10-01", "2026-12-01"), ("2026-12-01", "2027-01-01")]
BASE = ["b1", "b2", "b3", "b4", "b5", "b6", "b7", "b8", "b9", "b10"]
GROUPS = {
    "share": ["uas", "sca_sh", "scp_sh"],
    "uas_only": ["uas"],
    "sca_only": ["sca_sh"],
    "eff": ["sc_efg"],
    "share+eff": ["uas", "sca_sh", "scp_sh", "sc_efg"],
    "type_only": ["od_sh", "od_efg", "pu3_sh"],
    "depend": ["feed_sh", "feed_miss", "fo_x"],
    "opp": ["d_sc_efg", "d_sca_sh", "x_opp"],
    "volume": ["scp_rel", "asp_rel", "ft_sh"],
    "all": ["uas", "sca_sh", "scp_sh", "sc_efg", "od_sh", "od_efg", "pu3_sh", "feed_sh", "feed_miss", "fo_x",
            "d_sc_efg", "d_sca_sh", "x_opp", "scp_rel", "asp_rel", "ft_sh"],
    # control arms: generic opponent defence (points allowed per game) and shot volume
    "ctrl": ["d_ppg", "fga_pg", "ft_sh"],
    "ctrl+share": ["d_ppg", "fga_pg", "ft_sh", "uas", "sca_sh", "scp_sh"],
    "ctrl+opp": ["d_ppg", "fga_pg", "ft_sh", "d_sc_efg", "d_sca_sh", "x_opp"],
    "ctrl+share+opp": ["d_ppg", "fga_pg", "ft_sh", "uas", "sca_sh", "scp_sh", "d_sc_efg", "d_sca_sh", "x_opp"],
}
CTRL_ARMS = ["ctrl+share", "ctrl+opp", "ctrl+share+opp"]
BUCKET_FEATS = ["uas", "sca_sh", "scp_sh", "sc_efg", "od_sh", "feed_sh", "d_sc_efg", "d_sca_sh"]


def load():
    rows = []
    with open(OUT + "feat144.jsonl") as f:
        for line in f:
            r = json.loads(line)
            ft = r["f"]
            wp = ft.get("wp") or []
            if ft["n"] < 8 or len(wp) < 8:
                continue
            wm = ft["wm"]
            pmin = float(np.mean(wm[-10:]))
            if pmin < 15:
                continue
            mu = float(np.mean(wp))
            md = float(np.median(wp))
            sd = float(np.std(wp, ddof=1))
            mu5 = float(np.mean(wp[-5:]))
            l3m = float(np.mean(wm[-3:]))
            sr = float(np.mean(ft["wst"][-10:]))
            n = len(wp)
            base = {"g": r["g"], "sd": r["sd"], "se": r["se"], "id": r["id"], "pts": r["pts"], "mu": mu, "md": md,
                    "sdw": sd, "pmin": pmin, "sr": sr, "n": n,
                    "uas": ft["uas"], "sca_sh": ft["sca_sh"], "scp_sh": ft["scp_sh"], "sc_efg": ft["sc_efg"],
                    "od_sh": ft["od_sh"], "od_efg": ft["od_efg"], "pu3_sh": ft["pu3_sh"], "ft_sh": ft["ft_sh"],
                    "feed_sh": ft.get("feed_sh", np.nan), "feed_miss": 0.0 if "feed_sh" in ft else 1.0,
                    "feeder_out": r.get("feeder_out"),
                    "scp_rel": ft.get("scp_pg", 0.0) / max(mu, 2.0), "asp_rel": ft.get("asp_pg", 0.0) / max(mu, 2.0),
                    "d_sc_efg": r["O"]["d_sc_efg"], "d_sca_sh": r["O"]["d_sca_sh"], "v_sca": ft["v_sca"],
                    "d_ppg": r["O"]["d_ppg"] if r["O"]["d_ppg"] is not None else np.nan, "fga_pg": ft.get("fga_pg", np.nan),
                    "min": r["min"]}
            lgv = ft["lg"]
            base["x_opp"] = (ft["sca_sh"] - lgv["sca_sh"]) * (r["O"]["d_sc_efg"] - lgv["sc_efg"]) * 100.0
            asd = 1.0 - ft["uas"]
            base["fo_x"] = (1.0 if r.get("feeder_out") == 1 else 0.0) * asd
            for K in RUNGS:
                cnt = sum(1 for v in wp if v >= K)
                pe = (cnt + 0.5) / (n + 1.0)
                row = dict(base)
                row.update({"k": K, "y": 1 if r["pts"] >= K else 0,
                            "b1": math.log(K / max(mu, 2.0)), "b2": (K - mu) / max(sd, 2.0),
                            "b3": math.log(pe / (1 - pe)), "b4": (mu5 - mu) / max(mu, 4.0), "b5": math.log(max(mu, 2.0)),
                            "b6": (pmin - 28) / 6.0, "b7": (l3m - pmin) / 5.0, "b8": sr, "b9": min(n, 20) / 20.0,
                            "b10": 1.0 if r.get("newteam") else 0.0, "pe": pe})
                if K <= md:
                    row["rg"] = "dn"
                elif K > mu:
                    row["rg"] = "up"
                else:
                    continue
                rows.append(row)
    return pd.DataFrame(rows)


def fit_predict(tr, te, cols):
    Xtr = tr[cols].to_numpy(dtype=float)
    Xte = te[cols].to_numpy(dtype=float)
    m = np.nanmean(Xtr, axis=0)
    Xtr = np.where(np.isnan(Xtr), m, Xtr)
    Xte = np.where(np.isnan(Xte), m, Xte)
    s = Xtr.std(axis=0)
    s = np.where(s < 1e-9, 1.0, s)
    Ztr = (Xtr - m) / s
    Zte = (Xte - m) / s
    w = logit_fit(Ztr, tr["y"].to_numpy(dtype=float))
    z = np.clip(w[0] + Zte @ w[1:], -30, 30)
    return 1.0 / (1.0 + np.exp(-z)), w[1:]


def cl_mean(v, sd):
    """Mean of v with slate-date-clustered SE."""
    v = np.asarray(v, dtype=float)
    N = len(v)
    if N == 0:
        return (np.nan, np.nan, 0, 0)
    m = v.mean()
    s = pd.Series(v - m).groupby(np.asarray(sd)).sum()
    G = len(s)
    if G < 2:
        return (m, np.nan, N, G)
    se = math.sqrt(G / (G - 1.0) * float((s ** 2).sum())) / N
    return (m, se, N, G)


def main():
    df = load()
    print("rows", len(df), "player-games", df[["g", "id"]].drop_duplicates().shape[0], "by season", df.groupby("se")["y"].size().to_dict(),
          "by region", df.groupby("rg")["y"].size().to_dict())
    res = []
    coefs = []
    oof = []
    for rg in ("dn", "up"):
        D = df[df.rg == rg]
        for (d0, d1) in FOLDS:
            tr = D[D.sd < d0]
            te = D[(D.sd >= d0) & (D.sd < d1)].copy()
            if len(tr) < 500 or len(te) == 0:
                continue
            p0, _ = fit_predict(tr, te, BASE)
            te["p0"] = p0
            for gname, cols in GROUPS.items():
                p1, w = fit_predict(tr, te, BASE + cols)
                te["p_" + gname] = p1
                for c, wv in zip(cols, w[len(BASE):]):
                    coefs.append({"rg": rg, "fold": d0, "group": gname, "feat": c, "std_coef": round(float(wv), 4)})
            # walk-forward tercile cuts from training rows
            for bf in BUCKET_FEATS:
                q = tr[bf].quantile([1 / 3, 2 / 3]).to_numpy()
                te["t_" + bf] = np.where(te[bf].isna(), -1, np.where(te[bf] <= q[0], 0, np.where(te[bf] <= q[1], 1, 2)))
            te["fold"] = d0
            oof.append(te)
    O = pd.concat(oof, ignore_index=True)
    O.to_csv(OUT + "eval_box_oof.csv", index=False)
    pd.DataFrame(coefs).to_csv(OUT + "eval_box_coefs.csv", index=False)

    # ---- model comparison
    out = []
    slices = {"dn": [("all", lambda d: d.p0 > -1), ("p0>=0.90", lambda d: d.p0 >= 0.90), ("p0>=0.95", lambda d: d.p0 >= 0.95),
                     ("star floor (mu>=20, sr>=0.8, K<=0.5*md)", lambda d: (d.mu >= 20) & (d.sr >= 0.8) & (d.k <= 0.5 * d.md))],
              "up": [("all", lambda d: d.p0 > -1), ("p0<=0.10 (NO 90%+)", lambda d: d.p0 <= 0.10), ("p0<=0.05 (NO 95%+)", lambda d: d.p0 <= 0.05),
                     ("breakout zone 0.10<p0<=0.35", lambda d: (d.p0 > 0.10) & (d.p0 <= 0.35))]}
    for rg in ("dn", "up"):
        D = O[O.rg == rg]
        for sname, sf in slices[rg]:
            S = D[sf(D)]
            if len(S) == 0:
                continue
            y = S.y.to_numpy()
            b0 = (S.p0 - y) ** 2
            hit = y.mean() if rg == "dn" else 1 - y.mean()
            exp = S.p0.mean() if rg == "dn" else 1 - S.p0.mean()
            ll0 = -np.mean(y * np.log(np.clip(S.p0, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - S.p0, 1e-6, 1)))
            out.append({"rg": rg, "slice": sname, "arm": "baseline", "n": len(S), "dates": S.sd.nunique(), "leg_hit": round(hit, 4),
                        "leg_expected": round(exp, 4), "brier": round(b0.mean(), 5), "logloss": round(ll0, 5), "d_brier": 0, "se": 0, "z": 0})
            for gname in GROUPS:
                p1 = S["p_" + gname]
                d = (p1 - y) ** 2 - b0
                m, se, N, G = cl_mean(d, S.sd)
                ll1 = -np.mean(y * np.log(np.clip(p1, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p1, 1e-6, 1)))
                e1 = p1.mean() if rg == "dn" else 1 - p1.mean()
                out.append({"rg": rg, "slice": sname, "arm": gname, "n": N, "dates": G, "leg_hit": round(hit, 4), "leg_expected": round(e1, 4),
                            "brier": round(((p1 - y) ** 2).mean(), 5), "logloss": round(ll1, 5), "d_brier": round(m, 6),
                            "se": round(se, 6), "z": round(m / se, 2) if se and se > 0 else np.nan})
    R = pd.DataFrame(out)
    R.to_csv(OUT + "eval_box_models.csv", index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)
    print(R.to_string(index=False))

    # ---- controlled comparison: arm vs the control arm (generic defence + shot volume)
    cc = []
    for rg in ("dn", "up"):
        D = O[O.rg == rg]
        for sname, sf in slices[rg]:
            S0 = D[sf(D)]
            for se_lab, S in (("both", S0), ("2526", S0[S0.se == "2526"]), ("2627", S0[S0.se == "2627"])):
                if len(S) == 0:
                    continue
                y = S.y.to_numpy()
                bc = (S["p_ctrl"] - y) ** 2
                m0, s0, N, G = cl_mean(bc - (S.p0 - y) ** 2, S.sd)
                cc.append({"rg": rg, "slice": sname, "season": se_lab, "arm": "ctrl vs baseline", "n": N, "dates": G,
                           "d_brier": round(m0, 6), "se": round(s0, 6), "z": round(m0 / s0, 2) if s0 else np.nan})
                for gname in CTRL_ARMS:
                    m, s_, N, G = cl_mean((S["p_" + gname] - y) ** 2 - bc, S.sd)
                    cc.append({"rg": rg, "slice": sname, "season": se_lab, "arm": gname + " vs ctrl", "n": N, "dates": G,
                               "d_brier": round(m, 6), "se": round(s_, 6), "z": round(m / s_, 2) if s_ else np.nan})
    CC = pd.DataFrame(cc)
    CC.to_csv(OUT + "eval_box_controls.csv", index=False)
    print("CONTROLLED COMPARISON")
    print(CC.to_string(index=False))
    # bucket gaps measured against the control arm (expectation = p_ctrl)
    cb = []
    for (nm, rg, sf) in (("floor YES p0>=0.90", "dn", lambda d: d.p0 >= 0.90), ("breakout YES 0.10<p0<=0.35", "up", lambda d: (d.p0 > 0.10) & (d.p0 <= 0.35)),
                         ("ceiling NO p0<=0.10", "up", lambda d: d.p0 <= 0.10)):
        D = O[O.rg == rg]
        D = D[sf(D)]
        for bf in ("sca_sh", "uas", "od_sh", "d_sc_efg", "d_sca_sh"):
            for se_lab, DS in (("both", D), ("2526", D[D.se == "2526"]), ("2627", D[D.se == "2627"])):
                r_ = {"leg_set": nm, "feature": bf, "season": se_lab}
                for t, lab in ((0, "low"), (2, "high")):
                    S = DS[DS["t_" + bf] == t]
                    m, se, N, G = cl_mean(S.y - S["p_ctrl"], S.sd)
                    r_["n_" + lab] = N
                    r_["gap_" + lab] = round(m, 4)
                    r_["se_" + lab] = round(se, 4)
                r_["high_minus_low"] = round(r_["gap_high"] - r_["gap_low"], 4)
                r_["z_approx"] = round((r_["gap_high"] - r_["gap_low"]) / math.sqrt(r_["se_high"] ** 2 + r_["se_low"] ** 2), 2)
                cb.append(r_)
    CB = pd.DataFrame(cb)
    CB.to_csv(OUT + "eval_box_buckets_vs_ctrl.csv", index=False)
    print("BUCKETS VS CONTROL ARM (y - p_ctrl; YES outcome)")
    print(CB.to_string(index=False))

    # by-season split of the two headline slices
    bs = []
    for rg, sf, nm in (("dn", lambda d: d.p0 >= 0.90, "floor p0>=0.90"), ("up", lambda d: d.p0 <= 0.10, "NO p0<=0.10")):
        D = O[(O.rg == rg)]
        D = D[sf(D)]
        for se, S in D.groupby("se"):
            y = S.y.to_numpy()
            b0 = (S.p0 - y) ** 2
            for gname in ("share", "eff", "share+eff", "type_only", "depend", "opp", "volume", "all"):
                m, s_, N, G = cl_mean((S["p_" + gname] - y) ** 2 - b0, S.sd)
                bs.append({"slice": nm, "season": se, "arm": gname, "n": N, "dates": G, "d_brier": round(m, 6), "se": round(s_, 6),
                           "z": round(m / s_, 2) if s_ else np.nan})
    BS = pd.DataFrame(bs)
    BS.to_csv(OUT + "eval_box_models_by_season.csv", index=False)
    print(BS.to_string(index=False))

    # ---- baseline calibration table
    cal = []
    for rg in ("dn", "up"):
        D = O[O.rg == rg]
        bins = [0, .02, .05, .10, .20, .35, .5, .65, .8, .9, .95, .98, 1.0001]
        D = D.assign(bin=pd.cut(D.p0, bins, right=False))
        for b, S in D.groupby("bin", observed=True):
            m, se, N, G = cl_mean(S.y - S.p0, S.sd)
            cal.append({"rg": rg, "p0_bin": str(b), "n": N, "mean_p0": round(S.p0.mean(), 4), "rate": round(S.y.mean(), 4),
                        "gap": round(m, 4), "se": round(se, 4)})
    C = pd.DataFrame(cal)
    C.to_csv(OUT + "eval_box_calibration.csv", index=False)
    print(C.to_string(index=False))

    # ---- bucket tables on 90%+ legs
    bk = []
    specs = [("floor YES p0>=0.90", "dn", lambda d: d.p0 >= 0.90, +1), ("floor YES p0>=0.95", "dn", lambda d: d.p0 >= 0.95, +1),
             ("star floor", "dn", lambda d: (d.mu >= 20) & (d.sr >= 0.8) & (d.k <= 0.5 * d.md), +1),
             ("ceiling NO p0<=0.10", "up", lambda d: d.p0 <= 0.10, -1), ("ceiling NO p0<=0.05", "up", lambda d: d.p0 <= 0.05, -1),
             ("breakout YES 0.10<p0<=0.35", "up", lambda d: (d.p0 > 0.10) & (d.p0 <= 0.35), +1)]
    for (nm, rg, sf, sign) in specs:
        D = O[O.rg == rg]
        D = D[sf(D)]
        for bf in BUCKET_FEATS:
            for se_lab, DS in (("both", D), ("2526", D[D.se == "2526"]), ("2627", D[D.se == "2627"])):
                cells = {}
                for t in (0, 1, 2):
                    S = DS[DS["t_" + bf] == t]
                    if len(S) == 0:
                        continue
                    if sign > 0:
                        hit, exp, e = S.y.mean(), S.p0.mean(), (S.y - S.p0)
                    else:
                        hit, exp, e = 1 - S.y.mean(), 1 - S.p0.mean(), (S.p0 - S.y)
                    m, se, N, G = cl_mean(e, S.sd)
                    cells[t] = (m, se, N)
                    bk.append({"leg_set": nm, "feature": bf, "season": se_lab, "tercile": ["low", "mid", "high"][t], "n": N, "dates": G,
                               "feat_mean": round(S[bf].mean(), 4), "expected": round(exp, 4), "hit": round(hit, 4), "hit_minus_exp": round(m, 4),
                               "se": round(se, 4), "z": round(m / se, 2) if se and se > 0 else np.nan,
                               "brier": round(((S.p0 - S.y) ** 2).mean(), 5)})
                if 0 in cells and 2 in cells:
                    # high minus low, clustered on date
                    S = DS[DS["t_" + bf].isin([0, 2])]
                    if sign > 0:
                        e = (S.y - S.p0)
                    else:
                        e = (S.p0 - S.y)
                    f = (S["t_" + bf] == 2).astype(float).to_numpy()
                    e = e.to_numpy()
                    m1, m0 = e[f == 1].mean(), e[f == 0].mean()
                    fb = f.mean()
                    resid = e - np.where(f == 1, m1, m0)
                    sxx = ((f - fb) ** 2).sum()
                    s = pd.Series((f - fb) * resid).groupby(S.sd.to_numpy()).sum()
                    G = len(s)
                    se = math.sqrt(G / (G - 1.0) * float((s ** 2).sum())) / sxx if G > 1 else np.nan
                    bk.append({"leg_set": nm, "feature": bf, "season": se_lab, "tercile": "high-low", "n": len(S), "dates": G, "feat_mean": np.nan,
                               "expected": np.nan, "hit": np.nan, "hit_minus_exp": round(m1 - m0, 4), "se": round(se, 4),
                               "z": round((m1 - m0) / se, 2) if se and se > 0 else np.nan, "brier": np.nan})
    BK = pd.DataFrame(bk)
    BK.to_csv(OUT + "eval_box_buckets.csv", index=False)
    print(BK[BK.season == "both"].to_string(index=False))
    hl = BK[BK.tercile == "high-low"]
    print("high-low tests", len(hl), "abs z >= 2:", int((hl.z.abs() >= 2).sum()), "abs z>=3:", int((hl.z.abs() >= 3).sum()))
    print(hl.pivot_table(index=["leg_set", "feature"], columns="season", values="z").to_string())

    # ---- feeder-out interaction on floors
    fo = []
    D = O[(O.rg == "dn") & (O.p0 >= 0.90) & (O.feeder_out.notna())]
    for lab, S in (("feeder played", D[D.feeder_out == 0]), ("feeder out", D[D.feeder_out == 1]),
                   ("feeder out & low uas tercile", D[(D.feeder_out == 1) & (D.t_uas == 0)]),
                   ("feeder out & high uas tercile", D[(D.feeder_out == 1) & (D.t_uas == 2)]),
                   ("feeder out & feed_sh>=0.35", D[(D.feeder_out == 1) & (D.feed_sh >= 0.35)]),
                   ("feeder played & feed_sh>=0.35", D[(D.feeder_out == 0) & (D.feed_sh >= 0.35)])):
        m, se, N, G = cl_mean(S.y - S.p0, S.sd)
        fo.append({"cell": lab, "n": N, "dates": G, "expected": round(S.p0.mean(), 4), "hit": round(S.y.mean(), 4), "gap": round(m, 4),
                   "se": round(se, 4), "z": round(m / se, 2) if se else np.nan, "pts_minus_mu": round((S.pts - S.mu).mean(), 2),
                   "min_minus_pmin": round((S["min"] - S.pmin).mean(), 2)})
    FO = pd.DataFrame(fo)
    FO.to_csv(OUT + "eval_box_feeder.csv", index=False)
    print(FO.to_string(index=False))


if __name__ == "__main__":
    main()
