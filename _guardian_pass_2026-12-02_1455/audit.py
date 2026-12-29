#!/usr/bin/env python3
"""Read-only freshness audit for the 2:55 PM PT Dec 2 2026 Data Guardian pass."""
from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
PT = ZoneInfo("America/Los_Angeles")
UTC = timezone.utc
NOW = datetime.now(PT)
OUT = Path("/workspace/master-betting/_guardian_pass_2026-12-02_1455/audit.json")


def pt_fmt(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(PT).strftime("%b %-d %-I:%M:%S %p PT").replace(" 0", " ")


def parse_ts(val):
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        dt = val
    else:
        s = str(val).strip()
        if not s:
            return None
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
            dt = None
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                try:
                    dt = datetime.strptime(s[:19], fmt)
                    break
                except Exception:
                    pass
            if dt is None:
                return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(PT)


def mtime_pt(path: Path):
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=PT)
    except FileNotFoundError:
        return None


def ro(path: Path):
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    conn.row_factory = sqlite3.Row
    return conn


def pt_day_bounds(day: str):
    start = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=PT)
    end = start + timedelta(days=1)
    return start.astimezone(UTC).isoformat(), end.astimezone(UTC).isoformat(), start, end


report = {"generated_pt": NOW.isoformat(), "now_fmt": pt_fmt(NOW)}
today = "2026-12-02"
yesterday = "2026-12-01"
tomorrow = "2026-12-03"

# ---------- master.db events / feeds / quotes / sched_log ----------
master = ROOT / "data/master.db"
conn = ro(master)
events = {}
for league in ("nba", "nfl", "nhl"):
    max_upd = conn.execute("SELECT MAX(updated_at) FROM events WHERE league=?", (league,)).fetchone()[0]
    events[f"{league}:max_updated"] = pt_fmt(parse_ts(max_upd))
    events[f"{league}:max_updated_raw"] = max_upd
    lo14, _, _, _ = pt_day_bounds((NOW - timedelta(days=14)).strftime("%Y-%m-%d"))
    dups = conn.execute(
        "SELECT event_id, COUNT(*) c FROM events WHERE league=? AND start_utc>=? GROUP BY 1 HAVING c>1",
        (league, lo14),
    ).fetchall()
    events[f"{league}:dups_14d"] = len(dups)
    for day in (yesterday, today, tomorrow):
        lo, hi, _, _ = pt_day_bounds(day)
        rows = conn.execute(
            """SELECT event_id, start_utc, home, away, home_abbr, away_abbr, status, completed, state,
                      home_score, away_score, updated_at
               FROM events WHERE league=? AND start_utc>=? AND start_utc<?
               ORDER BY start_utc""",
            (league, lo, hi),
        ).fetchall()
        games = []
        for r in rows:
            st = parse_ts(r["start_utc"])
            is_final = str(r["completed"]) in ("1",) or (r["status"] or "").lower().startswith("final")
            games.append({
                "event_id": r["event_id"],
                "start_fmt": pt_fmt(st),
                "start_iso": st.isoformat() if st else None,
                "matchup": f"{r['away_abbr'] or r['away']}@{r['home_abbr'] or r['home']}",
                "away": r["away_abbr"] or r["away"],
                "home": r["home_abbr"] or r["home"],
                "status": r["status"],
                "completed": r["completed"],
                "state": r["state"],
                "score": f"{r['away_score']}-{r['home_score']}" if r["home_score"] is not None else None,
                "updated_at": pt_fmt(parse_ts(r["updated_at"])),
                "is_final": is_final,
            })
        events[f"{league}:{day}"] = {
            "n": len(games),
            "finals": sum(1 for g in games if g["is_final"]),
            "games": games,
        }

# feeds
try:
    feeds = []
    for r in conn.execute("SELECT * FROM direct_feed_state").fetchall():
        slim = {k: r[k] for k in r.keys() if any(x in k.lower() for x in ("name", "book", "source", "success", "fail", "error", "update", "time", "status", "feed"))}
        feeds.append(slim or {k: r[k] for k in r.keys()})
    events["feeds"] = feeds
except Exception as e:
    events["feeds_error"] = str(e)

# quotes: max fetched_at via rowid tail, plus a cheap max if indexed? use max fetched_at from a recent rowid window AND try max()
try:
    last_id = conn.execute("SELECT MAX(rowid) FROM quotes").fetchone()[0]
    # previous noon used max fetched_at successfully on receipts too; try both
    qmax = conn.execute("SELECT MAX(fetched_at) FROM quotes").fetchone()[0]
    rmax = None
    try:
        rmax = conn.execute("SELECT MAX(fetched_at) FROM receipts").fetchone()[0]
    except Exception as e:
        events["receipts_err"] = str(e)
    events["quotes_max_fetched_at"] = pt_fmt(parse_ts(qmax))
    events["quotes_max_raw"] = qmax
    events["receipts_max_fetched_at"] = pt_fmt(parse_ts(rmax))
    events["receipts_max_raw"] = rmax
    events["quotes_max_rowid"] = last_id
except Exception as e:
    events["quotes_error"] = str(e)

# sched_log: last of key jobs + errors
try:
    last_id = conn.execute("SELECT MAX(rowid) FROM sched_log").fetchone()[0]
    # pull a reasonably recent window
    rows = conn.execute(
        "SELECT * FROM sched_log WHERE rowid>=? ORDER BY rowid DESC LIMIT 80",
        (max(1, (last_id or 1) - 1500),),
    ).fetchall()
    cols = rows[0].keys() if rows else []
    # detect name/job/ts cols
    namecol = next((c for c in cols if c.lower() in ("job", "name", "task", "event", "component")), None)
    tscol = next((c for c in cols if c.lower() in ("ts", "created_at", "logged_at", "time", "at")), None)
    msgcol = next((c for c in cols if c.lower() in ("message", "msg", "detail", "error", "status")), None)
    events["sched_log_cols"] = list(cols)
    latest = {}
    errors = []
    for r in rows:
        job = r[namecol] if namecol else None
        rec = {k: r[k] for k in cols}
        rec["_ts_fmt"] = pt_fmt(parse_ts(r[tscol])) if tscol else None
        if job and job not in latest:
            latest[job] = rec
        blob = " ".join(str(r[k] or "") for k in cols)
        if "error" in blob.lower() or (job and "error" in str(job).lower()):
            errors.append({k: rec[k] for k in rec if k in (namecol, tscol, msgcol, "_ts_fmt") or "err" in k.lower()})
    events["sched_log_latest"] = latest
    events["sched_log_errors_in_window"] = errors[:20]
    # also exact last times for known jobs
    jobcol = namecol
    if jobcol and tscol:
        for job in ("pregame-tick", "tick", "data", "oddsapi", "v2-predict", "grade", "outside-models",
                    "outside-models-error", "early-spread-freeze-error"):
            row = conn.execute(
                f"SELECT * FROM sched_log WHERE {jobcol}=? ORDER BY rowid DESC LIMIT 1", (job,)
            ).fetchone()
            if row:
                events[f"sched:{job}"] = {k: row[k] for k in row.keys()}
                events[f"sched:{job}:fmt"] = pt_fmt(parse_ts(row[tscol] if tscol in row.keys() else None))
except Exception as e:
    events["sched_log_error"] = str(e)

conn.close()
report["events"] = events

# ---------- gap_capture ----------
def gc_info(path: Path, label: str):
    info = {"path": str(path), "exists": path.exists(), "mtime": pt_fmt(mtime_pt(path))}
    if not path.exists():
        return info
    c = ro(path)
    tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    info["tables"] = tables
    # prefer lines / game_lines / results tables
    for t in tables:
        cols = [col[1] for col in c.execute(f"PRAGMA table_info({t})")]
        info.setdefault("table_cols", {})[t] = cols
    # common: lines table
    t = "lines" if "lines" in tables else (tables[0] if tables else None)
    if t:
        cols = info["table_cols"][t]
        sportcol = "league" if "league" in cols else ("sport" if "sport" in cols else None)
        tscol = next((x for x in ("fetched_at", "asof", "captured_at", "ts", "created_at") if x in cols), None)
        if tscol and sportcol:
            rows = c.execute(f"SELECT {sportcol}, MAX({tscol}), COUNT(*) FROM {t} GROUP BY 1").fetchall()
            info["max_by_sport"] = {r[0]: {"max": r[1], "max_fmt": pt_fmt(parse_ts(r[1])), "n": r[2]} for r in rows}
        elif tscol:
            mx = c.execute(f"SELECT MAX({tscol}), COUNT(*) FROM {t}").fetchone()
            info["max"] = {"max": mx[0], "max_fmt": pt_fmt(parse_ts(mx[0])), "n": mx[1]}
        info["lines_table"] = t
    # results if present
    for rt in ("results", "games", "events", "finals"):
        if rt in tables:
            cols = info["table_cols"][rt]
            # try to summarize today/yesterday
            info["results_table"] = rt
            info["results_cols"] = cols
            datecol = next((x for x in cols if x.lower() in ("start_utc", "start", "game_date", "date", "commence_time", "tip")), None)
            sportcol = "league" if "league" in cols else ("sport" if "sport" in cols else None)
            statuscol = next((x for x in cols if x.lower() in ("status", "state", "completed", "is_final")), None)
            break
    c.close()
    return info

report["gap_capture"] = gc_info(ROOT / "data/raw/gap_capture/game_lines.sqlite3", "main")
report["cbb_gap"] = gc_info(ROOT / "data/raw/gap_capture/cbb_game_lines.sqlite3", "cbb")

# Detailed results from gap_capture for Dec 1/2
def gap_results(path, league_filter=None, is_cbb=False):
    out = {}
    if not path.exists():
        return out
    c = ro(path)
    tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    # look for a results-like table
    candidates = [t for t in tables if t.lower() in ("results", "games", "events", "finals", "closes", "lines")]
    for t in tables:
        cols = [col[1] for col in c.execute(f"PRAGMA table_info({t})")]
        if any(x in cols for x in ("home_score", "away_score", "status", "completed")) and any(
            x in cols for x in ("start_utc", "start", "game_date", "commence_time", "event_id", "game_id")
        ):
            if t not in candidates:
                candidates.append(t)
    out["candidate_tables"] = candidates
    # inspect first useful
    picked = None
    for t in candidates:
        cols = [col[1] for col in c.execute(f"PRAGMA table_info({t})")]
        # skip pure quotes if no status/score
        if not any(x in cols for x in ("home_score", "away_score", "status", "completed", "result")):
            continue
        picked = t
        out["picked"] = t
        out["cols"] = cols
        sportcol = "league" if "league" in cols else ("sport" if "sport" in cols else None)
        startcol = next((x for x in ("start_utc", "start", "commence_time", "game_date", "date") if x in cols), None)
        idcol = next((x for x in ("event_id", "game_id", "id") if x in cols), None)
        home = next((x for x in ("home_abbr", "home", "home_team") if x in cols), None)
        away = next((x for x in ("away_abbr", "away", "away_team") if x in cols), None)
        statuscol = next((x for x in ("status", "state") if x in cols), None)
        scoreh = next((x for x in ("home_score", "home_pts") if x in cols), None)
        scorea = next((x for x in ("away_score", "away_pts") if x in cols), None)
        completedcol = next((x for x in ("completed", "is_final") if x in cols), None)
        if startcol is None:
            continue
        for day in (yesterday, today):
            lo, hi, start, end = pt_day_bounds(day)
            # start may be stored as iso or date
            q = f"SELECT * FROM {t}"
            params = []
            wh = []
            if sportcol and league_filter:
                wh.append(f"{sportcol}=?")
                params.append(league_filter)
            sql = q + ((" WHERE " + " AND ".join(wh)) if wh else "")
            rows = c.execute(sql, params).fetchall()
            games = []
            seen = set()
            for r in rows:
                st = parse_ts(r[startcol])
                if st is None:
                    # maybe date-only
                    try:
                        st = datetime.strptime(str(r[startcol])[:10], "%Y-%m-%d").replace(tzinfo=PT)
                    except Exception:
                        continue
                if not (start <= st < end):
                    continue
                gid = r[idcol] if idcol else None
                key = gid or (r[away] if away else "", r[home] if home else "", st.isoformat())
                if key in seen:
                    continue
                seen.add(key)
                status = r[statuscol] if statuscol else None
                completed = r[completedcol] if completedcol else None
                hs = r[scoreh] if scoreh else None
                aws = r[scorea] if scorea else None
                is_final = (
                    str(completed) in ("1", "True", "true")
                    or (str(status or "").lower().startswith("final"))
                    or (str(status or "").lower() in ("post", "closed") and hs is not None)
                    or (hs is not None and aws is not None)
                )
                games.append({
                    "id": gid,
                    "matchup": f"{r[away] if away else '?'}@{r[home] if home else '?'}",
                    "start": pt_fmt(st),
                    "status": status,
                    "completed": completed,
                    "score": f"{aws}-{hs}" if hs is not None or aws is not None else None,
                    "is_final": bool(is_final),
                })
            out[f"{day}"] = {
                "n": len(games),
                "finals": sum(1 for g in games if g["is_final"]),
                "non_final": [g for g in games if not g["is_final"]][:40],
                "non_final_n": sum(1 for g in games if not g["is_final"]),
                "final_sample": [g for g in games if g["is_final"]][:15],
            }
        break
    c.close()
    return out

report["gap_results_nba"] = gap_results(ROOT / "data/raw/gap_capture/game_lines.sqlite3", "nba")
report["gap_results_nhl"] = gap_results(ROOT / "data/raw/gap_capture/game_lines.sqlite3", "nhl")
report["gap_results_nfl"] = gap_results(ROOT / "data/raw/gap_capture/game_lines.sqlite3", "nfl")
report["gap_results_cbb"] = gap_results(ROOT / "data/raw/gap_capture/cbb_game_lines.sqlite3", None, is_cbb=True)

# ---------- snapshots.db (careful) ----------
snap = {}
sp = ROOT / "data/snapshots.db"
sw = ROOT / "data/snapshots.db-wal"
snap["mtime"] = pt_fmt(mtime_pt(sp))
snap["wal_mtime"] = pt_fmt(mtime_pt(sw))
c = ro(sp)
# snapshot_run latest
try:
    cols = [col[1] for col in c.execute("PRAGMA table_info(snapshot_run)")]
    snap["snapshot_run_cols"] = cols
    last_id = c.execute("SELECT MAX(rowid) FROM snapshot_run").fetchone()[0]
    rows = c.execute(
        "SELECT * FROM snapshot_run WHERE rowid>=? ORDER BY rowid DESC LIMIT 15",
        (max(1, (last_id or 1) - 200),),
    ).fetchall()
    snap["snapshot_run_recent"] = [{k: r[k] for k in r.keys()} for r in rows]
except Exception as e:
    snap["snapshot_run_err"] = str(e)

# For potentially large tables, use MAX(rowid) then that row's timestamp, plus try MAX(fetched_at) if previous passes did.
# injury/lineup/goalie should be smaller.
for t, ts_candidates in [
    ("injury_snapshot", ("fetched_at", "captured_at", "asof", "ts", "created_at")),
    ("lineup_snapshot", ("fetched_at", "captured_at", "asof", "ts", "created_at")),
    ("goalie_snapshot", ("fetched_at", "captured_at", "asof", "ts", "created_at")),
    ("line_snapshot", ("fetched_at", "captured_at", "asof", "ts", "created_at")),
    ("kalshi_ladder_snapshot", ("fetched_at", "captured_at", "asof", "ts", "created_at")),
    ("kalshi_offer_capture", ("fetched_at", "captured_at", "asof", "ts", "created_at")),
    ("raw_blob", ("fetched_at", "captured_at", "asof", "ts", "created_at")),
]:
    try:
        cols = [col[1] for col in c.execute(f"PRAGMA table_info({t})")]
        tscol = next((x for x in ts_candidates if x in cols), None)
        sportcol = "league" if "league" in cols else ("sport" if "sport" in cols else None)
        rec = {"cols_ts": tscol, "sportcol": sportcol}
        last_id = c.execute(f"SELECT MAX(rowid) FROM {t}").fetchone()[0]
        rec["max_rowid"] = last_id
        if last_id:
            row = c.execute(f"SELECT * FROM {t} WHERE rowid=?", (last_id,)).fetchone()
            rec["last_row"] = {k: row[k] for k in row.keys() if k not in ("payload", "blob", "raw", "body", "json") and not (isinstance(row[k], (bytes, str)) and isinstance(row[k], (bytes,)) or (isinstance(row[k], str) and len(row[k]) > 400))}
            if tscol:
                rec["last_row_ts"] = pt_fmt(parse_ts(row[tscol]))
        # For smaller tables, MAX is fine. For large ones (line_snapshot, kalshi_*, raw_blob) prefer last-row + maybe sport-grouped from a recent rowid window.
        large = t in ("line_snapshot", "kalshi_ladder_snapshot", "kalshi_offer_capture", "raw_blob")
        if tscol and not large:
            if sportcol:
                rows = c.execute(f"SELECT {sportcol}, MAX({tscol}) FROM {t} GROUP BY 1").fetchall()
                rec["max_by_sport"] = {r[0]: pt_fmt(parse_ts(r[1])) for r in rows}
            else:
                mx = c.execute(f"SELECT MAX({tscol}) FROM {t}").fetchone()[0]
                rec["max"] = pt_fmt(parse_ts(mx))
        elif tscol and large:
            # window of last 20k rowids, group by sport if present
            lo = max(1, (last_id or 1) - 20000)
            if sportcol:
                rows = c.execute(
                    f"SELECT {sportcol}, MAX({tscol}) FROM {t} WHERE rowid>=? GROUP BY 1", (lo,)
                ).fetchall()
                rec["max_by_sport_tail20k"] = {r[0]: pt_fmt(parse_ts(r[1])) for r in rows}
            else:
                mx = c.execute(f"SELECT MAX({tscol}) FROM {t} WHERE rowid>=?", (lo,)).fetchone()[0]
                rec["max_tail20k"] = pt_fmt(parse_ts(mx))
        snap[t] = rec
    except Exception as e:
        snap[t] = {"error": str(e)}
c.close()
report["snapshots"] = snap

# ---------- file mtimes already collected separately; CBB parquet ----------
cbb = {}
try:
    import pandas as pd

    games = pd.read_parquet(ROOT / "data/cbb/games.parquet")
    cbb["rows"] = int(len(games))
    cbb["cols"] = list(games.columns)
    cbb["mtime"] = pt_fmt(mtime_pt(ROOT / "data/cbb/games.parquet"))
    gid_col = next((c for c in games.columns if c.lower() in ("game_id", "event_id", "id")), None)
    datecol = next((c for c in games.columns if c.lower() in ("start", "start_time", "start_date", "datetime", "game_date", "date", "tip", "commence", "start_utc")), None)
    if datecol is None:
        datecol = next((c for c in games.columns if "start" in c.lower()), None)
    status_col = next((c for c in games.columns if c.lower() in ("status", "state", "game_status")), None)
    completed_col = next((c for c in games.columns if "complet" in c.lower() or c.lower() in ("is_final", "final")), None)
    home_col = next((c for c in games.columns if c.lower() in ("home", "home_abbr", "home_team", "home_id", "home_short")), None)
    away_col = next((c for c in games.columns if c.lower() in ("away", "away_abbr", "away_team", "away_id", "away_short")), None)
    scoreh = next((c for c in games.columns if c.lower() in ("home_score", "home_pts")), None)
    scorea = next((c for c in games.columns if c.lower() in ("away_score", "away_pts")), None)
    cbb["datecol"] = datecol
    cbb["dup_game_ids"] = int(games[gid_col].duplicated().sum()) if gid_col else None
    for day in (yesterday, today):
        _, _, start, end = pt_day_bounds(day)
        n = finals = 0
        non = []
        fin_sample = []
        for _, row in games.iterrows():
            st = parse_ts(row[datecol]) if datecol else None
            if st is None:
                continue
            if not (start <= st < end):
                continue
            n += 1
            status = str(row[status_col]) if status_col else ""
            completed = row[completed_col] if completed_col else None
            hs = row[scoreh] if scoreh else None
            aws = row[scorea] if scorea else None
            is_final = str(completed) in ("1", "True", "true") or "final" in status.lower()
            rec = {
                "game_id": str(row[gid_col]) if gid_col else None,
                "matchup": f"{row[away_col]}@{row[home_col]}" if home_col and away_col else None,
                "status": status,
                "completed": None if completed is None else (bool(completed) if not isinstance(completed, str) else completed),
                "start": pt_fmt(st),
                "score": f"{aws}-{hs}" if hs is not None and str(hs) != "nan" else None,
            }
            if is_final:
                finals += 1
                if len(fin_sample) < 8:
                    fin_sample.append(rec)
            else:
                non.append(rec)
        cbb[day] = {"n": n, "finals": finals, "non_final_n": len(non), "non_final": non[:40], "final_sample": fin_sample}

    for name, path in (
        ("player_box", ROOT / "data/cbb/player_box_2027.parquet"),
        ("team_box", ROOT / "data/cbb/team_box_2027.parquet"),
        ("schedule", ROOT / "data/cbb/schedule_2027.parquet"),
        ("closing", ROOT / "data/cbb/closing_lines.parquet"),
    ):
        if not path.exists():
            cbb[name] = {"missing": True}
            continue
        df = pd.read_parquet(path)
        rec = {"rows": int(len(df)), "mtime": pt_fmt(mtime_pt(path)), "cols": list(df.columns)[:25]}
        datecol2 = next((c for c in df.columns if c.lower() in ("game_date", "date", "start", "start_date", "start_utc")), None)
        if datecol2:
            # max date
            try:
                mx = max((parse_ts(x) for x in df[datecol2] if parse_ts(x) is not None), default=None)
                rec["max_date"] = pt_fmt(mx)
                rec["datecol"] = datecol2
            except Exception as e:
                rec["max_date_err"] = str(e)
        if name == "closing" and "fetched_at" in df.columns:
            try:
                mx = max((parse_ts(x) for x in df["fetched_at"] if parse_ts(x) is not None), default=None)
                rec["max_fetched_at"] = pt_fmt(mx)
            except Exception as e:
                rec["fetched_err"] = str(e)
        if name == "closing":
            # season 2027 explicit closes if possible
            rec["n"] = int(len(df))
        cbb[name] = rec
except Exception as e:
    cbb["error"] = repr(e)
report["cbb"] = cbb

# ---------- boxes (named dirs only) ----------
def newest_in_dir(d: Path, prefix=None):
    if not d.is_dir():
        return None
    newest = None
    name = None
    n = 0
    names = []
    for p in d.iterdir():
        if not p.is_file():
            continue
        if prefix and not p.name.startswith(prefix) and prefix not in p.name:
            # still count all files
            pass
        n += 1
        mt = datetime.fromtimestamp(p.stat().st_mtime, tz=PT)
        if newest is None or mt > newest:
            newest = mt
            name = p.name
        names.append(p.name)
    return {"newest": pt_fmt(newest), "n": n, "name": name, "today_named": [nm for nm in names if "2026-12-02" in nm or "20261202" in nm or "2026_12_02" in nm]}

report["nba_box"] = newest_in_dir(ROOT / "data/raw/nba_box")
report["nhl_box"] = newest_in_dir(ROOT / "data/raw/nhl_box")

# Check Dec 1 boxes still present via expected IDs if we can match from events
# (list dir names only)

# ---------- injury file timestamps + ages ----------
inj = {}
inj_dir = ROOT / "data/raw/nba_v2/injuries"
inj_files = []
if inj_dir.is_dir():
    for p in inj_dir.iterdir():
        if p.is_file() and p.suffix == ".json":
            mt = mtime_pt(p)
            # try internal timestamp
            ts_inside = None
            try:
                payload = json.loads(p.read_text())
                if isinstance(payload, dict):
                    for k in ("timestamp", "fetched_at", "asof", "injuries_asof", "generated"):
                        if k in payload:
                            ts_inside = parse_ts(payload[k])
                            break
            except Exception:
                pass
            inj_files.append({
                "name": p.name,
                "mtime": pt_fmt(mt),
                "mtime_iso": mt.isoformat() if mt else None,
                "bytes": p.stat().st_size,
                "inside_ts": pt_fmt(ts_inside),
                "inside_iso": ts_inside.isoformat() if ts_inside else None,
            })
inj["files"] = sorted(inj_files, key=lambda x: x["mtime_iso"] or "", reverse=True)[:20]
# newest source: prefer inside ts then mtime among today's files
cands = []
for rec in inj_files:
    if rec["name"].startswith("2026-12-02"):
        ts = parse_ts(rec["inside_iso"] or rec["mtime_iso"])
        cands.append((ts, rec))
cands.sort(key=lambda x: x[0] or datetime.min.replace(tzinfo=PT), reverse=True)
inj["newest_today"] = cands[0][1] if cands else None
newest_ts = cands[0][0] if cands else None
inj["newest_ts"] = pt_fmt(newest_ts)

# ages at each NBA tip today
nba_games = events.get("nba:2026-12-02", {}).get("games", [])
ages = []
for g in nba_games:
    tip = parse_ts(g["start_iso"])
    age_h = None
    if tip and newest_ts:
        age_h = (tip - newest_ts).total_seconds() / 3600.0
    ages.append({
        "matchup": g["matchup"],
        "tip": g["start_fmt"],
        "tip_iso": g["start_iso"],
        "age_hours": round(age_h, 3) if age_h is not None else None,
        "under_2h": age_h is not None and age_h <= 2.0,
        "status": g["status"],
    })
inj["ages_at_tip"] = ages
# expected refreshes
# 4:00 done 2:45; 4:30 run_at 3:15; 5:00 run_at 3:45; 6:00 run_at 4:45; 7:30 run_at 6:15
inj["expected_next"] = [
    {"cluster": "CHA@BOS 4:30 PM PT", "run_at": "Dec 2 3:15 PM PT", "due_yet": NOW >= datetime(2026, 12, 2, 15, 15, tzinfo=PT)},
    {"cluster": "5:00 PM PT (ORL@DAL, NY@MIL, LAL@NO, BKN@OKC, IND@ATL, TOR@SA)", "run_at": "Dec 2 3:45 PM PT", "due_yet": NOW >= datetime(2026, 12, 2, 15, 45, tzinfo=PT)},
    {"cluster": "SAC@PHX 6:00 PM PT", "run_at": "Dec 2 4:45 PM PT", "due_yet": False},
    {"cluster": "MIN@LAC 7:30 PM PT", "run_at": "Dec 2 6:15 PM PT", "due_yet": False},
]
report["injury"] = inj

# ---------- forecast ----------
fc_path = ROOT / "data/predictions/nba_2026-12-02.json"
fc = json.loads(fc_path.read_text())
fetched = parse_ts(fc.get("fetched_at"))
inj_asof = parse_ts(fc.get("injuries_asof"))
forecast = {
    "mtime": pt_fmt(mtime_pt(fc_path)),
    "fetched_at": fc.get("fetched_at"),
    "fetched_fmt": pt_fmt(fetched),
    "injuries_asof": fc.get("injuries_asof"),
    "injuries_asof_fmt": pt_fmt(inj_asof),
    "model_version": fc.get("model_version"),
    "date": fc.get("date"),
}
# ticket counts per game
tickets_path = ROOT / "data/real_kalshi_combos.jsonl"
today_start = datetime(2026, 12, 2, tzinfo=PT)
today_end = today_start + timedelta(days=1)
# map matchup tokens
def tokens_for(g):
    away, home = g["away"], g["home"]
    return {
        f"{away}{home}",
        f"{home}{away}",
        f"{away}@{home}",
        f"{away}-{home}",
        g["matchup"],
    }

per_game = {g["matchup"]: {"tip": g["start_fmt"], "tip_iso": g["start_iso"], "tickets": 0, "age_hours": None} for g in nba_games}
for g in nba_games:
    tip = parse_ts(g["start_iso"])
    if tip and fetched:
        per_game[g["matchup"]]["age_hours"] = round((tip - fetched).total_seconds() / 3600.0, 3)
        per_game[g["matchup"]]["under_2h"] = (tip - fetched).total_seconds() / 3600.0 <= 2.0

placed_tickets = []
n_lines = 0
with tickets_path.open() as f:
    for i, line in enumerate(f, 1):
        n_lines += 1
        r = json.loads(line)
        placed = r.get("placed")
        ev = str(r.get("event") or "")
        is_placed = placed is True or ev == "accept_fill" or (r.get("placed_at") and ev not in ("", "none"))
        legs = []
        for key in ("legs", "in_game_legs"):
            v = r.get(key)
            if isinstance(v, list):
                legs.extend([x for x in v if isinstance(x, dict)])
        nba_legs = []
        for lg in legs:
            tip = parse_ts(lg.get("tip") or lg.get("start"))
            sport = str(lg.get("sport") or "").lower()
            ticker = str(lg.get("ticker") or "")
            game = str(lg.get("game") or "")
            is_nba = sport == "nba" or "KXNBA" in ticker
            tip_today = tip is not None and today_start <= tip < today_end
            ticker_today = "26DEC02" in ticker
            if is_nba and (tip_today or ticker_today):
                nba_legs.append({"game": game, "tip": tip.isoformat() if tip else None, "ticker": ticker})
        if nba_legs and is_placed:
            games_hit = sorted({lg["game"] for lg in nba_legs})
            placed_tickets.append({
                "line": i,
                "source": r.get("source"),
                "tag": r.get("tag"),
                "ts_pt": r.get("ts_pt") or r.get("placed_at"),
                "event": ev,
                "games": games_hit,
                "n_nba_legs": len(nba_legs),
            })
            for g in nba_games:
                toks = tokens_for(g)
                if any(t in toks or t.replace("@", "") in {x.replace("@", "") for x in toks} for t in games_hit):
                    per_game[g["matchup"]]["tickets"] += 1

forecast["jsonl_lines"] = n_lines
forecast["jsonl_mtime"] = pt_fmt(mtime_pt(tickets_path))
forecast["placed_on_dec2_nba"] = placed_tickets
forecast["per_game"] = per_game
forecast["total_placed_tickets_dec2_nba"] = len(placed_tickets)
report["forecast"] = forecast

# ---------- disk logger stats ----------
import csv
disk = {}
csv_path = ROOT / "research/data_guardian/disk_headroom_2026-12-01.csv"
rows = []
with csv_path.open() as f:
    reader = csv.DictReader(f)
    for r in reader:
        rows.append(r)
disk["n_rows"] = len(rows)
disk["first"] = rows[0] if rows else None
disk["last"] = rows[-1] if rows else None
avails = []
for r in rows:
    try:
        avails.append((r.get("ts_pt"), int(r["avail_bytes"])))
    except Exception:
        pass
if avails:
    mn = min(avails, key=lambda x: x[1])
    disk["min_avail_gb"] = round(mn[1] / (1024**3), 2)
    disk["min_ts"] = mn[0]
    under = [r for r in avails if r[1] < 8 * 1024**3]
    disk["samples_under_8gb"] = len(under)
    disk["last_under_8gb"] = under[-1][0] if under else None
    disk["last_avail_gb"] = round(avails[-1][1] / (1024**3), 2)
# current df + snap presence (do not touch snaps)
import os, subprocess
df_out = subprocess.check_output(["df", "-B1", "--output=avail,pcent,size,used", "/"], text=True).strip().splitlines()[-1]
parts = df_out.split()
disk["df_avail_bytes"] = int(parts[0])
disk["df_avail_gb"] = round(int(parts[0]) / (1024**3), 2)
disk["df_pcent"] = parts[1]
disk["df_size_gb"] = round(int(parts[2]) / (1024**3), 2)
disk["df_used_gb"] = round(int(parts[3]) / (1024**3), 2)
# named glob only
import glob
snaps = glob.glob(str(ROOT / "data" / "*.box-store-snap-*"))
disk["snaps"] = []
for s in snaps:
    st = Path(s).stat()
    disk["snaps"].append({
        "name": Path(s).name,
        "bytes": st.st_size,
        "gb": round(st.st_size / (1024**3), 2),
        "mtime": pt_fmt(datetime.fromtimestamp(st.st_mtime, tz=PT)),
    })
disk["logger_running"] = False  # filled by caller if needed
report["disk"] = disk

# lineups / odds / pm / game_lines mtimes
report["legacy_mtimes"] = {
    "game_lines.db": pt_fmt(mtime_pt(ROOT / "data/game_lines.db")),
    "odds_hist.db": pt_fmt(mtime_pt(ROOT / "data/odds_hist.db")),
    "pm.db": pt_fmt(mtime_pt(ROOT / "data/pm.db")),
    "lineups.db": pt_fmt(mtime_pt(ROOT / "data/lineups.db")),
    "nfl_week_2026.csv": pt_fmt(mtime_pt(ROOT / "data/raw/nfl_week_2026.csv")),
}

print(json.dumps(report, indent=2, default=str))
OUT.write_text(json.dumps(report, indent=2, default=str))
print("WROTE", OUT, file=__import__("sys").stderr)
