#!/usr/bin/env python3
"""Resumable, checkpointed, credit-budgeted historical odds harvester for The Odds API v4.

Writes an isolated dataset under data/odds_api_historical/ (never touches master.db,
odds_hist.db, game_lines.db, snapshots.db or pm.db).

Layout (DuckDB-ready, zstd parquet):
  events/sport=<sport>/events.parquet                  one row per discovered event
  game_snapshots/sport=<sport>/snap_<ts>.parquet       featured h2h/spreads/totals, all books (us+eu incl. Pinnacle)
  event_odds/sport=<sport>/kind=<close|open>/<YYYY-MM>.parquet  props + alternate ladders per event
  targets/sport=<sport>/game_snapshot_targets.parquet  which snapshot serves open / t24 / t60 / close per event
  checkpoint.sqlite                                    every request (status, cost, remaining) -> resume without re-paying
  manifest.json                                        progress summary

Credit model (verified live 2026-12-26):
  historical events listing = 1 (0 if empty)
  historical sport odds     = 10 x markets x regions
  historical event odds     = 10 x unique markets RETURNED x regions (missing markets are free)
The API key is read from $ODDS_API_KEY and is never logged or written.
"""
import argparse, datetime as dt, fcntl, hashlib, json, os, random, sqlite3, sys, time
import urllib.error, urllib.parse, urllib.request
from collections import defaultdict

import pyarrow as pa
import pyarrow.parquet as pq

BASE = "https://api.the-odds-api.com"
ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "data", "odds_api_historical")
HERE = os.path.dirname(os.path.abspath(__file__))
UTC = dt.timezone.utc

SPORTS = {
    "nba": "basketball_nba",
    "nfl": "americanfootball_nfl",
    "nhl": "icehockey_nhl",
    "ncaab": "basketball_ncaab",
    "ncaaf": "americanfootball_ncaaf",
    "mlb": "baseball_mlb",
}
FOOTBALL = {"nfl", "ncaaf"}

# Season windows (inclusive commence dates, UTC) for multi-season phases.
SEASONS = {
    "nba":   [("2024-10-20", "2025-06-25"), ("2025-10-20", "2026-06-25"), ("2026-10-19", "2026-12-14")],
    "nhl":   [("2024-10-01", "2025-06-30"), ("2025-10-01", "2026-06-30"), ("2026-09-25", "2026-12-14")],
    "nfl":   [("2024-09-01", "2025-02-15"), ("2025-09-01", "2026-02-15"), ("2026-09-01", "2026-12-14")],
    "ncaab": [("2024-11-01", "2025-04-10"), ("2025-11-01", "2026-04-10"), ("2026-11-01", "2026-12-14")],
    "ncaaf": [("2024-08-20", "2025-01-25"), ("2025-08-20", "2026-01-25"), ("2026-08-20", "2026-12-14")],
    "mlb":   [("2024-03-15", "2024-11-05"), ("2025-03-15", "2025-11-05"), ("2026-03-15", "2026-11-05")],
}
PHASE1 = ("2026-12-15", "2026-12-26")  # Pacific slate days; converted to UTC in run_phase1

PROPS_CLOSE = {
    "nba": ["player_points", "player_rebounds", "player_assists", "player_threes",
            "player_points_alternate", "player_rebounds_alternate", "player_assists_alternate",
            "player_threes_alternate", "alternate_spreads", "alternate_totals"],
    "nfl": ["player_pass_yds", "player_rush_yds", "player_reception_yds", "player_receptions",
            "player_pass_tds", "player_anytime_td", "player_pass_yds_alternate",
            "player_rush_yds_alternate", "player_reception_yds_alternate", "player_receptions_alternate",
            "alternate_spreads", "alternate_totals"],
    "nhl": ["player_shots_on_goal", "player_points", "player_goals", "player_assists",
            "player_shots_on_goal_alternate", "alternate_spreads", "alternate_totals"],
    "mlb": ["batter_hits", "batter_total_bases", "batter_home_runs", "batter_rbis", "batter_runs_scored",
            "pitcher_strikeouts", "pitcher_outs", "pitcher_hits_allowed", "alternate_spreads", "alternate_totals"],
    "ncaab": ["player_points", "player_rebounds", "player_assists", "alternate_spreads", "alternate_totals"],
    "ncaaf": ["player_pass_yds", "player_rush_yds", "player_reception_yds", "alternate_spreads", "alternate_totals"],
}
PROPS_OPEN = {  # lighter opening set: main props + alt game ladders
    "nba": ["player_points", "player_rebounds", "player_assists", "player_threes", "alternate_spreads", "alternate_totals"],
    "nfl": ["player_pass_yds", "player_rush_yds", "player_reception_yds", "player_receptions", "alternate_spreads", "alternate_totals"],
    "nhl": ["player_shots_on_goal", "player_points", "alternate_spreads", "alternate_totals"],
    "mlb": ["batter_hits", "batter_total_bases", "pitcher_strikeouts", "alternate_spreads", "alternate_totals"],
    "ncaab": ["alternate_spreads", "alternate_totals"],
    "ncaaf": ["alternate_spreads", "alternate_totals"],
}
PHASE3_SEASONS = {  # prop ladders: most recent full/current season per sport (Kalshi overlap)
    "nba": [("2025-10-20", "2026-06-25"), ("2026-10-19", "2026-12-14")],
    "nhl": [("2025-10-01", "2026-06-30"), ("2026-09-25", "2026-12-14")],
    "nfl": [("2025-09-01", "2026-02-15"), ("2026-09-01", "2026-12-14")],
    "mlb": [("2026-03-15", "2026-11-05")],
    "ncaab": [], "ncaaf": [],
}


def now_utc():
    return dt.datetime.now(UTC)


def iso(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(UTC)


def day_range(a, b):
    d = dt.date.fromisoformat(a)
    e = dt.date.fromisoformat(b)
    while d <= e:
        yield d
        d += dt.timedelta(days=1)


def log(msg):
    print(f"{dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} PT {msg}", flush=True)


class BudgetStop(Exception):
    pass


class Harvester:
    def __init__(self, args):
        self.args = args
        self.key = os.environ.get("ODDS_API_KEY")
        if not self.key:
            sys.exit("ODDS_API_KEY not set")
        os.makedirs(OUT, exist_ok=True)
        self.db = sqlite3.connect(os.path.join(OUT, "checkpoint.sqlite"), timeout=60)
        self.db.execute("""CREATE TABLE IF NOT EXISTS requests(
            req_key TEXT PRIMARY KEY, phase TEXT, sport TEXT, kind TEXT, path TEXT, params TEXT,
            status INTEGER, cost INTEGER, remaining INTEGER, used INTEGER, snapshot_ts TEXT,
            rows INTEGER, fetched_at TEXT, note TEXT)""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS events(
            sport TEXT, event_id TEXT, commence_time TEXT, home TEXT, away TEXT,
            PRIMARY KEY(sport, event_id))""")
        self.db.commit()
        self.remaining = None
        self.spent_run = 0
        self.last_call = 0.0
        self.buffers = defaultdict(list)   # (sport, kind, month) -> rows
        self.buffer_keys = defaultdict(list)
        r = self.db.execute("SELECT remaining FROM requests WHERE remaining IS NOT NULL ORDER BY fetched_at DESC LIMIT 1").fetchone()
        if r:
            self.remaining = r[0]

    # ---------------- budget ----------------
    def phase_spent(self, phase):
        r = self.db.execute("SELECT COALESCE(SUM(cost),0) FROM requests WHERE phase=?", (phase,)).fetchone()
        return r[0] or 0

    def total_spent(self):
        r = self.db.execute("SELECT COALESCE(SUM(cost),0) FROM requests").fetchone()
        return r[0] or 0

    def check_budget(self, phase, worst):
        if self.total_spent() + worst > self.args.max_spend:
            raise BudgetStop(f"total budget {self.args.max_spend} reached")
        cap = self.args.phase_cap.get(phase)
        if cap is not None and self.phase_spent(phase) + worst > cap:
            raise BudgetStop(f"phase {phase} cap {cap} reached")
        if self.remaining is not None and self.remaining - worst < self.args.floor:
            raise BudgetStop(f"remaining floor {self.args.floor} would be breached (remaining {self.remaining})")

    # ---------------- http ----------------
    def get(self, phase, sport, kind, path, params, worst):
        canon = urllib.parse.urlencode(sorted(params.items()))
        req_key = hashlib.sha1(f"{path}?{canon}".encode()).hexdigest()
        row = self.db.execute("SELECT status, snapshot_ts FROM requests WHERE req_key=?", (req_key,)).fetchone()
        if row and row[0] in (200, 404, 422):
            return req_key, row[0], None, True  # cached; caller reloads parquet if needed
        self.check_budget(phase, worst)
        q = dict(params)
        q["apiKey"] = self.key
        url = f"{BASE}{path}?{urllib.parse.urlencode(q)}"
        delay = 2.0
        for attempt in range(8):
            gap = time.time() - self.last_call
            if gap < self.args.min_interval:
                time.sleep(self.args.min_interval - gap)
            self.last_call = time.time()
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "mb-odds-backfill/1.0"})
                with urllib.request.urlopen(req, timeout=90) as resp:
                    body = resp.read()
                    hdr = resp.headers
                    status = resp.status
            except urllib.error.HTTPError as e:
                body = e.read()
                hdr = e.headers
                status = e.code
            except Exception as e:  # network
                log(f"network error {type(e).__name__} on {path}; backoff {delay:.0f}s")
                time.sleep(delay + random.random())
                delay = min(delay * 2, 120)
                continue
            cost = _int(hdr.get("x-requests-last"))
            rem = _int(hdr.get("x-requests-remaining"))
            used = _int(hdr.get("x-requests-used"))
            if rem is not None:
                self.remaining = rem
            if status == 429 or status >= 500:
                ra = hdr.get("Retry-After")
                wait = float(ra) if ra and ra.replace(".", "").isdigit() else delay
                log(f"HTTP {status} on {path}; backoff {wait:.0f}s")
                time.sleep(wait + random.random())
                delay = min(delay * 2, 180)
                continue
            if status in (401, 403):
                self._record(req_key, phase, sport, kind, path, canon, status, cost or 0, rem, used, None, 0, "auth error")
                raise BudgetStop(f"auth error HTTP {status}; stopping")
            data = None
            if status == 200:
                try:
                    data = json.loads(body)
                except Exception:
                    status = -1
            snap = data.get("timestamp") if isinstance(data, dict) else None
            note = None if status == 200 else body[:200].decode("utf-8", "replace").replace(self.key, "***")
            self._record(req_key, phase, sport, kind, path, canon, status, cost or 0, rem, used, snap, 0, note)
            self.spent_run += cost or 0
            return req_key, status, data, False
        self._record(req_key, phase, sport, kind, path, canon, -2, 0, self.remaining, None, None, 0, "retries exhausted")
        return req_key, -2, None, False

    def _record(self, req_key, phase, sport, kind, path, canon, status, cost, rem, used, snap, rows, note):
        self.db.execute("""INSERT OR REPLACE INTO requests
            (req_key,phase,sport,kind,path,params,status,cost,remaining,used,snapshot_ts,rows,fetched_at,note)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (req_key, phase, sport, kind, path, canon, status, cost, rem, used, snap, rows, iso(now_utc()), note))
        self.db.commit()

    def set_rows(self, req_key, n):
        self.db.execute("UPDATE requests SET rows=? WHERE req_key=?", (n, req_key))

    # ---------------- discovery ----------------
    def discover(self, phase, sport, start, end, pt=False):
        self.pt_windows = getattr(self, "pt_windows", set())
        if pt:
            self.pt_windows.add((sport, start, end))
        skey = SPORTS[sport]
        new = 0
        for d in day_range((dt.date.fromisoformat(start) - dt.timedelta(days=1)).isoformat(), end):
            for hh in ("06:00:00", "18:00:00"):
                date = f"{d.isoformat()}T{hh}Z"
                params = {"date": date, "commenceTimeFrom": f"{start}T00:00:00Z",
                          "commenceTimeTo": f"{(dt.date.fromisoformat(end) + dt.timedelta(days=1)).isoformat()}T12:00:00Z"}
                rk, st, data, cached = self.get(phase, sport, "events", f"/v4/historical/sports/{skey}/events", params, 1)
                if cached or st != 200 or not data:
                    continue
                for e in data.get("data", []):
                    cur = self.db.execute("SELECT commence_time FROM events WHERE sport=? AND event_id=?", (sport, e["id"])).fetchone()
                    if cur is None:
                        new += 1
                    self.db.execute("INSERT OR REPLACE INTO events VALUES (?,?,?,?,?)",
                                    (sport, e["id"], e["commence_time"], e.get("home_team"), e.get("away_team")))
                self.db.commit()
        self.write_events(sport)
        n = self.db.execute("SELECT COUNT(*) FROM events WHERE sport=? AND commence_time>=? AND commence_time<?",
                            (sport, f"{start}T00:00:00Z", f"{(dt.date.fromisoformat(end) + dt.timedelta(days=1)).isoformat()}T12:00:00Z")).fetchone()[0]
        log(f"[{phase}] {sport} discovery {start}..{end}: {n} events in window ({new} new)")
        return n

    def events_in(self, sport, start, end):
        if (sport, start, end) in getattr(self, "pt_windows", set()):
            from zoneinfo import ZoneInfo
            tz = ZoneInfo("America/Los_Angeles")
            lo_d = dt.datetime.fromisoformat(start).replace(tzinfo=tz)
            hi_d = (dt.datetime.fromisoformat(end) + dt.timedelta(days=1)).replace(tzinfo=tz)
            lo, hi = iso(lo_d), iso(hi_d)
        else:
            lo = f"{start}T00:00:00Z"
            hi = f"{(dt.date.fromisoformat(end) + dt.timedelta(days=1)).isoformat()}T12:00:00Z"
        rows = self.db.execute("SELECT event_id, commence_time, home, away FROM events WHERE sport=? AND commence_time>=? AND commence_time<? ORDER BY commence_time",
                               (sport, lo, hi)).fetchall()
        # drop events that have not started yet (close not observable); they are picked up on a later run
        cutoff = now_utc() - dt.timedelta(minutes=10)
        return [r for r in rows if parse_ts(r[1]) <= cutoff]

    def write_events(self, sport):
        rows = self.db.execute("SELECT event_id, commence_time, home, away FROM events WHERE sport=?", (sport,)).fetchall()
        d = os.path.join(OUT, "events", f"sport={sport}")
        os.makedirs(d, exist_ok=True)
        t = pa.table({"sport": [sport] * len(rows), "event_id": [r[0] for r in rows], "commence_time": [r[1] for r in rows],
                      "home_team": [r[2] for r in rows], "away_team": [r[3] for r in rows]})
        _write_parquet(t, os.path.join(d, "events.parquet"))

    # ---------------- featured game snapshots ----------------
    def game_snapshots(self, phase, sport, start, end, roles):
        skey = SPORTS[sport]
        evs = self.events_in(sport, start, end)
        if not evs:
            return
        open_h = 96 if sport in FOOTBALL else 24
        targets = defaultdict(list)  # requested date -> [(event_id, role)]
        for eid, ct, _, _ in evs:
            c = parse_ts(ct)
            want = {"open": c - dt.timedelta(hours=open_h), "t24": c - dt.timedelta(hours=24),
                    "t60": c - dt.timedelta(minutes=60), "close": c - dt.timedelta(seconds=60)}
            for role in roles:
                targets[iso(want[role])].append((eid, role, ct))
        markets = "h2h,spreads,totals"
        regions = self.args.game_regions
        worst = 10 * 3 * len(regions.split(","))
        done = 0
        calls = 0
        target_rows = []
        for date in sorted(targets):
            rk, st, data, cached = self.get(phase, sport, "game_snapshot", f"/v4/historical/sports/{skey}/odds",
                                            {"regions": regions, "markets": markets, "date": date,
                                             "oddsFormat": "american", "dateFormat": "iso"}, worst)
            if cached:
                snap = self.db.execute("SELECT snapshot_ts FROM requests WHERE req_key=?", (rk,)).fetchone()[0]
                fp = os.path.join(OUT, "game_snapshots", f"sport={sport}", f"snap_{(snap or '').replace(':', '').replace('-', '')}.parquet")
                if snap and not os.path.exists(fp):
                    self.db.execute("DELETE FROM requests WHERE req_key=?", (rk,))
                    self.db.commit()
                    rk, st, data, cached = self.get(phase, sport, "game_snapshot", f"/v4/historical/sports/{skey}/odds",
                                                    {"regions": regions, "markets": markets, "date": date,
                                                     "oddsFormat": "american", "dateFormat": "iso"}, worst)
                    cached = False
            if not cached:
                calls += 1
                snap = data.get("timestamp") if data else None
                if st == 200 and data:
                    n = self.write_game_snapshot(sport, phase, date, data)
                    self.set_rows(rk, n)
                    self.db.commit()
            for eid, role, ct in targets[date]:
                target_rows.append((sport, eid, ct, role, date, snap))
            done += 1
        self.write_targets(sport, target_rows)
        log(f"[{phase}] {sport} game snapshots {start}..{end}: {len(targets)} unique snapshot times, {calls} new calls, {len(evs)} events")

    def write_game_snapshot(self, sport, phase, requested, data):
        snap = data.get("timestamp")
        rows = []
        for e in data.get("data", []):
            for b in e.get("bookmakers", []):
                for m in b.get("markets", []):
                    for o in m.get("outcomes", []):
                        rows.append((sport, phase, snap, requested, e["id"], e["commence_time"], e.get("home_team"),
                                     e.get("away_team"), b["key"], b.get("last_update"), m["key"], m.get("last_update"),
                                     o.get("name"), o.get("description"), _f(o.get("point")), _f(o.get("price"))))
        if not rows or not snap:
            return 0
        d = os.path.join(OUT, "game_snapshots", f"sport={sport}")
        os.makedirs(d, exist_ok=True)
        cols = ["sport", "phase", "snapshot_ts", "requested_date", "event_id", "commence_time", "home_team", "away_team",
                "bookmaker", "book_last_update", "market", "market_last_update", "outcome", "description", "point", "price"]
        t = pa.table({c: [r[i] for r in rows] for i, c in enumerate(cols)})
        _write_parquet(t, os.path.join(d, f"snap_{snap.replace(':', '').replace('-', '')}.parquet"))
        return len(rows)

    def write_targets(self, sport, rows):
        d = os.path.join(OUT, "targets", f"sport={sport}")
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, "game_snapshot_targets.parquet")
        cols = ["sport", "event_id", "commence_time", "role", "requested_date", "snapshot_ts"]
        new = {c: [r[i] for r in rows] for i, c in enumerate(cols)}
        if os.path.exists(path):
            old = pq.read_table(path).to_pydict()
            merged = {}
            for i in range(len(old["event_id"])):
                merged[(old["event_id"][i], old["role"][i])] = tuple(old[c][i] for c in cols)
            for r in rows:
                merged[(r[1], r[3])] = tuple(r)
            vals = list(merged.values())
            new = {c: [v[i] for v in vals] for i, c in enumerate(cols)}
        _write_parquet(pa.table(new), path)

    # ---------------- event odds (props / alternates) ----------------
    def event_odds(self, phase, sport, start, end, kind, markets):
        skey = SPORTS[sport]
        evs = self.events_in(sport, start, end)
        open_h = 96 if sport in FOOTBALL else 24
        worst = 10 * len(markets)
        calls = 0
        rows_total = 0
        d = os.path.join(OUT, "event_odds", f"sport={sport}", f"kind={kind}")
        os.makedirs(d, exist_ok=True)
        for eid, ct, home, away in evs:
            c = parse_ts(ct)
            tgt = c - dt.timedelta(seconds=60) if kind.startswith("close") else c - dt.timedelta(hours=open_h)
            if tgt > now_utc():
                continue
            fpath = os.path.join(d, f"{eid}.parquet")
            if os.path.exists(fpath):
                continue
            path = f"/v4/historical/sports/{skey}/events/{eid}/odds"
            # Opening props are often not listed 24h out (event-odds returns 404 EVENT_NOT_FOUND, cost 0),
            # so walk forward toward tip until the event exists.
            if kind.startswith("close"):
                candidates = [tgt]
            else:
                candidates = [tgt] + [c - dt.timedelta(hours=h) for h in (12, 8, 6, 3, 1)]
                candidates = [t for i, t in enumerate(candidates) if t < c and t <= now_utc() and t not in candidates[:i]]
            rows, st, used_tgt, failed = [], None, tgt, False
            best_rows, best_tgt = [], None
            wants_props = any(m.startswith(("player_", "batter_", "pitcher_")) for m in markets)
            for t in candidates:
                params = {"regions": "us", "markets": ",".join(markets), "date": iso(t), "oddsFormat": "american", "dateFormat": "iso"}
                rk, st, data, cached = self.get(phase, sport, f"event_{kind}", path, params, worst)
                if cached:
                    self.db.execute("DELETE FROM requests WHERE req_key=?", (rk,))
                    self.db.commit()
                    rk, st, data, cached = self.get(phase, sport, f"event_{kind}", path, params, worst)
                calls += 1
                used_tgt = t
                if st not in (200, 404, 422):
                    failed = True
                    break
                rows = self.flatten_event(sport, phase, kind, iso(t), data) if (st == 200 and data and data.get("data")) else []
                if rows and (kind.startswith("close") or not wants_props
                             or any((r[11] or "").startswith(("player_", "batter_", "pitcher_")) for r in rows)):
                    break
                if rows and not best_rows:
                    best_rows, best_tgt = rows, t
            if not rows and best_rows:
                rows, used_tgt = best_rows, best_tgt
            if failed:
                continue
            self.write_event_file(rows, fpath, sport, phase, kind, eid, ct, home, away, iso(used_tgt))
            self.set_rows(rk, len(rows))
            self.db.commit()
            rows_total += len(rows)
        log(f"[{phase}] {sport} event odds {kind} {start}..{end}: {len(evs)} events, {calls} calls, {rows_total} new rows")

    def write_event_file(self, rows, fpath, sport, phase, kind, eid, ct, home, away, requested):
        cols = ["sport", "phase", "kind", "snapshot_ts", "requested_date", "event_id", "commence_time", "home_team",
                "away_team", "bookmaker", "book_last_update", "market", "market_last_update", "outcome", "player",
                "point", "price"]
        if not rows:
            rows = [(sport, phase, kind, None, requested, eid, ct, home, away, None, None, None, None, None, None, None, None)]
        t = pa.table({c: [r[i] for r in rows] for i, c in enumerate(cols)})
        _write_parquet(t, fpath)

    def flatten_event(self, sport, phase, kind, requested, data):
        snap = data.get("timestamp")
        e = data["data"]
        rows = []
        for b in e.get("bookmakers", []):
            for m in b.get("markets", []):
                for o in m.get("outcomes", []):
                    rows.append((sport, phase, kind, snap, requested, e["id"], e["commence_time"], e.get("home_team"),
                                 e.get("away_team"), b["key"], b.get("last_update"), m["key"], m.get("last_update"),
                                 o.get("name"), o.get("description"), _f(o.get("point")), _f(o.get("price"))))
        return rows

    def flush_all(self):
        for key in list(self.buffers):
            self.flush(key)

    # ---------------- manifest ----------------
    def manifest(self, status):
        m = {"updated_at_pt": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "status": status,
             "credits_spent_by_harvester": self.total_spent(), "credits_remaining_api": self.remaining,
             "max_spend": self.args.max_spend, "floor": self.args.floor, "phases": {}}
        for ph, n, cost, rows in self.db.execute("SELECT phase, COUNT(*), COALESCE(SUM(cost),0), COALESCE(SUM(CASE WHEN rows>0 THEN rows END),0) FROM requests GROUP BY phase"):
            m["phases"][ph] = {"requests": n, "credits": cost, "rows": rows}
        by = {}
        for ph, sport, kind, n, cost in self.db.execute("SELECT phase, sport, kind, COUNT(*), COALESCE(SUM(cost),0) FROM requests GROUP BY 1,2,3"):
            by.setdefault(ph, {}).setdefault(sport, {})[kind] = {"requests": n, "credits": cost}
        m["by_phase_sport_kind"] = by
        errs = self.db.execute("SELECT COUNT(*) FROM requests WHERE status NOT IN (200,404,422)").fetchone()[0]
        m["failed_requests_retryable"] = errs
        _atomic_json(os.path.join(OUT, "manifest.json"), m)
        return m


def _int(x):
    try:
        return int(float(x))
    except Exception:
        return None


def _f(x):
    try:
        return float(x) if x is not None else None
    except Exception:
        return None


def _write_parquet(t, path):
    tmp = path + ".tmp"
    pq.write_table(t, tmp, compression="zstd", compression_level=6)
    os.replace(tmp, path)


def _atomic_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=2)
    os.replace(tmp, path)


def run_phase1(h, sports):
    a, b = PHASE1
    if h.args.p1_start:
        a = h.args.p1_start
    if h.args.p1_end:
        b = h.args.p1_end
    for s in sports:
        if s == "mlb":
            continue
        h.discover("phase1", s, a, b, pt=True)
        h.game_snapshots("phase1", s, a, b, ["open", "t60", "close"])
        h.event_odds("phase1", s, a, b, "close", PROPS_CLOSE[s])
        if s in ("nba", "nfl", "nhl"):
            h.event_odds("phase1", s, a, b, "open", PROPS_OPEN[s])
        h.manifest("running")


def run_phase2(h, sports):
    for s in sports:
        for a, b in SEASONS[s]:
            h.discover("phase2", s, a, b)
            roles = ["open", "t60", "close"] if s in FOOTBALL else ["open", "close"]
            h.game_snapshots("phase2", s, a, b, roles)
            # alternate spread/total ladders at close (cheap: 2 markets)
            h.event_odds("phase2", s, a, b, "close_alts", ["alternate_spreads", "alternate_totals"])
            h.manifest("running")


def run_phase3(h, sports):
    order = [s for s in ["nba", "nfl", "nhl", "mlb", "ncaab", "ncaaf"] if s in sports]
    for s in order:
        for a, b in PHASE3_SEASONS[s]:
            h.discover("phase3", s, a, b)
            h.event_odds("phase3", s, a, b, "close", PROPS_CLOSE[s])
            h.manifest("running")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--phases", default="1,2,3")
    p.add_argument("--sports", default="ncaaf,ncaab,nhl,nba,nfl,mlb")  # GB-199 Dec 29: gap sports first
    p.add_argument("--max-spend", type=int, default=2_400_000, help="ceiling on credits spent by this harvester (all runs)")
    p.add_argument("--phase-caps", default="phase1=250000,phase2=1900000,phase3=1150000")  # GB-199: phase2 cap raised to finish NCAAF + NCAAB gaps; max-spend 2400000 and floor 1500000 unchanged
    p.add_argument("--floor", type=int, default=1_500_000, help="stop if API remaining would drop below this")
    p.add_argument("--game-regions", default="us,eu")
    p.add_argument("--min-interval", type=float, default=0.25)
    p.add_argument("--p1-start")
    p.add_argument("--p1-end")
    args = p.parse_args()
    args.phase_cap = {}
    for kv in filter(None, args.phase_caps.split(",")):
        k, v = kv.split("=")
        args.phase_cap[k.strip()] = int(v)
    os.makedirs(OUT, exist_ok=True)
    lockf = open(os.path.join(OUT, "harvest.lock"), "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("another harvester holds the lock")
    h = Harvester(args)
    sports = [s.strip() for s in args.sports.split(",") if s.strip()]
    phases = [x.strip() for x in args.phases.split(",")]
    log(f"start phases={phases} sports={sports} max_spend={args.max_spend} floor={args.floor} spent_so_far={h.total_spent()} remaining={h.remaining}")
    status = "complete"
    try:
        if "1" in phases:
            run_phase1(h, sports)
        if "2" in phases:
            run_phase2(h, sports)
        if "3" in phases:
            run_phase3(h, sports)
    except BudgetStop as e:
        status = f"stopped: {e}"
        log(status)
    except KeyboardInterrupt:
        status = "interrupted"
    except Exception as e:
        status = f"error: {type(e).__name__}: {e}"
        log(status)
        raise
    finally:
        h.flush_all()
        m = h.manifest(status)
        log(f"end status={status} spent_total={m['credits_spent_by_harvester']} remaining={m['credits_remaining_api']}")


if __name__ == "__main__":
    main()
