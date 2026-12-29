#!/usr/bin/env python3
"""CLA-203: leak-free walk-forward twin of the sports-quant NFL over/under recipe.

Recipe under test (repo README + thread 1r21vru):
  50 boosted-tree models per retrain (different seeds), keep models above 50% trailing
  accuracy, keep the top 3 by season-weighted accuracy, require all 3 to agree,
  give each pick an "algorithm score" = 0.40/0.35/0.25 blend of each model's
  historical accuracy in its confidence bin, then keep only the score bins that
  were profitable.

Modes:
  clean    every feature is known before kickoff
  leak     team scoring ranks are recomputed AFTER adding the same-day game
           (the leak path the thread's reviewer found in rankings.py)
  shuffle  every feature column is permuted (noise); shows selection inflation

Inputs (read-only): CLA-086_scripts/nfl_feat.jsonl, CLA-086_scripts/nfl_wf_legs.jsonl
Output: out_nfl_<mode>.json and games_<mode>.jsonl beside this script.
Research only. No database, no network, no production import.
"""
import json
import math
import sys

import numpy as np
import pandas as pd

MODE = sys.argv[1] if len(sys.argv) > 1 else "clean"
NSLOT = int(sys.argv[2]) if len(sys.argv) > 2 else 50
R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-203_scripts/"
FIRST_TEST = 2004
NB = 16
ROUNDS = 25
LR = 0.1
LAM = 1.0
MINH = 8.0
SEASON_DECAY = 0.7
CONF_EDGES = np.array([0.5, 0.55, 0.6, 0.65, 0.7, 0.8, 1.01])
BLEND = np.array([0.40, 0.35, 0.25])

# ---------------------------------------------------------------- data
rows = [json.loads(l) for l in open(R + "CLA-086_scripts/nfl_feat.jsonl")]
df = pd.DataFrame(rows)
df = df[df["tl"].notna() & df["hs"].notna() & df["as"].notna()].copy()
df["tot"] = df["as"] + df["hs"]
df = df.sort_values(["d", "g"]).reset_index(drop=True)
df["gi"] = np.arange(len(df))
df["over"] = (df["tot"] > df["tl"]).astype(float)
df["push"] = (df["tot"] == df["tl"])
df["resid"] = df["tot"] - df["tl"]

# long team-game table
h = df[["gi", "s", "w", "d", "h", "hs", "as", "tot", "resid", "over"]].rename(
    columns={"h": "tm", "hs": "pf", "as": "pa"})
h["home"] = 1
a = df[["gi", "s", "w", "d", "a", "as", "hs", "tot", "resid", "over"]].rename(
    columns={"a": "tm", "as": "pf", "hs": "pa"})
a["home"] = 0
tg = pd.concat([h, a], ignore_index=True).sort_values(["d", "gi"]).reset_index(drop=True)
grp = tg.groupby(["tm", "s"], sort=False)
tg["n_pre"] = grp.cumcount()
for col in ["pf", "pa", "resid", "over", "tot"]:
    cs = grp[col].cumsum()
    tg[col + "_post"] = cs / (tg["n_pre"] + 1)
    tg[col + "_pre"] = (cs - tg[col]) / tg["n_pre"].replace(0, np.nan)
tg["l3tot_pre"] = grp["tot"].transform(lambda x: x.shift(1).rolling(3, min_periods=1).mean())
# previous-season team means (known before the season starts)
ps = tg.groupby(["tm", "s"])[["pf", "pa", "tot"]].mean().reset_index()
ps["s"] = ps["s"] + 1
ps = ps.rename(columns={"pf": "prev_pf", "pa": "prev_pa", "tot": "prev_tot"})
tg = tg.merge(ps, on=["tm", "s"], how="left")
lg = tg.groupby("s")[["pf", "tot"]].mean().reset_index()
lg["s"] = lg["s"] + 1
lg = lg.rename(columns={"pf": "lg_pf", "tot": "lg_tot"})
tg = tg.merge(lg, on="s", how="left")
tg["lg_pf"] = tg["lg_pf"].fillna(21.0)
tg["lg_tot"] = tg["lg_tot"].fillna(42.0)
tg["prev_pf"] = tg["prev_pf"].fillna(tg["lg_pf"])
tg["prev_pa"] = tg["prev_pa"].fillna(tg["lg_pf"])
tg["prev_tot"] = tg["prev_tot"].fillna(tg["lg_tot"])
tg["pf_pre"] = tg["pf_pre"].fillna(tg["prev_pf"])
tg["pa_pre"] = tg["pa_pre"].fillna(tg["prev_pa"])
tg["tot_pre"] = tg["tot_pre"].fillna(tg["prev_tot"])
tg["l3tot_pre"] = tg["l3tot_pre"].fillna(tg["prev_tot"])
tg["resid_pre"] = tg["resid_pre"].fillna(0.0)
tg["over_pre"] = tg["over_pre"].fillna(0.5)
# rankings across the teams playing that season-week
src_pf = "pf_post" if MODE == "leak" else "pf_pre"
src_pa = "pa_post" if MODE == "leak" else "pa_pre"
wk = tg.groupby(["s", "w"])
tg["rk_pf"] = wk[src_pf].rank(pct=True)
tg["rk_pa"] = wk[src_pa].rank(pct=True)

TEAMF = ["pf_pre", "pa_pre", "resid_pre", "over_pre", "l3tot_pre", "prev_tot", "rk_pf", "rk_pa", "n_pre"]
hh = tg[tg["home"] == 1].set_index("gi")[TEAMF].add_prefix("h_")
aa = tg[tg["home"] == 0].set_index("gi")[TEAMF].add_prefix("a_")
df = df.join(hh, on="gi").join(aa, on="gi")
df["exp_tot_gap"] = (df["h_pf_pre"] + df["a_pa_pre"] + df["a_pf_pre"] + df["h_pa_pre"]) / 2.0 - df["tl"]
df["rk_off_sum"] = df["h_rk_pf"] + df["a_rk_pf"]
df["rk_def_sum"] = df["h_rk_pa"] + df["a_rk_pa"]
df["abs_sp"] = df["sp"].abs()
df["divf"] = df["div"].astype(float)
df["indoor"] = df["roof"].isin(["dome", "closed"]).astype(float)
df["playoff"] = (df["gt"] != "REG").astype(float)
df["form_gap"] = (df["form"] - df["tl"]).fillna(0.0)
for c in ["hqc", "aqc", "hqb", "aqb"]:
    df[c + "_f"] = df[c].map(lambda v: 1.0 if v is True else 0.0)
df["hr"] = df["hr"].fillna(7.0)
df["ar"] = df["ar"].fillna(7.0)
FEATS = (["tl", "abs_sp", "sp", "divf", "indoor", "w", "playoff", "hr", "ar", "form_gap",
          "hqc_f", "aqc_f", "hqb_f", "aqb_f", "exp_tot_gap", "rk_off_sum", "rk_def_sum"]
         + ["h_" + f for f in TEAMF] + ["a_" + f for f in TEAMF])
X = df[FEATS].astype(float).to_numpy()
if MODE == "shuffle":
    rs = np.random.default_rng(20261227)
    for j in range(X.shape[1]):
        X[:, j] = X[rs.permutation(len(X)), j]
y = df["over"].to_numpy()
push = df["push"].to_numpy()
season = df["s"].to_numpy()
week = df["w"].to_numpy()
dates = df["d"].to_numpy()
N, F = X.shape


# ---------------------------------------------------------------- GBM-lite (depth 2, histogram)
def best_split(Xb, g, hs, feats):
    n = len(g)
    if n < 40:
        return None
    sub = Xb[:, feats]
    nf = len(feats)
    flat = (sub + np.arange(nf) * NB).ravel()
    G = np.bincount(flat, weights=np.repeat(g, nf), minlength=nf * NB).reshape(nf, NB)
    H = np.bincount(flat, weights=np.repeat(hs, nf), minlength=nf * NB).reshape(nf, NB)
    GL = np.cumsum(G, axis=1)[:, :-1]
    HL = np.cumsum(H, axis=1)[:, :-1]
    Gt = g.sum()
    Ht = hs.sum()
    GR = Gt - GL
    HR = Ht - HL
    gain = GL * GL / (HL + LAM) + GR * GR / (HR + LAM) - Gt * Gt / (Ht + LAM)
    gain[(HL < MINH) | (HR < MINH)] = -1.0
    k = int(np.argmax(gain))
    fi, b = divmod(k, NB - 1)
    if gain[fi, b] <= 1e-9:
        return None
    return int(feats[fi]), int(b)


def leaf(g, hs):
    return -g.sum() / (hs.sum() + LAM)


def fit_gbm(Xb, yt, rng, feats):
    n = len(yt)
    base = math.log(yt.mean() / (1 - yt.mean()))
    f = np.full(n, base)
    trees = []
    for _ in range(ROUNDS):
        p = 1.0 / (1.0 + np.exp(-f))
        g = p - yt
        hs = p * (1 - p)
        idx = np.nonzero(rng.random(n) < 0.8)[0]
        Xs, gs, hss = Xb[idx], g[idx], hs[idx]
        root = best_split(Xs, gs, hss, feats)
        if root is None:
            break
        fj, bj = root
        lm = Xs[:, fj] <= bj
        node = {"f": fj, "b": bj}
        for side, m in (("L", lm), ("R", ~lm)):
            sp = best_split(Xs[m], gs[m], hss[m], feats)
            if sp is None:
                node[side] = (None, leaf(gs[m], hss[m]))
            else:
                f2, b2 = sp
                m2 = Xs[m][:, f2] <= b2
                node[side] = ((f2, b2), leaf(gs[m][m2], hss[m][m2]), leaf(gs[m][~m2], hss[m][~m2]))
        trees.append(node)
        f += LR * tree_predict(node, Xb)
    return base, trees


def tree_predict(node, Xb):
    out = np.zeros(len(Xb))
    lm = Xb[:, node["f"]] <= node["b"]
    for side, m in (("L", lm), ("R", ~lm)):
        nd = node[side]
        if nd[0] is None:
            out[m] = nd[1]
        else:
            f2, b2 = nd[0]
            m2 = Xb[:, f2] <= b2
            out[m & m2] = nd[1]
            out[m & ~m2] = nd[2]
    return out


def gbm_predict(model, Xb):
    base, trees = model
    f = np.full(len(Xb), base)
    for t in trees:
        f += LR * tree_predict(t, Xb)
    return 1.0 / (1.0 + np.exp(-f))


def binner(Xtr):
    qs = np.linspace(0, 1, NB + 1)[1:-1]
    return [np.unique(np.quantile(Xtr[:, j], qs)) for j in range(Xtr.shape[1])]


def apply_bins(Xa, edges):
    out = np.zeros(Xa.shape, dtype=np.int64)
    for j, e in enumerate(edges):
        out[:, j] = np.searchsorted(e, Xa[:, j], side="left")
    return np.minimum(out, NB - 1)


# ---------------------------------------------------------------- walk-forward fits
slot_rng = np.random.default_rng(203)
slot_feats = [np.sort(slot_rng.choice(F, size=int(round(0.7 * F)), replace=False)) for _ in range(NSLOT)]
P = np.full((N, NSLOT), np.nan)
blocks = []
for S in range(FIRST_TEST, int(season.max()) + 1):
    for lo, hi in ((0, 6), (7, 12), (13, 99)):
        m = (season == S) & (week >= lo) & (week <= hi)
        if m.any():
            blocks.append((S, lo, np.nonzero(m)[0]))
for S, lo, te in blocks:
    d0 = dates[te].min()
    tr = np.nonzero((dates < d0) & (~push))[0]
    edges = binner(X[tr])
    Xb_tr = apply_bins(X[tr], edges)
    Xb_te = apply_bins(X[te], edges)
    for k in range(NSLOT):
        rng = np.random.default_rng(1000003 * (k + 1) + 97 * S + lo)
        model = fit_gbm(Xb_tr, y[tr], rng, slot_feats[k])
        P[te, k] = gbm_predict(model, Xb_te)
    sys.stderr.write("fit %s %d wk%d n_tr=%d n_te=%d\n" % (MODE, S, lo, len(tr), len(te)))

# ---------------------------------------------------------------- selection: top 3, consensus, score
have = ~np.isnan(P[:, 0])
picks_over = (P > 0.5)
correct = (picks_over == (y[:, None] > 0.5)).astype(float)
conf = np.maximum(P, 1 - P)
cbin = np.clip(np.searchsorted(CONF_EDGES, conf, side="right") - 1, 0, len(CONF_EDGES) - 2)
res = []
sw_keys = sorted({(int(s), int(w)) for s, w, hv in zip(season, week, have) if hv})
for (S, W) in sw_keys:
    cur = np.nonzero(have & (season == S) & (week == W))[0]
    d0 = dates[cur].min()
    hist = np.nonzero(have & (dates < d0) & (~push))[0]
    if len(hist) < 200:
        continue
    wts = SEASON_DECAY ** (S - season[hist]).astype(float)
    wacc = (correct[hist] * wts[:, None]).sum(0) / wts.sum()
    # per-slot, per-confidence-bin weighted accuracy
    nbin = len(CONF_EDGES) - 1
    bacc = np.tile(wacc, (nbin, 1))
    for b in range(nbin):
        mb = (cbin[hist] == b)
        cnt = mb.sum(0)
        num = (correct[hist] * wts[:, None] * mb).sum(0)
        den = (wts[:, None] * mb).sum(0)
        ok = cnt >= 10
        bacc[b, ok] = num[ok] / den[ok]
    elig = np.nonzero(wacc > 0.5)[0]
    order = elig[np.argsort(-wacc[elig])][:3]
    for gi in cur:
        rec = {"g": df.at[gi, "g"], "s": S, "w": W, "d": dates[gi], "tl": float(df.at[gi, "tl"]),
               "tot": float(df.at[gi, "tot"]), "over": int(y[gi]), "push": bool(push[gi]),
               "pbar": float(P[gi].mean()), "n_elig": int(len(elig))}
        if len(order) == 3:
            p3 = P[gi, order]
            side = p3 > 0.5
            rec["p3"] = float(p3.mean())
            rec["cons"] = bool(side.all() or (~side).all())
            rec["pick_over"] = bool(side[0])
            rec["score"] = float((BLEND * bacc[cbin[gi, order], order]).sum())
            rec["conf3"] = float(np.maximum(p3, 1 - p3).mean())
        else:
            rec["cons"] = False
        res.append(rec)
G = pd.DataFrame(res)
G.to_json(OUT + "games_%s.jsonl" % MODE, orient="records", lines=True)


# ---------------------------------------------------------------- scoring helpers
def clus(vals, keys):
    """mean and cluster-robust SE of vals with clusters keys"""
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return None
    mu = vals.mean()
    s = pd.Series(vals - mu).groupby(np.asarray(keys)).sum()
    k = len(s)
    se = math.sqrt((s ** 2).sum()) / len(vals) * math.sqrt(k / max(k - 1, 1))
    return {"n": int(len(vals)), "mean": round(float(mu), 5), "se": round(float(se), 5),
            "z_vs0": round(float(mu / se), 2) if se > 0 else None, "clusters": int(k)}


def acc_block(d):
    if len(d) == 0:
        return {"n": 0}
    c = (d["pick"] == d["over"]).astype(float)
    ck = d["s"].astype(str) + "_" + d["w"].astype(str)
    r = clus(c - 0.5, ck)
    wins = int(c.sum())
    n = len(d)
    return {"n": n, "wins": wins, "acc_pct": round(100.0 * wins / n, 2),
            "se_pct": round(100 * r["se"], 2), "z_vs_50": r["z_vs0"],
            "units_at_minus110": round(wins * (100 / 110) - (n - wins), 1)}


out = {"mode": MODE, "slots": NSLOT, "features": len(FEATS), "games_scored": int(len(G))}
E = G[~G["push"]].copy()
E["pick_all"] = (E["pbar"] > 0.5).astype(int)
WINS = {"2006_2026": (2006, 2026), "2010_2026": (2010, 2026), "2017_2024_repo_window": (2017, 2024),
        "2025_2026_after_post": (2025, 2026)}
SCORE_EDGES = [0.0, 0.48, 0.50, 0.52, 0.54, 0.56, 0.60, 1.0]
for name, (a0, a1) in WINS.items():
    W_ = E[(E["s"] >= a0) & (E["s"] <= a1)]
    blk = {}
    d = W_.assign(pick=W_["pick_all"])
    blk["all_games_mean_of_50"] = acc_block(d)
    ck = W_["s"].astype(str) + "_" + W_["w"].astype(str)
    b_model = (W_["pbar"] - W_["over"]) ** 2
    b_half = (0.5 - W_["over"]) ** 2
    blk["brier_mean_of_50"] = round(float(b_model.mean()), 5)
    blk["brier_coin"] = round(float(b_half.mean()), 5)
    blk["brier_diff_model_minus_coin"] = clus(b_model - b_half, ck)
    C = W_[W_["cons"] == True].copy()
    C["pick"] = C["pick_over"].astype(int)
    blk["top3_consensus"] = acc_block(C)
    blk["top3_no_consensus_first_model"] = acc_block(
        W_[(W_["cons"] == False) & W_["pick_over"].notna()].assign(
            pick=lambda t: t["pick_over"].astype(int)))
    # score bins
    C["sb"] = pd.cut(C["score"], SCORE_EDGES, right=False).astype(str)
    C["c"] = (C["pick"] == C["over"]).astype(float)
    sbt = C.groupby("sb")["c"].agg(["size", "mean"])
    blk["by_score_bin"] = {k: {"n": int(v["size"]), "acc_pct": round(100 * v["mean"], 2)} for k, v in sbt.iterrows()}
    # hindsight filter: bins that hit above 52.5% over this whole window
    good = set(sbt.index[sbt["mean"] > 0.525])
    blk["hindsight_bin_filter"] = acc_block(C[C["sb"].isin(good)])
    # walk-forward filter: bin record on earlier consensus picks only (all seasons before the game date)
    Call = E[E["cons"] == True].copy()
    Call["pick"] = Call["pick_over"].astype(int)
    Call["sb"] = pd.cut(Call["score"], SCORE_EDGES, right=False).astype(str)
    Call["c"] = (Call["pick"] == Call["over"]).astype(float)
    Call = Call.sort_values(["d", "g"])
    keep = []
    for (s_, w_), blkk in Call.groupby(["s", "w"], sort=False):
        d0 = blkk["d"].min()
        prior = Call[Call["d"] < d0].groupby("sb")["c"].agg(["size", "mean"])
        ok = set(prior.index[(prior["size"] >= 30) & (prior["mean"] > 0.525)])
        keep.append(blkk[blkk["sb"].isin(ok)])
    K = pd.concat(keep) if keep else Call.iloc[0:0]
    blk["walk_forward_bin_filter"] = acc_block(K[(K["s"] >= a0) & (K["s"] <= a1)])
    # confidence calibration of the top-3 mean
    C["cb"] = pd.cut(C["conf3"], [0.5, 0.55, 0.6, 0.65, 0.7, 0.8, 1.01], right=False).astype(str)
    cbt = C.groupby("cb")["c"].agg(["size", "mean"])
    blk["consensus_by_confidence"] = {k: {"n": int(v["size"]), "acc_pct": round(100 * v["mean"], 2)} for k, v in cbt.iterrows()}
    early = C[C["w"] <= 4]
    late = C[C["w"] > 4]
    blk["consensus_weeks_1_4"] = acc_block(early)
    blk["consensus_weeks_5_plus"] = acc_block(late)
    out[name] = blk

# ---------------------------------------------------------------- booster legs (tail totals)
legs = pd.DataFrame([json.loads(l) for l in open(R + "CLA-086_scripts/nfl_wf_legs.jsonl")])
legs = legs[legs["c"].str.startswith(("TC", "TF"))].copy()
gm = G.set_index("g")
legs = legs.join(gm[["w", "pbar", "cons", "pick_over", "p3"]], on="g", how="inner")
legs["fam"] = legs["c"].str[:2]
legs["state"] = np.where(legs["cons"] == True, np.where(legs["pick_over"] == True, "cons_over", "cons_under"), "no_cons")
# favourable direction: TC (NO over, ceiling) wants UNDER; TF (floor) wants OVER
legs["sig"] = np.where(legs["fam"] == "TC", 0.5 - legs["pbar"], legs["pbar"] - 0.5)
legs["agree"] = np.where(legs["state"] == "no_cons", "no_cons",
                         np.where(((legs["fam"] == "TC") & (legs["state"] == "cons_under")) |
                                  ((legs["fam"] == "TF") & (legs["state"] == "cons_over")), "agree", "against"))
legs["ck"] = legs["s"].astype(str) + "_" + legs["w"].astype(str)
bo = {}
for cls, dcl in legs.groupby("c"):
    t = {}
    for st, d in dcl.groupby("agree"):
        r = clus(d["y"] - d["p0"], d["ck"])
        t[st] = {"n": int(len(d)), "hit_pct": round(100 * d["y"].mean(), 2),
                 "table_p0_pct": round(100 * d["p0"].mean(), 2),
                 "gap_pp": round(100 * r["mean"], 2), "gap_se_pp": round(100 * r["se"], 2)}
    ag = dcl[dcl["agree"] == "agree"]
    ot = dcl[dcl["agree"] != "agree"]
    t["agree_minus_rest_pp"] = round(100 * (ag["y"].mean() - ot["y"].mean()), 2)
    bo[cls] = t
out["booster_by_consensus"] = bo


# walk-forward one-parameter shift: logit(p) = logit(p0) + beta * sig, beta fit on earlier seasons
def fit_beta(off, x, yy):
    b = 0.0
    for _ in range(25):
        p = 1 / (1 + np.exp(-(off + b * x)))
        g = ((p - yy) * x).sum()
        hs = (p * (1 - p) * x * x).sum() + 1e-9
        b -= g / hs
    return b


legs["off"] = np.log(legs["p0"].clip(1e-4, 1 - 1e-4) / (1 - legs["p0"].clip(1e-4, 1 - 1e-4)))
legs["p_adj"] = np.nan
betas = {}
for fam, dfam in legs.groupby("fam"):
    for S in sorted(dfam["s"].unique()):
        tr = dfam[dfam["s"] < S]
        te = dfam[dfam["s"] == S]
        if tr["s"].nunique() < 3:
            continue
        b = fit_beta(tr["off"].to_numpy(), tr["sig"].to_numpy(), tr["y"].to_numpy().astype(float))
        betas["%s_%d" % (fam, S)] = round(float(b), 3)
        legs.loc[te.index, "p_adj"] = 1 / (1 + np.exp(-(te["off"] + b * te["sig"])))
T = legs[legs["p_adj"].notna()].copy()
bs = {}
for cls, d in list(T.groupby("c")) + [("ALL_TC", T[T["fam"] == "TC"]), ("ALL_TF", T[T["fam"] == "TF"]),
                                       ("ALL_p0_ge_90", T[T["p0"] >= 0.90])]:
    b0 = (d["p0"] - d["y"]) ** 2
    b1 = (d["p_adj"] - d["y"]) ** 2
    r = clus(b1 - b0, d["ck"])
    bs[cls] = {"n": int(len(d)), "hit_pct": round(100 * d["y"].mean(), 2),
               "p0_pct": round(100 * d["p0"].mean(), 2), "p_adj_pct": round(100 * d["p_adj"].mean(), 2),
               "brier_p0": round(float(b0.mean()), 5), "brier_adj": round(float(b1.mean()), 5),
               "diff": r["mean"], "diff_se": r["se"], "z": r["z_vs0"]}
out["booster_shift_walk_forward"] = bs
out["booster_shift_betas"] = betas
# top-fifth of the signal among 90%+ table legs: does the gate lift the hit rate?
H = T[T["p0"] >= 0.90].copy()
if len(H):
    H["q"] = H.groupby(["s", "c"])["sig"].rank(pct=True)
    gate = {}
    for nm, d in (("top_fifth_signal", H[H["q"] > 0.8]), ("middle", H[(H["q"] > 0.2) & (H["q"] <= 0.8)]),
                  ("bottom_fifth_signal", H[H["q"] <= 0.2])):
        r = clus(d["y"] - d["p0"], d["ck"])
        gate[nm] = {"n": int(len(d)), "hit_pct": round(100 * d["y"].mean(), 2),
                    "p0_pct": round(100 * d["p0"].mean(), 2), "gap_pp": round(100 * r["mean"], 2),
                    "gap_se_pp": round(100 * r["se"], 2)}
    out["booster_gate_p0_ge_90"] = gate
json.dump(out, open(OUT + "out_nfl_%s.json" % MODE, "w"), indent=1)
print(json.dumps(out, indent=1)[:6000])
