#!/usr/bin/env python3
"""FBQ-FS-20261229-0729-0062: fix pro spread book odds in our work copy of hist_games.parquet.

The 0038 prep attached consensus_games close_odds_home/away (moneyline) to spread rows for
NBA/NFL/NHL. This script replaces them with real consensus 'spreads' close_price odds
(real-vig American spread odds) matched by event_id, and recomputes de-vig p_fair_a.
NCAAB already uses closing_lines home_spread_odds/away_spread_odds (valid spread odds).
Writes only fbq_fs_20261229_0729_0062_work/inputs/hist_games.parquet (our own copy).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

FR = "/workspace/master-betting/research/freebuff_runs"
INP = FR + "/fbq_fs_20261229_0729_0062_work/inputs"
BASE = FR + "/matchup_rating_work/"


def am2prob(x):
    x = pd.to_numeric(x, errors="coerce")
    a = x.abs().astype(float)
    p = np.where(x > 0, 100.0 / (100.0 + a), a / (100.0 + a))
    return np.where(x.notna() & (x != 0), p, np.nan)


h = pd.read_parquet(INP + "/hist_games.parquet")
h["date_et"] = pd.to_datetime(h["date_et"]).dt.strftime("%Y-%m-%d")
mask_pro_sp = (h["market"] == "spread") & (h["league"].isin(["NBA", "NFL", "NHL"]))
print("before: pro spread rows", int(mask_pro_sp.sum()),
      "p_fair mean", round(float(h.loc[mask_pro_sp, "p_fair_a"].mean()), 4),
      "corr(p_fair,y_a)", round(float(h.loc[mask_pro_sp, ["p_fair_a", "y_a"]].dropna().corr().iloc[0, 1]), 4))

new_odds_a = h["book_odds_a"].astype(float).copy()
new_odds_b = h["book_odds_b"].astype(float).copy()
new_pfair = h["p_fair_a"].astype(float).copy()
new_line_check = pd.Series(np.nan, index=h.index)

for sport_l, sport_u in [("nba", "NBA"), ("nfl", "NFL"), ("nhl", "NHL")]:
    cs = pd.read_parquet(BASE + f"consensus_{sport_l}.parquet")
    sp = cs[cs["market"] == "spreads"].copy()
    # one row per event/outcome: home team and away team
    home_row = sp[sp["outcome"] == sp["home_team"]].drop_duplicates("event_id").set_index("event_id")
    away_row = sp[sp["outcome"] == sp["away_team"]].drop_duplicates("event_id").set_index("event_id")
    ev = home_row.index.union(away_row.index)
    odds_h = home_row["close_price"].reindex(ev)
    odds_a = away_row["close_price"].reindex(ev)
    pt_h = home_row["close_point"].reindex(ev)
    ph = am2prob(odds_h); pa = am2prob(odds_a)
    pfair = ph / (ph + pa)
    d = {"book_odds_a": odds_h, "book_odds_b": odds_a, "p_fair_a": pfair, "spread_close_point": pt_h}
    tbl = pd.DataFrame(d)
    idx = h.index[mask_pro_sp & (h["league"] == sport_u)]
    gids = h.loc[idx, "game_id"].astype(str)
    new_odds_a.loc[idx] = gids.map(tbl["book_odds_a"]).to_numpy()
    new_odds_b.loc[idx] = gids.map(tbl["book_odds_b"]).to_numpy()
    new_pfair.loc[idx] = gids.map(tbl["p_fair_a"]).to_numpy()
    new_line_check.loc[idx] = gids.map(tbl["spread_close_point"]).to_numpy()

h["book_odds_a"] = new_odds_a
h["book_odds_b"] = new_odds_b
h["p_fair_a"] = new_pfair
m = mask_pro_sp
print("after: pro spread rows", int(m.sum()), "matched odds", int(new_odds_a[m].notna().sum()),
      "p_fair mean", round(float(new_pfair[m].mean()), 4),
      "corr(p_fair,y_a)", round(float(h.loc[m, ["p_fair_a", "y_a"]].dropna().corr().iloc[0, 1]), 4))
# line sign consistency check: hist line = home spread; consensus home row close_point = home spread
okm = h.loc[m, "line"].notna() & new_line_check.loc[m].notna()
agree = float((pd.to_numeric(h.loc[m, "line"])[okm] == pd.to_numeric(new_line_check.loc[m])[okm]).mean())
print("line == consensus home close_point share:", round(agree, 4), "n", int(okm.sum()))
print("p_fair_a range after:", float(new_pfair[m].min()), float(new_pfair[m].max()))
h.to_parquet(INP + "/hist_games.parquet", index=False)
print("saved", INP + "/hist_games.parquet")
