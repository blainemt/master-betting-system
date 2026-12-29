#!/usr/bin/env python3
"""Stage compact NBA inputs for the game-script simulator (read-only source reads)."""
import json, glob, os, re, sys, time, unicodedata
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
OUT = f"{ROOT}/research/game_sim/stage"
TMP = f"{ROOT}/research/game_sim/tmp"
os.makedirs(OUT, exist_ok=True)
os.makedirs(TMP, exist_ok=True)
ET = ZoneInfo("America/New_York")

def log(*a):
    print("[stage_nba]", *a, flush=True)

def norm_name(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", " ").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+", " ", s).strip()
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)

def parse_min(x):
    if x is None:
        return 0.0
    s = str(x).strip()
    if not s or s in ("nan", "None", "--"):
        return 0.0
    if ":" in s:
        p = s.split(":")
        try:
            return float(p[0]) + float(p[1]) / 60.0
        except Exception:
            return 0.0
    try:
        return float(s)
    except Exception:
        return 0.0

def split_made(x):
    s = str(x or "")
    if "-" in s:
        a, b = s.split("-")[:2]
        try:
            return float(a), float(b)
        except Exception:
            return np.nan, np.nan
    try:
        return float(s), np.nan
    except Exception:
        return np.nan, np.nan

def step_hist():
    log("loading player_q1 / features")
    q = pd.read_pickle(f"{ROOT}/data/nba_1q/player_q1.pkl")
    f = pd.read_pickle(f"{ROOT}/data/nba_1q/features.pkl")
    for c in ["game_id", "player_id"]:
        q[c] = q[c].astype(str)
        f[c] = f[c].astype(str)
    fcols = ["player_id", "game_id", "feature_max_date", "history_n", "starter_expected", "rest",
             "minutes_expected", "q1_minutes_expected", "team_pace_expected", "opp_pace_expected",
             "opp_points_allowed", "opp_rebounds_allowed", "points_full5", "points_full10",
             "points_q5", "points_q10", "points_share", "points_projection",
             "rebounds_full5", "rebounds_full10", "rebounds_q5", "rebounds_q10",
             "rebounds_share", "rebounds_projection"]
    q = q.drop(columns=[c for c in ["derived_points", "derived_rebounds"] if c in q.columns])
    qf = q.merge(f[[c for c in fcols if c in f.columns]], on=["player_id", "game_id"], how="left")
    qf["player_key"] = qf["player"].map(norm_name)
    qf["date"] = qf["date"].astype(str).str[:10]
    qf["season"] = np.where(qf["date"].str[5:7].astype(int) >= 10,
                            qf["date"].str[:4].astype(int).astype(str) + "-" + (qf["date"].str[:4].astype(int) + 1).astype(str).str[-2:],
                            (qf["date"].str[:4].astype(int) - 1).astype(str) + "-" + qf["date"].str[:4].astype(str).str[-2:])
    qf.to_parquet(f"{OUT}/nba_q1_player.parquet", index=False)
    log("nba_q1_player", qf.shape)

    # team-game totals from player_q1 (all players with full_points)
    g = qf.groupby(["game_id", "team"], as_index=False).agg(
        date=("date", "first"), opponent=("opponent", "first"), home=("home", "first"),
        team_pts=("full_points", "sum"), q1_team_pts=("points", "sum"),
        team_reb=("full_rebounds", "sum"), team_min=("full_minutes", "sum"),
        n_players=("player_id", "nunique"), n_starters=("starter", "sum"),
        team_pace=("team_pace", "mean"), opp_pace=("opp_pace", "mean"))
    # opponent totals
    opp = g.rename(columns={"team": "opponent", "opponent": "team", "team_pts": "opp_pts",
                            "q1_team_pts": "q1_opp_pts", "team_reb": "opp_reb",
                            "team_min": "opp_min", "n_players": "opp_n_players"})
    g = g.merge(opp[["game_id", "team", "opp_pts", "q1_opp_pts", "opp_reb", "opp_min", "opp_n_players"]],
                on=["game_id", "team"], how="left")
    g = g[(g["team_pts"].between(50, 190)) & (g["opp_pts"].notna()) & (g["n_players"] >= 8) & (g["opp_n_players"] >= 8)].copy()
    g["margin"] = g["team_pts"] - g["opp_pts"]
    g["q1_margin"] = g["q1_team_pts"] - g["q1_opp_pts"]
    g["date"] = g["date"].astype(str).str[:10]
    g["season"] = qf.drop_duplicates("game_id").set_index("game_id")["season"].reindex(g["game_id"]).values
    g.to_parquet(f"{OUT}/nba_hist_team_games.parquet", index=False)
    log("nba_hist_team_games", g.shape, "seasons", g.groupby("season").game_id.nunique().to_dict())

    # historical consensus_main legs (real-vig only; no translated_main_fair)
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'; SET threads=1;")
    con.execute(f"SET temp_directory='{TMP}/duck'")
    leg_cols = ["sport","season","date","gid","player_key","market","side","line","alt_dist","ask","fair",
                "hit","price_source","actual","f_mean","f_sd","f_min_mean","f_min_sd","f_pct_min24",
                "f_pct_min20","f_prior_over","f_rest_days","f_b2b","f_three_in_four","f_opp_b2b","f_pace",
                "f_dvp","f_p_pf36","f_blowout","f_blowout_rate","f_n_prior","f_alt_line","f_prior_miss"]
    sel = ",".join([c for c in leg_cols if c in con.execute("DESCRIBE SELECT * FROM read_parquet('%s')" % f"{ROOT}/research/runpod_gpu/payload/fs_parlay_legs.parquet").fetchdf()["column_name"].tolist()])
    con.execute(f"""COPY (SELECT {sel} FROM read_parquet('{ROOT}/research/runpod_gpu/payload/fs_parlay_legs.parquet')
                     WHERE sport='NBA' AND price_source='consensus_main')
                    TO '{OUT}/nba_hist_legs.parquet' (FORMAT PARQUET)""")
    # map team/opponent/home/position from q1 player on (gid, normalized name)
    qmap = qf[["game_id","player_key","team","opponent","home","position","starter"]].copy()
    qmap = qmap.groupby(["game_id","player_key"], as_index=False).agg(
        team=("team","first"), opponent=("opponent","first"), home=("home","max"),
        position=("position","first"), starter=("starter","max"))
    qmap.to_parquet(f"{OUT}/nba_q1_player_map.parquet", index=False)
    con.execute(f"""COPY (
        SELECT l.*, m.team, m.opponent, m.home, m.position, m.starter
        FROM read_parquet('{OUT}/nba_hist_legs.parquet') l
        LEFT JOIN read_parquet('{OUT}/nba_q1_player_map.parquet') m
          ON CAST(l.gid AS VARCHAR)=m.game_id AND lower(l.player_key)=m.player_key
    ) TO '{OUT}/nba_hist_legs2.parquet' (FORMAT PARQUET)""")
    os.replace(f"{OUT}/nba_hist_legs2.parquet", f"{OUT}/nba_hist_legs.parquet")
    cnt = con.execute(f"SELECT count(*) n, avg(CASE WHEN team IS NOT NULL THEN 1 ELSE 0 END) m FROM read_parquet('{OUT}/nba_hist_legs.parquet')").fetchdf().iloc[0].to_dict()
    log("nba_hist_legs", cnt)
    con.close()

def step_2627():
    log("parsing 2026-27 ESPN summaries")
    files = sorted(glob.glob(f"{ROOT}/data/raw/nba_v2/summary/*.json"))
    games, players, pbp_rows = [], [], []
    for i, fp in enumerate(files):
        try:
            d = json.load(open(fp))
        except Exception as e:
            log("bad json", fp, e); continue
        hdr = d.get("header", {})
        gid = str(hdr.get("id", os.path.basename(fp).replace(".json", "")))
        comps = hdr.get("competitions", [])
        if not comps:
            continue
        comp = comps[0]
        dt = comp.get("date", "")
        try:
            dtu = pd.Timestamp(dt)
            if dtu.tzinfo is None:
                dtu = dtu.tz_localize("UTC")
            date_et = dtu.tz_convert(ET).strftime("%Y-%m-%d")
            date_utc = dtu.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
        except Exception:
            date_et = str(dt)[:10]; date_utc = str(dt)
        status = comp.get("status", {}).get("type", {}).get("name", "")
        comps_teams = {}
        for c in comp.get("competitors", []):
            side = c.get("homeAway")
            abbr = c.get("team", {}).get("abbreviation", "")
            name = c.get("team", {}).get("displayName", "")
            tid = str(c.get("team", {}).get("id", ""))
            score = c.get("score")
            try: score = float(score)
            except Exception: score = np.nan
            ls = []
            for x in (c.get("linescores") or []):
                try: ls.append(float(x.get("displayValue")))
                except Exception: ls.append(np.nan)
            while len(ls) < 4: ls.append(np.nan)
            comps_teams[side] = (abbr, name, tid, score, ls)
        if "home" not in comps_teams or "away" not in comps_teams:
            continue
        h = comps_teams["home"]; a = comps_teams["away"]
        g = {"gid": gid, "date_utc": date_utc, "date_et": date_et, "status": status,
             "home": h[0], "away": a[0], "home_name": h[1], "away_name": a[1],
             "home_score": h[3], "away_score": a[3]}
        for k in range(4):
            g[f"q{k+1}_home"] = h[4][k]; g[f"q{k+1}_away"] = a[4][k]
        g["h1_home"] = np.nansum([h[4][0], h[4][1]]) if np.isfinite(h[4][0]) or np.isfinite(h[4][1]) else np.nan
        g["h1_away"] = np.nansum([a[4][0], a[4][1]]) if np.isfinite(a[4][0]) or np.isfinite(a[4][1]) else np.nan
        games.append(g)

        # boxscore
        box = d.get("boxscore", {})
        idmap = {}
        for pt in box.get("players", []):
            tinfo = pt.get("team", {})
            tid = str(tinfo.get("id", ""))
            side = None; team_abbr = None
            for sd, (ab, nm, ti, sc, ls) in comps_teams.items():
                if ti == tid:
                    side = sd; team_abbr = ab
            if side is None:
                team_abbr = tinfo.get("abbreviation", "")
                side = "home" if team_abbr == h[0] else "away"
            opp_abbr = a[0] if side == "home" else h[0]
            for st in pt.get("statistics", []):
                labels = st.get("labels", [])
                idx = {lab: j for j, lab in enumerate(labels)}
                for ath in st.get("athletes", []):
                    ainfo = ath.get("athlete", {})
                    pid = str(ainfo.get("id", ""))
                    pname = ainfo.get("displayName", "")
                    idmap[pid] = pname
                    stats = ath.get("stats", [])
                    def sv(lab):
                        j = idx.get(lab)
                        if j is None or j >= len(stats): return None
                        return stats[j]
                    tpm, tpa = split_made(sv("3PT"))
                    fgm, fga = split_made(sv("FG"))
                    ftm, fta = split_made(sv("FT"))
                    players.append({
                        "gid": gid, "date_et": date_et, "pid": pid, "name": pname,
                        "name_key": norm_name(pname), "team": team_abbr, "opponent": opp_abbr,
                        "home": int(side == "home"), "starter": int(bool(ath.get("starter"))),
                        "dnp": int(bool(ath.get("didNotPlay"))), "reason": ath.get("reason", ""),
                        "minutes": parse_min(sv("MIN")),
                        "pts": parse_min(sv("PTS")), "fgm": fgm, "fga": fga,
                        "tpm": tpm, "tpa": tpa, "ftm": ftm, "fta": fta,
                        "reb": parse_min(sv("REB")), "ast": parse_min(sv("AST")),
                        "tov": parse_min(sv("TO")), "stl": parse_min(sv("STL")),
                        "blk": parse_min(sv("BLK")), "oreb": parse_min(sv("OREB")),
                        "dreb": parse_min(sv("DREB")), "pf": parse_min(sv("PF")),
                        "plus_minus": parse_min(sv("+/-")),
                    })
        # PBP player Q1/H1 points/assists/rebounds
        acc = {}
        for p in d.get("plays", []):
            try:
                per = int(p.get("period", {}).get("number", 0))
            except Exception:
                continue
            if per not in (1, 2):
                continue
            parts = p.get("participants") or []
            txt = str(p.get("text", ""))
            if p.get("scoringPlay"):
                if not parts: continue
                pid = str(parts[0].get("athlete", {}).get("id", ""))
                if not pid: continue
                val = p.get("scoreValue")
                try: val = float(val)
                except Exception: val = 0.0
                k = (gid, pid)
                if k not in acc:
                    acc[k] = {"q1_pts":0.0,"h1_pts":0.0,"q1_ast":0.0,"h1_ast":0.0,"q1_reb":0.0,"h1_reb":0.0}
                acc[k]["h1_pts"] += val
                if per == 1: acc[k]["q1_pts"] += val
                if len(parts) > 1 and ("assist" in txt.lower()):
                    apid = str(parts[1].get("athlete", {}).get("id", ""))
                    if apid:
                        ka = (gid, apid)
                        if ka not in acc:
                            acc[ka] = {"q1_pts":0.0,"h1_pts":0.0,"q1_ast":0.0,"h1_ast":0.0,"q1_reb":0.0,"h1_reb":0.0}
                        acc[ka]["h1_ast"] += 1.0
                        if per == 1: acc[ka]["q1_ast"] += 1.0
            ttext = str(p.get("type", {}).get("text", ""))
            if "Rebound" in ttext and parts:
                pid = str(parts[0].get("athlete", {}).get("id", ""))
                if pid:
                    k = (gid, pid)
                    if k not in acc:
                        acc[k] = {"q1_pts":0.0,"h1_pts":0.0,"q1_ast":0.0,"h1_ast":0.0,"q1_reb":0.0,"h1_reb":0.0}
                    acc[k]["h1_reb"] += 1.0
                    if per == 1: acc[k]["q1_reb"] += 1.0
        for (ggid, pid), v in acc.items():
            v = dict(v); v["gid"] = ggid; v["pid"] = pid
            pbp_rows.append(v)
        if (i + 1) % 50 == 0:
            log("parsed", i + 1, "/", len(files))
    gdf = pd.DataFrame(games)
    pdf = pd.DataFrame(players)
    rdf = pd.DataFrame(pbp_rows)
    if len(rdf):
        rdf = rdf.merge(pdf[["gid","pid","name","name_key","team","opponent","home","starter","dnp","minutes"]], on=["gid","pid"], how="left")
    gdf.to_parquet(f"{OUT}/nba_2627_games.parquet", index=False)
    pdf.to_parquet(f"{OUT}/nba_2627_players.parquet", index=False)
    rdf.to_parquet(f"{OUT}/nba_2627_pbp_q1h1.parquet", index=False)
    log("nba_2627", gdf.shape, pdf.shape, rdf.shape, gdf.date_et.min(), gdf.date_et.max())

if __name__ == "__main__":
    t0 = time.time()
    step_hist()
    step_2627()
    log("done in", round(time.time() - t0, 1), "s")
