#!/usr/bin/env python3
"""GC-006 input builder: compact read-only exports of shared derived panels.

Only reads existing derived files (parquets are NOT in data/ DBs; no SQLite opened).
Writes only under research/freebuff_runs/gc006_work/inputs/.
"""
from __future__ import annotations

import json
import os
import sys
import time
import unicodedata
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gc006_common import INPUTS, ROOT, WORK, EXCL_DATES, MAX_DATE

T0 = time.time()
INPUTS.mkdir(parents=True, exist_ok=True)
ET = ZoneInfo("America/New_York")


def log(*a):
    print("[%5.1fs]" % (time.time() - T0), *a, flush=True)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = "".join(ch if ch.isalnum() else " " for ch in s)
    return " ".join(s.split())


def build_f3_legs():
    p = ROOT / "research/freebuff_runs/_fbq711_work/f3_panel.parquet"
    d = pd.read_parquet(p)
    keep = ["ticker", "side", "sport", "series", "market_type", "game_key", "player",
            "line", "bid", "ask", "mid", "mt", "date", "hit", "fair", "fee", "cost", "spread"]
    d = d[[c for c in keep if c in d.columns]].copy()
    d = d[(d["date"] <= MAX_DATE) & (~d["date"].isin(EXCL_DATES))].copy()
    d.to_parquet(INPUTS / "f3_legs.parquet", index=False)
    log("f3_legs", d.shape, "dates", d["date"].nunique(), d["date"].min(), d["date"].max())


def build_hist_main_legs():
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='600MB'; SET threads=1;")
    q = """
    SELECT sport, season, date, gid, entity, player_key, market, line, hit, ask, fair, price_source
    FROM read_parquet('research/runpod_gpu/batch16_build/data/fs_parlay_legs.parquet')
    WHERE alt_dist = 0 AND side = 'YES' AND sport IN ('NBA','NFL','NHL') AND hit IS NOT NULL
    """
    d = con.execute(q).df()
    d.to_parquet(INPUTS / "hist_main_legs.parquet", index=False)
    log("hist_main_legs", d.shape, d.groupby("sport").size().to_dict())
    con.close()


def build_nba_rungs():
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='600MB'; SET threads=1;")
    base = "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet"
    parts = []
    for k in range(1, 7):
        parts.append(f"""
        SELECT date_et, season, gid, player, market, stat, starter_pf, home, min_mean, pct_min24,
               min_actual, margin_actual, spread_proxy_home, blowout_proxy, blowout_rate_prior,
               alt_line_yes_{k} AS alt_line, p_implied_yes_{k} AS p_implied, hit_yes_{k} AS hit,
               {k} AS rung
        FROM read_parquet('{base}')
        WHERE p_implied_yes_{k} BETWEEN 0.85 AND 0.95 AND hit_yes_{k} IS NOT NULL
        """)
    q = " UNION ALL ".join(parts)
    d = con.execute(q).df()
    d.to_parquet(INPUTS / "nba_rungs.parquet", index=False)
    log("nba_rungs", d.shape, "dates", d["date_et"].nunique(), "seasons", d["season"].value_counts().to_dict())
    con.close()


def build_e2_aux():
    d = pd.read_parquet(ROOT / "research/matchup_features/cos095b_impact/cache/hist_players.parquet",
                        columns=["gid", "pid", "team", "opp", "date", "season", "posg", "starter",
                                 "min", "pts", "reb", "ast", "tpm", "margin"])
    d.to_parquet(INPUTS / "hist_players.parquet", index=False)
    log("hist_players", d.shape)

    gm = pd.read_parquet(ROOT / "research/matchup_features/cos095b_impact/cache/games.parquet")
    gm.to_parquet(INPUTS / "games_cache.parquet", index=False)
    log("games_cache", gm.shape)

    bx = pd.read_parquet(ROOT / "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet")
    bx = bx[["game_id", "date", "team", "pid", "player", "starter", "dnp", "minutes",
             "pts", "reb", "ast", "tpm", "team_pts", "opp", "opp_pts"]].copy()
    bx["game_id"] = bx["game_id"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx["nn"] = bx["player"].map(norm_name)
    bx.to_parquet(INPUTS / "nba_box_f3.parquet", index=False)
    log("nba_box_f3", bx.shape)

    # F3 NBA real-ask panel (fbq795) -> side-level rows joined to box + game spread
    fp = pd.read_parquet(ROOT / "research/freebuff_runs/fbq795_work/f3_panel.parquet")
    fp["gid"] = fp["gid"].astype(str)
    fp["pid"] = fp["pid"].astype(str)
    fp["slate_date"] = fp["slate_date"].astype(str)
    fp = fp[(fp["slate_date"] <= MAX_DATE) & (~fp["slate_date"].isin(EXCL_DATES))].copy()
    yes = fp[["ticker", "series", "market", "gid", "date", "slate_date", "line", "player", "nn", "pid",
              "team", "y", "yes_bid", "yes_ask", "minutes_to_tip", "injury_status"]].copy()
    yes["side"] = "yes"; yes["price"] = yes["yes_ask"]; yes["y_side"] = yes["y"]
    no = fp[["ticker", "series", "market", "gid", "date", "slate_date", "line", "player", "nn", "pid",
             "team", "y", "no_bid", "no_ask", "minutes_to_tip", "injury_status"]].copy()
    no["side"] = "no"; no["price"] = no["no_ask"]; no["y_side"] = 1.0 - no["y"]
    yes["qspread"] = fp["yes_ask"] - fp["yes_bid"]
    no["qspread"] = fp["no_ask"] - fp["no_bid"]
    sides = pd.concat([yes, no], ignore_index=True)
    sides = sides[(sides["price"] > 0) & (sides["price"] < 1) & (sides["qspread"] <= 0.05)].copy()

    # box join by gid+pid then gid+nn fallback
    bx1 = bx[["game_id", "pid", "nn", "starter", "dnp", "minutes", "team_pts", "opp_pts"]].rename(
        columns={"game_id": "gid", "starter": "starter_act", "dnp": "dnp_act", "minutes": "min_act",
                 "team_pts": "team_pts_act", "opp_pts": "opp_pts_act"})
    m = sides.merge(bx1, on=["gid", "pid"], how="left")
    miss = m["starter_act"].isna()
    if miss.any():
        bx2 = bx1.rename(columns={"pid": "pid2"})[["gid", "nn", "starter_act", "dnp_act", "min_act",
                                                    "team_pts_act", "opp_pts_act"]]
        m2 = m.loc[miss].drop(columns=["starter_act", "dnp_act", "min_act", "team_pts_act", "opp_pts_act"])
        m2 = m2.merge(bx2, on=["gid", "nn"], how="left")
        m = pd.concat([m.loc[~miss], m2], ignore_index=True)

    gm2 = gm[["gid", "home", "away", "hs", "aws", "spread_home", "total"]].copy()
    gm2["gid"] = gm2["gid"].astype(str)
    m = m.merge(gm2, on="gid", how="left")
    m["is_home"] = (m["team"].astype(str) == m["home"].astype(str)).astype(int)
    m["team_spread"] = np.where(m["is_home"] == 1, -m["spread_home"], m["spread_home"])
    m["abs_spread"] = np.abs(m["spread_home"])
    m["margin_team"] = np.where(m["is_home"] == 1, m["hs"] - m["aws"], m["aws"] - m["hs"])
    m["box_matched"] = m["starter_act"].notna().astype(int)
    m.to_parquet(INPUTS / "f3_nba_filter.parquet", index=False)
    log("f3_nba_filter", m.shape, "box_matched", int(m["box_matched"].sum()),
        "dates", m["slate_date"].nunique())


def build_e5_inputs():
    legacy = ROOT / "research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl"
    rows = []
    with open(legacy) as f:
        for line in f:
            r = json.loads(line)
            dt = str(r.get("date") or "")
            if dt < "2026-12-01" or dt > MAX_DATE:
                continue
            if r.get("sport") not in ("NBA", "NHL", "NFL"):
                continue
            if r.get("leg_type") not in ("game_team", "game_total"):
                continue
            if r.get("stat_family") not in ("ML", "Spread", "Total"):
                continue
            rows.append({k: r.get(k) for k in ("date", "sport", "game", "player", "team", "stat_family",
                                               "leg_type", "kalshi_ticker", "side", "bid", "ask",
                                               "quote_minutes_before_start", "outcome_hit")})
    leg = pd.DataFrame(rows)
    leg.to_parquet(INPUTS / "kalshi_game_legs_dec.parquet", index=False)
    log("kalshi_game_legs_dec", leg.shape, leg.groupby(["sport", "stat_family"]).size().to_dict())

    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='600MB'; SET threads=1;")
    q = """
    SELECT sport, snapshot_ts, event_id, commence_time, home_team, away_team, bookmaker, market,
           outcome, point, price
    FROM read_parquet('research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet')
    WHERE sport IN ('nba','nhl','nfl') AND bookmaker IN ('pinnacle','circasports')
    """
    bs = con.execute(q).df()
    bs.to_parquet(INPUTS / "book_sharp_snap.parquet", index=False)
    ev = bs[["sport", "event_id", "commence_time", "home_team", "away_team"]].drop_duplicates()
    ev.to_parquet(INPUTS / "book_events_dec.parquet", index=False)
    log("book_sharp_snap", bs.shape, "events", ev.shape)

    # all-book consensus sensitivity snapshot subset (same columns)
    q2 = """
    SELECT sport, snapshot_ts, event_id, home_team, away_team, bookmaker, market, outcome, point, price
    FROM read_parquet('research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet')
    WHERE sport IN ('nba','nhl','nfl')
    """
    ab = con.execute(q2).df()
    ab.to_parquet(INPUTS / "book_all_snap.parquet", index=False)
    log("book_all_snap", ab.shape)
    con.close()

    # historical score dispersion for distribution-based sharp fair on alt thresholds
    sig = {}
    for sp, path, cols in [
        ("NBA", ROOT / "research/runpod_gpu/batch19_build/data/nba_games.parquet", ("date", "home_score", "away_score")),
        ("NFL", ROOT / "research/runpod_gpu/batch19_build/data/nfl_games.parquet", ("gameday", "home_score", "away_score")),
        ("NHL", ROOT / "research/runpod_gpu/batch19_build/data/nhl_games.parquet", ("date", "home_score", "away_score")),
    ]:
        g = pd.read_parquet(path, columns=list(cols))
        g = g.dropna(subset=[cols[1], cols[2]])
        g = g[g[cols[0]].astype(str) <= "2026-06-30"]
        tot = (g[cols[1]] + g[cols[2]]).astype(float)
        mar = (g[cols[1]].astype(float) - g[cols[2]].astype(float))
        sig[sp] = dict(n=int(len(g)), total_mean=float(tot.mean()), total_sd=float(tot.std(ddof=1)),
                       margin_mean=float(mar.mean()), margin_sd=float(mar.std(ddof=1)),
                       date_min=str(g[cols[0]].min()), date_max=str(g[cols[0]].max()))
    with open(INPUTS / "sport_sigma.json", "w") as f:
        json.dump(sig, f, indent=2)
    log("sport_sigma", sig)


def build_e3_inputs():
    # period real-quote panel from shared period loader
    sys.path.insert(0, str(ROOT / "research/freebuff_runs/master_audit_work"))
    from period_loader import load_period_panel
    pp = load_period_panel()
    pp = pp[(pp["et_date"] <= MAX_DATE) & (~pp["et_date"].isin(EXCL_DATES))].copy()
    pp.to_parquet(INPUTS / "period_panel.parquet", index=False)
    log("period_panel", pp.shape, "dates", pp["et_date"].nunique(), pp["et_date"].min(), pp["et_date"].max())

    # full-game main total/spread Kalshi lines at T-60 for NBA/NHL (real asks)
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='500MB'; SET threads=1;")
    q = """
    WITH q AS (
      SELECT ticker, series, sport, line, game_key, game_start_utc, minutes_to_tip, side,
             bid, ask, (bid + ask) / 2.0 AS mid,
             timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS gst,
             ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY abs(minutes_to_tip - 60), snapshot_ts_utc) rn
      FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)
      WHERE series IN ('KXNBATOTAL','KXNHLTOTAL') AND side='yes' AND pregame AND ask_valid
        AND bid > 0 AND ask > 0 AND ask < 1 AND minutes_to_tip > 5 AND game_start_utc IS NOT NULL
    )
    SELECT split_part(game_key, '|', 2) AS ev_key, sport, series, ticker, line, bid, ask, mid,
           CAST(gst AS DATE) AS et_date_ts, split_part(game_key, '|', 2) AS game_key2
    FROM q WHERE rn = 1
    """
    fg = con.execute(q).df()
    fg["et_date"] = fg["et_date_ts"].astype(str)
    fg = fg[(fg["et_date"] <= MAX_DATE) & (~fg["et_date"].isin(EXCL_DATES))].copy()
    fg.to_parquet(INPUTS / "fg_total_lines.parquet", index=False)
    log("fg_total_lines", fg.shape, "events", fg["ev_key"].nunique())
    con.close()


def main():
    build_f3_legs()
    build_hist_main_legs()
    build_nba_rungs()
    build_e2_aux()
    build_e5_inputs()
    build_e3_inputs()
    log("DONE")


if __name__ == "__main__":
    main()
