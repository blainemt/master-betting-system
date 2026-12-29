#!/usr/bin/env python3
"""FBQ-717 prototype: causal absence/return/teammate features for NBA/NHL/NFL."""
from __future__ import annotations
import glob, json, math, os, re, time, unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
ET = ZoneInfo("America/New_York")
T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def norm_team(s):
    if not isinstance(s, str):
        return ""
    s = s.upper().strip()
    alias = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA", "WSH": "WAS", "LA": "LAL",
             "LV": "VGK", "TB": "TBL", "SJ": "SJS", "NJ": "NJD", "ANA": "ANA"}
    return alias.get(s, s)


# ---------------------------------------------------------------- NBA boxes
def parse_raw_nba_boxes():
    files = []
    for pat in ["data/raw/nba_v2/box/*.json", "data/raw/nba_box/*.json"]:
        files.extend(sorted(glob.glob(str(ROOT / pat))))
    seen = set()
    rows = []
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        raw = str(d.get("date", ""))
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is not None:
                dt = dt.astimezone(ET)
            date_et = dt.strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        for t in d.get("players", []) or []:
            team = norm_team((t.get("team") or {}).get("abbreviation", ""))
            if not team:
                continue
            st = (t.get("statistics") or [{}])[0]
            names = [str(x).upper() for x in (st.get("names") or [])]
            idx = {nm: i for i, nm in enumerate(names)}
            keys = [str(x).lower() for x in (st.get("keys") or [])]
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete", {}) or {}
                pid = str(ath.get("id", "") or "")
                nm = str(ath.get("displayName", "") or "")
                if not pid:
                    continue
                vals = a.get("stats", []) or []

                def gv(key):
                    i = idx.get(key)
                    if i is None and len(keys) == len(vals):
                        # keys use long names
                        short = {"minutes": "MIN", "points": "PTS", "rebounds": "REB", "assists": "AST",
                                 "turnovers": "TO", "steals": "STL", "blocks": "BLK",
                                 "offensiveRebounds": "OREB", "defensiveRebounds": "DREB"}.get(key)
                        i = idx.get(short) if short else None
                    if i is None or i >= len(vals):
                        return None
                    return vals[i]

                def num(key, default=np.nan):
                    v = gv(key)
                    if v in (None, "", "--"):
                        return default
                    try:
                        return float(str(v).split("-")[0]) if key in ("FG", "3PT", "FT") else float(v)
                    except Exception:
                        return default

                minutes = num("MIN", np.nan)
                dnp_flag = bool(a.get("didNotPlay", False))
                played = int((not dnp_flag) and np.isfinite(minutes) and minutes > 0)
                pos = ((ath.get("position") or {}).get("abbreviation") or "")
                rows.append({
                    "season": "2026-27", "gid": gid, "date": date_et, "team": team, "pid": pid,
                    "name": nm, "nn": norm_name(nm), "posg": pos, "starter": int(bool(a.get("starter", False))),
                    "dnp": int(not played), "played": played,
                    "min": minutes if played else 0.0,
                    "pts": num("PTS", 0.0) if played else 0.0,
                    "reb": num("REB", 0.0) if played else 0.0,
                    "ast": num("AST", 0.0) if played else 0.0,
                    "tpm": num("3PT", 0.0) if played else 0.0,
                    "fga": num("FG", 0.0) if played else 0.0,
                    "fta": num("FT", 0.0) if played else 0.0,
                    "oreb": num("OREB", 0.0) if played else 0.0,
                    "tov": num("TO", 0.0) if played else 0.0,
                    "fga_full": (gv("FG") or "") if played else "",
                })
                # fix fga/fta from made-attempted: recompute attempts
                if played:
                    fg = gv("FG")
                    ft = gv("FT")
                    try:
                        rows[-1]["fga"] = float(str(fg).split("-")[1]) if fg not in (None, "", "--") else 0.0
                    except Exception:
                        rows[-1]["fga"] = 0.0
                    try:
                        rows[-1]["fta"] = float(str(ft).split("-")[1]) if ft not in (None, "", "--") else 0.0
                    except Exception:
                        rows[-1]["fta"] = 0.0
                    rows[-1].pop("fga_full", None)
                else:
                    rows[-1].pop("fga_full", None)
    return pd.DataFrame(rows)


def load_nba_box_all():
    b = pd.read_pickle(HERE / "fbq491_work/box_all.pkl").copy()
    b = b.rename(columns={"season_label": "season", "date_et": "date"})
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["season"] = b["season"].astype(str)
    b["team"] = b["team"].map(norm_team)
    b["date"] = pd.to_datetime(b["date"]).dt.strftime("%Y-%m-%d")
    b["played"] = ((pd.to_numeric(b["dnp"], errors="coerce").fillna(0) == 0) &
                   (pd.to_numeric(b["min"], errors="coerce").fillna(0) > 0)).astype(int)
    b["name"] = b.get("name", "")
    if "nn" not in b.columns:
        b["nn"] = b.get("nk", pd.Series([""] * len(b)))
    b["nn"] = b["nn"].fillna(b["name"].map(norm_name))
    keep = ["season", "gid", "date", "team", "pid", "name", "nn", "posg", "starter", "dnp", "played",
            "min", "pts", "reb", "ast", "tpm", "fga", "fta", "oreb", "tov"]
    for c in keep:
        if c not in b.columns:
            b[c] = np.nan
    b = b[keep].copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "oreb", "tov", "starter"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b["dnp"] = pd.to_numeric(b["dnp"], errors="coerce").fillna(0).astype(int)
    b["played"] = pd.to_numeric(b["played"], errors="coerce").fillna(0).astype(int)
    return b


def build_nba_features():
    b = load_nba_box_all()
    existing_gids = set(b["gid"].unique())
    raw = parse_raw_nba_boxes()
    raw_new = raw[~raw["gid"].isin(existing_gids)].copy()
    log(f"NBA raw boxes: parsed={len(raw):,} raw_gids={raw['gid'].nunique()} appended_rows={len(raw_new):,} appended_gids={raw_new['gid'].nunique()}")
    cols = list(b.columns)
    for c in cols:
        if c not in raw_new.columns:
            raw_new[c] = np.nan
    pg_all = pd.concat([b, raw_new[cols]], ignore_index=True)
    pg_all = pg_all.drop_duplicates(["gid", "pid", "team"], keep="first").reset_index(drop=True)
    pg_all["date"] = pg_all["date"].astype(str).str[:10]
    # keep name/nn for 2026-27 (fallback)
    name_map = {}
    for r in pg_all[pg_all["nn"].notna() & (pg_all["nn"] != "")][["pid", "nn"]].drop_duplicates("pid").itertuples(index=False):
        name_map[str(r.pid)] = r.nn
    pg = pg_all[pg_all["played"] == 1].copy()
    pg["usg_raw"] = (pg["fga"] + 0.44 * pg["fta"] + pg["tov"] + pg["ast"]) / np.maximum(pg["min"], 1.0)
    tot = pg.groupby(["season", "gid", "team"])["usg_raw"].transform("sum")
    pg["usage"] = np.where(tot > 0, pg["usg_raw"] / tot, 0.0)
    con = duckdb.connect()
    con.register("pg_all", pg_all[["season", "gid", "date", "team", "pid", "played", "dnp"]])
    con.register("pgp", pg[["season", "gid", "date", "team", "pid", "min", "pts", "reb", "ast", "tpm",
                             "usage", "starter", "posg"]])
    f = _sql_features(con, sport="NBA")
    f["nn"] = f["pid"].astype(str).map(name_map).fillna("")
    return f, pg_all, name_map


# ---------------------------------------------------------------- generic sql feature engine
def _sql_features(con, sport):
    con.execute("""
    CREATE OR REPLACE TEMP VIEW tg AS
      SELECT DISTINCT season, team, gid, date FROM pg_all;
    CREATE OR REPLACE TEMP TABLE tg2 AS
      SELECT *, row_number() OVER (PARTITION BY season, team ORDER BY date, gid) AS tgi FROM tg;
    CREATE OR REPLACE TEMP TABLE p1 AS
      SELECT p.*, t.tgi
      FROM pgp p JOIN tg2 t USING (season, team, gid);
    """)
    if sport == "NBA":
        stat_cols = ["pts", "reb", "ast", "tpm"]
        wcol = "min"
    elif sport == "NHL":
        stat_cols = ["points", "sog"]
        wcol = "toi"
    else:
        stat_cols = ["rec", "rec_yds", "rush_yds"]
        wcol = "w"
    prior_aggs = ",\n".join(
        [f"avg({c}) OVER w10 AS prior_{c}_mean, stddev_samp({c}) OVER w10 AS prior_{c}_sd" for c in stat_cols]
    )
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE p2 AS
    SELECT *,
      lag(tgi) OVER w AS prev_tgi,
      lag(date) OVER w AS prev_date,
      lag({wcol}) OVER w AS last_w,
      lag(usage) OVER w AS last_usage,
      count(*) OVER w10 AS n_prior,
      avg({wcol}) OVER w10 AS prior_w_mean,
      avg(usage) OVER w10 AS prior_usage_mean,
      avg(usage) OVER w3 AS prior_usage3_mean,
      {prior_aggs}
    FROM p1
    WINDOW w AS (PARTITION BY season, pid, team ORDER BY date, gid),
           w10 AS (PARTITION BY season, pid, team ORDER BY date, gid ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING),
           w3 AS (PARTITION BY season, pid, team ORDER BY date, gid ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING)
    """)
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE p3 AS
    SELECT *,
      CASE WHEN prev_tgi IS NULL THEN 0 ELSE GREATEST(0, tgi - prev_tgi - 1) END AS missed_before,
      CASE WHEN prev_date IS NULL THEN NULL ELSE date_diff('day', CAST(prev_date AS DATE), CAST(date AS DATE)) END AS absence_days,
      CASE WHEN last_w IS NOT NULL AND prior_w_mean > 0 THEN last_w / prior_w_mean ELSE 1.0 END AS prev_w_ratio,
      CASE WHEN prior_w_mean > 0 THEN {wcol} / prior_w_mean ELSE 1.0 END AS cur_w_ratio,
      CASE WHEN prior_usage_mean IS NOT NULL THEN COALESCE(prior_usage3_mean, prior_usage_mean) - prior_usage_mean ELSE 0.0 END AS usage_boost_recent
    FROM p2
    """)
    con.execute("""
    CREATE OR REPLACE TEMP TABLE p4a AS
    SELECT *,
      SUM(CASE WHEN missed_before >= 3 THEN 1 ELSE 0 END) OVER (PARTITION BY season, pid, team ORDER BY date, gid ROWS UNBOUNDED PRECEDING) AS grp
    FROM p3
    """)
    # role definitions
    if sport == "NBA":
        rot_expr = "CASE WHEN n_prior >= 5 AND prior_w_mean >= 12 THEN 1 ELSE 0 END"
        star_expr = f"CASE WHEN {rot_expr} = 1 AND (prior_w_mean >= 24 OR prior_usage_mean >= 0.13) THEN 1 ELSE 0 END"
    elif sport == "NHL":
        rot_expr = "CASE WHEN n_prior >= 5 AND prior_w_mean >= 8 THEN 1 ELSE 0 END"
        star_expr = f"CASE WHEN {rot_expr} = 1 AND (prior_usage_mean >= 0.55 OR prior_w_mean >= 18.5) THEN 1 ELSE 0 END"
    else:
        rot_expr = "CASE WHEN n_prior >= 5 AND (prior_usage_mean >= 1.5 OR prior_w_mean >= 40) THEN 1 ELSE 0 END"
        star_expr = f"CASE WHEN {rot_expr} = 1 AND (prior_usage_mean >= 7.0 OR prior_w_mean >= 65) THEN 1 ELSE 0 END"
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE p4 AS
    SELECT *,
      CASE WHEN grp = 0 THEN 0 ELSE row_number() OVER (PARTITION BY season, pid, team, grp ORDER BY date, gid) END AS gsr,
      CASE WHEN grp = 0 THEN 0 ELSE MAX(CASE WHEN missed_before >= 3 THEN missed_before ELSE 0 END) OVER (PARTITION BY season, pid, team, grp) END AS ret_abs_games,
      CASE WHEN grp = 0 THEN 0.0 ELSE MAX(CASE WHEN missed_before >= 3 THEN COALESCE(absence_days, 0) ELSE 0 END) OVER (PARTITION BY season, pid, team, grp) END AS layoff_days_grp,
      lag(cur_w_ratio) OVER w AS prev_cur_w_ratio,
      {rot_expr} AS rotation,
      {star_expr} AS star
    FROM p4a
    WINDOW w AS (PARTITION BY season, pid, team ORDER BY date, gid)
    """)
    cols_stat = ", ".join([f"p.{c}, p.prior_{c}_mean, p.prior_{c}_sd" for c in stat_cols])
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE p5 AS
    SELECT p.*,
      CASE WHEN p.missed_before >= 1 THEN COALESCE(p.absence_days, 0)
           WHEN p.gsr BETWEEN 2 AND 5 AND p.grp > 0 THEN p.layoff_days_grp ELSE 0 END AS abs_days_eff,
      CASE WHEN p.gsr BETWEEN 2 AND 3 THEN LEAST(GREATEST(COALESCE(p.prev_cur_w_ratio, 1.0), 0.0), 2.0) - 1.0 ELSE 0.0 END AS prev_ret_ratio_dev,
      CASE WHEN p.gsr BETWEEN 1 AND 5 THEN p.ret_abs_games ELSE 0 END AS ret_abs_eff
    FROM p4 p
    """)
    con.execute("""
    CREATE OR REPLACE TEMP TABLE p6 AS
    SELECT *,
      CASE WHEN missed_before >= 1 THEN 1 ELSE 0 END AS first_back1,
      CASE WHEN missed_before BETWEEN 1 AND 2 THEN 1 ELSE 0 END AS first_back1_2,
      CASE WHEN missed_before >= 3 THEN 1 ELSE 0 END AS first_back3,
      CASE WHEN missed_before >= 5 THEN 1 ELSE 0 END AS first_back5,
      CASE WHEN missed_before >= 10 THEN 1 ELSE 0 END AS first_back10,
      CASE WHEN gsr = 1 THEN 1 ELSE 0 END AS gsr_g1,
      CASE WHEN gsr = 2 THEN 1 ELSE 0 END AS gsr_g2,
      CASE WHEN gsr = 3 THEN 1 ELSE 0 END AS gsr_g3,
      CASE WHEN gsr BETWEEN 1 AND 3 THEN 1 ELSE 0 END AS gsr_g1_3,
      CASE WHEN gsr BETWEEN 2 AND 3 THEN 1 ELSE 0 END AS gsr_g2_3,
      CASE WHEN gsr BETWEEN 4 AND 5 THEN 1 ELSE 0 END AS gsr_g4_5,
      CASE WHEN abs_days_eff >= 7 THEN 1 ELSE 0 END AS days_ge7,
      CASE WHEN abs_days_eff >= 14 THEN 1 ELSE 0 END AS days_ge14,
      CASE WHEN abs_days_eff >= 30 THEN 1 ELSE 0 END AS days_ge30,
      CASE WHEN prev_w_ratio < 0.85 THEN 1 ELSE 0 END AS low_min_ratio,
      CASE WHEN star = 1 AND gsr BETWEEN 1 AND 3 AND ret_abs_games >= 3 THEN 1 ELSE 0 END AS is_ret_star
    FROM p5
    """)
    con.execute("""
    CREATE OR REPLACE TEMP TABLE team_ret AS
    SELECT season, gid, team,
      SUM(is_ret_star) AS team_ret_star_n,
      COALESCE(MAX(CASE WHEN is_ret_star = 1 THEN ret_abs_games ELSE 0 END), 0) AS team_ret_star_abs_max
    FROM p6 GROUP BY 1,2,3
    """)
    con.execute("""
    CREATE OR REPLACE TEMP VIEW p7 AS
    SELECT p.*,
      COALESCE(t.team_ret_star_n, 0) AS team_ret_star_n,
      COALESCE(t.team_ret_star_abs_max, 0) AS team_ret_star_abs_max,
      CASE WHEN p.rotation = 1 AND p.gsr = 0 AND COALESCE(t.team_ret_star_n, 0) >= 1 THEN 1 ELSE 0 END AS is_tm_ret
    FROM p6 p LEFT JOIN team_ret t USING (season, gid, team)
    """)
    q = f"""
    SELECT season, gid, date, team, pid,
      {', '.join([f'MAX(CASE WHEN 1=1 THEN {c} END) AS actual_{c}' for c in stat_cols])},
      MAX({wcol}) AS actual_w, MAX(usage) AS usage_actual,
      MAX(n_prior) AS n_prior, MAX(prior_w_mean) AS prior_w_mean, MAX(prior_usage_mean) AS prior_usage_mean,
      MAX(usage_boost_recent) AS usage_boost_recent,
      MAX(prev_w_ratio) AS prev_min_ratio, MAX(cur_w_ratio) AS cur_w_ratio,
      MAX(prev_ret_ratio_dev) AS prev_ret_ratio_dev,
      MAX(first_back1) AS first_back1, MAX(first_back1_2) AS first_back1_2,
      MAX(first_back3) AS first_back3, MAX(first_back5) AS first_back5, MAX(first_back10) AS first_back10,
      MAX(missed_before) AS missed_before, MAX(absence_days) AS absence_days, MAX(abs_days_eff) AS abs_days_eff,
      MAX(ret_abs_games) AS ret_abs_raw, MAX(ret_abs_eff) AS ret_abs_games, MAX(gsr) AS gsr,
      MAX(gsr_g1) AS gsr_g1, MAX(gsr_g2) AS gsr_g2, MAX(gsr_g3) AS gsr_g3,
      MAX(gsr_g1_3) AS gsr_g1_3, MAX(gsr_g2_3) AS gsr_g2_3, MAX(gsr_g4_5) AS gsr_g4_5,
      MAX(days_ge7) AS days_ge7, MAX(days_ge14) AS days_ge14, MAX(days_ge30) AS days_ge30,
      MAX(low_min_ratio) AS low_min_ratio,
      MAX(rotation) AS rotation, MAX(star) AS star, MAX(is_ret_star) AS is_ret_star,
      MAX(team_ret_star_n) AS team_ret_star_n, MAX(team_ret_star_abs_max) AS team_ret_star_abs_max,
      MAX(is_tm_ret) AS is_tm_ret,
      {', '.join([f'MAX(prior_{c}_mean) AS prior_{c}_mean, MAX(prior_{c}_sd) AS prior_{c}_sd' for c in stat_cols])}
    FROM p7 GROUP BY 1,2,3,4,5
    """
    f = con.execute(q).fetchdf()
    # coach-proxy ramp conservatism (team causal expanding mean of cur_w_ratio in return ramp)
    f["cur_w_ratio"] = pd.to_numeric(f["cur_w_ratio"], errors="coerce").fillna(1.0)
    f["ramp_ratio"] = np.where((f["rotation"] == 1) & (f["gsr"].between(1, 3)) & (f["ret_abs_games"] >= 3),
                               np.clip(f["cur_w_ratio"].to_numpy(float), 0, 2), np.nan)
    gm = f.groupby(["season", "team", "gid", "date"], as_index=False).agg(
        rsum=("ramp_ratio", "sum"), rcnt=("ramp_ratio", "count"))
    league_ramp = float(np.nanmean(f["ramp_ratio"])) if f["ramp_ratio"].notna().any() else 1.0
    gm = gm.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    gb = gm.groupby("team", sort=False)
    gm["p_sum"] = gb["rsum"].cumsum().shift(1)
    gm["p_cnt"] = gb["rcnt"].cumsum().shift(1)
    K = 20.0
    gm["coach_ramp_cons"] = (gm["p_sum"].fillna(0) + K * league_ramp) / (gm["p_cnt"].fillna(0) + K)
    f = f.merge(gm[["season", "team", "gid", "coach_ramp_cons"]], on=["season", "team", "gid"], how="left")
    f["coach_ramp_cons"] = f["coach_ramp_cons"].fillna(league_ramp)
    f["gid"] = f["gid"].astype(str)
    f["pid"] = f["pid"].astype(str)
    f["season"] = f["season"].astype(str)
    f["team"] = f["team"].astype(str)
    f["date"] = f["date"].astype(str)
    log(f"features {sport}: rows={len(f):,} games={f['gid'].nunique()} seasons={f['season'].value_counts().sort_index().to_dict()} "
        f"fb3={int(f['first_back3'].sum())} gsr13={int(f['gsr_g1_3'].sum())} tmret={int(f['is_tm_ret'].sum())} "
        f"retstar={int(f['is_ret_star'].sum())} vsrd={float(f['ramp_ratio'].notna().mean()):.4f} league_ramp={league_ramp:.4f}")
    return f


# ---------------------------------------------------------------- NHL
def parse_raw_nhl_boxes():
    files = sorted(glob.glob(str(ROOT / "data/raw/nhl_box/*.json")))
    rows = []
    seen = set()
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        gd = str(d.get("gameDate", ""))[:10]
        # ET date guarded by startTimeUTC -> America/New_York
        try:
            st = datetime.fromisoformat(str(d.get("startTimeUTC", "")).replace("Z", "+00:00"))
            date_et = st.astimezone(ET).strftime("%Y-%m-%d") if st.tzinfo else gd
        except Exception:
            date_et = gd
        pbg = d.get("playerByGameStats", {}) or {}
        for side_key in ("awayTeam", "homeTeam"):
            side = pbg.get(side_key, {}) or {}
            team = None
            if side_key == "awayTeam":
                team = norm_team((d.get("awayTeam") or {}).get("abbrev", ""))
            else:
                team = norm_team((d.get("homeTeam") or {}).get("abbrev", ""))
            if not team:
                continue
            for grp in ("forwards", "defense", "goalies"):
                for pl in side.get(grp, []) or []:
                    pid = str(pl.get("playerId", "") or "")
                    if not pid:
                        continue
                    nm = ((pl.get("name") or {}).get("default") or "")
                    toi_s = str(pl.get("toi", "0:00"))
                    try:
                        mm, ss = toi_s.split(":")[:2]
                        toi = float(mm) + float(ss) / 60.0
                    except Exception:
                        toi = 0.0
                    played = int(toi > 0)
                    rows.append({
                        "season": "2026-27", "gid": gid, "date": date_et, "team": team, "pid": pid,
                        "short_name": nm, "played": played, "toi": toi,
                        "y_points": float(pl.get("points") or 0.0),
                        "y_goals": float(pl.get("goals") or 0.0),
                        "y_assists": float(pl.get("assists") or 0.0),
                        "y_sog": float(pl.get("sog") or 0.0),
                        "shifts": float(pl.get("shifts") or 0.0),
                        "pp_toi": np.nan, "pp_share": np.nan,
                    })
    return pd.DataFrame(rows)


def build_nhl_features():
    con = duckdb.connect()
    d = con.execute("""
      SELECT season, gid, team, pid, date, cur_toi AS toi, y_points, y_goals, y_assists, y_sog, cur_pp_toi AS pp_toi, pp_share
      FROM read_parquet(?)
    """, [str(HERE / "fs_nhl_dataset.parquet")]).fetchdf()
    d["season"] = d["season"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["team"] = d["team"].map(norm_team)
    d["date"] = d["date"].astype(str).str[:10]
    d["pid"] = d["pid"].astype(str)
    d["played"] = (pd.to_numeric(d["toi"], errors="coerce").fillna(0) > 0).astype(int)
    raw = parse_raw_nhl_boxes()
    existing_gids = set(d["gid"].unique())
    raw_new = raw[~raw["gid"].isin(existing_gids)].copy()
    for c in d.columns:
        if c not in raw_new.columns:
            raw_new[c] = np.nan
    pg_all = pd.concat([d, raw_new[list(d.columns)]], ignore_index=True)
    pg_all["played"] = (pd.to_numeric(pg_all["toi"], errors="coerce").fillna(0) > 0).astype(int)
    both = pg_all[pg_all["played"] == 1].copy()
    log(f"NHL raw boxes: parsed={len(raw):,} gids={raw['gid'].nunique()} appended={len(raw_new):,} rows/{raw_new['gid'].nunique()} gids")
    both["usage"] = pd.to_numeric(both["y_points"], errors="coerce").fillna(0.0)
    # pg_all used for schedule needs all team rows; use distinct team-game from played rows + raw all teams
    sched = both[["season", "gid", "date", "team", "pid", "played"]].copy()
    con2 = duckdb.connect()
    con2.register("pg_all", sched)
    both2 = both.copy()
    both2["points"] = pd.to_numeric(both2["y_points"], errors="coerce").fillna(0.0)
    both2["sog"] = pd.to_numeric(both2["y_sog"], errors="coerce").fillna(0.0)
    con2.register("pgp", both2[["season", "gid", "date", "team", "pid", "toi", "points", "sog", "usage"]])
    f = _sql_features(con2, sport="NHL")
    return f, pg_all


# ---------------------------------------------------------------- NFL
def build_nfl_features():
    con = duckdb.connect()
    d = con.execute("""
      SELECT season, gid, team, pid, player_name, date, week,
             COALESCE(targets,0) AS targets, COALESCE(carries,0) AS carries,
             COALESCE(receptions,0) AS rec, COALESCE(receiving_yards,0) AS rec_yds,
             COALESCE(rushing_yards,0) AS rush_yds, COALESCE(snap_pct,0)*100.0 AS snap_pct100,
             COALESCE(offense_snaps,0) AS offense_snaps, position
      FROM read_parquet(?)
      WHERE season IN (2023, 2024, 2025)
    """, [str(HERE / "fs_nfl_dataset.parquet")]).fetchdf()
    d["season"] = d["season"].astype(int).map(lambda s: f"{s}-{str(s+1)[-2:]}")
    d["gid"] = d["gid"].astype(str)
    d["team"] = d["team"].map(norm_team)
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    d["pid"] = d["pid"].astype(str)
    d["nn"] = d["player_name"].map(norm_name)
    d["played"] = 1
    d["w"] = pd.to_numeric(d["snap_pct100"], errors="coerce").fillna(0.0)
    d["usage"] = pd.to_numeric(d["targets"], errors="coerce").fillna(0) + pd.to_numeric(d["carries"], errors="coerce").fillna(0)
    d = d.drop_duplicates(["gid", "pid"], keep="first")
    pg_all = d[["season", "gid", "date", "team", "pid", "played"]].copy()
    con2 = duckdb.connect()
    con2.register("pg_all", pg_all)
    con2.register("pgp", d[["season", "gid", "date", "team", "pid", "w", "usage", "rec", "rec_yds", "rush_yds", "snap_pct100", "targets", "carries"]])
    f = _sql_features(con2, sport="NFL")
    f = f.merge(d[["gid", "pid", "nn", "team", "targets", "carries", "snap_pct100"]].drop_duplicates(["gid", "pid"]),
                on=["gid", "pid"], how="left", suffixes=("", "_d"))
    return f, pg_all


if __name__ == "__main__":
    fn, _, _ = build_nba_features()
    log("NBA sample cols: " + ", ".join(fn.columns[:25]))
    log(str(fn[["season", "gid", "date", "pid", "gsr", "first_back3", "gsr_g1_3", "actual_w", "prev_min_ratio",
               "prev_ret_ratio_dev", "low_min_ratio", "is_tm_ret", "is_ret_star", "coach_ramp_cons"]].head(3).to_string()))
    fh, _ = build_nhl_features()
    log("NHL sample cols: " + ", ".join(fh.columns[:25]))
    ff, _ = build_nfl_features()
    log("NFL sample cols: " + ", ".join(ff.columns[:25]))
    log("done")
