#!/usr/bin/env python3
"""GH-032 / scout002 panel assembly: historical F1/F2 (4 stat markets, real-vig
consensus B1 from read-only odds_hist.db) plus F3 Dec-2026 real Kalshi panel.

Read-only: parquet/pickle/JSON/read-only SQLite. Writes only under scout002_work/inputs/.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import re
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "scout002_work"
INPUTS = WORK / "inputs"
INPUTS.mkdir(parents=True, exist_ok=True)
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
BASE_PATH = ROOT / "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet"
PF_PATH = ROOT / "data/nba_factors/player_features.pkl"
GAMES_PATH = ROOT / "research/runpod_gpu/batch19_build/data/nba_games.parquet"
SHARP_PATH = ROOT / "research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
DB_PATH = ROOT / "data/odds_hist.db"

ET = ZoneInfo("America/New_York")
SEED = 32002026
SPREAD_MAX = 0.05
ALL_LO, ALL_HI = 0.05, 0.95
ASK_LO, ASK_HI = 0.35, 0.70
F3_TRAIN_START = "2026-12-03"
F3_TRAIN_END = "2026-12-10"
F3_TEST_START = "2026-12-11"
F3_TEST_END = "2026-12-27"
NOV_EXCL = {"11-28", "11-29"}
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
STAT_MARKET = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists",
               "tpm": "player_threes"}
SERIES = list(SERIES_STAT.keys())
STATS = ["pts", "reb", "ast", "tpm"]


def log(msg: str) -> None:
    print(f"[scout002-panel {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load_mod("fbq550_helpers", F550_PATH)
norm_name = M.norm_name
norm_team = M.norm_team
pos_group = M.pos_group

ARENA = {
    "ATL": (33.757, -84.396), "BOS": (42.366, -71.062), "BKN": (40.683, -73.975),
    "CHA": (35.225, -80.839), "CHI": (41.881, -87.674), "CLE": (41.496, -81.688),
    "DAL": (32.790, -96.810), "DEN": (39.749, -105.007), "DET": (42.341, -83.055),
    "GS": (37.768, -122.388), "HOU": (29.751, -95.362), "IND": (39.764, -86.155),
    "LAC": (34.043, -118.267), "LAL": (34.043, -118.267), "MEM": (35.138, -90.051),
    "MIA": (25.781, -80.187), "MIL": (43.045, -87.917), "MIN": (44.980, -93.276),
    "NO": (29.949, -90.082), "NY": (40.751, -73.994), "OKC": (35.463, -97.515),
    "ORL": (28.539, -81.384), "PHI": (39.901, -75.172), "PHX": (33.446, -112.071),
    "POR": (45.532, -122.667), "SAC": (38.580, -121.500), "SA": (29.427, -98.438),
    "TOR": (43.643, -79.379), "UTAH": (40.768, -111.901), "WSH": (38.898, -77.021),
}
TZ = {"ATL": 0, "BOS": 0, "BKN": 0, "CHA": 0, "CHI": -1, "CLE": 0, "DAL": -1, "DEN": -2,
      "DET": 0, "GS": -3, "HOU": -1, "IND": 0, "LAC": -3, "LAL": -3, "MEM": -1, "MIA": 0,
      "MIL": -1, "MIN": -1, "NO": -1, "NY": 0, "OKC": -1, "ORL": 0, "PHI": 0, "PHX": -2,
      "POR": -3, "SAC": -3, "SA": -1, "TOR": 0, "UTAH": -2, "WSH": 0}
ALT_TEAMS = {"DEN", "UTAH"}


def haversine(a, b):
    if a not in ARENA or b not in ARENA:
        return np.nan
    lat1, lon1 = ARENA[a]
    lat2, lon2 = ARENA[b]
    r = 3959.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(h)))


# ---------------------------------------------------------------------------
# odds_hist consensus (real-vig, books>=2, overround>1.02, latest/book)
# ---------------------------------------------------------------------------
def build_odds_consensus():
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    q = """
    WITH x AS (
      SELECT event_id, commence_time, book, market, player, line, snapshot_ts,
             over_price, under_price,
             ROW_NUMBER() OVER (PARTITION BY event_id, market, player, line, book
                                ORDER BY snapshot_ts DESC) rn
      FROM prop_lines
      WHERE sport='basketball_nba'
        AND market IN ('player_points','player_rebounds','player_assists','player_threes')
        AND over_price IS NOT NULL AND under_price IS NOT NULL
        AND over_price <> 0 AND under_price <> 0
    )
    SELECT event_id, commence_time, book, market, player, line, over_price, under_price
    FROM x WHERE rn=1
    """
    df = pd.read_sql_query(q, con)
    con.close()
    log(f"odds_hist latest per book rows={len(df):,}")

    def dec(o):
        o = float(o)
        return o / 100.0 + 1.0 if o > 0 else 100.0 / (-o) + 1.0

    over_dec = df["over_price"].map(dec).to_numpy(float)
    under_dec = df["under_price"].map(dec).to_numpy(float)
    imp_o = 1.0 / over_dec
    imp_u = 1.0 / under_dec
    overround = imp_o + imp_u
    df["overround"] = overround
    df["dev_or"] = df["over_price"]
    df["dev_over"] = imp_o / (imp_o + imp_u)
    df = df[df["overround"] > 1.02].copy()
    df["date_et"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce").dt.tz_convert(
        ET).dt.strftime("%Y-%m-%d")
    df["nn"] = df["player"].map(norm_name)
    agg = df.groupby(["event_id", "date_et", "market", "nn", "line"], as_index=False).agg(
        cons_over=("dev_over", "mean"), n_books=("book", "nunique"),
        overround_mean=("overround", "mean"))
    agg = agg[agg["n_books"] >= 2].copy()
    agg["stat"] = agg["market"].map({v: k for k, v in STAT_MARKET.items()})
    log(f"odds_hist consensus rows={len(agg):,} events={agg['event_id'].nunique()} "
        f"books_mean={agg['n_books'].mean():.2f}")
    return agg


# ---------------------------------------------------------------------------
# schedule / travel features from nba_games
# ---------------------------------------------------------------------------
def build_schedule_table():
    g = pd.read_parquet(GAMES_PATH).copy()
    g = g[g["sport"].astype(str).str.upper() == "NBA"].copy()
    g["gid"] = g["gid"].astype(str)
    g["date"] = g["date"].astype(str).str[:10]
    g["home"] = g["home"].map(norm_team)
    g["away"] = g["away"].map(norm_team)
    g = g.drop_duplicates("gid").dropna(subset=["date", "home", "away"])
    rows = []
    for r in g.itertuples(index=False):
        rows.append((r.gid, r.date, r.home, "home", r.away))
        rows.append((r.gid, r.date, r.away, "away", r.home))
    st = pd.DataFrame(rows, columns=["gid", "date", "team", "site", "opp"])
    st["date_dt"] = pd.to_datetime(st["date"])
    st["date_ord"] = st["date_dt"].map(lambda d: d.toordinal())
    st = st.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    gteam = st.groupby("team", sort=False)
    st["rest_days"] = gteam["date_ord"].diff().fillna(3.0).clip(0, 30).astype(float)
    st["b2b"] = (st["rest_days"] <= 1).astype(float)
    # counts including current game
    st["games_last7"] = 1.0
    st["three_in_four"] = 0.0
    st["four_in_six"] = 0.0
    st["five_in_eight"] = 0.0
    for team, idx in st.groupby("team").groups.items():
        sub = st.loc[idx]
        ords = sub["date_ord"].to_numpy()
        n = len(ords)
        gl = np.zeros(n); tif = np.zeros(n); fis = np.zeros(n); fie = np.zeros(n)
        j = 0
        for i in range(n):
            lo = ords[i] - 6
            c = int(np.sum(ords[max(0, j):i + 1] >= lo))
            gl[i] = c
            tif[i] = 1.0 if np.sum(ords[max(0, j):i + 1] >= ords[i] - 3) >= 3 else 0.0
            fis[i] = 1.0 if np.sum(ords[max(0, j):i + 1] >= ords[i] - 5) >= 4 else 0.0
            fie[i] = 1.0 if np.sum(ords[max(0, j):i + 1] >= ords[i] - 7) >= 5 else 0.0
            while ords[j] < ords[i] - 7:
                j += 1
        st.loc[idx, "games_last7"] = gl
        st.loc[idx, "three_in_four"] = tif
        st.loc[idx, "four_in_six"] = fis
        st.loc[idx, "five_in_eight"] = fie
    # travel / tz / altitude (venue = home team arena)
    st = st.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    prev_venue = gteam["gid"].shift(1)
    st["venue"] = st["team"].where(st["site"] == "home", st["opp"])
    prev_venue = st.groupby("team")["venue"].shift(1)
    st["travel_miles"] = [haversine(pv, cv) if isinstance(pv, str) else 0.0
                          for pv, cv in zip(prev_venue, st["venue"])]
    st["travel_miles"] = pd.to_numeric(st["travel_miles"], errors="coerce").fillna(0.0)
    prev_tz = prev_venue.map(TZ)
    cur_tz = st["venue"].map(TZ)
    st["tz_shift"] = (cur_tz - prev_tz).fillna(0.0)
    st["altitude_visitor"] = ((st["site"] == "away") & st["venue"].isin(ALT_TEAMS)).astype(float)
    st["home_flag"] = (st["site"] == "home").astype(float)
    keep = ["gid", "date", "team", "opp", "home_flag", "rest_days", "b2b", "three_in_four",
            "four_in_six", "five_in_eight", "games_last7", "travel_miles", "tz_shift",
            "altitude_visitor"]
    return st[keep].copy()


# ---------------------------------------------------------------------------
# player prior-season distributions (for base/grid features F3)
# ---------------------------------------------------------------------------
def prior_season_player_dist():
    pf = pd.read_pickle(PF_PATH).copy()
    pf = pf[pd.to_numeric(pf["season"], errors="coerce") == 2025].copy()
    pf["pid"] = pf["pid"].astype(str)
    for c in ["min", "pts", "reb", "ast", "tpm", "starter", "pf"]:
        pf[c] = pd.to_numeric(pf.get(c), errors="coerce").fillna(0.0)
    pl = pf[pf["min"] > 0].copy()
    out = {}
    for s in STATS:
        gm = pl.groupby("pid")["min"].mean()
        sd = pl.groupby("pid")[s].std()
        pm = pl.groupby("pid")[s].mean()
        lt24 = pl.assign(lt24=(pl["min"] < 24).astype(float)).groupby("pid")["lt24"].mean()
        out[s] = pd.DataFrame({"min_mean": gm, "sd_stat": sd, "mean_stat": pm, "p_min_lt24": lt24})
    st = pf.groupby("pid")["starter"].mean()
    pf36 = pl.assign(pf36=pl["pf"] / pl["min"] * 36.0).groupby("pid")["pf36"].mean()
    return out, st, pf36


# ---------------------------------------------------------------------------
# blowout sensitivity proxy from box_pg (for F3; analogous to base blowout_sens)
# ---------------------------------------------------------------------------
def blowout_sens_proxy(box_pg):
    pg = box_pg[(box_pg["played"] == 1)].copy()
    tg = pg.groupby(["gid", "team"], as_index=False).agg(pts=("pts", "sum"))
    piv = tg.pivot(index="gid", columns="team", values="pts")
    # margin per gid/team via team->opp from pg
    opp = pg[["gid", "team", "opp"]].drop_duplicates(["gid", "team"]).copy()
    tgo = tg.merge(opp, on=["gid", "team"], how="left")
    opp_pts = tg.rename(columns={"team": "opp", "pts": "opp_pts"})
    tgo = tgo.merge(opp_pts, on=["gid", "opp"], how="left")
    tgo["margin"] = tgo["pts"] - tgo["opp_pts"]
    tgo["blow"] = (tgo["margin"].abs() >= 15).astype(float)
    m = pg.merge(tgo[["gid", "team", "margin", "blow"]], on=["gid", "team"], how="left")
    m = m.sort_values(["season", "pid", "date_et", "gid"]).reset_index(drop=True)
    g = m.groupby(["season", "pid"], sort=False)
    m["p_n"] = g["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).count())
    m["p_sum"] = g["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    gb = m.groupby(["season", "pid"], sort=False)
    m["p_blow_n"] = gb["blow"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    m["p_blow_min"] = gb.apply(lambda d: (d["min"] * d["blow"]).shift(1).rolling(10, min_periods=3).sum(),
                               include_groups=False).reset_index(level=[0, 1], drop=True)
    non_n = (m["p_n"] - m["p_blow_n"]).replace(0, np.nan)
    m["p_nonmin"] = (m["p_sum"] - m["p_blow_min"]) / non_n
    m["p_blowmean"] = m["p_blow_min"] / m["p_blow_n"].replace(0, np.nan)
    m["blowout_sens_proxy"] = (m["p_blowmean"] - m["p_nonmin"]).fillna(0.0)
    return m[["gid", "pid", "blowout_sens_proxy"]].drop_duplicates(["gid", "pid"])


def f3_full_coverage():
    res_map = {}
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk = str(o.get("ticker", ""))
            rr = str(o.get("result", "")).lower()
            if o.get("status") == "finalized" and rr in ("yes", "no") and tk:
                res_map[tk] = 1 if rr == "yes" else 0
    rdf = pd.DataFrame({"ticker": list(res_map.keys())})
    con = duckdb.connect()
    con.execute("SET memory_limit='600MB'")
    con.execute("SET threads=2")
    con.register("res", rdf)
    cov = {"quote_files": int(len(glob.glob(QUOTE_GLOB))),
           "results_finalized_binary": int(len(rdf))}
    cov["quote_rows_total"] = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0])
    row = con.execute(f"""
        SELECT count(DISTINCT q.ticker) legs,
               count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.game_start_utc IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """).fetchdf().iloc[0]
    cov["joined_legs_dec"] = int(row["legs"])
    cov["joined_et_dates_dec"] = int(row["dates"])
    cov["full_f3_coverage_gate"] = bool(cov["joined_et_dates_dec"] >= 15 and cov["joined_legs_dec"] >= 23000)
    con.close()
    return cov


# ---------------------------------------------------------------------------
# historical panel
# ---------------------------------------------------------------------------
def build_hist_panel(cons, box_pg, crew_hist, shot_true, meta):
    base = pd.read_parquet(BASE_PATH).copy()
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["date_et"] = base["date_et"].astype(str).str[:10]
    base["nn"] = base["player"].map(norm_name)
    base = base[~base["date_et"].str[5:10].isin(NOV_EXCL)].copy()
    n_raw = len(base)
    num_cols = [c for c in base.columns if c not in ("event_id", "gid", "pid", "date_et", "season", "market",
                                                     "stat", "player", "team", "opp", "nn")]
    for c in num_cols:
        base[c] = pd.to_numeric(base[c], errors="coerce")
    base["home_flag"] = base["home"].fillna(0).astype(float)
    sp = base["spread_proxy_home"].fillna(0.0)
    base["abs_spread"] = base["blowout_proxy"].abs().fillna(sp.abs())
    base["team_spread"] = np.where(base["home_flag"] == 1, sp, -sp)
    base["y"] = base["over"].astype(float)
    base["p_B1_nv"] = base["nv_over"].clip(1e-6, 1 - 1e-6)
    base["ask"] = base["po"].clip(1e-4, 1 - 1e-4)

    # merge odds_hist consensus
    cons2 = cons[["event_id", "market", "nn", "line", "cons_over", "n_books", "overround_mean", "stat"]]
    cons2 = cons2.rename(columns={"stat": "stat_c", "n_books": "cons_books"})
    h = base.merge(cons2, left_on=["event_id", "market", "nn", "line"],
                   right_on=["event_id", "market", "nn", "line"], how="inner")
    h = h[h["stat"] == h["stat_c"]].copy()
    h["p_B1"] = h["cons_over"].clip(1e-4, 1 - 1e-4)
    n_matched = len(h)
    log(f"hist matched consensus rows={n_matched:,}/{n_raw:,} ({n_matched / n_raw:.4f})")

    # merge box rolling features (drop base dvp_posg per-stat cols to avoid name collision;
    # keep base dvp_posg_stat generic for EXIST_GRID)
    h["grid_dvp_posg_stat"] = np.nan
    for s_ in STATS:
        mm = h["stat"] == s_
        h.loc[mm, "grid_dvp_posg_stat"] = pd.to_numeric(h.loc[mm, f"dvp_posg_{s_}"], errors="coerce")
    h = h.drop(columns=[c for c in ["dvp_posg_pts", "dvp_posg_reb", "dvp_posg_ast", "dvp_posg_tpm"]
                        if c in h.columns], errors="ignore")
    bx_cols = ["gid", "pid", "roll_mean_pts", "roll_sd_pts", "roll_mean_reb", "roll_sd_reb",
               "roll_mean_ast", "roll_sd_ast", "roll_mean_tpm", "roll_sd_tpm", "roll_min_mean",
               "roll_p_min_lt24", "roll_n_prior", "roll_starter", "roll_p_pf36", "p_fta_rate",
               "shot_share3", "shot_3p_pct", "shot_3p_vol", "shot_opp_allow3pa",
               "shot_opp_allow3p_pct", "shot_opp_allow_blk", "shot_opp_allow_fta",
               "shot_fit_3", "shot_fit_rim", "shot_fit_fg3", "shot_fta_match",
               "dvp_pts", "dvp_reb", "dvp_ast", "dvp_tpm",
               "dvp_posg_pts", "dvp_posg_reb", "dvp_posg_ast", "dvp_posg_tpm",
               "opp_posg_pf_rate", "height_delta_pos", "opp_team_height_rel"]
    bxc = box_pg[bx_cols].copy()
    h = h.merge(bxc, on=["gid", "pid"], how="left")

    # stat-specific generic columns
    h["roll_mean_stat"] = np.nan
    h["roll_sd_stat"] = np.nan
    for s_ in STATS:
        mm = h["stat"] == s_
        h.loc[mm, "roll_mean_stat"] = h.loc[mm, f"roll_mean_{s_}"]
        h.loc[mm, "roll_sd_stat"] = h.loc[mm, f"roll_sd_{s_}"]
    h["roll_z"] = np.where(h["roll_sd_stat"].abs() > 1e-9,
                           (h["line"] - h["roll_mean_stat"]) / h["roll_sd_stat"], 0.0)
    # base z fallback where roll missing
    h["roll_z"] = pd.to_numeric(h["roll_z"], errors="coerce").fillna(h["z_mean"])
    h["roll_min_mean"] = h["roll_min_mean"].fillna(h["min_mean"])
    h["roll_p_min_lt24"] = h["roll_p_min_lt24"].fillna(h["p_min_lt24"])
    h["roll_n_prior"] = h["roll_n_prior"].fillna(h["n_prior"])
    h["roll_starter"] = h["roll_starter"].fillna(h["starter_pf"])
    h["roll_p_pf36"] = h["roll_p_pf36"].fillna(h["p_pf36"])
    h["p_fta_rate"] = h["p_fta_rate"].fillna(0.27)
    for s in STATS:
        h[f"dvp_posg_{s}"] = pd.to_numeric(h[f"dvp_posg_{s}"], errors="coerce").fillna(h["grid_dvp_posg_stat"])
        h[f"dvp_{s}"] = pd.to_numeric(h[f"dvp_{s}"], errors="coerce").fillna(h["dvp_stat"])
    h["dvp_dyn"] = np.nan
    h["dvp_posg_dyn"] = np.nan
    for s in STATS:
        mm = h["stat"] == s
        h.loc[mm, "dvp_dyn"] = h.loc[mm, f"dvp_{s}"]
        h.loc[mm, "dvp_posg_dyn"] = h.loc[mm, f"dvp_posg_{s}"]
    # Existing grid features: use base dvp_stat and dvp_posg_stat (matches fs_nba_base)
    h["dvp_stat_grid"] = h["dvp_stat"]
    h["dvp_posg_stat_grid"] = h["grid_dvp_posg_stat"]
    h["dvp_stat_new"] = h["dvp_dyn"].fillna(h["dvp_stat"])
    h["dvp_posg_stat_new"] = h["dvp_posg_dyn"].fillna(h["grid_dvp_posg_stat"])
    h["posg_def_ratio"] = h["dvp_posg_stat_new"] / h["dvp_stat_new"].replace(0, np.nan)
    h["posg_def_ratio"] = h["posg_def_ratio"].fillna(1.0)
    sc_fill = meta["shot_audit"]["fallback_constants"]
    fill_map = {
        "shot_share3": sc_fill["true_share3"], "shot_3p_pct": sc_fill["true_opp_allow_fg3"],
        "shot_3p_vol": 0.0, "shot_opp_allow3pa": sc_fill["true_opp_allow3"],
        "shot_opp_allow3p_pct": sc_fill["true_opp_allow_fg3"],
        "shot_opp_allow_blk": 0.05, "shot_opp_allow_fta": 0.25,
        "shot_fit_3": 0.0, "shot_fit_rim": 0.0, "shot_fit_fg3": 0.0,
        "shot_fta_match": 0.27 * 0.25, "opp_posg_pf_rate": 1.0,
        "height_delta_pos": 0.0, "opp_team_height_rel": 0.0,
    }
    for c_, v_ in fill_map.items():
        if c_ in h.columns:
            h[c_] = pd.to_numeric(h[c_], errors="coerce").fillna(v_)

    # crew
    h = h.merge(crew_hist, on="gid", how="left")
    lm = meta["crew_audit"]["league_means"]
    for c in ["crew_foul100", "crew_fta100", "crew_home_bias", "crew_pace"]:
        fillv = {"crew_foul100": lm["foul100"], "crew_fta100": lm["fta100"],
                 "crew_home_bias": lm["home_bias"], "crew_pace": lm["pace_g"]}[c]
        h[c] = pd.to_numeric(h[c], errors="coerce").fillna(fillv)
    h["crew_known"] = pd.to_numeric(h.get("crew_known"), errors="coerce").fillna(0.0)
    h["crew_x_p_fta"] = (h["crew_fta100"] - lm["fta100"]) * (h["p_fta_rate"] - 0.27)
    h["crew_x_p_pf36"] = (h["crew_foul100"] - lm["foul100"]) * (h["roll_p_pf36"] - 2.9)

    # true shot
    st_cols = ["gid", "pid", "true_share3", "true_rimshare", "true_midshare", "true_dist",
               "true_opp_allow3", "true_opp_allow_fg3", "true_opp_allow_rimfg",
               "true_opp_allow_fgmid", "true_opp_dist", "true_opp_allow_fg",
               "true_spatial_fit", "true_dist_gap", "true_zone_edge", "true_prior_games"]
    h = h.merge(shot_true[st_cols], on=["gid", "pid"], how="left")
    h["true_prior_games"] = pd.to_numeric(h["true_prior_games"], errors="coerce").fillna(0.0)
    h["shot_true_available"] = ((h["season"] == "2025-26") & (h["true_prior_games"] >= 3)).astype(int)
    sc = meta["shot_audit"]["fallback_constants"]
    for c, v in sc.items():
        h[c] = pd.to_numeric(h[c], errors="coerce").fillna(v)

    # jetlag composites
    h["jetlag"] = h["travel_miles"] / 1000.0 + 0.5 * h["tz_shift"].abs()
    h["jetlag_x_b2b"] = h["jetlag"] * h["b2b"]
    h["tz_abs"] = h["tz_shift"].abs()
    h["alt_x_b2b"] = h["altitude_visitor"] * h["b2b"]
    # fill travel/tz/rest nulls with medians
    for c in ["travel_miles", "tz_shift", "rest_days", "opp_rest_days", "rest_adv"]:
        h[c] = pd.to_numeric(h[c], errors="coerce")
        h[c] = h[c].fillna(float(h[c].median()) if h[c].notna().any() else 0.0)
    for c in ["b2b", "opp_b2b", "three_in_four", "four_in_six", "five_in_eight", "games_last7",
              "altitude_visitor", "home_flag", "starter_pf", "blowout_sens",
              "blowout_rate_prior", "t_blowout_game", "t_garbage_game", "pace_game"]:
        h[c] = pd.to_numeric(h[c], errors="coerce").fillna(0.0)
    # stat dummies
    for s in STATS:
        h[f"stat_{s}"] = (h["stat"] == s).astype(float)
    h["stat"] = h["stat"].astype(str)
    h["season"] = h["season"].astype(str)
    h["date"] = h["date_et"]
    audit = {
        "rows_base_after_nov_excl": int(n_raw), "rows_matched_consensus": int(n_matched),
        "match_rate": float(n_matched / n_raw), "seasons": {str(k): int(v) for k, v in h["season"].value_counts().items()},
        "games": int(h["gid"].nunique()), "dates": int(h["date_et"].nunique()),
        "stats": {str(k): int(v) for k, v in h["stat"].value_counts().items()},
        "consensus_books_mean": float(h["cons_books"].mean()),
        "nv_vs_cons_abs_diff_mean": float((h["nv_over"] - h["cons_over"]).abs().mean()),
        "nv_vs_cons_corr": float(h["nv_over"].corr(h["cons_over"])),
        "shot_true_2025_26_avail": int(h["shot_true_available"].sum()),
        "crew_known_rate": float((h["crew_known"] == 1).mean()),
        "feature_nonnull": {c: float(pd.to_numeric(h[c], errors="coerce").notna().mean()) for c in
                            ["roll_mean_stat", "roll_sd_stat", "shot_fit_3", "crew_x_p_fta",
                             "posg_def_ratio", "jetlag", "p_fta_rate", "true_share3"]},
    }
    return h, audit


# ---------------------------------------------------------------------------
# F3 panel
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "finalized_binary": 0}
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk = str(o.get("ticker", ""))
            rr = str(o.get("result", "")).lower()
            if o.get("status") == "finalized" and rr in ("yes", "no") and tk:
                res[tk] = 1 if rr == "yes" else 0
                counts[rr] += 1
                counts["finalized_binary"] += 1
    return res, counts


def build_f3_panel(box_pg, crew_f3, shot_true, meta, sched):
    res_map, res_counts = load_results_map()
    rdf = pd.DataFrame({"ticker": list(res_map.keys()), "y_yes": list(res_map.values())})
    con = duckdb.connect()
    con.execute("SET memory_limit='800MB'")
    con.execute("SET threads=2")
    con.register("res", rdf)
    series_sql = ",".join(f"'{s}'" for s in SERIES)
    entry = con.execute(f"""
    WITH q AS (
     SELECT ticker, side, series, line, player, team, game_key, game_id, snapshot_ts_utc,
            game_start_utc, minutes_to_tip, bid, ask, proj_minutes,
     ROW_NUMBER() OVER (PARTITION BY ticker, side
        ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
     FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
     WHERE sport='NBA' AND series IN ({series_sql}) AND side IN ('yes','no') AND pregame
      AND ask_valid AND bid>0 AND ask>0 AND ask<1 AND (ask-bid)>=0 AND (ask-bid)<={SPREAD_MAX}
      AND minutes_to_tip>5 AND minutes_to_tip<400 AND game_start_utc IS NOT NULL
    )
    SELECT * EXCLUDE (rn) FROM q WHERE rn=1
    """).df()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(
        ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31")].copy()
    entry = entry[~entry["date"].str[5:10].isin(NOV_EXCL)].copy()
    entry = entry.merge(rdf, on="ticker", how="inner")
    entry["side_l"] = entry["side"].astype(str).str.lower()
    yes = entry[entry["side_l"] == "yes"].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).copy()
    no = entry[entry["side_l"] == "no"].rename(columns={"bid": "no_bid", "ask": "no_ask"}).copy()
    x = yes[["ticker", "series", "line", "player", "team", "game_key", "game_id", "date",
             "minutes_to_tip", "yes_bid", "yes_ask", "proj_minutes", "y_yes"]].merge(
        no[["ticker", "no_bid", "no_ask"]], on="ticker", how="inner")
    x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
          ((x["yes_ask"] - x["yes_bid"]) <= SPREAD_MAX + 1e-9) &
          ((x["no_ask"] - x["no_bid"]) <= SPREAD_MAX + 1e-9)].copy()
    x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
    x["team_n"] = x["team"].map(norm_team)
    x["nn"] = x["player"].map(norm_name)
    x["d50"] = (x["mid_yes"] - 0.5).abs()
    x = x.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
    main = x.groupby(["date", "game_key", "series", "player", "team"], sort=False).head(1)[
        ["date", "game_key", "series", "player", "team", "line"]].rename(columns={"line": "main_line"})
    x = x.merge(main, on=["date", "game_key", "series", "player", "team"], how="left")
    x = x[x["line"] == x["main_line"]].copy()
    con.close()
    log(f"F3 quote entry rows={len(x):,}, series={x['series'].value_counts().to_dict()}")

    # box mapping via raw boxes (names)
    pg_raw, _ = M.parse_raw_boxes()
    pg_raw = pg_raw.copy()
    pg_raw["gid"] = pg_raw["gid"].astype(str)
    pg_raw["pid"] = pg_raw["pid"].astype(str)
    pg_raw["date_et"] = pg_raw["date_et"].astype(str).str[:10]
    pg_raw["team_n"] = pg_raw["team"].map(norm_team)
    pg_raw["nn"] = pg_raw["name"].map(norm_name)
    raw_map, raw_dup = {}, {}
    for r in pg_raw.itertuples(index=False):
        raw_map.setdefault((str(r.date_et), norm_name(getattr(r, "name", ""))), r)
        raw_dup[(str(r.date_et), norm_name(getattr(r, "name", "")), norm_team(r.team))] = r
    recs = []
    n_un = n_dnp = 0
    for r in x.itertuples(index=False):
        nn = norm_name(getattr(r, "player", ""))
        br = raw_map.get((str(r.date), nn))
        if br is None:
            br = raw_dup.get((str(r.date), nn, norm_team(getattr(r, "team", ""))))
        if br is None:
            n_un += 1
            continue
        if int(br.played) != 1:
            n_dnp += 1
            continue
        recs.append(dict(
            ticker=str(r.ticker), gid=str(br.gid), pid=str(br.pid), date=str(r.date),
            player=str(r.player), nn=nn, team=norm_team(br.team), opp=norm_team(br.opp),
            series=str(r.series), stat=SERIES_STAT[str(r.series)], line=float(r.line),
            ask=float(r.yes_ask), bid=float(r.yes_bid), mid_yes=float(r.mid_yes),
            y=float(r.y_yes), proj_minutes=float(r.proj_minutes),
            minutes_to_tip=float(r.minutes_to_tip), posg=str(br.posg),
            starter_raw=int(br.starter), game_key=str(r.game_key), game_id=str(r.game_id),
            box_date=str(br.date_et),
        ))
    f3 = pd.DataFrame(recs)
    log(f"F3 box matched={len(f3):,}, unmatched={n_un}, dnp_excluded={n_dnp}")

    # merge box_pg feature columns
    bx_cols = ["gid", "pid", "roll_mean_pts", "roll_sd_pts", "roll_mean_reb", "roll_sd_reb",
               "roll_mean_ast", "roll_sd_ast", "roll_mean_tpm", "roll_sd_tpm", "roll_min_mean",
               "roll_p_min_lt24", "roll_n_prior", "roll_starter", "roll_p_pf36", "p_fta_rate",
               "shot_share3", "shot_3p_pct", "shot_3p_vol", "shot_opp_allow3pa",
               "shot_opp_allow3p_pct", "shot_opp_allow_blk", "shot_opp_allow_fta",
               "shot_fit_3", "shot_fit_rim", "shot_fit_fg3", "shot_fta_match",
               "dvp_pts", "dvp_reb", "dvp_ast", "dvp_tpm",
               "dvp_posg_pts", "dvp_posg_reb", "dvp_posg_ast", "dvp_posg_tpm",
               "opp_posg_pf_rate", "height_delta_pos", "opp_team_height_rel",
               "t_pace", "pace_game", "t_blowout_game", "t_garbage_game", "blowout_rate_prior"]
    f3 = f3.merge(box_pg[bx_cols].drop_duplicates(["gid", "pid"]), on=["gid", "pid"], how="left")
    for s in STATS:
        f3[f"roll_mean_{s}"] = pd.to_numeric(f3[f"roll_mean_{s}"], errors="coerce")
        f3[f"roll_sd_{s}"] = pd.to_numeric(f3[f"roll_sd_{s}"], errors="coerce")
    f3["roll_mean_stat"] = np.nan
    f3["roll_sd_stat"] = np.nan
    for s in STATS:
        mm = f3["stat"] == s
        f3.loc[mm, "roll_mean_stat"] = f3.loc[mm, f"roll_mean_{s}"]
        f3.loc[mm, "roll_sd_stat"] = f3.loc[mm, f"roll_sd_{s}"]
    f3["roll_z"] = np.where(f3["roll_sd_stat"].abs() > 1e-9,
                            (f3["line"] - f3["roll_mean_stat"]) / f3["roll_sd_stat"], 0.0)
    f3["roll_min_mean"] = f3["roll_min_mean"]
    f3["roll_p_min_lt24"] = f3["roll_p_min_lt24"]
    f3["roll_n_prior"] = f3["roll_n_prior"]
    f3["roll_starter"] = f3["roll_starter"]
    f3["roll_p_pf36"] = f3["roll_p_pf36"]
    f3["dvp_stat_new"] = np.nan
    f3["dvp_posg_stat_new"] = np.nan
    for s in STATS:
        mm = f3["stat"] == s
        f3.loc[mm, "dvp_stat_new"] = f3.loc[mm, f"dvp_{s}"]
        f3.loc[mm, "dvp_posg_stat_new"] = f3.loc[mm, f"dvp_posg_{s}"]
    f3["posg_def_ratio"] = f3["dvp_posg_stat_new"] / f3["dvp_stat_new"].replace(0, np.nan)

    # prior season distributions for base/grid
    pdist, starter_rate, pf36_25 = prior_season_player_dist()
    f3["min_mean"] = np.nan
    f3["sd_stat"] = np.nan
    f3["mean_stat"] = np.nan
    f3["p_min_lt24"] = np.nan
    for s in STATS:
        m = f3["stat"] == s
        d = pdist[s]
        f3.loc[m, "min_mean"] = f3.loc[m, "pid"].map(d["min_mean"])
        f3.loc[m, "sd_stat"] = f3.loc[m, "pid"].map(d["sd_stat"])
        f3.loc[m, "mean_stat"] = f3.loc[m, "pid"].map(d["mean_stat"])
        f3.loc[m, "p_min_lt24"] = f3.loc[m, "pid"].map(d["p_min_lt24"])
    f3["min_mean"] = f3["min_mean"].fillna(f3["proj_minutes"])
    f3["sd_stat"] = f3["sd_stat"].fillna(4.0).clip(lower=1.0)
    f3["z_mean"] = ((f3["line"] - f3["mean_stat"]) / f3["sd_stat"]).fillna(0.0)
    f3["p_min_lt24"] = f3["p_min_lt24"].fillna(0.5)
    f3["prior_starter_rate"] = f3["pid"].map(starter_rate)
    f3["starter_pf"] = np.where(f3["prior_starter_rate"].notna(),
                                 (f3["prior_starter_rate"] >= 0.5).astype(float),
                                 (f3["proj_minutes"] >= 24).astype(float))
    f3["role_starter"] = f3["starter_pf"]
    f3["roll_mean_stat"] = f3["roll_mean_stat"].fillna(f3["mean_stat"]).fillna(f3["line"])
    f3["roll_sd_stat"] = f3["roll_sd_stat"].fillna(f3["sd_stat"])
    f3["roll_min_mean"] = f3["roll_min_mean"].fillna(f3["min_mean"])
    f3["roll_p_min_lt24"] = f3["roll_p_min_lt24"].fillna(f3["p_min_lt24"])
    f3["roll_n_prior"] = f3["roll_n_prior"].fillna(0.0)
    f3["roll_starter"] = f3["roll_starter"].fillna(f3["starter_pf"])
    f3["p_fta_rate"] = f3["p_fta_rate"].fillna(0.27)
    f3["roll_p_pf36"] = f3["roll_p_pf36"].fillna(f3["pid"].map(pf36_25)).fillna(2.9)
    f3["n_prior"] = f3["roll_n_prior"]
    # F3 existing grid dvp features: use box rolling; fallback 1.0
    f3["dvp_stat"] = f3["dvp_stat_new"].fillna(1.0)
    f3["dvp_posg_stat"] = f3["dvp_posg_stat_new"].fillna(1.0)
    f3["posg_def_ratio"] = f3["posg_def_ratio"].fillna(1.0)

    # schedule features
    st = sched.copy()
    st["gid"] = st["gid"].astype(str)
    st["team"] = st["team"].map(norm_team)
    st["opp"] = st["opp"].map(norm_team)
    sch = st.rename(columns={"rest_days": "rest_days", "b2b": "b2b"})
    f3 = f3.merge(sch[["gid", "team", "home_flag", "rest_days", "b2b", "three_in_four",
                       "four_in_six", "five_in_eight", "games_last7", "travel_miles",
                       "tz_shift", "altitude_visitor"]], on=["gid", "team"], how="left")
    opp_sch = sch[["gid", "team", "rest_days", "b2b"]].rename(
        columns={"team": "opp", "rest_days": "opp_rest_days", "b2b": "opp_b2b"})
    f3 = f3.merge(opp_sch, on=["gid", "opp"], how="left")
    for c in ["home_flag", "rest_days", "b2b", "three_in_four", "four_in_six", "five_in_eight",
              "games_last7", "travel_miles", "tz_shift", "altitude_visitor", "opp_rest_days",
              "opp_b2b"]:
        f3[c] = pd.to_numeric(f3[c], errors="coerce").fillna(0.0)
    f3["rest_adv"] = f3["rest_days"] - f3["opp_rest_days"]

    # KXNBASPREAD for abs_spread / team_spread
    con = duckdb.connect()
    con.execute("SET memory_limit='600MB'")
    con.execute("SET threads=2")
    sp = con.execute(f"""
        WITH s AS (
            SELECT ticker, game_id, line, bid, ask,
                   ROW_NUMBER() OVER (PARTITION BY ticker
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBASPREAD' AND side='yes' AND pregame AND ask_valid
              AND line IS NOT NULL AND game_id IS NOT NULL AND minutes_to_tip > 5
              AND bid > 0 AND ask > 0 AND ask < 1
        )
        SELECT ticker, game_id, line, (bid + ask) / 2.0 AS mid FROM s WHERE rn = 1
    """).df()
    con.close()
    if len(sp):
        sp["fav_raw"] = sp["ticker"].str.split("-").str[-1].str.replace(r"[0-9]+$", "", regex=True)
        sp["fav_team"] = sp["fav_raw"].map(norm_team)
        sp["line"] = pd.to_numeric(sp["line"], errors="coerce")
        sp["d50"] = (sp["mid"] - 0.5).abs()
        sp = sp.sort_values(["game_id", "d50", "line"]).drop_duplicates("game_id")
        spg = sp[["game_id", "line", "fav_team"]].rename(columns={"line": "abs_spread"})
        f3["abs_spread"] = f3["game_id"].map(spg.set_index("game_id")["abs_spread"].to_dict())
        f3["fav_team"] = f3["game_id"].map(spg.set_index("game_id")["fav_team"].to_dict())
        med_sp = float(pd.to_numeric(spg["abs_spread"], errors="coerce").median())
    else:
        f3["abs_spread"] = np.nan
        f3["fav_team"] = ""
        med_sp = 7.0
    f3["abs_spread"] = pd.to_numeric(f3["abs_spread"], errors="coerce").fillna(med_sp)
    f3["team_spread"] = np.where(f3["team"].astype(str) == f3["fav_team"].astype(str),
                                 f3["abs_spread"], -f3["abs_spread"])

    # blowout_sens proxy
    bsp = blowout_sens_proxy(box_pg)
    bsp["gid"] = bsp["gid"].astype(str)
    bsp["pid"] = bsp["pid"].astype(str)
    f3 = f3.merge(bsp, on=["gid", "pid"], how="left")
    f3["blowout_sens"] = pd.to_numeric(f3["blowout_sens_proxy"], errors="coerce").fillna(0.0)
    for c in ["blowout_rate_prior", "t_blowout_game", "t_garbage_game", "pace_game"]:
        f3[c] = pd.to_numeric(f3[c], errors="coerce").fillna(0.0)

    sc_fill = meta["shot_audit"]["fallback_constants"]
    fill_map_f3 = {
        "shot_share3": sc_fill["true_share3"], "shot_3p_pct": sc_fill["true_opp_allow_fg3"],
        "shot_3p_vol": 0.0, "shot_opp_allow3pa": sc_fill["true_opp_allow3"],
        "shot_opp_allow3p_pct": sc_fill["true_opp_allow_fg3"],
        "shot_opp_allow_blk": 0.05, "shot_opp_allow_fta": 0.25,
        "shot_fit_3": 0.0, "shot_fit_rim": 0.0, "shot_fit_fg3": 0.0,
        "shot_fta_match": 0.27 * 0.25, "opp_posg_pf_rate": 1.0,
        "height_delta_pos": 0.0, "opp_team_height_rel": 0.0,
    }
    for c_, v_ in fill_map_f3.items():
        if c_ in f3.columns:
            f3[c_] = pd.to_numeric(f3[c_], errors="coerce").fillna(v_)

    # crew F3
    f3 = f3.merge(crew_f3, on="gid", how="left")
    lm = meta["crew_audit"]["league_means"]
    for c in ["crew_foul100", "crew_fta100", "crew_home_bias", "crew_pace"]:
        fillv = {"crew_foul100": lm["foul100"], "crew_fta100": lm["fta100"],
                 "crew_home_bias": lm["home_bias"], "crew_pace": lm["pace_g"]}[c]
        f3[c] = pd.to_numeric(f3[c], errors="coerce").fillna(fillv)
    f3["crew_known"] = pd.to_numeric(f3.get("crew_known"), errors="coerce").fillna(0.0)
    f3["crew_x_p_fta"] = (f3["crew_fta100"] - lm["fta100"]) * (f3["p_fta_rate"] - 0.27)
    f3["crew_x_p_pf36"] = (f3["crew_foul100"] - lm["foul100"]) * (f3["roll_p_pf36"] - 2.9)

    # true shot features
    st_cols = ["gid", "pid", "true_share3", "true_rimshare", "true_midshare", "true_dist",
               "true_opp_allow3", "true_opp_allow_fg3", "true_opp_allow_rimfg",
               "true_opp_allow_fgmid", "true_opp_dist", "true_opp_allow_fg",
               "true_spatial_fit", "true_dist_gap", "true_zone_edge", "true_prior_games"]
    f3 = f3.merge(shot_true[st_cols], on=["gid", "pid"], how="left")
    f3["true_prior_games"] = pd.to_numeric(f3["true_prior_games"], errors="coerce").fillna(0.0)
    sc = meta["shot_audit"]["fallback_constants"]
    for c, v in sc.items():
        f3[c] = pd.to_numeric(f3[c], errors="coerce").fillna(v)

    # jetlag
    f3["jetlag"] = f3["travel_miles"] / 1000.0 + 0.5 * f3["tz_shift"].abs()
    f3["jetlag_x_b2b"] = f3["jetlag"] * f3["b2b"]
    f3["tz_abs"] = f3["tz_shift"].abs()
    f3["alt_x_b2b"] = f3["altitude_visitor"] * f3["b2b"]

    # B1 close from sharp_event_odds
    con = duckdb.connect()
    con.execute("SET memory_limit='600MB'")
    con.execute("SET threads=2")
    sdf = con.execute(f"""
        SELECT player, market, point, outcome, price, bookmaker, commence_time
        FROM read_parquet('{SHARP_PATH}')
        WHERE sport='nba' AND player IS NOT NULL AND kind IN ('close','close_alts')
          AND market IN ('player_points','player_rebounds','player_assists','player_threes')
    """).df()
    con.close()
    f3["b1_close_over"] = np.nan
    f3["n_books_close"] = 0
    if len(sdf):
        sdf["date"] = pd.to_datetime(sdf["commence_time"], utc=True, errors="coerce").dt.tz_convert(
            ET).dt.strftime("%Y-%m-%d")
        sdf["nn"] = sdf["player"].map(norm_name)
        sdf["price"] = pd.to_numeric(sdf["price"], errors="coerce")
        sdf["imp"] = np.where(sdf["price"] > 0, 100.0 / (sdf["price"] + 100.0),
                              (-sdf["price"]) / ((-sdf["price"]) + 100.0))
        piv = sdf.pivot_table(index=["date", "nn", "market", "point", "bookmaker"],
                              columns="outcome", values="imp", aggfunc="mean").reset_index()
        if "Over" in piv.columns and "Under" in piv.columns:
            piv = piv.dropna(subset=["Over", "Under"])
            piv["novig_over"] = piv["Over"] / (piv["Over"] + piv["Under"])
            agg = piv.groupby(["date", "nn", "market", "point"], as_index=False).agg(
                b1_new=("novig_over", "median"), nb_new=("novig_over", "count"))
            agg["stat"] = agg["market"].map({v: k for k, v in STAT_MARKET.items()})
            agg = agg.rename(columns={"point": "line"})
            f3 = f3.merge(agg[["date", "nn", "stat", "line", "b1_new", "nb_new"]],
                          on=["date", "nn", "stat", "line"], how="left")
            f3["b1_close_over"] = pd.to_numeric(f3["b1_new"], errors="coerce")
            f3["n_books_close"] = pd.to_numeric(f3["nb_new"], errors="coerce").fillna(0).astype(int)
            f3 = f3.drop(columns=[c for c in ["b1_new", "nb_new"] if c in f3.columns])
    f3["b1_close_over"] = pd.to_numeric(f3["b1_close_over"], errors="coerce")

    # p_B1 = mid_yes; stat dummies
    f3["p_B1"] = f3["mid_yes"].clip(1e-4, 1 - 1e-4)
    f3["date_et"] = f3["date"]
    f3["season"] = "2026-27"
    for s in STATS:
        f3[f"stat_{s}"] = (f3["stat"] == s).astype(float)
    f3["stat"] = f3["stat"].astype(str)

    audit = {
        "entry_rows": int(len(x)), "matched_box": int(len(f3) + n_dnp),
        "unmatched_box": int(n_un), "dnp_excluded": int(n_dnp),
        "featured_rows": int(len(f3)), "featured_tickers": int(f3["ticker"].nunique()),
        "featured_et_dates": int(f3["date"].nunique()),
        "featured_games": int(f3["gid"].nunique()),
        "date_range": [str(f3["date"].min()), str(f3["date"].max())],
        "by_stat": {s: int((f3["stat"] == s).sum()) for s in STATS},
        "by_stat_dates": {s: int(f3.loc[f3["stat"] == s, "date"].nunique()) for s in STATS},
        "et_mismatch_quote_vs_box": int((f3["box_date"].astype(str) != f3["date"].astype(str)).sum()),
        "ask_all_rows": int(f3["ask"].between(ALL_LO, ALL_HI).sum()),
        "ask_all_dates": int(f3.loc[f3["ask"].between(ALL_LO, ALL_HI), "date"].nunique()),
        "ask35_70_rows": int(f3["ask"].between(ASK_LO, ASK_HI).sum()),
        "ask35_70_dates": int(f3.loc[f3["ask"].between(ASK_LO, ASK_HI), "date"].nunique()),
        "train_rows_1203_1210": int(f3["date"].between(F3_TRAIN_START, F3_TRAIN_END).sum()),
        "train_rows_1203_1210_all": int(((f3["date"] >= F3_TRAIN_START) & (f3["date"] <= F3_TRAIN_END)).sum()),
        "test_rows_1211_1227": int(f3["date"].between(F3_TEST_START, F3_TEST_END).sum()),
        "test_dates_all": int(f3.loc[f3["date"].between(F3_TEST_START, F3_TEST_END), "date"].nunique()),
        "test_rows_ask35_70": int((f3["date"].between(F3_TEST_START, F3_TEST_END) &
                                   f3["ask"].between(ASK_LO, ASK_HI)).sum()),
        "test_dates_ask35_70": int(f3.loc[f3["date"].between(F3_TEST_START, F3_TEST_END) &
                                        f3["ask"].between(ASK_LO, ASK_HI), "date"].nunique()),
        "b1_close_matched_rows": int(f3["b1_close_over"].notna().sum()),
        "b1_close_matched_dates": int(f3.loc[f3["b1_close_over"].notna(), "date"].nunique()),
        "b1_close_matched_by_stat": {s: int(f3.loc[f3["b1_close_over"].notna() & (f3["stat"] == s), "stat"].size) for s in STATS},
        "crew_known_rate": float((f3["crew_known"] == 1).mean()),
        "shot_true_prior_ge3_rate": float((f3["true_prior_games"] >= 3).mean()),
        "feature_nonnull": {c: float(pd.to_numeric(f3[c], errors="coerce").notna().mean()) for c in
                            ["roll_mean_stat", "shot_fit_3", "crew_x_p_fta", "posg_def_ratio",
                             "jetlag", "true_share3", "abs_spread", "t_pace"]},
    }
    return f3, audit


def main():
    meta = json.load(open(WORK / "features_meta.json"))
    box_pg = pd.read_parquet(WORK / "box_pg.parquet")
    crew_hist = pd.read_parquet(WORK / "crew_hist.parquet")
    crew_f3 = pd.read_parquet(WORK / "crew_f3.parquet")
    shot_true = pd.read_parquet(WORK / "shot_true.parquet")

    cons = build_odds_consensus()
    sched = build_schedule_table()
    cov = f3_full_coverage()
    log(f"F3 full coverage: {cov}")

    hist, hist_audit = build_hist_panel(cons, box_pg, crew_hist, shot_true, meta)
    hist.to_parquet(INPUTS / "hist_panel.parquet", index=False)
    log(f"hist panel saved rows={len(hist):,} cols={hist.shape[1]}")
    del hist

    f3, f3_audit = build_f3_panel(box_pg, crew_f3, shot_true, meta, sched)
    f3.to_parquet(INPUTS / "f3_panel.parquet", index=False)
    log(f"f3 panel saved rows={len(f3):,} cols={f3.shape[1]}")

    # S1 2025-26 supplementary shot-true availability
    s1_audit = {
        "defined": "train <=2025-12-31, test >=2026-01-01 within 2025-26; rows need shot_true_available==1",
    }
    out_meta = {"coverage_full": cov, "hist_audit": hist_audit, "f3_audit": f3_audit,
                "s1_audit": s1_audit, "features_meta": meta}
    json.dump(out_meta, open(INPUTS / "panels_meta.json", "w"), indent=2)
    log("panels stage complete")


if __name__ == "__main__":
    main()
