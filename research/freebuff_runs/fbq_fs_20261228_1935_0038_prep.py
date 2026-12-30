#!/usr/bin/env python3
"""FBQ-FS-20261228-1935-0038 (other_research): build compact inputs.

Cross-sport (NBA/NFL/NHL/NCAAB) game total/spread near-miss line inversion panels.
Read-only derived inputs; no SQLite opened; data cutoff ET 2026-12-26; ET slate dates.
Writes only compact parquet/json under fbq_fs_20261228_1935_0038_work/inputs/.
"""
from __future__ import annotations

import glob
import json
import os
import time
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
FR = ROOT + "/research/freebuff_runs"
WORK = FR + "/fbq_fs_20261228_1935_0038_work"
INP = WORK + "/inputs"
os.makedirs(INP, exist_ok=True)
ET = ZoneInfo("America/New_York")
CUTOFF_ET = "2026-12-26"
F3_START = "2026-12-03"
T0 = time.time()


def log(msg):
    print(f"[prep {time.time() - T0:6.1f}s] {msg}", flush=True)


def am2prob(x):
    x = pd.to_numeric(x, errors="coerce")
    a = x.abs().astype(float)
    p = np.where(x > 0, 100.0 / (100.0 + a), a / (100.0 + a))
    p = np.where(x.notna() & (x != 0), p, np.nan)
    return pd.Series(p, index=x.index, dtype=float)


def main():
    # ------------------------------------------------------------ hist NBA/NFL/NHL
    log("loading consensus_games + team_games")
    base = FR + "/matchup_rating_work/"
    cg = pd.read_parquet(base + "consensus_games.parquet")
    cg = cg[cg["sport"].isin(["NBA", "NFL", "NHL"])].copy()
    cg = cg[cg["et_date"].notna() & (cg["et_date"] <= CUTOFF_ET)].copy()
    tg = pd.read_parquet(base + "team_games.parquet")
    th = tg[tg["home"] == 1][["sport", "et_date", "team", "opp", "team_score", "opp_score",
                              "rest", "days_since_last", "b2b"]].rename(columns={
        "team": "home_code", "opp": "away_code", "team_score": "home_score", "opp_score": "away_score",
        "rest": "home_rest", "days_since_last": "home_days_since_last", "b2b": "home_b2b"})
    ta = tg[tg["home"] == 0][["sport", "et_date", "team", "opp", "rest", "days_since_last", "b2b"]].rename(
        columns={"team": "away_code", "opp": "home_code", "rest": "away_rest",
                 "days_since_last": "away_days_since_last", "b2b": "away_b2b"})
    m = cg.merge(th, on=["sport", "et_date", "home_code", "away_code"], how="inner")
    m = m.merge(ta[["sport", "et_date", "home_code", "away_code", "away_rest", "away_days_since_last", "away_b2b"]],
                on=["sport", "et_date", "home_code", "away_code"], how="left")
    log(f"pro games matched scores: {len(m)} {m.groupby('sport').size().to_dict()}")

    # totals over/under prices from consensus_{sport}
    tot_odds = []
    for sport_l, sport_u in [("nba", "NBA"), ("nfl", "NFL"), ("nhl", "NHL")]:
        cs = pd.read_parquet(base + f"consensus_{sport_l}.parquet")
        cs = cs[cs["event_id"].isin(set(m["event_id"])) & (cs["market"] == "totals")]
        ov = cs[cs["outcome"] == "Over"][["event_id", "close_price"]].rename(columns={"close_price": "close_over_odds"}).drop_duplicates("event_id")
        un = cs[cs["outcome"] == "Under"][["event_id", "close_price"]].rename(columns={"close_price": "close_under_odds"}).drop_duplicates("event_id")
        z = ov.merge(un, on="event_id", how="outer")
        z["sport"] = sport_u
        tot_odds.append(z)
    tot_odds = pd.concat(tot_odds, ignore_index=True)
    m = m.merge(tot_odds, on=["sport", "event_id"], how="left")
    po = am2prob(m["close_over_odds"])
    pu = am2prob(m["close_under_odds"])
    m["p_fair_over"] = po / (po + pu)
    ph = am2prob(m["close_odds_home"])
    pa = am2prob(m["close_odds_away"])
    m["p_fair_home_cover"] = ph / (ph + pa)
    m["total_close"] = m["close_total"]
    m["spread_close"] = m["close_home_spread"]
    m["actual_total"] = m["home_score"] + m["away_score"]
    m["home_margin"] = m["home_score"] - m["away_score"]
    m["date_et"] = m["et_date"]
    m["league"] = m["sport"]
    m["game_id"] = m["event_id"].astype(str)
    m["home_team_key"] = m["home_code"]
    m["away_team_key"] = m["away_code"]
    dt = pd.to_datetime(m["date_et"])
    m["season_label"] = np.where(dt.dt.month >= 7,
                                 dt.dt.year.astype(str) + "-" + (dt.dt.year + 1).astype(str).str[-2:],
                                 (dt.dt.year - 1).astype(str) + "-" + dt.dt.year.astype(str).str[-2:])
    # long total/spread rows
    t = m.copy()
    t["market"] = "total"
    t["line"] = t["total_close"]
    t["open_line"] = t["open_total"]
    t["line_move"] = t["line_move_total"] if "line_move_total" in t else (t["close_total"] - t["open_total"])
    t["book_odds_a"] = t["close_over_odds"]
    t["book_odds_b"] = t["close_under_odds"]
    t["p_fair_a"] = t["p_fair_over"]
    s = m.copy()
    s["market"] = "spread"
    s["line"] = s["spread_close"]
    s["open_line"] = s["open_home_spread"]
    s["line_move"] = s["spread_close"] - s["open_home_spread"]
    s["book_odds_a"] = s["close_odds_home"]
    s["book_odds_b"] = s["close_odds_away"]
    s["p_fair_a"] = s["p_fair_home_cover"]
    pro_hist = pd.concat([t, s], ignore_index=True)
    pro_hist["source"] = "consensus_book_close"
    log(f"pro hist rows {len(pro_hist)} missing line {pro_hist['line'].isna().sum()} missing fair_a {pro_hist['p_fair_a'].isna().sum()} missing odds_a {pro_hist['book_odds_a'].isna().sum()}")

    # ------------------------------------------------------------ hist NCAAB
    log("loading cbb games + closing_lines")
    g = pd.read_parquet(ROOT + "/data/cbb/games.parquet")
    g["date_et"] = pd.to_datetime(g["game_day"]).dt.strftime("%Y-%m-%d")
    g = g[(g["date_et"] <= CUTOFF_ET) & (g["final"] == True) & g["home_score"].notna() & g["away_score"].notna()].copy()
    cl = pd.read_parquet(ROOT + "/data/cbb/closing_lines.parquet").drop_duplicates(["game_id", "season"], keep="first")
    g = g.merge(cl[["game_id", "season", "home_spread", "away_spread", "home_spread_odds", "away_spread_odds",
                    "total", "over_odds", "under_odds"]], on=["game_id", "season"], how="inner")
    g = g[g["date_et"] <= CUTOFF_ET].copy()
    log(f"ncaab joined games {len(g)} seasons {g['season'].value_counts().to_dict()}")
    po = am2prob(g["over_odds"])
    pu = am2prob(g["under_odds"])
    g["p_fair_over"] = po / (po + pu)
    ph = am2prob(g["home_spread_odds"])
    pa = am2prob(g["away_spread_odds"])
    g["p_fair_home_cover"] = ph / (ph + pa)
    g["actual_total"] = g["home_score"] + g["away_score"]
    g["home_margin"] = g["home_score"] - g["away_score"]
    g["league"] = "NCAAB"
    g["sport"] = "NCAAB"
    g["home_team_key"] = g["home_abbr"].astype(str)
    g["away_team_key"] = g["away_abbr"].astype(str)
    g["season_label"] = g["season"].map({2024: "2023-24", 2025: "2024-25", 2026: "2025-26", 2027: "2026-27"})
    g["source"] = "book_close_single"
    g["game_id"] = g["game_id"].astype(str)
    # rest days from full schedule
    sched = pd.read_parquet(ROOT + "/data/cbb/games.parquet")
    sched["date_et"] = pd.to_datetime(sched["game_day"]).dt.strftime("%Y-%m-%d")
    sched = sched[sched["date_et"] <= CUTOFF_ET]
    rows = []
    for side, tcol, ocol in [("home", "home_abbr", "away_abbr"), ("away", "away_abbr", "home_abbr")]:
        x = sched[["game_id", "date_et", tcol, ocol]].rename(columns={tcol: "team", ocol: "opp"})
        x["is_home"] = 1 if side == "home" else 0
        rows.append(x)
    ts = pd.concat(rows, ignore_index=True).sort_values(["team", "date_et"])
    ts["prev_date"] = ts.groupby("team")["date_et"].shift(1)
    ts["rest_days"] = (pd.to_datetime(ts["date_et"]) - pd.to_datetime(ts["prev_date"])).dt.days
    rl = ts.set_index(["game_id", "team"])["rest_days"]
    g["home_rest"] = [rl.get((gid, tm), np.nan) for gid, tm in zip(g["game_id"].astype(str), g["home_abbr"])]
    g["away_rest"] = [rl.get((gid, tm), np.nan) for gid, tm in zip(g["game_id"].astype(str), g["away_abbr"])]
    g["home_b2b"] = (g["home_rest"] == 1).astype(float)
    g["away_b2b"] = (g["away_rest"] == 1).astype(float)
    t = g.copy()
    t["market"] = "total"
    t["line"] = t["total"]
    t["open_line"] = np.nan
    t["line_move"] = np.nan
    t["book_odds_a"] = t["over_odds"]
    t["book_odds_b"] = t["under_odds"]
    t["p_fair_a"] = t["p_fair_over"]
    s = g.copy()
    s["market"] = "spread"
    s["line"] = s["home_spread"]
    s["open_line"] = np.nan
    s["line_move"] = np.nan
    s["book_odds_a"] = s["home_spread_odds"]
    s["book_odds_b"] = s["away_spread_odds"]
    s["p_fair_a"] = s["p_fair_home_cover"]
    cbb_hist = pd.concat([t, s], ignore_index=True)

    # ------------------------------------------------------------ unify hist
    keep = ["league", "source", "game_id", "date_et", "season_label", "sport", "market",
            "home_team_key", "away_team_key", "home_score", "away_score", "actual_total", "home_margin",
            "line", "open_line", "line_move", "p_fair_a", "book_odds_a", "book_odds_b",
            "home_rest", "away_rest", "home_b2b", "away_b2b"]
    for col in keep:
        if col not in pro_hist:
            pro_hist[col] = np.nan
        if col not in cbb_hist:
            cbb_hist[col] = np.nan
    hist = pd.concat([pro_hist[keep], cbb_hist[keep]], ignore_index=True)
    hist["date_et"] = pd.to_datetime(hist["date_et"]).dt.strftime("%Y-%m-%d")
    hist["cover_margin_home"] = np.where(hist["market"] == "spread", hist["home_margin"] + hist["line"], np.nan)
    hist["result_dist"] = np.where(hist["market"] == "total", hist["actual_total"] - hist["line"],
                                   hist["cover_margin_home"])
    hist["near_miss_05"] = (hist["result_dist"].abs() == 0.5)
    hist["push"] = (hist["result_dist"].abs() < 1e-9)
    hist["y_a"] = np.where(hist["result_dist"] > 0, 1.0, np.where(hist["result_dist"] < 0, 0.0, np.nan))

    # team-game long history for prior near-miss (one row per team per game, market-specific)
    tr = []
    for side in ["home", "away"]:
        x = hist[["league", "game_id", "date_et", "market", "line", "result_dist", "home_margin"]].copy()
        x["team"] = hist["home_team_key"] if side == "home" else hist["away_team_key"]
        x["is_home"] = 1 if side == "home" else 0
        sgn = 1.0 if side == "home" else -1.0
        x["team_margin"] = hist["home_margin"] * sgn
        x["team_spread"] = hist["line"] * sgn
        x["team_cover_margin"] = x["team_margin"] + x["team_spread"]
        x["prev_total_nm"] = np.where((hist["market"] == "total") & (x["result_dist"] == 0.5), 1.0,
                                      np.where((hist["market"] == "total") & (x["result_dist"] == -0.5), -1.0, 0.0))
        x["prev_ats_nm"] = np.where((hist["market"] == "spread") & (x["team_cover_margin"] == 0.5), 1.0,
                                    np.where((hist["market"] == "spread") & (x["team_cover_margin"] == -0.5), -1.0, 0.0))
        tr.append(x[["league", "game_id", "date_et", "market", "team", "is_home", "prev_total_nm", "prev_ats_nm"]])
    team_long = pd.concat(tr, ignore_index=True).sort_values(["league", "market", "team", "date_et"])
    # previous game is the previous row within team x market (same date impossible)
    team_long["prev_date"] = team_long.groupby(["league", "market", "team"])["date_et"].shift(1)
    team_long["prev_tot"] = team_long.groupby(["league", "market", "team"])["prev_total_nm"].shift(1).fillna(0.0)
    team_long["prev_ats"] = team_long.groupby(["league", "market", "team"])["prev_ats_nm"].shift(1).fillna(0.0)
    team_long["prev_ok"] = (team_long["prev_date"].notna() & (team_long["prev_date"] < team_long["date_et"])).astype(float)
    tl = team_long[["league", "market", "game_id", "is_home", "prev_tot", "prev_ats", "prev_ok"]].copy()
    hh = tl[tl["is_home"] == 1].rename(columns={"prev_tot": "home_prev_total_nm", "prev_ats": "home_prev_ats_nm",
                                                "prev_ok": "home_prev_ok"})
    aa = tl[tl["is_home"] == 0].rename(columns={"prev_tot": "away_prev_total_nm", "prev_ats": "away_prev_ats_nm",
                                                "prev_ok": "away_prev_ok"})
    hh = hh.drop(columns="is_home").drop_duplicates(["league", "market", "game_id"])
    aa = aa.drop(columns="is_home").drop_duplicates(["league", "market", "game_id"])
    hist = hist.merge(hh, on=["league", "market", "game_id"], how="left")
    hist = hist.merge(aa, on=["league", "market", "game_id"], how="left")
    hist["home_prev_total_nm"] = hist["home_prev_total_nm"].fillna(0.0)
    hist["away_prev_total_nm"] = hist["away_prev_total_nm"].fillna(0.0)
    hist["home_prev_ats_nm"] = hist["home_prev_ats_nm"].fillna(0.0)
    hist["away_prev_ats_nm"] = hist["away_prev_ats_nm"].fillna(0.0)
    hist.to_parquet(INP + "/hist_games.parquet", index=False)
    log(f"hist_games saved {hist.shape}; near_miss share {hist.groupby(['league','market'])['near_miss_05'].mean().round(4).to_dict()}")

    # ------------------------------------------------------------ F3 game-line snapshots
    log("extracting F3 game-line snapshots with duckdb")
    con = duckdb.connect()
    con.execute("set memory_limit='300MB'; set threads=2")
    files = sorted(glob.glob(ROOT + "/research/model_continuous/quote_time_log/log/snap_*.parquet"))
    flist = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in files) + "]"
    q = f"""
    select ticker, series, sport, side, line, yes_bid, yes_ask, no_bid, no_ask,
           ask_valid, minutes_to_tip, pregame, game_key, game_start_utc,
           snapshot_ts_utc
    from read_parquet({flist})
    where series in ('KXNBATOTAL','KXNBASPREAD','KXNFLTOTAL','KXNFLSPREAD',
                     'KXNHLTOTAL','KXNHLSPREAD','KXNCAAMBTOTAL','KXNCAAMBSPREAD')
      and pregame = true and side = 'yes' and ask_valid = true
      and minutes_to_tip between 5 and 240
      and yes_bid >= 0.01 and yes_ask <= 0.99 and (yes_ask - yes_bid) <= 0.0501
    """
    snap = con.execute(q).fetchdf()
    log(f"F3 candidate snapshot rows {len(snap)}")
    snap["slate_date"] = pd.to_datetime(snap["game_start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    snap = snap[(snap["slate_date"] >= F3_START) & (snap["slate_date"] <= CUTOFF_ET)].copy()
    snap["absmtt"] = (snap["minutes_to_tip"] - 30.0).abs()
    snap = snap.sort_values(["ticker", "absmtt", "snapshot_ts_utc"]).drop_duplicates("ticker", keep="first").copy()
    log(f"F3 one-snapshot tickers {len(snap)} dates {snap['slate_date'].nunique()}")
    res = {}
    with open(ROOT + "/research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            try:
                d = json.loads(line)
                tk = str(d.get("ticker", ""))
                r = str(d.get("result", "")).lower()
                if d.get("status") == "finalized" and r in ("yes", "no"):
                    res[tk] = 1.0 if r == "yes" else 0.0
            except Exception:
                continue
    pg = pd.read_parquet(base + "panel_games.parquet")
    pgk = pg.set_index("game_key")
    snap["ticker_team"] = snap["ticker"].str.split("-").str[-1].str.extract(r"^([A-Z]+)")[0]
    snap["market"] = np.where(snap["series"].str.endswith("TOTAL"), "total", "spread")
    snap["y_yes"] = snap["ticker"].map(res)
    non_ncaa = (snap["sport"] != "NCAAB") & snap["y_yes"].isna()
    for i, row in snap[non_ncaa].iterrows():
        gk = row["game_key"]
        if gk not in pgk.index:
            continue
        gg = pgk.loc[gk]
        if isinstance(gg, pd.DataFrame):
            gg = gg.iloc[0]
        if row["market"] == "total":
            tot = gg["total_score"]
            ln = float(row["line"])
            snap.at[i, "y_yes"] = 1.0 if tot > ln else (np.nan if abs(tot - ln) < 1e-9 else 0.0)
        else:
            team = row["ticker_team"]
            ta_code, tb_code = gg["team_a"], gg["team_b"]
            if team == ta_code:
                mg = gg["score_a"] - gg["score_b"]
            elif team == tb_code:
                mg = gg["score_b"] - gg["score_a"]
            else:
                continue
            ln = float(row["line"])
            snap.at[i, "y_yes"] = 1.0 if mg > ln else (np.nan if abs(mg - ln) < 1e-9 else 0.0)
    log(f"F3 outcome coverage {snap.groupby('sport')['y_yes'].apply(lambda s: int(s.notna().sum())).to_dict()} of {snap.groupby('sport').size().to_dict()}")
    # family ticker team residue check
    snap["mid_yes"] = (snap["yes_bid"] + snap["yes_ask"]) / 2.0
    snap["spread_yes"] = snap["yes_ask"] - snap["yes_bid"]
    snap["is_main"] = False
    for (gk, mk), grp in snap.groupby(["game_key", "market"]):
        idx = (grp["mid_yes"] - 0.5).abs().idxmin()
        snap.loc[idx, "is_main"] = True
    snap.to_parquet(INP + "/f3_tickers.parquet", index=False)
    log(f"F3 tickers saved {snap.shape}; main lines {snap.is_main.sum()}; settled {snap.y_yes.notna().sum()}")
    f3g = snap[snap["is_main"]][["series", "sport", "market", "game_key", "slate_date", "line", "ticker_team",
                                 "yes_bid", "yes_ask", "no_bid", "no_ask", "ask_valid", "minutes_to_tip",
                                 "snapshot_ts_utc", "game_start_utc", "y_yes"]].copy()
    f3g = f3g.merge(pg[["sport", "game_key", "game_id", "et_date", "team_a", "team_b", "home_team", "away_team",
                         "score_a", "score_b", "total_score", "margin_a"]],
                    on=["sport", "game_key"], how="left")
    f3g.to_parquet(INP + "/f3_main_games.parquet", index=False)
    log(f"F3 main games {len(f3g)} settled {f3g['y_yes'].notna().sum()} sports {f3g['sport'].value_counts().to_dict()}")

    # ------------------------------------------------------------ coverage audit
    log("coverage audit (results + snapshots, streaming)")
    cov = {}
    total_res = 0
    with open(ROOT + "/research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            try:
                d = json.loads(line)
                if d.get("status") == "finalized" and str(d.get("result", "")).lower() in ("yes", "no"):
                    total_res += 1
            except Exception:
                continue
    cov["results_total_settled"] = total_res
    cols = ["ticker", "series", "sport", "game_start_utc", "snapshot_ts_utc", "minutes_to_tip",
            "pregame", "ask_valid", "bid", "ask", "game_key"]
    all_dates = set()
    gl_legs = 0
    n_snap = 0
    gl_tickers = set()
    res_keys = set(res.keys())
    for pth in files:
        try:
            s = pd.read_parquet(pth, columns=cols)
        except Exception:
            continue
        n_snap += 1
        s = s[s["pregame"] == True]
        if len(s) == 0:
            continue
        s = s[s["ticker"].isin(res_keys)]
        if len(s) == 0:
            continue
        s = s[(s["ask_valid"] == True) & (pd.to_numeric(s["minutes_to_tip"], errors="coerce") >= 5.0)]
        if len(s) == 0:
            continue
        bid = pd.to_numeric(s["bid"], errors="coerce")
        ask = pd.to_numeric(s["ask"], errors="coerce")
        ok = (bid >= 0.01) & (bid <= 0.99) & (ask >= 0.01) & (ask <= 0.99) & ((ask - bid) <= 0.0501)
        s = s[ok]
        if len(s) == 0:
            continue
        gs = pd.to_datetime(s["game_start_utc"], utc=True)
        sd = gs.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        s = s.assign(slate_date=sd)
        s = s[(s["slate_date"] >= "2026-12-01") & (s["slate_date"] <= CUTOFF_ET)]
        if len(s):
            gl_legs += int(len(s))
            all_dates.update(s["slate_date"].unique().tolist())
            gl_tickers.update(s["ticker"].astype(str).unique().tolist())
    cov["f3_global"] = {
        "n_snapshots": n_snap,
        "matched_pregame_leg_rows": int(gl_legs),
        "unique_tickers": int(len(gl_tickers)),
        "n_et_dates": len(all_dates),
        "date_min": min(all_dates) if all_dates else None,
        "date_max": max(all_dates) if all_dates else None,
        "f3_global_gate_15dates_23klegs": bool(len(all_dates) >= 15 and gl_legs >= 23000),
    }
    gs_snap = snap.copy()
    gs_et = pd.to_datetime(gs_snap["game_start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    cov["f3_game_lines"] = {
        "tickers_total": int(len(gs_snap)),
        "tickers_settled": int(gs_snap["y_yes"].notna().sum()),
        "main_lines_total": int(gs_snap["is_main"].sum()),
        "main_lines_settled": int(gs_snap.loc[gs_snap["is_main"], "y_yes"].notna().sum()),
        "n_et_dates": int(gs_snap["slate_date"].nunique()),
        "date_min": gs_snap["slate_date"].min(),
        "date_max": gs_snap["slate_date"].max(),
        "n_games": int(gs_snap["game_key"].nunique()),
        "by_sport": gs_snap.groupby("sport").agg(tickers=("ticker", "size"),
                                                  settled=("y_yes", lambda s: int(s.notna().sum())),
                                                  dates=("slate_date", "nunique"),
                                                  games=("game_key", "nunique")).to_dict("index"),
        "et_date_source": "game_start_utc converted to America/New_York",
        "et_date_recheck_mismatch": int((gs_et != gs_snap["slate_date"]).sum()),
    }
    with open(WORK + "/coverage_audit.json", "w") as fh:
        json.dump(cov, fh, indent=2)
    log("coverage audit: " + json.dumps(cov["f3_global"]))
    log("prep done")


if __name__ == "__main__":
    main()
