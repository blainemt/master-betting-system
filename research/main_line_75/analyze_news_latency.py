#!/usr/bin/env python3
"""Fast single-pass GB-209 Round 4 News-Latency Repricing Measurement (< 2026-12-28).
Measures exact Kalshi (KXNBASPREAD in news_watch.db::quote) and Sportsbook (OddsAPI NBA spreads)
repricing latency, CLV, and realized win rate after timestamped NBA injury news shocks.
"""
import json, sqlite3
from pathlib import Path
import duckdb, numpy as np, pandas as pd

NW_DB = "file:/workspace/master-betting/data/edge_watch/news_watch.db?mode=ro"
LAKE = "/workspace/master-betting/data/lake/lake.duckdb"
HOLDOUT_START = "2026-12-28"
OUT_JSON = Path("/workspace/master-betting/research/main_line_75/news_latency_results.json")

NBA_ABBR = {
    "Atlanta Hawks":"ATL","Boston Celtics":"BOS","Brooklyn Nets":"BKN","Charlotte Hornets":"CHA",
    "Chicago Bulls":"CHI","Cleveland Cavaliers":"CLE","Dallas Mavericks":"DAL","Denver Nuggets":"DEN",
    "Detroit Pistons":"DET","Golden State Warriors":"GSW","Houston Rockets":"HOU","Indiana Pacers":"IND",
    "LA Clippers":"LAC","Los Angeles Clippers":"LAC","Los Angeles Lakers":"LAL","Memphis Grizzlies":"MEM",
    "Miami Heat":"MIA","Milwaukee Bucks":"MIL","Minnesota Timberwolves":"MIN","New Orleans Pelicans":"NOP",
    "New York Knicks":"NYK","Oklahoma City Thunder":"OKC","Orlando Magic":"ORL","Philadelphia 76ers":"PHI",
    "Phoenix Suns":"PHX","Portland Trail Blazers":"POR","Sacramento Kings":"SAC","San Antonio Spurs":"SAS",
    "Toronto Raptors":"TOR","Utah Jazz":"UTA","Washington Wizards":"WAS",
}

def main():
    con = sqlite3.connect(NW_DB, uri=True)
    # 1. Load NBA OUT/Doubtful/Scratch news (< 2026-12-28)
    news = pd.read_sql_query("""
        SELECT id, team, player, status, prev_status, espn_date, short_comment, first_seen
        FROM news
        WHERE sport = 'nba' AND first_seen < ?
          AND (UPPER(status) LIKE '%OUT%' OR UPPER(short_comment) LIKE '% OUT %'
               OR UPPER(short_comment) LIKE '%WILL NOT PLAY%' OR UPPER(short_comment) LIKE '%RULED OUT%'
               OR UPPER(short_comment) LIKE '%DOUBTFUL%' OR UPPER(short_comment) LIKE '%SCRATCH%')
        ORDER BY first_seen
    """, con, params=(HOLDOUT_START,))
    news["team_abbr"] = news["team"].map(NBA_ABBR)
    news["ts_utc"] = pd.to_datetime(news["first_seen"], utc=True, errors="coerce")
    news["espn_utc"] = pd.to_datetime(news["espn_date"], utc=True, errors="coerce")
    news["news_date"] = news["ts_utc"].dt.strftime("%Y-%m-%d")
    news = news.dropna(subset=["team_abbr", "ts_utc"]).sort_values("ts_utc").drop_duplicates(["player", "team_abbr", "news_date"], keep="first")

    # 2. Load NBA completed games & prior player PPG (to filter to meaningful rotation/star players >= 10 ppg!)
    dcon = duckdb.connect(LAKE, read_only=True)
    dcon.execute("SET memory_limit='2GB'; SET threads=2;")
    min_dt = news["news_date"].min()
    games = dcon.execute(f"""
        SELECT game_id, CAST(game_date AS VARCHAR) AS game_date,
               home_abbreviation AS home, away_abbreviation AS away,
               home_score, away_score, CAST(game_date_time AS VARCHAR) AS tip_utc
        FROM nba_schedule
        WHERE CAST(game_date AS VARCHAR) >= '{min_dt}' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
          AND home_score IS NOT NULL AND away_score IS NOT NULL
    """).df()
    games["tip_ts"] = pd.to_datetime(games["tip_utc"], utc=True, errors="coerce")

    # Player average minutes (pre-holdout) to classify starter/rotation vs bench
    pmin = dcon.execute(f"""
        SELECT athlete_display_name AS player, AVG(TRY_CAST(minutes AS DOUBLE)) AS avg_min, AVG(TRY_CAST(points AS DOUBLE)) AS avg_pts
        FROM nba_player_box
        WHERE CAST(game_date AS VARCHAR) >= '2026-10-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
          AND COALESCE(TRY_CAST(minutes AS DOUBLE), 0) > 0
        GROUP BY 1
    """).df().set_index("player").to_dict(orient="index")

    matched = []
    for n in news.itertuples(index=False):
        cand = games[((games["home"] == n.team_abbr) | (games["away"] == n.team_abbr)) & (games["tip_ts"] > n.ts_utc) & ((games["tip_ts"] - n.ts_utc) <= pd.Timedelta(hours=24))]
        if len(cand) == 0: continue
        g = cand.sort_values("tip_ts").iloc[0]
        is_home = (g["home"] == n.team_abbr)
        opp_team = g["away"] if is_home else g["home"]
        pinfo = pmin.get(n.player, {})
        matched.append({
            "news_id": int(n.id), "player": n.player, "avg_min": round(float(pinfo.get("avg_min", 0.0)), 1),
            "avg_pts": round(float(pinfo.get("avg_pts", 0.0)), 1),
            "team": n.team_abbr, "opp": opp_team, "is_home_injured": is_home,
            "news_ts": n.ts_utc, "tip_ts": g["tip_ts"],
            "mins_before_tip": round((g["tip_ts"] - n.ts_utc).total_seconds() / 60.0, 1),
            "game_date": g["game_date"], "home": g["home"], "away": g["away"],
            "home_score": int(g["home_score"]), "away_score": int(g["away_score"]),
            "opp_won": int(g["away_score"] > g["home_score"]) if is_home else int(g["home_score"] > g["away_score"]),
        })
    mdf = pd.DataFrame(matched)
    print(f"Pre-tip matched NBA OUT/Doubtful shocks: {len(mdf)} (rotation >=20m: {(mdf['avg_min']>=20).sum()})", flush=True)

    # 3. Single-pass load of KXNBASPREAD quotes (< 2026-12-28)
    qdf = pd.read_sql_query("""
        SELECT ticker, event_ticker, yes_bid, yes_ask, fetched_at
        FROM quote
        WHERE series = 'KXNBASPREAD' AND fetched_at < ?
    """, con, params=(HOLDOUT_START,))
    con.close()
    qdf["q_ts"] = pd.to_datetime(qdf["fetched_at"], utc=True, errors="coerce")
    qdf["mid"] = 0.5 * (qdf["yes_bid"].fillna(qdf["yes_ask"]) + qdf["yes_ask"].fillna(qdf["yes_bid"]))
    # Group by event_ticker for O(1) lookup
    q_by_ev = {ev: g.sort_values("q_ts") for ev, g in qdf.groupby("event_ticker", sort=False)}
    print(f"Loaded {len(qdf):,} KXNBASPREAD ticks across {len(q_by_ev)} events", flush=True)

    kalshi_moves = []
    for row in mdf.itertuples(index=False):
        dt = pd.to_datetime(row.game_date)
        tag = dt.strftime("%y%b%d").upper()
        # Event ticker is KXNBASPREAD-26DEC27AWYHOM
        ev_key = f"KXNBASPREAD-{tag}{row.away}{row.home}"
        ev_df = q_by_ev.get(ev_key)
        if ev_df is None:
            # Try +/- 1 day UTC tag
            for off in [-1, 1]:
                alt = f"KXNBASPREAD-{(dt + pd.Timedelta(days=off)).strftime('%y%b%d').upper()}{row.away}{row.home}"
                if alt in q_by_ev:
                    ev_df = q_by_ev[alt]; break
        if ev_df is None: continue
        # Pick the liquid main-line rung for the OPPONENT team (ticker contains -{opp}) closest to 0.50 at t0!
        opp_df = ev_df[ev_df["ticker"].str.contains(f"-{row.opp}", regex=False)]
        if len(opp_df) == 0: continue
        win = opp_df[(opp_df["q_ts"] >= row.news_ts - pd.Timedelta(minutes=20)) & (opp_df["q_ts"] <= min(row.tip_ts, row.news_ts + pd.Timedelta(minutes=120)))]
        if len(win) < 4: continue
        pre_all = win[win["q_ts"] <= row.news_ts + pd.Timedelta(minutes=1)]
        if len(pre_all) == 0: continue
        # Choose ticker whose pre-news mid is closest to 0.50
        last_pre = pre_all.groupby("ticker").tail(1)
        best_tk = last_pre.iloc[(last_pre["mid"] - 0.50).abs().argsort().iloc[0]]["ticker"]
        tk_df = win[win["ticker"] == best_tk].copy()
        tk_df["dt_min"] = (tk_df["q_ts"] - row.news_ts).dt.total_seconds() / 60.0
        pre = tk_df[tk_df["dt_min"] <= 1.0]
        post = tk_df[tk_df["dt_min"] > 1.0]
        if len(pre) == 0 or len(post) == 0: continue
        mid0 = float(pre.iloc[-1]["mid"])
        ask0 = float(pre.iloc[-1]["yes_ask"])
        mid_end = float(post.iloc[-1]["mid"])
        clv = (mid_end - mid0) * 100.0
        t50, t90 = np.nan, np.nan
        if clv >= 1.5:
            h50 = post[post["mid"] >= mid0 + 0.5 * (mid_end - mid0)]
            h90 = post[post["mid"] >= mid0 + 0.9 * (mid_end - mid0)]
            if len(h50): t50 = float(h50.iloc[0]["dt_min"])
            if len(h90): t90 = float(h90.iloc[0]["dt_min"])
        # Parse spread rung from ticker (e.g. -OKC4 -> opponent -4.5 or -3.5)
        import re
        m_num = re.search(r"([0-9]+)$", best_tk)
        rung = float(m_num.group(1)) + 0.5 if m_num else np.nan
        opp_margin = (row.away_score - row.home_score) if row.is_home_injured else (row.home_score - row.away_score)
        opp_covered_rung = int(opp_margin > rung) if np.isfinite(rung) else None
        kalshi_moves.append({
            "game_date": row.game_date, "player": row.player, "avg_min": row.avg_min, "avg_pts": row.avg_pts,
            "team": row.team, "opp": row.opp, "ticker": best_tk,
            "mid_t0": round(mid0, 4), "ask_t0": round(ask0, 4), "mid_end": round(mid_end, 4),
            "clv_cents": round(clv, 2), "t50_min": round(t50, 2) if np.isfinite(t50) else None,
            "t90_min": round(t90, 2) if np.isfinite(t90) else None,
            "opp_covered_rung": opp_covered_rung, "mins_before_tip": row.mins_before_tip,
        })

    kdf = pd.DataFrame(kalshi_moves)
    k_sum = {"kalshi_spread_events": len(kdf)}
    if len(kdf):
        big = kdf[kdf["clv_cents"] >= 1.5]
        rot = kdf[kdf["avg_min"] >= 20.0]
        k_sum.update({
            "mean_clv_cents_all": round(float(kdf["clv_cents"].mean()), 2),
            "mean_clv_cents_rot20m": round(float(rot["clv_cents"].mean()), 2) if len(rot) else None,
            "n_rot20m": int(len(rot)),
            "n_moves_ge_1_5c": int(len(big)),
            "median_t50_min": round(float(big["t50_min"].dropna().median()), 2) if len(big["t50_min"].dropna()) else None,
            "median_t90_min": round(float(big["t90_min"].dropna().median()), 2) if len(big["t90_min"].dropna()) else None,
            "hit_rate_all": round(float(kdf["opp_covered_rung"].dropna().mean()), 4),
            "avg_implied_p_all": round(float(kdf["mid_t0"].mean()), 4),
            "hit_rate_rot20m": round(float(rot["opp_covered_rung"].dropna().mean()), 4) if len(rot) else None,
            "implied_p_rot20m": round(float(rot["mid_t0"].mean()), 4) if len(rot) else None,
            "hit_rate_big_move": round(float(big["opp_covered_rung"].dropna().mean()), 4) if len(big) else None,
            "implied_p_big_move": round(float(big["mid_t0"].mean()), 4) if len(big) else None,
        })
    print("=== KALSHI KXNBASPREAD REPRICING SUMMARY ===", flush=True)
    print(json.dumps(k_sum, indent=2), flush=True)

    # 4. Sportsbook (OddsAPI NBA spreads) repricing
    oa = dcon.execute(f"""
        SELECT event_id, home_team, away_team, snapshot_ts, MEDIAN(point) AS med_home_spread
        FROM oddsapi_nba_game_snapshots
        WHERE commence_time >= '{min_dt}' AND commence_time < '{HOLDOUT_START}'
          AND snapshot_ts < commence_time AND market = 'spreads' AND outcome = home_team AND point IS NOT NULL
        GROUP BY event_id, home_team, away_team, snapshot_ts
        ORDER BY event_id, snapshot_ts
    """).df()
    oa["h_abbr"] = oa["home_team"].map(NBA_ABBR)
    oa["a_abbr"] = oa["away_team"].map(NBA_ABBR)
    oa["snap_ts"] = pd.to_datetime(oa["snapshot_ts"], utc=True, errors="coerce")

    sb_moves = []
    for row in mdf.itertuples(index=False):
        sub = oa[(oa["h_abbr"] == row.home) & (oa["a_abbr"] == row.away) & (oa["snap_ts"] >= row.news_ts - pd.Timedelta(hours=2)) & (oa["snap_ts"] <= row.tip_ts)]
        if len(sub) < 2: continue
        pre = sub[sub["snap_ts"] <= row.news_ts + pd.Timedelta(minutes=1)]
        post = sub[sub["snap_ts"] > row.news_ts + pd.Timedelta(minutes=1)]
        if len(pre) == 0 or len(post) == 0: continue
        sp0, sp_end = float(pre.iloc[-1]["med_home_spread"]), float(post.iloc[-1]["med_home_spread"])
        signed_move = (sp_end - sp0) if row.is_home_injured else (sp0 - sp_end)
        home_margin = row.home_score - row.away_score
        push = int((home_margin + sp0) == 0)
        opp_cov = None if push else (int((home_margin + sp0) < 0) if row.is_home_injured else int((home_margin + sp0) > 0))
        t50_sb = np.nan
        if signed_move >= 0.5:
            pm = post.copy()
            pm["sm"] = (pm["med_home_spread"] - sp0) if row.is_home_injured else (sp0 - pm["med_home_spread"])
            h50 = pm[pm["sm"] >= 0.5 * signed_move]
            if len(h50): t50_sb = (h50.iloc[0]["snap_ts"] - row.news_ts).total_seconds() / 60.0
        sb_moves.append({
            "game_date": row.game_date, "player": row.player, "avg_min": row.avg_min,
            "sp0": sp0, "sp_end": sp_end, "signed_pts_move": round(signed_move, 2),
            "t50_min": round(t50_sb, 1) if np.isfinite(t50_sb) else None, "opp_covered_t0": opp_cov,
        })
    sdf = pd.DataFrame(sb_moves)
    sb_sum = {"sportsbook_events": len(sdf)}
    if len(sdf):
        big_sb = sdf[sdf["signed_pts_move"] >= 0.5]
        rot_sb = sdf[sdf["avg_min"] >= 20.0]
        sb_sum.update({
            "mean_signed_pts_move": round(float(sdf["signed_pts_move"].mean()), 3),
            "n_moves_ge_0_5pts": int(len(big_sb)),
            "median_t50_min": round(float(big_sb["t50_min"].dropna().median()), 1) if len(big_sb["t50_min"].dropna()) else None,
            "opp_ats_all": round(float(sdf["opp_covered_t0"].dropna().mean()), 4),
            "opp_ats_rot20m": round(float(rot_sb["opp_covered_t0"].dropna().mean()), 4) if len(rot_sb) else None,
            "opp_ats_ge_0_5pts": round(float(big_sb["opp_covered_t0"].dropna().mean()), 4) if len(big_sb) else None,
            "n_ats_ge_0_5pts": int(big_sb["opp_covered_t0"].dropna().count()),
        })
    print("=== SPORTSBOOK (OddsAPI NBA Spreads) SUMMARY ===", flush=True)
    print(json.dumps(sb_sum, indent=2), flush=True)

    kp = Path("/workspace/master-betting/data/lake/layer=bronze/source=kalshi_listener")
    streams = sorted([p.name for p in kp.iterdir()]) if kp.exists() else []
    OUT_JSON.write_text(json.dumps({
        "kalshi_summary": k_sum,
        "sportsbook_summary": sb_sum,
        "kalshi_listener_streams": streams,
        "top_kalshi_shocks": kdf.sort_values("clv_cents", ascending=False).head(12).to_dict(orient="records") if len(kdf) else [],
        "top_sb_shocks": sdf.sort_values("signed_pts_move", ascending=False).head(12).to_dict(orient="records") if len(sdf) else [],
    }, indent=2))
    print("Saved ->", OUT_JSON, flush=True)

if __name__ == "__main__":
    main()
