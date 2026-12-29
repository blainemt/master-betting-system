"""BP-88: vetted independent extreme tail-total NO boosters for protected parlays.

Grok Bot Dec 26 2026 4:54 PM PT (ask-46azzt), following Blaine's slip J433D7LNP
(46 legs -> $1,058.82): pair Protected Picks (*PROT) YES player floors with
independent extreme tail-total NO legs (e.g. KXNHLTOTAL NO Over 9.5). Each booster
comes from a game that has no other leg on the ticket, so it adds multiplicative
payout credit with no same-game correlation haircut and no single-player injury risk.

Read-only: loads saved local files only (no network, no orders, no DB writes).

Ticker format (verified against logged receipts): the integer suffix N of a
KXNHLTOTAL / KXNBATOTAL / KXNFLTOTAL market is the "N+" rung, i.e. Over (N - 0.5).
KXNHLTOTAL-26DEC26CBJWSH-10 = Over 9.5 goals, -11 = Over 10.5;
KXNBATOTAL-...-256 = Over 255.5 points; KXNFLTOTAL-...-59 = Over 58.5 points.
"""
from __future__ import annotations

import csv
import gzip
import json
import math
import re
import statistics
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence, Union

REPO_ROOT = Path(__file__).resolve().parents[2]

TAIL_TOTAL_SERIES = {"KXNHLTOTAL": "nhl", "KXNBATOTAL": "nba", "KXNFLTOTAL": "nfl"}

# ---- NHL thresholds
NHL_MIN_RUNG = 10                 # Over 9.5 (-10) or higher; lower rungs fail closed
NHL_MAX_CONSENSUS_TOTAL = 6.0     # consensus game total must be <= 6.0
NHL_XG_RAPM_MAX_COMBINED = 0.05   # Evolving-Hockey RAPM-scale combined xGF+xGA (both teams)
NHL_XG_RATE_MAX_COMBINED = 11.0   # absolute per-60 scale (both teams' xGF/60 + xGA/60)
NHL_XG_TOP_N_SHOOTOUT = 5         # top-5 highest-event matchups on the slate are vetoed
NHL_REF_MAX_Z = 1.0               # crew pp_opp_z / pim_z at or above this = high-penalty crew
NHL_REF_MAX_PP_OPP_IDX = 0.15     # crew PP-opportunity index per game above league avg
NHL_REF_MAX_PIM_IDX = 0.75        # crew PIM index per game above league avg
NHL_BACKUP_GP_SHARE = 0.50       # goalie GP < 40% of the team's top goalie GP => backup
NHL_MIN_SIDE_ASK = 0.85
NHL_MIN_MODEL_P = 0.80

# ---- NBA / NFL thresholds
NBA_MIN_LINE = 255.5
NBA_MIN_MARGIN = 25.0             # line - consensus_total
NBA_MIN_SIDE_ASK = 0.90
NBA_MIN_MODEL_P = 0.90
NBA_FAST_PACE_Z = 1.0             # crew pace_z at/above => fast-pace veto
NBA_OT_TRAP_MAX_SPREAD = 3.0      # |consensus spread| <= 3 => OT-trap veto
NFL_MIN_LINE = 58.5
NFL_MIN_MARGIN = 12.0
NFL_MIN_SIDE_ASK = 0.90
NFL_MIN_MODEL_P = 0.90

MAX_SPREAD = 0.04                 # BP-87 guardrail: side spread <= 4c
EPS = 1e-9

_MONTHS = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
           "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
_EVENT_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})(?:\d{4})?([A-Z]+)$")

NHL_TEAMS = frozenset({
    "ANA", "BOS", "BUF", "CAR", "CBJ", "CGY", "CHI", "COL", "DAL", "DET", "EDM",
    "FLA", "LA", "MIN", "MTL", "NJ", "NSH", "NYI", "NYR", "OTT", "PHI", "PIT",
    "SEA", "SJ", "STL", "TB", "TOR", "UTA", "VAN", "VGK", "WPG", "WSH",
})
NBA_TEAMS = frozenset({
    "ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GSW", "HOU",
    "IND", "LAC", "LAL", "MEM", "MIA", "MIL", "MIN", "NOP", "NYK", "OKC", "ORL",
    "PHI", "PHX", "POR", "SAC", "SAS", "TOR", "UTA", "WAS",
})
NFL_TEAMS = frozenset({
    "ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN", "DET",
    "GB", "HOU", "IND", "JAX", "KC", "LV", "LAC", "LAR", "MIA", "MIN", "NE",
    "NO", "NYG", "NYJ", "PHI", "PIT", "SEA", "SF", "TB", "TEN", "WAS",
})
TEAM_ALIASES = {
    "nhl": {"SJS": "SJ", "LAK": "LA", "TBL": "TB", "NJD": "NJ", "WAS": "WSH", "L.A": "LA",
            "S.J": "SJ", "T.B": "TB", "N.J": "NJ", "UTAH": "UTA", "VEG": "VGK", "CLB": "CBJ"},
    "nba": {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA", "WSH": "WAS",
            "BK": "BKN", "PHO": "PHX", "CHO": "CHA"},
    "nfl": {"LAR": "LAR", "LA": "LAR", "WSH": "WAS", "JAC": "JAX", "ARZ": "ARI", "BLT": "BAL",
            "CLV": "CLE", "HST": "HOU", "SD": "LAC", "OAK": "LV", "STL": "LAR"},
}
_TEAMS = {"nhl": NHL_TEAMS, "nba": NBA_TEAMS, "nfl": NFL_TEAMS}

NHL_TEAM_NAMES = {
    "anaheim ducks": "ANA", "boston bruins": "BOS", "buffalo sabres": "BUF",
    "carolina hurricanes": "CAR", "columbus blue jackets": "CBJ", "calgary flames": "CGY",
    "chicago blackhawks": "CHI", "colorado avalanche": "COL", "dallas stars": "DAL",
    "detroit red wings": "DET", "edmonton oilers": "EDM", "florida panthers": "FLA",
    "los angeles kings": "LA", "minnesota wild": "MIN", "montreal canadiens": "MTL",
    "new jersey devils": "NJ", "nashville predators": "NSH", "new york islanders": "NYI",
    "new york rangers": "NYR", "ottawa senators": "OTT", "philadelphia flyers": "PHI",
    "pittsburgh penguins": "PIT", "seattle kraken": "SEA", "san jose sharks": "SJ",
    "st louis blues": "STL", "tampa bay lightning": "TB", "toronto maple leafs": "TOR",
    "utah hockey club": "UTA", "utah mammoth": "UTA", "vancouver canucks": "VAN",
    "vegas golden knights": "VGK", "winnipeg jets": "WPG", "washington capitals": "WSH",
}
NBA_TEAM_NAMES = {
    "atlanta hawks": "ATL", "boston celtics": "BOS", "brooklyn nets": "BKN",
    "charlotte hornets": "CHA", "chicago bulls": "CHI", "cleveland cavaliers": "CLE",
    "dallas mavericks": "DAL", "denver nuggets": "DEN", "detroit pistons": "DET",
    "golden state warriors": "GSW", "houston rockets": "HOU", "indiana pacers": "IND",
    "los angeles clippers": "LAC", "la clippers": "LAC", "los angeles lakers": "LAL",
    "memphis grizzlies": "MEM", "miami heat": "MIA", "milwaukee bucks": "MIL",
    "minnesota timberwolves": "MIN", "new orleans pelicans": "NOP", "new york knicks": "NYK",
    "oklahoma city thunder": "OKC", "orlando magic": "ORL", "philadelphia 76ers": "PHI",
    "phoenix suns": "PHX", "portland trail blazers": "POR", "sacramento kings": "SAC",
    "san antonio spurs": "SAS", "toronto raptors": "TOR", "utah jazz": "UTA",
    "washington wizards": "WAS",
}
NFL_TEAM_NAMES = {
    "arizona cardinals": "ARI", "atlanta falcons": "ATL", "baltimore ravens": "BAL",
    "buffalo bills": "BUF", "carolina panthers": "CAR", "chicago bears": "CHI",
    "cincinnati bengals": "CIN", "cleveland browns": "CLE", "dallas cowboys": "DAL",
    "denver broncos": "DEN", "detroit lions": "DET", "green bay packers": "GB",
    "houston texans": "HOU", "indianapolis colts": "IND", "jacksonville jaguars": "JAX",
    "kansas city chiefs": "KC", "las vegas raiders": "LV", "los angeles chargers": "LAC",
    "los angeles rams": "LAR", "miami dolphins": "MIA", "minnesota vikings": "MIN",
    "new england patriots": "NE", "new orleans saints": "NO", "new york giants": "NYG",
    "new york jets": "NYJ", "philadelphia eagles": "PHI", "pittsburgh steelers": "PIT",
    "seattle seahawks": "SEA", "san francisco 49ers": "SF", "tampa bay buccaneers": "TB",
    "tennessee titans": "TEN", "washington commanders": "WAS",
}
_TEAM_NAMES = {"nhl": NHL_TEAM_NAMES, "nba": NBA_TEAM_NAMES, "nfl": NFL_TEAM_NAMES}

# Player-prop series (a YES leg on one of these needs *PROT in protected builds).
PLAYER_PROP_SERIES = frozenset({
    "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBASTL", "KXNBABLK", "KXNBAPRA",
    "KXNBAPR", "KXNBAPA", "KXNBARA", "KXNBASTOCK", "KXNBADD", "KXNBATD",
    "KXNHLPTS", "KXNHLGOAL", "KXNHLAST", "KXNHLSOG", "KXNHLATGS", "KXNHLSAVES",
    "KXNFLPASSYDS", "KXNFLPASSCOMP", "KXNFLPASSINT", "KXNFLPASSTDS", "KXNFLRSHYDS",
    "KXNFLRECYDS", "KXNFLREC", "KXNFLANYTD", "KXNFL2TD", "KXNFLTD", "KXNFLFIRSTTD",
})
_GAME_LEVEL_SUFFIXES = ("GAME", "SPREAD", "TOTAL", "TEAMTOTAL", "1H", "1Q", "F5")


# ------------------------------------------------------------------ helpers

def _num(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _ascii(s: Any) -> str:
    t = unicodedata.normalize("NFKD", str(s or ""))
    return "".join(c for c in t if not unicodedata.combining(c))


def _norm_name(s: Any) -> str:
    t = _ascii(s).lower()
    t = re.sub(r"\(.*?\)", " ", t)
    t = re.sub(r"[^a-z ]+", " ", t)
    return " ".join(t.split())


def leg_ticker(leg: Mapping[str, Any]) -> str:
    return str(leg.get("ticker") or leg.get("market_ticker") or "").upper()


def leg_side(leg: Mapping[str, Any]) -> str:
    return str(leg.get("side") or "").strip().lower()


def leg_series(leg: Mapping[str, Any]) -> str:
    s = leg.get("series") or leg.get("series_ticker")
    if s:
        return str(s).upper()
    t = leg_ticker(leg)
    return t.split("-")[0] if t else ""


def base_series(leg_or_series: Any) -> str:
    s = leg_series(leg_or_series) if isinstance(leg_or_series, Mapping) else str(leg_or_series or "").upper()
    if "-" in s:
        s = s.split("-")[0]
    return s[:-4] if s.endswith("PROT") and len(s) > 4 else s


def is_prot(leg: Mapping[str, Any]) -> bool:
    if leg.get("protected_picks") is True:
        return True
    return "PROT" in leg_series(leg) or leg_ticker(leg).split("-")[0].endswith("PROT")


def tail_total_sport(leg: Mapping[str, Any]) -> Optional[str]:
    return TAIL_TOTAL_SERIES.get(base_series(leg))


def is_tail_total_series_leg(leg: Mapping[str, Any]) -> bool:
    return tail_total_sport(leg) is not None


def event_code(leg: Mapping[str, Any]) -> Optional[str]:
    for name in ("ticker", "market_ticker", "event_ticker", "event"):
        v = leg.get(name)
        if isinstance(v, str) and v.upper().startswith("KX") and "-" in v:
            parts = v.upper().split("-")
            if len(parts) >= 2 and parts[1]:
                return parts[1]
    gk = leg.get("game_key")
    return str(gk).upper() if gk else None


def event_date(code: Optional[str]) -> Optional[date]:
    m = _EVENT_RE.match(code or "")
    if not m or m.group(2) not in _MONTHS:
        return None
    try:
        return date(2000 + int(m.group(1)), _MONTHS[m.group(2)], int(m.group(3)))
    except ValueError:
        return None


def norm_team(team: Any, sport: str) -> str:
    t = str(team or "").strip().upper()
    return TEAM_ALIASES.get(sport, {}).get(t, t)


def split_teams(code: Optional[str], sport: Optional[str] = None) -> tuple:
    """(away, home) from a Kalshi event code, normalized. () when ambiguous."""
    m = _EVENT_RE.match(code or "")
    if not m:
        return ()
    s = m.group(4)
    sports = [sport] if sport in _TEAMS else ["nhl", "nba", "nfl"]
    found = []
    for sp in sports:
        teams = set(_TEAMS[sp]) | set(TEAM_ALIASES[sp].values())
        alias = TEAM_ALIASES[sp]
        splits = []
        for i in range(2, len(s) - 1):
            a, h = alias.get(s[:i], s[:i]), alias.get(s[i:], s[i:])
            if a in teams and h in teams and a != h:
                splits.append((a, h))
        if len(splits) == 1:
            found.append(splits[0])
    uniq = list(dict.fromkeys(found))
    return uniq[0] if len(uniq) == 1 else ()


def game_identity(leg: Mapping[str, Any]) -> Optional[str]:
    """Sport-agnostic game id 'YYYY-MM-DD:AWAY@HOME' (alias-normalized), so a core
    player prop and a total on the same game compare equal."""
    code = event_code(leg)
    d = event_date(code)
    series = leg_series(leg)
    sport = None
    for sp in ("nhl", "nba", "nfl"):
        if series.startswith({"nhl": "KXNHL", "nba": "KXNBA", "nfl": "KXNFL"}[sp]):
            sport = sp
    teams = split_teams(code, sport)
    if d and teams:
        return f"{d.isoformat()}:{teams[0]}@{teams[1]}"
    if code:
        return code
    gk = leg.get("game_key") or leg.get("game")
    return str(gk).upper() if gk else None


def total_rung(leg: Mapping[str, Any]) -> Optional[float]:
    """The 'N+' rung of a total market: integer ticker suffix, else thresh/threshold,
    else line + 0.5."""
    parts = leg_ticker(leg).split("-")
    if len(parts) >= 3:
        v = _num(parts[-1])
        if v is not None:
            return v
    for f in ("thresh", "threshold"):
        v = _num(leg.get(f))
        if v is not None:
            return v
    for f in ("line", "strike", "total_line"):
        v = _num(leg.get(f))
        if v is not None and v > 0:
            return v + 0.5 if abs(abs(v - round(v)) - 0.5) < 1e-9 else v
    for f in ("title", "yes_sub_title", "sub", "player"):
        v = leg.get(f)
        if isinstance(v, str):
            m = re.search(r"[Oo]ver\s+(\d+(?:\.\d+)?)", v)
            if m:
                return float(m.group(1)) + 0.5
    return None


def total_line(leg: Mapping[str, Any]) -> Optional[float]:
    r = total_rung(leg)
    return None if r is None else r - 0.5


def _side_ask(leg: Mapping[str, Any]) -> Optional[float]:
    for f in ("side_ask", "ask", "ask_at_place"):
        v = _num(leg.get(f))
        if v is not None:
            return v
    return None


def _side_bid(leg: Mapping[str, Any]) -> Optional[float]:
    v = _num(leg.get("side_bid"))
    if v is not None:
        return v
    if leg_side(leg) == "yes":
        return _num(leg.get("bid"))
    return None


def _model_p(leg: Mapping[str, Any]) -> Optional[float]:
    return _num(leg.get("model_p"))


def _p_cal(leg: Mapping[str, Any]) -> Optional[float]:
    for f in ("p_cal", "cal_p", "model_p_cal"):
        v = _num(leg.get(f))
        if v is not None:
            return v
    return None


def hit_prob(leg: Mapping[str, Any]) -> float:
    for v in (_p_cal(leg), _model_p(leg)):
        if v is not None:
            return v
    return -1.0


def is_player_prop(leg: Mapping[str, Any]) -> bool:
    base = base_series(leg)
    if base in PLAYER_PROP_SERIES:
        return True
    if any(base.endswith(sfx) for sfx in _GAME_LEVEL_SUFFIXES):
        return False
    parts = leg_ticker(leg).split("-")
    if len(parts) >= 4:
        return True
    return bool(leg.get("player")) and str(leg.get("market") or "").lower().startswith("prop")


# ------------------------------------------------------------------ results

@dataclass
class BoosterVerdict:
    ticker: str
    sport: Optional[str]
    game: Optional[str]
    ok: bool
    reasons: list = field(default_factory=list)
    details: dict = field(default_factory=dict)
    leg: Optional[dict] = None

    def to_dict(self) -> dict:
        return {"ticker": self.ticker, "sport": self.sport, "game": self.game, "ok": self.ok,
                "reasons": list(self.reasons), "details": dict(self.details)}


# ------------------------------------------------------------------ loaders (read-only)

def _read_json(p: Path) -> Any:
    try:
        if p.suffix == ".gz":
            with gzip.open(p, "rt", encoding="utf-8") as fh:
                return json.load(fh)
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _dates(slate_dates: Union[Any, Sequence[Any]]) -> list:
    if isinstance(slate_dates, (str, date, datetime)) or not isinstance(slate_dates, Sequence):
        slate_dates = [slate_dates]
    out = []
    for d in slate_dates:
        if isinstance(d, datetime):
            out.append(d.date())
        elif isinstance(d, date):
            out.append(d)
        elif isinstance(d, str) and d.strip():
            try:
                out.append(date.fromisoformat(d.strip()[:10]))
            except ValueError:
                pass
    return sorted(set(out))


def _team_from_any(value: Any, sport: str) -> Optional[str]:
    if not value:
        return None
    s = str(value).strip()
    nm = _TEAM_NAMES[sport].get(_ascii(s).lower().replace(".", ""))
    if nm:
        return nm
    t = norm_team(s, sport)
    if t in _TEAMS[sport]:
        return t
    return None


def _pair_key(away: Any, home: Any, sport: str) -> Optional[str]:
    a, h = _team_from_any(away, sport), _team_from_any(home, sport)
    if a and h:
        return f"{a}@{h}"
    return None


def _index_lookup(index: Optional[Mapping[str, Any]], leg_or_code: Any, sport: str) -> Optional[Any]:
    """Find a game record in a mapping keyed by 'AWAY@HOME', event code, or game id."""
    if not index:
        return None
    if isinstance(leg_or_code, Mapping):
        code = event_code(leg_or_code)
    else:
        code = str(leg_or_code or "").upper()
        if "-" in code:
            code = code.split("-")[1]
    teams = split_teams(code, sport)
    norm: dict = {}
    for k, v in index.items():
        kk = str(k).upper().replace(" ", "")
        norm[kk] = v
        parts = [p for p in re.split(r"[:|]", kk) if p]
        for p in parts:
            if "@" in p:
                a, _, h = p.partition("@")
                pk = _pair_key(a, h, sport)
                if pk:
                    norm.setdefault(pk, v)
        if isinstance(v, Mapping) and v.get("away") and v.get("home"):
            pk = _pair_key(v.get("away"), v.get("home"), sport)
            if pk:
                norm.setdefault(pk, v)
    if code and code in norm:
        return norm[code]
    if teams:
        pk = f"{teams[0]}@{teams[1]}"
        if pk in norm:
            return norm[pk]
        for kk, v in norm.items():
            if kk.endswith(teams[0] + teams[1]):
                return v
    return None


def load_nhl_goalie_confirmations(slate_dates, repo_root: Optional[Union[str, Path]] = None) -> dict:
    """Reuse the BP-85 local goalie loader (near-tip sidecar + DailyFaceoff pregame page)."""
    from research.live_snipe import preplacement_gate as g
    dates = _dates(slate_dates)
    try:
        return g.load_repo_nhl_goalies(dates, repo_root)
    except Exception:
        return {}


def load_goalie_roles(slate_dates=None, repo_root: Optional[Union[str, Path]] = None) -> dict:
    """Starter/backup role per NHL goalie from Evolving-Hockey goalie GP.

    Returns {team: {norm_goalie_name: {"gp", "team_top_gp", "role"}}} where role is
    'starter' when GP >= NHL_BACKUP_GP_SHARE * team top GP, else 'backup'."""
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    base = root / "data" / "_guardian_paid_feeds" / "evolving_hockey"
    files: list = []
    want = [d.isoformat() for d in _dates(slate_dates)] if slate_dates else []
    if base.is_dir():
        for ds in want:
            files += sorted((base / ds).glob("EH_gar_gl_stats_regular_*.csv")) if (base / ds).is_dir() else []
        if not files:
            files = sorted(base.glob("*/EH_gar_gl_stats_regular_*.csv"))[-1:]
    out: dict = {}
    for p in files[-1:]:
        try:
            with p.open(newline="", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
        except Exception:
            continue
        by_team: dict = {}
        for r in rows:
            team = norm_team(str(r.get("Team") or "").replace(".", ""), "nhl")
            gp = _num(r.get("GP"))
            if not team or gp is None:
                continue
            by_team.setdefault(team, []).append((_norm_name(r.get("Player")), gp))
        for team, lst in by_team.items():
            top = max(gp for _, gp in lst)
            out[team] = {nm: {"gp": gp, "team_top_gp": top,
                              "role": "starter" if gp + EPS >= NHL_BACKUP_GP_SHARE * top else "backup"}
                         for nm, gp in lst}
        out["_source"] = str(p)
    return out


def load_evolving_hockey_xg(slate_dates=None, repo_root: Optional[Union[str, Path]] = None) -> dict:
    """Team Evolving-Hockey xGF/60 and xGA/60 (TOI-weighted mean of skater RAPM on-ice
    rates) from data/_guardian_paid_feeds/evolving_hockey/<date>/EH_rapm_sk_stats_ev_regular_*.csv.

    Returns {team: {"xgf", "xga", "scale": "rapm"}, "_source": path}."""
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    base = root / "data" / "_guardian_paid_feeds" / "evolving_hockey"
    files: list = []
    if base.is_dir():
        for ds in ([d.isoformat() for d in _dates(slate_dates)] if slate_dates else []):
            if (base / ds).is_dir():
                files += sorted((base / ds).glob("EH_rapm_sk_stats_ev_regular_*.csv"))
        if not files:
            files = sorted(base.glob("*/EH_rapm_sk_stats_ev_regular_*.csv"))[-1:]
    out: dict = {}
    for p in files[-1:]:
        acc: dict = {}
        try:
            with p.open(newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    team = norm_team(str(r.get("Team") or "").replace(".", ""), "nhl")
                    toi = _num(r.get("TOI"))
                    xf, xa = _num(r.get("xGF/60")), _num(r.get("xGA/60"))
                    if not team or not toi or xf is None or xa is None:
                        continue
                    a = acc.setdefault(team, [0.0, 0.0, 0.0])
                    a[0] += toi
                    a[1] += xf * toi
                    a[2] += xa * toi
        except Exception:
            continue
        for team, (toi, xf, xa) in acc.items():
            if toi > 0:
                out[team] = {"xgf": xf / toi, "xga": xa / toi, "scale": "rapm"}
        if out:
            out["_source"] = str(p)
    return out


def _consensus_from_scoreboard(p: Path, sport: str, out: dict) -> None:
    d = _read_json(p)
    if not isinstance(d, Mapping):
        return
    for e in d.get("events") or []:
        try:
            c = (e.get("competitions") or [{}])[0]
            comps = c.get("competitors") or []
            home = next((x for x in comps if x.get("homeAway") == "home"), None)
            away = next((x for x in comps if x.get("homeAway") == "away"), None)
            if not home or not away:
                continue
            pk = _pair_key((away.get("team") or {}).get("abbreviation"),
                           (home.get("team") or {}).get("abbreviation"), sport)
            if not pk:
                continue
            ou = None
            spread = None
            for o in c.get("odds") or []:
                ou = _num(o.get("overUnder"))
                spread = _num(o.get("spread"))
                if ou is not None:
                    break
            if ou is None:
                continue
            rec = {"total": ou, "spread": spread, "source": str(p), "books": 1}
            out.setdefault(sport, {})[pk] = rec  # later (newer) files overwrite
        except Exception:
            continue


def load_consensus_totals(slate_dates, repo_root: Optional[Union[str, Path]] = None,
                          sports: Sequence[str] = ("nhl", "nba", "nfl")) -> dict:
    """Consensus game totals from saved local snapshots.

    Sources, newest wins: Odds API game snapshots (median across books, market
    'totals') in data/odds_api_historical/game_snapshots/sport=<sport>/, then ESPN
    scoreboard DraftKings over/under in research/availability/snapshots/<date>/ and
    research/nhl/pregame_<date>/. Returns {sport: {"AWAY@HOME": {"total", ...}}}."""
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    out: dict = {sp: {} for sp in sports}
    for d in _dates(slate_dates):
        ds = d.isoformat()
        for sp in sports:
            snap_dir = root / "data" / "odds_api_historical" / "game_snapshots" / f"sport={sp}"
            if snap_dir.is_dir():
                files = []
                for delta in (-1, 0, 1):
                    dd = (d + timedelta(days=delta)).strftime("%Y%m%d")
                    files += list(snap_dir.glob(f"snap_{dd}T*.parquet"))
                files = sorted(files)
                if files:
                    try:
                        import pandas as pd  # optional dependency
                        df = pd.concat([pd.read_parquet(f) for f in files[-12:]], ignore_index=True)
                        df = df[df["market"].astype(str) == "totals"]
                        df = df.sort_values("snapshot_ts")
                        per_game: dict = {}
                        for _, r in df.iterrows():
                            ct = str(r.get("commence_time") or "")
                            pk = _pair_key(r.get("away_team"), r.get("home_team"), sp)
                            pt = _num(r.get("point"))
                            if not pk or pt is None:
                                continue
                            # keep the game if it starts on the slate date (UTC or US-local)
                            if ct[:10] not in {ds, (d + timedelta(days=1)).isoformat()}:
                                continue
                            per_game.setdefault(pk, {})[str(r.get("bookmaker"))] = pt
                        for pk, books in per_game.items():
                            vals = list(books.values())
                            if vals:
                                out[sp][pk] = {"total": float(statistics.median(vals)),
                                               "books": len(vals), "source": "odds_api_median"}
                    except Exception:
                        pass
        snap = root / "research" / "availability" / "snapshots" / ds
        if snap.is_dir():
            for sp in sports:
                for p in sorted(snap.glob(f"{sp}_sb_*.json")):
                    m = re.search(r"_sb_(?:(\d{8})_)?(\d{4})PT\.json$", p.name)
                    if m and m.group(1) and m.group(1) != d.strftime("%Y%m%d"):
                        continue  # next-day scoreboard saved in this folder
                    _consensus_from_scoreboard(p, sp, out)
        if "nhl" in sports:
            p = root / "research" / "nhl" / f"pregame_{ds}" / f"espn_scoreboard_{d.strftime('%m%d')}.json"
            if p.exists():
                _consensus_from_scoreboard(p, "nhl", out)
    return out


def load_nhl_referee_crews(slate_dates, repo_root: Optional[Union[str, Path]] = None) -> dict:
    """NHL referee crews + crew penalty indices from research/context/<date>.json.

    Returns {"AWAY@HOME": {"referees", "pp_opp_idx_per_game", "pp_opp_z",
    "pim_idx_per_game", "pim_z", "source"}}."""
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    out: dict = {}
    for d in _dates(slate_dates):
        for p in (root / "research" / "context" / f"{d.isoformat()}.json",
                  root / "research" / "matchup_features" / "from_officials_context" / f"{d.isoformat()}.json"):
            if not p.exists():
                continue
            data = _read_json(p)
            if not isinstance(data, Mapping):
                continue
            for k, gm in (data.get("games") or {}).items():
                if not str(k).upper().startswith("NHL:") or not isinstance(gm, Mapping):
                    continue
                pk = _pair_key(gm.get("away"), gm.get("home"), "nhl")
                if not pk:
                    continue
                off = gm.get("officials") if isinstance(gm.get("officials"), Mapping) else {}
                idx = off.get("crew_index_asof") if isinstance(off.get("crew_index_asof"), Mapping) else {}
                out[pk] = {
                    "referees": list(off.get("referees") or []),
                    "pp_opp_idx_per_game": _num(idx.get("pp_opp_idx_per_game")),
                    "pp_opp_z": _num(idx.get("pp_opp_z")),
                    "pim_idx_per_game": _num(idx.get("pim_idx_per_game")),
                    "pim_z": _num(idx.get("pim_z")),
                    "source": str(p),
                }
    return out


def load_nba_context(slate_dates, repo_root: Optional[Union[str, Path]] = None) -> dict:
    """NBA crew pace index from research/context/<date>.json: {"AWAY@HOME": {"pace_z"}}."""
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    out: dict = {}
    for d in _dates(slate_dates):
        p = root / "research" / "context" / f"{d.isoformat()}.json"
        data = _read_json(p) if p.exists() else None
        if not isinstance(data, Mapping):
            continue
        for k, gm in (data.get("games") or {}).items():
            if not str(k).upper().startswith("NBA:") or not isinstance(gm, Mapping):
                continue
            pk = _pair_key(gm.get("away"), gm.get("home"), "nba")
            off = gm.get("officials") if isinstance(gm.get("officials"), Mapping) else {}
            idx = off.get("crew_index_asof_through_2025_26")
            if pk:
                out[pk] = {"pace_z": _num(idx.get("pace_z")) if isinstance(idx, Mapping) else None,
                           "source": str(p)}
    return out


def load_local_tail_total_context(slate_dates, repo_root: Optional[Union[str, Path]] = None) -> dict:
    """All local inputs for the booster filters, keyed for evaluate_* functions."""
    return {
        "goalie_confirmations": load_nhl_goalie_confirmations(slate_dates, repo_root),
        "goalie_roles": load_goalie_roles(slate_dates, repo_root),
        "xg_data": load_evolving_hockey_xg(slate_dates, repo_root),
        "consensus": load_consensus_totals(slate_dates, repo_root),
        "ref_data": load_nhl_referee_crews(slate_dates, repo_root),
        "nba_context": load_nba_context(slate_dates, repo_root),
    }


# ------------------------------------------------------------------ filters

def _consensus_for(leg: Mapping[str, Any], sport: str, consensus: Optional[Mapping[str, Any]]) -> Optional[dict]:
    for f in ("consensus_total", "consensus", "market_total"):
        v = _num(leg.get(f))
        if v is not None:
            return {"total": v, "spread": _num(leg.get("consensus_spread")), "source": f"leg.{f}"}
    if not consensus:
        return None
    sub = consensus.get(sport) if isinstance(consensus.get(sport), Mapping) else consensus
    rec = _index_lookup(sub, leg, sport)
    if rec is None:
        return None
    if isinstance(rec, Mapping):
        t = _num(rec.get("total", rec.get("consensus_total", rec.get("overUnder"))))
        return None if t is None else {"total": t, "spread": _num(rec.get("spread")),
                                       "source": rec.get("source")}
    t = _num(rec)
    return None if t is None else {"total": t, "spread": None, "source": "consensus"}


def _common_price_checks(leg: Mapping[str, Any], reasons: list, details: dict,
                         min_ask: float, min_model: float) -> None:
    if leg_side(leg) != "no":
        reasons.append("tail_total_not_no_side")
    ask, mp, pc = _side_ask(leg), _model_p(leg), _p_cal(leg)
    details.update({"side_ask": ask, "model_p": mp, "p_cal": pc})
    if mp is None:
        reasons.append("tail_total_model_p_missing")
    elif mp + EPS < min_model:
        reasons.append(f"tail_total_model_p_below_min ({mp:.4f} < {min_model:.2f})")
    if ask is None:
        reasons.append("tail_total_side_ask_missing")
    elif ask + EPS < min_ask:
        reasons.append(f"tail_total_side_ask_below_min ({ask:.4f} < {min_ask:.2f})")
    if ask is not None and mp is not None and ask > mp + EPS:
        reasons.append(f"tail_total_side_ask_above_model_p ({ask:.4f} > {mp:.4f})")
    if ask is not None and pc is not None and ask > pc + EPS:
        reasons.append(f"tail_total_side_ask_above_p_cal ({ask:.4f} > {pc:.4f})")
    bid = _side_bid(leg)
    spread = _num(leg.get("spread"))
    if spread is None and bid is not None and ask is not None:
        spread = ask - bid
    details["spread"] = spread
    if spread is not None and spread > MAX_SPREAD + EPS:
        reasons.append(f"tail_total_spread_exceeds_4c ({spread:.4f} > {MAX_SPREAD:.2f})")
    if leg.get("has_model") is False or any(leg.get(f) is True for f in
                                            ("market_fallback", "ask_only", "fallback", "is_market_fallback")):
        reasons.append("tail_total_market_fallback_or_unmodeled")


def _goalie_role(rec: Mapping[str, Any], side: str, team: Optional[str], roles: Optional[Mapping[str, Any]]) -> str:
    for f in (f"{side}_role", f"{side}_goalie_role"):
        v = rec.get(f)
        if isinstance(v, str) and v.strip():
            return v.strip().lower()
    if rec.get(f"{side}_backup") is True:
        return "backup"
    name = rec.get(f"{side}_goalie")
    if isinstance(name, Mapping):
        if isinstance(name.get("role"), str):
            return name["role"].lower()
        name = name.get("name")
    if roles and team and name:
        tr = roles.get(norm_team(team, "nhl"))
        if isinstance(tr, Mapping):
            info = tr.get(_norm_name(name))
            if isinstance(info, Mapping) and info.get("role"):
                return str(info["role"]).lower()
            return "unknown"
    return "unknown"


def check_nhl_goalies(leg: Mapping[str, Any], goalie_confirmations: Optional[Mapping[str, Any]],
                      goalie_roles: Optional[Mapping[str, Any]] = None) -> tuple:
    reasons: list = []
    code = event_code(leg)
    teams = split_teams(code, "nhl")
    rec = _index_lookup(goalie_confirmations, leg, "nhl")
    details: dict = {"goalies": None}
    if not isinstance(rec, Mapping):
        return ["nhl_starting_goalies_unconfirmed (no goalie data)"], details
    a = str(rec.get("away_status") or "").upper()
    h = str(rec.get("home_status") or "").upper()
    confirmed = rec.get("confirmed") is True or (a == "CONFIRMED" and h == "CONFIRMED")
    details["goalies"] = {"away": rec.get("away_goalie"), "away_status": a or "UNKNOWN",
                          "home": rec.get("home_goalie"), "home_status": h or "UNKNOWN"}
    if not confirmed:
        reasons.append(f"nhl_starting_goalies_unconfirmed (away={a or 'UNKNOWN'} home={h or 'UNKNOWN'})")
    away_team = teams[0] if teams else rec.get("away")
    home_team = teams[1] if teams else rec.get("home")
    ra = _goalie_role(rec, "away", away_team, goalie_roles)
    rh = _goalie_role(rec, "home", home_team, goalie_roles)
    details["goalies"]["away_role"] = ra
    details["goalies"]["home_role"] = rh
    if ra == "backup" and rh == "backup":
        reasons.append("nhl_dual_backup_goalies")
    return reasons, details


def _team_xg(xg_data: Optional[Mapping[str, Any]], team: Optional[str]) -> Optional[tuple]:
    if not xg_data or not team:
        return None
    t = norm_team(team, "nhl")
    rec = None
    for k, v in xg_data.items():
        if str(k).startswith("_"):
            continue
        if norm_team(str(k).replace(".", ""), "nhl") == t:
            rec = v
            break
    if rec is None:
        return None
    if isinstance(rec, Mapping):
        xf = _num(rec.get("xgf", rec.get("xGF", rec.get("xgf60", rec.get("xGF/60")))))
        xa = _num(rec.get("xga", rec.get("xGA", rec.get("xga60", rec.get("xGA/60")))))
        if xf is None or xa is None:
            tot = _num(rec.get("xgf_xga", rec.get("combined")))
            return None if tot is None else (tot, rec.get("scale"))
        return (xf + xa, rec.get("scale"))
    if isinstance(rec, (list, tuple)) and len(rec) >= 2:
        xf, xa = _num(rec[0]), _num(rec[1])
        return None if xf is None or xa is None else (xf + xa, None)
    v = _num(rec)
    return None if v is None else (v, None)


def _matchup_xg(leg: Mapping[str, Any], xg_data: Optional[Mapping[str, Any]]) -> Optional[dict]:
    """Combined xGF+xGA for the matchup. xg_data may be team-keyed ({team: {xgf, xga}})
    or game-keyed ({'AWAY@HOME': combined or {...}})."""
    if _num(leg.get("xg_combined")) is not None:
        return {"combined": _num(leg.get("xg_combined")), "scale": leg.get("xg_scale")}
    if not xg_data:
        return None
    teams = split_teams(event_code(leg), "nhl")
    gm = _index_lookup({k: v for k, v in xg_data.items()
                        if isinstance(k, str) and ("@" in k or k.upper().startswith("KX")
                                                   or _EVENT_RE.match(k.upper()))}, leg, "nhl")
    if gm is not None:
        if isinstance(gm, Mapping):
            c = _num(gm.get("combined", gm.get("xgf_xga")))
            if c is None:
                xf, xa = _num(gm.get("xgf")), _num(gm.get("xga"))
                c = None if xf is None or xa is None else xf + xa
            return None if c is None else {"combined": c, "scale": gm.get("scale")}
        c = _num(gm)
        return None if c is None else {"combined": c, "scale": None}
    if not teams:
        return None
    a, h = _team_xg(xg_data, teams[0]), _team_xg(xg_data, teams[1])
    if a is None or h is None:
        return None
    return {"combined": a[0] + h[0], "scale": a[1] or h[1], "away": a[0], "home": h[0]}


def slate_matchup_xg(xg_data: Optional[Mapping[str, Any]], slate_games: Optional[Sequence[Any]]) -> dict:
    out: dict = {}
    for gm in slate_games or []:
        code = gm if isinstance(gm, str) else event_code(gm) if isinstance(gm, Mapping) else None
        if isinstance(gm, str) and "@" in gm:
            a, _, h = gm.upper().partition("@")
            teams = (norm_team(a, "nhl"), norm_team(h, "nhl"))
            ta, th = _team_xg(xg_data, teams[0]), _team_xg(xg_data, teams[1])
            if ta and th:
                out[f"{teams[0]}@{teams[1]}"] = ta[0] + th[0]
            continue
        fake = {"ticker": f"KXNHLTOTAL-{code}-10"} if code and not str(code).startswith("KX") else {"ticker": code}
        mx = _matchup_xg(fake, xg_data)
        teams = split_teams(event_code(fake), "nhl")
        if mx and teams:
            out[f"{teams[0]}@{teams[1]}"] = mx["combined"]
    return out


def check_nhl_xg(leg: Mapping[str, Any], xg_data: Optional[Mapping[str, Any]], *,
                 slate_games: Optional[Sequence[Any]] = None, strict: bool = True,
                 rapm_max: float = NHL_XG_RAPM_MAX_COMBINED,
                 rate_max: float = NHL_XG_RATE_MAX_COMBINED,
                 top_n: int = NHL_XG_TOP_N_SHOOTOUT) -> tuple:
    reasons: list = []
    mx = _matchup_xg(leg, xg_data)
    details = {"xg": mx}
    if mx is None:
        if strict:
            reasons.append("nhl_xg_data_missing (Evolving-Hockey xGF+xGA unavailable; fail-closed)")
        return reasons, details
    c = mx["combined"]
    scale = mx.get("scale")
    if scale is None:
        scale = "rate" if abs(c) > 1.0 else "rapm"
    cutoff = rate_max if scale == "rate" else rapm_max
    details["xg_cutoff"] = cutoff
    if c > cutoff + EPS:
        reasons.append(f"nhl_high_event_xg (combined xGF+xGA {c:.4f} > {cutoff:.4f}, scale={scale})")
    slate = slate_matchup_xg(xg_data, slate_games)
    if slate and top_n > 0 and len(slate) > top_n:
        teams = split_teams(event_code(leg), "nhl")
        ranked = sorted(slate.items(), key=lambda kv: -kv[1])[:top_n]
        if teams and f"{teams[0]}@{teams[1]}" in {k for k, _ in ranked}:
            reasons.append(f"nhl_top{top_n}_shootout_matchup (combined xGF+xGA {c:.4f} among slate top {top_n})")
    return reasons, details


def check_nhl_referees(leg: Mapping[str, Any], ref_data: Optional[Mapping[str, Any]], *,
                       strict: bool = True, max_z: float = NHL_REF_MAX_Z,
                       max_pp_idx: float = NHL_REF_MAX_PP_OPP_IDX,
                       max_pim_idx: float = NHL_REF_MAX_PIM_IDX) -> tuple:
    reasons: list = []
    rec = None
    if leg.get("ref_crew") is not None:
        rec = leg.get("ref_crew")
    else:
        rec = _index_lookup(ref_data, leg, "nhl")
    details = {"refs": rec if isinstance(rec, Mapping) else None}
    if not isinstance(rec, Mapping):
        if strict:
            reasons.append("nhl_ref_data_missing (referee crew unavailable; fail-closed)")
        return reasons, details
    idx = rec.get("crew_index_asof") if isinstance(rec.get("crew_index_asof"), Mapping) else rec
    pz, mz = _num(idx.get("pp_opp_z")), _num(idx.get("pim_z"))
    pi, mi = _num(idx.get("pp_opp_idx_per_game")), _num(idx.get("pim_idx_per_game"))
    rate = _num(idx.get("penalty_rate", idx.get("penalties_per_game")))
    if all(v is None for v in (pz, mz, pi, mi, rate)):
        if strict:
            reasons.append("nhl_ref_data_missing (crew penalty index unavailable; fail-closed)")
        return reasons, details
    probs = []
    if pz is not None and pz + EPS >= max_z:
        probs.append(f"pp_opp_z {pz:.2f} >= {max_z:.2f}")
    if mz is not None and mz + EPS >= max_z:
        probs.append(f"pim_z {mz:.2f} >= {max_z:.2f}")
    if pi is not None and pi > max_pp_idx + EPS:
        probs.append(f"pp_opp_idx {pi:.3f} > {max_pp_idx:.2f}")
    if mi is not None and mi > max_pim_idx + EPS:
        probs.append(f"pim_idx {mi:.3f} > {max_pim_idx:.2f}")
    if rec.get("high_penalty") is True:
        probs.append("crew flagged high_penalty")
    if probs:
        reasons.append("nhl_high_penalty_ref_crew (" + "; ".join(probs) + ")")
    return reasons, details


def evaluate_nhl_tail_total(
    leg: Mapping[str, Any],
    *,
    goalie_confirmations: Optional[Mapping[str, Any]] = None,
    goalie_roles: Optional[Mapping[str, Any]] = None,
    consensus: Optional[Mapping[str, Any]] = None,
    xg_data: Optional[Mapping[str, Any]] = None,
    ref_data: Optional[Mapping[str, Any]] = None,
    slate_games: Optional[Sequence[Any]] = None,
    strict_xg: bool = True,
    strict_refs: bool = True,
) -> BoosterVerdict:
    reasons: list = []
    details: dict = {}
    v = BoosterVerdict(leg_ticker(leg), "nhl", game_identity(leg), False, reasons, details, dict(leg))
    if base_series(leg) != "KXNHLTOTAL":
        reasons.append("not_kxnhltotal")
        return v
    rung = total_rung(leg)
    details["rung"] = rung
    details["line"] = None if rung is None else rung - 0.5
    if rung is None:
        reasons.append("nhl_total_rung_unknown")
    elif rung + EPS < NHL_MIN_RUNG:
        reasons.append(f"nhl_total_not_extreme_tail (Over {rung - 0.5:g} < Over {NHL_MIN_RUNG - 0.5:g}; "
                       f"only Over 9.5 / 10.5+ NO allowed)")
    _common_price_checks(leg, reasons, details, NHL_MIN_SIDE_ASK, NHL_MIN_MODEL_P)
    gr, gd = check_nhl_goalies(leg, goalie_confirmations, goalie_roles)
    reasons.extend(gr)
    details.update(gd)
    cons = _consensus_for(leg, "nhl", consensus)
    details["consensus"] = cons
    if cons is None:
        reasons.append("nhl_consensus_total_missing (fail-closed)")
    elif cons["total"] > NHL_MAX_CONSENSUS_TOTAL + EPS:
        reasons.append(f"nhl_consensus_total_above_max ({cons['total']:g} > {NHL_MAX_CONSENSUS_TOTAL:g})")
    xr, xd = check_nhl_xg(leg, xg_data, slate_games=slate_games, strict=strict_xg)
    reasons.extend(xr)
    details.update(xd)
    rr, rd = check_nhl_referees(leg, ref_data, strict=strict_refs)
    reasons.extend(rr)
    details.update(rd)
    v.ok = not reasons
    return v


def evaluate_basketball_football_tail_total(
    leg: Mapping[str, Any],
    *,
    consensus: Optional[Mapping[str, Any]] = None,
    nba_context: Optional[Mapping[str, Any]] = None,
) -> BoosterVerdict:
    sport = tail_total_sport(leg)
    reasons: list = []
    details: dict = {}
    v = BoosterVerdict(leg_ticker(leg), sport, game_identity(leg), False, reasons, details, dict(leg))
    if sport not in ("nba", "nfl"):
        reasons.append("not_nba_or_nfl_total")
        return v
    if sport == "nba":
        min_line, min_margin, min_ask, min_model = NBA_MIN_LINE, NBA_MIN_MARGIN, NBA_MIN_SIDE_ASK, NBA_MIN_MODEL_P
    else:
        min_line, min_margin, min_ask, min_model = NFL_MIN_LINE, NFL_MIN_MARGIN, NFL_MIN_SIDE_ASK, NFL_MIN_MODEL_P
    line = total_line(leg)
    details["line"] = line
    if line is None:
        reasons.append(f"{sport}_total_line_unknown")
    elif line + EPS < min_line:
        reasons.append(f"{sport}_total_not_extreme_tail (Over {line:g} < Over {min_line:g})")
    _common_price_checks(leg, reasons, details, min_ask, min_model)
    cons = _consensus_for(leg, sport, consensus)
    details["consensus"] = cons
    if cons is None:
        reasons.append(f"{sport}_consensus_total_missing (fail-closed)")
    elif line is not None and line - cons["total"] + EPS < min_margin:
        reasons.append(f"{sport}_total_margin_below_min (line {line:g} - consensus {cons['total']:g} = "
                       f"{line - cons['total']:g} < {min_margin:g})")
    if sport == "nba":
        ctx = _index_lookup(nba_context, leg, "nba") if nba_context else None
        pace_z = _num(leg.get("pace_z"))
        if pace_z is None and isinstance(ctx, Mapping):
            pace_z = _num(ctx.get("pace_z"))
        details["pace_z"] = pace_z
        if leg.get("fast_pace") is True or (pace_z is not None and pace_z + EPS >= NBA_FAST_PACE_Z):
            reasons.append(f"nba_fast_pace_veto (pace_z={pace_z})")
        spread = _num(leg.get("consensus_spread"))
        if spread is None and cons is not None:
            spread = cons.get("spread")
        details["consensus_spread"] = spread
        if leg.get("ot_trap") is True or (spread is not None and abs(spread) <= NBA_OT_TRAP_MAX_SPREAD + EPS):
            reasons.append(f"nba_ot_trap_veto (consensus spread {spread})")
    else:
        details["weather"] = leg.get("weather")
    v.ok = not reasons
    return v


def evaluate_tail_total_booster(leg: Mapping[str, Any], **ctx: Any) -> BoosterVerdict:
    sport = tail_total_sport(leg)
    if sport == "nhl":
        keys = ("goalie_confirmations", "goalie_roles", "consensus", "xg_data", "ref_data",
                "slate_games", "strict_xg", "strict_refs")
        return evaluate_nhl_tail_total(leg, **{k: ctx[k] for k in keys if k in ctx})
    if sport in ("nba", "nfl"):
        keys = ("consensus", "nba_context")
        return evaluate_basketball_football_tail_total(leg, **{k: ctx[k] for k in keys if k in ctx})
    return BoosterVerdict(leg_ticker(leg), None, game_identity(leg), False,
                          ["not_a_tail_total_series"], {}, dict(leg))


# ------------------------------------------------------------------ independence + selection

def select_tail_total_boosters(
    candidates: Sequence[Mapping[str, Any]],
    *,
    core_legs: Optional[Sequence[Mapping[str, Any]]] = None,
    max_boosters: Optional[int] = None,
    prior_tickets: Optional[Iterable[Any]] = None,
    **ctx: Any,
) -> dict:
    """Vet candidates, enforce independence, and rank.

    Independence: drop boosters whose game already has a core leg; keep at most one
    booster per game (the highest calibrated hit probability, then safest rung).
    Ranking: highest p_cal/model_p, then highest rung (safest), then lowest consensus.
    prior_tickets: BP-87 slate-wide NO cap of 1 -- a NO booster already used on a
    prior same-slate ticket is dropped."""
    core_games = {game_identity(l) for l in (core_legs or []) if isinstance(l, Mapping)}
    core_games.discard(None)
    prior_no: set = set()
    for pt in prior_tickets or []:
        pl = pt.get("legs") if isinstance(pt, Mapping) else pt
        for x in pl or []:
            if isinstance(x, Mapping) and leg_side(x) == "no":
                prior_no.add(leg_ticker(x))
            elif isinstance(x, str) and x.upper().endswith("|NO"):
                prior_no.add(x.rsplit("|", 1)[0].upper())
    verdicts = [evaluate_tail_total_booster(c, **ctx) for c in candidates if isinstance(c, Mapping)]
    rejected = [v for v in verdicts if not v.ok]
    passed = [v for v in verdicts if v.ok]
    kept: list = []
    for v in passed:
        if v.game in core_games:
            v.ok = False
            v.reasons.append(f"tail_total_not_independent (game {v.game} already has a core leg)")
            rejected.append(v)
            continue
        if v.ticker in prior_no:
            v.ok = False
            v.reasons.append("no_leg_reused_across_slate_tickets (BP-87 slate-wide NO cap = 1)")
            rejected.append(v)
            continue
        kept.append(v)

    def sort_key(v: BoosterVerdict):
        leg = v.leg or {}
        rung = total_rung(leg) or 0.0
        cons = (v.details.get("consensus") or {}).get("total")
        return (-hit_prob(leg), -rung, cons if cons is not None else 1e9)

    kept.sort(key=sort_key)
    chosen: list = []
    used_games: set = set()
    for v in kept:
        if v.game in used_games:
            v.ok = False
            v.reasons.append(f"tail_total_duplicate_game (one booster per game; {v.game})")
            rejected.append(v)
            continue
        if max_boosters is not None and len(chosen) >= max_boosters:
            v.reasons.append("tail_total_over_max_boosters")
            rejected.append(v)
            continue
        used_games.add(v.game)
        chosen.append(v)
    return {"selected": chosen, "rejected": rejected,
            "legs": [dict(v.leg or {}, tail_total_booster=True) for v in chosen]}


# ------------------------------------------------------------------ mandatory *PROT

def _prot_ticker_for(leg: Mapping[str, Any], prot_ticker_map: Optional[Mapping[str, str]]) -> Optional[str]:
    for f in ("prot_ticker", "protected_ticker", "protected_market_ticker"):
        v = leg.get(f)
        if isinstance(v, str) and v.strip():
            return v.strip().upper()
    tk = leg_ticker(leg)
    if prot_ticker_map:
        for k, v in prot_ticker_map.items():
            if str(k).upper() == tk and v:
                return str(v).upper()
    if leg.get("prot_available") is True and "-" in tk:
        s, rest = tk.split("-", 1)
        base = base_series(s)
        if base in PLAYER_PROP_SERIES and not s.endswith("PROT"):
            return f"{s}PROT-{rest}"
    return None


def enforce_mandatory_prot_on_yes_player_props(
    legs: Sequence[Mapping[str, Any]],
    *,
    prot_ticker_map: Optional[Mapping[str, str]] = None,
) -> tuple:
    """Protected builds: every YES player-prop leg must be a *PROT market.

    An unprotected YES player prop is moved to its *PROT market when that market is
    known (prot_ticker / prot_ticker_map / prot_available). Otherwise it is reported
    as a failure (fail closed). Team-level tail totals (KXNHLTOTAL / KXNBATOTAL /
    KXNFLTOTAL) and other game lines are left unprotected. NO legs are unchanged.
    Returns (legs, failures, notes)."""
    out: list = []
    failures: list = []
    notes: list = []
    for i, leg in enumerate(legs):
        if not isinstance(leg, Mapping):
            out.append(leg)
            continue
        row = dict(leg)
        if leg_side(row) == "yes" and is_player_prop(row) and not is_prot(row):
            pt = _prot_ticker_for(row, prot_ticker_map)
            if pt:
                orig = leg_ticker(row)
                row["std_ticker"] = orig
                row["ticker"] = pt
                if row.get("market_ticker") is not None:
                    row["market_ticker"] = pt
                for f in ("event", "event_ticker"):
                    if isinstance(row.get(f), str) and "-" in row[f]:
                        es, er = row[f].split("-", 1)
                        if not es.upper().endswith("PROT"):
                            row[f] = f"{es}PROT-{er}"
                if isinstance(row.get("series"), str) and not row["series"].upper().endswith("PROT"):
                    row["series"] = row["series"] + "PROT"
                row["protected_picks"] = True
                notes.append(f"mandatory_prot: YES {orig} -> {pt}")
            else:
                failures.append(f"leg[{i}] {leg_ticker(row)}: yes_player_prop_missing_prot "
                                f"(protected builds require *PROT on every YES player prop; "
                                f"no known *PROT market)")
        out.append(row)
    return out, failures, notes


def build_protected_parlay_with_tail_boosters(
    core_legs: Sequence[Mapping[str, Any]],
    booster_candidates: Optional[Sequence[Mapping[str, Any]]] = None,
    *,
    include_tail_total_boosters: bool = True,
    mandatory_prot_yes_player_props: bool = True,
    prot_ticker_map: Optional[Mapping[str, str]] = None,
    max_boosters: Optional[int] = None,
    prior_tickets: Optional[Iterable[Any]] = None,
    slate_date: Optional[str] = None,
    repo_root: Optional[Union[str, Path]] = None,
    load_local: Optional[bool] = None,
    goalie_confirmations: Optional[Mapping[str, Any]] = None,
    goalie_roles: Optional[Mapping[str, Any]] = None,
    consensus: Optional[Mapping[str, Any]] = None,
    xg_data: Optional[Mapping[str, Any]] = None,
    ref_data: Optional[Mapping[str, Any]] = None,
    nba_context: Optional[Mapping[str, Any]] = None,
    slate_games: Optional[Sequence[Any]] = None,
    strict_xg: bool = True,
    strict_refs: bool = True,
) -> dict:
    """Build a protected parlay: core legs (*PROT mandatory on YES player props) plus
    vetted independent extreme tail-total NO boosters. Does not place orders.

    Returns {"ok", "legs", "core_legs", "boosters", "rejected_boosters", "failures", "notes"}."""
    core = [dict(l) for l in core_legs if isinstance(l, Mapping)]
    failures: list = []
    notes: list = []
    if mandatory_prot_yes_player_props:
        core, f, n = enforce_mandatory_prot_on_yes_player_props(core, prot_ticker_map=prot_ticker_map)
        failures += f
        notes += n
    boosters: list = []
    rejected: list = []
    if include_tail_total_boosters and booster_candidates:
        cands = [c for c in booster_candidates if isinstance(c, Mapping)]
        if load_local is None:
            load_local = not all(x is not None for x in (consensus,)) or (
                any(tail_total_sport(c) == "nhl" for c in cands)
                and any(x is None for x in (goalie_confirmations, xg_data, ref_data)))
        local: dict = {}
        if load_local:
            dates = [slate_date] if slate_date else [event_date(event_code(c)) for c in cands]
            dates = [d for d in dates if d]
            if dates:
                local = load_local_tail_total_context(dates, repo_root)
                notes.append("tail_total_boosters: loaded local context for "
                             + ", ".join(sorted({str(d)[:10] for d in dates})))
        ctx = dict(
            goalie_confirmations=goalie_confirmations if goalie_confirmations is not None
            else local.get("goalie_confirmations"),
            goalie_roles=goalie_roles if goalie_roles is not None else local.get("goalie_roles"),
            consensus=consensus if consensus is not None else local.get("consensus"),
            xg_data=xg_data if xg_data is not None else local.get("xg_data"),
            ref_data=ref_data if ref_data is not None else local.get("ref_data"),
            nba_context=nba_context if nba_context is not None else local.get("nba_context"),
            slate_games=slate_games,
            strict_xg=strict_xg,
            strict_refs=strict_refs,
        )
        sel = select_tail_total_boosters(cands, core_legs=core, max_boosters=max_boosters,
                                         prior_tickets=prior_tickets, **ctx)
        boosters = sel["legs"]
        rejected = [v.to_dict() for v in sel["rejected"]]
    legs = core + boosters
    return {"ok": not failures, "legs": legs, "core_legs": core, "boosters": boosters,
            "rejected_boosters": rejected, "failures": failures, "notes": notes}


# ------------------------------------------------------------------ ticket-level validation (gate hook)

def validate_tail_total_boosters_on_ticket(
    legs: Sequence[Mapping[str, Any]],
    *,
    core_legs: Optional[Sequence[Mapping[str, Any]]] = None,
    **ctx: Any,
) -> list:
    """Reasons for tail-total NO legs on a ticket that fail vetting or independence.
    A tail-total NO leg is treated as a booster; other legs on the ticket are core."""
    reasons: list = []
    tl = [(i, l) for i, l in enumerate(legs) if isinstance(l, Mapping)
          and is_tail_total_series_leg(l) and leg_side(l) == "no"]
    if not tl:
        return reasons
    others = list(core_legs or []) + [l for i, l in enumerate(legs) if isinstance(l, Mapping)
                                      and not (is_tail_total_series_leg(l) and leg_side(l) == "no")]
    core_games = {game_identity(l) for l in others if isinstance(l, Mapping)}
    seen: dict = {}
    for i, leg in tl:
        v = evaluate_tail_total_booster(leg, **ctx)
        for r in v.reasons:
            reasons.append(f"leg[{i}] {v.ticker}: {r}")
        gm = v.game
        if gm in core_games:
            reasons.append(f"leg[{i}] {v.ticker}: tail_total_not_independent (game {gm} already has a core leg)")
        if gm in seen:
            reasons.append(f"leg[{i}] {v.ticker}: tail_total_duplicate_game (one booster per game; {gm})")
        seen.setdefault(gm, i)
    return reasons
