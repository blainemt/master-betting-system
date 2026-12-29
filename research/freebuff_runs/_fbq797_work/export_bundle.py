import glob, json, os, re, unicodedata
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import duckdb

ROOT = "/workspace/master-betting"
WORK = os.path.join(ROOT, "research", "freebuff_runs", "_fbq797_work")
BUNDLE = os.path.join(WORK, "bundle")
os.makedirs(BUNDLE, exist_ok=True)
ET = "America/New_York"

NAMES = {
    "Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF",
    "Carolina Hurricanes": "CAR", "Columbus Blue Jackets": "CBJ", "Calgary Flames": "CGY",
    "Chicago Blackhawks": "CHI", "Colorado Avalanche": "COL", "Dallas Stars": "DAL",
    "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM", "Florida Panthers": "FLA",
    "Los Angeles Kings": "LAK", "Minnesota Wild": "MIN", "Montréal Canadiens": "MTL",
    "Montreal Canadiens": "MTL", "New Jersey Devils": "NJD", "Nashville Predators": "NSH",
    "New York Islanders": "NYI", "New York Rangers": "NYR", "Ottawa Senators": "OTT",
    "Philadelphia Flyers": "PHI", "Pittsburgh Penguins": "PIT", "Seattle Kraken": "SEA",
    "San Jose Sharks": "SJS", "St Louis Blues": "STL", "St. Louis Blues": "STL",
    "Tampa Bay Lightning": "TBL", "Toronto Maple Leafs": "TOR", "Utah Hockey Club": "UTA",
    "Utah Mammoth": "UTA", "Arizona Coyotes": "ARI", "Vancouver Canucks": "VAN",
    "Vegas Golden Knights": "VGK", "Winnipeg Jets": "WPG", "Washington Capitals": "WSH",
}


def log(s):
    print(s, flush=True)


def et_date(ts):
    t = pd.to_datetime(ts, utc=True, errors="coerce")
    return t.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


# 1. Odds API NHL alternate ladders (close_alts + close)
odds_root = os.path.join(ROOT, "data", "odds_api_historical", "event_odds", "sport=nhl")
files = sorted(glob.glob(os.path.join(odds_root, "kind=close_alts", "*.parquet"))) + \
        sorted(glob.glob(os.path.join(odds_root, "kind=close", "*.parquet")))
farr = "['" + "','".join(files) + "']"
con = duckdb.connect()
con.execute(f"""
COPY (
  SELECT kind, snapshot_ts, requested_date, event_id, commence_time, home_team, away_team,
         bookmaker, market, outcome, point, price,
         CAST(timezone('America/New_York', CAST(commence_time AS TIMESTAMPTZ)) AS DATE) AS slate_date
  FROM read_parquet({farr}, union_by_name=True)
  WHERE market IN ('alternate_totals','alternate_spreads') AND price IS NOT NULL
) TO '{BUNDLE}/odds_alts.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")
log("odds_alts written")
con.close()

# 2. games_analysis.pkl compact
ga = pd.read_pickle(os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl"))
keep_ga = ["gid", "team_h", "team_a", "date", "season", "start_h",
           "rest_h", "b2b_h", "three_in_four_h", "tz_shift_h", "east_shift_h", "travel_km_h",
           "trip_idx_h", "homecoming_h", "backup_h", "goalie_b2b_h", "g_workload_h",
           "pdo10_h", "sh10_h", "shot_minus_goal_h", "comeback_h", "pull_secs_h",
           "en_gf_h", "en_ga_h", "ppg_for_h", "ppg_against_h", "pens_drawn_h", "gf_h",
           "block_rate_h", "hits_h", "fo_pct_h", "gf10_h", "ref_rate_h", "rink_sog_h",
           "divisional_h", "ot_h", "so_h",
           "rest_a", "b2b_a", "three_in_four_a", "tz_shift_a", "east_shift_a", "travel_km_a",
           "trip_idx_a", "homecoming_a", "backup_a", "goalie_b2b_a", "g_workload_a",
           "pdo10_a", "sh10_a", "shot_minus_goal_a", "comeback_a", "pull_secs_a",
           "en_gf_a", "en_ga_a", "ppg_for_a", "ppg_against_a", "pens_drawn_a", "gf_a",
           "block_rate_a", "hits_a", "fo_pct_a", "gf10_a", "ref_rate_a", "rink_sog_a",
           "divisional_a", "ot_a", "so_a",
           "open_p_ml", "open_tot", "open_p_over", "close_p_ml", "close_d_ml_h", "close_d_ml_a",
           "close_tot", "close_p_over", "close_d_over", "close_d_under",
           "close_pl_fav_home", "close_p_pl_fav", "close_d_pl_fav", "close_d_pl_dog",
           "gf_h_fin", "ga_h_fin", "y_ml", "margin", "total", "ot"]
ga = ga[keep_ga].copy()
ga["slate_date"] = et_date(ga["start_h"]).values
ga.to_parquet(os.path.join(BUNDLE, "games_analysis.parquet"), index=False)
log("games_analysis written")

# 3. team_games.pkl compact
tg = pd.read_pickle(os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl"))
tg = tg[["gid", "season", "date", "start", "team", "opp", "home", "gf", "ga",
         "sog_f", "sog_a", "ot", "so", "goalie", "goalie_sa", "goalie_toi", "refs", "coach",
         "en_gf", "en_ga", "ppg_for", "ppg_against", "pens", "opp_pens", "cf", "ca",
         "hits", "blocks_made", "fo_won", "fo_total", "pull_secs"]].copy()
tg["slate_date"] = et_date(tg["start"]).values
tg["refs_str"] = tg["refs"].map(lambda x: "|".join(sorted(map(str, x))) if isinstance(x, (list, tuple)) else "")
tg = tg.drop(columns=["refs"])
tg.to_parquet(os.path.join(BUNDLE, "team_games.parquet"), index=False)
log("team_games written")

# 4. fs_nhl_dataset.parquet game-level dedupe
cols = ["gid", "season", "date", "start", "start_dt", "team", "opp", "home",
        "backup", "opp_backup", "goalie_b2b", "opp_goalie_b2b", "g_workload", "opp_g_workload",
        "rest", "opp_rest", "b2b", "opp_b2b", "three_in_four", "opp_three_in_four",
        "close_tot", "close_p_ml", "team_sog_f10", "team_sog_a10", "pens_drawn",
        "ppg_for", "ppg_against", "team_gf10", "team_ga10", "opp_team_sog_f10",
        "opp_team_sog_a10", "opp_pens_drawn", "opp_ppg_for", "opp_ppg_against",
        "opp_team_gf10", "opp_team_ga10", "block_rate", "hits", "fo_pct",
        "travel_km", "tz_shift", "divisional", "rink_sog", "pull_secs", "en_gf"]
t = pq.read_table(os.path.join(ROOT, "research", "freebuff_runs", "fs_nhl_dataset.parquet"), columns=cols).to_pandas()
t["slate_date"] = et_date(t["start"]).values
t = t.drop_duplicates(["gid", "team"])
t.to_parquet(os.path.join(BUNDLE, "fs_nhl_game.parquet"), index=False)
log("fs_nhl_game written")

# 5. Dec-2026 nhl_box parsed (final scores, ET slate date, starting goalies, shots, pens, ppg)
box_rows = []
for f in sorted(glob.glob(os.path.join(ROOT, "data", "raw", "nhl_box", "*.json"))):
    try:
        o = json.load(open(f))
    except Exception:
        continue
    st = o.get("startTimeUTC")
    h, a = o.get("homeTeam") or {}, o.get("awayTeam") or {}
    if not st or h.get("score") is None or a.get("score") is None:
        continue
    pbg = o.get("playerByGameStats", {})

    def tsum(sk):
        side = pbg.get(sk, {})
        ppg = pim = hits = blocks = 0.0
        for grp in ("forwards", "defense"):
            for pl in side.get(grp, []) or []:
                ppg += float(pl.get("powerPlayGoals", 0) or 0)
                pim += float(pl.get("pim", 0) or 0)
                hits += float(pl.get("hits", 0) or 0)
                blocks += float(pl.get("blockedShots", 0) or 0)
        return ppg, pim / 2.0, hits, blocks

    def goalie_info(sk):
        gl = pbg.get(sk, {}).get("goalies", []) or []
        best = None
        for g in gl:
            toi = str(g.get("toi", "0:00"))
            try:
                mm, ss = toi.split(":")
                mins = int(mm) + int(ss) / 60.0
            except Exception:
                mins = 0.0
            if best is None or mins > best[0]:
                best = (mins, g)
        if best is None:
            return None, np.nan, np.nan, np.nan
        g = best[1]
        return (str(g.get("playerId")) if g.get("playerId") is not None else None,
                float(g.get("saves", np.nan) or np.nan),
                float(g.get("shotsAgainst", np.nan) or np.nan),
                float(g.get("goalsAgainst", np.nan) or np.nan))

    hppg, hpim, hhits, hblk = tsum("homeTeam")
    appg, apim, ahits, ablk = tsum("awayTeam")
    hgid, hsv, hsa, hga = goalie_info("homeTeam")
    agid, asv, asa, aga = goalie_info("awayTeam")
    base = dict(gid=str(o.get("id")), start_utc=st,
                slate_date=str(pd.to_datetime(st, utc=True).tz_convert(ET).date()),
                home_score=float(h["score"]), away_score=float(a["score"]),
                home_team=str(h.get("abbrev", "")), away_team=str(a.get("abbrev", "")),
                home_sog=float(h.get("sog", np.nan) or np.nan),
                away_sog=float(a.get("sog", np.nan) or np.nan),
                ot=bool(o.get("overtime")), so=bool(o.get("shootout")),
                box_goalie_h=hgid, box_gsv_h=hsv, box_gsa_h=hsa, box_gga_h=hga,
                box_goalie_a=agid, box_gsv_a=asv, box_gsa_a=asa, box_gga_a=aga)
    box_rows.append(dict(base, home_ppg=hppg, home_pens=hpim, home_hits=hhits, home_blocks=hblk,
                         away_ppg=appg, away_pens=apim, away_hits=ahits, away_blocks=ablk))
box = pd.DataFrame(box_rows)
box["total"] = box["home_score"] + box["away_score"]
box["margin"] = box["home_score"] - box["away_score"]
box.to_parquet(os.path.join(BUNDLE, "nhl_box.parquet"), index=False)
log(f"nhl_box written rows={len(box)} dates={box.slate_date.nunique()}")

# 6. quote_time_log filtered KXNHLTOTAL/KXNHLSPREAD + global coverage audit
qfiles = sorted(glob.glob(os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")))
qf = "['" + "','".join(qfiles) + "']"
con = duckdb.connect()
cov = con.execute(f"""
SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
 count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
 min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
 max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
 FROM read_parquet({qf}, union_by_name=True) WHERE pregame AND ask_valid
""").df().iloc[0].to_dict()
n_res = 0
res_dates = set()
with open(os.path.join(ROOT, "research", "forward_tracker", "results.jsonl"), "r", encoding="utf-8") as fh:
    for line in fh:
        if not line.strip():
            continue
        n_res += 1
        try:
            o = json.loads(line)
        except Exception:
            continue
        ts = o.get("settled") or o.get("fetched_at")
        if ts:
            t = pd.to_datetime(ts, utc=True, errors="coerce")
            if not pd.isna(t):
                res_dates.add(str(t.tz_convert(ET).date()))
cov["results_jsonl_rows"] = n_res
cov["results_jsonl_dates"] = len(res_dates)
cov["results_jsonl_d0"] = min(res_dates) if res_dates else None
cov["results_jsonl_d1"] = max(res_dates) if res_dates else None
for k in ("d0", "d1"):
    cov[k] = str(cov[k])
cov["n_files"] = len(qfiles)
cov["full_f3_coverage_gate"] = bool(int(cov["et_dates"]) >= 15 and int(cov["legs"]) >= 23000
                                    and n_res >= 23000 and len(res_dates) >= 15)
qcols = ["snapshot_ts_utc", "series", "event_ticker", "game_key", "ticker", "kalshi_title",
         "yes_sub_title", "line", "game_start_utc", "minutes_to_tip", "pregame",
         "yes_bid", "yes_ask", "no_bid", "no_ask", "ask_valid", "side", "bid", "ask", "volume"]
con.execute(f"""
COPY (
  SELECT {', '.join(qcols)},
         CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
  FROM read_parquet({qf}, union_by_name=True)
  WHERE series IN ('KXNHLTOTAL','KXNHLSPREAD') AND pregame AND ask_valid
    AND minutes_to_tip > 0
) TO '{BUNDLE}/qtl_nhl.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")
qinfo = con.execute(f"""
SELECT series, line, count(*) n, count(distinct ticker) t,
 count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) dates
 FROM read_parquet({qf}, union_by_name=True)
 WHERE series IN ('KXNHLTOTAL','KXNHLSPREAD') AND pregame AND ask_valid
 GROUP BY 1,2 ORDER BY 1,2
""").df().to_dict("records")
con.close()
json.dump({"quote_time_log": cov, "nhl_series": qinfo}, open(os.path.join(BUNDLE, "coverage.json"), "w"), indent=2)
log("qtl_nhl written; coverage=" + json.dumps(cov))

# 7. causal goalie flags via existing module
import sys
sys.path.insert(0, os.path.join(ROOT, "research", "nhl"))
import goalie_flags as gf
tg_full = pd.read_pickle(os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl"))
t3 = tg_full[tg_full["season"] == 2023].copy()
t3["saves"] = (t3["goalie_sa"] - (t3["ga"] - t3["en_ga"].fillna(0))).clip(lower=0)
t3["shotsAgainst"] = t3["goalie_sa"]
t3["playerId"] = t3["goalie"]
t3["goalieFullName"] = t3["goalie"].astype(str)
t3["gameDate"] = pd.to_datetime(t3["date"])
t3["date"] = t3["gameDate"].dt.normalize()
t3["teamAbbrev"] = t3["team"]
t3["opponentTeamAbbrev"] = t3["opp"]
t3["homeRoad"] = np.where(t3["home"], "HOME", "AWAY")
g3 = pd.DataFrame({
    "gameId": t3["gid"].astype(str), "gameDate": t3["gameDate"], "date": t3["date"],
    "playerId": t3["playerId"], "goalieFullName": t3["goalieFullName"],
    "teamAbbrev": t3["teamAbbrev"], "opponentTeamAbbrev": t3["opponentTeamAbbrev"],
    "homeRoad": t3["homeRoad"], "gamesStarted": 1, "shotsAgainst": t3["shotsAgainst"],
    "saves": t3["saves"], "goalsAgainst": t3["shotsAgainst"] - t3["saves"],
    "timeOnIce": t3["goalie_toi"],
})
f23, _ = gf.team_flags(g3)
f23["season"] = "2023-24"
cache = pd.read_pickle(os.path.join(ROOT, "research", "nhl", "goalie_features_cache", "team_goalie_flags.pkl"))
yr = cache["gameId"].astype(str).str[:4]
cache["season"] = np.select([yr == "2024", yr == "2025"], ["2024-25", "2025-26"], "2026-27")
fl = pd.concat([f23, cache], ignore_index=True, sort=False)
for c in ["gameId"]:
    fl[c] = fl[c].astype(str)
fl["date"] = pd.to_datetime(fl["date"]).dt.strftime("%Y-%m-%d")
for c in ["g_sv_reg", "g_q", "g_shots_prior", "g_gsaa_prior", "backup", "start_share",
          "g_rest", "g_b2b", "team_b2b"]:
    fl[c] = pd.to_numeric(fl[c], errors="coerce")
fl["gsaa60"] = np.where(fl["g_shots_prior"] > 0, 3600.0 * fl["g_gsaa_prior"] / fl["g_shots_prior"], 0.0)
fl.to_parquet(os.path.join(BUNDLE, "goalie_flags.parquet"), index=False)
log("goalie_flags written")

# 8. maker sim reference file
import shutil
shutil.copy2(os.path.join(ROOT, "research", "freebuff_runs", "fbq404_work", "shadow_sim.parquet"),
             os.path.join(BUNDLE, "shadow_sim.parquet"))
log("bundle complete")
