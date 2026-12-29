#!/usr/bin/env python3
"""Fast anti-stall Kalshi parlay ladder placer (GB-150).

Places a 100x / 250x / 500x / 1000x ladder from one candidate pool with:
  * concurrent market refresh (ThreadPoolExecutor, 16 workers, retry/backoff),
  * standing-rule enforcement (*PROT on every YES player prop, moneyline YES
    (*GAME) and team-total YES allowed on core sports, no NCAAB / soccer /
    tennis / UFC, vetted extreme tail-total NO boosters (NHL Over 9.5+, NBA
    Over 255.5+, NFL Over 58.5+), no player NO ceilings,
    max 1 total-or-team-total per game, max 1 spread per team),
  * a pre-flight same-game conflict deduper (incl. team-total sums that
    guarantee a game total) and an in-memory duplicated_legs 400 handler
    that drops the conflicting booster and retries collections/create
    WITHOUT re-fetching markets,
  * the 4-pillar pre-bet audit (audit_ticket_prebet) + immutable receipt
    (write_prebet_receipt) before any write call,
  * logging compatible with data/real_kalshi_combos.jsonl (append_combo_row /
    build_combo_fill_row) and data/real_bets/<date>_<ticket>.json,
  * late-slate maker leg-count caps (12-26 legs scaled across the ladder when
    1-5 games are live) and a wave shared-leg cap (a leg in at most 2 tickets of
    a wave unless model_p - side_ask >= 5 pp),
  * a strict wall-clock budget (default 90 s) and a dry-run default.

SAFETY: dry-run is the default. Dry-run only issues GET requests; the transport
guard refuses every non-GET call. Live placement needs BOTH --live and
--confirm-live PLACE.

Usage:
  python3 research/live_snipe/fast_parlay_placer.py --pool pool.json --dry-run --label D27
  python3 research/live_snipe/fast_parlay_placer.py --rungs 100=r100.json 250=r250.json --dry-run
  python3 research/live_snipe/fast_parlay_placer.py --pool pool.json --live --confirm-live PLACE --stake 5
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Optional, Sequence
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

PT = ZoneInfo("America/Los_Angeles")
TRADE = "/trade-api/v2"
COLLECTION = "KXMVECROSSCATEGORY-R"
OUR_USER_ID = "<redacted>"
PLACER_NAME = "research/live_snipe/fast_parlay_placer.py"
DEFAULT_LADDER = (100.0, 250.0, 500.0, 1000.0)
# Posted (side-ask product) targets used by the gb148 ladder builder: makers quote
# below the posted product, so each rung aims higher than its fill target.
DEFAULT_POSTED_TARGETS = {100.0: 220.0, 250.0: 650.0, 500.0: 1600.0}

GAME_TOTAL_SERIES = frozenset({"KXNBATOTAL", "KXNFLTOTAL", "KXNHLTOTAL", "KXNCAAFTOTAL", "KXMLBTOTAL"})
TEAMTOTAL_SERIES = frozenset({
    "KXNBATEAMTOTAL", "KXNFLTEAMTOTAL", "KXNHLTEAMTOTAL", "KXNCAAFTEAMTOTAL", "KXMLBTEAMTOTAL"})
TEAM_SPREAD_SERIES = frozenset({
    "KXNBASPREAD", "KXNFLSPREAD", "KXNHLSPREAD", "KXNCAAFSPREAD", "KXMLBSPREAD"})
TEAM_TOTAL_SERIES = GAME_TOTAL_SERIES | TEAMTOTAL_SERIES
TEAM_BOOSTER_SERIES = TEAM_TOTAL_SERIES | TEAM_SPREAD_SERIES
EXCLUDED_SPORT_TOKENS = (
    "NCAAMB", "NCAAB", "NCAAWB", "CBB", "SOCCER", "MLS", "EPL", "LALIGA", "SERIEA", "BUNDES",
    "LIGUE1", "UCL", "UEL", "FIFA", "TENNIS", "ATP", "WTA", "UFC", "MMA",
)
CORE_SPORT_TOKENS = (("NCAAF", "NCAAF"), ("NBA", "NBA"), ("NFL", "NFL"), ("NHL", "NHL"), ("MLB", "MLB"))
PROTECTED_RULE_TEXT = "designated as protected"
MONEYLINE_SERIES = frozenset({"KXNBAGAME", "KXNFLGAME", "KXNHLGAME", "KXNCAAFGAME", "KXMLBGAME"})
# Extreme tail-total NO floors (research/live_snipe/tail_total_boosters.py, BP-88).
TAIL_TOTAL_MIN_LINE = {"KXNHLTOTAL": 9.5, "KXNBATOTAL": 255.5, "KXNFLTOTAL": 58.5}
LATE_SLATE_MAX_LIVE_GAMES = 5
LATE_SLATE_MIN_LEGS = 12
LATE_SLATE_MAX_LEGS = 26
SHARED_LEG_CAP = 2
SHARED_LEG_EDGE = 0.05
CONFLICT_CODES = frozenset({"duplicated_legs", "invalid_market_combination"})
UNAVAILABLE_CODES = frozenset({"invalid_parameters"})


class BudgetExceeded(RuntimeError):
    pass


class LiveGuardError(RuntimeError):
    pass


class Transport:
    """Wraps req(method, path, body) with a dry-run write guard, a deadline and counters."""

    def __init__(self, req, *, allow_writes: bool, deadline: Optional[float] = None):
        self._req = req
        self.allow_writes = allow_writes
        self.deadline = deadline
        self.calls: list = []
        self._lock = threading.Lock()

    def remaining(self) -> float:
        return float("inf") if self.deadline is None else self.deadline - time.monotonic()

    def __call__(self, method: str, path: str, body: Any = None):
        method = method.upper()
        if method != "GET" and not self.allow_writes:
            raise LiveGuardError("dry-run refused non-GET call %s %s" % (method, path))
        if self.remaining() <= 0:
            raise BudgetExceeded("time budget exhausted before %s %s" % (method, path))
        status, payload = self._req(method, path, body)
        with self._lock:
            self.calls.append((method, path.split("?")[0], int(status)))
        return status, payload


def default_req():
    from research.live_snipe import kq  # loads signing key from env
    return kq.req


def _f(x: Any) -> float:
    try:
        return float(x) if x not in (None, "") else 0.0
    except (TypeError, ValueError):
        return 0.0


def series_of(ticker: Any) -> str:
    return str(ticker or "").split("-")[0].upper()


def event_of(ticker: Any) -> str:
    parts = str(ticker or "").split("-")
    return "-".join(parts[:2]) if len(parts) >= 2 else str(ticker or "")


def game_key(ticker: Any, event_ticker: Optional[str] = None) -> str:
    """'KXNBATEAMTOTAL-26DEC26DETCHI' -> '26DEC26DETCHI' (shared across series)."""
    ev = event_ticker or event_of(ticker)
    parts = str(ev).split("-")
    return parts[1] if len(parts) >= 2 else str(ev)


def leg_team(leg: Mapping[str, Any]) -> Optional[str]:
    """Team code for team-total / spread legs from the strike suffix (CHI130, DET26, MINN28)."""
    parts = str(leg.get("ticker") or "").split("-")
    if len(parts) < 3:
        return None
    m = re.match(r"^([A-Z]+)", parts[2].upper())
    return m.group(1) if m else None


def strike_value(leg: Mapping[str, Any]) -> Optional[float]:
    if leg.get("floor_strike") not in (None, ""):
        return _f(leg.get("floor_strike"))
    parts = str(leg.get("ticker") or "").split("-")
    if len(parts) < 3:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)$", parts[2])
    return float(m.group(1)) - 0.5 if m else None


def sport_of(ticker: Any) -> str:
    s = series_of(ticker)
    for tok in EXCLUDED_SPORT_TOKENS:
        if tok in s:
            return "EXCLUDED"
    for tok, name in CORE_SPORT_TOKENS:
        if tok in s:
            return name
    return "UNKNOWN"


def is_team_booster(leg: Mapping[str, Any]) -> bool:
    return series_of(leg.get("ticker")) in TEAM_BOOSTER_SERIES


def is_moneyline_series(series: str) -> bool:
    return series in MONEYLINE_SERIES or (series.endswith("GAME") and sport_of(series) not in ("EXCLUDED", "UNKNOWN"))


def leg_kind(leg: Mapping[str, Any]) -> str:
    """prot_prop | player_prop | moneyline | team_total | game_total | spread | other."""
    s = series_of(leg.get("ticker"))
    if "PROT" in s:
        return "prot_prop"
    if is_moneyline_series(s):
        return "moneyline"
    if s in TEAMTOTAL_SERIES:
        return "team_total"
    if s in GAME_TOTAL_SERIES:
        return "game_total"
    if s in TEAM_SPREAD_SERIES:
        return "spread"
    if sport_of(s) in ("EXCLUDED", "UNKNOWN"):
        return "other"
    return "player_prop"


def total_line_of(leg: Mapping[str, Any]) -> Optional[float]:
    """Over line of a total market: floor_strike, else integer 'N+' ticker suffix - 0.5."""
    if leg.get("floor_strike") not in (None, ""):
        return _f(leg.get("floor_strike"))
    if leg.get("line") not in (None, ""):
        return _f(leg.get("line"))
    parts = str(leg.get("ticker") or "").split("-")
    if len(parts) >= 3:
        m = re.fullmatch(r"\d+(?:\.\d+)?", parts[-1])
        if m:
            return float(parts[-1]) - 0.5
    for f in ("title", "yes_sub_title", "market_title"):
        v = leg.get(f)
        if isinstance(v, str):
            m = re.search(r"[Oo]ver\s+(\d+(?:\.\d+)?)", v)
            if m:
                return float(m.group(1))
    return None


def extreme_tail_problem(leg: Mapping[str, Any]) -> Optional[str]:
    """Game-total NO must be a vetted extreme tail (BP-88 floors); never a tighter rung."""
    s = series_of(leg.get("ticker"))
    floor = TAIL_TOTAL_MIN_LINE.get(s)
    if floor is None:
        return "game-total NO on %s has no vetted extreme-tail rule" % s
    line = total_line_of(leg)
    if line is None:
        return "game-total NO line unknown (extreme-tail check fails closed)"
    if line + 1e-9 < floor:
        return "game-total NO Over %g is below the extreme-tail floor Over %g (never drop to tighter rungs)" % (line, floor)
    if leg.get("tail_vetted") is False:
        reasons = leg.get("tail_vet_reasons") or []
        return "tail-total NO not vetted by tail_total_boosters: %s" % ("; ".join(map(str, reasons))[:200] or "failed")
    return None


def side_of(leg: Mapping[str, Any]) -> str:
    return str(leg.get("side") or "yes").strip().lower()


def posted_multiplier(legs: Sequence[Mapping[str, Any]]) -> float:
    p = 1.0
    for l in legs:
        a = _f(l.get("side_ask"))
        if a <= 0:
            return float("inf")
        p *= 1.0 / a
    return p


def load_legs(path) -> list:
    data = json.loads(Path(path).read_text())
    if isinstance(data, Mapping):
        for k in ("legs", "candidates", "cands", "pool"):
            if isinstance(data.get(k), list):
                data = data[k]
                break
    if not isinstance(data, list):
        raise ValueError("%s: expected a list of legs" % path)
    out = []
    for item in data:
        if isinstance(item, str):
            out.append({"ticker": item, "side": "yes"})
        elif isinstance(item, Mapping):
            d = dict(item)
            d["ticker"] = d.get("ticker") or d.get("market_ticker")
            d["side"] = side_of(d)
            if d["ticker"]:
                out.append(d)
    return out


def fetch_markets(transport, tickers: Iterable[str], *, workers: int = 16, retries: int = 3,
                  backoff: float = 0.25):
    """GET /markets/{ticker} concurrently. Returns ({ticker: market}, {ticker: error})."""
    uniq = list(dict.fromkeys(t for t in tickers if t))
    markets: dict = {}
    errors: dict = {}

    def one(t):
        delay = backoff
        last = ""
        for attempt in range(retries + 1):
            try:
                s, b = transport("GET", "%s/markets/%s" % (TRADE, t))
            except BudgetExceeded as exc:
                return t, None, "budget: %s" % exc
            except Exception as exc:
                s, b = 0, {"error": str(exc)}
            if s == 200 and isinstance(b, Mapping) and isinstance(b.get("market"), Mapping):
                return t, dict(b["market"]), None
            last = "http %s" % s
            if s in (400, 401, 403, 404):
                break
            if attempt < retries:
                time.sleep(delay)
                delay *= 2
        return t, None, last

    if not uniq:
        return markets, errors
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(uniq)))) as ex:
        for t, m, err in ex.map(one, uniq):
            if m is not None:
                markets[t] = m
            else:
                errors[t] = err or "unknown"
    return markets, errors


def refresh_leg(leg: Mapping[str, Any], m: Optional[Mapping[str, Any]]) -> dict:
    rec = dict(leg)
    side = side_of(rec)
    rec["side"] = side
    if not m:
        rec["fetch_ok"] = False
        return rec
    ya, yb = _f(m.get("yes_ask_dollars")), _f(m.get("yes_bid_dollars"))
    na, nb = _f(m.get("no_ask_dollars")), _f(m.get("no_bid_dollars"))
    ask, bid = (ya, yb) if side == "yes" else (na, nb)
    rec.update(
        fetch_ok=True,
        market_ticker=rec["ticker"],
        event_ticker=m.get("event_ticker") or rec.get("event_ticker") or event_of(rec["ticker"]),
        status=m.get("status"),
        rules_secondary=m.get("rules_secondary") or "",
        yes_ask=ya, yes_bid=yb, no_ask=na, no_bid=nb,
        side_ask=ask, side_bid=bid, spread=round(ask - bid, 4),
        floor_strike=m.get("floor_strike"),
    )
    if not rec.get("title"):
        rec["title"] = (m.get("no_sub_title") if side == "no" else None) or m.get("yes_sub_title") or m.get("title")
    rec["game_key"] = game_key(rec["ticker"], rec.get("event_ticker"))
    rec["sport"] = sport_of(rec["ticker"])
    return rec


def standing_rule_problems(leg, *, min_price, max_price, max_spread, date_token=None) -> list:
    why: list = []
    t = str(leg.get("ticker") or "")
    side = side_of(leg)
    series = series_of(t)
    if not leg.get("fetch_ok"):
        why.append("market refresh failed")
        return why
    if leg.get("status") not in ("active", "open"):
        why.append("status %s" % leg.get("status"))
    sport = sport_of(t)
    if sport == "EXCLUDED":
        why.append("excluded sport (NCAAB/soccer/tennis/UFC/non-core)")
    elif sport == "UNKNOWN":
        why.append("unknown sport series")
    if date_token and date_token not in t:
        why.append("not %s" % date_token)
    if side == "yes":
        if is_moneyline_series(series) or series in TEAMTOTAL_SERIES:
            pass  # moneyline YES / team-total YES on core sports are allowed
        elif series in TEAM_BOOSTER_SERIES:
            why.append("YES on spread/game-total market is not a supported YES leg")
        elif "PROT" not in series:
            why.append("YES player prop is not *PROT (Protected Picks required)")
        elif PROTECTED_RULE_TEXT not in str(leg.get("rules_secondary") or ""):
            why.append("rules_secondary lacks 'designated as protected'")
    elif side == "no":
        if series not in TEAM_BOOSTER_SERIES:
            why.append("player/non-team NO not allowed (fragile NO ceiling)")
        elif series in GAME_TOTAL_SERIES:
            prob = extreme_tail_problem(leg)
            if prob:
                why.append(prob)
    else:
        why.append("bad side %s" % side)
    ask = _f(leg.get("side_ask"))
    if not (min_price <= ask <= max_price):
        why.append("price %.2f outside [%.2f,%.2f]" % (ask, min_price, max_price))
    if _f(leg.get("spread")) > max_spread + 1e-9:
        why.append("spread %.2f > %.2f" % (_f(leg.get("spread")), max_spread))
    return why


def apply_standing_rules(legs, **kw):
    kept, dropped = [], []
    for l in legs:
        probs = standing_rule_problems(l, **kw)
        if probs:
            dropped.append({"ticker": l.get("ticker"), "side": side_of(l), "title": l.get("title"),
                            "reasons": probs, "stage": "standing_rules"})
        else:
            kept.append(dict(l))
    return kept, dropped


def _drop(dropped, leg, reason, stage="dedupe"):
    dropped.append({"ticker": leg.get("ticker"), "side": side_of(leg), "title": leg.get("title"),
                    "reasons": [reason], "stage": stage})


def _gk(l):
    return l.get("game_key") or game_key(l.get("ticker"), l.get("event_ticker"))


def dedupe_conflicts(legs):
    """Pre-flight same-game conflict dedupe; keeps the safest (highest side_ask) leg.

    * exact duplicate (ticker, side)
    * max 1 total OR team-total NO booster per game
    * max 1 spread NO booster per team per game
    """
    dropped: list = []
    seen: set = set()
    uniq: list = []
    for l in legs:
        k = (l.get("ticker"), side_of(l))
        if k in seen:
            _drop(dropped, l, "duplicate ticker/side")
            continue
        seen.add(k)
        uniq.append(dict(l))

    safest = lambda l: (-_f(l.get("side_ask")), str(l.get("ticker")))
    keep_ids: set = set()
    totals_by_game: dict = {}
    spreads_by_team: dict = {}
    for l in uniq:
        s = series_of(l.get("ticker"))
        if side_of(l) == "no" and s in TEAM_TOTAL_SERIES:
            totals_by_game.setdefault(_gk(l), []).append(l)
        elif side_of(l) == "no" and s in TEAM_SPREAD_SERIES:
            spreads_by_team.setdefault((_gk(l), leg_team(l)), []).append(l)
        else:
            keep_ids.add(id(l))
    for g, group in totals_by_game.items():
        # keep a vetted extreme game-total NO booster ahead of team-total NOs; then safest
        group.sort(key=lambda l: (not (series_of(l.get("ticker")) in GAME_TOTAL_SERIES
                                      and extreme_tail_problem(l) is None),) + safest(l))
        keep_ids.add(id(group[0]))
        for l in group[1:]:
            _drop(dropped, l, "max 1 total/team-total per game (%s); kept %s" % (g, group[0]["ticker"]))
    for (g, team), group in spreads_by_team.items():
        group.sort(key=safest)
        keep_ids.add(id(group[0]))
        for l in group[1:]:
            _drop(dropped, l, "max 1 spread per team (%s %s); kept %s" % (team, g, group[0]["ticker"]))
    return [l for l in uniq if id(l) in keep_ids], dropped


def parse_conflict_details(body):
    err = (body or {}).get("error") if isinstance(body, Mapping) else None
    if not isinstance(err, Mapping):
        err = body if isinstance(body, Mapping) else {}
    code = str(err.get("code") or "")
    details = err.get("details")
    text = ",".join(str(x) for x in details) if isinstance(details, (list, tuple)) else str(details or "")
    tickers = [t.strip() for t in re.split(r"[,\s]+", text) if t.strip().startswith("KX")]
    return code, tickers, str(err.get("message") or "")


def choose_conflict_drop(legs, tickers) -> Optional[str]:
    """Among the conflicting legs Kalshi lists, drop a team-level booster before any
    *PROT YES floor; within that pool drop the lowest side_ask (least safe)."""
    present = {l.get("ticker"): l for l in legs}
    cands = [present[t] for t in tickers if t in present]
    if not cands:
        return None
    boosters = [l for l in cands if is_team_booster(l)]
    pool = sorted(boosters or cands, key=lambda l: (_f(l.get("side_ask")), str(l.get("ticker"))))
    return pool[0]["ticker"]


def build_ladder(pool, ladder=DEFAULT_LADDER, posted_targets=None, min_legs=2) -> dict:
    """Nested rungs: safest (highest side_ask) first; each rung grows to its posted
    target; the top rung takes every eligible leg."""
    targets = dict(DEFAULT_POSTED_TARGETS)
    if posted_targets:
        targets.update(posted_targets)
    ordered = sorted(pool, key=lambda l: (-_f(l.get("side_ask")), str(l.get("ticker"))))
    rungs: dict = {}
    top = max(ladder) if ladder else None
    for rung in sorted(ladder):
        if rung == top:
            rungs[rung] = [dict(l) for l in ordered]
            continue
        tgt = targets.get(rung, rung * 2.2)
        chosen: list = []
        for l in ordered:
            chosen.append(dict(l))
            if len(chosen) >= min_legs and posted_multiplier(chosen) >= tgt:
                break
        rungs[rung] = chosen
    return rungs


# ---------------------------------------------------------------- late-slate + shared-leg wave controls

def leg_key(l: Mapping[str, Any]) -> tuple:
    return (str(l.get("ticker")), side_of(l))


def leg_edge(l: Mapping[str, Any]) -> Optional[float]:
    """model_p - side_ask (None when model_p is missing)."""
    mp = l.get("model_p")
    if mp in (None, ""):
        return None
    try:
        return float(mp) - _f(l.get("side_ask"))
    except (TypeError, ValueError):
        return None


def count_live_games(legs: Iterable[Mapping[str, Any]]) -> Optional[int]:
    """Unique games whose pool leg says phase == 'live'. None if no leg carries a phase."""
    known = False
    games = set()
    for l in legs:
        ph = l.get("phase")
        if ph in (None, ""):
            continue
        known = True
        if str(ph).lower() == "live":
            games.add((str(l.get("sport") or sport_of(l.get("ticker"))), _gk(l)))
    return len(games) if known else None


def late_slate_leg_caps(ladder: Sequence[float], *, min_legs: int = LATE_SLATE_MIN_LEGS,
                       max_legs: int = LATE_SLATE_MAX_LEGS) -> dict:
    """Scale caps from min_legs (lowest rung) to max_legs (top rung) across the ladder."""
    rs = sorted(ladder)
    if not rs:
        return {}
    if len(rs) == 1:
        return {rs[0]: max_legs}
    return {r: int(round(min_legs + (max_legs - min_legs) * i / (len(rs) - 1))) for i, r in enumerate(rs)}


def _rung_label(r):
    return str(int(r)) if float(r).is_integer() else str(r)


def build_wave(pool, ladder=DEFAULT_LADDER, posted_targets=None, *, min_legs=2, leg_caps=None,
               shared_cap: Optional[int] = SHARED_LEG_CAP, shared_edge: float = SHARED_LEG_EDGE):
    """Build all rungs of one wave.

    * safest (highest side_ask) first; a rung grows until its posted target (the top rung
      takes every eligible leg), then stops;
    * leg_caps: optional {rung: max legs} (late-slate maker caps);
    * shared_cap: a leg may appear in at most `shared_cap` tickets of the wave unless
      model_p - side_ask >= shared_edge. Rungs are built low -> high, so when the pool
      allows, higher rungs diversify into legs the lower rungs did not use.
    Returns (rungs, report)."""
    targets = dict(DEFAULT_POSTED_TARGETS)
    if posted_targets:
        targets.update(posted_targets)
    safest_first = sorted(pool, key=lambda l: (-_f(l.get("side_ask")), str(l.get("ticker"))))
    # Under a late-slate leg cap a rung cannot keep adding legs until its posted target,
    # so it takes the capped legs that add the most payout (lowest side_ask first, all
    # still inside the standing price band) instead of near-certain 0.98-0.99 legs.
    payout_first = sorted(pool, key=lambda l: (_f(l.get("side_ask")), str(l.get("ticker"))))
    usage: dict = {}
    exempt = set()
    for l in safest_first:
        e = leg_edge(l)
        if e is not None and e >= shared_edge - 1e-12:
            exempt.add(leg_key(l))
    rungs: dict = {}
    per_rung: dict = {}
    top = max(ladder) if ladder else None
    order = sorted(ladder)
    for idx, rung in enumerate(order):
        cap = (leg_caps or {}).get(rung)
        tgt = None if rung == top else targets.get(rung, rung * 2.2)
        chosen: list = []
        skipped_shared = 0
        later = len(order) - idx - 1
        ordered = payout_first if cap is not None else safest_first
        # Legs whose next use would exhaust their shared-leg budget. When later rungs remain
        # and this rung cannot reach its posted target anyway, share those legs with the
        # later rungs instead of exhausting them (avoids empty higher rungs).
        exhausting = [l for l in safest_first if shared_cap is not None and leg_key(l) not in exempt
                      and usage.get(leg_key(l), 0) == shared_cap - 1]
        exhaust_budget = None
        if later > 0 and exhausting and shared_cap is not None:
            reach = posted_multiplier(exhausting) if len(exhausting) >= min_legs else 0.0
            fresh = [l for l in safest_first if usage.get(leg_key(l), 0) < max(shared_cap - 1, 0)
                     or leg_key(l) in exempt]
            if tgt is not None and reach < tgt and not fresh:
                reserve = len(exhausting) * later // (later + 1)
                exhaust_budget = len(exhausting) - reserve
        exhausted_used = 0
        for l in ordered:
            if cap is not None and len(chosen) >= cap:
                break
            k = leg_key(l)
            if shared_cap is not None and usage.get(k, 0) >= shared_cap and k not in exempt:
                skipped_shared += 1
                continue
            if (exhaust_budget is not None and k not in exempt and shared_cap is not None
                    and usage.get(k, 0) == shared_cap - 1):
                if exhausted_used >= exhaust_budget:
                    skipped_shared += 1
                    continue
                exhausted_used += 1
            chosen.append(dict(l))
            if tgt is not None and len(chosen) >= min_legs and posted_multiplier(chosen) >= tgt:
                break
        for l in chosen:
            usage[leg_key(l)] = usage.get(leg_key(l), 0) + 1
        rungs[rung] = chosen
        pm = posted_multiplier(chosen) if chosen else None
        per_rung[_rung_label(rung)] = {
            "legs": len(chosen), "leg_cap": cap, "posted_target": tgt,
            "posted_mult": round(pm, 2) if pm is not None else None,
            "posted_target_met": (None if tgt is None else bool(pm is not None and pm >= tgt)),
            "skipped_shared_cap": skipped_shared,
            "cap_hit": bool(cap is not None and len(chosen) >= cap),
        }
    counts: dict = {}
    for rung, legs in rungs.items():
        for l in legs:
            counts.setdefault(leg_key(l), []).append(rung)
    over = [{"ticker": k[0], "side": k[1], "tickets": len(v), "edge_exempt": k in exempt}
            for k, v in counts.items() if shared_cap is not None and len(v) > shared_cap]
    report = {
        "shared_leg_cap": shared_cap,
        "shared_leg_edge_exemption": shared_edge,
        "leg_caps": ({_rung_label(k): v for k, v in leg_caps.items()} if leg_caps else None),
        "per_rung": per_rung,
        "max_tickets_per_leg": max((len(v) for v in counts.values()), default=0),
        "legs_in_more_than_cap": sorted(over, key=lambda d: (-d["tickets"], d["ticker"])),
        "edge_exempt_legs": sorted("%s|%s" % k for k in exempt),
        "violations": [d for d in over if not d["edge_exempt"]],
        "distinct_legs": len(counts),
    }
    return rungs, report


def enforce_shared_leg_cap(rungs: Mapping[float, list], *, shared_cap: Optional[int] = SHARED_LEG_CAP,
                           shared_edge: float = SHARED_LEG_EDGE) -> tuple:
    """For prebuilt rung files: walk rungs low -> high and drop legs that already sit in
    `shared_cap` earlier rungs unless model_p - side_ask >= shared_edge."""
    usage: dict = {}
    out: dict = {}
    dropped: dict = {}
    for rung in sorted(rungs):
        keep, drop = [], []
        for l in rungs[rung]:
            k = leg_key(l)
            e = leg_edge(l)
            if (shared_cap is not None and usage.get(k, 0) >= shared_cap
                    and not (e is not None and e >= shared_edge - 1e-12)):
                _drop(drop, l, "wave shared-leg cap: already in %d tickets (edge %s < %.2f)" % (
                    usage.get(k, 0), "n/a" if e is None else "%.3f" % e, shared_edge), stage="shared_leg_cap")
                continue
            keep.append(l)
        for l in keep:
            usage[leg_key(l)] = usage.get(leg_key(l), 0) + 1
        out[rung] = keep
        dropped[rung] = drop
    return out, dropped


def apply_leg_cap(legs: list, cap: Optional[int]) -> tuple:
    """Late-slate cap on a prebuilt rung: keep the safest `cap` legs."""
    if cap is None or len(legs) <= cap:
        return list(legs), []
    # capped rung: keep the `cap` legs that add the most payout (lowest side_ask)
    ordered = sorted(legs, key=lambda l: (_f(l.get("side_ask")), str(l.get("ticker"))))
    drop: list = []
    for l in ordered[cap:]:
        _drop(drop, l, "late-slate maker leg cap %d" % cap, stage="late_slate_cap")
    return ordered[:cap], drop


def create_collection_resolving(transport, legs, *, max_rounds: int = 15, log=None):
    """POST collections/create; on duplicated_legs / unavailable leg drop the leg in
    memory and retry immediately. Never re-fetches markets."""
    log = log if log is not None else []
    dropped: list = []
    legs = list(legs)
    status, body = 0, {}
    for _ in range(max_rounds + 1):
        sel = [dict(market_ticker=l["ticker"], event_ticker=l.get("event_ticker") or event_of(l["ticker"]),
                    side=side_of(l)) for l in legs]
        status, body = transport("POST", "%s/multivariate_event_collections/%s" % (TRADE, COLLECTION),
                                 dict(selected_markets=sel, with_market_payload=False))
        if status == 200:
            return status, body, legs, dropped
        code, tickers, msg = parse_conflict_details(body)
        drop = None
        if code in CONFLICT_CODES:
            drop = choose_conflict_drop(legs, tickers)
        elif code in UNAVAILABLE_CODES and tickers:
            present = {l["ticker"] for l in legs}
            drop = next((t for t in tickers if t in present), None)
        if not drop:
            return status, body, legs, dropped
        victim = next(l for l in legs if l["ticker"] == drop)
        _drop(dropped, victim, "kalshi %s: %s" % (code, msg[:160]), stage="collection_conflict")
        log.append({"code": code, "dropped": drop, "details": tickers, "message": msg[:200]})
        legs = [l for l in legs if l["ticker"] != drop]
        if len(legs) < 2:
            return status, body, legs, dropped
    return status, body, legs, dropped


def run_prebet_audit(ticket: dict, *, live: bool, receipt_dir: Optional[Path]) -> dict:
    from research.live_snipe.preplacement_gate import (
        audit_ticket_prebet, write_prebet_receipt, verify_prebet_receipt)
    try:
        audit = dict(audit_ticket_prebet(ticket, sharp_mode="offline"))
    except Exception as exc:
        audit = {"verdict": "BLOCK", "pillars": {},
                 "blocks": [{"check": "audit_error", "detail": "%s: %s" % (type(exc).__name__, exc)}],
                 "ticket_id": ticket.get("ticket_id"), "slate_date": ticket.get("slate_date")}
    directory = receipt_dir
    if directory is None:
        directory = (REPO_ROOT / "research" / "preflight" / "receipts") if live else Path(
            tempfile.mkdtemp(prefix="fast_placer_prebet_"))
    pillars = audit.get("pillars") or {}
    sr = pillars.get("standing_rules")
    summary = {"verdict": audit.get("verdict"), "receipt_path": None, "receipt_ok": False,
               "receipt_dir": str(directory),
               "standing_rules": sr.get("status") if isinstance(sr, Mapping) else sr,
               "n_blocks": len(audit.get("blocks") or []),
               "block_checks": sorted({str(b.get("check")) for b in (audit.get("blocks") or [])
                                       if isinstance(b, Mapping)})}
    try:
        to_write = dict(audit)
        to_write.pop("receipt_write", None)
        to_write["placement_note"] = "fast_parlay_placer pre-bet snapshot (immutable)"
        to_write["placement_dry_run"] = not live
        w = write_prebet_receipt(to_write, directory)
        path = w.get("path") if isinstance(w, Mapping) else None
        if path and Path(path).is_file():
            v = verify_prebet_receipt(path)
            summary["receipt_path"] = str(path)
            summary["receipt_ok"] = bool(v.get("ok") and v.get("ticket_snapshot_ok"))
            summary["content_sha256"] = w.get("content_sha256")
        elif isinstance(w, Mapping) and w.get("error"):
            summary["receipt_error"] = str(w.get("error"))
    except Exception as exc:
        summary["receipt_error"] = "%s: %s" % (type(exc).__name__, exc)
    return summary


def quote_yes_price(q) -> float:
    return round(1.0 - _f(q.get("no_bid_dollars")), 4)


def open_quotes(body) -> list:
    qs = [dict(q) for q in ((body or {}).get("quotes") or []) if isinstance(q, Mapping)]
    qs = [q for q in qs if q.get("status") in (None, "open") and _f(q.get("no_bid_dollars")) > 0]
    qs.sort(key=quote_yes_price)
    return qs


def place_rung_live(transport, res: dict, *, stake: float, quote_wait_s: float, min_fill_ratio: float,
                    sleep=time.sleep) -> dict:
    """collection (conflict-resolving) -> RFQ -> quotes -> accept best -> fills. LIVE ONLY."""
    legs = list(res["legs"])
    s, b = transport("GET", "%s/portfolio/balance" % TRADE)
    res["balance_before"] = _f((b or {}).get("balance_dollars")) if s == 200 else None
    clog: list = []
    s, b, legs, cdropped = create_collection_resolving(transport, legs, log=clog)
    res.update(collection_status=s, collection_conflict_log=clog, collection_dropped=cdropped, legs=legs)
    if s != 200:
        res["collection_error"] = b
        res["decision"] = "collection_failed"
        return res
    mt = b["market_ticker"]
    res["market_ticker"] = mt
    s, b = transport("POST", "%s/communications/rfqs" % TRADE,
                     dict(market_ticker=mt, target_cost_centi_cents=int(round(stake * 10000)),
                          rest_remainder=False))
    res["rfq_status"] = s
    if s not in (200, 201):
        res["rfq_error"] = b
        res["decision"] = "rfq_failed"
        return res
    rid = b["id"]
    res["rfq_id"] = rid
    start = time.monotonic()
    qs: list = []
    while True:
        sleep(1.5)
        s, b = transport("GET", "%s/communications/quotes?rfq_creator_user_id=%s&rfq_id=%s&limit=100"
                         % (TRADE, OUR_USER_ID, rid))
        qs = open_quotes(b)
        el = time.monotonic() - start
        if (qs and el >= min(5.0, quote_wait_s)) or el >= quote_wait_s or transport.remaining() < 8:
            break
    res["quotes"] = [{k: v for k, v in q.items() if k != "creator_id"} for q in qs]
    if not qs:
        transport("DELETE", "%s/communications/rfqs/%s" % (TRADE, rid))
        res["decision"] = "no_quotes"
        return res
    best = qs[0]
    px = quote_yes_price(best)
    mult = 1.0 / px if px > 0 else 0.0
    res["chosen_quote"] = {k: v for k, v in best.items() if k != "creator_id"}
    res["quote_multiple"] = round(mult, 2)
    if mult < res["target_multiple"] * min_fill_ratio:
        transport("DELETE", "%s/communications/rfqs/%s" % (TRADE, rid))
        res["decision"] = "quote_below_floor (%.1fx < %.1fx)" % (mult, res["target_multiple"] * min_fill_ratio)
        return res
    s, b = transport("PUT", "%s/communications/rfqs/%s/quotes/%s/accept" % (TRADE, rid, best["id"]),
                     {"accepted_side": "no"})
    res["accept_status"] = s
    res["accept_body"] = b
    if s not in (200, 201, 204):
        res["decision"] = "accept_failed"
        return res
    fills: list = []
    for _ in range(6):
        sleep(1.0)
        s, b = transport("GET", "%s/portfolio/fills?ticker=%s&limit=50" % (TRADE, mt))
        fills = (b or {}).get("fills") or []
        if fills:
            break
    s, b = transport("GET", "%s/portfolio/orders?ticker=%s&limit=20" % (TRADE, mt))
    orders = (b or {}).get("orders") or []
    s, b = transport("GET", "%s/portfolio/balance" % TRADE)
    res["balance_after"] = _f((b or {}).get("balance_dollars")) if s == 200 else None
    s, b = transport("GET", "%s/markets/%s" % (TRADE, mt))
    sel = ((b or {}).get("market") or {}).get("mve_selected_legs") or []
    res["api_check"] = {"fills": len(fills), "combo_legs": len(sel),
                        "combo_prot": sum("PROT" in str(x.get("market_ticker")) for x in sel),
                        "combo_sides": sorted({str(x.get("side")) for x in sel})}
    res["fills"] = fills
    res["orders"] = orders
    res["placed"] = len(fills) > 0
    res["decision"] = "PLACED" if fills else "accepted_not_filled"
    return res


def log_fill(res: dict, *, combos_path, real_bets_dir, slate_date: str) -> dict:
    """Write data/real_bets/<date>_<ticket>.json and append combo_fill to real_kalshi_combos.jsonl."""
    from scripts.place_combo import append_combo_row, build_combo_fill_row
    legs = res["legs"]
    order = (res.get("orders") or [None])[0]
    fills = res.get("fills") or []
    contracts = sum(_f(f.get("count_fp")) for f in fills) or None
    cost = sum(_f(f.get("count_fp")) * _f(f.get("yes_price_dollars")) for f in fills)
    fees = sum(_f(f.get("fee_cost")) for f in fills)
    all_in = round(cost + fees, 4) if fills else None
    pa = res.get("prebet_audit") or {}
    row = {
        "event": "combo_fill", "ticket": res["label"], "ticket_id": res["label"], "tag": res["label"],
        "slate_date": slate_date, "protected_picks": True,
        "prot_legs": sum("PROT" in series_of(l["ticker"]) for l in legs),
        "placer": PLACER_NAME, "ts_pt": datetime.now(PT).isoformat(),
        "ticker": res.get("market_ticker"), "market_ticker": res.get("market_ticker"),
        "target_multiple": res["target_multiple"], "requested_stake": res.get("stake"),
        "stake": all_in, "all_in": all_in, "fee": round(fees, 4), "contracts": contracts,
        "balance_before": res.get("balance_before"), "balance_after": res.get("balance_after"),
        "posted_mult": round(posted_multiplier(legs), 2), "fill_multiple": res.get("quote_multiple"),
        "decision": res.get("decision"), "placed": res.get("placed"), "live": True,
        "rfq_id": res.get("rfq_id"), "api_check": res.get("api_check"),
        "prebet_receipt_path": pa.get("receipt_path"), "prebet_audit_verdict": pa.get("verdict"),
        "n_legs": len(legs),
    }
    full = build_combo_fill_row(row, legs=legs, ticket_id=res["label"], placer=PLACER_NAME,
                                chosen_quote=res.get("chosen_quote"), order=order, fills=fills,
                                protected_picks=True)
    rb = Path(real_bets_dir) if real_bets_dir else (REPO_ROOT / "data" / "real_bets")
    rb.mkdir(parents=True, exist_ok=True)
    p = rb / ("%s_%s.json" % (slate_date, res["label"]))
    p.write_text(json.dumps(full, indent=1, default=str))
    written = append_combo_row(full, path=Path(combos_path) if combos_path else None,
                               ticket_id=res["label"], placer=PLACER_NAME)
    return {"real_bets_path": str(p), "combos_appended": bool(written)}


def _count_types(legs) -> dict:
    out: dict = {}
    for l in legs:
        k = "%s_%s" % (leg_kind(l), side_of(l))
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items()))

def run(args, req=None) -> dict:
    t0 = time.monotonic()
    live = bool(args.live)
    if live and args.confirm_live != "PLACE":
        raise LiveGuardError("--live requires --confirm-live PLACE")
    budget = float(args.budget_s)
    transport = Transport(req or default_req(), allow_writes=live, deadline=t0 + budget)
    timing: dict = {}
    slate_date = args.slate_date or datetime.now(PT).date().isoformat()

    rung_inputs: dict = {}
    pool: list = []
    if args.rungs:
        for spec in args.rungs:
            k, path = spec.split("=", 1)
            rung_inputs[float(k.lower().rstrip("x"))] = load_legs(path)
    if args.pool:
        pool = load_legs(args.pool)
    if not rung_inputs and not pool:
        raise SystemExit("need --pool or --rungs")
    ladder = [float(x.lower().rstrip("x")) for x in str(args.ladder).split(",")]

    all_tickers = [l["ticker"] for l in pool] + [l["ticker"] for legs in rung_inputs.values() for l in legs]
    tf = time.monotonic()
    markets, fetch_errors = fetch_markets(transport, all_tickers, workers=args.workers)
    timing["fetch_s"] = round(time.monotonic() - tf, 3)

    rule_kw = dict(min_price=args.min_price, max_price=args.max_price, max_spread=args.max_spread,
                   date_token=args.date_token)
    tb = time.monotonic()
    pool_dropped: list = []

    def prep(legs):
        fresh = [refresh_leg(l, markets.get(l["ticker"])) for l in legs]
        kept, dropped = apply_standing_rules(fresh, **rule_kw)
        kept, dd = dedupe_conflicts(kept)
        return kept, dropped + dd

    shared_cap = None if args.shared_leg_cap is not None and args.shared_leg_cap <= 0 else args.shared_leg_cap
    phase_source = pool if pool else [l for legs in rung_inputs.values() for l in legs]
    live_games = args.live_games if args.live_games is not None else count_live_games(phase_source)
    late_slate = (args.late_slate == "on" or (args.late_slate == "auto" and live_games is not None
                                            and 1 <= live_games <= args.late_slate_max_games))
    caps = late_slate_leg_caps(ladder if not rung_inputs else sorted(rung_inputs)) if late_slate else None
    wave_report: dict = {"live_games": live_games, "live_games_source": (
        "--live-games" if args.live_games is not None else ("pool phase" if live_games is not None else "unknown")),
        "late_slate": late_slate, "late_slate_mode": args.late_slate}

    if not rung_inputs:
        kept, pool_dropped = prep(pool)
        built, rep = build_wave(kept, ladder, min_legs=args.min_legs, leg_caps=caps,
                                shared_cap=shared_cap, shared_edge=args.shared_leg_edge)
        wave_report.update(rep)
        prepped = {r: (legs, []) for r, legs in built.items()}
    else:
        prepped = {r: prep(legs) for r, legs in rung_inputs.items()}
        if caps:
            for r in list(prepped):
                legs, dropped = prepped[r]
                legs, cd = apply_leg_cap(legs, caps.get(r))
                prepped[r] = (legs, dropped + cd)
        capped, sd = enforce_shared_leg_cap({r: v[0] for r, v in prepped.items()},
                                            shared_cap=shared_cap, shared_edge=args.shared_leg_edge)
        prepped = {r: (capped[r], prepped[r][1] + sd[r]) for r in prepped}
        rep: dict = {}
        counts: dict = {}
        for r, (legs, _) in prepped.items():
            for l in legs:
                counts.setdefault(leg_key(l), []).append(r)
        rep.update(shared_leg_cap=shared_cap, shared_leg_edge_exemption=args.shared_leg_edge,
                   leg_caps=({_rung_label(k): v for k, v in caps.items()} if caps else None),
                   max_tickets_per_leg=max((len(v) for v in counts.values()), default=0),
                   distinct_legs=len(counts),
                   per_rung={_rung_label(r): {"legs": len(v[0])} for r, v in prepped.items()})
        rep["violations"] = []
        for k, rs in counts.items():
            if shared_cap is not None and len(rs) > shared_cap:
                e = leg_edge(next(l for r in rs for l in prepped[r][0] if leg_key(l) == k))
                if not (e is not None and e >= args.shared_leg_edge - 1e-12):
                    rep["violations"].append({"ticker": k[0], "side": k[1], "tickets": len(rs)})
        wave_report.update(rep)
    timing["rules_dedupe_build_s"] = round(time.monotonic() - tb, 3)

    ta = time.monotonic()
    results = []
    receipt_dir = Path(args.receipt_dir) if args.receipt_dir else None
    for rung in sorted(prepped):
        legs, dropped = prepped[rung]
        label = "%s_%dX" % (args.label, int(rung)) if args.label else "%dX" % int(rung)
        res = {"label": label, "target_multiple": rung, "stake": args.stake, "legs": legs,
               "dropped": dropped, "n_legs": len(legs),
               "posted_mult": round(posted_multiplier(legs), 2) if legs else None,
               "yes_legs": sum(side_of(l) == "yes" for l in legs),
               "no_legs": sum(side_of(l) == "no" for l in legs),
               "prot_yes_legs": sum(side_of(l) == "yes" and "PROT" in series_of(l["ticker"]) for l in legs),
               "leg_types": _count_types(legs),
               "placed": False}
        ticket = {"ticket_id": label, "venue": "kalshi", "slate_date": slate_date,
                  "protected_picks": True, "stake": args.stake, "target_multiple": rung,
                  "legs": [dict(l) for l in legs]}
        res["prebet_audit"] = {"skipped": True} if args.skip_audit else run_prebet_audit(
            ticket, live=live, receipt_dir=receipt_dir)
        if len(legs) < args.min_legs:
            res["decision"] = "skip_too_few_legs (%d < %d)" % (len(legs), args.min_legs)
        elif res["prebet_audit"].get("standing_rules") == "BLOCK":
            res["decision"] = "refuse_standing_rules_audit_block"
        elif not live:
            res["decision"] = "dry_run_ready"
        else:
            res["decision"] = "pending_live"
        results.append(res)
    timing["audit_s"] = round(time.monotonic() - ta, 3)

    if live:
        tp = time.monotonic()
        todo = [r for r in results if r["decision"] == "pending_live"]
        if args.enforce_audit_pass:
            for r in todo:
                if (r.get("prebet_audit") or {}).get("verdict") == "BLOCK":
                    r["decision"] = "refuse_audit_block"
            todo = [r for r in todo if r["decision"] == "pending_live"]

        def one(r):
            try:
                place_rung_live(transport, r, stake=args.stake, quote_wait_s=args.quote_wait_s,
                                min_fill_ratio=args.min_fill_ratio)
                if r.get("placed"):
                    try:
                        r["logging"] = log_fill(r, combos_path=args.combos_path,
                                                real_bets_dir=args.real_bets_dir, slate_date=slate_date)
                    except Exception as exc:
                        r["logging_error"] = "%s: %s" % (type(exc).__name__, exc)
            except BudgetExceeded as exc:
                r["decision"] = "budget_exceeded: %s" % exc
            except Exception as exc:
                r["decision"] = "error: %s: %s" % (type(exc).__name__, exc)
            return r

        if todo:
            with ThreadPoolExecutor(max_workers=len(todo)) as ex:
                list(ex.map(one, todo))
        timing["place_s"] = round(time.monotonic() - tp, 3)

    timing["total_s"] = round(time.monotonic() - t0, 3)
    non_get = [c for c in transport.calls if c[0] != "GET"]
    summary = {
        "mode": "live" if live else "dry_run",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "budget_s": budget,
        "timing": timing,
        "within_budget": timing["total_s"] <= budget,
        "markets_requested": len(set(all_tickers)),
        "markets_fetched": len(markets),
        "fetch_errors": fetch_errors,
        "http_calls": len(transport.calls),
        "non_get_calls": len(non_get),
        "pool_dropped": pool_dropped,
        "wave_controls": wave_report,
        "rungs": results,
    }
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(summary, indent=1, default=str))
    return summary


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pool", help="candidate pool JSON (list of legs or {legs:[...]}); builds the ladder")
    ap.add_argument("--rungs", nargs="*", help="prebuilt rungs as MULT=path, e.g. 100=r100.json")
    ap.add_argument("--ladder", default="100,250,500,1000")
    ap.add_argument("--label", default="FAST")
    ap.add_argument("--stake", type=float, default=5.0, help="dollars per ticket")
    ap.add_argument("--dry-run", action="store_true", default=True, help="default; GET-only")
    ap.add_argument("--live", action="store_true", default=False,
                    help="place real orders (needs --confirm-live PLACE)")
    ap.add_argument("--confirm-live", default="")
    ap.add_argument("--budget-s", type=float, default=90.0)
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--min-price", type=float, default=0.80)
    ap.add_argument("--max-price", type=float, default=0.99)
    ap.add_argument("--max-spread", type=float, default=0.08)
    ap.add_argument("--date-token", default=None, help="e.g. 26DEC26; legs without it are dropped")
    ap.add_argument("--min-legs", type=int, default=2)
    ap.add_argument("--live-games", type=int, default=None,
                    help="games currently live (default: unique phase=='live' games in the pool)")
    ap.add_argument("--late-slate", choices=("auto", "on", "off"), default="auto",
                    help="late-slate maker leg caps 12-26; auto = when 1..N games are live")
    ap.add_argument("--late-slate-max-games", type=int, default=LATE_SLATE_MAX_LIVE_GAMES)
    ap.add_argument("--shared-leg-cap", type=int, default=SHARED_LEG_CAP,
                    help="max tickets per wave sharing one leg (<=0 disables)")
    ap.add_argument("--shared-leg-edge", type=float, default=SHARED_LEG_EDGE,
                    help="model_p - side_ask edge that exempts a leg from the shared-leg cap")
    ap.add_argument("--quote-wait-s", type=float, default=12.0)
    ap.add_argument("--min-fill-ratio", type=float, default=0.5,
                    help="refuse to accept a quote below this fraction of the rung target")
    ap.add_argument("--enforce-audit-pass", action="store_true", default=False,
                    help="live: also refuse rungs whose pre-bet audit verdict is BLOCK")
    ap.add_argument("--skip-audit", action="store_true", default=False)
    ap.add_argument("--receipt-dir", default=None)
    ap.add_argument("--slate-date", default=None)
    ap.add_argument("--combos-path", default=None)
    ap.add_argument("--real-bets-dir", default=None)
    ap.add_argument("--out", default=None, help="write JSON summary here")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        summary = run(args)
    except LiveGuardError as exc:
        print("REFUSED: %s" % exc)
        return 2
    print("mode=%s total=%ss timing=%s markets=%d/%d http=%d non_get=%d" % (
        summary["mode"], summary["timing"]["total_s"], summary["timing"], summary["markets_fetched"],
        summary["markets_requested"], summary["http_calls"], summary["non_get_calls"]))
    if summary["pool_dropped"]:
        print("  pool dropped %d legs" % len(summary["pool_dropped"]))
    for r in summary["rungs"]:
        pa = r.get("prebet_audit") or {}
        print("  %18s legs=%3d yes=%d no=%d prot_yes=%d posted=%s dropped=%d audit=%s receipt_ok=%s -> %s" % (
            r["label"], r["n_legs"], r["yes_legs"], r["no_legs"], r["prot_yes_legs"], r["posted_mult"],
            len(r["dropped"]), pa.get("verdict"), pa.get("receipt_ok"), r["decision"]))
    if summary["mode"] == "dry_run" and summary["non_get_calls"]:
        print("ERROR: dry-run made non-GET calls")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())

