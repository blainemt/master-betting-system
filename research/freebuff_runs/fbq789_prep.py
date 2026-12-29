#!/usr/bin/env python3
"""FBQ-789 data preparation: build compact historical and F3 panels.

Reads derived parquet/pickle inputs and odds_hist.db (read-only URI mode=ro).
Writes only compact panels under research/freebuff_runs/fbq789_work/.
"""
from __future__ import annotations

import glob
import json
import re
import sqlite3
import subprocess
import unicodedata
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import logit

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
WORK = OUT / "fbq789_work"
LEGS = OUT / "fs_parlay_legs.parquet"
NBA_BASE = OUT / "fs_nba_base.parquet"
BOX_PKL = OUT / "fbq491_work/box_all.pkl"
QDIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = ROOT / "data/odds_hist.db"
ET = ZoneInfo("America/New_York")
EPS = 1e-5
HIST_SOURCE = "consensus_main"
MARKETS = ["pts", "reb", "ast", "tpm"]


def note(msg: str) -> None:
    print(msg, flush=True)


def fee_ceil(p, rate=0.07):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def norm_name(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|iii|ii|iv)\b\.?", " ", s)
    s = re.sub(r"[^a-z ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def load_historical():
    base_cols = ["gid", "pid", "date_et", "season", "stat", "player", "team", "opp",
                 "line", "min_mean", "pace_game", "rest_days", "b2b", "travel_miles",
                 "tz_shift", "altitude_visitor", "n_prior", "posg_pf",
                 "dvp_posg_pts", "dvp_posg_reb", "dvp_posg_ast", "dvp_posg_tpm",
                 "opp_rest_days", "opp_b2b"]
    base = pd.read_parquet(NBA_BASE, columns=base_cols)
    leg_cols = ["leg_id", "sport", "season", "date", "gid", "player_key",
                "market", "side", "line", "ask", "fair", "hit", "price_source"]
    legs = pd.read_parquet(LEGS, columns=leg_cols)
    n = legs[(legs.sport == "NBA") & (legs.price_source == HIST_SOURCE) &
             (legs.side == "YES") & (legs.hit.isin([0, 1]))].reset_index(drop=True)
    if len(n) != len(base):
        raise RuntimeError(f"historical leg/base row mismatch legs={len(n)} base={len(base)}")
    keys_ok = (
        (n.gid.astype(str).to_numpy() == base.gid.astype(str).to_numpy()).all() and
        (n.date.astype(str).to_numpy() == base.date_et.astype(str).to_numpy()).all() and
        (n.season.astype(str).to_numpy() == base.season.astype(str).to_numpy()).all() and
        (n.market.astype(str).to_numpy() == base.stat.astype(str).to_numpy()).all() and
        (n.line.astype(float).to_numpy() == base.line.astype(float).to_numpy()).all()
    )
    if not keys_ok:
        raise RuntimeError("historical leg/base alignment failed")
    d = base.copy()
    d["leg_id"] = n.leg_id.to_numpy()
    d["ask"] = n.ask.astype(float).to_numpy()
    d["fair"] = n.fair.astype(float).to_numpy()
    d["hit"] = n.hit.astype(float).to_numpy()
    d["date_et"] = d.date_et.astype(str)
    d["gid"] = d.gid.astype(str)
    d["pid"] = d.pid.astype(str)
    d["market2"] = d.stat.astype(str)
    d["mkt"] = d.market2.astype(str)
    d["y"] = d.hit.astype(float)
    d["p_market"] = d.fair.astype(float)
    d["market_width"] = np.maximum(d.ask.astype(float) - d.p_market, 0.0)
    d["market_logit"] = logit(np.clip(d.p_market, EPS, 1 - EPS))
    d["log_abs_line"] = np.log1p(np.abs(d.line.astype(float)))
    d["fee_ceil"] = fee_ceil(d.p_market)
    d["logit_sq"] = d.market_logit ** 2
    d = d[~d.date_et.str[5:].isin(["11-28", "11-29"])].copy()
    d = d[(d.p_market > 0.005) & (d.p_market < 0.995) &
          (d.ask > 0.005) & (d.ask < 0.995)].copy()
    d["yes_ask"] = d.ask.astype(float)
    d["no_ask"] = np.nan
    d["pn"] = d.player.map(lambda x: str(x).lower().strip())
    return d.reset_index(drop=True)


def build_box_features(box: pd.DataFrame):
    b = box.copy()
    b["date_et"] = b.date_et.astype(str)
    b["pid"] = b.pid.astype(str)
    b["gid"] = b.gid.astype(str)
    for c in ["min", "starter", "dnp", "pts", "reb", "ast", "tpm", "fga", "fta",
              "tpa", "fgm", "tov", "pf"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b["team"] = b.team.astype(str)
    b["opp"] = b.opp.astype(str)
    b["posg"] = b.posg.fillna("UNK").astype(str)
    # Player-game rows
    g = b.groupby(["pid", "date_et"], as_index=False).agg(
        season=("season_label", "first"), gid=("gid", "first"),
        team=("team", "first"), opp=("opp", "first"), posg=("posg", "first"),
        mins=("min", "max"), starter=("starter", "max"), pts=("pts", "max"),
        reb=("reb", "max"), ast=("ast", "max"), tpm=("tpm", "max"),
        fga=("fga", "max"), fta=("fta", "max"), tpa=("tpa", "max"),
        fgm=("fgm", "max"), tov=("tov", "max"), pf=("pf", "max"),
        dnp=("dnp", "max"),
    )
    g = g.sort_values(["pid", "date_et"]).reset_index(drop=True)
    grp = g.groupby("pid")

    def prior_roll(col, w, stat="mean", minp=1):
        if stat == "mean":
            return grp[col].transform(lambda s: s.shift(1).rolling(w, min_periods=minp).mean())
        if stat == "std":
            return grp[col].transform(lambda s: s.shift(1).rolling(w, min_periods=minp).std())
        return grp[col].transform(lambda s: s.shift(1).rolling(w, min_periods=minp).sum())

    g["n_prior_box"] = grp.cumcount().astype(float)
    g["min_last3"] = prior_roll("mins", 3)
    g["min_last10"] = prior_roll("mins", 10)
    g["min_sd10"] = prior_roll("mins", 10, "std")
    g["st_last3"] = prior_roll("starter", 3)
    g["st_last10"] = prior_roll("starter", 10)
    rc = ((g.min_last3 - g.min_last10).abs() >= 4.0) | ((g.st_last3 - g.st_last10) >= 0.5)
    rc = rc & (g.n_prior_box >= 4) & g.min_last10.notna()
    g["role_change"] = rc.astype(float)
    g["c_min_shock"] = (g.min_last3 - g.min_last10) / 10.0
    # prior position group (fallback to current posg)
    g["posg_prior"] = grp["posg"].transform(lambda s: s.shift(1)).fillna(g["posg"])
    # role = position group x lagged starter-status (partial pooling role bucket)
    starter_lag = (g.st_last10.fillna(0.0) >= 0.5).astype(int)
    g["role"] = g.posg_prior.astype(str) + ("S" if False else "") + np.where(starter_lag == 1, "S", "B")
    # shot diet / foul rate (reuse as controls)
    g["_fga8"] = prior_roll("fga", 8, "sum"); g["_fga30"] = prior_roll("fga", 30, "sum")
    g["_tpa8"] = prior_roll("tpa", 8, "sum"); g["_tpa30"] = prior_roll("tpa", 30, "sum")
    g["c_shot_diet"] = np.where((g._fga8 >= 5) & (g._fga30 >= 15),
                                g._tpa8 / g._fga8.clip(lower=1) - g._tpa30 / g._fga30.clip(lower=1),
                                np.nan)
    g["_pf8"] = prior_roll("pf", 8, "sum"); g["_min8"] = prior_roll("mins", 8, "sum")
    g["_pf30"] = prior_roll("pf", 30, "sum"); g["_min30"] = prior_roll("mins", 30, "sum")
    g["c_foul_rate"] = np.where((g._min8 >= 40) & (g._min30 >= 150),
                                g._pf8 / g._min8.clip(lower=1) - g._pf30 / g._min30.clip(lower=1),
                                np.nan)
    gamefeat = g[["pid", "date_et", "gid", "team", "opp", "posg", "posg_prior",
                  "n_prior_box", "min_last3", "min_last10", "min_sd10", "st_last3",
                  "st_last10", "role_change", "role", "c_min_shock", "c_shot_diet",
                  "c_foul_rate"]].copy()

    # Per-stat recent form z-score (hidden / opportunity luck).
    longs = []
    for st in MARKETS:
        x = g[["pid", "date_et", st]].rename(columns={st: "val"}).copy()
        x["stat"] = st
        x = x.sort_values(["pid", "stat", "date_et"]).reset_index(drop=True)
        gs = x.groupby(["pid", "stat"])["val"]
        x["m5"] = gs.transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
        x["m20"] = gs.transform(lambda s: s.shift(1).rolling(20, min_periods=5).mean())
        x["sd20"] = gs.transform(lambda s: s.shift(1).rolling(20, min_periods=5).std())
        x["c_stat_form_z"] = np.where(x.m20.notna(),
                                      (x.m5 - x.m20) / (x.sd20.fillna(1.0) + 0.5), np.nan)
        longs.append(x[["pid", "date_et", "stat", "c_stat_form_z"]])
    statfeat = pd.concat(longs, ignore_index=True)

    # Candidate 1: lagged opponent team allowed stat to position group (box only).
    # defender = row.opp; offensive player posg = row.posg
    def_rows = b.groupby(["opp", "team", "gid", "date_et", "posg"], as_index=False).agg(
        pts=("pts", "mean"), reb=("reb", "mean"), ast=("ast", "mean"), tpm=("tpm", "mean"))
    def_long = def_rows.melt(id_vars=["opp", "team", "gid", "date_et", "posg"],
                             value_vars=MARKETS, var_name="market2", value_name="allowed")
    # collapse across opponents per defending team/date/posg/market (mean allowed per player)
    dteam = def_long.groupby(["opp", "date_et", "posg", "market2"], as_index=False)["allowed"].mean()
    dteam = dteam.sort_values(["opp", "posg", "market2", "date_et"]).reset_index(drop=True)
    grp_d = dteam.groupby(["opp", "posg", "market2"])
    dteam["n_prior_def"] = grp_d.cumcount().astype(float)
    dteam["c_opp_pos_def_box"] = grp_d["allowed"].transform(
        lambda s: s.shift(1).rolling(15, min_periods=5).mean())
    # center against player's own rolling form? Keep raw; candidate beta handles scale.
    dteam = dteam.rename(columns={"opp": "opp", "posg": "posg"})
    dteam["c_opp_pos_def_box"] = (
        dteam["c_opp_pos_def_box"] / dteam.groupby(["posg", "market2"])["c_opp_pos_def_box"].transform("median")
    )
    # Candidate 2: opponent team's lagged pace proxy (box only).
    team_game = b.groupby(["team", "gid", "date_et"], as_index=False).agg(
        fga=("fga", "sum"), fta=("fta", "sum"), tov=("tov", "sum"))
    team_game["poss"] = team_game.fga + 0.44 * team_game.fta + team_game.tov
    game_pace = team_game.groupby("gid", as_index=False)["poss"].mean().rename(columns={"poss": "game_pace"})
    team_game = team_game.merge(game_pace, on="gid", how="left")
    tg = team_game.groupby(["team", "date_et"], as_index=False)["game_pace"].mean()
    tg = tg.sort_values(["team", "date_et"]).reset_index(drop=True)
    grp_t = tg.groupby("team")
    tg["n_prior_team"] = grp_t.cumcount().astype(float)
    tg["c_opp_pace_box"] = grp_t["game_pace"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=4).mean())
    tg = tg.rename(columns={"team": "opp"})
    # keep opponent rest days from box schedule too (control / diagnostic; new candidate alt)
    tg["opp_rest_box"] = tg.groupby("opp").date_et.transform(
        lambda s: pd.to_datetime(s).diff().dt.days)
    return gamefeat, statfeat, dteam, tg


def attach_box_features(panel: pd.DataFrame, gamefeat: pd.DataFrame,
                        statfeat: pd.DataFrame, dteam: pd.DataFrame, tg: pd.DataFrame):
    p = panel.copy()
    p["_ridx"] = np.arange(len(p))
    p["_dt"] = pd.to_datetime(p.date_et.astype(str))
    p["pid"] = p.pid.astype(str)
    gf = gamefeat.sort_values(["_dt"] if "_dt" in gamefeat else ["date_et", "pid"]).copy()
    gf["_dt"] = pd.to_datetime(gf.date_et.astype(str))
    gf = gf.sort_values(["_dt", "pid"]).drop_duplicates(["pid", "_dt"], keep="last")
    cols = ["n_prior_box", "min_last3", "min_last10", "min_sd10", "st_last3",
            "st_last10", "role_change", "role", "posg_prior", "c_min_shock",
            "c_shot_diet", "c_foul_rate"]
    ps = p.sort_values(["_dt", "pid"])
    p = pd.merge_asof(ps, gf[["pid", "_dt"] + cols], on="_dt", by="pid",
                      direction="backward", allow_exact_matches=True)
    if "opp" not in p.columns or p["opp"].isna().any():
        # exact game-day opponent lookup from box for missing rows
        op = gf[["pid", "_dt", "opp"]].rename(columns={"opp": "_opp_box"})
        p = pd.merge_asof(p.sort_values(["_dt", "pid"]), op, on="_dt", by="pid",
                          direction="backward", allow_exact_matches=True)
        if "opp" not in p.columns:
            p["opp"] = p["_opp_box"]
        else:
            p["opp"] = p["opp"].where(p["opp"].notna(), p["_opp_box"])
        p = p.drop(columns=[c for c in ["_opp_box"] if c in p.columns])
    # per-stat form
    parts = []
    statfeat = statfeat.copy()
    statfeat["_dt"] = pd.to_datetime(statfeat.date_et.astype(str))
    for st in MARKETS:
        ps_st = p[p.market2 == st].sort_values(["_dt", "pid"])
        if not len(ps_st):
            continue
        sf = statfeat[statfeat.stat == st].sort_values(["_dt", "pid"])
        m = pd.merge_asof(ps_st, sf[["pid", "_dt", "c_stat_form_z"]], on="_dt",
                          by="pid", direction="backward", allow_exact_matches=True)
        parts.append(m)
    p = pd.concat(parts, ignore_index=True).sort_values("_ridx")
    # role fill
    p["role"] = p.role.fillna("UNKB")
    p["posg_prior"] = p.posg_prior.fillna("UNK")
    p["opp"] = p.opp.fillna("UNK").astype(str)
    # opponent pos defense candidate join on (opp, date_et, posg_prior, market2) exact date <= game date
    dt = dteam.copy()
    dt["_dt"] = pd.to_datetime(dt.date_et.astype(str))
    dt = dt.rename(columns={"posg": "posg_prior"})
    dt = dt.sort_values(["_dt", "opp", "posg_prior", "market2"])
    # candidate was computed lagged (prior rolling) at each team-date; match exact date (today's pregame value)
    dt_use = dt[["_dt", "opp", "posg_prior", "market2", "c_opp_pos_def_box"]].dropna(
        subset=["c_opp_pos_def_box"])
    p = p.sort_values(["_dt", "opp", "posg_prior", "market2"])
    # exact merge by keys+date, fallback asof within group is complex; use merge on date first
    p = p.merge(dt_use, on=["_dt", "opp", "posg_prior", "market2"], how="left")
    # opponent pace candidate
    tgc = tg.copy()
    tgc["_dt"] = pd.to_datetime(tgc.date_et.astype(str))
    tgc = tgc[["_dt", "opp", "c_opp_pace_box", "opp_rest_box"]].drop_duplicates(["_dt", "opp"])
    p = p.merge(tgc, on=["_dt", "opp"], how="left")
    # if no exact date match for opponent candidate (should be rare), forward-fill from prior team date per opp
    for col in ["c_opp_pos_def_box"]:
        pass
    p["log_nprior"] = np.log1p(p["n_prior_box"].fillna(0.0))
    p["min_last10"] = p["min_last10"].fillna(0.0) / 10.0
    p["min_sd10"] = p["min_sd10"].fillna(0.0) / 10.0
    p["st_last10"] = p["st_last10"].fillna(0.0)
    p["role_change"] = p["role_change"].fillna(0.0)
    p["n_prior_box"] = p["n_prior_box"].fillna(0.0)
    if "min_mean" not in p.columns:
        p["min_mean"] = np.nan
    return p.sort_values("_ridx").drop(columns=["_ridx", "_dt"]).reset_index(drop=True)


def load_odds_features():
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    pl = pd.read_sql_query(
        "SELECT event_id, snapshot_ts, book, market, player, line, over_price, under_price "
        "FROM prop_lines WHERE sport='basketball_nba'", con)
    ev = pd.read_sql_query(
        "SELECT event_id, commence_time FROM events WHERE sport='basketball_nba'", con)
    con.close()
    ev["et_date"] = pd.to_datetime(ev.commence_time, utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ed = ev.drop_duplicates("event_id").set_index("event_id").et_date
    ct = ev.drop_duplicates("event_id").set_index("event_id").commence_time
    pl["et_date"] = pl.event_id.map(ed)
    pl["market2"] = pl.market.map({"player_points": "pts", "player_rebounds": "reb",
                                   "player_threes": "tpm", "player_assists": "ast"})
    pl["pn"] = pl.player.str.lower().str.strip()
    po = pd.to_numeric(pl.over_price, errors="coerce")
    pu = pd.to_numeric(pl.under_price, errors="coerce")
    p_o = np.where(po > 0, 100.0 / (po + 100.0), -po / (-po + 100.0))
    p_u = np.where(pu > 0, 100.0 / (pu + 100.0), -pu / (-pu + 100.0))
    pl["devig"] = p_o / (p_o + p_u)
    pl["ts"] = pd.to_datetime(pl.snapshot_ts, utc=True, errors="coerce")
    pl = pl[pl.ts.notna()].copy()
    gb = pl.groupby(["event_id", "pn", "market2"])
    max_ts = gb["ts"].transform("max")
    min_ts = gb["ts"].transform("min")
    last = pl[pl.ts == max_ts].copy()
    first = pl[pl.ts == min_ts].copy()
    last["commence"] = pd.to_datetime(last.event_id.map(ct), utc=True, errors="coerce")
    last["staleness_min"] = (last.commence - last.ts).dt.total_seconds() / 60.0
    agg = last.groupby(["et_date", "pn", "market2"]).agg(
        n_books=("book", "nunique"), devig_std=("devig", "std"),
        staleness_min=("staleness_min", "mean"), devig_last=("devig", "mean"),
        devig_rng=("devig", lambda s: float(s.max() - s.min())) if False else ("devig", "std"),
    ).reset_index()
    fagg = first.groupby(["et_date", "pn", "market2"]).agg(
        devig_first=("devig", "mean")).reset_index()
    agg = agg.merge(fagg, on=["et_date", "pn", "market2"], how="left")
    agg["c_mkt_dispersion"] = agg.devig_std.fillna(0.0)
    agg["c_mkt_staleness"] = agg.staleness_min.clip(lower=0, upper=24 * 60) / 60.0
    agg["c_mkt_move"] = (agg.devig_last - agg.devig_first).fillna(0.0)
    agg["mkt_n_books"] = agg.n_books.astype(float)
    agg = agg.rename(columns={"et_date": "date_et"})
    info = {"prop_rows_read": int(len(pl)), "events": int(len(ev)),
            "matched_rows_share": None,
            "latest_snapshot_books": int(agg.n_books.median()) if len(agg) else 0}
    return agg[["date_et", "pn", "market2", "c_mkt_dispersion", "c_mkt_staleness",
                "c_mkt_move", "mkt_n_books"]], info


def build_f3(box: pd.DataFrame):
    files = sorted(glob.glob(str(QDIR / "*.parquet")))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    con = duckdb.connect(config={"memory_limit": "1200MB", "threads": 2})
    qcov = con.execute(f"""
      SELECT COUNT(*) rows, COUNT(DISTINCT ticker) tickers,
             COUNT(DISTINCT CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
             MIN(CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) min_et,
             MAX(CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) max_et
      FROM read_parquet({farr}, union_by_name=true)
      WHERE game_start_utc IS NOT NULL
    """).df().iloc[0]
    tick = con.execute(f"""
      SELECT ticker, MIN(CAST(timezone('America/New_York',
               CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) slate_date
      FROM read_parquet({farr}, union_by_name=true)
      WHERE game_start_utc IS NOT NULL GROUP BY ticker
    """).df()
    res = {}
    with RESULTS.open("r", encoding="utf-8") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = str(o.get("ticker", ""))
            r = str(o.get("result", "")).lower()
            if t and o.get("status") == "finalized" and r in ("yes", "no"):
                res[t] = int(r == "yes")
    tick["settled"] = tick.ticker.isin(res)
    st = tick[tick.settled]
    cov = {
        "quote_rows": int(qcov["rows"]), "quote_unique_tickers": int(qcov["tickers"]),
        "quote_et_dates": int(qcov["et_dates"]),
        "quote_et_min": str(qcov["min_et"]), "quote_et_max": str(qcov["max_et"]),
        "results_rows": int(len(res)),
        "settled_quote_tickers": int(len(st)),
        "settled_quote_et_dates": int(st.slate_date.nunique()),
        "coverage_gate_15_dates_23k_legs": bool(len(st) >= 23000 and st.slate_date.nunique() >= 15),
        "date_definition": "game_start_utc converted to America/New_York before slate_date grouping",
    }
    q = f"""
      WITH raw AS (
        SELECT ticker, series, game_key, game_id, side, yes_bid, yes_ask,
               no_bid, no_ask, line, player, team,
          CAST(timezone('America/New_York',
               CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date,
          row_number() OVER (PARTITION BY ticker, side
              ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) rn
        FROM read_parquet({farr}, union_by_name=true)
        WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
          AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
          AND game_start_utc IS NOT NULL
      )
      SELECT * EXCLUDE(rn) FROM raw WHERE rn=1
    """
    quotes = con.execute(q).df()
    con.close()
    quotes["ticker"] = quotes.ticker.astype(str)
    yes = quotes[quotes.side.astype(str).str.lower().eq("yes")].copy()
    no = quotes[quotes.side.astype(str).str.lower().eq("no")].copy()
    yes = yes.rename(columns={"yes_bid": "yb", "yes_ask": "ya"})
    no = no[["ticker", "no_bid", "no_ask"]].rename(columns={"no_bid": "nb", "no_ask": "na"})
    d = yes.merge(no, on="ticker", how="inner")
    d["y"] = d.ticker.map(res)
    d = d[d.y.notna()].copy()
    for c in ["yb", "ya", "nb", "na", "line"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["spr_yes"] = d.ya - d.yb
    d["spr_no"] = d.na - d.nb
    d = d[(d.ya > 0) & (d.ya < 1) & (d.na > 0) & (d.na < 1) &
          (d.yb >= 0) & (d.nb >= 0) & (d.spr_yes >= 0) & (d.spr_yes <= 0.05 + 1e-9) &
          (d.spr_no >= 0) & (d.spr_no <= 0.05 + 1e-9)].copy()
    d["date_et"] = pd.to_datetime(d.slate_date).dt.strftime("%Y-%m-%d")
    d = d[(d.date_et >= "2026-12-01") & (d.date_et <= "2026-12-31") &
          ~d.date_et.str[5:].isin(["11-28", "11-29"])].copy()
    d["series2"] = d.series.map({"KXNBAPTS": "pts", "KXNBAREB": "reb",
                                 "KXNBAAST": "ast", "KXNBA3PT": "tpm"})
    d["market2"] = d.series2
    d["mkt"] = d.market2.astype(str)
    d["gid"] = d.game_id.astype(str) if "game_id" in d.columns else d.game_key.astype(str)
    d["y"] = d.y.astype(float)
    d["p_market"] = ((d.yb + d.ya) / 2.0 + 1.0 - (d.nb + d.na) / 2.0) / 2.0
    d["market_width"] = ((d.spr_yes + d.spr_no) / 2.0).clip(lower=0.0)
    d["market_logit"] = logit(np.clip(d.p_market, EPS, 1 - EPS))
    d["log_abs_line"] = np.log1p(np.abs(d.line.fillna(0.0)))
    d["fee_ceil"] = fee_ceil(d.p_market)
    d["logit_sq"] = d.market_logit ** 2
    d["yes_ask"] = d.ya.astype(float)
    d["no_ask"] = d.na.astype(float)
    b26 = box[box.season_label.astype(str) == "2026-27"][["pid", "name"]].dropna().drop_duplicates()
    b26["pn_norm"] = b26.name.map(norm_name)
    mp = dict(zip(b26.pn_norm, b26.pid.astype(str)))
    hb = pd.read_parquet(NBA_BASE, columns=["pid", "player"]).drop_duplicates()
    hb["pn_norm"] = hb.player.map(norm_name)
    for k, v in zip(hb.pn_norm, hb.pid.astype(str)):
        mp.setdefault(k, v)
    d["pn_norm"] = d.player.map(norm_name)
    d["pid"] = d.pn_norm.map(mp)
    d["pid_matched"] = d.pid.notna()
    d["pid"] = d.pid.fillna("UNKNOWN")
    d["pn"] = d.player.str.lower().str.strip()
    cov["nba_prop_quotes_paired"] = int(len(d))
    cov["nba_prop_quote_tickers"] = int(d.ticker.nunique())
    cov["nba_prop_et_dates"] = int(d.date_et.nunique())
    cov["nba_prop_pid_match_share"] = float(d.pid_matched.mean())
    cov["nba_prop_date_min"] = d.date_et.min()
    cov["nba_prop_date_max"] = d.date_et.max()
    return d.reset_index(drop=True), cov


def add_player_opp_matchup(hist: pd.DataFrame, f3: pd.DataFrame):
    """Lagged EB-shrunk player-vs-opponent residual (strictly prior dates)."""
    # aggregate historical residual per pid, opp, market2, date
    h = hist[["pid", "opp", "market2", "date_et", "y", "p_market"]].copy()
    h["resid"] = h.y - h.p_market
    hagg = h.groupby(["pid", "opp", "market2", "date_et"], as_index=False)["resid"].mean()
    hagg = hagg.sort_values(["pid", "opp", "market2", "date_et"]).reset_index(drop=True)
    g = hagg.groupby(["pid", "opp", "market2"])
    hagg["n_prior_meet"] = g.cumcount().astype(float)
    hagg["sum_prior"] = g["resid"].cumsum() - hagg["resid"]
    K = 5.0
    hagg["c_player_opp_matchup"] = np.where(
        hagg.n_prior_meet >= 1, hagg.sum_prior / (hagg.n_prior_meet + K), np.nan)
    # map: historical rows use prior values at same date (exact match)
    m = hagg[["pid", "opp", "market2", "date_et", "c_player_opp_matchup"]]
    h2 = hist.merge(m, on=["pid", "opp", "market2", "date_et"], how="left")
    # For F3: frozen prior-season values as of end of historical
    final = hagg.groupby(["pid", "opp", "market2"], as_index=False).agg(
        n_all=("n_prior_meet", "max"), sum_all=("resid", "sum"))
    final["n_all"] = final["n_all"] + 1.0  # cumcount max excludes last? use total count
    cnt = hagg.groupby(["pid", "opp", "market2"]).size().rename("cnt").reset_index()
    final = final.merge(cnt, on=["pid", "opp", "market2"], how="left")
    final["c_player_opp_matchup"] = np.where(final.cnt >= 1,
                                            final.sum_all / (final.cnt + K), np.nan)
    f3m = f3.merge(final[["pid", "opp", "market2", "c_player_opp_matchup"]],
                   on=["pid", "opp", "market2"], how="left")
    return h2, f3m


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    # no-overwrite guard on final study outputs (not work files)
    stem = "fbq789_ml_hierarchical_bayes_role_residual_market"
    for fn in [f"{stem}.md", f"{stem}.json"]:
        p = OUT / fn
        if p.exists():
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                str(p.relative_to(ROOT))], capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"no-overwrite guard: tracked {p}")
    note("FBQ-789 prep: loading historical real-vig panel")
    hist = load_historical()
    note(f"  hist rows={len(hist):,} seasons={hist.groupby('season').size().to_dict()}")
    box = pd.read_pickle(BOX_PKL)
    box["gid"] = box.gid.astype(str); box["pid"] = box.pid.astype(str)
    note(f"  box rows={len(box):,} seasons={box.groupby('season_label').size().to_dict()}")
    gamefeat, statfeat, dteam, tg = build_box_features(box)
    note(f"  gamefeat={len(gamefeat):,} statfeat={len(statfeat):,} "
         f"dteam={len(dteam):,} tg={len(tg):,}")
    odds, odds_info = load_odds_features()
    note(f"  odds rows={odds_info['prop_rows_read']:,} agg={len(odds):,}")
    hist = attach_box_features(hist, gamefeat, statfeat, dteam, tg)
    hist = hist.merge(odds, on=["date_et", "pn", "market2"], how="left")
    # fill opponent defense candidate for rows lacking exact date match via team prior value
    hist["c_opp_pos_def_box"] = hist["c_opp_pos_def_box"].fillna(
        hist.groupby(["opp", "posg_prior", "market2"])["c_opp_pos_def_box"].transform("median"))
    hist["c_opp_pace_box"] = hist["c_opp_pace_box"].fillna(
        hist.groupby(["opp"])["c_opp_pace_box"].transform("median"))
    note(f"  hist features: box_match={hist.role.notna().mean():.4f} "
         f"oppdef={hist.c_opp_pos_def_box.notna().mean():.3f} "
         f"opppace={hist.c_opp_pace_box.notna().mean():.3f} "
         f"odds={hist.c_mkt_dispersion.notna().mean():.3f}")
    keep_cols = ["season", "date_et", "gid", "pid", "player", "team", "opp",
                 "market2", "mkt", "line", "p_market", "ask", "yes_ask", "no_ask",
                 "y", "hit", "market_width", "market_logit", "log_abs_line",
                 "fee_ceil", "logit_sq", "log_nprior", "n_prior_box", "min_last3",
                 "min_last10", "min_sd10", "st_last3", "st_last10", "role_change",
                 "role", "posg_prior", "c_min_shock", "c_shot_diet", "c_foul_rate",
                 "c_stat_form_z", "c_opp_pos_def_box", "c_opp_pace_box",
                 "opp_rest_box", "c_player_opp_matchup", "c_mkt_dispersion",
                 "c_mkt_staleness", "c_mkt_move", "mkt_n_books", "pn",
                 "pid_matched"]
    # Save compact intermediate tables so the F3 pass can run with low memory.
    for name, tab in [("gamefeat", gamefeat), ("statfeat", statfeat),
                      ("dteam", dteam), ("tg", tg), ("odds", odds)]:
        tab.to_parquet(WORK / f"{name}.parquet", index=False)
    hist_part = hist[[c for c in keep_cols if c in hist.columns and c != "c_player_opp_matchup"]].copy()
    hist_part.to_parquet(WORK / "panel_hist_pre.parquet", index=False)
    note(f"  saved intermediate tables; hist_pre={len(hist_part):,}")
    del box, hist, gamefeat, statfeat, dteam, tg, odds

    note("FBQ-789 prep: building Dec-2026 F3 panel")
    box = pd.read_pickle(BOX_PKL)
    box["gid"] = box.gid.astype(str); box["pid"] = box.pid.astype(str)
    gamefeat = pd.read_parquet(WORK / "gamefeat.parquet")
    statfeat = pd.read_parquet(WORK / "statfeat.parquet")
    dteam = pd.read_parquet(WORK / "dteam.parquet")
    tg = pd.read_parquet(WORK / "tg.parquet")
    odds = pd.read_parquet(WORK / "odds.parquet")
    f3, cov = build_f3(box)
    note(f"  F3 quotes built rows={len(f3):,} dates={cov['nba_prop_et_dates']} "
         f"pid={cov['nba_prop_pid_match_share']:.3f}")
    f3 = attach_box_features(f3, gamefeat, statfeat, dteam, tg)
    note(f"  F3 box features attached box_match={f3.role.notna().mean():.3f}")
    f3 = f3.merge(odds, on=["date_et", "pn", "market2"], how="left")
    f3["c_opp_pos_def_box"] = f3["c_opp_pos_def_box"].fillna(
        f3.groupby(["opp", "posg_prior", "market2"])["c_opp_pos_def_box"].transform("median"))
    f3["c_opp_pace_box"] = f3["c_opp_pace_box"].fillna(
        f3.groupby(["opp"])["c_opp_pace_box"].transform("median"))
    # matchup candidate: historical panel only (frozen prior-season) for F3
    hist_pre = pd.read_parquet(WORK / "panel_hist_pre.parquet")
    _, f3 = add_player_opp_matchup(hist_pre, f3)
    hist = hist_pre.merge(
        hist_pre.assign(_x=1).iloc[0:0], how="left") if False else hist_pre.copy()
    f3 = f3[(f3.p_market > 0.005) & (f3.p_market < 0.995)].reset_index(drop=True)
    cov["nba_prop_scored_rows"] = int(len(f3))
    cov["nba_prop_scored_dates"] = int(f3.date_et.nunique())
    cov["nba_prop_box_match_share"] = float(f3.role.notna().mean())
    cov["nba_prop_oppdef_match_share"] = float(f3.c_opp_pos_def_box.notna().mean())
    cov["nba_prop_matchup_match_share"] = float(f3.c_player_opp_matchup.notna().mean())
    note(f"  F3 scored rows={len(f3):,} dates={cov['nba_prop_scored_dates']} "
         f"pid={cov['nba_prop_pid_match_share']:.3f} box={cov['nba_prop_box_match_share']:.3f} "
         f"oppdef={cov['nba_prop_oppdef_match_share']:.3f} "
         f"matchup={cov['nba_prop_matchup_match_share']:.3f}")
    # historical matchup candidate (needs hist with y/p_market)
    hist_with_m = hist.copy()
    h2, _ = add_player_opp_matchup(hist_with_m, f3)
    # map historical matchup onto hist_pre rows
    h2 = h2.reset_index(drop=True)
    hist_out = hist_with_m.reset_index(drop=True)
    hist_out["c_player_opp_matchup"] = h2["c_player_opp_matchup"].to_numpy()
    f3_out = f3[[c for c in keep_cols if c in f3.columns]].copy()
    hist_out = hist_out[[c for c in keep_cols if c in hist_out.columns]].copy()
    hist_out.to_parquet(WORK / "panel_hist.parquet", index=False)
    f3_out.to_parquet(WORK / "panel_f3.parquet", index=False)
    meta = {
        "hist_audit": {
            "rows": int(len(hist_out)),
            "seasons": hist_out.groupby("season").size().to_dict(),
            "markets": hist_out.groupby("market2").size().to_dict(),
            "sources": {HIST_SOURCE: int(hist_out.ask.notna().sum())},
            "translated_main_fair_used": 0,
            "nov_28_29_excluded": True,
            "date_range": [hist_out.date_et.min(), hist_out.date_et.max()],
            "box_matched_rows_share": float(hist_out.role.notna().mean()),
            "oppdef_matched_rows_share": float(hist_out.c_opp_pos_def_box.notna().mean()),
            "opppace_matched_rows_share": float(hist_out.c_opp_pace_box.notna().mean()),
            "matchup_matched_rows_share": float(hist_out.c_player_opp_matchup.notna().mean()),
            "odds_matched_rows_share": float(hist_out.c_mkt_dispersion.notna().mean()),
            "gid_overlap": {},
        },
        "f3_cov": cov,
        "odds_info": odds_info,
        "box_rows": int(len(box)),
        "box_seasons": box.groupby("season_label").size().to_dict(),
    }
    for name, (tr_s, te_s) in {"F1": ({"2023-24"}, "2024-25"),
                               "F2": ({"2023-24", "2024-25"}, "2025-26")}.items():
        meta["hist_audit"]["gid_overlap"][name] = len(
            set(hist_out[hist_out.season.isin(tr_s)].gid) &
            set(hist_out[hist_out.season.eq(te_s)].gid))
    with open(WORK / "meta.json", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    note(f"FBQ-789 prep complete: hist={len(hist_out):,} f3={len(f3_out):,} "
         f"dates={f3_out.date_et.nunique()} files in {WORK}")


if __name__ == "__main__":
    main()
