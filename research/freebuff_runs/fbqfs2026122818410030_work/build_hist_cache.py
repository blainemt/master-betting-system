#!/usr/bin/env python3
"""Build compact historical full-game-line-anchored 1Q/1H models (cache)."""
import glob, json
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
WORK = f"{ROOT}/research/freebuff_runs/fbqfs2026122818410030_work"
ET = ZoneInfo("America/New_York")

def fit_pack(name, F, Y, meta):
    F = np.asarray(F, float); Y = np.asarray(Y, float)
    ok = np.isfinite(F) & np.isfinite(Y)
    F, Y = F[ok], Y[ok]
    b, a = np.polyfit(F, Y, 1)
    res = Y - (a + b * F)
    sig = float(res.std(ddof=1))
    # fixed t-share model
    share = meta["share"]
    res0 = Y - share * F
    # empirical residual quantile grid for interpolation
    grid = np.linspace(0.001, 0.999, 999)
    q = np.quantile(res, grid)
    # Student-t fit
    from scipy import stats
    try:
        df_, loc_, scale_ = stats.t.fit(res)
        tfit = dict(df=float(df_), loc=float(loc_), scale=float(scale_))
    except Exception:
        tfit = None
    return dict(name=name, n=int(len(Y)), a=float(a), b=float(b), sigma=sig,
                share_fixed=share, fixed_bias=float(res0.mean()), fixed_sigma=float(res0.std(ddof=1)),
                mean_F=float(F.mean()), mean_Y=float(Y.mean()), ratio=float(Y.mean() / F.mean()),
                r2=float(1.0 - res.var(ddof=1) / Y.var(ddof=1)),
                meta=meta, tfit=tfit,
                res_q_grid=q.tolist(), res_q_probs=grid.tolist())

out = {}

# ---- 1Q team (3 seasons, player_q1 + ESPN lines) ----
pq = pd.read_pickle(f"{ROOT}/data/nba_1q/player_q1.pkl")
q1 = (pq[pq["valid_game"]].groupby(["game_id", "team"], as_index=False)["points"].sum()
      .rename(columns={"points": "q1_team"}))
q1["game_id"] = q1["game_id"].astype(str)
espn = pd.read_csv(f"{ROOT}/research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv")
espn["event_id"] = espn["event_id"].astype(str)
rows = []
for r in espn.itertuples(index=False):
    hs, tot = float(r.home_spread), float(r.total)
    rows.append((r.season, r.event_id, r.home_team, (tot - hs) / 2.0))
    rows.append((r.season, r.event_id, r.away_team, (tot + hs) / 2.0))
fg = pd.DataFrame(rows, columns=["season", "event_id", "team", "fg_team_total"])
m = q1.merge(fg, left_on=["game_id", "team"], right_on=["event_id", "team"], how="inner").dropna()
out["q1_team"] = fit_pack("q1_team", m["fg_team_total"], m["q1_team"],
                          dict(seasons=sorted(m["season"].unique().tolist()),
                               n_games=int(m["game_id"].nunique()), share=0.25,
                               source="player_q1 valid_game points sum x ESPN/DK close lines"))
print("q1_team", out["q1_team"]["n"], out["q1_team"]["a"], out["q1_team"]["b"], out["q1_team"]["sigma"])

# ---- 1Q game total (3 seasons) ----
gq1 = q1.groupby("game_id", as_index=False)["q1_team"].sum().rename(columns={"q1_team": "q1_game"})
e = espn.merge(gq1, left_on="event_id", right_on="game_id", how="inner").dropna(subset=["total", "q1_game"])
out["q1_game"] = fit_pack("q1_game", e["total"].astype(float), e["q1_game"],
                          dict(seasons=sorted(e["season"].unique().tolist()),
                               n_games=int(len(e)), share=0.25,
                               source="player_q1 team sums x ESPN/DK close total"))
print("q1_game", out["q1_game"]["n"], out["q1_game"]["a"], out["q1_game"]["b"], out["q1_game"]["sigma"])

# ---- 1H team (2025-26 only, summary_slim linescores x consensus close lines) ----
cg = pd.read_parquet(f"{ROOT}/research/freebuff_runs/matchup_rating_work/consensus_games.parquet")
cg = cg[cg["sport"] == "NBA"].copy()
srows = []
for f in glob.glob(f"{ROOT}/data/nba_factors/summary_slim/*.json"):
    d = json.load(open(f))
    date = d.get("date")
    if not date:
        continue
    et = pd.to_datetime(date, utc=True).tz_convert(ET).strftime("%Y-%m-%d")
    cs = d.get("competitors", [])
    if len(cs) != 2:
        continue
    for c in cs:
        vals = []
        for v in (c.get("linescores") or []):
            try:
                vals.append(float(v.get("displayValue")))
            except Exception:
                pass
        if len(vals) >= 2:
            srows.append(dict(et_date=et, gid=d.get("id"), abbr=str(c.get("abbr")).upper(),
                              home=1 if c.get("homeAway") == "home" else 0,
                              q1=vals[0], h1=sum(vals[:2])))
slim = pd.DataFrame(srows)
slim = slim[(slim["et_date"] >= "2025-10-01") & (slim["et_date"] <= "2026-04-30")]
smap = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
slim["code"] = slim["abbr"].map(lambda x: smap.get(x, x))
pairs = []
for gid, g in slim.groupby("gid"):
    if len(g) != 2:
        continue
    hh = g[g["home"] == 1]; aa = g[g["home"] == 0]
    if len(hh) == 1 and len(aa) == 1:
        pairs.append(dict(gid=gid, et_date=hh.iloc[0]["et_date"],
                          home_code=hh.iloc[0]["code"], away_code=aa.iloc[0]["code"]))
pg = pd.DataFrame(pairs)
m2 = slim.merge(pg.drop(columns=["et_date"]), on="gid", how="inner")
m2 = m2.merge(cg[cg["et_date"] >= "2025-10-01"][["et_date", "home_code", "away_code",
                                                 "close_total", "close_home_spread"]],
              on=["et_date", "home_code", "away_code"], how="left")
m2 = m2[m2["close_total"].notna()].copy()
m2["fg"] = np.where(m2["code"] == m2["home_code"],
                    (m2["close_total"] - m2["close_home_spread"]) / 2,
                    (m2["close_total"] + m2["close_home_spread"]) / 2)
out["h1_team"] = fit_pack("h1_team", m2["fg"], m2["h1"],
                          dict(seasons=["2025-26"], n_games=int(m2["gid"].nunique()), share=0.5,
                               source="summary_slim 2025-26 1H linescores x consensus close lines"))
print("h1_team", out["h1_team"]["n"], out["h1_team"]["a"], out["h1_team"]["b"], out["h1_team"]["sigma"])

# ---- 1H game total (2025-26) ----
g1 = m2.groupby("gid", as_index=False).agg(h1_game=("h1", "sum"),
                                           close_total=("close_total", "first"),
                                           fg_check=("fg", "sum"))
out["h1_game"] = fit_pack("h1_game", g1["close_total"], g1["h1_game"],
                          dict(seasons=["2025-26"], n_games=int(len(g1)), share=0.5,
                               source="summary_slim 2025-26 1H game totals x consensus close total"))
print("h1_game", out["h1_game"]["n"], out["h1_game"]["a"], out["h1_game"]["b"], out["h1_game"]["sigma"])

json.dump(out, open(f"{WORK}/hist_model_cache.json", "w"), indent=1)
print("wrote hist_model_cache.json")
