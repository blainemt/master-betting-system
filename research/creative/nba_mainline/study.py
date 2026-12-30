"""Walk-forward NBA main-line selective study. No holdout rows."""
import pandas as pd, numpy as np, json
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

df = pd.read_parquet("research/creative/nba_mainline/prop_features.parquet")
df = df[df.n10.fillna(0) >= 5].copy()
df["is_home"] = (df.home_away.astype(str).str.lower()=="home").astype(int)
df["y_over"] = df.over_hit.astype(int)
df["mkt_logit"] = np.log(df.p_over.clip(0.02,0.98)/(1-df.p_over.clip(0.02,0.98)))
df["form_gap"] = (df.stat10 - df.line)
df["form_gap_sd"] = df.form_gap / df.stat_sd.replace(0, np.nan)
df["min_trend"] = df.min3 - df.min_ewm10
df["pace_sum"] = df.t_pace + df.ot_pace
df["move_toward_over"] = df.p_move  # positive = market moved toward over
for mk in ["player_points","player_rebounds","player_assists","player_threes"]:
    df["mk_"+mk] = (df.market==mk).astype(int)

feats = ["mkt_logit","form_gap","form_gap_sd","min_ewm10","min_trend","prev_min","vacated_min","opp_vacated_min",
         "crew_z","rest_days","travel_miles","tz_shift","b2b","rest_adv","t_pace","ot_pace","pace_sum",
         "t_net_rtg","ot_net_rtg","t_def_rtg","ot_def_rtg","starter_now","star","first_back","blowout_sens",
         "is_home","line_move_down","p_move","nbooks","strength",
         "mk_player_points","mk_player_rebounds","mk_player_assists","mk_player_threes"]
for c in feats:
    df[c] = pd.to_numeric(df[c], errors="coerce")

# walk forward by season: predict 2025 from 2024, predict 2026 from 2024-2025
preds = []
for test_season, train_seasons in [(2025,[2024]), (2026,[2024,2025])]:
    tr = df[df.season.isin(train_seasons)]
    te = df[df.season==test_season].copy()
    lr = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=0.3, max_iter=500))
    lr.fit(tr[feats], tr.y_over)
    te["p_lr"] = lr.predict_proba(te[feats])[:,1]
    gb = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, min_samples_leaf=80, l2_regularization=1.0)
    gb.fit(tr[feats], tr.y_over)
    te["p_gb"] = gb.predict_proba(te[feats])[:,1]
    preds.append(te)
oos = pd.concat(preds, ignore_index=True)
oos.to_parquet("research/creative/nba_mainline/oos_preds.parquet", index=False)

def side_acc(d, pcol):
    pick_over = d[pcol] >= 0.5
    hit = np.where(pick_over, d.over_hit, ~d.over_hit)
    return hit

oos["hit_fav"] = oos.fav_hit.astype(bool)
oos["hit_lr"] = side_acc(oos, "p_lr")
oos["hit_gb"] = side_acc(oos, "p_gb")
# blend
oos["p_bl"] = 0.5*oos.p_lr + 0.5*oos.p_gb
oos["hit_bl"] = side_acc(oos, "p_bl")
# agree: model and favorite same side
oos["agree_gb"] = (oos.p_gb >= 0.5) == oos.fav_over
oos["agree_lr"] = (oos.p_lr >= 0.5) == oos.fav_over

print("OOS seasons", oos.season.value_counts().to_dict(), "n", len(oos))
for c in ["hit_fav","hit_lr","hit_gb","hit_bl"]:
    print(c, round(oos[c].mean(),4), {int(s): round(g[c].mean(),4) for s,g in oos.groupby("season")})

def curve(d, score, hit, label):
    d = d.copy()
    d["pr"] = d[score].rank(ascending=False, pct=True)
    rows=[]
    for cov in [0.05,0.10,0.15,0.25,0.35,0.50,0.75,1.0]:
        sub = d[d.pr <= cov]
        by = {int(s): round(float(g[hit].mean()),4) for s,g in sub.groupby("season")}
        rows.append(dict(rule=label, coverage=cov, n=int(len(sub)), acc=round(float(sub[hit].mean()),4), by_season=by))
    return rows

rows=[]
rows += curve(oos, "strength", "hit_fav", "market_fav_by_strength")
oos["conf_gb"] = (oos.p_gb-0.5).abs()
oos["conf_lr"] = (oos.p_lr-0.5).abs()
oos["conf_bl"] = (oos.p_bl-0.5).abs()
rows += curve(oos, "conf_gb", "hit_gb", "gb_side_by_conf")
rows += curve(oos, "conf_lr", "hit_lr", "lr_side_by_conf")
rows += curve(oos, "conf_bl", "hit_bl", "blend_side_by_conf")

# selective favorite only when model agrees; rank by model confidence
ag = oos[oos.agree_gb].copy()
rows += curve(ag, "conf_gb", "hit_fav", "fav_when_gb_agrees_ranked_by_gb")
# rank agreement subset by market strength
rows += curve(ag, "strength", "hit_fav", "fav_when_gb_agrees_ranked_by_strength")

out = pd.DataFrame(rows)
print(out.to_string(index=False))
out.to_json("research/creative/nba_mainline/coverage_curves.json", orient="records", indent=1)
