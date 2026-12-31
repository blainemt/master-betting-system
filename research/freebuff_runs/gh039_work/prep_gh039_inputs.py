#!/usr/bin/env python3
"""GH-039 input preparation (control-plane, lightweight extraction only).

Reads: fs_parlay_legs.parquet, fs_nba_base.parquet, data/nba_factors/player_features.pkl,
fs_nhl_dataset.parquet, data/raw/nhl_names.json, data/raw/nfl_week_*.csv,
research/runpod_gpu/batch19_build/data/nfl_games.parquet, data/raw/nba_v2/box/*.json,
data/raw/nba_box/*.json, data/raw/nhl_box/*.json, data/odds_hist.db (read-only URI),
gh036_work/inputs/f3_audit.parquet, gh037_work/inputs/kalshi_85_95.parquet,
gh036_work/inputs/sharp_event_odds.parquet, quote_time_log snapshots.

Writes only under research/freebuff_runs/gh039_work/inputs/.
No SQLite writes; odds_hist.db opened with ?mode=ro only.
"""
from __future__ import annotations

import csv
import glob
import json
import re
import sqlite3
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "gh039_work"
IN = WORK / "inputs"
IN.mkdir(parents=True, exist_ok=True)
ET = ZoneInfo("America/New_York")
NOV_EXCL = {"11-28", "11-29"}

log_lines = []


def log(msg):
    s = f"[gh039-prep {datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}"
    print(s, flush=True)
    log_lines.append(s)


def norm_name(s) -> str:
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def name_key(full: str) -> str:
    """initial + last-name upper alnum key, e.g. 'James Harden' -> JHARDEN."""
    n = norm_name(full)
    if not n:
        return ""
    toks = n.split()
    if len(toks) == 1:
        return toks[0].upper()
    return (toks[0][0] + toks[-1]).upper()


def strip_accents_upper(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^A-Z0-9]+", "", s.upper())


def exclude_nov(df, col):
    md = pd.to_datetime(df[col].astype(str)).dt.strftime("%m-%d")
    return df[~md.isin(NOV_EXCL)].copy()


# ---------------------------------------------------------------- 1. legs_hist
def build_legs_hist():
    cols = ["sport", "season", "date", "gid", "entity", "player_key", "market",
            "side", "line", "ask", "fair", "hit", "price_source", "actual", "alt_dist"]
    fs = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=cols)
    x = fs[(fs.alt_dist == 0) & (fs.sport.isin(["NBA", "NFL", "NHL"]))].copy()
    x = x.drop(columns=["alt_dist"])
    x["date"] = x["date"].astype(str)
    n0 = len(x)
    x = exclude_nov(x, "date")
    x["hit"] = x["hit"].astype("int8")
    for c in ["line", "ask", "fair", "actual"]:
        x[c] = pd.to_numeric(x[c], errors="coerce")
    x["player_norm"] = x["entity"].map(norm_name)
    x.to_parquet(IN / "legs_hist.parquet", index=False)
    log(f"legs_hist rows={len(x):,} (raw {n0:,}, nov-excl {n0 - len(x):,}) "
        f"by_sport={x.sport.value_counts().to_dict()} "
        f"dates={x.date.nunique()} price_source={x.price_source.value_counts().to_dict()}")
    return x


# ---------------------------------------------------------------- 2. logs_hist
def build_logs_hist():
    frames = []

    # NBA: player_features.pkl (full player-game logs) + pid->name from fs_nba_base
    base = pd.read_parquet(HERE / "fs_nba_base.parquet",
                           columns=["pid", "player", "team", "date_et"])
    pid_name = (base.dropna(subset=["pid", "player"])
                    .drop_duplicates("pid")[["pid", "player"]]
                    .assign(pid=lambda d: d.pid.astype(str)))
    pf = pd.read_pickle(ROOT / "data/nba_factors/player_features.pkl")
    pf = pf[pd.to_numeric(pf.get("season"), errors="coerce").isin([2023, 2024, 2025])].copy()
    pf["pid"] = pf["pid"].astype(str)
    pf = pf.merge(pid_name, on="pid", how="left")
    nm_cov = pf["player"].notna().mean()
    pf = pf[pf["player"].notna()].copy()
    dnp = pd.to_numeric(pf.get("dnp"), errors="coerce").fillna(0)
    mn = pd.to_numeric(pf.get("min"), errors="coerce").fillna(0)
    pf = pf[(dnp == 0) & (mn > 0)].copy()
    nba = pd.DataFrame({
        "sport": "NBA",
        "player": pf["player"].map(norm_name),
        "team": pf["team"].astype(str),
        "date": pd.to_datetime(pf["date"].astype(str)).dt.strftime("%Y-%m-%d"),
        "gid": pf["gid"].astype(str),
        "m_pts": pd.to_numeric(pf["pts"], errors="coerce"),
        "m_reb": pd.to_numeric(pf["reb"], errors="coerce"),
        "m_ast": pd.to_numeric(pf["ast"], errors="coerce"),
        "m_tpm": pd.to_numeric(pf["tpm"], errors="coerce"),
    })
    frames.append(nba)
    log(f"NBA logs from player_features.pkl: rows={len(nba):,} pid_name_cov={nm_cov:.3f} "
        f"dates={nba.date.min()}..{nba.date.max()} players={nba.player.nunique()}")

    # NHL: fs_nhl_dataset + nhl_names.json (pid -> full name)
    names = json.load(open(ROOT / "data/raw/nhl_names.json"))
    nhl_raw = pd.read_parquet(
        ROOT / "research/agent37_fleet/jobs/afl4_priced_inputs/track_c/fs_nhl_dataset.parquet",
        columns=["pid", "team", "date", "y_points", "y_sog", "season", "gid"])
    nhl_raw["pid"] = nhl_raw["pid"].astype(str)
    nhl_raw["player"] = nhl_raw["pid"].map(names)
    cov = nhl_raw["player"].notna().mean()
    nhl_raw = nhl_raw[nhl_raw["player"].notna()].copy()
    nhl = pd.DataFrame({
        "sport": "NHL",
        "player": nhl_raw["player"].map(norm_name),
        "team": nhl_raw["team"].astype(str),
        "date": pd.to_datetime(nhl_raw["date"].astype(str)).dt.strftime("%Y-%m-%d"),
        "gid": nhl_raw["gid"].astype(str),
        "m_points": pd.to_numeric(nhl_raw["y_points"], errors="coerce"),
        "m_sog": pd.to_numeric(nhl_raw["y_sog"], errors="coerce"),
    })
    nhl = nhl[nhl.m_points.notna() | nhl.m_sog.notna()]
    frames.append(nhl)
    log(f"NHL logs from fs_nhl_dataset: rows={len(nhl):,} name_cov={cov:.3f} "
        f"dates={nhl.date.min()}..{nhl.date.max()} players={nhl.player.nunique()}")

    # NFL: nfl_week_*.csv player-game stats + game dates from nfl_games.parquet
    sched = pd.read_parquet(
        ROOT / "research/runpod_gpu/batch19_build/data/nfl_games.parquet",
        columns=["game_id", "gameday"])
    sched["game_id"] = sched["game_id"].astype(str)
    parts = []
    usecols = ["player_display_name", "team", "game_id", "season", "week",
               "receptions", "receiving_yards", "rushing_yards", "passing_yards"]
    for yr in [2023, 2024, 2025, 2026]:
        p = ROOT / f"data/raw/nfl_week_{yr}.csv"
        if not p.exists():
            continue
        d = pd.read_csv(p, usecols=usecols, low_memory=False)
        parts.append(d)
    nfl = pd.concat(parts, ignore_index=True)
    nfl = nfl.merge(sched, on="game_id", how="left")
    miss = nfl["gameday"].isna().mean()
    nfl = nfl[nfl["gameday"].notna()].copy()
    nfl = nfl[nfl["player_display_name"].notna()].copy()
    # keep only seasons covered by the study legs (2023-2026)
    nfl = nfl[pd.to_numeric(nfl["season"], errors="coerce").between(2023, 2026)].copy()
    nflx = pd.DataFrame({
        "sport": "NFL",
        "player": nfl["player_display_name"].map(norm_name),
        "team": nfl["team"].astype(str),
        "date": pd.to_datetime(nfl["gameday"].astype(str)).dt.strftime("%Y-%m-%d"),
        "gid": nfl["game_id"].astype(str),
        "m_receptions": pd.to_numeric(nfl["receptions"], errors="coerce"),
        "m_rec_yds": pd.to_numeric(nfl["receiving_yards"], errors="coerce"),
        "m_rush_yds": pd.to_numeric(nfl["rushing_yards"], errors="coerce"),
        "m_pass_yds": pd.to_numeric(nfl["passing_yards"], errors="coerce"),
    })
    frames.append(nflx)
    log(f"NFL logs from nfl_week csvs: rows={len(nflx):,} gameday_miss={miss:.4f} "
        f"dates={nflx.date.min()}..{nflx.date.max()} players={nflx.player.nunique()}")

    logs = pd.concat(frames, ignore_index=True)
    # one row per (sport, player, date): first occurrence (stats identical across rows)
    logs = logs.drop_duplicates(["sport", "player", "date"])
    logs.to_parquet(IN / "logs_hist.parquet", index=False)
    log(f"logs_hist total={len(logs):,} by_sport={logs.sport.value_counts().to_dict()}")
    return logs


# ------------------------------------------------- 3. logs_2026 (NBA + NHL boxes)
def parse_espn_stat(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return 0.0, 0.0
    s = str(v)
    if "-" in s:
        a, b = s.split("-", 1)
        try:
            return float(a), float(b)
        except ValueError:
            return 0.0, 0.0
    try:
        return float(s), float(s)
    except ValueError:
        return 0.0, 0.0


def _num(v, default=0.0):
    try:
        f = float(v)
        return f if np.isfinite(f) else default
    except (TypeError, ValueError):
        return default


def build_logs_2026():
    rows = []
    # NBA (ESPN team-box format, UTC date -> ET)
    files = []
    for pat in [str(ROOT / "data/raw/nba_v2/box/*.json"), str(ROOT / "data/raw/nba_box/*.json")]:
        files.extend(sorted(glob.glob(pat)))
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
        raw = str(d.get("date", ""))
        try:
            date_et = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        for t in d.get("players", []) or []:
            ab = str((t.get("team") or {}).get("abbreviation", "") or "")
            if not ab:
                continue
            st = (t.get("statistics") or [{}])[0]
            names = [str(x).upper() for x in (st.get("names") or [])]
            idx = {nm: i for i, nm in enumerate(names)}
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete", {}) or {}
                name = str(ath.get("displayName", "") or "")
                vals = a.get("stats", []) or []

                def gv(key, default=None):
                    i = idx.get(key)
                    if i is None or i >= len(vals):
                        return default
                    return vals[i]

                mn = _num(gv("MIN"))
                dnp_flag = bool(a.get("didNotPlay", False))
                played = int((not dnp_flag) and np.isfinite(mn) and mn > 0)
                if not played or not name:
                    continue
                _, tpm = parse_espn_stat(gv("3PT"))
                rows.append((date_et, gid, ab, name,
                             _num(gv("PTS")), _num(gv("REB")), _num(gv("AST")), tpm))
    nba26 = pd.DataFrame(rows, columns=["date", "gid", "team", "player",
                                        "m_pts", "m_reb", "m_ast", "m_tpm"])
    nba26["sport"] = "NBA"
    nba26["player"] = nba26["player"].map(norm_name)
    log(f"NBA 2026-27 boxes: files={len(files)} games={len(seen)} rows={len(nba26):,} "
        f"dates={nba26.date.min()}..{nba26.date.max()}")

    # NHL (ESPN nhl_box format; gameDate already ET date)
    nhl_rows = []
    for p in sorted(glob.glob(str(ROOT / "data/raw/nhl_box/*.json"))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        date_et = str(d.get("gameDate", ""))[:10]
        gid = str(d.get("id", ""))
        pb = d.get("playerByGameStats") or {}
        for side in ["awayTeam", "homeTeam"]:
            blk = pb.get(side) or {}
            ab = str((d.get(side) or {}).get("abbrev", "") or "")
            for pos in ["forwards", "defense", "goalies"]:
                for pl in blk.get(pos) or []:
                    nm = ((pl.get("name") or {}).get("default")) or ""
                    if not nm:
                        continue
                    nhl_rows.append((date_et, gid, ab, nm,
                                     _num(pl.get("points")), _num(pl.get("sog"))))
    nhl26 = pd.DataFrame(nhl_rows, columns=["date", "gid", "team", "player",
                                            "m_points", "m_sog"])
    nhl26["sport"] = "NHL"
    nhl26["player"] = nhl26["player"].map(norm_name)
    log(f"NHL 2026-27 boxes: rows={len(nhl26):,} dates={nhl26.date.min()}..{nhl26.date.max()}")

    out = pd.concat([nba26, nhl26], ignore_index=True)
    out = out.drop_duplicates(["sport", "player", "date"])
    out.to_parquet(IN / "logs_2026.parquet", index=False)
    log(f"logs_2026 total={len(out):,} by_sport={out.sport.value_counts().to_dict()}")
    return out


# ------------------------------------------------------- 4. consensus_hist (odds)
SPORT_KEY = {"basketball_nba": "NBA", "americanfootball_nfl": "NFL", "icehockey_nhl": "NHL"}


def build_consensus_hist():
    con = sqlite3.connect(f"file:{ROOT / 'data/odds_hist.db'}?mode=ro", uri=True)
    ev = pd.read_sql_query(
        "SELECT sport, event_id, commence_time FROM events", con)
    con.close()
    ev["et_date"] = (pd.to_datetime(ev["commence_time"], format="ISO8601", utc=True)
                     .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    ev["cutoff"] = (pd.to_datetime(ev["commence_time"], format="ISO8601", utc=True)
                    - timedelta(hours=6)).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    ev = ev[ev.sport.isin(SPORT_KEY)].copy()

    # pull grouped book counts (all snapshots) + close-window counts via SQL
    con = sqlite3.connect(f"file:{ROOT / 'data/odds_hist.db'}?mode=ro", uri=True)
    q_all = """
      SELECT e.sport AS osport, e.event_id, e.commence_time, p.market, p.player, p.line,
             COUNT(DISTINCT p.book) AS n_books_all, COUNT(*) AS n_snap
      FROM prop_lines p
      JOIN events e ON e.event_id = p.event_id AND e.sport = p.sport
      WHERE e.sport IN ('basketball_nba','americanfootball_nfl','icehockey_nhl')
      GROUP BY 1,2,3,4,5,6
    """
    q_close = """
      SELECT e.sport AS osport, e.event_id, p.market, p.player, p.line,
             COUNT(DISTINCT p.book) AS n_books_close
      FROM prop_lines p
      JOIN events e ON e.event_id = p.event_id AND e.sport = p.sport
      WHERE e.sport IN ('basketball_nba','americanfootball_nfl','icehockey_nhl')
        AND p.snapshot_ts >= strftime('%Y-%m-%dT%H:%M:%SZ', julianday(e.commence_time) - 0.25)
      GROUP BY 1,2,3,4,5
    """
    a = pd.read_sql_query(q_all, con)
    c = pd.read_sql_query(q_close, con)
    con.close()
    a = a.merge(c, on=["osport", "event_id", "market", "player", "line"], how="left")
    a["n_books_close"] = a["n_books_close"].fillna(0).astype(int)
    a = a.merge(ev[["event_id", "et_date"]], on="event_id", how="left")
    a["sport"] = a["osport"].map(SPORT_KEY)
    a["player_norm"] = a["player"].map(norm_name)
    out = a[["sport", "et_date", "market", "player_norm", "line",
             "n_books_all", "n_books_close", "n_snap"]].copy()
    out["line"] = pd.to_numeric(out["line"], errors="coerce")
    out = out[out.et_date.notna()]
    out = out.drop_duplicates(["sport", "et_date", "market", "player_norm", "line"])
    out.to_parquet(IN / "consensus_hist.parquet", index=False)
    log(f"consensus_hist rows={len(out):,} by_sport={out.sport.value_counts().to_dict()} "
        f"dates={out.et_date.min()}..{out.et_date.max()} "
        f"close_mean={out.n_books_close.mean():.2f} all_mean={out.n_books_all.mean():.2f}")
    return out


# ------------------------------------------------------------------ 5. f3 legs
def build_f3():
    f = pd.read_parquet(HERE / "gh036_work/inputs/f3_audit.parquet")
    keep = ["ticker", "series", "sport", "slate_date", "line", "side", "bid", "ask",
            "hit", "minutes_to_tip", "game_key"]
    f = f[keep].copy()
    f["slate_date"] = f["slate_date"].astype(str)
    f = exclude_nov(f, "slate_date")
    # ticker -> player/team from quote_time_log (one snapshot per ET date, cols only)
    files = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_202612*.parquet")))
    maps = []
    wanted = set(f["slate_date"].unique())
    for p in files:
        stem = Path(p).stem  # snap_20261203T0610Z
        ds = stem.split("_")[1][:8]
        et_date = f"{ds[:4]}-{ds[4:6]}-{ds[6:8]}"
        # snapshot UTC date may be one day earlier than ET slate date; keep all Dec files
        try:
            d = pd.read_parquet(p, columns=["ticker", "player", "team"])
        except Exception:
            continue
        d = d.dropna(subset=["player"])
        d = d[d["player"].astype(str).str.len() > 0]
        maps.append(d.drop_duplicates("ticker"))
    mp = pd.concat(maps, ignore_index=True).drop_duplicates("ticker")
    mp["player_norm"] = mp["player"].map(norm_name)
    f = f.merge(mp[["ticker", "player_norm", "team"]], on="ticker", how="left")
    cov = f["player_norm"].notna().mean()
    log(f"f3 rows={len(f):,} ticker_player_cov={cov:.4f} dates={f.slate_date.nunique()} "
        f"by_sport={f.sport.value_counts().to_dict()}")
    f.to_parquet(IN / "f3_legs.parquet", index=False)
    return f


# --------------------------------------------------------- 6. kalshi 85-95 legs
def parse_kalshi_ticker(t):
    """-> (series, player_code, suffix, line) with line = suffix - 0.5 when numeric."""
    parts = str(t).split("-")
    series = parts[0] if parts else ""
    suffix = parts[-1] if len(parts) > 1 else ""
    code = parts[-2] if len(parts) > 2 else ""
    line = np.nan
    if re.fullmatch(r"\d+", suffix):
        line = float(suffix) - 0.5
    return series, code, suffix, line


def split_player_code(code):
    """'CLEJHARDEN1' -> ('CLE','JHARDEN','1') ; returns team, namepart, jersey."""
    m = re.match(r"^([A-Z]{3})(.*?)(\d+)$", str(code))
    if not m:
        return "", str(code), ""
    return m.group(1), m.group(2), m.group(3)


def build_k85():
    k = pd.read_parquet(HERE / "gh037_work/inputs/kalshi_85_95.parquet")
    k = k[k["leg_type"].astype(str).str.startswith("player")].copy()
    k = exclude_nov(k, "date")
    parsed = k["kalshi_ticker"].map(parse_kalshi_ticker)
    k["series"] = [p[0] for p in parsed]
    k["player_code"] = [p[1] for p in parsed]
    k["line"] = [p[3] for p in parsed]
    sp = k["player_code"].map(split_player_code)
    k["team_code"] = [p[0] for p in sp]
    k["namepart"] = [p[1] for p in sp]
    k["jersey"] = [p[2] for p in sp]
    k["name_key"] = k["namepart"].astype(str).str.upper()
    SERIES_MKT = {
        "KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm",
        "KXNFLREC": "player_receptions", "KXNFLRECYDS": "player_reception_yds",
        "KXNFLRSHYDS": "player_rush_yds", "KXNFLPASSYDS": "player_pass_yds",
        "KXNHLPTS": "player_points",
    }
    k["market"] = k["series"].map(SERIES_MKT)
    out = k[["date", "sport", "kalshi_ticker", "series", "market", "side", "bid", "ask",
             "outcome_hit", "player_code", "team_code", "name_key", "jersey", "line",
             "stat_family", "quote_minutes_before_start"]].copy()
    out = out.rename(columns={"outcome_hit": "hit"})
    out["hit"] = out["hit"].astype("int8")
    out["side"] = out["side"].astype(str).str.lower()
    out["date"] = out["date"].astype(str)
    out = out[out.market.notna() & out.line.notna()].copy()
    out.to_parquet(IN / "k85_legs.parquet", index=False)
    log(f"k85 player legs={len(out):,} by_sport={out.sport.value_counts().to_dict()} "
        f"dates={out.date.nunique()} ask[{out.ask.min():.2f},{out.ask.max():.2f}] "
        f"line_parse_ok={out.line.notna().mean():.3f}")
    return out


# --------------------------------------------- 7. sharp close consensus (Dec-2026)
def build_sharp_cons():
    s = pd.read_parquet(HERE / "gh036_work/inputs/sharp_event_odds.parquet")
    s = s[s["kind"].astype(str).isin(["close"])].copy()
    s = s[s["sport"].isin(["nba", "nhl", "ncaab"])].copy()
    s = s[s["player"].notna()].copy()
    mkts = ["player_points", "player_rebounds", "player_assists", "player_threes",
            "player_shots_on_goal"]
    s = s[s["market"].isin(mkts)].copy()
    s["et_date"] = (pd.to_datetime(s["commence_time"].astype(str), format="ISO8601", utc=True)
                    .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    s["price"] = pd.to_numeric(s["price"], errors="coerce")
    s = s[s.price.notna()].copy()
    s["imp"] = np.where(s.price > 0, 100.0 / (s.price + 100.0), (-s.price) / ((-s.price) + 100.0))
    s["player_norm"] = s["player"].map(norm_name)
    piv = (s.pivot_table(index=["et_date", "player_norm", "market", "point", "bookmaker"],
                         columns="outcome", values="imp", aggfunc="mean")
             .reset_index())
    if "Over" in piv.columns and "Under" in piv.columns:
        piv = piv.dropna(subset=["Over", "Under"])
        piv["fair_over"] = piv["Over"] / (piv["Over"] + piv["Under"])
        agg = piv.groupby(["et_date", "player_norm", "market", "point"], as_index=False).agg(
            n_books_close=("fair_over", "count"),
            cons_fair_over=("fair_over", "median"))
    else:
        agg = pd.DataFrame(columns=["et_date", "player_norm", "market", "point",
                                    "n_books_close", "cons_fair_over"])
    agg = agg.rename(columns={"point": "line"})
    agg.to_parquet(IN / "sharp_cons_f3.parquet", index=False)
    log(f"sharp_cons_f3 rows={len(agg):,} dates={agg.et_date.nunique() if len(agg) else 0} "
        f"by_mkt={agg.market.value_counts().to_dict() if len(agg) else {}}")
    return agg


# ---------------------------------------------------------------------- audit
def main():
    t0 = datetime.now(timezone.utc)
    legs = build_legs_hist()
    build_logs_hist()
    build_logs_2026()
    build_consensus_hist()
    build_f3()
    build_k85()
    build_sharp_cons()
    sizes = {p.name: round(p.stat().st_size / 1e6, 2) for p in sorted(IN.glob("*.parquet"))}
    meta = {
        "generated_utc": t0.isoformat(),
        "elapsed_s": round((datetime.now(timezone.utc) - t0).total_seconds(), 1),
        "inputs_mb": sizes,
        "nov_excluded": sorted(NOV_EXCL),
        "log": log_lines,
    }
    (IN / "prep_meta.json").write_text(json.dumps(meta, indent=2))
    log(f"DONE sizes={sizes}")


if __name__ == "__main__":
    main()
