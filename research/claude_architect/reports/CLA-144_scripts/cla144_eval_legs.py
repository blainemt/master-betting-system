#!/usr/bin/env python3
"""CLA-144 evaluation on real legs and auxiliary checks.

A. Tracked Kalshi NBA prop legs (CLA-053 nba_panel.jsonl) joined to strictly-earlier
   self-creation features: hit minus ask by fixed feature bands, date-clustered;
   walk-forward second stage logit(mid) + feature.
B. Placed *PROT YES legs (CLA-102 prot_yes_joined.jsonl).
C. NBA tail-total / spread legs (CLA-085 nba_wf_legs.jsonl) against game-level self-creation.
D. Dabble graded NBA legs (CLA-088 legs_u.jsonl).
E. Twin validity against the Basketball Index snapshot (CLA-093 feed_players.jsonl).
F. Persistence (split-half, season to season).
G. Snapshot-leak demonstration on box floors.

Read-only on everything outside this folder.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"

import json
import math
import re
from collections import defaultdict

import numpy as np
import pandas as pd

RP = "/workspace/master-betting/research/claude_architect/reports/"
OUT = RP + "CLA-144_scripts/"
FEATS = ["uas", "sca_sh", "scp_sh", "sc_efg", "od_sh", "pu3_sh", "feed_sh", "d_sc_efg", "d_sca_sh"]
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 600)
pd.set_option("display.max_columns", 40)


def jl(path):
    with open(path) as f:
        return [json.loads(x) for x in f if x.strip()]


def nk(s):
    return re.sub(r"[^a-z]", "", (s or "").lower())


def cl_mean(v, sd):
    v = np.asarray(v, dtype=float)
    N = len(v)
    if N == 0:
        return (np.nan, np.nan, 0, 0)
    m = v.mean()
    s = pd.Series(v - m).groupby(np.asarray(sd)).sum()
    G = len(s)
    if G < 2:
        return (m, np.nan, N, G)
    return (m, math.sqrt(G / (G - 1.0) * float((s ** 2).sum())) / N, N, G)


def cl_diff(e, f, sd):
    """Difference in means of e between f==1 and f==0, date-clustered."""
    e = np.asarray(e, dtype=float)
    f = np.asarray(f, dtype=float)
    if f.sum() < 5 or (1 - f).sum() < 5:
        return (np.nan, np.nan)
    m1, m0 = e[f == 1].mean(), e[f == 0].mean()
    fb = f.mean()
    resid = e - np.where(f == 1, m1, m0)
    sxx = ((f - fb) ** 2).sum()
    s = pd.Series((f - fb) * resid).groupby(np.asarray(sd)).sum()
    G = len(s)
    if G < 2:
        return (m1 - m0, np.nan)
    return (m1 - m0, math.sqrt(G / (G - 1.0) * float((s ** 2).sum())) / sxx)


def ols_cl(y, X, sd):
    """OLS with date-clustered sandwich. X includes the intercept column."""
    XtX = X.T @ X
    beta = np.linalg.solve(XtX, X.T @ y)
    r = y - X @ beta
    inv = np.linalg.inv(XtX)
    df = pd.DataFrame(X * r[:, None])
    S = df.groupby(np.asarray(sd)).sum().to_numpy()
    G = S.shape[0]
    V = inv @ (S.T @ S) @ inv * (G / (G - 1.0))
    return beta, np.sqrt(np.diag(V))


def logit_fit(X, y, lam=0.5, iters=30):
    n, k = X.shape
    A = np.hstack([np.ones((n, 1)), X])
    w = np.zeros(k + 1)
    yb = min(max(y.mean(), 1e-4), 1 - 1e-4)
    w[0] = math.log(yb / (1 - yb))
    P = np.eye(k + 1) * lam
    P[0, 0] = 0.0
    for _ in range(iters):
        z = np.clip(A @ w, -30, 30)
        p = 1 / (1 + np.exp(-z))
        g = A.T @ (y - p) - P @ w
        H = (A * (p * (1 - p))[:, None]).T @ A + P
        st = np.linalg.solve(H, g)
        w += st
        if np.abs(st).max() < 1e-7:
            break
    return w


def lgt(p):
    p = np.clip(p, 0.005, 0.995)
    return np.log(p / (1 - p))


def load_feat():
    rows = []
    for r in jl(OUT + "feat144.jsonl"):
        ft = r["f"]
        wp = ft.get("wp") or []
        d = {"g": r["g"], "sd": r["sd"], "se": r["se"], "id": r["id"], "nk": nk(r.get("nm")), "nm": r.get("nm"), "ta": r["ta"],
             "n": ft["n"], "pts": r["pts"], "reb": r["reb"], "ast": r["ast"], "m3": r["m3"], "min": r["min"],
             "mu": float(np.mean(wp)) if wp else np.nan, "pmin": float(np.mean(ft["wm"][-10:])) if ft.get("wm") else np.nan,
             "uas": ft["uas"], "sca_sh": ft["sca_sh"], "scp_sh": ft["scp_sh"], "sc_efg": ft["sc_efg"], "od_sh": ft["od_sh"],
             "pu3_sh": ft["pu3_sh"], "feed_sh": ft.get("feed_sh", np.nan), "feeder_out": r.get("feeder_out"),
             "d_sc_efg": r["O"]["d_sc_efg"], "d_sca_sh": r["O"]["d_sca_sh"], "d_ppg": r["O"]["d_ppg"],
             "raw_sc_efg": ft.get("raw_sc_efg"), "v_sca": ft["v_sca"], "v_npa": ft["v_npa"]}
        rows.append(d)
    return pd.DataFrame(rows)


def cuts_from(F):
    """Fixed band cut points: terciles of rotation players (n>=8, pmin>=15) before 2026-12-01."""
    B = F[(F.n >= 8) & (F.pmin >= 15) & (F.sd < "2026-12-01")]
    return {f: [float(x) for x in B[f].quantile([1 / 3, 2 / 3]).to_numpy()] for f in FEATS}


def band(v, q):
    return np.where(pd.isna(v), -1, np.where(v <= q[0], 0, np.where(v <= q[1], 1, 2)))


def section_a(F, cuts):
    print("\n===== A. tracked Kalshi NBA prop legs =====")
    P = pd.DataFrame(jl(RP + "CLA-053_scripts/nba_panel.jsonl"))
    P["sd"] = P["tip"].str[:10]
    P["nk"] = P["player"].map(nk)
    n0 = len(P)
    P = P.drop_duplicates(subset=["ticker", "side"])
    P["w"] = P["ask"] - P["bid"]
    print("panel rows", n0, "unique ticker-side", len(P), "dates", P.sd.nunique())
    F26 = F[F.se == "2627"]
    J = P.merge(F26[["g", "nk", "n", "mu", "pmin", "feeder_out"] + FEATS], left_on=["gid", "nk"], right_on=["g", "nk"], how="left")
    J["matched"] = J["uas"].notna()
    print("matched to features", int(J.matched.sum()), "of", len(J), "; n>=8:", int((J.n >= 8).sum()))
    print(J.groupby("sd")["matched"].agg(["size", "sum"]).T.to_string())
    J = J[J.matched & (J.n >= 8)].copy()
    J["mid"] = (J.ask + J.bid) / 2
    Jw = J[(J.w < 0.05) & (J.bid > 0)].copy()
    print("after n>=8:", len(J), "; quote width < 5c and bid > 0:", len(Jw))
    for f in FEATS:
        Jw["t_" + f] = band(Jw[f], cuts[f])
    Jw.to_csv(OUT + "legs144.csv", index=False)
    out = []
    fams = [("player_points", "yes"), ("player_points", "no"), ("player_threes", "yes"), ("player_threes", "no"),
            ("player_assists", "yes"), ("player_assists", "no"), ("player_rebounds", "yes"), ("player_rebounds", "no")]
    bands = [("ask>=0.90", lambda d: d.ask >= 0.90), ("0.80<=ask<0.90", lambda d: (d.ask >= 0.80) & (d.ask < 0.90)),
             ("0.50<=ask<0.80", lambda d: (d.ask >= 0.50) & (d.ask < 0.80)), ("all", lambda d: d.ask > 0)]
    base = []
    for (mk, side) in fams:
        D = Jw[(Jw.market == mk) & (Jw.side == side)]
        for bn, bf in bands:
            S = D[bf(D)]
            if len(S) < 20:
                continue
            m, se, N, G = cl_mean(S.hit - S.ask, S.sd)
            m2, se2, _, _ = cl_mean(S.hit - S.mid, S.sd)
            base.append({"market": mk, "side": side, "band": bn, "n": N, "dates": G, "ask": round(S.ask.mean(), 4), "hit": round(S.hit.mean(), 4),
                         "hit_minus_ask": round(m, 4), "se": round(se, 4), "hit_minus_mid": round(m2, 4), "se_mid": round(se2, 4),
                         "brier_ask": round(((S.ask - S.hit) ** 2).mean(), 5), "brier_mid": round(((S.mid - S.hit) ** 2).mean(), 5),
                         "brier_cal_p": round(((S.cp - S.hit) ** 2).mean(), 5)})
            for f in FEATS:
                for t in (0, 1, 2):
                    T = S[S["t_" + f] == t]
                    if len(T) == 0:
                        continue
                    m, se, N, G = cl_mean(T.hit - T.ask, T.sd)
                    mm, sem, _, _ = cl_mean(T.hit - T.mid, T.sd)
                    out.append({"market": mk, "side": side, "band": bn, "feature": f, "tercile": ["low", "mid", "high"][t], "n": N, "dates": G,
                                "ask": round(T.ask.mean(), 4), "hit": round(T.hit.mean(), 4), "hit_minus_ask": round(m, 4), "se": round(se, 4),
                                "z": round(m / se, 2) if se and se > 0 else np.nan, "hit_minus_mid": round(mm, 4),
                                "brier_ask": round(((T.ask - T.hit) ** 2).mean(), 5)})
                T = S[S["t_" + f].isin([0, 2])]
                d, se = cl_diff(T.hit - T.mid, (T["t_" + f] == 2).astype(float), T.sd)
                # continuous control: (hit - mid) ~ 1 + z(feature) + mid + thr/mu
                C = S[S[f].notna() & S.mu.notna()]
                b_, s_ = (np.nan, np.nan)
                if len(C) >= 60 and C.sd.nunique() >= 5:
                    zf = (C[f] - C[f].mean()) / (C[f].std() + 1e-9)
                    X = np.column_stack([np.ones(len(C)), zf, C.mid - C.mid.mean(), (C.thr / C.mu.clip(lower=2)) - (C.thr / C.mu.clip(lower=2)).mean()])
                    try:
                        be, sv = ols_cl((C.hit - C.mid).to_numpy(dtype=float), X, C.sd)
                        b_, s_ = be[1], sv[1]
                    except Exception:
                        pass
                out.append({"market": mk, "side": side, "band": bn, "feature": f, "tercile": "high-low (vs mid)", "n": len(T), "dates": T.sd.nunique(),
                            "ask": np.nan, "hit": np.nan, "hit_minus_ask": round(d, 4) if d == d else np.nan, "se": round(se, 4) if se == se else np.nan,
                            "z": round(d / se, 2) if se == se and se > 0 else np.nan, "hit_minus_mid": round(b_, 4) if b_ == b_ else np.nan,
                            "brier_ask": round(b_ / s_, 2) if s_ == s_ and s_ > 0 else np.nan})
    B = pd.DataFrame(base)
    B.to_csv(OUT + "eval_legs_base.csv", index=False)
    print(B.to_string(index=False))
    R = pd.DataFrame(out)
    R.to_csv(OUT + "eval_legs_buckets.csv", index=False)
    print("\npoints legs, ask>=0.90 and 0.80-0.90 (terciles)")
    print(R[(R.market == "player_points") & (R.band.isin(["ask>=0.90", "0.80<=ask<0.90"]))].to_string(index=False))
    H = R[R.tercile == "high-low (vs mid)"].rename(columns={"hit_minus_ask": "high_minus_low", "hit_minus_mid": "slope_per_sd", "brier_ask": "slope_z"})
    H = H.drop(columns=["ask", "hit", "tercile"])
    H.to_csv(OUT + "eval_legs_highlow.csv", index=False)
    print("\nhigh-minus-low and controlled slope, all families")
    print(H.to_string(index=False))
    print("tests", len(H), "abs z>=2 (tercile):", int((H.z.abs() >= 2).sum()), "abs slope z>=2:", int((H.slope_z.abs() >= 2).sum()),
          "both:", int(((H.z.abs() >= 2) & (H.slope_z.abs() >= 2)).sum()))

    # walk-forward second stage on mid
    wf = []
    dates = sorted(Jw.sd.unique())
    for (mk, side) in fams:
        D = Jw[(Jw.market == mk) & (Jw.side == side)].copy()
        for f in ["sca_sh", "uas", "sc_efg", "od_sh", "pu3_sh", "d_sc_efg", "feed_sh"]:
            preds = []
            for i, d in enumerate(dates):
                if i < 5:
                    continue
                tr = D[D.sd < d]
                te = D[D.sd == d]
                if len(tr) < 150 or len(te) == 0:
                    continue
                mfe = tr[f].mean()
                sfe = tr[f].std() + 1e-9
                x0 = lgt(tr.mid.to_numpy())[:, None]
                x1 = np.column_stack([lgt(tr.mid.to_numpy()), ((tr[f].fillna(mfe) - mfe) / sfe).to_numpy()])
                y = tr.hit.to_numpy(dtype=float)
                w0 = logit_fit(x0, y)
                w1 = logit_fit(x1, y)
                t0 = lgt(te.mid.to_numpy())
                tf = ((te[f].fillna(mfe) - mfe) / sfe).to_numpy()
                p0 = 1 / (1 + np.exp(-(w0[0] + w0[1] * t0)))
                p1 = 1 / (1 + np.exp(-(w1[0] + w1[1] * t0 + w1[2] * tf)))
                for a, b, c, h, m_, s_ in zip(p0, p1, te.ask, te.hit, te.mid, te.sd):
                    preds.append((s_, a, b, c, m_, h))
            if not preds:
                continue
            Q = pd.DataFrame(preds, columns=["sd", "p0", "p1", "ask", "mid", "hit"])
            for bn, bf in (("all", lambda q: q.ask > 0), ("ask>=0.90", lambda q: q.ask >= 0.90)):
                S = Q[bf(Q)]
                if len(S) < 30:
                    continue
                d1, s1, N, G = cl_mean((S.p1 - S.hit) ** 2 - (S.p0 - S.hit) ** 2, S.sd)
                d0, s0, _, _ = cl_mean((S.p0 - S.hit) ** 2 - (S.mid - S.hit) ** 2, S.sd)
                wf.append({"market": mk, "side": side, "feature": f, "band": bn, "n": N, "dates": G, "brier_mid": round(((S.mid - S.hit) ** 2).mean(), 5),
                           "brier_recal": round(((S.p0 - S.hit) ** 2).mean(), 5), "brier_recal+feat": round(((S.p1 - S.hit) ** 2).mean(), 5),
                           "d_recal_vs_mid": round(d0, 6), "z0": round(d0 / s0, 2) if s0 else np.nan,
                           "d_feat_vs_recal": round(d1, 6), "se": round(s1, 6), "z": round(d1 / s1, 2) if s1 else np.nan})
    W = pd.DataFrame(wf)
    W.to_csv(OUT + "eval_legs_wf.csv", index=False)
    print("\nwalk-forward second stage (fit on earlier dates): logit(mid) vs logit(mid)+feature")
    print(W.to_string(index=False))
    print("wf tests", len(W), "improve z<=-2:", int((W.z <= -2).sum()), "worsen z>=2:", int((W.z >= 2).sum()))
    return Jw


def section_b(F, cuts):
    print("\n===== B. placed *PROT YES legs =====")
    L = pd.DataFrame(jl(RP + "CLA-102_scripts/prot_yes_joined.jsonl"))
    F26 = F[(F.se == "2627")].copy()

    def pk(nm):
        if not nm:
            return ""
        parts = re.sub(r"[^A-Za-z ]", "", nm).upper().split()
        if len(parts) < 2:
            return ""
        return parts[0][0] + "".join(parts[1:])

    F26["pk"] = F26["nm"].map(pk)
    L["hit"] = (L["res"] == "hit").astype(int)
    J = L.merge(F26[["sd", "pk", "n", "mu"] + FEATS], on=["sd", "pk"], how="left")
    print("prot legs", len(L), "matched", int(J.uas.notna().sum()), "results", L.res.value_counts().to_dict())
    J = J[J.uas.notna() & J.res.isin(["hit", "miss"])]
    out = []
    for st in ("pts", "reb", "ast", "all"):
        D = J if st == "all" else J[J.st == st]
        if len(D) == 0:
            continue
        m, se, N, G = cl_mean(D.hit - D.ask, D.sd)
        out.append({"stat": st, "feature": "-", "tercile": "all", "n": N, "dates": G, "ask": round(D.ask.mean(), 4), "hit": round(D.hit.mean(), 4),
                    "hit_minus_ask": round(m, 4), "se": round(se, 4)})
        for f in ("sca_sh", "uas", "od_sh", "sc_efg"):
            b = band(D[f], cuts[f])
            for t in (0, 1, 2):
                T = D[b == t]
                if len(T) == 0:
                    continue
                m, se, N, G = cl_mean(T.hit - T.ask, T.sd)
                out.append({"stat": st, "feature": f, "tercile": ["low", "mid", "high"][t], "n": N, "dates": G, "ask": round(T.ask.mean(), 4),
                            "hit": round(T.hit.mean(), 4), "hit_minus_ask": round(m, 4), "se": round(se, 4)})
    R = pd.DataFrame(out)
    R.to_csv(OUT + "eval_prot.csv", index=False)
    print(R.to_string(index=False))


def section_c():
    print("\n===== C. NBA tail-total and spread legs =====")
    T = pd.DataFrame(jl(OUT + "tg144.jsonl"))
    T = T[T.se == "2627"]
    rows = []
    for g, D in T.groupby("g"):
        if len(D) != 2:
            continue
        a, b = D.iloc[0], D.iloc[1]
        if a["T"]["n"] < 5 or b["T"]["n"] < 5:
            continue
        rows.append({"id": g, "sd": a["sd"], "g_sca": (a["T"]["t_sca_sh"] + b["T"]["t_sca_sh"]) / 2, "g_uas": (a["T"]["t_uas"] + b["T"]["t_uas"]) / 2,
                     "g_scefg": (a["T"]["t_sc_efg"] + b["T"]["t_sc_efg"]) / 2,
                     "g_dsc": (a["T"]["d_sc_efg"] + b["T"]["d_sc_efg"]) / 2,
                     "g_gap": abs(a["T"]["t_sca_sh"] - b["T"]["t_sca_sh"]),
                     "g_mis": (a["T"]["t_sca_sh"] * b["T"]["d_sc_efg"] + b["T"]["t_sca_sh"] * a["T"]["d_sc_efg"]) / 2})
    Gm = pd.DataFrame(rows)
    L = pd.DataFrame(jl(RP + "CLA-085_scripts/nba_wf_legs.jsonl"))
    J = L.merge(Gm, on="id", how="inner")
    print("tail legs", len(L), "joined", len(J), "games", J.id.nunique(), "dates", J.sd.nunique())
    out = []
    gf = ["g_sca", "g_uas", "g_scefg", "g_dsc", "g_gap", "g_mis"]
    for fam in ("no_over", "yes_over", "no_fav", "no_dog", "totals", "all"):
        D = J if fam == "all" else (J[J.fam.isin(["no_over", "yes_over"])] if fam == "totals" else J[J.fam == fam])
        for bn, bf in (("all", lambda d: d.p1 > 0), ("p1>=0.90", lambda d: d.p1 >= 0.90)):
            S = D[bf(D)]
            if len(S) < 40:
                continue
            m, se, N, G = cl_mean(S.y - S.p1, S.id)
            for f in gf:
                # walk-forward-safe split: median of the feature over games in earlier folds is unavailable for fold 1 -> use slate-order median
                q = Gm[f].median()
                d, sd_ = cl_diff(S.y - S.p1, (S[f] > q).astype(float), S.id)
                zf = (S[f] - S[f].mean()) / (S[f].std() + 1e-9)
                X = np.column_stack([np.ones(len(S)), zf, S.p1 - S.p1.mean()])
                be, sv = ols_cl((S.y - S.p1).to_numpy(dtype=float), X, S.id)
                out.append({"fam": fam, "band": bn, "feature": f, "n": N, "games": S.id.nunique(), "p1": round(S.p1.mean(), 4), "hit": round(S.y.mean(), 4),
                            "gap": round(m, 4), "gap_se": round(se, 4), "above_minus_below_median": round(d, 4), "se": round(sd_, 4),
                            "z": round(d / sd_, 2) if sd_ == sd_ and sd_ > 0 else np.nan, "slope_per_sd": round(be[1], 4), "slope_z": round(be[1] / sv[1], 2)})
    R = pd.DataFrame(out)
    R.to_csv(OUT + "eval_tail.csv", index=False)
    print(R.to_string(index=False))
    print("tail tests", len(R), "abs z>=2:", int((R.z.abs() >= 2).sum()), "abs slope z>=2:", int((R.slope_z.abs() >= 2).sum()))
    # realised game total residual vs feature (needs closing total from CLA-085 nba_feat)
    NF = pd.DataFrame(jl(RP + "CLA-085_scripts/nba_feat.jsonl"))[["id", "tres", "mres", "ou", "sp"]]
    K = Gm.merge(NF, on="id", how="inner")
    K = K[K.tres.notna()]
    res = []
    for f in gf:
        zf = (K[f] - K[f].mean()) / (K[f].std() + 1e-9)
        for tgt, yv in (("total residual", K.tres), ("abs total residual", K.tres.abs()), ("abs margin residual", K.mres.abs())):
            X = np.column_stack([np.ones(len(K)), zf])
            be, sv = ols_cl(yv.to_numpy(dtype=float), X, K.sd)
            res.append({"feature": f, "target": tgt, "games": len(K), "slope_per_sd": round(be[1], 3), "se": round(sv[1], 3), "z": round(be[1] / sv[1], 2)})
    RR = pd.DataFrame(res)
    RR.to_csv(OUT + "eval_tail_resid.csv", index=False)
    print(RR.to_string(index=False))


def section_d(F, cuts):
    print("\n===== D. Dabble graded NBA legs =====")
    L = pd.DataFrame(jl(RP + "CLA-088_scripts/legs_u.jsonl"))
    L = L[(L.lg == "nba") & L.hit.notna()].copy()
    L["nk"] = L["player"].map(nk)
    L["ev"] = L["ev"].astype(str)
    F26 = F[F.se == "2627"]
    J = L.merge(F26[["g", "nk", "n", "mu"] + FEATS], left_on=["ev", "nk"], right_on=["g", "nk"], how="left")
    print("nba dabble legs", len(L), "matched", int(J.uas.notna().sum()), "with n>=8", int((J.n >= 8).sum()))
    J = J[J.uas.notna() & (J.n >= 8)]
    out = []
    groups = {"points less": (J.stat == "points") & (J.side == "less"), "points more": (J.stat == "points") & (J.side == "more"),
              "threes less": (J.stat == "threes") & (J.side == "less"), "threes more": (J.stat == "threes") & (J.side == "more"),
              "assists less": (J.stat == "assists") & (J.side == "less"), "pra less": (J.stat == "points_rebounds_assists") & (J.side == "less"),
              "all scoring-linked (points, pra, threes)": J.stat.isin(["points", "points_rebounds_assists", "threes", "points_assists", "points_rebounds"]),
              "all nba": J.stat.notna()}
    for gn, msk in groups.items():
        D = J[msk]
        if len(D) < 8:
            continue
        pf = D.pf.astype(float)
        out.append({"group": gn, "feature": "-", "band": "all", "n": len(D), "dates": D.date.nunique(), "p_model": round(pf.mean(), 4) if pf.notna().any() else np.nan,
                    "hit": round(D.hit.mean(), 4)})
        for f in ("sca_sh", "uas", "pu3_sh"):
            b = band(D[f], cuts[f])
            for t in (0, 1, 2):
                T = D[b == t]
                if len(T) == 0:
                    continue
                pft = T.pf.astype(float)
                out.append({"group": gn, "feature": f, "band": ["low", "mid", "high"][t], "n": len(T), "dates": T.date.nunique(),
                            "p_model": round(pft.mean(), 4) if pft.notna().any() else np.nan, "hit": round(T.hit.mean(), 4)})
    R = pd.DataFrame(out)
    R.to_csv(OUT + "eval_dabble.csv", index=False)
    print(R.to_string(index=False))


def section_e_f():
    print("\n===== E. twin validity against the Basketball Index snapshot =====")
    PG = pd.DataFrame(jl(OUT + "pg144.jsonl"))
    PG = PG.drop(columns=["feed"])
    PG["um"] = PG.um2 + PG.um3
    PG["npm"] = PG.um2 + PG.um3 + PG.am2 + PG.am3
    PG["scpts"] = 2 * PG.um2 + 3 * PG.um3
    PG["scnum"] = PG.um2 + 1.5 * PG.um3
    agg = PG.groupby(["se", "id"]).agg(gp=("g", "count"), mins=("min", "sum"), fga=("fga", "sum"), npa=("npa", "sum"), sca=("sca", "sum"), um=("um", "sum"),
                                       npm=("npm", "sum"), scnum=("scnum", "sum"), oda=("oda", "sum"), odp=("odp", "sum"), dra=("dra", "sum"),
                                       drm=("drm", "sum"), pts=("pts", "sum"), scpts=("scpts", "sum"), pu3a=("pu3a", "sum")).reset_index()
    agg["uas"] = agg.um / agg.npm.clip(lower=1)
    agg["sca_sh"] = agg.sca / agg.npa.clip(lower=1)
    agg["sca36"] = agg.sca / agg.mins.clip(lower=1) * 36
    agg["scpts36"] = agg.scpts / agg.mins.clip(lower=1) * 36
    agg["sc_efg"] = agg.scnum / agg.sca.clip(lower=1)
    agg["od_sh"] = agg.oda / agg.fga.clip(lower=1)
    agg["od36"] = agg.oda / agg.mins.clip(lower=1) * 36
    agg["dr36"] = agg.dra / agg.mins.clip(lower=1) * 36
    agg["od_efg"] = agg.odp / 2 / agg.oda.clip(lower=1)
    A26 = agg[agg.se == "2627"]
    BB = pd.DataFrame([r for r in jl(RP + "CLA-093_scripts/feed_players.jsonl") if r.get("src") == "bbi"])
    BB["id"] = BB["id"].astype(str)
    J = BB.merge(A26, on="id", how="inner")
    print("BBI rows", len(BB), "joined", len(J))
    out = []
    for mn_lab, D in (("vendor min>=300", J[J["min"] >= 300]), ("vendor min>=300 and est. self-created att>=80", J[(J["min"] >= 300) & (J.sca >= 80)])):
        for vend, lab in (("sc", "Overall Shot Creation"), ("rsc", "Rim Shot Creation"), ("scsme", "Self-Created Shot Making Efficiency"), ("grav", "On-Ball Gravity")):
            for tw in ("uas", "sca_sh", "sca36", "scpts36", "sc_efg", "od_sh", "od36", "dr36", "od_efg"):
                S = D[[vend, tw]].dropna()
                if len(S) < 30:
                    continue
                out.append({"sample": mn_lab, "vendor_field": lab, "twin": tw, "n": len(S), "pearson": round(S[vend].corr(S[tw]), 3),
                            "spearman": round(S[vend].corr(S[tw], method="spearman"), 3)})
    V = pd.DataFrame(out)
    V.to_csv(OUT + "eval_twin_validity.csv", index=False)
    print(V.pivot_table(index=["sample", "vendor_field"], columns="twin", values="spearman").to_string())
    print(V.pivot_table(index=["sample", "vendor_field"], columns="twin", values="n").iloc[:, :1].to_string())

    print("\n===== F. persistence =====")
    A25 = agg[agg.se == "2526"]
    M = A25.merge(A26, on="id", suffixes=("_25", "_26"))
    M = M[(M.fga_25 >= 300) & (M.fga_26 >= 120)]
    per = []
    for tw in ("uas", "sca_sh", "sca36", "sc_efg", "od_sh", "od_efg"):
        per.append({"check": "season to season (2025-26 full -> 2026-27 to Dec 25)", "twin": tw, "players": len(M), "pearson": round(M[tw + "_25"].corr(M[tw + "_26"]), 3)})
    # split-half in 2025-26: odd vs even game index per player
    P25 = PG[PG.se == "2526"].sort_values(["id", "sd", "g"]).copy()
    P25["gi"] = P25.groupby("id").cumcount() % 2
    h = P25.groupby(["id", "gi"]).agg(fga=("fga", "sum"), npa=("npa", "sum"), sca=("sca", "sum"), um=("um", "sum"), npm=("npm", "sum"), scnum=("scnum", "sum"),
                                      oda=("oda", "sum"), odp=("odp", "sum"), mins=("min", "sum")).reset_index()
    h["uas"] = h.um / h.npm.clip(lower=1)
    h["sca_sh"] = h.sca / h.npa.clip(lower=1)
    h["sca36"] = h.sca / h.mins.clip(lower=1) * 36
    h["sc_efg"] = h.scnum / h.sca.clip(lower=1)
    h["od_sh"] = h.oda / h.fga.clip(lower=1)
    h["od_efg"] = h.odp / 2 / h.oda.clip(lower=1)
    a = h[h.gi == 0].set_index("id")
    b = h[h.gi == 1].set_index("id")
    ids = [i for i in a.index if i in b.index and a.loc[i, "fga"] >= 200 and b.loc[i, "fga"] >= 200]
    for tw in ("uas", "sca_sh", "sca36", "sc_efg", "od_sh", "od_efg"):
        per.append({"check": "split half 2025-26 (odd vs even games, 200+ FGA each)", "twin": tw, "players": len(ids),
                    "pearson": round(a.loc[ids, tw].corr(b.loc[ids, tw]), 3)})
    PR = pd.DataFrame(per)
    PR.to_csv(OUT + "eval_persistence.csv", index=False)
    print(PR.to_string(index=False))
    # league levels
    lv = PG.groupby("se").agg(games=("g", "nunique"), fga=("fga", "sum"), npa=("npa", "sum"), sca=("sca", "sum"), um=("um", "sum"), npm=("npm", "sum"),
                              scnum=("scnum", "sum"), oda=("oda", "sum"), pts=("pts", "sum"), scpts=("scpts", "sum"))
    lv["uas"] = lv.um / lv.npm
    lv["sca_sh"] = lv.sca / lv.npa
    lv["sc_efg"] = lv.scnum / lv.sca
    lv["od_sh"] = lv.oda / lv.fga
    lv["scp_sh"] = lv.scpts / lv.pts
    print(lv.round(4).to_string())
    return agg


def section_g(agg):
    print("\n===== G. snapshot-leak demonstration (box floors, p0>=0.90) =====")
    try:
        O = pd.read_csv(OUT + "eval_box_oof.csv", dtype={"id": str, "g": str, "se": str})
    except Exception as ex:
        print("eval_box_oof.csv not available", ex)
        return
    O["se"] = O["se"].astype(str)
    A = agg.copy()
    A["se"] = A["se"].astype(str)
    A = A[A.sca >= 60][["se", "id", "sc_efg", "sca_sh", "uas"]].rename(columns={"sc_efg": "snap_sc_efg", "sca_sh": "snap_sca_sh", "uas": "snap_uas"})
    J = O.merge(A, on=["se", "id"], how="inner")
    out = []
    for (nm, D, sign) in (("floor YES p0>=0.90", J[(J.rg == "dn") & (J.p0 >= 0.90)], 1), ("ceiling NO p0<=0.10", J[(J.rg == "up") & (J.p0 <= 0.10)], -1),
                          ("breakout YES 0.10<p0<=0.35", J[(J.rg == "up") & (J.p0 > 0.10) & (J.p0 <= 0.35)], 1)):
        e = (D.y - D.p0) * sign
        for asof, snap in (("sc_efg", "snap_sc_efg"), ("sca_sh", "snap_sca_sh"), ("uas", "snap_uas")):
            for lab, col in (("as-of (strictly earlier)", asof), ("full-season snapshot", snap)):
                q = D[col].quantile([1 / 3, 2 / 3]).to_numpy()
                T = D[(D[col] <= q[0]) | (D[col] > q[1])]
                d, se = cl_diff(e.loc[T.index], (T[col] > q[1]).astype(float), T.sd)
                out.append({"leg_set": nm, "feature": asof, "version": lab, "n": len(T), "high_minus_low": round(d, 4), "se": round(se, 4), "z": round(d / se, 2)})
    R = pd.DataFrame(out)
    R.to_csv(OUT + "eval_snapshot_leak.csv", index=False)
    print(R.to_string(index=False))


def main():
    F = load_feat()
    cuts = cuts_from(F)
    print("fixed band cut points (terciles, rotation players before 2026-12-01):")
    for k, v in cuts.items():
        print("  %-9s low <= %.4f < mid <= %.4f < high" % (k, v[0], v[1]))
    json.dump(cuts, open(OUT + "cuts144.json", "w"), indent=1)
    section_a(F, cuts)
    section_b(F, cuts)
    section_c()
    section_d(F, cuts)
    agg = section_e_f()
    section_g(agg)


if __name__ == "__main__":
    main()
