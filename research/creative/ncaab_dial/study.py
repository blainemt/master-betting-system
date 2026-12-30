#!/usr/bin/env python3
"""NCAAB multi-season validation and totals diagnosis. Research only. Holdout excluded."""
import json
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/creative/ncaab_dial"
G = pd.read_parquet(OUT / "history_games.parquet")
G = G[G.home_score.notna() & G.away_score.notna()].copy()
G["game_day"] = G.game_day.astype(str)
G = G.sort_values(["game_day", "game_id"]).reset_index(drop=True)

def wilson(h, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan, np.nan)
    p = h / n
    den = 1 + z*z/n
    c = (p + z*z/(2*n)) / den
    half = z*np.sqrt(p*(1-p)/n + z*z/(4*n*n)) / den
    return p, c-half, c+half

# ---------- team box / pace ----------
boxes = []
for s in list(range(2014, 2021)) + list(range(2023, 2028)):
    p = ROOT / f"data/lake/sport=ncaab/table=player_box/season={s}/part.parquet"
    if not p.exists():
        continue
    b = pd.read_parquet(p, columns=["game_id","team_id","field_goals_attempted","free_throws_attempted",
                                    "offensive_rebounds","turnovers","points"])
    a = b.groupby(["game_id","team_id"], as_index=False).sum(numeric_only=True)
    a["season"] = s
    a["poss"] = a.field_goals_attempted - a.offensive_rebounds + a.turnovers + 0.44*a.free_throws_attempted
    boxes.append(a)
B = pd.concat(boxes, ignore_index=True)
B["game_id"] = B.game_id.astype("int64")
B["team_id"] = pd.to_numeric(B.team_id, errors="coerce")

# map games to team box
gg = G[["game_id","season","game_day","home_id","away_id","home_score","away_score","neutral",
        "venue_id","venue_state","home_conf","away_conf","start_utc"]].copy()
home = B.rename(columns={"team_id":"home_id","poss":"home_poss","points":"home_pts_box"})
away = B.rename(columns={"team_id":"away_id","poss":"away_poss","points":"away_pts_box"})
gg["home_id"] = pd.to_numeric(gg.home_id, errors="coerce")
gg["away_id"] = pd.to_numeric(gg.away_id, errors="coerce")
gg = gg.merge(home[["game_id","home_id","home_poss"]], on=["game_id","home_id"], how="left")
gg = gg.merge(away[["game_id","away_id","away_poss"]], on=["game_id","away_id"], how="left")
gg["poss"] = gg[["home_poss","away_poss"]].mean(axis=1)

# long team-game rows
def side_rows(df, home=True):
    if home:
        return pd.DataFrame(dict(game_id=df.game_id, season=df.season, game_day=df.game_day,
            team=df.home_id, opp=df.away_id, pts=df.home_score, opp_pts=df.away_score,
            poss=df.poss, home=1, neutral=df.neutral, venue_id=df.venue_id, conf=df.home_conf,
            opp_conf=df.away_conf))
    return pd.DataFrame(dict(game_id=df.game_id, season=df.season, game_day=df.game_day,
        team=df.away_id, opp=df.home_id, pts=df.away_score, opp_pts=df.home_score,
        poss=df.poss, home=0, neutral=df.neutral, venue_id=df.venue_id, conf=df.away_conf,
        opp_conf=df.home_conf))
T = pd.concat([side_rows(gg, True), side_rows(gg, False)], ignore_index=True)
T["team"] = pd.to_numeric(T.team, errors="coerce")
T = T.sort_values(["team","game_day","game_id"])
T["off"] = T.pts / T.poss.replace(0, np.nan)
T["deff"] = T.opp_pts / T.poss.replace(0, np.nan)

# prior means within season, expanding, shifted
def prior_mean(s):
    return s.shift(1).expanding(min_periods=3).mean()
T["pace_prior"] = T.groupby(["season","team"])["poss"].transform(prior_mean)
T["off_prior"] = T.groupby(["season","team"])["off"].transform(prior_mean)
T["def_prior"] = T.groupby(["season","team"])["deff"].transform(prior_mean)
T["prev_day"] = T.groupby(["season","team"])["game_day"].shift(1)
T["rest"] = (pd.to_datetime(T.game_day) - pd.to_datetime(T.prev_day)).dt.days
T["games_prior"] = T.groupby(["season","team"]).cumcount()

# home venue: modal venue when team is home and not neutral
hv = gg[(gg.neutral == False) & gg.venue_id.notna()]
home_venue = hv.groupby("home_id").venue_id.agg(lambda s: s.value_counts().index[0])
home_state = hv.groupby("home_id").venue_state.agg(lambda s: s.dropna().value_counts().index[0] if s.notna().any() else np.nan)

feat = T.pivot_table(index="game_id", columns="home", values=["pace_prior","off_prior","def_prior","rest","games_prior"], aggfunc="first")
feat.columns = [f"{a}_{'home' if b==1 else 'away'}" for a,b in feat.columns]
feat = feat.reset_index()
G = G.merge(feat, on="game_id", how="left")
G["home_venue"] = G.home_id.map(home_venue)
G["away_home_venue"] = G.away_id.map(home_venue)
G["away_travel"] = ((G.venue_id.notna()) & (G.away_home_venue.notna()) & (G.venue_id != G.away_home_venue)).astype(float)
G["home_travel"] = ((G.neutral == True) & G.venue_id.notna() & G.home_venue.notna() & (G.venue_id != G.home_venue)).astype(float)
G["conf_game"] = (G.home_conf.notna() & (G.home_conf == G.away_conf)).astype(float)
G["pace_gap"] = (G.pace_prior_home - G.pace_prior_away).abs()
G["pace_sum"] = G.pace_prior_home + G.pace_prior_away
G["rest_min"] = G[["rest_home","rest_away"]].min(axis=1)
G["eff_sum"] = G.off_prior_home + G.off_prior_away  # scoring environment proxy

G.to_parquet(OUT / "history_features.parquet", index=False)
print("features", len(G), "pace", round(G.pace_sum.notna().mean(),3), "rest", round(G.rest_min.notna().mean(),3))

# ---------- probability from prior-season residuals ----------
def resid_bank(df, kind):
    bank = {}
    seasons = sorted(df.season.unique())
    for s in seasons:
        prev = df[df.season < s]
        if kind == "margin":
            r = (prev.margin_home + prev.home_spread).dropna().to_numpy()
        elif kind == "total":
            r = (prev.total_pts - prev.total).dropna().to_numpy()
        else:
            r = ((prev.home_h1 - prev.away_h1) - 0.555*(-prev.home_spread)).dropna().to_numpy()
        bank[s] = r
    return bank

def p_gt(resid, thresh):
    if resid is None or len(resid) < 200:
        return np.nan
    return float(np.mean(resid > thresh))

# ---------- selective spread ----------
STRIKES = np.arange(1.5, 45.5, 1.0)

def selective(df, half=False, coverage=0.35, label="spread"):
    bank = resid_bank(df, "h1" if half else "margin")
    rows = []
    use = df[df.home_spread.notna()].copy()
    if half:
        use = use[use.home_h1.notna() & use.away_h1.notna()]
    for r in use.itertuples():
        resid = bank.get(r.season)
        if resid is None or len(resid) < 200:
            continue
        exp_home = -r.home_spread
        if half:
            exp_home = 0.555 * exp_home
            mh = r.home_h1 - r.away_h1
        else:
            mh = r.margin_home
        for team_home in (True, False):
            exp = exp_home if team_home else -exp_home
            margin = mh if team_home else -mh
            ps = []
            for k in STRIKES:
                # P(team margin > k) = P(resid > k - exp)
                ps.append(p_gt(resid, k - exp))
            ps = np.array(ps)
            j = int(np.argmin(np.abs(ps - 0.5)))
            p = float(ps[j]); k = float(STRIKES[j])
            fav_no = p < 0.5
            yes_win = margin > k
            hit = (not yes_win) if fav_no else yes_win
            rows.append(dict(season=int(r.season), game_id=int(r.game_id), team_home=team_home,
                             k=k, p_yes=p, strength=abs(p-0.5), fav_no=fav_no, hit=int(bool(hit)),
                             main_is_small=k <= 3.5))
    R = pd.DataFrame(rows)
    if R.empty:
        return R, {}
    # top coverage by strength, threshold from the pooled sample (descriptive) and also frozen threshold
    thr_cov = R.strength.quantile(1-coverage)
    out = {}
    for name, sel in [("all", R), (f"top_{int(coverage*100)}", R[R.strength >= thr_cov - 1e-12])]:
        p, lo, hi = wilson(sel.hit.sum(), len(sel))
        out[name] = dict(n=int(len(sel)), acc=None if p!=p else round(p,4), lo=round(lo,4), hi=round(hi,4),
                         thr=round(float(thr_cov),4) if name!="all" else None,
                         no_share=round(float(sel.fav_no.mean()),3))
    by = []
    sel = R[R.strength >= thr_cov - 1e-12]
    for s, d in sel.groupby("season"):
        p, lo, hi = wilson(d.hit.sum(), len(d))
        by.append(dict(season=int(s), n=int(len(d)), acc=round(p,4), lo=round(lo,4), hi=round(hi,4)))
    out["by_season"] = by
    # frozen Dec thresholds from Kalshi study: spread strength>=0.135, 1H>=0.09
    frozen = 0.135 if not half else 0.09
    sel2 = R[R.strength >= frozen]
    p, lo, hi = wilson(sel2.hit.sum(), len(sel2))
    out["frozen_thr"] = dict(thr=frozen, n=int(len(sel2)), acc=round(p,4) if len(sel2) else None,
                             lo=round(lo,4), hi=round(hi,4), coverage=round(len(sel2)/len(R),3))
    R.to_parquet(OUT / f"selective_{label}.parquet", index=False)
    return R, out

_, spread_sel = selective(G, half=False, coverage=0.35, label="spread")
_, h1_sel = selective(G, half=True, coverage=0.50, label="1h_spread")
print("SPREAD", json.dumps(spread_sel, indent=1))
print("1H", json.dumps(h1_sel, indent=1))
json.dump(dict(spread=spread_sel, h1=h1_sel), open(OUT/"selective_multiseason.json","w"), indent=1)
