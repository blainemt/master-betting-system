#!/usr/bin/env python3
"""NCAAB main-line totals and spreads with opponent-adjusted tempo, efficiency and Four Factors.
Walk-forward by season. Holdout (game_day >= 2026-12-28) is not in history_features.
"""
import json
import numpy as np, pandas as pd
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from scipy.stats import binomtest

G = pd.read_parquet("research/creative/ncaab_dial/history_features.parquet")
R = pd.read_parquet("research/creative/ncaab_dial/adj_ratings_pit.parquet")
G["game_day"] = pd.to_datetime(G.game_day)
R["game_date"] = pd.to_datetime(R.game_date)
G = G[G.game_day < "2026-12-28"].copy()
G["home_id"] = G.home_id.astype(str)
G["away_id"] = G.away_id.astype(str)
R["team_id"] = R.team_id.astype(str)

cols = ["adj_oe","adj_de","adj_em","adj_tempo","tempo","efg","to_rate","or_rate","ftr","n"]
rh = R[["season","game_date","team_id"]+cols].rename(columns={c: "h_"+c for c in cols} | {"game_date":"game_day","team_id":"home_id"})
ra = R[["season","game_date","team_id"]+cols].rename(columns={c: "a_"+c for c in cols} | {"game_date":"game_day","team_id":"away_id"})
G = G.merge(rh, on=["season","game_day","home_id"], how="left").merge(ra, on=["season","game_day","away_id"], how="left")

# expected possessions and points from adjusted tempo and efficiency
G["exp_tempo"] = (G.h_adj_tempo + G.a_adj_tempo) / 2
G["tempo_mismatch"] = (G.h_adj_tempo - G.a_adj_tempo).abs()
G["exp_home_pts"] = G.exp_tempo * (G.h_adj_oe + G.a_adj_de) / 2 / 100
G["exp_away_pts"] = G.exp_tempo * (G.a_adj_oe + G.h_adj_de) / 2 / 100
G["exp_total"] = G.exp_home_pts + G.exp_away_pts
G["exp_margin"] = G.exp_home_pts - G.exp_away_pts
G["efg_sum"] = G.h_efg + G.a_efg
G["to_sum"] = G.h_to_rate + G.a_to_rate
G["or_sum"] = G.h_or_rate + G.a_or_rate
G["ftr_sum"] = G.h_ftr + G.a_ftr
G["min_prior"] = G[["h_n","a_n"]].min(axis=1)

T = G[G.total.notna() & G.total_pts.notna() & (G.total>=100) & (G.total<=200) & (G.min_prior>=6)].copy()
T["edge_total"] = T.exp_total - T.total
print("totals games", len(T), "seasons", sorted(T.season.unique().tolist()), "rating match", round(T.h_adj_oe.notna().mean(),3))

feat_sets = {
    "adj_tempo_eff": ["exp_total","tempo_mismatch","exp_tempo"],
    "tempo_mismatch": ["tempo_mismatch","exp_tempo"],
    "four_factors": ["efg_sum","to_sum","or_sum","ftr_sum"],
    "adj_all": ["exp_total","tempo_mismatch","exp_tempo","efg_sum","to_sum","or_sum","ftr_sum","h_adj_em","a_adj_em"],
}

def wf_predict(df, target, feats, base):
    out = []
    seasons = sorted(df.season.unique())
    for s in seasons:
        tr = df[df.season < s]
        te = df[df.season == s].copy()
        if len(tr) < 500 or te.empty:
            continue
        cols = base + feats
        pipe = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=20))
        pipe.fit(tr[cols], tr[target])
        te["pred"] = pipe.predict(te[cols])
        out.append(te)
    return pd.concat(out, ignore_index=True) if out else df.iloc[0:0]

def coverage_curve(df, score, hit, label):
    d = df.copy()
    d["_score"] = score
    d["_hit"] = hit
    d = d[np.isfinite(d._score)]
    d["pr"] = d._score.rank(ascending=False, pct=True)
    rows = []
    for cov in [0.05,0.10,0.25,0.35,0.50,1.0]:
        sub = d[d.pr <= cov]
        by = {int(s): round(float(g._hit.mean()),4) for s,g in sub.groupby("season")}
        rows.append(dict(rule=label, coverage=cov, n=int(len(sub)), acc=round(float(sub._hit.mean()),4), by_season=by))
    return rows

rows = []
# raw formula side, no fitting
nopush = T[T.total_pts != T.total].copy()
formula_hit = np.where(nopush.exp_total > nopush.total, nopush.total_pts > nopush.total, nopush.total_pts < nopush.total)
rows += coverage_curve(nopush, nopush.edge_total.abs(), formula_hit, "totals_adj_formula_gap")

preds = {}
for name, feats in feat_sets.items():
    P = wf_predict(T, "total_pts", feats, ["total"])
    P = P[P.total_pts != P.total].copy()
    hit = np.where(P.pred > P.total, P.total_pts > P.total, P.total_pts < P.total)
    preds[name] = P
    rows += coverage_curve(P, (P.pred - P.total).abs(), hit, "totals_"+name)
    print(name, "n", len(P), "all-coverage side acc", round(float(np.mean(hit)),4))

# spreads
S = G[G.home_spread.notna() & G.margin_home.notna() & (G.min_prior>=6)].copy()
# home_spread negative when home favored; expected home margin = -home_spread
S["mkt_margin"] = -S.home_spread
S = S[S.margin_home != S.mkt_margin].copy()
print("spread games", len(S))
S["edge_margin"] = S.exp_margin - S.mkt_margin
spread_hit = np.where(S.exp_margin > S.mkt_margin, S.margin_home > S.mkt_margin, S.margin_home < S.mkt_margin)
rows += coverage_curve(S, S.edge_margin.abs(), spread_hit, "spread_adj_formula_gap")
# market favorite selective baseline: favorite covers? Main spread side is favorite.
fav_home = S.mkt_margin > 0
fav_hit = np.where(fav_home, S.margin_home > S.mkt_margin, S.margin_home < S.mkt_margin)
# if spread 0, skip
nz = S.mkt_margin != 0
rows += coverage_curve(S[nz], S.loc[nz, "mkt_margin"].abs(), fav_hit[nz], "spread_market_favorite_strength")

Ps = wf_predict(S, "margin_home", ["exp_margin","h_adj_em","a_adj_em","tempo_mismatch"], ["mkt_margin"])
Ps = Ps[Ps.margin_home != Ps.mkt_margin].copy()
hit = np.where(Ps.pred > Ps.mkt_margin, Ps.margin_home > Ps.mkt_margin, Ps.margin_home < Ps.mkt_margin)
rows += coverage_curve(Ps, (Ps.pred - Ps.mkt_margin).abs(), hit, "spread_adj_model_gap")
print("spread model n", len(Ps), "acc", round(float(np.mean(hit)),4))

out = pd.DataFrame(rows)
pd.set_option("display.width", 200)
pd.set_option("display.max_colwidth", 120)
print(out.to_string(index=False))
out.to_json("research/creative/ncaab_dial/totals_adj_coverage.json", orient="records", indent=1)
