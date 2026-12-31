#!/usr/bin/env python3
"""FBQ-992 local prep: build compact historical/F3 pair panels (bounded memory, single thread).
Research only. No SQLite opened/written, no bets/APIs, no live edits.
"""
from __future__ import annotations
import json, glob, math, re, time, unicodedata
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
import duckdb

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
WORK = OUT / "fbq992_work"
IN = WORK / "agent37_in"
IN.mkdir(parents=True, exist_ok=True)
STUDY = "FBQ-992"
T0 = time.time()
PREREG_PAIRS = [("pts", "reb"), ("pts", "ast"), ("pts", "tpm")]

HIST_LEGS = OUT / "fbq_ac1229_1_work/inputs/nba_hist_legs.parquet"
NBA_BOX = OUT / "fbq_ac1229_1_work/inputs/nba_box.parquet"
F3_LEGS_PRE = OUT / "fbq_ac1229_1_work/inputs/nba_f3_legs.parquet"
PROP_NBA = ROOT / "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet"
PBP_BOX = ROOT / "research/feature_mart/pbp/nba_player_box.parquet"
PBP_STINTS = ROOT / "research/feature_mart/pbp/nba_stints.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
REAL_COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
SPLIT_JSON = OUT / "fbq911_canonical_dec2026_split.json"
LAKE_BOX_GLOB = str(ROOT / "data/lake/sport=nba/table=player_box/season=*/part.parquet")


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def norm_sp(s) -> str:
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z ]", " ", s)
    toks = [t for t in s.split() if t not in {"jr", "sr", "ii", "iii", "iv", "v"}]
    return " ".join(toks)


def norm_key(s) -> str:
    return norm_sp(s).replace(" ", "")


def prior_block(d, key, value_cols, minutes_col="min"):
    d = d.sort_values([key, "date_et"]).reset_index(drop=True)
    g = d.groupby(key, sort=False)
    prior_n = g.cumcount().astype(float)
    out = pd.DataFrame(index=d.index)
    out["prior_n"] = prior_n
    for c in value_cols:
        s = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
        d[c] = s
        cum = g[c].transform(lambda x: x.shift(1).cumsum())
        cum2 = g[c].transform(lambda x: (x * x).shift(1).cumsum())
        pn = prior_n.to_numpy(float)
        den = np.where(pn > 0, pn, 1.0)
        mean = np.where(pn > 0, cum.to_numpy(float) / den, np.nan)
        var = np.where(pn > 0, cum2.to_numpy(float) / den - mean * mean, np.nan)
        out[f"prior_{c}_mean"] = mean
        out[f"prior_{c}_std"] = np.sqrt(np.clip(var, 0, None))
    roll5 = g[minutes_col].transform(lambda x: x.shift(1).rolling(5, min_periods=1).mean())
    out["prior_min_trend5"] = roll5.to_numpy() - out["prior_min_mean"].to_numpy()
    dates = pd.to_datetime(d["date_et"])
    prev_date = dates.groupby(d[key]).shift(1)
    out["rest_days"] = (dates - prev_date).dt.days.astype(float).to_numpy()
    out[key] = d[key].to_numpy()
    out["date_et"] = d["date_et"].to_numpy()
    return out


def main():
    # ---------------------------------------------------------------- box + prior features
    log("loading nba_box and building prior features")
    bx = pd.read_parquet(NBA_BOX)
    bx["gid"] = bx["gid"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx["date_et"] = bx["date_et"].astype(str)
    bx["season_label"] = bx["season_label"].astype(str)
    for c in ["starter", "dnp", "min", "pts", "reb", "ast", "tpm"]:
        bx[c] = pd.to_numeric(bx[c], errors="coerce").fillna(0.0)
    bx["keyn"] = bx["key"].map(norm_key)
    played = bx[(bx["dnp"] == 0) & (bx["min"] > 0)].copy()
    played = played.drop_duplicates(["pid", "date_et"], keep="first")
    played["usage"] = (played["pts"] + played["reb"] + played["ast"]) / played["min"].clip(lower=1.0)
    pri = prior_block(played, "pid", ["min", "pts", "reb", "ast", "tpm", "starter", "usage"], "min")
    pri["prior_min_cv"] = pri["prior_min_std"] / pri["prior_min_mean"].replace(0, np.nan)
    pri["prior_usage_cv"] = pri["prior_usage_std"] / pri["prior_usage_mean"].replace(0, np.nan)
    log(f"box prior rows={len(pri)} players={pri['pid'].nunique()} dates={pri['date_et'].nunique()}")

    # ---------------------------------------------------------------- lake player_box extra prior features
    log("loading lake player_box 2024-2027 for extra prior features")
    con = duckdb.connect(config={"memory_limit": "350MB", "threads": 1})
    lq = f"""
      SELECT CAST(game_id AS VARCHAR) gid, CAST(athlete_id AS VARCHAR) pid,
             did_not_play, minutes, fouls, field_goals_attempted fga,
             three_point_field_goals_attempted fg3a, three_point_field_goals_made fg3m,
             starter
      FROM read_parquet('{LAKE_BOX_GLOB}')
      WHERE season BETWEEN 2024 AND 2027 AND is_holdout = 0
    """
    lake = con.execute(lq).df()
    con.close()
    # join to nba_box to use ET date and restrict to box universe (regular season games)
    bkey = bx[["gid", "pid", "date_et"]].drop_duplicates(["gid", "pid"], keep="first")
    lake = lake.merge(bkey, on=["gid", "pid"], how="inner")
    lake["did_not_play"] = lake["did_not_play"].astype(bool)
    for c in ["minutes", "fouls", "fga", "fg3a", "fg3m", "starter"]:
        lake[c] = pd.to_numeric(lake[c], errors="coerce").fillna(0.0)
    lplay = lake[(~lake["did_not_play"]) & (lake["minutes"] > 0)].copy()
    lplay = lplay.drop_duplicates(["pid", "date_et"], keep="first")
    lplay["fouls_pm"] = lplay["fouls"] / lplay["minutes"].clip(lower=1.0)
    lplay["fga_pm"] = lplay["fga"] / lplay["minutes"].clip(lower=1.0)
    lplay["fg3a_share"] = lplay["fg3a"] / lplay["fga"].replace(0, np.nan)
    lplay["fg3m_rate"] = lplay["fg3m"] / lplay["fga"].replace(0, np.nan)
    lplay["starter_i"] = lplay["starter"]
    lplay = lplay.sort_values(["pid", "date_et"]).reset_index(drop=True)
    g = lplay.groupby("pid", sort=False)
    lplay["_n"] = g.cumcount().astype(float)
    for c in ["fouls_pm", "fga_pm", "fg3a_share", "fg3m_rate", "starter_i"]:
        s = lplay[c].astype(float)
        cum = g[c].transform(lambda x: x.shift(1).cumsum())
        den = lplay["_n"].to_numpy(float)
        ratio = np.where(den > 0, cum.to_numpy(float) / np.where(den > 0, den, 1.0), np.nan)
        lplay[f"prior_{c}_mean"] = ratio
    lake_prior = lplay[["pid", "date_et", "prior_fouls_pm_mean", "prior_fga_pm_mean",
                        "prior_fg3a_share_mean", "prior_fg3m_rate_mean", "prior_starter_i_mean"]].copy()
    log(f"lake prior rows={len(lake_prior)} matched_to_box_date={lake_prior['date_et'].nunique()}")

    # ---------------------------------------------------------------- prop_lines aggregate
    log("aggregating prop_lines microstructure")
    con = duckdb.connect(config={"memory_limit": "350MB", "threads": 1})
    pq = f"""
    WITH x AS (
      SELECT event_id, slate_date_et, player, market, line, book, snapshot_ts, vig, hours_before_commence
      FROM read_parquet('{PROP_NBA}')
      WHERE is_pregame AND snapshot_ts IS NOT NULL AND line IS NOT NULL AND player IS NOT NULL
    ), ts AS (
      SELECT event_id, player, market, MAX(snapshot_ts) ms, MIN(snapshot_ts) mn
      FROM x GROUP BY 1,2,3
    ), at_last AS (
      SELECT x.* FROM x JOIN ts t ON x.event_id=t.event_id AND x.player=t.player AND x.market=t.market AND x.snapshot_ts=t.ms
    ), at_first AS (
      SELECT x.* FROM x JOIN ts t ON x.event_id=t.event_id AND x.player=t.player AND x.market=t.market AND x.snapshot_ts=t.mn
    ), modal AS (
      SELECT event_id, player, market, line FROM (
        SELECT event_id, player, market, line, COUNT(DISTINCT book) nb,
               ROW_NUMBER() OVER (PARTITION BY event_id, player, market ORDER BY COUNT(DISTINCT book) DESC, line) rn
        FROM at_last GROUP BY 1,2,3,4
      ) WHERE rn = 1
    ), agg AS (
      SELECT a.event_id, MAX(a.slate_date_et) date, a.player, a.market, m.line,
             COUNT(DISTINCT a.book) n_books, AVG(a.vig) avg_vig, AVG(a.hours_before_commence) hrs
      FROM at_last a JOIN modal m ON a.event_id=m.event_id AND a.player=m.player AND a.market=m.market AND a.line=m.line
      GROUP BY a.event_id, a.player, a.market, m.line
    ), fl AS (
      SELECT event_id, player, market, AVG(line) first_line FROM at_first GROUP BY 1,2,3
    )
    SELECT agg.date, agg.player, agg.market, agg.line, agg.n_books, agg.avg_vig, agg.hrs,
           agg.line - fl.first_line AS line_move
    FROM agg LEFT JOIN fl ON agg.event_id=fl.event_id AND agg.player=fl.player AND agg.market=fl.market
    """
    prop = con.execute(pq).df()
    con.close()
    prop["pk"] = prop["player"].map(norm_sp)
    mmap = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "tpm"}
    prop["market"] = prop["market"].map(mmap)
    prop = prop.dropna(subset=["market", "pk"])
    prop["date"] = prop["date"].astype(str)
    prop["line_r"] = pd.to_numeric(prop["line"], errors="coerce").round(4)
    prop = prop.rename(columns={"n_books": "prop_n_books", "avg_vig": "prop_vig",
                                "hrs": "prop_hrs", "line_move": "prop_line_move"})
    prop = prop[["date", "pk", "market", "line_r", "prop_n_books", "prop_vig", "prop_hrs", "prop_line_move"]]
    prop = prop.drop_duplicates(["date", "pk", "market", "line_r"], keep="first")
    log(f"prop agg rows={len(prop)} dates={prop['date'].nunique()}")

    # ---------------------------------------------------------------- historical pairs
    log("building historical pairs")
    hl = pd.read_parquet(HIST_LEGS)
    hl["gid"] = hl["gid"].astype(str)
    hl["date"] = hl["date"].astype(str)
    hl["season"] = hl["season"].astype(str)
    hl["side"] = hl["side"].astype(str).str.lower()
    hl["keyn"] = hl["key"].map(norm_key)
    hl["pk"] = hl["player_key"].map(norm_sp)
    # match box for pid/DNP/min
    bm = bx[["gid", "keyn", "pid", "date_et", "dnp", "min", "starter"]].drop_duplicates(["gid", "keyn"], keep="first")
    hl = hl.merge(bm, on=["gid", "keyn"], how="left", validate="many_to_one")
    n_before = len(hl)
    match_rate = float(hl["pid"].notna().mean())
    date_match = float((hl.loc[hl["date_et"].notna(), "date_et"] == hl.loc[hl["date_et"].notna(), "date"]).mean())
    hl = hl[hl["pid"].notna() & (hl["dnp"] == 0) & (hl["min"] > 0)].copy()
    # attach prop microstructure on each leg
    hl["line_r"] = pd.to_numeric(hl["line"], errors="coerce").round(4)
    hl = hl.merge(prop, left_on=["date", "pk", "market", "line_r"],
                  right_on=["date", "pk", "market", "line_r"], how="left")
    prop_match = float(hl["prop_n_books"].notna().mean())
    # yes / no pivot
    keep_y = ["date", "season", "gid", "pid", "keyn", "market", "line",
              "fair", "hit", "ask", "f_z", "f_min_mean", "f_min_sd", "f_pct_min24",
              "f_n_prior", "f_blowout", "home_spread", "total",
              "prop_n_books", "prop_vig", "prop_hrs", "prop_line_move"]
    y = hl[hl["side"] == "yes"][keep_y].rename(columns={
        "fair": "fair_yes", "hit": "hit_yes", "ask": "ask_yes"})
    n = hl[hl["side"] == "no"][keep_y].rename(columns={
        "fair": "fair_no", "hit": "hit_no", "ask": "ask_no"})
    # drop duplicated features from n
    n = n[["date", "season", "gid", "pid", "keyn", "market", "line", "fair_no", "hit_no", "ask_no"]]
    legs = y.merge(n, on=["date", "season", "gid", "pid", "keyn", "market", "line"],
                   how="inner", validate="one_to_one")
    legs = legs.drop_duplicates(["date", "gid", "keyn", "market"], keep="first")
    log(f"hist legs raw={n_before} matched={match_rate:.4f} date_match={date_match:.4f} kept={len(legs)} prop_match={prop_match:.4f}")
    # merge box prior and lake prior at pair stage
    pair_frames = []
    for m1, m2 in PREREG_PAIRS:
        a = legs[legs["market"] == m1].copy()
        b = legs[legs["market"] == m2].copy()
        cols = ["date", "season", "gid", "pid", "keyn", "line",
                "fair_yes", "fair_no", "hit_yes", "hit_no", "ask_yes", "ask_no",
                "f_z", "f_min_mean", "f_min_sd", "f_pct_min24", "f_n_prior",
                "f_blowout", "home_spread", "total",
                "prop_n_books", "prop_vig", "prop_hrs", "prop_line_move"]
        mm = a[cols].merge(b[cols], on=["date", "season", "gid", "pid", "keyn"],
                           how="inner", suffixes=("_1", "_2"))
        if len(mm) == 0:
            continue
        for d in ["over", "under"]:
            if d == "over":
                u1 = mm["fair_yes_1"].to_numpy(float); u2 = mm["fair_yes_2"].to_numpy(float)
                y1 = mm["hit_yes_1"].to_numpy(float); y2 = mm["hit_yes_2"].to_numpy(float)
                a1 = mm["ask_yes_1"].to_numpy(float); a2 = mm["ask_yes_2"].to_numpy(float)
            else:
                u1 = mm["fair_no_1"].to_numpy(float); u2 = mm["fair_no_2"].to_numpy(float)
                y1 = mm["hit_no_1"].to_numpy(float); y2 = mm["hit_no_2"].to_numpy(float)
                a1 = mm["ask_no_1"].to_numpy(float); a2 = mm["ask_no_2"].to_numpy(float)
            out = pd.DataFrame({
                "panel": "hist", "date": mm["date"].to_numpy(), "season": mm["season"].to_numpy(),
                "gid": mm["gid"].to_numpy(), "pid": mm["pid"].to_numpy(),
                "pair": f"{m1}+{m2}", "dir": d, "m1": m1, "m2": m2,
                "line1": pd.to_numeric(mm["line_1"], errors="coerce").to_numpy(float),
                "line2": pd.to_numeric(mm["line_2"], errors="coerce").to_numpy(float),
                "u1": u1, "u2": u2, "y1": y1, "y2": y2,
                "b": np.clip(u1 * u2, 1e-6, 1 - 1e-6),
                "y": (y1 * y2).astype(int),
                "ask1": a1, "ask2": a2, "ask_prod": a1 * a2,
                "f_z": 0.5 * (pd.to_numeric(mm["f_z_1"], errors="coerce").fillna(0).to_numpy(float) +
                              pd.to_numeric(mm["f_z_2"], errors="coerce").fillna(0).to_numpy(float)),
                "f_min_mean": pd.to_numeric(mm["f_min_mean_1"], errors="coerce").to_numpy(float),
                "f_min_sd": pd.to_numeric(mm["f_min_sd_1"], errors="coerce").to_numpy(float),
                "f_pct_min24": pd.to_numeric(mm["f_pct_min24_1"], errors="coerce").to_numpy(float),
                "f_n_prior": pd.to_numeric(mm["f_n_prior_1"], errors="coerce").to_numpy(float),
                "f_blowout": pd.to_numeric(mm["f_blowout_1"], errors="coerce").to_numpy(float),
                "home_spread": pd.to_numeric(mm["home_spread_1"], errors="coerce").to_numpy(float),
                "total": pd.to_numeric(mm["total_1"], errors="coerce").to_numpy(float),
                "prop_n_books": 0.5 * (pd.to_numeric(mm["prop_n_books_1"], errors="coerce").to_numpy(float) +
                                       pd.to_numeric(mm["prop_n_books_2"], errors="coerce").to_numpy(float)),
                "prop_vig": 0.5 * (pd.to_numeric(mm["prop_vig_1"], errors="coerce").to_numpy(float) +
                                   pd.to_numeric(mm["prop_vig_2"], errors="coerce").to_numpy(float)),
                "prop_hrs": 0.5 * (pd.to_numeric(mm["prop_hrs_1"], errors="coerce").to_numpy(float) +
                                   pd.to_numeric(mm["prop_hrs_2"], errors="coerce").to_numpy(float)),
                "prop_line_move": 0.5 * (pd.to_numeric(mm["prop_line_move_1"], errors="coerce").to_numpy(float) +
                                         pd.to_numeric(mm["prop_line_move_2"], errors="coerce").to_numpy(float)),
            })
            pair_frames.append(out)
    hp = pd.concat(pair_frames, ignore_index=True)
    hp["abs_spread"] = hp["home_spread"].abs()
    # merge prior box / lake features
    hp["date"] = hp["date"].astype(str); hp["pid"] = hp["pid"].astype(str)
    hp = hp.merge(pri, left_on=["pid", "date"], right_on=["pid", "date_et"], how="left")
    hp = hp.drop(columns=["date_et"], errors="ignore")
    hp = hp.merge(lake_prior, left_on=["pid", "date"], right_on=["pid", "date_et"], how="left")
    hp = hp.drop(columns=["date_et"], errors="ignore")
    # standard candidate transforms
    hp["min_vol_x_spread"] = hp["prior_min_std"] * hp["abs_spread"]
    hp = hp[~hp["date"].str.slice(5, 10).isin(["11-28", "11-29"])].copy()
    hp.to_parquet(IN / "hist_pairs.parquet", index=False)
    hist_audit = {
        "legs_raw": int(n_before), "box_match_rate": match_rate, "box_date_match": date_match,
        "legs_kept_played": int(len(legs)), "prop_leg_match_rate": prop_match,
        "pairs_rows": int(len(hp)), "dates": int(hp["date"].nunique()),
        "games": int(hp["gid"].nunique()), "players": int(hp["pid"].nunique()),
        "by_season": {str(k): int(v) for k, v in hp.groupby("season").size().items()},
        "by_pair_dir": {str(k): int(v) for k, v in hp.groupby(["pair", "dir"]).size().items()},
        "prior_min_std_nonnull": float(hp["prior_min_std"].notna().mean()),
        "abs_spread_nonnull": float(hp["abs_spread"].notna().mean()),
        "translated_main_fair_rows": 0,
        "price_source": "consensus_main only",
    }
    log(f"hist_pairs rows={len(hp)} dates={hp['date'].nunique()} games={hp['gid'].nunique()} players={hp['pid'].nunique()}")

    # ---------------------------------------------------------------- PBP prior features (for F3)
    log("building PBP prior features")
    pb = pd.read_parquet(PBP_BOX)
    st = pd.read_parquet(PBP_STINTS)
    pb["game_id"] = pb["game_id"].astype(str); pb["player_id"] = pb["player_id"].astype(str)
    pb["slate_date_et"] = pb["slate_date_et"].astype(str)
    st["game_id"] = st["game_id"].astype(str); st["player_id"] = st["player_id"].astype(str)
    s_agg = st.groupby(["game_id", "player_id"], as_index=False).agg(
        n_stints=("duration_sec", "size"), stint_dur_sum=("duration_sec", "sum"))
    pb = pb.merge(s_agg, on=["game_id", "player_id"], how="left")
    pb["n_stints"] = pb["n_stints"].fillna(0.0)
    pb = pb[(~pb["did_not_play"].astype(bool)) & (pd.to_numeric(pb["minutes_box"], errors="coerce") > 0)].copy()
    mb = pd.to_numeric(pb["minutes_box"], errors="coerce").clip(lower=1.0)
    pb["pbp_q1_min_share"] = pd.to_numeric(pb["q1_minutes"], errors="coerce") / mb
    pb["pbp_q4_min_share"] = pd.to_numeric(pb["q4_minutes"], errors="coerce") / mb
    pb["pbp_stint_rate"] = pb["n_stints"] / mb
    pb["pbp_usage_proxy"] = pd.to_numeric(pb["usage_proxy_per_min"], errors="coerce")
    pcols = ["pbp_q1_min_share", "pbp_q4_min_share", "pbp_stint_rate", "pbp_usage_proxy"]
    pb = pb.drop_duplicates(["player_id", "slate_date_et"], keep="first")
    pbp_dates = sorted(pb["slate_date_et"].unique().tolist())
    pbp_audit = {"rows_played": int(len(pb)), "dates": pbp_dates, "n_dates": len(pbp_dates),
                 "players": int(pb["player_id"].nunique())}

    # ---------------------------------------------------------------- F3 pair panel from full quote_time_log
    log("loading finalized results")
    res = {}
    res_rows = 0
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                t = str(o.get("ticker", ""))
                if t:
                    res[t] = int(o["result"] == "yes")
    files = sorted(glob.glob(QUOTE_GLOB))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    con = duckdb.connect(config={"memory_limit": "350MB", "threads": 1})
    con.register("res_df", pd.DataFrame({"ticker": list(res.keys()), "res_y": list(res.values())}))
    con.execute("CREATE TEMP TABLE res_t AS SELECT ticker, res_y FROM res_df")
    q_glob = f"""
    WITH q AS (
      SELECT ticker, series, sport, side, game_key,
             CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date
      FROM read_parquet({farr}, union_by_name=true)
      WHERE pregame AND ask_valid AND minutes_to_tip > 0 AND game_start_utc IS NOT NULL
    ), j AS (SELECT q.* FROM q JOIN res_t USING(ticker))
    SELECT count(*) legs, count(DISTINCT ticker) tickers, count(DISTINCT game_key) games,
           count(DISTINCT slate_date) et_dates, min(slate_date) mn, max(slate_date) mx
    FROM j
    WHERE slate_date BETWEEN DATE '2026-12-03' AND DATE '2026-12-27'
      AND substr(CAST(slate_date AS VARCHAR), 6, 5) NOT IN ('11-28','11-29')
    """
    cov = con.execute(q_glob).fetchdf().iloc[0].to_dict()
    q_nba = q_glob.replace("SELECT count(*) legs", "SELECT count(*) legs").replace(
        "WHERE pregame AND ask_valid AND minutes_to_tip > 0 AND game_start_utc IS NOT NULL",
        "WHERE pregame AND ask_valid AND minutes_to_tip > 0 AND game_start_utc IS NOT NULL AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')")
    cov_nba = con.execute(q_nba).fetchdf().iloc[0].to_dict()
    def _clean_cov(d):
        out = {}
        for k, v in d.items():
            if isinstance(v, (pd.Timestamp,)) or str(type(v)) == "<class 'datetime.date'>":
                out[k] = str(v)[:10]
            elif isinstance(v, (np.integer,)):
                out[k] = int(v)
            elif isinstance(v, (np.floating,)):
                out[k] = float(v)
            else:
                out[k] = v
        return out
    cov_clean = _clean_cov(cov)
    cov_nba_clean = _clean_cov(cov_nba)
    f3_cov = {"files": len(files), "global": cov_clean, "nba_prop": cov_nba_clean,
              "gate_15_dates_23k_legs": bool(int(cov["et_dates"]) >= 15 and int(cov["legs"]) >= 23000)}
    log(f"F3 coverage global={cov_clean} nba_prop={cov_nba_clean}")

    # build synced F3 legs
    log("building F3 synchronized leg panel from quote_time_log")
    con.execute(f"""
      CREATE TEMP TABLE box_k AS
      SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid, CAST(date_et AS VARCHAR) box_date,
             dnp, min, pts, reb, ast, tpm,
             regexp_replace(lower(key), '[^a-z]', '', 'g') AS nk
      FROM read_parquet('{NBA_BOX}')
    """)
    nk_expr = ("replace(regexp_replace(trim(regexp_replace(lower(r.player), '[^a-z]+', ' ', 'g')), "
               "' (jr|sr|ii|iii|iv)$', '', 'g'), ' ', '')")
    con.execute(f"""
      CREATE TEMP TABLE f3_legs AS
      WITH b AS (
        SELECT ticker, series, snapshot_ts_utc, player, team, CAST(game_id AS VARCHAR) game_id, line, side,
               yes_bid, yes_ask, no_bid, no_ask, minutes_to_tip, volume, open_interest,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date
        FROM read_parquet({farr}, union_by_name=true)
        WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
          AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
          AND game_start_utc IS NOT NULL
          AND ticker IN (SELECT ticker FROM res_t)
      ), y AS (SELECT * FROM b WHERE lower(side)='yes'),
         n AS (SELECT * FROM b WHERE lower(side)='no'),
         p AS (
           SELECT y.ticker, y.series, y.snapshot_ts_utc, y.player, y.team, y.game_id, y.line, y.slate_date,
                  y.yes_bid, y.yes_ask, n.no_bid, n.no_ask, y.minutes_to_tip, y.volume, y.open_interest,
                  0.5*((y.yes_bid+y.yes_ask)/2 + 1 - ((n.no_bid+n.no_ask)/2)) AS mid_yes,
                  (y.yes_ask-y.yes_bid) AS spr_yes, (n.no_ask-n.no_bid) AS spr_no
           FROM y JOIN n ON y.ticker=n.ticker AND y.snapshot_ts_utc=n.snapshot_ts_utc
         ), ranked AS (
           SELECT *, ROW_NUMBER() OVER (PARTITION BY game_id, player, series, snapshot_ts_utc
                                        ORDER BY abs(no_ask-0.5), line) rn
           FROM p
           WHERE yes_bid>=0 AND no_bid>=0
             AND spr_yes BETWEEN -1e-9 AND 0.05+1e-9
             AND spr_no BETWEEN -1e-9 AND 0.05+1e-9
             AND yes_ask BETWEEN 0.05 AND 0.95 AND no_ask BETWEEN 0.05 AND 0.95
             AND mid_yes BETWEEN 0 AND 1
         )
      SELECT r.*, CASE r.series WHEN 'KXNBAPTS' THEN 'pts' WHEN 'KXNBAREB' THEN 'reb'
                                 WHEN 'KXNBAAST' THEN 'ast' ELSE 'tpm' END AS mk,
             res_t.res_y AS y_yes, {nk_expr} AS nk
      FROM ranked r JOIN res_t ON r.ticker=res_t.ticker
      WHERE rn=1 AND r.slate_date BETWEEN DATE '2026-12-03' AND DATE '2026-12-27'
        AND substr(CAST(r.slate_date AS VARCHAR), 6, 5) NOT IN ('11-28','11-29')
    """)
    n_legs_raw = int(con.execute("SELECT count(*) FROM f3_legs").fetchone()[0])
    con.execute("""
      CREATE TEMP TABLE f3_legs_valid AS
      SELECT l.*, b.pid, b.box_date, b.dnp, b.min, b.pts, b.reb, b.ast, b.tpm,
             CASE l.mk WHEN 'pts' THEN b.pts WHEN 'reb' THEN b.reb
                       WHEN 'ast' THEN b.ast ELSE b.tpm END AS actual_stat
      FROM f3_legs l JOIN box_k b ON l.game_id=b.gid AND l.nk=b.nk
    """)
    n_legs_matched = int(con.execute("SELECT count(*) FROM f3_legs_valid").fetchone()[0])
    con.execute("""
      CREATE TEMP TABLE f3_legs_f AS
      SELECT * FROM f3_legs_valid
      WHERE dnp=0 AND min>0
        AND ((y_yes=1 AND actual_stat > line) OR (y_yes=0 AND actual_stat <= line))
    """)
    n_legs_valid = int(con.execute("SELECT count(*) FROM f3_legs_f").fetchone()[0])
    settle_match = float(con.execute("""
      SELECT AVG(CASE WHEN ((y_yes=1 AND actual_stat > line) OR (y_yes=0 AND actual_stat <= line)) THEN 1.0 ELSE 0.0 END)
      FROM f3_legs_valid
    """).fetchone()[0]) if n_legs_matched else float("nan")
    box_date_match = float(con.execute("""
      SELECT AVG(CASE WHEN CAST(box_date AS VARCHAR)=CAST(slate_date AS VARCHAR) THEN 1.0 ELSE 0.0 END)
      FROM f3_legs_valid
    """).fetchone()[0]) if n_legs_matched else float("nan")
    qp = """
    WITH legs AS (SELECT * FROM f3_legs_f),
    base AS (
      SELECT a.game_id, a.slate_date AS et_date, a.player, a.nk, a.pid, a.snapshot_ts_utc,
             a.mk AS mk1, b.mk AS mk2,
             least(a.mk, b.mk) || '+' || greatest(a.mk, b.mk) AS pair,
             a.line AS line1, b.line AS line2, a.ticker AS ticker1, b.ticker AS ticker2,
             a.minutes_to_tip, a.team, a.volume AS vol1, b.volume AS vol2,
             a.open_interest AS oi1, b.open_interest AS oi2
      FROM legs a JOIN legs b ON a.game_id=b.game_id AND a.nk=b.nk
        AND a.snapshot_ts_utc=b.snapshot_ts_utc AND a.mk < b.mk
      WHERE least(a.mk,b.mk)||'+'||greatest(a.mk,b.mk) IN ('pts+reb','pts+ast','pts+tpm','ast+pts')
    ),
    ov AS (
      SELECT a.game_id, a.slate_date AS et_date, a.player, a.nk, a.pid, a.snapshot_ts_utc,
             a.mk AS mk1, b.mk AS mk2, least(a.mk,b.mk)||'+'||greatest(a.mk,b.mk) AS pair,
             'over' AS dir, a.line AS line1, b.line AS line2, a.ticker AS ticker1, b.ticker AS ticker2,
             a.minutes_to_tip, a.team, a.volume AS vol1, b.volume AS vol2,
             a.open_interest AS oi1, b.open_interest AS oi2,
             a.mid_yes AS q1, b.mid_yes AS q2,
             a.yes_ask AS ask1, b.yes_ask AS ask2,
             a.yes_bid AS bid1, b.yes_bid AS bid2,
             CASE WHEN a.y_yes=1 AND b.y_yes=1 THEN 1 ELSE 0 END AS y,
             a.y_yes AS y1, b.y_yes AS y2
      FROM legs a JOIN legs b ON a.game_id=b.game_id AND a.nk=b.nk
        AND a.snapshot_ts_utc=b.snapshot_ts_utc AND a.mk < b.mk
      WHERE least(a.mk,b.mk)||'+'||greatest(a.mk,b.mk) IN ('pts+reb','pts+ast','pts+tpm','ast+pts')
    ),
    un AS (
      SELECT a.game_id, a.slate_date AS et_date, a.player, a.nk, a.pid, a.snapshot_ts_utc,
             a.mk AS mk1, b.mk AS mk2, least(a.mk,b.mk)||'+'||greatest(a.mk,b.mk) AS pair, 'under' AS dir,
             a.line AS line1, b.line AS line2, a.ticker AS ticker1, b.ticker AS ticker2,
             a.minutes_to_tip, a.team, a.volume AS vol1, b.volume AS vol2,
             a.open_interest AS oi1, b.open_interest AS oi2,
             1-a.mid_yes AS q1, 1-b.mid_yes AS q2,
             a.no_ask AS ask1, b.no_ask AS ask2,
             a.no_bid AS bid1, b.no_bid AS bid2,
             CASE WHEN a.y_yes=0 AND b.y_yes=0 THEN 1 ELSE 0 END AS y,
             1-a.y_yes AS y1, 1-b.y_yes AS y2
      FROM legs a JOIN legs b ON a.game_id=b.game_id AND a.nk=b.nk
        AND a.snapshot_ts_utc=b.snapshot_ts_utc AND a.mk < b.mk
      WHERE least(a.mk,b.mk)||'+'||greatest(a.mk,b.mk) IN ('pts+reb','pts+ast','pts+tpm','ast+pts')
    ),
    allp AS (SELECT * FROM ov UNION ALL SELECT * FROM un),
    ranked AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY game_id, nk, pair, dir
                                            ORDER BY snapshot_ts_utc DESC) rn FROM allp)
    SELECT *, q1*q2 AS b, ask1*ask2 AS ask_prod,
           (ask1 BETWEEN 0.20 AND 0.80) AND (ask2 BETWEEN 0.20 AND 0.80) AS in_band,
           0.5*((ask1-bid1)+(ask2-bid2)) AS ks_spread_avg,
           0.5*(ln(1+COALESCE(vol1,0))+ln(1+COALESCE(vol2,0))) AS ks_log_volume_avg,
           0.5*(ln(1+COALESCE(oi1,0))+ln(1+COALESCE(oi2,0))) AS ks_log_oi_avg
    FROM ranked WHERE rn=1
    ORDER BY et_date, game_id, nk, pair, dir
    """
    fp = con.execute(qp).df()
    con.close()
    fp["et_date"] = fp["et_date"].astype(str)
    fp["date"] = fp["et_date"]
    fp["game_id"] = fp["game_id"].astype(str)
    fp["gid"] = fp["game_id"]
    fp["pid"] = fp["pid"].astype(str)
    fp["pair"] = fp["pair"].astype(str)
    # normalize ast+pts -> pts+ast and swap leg columns so m1=pts, m2=other (matches hist panel)
    swap_mask = fp["pair"] == "ast+pts"
    if swap_mask.any():
        for c1, c2 in [("mk1","mk2"),("line1","line2"),("ticker1","ticker2"),("q1","q2"),
                       ("ask1","ask2"),("bid1","bid2"),("vol1","vol2"),("oi1","oi2"),("y1","y2")]:
            tmp = fp.loc[swap_mask, c1].copy()
            fp.loc[swap_mask, c1] = fp.loc[swap_mask, c2].to_numpy()
            fp.loc[swap_mask, c2] = tmp.to_numpy()
        fp.loc[swap_mask, "pair"] = "pts+ast"
    fp["m1"] = fp["mk1"].astype(str)
    fp["m2"] = fp["mk2"].astype(str)
    fp["dir"] = fp["dir"].astype(str)
    fp["y1"] = pd.to_numeric(fp["y1"], errors="coerce").astype(float)
    fp["y2"] = pd.to_numeric(fp["y2"], errors="coerce").astype(float)
    fp["y"] = pd.to_numeric(fp["y"], errors="coerce").astype(int)
    fp["in_band"] = fp["in_band"].astype(bool)
    # game spread/total from nba_f3_legs (game_id -> constant)
    f3l = pd.read_parquet(F3_LEGS_PRE)
    f3l["game_id"] = f3l["game_id"].astype(str)
    gl = f3l.groupby("game_id", as_index=False).agg(home_spread=("home_spread", "first"),
                                                    total=("total", "first"))
    fp = fp.merge(gl, on="game_id", how="left")
    fp["abs_spread"] = pd.to_numeric(fp["home_spread"], errors="coerce").abs()
    # prior box/lake
    fp = fp.merge(pri, left_on=["pid", "et_date"], right_on=["pid", "date_et"], how="left")
    fp = fp.drop(columns=["date_et"], errors="ignore")
    fp = fp.merge(lake_prior, left_on=["pid", "et_date"], right_on=["pid", "date_et"], how="left")
    fp = fp.drop(columns=["date_et"], errors="ignore")
    fp["min_vol_x_spread"] = fp["prior_min_std"] * fp["abs_spread"]
    # PBP prior features by target date (strictly earlier PBP dates)
    pbp_rows = []
    for dt in sorted(fp["et_date"].unique().tolist()):
        hist = pb[pb["slate_date_et"] < dt]
        if len(hist) == 0:
            continue
        agg = hist.groupby("player_id", as_index=False)[pcols].mean()
        agg["et_date"] = dt
        pbp_rows.append(agg)
    if pbp_rows:
        pbp_prior = pd.concat(pbp_rows, ignore_index=True).rename(columns={"player_id": "pid"})
        fp = fp.merge(pbp_prior, on=["pid", "et_date"], how="left")
    for c in pcols:
        if c not in fp.columns:
            fp[c] = np.nan
    # canonical folds
    split = json.load(open(SPLIT_JSON))
    folds = split["designs"]["B"]["folds"]
    fp["fold"] = ""
    for f in folds:
        m = (fp["et_date"] >= f["test_start"]) & (fp["et_date"] <= f["test_end"])
        fp.loc[m, "fold"] = f"fold{f['fold']}"
    fp["fold_num"] = pd.to_numeric(fp["fold"].str.replace("fold", "", regex=False), errors="coerce")
    # align columns with hist where possible
    fp.to_parquet(IN / "f3_pairs.parquet", index=False)
    f3_audit = {
        "legs_raw_finalized": n_legs_raw, "legs_box_matched": n_legs_matched,
        "legs_valid_settlement_dnp": n_legs_valid,
        "box_match_rate": float(n_legs_matched / n_legs_raw) if n_legs_raw else None,
        "settlement_box_match": settle_match, "box_date_match": box_date_match,
        "pairs_rows": int(len(fp)), "pairs_in_band": int(fp["in_band"].sum()),
        "dates_all": int(fp["et_date"].nunique()), "dates_in_band": int(fp.loc[fp["in_band"], "et_date"].nunique()),
        "games_all": int(fp["game_id"].nunique()), "players_all": int(fp["pid"].nunique()),
        "date_min": str(fp["et_date"].min()), "date_max": str(fp["et_date"].max()),
        "fold_counts": {str(k): int(v) for k, v in fp.groupby("fold").size().items()},
        "in_band_fold_counts": {str(k): int(v) for k, v in fp[fp["in_band"]].groupby("fold").size().items()},
        "in_band_test_dates": int(fp[fp["in_band"] & fp["fold_num"].notna()]["et_date"].nunique()),
        "prior_min_std_nonnull": float(fp["prior_min_std"].notna().mean()),
        "abs_spread_nonnull": float(fp["abs_spread"].notna().mean()),
        "pbp_prior_nonnull_by_feat": {c: float(fp[c].notna().mean()) for c in pcols},
    }
    log(f"F3 pairs rows={len(fp)} in_band={int(fp['in_band'].sum())} dates={fp['et_date'].nunique()} games={fp['game_id'].nunique()}")
    log(f"F3 audit matched={n_legs_matched}/{n_legs_raw} settle={settle_match:.4f} dates={fp['et_date'].nunique()}")

    # ---------------------------------------------------------------- real combos scan (read only)
    log("scanning real_kalshi_combos.jsonl read-only")
    stat_series = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast",
                   "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm"}
    comb = {"records": 0, "with_legs": 0, "parsed_tickets": 0,
            "same_player_multistat_groups": 0, "groups_with_stake": 0,
            "records_with_result_field": 0, "records_with_payout_field": 0,
            "dedicated_same_player_2stat_panel": False,
            "note": "logged placed combos; same-player multistat legs appear inside larger tickets; no synchronized 2-stat same-player combo quote/fill panel; no combo result field"}
    pair_cnt = Counter()
    try:
        with open(REAL_COMBOS) as fh:
            for line in fh:
                comb["records"] += 1
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                if d.get("result") is not None:
                    comb["records_with_result_field"] += 1
                if d.get("payout") is not None:
                    comb["records_with_payout_field"] += 1
                legs = d.get("legs")
                if not isinstance(legs, list):
                    continue
                comb["with_legs"] += 1
                parsed = []
                for lg in legs:
                    tk = str(lg.get("ticker", "")) if isinstance(lg, dict) else str(lg)
                    parts = tk.split("-")
                    if len(parts) >= 3 and parts[0] in stat_series:
                        m = re.match(r"([A-Za-z]+)", parts[2])
                        pl = m.group(1) if m else parts[2]
                        parsed.append((parts[0], parts[1], pl))
                if len(parsed) < 2:
                    continue
                comb["parsed_tickets"] += 1
                byp = {}
                for s, ev, pl in parsed:
                    byp.setdefault((ev, pl), set()).add(stat_series[s])
                for k, ss in byp.items():
                    if len(ss) >= 2:
                        comb["same_player_multistat_groups"] += 1
                        pair_cnt[tuple(sorted(ss))] += 1
                        if d.get("stake") is not None or d.get("cost") is not None:
                            comb["groups_with_stake"] += 1
    except Exception as e:
        comb["error"] = str(e)
    comb["top_stat_sets"] = [{"stats": list(k), "n": int(v)} for k, v in pair_cnt.most_common(10)]

    audit = {
        "study": STUDY, "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "historical": hist_audit, "f3": f3_audit, "f3_coverage": f3_cov,
        "pbp": pbp_audit, "real_combo_scan": comb,
        "prereg_pairs": [f"{a}+{b}" for a, b in PREREG_PAIRS],
        "prep_elapsed_sec": round(time.time() - T0, 2),
    }
    json.dump(audit, open(WORK / "prep_audit.json", "w"), indent=1)
    json.dump(audit, open(IN / "prep_audit.json", "w"), indent=1)
    log(f"prep complete: {json.dumps({k: (v if k not in ('historical','f3','f3_coverage','pbp','real_combo_scan') else 'ok') for k,v in audit.items()})}")


if __name__ == "__main__":
    main()
