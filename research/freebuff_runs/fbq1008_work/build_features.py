"""FBQ-1008 preprocessing: build pregame player-game features and priced market legs.
Read-only on lake parquets; writes only compact parquets to fbq1008_work/.
"""
import os, re, json, gc
import numpy as np
import pandas as pd
import duckdb

ROOT = "/workspace/master-betting"
WORK = os.path.join(ROOT, "research/freebuff_runs/fbq1008_work")
os.makedirs(WORK, exist_ok=True)
con = duckdb.connect()
con.execute("SET memory_limit='1200MB'; SET threads=2")

SEASONS = "2018,2019,2020,2021,2022,2023,2024,2025,2026,2027"

def _last_ini(name):
    s = str(name).strip().lower().replace(".", " ")
    parts = [p for p in re.split(r"\s+", s) if p]
    if not parts:
        return "", ""
    return parts[-1], parts[0][0]

# ---------------- player box ----------------
pb = con.execute(f"""
    select game_id, season, game_date, team_abbrev, home_away, player_id, player_name, position,
           goals, assists, points, pim, hits, power_play_goals, shots_on_goal,
           toi, blocked_shots, shifts, giveaways, takeaways, faceoff_winning_pctg,
           saves, shots_against, starter, is_holdout
    from read_parquet('{ROOT}/data/lake/sport=nhl/table=player_box/season=*/part.parquet')
    where season in ({SEASONS})
""").df()
print("player_box rows", len(pb), flush=True)

pb["game_date"] = pd.to_datetime(pb["game_date"]).dt.strftime("%Y-%m-%d")
pb["game_id"] = pb["game_id"].astype(str)
pb["is_holdout"] = pd.to_numeric(pb["is_holdout"], errors="coerce").fillna(0).astype(int)

# goalie team-game table (position null / saves present)
g = pb[pb["saves"].notna()].copy()
g["saves"] = pd.to_numeric(g["saves"], errors="coerce").fillna(0)
g["shots_against"] = pd.to_numeric(g["shots_against"], errors="coerce").fillna(0)
gg = g.groupby(["team_abbrev", "game_id", "game_date"], as_index=False).agg(
    sv=("saves", "sum"), sa=("shots_against", "sum"))
gg = gg.sort_values(["team_abbrev", "game_date", "game_id"])
# rolling last 10 team-games save pct prior (shift 1)
def _roll_savepct(sv, sa):
    sv_s = sv.shift(1); sa_s = sa.shift(1)
    num = sv_s.rolling(10, min_periods=2).sum()
    den = sa_s.rolling(10, min_periods=2).sum()
    return num / den.replace(0, np.nan)
gg["opp_goalie_savepct10"] = gg.groupby("team_abbrev", group_keys=False).apply(
    lambda d: _roll_savepct(d["sv"], d["sa"])).values
# above is the team's own prior goalie save%; for a player we need opponent's value
team_save = gg[["team_abbrev", "game_id", "opp_goalie_savepct10"]].copy()

# ---------------- moneypuck team-game ----------------
mp = con.execute(f"""
    select gameId as game_id, season, gameDate as game_date, team, opposingTeam as opp_team,
           situation, xGoalsFor, goalsFor, highDangerShotsFor, shotsOnGoalFor,
           xGoalsAgainst, goalsAgainst, highDangerShotsAgainst, shotsOnGoalAgainst
    from read_parquet('{ROOT}/data/lake/sport=nhl/table=moneypuck_games/season=*/part.parquet')
    where situation='5on5' and season in ({SEASONS})
""").df()
print("moneypuck rows", len(mp), flush=True)
mp["game_id"] = mp["game_id"].astype(str)
mp["game_date"] = pd.to_datetime(mp["game_date"].astype(str), format="%Y%m%d").dt.strftime("%Y-%m-%d")
mp = mp.sort_values(["team", "game_date", "game_id"])
mp["opp_xga10"] = mp.groupby("team")["xGoalsAgainst"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
mp["opp_hd_against10"] = mp.groupby("team")["highDangerShotsAgainst"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
mp["opp_sog_against10"] = mp.groupby("team")["shotsOnGoalAgainst"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
mp["opp_goals_against10"] = mp.groupby("team")["goalsAgainst"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
mp["team_xgf10"] = mp.groupby("team")["xGoalsFor"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
mp["team_hd_for10"] = mp.groupby("team")["highDangerShotsFor"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
mp["team_goals_for10"] = mp.groupby("team")["goalsFor"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
mp["team_sog_for10"] = mp.groupby("team")["shotsOnGoalFor"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
mp_keep = mp[["game_id", "team", "opp_team",
              "opp_xga10", "opp_hd_against10", "opp_sog_against10", "opp_goals_against10",
              "team_xgf10", "team_hd_for10", "team_goals_for10", "team_sog_for10"]]
opp_map = mp[["game_id", "team", "opp_team"]].copy()

# ---------------- skater panel features ----------------
sk = pb[pb["position"].notna()].copy()
sk["position"] = sk["position"].astype(str)
sk["toi_min"] = sk["toi"].fillna("0:00").astype(str).str.split(":").apply(
    lambda x: float(x[0]) + (float(x[1]) / 60.0 if len(x) > 1 else 0.0))
for c in ["goals", "assists", "points", "pim", "hits", "power_play_goals", "shots_on_goal",
          "blocked_shots", "shifts", "giveaways", "takeaways"]:
    sk[c] = pd.to_numeric(sk[c], errors="coerce").fillna(0).astype(float)
sk["faceoff_winning_pctg"] = pd.to_numeric(sk["faceoff_winning_pctg"], errors="coerce")
sk["zero_sog"] = (sk["shots_on_goal"] == 0).astype(float)
sk["zero_pts"] = (sk["points"] == 0).astype(float)
sk["is_home"] = (sk["home_away"].astype(str).str.lower() == "home").astype(float)
sk["pos_D"] = (sk["position"] == "D").astype(float)
sk["pos_C"] = (sk["position"] == "C").astype(float)
sk["pos_W"] = sk["position"].isin(["L", "R"]).astype(float)
sk = sk.sort_values(["player_id", "game_date", "game_id"]).reset_index(drop=True)

def roll(col, w=10, mp_=3):
    return sk.groupby("player_id")[col].transform(lambda s: s.shift(1).rolling(w, min_periods=mp_).mean())

sk["toi_mean10"] = roll("toi_min")
sk["shifts_mean10"] = roll("shifts")
sk["ppg_mean10"] = roll("power_play_goals")
sk["sog_mean10"] = roll("shots_on_goal")
sk["pts_mean10"] = roll("points")
sk["assists_mean10"] = roll("assists")
sk["goals_mean10"] = roll("goals")
sk["zero_sog_rate10"] = roll("zero_sog")
sk["zero_pts_rate10"] = roll("zero_pts")
sk["blocked_mean10"] = roll("blocked_shots")
sk["hits_mean10"] = roll("hits")
sk["pim_mean10"] = roll("pim")
sk["giveaways_mean10"] = roll("giveaways")
sk["takeaways_mean10"] = roll("takeaways")
sk["faceoff_pct10"] = roll("faceoff_winning_pctg")
sk["pp_usage_per_toi10"] = sk["ppg_mean10"] / sk["toi_mean10"].replace(0, np.nan)
sk["gp_prior"] = sk.groupby("player_id").cumcount()
sk["prev_date"] = sk.groupby("player_id")["game_date"].shift(1)
sk["rest_days"] = (pd.to_datetime(sk["game_date"]) - pd.to_datetime(sk["prev_date"])).dt.days
sk["rest_days"] = sk["rest_days"].clip(lower=0, upper=30)
sk["b2b"] = (sk["rest_days"] <= 1).astype(float)

# merge team and opponent context
sk = sk.merge(mp_keep.rename(columns={"team": "team_abbrev"}), on=["game_id", "team_abbrev"], how="left")
sk = sk.merge(team_save.rename(columns={"team_abbrev": "opp_team"}), on=["game_id", "opp_team"], how="left")

# player match keys
sk["last"], sk["ini"] = zip(*sk["player_name"].map(_last_ini))
panel = sk[[
    "game_id", "season", "game_date", "team_abbrev", "opp_team", "home_away",
    "player_id", "player_name", "position", "last", "ini",
    "is_holdout", "points", "shots_on_goal", "toi_min", "shifts",
    "gp_prior", "rest_days", "b2b", "is_home", "pos_D", "pos_C", "pos_W",
    "toi_mean10", "shifts_mean10", "ppg_mean10", "sog_mean10", "pts_mean10",
    "assists_mean10", "goals_mean10", "zero_sog_rate10", "zero_pts_rate10",
    "blocked_mean10", "hits_mean10", "pim_mean10", "giveaways_mean10", "takeaways_mean10",
    "faceoff_pct10", "pp_usage_per_toi10",
    "team_xgf10", "team_hd_for10", "team_goals_for10", "team_sog_for10",
    "opp_xga10", "opp_hd_against10", "opp_sog_against10", "opp_goals_against10",
    "opp_goalie_savepct10",
]].copy()
panel["y_pts"] = panel["points"].astype(float)
panel["y_sog"] = panel["shots_on_goal"].astype(float)
panel = panel.drop(columns=["points", "shots_on_goal"])
panel.to_parquet(os.path.join(WORK, "panel.parquet"), index=False)
print("panel rows", len(panel), "cols", len(panel.columns), flush=True)

# ---------------- fs_parlay NHL book_contract real-vig legs ----------------
fs = con.execute(f"""
    select leg_id, sport, season, date, gid, player_key, market, side, line, ask, fair, hit,
           actual, price_source, f_b2b, f_opp_b2b, f_rest_days
    from read_parquet('{ROOT}/research/gb200_zero_miss/inputs/fs_parlay_legs.parquet')
    where sport='NHL' and price_source='book_contract'
""").df()
fs["gid"] = fs["gid"].astype(str)
fs["date"] = pd.to_datetime(fs["date"]).dt.strftime("%Y-%m-%d")
fs["line"] = pd.to_numeric(fs["line"], errors="coerce")
fs = fs[fs["line"].notna()].copy()
def _fs_key(pk):
    parts = str(pk).strip().lower().split()
    if len(parts) < 2:
        return (pk, "")
    return (parts[-1], parts[0][0])
fs["last"], fs["ini"] = zip(*fs["player_key"].map(_fs_key))

# dedupe panel keys to unique (gid, last, ini) for unambiguous joins
pk = panel[["game_id", "last", "ini"]].duplicated(keep=False)
panel_u = panel[~pk].copy()
dups = int(pk.sum())
print("panel duplicate-key rows dropped", dups, flush=True)
fs = fs.merge(panel_u, left_on=["gid", "last", "ini"], right_on=["game_id", "last", "ini"], how="left")
print("fs legs", len(fs), "matched panel", int(fs["game_id"].notna().sum()), flush=True)
fs["y"] = np.where(fs["market"] == "player_points", fs["y_pts"], fs["y_sog"])
fs["over"] = (fs["y"] > fs["line"]).astype(float)
fs["chk"] = np.where(fs["side"].str.upper() == "YES", fs["over"], 1.0 - fs["over"])
match = fs["y"].notna()
print("fs outcome check side vs hit:", float((fs.loc[match, "chk"] == fs.loc[match, "hit"]).mean()),
      "actual vs panel y:", float((fs.loc[match, "actual"] == fs.loc[match, "y"]).mean()), flush=True)
cols_keep = ["leg_id", "season", "date", "gid", "player_key", "market", "side", "line",
             "ask", "fair", "hit", "actual", "game_id", "game_date", "team_abbrev",
             "player_name", "position", "home_away", "y_pts", "y_sog", "y", "over",
             "gp_prior", "toi_mean10", "shifts_mean10", "ppg_mean10", "sog_mean10", "pts_mean10",
             "assists_mean10", "goals_mean10", "zero_sog_rate10", "zero_pts_rate10",
             "blocked_mean10", "hits_mean10", "pim_mean10", "giveaways_mean10", "takeaways_mean10",
             "faceoff_pct10", "pp_usage_per_toi10", "rest_days", "b2b", "is_home",
             "pos_D", "pos_C", "pos_W", "game_id_y",
             "team_xgf10", "team_hd_for10", "team_goals_for10", "team_sog_for10",
             "opp_xga10", "opp_hd_against10", "opp_sog_against10", "opp_goals_against10",
             "opp_goalie_savepct10"]
cols_keep = [c for c in cols_keep if c in fs.columns]
fs[cols_keep].to_parquet(os.path.join(WORK, "legs_fs.parquet"), index=False)

# ---------------- Kalshi F3 Dec-2026 NHL player_points ----------------
ks = con.execute(f"""
    with q as (
        select * from read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/snap_*.parquet', union_by_name=true)
        where sport='NHL' and market_type='prop_points' and pregame=true
          and game_date_pt between '2026-12-03' and '2026-12-27'
    ), r as (
        select ticker, player, team, line, side, ask, mid, yes_bid, yes_ask, no_bid, no_ask,
               game_date_pt, game_start_utc,
               cast(game_start_utc as timestamptz) as gsu_ts,
               snapshot_ts_utc, ask_valid, minutes_to_tip,
               row_number() over (partition by ticker, side order by snapshot_ts_utc desc) rn
        from q where ask_valid = true and minutes_to_tip >= 0
    )
    select ticker, player, team, line, side, ask, mid, yes_bid, yes_ask, no_bid, no_ask,
           game_date_pt, game_start_utc, snapshot_ts_utc, minutes_to_tip
    from r where rn = 1
""").df()
print("kalshi last-pregame rows", len(ks), flush=True)
ks["last"], ks["ini"] = zip(*ks["player"].map(_last_ini))
ks["game_date"] = pd.to_datetime(ks["game_date_pt"]).dt.strftime("%Y-%m-%d")
# results
res = con.execute(f"""
    select ticker, result from (
        select ticker, result, row_number() over (partition by ticker order by fetched_at desc) rn
        from read_json_auto('{ROOT}/research/forward_tracker/results.jsonl')
        where ticker like 'KXNHLPTS%'
    ) where rn=1 and result in ('yes','no')
""").df()
ks = ks.merge(res, on="ticker", how="left")
ks = ks.merge(panel_u, left_on=["game_date", "last", "ini", "team"],
              right_on=["game_date", "last", "ini", "team_abbrev"], how="left")
ks["y"] = ks["y_pts"]
ks["over"] = (ks["y"] > ks["line"]).astype(float)
valid = ks["result"].notna() & ks["y"].notna()
ver = np.where(ks["result"] == "yes", 1.0, 0.0)
print("kalshi joined", int(valid.sum()), "result yes vs over match",
      float(((ver == ks["over"]) & valid).sum() / max(1, valid.sum())),
      "yes_rate", float(ver[valid].mean()), "over_rate", float(ks.loc[valid, "over"].mean()), flush=True)
print("kalshi dates", ks.loc[valid, "game_date"].nunique(),
      "first", ks.loc[valid, "game_date"].min(), "last", ks.loc[valid, "game_date"].max(), flush=True)
ks["spread"] = (ks["yes_ask"] - ks["yes_bid"]).abs()
ks.to_parquet(os.path.join(WORK, "legs_kalshi.parquet"), index=False)

# summary of feature coverage
summ = {
    "panel_rows": int(len(panel)),
    "panel_seasons": {str(k): int(v) for k, v in panel.groupby("season").size().items()},
    "fs_legs": int(len(fs)),
    "fs_matched": int(fs["game_id"].notna().sum()),
    "fs_by_season": {str(k): int(v) for k, v in fs.groupby("season_x").size().items()},
    "kalshi_rows": int(len(ks)),
    "kalshi_joined_valid": int(valid.sum()),
    "kalshi_dates": int(ks.loc[valid, "game_date"].nunique()),
}
with open(os.path.join(WORK, "build_summary.json"), "w") as f:
    json.dump(summ, f, indent=2)
print(json.dumps(summ, indent=2))
