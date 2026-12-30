"""Verified college start times and in-house model inputs for NCAAB and NCAAF game lines."""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping, Optional

ROOT = Path(__file__).resolve().parents[2]
COLLEGE_GAME_SERIES = {
    "KXNCAAMBGAME": "NCAAB", "KXNCAAMBSPREAD": "NCAAB", "KXNCAAMBTOTAL": "NCAAB",
    "KXNCAAFGAME": "NCAAF", "KXNCAAFSPREAD": "NCAAF", "KXNCAAFTOTAL": "NCAAF",
    "KXNCAAFTEAMTOTAL": "NCAAF",
}
ESPN = {"ncaab": "basketball/mens-college-basketball", "ncaaf": "football/college-football"}
_REMOTE: dict = {}


def ts(value) -> Optional[datetime]:
    if value is None:
        return None
    try:
        d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo is not None else None


def prob(value) -> Optional[float]:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and 0.0 <= v <= 1.0 else None


def college_sport(leg: Mapping[str, Any]) -> Optional[str]:
    t = str(leg.get("ticker") or leg.get("market_ticker") or "")
    return COLLEGE_GAME_SERIES.get(t.split("-")[0].upper())


def model(leg: Mapping[str, Any], now: Optional[datetime] = None, max_age_h: float = 24.0) -> tuple:
    """Return (model dict or None, error or None). Never substitutes a market price."""
    now = now or datetime.now(timezone.utc)
    sport = college_sport(leg)
    if not sport:
        return None, "not a supported college game line"
    try:
        from research.live_snipe import game_line_model as glm
        probe = dict(leg, sport=sport)
        m = glm.game_model_lookup(probe)
    except Exception as exc:
        return None, "no in-house game model_p (%s: %s)" % (type(exc).__name__, exc)
    if not m or prob(m.get("model_p")) is None:
        return None, "no in-house game model_p"
    generated = ts(m.get("generated"))
    if generated is None:
        return None, "in-house game model undated"
    age = (now - generated).total_seconds() / 3600.0
    if age > max_age_h:
        return None, "stale in-house game model (%.1fh old)" % age
    if age < -5.0 / 60.0:
        return None, "in-house game model timestamp is in the future"
    return dict(m, model_p=prob(m["model_p"])), None


def _load(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def _events(sport: str, day: str, repo: Path, allow_fetch: bool) -> list:
    key = sport.lower()
    root = Path(repo) / "research" / "availability" / "snapshots"
    prev = (datetime.fromisoformat(day).date() - timedelta(days=1)).isoformat()
    files = []
    for folder, pattern in ((root / day, key + "_sb_*PT.json"), (root / prev, key + "_tmrw_sb_*PT.json")):
        if folder.is_dir():
            files.extend(folder.glob(pattern))
    # Oldest first so newer snapshots replace earlier values.
    files.sort(key=lambda p: p.stat().st_mtime)
    out = []
    for p in files:
        d = _load(p)
        if isinstance(d, dict):
            out.extend(e for e in (d.get("events") or []) if isinstance(e, dict))
    if allow_fetch:
        ck = (key, day)
        if ck not in _REMOTE:
            try:
                from research.live_snipe import game_line_model as glm
                url = "https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard?dates=%s&limit=500" % (
                    ESPN[key], day.replace("-", ""))
                if key == "ncaaf":
                    url += "&groups=80"
                elif key == "ncaab":
                    url += "&groups=50"
                _REMOTE[ck] = glm._get(url, timeout=10).get("events") or []
            except Exception:
                _REMOTE[ck] = []
        out.extend(_REMOTE[ck])
    return out


class StartTimes:
    """Look up real scheduled starts from ESPN data; never use Kalshi occurrence_datetime."""

    def __init__(self, repo: Path = ROOT):
        self.repo = Path(repo)
        self.cache: dict = {}
        self.ncaab_map = None

    def _match(self, sport: str, day: str, code: str, allow_fetch: bool) -> Optional[dict]:
        ck = (sport, day, allow_fetch)
        if ck not in self.cache:
            self.cache[ck] = _events(sport, day, self.repo, allow_fetch)
        aliases = {"UTA": {"UTA", "UTAH"}, "UTAH": {"UTA", "UTAH"}, "NO": {"NO", "NOP"}}
        matches = {}
        for e in self.cache[ck]:
            comp = (e.get("competitions") or [{}])[0]
            teams = {}
            for c in comp.get("competitors") or []:
                ab = str((c.get("team") or {}).get("abbreviation") or "").upper()
                if ab:
                    teams[c.get("homeAway")] = aliases.get(ab, {ab})
            hit = any(code == a + h for a in teams.get("away", ()) for h in teams.get("home", ()))
            if hit:
                state = ((comp.get("status") or e.get("status") or {}).get("type") or {}).get("state")
                start = ts(e.get("date") or comp.get("date"))
                if start is not None:
                    matches[str(e.get("id"))] = {"start": start.isoformat(), "state": state,
                                                 "source": "espn_scoreboard"}
        return next(iter(matches.values())) if len(matches) == 1 else None

    def get(self, leg: Mapping[str, Any]) -> Optional[dict]:
        from research.live_snipe import game_line_model as glm
        t = str(leg.get("ticker") or leg.get("market_ticker") or "")
        parts = t.split("-")
        if len(parts) < 2:
            return None
        ser = parts[0].upper()
        sport = "NCAAB" if ser.startswith("KXNCAAMB") else "NCAAF" if ser.startswith("KXNCAAF") else None
        if sport is None:
            return None
        p = glm.parse_ticker(t)
        if not p:
            return None
        code = p["code"]
        # Full-game lookups below use the complete event code after the date.
        code = parts[1][7:]
        if sport == "NCAAB":
            if self.ncaab_map is None:
                self.ncaab_map = _load(self.repo / "research/ncaab/capture/event_game_map.json") or {}
            m = self.ncaab_map.get(parts[1]) or {}
            start = ts(m.get("start_utc"))
            if start is not None:
                return {"start": start.isoformat(), "state": None, "source": "ncaab_event_game_map"}
        local = self._match(sport, p["day"], code, False)
        if local:
            return local
        if self.repo.resolve() == ROOT.resolve():
            return self._match(sport, p["day"], code, True)
        return None


NCAAB_TOTAL_WATCH = (
    "NCAAB game-total NO is a watch item: Dec 28-29 model-passing NCAAB totals hit 83.3%; "
    "each leg must pass the mandatory model gate."
)
