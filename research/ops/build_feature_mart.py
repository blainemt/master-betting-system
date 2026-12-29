#!/usr/bin/env python3
"""Shared pre-computed Parquet feature mart + free public PBP/stint ingestion.

Core mart (default):
  Reads data/odds_hist.db STRICTLY read-only (URI ?mode=ro + PRAGMA query_only=ON),
  keeps only events/snapshots with ET slate date <= 2026-12-26, and writes compact
  zstd Parquet under research/feature_mart/:
      events.parquet
      prop_lines/sport=<sport>/part-0.parquet   (implied / no-vig fair probs added)
      odds_event_summary.parquet
      runs.parquet, ledger.parquet
      manifest.json, README.md

PBP / stint / lineup cache (--pbp or --all):
  $0 public endpoints only, cached as compact Parquet under research/feature_mart/pbp/:
      NBA : ESPN public scoreboard + summary play-by-play/boxscore (quarter stints,
            Q1/Q4 minutes, usage/FGA/REB/AST per minute)
      NFL : nflverse GitHub Parquet releases (play-by-play, snap counts, air yards,
            pass_oe, red-zone / target shares)
      NHL : official NHL API play-by-play + shift charts (EV/PP/SH TOI, shot attempts,
            SOG, goalie saves, empty-net intervals)
      MLB : MLB StatsAPI live feed (pitch counts, times-through-order, K%/BB%/hard-hit%,
            bullpen usage)
      opportunity_volume.parquet + opportunity_volume_stats.json  (North-Star KPI baseline)

Safety:
  * NEVER opens master.db, pm.db, snapshots.db, or any DB other than odds_hist.db.
  * NEVER reads Dec 27+ holdout: every date filter is ET slate date <= cutoff.
  * All fetches are sequential, streaming / per-game, and compact; no heavy compute.
  * Existing git-tracked .md/.json reports are never overwritten.

Usage:
  python3 research/ops/build_feature_mart.py                 # core mart only
  python3 research/ops/build_feature_mart.py --core --pbp    # core + PBP cache
  python3 research/ops/build_feature_mart.py --pbp --sports nba,nfl,nhl,mlb
  python3 research/ops/build_feature_mart.py --load-bench
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "odds_hist.db"
OUT_DIR = ROOT / "research" / "feature_mart"
PBP_DIR = OUT_DIR / "pbp"
CUTOFF_MAX = "2026-12-26"
PROTECTED_DB_NAMES = {"master.db", "pm.db", "snapshots.db", "game_lines.db", "lineups.db", "dabble_board.db", "x_news.db"}
ET = ZoneInfo("America/New_York")
PT = ZoneInfo("America/Los_Angeles")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

NBA_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
NBA_SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary"
NFLVERSE_PBP = "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{season}.parquet"
NFLVERSE_SNAPS = "https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_{season}.parquet"
NFLVERSE_PLAYERS = "https://github.com/nflverse/nflverse-data/releases/download/players/players.parquet"
NHL_SCHEDULE = "https://api-web.nhle.com/v1/schedule/{date}"
NHL_PBP = "https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play"
NHL_SHIFTS = "https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={gid}"
MLB_SCHEDULE = "https://statsapi.mlb.com/api/v1/schedule"
MLB_LIVE = "https://statsapi.mlb.com/api/v1.1/game/{pk}/feed/live"


# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------
def now_utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def utc_to_et_date(value) -> str | None:
    dt = parse_utc(value)
    if dt is None:
        return None
    return dt.astimezone(ET).strftime("%Y-%m-%d")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def git_tracked(path: Path) -> bool:
    try:
        rel = path.resolve().relative_to(ROOT.resolve())
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", "--", str(rel)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        return r.returncode == 0
    except Exception:
        return False


def safe_report_path(path: Path) -> Path:
    """No-overwrite guard: never overwrite a git-tracked .md/.json report."""
    if path.exists() and path.suffix.lower() in (".md", ".json") and git_tracked(path):
        stem, suffix = path.stem, path.suffix
        for i in range(2, 100):
            cand = path.with_name(f"{stem}_v{i}{suffix}")
            if not cand.exists():
                return cand
        raise RuntimeError(f"cannot find free versioned name for {path}")
    return path


def write_json_guard(path: Path, obj) -> Path:
    target = safe_report_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")
    os.replace(tmp, target)
    return target


def write_rows_parquet(path: Path, rows, columns: list[str] | None = None) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        if columns:
            tbl = pa.table({c: pa.array([], type=pa.string()) for c in columns})
            pq.write_table(tbl, path, compression="zstd")
        return 0
    df = pd.DataFrame(rows)
    if columns:
        for c in columns:
            if c not in df.columns:
                df[c] = None
        df = df[columns]
    tbl = pa.Table.from_pandas(df, preserve_index=False)
    pq.write_table(tbl, path, compression="zstd", use_dictionary=True)
    return len(df)


def _file_meta(path: Path) -> dict:
    if not path.exists():
        return {"exists": False}
    try:
        pf = pq.ParquetFile(path)
        cols = pf.schema_arrow.names
        rows = pf.metadata.num_rows
    except Exception:
        cols, rows = [], 0
    return {
        "path": str(path.relative_to(ROOT)),
        "bytes": path.stat().st_size,
        "rows": int(rows),
        "sha256": sha256_file(path),
        "columns": cols,
    }


def _timed_read(path: Path) -> dict:
    t0 = time.perf_counter()
    tbl = pq.read_table(path)
    dt = time.perf_counter() - t0
    return {"path": str(path.relative_to(ROOT)), "rows": tbl.num_rows,
            "load_seconds": round(dt, 4), "bytes": path.stat().st_size}


def _http_get(url: str, timeout: float = 30.0, retries: int = 2) -> bytes:
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept": "application/json, text/plain, */*",
                "Referer": "https://www.nhl.com/" if "nhle.com" in url else "https://www.espn.com/",
            })
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as exc:  # noqa: BLE001
            last = exc
            if attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
    raise last  # type: ignore[misc]


def _get_json(url: str, timeout: float = 30.0, retries: int = 2):
    return json.loads(_http_get(url, timeout=timeout, retries=retries).decode("utf-8", errors="replace"))


def _download_to(url: str, dest: Path, timeout: float = 180.0) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    last = None
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout) as resp, open(dest, "wb") as fh:
                shutil.copyfileobj(resp, fh, length=1 << 20)
            return dest
        except Exception as exc:  # noqa: BLE001
            last = exc
            if attempt == 0:
                time.sleep(2.0)
    raise last  # type: ignore[misc]


def _safe_int(v):
    try:
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return None
        return int(v)
    except (TypeError, ValueError):
        return None


def _safe_float(v):
    try:
        if v is None:
            return None
        f = float(v)
        return None if (np.isnan(f) or np.isinf(f)) else f
    except (TypeError, ValueError):
        return None


def _norm_person(name) -> str:
    if name is None:
        return ""
    s = str(name).lower().replace(".", "").replace("'", "").replace("-", " ")
    s = " ".join(s.split())
    # strip common suffixes used by nflverse display names
    for suffix in (" jr", " sr", " ii", " iii", " iv"):
        if s.endswith(suffix):
            s = s[: -len(suffix)]
    return s


def _mmss_to_sec(value) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        parts = text.split(":")
        if len(parts) == 2:
            return float(parts[0]) * 60.0 + float(parts[1])
        if len(parts) == 1:
            return float(parts[0])
    except ValueError:
        return None
    return None


# ---------------------------------------------------------------------------
# Core feature mart from odds_hist.db (strictly read-only)
# ---------------------------------------------------------------------------
PROP_SCHEMA = pa.schema([
    ("sport", pa.string()), ("event_id", pa.string()), ("commence_time", pa.string()),
    ("slate_date_et", pa.string()), ("home", pa.string()), ("away", pa.string()),
    ("snapshot_ts", pa.string()), ("book", pa.string()), ("market", pa.string()),
    ("player", pa.string()), ("line", pa.float64()), ("over_price", pa.float64()),
    ("under_price", pa.float64()), ("over_implied_prob", pa.float64()),
    ("under_implied_prob", pa.float64()), ("over_fair_novig", pa.float64()),
    ("under_fair_novig", pa.float64()), ("vig", pa.float64()),
    ("hours_before_commence", pa.float64()), ("is_pregame", pa.bool_()),
])


def _american_prob(price: np.ndarray) -> np.ndarray:
    p = np.full(price.shape, np.nan, dtype=np.float64)
    valid = np.isfinite(price) & (price != 0)
    pos = valid & (price > 0)
    neg = valid & (price < 0)
    p[pos] = 100.0 / (price[pos] + 100.0)
    p[neg] = (-price[neg]) / ((-price[neg]) + 100.0)
    return p


def _chunk_to_table(df: pd.DataFrame) -> pa.Table:
    cols = {c: df[c].to_numpy() for c in ("line", "over_price", "under_price", "over_implied_prob",
                                          "under_implied_prob", "over_fair_novig", "under_fair_novig",
                                          "vig", "hours_before_commence")}
    str_cols = ("sport", "event_id", "commence_time", "slate_date_et", "home", "away",
                "snapshot_ts", "book", "market", "player")
    arrays = {}
    for c in str_cols:
        arrays[c] = pa.array([None if pd.isna(v) else str(v) for v in df[c].tolist()], type=pa.string())
    for c, arr in cols.items():
        arrays[c] = pa.array(arr.astype(np.float64), type=pa.float64())
    arrays["is_pregame"] = pa.array(df["is_pregame"].to_numpy(dtype=bool), type=pa.bool_())
    return pa.table({f.name: arrays[f.name] for f in PROP_SCHEMA})


def build_core(out_dir: Path = OUT_DIR, db_path: Path = DB_PATH, cutoff: str = CUTOFF_MAX) -> dict:
    if db_path.name != "odds_hist.db":
        raise RuntimeError(f"refusing to open non-odds_hist DB: {db_path.name}")
    if db_path.name in PROTECTED_DB_NAMES:
        raise RuntimeError(f"refusing protected DB: {db_path.name}")
    if cutoff > CUTOFF_MAX:
        raise RuntimeError(f"cutoff {cutoff} exceeds hard holdout max {CUTOFF_MAX}")
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    uri = f"file:{db_path}?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=60)
    con.execute("PRAGMA query_only = ON")
    try:
        # --- events (ET slate date first; never slice raw UTC) ---
        ev = pd.read_sql_query("SELECT sport,event_id,commence_time,home,away FROM events", con)
        comm = pd.to_datetime(ev["commence_time"], utc=True, errors="coerce")
        ev["slate_date_et"] = comm.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        ev = ev[ev["slate_date_et"].notna() & (ev["slate_date_et"] <= cutoff)].copy()
        ev = ev.sort_values(["slate_date_et", "sport", "event_id"]).reset_index(drop=True)
        ev_out = ev.rename(columns={"commence_time": "commence_time_utc"})
        ev_out["commence_dt"] = pd.to_datetime(ev_out["commence_time_utc"], utc=True, errors="coerce")
        ev_out = ev_out[["sport", "event_id", "commence_time_utc", "slate_date_et", "home", "away"]]
        pq.write_table(pa.Table.from_pandas(ev_out, preserve_index=False),
                       out_dir / "events.parquet", compression="zstd")
        ev_map = {}
        for row in ev.itertuples(index=False):
            ev_map[str(row.event_id)] = {
                "sport": row.sport, "slate": row.slate_date_et,
                "commence": parse_utc(row.commence_time), "home": row.home, "away": row.away,
            }
        valid_ids = set(ev_map)

        # --- prop_lines streamed in chunks, partitioned by sport ---
        prop_dir = out_dir / "prop_lines"
        if prop_dir.exists():
            shutil.rmtree(prop_dir)
        writers: dict[str, pq.ParquetWriter] = {}
        per_sport_rows: dict[str, int] = defaultdict(int)
        total_rows = 0
        select_cols = ["sport", "event_id", "commence_time", "home", "away", "snapshot_ts",
                       "book", "market", "player", "line", "over_price", "under_price"]
        cur = con.execute("SELECT " + ",".join(select_cols) + " FROM prop_lines")
        chunk_size = 25000
        while True:
            rows = cur.fetchmany(chunk_size)
            if not rows:
                break
            df = pd.DataFrame(rows, columns=select_cols)
            df = df[df["event_id"].astype(str).isin(valid_ids)].copy()
            if df.empty:
                continue
            comm = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
            snap = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
            df["slate_date_et"] = comm.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
            snap_et = snap.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
            df["hours_before_commence"] = (comm - snap).dt.total_seconds() / 3600.0
            df["is_pregame"] = snap < comm
            df = df[df["slate_date_et"].notna() & (df["slate_date_et"] <= cutoff)
                    & snap_et.notna() & (snap_et <= cutoff)].copy()
            if df.empty:
                continue
            po = _american_prob(df["over_price"].to_numpy(dtype=np.float64))
            pu = _american_prob(df["under_price"].to_numpy(dtype=np.float64))
            df["over_implied_prob"] = po
            df["under_implied_prob"] = pu
            denom = po + pu
            with np.errstate(divide="ignore", invalid="ignore"):
                df["over_fair_novig"] = np.where(denom > 0, po / denom, np.nan)
                df["under_fair_novig"] = np.where(denom > 0, pu / denom, np.nan)
            df["vig"] = np.where(denom > 0, denom - 1.0, np.nan)
            for sport, sub in df.groupby("sport", sort=False):
                tbl = _chunk_to_table(sub)
                if sport not in writers:
                    pdir = prop_dir / f"sport={sport}"
                    pdir.mkdir(parents=True, exist_ok=True)
                    writers[sport] = pq.ParquetWriter(pdir / "part-0.parquet", PROP_SCHEMA,
                                                      compression="zstd", use_dictionary=True)
                writers[sport].write_table(tbl)
                per_sport_rows[str(sport)] += len(sub)
                total_rows += len(sub)
        for w in writers.values():
            w.close()

        # --- compact odds_event_summary ---
        agg = pd.read_sql_query(
            "SELECT sport,event_id,COUNT(*) AS n_quotes,COUNT(DISTINCT book) AS n_books,"
            "COUNT(DISTINCT market) AS n_markets,COUNT(DISTINCT player) AS n_players,"
            "MIN(snapshot_ts) AS min_snapshot_ts,MAX(snapshot_ts) AS max_snapshot_ts "
            "FROM prop_lines GROUP BY sport,event_id", con)
        agg = agg[agg["event_id"].astype(str).isin(valid_ids)].copy()
        agg["slate_date_et"] = agg["event_id"].astype(str).map(lambda x: ev_map[x]["slate"])
        agg = agg[agg["slate_date_et"] <= cutoff].sort_values(["slate_date_et", "sport", "event_id"])
        pq.write_table(pa.Table.from_pandas(agg, preserve_index=False),
                       out_dir / "odds_event_summary.parquet", compression="zstd")

        # --- tiny audit tables ---
        runs = pd.read_sql_query("SELECT run_id,sport,run_set FROM runs", con)
        pq.write_table(pa.Table.from_pandas(runs, preserve_index=False),
                       out_dir / "runs.parquet", compression="zstd")
        ledger = pd.read_sql_query("SELECT id,run_id,ts,endpoint,cost,remaining,used,used_delta,status FROM ledger", con)
        pq.write_table(pa.Table.from_pandas(ledger, preserve_index=False),
                       out_dir / "ledger.parquet", compression="zstd")
    finally:
        con.close()

    # --- manifest + load timing ---
    files = {}
    for name in ("events.parquet", "odds_event_summary.parquet", "runs.parquet", "ledger.parquet"):
        files[name] = _file_meta(out_dir / name)
        files[name].update(_timed_read(out_dir / name))
    for sport in sorted(per_sport_rows):
        p = prop_dir / f"sport={sport}" / "part-0.parquet"
        m = _file_meta(p)
        m.update(_timed_read(p))
        m["partition"] = f"prop_lines/sport={sport}/part-0.parquet"
        files[f"prop_lines_sport={sport}"] = m
    manifest_path = out_dir / "manifest.json"
    manifest = {}
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            manifest = {}
    manifest["core"] = {
        "built_at_utc": now_utc_iso(),
        "source_db": str(db_path.relative_to(ROOT)),
        "source_db_bytes": db_path.stat().st_size,
        "source_db_mtime_utc": datetime.fromtimestamp(db_path.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "read_only": True,
        "cutoff_slate_date_et": cutoff,
        "events": int(len(ev_out)),
        "prop_lines_rows": int(total_rows),
        "prop_lines_by_sport": {k: int(v) for k, v in sorted(per_sport_rows.items())},
        "files": files,
        "build_seconds": round(time.perf_counter() - t0, 2),
        "notes": "American prices converted to implied/no-vig fair probabilities; real book quotes only (no synthetic asks).",
    }
    out_manifest = write_json_guard(manifest_path, manifest)
    return {"manifest": str(out_manifest), **manifest["core"]}


# ---------------------------------------------------------------------------
# NBA PBP / boxscore / rotation stints (ESPN public API)
# ---------------------------------------------------------------------------
def _parse_minutes(value) -> float:
    if value is None:
        return 0.0
    text = str(value).strip()
    if not text:
        return 0.0
    try:
        if ":" in text:
            m, s = text.split(":", 1)
            return float(m) + float(s) / 60.0
        return float(text)
    except ValueError:
        return 0.0


def _parse_made_att(value) -> tuple[float, float]:
    if value is None:
        return (0.0, 0.0)
    text = str(value).strip()
    if "-" in text:
        a, b = text.split("-", 1)
        try:
            return (float(a), float(b))
        except ValueError:
            return (0.0, 0.0)
    return (0.0, 0.0)


def _parse_clock(display) -> float | None:
    if display is None:
        return None
    try:
        text = str(display).strip()
        parts = text.split(":")
        if len(parts) == 2:
            return float(parts[0]) * 60.0 + float(parts[1])
        return float(parts[0])
    except ValueError:
        return None


def _nba_elapsed(period: int, clock_sec: float | None) -> float | None:
    if clock_sec is None:
        return None
    p = max(1, int(period or 1))
    if p <= 4:
        return (p - 1) * 720.0 + max(0.0, 720.0 - clock_sec)
    return 4 * 720.0 + (p - 5) * 300.0 + max(0.0, 300.0 - clock_sec)


def _overlap(a: float, b: float, lo: float, hi: float) -> float:
    return max(0.0, min(b, hi) - max(a, lo))


def fetch_nba_pbp(pbp_dir: Path, end_date: str, days: int, cutoff: str) -> tuple[dict, list[dict], list[str]]:
    end = min(date.fromisoformat(min(end_date or cutoff, cutoff)), date.fromisoformat(cutoff))
    start = end - timedelta(days=max(1, days) - 1)
    games_rows, plays_rows, stint_rows, box_rows, opp_rows = [], [], [], [], []
    warnings = []
    games_seen = 0
    for i in range((end - start).days + 1):
        day = start + timedelta(days=i)
        ds = day.strftime("%Y%m%d")
        try:
            sb = _get_json(f"{NBA_SCOREBOARD}?dates={ds}", timeout=25)
        except Exception as exc:
            warnings.append(f"nba scoreboard {day}: {exc!r}")
            continue
        for ev in sb.get("events", []):
            gid = str(ev.get("id") or "")
            if not gid:
                continue
            gdt = ev.get("date")
            slate = utc_to_et_date(gdt)
            if not slate or slate > cutoff:
                continue
            completed = bool(((ev.get("status") or {}).get("type") or {}).get("completed"))
            if not completed:
                continue
            try:
                summary = _get_json(f"{NBA_SUMMARY}?event={gid}", timeout=30)
            except Exception as exc:
                warnings.append(f"nba summary {gid}: {exc!r}")
                continue
            comp = ((summary.get("header") or {}).get("competitions") or [{}])[0]
            game_dt = comp.get("date") or gdt
            slate = utc_to_et_date(game_dt) or slate
            if slate > cutoff:
                continue
            teams = {}
            for c in comp.get("competitors", []):
                t = c.get("team") or {}
                tid = str(t.get("id") or "")
                teams[c.get("homeAway")] = {
                    "id": tid, "abbr": t.get("abbreviation"), "name": t.get("displayName") or t.get("name"),
                    "score": _safe_int(c.get("score")),
                }
            home, away = teams.get("home", {}), teams.get("away", {})
            games_rows.append({
                "game_id": gid, "slate_date_et": slate, "game_datetime_utc": game_dt,
                "home_team_id": home.get("id"), "home_abbrev": home.get("abbr"), "home_score": home.get("score"),
                "away_team_id": away.get("id"), "away_abbrev": away.get("abbr"), "away_score": away.get("score"),
            })
            player_names = {}
            starters: dict[str, set] = defaultdict(set)
            seen_box = set()
            for team_block in (summary.get("boxscore") or {}).get("players", []):
                tb_team = team_block.get("team") or {}
                tid = str(tb_team.get("id") or "")
                abbr = tb_team.get("abbreviation")
                if abbr is None:
                    for side in ("home", "away"):
                        if teams.get(side, {}).get("id") == tid:
                            abbr = teams[side].get("abbr")
                for stat_block in team_block.get("statistics", []) or []:
                    names = stat_block.get("names") or []
                    idx = {str(n): i for i, n in enumerate(names)}
                    for ath in stat_block.get("athletes", []) or []:
                        a = ath.get("athlete") or {}
                        pid = str(a.get("id") or "")
                        if not pid:
                            continue
                        pname = a.get("displayName") or a.get("shortName") or pid
                        player_names[pid] = pname
                        starter = bool(ath.get("starter"))
                        dnp = bool(ath.get("didNotPlay"))
                        if starter and not dnp:
                            starters[tid].add(pid)
                        key = (tid, pid)
                        if key in seen_box:
                            continue
                        seen_box.add(key)
                        st = ath.get("stats") or []

                        def sv(name):
                            j = idx.get(name)
                            return st[j] if j is not None and j < len(st) else None

                        min_box = _parse_minutes(sv("MIN"))
                        fgm, fga = _parse_made_att(sv("FG"))
                        tpm, tpa = _parse_made_att(sv("3PT"))
                        ftm, fta = _parse_made_att(sv("FT"))

                        def nv(name):
                            v = sv(name)
                            try:
                                return float(v)
                            except (TypeError, ValueError):
                                return 0.0

                        pts, reb, ast = nv("PTS"), nv("REB"), nv("AST")
                        tov, stl, blk = nv("TO"), nv("STL"), nv("BLK")
                        denom = max(min_box, 0.1) if min_box > 0 else np.nan
                        box_rows.append({
                            "game_id": gid, "slate_date_et": slate, "team_id": tid, "team_abbrev": abbr,
                            "player_id": pid, "player_name": pname, "starter": starter, "did_not_play": dnp,
                            "minutes_box": round(min_box, 3), "pts": pts, "fgm": fgm, "fga": fga,
                            "tpm": tpm, "tpa": tpa, "ftm": ftm, "fta": fta, "rebounds": reb, "assists": ast,
                            "turnovers": tov, "steals": stl, "blocks": blk,
                            "fga_per_min": round(fga / denom, 4) if denom == denom else None,
                            "rebounds_per_min": round(reb / denom, 4) if denom == denom else None,
                            "assists_per_min": round(ast / denom, 4) if denom == denom else None,
                            "usage_proxy_per_min": round((fga + 0.44 * fta + tov) / denom, 4) if denom == denom else None,
                        })
            # plays + sub-derived stints
            plays_raw = sorted((summary.get("plays") or []), key=lambda p: _safe_int(p.get("sequenceNumber")) or 0)
            on_court = {tid: set(players) for tid, players in starters.items() if players}
            stint_start = {tid: {pid: 0.0 for pid in players} for tid, players in on_court.items()}
            max_elapsed = 0.0
            max_period = 4
            for p in plays_raw:
                per = _safe_int((p.get("period") or {}).get("number")) or 1
                max_period = max(max_period, per)
                clock_sec = _parse_clock((p.get("clock") or {}).get("displayValue"))
                elapsed = _nba_elapsed(per, clock_sec)
                if elapsed is not None:
                    max_elapsed = max(max_elapsed, elapsed)
                team_id = str((p.get("team") or {}).get("id") or "")
                ptype = str((p.get("type") or {}).get("text") or "")
                participants = [str(x.get("athlete", {}).get("id")) for x in (p.get("participants") or [])
                                if (x.get("athlete") or {}).get("id")]
                plays_rows.append({
                    "game_id": gid, "slate_date_et": slate, "period": per,
                    "clock": (p.get("clock") or {}).get("displayValue"),
                    "seconds_elapsed": None if elapsed is None else round(elapsed, 2),
                    "team_id": team_id or None, "type": ptype,
                    "text": p.get("text"), "away_score": _safe_int(p.get("awayScore")),
                    "home_score": _safe_int(p.get("homeScore")),
                    "scoring_play": bool(p.get("scoringPlay")),
                    "points_attempted": _safe_int(p.get("pointsAttempted")),
                    "athlete_ids": ",".join(participants) if participants else None,
                })
                if ptype.lower() == "substitution" and team_id in on_court and elapsed is not None and len(participants) >= 2:
                    entrant, leaver = participants[0], participants[1]
                    oc = on_court[team_id]
                    if leaver in oc and entrant not in oc:
                        st = stint_start[team_id].pop(leaver, None)
                        if st is not None and elapsed > st:
                            stint_rows.append({
                                "game_id": gid, "slate_date_et": slate, "team_id": team_id,
                                "player_id": leaver, "player_name": player_names.get(leaver, leaver),
                                "start_sec": round(st, 2), "end_sec": round(elapsed, 2),
                                "duration_sec": round(elapsed - st, 2),
                            })
                        oc.discard(leaver)
                        oc.add(entrant)
                        stint_start[team_id][entrant] = elapsed
            end_elapsed = 4 * 720.0 + max(0, max_period - 4) * 300.0
            if max_elapsed > end_elapsed:
                end_elapsed = max_elapsed
            for tid, startmap in stint_start.items():
                for pid, st in list(startmap.items()):
                    if end_elapsed > st:
                        stint_rows.append({
                            "game_id": gid, "slate_date_et": slate, "team_id": tid,
                            "player_id": pid, "player_name": player_names.get(pid, pid),
                            "start_sec": round(st, 2), "end_sec": round(end_elapsed, 2),
                            "duration_sec": round(end_elapsed - st, 2),
                        })
            # merge derived stints into box minutes
            agg = defaultdict(lambda: {"sec": 0.0, "q1": 0.0, "q4": 0.0})
            for srow in stint_rows:
                if srow["game_id"] != gid:
                    continue
                k = (srow["team_id"], srow["player_id"])
                a, b = srow["start_sec"], srow["end_sec"]
                agg[k]["sec"] += (b - a)
                agg[k]["q1"] += _overlap(a, b, 0.0, 720.0)
                agg[k]["q4"] += _overlap(a, b, 2160.0, 2880.0)
            for brow in box_rows:
                if brow["game_id"] != gid:
                    continue
                a = agg.get((brow["team_id"], brow["player_id"]))
                sec = a["sec"] if a else 0.0
                brow["stint_minutes"] = round(sec / 60.0, 3)
                brow["q1_minutes"] = round((a["q1"] if a else 0.0) / 60.0, 3)
                brow["q4_minutes"] = round((a["q4"] if a else 0.0) / 60.0, 3)
                brow["minutes_gap_vs_box"] = round(brow["stint_minutes"] - brow["minutes_box"], 3)
                if brow["minutes_box"] > 0 and row_ok(brow):
                    opp_rows.append({
                        "sport": "NBA", "game_id": gid, "slate_date_et": slate,
                        "player_id": brow["player_id"], "player_name": brow["player_name"],
                        "team": brow["team_abbrev"], "role": "player",
                        "opp_type": "minutes", "opp_value": brow["minutes_box"], "source": "espn_boxscore",
                    })
                    opp_rows.append({
                        "sport": "NBA", "game_id": gid, "slate_date_et": slate,
                        "player_id": brow["player_id"], "player_name": brow["player_name"],
                        "team": brow["team_abbrev"], "role": "player",
                        "opp_type": "fga", "opp_value": brow["fga"], "source": "espn_boxscore",
                    })
            games_seen += 1
    cols_play = ["game_id", "slate_date_et", "period", "clock", "seconds_elapsed", "team_id", "type",
                 "text", "away_score", "home_score", "scoring_play", "points_attempted", "athlete_ids"]
    cols_stint = ["game_id", "slate_date_et", "team_id", "player_id", "player_name",
                  "start_sec", "end_sec", "duration_sec"]
    cols_box = ["game_id", "slate_date_et", "team_id", "team_abbrev", "player_id", "player_name",
                "starter", "did_not_play", "minutes_box", "stint_minutes", "q1_minutes", "q4_minutes",
                "minutes_gap_vs_box", "pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "rebounds", "assists",
                "turnovers", "steals", "blocks", "fga_per_min", "rebounds_per_min", "assists_per_min",
                "usage_proxy_per_min"]
    write_rows_parquet(pbp_dir / "nba_games.parquet", games_rows)
    write_rows_parquet(pbp_dir / "nba_plays.parquet", plays_rows, cols_play)
    write_rows_parquet(pbp_dir / "nba_stints.parquet", stint_rows, cols_stint)
    write_rows_parquet(pbp_dir / "nba_player_box.parquet", box_rows, cols_box)
    meta = {"sport": "NBA", "source": "ESPN public scoreboard/summary API",
            "window": f"{start.isoformat()}..{end.isoformat()}", "games": games_seen,
            "plays": len(plays_rows), "stints": len(stint_rows), "player_box_rows": len(box_rows),
            "warnings": warnings[:20], "warning_count": len(warnings)}
    return meta, opp_rows, warnings


def row_ok(row) -> bool:
    try:
        return row.get("minutes_box") is not None and row.get("minutes_box") > 0 and not row.get("did_not_play")
    except Exception:
        return False


# ---------------------------------------------------------------------------
# NFL PBP + snaps (nflverse GitHub parquet releases)
# ---------------------------------------------------------------------------
def fetch_nfl_pbp(pbp_dir: Path, seasons: tuple[int, ...], cutoff: str) -> tuple[dict, list[dict], list[str]]:
    tmp = pbp_dir / ".tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    warnings: list[str] = []
    pbp_parts, snap_parts = [], []
    pfr_to_gsis: dict[str, str] = {}
    try:
        pfile_players = tmp / "players.parquet"
        try:
            _download_to(NFLVERSE_PLAYERS, pfile_players, timeout=120)
            pschema = pq.read_schema(pfile_players)
            pcols = [c for c in ("pfr_id", "gsis_id") if c in pschema.names]
            if len(pcols) == 2:
                pdf = pq.read_table(pfile_players, columns=pcols).to_pandas()
                for r in pdf.dropna().itertuples(index=False):
                    pfr_to_gsis[str(r.pfr_id).strip()] = str(r.gsis_id).strip()
        except Exception as exc:
            warnings.append(f"nfl players crosswalk: {exc!r}")
        for season in seasons:
            pfile = tmp / f"play_by_play_{season}.parquet"
            sfile = tmp / f"snap_counts_{season}.parquet"
            try:
                if not pfile.exists():
                    _download_to(NFLVERSE_PBP.format(season=season), pfile, timeout=240)
                if not sfile.exists():
                    _download_to(NFLVERSE_SNAPS.format(season=season), sfile, timeout=120)
            except Exception as exc:
                warnings.append(f"nfl {season} download: {exc!r}")
                continue
            schema = pq.read_schema(pfile)
            pbp_cols = [c for c in [
                "play_id", "game_id", "game_date", "season", "week", "posteam", "defteam", "qtr",
                "down", "ydstogo", "yardline_100", "game_seconds_remaining", "play_type",
                "yards_gained", "pass_attempt", "rush_attempt", "complete_pass", "air_yards",
                "pass_length", "pass_location", "qb_dropback", "qb_scramble",
                "passer_player_name", "passer_player_id", "receiver_player_name", "receiver_player_id",
                "rusher_player_name", "rusher_player_id", "passing_yards", "receiving_yards",
                "rushing_yards", "xpass", "pass_oe", "epa", "wp", "score_differential",
                "touchdown", "interception", "sack", "desc",
            ] if c in schema.names]
            tbl = pq.read_table(pfile, columns=pbp_cols)
            df = tbl.to_pandas()
            if "game_date" in df.columns:
                df["game_date"] = pd.to_datetime(df["game_date"], errors="coerce").dt.strftime("%Y-%m-%d")
                df = df[df["game_date"].notna() & (df["game_date"] <= cutoff)].copy()
            if "season" in df.columns:
                df = df[df["season"].astype(str) == str(season)].copy()
            pbp_parts.append(df)
            # snaps
            sschema = pq.read_schema(sfile)
            snap_cols = [c for c in [
                "game_id", "season", "week", "player", "pfr_player_id", "position", "team", "opponent",
                "offense_snaps", "offense_pct", "defense_snaps", "defense_pct", "st_snaps", "st_pct",
            ] if c in sschema.names]
            sdf = pq.read_table(sfile, columns=snap_cols).to_pandas()
            gmap = df.drop_duplicates("game_id")[["game_id", "game_date"]].copy()
            sdf["game_id"] = sdf["game_id"].astype(str)
            gmap["game_id"] = gmap["game_id"].astype(str)
            sdf = sdf.merge(gmap, on="game_id", how="inner")
            if "season" in sdf.columns:
                sdf = sdf[sdf["season"].astype(str) == str(season)].copy()
            snap_parts.append(sdf)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    opp_rows: list[dict] = []
    if not pbp_parts:
        meta = {"sport": "NFL", "source": "nflverse GitHub parquet releases",
                "seasons": list(seasons), "games": 0, "plays": 0, "snaps": 0,
                "warnings": warnings[:20], "warning_count": len(warnings)}
        return meta, opp_rows, warnings
    pbp = pd.concat(pbp_parts, ignore_index=True)
    snaps = pd.concat(snap_parts, ignore_index=True) if snap_parts else pd.DataFrame()
    if "game_date" in pbp.columns:
        pbp = pbp[pbp["game_date"] <= cutoff].copy()
    for col in ("pass_attempt", "rush_attempt", "complete_pass", "qb_dropback", "sack", "interception", "touchdown"):
        if col in pbp.columns:
            pbp[col] = pbp[col].fillna(False).astype(bool)
    if "yardline_100" in pbp.columns:
        pbp["yardline_100"] = pd.to_numeric(pbp["yardline_100"], errors="coerce")
    if "pass_oe" in pbp.columns:
        pbp["pass_oe"] = pd.to_numeric(pbp["pass_oe"], errors="coerce")

    # team-game opportunity context
    team_frames = []
    if "posteam" in pbp.columns:
        grp = pbp[pbp["posteam"].notna()].groupby(["game_id", "posteam"], dropna=True)
        team = grp.agg(
            team_plays=("play_type", lambda s: int(s.isin(["pass", "run", "punt", "field_goal", "kickoff"]).sum())),
            team_dropbacks=("qb_dropback", "sum"),
            team_pass_attempts=("pass_attempt", "sum"),
            team_rush_attempts=("rush_attempt", "sum"),
            team_pass_oe=("pass_oe", "mean"),
            team_xpass=("xpass", "mean"),
            team_air_yards=("air_yards", "sum"),
        ).reset_index().rename(columns={"posteam": "team"})
        if "yardline_100" in pbp.columns:
            rz = pbp[pbp["posteam"].notna() & (pbp["yardline_100"] <= 20) & (pbp["pass_attempt"] | pbp["rush_attempt"])]
            rzg = rz.groupby(["game_id", "posteam"]).agg(
                team_red_zone_plays=("yardline_100", "size"),
                team_red_zone_passes=("pass_attempt", "sum"),
                team_red_zone_rushes=("rush_attempt", "sum"),
            ).reset_index().rename(columns={"posteam": "team"})
            team = team.merge(rzg, on=["game_id", "team"], how="left")
        gm = pbp.drop_duplicates("game_id")[["game_id", "game_date"]].copy()
        gm["game_id"] = gm["game_id"].astype(str)
        team["game_id"] = team["game_id"].astype(str)
        team = team.merge(gm, on="game_id", how="left")
        team = team[team["game_date"] <= cutoff]
        team_frames.append(team)
        write_rows_parquet(pbp_dir / "nfl_team_opportunity.parquet", team.to_dict("records"))

    # player-game offensive stats
    stat_parts = []
    id_parts = []
    if "receiver_player_name" in pbp.columns:
        rec = pbp[pbp["receiver_player_name"].notna()].copy()
        rec["norm_name"] = rec["receiver_player_name"].map(_norm_person)
        rec["team"] = rec["posteam"]
        rec["rz_target"] = ((rec.get("yardline_100", 999) <= 20) & rec["pass_attempt"]).astype(int)
        agg = rec.groupby(["game_id", "team", "norm_name"]).agg(
            targets=("pass_attempt", "sum"), receptions=("complete_pass", "sum"),
            rec_yards=("receiving_yards", "sum"), air_yards=("air_yards", "sum"),
            red_zone_targets=("rz_target", "sum"),
        ).reset_index()
        stat_parts.append(agg)
        if "receiver_player_id" in rec.columns:
            id_parts.append(rec[["game_id", "team", "norm_name", "receiver_player_id"]].rename(
                columns={"receiver_player_id": "gsis_id"}))
    if "rusher_player_name" in pbp.columns:
        rush = pbp[pbp["rusher_player_name"].notna()].copy()
        rush["norm_name"] = rush["rusher_player_name"].map(_norm_person)
        rush["team"] = rush["posteam"]
        rush["rz_carry"] = ((rush.get("yardline_100", 999) <= 20) & rush["rush_attempt"]).astype(int)
        agg = rush.groupby(["game_id", "team", "norm_name"]).agg(
            carries=("rush_attempt", "sum"), rush_yards=("rushing_yards", "sum"),
            red_zone_carries=("rz_carry", "sum"),
        ).reset_index()
        stat_parts.append(agg)
        if "rusher_player_id" in rush.columns:
            id_parts.append(rush[["game_id", "team", "norm_name", "rusher_player_id"]].rename(
                columns={"rusher_player_id": "gsis_id"}))
    if "passer_player_name" in pbp.columns:
        pas = pbp[pbp["passer_player_name"].notna()].copy()
        pas["norm_name"] = pas["passer_player_name"].map(_norm_person)
        pas["team"] = pas["posteam"]
        agg = pas.groupby(["game_id", "team", "norm_name"]).agg(
            dropbacks=("qb_dropback", "sum"), pass_attempts=("pass_attempt", "sum"),
            pass_yards=("passing_yards", "sum"), interceptions=("interception", "sum"),
            sacks=("sack", "sum"),
        ).reset_index()
        stat_parts.append(agg)
        if "passer_player_id" in pas.columns:
            id_parts.append(pas[["game_id", "team", "norm_name", "passer_player_id"]].rename(
                columns={"passer_player_id": "gsis_id"}))
    player_stats = None
    if stat_parts:
        player_stats = stat_parts[0]
        for part in stat_parts[1:]:
            player_stats = player_stats.merge(part, on=["game_id", "team", "norm_name"], how="outer")
        if id_parts:
            idmap = pd.concat(id_parts, ignore_index=True).dropna(subset=["gsis_id"])
            idmap = idmap[~idmap["gsis_id"].astype(str).isin(["", "nan", "None"])]
            idmap = idmap.drop_duplicates(["game_id", "team", "norm_name"], keep="first")
            player_stats = player_stats.merge(idmap, on=["game_id", "team", "norm_name"], how="left")
        if team_frames:
            player_stats = player_stats.merge(
                team_frames[0][["game_id", "team", "team_pass_attempts", "team_dropbacks",
                                "team_air_yards", "team_red_zone_plays", "team_pass_oe"]],
                on=["game_id", "team"], how="left")
        for c in ("targets", "receptions", "rec_yards", "air_yards", "red_zone_targets", "carries",
                  "rush_yards", "red_zone_carries", "dropbacks", "pass_attempts", "pass_yards",
                  "interceptions", "sacks"):
            if c not in player_stats.columns:
                player_stats[c] = 0
            player_stats[c] = player_stats[c].fillna(0)
        player_stats["opportunity_attempts"] = player_stats["targets"] + player_stats["carries"]
        player_stats["red_zone_opps"] = player_stats["red_zone_targets"] + player_stats["red_zone_carries"]
        denom_ta = player_stats["team_pass_attempts"].replace(0, np.nan)
        denom_ay = player_stats["team_air_yards"].replace(0, np.nan)
        denom_rz = player_stats["team_red_zone_plays"].replace(0, np.nan)
        denom_db = player_stats["team_dropbacks"].replace(0, np.nan)
        player_stats["target_share"] = (player_stats["targets"] / denom_ta).round(4)
        player_stats["air_yard_share"] = (player_stats["air_yards"] / denom_ay).round(4)
        player_stats["red_zone_share"] = (player_stats["red_zone_opps"] / denom_rz).round(4)
        player_stats["route_participation_proxy"] = (player_stats["targets"] / denom_db).round(4)

    opp_df = pd.DataFrame()
    if not snaps.empty and player_stats is not None:
        snaps["game_id"] = snaps["game_id"].astype(str)
        snaps["team"] = snaps["team"].astype(str)
        snaps["norm_name"] = snaps["player"].map(_norm_person)
        snaps["gsis_id"] = snaps["pfr_player_id"].astype("string").str.strip().map(pfr_to_gsis)
        snaps["match_key"] = np.where(
            snaps["gsis_id"].notna() & (snaps["gsis_id"].astype(str) != ""),
            "gid:" + snaps["gsis_id"].astype(str), "name:" + snaps["norm_name"].astype(str))
        offense = snaps[(snaps.get("offense_snaps", 0).fillna(0) > 0)].copy()
        player_stats["game_id"] = player_stats["game_id"].astype(str)
        player_stats["team"] = player_stats["team"].astype(str)
        if "gsis_id" in player_stats.columns:
            player_stats["gsis_id"] = player_stats["gsis_id"].astype("string").str.strip()
            player_stats["match_key"] = np.where(
                player_stats["gsis_id"].notna() & (player_stats["gsis_id"].astype(str) != ""),
                "gid:" + player_stats["gsis_id"].astype(str),
                "name:" + player_stats["norm_name"].astype(str))
        else:
            player_stats["match_key"] = "name:" + player_stats["norm_name"].astype(str)
        stats_merge = player_stats.drop(columns=[c for c in ("norm_name", "gsis_id") if c in player_stats.columns])
        opp_df = offense.merge(stats_merge, on=["game_id", "team", "match_key"], how="left")
        if team_frames:
            tcols = [c for c in ("team_pass_attempts", "team_dropbacks", "team_air_yards",
                                 "team_red_zone_plays", "team_pass_oe", "team_xpass", "team_plays")
                     if c in team_frames[0].columns]
            td = team_frames[0][["game_id", "team"] + tcols].drop_duplicates(["game_id", "team"])
            opp_df = opp_df.drop(columns=[c for c in tcols if c in opp_df.columns])
            opp_df = opp_df.merge(td, on=["game_id", "team"], how="left")
        for c in ("targets", "receptions", "rec_yards", "air_yards", "red_zone_targets", "carries",
                  "rush_yards", "red_zone_carries", "opportunity_attempts", "red_zone_opps"):
            if c in opp_df.columns:
                opp_df[c] = opp_df[c].fillna(0)
        write_rows_parquet(pbp_dir / "nfl_opportunity.parquet", opp_df.to_dict("records"))
        for rec_row in opp_df.to_dict("records"):
            if rec_row.get("offense_snaps") is not None and float(rec_row.get("offense_snaps") or 0) > 0:
                opp_rows.append({
                    "sport": "NFL", "game_id": str(rec_row.get("game_id")),
                    "slate_date_et": rec_row.get("game_date"), "player_id": rec_row.get("pfr_player_id") or rec_row.get("norm_name"),
                    "player_name": rec_row.get("player"), "team": rec_row.get("team"),
                    "role": rec_row.get("position"),
                    "opp_type": "offense_snaps", "opp_value": float(rec_row.get("offense_snaps") or 0),
                    "source": "nflverse_snap_counts",
                })
                opp_rows.append({
                    "sport": "NFL", "game_id": str(rec_row.get("game_id")),
                    "slate_date_et": rec_row.get("game_date"), "player_id": rec_row.get("pfr_player_id") or rec_row.get("norm_name"),
                    "player_name": rec_row.get("player"), "team": rec_row.get("team"),
                    "role": rec_row.get("position"),
                    "opp_type": "attempts", "opp_value": float(rec_row.get("opportunity_attempts") or 0),
                    "source": "nflverse_pbp+snaps",
                })
    if not snaps.empty:
        write_rows_parquet(pbp_dir / "nfl_snaps.parquet", snaps.to_dict("records"))
    play_cols = [c for c in [
        "play_id", "game_id", "game_date", "season", "week", "posteam", "defteam", "qtr", "down",
        "ydstogo", "yardline_100", "game_seconds_remaining", "play_type", "yards_gained",
        "pass_attempt", "rush_attempt", "complete_pass", "air_yards", "pass_length", "pass_location",
        "qb_dropback", "qb_scramble", "passer_player_name", "passer_player_id",
        "receiver_player_name", "receiver_player_id", "rusher_player_name", "rusher_player_id",
        "xpass", "pass_oe", "epa", "wp", "score_differential",
        "touchdown", "interception", "sack", "desc",
    ] if c in pbp.columns]
    write_rows_parquet(pbp_dir / "nfl_plays.parquet", pbp[play_cols].to_dict("records"))
    meta = {
        "sport": "NFL", "source": "nflverse GitHub parquet releases",
        "seasons": list(seasons), "window": f"..{cutoff}",
        "games": int(pbp["game_id"].nunique()) if "game_id" in pbp.columns else 0,
        "plays": int(len(pbp)), "snaps": int(len(snaps)), "opportunity_rows": int(len(opp_df)),
        "warnings": warnings[:20], "warning_count": len(warnings),
        "notes": "route_participation_proxy = targets/team_dropbacks (no free route feed in current nflverse release).",
    }
    return meta, opp_rows, warnings


# ---------------------------------------------------------------------------
# NHL PBP + shift charts (official NHL API)
# ---------------------------------------------------------------------------
NHL_PERIOD_LEN = {1: 1200.0, 2: 1200.0, 3: 1200.0}


def _nhl_period_len(period: int, period_type: str | None = None) -> float:
    return 1200.0 if period <= 3 else 300.0


def _nhl_shift_hours(gid: int, shift_data: list, plays_game: list[dict], home_id, home_abbrev):
    """Return (toi_rows, empty_rows) classifying each shift by situationCode."""
    segs_by_period = defaultdict(list)
    by_period = defaultdict(list)
    for row in plays_game:
        per = _safe_int(row.get("period"))
        if per is None:
            continue
        by_period[per].append(row)
    for per, prows in by_period.items():
        prows = sorted(prows, key=lambda r: (r.get("elapsed_in_period_sec") if r.get("elapsed_in_period_sec") is not None else 0.0))
        plen = _nhl_period_len(per)
        state = None
        prev = 0.0
        for r in prows:
            t = min(max(float(r.get("elapsed_in_period_sec") or 0.0), 0.0), plen)
            code = r.get("situation_code")
            if state is None:
                state = str(code) if code else "1551"
            if t > prev:
                segs_by_period[per].append((prev, t, state))
            if code:
                state = str(code)
            if t > prev:
                prev = t
        if plen > prev:
            segs_by_period[per].append((prev, plen, state or "1551"))

    empty_rows = []
    for per, segs in segs_by_period.items():
        for a, b, code in segs:
            code = str(code).zfill(4)
            if len(code) != 4 or not code.isdigit():
                continue
            away_g, away_sk, home_sk, home_g = (int(c) for c in code)
            if away_g == 0 and b > a:
                empty_rows.append({"game_id": gid, "period": per, "side": "away",
                                   "start_sec": round(a, 2), "end_sec": round(b, 2),
                                   "duration_sec": round(b - a, 2), "situation_code": code})
            if home_g == 0 and b > a:
                empty_rows.append({"game_id": gid, "period": per, "side": "home",
                                   "start_sec": round(a, 2), "end_sec": round(b, 2),
                                   "duration_sec": round(b - a, 2), "situation_code": code})

    agg = defaultdict(lambda: {"ev": 0.0, "pp": 0.0, "sh": 0.0, "shifts": 0})
    names = {}
    for s in shift_data:
        per = _safe_int(s.get("period"))
        st = _mmss_to_sec(s.get("startTime"))
        en = _mmss_to_sec(s.get("endTime"))
        if per is None or st is None or en is None or en <= st:
            continue
        pid = s.get("playerId")
        if pid is None:
            continue
        team_id = s.get("teamId")
        team_abbrev = s.get("teamAbbrev")
        is_home = (str(team_id) == str(home_id)) or (team_abbrev == home_abbrev)
        pname = " ".join(x for x in (s.get("firstName"), s.get("lastName")) if x).strip()
        if pname:
            names[pid] = pname
        key = (pid, team_id, team_abbrev, pname)
        agg[key]["shifts"] += 1
        segs = segs_by_period.get(per) or []
        for a, b, code in segs:
            lo, hi = max(st, a), min(en, b)
            if hi <= lo:
                continue
            dur = hi - lo
            code = str(code).zfill(4)
            if len(code) != 4 or not code.isdigit():
                continue
            away_g, away_sk, home_sk, home_g = (int(c) for c in code)
            own_sk = home_sk if is_home else away_sk
            opp_sk = away_sk if is_home else home_sk
            if own_sk > opp_sk:
                agg[key]["pp"] += dur
            elif own_sk < opp_sk:
                agg[key]["sh"] += dur
            else:
                agg[key]["ev"] += dur
    toi_rows = []
    for (pid, team_id, team_abbrev, pname), v in agg.items():
        total = v["ev"] + v["pp"] + v["sh"]
        if total <= 0:
            continue
        toi_rows.append({
            "game_id": gid, "player_id": pid, "player_name": pname,
            "team_id": team_id, "team_abbrev": team_abbrev,
            "ev_toi_sec": round(v["ev"], 1), "pp_toi_sec": round(v["pp"], 1),
            "sh_toi_sec": round(v["sh"], 1), "total_toi_sec": round(total, 1),
            "shifts": int(v["shifts"]),
        })
    return toi_rows, empty_rows


def fetch_nhl_pbp(pbp_dir: Path, start_date: str, days: int, cutoff: str) -> tuple[dict, list[dict], list[str]]:
    warnings: list[str] = []
    start = date.fromisoformat(start_date)
    end = min(start + timedelta(days=max(1, days) - 1), date.fromisoformat(cutoff))
    games_list = []
    cursor = start
    seen_gids = set()
    while cursor <= end:
        try:
            sched = _get_json(NHL_SCHEDULE.format(date=cursor.isoformat()), timeout=25)
        except Exception as exc:
            warnings.append(f"nhl schedule {cursor}: {exc!r}")
            cursor += timedelta(days=7)
            continue
        for gw in sched.get("gameWeek", []) or []:
            gd = gw.get("date")
            if not gd or gd < start.isoformat() or gd > end.isoformat():
                continue
            for g in gw.get("games", []) or []:
                gid = g.get("id")
                if gid is None or gid in seen_gids:
                    continue
                if g.get("gameState") not in ("OFF", "FINAL", "FINAL_OT", "FINAL_SO"):
                    continue
                st = g.get("startTimeUTC")
                g_et = utc_to_et_date(st)
                if not g_et or g_et > cutoff:
                    continue
                seen_gids.add(gid)
                games_list.append(g)
        cursor += timedelta(days=7)
    game_rows, play_rows, shift_rows, toi_rows, opp_rows, goalie_rows, empty_rows = [], [], [], [], [], [], []
    nhl_opp_rows: list[dict] = []
    for g in games_list:
        gid = g.get("id")
        home = g.get("homeTeam") or {}
        away = g.get("awayTeam") or {}
        home_id, home_ab = home.get("id"), home.get("abbrev")
        away_id, away_ab = away.get("id"), away.get("abbrev")
        start_utc = g.get("startTimeUTC")
        slate = utc_to_et_date(start_utc)
        if not slate or slate > cutoff:
            continue
        try:
            pbp = _get_json(NHL_PBP.format(gid=gid), timeout=30)
        except Exception as exc:
            warnings.append(f"nhl pbp {gid}: {exc!r}")
            continue
        try:
            shift_json = _get_json(NHL_SHIFTS.format(gid=gid), timeout=30)
            shift_data = shift_json.get("data") or []
        except Exception as exc:
            shift_data = []
            warnings.append(f"nhl shifts {gid}: {exc!r}")
        # roster map for names / teams
        roster = {}
        for rs in pbp.get("rosterSpots") or []:
            pid = rs.get("playerId")
            if pid is None:
                continue
            fn = (rs.get("firstName") or {}).get("default") or ""
            ln = (rs.get("lastName") or {}).get("default") or ""
            roster[pid] = {"team_id": rs.get("teamId"), "name": (fn + " " + ln).strip(), "pos": rs.get("positionCode")}
        game_rows.append({
            "game_id": gid, "slate_date_et": slate, "game_date": pbp.get("gameDate"),
            "start_time_utc": pbp.get("startTimeUTC") or start_utc,
            "home_team_id": home_id, "home_abbrev": home_ab, "away_team_id": away_id,
            "away_abbrev": away_ab, "home_score": _safe_int(home.get("score")),
            "away_score": _safe_int(away.get("score")),
            "shifts_available": bool(shift_data),
        })
        plays_game = []
        for pl in pbp.get("plays") or []:
            pdsc = pl.get("periodDescriptor") or {}
            per = _safe_int(pdsc.get("number"))
            if per is None:
                continue
            ptype = pdsc.get("periodType")
            tin = pl.get("timeInPeriod")
            elapsed_in = _mmss_to_sec(tin)
            offset = (per - 1) * 1200.0 if per <= 3 else 3600.0 + (per - 4) * 300.0
            det = pl.get("details") or {}
            row = {
                "game_id": gid, "slate_date_et": slate, "event_id": pl.get("eventId"),
                "period": per, "period_type": ptype, "time_in_period": tin,
                "elapsed_in_period_sec": elapsed_in,
                "elapsed_game_sec": None if elapsed_in is None else round(offset + elapsed_in, 1),
                "time_remaining": pl.get("timeRemaining"),
                "situation_code": pl.get("situationCode"),
                "type_desc_key": pl.get("typeDescKey"), "sort_order": pl.get("sortOrder"),
                "team_id": det.get("eventOwnerTeamId"),
                "x_coord": det.get("xCoord"), "y_coord": det.get("yCoord"), "zone_code": det.get("zoneCode"),
                "shot_type": det.get("shotType"), "scoring_player_id": det.get("scoringPlayerId"),
                "assist1_player_id": det.get("assist1PlayerId"), "assist2_player_id": det.get("assist2PlayerId"),
                "shooting_player_id": det.get("shootingPlayerId"),
                "goalie_in_net_id": det.get("goalieInNetId"),
                "hitting_player_id": det.get("hittingPlayerId"), "hittee_player_id": det.get("hitteePlayerId"),
                "blocking_player_id": det.get("blockingPlayerId"),
                "winning_player_id": det.get("winningPlayerId"), "losing_player_id": det.get("losingPlayerId"),
                "player_id": det.get("playerId"), "away_sog": det.get("awaySOG"), "home_sog": det.get("homeSOG"),
                "reason": det.get("reason"), "desc_key": det.get("descKey"),
                "penalty_duration_sec": det.get("duration"),
            }
            plays_game.append(row)
            play_rows.append(row)
        # shifts + TOI
        if shift_data:
            for s in shift_data:
                per = _safe_int(s.get("period"))
                st = _mmss_to_sec(s.get("startTime"))
                en = _mmss_to_sec(s.get("endTime"))
                if per is None or st is None or en is None or en <= st:
                    continue
                pname = " ".join(x for x in (s.get("firstName"), s.get("lastName")) if x).strip()
                shift_rows.append({
                    "game_id": gid, "slate_date_et": slate, "period": per,
                    "start_sec": round(st, 2), "end_sec": round(en, 2),
                    "duration_sec": round(en - st, 2), "player_id": s.get("playerId"),
                    "player_name": pname, "team_id": s.get("teamId"),
                    "team_abbrev": s.get("teamAbbrev"), "shift_number": s.get("shiftNumber"),
                    "detail_code": s.get("detailCode"), "type_code": s.get("typeCode"),
                })
            tr, er = _nhl_shift_hours(gid, shift_data, plays_game, home_id, home_ab)
            for row in tr:
                row["slate_date_et"] = slate
                row["game_date"] = slate
                if roster.get(row.get("player_id"), {}).get("pos") == "G":
                    row["is_goalie"] = True
                    row["ev_toi_sec"] = None
                    row["pp_toi_sec"] = None
                    row["sh_toi_sec"] = None
                else:
                    row["is_goalie"] = False
            for row in er:
                row["slate_date_et"] = slate
            toi_rows.extend(tr)
            empty_rows.extend(er)
        # player opportunity + goalie saves
        p_opp = defaultdict(lambda: {"shot_attempts": 0, "sog": 0, "goals": 0, "assists": 0,
                                     "blocks": 0, "hits": 0, "faceoff_wins": 0, "faceoff_losses": 0,
                                     "giveaways": 0, "takeaways": 0, "penalties": 0, "pim_sec": 0.0})
        g_saves = defaultdict(lambda: {"shots_faced": 0, "saves": 0, "goals_allowed": 0})

        def add_p(pid, key, val=1):
            if pid is None:
                return
            p_opp[pid][key] += val

        for r in plays_game:
            t = r.get("type_desc_key")
            if t in ("goal", "shot-on-goal", "missed-shot", "blocked-shot"):
                pid = r.get("scoring_player_id") if t == "goal" else r.get("shooting_player_id")
                add_p(pid, "shot_attempts")
                if t in ("goal", "shot-on-goal"):
                    add_p(pid, "sog")
                if t == "goal":
                    add_p(pid, "goals")
                    add_p(r.get("assist1_player_id"), "assists")
                    add_p(r.get("assist2_player_id"), "assists")
                if t == "blocked-shot":
                    add_p(r.get("blocking_player_id"), "blocks")
            elif t == "hit":
                add_p(r.get("hitting_player_id"), "hits")
            elif t == "faceoff":
                add_p(r.get("winning_player_id"), "faceoff_wins")
                add_p(r.get("losing_player_id"), "faceoff_losses")
            elif t == "giveaway":
                add_p(r.get("player_id"), "giveaways")
            elif t == "takeaway":
                add_p(r.get("player_id"), "takeaways")
            elif t == "penalty":
                add_p(r.get("player_id"), "penalties")
                add_p(r.get("player_id"), "pim_sec", float(r.get("penalty_duration_sec") or 0))
            if t in ("shot-on-goal", "goal") and r.get("goalie_in_net_id") is not None:
                gidn = r.get("goalie_in_net_id")
                g_saves[gidn]["shots_faced"] += 1
                if t == "goal":
                    g_saves[gidn]["goals_allowed"] += 1
                else:
                    g_saves[gidn]["saves"] += 1
        for pid, v in g_saves.items():
            info = roster.get(pid, {})
            goalie_rows.append({
                "game_id": gid, "slate_date_et": slate, "player_id": pid,
                "player_name": info.get("name") or str(pid), "team_id": info.get("team_id"),
                "shots_faced": v["shots_faced"], "saves": v["saves"],
                "goals_allowed": v["goals_allowed"],
                "save_pct": round(v["saves"] / v["shots_faced"], 4) if v["shots_faced"] else None,
            })
        for pid, v in p_opp.items():
            info = roster.get(pid, {})
            team_id = info.get("team_id")
            team_ab = home_ab if str(team_id) == str(home_id) else (away_ab if str(team_id) == str(away_id) else None)
            toi_match = next((x for x in toi_rows if x["game_id"] == gid and x["player_id"] == pid), None)
            toi_total = toi_match["total_toi_sec"] if toi_match else None
            row = {
                "game_id": gid, "slate_date_et": slate, "player_id": pid,
                "player_name": info.get("name") or str(pid), "position": info.get("pos"),
                "team_id": team_id, "team_abbrev": team_ab,
                **v,
                "total_toi_sec": toi_total,
                "ev_toi_sec": toi_match["ev_toi_sec"] if toi_match else None,
                "pp_toi_sec": toi_match["pp_toi_sec"] if toi_match else None,
                "sh_toi_sec": toi_match["sh_toi_sec"] if toi_match else None,
            }
            if toi_total:
                row["toi_min"] = round(toi_total / 60.0, 3)
                row["shot_attempts_per60"] = round(v["shot_attempts"] / toi_total * 3600.0, 2)
                row["sog_per60"] = round(v["sog"] / toi_total * 3600.0, 2)
            nhl_opp_rows.append(row)
            opp_rows.append({
                "sport": "NHL", "game_id": str(gid), "slate_date_et": slate,
                "player_id": str(pid), "player_name": row["player_name"], "team": team_ab,
                "role": row.get("position") or "skater", "opp_type": "toi_min",
                "opp_value": round(toi_total / 60.0, 3) if toi_total else float(v["shot_attempts"]),
                "source": "nhl_api_shiftchart" if toi_total else "nhl_api_pbp",
            })
            opp_rows.append({
                "sport": "NHL", "game_id": str(gid), "slate_date_et": slate,
                "player_id": str(pid), "player_name": row["player_name"], "team": team_ab,
                "role": row.get("position") or "skater", "opp_type": "shot_attempts",
                "opp_value": float(v["shot_attempts"]), "source": "nhl_api_pbp",
            })

    write_rows_parquet(pbp_dir / "nhl_games.parquet", game_rows)
    write_rows_parquet(pbp_dir / "nhl_plays.parquet", play_rows)
    write_rows_parquet(pbp_dir / "nhl_shifts.parquet", shift_rows)
    write_rows_parquet(pbp_dir / "nhl_player_toi.parquet", toi_rows)
    write_rows_parquet(pbp_dir / "nhl_goalie_saves.parquet", goalie_rows)
    write_rows_parquet(pbp_dir / "nhl_empty_net.parquet", empty_rows)
    write_rows_parquet(pbp_dir / "nhl_player_opportunity.parquet", nhl_opp_rows)
    meta = {"sport": "NHL", "source": "official NHL api-web.nhle.com play-by-play + api.nhle.com shift charts",
            "window": f"{start.isoformat()}..{end.isoformat()}", "games": len(game_rows),
            "games_with_shifts": sum(1 for g in game_rows if g.get("shifts_available")),
            "plays": len(play_rows), "shifts": len(shift_rows), "toi_rows": len(toi_rows),
            "goalie_rows": len(goalie_rows), "empty_net_intervals": len(empty_rows),
            "warnings": warnings[:20], "warning_count": len(warnings),
            "notes": "EV/PP/SH derived from shift overlap with situationCode; empty-net from goalie digit 0."}
    return meta, opp_rows, warnings


# ---------------------------------------------------------------------------
# MLB pitch-by-pitch / opportunity (MLB StatsAPI live feed)
# ---------------------------------------------------------------------------
def fetch_mlb_pbp(pbp_dir: Path, start_date: str, days: int, cutoff: str) -> tuple[dict, list[dict], list[str]]:
    warnings: list[str] = []
    start = date.fromisoformat(start_date)
    end = min(start + timedelta(days=max(1, days) - 1), date.fromisoformat(cutoff))
    game_rows, pitch_rows, pa_rows, pitcher_rows, batter_rows, opp_rows = [], [], [], [], [], []
    try:
        sched = _get_json(f"{MLB_SCHEDULE}?sportId=1&startDate={start.isoformat()}&endDate={end.isoformat()}", timeout=30)
    except Exception as exc:
        warnings.append(f"mlb schedule: {exc!r}")
        sched = {}
    game_pks = []
    for d in sched.get("dates", []) or []:
        for g in d.get("games", []) or []:
            st = g.get("status") or {}
            if st.get("abstractGameState") != "Final":
                continue
            gd = g.get("gameDate")
            slate = utc_to_et_date(gd)
            if not slate or slate > cutoff:
                continue
            pk = g.get("gamePk")
            if pk is not None and pk not in [x[0] for x in game_pks]:
                game_pks.append((pk, slate, gd))
    for pk, slate, gd in game_pks:
        try:
            live = _get_json(MLB_LIVE.format(pk=pk), timeout=35)
        except Exception as exc:
            warnings.append(f"mlb live {pk}: {exc!r}")
            continue
        gdta = live.get("gameData") or {}
        dt = (gdta.get("datetime") or {}).get("dateTime") or gd
        slate = utc_to_et_date(dt) or slate
        if slate > cutoff:
            continue
        teams = gdta.get("teams") or {}
        home_id = (teams.get("home") or {}).get("id")
        away_id = (teams.get("away") or {}).get("id")
        home_name = (teams.get("home") or {}).get("name")
        away_name = (teams.get("away") or {}).get("name")
        game_rows.append({"game_pk": pk, "slate_date_et": slate, "game_datetime_utc": dt,
                          "home_team_id": home_id, "home_team": home_name,
                          "away_team_id": away_id, "away_team": away_name})
        box = (live.get("liveData") or {}).get("boxscore") or {}
        order_map = {}
        for side in ("home", "away"):
            tb = (box.get("teams") or {}).get(side) or {}
            tid = (tb.get("team") or {}).get("id")
            for _key, rec in (tb.get("players") or {}).items():
                person = rec.get("person") or {}
                pid = person.get("id")
                bo = str(rec.get("battingOrder") or "")
                if pid is not None and bo.isdigit() and len(bo) >= 3:
                    slot = int(bo) // 100
                    if 1 <= slot <= 9:
                        order_map[(tid, pid)] = slot
        all_plays = ((live.get("liveData") or {}).get("plays") or {}).get("allPlays") or []
        seen_pitchers = {}
        pitcher_bf = defaultdict(int)
        seen_slots = defaultdict(int)
        game_pa = []
        game_pitches = []
        for ab in all_plays:
            about = ab.get("about") or {}
            matchup = ab.get("matchup") or {}
            res = ab.get("result") or {}
            batter = matchup.get("batter") or {}
            pitcher = matchup.get("pitcher") or {}
            bid, pid = batter.get("id"), pitcher.get("id")
            if bid is None or pid is None:
                continue
            inning = about.get("inning")
            top = bool(about.get("isTopInning"))
            half = about.get("halfInning") or ("top" if top else "bot")
            bat_team_id = away_id if top else home_id
            pitch_team_id = home_id if top else away_id
            if pitch_team_id not in seen_pitchers:
                seen_pitchers[pitch_team_id] = pid
            is_starter = str(seen_pitchers.get(pitch_team_id)) == str(pid)
            slot = order_map.get((bat_team_id, bid))
            pitcher_bf[pid] += 1
            if slot:
                seen_slots[(pid, slot)] += 1
                tto = seen_slots[(pid, slot)]
            else:
                tto = 1 + (pitcher_bf[pid] - 1) // 9
            ev = res.get("eventType") or ""
            desc = res.get("description") or ""
            ev_text = res.get("event") or ""
            play_events = ab.get("playEvents") or []
            pitches = [e for e in play_events if e.get("isPitch")]
            last_hit = None
            for e in play_events:
                if e.get("hitData"):
                    last_hit = e["hitData"]
            num_pitches = len(pitches)
            pa_hit_ls = _safe_float((last_hit or {}).get("launchSpeed"))
            pa_record = {
                "game_pk": pk, "slate_date_et": slate, "inning": inning, "half": half,
                "batter_id": bid, "batter_name": batter.get("fullName"),
                "batting_team_id": bat_team_id, "pitcher_id": pid,
                "pitcher_name": pitcher.get("fullName"), "pitching_team_id": pitch_team_id,
                "is_starter_pitcher": is_starter, "times_through_order": int(tto),
                "batting_order_slot": slot, "event_type": ev, "event": ev_text,
                "description": desc, "rbi": _safe_int(res.get("rbi")),
                "num_pitches": num_pitches, "launch_speed": pa_hit_ls,
                "hard_hit": bool(pa_hit_ls is not None and pa_hit_ls >= 95.0),
            }
            pa_rows.append(pa_record)
            game_pa.append(pa_record)
            for j, e in enumerate(pitches):
                det = e.get("details") or {}
                pdta = e.get("pitchData") or {}
                cnt = e.get("count") or ab.get("count") or {}
                hit = e.get("hitData")
                is_last = (j == len(pitches) - 1)
                if hit is None and is_last:
                    hit = last_hit
                ls = _safe_float((hit or {}).get("launchSpeed"))
                la = _safe_float((hit or {}).get("launchAngle"))
                call = (det.get("call") or {}).get("code") or det.get("code")
                ptype = (det.get("type") or {}).get("code")
                row = {
                    "game_pk": pk, "slate_date_et": slate, "inning": inning, "half": half,
                    "batter_id": bid, "batter_name": batter.get("fullName"),
                    "batting_team_id": bat_team_id, "pitcher_id": pid,
                    "pitcher_name": pitcher.get("fullName"), "pitching_team_id": pitch_team_id,
                    "is_starter_pitcher": is_starter, "times_through_order": int(tto),
                    "batting_order_slot": slot, "pitch_number": e.get("pitchNumber") or (j + 1),
                    "pitch_type": ptype, "pitch_description": (det.get("type") or {}).get("description"),
                    "call": call, "call_description": (det.get("call") or {}).get("description"),
                    "is_in_play": bool(det.get("isInPlay")), "is_strike": bool(det.get("isStrike")),
                    "is_ball": bool(det.get("isBall")), "balls": _safe_int(cnt.get("balls")),
                    "strikes": _safe_int(cnt.get("strikes")), "outs": _safe_int(cnt.get("outs")),
                    "start_speed": _safe_float(pdta.get("startSpeed")),
                    "launch_speed": ls, "launch_angle": la,
                    "hard_hit": bool(ls is not None and ls >= 95.0),
                    "trajectory": (hit or {}).get("trajectory"),
                    "hardness": (hit or {}).get("hardness"),
                    "total_distance": _safe_float((hit or {}).get("totalDistance")),
                    "ab_event": ev, "is_last_pitch": is_last,
                }
                pitch_rows.append(row)
                game_pitches.append(row)

        # aggregate pitcher-game
        df_p = pd.DataFrame(game_pitches)
        df_a = pd.DataFrame(game_pa)
        if not df_a.empty:
            grp = df_a.groupby(["game_pk", "pitcher_id"], dropna=False)
            agg = grp.agg(
                batters_faced=("event_type", "size"),
                strikeouts=("event_type", lambda s: int((s == "strikeout").sum())),
                walks=("event_type", lambda s: int((s == "walk").sum())),
                hits_allowed=("event_type", lambda s: int(s.isin(["single", "double", "triple", "home_run"]).sum())),
                home_runs_allowed=("event_type", lambda s: int((s == "home_run").sum())),
                hard_hits=("hard_hit", "sum"),
                batted_balls=("launch_speed", lambda s: int(s.notna().sum())),
                times_through_order_max=("times_through_order", "max"),
                tto3_bf=("times_through_order", lambda s: int((s >= 3).sum())),
                is_starter=("is_starter_pitcher", "max"),
            ).reset_index()
            if not df_p.empty:
                pc = df_p.groupby(["game_pk", "pitcher_id"], dropna=False).size().reset_index(name="pitches")
                agg = agg.merge(pc, on=["game_pk", "pitcher_id"], how="left")
            else:
                agg["pitches"] = agg["batters_faced"]
            names = df_a.groupby(["game_pk", "pitcher_id"]).agg(
                pitcher_name=("pitcher_name", "first"), team_id=("pitching_team_id", "first")).reset_index()
            agg = agg.merge(names, on=["game_pk", "pitcher_id"], how="left")
            agg["pitches"] = agg["pitches"].fillna(0).astype(int)
            agg["k_pct"] = (agg["strikeouts"] / agg["batters_faced"].replace(0, np.nan)).round(4)
            agg["bb_pct"] = (agg["walks"] / agg["batters_faced"].replace(0, np.nan)).round(4)
            agg["hard_hit_pct"] = (agg["hard_hits"] / agg["batted_balls"].replace(0, np.nan)).round(4)
            agg["role"] = np.where(agg["is_starter"].astype(bool), "starter", "bullpen")
            agg["slate_date_et"] = agg["game_pk"].map(dict((p, s) for p, s, _ in game_pks))
            agg["game_pk"] = agg["game_pk"].astype(str)
            pitcher_rows.extend(agg.to_dict("records"))
            for r in agg.to_dict("records"):
                opp_rows.append({"sport": "MLB", "game_id": str(r["game_pk"]),
                                 "slate_date_et": r.get("slate_date_et"), "player_id": str(r["pitcher_id"]),
                                 "player_name": r.get("pitcher_name"), "team": r.get("team_id"),
                                 "role": r.get("role"), "opp_type": "pitches",
                                 "opp_value": float(r.get("pitches") or 0), "source": "mlb_statsapi_live"})
                opp_rows.append({"sport": "MLB", "game_id": str(r["game_pk"]),
                                 "slate_date_et": r.get("slate_date_et"), "player_id": str(r["pitcher_id"]),
                                 "player_name": r.get("pitcher_name"), "team": r.get("team_id"),
                                 "role": r.get("role"), "opp_type": "batters_faced",
                                 "opp_value": float(r.get("batters_faced") or 0), "source": "mlb_statsapi_live"})
        # aggregate batter-game
        if not df_a.empty:
            bgrp = df_a.groupby(["game_pk", "batter_id"], dropna=False)
            bagg = bgrp.agg(
                plate_appearances=("event_type", "size"),
                hits=("event_type", lambda s: int(s.isin(["single", "double", "triple", "home_run"]).sum())),
                home_runs=("event_type", lambda s: int((s == "home_run").sum())),
                strikeouts=("event_type", lambda s: int((s == "strikeout").sum())),
                walks=("event_type", lambda s: int((s == "walk").sum())),
                hard_hits=("hard_hit", "sum"),
                batted_balls=("launch_speed", lambda s: int(s.notna().sum())),
                pitches_seen=("num_pitches", "sum"),
                avg_times_through_order=("times_through_order", "mean"),
                batting_team_id=("batting_team_id", "first"),
            ).reset_index()
            bnames = df_a.groupby(["game_pk", "batter_id"]).agg(
                batter_name=("batter_name", "first")).reset_index()
            bagg = bagg.merge(bnames, on=["game_pk", "batter_id"], how="left")
            bagg["hard_hit_pct"] = (bagg["hard_hits"] / bagg["batted_balls"].replace(0, np.nan)).round(4)
            bagg["slate_date_et"] = bagg["game_pk"].map(dict((p, s) for p, s, _ in game_pks))
            bagg["game_pk"] = bagg["game_pk"].astype(str)
            batter_rows.extend(bagg.to_dict("records"))
            for r in bagg.to_dict("records"):
                opp_rows.append({"sport": "MLB", "game_id": str(r["game_pk"]),
                                 "slate_date_et": r.get("slate_date_et"), "player_id": str(r["batter_id"]),
                                 "player_name": r.get("batter_name"), "team": r.get("batting_team_id"),
                                 "role": "batter", "opp_type": "plate_appearances",
                                 "opp_value": float(r.get("plate_appearances") or 0), "source": "mlb_statsapi_live"})
                opp_rows.append({"sport": "MLB", "game_id": str(r["game_pk"]),
                                 "slate_date_et": r.get("slate_date_et"), "player_id": str(r["batter_id"]),
                                 "player_name": r.get("batter_name"), "team": r.get("batting_team_id"),
                                 "role": "batter", "opp_type": "pitches_seen",
                                 "opp_value": float(r.get("pitches_seen") or 0), "source": "mlb_statsapi_live"})

    write_rows_parquet(pbp_dir / "mlb_games.parquet", game_rows)
    write_rows_parquet(pbp_dir / "mlb_pitches.parquet", pitch_rows)
    write_rows_parquet(pbp_dir / "mlb_plate_appearances.parquet", pa_rows)
    write_rows_parquet(pbp_dir / "mlb_pitcher_game.parquet", pitcher_rows)
    write_rows_parquet(pbp_dir / "mlb_batter_game.parquet", batter_rows)
    meta = {"sport": "MLB", "source": "MLB StatsAPI live feed (pitch-by-pitch, hitData)",
            "window": f"{start.isoformat()}..{end.isoformat()}", "games": len(game_rows),
            "pitches": len(pitch_rows), "plate_appearances": len(pa_rows),
            "pitcher_rows": len(pitcher_rows), "batter_rows": len(batter_rows),
            "warnings": warnings[:20], "warning_count": len(warnings),
            "notes": "hard_hit = launchSpeed >= 95 mph; TTO from repeated lineup-slot appearances per pitcher."}
    return meta, opp_rows, warnings


# ---------------------------------------------------------------------------
# Orchestration for PBP cache + North-Star opportunity baseline
# ---------------------------------------------------------------------------
def _normalize_opp_rows(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        out.append({
            "sport": str(r.get("sport") or ""),
            "game_id": str(r.get("game_id")) if r.get("game_id") is not None else "",
            "slate_date_et": str(r.get("slate_date_et")) if r.get("slate_date_et") is not None else None,
            "player_id": str(r.get("player_id")) if r.get("player_id") is not None else "",
            "player_name": str(r.get("player_name")) if r.get("player_name") is not None else "",
            "team": str(r.get("team")) if r.get("team") is not None else "",
            "role": str(r.get("role")) if r.get("role") is not None else "",
            "opp_type": str(r.get("opp_type") or ""),
            "opp_value": float(r.get("opp_value") or 0.0),
            "source": str(r.get("source") or ""),
        })
    return out


def _opportunity_stats(opp_rows: list[dict]) -> dict:
    if not opp_rows:
        return {"generated_at_utc": now_utc_iso(), "rows": 0, "groups": {}}
    df = pd.DataFrame(opp_rows)
    df["opp_value"] = pd.to_numeric(df["opp_value"], errors="coerce")
    groups = {}
    for (sport, opp_type), sub in df.groupby(["sport", "opp_type"]):
        vals = pd.to_numeric(sub["opp_value"], errors="coerce").dropna().to_numpy(dtype=float)
        if len(vals) == 0:
            continue
        groups.setdefault(sport, {})[opp_type] = {
            "n": int(len(vals)),
            "mean": round(float(vals.mean()), 4),
            "std": round(float(vals.std(ddof=1)) if len(vals) > 1 else 0.0, 4),
            "p10": round(float(np.percentile(vals, 10)), 4),
            "p50": round(float(np.percentile(vals, 50)), 4),
            "p90": round(float(np.percentile(vals, 90)), 4),
            "p95": round(float(np.percentile(vals, 95)), 4),
            "p99": round(float(np.percentile(vals, 99)), 4),
            "max": round(float(vals.max()), 4),
        }
    return {"generated_at_utc": now_utc_iso(), "rows": int(len(df)),
            "cutoff_slate_date_et": CUTOFF_MAX, "groups": groups,
            "kpi_note": "Baseline for opportunity-volume MAE and 85-95%+ tail calibration error (lower is better)."}


def build_pbp(pbp_dir: Path = PBP_DIR, cutoff: str = CUTOFF_MAX, sports=("nba", "nfl", "nhl", "mlb"),
              nba_end: str | None = None, nba_days: int = 7, nfl_seasons=(2026,),
              nhl_start: str = "2026-03-28", nhl_days: int = 2,
              mlb_start: str = "2026-06-01", mlb_days: int = 2) -> dict:
    if cutoff > CUTOFF_MAX:
        raise RuntimeError(f"cutoff {cutoff} exceeds hard holdout max {CUTOFF_MAX}")
    pbp_dir.mkdir(parents=True, exist_ok=True)
    sports = tuple(s.lower() for s in sports)
    manifest_path = pbp_dir / "manifest.json"
    manifest = {}
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            manifest = {}
    sports_meta = dict(manifest.get("sports", {}))
    all_opp: list[dict] = []
    # preserve existing opportunity rows if rebuilding only a subset of sports
    old_files = manifest.get("files", {})
    meta_by_sport = {}
    for sport in sports:
        t0 = time.perf_counter()
        try:
            if sport == "nba":
                meta, opp, _ = fetch_nba_pbp(pbp_dir, nba_end or cutoff, nba_days, cutoff)
            elif sport == "nfl":
                meta, opp, _ = fetch_nfl_pbp(pbp_dir, tuple(nfl_seasons), cutoff)
            elif sport == "nhl":
                meta, opp, _ = fetch_nhl_pbp(pbp_dir, nhl_start, nhl_days, cutoff)
            elif sport == "mlb":
                meta, opp, _ = fetch_mlb_pbp(pbp_dir, mlb_start, mlb_days, cutoff)
            else:
                continue
            meta["fetch_seconds"] = round(time.perf_counter() - t0, 2)
            sports_meta[sport.upper()] = meta
            all_opp.extend(opp)
        except Exception as exc:  # noqa: BLE001
            sports_meta[sport.upper()] = {"sport": sport.upper(), "error": repr(exc),
                                          "fetch_seconds": round(time.perf_counter() - t0, 2)}
    # opportunity volume table: rebuild from stored parquet for sports not fetched this run too
    opp_path = pbp_dir / "opportunity_volume.parquet"
    if sports != ("nba", "nfl", "nhl", "mlb"):
        # keep rows from previous other-sport file if it exists
        if opp_path.exists():
            try:
                prev = pq.read_table(opp_path).to_pandas()
                prev = prev[~prev["sport"].str.upper().isin([s.upper() for s in sports])]
                all_opp = prev.to_dict("records") + all_opp
            except Exception:
                pass
    all_opp = _normalize_opp_rows(all_opp)
    if all_opp:
        write_rows_parquet(opp_path, all_opp)
    stats = _opportunity_stats(all_opp)
    stats_path = write_json_guard(pbp_dir / "opportunity_volume_stats.json", stats)
    # manifest files metadata
    files = {}
    for p in sorted(pbp_dir.glob("*.parquet")):
        m = _file_meta(p)
        try:
            tbl = pq.read_table(p, columns=[c for c in ("slate_date_et", "game_date") if c in pq.read_schema(p).names])
            if tbl.num_rows and tbl.num_columns:
                col = tbl.column_names[0]
                vals = [str(x) for x in tbl[col].to_pylist() if x is not None]
                if vals:
                    m["min_slate_date_et"] = min(vals)
                    m["max_slate_date_et"] = max(vals)
                    if max(vals) > cutoff:
                        raise RuntimeError(f"PBP file {p.name} has date {max(vals)} > cutoff {cutoff}")
        except RuntimeError:
            raise
        except Exception:
            pass
        files[p.name] = m
    manifest = {
        "built_at_utc": now_utc_iso(),
        "cutoff_slate_date_et": cutoff,
        "sports": sports_meta,
        "files": files,
        "opportunity_stats": str(stats_path.relative_to(ROOT)),
        "sources": {
            "NBA": "ESPN public scoreboard/summary API",
            "NFL": "nflverse GitHub Parquet releases (pbp, snap_counts)",
            "NHL": "api-web.nhle.com play-by-play + api.nhle.com shift charts",
            "MLB": "statsapi.mlb.com live feed",
        },
        "free_only": True,
        "max_date_guard": "Every PBP table is filtered to ET slate date <= cutoff.",
    }
    out_manifest = write_json_guard(manifest_path, manifest)
    return {"manifest": str(out_manifest), "sports": sports_meta, "files": files,
            "opportunity_rows": len(all_opp)}


# ---------------------------------------------------------------------------
# README writer + load benchmark
# ---------------------------------------------------------------------------
README_TEXT = """# Shared Feature Mart

Pre-computed, read-only research inputs for fast Agent37/local loads.
All dates are ET slate dates `<= 2026-12-26` (Dec 27+ holdout is never read).

## Core odds tables (`research/feature_mart/`)

| File | Rows source | Notes |
|---|---:|---|
| `events.parquet` | `odds_hist.db:events` | UTC commence time + `slate_date_et` |
| `prop_lines/sport=<sport>/part-0.parquet` | `odds_hist.db:prop_lines` | real book quotes; implied + no-vig fair probs + vig |
| `odds_event_summary.parquet` | aggregate per event | counts of quotes/books/markets/players |
| `runs.parquet`, `ledger.parquet` | `odds_hist.db` | audit metadata |
| `manifest.json` | build metadata | row counts, SHA-256, load timings |

`data/odds_hist.db` is opened only with `uri=True` and `?mode=ro` + `PRAGMA query_only=ON`.
`master.db`, `pm.db`, `snapshots.db` are never opened.

Load example (one sport partition, typically < 1 s):
```python
import pyarrow.parquet as pq
tbl = pq.read_table("research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet")
```

## Free PBP / stint / lineup cache (`research/feature_mart/pbp/`)

| Sport | Files | Key fields |
|---|---|---|
| NBA | `nba_plays.parquet`, `nba_stints.parquet`, `nba_player_box.parquet`, `nba_games.parquet` | quarter rotation stints, Q1/Q4 minutes, usage/FGA/REB/AST per minute |
| NFL | `nfl_plays.parquet`, `nfl_snaps.parquet`, `nfl_opportunity.parquet`, `nfl_team_opportunity.parquet` | snaps, targets, carries, air yards, `pass_oe` (PROE), red-zone/target shares, route proxy |
| NHL | `nhl_plays.parquet`, `nhl_shifts.parquet`, `nhl_player_toi.parquet`, `nhl_player_opportunity.parquet`, `nhl_goalie_saves.parquet`, `nhl_empty_net.parquet` | EV/PP/SH TOI, shot attempts/SOG, saves, empty-net intervals |
| MLB | `mlb_pitches.parquet`, `mlb_plate_appearances.parquet`, `mlb_pitcher_game.parquet`, `mlb_batter_game.parquet`, `mlb_games.parquet` | pitch counts, times through order, K%/BB%/hard-hit%, bullpen usage |
| All | `opportunity_volume.parquet`, `opportunity_volume_stats.json` | North-Star opportunity-volume baseline (MAE / tail calibration) |

Sources are 100% free public endpoints (ESPN public API, nflverse GitHub releases,
official NHL API, MLB StatsAPI). No credentials or paid feeds are used.
`pbp/manifest.json` records exact windows, row counts, SHA-256 and warnings.
"""


def write_readme(out_dir: Path = OUT_DIR) -> Path:
    path = safe_report_path(out_dir / "README.md")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(README_TEXT, encoding="utf-8")
    return path


def load_bench() -> dict:
    out = {"generated_at_utc": now_utc_iso(), "tables": {}}
    for p in sorted(OUT_DIR.rglob("*.parquet")):
        try:
            out["tables"][str(p.relative_to(OUT_DIR))] = _timed_read(p)
        except Exception as exc:  # noqa: BLE001
            out["tables"][str(p.relative_to(OUT_DIR))] = {"error": repr(exc)}
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--core", action="store_true", help="build core odds_hist feature mart")
    ap.add_argument("--pbp", action="store_true", help="build free PBP/stint cache")
    ap.add_argument("--all", action="store_true", help="build core + PBP")
    ap.add_argument("--cutoff", default=CUTOFF_MAX, help="ET slate-date cutoff (max 2026-12-26)")
    ap.add_argument("--sports", default="nba,nfl,nhl,mlb")
    ap.add_argument("--nba-end", default=None)
    ap.add_argument("--nba-days", type=int, default=7)
    ap.add_argument("--nfl-seasons", default="2026")
    ap.add_argument("--nhl-start", default="2026-03-28")
    ap.add_argument("--nhl-days", type=int, default=2)
    ap.add_argument("--mlb-start", default="2026-06-01")
    ap.add_argument("--mlb-days", type=int, default=2)
    ap.add_argument("--load-bench", action="store_true")
    args = ap.parse_args(argv)
    if args.cutoff > CUTOFF_MAX:
        print(json.dumps({"error": f"cutoff {args.cutoff} exceeds {CUTOFF_MAX}"}), file=sys.stderr)
        return 3
    do_core = args.core or args.all or (not args.pbp and not args.load_bench)
    do_pbp = args.pbp or args.all
    result = {}
    if do_core:
        result["core"] = build_core(OUT_DIR, DB_PATH, args.cutoff)
    if do_pbp:
        sports = tuple(s.strip().lower() for s in args.sports.split(",") if s.strip())
        seasons = tuple(int(x) for x in args.nfl_seasons.split(",") if x.strip())
        result["pbp"] = build_pbp(PBP_DIR, args.cutoff, sports=sports,
                                  nba_end=args.nba_end, nba_days=args.nba_days,
                                  nfl_seasons=seasons, nhl_start=args.nhl_start,
                                  nhl_days=args.nhl_days, mlb_start=args.mlb_start,
                                  mlb_days=args.mlb_days)
    if do_core or do_pbp:
        result["readme"] = str(write_readme(OUT_DIR))
    if args.load_bench or do_core or do_pbp:
        result["load_bench"] = load_bench()
    print(json.dumps(result, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
