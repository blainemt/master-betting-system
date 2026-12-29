"""Offline data fetch (stdlib). NHL boxscores (api-web.nhle.com) and NBA ESPN box scores. Cached on disk; safe to rerun."""
import json, os, sys, urllib.error, urllib.request, concurrent.futures as cf
from datetime import date, timedelta
RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "raw")
def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "master-betting-research/0.1"})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())
def nhl_one(gid):
    fp = os.path.join(RAW, "nhl_box", f"{gid}.json")
    if os.path.exists(fp): return "cached"
    try: d = get(f"https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore")
    except Exception as e: return f"err {e}"
    if d.get("gameState") not in ("OFF", "FINAL"): return "notfinal"
    json.dump({k: d[k] for k in ("id", "gameDate", "startTimeUTC", "awayTeam", "homeTeam", "playerByGameStats", "gameState")}, open(fp, "w"))
    return "ok"
def nhl():
    gids = [f"{s}02{n:04d}" for s in (2024, 2025) for n in range(1, 1313)] + [f"202602{n:04d}" for n in range(1, 400)]
    with cf.ThreadPoolExecutor(6) as ex: res = list(ex.map(nhl_one, gids))
    print("nhl", {r: res.count(r) for r in set(res)})
    names = {}
    teams = ["ANA","BOS","BUF","CAR","CBJ","CGY","CHI","COL","DAL","DET","EDM","FLA","LAK","MIN","MTL","NJD","NSH","NYI","NYR","OTT","PHI","PIT","SEA","SJS","STL","TBL","TOR","UTA","VAN","VGK","WPG","WSH"]
    for t in teams:
        try:
            r = get(f"https://api-web.nhle.com/v1/roster/{t}/current")
            for grp in ("forwards", "defensemen", "goalies"):
                for p in r.get(grp, []): names[p["id"]] = f'{p["firstName"]["default"]} {p["lastName"]["default"]}'
        except Exception as e: print("roster", t, e)
    json.dump(names, open(os.path.join(RAW, "nhl_names.json"), "w")); print("names", len(names))
def nba_day(d):
    try: sb = get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={d:%Y%m%d}")
    except Exception: return []
    return [(e["id"], e["date"]) for e in sb.get("events", []) if e["competitions"][0]["status"]["type"]["completed"] and e.get("season", {}).get("type") in (2, None)]
def nba_one(arg):
    gid, dt = arg; fp = os.path.join(RAW, "nba_box", f"{gid}.json")
    if os.path.exists(fp): return "cached"
    try: d = get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={gid}")
    except Exception as e: return f"err"
    json.dump({"id": gid, "date": dt, "players": d.get("boxscore", {}).get("players", [])}, open(fp, "w")); return "ok"
def nba():
    days = []; d = date(2025, 10, 21)
    while d <= date.today(): days.append(d); d += timedelta(days=1)
    with cf.ThreadPoolExecutor(6) as ex: games = [g for gs in ex.map(nba_day, days) for g in gs]
    print("nba games", len(games))
    with cf.ThreadPoolExecutor(6) as ex: res = list(ex.map(nba_one, games))
    print("nba", {r: res.count(r) for r in set(res)})
if __name__ == "__main__":
    for w in sys.argv[1:]: globals()[w]()


# --- NFL csv pulls used by app.update_data() (GitHub release / nflverse) ---
import csv as _csv
import io as _io
import time as _time

NFL_FETCH_UA = "master-betting-nfl-collect/1.0"
NFL_FETCH_ATTEMPTS = 3
NFL_GAMES_URL = "https://github.com/nflverse/nfldata/raw/master/data/games.csv"


def nfl_week_url(year=None):
    year = int(year or date.today().year)
    return (
        f"https://github.com/nflverse/nflverse-data/releases/download/"
        f"stats_player/stats_player_week_{year}.csv"
    )


def nfl_csv_sources(year=None):
    year = int(year or date.today().year)
    return (
        (f"nfl_week_{year}.csv", nfl_week_url(year)),
        ("nfl_games.csv", NFL_GAMES_URL),
    )


def csv_body_is_valid(raw, min_bytes=0):
    """Require HTTP-payload that parses as a real CSV (header + at least one row)."""
    if raw is None or len(raw) < int(min_bytes):
        return False
    head = raw[:256].lstrip().lower()
    if head.startswith(b"<!doctype") or head.startswith(b"<html") or head.startswith(b"{") or b"jwt:" in head:
        return False
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return False
    try:
        reader = _csv.reader(_io.StringIO(text))
        header = next(reader, None)
        row = next(reader, None)
    except _csv.Error:
        return False
    return bool(header and len(header) >= 2 and row is not None)


def fetch_url_bytes(url, user_agent=NFL_FETCH_UA, attempts=NFL_FETCH_ATTEMPTS, timeout=60, sleeper=_time.sleep):
    """GET url with User-Agent, follow redirects, require HTTP 200, retry with backoff.

    A non-200 (including GitHub release 618 jwt:expired) is retried and never
    returned as a successful body.
    """
    last_error = None
    req = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept": "*/*"})
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = getattr(resp, "status", None) or resp.getcode()
                if int(status) != 200:
                    raise urllib.error.HTTPError(url, int(status), f"{status} for {url}", resp.headers, resp)
                raw = resp.read()
            return raw
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt == attempts - 1:
                raise
            sleeper(2 ** attempt)
    raise last_error


def replace_file_atomically(path, raw):
    path = os.fspath(path)
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(raw)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)
    return path


def fetch_csv_if_valid(url, dest, min_bytes=10000, user_agent=NFL_FETCH_UA,
                       attempts=NFL_FETCH_ATTEMPTS, timeout=60, opener=None, sleeper=_time.sleep):
    """Download a CSV and replace dest only after HTTP 200 + a valid parse.

    Failed fetches leave any existing dest untouched. `opener` is an optional
    test hook with the same signature as fetch_url_bytes.
    """
    get = opener or fetch_url_bytes
    raw = get(url, user_agent=user_agent, attempts=attempts, timeout=timeout, sleeper=sleeper)
    if not csv_body_is_valid(raw, min_bytes=min_bytes):
        raise ValueError(f"unexpected CSV body for {url} ({0 if raw is None else len(raw)} bytes)")
    replace_file_atomically(dest, raw)
    return dest, len(raw)


def update_nfl_csvs(raw_dir=None, year=None, opener=None, min_bytes=10000, sleeper=_time.sleep):
    """Refresh nfl_week_<year>.csv and nfl_games.csv under data/raw/.

    Each file is replaced independently only if its fetch is valid, so a failed
    second URL cannot roll back or poison a successful first file, and a failed
    fetch never overwrites a good cached file.
    """
    raw_dir = raw_dir or RAW
    os.makedirs(raw_dir, exist_ok=True)
    written = {}
    for name, url in nfl_csv_sources(year):
        dest = os.path.join(raw_dir, name)
        fetch_csv_if_valid(url, dest, min_bytes=min_bytes, opener=opener, sleeper=sleeper)
        written[name] = dest
    return written
