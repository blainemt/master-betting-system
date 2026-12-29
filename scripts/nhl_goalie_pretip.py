#!/usr/bin/env python3
"""Standalone append-only NHL starting-goalie pre-tip logger (CoS-063 / FBQ-346).

Source: DailyFaceoff public page https://www.dailyfaceoff.com/starting-goalies/<YYYY-MM-DD>
(plain HTTP GET, __NEXT_DATA__ JSON, props.pageProps.data[]).

Storage: data/nhl_goalie_pretip.sqlite3, table goalie_pretip_snapshots, INSERT-only
(never UPDATE / REPLACE / DELETE). Independent of the :8787 bulk tick and of
data/lineups.db.

Strict pre-tip gate: a row is inserted only when captured_at < start_utc, unless
--allow-historical-test is passed AND --db points somewhere other than the live DB.

Usage:
  python3 scripts/nhl_goalie_pretip.py --once [--date YYYY-MM-DD]
  python3 scripts/nhl_goalie_pretip.py --loop
  python3 scripts/nhl_goalie_pretip.py --once --db /tmp/t.sqlite3 --date 2026-12-22 --allow-historical-test
"""
import argparse
import datetime as dt
import fcntl
import json
import os
import re
import signal
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB = os.path.join(ROOT, "data", "nhl_goalie_pretip.sqlite3")
LOCK_PATH = os.path.join(ROOT, "data", "nhl_goalie_pretip.lock")
BASE_URL = "https://www.dailyfaceoff.com/starting-goalies/"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")
POLITE_S = 3.0
HTTP_TIMEOUT = 20
PT = ZoneInfo("America/Los_Angeles")
ET = ZoneInfo("America/New_York")

SLEEP_T45 = 120      # inside T-45m
SLEEP_T3H = 600      # T-3h .. T-45m
SLEEP_IDLE = 1800    # nothing within 3h
MAX_BACKOFF = 3600

SCHEMA = """
CREATE TABLE IF NOT EXISTS goalie_pretip_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    captured_at TEXT NOT NULL,
    slate_date TEXT NOT NULL,
    game_id TEXT,
    start_utc TEXT NOT NULL,
    mins_to_tip REAL NOT NULL,
    away_team TEXT,
    home_team TEXT,
    away_goalie TEXT,
    away_status TEXT,
    home_goalie TEXT,
    home_status TEXT,
    source_url TEXT NOT NULL,
    raw_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_gps_slate_start ON goalie_pretip_snapshots (slate_date, start_utc);
CREATE INDEX IF NOT EXISTS idx_gps_captured ON goalie_pretip_snapshots (captured_at);
"""

NEXT_DATA_RE = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
_stop = False


def log(msg):
    now = dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    print(f"[{now}] {msg}", flush=True)


def utcnow():
    return dt.datetime.now(dt.timezone.utc)


def iso_utc(t):
    return t.astimezone(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_utc(s):
    """Parse an ISO-8601 string into a timezone-aware UTC datetime."""
    if not isinstance(s, str) or not s.strip():
        raise ValueError(f"bad timestamp {s!r}")
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    t = dt.datetime.fromisoformat(s)
    if t.tzinfo is None:
        # DFO dateGmt is UTC by definition; treat naive values as UTC.
        t = t.replace(tzinfo=dt.timezone.utc)
    return t.astimezone(dt.timezone.utc)


def open_db(path):
    d = os.path.dirname(os.path.abspath(path))
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
    con = sqlite3.connect(path, timeout=5.0)
    con.execute("PRAGMA busy_timeout=5000")
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    con.commit()
    return con


def fetch(slate_date):
    url = BASE_URL + slate_date
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as r:
        status = r.status
        body = r.read().decode("utf-8", errors="replace")
    if status != 200:
        raise RuntimeError(f"HTTP {status} for {url}")
    m = NEXT_DATA_RE.search(body)
    if not m:
        raise RuntimeError(f"__NEXT_DATA__ missing for {url} (possible block page)")
    data = json.loads(m.group(1))
    pp = (data.get("props") or {}).get("pageProps") or {}
    games = pp.get("data")
    if not isinstance(games, list):
        raise RuntimeError(f"pageProps.data is not a list for {url}")
    return url, [g for g in games if isinstance(g, dict) and "awayTeamAbbreviation" in g]


def slate_dates_for_loop(now_utc):
    """Today + tomorrow in PT and ET slate dates (DFO slate days are ET dates)."""
    out = []
    for tz in (ET, PT):
        today = now_utc.astimezone(tz).date()
        for d in (today, today + dt.timedelta(days=1)):
            s = d.isoformat()
            if s not in out:
                out.append(s)
    return sorted(out)


def game_row(g, slate_date):
    start = parse_utc(g.get("dateGmt"))
    away = g.get("awayTeamAbbreviation")
    home = g.get("homeTeamAbbreviation")
    sd = g.get("date") if isinstance(g.get("date"), str) and g.get("date") else slate_date
    gid = f"{sd}_{away}_{home}"
    return {
        "slate_date": sd,
        "game_id": gid,
        "start": start,
        "start_utc": iso_utc(start),
        "away_team": away,
        "home_team": home,
        "away_goalie": g.get("awayGoalieName"),
        "away_status": g.get("awayNewsStrengthName"),
        "home_goalie": g.get("homeGoalieName"),
        "home_status": g.get("homeNewsStrengthName"),
        "raw_json": json.dumps(g, separators=(",", ":"), sort_keys=True),
    }


def poll(con, dates, allow_hist):
    """Fetch each slate date and append pre-tip rows. Returns (games, inserted, skipped_post_tip, errors)."""
    all_games, inserted, skipped, errors = [], 0, 0, 0
    for i, sd in enumerate(dates):
        if i:
            time.sleep(POLITE_S)
        try:
            url, games = fetch(sd)
        except Exception as e:  # noqa: BLE001 - log and continue with other dates
            errors += 1
            log(f"fetch {sd} failed: {type(e).__name__}: {e}")
            continue
        captured = utcnow()
        cap_iso = iso_utc(captured)
        rows = []
        for g in games:
            try:
                r = game_row(g, sd)
            except Exception as e:  # noqa: BLE001
                log(f"skip unparsable game on {sd}: {type(e).__name__}: {e}")
                continue
            r["mins_to_tip"] = (r["start"] - captured).total_seconds() / 60.0
            all_games.append(r)
            if not (captured < r["start"]) and not allow_hist:
                skipped += 1
                continue
            rows.append((cap_iso, r["slate_date"], r["game_id"], r["start_utc"],
                         round(r["mins_to_tip"], 3), r["away_team"], r["home_team"],
                         r["away_goalie"], r["away_status"], r["home_goalie"], r["home_status"],
                         url, r["raw_json"]))
        if rows:
            con.executemany(
                "INSERT INTO goalie_pretip_snapshots (captured_at, slate_date, game_id, start_utc,"
                " mins_to_tip, away_team, home_team, away_goalie, away_status, home_goalie,"
                " home_status, source_url, raw_json) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
            con.commit()
            inserted += len(rows)
        parsed = []
        for g in games:
            try:
                parsed.append(game_row(g, sd))
            except Exception:  # noqa: BLE001
                pass
        summary = "; ".join(
            f"{r['away_team']}@{r['home_team']} {r['start_utc']} "
            f"{r['away_goalie']}({r['away_status']})/{r['home_goalie']}({r['home_status']})"
            for r in parsed)
        n_skip = sum(1 for r in parsed if not (captured < r["start"])) if not allow_hist else 0
        log(f"slate {sd}: games={len(games)} inserted={len(rows)} "
            f"skipped_post_tip={n_skip}" + (f" | {summary}" if summary else ""))
    return all_games, inserted, skipped, errors


def next_sleep(games, now_utc):
    upcoming = [(g["start"] - now_utc).total_seconds() / 60.0 for g in games
                if g["start"] > now_utc]
    if not upcoming:
        return SLEEP_IDLE, None
    m = min(upcoming)
    if m <= 45:
        return SLEEP_T45, m
    if m <= 180:
        # don't oversleep past the T-45m boundary
        return min(SLEEP_T3H, max(30, int((m - 45) * 60))), m
    # don't oversleep past the T-3h boundary
    return min(SLEEP_IDLE, max(60, int((m - 180) * 60))), m


def _handle_stop(signum, frame):  # noqa: ARG001
    global _stop
    _stop = True


def acquire_lock():
    fd = os.open(LOCK_PATH, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    os.ftruncate(fd, 0)
    os.write(fd, f"{os.getpid()}\n".encode())
    return fd


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=DEFAULT_DB)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="poll once and exit (default)")
    mode.add_argument("--loop", action="store_true", help="run the smart polling loop")
    ap.add_argument("--date", help="slate date YYYY-MM-DD (default: today+tomorrow ET/PT)")
    ap.add_argument("--allow-historical-test", action="store_true",
                    help="allow inserting post-tip rows; refused for the live DB")
    a = ap.parse_args()

    if a.date:
        dt.date.fromisoformat(a.date)
    live = os.path.realpath(a.db) == os.path.realpath(DEFAULT_DB)
    if a.allow_historical_test and live:
        log("refusing --allow-historical-test on the live DB " + DEFAULT_DB)
        return 2

    if a.loop:
        lock_fd = acquire_lock()
        if lock_fd is None:
            log(f"another nhl_goalie_pretip loop holds {LOCK_PATH}; exiting")
            return 0
        signal.signal(signal.SIGTERM, _handle_stop)
        signal.signal(signal.SIGINT, _handle_stop)
        log(f"loop start pid={os.getpid()} db={a.db}")
        con = open_db(a.db)
        fails = 0
        while not _stop:
            dates = [a.date] if a.date else slate_dates_for_loop(utcnow())
            try:
                games, ins, skipped, errors = poll(con, dates, False)
            except sqlite3.Error as e:
                log(f"db error: {e}")
                games, ins, skipped, errors = [], 0, 0, 1
            if errors and errors >= len(dates):
                fails += 1
                nap = min(MAX_BACKOFF, SLEEP_T3H * (2 ** (fails - 1)))
                m = None
            else:
                fails = 0
                nap, m = next_sleep(games, utcnow())
            log(f"tick done dates={dates} inserted={ins} skipped_post_tip={skipped} errors={errors} "
                f"min_mins_to_tip={'none' if m is None else round(m, 1)} next_sleep={nap}s")
            end = time.time() + nap
            while not _stop and time.time() < end:
                time.sleep(min(5, max(0.1, end - time.time())))
        log("loop stop")
        con.close()
        return 0

    dates = [a.date] if a.date else slate_dates_for_loop(utcnow())
    con = open_db(a.db)
    games, ins, skipped, errors = poll(con, dates, a.allow_historical_test)
    n = con.execute("SELECT COUNT(*) FROM goalie_pretip_snapshots").fetchone()[0]
    log(f"once done dates={dates} parsed={len(games)} inserted={ins} skipped_post_tip={skipped} "
        f"errors={errors} total_rows={n}")
    for r in games:
        log(f"  {r['slate_date']} {r['game_id']} start={r['start_utc']} mins_to_tip={r['mins_to_tip']:.1f} "
            f"away={r['away_goalie']} [{r['away_status']}] home={r['home_goalie']} [{r['home_status']}]")
    con.close()
    return 1 if errors and errors >= len(dates) else 0


if __name__ == "__main__":
    sys.exit(main())
