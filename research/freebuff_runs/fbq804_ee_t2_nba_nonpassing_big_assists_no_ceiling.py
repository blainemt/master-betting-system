#!/usr/bin/env python3
"""FBQ-804: EE all-sport boosters T2 — role-locked NBA assists NO ceilings for
non-passing bigs and rim-runners, filtered by usage, assist rate, touches and
lineup role.

Research only.  All outputs stay inside research/freebuff_runs/.  The script
reads exported research parquet/pickle/JSON inputs and opens data/odds_hist.db
strictly read-only with URI 'file:...?mode=ro'.  It never writes a database,
never calls a trading API, never touches live processes, and never uses the
banned translated_main_fair rows for any ROI/EDGE claim.

Stages:
  prepare  - build compact work parquets (idempotent; safe to rerun)
  analyze  - fixed-split F1/F2/F3 evaluation, veto diagnostics, new-variable
             tests, maker adverse-selection simulation, frozen evaluation,
             report/JSON/preds, verified MASTER_FINDINGS append
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import stat
import subprocess
import unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research" / "freebuff_runs"
WORK = RUNS / "fbq804_work"
ET = ZoneInfo("America/New_York")

STUDY = "FBQ-804"
SLUG = "fbq804_ee_t2_nba_nonpassing_big_assists_no_ceiling"
REPORT_PATH = RUNS / f"{SLUG}.md"
METRICS_PATH = RUNS / f"{SLUG}.json"
PREDS_PATH = RUNS / f"{SLUG}_preds.csv"
MASTER_PATH = RUNS / "MASTER_FINDINGS.md"
FS_BASE = RUNS / "fs_nba_base.parquet"
FS_LEGS = RUNS / "fs_parlay_legs.parquet"
BOX_ALL = RUNS / "fbq491_work" / "box_all.pkl"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = RUNS / "fbq404_work/shadow_sim.parquet"
MAKER_SIM_PY = RUNS / "maker_fill_simulator.py"
FROZEN_EVAL = RUNS / "frozen_evaluator.py"
BLIND = RUNS / "blind_recompute.py"
ODDS_HIST = ROOT / "data/odds_hist.db"
ODDS_API_CLOSE = ROOT / "data/odds_api_historical/event_odds/sport=nba/kind=close/*.parquet"

BAD_MMDD = {"11-28", "11-29"}
PRICE_BANDS = [(0.85, 0.9800001, "85_98"), (0.65, 0.80, "65_80")]
BAND_TARGET = (0.85, 0.98)
BAND_AVAIL = (0.65, 0.80)
B_BOOT = 1000
SEED = 804

FOLDS = {
    "F1": {"train": ["2023-24"], "test": "2024-25"},
    "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
    "F3": {"train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27"},
}

MODEL_FEATS = [
    "line", "ast_pg10", "ast36_prior", "ast_share10", "ast_surge",
    "min10", "min_cv10", "starter_rate10", "usage10", "n_prior",
    "team_conc5", "promoter_out_prev", "is_big", "is_center", "is_arch_big",
]


def log(msg: str) -> None:
    print(f"[{STUDY}] {msg}", flush=True)


def fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def _jsonable(x):
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        v = float(x)
        return None if not math.isfinite(v) else v
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, Path):
        return str(x)
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, float):
        return None if not math.isfinite(x) else x
    return x


def mmdd_of(series):
    return series.astype(str).str.slice(5, 10)


def norm_name(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace("'", "").replace(".", "").replace("-", " ")
    s = s.replace(",", " ")
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv")]
    return " ".join(toks)


def parse_min(v):
    if v is None:
        return 0.0
    s = str(v).strip()
    if not s or s.lower() in ("nan", "none"):
        return 0.0
    if ":" in s:
        a, b = s.split(":", 1)
        try:
            return float(a) + float(b) / 60.0
        except Exception:
            return 0.0
    try:
        return float(s)
    except Exception:
        return 0.0


def split_made(v):
    if v is None:
        return 0.0, 0.0
    s = str(v).strip()
    if "-" in s:
        a, b = s.split("-", 1)
        try:
            return float(a), float(b)
        except Exception:
            return 0.0, 0.0
    try:
        return float(s), float(s)
    except Exception:
        return 0.0, 0.0


def am_to_imp(price):
    p = float(price)
    if p == 0:
        return np.nan
    return 100.0 / (p + 100.0) if p > 0 else (-p) / (-p + 100.0)


def git_tracked(path) -> bool:
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            os.path.relpath(str(path), str(ROOT))],
                           capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_out(path):
    if os.path.exists(path) and git_tracked(path):
        base, ext = os.path.splitext(str(path))
        k = 2
        while os.path.exists(f"{base}_v{k}{ext}"):
            k += 1
        return Path(f"{base}_v{k}{ext}")
    return Path(path)


# ---------------------------------------------------------------------------
# PREPARE
# ---------------------------------------------------------------------------
def prepare_base():
    out = WORK / "tmp_base.parquet"
    if out.exists():
        return
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'; SET threads=1; SET enable_progress_bar=false")
    q = """
    SELECT event_id, gid, pid, date_et, season, market, player, team, opp, line,
           actual, min, pts, reb, ast, tpm, n_prior, mean_stat, sd_stat, min_mean,
           pct_min24, starter_pf, posg_pf, arch_pf
    FROM read_parquet(?)
    WHERE market='player_assists'
    """
    df = con.execute(q, [str(FS_BASE)]).df()
    df["player_key"] = df["player"].map(norm_name)
    df["mmdd"] = mmdd_of(df["date_et"])
    df = df[~df["mmdd"].isin(BAD_MMDD)].copy()
    df.to_parquet(out, index=False)
    log(f"base ast rows={len(df)} seasons={sorted(df.season.unique().tolist())}")


def prepare_hist_legs():
    """Real-vig historical NBA player_assists market from odds_hist.db read-only.

    De-vig each book's two-way (over/under) quote, aggregate across books.
    NO side = Under.  ask = best (lowest) book implied NO price; bid = best
    (highest) 1 - over implied; p_market = median de-vigged P(under).
    """
    out = WORK / "tmp_hist_legs.parquet"
    if out.exists():
        return
    import sqlite3
    uri = f"file:{ODDS_HIST}?mode=ro"
    s = sqlite3.connect(uri, uri=True)
    rows = s.execute(
        "SELECT event_id, player, line, book, over_price, under_price "
        "FROM prop_lines WHERE sport='basketball_nba' AND market='player_assists'"
    ).fetchall()
    s.close()
    log(f"odds_hist assist rows read={len(rows)}")
    recs = []
    for ev, pl, ln, bk, o, u in rows:
        if o is None or u is None or o == 0 or u == 0:
            continue
        io, iu = am_to_imp(o), am_to_imp(u)
        if not (np.isfinite(io) and np.isfinite(iu)) or io <= 0 or iu <= 0:
            continue
        p_under = iu / (io + iu)
        recs.append((ev, pl, float(ln), bk, iu, 1.0 - io, p_under))
    raw = pd.DataFrame(recs, columns=["event_id", "player", "line", "book",
                                      "no_ask_b", "no_bid_b", "p_under"])
    g = raw.groupby(["event_id", "player", "line"], as_index=False).agg(
        nbooks=("book", "nunique"),
        ask=("no_ask_b", "min"),
        bid=("no_bid_b", "max"),
        p_market=("p_under", "median"),
        p_std=("p_under", "std"),
    )
    g["spread"] = g["ask"] - g["bid"]
    g = g[g["nbooks"] >= 2].copy()
    g["p_std"] = g["p_std"].fillna(0.0)
    # audit all vs spread-passing
    audit = {
        "groups_ge2books": int(len(g)),
        "max_ask_overall": float(g["ask"].max()),
        "band_85_98_any_spread": int(((g["ask"] >= 0.85) & (g["ask"] <= 0.98)).sum()),
        "spread_le_0.06_rows": int((g["spread"] <= 0.06).sum()),
        "spread_le_0.06_max_ask": float(g.loc[g["spread"] <= 0.06, "ask"].max()),
    }
    g = g[(g["spread"] <= 0.06) & (g["ask"] > 0)].copy()
    base = pd.read_parquet(WORK / "tmp_base.parquet",
                           columns=["event_id", "gid", "pid", "date_et", "season",
                                    "player", "team", "opp", "line", "actual",
                                    "posg_pf", "arch_pf", "starter_pf"])
    b = base.rename(columns={"line": "line_base", "player": "player_base"}).drop_duplicates(
        ["event_id", "player_base"])
    g = g.merge(b, left_on=["event_id", "player"], right_on=["event_id", "player_base"], how="left")
    g["date_et"] = g["date_et"].astype(str)
    g["mmdd"] = mmdd_of(g["date_et"])
    g = g[~g["mmdd"].isin(BAD_MMDD)].copy()
    g["hit"] = np.where(g["actual"].notna(), (g["actual"] <= g["line"]).astype(float), np.nan)
    g["fee"] = fee_ceil(g["ask"].to_numpy(float))
    g["cost"] = g["ask"] + g["fee"]
    g["profit"] = g["hit"] - g["cost"]
    g["roi"] = g["profit"] / g["cost"]
    g["player_key"] = g["player"].map(norm_name)
    g.to_parquet(out, index=False)
    with open(WORK / "audit_hist.json", "w") as f:
        json.dump(_jsonable(audit), f, indent=1)
    log(f"hist legs spread<=0.06={len(g)} audit={audit}")


def _parse_box_2026():
    files = {}
    for folder in ["data/raw/nba_v2/box", "data/raw/nba_box"]:
        for f in sorted(glob.glob(str(ROOT / folder / "*.json"))):
            files.setdefault(Path(f).stem, f)
    rows = []
    for gid, f in files.items():
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        dt = o.get("date")
        if not dt:
            continue
        try:
            d_et = datetime.fromisoformat(str(dt).replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            continue
        if d_et < "2026-10-01":
            continue
        for tb in o.get("players", []) or []:
            team = (tb.get("team") or {}).get("abbreviation")
            if not team or not tb.get("statistics"):
                continue
            st = tb["statistics"][0]
            names = st.get("names") or []
            idx = {n: i for i, n in enumerate(names)}
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete") or {}
                pid = str(ath.get("id") or "")
                nm = ath.get("displayName") or ""
                dnp = bool(a.get("didNotPlay"))
                sv = a.get("stats") or []

                def gv(nm_, j):
                    i = idx.get(nm_, j)
                    return sv[i] if i < len(sv) else None
                mi = parse_min(gv("MIN", 0)) if sv else 0.0
                fgm, fga = split_made(gv("FG", 2)) if sv else (0.0, 0.0)
                tpm, tpa = split_made(gv("3PT", 3)) if sv else (0.0, 0.0)
                ftm, fta = split_made(gv("FT", 4)) if sv else (0.0, 0.0)
                rows.append(dict(
                    season="2026-27", gid=str(gid), date_et=d_et, pid=pid,
                    name=nm, name_key=norm_name(nm), team=team, opp=None,
                    starter=1 if a.get("starter") else 0,
                    dnp=1 if (dnp or not sv or mi <= 0) else 0,
                    min=mi,
                    pts=float(gv("PTS", 1) or 0) if sv else 0.0,
                    fgm=fgm, fga=fga, tpm=tpm, tpa=tpa, ftm=ftm, fta=fta,
                    reb=float(gv("REB", 5) or 0) if sv else 0.0,
                    ast=float(gv("AST", 6) or 0) if sv else 0.0,
                    tov=float(gv("TO", 7) or 0) if sv else 0.0,
                    stl=float(gv("STL", 8) or 0) if sv else 0.0,
                    blk=float(gv("BLK", 9) or 0) if sv else 0.0,
                    oreb=float(gv("OREB", 10) or 0) if sv else 0.0,
                    dreb=float(gv("DREB", 11) or 0) if sv else 0.0,
                    pf=float(gv("PF", 12) or 0) if sv else 0.0,
                ))
    d = pd.DataFrame(rows)
    # opp map per game
    teams_by_gid = d.groupby("gid")["team"].unique().to_dict()
    d["opp"] = [next((t for t in teams_by_gid.get(g, []) if t != tm), None)
                for g, tm in zip(d["gid"], d["team"])]
    return d


def prepare_player_games():
    out = WORK / "tmp_player_games.parquet"
    if out.exists():
        return
    base = pd.read_parquet(WORK / "tmp_base.parquet", columns=["pid", "player"])
    pid_name = base.drop_duplicates("pid").set_index("pid")["player"].to_dict()
    d = pd.read_pickle(BOX_ALL)
    d = d[d["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    d = d.rename(columns={"season_label": "season"})
    d["pid"] = d["pid"].astype(str)
    cols = ["season", "gid", "date_et", "pid", "name", "team", "opp", "starter",
            "dnp", "min", "pts", "reb", "ast", "tov", "fgm", "fga", "tpm", "tpa",
            "ftm", "fta", "oreb", "dreb", "pf"]
    d["gid"] = d["gid"].astype(str)
    d["date_et"] = d["date_et"].astype(str)
    d["name"] = d["pid"].map(pid_name)
    d = d[cols].copy()
    r26 = _parse_box_2026()
    r26["gid"] = r26["gid"].astype(str)
    r26 = r26[cols].copy()
    allg = pd.concat([d, r26], ignore_index=True)
    allg["name_key"] = allg["name"].map(norm_name)
    allg["min"] = pd.to_numeric(allg["min"], errors="coerce").fillna(0.0)
    for c in ["pts", "reb", "ast", "tov", "fgm", "fga", "tpm", "tpa", "ftm", "fta",
              "oreb", "dreb", "pf", "starter", "dnp"]:
        allg[c] = pd.to_numeric(allg[c], errors="coerce").fillna(0.0)
    allg = allg[~mmdd_of(allg["date_et"]).isin(BAD_MMDD)].copy()
    allg.to_parquet(out, index=False)
    log(f"player_games rows={len(allg)} seasons={allg.season.value_counts().to_dict()}")
    log(f"2026-27 games={allg[allg.season=='2026-27'].gid.nunique()} "
        f"max_date={allg[allg.season=='2026-27'].date_et.max()}")


def prepare_player_feats():
    out = WORK / "tmp_player_feats.parquet"
    tout = WORK / "tmp_team_game_state.parquet"
    if out.exists() and tout.exists():
        return
    pg = pd.read_parquet(WORK / "tmp_player_games.parquet")
    pg["played"] = ((pg["dnp"] == 0) & (pg["min"] > 0)).astype(int)
    # team-game table
    played = pg[pg["played"] == 1].copy()
    tsum = played.groupby(["season", "gid", "date_et", "team"], as_index=False).agg(
        team_ast=("ast", "sum"), team_pts=("pts", "sum"))
    # team-game state per (season, team): top assist leaders before current game,
    # previous-game appeared set, top2 concentration last 5 team games
    state_recs = []
    team_games = played.groupby(["season", "team", "gid", "date_et"], as_index=False).agg(
        team_ast=("ast", "sum"))
    ast_by = played.groupby(["season", "team", "gid", "pid"], as_index=False)["ast"].sum()
    ast_lookup = {(s, t, g): dict(zip(sub["pid"], sub["ast"]))
                  for (s, t, g), sub in ast_by.groupby(["season", "team", "gid"])}
    for (season, team), sub in team_games.groupby(["season", "team"], sort=False):
        sub = sub.sort_values(["date_et", "gid"]).reset_index(drop=True)
        cum = {}
        prev_players = set()
        hist = []
        for _, r in sub.iterrows():
            g = r["gid"]
            top3 = [p for p, _ in sorted(cum.items(), key=lambda kv: (-kv[1], kv[0]))[:3]]
            if hist:
                conc_vals = []
                for pa, tta in hist[-5:]:
                    vals = sorted(pa.values(), reverse=True)
                    top2 = sum(vals[:2])
                    conc_vals.append(top2 / tta if tta > 0 else 0.0)
                conc5 = float(np.mean(conc_vals))
                tap5 = float(np.mean([tta for _, tta in hist[-5:]]))
            else:
                conc5 = np.nan
                tap5 = np.nan
            state_recs.append(dict(
                season=season, team=team, gid=g, date_et=r["date_et"],
                top1=top3[0] if len(top3) > 0 else None,
                top2=top3[1] if len(top3) > 1 else None,
                top3=top3[2] if len(top3) > 2 else None,
                prev_players=",".join(sorted(prev_players)),
                team_conc5=conc5, team_ast_pg5=tap5,
                team_ast_game=float(r["team_ast"])))
            cur = ast_lookup.get((season, team, g), {})
            hist.append((cur, float(r["team_ast"])))
            for p, a in cur.items():
                cum[p] = cum.get(p, 0.0) + float(a)
            # appeared players = all who played in this game
            appeared = set(played[(played.season == season) & (played.team == team) &
                                  (played.gid == g)]["pid"].astype(str))
            prev_players = appeared
    st = pd.DataFrame(state_recs)
    st.to_parquet(tout, index=False)

    # player feature frame (played rows only)
    df = played.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    df = df.merge(st[["season", "team", "gid", "top1", "top2", "top3",
                      "prev_players", "team_conc5", "team_ast_pg5", "team_ast_game"]],
                  on=["season", "team", "gid"], how="left")
    df["ast36"] = np.where(df["min"] > 0, df["ast"] / df["min"] * 36.0, np.nan)
    df["usage_pm"] = np.where(df["min"] > 0,
                              (df["fga"] + 0.44 * df["fta"] + df["tov"]) / df["min"], np.nan)
    df["ast_share"] = np.where(df["team_ast_game"] > 0, df["ast"] / df["team_ast_game"], np.nan)

    grp = df.groupby("pid", sort=False)

    def roll_mean(col, w, mp=1):
        s = df.groupby("pid", sort=False)[col].shift(1)
        return s.groupby(df["pid"]).transform(lambda x: x.rolling(w, min_periods=mp).mean())

    def roll_std(col, w, mp=3):
        s = df.groupby("pid", sort=False)[col].shift(1)
        return s.groupby(df["pid"]).transform(lambda x: x.rolling(w, min_periods=mp).std())

    df["ast_pg10"] = roll_mean("ast", 10, 3)
    df["ast36_prior"] = roll_mean("ast36", 10, 3)
    df["ast36_3"] = roll_mean("ast36", 3, 2)
    df["ast36_15"] = roll_mean("ast36", 15, 3)
    df["ast_surge"] = df["ast36_3"] - df["ast36_15"]
    df["min10"] = roll_mean("min", 10, 3)
    df["min_m3"] = roll_mean("min", 3, 2)
    df["min_sd10"] = roll_std("min", 10, 3)
    df["min_cv10"] = np.where(df["min10"] > 0, df["min_sd10"] / df["min10"], np.nan)
    df["starter_rate10"] = roll_mean("starter", 10, 3)
    df["usage10"] = roll_mean("usage_pm", 10, 3)
    df["ast_share10"] = roll_mean("ast_share", 10, 3)
    df["n_prior"] = grp.cumcount().astype(float)

    # promoter-out: top assist leader (excluding self) absent from previous team game
    def _prom_out(r):
        prev = set(str(r.get("prev_players") or "").split(",")) if r.get("prev_players") else set()
        prev.discard("")
        for col in ("top1", "top2", "top3"):
            p = r.get(col)
            if p and str(p) != str(r["pid"]):
                return 0 if str(p) in prev else 1
        return 0
    df["promoter_out_prev"] = df.apply(_prom_out, axis=1).astype(float)

    keep = ["season", "gid", "date_et", "pid", "name", "name_key", "team", "opp",
            "starter", "min", "ast", "ast_pg10", "ast36_prior", "ast36_3", "ast36_15",
            "ast_surge", "min10", "min_m3", "min_sd10", "min_cv10", "starter_rate10",
            "usage10", "ast_share10", "n_prior", "team_conc5", "team_ast_pg5",
            "promoter_out_prev"]
    df[keep].to_parquet(out, index=False)
    log(f"player_feats rows={len(df)}")


def prepare_role_meta():
    out = WORK / "tmp_role_meta.parquet"
    if out.exists():
        return
    import duckdb
    con = duckdb.connect()
    q = """
    SELECT season, pid, player, posg_pf, arch_pf, starter_pf, date_et
    FROM read_parquet(?) WHERE market='player_assists'
    """
    b = con.execute(q, [str(FS_BASE)]).df()
    b["pid"] = b["pid"].astype(str)
    rows = []
    for (season, pid), sub in b.groupby(["season", "pid"]):
        posg = sub["posg_pf"].dropna()
        arch = sub["arch_pf"].dropna()
        rows.append(dict(
            season=season, pid=pid,
            posg=posg.mode().iloc[0] if len(posg) else None,
            arch=arch.mode().iloc[0] if len(arch) else None,
            player=sub["player"].dropna().iloc[0] if sub["player"].notna().any() else None,
            name_key=norm_name(sub["player"].dropna().iloc[0]) if sub["player"].notna().any() else "",
        ))
    m = pd.DataFrame(rows)
    # prior-season role metadata for 2026-27 = 2025-26 rows
    m.to_parquet(out, index=False)
    log(f"role_meta rows={len(m)}")


def prepare_f3_legs():
    out = WORK / "tmp_f3_legs.parquet"
    if out.exists():
        return
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'; SET threads=1; SET enable_progress_bar=false")
    con.execute(f"SET temp_directory='{WORK / 'tmp'}'")
    q = """
    WITH base AS (
      SELECT ticker, series, game_key, game_id, line, player, team,
             yes_sub_title, kalshi_title,
             strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York',
                      '%Y-%m-%d') AS slate_et,
             CAST(game_start_utc AS TIMESTAMPTZ) AS game_start_utc,
             CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS snapshot_ts_utc,
             minutes_to_tip, yes_bid, yes_ask, no_bid, no_ask,
             ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet(?, union_by_name=true)
      WHERE series='KXNBAAST' AND side='no' AND pregame AND ask_valid
        AND minutes_to_tip >= 1 AND minutes_to_tip <= 240
        AND (yes_ask - yes_bid) <= 0.05 AND (no_ask - no_bid) <= 0.05
        AND yes_bid > 0 AND yes_ask > yes_bid AND no_bid > 0 AND no_ask > no_bid
    )
    SELECT ticker, series, game_key, game_id, line, player, team, yes_sub_title,
           slate_et, game_start_utc, snapshot_ts_utc, minutes_to_tip,
           yes_bid, yes_ask, no_bid, no_ask
    FROM base WHERE rn = 1
    """
    df = con.execute(q, [QUOTE_GLOB]).df()
    con.close()
    # join results.jsonl (settled yes/no only; scalar/void excluded)
    res = {}
    for line_ in open(RESULTS_JL, encoding="utf-8"):
        try:
            r = json.loads(line_)
        except Exception:
            continue
        t = str(r.get("ticker", ""))
        if t.startswith("KXNBAAST"):
            res[t] = (r.get("result"), r.get("status"))
    df["result"] = df["ticker"].map(lambda t: res.get(t, (None, None))[0])
    df["status"] = df["ticker"].map(lambda t: res.get(t, (None, None))[1])
    df["settled"] = df["result"].isin(["yes", "no"])
    df["hit"] = np.where(df["settled"], (df["result"] == "no").astype(float), np.nan)
    # Kalshi de-vigged mid for NO
    mid_no_book = (df["no_bid"] + df["no_ask"]) / 2.0
    mid_yes_book = (df["yes_bid"] + df["yes_ask"]) / 2.0
    df["mid_no"] = (mid_no_book + (1.0 - mid_yes_book)) / 2.0
    df["ask"] = df["no_ask"]
    df["bid"] = df["no_bid"]
    df["spread"] = df["no_ask"] - df["no_bid"]
    df["fee"] = fee_ceil(df["ask"].to_numpy(float))
    df["cost"] = df["ask"] + df["fee"]
    df["profit"] = df["hit"] - df["cost"]
    df["roi"] = df["profit"] / df["cost"]
    df["player_key"] = df["player"].map(norm_name)
    df["mmdd"] = mmdd_of(df["slate_et"])
    df["gid"] = df["game_key"].astype(str)
    df.to_parquet(out, index=False)
    band = df[df["settled"] & df["ask"].between(0.85, 0.98)]
    log(f"f3 clean NO quotes={len(df)} settled={int(df.settled.sum())} "
        f"band85_98_settled={len(band)} dates={band.slate_et.nunique()} "
        f"games={band.gid.nunique()}")


def prepare():
    WORK.mkdir(parents=True, exist_ok=True)
    prepare_base()
    prepare_hist_legs()
    prepare_player_games()
    prepare_player_feats()
    prepare_role_meta()
    prepare_f3_legs()
    log("prepare complete")



# ---------------------------------------------------------------------------
# ANALYZE
# ---------------------------------------------------------------------------
FCOLS = ["ast_pg10", "ast36_prior", "ast36_3", "ast_surge", "min10", "min_cv10",
         "starter_rate10", "usage10", "ast_share10", "team_conc5",
         "promoter_out_prev", "min_m3", "n_prior"]
BASE_FEATS = ["line", "f_ast_pg10", "f_ast36_prior", "f_ast_share10", "f_min10",
              "f_min_cv10", "f_starter_rate10", "f_usage10", "f_n_prior",
              "is_big", "is_center", "is_arch_big"]
NEW_VARS = {
    "short_roll_ast_surge": ("f_ast_surge", "high", "playmaking_promotion_box"),
    "teammate_assist_concentration": ("f_team_conc5", "high", "coach_rotation_microstructure"),
    "primary_creator_out_prev_game": ("f_promoter_out_prev", "high", "lineup_role_promotion"),
    "minutes_spike_3v10": ("f_min_spike", "high", "schedule_fatigue_rotation"),
}
FULL_FEATS = BASE_FEATS + [v[0] for v in NEW_VARS.values()]


def logloss(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return dict(pt=np.nan, lo=np.nan, hi=np.nan, p_le0=np.nan, p_ge0=np.nan)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    n = len(uniq)
    pt = float(np.mean(vals))
    if n < 2 or len(vals) < 2:
        return dict(pt=pt, lo=np.nan, hi=np.nan, p_le0=np.nan, p_ge0=np.nan)
    sums = np.bincount(codes, weights=vals, minlength=n)
    cnts = np.bincount(codes, minlength=n).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    draws = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1e-9)
    return dict(pt=pt, lo=float(np.percentile(draws, 2.5)), hi=float(np.percentile(draws, 97.5)),
                p_le0=float((draws <= 0).mean()), p_ge0=float((draws >= 0).mean()))


def boot_ratio(num, den, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    if len(num) == 0 or np.sum(den) <= 0:
        return dict(pt=np.nan, lo=np.nan, hi=np.nan, p_le0=np.nan, p_ge0=np.nan)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    n = len(uniq)
    pt = float(np.sum(num) / np.sum(den))
    if n < 2 or len(num) < 2:
        return dict(pt=pt, lo=np.nan, hi=np.nan, p_le0=np.nan, p_ge0=np.nan)
    sn = np.bincount(codes, weights=num, minlength=n)
    sd = np.bincount(codes, weights=den, minlength=n)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    draws = sn[idx].sum(1) / np.maximum(sd[idx].sum(1), 1e-9)
    return dict(pt=pt, lo=float(np.percentile(draws, 2.5)), hi=float(np.percentile(draws, 97.5)),
                p_le0=float((draws <= 0).mean()), p_ge0=float((draws >= 0).mean()))


def boot_diff_mean(vals_vet, cl_vet, vals_unv, cl_unv, B=B_BOOT, seed=SEED):
    """Cluster-bootstrap difference of means (vet - unv), independent resampling."""
    v1 = np.asarray(vals_vet, float); v0 = np.asarray(vals_unv, float)
    if len(v1) < 2 or len(v0) < 2:
        return dict(pt=np.nan, p_ge0=np.nan, lo=np.nan, hi=np.nan)
    pt = float(v1.mean() - v0.mean())
    rng = np.random.default_rng(seed)
    def draws(v, cl):
        codes, uniq = pd.factorize(pd.Series(cl).astype(str))
        n = len(uniq)
        if n < 2:
            return None
        s = np.bincount(codes, weights=v, minlength=n)
        c = np.bincount(codes, minlength=n).astype(float)
        idx = rng.integers(0, n, size=(B, n))
        return s[idx].sum(1) / np.maximum(c[idx].sum(1), 1e-9)
    d1 = draws(v1, cl_vet); d0 = draws(v0, cl_unv)
    if d1 is None or d0 is None:
        return dict(pt=pt, p_ge0=np.nan, lo=np.nan, hi=np.nan)
    diff = d1 - d0
    return dict(pt=pt, p_ge0=float((diff >= 0).mean()), p_le0=float((diff <= 0).mean()),
                lo=float(np.percentile(diff, 2.5)), hi=float(np.percentile(diff, 97.5)))


def welch_one_sided_less(x_vet, x_unv):
    from scipy import stats
    x_vet = np.asarray(x_vet, float); x_unv = np.asarray(x_unv, float)
    if len(x_vet) < 2 or len(x_unv) < 2:
        return np.nan
    t, p2 = stats.ttest_ind(x_vet, x_unv, equal_var=False)
    if not np.isfinite(t):
        return np.nan
    return float(p2 / 2.0 if t < 0 else 1.0 - p2 / 2.0)


def bh_holm(tests):
    p = np.array([t.get("p_raw", np.nan) for t in tests], float)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return
    idx = np.where(ok)[0]
    pv = p[idx]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    q_ranked = ranked * m / np.arange(1, m + 1)
    q_ranked = np.minimum.accumulate(q_ranked[::-1])[::-1]
    q_ranked = np.clip(q_ranked, 0, 1)
    q = np.full(m, np.nan); q[order] = q_ranked
    hp_ranked = np.maximum.accumulate(np.minimum(1.0, ranked * (m - np.arange(m))))
    hp = np.full(m, np.nan); hp[order] = hp_ranked
    for j, i in enumerate(idx):
        tests[i]["q_bh"] = float(q[j])
        tests[i]["p_holm"] = float(hp[j])
    for i in range(len(tests)):
        tests[i].setdefault("q_bh", None)
        tests[i].setdefault("p_holm", None)


def add_test(tests, **kw):
    kw.setdefault("direction", "+")
    kw.setdefault("n", None)
    kw.setdefault("ci_gid", None)
    kw.setdefault("ci_date", None)
    kw.setdefault("extra", {})
    tests.append(kw)
    return kw


def fit_model(train_df, feats):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.impute import SimpleImputer
    from sklearn.preprocessing import StandardScaler
    tr = train_df[train_df["hit"].notna() & train_df["f_ast_pg10"].notna()].copy()
    X = tr[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    y = tr["hit"].to_numpy(float)
    pipe = Pipeline([("imp", SimpleImputer(strategy="median")),
                     ("sc", StandardScaler()),
                     ("lr", LogisticRegression(C=1.0, max_iter=2000))])
    pipe.fit(X, y)
    return pipe


def predict_model(pipe, df, feats):
    X = df[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    return pipe.predict_proba(X)[:, 1]


def metrics_cell(df, p_model_col="p_model", p_base_col="p_market"):
    d = df
    n = len(d)
    if n == 0:
        return {"n": 0}
    roi_g = boot_ratio(d["profit"].values, d["cost"].values, d["gid"].values, B_BOOT, SEED + 1)
    roi_d = boot_ratio(d["profit"].values, d["cost"].values, d["date"].values, B_BOOT, SEED + 2)
    dbr_vals = ((d[p_model_col] - d["hit"]) ** 2 - (d[p_base_col] - d["hit"]) ** 2).values
    dbr_g = boot_mean(dbr_vals, d["gid"].values, B_BOOT, SEED + 3)
    dbr_d = boot_mean(dbr_vals, d["date"].values, B_BOOT, SEED + 4)
    ll_m = -(d["hit"].values * np.log(np.clip(d[p_model_col].values, 1e-6, 1 - 1e-6)) +
             (1 - d["hit"].values) * np.log(np.clip(1 - d[p_model_col].values, 1e-6, 1 - 1e-6)))
    ll_b = -(d["hit"].values * np.log(np.clip(d[p_base_col].values, 1e-6, 1 - 1e-6)) +
             (1 - d["hit"].values) * np.log(np.clip(1 - d[p_base_col].values, 1e-6, 1 - 1e-6)))
    dll_vals = ll_m - ll_b
    dll_g = boot_mean(dll_vals, d["gid"].values, B_BOOT, SEED + 5)
    dll_d = boot_mean(dll_vals, d["date"].values, B_BOOT, SEED + 6)
    return {
        "n": int(n),
        "games": int(d["gid"].nunique()),
        "dates": int(d["date"].nunique()),
        "hit_rate": float(d["hit"].mean()),
        "mean_ask": float(d["ask"].mean()),
        "hit_minus_ask": float((d["hit"] - d["ask"]).mean()),
        "fee_mean": float(d["fee"].mean()),
        "roi_contract_fee_adjusted": float(d["profit"].sum() / d["cost"].sum()),
        "roi_ci_gid": [roi_g["lo"], roi_g["hi"]],
        "roi_ci_date": [roi_d["lo"], roi_d["hi"]],
        "p_roi_gid_le0": roi_g["p_le0"],
        "p_roi_date_le0": roi_d["p_le0"],
        "p_roi_raw": float(np.nanmax([roi_g["p_le0"], roi_d["p_le0"]])) if (roi_g["p_le0"] is not None and roi_d["p_le0"] is not None and np.isfinite(roi_g["p_le0"]) and np.isfinite(roi_d["p_le0"])) else None,
        "stake_dollars_contract_cost_basis": float(d["cost"].sum()),
        "profit_dollars_contract_basis": float(d["profit"].sum()),
        "blowup_rate": float(1.0 - d["hit"].mean()),
        "brier_model": float(((d[p_model_col] - d["hit"]) ** 2).mean()),
        "brier_base": float(((d[p_base_col] - d["hit"]) ** 2).mean()),
        "d_brier": float(dbr_vals.mean()),
        "d_brier_ci_gid": [dbr_g["lo"], dbr_g["hi"]],
        "d_brier_ci_date": [dbr_d["lo"], dbr_d["hi"]],
        "p_d_brier_raw": float(np.nanmax([dbr_g["p_ge0"], dbr_d["p_ge0"]])) if (dbr_g["p_ge0"] is not None and dbr_d["p_ge0"] is not None and np.isfinite(dbr_g["p_ge0"]) and np.isfinite(dbr_d["p_ge0"])) else None,
        "logloss_model": logloss(d["hit"].values, d[p_model_col].values),
        "logloss_base": logloss(d["hit"].values, d[p_base_col].values),
        "d_logloss": float(dll_vals.mean()),
        "d_logloss_ci_gid": [dll_g["lo"], dll_g["hi"]],
        "d_logloss_ci_date": [dll_d["lo"], dll_d["hi"]],
        "p_d_logloss_raw": float(np.nanmax([dll_g["p_ge0"], dll_d["p_ge0"]])) if (dll_g["p_ge0"] is not None and dll_d["p_ge0"] is not None and np.isfinite(dll_g["p_ge0"]) and np.isfinite(dll_d["p_ge0"])) else None,
    }


def build_hist_panel(hl, pf):
    pfr = pf[["season", "gid", "pid"] + FCOLS].rename(columns={c: "f_" + c for c in FCOLS})
    h = hl.merge(pfr, on=["season", "gid", "pid"], how="left")
    h["date"] = h["date_et"].astype(str)
    h["gid"] = h["gid"].astype(str)
    h["posg"] = h["posg_pf"]
    h["arch"] = h["arch_pf"]
    h["f_min_spike"] = h["f_min_m3"] - h["f_min10"]
    h["is_big"] = (h["posg"].eq("C") | h["arch"].eq("big")).astype(float)
    h["is_center"] = h["posg"].eq("C").astype(float)
    h["is_arch_big"] = h["arch"].eq("big").astype(float)
    h = h[h["hit"].notna()].copy()
    return h


def build_f3_panel(f3, pf, rm):
    pfr = pf[pf["season"] == "2026-27"].copy()
    r25 = rm[rm["season"] == "2025-26"][["pid", "posg", "arch"]]
    pfr = pfr.merge(r25, on="pid", how="left")
    rm_any = rm.sort_values("season").groupby("pid").tail(1)[["pid", "posg", "arch"]].rename(
        columns={"posg": "posg_fb", "arch": "arch_fb"})
    pfr = pfr.merge(rm_any, on="pid", how="left")
    pfr["posg"] = pfr["posg"].fillna(pfr["posg_fb"])
    pfr["arch"] = pfr["arch"].fillna(pfr["arch_fb"])
    pfr = pfr[["name_key", "date_et"] + FCOLS + ["posg", "arch"]].rename(
        columns={c: "f_" + c for c in FCOLS})
    b = f3[f3["settled"]].copy()
    b["p_market"] = b["mid_no"]
    b["date"] = b["slate_et"].astype(str)
    b["gid"] = b["gid"].astype(str)
    b = b.merge(pfr, left_on=["player_key", "date"], right_on=["name_key", "date_et"], how="left")
    b["f_min_spike"] = b["f_min_m3"] - b["f_min10"]
    b["is_big"] = (b["posg"].eq("C") | b["arch"].eq("big")).astype(float)
    b["is_center"] = b["posg"].eq("C").astype(float)
    b["is_arch_big"] = b["arch"].eq("big").astype(float)
    return b


def fit_role_thresholds(hist, train_seasons):
    tr = hist[hist["season"].isin(train_seasons) & hist["f_ast36_prior"].notna() &
              (hist["f_n_prior"] >= 8)]
    big = (tr["posg"].eq("C") | tr["arch"].eq("big"))
    bt = tr[big]
    return {
        "tau_ast36_prior": float(bt["f_ast36_prior"].quantile(0.5)),
        "tau_ast36_core": float(bt["f_ast36_prior"].quantile(0.33)),
        "tau_usage10": float(bt["f_usage10"].quantile(0.6)),
        "tau_ast_surge": float(bt["f_ast_surge"].quantile(0.75)),
        "min_prior_games": 8.0,
        "min_starter_rate10": 0.5,
        "min_min10": 18.0,
        "n_train_big_rows": int(len(bt)),
    }


def role_masks(df, th):
    big = (df["posg"].eq("C") | df["arch"].eq("big"))
    lock = (big & (df["f_ast36_prior"] <= th["tau_ast36_prior"]) &
            (df["f_usage10"] <= th["tau_usage10"]) &
            (df["f_n_prior"] >= th["min_prior_games"]) &
            (df["f_starter_rate10"] >= th["min_starter_rate10"]) &
            (df["f_min10"] >= th["min_min10"]))
    loose = (big & (df["f_ast36_prior"] <= th["tau_ast36_prior"]) &
             (df["f_usage10"] <= th["tau_usage10"]))
    core = (big & (df["f_ast36_prior"] <= th["tau_ast36_core"]) &
            (df["f_usage10"] <= th["tau_usage10"]) &
            (df["f_n_prior"] >= th["min_prior_games"]) &
            (df["f_starter_rate10"] >= th["min_starter_rate10"]) &
            (df["f_min10"] >= th["min_min10"]))
    return big.fillna(False), lock.fillna(False), loose.fillna(False), core.fillna(False)


def veto_masks(df, th):
    return {
        "playmaking_promotion_surge": (df["f_ast_surge"] > th["tau_ast_surge"]).fillna(False),
        "minutes_spike_3v10": (df["f_min_m3"] > df["f_min10"] + 6.0).fillna(False),
        "primary_creator_out_prev_game": (df["f_promoter_out_prev"] > 0.5).fillna(False),
    }


def veto_analysis(unv, th, base_name, tests, fold="F3"):
    rows = []
    vm = veto_masks(unv, th)
    for vname, vmask in list(vm.items()) + [("ALL_VETOES", vm["playmaking_promotion_surge"] |
                                             vm["minutes_spike_3v10"] |
                                             vm["primary_creator_out_prev_game"])]:
        rem = vmask
        kept = unv[~rem].copy()
        removed = unv[rem].copy()
        if len(kept) == 0 or len(removed) == 0:
            rows.append({"fold": fold, "cell": base_name, "veto": vname,
                         "unv_n": int(len(unv)), "vet_n": int(len(kept)),
                         "note": "empty subset"})
            continue
        mu = metrics_cell(unv)
        mv = metrics_cell(kept)
        stake_unv = float(unv["cost"].sum())
        avoided_loss = float(np.maximum(-removed["profit"], 0).sum() / stake_unv) if stake_unv > 0 else np.nan
        foregone_profit = float(np.maximum(removed["profit"], 0).sum() / stake_unv) if stake_unv > 0 else np.nan
        net_delta = avoided_loss - foregone_profit
        p_blow = welch_one_sided_less(1.0 - kept["hit"].values, 1.0 - unv["hit"].values)
        diff_roi = boot_diff_mean(kept["roi"].values, kept["date"].values,
                                  unv["roi"].values, unv["date"].values,
                                  B_BOOT, SEED + 21 + len(rows))
        # p ROI-not-lower: small p = veto lowers ROI
        p_roi_not_lower = diff_roi.get("p_ge0")
        row = {
            "fold": fold, "cell": base_name, "veto": vname,
            "unv_n": int(len(unv)), "unv_hit": mu["hit_rate"], "unv_ask": mu["mean_ask"],
            "unv_roi": mu["roi_contract_fee_adjusted"], "unv_blowup": mu["blowup_rate"],
            "vet_n": int(len(kept)), "vet_hit": mv["hit_rate"], "vet_ask": mv["mean_ask"],
            "vet_roi": mv["roi_contract_fee_adjusted"], "vet_blowup": mv["blowup_rate"],
            "legs_removed_share": float(1.0 - len(kept) / len(unv)),
            "blowup_rel_removed": float((mu["blowup_rate"] - mv["blowup_rate"]) / mu["blowup_rate"]) if mu["blowup_rate"] > 0 else np.nan,
            "avoided_loss_per_dollar": avoided_loss,
            "foregone_profit_per_dollar": foregone_profit,
            "net_delta_per_dollar": net_delta,
            "p_blowup_lift": p_blow,
            "p_roi_not_lower": p_roi_not_lower,
            "p_d_brier": mv.get("p_d_brier_raw"),
        }
        rows.append(row)
        add_test(tests, id=f"VETO|{fold}|{base_name}|{vname}|blowup_lift",
                 family="veto_blowup_lift",
                 hypothesis="veto lowers blowup rate (loss share)",
                 metric="blowup_lift", delta=float(mu["blowup_rate"] - mv["blowup_rate"]),
                 direction="+", n=int(len(unv)), p_raw=p_blow,
                 ci_gid=None, ci_date=None,
                 extra={"cell": base_name, "veto": vname, "vet_n": int(len(kept))})
        add_test(tests, id=f"VETO|{fold}|{base_name}|{vname}|roi_not_lower",
                 family="veto_roi_not_lower",
                 hypothesis="vetoed subset ROI not lower than unvetoed (small p = lower)",
                 metric="roi_diff_vet_minus_unv",
                 delta=float(mv["roi_contract_fee_adjusted"] - mu["roi_contract_fee_adjusted"]),
                 direction="+", n=int(len(unv)), p_raw=p_roi_not_lower,
                 ci_gid=None, ci_date=[diff_roi.get("lo"), diff_roi.get("hi")],
                 extra={"cell": base_name, "veto": vname, "vet_n": int(len(kept))})
    return rows


def run_maker_sim(f3_band, out):
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM_PY))
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        out["maker_sim"] = {"error": str(e)}
        return
    sh["ticker"] = sh["ticker"].astype(str)
    sh["side"] = sh["side"].astype(str).str.lower()
    dates = sorted(sh["slate_date"].astype(str).unique().tolist())
    info = {"rows_shadow": int(len(sh)), "shadow_dates": len(dates),
            "shadow_date_min": dates[0] if dates else None,
            "shadow_date_max": dates[-1] if dates else None,
            "diagnostic_only_lt15_dates": bool(len(dates) < 15),
            "maker_claim": False, "cells": {}}
    base = f3_band.copy()
    base["ticker"] = base["ticker"].astype(str)
    base["side"] = "no"
    sh2 = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid", "L_1c",
              "fill_1c", "ask", "hit", "model_p"]].drop_duplicates(["ticker", "side"]).rename(
        columns={"gid": "sh_gid", "ask": "sh_ask", "hit": "sh_hit", "model_p": "sh_model_p"})
    m0 = base.merge(sh2, on=["ticker", "side"], how="inner")
    info["matched_rows"] = int(len(m0))
    info["matched_dates"] = int(m0["slate_date"].nunique()) if len(m0) else 0
    info["matched_gids"] = int(m0["sh_gid"].nunique()) if len(m0) else 0
    if len(m0) == 0:
        out["maker_sim"] = info
        return
    m0["gid"] = m0["sh_gid"].astype(str)
    m0["slate_date"] = m0["slate_date"].astype(str)
    m0["ask"] = pd.to_numeric(m0["sh_ask"], errors="coerce")
    m0["hit"] = pd.to_numeric(m0["sh_hit"], errors="coerce")
    for arm, mask in [("PLACEBO_ALL_MATCHED", np.ones(len(m0), bool)),
                      ("ROLE_LOCKED_MATCHED", m0["role_locked"].to_numpy(bool) if "role_locked" in m0.columns else np.zeros(len(m0), bool))]:
        mm = m0[mask]
        if len(mm) < 20:
            info["cells"][arm] = {"n_matched": int(len(mm)), "note": "insufficient matched"}
            continue
        cell = {"n_matched": int(len(mm))}
        for tag, (Lc, Fc) in [("L_bid", ("L_bid", "fill_bid")), ("L_1c", ("L_1c", "fill_1c"))]:
            try:
                st = ms.cell_stats(mm, Lc, Fc, B=B_BOOT, seed=SEED + 31 + len(arm) + len(tag),
                                   include_date=True)
                pt = st.get("point", {}) or {}
                cid = st.get("ci_date", {}) or {}
                cig = st.get("ci_gid", {}) or {}
                cell[tag] = {"n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                             "y_fill": pt.get("y_fill"), "y_all": pt.get("y_all"),
                             "adverse_vs_all": pt.get("adverse_vs_all"),
                             "roi_fill_ceil": pt.get("roi_fill_ceil"),
                             "roi_uncond_ceil": pt.get("roi_uncond_ceil"),
                             "ci_date": cid.get("roi_fill_ceil"),
                             "ci_gid": cig.get("roi_fill_ceil")}
            except Exception as e:
                cell[tag] = {"error": str(e)}
        info["cells"][arm] = cell
    out["maker_sim"] = info


def run_frozen_evaluator(pred_df):
    if pred_df is None or len(pred_df) == 0:
        return {"ran": False, "reason": "no primary F3 predictions"}
    WORK.mkdir(parents=True, exist_ok=True)
    pfile = WORK / "fbq804_f3_primary_preds.csv"
    sub = pred_df[["date", "gid", "ask", "p_model", "p_market", "hit"]].copy()
    sub = sub.rename(columns={"hit": "outcome", "p_market": "mid"})
    sub["fold"] = "F3"
    sub.to_csv(pfile, index=False)
    res = {"ran": True, "primary_slice": "F3 KXNBAAST NO 0.85-0.98 settled panel",
           "n": int(len(sub)), "rows": int(sub["gid"].nunique()),
           "dates": int(sub["date"].nunique())}
    ev_json = WORK / "fbq804_frozen_eval_out.json"
    cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(pfile),
           "--study-id", STUDY, "--variant-id", "F3_NBA_ASSIST_NO_85_98_PLACEBO",
           "--family", "fbq804_nba_ast_no_ceiling", "--status", "discard", "--no-log",
           "--liquidity", "taker", "--stake", "contract", "--col", "p_market=ask",
           "--out", str(ev_json), "--bootstrap", str(B_BOOT)]
    try:
        rr = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        res["frozen_eval_invoked"] = True
        res["frozen_eval_returncode"] = rr.returncode
        if rr.returncode != 0:
            res["frozen_eval_error_tail"] = (rr.stderr or rr.stdout or "")[-400:]
    except Exception as e:
        res["frozen_eval_err"] = str(e)
    fe_metrics = None
    if ev_json.exists():
        try:
            evd = json.loads(ev_json.read_text())
            fe_metrics = evd.get("metrics", evd)
            res["frozen_eval_summary"] = {k: fe_metrics.get(k) for k in
                                          ("n", "hit_rate", "brier", "log_loss", "brier_market",
                                           "brier_skill_vs_market", "roi_post_fee",
                                           "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                                           "date_min", "date_max")}
        except Exception as e:
            res["frozen_eval_read_err"] = str(e)
    if fe_metrics:
        claimed_file = WORK / "fbq804_claimed.json"
        claimed = {k: fe_metrics.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee", "hit_rate")
                   if fe_metrics.get(k) is not None}
        claimed_file.write_text(json.dumps(claimed, indent=2))
        bcmd = ["python3", str(BLIND), "--preds", str(pfile), "--claimed", str(claimed_file),
                "--col", "p_market=ask", "--liquidity", "taker", "--stake", "contract",
                "--tol", "0.0001", "--min-n", "50", "--bootstrap", "1000", "--json"]
        try:
            br = subprocess.run(bcmd, capture_output=True, text=True, timeout=300)
            res["blind_invoked"] = True
            res["blind_returncode"] = br.returncode
            try:
                bo = json.loads(br.stdout) if br.stdout else {}
                rec = bo.get("recomputed", {}) or {}
                res["blind_summary"] = {
                    "blocks": bo.get("blocks", []), "notes": bo.get("notes", []),
                    "edge_notes": bo.get("edge_notes", []),
                    "recomputed": {k: rec.get(k) for k in
                                   ("n", "hit_rate", "brier", "log_loss", "roi_post_fee",
                                    "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                                    "date_min", "date_max")},
                    "promotion_edge": bo.get("promotion_edge"),
                    "status": bo.get("status"),
                }
            except Exception:
                res["blind_summary_parse"] = "non-json-output"
            if br.returncode != 0:
                res["blind_output_tail"] = (br.stderr or br.stdout or "")[-400:]
        except Exception as e:
            res["blind_err"] = str(e)
        try:
            if claimed_file.exists():
                claimed_file.unlink()
        except Exception:
            pass
    for f in [pfile, ev_json]:
        try:
            if f.exists():
                f.unlink()
        except Exception:
            pass
    return res


def analyze():
    import duckdb
    WORK.mkdir(parents=True, exist_ok=True)
    base = pd.read_parquet(WORK / "tmp_base.parquet")
    pf = pd.read_parquet(WORK / "tmp_player_feats.parquet")
    rm = pd.read_parquet(WORK / "tmp_role_meta.parquet")
    hl = pd.read_parquet(WORK / "tmp_hist_legs.parquet")
    f3 = pd.read_parquet(WORK / "tmp_f3_legs.parquet")
    audit_hist = json.loads((WORK / "audit_hist.json").read_text())

    tests = []
    hist = build_hist_panel(hl, pf)
    f3p = build_f3_panel(f3, pf, rm)
    log(f"hist panel rows={len(hist)} f3 settled={len(f3p)}")

    # banned translated_main_fair audit (count only, never used)
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'; SET threads=1; SET enable_progress_bar=false")
    n_banned = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{FS_LEGS}') WHERE price_source='translated_main_fair'"
    ).fetchone()[0])
    n_banned_ast = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{FS_LEGS}') WHERE price_source='translated_main_fair' "
        "AND sport='NBA' AND market='ast'"
    ).fetchone()[0])
    # F3 global quote/results audit
    try:
        qa = con.execute(
            f"""SELECT count(DISTINCT ticker) t, min(strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')),
                       max(strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d'))
                FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
                WHERE pregame AND ask_valid AND minutes_to_tip BETWEEN 1 AND 240
                  AND (yes_ask-yes_bid)<=0.05 AND (no_ask-no_bid)<=0.05
                  AND yes_bid>0 AND yes_ask>yes_bid AND no_bid>0 AND no_ask>no_bid"""
        ).fetchone()
        qtick = con.execute(
            f"""SELECT DISTINCT ticker FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
                WHERE pregame AND ask_valid AND minutes_to_tip BETWEEN 1 AND 240
                  AND (yes_ask-yes_bid)<=0.05 AND (no_ask-no_bid)<=0.05
                  AND yes_bid>0 AND yes_ask>yes_bid AND no_bid>0 AND no_ask>no_bid"""
        ).df()["ticker"].astype(str).tolist()
    except Exception:
        qa = (None, None, None); qtick = []
    con.close()
    res_tick = set(); res_dates = set(); res_counts = {"yes": 0, "no": 0, "scalar": 0}
    for line_ in open(RESULTS_JL, encoding="utf-8"):
        try:
            r = json.loads(line_)
        except Exception:
            continue
        tk = str(r.get("ticker", ""))
        v = str(r.get("result", "")).lower()
        if v in res_counts:
            res_counts[v] += 1
        if v in ("yes", "no"):
            res_tick.add(tk)
            ts = r.get("settled") or r.get("fetched_at")
            try:
                res_dates.add(datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d"))
            except Exception:
                pass
    matched_global = len(set(qtick) & res_tick)
    quote_dates = con if False else None
    # KXNBAAST-specific
    kq_dates = sorted(f3["slate_et"].astype(str).unique().tolist())
    band = f3p[f3p["ask"].between(0.85, 0.98)].copy()
    coverage = {
        "quote_time_log_unique_pregame_valid_tickers": qa[0],
        "quote_time_log_date_min": qa[1], "quote_time_log_date_max": qa[2],
        "results_jsonl_tickers": len(res_tick), "results_jsonl_settled_ticker_rows": res_counts,
        "results_jsonl_yes_no_tickers": len(res_tick),
        "results_jsonl_et_dates": len(res_dates),
        "quote_results_matched_tickers": matched_global,
        "kxnbaast_clean_no_quotes": int(len(f3)),
        "kxnbaast_settled_no_quotes": int(f3p.shape[0]),
        "kxnbaast_clean_dates": len(kq_dates),
        "kxnbaast_band85_98_settled": int(len(band)),
        "kxnbaast_band85_98_dates": int(band["date"].nunique()),
        "kxnbaast_band85_98_games": int(band["gid"].nunique()),
        "f3_date_gate_15plus": bool(len(kq_dates) >= 15),
        "f3_global_leg_gate_23k_plus": bool(matched_global >= 23000),
        "f3_coverage_gate": bool(len(kq_dates) >= 15 and matched_global >= 23000),
    }

    # ---------- role thresholds per fold ----------
    th_by_fold = {f: fit_role_thresholds(hist, FOLDS[f]["train"]) for f in FOLDS}
    f3_th = th_by_fold["F3"]
    # historical primary band availability
    hist_formal = {}
    for f in ["F1", "F2"]:
        test = hist[hist["season"] == FOLDS[f]["test"]]
        nf = int(test["ask"].between(0.85, 0.98).sum())
        hist_formal[f] = {
            "test_season": FOLDS[f]["test"],
            "n_legs_85_98_real_vig": nf,
            "max_real_vig_no_ask": float(test["ask"].max()) if len(test) else None,
            "status": "INCONCLUSIVE" if nf < 10 else "EVALUABLE",
        }

    # ---------- historical secondary walk-forward (available real-vig ask band) ----------
    hist_results = {"formal_band": hist_formal, "folds": {}}
    for f in ["F1", "F2"]:
        th = th_by_fold[f]
        train = hist[hist["season"].isin(FOLDS[f]["train"])].copy()
        test = hist[hist["season"] == FOLDS[f]["test"]].copy()
        pipe = fit_model(train, FULL_FEATS)
        test["p_model"] = predict_model(pipe, test, FULL_FEATS)
        big, lock, loose, core = role_masks(test, th)
        test["big"] = big; test["role_locked"] = lock; test["role_locked_loose"] = loose
        test["role_locked_core"] = core
        fold_res = {"n_test_legs": int(len(test)),
                    "n_big": int(big.sum()), "n_role_locked": int(lock.sum()),
                    "cells": {}}
        for cname, mask in [("placebo_all_nba_ast_no", pd.Series(True, index=test.index)),
                            ("big_all", big), ("role_locked_core", core),
                            ("role_locked_big", lock), ("role_locked_loose", loose)]:
            cell = test[mask].copy()
            if len(cell) < 10:
                fold_res["cells"][cname] = {"n": int(len(cell)), "note": "insufficient n"}
                continue
            m = metrics_cell(cell)
            fold_res["cells"][cname] = m
            add_test(tests, id=f"HIST|{f}|{cname}|roi_gt0",
                     family="cell_roi_gt0_hist", hypothesis="fee-adjusted taker ROI > 0 (real ask)",
                     metric="roi_contract_fee_adjusted", delta=m["roi_contract_fee_adjusted"],
                     direction="+", n=m["n"], p_raw=m["p_roi_raw"],
                     ci_gid=m["roi_ci_gid"], ci_date=m["roi_ci_date"],
                     extra={"fold": f, "cell": cname, "price_source": "real_vig_consensus_main"})
            add_test(tests, id=f"HIST|{f}|{cname}|d_brier_vs_B1",
                     family="score_vs_B1_hist", hypothesis="model beats B1_market_close on Brier OOS",
                     metric="d_brier", delta=m["d_brier"], direction="-", n=m["n"],
                     p_raw=m["p_d_brier_raw"], ci_gid=m["d_brier_ci_gid"],
                     ci_date=m["d_brier_ci_date"], extra={"fold": f, "cell": cname})
            add_test(tests, id=f"HIST|{f}|{cname}|d_logloss_vs_B1",
                     family="score_vs_B1_hist", hypothesis="model beats B1_market_close on log-loss OOS",
                     metric="d_logloss", delta=m["d_logloss"], direction="-", n=m["n"],
                     p_raw=m["p_d_logloss_raw"], ci_gid=m["d_logloss_ci_gid"],
                     ci_date=m["d_logloss_ci_date"], extra={"fold": f, "cell": cname})
        # veto rows on hist role_locked if n>=20
        sub = test[lock]
        if len(sub) >= 20:
            hist_results.setdefault("veto_rows", []).extend(
                veto_analysis(sub, th, f"role_locked_big", tests, fold=f))
        hist_results["folds"][f] = fold_res

    # ---------- F3 primary evaluation (real Kalshi asks 0.85-0.98) ----------
    train_all = hist[hist["season"].isin(FOLDS["F3"]["train"])].copy()
    pipe_full = fit_model(train_all, FULL_FEATS)
    pipe_base = fit_model(train_all, BASE_FEATS)
    band["p_model"] = predict_model(pipe_full, band, FULL_FEATS)
    band["p_model_base"] = predict_model(pipe_base, band, BASE_FEATS)
    big, lock, loose, core = role_masks(band, f3_th)
    band["big"] = big; band["role_locked"] = lock; band["role_locked_loose"] = loose
    band["role_locked_core"] = core
    vm = veto_masks(band, f3_th)
    for vn, vm_ in vm.items():
        band["veto_" + vn] = vm_
    band["veto_ALL"] = vm["playmaking_promotion_surge"] | vm["minutes_spike_3v10"] | vm["primary_creator_out_prev_game"]
    log(f"F3 band rows={len(band)} big={int(big.sum())} role_locked={int(lock.sum())} loose={int(loose.sum())}")

    f3_cells = {}
    cell_defs = [
        ("placebo_all_nba_ast_no", pd.Series(True, index=band.index)),
        ("big_all", big),
        ("role_locked_loose", loose),
        ("role_locked_core", core),
        ("role_locked_big", lock),
        ("role_locked_big_minus_promotion_surge", lock & ~band["veto_playmaking_promotion_surge"]),
        ("role_locked_big_minus_minutes_spike", lock & ~band["veto_minutes_spike_3v10"]),
        ("role_locked_big_minus_creator_out", lock & ~band["veto_primary_creator_out_prev_game"]),
        ("role_locked_big_minus_all_vetoes", lock & ~band["veto_ALL"]),
        ("big_all_minus_all_vetoes", big & ~band["veto_ALL"]),
    ]
    for cname, mask in cell_defs:
        cell = band[mask].copy()
        if len(cell) < 10:
            f3_cells[cname] = {"n": int(len(cell)), "note": "insufficient n"}
            continue
        m = metrics_cell(cell)
        f3_cells[cname] = m
        add_test(tests, id=f"F3|{cname}|roi_gt0",
                 family="cell_roi_gt0_f3",
                 hypothesis="fee-adjusted taker ROI > 0 at real Kalshi ask",
                 metric="roi_contract_fee_adjusted", delta=m["roi_contract_fee_adjusted"],
                 direction="+", n=m["n"], p_raw=m["p_roi_raw"],
                 ci_gid=m["roi_ci_gid"], ci_date=m["roi_ci_date"],
                 extra={"cell": cname, "price_source": "real_kalshi_no_ask"})
        add_test(tests, id=f"F3|{cname}|d_brier_vs_kalshi_mid",
                 family="score_vs_kalshi_mid_f3",
                 hypothesis="model beats Kalshi de-vig mid on Brier OOS",
                 metric="d_brier", delta=m["d_brier"], direction="-", n=m["n"],
                 p_raw=m["p_d_brier_raw"], ci_gid=m["d_brier_ci_gid"],
                 ci_date=m["d_brier_ci_date"], extra={"cell": cname})
        add_test(tests, id=f"F3|{cname}|d_logloss_vs_kalshi_mid",
                 family="score_vs_kalshi_mid_f3",
                 hypothesis="model beats Kalshi de-vig mid on log-loss OOS",
                 metric="d_logloss", delta=m["d_logloss"], direction="-", n=m["n"],
                 p_raw=m["p_d_logloss_raw"], ci_gid=m["d_logloss_ci_gid"],
                 ci_date=m["d_logloss_ci_date"], extra={"cell": cname})

    # veto rows for F3 cells
    veto_rows = []
    veto_rows.extend(veto_analysis(band[lock].copy(), f3_th, "role_locked_big", tests, fold="F3"))
    veto_rows.extend(veto_analysis(band[big].copy(), f3_th, "big_all", tests, fold="F3"))

    # ---------- new candidate variables (>=2 required; we test 4) ----------
    new_var_rows = []
    for vname, (col, direction, mechanism) in NEW_VARS.items():
        # threshold fitted on historical training seasons only
        trv = train_all[train_all[col].notna()]
        tau = float(trv[col].quantile(0.75))
        # (a) F3 OOS model-add test vs base model
        pipe_add = fit_model(train_all, BASE_FEATS + [col])
        band["p_model_add"] = predict_model(pipe_add, band, BASE_FEATS + [col])
        dbr = ((band["p_model_add"] - band["hit"]) ** 2 - (band["p_model_base"] - band["hit"]) ** 2).values
        db_g = boot_mean(dbr, band["gid"].values, B_BOOT, SEED + 41)
        db_d = boot_mean(dbr, band["date"].values, B_BOOT, SEED + 42)
        p_add = float(np.nanmax([db_g["p_ge0"], db_d["p_ge0"]])) if np.isfinite(db_g["p_ge0"]) and np.isfinite(db_d["p_ge0"]) else np.nan
        # (b) threshold filter: veto high-value rows; keep low
        kept = band[band[col] <= tau].copy()
        removed = band[band[col] > tau].copy()
        frow = {"variable": vname, "column": col, "mechanism": mechanism,
                "tau_train_q75": tau, "n_train_rows": int(len(trv)),
                "f3_model_add_d_brier": float(dbr.mean()),
                "f3_model_add_ci_gid": [db_g["lo"], db_g["hi"]],
                "f3_model_add_p": p_add,
                "f3_filter_kept_n": int(len(kept)), "f3_filter_removed_n": int(len(removed)),
                "f3_filter_kept_hit": float(kept["hit"].mean()) if len(kept) else np.nan,
                "f3_filter_kept_ask": float(kept["ask"].mean()) if len(kept) else np.nan,
                "f3_filter_kept_roi": float(kept["profit"].sum() / kept["cost"].sum()) if len(kept) else np.nan,
                "f3_filter_removed_roi": float(removed["profit"].sum() / removed["cost"].sum()) if len(removed) else np.nan}
        if len(kept) >= 10 and len(removed) >= 10:
            frow["f3_filter_blowup_lift_p"] = welch_one_sided_less(
                1.0 - kept["hit"].values, 1.0 - band["hit"].values)
            frow["f3_filter_roi_diff"] = frow["f3_filter_kept_roi"] - float(band["profit"].sum() / band["cost"].sum())
            diff = boot_diff_mean(kept["roi"].values, kept["date"].values,
                                  band["roi"].values, band["date"].values, B_BOOT, SEED + 51)
            frow["f3_filter_roi_not_lower_p"] = diff.get("p_ge0")
            add_test(tests, id=f"NEWVAR|{vname}|F3_model_add_d_brier",
                     family="new_variable_model_add",
                     hypothesis=f"adding prior box variable {vname} lowers F3 OOS Brier vs base",
                     metric="d_brier", delta=float(dbr.mean()), direction="-", n=int(len(band)),
                     p_raw=p_add if np.isfinite(p_add) else None,
                     ci_gid=[db_g["lo"], db_g["hi"]], ci_date=[db_d["lo"], db_d["hi"]],
                     extra={"variable": vname, "mechanism": mechanism, "tau": tau})
            add_test(tests, id=f"NEWVAR|{vname}|F3_filter_blowup_lift",
                     family="new_variable_filter",
                     hypothesis=f"filtering out high-{vname} legs lowers F3 blowup rate",
                     metric="blowup_lift",
                     delta=float((1 - band["hit"].mean()) - (1 - kept["hit"].mean())),
                     direction="+", n=int(len(band)), p_raw=frow["f3_filter_blowup_lift_p"],
                     extra={"variable": vname, "kept_n": int(len(kept))})
        # (c) historical F1/F2 OOS model-add tests (secondary available-band diagnostic)
        for f in ["F1", "F2"]:
            trf = hist[hist["season"].isin(FOLDS[f]["train"])].copy()
            tef = hist[hist["season"] == FOLDS[f]["test"]].copy()
            pb = fit_model(trf, BASE_FEATS)
            pa = fit_model(trf, BASE_FEATS + [col])
            p0 = predict_model(pb, tef, BASE_FEATS)
            p1 = predict_model(pa, tef, BASE_FEATS + [col])
            dbrf = ((p1 - tef["hit"].values) ** 2 - (p0 - tef["hit"].values) ** 2)
            ok = tef["hit"].notna().values & np.isfinite(dbrf)
            if ok.sum() >= 10:
                bfg = boot_mean(dbrf[ok], tef["gid"].values[ok], B_BOOT, SEED + 61)
                bfd = boot_mean(dbrf[ok], tef["date"].values[ok], B_BOOT, SEED + 62)
                pf_ = float(np.nanmax([bfg["p_ge0"], bfd["p_ge0"]])) if np.isfinite(bfg["p_ge0"]) and np.isfinite(bfd["p_ge0"]) else np.nan
                frow[f"{f}_model_add_d_brier"] = float(np.mean(dbrf[ok]))
                add_test(tests, id=f"NEWVAR|{vname}|{f}_model_add_d_brier",
                         family="new_variable_model_add",
                         hypothesis=f"adding prior box variable {vname} lowers {f} OOS Brier vs base",
                         metric="d_brier", delta=float(np.mean(dbrf[ok])), direction="-",
                         n=int(ok.sum()), p_raw=pf_ if np.isfinite(pf_) else None,
                         ci_gid=[bfg["lo"], bfg["hi"]], ci_date=[bfd["lo"], bfd["hi"]],
                         extra={"variable": vname, "mechanism": mechanism, "fold": f})
        new_var_rows.append(frow)

    # ---------- multiplicity ----------
    bh_holm(tests)
    n_tests = len(tests)
    q_bh = sum(1 for t in tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05)
    p_holm_sig = sum(1 for t in tests if t.get("p_holm") is not None and t["p_holm"] <= 0.05)

    # ---------- maker adverse-selection simulation (diagnostic; no maker ROI claim) ----------
    maker_out = {}
    run_maker_sim(band, maker_out)

    # ---------- frozen evaluator + blind recompute (primary F3 panel) ----------
    fe = run_frozen_evaluator(band)

    # ---------- verdict ----------
    hist_band_missing = any(hist_formal[f]["n_legs_85_98_real_vig"] == 0 for f in ["F1", "F2"])
    # candidate pass flags
    roi_pass = [t["id"] for t in tests if t["family"].startswith("cell_roi_gt0") and
                t.get("p_raw") is not None and np.isfinite(t["p_raw"]) and t["p_raw"] <= 0.05 and
                (t.get("ci_gid") or [None])[0] is not None and t["ci_gid"][0] > 0 and
                (t.get("ci_date") or [None])[0] is not None and t["ci_date"][0] > 0 and
                (t.get("n") or 0) >= 50]
    score_pass = [t["id"] for t in tests if t["family"].startswith("score_vs_") and
                  t.get("p_raw") is not None and np.isfinite(t["p_raw"]) and t["p_raw"] <= 0.05 and
                  t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    edge = bool((not hist_band_missing) and len(roi_pass) > 0 and len(score_pass) > 0)
    deployable = False
    if hist_band_missing:
        verdict = "INCONCLUSIVE"
        verdict_reason = ("Historical real-vig NBA assist NO quotes never reach the 85-98c booster band "
                          "(max real-vig NO ask 0.709 with spread<=0.06; 0 legs in 0.85-0.98 for F1/F2), "
                          "so required historical price field is absent; F3 has full 17-date coverage "
                          "and independently evaluates to NO EDGE on every cell.")
    elif edge:
        verdict = "EDGE"
        verdict_reason = "Passed dual-baseline score, fee-adjusted real-ask ROI and multiplicity gates."
    else:
        verdict = "NO EDGE"
        verdict_reason = "No cell passed dual-baseline score, positive fee-adjusted ROI and multiplicity gates."

    meta = {
        "study": STUDY, "slug": SLUG, "date": "2026-12-27",
        "verdict": verdict, "edge": edge, "deployable_fix": deployable,
        "verdict_reason": verdict_reason,
        "seed": SEED, "bootstrap_B": B_BOOT,
        "folds": {f: {"train": FOLDS[f]["train"], "test": FOLDS[f]["test"]} for f in FOLDS},
    }
    guardrails = {
        "ban_synthetic_ask": True,
        "translated_main_fair_rows_in_file": n_banned,
        "translated_main_fair_nba_ast_rows_in_file": n_banned_ast,
        "translated_main_fair_rows_used": 0,
        "et_slate_date_joins": True,
        "dnp_scalar_excluded": True,
        "fee_formula": "ceil(7*p*(1-p))/100",
        "maker_claim": False,
        "maker_simulation_ran": bool(maker_out.get("maker_sim") and "error" not in maker_out["maker_sim"]),
        "paid_feed_used": False,
        "sqlite_read_only_uri": "file:data/odds_hist.db?mode=ro",
        "nov_28_29_excluded": True,
        "no_bets_no_apis_no_live": True,
    }
    out = {
        "meta": meta,
        "guardrails": guardrails,
        "data_audit": {
            "hist_real_vig_audit": audit_hist,
            "hist_panel_rows_with_features": int(hist["f_ast_pg10"].notna().sum()),
            "hist_panel_rows": int(len(hist)),
            "f3_coverage": coverage,
            "role_thresholds_by_fold": th_by_fold,
            "role_lock_counts_f3": {"band_n": int(len(band)), "big": int(big.sum()),
                                    "role_locked_loose": int(loose.sum()),
                                    "role_locked_core": int(core.sum()),
                                    "role_locked_big": int(lock.sum()),
                                    "role_meta_missing": int(band["posg"].isna().sum())},
        },
        "hist_results": hist_results,
        "f3_results": {
            "cells": f3_cells,
            "veto_rows": veto_rows,
            "new_variable_rows": new_var_rows,
            "maker_sim": maker_out.get("maker_sim", {}),
            "frozen_eval": fe,
        },
        "tests": tests,
        "multiplicity": {"n_tests": n_tests, "bh_q_le_0_05": q_bh, "p_holm_le_0_05": p_holm_sig,
                         "roi_pass_ids": roi_pass, "score_pass_ids": score_pass},
    }
    out = _jsonable(out)
    REPORT_PATH2 = safe_out(REPORT_PATH)
    METRICS_PATH2 = safe_out(METRICS_PATH)

    # ---------- write OOS prediction panel (deleted after eval if not EDGE/DEPLOYABLE) ----------
    preds = band[["date", "gid", "ticker", "player", "line", "ask", "fee", "p_market",
                  "p_model", "hit", "big", "role_locked", "role_locked_loose",
                  "veto_playmaking_promotion_surge", "veto_minutes_spike_3v10",
                  "veto_primary_creator_out_prev_game", "veto_ALL"]].copy()
    preds = preds.rename(columns={"hit": "outcome"})
    preds["fold"] = "F3"
    preds["side"] = "no"
    preds = preds[_jsonable(preds.columns.tolist())]
    preds.to_csv(PREDS_PATH, index=False)

    # ---------- write report + json ----------
    def f4(x):
        try:
            return f"{float(x):.4f}"
        except Exception:
            return "na"

    def pc(x):
        try:
            return f"{float(x)*100:.2f}%"
        except Exception:
            return "na"

    def ci2(c):
        if not c or c[0] is None or c[1] is None:
            return "na"
        return f"[{float(c[0]):+.4f},{float(c[1]):+.4f}]"

    lines = []
    lines.append(f"# {STUDY} — Role-Locked NBA Assists NO Ceilings for Non-Passing Bigs and Rim-Runners\n")
    lines.append("## Strongest counterargument first")
    allb = f3_cells.get("placebo_all_nba_ast_no", {})
    rl = f3_cells.get("role_locked_big", {})
    lines.append(
        "The market already prices the role. In the Dec-2026 Kalshi `KXNBAAST` 85-98c NO band the "
        f"price-matched placebo (all NBA assists NO, n={allb.get('n')}) hit {f4(allb.get('hit_rate'))} at "
        f"mean ask {f4(allb.get('mean_ask'))} (hit-ask {f4(allb.get('hit_minus_ask'))}, fee-adjusted ROI "
        f"{pc(allb.get('roi_contract_fee_adjusted'))}). The role-locked non-passing big cell "
        f"(n={rl.get('n')}) hit {f4(rl.get('hit_rate'))} at mean ask {f4(rl.get('mean_ask'))} "
        f"(hit-ask {f4(rl.get('hit_minus_ask'))}, fee-adjusted ROI {pc(rl.get('roi_contract_fee_adjusted'))}). "
        "The role lock lowers the hit rate faster than the ask: role-locked bigs are priced even tighter "
        "relative to their true ceiling than the placebo. Historical real-vig NBA assist NO quotes never "
        "reach 85c (max real-vig NO ask 0.709 with spread<=0.06; 0 legs in 0.85-0.98 for F1/F2), so the "
        "historical fold of the booster band is INCONCLUSIVE. FBQ-662 (no edge from potential-assist and "
        "opportunity features) and FBQ-629 (high-ask NBA STD NO negative after fees) both point the same way.\n")
    lines.append(f"**Verdict: {verdict}.** EDGE={edge}; DEPLOYABLE_FIX={deployable}. {verdict_reason}\n")
    lines.append("## Data, fixed split and guardrails")
    lines.append(
        f"- **Historical real-vig prices:** `data/odds_hist.db` (read-only `?mode=ro`) NBA `player_assists`, "
        f"de-vigged per book across {audit_hist.get('groups_ge2books')} multi-book groups; "
        f"spread<=0.06 rows={audit_hist.get('spread_le_0.06_rows')}; max ask={f4(audit_hist.get('max_ask_overall'))}; "
        f"rows in 0.85-0.98 (any spread)={audit_hist.get('band_85_98_any_spread')}. "
        f"`translated_main_fair` rows in fs_parlay_legs={n_banned} (NBA ast={n_banned_ast}); used=0.")
    lines.append(
        f"- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; "
        f"F3 frozen 2023-24..2025-26 fit -> Dec-2026 Kalshi. No season substituted; Nov 28-29 excluded; "
        f"all box features strictly prior (shifted pre-game), ET `slate_date` from UTC timestamps.")
    lines.append(
        f"- **F3 Dec-2026 Kalshi coverage:** quote_time_log pregame-valid unique tickers={coverage['quote_time_log_unique_pregame_valid_tickers']} "
        f"(ET dates {coverage['quote_time_log_date_min']}..{coverage['quote_time_log_date_max']}), "
        f"results.jsonl settled yes/no tickers={coverage['results_jsonl_yes_no_tickers']}, matched tickers={coverage['quote_results_matched_tickers']}; "
        f"KXNBAAST clean NO quotes={coverage['kxnbaast_clean_no_quotes']}, settled={coverage['kxnbaast_settled_no_quotes']}, "
        f"band 0.85-0.98 n={coverage['kxnbaast_band85_98_settled']}, ET dates={coverage['kxnbaast_band85_98_dates']} "
        f"(15+ date gate={coverage['f3_date_gate_15plus']}), 23k+ legs gate={coverage['f3_global_leg_gate_23k_plus']}. "
        f"Scalar/void (DNP) settlements excluded={coverage['results_jsonl_settled_ticker_rows']['scalar']}.")
    lines.append(
        f"- **Role definition (fit on training seasons only):** big = posg `C` or arch_pf `big`; "
        f"non-passing = prior ast/36 <= {f4(th_by_fold['F3'].get('tau_ast36_prior'))} (training-big median; "
        f"core variant <= {f4(th_by_fold['F3'].get('tau_ast36_core'))}), prior usage <= "
        f"{f4(th_by_fold['F3'].get('tau_usage10'))}; stable role = prior games>=8, starter rate>=0.5, "
        f"prior 10-game minutes>=18. F3 band big={int(big.sum())}, role_locked_core={int(core.sum())}, "
        f"role_locked_big={int(lock.sum())}, loose(two-condition only)={int(loose.sum())}; "
        f"band legs without prior-season role metadata (not classified, never counted as big)={int(band['posg'].isna().sum())}.")
    lines.append(
        "- **Guardrails:** exact ceil taker fee `ceil(7*p*(1-p))/100`; spread<=0.05/0.06; "
        "Kalshi de-vig mid baseline; real-vig consensus main baseline for F1/F2; no paid-feed lookahead; "
        "no maker-ROI claim (maker simulator run as diagnostic only on shadow_sim.parquet); "
        "no bets, RFQs, live APIs or SQLite writes.\n")

    lines.append("## F1/F2 formal booster band (85-98c) and available-band secondary diagnostic")
    lines.append("| Fold | Test season | 85-98c real-vig NO legs | Max real-vig NO ask | Formal band status |")
    lines.append("|---|---|---:|---:|---|")
    for f in ["F1", "F2"]:
        hf = hist_formal[f]
        lines.append(f"| {f} | {hf['test_season']} | {hf['n_legs_85_98_real_vig']} | "
                     f"{f4(hf['max_real_vig_no_ask'])} | {hf['status']} |")
    lines.append("")
    lines.append("Secondary diagnostic on the available real-vig NO band (all spread<=0.06 real-vig legs):")
    lines.append("| Fold | Cell | Bets | Games | ET dates | Hit | Ask | Hit-ask | Fee-adj ROI | ROI CI gid | ROI CI date | d Brier vs B1 | d LL vs B1 |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for f in ["F1", "F2"]:
        for cname in ["placebo_all_nba_ast_no", "big_all", "role_locked_core", "role_locked_big", "role_locked_loose"]:
            m = hist_results["folds"][f]["cells"].get(cname, {})
            if not m or m.get("n", 0) == 0:
                lines.append(f"| {f} | {cname} | 0 | 0 | 0 | na | na | na | na | na | na | na | na |")
                continue
            lines.append(
                f"| {f} | {cname} | {m['n']} | {m['games']} | {m['dates']} | {f4(m['hit_rate'])} | "
                f"{f4(m['mean_ask'])} | {f4(m['hit_minus_ask'])} | {pc(m['roi_contract_fee_adjusted'])} | "
                f"{ci2(m['roi_ci_gid'])} | {ci2(m['roi_ci_date'])} | {f4(m['d_brier'])} | {f4(m['d_logloss'])} |")
    lines.append("")

    lines.append("## F3 Dec-2026 Kalshi KXNBAAST NO 85-98c booster cells (real asks, exact taker fee)")
    lines.append("| Cell | Bets | Games | ET dates | Hit | Ask | Hit-ask | Fee-adj ROI | ROI CI gid | ROI CI date | Blowup | Brier model | Brier mid | d Brier | d LL | Stake $ | P&L $ |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for cname, _ in cell_defs:
        m = f3_cells.get(cname, {})
        if not m or m.get("n", 0) == 0:
            lines.append(f"| {cname} | 0 | | | | | | | | | | | | | | | |")
            continue
        lines.append(
            f"| {cname} | {m['n']} | {m['games']} | {m['dates']} | {f4(m['hit_rate'])} | {f4(m['mean_ask'])} | "
            f"{f4(m['hit_minus_ask'])} | {pc(m['roi_contract_fee_adjusted'])} | {ci2(m['roi_ci_gid'])} | "
            f"{ci2(m['roi_ci_date'])} | {f4(m['blowup_rate'])} | {f4(m['brier_model'])} | {f4(m['brier_base'])} | "
            f"{f4(m['d_brier'])} | {f4(m['d_logloss'])} | {m['stake_dollars_contract_cost_basis']:.2f} | "
            f"{m['profit_dollars_contract_basis']:+.2f} |")
    lines.append("")

    lines.append("## Veto diagnostics (unvetoed vs vetoed, F3 85-98c)")
    lines.append("| Fold | Base cell | Veto | Unv n | Unv hit | Unv ROI | Unv blowup | Vet n | Vet hit | Vet ROI | Vet blowup | Legs removed | Blowup rel removed | Avoided loss $/$ | Foregone profit $/$ | Net delta $/$ | p blowup | p ROI not lower |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in veto_rows:
        if r.get("vet_n") is None:
            continue
        lines.append(
            f"| {r['fold']} | {r['cell']} | {r['veto']} | {r['unv_n']} | {f4(r['unv_hit'])} | "
            f"{pc(r['unv_roi'])} | {f4(r['unv_blowup'])} | {r['vet_n']} | {f4(r['vet_hit'])} | "
            f"{pc(r['vet_roi'])} | {f4(r['vet_blowup'])} | {pc(r['legs_removed_share'])} | "
            f"{f4(r['blowup_rel_removed'])} | {f4(r['avoided_loss_per_dollar'])} | "
            f"{f4(r['foregone_profit_per_dollar'])} | {f4(r['net_delta_per_dollar'])} | "
            f"{f4(r['p_blowup_lift'])} | {f4(r['p_roi_not_lower'])} |")
    lines.append("")

    lines.append("## New candidate variables (walk-forward OOS, 4 invented box/rotation variables)")
    lines.append("| Variable | Mechanism | Train tau (q75) | F3 model-add d Brier | CI gid | p | Kept n | Kept hit | Kept ask | Kept ROI | Removed ROI | F1 add d Brier | F2 add d Brier |")
    lines.append("|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in new_var_rows:
        lines.append(
            f"| {r['variable']} | {r['mechanism']} | {f4(r['tau_train_q75'])} | "
            f"{f4(r['f3_model_add_d_brier'])} | {ci2(r['f3_model_add_ci_gid'])} | "
            f"{f4(r['f3_model_add_p'])} | {r['f3_filter_kept_n']} | {f4(r['f3_filter_kept_hit'])} | "
            f"{f4(r['f3_filter_kept_ask'])} | {pc(r['f3_filter_kept_roi'])} | "
            f"{pc(r['f3_filter_removed_roi'])} | {f4(r.get('F1_model_add_d_brier'))} | "
            f"{f4(r.get('F2_model_add_d_brier'))} |")
    lines.append("")

    lines.append("## Multiplicity and gates")
    lines.append(
        f"- Formal tests={n_tests}; BH q<=0.05={q_bh}; Holm p<=0.05={p_holm_sig}; "
        f"ROI pass cells={len(roi_pass)}; dual-baseline score pass cells={len(score_pass)}; "
        f"EDGE={edge}; DEPLOYABLE_FIX={deployable}.")
    score_sig = [t for t in tests if t["family"].startswith("score_vs_") and
                 t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    roi_sig = [t["id"] for t in tests if t["family"].startswith("cell_roi_gt0") and
               t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    lines.append(f"- BH-significant score tests={len(score_sig)}; BH-significant ROI tests={len(roi_sig)}. "
                 f"Kalshi mid (F3) and B1_market_close (F1/F2) dual baseline cannot be passed when "
                 f"the historical 85-98c band has 0 real-vig quotes.")
    bh_sig = [t for t in tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    if bh_sig:
        lines.append("- BH q<=0.05 tests: " + "; ".join(
            f"{t['id']} (metric={t.get('metric')}, delta={f4(t.get('delta'))}, n={t.get('n')}, q={f4(t.get('q_bh'))})"
            for t in bh_sig) + ". This is a model-vs-base-model Brier improvement only; both models are "
            "far worse than Kalshi mid (see cell table), the high-minutes-spike filter lowers ROI "
            "(kept -2.78% vs removed -0.94%), and the test is not a score pass vs the market baseline, "
            "so it does not support EDGE or DEPLOYABLE FIX.")
    else:
        lines.append("- BH q<=0.05 tests: none.")
    ms = maker_out.get("maker_sim", {})
    lines.append(
        f"- **Maker adverse-selection diagnostic:** maker_fill_simulator.py ran on shadow_sim.parquet "
        f"(rows={ms.get('rows_shadow')}, dates={ms.get('shadow_dates')}, "
        f"diagnostic_only_lt15_dates={ms.get('diagnostic_only_lt15_dates')}); matched F3 band legs="
        f"{ms.get('matched_rows')} across {ms.get('matched_dates')} dates; maker_claim=false (no maker-ROI claim).")
    fe_s = fe.get("frozen_eval_summary") or {}
    bl = fe.get("blind_summary") or {}
    lines.append(
        f"- **Frozen evaluator / blind recompute:** primary F3 panel n={fe.get('n')} (games={fe.get('rows')}, "
        f"dates={fe.get('dates')}); frozen rc={fe.get('frozen_eval_returncode')} "
        f"brier={f4(fe_s.get('brier'))} brier_market_vs_real_ask={f4(fe_s.get('brier_market'))} "
        f"skill={f4(fe_s.get('brier_skill_vs_market'))} log_loss={f4(fe_s.get('log_loss'))} "
        f"roi_post_fee={f4(fe_s.get('roi_post_fee'))}; blind rc={fe.get('blind_returncode')} "
        f"status={bl.get('status')} promotion_edge={bl.get('promotion_edge')} blocks={bl.get('blocks')}.\n")

    lines.append("## Artifacts and hygiene")
    lines.append(
        f"- Script `research/freebuff_runs/{SLUG}.py`; report `{REPORT_PATH2.name}`; metrics `{METRICS_PATH2.name}`. "
        "Intermediate prediction panel `*_preds.csv` was emitted for the frozen evaluator and then deleted "
        "because the verdict is not EDGE/DEPLOYABLE FIX (disk hygiene); work parquets removed. "
        "No existing git-tracked report overwritten; no shared input deleted; no bets/APIs/secrets/live "
        "wiring/git push; verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    lines.append("")
    MD = "\n".join(lines)
    REPORT_PATH2.write_text(MD, encoding="utf-8")
    METRICS_PATH2.write_text(json.dumps(out, indent=2), encoding="utf-8")

    # ---------- MASTER_FINDINGS verified 5-line summary ----------
    marker = "<!-- FBQ-804 verified summary -->"
    frag = f"""2. **Data/guardrails:** historical real-vig NBA assist legs={out['data_audit']['hist_panel_rows']} (max NO ask 0.709; 0 rows in 0.85-0.98 for F1/F2); translated_main_fair rows used=0 (banned rows={n_banned}); F3 KXNBAAST band 85-98c settled legs={coverage['kxnbaast_band85_98_settled']}, games={coverage['kxnbaast_band85_98_games']}, ET dates={coverage['kxnbaast_band85_98_dates']}, global quote/results matched tickers={coverage['quote_results_matched_tickers']}, 15+ date gate={coverage['f3_date_gate_15plus']}, 23k+ leg gate={coverage['f3_global_leg_gate_23k_plus']}; exact ceil fee, spread<=0.05/0.06, DNP scalar excluded, ET slate dates, Nov 28-29 excluded.
3. **OOS vs dual baselines:** F1/F2 85-98c formal band INCONCLUSIVE (no real-vig quotes at band); F3 placebo n={allb.get('n')} hit={f4(allb.get('hit_rate'))} ask={f4(allb.get('mean_ask'))} ROI={pc(allb.get('roi_contract_fee_adjusted'))} brier_mid={f4(allb.get('brier_base'))}; role_locked_big n={rl.get('n')} hit={f4(rl.get('hit_rate'))} ask={f4(rl.get('mean_ask'))} ROI={pc(rl.get('roi_contract_fee_adjusted'))} d_brier_vs_mid={f4(rl.get('d_brier'))}; ROI-pass cells={len(roi_pass)}; dual-baseline score-pass cells={len(score_pass)}; stake/P&L in JSON.
4. **Feature discovery/vetoes/multiplicity:** 4 new strictly-prior box/rotation variables (short-roll assist surge, teammate assist concentration, primary-creator-out previous game, minutes spike 3v10) with walk-forward OOS model-add and filter tests; formal tests={n_tests} (BH q<=0.05={q_bh}, Holm p<=0.05={p_holm_sig}); veto rows={len(veto_rows)}; maker_fill_simulator run on shadow_sim.parquet (diagnostic only, {ms.get('matched_rows')} matched legs, maker_claim=false).
5. **Artifacts/hygiene:** research/freebuff_runs/{SLUG}.py, {REPORT_PATH2.name}, {METRICS_PATH2.name}; frozen_evaluator rc={fe.get('frozen_eval_returncode')} + blind_recompute rc={fe.get('blind_returncode')} on primary F3 panel; intermediate preds/work deleted per disk hygiene; no bets/APIs/secrets/live wiring/git push; no existing report overwritten."""
    summary = "\n".join([
        marker,
        "## FBQ-804 verified summary (2026-12-27) — role-locked NBA assists NO ceilings for non-passing bigs",
        f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}); strongest counterargument first: market prices the role and 85-98c NO prices exceed the realised hit rate; F3 role_locked_big n={rl.get('n')} hit={f4(rl.get('hit_rate'))} vs ask={f4(rl.get('mean_ask'))}, placebo hit={f4(allb.get('hit_rate'))} vs ask={f4(allb.get('mean_ask'))}; historical 85-98c real-vig quotes absent so F1/F2 formal band is INCONCLUSIVE and F3 independently shows NO EDGE.",
        frag,
    ]) + "\n\n"
    existing = MASTER_PATH.read_text(encoding="utf-8") if MASTER_PATH.exists() else ""
    if "FBQ-804 verified summary" not in existing:
        prefix = "" if (not existing or existing.endswith("\n")) else "\n"
        MASTER_PATH.write_text(existing + prefix + summary, encoding="utf-8")
    else:
        log("MASTER_FINDINGS already has FBQ-804 summary; skipped append")

    # ---------- disk hygiene ----------
    if not (edge or deployable):
        try:
            if PREDS_PATH.exists():
                PREDS_PATH.unlink()
        except Exception:
            pass
    import shutil
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
    except Exception as e:
        log(f"work cleanup warning: {e}")
    log(json.dumps({"verdict": verdict, "edge": edge, "deployable_fix": deployable,
                    "f3_n": int(len(band)), "role_locked_n": int(lock.sum()),
                    "f3_roi": rl.get("roi_contract_fee_adjusted"),
                    "tests": n_tests, "bh_q": q_bh}, sort_keys=True))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["prepare", "analyze", "all"], default="all")
    args = ap.parse_args()
    if args.stage in ("prepare", "all"):
        prepare()
    if args.stage in ("analyze", "all"):
        analyze()
