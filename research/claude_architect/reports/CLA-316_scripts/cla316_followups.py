#!/usr/bin/env python3
"""CLA-316 stage 3: follow-up checks on the two leads, RB receiving floors, examples, sample shadow rows."""
import json
import math
import sys
import numpy as np
import pandas as pd

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-316_scripts/"
sys.path.insert(0, OUT)
import cla316_rules as RU  # noqa: E402
from cla316_leg_tests import jl, st, tb  # noqa: E402


def fit(df, cols):
    """Offset-logit with several covariates (standardised); week-clustered sandwich. Returns {col: (b, se, t)}."""
    x = df[cols + ["p", "y", "wk"]].dropna()
    Z = np.column_stack([np.ones(len(x))] + [((x[c] - x[c].mean()) / x[c].std()).values for c in cols])
    p = x["p"].clip(1e-4, 1 - 1e-4)
    off = np.log(p / (1 - p)).values
    y = x["y"].values
    b = np.zeros(Z.shape[1])
    for _ in range(40):
        q = 1 / (1 + np.exp(-(off + Z @ b)))
        H = (Z * (q * (1 - q))[:, None]).T @ Z
        stp = np.linalg.solve(H, Z.T @ (y - q))
        b += stp
        if np.abs(stp).max() < 1e-9:
            break
    q = 1 / (1 + np.exp(-(off + Z @ b)))
    S = pd.DataFrame(Z * (y - q)[:, None]).groupby(x["wk"].values).sum().values
    C = len(S)
    Hi = np.linalg.inv(H)
    V = Hi @ (S.T @ S) @ Hi * (C / (C - 1))
    return {"n": int(len(x)), "wks": int(C),
            **{c: [round(float(b[i + 1]), 4), round(float(math.sqrt(V[i + 1, i + 1])), 4),
                   round(float(b[i + 1] / math.sqrt(V[i + 1, i + 1])), 2)] for i, c in enumerate(cols)}}


def main():
    F = pd.read_csv(OUT + "tg_features.csv")
    for c in ("r5", "prs"):
        F[c + "_bk"] = F[c + "_rank"].map(tb)
    FX = F[["g", "tm", "d", "s", "w", "t", "r5", "r5_rank", "r5_bk", "prs", "prs_rank", "prs_bk", "ftn_bz", "n_hist", "cov",
            "eqb_name", "qb_change", "resp", "mu"]]
    L = pd.read_csv(OUT + "legs_scored.csv", low_memory=False)
    res = {}

    # ---- 1. fl105 panel: RB receiving floors (checkdown idea) and RB rushing floors (independent baseline) ----
    rows = []
    for r in jl(R + "CLA-105_scripts/fl105.jsonl"):
        if 2023 <= r["s"] <= 2025 and r.get("p0") is not None and r["pos"] == "RB" and r["m"] in ("rec", "recy", "ry"):
            rows.append({"g": r["g"], "tm": r["tm"], "pid": r["pid"], "m": r["m"], "k": r["k"], "p": r["p0"], "y": r["y"],
                         "wk": r["s"] * 100 + r["w"], "s": r["s"], "fav": r.get("fav")})
    A = pd.DataFrame(rows)
    out1 = {}
    for T in (0.90, 0.85):
        a = A[A.p >= T].sort_values("k").groupby(["g", "tm", "pid", "m"], as_index=False).tail(1)   # tightest rung at T
        a = a.merge(FX[["g", "tm", "r5", "r5_rank", "r5_bk", "prs_bk"]], on=["g", "tm"], how="left")
        for fam, df in (("RB_recv_fl105", a[a.m.isin(["rec", "recy"])]), ("RB_ry_fl105", a[a.m == "ry"])):
            d = df.dropna(subset=["r5_bk"])
            out1[f"{fam}@{T}"] = {"all": st(d), "by_r5": {k: st(g) for k, g in d.groupby("r5_bk")},
                                  "top10": st(d[d.r5_rank >= 0.9]), "bot10": st(d[d.r5_rank <= 0.1]),
                                  "ge33": st(d[d.r5 >= 0.33]), "le21": st(d[d.r5 <= 0.21]),
                                  "slope_r5": fit(d, ["r5"]),
                                  "by_season_hi_minus_lo": {int(s): round(st(g[g.r5_bk == "hi"]).get("gap_pp", float("nan"))
                                                                          - st(g[g.r5_bk == "lo"]).get("gap_pp", float("nan")), 2)
                                                            for s, g in d.groupby("s")}}
    res["fl105_panels"] = out1

    # ---- 2. RB rushing-floor lead on the CLA-081 panel: by season, with controls, mid-band rungs, volume ----
    P = []
    for r in jl(R + "CLA-081_scripts/preds.jsonl"):
        if r.get("kind") == "p" and r.get("stub") == 0 and r["mk"] == "ry" and 2023 <= r["s"] <= 2025:
            f = r.get("f") or {}
            for i in range(7):
                P.append({"g": r["g"], "tm": r["tm"], "pid": r["pid"], "s": r["s"], "wk": r["s"] * 100 + r["w"], "k": r["ks"][i],
                          "p": r["p2"][i], "y": r["y"][i], "x": r["x"], "mu": r["mu"][2] if r.get("mu") else None,
                          "fav": f.get("fav"), "tot": f.get("tot"), "dopp": f.get("dopp"), "vol4": f.get("vol4")})
    P = pd.DataFrame(P).merge(FX[["g", "tm", "r5", "r5_rank", "r5_bk"]], on=["g", "tm"], how="left").dropna(subset=["r5"])
    lead = {}
    fl = P[P.p >= 0.90].sort_values("k").groupby(["g", "tm", "pid"], as_index=False).tail(1)
    lead["floor90_slope"] = fit(fl, ["r5"])
    lead["floor90_slope_controls_fav_tot"] = fit(fl, ["r5", "fav", "tot"])
    lead["floor90_slope_controls_fav_tot_dopp"] = fit(fl.dropna(subset=["dopp"]), ["r5", "fav", "tot", "dopp"]) if fl["dopp"].notna().sum() > 200 else None
    lead["floor90_by_season"] = {int(s): fit(g, ["r5"]) for s, g in fl.groupby("s") if len(g) > 100}
    for name, lo_, hi_ in (("rungs_p50_85", 0.50, 0.85), ("rungs_p15_50", 0.15, 0.50), ("rungs_p85_100", 0.85, 1.01)):
        b = P[(P.p >= lo_) & (P.p < hi_)]
        lead[name] = {"slope": fit(b, ["r5"]), "by_r5": {k: st(g) for k, g in b.groupby("r5_bk")}}
    one = P.drop_duplicates(["g", "tm", "pid"]).dropna(subset=["mu"])
    one = one[one.mu > 20].assign(ratio=lambda d: d.x / d.mu)
    lead["yards_over_model_mean_by_r5"] = {k: {"n": int(len(g)), "mean_ratio": round(float(g.ratio.mean()), 3),
                                               "median_ratio": round(float(g.ratio.median()), 3),
                                               "lt_half": round(float((g.ratio < 0.5).mean()), 4)} for k, g in one.groupby("r5_bk")}
    hi10, lo10 = one[one.r5_rank >= 0.9], one[one.r5_rank <= 0.1]
    lead["yards_ratio_top10_vs_bot10"] = {"top10": [int(len(hi10)), round(float(hi10.ratio.mean()), 3), round(float((hi10.ratio < 0.5).mean()), 4)],
                                          "bot10": [int(len(lo10)), round(float(lo10.ratio.mean()), 3), round(float((lo10.ratio < 0.5).mean()), 4)]}
    res["rb_rush_lead"] = lead

    # ---- 3. exact shadow flags replayed on the scored panel ----
    rep = {}
    s1 = L[(L.fam == "RB_ry") & L.r5.notna()]
    for T in (0.90, 0.85):
        d = s1[s1["T"] == T]
        m = (d.r5_rank >= 0.9) | (d.r5 >= 0.33)
        m2 = d.r5 <= 0.21
        rep[f"S1@{T}"] = {"flagged": st(d[m]), "rest": st(d[~m]), "by_season_flagged": {int(s): st(g) for s, g in d[m].groupby("s")}}
        rep[f"S1B@{T}"] = {"flagged": st(d[m2]), "rest": st(d[~m2]), "by_season_flagged": {int(s): st(g) for s, g in d[m2].groupby("s")}}
    s2 = L[L.fam.isin(["QB_py", "WRTE_recv"]) & (L["T"] == 0.90) & L.prs_rank.notna()]
    m = s2.prs_rank >= 2 / 3
    rep["S2@0.9"] = {"flagged": st(s2[m]), "rest": st(s2[~m]), "by_season_flagged": {int(s): st(g) for s, g in s2[m].groupby("s")},
                     "by_season_rest": {int(s): st(g) for s, g in s2[~m].groupby("s")}}
    res["shadow_flag_replay"] = rep

    # ---- 4. worked-example rows: one top-tenth and one bottom-tenth blitz defence late in 2025 ----
    ex = {}
    cand = L[(L.s == 2025) & (L.w >= 12) & (L["T"] == 0.90) & L.fam.isin(["QB_py", "WRTE_recv", "RB_ry"])]
    for name, sel in (("hi", cand[cand.r5_rank >= 0.9]), ("lo", cand[cand.r5_rank <= 0.1])):
        c = sel.groupby(["g", "tm"]).agg(n=("fam", "size"), fams=("fam", "nunique")).sort_values(["fams", "n"], ascending=False)
        if len(c):
            g, tm = c.index[0]
            rows_ = sel[(sel.g == g) & (sel.tm == tm)][["fam", "pid", "mk", "k", "p", "y", "x"]].round(4).to_dict("records")
            ex[name] = {"g": g, "tm": tm, "ctx": FX[(FX.g == g) & (FX.tm == tm)].round(4).to_dict("records")[0], "legs": rows_}
    res["examples"] = ex

    # ---- 5. sample shadow rows: every scored 90%+ leg of the last two regular-season weeks of 2025 ----
    fam_map = {"QB_py": "QB_PASS_FLOOR", "WRTE_recv": "RECV_FLOOR", "RB_ry": "RB_RUSH_FLOOR"}
    ctx_by = {(r["g"], r["tm"]): r for r in F.to_dict("records")}
    n_rows, counts = 0, {}
    with open(OUT + "shadow_cla316_sample_2025w17_18.jsonl", "w") as fh:
        for r in L[(L.s == 2025) & (L.w >= 17) & (L.w <= 18) & (L["T"] == 0.90) & L.fam.isin(list(fam_map))].to_dict("records"):
            leg = {"sport": "NFL", "family": fam_map[r["fam"]], "player": r["pid"], "team": r["tm"], "game": r["g"], "p": r["p"],
                   "ticker": f'RESEARCH-PROT-{r["mk"].upper()}-{r["k"]}', "side": "yes"}
            ctx = RU.blitz_context(ctx_by.get((r["g"], r["tm"])))
            fnd = RU.evaluate_leg(leg, ctx)
            row = RU.shadow_row(leg, ctx, fnd, "2026-12-27T23:20:00Z")
            row["research_only_outcome"] = int(r["y"])
            fh.write(json.dumps(row) + "\n")
            n_rows += 1
            for fl_ in row["shadow_flags"] + [row["charting_status"]]:
                counts[fl_] = counts.get(fl_, 0) + 1
    res["sample_shadow"] = {"rows": n_rows, "counts": counts}

    json.dump(res, open(OUT + "followups.json", "w"), indent=1, default=str)
    print(json.dumps(res, indent=0, default=str))


if __name__ == "__main__":
    main()
