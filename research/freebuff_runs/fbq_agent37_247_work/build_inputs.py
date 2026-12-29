#!/usr/bin/env python3
"""Build compact unified leg + sets inputs for million-scale Agent37 sweep.

Research only. Reads derived parquet/csv only; no SQLite opened.
Staging artifacts stay under research/freebuff_runs/fbq_agent37_247_work/.
"""
import gc
import json
import math
import re
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/fbq_agent37_247_work"
INPUTS = WORK / "inputs"
INPUTS.mkdir(parents=True, exist_ok=True)
ET = "America/New_York"
MAX_DATE = "2026-12-26"

SPORTS = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
SPORT_IDX = {s: i for i, s in enumerate(SPORTS)}
MARKETS = [
    "player_points", "player_rebounds", "player_assists", "player_threes",
    "player_sog", "player_rec_yds", "player_rush_yds", "player_receptions",
    "player_pass_yds", "game_spread_main", "game_spread_alt_key_hook",
    "game_spread_alt_other", "game_total_main", "game_total_extreme_tail",
    "game_total_alt_other", "game_moneyline", "team_total", "prot_star_floor",
]
MARKET_IDX = {m: i for i, m in enumerate(MARKETS)}
PERIODS = ["full", "1Q", "1H", "1P"]
PERIOD_IDX = {p: i for i, p in enumerate(PERIODS)}
SOURCES = [
    "hist_realvig", "f3_game_kalshi", "f3_props_kalshi", "f3_periods_kalshi",
    "f3_ncaab_kalshi", "prot_kalshi", "college_pregame_kalshi",
    "mlb_consensus_realvig", "velocity_consensus_realvig",
]
SOURCE_IDX = {s: i for i, s in enumerate(SOURCES)}
SPLITS = ["train", "val", "oos", "f3_dec"]

EXTREME_TOTAL = {"NBA": 245.5, "NFL": 52.5, "NHL": 9.5, "NCAAB": 160.5, "NCAAF": 65.5, "MLB": 11.5}
HOOKS = np.array([2.5, 3.5, 6.5, 7.5], dtype=np.float32)

COLS = ["sport", "market", "period", "side", "price_band", "blowout", "pace",
        "rest", "favdog", "velocity", "ask", "fair", "y", "source", "split",
        "f3_dec", "date", "gid"]


def fee_ceil(ask):
    ask = np.asarray(ask, dtype=np.float64)
    return np.ceil(0.07 * ask * (1.0 - ask) * 100.0 - 1e-12) / 100.0


def et_from_utc(series):
    return pd.to_datetime(series, utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def et_from_date(series):
    return pd.to_datetime(series, errors="coerce").dt.strftime("%Y-%m-%d")


def ticker_et_date(tickers):
    out = []
    for t in tickers:
        m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", str(t))
        if not m:
            out.append(None)
        else:
            yy, mon, dd = m.groups()
            try:
                out.append(datetime.strptime(f"20{yy}-{mon}-{dd}", "%Y-%b-%d").strftime("%Y-%m-%d"))
            except ValueError:
                out.append(None)
    return pd.Series(out, index=tickers.index if hasattr(tickers, "index") else None)


def event_core(tickers):
    return pd.Series([str(t).split("-", 1)[1].split("-")[0] if "-" in str(t) else str(t)
                      for t in tickers])


def price_band(ask):
    ask = np.asarray(ask, dtype=np.float64)
    return np.digitize(ask, [0.20, 0.40, 0.60, 0.75, 0.90]).astype(np.int8)


def split_code(dates):
    d = pd.to_datetime(dates, errors="coerce")
    out = np.full(len(d), 2, dtype=np.int8)
    out[(d <= "2024-06-30").to_numpy()] = 0
    out[((d > "2024-06-30") & (d <= "2025-06-30")).to_numpy()] = 1
    out[(d < "2023-01-01").to_numpy()] = 2  # placeholder, should not happen
    return out


def mark_f3_dec(dates, source):
    d = pd.to_datetime(dates, errors="coerce")
    if source in ("f3_game_kalshi", "f3_props_kalshi", "f3_periods_kalshi", "f3_ncaab_kalshi", "prot_kalshi"):
        return ((d >= "2026-12-01") & (d <= MAX_DATE)).astype(np.int8).to_numpy()
    return np.zeros(len(d), dtype=np.int8)


def blowout_bucket(sport, proxy):
    proxy = np.asarray(proxy, dtype=np.float64)
    out = np.zeros(len(proxy), dtype=np.int8)
    ok = np.isfinite(proxy)
    if sport == "NBA":
        t1, t2 = 4.0, 9.0
    elif sport == "NFL":
        t1, t2 = 2.5, 6.5
    elif sport == "NCAAB":
        t1, t2 = 3.5, 10.5
    elif sport == "NCAAF":
        t1, t2 = 3.5, 10.5
    elif sport == "NHL":
        t1, t2 = 0.52, 0.62
    else:
        return out
    out[ok] = 1
    out[ok & (proxy > t1)] = 2
    out[ok & (proxy > t2)] = 3
    return out


def pace_bucket(sport, proxy):
    proxy = np.asarray(proxy, dtype=np.float64)
    out = np.zeros(len(proxy), dtype=np.int8)
    ok = np.isfinite(proxy)
    if sport == "NBA":
        t1, t2 = 99.6, 101.1
    elif sport == "NFL":
        t1, t2 = 41.5, 45.5
    elif sport == "NHL":
        t1, t2 = 5.5, 6.5
    elif sport == "NCAAB":
        t1, t2 = 135.0, 145.0
    elif sport == "NCAAF":
        t1, t2 = 48.0, 56.0
    elif sport == "MLB":
        t1, t2 = 7.5, 9.5
    else:
        return out
    out[ok] = 1
    out[ok & (proxy > t1)] = 2
    out[ok & (proxy > t2)] = 3
    return out


def rest_bucket(b2b=None, three=None, travel=None, rest_days=None, known=None):
    n = len(known) if known is not None else len(b2b)
    out = np.zeros(n, dtype=np.int8)
    if known is None:
        known = np.ones(n, dtype=bool)
    out[known] = 3
    bad = np.zeros(n, dtype=bool)
    if b2b is not None:
        bad |= (np.asarray(b2b, dtype=np.float64) == 1)
    if three is not None:
        bad |= (np.asarray(three, dtype=np.float64) == 1)
    if travel is not None:
        tr = np.asarray(travel, dtype=np.float64)
        bad |= np.isfinite(tr) & (tr >= 1000)
    out[known & bad] = 1
    if rest_days is not None:
        rd = np.asarray(rest_days, dtype=np.float64)
        short = np.isfinite(rd) & (rd <= 1)
        out[known & (~bad) & short] = 2
    return out


def favdog_from_prob(p):
    p = np.asarray(p, dtype=np.float64)
    out = np.zeros(len(p), dtype=np.int8)
    out[p >= 0.52] = 1
    out[p <= 0.48] = 2
    return out


def finalize_frame(d, source, extra_date=None):
    """d is a pandas DataFrame with source-specific raw columns; return compact arrays."""
    d = d.reset_index(drop=True)
    n = len(d)
    if n == 0:
        return None
    out = pd.DataFrame(index=np.arange(n))
    out["sport"] = d["sport"].map(SPORT_IDX).astype(np.int8)
    out["market"] = d["market"].map(MARKET_IDX).astype(np.int8)
    out["period"] = d["period"].map(PERIOD_IDX).astype(np.int8)
    out["side"] = d["side"].astype(np.int8)
    out["price_band"] = price_band(d["ask"].to_numpy())
    out["blowout"] = d["blowout"].astype(np.int8)
    out["pace"] = d["pace"].astype(np.int8)
    out["rest"] = d["rest"].astype(np.int8)
    out["favdog"] = d["favdog"].astype(np.int8)
    out["velocity"] = d["velocity"].astype(np.int8)
    out["ask"] = d["ask"].astype(np.float32)
    out["fair"] = d["fair"].astype(np.float32)
    out["y"] = d["y"].astype(np.int8)
    out["source"] = SOURCE_IDX[source]
    dates = d["date"].astype(str)
    out["split"] = split_code(dates)
    out["f3_dec"] = mark_f3_dec(dates, source)
    out["date"] = dates
    out["gid"] = d["gid"].astype(str)
    out["source_name"] = source
    return out


def read_f3_game_map():
    """Event-level main spread/total and moneyline team asks from F3 game legs."""
    g = pq.read_table(ROOT / "research/game_sim/stage/f3_game_legs.parquet",
                      columns=["sport", "market_type", "ticker", "side", "line", "ask", "hit",
                               "game_id", "game_start_utc", "event_ticker", "yes_sub_title"]).to_pandas()
    g = g[g["game_start_utc"].notna()].copy()
    g["date"] = et_from_utc(g["game_start_utc"])
    g = g[(g["date"] <= MAX_DATE) & (g["date"] >= "2026-01-01")]
    g["core"] = event_core(g["ticker"])
    spread_map, total_map, ml_map = {}, {}, {}
    for core, grp in g.groupby("core", sort=False):
        sp = grp[(grp["market_type"] == "spread") & (grp["side"].str.lower() == "yes")]
        if len(sp):
            idx = (sp["ask"].astype(float) - 0.5).abs().idxmin()
            spread_map[core] = float(sp.loc[idx, "line"])
        tt = grp[(grp["market_type"] == "total") & (grp["side"].str.lower() == "yes")]
        if len(tt):
            idx = (tt["ask"].astype(float) - 0.5).abs().idxmin()
            total_map[core] = float(tt.loc[idx, "line"])
            # event has one game; moneyline team asks
        ml = grp[(grp["market_type"] == "moneyline") & (grp["side"].str.lower() == "yes")]
        for _, r in ml.iterrows():
            team = str(r["ticker"]).rsplit("-", 1)[-1]
            ml_map[(core, team)] = float(r["ask"])
    return g, spread_map, total_map, ml_map


def main():
    meta = {"generated_at_utc": datetime.utcnow().isoformat() + "Z", "max_date": MAX_DATE,
            "axes": {"sports": SPORTS, "markets": MARKETS, "periods": PERIODS,
                     "price_bands": ["0-.20", ".20-.40", ".40-.60", ".60-.75", ".75-.90", ".90-1"],
                     "blowout": ["unknown", "close", "moderate", "blowout"],
                     "pace": ["unknown", "low", "mid", "high"],
                     "rest": ["unknown", "fatigued", "short", "normal/rested"],
                     "favdog": ["unknown/pickem", "favorite", "underdog"],
                     "velocity": ["unknown", "low/stable", "high"]},
            "sources": {}}
    frames = {s: [] for s in SPORTS}

    # ---------------- 1. Historical real-vig legs ----------------
    hp = ROOT / "research/runpod_gpu/payload/fs_parlay_legs.parquet"
    h = pq.read_table(hp, filters=[("price_source", "!=", "translated_main_fair")],
                      columns=["sport", "season", "date", "gid", "market", "side", "line", "alt_dist",
                               "ask", "fair", "hit", "price_source", "f_blowout", "f_abs_spread",
                               "f_spread", "f_pace", "f_tempo", "f_total", "f_close_tot", "f_close_ml",
                               "f_rest", "f_rest_days", "f_b2b", "f_three_in_four", "f_travel",
                               "f_line_vs_modal"]).to_pandas()
    h["date"] = et_from_date(h["date"])
    h["ask"] = pd.to_numeric(h["ask"], errors="coerce")
    h["fair"] = pd.to_numeric(h["fair"], errors="coerce")
    h["hit"] = pd.to_numeric(h["hit"], errors="coerce")
    h["line"] = pd.to_numeric(h["line"], errors="coerce")
    before = len(h)
    h = h[(h["ask"] > h["fair"] + 1e-9) & (h["ask"] >= 0.01) & (h["ask"] <= 0.99)
          & h["hit"].isin([0, 1]) & (h["date"] <= MAX_DATE)].copy()
    meta["sources"]["hist_realvig"] = {
        "input_after_ban": int(before), "rows_used": int(len(h)),
        "ask_gt_fair_all": True, "translated_main_fair_used": 0,
        "price_source_counts": h["price_source"].value_counts().to_dict(),
        "date_min": str(h["date"].min()), "date_max": str(h["date"].max()),
    }
    h["sport_name"] = h["sport"]
    h["side_code"] = np.where(h["side"].str.upper() == "YES", 0, 1).astype(np.int8)
    h["y_code"] = h["hit"].astype(np.int8)
    h["period"] = "full"
    # market mapping
    mmap = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists",
            "tpm": "player_threes", "player_points": "player_points",
            "player_shots_on_goal": "player_sog", "player_reception_yds": "player_rec_yds",
            "player_rush_yds": "player_rush_yds", "player_receptions": "player_receptions",
            "moneyline": "game_moneyline", "spread": "game_spread_main",
            "total": "game_total_main"}
    h["market_code"] = h["market"].map(mmap)
    # NCAAB total extreme main lines
    ncaab_tot = h["market_code"].eq("game_total_main") & h["line"].ge(EXTREME_TOTAL["NCAAB"])
    h.loc[ncaab_tot, "market_code"] = "game_total_extreme_tail"
    # NCAAB game-level main total and spread proxy
    game_total = {}
    game_spread = {}
    na = h[h["sport"] == "NCAAB"]
    for gid, grp in na.groupby("gid", sort=False):
        tt = grp[grp["market"] == "total"]["line"].dropna()
        if len(tt):
            game_total[gid] = float(tt.median())
        sp = grp[grp["market"] == "spread"]["line"].dropna()
        if len(sp):
            game_spread[gid] = float(np.abs(sp).median())
    # feature arrays
    margin_proxy = np.full(len(h), np.nan, dtype=np.float64)
    is_nba = h["sport"].eq("NBA").to_numpy()
    is_nfl = h["sport"].eq("NFL").to_numpy()
    is_nhl = h["sport"].eq("NHL").to_numpy()
    is_ncaab = h["sport"].eq("NCAAB").to_numpy()
    margin_proxy[is_nba] = h.loc[is_nba, "f_blowout"].to_numpy()
    margin_proxy[is_nfl] = h.loc[is_nfl, "f_abs_spread"].to_numpy()
    margin_proxy[is_nhl] = h.loc[is_nhl, "f_close_ml"].to_numpy()
    if len(game_spread):
        margin_proxy[is_ncaab] = h.loc[is_ncaab, "gid"].map(game_spread).to_numpy()
    pace_proxy = np.full(len(h), np.nan, dtype=np.float64)
    pace_proxy[is_nba] = h.loc[is_nba, "f_pace"].to_numpy()
    pace_proxy[is_nfl] = h.loc[is_nfl, "f_total"].to_numpy()
    pace_proxy[is_nhl] = h.loc[is_nhl, "f_close_tot"].to_numpy()
    if len(game_total):
        pace_proxy[is_ncaab] = h.loc[is_ncaab, "gid"].map(game_total).to_numpy()
    blow = np.zeros(len(h), dtype=np.int8)
    pace = np.zeros(len(h), dtype=np.int8)
    for s in SPORTS:
        m = h["sport"].eq(s).to_numpy()
        if m.any():
            blow[m] = blowout_bucket(s, margin_proxy[m])
            pace[m] = pace_bucket(s, pace_proxy[m])
            if s == "NHL":
                # f_close_ml is moneyline probability; blowout bucket only uses it as strength proxy
                pass
    rest = np.zeros(len(h), dtype=np.int8)
    # NBA rest
    rd = pd.to_numeric(h["f_rest_days"], errors="coerce").to_numpy()
    known = is_nba & np.isfinite(rd)
    rest[known] = rest_bucket(b2b=pd.to_numeric(h["f_b2b"], errors="coerce").to_numpy()[known],
                              three=pd.to_numeric(h["f_three_in_four"], errors="coerce").to_numpy()[known],
                              travel=pd.to_numeric(h["f_travel"], errors="coerce").to_numpy()[known],
                              rest_days=rd[known], known=np.ones(known.sum(), dtype=bool))
    # NFL f_rest days
    fr = pd.to_numeric(h["f_rest"], errors="coerce").to_numpy()
    known = is_nfl & np.isfinite(fr)
    rest[known] = np.where(fr[known] <= 4, 2, 3).astype(np.int8)
    # NHL b2b
    b2 = pd.to_numeric(h["f_b2b"], errors="coerce").to_numpy()
    known = is_nhl & np.isfinite(b2)
    rest[known] = np.where(b2[known] >= 1, 1, 3).astype(np.int8)
    fav = np.zeros(len(h), dtype=np.int8)
    fs = pd.to_numeric(h["f_spread"], errors="coerce").to_numpy()
    known = is_nfl & np.isfinite(fs)
    fav[known] = np.where(fs[known] < -0.5, 1, np.where(fs[known] > 0.5, 2, 0)).astype(np.int8)
    fml = pd.to_numeric(h["f_close_ml"], errors="coerce").to_numpy()
    known = is_nhl & np.isfinite(fml)
    fav[known] = np.where(fml[known] >= 0.52, 1, np.where(fml[known] <= 0.48, 2, 0)).astype(np.int8)
    vel = np.zeros(len(h), dtype=np.int8)
    flm = pd.to_numeric(h["f_line_vs_modal"], errors="coerce").to_numpy()
    known = is_nfl & np.isfinite(flm)
    vel[known] = np.where(np.abs(flm[known]) > 1.0, 2, 1).astype(np.int8)
    hd = pd.DataFrame({
        "sport_name": h["sport_name"], "market_code": h["market_code"].fillna("game_moneyline"),
        "period": "full", "side_code": h["side_code"], "ask": h["ask"], "fair": h["fair"],
        "y_code": h["y_code"], "date": h["date"], "gid": h["gid"],
        "blowout": blow, "pace": pace, "rest": rest, "favdog": fav, "velocity": vel,
    })
    for s in SPORTS:
        sub = hd[hd["sport_name"] == s]
        if len(sub):
            frames[s].append(finalize_frame(sub.rename(columns={"sport_name": "sport", "market_code": "market",
                                                               "side_code": "side", "y_code": "y"}),
                                             "hist_realvig"))
    del h, hd, na
    gc.collect()

    # ---------------- 2. F3 game legs ----------------
    g_all, spread_map, total_map, ml_map = read_f3_game_map()
    g = pq.read_table(ROOT / "research/game_sim/stage/f3_game_legs.parquet").to_pandas()
    g["date"] = et_from_utc(g["game_start_utc"])
    g = g[(g["date"] <= MAX_DATE) & g["date"].notna() & g["hit"].isin([0, 1])].copy()
    g["ask"] = pd.to_numeric(g["ask"], errors="coerce")
    g = g[(g["ask"] >= 0.01) & (g["ask"] <= 0.99)].copy()
    g["core"] = event_core(g["ticker"])
    g["side_code"] = np.where(g["side"].str.lower() == "yes", 0, 1).astype(np.int8)
    g["period"] = "full"
    g["market_code"] = "game_moneyline"
    g["blowout"] = np.zeros(len(g), dtype=np.int8)
    g["pace"] = np.zeros(len(g), dtype=np.int8)
    for s in ["NBA", "NFL", "NHL"]:
        m = g["sport"].eq(s).to_numpy()
        if not m.any():
            continue
        sh = g.loc[m].copy()
        for i, row in sh.iterrows():
            core = row["core"]
            mt = row["market_type"]
            line = row["line"]
            if mt == "spread":
                main = spread_map.get(core, np.nan)
                if np.isfinite(main) and abs(float(line) - main) < 1e-6:
                    mc = "game_spread_main"
                elif np.isfinite(line) and np.min(np.abs(HOOKS - abs(float(line)))) < 1e-6:
                    mc = "game_spread_alt_key_hook"
                else:
                    mc = "game_spread_alt_other"
            elif mt == "total":
                main = total_map.get(core, np.nan)
                extreme = EXTREME_TOTAL[s]
                if np.isfinite(line) and float(line) >= extreme:
                    mc = "game_total_extreme_tail"
                elif np.isfinite(main) and abs(float(line) - main) < 1e-6:
                    mc = "game_total_main"
                else:
                    mc = "game_total_alt_other"
            else:
                mc = "game_moneyline"
            g.at[i, "market_code"] = mc
        # features
        sp = sh["core"].map(spread_map).to_numpy(dtype=float)
        tt = sh["core"].map(total_map).to_numpy(dtype=float)
        g.loc[m, "blowout"] = blowout_bucket(s, sp)
        g.loc[m, "pace"] = pace_bucket(s, tt)
    # favorite/underdog via moneyline team ask
    fav = np.zeros(len(g), dtype=np.int8)
    for i in range(len(g)):
        core = g["core"].iat[i]
        mt = g["market_type"].iat[i]
        if mt == "moneyline":
            team = str(g["ticker"].iat[i]).rsplit("-", 1)[-1]
            p = ml_map.get((core, team), np.nan)
            if np.isfinite(p):
                fav[i] = 1 if p >= 0.52 else (2 if p <= 0.48 else 0)
        elif mt == "spread":
            team = re.sub(r"\d+$", "", str(g["ticker"].iat[i]).rsplit("-", 1)[-1])
            p = ml_map.get((core, team), np.nan)
            if np.isfinite(p):
                fav[i] = 1 if p >= 0.52 else (2 if p <= 0.48 else 0)
    g["favdog"] = fav
    g["rest"] = 0
    g["velocity"] = 0
    g["fair"] = np.nan
    gd = g[["sport", "market_code", "period", "side_code", "ask", "fair", "hit", "date", "game_id",
            "blowout", "pace", "rest", "favdog", "velocity"]].rename(
        columns={"market_code": "market", "side_code": "side", "hit": "y", "game_id": "gid"}).copy()
    gd["sport_name"] = gd["sport"]
    meta["sources"]["f3_game_kalshi"] = {
        "rows_used": int(len(gd)), "date_min": str(gd["date"].min()), "date_max": str(gd["date"].max()),
        "dates": int(gd["date"].nunique()),
        "market_counts": gd["market"].value_counts().to_dict(),
        "dec_legs": int(((gd["date"] >= "2026-12-01") & (gd["date"] <= MAX_DATE)).sum()),
    }
    for s in ["NBA", "NFL", "NHL"]:
        sub = gd[gd["sport"] == s].drop(columns=["sport_name"])
        if len(sub):
            frames[s].append(finalize_frame(sub, "f3_game_kalshi"))
    del g, gd
    gc.collect()

    # ---------------- 3. F3 props ----------------
    # NBA props
    nba = pq.read_table(ROOT / "research/game_sim/stage/nba_f3_props.parquet",
                        columns=["sport", "market_type", "ticker", "side", "line", "ask", "hit",
                                 "game_date_pt", "game_start_utc", "team", "event_ticker", "game_id"]).to_pandas()
    nba["date"] = et_from_utc(nba["game_start_utc"])
    nba = nba[(nba["date"] <= MAX_DATE) & nba["date"].notna() & nba["hit"].isin([0, 1])].copy()
    nba["ask"] = pd.to_numeric(nba["ask"], errors="coerce")
    nba = nba[(nba["ask"] >= 0.01) & (nba["ask"] <= 0.99)].copy()
    nba["core"] = event_core(nba["ticker"])
    nba["market_code"] = nba["market_type"].map({
        "prop_points": "player_points", "prop_rebounds": "player_rebounds",
        "prop_assists": "player_assists", "prop_threes": "player_threes"}).fillna("player_points")
    nba["period"] = "full"
    nba["side_code"] = np.where(nba["side"].str.lower() == "yes", 0, 1).astype(np.int8)
    nba["blowout"] = blowout_bucket("NBA", nba["core"].map(spread_map).to_numpy(dtype=float))
    nba["pace"] = pace_bucket("NBA", nba["core"].map(total_map).to_numpy(dtype=float))
    fav = np.zeros(len(nba), dtype=np.int8)
    for i in range(len(nba)):
        p = ml_map.get((nba["core"].iat[i], str(nba["team"].iat[i])), np.nan)
        if np.isfinite(p):
            fav[i] = 1 if p >= 0.52 else (2 if p <= 0.48 else 0)
    nba["favdog"] = fav
    nba["rest"] = 0
    nba["velocity"] = 0
    nba["fair"] = np.nan
    nb = nba[["sport", "market_code", "period", "side_code", "ask", "fair", "hit", "date", "gid" if "gid" in nba else "ticker",
              "blowout", "pace", "rest", "favdog", "velocity"]].copy() if False else None
    # game_id is the gid column
    nb = nba[["sport", "market_code", "period", "side_code", "ask", "fair", "hit", "date", "game_id",
              "blowout", "pace", "rest", "favdog", "velocity"]].rename(
        columns={"market_code": "market", "side_code": "side", "hit": "y", "game_id": "gid"})
    nb["sport_name"] = "NBA"
    meta["sources"]["f3_nba_props_kalshi"] = {
        "rows_used": int(len(nb)), "date_min": str(nb["date"].min()), "date_max": str(nb["date"].max()),
        "dates": int(nb["date"].nunique()),
        "dec_legs": int(((nb["date"] >= "2026-12-01") & (nb["date"] <= MAX_DATE)).sum()),
    }
    frames["NBA"].append(finalize_frame(nb.drop(columns=["sport_name"]), "f3_props_kalshi"))
    del nba, nb
    gc.collect()

    # NHL props
    nhl = pq.read_table(ROOT / "research/game_sim/stage/nhl_f3_props.parquet",
                        columns=["ticker", "side", "line", "ask", "hit", "game_start_utc", "slate_date_et",
                                 "b2b", "rest", "travel_km", "event_ticker", "team", "game_id"]).to_pandas()
    nhl["date"] = et_from_utc(nhl["game_start_utc"])
    nhl = nhl[(nhl["date"] <= MAX_DATE) & nhl["date"].notna() & nhl["hit"].isin([0, 1])].copy()
    nhl["ask"] = pd.to_numeric(nhl["ask"], errors="coerce")
    nhl = nhl[(nhl["ask"] >= 0.01) & (nhl["ask"] <= 0.99)].copy()
    nhl["sport"] = "NHL"
    nhl["core"] = event_core(nhl["ticker"])
    nhl["market_code"] = "player_points"
    nhl["period"] = "full"
    nhl["side_code"] = np.where(nhl["side"].str.lower() == "yes", 0, 1).astype(np.int8)
    nhl["blowout"] = blowout_bucket("NHL", nhl["core"].map(spread_map).to_numpy(dtype=float))
    nhl["pace"] = pace_bucket("NHL", nhl["core"].map(total_map).to_numpy(dtype=float))
    nhl["favdog"] = 0
    known = nhl["b2b"].notna().to_numpy()
    nhl["rest"] = rest_bucket(b2b=nhl["b2b"].to_numpy(), travel=nhl["travel_km"].to_numpy(), known=known)
    nhl["velocity"] = 0
    nhl["fair"] = np.nan
    nd = nhl[["sport", "market_code", "period", "side_code", "ask", "fair", "hit", "date", "core",
              "blowout", "pace", "rest", "favdog", "velocity"]].rename(
        columns={"market_code": "market", "side_code": "side", "hit": "y", "core": "gid"})
    meta["sources"]["f3_nhl_props_kalshi"] = {
        "rows_used": int(len(nd)), "date_min": str(nd["date"].min()), "date_max": str(nd["date"].max()),
        "dates": int(nd["date"].nunique()),
        "dec_legs": int(((nd["date"] >= "2026-12-01") & (nd["date"] <= MAX_DATE)).sum()),
    }
    frames["NHL"].append(finalize_frame(nd, "f3_props_kalshi"))
    del nhl, nd
    gc.collect()

    # NFL props (one row per market/rung -> expand YES and NO from real yes_ask/no_ask)
    nf = pq.read_table(ROOT / "research/game_sim/stage/nfl_f3_props.parquet",
                       columns=["market", "line", "date", "hit_yes", "ticker", "yes_ask", "no_ask",
                                "abs_spread", "total_line", "is_favorite", "player_rest_days", "game_id",
                                "market_p"]).to_pandas()
    nf["date"] = et_from_date(nf["date"])
    nf = nf[(nf["date"] <= MAX_DATE) & nf["date"].notna() & nf["hit_yes"].isin([0, 1])].copy()
    nf["sport"] = "NFL"
    nf["period"] = "full"
    nf["market_code"] = nf["market"].map({
        "player_reception_yds": "player_rec_yds", "player_receptions": "player_receptions",
        "player_rush_yds": "player_rush_yds", "player_pass_yds": "player_pass_yds"}).fillna("player_other")
    nf["blowout"] = blowout_bucket("NFL", pd.to_numeric(nf["abs_spread"], errors="coerce").to_numpy())
    nf["pace"] = pace_bucket("NFL", pd.to_numeric(nf["total_line"], errors="coerce").to_numpy())
    isf = pd.to_numeric(nf["is_favorite"], errors="coerce").to_numpy()
    nf["favdog"] = np.where(isf == 1, 1, np.where(isf == 0, 2, 0)).astype(np.int8)
    rd = pd.to_numeric(nf["player_rest_days"], errors="coerce").to_numpy()
    known = np.isfinite(rd)
    nf["rest"] = np.where(known & (rd <= 4), 2, np.where(known, 3, 0)).astype(np.int8)
    nf["velocity"] = 0
    yes = nf.copy(); yes["side_code"] = 0; yes["ask"] = pd.to_numeric(yes["yes_ask"], errors="coerce"); yes["y"] = yes["hit_yes"].astype(int)
    no = nf.copy(); no["side_code"] = 1; no["ask"] = pd.to_numeric(no["no_ask"], errors="coerce"); no["y"] = 1 - no["hit_yes"].astype(int)
    nfl = pd.concat([yes, no], ignore_index=True)
    nfl = nfl[(nfl["ask"] >= 0.01) & (nfl["ask"] <= 0.99)].copy()
    nfl["fair"] = np.nan
    fd = nfl[["sport", "market_code", "period", "side_code", "ask", "fair", "y", "date", "game_id",
              "blowout", "pace", "rest", "favdog", "velocity"]].rename(
        columns={"market_code": "market", "side_code": "side", "game_id": "gid"})
    meta["sources"]["f3_nfl_props_kalshi"] = {
        "rows_used": int(len(fd)), "date_min": str(fd["date"].min()), "date_max": str(fd["date"].max()),
        "dates": int(fd["date"].nunique()),
        "dec_legs": int(((fd["date"] >= "2026-12-01") & (fd["date"] <= MAX_DATE)).sum()),
    }
    frames["NFL"].append(finalize_frame(fd, "f3_props_kalshi"))
    del nf, yes, no, nfl, fd
    gc.collect()

    # ---------------- 4. F3 NCAAB from f3_panel (YES + real-bid complement NO) ----------------
    fp = pq.read_table(ROOT / "research/freebuff_runs/fbq787_work/f3_panel.parquet",
                       columns=["sport_name", "family", "ticker", "event_ticker", "line", "ask_real",
                                "bid_real", "q_mkt", "model_p", "y", "game_date_pt", "is_alt",
                                "main_line", "game_key"]).to_pandas()
    fp = fp[fp["sport_name"] == "NCAAB"].copy()
    fp["date"] = ticker_et_date(fp["ticker"])
    fp = fp[(fp["date"] <= MAX_DATE) & fp["date"].notna() & fp["y"].isin([0, 1])].copy()
    fp["market_code"] = fp["family"].map({"NCAAB_total": "game_total_main",
                                          "NCAAB_spread": "game_spread_main"}).fillna("game_total_main")
    fp["period"] = "full"
    fp["core"] = event_core(fp["ticker"])
    fp["sport"] = "NCAAB"
    # main total per event from non-alt total rows; main spread bucket uses is_alt
    ev_total = {}
    for ev, grp in fp[fp["family"] == "NCAAB_total"].groupby("event_ticker", sort=False):
        nonalt = grp[~grp["is_alt"].astype(bool)]
        val = float(nonalt["line"].median()) if len(nonalt) else float(grp["line"].median())
        ev_total[ev] = val
    fp["pace"] = pace_bucket("NCAAB", fp["event_ticker"].map(ev_total).to_numpy(dtype=float))
    # blowout proxy: median non-alt spread line per event
    ev_spread = {}
    for ev, grp in fp[fp["family"] == "NCAAB_spread"].groupby("event_ticker", sort=False):
        nonalt = grp[~grp["is_alt"].astype(bool)]
        val = float(nonalt["line"].median()) if len(nonalt) else float(grp["line"].median())
        ev_spread[ev] = val
    fp["blowout"] = blowout_bucket("NCAAB", fp["event_ticker"].map(ev_spread).to_numpy(dtype=float))
    # bucket alt totals/spreads
    is_spread = fp["family"].eq("NCAAB_spread").to_numpy()
    is_alt = fp["is_alt"].astype(bool).to_numpy()
    line = pd.to_numeric(fp["line"], errors="coerce").to_numpy()
    mc = fp["market_code"].to_numpy().copy()
    sp_alt = is_spread & is_alt
    hook = np.isin(np.abs(line), HOOKS)
    mc[sp_alt & hook] = "game_spread_alt_key_hook"
    mc[sp_alt & (~hook)] = "game_spread_alt_other"
    tot_alt = (~is_spread) & is_alt
    mc[tot_alt & (line >= EXTREME_TOTAL["NCAAB"])] = "game_total_extreme_tail"
    mc[tot_alt & (line < EXTREME_TOTAL["NCAAB"])] = "game_total_alt_other"
    fp["market_code"] = mc
    fp["rest"] = 0
    fp["favdog"] = 0
    fp["velocity"] = 0
    fp["fair"] = np.nan
    ay = pd.to_numeric(fp["ask_real"], errors="coerce").to_numpy()
    by = pd.to_numeric(fp["bid_real"], errors="coerce").to_numpy()
    yes = fp.copy(); yes["side_code"] = 0; yes["ask"] = ay; yes["y_side"] = yes["y"].astype(int)
    no = fp.copy(); no["side_code"] = 1; no["ask"] = 1.0 - by; no["y_side"] = 1 - no["y"].astype(int)
    both = pd.concat([yes, no], ignore_index=True)
    both = both[(both["ask"] >= 0.01) & (both["ask"] <= 0.99)].copy()
    nd = both[["sport", "market_code", "period", "side_code", "ask", "fair", "y_side", "date", "core",
               "blowout", "pace", "rest", "favdog", "velocity"]].rename(
        columns={"market_code": "market", "side_code": "side", "y_side": "y", "core": "gid"})
    meta["sources"]["f3_ncaab_kalshi"] = {
        "rows_used": int(len(nd)), "date_min": str(nd["date"].min()), "date_max": str(nd["date"].max()),
        "dates": int(nd["date"].nunique()),
        "dec_legs": int(((nd["date"] >= "2026-12-01") & (nd["date"] <= MAX_DATE)).sum()),
        "note": "YES ask=ask_real; NO ask=1-bid_real (real Kalshi book complement)",
    }
    frames["NCAAB"].append(finalize_frame(nd, "f3_ncaab_kalshi"))
    del fp, yes, no, both, nd
    gc.collect()

    # ---------------- 5. F3 period legs (NBA/NHL) ----------------
    for p in ["nba_periods_legs.parquet", "nhl_periods_legs.parquet"]:
        pd_df = pq.read_table(ROOT / "research/game_sim/stage" / p).to_pandas()
        pd_df["date"] = et_from_date(pd_df["gamedate"])
        pd_df = pd_df[(pd_df["date"] <= MAX_DATE) & pd_df["date"].notna()
                      & pd_df["hit"].isin([0, 1])].copy()
        pd_df["ask_side"] = pd.to_numeric(pd_df["ask_s"], errors="coerce")
        pd_df = pd_df[(pd_df["ask_side"] >= 0.01) & (pd_df["ask_side"] <= 0.99)].copy()
        pd_df["sport"] = pd_df["sport"].str.upper()
        pd_df["side_code"] = np.where(pd_df["side"].str.upper() == "YES", 0, 1).astype(np.int8)
        pd_df["period_code"] = pd_df["period"].astype(str)
        pd_df["market_code"] = pd_df["mtype"].map({
            "TOTAL": "game_total_main", "SPREAD": "game_spread_main",
            "TEAMTOTAL": "team_total", "WINNER": "game_moneyline"}).fillna("game_total_main")
        pd_df["line"] = pd.to_numeric(pd_df["strike"], errors="coerce")
        # derive main line per (gid,period,mtype) from YES ask closest to .5
        main_key = {}
        for key, grp in pd_df.groupby(["gid", "period", "mtype"], sort=False):
            yy = grp[grp["side"] == "YES"]
            if len(yy):
                idx = (yy["ask_side"].astype(float) - 0.5).abs().idxmin()
                main_key[key] = float(yy.loc[idx, "line"])
        for i, row in pd_df.iterrows():
            key = (row["gid"], row["period"], row["mtype"])
            main = main_key.get(key, np.nan)
            ln = row["line"]
            if row["mtype"] == "SPREAD":
                if np.isfinite(main) and np.isfinite(ln) and abs(ln - main) < 1e-6:
                    pd_df.at[i, "market_code"] = "game_spread_main"
                elif np.isfinite(ln) and np.min(np.abs(HOOKS - abs(ln))) < 1e-6:
                    pd_df.at[i, "market_code"] = "game_spread_alt_key_hook"
                else:
                    pd_df.at[i, "market_code"] = "game_spread_alt_other"
            elif row["mtype"] == "TOTAL":
                if np.isfinite(main) and np.isfinite(ln) and abs(ln - main) < 1e-6:
                    pd_df.at[i, "market_code"] = "game_total_main"
                else:
                    pd_df.at[i, "market_code"] = "game_total_alt_other"
        pd_df["blowout"] = np.zeros(len(pd_df), dtype=np.int8)
        pd_df["pace"] = np.zeros(len(pd_df), dtype=np.int8)
        for s in ["NBA", "NHL"]:
            m = pd_df["sport"].eq(s).to_numpy()
            if m.any():
                pd_df.loc[m, "blowout"] = blowout_bucket(s, pd_df.loc[m, "gid"].map(spread_map).to_numpy(dtype=float))
                pd_df.loc[m, "pace"] = pace_bucket(s, pd_df.loc[m, "gid"].map(total_map).to_numpy(dtype=float))
        pd_df["rest"] = 0
        pd_df["favdog"] = 0
        pd_df["velocity"] = 0
        pd_df["fair"] = np.nan
        pd_df["gid_s"] = pd_df["gid"].astype(str)
        od = pd_df[["sport", "market_code", "period_code", "side_code", "ask_side", "fair", "hit", "date", "gid_s",
                    "blowout", "pace", "rest", "favdog", "velocity"]].rename(
            columns={"market_code": "market", "period_code": "period", "side_code": "side", "ask_side": "ask",
                     "hit": "y", "gid_s": "gid"})
        meta["sources"][f"f3_periods_{p.split('_')[0]}"] = {
            "rows_used": int(len(od)), "date_min": str(od["date"].min()), "date_max": str(od["date"].max()),
            "dates": int(od["date"].nunique()),
            "dec_legs": int(((od["date"] >= "2026-12-01") & (od["date"] <= MAX_DATE)).sum()),
            "note": "ask=ask_s (side-specific real Kalshi ask); y=hit (side outcome)",
        }
        for s in od["sport"].unique():
            sub = od[od["sport"] == s]
            frames[s].append(finalize_frame(sub, "f3_periods_kalshi"))
        del pd_df, od
        gc.collect()

    # ---------------- 6. PROT star-floor legs ----------------
    pr = pq.read_table(ROOT / "research/runpod_gpu/batch08_out/stage3_protected_legs_with_alternatives.parquet",
                       columns=["sport", "date", "ask", "hit", "market_family", "ticker", "game"]).to_pandas()
    pr["date"] = et_from_date(pr["date"])
    pr = pr[(pr["date"] <= MAX_DATE) & pr["date"].notna() & pr["hit"].isin([0, 1])].copy()
    pr["ask"] = pd.to_numeric(pr["ask"], errors="coerce")
    pr = pr[(pr["ask"] >= 0.01) & (pr["ask"] <= 0.99)].copy()
    pr["market"] = "prot_star_floor"
    pr["period"] = "full"
    pr["side"] = 0
    pr["y"] = pr["hit"].astype(int)
    pr["fair"] = np.nan
    pr["blowout"] = 0; pr["pace"] = 0; pr["rest"] = 0; pr["favdog"] = 0; pr["velocity"] = 0
    prd = pr[["sport", "market", "period", "side", "ask", "fair", "y", "date", "game",
              "blowout", "pace", "rest", "favdog", "velocity"]].rename(columns={"game": "gid"})
    meta["sources"]["prot_kalshi"] = {
        "rows_used": int(len(prd)), "date_min": str(prd["date"].min()), "date_max": str(prd["date"].max()),
        "dates": int(prd["date"].nunique()),
        "dec_legs": int(((prd["date"] >= "2026-12-01") & (prd["date"] <= MAX_DATE)).sum()),
        "market_families": pr["market_family"].value_counts().to_dict(),
        "note": "real *PROT Kalshi asks from derived batch08 panel; thin 8-date F3-only coverage; no train/val",
    }
    for s in ["NBA", "NFL"]:
        sub = prd[prd["sport"] == s]
        if len(sub):
            frames[s].append(finalize_frame(sub, "prot_kalshi"))
    del pr, prd
    gc.collect()

    # ---------------- 7. College pregame Kalshi (NCAAF + NCAAB, T-24h real asks) ----------------
    cp = pq.read_table(ROOT / "research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet",
                       columns=["ticker", "event_ticker", "series", "horizon", "scheduled_start_utc",
                                "result", "yes_sub_title", "yes_bid", "yes_ask"]).to_pandas()
    cp = cp[(cp["horizon"] == "t24") & cp["series"].isin(
        ["KXNCAAFSPREAD", "KXNCAAFTOTAL", "KXNCAAFGAME",
         "KXNCAAMBSPREAD", "KXNCAAMBTOTAL", "KXNCAAMBGAME"])].copy()
    cp["date"] = et_from_utc(cp["scheduled_start_utc"])
    cp = cp[(cp["date"] <= MAX_DATE) & cp["date"].notna()].copy()
    cp["sport"] = np.where(cp["series"].str.startswith("KXNCAAF"), "NCAAF", "NCAAB")
    cp["period"] = "full"
    cp["core"] = event_core(cp["ticker"])
    cp["is_game"] = cp["series"].str.endswith("GAME")
    cp["is_spread"] = cp["series"].str.endswith("SPREAD")
    cp["is_total"] = cp["series"].str.endswith("TOTAL")
    cp["line"] = np.where(cp["is_spread"] | cp["is_total"],
                          pd.to_numeric(cp["yes_sub_title"].str.extract(r"([0-9]+\.5)")[0], errors="coerce"), 0.0)
    cp["yes_ask"] = pd.to_numeric(cp["yes_ask"], errors="coerce")
    cp["yes_bid"] = pd.to_numeric(cp["yes_bid"], errors="coerce")
    cp["result_yes"] = np.where(cp["result"] == "yes", 1, 0)
    cp["team_abbr"] = [re.sub(r"\d+$", "", str(t).rsplit("-", 1)[-1]) if "-" in str(t) else ""
                       for t in cp["ticker"]]
    # main total/spread per event
    ev_total = {}
    ev_spread = {}
    for ev, grp in cp[cp["is_total"]].groupby("event_ticker", sort=False):
        if len(grp):
            idx = (grp["yes_ask"].astype(float) - 0.5).abs().idxmin()
            ev_total[ev] = float(grp.loc[idx, "line"])
    for ev, grp in cp[cp["is_spread"]].groupby("event_ticker", sort=False):
        if len(grp):
            idx = (grp["yes_ask"].astype(float) - 0.5).abs().idxmin()
            ev_spread[ev] = float(grp.loc[idx, "line"])
    # moneyline team probability map
    ml_prob = {}
    for _, r in cp[cp["is_game"]].iterrows():
        ml_prob[(r["event_ticker"], r["team_abbr"])] = float(r["yes_ask"])
    # build sides
    yes = cp.copy(); yes["side_code"] = 0; yes["ask"] = yes["yes_ask"]; yes["y"] = yes["result_yes"]
    no = cp.copy(); no["side_code"] = 1; no["ask"] = 1.0 - no["yes_bid"]; no["y"] = 1 - no["result_yes"]
    both = pd.concat([yes, no], ignore_index=True)
    both = both[(both["ask"] >= 0.01) & (both["ask"] <= 0.99)].copy()
    both["market"] = np.where(both["is_game"], "game_moneyline",
                              np.where(both["is_spread"], "game_spread_main", "game_total_main"))
    # alt buckets
    is_sp = both["is_spread"].to_numpy()
    is_tot = both["is_total"].to_numpy()
    ln = both["line"].to_numpy(dtype=float)
    mn_sp = both["event_ticker"].map(ev_spread).to_numpy(dtype=float)
    mn_tot = both["event_ticker"].map(ev_total).to_numpy(dtype=float)
    mc = both["market"].to_numpy().copy()
    alt_sp = is_sp & (~np.isclose(ln, mn_sp))
    hook = np.isin(np.abs(ln), HOOKS)
    mc[alt_sp & hook] = "game_spread_alt_key_hook"
    mc[alt_sp & (~hook)] = "game_spread_alt_other"
    alt_tot = is_tot & (~np.isclose(ln, mn_tot))
    extreme = both["sport"].map(EXTREME_TOTAL).to_numpy(dtype=float)
    mc[alt_tot & (ln >= extreme)] = "game_total_extreme_tail"
    mc[alt_tot & (ln < extreme)] = "game_total_alt_other"
    both["market"] = mc
    # features
    blow = np.zeros(len(both), dtype=np.int8)
    pace = np.zeros(len(both), dtype=np.int8)
    for s in ["NCAAF", "NCAAB"]:
        m = both["sport"].eq(s).to_numpy()
        if m.any():
            # spread value if spread row itself is alt? use event main spread
            blow[m] = blowout_bucket(s, mn_sp[m])
            pace[m] = pace_bucket(s, mn_tot[m])
    both["blowout"] = blow
    both["pace"] = pace
    both["rest"] = 0
    both["velocity"] = 0
    fav = np.zeros(len(both), dtype=np.int8)
    for i in range(len(both)):
        if both["is_game"].iat[i]:
            p = ml_prob.get((both["event_ticker"].iat[i], both["team_abbr"].iat[i]), np.nan)
        elif both["is_spread"].iat[i]:
            p = ml_prob.get((both["event_ticker"].iat[i], both["team_abbr"].iat[i]), np.nan)
        else:
            p = np.nan
        if np.isfinite(p):
            fav[i] = 1 if p >= 0.52 else (2 if p <= 0.48 else 0)
    both["favdog"] = fav
    both["fair"] = np.nan
    both["gid"] = both["core"]
    cd = both[["sport", "market", "period", "side_code", "ask", "fair", "y", "date", "gid",
               "blowout", "pace", "rest", "favdog", "velocity"]].rename(columns={"side_code": "side"})
    meta["sources"]["college_pregame_kalshi"] = {
        "rows_used": int(len(cd)), "date_min": str(cd["date"].min()), "date_max": str(cd["date"].max()),
        "dates": int(cd["date"].nunique()),
        "by_sport": cd["sport"].value_counts().to_dict(),
        "note": "T-24h real Kalshi yes_bid/yes_ask; NO ask=1-yes_bid book complement; 2025-26/2026-27 F3ish only (no train)",
    }
    for s in ["NCAAF", "NCAAB"]:
        sub = cd[cd["sport"] == s]
        if len(sub):
            frames[s].append(finalize_frame(sub, "college_pregame_kalshi"))
    del cp, yes, no, both, cd
    gc.collect()

    # ---------------- 8. MLB real-vig consensus totals ----------------
    mlb = pq.read_table(ROOT / "research/freebuff_runs/fbq530_work/games_panel.parquet",
                        columns=["season", "slate_date", "game_utc", "home_score", "away_score",
                                 "total_runs", "consensus_total", "consensus_p_over", "consensus_spread",
                                 "betmgm_over", "betmgm_under", "fanduel_over", "fanduel_under",
                                 "caesars_over", "caesars_under", "bet365_over", "bet365_under",
                                 "draftkings_over", "draftkings_under", "bet_rivers_ny_over",
                                 "bet_rivers_ny_under"]).to_pandas()
    mlb["date"] = et_from_utc(mlb["game_utc"])
    mlb = mlb[(mlb["date"] <= MAX_DATE) & mlb["date"].notna() & mlb["total_runs"].notna()
              & mlb["consensus_total"].notna() & mlb["consensus_p_over"].notna()].copy()
    mlb = mlb[mlb["total_runs"] != mlb["consensus_total"]].copy()
    books = ["betmgm", "fanduel", "caesars", "bet365", "draftkings", "bet_rivers_ny"]
    over_raw = np.full((len(mlb), len(books)), np.nan)
    under_raw = np.full((len(mlb), len(books)), np.nan)
    for j, b in enumerate(books):
        o = pd.to_numeric(mlb[f"{b}_over"], errors="coerce").to_numpy()
        u = pd.to_numeric(mlb[f"{b}_under"], errors="coerce").to_numpy()
        valid = np.isfinite(o) & np.isfinite(u) & (o >= 1.02) & (o <= 20) & (u >= 1.02) & (u <= 20)
        over_raw[valid, j] = 1.0 / o[valid]
        under_raw[valid, j] = 1.0 / u[valid]
    ask_over = np.nanmean(over_raw, axis=1)
    ask_under = np.nanmean(under_raw, axis=1)
    fair_over = pd.to_numeric(mlb["consensus_p_over"], errors="coerce").to_numpy()
    fair_under = 1.0 - fair_over
    y_over = (mlb["total_runs"].to_numpy() > mlb["consensus_total"].to_numpy()).astype(int)
    y_under = 1 - y_over
    yes = pd.DataFrame({
        "sport": "MLB", "market": np.where(mlb["consensus_total"].to_numpy() >= EXTREME_TOTAL["MLB"],
                                          "game_total_extreme_tail", "game_total_main"),
        "period": "full", "side": 0, "ask": ask_over, "fair": fair_over, "y": y_over,
        "date": mlb["date"].to_numpy(), "gid": mlb["game_utc"].astype(str).to_numpy(),
        "pace": pace_bucket("MLB", mlb["consensus_total"].to_numpy()),
    })
    no = pd.DataFrame({
        "sport": "MLB", "market": np.where(mlb["consensus_total"].to_numpy() >= EXTREME_TOTAL["MLB"],
                                          "game_total_extreme_tail", "game_total_main"),
        "period": "full", "side": 1, "ask": ask_under, "fair": fair_under, "y": y_under,
        "date": mlb["date"].to_numpy(), "gid": mlb["game_utc"].astype(str).to_numpy(),
        "pace": pace_bucket("MLB", mlb["consensus_total"].to_numpy()),
    })
    md = pd.concat([yes, no], ignore_index=True)
    md = md[np.isfinite(md["ask"]) & (md["ask"] > md["fair"] + 1e-9)
            & (md["ask"] >= 0.01) & (md["ask"] <= 0.99)].copy()
    md["blowout"] = 0; md["rest"] = 0; md["favdog"] = 0; md["velocity"] = 0
    meta["sources"]["mlb_consensus_realvig"] = {
        "rows_used": int(len(md)), "date_min": str(md["date"].min()), "date_max": str(md["date"].max()),
        "dates": int(md["date"].nunique()),
        "ask_gt_fair_all": True,
        "note": "real-vig consensus ask from mean book decimal-odds raw implied prob (includes vig); fair=consensus_p_over devig; not Kalshi ask",
    }
    frames["MLB"].append(finalize_frame(md, "mlb_consensus_realvig"))
    del mlb, yes, no, md, over_raw, under_raw
    gc.collect()

    # ---------------- 9. gh029 sharp-consensus velocity rows (real-vig book consensus) ----------------
    for key, path in [("nba", ROOT / "research/freebuff_runs/gh029_work/panel_multi_NBA.parquet"),
                      ("nhl", ROOT / "research/freebuff_runs/gh029_work/panel_multi_NHL.parquet")]:
        p = pq.read_table(path, columns=["sport", "season", "date_et", "event_id", "market", "pn", "line",
                                         "snap", "lead_min", "side", "raw_p", "fair_p", "y_side",
                                         "d_cons_prev", "has_prev", "nb"]).to_pandas()
        p["raw_p"] = pd.to_numeric(p["raw_p"], errors="coerce")
        p["fair_p"] = pd.to_numeric(p["fair_p"], errors="coerce")
        p["y_side"] = pd.to_numeric(p["y_side"], errors="coerce")
        p = p[np.isfinite(p["raw_p"]) & np.isfinite(p["fair_p"]) & p["y_side"].isin([0, 1])].copy()
        p["date_et"] = et_from_date(p["date_et"])
        p = p[(p["date_et"] <= MAX_DATE) & p["date_et"].notna()].copy()
        # consensus per event/market/player/line/snapshot/side
        g = p.groupby(["sport", "season", "date_et", "event_id", "market", "pn", "line", "snap", "side"],
                      as_index=False).agg(ask=("raw_p", "mean"), fair=("fair_p", "first"),
                                          y=("y_side", "first"), vel=("d_cons_prev", "first"),
                                          lead=("lead_min", "first"))
        # last pregame snapshot per unique leg
        g["lead_pos"] = pd.to_numeric(g["lead"], errors="coerce")
        g = g[g["lead_pos"] > 0].sort_values("lead_pos").groupby(
            ["sport", "date_et", "event_id", "market", "pn", "line", "side"], as_index=False).first()
        g = g[(g["ask"] > g["fair"] + 1e-9) & (g["ask"] >= 0.01) & (g["ask"] <= 0.99)].copy()
        g["sport"] = g["sport"].str.upper()
        g["market_code"] = g["market"].map({
            "player_points": "player_points", "player_threes": "player_threes",
            "player_rebounds": "player_rebounds", "player_assists": "player_assists",
            "player_shots_on_goal": "player_sog"}).fillna("player_points")
        g["period"] = "full"
        g["side_code"] = np.where(g["side"].astype(str).str.lower().eq("over"), 0, 1).astype(np.int8)
        vel = pd.to_numeric(g["vel"], errors="coerce").to_numpy()
        known = np.isfinite(vel)
        vb = np.zeros(len(g), dtype=np.int8)
        vb[known] = np.where(np.abs(vel[known]) > 0.02, 2, 1).astype(np.int8)
        g["velocity"] = vb
        g["blowout"] = 0; g["pace"] = 0; g["rest"] = 0; g["favdog"] = 0
        g["date"] = g["date_et"]
        g["gid"] = g["event_id"].astype(str)
        vd = g[["sport", "market_code", "period", "side_code", "ask", "fair", "y", "date", "gid",
                "blowout", "pace", "rest", "favdog", "velocity"]].rename(
            columns={"market_code": "market", "side_code": "side"})
        meta["sources"][f"velocity_consensus_{key}"] = {
            "rows_used": int(len(vd)), "date_min": str(vd["date"].min()), "date_max": str(vd["date"].max()),
            "dates": int(vd["date"].nunique()),
            "ask_gt_fair_all": True,
            "velocity_nonnull": int(known.sum()),
            "note": "real-vig book consensus ask=mean raw_p; last pregame snapshot per leg; velocity bucket on |d_cons_prev| > 0.02",
        }
        for s in vd["sport"].unique():
            frames[s].append(finalize_frame(vd[vd["sport"] == s], "velocity_consensus_realvig"))
        del p, g, vd
        gc.collect()

    # ---------------- write per-sport inputs ----------------
    meta["sports"] = {}
    total_rows = 0
    for s in SPORTS:
        if not frames[s]:
            continue
        df = pd.concat(frames[s], ignore_index=True)
        df = df[df["date"] <= MAX_DATE].copy()
        # attach cost/fee for convenience
        df["cost"] = (df["ask"].astype(np.float64) + fee_ceil(df["ask"].astype(np.float64))).astype(np.float32)
        # keep only compact columns
        keep = ["sport", "market", "period", "side", "price_band", "blowout", "pace", "rest",
                "favdog", "velocity", "ask", "fair", "cost", "y", "source", "split", "f3_dec", "date", "gid"]
        df = df[keep].copy()
        for c in ["sport", "market", "period", "side", "price_band", "blowout", "pace", "rest",
                  "favdog", "velocity", "y", "source", "split", "f3_dec"]:
            df[c] = df[c].astype(np.int8)
        df["ask"] = df["ask"].astype(np.float32)
        df["fair"] = df["fair"].astype(np.float32)
        df["cost"] = df["cost"].astype(np.float32)
        out = INPUTS / f"legs_{s}.parquet"
        df.to_parquet(out, index=False, compression="zstd")
        total_rows += len(df)
        meta["sports"][s] = {
            "rows": int(len(df)),
            "bytes": int(out.stat().st_size),
            "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
            "dates": int(df["date"].nunique()),
            "split_rows": df["split"].map(dict(enumerate(SPLITS[:3]))).value_counts().to_dict(),
            "source_rows": df["source"].map(dict(enumerate(SOURCES))).value_counts().to_dict(),
            "market_rows": df["market"].map(dict(enumerate(MARKETS))).value_counts().to_dict(),
            "period_rows": df["period"].map(dict(enumerate(PERIODS))).value_counts().to_dict(),
            "mean_ask": float(df["ask"].mean()),
            "ask_gt_fair_hist": bool((df.loc[df["source"] == SOURCE_IDX["hist_realvig"], "ask"].astype(float)
                                      > df.loc[df["source"] == SOURCE_IDX["hist_realvig"], "fair"].astype(float) + 1e-9).all())
                if (df["source"] == SOURCE_IDX["hist_realvig"]).any() else None,
        }
        frames[s] = [df]
        gc.collect()

    # F3 Dec 2026 core coverage check (exclude PROT, college)
    f3dec = []
    for s in SPORTS:
        if frames[s]:
            df = frames[s][0]
            m = (df["f3_dec"] == 1) & (~df["source"].isin([SOURCE_IDX["prot_kalshi"], SOURCE_IDX["college_pregame_kalshi"]]))
            if m.any():
                f3dec.append(df.loc[m, ["date", "source", "sport"]])
    if f3dec:
        fd = pd.concat(f3dec, ignore_index=True)
        meta["f3_dec_coverage"] = {
            "dates": int(fd["date"].nunique()),
            "legs": int(len(fd)),
            "date_min": str(fd["date"].min()),
            "date_max": str(fd["date"].max()),
            "source_counts": fd["source"].map(dict(enumerate(SOURCES))).value_counts().to_dict(),
            "sport_counts": fd["sport"].map(dict(enumerate(SPORTS))).value_counts().to_dict(),
            "gate_15_dates_23k_legs": bool(fd["date"].nunique() >= 15 and len(fd) >= 23000),
        }
    else:
        meta["f3_dec_coverage"] = {"dates": 0, "legs": 0, "gate_15_dates_23k_legs": False}

    # ---------------- sets input ----------------
    st_parts = []
    for path, src in [(ROOT / "research/freebuff_runs/gh030_work/sets_hist.parquet", "sets_hist"),
                      (ROOT / "research/freebuff_runs/gh030_work/sets_f3.parquet", "sets_f3")]:
        sf = pq.read_table(path, columns=["p1", "p2", "p3", "a1", "a2", "a3", "y1", "y2", "y3",
                                          "family", "sport", "season", "date", "corr_regime",
                                          "side_pattern", "price_band"]).to_pandas()
        sf["date"] = et_from_date(sf["date"])
        sf = sf[(sf["date"] <= MAX_DATE) & sf["date"].notna()].copy()
        # enforce real-vig: every ask strictly > fair p
        ok = np.ones(len(sf), dtype=bool)
        for i in [1, 2, 3]:
            p = pd.to_numeric(sf[f"p{i}"], errors="coerce").to_numpy()
            a = pd.to_numeric(sf[f"a{i}"], errors="coerce").to_numpy()
            y = pd.to_numeric(sf[f"y{i}"], errors="coerce").to_numpy()
            ok &= np.isfinite(p) & np.isfinite(a) & np.isfinite(y) & (a > p + 1e-9) & (a >= 0.01) & (a <= 0.99) & np.isin(y, [0, 1])
        sf = sf[ok].copy()
        sf["src"] = src
        st_parts.append(sf)
    st = pd.concat(st_parts, ignore_index=True)
    fams = ["nba_same_player_multi", "ncaab_same_game_markets", "nba_same_game_diff_players",
            "nfl_same_game_diff_players", "ncaab_cross_game", "mixed_sport",
            "nhl_same_game_diff_players", "nba_cross_game", "nfl_cross_game", "nested_lines"]
    fam_idx = {f: i for i, f in enumerate(fams)}
    sport_list = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB", "MIXED"]
    sport_map = {s: i for i, s in enumerate(sport_list)}
    corrs = ["mixed_direction", "all_yes", "all_no", "ml_sp_aligned", "ml_sp_opposed", "indep", "nested_same_direction"]
    corr_idx = {c: i for i, c in enumerate(corrs)}
    pb_map = {"P_low": 0, "P_mid": 1, "P_high": 2}
    # side pattern code: bit i = 1 for NO on leg i+1
    pat_map = {}
    for i in range(8):
        parts = ["N" if (i >> k) & 1 else "Y" for k in range(3)]
        pat_map["".join(parts)] = i
    st["family_code"] = st["family"].map(fam_idx).fillna(0).astype(np.int8)
    st["sport_code"] = st["sport"].map(sport_map).fillna(6).astype(np.int8)
    st["corr_code"] = st["corr_regime"].map(corr_idx).fillna(0).astype(np.int8)
    st["price_code"] = st["price_band"].map(pb_map).fillna(1).astype(np.int8)
    st["pattern_code"] = st["side_pattern"].map(pat_map).fillna(0).astype(np.int8)
    st["split"] = split_code(st["date"])
    st["f3_dec"] = ((st["date"] >= "2026-12-01") & (st["date"] <= MAX_DATE) & st["src"].eq("sets_f3")).astype(np.int8)
    out_st = st[["p1", "p2", "p3", "a1", "a2", "a3", "y1", "y2", "y3", "family_code", "sport_code",
                 "corr_code", "price_code", "pattern_code", "split", "f3_dec", "date"]].copy()
    for c in ["p1", "p2", "p3", "a1", "a2", "a3"]:
        out_st[c] = out_st[c].astype(np.float32)
    for c in ["y1", "y2", "y3", "family_code", "sport_code", "corr_code", "price_code", "pattern_code", "split", "f3_dec"]:
        out_st[c] = out_st[c].astype(np.int8)
    st_path = INPUTS / "sets_v1.parquet"
    out_st.to_parquet(st_path, index=False, compression="zstd")
    meta["sets"] = {
        "rows": int(len(out_st)), "bytes": int(st_path.stat().st_size),
        "date_min": str(out_st["date"].min()), "date_max": str(out_st["date"].max()),
        "dates": int(out_st["date"].nunique()),
        "split_rows": out_st["split"].map(dict(enumerate(SPLITS[:3]))).value_counts().to_dict(),
        "families": fams, "sports": sport_list, "corr_regimes": corrs,
        "price_bands": ["P_low", "P_mid", "P_high"],
        "side_patterns": [f"{'N' if (i>>0)&1 else 'Y'}{'N' if (i>>1)&1 else 'Y'}{'N' if (i>>2)&1 else 'Y'}" for i in range(8)],
        "real_vig_gate": "all legs a_i > p_i+1e-9; nested_lines present but F3-only no train",
        "source_counts": st["src"].value_counts().to_dict(),
    }

    # grid counts
    single_slice = len(MARKETS) * len(PERIODS) * 2 * 6 * 4 * 4 * 4 * 3 * 3
    meta["grid"] = {
        "single_leg_slice_per_sport": single_slice,
        "single_leg_cells_total": single_slice * len(SPORTS),
        "single_cluster_slice_per_sport": len(MARKETS) * len(PERIODS) * 2 * 6 * 4 * 4,
        "single_cluster_cells_total": len(MARKETS) * len(PERIODS) * 2 * 6 * 4 * 4 * len(SPORTS),
        "sets_cells_total": len(fams) * len(sport_list) * 2 * 2 * 8 * len(corrs) * 3,
    }
    meta["grid"]["all_tested_combinations"] = (
        meta["grid"]["single_leg_cells_total"] + meta["grid"]["single_cluster_cells_total"]
        + meta["grid"]["sets_cells_total"]
    )
    meta["total_leg_rows"] = int(total_rows)
    # write metadata
    (WORK / "inputs_meta.json").write_text(json.dumps(meta, indent=2, default=str))
    print(json.dumps({
        "total_leg_rows": total_rows,
        "sports": {s: meta["sports"].get(s, {}).get("rows") for s in SPORTS},
        "f3_dec_coverage": meta.get("f3_dec_coverage"),
        "sets_rows": meta["sets"]["rows"],
        "grid": meta["grid"],
        "source_rows": {k: v.get("rows_used") for k, v in meta["sources"].items()},
    }, indent=2, default=str))


if __name__ == "__main__":
    main()
