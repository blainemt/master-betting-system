#!/usr/bin/env python3
"""Pre-bet audit + immutable receipt (single source of truth for the 4-pillar audit).

Pure local Python (no LLM). READ-ONLY toward every existing data file: the only
writes are new receipt files under research/preflight/receipts/ (or a caller path).
Never places, cancels or blocks anything: this module returns verdicts and writes
receipts; placement scripts are not changed by it.

Used by:
  * research.live_snipe.preplacement_gate.audit_ticket_prebet  (thin wrapper)
  * research/preflight/preflight.py  ``audit`` mode           (thin wrapper)
  * CLI: python3 research/preflight/prebet_audit.py <ticket.json> [--venue kalshi|dabble]
         [--sharp offline|live|none] [--no-write] [--out-dir DIR]

Pillars (each check -> PASS / FLAG / BLOCK / UNVERIFIED; UNVERIFIED never counts as PASS):
  1 standing rules : *PROT on every Kalshi YES player prop; NCAAB allowed on Kalshi;
                     Dabble exactly 16 legs; core-6 sports only.
  2 probability    : calibrated model_p required; sharp-book no-vig consensus
                     (ODDS_API_KEY, never printed/logged); |cal_p - sharp| > 0.07 hard
                     disagreement; unscreened price-proxy / market_fallback legs.
  3 availability   : injury report freshness + per-player OUT/Q/D/DTD; NHL starting
                     goalies confirmed; ref / weather / pace context; closed / settled /
                     inactive / already-started legs; UTC + PT timestamps and ages.
  4 microstructure : duplicate NO legs across same-slate tickets; cross-ticket
                     contradictions; 99c-100c maker-scare-off; RFQ quote-shopping log.

Receipt: research/preflight/receipts/<slate>/<ticket>_<sha16>.json (write-once, chmod 444)
plus append-only hash-chained research/preflight/receipts/PREBET_RECEIPTS.jsonl.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence, Union

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research.live_snipe import preplacement_gate as pg  # noqa: E402  (shared rule helpers)

try:
    from zoneinfo import ZoneInfo
    PT = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover
    PT = timezone(timedelta(hours=-8))

RECEIPT_SCHEMA = "prebet_audit_receipt_v1"
AUDIT_VERSION = "pfc2_prebet_audit_v1"
DEFAULT_RECEIPT_DIR = REPO_ROOT / "research" / "preflight" / "receipts"
RECEIPT_LOG_NAME = "PREBET_RECEIPTS.jsonl"
DEFAULT_COMBOS_JSONL = REPO_ROOT / "data" / "real_kalshi_combos.jsonl"
SHARP_CACHE_DIR = REPO_ROOT / "research" / "preflight" / "sharp_cache"

CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
DABBLE_REQUIRED_LEGS = 16
SHARP_DISAGREE_CAP = 0.07
INJURY_STALE_MIN = 90.0
GOALIE_STALE_MIN = 180.0
CONTEXT_STALE_MIN = 360.0
SHARP_STALE_MIN = 30.0
MAKER_BAND_LOW = 0.99
SHARP_BOOKS = ("pinnacle", "circasports", "betonlineag")
MAJOR_BOOKS = ("draftkings", "fanduel", "betmgm", "williamhill_us", "espnbet", "fanatics")

PASS, FLAG, BLOCK, UNVERIFIED = "PASS", "FLAG", "BLOCK", "UNVERIFIED"
_RANK = {PASS: 0, UNVERIFIED: 1, FLAG: 2, BLOCK: 3}

SPORT_ALIASES = {
    "nba": "nba", "basketball_nba": "nba", "wnba": "wnba",
    "nfl": "nfl", "americanfootball_nfl": "nfl",
    "nhl": "nhl", "icehockey_nhl": "nhl",
    "ncaab": "ncaab", "cbb": "ncaab", "ncaamb": "ncaab", "ncaawb": "ncaab", "wcbb": "ncaab",
    "college basketball": "ncaab",
    "ncaaf": "ncaaf", "cfb": "ncaaf", "college football": "ncaaf",
    "mlb": "mlb", "baseball_mlb": "mlb",
}
NON_CORE_SERIES_TOKENS = (
    "SOCCER", "EPL", "LALIGA", "SERIEA", "BUNDES", "LIGUE1", "MLS", "UCL", "UEL", "FIFA",
    "TENNIS", "ATP", "WTA", "UFC", "MMA", "BOXING", "GOLF", "PGA", "NASCAR", "CRICKET",
)

PLAYER_PROP_SERIES = frozenset({
    "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBASTL", "KXNBABLK", "KXNBAPRA",
    "KXNBAPR", "KXNBAPA", "KXNBARA", "KXNBASTOCK", "KXNBADD", "KXNBATD",
    "KXNHLPTS", "KXNHLGOAL", "KXNHLAST", "KXNHLSOG", "KXNHLATGS", "KXNHLSAVES",
    "KXNFLPASSYDS", "KXNFLPASSCOMP", "KXNFLPASSINT", "KXNFLPASSTDS", "KXNFLRSHYDS",
    "KXNFLRECYDS", "KXNFLREC", "KXNFLANYTD", "KXNFL2TD", "KXNFLTD", "KXNFLFIRSTTD",
    "KXMLBHIT", "KXMLBHR", "KXMLBTB", "KXMLBKS", "KXMLBRBI", "KXMLBRUN", "KXMLBSB",
})
GAME_LEVEL_SUFFIXES = ("GAME", "SPREAD", "TOTAL", "TEAMTOTAL", "1H", "1Q", "F5", "WINNER", "SERIES")

CLOSED_STATUSES = {"closed", "settled", "finalized", "determined", "inactive", "resolved",
                   "cancelled", "canceled", "void", "voided", "expired"}
HARD_OUT = {"out", "o", "injured reserve", "ir", "suspension", "suspended", "scratched", "inactive"}
QUESTIONABLE = {"doubtful", "d", "questionable", "q", "day-to-day", "day to day", "dtd",
                "gtd", "game time decision"}
PRICE_PROXY_TOKENS = ("price_proxy", "market_fallback", "ask_only", "ask_fallback", "market_only",
                      "live_market_price", "price_only")


def _num(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _parse_dt(v: Any) -> Optional[datetime]:
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=PT)
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        try:
            return datetime.fromtimestamp(float(v), tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    if not isinstance(v, str) or not v.strip():
        return None
    try:
        d = datetime.fromisoformat(v.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=PT)


def _iso_utc(d: Optional[datetime]) -> Optional[str]:
    return d.astimezone(timezone.utc).isoformat(timespec="seconds") if d else None


def _iso_pt(d: Optional[datetime]) -> Optional[str]:
    return d.astimezone(PT).isoformat(timespec="seconds") if d else None


def _age_min(then: Optional[datetime], now: datetime) -> Optional[float]:
    if then is None:
        return None
    return round((now - then).total_seconds() / 60.0, 2)


def _norm_name(s: Any) -> str:
    t = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z ]", " ", t)
    return " ".join(w for w in t.split() if w not in ("jr", "sr", "ii", "iii", "iv"))


def _worst(statuses: Iterable[str]) -> str:
    w = PASS
    for s in statuses:
        if _RANK.get(s, 0) > _RANK[w]:
            w = s
    return w


class _Checks:
    def __init__(self) -> None:
        self.items: list = []

    def add(self, pillar: str, check: str, status: str, detail: str = "",
            leg_index: Optional[int] = None, ticker: Optional[str] = None, **extra: Any) -> None:
        row = {"pillar": pillar, "check": check, "status": status, "detail": detail}
        if leg_index is not None:
            row["leg_index"] = leg_index
        if ticker is not None:
            row["ticker"] = ticker
        row.update(extra)
        self.items.append(row)

    def status_of(self, pillar: str) -> str:
        sts = [c["status"] for c in self.items if c["pillar"] == pillar]
        return _worst(sts) if sts else UNVERIFIED


# ------------------------------------------------------------------ leg helpers

def leg_ticker(leg: Mapping[str, Any]) -> str:
    return str(leg.get("ticker") or leg.get("market_ticker") or leg.get("t") or "").upper()


def leg_side(leg: Mapping[str, Any], venue: str = "kalshi") -> str:
    s = str(leg.get("side") or leg.get("selection") or "").strip().lower()
    if venue == "dabble":
        return {"more": "over", "over": "over", "yes": "over", "less": "under", "under": "under",
                "no": "under"}.get(s, s)
    return s


def base_series(leg: Mapping[str, Any]) -> str:
    s = str(leg.get("series") or leg.get("series_ticker") or "").upper()
    if not s:
        t = leg_ticker(leg)
        s = t.split("-")[0] if t else ""
    if "-" in s:
        s = s.split("-")[0]
    return s[:-4] if s.endswith("PROT") and len(s) > 4 else s


def leg_sport(leg: Mapping[str, Any]) -> str:
    for f in ("sport", "league", "lg"):
        v = leg.get(f)
        if isinstance(v, str) and v.strip():
            k = v.strip().lower()
            return SPORT_ALIASES.get(k, k)
    t = leg_ticker(leg) or str(leg.get("event_ticker") or "").upper()
    s = t.split("-")[0]
    if not s.startswith("KX"):
        return "unknown"
    if s.startswith(("KXNCAAMB", "KXNCAAWB", "KXNCAAB")):
        return "ncaab"
    if s.startswith("KXNCAAF"):
        return "ncaaf"
    for p, sp in (("KXNBA", "nba"), ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb")):
        if s.startswith(p):
            return sp
    for tok in NON_CORE_SERIES_TOKENS:
        if tok in s:
            return tok.lower()
    return "unknown:" + s


def is_prot_leg(leg: Mapping[str, Any]) -> bool:
    try:
        if pg.leg_is_prot(leg) == "PROT":
            return True
    except Exception:
        pass
    s = leg_ticker(leg).split("-")[0]
    if s.endswith("PROT") and len(s) > 4:
        return True
    pt = leg.get("prot_ticker") or leg.get("protected_ticker")
    return isinstance(pt, str) and pt.upper().split("-")[0].endswith("PROT") and leg.get("protected_verified") is True


def is_player_prop(leg: Mapping[str, Any]) -> bool:
    base = base_series(leg)
    if base in PLAYER_PROP_SERIES:
        return True
    if base and any(base.endswith(sfx) for sfx in GAME_LEVEL_SUFFIXES):
        return False
    if leg.get("is_game_line") is True:
        return False
    parts = leg_ticker(leg).split("-")
    if len(parts) >= 4:
        return True
    m = str(leg.get("market") or leg.get("market_type") or "").lower()
    return bool(leg.get("player")) and (m.startswith("prop") or bool(leg.get("stat")))


def detect_venue(ticket: Mapping[str, Any], venue: Optional[str] = None) -> str:
    if venue:
        return str(venue).strip().lower()
    for f in ("venue", "platform", "book"):
        v = ticket.get(f)
        if isinstance(v, str) and v.strip():
            return "dabble" if "dabble" in v.lower() else v.strip().lower()
    if ticket.get("slip_id"):
        return "dabble"
    legs = ticket_legs(ticket)
    if legs and all(isinstance(l, Mapping) and not leg_ticker(l).startswith("KX") for l in legs):
        if any(isinstance(l, Mapping) and (l.get("dabble_raw_type") or l.get("selection") or l.get("league"))
               for l in legs):
            return "dabble"
    return "kalshi"


def ticket_id_of(ticket: Mapping[str, Any]) -> str:
    for f in ("ticket_id", "ticket", "tag", "slip_id", "id", "name"):
        v = ticket.get(f)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return "UNKNOWN_TICKET"


def ticket_legs(ticket: Mapping[str, Any]) -> list:
    for f in ("legs", "picks", "selections"):
        v = ticket.get(f)
        if isinstance(v, list):
            return v
    return []


def calibrated_p(leg: Mapping[str, Any], venue: str = "kalshi") -> tuple:
    """Return (calibrated probability, field used, problems)."""
    problems: list = []
    fields = ["p_cal", "cal_p", "model_p_cal", "alt_ladder_cal_p", "calibrated_p"]
    if venue == "dabble":
        fields = ["p_est", "cal_blend_v1_uncapped"] + fields
    val, used = None, None
    for f in fields:
        v = _num(leg.get(f))
        if v is not None:
            val, used = v, f
            break
    if leg.get("calibrated") is False or leg.get("is_calibrated") is False:
        problems.append("leg marked uncalibrated")
    for f in ("cal_status", "calibration_status"):
        v = leg.get(f)
        if isinstance(v, str) and any(t in v.lower() for t in ("uncalib", "raw", "none", "missing", "fallback")):
            problems.append(f"{f}={v}")
    if val is None:
        mp = _num(leg.get("model_p"))
        basis = " ".join(str(leg.get(f) or "") for f in ("model_p_basis", "model_source", "cal_source",
                                                         "p_source", "probability_label")).lower()
        if mp is not None and "calibrat" in basis and "uncalib" not in basis:
            val, used = mp, "model_p (basis says calibrated)"
        elif mp is not None:
            problems.append("raw model_p only (no calibrated p_cal/cal_p/model_p_cal or calibration metadata)")
        else:
            problems.append("no probability recorded")
    if val is not None and not 0.0 < val < 1.0:
        problems.append(f"calibrated p out of range ({val})")
    return val, used, problems


def is_price_proxy_leg(leg: Mapping[str, Any], venue: str = "kalshi") -> tuple:
    try:
        if pg.is_fallback_leg(leg):
            return True, "market_fallback/ask_only"
        if pg.is_model_cap_fallback_leg(leg):
            return True, "MODEL_CAP cal_p = ask fallback"
        if pg.is_zero_model_ask_echo_leg(leg):
            return True, "zero-model ask echo"
    except Exception:
        pass
    for f in ("price_proxy", "is_price_proxy", "unmodeled", "market_fallback"):
        if leg.get(f) is True:
            return True, f
    for f in ("model_source", "p_source", "cal_source", "prob_source", "model_p_basis", "p_basis"):
        v = str(leg.get(f) or "").lower()
        if any(t in v for t in PRICE_PROXY_TOKENS):
            return True, f"{f}={leg.get(f)}"
    if leg.get("has_model") is False:
        return True, "has_model=False"
    if _num(leg.get("model_p")) is None and calibrated_p(leg, venue)[0] is None:
        return True, "no model probability"
    return False, ""


def leg_screened(leg: Mapping[str, Any]) -> bool:
    return any(leg.get(f) is True for f in ("screened", "price_proxy_screened", "fallback_screened",
                                             "explicitly_screened"))


# -------------------------------------------------------- sharp-book consensus

ODDS_SPORT_KEY = {"nba": "basketball_nba", "nhl": "icehockey_nhl", "nfl": "americanfootball_nfl",
                  "mlb": "baseball_mlb", "ncaab": "basketball_ncaab", "ncaaf": "americanfootball_ncaaf"}


def _redact(msg: Any) -> str:
    s = str(msg)
    key = os.environ.get("ODDS_API_KEY")
    if key:
        s = s.replace(key, "[REDACTED]")
    return re.sub(r"apiKey=[^&\s]+", "apiKey=[REDACTED]", s)


def _http_json(url: str, timeout: float) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "prebet-audit/1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_sharp_payloads(
    sports: Iterable[str],
    *,
    mode: str = "offline",
    cache_dir: Optional[Union[str, Path]] = None,
    cache_minutes: float = SHARP_STALE_MIN,
    timeout: float = 6.0,
    budget_s: float = 20.0,
) -> tuple:
    """Featured-market odds (h2h/spreads/totals) per sport, cached on disk.

    mode: 'offline' = cache only; 'live' = refresh a stale cache with ODDS_API_KEY
    (short timeouts, total budget); 'none' = skip. The key is never written,
    printed or returned. Returns ({sport: {payload, fetched_at}}, stats)."""
    cdir = Path(cache_dir) if cache_dir is not None else SHARP_CACHE_DIR
    stats: dict = {"mode": mode, "key_present": bool(os.environ.get("ODDS_API_KEY")), "errors": [],
                   "sources": {}}
    out: dict = {}
    if mode == "none":
        return out, stats
    t0 = time.monotonic()
    for sp in sorted(set(sports)):
        sk = ODDS_SPORT_KEY.get(sp)
        if not sk:
            continue
        cp = cdir / f"featured_{sp}.json"
        cached, cached_at = None, None
        if cp.exists():
            try:
                blob = json.loads(cp.read_text(encoding="utf-8"))
                cached, cached_at = blob.get("payload"), _parse_dt(blob.get("fetched_at_utc"))
            except Exception:
                cached = None
        fresh = cached is not None and cached_at is not None and \
            (datetime.now(timezone.utc) - cached_at).total_seconds() < cache_minutes * 60
        if mode == "live" and not fresh and time.monotonic() - t0 < budget_s:
            key = os.environ.get("ODDS_API_KEY")
            if not key:
                stats["errors"].append("ODDS_API_KEY not set")
            else:
                url = (f"https://api.the-odds-api.com/v4/sports/{sk}/odds?regions=us,eu"
                       f"&markets=h2h,spreads,totals&oddsFormat=decimal&apiKey={key}")
                try:
                    payload = _http_json(url, timeout)
                    cached, cached_at = payload, datetime.now(timezone.utc)
                    try:
                        cdir.mkdir(parents=True, exist_ok=True)
                        tmp = cp.with_suffix(".tmp")
                        tmp.write_text(json.dumps({"fetched_at_utc": cached_at.isoformat(),
                                                   "payload": payload}), encoding="utf-8")
                        os.replace(tmp, cp)
                    except Exception as exc:
                        stats["errors"].append(_redact(f"cache write failed: {type(exc).__name__}"))
                except Exception as exc:
                    stats["errors"].append(_redact(f"{sp} odds fetch failed: {type(exc).__name__}"))
        if cached is not None:
            out[sp] = {"payload": cached, "fetched_at": cached_at}
            stats["sources"][sp] = {"cache": str(cp), "fetched_at_utc": _iso_utc(cached_at)}
    return out, stats


def _median(vals: list) -> Optional[float]:
    v = sorted(vals)
    n = len(v)
    if not n:
        return None
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def consensus_from_books(per_book: Mapping[str, float]) -> tuple:
    sharp = {k: v for k, v in per_book.items() if k in SHARP_BOOKS}
    major = {k: v for k, v in per_book.items() if k in MAJOR_BOOKS}
    use, tier = (sharp, "sharp") if sharp else ((major, "major") if major else (dict(per_book), "all"))
    return _median(list(use.values())), sorted(use), tier


def _team_match(a: Any, b: Any) -> bool:
    na, nb = _norm_name(a), _norm_name(b)
    if not na or not nb:
        return False
    return na == nb or na in nb or nb in na or na.split()[-1] == nb.split()[-1]


def sharp_no_vig_for_leg(leg: Mapping[str, Any], sport: str, side: str, payloads: Mapping[str, Any],
                        venue: str = "kalshi",
                        sharp_lookup: Optional[Mapping[str, Any]] = None) -> dict:
    """Sharp no-vig probability for the leg's selected side, or status UNVERIFIED."""
    res: dict = {"status": UNVERIFIED, "sharp_no_vig_p": None, "reason": None}
    if sharp_lookup:
        for k in (leg_ticker(leg), f"{leg_ticker(leg)}|{side}",
                  f"{_norm_name(leg.get('player'))}|{str(leg.get('stat') or '').lower()}|{leg.get('line')}"):
            if k in sharp_lookup:
                v = sharp_lookup[k]
                v = _num(v.get("sharp_no_vig_p") if isinstance(v, Mapping) else v)
                if v is not None and 0 < v < 1:
                    res.update(status=PASS, sharp_no_vig_p=v, source="sharp_lookup")
                    return res
    for f in ("sharp_no_vig_p", "sharp_p"):
        v = _num(leg.get(f))
        if v is not None and 0 < v < 1:
            res.update(status=PASS, sharp_no_vig_p=v, source=f"leg.{f}", books=leg.get("sharp_books"))
            return res
    sp = payloads.get(sport) if payloads else None
    if not sp:
        res["reason"] = f"no sharp-book payload for {sport}"
        return res
    res["sharp_fetched_at_utc"] = _iso_utc(sp.get("fetched_at"))
    if is_player_prop(leg) or (venue == "dabble" and leg.get("player")):
        res["reason"] = "player-prop sharp consensus needs event player-prop odds or a supplied sharp_p"
        return res
    events = sp.get("payload") or []
    code = ""
    try:
        code = pg.bp87_leg_game_code(leg) or ""
    except Exception:
        pass
    m = re.match(r"^\d{2}[A-Z]{3}\d{2}(?:\d{4})?([A-Z]+)$", code)
    teams = m.group(1) if m else None
    ev = None
    for e in events if isinstance(events, list) else []:
        a, h = e.get("away_team"), e.get("home_team")
        if leg.get("away_team") and leg.get("home_team"):
            if _team_match(a, leg["away_team"]) and _team_match(h, leg["home_team"]):
                ev = e
                break
        elif teams:
            aa = "".join(w[0] for w in _norm_name(a).split()).upper()
            hh = "".join(w[0] for w in _norm_name(h).split()).upper()
            if aa and hh and teams.endswith(aa + hh):
                ev = e
                break
    if ev is None:
        res["reason"] = "no matching sharp-book event"
        return res
    base = base_series(leg)
    pick_name = leg.get("team_name") or leg.get("yes_sub_title") or leg.get("team")
    line = _num(leg.get("line"))
    per_book: dict = {}
    for b in ev.get("bookmakers") or []:
        bk = b.get("key")
        for mk in b.get("markets") or []:
            outs = mk.get("outcomes") or []
            if mk.get("key") == "h2h" and base.endswith("GAME"):
                prices = {o.get("name"): _num(o.get("price")) for o in outs}
                if len(prices) < 2 or any(p is None or p <= 1 for p in prices.values()):
                    continue
                pick = next((nm for nm in prices if pick_name and _team_match(nm, pick_name)), None)
                if pick is None:
                    continue
                imp = {nm: 1 / p for nm, p in prices.items()}
                p_yes = imp[pick] / sum(imp.values())
                per_book[bk] = p_yes if side == "yes" else 1 - p_yes
            elif mk.get("key") == "totals" and base.endswith("TOTAL") and not base.endswith("TEAMTOTAL") \
                    and line is not None:
                pr = {}
                for o in outs:
                    if _num(o.get("point")) == line:
                        pr[str(o.get("name")).lower()] = _num(o.get("price"))
                if pr.get("over") and pr.get("under"):
                    po = (1 / pr["over"]) / (1 / pr["over"] + 1 / pr["under"])
                    yes_is_over = str(leg.get("direction") or "over").lower() != "under"
                    p_yes = po if yes_is_over else 1 - po
                    per_book[bk] = p_yes if side == "yes" else 1 - p_yes
    if not per_book:
        res["reason"] = "no matching sharp-book market/line (team not identified, or spread/alt line)"
        return res
    p, books, tier = consensus_from_books(per_book)
    res.update(status=PASS, sharp_no_vig_p=round(p, 6) if p is not None else None, books=books,
               consensus_tier=tier, n_books=len(per_book), source="odds_api_featured")
    return res


# ---------------------------------------------------- availability data loaders

def _latest_file(paths: Iterable[Path]) -> Optional[Path]:
    ps = [p for p in paths if p.is_file()]
    return max(ps, key=lambda p: p.stat().st_mtime) if ps else None


def _rel(p: Path, root: Path) -> str:
    try:
        return str(p.relative_to(root))
    except ValueError:
        return str(p)


def _players_from_espn(data: Any) -> dict:
    players = {}
    for team in (data or {}).get("injuries") or []:
        for inj in team.get("injuries") or []:
            nm = _norm_name((inj.get("athlete") or {}).get("displayName"))
            if nm:
                players[nm] = str(inj.get("status") or "").strip()
    return players


def _injury_candidates(slate_dates: Sequence[Any], root: Path) -> dict:
    """{sport: [(reported_at, path)]} for every saved injury report on the slate date(s)."""
    out: dict = {}
    for d in slate_dates:
        ds = d.isoformat() if hasattr(d, "isoformat") else str(d)
        try:
            dd = datetime.fromisoformat(ds)
        except ValueError:
            continue
        snap = root / "research" / "availability" / "snapshots" / ds
        if snap.is_dir():
            for f in snap.iterdir():
                m = re.match(r"^nba_official_(\d{2})_(\d{2})(AM|PM)_\d{4}PT\.(?:pdf|txt)$", f.name)
                if m:
                    hh = int(m.group(1)) % 12 + (12 if m.group(3) == "PM" else 0)
                    try:
                        from zoneinfo import ZoneInfo
                        et = ZoneInfo("America/New_York")
                    except Exception:
                        et = timezone(timedelta(hours=-5))
                    out.setdefault("nba", []).append(
                        (datetime(dd.year, dd.month, dd.day, hh, int(m.group(2)), tzinfo=et), f, True))
                    continue
                m = re.match(r"^(nba|nfl|nhl|ncaab|ncaaf|mlb)_inj_(\d{2})(\d{2})PT\.json$", f.name)
                if m:
                    out.setdefault(m.group(1), []).append(
                        (datetime(dd.year, dd.month, dd.day, int(m.group(2)), int(m.group(3)), tzinfo=PT), f, False))
        nt = root / "research" / "nhl" / "near_tip" / f"nhl_near_tip_{ds}.json"
        if nt.exists():
            try:
                data = json.loads(nt.read_text(encoding="utf-8"))
                src = (data.get("sources") or {}).get("espn_injuries") or {}
                ts = _parse_dt(src.get("timestamp"))
                if ts is not None and src.get("ok"):
                    out.setdefault("nhl", []).append((ts, nt, False))
            except Exception:
                pass
    return out


def _nba_official_players(txt: Path) -> Optional[dict]:
    try:
        players = {}
        for line in txt.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.search(r"([A-Z][A-Za-z'.\-]+,\s*[A-Z][A-Za-z'.\- ]+?)\s+"
                          r"(Out|Doubtful|Questionable|Probable|Available)\b", line)
            if m:
                last, first = [x.strip() for x in m.group(1).split(",", 1)]
                players[_norm_name(f"{first} {last}")] = m.group(2)
        return players or None
    except Exception:
        return None


def load_injury_index(slate_dates: Sequence[Any], repo_root: Optional[Path] = None,
                      as_of: Optional[datetime] = None) -> dict:
    """{sport: {reported_at, source, players: {norm_name: status}}} from saved snapshots.

    Picks the newest report issued at or before ``as_of`` (never a later one)."""
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    out: dict = {}
    for sport, cands in _injury_candidates(slate_dates, root).items():
        if as_of is not None:
            cands = [c for c in cands if c[0] <= as_of]
        if not cands:
            continue
        # newest; on ties prefer the official NBA report
        cands.sort(key=lambda c: (c[0], c[2]))
        ts, f, official = cands[-1]
        rec = {"reported_at": ts.isoformat(), "source": _rel(f, root), "players": None}
        if official:
            txt = f if f.suffix == ".txt" else None
            if txt is None:
                sib = f.with_suffix(".txt")
                txt = sib if sib.exists() else None
            if txt is None:  # extracted text of this same edition only
                same = sorted(f.parent.glob(f.stem + "*.txt"))
                txt = same[0] if same else None
            if txt is not None:
                rec["players"] = _nba_official_players(txt)
                rec["status_source"] = _rel(txt, root)
            if rec["players"] is None:  # fall back to the newest ESPN NBA snapshot at/before ts
                espn = [c for c in cands if not c[2] and c[1].suffix == ".json"]
                if espn:
                    try:
                        rec["players"] = _players_from_espn(json.loads(espn[-1][1].read_text(encoding="utf-8")))
                        rec["status_source"] = _rel(espn[-1][1], root)
                    except Exception:
                        pass
        elif "near_tip" in f.name:
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                players = {}
                for inj in data.get("injuries_slate") or []:
                    nm = _norm_name(inj.get("player"))
                    if nm:
                        players[nm] = str(inj.get("espn_status") or inj.get("status") or "").strip()
                rec["players"] = players or None
            except Exception:
                pass
            if rec["players"] is None:
                espn = [c for c in cands if c[1].suffix == ".json" and "near_tip" not in c[1].name]
                if espn:
                    try:
                        rec["players"] = _players_from_espn(json.loads(espn[-1][1].read_text(encoding="utf-8")))
                        rec["status_source"] = _rel(espn[-1][1], root)
                    except Exception:
                        pass
        elif f.suffix == ".json":
            try:
                rec["players"] = _players_from_espn(json.loads(f.read_text(encoding="utf-8")))
            except Exception:
                pass
        out[sport] = rec
    return out

def load_goalies(slate_dates: Sequence[Any], repo_root: Optional[Path] = None) -> dict:
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    try:
        return pg.load_repo_nhl_goalies(slate_dates, root) or {}
    except Exception:
        return {}


def load_game_states(slate_dates: Sequence[Any], repo_root: Optional[Path] = None,
                     as_of: Optional[datetime] = None) -> dict:
    """ESPN scoreboard snapshots: {(sport, AWAY, HOME): {state, start, source, as_of}}."""
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    out: dict = {}
    for d in slate_dates:
        ds = d.isoformat() if hasattr(d, "isoformat") else str(d)
        snap = root / "research" / "availability" / "snapshots" / ds
        if not snap.is_dir():
            continue
        for sport in CORE_SPORTS:
            cands = list(snap.glob(f"{sport}_sb_*PT.json"))
            if as_of is not None:  # never use a scoreboard saved after the audit time
                cands = [c for c in cands if c.stat().st_mtime <= as_of.timestamp() + 1]
            f = _latest_file(cands)
            if f is None:
                continue
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            as_of = datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc)
            for e in data.get("events") or []:
                comp = (e.get("competitions") or [{}])[0]
                home = away = None
                for c in comp.get("competitors") or []:
                    ab = str((c.get("team") or {}).get("abbreviation") or "").upper()
                    if c.get("homeAway") == "home":
                        home = ab
                    elif c.get("homeAway") == "away":
                        away = ab
                st = ((comp.get("status") or {}).get("type") or {})
                if home and away:
                    out[(sport, away, home)] = {
                        "state": st.get("state"), "status": st.get("name"),
                        "start": e.get("date"), "source": _rel(f, root),
                        "as_of": as_of.isoformat(), "event_id": e.get("id"),
                    }
    return out


def load_context(slate_dates: Sequence[Any], repo_root: Optional[Path] = None) -> dict:
    """Ref / weather context from saved ESPN game summaries, when present."""
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    out: dict = {"weather": {}, "officials": {}, "pace": {}, "sources": []}
    for d in slate_dates:
        ds = d.isoformat() if hasattr(d, "isoformat") else str(d)
        snap = root / "research" / "availability" / "snapshots" / ds
        if not snap.is_dir():
            continue
        seen: dict = {}
        for f in sorted(snap.glob("*_summary_*_*.json")):
            m = re.match(r"^([a-z]+)_summary_(\d+)_", f.name)
            if m:
                seen[(m.group(1), m.group(2))] = f
        for (sport, eid), f in seen.items():
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            gi = data.get("gameInfo") or {}
            as_of = datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc).isoformat()
            rel = _rel(f, root)
            out["sources"].append(rel)
            if gi.get("weather"):
                out["weather"][f"{sport}:{eid}"] = {"weather": gi["weather"], "as_of": as_of, "source": rel}
            officials = gi.get("officials") or data.get("officials")
            if officials:
                out["officials"][f"{sport}:{eid}"] = {"officials": officials, "as_of": as_of, "source": rel}
    return out


def _lookup_game_state(states: Mapping, sport: str, leg: Mapping[str, Any]) -> Optional[dict]:
    try:
        code = pg.bp87_leg_game_code(leg) or ""
    except Exception:
        code = ""
    m = re.match(r"^\d{2}[A-Z]{3}\d{2}(?:\d{4})?([A-Z]+)$", code)
    if not m:
        return None
    teams = m.group(1)
    for (sp, away, home), rec in states.items():
        if sp == sport and teams == away + home:
            return dict(rec, away=away, home=home)
    return None


# -------------------------------------------------------- portfolio (prior tickets)

def _no_reuse_across_ladders_allowed() -> bool:
    """GB-213: the same default-on policy flag used by the ladder builder."""
    try:
        cfg = json.loads((REPO_ROOT / "research" / "live_snipe" / "leg_policy_v2.json").read_text())
        return cfg.get("allow_no_reuse_across_ladders", True) is True
    except Exception:
        return False


def load_prior_slate_tickets(ticket: Mapping[str, Any], legs: Sequence[Any],
                             combos_path: Optional[Union[str, Path]] = None) -> tuple:
    try:
        rows = pg.load_bp87_slate_tickets(
            slate_date=ticket.get("slate_date") or ticket.get("date"), legs=legs,
            combos_path=combos_path if combos_path is not None else DEFAULT_COMBOS_JSONL)
        return rows, None
    except Exception as exc:
        return [], f"slate history unreadable ({type(exc).__name__})"


def _prior_items(prior: Iterable[Any], me: str) -> list:
    out = []
    for j, pt in enumerate(prior or []):
        if isinstance(pt, Mapping):
            label = str(pt.get("ticket_id") or pt.get("tag") or pt.get("slip_id") or f"prior[{j}]")
            legs = pt.get("legs") or []
        else:
            label, legs = f"prior[{j}]", pt
        if label == me:
            continue  # a ticket never conflicts with its own logged receipt
        for l in legs if isinstance(legs, list) else []:
            if isinstance(l, Mapping):
                out.append((label, l))
            elif isinstance(l, str):
                if "|" in l:
                    tk, sd = l.rsplit("|", 1)
                    out.append((label, {"ticker": tk, "side": sd}))
                else:
                    out.append((label, {"ticker": l}))
    return out


def _strip(t: str) -> str:
    try:
        return pg._bp87_strip_prot_ticker(t)
    except Exception:
        return t


# ------------------------------------------------------------- RFQ quote log

def _quote_mult(q: Mapping[str, Any]) -> Optional[float]:
    for f in ("multiple", "multiplier", "filled_mult", "fill_multiple"):
        v = _num(q.get(f))
        if v:
            return v
    c = None
    for f in ("contracts", "no_contracts_fp", "count"):
        c = _num(q.get(f))
        if c:
            break
    a = _num(q.get("all_in"))
    if c and a:
        return c / a
    y = None
    for f in ("yes_price", "yes_price_dollars", "price"):
        y = _num(q.get(f))
        if y:
            break
    if y:
        return 1.0 / y
    nb = _num(q.get("no_bid_dollars"))
    if nb is not None and 0 < nb < 1:
        return 1.0 / (1.0 - nb)
    return None


def rfq_quote_shopping_log(ticket: Mapping[str, Any], rfq: Optional[Mapping[str, Any]] = None) -> dict:
    src = dict(rfq or {})
    quotes: list = []
    for q in src.get("quotes") or []:
        if isinstance(q, Mapping):
            quotes.append(dict(q))
    for att in (src.get("rfq_attempts") or ticket.get("rfq_attempts") or []):
        if isinstance(att, Mapping):
            for q in att.get("quotes") or []:
                if isinstance(q, Mapping):
                    quotes.append(dict(q, rfq_id=att.get("rfq_id")))
    for q in ticket.get("quotes_seen") or ticket.get("quotes") or []:
        if isinstance(q, Mapping):
            quotes.append(dict(q))
    chosen = src.get("chosen_quote") or ticket.get("chosen_quote")
    seen, uniq = set(), []
    for q in quotes:
        k = q.get("id") or q.get("quote_id") or json.dumps(q, sort_keys=True, default=str)
        if k in seen:
            continue
        seen.add(k)
        uniq.append(q)
    rows = []
    for q in uniq:
        mu = _quote_mult(q)
        rows.append({
            "quote_id": q.get("id") or q.get("quote_id"),
            "maker_id": q.get("creator_id") or q.get("maker_id") or q.get("maker"),
            "multiple": round(mu, 6) if mu else None,
            "fill_to_fair": _num(q.get("fill_fair")) if q.get("fill_fair") is not None else _num(q.get("fill_to_fair")),
            "rejected": q.get("rejected") or [],
            "rfq_id": q.get("rfq_id") or src.get("rfq_id") or ticket.get("rfq_id"),
        })
    ranked = sorted([r for r in rows if r["multiple"] is not None], key=lambda r: -r["multiple"])
    best = ranked[0] if ranked else None
    second = ranked[1] if len(ranked) > 1 else None
    fair = None
    for f in ("fair_mult", "posted_mult", "fair_multiplier"):
        fair = _num(src.get(f)) or _num(ticket.get(f))
        if fair:
            break
    if fair is None:
        asks = [pg.leg_side_ask(l) for l in ticket_legs(ticket) if isinstance(l, Mapping)]
        if asks and all(a and a > 0 for a in asks):
            fair = 1.0 / math.prod(asks)
    fill = None
    for f in ("fill_multiple_net", "fill_multiple", "fill_multiplier"):
        fill = _num(src.get(f)) or _num(ticket.get(f))
        if fill:
            break
    if fill is None and isinstance(chosen, Mapping):
        fill = _quote_mult(chosen)
    maker = None
    if isinstance(chosen, Mapping):
        maker = chosen.get("creator_id") or chosen.get("maker_id")
    if maker is None and best:
        maker = best.get("maker_id")
    chosen_id = chosen.get("id") if isinstance(chosen, Mapping) else None
    out = {
        "status": PASS if rows or chosen else UNVERIFIED,
        "rfq_id": src.get("rfq_id") or ticket.get("rfq_id"),
        "best_quote": best,
        "second_best_quote": second,
        "chosen_quote_id": chosen_id,
        "chosen_is_best": (chosen_id == best["quote_id"]) if (chosen_id and best) else None,
        "maker_id": maker,
        "fair_multiplier": round(fair, 6) if fair else None,
        "fill_multiplier": round(fill, 6) if fill else None,
        "best_vs_second_spread": (round(best["multiple"] - second["multiple"], 6)
                                  if best and second else None),
        "fill_to_fair": round(fill / fair, 6) if fill and fair else None,
        "fill_vs_best_edge": (round(fill / best["multiple"] - 1.0, 6)
                              if fill and best and best["multiple"] else None),
        "n_quotes_seen": len(rows),
        "all_quotes_seen": rows,
    }
    if not rows and not chosen:
        out["reason"] = "no RFQ quotes supplied or logged on the ticket"
    elif best and fill and fill + 1e-9 < best["multiple"]:
        out["note"] = "filled below the best quote seen"
    return out


# ------------------------------------------------------------- maker scare-off

def _top_of_book(ob: Any, side: str) -> Optional[dict]:
    """Best bid on the leg's side from a Kalshi orderbook snapshot (orderbook / orderbook_fp)."""
    if not isinstance(ob, Mapping):
        return None
    book = ob.get("orderbook_fp") or ob.get("orderbook") or ob
    key = "yes" if side == "yes" else "no"
    levels = None
    if isinstance(book, Mapping):
        for k in (f"{key}_dollars", key):
            if isinstance(book.get(k), list):
                levels = book.get(k)
                break
    if levels is None and isinstance(ob.get("bids"), list):
        levels = ob.get("bids")
    if not levels:
        return None
    best = None
    for lv in levels:
        try:
            p, q = float(lv[0]), float(lv[1])
        except Exception:
            continue
        if p > 1.0:
            p = p / 100.0
        if best is None or p > best["price"]:
            best = {"price": round(p, 4), "size": q}
    return best


def maker_scare_off_check(leg: Mapping[str, Any], side: str) -> Optional[dict]:
    ask = pg.leg_side_ask(leg)
    try:
        bid = pg.leg_side_bid(leg)
    except Exception:
        bid = None
    prices = [p for p in (ask, bid) if p is not None]
    obs = leg.get("orderbook_snapshots") or leg.get("orderbooks")
    tops = [t for t in (_top_of_book(o, side) for o in obs) if t] if isinstance(obs, list) else []
    in_band = any(p >= MAKER_BAND_LOW - 1e-9 for p in prices) or \
        any(t["price"] >= MAKER_BAND_LOW - 1e-9 for t in tops)
    if not in_band:
        return None
    rec: dict = {"side_ask": ask, "side_bid": bid, "top_of_book": tops}
    explicit = leg.get("top_maker_stayed")
    if explicit is True:
        rec.update(status=PASS, detail="top maker stayed in (caller-verified)")
    elif explicit is False or leg.get("maker_scared_off") is True:
        rec.update(status=BLOCK, detail="top maker at 99c-100c pulled / scared off")
    elif len(tops) >= 2:
        first, last = tops[0], tops[-1]
        if last["price"] < MAKER_BAND_LOW - 1e-9 or last["size"] <= 0:
            rec.update(status=BLOCK, detail=f"top maker left: top {first['price']} -> {last['price']}")
        elif last["size"] < first["size"] * 0.5:
            rec.update(status=FLAG, detail=f"top-of-book size fell {first['size']} -> {last['size']}")
        else:
            rec.update(status=PASS, detail="top maker stayed in across snapshots")
    else:
        rec.update(status=UNVERIFIED, detail="99c-100c leg without orderbook snapshots / maker confirmation")
    return rec


# ------------------------------------------------------------------- the audit

def _slate_dates(ticket: Mapping[str, Any], legs: Sequence[Any]) -> list:
    try:
        ds = pg._late_slate_dates([l for l in legs if isinstance(l, Mapping)], ticket)
        if ds:
            return list(ds)
    except Exception:
        pass
    for f in ("slate_date", "date"):
        v = ticket.get(f)
        if isinstance(v, str):
            try:
                return [datetime.fromisoformat(v[:10]).date()]
            except ValueError:
                pass
    return [datetime.now(PT).date()]


def _leg_start(leg: Mapping[str, Any], gs: Optional[Mapping[str, Any]]) -> Optional[datetime]:
    for f in ("tip", "start_time", "tip_time", "game_start", "start_time_pt", "commence_time",
              "start_utc", "start_ts", "dabble_start_utc", "espn_start_utc"):
        d = _parse_dt(leg.get(f))
        if d is not None:
            return d
    if gs:
        return _parse_dt(gs.get("start"))
    return None


def audit_ticket(
    ticket: Mapping[str, Any],
    *,
    venue: Optional[str] = None,
    now: Optional[datetime] = None,
    prior_tickets: Optional[Iterable[Any]] = None,
    combos_path: Optional[Union[str, Path]] = None,
    load_slate_history: bool = True,
    sharp_mode: str = "offline",
    sharp_payloads: Optional[Mapping[str, Any]] = None,
    sharp_lookup: Optional[Mapping[str, Any]] = None,
    sharp_cache_dir: Optional[Union[str, Path]] = None,
    injury_index: Optional[Mapping[str, Any]] = None,
    goalie_confirmations: Optional[Mapping[str, Any]] = None,
    game_states: Optional[Mapping[Any, Any]] = None,
    context: Optional[Mapping[str, Any]] = None,
    market_status: Optional[Mapping[str, Any]] = None,
    rfq: Optional[Mapping[str, Any]] = None,
    repo_root: Optional[Union[str, Path]] = None,
    write: bool = False,
    receipt_dir: Optional[Union[str, Path]] = None,
    stage: str = "pre_bet",
) -> dict:
    """Run the 4-pillar pre-bet audit and return the receipt dict (written if write=True)."""
    t_start = time.monotonic()
    now = _parse_dt(now) if now is not None else datetime.now(timezone.utc)
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    ven = detect_venue(ticket, venue)
    tid = ticket_id_of(ticket)
    legs = ticket_legs(ticket)
    dates = _slate_dates(ticket, legs)
    slate = str(ticket.get("slate_date") or ticket.get("date") or dates[0].isoformat())[:10]
    ck = _Checks()
    leg_rows: list = []

    # ---------------- pillar 1: standing rules
    P1 = "standing_rules"
    if not legs:
        ck.add(P1, "legs_present", BLOCK, "ticket has no legs")
    if ven == "dabble":
        n = len(legs)
        ck.add(P1, "dabble_exactly_16_legs", PASS if n == DABBLE_REQUIRED_LEGS else BLOCK,
               f"{n} legs (Dabble requires exactly {DABBLE_REQUIRED_LEGS})", leg_count=n)
    sports_seen = []
    for i, leg in enumerate(legs):
        if not isinstance(leg, Mapping):
            ck.add(P1, "leg_shape", BLOCK, "leg is not an object", leg_index=i)
            continue
        tk = leg_ticker(leg)
        sp = leg_sport(leg)
        sports_seen.append(sp)
        side = leg_side(leg, ven)
        row = {"leg_index": i, "ticker": tk or None, "player": leg.get("player"), "sport": sp,
               "side": side, "checks": {}}
        leg_rows.append(row)
        if sp not in CORE_SPORTS:
            st = BLOCK if not sp.startswith("unknown") else UNVERIFIED
            ck.add(P1, "core_6_sports_only", st, f"sport {sp!r} is not one of NBA/NFL/NHL/NCAAB/NCAAF/MLB"
                   if st == BLOCK else f"sport could not be determined ({sp})", leg_index=i, ticker=tk)
            row["checks"]["core_sport"] = st
        else:
            row["checks"]["core_sport"] = PASS
        if ven == "kalshi":
            if pg.is_ncaawb_leg(leg):
                ck.add(P1, "zero_ncaawb_on_kalshi", BLOCK, "Women's college basketball leg on a Kalshi ticket",
                       leg_index=i, ticker=tk)
                row["checks"]["ncaawb_kalshi"] = BLOCK
            if side == "yes" and is_player_prop(leg):
                if is_prot_leg(leg):
                    row["checks"]["prot_yes_player_prop"] = PASS
                else:
                    ck.add(P1, "prot_mandatory_yes_player_prop", BLOCK,
                           "YES player prop is not a *PROT Protected Picks market",
                           leg_index=i, ticker=tk)
                    row["checks"]["prot_yes_player_prop"] = BLOCK
    if legs and all(s in CORE_SPORTS for s in sports_seen):
        ck.add(P1, "core_6_sports_only", PASS, f"sports: {sorted(set(sports_seen))}")
    if ven == "kalshi" and legs and not any(c["check"] == "zero_ncaawb_on_kalshi" for c in ck.items):
        ck.add(P1, "zero_ncaawb_on_kalshi", PASS, "no women's college basketball legs")
    if ven == "kalshi" and legs and not any(c["check"] == "prot_mandatory_yes_player_prop" for c in ck.items):
        ck.add(P1, "prot_mandatory_yes_player_prop", PASS, "every YES player prop is *PROT (or none)")

    # ---------------- pillar 2: probability & sharp consensus
    P2 = "probability_sharp"
    if sharp_payloads is None:
        payloads, sharp_stats = fetch_sharp_payloads(
            [s for s in sports_seen if s in CORE_SPORTS], mode=sharp_mode, cache_dir=sharp_cache_dir)
    else:
        payloads, sharp_stats = dict(sharp_payloads), {"mode": "supplied", "errors": [], "sources": {}}
    prob_rows = []
    for row in leg_rows:
        leg = legs[row["leg_index"]]
        i, tk, sp, side = row["leg_index"], row["ticker"] or "", row["sport"], row["side"]
        cp, used, probs = calibrated_p(leg, ven)
        proxy, why = is_price_proxy_leg(leg, ven)
        if proxy:
            if leg_screened(leg):
                ck.add(P2, "unscreened_price_proxy", FLAG, f"price-proxy leg ({why}) explicitly screened",
                       leg_index=i, ticker=tk)
                row["checks"]["price_proxy"] = FLAG
            else:
                ck.add(P2, "unscreened_price_proxy", BLOCK, f"unscreened price-proxy leg ({why})",
                       leg_index=i, ticker=tk)
                row["checks"]["price_proxy"] = BLOCK
        if probs:
            ck.add(P2, "calibrated_model_p", BLOCK, "; ".join(probs), leg_index=i, ticker=tk)
            row["checks"]["calibrated"] = BLOCK
        else:
            row["checks"]["calibrated"] = PASS
        sh = sharp_no_vig_for_leg(leg, sp, side, payloads, ven, sharp_lookup)
        diff = None
        if sh["status"] == PASS and cp is not None:
            diff = round(cp - sh["sharp_no_vig_p"], 6)
            if abs(diff) > SHARP_DISAGREE_CAP + 1e-12:
                sh_status = BLOCK
                ck.add(P2, "sharp_disagreement_gt_7pp", BLOCK,
                       f"hard disagreement: calibrated {cp:.4f} vs sharp no-vig {sh['sharp_no_vig_p']:.4f} "
                       f"({diff * 100:+.1f} pp > {SHARP_DISAGREE_CAP * 100:.0f} pp)", leg_index=i, ticker=tk)
            else:
                sh_status = PASS
        else:
            sh_status = UNVERIFIED
            ck.add(P2, "sharp_consensus", UNVERIFIED, sh.get("reason") or "sharp consensus unavailable",
                   leg_index=i, ticker=tk)
        row["checks"]["sharp"] = sh_status
        prob_rows.append({"leg_index": i, "ticker": tk or None, "calibrated_p": cp,
                          "calibrated_field": used, "raw_model_p": _num(leg.get("model_p")),
                          "calibration_problems": probs, "price_proxy": proxy,
                          "sharp": sh, "cal_minus_sharp": diff, "sharp_status": sh_status})
    if leg_rows and all(r["checks"].get("calibrated") == PASS for r in leg_rows):
        ck.add(P2, "calibrated_model_p", PASS, "every leg carries a calibrated probability")

    # ---------------- pillar 3: availability & context
    P3 = "availability_context"
    inj = dict(injury_index) if injury_index is not None else load_injury_index(dates, root, as_of=now)
    goalies = dict(goalie_confirmations) if goalie_confirmations is not None else load_goalies(dates, root)
    states = dict(game_states) if game_states is not None else load_game_states(dates, root, as_of=now)
    ctx = dict(context) if context is not None else load_context(dates, root)
    inj_summary = {}
    for sp in sorted(set(s for s in sports_seen if s in CORE_SPORTS)):
        rec = inj.get(sp)
        if not rec:
            inj_summary[sp] = {"status": UNVERIFIED, "reason": "no saved injury report"}
            ck.add(P3, "injury_report_fresh", UNVERIFIED, f"no saved {sp} injury report for {slate}")
            continue
        rep_at = _parse_dt(rec.get("reported_at"))
        age = _age_min(rep_at, now)
        st = PASS if age is not None and age <= INJURY_STALE_MIN else (FLAG if age is not None else UNVERIFIED)
        inj_summary[sp] = {"status": st, "source": rec.get("source"), "reported_at_utc": _iso_utc(rep_at),
                           "reported_at_pt": _iso_pt(rep_at), "age_min": age,
                           "player_statuses_loaded": rec.get("players") is not None,
                           "stale_threshold_min": INJURY_STALE_MIN}
        ck.add(P3, "injury_report_fresh", st,
               f"{sp} report age {age} min" + (" (stale)" if st == FLAG else ""))
    goalie_rows = []
    for row in leg_rows:
        leg = legs[row["leg_index"]]
        i, tk, sp = row["leg_index"], row["ticker"] or "", row["sport"]
        live = bool(leg.get("live") or leg.get("is_live") or leg.get("live_ingame"))
        # market status
        ms = None
        if market_status and tk in market_status:
            ms = market_status[tk]
            ms = ms.get("status") if isinstance(ms, Mapping) else ms
        if ms is None:
            ms = leg.get("market_status") or leg.get("status")
        gs = _lookup_game_state(states, sp, leg) if ven == "kalshi" else None
        start = _leg_start(leg, gs)
        closed = []
        if isinstance(ms, str) and ms.strip().lower() in CLOSED_STATUSES:
            closed.append(f"market status {ms}")
        if leg.get("settled") is True or leg.get("closed") is True:
            closed.append("leg marked settled/closed")
        if start is not None and start <= now and not live:
            closed.append(f"game already started ({_iso_pt(start)} PT)")
        if gs and gs.get("state") in ("in", "post") and not live and (start is None or start <= now):
            closed.append(f"scoreboard state {gs.get('status') or gs.get('state')}")
        if closed:
            ck.add(P3, "zero_closed_settled_started", BLOCK, "; ".join(closed), leg_index=i, ticker=tk)
            row["checks"]["open_market"] = BLOCK
        elif start is None and ms is None and gs is None:
            ck.add(P3, "zero_closed_settled_started", UNVERIFIED, "no start time or market status",
                   leg_index=i, ticker=tk)
            row["checks"]["open_market"] = UNVERIFIED
        else:
            row["checks"]["open_market"] = PASS
        row["start_utc"], row["start_pt"] = _iso_utc(start), _iso_pt(start)
        row["market_status"] = ms
        row["scoreboard"] = {k: gs.get(k) for k in ("state", "status", "source", "as_of")} if gs else None
        # player injury status
        player = leg.get("player")
        if player and sp in CORE_SPORTS:
            rec = inj.get(sp) or {}
            players = rec.get("players")
            explicit = str(leg.get("injury_status") or "").strip().lower()
            status = None
            if isinstance(players, Mapping):
                status = players.get(_norm_name(player))
            st_l = str(status or "").strip().lower()
            if st_l in HARD_OUT or explicit in HARD_OUT:
                ck.add(P3, "player_availability", BLOCK, f"{player}: {status or leg.get('injury_status')}",
                       leg_index=i, ticker=tk)
                row["checks"]["player_status"] = BLOCK
            elif st_l in QUESTIONABLE or explicit in QUESTIONABLE:
                ck.add(P3, "player_availability", FLAG, f"{player}: {status or leg.get('injury_status')}",
                       leg_index=i, ticker=tk)
                row["checks"]["player_status"] = FLAG
            elif players is None:
                ck.add(P3, "player_availability", UNVERIFIED, f"{player}: no player status list for {sp}",
                       leg_index=i, ticker=tk)
                row["checks"]["player_status"] = UNVERIFIED
            else:
                row["checks"]["player_status"] = PASS
            row["injury_status"] = status or leg.get("injury_status")
        # NHL goalies
        if sp == "nhl" and not live:
            code = None
            try:
                code = pg._late_event_code(leg)
                teams = pg._late_nhl_teams(code)
                if not teams:
                    short = str(leg.get("short") or leg.get("game") or "")
                    m2 = re.match(r"^\s*([A-Za-z]{2,3})\s*(?:@|vs\.?|at)\s*([A-Za-z]{2,3})\s*$", short)
                    if m2:
                        teams = (pg._late_nhl_norm(m2.group(1).upper()), pg._late_nhl_norm(m2.group(2).upper()))
                        code = code or f"{teams[0]}@{teams[1]}"
                rec = pg._late_goalie_lookup(goalies, code, teams)
                ok, why = pg._late_goalie_confirmed(rec)
            except Exception as exc:
                rec, ok, why = None, False, f"goalie lookup error {type(exc).__name__}"
            as_of = _parse_dt(rec.get("as_of")) if isinstance(rec, Mapping) else None
            g_age = _age_min(as_of, now)
            if rec is None:
                gst = UNVERIFIED
            elif g_age is not None and g_age < -1:
                gst, why = UNVERIFIED, f"only goalie data saved after the audit time ({why})"
            elif ok and (g_age is None or g_age <= GOALIE_STALE_MIN):
                gst = PASS
            else:
                gst = FLAG
            if gst != PASS:
                ck.add(P3, "nhl_starting_goalies_confirmed", gst,
                       f"{why}" + (f"; goalie data age {g_age} min" if g_age is not None else ""),
                       leg_index=i, ticker=tk)
            row["checks"]["nhl_goalies"] = gst
            goalie_rows.append({"leg_index": i, "game": code, "status": gst, "detail": why,
                                "as_of_utc": _iso_utc(as_of), "as_of_pt": _iso_pt(as_of), "age_min": g_age,
                                "record": dict(rec) if isinstance(rec, Mapping) else None})
    if leg_rows and all(r["checks"].get("open_market") == PASS for r in leg_rows):
        ck.add(P3, "zero_closed_settled_started", PASS, "no closed/settled/started legs")
    ctx_summary = {}
    for kind in ("officials", "weather", "pace"):
        supplied = ticket.get(f"{kind}_context") or (ctx.get(kind) if isinstance(ctx, Mapping) else None)
        if supplied:
            ctx_summary[kind] = {"status": PASS, "data": supplied}
        else:
            ctx_summary[kind] = {"status": UNVERIFIED,
                                 "reason": f"no {kind} context on disk or supplied for this slate"}
            ck.add(P3, f"{kind}_context", UNVERIFIED, ctx_summary[kind]["reason"])
    ctx_summary["sources"] = ctx.get("sources") if isinstance(ctx, Mapping) else None

    # ---------------- pillar 4: microstructure & portfolio
    P4 = "microstructure_portfolio"
    hist_err = None
    prior = list(prior_tickets or [])
    loaded = False
    if load_slate_history and ven == "kalshi":
        rows, hist_err = load_prior_slate_tickets(ticket, legs, combos_path)
        prior += rows
        loaded = hist_err is None
    def _placed_at(pt: Any) -> Optional[datetime]:
        if not isinstance(pt, Mapping):
            return None
        for f in ("ts_pt", "placed_at", "logged_at_pt", "created_time", "filled_at"):
            d = _parse_dt(pt.get(f))
            if d is not None:
                return d
        return None
    n_later = 0
    kept = []
    for pt in prior:
        pa_ = _placed_at(pt)
        if pa_ is not None and pa_ > now:
            n_later += 1
            continue
        kept.append(pt)
    prior = kept
    items = _prior_items(prior, tid)
    dup_hits, contra_hits = [], []
    no_ids_prior: dict = {}
    for label, pl in items:
        psd = leg_side(pl, ven)
        if psd == "no" or (psd == "" and ven == "kalshi"):
            for idk in pg.bp87_no_leg_identity(pl):
                no_ids_prior.setdefault(idk, set()).add(label)
    seen_no: list = []
    for row in leg_rows:
        leg = legs[row["leg_index"]]
        i, tk, side = row["leg_index"], row["ticker"] or "", row["side"]
        if ven == "kalshi" and side == "no":
            ids = pg.bp87_no_leg_identity(leg)
            labels = sorted(set().union(*[no_ids_prior.get(k, set()) for k in ids]) if ids else set())
            if any(ids & s for s in seen_no):
                labels.append("this ticket")
            seen_no.append(ids)
            if labels:
                dup_hits.append({"leg_index": i, "ticker": tk, "prior_tickets": labels})
                allowed = _no_reuse_across_ladders_allowed() and "this ticket" not in labels
                if allowed:
                    row["checks"]["dup_no"] = FLAG
                    ck.add(P4, "no_duplicate_no_legs_across_tickets", FLAG,
                           f"NO leg reuse across ladders allowed (GB-213): also on {', '.join(labels)}",
                           leg_index=i, ticker=tk)
                else:
                    ck.add(P4, "no_duplicate_no_legs_across_tickets", BLOCK,
                           f"NO leg already used on {', '.join(labels)}", leg_index=i, ticker=tk)
            else:
                row["checks"]["dup_no"] = PASS
        if ven == "kalshi" and side in ("yes", "no"):
            opp = "no" if side == "yes" else "yes"
            for label, pl in items:
                if leg_side(pl, ven) == opp and pg._bp87_same_contract_family(leg, pl):
                    contra_hits.append({"leg_index": i, "ticker": tk, "side": side,
                                        "other": leg_ticker(pl), "other_side": opp, "ticket": label})
            for j, other in enumerate(legs[:i]):
                if isinstance(other, Mapping) and leg_side(other, ven) == opp and \
                        pg._bp87_same_contract_family(leg, other):
                    contra_hits.append({"leg_index": i, "ticker": tk, "side": side,
                                        "other": leg_ticker(other), "other_side": opp, "ticket": "this ticket"})
        ms = maker_scare_off_check(leg, side) if ven == "kalshi" else None
        if ms is not None:
            row["maker_scare_off"] = ms
            ck.add(P4, "maker_scare_off_99c_100c", ms["status"], ms["detail"], leg_index=i, ticker=tk)
    for h in contra_hits:
        ck.add(P4, "no_cross_ticket_contradictions", BLOCK,
               f"{h['ticker']} {h['side'].upper()} contradicts {h['other']} {h['other_side'].upper()} on {h['ticket']}",
               leg_index=h["leg_index"], ticker=h["ticker"])
    if hist_err:
        ck.add(P4, "slate_history", UNVERIFIED, hist_err)
    elif ven == "dabble":
        ck.add(P4, "portfolio_checks", PASS if not contra_hits else BLOCK,
               "Dabble slip: Kalshi NO-reuse / RFQ checks not applicable")
    elif ven == "kalshi":
        if not dup_hits:
            ck.add(P4, "no_duplicate_no_legs_across_tickets", PASS, f"checked against {len(prior)} prior tickets")
        if not contra_hits:
            ck.add(P4, "no_cross_ticket_contradictions", PASS, f"checked against {len(prior)} prior tickets")
    rfq_log = rfq_quote_shopping_log(ticket, rfq) if ven == "kalshi" else {"status": "N/A", "reason": "Dabble slip"}
    if ven == "kalshi":
        ck.add(P4, "rfq_quote_shopping_log", rfq_log["status"], rfq_log.get("reason") or
               f"{rfq_log['n_quotes_seen']} quotes logged")

    pillars = {
        "standing_rules": {"status": ck.status_of(P1), "sports": sorted(set(sports_seen)),
                           "leg_count": len(legs), "venue": ven},
        "probability_sharp": {"status": ck.status_of(P2), "legs": prob_rows,
                              "sharp_disagree_cap": SHARP_DISAGREE_CAP, "sharp_fetch": sharp_stats},
        "availability_context": {"status": ck.status_of(P3), "injury_reports": inj_summary,
                                 "nhl_goalies": goalie_rows, "context": ctx_summary,
                                 "checked_at_utc": _iso_utc(now), "checked_at_pt": _iso_pt(now)},
        "microstructure_portfolio": {"status": ck.status_of(P4), "prior_tickets_checked": len(prior),
                                     "later_tickets_excluded": n_later,
                                     "slate_history_loaded": loaded, "duplicate_no_legs": dup_hits,
                                     "cross_ticket_contradictions": contra_hits,
                                     "rfq_quote_shopping": rfq_log},
    }
    overall = _worst(p["status"] for p in pillars.values())
    receipt = {
        "schema": RECEIPT_SCHEMA,
        "audit_version": AUDIT_VERSION,
        "immutable": True,
        "stage": stage,
        "ticket_id": tid,
        "venue": ven,
        "slate_date": slate,
        "audited_at_utc": _iso_utc(now),
        "audited_at_pt": _iso_pt(now),
        "verdict": overall,
        "blocks": [c for c in ck.items if c["status"] == BLOCK],
        "flags": [c for c in ck.items if c["status"] == FLAG],
        "unverified": [c for c in ck.items if c["status"] == UNVERIFIED],
        "pillars": pillars,
        "legs": leg_rows,
        "ticket_snapshot": json.loads(json.dumps(ticket, default=str)),
        "placement_note": "audit only: never blocks or delays placement",
        "elapsed_s": round(time.monotonic() - t_start, 3),
    }
    receipt["ticket_snapshot_sha256"] = sha256_of(receipt["ticket_snapshot"])
    if write:
        receipt["receipt_write"] = write_receipt(receipt, receipt_dir)
    return receipt


# ---------------------------------------------------------- immutable receipts

_HASH_EXCLUDE = ("content_sha256", "receipt_write", "prev_receipt_sha256", "chain_sha256", "elapsed_s")


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)


def sha256_of(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def receipt_content_sha256(receipt: Mapping[str, Any]) -> str:
    return sha256_of({k: v for k, v in receipt.items() if k not in _HASH_EXCLUDE})


def _safe(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.\-]+", "_", str(s))[:80] or "UNKNOWN"


def _last_chain(log_path: Path) -> tuple:
    prev, n = None, 0
    if log_path.exists():
        with log_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                n += 1
                try:
                    prev = json.loads(line).get("chain_sha256") or prev
                except Exception:
                    continue
    return prev, n


def write_receipt(receipt: Mapping[str, Any], receipt_dir: Optional[Union[str, Path]] = None) -> dict:
    """Write-once content-addressed snapshot (chmod 444) + append-only hash-chained log.

    Re-auditing identical content returns the existing snapshot without rewriting it."""
    base = Path(receipt_dir) if receipt_dir is not None else DEFAULT_RECEIPT_DIR
    content = receipt_content_sha256(receipt)
    sub = base / _safe(receipt.get("slate_date") or "unknown")
    sub.mkdir(parents=True, exist_ok=True)
    path = sub / f"{_safe(receipt.get('ticket_id') or 'UNKNOWN')}_{content[:16]}.json"
    body = dict(receipt)
    body.pop("receipt_write", None)
    body["content_sha256"] = content
    created = False
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            if existing.get("content_sha256") != content or receipt_content_sha256(existing) != content:
                return {"written": False, "error": "existing snapshot hash mismatch (tampered?)",
                        "path": str(path), "content_sha256": content}
        except Exception:
            return {"written": False, "error": "existing snapshot unreadable", "path": str(path)}
    else:
        try:
            fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o444)
        except FileExistsError:
            fd = None
        if fd is not None:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(body, indent=1, sort_keys=True, default=str) + "\n")
            os.chmod(path, 0o444)
            created = True
    log_path = base / RECEIPT_LOG_NAME
    prev, n = _last_chain(log_path)
    entry = {"seq": n + 1, "ticket_id": receipt.get("ticket_id"), "venue": receipt.get("venue"),
             "slate_date": receipt.get("slate_date"), "stage": receipt.get("stage"),
             "verdict": receipt.get("verdict"), "audited_at_utc": receipt.get("audited_at_utc"),
             "audited_at_pt": receipt.get("audited_at_pt"), "content_sha256": content,
             "snapshot_path": str(path), "snapshot_created": created, "prev_receipt_sha256": prev,
             "n_blocks": len(receipt.get("blocks") or []), "n_flags": len(receipt.get("flags") or []),
             "n_unverified": len(receipt.get("unverified") or [])}
    entry["chain_sha256"] = hashlib.sha256(((prev or "") + canonical_json(entry)).encode("utf-8")).hexdigest()
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True, default=str) + "\n")
    return {"written": created, "already_existed": not created, "path": str(path),
            "content_sha256": content, "log_path": str(log_path), "seq": entry["seq"],
            "chain_sha256": entry["chain_sha256"]}


def verify_receipt(path: Union[str, Path]) -> dict:
    p = Path(path)
    try:
        rec = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"ok": False, "error": f"unreadable ({type(exc).__name__})"}
    calc = receipt_content_sha256(rec)
    mode = p.stat().st_mode
    return {"ok": calc == rec.get("content_sha256"), "content_sha256": rec.get("content_sha256"),
            "recomputed_sha256": calc, "read_only": not (mode & 0o222),
            "ticket_snapshot_ok": sha256_of(rec.get("ticket_snapshot")) == rec.get("ticket_snapshot_sha256")}


def verify_receipt_chain(receipt_dir: Optional[Union[str, Path]] = None) -> dict:
    base = Path(receipt_dir) if receipt_dir is not None else DEFAULT_RECEIPT_DIR
    log_path = base / RECEIPT_LOG_NAME
    prev, n, bad = None, 0, []
    if not log_path.exists():
        return {"ok": True, "entries": 0}
    with log_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            n += 1
            e = json.loads(line)
            chain = e.pop("chain_sha256", None)
            if e.get("prev_receipt_sha256") != prev or \
                    hashlib.sha256(((prev or "") + canonical_json(e)).encode("utf-8")).hexdigest() != chain:
                bad.append(n)
            prev = chain
            sp = Path(e.get("snapshot_path") or "")
            if sp.exists() and not verify_receipt(sp)["ok"]:
                bad.append(n)
    return {"ok": not bad, "entries": n, "bad_entries": bad}


def main(argv: Optional[Sequence[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Pre-bet 4-pillar audit with immutable receipt")
    ap.add_argument("ticket")
    ap.add_argument("--venue", choices=("kalshi", "dabble"))
    ap.add_argument("--sharp", choices=("offline", "live", "none"), default="offline")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--out-dir")
    ap.add_argument("--combos")
    ap.add_argument("--prior", help="JSON list of prior tickets")
    ap.add_argument("--verify", action="store_true", help="verify a receipt file instead")
    a = ap.parse_args(argv)
    if a.verify:
        print(json.dumps(verify_receipt(a.ticket), indent=1))
        return 0
    ticket = json.loads(Path(a.ticket).read_text(encoding="utf-8"))
    prior = json.loads(Path(a.prior).read_text(encoding="utf-8")) if a.prior else None
    rec = audit_ticket(ticket, venue=a.venue, sharp_mode=a.sharp, write=not a.no_write,
                       receipt_dir=a.out_dir, combos_path=a.combos, prior_tickets=prior)
    summary = {k: rec[k] for k in ("ticket_id", "venue", "verdict", "audited_at_pt")}
    summary["pillars"] = {k: v["status"] for k, v in rec["pillars"].items()}
    summary["blocks"] = [f"{c['check']}: {c.get('ticker') or ''} {c['detail']}" for c in rec["blocks"]]
    summary["flags"] = [f"{c['check']}: {c.get('ticker') or ''} {c['detail']}" for c in rec["flags"]]
    summary["n_unverified"] = len(rec["unverified"])
    summary["receipt"] = rec.get("receipt_write")
    print(json.dumps(summary, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
