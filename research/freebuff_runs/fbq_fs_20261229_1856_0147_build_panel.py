#!/usr/bin/env python3
"""FBQ-FS-20261229-1856-0147 build panel: NCAAB large-spread favorite alt-spread cushions.

Research only. Read-only derived parquet inputs; no SQLite, no live APIs, no bets,
no live code edits, no git push. All outputs stay inside research/freebuff_runs/.

New vs FBQ-FS-20261229-1735-0123 (same lane prompt, earlier run):
  - Multi-entry-time panel: exact T-60 replication from the existing read-only
    entry_panel.parquet (fbq_fs_20261228_1733_0019_work) PLUS new T-120, T-30 and
    T-18 (10-24 min) game-level snapshots extracted from the read-only quote_time_log.
  - Real Kalshi yes/no asks only (never translated_main_fair or synthetic asks).
  - Canonical CBB grading by ET slate date (America/New_York from game_start_utc),
    pre-2026-12-01 closing residual fit (normal + Student-t), explicit_close attach.
  - T-30 width<=10c sensitivity snapshot for one variant.
"""
from __future__ import annotations

import glob
import json
import re
import time
from difflib import SequenceMatcher
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting")
RUN = BASE / "research/freebuff_runs"
STUDY = "FBQ-FS-20261229-1856-0147"
WORK = RUN / "fbq_fs_20261229_1856_0147_work"
WORK.mkdir(parents=True, exist_ok=True)

ENTRY = RUN / "fbq_fs_20261228_1733_0019_work/entry_panel.parquet"
CBB_GAMES = BASE / "data/cbb/games.parquet"
CBB_CLOSE = BASE / "data/cbb/closing_lines.parquet"
RESULTS = BASE / "research/forward_tracker/results.jsonl"
QTL_GLOB = str(BASE / "research/model_continuous/quote_time_log/log/snap_*.parquet")
TITLES_CSV = WORK / "kalshi_team_titles.csv"
OUT_PANEL = WORK / "panel.parquet"
OUT_META = WORK / "panel_meta.json"

CUTOFF_ET = "2026-12-26"
FIT_CUTOFF_UTC = "2026-12-01"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
MIN_DATE = "2026-12-03"
EPS = 1e-9


def log(msg):
    print(f"[0147 build {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def norm_name(s):
    s = str(s)
    for ch in ["\u2018", "\u2019", "\u02bb", "\u02bc"]:
        s = s.replace(ch, "'")
    s = s.lower().replace("&", " ").replace("-", " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\band\b", "", s)
    s = re.sub(r"\bst\b", "state", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


ALIAS = {
    "appalachian state": "app state",
    "university at albany": "ualbany",
    "seattle": "seattle u",
    "southeastern louisiana": "se louisiana",
    "iu indy": "iu indianapolis",
    "grambling state": "grambling",
    "nicholls state": "nicholls",
    "southern university": "southern",
    "central connecticut state": "central connecticut",
    "tennessee martin": "ut martin",
    "american": "american university",
    "miami fl": "miami",
    "new orleans": "lsu new orleans",
    "usc upstate": "south carolina upstate",
    "penn": "pennsylvania",
    "louisiana monroe": "ul monroe",
}


def kalshi_norm(x):
    n = norm_name(x)
    return ALIAS.get(n, n)


def ensure_titles():
    if TITLES_CSV.exists():
        return pd.read_csv(TITLES_CSV)
    files = sorted(glob.glob(QTL_GLOB))
    farr = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in files) + "]"
    con = duckdb.connect()
    con.execute("SET memory_limit='320MB'; SET threads=1;")
    q = f"""
    SELECT DISTINCT game_key, ticker, yes_sub_title, kalshi_title,
      strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS sd
    FROM read_parquet({farr}, union_by_name=true)
    WHERE sport='NCAAB' AND series='KXNCAAMBSPREAD' AND pregame AND ticker IS NOT NULL
      AND game_start_utc IS NOT NULL
      AND strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')
          BETWEEN '{MIN_DATE}' AND '{CUTOFF_ET}'
    """
    df = con.execute(q).df()
    con.close()
    df.to_csv(TITLES_CSV, index=False)
    return df


def extract_bands():
    """Extract game-level snapshots for T-120, T-30, T-18 bands from quote_time_log."""
    files = sorted(glob.glob(QTL_GLOB))
    farr = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in files) + "]"
    con = duckdb.connect()
    con.execute("SET memory_limit='320MB'; SET threads=1;")
    base_where = f"""
      sport='NCAAB' AND series='KXNCAAMBSPREAD' AND pregame AND side='yes'
      AND ask_valid AND bid>0 AND ask>0 AND ask<1 AND (ask-bid)>=0
      AND minutes_to_tip>10 AND minutes_to_tip<=180 AND game_start_utc IS NOT NULL
      AND strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')
          BETWEEN '{MIN_DATE}' AND '{CUTOFF_ET}'
    """
    q_bands = f"""
    WITH raw AS (
      SELECT ticker, series, sport, market_type, game_key, line,
             bid, ask, yes_bid, yes_ask, no_bid, no_ask, (ask-bid) AS spread,
             snapshot_id, snapshot_ts_utc, minutes_to_tip, main_line_rank,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS sd
      FROM read_parquet({farr}, union_by_name=true)
      WHERE {base_where} AND (ask-bid)<=0.10
        AND (minutes_to_tip<=30 OR (minutes_to_tip>60 AND minutes_to_tip<=120))
    ),
    banded AS (
      SELECT *,
        CASE WHEN minutes_to_tip>90 THEN 'T105'
             WHEN minutes_to_tip>60 THEN 'T75'
             ELSE 'T18' END AS entry,
        CASE WHEN minutes_to_tip>90 THEN 105.0
             WHEN minutes_to_tip>60 THEN 75.0 ELSE 18.0 END AS target
      FROM raw
    ),
    cnt AS (
      SELECT game_key, entry, snapshot_id, count(*) AS nrows,
             any_value(target) AS target, any_value(minutes_to_tip) AS mtt
      FROM banded WHERE spread<=0.05 GROUP BY 1,2,3
    ),
    mx AS (SELECT game_key, entry, max(nrows) AS nrows_max FROM cnt GROUP BY 1,2),
    elig AS (SELECT c.* FROM cnt c JOIN mx m USING(game_key,entry) WHERE c.nrows=m.nrows_max),
    ranked AS (
      SELECT *, row_number() OVER (PARTITION BY game_key, entry
        ORDER BY abs(mtt-target), mtt, snapshot_id) AS rn FROM elig
    ),
    sel AS (SELECT game_key, entry, snapshot_id FROM ranked WHERE rn=1)
    SELECT b.* FROM banded b JOIN sel s USING(game_key, entry, snapshot_id)
    WHERE b.spread<=0.05
    """
    df = con.execute(q_bands).df()

    # T-75 wide-rung snapshot selection (width<=10c) for sensitivity variant
    q_wide = f"""
    WITH raw AS (
      SELECT ticker, series, sport, market_type, game_key, line,
             bid, ask, yes_bid, yes_ask, no_bid, no_ask, (ask-bid) AS spread,
             snapshot_id, snapshot_ts_utc, minutes_to_tip, main_line_rank,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS sd
      FROM read_parquet({farr}, union_by_name=true)
      WHERE {base_where} AND (ask-bid)<=0.10
        AND minutes_to_tip>60 AND minutes_to_tip<=90
    ),
    cnt AS (
      SELECT game_key, snapshot_id, count(*) AS nrows, any_value(minutes_to_tip) AS mtt
      FROM raw GROUP BY 1,2
    ),
    mx AS (SELECT game_key, max(nrows) AS nrows_max FROM cnt GROUP BY 1),
    elig AS (SELECT c.* FROM cnt c JOIN mx m USING(game_key) WHERE c.nrows=m.nrows_max),
    ranked AS (
      SELECT *, row_number() OVER (PARTITION BY game_key
        ORDER BY abs(mtt-75.0), mtt, snapshot_id) AS rn FROM elig
    ),
    sel AS (SELECT game_key, snapshot_id FROM ranked WHERE rn=1)
    SELECT b.*, 'T75w' AS entry FROM raw b JOIN sel s USING(game_key, snapshot_id)
    """
    wide = con.execute(q_wide).df()
    con.close()
    return df, wide


def fit_closing_residual():
    cl = pd.read_parquet(CBB_CLOSE)
    g = pd.read_parquet(CBB_GAMES, columns=["game_id", "start_utc", "home_score", "away_score"])
    m = cl.merge(g, on="game_id", how="inner")
    m["start"] = pd.to_datetime(m["start_utc"], utc=True, errors="coerce")
    m = m[(m["start"] < pd.Timestamp(FIT_CUTOFF_UTC, tz="UTC"))
          & m["home_score"].notna() & m["away_score"].notna()].copy()
    m["hm"] = m["home_score"] - m["away_score"]
    r = (m["hm"] + m["home_spread"]).dropna().to_numpy(float)
    mu = float(np.mean(r))
    sd = float(np.std(r, ddof=1))
    t_df, t_loc, t_scale = stats.t.fit(r)
    max_date = m["start"].max().strftime("%Y-%m-%d")
    return {
        "n_train": int(len(r)),
        "normal_sigma": sd,
        "normal_bias": mu,
        "student_t": {"df": float(t_df), "loc": float(t_loc), "scale": float(t_scale)},
        "max_date_used": max_date,
        "fit_cutoff_utc": FIT_CUTOFF_UTC,
        "source": "data/cbb/closing_lines x data/cbb/games final scores (explicit_close)",
    }


def map_kalshi_to_cbb(titles, entry_games):
    g = pd.read_parquet(CBB_GAMES)
    g["start"] = pd.to_datetime(g["start_utc"], utc=True, errors="coerce")
    g["sd_cbb"] = g["start"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    g = g[(g["sd_cbb"] >= MIN_DATE) & (g["sd_cbb"] <= CUTOFF_ET)
          & g["home_score"].notna() & g["away_score"].notna()].copy()
    g = g[~g["sd_cbb"].isin(NOV_EXCL)].copy()
    for col in ["home_abbr", "away_abbr", "home_name", "away_name", "home_display", "away_display"]:
        g[col + "_n"] = g[col].map(norm_name)
    by_date = {d: x for d, x in g.groupby("sd_cbb")}

    tt = titles[titles["game_key"].isin(entry_games)].copy()
    tt["code"] = tt["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True)
    tt["team_name"] = tt["yes_sub_title"].astype(str).str.extract(
        r"^(.+?) wins by over [\d.]+ points$")[0]

    matched = {}
    unm = []
    for gkk, grp in tt.groupby("game_key"):
        sd = grp["sd"].iloc[0]
        names = sorted(set(grp["team_name"].dropna().map(kalshi_norm)))
        cand = by_date.get(sd)
        hits = []
        if cand is not None:
            for row in cand.itertuples():
                hset = {getattr(row, c + "_n") for c in
                        ["home_abbr", "home_name", "home_display"] if getattr(row, c + "_n", "")}
                aset = {getattr(row, c + "_n") for c in
                        ["away_abbr", "away_name", "away_display"] if getattr(row, c + "_n", "")}

                def best(n, sset):
                    if n in sset:
                        return 1.0
                    return max([SequenceMatcher(None, n, s).ratio() for s in sset] or [0])

                if len(names) == 2:
                    a, b = names
                    s1h, s1a, s2h, s2a = best(a, hset), best(a, aset), best(b, hset), best(b, aset)
                    if ((s1h >= 0.88 and s2a >= 0.88 and s2h < 0.88 and s1a < 0.88)
                            or (s1a >= 0.88 and s2h >= 0.88 and s1h < 0.88 and s2a < 0.88)):
                        hits.append(row)
                else:
                    n = names[0]
                    if best(n, hset) >= 0.88 or best(n, aset) >= 0.88:
                        hits.append(row)
        hits = list({r.game_id: r for r in hits}.values())
        if len(hits) == 1:
            matched[gkk] = hits[0]
        else:
            unm.append({"game_key": gkk, "sd": sd, "n_names": len(names), "n_hits": len(hits)})

    rows = []
    for gkk, grp in tt.groupby("game_key"):
        row = matched.get(gkk)
        if row is None:
            continue
        gset = g[g["game_id"] == row.game_id].iloc[0]
        for r in grp[["code", "team_name"]].drop_duplicates().itertuples(index=False):
            n = kalshi_norm(r.team_name)
            hset = {gset[c + "_n"] for c in ["home_abbr", "home_name", "home_display"]}
            aset = {gset[c + "_n"] for c in ["away_abbr", "away_name", "away_display"]}
            sh = 1.0 if n in hset else max([SequenceMatcher(None, n, s).ratio() for s in hset] or [0])
            sa = 1.0 if n in aset else max([SequenceMatcher(None, n, s).ratio() for s in aset] or [0])
            side = "H" if sh >= sa else "A"
            rows.append({
                "game_key": gkk, "code": r.code, "side": side, "game_id": int(row.game_id),
                "sd_cbb": gset["sd_cbb"], "home_abbr": gset["home_abbr"],
                "away_abbr": gset["away_abbr"],
                "home_score": float(gset["home_score"]), "away_score": float(gset["away_score"]),
                "home_name": gset["home_name"], "away_name": gset["away_name"],
            })
    cs = pd.DataFrame(rows).drop_duplicates(["game_key", "code"])
    return cs, unm, len(matched), len(entry_games)


def load_results():
    res = {}
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = str(o.get("ticker", ""))
            if t.startswith("KXNCAAMBSPREAD"):
                r = str(o.get("result", "")).lower()
                if r in ("yes", "no"):
                    res[t] = 1.0 if r == "yes" else 0.0
    return res


def main():
    t0 = time.time()
    log("loading T-60 replication rows from read-only entry panel")
    e = pd.read_parquet(ENTRY)
    e = e[(e["sport"] == "NCAAB") & (e["market_type"] == "spread")].copy()
    e["entry"] = "T60"
    e["sd"] = e["sd"].astype(str)
    assert str(e["sd"].max()) <= CUTOFF_ET, "holdout breach"
    assert "translated_main_fair" not in e.columns, "synthetic ask column present"
    log(f"T60 rows={len(e)} games={e['game_key'].nunique()} dates={e['sd'].nunique()}")

    log("extracting T-120/T-30/T-18 bands from quote_time_log (read-only)")
    bands, wide = extract_bands()
    for col in ["line", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask",
                "spread", "minutes_to_tip", "main_line_rank", "line_num_dummy"]:
        if col in bands.columns and col != "line_num_dummy":
            bands[col] = pd.to_numeric(bands[col], errors="coerce")
    log("band rows: " + str(bands.groupby("entry").agg(
        rows=("ticker", "size"), games=("game_key", "nunique"), dates=("sd", "nunique")).to_dict("index")))

    # Keep overlapping snapshots across bands: games whose closest-to-60 snapshot is
    # also their closest-to-30/18 snapshot are legitimately observed at both labels;
    # every variant filters to one entry band so no row is double-counted within a test.

    # align common columns
    e["line_num"] = pd.to_numeric(e["line"], errors="coerce")
    e["team"] = "".join([]) if False else e["team"]
    common_cols = ["ticker", "series", "sport", "market_type", "game_key", "sd",
                   "line", "line_num", "team", "bid", "ask", "yes_bid", "yes_ask",
                   "no_bid", "no_ask", "spread", "minutes_to_tip", "snapshot_id",
                   "snapshot_ts_utc", "main_line_rank", "entry"]
    bands["series"] = "KXNCAAMBSPREAD"
    bands["sport"] = "NCAAB"
    bands["market_type"] = "spread"
    bands["line_num"] = pd.to_numeric(bands["line"], errors="coerce")
    bands["team"] = bands["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True)
    for c in common_cols:
        if c not in e.columns:
            e[c] = np.nan
        if c not in bands.columns:
            bands[c] = np.nan
    p = pd.concat([e[common_cols].copy(), bands[common_cols].copy()], ignore_index=True)

    # ladder fields
    rank = pd.to_numeric(p["main_line_rank"], errors="coerce")
    p["bucket"] = np.where(rank.isna(), "far",
                           np.where(rank <= 1, "main",
                                    np.where(rank <= 5, "near", "far")))
    p["is_main"] = p["bucket"] == "main"

    # titles and mapping
    titles = ensure_titles()
    all_games = set(p["game_key"].unique())
    cs, unm, n_matched, n_games = map_kalshi_to_cbb(titles, all_games)
    log(f"mapped Kalshi games {n_matched}/{n_games}; code-side rows={len(cs)}; unmatched={len(unm)}")
    p = p.merge(cs[["game_key", "code", "side", "game_id", "sd_cbb", "home_abbr", "away_abbr",
                     "home_score", "away_score", "home_name", "away_name"]],
                left_on=["game_key", "team"], right_on=["game_key", "code"], how="left")

    # main line/team per game x entry band (rank-1 row; fallback min rank / mid closest 0.5)
    mains = []
    p["mid"] = (pd.to_numeric(p["bid"], errors="coerce") + pd.to_numeric(p["ask"], errors="coerce")) / 2.0
    for (gk, ent), grp in p.groupby(["game_key", "entry"]):
        m = grp[grp["is_main"]]
        if len(m):
            row = m.iloc[0]
            mains.append(dict(game_key=gk, entry=ent, main_team=row["team"],
                              main_line=row["line"], main_source="is_main"))
        else:
            row = grp.sort_values(["main_line_rank", "mid"]).iloc[0]
            mains.append(dict(game_key=gk, entry=ent, main_team=row["team"],
                              main_line=row["line"], main_source="fallback_min_rank"))
    p = p.merge(pd.DataFrame(mains), on=["game_key", "entry"], how="left")
    p["is_fav"] = p["team"].eq(p["main_team"])
    p["cushion"] = pd.to_numeric(p["main_line"], errors="coerce") - pd.to_numeric(p["line"], errors="coerce")

    # closing line attach
    cl = pd.read_parquet(CBB_CLOSE)
    cl["game_id"] = pd.to_numeric(cl["game_id"], errors="coerce").astype("Int64")
    cl = cl.sort_values("fetched_at").drop_duplicates("game_id", keep="last")
    g = pd.read_parquet(CBB_GAMES, columns=["game_id", "start_utc", "game_day"])
    g["game_id"] = pd.to_numeric(g["game_id"], errors="coerce").astype("Int64")
    cl = cl.merge(g, on="game_id", how="left", suffixes=("", "_g"))
    cl["fetched"] = pd.to_datetime(cl["fetched_at"], utc=True, errors="coerce")
    cl["start"] = pd.to_datetime(cl["start_utc"], utc=True, errors="coerce")
    cl["close_lag_min"] = (cl["fetched"] - cl["start"]).dt.total_seconds() / 60.0
    p["game_id"] = pd.to_numeric(p["game_id"], errors="coerce").astype("Int64")
    p = p.merge(cl[["game_id", "book", "home_spread", "total", "fetched_at", "close_lag_min"]],
                on="game_id", how="left")

    # outcome grading from CBB margin (ET slate already checked by map) + results fallback
    p["team_margin"] = np.where(p["side"].eq("H"),
                                p["home_score"] - p["away_score"],
                                p["away_score"] - p["home_score"])
    valid_m = p["team_margin"].notna() & pd.to_numeric(p["line"], errors="coerce").notna()
    y_cbb = pd.Series(np.nan, index=p.index)
    y_cbb.loc[valid_m] = (p.loc[valid_m, "team_margin"] >
                          pd.to_numeric(p.loc[valid_m, "line"], errors="coerce")).astype(float)
    p["y_cbb"] = y_cbb
    res = load_results()
    p["result_yes"] = p["ticker"].map(res)
    p["settled_yes"] = p["result_yes"].notna()
    p["y"] = p["y_cbb"].where(p["y_cbb"].notna(), p["result_yes"])
    p["y_source"] = np.where(p["y_cbb"].notna(), "cbb", np.where(p["result_yes"].notna(), "results", ""))

    # validate T60 y against entry_panel y
    y_t60 = e.set_index(["ticker", "snapshot_id"])["y"]
    key = list(zip(p["ticker"], p["snapshot_id"]))
    p["y_entry"] = pd.Series(key, index=p.index).map(y_t60)
    chk_t60 = p["entry"].eq("T60") & p["y_entry"].notna() & p["y"].notna()
    agree_t60 = float((p.loc[chk_t60, "y_entry"].to_numpy(float) == p.loc[chk_t60, "y"].to_numpy(float)).mean()) if chk_t60.any() else None
    valid_y = p["y"].notna() & p["team_margin"].notna() & pd.to_numeric(p["line"], errors="coerce").notna()
    y_calc = (p.loc[valid_y, "team_margin"] > pd.to_numeric(p.loc[valid_y, "line"], errors="coerce")).astype(float)
    y_agree = float((p.loc[valid_y, "y"].to_numpy(float) == y_calc.to_numpy(float)).mean()) if valid_y.any() else None
    chk_res = p["y_cbb"].notna() & p["result_yes"].notna()
    res_agree = float((p.loc[chk_res, "y_cbb"].to_numpy(float) == p.loc[chk_res, "result_yes"].to_numpy(float)).mean()) if chk_res.any() else None
    log(f"T60 y agreement with entry_panel={agree_t60}; y vs cbb margin={y_agree} n={int(valid_y.sum())}; cbb vs results={res_agree} n={int(chk_res.sum())}")

    # closing-line model fit (strictly before 2026-12-01)
    fit = fit_closing_residual()
    sig, bias = fit["normal_sigma"], fit["normal_bias"]
    td = fit["student_t"]
    hs = pd.to_numeric(p["home_spread"], errors="coerce")
    mu_home = -hs + bias
    mu_team = np.where(p["side"].eq("H"), mu_home, -mu_home)
    line_num = pd.to_numeric(p["line"], errors="coerce")
    p["p_close_yes"] = 1.0 - stats.norm.cdf((line_num - mu_team) / sig)
    mu_team_t = np.where(p["side"].eq("H"), -hs + td["loc"], hs - td["loc"])
    p["p_close_yes_t"] = stats.t.sf((line_num - mu_team_t) / td["scale"], td["df"])
    p.loc[p["home_spread"].isna() | p["side"].isna(), ["p_close_yes", "p_close_yes_t"]] = np.nan

    # closing favorite agreement audit (main team vs closing favorite) per entry band
    agree_main_close = {}
    for ent, grp in p.groupby("entry"):
        main_side = grp.groupby("game_key")["main_team"].first()
        sub = grp.drop_duplicates("game_key").set_index("game_key")
        code_side = cs.drop_duplicates(["game_key", "code"]).set_index(["game_key", "code"])["side"]
        arr = []
        for gk, r in sub.iterrows():
            if pd.isna(r["home_spread"]) or gk not in main_side.index:
                continue
            fc = "H" if r["home_spread"] < 0 else ("A" if r["home_spread"] > 0 else None)
            ms = code_side.get((gk, main_side.loc[gk]), None)
            if fc and ms:
                arr.append(fc == ms)
        agree_main_close[ent] = float(np.mean(arr)) if arr else None
    log(f"main-team vs closing favorite agreement={agree_main_close}")

    # attach wide T30 snapshot rows for sensitivity variant
    if len(wide):
        wide["series"] = "KXNCAAMBSPREAD"
        wide["sport"] = "NCAAB"
        wide["market_type"] = "spread"
        wide["line_num"] = pd.to_numeric(wide["line"], errors="coerce")
        wide["team"] = wide["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True)
        wide["line_num"] = pd.to_numeric(wide["line"], errors="coerce")
        for c in common_cols:
            if c not in wide.columns:
                wide[c] = np.nan
        wide = wide[common_cols].copy()
        rankw = pd.to_numeric(wide["main_line_rank"], errors="coerce")
        wide["bucket"] = np.where(rankw.isna(), "far",
                                  np.where(rankw <= 1, "main",
                                           np.where(rankw <= 5, "near", "far")))
        wide["is_main"] = wide["bucket"] == "main"
        wide = wide.merge(cs[["game_key", "code", "side", "game_id", "sd_cbb", "home_abbr",
                              "away_abbr", "home_score", "away_score", "home_name", "away_name"]],
                          left_on=["game_key", "team"], right_on=["game_key", "code"], how="left")
        wide["mid"] = (pd.to_numeric(wide["bid"], errors="coerce") + pd.to_numeric(wide["ask"], errors="coerce")) / 2.0
        wmains = []
        for gk, grp in wide.groupby("game_key"):
            m = grp[grp["is_main"]]
            if len(m):
                row = m.iloc[0]
                wmains.append(dict(game_key=gk, main_team=row["team"], main_line=row["line"],
                                   main_source="is_main"))
            else:
                row = grp.sort_values(["main_line_rank", "mid"]).iloc[0]
                wmains.append(dict(game_key=gk, main_team=row["team"], main_line=row["line"],
                                   main_source="fallback_min_rank"))
        wide = wide.merge(pd.DataFrame(wmains), on="game_key", how="left")
        wide["is_fav"] = wide["team"].eq(wide["main_team"])
        wide["cushion"] = pd.to_numeric(wide["main_line"], errors="coerce") - pd.to_numeric(wide["line"], errors="coerce")
        wide["game_id"] = pd.to_numeric(wide["game_id"], errors="coerce").astype("Int64")
        wide = wide.merge(cl[["game_id", "book", "home_spread", "total", "fetched_at", "close_lag_min"]],
                          on="game_id", how="left")
        wide["team_margin"] = np.where(wide["side"].eq("H"),
                                       wide["home_score"] - wide["away_score"],
                                       wide["away_score"] - wide["home_score"])
        vm = wide["team_margin"].notna() & pd.to_numeric(wide["line"], errors="coerce").notna()
        yw = pd.Series(np.nan, index=wide.index)
        yw.loc[vm] = (wide.loc[vm, "team_margin"] > pd.to_numeric(wide.loc[vm, "line"], errors="coerce")).astype(float)
        wide["y_cbb"] = yw
        wide["result_yes"] = wide["ticker"].map(res)
        wide["settled_yes"] = wide["result_yes"].notna()
        wide["y"] = wide["y_cbb"].where(wide["y_cbb"].notna(), wide["result_yes"])
        wide["y_source"] = np.where(wide["y_cbb"].notna(), "cbb", np.where(wide["result_yes"].notna(), "results", ""))
        wide["y_entry"] = np.nan
        w_hs = pd.to_numeric(wide["home_spread"], errors="coerce")
        w_mu_h = -w_hs + bias
        w_mu_t = np.where(wide["side"].eq("H"), w_mu_h, -w_mu_h)
        w_ln = pd.to_numeric(wide["line"], errors="coerce")
        wide["p_close_yes"] = 1.0 - stats.norm.cdf((w_ln - w_mu_t) / sig)
        w_mu_tt = np.where(wide["side"].eq("H"), -w_hs + td["loc"], w_hs - td["loc"])
        wide["p_close_yes_t"] = stats.t.sf((w_ln - w_mu_tt) / td["scale"], td["df"])
        wide.loc[wide["home_spread"].isna() | wide["side"].isna(), ["p_close_yes", "p_close_yes_t"]] = np.nan
        wide.to_parquet(WORK / "panel_wide_T75.parquet", index=False)
        log(f"wrote wide T75 panel rows={len(wide)} games={wide['game_key'].nunique()}")

    keep_cols = [
        "ticker", "series", "sport", "market_type", "game_key", "sd", "line", "line_num",
        "team", "side", "bucket", "is_main", "main_line_rank", "main_team", "main_line",
        "main_source", "is_fav", "cushion", "ask", "bid", "yes_ask", "no_ask", "no_bid", "spread",
        "minutes_to_tip", "snapshot_id", "snapshot_ts_utc", "entry", "y", "y_source", "y_entry",
        "game_id", "sd_cbb", "home_abbr", "away_abbr", "home_score", "away_score",
        "team_margin", "home_spread", "total", "book", "close_lag_min",
        "p_close_yes", "p_close_yes_t", "result_yes", "settled_yes",
    ]
    for c in keep_cols:
        if c not in p.columns:
            p[c] = np.nan
    p = p[keep_cols].copy()
    p.to_parquet(OUT_PANEL, index=False)

    cov = {}
    for ent, grp in p.groupby("entry"):
        cov[ent] = {
            "rows": int(len(grp)), "games": int(grp["game_key"].nunique()),
            "dates": int(grp["sd"].nunique()),
            "dates_list": sorted(grp["sd"].dropna().unique().tolist()),
            "graded_rows": int(grp["y"].notna().sum()),
            "graded_games": int(grp.loc[grp["y"].notna(), "game_key"].nunique()),
            "closing_rows": int((grp["y"].notna() & grp["home_spread"].notna()).sum()),
            "mtt_median": float(pd.to_numeric(grp["minutes_to_tip"], errors="coerce").median()),
            "mtt_min": float(pd.to_numeric(grp["minutes_to_tip"], errors="coerce").min()),
            "mtt_max": float(pd.to_numeric(grp["minutes_to_tip"], errors="coerce").max()),
        }
    meta = {
        "study_id": STUDY,
        "cutoff_et": CUTOFF_ET,
        "entry_sources": {
            "T60": "fbq_fs_20261228_1733_0019_work/entry_panel.parquet (exact replication)",
            "T75/T105/T18": "quote_time_log game-level snapshots, bands (60,90] / (90,120] / (10,30], width<=5c",
        },
        "coverage_by_entry": cov,
        "ncaab_spread_rows": int(len(p)),
        "ncaab_spread_games": int(p["game_key"].nunique()),
        "ncaab_spread_dates": sorted(p["sd"].dropna().unique().tolist()),
        "ncaab_spread_n_dates": int(p["sd"].nunique()),
        "date_min": str(p["sd"].min()), "date_max": str(p["sd"].max()),
        "quote_time_log_full_pregame_tickers": int(titles["ticker"].nunique()),
        "quote_time_log_full_pregame_games": int(titles["game_key"].nunique()),
        "quote_time_log_full_pregame_dates": sorted(titles["sd"].dropna().unique().tolist()),
        "mapping_audit": {
            "games_matched": int(n_matched), "games_total": int(n_games),
            "rows_matched": int(p["game_id"].notna().sum()), "rows_total": int(len(p)),
            "unmatched_games": unm[:50],
            "y_vs_cbb_margin_agreement": y_agree,
            "y_vs_cbb_margin_n": int(valid_y.sum()),
            "y_vs_results_jsonl_agreement": res_agree,
            "y_vs_results_jsonl_n": int(chk_res.sum()),
            "t60_y_vs_entry_panel_y_agreement": agree_t60,
            "t60_y_check_n": int(chk_t60.sum()),
            "main_team_vs_closing_favorite_agreement_by_entry": agree_main_close,
            "closing_coverage_on_graded_rows": float(p.loc[p["y"].notna(), "home_spread"].notna().mean()),
            "settled_yes_share_all_rows": float(p["settled_yes"].mean()),
            "settled_yes_share_fav_cushion_yes": float(
                p.loc[p["is_fav"].eq(True) & (p["cushion"] > 0), "settled_yes"].mean()),
        },
        "closing_line_capture": {
            "book_values": p["book"].dropna().value_counts().to_dict(),
            "lag_min_median": float(p["close_lag_min"].median()),
            "note": "data/cbb/closing_lines explicit_close fetched_at is a retrospective ESPN capture; used only as a pregame closing benchmark, not as a live signal.",
        },
        "closing_residual_fit": fit,
        "leakage_checks": {
            "max_slate_date": str(p["sd"].max()), "cutoff_et": CUTOFF_ET,
            "sigma_fit_max_date": fit["max_date_used"],
            "sigma_fit_strictly_before_2026-12-01": True,
            "synthetic_ask_used": False,
            "translated_main_fair_present": False,
            "et_slate_date_from_game_start_utc": True,
            "nov_28_29_excluded": True,
            "selection_uses_outcome": False,
            "entry_times": ["T105 (90-120min)", "T75 (60-90min)", "T60 (from entry panel, closest to 60)",
                            "T18 (10-30min)"],
        },
        "elapsed_s": round(time.time() - t0, 1),
    }
    OUT_META.write_text(json.dumps(meta, indent=2, default=str) + "\n")
    log(f"wrote {OUT_PANEL} rows={len(p)} and {OUT_META} in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
