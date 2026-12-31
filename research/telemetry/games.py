"""Read-only game matching and box-score enrichment.

Primary source: data/master.db (events, forecasts), opened ?mode=ro.
Master has no player minutes/fouls table and no college schedule, so compact local
ESPN box-score files, college basketball parquet, and college football files fill
those fields. Every enriched record lists its sources. Post-game data only.
"""
from __future__ import annotations

import datetime as dt
import glob
import json
import os
import re
import sqlite3
import unicodedata
from collections import defaultdict
from pathlib import Path

from .schema import PT, slate_date_from_ticker, sport_from_ticker

BLOWOUT = {"NBA": 20, "NCAAB": 20, "NFL": 17, "NCAAF": 21, "NHL": 4, "MLB": 6}
ALIASES = [
    ("GSW", "GS"), ("SAS", "SA"), ("NYK", "NY"), ("NOP", "NO", "NOLA"), ("UTA", "UTAH"),
    ("WAS", "WSH"), ("PHX", "PHO"), ("BKN", "BRK", "BRO"), ("CHA", "CHO"), ("LA", "LAK"),
    ("JAC", "JAX"), ("SJ", "SJS"), ("NJ", "NJD"), ("TBL", "TB"), ("VEG", "VGK"),
    ("MON", "MTL"), ("CLB", "CBJ"), ("ANH", "ANA"), ("CAL", "CGY"),
]
GROUP = {}
for g in ALIASES:
    for a in g:
        GROUP.setdefault(a, set()).update(g)
GAME_RE = re.compile(r"-(2\d(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\d{2})(\d{4})?([A-Z0-9]+)")
PROP_STATS = [
    ("PASSTDS", "pass_tds"), ("PASSINT", "pass_int"), ("PASSCOMP", "pass_comp"), ("PASSYDS", "pass_yds"),
    ("RECYDS", "rec_yds"), ("RSHYDS", "rush_yds"), ("RUSHYDS", "rush_yds"), ("RRYDS", "rr_yds"),
    ("ANYTD", "touchdowns"), ("TD", "touchdowns"), ("REC", "receptions"),
    ("STOCK", "stocks"), ("PRA", "pra"), ("3PT", "threes"), ("3PM", "threes"),
    ("2D", "double_double"), ("3D", "triple_double"),
    ("PTS", "points"), ("REB", "rebounds"), ("AST", "assists"), ("STL", "steals"), ("BLK", "blocks"),
    ("GOAL", "goals"), ("SOG", "sog"),
]
FORECAST_MARKET = {
    "player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists",
    "player_threes": "threes", "player_pass_yds": "pass_yds", "player_reception_yds": "rec_yds",
    "player_receptions": "receptions", "player_rush_yds": "rush_yds", "player_shots_on_goal": "sog",
}


def parse_ts(v):
    if v is None or isinstance(v, (dict, list, bool)):
        return None
    if isinstance(v, dt.datetime):
        d = v
    elif isinstance(v, (int, float)):
        try:
            return dt.datetime.fromtimestamp(v, tz=dt.timezone.utc) if v > 1e9 else None
        except (ValueError, OverflowError, OSError):
            return None
    else:
        s = str(v).strip()
        if len(s) < 16:
            return None
        if s.endswith(" PT"):
            s = s[:-3]
        elif s.endswith(" PST") or s.endswith(" PDT"):
            s = s[:-4]
        try:
            d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=PT)
    return d.astimezone(dt.timezone.utc)


def iso(d):
    return d.astimezone(dt.timezone.utc).isoformat() if d else None


def num(v):
    if v is None or isinstance(v, bool) or v == "":
        return None
    if isinstance(v, str):
        v = v.strip()
        if ":" in v:
            try:
                a, b = v.split(":", 1)
                return round(float(a) + float(b) / 60.0, 2)
            except ValueError:
                return None
    try:
        f = float(v)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def load(p, default=None):
    try:
        with open(p, "r", errors="replace") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def ro(path):
    c = sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True, timeout=10)
    c.execute("PRAGMA query_only=ON")
    c.row_factory = sqlite3.Row
    return c


def game_key(tk):
    m = GAME_RE.search(str(tk or ""))
    return m.group(1) + m.group(3) if m else None


def sport(tk):
    s = sport_from_ticker(tk)
    if s != "other":
        return s
    return {"CFB": "NCAAF"}.get(s, "other")


def codes(abbr, sport_=None):
    a = str(abbr or "").upper()
    if not a:
        return set()
    out = {a} | GROUP.get(a, set())
    if sport_ == "NFL":
        out -= {"LAK"}
        if a in ("LA", "LAR"):
            out |= {"LA", "LAR"}
    return out


def market_info(tk):
    parts = str(tk or "").split("-")
    series = parts[0].upper()
    base = re.sub(r"^KX(NCAAMB|NCAAWB|NCAAB|NCAAF|NBA|NHL|NFL|MLB)", "", series)
    if base.endswith("PROT"):
        base = base[:-4]
    period = None
    m = re.match(r"^(1H|2H|[1-4]Q|[1-3]P(?!(?:T|M)$))(.*)$", base)
    if m:
        period, base = m.group(1), m.group(2)
    suffix = parts[2] if len(parts) > 2 else ""
    if base == "TEAMTOTAL":
        kind, stat = "team_total", None
    elif base == "TOTAL":
        kind, stat = "total", None
    elif base == "SPREAD":
        kind, stat = "spread", None
    elif base in ("GAME", "WINNER", "") or (period and base == ""):
        kind, stat = "moneyline", None
    elif len(parts) >= 3:
        kind, stat = "prop", None
        for suf, st in PROP_STATS:
            if base == suf:
                stat = st
                break
        if stat is None:
            kind = "other"
    else:
        kind, stat = "other", None
    threshold = None
    if kind == "prop":
        if len(parts) >= 4:
            threshold = num(parts[-1].lstrip("T"))
    elif kind in ("team_total", "total", "spread"):
        mm = re.search(r"(\d+(?:\.\d+)?)$", suffix)
        if mm:
            threshold = num(mm.group(1))
    team = re.sub(r"\d.*$", "", suffix) if kind in ("team_total", "spread") else (suffix if kind == "moneyline" else None)
    return {"kind": kind, "stat": stat, "period": period, "threshold": threshold, "team": team}


def source_time(d):
    for k in ("ts_pt", "placed_at", "placed_at_pt", "ts", "created_time", "fill_time_utc",
              "logged_at_pt", "written_at_pt", "generated_pt", "generated_ts"):
        t = parse_ts(d.get(k))
        if t:
            return t, k
    return None, None


def leg_tips(l):
    """Scheduled tips recorded with the leg. Explicit game tip wins over shifted feed times."""
    out = []
    for k in ("game_tip_utc", "tip", "tip_pt", "start_iso", "start_time", "game_time_pt", "start"):
        t = parse_ts(l.get(k))
        if t:
            out.append((t, k))
            return out
    t = parse_ts(l.get("start_utc"))
    return [(t, "start_utc")] if t else []


class GameIndex:
    def __init__(self, root):
        self.root = Path(root)
        self.games = {}
        self.by_day = defaultdict(list)
        self.explicit = {}
        self.box_paths = defaultdict(list)
        self.match_cache = {}
        self.box_cache = {}
        self.forecasts = None
        self.hints = defaultdict(dict)
        self.by_event = {}
        self._cbb_loaded = set()
        self._master_count = 0
        self._load()

    def add(self, sport_, gid, start, day=None, **kw):
        gid = str(gid)
        if sport_ in ("CBB",):
            sport_ = "NCAAB"
        st = parse_ts(start) if not isinstance(start, dt.datetime) else parse_ts(start)
        if not day and st:
            day = st.astimezone(dt.timezone.utc).date().isoformat()
        key = (sport_, gid)
        g = self.games.get(key)
        if g is None:
            g = {"sport": sport_, "game_id": gid, "start": None, "days": set(), "sources": [],
                 "home": {}, "away": {}, "home_score": None, "away_score": None,
                 "completed": False, "status": None, "ot": None, "lines": {}}
            self.games[key] = g
        if st and g["start"] is None:
            g["start"] = st
        if g["start"]:
            for z in (PT, dt.timezone.utc, dt.timezone(dt.timedelta(hours=-5))):
                g["days"].add(g["start"].astimezone(z).date().isoformat())
        if day:
            g["days"].add(str(day)[:10])
        src = kw.pop("source", None)
        if src and src not in g["sources"]:
            g["sources"].append(src)
        for side in ("home", "away"):
            if kw.get(side):
                for k, v in kw[side].items():
                    if k == "abbrs":
                        g[side].setdefault("abbrs", set()).update(str(x).upper() for x in v if x)
                    elif v not in (None, "") and not g[side].get(k):
                        g[side][k] = v
        completed = kw.get("completed")
        if completed and kw.get("home_score") is not None and kw.get("away_score") is not None:
            if not g["completed"]:
                g.update(completed=True, home_score=num(kw["home_score"]), away_score=num(kw["away_score"]),
                         score_source=src)
        if kw.get("status") and not g.get("status"):
            g["status"] = kw["status"]
        if kw.get("ot") is not None and g["ot"] is None:
            g["ot"] = bool(kw["ot"])
        if kw.get("lines") and not g["lines"]:
            g["lines"] = kw["lines"]
        return g

    def _load(self):
        r = self.root
        mp = r / "data/master.db"
        if mp.exists():
            c = ro(mp)
            try:
                for e in c.execute("SELECT event_id,league,start_utc,home,away,status,completed,home_score,away_score,home_abbr,away_abbr FROM events"):
                    status = str(e["status"] or "")
                    final = bool(e["completed"]) and (status.lower().startswith("final") or not status)
                    ot = None
                    if final:
                        ot = any(x in status.upper() for x in ("/OT", "2OT", "3OT", "/SO"))
                    sp = sport_from_ticker("", e["league"])
                    self.add(sp, e["event_id"], e["start_utc"],
                             home={"abbrs": [e["home_abbr"]], "name": e["home"]},
                             away={"abbrs": [e["away_abbr"]], "name": e["away"]},
                             completed=final, home_score=e["home_score"], away_score=e["away_score"],
                             status=status, ot=ot, source="data/master.db:events")
                    self._master_count += 1
            finally:
                c.close()

        # College basketball fallback: master.db currently stores only pro games.
        cp = r / "data/cbb/games.parquet"
        if cp.exists():
            try:
                import pyarrow.parquet as pq
                cols = ["game_id", "start_utc", "periods", "final", "regulation_periods", "home_abbr", "home_name",
                        "home_display", "home_score", "home_h1", "away_abbr", "away_name", "away_display",
                        "away_score", "away_h1", "game_day"]
                t = pq.read_table(cp, columns=cols, filters=[("game_day", ">=", "2026-10-01")])
                for x in t.to_pylist():
                    lines = {}
                    if x.get("home_h1") is not None and x.get("away_h1") is not None:
                        lines["1H"] = (num(x["home_h1"]), num(x["away_h1"]))
                        if x.get("final") and x.get("periods") and x["periods"] == x.get("regulation_periods"):
                            hs, aw = num(x["home_score"]), num(x["away_score"])
                            if hs is not None and aw is not None:
                                lines["2H"] = (hs - lines["1H"][0], aw - lines["1H"][1])
                    ot = None
                    if x.get("final") and x.get("periods"):
                        ot = x["periods"] > (x.get("regulation_periods") or 2)
                    self.add("NCAAB", x["game_id"], x["start_utc"], x["game_day"],
                             home={"abbrs": [x["home_abbr"]], "name": x["home_display"], "short": x["home_name"]},
                             away={"abbrs": [x["away_abbr"]], "name": x["away_display"], "short": x["away_name"]},
                             completed=bool(x.get("final")), home_score=x["home_score"], away_score=x["away_score"],
                             status="Final" if x.get("final") else None, ot=ot, lines=lines,
                             source="data/cbb/games.parquet")
                del t
            except Exception:
                pass
        fp = r / "data/raw/cfb/games.jsonl"
        if fp.exists():
            with open(fp, errors="replace") as f:
                for line in f:
                    try:
                        x = json.loads(line)
                    except ValueError:
                        continue
                    teams = {("home" if t.get("home") else "away"): t for t in x.get("teams") or []}
                    if "home" not in teams or "away" not in teams:
                        continue
                    self.add("NCAAF", x.get("event"), x.get("kickoff"), x.get("date"),
                             home={"abbrs": [teams["home"].get("abbr")]},
                             away={"abbrs": [teams["away"].get("abbr")]},
                             completed=bool(x.get("completed")), home_score=teams["home"].get("score"),
                             away_score=teams["away"].get("score"),
                             status="Final" if x.get("completed") else None,
                             source="data/raw/cfb/games.jsonl")

        for p in (r / "data/cbb/kalshi_event_map.json",):
            d = load(p, {}) or {}
            for k, v in d.items():
                gk = game_key(k)
                if gk and isinstance(v, (str, int)):
                    self.explicit[("NCAAB", gk)] = ("NCAAB", str(v))
        d = load(r / "research/ncaab/capture/event_game_map.json", {}) or {}
        for k, v in d.items():
            if isinstance(v, dict) and v.get("game_id"):
                self.explicit.setdefault(("NCAAB", k), ("NCAAB", str(v["game_id"])))
                self.add("NCAAB", v["game_id"], v.get("start_utc"), v.get("game_day"),
                         home={"short": v.get("home")}, away={"short": v.get("away")},
                         source="research/ncaab/capture/event_game_map.json")

        # Persistent local summaries first; /tmp cache is only a last fallback.
        patterns = [
            ("data/raw/grading/espn_*.json", r"espn_(nba|nhl|nfl|mlb)_(\d+)\.json$"),
            ("research/cashout_thesis/cache/*.json", r"(nba|nhl|nfl|mlb|ncaab|ncaaf)_(\d+)\.json$"),
            ("data/raw/cfb/summary/*.json", r"()(\d+)\.json$"),
            ("data/raw/nba_box/*.json", r"()(\d+)\.json$"),
        ]
        for pat, rx in patterns:
            for p in sorted(glob.glob(str(r / pat))):
                m = re.search(rx, os.path.basename(p))
                if not m:
                    continue
                sp = m.group(1).upper() if m.group(1) else ("NCAAF" if "/cfb/" in p else "NBA")
                self.box_paths[(sp, m.group(2))].append(p)
        if str(r) == "/workspace/master-betting":
            for p in sorted(glob.glob("/tmp/causal_cache/espn_sum/*.json")):
                m = re.search(r"(NBA|NHL|NFL|MLB|NCAAB|NCAAF)_(\d+)\.json$", p)
                if m:
                    self.box_paths[(m.group(1), m.group(2))].append(p)

        # Summaries can add games absent from master (e.g. older football). Index only missing ones
        # would require parsing all files; instead rely on schedule files below.
        self._load_missing_summaries()
        self._load_scoreboards()
        for key, g in self.games.items():
            for day in g["days"]:
                self.by_day[(key[0], day)].append(g)

    def _load_missing_summaries(self):
        """Recover games absent from master.db from saved final box scores."""
        for (sp, gid), paths in list(self.box_paths.items()):
            if (sp, gid) in self.games:
                continue
            for p in paths:
                d = load(p, {}) or {}
                if not isinstance(d, dict):
                    continue
                comp = ((d.get("header") or {}).get("competitions") or [{}])[0]
                cs = {c.get("homeAway"): c for c in comp.get("competitors") or []}
                if "home" not in cs or "away" not in cs:
                    continue
                status = (comp.get("status") or {}).get("type") or {}
                final = bool(status.get("completed"))
                detail = str(status.get("shortDetail") or status.get("description") or "").upper()
                def team(c):
                    t = c.get("team") or {}
                    return {"abbrs": [t.get("abbreviation")], "name": t.get("displayName"), "short": t.get("location")}
                self.add(sp, gid, comp.get("date"), home=team(cs["home"]), away=team(cs["away"]),
                         completed=final, home_score=cs["home"].get("score"), away_score=cs["away"].get("score"),
                         status=detail if final else None,
                         ot=("OT" in detail or detail.endswith("SO")) if final else None,
                         lines=period_scores(sp, cs["home"], cs["away"]), source=self._rel(p))
                break
        self.nhl_extra = {}
        for p in sorted(glob.glob(str(self.root / "data/raw/nhl_box/*.json"))):
            d = load(p, {}) or {}
            if not isinstance(d, dict) or d.get("gameState") not in ("OFF", "FINAL"):
                continue
            h, a = d.get("homeTeam") or {}, d.get("awayTeam") or {}
            if not h or not a:
                continue
            # Prefer an existing ESPN/master game; otherwise create an NHL-API game record.
            def teamn(t):
                return {"abbrs": [t.get("abbrev")], "name": (t.get("commonName") or {}).get("default"),
                        "short": (t.get("placeName") or {}).get("default")}
            start = parse_ts(d.get("startTimeUTC"))
            day = str(d.get("gameDate") or "")
            match = None
            if not hasattr(self, "_nhl_days"):
                self._nhl_days = defaultdict(list)
                for (sp, _), g in self.games.items():
                    if sp == "NHL":
                        for dd in g["days"]:
                            self._nhl_days[dd].append(g)
            for g in self._nhl_days.get(day, []):
                gh = self._team_variants(g, "home", None)
                ga = self._team_variants(g, "away", None)
                if codes(h.get("abbrev"), "NHL") & gh and codes(a.get("abbrev"), "NHL") & ga:
                    match = g
                    break
            period = ((d.get("gameOutcome") or {}).get("lastPeriodType") or "")
            ot = period in ("OT", "SO") if period else None
            match = self.add("NHL", match["game_id"] if match else "nhl_" + str(d.get("id")), start, day,
                             home=teamn(h), away=teamn(a), completed=True,
                             home_score=h.get("score"), away_score=a.get("score"), status="Final", ot=ot,
                             source=self._rel(p))
            self.nhl_extra[("NHL", match["game_id"])] = p
        if hasattr(self, "_nhl_days"):
            del self._nhl_days

    def _load_scoreboards(self):
        r = self.root
        files = []
        files += [(None, p) for p in glob.glob(str(r / "data/raw/games_v2/espn_*.json"))]
        # Only latest CFB scoreboard snapshot per date.
        latest = {}
        for p in glob.glob(str(r / "data/raw/cfb/scoreboard/*.json")):
            b = os.path.basename(p)
            if b.endswith(".receipt.json"):
                continue
            day = b[:8]
            if day >= "20261001" and (day not in latest or p > latest[day]):
                latest[day] = p
        files += [("NCAAF", p) for p in latest.values()]
        if str(r) == "/workspace/master-betting":
            files += [(None, p) for p in glob.glob("/tmp/causal_cache/espn_sb/*.json")]
        self.scoreboard_files = files
        # Defer parsing until an unmatched lookup needs it.
        self._scoreboards_loaded = False

    def ensure_scoreboards(self):
        if self._scoreboards_loaded:
            return
        self._scoreboards_loaded = True
        before = {k: set(g["days"]) for k, g in self.games.items()}
        for sp0, p in self.scoreboard_files:
            b = os.path.basename(p)
            m = re.match(r"(?:espn_)?(NBA|NFL|NHL|NCAAB|NCAAF|MLB)_", b, re.I)
            sp = sp0 or (m.group(1).upper() if m else None)
            if not sp:
                continue
            d = load(p, {}) or {}
            for e in d.get("events") or []:
                try:
                    comp = (e.get("competitions") or [{}])[0]
                    cs = {c.get("homeAway"): c for c in comp.get("competitors") or []}
                    if "home" not in cs or "away" not in cs:
                        continue
                    status = ((comp.get("status") or e.get("status") or {}).get("type") or {})
                    final = bool(status.get("completed"))
                    detail = str(status.get("shortDetail") or status.get("description") or "")
                    def team(c):
                        t = c.get("team") or {}
                        return {"abbrs": [t.get("abbreviation")], "name": t.get("displayName"), "short": t.get("location")}
                    src = str(Path(p).relative_to(self.root)) if str(p).startswith(str(self.root) + "/") else p
                    self.add(sp, e["id"], e.get("date"), home=team(cs["home"]), away=team(cs["away"]),
                             completed=final, home_score=cs["home"].get("score"), away_score=cs["away"].get("score"),
                             status=detail if final else None,
                             ot=("OT" in detail.upper() or "SO" in detail.upper()) if final else None,
                             lines=period_scores(sp, cs["home"], cs["away"]), source=src)
                except Exception:
                    continue
        for k, g in self.games.items():
            for day in g["days"] - before.get(k, set()):
                self.by_day[(k[0], day)].append(g)

    def add_hint(self, tk, l):
        """Remember non-outcome metadata from a candidate's source record."""
        sp = sport(tk)
        gk = game_key(tk)
        if not gk:
            return
        h = self.hints[tk]
        if l.get("player") and not h.get("player"):
            h["player"] = str(l["player"])
        g = l.get("game") or l.get("espn_event_id") or l.get("event_id")
        if g is not None and re.fullmatch(r"\d{8,10}", str(g)):
            h.setdefault("game_id", str(g))
            self.explicit.setdefault((sp, gk), (sp, str(g)))
        tips = leg_tips(l)
        if tips:
            t, k = tips[0]
            # Keep the earliest explicit scheduled tip across all observations.
            prev = self.hints[("__game__", sp, gk)]
            priority = 0 if k in ("game_tip_utc", "tip", "tip_pt") else 1
            if "tip" not in prev or (priority, t) < (prev["priority"], prev["tip"]):
                prev.update(tip=t, priority=priority, source=k)
        # College titles name the team selected by the market.
        info = market_info(tk)
        title = str(l.get("title") or "")
        team = info.get("team")
        if team and title and sp in ("NCAAB", "NCAAF"):
            name = None
            if info["kind"] == "spread":
                m = re.match(r"(.+?) wins by ", title)
                name = m.group(1) if m else None
            elif info["kind"] == "team_total":
                m = re.match(r"(.+?) (?:over|under) ", title, re.I)
                name = m.group(1) if m else None
            elif info["kind"] == "moneyline" and info["period"] is None:
                name = re.sub(r"\s+wins?.*$", "", title, flags=re.I)
            if name:
                self.hints[("__team__", sp, gk, team)]["name"] = name

    def _team_variants(self, g, side, gk):
        t = g[side]
        out = set()
        for a in t.get("abbrs") or []:
            out |= codes(a, g["sport"])
        return out

    def _name_matches(self, name, t):
        n = norm(name)
        if not n:
            return False
        for k in ("short", "name"):
            v = norm(t.get(k))
            if v and (v == n):
                return True
        # "Louisville" vs "Louisville Cardinals"; require a word boundary.
        full = str(t.get("name") or "").lower()
        return bool(full and full.startswith(str(name).lower() + " "))

    def _title_side(self, g, gk, team):
        h = self.hints.get(("__team__", g["sport"], gk, team)) or {}
        name = h.get("name")
        if name:
            hits = [s for s in ("home", "away") if self._name_matches(name, g[s])]
            if len(hits) == 1:
                return hits[0]
        return None

    def match(self, tk):
        sp = sport(tk)
        gk = game_key(tk)
        if not gk:
            return None
        ck = (sp, gk)
        if ck in self.match_cache:
            return self.match_cache[ck]
        day = slate_date_from_ticker(tk)
        m = GAME_RE.search(tk)
        gc = m.group(3) if m else ""
        result = None
        ex = self.explicit.get(ck)
        if ex and ex in self.games:
            result = self.games[ex]
        if result is None:
            candidates = list(self.by_day.get((sp, day), []))
            found = self._find(sp, gk, gc, candidates)
            if found is None and day:
                self.ensure_scoreboards()
                candidates = list(self.by_day.get((sp, day), []))
                found = self._find(sp, gk, gc, candidates)
            if found is None and day:
                # Late games can be dated a day apart; only accept exact abbreviation pairs.
                near = []
                base = dt.date.fromisoformat(day)
                for off in (-1, 1):
                    near += self.by_day.get((sp, (base + dt.timedelta(days=off)).isoformat()), [])
                exact = {g["game_id"]: g for g in near if self._exact(sp, gc, g)}
                if len(exact) == 1:
                    found = next(iter(exact.values()))
            result = found
        if result is not None:
            hinted = result.setdefault("splits", {})
            hinted.setdefault(gk, self._split(sp, gk, gc, result))
        self.match_cache[ck] = result
        return result

    def _exact(self, sp, gc, g):
        h = self._team_variants(g, "home", None)
        a = self._team_variants(g, "away", None)
        for x in a:
            for y in h:
                if gc == x + y or gc == y + x:
                    return x, y
        return None

    def _split(self, sp, gk, gc, g):
        ex = self._exact(sp, gc, g)
        if ex:
            return {"away": {ex[0]}, "home": {ex[1]}}
        out = {"away": set(), "home": set()}
        # Use team codes named in market titles.
        named = []
        for k, v in self.hints.items():
            if isinstance(k, tuple) and len(k) == 4 and k[0] == "__team__" and k[1] == sp and k[2] == gk:
                side = self._title_side(g, gk, k[3])
                if side:
                    named.append((k[3], side))
        for code, side in named:
            out[side].add(code)
            if side == "away" and gc.startswith(code):
                out["home"].add(gc[len(code):])
            if side == "home" and gc.endswith(code):
                out["away"].add(gc[:-len(code)])
        if out["away"] and out["home"]:
            return out
        for side in ("away", "home"):
            for a in self._team_variants(g, side, gk):
                if side == "away" and gc.startswith(a) and len(gc) > len(a):
                    out["away"].add(a)
                    out["home"].add(gc[len(a):])
                elif side == "home" and gc.endswith(a) and len(gc) > len(a):
                    out["home"].add(a)
                    out["away"].add(gc[:-len(a)])
        return out

    def _find(self, sp, gk, gc, candidates):
        exact = {g["game_id"]: g for g in candidates if self._exact(sp, gc, g)}
        if len(exact) == 1:
            return next(iter(exact.values()))
        if sp not in ("NCAAB", "NCAAF"):
            return None
        scored = []
        title_teams = [(k[3], v.get("name")) for k, v in self.hints.items()
                       if isinstance(k, tuple) and len(k) == 4 and k[0] == "__team__" and k[1] == sp and k[2] == gk]
        seen = set()
        for g in candidates:
            if g["game_id"] in seen:
                continue
            seen.add(g["game_id"])
            score = 0
            # College codes often differ by a suffix or use school initials.
            for i in range(2, len(gc) - 1):
                a, h = gc[:i], gc[i:]
                sa = self._college_score(a, g["away"])
                sh = self._college_score(h, g["home"])
                if sa and sh:
                    score = max(score, sa + sh)
            title_score = 0
            for code, name in title_teams:
                side = self._title_side(g, gk, code)
                if side == "away" and gc.startswith(code):
                    rest = gc[len(code):]
                    title_score = max(title_score, 4 + self._college_score(rest, g["home"]))
                elif side == "home" and gc.endswith(code):
                    rest = gc[:-len(code)]
                    title_score = max(title_score, 4 + self._college_score(rest, g["away"]))
            score = max(score, title_score)
            if score >= 4:
                scored.append((score, g))
        if not scored:
            return None
        scored.sort(key=lambda x: -x[0])
        if len(scored) > 1 and scored[0][0] == scored[1][0]:
            return None
        return scored[0][1]

    def _college_score(self, code, t):
        if not code or len(code) > 6:
            return 0
        abbrs = codes_union(t.get("abbrs") or [])
        if code in abbrs:
            return 3
        name = str(t.get("short") or t.get("name") or "")
        words = re.findall(r"[A-Za-z]+", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode())
        initials = "".join(w[0] for w in words).upper()
        n = "".join(words).upper()
        if len(code) >= 3 and n.startswith(code):
            return 2
        if len(code) >= 2 and initials == code:
            return 2
        for a in abbrs:
            if len(code) >= 3 and len(a) >= 3 and (a.startswith(code) or code.startswith(a)):
                return 1
        return 0

    def tip(self, tk, g=None):
        """Return scheduled tip, preferring master.db and other game schedules."""
        g = g if g is not None else self.match(tk)
        if g and g.get("start"):
            return g["start"], "master.db" if "data/master.db:events" in g["sources"] else "game_schedule"
        h = self.hints.get(("__game__", sport(tk), game_key(tk))) or {}
        if h.get("tip"):
            return h["tip"], h["source"]
        return None, None

    def _forecasts(self):
        if self.forecasts is not None:
            return self.forecasts
        self.forecasts = defaultdict(lambda: defaultdict(dict))
        mp = self.root / "data/master.db"
        if mp.exists():
            c = ro(mp)
            try:
                for e, p, mkt, actual in c.execute(
                    "SELECT event_id,player,market,actual FROM forecasts WHERE actual IS NOT NULL AND player IS NOT NULL"
                ):
                    st = FORECAST_MARKET.get(mkt)
                    if st:
                        self.forecasts[str(e)][str(p)].setdefault(st, set()).add(num(actual))
            finally:
                c.close()
        return self.forecasts

    def box(self, g):
        key = (g["sport"], g["game_id"])
        if key in self.box_cache:
            return self.box_cache[key]
        players = {}
        sources = []
        for p in self.box_paths.get(key, []):
            d = load(p, {}) or {}
            try:
                parsed = parse_espn(d, g)
            except Exception:
                parsed = {}
            if parsed:
                for n, v in parsed.items():
                    if n not in players:
                        players[n] = v
                    else:
                        for kk, vv in v["stats"].items():
                            if players[n]["stats"].get(kk) is None and vv is not None:
                                players[n]["stats"][kk] = vv
                sources.append(self._rel(p))
                if players and all(
                    (v.get("stats") or {}).get("minutes") is not None or v.get("dnp")
                    for v in players.values()
                ):
                    break
                if players and g["sport"] in ("NFL", "NCAAF"):
                    break
        if g["sport"] == "NCAAB":
            # Team parquet may supply player minutes and fouls when no summary exists.
            if not players:
                players = self._cbb_players(g["game_id"])
                if players:
                    sources.append("data/cbb/player_box_2027.parquet")
        nhl = getattr(self, "nhl_extra", {}).get(key)
        if nhl:
            if not players or any(v["stats"].get("minutes") is None and not v.get("dnp") for v in players.values()):
                d = load(nhl, {}) or {}
                added = False
                for side, tk_ in (("homeTeam", "home"), ("awayTeam", "away")):
                    abbr = (d.get(side) or {}).get("abbrev")
                    for cat in ((d.get("playerByGameStats") or {}).get(side) or {}).values():
                        if not isinstance(cat, list):
                            continue
                        for x in cat:
                            short = str((x.get("name") or {}).get("default") or "")
                            if not short:
                                continue
                            stats = {"minutes": num(x.get("toi")), "goals": num(x.get("goals")),
                                     "assists": num(x.get("assists")), "points": num(x.get("points")),
                                     "sog": num(x.get("sog")), "penalties": num(x.get("pim"))}
                            target = None
                            for n, v in players.items():
                                if v.get("team") and not (codes(v["team"], "NHL") & codes(abbr, "NHL")):
                                    continue
                                if norm(n) == norm(short):
                                    target = v
                                    break
                                if ". " in short:
                                    ini, last = short.split(". ", 1)
                                    parts = n.split()
                                    if len(parts) > 1 and norm(n)[:1] == norm(ini) and norm(" ".join(parts[1:])) == norm(last):
                                        if target is not None:
                                            target = False
                                            break
                                        target = v
                            if target is False:
                                continue
                            if target is None:
                                target = players.setdefault(short, {"name": short, "team": abbr, "stats": {}, "dnp": None,
                                                                    "jersey": str(x.get("sweaterNumber") or "")})
                            for kk, vv in stats.items():
                                if target["stats"].get(kk) is None and vv is not None:
                                    target["stats"][kk] = vv
                                    added = True
                if added:
                    sources.append(self._rel(nhl))
        fc = self._forecasts().get(g["game_id"], {}) if g["sport"] in ("NBA", "NHL", "NFL", "MLB") else {}
        used_fc = False
        for name, stats in fc.items():
            target = None
            for n, v in players.items():
                if norm(n) == norm(name):
                    target = v
                    break
            if target is None:
                target = players.setdefault(name, {"name": name, "team": None, "stats": {}, "dnp": None})
            for st, vals in stats.items():
                if len(vals) == 1 and target["stats"].get(st) is None:
                    target["stats"][st] = next(iter(vals))
                    used_fc = True
        if used_fc:
            sources.append("data/master.db:forecasts")
        out = {"players": players, "sources": sources}
        # Bound memory: cache only compact player dictionaries.
        if len(self.box_cache) > 1200:
            self.box_cache.clear()
        self.box_cache[key] = out
        return out

    def _rel(self, p):
        try:
            return str(Path(p).relative_to(self.root))
        except ValueError:
            return str(p)

    def preload_cbb(self, game_ids):
        wanted = sorted({int(x) for x in game_ids if str(x).isdigit()} - self._cbb_loaded)
        if not wanted:
            return
        self._cbb_data = getattr(self, "_cbb_data", {})
        for p in sorted((self.root / "data/cbb").glob("player_box_202*.parquet")):
            if p.name < "player_box_2027.parquet":
                continue
            try:
                import pyarrow.parquet as pq
                cols = ["game_id", "athlete_display_name", "team_abbreviation", "minutes", "points", "rebounds",
                        "assists", "three_point_field_goals_made", "steals", "blocks", "fouls", "did_not_play",
                        "athlete_jersey"]
                t = pq.read_table(p, columns=cols, filters=[("game_id", "in", wanted)])
                for x in t.to_pylist():
                    gid = str(x["game_id"])
                    stats = {
                        "minutes": num(x["minutes"]), "points": num(x["points"]), "rebounds": num(x["rebounds"]),
                        "assists": num(x["assists"]), "threes": num(x["three_point_field_goals_made"]),
                        "steals": num(x["steals"]), "blocks": num(x["blocks"]), "fouls": num(x["fouls"]),
                    }
                    self._cbb_data.setdefault(gid, {})[str(x["athlete_display_name"])] = {
                        "name": str(x["athlete_display_name"]), "team": x["team_abbreviation"],
                        "stats": stats, "dnp": bool(x["did_not_play"]), "jersey": str(x.get("athlete_jersey") or ""),
                    }
            except Exception:
                continue
        self._cbb_loaded.update(wanted)

    def _cbb_players(self, gid):
        if str(gid).isdigit() and int(gid) not in self._cbb_loaded:
            self.preload_cbb([gid])
        return {k: {**v, "stats": dict(v["stats"])} for k, v in getattr(self, "_cbb_data", {}).get(str(gid), {}).items()}

    def which_side(self, g, tk, team):
        if not team:
            return None
        gk = game_key(tk)
        split = (g.get("splits") or {}).get(gk) or self._split(g["sport"], gk, "", g)
        direct = [s for s in ("home", "away") if team.upper() in split.get(s, set())]
        if len(direct) == 1:
            return direct[0]
        direct = [s for s in ("home", "away") if codes(team, g["sport"]) & self._team_variants(g, s, gk)]
        if len(direct) == 1:
            return direct[0]
        return self._title_side(g, gk, team)

    def enrich(self, tk, side):
        g = self.match(tk)
        if not g or not g.get("completed"):
            return None
        info = market_info(tk)
        sp = g["sport"]
        hs, aw = g["home_score"], g["away_score"]
        box = self.box(g)
        margin = abs(hs - aw)
        threshold = BLOWOUT.get(sp)
        out = {
            "game_id": g["game_id"], "sport": sp, "start_utc": iso(g.get("start")),
            "home": sorted(g["home"].get("abbrs") or [])[0] if g["home"].get("abbrs") else g["home"].get("name"),
            "away": sorted(g["away"].get("abbrs") or [])[0] if g["away"].get("abbrs") else g["away"].get("name"),
            "home_score": hs, "away_score": aw, "final_margin": margin,
            "blowout": (margin >= threshold) if threshold is not None else None,
            "blowout_threshold": threshold, "ot": g.get("ot"),
            "market_kind": info["kind"], "period": info["period"] or "FG",
            "minutes": None, "fouls": None, "stat": None, "stat_value": None,
            "line": info["threshold"], "comparison": None, "postgame_only": True,
        }
        ps = (hs, aw)
        if info["period"]:
            ps = (g.get("lines") or {}).get(info["period"])
        kind = info["kind"]
        value = None
        label = None
        if kind in ("total", "team_total", "spread", "moneyline"):
            team_side = self.which_side(g, tk, info["team"]) if kind != "total" else None
            if team_side:
                other = "away" if team_side == "home" else "home"
                out["team"] = info["team"]
            if ps:
                if kind == "total":
                    value, label = ps[0] + ps[1], "combined_points" if sp != "NHL" else "combined_goals"
                elif team_side:
                    tv, ov = (ps[0], ps[1]) if team_side == "home" else (ps[1], ps[0])
                    if kind == "team_total":
                        value, label = tv, "team_goals" if sp == "NHL" else "team_points"
                    else:
                        value, label = tv - ov, "team_margin"
        elif kind == "prop":
            p = find_player(tk, g, box["players"], self.hints.get(tk, {}).get("player"))
            label = info["stat"]
            if p:
                st = derived(p["stats"])
                out.update(player=p["name"], team=p.get("team"), dnp=p.get("dnp"),
                           minutes=st.get("minutes"), fouls=st.get("fouls"))
                if sp == "NHL":
                    out["penalties"] = st.get("penalties")
                value = st.get(label) if label else None
                if out["dnp"]:
                    value = None
        out["stat"] = label
        out["stat_value"] = value
        line = info["threshold"]
        if value is not None:
            if kind == "moneyline":
                yes = value > 0
                out["comparison"] = "win" if yes else ("tie" if value == 0 else "loss")
            elif line is not None:
                if float(line).is_integer():
                    # Kalshi integer tickers denote "N+" / "over N-0.5".
                    yes = value >= line
                    out["comparison"] = f"{value:g} vs >= {line:g}"
                else:
                    yes = value > line
                    out["comparison"] = f"{value:g} vs > {line:g}"
                out["margin_vs_line"] = round(value - line, 3)
                out["exact_line"] = value == line
            else:
                yes = None
            if yes is not None and not (kind == "moneyline" and value == 0):
                out["box_result"] = "hit" if ((side == "yes") == yes) else "miss"
        out["sources"] = list(dict.fromkeys(
            [s for s in [g.get("score_source")] if s] + (box["sources"] if kind == "prop" else [])
        ))
        return out


def codes_union(xs):
    return {str(x).upper() for x in xs if x}


def period_scores(sp, home, away):
    h = [num(x.get("displayValue", x.get("value"))) for x in home.get("linescores") or []]
    a = [num(x.get("displayValue", x.get("value"))) for x in away.get("linescores") or []]
    n = min(len(h), len(a))
    if not n or any(v is None for v in h[:n] + a[:n]):
        return {}
    out = {}
    def put(k, idx):
        if max(idx) < n:
            out[k] = (sum(h[i] for i in idx), sum(a[i] for i in idx))
    if sp == "NCAAB":
        put("1H", [0]); put("2H", [1])
    elif sp == "NHL":
        for i in range(3):
            put(f"{i+1}P", [i])
    elif sp in ("NBA", "NFL", "NCAAF"):
        for i in range(4):
            put(f"{i+1}Q", [i])
        put("1H", [0, 1]); put("2H", [2, 3])
    return out


def parse_espn(d, g):
    header = d.get("header") or {}
    comp = (header.get("competitions") or [{}])[0]
    cs = {c.get("homeAway"): c for c in comp.get("competitors") or []}
    status = (comp.get("status") or {}).get("type") or {}
    if status and not status.get("completed"):
        return {}
    if "home" in cs and "away" in cs:
        lines = period_scores(g["sport"], cs["home"], cs["away"])
        if lines and not g.get("lines"):
            g["lines"] = lines
        if g.get("ot") is None and status.get("completed"):
            detail = str(status.get("shortDetail") or status.get("description") or "").upper()
            nh = len(cs["home"].get("linescores") or [])
            reg = {"NCAAB": 2, "NHL": 3, "MLB": 9}.get(g["sport"], 4)
            g["ot"] = ("OT" in detail or "SO" in detail or nh > reg)

    players = {}
    groups = (d.get("boxscore") or {}).get("players") or d.get("players") or []
    sp = g["sport"]
    for team in groups:
        abbr = (team.get("team") or {}).get("abbreviation")
        for cat in team.get("statistics") or []:
            labels = cat.get("labels") or cat.get("names") or []
            category = cat.get("name") or ""
            for a in cat.get("athletes") or []:
                ath = a.get("athlete") or {}
                name = ath.get("displayName")
                if not name:
                    continue
                p = players.setdefault(name, {"name": name, "team": abbr, "stats": {}, "dnp": a.get("didNotPlay"),
                                              "jersey": str(a.get("jersey") or ath.get("jersey") or "")})
                vals = a.get("stats") or []
                v = dict(zip(labels, vals))
                st = p["stats"]
                if not vals:
                    continue
                if sp in ("NBA", "NCAAB", "NCAAW"):
                    for lab, k in (("MIN", "minutes"), ("PTS", "points"), ("REB", "rebounds"), ("AST", "assists"),
                                   ("STL", "steals"), ("BLK", "blocks"), ("PF", "fouls")):
                        st[k] = num(v.get(lab))
                    if v.get("3PT") is not None:
                        st["threes"] = num(str(v["3PT"]).split("-")[0])
                elif sp == "NHL":
                    st.update(minutes=num(v.get("TOI")), goals=num(v.get("G")), assists=num(v.get("A")),
                              penalties=num(v.get("PN")))
                    st["sog"] = num(v.get("SOG", v.get("S")))
                    if st["goals"] is not None and st["assists"] is not None:
                        st["points"] = st["goals"] + st["assists"]
                elif sp in ("NFL", "NCAAF"):
                    if category == "passing":
                        st.update(pass_yds=num(v.get("YDS")), pass_tds=num(v.get("TD")), pass_int=num(v.get("INT")))
                        if v.get("C/ATT"):
                            st["pass_comp"] = num(str(v["C/ATT"]).split("/")[0])
                    elif category == "rushing":
                        st.update(rush_yds=num(v.get("YDS")), rush_tds=num(v.get("TD")))
                    elif category == "receiving":
                        st.update(receptions=num(v.get("REC")), rec_yds=num(v.get("YDS")), rec_tds=num(v.get("TD")))
    return players


def derived(st):
    d = dict(st)
    def add(k, parts):
        if d.get(k) is None and all(d.get(p) is not None for p in parts):
            d[k] = sum(d[p] for p in parts)
    add("pra", ("points", "rebounds", "assists"))
    add("stocks", ("steals", "blocks"))
    add("rr_yds", ("rush_yds", "rec_yds"))
    if d.get("touchdowns") is None and any(k in d for k in ("rush_tds", "rec_tds")):
        d["touchdowns"] = (d.get("rush_tds") or 0) + (d.get("rec_tds") or 0)
    cats = ["points", "rebounds", "assists", "steals", "blocks"]
    if d.get("minutes") is not None and all(d.get(k) is not None for k in cats):
        n = sum(1 for k in cats if d[k] >= 10)
        d["double_double"] = int(n >= 2)
        d["triple_double"] = int(n >= 3)
    return d


def find_player(tk, g, players, hinted=None):
    if hinted:
        hits = [p for n, p in players.items() if norm(n) == norm(hinted)]
        if len(hits) == 1:
            return hits[0]
    parts = str(tk).split("-")
    if len(parts) < 3:
        return None
    code = parts[2].upper()
    gk = game_key(tk)
    split = (g.get("splits") or {}).get(gk) or {}
    prefixes = set(split.get("home", set())) | set(split.get("away", set()))
    for s in ("home", "away"):
        prefixes |= {c for a in (g[s].get("abbrs") or []) for c in codes(a, g["sport"])}
    rests = [code[len(t):] for t in prefixes if t and code.startswith(t) and len(code) > len(t)]
    if not rests:
        rests = [code]
    matches = {}
    for name, p in players.items():
        clean = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
        words = [w for w in re.sub(r"[^A-Za-z' .-]", " ", clean).split() if w.lower().strip(".") not in ("jr", "sr", "ii", "iii", "iv")]
        if not words:
            continue
        first = norm(words[0]).upper()
        last = "".join(norm(w).upper() for w in words[1:])
        variants = {
            first[:1] + last,
            first[:1] + (norm(words[-1]).upper() if len(words) > 1 else ""),
            "".join(norm(w).upper() for w in words),
            last,
        }
        for rest in rests:
            for v in variants:
                if v and rest.startswith(v) and re.fullmatch(r"\d*", rest[len(v):]):
                    # Full-name match only or first-initial + surname; jersey digits may follow.
                    score = len(v) + (2 if v != last else 0)
                    prev = matches.get(name)
                    if prev is None or score > prev[0]:
                        matches[name] = (score, p)
    if not matches and g.get("sport") in ("NBA", "NCAAB", "NFL", "NCAAF", "NHL"):
        m = re.fullmatch(r"(.+?)(PG|SG|SF|PF|G|F|C|QB|RB|WR|TE|D|LW|RW)", code)
        if m:
            bits = list(parts)
            bits[2] = m.group(1)
            return find_player("-".join(bits), g, players, None)
    if not matches:
        return None
    best = max(v[0] for v in matches.values())
    top = [v[1] for v in matches.values() if v[0] == best]
    if len(top) == 1:
        return top[0]
    # Prefer players on the team encoded at the start of the ticker, then jersey number.
    teams = set()
    for side in ("home", "away"):
        team_codes = set(split.get(side, set()))
        for ac in g[side].get("abbrs") or []:
            team_codes |= codes(ac, g["sport"])
        if any(code.startswith(t) and len(code) > len(t) for t in team_codes):
            teams |= team_codes
    # Use the longest matching team prefix only.
    best_prefix = max((len(t) for t in prefixes if t and code.startswith(t) and len(code) > len(t)), default=0)
    if best_prefix:
        pre = next(t for t in sorted(prefixes) if len(t) == best_prefix and code.startswith(t) and len(code) > len(t))
        same = []
        for side in ("home", "away"):
            team_codes = set(split.get(side, set()))
            for ac in g[side].get("abbrs") or []:
                team_codes |= codes(ac, g["sport"])
            if pre in team_codes:
                same = [p for p in top if p.get("team") and codes(p["team"], g["sport"]) & team_codes]
        if len(same) == 1:
            return same[0]
        if same:
            top = same
    m = re.search(r"(\d+)$", code)
    if m:
        jerseys = [p for p in top if str(p.get("jersey") or "") == m.group(1)]
        if len(jerseys) == 1:
            return jerseys[0]
    return None
