#!/usr/bin/env python3
"""FBQ-FS-20261229-0729-0062 (other_research): lightweight input validation.

Reads compact derived inputs only (no SQLite, no DBs). Prints summaries only.
"""
from __future__ import annotations

import os
import numpy as np
import pandas as pd

FR = "/workspace/master-betting/research/freebuff_runs"
INP = FR + "/fbq_fs_20261229_0729_0062_work/inputs"

h = pd.read_parquet(INP + "/hist_games.parquet")
f3m = pd.read_parquet(INP + "/f3_main_games.parquet")
f3t = pd.read_parquet(INP + "/f3_tickers.parquet")
nm = pd.read_parquet(INP + "/f3_ncaab_games_map.parquet")
nc = pd.read_parquet(INP + "/f3_ncaab_code_map.parquet")

h["date_et"] = pd.to_datetime(h["date_et"]).dt.strftime("%Y-%m-%d")
print("HIST", h.shape, h["league"].value_counts().to_dict(), h["market"].value_counts().to_dict())
print("HIST max date", h["date_et"].max(), "synthetic_ask_check p_fair_a range", h.p_fair_a.min(), h.p_fair_a.max())

# ---- F3 main rows: merge NCAAB map and derive outcomes
f3m = f3m.copy()
f3m = f3m.merge(
    nm[["game_key", "game_id", "home_abbr", "away_abbr", "home_score", "away_score",
        "home_spread", "away_spread", "total", "home_spread_odds", "away_spread_odds",
        "over_odds", "under_odds"]],
    on="game_key", how="left", suffixes=("", "_map"),
)
code_abbr = nc.set_index(["game_key", "code"])["abbr"].to_dict()

# team keys on F3
home_key = np.where(f3m["sport"] == "NCAAB", f3m["home_abbr"], f3m["home_team"])
away_key = np.where(f3m["sport"] == "NCAAB", f3m["away_abbr"], f3m["away_team"])
f3m["home_team_key"] = home_key
f3m["away_team_key"] = away_key

y_derived = np.full(len(f3m), np.nan)
for i, r in enumerate(f3m.itertuples(index=False)):
    ln = float(r.line)
    if r.sport == "NCAAB":
        if pd.isna(r.home_score) or pd.isna(r.away_score):
            continue
        hs, as_ = float(r.home_score), float(r.away_score)
        if r.market == "total":
            d = (hs + as_) - ln
            y_derived[i] = 1.0 if d > 0 else (np.nan if abs(d) < 1e-9 else 0.0)
        else:
            ab = code_abbr.get((r.game_key, r.ticker_team))
            if ab is None:
                continue
            mg = (hs - as_) if ab == r.home_abbr else (as_ - hs)
            d = mg - ln
            y_derived[i] = 1.0 if d > 0 else (np.nan if abs(d) < 1e-9 else 0.0)
    else:
        # pro: use y_yes when present; else derive from scores
        if pd.notna(r.y_yes):
            y_derived[i] = float(r.y_yes)
            continue
        if pd.isna(r.score_a) or pd.isna(r.score_b):
            continue
        if r.market == "total":
            d = float(r.total_score) - ln
            y_derived[i] = 1.0 if d > 0 else (np.nan if abs(d) < 1e-9 else 0.0)
        else:
            # ticker_team is home/away code; score_a belongs to team_a, team_b
            tt = r.ticker_team
            if tt == r.team_a:
                mg = float(r.score_a) - float(r.score_b)
            elif tt == r.team_b:
                mg = float(r.score_b) - float(r.score_a)
            elif tt == r.home_team:
                mg = float(r.score_a) - float(r.score_b) if r.home_team == r.team_a else float(r.score_b) - float(r.score_a)
            elif tt == r.away_team:
                mg = float(r.score_a) - float(r.score_b) if r.away_team == r.team_a else float(r.score_b) - float(r.score_a)
            else:
                continue
            d = mg - ln
            y_derived[i] = 1.0 if d > 0 else (np.nan if abs(d) < 1e-9 else 0.0)

f3m["y_derived"] = y_derived
f3m["y_final"] = np.where(f3m["y_derived"].notna(), f3m["y_derived"], f3m["y_yes"])
valid_both = f3m[f3m["y_yes"].notna() & f3m["y_derived"].notna()]
print("F3 main outcome agreement vs results.jsonl (non-tie): n=", len(valid_both),
      "agree=", float((valid_both["y_yes"] == valid_both["y_derived"]).mean()))
print("F3 main y_final coverage by sport/market:")
print(f3m.groupby(["sport", "market"])["y_final"].agg(["size", "count"]).to_string())

# ---- book closing lines join from hist
h_tot = h[h["market"] == "total"].copy()
h_sp = h[h["market"] == "spread"].copy()
for df in (h_tot, h_sp):
    df["home_team_key"] = df["home_team_key"].astype(str)
    df["away_team_key"] = df["away_team_key"].astype(str)
f3m["home_team_key"] = f3m["home_team_key"].astype(str)
f3m["away_team_key"] = f3m["away_team_key"].astype(str)
f3m["slate_date"] = pd.to_datetime(f3m["slate_date"]).dt.strftime("%Y-%m-%d")

sp_key = h_sp.drop_duplicates(["league", "date_et", "home_team_key", "away_team_key"]).set_index(
    ["league", "date_et", "home_team_key", "away_team_key"])
tot_key = h_tot.drop_duplicates(["league", "date_et", "home_team_key", "away_team_key"]).set_index(
    ["league", "date_et", "home_team_key", "away_team_key"])

f3m["book_home_spread"] = np.nan
f3m["book_total"] = np.nan
f3m["book_p_home_cover"] = np.nan
f3m["book_p_over"] = np.nan
for i, r in enumerate(f3m.itertuples(index=False)):
    k = (r.sport, r.slate_date, r.home_team_key, r.away_team_key)
    if r.market == "spread":
        if k in sp_key.index:
            f3m.iloc[i, f3m.columns.get_loc("book_home_spread")] = sp_key.at[k, "line"]
            f3m.iloc[i, f3m.columns.get_loc("book_p_home_cover")] = sp_key.at[k, "p_fair_a"]
    else:
        if k in tot_key.index:
            f3m.iloc[i, f3m.columns.get_loc("book_total")] = tot_key.at[k, "line"]
            f3m.iloc[i, f3m.columns.get_loc("book_p_over")] = tot_key.at[k, "p_fair_a"]

print("Book join coverage by sport/market (spread line / total line):")
for mk, col in [("spread", "book_home_spread"), ("total", "book_total")]:
    d = f3m[f3m.market == mk]
    print(mk, d.groupby("sport")[col].apply(lambda s: round(float(s.notna().mean()), 3)).to_dict())

# favorite & line match
fav_is_home = np.where(f3m["book_home_spread"] < 0, 1.0, np.where(f3m["book_home_spread"] > 0, 0.0, np.nan))
f3m["fav_is_home"] = fav_is_home
fav_key = np.where(fav_is_home == 1, f3m["home_team_key"], np.where(fav_is_home == 0, f3m["away_team_key"], None))
f3m["ticker_is_fav"] = (f3m["ticker_team"].astype(str) == pd.Series(fav_key, index=f3m.index).astype(str))
f3m["abs_book_spread"] = f3m["book_home_spread"].abs()
f3m["line_match"] = (f3m["line"] - f3m["abs_book_spread"]).abs() <= 0.5
sp = f3m[f3m.market == "spread"]
print("SPREAD main: n=", len(sp), "ticker_is_fav rate=", round(float(sp["ticker_is_fav"].mean()), 3),
      "line_match rate=", round(float(sp["line_match"].mean()), 3))
print("SPREAD by sport ticker_is_fav:", sp.groupby("sport")["ticker_is_fav"].mean().round(3).to_dict())
print("SPREAD by sport line_match:", sp.groupby("sport")["line_match"].mean().round(3).to_dict())
print("TOTAL main: n=", len(f3m[f3m.market == "total"]), "y_final settled=", int(f3m.loc[f3m.market == "total", "y_final"].notna().sum()))
print("F3 main dates:", f3m["slate_date"].min(), f3m["slate_date"].max(), f3m["slate_date"].nunique())

# check sample game hist book line
g = h[(h.league == "NBA") & (h.date_et == "2026-12-03") & (h.home_team_key == "CHI") & (h.away_team_key == "CLE")]
print("CHI/CLE hist rows:")
print(g[["market", "line", "p_fair_a", "actual_total", "home_margin", "result_dist"]].to_string())
