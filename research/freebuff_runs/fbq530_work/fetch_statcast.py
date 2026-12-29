#!/usr/bin/env python3
"""FBQ-530 data build: pull Baseball Savant Statcast daily pitch-level CSV for
2023, 2024, and 2025 (through 2025-08-16) and aggregate immediately into
compact game-level parquet tables. Raw pitch-level rows are discarded.

Research only; writes only under research/freebuff_runs/fbq530_work/.
"""
from __future__ import annotations
import io, os, sys, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests, pandas as pd, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = HERE
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (research; fbq530)"
URL = ("https://baseballsavant.mlb.com/statcast_search/csv?all=true&hfPT=&hfAB=&hfBBT=&hfPR=&hfZ=&stadium=&hfBBL=&hfNewZones="
       "&hfGT=R%7C&hfC=&hfSea={y}%7C&hfSit=&player_type=pitcher&hfOuts=&opponent=&pitcher_throws=&batter_stands=&hfSA="
       "&game_date_gt={d}&game_date_lt={d}&hfInfield=&team=&position=&hfOutfield=&hfRO=&home_road=&hfFlag=&hfPull=&metric_1=&hfInn="
       "&min_pitches=0&min_results=0&group_by=name&sort_col=pitches&player_event_sort=h_launch_speed&sort_order=desc&min_abs=0&type=details")
COLS = ["game_pk", "game_date", "home_team", "away_team", "inning_topbot", "batter", "pitcher",
        "events", "launch_speed", "launch_speed_angle", "type", "inning", "at_bat_number",
        "pitch_number"]


def fetch_day(day, y, tries=5):
    url = URL.format(y=y, d=day)
    for i in range(tries):
        try:
            r = S.get(url, timeout=120)
            if r.status_code == 200:
                return r.text
            if r.status_code in (429, 500, 502, 503):
                time.sleep(3 * (i + 1) + 1)
            else:
                time.sleep(2)
        except requests.RequestException:
            time.sleep(3 * (i + 1) + 1)
    return None


def agg_day(txt):
    if not txt or len(txt) < 200:
        return None, None, None
    try:
        df = pd.read_csv(io.StringIO(txt), usecols=lambda c: c in COLS, low_memory=False)
    except Exception:
        return None, None, None
    if df.empty:
        return None, None, None
    for c in ("game_pk", "batter", "pitcher", "inning", "at_bat_number", "pitch_number"):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if "launch_speed" in df.columns:
        df["launch_speed"] = pd.to_numeric(df["launch_speed"], errors="coerce")
    if "launch_speed_angle" in df.columns:
        df["launch_speed_angle"] = pd.to_numeric(df["launch_speed_angle"], errors="coerce")
    df = df.dropna(subset=["game_pk", "batter", "pitcher"])
    df["game_pk"] = df["game_pk"].astype(int)
    df["batter"] = df["batter"].astype(int)
    df["pitcher"] = df["pitcher"].astype(int)
    df["bat_team"] = np.where(df["inning_topbot"].eq("Top"), df["away_team"], df["home_team"])
    df["fld_team"] = np.where(df["inning_topbot"].eq("Top"), df["home_team"], df["away_team"])
    ls = df["launch_speed"] if "launch_speed" in df.columns else pd.Series(np.nan, index=df.index)
    lsa = df["launch_speed_angle"] if "launch_speed_angle" in df.columns else pd.Series(np.nan, index=df.index)
    df["is_barrel"] = (lsa == 6).astype("int8")
    df["is_hardhit"] = (ls >= 95.0).astype("int8")
    df["batted"] = ls.notna().astype("int8")
    ev = df["events"] if "events" in df.columns else pd.Series(pd.NA, index=df.index)
    ev = ev.where(ev.notna(), "").astype(str).str.lower()
    df["pa_end"] = ev.ne("").astype("int8")
    df["hit"] = ev.isin(["single", "double", "triple", "home_run"]).astype("int8")
    df["tb"] = np.select([ev.eq("single"), ev.eq("double"), ev.eq("triple"), ev.eq("home_run")],
                         [1, 2, 3, 4], default=0).astype("int8")
    df["hr"] = ev.eq("home_run").astype("int8")
    gb = df.groupby(["game_pk", "bat_team", "home_team", "away_team"], as_index=False).agg(
        pa=("pa_end", "sum"), hits=("hit", "sum"), tb=("tb", "sum"), hr=("hr", "sum"),
        barrels=("is_barrel", "sum"), hardhit=("is_hardhit", "sum"), batted=("batted", "sum"),
        pitches_seen=("game_pk", "size"))
    bb = df.groupby(["game_pk", "batter", "bat_team", "home_team", "away_team"], as_index=False).agg(
        pa=("pa_end", "sum"), hits=("hit", "sum"), tb=("tb", "sum"), hr=("hr", "sum"),
        barrels=("is_barrel", "sum"), hardhit=("is_hardhit", "sum"), batted=("batted", "sum"),
        pitches_seen=("game_pk", "size"))
    df["first_key"] = df["inning"].fillna(99) * 1e6 + df["at_bat_number"].fillna(0) * 1e3 + df["pitch_number"].fillna(0)
    gp = df.groupby(["game_pk", "pitcher", "fld_team", "home_team", "away_team"], as_index=False).agg(
        pitches=("game_pk", "size"), bf=("pa_end", "sum"), hits=("hit", "sum"), tb=("tb", "sum"),
        hr=("hr", "sum"), barrels=("is_barrel", "sum"), hardhit=("is_hardhit", "sum"),
        batted=("batted", "sum"), first_key=("first_key", "min"), last_inning=("inning", "max"))
    return gb, bb, gp


def work(day, y):
    txt = fetch_day(day, y)
    gb, bb, gp = agg_day(txt)
    return day, gb, bb, gp, (txt is None)


def run_season(y, start, end, workers=5):
    days = [start + dt.timedelta(days=i) for i in range((end - start).days + 1)]
    t0 = time.time()
    gbs, bbs, gps, failed = [], [], [], []
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {}
        for day in days:
            futs[ex.submit(work, day.isoformat(), y)] = day
            time.sleep(0.6)
        for fut in as_completed(futs):
            dstr, gb, bb, gp, fail = fut.result()
            done += 1
            if fail:
                failed.append(dstr)
            elif gb is not None:
                gbs.append(gb); bbs.append(bb); gps.append(gp)
            if done % 40 == 0:
                print(f"[{y}] {done}/{len(days)} days elapsed={time.time()-t0:.0f}s failed={len(failed)}", flush=True)
    if failed:
        print(f"[{y}] retry failed days: {len(failed)}", flush=True)
        for d in failed:
            dstr, gb, bb, gp, fail = work(d, y)
            if gb is not None:
                gbs.append(gb); bbs.append(bb); gps.append(gp)
            time.sleep(1.0)
    if gbs:
        pd.concat(gbs, ignore_index=True).to_parquet(os.path.join(OUT, f"sc_team_bat_{y}.parquet"), index=False)
        pd.concat(bbs, ignore_index=True).to_parquet(os.path.join(OUT, f"sc_batter_game_{y}.parquet"), index=False)
        pd.concat(gps, ignore_index=True).to_parquet(os.path.join(OUT, f"sc_pitcher_game_{y}.parquet"), index=False)
    print(f"[{y}] DONE days={len(days)} rows_bat={sum(len(x) for x in gbs)} failed={len(failed)} elapsed={time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    seasons = [(2023, dt.date(2023, 3, 15), dt.date(2023, 11, 15)),
               (2024, dt.date(2024, 3, 15), dt.date(2024, 11, 15)),
               (2025, dt.date(2025, 3, 15), dt.date(2025, 8, 16))]
    if len(sys.argv) > 1:
        seasons = [s for s in seasons if str(s[0]) in sys.argv[1:]]
    for y, a, b in seasons:
        run_season(y, a, b)
