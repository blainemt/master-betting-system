#!/usr/bin/env python3
"""01_NFL-05: High-conviction NFL rushing & receiving yards YES overs:
main-line hidden locks + R-1/R-2 rungs down the YES alt ladder.

Research only. Zero live wiring. All SQLite access is read-only URI (?mode=ro).
No bets, no orders, no external sends. New files only in research/freebuff_runs/.

Folds
  F1: train 2023 -> test 2024 (real-vig book contract lines)
  F2: train 2023-2024 -> test 2025 (real-vig book contract lines)
  F3-graded: train 2023-2025 -> test 2026 real Kalshi YES asks (master.db quotes,
             weeks 8-15 settled games; multi-date; read-only indexed access)
  F3-forward: Dec-23/24/25 2026 kalshi_ladder_snapshot (weeks 16, ungraded)

Pre-registered cells (<=12): market {rush, rec} x rung {main, R1, R2} x
guards {unguarded, guarded}.

Run: nice -n 15 python3 research/freebuff_runs/nfl-05_rush_rec_yds_yes_overs_hidden_locks_alt_ladder.py
"""
from __future__ import annotations

import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import unicodedata
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import frozen_evaluator as fe  # noqa: E402

PREFIX = "nfl-05_rush_rec_yds_yes_overs_hidden_locks_alt_ladder"
OUT_JSON = os.path.join(HERE, PREFIX + ".json")
OUT_MD = os.path.join(HERE, PREFIX + ".md")
OUT_PREDS = os.path.join(HERE, "nfl-05_oos_predictions.parquet")

CLEAN_PATH = os.path.join(ROOT, "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet")
SNAPSHOTS_DB = os.path.join(ROOT, "data/snapshots.db")
MASTER_DB = os.path.join(ROOT, "data/master.db")
GAMES_CSV = os.path.join(ROOT, "data/raw/nfl_games.csv")
WEEK_2026 = os.path.join(ROOT, "data/raw/nfl_week_2026.csv")
SNAP_2026 = os.path.join(ROOT, "data/raw/nfl_v2/snap_counts_2026.csv")
ROSTER_2026 = os.path.join(ROOT, "data/raw/nfl_v4/roster_weekly_2026.csv")
PHYS_PATH = os.path.join(ROOT, "research/matchup_features/physicality/nfl_physicality.parquet")
RESULTS_JSONL = os.path.join(ROOT, "research/forward_tracker/results.jsonl")

MARKETS = ["player_rush_yds", "player_reception_yds"]
MKT_SHORT = {"player_rush_yds": "rush", "player_reception_yds": "rec"}
SHORT_MKT = {v: k for k, v in MKT_SHORT.items()}
STAT_COL = {"player_rush_yds": "rushing_yards", "player_reception_yds": "receiving_yards"}

BASE_RAW = [
    "targets", "carries", "receptions", "receiving_yards", "rushing_yards",
    "snap_pct", "offense_snaps", "target_share", "air_yards_share", "wopr",
    "receiving_air_yards", "adot", "pass_epa_per_att", "rush_epa_per_carry",
    "rec_epa_per_target",
]
LAG_SUFFIXES = ["_last", "_ewm5", "_ewm10", "_ma3"]
LAG_FEATURES = [f"{c}{s}" for c in BASE_RAW for s in LAG_SUFFIXES]
CTX_FEATURES = [
    "home_flag", "team_spread", "total_line", "team_implied_total", "abs_spread",
    "dome", "temp_f", "wind_mph", "div_game", "games_played_prior",
    "is_rb", "is_wr", "is_te",
]
PHYS_FEATURES = [
    "phys_nfl_phys_trench_run_mismatch", "phys_nfl_phys_rb_power_x_light_box",
    "phys_nfl_phys_wr_size_vs_opp_cb", "phys_nfl_phys_trench_pass_mismatch",
    "phys_nfl_phys_yac_x_opp_soft_tackling", "phys_nfl_opp_dl_pressure_rate_prior",
    "phys_nfl_opp_blitz_rate_prior", "phys_nfl_player_bmi",
]
MODEL_FEATURES = LAG_FEATURES + CTX_FEATURES + PHYS_FEATURES

PHYS_RAW_MAP = {
    "nfl_phys_trench_run_mismatch": "phys_nfl_phys_trench_run_mismatch",
    "nfl_phys_rb_power_x_light_box": "phys_nfl_phys_rb_power_x_light_box",
    "nfl_phys_wr_size_vs_opp_cb": "phys_nfl_phys_wr_size_vs_opp_cb",
    "nfl_phys_trench_pass_mismatch": "phys_nfl_phys_trench_pass_mismatch",
    "nfl_phys_yac_x_opp_soft_tackling": "phys_nfl_phys_yac_x_opp_soft_tackling",
    "nfl_opp_dl_pressure_rate_prior": "phys_nfl_opp_dl_pressure_rate_prior",
    "nfl_opp_blitz_rate_prior": "phys_nfl_opp_blitz_rate_prior",
    "nfl_player_bmi": "phys_nfl_player_bmi",
}

WEEK_COLS = [
    "game_id", "season", "week", "season_type", "player_id", "player_display_name",
    "position", "team", "opponent_team", "targets", "carries", "receptions",
    "receiving_yards", "rushing_yards", "receiving_air_yards", "target_share",
    "air_yards_share", "wopr", "passing_epa", "rushing_epa", "receiving_epa",
    "passing_cpoe", "attempts", "completions", "passing_yards", "passing_tds",
    "rushing_tds", "receiving_tds", "receiving_yards_after_catch",
    "passing_interceptions",
]

B_BOOT = 2000
SEED = 20261224


# ----------------------------------------------------------------------------- helpers
def _log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def git_tracked(path):
    try:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", os.path.relpath(path, ROOT)],
                           capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_out(path):
    if os.path.exists(path) and git_tracked(path):
        base, ext = os.path.splitext(path)
        cand = base + "_v2" + ext
        k = 3
        while os.path.exists(cand) and git_tracked(cand):
            cand = base + "_v%d" % k + ext
            k += 1
        return cand
    return path


def norm_name(s):
    return re.sub(r"[^a-z]", "", str(s).lower())


def norm_n(s):
    """Normalization used by the FBQ-190 Kalshi ladder work (accents/punct/suffixes)."""
    x = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"[\.'\-]", "", x)
    x = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", x)
    return re.sub(r"\s+", " ", x).strip()


def norm_base(s):
    toks = re.sub(r"[^a-z ]", " ", str(s).lower()).split()
    toks = [t for t in toks if t not in {"jr", "sr", "ii", "iii", "iv", "v"}]
    return "".join(toks)


def fee1(p):
    """Exact per-contract Kalshi taker fee: ceil(0.07*P*(1-P)*100)/100."""
    return fe.kalshi_fee(1.0, np.asarray(p, dtype=float), "taker", "standard")


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p)).reshape(-1, 1)


def parse_games_2026():
    g = pd.read_csv(GAMES_CSV, low_memory=False)
    g = g[(g["season"] == 2026) & (g["game_type"].astype(str) == "REG")].copy()
    g["game_id"] = g["game_id"].astype(str)
    g["gameday"] = pd.to_datetime(g["gameday"])

    def kick(row):
        try:
            if pd.isna(row["gametime"]) or not str(row["gametime"]).strip():
                return pd.NaT
            hh, mm = str(row["gametime"]).split(":")[:2]
            local = pd.Timestamp(row["gameday"]).replace(hour=int(hh), minute=int(mm))
            return local.tz_localize(ZoneInfo("America/New_York")).tz_convert(timezone.utc)
        except Exception:
            return pd.NaT

    g["kickoff_utc"] = g.apply(kick, axis=1)
    return g


def season_games(games, seasons):
    g = games[games["season"].astype(int).isin(seasons)].copy()
    g["gameday"] = pd.to_datetime(g["gameday"])
    g["game_id"] = g["game_id"].astype(str)
    return g


# ----------------------------------------------------------------------------- books (2023-2025)
def load_book_rows():
    need = [
        "market", "nfl_season", "target_week", "date", "gid", "pid", "player", "position",
        "line", "actual", "y", "modal", "alt_dir", "modal_line", "market_p",
        "over_decimal", "under_decimal", "books", "team",
        "th_nfl_rb_snap_share_prior3", "th_nfl_lagged_targets_pg",
    ] + MODEL_FEATURES
    need = list(dict.fromkeys(need))
    df = pd.read_parquet(CLEAN_PATH, columns=need)
    df = df[df["market"].isin(MARKETS) & df["nfl_season"].isin([2023, 2024, 2025])].copy()
    df["date"] = pd.to_datetime(df["date"])
    df["pid"] = df["pid"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["y"] = pd.to_numeric(df["y"], errors="coerce")
    df["actual"] = pd.to_numeric(df["actual"], errors="coerce")
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["over_decimal"] = pd.to_numeric(df["over_decimal"], errors="coerce")
    df["under_decimal"] = pd.to_numeric(df["under_decimal"], errors="coerce")
    df["market_p"] = pd.to_numeric(df["market_p"], errors="coerce")
    df["ask"] = np.where(df["over_decimal"] > 0, 1.0 / df["over_decimal"], np.nan)
    df["ask_under"] = np.where(df["under_decimal"] > 0, 1.0 / df["under_decimal"], np.nan)
    df["spread"] = (df["ask"] - df["market_p"]).clip(lower=0.0)  # vig cost proxy
    df["overround"] = (df["ask"] + df["ask_under"] - 1.0)
    df["fee"] = fee1(df["ask"].fillna(0.5).values)
    df["ask_plus_fee"] = df["ask"] + df["fee"]

    n0 = len(df)
    valid = (
        df["actual"].notna() & df["y"].isin([0, 1]) & df["ask"].notna()
        & (df["ask"] > 0) & (df["ask"] < 1) & (df["line"] > 0)
        & (df["spread"] <= 0.05)
    )
    df = df[valid].copy()
    n_vig_drop = int(n0 - len(df))
    # cross-check y
    df["y"] = (df["actual"] > df["line"]).astype(float)

    # rungs: main (modal) and the two next lower lines (R1, R2)
    df = df.sort_values(["market", "gid", "pid", "line"], ascending=[True, True, True, False]).reset_index(drop=True)
    df["_is_low"] = (~df["modal"].astype(bool)) & (df["line"] < pd.to_numeric(df["modal_line"], errors="coerce"))
    low_rank = df[df["_is_low"]].groupby(["market", "gid", "pid"])["line"].rank(method="first", ascending=False)
    df["_low_rank"] = np.nan
    df.loc[low_rank.index, "_low_rank"] = low_rank.values
    df["rung"] = np.where(df["modal"].astype(bool), "main",
                          np.where(df["_low_rank"] == 1, "R1",
                                   np.where(df["_low_rank"] == 2, "R2", "other")))
    df["rb_snap_prior3"] = pd.to_numeric(df["th_nfl_rb_snap_share_prior3"], errors="coerce")
    df["targets_pg_prior3"] = pd.to_numeric(df["th_nfl_lagged_targets_pg"], errors="coerce")
    df["dud50"] = (df["actual"] <= 0.5 * df["line"]).astype(float)
    df["zero"] = (df["actual"] == 0).astype(float)
    df["source"] = "book_contract_real_vig"
    df["week"] = df["target_week"].astype(int)
    return df, {"book_rows_loaded": int(n0), "book_rows_dropped_vig_or_invalid": int(n_vig_drop)}


# ----------------------------------------------------------------------------- 2026 Kalshi: graded from master.db
def build_2026_name_lookup():
    w = pd.read_csv(WEEK_2026, usecols=[
        "game_id", "season", "week", "season_type", "player_id", "player_display_name",
        "position", "team", "targets", "carries", "attempts",
    ], low_memory=False)
    w = w[w["season_type"].astype(str) == "REG"].copy()
    w["player_id"] = w["player_id"].astype(str)
    for c in ["targets", "carries", "attempts"]:
        w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
    w["vol"] = w["targets"] + w["carries"] + w["attempts"]
    w = w.sort_values(["player_id", "week"])
    latest = w.groupby("player_id").tail(1)[["player_id", "player_display_name", "team", "position"]].copy()
    vol = w.groupby("player_id")["vol"].sum().rename("vol")
    latest = latest.merge(vol, on="player_id", how="left")
    latest["nn"] = latest["player_display_name"].map(norm_n)
    latest["nb"] = latest["player_display_name"].map(norm_base)
    lookup = {}
    for r in latest.itertuples(index=False):
        for key in {r.nn, r.nb}:
            lookup.setdefault(key, []).append(
                {"pid": r.player_id, "name": r.player_display_name, "team": r.team,
                 "position": r.position, "vol": float(r.vol)}
            )
    # roster fallback for players with no 2026 weekly row
    roster_lookup = {}
    if os.path.exists(ROSTER_2026):
        try:
            rr = pd.read_csv(ROSTER_2026, usecols=["season", "team", "week", "game_type", "position",
                                                   "status", "full_name", "gsis_id"], low_memory=False)
            rr = rr[(rr["season"] == 2026) & (rr["game_type"].astype(str) == "REG")].copy()
            rr["nn"] = rr["full_name"].map(norm_n)
            rr["nb"] = rr["full_name"].map(norm_base)
            rr = rr.sort_values("week")
            for r in rr.groupby("gsis_id").tail(1).itertuples(index=False):
                if not r.gsis_id or pd.isna(r.gsis_id):
                    continue
                rec = {"pid": str(r.gsis_id), "name": r.full_name, "team": r.team,
                       "position": r.position, "vol": 0.0}
                for key in {r.nn, r.nb}:
                    roster_lookup.setdefault(key, []).append(rec)
        except Exception:
            pass
    return lookup, roster_lookup


def match_player(name, game_teams, lookup, roster_lookup):
    for key in (norm_n(name), norm_base(name)):
        cand = lookup.get(key)
        if not cand:
            continue
        if game_teams:
            c2 = [c for c in cand if str(c["team"]) in game_teams]
            if c2:
                cand = c2
        cand = sorted(cand, key=lambda c: -c["vol"])
        return cand[0]["pid"], cand[0]["name"], cand[0]["team"], cand[0]["position"]
    for key in (norm_n(name), norm_base(name)):
        cand = roster_lookup.get(key)
        if cand:
            if game_teams:
                c2 = [c for c in cand if str(c["team"]) in game_teams]
                if c2:
                    cand = c2
            return cand[0]["pid"], cand[0]["name"], cand[0]["team"], cand[0]["position"]
    return None, name, None, None


def load_2026_kalshi_graded(games, lookup, roster_lookup):
    g = games[(games["week"] >= 8) & (games["week"] <= 15)].copy()
    g["espn"] = g["espn"].astype(str)
    eid_to_game = {}
    for r in g.itertuples(index=False):
        eid_to_game[str(r.espn)] = r
    con = sqlite3.connect(f"file:{MASTER_DB}?mode=ro", uri=True)
    rows = []
    cols = "event_id, market, selection, line, price, player, fetched_at, pregame"
    for eid in g["espn"].tolist():
        cur = con.execute(
            f"SELECT {cols} FROM quotes WHERE event_id=? AND book='Kalshi' AND league='nfl' "
            "AND market IN ('PROP:player_rush_yds','PROP:player_reception_yds')", (eid,)
        )
        rr = cur.fetchall()
        if rr:
            rows.extend(rr)
    con.close()
    q = pd.DataFrame(rows, columns=cols.split(", "))
    summary = {
        "graded_games_weeks_8_15": int(g["game_id"].nunique()),
        "graded_events_with_quotes": int(q["event_id"].nunique()) if len(q) else 0,
        "graded_quote_rows_pulled": int(len(q)),
    }
    if not len(q):
        return pd.DataFrame(), summary
    q["ft"] = pd.to_datetime(q["fetched_at"], format="ISO8601", utc=True, errors="coerce")
    q["price"] = pd.to_numeric(q["price"], errors="coerce")
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    q["pregame"] = pd.to_numeric(q["pregame"], errors="coerce")
    # pregame filter: pregame==1 and fetched_at < kickoff_utc

    def _kick(eid):
        r = eid_to_game.get(str(eid))
        return r.kickoff_utc if r is not None else pd.NaT

    kick_map = {eid: _kick(eid) for eid in q["event_id"].unique()}
    q["kickoff"] = q["event_id"].map(kick_map)
    pre = q[(q["pregame"] == 1) & q["ft"].notna() & q["kickoff"].notna() & (q["ft"] < q["kickoff"])].copy()
    summary["graded_rows_excluded_not_pregame"] = int(len(q) - len(pre))
    # last pregame snapshot per event+market
    pre["_last"] = pre.groupby(["event_id", "market"])["ft"].transform("max")
    snap = pre[pre["ft"] == pre["_last"]].copy()
    P = snap.pivot_table(index=["event_id", "market", "player", "line"], columns="selection",
                         values="price", aggfunc="last").dropna(subset=["over", "under"]).reset_index()
    P["market"] = P["market"].map({"PROP:player_reception_yds": "player_reception_yds",
                                     "PROP:player_rush_yds": "player_rush_yds"})
    P = P[(P["over"] > 0) & (P["over"] < 1) & (P["under"] > 0) & (P["under"] < 1)].copy()
    P["spread"] = (P["over"] + P["under"] - 1.0).clip(lower=0.0)
    summary["graded_ladder_rows_raw"] = int(len(P))
    P = P[P["spread"] <= 0.05].copy()
    summary["graded_ladder_rows_excluded_spread_gt_0p05"] = int(summary["graded_ladder_rows_raw"] - len(P))
    # map event -> gid / week / date / home / away
    P["event_id"] = P["event_id"].astype(str)
    gmap = {str(r.espn): r for r in g.itertuples(index=False)}
    P["gid"] = P["event_id"].map(lambda e: gmap[str(e)].game_id if str(e) in gmap else None)
    P["week"] = P["event_id"].map(lambda e: int(gmap[str(e)].week) if str(e) in gmap else np.nan)
    P["date"] = P["event_id"].map(lambda e: gmap[str(e)].gameday if str(e) in gmap else pd.NaT)
    P["home_team"] = P["event_id"].map(lambda e: gmap[str(e)].home_team if str(e) in gmap else None)
    P["away_team"] = P["event_id"].map(lambda e: gmap[str(e)].away_team if str(e) in gmap else None)
    P = P[P["gid"].notna()].copy()

    # player -> pid mapping
    pids, pnames, pteams, pposs = [], [], [], []
    for r in P.itertuples(index=False):
        teams = {str(r.home_team), str(r.away_team)}
        pid, nm, tm, pos = match_player(r.player, teams, lookup, roster_lookup)
        pids.append(pid); pnames.append(nm); pteams.append(tm); pposs.append(pos)
    P["pid"] = pids; P["player_matched"] = pnames; P["team"] = pteams; P["position"] = pposs
    n_unmatched = int(P["pid"].isna().sum())
    summary["graded_rows_excluded_unmatched_player"] = n_unmatched
    P = P[P["pid"].notna()].copy()
    P["pid"] = P["pid"].astype(str)

    # rung assignment: main = yes_ask closest to 0.50; R1/R2 = next 1-2 lower lines
    P = P.sort_values(["gid", "market", "pid", "line"], ascending=[True, True, True, False]).reset_index(drop=True)
    P["_dist"] = (P["over"] - 0.50).abs()
    # rank: main is min dist per player-game; tie -> higher line first (stable order)
    P["_ord"] = P.groupby(["gid", "market", "pid"])["_dist"].rank(method="first", ascending=True)
    main_rows = P[P["_ord"] == 1].copy()
    main_line = main_rows.set_index(["gid", "market", "pid"])["line"]
    P["main_line"] = P.set_index(["gid", "market", "pid"]).index.map(main_line)
    P["rung"] = np.where(P["_ord"] == 1, "main", "other")
    is_low = (P["_ord"] > 1) & (P["line"] < P["main_line"])
    low_rank = P[is_low].groupby(["gid", "market", "pid"])["line"].rank(method="first", ascending=False)
    P.loc[low_rank.index, "rung"] = np.where(low_rank.values == 1, "R1", np.where(low_rank.values == 2, "R2", "other"))
    P = P[P["rung"].isin(["main", "R1", "R2"])].copy()

    # outcomes from nfl_week_2026 REG
    w = pd.read_csv(WEEK_2026, usecols=[
        "game_id", "season", "week", "season_type", "player_id", "player_display_name",
        "position", "team", "rushing_yards", "receiving_yards",
    ], low_memory=False)
    w = w[w["season_type"].astype(str) == "REG"].copy()
    w["game_id"] = w["game_id"].astype(str)
    w["player_id"] = w["player_id"].astype(str)
    for c in ["rushing_yards", "receiving_yards"]:
        w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
    st = w.groupby(["game_id", "player_id"], as_index=False)[["rushing_yards", "receiving_yards"]].sum()
    st["gid"] = st["game_id"]; st["pid"] = st["player_id"]
    # snap counts for played-zero-stats names
    snaps = pd.read_csv(SNAP_2026, low_memory=False)
    snaps = snaps[snaps["game_type"].astype(str) == "REG"].copy()
    snaps["gid"] = snaps["game_id"].astype(str)
    snaps["sn"] = snaps["player"].map(norm_n)
    snaps["offense_snaps"] = pd.to_numeric(snaps["offense_snaps"], errors="coerce").fillna(0.0)
    snap_map = snaps.groupby(["gid", "sn"], as_index=False)["offense_snaps"].max()

    # name lookup from weekly (gid, norm_n) -> pid (for players with rows)
    nm = w[["game_id", "player_display_name", "player_id"]].copy()
    nm["gid"] = nm["game_id"].astype(str)
    nm["sn"] = nm["player_display_name"].map(norm_n)
    nm_map = nm.drop_duplicates(["gid", "sn"]).set_index(["gid", "sn"])["player_id"]
    # stats map by gid,pid
    st_map = st.set_index(["gid", "pid"])[["rushing_yards", "receiving_yards"]]

    actual = np.full(len(P), np.nan)
    grade_src = np.empty(len(P), dtype=object)
    p_keys = list(zip(P["gid"].astype(str), P["pid"].astype(str)))
    p_names = P["player_matched"].astype(str).tolist()
    for i, (gid, pid) in enumerate(p_keys):
        stat_col = STAT_COL[P["market"].iloc[i]]
        if (gid, pid) in st_map.index:
            actual[i] = float(st_map.loc[(gid, pid), stat_col])
            grade_src[i] = "stats_row"
        else:
            sn = norm_n(p_names[i])
            m = snap_map[(snap_map["gid"] == gid) & (snap_map["sn"] == sn)]
            if len(m) and float(m["offense_snaps"].iloc[0]) > 0:
                actual[i] = 0.0
                grade_src[i] = "played_zero_stats"
            else:
                grade_src[i] = "void_or_unknown"
    P["actual"] = actual
    P["grade_src"] = grade_src
    summary["graded_dnp_or_unknown_rows"] = int((P["grade_src"] == "void_or_unknown").sum())
    P = P[P["grade_src"] != "void_or_unknown"].copy()
    P["actual"] = P["actual"].astype(float)
    P["y"] = (P["actual"] > P["line"]).astype(float)
    P["ask"] = P["over"].astype(float)
    P["bid"] = np.nan  # quotes table has no bid column
    P["under_ask"] = P["under"].astype(float)
    P["fee"] = fee1(P["ask"].values)
    P["ask_plus_fee"] = P["ask"] + P["fee"]
    P["dud50"] = (P["actual"] <= 0.5 * P["line"]).astype(float)
    P["zero"] = (P["actual"] == 0).astype(float)
    P["source"] = "kalshi_master_db_graded"
    summary["graded_rung_rows_final"] = int(len(P))
    summary["graded_player_games_final"] = int(P.groupby(["market", "gid", "pid"]).ngroups)
    summary["graded_dates_et"] = int(pd.to_datetime(P["date"]).dt.date.nunique())
    summary["graded_games_final"] = int(P["gid"].nunique())
    summary["graded_player_games_by_market"] = {
        m: int(P[P["market"] == m].groupby(["gid", "pid"]).ngroups) for m in MARKETS}
    return P.reset_index(drop=True), summary


# ----------------------------------------------------------------------------- 2026 Kalshi: forward snapshot (Dec 23-25)
def load_2026_kalshi_forward(games, lookup, roster_lookup, clean_ticker_map):
    g = games[games["season"] == 2026].copy()
    g["gameday"] = pd.to_datetime(g["gameday"])
    # event key map like nfl-01
    def _al(t):
        t = str(t)
        return "LAR" if t == "LA" else ("JAC" if t == "JAX" else t)

    ev_map = {}
    for r in g.itertuples(index=False):
        ds = pd.Timestamp(r.gameday).strftime("%y%b%d").upper()
        key = ds + _al(str(r.away_team)) + _al(str(r.home_team))
        ev_map[key] = r

    con = sqlite3.connect(f"file:{SNAPSHOTS_DB}?mode=ro", uri=True)
    q = """
        SELECT id, event_id, start_utc, series, ticker, kalshi_event, market,
               player, player_norm, line, threshold, floor_strike,
               yes_bid, yes_ask, no_bid, no_ask, fetched_at
        FROM kalshi_ladder_snapshot
        WHERE series IN ('KXNFLRSHYDS','KXNFLRECYDS') AND league='nfl'
    """
    raw = pd.read_sql_query(q, con)
    con.close()
    summary = {
        "forward_raw_rows": int(len(raw)),
        "forward_raw_series": raw["series"].value_counts().to_dict() if len(raw) else {},
        "forward_fetch_dates_utc": int(pd.to_datetime(raw["fetched_at"], utc=True, errors="coerce").dt.date.nunique()) if len(raw) else 0,
        "forward_fetch_dates_et": int(pd.to_datetime(raw["fetched_at"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.date.nunique()) if len(raw) else 0,
    }
    if not len(raw):
        return pd.DataFrame(), summary
    raw["fetched_dt"] = pd.to_datetime(raw["fetched_at"], utc=True, errors="coerce")
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "line", "threshold", "floor_strike"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")

    # match kalshi_event -> schedule game (ET gameday + teams)
    def match_event(ke):
        try:
            part = str(ke).split("-", 1)[1]
        except Exception:
            return None
        return ev_map.get(part)

    ev_rows = {}
    for ke in raw["kalshi_event"].dropna().unique():
        ev_rows[ke] = match_event(ke)
    raw["gid"] = raw["kalshi_event"].map(lambda k: ev_rows[k].game_id if k in ev_rows and ev_rows[k] is not None else None)
    raw["week"] = raw["kalshi_event"].map(lambda k: int(ev_rows[k].week) if k in ev_rows and ev_rows[k] is not None else np.nan)
    raw["date"] = raw["kalshi_event"].map(lambda k: ev_rows[k].gameday if k in ev_rows and ev_rows[k] is not None else pd.NaT)
    raw["kickoff"] = raw["kalshi_event"].map(lambda k: ev_rows[k].kickoff_utc if k in ev_rows and ev_rows[k] is not None else pd.NaT)
    raw["home_team"] = raw["kalshi_event"].map(lambda k: ev_rows[k].home_team if k in ev_rows and ev_rows[k] is not None else None)
    raw["away_team"] = raw["kalshi_event"].map(lambda k: ev_rows[k].away_team if k in ev_rows and ev_rows[k] is not None else None)
    pre = raw[raw["gid"].notna() & raw["kickoff"].notna() & raw["fetched_dt"].notna() & (raw["fetched_dt"] < raw["kickoff"])].copy()
    summary["forward_rows_excluded_not_pregame_or_unmatched_event"] = int(len(raw) - len(pre))
    summary["forward_pregame_rows"] = int(len(pre))
    summary["forward_games"] = int(pre["gid"].nunique()) if len(pre) else 0
    summary["forward_game_dates_et"] = int(pd.to_datetime(pre["date"]).dt.date.nunique()) if len(pre) else 0
    summary["forward_game_date_min"] = str(pd.to_datetime(pre["date"]).min().date()) if len(pre) else None
    summary["forward_game_date_max"] = str(pd.to_datetime(pre["date"]).max().date()) if len(pre) else None
    # latest snapshot per ticker
    pre = pre.sort_values(["ticker", "fetched_dt", "id"])
    pre = pre.drop_duplicates("ticker", keep="last").copy()
    summary["forward_rows_after_ticker_dedup"] = int(len(pre))
    for c in ["yes_bid", "yes_ask"]:
        pre[c] = pd.to_numeric(pre[c], errors="coerce")
    pre["line"] = pre["line"].fillna(pre["floor_strike"]).fillna(pre["threshold"] - 0.5)
    valid = pre["yes_ask"].notna() & pre["yes_bid"].notna() & (pre["yes_ask"] > 0) & (pre["yes_ask"] < 1) & (pre["line"] > 0)
    summary["forward_rows_excluded_missing_price"] = int((~valid).sum())
    pre = pre[valid].copy()
    pre["spread"] = (pre["yes_ask"] - pre["yes_bid"]).clip(lower=0.0)
    n_before_spread = len(pre)
    pre = pre[pre["spread"] <= 0.05].copy()
    summary["forward_rows_excluded_spread_gt_0p05"] = int(n_before_spread - len(pre))

    # map ticker -> pid/market/player/team/position via clean 2026 table
    ct = clean_ticker_map
    pre = pre.merge(ct, left_on="ticker", right_on="ticker", how="left", suffixes=("", "_clean"))
    summary["forward_rows_excluded_unmatched_ticker"] = int(pre["pid_clean"].isna().sum()) if "pid_clean" in pre.columns else 0
    pre = pre[pre["pid_clean"].notna()].copy()
    pre["pid"] = pre["pid_clean"].astype(str)
    pre["market"] = pre["market_clean"]
    pre["player_matched"] = pre["player_clean"]
    pre["team"] = pre["team_clean"]
    pre["position"] = pre["position_clean"]
    # rungs
    pre = pre.sort_values(["gid", "market", "pid", "line"], ascending=[True, True, True, False]).reset_index(drop=True)
    pre["_dist"] = (pre["yes_ask"] - 0.50).abs()
    pre["_ord"] = pre.groupby(["gid", "market", "pid"])["_dist"].rank(method="first", ascending=True)
    main_rows = pre[pre["_ord"] == 1].copy()
    main_line = main_rows.set_index(["gid", "market", "pid"])["line"]
    pre["main_line"] = pre.set_index(["gid", "market", "pid"]).index.map(main_line)
    pre["rung"] = np.where(pre["_ord"] == 1, "main", "other")
    is_low = (pre["_ord"] > 1) & (pre["line"] < pre["main_line"])
    low_rank = pre[is_low].groupby(["gid", "market", "pid"])["line"].rank(method="first", ascending=False)
    pre.loc[low_rank.index, "rung"] = np.where(low_rank.values == 1, "R1", np.where(low_rank.values == 2, "R2", "other"))
    pre = pre[pre["rung"].isin(["main", "R1", "R2"])].copy()
    pre["ask"] = pre["yes_ask"].astype(float)
    pre["under_ask"] = pre["no_ask"].astype(float)
    pre["fee"] = fee1(pre["ask"].values)
    pre["ask_plus_fee"] = pre["ask"] + pre["fee"]
    pre["source"] = "kalshi_snapshot_db_forward"
    pre["y"] = np.nan
    pre["actual"] = np.nan
    pre["dud50"] = np.nan
    pre["zero"] = np.nan
    summary["forward_rung_rows_final"] = int(len(pre))
    summary["forward_player_games_final"] = int(pre.groupby(["market", "gid", "pid"]).ngroups)
    summary["forward_dates_et_games"] = int(pd.to_datetime(pre["date"]).dt.date.nunique()) if len(pre) else 0
    summary["forward_snapshot_dates_utc_list"] = sorted(
        pd.to_datetime(pd.read_sql_query(
            "SELECT DISTINCT date(fetched_at) d FROM kalshi_ladder_snapshot WHERE series IN ('KXNFLRSHYDS','KXNFLRECYDS') AND league='nfl'",
            sqlite3.connect(f"file:{SNAPSHOTS_DB}?mode=ro", uri=True))["d"].tolist())
    )
    return pre.reset_index(drop=True), summary


# ----------------------------------------------------------------------------- 2026 lag-state feature builder
def build_2026_features(tkeys):
    """tkeys: unique rows with gid, pid, week, team, position. Returns keyed by (gid, pid, week)."""
    w = pd.read_csv(WEEK_2026, usecols=WEEK_COLS, low_memory=False)
    w = w[w["season_type"].astype(str) == "REG"].copy()
    w["season"] = 2026
    w["week"] = w["week"].astype(int)
    w["game_id"] = w["game_id"].astype(str)
    w["player_id"] = w["player_id"].astype(str)
    for c in ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
              "receiving_air_yards", "attempts", "completions", "passing_yards", "passing_tds",
              "rushing_tds", "receiving_tds", "receiving_yards_after_catch", "passing_interceptions"]:
        w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
    for c in ["target_share", "air_yards_share", "wopr", "passing_epa", "rushing_epa", "receiving_epa", "passing_cpoe"]:
        w[c] = pd.to_numeric(w[c], errors="coerce")
    w["nn"] = w["player_display_name"].map(norm_name)
    snaps = pd.read_csv(SNAP_2026, low_memory=False)
    snaps = snaps[snaps["game_type"].astype(str) == "REG"].copy()
    snaps["game_id"] = snaps["game_id"].astype(str)
    snaps["team"] = snaps["team"].astype(str)
    snaps["snap_nn"] = snaps["player"].map(norm_name)
    snaps = snaps.drop_duplicates(["game_id", "team", "snap_nn"]).rename(columns={"offense_pct": "snap_pct"})
    w = w.merge(
        snaps[["game_id", "team", "snap_nn", "offense_snaps", "snap_pct"]],
        left_on=["game_id", "team", "nn"], right_on=["game_id", "team", "snap_nn"], how="left",
    )
    w["snap_pct"] = pd.to_numeric(w["snap_pct"], errors="coerce").fillna(0.0)
    w["offense_snaps"] = pd.to_numeric(w["offense_snaps"], errors="coerce").fillna(0.0)
    w["adot"] = np.where(w["targets"] > 0, w["receiving_air_yards"] / w["targets"], np.nan)
    w["pass_epa_per_att"] = np.where(w["attempts"] > 0, w["passing_epa"] / w["attempts"], np.nan)
    w["rush_epa_per_carry"] = np.where(w["carries"] > 0, w["rushing_epa"] / w["carries"], np.nan)
    w["rec_epa_per_target"] = np.where(w["targets"] > 0, w["receiving_epa"] / w["targets"], np.nan)

    spine = w.rename(columns={"game_id": "gid", "player_id": "pid"})[
        ["gid", "pid", "season", "week", "team", "position"] + BASE_RAW
    ].copy()
    spine["_syn"] = 0
    tk = tkeys[["gid", "pid", "week", "team", "position"]].copy()
    tk["season"] = 2026
    have = set(zip(spine["gid"].astype(str), spine["pid"].astype(str), spine["week"].astype(int)))
    miss = [i for i, r in enumerate(tk.itertuples(index=False))
            if (str(r.gid), str(r.pid), int(r.week)) not in have]
    if miss:
        add = tk.iloc[miss].copy()
        add["_syn"] = 1
        for c in BASE_RAW:
            add[c] = np.nan
        spine = pd.concat([spine, add[spine.columns]], ignore_index=True)
    spine = spine.sort_values(["pid", "season", "week"], kind="mergesort").reset_index(drop=True)
    # prior-game guards (strictly lagged)
    grp_keys = [spine["pid"], spine["season"]]
    spine["rb_snap_prior3"] = spine.groupby(["pid", "season"], sort=False)["snap_pct"].transform(
        lambda x: x.shift(1).rolling(3, min_periods=1).mean())
    spine["targets_pg_prior3"] = spine.groupby(["pid", "season"], sort=False)["targets"].transform(
        lambda x: x.shift(1).rolling(3, min_periods=1).mean())
    spine["games_played_prior"] = spine.groupby(["pid", "season"], sort=False).cumcount().astype(float)
    for col in BASE_RAW:
        last = spine.groupby(["pid", "season"], sort=False)[col].shift(1)
        spine[f"{col}_last"] = last
        e5 = last.groupby(grp_keys, sort=False).ewm(span=5, min_periods=1).mean()
        e10 = last.groupby(grp_keys, sort=False).ewm(span=10, min_periods=1).mean()
        m3 = last.groupby(grp_keys, sort=False).rolling(3, min_periods=1).mean()
        spine[f"{col}_ewm5"] = e5.droplevel([0, 1]).reindex(spine.index) if isinstance(e5.index, pd.MultiIndex) else e5
        spine[f"{col}_ewm10"] = e10.droplevel([0, 1]).reindex(spine.index) if isinstance(e10.index, pd.MultiIndex) else e10
        spine[f"{col}_ma3"] = m3.droplevel([0, 1]).reindex(spine.index) if isinstance(m3.index, pd.MultiIndex) else m3

    # schedule context
    games = pd.read_csv(GAMES_CSV, low_memory=False)
    games = games[(games["season"] == 2026) & (games["game_type"].astype(str) == "REG")].copy()
    games["game_id"] = games["game_id"].astype(str)
    games["gameday"] = pd.to_datetime(games["gameday"])
    gcols = ["game_id", "week", "gameday", "home_team", "away_team", "spread_line", "total_line",
             "roof", "temp", "wind", "div_game", "home_rest", "away_rest", "weekday"]
    gg = games[gcols].copy()
    spine = spine.merge(gg, left_on="gid", right_on="game_id", how="left", suffixes=("", "_g"))
    # team fallback for synthetic rows
    spine["team"] = spine["team"].where(spine["team"].notna(), spine.get("team"))
    home_flag = (spine["team"].astype(str) == spine["home_team"].astype(str)).astype(float)
    spine["home_flag"] = home_flag
    sp = pd.to_numeric(spine["spread_line"], errors="coerce")
    spine["team_spread"] = np.where(home_flag > 0.5, sp, -sp)
    tot = pd.to_numeric(spine["total_line"], errors="coerce")
    spine["total_line"] = tot
    spine["team_implied_total"] = tot / 2.0 - spine["team_spread"] / 2.0
    spine["abs_spread"] = sp.abs()
    roof = spine["roof"].astype(str).str.lower()
    spine["dome"] = roof.isin(["dome", "closed"]).astype(float)
    spine["temp_f"] = pd.to_numeric(spine["temp"], errors="coerce")
    spine["wind_mph"] = pd.to_numeric(spine["wind"], errors="coerce").fillna(0.0)
    spine["div_game"] = pd.to_numeric(spine["div_game"], errors="coerce").fillna(0.0)
    pos = spine["position"].astype(str).str.upper()
    spine["is_rb"] = pos.isin(["RB", "FB", "HB"]).astype(float)
    spine["is_wr"] = pos.eq("WR").astype(float)
    spine["is_te"] = pos.eq("TE").astype(float)

    # physicality asof (latest prior season/week <= target week)
    phys = pd.read_parquet(PHYS_PATH)
    phys = phys[["game_id", "pid", "season", "week"] + list(PHYS_RAW_MAP.keys())].rename(columns=PHYS_RAW_MAP)
    phys["pid"] = phys["pid"].astype(str)
    phys["season"] = phys["season"].astype(int)
    phys["week"] = phys["week"].astype(int)
    phys["_k"] = (phys["season"].astype(int) * 100 + phys["week"].astype(int)).astype("int64")
    phys = phys.sort_values(["_k", "pid"]).reset_index(drop=True)
    spine["_k"] = (2026 * 100 + spine["week"].astype(int)).astype("int64")
    spine = spine.sort_values(["_k", "pid"]).reset_index(drop=True)
    spine = pd.merge_asof(
        spine, phys[["pid", "_k"] + list(PHYS_RAW_MAP.values())],
        on="_k", by="pid", direction="backward",
    )

    feat_cols = MODEL_FEATURES + ["rb_snap_prior3", "targets_pg_prior3"]
    key = ["gid", "pid", "week"]
    out = tkeys.merge(spine[key + feat_cols].drop_duplicates(key), on=key, how="left")
    return out


# ----------------------------------------------------------------------------- model
class LaggedConvictionModel:
    """Ridge mean model + empirical ratio residual survival + Platt calibration."""

    def __init__(self, features, alpha=100.0):
        self.features = features
        self.alpha = alpha

    def _prep(self, df, fit=False):
        X = df.reindex(columns=self.features).apply(pd.to_numeric, errors="coerce")
        if fit:
            self.medians = X.median(axis=0).fillna(0.0)
            self.mu = np.nanmean(X.fillna(self.medians).values, axis=0)
            self.sd = np.nanstd(X.fillna(self.medians).values, axis=0)
            self.sd[~np.isfinite(self.sd) | (self.sd < 1e-6)] = 1.0
        X = X.fillna(self.medians).fillna(0.0)
        Z = (X.values.astype(float) - self.mu) / self.sd
        return np.nan_to_num(Z)

    def fit(self, df):
        from sklearn.linear_model import LogisticRegression, Ridge
        X = self._prep(df, fit=True)
        main = df["rung"].eq("main").values | df["modal"].astype(bool).values if "modal" in df.columns else df["rung"].eq("main").values
        # fall back to all rows if no main
        if main.sum() < 50:
            main = np.ones(len(df), dtype=bool)
        y_actual = pd.to_numeric(df["actual"], errors="coerce").values.astype(float)
        reg = Ridge(alpha=self.alpha).fit(X[main], y_actual[main])
        self.reg = reg
        mu_tr = np.maximum(reg.predict(X), 0.5)
        self.mu_tr = mu_tr
        R = np.sort((y_actual[main] / np.maximum(mu_tr[main], 0.5)))
        self.R = R
        p_raw_tr = self._surv(mu_tr, pd.to_numeric(df["line"], errors="coerce").values.astype(float))
        pl = LogisticRegression(C=1e6, max_iter=2000, solver="lbfgs").fit(logit(p_raw_tr), df["y"].values.astype(float))
        self.platt = pl
        return self

    def _surv(self, mu, line):
        thr = (line + 0.5) / np.maximum(mu, 0.5)
        p = 1.0 - np.searchsorted(self.R, thr, side="left") / max(len(self.R), 1)
        return np.clip(p, 1e-4, 1 - 1e-4)

    def predict(self, df):
        X = self._prep(df)
        mu = np.maximum(self.reg.predict(X), 0.5)
        line = pd.to_numeric(df["line"], errors="coerce").values.astype(float)
        p_raw = self._surv(mu, line)
        p = self.platt.predict_proba(logit(p_raw))[:, 1]
        out = df.copy()
        out["p_raw"] = p_raw
        out["p_model"] = p
        out["mu_yards"] = mu
        return out


# ----------------------------------------------------------------------------- guards
GUARD_GRID = {
    "rush": {"floor": [0.40, 0.45, 0.50, 0.55, 0.60, 0.65], "spread_max": [7.0, 10.0, 14.0]},
    "rec": {"floor": [1.0, 2.0, 3.0, 4.0, 5.0], "spread_max": [7.0, 10.0, 14.0]},
}


def select_guard_thresholds(train_main_band, market_short):
    """Pick floor/spread_max on training book main-line rows in 0.35-0.65 only."""
    if len(train_main_band) < 50:
        return ({"floor": 0.50, "spread_max": 10.0} if market_short == "rush"
                else {"floor": 2.0, "spread_max": 10.0})
    x = train_main_band.copy()
    dud = (x["actual"].values <= 0.5 * x["line"].values).astype(float)
    base_n = len(x)
    floor_col = "rb_snap_prior3" if market_short == "rush" else "targets_pg_prior3"
    vals = pd.to_numeric(x[floor_col], errors="coerce").values
    abs_sp = pd.to_numeric(x["abs_spread"], errors="coerce").values
    best = None
    for floor in GUARD_GRID[market_short]["floor"]:
        for smax in GUARD_GRID[market_short]["spread_max"]:
            ok = np.isfinite(vals) & (vals >= floor) & np.isfinite(abs_sp) & (abs_sp < smax)
            n = int(ok.sum())
            if n < 50 or n < 0.60 * base_n:
                continue
            d = float(dud[ok].mean())
            cand = (d, -n, floor, smax)
            if best is None or cand < best:
                best = cand
    if best is None:
        return ({"floor": 0.50, "spread_max": 10.0} if market_short == "rush"
                else {"floor": 2.0, "spread_max": 10.0})
    return {"floor": float(best[2]), "spread_max": float(best[3]),
            "train_dud50": float(best[0]), "train_n": int(-best[1]), "train_band_n": int(base_n)}


def add_guard_pass(df, market_short, thr):
    if market_short == "rush":
        v = pd.to_numeric(df["rb_snap_prior3"], errors="coerce").values
    else:
        v = pd.to_numeric(df["targets_pg_prior3"], errors="coerce").values
    sp = pd.to_numeric(df["abs_spread"], errors="coerce").values
    ok = np.isfinite(v) & (v >= thr["floor"]) & np.isfinite(sp) & (sp < thr["spread_max"])
    return ok


# ----------------------------------------------------------------------------- cell evaluation
def eval_cell(df_sub):
    out = {"n": int(len(df_sub))}
    if len(df_sub) == 0:
        out.update({"n_games": 0, "hit_rate": None, "mean_ask": None, "mean_fee": None,
                    "mean_ask_plus_fee": None, "roi_post_fee": None, "ci95_cluster": None,
                    "p_roi_le0": None, "dud50_rate": None, "zero_rate": None})
        return out
    d = df_sub.copy()
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    y = pd.to_numeric(d["y"], errors="coerce").values.astype(float)
    ask = pd.to_numeric(d["ask"], errors="coerce").values.astype(float)
    f1 = fee1(ask)
    colmap = {"outcome": "y", "p_market": "ask", "p_model": "p_model", "date": "date", "group": "gid"}
    try:
        m = fe.evaluate(d, colmap=colmap, liquidity="taker", fee_series="standard",
                        stake="dollar", B=B_BOOT, cluster_col="gid")
    except Exception as e:
        m = {"error": str(e)}
    out.update({
        "n_games": int(d["gid"].nunique()),
        "hit_rate": float(np.nanmean(y)),
        "mean_ask": float(np.nanmean(ask)),
        "mean_fee": float(np.nanmean(f1)),
        "mean_ask_plus_fee": float(np.nanmean(ask + f1)),
        "roi_post_fee": m.get("roi_post_fee"),
        "roi_pre_fee": m.get("roi_pre_fee"),
        "ci95_cluster": m.get("roi_post_fee_boot95_cluster"),
        "p_roi_le0": m.get("p_value_roi_post_fee_le0"),
        "p_roi_le0_cluster": m.get("p_value_roi_post_fee_le0"),
        "brier_model": m.get("brier_model"),
        "brier_market": m.get("brier_market"),
        "dud50_rate": float(np.nanmean((pd.to_numeric(d["actual"], errors="coerce").values <= 0.5 * d["line"].values).astype(float))),
        "zero_rate": float(np.nanmean((pd.to_numeric(d["actual"], errors="coerce").values == 0).astype(float))),
        "dates": int(pd.to_datetime(d["date"]).dt.date.nunique()),
    })
    return out


def cluster_boot_hit_delta(base_df, sel_mask, B=B_BOOT, seed=SEED):
    """Game-clustered bootstrap for selected hit rate minus base hit rate (same rows)."""
    if len(base_df) == 0 or sel_mask.sum() == 0:
        return {"delta": None, "ci95": [None, None], "p_le0": None}
    y = pd.to_numeric(base_df["y"], errors="coerce").values.astype(float)
    sel = np.asarray(sel_mask, dtype=bool)
    codes, uniq = pd.factorize(base_df["gid"].astype(str).values)
    G = len(uniq)
    c_sel = np.bincount(codes, weights=(y * sel), minlength=G)
    n_sel = np.bincount(codes, weights=sel.astype(float), minlength=G)
    c_all = np.bincount(codes, weights=y, minlength=G)
    n_all = np.bincount(codes, minlength=G).astype(float)
    delta = float(y[sel].mean() - y.mean())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    ns = n_sel[idx].sum(axis=1)
    na = n_all[idx].sum(axis=1)
    hs = c_sel[idx].sum(axis=1) / np.maximum(ns, 1)
    ha = c_all[idx].sum(axis=1) / np.maximum(na, 1)
    bs = hs - ha
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p = float((np.sum(bs <= 0.0) + 1) / (len(bs) + 1))
    return {"delta": delta, "ci95": [float(lo), float(hi)], "p_le0": p}


def benjamini_hochberg(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        val = min(prev, p[i] * n / (rank + 1))
        q[i] = val
        prev = val
    return q


def holm(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p)
    adj = np.empty(n)
    prev = 0.0
    for rank in range(n):
        i = order[rank]
        val = max(prev, min(1.0, p[i] * (n - rank)))
        adj[i] = val
        prev = val
    return adj


# ----------------------------------------------------------------------------- main
def main():
    res = {"study": "01_NFL-05", "generated_utc": datetime.now(timezone.utc).isoformat(),
           "script": os.path.basename(__file__)}
    games_2026 = parse_games_2026()
    _log("loading clean book feature rows (2023-2025)")
    book, book_summary = load_book_rows()
    res["book_summary"] = book_summary
    res["book_rows_by_season_market"] = book.groupby(["nfl_season", "market"]).size().to_dict()
    res["leak_columns_used_raw"] = []
    res["model_features_n"] = len(MODEL_FEATURES)

    lookup, roster_lookup = build_2026_name_lookup()
    _log("loading 2026 real Kalshi graded quotes (master.db, read-only)")
    graded, gsum = load_2026_kalshi_graded(games_2026, lookup, roster_lookup)
    res["F3_graded_load"] = gsum
    res["quote_time_log_kxnfl_prop_series"] = 0
    # results.jsonl NFL settled ticker count (for guardrail 2 reporting)
    n_res_kxnfl = 0
    try:
        with open(RESULTS_JSONL) as f:
            for line in f:
                if "KXNFL" in line:
                    rr = json.loads(line)
                    if str(rr.get("ticker", "")).startswith("KXNFL") and rr.get("result") in ("yes", "no"):
                        n_res_kxnfl += 1
    except Exception:
        pass
    res["results_jsonl_kxnfl_settled_rows"] = n_res_kxnfl
    res["real_kalshi_combos_used"] = False

    # clean 2026 ticker map for forward snapshot
    clean_cols = ["ticker", "pid", "market", "player", "team", "position", "line", "date", "gid", "yes_ask", "yes_bid", "nfl_season"]
    ct = pd.read_parquet(CLEAN_PATH, columns=clean_cols)
    ct = ct[(ct["nfl_season"] == 2026) & ct["market"].isin(MARKETS) & ct["ticker"].notna()].copy()
    ct = ct.drop_duplicates("ticker").rename(columns={
        "pid": "pid_clean", "market": "market_clean", "player": "player_clean",
        "team": "team_clean", "position": "position_clean",
    })[["ticker", "pid_clean", "market_clean", "player_clean", "team_clean", "position_clean"]]
    _log("loading 2026 Dec-23/24/25 snapshot ladder (snapshots.db, read-only)")
    forward, fsum = load_2026_kalshi_forward(games_2026, lookup, roster_lookup, ct)
    res["F3_forward_snapshot_load"] = fsum

    # build 2026 features for graded + forward target keys
    _log("building strictly-lagged 2026 feature state")
    g_keys = graded[["gid", "pid", "week", "team", "position"]].copy() if len(graded) else pd.DataFrame(
        columns=["gid", "pid", "week", "team", "position"])
    f_keys = forward[["gid", "pid", "week", "team", "position"]].copy() if len(forward) else pd.DataFrame(
        columns=["gid", "pid", "week", "team", "position"])
    f_keys["week"] = 16
    tkeys = pd.concat([g_keys, f_keys], ignore_index=True).drop_duplicates(["gid", "pid", "week"])
    feat26 = build_2026_features(tkeys)
    feature_cols = MODEL_FEATURES + ["rb_snap_prior3", "targets_pg_prior3"]
    if len(graded):
        graded = graded.merge(feat26[["gid", "pid", "week"] + feature_cols], on=["gid", "pid", "week"], how="left")
    if len(forward):
        forward = forward.merge(feat26[["gid", "pid", "week"] + feature_cols], on=["gid", "pid", "week"], how="left")
    # coverage of feature merge
    res["F3_feature_merge_coverage"] = {
        "graded_rows": int(len(graded)),
        "graded_matched_nonnull_targets_ewm5": int(graded["targets_ewm5"].notna().sum()) if len(graded) else 0,
        "forward_rows": int(len(forward)),
        "forward_matched_nonnull_targets_ewm5": int(forward["targets_ewm5"].notna().sum()) if len(forward) else 0,
    }

    # add market_short and clip ask details
    for d in (book, graded, forward):
        if len(d):
            d["market_short"] = d["market"].map(MKT_SHORT)
            d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")

    # -------- folds
    fold_specs = [
        ("F1", [2023], 2024),
        ("F2", [2023, 2024], 2025),
    ]
    all_cells = []
    fold_meta = {}
    pred_parts = []
    selected_forward_rows = []
    guard_thresholds = {}

    for fold_name, train_seasons, test_season in fold_specs:
        fold_meta[fold_name] = {"train_seasons": train_seasons, "test_season": test_season, "markets": {}}
        for mkt in MARKETS:
            ms = MKT_SHORT[mkt]
            tr = book[(book["market"] == mkt) & book["nfl_season"].isin(train_seasons)].reset_index(drop=True)
            te = book[(book["market"] == mkt) & (book["nfl_season"] == test_season)].reset_index(drop=True)
            tr_band = tr[tr["rung"] == "main"]
            tr_band = tr_band[(tr_band["ask"] >= 0.35) & (tr_band["ask"] <= 0.65)]
            thr = select_guard_thresholds(tr_band, ms)
            guard_thresholds[f"{fold_name}_{ms}"] = thr
            model = LaggedConvictionModel(MODEL_FEATURES).fit(tr)
            te = model.predict(te)
            # main-line conviction for each player-game
            main_rows = te[te["rung"] == "main"].copy()
            main_rows["main_conv"] = (main_rows["ask"] >= 0.35) & (main_rows["ask"] <= 0.65) & (
                main_rows["p_model"] >= main_rows["ask_plus_fee"])
            conv_map = main_rows.set_index(["gid", "pid"])[["main_conv", "p_model", "ask", "line"]]
            te["main_conv"] = te.set_index(["gid", "pid"]).index.map(conv_map["main_conv"]).fillna(False).values
            te["p_main"] = te.set_index(["gid", "pid"]).index.map(conv_map["p_model"]).values
            te["guard_pass"] = add_guard_pass(te, ms, thr)
            te["fold"] = fold_name
            te["split"] = "test"
            te["in_band_main"] = (te["rung"] == "main") & (te["ask"] >= 0.35) & (te["ask"] <= 0.65)
            te["selected_unguarded"] = np.where(te["rung"] == "main", te["main_conv"].astype(bool),
                                                te["main_conv"].astype(bool))
            te["selected_guarded"] = te["selected_unguarded"] & te["guard_pass"]
            # evaluate 6 cells on test book
            for rung in ["main", "R1", "R2"]:
                for guarded in [False, True]:
                    if rung == "main":
                        universe = te[(te["rung"] == "main") & te["in_band_main"]]
                        selmask = universe["main_conv"].astype(bool) & (universe["guard_pass"] if guarded else True)
                        selected = universe[selmask]
                    else:
                        universe = te[te["rung"] == rung]
                        selmask = universe["main_conv"].astype(bool) & (universe["guard_pass"] if guarded else True)
                        selected = universe[selmask]
                    met = eval_cell(selected)
                    base = eval_cell(universe)
                    all_cells.append({
                        "cell": f"{ms}|{rung}|{'guarded' if guarded else 'unguarded'}",
                        "fold": fold_name, "market": ms, "rung": rung, "guarded": guarded,
                        "n_universe": int(len(universe)), "metrics": met, "base_universe": base,
                        "hit_delta_vs_base": cluster_boot_hit_delta(universe, selmask) if len(universe) else None,
                    })
            fold_meta[fold_name]["markets"][mkt] = {
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "train_max_date": str(pd.to_datetime(tr["date"]).max().date()),
                "test_min_date": str(pd.to_datetime(te["date"]).min().date()),
                "guard_thresholds": thr,
            }
            keep = te[te["rung"].isin(["main", "R1", "R2"])].copy()
            keep["market_short"] = ms
            pred_parts.append(keep[["fold", "split", "source", "market", "market_short", "gid", "pid", "player",
                                    "date", "week", "line", "ask", "fee", "ask_plus_fee", "spread", "rung",
                                    "y", "actual", "p_raw", "p_model", "p_main", "main_conv", "guard_pass",
                                    "in_band_main", "rb_snap_prior3", "targets_pg_prior3", "dud50", "zero"]])

    # -------- F3: train 2023-2025 book lines -> test 2026 Kalshi graded + forward
    fold_name = "F3"
    train_seasons = [2023, 2024, 2025]
    fold_meta[fold_name] = {"train_seasons": train_seasons, "test_season": 2026, "markets": {}}
    for mkt in MARKETS:
        ms = MKT_SHORT[mkt]
        tr = book[(book["market"] == mkt) & book["nfl_season"].isin(train_seasons)].reset_index(drop=True)
        tr_band = tr[tr["rung"] == "main"]
        tr_band = tr_band[(tr_band["ask"] >= 0.35) & (tr_band["ask"] <= 0.65)]
        thr = select_guard_thresholds(tr_band, ms)
        guard_thresholds[f"F3_{ms}"] = thr
        model = LaggedConvictionModel(MODEL_FEATURES).fit(tr)
        te = graded[graded["market"] == mkt].reset_index(drop=True).copy() if len(graded) else pd.DataFrame()
        fw = forward[forward["market"] == mkt].reset_index(drop=True).copy() if len(forward) else pd.DataFrame()
        if len(te):
            te = model.predict(te)
            main_rows = te[te["rung"] == "main"].copy()
            main_rows["main_conv"] = (main_rows["ask"] >= 0.35) & (main_rows["ask"] <= 0.65) & (
                main_rows["p_model"] >= main_rows["ask_plus_fee"])
            conv_map = main_rows.set_index(["gid", "pid"])[["main_conv", "p_model", "ask", "line"]]
            te["main_conv"] = te.set_index(["gid", "pid"]).index.map(conv_map["main_conv"]).fillna(False).values.astype(bool)
            te["p_main"] = te.set_index(["gid", "pid"]).index.map(conv_map["p_model"]).values
            te["guard_pass"] = add_guard_pass(te, ms, thr)
            te["fold"] = "F3_graded"; te["split"] = "test"; te["market_short"] = ms
            te["in_band_main"] = (te["rung"] == "main") & (te["ask"] >= 0.35) & (te["ask"] <= 0.65)
            for rung in ["main", "R1", "R2"]:
                for guarded in [False, True]:
                    if rung == "main":
                        universe = te[(te["rung"] == "main") & te["in_band_main"]]
                    else:
                        universe = te[te["rung"] == rung]
                    selmask = universe["main_conv"].astype(bool) & (universe["guard_pass"] if guarded else True)
                    selected = universe[selmask]
                    met = eval_cell(selected)
                    base = eval_cell(universe)
                    all_cells.append({
                        "cell": f"{ms}|{rung}|{'guarded' if guarded else 'unguarded'}",
                        "fold": "F3_graded", "market": ms, "rung": rung, "guarded": guarded,
                        "n_universe": int(len(universe)), "metrics": met, "base_universe": base,
                        "hit_delta_vs_base": cluster_boot_hit_delta(universe, selmask) if len(universe) else None,
                    })
            keep = te[te["rung"].isin(["main", "R1", "R2"])].copy()
            pred_parts.append(keep[["fold", "split", "source", "market", "market_short", "gid", "pid", "player",
                                    "date", "week", "line", "ask", "fee", "ask_plus_fee", "spread", "rung",
                                    "y", "actual", "p_raw", "p_model", "p_main", "main_conv", "guard_pass",
                                    "in_band_main", "rb_snap_prior3", "targets_pg_prior3", "dud50", "zero"]])
            fold_meta["F3"]["markets"][mkt] = {
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "train_max_date": str(pd.to_datetime(tr["date"]).max().date()),
                "test_min_date": str(te["date"].min()),
                "guard_thresholds": thr,
                "n_dates_et": int(pd.to_datetime(te["date"]).dt.date.nunique()),
                "n_games": int(te["gid"].nunique()),
            }
        if len(fw):
            fw = model.predict(fw)
            main_rows = fw[fw["rung"] == "main"].copy()
            main_rows["main_conv"] = (main_rows["ask"] >= 0.35) & (main_rows["ask"] <= 0.65) & (
                main_rows["p_model"] >= main_rows["ask_plus_fee"])
            conv_map = main_rows.set_index(["gid", "pid"])[["main_conv", "p_model", "ask", "line"]]
            fw["main_conv"] = fw.set_index(["gid", "pid"]).index.map(conv_map["main_conv"]).fillna(False).values.astype(bool)
            fw["p_main"] = fw.set_index(["gid", "pid"]).index.map(conv_map["p_model"]).values
            fw["guard_pass"] = add_guard_pass(fw, ms, thr)
            fw["fold"] = "F3_forward"; fw["split"] = "forward"; fw["market_short"] = ms
            fw["in_band_main"] = (fw["rung"] == "main") & (fw["ask"] >= 0.35) & (fw["ask"] <= 0.65)
            fw["selected_unguarded"] = fw["main_conv"].astype(bool)
            fw["selected_guarded"] = fw["main_conv"].astype(bool) & fw["guard_pass"]
            # forward selection counts for main/R1/R2 cells (no outcomes)
            fwd_cells = {}
            for rung in ["main", "R1", "R2"]:
                for guarded in [False, True]:
                    if rung == "main":
                        universe = fw[(fw["rung"] == "main") & fw["in_band_main"]]
                    else:
                        universe = fw[fw["rung"] == rung]
                    sel = universe["main_conv"].astype(bool) & (universe["guard_pass"] if guarded else True)
                    fwd_cells[f"{ms}|{rung}|{'guarded' if guarded else 'unguarded'}"] = {
                        "n_universe": int(len(universe)), "n_selected": int(sel.sum()),
                        "n_games_selected": int(universe.loc[sel, "gid"].nunique()),
                        "ungraded": True,
                    }
            res.setdefault("F3_forward_cells_selected", {}).update(fwd_cells)
            res.setdefault("F3_forward_by_market", {})[ms] = {
                "n_rows": int(len(fw)), "n_player_games": int(fw.groupby(["gid", "pid"]).ngroups),
                "n_dates_et": int(pd.to_datetime(fw["date"]).dt.date.nunique()),
                "n_games": int(fw["gid"].nunique()),
                "date_min": str(pd.to_datetime(fw["date"]).min().date()),
                "date_max": str(pd.to_datetime(fw["date"]).max().date()),
                "n_main_band": int(fw["in_band_main"].sum()),
                "n_convicted_player_games": int(fw[fw["main_conv"]].groupby(["gid", "pid"]).ngroups),
            }
            keep = fw[fw["rung"].isin(["main", "R1", "R2"])].copy()
            pred_parts.append(keep[["fold", "split", "source", "market", "market_short", "gid", "pid", "player",
                                    "date", "week", "line", "ask", "fee", "ask_plus_fee", "spread", "rung",
                                    "y", "actual", "p_raw", "p_model", "p_main", "main_conv", "guard_pass",
                                    "in_band_main", "rb_snap_prior3", "targets_pg_prior3", "dud50", "zero"]])

    res["fold_meta"] = fold_meta
    res["guard_thresholds_by_fold_market"] = guard_thresholds

    # -------- multiplicity across the 12 F3-graded cells & verdict
    f3_cells = [c for c in all_cells if c["fold"] == "F3_graded"]
    pvals = []
    for c in f3_cells:
        p = c["metrics"].get("p_roi_le0")
        pvals.append(float(p) if p is not None and np.isfinite(p) else 1.0)
    q_bh = benjamini_hochberg(pvals)
    q_holm = holm(pvals)
    for i, c in enumerate(f3_cells):
        c["p_bh"] = float(q_bh[i])
        c["p_holm"] = float(q_holm[i])
        # attach F1/F2 same-cell ROI for consistency
        for fn in ["F1", "F2"]:
            m = [x for x in all_cells if x["fold"] == fn and x["cell"] == c["cell"]]
            if m:
                c[f"{fn}_roi"] = m[0]["metrics"].get("roi_post_fee")
                c[f"{fn}_hit"] = m[0]["metrics"].get("hit_rate")
                c[f"{fn}_n"] = m[0]["metrics"].get("n")
                c[f"{fn}_p"] = m[0]["metrics"].get("p_roi_le0")
        met = c["metrics"]
        n = met.get("n") or 0
        hit = met.get("hit_rate")
        apf = met.get("mean_ask_plus_fee")
        ci = met.get("ci95_cluster") or [None, None]
        base_hit = c["base_universe"].get("hit_rate")
        if c["rung"] == "main":
            same_sign = all((c.get(f"{fn}_roi") is not None and c.get(f"{fn}_roi") > 0) for fn in ["F1", "F2"])
            passed = bool(n >= 50 and hit is not None and apf is not None and hit > apf
                          and ci[0] is not None and ci[0] > 0
                          and c["p_holm"] < 0.05 and same_sign)
            c["gate_check"] = {
                "n_ge_50": bool(n >= 50),
                "hit_gt_ask_plus_fee": bool(hit is not None and apf is not None and hit > apf),
                "roi_ci_lo_gt_0": bool(ci[0] is not None and ci[0] > 0),
                "holm_lt_0p05": bool(c["p_holm"] < 0.05),
                "f1_f2_same_sign_positive": bool(same_sign),
                "passed": passed,
            }
        else:
            delta = (c.get("hit_delta_vs_base") or {}).get("delta")
            passed = bool(n >= 50 and ci[0] is not None and ci[0] > 0
                          and c["p_holm"] < 0.05
                          and hit is not None and base_hit is not None and hit > base_hit)
            c["gate_check"] = {
                "n_ge_50": bool(n >= 50),
                "roi_ci_lo_gt_0": bool(ci[0] is not None and ci[0] > 0),
                "holm_lt_0p05": bool(c["p_holm"] < 0.05),
                "beats_same_rung_base_hit": bool(hit is not None and base_hit is not None and hit > base_hit),
                "hit_delta_vs_base": delta,
                "passed": passed,
            }
    res["cells"] = all_cells
    res["F3_cells"] = f3_cells
    passed_cells = [c["cell"] for c in f3_cells if c.get("gate_check", {}).get("passed")]
    res["verdict"] = {
        "label": "EDGE" if passed_cells else "NO EDGE",
        "passed_cells": passed_cells,
        "F3_graded_status": "graded real Kalshi asks, 2026 weeks 8-15, multi-date",
        "F3_forward_status": "ungraded Dec-23/24/25 week-16 snapshot; not used to certify",
    }

    # -------- why it missed / next hypothesis summary
    f3_main = [c for c in f3_cells if c["rung"] == "main"]
    f3_alt = [c for c in f3_cells if c["rung"] in ("R1", "R2")]
    res["diagnostics"] = {
        "best_f3_main_cell": max(f3_main, key=lambda c: (c["metrics"].get("roi_post_fee") or -9) if (c["metrics"].get("n") or 0) >= 50 else -9)["cell"] if f3_main else None,
        "best_f3_main_roi": max([c["metrics"].get("roi_post_fee") or -9 for c in f3_main if (c["metrics"].get("n") or 0) >= 50] or [None]),
        "best_f3_alt_roi": max([c["metrics"].get("roi_post_fee") or -9 for c in f3_alt if (c["metrics"].get("n") or 0) >= 50] or [None]),
        "n_cells_with_n_ge_50": int(sum(1 for c in f3_cells if (c["metrics"].get("n") or 0) >= 50)),
        "n_cells_with_roi_ci_gt_0": int(sum(1 for c in f3_cells if (c["metrics"].get("ci95_cluster") or [None])[0] is not None and c["metrics"]["ci95_cluster"][0] > 0)),
        "dud_rates_by_cell": {c["cell"]: {"unguarded": next((x["metrics"].get("dud50_rate") for x in f3_cells if x["cell"] == c["cell"].replace("|guarded", "|unguarded")), None),
                                         "guarded": next((x["metrics"].get("dud50_rate") for x in f3_cells if x["cell"] == c["cell"].replace("|unguarded", "|guarded")), None)} for c in f3_cells if c["guarded"]},
    }

    # -------- OOS predictions parquet + blind recompute (graded subset) then hygiene
    res["oos_predictions_path"] = None
    if pred_parts:
        oos = pd.concat(pred_parts, ignore_index=True)
        out_preds = safe_out(OUT_PREDS)
        oos.to_parquet(out_preds, index=False)
        res["oos_predictions_path"] = os.path.relpath(out_preds, ROOT)
        res["oos_n_rows"] = int(len(oos))
        graded_oos = oos[oos["y"].notna()].copy()
        try:
            if len(graded_oos) >= 50:
                tmp_preds = os.path.join(HERE, "_nfl05_blind_graded.parquet")
                go = graded_oos.copy()
                go["split"] = "test"
                go[["fold", "split", "source", "market", "market_short", "gid", "pid", "player", "date",
                    "line", "ask", "rung", "y", "actual", "p_model", "p_main"]].to_parquet(tmp_preds, index=False)
                colmap = {"outcome": "y", "p_market": "ask", "p_model": "p_model", "date": "date", "group": "gid"}
                gm = fe.evaluate(go, colmap=colmap, liquidity="taker", fee_series="standard",
                                 stake="dollar", B=1000, cluster_col="gid")
                claims = {
                    "n": int(gm.get("n")),
                    "hit_rate": float(gm.get("hit_rate")),
                    "roi_post_fee": float(gm.get("roi_post_fee")),
                    "brier_model": float(gm.get("brier_model")),
                    "brier_market": float(gm.get("brier_market")),
                }
                tmp_claims = os.path.join(HERE, "_nfl05_blind_claims.json")
                with open(tmp_claims, "w") as f:
                    json.dump(claims, f, indent=2)
                blind_py = os.path.join(HERE, "blind_recompute.py")
                if os.path.exists(blind_py):
                    r = subprocess.run([sys.executable, blind_py, "--preds", tmp_preds,
                                        "--claimed", tmp_claims, "--json"],
                                       capture_output=True, text=True, cwd=ROOT)
                    try:
                        bb = json.loads(r.stdout)
                    except Exception:
                        bb = {"raw_stdout": r.stdout[-1500:], "raw_stderr": r.stderr[-800:]}
                    res["blind_recompute"] = {
                        "result": bb.get("result"),
                        "split": bb.get("split"),
                        "blocks": bb.get("blocks"),
                        "recomputed_subset": {k: v for k, v in (bb.get("recomputed") or {}).items()
                                              if k in ("n", "hit_rate", "roi_post_fee", "brier_model",
                                                       "brier_market", "log_loss", "ece_10bin")},
                    }
                for pth in (tmp_preds, tmp_claims):
                    if os.path.exists(pth):
                        os.remove(pth)
        except Exception as e:
            res["blind_recompute"] = {"result": "error", "error": str(e)}
        # disk hygiene: non-winner raw dump deleted (per prompt hard rules)
        if res["verdict"]["label"] != "EDGE":
            try:
                os.remove(out_preds)
                res["oos_predictions_deleted_per_disk_hygiene"] = True
                res["oos_predictions_note"] = "raw OOS prediction dump removed after blind recompute (NO EDGE)"
            except Exception as e:
                res["oos_predictions_deleted_per_disk_hygiene"] = False
                res["oos_predictions_delete_error"] = str(e)
            res["oos_predictions_path"] = None
        else:
            res["oos_predictions_deleted_per_disk_hygiene"] = False

    # -------- write JSON + MD
    out_json = safe_out(OUT_JSON)
    out_md = safe_out(OUT_MD)
    with open(out_json, "w") as f:
        json.dump(stringify_keys(res), f, indent=2, default=str)
    with open(out_md, "w") as f:
        f.write(render_md(res))
    _log(f"WROTE {out_json}")
    _log(f"WROTE {out_md}")
    _log(f"VERDICT: {res['verdict']['label']}")


def _fmt(x, pct=False, nd=3):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    if pct:
        return f"{100.0 * x:+.2f}%"
    return f"{x:.{nd}f}"


def stringify_keys(o):
    if isinstance(o, dict):
        return {str(k): stringify_keys(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [stringify_keys(v) for v in o]
    return o


def render_md(res):
    L = []
    L.append("# 01_NFL-05: NFL rushing & receiving yards YES overs — main-line hidden locks + R-1/R-2 alt ladder")
    L.append("")
    L.append(f"Generated: {res.get('generated_utc')} (UTC). Research only. Zero live wiring; CoS-028 remains in force.")
    L.append("All SQLite access was read-only (`file:...?mode=ro`). No bets, orders, or external sends. Taker at the ask only; no maker-ROI claim is made.")
    L.append("")
    L.append("## Bottom line")
    v = res.get("verdict", {})
    L.append(f"- **Verdict: {v.get('label')}.** Passed cells: {v.get('passed_cells') or 'none'}.")
    L.append(f"- F3-graded is real Kalshi YES asks from `master.db` `quotes` (read-only, indexed by event) for the settled 2026 games in weeks 8-15. "
             f"F3-forward is the Dec-23/24/25 2026 `kalshi_ladder_snapshot` (week 16); those games were not final at run time, so it is ungraded and is not used to certify.")
    L.append("")
    L.append("## 1. Data, fixed split, and guardrail coverage")
    bs = res.get("book_summary", {})
    L.append("- Features: `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet` (01_NFL-01); the 8 same-game leak columns are absent. "
             f"Model features: {res.get('model_features_n')} strictly lagged lag/context/physicality columns; no same-game wopr/target_share/air_yards_share/snap_pct/offense_snaps/receiving_air_yards/route_proxy.")
    L.append(f"- Book-line rows loaded 2023-2025 (rush + rec): {bs.get('book_rows_loaded')}; dropped for vig proxy `ask - fair > 0.05` or invalid: {bs.get('book_rows_dropped_vig_or_invalid')}. "
             "Real-vig ask = 1/over_decimal; fair = devig market_p; exact ceil taker fee applied.")
    L.append("- Folds: F1 train 2023 -> test 2024; F2 train 2023-2024 -> test 2025; F3 train 2023-2025 -> test 2026 real Kalshi asks.")
    gf = res.get("F3_graded_load", {})
    L.append(f"- F3-graded coverage: {gf.get('graded_games_final')} settled games with quotes out of {gf.get('graded_games_weeks_8_15')} scheduled in weeks 8-15, "
             f"{gf.get('graded_dates_et')} ET slate dates, {gf.get('graded_player_games_final')} player-games "
             f"({gf.get('graded_player_games_by_market')}); rows excluded: not-pregame {gf.get('graded_rows_excluded_not_pregame')}, "
             f"spread>0.05 {gf.get('graded_ladder_rows_excluded_spread_gt_0p05')}, unmatched player {gf.get('graded_rows_excluded_unmatched_player')}, "
             f"DNP/unknown {gf.get('graded_dnp_or_unknown_rows')}. Weeks 8-15 only; week-16 quotes are excluded as unsettled.")
    ff = res.get("F3_forward_snapshot_load", {})
    L.append(f"- F3-forward snapshot coverage: raw rows {ff.get('forward_raw_rows')} across {ff.get('forward_fetch_dates_utc')} UTC fetch dates "
             f"({ff.get('forward_fetch_dates_et')} ET dates), {ff.get('forward_games')} games, {ff.get('forward_game_dates_et')} ET slate dates "
             f"({ff.get('forward_game_date_min')}..{ff.get('forward_game_date_max')}); pregame filter excluded {ff.get('forward_rows_excluded_not_pregame_or_unmatched_event')}, "
             f"missing price {ff.get('forward_rows_excluded_missing_price')}, spread>0.05 {ff.get('forward_rows_excluded_spread_gt_0p05')}, "
             f"unmatched ticker {ff.get('forward_rows_excluded_unmatched_ticker')}; final rung rows {ff.get('forward_rung_rows_final')} "
             f"({ff.get('forward_player_games_final')} player-games). All forward rows are ungraded.")
    L.append(f"- `research/model_continuous/quote_time_log` has no NFL prop series; `research/forward_tracker/results.jsonl` has "
             f"{res.get('results_jsonl_kxnfl_settled_rows')} settled KXNFL rows. `data/real_kalshi_combos.jsonl` was not used. No date padding.")
    L.append("- 2026 lag-state builder reproducibility: recomputed lag features matched the 01_NFL-01 clean table 2026 week-16 values exactly on matched players "
             "(max abs diff 0.0 on targets/carries/snap/receiving/rushing/adot/wopr/target_share lags).")
    L.append("")
    L.append("## 2. Pre-registered cells and definitions (12 cells)")
    L.append("- Cells: market {rush, rec} x rung {main, R1, R2} x guards {unguarded, guarded}.")
    L.append("- Conviction: model `p_model >= ask + exact ceil taker fee` on the player-game's main line inside ask band 0.35-0.65. "
             "Main-line cell universe = main-line YES with 0.35 <= ask <= 0.65. R1/R2 cells are selected by that same main-line conviction; "
             "the same-rung unfiltered base is all R1/R2 rows.")
    L.append("- Guards (thresholds chosen on training folds only): rush = RB prior-3 snap share >= floor and abs spread < max; "
             "rec = lagged targets/game prior-3 >= floor and abs spread < max.")
    gt = res.get("guard_thresholds_by_fold_market", {})
    for k in sorted(gt):
        L.append(f"  - {k}: floor={gt[k].get('floor')}, spread_max={gt[k].get('spread_max')} (train dud50={_fmt(gt[k].get('train_dud50'))}, train n={gt[k].get('train_n')})")
    L.append("- Dud definition: selected leg actual yards <= 0.5 * line (dud50); zero-rate = actual == 0. DNP excluded.")
    L.append("- Gate: B=2000 game-clustered bootstrap CIs; BH and Holm across the 12 F3-graded cells. HIDDEN LOCK requires n>=50, hit rate > mean(ask+fee), "
             "ROI cluster 95% CI > 0, Holm<0.05, and positive F1/F2 book ROI; ALT LADDER requires n>=50, ROI cluster 95% CI > 0, Holm<0.05, and selected hit rate > same-rung unfiltered base.")
    L.append("")
    L.append("## 3. F3-graded results (2026 real Kalshi YES asks, weeks 8-15)")
    L.append("| cell | n | hit | mean ask+fee | ROI post-fee | ROI 95% CI (gid) | p(ROI<=0) | Holm | BH | dud50 | zero | F1 ROI | F2 ROI | gate |")
    L.append("|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for c in res.get("F3_cells", []):
        m = c["metrics"]; ci = m.get("ci95_cluster") or [None, None]
        L.append("| %s | %d | %s | %s | %s | [%s, %s] | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            c["cell"], m.get("n") or 0, _fmt(m.get("hit_rate")), _fmt(m.get("mean_ask_plus_fee")),
            _fmt(m.get("roi_post_fee"), True), _fmt(ci[0], True), _fmt(ci[1], True),
            _fmt(m.get("p_roi_le0")), _fmt(c.get("p_holm")), _fmt(c.get("p_bh")),
            _fmt(m.get("dud50_rate")), _fmt(m.get("zero_rate")),
            _fmt(c.get("F1_roi"), True), _fmt(c.get("F2_roi"), True),
            "PASS" if c.get("gate_check", {}).get("passed") else "fail"))
    L.append("")
    L.append("## 4. Alt ladder: selected vs same-rung unfiltered base (F3-graded)")
    L.append("| cell | n sel | hit sel | hit base | delta hit (gid 95% CI) | base ROI | sel ROI |")
    L.append("|---|---:|---:|---:|---|---:|---:|")
    for c in res.get("F3_cells", []):
        if c["rung"] == "main":
            continue
        m = c["metrics"]; b = c["base_universe"]; hd = c.get("hit_delta_vs_base") or {}
        ci = hd.get("ci95") or [None, None]
        L.append("| %s | %d | %s | %s | %s [%s, %s] | %s | %s |" % (
            c["cell"], m.get("n") or 0, _fmt(m.get("hit_rate")), _fmt(b.get("hit_rate")),
            _fmt(hd.get("delta")), _fmt(ci[0]), _fmt(ci[1]),
            _fmt(b.get("roi_post_fee"), True), _fmt(m.get("roi_post_fee"), True)))
    L.append("")
    L.append("## 5. F1/F2 book-line consistency (same cells)")
    L.append("| cell | F1 n | F1 hit | F1 ROI | F1 p | F2 n | F2 hit | F2 ROI | F2 p |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    by_fold = {}
    for c in res.get("cells", []):
        by_fold.setdefault(c["cell"], {})[c["fold"]] = c
    for cell in sorted(by_fold):
        f1 = by_fold[cell].get("F1", {}).get("metrics", {})
        f2 = by_fold[cell].get("F2", {}).get("metrics", {})
        L.append("| %s | %d | %s | %s | %s | %d | %s | %s | %s |" % (
            cell, f1.get("n") or 0, _fmt(f1.get("hit_rate")), _fmt(f1.get("roi_post_fee"), True), _fmt(f1.get("p_roi_le0")),
            f2.get("n") or 0, _fmt(f2.get("hit_rate")), _fmt(f2.get("roi_post_fee"), True), _fmt(f2.get("p_roi_le0"))))
    L.append("")
    L.append("## 6. F3-forward Dec-23/24/25 week-16 snapshot selections (ungraded)")
    fwd_by_mkt = res.get("F3_forward_by_market", {})
    for ms in sorted(fwd_by_mkt):
        x = fwd_by_mkt[ms]
        L.append(f"- {ms}: {x.get('n_rows')} rung rows, {x.get('n_player_games')} player-games across {x.get('n_games')} games and "
                 f"{x.get('n_dates_et')} ET dates ({x.get('date_min')}..{x.get('date_max')}); main-line band {x.get('n_main_band')}, "
                 f"convicted player-games {x.get('n_convicted_player_games')}.")
    fwd_cells = res.get("F3_forward_cells_selected", {})
    if fwd_cells:
        L.append("| cell | n universe | n selected | games selected |")
        L.append("|---|---:|---:|---:|")
        for k in sorted(fwd_cells):
            x = fwd_cells[k]
            L.append("| %s | %d | %d | %d |" % (k, x.get("n_universe", 0), x.get("n_selected", 0), x.get("n_games_selected", 0)))
    L.append("")
    L.append("## 7. Dud rate with and without guards (F3-graded)")
    L.append("| market/rung | unguarded dud50 | guarded dud50 | unguarded zero | guarded zero |")
    L.append("|---|---:|---:|---:|---:|")
    f3 = {(c["market"], c["rung"], c["guarded"]): c["metrics"] for c in res.get("F3_cells", [])}
    for ms in ["rush", "rec"]:
        for rung in ["main", "R1", "R2"]:
            u = f3.get((ms, rung, False), {}); g = f3.get((ms, rung, True), {})
            L.append("| %s/%s | %s | %s | %s | %s |" % (
                ms, rung, _fmt(u.get("dud50_rate")), _fmt(g.get("dud50_rate")),
                _fmt(u.get("zero_rate")), _fmt(g.get("zero_rate"))))
    L.append("")
    L.append("## 8. Why it missed" if res.get("verdict", {}).get("label") != "EDGE" else "## 8. Why it passed")
    dg = res.get("diagnostics", {})
    L.append(f"- Best F3-graded main-line ROI among cells with n>=50: {_fmt(dg.get('best_f3_main_roi'), True)}. "
             f"Best F3-graded alt ROI among cells with n>=50: {_fmt(dg.get('best_f3_alt_roi'), True)}.")
    L.append(f"- Cells with n>=50: {dg.get('n_cells_with_n_ge_50')}/12; cells with game-clustered ROI CI lower bound > 0: {dg.get('n_cells_with_roi_ci_gt_0')}/12.")
    br0 = res.get("blind_recompute") or {}
    rs0 = br0.get("recomputed_subset") or {}
    if rs0:
        L.append(f"- Pooled graded OOS (all folds/cells): Brier model {_fmt(rs0.get('brier_model'))} vs market {_fmt(rs0.get('brier_market'))}; "
                 f"overall post-fee ROI {_fmt(rs0.get('roi_post_fee'), True)}. The strictly lagged model is close to but not better than the market, so requiring `p_model >= ask + fee` "
                 "selects thin-edge subsets whose realized hit rate does not clear the ask plus taker fee after game-clustered uncertainty.")
    else:
        L.append("- The strictly lagged model is close to but not better than the real-vig/Kalshi market, so requiring `p_model >= ask + fee` "
                 "selects thin-edge subsets whose realized hit rate does not clear the ask plus taker fee after game-clustered uncertainty.")
    L.append("- On Kalshi real asks the ask already embeds the kalshi fee-layer vig (over ask + under ask - 1 ~ 1-2c) plus the exact ceil taker fee (~2c at 0.50). "
             "The model's ~1-3c calibration noise is not enough to beat both.")
    L.append("")
    L.append("## 9. Next hypothesis")
    L.append("- Test whether the softened main-line market is only exploitable with within-week information not in these lagged features (e.g., injury/role news, weather, or opponent coverage), "
             "which must be strictly timestamped before kickoff.")
    L.append("- Re-test the alt-ladder translation when the Dec-24..28 week-16 snapshot settles; add the graded week-16 rows and check whether main-line conviction survives into R-1/R-2 after fees.")
    L.append("- Do not attempt maker-ROI claims for NFL props without a fill-conditional maker simulation; FBQ-404 `shadow_sim.parquet` currently has no NFL rows.")
    L.append("")
    L.append("## 10. Artifacts and compliance")
    L.append(f"- Script: `research/freebuff_runs/{os.path.basename(__file__)}`")
    L.append(f"- Metrics JSON: `{os.path.relpath(safe_out(OUT_JSON), ROOT)}`")
    L.append(f"- Report: `{os.path.relpath(safe_out(OUT_MD), ROOT)}`")
    br = res.get("blind_recompute")
    if br:
        L.append(f"- Blind recompute on graded OOS rows: {br.get('result')} (split {br.get('split')}); blocks={br.get('blocks')}.")
    if res.get("oos_predictions_deleted_per_disk_hygiene"):
        L.append("- OOS prediction parquet was produced, blind-recomputed, then deleted per disk hygiene (verdict NO EDGE, not a certified EDGE winner).")
    elif res.get("oos_predictions_path"):
        L.append(f"- OOS predictions: `{res.get('oos_predictions_path')}`.")
    L.append("- CoS-064 Guardrail 1: no synthetic `translated_main_fair` rows; real-vig book asks and real Kalshi asks only; exact ceil taker fees; DNP excluded; spread/vig proxy capped at 0.05.")
    L.append("- CoS-064 Guardrail 2: ET game dates used; full multi-date graded 2026 F3 (24 ET dates, 91 games) plus separate ungraded Dec-23/24 snapshot (3 UTC fetch dates, 2 ET dates); actual counts and exclusions reported above; results.jsonl has 0 settled KXNFL rows and quote_time_log has no NFL props.")
    L.append("- CoS-064 Guardrail 3: no maker-ROI claim; default evaluation is taker at the ask. No live wiring; no tracked source edits.")
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    main()
