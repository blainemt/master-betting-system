#!/usr/bin/env python3
"""CLA-203: the sports-quant selection steps replayed on real Kalshi and Dabble legs.

E2a  consensus of estimators (production cal_p, Kalshi mid, walk-forward cell record)
E2b  "profitable score bin" filter: hindsight versus walk-forward, plus a calibrated-null simulation
E2c  Dabble top-16 ranked by one estimator versus by agreement of estimators

Inputs (read-only JSONL extracts written by earlier briefs):
  CLA-186_scripts/base.jsonl        tracked Kalshi legs, Dec 3-26 2026
  CLA-103_scripts/panel_plc.jsonl   placed ticket legs, Oct 21-Dec 25 2026
  CLA-111_scripts/wf_legs.jsonl     graded Dabble legs with walk-forward engine outputs
Research only. No database, no network.
"""
import json
import math

import numpy as np
import pandas as pd

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-203_scripts/"


def clus(vals, keys):
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return {"n": 0}
    mu = vals.mean()
    s = pd.Series(vals - mu).groupby(np.asarray(keys)).sum()
    k = len(s)
    se = math.sqrt((s ** 2).sum()) / len(vals) * math.sqrt(k / max(k - 1, 1)) if k > 1 else float("nan")
    return {"n": int(len(vals)), "mean": float(mu), "se": float(se), "k": int(k)}


def row(d, price="a", key="d"):
    if len(d) == 0:
        return {"n": 0}
    r = clus(d["y"] - d[price], d[key])
    out = {"n": int(len(d)), "hit_pct": round(100 * d["y"].mean(), 2),
           "price_pct": round(100 * d[price].mean(), 2),
           "gap_pp": round(100 * r["mean"], 2), "gap_se_pp": round(100 * r["se"], 2),
           "dates": int(d[key].nunique())}
    if "m" in d and d["m"].notna().all():
        out["brier_mid"] = round(float(((d["m"] - d["y"]) ** 2).mean()), 5)
    return out


def band(a):
    return np.where(a < 0.925, "90.0-92.4", np.where(a < 0.95, "92.5-94.9", np.where(a < 0.975, "95.0-97.4", "97.5+")))


res = {}
# ------------------------------------------------------------------ tracked legs
B = pd.DataFrame([json.loads(l) for l in open(R + "CLA-186_scripts/base.jsonl")])
B = B[(B["a"] - B["m"]) <= 0.0251].copy()          # quotes no wider than 5c (CLA-125)
B["cell0"] = B["sp"] + "|" + B["fam"] + "|" + B["sd"]
dates = sorted(B["d"].unique())
train_only = set(dates[:7])
res["tracked_rows_width_le_5c"] = int(len(B))
res["tracked_dates"] = [dates[0], dates[-1], len(dates)]

# walk-forward cell record: prior-date hit rate of the sport|family|side|mid-band cell
B["mb"] = band(B["m"].to_numpy())
B["cell"] = B["cell0"] + "|" + B["mb"]
B = B.sort_values(["d"]).reset_index(drop=True)
cum = {}
rec_rate = np.full(len(B), np.nan)
rec_n = np.zeros(len(B))
rec_gap = np.full(len(B), np.nan)
for d_, blk in B.groupby("d", sort=True):
    for i, c in zip(blk.index, blk["cell"]):
        st = cum.get(c)
        if st:
            rec_rate[i] = st[0] / st[1]
            rec_n[i] = st[1]
            rec_gap[i] = (st[0] - st[2]) / st[1]
    for c, g in blk.groupby("cell"):
        st = cum.setdefault(c, [0.0, 0, 0.0])
        st[0] += g["y"].sum()
        st[1] += len(g)
        st[2] += g["a"].sum()
B["rec_rate"] = rec_rate
B["rec_n"] = rec_n
B["rec_gap"] = rec_gap
T = B[~B["d"].isin(train_only)].copy()
res["tracked_test_rows"] = int(len(T))

# E2a: consensus at 0.90
T["v_model"] = (T["c"] >= 0.90).astype(int)
T["v_mid"] = (T["m"] >= 0.90).astype(int)
T["v_rec"] = ((T["rec_rate"] >= 0.90) & (T["rec_n"] >= 50)).astype(int)
e2a = {}
e2a["model_and_mid"] = row(T[(T.v_model == 1) & (T.v_mid == 1)], "m")
e2a["model_only"] = row(T[(T.v_model == 1) & (T.v_mid == 0)], "m")
e2a["mid_only"] = row(T[(T.v_model == 0) & (T.v_mid == 1)], "m")
T["votes"] = T.v_model + T.v_mid + T.v_rec
for k in (3, 2, 1):
    e2a["votes_%d_of_3" % k] = row(T[T.votes == k], "m")
M = T[T.v_mid == 1]
e2a["mid90_votes_3"] = row(M[M.votes == 3], "m")
e2a["mid90_votes_2"] = row(M[M.votes == 2], "m")
e2a["mid90_votes_1"] = row(M[M.votes == 1], "m")
for sp, d in M.groupby("sp"):
    e2a["mid90_%s_all3" % sp] = row(d[d.votes == 3], "m")
    e2a["mid90_%s_not_all3" % sp] = row(d[d.votes < 3], "m")
# claimed joint of the consensus set, by the model versus by the mid
cons = T[(T.v_model == 1) & (T.v_mid == 1)]
e2a["consensus_mean_claim_model_pct"] = round(100 * cons["c"].mean(), 2)
e2a["consensus_mean_claim_mid_pct"] = round(100 * cons["m"].mean(), 2)
res["E2a_consensus_tracked"] = e2a

# E2b: profitable-bin filter on legs asked 90c+
H = B[B["a"] >= 0.90].copy()
H["ab"] = band(H["a"].to_numpy())
H["bin"] = H["cell0"] + "|" + H["ab"]
Ht = H[~H["d"].isin(train_only)].copy()
full = Ht.groupby("bin").apply(lambda g: pd.Series({"n": len(g), "gap": (g["y"] - g["a"]).mean()}))
good_hind = set(full.index[(full["n"] >= 50) & (full["gap"] > 0.01)])
# walk-forward: same rule on earlier dates only
cum = {}
sel = np.zeros(len(H), dtype=bool)
Hs = H.sort_values("d")
for d_, blk in Hs.groupby("d", sort=True):
    for i, b in zip(blk.index, blk["bin"]):
        st = cum.get(b)
        if st and st[1] >= 50 and (st[0] - st[2]) / st[1] > 0.01:
            sel[H.index.get_loc(i)] = True
    for b, g in blk.groupby("bin"):
        st = cum.setdefault(b, [0.0, 0, 0.0])
        st[0] += g["y"].sum()
        st[1] += len(g)
        st[2] += g["a"].sum()
H["wf_sel"] = sel
Ht = H[~H["d"].isin(train_only)].copy()
e2b = {"bins_total": int(full.shape[0]), "bins_n_ge_50": int((full["n"] >= 50).sum()),
       "bins_hindsight_selected": sorted(good_hind)}
e2b["all_test_legs_ask_ge_90"] = row(Ht)
e2b["hindsight_selected"] = row(Ht[Ht["bin"].isin(good_hind)])
e2b["hindsight_rejected"] = row(Ht[~Ht["bin"].isin(good_hind)])
e2b["walk_forward_selected"] = row(Ht[Ht["wf_sel"]])
e2b["walk_forward_rejected"] = row(Ht[~Ht["wf_sel"]])
# first-half-selected bins scored on the second half (one clean split)
td = sorted(Ht["d"].unique())
h1 = set(td[: len(td) // 2])
A1 = Ht[Ht["d"].isin(h1)]
A2 = Ht[~Ht["d"].isin(h1)]
f1 = A1.groupby("bin").apply(lambda g: pd.Series({"n": len(g), "gap": (g["y"] - g["a"]).mean()}))
g1 = set(f1.index[(f1["n"] >= 50) & (f1["gap"] > 0.01)])
e2b["split_half_selected_in_sample"] = row(A1[A1["bin"].isin(g1)])
e2b["split_half_selected_out_of_sample"] = row(A2[A2["bin"].isin(g1)])
e2b["split_half_rejected_out_of_sample"] = row(A2[~A2["bin"].isin(g1)])
f2 = A2.groupby("bin").apply(lambda g: pd.Series({"n": len(g), "gap": (g["y"] - g["a"]).mean()}))
jj = f1.join(f2, lsuffix="1", rsuffix="2", how="inner")
jj = jj[(jj["n1"] >= 50) & (jj["n2"] >= 50)]
e2b["bin_gap_half_to_half_corr"] = round(float(np.corrcoef(jj["gap1"], jj["gap2"])[0, 1]), 3) if len(jj) > 2 else None
e2b["bins_in_both_halves"] = int(len(jj))
e2b["bins_same_sign_both_halves"] = int(((jj["gap1"] > 0) == (jj["gap2"] > 0)).sum())
# calibrated null: outcomes drawn from the mid; how much does the hindsight filter fabricate?
rng = np.random.default_rng(203)
mid = Ht["m"].to_numpy()
ask = Ht["a"].to_numpy()
bins = Ht["bin"].to_numpy()
ub, inv = np.unique(bins, return_inverse=True)
cnt = np.bincount(inv)
sask = np.bincount(inv, weights=ask)
gaps, ns = [], []
for _ in range(400):
    ysim = (rng.random(len(mid)) < mid).astype(float)
    sy = np.bincount(inv, weights=ysim)
    g = (sy - sask) / cnt
    ok = (cnt >= 50) & (g > 0.01)
    if ok.any():
        gaps.append((sy[ok].sum() - sask[ok].sum()) / cnt[ok].sum())
        ns.append(cnt[ok].sum())
    else:
        gaps.append(0.0)
        ns.append(0)
e2b["null_sim_true_p_equals_mid"] = {"draws": 400, "mean_selected_gap_pp": round(100 * float(np.mean(gaps)), 2),
                                    "p95_selected_gap_pp": round(100 * float(np.quantile(gaps, 0.95)), 2),
                                    "mean_selected_legs": int(np.mean(ns)),
                                    "true_gap_mid_minus_ask_pp": round(100 * float((mid - ask).mean()), 2)}
res["E2b_bins_tracked"] = e2b

# ------------------------------------------------------------------ placed legs
P = pd.DataFrame([json.loads(l) for l in open(R + "CLA-103_scripts/panel_plc.jsonl")])
P = P[(P["a"] >= 0.5) & (P["a"] < 1)].copy()
P["prot"] = P["prot"].fillna(False).astype(bool)
PLAYER = {"PTS", "REB", "3PT", "AST", "PRA", "STL", "BLK", "STOCK", "RECYDS", "RSHYDS", "REC", "PASSYDS",
          "TD", "GOAL", "2D", "PASSCOMP", "PASSTDS"}
P["grp"] = np.where(P["prot"] & (P["sd"] == "yes"), "PROT_YES_floor",
                    np.where(P["fam"].isin(PLAYER) & (P["sd"] == "no"), "NO_ceiling_player",
                             np.where(P["fam"].isin(PLAYER), "std_YES_player", "team_total_spread")))
pd_dates = sorted(P["d"].unique())
ptrain = set(pd_dates[:10])
Q = P[P["a"] >= 0.90].copy()
Q["ab"] = band(Q["a"].to_numpy())
Q["bin"] = Q["sp"] + "|" + Q["fam"] + "|" + Q["sd"] + "|" + Q["prot"].map({True: "P", False: "S"}) + "|" + Q["ab"]
Q = Q.sort_values("d").reset_index(drop=True)
cum = {}
sel = np.zeros(len(Q), dtype=bool)
blk_ = np.zeros(len(Q), dtype=bool)
for d_, blk in Q.groupby("d", sort=True):
    for i, b in zip(blk.index, blk["bin"]):
        st = cum.get(b)
        if st and st[1] >= 30:
            gp = (st[0] - st[2]) / st[1]
            sel[i] = gp > 0.01
            blk_[i] = gp < -0.01
    for b, g in blk.groupby("bin"):
        st = cum.setdefault(b, [0.0, 0, 0.0])
        st[0] += g["y"].sum()
        st[1] += len(g)
        st[2] += g["a"].sum()
Q["wf_sel"] = sel
Q["wf_neg"] = blk_
Qt = Q[~Q["d"].isin(ptrain)].copy()
fullq = Qt.groupby("bin").apply(lambda g: pd.Series({"n": len(g), "gap": (g["y"] - g["a"]).mean()}))
goodq = set(fullq.index[(fullq["n"] >= 30) & (fullq["gap"] > 0.01)])
e2p = {"placed_rows": int(len(P)), "placed_dates": [pd_dates[0], pd_dates[-1], len(pd_dates)],
       "test_rows_ask_ge_90": int(len(Qt))}
for name, d in [("ALL", Qt)] + list(Qt.groupby("grp")):
    e2p[name] = {"all": row(d),
                 "hindsight_selected": row(d[d["bin"].isin(goodq)]),
                 "walk_forward_selected": row(d[d["wf_sel"]]),
                 "walk_forward_negative_record": row(d[d["wf_neg"]]),
                 "walk_forward_no_record_or_flat": row(d[~d["wf_sel"] & ~d["wf_neg"]])}
res["E2b_bins_placed"] = e2p

# ------------------------------------------------------------------ Dabble top 16
D = pd.DataFrame([json.loads(l) for l in open(R + "CLA-111_scripts/wf_legs.jsonl")])
D["player"] = D["k"].str.split("|").str[1]
ddates = sorted(D["date"].unique())
dtrain = set(ddates[:5])
D["est_min"] = D[["a", "em", "pc"]].min(axis=1, skipna=True)
D["est_n"] = D[["a", "em", "pc"]].notna().sum(axis=1)
D["est_mean"] = D[["a", "em", "pc"]].mean(axis=1, skipna=True)
D["votes80"] = ((D["a"] >= 0.8).fillna(False).astype(int) + (D["em"] >= 0.8).fillna(False).astype(int)
                + (D["pc"] >= 0.8).fillna(False).astype(int))
D["cons_rank"] = D["votes80"] + D["est_min"].fillna(0)
rankers = {"engine_p": "p", "builder_pe": "pe", "min_of_estimators": "est_min", "mean_of_estimators": "est_mean",
           "votes_then_min": "cons_rank"}
e2c = {"legs": int(len(D)), "dates": len(ddates)}
for nm, col in rankers.items():
    hits, claims, perfect, nd, tot = [], [], 0, 0, 0
    for d_, blk in D[~D["date"].isin(dtrain)].groupby("date"):
        b = blk[blk[col].notna()].sort_values(col, ascending=False).drop_duplicates("player")
        if len(b) < 16:
            continue
        top = b.head(16)
        nd += 1
        hits.append(top["y"].mean())
        claims.append(top[col].mean())
        tot += int(top["y"].sum())
        perfect += int(top["y"].sum() == 16)
    e2c[nm] = {"slates": nd, "leg_hit_pct": round(100 * float(np.mean(hits)), 2) if hits else None,
               "se_pp": round(100 * float(np.std(hits, ddof=1) / math.sqrt(len(hits))), 2) if len(hits) > 1 else None,
               "mean_rank_value": round(float(np.mean(claims)), 3) if claims else None,
               "perfect_slips": perfect, "legs": nd * 16, "hits": tot}
# agreement cells on all test legs
Dt = D[~D["date"].isin(dtrain)]
for v, d in Dt.groupby("votes80"):
    e2c["votes80_%d" % v] = {"n": int(len(d)), "hit_pct": round(100 * d["y"].mean(), 2),
                             "engine_p_pct": round(100 * d["p"].mean(), 2)}
hi = Dt[Dt["p"] >= 0.80]
e2c["engine_p_ge_80"] = {"n": int(len(hi)), "hit_pct": round(100 * hi["y"].mean(), 2),
                         "engine_p_pct": round(100 * hi["p"].mean(), 2)}
for v, d in hi.groupby(hi["est_n"]):
    e2c["engine_p_ge_80_estimators_%d" % v] = {"n": int(len(d)), "hit_pct": round(100 * d["y"].mean(), 2),
                                               "engine_p_pct": round(100 * d["p"].mean(), 2)}
res["E2c_dabble_top16"] = e2c
json.dump(res, open(OUT + "out_real_legs.json", "w"), indent=1)
print(json.dumps(res, indent=1))
