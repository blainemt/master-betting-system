"""Master Betting Analytics — MLB/NFL/NBA/NHL. Stdlib only (http.server + sqlite3 + urllib).
Analytics/tracking tool only. No wagering, no payments."""
import sys
import os

def load_config(path=None):
    """Load simple local defaults, preserving the process environment."""
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.env')
    try:
        with open(path, encoding='utf-8') as source:
            for raw in source:
                line = raw.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                key, value = line.split('=', 1)
                key = key.strip()
                if key.isidentifier():
                    os.environ.setdefault(key, value.strip())
    except FileNotFoundError:
        pass

load_config()
import app_picks
import feeds
import request_data
import cappers
import edge_log
import json, os, sqlite3, hashlib, html, urllib.request, urllib.parse, uuid, threading, time, math
from models.harness import norm_name
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from sqlite_support import ClosingConnection, writable
from ops_runtime import Pulse, error as ops_error, loop as ops_loop
from research.lean.cache import LRU

PT = ZoneInfo("America/Los_Angeles")
DB = os.environ.get("MB_DB", os.path.join(os.environ.get("MB_DATA_DIR",os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")), "master.db"))
PORT = int(os.environ.get("PORT", "8787"))
DAILY_LIMIT_DEFAULT = float(os.environ.get("DAILY_EXPOSURE_DOLLARS", "50"))
REFRESH_SEC = 300
LEAGUES = {"mlb": ("baseball/mlb", "MLB"), "nfl": ("football/nfl", "NFL"),
           "nba": ("basketball/nba", "NBA"), "nhl": ("hockey/nhl", "NHL")}
ODDS_KEYS = {"mlb": "baseball_mlb", "nfl": "americanfootball_nfl", "nba": "basketball_nba", "nhl": "icehockey_nhl"}
_last = {}

class AppConnection(ClosingConnection):
    """Bound lock waits and release page-local handles promptly."""

def db():
    return writable(DB, factory=AppConnection)

def init():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS oa_log(id INTEGER PRIMARY KEY, at TEXT, league TEXT, kind TEXT, cost INTEGER, remaining TEXT);
        CREATE TABLE IF NOT EXISTS forecasts(id INTEGER PRIMARY KEY, model TEXT, league TEXT, event_id TEXT, player TEXT, market TEXT, line REAL,
            prob REAL, mean REAL, nv_prob REAL, best_over INTEGER, best_under INTEGER, locked_at TEXT, start_utc TEXT, source TEXT,
            actual REAL, y INTEGER, status TEXT DEFAULT 'locked', graded_at TEXT, close_nv REAL, base_prob REAL, ext_id TEXT, UNIQUE(model, event_id, player, market, line));
        CREATE TABLE IF NOT EXISTS sched_log(id INTEGER PRIMARY KEY, at TEXT, job TEXT, detail TEXT);
        CREATE TABLE IF NOT EXISTS parlay_legs(id INTEGER PRIMARY KEY, decision_id INTEGER, event_id TEXT, league TEXT, market TEXT,
            selection TEXT, line REAL, price INTEGER, book TEXT, player TEXT, quote_id INTEGER, nv_prob REAL, model_prob REAL);
        CREATE TABLE IF NOT EXISTS receipts(id INTEGER PRIMARY KEY, source_url TEXT, fetched_at TEXT, sha256 TEXT, bytes INTEGER);
        CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY, league TEXT, start_utc TEXT, home TEXT, away TEXT,
            status TEXT, completed INTEGER, home_score INTEGER, away_score INTEGER, updated_at TEXT);
        CREATE TABLE IF NOT EXISTS quotes(id INTEGER PRIMARY KEY, event_id TEXT, league TEXT, book TEXT, market TEXT,
            selection TEXT, line REAL, price INTEGER, fetched_at TEXT, pregame INTEGER, receipt_id INTEGER, player TEXT,
            UNIQUE(event_id, book, market, selection, line, price, receipt_id, player));
        CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY, idem_key TEXT UNIQUE, event_id TEXT, league TEXT,
            market TEXT, selection TEXT, line REAL, price INTEGER, book TEXT, quote_id INTEGER, decision TEXT,
            stake REAL, notes TEXT, created_at TEXT, supersedes INTEGER, superseded_by INTEGER);
        """)
        c.execute("CREATE TABLE IF NOT EXISTS news_log(id INTEGER PRIMARY KEY, league TEXT, source TEXT, kind TEXT, team TEXT, player TEXT, status TEXT, detail TEXT, first_seen TEXT, sha TEXT)")
        app_picks.init(c)
        feeds.init(c)
        cappers.init(c)
        from models.angles.storage import SCHEMA as angles_schema
        c.execute(angles_schema)
        for t, col in (("events","home_abbr TEXT"),("events","away_abbr TEXT"),("events","home_logo TEXT"),("events","away_logo TEXT"),("events","state TEXT"),("quotes","player TEXT"),("quotes","spread REAL"),("quotes","volume REAL"),("quotes","ask REAL"),
                       ("decisions","player TEXT"),("decisions","manual_result TEXT"),("decisions","payout REAL"),("decisions","nv_prob REAL"),("decisions","model_prob REAL")):
            try: c.execute(f"ALTER TABLE {t} ADD COLUMN {col}")
            except sqlite3.OperationalError: pass
        feeds.migrate_quote_identity(c)
        c.execute("CREATE INDEX IF NOT EXISTS quotes_picks_lookup ON quotes(event_id,market,player,line,book,selection,id)")
        c.execute("CREATE INDEX IF NOT EXISTS quotes_picks_history ON quotes(event_id,market,selection,book,player,fetched_at,id)")
        c.execute("CREATE INDEX IF NOT EXISTS quotes_picks_history_player ON quotes(event_id,market,selection,book,ifnull(player,''),fetched_at,id)")
        c.execute("CREATE INDEX IF NOT EXISTS quotes_snapshot ON quotes(event_id,book,market,receipt_id)")
        c.execute("CREATE INDEX IF NOT EXISTS quotes_picks_pair ON quotes(event_id,book,market,selection,receipt_id)")

# ---------- odds math ----------
def implied(a):
    a = float(a); return 100/(a+100) if a > 0 else -a/(-a+100)
NOVIG_METHOD = "power"  # Paired markets always use power de-vig (strategy §2).
def novig(a, b):
    pa, pb = implied(a), implied(b)
    lo, hi = 0.00001, 100.0            # power method: find k>0 with pa^k + pb^k = 1
    for _ in range(60):
        k = (lo + hi) / 2
        if pa**k + pb**k > 1: lo = k
        else: hi = k
    k = (lo + hi) / 2; x, y = pa**k, pb**k; return x/(x+y), y/(x+y)
def to_int(x):
    try: return int(str(x).replace("+", "")) if x not in (None, "", "EVEN") else (100 if x == "EVEN" else None)
    except: return None
def to_f(x):
    try: return float(str(x).lstrip("ou"))
    except: return None

# ---------- fetch ----------
def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "master-betting/0.1"})
    raw = urllib.request.urlopen(req, timeout=15).read()
    now = datetime.now(timezone.utc).isoformat()
    with db() as c:
        rid = c.execute("INSERT INTO receipts(source_url,fetched_at,sha256,bytes) VALUES(?,?,?,?)",
                        (url, now, hashlib.sha256(raw).hexdigest(), len(raw))).lastrowid
    return json.loads(raw), rid, now

def add_quote(c, ev, lg, book, market, sel, line, price, now, start, rid, player=None):
    if price is None: return
    c.execute("INSERT OR IGNORE INTO quotes(event_id,league,book,market,selection,line,price,fetched_at,pregame,receipt_id,player) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
              (ev, lg, book, market, sel, line, price, now, int(now < start), rid, player))

def free_lines_missing(c, event_id, now):
    """Require fresh, receipted complementary contracts for each game market.

    Provider names alone do not establish free provenance: inspect receipt URL.
    Pair within one receipt/book; never combine stale or mismatched thresholds.
    """
    cutoff = (now - timedelta(seconds=SCHED_SEC * 2)).isoformat()
    rows = c.execute("""SELECT q.* FROM quotes q JOIN receipts r ON r.id=q.receipt_id
        WHERE q.event_id=? AND q.pregame=1 AND q.fetched_at>=?
        AND (r.source_url LIKE 'https://site.api.espn.com/%'
          OR r.source_url LIKE 'https://sports.core.api.espn.com/%'
          OR r.source_url LIKE 'https://api.elections.kalshi.com/%')""",
        (event_id, cutoff)).fetchall()
    covered = set()
    for q in rows:
        if not q['price'] or q['market'] not in ('ML','SPREAD','TOTAL'): continue
        for other in rows:
            if (q['book'], q['receipt_id'], q['market']) != (other['book'], other['receipt_id'], other['market']): continue
            sides = {'over','under'} if q['market']=='TOTAL' else {'home','away'}
            if {q['selection'],other['selection']} != sides or not other['price']: continue
            if q['market']=='ML' or (q['line'] is not None and other['line'] is not None and
                (q['line']==other['line'] if q['market']=='TOTAL' else q['line']==-other['line'])):
                covered.add(q['market'])
    return set(('ML','SPREAD','TOTAL')) - covered

# Box suspensions (Oct 22-28 2026) left games unfinished for 6+ days; 4 days stranded them forever.
STALE_REPOLL_DAYS = int(os.environ.get("STALE_REPOLL_DAYS", "21"))

def event_horizon_days(lg):
    """How many days ahead of today PT to ingest into events.

    Default is today+tomorrow for daily sports. NFL slates list days early
    (Thu–Mon), so the default NFL horizon is 7 days. Override with
    EVENT_HORIZON_DAYS (all leagues) or EVENT_HORIZON_DAYS_<LG>.
    """
    env_lg = os.environ.get(f"EVENT_HORIZON_DAYS_{str(lg).upper()}")
    if env_lg is not None and env_lg != "":
        return max(0, int(env_lg))
    env_all = os.environ.get("EVENT_HORIZON_DAYS")
    if env_all is not None and env_all != "":
        return max(0, int(env_all))
    return 7 if lg == "nfl" else 1


def scheduled_dates(today, lg):
    horizon = event_horizon_days(lg)
    return [today + timedelta(days=i) for i in range(0, horizon + 1)]


def refresh(lg, force=False):
    if not force and (datetime.now().timestamp() - _last.get(lg, 0)) < REFRESH_SEC: return
    _last[lg] = datetime.now().timestamp()
    today = datetime.now(PT).date()
    dates = scheduled_dates(today, lg)
    # Games still unfinished from earlier days (server down at final whistle) never got their
    # final score when only today/tomorrow were polled, so grading stayed stuck. Re-poll those days.
    try:
        with db() as c:
            for (s,) in c.execute("SELECT DISTINCT start_utc FROM events WHERE league=? AND completed=0 AND start_utc<? AND start_utc>? AND lower(ifnull(status,'')) NOT LIKE '%postpon%' AND lower(ifnull(status,'')) NOT LIKE '%cancel%'",
                                  (lg, datetime.now(timezone.utc).isoformat(), (datetime.now(timezone.utc) - timedelta(days=STALE_REPOLL_DAYS)).isoformat())):
                d = datetime.fromisoformat(s).astimezone(PT).date()
                if d < today and d not in dates: dates.append(d)
    except Exception as ex: print('stale-day scan fail', lg, ex)
    for d in dates:
        url = f"https://site.api.espn.com/apis/site/v2/sports/{LEAGUES[lg][0]}/scoreboard?dates={d:%Y%m%d}"
        try: data, rid, now = fetch(url)
        except Exception as e: print("fetch fail", url, e); continue
        with db() as c:
            for e in data.get("events", []):
                comp = e["competitions"][0]; teams = {t["homeAway"]: t for t in comp["competitors"]}
                h, a = teams["home"], teams["away"]; st = comp["status"]["type"]
                start = datetime.fromisoformat(e["date"].replace("Z", "+00:00")).isoformat()
                sc = lambda t: int(t["score"]) if t.get("score") not in (None, "") and st["state"] != "pre" else None
                c.execute("""INSERT OR REPLACE INTO events(event_id,league,start_utc,home,away,status,completed,home_score,away_score,updated_at,home_abbr,away_abbr,home_logo,away_logo,state)
                             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (e["id"], lg, start, h["team"]["displayName"], a["team"]["displayName"], st["shortDetail"],
                           int(st["completed"]), sc(h), sc(a), now, h["team"].get("abbreviation"), a["team"].get("abbreviation"),
                           h["team"].get("logo"), a["team"].get("logo"), st.get("state")))
                for o in comp.get("odds", []) or []:
                    book = (o.get("provider") or {}).get("name", "ESPN")
                    ml = o.get("moneyline") or {}
                    for side in ("home", "away"):
                        q = (ml.get(side) or {}).get("current") or (ml.get(side) or {}).get("close") or {}
                        add_quote(c, e["id"], lg, book, "ML", side, None, to_int(q.get("odds")), now, start, rid)
                        q = ((o.get("pointSpread") or {}).get(side) or {}).get("current") or ((o.get("pointSpread") or {}).get(side) or {}).get("close") or {}
                        add_quote(c, e["id"], lg, book, "SPREAD", side, to_f(q.get("line")), to_int(q.get("odds")), now, start, rid)
                    tot = o.get("total") or {}
                    for side in ("over", "under"):
                        q = (tot.get(side) or {}).get("current") or (tot.get(side) or {}).get("close") or {}
                        add_quote(c, e["id"], lg, book, "TOTAL", side, to_f(q.get("line")) or o.get("overUnder"), to_int(q.get("odds")), now, start, rid)
    try: refresh_kalshi(lg, force)
    except Exception as ex: print('kalshi fail', lg, ex)
    # The Odds API is never called from page loads; see odds_policy() (scheduler + guarded manual refresh).

ODDS_TTL = int(os.environ.get("ODDS_API_TTL_SEC", "1800"))
def nick(n): return n.lower().replace(".", "").split()[-1]
def refresh_oddsapi(lg, key, force=False):
    public = f"https://api.the-odds-api.com/v4/sports/{ODDS_KEYS[lg]}/odds?regions=us&markets=h2h,spreads,totals&oddsFormat=american"
    with db() as c:  # cache persisted in DB so restarts don't burn quota; force still honors a 15-min floor
        r = c.execute("SELECT fetched_at FROM receipts WHERE source_url=? ORDER BY id DESC LIMIT 1", (public,)).fetchone()
    if r:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(r[0])).total_seconds()
        if age < (900 if force else ODDS_TTL): return
    req = urllib.request.Request(public + "&apiKey=" + key, headers={"User-Agent": "master-betting/0.1"})
    try:
        resp = urllib.request.urlopen(req, timeout=20); raw = resp.read(); hd = resp.headers
    except Exception as e: print("odds api fail", lg, getattr(e, "code", ""), str(e).replace(key, "***")); return
    now = datetime.now(timezone.utc).isoformat()
    data = json.loads(raw); matched = 0
    with db() as c:
        rid = c.execute("INSERT INTO receipts(source_url,fetched_at,sha256,bytes) VALUES(?,?,?,?)",
                        (public, now, hashlib.sha256(raw).hexdigest(), len(raw))).lastrowid  # key never stored
        c.execute("INSERT OR REPLACE INTO meta VALUES('oddsapi_quota',?)", (json.dumps({
            "remaining": hd.get("x-requests-remaining"), "used": hd.get("x-requests-used"),
            "last": hd.get("x-requests-last"), "at": now}),))
        c.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (f"oddsapi_{lg}", json.dumps({"games": len(data), "at": now})))
        c.execute("INSERT INTO oa_log(at,league,kind,cost,remaining) VALUES(?,?,?,?,?)", (now, lg, "lines", int(hd.get("x-requests-last") or 0), hd.get("x-requests-remaining")))
        for g in data:
            st = datetime.fromisoformat(g["commence_time"].replace("Z", "+00:00"))
            cands = c.execute("SELECT event_id,start_utc,home,away FROM events WHERE league=? AND abs(julianday(start_utc)-julianday(?))<0.25",
                              (lg, st.isoformat())).fetchall()
            row = next((x for x in cands if nick(x["home"]) == nick(g["home_team"]) and nick(x["away"]) == nick(g["away_team"])), None)
            if not row: continue
            matched += 1
            c.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (f"oa_event_{row[0]}", g["id"]))
            for bk in g.get("bookmakers", []):
                for m in bk.get("markets", []):
                    mk = {"h2h": "ML", "spreads": "SPREAD", "totals": "TOTAL"}.get(m["key"])
                    if not mk: continue
                    for oc in m["outcomes"]:
                        sel = oc["name"].lower() if mk == "TOTAL" else ("home" if oc["name"] == g["home_team"] else "away")
                        add_quote(c, row[0], lg, bk["title"], mk, sel, oc.get("point"), oc.get("price"), now, row[1], rid)
        c.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (f"oddsapi_{lg}", json.dumps({"games": len(data), "matched": matched, "at": now})))

# ---------- Kalshi (public read-only market data; no auth, no trading) ----------
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
KALSHI_TTL = int(os.environ.get("KALSHI_TTL_SEC", "600"))
ET = ZoneInfo("America/New_York")
def p2am(p):
    if p is None or p <= 0 or p >= 1: return None
    return int(round(-100*p/(1-p))) if p >= 0.5 else int(round(100*(1-p)/p))
KALSHI_FEE = float(os.environ.get("KALSHI_TAKER_FEE", "0.07"))
def kfee(p):
    """Price after Kalshi taker fee: fee = 0.07*C*P*(1-P) (rounded up to the cent per order; per-contract approximation here)."""
    return None if p is None else min(0.99, p + KALSHI_FEE * p * (1 - p))
def kd(m, k):
    v = m.get(k + "_dollars")
    if v is None and m.get(k) is not None:
        try: v = float(m[k])/100
        except (TypeError,ValueError): return None
    try: v = float(v)
    except (TypeError, ValueError): return None
    return v if (0 <= v <= 1 if k.endswith("_bid") else 0 < v < 1) else None
def _city(name):
    """ESPN shortens some display names ("LA Clippers"); Kalshi spells the city out ("Los Angeles C")."""
    n = " ".join(str(name or "").lower().replace(".", "").split())
    return "los angeles " + n[3:] if n.startswith("la ") else n
def team_match(kname, display, abbr=None):
    k = _city(kname); d = _city(display)
    if abbr and k == abbr.lower(): return True
    if k and d.startswith(k): return True
    parts = k.split()  # e.g. "Los Angeles L" -> Lakers, "Los Angeles C" -> (LA) Clippers
    return len(parts) > 1 and len(parts[-1]) == 1 and d.startswith(" ".join(parts[:-1])) and d.split()[-1].startswith(parts[-1])
# ESPN abbreviation -> Kalshi ticker code where they differ (NBA). Kalshi event tickers end with AWAY+HOME codes.
KALSHI_CODE = {"nba": {"GS": "GSW", "SA": "SAS", "NY": "NYK", "NO": "NOP", "UTAH": "UTA", "WSH": "WAS"}}
def kalshi_code(lg, abbr): return KALSHI_CODE.get(lg, {}).get(str(abbr or "").upper(), str(abbr or "").upper())
def match_kalshi_event(lg, ke, evs):
    """Map a Kalshi event to our events row: ticker date (ET) + team codes first, then team names."""
    tk = ke["event_ticker"].split("-")[1] if "-" in ke["event_ticker"] else ""
    day, codes = tk[:7], tk[7:]
    title = ke.get("title", "").split(":")[0]; sep = " vs " if " vs " in title else " at "
    ka, kh = [x.strip() for x in title.split(sep, 1)] if sep in title else (None, None)
    same_day = [e for e in evs if datetime.fromisoformat(e["start_utc"]).astimezone(ET).strftime("%y%b%d").upper() == day]
    for e in same_day:
        a, h = kalshi_code(lg, e["away_abbr"]), kalshi_code(lg, e["home_abbr"])
        if a and h and codes in (a + h, h + a): return e
    if ka is None: return None
    for e in same_day:
        if (team_match(ka, e["away"]) and team_match(kh, e["home"])) or (team_match(kh, e["away"]) and team_match(ka, e["home"])): return e
    return None
def kalshi_side(lg, name, ev, ticker=None):
    """'home'/'away' for a Kalshi team name (yes_sub_title) or market-ticker team suffix."""
    code = str(ticker or "").split("-")[-1].upper() if ticker else ""
    code = "".join(ch for ch in code if ch.isalpha())
    for side in ("home", "away"):
        if code and code == kalshi_code(lg, ev[side + "_abbr"]): return side
    for side in ("home", "away"):
        if name and team_match(name, ev[side]): return side
    return None
def refresh_kalshi(lg, force=False):
    today = datetime.now(PT).date()
    toks = {f"{d:%y}{d:%b}{d:%d}".upper() for d in scheduled_dates(today, lg)}
    with db() as c:
        evs = c.execute("SELECT * FROM events WHERE league=?", (lg,)).fetchall()
    for kind in ("GAME", "TOTAL", "SPREAD"):
        url = f"{KALSHI}/events?series_ticker=KX{lg.upper()}{kind}&status=open&with_nested_markets=true&limit=200"
        with db() as c:
            r = c.execute("SELECT fetched_at FROM receipts WHERE source_url=? ORDER BY id DESC LIMIT 1", (url,)).fetchone()
        if r and (datetime.now(timezone.utc) - datetime.fromisoformat(r[0])).total_seconds() < (60 if force else KALSHI_TTL): continue
        data, rid, now = fetch(url)
        with db() as c:
            for ke in data.get("events", []):
                tk = ke["event_ticker"].split("-")[1] if "-" in ke["event_ticker"] else ""
                if tk[:7] not in toks: continue
                ev = match_kalshi_event(lg, ke, evs)
                if not ev: continue
                ms = [m for m in ke.get("markets", []) if m.get("status") in ("active", "open")]
                for m in ms:
                    before=c.execute('SELECT coalesce(max(id),0) FROM quotes').fetchone()[0]
                    ya, na = kd(m, "yes_ask"), kd(m, "no_ask"); sub = m.get("yes_sub_title", "")
                    ya = kfee(ya) if ya and 0.04 <= ya <= 0.96 else None; na = kfee(na) if na and 0.04 <= na <= 0.96 else None  # skip illiquid tails; prices include est. taker fee
                    if kind == "GAME":
                        side = kalshi_side(lg, sub, ev, m.get("ticker"))
                        if side: add_quote(c, ev["event_id"], lg, "Kalshi", "ML", side, None, p2am(ya), now, ev["start_utc"], rid)
                    elif kind == "TOTAL":
                        import re; mm = re.search(r"Over ([\d.]+)", sub)
                        if mm:
                            ln = float(mm.group(1))
                            add_quote(c, ev["event_id"], lg, "Kalshi", "TOTAL", "over", ln, p2am(ya), now, ev["start_utc"], rid)
                            add_quote(c, ev["event_id"], lg, "Kalshi", "TOTAL", "under", ln, p2am(na), now, ev["start_utc"], rid)
                    else:
                        import re; mm = re.match(r"(.+?) wins by over ([\d.]+)", sub)
                        if mm:
                            side = kalshi_side(lg, mm.group(1), ev, m.get("ticker"))
                            if side:
                                ln = float(mm.group(2))
                                add_quote(c, ev["event_id"], lg, "Kalshi", "SPREAD", side, -ln, p2am(ya), now, ev["start_utc"], rid)
                                add_quote(c, ev["event_id"], lg, "Kalshi", "SPREAD", OPP[side], ln, p2am(na), now, ev["start_utc"], rid)
                    # Raw spread excludes taker fees; prices above already include them.
                    for row in c.execute('SELECT id,selection FROM quotes WHERE id>?',(before,)).fetchall():
                        no_side = row['selection']=='under' or (kind=='SPREAD' and row['selection']!=side)
                        prefix='no' if no_side else 'yes'
                        ask,bid=kd(m,prefix+'_ask'),kd(m,prefix+'_bid')
                        spread=ask-bid if ask is not None and bid is not None else None
                        c.execute('UPDATE quotes SET spread=?,volume=?,ask=? WHERE id=?',(spread,m.get('volume_fp',m.get('volume')),ask,row['id']))

# ---------- Player props (Odds API per-event, on demand only) ----------
PROP_MARKETS = {"nba": ["player_points", "player_rebounds", "player_assists", "player_threes"],
                "nhl": ["player_points", "player_goals", "player_shots_on_goal"],
                "nfl": ["player_pass_yds", "player_rush_yds", "player_reception_yds", "player_receptions"],
                "mlb": ["batter_hits", "batter_total_bases", "pitcher_strikeouts"]}
DFS_NAMES = {"dabble_us_dfs":"Dabble", "prizepicks":"PrizePicks", "underdog":"Underdog", "pick6":"DK Pick6", "draftkings_pick6":"DK Pick6", "prizepicks_us_dfs":"PrizePicks", "underdog_us_dfs":"Underdog", "pick6_us_dfs":"DK Pick6"}

def props_regions(): return "us,us_dfs" if os.environ.get("PROPS_DFS", "1") == "1" else "us"

PROPS_TTL = int(os.environ.get("PROPS_TTL_SEC", "1800"))
def load_props(eid):
    key = os.environ.get("ODDS_API_KEY")
    if not key: return "ODDS_API_KEY not set"
    with db() as c:
        e = c.execute("SELECT * FROM events WHERE event_id=?", (eid,)).fetchone()
        oa = c.execute("SELECT v FROM meta WHERE k=?", (f"oa_event_{eid}",)).fetchone()
    if not e: return "Unknown game"
    lg = e["league"]
    if not oa:  # /events listing costs 0 credits
        try:
            evs = json.loads(urllib.request.urlopen(f"https://api.the-odds-api.com/v4/sports/{ODDS_KEYS[lg]}/events?apiKey={key}", timeout=20).read())
        except Exception as ex: return "Event lookup failed: " + str(ex).replace(key, "***")
        st = datetime.fromisoformat(e["start_utc"])
        g = next((g for g in evs if nick(g["home_team"]) == nick(e["home"]) and nick(g["away_team"]) == nick(e["away"])
                  and abs((datetime.fromisoformat(g["commence_time"].replace("Z", "+00:00")) - st).total_seconds()) < 6*3600), None)
        if not g: return "No Odds API event match for this game"
        with db() as c: c.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (f"oa_event_{eid}", g["id"]))
        oa = (g["id"],)
    public = f"https://api.the-odds-api.com/v4/sports/{ODDS_KEYS[lg]}/events/{oa[0]}/odds?regions={props_regions()}&markets={','.join(PROP_MARKETS[lg])}&oddsFormat=american"
    with db() as c:
        r = c.execute("SELECT fetched_at FROM receipts WHERE source_url=? ORDER BY id DESC LIMIT 1", (public,)).fetchone()
    if r and (datetime.now(timezone.utc) - datetime.fromisoformat(r[0])).total_seconds() < PROPS_TTL: return "Using cached props (<30 min old) — no quota spent"
    try:
        resp = urllib.request.urlopen(urllib.request.Request(public + "&apiKey=" + key, headers={"User-Agent": "master-betting/0.1"}), timeout=20)
        raw = resp.read(); hd = resp.headers
    except Exception as ex: return "Props fetch failed: " + str(ex).replace(key, "***")
    now = datetime.now(timezone.utc).isoformat(); g = json.loads(raw); n = 0
    with db() as c:
        rid = c.execute("INSERT INTO receipts(source_url,fetched_at,sha256,bytes) VALUES(?,?,?,?)", (public, now, hashlib.sha256(raw).hexdigest(), len(raw))).lastrowid
        c.execute("INSERT OR REPLACE INTO meta VALUES('oddsapi_quota',?)", (json.dumps({"remaining": hd.get("x-requests-remaining"), "used": hd.get("x-requests-used"), "last": hd.get("x-requests-last"), "at": now}),))
        c.execute("INSERT INTO oa_log(at,league,kind,cost,remaining) VALUES(?,?,?,?,?)", (now, lg, "props", int(hd.get("x-requests-last") or 0), hd.get("x-requests-remaining")))
        for bk in g.get("bookmakers", []):
            for m in bk.get("markets", []):
                for oc in m["outcomes"]:
                    if oc["name"].lower() in ("over", "under"):
                        add_quote(c, eid, lg, DFS_NAMES.get(bk.get("key"), bk["title"]), "PROP:" + m["key"], oc["name"].lower(), oc.get("point"), oc.get("price"), now, e["start_utc"], rid, oc.get("description")); n += 1
        for bk in g.get('bookmakers', []):
            if bk.get('key') != 'dabble_us_dfs': continue
            for m in bk.get('markets', []):
                for oc in m['outcomes']:
                    if oc.get('description') and oc.get('point') is not None:
                        c.execute("INSERT OR REPLACE INTO dabble_lines(date,league,player,market,line,created_at,source) VALUES(?,?,?,?,?,?,?)", (datetime.fromisoformat(e['start_utc']).astimezone(PT).date().isoformat(),lg,oc['description'],m['key'],oc['point'],now,'odds_api_dfs'))
    return f"Loaded {n} prop quotes (cost {hd.get('x-requests-last')} credits, {hd.get('x-requests-remaining')} left)"

@request_data.memo
def prop_consensus(c, eid, mk, player, line):
    if request_data.active():
        if player is None or line is None: return None,0,dict(over=None,under=None)
        group=request_data.quotes(c,eid).get((mk,player or ''),[])
        latest={};receipts={}
        for q in group:
            if q['line'] != line or q['player'] != player: continue
            key=(q['book'],q['selection'])
            if key not in latest or q['id']>latest[key]['id']: latest[key]=q
            if q['receipt_id'] is not None:
                receipts[q['book']]=max(receipts.get(q['book'],q['receipt_id']),q['receipt_id'])
        rows=[q for q in latest.values() if q['receipt_id'] is not None and q['receipt_id']==receipts.get(q['book'])]
    else:
        rows = c.execute("""SELECT q.book, q.selection, q.price FROM quotes q WHERE q.id IN
            (SELECT max(id) FROM quotes WHERE event_id=? AND market=? AND player=? AND line=? GROUP BY book, selection)
            AND q.receipt_id=(SELECT max(q2.receipt_id) FROM quotes q2 WHERE q2.event_id=q.event_id
                AND q2.market=q.market AND q2.player=q.player AND q2.line=q.line AND q2.book=q.book)""",
                         (eid, mk, player, line)).fetchall()
    bb = {}
    for r in rows:
        if r["book"] not in edge_log.DFS and r["book"] != "Kalshi": bb.setdefault(r["book"], {})[r["selection"]] = r["price"]
    nv = [novig(v["over"], v["under"])[0] for v in bb.values() if "over" in v and "under" in v]
    best = {s: max((v[s] for v in bb.values() if s in v), key=lambda p: -implied(p), default=None) for s in ("over", "under")}
    return (sum(nv)/len(nv) if nv else None), len(nv), best

# ESPN box-score grading for props (best effort)
BOX = {"player_points": {"nba": [("PTS",)], "nhl": [("G",), ("A",)]}, "player_rebounds": {"nba": [("REB",)]}, "player_assists": {"nba": [("AST",)], "nhl": [("A",)]},
       "player_threes": {"nba": [("3PT",)]}, "player_goals": {"nhl": [("G",)]}, "player_shots_on_goal": {"nhl": [("S",)]},
       "player_pass_yds": {"nfl": [("passing", "YDS")]}, "player_pass_tds": {"nfl": [("passing", "TD")]}, "player_pass_attempts": {"nfl": [("passing", "C/ATT")]}, "player_rush_yds": {"nfl": [("rushing", "YDS")]}, "player_reception_yds": {"nfl": [("receiving", "YDS")]},
       "player_receptions": {"nfl": [("receiving", "REC")]}, "targets6": {"nfl": [("receiving", "TGTS")]}, "batter_hits": {"mlb": [("batting", "H")]}, "pitcher_strikeouts": {"mlb": [("pitching", "K")]},
       # Combo / defensive markets Dabble lists; without these ~5k surfaced picks could never grade (found Oct 28 2026).
       "player_points_assists": {"nba": [("PTS",), ("AST",)]}, "player_rebounds_assists": {"nba": [("REB",), ("AST",)]},
       "player_points_rebounds": {"nba": [("PTS",), ("REB",)]}, "player_points_rebounds_assists": {"nba": [("PTS",), ("REB",), ("AST",)]},
       "player_steals": {"nba": [("STL",)]}, "player_blocks": {"nba": [("BLK",)], "nhl": [("BS",)]}, "player_blocked_shots": {"nhl": [("BS",)]},
       "player_saves": {"nhl": [("goalies", "SV")]}}
_box = LRU(max_entries=16)  # Completed summaries are also persisted under raw/grading.
def box_stat(e, player, stat):
    lg = e["league"]; specs = BOX.get(stat, {}).get(lg)
    if not specs or not player: return None
    from pathlib import Path
    from models.grade_evidence import statistic
    ident = str(e['event_id'])
    cache = Path(os.environ.get('MB_DATA_DIR', Path(__file__).resolve().parent / 'data')) / 'raw/grading' / f'espn_{lg}_{ident}.json'
    if ident not in _box:
        try:
            cached = json.loads(cache.read_text())
            competition = cached.get('header', {}).get('competitions', [{}])[0]
            if str(competition.get('id')) == ident and competition.get('status', {}).get('type', {}).get('completed') is True:
                _box[ident] = cached
        except (OSError, ValueError, IndexError):
            pass
    # Do not retain a pregame/in-progress response forever in this long-running app.
    current = _box.get(ident)
    status = (current or {}).get('header', {}).get('competitions', [{}])[0].get('status', {}).get('type', {})
    if current is None or status and not status.get('completed') and e['completed']:
        try:
            current, _, _ = fetch(f"https://site.api.espn.com/apis/site/v2/sports/{LEAGUES[lg][0]}/summary?event={ident}")
            competition = current.get('header', {}).get('competitions', [{}])[0]
            if str(competition.get('id')) != ident or competition.get('status', {}).get('type', {}).get('completed') is not True:
                _box.pop(ident, None)
                return None
            _box[ident] = current
            if str(competition.get('id')) == ident and competition.get('status', {}).get('type', {}).get('completed') is True:
                cache.parent.mkdir(parents=True, exist_ok=True)
                temp = cache.with_suffix('.tmp')
                temp.write_text(json.dumps(current)); temp.replace(cache)
        except Exception:
            return None
    # Keep the local reference: another grading thread can evict this cache key.
    competition = current.get('header', {}).get('competitions', [{}])[0]
    if competition and (str(competition.get('id')) != ident or competition.get('status', {}).get('type', {}).get('completed') is not True):
        return None
    if lg == "nfl" and stat == "player_pass_attempts":
        # ESPN stores attempts inside "C/ATT" (e.g. "16/28"); statistic() cannot parse the slash form.
        return _nfl_pass_attempts(current, player)
    return statistic(current, lg, player, specs)

def _nfl_pass_attempts(box, player):
    """Pass attempts from the explicit ESPN passing C/ATT cell; None unless exactly one finite value."""
    from models.grade_evidence import matched_rows
    found = set()
    for cat, row in matched_rows(box or {}, "nfl", player):
        if row.get("didNotPlay") or cat.get("name") != "passing":
            continue
        labels = cat.get("labels") or cat.get("keys") or []
        stats = row.get("stats") or []
        if "C/ATT" not in labels or labels.index("C/ATT") >= len(stats):
            continue
        parts = str(stats[labels.index("C/ATT")]).split("/")
        if len(parts) != 2:
            continue
        try:
            value = float(parts[1])
        except (TypeError, ValueError):
            continue
        if math.isfinite(value):
            found.add(value)
    return found.pop() if len(found) == 1 else None

# ---------- queries ----------
def get_limit(c):
    r = c.execute("SELECT v FROM meta WHERE k='daily_limit_dollars'").fetchone()
    return float(r[0]) if r else DAILY_LIMIT_DEFAULT

def latest_quotes(c, ev):
    """Latest snapshot per book (quotes from that book's most recent fetch), game markets only."""
    return c.execute("""SELECT q.*, r.sha256, r.source_url FROM quotes q JOIN receipts r ON r.id=q.receipt_id
        WHERE q.event_id=? AND q.market NOT LIKE 'PROP:%' AND NOT (q.book='Kalshi' AND abs(q.price)>2000) AND q.receipt_id=(SELECT max(receipt_id) FROM quotes q2
              WHERE q2.event_id=q.event_id AND q2.book=q.book AND q2.market=q.market)""", (ev,)).fetchall()

OPP = {"home": "away", "away": "home", "over": "under", "under": "over"}
def opp_line(m, l): return -l if (m == "SPREAD" and l is not None) else l

def qualified(q, pair, ev):
    """Fail closed: event id, book, both-side prices, pregame timestamp, receipt hash."""
    reasons = []
    if not ev: reasons.append("no event id")
    if not q["book"]: reasons.append("no book")
    if not pair: reasons.append("missing other side")
    if not q["pregame"]: reasons.append("not pregame")
    if not q["sha256"]: reasons.append("no receipt")
    return reasons

def grade(d, e):
    if d["manual_result"]: return d["manual_result"]
    if not e or not e["completed"] or e["home_score"] is None: return None
    hs, as_ = e["home_score"], e["away_score"]
    m = d["market"]
    if m == "ML":
        if hs == as_: return "push"
        return "win" if (hs > as_) == (d["selection"] == "home") else "loss"
    if m == "SPREAD":
        v = ((hs - as_) if d["selection"] == "home" else (as_ - hs)) + (d["line"] or 0)
        return "push" if v == 0 else ("win" if v > 0 else "loss")
    if m == "TOTAL":
        t = hs + as_ - (d["line"] or 0)
        return "push" if t == 0 else ("win" if (t > 0) == (d["selection"] == "over") else "loss")
    if m.startswith("PROP:"):
        v = box_stat(e, d["player"], m[5:])
        if v is None:
            from models.grade_evidence import explicit_dnp
            if BOX.get(m[5:], {}).get(e['league']) and dict(d).get('venue') == 'Dabble' and explicit_dnp(_box.get(str(e['event_id']), {}), e['league'], d['player']):
                return 'void'
            return None
        if d['selection'] not in ('over', 'under') or d['line'] is None: return None
        t = v - d['line']
        return "push" if t == 0 else ("win" if (t > 0) == (d["selection"] == "over") else "loss")

def pnl(res, d):
    stake = d["stake"]
    if res == "loss": return -stake
    if res == "push": return 0.0
    if res == "win":
        if d["price"] is not None: return stake * (d["price"]/100 if d["price"] > 0 else 100/-d["price"])
        if d["payout"]: return stake * (d["payout"] - 1)  # Dabble: payout multiplier
    return None

def clv(c, d):
    if d["price"] is None: return None, None
    q = c.execute("""SELECT price FROM quotes WHERE event_id=? AND book=? AND market=? AND selection=? AND
           ifnull(line,-999)=ifnull(?,-999) AND ifnull(player,'')=ifnull(?,'') AND pregame=1 AND fetched_at>? ORDER BY id DESC LIMIT 1""",
                  (d["event_id"], d["book"], d["market"], d["selection"], d["line"], d["player"], d["created_at"])).fetchone()
    if not q: return None, None
    return q["price"], (implied(q["price"]) - implied(d["price"])) * 100

def exposure(c, day):
    rows = c.execute("""SELECT d.stake, e.start_utc FROM decisions d JOIN events e USING(event_id)
                        WHERE d.decision='accepted' AND d.superseded_by IS NULL""").fetchall()
    return sum(r["stake"] for r in rows if datetime.fromisoformat(r["start_utc"]).astimezone(PT).date() == day)

def _insert(c, f, base):
    if c.execute("SELECT id FROM decisions WHERE idem_key=?", (f["idem_key"],)).fetchone():
        return "duplicate", "Already recorded (idempotency key) — no change."
    e = c.execute("SELECT * FROM events WHERE event_id=?", (base["event_id"],)).fetchone()
    dec = f.get("decision", "accepted"); stake = round(float(f.get("stake") or 0), 2) if dec == "accepted" else 0.0
    sup = int(f["supersedes"]) if f.get("supersedes") else None
    if dec == "accepted":
        if datetime.now(timezone.utc) >= datetime.fromisoformat(e["start_utc"]): return "error", "Game already started — cannot accept."
        day = datetime.fromisoformat(e["start_utc"]).astimezone(PT).date(); cur = exposure(c, day); lim = get_limit(c)
        if sup:
            old = c.execute("SELECT stake,decision FROM decisions WHERE id=?", (sup,)).fetchone()
            if old and old["decision"] == "accepted": cur -= old["stake"]
        if stake <= 0: return "error", "Stake must be > $0."
        if cur + stake > lim: return "error", f"Daily exposure limit: ${cur:.2f} + ${stake:.2f} > ${lim:.2f} for {day}."
    did = c.execute("""INSERT INTO decisions(idem_key,event_id,league,market,selection,line,price,book,quote_id,decision,stake,notes,created_at,supersedes,player,payout,nv_prob,model_prob)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (f["idem_key"], base["event_id"], base["league"], base["market"], base["selection"], base["line"], base["price"], base["book"],
                     base.get("quote_id"), dec, stake, f.get("notes", ""), datetime.now(timezone.utc).isoformat(), sup, base.get("player"), base.get("payout"),
                     base.get("nv_prob"), base.get("model_prob"))).lastrowid
    if sup:
        c.execute("UPDATE decisions SET superseded_by=? WHERE id=?", (did, sup))
        if base["market"] == "PARLAY":
            c.execute("""INSERT INTO parlay_legs(decision_id,event_id,league,market,selection,line,price,book,player,quote_id,nv_prob,model_prob)
                         SELECT ?,event_id,league,market,selection,line,price,book,player,quote_id,nv_prob,model_prob FROM parlay_legs WHERE decision_id=?""", (did, sup))
    return "ok", f"Recorded decision #{did}: {dec} {base['market']} {base.get('player') or ''} {base['selection']} (${stake:.2f})."

def record(form):
    f = {k: v[0] for k, v in form.items()}
    with db() as c:
        if f.get("supersedes") and not f.get("quote_id"):  # correcting a manual (Dabble) pick: copy it
            o = dict(c.execute("SELECT * FROM decisions WHERE id=?", (int(f["supersedes"]),)).fetchone())
            return _insert(c, f, o)
        q = dict(c.execute("SELECT * FROM quotes WHERE id=?", (int(f["quote_id"]),)).fetchone()); q["quote_id"] = q["id"]
        return _insert(c, f, q)

def record_dabble(form):
    f = {k: v[0].strip() for k, v in form.items()}
    if not f.get("player") or not f.get("line"): return "error", "Player and line are required."
    base = {"event_id": f["event_id"], "market": "PROP:" + f["stat"], "selection": f["side"], "line": float(f["line"]),
            "price": None, "book": "Dabble", "player": f["player"], "payout": float(f["payout"]) if f.get("payout") else None}
    with db() as c:
        e = c.execute("SELECT league FROM events WHERE event_id=?", (f["event_id"],)).fetchone()
        if not e: return "error", "Unknown game."
        base["league"] = e["league"]
        return _insert(c, f, base)

def set_result(form):
    f = {k: v[0] for k, v in form.items()}
    with db() as c:
        c.execute("UPDATE decisions SET manual_result=? WHERE id=?", (f.get("result") or None, int(f["id"])))
    return "ok", f"Result for #{f['id']} set to {f.get('result') or 'auto'}."

# ---------- Prediction model plug-in point ----------
# Register a callable per league: fn(event_row, market, selection, line, player) -> probability in [0,1] or None.
# Example: MODELS["nba"] = my_nba_model.predict. Empty for now: the UI shows a "Model" chip only when a value exists.
MODELS = {}
try:
    from models import registry as _reg
    MODEL_STATUS = _reg.load()
    for _lg in ("nhl", "nba", "nfl"):
        if MODEL_STATUS.get(_lg): MODELS[_lg] = _reg.make_model_fn(_lg)
except Exception as _ex:
    print("model registry unavailable:", _ex); _reg = None; MODEL_STATUS = {}
def model_prob(e, market, selection, line, player=None):
    fn = MODELS.get(e["league"]) if e else None
    if not fn: return None
    try:
        p = fn(e, market, selection, line, player)
        return p if p is not None and 0 < p < 1 else None
    except Exception as ex:
        print("model error", ex); return None

# ---------- Parlays ----------
def dec_odds(a): return 1 + (a/100 if a > 0 else 100/-a)
def dec_to_am(d):
    if d <= 1: return None
    return int(round((d-1)*100)) if d >= 2 else int(round(-100/(d-1)))

def quote_nv(c, q):
    """No-vig prob of a stored quote using the same book/fetch opposite side; None if missing."""
    if request_data.active():
        price=request_data.opposite_price(c,q,OPP[q['selection']],opp_line(q['market'],q['line']))
        return novig(q['price'],price)[0] if price is not None else None
    p = c.execute("""SELECT price FROM quotes WHERE event_id=? AND book=? AND market=? AND selection=? AND ifnull(line,-999)=ifnull(?,-999)
                     AND ifnull(player,'')=ifnull(?,'') AND receipt_id=? LIMIT 1""",
                  (q["event_id"], q["book"], q["market"], OPP[q["selection"]], opp_line(q["market"], q["line"]), q["player"], q["receipt_id"])).fetchone()
    return novig(q["price"], p["price"])[0] if p else None

def build_leg(c, leg):
    """Server-side leg construction: never trust client prices for quote legs."""
    if leg.get("q"):
        q = c.execute("SELECT * FROM quotes WHERE id=?", (int(leg["q"]),)).fetchone()
        if not q: raise ValueError("unknown quote")
        e = c.execute("SELECT * FROM events WHERE event_id=?", (q["event_id"],)).fetchone()
        return dict(event_id=q["event_id"], league=q["league"], market=q["market"], selection=q["selection"], line=q["line"],
                    price=q["price"], book=q["book"], player=q["player"], quote_id=q["id"], nv_prob=quote_nv(c, q),
                    model_prob=model_prob(e, q["market"], q["selection"], q["line"], q["player"])), e
    e = c.execute("SELECT * FROM events WHERE event_id=?", (leg["event_id"],)).fetchone()
    if not e: raise ValueError("unknown game")
    mk = "PROP:" + leg["stat"]; line = float(leg["line"]); side = leg["side"]
    nv, _, _ = prop_consensus(c, e["event_id"], mk, leg["player"], line)
    return dict(event_id=e["event_id"], league=e["league"], market=mk, selection=side, line=line, price=None, book="Dabble",
                player=leg["player"].strip(), quote_id=None, nv_prob=None if nv is None else (nv if side == "over" else 1 - nv),
                model_prob=model_prob(e, mk, side, line, leg["player"])), e

def record_slip(p):
    legs_in = p.get("legs") or []
    if not legs_in: return "error", "Bet slip is empty."
    f = {"idem_key": p["idem_key"], "decision": p.get("decision", "accepted"), "stake": p.get("stake", 0), "notes": p.get("notes", "")}
    with db() as c:
        built = [build_leg(c, l) for l in legs_in]
        if len(built) == 1:
            leg, _ = built[0]; leg["payout"] = float(p["payout"]) if p.get("payout") else None
            return _insert(c, f, leg)
        legs = [b[0] for b in built]; evs = [b[1] for b in built]
        dabble = any(l["book"] == "Dabble" for l in legs)
        if dabble and not all(l["book"] == "Dabble" for l in legs): return "error", "Dabble entries can only contain Dabble picks."
        price = None; payout = None
        if dabble:
            payout = float(p["payout"]) if p.get("payout") else None
        else:
            auto = 1.0
            for l in legs: auto *= dec_odds(l["price"])
            price = int(p["price"]) if str(p.get("price") or "").strip() not in ("", "None") else dec_to_am(auto)
        first = min(evs, key=lambda e: e["start_utc"])
        lgs = {l["league"] for l in legs}; books = {l["book"] for l in legs}
        nvs = [l["nv_prob"] for l in legs]
        fair = None if None in nvs else __import__("math").prod(nvs)
        base = dict(event_id=first["event_id"], league=lgs.pop() if len(lgs) == 1 else "multi", market="PARLAY",
                    selection=f"{len(legs)}-leg", line=None, price=price, book=books.pop() if len(books) == 1 else "Mixed",
                    player=None, quote_id=None, payout=payout, nv_prob=fair)
        if f["decision"] == "accepted":
            for e in evs:
                if datetime.now(timezone.utc) >= datetime.fromisoformat(e["start_utc"]): return "error", f"{e['away']} @ {e['home']} already started."
        st, msg = _insert(c, f, base)
        if st == "ok":
            did = c.execute("SELECT id FROM decisions WHERE idem_key=?", (f["idem_key"],)).fetchone()[0]
            for l in legs:
                c.execute("""INSERT INTO parlay_legs(decision_id,event_id,league,market,selection,line,price,book,player,quote_id,nv_prob,model_prob)
                             VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""", (did, l["event_id"], l["league"], l["market"], l["selection"], l["line"],
                             l["price"], l["book"], l["player"], l["quote_id"], l["nv_prob"], l["model_prob"]))
            msg = f"Logged {len(legs)}-leg parlay #{did} (${float(f['stake'] or 0):.2f})."
        return st, msg

def parlay_legs(c, did):
    return c.execute("SELECT *, NULL AS manual_result FROM parlay_legs WHERE decision_id=? ORDER BY id", (did,)).fetchall()

def grade_parlay(c, d):
    """Any loss = loss; pending legs = pending; push legs drop out (odds reduced); all remaining win = win.
    Returns (result, leg_results, effective_decimal or None)."""
    legs = parlay_legs(c, d["id"])
    res = []
    for l in legs:
        e = c.execute("SELECT * FROM events WHERE event_id=?", (l["event_id"],)).fetchone()
        res.append(grade(l, e))
    if d["manual_result"]: return d["manual_result"], res, None
    if "loss" in res: return "loss", res, None
    if None in res: return None, res, None
    wins = [l for l, r in zip(legs, res) if r == "win"]
    if not wins: return "push", res, None
    if d["price"] is not None and all(l["price"] is not None for l in legs):
        full = __import__("math").prod(dec_odds(l["price"]) for l in legs)
        kept = __import__("math").prod(dec_odds(l["price"]) for l in wins)
        return "win", res, dec_odds(d["price"]) * kept / full   # keeps any user-edited odds ratio
    return "win", res, None

def pnl_parlay(res, d, eff):
    if res == "loss": return -d["stake"]
    if res == "push": return 0.0
    if res == "win":
        if eff: return d["stake"] * (eff - 1)
        if d["price"] is not None: return d["stake"] * (dec_odds(d["price"]) - 1)
        if d["payout"]: return d["stake"] * (d["payout"] - 1)
    return None

def glob_studies():
    import glob as _g
    return sorted(_g.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "studies", "study-week*.json")))

# ---------- Scheduler: snapshots, Odds API budget, forecast locking & grading ----------
SCHED_SEC = int(os.environ.get("SCHED_SEC", "1200"))          # ESPN + Kalshi snapshot cadence (20 min)
OA_MONTH_CAP = int(os.environ.get("ODDS_API_MONTH_CAP", "380"))  # hard monthly ceiling (credits) incl. props
OA_DAY_CAP = int(os.environ.get("ODDS_API_DAY_CAP", "24"))
OA_MIN_REMAINING = int(os.environ.get("ODDS_API_MIN_REMAINING", "100"))
LOCK_WINDOW_MIN = int(os.environ.get("LOCK_WINDOW_MIN", "150"))
SCHED = {"started": None, "last_tick": None, "ticks": 0, "last_error": None, "last_data_update": None}

SLOG_LOCK_ATTEMPTS = int(os.environ.get("SLOG_LOCK_ATTEMPTS", "4"))

def slog(job, detail):
    # The last-resort logger must never depend on a functioning database.
    if 'error' in job or job.endswith('-empty'):
        ops_error('scheduler', job, RuntimeError(str(detail)))
    ex = None
    # Each attempt opens a fresh connection, so a BUSY_SNAPSHOT or a lock held past
    # busy_timeout gets another chance instead of silently dropping the sched_log row.
    for attempt in range(max(1, SLOG_LOCK_ATTEMPTS)):
        try:
            with db() as c:
                c.execute("INSERT INTO sched_log(at,job,detail) VALUES(?,?,?)", (datetime.now(timezone.utc).isoformat(), job, str(detail)[:500]))
            return True
        except sqlite3.OperationalError as err:
            ex = err
            if not any(s in str(err).lower() for s in ('locked', 'busy')) or attempt == max(1, SLOG_LOCK_ATTEMPTS) - 1:
                break
            time.sleep(0.5 * 2 ** attempt)
        except Exception as err:
            ex = err
            break
    ops_error('scheduler', f'sched_log:{job}: {str(detail)[:500]}', ex)
    return False

def oa_budget(c):
    now = datetime.now(PT)
    m0 = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).isoformat()
    d0 = now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).isoformat()
    month = c.execute("SELECT ifnull(sum(cost),0) FROM oa_log WHERE at>=?", (m0,)).fetchone()[0]
    day = c.execute("SELECT ifnull(sum(cost),0) FROM oa_log WHERE at>=?", (d0,)).fetchone()[0]
    qm = c.execute("SELECT v FROM meta WHERE k='oddsapi_quota'").fetchone()
    rem = json.loads(qm[0]).get("remaining") if qm else None
    return {"month": month, "day": day, "remaining": int(rem) if rem not in (None, "") else None, "month_cap": OA_MONTH_CAP, "day_cap": OA_DAY_CAP}

def paced(b):
    """Pre-start passes only while month-to-date spend is under a straight-line pace of 330 credits/month."""
    import calendar
    now = datetime.now(PT); dim = calendar.monthrange(now.year, now.month)[1]
    return b["month"] <= 330 * now.day / dim

def odds_policy(lg, manual=False):
    """Decide whether to spend ~3 credits on a game-lines snapshot for this league. Returns a reason string."""
    mode = os.environ.get("ODDS_API_AUTO", "fallback").lower()
    if mode == "off": return "disabled"
    if mode not in ("fallback", "on"): return "invalid ODDS_API_AUTO"
    key = os.environ.get("ODDS_API_KEY")
    if not key: return "no key"
    now = datetime.now(timezone.utc)
    with db() as c:
        ups = [datetime.fromisoformat(r[0]) for r in c.execute("SELECT start_utc FROM events WHERE league=? AND completed=0 AND ifnull(state,'pre')='pre'", (lg,))]
        ups = [u for u in ups if now < u < now + timedelta(hours=30)]
        if not ups: return "no upcoming games"
        if not manual and mode == "fallback":
            upcoming = c.execute("SELECT event_id,start_utc FROM events WHERE league=? AND completed=0 AND ifnull(state,'pre')='pre'", (lg,)).fetchall()
            missing = [r for r in upcoming if now < datetime.fromisoformat(r['start_utc']) < now + timedelta(hours=30)
                       and free_lines_missing(c, r['event_id'], now)]
            if not missing: return "free lines covered"
        b = oa_budget(c)
        if b["month"] + 3 > OA_MONTH_CAP or b["day"] + 3 > OA_DAY_CAP or (b["remaining"] is not None and b["remaining"] < OA_MIN_REMAINING): return f"budget hold {b}"
        last = c.execute("SELECT at FROM oa_log WHERE league=? AND kind='lines' ORDER BY id DESC LIMIT 1", (lg,)).fetchone()
        today0 = datetime.now(PT).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        n_today = c.execute("SELECT count(*) FROM oa_log WHERE league=? AND kind='lines' AND at>=?", (lg, today0.isoformat())).fetchone()[0]
    last = datetime.fromisoformat(last[0]) if last else None
    soon = min(ups)
    why = None
    if (last is None or last < today0) and datetime.now(PT).hour >= 7: why = "daily pass"
    elif timedelta(minutes=35) <= soon - now <= timedelta(minutes=110) and (last is None or now - last > timedelta(hours=3)) and n_today < 2 and paced(b): why = "pre-start pass"
    elif manual and (last is None or now - last > timedelta(hours=2)): why = "manual (>2h since last)"
    if not why: return "not due"
    refresh_oddsapi(lg, key, force=True); slog("oddsapi", f"{lg}: {why}")
    return why

def prop_lines_for(c, eid):
    rows = c.execute("""SELECT market, player, line, count(*) n FROM quotes WHERE event_id=? AND market LIKE 'PROP:%' AND pregame=1
                        GROUP BY market, player, line ORDER BY n""", (eid,)).fetchall()
    out = {}
    for r in rows: out[(r["market"][5:], norm_name(r["player"]))] = r["line"]   # most-quoted line wins (ordered by n)
    return out

def lock_forecasts():
    if not _reg: return 0
    now = datetime.now(timezone.utc); n = 0
    with db() as c:
        evs = [e for e in c.execute("SELECT * FROM events WHERE completed=0 AND ifnull(state,'pre')='pre' AND league IN ('nhl','nba','nfl')").fetchall()
               if now < datetime.fromisoformat(e["start_utc"]) <= now + timedelta(minutes=LOCK_WINDOW_MIN)]
        for e in evs:
            if c.execute("SELECT 1 FROM forecasts WHERE event_id=? AND source='app' LIMIT 1", (e["event_id"],)).fetchone(): continue
            pl = prop_lines_for(c, e["event_id"])
            for f in _reg.lock_set(e, pl):
                nv, nb, best = prop_consensus(c, e["event_id"], "PROP:" + f["market"], f["player"], f["line"]) if f["market"] != "targets6" else (None, 0, {"over": None, "under": None})
                c.execute("""INSERT OR IGNORE INTO forecasts(model,league,event_id,player,market,line,prob,mean,nv_prob,best_over,best_under,locked_at,start_utc,source,base_prob)
                             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (f["model"], e["league"], e["event_id"], f["player"], f["market"], f["line"], f["prob"], f.get("mean"),
                             nv, best["over"], best["under"], now.isoformat(), e["start_utc"], "app", f.get("base")))
                n += 1
    if n: slog("lock", f"{n} forecasts locked")
    return n

def grade_forecasts():
    n = 0; now = datetime.now(timezone.utc)
    # Fetch box scores BEFORE opening the write transaction: fetch() logs a receipt on its own
    # connection, which deadlocked against this transaction's lock (10s timeout per forecast,
    # holding master.db's write lock for hours and blocking every other writer).
    with db() as c:
        due = [dict(e) for e in c.execute("SELECT DISTINCT e.* FROM forecasts f JOIN events e ON e.event_id=f.event_id WHERE f.status='locked' AND f.source='app' AND e.completed")]
    for e in due:
        for stat, by_league in BOX.items():
            if e["league"] in by_league:
                box_stat(e, "_prefetch_", stat); break
    with db() as c:
        rows = c.execute("SELECT f.*, e.completed, e.league AS elg FROM forecasts f LEFT JOIN events e ON e.event_id=f.event_id WHERE f.status='locked'").fetchall()
        for f in rows:
            if f["source"] == "app":
                if not f["completed"]: continue
                e = c.execute("SELECT * FROM events WHERE event_id=?", (f["event_id"],)).fetchone()
                v = box_stat(e, f["player"], f["market"]) if e["event_id"] in _box else None
                if v is None:
                    if now - datetime.fromisoformat(f["start_utc"]) > timedelta(hours=36): c.execute("UPDATE forecasts SET status='void', graded_at=? WHERE id=?", (now.isoformat(), f["id"]))
                    continue
                close = None
                if f["market"] != "targets6":
                    close, _, _ = prop_consensus(c, f["event_id"], "PROP:" + f["market"], f["player"], f["line"])
                c.execute("UPDATE forecasts SET actual=?, y=?, status='graded', graded_at=?, close_nv=? WHERE id=?", (v, int(v > f["line"]), now.isoformat(), close, f["id"]))
                n += 1
            elif f["source"].startswith("study") and _reg and _reg.RT.get("nfl") and _reg.RT["nfl"].ok:
                rt = _reg.RT["nfl"]
                hit = next((r for r in rt.by.get(f["ext_id"], []) if r["gid"] == f["event_id"]), None)
                if hit: c.execute("UPDATE forecasts SET actual=?, y=?, status='graded', graded_at=? WHERE id=?", (hit["targets"], int(hit["targets"] >= 6), now.isoformat(), f["id"])); n += 1
                elif rt.rows and max(r["ko"] for r in rt.rows) > datetime.fromisoformat(f["start_utc"]) + timedelta(days=2):
                    c.execute("UPDATE forecasts SET status='void', graded_at=? WHERE id=?", (now.isoformat(), f["id"]))   # no recorded appearance = DNP, excluded
    if n: slog("grade", f"{n} forecasts graded")
    return n

def import_study(path):
    d = json.load(open(path)); issued = d["clocks"]["issued_at"]; pkg = d["package_id"]; n = 0
    with db() as c:
        for r in d["population"]["rows"]:
            pr = r["probabilities"]
            cur = c.execute("""INSERT OR IGNORE INTO forecasts(model,league,event_id,player,market,line,prob,locked_at,start_utc,source,base_prob,ext_id)
                         VALUES('nfl_wr6_study','nfl',?,?,'targets6',5.5,?,?,?,?,?,?)""", (r["game_id"], r["name"], pr["count_calibrated"], issued, r["kickoff"], "study:" + pkg, pr.get("prior_hit_rate"), r["player_id"]))
            n += cur.rowcount
    return n

def update_data():
    """Daily incremental pulls for model features (free public sources)."""
    from models import fetch_data as fd
    import glob as _g
    done = {}
    try:
        cur = sorted(os.path.basename(f)[:-5] for f in _g.glob(os.path.join(fd.RAW, "nhl_box", "2026*.json")))
        last = int(cur[-1][-4:]) if cur else 0
        ids = [f"202602{n:04d}" for n in range(max(1, last - 30), last + 60)]
        done["nhl"] = sum(fd.nhl_one(g) == "ok" for g in ids)
    except Exception as ex: done["nhl"] = f"err {ex}"
    try:
        from datetime import date as _d
        # Wave27: 3-day lookback silently lost 45 2026-27 games when the scheduler was down (stale last-10 baselines).
        days = [_d.today() - timedelta(days=i) for i in range(0, int(os.environ.get("NBA_BOX_LOOKBACK_DAYS", "14")))]
        games = [g for d in days for g in fd.nba_day(d)]
        done["nba"] = sum(fd.nba_one(g) == "ok" for g in games)
    except Exception as ex: done["nba"] = f"err {ex}"
    try:
        fd.update_nfl_csvs(raw_dir=fd.RAW, year=datetime.now().year)
        done["nfl"] = "ok"
    except Exception as ex: done["nfl"] = f"err {ex}"
    if _reg:
        st = _reg.load()
        for lg, ok in st.items():
            if ok: MODELS[lg] = _reg.make_model_fn(lg)
        MODEL_STATUS.update(st)
    SCHED["last_data_update"] = datetime.now(timezone.utc).isoformat(); slog("data", done)
    with db() as c: c.execute("INSERT OR REPLACE INTO meta VALUES('last_data_update',?)", (SCHED["last_data_update"],))
    return done

V2_PRED = os.environ.get("V2_PREDICT", "1") == "1"
def run_v2_predictions(days=(0, 1)):
    """Offline v2 models (numpy/xgboost/lightgbm) run as subprocesses; the web app only reads their JSON output.
    If those packages are missing (e.g. a plain Mac python), this fails softly and v1 stdlib models are used."""
    import subprocess, sys
    base = os.path.dirname(os.path.abspath(__file__)); res = {}
    for d in ("nhl", "nba", "nfl", "games"):
        script = os.path.join(base, "models", "v2", d, "predict_daily.py")
        if not os.path.exists(script): continue
        for off in days:
            day = (datetime.now(PT).date() + timedelta(days=off)).isoformat()
            try:
                p = subprocess.run([sys.executable, script, "--date", day], cwd=base, capture_output=True, text=True, timeout=1200)
                res[f"{d}:{day}"] = "ok" if p.returncode == 0 else f"rc{p.returncode} {(p.stderr or p.stdout).strip().splitlines()[-1][:120] if (p.stderr or p.stdout).strip() else ''}"
            except Exception as ex: res[f"{d}:{day}"] = f"err {ex}"[:140]
    slog("v2-predict", res); SCHED["last_v2"] = datetime.now(timezone.utc).isoformat()
    return res

def poll_news():
    now = datetime.now(timezone.utc).isoformat()
    with db() as c:
        last=c.execute("SELECT v FROM meta WHERE k='last_news_poll'").fetchone()
        if last and (datetime.fromisoformat(now)-datetime.fromisoformat(last[0])).total_seconds()<900: return
        c.execute("INSERT OR REPLACE INTO meta VALUES('last_news_poll',?)",(now,))
    for lg in ('nba','nhl','nfl'):
        url=f'https://site.api.espn.com/apis/site/v2/sports/{LEAGUES[lg][0]}/injuries'
        try:
            data,_,seen=fetch(url)
            with db() as c:
                for group in data.get('injuries',[]):
                    team=group.get('displayName') or group.get('team',{}).get('displayName','')
                    for injury in group.get('injuries',[]):
                        player=injury.get('athlete',{}).get('displayName','')
                        status=injury.get('status','')
                        if isinstance(status,dict): status=status.get('name','')
                        if not player or not status: continue
                        detail=injury.get('longComment') or injury.get('shortComment') or ''
                        sha=hashlib.sha256(json.dumps([player,status]).encode()).hexdigest()
                        prev=c.execute('SELECT sha FROM news_log WHERE league=? AND player=? ORDER BY id DESC LIMIT 1',(lg,player)).fetchone()
                        if not prev or prev[0]!=sha:
                            c.execute('INSERT INTO news_log(league,source,kind,team,player,status,detail,first_seen,sha) VALUES(?,?,?,?,?,?,?,?,?)',(lg,url,'injury',team,player,status,detail,seen,sha))
        except Exception as ex: slog('news-error',f'{lg} {ex}')

def tick():
    # Free paper captures/grading must not depend on completion of other jobs.
    import pregame_freeze
    pregame_freeze.freeze_early_season_spreads(sys.modules[__name__])
    poll_news()
    for lg in LEAGUES:
        try: refresh(lg, force=True)
        except Exception as ex: slog("snapshot-error", f"{lg} {ex}")
        try: odds_policy(lg)
        except Exception as ex: slog("oddsapi-error", f"{lg} {ex}")
    from paper_leads import generate as generate_paper_leads
    generate_paper_leads(sys.modules[__name__])
    try:
        import pinnacle_dabble_paper; pinnacle_dabble_paper.generate(sys.modules[__name__])  # paper:pinnacle_vs_dabble (R3 idea 3), pregame only
    except Exception as ex: slog("pinnacle-dabble-paper-error", str(ex))
    # Pregame freezes have their own minute loop. News/network/iteration work
    # here must not delay them or start a second concurrent freeze pass.
    try:
        import gap_scan; gap_scan.tick(sys.modules[__name__])  # paper:gap_scan, every 5 min, stored quotes only
    except Exception as ex: slog("gap-scan-error", str(ex))
    edge_log.capture_close(sys.modules[__name__])
    lock_forecasts(); grade_forecasts(); grade_tickets(); cappers.grade(sys.modules[__name__])
    try:
        import outside_models.collector as oc
        oc.run(sys.modules[__name__])
    except Exception as ex: slog('outside-models-error', str(ex))
    try:
        from models.nhl_r2 import capture as nhl_r2_capture
        threading.Thread(target=nhl_r2_capture.run, daemon=True).start()  # daily, lock-guarded, ~2 min of polite fetches
    except Exception as ex: slog('nhl-r2-capture-error', str(ex))
    local = datetime.now(PT)
    with db() as c: last_iteration = c.execute("SELECT v FROM meta WHERE k='last_iteration'").fetchone()
    if local.hour >= 8 and (not last_iteration or last_iteration[0] != local.date().isoformat()):
        from models.iterate import run_iteration
        run_iteration(sys.modules[__name__])
        with db() as c: c.execute("INSERT OR REPLACE INTO meta VALUES('last_iteration',?)", (local.date().isoformat(),))
    with db() as c: r = c.execute("SELECT v FROM meta WHERE k='last_data_update'").fetchone()
    if not r or datetime.now(timezone.utc) - datetime.fromisoformat(r[0]) > timedelta(hours=20):
        update_data(); grade_forecasts()
        if V2_PRED: threading.Thread(target=run_v2_predictions, daemon=True).start()
    SCHED["last_tick"] = datetime.now(timezone.utc).isoformat(); SCHED["ticks"] += 1

_SCHED_PULSE = Pulse('scheduler-bulk', SCHED_SEC)


def scheduler_tick():
    """A failed tick or database-backed error logger must not kill scheduling."""
    ok, _ = _SCHED_PULSE.run(tick)
    if not ok:
        SCHED["last_error"] = _SCHED_PULSE.state.get('error')
        try:
            slog("tick-error", SCHED["last_error"])
        except Exception as log_ex:
            ops_error('scheduler', 'scheduler logging failed', log_ex)
    else:
        SCHED["last_error"] = None
        try:
            slog('tick', f'completed bulk tick {SCHED["ticks"]}')
        except Exception as log_ex:
            ops_error('scheduler', 'scheduler logging failed', log_ex)
    return ok


def scheduler_loop():
    threading.Thread(target=feeds.scheduler_loop, args=(sys.modules[__name__],), daemon=True, name='direct-feeds').start()
    SCHED["started"] = datetime.now(timezone.utc).isoformat()
    time.sleep(5)
    def bulk():
        while True:
            scheduler_tick()
            time.sleep(SCHED_SEC)
    threading.Thread(target=bulk, daemon=True, name='scheduler-bulk').start()
    def pregame():
        import pregame_freeze
        pregame_freeze.run(sys.modules[__name__], include_paper=False, raise_errors=True)
        slog('pregame-tick', 'completed pregame pass')
    ops_loop('scheduler', pregame, interval=60)

# ---------- rendering ----------
E = html.escape
def fmt_price(p): return "—" if p is None else (f"+{p}" if p > 0 else str(p))
def usd(x, sign=False): return (("+" if x > 0 else "−" if x < 0 else "") if sign else ("−" if x < 0 else "")) + f"${abs(x):,.2f}"
def pct(p): return "—" if p is None else f"{p*100:.1f}%"
def pt(iso): return datetime.fromisoformat(iso).astimezone(PT).strftime("%a %b %-d · %-I:%M %p PT")
def pt_time(iso): return datetime.fromisoformat(iso).astimezone(PT).strftime("%-I:%M %p PT")
def stat_name(k): return k.replace("player_", "").replace("batter_", "").replace("pitcher_", "P ").replace("_", " ").title()
def bookkey(b): return (b.lower() != "kalshi", b.lower() != "bovada", b)
def lg_name(l): return LEAGUES[l][1] if l in LEAGUES else "Multi"
LG_ICON = {"mlb": "⚾", "nfl": "🏈", "nba": "🏀", "nhl": "🏒"}
def leg_attr(d): return E(json.dumps(d), quote=True)

def trust_badge(rs):
    if not rs: return '<span class="badge ok" title="Event id, book, both sides, pregame timestamp and source receipt all present">Verified line</span>'
    return f'<span class="badge warn" title="Missing: {E(", ".join(rs))}">Incomplete data</span>'

def page(title, body, active="", sub=""):
    ASSET_V = int(max(os.path.getmtime(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", f)) for f in ("app.css", "app.js")))
    import picks_view
    items = [("home", "/", "⌂", "Home"), ("best20", "/best20", "◎", "Best 20"), ("top50", "/top50", "★", "Lists"), ("track", "/track", "▥", "Tracking"), ("kalshi", "/kalshi", "◆", "Kalshi"), ("moves", "/moves", "↕", "Line moves"), ("picks", "/picks", "◎", "Picks"), ("gaps", "/gaps", "△", "Gaps"), ("tickets", "/picks?tickets=1", "▤", "Tickets"), ("games", "/games", "◷", "Games"), ("lab", "/lab", "◈", "Models"), ("unders", "/unders", "▽", "Unders"), ("calibration", "/calibration", "◉", "Calibration"), ("paper", "/paper", "▧", "Paper"), ("placeable", "/placeable", "◇", "Placeable"), ("hc", "/hc", "◆", "High-confidence"), ("bankroll", "/bankroll", "▥", "Bankroll"), ("outside", "/outside", "↗", "Outside"), ("cappers", "/cappers", "♧", "Cappers"), ("ledger", "/ledger", "▥", "Ledger"), ("status", "/status", "◉", "Status")]
    nav = "".join(f'<a class="{"on" if active==k else ""}" href="{h}"><span class=ic>{i}</span><span>{t}</span></a>' for k, h, i, t in items)
    nav += '<button data-drawer="moreNav">More</button>'
    bottom = "".join(f'<a class="{"on" if active==k else ""}" href="{h}"><span class=ic>{i}</span>{t}</a>' for k,h,i,t in items[:4]) + '<button data-drawer="moreNav"><span class=ic>☰</span>More</button>'
    evidence = E(picks_view.closing_evidence()['banner'])
    from ui_read_data import read_db
    exp = exp2 = lim = quota = None
    try:
        with read_db(DB) as c:
            c.row_factory = sqlite3.Row
            today = datetime.now(PT).date()
            exp = exposure(c, today)
            exp2 = exposure(c, today + timedelta(days=1))
            lim = get_limit(c)
            qm = c.execute("SELECT v FROM meta WHERE k='oddsapi_quota'").fetchone()
        quota = json.loads(qm[0]).get("remaining") if qm else None
    except (sqlite3.Error, OSError, ValueError, TypeError, AttributeError):
        exp = exp2 = lim = None
    exposure_text = (f"Today {usd(exp)} · Tmrw {usd(exp2)} <span class=muted>/ {usd(lim)}</span>"
                     if exp is not None else "Exposure unavailable · stored database busy or missing")
    barw = min(100, max(exp, exp2) / lim * 100) if lim else 0
    return f"""<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{E(title)} · Master Betting</title><link rel=stylesheet href="/static/app.css?v={ASSET_V}"></head><body>
<header class=top><div class=brand><div class=logo>MB</div><div><div class=bt>Master Betting</div><div class=bs>Analytics &amp; tracking · no wagering</div></div></div>
<nav class=pills aria-label="Main navigation">{nav}</nav><span class=mobile-title>{E(title)}</span>
<button class=expo id=openSettings title="Daily exposure — click to change limit"><div class=el>{exposure_text}</div><div class=bar><i style="width:{barw:.0f}%"></i></div></button></header>
<main><div class=evidence-strip><span class="badge paper">PAPER</span> · no model has beaten closing lines yet<details><summary>Evidence</summary>{evidence}</details></div>{sub}{body}</main>
<nav class=bottom>{bottom}</nav>
<template id=moreNav><h2>More</h2><div class=more-links><a href=/kalshi>Kalshi plan</a><a href=/moves>Line moves</a><a href=/picks>Picks (all)</a><a href=/top50?list=alt50>Alt 50</a><a href=/status>Health / Status</a><a href=/games>Games</a><a href=/gaps>Gaps</a><a href=/lab>Models / Lab</a><a href=/placeable>Placeable</a><a href=/hc>High-confidence</a><a href=/outside>Outside</a><a href=/cappers>Cappers</a><a href=/ledger>Ledger</a><a href=/unders>Unders</a><a href=/calibration>Calibration</a><a href=/paper>Paper / CLV</a><a href=/bankroll>PAPER Bankroll</a></div></template>
<dialog id=drawer class=drawer><button class=x data-close-drawer aria-label="Close details">✕</button><div id=drawerContent></div></dialog>
<button class=slipfab id=slipFab>Bet slip <b id=slipCount>0</b></button>
<aside class=slip id=slip aria-hidden=true><div class=sliphead><div><div class=st>Bet slip</div><div class=muted id=slipMode>Add picks from any game</div></div><button class=x id=slipClose aria-label=Close>✕</button></div>
<div id=slipLegs class=sliplegs></div><div id=slipCalc class=calc></div>
<form id=slipForm class=slipform><div class=seg id=decSeg><label><input type=radio name=decision value=accepted checked><span>Accept</span></label><label><input type=radio name=decision value=rejected><span>Reject</span></label><label><input type=radio name=decision value=skip><span>Skip</span></label></div>
<div class=fields><label>Stake ($)<input name=stake type=number step=0.01 min=0 value=10 inputmode=decimal></label>
<label id=priceWrap>Combined odds<input name=price type=number step=1 placeholder=auto></label>
<label id=payoutWrap>Payout multiplier<input name=payout type=number step=0.01 min=1 placeholder="e.g. 3.0"></label></div>
<label class=full>Notes<input name=notes placeholder="Why this pick, entry id, etc."></label>
<div id=slipMsg class=slipmsg></div><div class=row2><button type=button class=ghost id=slipClear>Clear</button><button class=primary id=slipSubmit>Log pick</button></div>
<div class=muted tiny>Tracking only — nothing is placed with any book. Exposure limit {usd(lim) if lim is not None else "unavailable"}/day.</div></form></aside>
<div class=scrim id=scrim></div>
<dialog id=settings><form method=post action=/settings><h3>Settings</h3><input type=hidden name=back value="/">
<label>Daily exposure limit ($)<input name=limit type=number step=1 min=0 value="{format(lim, "g") if lim is not None else ""}"></label>
<p class=muted>Odds API credits left: {quota if quota is not None else "n/a"} · cached 30 min, props on demand only.</p>
<div class=row2><button type=button class=ghost onclick="this.closest('dialog').close()">Cancel</button><button class=primary>Save</button></div></form></dialog>
<script src="/static/app.js?v={ASSET_V}"></script></body></html>"""

def team_row(e, side):
    nm = e[side]; logo = e[f"{side}_logo"]; sc = e[f"{side}_score"]
    img = f'<img src="{E(logo)}" alt="" loading=lazy>' if logo else f'<span class=tl>{E(nm[:1])}</span>'
    ab = e[f"{side}_abbr"] or nm[:3]
    return f'<div class=team>{img}<span class=tn><span class=full>{E(nm)}</span><span class=abbr>{E(ab)}</span></span>{"" if sc is None else f"<b class=sc>{sc}</b>"}</div>'

def market_summary(qs, e):
    by = {(q["book"], q["market"], q["selection"], q["line"]): q for q in qs}
    pair_of = lambda q: by.get((q["book"], q["market"], OPP[q["selection"]], opp_line(q["market"], q["line"])))
    groups = {}
    for q in qs: groups.setdefault((q["market"], q["selection"], q["line"]), []).append(q)
    out = {}
    for m in ("ML", "SPREAD", "TOTAL"):
        cands = {l: g for (mm, s_, l), g in groups.items() if mm == m and s_ in ("away", "over")}
        if not cands: continue
        def score_line(l):
            g = cands[l]; nk = [q for q in g if q["book"] != "Kalshi"]; k = [q for q in g if q["book"] == "Kalshi"]
            return (len(nk), -abs(implied(k[0]["price"]) - .5) if k else -1)
        l0 = max(cands, key=score_line)
        for s_ in (("over", "under") if m == "TOTAL" else ("away", "home")):
            l = l0 if s_ in ("away", "over") else opp_line(m, l0)
            g = groups.get((m, s_, l), [])
            if not g: continue
            best = max(g, key=lambda q: -implied(q["price"]))
            nvs = [novig(q["price"], p["price"])[0] for q in g if (p := pair_of(q)) and q["book"] != "Kalshi"]
            k = next((q for q in g if q["book"] == "Kalshi"), None)
            kp = pair_of(k) if k else None
            out[(m, s_)] = dict(line=l, best=best, n=len(g), cons=(sum(nvs)/len(nvs) if nvs else None), nbk=len(nvs),
                                kal=k, kal_nv=(novig(k["price"], kp["price"])[0] if kp else None),
                                rs=qualified(best, pair_of(best), e["event_id"]), model=model_prob(e, m, s_, l))
    return out, pair_of

def side_label(e, m, s_): return (e["home"] if s_ == "home" else e["away"]) if m != "TOTAL" else s_.title()
def line_fmt(m, l): return "" if l is None else (f"{l:+g}" if m == "SPREAD" else (f"{l:g}" if m != "TOTAL" else f"{l:g}"))

def odds_btn(e, m, s_, info, q=None, kal=False):
    q = q or info["best"]; nv = info["kal_nv"] if kal else info["cons"]
    ev = (nv * dec_odds(q["price"]) - 1) if nv and e["state"] == "pre" and q["pregame"] else None  # no edge on live/stale lines
    lt = ("O " if s_ == "over" else "U " if s_ == "under" else "") + line_fmt(m, info["line"])
    leg = dict(q=q["id"], ev=e["event_id"], league=e["league"], start=e["start_utc"], kind="line",
               title=f"{side_label(e, m, s_)} {m.replace('ML', 'Moneyline').title() if m != 'ML' else 'Moneyline'} {lt}".strip(),
               sub=f"{e['away']} @ {e['home']} · {q['book']}", price=q["price"], nv=nv, model=info["model"])
    edge_log.surface(sys.modules[__name__],[dict(league=e['league'],event_id=e['event_id'],start_utc=e['start_utc'],player=None,market=m,selection=s_,line=info['line'],book=q['book'],price=q['price'],p_model=info['model'],p_market=nv)],'game prices')
    chips = ""
    if ev is not None and ev > 0.005: chips += f'<span class="chip edge" title="Best price vs power-method no-vig consensus (Kalshi prices include estimated taker fee)">+{ev*100:.1f}%</span>'
    elif nv is not None: chips += f'<span class=chip title="No-vig probability">{nv*100:.0f}%</span>'
    with db() as c:
        _, moved = app_picks.movement(sys.modules[__name__], c, q)
    if moved is not None and abs(moved) >= .02: chips += f'<span class="chip model">moved {moved*100:+.1f} pts</span>'
    cls = "ob kal" if kal else "ob"
    star = '' if kal else (f'<span class=bk title="Best available price">★ {E(q["book"])}</span>' if info["n"] > 1 else f'<span class=bk>{E(q["book"])}</span>')
    return f'<button class="{cls}" data-leg="{leg_attr(leg)}"><span class=ln>{E(lt) or "&nbsp;"}</span><span class=pr>{fmt_price(q["price"])}</span>{star}<span class=chips>{chips}</span></button>'

def live_game_panel(e):
    """Shared Games / prop-detail panel; ESPN state plus existing local evidence."""
    if e['league'] != 'nba' or e['state'] != 'in':
        return ''
    from research.live_snipe.live_state import fetch_live_state
    try:
        state = fetch_live_state(e['event_id'])
    except (ValueError, KeyError, TypeError, OSError):
        return '<div class="empty sm">Live state unavailable</div>'
    from research.live_snipe.select_combo import candidates_live
    from ui_games import render_live_game
    try:
        candidates = candidates_live()
    except (OSError, ValueError, KeyError, TypeError):
        candidates = []
    game = f"{e['away_abbr']}@{e['home_abbr']}"
    # Existing snapshots only; rendering never requests news.
    with db() as c:
        notes = c.execute("SELECT player,status,detail,first_seen FROM news_log WHERE league=? AND kind='injury' "
                          "AND team IN (?,?) ORDER BY first_seen DESC LIMIT 100",
                          (e['league'], e['home'], e['away'])).fetchall()
    injuries = {}
    for note in notes:
        injuries.setdefault(note['player'], f"{note['status']}: {note['detail']} (cached {note['first_seen']})")
    state = dict(state, injuries=injuries)
    return render_live_game(state, [leg for leg in candidates if leg.get('game') == game])


def game_card(c, e, full=False):
    qs = latest_quotes(c, e["event_id"])
    live = e["state"] == "in"; done = bool(e["completed"])
    stat = f'<span class="live">● LIVE</span> {E(e["status"])}' if live else (E(e["status"]) if done else pt(e["start_utc"]))
    out = [f'<article class=game data-league="{e["league"]}"><div class=gh><span class=lgchip>{LG_ICON[e["league"]]} {lg_name(e["league"])}</span><span class=gt>{stat}</span></div>']
    if full:
        out.append(live_game_panel(e))
    elif e["state"] == "in" and e["league"] == "nba":
        out.append(f'<a class=propslink href="/games/{e["event_id"]}">Load live box &amp; candidates</a>')
    if not qs:
        out.append(f'<div class=teams>{team_row(e,"away")}{team_row(e,"home")}</div><div class="empty sm">{"Final — lines closed" if done else "No lines posted yet"}</div></article>')
        return "".join(out)
    summ, pair_of = market_summary(qs, e)
    out.append('<div class=grid><div class=gl></div><div class=gl>Spread</div><div class=gl>Moneyline</div><div class=gl>Total</div>')
    for s_, ts in (("away", "over"), ("home", "under")):
        out.append(team_row(e, s_))
        for m, ss in (("SPREAD", s_), ("ML", s_), ("TOTAL", ts)):
            info = summ.get((m, ss))
            out.append(odds_btn(e, m, ss, info) if info else '<div class="ob na">—</div>')
    out.append('</div>')
    kal = [(m, ss, summ[(m, ss)]) for m, ss in (("ML", "away"), ("ML", "home"), ("SPREAD", "away"), ("SPREAD", "home"), ("TOTAL", "over"), ("TOTAL", "under")) if (m, ss) in summ and summ[(m, ss)]["kal"]]
    if kal:
        out.append('<div class=kalrow><span class=kalt>Kalshi</span><div class=kalbtns>')
        for m, ss, info in kal:
            k = info["kal"]; inf = dict(info, line=k["line"])
            lab = (e["away_abbr"] if ss == "away" else e["home_abbr"]) if m != "TOTAL" else ""
            out.append(odds_btn(e, m, ss, inf, q=k, kal=True).replace('<span class=ln>', f'<span class=ln>{E(lab or "")} ', 1))
        out.append('</div></div>')
    bovada = [q for q in qs if q["book"].lower() == "bovada"]
    if bovada:
        out.append('<div class=kalrow><span class=kalt>Bovada</span><div class=kalbtns>')
        for q in bovada:
            info = dict(line=q["line"], best=q, cons=quote_nv(c,q), n=1, model=model_prob(e,q["market"],q["selection"],q["line"]))
            out.append(odds_btn(e,q["market"],q["selection"],info,q=q))
        out.append('</div></div>')
    rs_all = [i["rs"] for i in summ.values()]
    worst = next((r for r in rs_all if r), [])
    books = sorted({q["book"] for q in qs}, key=bookkey)
    out.append(f'<div class=gf>{trust_badge(worst)}<span class=muted>{len(books)} sources</span>'+('<button class=link data-toggle>More lines ▾</button>' if full else '')+'</div>')
    rows = []
    for q in sorted(qs if full else [], key=lambda q: (q["market"], bookkey(q["book"]), q["line"] or 0, q["selection"])):
        pair = pair_of(q); nv = novig(q["price"], pair["price"])[0] if pair else None
        leg = dict(q=q["id"], ev=e["event_id"], league=e["league"], start=e["start_utc"], kind="line",
                   title=f"{side_label(e, q['market'], q['selection'])} {q['market'].title() if q['market']!='ML' else 'Moneyline'} {line_fmt(q['market'], q['line'])}".strip(),
                   sub=f"{e['away']} @ {e['home']} · {q['book']}", price=q["price"], nv=nv, model=None)
        rows.append(f"<tr><td>{E(q['book'])}</td><td>{q['market'].title() if q['market']!='ML' else 'ML'}</td><td>{E(side_label(e, q['market'], q['selection']))}</td><td>{line_fmt(q['market'], q['line'])}</td>"
                    f"<td><button class='mini' data-leg=\"{leg_attr(leg)}\">{fmt_price(q['price'])}</button></td><td>{pct(nv)}</td><td>{trust_badge(qualified(q, pair, e['event_id']))}</td>"
                    f"<td class='tech'>{E(q['fetched_at'][:19].replace('T',' '))}Z · {E((q['sha256'] or '')[:10])}</td></tr>")
    if not full:
        out.append(f'<a class=propslink href="/games/{e["event_id"]}">More lines →</a>')
    else:
        out.append(f'<div class=more hidden><div class=tw><table><thead><tr><th>Book</th><th>Mkt</th><th>Side</th><th>Line</th><th>Price</th><th>No-vig</th><th>Data</th><th class=tech>Receipt</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
               f'<label class=techtoggle><input type=checkbox data-tech> Show technical details (fetch time, receipt hash)</label></div>')
    if not done:
        out.append(f'<a class=propslink href="/props/{e["event_id"]}">🎯 Player props &amp; Dabble picks →</a>')
    out.append('</article>')
    return "".join(out)

@request_data.scoped
def league_view(lg, flash=""):
    cache = getattr(league_view, '_cache', {})
    with db() as c:
        revision = (DB, lg, datetime.now(PT).date().isoformat(), tuple((r['event_id'], r['state'], r['completed'], r['start_utc'] <= datetime.now(timezone.utc).isoformat()) for r in c.execute('SELECT event_id,state,completed,start_utc FROM events ORDER BY event_id')))
    saved = cache.get(revision)
    if saved and time.monotonic()-saved[0] < 90 and not flash: return saved[1]
    leagues = [lg] if lg else list(LEAGUES)
    today = datetime.now(PT).date(); body = [flash]
    with db() as c:
        sub = f'<div class=toolbar><h1>{"All leagues" if not lg else LG_ICON[lg] + " " + lg_name(lg)}</h1><span class=muted>Today &amp; tomorrow · Pacific time</span><form method=post action=/refresh><input type=hidden name=lg value="{lg or ""}"><button class=ghost>↻ Refresh</button></form></div>'
        for l in leagues:
            evs = [e for e in c.execute("SELECT * FROM events WHERE league=? ORDER BY completed, start_utc", (l,)).fetchall()
                   if datetime.fromisoformat(e["start_utc"]).astimezone(PT).date() in (today, today + timedelta(days=1))]
            if not lg: body.append(f'<h2 class=sec>{LG_ICON[l]} {lg_name(l)} <span class=muted>{len(evs)} games</span></h2>')
            if not evs: body.append(f'<div class=empty>No {lg_name(l)} games today or tomorrow. The stored schedule may be empty or the league may be off; check Models for snapshot/backoff status and retry after the next recorder pass.</div>'); continue
            body.append('<div class=games>' + "".join(game_card(c, e) for e in evs) + '</div>')
    chips = '<div class=filter-chips>' + ''.join(f'<a class=chip href="{("/league/"+k) if k else "/games"}">{k.upper() or "All sports"}</a>' for k in ('',*LEAGUES)) + '</div>'
    result = page(lg_name(lg) if lg else "Games", chips+"".join(body), "games", sub)
    if not flash:
        cache[revision] = (time.monotonic(), result)
        league_view._cache = dict(list(cache.items())[-8:])
    return result

def props_view(eid, flash=""):
    with db() as c:
        e = c.execute("SELECT * FROM events WHERE event_id=?", (eid,)).fetchone()
        if not e: return page("Props", '<div class=empty>Unknown game</div>')
        lg = e["league"]
        rows = c.execute("""SELECT * FROM quotes WHERE event_id=? AND market LIKE 'PROP:%' AND receipt_id=(SELECT max(receipt_id) FROM quotes WHERE event_id=? AND market LIKE 'PROP:%')""", (eid, eid)).fetchall()
        rc = c.execute("SELECT fetched_at FROM quotes WHERE event_id=? AND market LIKE 'PROP:%' ORDER BY id DESC LIMIT 1", (eid,)).fetchone()
        props = {}
        for r in rows: props.setdefault((r["market"], r["player"], r["line"]), []).append(r)
        main = {}
        for (m, p, l), g in props.items():
            if (m, p) not in main or len(g) > len(props[main[(m, p)]]): main[(m, p)] = (m, p, l)
        last = f"Updated {pt(rc[0])}" if rc else "Not loaded yet"
        hdr = (f'<div class="card hero"><div class=teams2>{team_row(e,"away")}<span class=at>@</span>{team_row(e,"home")}</div><div class=muted>{pt(e["start_utc"])} · {lg_name(lg)}</div>'
               f'<form method=post action=/props/{eid}/load class=loadrow><button class=primary>Load sportsbook props</button><span class=muted>{last} · uses ~{len(PROP_MARKETS[lg]) * (2 if props_regions()=="us,us_dfs" else 1)} Odds API credits (US + DFS doubles cost when PROPS_DFS=1), cached 30 min</span></form></div>')
        hdr += live_game_panel(e)
        stats = "".join(f'<button class=fchip data-stat="{k}">{stat_name(k)}</button>' for k in PROP_MARKETS[lg])
        mnote = ""
        tools = mnote + f'<div class=filters><input id=psearch type=search placeholder="Search player…" autocomplete=off><div class=fchips><button class="fchip on" data-stat="">All</button>{stats}</div></div>'
        custom = f'''<details class="card custom"><summary>＋ Add a custom Dabble pick</summary><form id=customPick data-ev="{eid}" data-league="{lg}" data-start="{e['start_utc']}" data-game="{E(e['away'] + ' @ ' + e['home'])}" class=cform>
<input name=player placeholder="Player name" required><select name=stat>{"".join(f"<option value={k}>{stat_name(k)}</option>" for k in PROP_MARKETS[lg])}</select>
<input name=line type=number step=0.5 placeholder=Line required><select name=side><option value=over>More</option><option value=under>Less</option></select><button class=primary>Add to slip</button></form></details>'''
        from engine import injury_gate
        injury = injury_gate.load()
        cards = []
        for (m, p) in sorted(main, key=lambda k: (k[1] or "", k[0])):
            injury_fields = injury.fields(dict(league=lg, player=p, start_utc=e['start_utc']))
            if injury_fields.get('injury_blocked'): continue
            l = main[(m, p)][2]
            nv, n, best = prop_consensus(c, eid, m, p, l)
            mp = model_prob(e, m, "over", l, p)
            btns = ""
            for side, lab in (("over", "More"), ("under", "Less")):
                pr = None if nv is None else (nv if side == "over" else 1 - nv)
                ms = model_prob(e, m, side, l, p)
                leg = dict(kind="dabble", ev=eid, league=lg, start=e["start_utc"], player=p, stat=m[5:], line=l, side=side,
                           title=f"{p} {lab} {l:g} {stat_name(m[5:])}", sub=f"{e['away']} @ {e['home']} · Dabble", price=None, nv=pr, model=ms, model_incumbent=mp if side == "over" else (None if mp is None else 1 - mp))
                edge_log.surface(sys.modules[__name__],[dict(league=lg,event_id=eid,start_utc=e['start_utc'],player=p,market=m,selection=side,line=l,book='Dabble',price=None,p_model=ms,p_market=pr)],'props')
                chip = ""
                btns += f'<button class="ob pp" data-leg="{leg_attr(leg)}"><span class=ln>{lab} {l:g}</span><span class=pr>{pct(pr)}</span><span class=bk>books {fmt_price(best[side])}</span>{chip}</button>'
            cards.append(f'<div class=prop data-player="{E((p or "").lower())}" data-stat="{m[5:]}"><div><div class=pn>{E(p or "")}</div><div class=muted>{E('; '.join(injury_fields.get('injury_flags', [])))}</div><div class=muted>{stat_name(m[5:])} · {n} books (no-vig)</div></div><div class=pbtns>{btns}</div></div>')
        lst = f'<div class=props>{"".join(cards)}</div>' if cards else '<div class=empty>No sportsbook props loaded yet. Load them above (on demand) or add a custom Dabble pick.</div>'
    return page("Props", flash + hdr + tools + custom + lst, lg)

def chart_svg(points):
    if len(points) < 2: return '<div class="empty sm">P/L chart appears after two graded picks.</div>'
    W, H, P = 640, 180, 24
    ys = [0] + [y for _, y in points]; lo, hi = min(ys), max(ys); rng = (hi - lo) or 1
    xy = [(P + i * (W - 2*P) / (len(ys) - 1), H - P - (y - lo) / rng * (H - 2*P)) for i, y in enumerate(ys)]
    path = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(xy))
    zy = H - P - (0 - lo) / rng * (H - 2*P); col = "#34d399" if ys[-1] >= 0 else "#f87171"
    return (f'<svg viewBox="0 0 {W} {H}" class=chart><line x1={P} x2={W-P} y1={zy:.1f} y2={zy:.1f} class=zero />'
            f'<path d="{path} L{xy[-1][0]:.1f},{zy:.1f} L{xy[0][0]:.1f},{zy:.1f} Z" fill="{col}" opacity=.12 /><path d="{path}" stroke="{col}" fill=none stroke-width=2.5 />'
            f'<text x={W-P} y=16 text-anchor=end class=ct>{usd(ys[-1], True)}</text></svg>')

def leg_text(c, l):
    e = c.execute("SELECT * FROM events WHERE event_id=?", (l["event_id"],)).fetchone()
    m = l["market"]
    if m.startswith("PROP:"): return f"{l['player']} {'More' if l['selection']=='over' else 'Less'} {l['line']:g} {stat_name(m[5:])}", e
    lab = side_label(e, m, l["selection"]) if e else l["selection"]
    return f"{lab} {'ML' if m=='ML' else m.title()} {line_fmt(m, l['line'])}".strip(), e

def ledger_view(flash="", fl_league="", fl_source=""):
    for l in LEAGUES: refresh(l)
    with db() as c:
        ds = c.execute("SELECT * FROM decisions ORDER BY id DESC").fetchall()
        sources = sorted({d["book"] for d in ds}, key=bookkey)
        items, graded = [], []
        tot = staked = 0.0; wins = losses = pushes = pending = 0; clvs = []
        for d in ds:
            if fl_league and d["league"] != fl_league: continue
            if fl_source and d["book"] != fl_source: continue
            live = d["superseded_by"] is None
            e = c.execute("SELECT * FROM events WHERE event_id=?", (d["event_id"],)).fetchone()
            legs_html = ""; extra = ""
            if d["market"] == "PARLAY":
                res, lres, eff = grade_parlay(c, d) if d["decision"] == "accepted" and live else (None, [], None)
                pl = pnl_parlay(res, d, eff) if res else None
                legs = parlay_legs(c, d["id"]); same = len({l["event_id"] for l in legs}) < len(legs)
                li = []
                for i, l in enumerate(legs):
                    t, _ = leg_text(c, l); r = lres[i] if i < len(lres) else None
                    li.append(f'<li><span class="dot {r or ""}"></span>{E(t)} <span class=muted>{E(l["book"])} {fmt_price(l["price"]) if l["price"] is not None else ""} · fair {pct(l["nv_prob"])}</span></li>')
                legs_html = f'<ul class=legs>{"".join(li)}</ul>'
                title = f'{len(legs)}-leg parlay' + (' <span class="chip warn" title="Legs from the same game are usually correlated; fair probability may be off">same-game</span>' if same else "")
                pricet = fmt_price(d["price"]) if d["price"] is not None else (f"{d['payout']:g}×" if d["payout"] else "—")
                if d["nv_prob"] and (d["price"] is not None or d["payout"]):
                    mult = dec_odds(d["price"]) if d["price"] is not None else d["payout"]
                    extra = f'fair {pct(d["nv_prob"])} · edge {(d["nv_prob"]*mult-1)*100:+.1f}%'
                game = "Multiple games" if len({l["event_id"] for l in legs}) > 1 else (E(e["away"] + " @ " + e["home"]) if e else "")
            else:
                res = grade(d, e) if d["decision"] == "accepted" and live else None
                pl = pnl(res, d) if res else None
                t, _ = leg_text(c, d); title = E(t)
                pricet = fmt_price(d["price"]) if d["price"] is not None else (f"{d['payout']:g}×" if d["payout"] else "—")
                cp, cv = clv(c, d) if d["decision"] == "accepted" else (None, None)
                if cv is not None and live: clvs.append(cv)
                if d["market"].startswith("PROP:"):
                    nv, nb, _ = prop_consensus(c, d["event_id"], d["market"], d["player"], d["line"])
                    ph = None if nv is None else (nv if d["selection"] == "over" else 1 - nv)
                    extra = f"books no-vig {pct(ph)}" if ph is not None else "no matching book line"
                else:
                    extra = f"CLV {cv:+.1f} pts vs close {fmt_price(cp)}" if cv is not None else ""
                game = E(e["away"] + " @ " + e["home"]) if e else ""
            if d["decision"] == "accepted" and live:
                if res in ("win", "loss", "push"):
                    staked += d["stake"]; tot += pl or 0
                    wins += res == "win"; losses += res == "loss"; pushes += res == "push"
                    graded.append((e["start_utc"] if e else d["created_at"], pl or 0))
                else: pending += 1
            status = res or ("pending" if d["decision"] == "accepted" and live else d["decision"])
            lineage = (f"corrects #{d['supersedes']} " if d["supersedes"] else "") + (f"superseded by #{d['superseded_by']}" if d["superseded_by"] else "")
            fix = ""
            if live:
                qid = f'<input type=hidden name=quote_id value="{d["quote_id"]}">' if d["quote_id"] else ""
                fix = f"""<details class=fix><summary>Edit</summary><form method=post action=/decide class=cform><input type=hidden name=idem_key value="{uuid.uuid4()}"><input type=hidden name=back value=/ledger>{qid}<input type=hidden name=supersedes value="{d['id']}">
<select name=decision><option value=accepted>Accept</option><option value=rejected>Reject</option><option value=skip>Skip</option></select><input name=stake type=number step=0.01 min=0 value="{d['stake']:.2f}" aria-label="stake $"><input name=notes placeholder="reason for correction"><button class=ghost>Save correction</button></form>
<form method=post action=/result class=cform><input type=hidden name=id value="{d['id']}"><select name=result><option value="">Auto-grade</option><option>win</option><option>loss</option><option>push</option></select><button class=ghost>Set result</button></form></details>"""
            items.append(f"""<div class="bet {'old' if not live else ''}"><div class=bl><div class=bmeta><span class=lgchip>{LG_ICON.get(d['league'],'🔀')} {lg_name(d['league'])}</span><span class="src {'k' if d['book']=='Kalshi' else 'd' if d['book']=='Dabble' else ''}">{E(d['book'])}</span><span class=muted>{pt(d['created_at'])}</span></div>
<div class=btitle>{title}</div><div class=muted>{game}</div>{legs_html}<div class=muted>{E(extra)}{' · ' if extra and d['notes'] else ''}{E(d['notes'] or '')}{(' · ' + lineage) if lineage else ''}</div>{fix}</div>
<div class=br><div class=bprice>{pricet}</div><div class=muted>{usd(d['stake'])}</div><span class="res {status}">{status}{' ✎' if d['manual_result'] else ''}</span><div class="pl {'pos' if (pl or 0)>0 else 'neg' if (pl or 0)<0 else ''}">{'' if pl is None else usd(pl, True)}</div></div></div>""")
        graded.sort(); cum = 0; pts = []
        for t, v in graded: cum += v; pts.append((t, cum))
        wr = wins / (wins + losses) if wins + losses else None; roi = tot / staked if staked else None
        kpis = f"""<div class=kpis><div class=kpi><div class=kl>Total P/L</div><div class="kv {'pos' if tot>0 else 'neg' if tot<0 else ''}">{usd(tot, True)}</div></div>
<div class=kpi><div class=kl>Win rate</div><div class=kv>{pct(wr)}</div><div class=muted>{wins}W · {losses}L · {pushes}P</div></div>
<div class=kpi><div class=kl>ROI</div><div class=kv>{pct(roi)}</div><div class=muted>on {usd(staked)} graded</div></div>
<div class=kpi><div class=kl>Open picks</div><div class=kv>{pending}</div><div class=muted>avg CLV {(sum(clvs)/len(clvs)) if clvs else 0:+.1f} pts</div></div></div>"""
        lopt = "".join(f'<option value="{k}" {"selected" if fl_league==k else ""}>{lg_name(k)}</option>' for k in list(LEAGUES) + ["multi"])
        sopt = "".join(f'<option {"selected" if fl_source==s_ else ""}>{E(s_)}</option>' for s_ in sources)
        filt = f'<form class=lfilter method=get action=/ledger><select name=league onchange="this.form.submit()"><option value="">All leagues</option>{lopt}</select><select name=source onchange="this.form.submit()"><option value="">All sources</option>{sopt}</select></form>'
        sub = f'<div class=toolbar><h1>📊 Ledger</h1>{filt}</div>'
        body = flash + kpis + f'<div class=card><div class=ch>Cumulative P/L</div>{chart_svg(pts)}</div>' + (f'<div class=bets>{"".join(items)}</div>' if items else '<div class=empty>No picks yet. Tap any price to add it to your bet slip.</div>')
    return page("Ledger", body, "ledger", sub)

def load_backtests():
    out = {}
    for lg in ("nhl", "nfl", "nba"):
        fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", f"backtest_{lg}.json")
        if os.path.exists(fp):
            with open(fp) as stream: d = json.load(stream)
            gen = d.get("generated")
            for k, v in d["models"].items(): v["generated"] = gen; out[k] = v
    return out

def calib_svg(cal, cal_b=None, W=260, H=200, P=26):
    def pts(cs): return [(P + c["pred"] * (W - 2*P), H - P - c["obs"] * (H - 2*P), c["n"]) for c in cs]
    sv = [f'<svg viewBox="0 0 {W} {H}" class=calsvg><rect x={P} y={P} width={W-2*P} height={H-2*P} class=calbg />',
          f'<line x1={P} y1={H-P} x2={W-P} y2={P} class=diag />']
    for i in range(1, 5):
        v = i / 5; x = P + v * (W - 2*P); y = H - P - v * (H - 2*P)
        sv.append(f'<line x1={x:.0f} y1={P} x2={x:.0f} y2={H-P} class=grid /><line x1={P} y1={y:.0f} x2={W-P} y2={y:.0f} class=grid />')
        sv.append(f'<text x={x:.0f} y={H-P+13} class=ax text-anchor=middle>{int(v*100)}</text><text x={P-4} y={y+3:.0f} class=ax text-anchor=end>{int(v*100)}</text>')
    if cal_b:
        pb = pts(cal_b); sv.append('<polyline class=lb points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in pb) + '" />')
    pm = pts(cal); mx = max((n for _, _, n in pm), default=1) or 1
    sv.append('<polyline class=lm points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in pm) + '" />')
    sv += [f'<circle cx={x:.1f} cy={y:.1f} r={2 + 4 * math.sqrt(n / mx):.1f} class=dm><title>n={n}</title></circle>' for x, y, n in pm]
    sv.append(f'<text x={W/2} y={H-2} class=ax text-anchor=middle>predicted %</text><text x=8 y={H/2} class=ax transform="rotate(-90 8 {H/2})" text-anchor=middle>observed %</text></svg>')
    return "".join(sv)

def model_lab_view(flash=""):
    flash += '<p><a href="/cappers">Capper tracker →</a></p>'
    bt = load_backtests()
    with db() as c:
        b = oa_budget(c)
        fstats = {}
        for r in c.execute("SELECT model, status, prob, base_prob, y, nv_prob FROM forecasts"):
            st = fstats.setdefault(r["model"], {"n": 0, "open": 0, "g": 0, "v": 0, "ll": [], "llb": [], "br": [], "priced": 0})
            st["n"] += 1; st["priced"] += r["nv_prob"] is not None
            if r["status"] == "locked": st["open"] += 1
            elif r["status"] == "void": st["v"] += 1
            elif r["status"] == "graded":
                st["g"] += 1; y = r["y"]; lgl = lambda p: -(y * math.log(min(max(p, 1e-6), 1 - 1e-6)) + (1 - y) * math.log(1 - min(max(p, 1e-6), 1 - 1e-6)))
                st["ll"].append(lgl(r["prob"])); st["br"].append((r["prob"] - y) ** 2)
                if r["base_prob"] is not None: st["llb"].append(lgl(r["base_prob"]))
        recent = c.execute("SELECT * FROM forecasts ORDER BY (status='graded') DESC, graded_at DESC, locked_at DESC LIMIT 40").fetchall()
        logs = c.execute("SELECT * FROM sched_log ORDER BY id DESC LIMIT 8").fetchall()
        snaps = c.execute("SELECT count(*), min(fetched_at) FROM receipts").fetchone()
    cards = []
    order = ["nhl_sog_1_5", "nhl_sog_2_5", "nhl_sog_3_5", "nfl_wr6", "nfl_wr_rec", "nfl_wr_yds", "nfl_qb_yds", "nba_points", "nba_rebounds", "nba_assists", "nba_threes"]
    for k in [k for k in order if k in bt] + [k for k in bt if k not in order]:
        m = bt[k]; mm, bb, pr = m["model"], m["base"], m["paired"]
        better = pr["lo"] > 0; worse = pr["hi"] < 0
        verdict = ('<span class="badge ok">beats baseline (95% CI)</span>' if better else '<span class="badge bad">worse than baseline</span>' if worse else '<span class="badge warn">no clear difference</span>')
        seasons = "".join(f'<tr><td>{E(str(s))}</td><td>{v["model"]["n"] if v["model"] else 0}</td><td>{v["model"]["logloss"] if v["model"] else "—"}</td><td>{v["base"]["logloss"] if v["base"] else "—"}</td>'
                          f'{"<td>" + str(v.get("mae", "")) + " / " + str(v.get("mae_base", "")) + "</td>" if "mae" in m else ""}</tr>' for s, v in m["by_season"].items())
        mae = f'<div class=kpi2><div class=kl>MAE model / base</div><div class=kv2>{m["mae"]} / {m["mae_base"]}</div></div>' if "mae" in m else ""
        cls = f'<div class=kpi2><div class=kl>Count log score</div><div class=kv2>{m["count_logscore"]["model"]} / {m["count_logscore"]["base"]}</div></div>' if m.get("count_logscore") else ""
        cards.append(f'''<article class="card lab"><div class=labh><div><span class=lgchip>{LG_ICON[m["league"]]} {lg_name(m["league"])}</span> <span class="badge test">Testing</span> {verdict}</div><div class=muted>backtest {E((m.get("generated") or "")[:10])}</div></div>
<h3>{E(m["name"])}</h3><div class=muted>{E(m["description"])}</div><div class=muted><b>Baseline:</b> {E(m["baseline"])} · <b>Target:</b> {E(m["line"])}</div>
<div class=labgrid><div><div class=kpis2><div class=kpi2><div class=kl>Log loss model / base</div><div class=kv2>{mm["logloss"]} / {bb["logloss"]}</div></div>
<div class=kpi2><div class=kl>Brier model / base</div><div class=kv2>{mm["brier"]} / {bb["brier"]}</div></div>
<div class=kpi2><div class=kl>Δ log loss (base − model)</div><div class=kv2>{pr["diff"]:+.4f}</div><div class=muted>95% CI [{pr["lo"]:+.4f}, {pr["hi"]:+.4f}] · {pr["clusters"]} dates</div></div>
<div class=kpi2><div class=kl>Test rows · base rate</div><div class=kv2>{mm["n"]:,} · {mm["base_rate"]*100:.1f}%</div></div>{mae}{cls}</div>
<div class=tw><table class="tbl sortable"><thead><tr><th>Season</th><th>n</th><th>LL model</th><th>LL base</th>{"<th>MAE m / b</th>" if "mae" in m else ""}</tr></thead><tbody>{seasons}</tbody></table></div></div>
<div class=calwrap>{calib_svg(m["calibration"], m.get("calibration_base"))}<div class=legend><span class=lm2></span>model <span class=lb2></span>baseline · dot size = n</div></div></div></article>''')
    avg = lambda xs: f"{sum(xs)/len(xs):.4f}" if xs else "—"
    frows = [f'<tr><td>{E(mid)}</td><td>{st["n"]}</td><td>{st["open"]}</td><td>{st["g"]}</td><td>{st["v"]}</td><td>{avg(st["ll"])}</td><td>{avg(st["llb"])}</td><td>{avg(st["br"])}</td><td>{st["priced"]}</td></tr>'
             for mid, st in sorted(fstats.items())]
    rec = []
    for f in recent:
        res = f'<span class="res {"win" if f["y"] else "loss"}">{f["actual"]:g}</span>' if f["status"] == "graded" else f'<span class="res {"pending" if f["status"]=="locked" else ""}">{f["status"]}</span>'
        nv = f' · books {f["nv_prob"]*100:.0f}%' if f["nv_prob"] is not None else ""
        base = "—" if f["base_prob"] is None else f'{f["base_prob"]*100:.1f}%'
        prop = "Targets" if f["market"] == "targets6" else stat_name(f["market"])
        rec.append(f'<tr><td>{E(f["model"])}</td><td>{E(f["player"])}</td><td>{prop} o{f["line"]:g}</td><td>{base}{nv}</td><td>{pt(f["start_utc"])}</td><td class=muted>{pt(f["locked_at"])}</td><td>{res}</td></tr>')
    sched = f'''<div class="card"><div class=ch>Data &amp; odds snapshots</div><div class=muted>Scheduler: {"running" if SCHED["started"] else "off"} · every {SCHED_SEC//60} min ESPN + Kalshi snapshots · last tick {pt(SCHED["last_tick"]) if SCHED["last_tick"] else "pending"} · {snaps[0]:,} source receipts since {pt(snaps[1]) if snaps[1] else "—"}</div>
<div class=muted>Odds API: {b["month"]} credits logged this month (cap {OA_MONTH_CAP}), {b["day"]} today (cap {OA_DAY_CAP}), {b["remaining"] if b["remaining"] is not None else "?"} left on the plan. Game lines: one daily pass per league with games in the next 30h, plus at most one pre-start pass when on budget pace. Props: on demand only.</div>
<div class=muted>Forecasts lock automatically {LOCK_WINDOW_MIN} min before start (NHL SOG, NBA pts/reb/ast/3PM, NFL WR targets/receptions/yards) and grade from ESPN box scores after the game.</div>
<details class=fix><summary>Scheduler log</summary><ul class=legs>{"".join(f"<li><span class=muted>{pt(l['at'])}</span> {E(l['job'])}: {E(l['detail'])}</li>" for l in logs)}</ul></details></div>'''
    body = (flash + app_picks.lab(sys.modules[__name__]) + '<div class="card warnbox">⚠️ All models are <b>testing</b>. Backtests are retrospective and only compare against simple baselines at pseudo-lines; they do <b>not</b> show profitability or a betting edge. No historical prop prices were available, so CLV/ROI is reported only for locked forecasts that had captured book prices.</div>'
            + sched + feeds.card(sys.modules[__name__]) + '<details><summary>v1 model cards · Walk-forward backtests</summary><div class=labs>' + "".join(cards) + '</div></details>'
            + '<h2 class=sec>Locked forecasts</h2><div class="card tw"><table class="tbl sortable"><thead><tr><th>Model</th><th>Locked</th><th>Open</th><th>Graded</th><th>Void (DNP)</th><th>LL model</th><th>LL base</th><th>Brier</th><th>With book price</th></tr></thead><tbody>'
            + ("".join(frows) or "<tr><td colspan=9 class=muted>No forecasts locked yet. Wait for eligible pregame games and check scheduler health in Models.</td></tr>") + '</tbody></table></div>'
            + '<div class="card tw"><div class=ch>Recent forecasts</div><table class="tbl sortable"><thead><tr><th>Model</th><th>Player</th><th>Prop</th><th>Baseline</th><th>Start</th><th>Locked</th><th>Result</th></tr></thead><tbody>' + ("".join(rec) or "<tr><td colspan=7>No recent forecasts. Collect eligible pregame snapshots and check scheduler health.</td></tr>") + '</tbody></table></div>')
    sub = '<div class=toolbar><h1>🧪 Model Lab</h1><span class=muted>Per-league prediction models · walk-forward evaluation · locked forecasts</span></div>'
    return page("Model Lab", body, "lab", sub)

def grade_tickets():
    return app_picks.grade_tickets(sys.modules[__name__])

parse_dabble_board = app_picks.parse_dabble_board

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, code=200, loc=None, ctype="text/html; charset=utf-8"):
        b = body if isinstance(body, bytes) else body.encode()
        try:
            self.send_response(code)
            if loc: self.send_header("Location", loc)
            self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b))); self.end_headers()
            self.wfile.write(b)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Client (health check / browser) closed before the response finished.
            # Not an application error: do not re-raise into the 500 path or print a traceback.
            self.close_connection = True
    def go(self, back, st, msg):
        return self.send("", 303, f"{back}{'&' if '?' in back else '?'}msg={urllib.parse.quote(msg)}" + ("&err=1" if st == "error" else ""))
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); qs = urllib.parse.parse_qs(u.query)
        fl = qs.get("msg", [""])[0]; cls = "toast err" if qs.get("err") else "toast"
        flash = f'<div class="{cls}">{E(fl)}</div>' if fl else ""
        p = u.path.strip("/").split("/")
        try:
            if len(p) == 2 and p[0] == 'share' and p[1] in ('pick.png', 'pick.svg', 'top.png', 'top.svg', 'receipt.png', 'receipt.svg'):
                import ui_share
                kind, ext = p[1].split('.')
                body, ctype = ui_share.artifact(sys.modules[__name__], kind, ext, qs)
                return self.send(body, ctype=ctype)
            if p == ['record'] or p == ['p', 'parlays'] or p[0] in ('terms', 'privacy', 'refunds', 'responsible') and len(p) == 1:
                import ui_subscriber
                if p == ['record']: return self.send(ui_subscriber.record(sys.modules[__name__]))
                if p == ['p', 'parlays']: return self.send(ui_subscriber.parlays(sys.modules[__name__]))
                return self.send(ui_subscriber.legal(p[0]))
            if p == ["placeable"]:
                import ui_placeable
                return self.send(ui_placeable.view(sys.modules[__name__], qs, flash))
            if p == ["hc"]:
                import ui_hc_scanner
                return self.send(ui_hc_scanner.view(sys.modules[__name__], qs, flash))
            if p in (["best20"], ["kalshi"], ["track"], ["moves"]):
                import ui_product
                return self.send(getattr(ui_product, p[0] + "_view")(sys.modules[__name__], qs, flash))
            if p in (["landing"], ["pricing"], ["signin"], ["account"], ["p", "picks"], ["billing", "checkout"], ["billing", "webhook"]):
                import ui_public
                if p == ["billing", "webhook"]: return self.send(ui_public.WEBHOOK_TODO, 501, ctype="text/plain; charset=utf-8")
                if p == ["billing", "checkout"]: return self.send("", 303, "/pricing")
                if p == ["p", "picks"]: return self.send(ui_public.picks(sys.modules[__name__]))
                if p == ["landing"]: return self.send(ui_public.landing(sys.modules[__name__]))
                return self.send(getattr(ui_public, p[0])())
            if p == [""]:
                import ui_home
                return self.send(ui_home.render(sys.modules[__name__], flash))
            if p == ["bankroll"]:
                import ui_paper_bankroll
                return self.send(ui_paper_bankroll.render(sys.modules[__name__], qs))
            if p in (["calibration"], ["paper"]):
                import ui_evidence
                return self.send(getattr(ui_evidence, p[0])(sys.modules[__name__], flash))
            if p == ["outside"]:
                import ui_outside
                return self.send(ui_outside.render(sys.modules[__name__], flash))
            if p == ["status"]:
                import ui_status
                return self.send(ui_status.view(sys.modules[__name__], qs))
            if p == ["gaps"]:
                import ui_gaps
                return self.send(ui_gaps.view(sys.modules[__name__], qs, flash))
            if p == ["unders"]:
                import ui_unders
                return self.send(ui_unders.view(sys.modules[__name__], qs, flash))
            if p in (["top50"], ["alt50"]):
                import ui_top50
                if p == ["alt50"]:
                    qs["list"] = ["alt50"]
                return self.send(ui_top50.view(sys.modules[__name__], qs, flash))
            if len(p) == 2 and p[0] == "games":
                from ui_games import game_detail
                return self.send(game_detail(sys.modules[__name__], p[1]))
            if p == ["games"]: return self.send(league_view(None, flash))
            if p[0] == "static" and len(p) == 2 and p[1] in ("app.css", "app.js"):
                fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", p[1])
                return self.send(open(fp, "rb").read(), ctype="text/css" if p[1].endswith("css") else "application/javascript")
            if p == ["research", "OUTSIDE_MODELS.md"]:
                fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "research", "OUTSIDE_MODELS.md")
                if not os.path.exists(fp): return self.send("Report not generated", 404)
                with open(fp, "rb") as report: return self.send(report.read(), ctype="text/plain; charset=utf-8")
            if p[0] == "league" and len(p) > 1 and p[1] in LEAGUES: return self.send(league_view(p[1], flash))
            if p[0] == "picks": return self.send(app_picks.view(sys.modules[__name__], qs, flash))
            if p[0] == "cappers": return self.send(cappers.view(sys.modules[__name__], flash))
            if p[0] == "lab": return self.send(model_lab_view(flash))
            if p[0] == "ledger": return self.send(ledger_view(flash, qs.get("league", [""])[0], qs.get("source", [""])[0]))
            if p[0] == "props" and len(p) == 2: return self.send(props_view(p[1], flash))
            if p == ["api", "picks"]:
                return self.send(json.dumps(app_picks.api_candidates(sys.modules[__name__], qs)), ctype="application/json")
            if p[0] == "api" and len(p) > 1 and p[1] in LEAGUES:
                with db() as c:
                    data = [dict(r) for r in c.execute("SELECT * FROM events WHERE league=? ORDER BY start_utc", (p[1],))]
                return self.send(json.dumps(data), ctype="application/json")
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True
            return
        except Exception as ex:
            import traceback; traceback.print_exc(); return self.send(f"Error: {E(str(ex))}", 500)
        self.send("Not found", 404)
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); raw = self.rfile.read(n).decode()
        if self.path == "/slip":
            try: st, msg = record_slip(json.loads(raw))
            except Exception as ex: st, msg = "error", f"Error: {ex}"
            return self.send(json.dumps({"status": st, "msg": msg}), ctype="application/json")
        if self.path in ("/signin", "/billing/checkout", "/billing/webhook"):
            import ui_public  # Placeholders only: nothing is stored, emailed or charged.
            if self.path == "/billing/webhook": return self.send(ui_public.WEBHOOK_TODO, 501, ctype="text/plain; charset=utf-8")
            return self.send(ui_public.signin(sent=True) if self.path == "/signin" else ui_public.checkout())
        form = urllib.parse.parse_qs(raw, keep_blank_values=True)
        back = form.get("back", ["/ledger"])[0]
        if self.path in ("/cappers", "/cappers/link"):
            try: return self.go("/cappers", "ok", (cappers.link if self.path.endswith("/link") else cappers.save)(sys.modules[__name__], form))
            except (ValueError, KeyError, TypeError) as ex: return self.go("/cappers", "error", str(ex))
        if self.path == '/feeds/toggle':
            book=form.get('book',[''])[0]
            if book in feeds.HOSTS:
                with db() as c: c.execute('UPDATE direct_feed_state SET enabled=? WHERE book=?',(int(form.get('enabled',['0'])[0]=='1'),book))
            return self.send('', 303, '/lab')
        if self.path in ("/picks/board", "/picks/lock", "/picks/dabble_line"):
            try:
                msg = (app_picks.save_line if self.path.endswith("dabble_line") else app_picks.save_board if self.path.endswith("board") else app_picks.lock)(sys.modules[__name__], form)
                return self.go("/picks?" + urllib.parse.urlencode({"date": form.get("date", [datetime.now(PT).date().isoformat()])[0], "league": form.get("league", [""])[0]}), "ok", msg)
            except (ValueError, KeyError, TypeError) as ex: return self.go("/picks", "error", str(ex))
        if self.path == "/refresh":
            lg = form.get("lg", [""])[0]
            msgs = []
            for l in ([lg] if lg in LEAGUES else LEAGUES):
                refresh(l, force=True); msgs.append(f"{lg_name(l)}: odds API {odds_policy(l, manual=True)}")
            return self.go(f"/league/{lg}" if lg in LEAGUES else "/", "ok", "Refreshed ESPN + Kalshi · " + "; ".join(m for m in msgs if "budget" in m or "manual" in m or "daily" in m or "pre-start" in m) )
        if self.path == "/settings":
            v = float(form["limit"][0])
            with db() as c: c.execute("INSERT OR REPLACE INTO meta VALUES('daily_limit_dollars',?)", (str(v),))
            return self.go(back, "ok", f"Daily exposure limit set to ${v:.2f}")
        handlers = {"/decide": record, "/dabble": record_dabble, "/result": set_result}
        if self.path in handlers:
            try: st, msg = handlers[self.path](form)
            except Exception as ex: st, msg = "error", f"Error: {ex}"
            return self.go("/ledger" if st == "ok" else back, st, msg)
        if self.path.startswith("/props/") and self.path.endswith("/load"):
            eid = self.path.split("/")[2]
            return self.go(f"/props/{eid}", "ok", load_props(eid))
        self.send("Not found", 404)

if __name__ == "__main__":
    from recorder.supervisor import start as start_recorder
    start_recorder()
    init(); print(f"Serving on http://127.0.0.1:{PORT}")
    for _sp in glob_studies():
        try: print("study import", _sp, import_study(_sp))
        except Exception as _ex: print("study import failed", _sp, _ex)
    if os.environ.get("SCHEDULER", "1") == "1": threading.Thread(target=scheduler_loop, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
