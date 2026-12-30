"""Date-aware live-state routing for the mandatory model gate.

Uses the same calculations as research/live_snipe/dec29_night2/live_eval.py and the
dec29_live80 live game-line and NBA prop models. Each gate call gets a fresh context.
Never uses a market price as a model probability.
"""
from __future__ import annotations

import difflib
import glob
import json
import math
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
PT = ZoneInfo("America/Los_Angeles")
ESPN = "https://site.api.espn.com/apis/site/v2/sports/"
PATHS = {"NBA": "basketball/nba", "NHL": "hockey/nhl",
         "NCAAB": "basketball/mens-college-basketball", "NCAAF": "football/college-football",
         "NFL": "football/nfl", "MLB": "baseball/mlb"}
LIVE_SPORTS = {"NBA", "NHL", "NCAAB", "NCAAF"}
TOTAL = {"NBA": 48, "NHL": 60, "NCAAB": 40, "NCAAF": 60}
SIG = {"NBA": (18.5, 13.5, 13.3), "NCAAB": (17.0, 13.0, 12.0),
       "NHL": (2.45, 2.3, 1.75), "NCAAF": (16.0, 16.0, 11.0)}
RATE = {"NBA": 2.37, "NHL": 0.051, "NCAAB": 1.82, "NCAAF": 0.45}
ALIAS_GROUPS = [("GSW", "GS"), ("NYK", "NY"), ("SAS", "SA"), ("NOP", "NO"), ("WAS", "WSH"),
                ("UTAH", "UTA"), ("LAK", "LA"), ("NJD", "NJ"), ("SJS", "SJ"), ("TBL", "TB")]
PROPS = {
    "PTSPROT": ("player_points", "points"),
    "REBPROT": ("player_rebounds", "rebounds"),
    "ASTPROT": ("player_assists", "assists"),
    "3PTPROT": ("player_threes", "threePointFieldGoalsMade-threePointFieldGoalsAttempted"),
    "STLPROT": ("player_steals", "steals"),
    "BLKPROT": ("player_blocks", "blocks"),
    "PRAPROT": ("player_points_rebounds_assists", "pra"),
    "STOCKPROT": ("player_stocks", "stocks"),
}
MAX_LIVE_AGE_S = 120.0
BAD = re.compile(r"out|doubtful|questionable|day.to.day|game.time|gtd|dtd|injured reserve|suspend", re.I)
RESTRICT = re.compile(r"minutes restriction|minute restriction|restricted minutes|limited minutes|on a minutes limit", re.I)


def fetch(url):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode())


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def tn(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower().replace("&", "and")
    s = re.sub(r"\bst\.?\b", "state", s)
    s = re.sub(r"\b(university|college|the|of)\b", " ", s)
    return re.sub(r"[^a-z0-9]", "", s)


def name_score(a, t):
    a1 = tn(a)
    if not a1:
        return 0
    best = 0.0
    for k in ("location", "displayName", "shortDisplayName", "name"):
        b = tn(t.get(k))
        if not b:
            continue
        if a1 == b:
            return 1.0
        if k != "name" and (a1.startswith(b) or b.startswith(a1)) and min(len(a1), len(b)) >= 4:
            best = max(best, 0.88)
        if k != "name":
            best = max(best, difflib.SequenceMatcher(None, a1, b).ratio() * 0.85)
    return best


def number(x, what="value"):
    if x is None or isinstance(x, bool):
        raise ValueError("missing " + what)
    v = float(x)
    if not math.isfinite(v):
        raise ValueError("invalid " + what)
    return v


def stamp(x):
    if x is None or str(x) in ("", "NaT", "nan"):
        raise ValueError("missing timestamp")
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError("timestamp without timezone")
    return d


def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def sport_of(leg):
    t = str(leg.get("ticker") or leg.get("market_ticker") or "").upper()
    for prefix, sp in (("KXNCAAMB", "NCAAB"), ("KXNCAAB", "NCAAB"), ("KXNCAAF", "NCAAF"),
                       ("KXNBA", "NBA"), ("KXNHL", "NHL"), ("KXNFL", "NFL"), ("KXMLB", "MLB")):
        if t.startswith(prefix):
            return sp
    return str(leg.get("sport") or "").upper()


def codes(team):
    a = str(team.get("abbreviation") or "").upper()
    out = {a}
    for g in ALIAS_GROUPS:
        if a in g:
            out.update(g)
    return out


def clock_of(st):
    if st.get("clock") is not None:
        return number(st["clock"], "clock")
    dc = str(st.get("displayClock") or "").strip()
    if not dc:
        raise ValueError("missing clock")
    if ":" in dc:
        m, s = dc.split(":")
        return number(m, "clock") * 60 + number(s, "clock")
    return number(dc, "clock")


class NoGameMatch(ValueError):
    pass


class Context:
    def __init__(self, now):
        self.now = now
        self.boards = {}
        self.games = {}
        self.data = {}

    def cached(self, key, fn):
        if key not in self.data:
            try:
                self.data[key] = (True, fn())
            except Exception as exc:
                self.data[key] = (False, exc)
        ok, value = self.data[key]
        if not ok:
            raise value
        return value

    def _identity(self, leg):
        from research.live_snipe.mandatory_model_gate import leg_date
        t = str(leg.get("ticker") or leg.get("market_ticker") or "").upper()
        parts = t.split("-")
        if len(parts) < 3:
            raise ValueError("invalid ticker")
        # Use the actual contract ticker rather than a caller-supplied event.
        day = leg_date({"ticker": t})
        if not day:
            raise ValueError("invalid ticker date")
        datetime.fromisoformat(day)
        sp = sport_of(leg)
        if sp not in PATHS:
            raise ValueError("unsupported sport for live routing: %s" % sp)
        return sp, day, parts

    def _load_board(self, key):
        sp, day = key
        url = ESPN + PATHS[sp] + "/scoreboard?dates=%s&limit=1000" % day.replace("-", "")
        if sp == "NCAAB":
            url += "&groups=50"
        elif sp == "NCAAF":
            url += "&groups=80"
        try:
            d = fetch(url)
            if not isinstance(d, dict) or not isinstance(d.get("events"), list):
                raise ValueError("invalid scoreboard")
            self.boards[key] = (d["events"], None, time.monotonic())
        except Exception as exc:
            self.boards[key] = (None, exc, time.monotonic())

    def prefetch(self, legs):
        keys = set()
        for l in legs:
            try:
                sp, day, _ = self._identity(l)
                keys.add((sp, day))
            except Exception:
                pass
        keys = [k for k in keys if k not in self.boards]
        if len(keys) > 1:
            with ThreadPoolExecutor(max_workers=min(6, len(keys))) as ex:
                list(ex.map(self._load_board, keys))
        elif keys:
            self._load_board(keys[0])

    def board(self, sp, day):
        key = (sp, day)
        if key not in self.boards:
            self._load_board(key)
        events, err, at = self.boards[key]
        if err is not None:
            raise RuntimeError("scoreboard unavailable: %s" % err)
        if time.monotonic() - at > MAX_LIVE_AGE_S:
            raise ValueError("scoreboard stale")
        return events

    def _match(self, leg, sp, day, parts, events):
        ev, code = parts[1], parts[1][7:]
        exact = []
        for e in events:
            cs = {c.get("homeAway"): c for c in e["competitions"][0]["competitors"]}
            if "home" not in cs or "away" not in cs:
                continue
            if any(code == a + h for a in codes(cs["away"]["team"]) for h in codes(cs["home"]["team"])):
                exact.append(e)
        if len(exact) > 1:
            raise ValueError("ambiguous game abbreviations")

        mapped = None
        if sp == "NCAAB":
            p = ROOT / "research/ncaab/capture/event_game_map.json"
            if p.exists():
                m = self.cached(("ncaab_map",), lambda: json.loads(p.read_text())).get(ev) or {}
                hits = [e for e in events if str(e.get("id")) == str(m.get("game_id"))]
                if len(hits) == 1:
                    mapped = hits[0]
        elif sp in ("NBA", "NHL", "NCAAF"):
            key = {"NBA": "nba", "NHL": "nhl", "NCAAF": "cfb"}[sp]
            p = ROOT / "data/model_gate_cache" / ("gamelines_%s_%s.json" % (key, day))
            if p.exists():
                try:
                    d = self.cached(("slate_cache", str(p)), lambda: json.loads(p.read_text()))
                    g = (d.get("games") or {}).get(code)
                    if g:
                        hits = [e for e in events if str(e.get("id")) == str(g.get("espn_id"))]
                        mapped = hits[0] if len(hits) == 1 else None
                except Exception:
                    mapped = None

        named = None
        rule = str(leg.get("rules_primary") or "")
        mt = re.search(r"(?:wins the |in the )(.+?) (?:men.s college basketball|Pro Basketball|NHL|pro hockey|professional hockey|college football|Pro Football|MLB).*?game", rule, re.I)
        if not mt:
            mt = re.search(r"(?:wins the |in the )(.+?) game", rule, re.I)
        if mt and " vs " in mt.group(1):
            pair = mt.group(1).split(" vs ")
            if len(pair) == 2:
                scored = []
                for e in events:
                    ts = [c["team"] for c in e["competitions"][0]["competitors"]]
                    if len(ts) != 2:
                        continue
                    x = (name_score(pair[0], ts[0]), name_score(pair[1], ts[1]))
                    y = (name_score(pair[0], ts[1]), name_score(pair[1], ts[0]))
                    v = x if sum(x) >= sum(y) else y
                    scored.append((sum(v), min(v), e))
                scored.sort(key=lambda z: z[0], reverse=True)
                if scored:
                    best = scored[0]
                    if best[1] >= .72:
                        named = best[2]

        found = [e for e in (exact[0] if exact else None, mapped, named) if e is not None]
        ids = {str(e["id"]) for e in found}
        if len(ids) > 1:
            raise ValueError("conflicting game matches")
        if not found:
            raise NoGameMatch("could not match leg to an ESPN game")
        return found[0]

    def resolve(self, leg):
        sp, day, parts = self._identity(leg)
        events = self.board(sp, day)
        try:
            e = self._match(leg, sp, day, parts, events)
        except NoGameMatch:
            # Some college contracts carry a date one day away from ESPN's scoreboard date.
            if sp != "NCAAB":
                raise
            path = ROOT / "research/ncaab/capture/event_game_map.json"
            m = (self.cached(("ncaab_map",), lambda: json.loads(path.read_text())).get(parts[1]) or {}) if path.exists() else {}
            offset = m.get("day_offset")
            if offset not in (-1, 1) or m.get("game_id") is None:
                raise
            adjacent = (datetime.fromisoformat(day) + timedelta(days=offset)).date().isoformat()
            hits = [x for x in self.board(sp, adjacent) if str(x.get("id")) == str(m["game_id"])]
            if len(hits) != 1:
                raise
            e = hits[0]
        eid = str(e["id"])
        if leg.get("espn_id") and str(leg["espn_id"]) != eid:
            raise ValueError("leg ESPN game mismatch")
        state = e["status"]["type"]["state"]
        marked_live = str(leg.get("phase") or "").lower() in ("live", "in", "in_progress")
        if state == "pre":
            if marked_live:
                raise ValueError("leg marked live but ESPN reports pregame")
            if e["status"]["type"].get("name") in ("STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_CANCELLED"):
                raise ValueError("game postponed or canceled")
            return {"state": "pre", "sport": sp, "day": day, "id": eid}
        if state != "in":
            raise ValueError("game is %s; not available for acceptance" % state)
        if sp not in LIVE_SPORTS:
            raise ValueError("no live-state model for %s" % sp)
        key = (sp, eid)
        if key not in self.games:
            try:
                self.games[key] = (self._live_game(sp, e), None)
            except Exception as exc:
                self.games[key] = (None, exc)
        g, err = self.games[key]
        if err is not None:
            raise err
        if time.monotonic() - g["fetched"] > MAX_LIVE_AGE_S:
            raise ValueError("live game state stale")
        g = dict(g, day=day)
        return g

    def _live_game(self, sp, e):
        eid = str(e["id"])
        summary = fetch(ESPN + PATHS[sp] + "/summary?event=%s" % eid)
        if not isinstance(summary, dict) or summary.get("_error"):
            raise ValueError("live summary unavailable")
        header = summary.get("header") or {}
        if header.get("id") is not None and str(header["id"]) != eid:
            raise ValueError("live summary game mismatch")
        comp = header["competitions"][0]
        st = comp["status"]
        state = st["type"]["state"]
        if state != "in":
            raise ValueError("live summary reports game as %s" % state)
        name = str(st["type"].get("name") or "")
        if any(w in name for w in ("SUSPENDED", "POSTPONED", "CANCELED", "CANCELLED", "ABANDONED")):
            raise ValueError("game interrupted: %s" % name)
        period = int(number(st.get("period"), "period"))
        clock = clock_of(st)
        if period < 1 or clock < 0:
            raise ValueError("invalid live period or clock")
        # Same clock convention as dec29_live80/data.py.
        nper = 2 if sp == "NCAAB" else 4
        plen = {"NBA": 12, "NHL": 20, "NCAAB": 20, "NCAAF": 15}[sp]
        if period <= nper:
            rem = (nper - period) * plen + clock / 60.0
        else:
            rem = max(clock / 60.0, 0.5)
        teams = {}
        for c in comp["competitors"]:
            tid = str(c.get("id") or c.get("team", {}).get("id"))
            original = next((x for x in e["competitions"][0]["competitors"]
                             if str(x["team"]["id"]) == tid), None)
            if original is None:
                raise ValueError("live summary team mismatch")
            team = dict(original["team"])
            team.update({k: v for k, v in (c.get("team") or {}).items() if v is not None})
            score = number(c.get("score"), "live score")
            if score < 0:
                raise ValueError("negative live score")
            teams[tid] = {"team": team, "score": score, "homeAway": c.get("homeAway") or original.get("homeAway")}
        if len(teams) != 2 or {c["homeAway"] for c in teams.values()} != {"home", "away"}:
            raise ValueError("invalid live teams")
        return {"state": "in", "sport": sp, "id": eid, "period": period, "clock": clock,
                "remaining": rem, "teams": teams, "summary": summary, "start": e["date"],
                "fetched": time.monotonic(), "observed_at": datetime.now(timezone.utc).isoformat()}

    def forecast(self, g):
        sp, day, eid = g["sport"], g["day"], g["id"]
        return self.cached(("forecast", sp, day, eid), lambda: self._forecast(g))

    def _fresh(self, generated, max_age_h=24.0):
        age = (self.now - stamp(generated)).total_seconds() / 3600.0
        if age > max_age_h or age < -5.0 / 60.0:
            return False
        return True

    def _forecast(self, g):
        import numpy as np
        sp, day, eid = g["sport"], g["day"], g["id"]
        if sp == "NCAAB":
            p = ROOT / "research/cbb_track_2026-11-30/shadow/forecasts.jsonl"

            def load():
                out = {}
                if not p.exists():
                    return out
                with p.open() as fh:
                    for line in fh:
                        if day not in line:
                            continue
                        try:
                            r = json.loads(line)
                        except ValueError:
                            continue
                        if r.get("record_type") != "forecast" or r.get("pacific_date") != day or r.get("dry_run"):
                            continue
                        try:
                            obs = stamp(r["observed_at"])
                            if obs > self.now or obs >= stamp(r["start_utc"]):
                                continue
                            gid = str(r["game_id"])
                            if gid not in out or r["run_id"] > out[gid]["run_id"]:
                                out[gid] = r
                        except (KeyError, ValueError, TypeError):
                            continue
                return out

            r = self.cached(("cbb", day), load).get(eid)
            if r and self._fresh(r["observed_at"]):
                return self._ncaab(r["mean_margin"], r["sd_margin"], r["mean_total"], r["sd_total"],
                                   "research/cbb_track_2026-11-30/shadow/forecasts.jsonl:" + str(r["model_id"]))
            return self._ncaab_capture(g)

        from research.live_snipe import game_line_model as glm
        slate = glm.build_slate(sp, day)
        if not self._fresh(slate["generated"]):
            raise ValueError("stale game forecast for live model")
        hits = [x for x in slate["games"].values() if str(x.get("espn_id")) == eid]
        if not hits:
            return None
        if len(hits) != 1:
            raise ValueError("ambiguous game forecast")
        x = hits[0]
        key = glm.SPORT_KEY[sp]
        arts = self.cached(("artifacts",), lambda: json.loads(glm.ARTS.read_text()))
        cov = np.cov(np.asarray(arts[key]["residual_pairs"], dtype=float).T).tolist()
        return {"home_mean": number(x["home_mean"], "home forecast"),
                "away_mean": number(x["away_mean"], "away forecast"),
                "cov": cov, "source": slate["source"]}

    @staticmethod
    def _ncaab(mm, sm, mt, st, source):
        mm, sm = number(mm, "margin"), number(sm, "margin sd")
        mt, st = number(mt, "total"), number(st, "total sd")
        if sm <= 0 or st <= 0:
            raise ValueError("invalid forecast variance")
        vm, vt = sm ** 2, st ** 2
        vh, cv = (vm + vt) / 4.0, (vt - vm) / 4.0
        return {"home_mean": (mt + mm) / 2.0, "away_mean": (mt - mm) / 2.0,
                "cov": [[vh, cv], [cv, vh]], "source": source}

    def _ncaab_capture(self, g):
        import pandas as pd
        files = sorted(glob.glob(str(ROOT / "research/ncaab/capture/forecasts/forecast_*.parquet")), reverse=True)
        start = stamp(g["start"])
        for f in files[:48]:
            df = self.cached(("capture", f), lambda f=f: pd.read_parquet(f))
            rows = df[df["game_id"].astype(str) == g["id"]]
            if rows.empty:
                continue
            r = rows.iloc[-1]
            try:
                created = pd.Timestamp(r["forecast_created_at"])
                created = created.tz_localize("UTC") if created.tzinfo is None else created.tz_convert("UTC")
                created = created.to_pydatetime()
                if created >= start or not self._fresh(created.isoformat()):
                    continue
                if str(r.get("state") or "pre") != "pre":
                    continue
                from research.live_snipe.game_line_model import NCAAB_CAL as c
                return self._ncaab(float(r["mean_margin"]) + c["bias_margin"], float(r["sd_margin"]) * c["sd_mult_margin"],
                                   float(r["mean_total"]) + c["bias_total"], float(r["sd_total"]) * c["sd_mult_total"],
                                   "ncaab_capture_forecast:%s:cal_gb200" % Path(f).name)
            except (KeyError, ValueError, TypeError):
                continue
        return None


def team_subject(leg, g):
    parts = str(leg.get("ticker") or "").upper().split("-")
    if len(parts) > 2:
        code = re.sub(r"[0-9]+(?:\.[0-9]+)?$", "", parts[2])
        hits = [tid for tid, c in g["teams"].items() if code and code.upper() in codes(c["team"])]
        if len(hits) == 1:
            return hits[0]
    rule = str(leg.get("rules_primary") or "")
    for text in (leg.get("yes_sub_title") or "", str(leg.get("title") or "").removeprefix("NO: "),
                 rule[3:] if rule.startswith("If ") else ""):
        x = re.split(r"\s+(?:wins\b|win\b|scores\b|over\b|under\b|by over\b)", str(text), maxsplit=1)[0].strip()
        scored = sorted(((name_score(x, c["team"]), tid) for tid, c in g["teams"].items()), reverse=True)
        if scored and scored[0][0] >= .8 and (len(scored) < 2 or scored[0][0] > scored[1][0]):
            return scored[0][1]
    raise ValueError("could not identify contract team")


def game_probabilities(leg, g, f):
    from math import sqrt
    sp = g["sport"]
    t = str(leg["ticker"]).upper()
    ser = t.split("-")[0]
    prefix = {"NBA": "KXNBA", "NHL": "KXNHL", "NCAAB": "KXNCAAMB", "NCAAF": "KXNCAAF"}[sp]
    kind = ser[len(prefix):] if ser.startswith(prefix) else ""
    if kind not in ("GAME", "SPREAD", "TOTAL", "TEAMTOTAL"):
        raise ValueError("unsupported live market: %s" % ser)
    rem = g["remaining"]
    if rem <= 0:
        raise ValueError("no live game time remaining")
    side = str(leg.get("side") or "yes").lower()
    home = next(tid for tid, c in g["teams"].items() if c["homeAway"] == "home")
    away = next(tid for tid, c in g["teams"].items() if c["homeAway"] == "away")
    cur = {tid: c["score"] for tid, c in g["teams"].items()}
    elapsed = TOTAL[sp] - rem
    frac = rem / TOTAL[sp]

    line = leg.get("floor_strike", leg.get("line"))
    if kind == "GAME":
        line = 0.0
    else:
        line = number(line, "contract line")
    if kind in ("GAME", "SPREAD", "TEAMTOTAL"):
        tid = team_subject(leg, g)
        other = away if tid == home else home

    def rate(team):
        base = RATE[sp]
        if elapsed >= 5:
            w = min(.55, elapsed / (TOTAL[sp] * 1.4))
            return (1 - w) * base + w * cur[team] / elapsed
        return base

    already = False
    if kind in ("GAME", "SPREAD"):
        margin = cur[tid] - cur[other]
        sd = SIG[sp][1] * sqrt(frac)
        if kind == "GAME" and sp == "NHL" and rem <= 3 and margin >= 2:
            sd *= .85
        confirm_yes = phi((margin - line) / max(sd, .35))
    else:
        current = cur[home] + cur[away] if kind == "TOTAL" else cur[tid]
        expected = current + (rate(home) + rate(away) if kind == "TOTAL" else rate(tid)) * rem
        already = current > line
        sd0 = SIG[sp][0] if kind == "TOTAL" else SIG[sp][2]
        confirm_yes = .999 if already else phi((expected - line) / max(sd0 * sqrt(frac), .35))
    orient = lambda p: p if side == "yes" else 1.0 - p
    confirmation = orient(confirm_yes)

    if f is not None:
        means = {home: number(f["home_mean"]), away: number(f["away_mean"])}
        cov = f["cov"]
        hv, av = number(cov[0][0]), number(cov[1][1])
        cv = number(cov[0][1])
        if hv < 0 or av < 0:
            raise ValueError("invalid forecast covariance")
        future = {i: means[i] * frac for i in (home, away)}
        if kind in ("GAME", "SPREAD"):
            mu = cur[tid] + future[tid] - cur[other] - future[other]
            var = (hv + av - 2 * cv) * frac
            p = orient(phi((mu - line) / sqrt(max(.01, var))))
        else:
            current = cur[home] + cur[away] if kind == "TOTAL" else cur[tid]
            mu = current + (future[home] + future[away] if kind == "TOTAL" else future[tid])
            var = ((hv + av + 2 * cv) if kind == "TOTAL" else hv if tid == home else av) * frac
            py = 1.0 if current > line else phi((mu - line) / sqrt(max(.01, var)))
            p = orient(py)
        return p, confirmation, "live:" + str(f["source"]), True

    # Preserve the existing near-locked fallback, which is based on live score and clock.
    p = confirmation
    ask = _ask(leg)
    if ask is None or p < .97 or p < ask - 1e-9:
        return None, confirmation, None, False
    locked = False
    if kind in ("TOTAL", "TEAMTOTAL"):
        locked = (already and side == "yes") or (side == "no" and frac <= .15 and p >= .98)
    else:
        cushion = (margin - line) if side == "yes" else (line - margin)
        late = {"NBA": 8, "NHL": 10, "NCAAB": 8, "NCAAF": 10}[sp]
        minimum = {"NBA": 10, "NHL": 2, "NCAAB": 10, "NCAAF": 14}[sp]
        huge = {"NBA": 25, "NHL": 4, "NCAAB": 24, "NCAAF": 28}[sp]
        locked = (rem <= late and cushion >= minimum) or (rem <= TOTAL[sp] * .35 and cushion >= huge and p >= .99)
    return (p, confirmation, "live:near-locked live game state", False) if locked else (None, confirmation, None, False)


def _ask(leg):
    from research.live_snipe.mandatory_model_gate import side_ask_of
    return side_ask_of(leg)


def prop_probability(ctx, leg, g, injuries):
    import numpy as np
    from scipy.stats import binom
    from research.live_snipe import mandatory_model_gate as mmg

    if g["sport"] != "NBA":
        raise ValueError("no live prop model for %s" % g["sport"])
    t = str(leg["ticker"]).upper()
    ser = t.split("-")[0]
    spec = PROPS.get(ser[len("KXNBA"):])
    if not spec:
        raise ValueError("unsupported live prop: %s" % ser)
    side = str(leg.get("side") or "yes").lower()
    if side != "yes":
        raise ValueError("player NO ceiling (standing rule)")
    if "designated as protected" not in str(leg.get("rules_secondary") or ""):
        raise ValueError("unprotected player prop")
    name = str(leg.get("player") or str(leg.get("title") or "").split(":")[0]).strip()
    if not name:
        raise ValueError("missing player")
    n = norm(name)
    # Read the newest forecast file for this date on every acceptance context.
    def load():
        files = [f for f in glob.glob(str(ROOT / "data/predictions" / ("nba_%s*.json" % g["day"])))
                 if not f.endswith(".provenance.json")]
        best = None
        for f in files:
            d = json.loads(Path(f).read_text())
            if d.get("league") not in (None, "nba") or d.get("date") not in (None, g["day"]):
                continue
            if not d.get("players") or not d.get("generated"):
                continue
            gen = mmg._ts(d["generated"])
            if gen is not None and (best is None or gen > best[0]):
                best = (gen, f, d)
        return best
    best = ctx.cached(("props", g["day"]), load)
    if not best:
        raise ValueError("no repository prop distribution")
    gen, path, d = best
    players = d["players"]
    hits = [p for k, p in players.items() if norm(p.get("display") or k) == n]
    if len(hits) != 1:
        raise ValueError("no unique player forecast")
    p = hits[0]
    projected = number(p.get("projected_minutes"), "projected minutes")
    adjusted_raw = p.get("projected_minutes_adjusted")
    adjusted = projected if adjusted_raw is None else number(adjusted_raw, "adjusted projected minutes")
    if projected < mmg.NBA_MIN_PROJECTED_MINUTES or adjusted < mmg.NBA_MIN_PROJECTED_MINUTES:
        raise ValueError("projected minutes below %.0f" % mmg.NBA_MIN_PROJECTED_MINUTES)
    if str(p.get("event_id") or "") != g["id"]:
        raise ValueError("player model game mismatch")
    if p.get("blowout_high") is True:
        raise ValueError("blowout_risk")
    for field in ("injury_status", "injury_raw_status", "injury_effective_status"):
        if re.search("restrict|limited minutes", str(p.get(field) or ""), re.I):
            raise ValueError("minutes restriction")

    current_inj = ctx.cached(("injuries", "NBA"), lambda: fetch(ESPN + PATHS["NBA"] + "/injuries"))
    if not isinstance(current_inj, dict) or not isinstance(current_inj.get("injuries"), list):
        raise ValueError("live injury feed unavailable")
    summary = g["summary"]
    for groups in (current_inj["injuries"], summary.get("injuries") or []):
        for group in groups:
            for i in group.get("injuries") or []:
                if norm((i.get("athlete") or {}).get("displayName")) == n:
                    st = str(i.get("status") or "")
                    if BAD.search(st):
                        raise ValueError("injury " + st)
                    comment = str(i.get("shortComment") or "") + " " + str(i.get("longComment") or "")
                    if RESTRICT.search(comment):
                        raise ValueError("minutes restriction")

    last = name.split()[-1].lower()
    plays = summary.get("plays")
    if not isinstance(plays, list):
        raise ValueError("live play-by-play unavailable")
    for play in plays:
        tx = str(play.get("text") or "")
        if re.search("injur|fouled out|ejected", tx, re.I) and (name.lower() in tx.lower() or last in tx.lower()):
            raise ValueError("injury/foul event during game")

    matches = []
    for team in (summary.get("boxscore") or {}).get("players") or []:
        for st in team.get("statistics") or []:
            for a in st.get("athletes") or []:
                if norm((a.get("athlete") or {}).get("displayName")) == n:
                    matches.append((a, str((team.get("team") or {}).get("id")),
                                    dict(zip(st.get("keys") or [], a.get("stats") or []))))
    if len(matches) != 1:
        raise ValueError("player not uniquely in boxscore")
    found, teamid, vals = matches[0]
    if found.get("active") is not True:
        raise ValueError("not currently on floor")
    if found.get("ejected") or found.get("didNotPlay"):
        raise ValueError("ejected or did not play")
    if teamid not in g["teams"]:
        raise ValueError("player boxscore team mismatch")
    on = bool(found.get("starter"))
    aid = str((found.get("athlete") or {}).get("id") or "")
    if not aid:
        raise ValueError("missing player id")
    seen = False
    for play in plays:
        if (play.get("type") or {}).get("text") == "Substitution":
            ps = play.get("participants") or []
            if len(ps) >= 2:
                inn = str((ps[0].get("athlete") or {}).get("id"))
                out = str((ps[1].get("athlete") or {}).get("id"))
                if inn == aid:
                    on, seen = True, True
                if out == aid:
                    on, seen = False, True
    if seen and not on:
        raise ValueError("substitution history shows bench")

    def value(k):
        raw = vals.get(k)
        if raw is None or str(raw).strip() in ("", "--", "-"):
            raise ValueError("missing current player statistic: " + k)
        v = number(str(raw).split(":")[0].split("-")[0], k)
        if v < 0:
            raise ValueError("invalid player statistic: " + k)
        return v

    minutes, fouls = value("minutes"), value("fouls")
    rem = g["remaining"]
    if rem <= 0:
        raise ValueError("no live game time remaining")
    elapsed = 48 - rem if g["period"] <= 4 else 48
    if fouls >= 4 or (g["period"] <= 2 and fouls >= 3) or (g["period"] == 1 and fouls >= 2):
        raise ValueError("foul trouble %s" % fouls)
    if elapsed >= 5 and minutes < elapsed * .58:
        raise ValueError("low current minutes %s/%.1f" % (minutes, elapsed))
    scores = [c["score"] for c in g["teams"].values()]
    if g["period"] >= 4 and abs(scores[0] - scores[1]) >= 15 and rem <= 8:
        raise ValueError("late blowout; starters may sit")
    stat = spec[1]
    if stat == "pra":
        current = value("points") + value("rebounds") + value("assists")
    elif stat == "stocks":
        current = value("steals") + value("blocks")
    else:
        current = value(stat)

    tail = t.split("-")[-1]
    if not tail.isdigit():
        raise ValueError("no numeric prop line")
    rung = int(tail)
    if leg.get("floor_strike") is not None and abs(number(leg["floor_strike"]) - (rung - .5)) > 1e-6:
        raise ValueError("prop threshold mismatch")
    raw_pmf = ((p.get("markets") or {}).get(spec[0]) or {}).get("pmf")
    if not raw_pmf:
        raise ValueError("no repository prop distribution")
    pmf = np.asarray(raw_pmf, dtype=float)
    if pmf.ndim != 1 or not np.all(np.isfinite(pmf)) or np.any(pmf < 0) or pmf.sum() <= 0:
        raise ValueError("invalid prop distribution")
    pmf = pmf / pmf.sum()
    if current >= rung:
        prob = 1.0
    else:
        exposure = adjusted if adjusted > 0 else projected
        expected = max(0.0, min(rem, exposure * rem / 48.0,
                                exposure - minutes if exposure > minutes else exposure * rem / 48.0))
        frac = round(min(1.0, max(0.0, expected / exposure)), 3)
        if frac >= .999999:
            dist = pmf
        elif frac <= 0:
            dist = np.asarray([1.0])
        else:
            idx = np.arange(len(pmf))
            dist = np.zeros(len(pmf))
            for k in np.flatnonzero(pmf > 1e-10):
                dist[:k + 1] += pmf[k] * binom.pmf(idx[:k + 1], k, frac)
            dist /= dist.sum()
        allowance = int(rung - 1 - current)
        under = float(dist[:allowance + 1].sum()) if allowance >= 0 else 0.0
        prob = min(1.0, max(0.0, 1.0 - under))
    info = {"player": name, "projected_minutes": projected, "current_minutes": minutes,
            "on_floor": True, "player_current": current}
    return prob, gen.isoformat(), "live:" + str(Path(path).relative_to(ROOT)), info
