#!/usr/bin/env python3
"""GB-218 live leg-risk engine: OUR live probability for each unsettled parlay leg, from in-game state.

Thesis inputs (never Kalshi prices):
  game lines : score, margin, time left, period, pace -> remaining scoring distribution
               (NBA: research/live_game/results/clock_emp_v1_train.json empirical remaining-margin/points SDs;
                NCAAB/NHL/NFL: scaled parametric), pregame model expectation (side_first projection / model_p).
  player props: player's current stat vs line (rebuilt from ESPN play-by-play), minutes played, on-court now,
               projected remaining minutes (starter/bench role, foul trouble, close-game rotation tightening,
               blowout rest, in-game injury/ejection), pace and usage (shot attempts so far).
Every leg gets a one-line plain-words thesis.
"""
from __future__ import annotations

import json
import math
import os
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/workspace/master-betting")
HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
TRAIN = ROOT / "research/live_game/results/clock_emp_v1_train.json"

ESPN_PATH = {"nba": "basketball/nba", "ncaab": "basketball/mens-college-basketball",
             "nhl": "hockey/nhl", "nfl": "football/nfl", "ncaaf": "football/college-football"}

KALSHI_TO_ESPN = {"NYK": "NY", "GSW": "GS", "SAS": "SA", "NOP": "NO", "WAS": "WSH", "UTA": "UTAH", "NHC": "NHVN"}


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def pois_sf_ge(k: int, lam: float) -> float:
    """P(X >= k) for X ~ Poisson(lam)."""
    if k <= 0:
        return 1.0
    if lam <= 0:
        return 0.0
    term = math.exp(-lam)
    cdf = term
    for i in range(1, k):
        term *= lam / i
        cdf += term
    return max(0.0, min(1.0, 1.0 - cdf))


def pois_lambda_for(k: int, p_ge: float) -> float:
    """lambda such that P(X >= k) = p_ge."""
    p_ge = min(max(p_ge, 1e-4), 1 - 1e-4)
    lo, hi = 0.0, 60.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if pois_sf_ge(k, mid) < p_ge:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def parse_iso(s):
    if not s:
        return None
    s = str(s).replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


# ------------------------------------------------------------------ ESPN fetch
_last_http = [0.0]


def fetch_summary(league: str, event_id: str, asof: datetime | None = None, max_age_s: float = 40.0) -> dict | None:
    """ESPN summary (box score + play-by-play). Cached on disk. Historical (asof) fetches are cached forever."""
    CACHE.mkdir(parents=True, exist_ok=True)
    fp = CACHE / f"{league}_{event_id}.json"
    if fp.exists():
        age = time.time() - fp.stat().st_mtime
        if asof is not None or age < max_age_s:
            try:
                return json.loads(fp.read_text())
            except Exception:
                pass
    url = f"https://site.api.espn.com/apis/site/v2/sports/{ESPN_PATH[league]}/summary?event={event_id}"
    gap = time.time() - _last_http[0]
    if gap < 0.6:
        time.sleep(0.6 - gap)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
        _last_http[0] = time.time()
    except Exception:
        _last_http[0] = time.time()
        if fp.exists():
            try:
                return json.loads(fp.read_text())
            except Exception:
                return None
        return None
    tmp = fp.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    os.replace(tmp, fp)
    return data


_sb_cache: dict = {}


def fetch_scoreboard(league: str, yyyymmdd: str) -> dict | None:
    key = (league, yyyymmdd)
    if key in _sb_cache and time.time() - _sb_cache[key][0] < 60:
        return _sb_cache[key][1]
    url = f"https://site.api.espn.com/apis/site/v2/sports/{ESPN_PATH[league]}/scoreboard?dates={yyyymmdd}"
    if league == "ncaab":
        url += "&groups=50&limit=400"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception:
        data = None
    _sb_cache[key] = (time.time(), data)
    return data


# ------------------------------------------------------------------ game state
def clock_to_sec(c) -> float:
    if c is None:
        return 0.0
    c = str(c)
    if ":" in c:
        m, s = c.split(":")
        return int(m) * 60 + float(s)
    try:
        return float(c)
    except ValueError:
        return 0.0


def game_len(league):
    return {"nba": (4, 720.0), "ncaab": (2, 1200.0), "nfl": (4, 900.0), "ncaaf": (4, 900.0), "nhl": (3, 1200.0)}.get(league, (4, 720.0))


def elapsed_sec(league, period, clock_sec):
    if league == "nhl":
        # ESPN NHL play clocks count UP within the period.
        if period <= 3:
            return (period - 1) * 1200.0 + min(clock_sec, 1200.0)
        return 3600.0 + min(clock_sec, 300.0)
    n, L = game_len(league)
    if period <= n:
        return (period - 1) * L + (L - clock_sec)
    ot = 300.0 if league in ("nba", "nfl", "ncaaf") else 300.0
    return n * L + (period - n - 1) * ot + (ot - clock_sec)


def total_reg_sec(league):
    n, L = game_len(league)
    return n * L


class GameState:
    """State of one game as of a wall-clock time (None = now)."""

    def __init__(self, league, event_id, summary, asof: datetime | None = None):
        self.league = league
        self.event_id = event_id
        self.summary = summary or {}
        self.asof = asof
        comp = ((self.summary.get("header") or {}).get("competitions") or [{}])[0]
        self.teams = {}
        for c in comp.get("competitors", []):
            self.teams[c.get("homeAway")] = {"abbr": (c.get("team") or {}).get("abbreviation"),
                                             "id": (c.get("team") or {}).get("id"),
                                             "name": (c.get("team") or {}).get("displayName")}
        self.status_state = ((comp.get("status") or {}).get("type") or {}).get("state")
        self.plays = self.summary.get("plays") or []
        if not self.plays and league in ("ncaaf", "nfl"):
            flat = []
            for dr in ((self.summary.get("drives") or {}).get("previous") or []):
                flat.extend(dr.get("plays") or [])
            self.plays = flat
        if league == "nhl":
            self.plays = [p for p in self.plays if int((p.get("period") or {}).get("number") or 1) <= 4]
        self._cut()

    def _cut(self):
        plays = self.plays
        if self.asof is not None:
            kept = []
            for p in plays:
                w = parse_iso(p.get("wallclock"))
                if w is not None and w > self.asof:
                    break
                kept.append(p)
            plays = kept
        self.plays_asof = plays
        last = None
        for p in plays:
            if p.get("period"):
                last = p
        if last is None:
            self.started = False
            self.period, self.clock_sec = 0, 0.0
            self.home_score = self.away_score = 0
            return
        self.started = True
        self.period = int((last.get("period") or {}).get("number") or 1)
        self.clock_sec = clock_to_sec((last.get("clock") or {}).get("displayValue"))
        self.home_score = int(last.get("homeScore") or 0)
        self.away_score = int(last.get("awayScore") or 0)
        n, _ = game_len(self.league)
        self.elapsed = elapsed_sec(self.league, self.period, self.clock_sec)
        self.sec_remaining = max(0.0, total_reg_sec(self.league) - self.elapsed)
        final_now = self.asof is None and self.status_state == "post"
        self.final = final_now or (self.period >= n and self.clock_sec <= 0 and any(
            (("End of" in (p.get("text") or "") and "Game" in (p.get("text") or "")) or "End of Game" in ((p.get("type") or {}).get("text") or "") or "Game End" in (p.get("text") or "")) for p in plays[-3:]))

    # -------- period scores from linescores-like running scores
    def score_at_period_end(self, period):
        hs = as_ = None
        for p in self.plays_asof:
            pn = int((p.get("period") or {}).get("number") or 0)
            if pn <= period:
                hs, as_ = int(p.get("homeScore") or 0), int(p.get("awayScore") or 0)
        return hs, as_

    def team_score(self, abbr):
        if self.teams.get("home", {}).get("abbr") == abbr:
            return self.home_score, self.away_score
        return self.away_score, self.home_score


# ------------------------------------------------------------------ players
PROP_STATS = {"PTS": "pts", "REB": "reb", "AST": "ast", "3PT": "fg3", "STL": "stl", "BLK": "blk"}


def _norm_name(s):
    s = (s or "").lower()
    s = re.sub(r"[^a-z ]", "", s.replace(".", "").replace("'", ""))
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(s.split())


class PlayerBook:
    """Players in a game, with box stats (final or live) and play-by-play reconstruction as of a time."""

    def __init__(self, gs: GameState):
        self.gs = gs
        self.players = {}
        for tm in (gs.summary.get("boxscore") or {}).get("players", []):
            tabbr = (tm.get("team") or {}).get("abbreviation")
            for st in tm.get("statistics", []):
                labels = st.get("labels") or []
                for a in st.get("athletes", []):
                    ath = a.get("athlete") or {}
                    pid = str(ath.get("id"))
                    self.players[pid] = {"id": pid, "name": ath.get("displayName"), "team": tabbr,
                                         "starter": bool(a.get("starter")), "dnp": bool(a.get("didNotPlay")),
                                         "ejected": bool(a.get("ejected")),
                                         "box": dict(zip(labels, a.get("stats") or []))}

    def find(self, name=None, team=None, code=None):
        if name:
            n = _norm_name(name)
            for p in self.players.values():
                if _norm_name(p["name"]) == n:
                    return p
        if code:
            # ticker code like NYKLSHAMET44: team + first initial + last name + jersey
            body = re.sub(r"\d+$", "", code)
            teams = sorted({t for t in (self.gs.teams.get("home", {}).get("abbr"), self.gs.teams.get("away", {}).get("abbr")) if t}, key=len, reverse=True)
            kal = set()
            for t in teams:
                kal.add(t)
                for k, v in KALSHI_TO_ESPN.items():
                    if v == t:
                        kal.add(k)
            rest = body
            for t in sorted(kal, key=len, reverse=True):
                if body.startswith(t):
                    rest = body[len(t):]
                    break
            if len(rest) >= 2:
                init, last = rest[0].lower(), rest[1:].lower()
                cands = []
                for p in self.players.values():
                    parts = _norm_name(p["name"]).split()
                    if len(parts) >= 2 and parts[0][:1] == init and "".join(parts[1:]) == last:
                        cands.append(p)
                if len(cands) == 1:
                    return cands[0]
                loose = []
                for p in self.players.values():
                    parts = _norm_name(p["name"]).split()
                    if len(parts) >= 2 and parts[0][:1] == init and "".join(parts[1:]).startswith(last[:4]):
                        loose.append(p)
                if len(loose) == 1:
                    return loose[0]
        return None

    def state_asof(self, pid):
        """Rebuild a player's stat line, minutes, fouls, on-court flag from play-by-play up to the cut."""
        gs = self.gs
        league = gs.league
        p = self.players.get(pid, {})
        st = {"pts": 0, "reb": 0, "ast": 0, "fg3": 0, "fg3a": 0, "stl": 0, "blk": 0, "pf": 0, "fga": 0,
              "minutes": 0.0, "on_court": bool(p.get("starter")), "entered": bool(p.get("starter")),
              "injured_out": False}
        on = st["on_court"]
        last_t = 0.0
        name = p.get("name") or ""
        for pl in gs.plays_asof:
            per = int((pl.get("period") or {}).get("number") or 1)
            t = elapsed_sec(league, per, clock_to_sec((pl.get("clock") or {}).get("displayValue")))
            if on:
                st["minutes"] += max(0.0, t - last_t) / 60.0
            last_t = max(last_t, t)
            text = pl.get("text") or ""
            typ = (pl.get("type") or {}).get("text") or ""
            parts = [str((x.get("athlete") or {}).get("id")) for x in pl.get("participants") or []]
            if typ == "Substitution" and pid in parts:
                m = re.match(r"^(.*?) enters the game for (.*)$", text)
                if m:
                    if parts and parts[0] == pid:
                        on = True
                        st["entered"] = True
                    elif len(parts) > 1 and parts[1] == pid:
                        on = False
                continue
            if typ == "End Period" or typ == "End Game":
                continue
            shooter = parts[0] if parts else None
            made = bool(pl.get("scoringPlay"))
            if shooter == pid and pl.get("shootingPlay"):
                if "Free Throw" in typ or "free throw" in text:
                    if made:
                        st["pts"] += 1
                else:
                    st["fga"] += 1
                    three = (pl.get("pointsAttempted") == 3) or ("three point" in text) or ("3-point" in text)
                    if three:
                        st["fg3a"] += 1
                    if made:
                        st["pts"] += int(pl.get("scoreValue") or (3 if three else 2))
                        if three:
                            st["fg3"] += 1
            if "Rebound" in typ and shooter == pid and "team rebound" not in text:
                st["reb"] += 1
            if "assists" in text and name and f"({name} assists)" in text:
                st["ast"] += 1
            if "steals" in text and name and f"({name} steals)" in text:
                st["stl"] += 1
            if "blocks" in text and name and f"({name} blocks)" in text:
                st["blk"] += 1
            if shooter == pid and "Foul" in typ and "Technical" not in typ and "Offensive" not in typ:
                st["pf"] += 1
            elif shooter == pid and typ in ("Shooting Foul", "Personal Foul", "Loose Ball Foul", "Flagrant Foul Type 1", "Away From Play Foul", "Personal Take Foul", "Transition Take Foul"):
                st["pf"] += 1
            if shooter == pid and ("injur" in text.lower()) and ("return" not in text.lower()):
                st["injured_flag"] = True
            if name and name in text and ("ejected" in text.lower()):
                st["injured_out"] = True
        # time since last play to the current clock
        if on and gs.started:
            st["minutes"] += max(0.0, gs.elapsed - last_t) / 60.0
        st["on_court"] = on
        if p.get("ejected"):
            st["injured_out"] = st["injured_out"] or (gs.asof is None)
        return st


# ------------------------------------------------------------------ leg parsing
MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()


def leg_league(series):
    if series.startswith("KXNBA"):
        return "nba"
    if series.startswith("KXNCAAMB"):
        return "ncaab"
    if series.startswith("KXNHL"):
        return "nhl"
    if series.startswith("KXNCAAF"):
        return "ncaaf"
    if series.startswith("KXNFL"):
        return "nfl"
    return None


def parse_leg(leg: dict) -> dict:
    t = leg.get("ticker") or leg.get("market_ticker") or ""
    parts = t.split("-")
    series = parts[0]
    game = parts[1] if len(parts) > 1 else ""
    out = {"ticker": t, "series": series, "game": game, "side": (leg.get("side") or "yes").lower(),
           "league": leg_league(series), "title": leg.get("title") or leg.get("market_title") or "",
           "model_p": leg.get("model_p"), "protected": "PROT" in series or bool(leg.get("protected"))}
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})(?:(\d{4}))?(.*)$", game)
    if m:
        yy, mon, dd, hhmm, teams = m.groups()
        out["date"] = f"20{yy}{MONTHS.index(mon) + 1:02d}{dd}"
        out["teams_code"] = teams
    base = series.replace("PROT", "")
    lg = out["league"]
    out["kind"] = "other"
    sel = parts[2] if len(parts) > 2 else ""
    if lg in ("nhl", "nfl", "ncaaf"):
        if "TEAMTOTAL" in base:
            out["kind"] = "team_total"
            mm = re.match(r"^([A-Z]+?)(\d+)$", sel)
            if mm:
                out["team"], out["line"] = mm.group(1), int(mm.group(2)) - 0.5
        elif "SPREAD" in base:
            out["kind"] = "spread"
            mm = re.match(r"^([A-Z]+?)(\d+)$", sel)
            if mm:
                out["team"], out["line"] = mm.group(1), int(mm.group(2)) - 0.5
        elif "TOTAL" in base:
            out["kind"] = "total"
            out["line"] = leg.get("floor_strike") if leg.get("floor_strike") is not None else (int(sel) - 0.5 if sel.isdigit() else None)
        elif base.endswith("GAME"):
            out["kind"] = "ml"
            out["team"] = sel
    if lg in ("nba", "ncaab"):
        if re.search(r"(PTS|REB|AST|3PT|STL|BLK)$", base) and len(parts) > 3:
            out["kind"] = "prop"
            out["stat"] = PROP_STATS.get(re.search(r"(PTS|REB|AST|3PT|STL|BLK)$", base).group(1))
            out["player_code"] = sel
            out["line_n"] = int(parts[3])
        elif "TEAMTOTAL" in base:
            out["kind"] = "team_total"
            mm = re.match(r"^([A-Z]+?)(\d+)$", sel)
            if mm:
                out["team"], out["line"] = mm.group(1), int(mm.group(2)) - 0.5
        elif "SPREAD" in base:
            out["kind"] = "spread"
            mm = re.match(r"^([A-Z]+?)(\d+)$", sel)
            if mm:
                out["team"], out["line"] = mm.group(1), int(mm.group(2)) - 0.5
        elif "TOTAL" in base:
            out["kind"] = "total"
            out["line"] = leg.get("floor_strike") if leg.get("floor_strike") is not None else (int(sel) - 0.5 if sel.isdigit() else None)
        elif base.endswith("GAME"):
            out["kind"] = "ml"
            out["team"] = sel
    if "1P" in base:
        out["period"] = "1P"
    elif "1H" in base:
        out["period"] = "1H"
    elif "2H" in base:
        out["period"] = "2H"
    elif "1Q" in base:
        out["period"] = "1Q"
    elif "2Q" in base:
        out["period"] = "2Q"
    elif "3Q" in base:
        out["period"] = "3Q"
    elif "4Q" in base:
        out["period"] = "4Q"
    else:
        out["period"] = "FG"
    if leg.get("floor_strike") is not None and out["kind"] in ("team_total", "spread", "total"):
        out["line"] = float(leg["floor_strike"])
    sf = leg.get("side_first") or {}
    out["projection"] = sf.get("projection")
    # player display name from title
    if out["kind"] == "prop":
        tt = re.sub(r"^(NO:?\s*)", "", out["title"]).strip()
        nm = tt.split(":")[0].strip() if ":" in tt else None
        if nm:
            nm = re.sub(r"^NO\s+", "", nm).strip()
        out["player_name"] = nm
    return out


# ------------------------------------------------------------------ probabilities
_train = None


def train():
    global _train
    if _train is None:
        try:
            _train = json.loads(TRAIN.read_text())
        except Exception:
            _train = {"rem_stats": {}}
    return _train


def nba_rem_stats(sec_rem, period):
    rs = train().get("rem_stats") or {}
    if period >= 5:
        key = "OT"
    elif sec_rem > 2160:
        key = "Q1"
    elif sec_rem > 1440:
        key = "Q2"
    elif sec_rem > 720:
        key = "Q3"
    elif sec_rem > 360:
        key = "Q4_12_6"
    elif sec_rem > 180:
        key = "Q4_6_3"
    elif sec_rem > 60:
        key = "Q4_3_1"
    else:
        key = "Q4_1_0"
    return rs.get(key) or {"rem_margin_sd": 12.0, "rem_points_sd": 20.0, "rem_points_mean": 0, "rem_margin_mean": 0}


def frac_remaining(league, sec_rem):
    return max(0.0, min(1.0, sec_rem / total_reg_sec(league)))


def p_greater(mu, sd, x):
    """P(X > x) for X ~ Normal(mu, sd), continuity-corrected for integer X."""
    if sd <= 0.01:
        return 1.0 if mu > x else 0.0
    return 1.0 - norm_cdf((x + 0.5 - mu) / sd) if float(x).is_integer() else 1.0 - norm_cdf((x - mu) / sd) * 0 - norm_cdf((math.floor(x) + 0.5 - mu) / sd)


def side_p(p_yes, side):
    return p_yes if side == "yes" else 1.0 - p_yes


def fmt_clock(sec):
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"
