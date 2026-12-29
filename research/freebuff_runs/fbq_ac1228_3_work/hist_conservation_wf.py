"""FBQ-AC1228-3 (CoS-058 team-points conservation lock) -- multi-season walk-forward.

Runs on Agent37 (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR). Research only.

Pipeline
1. Player-game panel (nba_q1_player, 2023-24..2025-26 + 2026-27 early season), ESPN game ids.
   Pre-game features use shift(1) only (no same-game leakage).
2. Team implied points from ESPN pregame total + home spread (ET slate dates via start_utc):
     home_implied = (total - home_spread)/2 ; away_implied = (total + home_spread)/2
3. Scratch / minutes-cap event: a player in the team's PREVIOUS game rotation (min >= 15) who is
   absent or min == 0 in this game. Trigger = >=1 such player who was top-usage (prior min >= 24).
   Active set = previous rotation minus scratched.
4. Conservation projection: mu_j = shrunk prior points-per-minute x prior minutes (pre-game).
   mu*_j = mu_j * TI_team / sum_active(mu). (Points must sum to the team's implied total.)
5. Targets: over the book main line (fs_pts_players) -> y = 1{pts > line}.
   Price for YES = book over price 'po' (PROXY, not Kalshi); no-vig B1 = nv_over.
   Kalshi fee: ceil(0.07*p*(1-p)*100)/100 per contract (taker).
6. Models per fold (F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26):
   B1 (nv_over), NB count (mean mu*_j, moment-matched dispersion), LightGBM on conservation features.
7. Trade rules: YES on active players in trigger games when model_p - po >= delta, for delta grid.
   Game/date-clustered bootstrap 95% CI; BH across all looks.
"""
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "out"))
OUT.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(20261228)
PRIOR_RATE, PRIOR_MIN = 0.47, 60.0  # shrink pts/min toward league rate


def kfee(p):
    p = np.clip(p, 0.0001, 0.9999)
    return np.ceil(0.07 * p * (1 - p) * 100 - 1e-9) / 100


# ---------- 1. load ----------
q = pd.read_parquet(IN / "nba_q1_player.parquet")
q = q.rename(columns={"player_id": "pid", "game_id": "gid", "full_points": "pts", "full_minutes": "mins"})
q["gid"] = q["gid"].astype(str)
q["pid"] = q["pid"].astype(str)
q["team"] = q["team"].astype(str)
q["date"] = pd.to_datetime(q["date"])
q = q[q["valid_game"].astype(bool)].copy()
q = q.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
espn = pd.read_parquet(IN / "espn_game_lines.parquet")
espn["gid"] = espn["gid"].astype(str)
fs = pd.read_parquet(IN / "fs_pts_players.parquet")
fs["gid"] = fs["gid"].astype(str)
fs["pid"] = fs["pid"].astype(str)

# ---------- 2. pregame player features (shift(1)) ----------
g = q.groupby("pid")
q["prior_min"] = g["mins"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
q["prior_min_cum"] = g["mins"].transform(lambda s: s.shift(1).expanding().sum())
q["prior_pts_cum"] = g["pts"].transform(lambda s: s.shift(1).expanding().sum())
q["rate"] = (q["prior_pts_cum"] + PRIOR_RATE * PRIOR_MIN) / (q["prior_min_cum"] + PRIOR_MIN)
q["mu"] = q["rate"] * q["prior_min"]
q["q_nprior"] = g.cumcount()

# ---------- 3. team-game table with previous-game rotation ----------
tg = q.groupby(["gid", "team"], as_index=False).agg(date=("date", "first"), home=("home", "max"),
                                                    team_pts=("pts", "sum"), n=("pid", "size"))
tg = tg.sort_values(["team", "date", "gid"]).reset_index(drop=True)
tg["prev_gid"] = tg.groupby("team")["gid"].shift(1)

rot = q[q["mins"] >= 15][["gid", "team", "pid", "mu", "prior_min"]]
rot_map = {(gg, t): d for (gg, t), d in rot.groupby(["gid", "team"])}
cur = q[["gid", "team", "pid", "mins", "pts", "prior_min", "mu", "starter", "home"]]
cur_map = {(gg, t): d for (gg, t), d in cur.groupby(["gid", "team"])}

rows = []
for r in tg.itertuples(index=False):
    if not isinstance(r.prev_gid, str):
        continue
    prev = rot_map.get((r.prev_gid, r.team))
    if prev is None or len(prev) < 5:
        continue
    now = cur_map.get((r.gid, r.team))
    present = set() if now is None else set(now.loc[now["mins"] > 0, "pid"])
    scratched = prev[~prev["pid"].isin(present)]
    active = prev[prev["pid"].isin(present)]
    rows.append({
        "gid": r.gid, "team": r.team, "date": r.date, "home": r.home,
        "team_pts": r.team_pts,
        "n_prev_rot": len(prev), "n_scratch": len(scratched),
        "scratch_top": int((scratched["prior_min"] >= 24).sum()),
        "scratch_mu": float(scratched["mu"].sum()),
        "scratch_min": float(scratched["prior_min"].sum()),
        "active_min": float(active["prior_min"].sum()),
        "mu_full": float(prev["mu"].sum()),
        "mu_active": float(active["mu"].sum()),
        "active_pids": ",".join(active["pid"].tolist()),
        "active_actual": float(now.loc[now["pid"].isin(active["pid"]), "pts"].sum()) if now is not None else np.nan,
    })
team = pd.DataFrame(rows)

# attach ESPN implied points (ET slate via start_utc; join by gid)
team = team.merge(espn[["gid", "slate_date", "home_spread", "total", "season"]], on="gid", how="inner")
team["scratch_min"] = team["scratch_min"].fillna(0.0)
team["active_min"] = team["active_min"].clip(lower=1e-6)
team["TI"] = np.where(team["home"] == 1, (team["total"] - team["home_spread"]) / 2,
                      (team["total"] + team["home_spread"]) / 2)
team["gap_pre"] = team["TI"] - team["mu_full"]
team["gap_post"] = team["TI"] - team["mu_active"]
team["scale"] = team["TI"] / team["mu_active"].clip(lower=1e-6)
team["trigger"] = (team["scratch_top"] > 0).astype(int)
team["conserv_resid"] = team["team_pts"] - team["TI"]  # conservation check: realized team total vs implied
team.to_parquet(OUT / "team_game_conservation.parquet", index=False)

# ---------- 4. player-level test set: fs book-line subset ----------
f = fs.merge(q[["gid", "pid", "mu", "prior_min", "rate", "starter", "q_nprior"]], on=["gid", "pid"], how="left")
f = f.merge(team[["gid", "team", "TI", "gap_post", "scale", "trigger", "scratch_top", "mu_active", "scratch_min", "active_min",
                  "slate_date", "active_pids"]], on=["gid", "team"], how="left")
f = f[f["mu"].notna() & f["TI"].notna()].copy()
f["active_flag"] = f.apply(lambda r: str(r["pid"]) in str(r["active_pids"]).split(","), axis=1)
f = f[f["active_flag"]].copy()
f["mu_star"] = f["mu"] * f["scale"]
# minutes-reallocation branch: scratched minutes split pro-rata over active players' prior minutes
f["mu_min"] = f["rate"] * f["prior_min"] * (1 + f["scratch_min"] / f["active_min"])
f["y"] = (f["pts"] > f["line"]).astype(int)
f["p_b1"] = f["nv_over"]
f["price"] = f["po"]
f["fee"] = kfee(f["price"].values)
f["net_yes"] = np.where(f["y"] == 1, 1 - f["price"] - f["fee"], -(f["price"] + f["fee"]))
f["price_no"] = f["pu"]
f["fee_no"] = kfee(f["price_no"].values)
f["y_no"] = 1 - f["y"]
f["net_no"] = np.where(f["y_no"] == 1, 1 - f["price_no"] - f["fee_no"], -(f["price_no"] + f["fee_no"]))

# NB count model: mean mu_star, dispersion from train residuals (moment matching)
def nb_prob_over(mean, line, r):
    r = np.maximum(r, 1e-3)
    p = r / (r + mean)
    return 1 - stats.nbinom.cdf(np.floor(line), r, p)


def fit_r(df):
    res = df["pts"] - df["mu"]
    v = (res ** 2).mean()
    m = df["mu"].mean()
    excess = max(v - m, 1e-3)
    return max(m * m / excess, 0.5)


folds = [("F1", [2023], [2024]), ("F2", [2023, 2024], [2025])]  # train seasons -> test season (start years)
f["season_y"] = f["season"].str[:4].astype(int)  # season label start year: 2023-24 -> 2023

results = {}
pred_rows = []
try:
    import lightgbm as lgb
    HAVE_LGB = True
except Exception:
    HAVE_LGB = False

feat_cols = ["mu", "mu_star", "mu_min", "scale", "gap_post", "TI", "prior_min", "rate", "starter", "line", "nv_over",
             "scratch_top", "q_nprior"]
for name, tr_years, te_years in folds:
    tr = f[f["season_y"].isin(tr_years)].copy()
    te = f[f["season_y"].isin(te_years)].copy()
    if len(tr) < 200 or len(te) < 50:
        continue
    r = fit_r(tr)
    te["p_nb"] = nb_prob_over(te["mu_star"].values, te["line"].values, r)
    te["p_nb_raw"] = nb_prob_over(te["mu"].values, te["line"].values, r)
    te["p_min"] = nb_prob_over(te["mu_min"].values, te["line"].values, r)
    te["p_b1_no"] = 1 - te["nv_over"]
    te["p_lgb"] = np.nan
    if HAVE_LGB:
        m = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=8, min_child_samples=50,
                               subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1)
        m.fit(tr[feat_cols].values, tr["y"].values)
        te["p_lgb"] = m.predict_proba(te[feat_cols].values)[:, 1]
    te["fold"] = name
    pred_rows.append(te)

P = pd.concat(pred_rows, ignore_index=True)
P.to_parquet(OUT / "oos_predictions.parquet", index=False)

# ---------- 5. evaluation ----------
def summarize(df, p_col, label, delta=None, side="yes"):
    d = df.copy()
    if side == "no":
        d["y"], d["price"], d["fee"], d["net_yes"] = d["y_no"], d["price_no"], d["fee_no"], d["net_no"]
        pref = d["price_no"]
    else:
        pref = d["price"]
    if delta is not None:
        d = d[(d[p_col] - d["price"]) >= delta] if side == "yes" else d[(d[p_col] - d["price_no"]) >= delta]
    if len(d) == 0:
        return {"label": label, "n": 0}
    roi = d["net_yes"].sum() / (d["price"] + d["fee"]).sum()
    # game-cluster bootstrap
    games = d["gid"].unique()
    idx = {gg: d.index[d["gid"] == gg].values for gg in games}
    boots = []
    for _ in range(400):
        pick = RNG.choice(games, size=len(games), replace=True)
        ii = np.concatenate([idx[x] for x in pick])
        s = d.loc[ii, "net_yes"].sum() / (d.loc[ii, "price"] + d.loc[ii, "fee"]).sum()
        boots.append(s)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    t = roi / (np.std(boots) + 1e-12)
    return {"label": label, "n": int(len(d)), "n_games": int(len(games)), "n_dates": int(d["slate_date"].nunique()),
            "hit_rate": float(d["y"].mean()), "mean_price": float(d["price"].mean()),
            "fee_adj_roi_proxy": float(roi), "roi_ci95_game_cluster": [float(lo), float(hi)],
            "t_cluster": float(t), "ev_gap_hit_vs_price": float(d["y"].mean() - d["price"].mean())}


rules = []
MODELS = ["p_b1", "p_nb", "p_min", "p_lgb"]
for fold in P["fold"].unique():
    S = P[P["fold"] == fold]
    for model in MODELS:
        S2 = S.dropna(subset=[model]).copy()
        base = S2[S2["trigger"] == 1]
        for delta in [None, 0.00, 0.03, 0.05]:
            rules.append({**summarize(base, model, f"{fold}|trigger|{model}|YES|delta={delta}", delta),
                          "fold": fold, "model": model, "subset": "trigger", "side": "YES", "delta": delta})
        for gap in [2.0, 4.0]:
            sub = S2[(S2["trigger"] == 1) & (S2["gap_post"] >= gap)]
            rules.append({**summarize(sub, model, f"{fold}|trigger_gap>={gap}|{model}|YES|delta=0.03", 0.03),
                          "fold": fold, "model": model, "subset": f"gap>={gap}", "side": "YES", "delta": 0.03})
    # baselines / diagnostics (not promotion candidates)
    rules.append({**summarize(S2[S2["trigger"] == 0], "p_b1", f"{fold}|notrigger|p_b1|YES"),
                  "fold": fold, "model": "p_b1", "subset": "notrigger", "side": "YES", "delta": None})
    rules.append({**summarize(S2[S2["trigger"] == 1], "p_b1_no", f"{fold}|trigger|B1|NO (diagnostic)", None, side="no"),
                  "fold": fold, "model": "p_b1_no", "subset": "trigger", "side": "NO", "delta": None})
    rules.append({**summarize(S2, "p_b1_no", f"{fold}|all|B1|NO (diagnostic)", None, side="no"),
                  "fold": fold, "model": "p_b1_no", "subset": "all", "side": "NO", "delta": None})

# BH across looks (p from one-sided t on clustered bootstrap)
R = pd.DataFrame(rules)
R = R[R["n"] > 0].copy()
if len(R):
    R["p_two"] = 2 * stats.norm.sf(np.abs(R["t_cluster"]))
    m = len(R)
    ordr = np.argsort(R["p_two"].values)
    ps = R["p_two"].values[ordr]
    q_sorted = np.minimum.accumulate((ps * m / np.arange(1, m + 1))[::-1])[::-1]
    qv = np.empty(m)
    qv[ordr] = np.clip(q_sorted, 0, 1)
    R["bh_q"] = qv
R.to_csv(OUT / "rule_table.csv", index=False)

base_check = {
    "conservation": {
        "team_games": int(len(team)),
        "trigger_team_games": int(team["trigger"].sum()),
        "realized_team_minus_TI_mean_all": float(team["conserv_resid"].mean()),
        "realized_team_minus_TI_mean_trigger": float(team.loc[team["trigger"] == 1, "conserv_resid"].mean()),
        "realized_team_minus_TI_mean_notrigger": float(team.loc[team["trigger"] == 0, "conserv_resid"].mean()),
        "gap_post_mean_trigger": float(team.loc[team["trigger"] == 1, "gap_post"].mean()),
        "active_realized_minus_mu_active_trigger": float((team.loc[team["trigger"] == 1, "active_actual"]
                                                           - team.loc[team["trigger"] == 1, "mu_active"]).mean()),
        "active_realized_minus_mu_active_notrigger": float((team.loc[team["trigger"] == 0, "active_actual"]
                                                             - team.loc[team["trigger"] == 0, "mu_active"]).mean()),
    },
    "season_rows": team.groupby("season").size().to_dict(),
    "fs_book_rows_active": int(len(f)),
    "lightgbm": HAVE_LGB,
    "nb_dispersion_r_by_fold": {fo: float(fit_r(f[f["season_y"].isin(tr_y)])) for fo, tr_y, _ in folds},
}
(OUT / "summary.json").write_text(json.dumps(base_check, indent=1, default=str))
print(json.dumps(base_check, indent=1, default=str)[:3000])
R.to_csv(OUT / "rule_table.csv", index=False)
print(R[["label", "n", "hit_rate", "mean_price", "fee_adj_roi_proxy", "t_cluster", "bh_q"]].round(4).to_string()[:9000] if len(R) else "no rules")
