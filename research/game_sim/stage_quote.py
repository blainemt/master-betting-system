#!/usr/bin/env python3
"""Stage F3 real Kalshi quote legs (latest valid pregame per ticker-side, ET date <= 2026-12-26)
and settle game-market outcomes from local actual scores."""
import os, re, glob, json, time, unicodedata
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
OUT = f"{ROOT}/research/game_sim/stage"
TMP = f"{ROOT}/research/game_sim/tmp"
os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)
ET = ZoneInfo("America/New_York")

def log(*a):
    print("[stage_quote]", *a, flush=True)

def norm_name(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", " ").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+", " ", s).strip()
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)

def stream_quotes():
    files = sorted(glob.glob(f"{ROOT}/research/model_continuous/quote_time_log/log/snap_*.parquet"))
    cols = ["sport","market_type","ticker","side","line","ask","bid","ask_valid","model_p","model_p_raw",
            "pregame","game_id","game_date_pt","game_start_utc","snapshot_ts_utc","minutes_to_tip","player","team",
            "series","event_ticker","yes_sub_title","kalshi_title","strike_type"]
    latest = {}
    emap = {}
    n_read = 0
    for i, fp in enumerate(files):
        try:
            t = pq.read_table(fp, columns=cols)
        except Exception as e:
            log("read err", fp, e); continue
        d = t.to_pandas()
        n_read += len(d)
        # event map for all rows with event ticker & game id (for periods->game mapping)
        sub = d[d["sport"].isin(["NBA","NFL","NHL"]) & d["event_ticker"].notna() & d["game_id"].notna()]
        if len(sub):
            ev = sub["event_ticker"].astype(str)
            key = ev.str.split("-", n=1).str[-1]
            tmpm = pd.DataFrame({"event_key": key.values, "sport": sub["sport"].values,
                                 "game_id": sub["game_id"].astype(str).values,
                                 "game_date_pt": sub["game_date_pt"].astype(str).values})
            for row in tmpm.drop_duplicates("event_key").itertuples(index=False):
                emap[row.event_key] = (row.sport, row.game_id, row.game_date_pt)
        # filter
        m = (d["pregame"] == True) & (d["game_date_pt"].astype(str) <= "2026-12-26") & \
            (d["ask_valid"] == True) & d["sport"].isin(["NBA","NFL","NHL"]) & \
            d["ask"].notna() & (d["ask"] > 0) & (d["ask"] < 1) & \
            (d["ask"] - d["bid"]).abs().le(0.05 + 1e-9)
        x = d[m]
        if not len(x): continue
        for row in x.itertuples(index=False):
            k = (row.ticker, row.side)
            ts = str(row.snapshot_ts_utc)
            old = latest.get(k)
            if old is None or ts >= old["snapshot_ts_utc"]:
                latest[k] = {
                    "sport": row.sport, "market_type": row.market_type, "ticker": row.ticker,
                    "side": row.side, "line": row.line, "ask": float(row.ask), "bid": float(row.bid),
                    "model_p": row.model_p, "game_id": None if pd.isna(row.game_id) else str(row.game_id),
                    "game_date_pt": str(row.game_date_pt), "game_start_utc": str(row.game_start_utc),
                    "snapshot_ts_utc": ts, "minutes_to_tip": row.minutes_to_tip,
                    "player": row.player, "team": row.team, "series": row.series,
                    "event_ticker": row.event_ticker, "yes_sub_title": row.yes_sub_title,
                    "kalshi_title": row.kalshi_title, "strike_type": row.strike_type,
                }
        if (i + 1) % 100 == 0:
            log("read", i + 1, "/", len(files), "kept", len(latest))
    df = pd.DataFrame(list(latest.values()))
    df.to_parquet(f"{OUT}/f3_legs_raw.parquet", index=False)
    pd.DataFrame([{"event_key": k, "sport": v[0], "game_id": v[1], "game_date_pt": v[2]} for k, v in emap.items()]).to_parquet(
        f"{OUT}/event_map.parquet", index=False)
    log("streamed rows", n_read, "latest legs", df.shape, "events", len(emap))
    return df, emap

def load_results():
    res = {}
    for fn in [f"{ROOT}/research/forward_tracker/results.jsonl",
               f"{ROOT}/research/results_grading/from_forward_tracker/results.jsonl"]:
        try:
            for line in open(fn):
                try:
                    d = json.loads(line)
                    t = d.get("ticker"); r = d.get("result")
                    if t and r is not None: res[t] = r
                except Exception:
                    pass
        except Exception as e:
            log("results err", fn, e)
    return res

def nhl_box_map():
    """Map (date_et, away, home) -> scores from raw nhl_box JSONs (2026-27 files)."""
    rows = []
    for fp in glob.glob(f"{ROOT}/data/raw/nhl_box/*.json"):
        try:
            d = json.load(open(fp))
        except Exception:
            continue
        st = d.get("startTimeUTC") or d.get("gameDate")
        try:
            t = pd.Timestamp(st)
            if t.tzinfo is None:
                t = t.tz_localize("UTC")
            date_et = t.tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = str(d.get("gameDate", ""))[:10]
        a = d.get("awayTeam", {}); h = d.get("homeTeam", {})
        try:
            asc = float(a.get("score")); hsc = float(h.get("score"))
        except Exception:
            continue
        rows.append({"nhl_id": str(d.get("id")), "date_et": date_et,
                     "away": a.get("abbrev"), "home": h.get("abbrev"),
                     "away_score": asc, "home_score": hsc, "game_state": d.get("gameState")})
    m = pd.DataFrame(rows)
    m.to_parquet(f"{OUT}/nhl_games_actual.parquet", index=False)
    log("nhl box map", m.shape, m.date_et.min() if len(m) else "", m.date_et.max() if len(m) else "")
    return m

def parse_team_suffix(ticker):
    if not isinstance(ticker, str) or "-" not in ticker:
        return ""
    return ticker.rsplit("-", 1)[-1]

def team_code_from_ticker(ticker):
    s = parse_team_suffix(ticker)
    m = re.match(r"^([A-Za-z]+)", s)
    return m.group(1) if m else ""

def pick_side_team(code, away, home, sub_title=""):
    code = (code or "").upper(); away = (away or "").upper(); home = (home or "").upper()
    if code and (away.startswith(code) or code.startswith(away)):
        return "away"
    if code and (home.startswith(code) or code.startswith(home)):
        return "home"
    # try abbreviations inside event suffix / sub_title not reliable
    return None

def settle_game_legs(f3, res):
    g = f3[f3.market_type.isin(["moneyline","spread","total"])].copy()
    log("settling game legs", g.shape)
    nba_g = pd.read_parquet(f"{OUT}/nba_2627_games.parquet")
    nba_g["game_id"] = nba_g["gid"].astype(str)
    nba_gm = nba_g.drop_duplicates("game_id").set_index("game_id")[["home","away","home_score","away_score","date_et"]].to_dict("index")
    ng = pd.read_csv(f"{ROOT}/data/raw/nfl_games.csv", usecols=["game_id","espn","season","week","gameday","away_team","away_score","home_team","home_score"])
    ng = ng[(ng["season"] == 2026) & (ng["away_score"].notna()) & (ng["gameday"] <= "2026-12-26")].copy()
    ng["game_id"] = ng["espn"].astype(str)
    nfl_gm = ng.drop_duplicates("game_id").set_index("game_id")[["home_team","away_team","home_score","away_score","gameday"]].to_dict("index")
    nhl = nhl_box_map()
    nhl["key"] = nhl["date_et"] + "|" + nhl["away"].astype(str) + "|" + nhl["home"].astype(str)
    nhlm = {}
    for r in nhl.itertuples(index=False):
        nhlm[(r.date_et, r.away, r.home)] = r

    out = []
    unmatched = {"team":0, "game":0, "nhl_key":0}
    for row in g.itertuples(index=False):
        sp = row.sport; mt = row.market_type
        rowd = row._asdict()
        game = None
        if sp == "NBA":
            game = nba_gm.get(str(row.game_id))
            if game:
                game = {"home": game["home"], "away": game["away"],
                        "home_score": game["home_score"], "away_score": game["away_score"]}
        elif sp == "NFL":
            game = nfl_gm.get(str(row.game_id))
            if game:
                game = {"home": game["home_team"], "away": game["away_team"],
                        "home_score": game["home_score"], "away_score": game["away_score"]}
        elif sp == "NHL":
            # find box game by date + ticker event team string
            ev = str(row.event_ticker or "")
            ekey = ev.split("-", 1)[-1] if "-" in ev else ""
            teams = ekey[7:] if len(ekey) > 7 else ""
            dpt = str(row.game_date_pt)[:10]
            cand = [v for k2, v in nhlm.items() if k2[0] == dpt]
            found = None
            for r2 in cand:
                combo1 = str(r2.away) + str(r2.home)
                combo2 = str(r2.home) + str(r2.away)
                if teams == combo1 or teams == combo2 or (len(teams) >= 4 and (combo1 == teams or teams.endswith(combo1))):
                    found = r2; break
            if found is None:
                # try previous/next ET date around late game
                try:
                    d2 = (pd.Timestamp(dpt) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
                    d0 = (pd.Timestamp(dpt) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
                except Exception:
                    d2 = d0 = dpt
                for ddx in (d0, d2):
                    for r2 in [v for k2, v in nhlm.items() if k2[0] == ddx]:
                        if teams in (str(r2.away)+str(r2.home), str(r2.home)+str(r2.away)):
                            found = r2; break
                    if found is not None: break
            if found is not None:
                game = {"home": found.home, "away": found.away,
                        "home_score": found.home_score, "away_score": found.away_score}
            else:
                unmatched["nhl_key"] += 1
        if game is None:
            unmatched["game"] += 1
            continue
        try:
            hs = float(game["home_score"]); as_ = float(game["away_score"])
        except Exception:
            unmatched["game"] += 1
            continue
        if not (np.isfinite(hs) and np.isfinite(as_)):
            unmatched["game"] += 1
            continue
        total = hs + as_
        margin_home = hs - as_
        if mt == "total":
            line = row.line
            if line is None or (isinstance(line, float) and np.isnan(line)):
                # parse suffix int -> threshold line = suffix - 0.5
                try:
                    suf = int(re.findall(r"(\d+)$", str(row.ticker))[0]); line = suf - 0.5
                except Exception:
                    line = np.nan
            yes = total > float(line) if np.isfinite(line) else np.nan
        elif mt == "moneyline":
            code = team_code_from_ticker(row.ticker)
            side = pick_side_team(code, game["away"], game["home"], str(row.yes_sub_title or ""))
            # moneyline ticker has team code after last '-' e.g. -OKC; pick_side handles
            if side is None:
                # try yes_sub_title matches
                st = str(row.yes_sub_title or "").lower()
                # can't resolve -> skip
                unmatched["team"] += 1; continue
            team_margin = margin_home if side == "home" else -margin_home
            yes = team_margin > 0
        elif mt == "spread":
            line = row.line
            if line is None or (isinstance(line, float) and np.isnan(line)):
                try:
                    suf = re.findall(r"(\d+)$", str(row.ticker))[0]; line = int(suf) - 0.5
                except Exception:
                    line = np.nan
            code = team_code_from_ticker(row.ticker)
            side = pick_side_team(code, game["away"], game["home"], str(row.yes_sub_title or ""))
            if side is None:
                unmatched["team"] += 1; continue
            team_margin = margin_home if side == "home" else -margin_home
            yes = team_margin > float(line) if np.isfinite(line) else np.nan
        else:
            yes = np.nan
        if not np.isfinite(yes) or np.isnan(yes):
            continue
        yes = int(bool(yes))
        hit = yes if str(row.side).lower() == "yes" else 1 - yes
        rowd["hit"] = hit
        rowd["actual_yes"] = yes
        rowd["home_score"] = hs; rowd["away_score"] = as_
        out.append(rowd)
    od = pd.DataFrame(out)
    log("settled game legs", od.shape, "unmatched", unmatched)
    if len(od):
        log("by sport/market", od.groupby(["sport","market_type"]).size().to_dict())
        log("dates", od.game_date_pt.nunique())
    return od

def main():
    t0 = time.time()
    f3, emap = stream_quotes()
    res = load_results()
    # props NBA: join result map
    nba = f3[f3.sport == "NBA"].copy()
    nba["result"] = nba["ticker"].map(res)
    nba["hit"] = np.where(nba["result"].isin(["yes","no"]),
                          np.where(nba["result"] == nba["side"], 1, 0), np.nan)
    nba_props = nba[nba.market_type.str.startswith("prop_")].copy()
    nba_props = nba_props[nba_props.hit.notna()].copy()
    nba_props["hit"] = nba_props["hit"].astype(int)
    nba_props["player_key"] = nba_props["player"].map(norm_name)
    nba_props.to_parquet(f"{OUT}/nba_f3_props.parquet", index=False)
    log("nba_f3_props", nba_props.shape, nba_props.game_date_pt.nunique(), "dates",
        nba_props.groupby("market_type").size().to_dict(),
        "model_p nonnull", nba_props.model_p.notna().mean())

    # game legs all sports
    game_legs = settle_game_legs(f3, res)
    game_legs.to_parquet(f"{OUT}/f3_game_legs.parquet", index=False)

    # NHL props: use f3_matched (already matched with panel features and hits)
    nhlm = pd.read_parquet(f"{ROOT}/research/freebuff_runs/fs_nhl_work/f3_matched.parquet")
    nhlm.columns = [str(c) for c in nhlm.columns]
    nhlm.to_parquet(f"{OUT}/nhl_f3_props.parquet", index=False)
    log("nhl_f3_props", nhlm.shape, nhlm.slate_date_et.nunique(), "dates", nhlm.hit.mean())

    # NFL F3 props from nfl clean panel + grade with nfl_week_2026
    nflc = pd.read_parquet(f"{ROOT}/research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet")
    s = nflc[(nflc.nfl_season == 2026) & (nflc.date <= pd.Timestamp("2026-12-26"))].copy()
    wk = pd.read_csv(f"{ROOT}/data/raw/nfl_week_2026.csv",
                     usecols=["player_display_name","position_group","game_id","team","receiving_yards","receptions","rushing_yards","passing_yards","targets","carries","attempts"])
    wk["player_key"] = wk["player_display_name"].map(norm_name)
    wk["game_id"] = wk["game_id"].astype(str)
    wk["team"] = wk["team"].astype(str)
    # grade only completed games gameday <= 2026-12-26
    ng = pd.read_csv(f"{ROOT}/data/raw/nfl_games.csv", usecols=["game_id","season","gameday","away_score","home_score"])
    done = set(ng[(ng.season == 2026) & (ng.gameday <= "2026-12-26") & (ng.away_score.notna())].game_id.astype(str))
    wk = wk[wk.game_id.isin(done)].copy()
    wmap = wk.set_index(["game_id","player_key","team"])[["receiving_yards","receptions","rushing_yards","passing_yards"]]
    statmap = {"player_reception_yds": "receiving_yards", "player_receptions": "receptions",
               "player_rush_yds": "rushing_yards", "player_pass_yds": "passing_yards"}
    s["game_id"] = s["game_id"].astype(str)
    s["player_key"] = s["player"].map(norm_name)
    s["team"] = s["team"].astype(str)
    actuals = []
    for row in s.itertuples(index=False):
        st = statmap.get(row.market)
        try:
            v = wmap.loc[(row.game_id, row.player_key, row.team), st]
            if isinstance(v, pd.Series): v = v.iloc[0]
            actuals.append(float(v))
        except Exception:
            actuals.append(np.nan)
    s["actual_grade"] = actuals
    s["game_done"] = s["game_id"].isin(done)
    s = s[s["game_done"] & s["actual_grade"].notna()].copy()
    s["hit_yes"] = (s["actual_grade"] > s["line"]).astype(int)
    # keep compact columns
    keep = ["event_id","market","player","line","gid","pid","date","actual_grade","hit_yes",
            "market_p","over_decimal","under_decimal","ticker","yes_ask","no_ask","kalshi_spread",
            "spread_line","total_line","team_implied_total","position","team","opponent","gid","home_flag",
            "game_id","roof","surface","abs_spread","is_favorite","is_qb","is_rb","is_wr","is_te",
            "targets_last","targets_ewm5","targets_ewm10","carries_last","carries_ewm5","carries_ewm10",
            "receptions_ewm5","receiving_yards_ewm5","receiving_yards_ewm10","rushing_yards_ewm5",
            "rushing_yards_ewm10","snap_pct_ewm5","target_share_ewm5","air_yards_share_ewm5","adot_ewm5",
            "wopr_ewm5","route_participation_ewm5","team_pass_rate_ewm5","team_pass_rate_ewm10",
            "team_epa_per_play_ewm5","team_pass_epa_per_play_ewm5","opp_def_epa_per_play_ewm5",
            "opp_def_pass_epa_per_play_ewm5","th_nfl_team_pace_prior6","ta_nfl_p_3rd4th_tgt_share",
            "ta_nfl_p_rz_touch_share","th_nfl_lagged_targets_pg","th_nfl_lagged_carries_pg",
            "th_nfl_blowout_prob_proxy","player_rest_days","games_played_prior"]
    keep = [c for c in dict.fromkeys(keep) if c in s.columns]
    s2 = s[keep].copy()
    s2["game_date_pt"] = pd.to_datetime(s2["date"]).dt.strftime("%Y-%m-%d")
    s2.to_parquet(f"{OUT}/nfl_f3_props.parquet", index=False)
    log("nfl_f3_props", s2.shape, s2.game_date_pt.nunique(), "dates", s2.groupby("market").size().to_dict(),
        "tickers", s2.ticker.nunique())

    # coverage summary
    cov = {
        "f3_legs_all_sports": int(len(f3)),
        "f3_dates": int(f3.game_date_pt.nunique()),
        "f3_by_sport_market": f3.groupby(["sport","market_type"]).size().to_dict(),
        "nba_f3_props_rows": int(len(nba_props)),
        "nba_f3_props_dates": int(nba_props.game_date_pt.nunique()),
        "nhl_f3_props_rows": int(len(nhlm)),
        "nhl_f3_props_dates": int(nhlm.slate_date_et.nunique()),
        "nfl_f3_props_rows": int(len(s2)),
        "nfl_f3_props_dates": int(s2.game_date_pt.nunique()),
        "game_legs_rows": int(len(game_legs)),
        "game_legs_by_sport_market": game_legs.groupby(["sport","market_type"]).size().to_dict() if len(game_legs) else {},
    }
    json.dump(cov, open(f"{OUT}/f3_coverage.json","w"), indent=2, default=str)
    log("done in", round(time.time()-t0,1), "s")

if __name__ == "__main__":
    main()
