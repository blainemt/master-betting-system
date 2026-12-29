#!/usr/bin/env python3
"""Exploration 2: historical fits (3 seasons Q1, 1 season 1H) + Kalshi join."""
import glob
import json
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/workspace/master-betting"
ET = ZoneInfo("America/New_York")

pq = pd.read_pickle(f"{ROOT}/data/nba_1q/player_q1.pkl")
q1 = (pq[pq["valid_game"]]
      .groupby(["game_id", "team"], as_index=False)["points"].sum()
      .rename(columns={"points": "q1_team"}))
q1["game_id"] = q1["game_id"].astype(str)
print("q1 team rows", len(q1), "games", q1["game_id"].nunique())

espn = pd.read_csv(f"{ROOT}/research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv")
espn["event_id"] = espn["event_id"].astype(str)
# team level join: two rows per game (home, away)
h = espn[["season", "event_id", "game_date", "home_team", "away_team", "home_spread", "total"]].copy()
rows = []
for r in h.itertuples(index=False):
    hs = float(r.home_spread)
    tot = float(r.total)
    rows.append((r.season, r.event_id, r.home_team, (tot - hs) / 2.0))
    rows.append((r.season, r.event_id, r.away_team, (tot + hs) / 2.0))
fg = pd.DataFrame(rows, columns=["season", "event_id", "team", "fg_team_total"])
m = q1.merge(fg, left_on=["game_id", "team"], right_on=["event_id", "team"], how="inner")
m = m.dropna(subset=["fg_team_total","q1_team"]).copy()
print("Q1 team joined espn:", len(m), "seasons", m["season"].value_counts().to_dict())
for season, g in list(m.groupby("season")) + [("ALL", m)]:
    x = g["fg_team_total"].to_numpy(float)
    y = g["q1_team"].to_numpy(float)
    b, a = np.polyfit(x, y, 1)
    res = y - (a + b * x)
    r0 = y - 0.25 * x
    print(f"Q1-team {season}: n={len(y)} a={a:.3f} b={b:.3f} sigma={res.std(ddof=1):.3f} "
          f"fixed025 bias={r0.mean():.3f} sigma={r0.std(ddof=1):.3f} share={y.mean()/x.mean():.3f}")

# game total Q1 model (3 seasons)
gq1 = q1.groupby("game_id", as_index=False)["q1_team"].sum().rename(columns={"q1_team": "q1_game"})
e = espn.merge(gq1, left_on="event_id", right_on="game_id", how="inner").dropna(subset=["total","q1_game"]).copy()
for season, g in list(e.groupby("season")) + [("ALL", e)]:
    x = g["total"].astype(float).to_numpy()
    y = g["q1_game"].to_numpy(float)
    b, a = np.polyfit(x, y, 1)
    res = y - (a + b * x)
    r0 = y - 0.25 * x
    print(f"Q1-game {season}: n={len(y)} a={a:.3f} b={b:.3f} sigma={res.std(ddof=1):.3f} "
          f"fixed025 bias={r0.mean():.3f} sigma={r0.std(ddof=1):.3f} share={y.mean()/x.mean():.3f}")

# ---------------- Kalshi period panel join to consensus lines ----------------
sys.path.insert(0, f"{ROOT}/research/freebuff_runs/master_audit_work")
import period_loader as PL
df = PL.load_period_panel()
df = df[(df["sport"] == "NBA") & (df["et_date"] <= "2026-12-26") &
        (~df["et_date"].isin(["2026-11-28", "2026-11-29"]))].copy()
df = df[df["spread"] <= 0.05].copy()
print("NBA period rows", len(df), "dates", df["et_date"].min(), df["et_date"].max(), df["et_date"].nunique())

# event -> teams from any rows with team
ev_teams = (df[df["team"].notna() & (df["team"] != "TIE")]
            .groupby("event")["team"].apply(lambda s: tuple(sorted(set(s)))).to_dict())
print("events with 2 teams:", sum(1 for v in ev_teams.values() if len(v) == 2), "of", len(ev_teams))
game_meta = df[["event", "game_key", "et_date"]].drop_duplicates().copy()
game_meta["teams"] = game_meta["event"].map(ev_teams)
print("game_meta", len(game_meta), "sample", game_meta.head(3).to_dict("records"))

cg = pd.read_parquet(f"{ROOT}/research/freebuff_runs/matchup_rating_work/consensus_games.parquet")
cg = cg[cg["sport"] == "NBA"].copy()
cg["pair"] = [tuple(sorted((h, a))) for h, a in zip(cg["home_code"], cg["away_code"])]
cgw = cg[(cg["et_date"] >= "2026-11-06") & (cg["et_date"] <= "2026-12-26")].copy()
print("consensus window", len(cgw), "duplicate date-pair", cgw.duplicated(["et_date", "pair"]).sum())
gm = game_meta.copy()
gm["pair"] = gm["teams"]
mj = gm.merge(cgw[["et_date", "pair", "home_code", "away_code", "close_total", "close_home_spread",
                    "open_total", "open_home_spread"]], on=["et_date", "pair"], how="left")
print("Kalshi games joined consensus:", len(mj), "matched", mj["close_total"].notna().sum(),
      "unmatched sample", mj[mj["close_total"].isna()][["et_date", "game_key", "teams"]].head(5).to_dict("records"))

# which markets have rows
print(df.groupby(["period", "mtype"]).size().to_string())

# quick 1H model applied
# fit 1H team model on summary_slim 2025-26
rows = []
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
            rows.append(dict(et_date=et, gid=d.get("id"), abbr=str(c.get("abbr")).upper(),
                             home=1 if c.get("homeAway") == "home" else 0,
                             q1=vals[0], h1=sum(vals[:2])))
slim = pd.DataFrame(rows)
slim = slim[(slim["et_date"] >= "2025-10-01") & (slim["et_date"] <= "2026-04-30")]
smap = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
slim["code"] = slim["abbr"].map(lambda x: smap.get(x, x))
slim = slim[slim["code"].isin(set(cg["home_code"]) | set(cg["away_code"]))]
pairs = []
for gid, g in slim.groupby("gid"):
    if len(g) != 2:
        continue
    hh = g[g["home"] == 1]; aa = g[g["home"] == 0]
    if len(hh) == 1 and len(aa) == 1:
        pairs.append(dict(gid=gid, et_date=hh.iloc[0]["et_date"], home_code=hh.iloc[0]["code"],
                          away_code=aa.iloc[0]["code"]))
pg = pd.DataFrame(pairs)
m2 = slim.merge(pg[["gid", "home_code", "away_code"]], on="gid", how="inner")
m2 = m2.merge(cg[cg["et_date"] >= "2025-10-01"][["et_date", "home_code", "away_code",
                                                 "close_total", "close_home_spread"]],
              on=["et_date", "home_code", "away_code"], how="left")
m2 = m2[m2["close_total"].notna()].copy()
m2["fg_team_total"] = np.where(m2["code"] == m2["home_code"],
                                (m2["close_total"] - m2["close_home_spread"]) / 2,
                                (m2["close_total"] + m2["close_home_spread"]) / 2)
xh = m2["fg_team_total"].to_numpy(float); yh = m2["h1"].to_numpy(float)
b_h, a_h = np.polyfit(xh, yh, 1)
sig_h = (yh - (a_h + b_h * xh)).std(ddof=1)
print(f"1H model: a={a_h:.3f} b={b_h:.3f} sigma={sig_h:.3f}")

xq = m["fg_team_total"].to_numpy(float); yq = m["q1_team"].to_numpy(float)
b_q, a_q = np.polyfit(xq, yq, 1)
sig_q = (yq - (a_q + b_q * xq)).std(ddof=1)
print(f"Q1 model 3seasons: a={a_q:.3f} b={b_q:.3f} sigma={sig_q:.3f}")
