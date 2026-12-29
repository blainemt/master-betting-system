#!/usr/bin/env python3
"""CLA-203 follow-ups.

F1  MLB: as-of starter run-suppression (Bernoullis-on-the-Mound twin) on NO-over tail legs
F2  Six-sport tail tables: "profitable bin" filter, hindsight versus walk-forward
F3  Placed Kalshi legs: positive-record bins excluding *PROT YES floors, by half

Run WITHOUT -I (pyarrow lives in the user site): python3 followups.py
Read-only inputs: fbq529_work/*.parquet, CLA-086_scripts, CLA-183_scripts, CLA-103_scripts.
"""
import json
import math

import numpy as np
import pandas as pd

B = "/workspace/master-betting/research/freebuff_runs/fbq529_work/"
R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-203_scripts/"
res = {}


def clus(vals, keys):
    vals = np.asarray(vals, float)
    mu = vals.mean()
    s = pd.Series(vals - mu).groupby(np.asarray(keys)).sum()
    k = len(s)
    se = math.sqrt((s ** 2).sum()) / len(vals) * math.sqrt(k / max(k - 1, 1)) if k > 1 else float("nan")
    return float(mu), float(se), int(k)


def gaprow(d, p="p", key="ck"):
    if len(d) == 0:
        return {"n": 0}
    mu, se, k = clus(d["y"] - d[p], d[key])
    return {"n": int(len(d)), "hit_pct": round(100 * d["y"].mean(), 2), "claim_pct": round(100 * d[p].mean(), 2),
            "gap_pp": round(100 * mu, 2), "gap_se_pp": round(100 * se, 2), "clusters": k}


# ------------------------------------------------------------------ F1 MLB suppression
games = pd.concat([pd.read_parquet(B + "games_%d.parquet" % y) for y in (2023, 2024, 2025)])
games = games[(games["game_type"] == "R") & (games["status"] == "Final")]
box = pd.concat([pd.read_parquet(B + "box_starters_%d.parquet" % y) for y in (2023, 2024, 2025)])
box = box[box["gamesStarted"] == 1][["game_pk", "side", "pitcher_id", "outs", "runs"]]
box = box.merge(games[["game_pk", "season", "official_date"]], on="game_pk", how="inner")
box = box.sort_values(["official_date", "game_pk"]).reset_index(drop=True)
# league runs per out by starters, previous season (2023 uses its own first-pass constant 0.19)
lg = box.groupby("season").apply(lambda g: g["runs"].sum() / g["outs"].sum())
box["lg_prev"] = box["season"].map(lambda s: lg.get(s - 1, 0.19))
# strictly-earlier-date cumulative outs and runs within the season
day = box.groupby(["pitcher_id", "season", "official_date"])[["outs", "runs"]].sum().reset_index()
day = day.sort_values(["pitcher_id", "season", "official_date"])
g2 = day.groupby(["pitcher_id", "season"])
day["o_pre"] = g2["outs"].cumsum() - day["outs"]
day["r_pre"] = g2["runs"].cumsum() - day["runs"]
day["st_pre"] = g2.cumcount()
box = box.merge(day[["pitcher_id", "season", "official_date", "o_pre", "r_pre", "st_pre"]],
                on=["pitcher_id", "season", "official_date"], how="left")
K = 150.0
box["ra27"] = 27.0 * (box["r_pre"] + K * box["lg_prev"]) / (box["o_pre"] + K)
box["lg27"] = 27.0 * box["lg_prev"]
box["zen"] = np.exp(-3.0 * box["ra27"] / 27.0)          # P(scoreless inning) under a Poisson inning
h = box[box["side"] == "home"].set_index("game_pk")[["ra27", "st_pre", "lg27", "zen"]].add_prefix("h_")
a = box[box["side"] == "away"].set_index("game_pk")[["ra27", "st_pre", "zen"]].add_prefix("a_")
wx = pd.DataFrame([json.loads(l) for l in open(R + "CLA-086_scripts/mlb_wx_clean.jsonl")])
wx["g"] = wx["d"] + "|" + wx["home"] + "|" + wx["hs"].astype(str) + "|" + wx["as"].astype(str)
wx = wx.join(h, on="pk").join(a, on="pk")
wx = wx[wx["h_ra27"].notna() & wx["a_ra27"].notna() & (wx["h_st_pre"] >= 3) & (wx["a_st_pre"] >= 3)].copy()
wx["supp"] = wx["h_lg27"] - (wx["h_ra27"] + wx["a_ra27"]) / 2.0     # + = both starters suppress runs
wx["zen2"] = (wx["h_zen"] + wx["a_zen"]) / 2.0
legs = pd.DataFrame([json.loads(l) for l in open(R + "CLA-086_scripts/mlb_wf_legs.jsonl")])
legs = legs[legs["c"].str[0].isin(["A", "R"])].merge(wx[["g", "d", "y", "tl", "supp", "zen2"]].rename(columns={"y": "yr"}),
                                                      on="g", how="inner")
legs["p"] = legs["p1"]
legs["ck"] = legs["d"]
f1 = {"games_with_both_starters_3plus_prior_starts": int(len(wx)), "legs": int(len(legs)),
      "seasons": sorted(int(x) for x in legs["yr"].unique()),
      "corr_supp_with_closing_total": round(float(np.corrcoef(wx["supp"], wx["tl"])[0, 1]), 3),
      "supp_sd_runs_per_27": round(float(wx["supp"].std()), 3)}
legs["ter"] = legs.groupby(["yr", "c"])["supp"].transform(lambda x: pd.qcut(x.rank(method="first"), 3, labels=["low", "mid", "high"]))
tab = {}
for fam, dfam in (("A_absolute_no_over", legs[legs["c"].str[0] == "A"]), ("R_line_relative_no_over", legs[legs["c"].str[0] == "R"]),
                  ("ALL_p1_ge_90", legs[legs["p1"] >= 0.90])):
    tab[fam] = {t: gaprow(d) for t, d in dfam.groupby("ter", observed=True)}
    tab[fam]["all"] = gaprow(dfam)
f1["hit_vs_banded_table_by_suppression_tercile"] = tab


def fit_beta(off, x, yy):
    b = 0.0
    for _ in range(30):
        p = 1 / (1 + np.exp(-(off + b * x)))
        b -= ((p - yy) * x).sum() / ((p * (1 - p) * x * x).sum() + 1e-9)
    return b


legs["off"] = np.log(legs["p"].clip(1e-4, 1 - 1e-4) / (1 - legs["p"].clip(1e-4, 1 - 1e-4)))
legs["p_adj"] = np.nan
betas = {}
for fam in ("A", "R"):
    dfam = legs[legs["c"].str[0] == fam]
    for yr in sorted(dfam["yr"].unique())[1:]:
        tr = dfam[dfam["yr"] < yr]
        te = dfam[dfam["yr"] == yr]
        b = fit_beta(tr["off"].to_numpy(), tr["supp"].to_numpy(), tr["y"].to_numpy().astype(float))
        betas["%s_%d" % (fam, yr)] = round(float(b), 4)
        legs.loc[te.index, "p_adj"] = 1 / (1 + np.exp(-(te["off"] + b * te["supp"])))
T = legs[legs["p_adj"].notna()]
wfb = {}
for nm, d in (("A", T[T["c"].str[0] == "A"]), ("R", T[T["c"].str[0] == "R"]), ("p1_ge_90", T[T["p1"] >= 0.90])):
    b0 = (d["p"] - d["y"]) ** 2
    b1 = (d["p_adj"] - d["y"]) ** 2
    mu, se, k = clus(b1 - b0, d["ck"])
    wfb[nm] = {"n": int(len(d)), "hit_pct": round(100 * d["y"].mean(), 2), "brier_table": round(float(b0.mean()), 5),
               "brier_with_suppression": round(float(b1.mean()), 5), "diff": round(mu, 6), "se": round(se, 6),
               "z": round(mu / se, 2) if se > 0 else None, "date_clusters": k}
f1["walk_forward_offset_logit"] = wfb
f1["betas_per_run_of_suppression"] = betas
res["F1_mlb_suppression"] = f1

# ------------------------------------------------------------------ F2 six-sport tails
rows = []
order = {}
with open(R + "CLA-183_scripts/tails.jsonl") as fh:
    for l in fh:
        r = json.loads(l)
        o = order.setdefault(r["src"], {})
        if r["cl"] not in o:
            o[r["cl"]] = len(o)
        rows.append((r["src"], r["q"], r["y"], r["cl"], o[r["cl"]]))
TL = pd.DataFrame(rows, columns=["src", "q", "y", "cl", "ord"])
TL["sport"] = TL["src"].str.split("_").str[0]
TL["blk"] = TL.groupby("src")["ord"].transform(lambda x: np.minimum((5 * x / (x.max() + 1)).astype(int), 4))
TL["qb"] = np.where(TL["q"] < 0.925, "90.0-92.4", np.where(TL["q"] < 0.95, "92.5-94.9", np.where(TL["q"] < 0.975, "95.0-97.4", "97.5+")))
TL["bin"] = TL["src"] + "|" + TL["qb"]
TL["p"] = TL["q"]
TL["ck"] = TL["src"] + ":" + TL["cl"].astype(str)
test = TL[TL["blk"] >= 1]
fb = test.groupby("bin").apply(lambda g: pd.Series({"n": len(g), "gap": (g["y"] - g["q"]).mean()}))
good_h = set(fb.index[(fb["n"] >= 100) & (fb["gap"] > 0.01)])
sel = pd.Series(False, index=TL.index)
for b in range(1, 5):
    prior = TL[TL["blk"] < b].groupby("bin").apply(lambda g: pd.Series({"n": len(g), "gap": (g["y"] - g["q"]).mean()}))
    ok = set(prior.index[(prior["n"] >= 100) & (prior["gap"] > 0.01)])
    m = (TL["blk"] == b) & TL["bin"].isin(ok)
    sel[m] = True
TL["wf"] = sel
test = TL[TL["blk"] >= 1]
f2 = {"rows": int(len(TL)), "test_rows": int(len(test)), "bins": int(fb.shape[0]),
      "hindsight_bins_selected": int(len(good_h)),
      "all": gaprow(test), "hindsight_selected": gaprow(test[test["bin"].isin(good_h)]),
      "walk_forward_selected": gaprow(test[test["wf"]]), "walk_forward_not_selected": gaprow(test[~test["wf"]])}
for sp, d in test.groupby("sport"):
    f2["by_sport_" + sp] = {"all": gaprow(d), "hindsight_selected": gaprow(d[d["bin"].isin(good_h)]),
                            "walk_forward_selected": gaprow(d[d["wf"]])}
res["F2_six_sport_tails_bins"] = f2

# ------------------------------------------------------------------ F3 placed legs, positive record, excluding *PROT YES
P = pd.DataFrame([json.loads(l) for l in open(R + "CLA-103_scripts/panel_plc.jsonl")])
P = P[(P["a"] >= 0.90) & (P["a"] < 1)].copy()
P["prot"] = P["prot"].fillna(False).astype(bool)
P["ab"] = np.where(P["a"] < 0.925, "a", np.where(P["a"] < 0.95, "b", np.where(P["a"] < 0.975, "c", "d")))
P["bin"] = P["sp"] + "|" + P["fam"] + "|" + P["sd"] + "|" + P["prot"].map({True: "P", False: "S"}) + "|" + P["ab"]
P = P.sort_values("d").reset_index(drop=True)
dts = sorted(P["d"].unique())
cum = {}
sel = np.zeros(len(P), dtype=bool)
neg = np.zeros(len(P), dtype=bool)
for d_, blk in P.groupby("d", sort=True):
    for i, b in zip(blk.index, blk["bin"]):
        st = cum.get(b)
        if st and st[1] >= 30:
            gp = (st[0] - st[2]) / st[1]
            sel[i] = gp > 0.01
            neg[i] = gp < -0.01
    for b, g in blk.groupby("bin"):
        st = cum.setdefault(b, [0.0, 0, 0.0])
        st[0] += g["y"].sum()
        st[1] += len(g)
        st[2] += g["a"].sum()
P["sel"] = sel
P["neg"] = neg
P["p"] = P["a"]
P["ck"] = P["d"]
all_dates = sorted(pd.DataFrame([json.loads(l) for l in open(R + "CLA-103_scripts/panel_plc.jsonl")])["d"].unique())
Q = P[~P["d"].isin(set(all_dates[:10]))]
X = Q[~(Q["prot"] & (Q["sd"] == "yes"))].copy()
td = sorted(X["d"].unique())
half = set(td[: len(td) // 2])


def diff(d):
    gap = (d["y"] - d["a"]).to_numpy()
    s = d["sel"].to_numpy().astype(float)
    if s.sum() < 5 or (1 - s).sum() < 5:
        return None
    xm = s - s.mean()
    b = (xm * gap).sum() / (xm * xm).sum()
    resid = gap - gap.mean() - b * xm
    cs = pd.Series(xm * resid).groupby(d["d"].to_numpy()).sum()
    se = math.sqrt((cs ** 2).sum()) / (xm * xm).sum()
    return {"selected_minus_rest_pp": round(100 * b, 2), "se_pp": round(100 * se, 2), "z": round(b / se, 2)}


f3 = {"ex_prot_yes_all": gaprow(X), "ex_prot_yes_selected": gaprow(X[X["sel"]]),
      "ex_prot_yes_negative_record": gaprow(X[X["neg"]]),
      "ex_prot_yes_rest": gaprow(X[~X["sel"] & ~X["neg"]]), "diff_all": diff(X),
      "first_half": {"selected": gaprow(X[X["d"].isin(half) & X["sel"]]), "rest": gaprow(X[X["d"].isin(half) & ~X["sel"]]),
                     "diff": diff(X[X["d"].isin(half)])},
      "second_half": {"selected": gaprow(X[~X["d"].isin(half) & X["sel"]]), "rest": gaprow(X[~X["d"].isin(half) & ~X["sel"]]),
                      "diff": diff(X[~X["d"].isin(half)])},
      "by_sport": {sp: {"selected": gaprow(d[d["sel"]]), "rest": gaprow(d[~d["sel"]])} for sp, d in X.groupby("sp")}}
res["F3_placed_positive_record_ex_prot"] = f3
json.dump(res, open(OUT + "out_followups.json", "w"), indent=1)
print(json.dumps(res, indent=1))
