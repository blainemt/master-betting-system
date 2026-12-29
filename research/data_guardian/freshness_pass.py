#!/usr/bin/env python3
"""Read-only data freshness auditor for Data Guardian. Never writes live DBs."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
PT = ZoneInfo("America/Los_Angeles")
UTC = timezone.utc
NOW = datetime.now(PT)


def pt_fmt(dt: datetime | None) -> str:
    if dt is None:
        return "n/a"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=PT)
    return dt.astimezone(PT).strftime("%b %-d %-I:%M %p PT").replace(" 0", " ")


def parse_ts(val) -> datetime | None:
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        dt = val
    else:
        s = str(val).strip()
        if not s:
            return None
        # epoch?
        try:
            if s.isdigit() and len(s) >= 10:
                n = int(s)
                if n > 1e12:
                    n /= 1000.0
                return datetime.fromtimestamp(n, tz=UTC).astimezone(PT)
        except Exception:
            pass
        s2 = s.replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(s2)
        except Exception:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                try:
                    dt = datetime.strptime(s[:19], fmt)
                    break
                except Exception:
                    dt = None
            if dt is None:
                return None
    if dt.tzinfo is None:
        # most DB timestamps in this repo are UTC-naive or ISO with offset
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(PT)


def mtime_pt(path: Path) -> datetime | None:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=PT)
    except FileNotFoundError:
        return None


def ro(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    conn.row_factory = sqlite3.Row
    return conn


def sh(cmd: str, timeout: int = 30) -> str:
    try:
        return subprocess.check_output(cmd, shell=True, text=True, timeout=timeout, stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as e:
        return e.output or str(e)
    except Exception as e:
        return f"ERR {e}"


def newest_in_dir(d: Path, pattern: str = "*") -> tuple[datetime | None, int, str | None]:
    if not d.is_dir():
        return None, 0, None
    newest = None
    newest_name = None
    n = 0
    for p in d.iterdir():
        if not p.is_file():
            continue
        if pattern != "*" and not p.match(pattern):
            continue
        n += 1
        mt = datetime.fromtimestamp(p.stat().st_mtime, tz=PT)
        if newest is None or mt > newest:
            newest = mt
            newest_name = p.name
    return newest, n, newest_name


report: dict = {"generated_pt": NOW.isoformat(), "sources": [], "processes": [], "problems": [], "notes": []}


def add_source(**kw):
    report["sources"].append(kw)


def problem(msg: str):
    report["problems"].append(msg)


# ---------- processes ----------
PROC_PATTERNS = [
    ("recorder.run --loop", "python3 -m recorder.run --loop"),
    ("kalshi_refresh_loop.sh", "scripts/kalshi_refresh_loop.sh"),
    ("capture_game_lines.py (main)", "scripts/capture_game_lines.py"),
    ("ncaab capture run_loop", "research/ncaab/capture/run_loop.sh"),
    ("ncaab forecast_loop", "forecast_loop.sh"),
    ("cbb daily_collect_loop", "research/cbb/daily_collect_loop.sh"),
    ("cfb daily_collect_loop", "research/cfb/daily_collect_loop.sh"),
    ("ops/watchdog.py", "research/ops/watchdog.py"),
    ("dabble_1q_capture.py", "scripts/dabble_1q_capture.py"),
    ("edge_watch/run_loop.sh", "edge_watch/run_loop.sh"),
    ("forever2_watchdog.sh", "forever2_watchdog.sh"),
    ("app.py", "app.py"),
    ("stall_watchdog.sh", "stall_watchdog.sh"),
    ("disk_headroom_logger.sh", "disk_headroom_logger.sh"),
    ("nba_injury_scheduler.py", "nba_injury_scheduler.py"),
]

ps = sh("ps -eo pid,etime,lstart,cmd --no-headers")
running = {}
for line in ps.splitlines():
    low = line.lower()
    for key, pat in PROC_PATTERNS:
        if pat.lower() in low:
            running.setdefault(key, []).append(line.strip())

# capture_game_lines may have two processes (main + CBB)
cbb_cap = [l for l in ps.splitlines() if "capture_game_lines" in l and ("cbb" in l.lower() or "ncaab" in l.lower())]
report["processes_raw"] = {k: v for k, v in running.items()}
report["cbb_capture_lines"] = cbb_cap
stopped = [k for k, _ in PROC_PATTERNS if k not in running and k not in ("app.py",)]
# app.py might match many things; check more carefully later
report["stopped_candidates"] = stopped

# ---------- master.db events ----------
master = ROOT / "data/master.db"
conn = ro(master)
# date windows in PT -> UTC for start_utc comparisons
def pt_day_bounds(day: str):
    start = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=PT)
    end = start + timedelta(days=1)
    return start.astimezone(UTC).isoformat(), end.astimezone(UTC).isoformat(), start, end

today = NOW.strftime("%Y-%m-%d")
yesterday = (NOW - timedelta(days=1)).strftime("%Y-%m-%d")
tomorrow = (NOW + timedelta(days=1)).strftime("%Y-%m-%d")

events_summary = {}
for league in ("nba", "nfl", "nhl"):
    for day in (yesterday, today, tomorrow):
        lo, hi, _, _ = pt_day_bounds(day)
        rows = conn.execute(
            """SELECT event_id, start_utc, home, away, home_abbr, away_abbr, status, completed, state,
                      home_score, away_score, updated_at
               FROM events WHERE league=? AND start_utc>=? AND start_utc<?
               ORDER BY start_utc""",
            (league, lo, hi),
        ).fetchall()
        parsed = []
        for r in rows:
            st = parse_ts(r["start_utc"])
            parsed.append({
                "event_id": r["event_id"],
                "start_pt": st.isoformat() if st else None,
                "start_fmt": pt_fmt(st),
                "matchup": f"{r['away_abbr'] or r['away']}@{r['home_abbr'] or r['home']}",
                "away": r["away_abbr"] or r["away"],
                "home": r["home_abbr"] or r["home"],
                "status": r["status"],
                "completed": r["completed"],
                "state": r["state"],
                "score": f"{r['away_score']}-{r['home_score']}" if r["home_score"] is not None else None,
                "updated_at": pt_fmt(parse_ts(r["updated_at"])),
                "updated_raw": r["updated_at"],
            })
        finals = [p for p in parsed if str(p["completed"]) in ("1", "1") or (p["status"] or "").lower().startswith("final") or (p["state"] or "") == "post"]
        # completed may be int 1
        finals = [p for p in parsed if str(p.get("completed")) in ("1",) or (p["status"] or "").lower().startswith("final")]
        events_summary[f"{league}:{day}"] = {
            "n": len(parsed),
            "finals": len(finals),
            "non_final": [p for p in parsed if p not in finals],
            "games": parsed,
        }
    max_upd = conn.execute(
        "SELECT MAX(updated_at) FROM events WHERE league=?", (league,)
    ).fetchone()[0]
    events_summary[f"{league}:max_updated"] = pt_fmt(parse_ts(max_upd))
    events_summary[f"{league}:max_updated_raw"] = max_upd

# unique event ids check (recent window only, not full table if huge)
for league in ("nba", "nfl", "nhl"):
    lo, _, _, _ = pt_day_bounds((NOW - timedelta(days=14)).strftime("%Y-%m-%d"))
    dups = conn.execute(
        """SELECT event_id, COUNT(*) c FROM events
           WHERE league=? AND start_utc>=? GROUP BY 1 HAVING c>1""",
        (league, lo),
    ).fetchall()
    events_summary[f"{league}:dups_14d"] = len(dups)

# direct_feed_state
try:
    feeds = [dict(r) for r in conn.execute("SELECT * FROM direct_feed_state").fetchall()]
except Exception as e:
    feeds = [{"error": str(e)}]
events_summary["feeds"] = []
for f in feeds:
    slim = {}
    for k, v in (f.items() if isinstance(f, dict) else []):
        if any(x in k.lower() for x in ("name", "book", "source", "success", "fail", "error", "update", "time", "status", "feed")):
            slim[k] = v if not isinstance(v, str) or len(v) < 200 else v[:200]
    if not slim:
        slim = {k: (str(v)[:80] if v is not None else None) for k, v in list(f.items())[:12]}
    events_summary["feeds"].append(slim)

# quotes: latest rowid window only
try:
    qcols = [c[1] for c in conn.execute("PRAGMA table_info(quotes)")]
    events_summary["quotes_cols"] = qcols
    last_id = conn.execute("SELECT MAX(rowid) FROM quotes").fetchone()[0]
    window = conn.execute(
        f"SELECT * FROM quotes WHERE rowid>=? ORDER BY rowid DESC LIMIT 40",
        (max(1, (last_id or 1) - 5000),),
    ).fetchall()
    qslim = []
    for r in window[:20]:
        qslim.append({k: r[k] for k in r.keys() if k in ("league", "sport", "book", "source", "fetched_at", "ts", "created_at", "updated_at", "asof", "market") or "time" in k.lower() or "fetch" in k.lower()})
    events_summary["quotes_recent"] = qslim
    events_summary["quotes_max_rowid"] = last_id
except Exception as e:
    events_summary["quotes_error"] = str(e)

# sched_log recent
try:
    last_id = conn.execute("SELECT MAX(rowid) FROM sched_log").fetchone()[0]
    logs = conn.execute(
        "SELECT * FROM sched_log WHERE rowid>=? ORDER BY rowid DESC LIMIT 15",
        (max(1, (last_id or 1) - 200),),
    ).fetchall()
    events_summary["sched_log"] = [{k: r[k] for k in r.keys()} for r in logs]
except Exception as e:
    events_summary["sched_log_error"] = str(e)

# forecasts table?
try:
    fcols = [c[1] for c in conn.execute("PRAGMA table_info(forecasts)")]
    events_summary["forecasts_cols"] = fcols
    last = conn.execute("SELECT * FROM forecasts ORDER BY rowid DESC LIMIT 5").fetchall()
    events_summary["forecasts_recent"] = [{k: r[k] for k in r.keys() if k != "payload"} for r in last]
except Exception as e:
    events_summary["forecasts_error"] = str(e)

conn.close()
report["events"] = events_summary

# ---------- gap_capture ----------
def sqlite_max(path: Path, sql: str, params=()):
    if not path.exists():
        return None
    c = ro(path)
    try:
        row = c.execute(sql, params).fetchone()
        return None if row is None else (row[0] if len(row) == 1 else dict(row))
    finally:
        c.close()

def sqlite_tables(path: Path):
    c = ro(path)
    try:
        return [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    finally:
        c.close()

gc = ROOT / "data/raw/gap_capture/game_lines.sqlite3"
gccbb = ROOT / "data/raw/gap_capture/cbb_game_lines.sqlite3"
report["gap_capture_tables"] = sqlite_tables(gc) if gc.exists() else []
report["cbb_gap_tables"] = sqlite_tables(gccbb) if gccbb.exists() else []
report["gap_capture_mtime"] = pt_fmt(mtime_pt(gc))
report["cbb_gap_mtime"] = pt_fmt(mtime_pt(gccbb))

# inspect first table columns
if report["gap_capture_tables"]:
    c = ro(gc)
    t0 = report["gap_capture_tables"][0]
    report["gap_capture_t0"] = t0
    report["gap_capture_cols"] = [col[1] for col in c.execute(f"PRAGMA table_info({t0})")]
    # try common fetched_at
    for col in ("fetched_at", "asof", "captured_at", "ts", "created_at"):
        if col in report["gap_capture_cols"]:
            # don't full max if huge? previous passes did max(fetched_at) and it was OK
            try:
                # per sport if sport/league col exists
                cols = report["gap_capture_cols"]
                sportcol = "league" if "league" in cols else ("sport" if "sport" in cols else None)
                if sportcol:
                    rows = c.execute(f"SELECT {sportcol}, MAX({col}) FROM {t0} GROUP BY 1").fetchall()
                    report["gap_capture_max"] = {r[0]: r[1] for r in rows}
                else:
                    report["gap_capture_max"] = {col: c.execute(f"SELECT MAX({col}) FROM {t0}").fetchone()[0]}
            except Exception as e:
                report["gap_capture_max_err"] = str(e)
            break
    # counts
    try:
        report["gap_capture_count"] = c.execute(f"SELECT COUNT(*) FROM {t0}").fetchone()[0]
    except Exception as e:
        report["gap_capture_count_err"] = str(e)
    c.close()

if report["cbb_gap_tables"]:
    c = ro(gccbb)
    t0 = report["cbb_gap_tables"][0]
    report["cbb_gap_t0"] = t0
    report["cbb_gap_cols"] = [col[1] for col in c.execute(f"PRAGMA table_info({t0})")]
    for col in ("fetched_at", "asof", "captured_at", "ts", "created_at"):
        if col in report["cbb_gap_cols"]:
            try:
                report["cbb_gap_max"] = c.execute(f"SELECT MAX({col}) FROM {t0}").fetchone()[0]
            except Exception as e:
                report["cbb_gap_max_err"] = str(e)
            break
    try:
        report["cbb_gap_count"] = c.execute(f"SELECT COUNT(*) FROM {t0}").fetchone()[0]
    except Exception:
        pass
    c.close()

# ---------- file mtimes ----------
files = {
    "game_lines.db": ROOT / "data/game_lines.db",
    "odds_hist.db": ROOT / "data/odds_hist.db",
    "pm.db": ROOT / "data/pm.db",
    "lineups.db": ROOT / "data/lineups.db",
    "snapshots.db": ROOT / "data/snapshots.db",
    "snapshots.db-wal": ROOT / "data/snapshots.db-wal",
    "master.db": ROOT / "data/master.db",
    "cbb/games.parquet": ROOT / "data/cbb/games.parquet",
    "cbb/closing_lines.parquet": ROOT / "data/cbb/closing_lines.parquet",
    "cbb/closing_all_books.parquet": ROOT / "data/cbb/closing_all_books.parquet",
    "cbb/player_box_2027.parquet": ROOT / "data/cbb/player_box_2027.parquet",
    "cbb/team_box_2027.parquet": ROOT / "data/cbb/team_box_2027.parquet",
    "cbb/schedule_2027.parquet": ROOT / "data/cbb/schedule_2027.parquet",
    "nfl_week_2026.csv": ROOT / "data/raw/nfl_week_2026.csv",
    "real_kalshi_combos.jsonl": ROOT / "data/real_kalshi_combos.jsonl",
    "forecast_today": ROOT / f"data/predictions/nba_{today}.json",
    "injury_today": ROOT / f"data/raw/nba_v2/injuries/{today}.json",
    "injury_today_T2005": ROOT / f"data/raw/nba_v2/injuries/{today}_T2005.json",
    "recorder.log": ROOT / "data/logs/recorder.log",
    "kalshi_refresh_loop.log": ROOT / "data/kalshi_refresh_loop.log",
    "capture_game_lines.log": ROOT / "data/logs/capture_game_lines.log",
    "ops_watchdog.log": ROOT / "data/logs/ops_watchdog.log",
}
report["mtimes"] = {k: pt_fmt(mtime_pt(p)) for k, p in files.items()}
report["mtimes_iso"] = {k: (mtime_pt(p).isoformat() if mtime_pt(p) else None) for k, p in files.items()}
report["exists"] = {k: p.exists() for k, p in files.items()}

nba_box = newest_in_dir(ROOT / "data/raw/nba_box", "*.json")
nhl_box = newest_in_dir(ROOT / "data/raw/nhl_box", "*.json")
report["nba_box"] = {"newest": pt_fmt(nba_box[0]), "n": nba_box[1], "name": nba_box[2]}
report["nhl_box"] = {"newest": pt_fmt(nhl_box[0]), "n": nhl_box[1], "name": nhl_box[2]}

# ---------- CBB parquet (today's slate especially) ----------
cbb_info = {}
try:
    import pandas as pd
    games = pd.read_parquet(ROOT / "data/cbb/games.parquet")
    cbb_info["rows"] = int(len(games))
    cbb_info["cols"] = list(games.columns)
    # detect date col
    datecol = None
    for cand in ("start", "start_time", "start_date", "datetime", "game_date", "date", "tip", "commence"):
        if cand in games.columns:
            datecol = cand
            break
    if datecol is None:
        # heuristic
        for c in games.columns:
            if "start" in c.lower() or c.lower() in ("date", "datetime"):
                datecol = c
                break
    cbb_info["datecol"] = datecol
    if datecol:
        def to_pt(s):
            return parse_ts(s)
        # filter today/yesterday
        recs = []
        for day in (yesterday, today):
            lo, hi, start, end = pt_day_bounds(day)
            n = 0
            finals = 0
            non = []
            # try parse each start
            starts = games[datecol]
            # also status cols
            status_col = next((c for c in games.columns if c.lower() in ("status", "state", "game_status")), None)
            completed_col = next((c for c in games.columns if "complet" in c.lower() or c.lower() == "is_final"), None)
            gid_col = next((c for c in games.columns if c.lower() in ("game_id", "event_id", "id")), None)
            home_col = next((c for c in games.columns if c.lower() in ("home", "home_abbr", "home_team", "home_id")), None)
            away_col = next((c for c in games.columns if c.lower() in ("away", "away_abbr", "away_team", "away_id")), None)
            for _, row in games.iterrows():
                st = parse_ts(row[datecol])
                if st is None:
                    continue
                if not (start <= st < end):
                    continue
                n += 1
                status = str(row[status_col]) if status_col else ""
                completed = row[completed_col] if completed_col else None
                is_final = str(completed) in ("1", "True", "true") or "final" in status.lower()
                if is_final:
                    finals += 1
                else:
                    if day == today or (day == yesterday and not is_final):
                        non.append({
                            "game_id": str(row[gid_col]) if gid_col else None,
                            "matchup": f"{row[away_col]}@{row[home_col]}" if home_col and away_col else None,
                            "status": status,
                            "completed": completed,
                            "start": pt_fmt(st),
                            "start_iso": st.isoformat(),
                        })
            recs.append({"day": day, "n": n, "finals": finals, "non_final": non[:30], "non_final_n": len(non)})
        cbb_info["days"] = recs
        cbb_info["dup_game_ids"] = int(games[gid_col].duplicated().sum()) if gid_col else None
    # boxes
    for name, path in (("player_box", ROOT / "data/cbb/player_box_2027.parquet"),
                       ("team_box", ROOT / "data/cbb/team_box_2027.parquet"),
                       ("schedule", ROOT / "data/cbb/schedule_2027.parquet"),
                       ("closing", ROOT / "data/cbb/closing_lines.parquet")):
        if not path.exists():
            continue
        df = pd.read_parquet(path)
        info = {"rows": int(len(df)), "cols": list(df.columns)[:20]}
        dcol = next((c for c in df.columns if c.lower() in ("game_date", "date", "start", "start_date", "start_time")), None)
        if dcol:
            try:
                mx = df[dcol].max()
                info["max_date"] = str(mx)
            except Exception as e:
                info["max_date_err"] = str(e)
        if "fetched_at" in df.columns:
            info["max_fetched_at"] = str(df["fetched_at"].max())
        cbb_info[name] = info
except Exception as e:
    cbb_info["error"] = repr(e)
report["cbb"] = cbb_info

# ---------- forecast fetched_at ----------
forecast_path = ROOT / f"data/predictions/nba_{today}.json"
forecast_info = {"path": str(forecast_path), "exists": forecast_path.exists()}
if forecast_path.exists():
    # file may be large (4.4MB); load json
    try:
        with open(forecast_path) as f:
            fc = json.load(f)
        forecast_info["type"] = type(fc).__name__
        if isinstance(fc, dict):
            forecast_info["keys"] = list(fc.keys())[:40]
            for k in ("fetched_at", "injuries_asof", "generated_at", "asof", "updated_at", "created_at"):
                if k in fc:
                    forecast_info[k] = fc[k]
            # nested meta
            for mk in ("meta", "header", "info"):
                if mk in fc and isinstance(fc[mk], dict):
                    forecast_info[f"{mk}_keys"] = list(fc[mk].keys())[:30]
                    for k in ("fetched_at", "injuries_asof", "generated_at", "asof"):
                        if k in fc[mk]:
                            forecast_info[k] = fc[mk][k]
        elif isinstance(fc, list) and fc:
            forecast_info["n"] = len(fc)
            if isinstance(fc[0], dict):
                forecast_info["item0_keys"] = list(fc[0].keys())[:40]
                for k in ("fetched_at", "injuries_asof", "generated_at", "asof"):
                    if k in fc[0]:
                        forecast_info[k] = fc[0][k]
    except Exception as e:
        forecast_info["error"] = repr(e)
report["forecast"] = forecast_info

# ---------- tickets on today's NBA games ----------
combos_path = ROOT / "data/real_kalshi_combos.jsonl"
ticket_info = {"exists": combos_path.exists(), "mtime": pt_fmt(mtime_pt(combos_path)), "n_lines": 0, "today_tickets": []}
today_games = events_summary.get(f"nba:{today}", {}).get("games", [])
# tokens to match: abbr, names, event ids, dates
tokens = set()
for g in today_games:
    tokens.add((g.get("away") or "").upper())
    tokens.add((g.get("home") or "").upper())
    tokens.add(str(g.get("event_id") or ""))
    tokens.add((g.get("matchup") or "").upper())
if combos_path.exists():
    n = 0
    latest_place = None
    hits = []
    with open(combos_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            n += 1
            try:
                obj = json.loads(line)
            except Exception:
                continue
            # look for placement dates and game refs
            blob = json.dumps(obj, default=str).upper()
            # date markers
            placed = obj.get("placed_at") or obj.get("placed") or obj.get("created_at") or obj.get("ts") or obj.get("time")
            pt = parse_ts(placed)
            if pt and (latest_place is None or pt > latest_place):
                latest_place = pt
            # only count if clearly a Dec 2 / today's NBA game
            is_today = False
            reasons = []
            if today.replace("-", "") in blob or today in blob or "2026-12-02" in blob or "DEC 2" in blob or "12/02" in blob or "12-02" in blob:
                # could be settlement date too; require a team token
                for g in today_games:
                    ev = str(g.get("event_id") or "")
                    mu = (g.get("matchup") or "").upper()
                    away, home = (g.get("away") or "").upper(), (g.get("home") or "").upper()
                    if ev and ev in blob:
                        is_today = True
                        reasons.append(ev)
                    elif away and home and away in blob and home in blob:
                        is_today = True
                        reasons.append(mu)
            if is_today:
                # skip purely settlement-only records if they have a game_date field not today
                gd = str(obj.get("game_date") or obj.get("slate") or obj.get("date") or "")
                hits.append({
                    "keys": list(obj.keys())[:25],
                    "reasons": reasons,
                    "game_date": gd,
                    "status": obj.get("status") or obj.get("state") or obj.get("result"),
                    "placed": str(placed)[:40] if placed else None,
                })
    ticket_info["n_lines"] = n
    ticket_info["latest_place"] = pt_fmt(latest_place)
    ticket_info["today_hits_n"] = len(hits)
    ticket_info["today_hits"] = hits[:20]
    # if first hit keys useful, keep one sample key set
    if hits:
        ticket_info["sample_keys"] = hits[0]["keys"]
report["tickets"] = ticket_info

# ---------- injury snapshot age at tip ----------
# Dec 8 fix: the dated file (data/raw/nba_v2/injuries/<today>.json) is written by the app's
# previous-day v2-predict run; the injury scheduler writes <today>_THHMM.json files. Use the
# fetch time (internal "timestamp", else mtime) of every snapshot for today, not the filename,
# and judge each game by the newest snapshot fetched before min(now, tip).
LEAD_MIN = 75
GRACE_MIN = 20


def _snap_fetch(p: Path):
    try:
        d = json.loads(p.read_text())
        if isinstance(d, dict):
            for k in ("timestamp", "fetched_at", "injuries_asof"):
                if d.get(k):
                    t = parse_ts(d[k])
                    if t:
                        return t, d
    except Exception:
        pass
    return mtime_pt(p), None


inj_dir = ROOT / "data/raw/nba_v2/injuries"
snaps = []
if inj_dir.is_dir():
    for p in sorted(inj_dir.glob(f"{today}*.json")):
        t, _ = _snap_fetch(p)
        snaps.append({"name": p.name, "fetch": t, "mtime": mtime_pt(p), "bytes": p.stat().st_size})
pred_dir = ROOT / "data/predictions"
fcs = []
for p in sorted(pred_dir.glob(f"nba_{today}*.json")):
    t, d = _snap_fetch(p)
    if d is not None and d.get("fetched_at"):
        t = parse_ts(d["fetched_at"])
    fcs.append({"name": p.name, "fetch": t})
# tip clusters: scheduler groups games and runs at (latest tip in cluster - 75 min); approximate by tip time
sched_state = {}
try:
    sched_state = json.loads((ROOT / "research/codex_manager/logs/nba_injury_scheduler_state.json").read_text())
except Exception:
    pass


def _age_rows(items):
    rows = []
    for g in today_games:
        st = parse_ts(g["start_pt"]) if g.get("start_pt") else None
        if st is None:
            continue
        cutoff = min(NOW, st)
        cands = [x for x in items if x["fetch"] and x["fetch"] <= cutoff]
        best = max(cands, key=lambda x: x["fetch"]) if cands else None
        run_at = st - timedelta(minutes=LEAD_MIN)
        done = None
        for k, v in sched_state.items():
            if k.startswith(today + "/") and parse_ts(k.split("/", 1)[1]) == st:
                done = parse_ts(v)
        age_h = (st - best["fetch"]).total_seconds() / 3600 if best else None
        if NOW < run_at:
            status = "expected, awaiting scheduled refresh"
        elif best and best["fetch"] >= run_at - timedelta(minutes=5) and (age_h is None or age_h <= 2):
            status = "OK"
        elif NOW < run_at + timedelta(minutes=GRACE_MIN):
            status = "in grace window"
        else:
            status = "PROBLEM"
        rows.append({"matchup": g["matchup"], "tip": pt_fmt(st), "scheduled_run": pt_fmt(run_at),
                     "scheduler_done": pt_fmt(done), "snapshot": best["name"] if best else None,
                     "snapshot_fetch": pt_fmt(best["fetch"]) if best else None,
                     "age_at_tip_h": None if age_h is None else round(age_h, 2), "status": status,
                     "problem": status == "PROBLEM"})
    return rows


inj_info = {"files": [{**x, "fetch": pt_fmt(x["fetch"]), "mtime": pt_fmt(x["mtime"])} for x in snaps],
            "ages": _age_rows(snaps)}
inj_info["any_problem"] = any(a["problem"] for a in inj_info["ages"])
report["injury"] = inj_info
report["forecast_versions"] = [{**x, "fetch": pt_fmt(x["fetch"])} for x in fcs]
report["forecast_ages"] = _age_rows(fcs)
for k in ("fetched_at", "injuries_asof"):
    if forecast_info.get(k):
        forecast_info["parsed_from"] = k
        forecast_info["parsed_ts"] = pt_fmt(parse_ts(forecast_info[k]))
        break

# ---------- app scheduler daily jobs (sched_log, read-only) ----------
try:
    _m = ro(master)
    jobs = {}
    for job in ("data", "v2-predict", "grade", "lock", "tick", "tick-error", "pregame-tick"):
        r = _m.execute("SELECT MAX(at) FROM sched_log WHERE job=?", (job,)).fetchone()
        jobs[job] = pt_fmt(parse_ts(r[0])) if r and r[0] else None
    report["sched_jobs_last"] = jobs
    r = _m.execute("SELECT MAX(at) FROM sched_log WHERE job='data'").fetchone()
    if r and r[0] and NOW - parse_ts(r[0]) > timedelta(hours=26):
        problem(f"app daily data job (boxes/NFL csv) last ran {pt_fmt(parse_ts(r[0]))}, >26h ago")
except Exception as e:
    report["sched_jobs_error"] = str(e)

# ---------- watchdog disk dips + edge_watch low-disk skips (read-only) ----------
try:
    dips = []
    cutoff = (NOW - timedelta(hours=24)).astimezone(UTC).isoformat()
    with open(ROOT / "data/logs/ops_watchdog.log") as fh:
        for line in fh:
            if '"free_bytes"' not in line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("checked_at", "") >= cutoff:
                dips.append((d["checked_at"], d["free_bytes"] / 1e9))
    under8 = [x for x in dips if x[1] < 8]
    report["disk_watchdog_24h"] = {"samples": len(dips), "under_8gb": len(under8),
                                   "min_gb": round(min(x[1] for x in dips), 2) if dips else None,
                                   "min_at": pt_fmt(parse_ts(min(dips, key=lambda x: x[1])[0])) if dips else None,
                                   "last_under_8gb": pt_fmt(parse_ts(under8[-1][0])) if under8 else None}
    nw = ro(ROOT / "data/edge_watch/news_watch.db")
    r = nw.execute("SELECT COUNT(*), MAX(at) FROM poll WHERE kind='kalshi' AND err LIKE '%low disk%' AND at>=?", (cutoff,)).fetchone()
    report["edge_watch_low_disk_24h"] = {"kalshi_skipped": r[0], "last": pt_fmt(parse_ts(r[1])) if r[1] else None}
except Exception as e:
    report["disk_watchdog_error"] = str(e)

# ---------- disk logger ----------
csv_path = ROOT / "research/data_guardian/disk_headroom_2026-12-01.csv"
disk = {"csv_exists": csv_path.exists(), "logger_running": bool(running.get("disk_headroom_logger.sh"))}
if csv_path.exists():
    rows = list(csv.DictReader(csv_path.open()))
    disk["n_samples"] = len(rows)
    if rows:
        disk["first"] = rows[0]
        disk["last"] = rows[-1]
        # min avail
        def avail(r):
            try:
                return int(r["avail_bytes"])
            except Exception:
                return None
        avails = [(r, avail(r)) for r in rows]
        avails = [(r, a) for r, a in avails if a is not None]
        if avails:
            mn = min(avails, key=lambda x: x[1])
            disk["min_avail_bytes"] = mn[1]
            disk["min_avail_gb"] = round(mn[1] / 1e9, 2)
            disk["min_ts"] = mn[0].get("ts_pt")
            under = [r for r, a in avails if a < 8 * 1024**3]
            disk["samples_under_8gb"] = len(under)
            disk["last_under_8gb"] = under[-1].get("ts_pt") if under else None
# current df
df_out = sh("df -B1 --output=avail,pcent / | tail -1")
disk["df_now"] = df_out.strip()
# window end: script started with END=now+86400 at launch. ps lstart was Dec 1 14:57:30? but file started 13:31.
# The script records first sample 2026-12-01 13:31:11, intended end ~13:31 Dec 2.
disk["intended_end"] = "2026-12-02 13:31 PT"
disk["now"] = NOW.isoformat()
disk["complete"] = NOW >= datetime(2026, 12, 2, 13, 31, tzinfo=PT)
# snap presence now (do not touch)
snaps = sh("ls -d /workspace/master-betting/data/*.box-store-snap-* 2>/dev/null")
disk["snaps_now"] = snaps.strip()
report["disk"] = disk

# ---------- logs tail timestamps ----------
def tail_stamp(path: Path, n=5):
    if not path.exists():
        return None
    try:
        out = sh(f"tail -n {n} {path}")
        return out[-1500:]
    except Exception as e:
        return str(e)

report["log_tails"] = {
    "recorder": tail_stamp(ROOT / "data/logs/recorder.log", 3),
    "kalshi": tail_stamp(ROOT / "data/kalshi_refresh_loop.log", 3),
    "capture": tail_stamp(ROOT / "data/logs/capture_game_lines.log", 3),
    "watchdog": tail_stamp(ROOT / "data/logs/ops_watchdog.log", 8),
}

# cbb collect log if known
for p in [
    ROOT / "research/cbb/daily_collect.log",
    ROOT / "data/logs/cbb_daily_collect.log",
    ROOT / "data/cbb/daily_collect.log",
]:
    if p.exists():
        report["cbb_collect_log"] = {"path": str(p), "mtime": pt_fmt(mtime_pt(p)), "tail": tail_stamp(p, 8)}
        break

print(json.dumps(report, indent=2, default=str))
