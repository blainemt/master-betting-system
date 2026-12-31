"""Extended read-only pregame context, run by the background telemetry worker."""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import sqlite3
import unicodedata
from bisect import bisect_left
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from .emit import REPO_ROOT
from .games import market_info
from .schema import PT, now_pt_iso, slate_date_from_ticker, sport_from_ticker

UTC = dt.timezone.utc
OUT = {"out", "doubtful", "injured reserve", "ir", "suspended", "suspension", "inactive",
       "out for season", "season-ending", "ltir", "pup", "physically unable to perform"}
_TEAMS = {
"nba": """ATL,ATL=Atlanta Hawks;BKN,BRK,BRO=Brooklyn Nets;BOS,BOS=Boston Celtics;CHA,CHO=Charlotte Hornets;
CHI=Chicago Bulls;CLE=Cleveland Cavaliers;DAL=Dallas Mavericks;DEN=Denver Nuggets;DET=Detroit Pistons;
GSW,GS=Golden State Warriors;HOU=Houston Rockets;IND=Indiana Pacers;LAC=LA Clippers|Los Angeles Clippers;
LAL=Los Angeles Lakers;MEM=Memphis Grizzlies;MIA=Miami Heat;MIL=Milwaukee Bucks;MIN=Minnesota Timberwolves;
NOP,NO,NOLA=New Orleans Pelicans;NYK,NY=New York Knicks;OKC=Oklahoma City Thunder;ORL=Orlando Magic;
PHI=Philadelphia 76ers;PHX,PHO=Phoenix Suns;POR=Portland Trail Blazers;SAC=Sacramento Kings;
SAS,SA=San Antonio Spurs;TOR=Toronto Raptors;UTA,UTAH=Utah Jazz;WAS,WSH=Washington Wizards""",
"nfl": """ARI,ARZ=Arizona Cardinals;ATL=Atlanta Falcons;BAL=Baltimore Ravens;BUF=Buffalo Bills;
CAR=Carolina Panthers;CHI=Chicago Bears;CIN=Cincinnati Bengals;CLE=Cleveland Browns;DAL=Dallas Cowboys;
DEN=Denver Broncos;DET=Detroit Lions;GB,GBP=Green Bay Packers;HOU=Houston Texans;IND=Indianapolis Colts;
JAX,JAC=Jacksonville Jaguars;KC=Kansas City Chiefs;LAC=Los Angeles Chargers;LAR,LA=Los Angeles Rams;
LV,LVR,OAK=Las Vegas Raiders;MIA=Miami Dolphins;MIN=Minnesota Vikings;NE,NEP=New England Patriots;
NO,NOS=New Orleans Saints;NYG=New York Giants;NYJ=New York Jets;PHI=Philadelphia Eagles;PIT=Pittsburgh Steelers;
SF,SFO=San Francisco 49ers;SEA=Seattle Seahawks;TB,TBB=Tampa Bay Buccaneers;TEN=Tennessee Titans;
WAS,WSH=Washington Commanders""",
"nhl": """ANA,ANH=Anaheim Ducks;BOS=Boston Bruins;BUF=Buffalo Sabres;CGY,CAL=Calgary Flames;
CAR=Carolina Hurricanes;CHI=Chicago Blackhawks;COL=Colorado Avalanche;CBJ,CLB=Columbus Blue Jackets;
DAL=Dallas Stars;DET=Detroit Red Wings;EDM=Edmonton Oilers;FLA=Florida Panthers;LAK,LA=Los Angeles Kings;
MIN=Minnesota Wild;MTL,MON=Montreal Canadiens;NSH=Nashville Predators;NJD,NJ=New Jersey Devils;
NYI=New York Islanders;NYR=New York Rangers;OTT=Ottawa Senators;PHI=Philadelphia Flyers;PIT=Pittsburgh Penguins;
SJS,SJ=San Jose Sharks;SEA=Seattle Seahawks;STL=St. Louis Blues;TBL,TB=Tampa Bay Lightning;
TOR=Toronto Maple Leafs;UTA,UTAH=Utah Mammoth|Utah Hockey Club;VAN=Vancouver Canucks;
VGK,VEG=Vegas Golden Knights;WAS,WSH=Washington Capitals;WPG=Winnipeg Jets""",
"mlb": """ARI,AZ=Arizona Diamondbacks;ATL=Atlanta Braves;BAL=Baltimore Orioles;BOS=Boston Red Sox;
CHC=Chicago Cubs;CWS,CHW=Chicago White Sox;CIN=Cincinnati Reds;CLE=Cleveland Guardians;
COL=Colorado Rockies;DET=Detroit Tigers;HOU=Houston Astros;KC,KCR=Kansas City Royals;
LAA=Los Angeles Angels;LAD=Los Angeles Dodgers;MIA=Miami Marlins;MIL=Milwaukee Brewers;
MIN=Minnesota Twins;NYM=New York Mets;NYY=New York Yankees;ATH,OAK=Athletics|Oakland Athletics;
PHI=Philadelphia Phillies;PIT=Pittsburgh Pirates;SD,SDP=San Diego Padres;SF,SFG=San Francisco Giants;
SEA=Seattle Mariners;STL=St. Louis Cardinals;TB,TBR=Tampa Bay Rays;TEX=Texas Rangers;
TOR=Toronto Blue Jays;WSH,WAS=Washington Nationals""",
}

@lru_cache(maxsize=100000)
def norm(s):
    if s is None:
        return ""
    t = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", t)

@lru_cache(maxsize=200000)
def parse(v):
    if v is None or v == "":
        return None
    if isinstance(v, dt.datetime):
        return (v if v.tzinfo else v.replace(tzinfo=PT)).astimezone(UTC)
    try:
        d = dt.datetime.fromisoformat(str(v).strip().replace("Z", "+00:00"))
        return (d if d.tzinfo else d.replace(tzinfo=PT)).astimezone(UTC)
    except (TypeError, ValueError):
        return None

def iso(d):
    return d.astimezone(UTC).isoformat() if d else None

def num(v):
    if v is None or v == "":
        return None
    try:
        if isinstance(v, str) and ":" in v:
            a, b = v.split(":", 1)
            return float(a) + float(b) / 60
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None

def first(*vals):
    for v in vals:
        if v is not None and v != "":
            return v
    return None

def jload(p, default=None):
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default

def file_time(p):
    return dt.datetime.fromtimestamp(Path(p).stat().st_mtime, UTC)

PRO = {}
PRO_CODES = {}
for _sp, _txt in _TEAMS.items():
    _m = {}
    _codes = set()
    for _entry in _txt.replace("\n", "").split(";"):
        if not _entry.strip():
            continue
        _ab, _names = _entry.split("=", 1)
        _abbrs = _ab.split(",")
        _canon = _abbrs[0]
        for _a in _abbrs:
            _m[norm(_a)] = _canon
            _codes.add(_a)
        for _n in _names.split("|"):
            _m[norm(_n)] = _canon
            _nick = _n.split()[-1]
            _m.setdefault(norm(_nick), _canon)
        if _sp == "nba" and _canon == "POR":
            _m[norm("Trail Blazers")] = _canon
        if _sp == "nhl" and _canon == "TOR":
            _m[norm("Maple Leafs")] = _canon
    PRO[_sp] = _m
    PRO_CODES[_sp] = _codes

GAME = re.compile(r"^(2\d(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\d{2})(?:(\d{4})|(G\d))?(.*)$")

def ticker_parts(tk):
    parts = str(tk or "").upper().split("-")
    code = ""
    if len(parts) > 1:
        m = GAME.match(parts[1])
        if m:
            code = m.group(4)
    return parts, code

def info(tk, leg=None):
    leg = leg or {}
    i = dict(market_info(tk))
    kind = str(leg.get("kind") or "").lower()
    if kind in ("prot_prop", "player_prop", "prop"):
        i["kind"] = "prop"
    elif not tk:
        pass
    elif i["kind"] == "other" and leg.get("player"):
        i["kind"] = "prop"
    return i

def is_out(status):
    return str(status or "").strip().lower() in OUT

PROP_MAP = {
 "PTS":"player_points","REB":"player_rebounds","AST":"player_assists","3PT":"player_threes",
 "3PM":"player_threes","PRA":"player_points_rebounds_assists","STL":"player_steals","BLK":"player_blocks",
 "STOCK":"player_stocks","2D":"player_double_double","PASSYDS":"player_pass_yds","RECYDS":"player_reception_yds",
 "RSHYDS":"player_rush_yds","RUSHYDS":"player_rush_yds","REC":"player_receptions","PASSTDS":"player_pass_tds",
 "PASSCOMP":"player_pass_completions","GOAL":"player_goals","SHOT":"player_shots_on_goal","SOG":"player_shots_on_goal",
}

def prop_stat(tk):
    s = str(tk or "").upper().split("-")[0]
    s = re.sub(r"^KX(?:NCAAMB|NCAAB|NCAAF|NBA|NHL|NFL|MLB)", "", s)
    return s[:-4] if s.endswith("PROT") else s

def normalized_line(leg):
    tk = str(leg.get("ticker") or leg.get("market_ticker") or "").upper()
    i = info(tk, leg)
    if i["kind"] == "moneyline":
        return None
    raw = first(leg.get("line"), leg.get("floor_strike"))
    v = num(raw)
    if i["kind"] == "prop" and num(leg.get("rung")) is not None:
        return num(leg.get("rung"))
    threshold = num(i.get("threshold"))
    kalshi = tk.startswith("KX")
    if v is None:
        return threshold
    if kalshi and i["kind"] in ("prop", "spread", "total", "team_total"):
        # Kalshi contracts are "over N-0.5", equivalent to N or more.
        if abs((v - math.floor(v)) - 0.5) < 1e-6:
            return float(math.floor(v) + 1)
        # A captured integer prop line already expressed as the ticker threshold stays N.
        if i["kind"] == "prop" and threshold is not None and v == threshold:
            return v
    return v

def raw_floor(leg):
    fs = num(leg.get("floor_strike"))
    if fs is not None:
        return fs
    tk = str(leg.get("ticker") or leg.get("market_ticker") or "").upper()
    i = info(tk, leg)
    v = num(leg.get("line"))
    if v is not None:
        return v
    th = num(i.get("threshold"))
    if tk.startswith("KX") and th is not None:
        return th - 0.5
    return None

def pmf_value(pmf, line):
    if pmf is None or line is None:
        return None
    k = int(math.ceil(float(line) - 1e-9))
    try:
        if isinstance(pmf, dict):
            return num(pmf.get(k, pmf.get(str(k))))
        if isinstance(pmf, (list, tuple)) and 0 <= k < len(pmf):
            return num(pmf[k])
    except (TypeError, ValueError):
        pass
    return None

def market_values(market, line, side="yes"):
    """Return P(X=N), directional model probability, and approximation flag."""
    if not isinstance(market, dict) or line is None:
        return None, None, False
    k = int(math.ceil(float(line) - 1e-9))
    pmf = market.get("pmf")
    exact = pmf_value(pmf, line)
    yes = None
    approx = False
    if isinstance(pmf, (list, tuple)) and pmf:
        yes = sum(float(x or 0) for x in pmf[max(0, k):])
        if exact is None and k >= len(pmf):
            exact = 0.0
    elif isinstance(pmf, dict) and pmf:
        total = 0.0
        for key, val in pmf.items():
            try:
                if float(key) >= k:
                    total += float(val)
            except (TypeError, ValueError):
                continue
        yes = total
    elif isinstance(market.get("quantiles"), list) and market["quantiles"]:
        q = market["quantiles"]
        n = len(q)
        # Preserve quantile order when values are repeated.
        try:
            import bisect
            def cdf_less(x):
                idx = bisect.bisect_left(q, x)
                if idx == 0:
                    return 0.0 if x <= q[0] and q[0] <= 0 else (0.5 / (n + 1))
                if idx >= n:
                    return 1.0 - 0.5 / (n + 1)
                if q[idx] == x:
                    return idx / (n + 1)
                prev = q[idx - 1]
                frac = (x - prev) / (q[idx] - prev) if q[idx] != prev else 0
                return (idx + frac) / (n + 1)
            hi = cdf_less(k + 1) if k + 1 <= q[-1] else 1.0
            lo = cdf_less(k)
            exact = max(0.0, hi - lo)
            yes = max(0.0, 1.0 - lo)
            approx = True
        except (TypeError, ValueError, IndexError):
            return None, None, False
    if yes is not None:
        yes = min(1.0, max(0.0, yes))
    p = yes if str(side).lower() != "no" else (1.0 - yes if yes is not None else None)
    return (round(exact, 6) if exact is not None else None,
            round(p, 4) if p is not None else None, approx)

def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


class FullPregameCache:
    def __init__(self, root=REPO_ROOT, db_path=None):
        self.root = Path(root)
        self.db_path = Path(db_path) if db_path else self.root / "data/snapshots.db"
        self.conns = {}
        self.memo = {}
        self.college = defaultdict(dict)
        self.errors = []

    def cached(self, key, fn):
        if key not in self.memo:
            try:
                self.memo[key] = fn()
            except Exception as exc:
                self.errors.append(f"{key[0]}: {type(exc).__name__}: {exc}"[:240])
                self.memo[key] = None
        return self.memo[key]

    def query(self, db, sql, args=()):
        path = self.db_path if db == "snapshots.db" else self.root / "data" / db
        if not path.exists():
            return []
        try:
            c = self.conns.get(db)
            if c is None:
                c = sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True, timeout=2.0)
                c.row_factory = sqlite3.Row
                c.execute("PRAGMA query_only=ON")
                self.conns[db] = c
            return [dict(r) for r in c.execute(sql, args)]
        except sqlite3.Error as exc:
            self.errors.append(f"{db}: {exc}"[:240])
            return []

    def close(self):
        for c in self.conns.values():
            try:
                c.close()
            except Exception:
                pass
        self.conns.clear()

    def key(self, sp, value):
        n = norm(value)
        if not n:
            return ""
        if sp in PRO:
            return PRO[sp].get(n, str(value).strip().upper())
        return self.college[sp].get(n, str(value).strip().upper())

    def register(self, sp, abbr, names):
        if sp in PRO or not abbr:
            return
        ab = str(abbr).upper()
        m = self.college[sp]
        m.setdefault(norm(ab), ab)
        for n in names:
            if n:
                nn = norm(n)
                # Don't let another college's name overwrite an existing mapping.
                if nn not in m:
                    m[nn] = ab
                elif m[nn] != ab:
                    m.setdefault("__ambiguous__" + nn, ab)

    def codes(self, sp, team):
        ab = str(team.get("abbr") or "").upper()
        out = set(team.get("abbrs") or [])
        if ab:
            out.add(ab)
        if sp in PRO:
            k = self.key(sp, ab or team.get("name"))
            out |= {a for a in PRO_CODES[sp] if PRO[sp].get(norm(a)) == k}
        return {str(x).upper() for x in out if x}

    def parquet(self, rel, cols, filters=None):
        p = self.root / rel
        if not p.exists():
            return []
        import pyarrow.parquet as pq
        names = set(pq.read_schema(p).names)
        use = [c for c in cols if c in names]
        if not use:
            return []
        if filters:
            filters = [f for f in filters if f[0] in names]
        return pq.read_table(p, columns=use, filters=filters or None).to_pylist()

    def season_files(self, sp, table, year):
        base = self.root / f"data/lake/sport={sp}/table={table}"
        if not base.exists():
            return []
        seasons = [year, year + 1] if sp in ("nba", "nhl", "ncaab") else [year]
        if sp in ("nfl", "ncaaf") and False:
            seasons.append(year - 1)
        out = []
        for s in seasons:
            for p in sorted((base / f"season={s}").glob("*.parquet")):
                out.append(str(p.relative_to(self.root)))
        return out

    def add_game(self, games, sp, gid, start, home, away, day=None, fetched=None):
        st = parse(start)
        if not st:
            return
        gid = str(gid)
        gkey = gid
        g = games.get(gkey)
        if g is None:
            g = {"id": gid, "start": st, "days": set(), "home": {}, "away": {}, "versions": []}
            games[gkey] = g
        if fetched is not None:
            ft = parse(fetched)
            if ft:
                g["versions"].append((ft, st))
                # Preserve earliest observed schedule as default; resolve by cutoff later.
        g["days"].update({st.astimezone(PT).date().isoformat(), st.date().isoformat(),
                          st.astimezone(dt.timezone(dt.timedelta(hours=-5))).date().isoformat()})
        if day:
            g["days"].add(str(day)[:10])
        for side, t in (("home", home), ("away", away)):
            dst = g[side]
            ab = str(t.get("abbr") or "").upper()
            if ab and not dst.get("abbr"):
                dst["abbr"] = ab
            dst.setdefault("abbrs", set()).update(str(x).upper() for x in ([ab] + list(t.get("abbrs") or [])) if x)
            ns = [n for n in ([t.get("name")] + list(t.get("names") or [])) if n]
            dst.setdefault("names", set()).update(str(n) for n in ns)
            if t.get("name") and not dst.get("name"):
                dst["name"] = t["name"]
            elif ns and not dst.get("name"):
                dst["name"] = ns[0]
            if t.get("id") is not None:
                dst["id"] = str(t["id"])
            self.register(sp, ab, dst["names"])
        return g

    def schedule(self, sp, day):
        ck = ("schedule", sp, day)
        def build():
            base = self.cached(("base_schedule", sp), lambda: self._base_schedule(sp)) or {}
            games = {}
            # Only copy games near this day.
            d = dt.date.fromisoformat(day)
            days = {(d + dt.timedelta(days=x)).isoformat() for x in (-1, 0, 1)}
            for gid, g in base.items():
                if day in g["days"]:
                    games[gid] = {**g, "days": set(g["days"]),
                                  "versions": list(g["versions"]),
                                  "home": {k: set(v) if isinstance(v, set) else v for k, v in g["home"].items()},
                                  "away": {k: set(v) if isinstance(v, set) else v for k, v in g["away"].items()}}
            if sp in ("ncaab", "ncaaf", "mlb"):
                folder = self.root / "research/availability/snapshots" / day
                prev = self.root / "research/availability/snapshots" / (d - dt.timedelta(days=1)).isoformat()
                files = []
                if folder.is_dir():
                    files += list(folder.glob(f"{sp}_sb_*.json"))
                if prev.is_dir():
                    files += [p for p in prev.glob(f"{sp}_*tmrw*.json")]
                if sp == "ncaaf":
                    cf = self.root / "data/raw/cfb/scoreboard"
                    if cf.is_dir():
                        files += list(cf.glob(day.replace("-", "") + "_asof_*.json"))
                files.sort(key=lambda p: p.stat().st_mtime)
                # Read the earliest and latest few captures; they describe the same scheduled games.
                chosen = files if len(files) <= 3 else [files[0], files[-2], files[-1]]
                for p in chosen:
                    x = jload(p, {}) or {}
                    ft = self._scoreboard_time(p)
                    for e in x.get("events") or []:
                        self._espn_event(games, sp, e, ft)
            return games
        return self.cached(ck, build) or {}

    def _scoreboard_time(self, p):
        m = re.search(r"_asof_(\d{8}T\d{6})", p.name)
        if m:
            return dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%S").replace(tzinfo=UTC)
        return file_time(p)

    def _espn_event(self, games, sp, e, ft=None):
        comp = (e.get("competitions") or [{}])[0]
        ts = {}
        for c in comp.get("competitors") or []:
            t = c.get("team") or {}
            ts[c.get("homeAway")] = {
                "abbr": t.get("abbreviation"), "name": t.get("displayName"), "id": t.get("id"),
                "names": [t.get("location"), t.get("shortDisplayName"), t.get("name")],
            }
        if "home" in ts and "away" in ts:
            self.add_game(games, sp, e.get("id"), e.get("date") or comp.get("date"),
                          ts["home"], ts["away"], fetched=iso(ft) if ft else None)

    def _base_schedule(self, sp):
        games = {}
        for r in self.query("snapshots.db",
            "SELECT event_id,start_utc,home,away,home_abbr,away_abbr,fetched_at FROM event_snapshot WHERE lower(league)=? ORDER BY fetched_at",
            (sp,)):
            self.add_game(games, sp, r["event_id"], r["start_utc"],
                          {"abbr": r["home_abbr"], "name": r["home"]},
                          {"abbr": r["away_abbr"], "name": r["away"]}, fetched=r["fetched_at"])
        for r in self.master_events():
            if str(r["league"]).lower() == sp:
                self.add_game(games, sp, r["event_id"], r["start_utc"],
                              {"abbr": r["home_abbr"], "name": r["home"]},
                              {"abbr": r["away_abbr"], "name": r["away"]})
        if sp == "ncaab":
            rows = self.parquet("data/cbb/games.parquet",
                ["game_id","start_utc","home_abbr","home_name","home_display","away_abbr","away_name","away_display","game_day"],
                [("game_day", ">=", "2026-08-01")])
            for r in rows:
                self.add_game(games, sp, r["game_id"], r.get("start_utc"),
                    {"abbr": r.get("home_abbr"), "name": r.get("home_display"), "names": [r.get("home_name")]},
                    {"abbr": r.get("away_abbr"), "name": r.get("away_display"), "names": [r.get("away_name")]},
                    day=r.get("game_day"))
            for m in self.ncaab_map().values():
                if isinstance(m, dict) and m.get("game_id") is not None:
                    self.add_game(games, sp, m["game_id"], m.get("start_utc"),
                                  {"name": m.get("home")}, {"name": m.get("away")}, day=m.get("game_day"))
        elif sp == "ncaaf":
            p = self.root / "data/raw/cfb/games.jsonl"
            if p.exists():
                with p.open(errors="replace") as f:
                    for line in f:
                        try:
                            x = json.loads(line)
                        except ValueError:
                            continue
                        ts = {("home" if t.get("home") else "away"): t for t in x.get("teams") or []}
                        if "home" in ts and "away" in ts:
                            self.add_game(games, sp, x.get("event"), x.get("kickoff"),
                                          {"abbr": ts["home"].get("abbr"), "id": ts["home"].get("id")},
                                          {"abbr": ts["away"].get("abbr"), "id": ts["away"].get("id")},
                                          day=x.get("date"))
        elif sp == "mlb":
            for year in (now_year(self) - 1, now_year(self)):
                for rel in self.season_files("mlb", "schedule", year):
                    key = ("mlb_loaded", rel)
                    if key in self.memo:
                        continue
                    self.memo[key] = True
                    for r in self.parquet(rel, ["game_pk","game_datetime","home_team_name","away_team_name"]):
                        self.add_game(games, sp, r.get("game_pk"), r.get("game_datetime"),
                            {"abbr": self.key(sp, r.get("home_team_name")), "name": r.get("home_team_name")},
                            {"abbr": self.key(sp, r.get("away_team_name")), "name": r.get("away_team_name")})
        return games

    def master_events(self):
        return self.cached(("master_events",), lambda: self.query("master.db",
            "SELECT event_id,league,start_utc,home,away,home_abbr,away_abbr,completed,status FROM events")) or []

    def ncaab_map(self):
        return self.cached(("ncaab_map",), lambda: jload(self.root / "research/ncaab/capture/event_game_map.json", {}) or {}) or {}

    def game(self, sp, tk):
        ck = ("game", sp, str(tk).split("-")[1] if "-" in str(tk) else str(tk))
        def find():
            day = slate_date_from_ticker(tk)
            parts, code = ticker_parts(tk)
            if not day or not code:
                return None
            gs = self.schedule(sp, day)
            if sp == "ncaab":
                m = self.ncaab_map().get(parts[1])
                if isinstance(m, dict) and str(m.get("game_id")) in gs:
                    return gs[str(m["game_id"])]
            if sp == "ncaaf":
                gm = self.game_model(sp, day) or {}
                mg = (gm.get("games") or {}).get(code)
                if mg and str(mg.get("espn_id")) in gs:
                    g = gs[str(mg["espn_id"])]
                    for side in ("home", "away"):
                        t = mg.get(side) or {}
                        g[side].setdefault("abbrs", set()).update(
                            str(x).upper() for x in (t.get("kalshi"), t.get("abbr")) if x)
                        g[side].setdefault("names", set()).update(n for n in t.get("names") or [] if n)
                        if not g[side].get("name") and t.get("names"):
                            g[side]["name"] = t["names"][0]
                        self.register(sp, g[side].get("abbr"), g[side]["names"])
                    return g
            matches = []
            for g in gs.values():
                a = self.codes(sp, g["away"])
                h = self.codes(sp, g["home"])
                if any(code == x + y for x in a for y in h):
                    matches.append(g)
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                # Doubleheader: MLB tickers include the start time.
                m = re.match(r"^2\d[A-Z]{3}\d{2}(\d{4})", parts[1])
                if m:
                    hh, mm = int(m.group(1)[:2]), int(m.group(1)[2:])
                    et = dt.timezone(dt.timedelta(hours=-5))
                    exact = [g for g in matches if (g["start"].astimezone(et).hour, g["start"].astimezone(et).minute) == (hh, mm)]
                    if len(exact) == 1:
                        return exact[0]
                return None
            # College Kalshi abbreviations sometimes differ; use the game-model cache alias.
            gm = self.game_model(sp, day) or {}
            mg = (gm.get("games") or {}).get(code)
            if mg and str(mg.get("espn_id")) in gs:
                return gs[str(mg["espn_id"])]
            return None
        return self.cached(ck, find)

    def side_of(self, sp, g, team):
        if not g or not team:
            return None
        hits = []
        for side in ("home", "away"):
            t = g[side]
            vals = self.codes(sp, t) | set(t.get("names") or [])
            if any(norm(v) == norm(team) for v in vals):
                hits.append(side)
            elif sp in PRO and self.key(sp, team) == self.key(sp, t.get("abbr") or t.get("name")):
                hits.append(side)
        return hits[0] if len(hits) == 1 else None

    def team_key_in_game(self, sp, g, side):
        t = g[side]
        return self.key(sp, first(t.get("abbr"), t.get("name")))


def now_year(self):
    return dt.datetime.now(UTC).year

def _date_start(day):
    try:
        d = dt.date.fromisoformat(str(day)[:10])
        return dt.datetime(d.year, d.month, d.day, 12, tzinfo=PT).astimezone(UTC)
    except (ValueError, TypeError):
        return None

class _HistoryMixin:
    pass

def load_history(self, sp, day):
    """Compact prior-game participation. Each row: team -> game id -> game record."""
    return self.cached(("history", sp), lambda: _load_history(self, sp, day)) or {}

def _load_history(self, sp, day):
    ref = dt.date.fromisoformat(day)
    span = 70 if sp in ("nfl", "ncaaf") else 35
    lo = ref - dt.timedelta(days=span)
    teams = defaultdict(dict)

    schedule = self.cached(("base_schedule", sp), lambda: self._base_schedule(sp)) or {}

    def add(team, gid, start, player, minutes=None, starter=False, played=None, position=None):
        if not team or not player:
            return
        st = parse(start)
        if st is None:
            return
        tk = self.key(sp, team)
        g = teams[tk].get(str(gid))
        if g is None:
            g = teams[tk][str(gid)] = {"id": str(gid), "start": st, "players": {}}
        pn = norm(player)
        mv = num(minutes)
        if played is None:
            played = bool(mv and mv > 0)
        old = g["players"].get(pn)
        rec = {"name": str(player), "minutes": mv, "starter": bool(starter),
               "played": bool(played), "position": position}
        if old is None or (rec["played"] and not old["played"]) or (
            rec["played"] and (rec["minutes"] or 0) >= (old["minutes"] or 0)):
            g["players"][pn] = rec

    years = sorted({lo.year, ref.year})

    def files(table):
        out = []
        for y in years:
            for f in self.season_files(sp, table, y):
                if f not in out:
                    out.append(f)
        return out

    if sp in ("nba", "ncaab"):
        rels = files("player_box")
        if sp == "ncaab":
            rels = [f"data/cbb/player_box_{y}.parquet" for y in (lo.year, ref.year, ref.year + 1)
                    if (self.root / f"data/cbb/player_box_{y}.parquet").exists()]
            rels = list(dict.fromkeys(rels))
        cols = ["game_id","game_date","game_date_time","athlete_display_name","team_abbreviation",
                "team_display_name","minutes","starter","did_not_play","athlete_position_abbreviation"]
        for rel in rels:
            try:
                rows = self.parquet(rel, cols, [("game_date", ">=", lo)])
            except Exception:
                rows = self.parquet(rel, cols)
            for r in rows:
                ds = str(r.get("game_date") or "")[:10]
                if ds < lo.isoformat():
                    continue
                st = r.get("game_date_time")
                start = iso(parse(st)) if st else iso(_date_start(ds))
                team = r.get("team_abbreviation")
                if team and sp == "ncaab":
                    self.register(sp, team, [r.get("team_display_name")])
                mv = num(r.get("minutes"))
                add(team, r.get("game_id"), start, r.get("athlete_display_name"), mv,
                    r.get("starter"), played=bool(mv and mv > 0 and not r.get("did_not_play")),
                    position=r.get("athlete_position_abbreviation"))
        if sp == "nba":
            for p in (self.root / "data/raw/nba_box").glob("*.json"):
                x = jload(p, {}) or {}
                st = parse(x.get("date"))
                if not st or st.date() < lo:
                    continue
                for t in x.get("players") or []:
                    team = (t.get("team") or {}).get("abbreviation")
                    for group in t.get("statistics") or []:
                        names = group.get("names") or group.get("labels") or []
                        mi = names.index("MIN") if "MIN" in names else None
                        for a in group.get("athletes") or []:
                            stats = a.get("stats") or []
                            mv = num(stats[mi]) if mi is not None and mi < len(stats) else None
                            athlete = a.get("athlete") or {}
                            add(team, x.get("id"), iso(st), athlete.get("displayName"), mv,
                                a.get("starter"), played=bool(mv and mv > 0 and not a.get("didNotPlay")),
                                position=(athlete.get("position") or {}).get("abbreviation"))

    elif sp == "nhl":
        for rel in files("player_box"):
            for r in self.parquet(rel, ["game_id","game_date","team_abbrev","player_name","position","toi","starter"],
                                  [("game_date", ">=", lo.isoformat())]):
                mv = num(r.get("toi"))
                add(r.get("team_abbrev"), r.get("game_id"), iso(_date_start(r.get("game_date"))),
                    r.get("player_name"), mv, r.get("starter"), played=bool(mv and mv > 0),
                    position=r.get("position"))
        # Local NHL files are newer than the lake in some cycles.
        known_dates = {}
        for p in (self.root / "data/raw/nhl_box").glob("*.json"):
            try:
                if file_time(p).date() < lo:
                    continue
            except OSError:
                continue
            x = jload(p, {}) or {}
            ds = str(x.get("gameDate") or "")[:10]
            if not ds or ds < lo.isoformat():
                continue
            for side in ("awayTeam", "homeTeam"):
                team = (x.get(side) or {}).get("abbrev")
                groups = (x.get("playerByGameStats") or {}).get(side) or {}
                for group in groups.values():
                    for a in group or []:
                        name = a.get("name")
                        if isinstance(name, dict):
                            name = name.get("default")
                        mv = num(a.get("toi"))
                        add(team, x.get("id"), x.get("startTimeUTC") or iso(_date_start(ds)),
                            name, mv, a.get("starter"), played=bool(mv and mv > 0),
                            position=a.get("position"))

    elif sp == "nfl":
        # Use weekly NFL rows, which identify the team directly.
        import csv
        game_days = {}
        for g in schedule.values():
            pass
        nfl_games = {}
        pgs = self.root / "data/raw/nfl_games.csv"
        if pgs.exists():
            with pgs.open(errors="replace") as f:
                for r in csv.DictReader(f):
                    if r.get("game_id") and r.get("gameday"):
                        nfl_games[r["game_id"]] = r["gameday"]
        for rel in files("games"):
            for r in self.parquet(rel, ["game_id","gameday"]):
                nfl_games.setdefault(str(r.get("game_id")), str(r.get("gameday")))
        for y in years:
            p = self.root / f"data/raw/nfl_week_{y}.csv"
            if not p.exists():
                continue
            with p.open(errors="replace") as f:
                for r in csv.DictReader(f):
                    gid = r.get("game_id")
                    ds = nfl_games.get(gid)
                    if not ds or ds < lo.isoformat():
                        continue
                    attempts = num(r.get("attempts")) or 0
                    carries = num(r.get("carries")) or 0
                    targets = num(r.get("targets")) or 0
                    tackles = (num(r.get("def_tackles_solo")) or 0) + (num(r.get("def_tackles_with_assist")) or 0)
                    sacks = num(r.get("def_sacks")) or 0
                    pos = r.get("position")
                    score = attempts / 4 + carries + targets + tackles + 2 * sacks
                    add(r.get("team"), gid, iso(_date_start(ds)), r.get("player_display_name"),
                        None, starter=False, played=True, position=pos)
                    tk = self.key(sp, r.get("team"))
                    rec = teams[tk][str(gid)]["players"].get(norm(r.get("player_display_name")))
                    if rec is not None:
                        rec["usage"] = score

    elif sp == "ncaaf":
        ids = {}
        for g in schedule.values():
            for side in ("home", "away"):
                t = g[side]
                if t.get("id"):
                    ids[str(t["id"])] = t.get("abbr")
        p = self.root / "data/raw/cfb/players.jsonl"
        if p.exists():
            with p.open(errors="replace") as f:
                for line in f:
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    ds = str(r.get("date") or "")[:10]
                    if ds < lo.isoformat():
                        continue
                    team = ids.get(str(r.get("team")))
                    if not team:
                        continue
                    g = schedule.get(str(r.get("event")))
                    st = g["start"] if g else _date_start(ds)
                    usage = ((num(r.get("attempts")) or 0) / 4 + (num(r.get("carries")) or 0)
                             + (num(r.get("targets")) or 0) + (num(r.get("player_receptions")) or 0))
                    add(team, r.get("event"), iso(st), r.get("display"), None, False, True, r.get("position"))
                    rec = teams[self.key(sp, team)][str(r.get("event"))]["players"].get(norm(r.get("display")))
                    if rec is not None:
                        rec["usage"] = usage

    elif sp == "mlb":
        # Optional normalized pregame history; boxes are accepted only through this generic format.
        pass

    out = {}
    for tk, gs in teams.items():
        out[tk] = sorted(gs.values(), key=lambda g: g["start"])
    return out

def short_key(name):
    words = re.findall(r"[A-Za-z0-9]+", unicodedata.normalize("NFKD", str(name or "")).encode("ascii","ignore").decode())
    if len(words) < 2:
        return norm(name)
    if words[-1].lower() in ("jr", "sr", "ii", "iii", "iv") and len(words) > 2:
        words = words[:-1]
    return norm(words[0][0] + "".join(words[1:]))

def history_player(game, player, sp):
    if not game or not player:
        return None
    ps = game["players"]
    p = ps.get(norm(player))
    if p is not None:
        return p
    if sp == "nhl":
        sk = short_key(player)
        hits = [v for v in ps.values() if short_key(v["name"]) == sk]
        if len(hits) == 1:
            return hits[0]
    return None

def prior_games(self, sp, team, cutoff):
    if not team:
        return []
    hist = load_history(self, sp, cutoff.astimezone(PT).date().isoformat())
    games = hist.get(team) or []
    duration = {"nba": 2.5, "ncaab": 2.5, "nhl": 3, "nfl": 3.5, "ncaaf": 3.5, "mlb": 3.5}.get(sp, 3)
    limit = cutoff - dt.timedelta(hours=duration)
    return [g for g in games if g["start"] <= limit][-12:]


def _method_predictions(self, sp, day, cutoff):
    """Latest prediction document generated no later than the decision cutoff."""
    prefix = "cfb" if sp == "ncaaf" else sp

    def load():
        pdir = self.root / "data/predictions"
        docs = []
        files = list(pdir.glob(f"{prefix}_{day}*.json")) if pdir.exists() else []
        adir = pdir / "archive"
        if adir.exists():
            files += list(adir.glob(f"{prefix}_{day}*.json"))
        for p in files:
            if p.name.endswith(".provenance.json"):
                continue
            x = jload(p, {}) or {}
            gen = parse(x.get("generated"))
            players = x.get("players") or {}
            if not gen or not isinstance(players, dict):
                continue
            idx = {}
            by_team = defaultdict(list)
            for k, v in players.items():
                if not isinstance(v, dict):
                    continue
                name = v.get("display") or k
                rec = {a: v.get(a) for a in (
                    "team","team_name","event_id","injury_status","injury_effective_status",
                    "injury_fetched_at","game_tip_utc","forecast_built_at","projected_minutes",
                    "projected_minutes_adjusted","pregame_starter","position") if a in v}
                rec["display"] = name
                rec["markets"] = {}
                for mk, m in (v.get("markets") or {}).items():
                    if isinstance(m, dict):
                        rec["markets"][mk] = {a: m[a] for a in ("pmf","quantiles","mean") if a in m}
                # NFL documents carry pregame teammate absences.
                inputs = v.get("inputs")
                if isinstance(inputs, dict) and isinstance(inputs.get("current_injuries"), dict):
                    ci = inputs["current_injuries"]
                    rec["current_injuries"] = {
                        "source_timestamp": ci.get("source_timestamp"),
                        "teammates_absent": ci.get("teammates_absent") or [],
                        "recent_qb": ci.get("recent_qb"),
                    }
                n = norm(name)
                idx[n] = rec
                if rec.get("team"):
                    by_team[self.key(sp, rec["team"])].append(rec)
            docs.append({"generated": gen, "path": str(p.relative_to(self.root)),
                         "players": idx, "teams": by_team})
        docs.sort(key=lambda d: d["generated"])
        return docs

    docs = self.cached(("predictions", sp, day), load) or []
    eligible = [d for d in docs if d["generated"] <= cutoff]
    return eligible[-1] if eligible else None

def _game_model(self, sp, day):
    def load():
        if sp == "ncaab":
            rows_by_file = []
            folder = self.root / "research/ncaab/capture/forecasts"
            fs = sorted(folder.glob("forecast_*.parquet")) if folder.exists() else []
            # A small number of recent frozen forecasts supports both live and recent replays.
            for p in fs[-4:]:
                rows = self.parquet(str(p.relative_to(self.root)),
                    ["game_id","state","mean_margin","sd_margin","mean_total","sd_total","min_games",
                     "forecast_created_at","home_abbr","away_abbr","game_day"])
                idx = {}
                for r in rows:
                    idx[str(r.get("game_id"))] = r
                rows_by_file.append((str(p.relative_to(self.root)), idx))
            return {"ncaab": rows_by_file}
        key = "cfb" if sp == "ncaaf" else sp
        p = self.root / f"data/model_gate_cache/gamelines_{key}_{day}.json"
        x = jload(p, {}) or {}
        if x:
            x["_path"] = str(p.relative_to(self.root))
        return x
    # NCAAB forecasts span several dates.
    if sp == "ncaab":
        return self.cached(("game_model", sp), load) or {}
    return self.cached(("game_model", sp, day), load) or {}

def _game_distribution(self, sp, tk, leg, g, team_side, cutoff, kind):
    day = slate_date_from_ticker(tk)
    if not day:
        return None
    # Period markets need a separate distribution; do not substitute full-game scores.
    if info(tk, leg).get("period"):
        return None
    gm = self.game_model(sp, day)
    parts, code = ticker_parts(tk)
    floor = raw_floor(leg)
    side = str(leg.get("side") or "yes").lower()
    if sp == "ncaab":
        if not g:
            return None
        for path, idx in reversed(gm.get("ncaab") or []):
            r = idx.get(str(g["id"]))
            if not r:
                continue
            gen = r.get("forecast_created_at")
            if isinstance(gen, dt.datetime) and gen.tzinfo is None:
                gen = gen.replace(tzinfo=UTC)
            elif isinstance(gen, str):
                try:
                    gd = dt.datetime.fromisoformat(gen.replace("Z","+00:00"))
                    gen = gd if gd.tzinfo else gd.replace(tzinfo=UTC)
                except ValueError:
                    gen = None
            gen = parse(gen)
            if not gen or gen > cutoff or (cutoff-gen).total_seconds() > 24*3600:
                continue
            if str(r.get("state") or "pre") != "pre":
                continue
            mm, sm = num(r.get("mean_margin")), num(r.get("sd_margin"))
            mt, sd = num(r.get("mean_total")), num(r.get("sd_total"))
            mg = num(r.get("min_games"))
            if mg is not None and mg < 3:
                return None
            mm = mm - 0.2936 if mm is not None else None
            sm = sm * 1.085 if sm is not None else None
            mt = mt - 2.55 if mt is not None else None
            sd = sd * 1.085 if sd is not None else None
            if kind == "moneyline":
                mean, sigma, threshold = mm, sm, 0.0
            elif kind == "spread":
                mean, sigma, threshold = mm, sm, floor
            elif kind == "total":
                mean, sigma, threshold = mt, sd, floor
            elif kind == "team_total" and team_side:
                if None in (mm, mt, sm, sd):
                    return None
                mean = (mt + (mm if team_side == "home" else -mm))/2
                sigma = math.sqrt((sm*sm + sd*sd)/4)
                threshold = floor
            else:
                return None
            if mean is None or sigma is None or sigma <= 0 or threshold is None:
                return None
            if kind in ("moneyline","spread"):
                if team_side == "away":
                    mean = -mean
                elif team_side != "home":
                    return None
            yes = 1-phi((threshold-mean)/sigma)
            exact = None
            if kind != "moneyline":
                k = int(math.floor(threshold)+1)
                exact = phi((k+.5-mean)/sigma)-phi((k-.5-mean)/sigma)
            return {"model_p": round(yes if side != "no" else 1-yes,4),
                    "pmf_at_n": round(exact,6) if exact is not None else None,
                    "source": path, "generated": iso(gen), "approximate": True}
        return None

    gen = parse(gm.get("generated"))
    mg = (gm.get("games") or {}).get(code)
    if not mg or not gen or gen > cutoff:
        return None
    samples = mg.get("samples") or []
    if not samples:
        return None
    ts = None
    sel = parts[2] if len(parts)>2 else ""
    for s in ("home","away"):
        t = mg.get(s) or {}
        aliases = {str(t.get("kalshi") or "").upper(), str(t.get("abbr") or "").upper()} - {""}
        if any(re.match("^"+re.escape(a)+r"(?:\d|$)", sel) for a in aliases):
            ts = s
            break
    ts = ts or team_side
    vals = []
    for pair in samples:
        if not isinstance(pair,(list,tuple)) or len(pair)<2:
            continue
        h,a = float(pair[0]),float(pair[1])
        if kind in ("moneyline","spread"):
            if ts not in ("home","away"):
                return None
            vals.append(h-a if ts=="home" else a-h)
        elif kind == "total":
            vals.append(h+a)
        elif kind == "team_total":
            if ts not in ("home","away"):
                return None
            vals.append(h if ts=="home" else a)
        else:
            return None
    if not vals:
        return None
    threshold = 0.0 if kind=="moneyline" else floor
    if threshold is None:
        return None
    win=sum(v>threshold for v in vals)
    lose=sum(v<threshold for v in vals)
    yes=(win+.5)/(win+lose+1.0)
    exact=None
    if kind!="moneyline":
        k=math.floor(threshold)+1
        exact=sum(v==k for v in vals)/len(vals)
    return {"model_p":round(yes if side!="no" else 1-yes,4),
            "pmf_at_n":round(exact,6) if exact is not None else None,
            "source":gm.get("_path"),"generated":iso(gen),"approximate":False}


def _availability_files(self, sp, kind, cutoff):
    """Latest availability document captured at or before cutoff, across the recent days."""
    day = cutoff.astimezone(PT).date()
    out = []
    for off in range(0, 4):
        d = (day-dt.timedelta(days=off)).isoformat()
        folder=self.root/"research/availability/snapshots"/d
        def listing(folder=folder):
            if not folder.is_dir():
                return []
            return sorted(folder.glob(f"{sp}_{kind}_*.json"), key=lambda p:p.stat().st_mtime, reverse=True)
        files=self.cached(("avail_list",sp,kind,d),listing) or []
        for p in files:
            # Filename time avoids reading every large NFL document.
            m=re.search(r"_(\d{4})PT\.json$",p.name)
            if m:
                try:
                    ft=dt.datetime.combine(dt.date.fromisoformat(d),dt.time(int(m.group(1)[:2]),int(m.group(1)[2:])),tzinfo=PT).astimezone(UTC)
                except ValueError:
                    ft=None
                if ft and ft>cutoff:
                    continue
            out.append(p)
        if out:
            # Include previous day only if needed; caller scans in order.
            break_here=True
    return out

def _injuries(self, sp, cutoff):
    """All latest injury states as of cutoff. No row limit is applied."""
    ck=("injury_state",sp,cutoff.isoformat())
    def build():
        def dbload():
            return self.query("snapshots.db",
                """SELECT team,player,status,detail,report_time,fetched_at,source
                   FROM injury_snapshot WHERE lower(league)=?
                   ORDER BY julianday(fetched_at), id""",(sp,))
        rows=self.cached(("injury_db",sp),dbload) or []

        master=self.cached(("master_news",sp),lambda:self.query("master.db",
            """SELECT team,player,status,detail,first_seen AS fetched_at,source
               FROM news_log WHERE lower(league)=? AND kind='injury'
               ORDER BY julianday(first_seen)""",(sp,))) or []

        selected=[]
        cutoff_s=cutoff
        lower=cutoff-dt.timedelta(days=14)
        eligible=[]
        for r in rows:
            ft=parse(r.get("fetched_at"))
            rt=parse(r.get("report_time"))
            if ft and lower<=ft<=cutoff_s and (rt is None or rt<=cutoff_s):
                eligible.append((ft,r))

        # Full timestamped ESPN captures also cover college and MLB.
        feed=None
        for p in _availability_files(self,sp,"inj",cutoff):
            def read_av(p=p):
                x=jload(p,{}) or {}
                ts=parse(x.get("timestamp"))
                mt=file_time(p)
                if ts is None:
                    ts=mt
                else:
                    ts=max(ts,mt)
                vals=[]
                for team in x.get("injuries") or []:
                    tn=team.get("displayName") or (team.get("team") or {}).get("displayName")
                    for a in team.get("injuries") or []:
                        athlete=a.get("athlete") or {}
                        at=athlete.get("team") or {}
                        name=tn or at.get("displayName")
                        ab=at.get("abbreviation")
                        if ab and sp not in PRO:
                            self.register(sp,ab,[name,at.get("displayName")])
                        vals.append({"team":name or ab,"player":athlete.get("displayName"),
                                     "status":a.get("status"),"detail":a.get("shortComment") or a.get("longComment"),
                                     "report_time":a.get("date"),"fetched_at":iso(ts),
                                     "source":"ESPN availability","position":(athlete.get("position") or {}).get("abbreviation")})
                return {"ts":ts,"rows":vals,"path":str(p.relative_to(self.root)),
                        "success":x.get("status") in (None,"success")}
            av=self.cached(("avail_file",str(p)),read_av)
            if av and av["ts"]<=cutoff and av["success"]:
                feed=av
                break

        for p in []:
            pass

        # Generic normalized feed for any sport, owned separately from production databases.
        generic=self.cached(("generic_injuries",),lambda:_generic_injuries(self)) or []
        generic_seen=None
        for r in generic:
            if str(r.get("sport") or "").lower() in ((sp,"cfb") if sp=="ncaaf" else (sp,"cbb") if sp=="ncaab" else (sp,)):
                ft=parse(r.get("fetched_at"))
                if ft and lower<=ft<=cutoff:
                    generic_seen=ft if generic_seen is None or ft>generic_seen else generic_seen
                    if r.get("player"):
                        eligible.append((ft,r))

        if not eligible:
            for r in master:
                ft=parse(r.get("fetched_at"))
                if ft and lower<=ft<=cutoff:
                    eligible.append((ft,r))

        if feed:
            # A full ESPN report supersedes older ESPN entries, including players removed from it.
            espn_sources={"ESPN injuries","ESPN availability"}
            eligible=[(ft,r) for ft,r in eligible
                      if not (r.get("source") in espn_sources and ft<=feed["ts"])]
            for r in feed["rows"]:
                rt=parse(r.get("report_time"))
                if rt is None or rt<=cutoff:
                    eligible.append((feed["ts"],r))

        eligible.sort(key=lambda x:x[0])
        by_team=defaultdict(dict)
        by_player=defaultdict(list)
        latest={}
        for ft,r in eligible:
            pn=norm(r.get("player"))
            if not pn:
                continue
            tk=self.key(sp,r.get("team"))
            latest[(tk,pn)]=(ft,r)

        for (tk,pn),(ft,r) in latest.items():
            by_team[tk][pn]=r
            by_player[pn].append(r)

        times=[ft for ft,_ in eligible]
        if feed:
            times.append(feed["ts"])
        asof=max(times) if times else None
        sources=sorted({str(r.get("source") or "injury_snapshot") for _,r in eligible})
        if feed and "ESPN availability" not in sources:
            sources.append("ESPN availability")
        coverage="reported" if eligible else (
            "feed_empty" if feed or generic_seen else "unavailable")
        return {"teams":by_team,"players":by_player,"asof":iso(asof),
                "coverage":coverage,"sources":sources}
    return self.cached(ck,build) or {"teams":{},"players":{},"asof":None,"coverage":"unavailable","sources":[]}

def _generic_injuries(self):
    out=[]
    paths=[self.root/"research/telemetry/pregame_injuries.jsonl",
           self.root/"research/scout/ncaab_injury_sample.jsonl"]
    for p in paths:
        if not p.exists():
            continue
        with p.open(errors="replace") as f:
            for line in f:
                try:
                    r=json.loads(line)
                except ValueError:
                    continue
                if not isinstance(r,dict):
                    continue
                if p.name=="ncaab_injury_sample.jsonl":
                    r=dict(r,sport="ncaab",detail=r.get("note"))
                out.append(r)
    return out

def _lineups(self,sp):
    def load():
        rows=self.query("snapshots.db",
            """SELECT event_id,team,player,starter,status,fetched_at,source
               FROM lineup_snapshot WHERE lower(league)=?
               ORDER BY julianday(fetched_at),id""",(sp,))
        idx=defaultdict(list)
        for r in rows:
            idx[self.key(sp,r.get("team"))].append(r)
        if sp=="nhl":
            dfo=self.query("lineups.db",
                """SELECT snapshot_day,captured_at,teamAbbreviation,name,positionIdentifier,
                          categoryIdentifier,injuryStatus
                   FROM dfo_lines WHERE categoryIdentifier='ev'""")
            for r in dfo:
                pos=str(r.get("positionIdentifier") or "")
                idx[self.key(sp,r.get("teamAbbreviation"))].append({
                    "event_id":None,"snapshot_day":r.get("snapshot_day"),
                    "team":r.get("teamAbbreviation"),"player":r.get("name"),
                    "starter":int(pos in ("g1",)),"status":"projected",
                    "fetched_at":r.get("captured_at"),"source":"Daily Faceoff lines",
                    "position":pos})
        return idx
    return self.cached(("lineups",sp),load) or {}

def _goalies(self,day):
    def load():
        rows=[]
        for r in self.query("snapshots.db",
            """SELECT event_id,team,goalie,status,backup,fetched_at,source
               FROM goalie_snapshot"""):
            rows.append(dict(r))
        for r in self.query("nhl_goalie_pretip.sqlite3",
            """SELECT captured_at,slate_date,game_id,start_utc,away_team,home_team,
                      away_goalie,away_status,home_goalie,home_status
               FROM goalie_pretip_snapshots WHERE slate_date=?""",(day,)):
            for side in ("away","home"):
                rows.append({"event_id":None,"slate_date":day,"team":r.get(side+"_team"),
                             "goalie":r.get(side+"_goalie"),
                             "status":str(r.get(side+"_status") or "unknown").lower(),
                             "backup":None,"fetched_at":r.get("captured_at"),
                             "source":"data/nhl_goalie_pretip.sqlite3"})
        return rows
    return self.cached(("goalies",day),load) or []

def _rotowire(self,sp,day):
    def load():
        rows=self.query("lineups.db",
            """SELECT snapshot_day,captured_at,sport,team,name,player_url,minutes
               FROM rw_proj_minutes WHERE lower(sport)=? AND snapshot_day=?""",(sp,day))
        for r in rows:
            name=str(r.get("name") or "").split("\n")[0].strip()
            url=str(r.get("player_url") or "")
            slug=url.rstrip("/").split("/")[-1]
            slug=re.sub(r"-\d+$","",slug)
            r["clean_name"]=name
            r["url_name"]=slug.replace("-"," ") if slug else ""
        return rows
    return self.cached(("rotowire",sp,day),load) or []


def _rotation(sp, games, player, projected=None):
    vals=[]
    starts=0
    appearances=0
    for g in games[-10:]:
        p=history_player(g,player,sp)
        if p and p.get("played"):
            appearances+=1
            starts+=int(bool(p.get("starter")))
            if p.get("minutes") is not None:
                vals.append(p["minutes"])
    avg=sum(vals)/len(vals) if vals else None
    if sp in ("nba","ncaab"):
        threshold=15.0 if sp=="nba" else 18.0
        if avg is not None:
            rot=avg>=threshold or starts>=2
        elif projected is not None and projected>0:
            rot=projected>=threshold
        else:
            rot=None if not games else False
    elif sp=="nhl":
        if avg is not None:
            rot=avg>=10 or starts>=1
        else:
            rot=None if not games else False
    elif sp in ("nfl","ncaaf"):
        usages=[]
        for g in games[-10:]:
            p=history_player(g,player,sp)
            if p:
                usages.append(num(p.get("usage")) or 0)
        if usages:
            avg_use=sum(usages)/len(usages)
            rot=avg_use>=2.0 or (appearances>=3 and avg_use>=1.0)
        else:
            rot=None
    else:
        rot=None if not appearances else appearances>=2
    return {"rotation":rot,"avg_minutes":round(avg,2) if avg is not None else None,
            "appearances":appearances,"starts":starts}

def _team_context(self,sp,tk,day,g,team,cutoff,tip):
    ck=("team_context",sp,day,str(g["id"]) if g else code_of(tk),team,cutoff.isoformat(),iso(tip))
    def build():
        injuries=_injuries(self,sp,cutoff)
        games=prior_games(self,sp,team,cutoff)
        last=games[-1] if games else None
        pred=_method_predictions(self,sp,day,cutoff) if day else None

        team_inj=dict(injuries["teams"].get(team,{})) if team else {}
        # NFL model inputs are a fallback source of announced pregame absences.
        if pred and team:
            for pr in pred["teams"].get(team,[]):
                ci=pr.get("current_injuries") or {}
                ct=parse(ci.get("source_timestamp"))
                if ct and ct<=cutoff:
                    for a in ci.get("teammates_absent") or []:
                        pn=norm(a.get("player"))
                        if pn and pn not in team_inj:
                            team_inj[pn]={"player":a.get("player"),"status":a.get("status"),
                                "report_time":a.get("published_at"),"fetched_at":ci.get("source_timestamp"),
                                "source":pred["path"]}

        relevant=[]
        excluded={"non_rotation":0,"long_term":0}
        late=False
        for pn,r in team_inj.items():
            if not is_out(r.get("status")):
                continue
            player=r.get("player")
            pr=(pred or {}).get("players",{}).get(pn,{})
            projected=num(first(pr.get("projected_minutes_adjusted"),pr.get("projected_minutes")))
            rot=_rotation(sp,games,player,projected)
            rt=parse(r.get("report_time"))
            ft=parse(r.get("fetched_at"))

            newly=None
            if last:
                lp=history_player(last,player,sp)
                played_last=bool(lp and lp.get("played"))
                if played_last:
                    newly=True
                else:
                    newly=False
            elif rt and tip:
                newly=(tip-rt).total_seconds()<=48*3600 and rt<=cutoff

            recent_count=0
            for gg in games[-3:]:
                hp=history_player(gg,player,sp)
                if hp and hp.get("played"):
                    recent_count+=1
            long_term=bool(games and recent_count==0)
            if str(r.get("status") or "").lower() in ("injured reserve","ir","ltir") and not newly and last:
                long_term=True

            is_rot=rot["rotation"]
            # Football feeds omit offensive linemen and many defenders.
            # Keep a newly announced absence when there is no usable history, and label it.
            unknown_new=False
            if is_rot is None and sp in ("nfl","ncaaf","mlb"):
                detail=(str(r.get("detail") or "")).lower()
                if newly and rt and (cutoff-rt).total_seconds()<=7*86400:
                    if any(w in detail for w in ("starter","starting","star ")):
                        is_rot=True
                        unknown_new=True

            if long_term:
                excluded["long_term"]+=1
                continue
            if not is_rot:
                excluded["non_rotation"]+=1
                continue

            is_late=bool(rt and tip and rt<=cutoff and 0<=(tip-rt).total_seconds()<=6*3600
                         and (newly is not False))
            late=late or is_late
            item={"player":player,"status":r.get("status"),"report_time":r.get("report_time"),
                  "fetched_at":r.get("fetched_at"),"newly_out_since_last_game":newly}
            if rot["avg_minutes"] is not None:
                item["recent_avg_minutes"]=rot["avg_minutes"]
            if unknown_new:
                item["rotation_basis"]="injury_report"
            relevant.append(item)

        relevant.sort(key=lambda x:(not bool(x["newly_out_since_last_game"]),
                                    -(x.get("recent_avg_minutes") or 0),str(x["player"])))

        # Lineups: choose the latest eligible capture for this team and this game.
        lineup_rows=[]
        if team:
            groups=defaultdict(list)
            for r in _lineups(self,sp).get(team,[]):
                ft=parse(r.get("fetched_at"))
                if not ft or ft>cutoff:
                    continue
                eid=r.get("event_id")
                if eid is not None and g and str(eid)!=str(g["id"]):
                    continue
                if r.get("snapshot_day"):
                    if r["snapshot_day"]!=day:
                        continue
                elif eid is None or not g:
                    if (cutoff-ft).total_seconds()>36*3600:
                        continue
                    if tip and (tip-ft).total_seconds()>48*3600:
                        continue
                groups[(str(eid or ""),r.get("source"),r.get("fetched_at"))].append(r)
            if groups:
                def group_rank(k):
                    rows=groups[k]
                    meaningful=any(str(r.get("status") or "").lower() not in ("","unknown") for r in rows)
                    return (meaningful,parse(k[2]) or dt.datetime.min.replace(tzinfo=UTC))
                chosen=max(groups,key=group_rank)
                lineup_rows=groups[chosen]

        lineup=None
        if lineup_rows:
            starters=[r.get("player") for r in lineup_rows if r.get("starter")]
            statuses=sorted({str(r.get("status")) for r in lineup_rows if r.get("status")})
            lineup={"type":"lineup","starters":starters[:20],
                    "players":[r.get("player") for r in lineup_rows][:25],
                    "status":"confirmed" if statuses==["confirmed"] else ",".join(statuses) or "unknown",
                    "fetched_at":lineup_rows[0].get("fetched_at"),
                    "source":lineup_rows[0].get("source")}
        elif last:
            hist_starters=[p["name"] for p in last["players"].values() if p.get("starter") and p.get("played")]
            if sp in ("nfl","ncaaf") and not hist_starters:
                ranked=sorted((p for p in last["players"].values() if p.get("played")),
                              key=lambda p:-(p.get("usage") or 0))
                hist_starters=[p["name"] for p in ranked[:5]]
            if not hist_starters:
                ranked=sorted((p for p in last["players"].values() if p.get("played")),
                              key=lambda p:-(p.get("minutes") or 0))
                hist_starters=[p["name"] for p in ranked[:5]]
            out_names={norm(x["player"]) for x in relevant}
            expected=[n for n in hist_starters if norm(n) not in out_names]
            if hist_starters:
                lineup={"type":"previous_game","starters":expected,"players":expected,
                        "status":"estimated_from_previous_game","previous_game_id":last["id"],
                        "fetched_at":iso(last["start"]+dt.timedelta(hours=4))}
        elif pred and team:
            ps=pred["teams"].get(team,[])
            starters=[p["display"] for p in ps if p.get("pregame_starter")]
            if starters:
                lineup={"type":"model_projection","starters":starters,"players":starters,
                        "status":"projected","fetched_at":iso(pred["generated"]),"source":pred["path"]}

        goalie=None
        if sp=="nhl" and team:
            candidates=[]
            for r in _goalies(self,day):
                if self.key(sp,r.get("team"))!=team:
                    continue
                ft=parse(r.get("fetched_at"))
                if not ft or ft>cutoff:
                    continue
                if r.get("slate_date") and r["slate_date"]!=day:
                    continue
                if r.get("event_id") is not None and g and str(r["event_id"])!=str(g["id"]):
                    continue
                if r.get("event_id") is not None and not g:
                    if (cutoff-ft).total_seconds()>24*3600 or ft.astimezone(PT).date().isoformat()>day:
                        continue
                    # Without a matched game, require the goalie snapshot to be near this slate.
                    if abs((dt.date.fromisoformat(day)-ft.astimezone(PT).date()).days)>1:
                        continue
                candidates.append((ft,r))
            named=[x for x in candidates if str(x[1].get("goalie") or "").strip()
                   and not x[1].get("backup")]
            if named:
                ft,r=max(named,key=lambda x:x[0])
                goalie={"type":"goalie","goalie":r["goalie"],"status":r.get("status") or "unknown",
                        "backup":None,"fetched_at":r.get("fetched_at"),"source":r.get("source")}
            else:
                for r in reversed(_lineups(self,sp).get(team,[])):
                    ft=parse(r.get("fetched_at"))
                    if r.get("position")=="g1" and r.get("snapshot_day")==day and ft and ft<=cutoff:
                        goalie={"type":"goalie","goalie":r.get("player"),"status":"projected",
                                "backup":None,"fetched_at":r.get("fetched_at"),"source":r.get("source")}
                        break
            if goalie:
                backups=[]
                for r in _lineups(self,sp).get(team,[]):
                    ft=parse(r.get("fetched_at"))
                    if r.get("position")=="g2" and r.get("snapshot_day")==day and ft and ft<=cutoff:
                        backups.append((ft,r.get("player")))
                if backups:
                    goalie["backup"]=max(backups,key=lambda x:x[0])[1]

        qb=None
        if sp in ("nfl","ncaaf"):
            qbs=Counter()
            for gg in games[-3:]:
                for p in gg["players"].values():
                    if p.get("position")=="QB" and (p.get("usage") or 0)>0:
                        qbs[p["name"]]+=p.get("usage") or 0
            name=qbs.most_common(1)[0][0] if qbs else None
            if pred and team:
                for pr in pred["teams"].get(team,[]):
                    q=(pr.get("current_injuries") or {}).get("recent_qb")
                    if q:
                        name=q
                        break
            if name:
                ir=team_inj.get(norm(name))
                qb={"player":name,"status":ir.get("status") if ir else "not_listed",
                    "report_time":ir.get("report_time") if ir else None}

        proxy=[]
        if last and injuries["coverage"]!="reported":
            for gg in games[-6:-1]:
                pass
            seen=set()
            for gg in games[-10:-1]:
                for pn,p in gg["players"].items():
                    if pn in seen:
                        continue
                    seen.add(pn)
                    rot=_rotation(sp,games,p["name"])
                    lp=history_player(last,p["name"],sp)
                    if rot["rotation"] and not (lp and lp.get("played")):
                        proxy.append({"player":p["name"],"recent_avg_minutes":rot["avg_minutes"]})
            proxy.sort(key=lambda x:-(x.get("recent_avg_minutes") or 0))

        return {"team":team,"injuries":team_inj,"relevant":relevant,"excluded":excluded,
                "late":late,"lineup":lineup,"goalie":goalie,"qb":qb,"games":games,
                "proxy":proxy[:8],"pred":pred}
    return self.cached(ck,build)

def code_of(tk):
    return ticker_parts(tk)[1]


def _resolve_team(self,sp,tk,leg,g,player,pred,cutoff):
    parts,code=ticker_parts(tk)
    suffix=parts[2] if len(parts)>2 else ""
    kind=info(tk,leg)["kind"]

    def canonical(v):
        if not v:
            return None
        s=self.side_of(sp,g,v)
        if s:
            return self.team_key_in_game(sp,g,s)
        return self.key(sp,v)

    explicit=first(leg.get("player_team"),leg.get("team")) if kind=="prop" else leg.get("team")
    if isinstance(explicit,dict):
        explicit=first(explicit.get("abbreviation"),explicit.get("abbr"),explicit.get("name"))
    if explicit:
        return canonical(explicit),"recorded"

    if kind=="total":
        return None,None

    candidates=[]
    if g:
        for s in ("away","home"):
            for a in self.codes(sp,g[s]):
                candidates.append((a,self.team_key_in_game(sp,g,s)))
    elif sp in PRO:
        for a in PRO_CODES[sp]:
            if code.startswith(a) or code.endswith(a):
                candidates.append((a,self.key(sp,a)))
    candidates.sort(key=lambda x:len(x[0]),reverse=True)

    matches=[]
    for a,k in candidates:
        if suffix.startswith(a):
            rest=suffix[len(a):]
            if kind!="prop" and rest and not rest[0].isdigit():
                continue
            matches.append((a,k))
    if matches:
        longest=len(matches[0][0])
        best={k for a,k in matches if len(a)==longest}
        if len(best)==1:
            return next(iter(best)),"ticker"

    if player and pred:
        pr=pred["players"].get(norm(player))
        if pr and pr.get("team"):
            return canonical(pr["team"]),"pregame_prediction"
    if player:
        injuries=_injuries(self,sp,cutoff)
        hits=[]
        for r in injuries["players"].get(norm(player),[]):
            k=canonical(r.get("team"))
            if not g or self.side_of(sp,g,k):
                hits.append(k)
        if len(set(hits))==1:
            return hits[0],"pregame_injury"

    if g and kind!="prop":
        parts2=parts[1] if len(parts)>1 else ""
        title=str(first(leg.get("market_title"),leg.get("yes_sub_title"),leg.get("title")) or "").lower()
        # Last resort for college spread/team-total abbreviations.
        hits=[]
        m=re.match(r"^([A-Z]+)",suffix)
        sel=m.group(1) if m else ""
        if sel:
            if code.startswith(sel) and not code.endswith(sel):
                hits.append("away")
            elif code.endswith(sel) and not code.startswith(sel):
                hits.append("home")
        if len(hits)==1:
            return self.team_key_in_game(sp,g,hits[0]),"ticker"
    return None,None

def enrich(self,leg,sport,snapshot_ts=None,skip_reason=None):
    tk=str(leg.get("ticker") or leg.get("market_ticker") or "")
    sp=str(sport or sport_from_ticker(tk)).lower()
    sp={"cb":"ncaab","cbb":"ncaab","ncaamb":"ncaab","cfb":"ncaaf"}.get(sp,sp)
    ts=snapshot_ts or leg.get("snapshot_ts") or leg.get("ts_pt") or now_pt_iso()
    snap=parse(ts) or dt.datetime.now(UTC)
    day=slate_date_from_ticker(tk)
    g=self.game(sp,tk) if tk else None
    mi=info(tk,leg)
    kind=mi["kind"]

    reliable=[]
    for k in ("game_tip_utc","tip","tip_pt"):
        t=parse(leg.get(k))
        if t:
            reliable.append((t,k))
    if g:
        versions=[(ft,st) for ft,st in g.get("versions",[]) if ft<=snap and st]
        if versions:
            gt=max(versions,key=lambda x:x[0])[1]
        else:
            gt=g["start"]
        reliable.append((gt,"schedule"))
    t=parse(leg.get("sharp_commence_utc"))
    if t:
        reliable.append((t,"sharp_commence_utc"))
    if reliable:
        tip,tip_source=min(reliable,key=lambda x:x[0])
    else:
        tip,tip_source=None,None
        for k in ("start_utc","tip_ts","commence_time","start_iso","start_time","game_time_pt","occurrence_utc"):
            t=parse(leg.get(k))
            if t:
                tip,tip_source=t,("kalshi_occurrence_datetime(unreliable)"
                    if k in ("start_utc","occurrence_utc") and "unreliable" in str(leg.get("start_source") or "")
                    else k)
                break

    cutoff=snap
    strict=False
    if tip:
        cutoff=min(snap,tip)
        strict=snap<tip and str(leg.get("phase") or "").lower() not in ("live","in","post")

    line=normalized_line(leg)
    floor=raw_floor(leg)
    pred=_method_predictions(self,sp,day,cutoff) if day and sp!="other" else None

    player=first(leg.get("player"),leg.get("player_name"))
    parts,_=ticker_parts(tk)
    suffix=parts[2] if len(parts)>2 else ""
    if not player and kind=="prop":
        subtitle=str(leg.get("yes_sub_title") or "")
        if ":" in subtitle:
            player=subtitle.split(":")[0].strip()
    if not player and kind=="prop" and suffix:
        # Recover a player name from the ticker only when a pregame prediction matches uniquely.
        if pred:
            hits=[]
            for pn,pr in pred["players"].items():
                tm=pr.get("team")
                if not tm:
                    continue
                words=re.findall(r"[a-z0-9]+",unicodedata.normalize("NFKD",str(pr["display"])).encode("ascii","ignore").decode().lower())
                if len(words)<2:
                    continue
                token=(words[0][0]+norm("".join(words[1:]))).upper()
                aliases={str(tm).upper()}
                if sp in PRO:
                    aliases|={a for a in PRO_CODES[sp] if self.key(sp,a)==self.key(sp,tm)}
                if any(suffix.startswith(a+token) for a in aliases):
                    hits.append(pr["display"])
            if len(set(hits))==1:
                player=hits[0]

    team,team_source=_resolve_team(self,sp,tk,leg,g,player,pred,cutoff)
    team_side=self.side_of(sp,g,team) if team else None
    if team and g and team_side is None:
        # Preserve explicit team, but don't attach it to the wrong side.
        pass
    opponent=None
    if g and team_side:
        opponent=self.team_key_in_game(sp,g,"away" if team_side=="home" else "home")

    pr=(pred or {}).get("players",{}).get(norm(player),{}) if player else {}
    if pr:
        fb=parse(pr.get("forecast_built_at"))
        if fb and fb>cutoff:
            pr={}

    market={}
    market_source=None
    market_generated=None
    stat=prop_stat(tk)
    if kind=="prop":
        mk=leg.get("model_market") or PROP_MAP.get(stat)
        if pr and mk:
            market=(pr.get("markets") or {}).get(mk) or {}
            if market:
                market_source=pred["path"]
                market_generated=iso(pred["generated"])
        if sp=="nba" and stat in ("STL","BLK","STOCK","2D") and player and day:
            rp=self.root/f"data/predictions/rare/nba_rare_{day}.json"
            def read_rare():
                x=jload(rp,{}) or {}
                return {"generated":x.get("generated"),
                        "players":{norm(v.get("display") or k):v for k,v in (x.get("players") or {}).items() if isinstance(v,dict)}}
            rare=self.cached(("rare",day),read_rare) or {}
            rt=parse(rare.get("generated"))
            if rt and rt<=cutoff:
                rr=(rare.get("players") or {}).get(norm(player)) or {}
                rm=(rr.get("markets") or {}).get(mk) or {}
                if rm:
                    market=dict(rm)
                    market["rare"]=True
                    market_source=str(rp.relative_to(self.root))
                    market_generated=iso(rt)

    distribution_line=line
    side=str(leg.get("side") or "yes").lower()
    carried=False
    if kind=="prop" and not market and player and day:
        # Next-day forecasts are sometimes published after this pool. Use only an
        # earlier available forecast for the point mass, and label the carry-over.
        for off in (1,2):
            prev=(dt.date.fromisoformat(day)-dt.timedelta(days=off)).isoformat()
            old=_method_predictions(self,sp,prev,cutoff)
            opr=(old or {}).get("players",{}).get(norm(player),{})
            mk=leg.get("model_market") or PROP_MAP.get(stat)
            om=(opr.get("markets") or {}).get(mk) or {}
            ob=parse(opr.get("forecast_built_at"))
            if om and (ob is None or ob<=cutoff):
                market=om
                market_source=old["path"]
                market_generated=iso(old["generated"])
                carried=True
                break
    exact,derived_p,approx=market_values(market,distribution_line,side)
    if carried:
        derived_p=None
    if market.get("rare") and derived_p is None and market.get("p_yes") is not None:
        py=num(market.get("p_yes"))
        if py is not None:
            derived_p=round(py if side!="no" else 1-py,4)

    gm=None
    if kind not in ("prop","other"):
        gm=_game_distribution(self,sp,tk,leg,g,team_side,cutoff,kind)
        if gm:
            exact=gm["pmf_at_n"]
            derived_p=gm["model_p"]
            approx=gm["approximate"]
            market_source=gm["source"]
            market_generated=gm["generated"]

    attached=num(leg.get("pmf_at_n"))
    if attached is None:
        attached=pmf_value(leg.get("pmf"),line)
    if attached is not None:
        exact=round(attached,6)
        approx=False

    minutes=None
    minutes_source=None
    for k in ("minutes_forecast","projected_minutes_adjusted","projected_minutes","proj_min","proj_minutes"):
        v=num(leg.get(k))
        if v is not None:
            minutes,minutes_source=v,"recorded:"+k
            break
    if minutes is None and pr:
        for k in ("projected_minutes_adjusted","projected_minutes"):
            v=num(pr.get(k))
            if v is not None:
                minutes,minutes_source=v,pred["path"]
                break

    # No verified tip: don't claim that any attached context is pregame.
    # Still omit context when the snapshot itself is later than the unknown game.
    ctx={
        "snapshot_ts":ts,
        "tip_ts":iso(tip),
        "tip_source":tip_source,
        "pregame_status":"unknown_tip" if tip is None else ("pregame" if strict else "not_pregame"),
        "pregame_cutoff":iso(cutoff),
        "normalized_line":line,
        "raw_line":leg.get("line"),
        "floor_strike":first(leg.get("floor_strike"),floor),
        "pmf_at_n":round(exact,6) if exact is not None else None,
        "minutes_forecast":round(minutes,3) if minutes is not None else None,
        "skip_reason":skip_reason,
        "player":player,
        "team":team,
        "team_source":team_source,
        "opponent":opponent,
    }
    if market_source:
        ctx["distribution_source"]=market_source
        ctx["distribution_generated"]=market_generated
        if approx:
            ctx["pmf_approximate"]=True
        if kind=="prop" and carried:
            ctx["distribution_previous_day"]=True
    if g:
        ctx["game_id"]=g["id"]
        ctx["home_team"]=self.team_key_in_game(sp,g,"home")
        ctx["away_team"]=self.team_key_in_game(sp,g,"away")

    # At exact tip, exclude data captured at tip by moving the cutoff back one microsecond.
    data_cutoff=cutoff
    if tip and data_cutoff>=tip:
        data_cutoff=tip-dt.timedelta(microseconds=1)

    teams=[]
    if team:
        teams=[team]
    elif g and kind=="total":
        teams=[self.team_key_in_game(sp,g,"away"),self.team_key_in_game(sp,g,"home")]

    contexts=[]
    for t in teams:
        c=_team_context(self,sp,tk,day,g,t,data_cutoff,tip)
        if c:
            contexts.append(c)

    pn=norm(player)
    relevant=[]
    all_team_inj={}
    for c in contexts:
        all_team_inj.update(c["injuries"])
        for r in c["relevant"]:
            if pn and norm(r["player"])==pn:
                continue
            item=dict(r)
            if len(contexts)>1:
                item["team"]=c["team"]
            relevant.append(item)

    inj=_injuries(self,sp,data_cutoff)
    player_inj=None
    if pn:
        r=all_team_inj.get(pn)
        if r is None and not team:
            rr=inj["players"].get(pn) or []
            r=rr[-1] if rr else None
        if r:
            player_inj={k:r.get(k) for k in ("status","report_time","fetched_at")}
            player_inj["detail"]=str(r.get("detail") or "")[:160]

    lineup=None
    lineup_players=[]
    if len(contexts)==1:
        c=contexts[0]
        lu=c["lineup"]
        if lu:
            lineup_players=list(lu.get("players") or [])
            lineup={k:v for k,v in lu.items() if k!="players"}
            if pn:
                names=[norm(n) for n in lu.get("players") or []]
                starters=[norm(n) for n in lu.get("starters") or []]
                listed=pn in names
                starter=pn in starters
                if sp=="nhl" and not listed:
                    shorts=[short_key(n) for n in lu.get("players") or []]
                    listed=short_key(player) in shorts
                    if str(lu.get("type"))=="previous_game":
                        starter=short_key(player) in [short_key(n) for n in lu.get("starters") or []]
                # For NHL, starter marks the goalie; don't label every skater a bench player.
                lineup["player_listed"]=listed
                if not (sp=="nhl" and lu.get("type")=="lineup"):
                    lineup["starter"]=starter
        if c["goalie"]:
            if lineup:
                lineup=dict(lineup)
                lineup["goalie"]=c["goalie"]["goalie"]
                lineup["goalie_status"]=c["goalie"]["status"]
                lineup["goalie_fetched_at"]=c["goalie"]["fetched_at"]
            else:
                lineup=dict(c["goalie"])
            ctx["pregame_goalie"]=dict(c["goalie"])

    elif len(contexts)>1:
        sides={}
        for c in contexts:
            lu=c["lineup"]
            if lu or c["goalie"]:
                sides[c["team"]]={
                    "starters":(lu or {}).get("starters",[]),
                    "status":(lu or {}).get("status"),
                    "fetched_at":(lu or {}).get("fetched_at"),
                }
                if c["goalie"]:
                    sides[c["team"]]["goalie"]=c["goalie"]["goalie"]
                    sides[c["team"]]["goalie_status"]=c["goalie"]["status"]
                    sides[c["team"]]["goalie_fetched_at"]=c["goalie"]["fetched_at"]
        if sides:
            lineup={"type":"both_teams","teams":sides}

    if minutes is None and player and day:
        for r in sorted(_rotowire(self,sp,day),key=lambda r:parse(r.get("captured_at")) or dt.datetime.min.replace(tzinfo=UTC),reverse=True):
            ft=parse(r.get("captured_at"))
            if not ft or ft>data_cutoff:
                continue
            if pn in (norm(r.get("clean_name")),norm(r.get("url_name"))):
                if team and self.key(sp,r.get("team"))!=team:
                    continue
                v=num(r.get("minutes"))
                if v is not None:
                    minutes,minutes_source=v,"data/lineups.db:rw_proj_minutes"
                    break

    games=contexts[0]["games"] if len(contexts)==1 else []
    if player and games:
        recent=[]
        for gg in games[-10:]:
            hp=history_player(gg,player,sp)
            if hp and hp.get("played") and hp.get("minutes") is not None:
                recent.append(hp["minutes"])
        if recent:
            recent=recent[-5:]
            avg=round(sum(recent)/len(recent),2)
            ctx["recent_avg_minutes"]=avg
            if minutes is None:
                minutes,minutes_source=avg,"estimate:previous_games_average"
    ctx["minutes_forecast"]=round(minutes,3) if minutes is not None else None
    if minutes_source:
        ctx["minutes_forecast_source"]=minutes_source

    new=[r for r in relevant if r.get("newly_out_since_last_game") is True]
    excluded=Counter()
    for c in contexts:
        excluded.update(c["excluded"])

    ctx.update({
        "pregame_injury_status":player_inj,
        "pregame_lineup_status":lineup,
        "teammate_out_announced_pregame":bool(relevant),
        "teammate_out_count_pregame":len(relevant),
        "teammate_out_list":relevant[:10],
        "teammate_newly_out_since_last_game":bool(new),
        "teammate_newly_out_list":[r["player"] for r in new][:10],
        "teammate_out_excluded_counts":dict(excluded),
        "teammate_late_absence_announced_pregame":any(c["late"] for c in contexts),
        "injury_snapshot_asof_ts":inj["asof"],
        "injury_coverage":inj["coverage"],
    })
    if games:
        ctx["previous_team_game_ts"]=iso(games[-1]["start"])
    departed=sum(r.get("recent_avg_minutes") or 0 for r in new)
    if new and sp in ("nba","ncaab","nhl"):
        ctx["newly_vacated_minutes"]=round(departed,2)
    for c in contexts:
        if c["qb"]:
            if len(contexts)==1:
                ctx["pregame_quarterback"]=c["qb"]
            else:
                ctx.setdefault("pregame_quarterbacks",{})[c["team"]]=c["qb"]
        if c["proxy"]:
            if len(contexts)==1:
                ctx["rotation_absent_previous_game"]=c["proxy"]
            else:
                ctx.setdefault("rotation_absent_previous_game",{})
                if isinstance(ctx["rotation_absent_previous_game"],dict):
                    ctx["rotation_absent_previous_game"][c["team"]]=c["proxy"]

    # MLB contextual records may also be supplied by the generic pregame feed.
    if derived_p is not None:
        ctx["telemetry_model_p"]=derived_p
        ctx["telemetry_model_source"]=market_source

    mins=round((tip-snap).total_seconds()/60,2) if tip else None
    return line,mins,ctx

FullPregameCache.game_model=_game_model
FullPregameCache.enrich=enrich
