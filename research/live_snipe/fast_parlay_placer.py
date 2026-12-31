#!/usr/bin/env python3
"""Fast anti-stall Kalshi parlay ladder placer (GB-150).

Places a 100x / 250x / 500x / 1000x ladder from one candidate pool with:
  * concurrent market refresh (ThreadPoolExecutor, 16 workers, retry/backoff),
  * standing-rule enforcement (*PROT on every YES player prop, moneyline YES
    (*GAME) and team-total YES allowed on core sports, no women's college / soccer /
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
DEFAULT_LADDER = (50.0, 100.0, 250.0, 500.0, 1000.0)
# Posted (side-ask product) targets used by the gb148 ladder builder: makers quote
# below the posted product, so each rung aims higher than its fill target.
DEFAULT_POSTED_TARGETS = {100.0: 220.0, 250.0: 650.0, 500.0: 1600.0}

GAME_TOTAL_SERIES = frozenset({
    "KXNBATOTAL", "KXNFLTOTAL", "KXNHLTOTAL", "KXNCAAFTOTAL", "KXMLBTOTAL", "KXNCAAMBTOTAL",
    "KXNBA1HTOTAL", "KXNBA1QTOTAL", "KXNCAAMB1HTOTAL", "KXNCAAB1HTOTAL",
})
TEAMTOTAL_SERIES = frozenset({
    "KXNBATEAMTOTAL", "KXNFLTEAMTOTAL", "KXNHLTEAMTOTAL", "KXNCAAFTEAMTOTAL", "KXMLBTEAMTOTAL"})
TEAM_SPREAD_SERIES = frozenset({
    "KXNBASPREAD", "KXNFLSPREAD", "KXNHLSPREAD", "KXNCAAFSPREAD", "KXMLBSPREAD", "KXNCAAMBSPREAD",
    "KXNBA1HSPREAD", "KXNBA1QSPREAD", "KXNCAAMB1HSPREAD", "KXNCAAB1HSPREAD",
})
TEAM_TOTAL_SERIES = GAME_TOTAL_SERIES | TEAMTOTAL_SERIES
TEAM_BOOSTER_SERIES = TEAM_TOTAL_SERIES | TEAM_SPREAD_SERIES
EXCLUDED_SPORT_TOKENS = (
    # Blaine Dec 29 2026: men's college basketball (NCAAMB) is a core sport; legs still pass the model gate.
    "NCAAWB", "SOCCER", "MLS", "EPL", "LALIGA", "SERIEA", "BUNDES",
    "LIGUE1", "UCL", "UEL", "FIFA", "TENNIS", "ATP", "WTA", "UFC", "MMA",
)
CORE_SPORT_TOKENS = (("NCAAMB", "NCAAB"), ("NCAAB", "NCAAB"), ("CBB", "NCAAB"), ("NCAAF", "NCAAF"), ("NBA", "NBA"), ("NFL", "NFL"), ("NHL", "NHL"), ("MLB", "MLB"))
PROTECTED_RULE_TEXT = "designated as protected"
MONEYLINE_SERIES = frozenset({
    "KXNBAGAME", "KXNFLGAME", "KXNHLGAME", "KXNCAAFGAME", "KXMLBGAME", "KXNCAAMBGAME",
    "KXNBA1H", "KXNBA1Q", "KXNCAAMB1H", "KXNCAAB1H",
})
# Extreme tail-total NO floors (research/live_snipe/tail_total_boosters.py, BP-88).
TAIL_TOTAL_MIN_LINE = {
    "KXNHLTOTAL": 9.5, "KXNBATOTAL": 255.5, "KXNFLTOTAL": 58.5,
    "KXNBA1HTOTAL": 120.5, "KXNBA1QTOTAL": 60.5, "KXNCAAMB1HTOTAL": 70.5, "KXNCAAB1HTOTAL": 70.5,
}
LATE_SLATE_MAX_LIVE_GAMES = 5
LATE_SLATE_MIN_LEGS = 12
LATE_SLATE_MAX_LEGS = 26
SHARED_LEG_CAP = 2
V2_CFG = None  # set by run() when --leg-policy v2 is active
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


def _v2():
    from research.live_snipe import leg_policy_v2
    return leg_policy_v2


def _rq():
    from scripts import requote_loop
    return requote_loop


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
    if s == "KXNCAAMBTOTAL":
        # Blaine declined college limits: the mandatory model gate decides these legs.
        if total_line_of(leg) is None:
            return "game-total NO line unknown (extreme-tail check fails closed)"
        return None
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


def _protected_player_no(leg) -> bool:
    t = str(leg.get("ticker") or "")
    return (side_of(leg) == "no" and "PROT" in series_of(t) and sport_of(t) in ("NBA", "NHL")
            and PROTECTED_RULE_TEXT in str(leg.get("rules_secondary") or ""))


def standing_rule_problems(leg, *, min_price, max_price, max_spread, date_token=None,
                           allow_tiebreak_no=False) -> list:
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
        why.append("excluded sport (women's college/soccer/tennis/UFC/non-core)")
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
        if series not in TEAM_BOOSTER_SERIES and not (allow_tiebreak_no and _protected_player_no(leg)):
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


WATCH_LOG_PATH = REPO_ROOT / "research" / "live_snipe" / "gate_logs" / "ncaab_total_watch.jsonl"


def apply_standing_rules(legs, **kw):
    kept, dropped = [], []
    watch = []
    for l in legs:
        probs = standing_rule_problems(l, **kw)
        if probs:
            dropped.append({"ticker": l.get("ticker"), "side": side_of(l), "title": l.get("title"),
                            "reasons": probs, "stage": "standing_rules"})
        else:
            d = dict(l)
            if series_of(l.get("ticker")) == "KXNCAAMBTOTAL" and side_of(l) == "no":
                from research.live_snipe.college_game_lines import NCAAB_TOTAL_WATCH
                d.update(watch_item=True, watch_reason=NCAAB_TOTAL_WATCH)
                watch.append({"ts_utc": datetime.now(PT).astimezone(ZoneInfo("UTC")).isoformat(),
                              "ticker": d.get("ticker"), "side": "no", "side_ask": d.get("side_ask"),
                              "line": total_line_of(d), "event": "ncaab_total_watch",
                              "reason": NCAAB_TOTAL_WATCH})
            kept.append(d)
    if watch:
        try:
            WATCH_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(WATCH_LOG_PATH, "a") as fh:
                for w in watch:
                    fh.write(json.dumps(w, default=str) + "\n")
        except OSError as exc:
            print("WARNING: could not write NCAAB total watch log: %s" % exc, file=sys.stderr)
        print("WATCH: %d NCAAB game-total NO leg(s) passed to later checks; Dec 28-29 passing totals "
              "hit 83.3%%. Mandatory model gate applies." % len(watch), file=sys.stderr)
    return kept, dropped


def _drop(dropped, leg, reason, stage="dedupe"):
    dropped.append({"ticker": leg.get("ticker"), "side": side_of(leg), "title": leg.get("title"),
                    "reasons": [reason], "stage": stage})


def _gk(l):
    return l.get("game_key") or game_key(l.get("ticker"), l.get("event_ticker"))


def dedupe_conflicts(legs, multi_leg_per_game=None):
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

    if multi_leg_per_game is None:
        multi_leg_per_game = bool(V2_CFG is not None and V2_CFG.get("multi_leg_per_game", True))
    safest = lambda l: (-_f(l.get("side_ask")), str(l.get("ticker")))
    if multi_leg_per_game:
        cfg_eff = V2_CFG if V2_CFG is not None else {"multi_leg_per_game": True, "max_legs_per_game": 10}
        units, per_game, keep2, chosen = set(), {}, set(), []
        for l in sorted(uniq, key=lambda l: (-_f(l.get("model_p")), -_f(l.get("side_ask")), str(l.get("ticker")))):
            u, g = _v2().unit(l, cfg_eff), _v2().game(l)
            if u in units:
                _drop(dropped, l, "same market unit alternate rung (%s)" % (u,))
                continue
            if per_game.get(g, 0) >= cfg_eff.get("max_legs_per_game", 10):
                _drop(dropped, l, "max_legs_per_game cap (%s)" % g)
                continue
            if _v2()._conflicts(chosen, l):
                _drop(dropped, l, "logical conflict or opposite-lean same-game pair (%s)" % g)
                continue
            units.add(u)
            per_game[g] = per_game.get(g, 0) + 1
            keep2.add(id(l))
            chosen.append(l)
        out = [l for l in uniq if id(l) in keep2]
    else:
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
        out = [l for l in uniq if id(l) in keep_ids]
        if V2_CFG is not None:
            units, per_game, keep2, chosen = set(), {}, set(), []
            for l in sorted(out, key=lambda l: (-_f(l.get("model_p")), str(l.get("ticker")))):
                u, g = _v2().unit(l, V2_CFG), _v2().game(l)
                if (u in units or per_game.get(g, 0) >= V2_CFG["max_legs_per_game"]
                        or _v2()._conflicts(chosen, l)):
                    _drop(dropped, l, "leg policy v2: one leg per player / game side / game total, cap per game")
                    continue
                units.add(u)
                per_game[g] = per_game.get(g, 0) + 1
                keep2.add(id(l))
                chosen.append(l)
            out = [l for l in out if id(l) in keep2]
    return out, dropped


def parse_conflict_details(body):
    err = (body or {}).get("error") if isinstance(body, Mapping) else None
    if not isinstance(err, Mapping):
        err = body if isinstance(body, Mapping) else {}
    code = str(err.get("code") or "")
    details = err.get("details")
    text = ",".join(str(x) for x in details) if isinstance(details, (list, tuple)) else str(details or "")
    tickers = [t.strip() for t in re.split(r"[,\s]+", text) if t.strip().startswith("KX")]
    return code, tickers, str(err.get("message") or "")


def stronger_redundant_keep(legs, tickers) -> Optional[str]:
    """For redundant nested rungs, return the weaker leg to drop.

    The stronger condition guarantees the weaker one, so retaining it preserves the
    ticket's stricter probability and its higher payout.
    """
    from research.live_snipe import leg_policy_v2 as policy
    named = [l for l in legs if l.get("ticker") in tickers]
    if len(named) != 2:
        return None
    a, b = named
    if policy.unit(a) != policy.unit(b) or side_of(a) != side_of(b):
        return None
    x, y = policy._leg_strike(a), policy._leg_strike(b)
    if x is None or y is None or x == y:
        return None
    if side_of(a) == "yes":
        return (a if x < y else b)["ticker"]
    if side_of(a) == "no":
        return (a if x > y else b)["ticker"]
    return None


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


def build_ladder(pool, ladder=DEFAULT_LADDER, posted_targets=None, min_legs=2, tag_cap_ratio=None) -> dict:
    """Nested rungs: safest (highest side_ask) first; each rung grows to its posted
    target; the top rung takes every eligible leg. BP-92: with tag_cap_ratio, a rung
    also stops once its posted multiple reaches tag_cap_ratio x the rung tag."""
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
        if tag_cap_ratio:
            tgt = min(tgt, rung * tag_cap_ratio) if rung != top else rung * tag_cap_ratio
        chosen: list = []
        for l in ordered:
            chosen.append(dict(l))
            if len(chosen) >= min_legs and posted_multiplier(chosen) >= tgt:
                break
        rungs[rung] = chosen
    if tag_cap_ratio:
        for rung in list(rungs):
            rungs[rung] = _rq().cap_legs_to_tag(rungs[rung], rung, ratio=tag_cap_ratio, min_legs=min_legs)[0]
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
               shared_cap: Optional[int] = SHARED_LEG_CAP, shared_edge: float = SHARED_LEG_EDGE,
               tag_cap_ratio: Optional[float] = None):
    """Build all rungs of one wave.

    * safest (highest side_ask) first; a rung grows until its posted target (the top rung
      takes every eligible leg), then stops;
    * leg_caps: optional {rung: max legs} (late-slate maker caps);
    * shared_cap: a leg may appear in at most `shared_cap` tickets of the wave unless
      model_p - side_ask >= shared_edge. Rungs are built low -> high, so when the pool
      allows, higher rungs diversify into legs the lower rungs did not use.
    * tag_cap_ratio (BP-92): a rung stops adding legs once its posted multiple reaches
      tag_cap_ratio x its tag (and is trimmed back to that cap if one leg overshoots).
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
        if tag_cap_ratio:
            cap_t = rung * tag_cap_ratio
            tgt = cap_t if tgt is None else min(tgt, cap_t)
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
        if tag_cap_ratio and chosen:
            kept_c, trimmed_c, _ = _rq().cap_legs_to_tag(chosen, rung, ratio=tag_cap_ratio, min_legs=min_legs)
            if trimmed_c:
                chosen = kept_c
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
    for _ in range(max(max_rounds, len(legs)) + 1):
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
            if code == "duplicated_legs" and "already guarantees" in str(
                    ((body or {}).get("error") if isinstance((body or {}).get("error"), Mapping) else body or {})):
                drop = stronger_redundant_keep(legs, tickers) or drop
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


HARMLESS_UNVERIFIED_CHECKS = {
    ("availability_context", "officials_context"),
    ("availability_context", "weather_context"),
    ("availability_context", "pace_context"),
    ("microstructure_portfolio", "rfq_quote_shopping_log"),
    ("probability_sharp", "sharp_consensus"),
}


def harmless_unverified_audit(audit, ticket):
    """Allow only known optional context gaps when every leg passed the mandatory model gate."""
    if not isinstance(audit, Mapping) or audit.get("verdict") != "UNVERIFIED":
        return None
    if audit.get("blocks"):
        return None
    pillars = audit.get("pillars") or {}
    sr = pillars.get("standing_rules")
    if not isinstance(sr, Mapping) or sr.get("status") != "PASS":
        return None
    for name, p in pillars.items():
        status = p.get("status") if isinstance(p, Mapping) else p
        if status not in ("PASS", "UNVERIFIED"):
            return None
    missing = audit.get("unverified") or []
    if not missing:
        return None
    for u in missing:
        if not isinstance(u, Mapping) or (u.get("pillar"), u.get("check")) not in HARMLESS_UNVERIFIED_CHECKS:
            return None
    for name, p in pillars.items():
        if isinstance(p, Mapping) and p.get("status") == "UNVERIFIED":
            if not any(u.get("pillar") == name for u in missing):
                return None
    legs = ticket.get("legs") or []
    if not legs:
        return None
    from research.live_snipe import ordered_ladder
    cfg = V2_CFG or _v2().load_cfg()
    if any(ordered_ladder.problem(l, cfg, float(cfg.get("floor") or .85)) for l in legs):
        return None
    if any(not isinstance(l.get("model_gate"), Mapping) or l["model_gate"].get("ok") is not True for l in legs):
        return None
    prob = pillars.get("probability_sharp") or {}
    rows = prob.get("legs") or []
    if len(rows) != len(legs):
        return None
    for row in rows:
        if (not isinstance(row, Mapping) or row.get("calibration_problems")
                or row.get("price_proxy") or row.get("calibrated_p") is None):
            return None
    return sorted({str(u.get("check")) for u in missing})


def _ordered_on():
    return bool(V2_CFG is not None and V2_CFG.get("ordered_ladder", False)
                and V2_CFG.get("true_max_1000", False))


def _set_rung_legs(r, legs):
    legs = [dict(l) for l in legs]
    pm = round(posted_multiplier(legs), 2) if legs else None
    r.update(legs=legs, n_legs=len(legs), posted_mult=pm,
             yes_legs=sum(side_of(l) == "yes" for l in legs),
             no_legs=sum(side_of(l) == "no" for l in legs),
             prot_yes_legs=sum(side_of(l) == "yes" and "PROT" in series_of(l["ticker"]) for l in legs),
             leg_types=_count_types(legs))
    if isinstance(r.get("tag_cap"), dict):
        r["tag_cap"] = dict(r["tag_cap"], posted_after=pm)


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
            if summary["receipt_ok"] and _ordered_on():
                harmless = harmless_unverified_audit(audit, ticket)
                if harmless:
                    summary["harmless_unverified"] = harmless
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


def _open_rfq_round(transport, legs, *, stake: float, quote_wait_s: float, sleep=time.sleep,
                    deadline: Optional[float] = None) -> dict:
    """collection (conflict-resolving) -> RFQ -> poll quotes. Does not accept or delete."""
    rq = _rq()
    legs = list(legs)
    clog: list = []
    out: dict = {"legs": legs, "rfq_id": None, "quotes": []}
    s, b, legs, cdropped = create_collection_resolving(transport, legs, log=clog)
    out.update(collection_status=s, collection_conflict_log=clog, collection_dropped=cdropped, legs=legs)
    if s != 200 or not isinstance(b, Mapping) or not b.get("market_ticker"):
        out["collection_error"] = b
        out["error"] = "collection_failed"
        return out
    mt = b["market_ticker"]
    out["market_ticker"] = mt
    s, rid, b = rq.create_rfq(transport, mt, stake)
    out["rfq_status"] = s
    if s not in (200, 201) or not rid:
        out["rfq_error"] = b
        out["error"] = "rfq_failed"
        return out
    out["rfq_id"] = rid
    out["quotes"] = rq.poll_quotes(transport, rid, wait_s=quote_wait_s, user_id=OUR_USER_ID,
                                  deadline=deadline, sleep=sleep)
    return out


def _swap_factory(candidates, *, prob_floor=None, max_swaps=2, rule_kw=None):
    """Swap callback for the requote loop: alternate same-quality legs from unused candidates."""
    rq = _rq()
    tried: set = set()

    def leg_ok(c):
        if rule_kw is None or "fetch_ok" not in c:
            return True
        return not standing_rule_problems(c, **rule_kw)

    def combo_ok(trial):
        kept, dropped = dedupe_conflicts(trial)
        return len(kept) == len(trial)

    def swap(legs, n):
        return rq.propose_swaps(legs, candidates or [], max_swaps=max_swaps, tried=tried,
                                leg_ok=leg_ok, combo_ok=combo_ok, prob_floor=prob_floor)
    return swap


_SHORTEN_FIELDS = (
    "legs", "n_legs", "market_ticker", "rfq_id", "quotes", "chosen_quote", "quote_multiple",
    "chosen_quote_summary", "posted_mult", "yes_legs", "no_legs", "prot_yes_legs", "leg_types",
    "prebet_audit", "rung_multiple_check", "actual_multiple_label", "under_target",
    "under_target_note", "collection_conflict_log", "collection_dropped",
)


def _discard_shorten_fallback(transport, res: dict) -> None:
    fb = res.pop("_shorten_fallback", None)
    if not fb:
        return
    rid = fb["fields"].get("rfq_id")
    if rid and rid != res.get("rfq_id"):
        log = res.setdefault("requote_deleted_rfqs", [])
        if log is None:
            log = res["requote_deleted_rfqs"] = []
        _rq().delete_rfq(transport, rid, log)


def _release_shorten_claims(res: dict, claims=None) -> None:
    claims = res.pop("_shorten_claims", []) if claims is None else claims
    reg = res.get("_combo_registry")
    if reg is None or not claims:
        return
    label = res.get("label")
    active_legs = combo_leg_set(res.get("legs") or [])
    active_mt = str(res.get("market_ticker") or "")
    with reg.lock:
        for kind, key in claims:
            store = reg.claimed_legs if kind == "legs" else reg.claimed_mt
            active = active_legs if kind == "legs" else active_mt
            if key != active and store.get(key) == label:
                del store[key]


def _restore_full_rung(transport, res: dict, reason: str) -> bool:
    fb = res.pop("_shorten_fallback", None)
    if not fb:
        return False
    short_rid = res.get("rfq_id")
    full = fb["fields"]
    if short_rid and short_rid != full.get("rfq_id") and short_rid not in fb.get("deleted_short", []):
        # The accept helper may already have deleted a refused short RFQ.
        deleted_ids = {d.get("rfq_id") for d in (res.get("requote_deleted_rfqs") or [])}
        if short_rid not in deleted_ids:
            if res.get("requote_deleted_rfqs") is None:
                res["requote_deleted_rfqs"] = []
            _rq().delete_rfq(transport, short_rid, res["requote_deleted_rfqs"])
    for k in _SHORTEN_FIELDS:
        if k in full:
            res[k] = full[k]
        else:
            res.pop(k, None)
    res["decision"] = "quoted"
    res["_quoted"] = True
    info = dict(res.get("shorten_check") or {})
    info.update(chosen="full", reason="short_ticket_final_check_failed: %s" % reason)
    res["shorten_check"] = info
    _release_shorten_claims(res)
    return True


def quote_rung_live(transport, res: dict, *, stake: float, quote_wait_s: float,
                    requote: bool = True, requote_rounds: int = 3, requote_time_cap_s: float = 60.0,
                    early_accept_fill_fair: float = 0.85, swap_candidates=None, rule_kw=None,
                    sleep=time.sleep, shorten_check: bool = True,
                    shorten_drop_legs: Optional[int] = None,
                    shorten_payout_tolerance: float = 0.10, min_legs: int = 2,
                    min_fill_ratio: float = 0.0) -> dict:
    """Open the RFQ(s) for one rung and run the BP-92 requote loop. Does NOT accept.
    Leaves the RFQ holding the best quote open; deletes superseded RFQs. LIVE ONLY."""
    rq = _rq()
    if res.get("_accept_attempted") or res.get("placed"):
        # BUG-32: verify fill status before requoting; a rung that already accepted never re-quotes.
        res["requote_skipped_already_accepted"] = True
        return res
    legs = list(res["legs"])
    s, b = transport("GET", "%s/portfolio/balance" % TRADE)
    res["balance_before"] = _f((b or {}).get("balance_dollars")) if s == 200 else None
    t_start = time.monotonic()
    first = _open_rfq_round(transport, legs, stake=stake, quote_wait_s=quote_wait_s, sleep=sleep,
                            deadline=t_start + requote_time_cap_s if requote else None)
    res.update(collection_status=first.get("collection_status"),
               collection_conflict_log=first.get("collection_conflict_log"),
               collection_dropped=first.get("collection_dropped"), legs=first.get("legs") or legs)
    if first.get("error") == "collection_failed":
        res["collection_error"] = first.get("collection_error")
        res["decision"] = "collection_failed"
        return res
    res["market_ticker"] = first.get("market_ticker")
    res["rfq_status"] = first.get("rfq_status")
    if first.get("error") == "rfq_failed":
        res["rfq_error"] = first.get("rfq_error")
        res["decision"] = "rfq_failed"
        return res
    res["rfq_id"] = first.get("rfq_id")
    verdict = (res.get("prebet_audit") or {}).get("verdict")
    ctx = {"prebet_audit_verdict": verdict,
           "runs_on_block_verdict": True,
           "allow_under_target": bool(res.get("allow_under_target", False))}
    if requote:
        def open_round(new_legs):
            return _open_rfq_round(transport, new_legs, stake=stake, quote_wait_s=quote_wait_s,
                                   sleep=sleep, deadline=t_start + requote_time_cap_s)
        if (V2_CFG is not None and V2_CFG.get("true_max_1000", False)
                and float(res.get("target_multiple") or 0) == 1000.0):
            # Requote the same full set of legs rather than swapping away qualifying legs.
            swap_candidates = []
            if _ordered_on():
                shorten_check = False
        if _ordered_on():
            # Keep the distinct nested combinations; requote each one for the best price.
            swap_candidates = []
            shorten_check = False
        swap = _swap_factory(swap_candidates, prob_floor=res.get("prob_floor_used"), rule_kw=rule_kw)
        shortened_audits = {}
        short_claims = []

        def shorten_validate(candidate, rnd):
            target = res.get("target_multiple")
            kept, dropped = dedupe_conflicts(candidate)
            if dropped or len(kept) != len(candidate):
                return "dedupe_conflicts: %s" % dropped
            pm = posted_multiplier(candidate)
            if target is not None:
                chk = rung_multiple_check(target, pm)
                if chk["far_below_target"]:
                    return "under_target: posted %.4f < 0.5 x target %s" % (pm, target)
            if rule_kw is not None:
                for l in candidate:
                    problems = standing_rule_problems(l, **rule_kw)
                    if problems and _protected_player_no(l):
                        problems = standing_rule_problems(l, **dict(rule_kw, allow_tiebreak_no=True))
                    if problems:
                        return "standing_rules: %s %s" % (l.get("ticker"), problems)
            if V2_CFG is not None:
                true_max = ((float(target or 0) == 1000.0 and V2_CFG.get("true_max_1000", False))
                            or _ordered_on())
                ok = _v2().true_max_combo_ok(candidate, V2_CFG) if true_max else _v2().combo_ok(candidate, V2_CFG)
                if not ok:
                    return "leg_policy_combo"
                if target is not None and (pm or 0) < float(target) * (V2_CFG.get("min_build_ratio") or 0):
                    return "tier_not_buildable"
                nf = _ncaaf_drops(candidate)
                if nf:
                    return "ncaaf_calibration: %s" % nf
            if res.get("side_first_gate"):
                from research.live_snipe import side_first_gate as sfg
                for l in candidate:
                    d = l.get("side_first") or {}
                    if d.get("lean") and sfg.decision(l.get("side"), sfg.num(d.get("line")),
                                                      sfg.num(d.get("main_line")), d.get("lean")):
                        return "side_first_gate"
            reg = res.get("_combo_registry")
            label = res.get("label")
            refresh = res.get("_shorten_refresh_ledger")
            if refresh is not None:
                refresh()
            if reg is not None:
                key = combo_leg_set(candidate)
                with reg.lock:
                    existed = reg.claimed_legs.get(key) == label
                dup = reg.check_legs(label, candidate)
                if dup:
                    return "duplicate_combo: %s" % dup
                if not existed and ("legs", key) not in short_claims:
                    short_claims.append(("legs", key))
                if rnd is not None and rnd.get("market_ticker"):
                    mt = str(rnd["market_ticker"])
                    with reg.lock:
                        existed_mt = reg.claimed_mt.get(mt) == label
                    dup = reg.check_ticker(label, mt)
                    if dup:
                        return "duplicate_combo: %s" % dup
                    if not existed_mt and ("mt", mt) not in short_claims:
                        short_claims.append(("mt", mt))
            if rnd is None:
                from research.live_snipe.mandatory_model_gate import gate_legs
                g = gate_legs(candidate, floor=float(res.get("model_gate_floor") or 0.85),
                              ticket=str(label or ""), path=PLACER_NAME + ":shorten",
                              log=False, allow_trade_refresh=False, live_routing=True)
                if g["rejected"]:
                    return "mandatory_model_gate: %s" % g["rejected"]
                # Direct quote_rung_live callers may not attach an audit; run() always does.
                if "prebet_audit" in res:
                    ticket = {"ticket_id": label, "venue": "kalshi",
                              "slate_date": res.get("_shorten_slate_date"),
                              "protected_picks": True, "stake": stake, "target_multiple": target,
                              "legs": [dict(l) for l in candidate]}
                    audit = run_prebet_audit(ticket, live=True, receipt_dir=res.get("_shorten_receipt_dir"))
                    bad = audit_refusal_verdict(audit)
                    if audit.get("standing_rules") == "BLOCK":
                        return "standing_rules_audit_block"
                    if bad and not res.get("audit_override"):
                        return "prebet_audit: %s" % bad
                    shortened_audits[combo_leg_set(candidate)] = audit
            else:
                entry = rnd.get("chosen") or {}
                mult = round(float(entry.get("fill_mult") or 0), 2)
                if target is not None and mult < float(target) * min_fill_ratio:
                    return "quote_below_floor"
                floor_ff = (V2_CFG or {}).get("min_fill_fair") or 0
                fof = entry.get("fill_over_fair")
                if floor_ff and (fof is None or fof < floor_ff):
                    return "quote_below_fill_fair_floor"
            return None

        loop = rq.requote_loop(legs=res["legs"], first_round=first, request=transport,
                               open_round=open_round, swap=swap, max_rounds=requote_rounds,
                               time_cap_s=requote_time_cap_s,
                               early_accept_fill_fair=early_accept_fill_fair, start=t_start,
                               context=ctx, shorten_check=shorten_check,
                               shorten_drop_legs=shorten_drop_legs,
                               shorten_payout_tolerance=shorten_payout_tolerance,
                               min_legs=min_legs, target_multiple=res.get("target_multiple"),
                               shorten_validate=shorten_validate, stake=stake,
                               shorten_defer_cleanup=True)
        res["_shorten_claims"] = short_claims
    else:
        fair = rq.posted_multiplier(res["legs"])
        bq = rq.best_quote(first.get("quotes") or [], fair)
        loop = {"requote_attempts": [{"round": 1, "rfq_id": first.get("rfq_id"),
                                     "quote_count": len(first.get("quotes") or []),
                                     "best_fill_mult": round(bq["fill_mult"], 4) if bq else None,
                                     "fair_mult": round(fair, 4) if fair else None,
                                     "fill_over_fair": round(bq["fill_over_fair"], 4) if bq and bq["fill_over_fair"] is not None else None,
                                     "swaps": [], "n_legs": len(res["legs"]),
                                     "elapsed_s": round(time.monotonic() - t_start, 3)}],
                "requote_rounds": 1, "requote_improved": False, "requote_stop_reason": "requote_disabled",
                "requote_deleted_rfqs": [], "best": bq, "best_rfq_id": first.get("rfq_id"),
                "best_round": 1, "best_legs": res["legs"], "best_round_extra": first,
                "any_quote": bq is not None,
                "shorten_check": rq.skipped_shorten_check("requote_disabled", "full" if bq else None)}
        loop["requote_attempts"][0].update(attempt_fields_disabled := rq.attempt_log_fields(res["legs"], bq, stake))
        if bq:
            loop["shorten_check"]["full_allin_mult"] = attempt_fields_disabled["allin_mult"]
            loop["shorten_check"]["full_leg_count"] = len(res["legs"])
    for k in ("requote_attempts", "requote_rounds", "requote_improved", "requote_stop_reason",
              "requote_deleted_rfqs", "shorten_check"):
        res[k] = loop.get(k)
    res["requote_context"] = ctx
    best = loop.get("best")
    if best is None:
        # no quote in any round: nothing to accept; make sure no RFQ hangs open
        for a in loop.get("requote_attempts") or []:
            if a.get("rfq_id"):
                rq.delete_rfq(transport, a["rfq_id"])
        res["decision"] = "no_quotes"
        res["_quoted"] = False
        return res
    extra = loop.get("best_round_extra") or {}
    res["legs"] = list(loop.get("best_legs") or res["legs"])
    res["n_legs"] = len(res["legs"])
    if extra.get("market_ticker"):
        res["market_ticker"] = extra["market_ticker"]
    res["rfq_id"] = loop.get("best_rfq_id")
    chosen = best["quote"]
    res["quotes"] = [{k: v for k, v in q.items() if k != "creator_id"} for q in (extra.get("quotes") or [])]
    res["chosen_quote"] = {k: v for k, v in chosen.items() if k != "creator_id"}
    res["quote_multiple"] = round(best["fill_mult"], 2)
    res["chosen_quote_summary"] = {
        "rfq_id": loop.get("best_rfq_id"), "quote_id": chosen.get("id") or chosen.get("quote_id"),
        "round": loop.get("best_round"),
        "fill_mult": round(best["fill_mult"], 4) if best["fill_mult"] is not None else None,
        "fair_mult": round(best["fair_mult"], 4) if best["fair_mult"] else None,
        "fill_over_fair": round(best["fill_over_fair"], 4) if best["fill_over_fair"] is not None else None,
    }
    res["_quoted"] = True
    res["decision"] = "quoted"
    if loop.get("_shorten_fallback"):
        fb = loop["_shorten_fallback"]
        full_best = fb["best"]
        full_extra = fb.get("best_round_extra") or {}
        full_quote = full_best["quote"]
        full = {k: res[k] for k in _SHORTEN_FIELDS if k in res}
        fl = list(fb["best_legs"])
        full.update({
            "legs": fl, "n_legs": len(fl), "rfq_id": fb["best_rfq_id"],
            "market_ticker": full_extra.get("market_ticker") or first.get("market_ticker"),
            "quotes": [{k: v for k, v in q.items() if k != "creator_id"}
                       for q in (full_extra.get("quotes") or [])],
            "chosen_quote": {k: v for k, v in full_quote.items() if k != "creator_id"},
            "quote_multiple": round(full_best["fill_mult"], 2),
            "chosen_quote_summary": {
                "rfq_id": fb["best_rfq_id"],
                "quote_id": full_quote.get("id") or full_quote.get("quote_id"),
                "round": fb.get("best_round"),
                "fill_mult": round(full_best["fill_mult"], 4),
                "fair_mult": round(full_best["fair_mult"], 4) if full_best.get("fair_mult") else None,
                "fill_over_fair": (round(full_best["fill_over_fair"], 4)
                                   if full_best.get("fill_over_fair") is not None else None),
            },
        })
        if fl and all(_f(l.get("side_ask")) > 0 for l in fl):
            full["posted_mult"] = round(posted_multiplier(fl), 2)
        res["_shorten_fallback"] = {"fields": full}
        sl = res["legs"]
        res.update(posted_mult=round(posted_multiplier(sl), 2) if sl else None,
                   yes_legs=sum(side_of(l) == "yes" for l in sl),
                   no_legs=sum(side_of(l) == "no" for l in sl),
                   prot_yes_legs=sum(side_of(l) == "yes" and "PROT" in series_of(l["ticker"]) for l in sl),
                   leg_types=_count_types(sl))
        short_audit = shortened_audits.get(combo_leg_set(sl))
        if short_audit is not None:
            res["prebet_audit"] = short_audit
        if res.get("target_multiple") is not None:
            res["rung_multiple_check"] = rung_multiple_check(res["target_multiple"], posted_multiplier(sl))
            res.pop("under_target", None)
            res.pop("under_target_note", None)
            label_rung_multiple(res, res["rung_multiple_check"])
    _release_shorten_claims(res)
    return res


def accept_quoted_rung(transport, res: dict, *, min_fill_ratio: float, sleep=time.sleep) -> dict:
    if not res.get("_shorten_fallback"):
        return _accept_quoted_rung(transport, res, min_fill_ratio=min_fill_ratio, sleep=sleep)
    short_rid = res.get("rfq_id")
    try:
        out = _accept_quoted_rung(transport, res, min_fill_ratio=min_fill_ratio, sleep=sleep)
    except Exception:
        # An exception during acceptance is ambiguous: never submit a second accept.
        if res.get("_accept_attempted"):
            _discard_shorten_fallback(transport, res)
            raise
        # Before acceptance, preserve the original ticket.
        if res.get("_shorten_fallback"):
            _restore_full_rung(transport, res, "error_before_short_accept")
            return _accept_quoted_rung(transport, res, min_fill_ratio=min_fill_ratio, sleep=sleep)
        raise
    if not res.get("_shorten_fallback"):
        return out
    decision = str(res.get("decision") or "")
    if res.get("_accept_attempted"):
        status = res.get("accept_status")
        # Only a definite rejection permits accepting the full ticket instead.
        if decision == "accept_failed" and isinstance(status, int) and 400 <= status < 500:
            fb = res["_shorten_fallback"]
            fb["deleted_short"] = [short_rid]
            res.pop("_accept_attempted", None)
            for k in ("accept_status", "accept_body"):
                res.pop(k, None)
            _restore_full_rung(transport, res, decision)
            return _accept_quoted_rung(transport, res, min_fill_ratio=min_fill_ratio, sleep=sleep)
        _discard_shorten_fallback(transport, res)
        return out
    # A refusing gate deletes the current RFQ itself (unless there was no quote).
    if decision != "quoted" and res.get("_quoted"):
        res["_shorten_fallback"]["deleted_short"] = [short_rid]
    _restore_full_rung(transport, res, decision)
    return _accept_quoted_rung(transport, res, min_fill_ratio=min_fill_ratio, sleep=sleep)


def _accept_quoted_rung(transport, res: dict, *, min_fill_ratio: float, sleep=time.sleep) -> dict:
    """Accept the best quote found by quote_rung_live, then verify fills. LIVE ONLY."""
    rq = _rq()
    # GB-198: mandatory shared model gate for every caller of this accept helper
    # (fast placer and manual RFQ scripts that reuse it).
    from research.live_snipe.mandatory_model_gate import gate_legs
    _g = gate_legs(res.get("legs") or [], floor=float(res.get("model_gate_floor") or 0.85),
                   ticket=str(res.get("label") or ""), path="fast_parlay_placer.accept_quoted_rung",
                   log=True, allow_trade_refresh=False, live_routing=True)
    res["mandatory_model_gate"] = _g["summary"]
    if _g["rejected"] or not res.get("legs"):
        res["decision"] = "refuse_mandatory_model_gate"
        res["mandatory_model_gate_rejected"] = _g["rejected"]
        if res.get("rfq_id"):
            try:
                rq.delete_rfq(transport, res["rfq_id"])
            except Exception:
                pass
        return res
    if res.get("side_first_gate"):
        from research.live_snipe import side_first_gate as _sfg
        _bad_side = []
        for _l in res.get("legs") or []:
            _d = _l.get("side_first") or {}
            if _d.get("lean"):
                _why = _sfg.decision(_l.get("side"), _sfg.num(_d.get("line")), _sfg.num(_d.get("main_line")), _d["lean"])
                if _why:
                    _bad_side.append({"ticker": _l.get("ticker"), "side": _l.get("side"), "reasons": [_why]})
        if _bad_side:
            res["decision"] = "refuse_side_first_gate"
            res["side_first_rejected"] = _bad_side
            if res.get("rfq_id"):
                try:
                    rq.delete_rfq(transport, res["rfq_id"])
                except Exception:
                    pass
            return res
    if _ordered_on() and res.get("_ordered_ticket"):
        from research.live_snipe import ordered_ladder as _ol
        _bad = []
        for _l in res.get("legs") or []:
            _why = _ol.problem(_l, V2_CFG, float(V2_CFG.get("floor") or .85))
            if _why:
                _bad.append({"ticker": _l.get("ticker"), "side": _l.get("side"), "reasons": [_why]})
        if not _ol.combo_ok(res.get("legs") or [], V2_CFG):
            _bad.append({"ticker": None, "side": None, "reasons": ["incompatible combination"]})
        if _bad:
            res["decision"] = "refuse_ordered_ladder_gate"
            res["ordered_ladder_rejected"] = _bad
            if res.get("rfq_id"):
                try:
                    rq.delete_rfq(transport, res["rfq_id"])
                except Exception:
                    pass
            return res
    if not res.get("_quoted"):
        return res
    if res.get("_accept_attempted"):
        # BUG-32: never accept twice for one rung (a second accept would double the stake).
        res["duplicate_accept_blocked"] = True
        print("BUG-32: %s already attempted an accept; refusing a second accept" % res.get("label"),
              file=sys.stderr)
        return res
    rid = res["rfq_id"]
    mt = res.get("market_ticker")
    best = res["chosen_quote"]
    mult = float(res["quote_multiple"])
    floor_ff = (V2_CFG or {}).get("min_fill_fair") or 0
    fof = (res.get("chosen_quote_summary") or {}).get("fill_over_fair")
    if floor_ff and (fof is None or fof < floor_ff):
        rq.delete_rfq(transport, rid)
        res["decision"] = "quote_below_fill_fair_floor (%s < %.2f)" % (fof, floor_ff)
        return res
    if mult < res["target_multiple"] * min_fill_ratio:
        rq.delete_rfq(transport, rid)
        res["decision"] = "quote_below_floor (%.1fx < %.1fx)" % (mult, res["target_multiple"] * min_fill_ratio)
        return res
    res["fill_ratio"] = round(mult / float(res["target_multiple"]), 4) if res.get("target_multiple") else None
    res["fill_fair_ratio"] = fof
    print("fill ratio %s: target=%s fair=%s minimum=%s" % (
        res.get("label"), res["fill_ratio"], fof, min_fill_ratio), file=sys.stderr)
    qid = best.get("id") or best.get("quote_id")
    registry = res.get("_combo_registry")
    # BUG-32: snapshot fills already on this combo market BEFORE accepting, so fills from
    # earlier tickets on the same market_ticker are never attributed to this rung.
    pre_ids: set = set()
    pre_ok = False
    if mt:
        try:
            s0, b0 = transport("GET", "%s/portfolio/fills?ticker=%s&limit=50" % (TRADE, mt))
            if s0 == 200:
                pre_ok = True
                pre_ids = {_fill_key(f) for f in ((b0 or {}).get("fills") or [])
                           if isinstance(f, Mapping) and _fill_key(f)}
        except BudgetExceeded:
            raise
        except Exception:
            pre_ok = False
    if registry is not None and mt:
        pre_ids |= registry.known_fill_ids(mt)
    seen_before = (bool(pre_ids) or not pre_ok
                   or (registry.ticker_seen_before(mt) if registry is not None else False))
    res["_accept_attempted"] = True
    from research.live_snipe import mandatory_model_gate as _mg
    _ctx = getattr(_mg, "TICKET_GATE_FLOOR", None)
    _token = _ctx.set(float(res.get("model_gate_floor") or 0.85)) if _ctx is not None else None
    try:
        s, b = transport("PUT", "%s/communications/rfqs/%s/quotes/%s/accept" % (TRADE, rid, qid),
                         {"accepted_side": "no"})
    finally:
        if _ctx is not None:
            _ctx.reset(_token)
    res["accept_status"] = s
    res["accept_body"] = b
    if s not in (200, 201, 204):
        res["decision"] = "accept_failed"
        rq.delete_rfq(transport, rid)
        return res
    if res.get("_shorten_fallback"):
        _discard_shorten_fallback(transport, res)
    fills: list = []
    raw_fills: list = []
    attribution = "none"
    for _ in range(6):
        sleep(1.0)
        s, b = transport("GET", "%s/portfolio/fills?ticker=%s&limit=50" % (TRADE, mt))
        raw_fills = [f for f in ((b or {}).get("fills") or []) if isinstance(f, Mapping)]
        if registry is not None and mt:
            known = registry.known_fill_ids(mt)
        else:
            known = set()
        new = [f for f in raw_fills if _fill_key(f) and _fill_key(f) not in pre_ids
               and _fill_key(f) not in known]
        if new:
            fills, attribution = new, "new_since_accept"
            break
        if raw_fills and not seen_before and (pre_ok or not pre_ids):
            # Mock/legacy transports can list the fill before the accept snapshot; with no
            # earlier fill on this market anywhere, every fill here belongs to this rung.
            fills, attribution = [f for f in raw_fills if _fill_key(f) not in known or not _fill_key(f)], \
                "only_fills_on_unseen_market"
            break
    stale = [f for f in raw_fills if f not in fills]
    s, b = transport("GET", "%s/portfolio/orders?ticker=%s&limit=20" % (TRADE, mt))
    orders = (b or {}).get("orders") or []
    s, b = transport("GET", "%s/portfolio/balance" % TRADE)
    res["balance_after"] = _f((b or {}).get("balance_dollars")) if s == 200 else None
    s, b = transport("GET", "%s/markets/%s" % (TRADE, mt))
    sel = ((b or {}).get("market") or {}).get("mve_selected_legs") or []
    res["api_check"] = {"fills": len(fills), "fills_on_market": len(raw_fills),
                        "stale_fills_excluded": len(stale), "combo_legs": len(sel),
                        "combo_prot": sum("PROT" in str(x.get("market_ticker")) for x in sel),
                        "combo_sides": sorted({str(x.get("side")) for x in sel})}
    order_ids = {str(f.get("order_id")) for f in fills if f.get("order_id")}
    if order_ids:
        orders = [o for o in orders if str(o.get("order_id")) in order_ids] or orders
    res["fills"] = fills
    res["orders"] = orders
    res["fill_attribution"] = {"mode": attribution, "pre_accept_fill_ids": sorted(pre_ids),
                               "pre_accept_snapshot_ok": pre_ok,
                               "excluded_fill_ids": sorted({_fill_key(f) for f in stale if _fill_key(f)}),
                               "attributed_fill_ids": sorted({_fill_key(f) for f in fills if _fill_key(f)})}
    if registry is not None and fills:
        registry.attribute(mt, fills)
    res["placed"] = len(fills) > 0
    res["decision"] = "PLACED" if fills else "accepted_not_filled"
    if not fills and stale:
        res["decision"] = "accepted_not_filled (only earlier tickets' fills on %s)" % mt
    requested = _f(res.get("requested_stake", res.get("stake")))
    contracts, cost, fees = _fills_cost(fills)
    filled_cost = round(cost + fees, 4) if fills else 0.0
    res["requested_stake"] = requested
    res["filled_cost"] = filled_cost
    res["stake_guard"] = {"requested_stake": requested, "filled_cost": filled_cost,
                          "tolerance": STAKE_OVERRUN_TOLERANCE,
                          "overrun": bool(fills and requested > 0
                                          and filled_cost > requested + STAKE_OVERRUN_TOLERANCE + 1e-9)}
    if res["stake_guard"]["overrun"]:
        print("BUG-32 STAKE OVERRUN: %s filled $%.4f > requested $%.4f + $%.2f" % (
            res.get("label"), filled_cost, requested, STAKE_OVERRUN_TOLERANCE), file=sys.stderr)
    if res.get("_shorten_fallback"):
        _discard_shorten_fallback(transport, res)
    return res


def place_rung_live(transport, res: dict, *, stake: float, quote_wait_s: float, min_fill_ratio: float,
                    sleep=time.sleep, requote: bool = True, requote_rounds: int = 3,
                    requote_time_cap_s: float = 60.0, early_accept_fill_fair: float = 0.85,
                    swap_candidates=None, rule_kw=None, shorten_check: bool = True,
                    shorten_drop_legs: Optional[int] = None,
                    shorten_payout_tolerance: float = 0.10, min_legs: int = 2) -> dict:
    """collection (conflict-resolving) -> RFQ -> requote loop -> accept best -> fills. LIVE ONLY."""
    quote_rung_live(transport, res, stake=stake, quote_wait_s=quote_wait_s, requote=requote,
                    requote_rounds=requote_rounds, requote_time_cap_s=requote_time_cap_s,
                    early_accept_fill_fair=early_accept_fill_fair, swap_candidates=swap_candidates,
                    rule_kw=rule_kw, sleep=sleep, shorten_check=shorten_check,
                    shorten_drop_legs=shorten_drop_legs,
                    shorten_payout_tolerance=shorten_payout_tolerance, min_legs=min_legs,
                    min_fill_ratio=min_fill_ratio)
    return accept_quoted_rung(transport, res, min_fill_ratio=min_fill_ratio, sleep=sleep)


def rebuild_inverted_rung(legs, candidates, *, lower_multiple: float, tag: float, prob_floor=None,
                         leg_cap: Optional[int] = None) -> tuple:
    """One rebuild for an inverted tier: fresh leg set from unused candidates first; if
    that cannot beat the tier below on posted multiple, add more unused legs to the
    current set. Returns (new_legs, info)."""
    rq = _rq()
    used = {leg_key(l) for l in legs}
    unused = [c for c in (candidates or []) if leg_key(c) not in used]
    if prob_floor is not None:
        unused = [c for c in unused if (rq.model_p_of(c) is None and not rq.pool_has_model_p(candidates or []))
                  or (rq.model_p_of(c) is not None and rq.model_p_of(c) >= prob_floor - 1e-12)]
    unused_kept, _ = dedupe_conflicts([dict(c) for c in unused])
    target = max(float(lower_multiple), float(tag))
    fresh = sorted(unused_kept, key=lambda l: (-_f(l.get("side_ask")), str(l.get("ticker"))))
    if leg_cap is not None:
        fresh = fresh[:leg_cap]
    if len(fresh) >= 2 and posted_multiplier(fresh) > target:
        return fresh, {"rebuild_kind": "fresh_leg_set", "legs": len(fresh)}
    # add more legs: payout-heavy unused legs first
    grown = [dict(l) for l in legs]
    adds = sorted(unused_kept, key=lambda l: (_f(l.get("side_ask")), str(l.get("ticker"))))
    added = 0
    for c in adds:
        if leg_cap is not None and len(grown) >= leg_cap:
            break
        trial, dd = dedupe_conflicts(grown + [dict(c)])
        if dd:
            continue
        grown = trial
        added += 1
        if posted_multiplier(grown) > target * 1.25:
            break
    if added:
        return grown, {"rebuild_kind": "more_legs", "added": added, "legs": len(grown)}
    if len(fresh) >= 2:
        return fresh, {"rebuild_kind": "fresh_leg_set_short", "legs": len(fresh)}
    return [dict(l) for l in legs], {"rebuild_kind": "no_alternative_legs", "legs": len(legs)}



# ---------------------------------------------------------------- BUG-32 (Dec 30 2026)
# Live-mode safety guards added after the Dec 30 AM / RERUN / MAX waves:
#   1. pre-bet audit BLOCK / UNVERIFIED refuse by default in live mode
#      (explicit override: --allow-audit-block "<reason>", loudly logged),
#   2. cross-rung duplicate combo guard (same run/wave + open same-day ledger rows),
#   3. rung label vs posted multiple check (posted < 0.5 x target for targets >= 25x),
#   4. fill attribution: only fills that are new since this rung's accept (and not already
#      attributed to another ticket) count toward placed/stake; one accept per rung.
AUDIT_REFUSE_VERDICTS = frozenset({"BLOCK", "UNVERIFIED"})
RUNG_MULT_MIN_RATIO = 0.5
RUNG_MULT_MIN_TARGET = 25.0
STAKE_OVERRUN_TOLERANCE = 0.02
LEDGER_FILL_EVENTS = frozenset({"combo_fill", "accept_fill", "combo_placed", "accept_fill_reconstructed"})
LEDGER_CLOSE_EVENTS = frozenset({"settlement", "close"})


def audit_override_reason(args) -> Optional[str]:
    raw = getattr(args, "allow_audit_block", None)
    if raw is None:
        return None
    raw = str(raw).strip()
    return raw or None


def audit_refusal_verdict(audit) -> Optional[str]:
    """Return the verdict that must refuse a live placement, or None if the audit allows it.
    A skipped or missing audit counts as UNVERIFIED."""
    if not isinstance(audit, Mapping) or audit.get("skipped"):
        return "UNVERIFIED"
    v = audit.get("verdict")
    if v is None or str(v).strip() == "":
        return "UNVERIFIED"
    v = str(v).strip().upper()
    if (v == "UNVERIFIED" and _ordered_on() and audit.get("receipt_ok")
            and audit.get("standing_rules") == "PASS" and not audit.get("n_blocks")
            and not audit.get("block_checks") and audit.get("harmless_unverified")):
        return None
    return v if v in AUDIT_REFUSE_VERDICTS else None


def rung_multiple_check(target, posted) -> dict:
    """Honest target/posted record plus the far-below-target flag (BP-64 style 0.50 ratio)."""
    try:
        t = float(target)
    except (TypeError, ValueError):
        t = 0.0
    try:
        p = float(posted) if posted is not None else None
    except (TypeError, ValueError):
        p = None
    applies = t >= RUNG_MULT_MIN_TARGET
    minimum = round(RUNG_MULT_MIN_RATIO * t, 4)
    far = bool(applies and (p is None or p < minimum - 1e-9))
    return {"target_mult": t, "posted_mult": round(p, 2) if p is not None and p != float("inf") else p,
            "min_posted_mult": minimum if applies else None, "ratio_floor": RUNG_MULT_MIN_RATIO,
            "applies": applies, "far_below_target": far,
            "posted_over_target": round(p / t, 4) if p is not None and t > 0 and p != float("inf") else None}


def label_rung_multiple(r, chk):
    """Record the actual multiple; a short ladder still fills at the best available quote."""
    p = chk.get("posted_mult")
    label = ("%gx target" % chk["target_mult"]) + (" | %.2fx posted" % p if p is not None else " | posted multiple unknown")
    if chk.get("far_below_target"):
        label += " (below target)"
    r["actual_multiple_label"] = label
    chk["action"] = "label_and_fill_best_quote" if chk.get("far_below_target") else "fill_best_quote"
    chk["label"] = label
    if chk.get("far_below_target"):
        r["under_target"] = True
        r["under_target_note"] = ("posted %.2fx vs %.0fx target; fill at the best available quote"
                                  % (p or 0.0, chk["target_mult"]))


def combo_leg_set(legs) -> tuple:
    out = set()
    for l in legs or []:
        if not isinstance(l, Mapping):
            continue
        t = l.get("ticker") or l.get("market_ticker")
        if t:
            out.add((str(t), side_of(l)))
    return tuple(sorted(out))


def _row_slate(d: Mapping[str, Any]) -> Optional[str]:
    sd = d.get("slate_date")
    if sd:
        return str(sd)[:10]
    ts = d.get("ts_pt")
    return str(ts)[:10] if ts else None


def load_same_day_combos(path, slate_date: str) -> dict:
    """READ-ONLY scan of the combos ledger for open same-day placed combos.
    Returns {"tickers": {mt: ticket}, "leg_sets": {legset: ticket}, "fill_ids": {mt: set},
    "order_ids": {mt: set}, "rows": n}. Closed/settled tickers are not 'open'."""
    out = {"tickers": {}, "leg_sets": {}, "fill_ids": {}, "order_ids": {}, "rows": 0, "path": str(path)}
    p = Path(path)
    if not p.is_file():
        return out
    rows = []
    with open(p, "r") as fh:  # read-only
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if isinstance(d, Mapping):
                rows.append(d)
    closed = set()
    for d in rows:
        if d.get("event") in LEDGER_CLOSE_EVENTS:
            t = d.get("ticker") or d.get("market_ticker")
            if t:
                closed.add(str(t))
    for d in rows:
        if d.get("event") not in LEDGER_FILL_EVENTS:
            continue
        if d.get("placed") is False:
            continue
        if _row_slate(d) != str(slate_date)[:10]:
            continue
        mt = d.get("market_ticker") or d.get("ticker")
        mt = str(mt) if mt else None
        ticket = str(d.get("ticket") or d.get("ticket_id") or d.get("tag") or "?")
        fills = [f for f in (d.get("fills") or []) if isinstance(f, Mapping)]
        if mt:
            for f in fills:
                fid = f.get("fill_id") or f.get("trade_id")
                if fid:
                    out["fill_ids"].setdefault(mt, set()).add(str(fid))
                if f.get("order_id"):
                    out["order_ids"].setdefault(mt, set()).add(str(f.get("order_id")))
            if d.get("order_id"):
                out["order_ids"].setdefault(mt, set()).add(str(d.get("order_id")))
        if mt and mt in closed:
            continue
        out["rows"] += 1
        if mt:
            out["tickers"].setdefault(mt, ticket)
        ls = combo_leg_set(d.get("legs") or [])
        if ls:
            out["leg_sets"].setdefault(ls, ticket)
    return out


class ComboRegistry:
    """Thread-safe record of combos claimed/bought by rungs of this run plus the ledger."""

    def __init__(self, ledger: Optional[dict] = None):
        self.lock = threading.Lock()
        self.ledger = ledger or {"tickers": {}, "leg_sets": {}, "fill_ids": {}, "order_ids": {}}
        self.claimed_legs: dict = {}
        self.claimed_mt: dict = {}
        self.bought_legs: dict = {}
        self.bought_mt: dict = {}
        self.attributed_fills: dict = {}

    def check_legs(self, label, legs) -> Optional[dict]:
        ls = combo_leg_set(legs)
        if not ls:
            return None
        with self.lock:
            if ls in self.ledger["leg_sets"]:
                return {"by": "ledger_same_day", "ticket": self.ledger["leg_sets"][ls], "match": "leg_set"}
            for store, kind in ((self.bought_legs, "run_bought"), (self.claimed_legs, "run_in_flight")):
                other = store.get(ls)
                if other and other != label:
                    return {"by": kind, "ticket": other, "match": "leg_set"}
            self.claimed_legs[ls] = label
        return None

    # RT-20261230-02: exact leg-set matching misses near-duplicates (Dec 30: 25 pairs
    # with overlap >= 0.80 of the smaller leg set passed the exact guard).
    NEAR_DUP_OVERLAP = 0.80

    def near_duplicate_pool(self, label) -> list:
        """(ticket, leg_set, source) for open same-day ledger rows and rungs bought in this run."""
        with self.lock:
            pool = [(t, ls, "ledger_same_day") for ls, t in self.ledger.get("leg_sets", {}).items()]
            pool += [(t, ls, "run_bought") for ls, t in self.bought_legs.items()]
        return [x for x in pool if x[0] != label]

    def check_near_duplicate(self, label, legs, threshold=None):
        """Return the bought combo (this run or open same-day ledger rows) whose leg set
        overlaps `legs` by >= threshold of the smaller set, or None. Read-only: never
        claims. Near-duplicates are diversified (swap / shorter ticket) or labelled, not
        refused, so the best-effort fill rule holds; exact duplicates stay refused by
        check_legs / check_ticker."""
        from scripts import bp95_wave_guards as _g95
        thr = self.NEAR_DUP_OVERLAP if threshold is None else float(threshold)
        return _g95.find_near_duplicate(label, legs, self.near_duplicate_pool(label), thr)

    def check_ticker(self, label, mt) -> Optional[dict]:
        if not mt:
            return None
        mt = str(mt)
        with self.lock:
            if mt in self.ledger["tickers"]:
                return {"by": "ledger_same_day", "ticket": self.ledger["tickers"][mt], "match": "market_ticker",
                        "market_ticker": mt}
            for store, kind in ((self.bought_mt, "run_bought"), (self.claimed_mt, "run_in_flight")):
                other = store.get(mt)
                if other and other != label:
                    return {"by": kind, "ticket": other, "match": "market_ticker", "market_ticker": mt}
            self.claimed_mt[mt] = label
        return None

    def mark_bought(self, label, mt, legs) -> None:
        with self.lock:
            if mt:
                self.bought_mt[str(mt)] = label
            ls = combo_leg_set(legs)
            if ls:
                self.bought_legs[ls] = label

    def release(self, label) -> None:
        with self.lock:
            for store in (self.claimed_legs, self.claimed_mt):
                for k in [k for k, v in store.items() if v == label]:
                    del store[k]

    def known_fill_ids(self, mt) -> set:
        if not mt:
            return set()
        mt = str(mt)
        with self.lock:
            return set(self.ledger["fill_ids"].get(mt, set())) | set(self.attributed_fills.get(mt, set()))

    def attribute(self, mt, fills) -> None:
        if not mt:
            return
        with self.lock:
            s = self.attributed_fills.setdefault(str(mt), set())
            for f in fills or []:
                fid = f.get("fill_id") or f.get("trade_id")
                if fid:
                    s.add(str(fid))

    def ticker_seen_before(self, mt) -> bool:
        if not mt:
            return False
        mt = str(mt)
        with self.lock:
            return mt in self.ledger["tickers"] or mt in self.bought_mt or bool(self.ledger["fill_ids"].get(mt))


def _fill_key(f: Mapping[str, Any]) -> Optional[str]:
    fid = f.get("fill_id") or f.get("trade_id")
    return str(fid) if fid else None


def _fills_cost(fills) -> tuple:
    contracts = sum(_f(f.get("count_fp")) for f in fills)
    cost = sum(_f(f.get("count_fp")) * _f(f.get("yes_price_dollars")) for f in fills)
    fees = sum(_f(f.get("fee_cost")) for f in fills)
    return contracts, cost, fees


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
        "target_multiple": res["target_multiple"], "target_mult": res["target_multiple"],
        "requested_stake": res.get("requested_stake", res.get("stake")),
        "stake": all_in, "all_in": all_in, "fee": round(fees, 4), "contracts": contracts,
        "balance_before": res.get("balance_before"), "balance_after": res.get("balance_after"),
        "posted_mult": round(posted_multiplier(legs), 2), "fill_multiple": res.get("quote_multiple"),
        "decision": res.get("decision"), "placed": res.get("placed"), "live": True,
        "rfq_id": res.get("rfq_id"), "api_check": res.get("api_check"),
        "prebet_receipt_path": pa.get("receipt_path"), "prebet_audit_verdict": pa.get("verdict"),
        "n_legs": len(legs),
    }
    row.update(_rq().requote_log_fields(res))
    full = build_combo_fill_row(row, legs=legs, ticket_id=res["label"], placer=PLACER_NAME,
                                chosen_quote=res.get("chosen_quote"), order=order, fills=fills,
                                protected_picks=True)
    full.update(_rq().requote_log_fields(res))
    full["target_mult"] = res["target_multiple"]
    full["posted_mult"] = round(posted_multiplier(legs), 2)
    for k in ("rung_multiple_check", "actual_multiple_label", "under_target", "under_target_note", "stake_guard", "fill_attribution", "audit_override",
              "label_original", "label_adjusted", "relabeled", "near_duplicate", "bp95_diversify",
              "shared_exposure", "final_check_repairs", "gb228_ask_refresh", "model_gate_rebuild"):
        if res.get(k) is not None:
            full[k] = res.get(k)
    from scripts.leg_tags import tag_logged_row
    full = tag_logged_row(full)
    rb = Path(real_bets_dir) if real_bets_dir else (REPO_ROOT / "data" / "real_bets")
    rb.mkdir(parents=True, exist_ok=True)
    p = rb / ("%s_%s.json" % (slate_date, res["label"]))
    p.write_text(json.dumps(full, indent=1, default=str))
    written = append_combo_row(full, path=Path(combos_path) if combos_path else None,
                               ticket_id=res["label"], placer=PLACER_NAME)
    try:
        from research.telemetry.background import queue_placer_fill
        queue_placer_fill(full, legs, slate_date)
    except Exception:
        pass
    return {"real_bets_path": str(p), "combos_appended": bool(written)}


def _count_types(legs) -> dict:
    out: dict = {}
    for l in legs:
        k = "%s_%s" % (leg_kind(l), side_of(l))
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items()))

def v2_min_ask(args, cfg):
    """Inclusive v2 ask floor from the caller's price and probability floors."""
    floors = []
    price = getattr(args, "min_price", None)
    prob = getattr(args, "prob_floor", None)
    if price is not None:
        floors.append(float(price))
    if prob is not None and float(prob) > 0:
        floors.append(float(prob))
    return max(floors) if floors else float(cfg["min_ask"])


def _v2_tiebreak_context(legs):
    """Local role/minutes context for the v2 tie-break only. Never adds or gates out any leg."""
    ctx = {}
    from research.live_snipe import mandatory_model_gate as mg
    for l in legs:
        if not _v2().is_prop(l):
            continue
        c = {}
        try:
            lk = mg.prop_model_lookup(l)
            rec = (lk or {}).get("player_rec") or {}
            for k in ("projected_minutes", "pregame_starter", "starter", "role", "blowout_high",
                      "blowout_prob", "blowout_spread", "foul_risk", "foul_trouble", "foul_trouble_risk"):
                if rec.get(k) is not None:
                    c[k] = rec[k]
            if _v2()._sport(l) == "NHL":
                grp = mg.nhl_role(l.get("player") or str(l.get("title") or "").split(":")[0])
                if grp and grp not in mg.NHL_SOLID_GROUPS:
                    c["low_role"] = True
        except Exception:
            pass
        ctx[(l.get("ticker"), l.get("side"))] = c
    return ctx


def default_ticket_stake() -> float:
    try:
        from research.bankroll.stake_schedule import default_stake
        return float(default_stake())
    except Exception as exc:
        from datetime import datetime as _dt
        from zoneinfo import ZoneInfo as _ZI
        fb = 5.0 if _dt.now(_ZI("America/Los_Angeles")).date().isoformat() >= "2026-12-31" else 2.50
        print("stake schedule unavailable (%s); using $%.2f per ticket" % (type(exc).__name__, fb), file=sys.stderr)
        return fb


def _ncaaf_drops(legs):
    from research.live_snipe.ncaaf_admission import ncaaf_problem
    out = []
    for l in legs:
        why = ncaaf_problem(l)
        if why:
            out.append({"ticker": l.get("ticker"), "side": l.get("side"), "reasons": [why], "stage": "ncaaf_calibration"})
    return out


def _filter_ncaaf(legs, dropped=None):
    bad = _ncaaf_drops(legs)
    if not bad:
        return legs
    keys = {(d["ticker"], d["side"]) for d in bad}
    return [l for l in legs if (l.get("ticker"), l.get("side")) not in keys]


def canonical_prewarm_pool(specs) -> Optional[tuple]:
    """Use the matching full pool for the auto-generated prewarm rung files.

    Those files contain only primary candidates. The v2 pool builder still applies
    every gate and selects compatible alternatives. Custom rung files are unchanged.
    """
    if not specs:
        return None
    base = (REPO_ROOT / "data" / "prewarm_pool").resolve()
    try:
        full = base / "placer_compat_pool.json"
        doc = json.loads(full.read_text())
        generated = doc.get("generated_pt")
        if not generated or not isinstance(doc.get("legs"), list) or not doc["legs"]:
            return None
        tiers = []
        for spec in specs:
            k, path = spec.split("=", 1)
            tier = float(k.lower().rstrip("x"))
            if not tier.is_integer():
                return None
            rp = Path(path).resolve()
            if rp != base / ("rung_%dX.json" % int(tier)):
                return None
            rd = json.loads(rp.read_text())
            if rd.get("generated_pt") != generated:
                return None
            if tier not in tiers:
                tiers.append(tier)
        return str(full), ",".join(str(int(t)) for t in sorted(tiers))
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def sharp_blocked_indices(ticket: dict, audit: Mapping) -> set:
    """Indices of legs to remove when every audit block is a sharp disagreement."""
    if (not isinstance(audit, Mapping) or audit.get("verdict") != "BLOCK"
            or not audit.get("receipt_ok") or not audit.get("receipt_path")):
        return set()
    try:
        receipt = json.loads(Path(audit["receipt_path"]).read_text())
        blocks = receipt.get("blocks") or []
        legs = ticket.get("legs") or []
        if not blocks or len(blocks) != audit.get("n_blocks"):
            return set()
        out = set()
        for b in blocks:
            if not isinstance(b, Mapping) or b.get("check") != "sharp_disagreement_gt_7pp":
                return set()
            i = b.get("leg_index")
            if not isinstance(i, int) or isinstance(i, bool) or not 0 <= i < len(legs):
                return set()
            if legs[i].get("ticker") != b.get("ticker"):
                return set()
            out.add(i)
        return out
    except (OSError, ValueError, TypeError, AttributeError):
        return set()


def run(args, req=None) -> dict:
    if getattr(args, "stake", None) is None:
        args.stake = default_ticket_stake()
    t0 = time.monotonic()
    live = bool(args.live)
    if live and args.confirm_live != "PLACE":
        raise LiveGuardError("--live requires --confirm-live PLACE")
    budget = float(args.budget_s)
    transport = Transport(req or default_req(), allow_writes=live, deadline=t0 + budget)
    timing: dict = {}
    slate_date = args.slate_date or datetime.now(PT).date().isoformat()
    global V2_CFG
    V2_CFG = None
    if getattr(args, "leg_policy", "legacy") == "v2":
        import os
        V2_CFG = _v2().load_cfg(getattr(args, "leg_policy_cfg", None) or os.environ.get("LEG_POLICY_CFG"))
        if getattr(args, "prob_floor", None) and args.prob_floor > 0:
            V2_CFG["floor"] = args.prob_floor
            V2_CFG["fallback_floor"] = min(args.prob_floor, getattr(args, "prob_floor_fallback", V2_CFG["fallback_floor"]))
        V2_CFG["min_ask"] = v2_min_ask(args, V2_CFG)
        if getattr(args, "_explicit_floors", None):
            V2_CFG["_explicit_ticket_floor"] = float(getattr(args, "model_gate_floor", None) or 0.85)
        _tb = getattr(args, "no_high_tiebreak", None)
        if _tb is not None:
            V2_CFG["no_high_tiebreak"] = _tb == "on"
        V2_CFG["_tiebreak_require_gate"] = True
        V2_CFG["_model_gate_floor"] = float(getattr(args, "model_gate_floor", None) or 0.85)
        V2_CFG["_tiebreak_gate_floor"] = max(0.85, float(getattr(args, "model_gate_floor", None) or 0.90))

    rung_inputs: dict = {}
    pool: list = []
    widened_prewarm_pool = None
    if args.rungs and not args.pool and V2_CFG is not None:
        widened = canonical_prewarm_pool(args.rungs)
        if widened:
            args = argparse.Namespace(**vars(args))
            args.pool, args.ladder = widened
            args.rungs = None
            widened_prewarm_pool = args.pool
    if args.rungs:
        for spec in args.rungs:
            k, path = spec.split("=", 1)
            rung_inputs[float(k.lower().rstrip("x"))] = load_legs(path)
    if args.pool:
        pool = load_legs(args.pool)
    if not rung_inputs and not pool:
        raise SystemExit("need --pool or --rungs")
    tie_no_pool: list = []
    tie_no_inline: list = []
    if args.pool and not rung_inputs and V2_CFG is not None and _v2().no_high_tiebreak_enabled(V2_CFG):
        def _is_tie_no(l):
            return side_of(l) == "no" and "PROT" in series_of(l["ticker"]) and sport_of(l["ticker"]) in ("NBA", "NHL")
        tie_no_pool = [l for l in pool if _is_tie_no(l)]
        tie_no_inline = list(tie_no_pool)
        pool = [l for l in pool if not _is_tie_no(l)]
        doc = json.loads(Path(args.pool).read_text())
        if isinstance(doc, Mapping):
            for item in doc.get("no_high_tiebreak_legs") or []:
                if isinstance(item, Mapping) and item.get("ticker") and _is_tie_no(item):
                    tie_no_pool.append(dict(item))
    ladder = [float(x.lower().rstrip("x")) for x in str(args.ladder).split(",")]

    all_tickers = [l["ticker"] for l in pool + tie_no_pool] + [l["ticker"] for legs in rung_inputs.values() for l in legs]
    tf = time.monotonic()
    twins = {}
    if V2_CFG is not None:
        tw = [_v2().twin_ticker(t) for t in all_tickers if "PROT" in series_of(t)]
        twins, _ = fetch_markets(transport, tw, workers=args.workers)
        prior_use = _v2().prior_usage(args.real_bets_dir or (REPO_ROOT / "data" / "real_bets"), slate_date,
                                   ladder_label=getattr(args, "label", None))
        args.shared_leg_edge = 1.0  # no exemption: raw-model edge showed no reliable lift
    markets, fetch_errors = fetch_markets(transport, all_tickers, workers=args.workers)
    timing["fetch_s"] = round(time.monotonic() - tf, 3)

    rule_kw = dict(min_price=args.min_price, max_price=args.max_price, max_spread=args.max_spread,
                   date_token=args.date_token)
    tb = time.monotonic()
    pool_dropped: list = []

    from research.live_snipe import side_first_gate as sfg
    side_first_ctx = None
    side_first_on = V2_CFG is not None and sfg.enabled(V2_CFG)
    sf_arg = getattr(args, "side_first_gate", None)
    if V2_CFG is not None and sf_arg is not None:
        side_first_on = sf_arg == "on"
    if side_first_on:
        side_first_ctx = sfg.Context(REPO_ROOT, slate_date, markets={**twins, **markets}, fetch=transport if req is None else None)

    exposure_sink = []

    def _gb219_reprice(legs_in, floor_in):
        # GB-219 R1 (NCAAB YES totals -0.90 logit) + R4 (winner's-curse shrink when
        # model_p - ask > 5pp). Default ON; GB219_LIVE_RULES=0 disables. Re-checks floor and
        # model >= ask on the adjusted probability.
        try:
            from research.leg_veto import live_rules as _gb219
            k2, d2, sm = _gb219.apply_live_repricing(
                list(legs_in), floor=float(floor_in), label=str(getattr(args, "label", "") or ""))
            wave_report.setdefault("gb219_live_rules", []).append(sm)
            return k2, d2
        except Exception as _exc:
            wave_report.setdefault("gb219_live_rules_error", []).append(str(_exc))
            return legs_in, []

    def prep(legs, keep_alts=False, allow_tiebreak_no=False):
        # GB-219 R7 (default ON via research/leg_veto/live_rules_config.json): route unprotected
        # YES player props to their *PROT twin before refresh/standing rules. Never drops legs.
        try:
            from research.leg_veto import live_rules as _gb219
            legs, _r7 = _gb219.route_yes_props_to_prot(
                legs, markets, fetch=lambda ts: fetch_markets(transport, ts, workers=args.workers))
            wave_report.setdefault("gb219_prot_routing", []).append(_r7)
        except Exception as _exc:
            wave_report.setdefault("gb219_prot_routing_error", []).append(str(_exc))
        fresh = [refresh_leg(l, markets.get(l["ticker"])) for l in legs]
        kept, dropped = apply_standing_rules(
            fresh, **rule_kw, **({"allow_tiebreak_no": True} if allow_tiebreak_no else {}))
        if V2_CFG is not None:
            kept = _v2().enrich(kept, slate_date, REPO_ROOT)
            screen_twins = twins
            if allow_tiebreak_no:
                # These replacement candidates are NO on protected props: use the complementary twin price.
                screen_twins = {}
                for t, m in twins.items():
                    m2 = dict(m)
                    yb, ya = _v2()._f(m.get("yes_bid_dollars")), _v2()._f(m.get("yes_ask_dollars"))
                    if yb is not None and ya is not None and 0 < yb < ya < 1:
                        m2.update(yes_bid_dollars=str(round(1 - ya, 6)), yes_ask_dollars=str(round(1 - yb, 6)))
                    else:
                        m2.update(yes_bid_dollars="0", yes_ask_dollars="0")
                    screen_twins[t] = m2
            collect = _ordered_on() and keep_alts and 1000.0 in ladder and not rung_inputs
            if collect:
                V2_CFG["_exposure_sink"] = exposure_sink
            try:
                kept, vd = _v2().screen(kept, V2_CFG, slate_date, screen_twins, prior=prior_use)
            finally:
                if collect:
                    V2_CFG.pop("_exposure_sink", None)
            dropped = dropped + vd
            if side_first_ctx is not None:
                kept, side_dropped = side_first_ctx.filter(kept)
                dropped = dropped + side_dropped
            if keep_alts:
                # GB-198: v2 keeps alternate lines here, but the mandatory model gate still applies.
                from research.live_snipe.mandatory_model_gate import gate_legs
                _floor = getattr(args, "model_gate_floor", None) or 0.85
                _g = gate_legs(kept, floor=_floor, ticket=str(getattr(args, "label", "") or ""),
                               path=PLACER_NAME + ":v2", log=True, allow_trade_refresh=True)
                wave_report.setdefault("mandatory_model_gate", []).append(_g["summary"])
                gd = [{"ticker": r.get("ticker"), "side": r.get("side"), "reasons": r.get("reasons"),
                       "stage": "mandatory_model_gate"} for r in _g["rejected"]]
                kept = _filter_ncaaf(_g["kept"], dropped)
                kept, _gb_drop = _gb219_reprice(kept, _floor)
                return kept, dropped + gd + _ncaaf_drops(_g["kept"]) + _gb_drop
        kept, dd = dedupe_conflicts(kept)
        # GB-198: mandatory shared model gate. Every leg needs a fresh in-house model_p
        # >= floor and >= side_ask, plus prop minutes/role, injury and trade checks.
        from research.live_snipe.mandatory_model_gate import gate_legs
        _floor = getattr(args, "model_gate_floor", None) or 0.85
        _g = gate_legs(kept, floor=_floor, ticket=str(getattr(args, "label", "") or ""),
                       path=PLACER_NAME, log=True, allow_trade_refresh=True)
        kept = _g["kept"]
        gd = [{"ticker": r.get("ticker"), "side": r.get("side"), "reasons": r.get("reasons"),
               "stage": "mandatory_model_gate"} for r in _g["rejected"]]
        wave_report.setdefault("mandatory_model_gate", []).append(_g["summary"])
        _kept_f = _filter_ncaaf(kept)
        import os as _lv_os
        if getattr(args, "leg_veto_shadow", False) or _lv_os.environ.get("LEG_VETO_SHADOW") == "1":
            try:
                from research.leg_veto.veto_gate import evaluate_pool_shadow
                _lv = evaluate_pool_shadow(
                    _kept_f,
                    mode="blend",
                    floor=float(_floor),
                    label=str(getattr(args, "label", "") or ""),
                )
                wave_report.setdefault("leg_veto_shadow", []).append(_lv)
            except Exception as _exc:
                wave_report.setdefault("leg_veto_shadow_error", []).append(str(_exc))
        _kept_f, _gb_drop = _gb219_reprice(_kept_f, _floor)
        return _kept_f, dropped + dd + gd + _ncaaf_drops(kept) + _gb_drop

    shared_cap = None if args.shared_leg_cap is not None and args.shared_leg_cap <= 0 else args.shared_leg_cap
    phase_source = (pool + tie_no_inline if (pool or tie_no_inline) else
                    [l for legs in rung_inputs.values() for l in legs])
    live_games = args.live_games if args.live_games is not None else count_live_games(phase_source)
    late_slate = (args.late_slate == "on" or (args.late_slate == "auto" and live_games is not None
                                            and 1 <= live_games <= args.late_slate_max_games))
    caps = late_slate_leg_caps(ladder if not rung_inputs else sorted(rung_inputs)) if late_slate else None
    if caps and len(caps) > 1 and all(r in DEFAULT_LADDER for r in caps):
        # A standard tier keeps at least the capacity it has in the full daily ladder.
        full_caps = late_slate_leg_caps(DEFAULT_LADDER)
        caps = {r: max(c, full_caps[r]) for r, c in caps.items()}
    if V2_CFG is not None and V2_CFG.get("true_max_1000", False):
        tiers = sorted(rung_inputs) if rung_inputs else ladder
        if 1000.0 in tiers:
            # Kalshi's collection, not our late-slate maker cap, limits the top tier.
            if caps:
                caps = {r: c for r, c in caps.items() if r != 1000.0}
            V2_CFG["_true_max_strict"] = True
            if req is None:
                try:
                    st, body = transport("GET", "%s/multivariate_event_collections/%s" % (TRADE, COLLECTION))
                    coll = (body or {}).get("multivariate_contract") or {}
                    if st == 200 and coll:
                        mx = int(coll.get("size_max") or 0)
                        V2_CFG["_kalshi_size_max"] = mx
                        V2_CFG["_kalshi_event_limits"] = {
                            str(e["ticker"]): {"size_max": e.get("size_max"), "is_yes_only": bool(e.get("is_yes_only"))}
                            for e in coll.get("associated_events") or [] if e.get("ticker")}
                        if mx:
                            caps = dict(caps or {})
                            caps[1000.0] = mx
                except Exception as exc:
                    print("Kalshi collection limits unavailable; keeping one rung per market unit: %s" % type(exc).__name__,
                          file=sys.stderr)
    wave_report: dict = {"live_games": live_games, "live_games_source": (
        "--live-games" if args.live_games is not None else ("pool phase" if live_games is not None else "unknown")),
        "late_slate": late_slate, "late_slate_mode": args.late_slate}

    # BP-92: per-leg model probability floor (0.90, fallback 0.87) and tag cap (1.25x tag).
    rq = _rq()
    prob_floor = getattr(args, "prob_floor", None)
    prob_fallback = getattr(args, "prob_floor_fallback", rq.FALLBACK_PROB_FLOOR)
    tag_cap_ratio = getattr(args, "tag_cap_ratio", rq.DEFAULT_TAG_CAP_RATIO)
    if tag_cap_ratio is not None and tag_cap_ratio <= 0:
        tag_cap_ratio = None
    floor_info: dict = {}
    swap_pool: list = []

    def tier_buildable(tier):
        def ok(ls):
            if len(ls) < args.min_legs:
                return False
            pm = posted_multiplier(ls) if ls else 0.0
            return pm >= tier * rq.DEFAULT_TIER_BUILD_RATIO - 1e-9
        return ok

    def apply_floor(tier, legs):
        if prob_floor is None or prob_floor <= 0:
            return list(legs), [], {"prob_floor_used": None, "prob_floor_note": "prob floor disabled"}
        ch = rq.choose_prob_floor(legs, tier_buildable(tier), floor=prob_floor, fallback=prob_fallback)
        return ch["legs"], ch["dropped"], {k: ch[k] for k in ("prob_floor_used", "prob_floor_note")}

    if V2_CFG is not None and not rung_inputs:
        kept, pool_dropped = prep(pool, keep_alts=True)
        swap_pool = list(kept)
        if _v2().no_high_tiebreak_enabled(V2_CFG):
            tie_no = []
            if tie_no_pool:
                tie_no, tie_dropped = prep(tie_no_pool, keep_alts=True, allow_tiebreak_no=True)
                pool_dropped = pool_dropped + tie_dropped
                # Require a model reference: only a NO above the projected stat is a high threshold.
                tie_no = [l for l in tie_no if _v2()._f(l.get("model_mean")) is not None
                          and _v2()._prop_alt_shape(l, V2_CFG) == "NO_high"]
            V2_CFG["_tiebreak_extra"] = tie_no
            V2_CFG["_tiebreak_context"] = _v2_tiebreak_context(kept + tie_no)
        if _ordered_on():
            from research.live_snipe import ordered_ladder as ol
            V2_CFG["_ordered_strict"] = True
            V2_CFG["_ordered_side_first_off"] = not side_first_on
            import os
            bets = args.real_bets_dir or (None if os.environ.get("PYTEST_CURRENT_TEST")
                                         else REPO_ROOT / "data" / "real_bets")
            if bets:
                V2_CFG["_ladder_fill_curve"] = ol.recent_fill_curve(bets)
            if exposure_sink and 1000.0 in ladder:
                ex = list(exposure_sink)
                if side_first_ctx is not None:
                    ex, _ = side_first_ctx.filter(ex)
                from research.live_snipe.mandatory_model_gate import gate_legs
                eg = gate_legs(ex, floor=getattr(args, "model_gate_floor", None) or 0.85,
                               ticket=str(getattr(args, "label", "") or ""),
                               path=PLACER_NAME + ":top_exposure", log=True, allow_trade_refresh=False)
                ex = _filter_ncaaf(eg["kept"])
                ex = [l for l in ex if not _v2().tighter_no_ceiling(l, prior_use)]
                V2_CFG["_top_exposure_extra"] = ex
        built, floor_info = _v2().build_ladder(kept, ladder, V2_CFG, shared_cap=shared_cap, leg_caps=caps)
        if _ordered_on() and shared_cap:
            # BP-95 / H33: the ordered ladder builds nested prefixes and ignores shared_cap.
            # Enforce the wave cap here: a leg on at most 2 rungs unless model_p - side_ask >= 5pp.
            from scripts import bp95_wave_guards as _g95
            built, _h33 = _g95.h33_enforce(built, cap=min(int(shared_cap), _g95.H33_SHARED_LEG_CAP),
                                          edge=_g95.H33_EDGE_EXEMPT, min_legs=args.min_legs)
            wave_report["h33_shared_leg_cap"] = _h33
            for _t, _d in built.items():
                floor_info.setdefault(_t, {})["h33_legs_after"] = len(_d)
        if shared_cap:  # swaps and rebuilds may not reuse legs already at the shared cap
            use = {}
            for ls in built.values():
                for l in ls:
                    use[_v2().unit(l)] = use.get(_v2().unit(l), 0) + 1
            swap_pool = [l for l in kept if use.get(_v2().unit(l), 0) < shared_cap]
        wave_no = {(l["ticker"], "no"): 1 for ls in built.values() for l in ls if l.get("side") == "no"}
        swap_pool = [l for l in swap_pool if not _v2().tighter_no_ceiling(l, wave_no)]
        if V2_CFG.get("no_reuse_once"):
            taken = {(l["ticker"], l["side"]) for ls in built.values() for l in ls}
            swap_pool = [l for l in swap_pool if not (l["side"] == "no" and (l["ticker"], "no") in taken)]
        wave_report.update(leg_policy="v2", per_rung={_rung_label(k): v for k, v in floor_info.items()})
        prepped = {r: (legs, []) for r, legs in built.items()}
    elif not rung_inputs:
        kept, pool_dropped = prep(pool)
        swap_pool = list(kept)
        if prob_floor is not None and prob_floor > 0 and rq.pool_has_model_p(kept):
            built = {}
            per = {}
            for tier in sorted(ladder):
                tl, fd, fi = apply_floor(tier, kept)
                b, rep1 = build_wave(tl, [tier], min_legs=args.min_legs,
                                     leg_caps=({tier: caps[tier]} if caps and tier in caps else None),
                                     shared_cap=None, shared_edge=args.shared_leg_edge,
                                     tag_cap_ratio=tag_cap_ratio)
                built[tier] = b[tier]
                floor_info[tier] = dict(fi, prob_floor_dropped=len(fd))
                per[_rung_label(tier)] = rep1["per_rung"].get(_rung_label(tier))
            if shared_cap is not None:
                built, sd = enforce_shared_leg_cap(built, shared_cap=shared_cap,
                                                   shared_edge=args.shared_leg_edge)
                for tier in built:
                    if sd.get(tier):
                        floor_info[tier]["shared_cap_dropped"] = len(sd[tier])
            rep = {"shared_leg_cap": shared_cap, "per_rung": per, "per_tier_prob_floor": True}
        else:
            built, rep = build_wave(kept, ladder, min_legs=args.min_legs, leg_caps=caps,
                                    shared_cap=shared_cap, shared_edge=args.shared_leg_edge,
                                    tag_cap_ratio=tag_cap_ratio)
            for tier in built:
                floor_info[tier] = {"prob_floor_used": None,
                                    "prob_floor_note": ("prob floor disabled" if not prob_floor or prob_floor <= 0
                                                       else "model_p_unavailable: no leg carries model_p; floor not applied")}
        wave_report.update(rep)
        prepped = {r: (legs, []) for r, legs in built.items()}
    else:
        prepped = {r: prep(legs) for r, legs in rung_inputs.items()}
        swap_pool = []
        seen_sw = set()
        for r_, (legs_, _) in prepped.items():
            for l in legs_:
                if leg_key(l) not in seen_sw:
                    seen_sw.add(leg_key(l))
                    swap_pool.append(l)
        any_mp = rq.pool_has_model_p(swap_pool)
        for tier in list(prepped):
            legs_, dropped_ = prepped[tier]
            if prob_floor is not None and prob_floor > 0 and any_mp:
                legs_, fd, fi = apply_floor(tier, legs_)
                prepped[tier] = (legs_, dropped_ + fd)
                floor_info[tier] = dict(fi, prob_floor_dropped=len(fd))
            else:
                floor_info[tier] = {"prob_floor_used": None,
                                    "prob_floor_note": ("prob floor disabled" if not prob_floor or prob_floor <= 0
                                                       else "model_p_unavailable: no leg carries model_p; floor not applied")}
        if caps:
            for r in list(prepped):
                legs, dropped = prepped[r]
                legs, cd = apply_leg_cap(legs, caps.get(r))
                prepped[r] = (legs, dropped + cd)
        if tag_cap_ratio:
            for r in list(prepped):
                legs, dropped = prepped[r]
                legs, td, tinfo = rq.cap_legs_to_tag(legs, r, ratio=tag_cap_ratio, min_legs=args.min_legs)
                prepped[r] = (legs, dropped + td)
                floor_info.setdefault(r, {})["tag_cap"] = tinfo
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
    if widened_prewarm_pool:
        wave_report["widened_prewarm_pool"] = widened_prewarm_pool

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
        fi = floor_info.get(rung) or {}
        res["model_gate_floor"] = float(getattr(args, "model_gate_floor", None) or 0.85)
        res["side_first_gate"] = bool(side_first_on)
        res["prob_floor_used"] = fi.get("prob_floor_used")
        res["prob_floor_note"] = fi.get("prob_floor_note")
        pm_now = posted_multiplier(legs) if legs else None
        res["tag_cap"] = fi.get("tag_cap") or {
            "tag": rung, "tag_cap_ratio": tag_cap_ratio,
            "cap": round(rung * tag_cap_ratio, 2) if tag_cap_ratio else None,
            "posted_after": round(pm_now, 2) if pm_now is not None else None}
        ticket = {"ticket_id": label, "venue": "kalshi", "slate_date": slate_date,
                  "protected_picks": True, "stake": args.stake, "target_multiple": rung,
                  "legs": [dict(l) for l in legs]}
        res["prebet_audit"] = {"skipped": True} if args.skip_audit else run_prebet_audit(
            ticket, live=live, receipt_dir=receipt_dir)
        # One leg that disagrees with sharp prices should not discard the whole ticket.
        # Remove only those legs and require a fresh audit of the remaining ticket.
        sharp_removed = []
        if V2_CFG is not None and not args.skip_audit:
            for _ in range(3):
                bad_idx = sharp_blocked_indices(ticket, res["prebet_audit"])
                if not bad_idx or len(legs) - len(bad_idx) < max(2, args.min_legs):
                    break
                previous_audit = res["prebet_audit"]
                sharp_removed.extend(legs[i] for i in sorted(bad_idx))
                dropped = list(dropped) + [
                    {"ticker": legs[i].get("ticker"), "side": legs[i].get("side"),
                     "reasons": ["sharp_disagreement_gt_7pp"], "stage": "prebet_audit"}
                    for i in sorted(bad_idx)]
                legs = [l for i, l in enumerate(legs) if i not in bad_idx]
                ticket = dict(ticket, legs=[dict(l) for l in legs])
                res["prebet_audit"] = run_prebet_audit(ticket, live=live, receipt_dir=receipt_dir)
                res.setdefault("prebet_audit_before_trim", previous_audit)
            if sharp_removed:
                pm_now = posted_multiplier(legs)
                res.update(legs=legs, dropped=dropped, n_legs=len(legs),
                           posted_mult=round(pm_now, 2),
                           yes_legs=sum(side_of(l) == "yes" for l in legs),
                           no_legs=sum(side_of(l) == "no" for l in legs),
                           prot_yes_legs=sum(side_of(l) == "yes" and "PROT" in series_of(l["ticker"]) for l in legs),
                           leg_types=_count_types(legs))
                res["tag_cap"] = dict(res["tag_cap"], posted_after=pm_now)
                fi = dict(fi, est_win_p=None, est_fill_mult=None, target_met=False)
        if V2_CFG is not None:
            res["leg_policy"] = {"version": V2_CFG["version"], **{k: fi.get(k) for k in ("est_win_p", "est_fill_mult", "target_met")}}
            if fi.get("no_high_tiebreak_changes"):
                res["leg_policy"]["no_high_tiebreak_changes"] = fi["no_high_tiebreak_changes"]
        if len(legs) < args.min_legs:
            res["decision"] = "skip_too_few_legs (%d < %d)" % (len(legs), args.min_legs)
        elif V2_CFG is not None and not (
                _v2().true_max_combo_ok(legs, V2_CFG)
                if (float(rung) == 1000.0 and V2_CFG.get("true_max_1000", False)) or _ordered_on()
                else _v2().combo_ok(legs, V2_CFG)):
            res["decision"] = "skip_leg_policy_combo"
        elif V2_CFG is not None and (pm_now or 0) < rung * (V2_CFG.get("min_build_ratio") or 0):
            res["decision"] = "skip_tier_not_buildable (%.1fx posted)" % pm_now
        elif res["prebet_audit"].get("standing_rules") == "BLOCK":
            res["decision"] = "refuse_standing_rules_audit_block"
        elif not live:
            res["decision"] = "dry_run_ready"
        else:
            res["decision"] = "pending_live"
        # BUG-32: record target vs posted honestly on every rung (dry-run and live).
        res["target_mult"] = rung
        res["requested_stake"] = args.stake
        res["rung_multiple_check"] = rung_multiple_check(
            rung, posted_multiplier(legs) if legs else None)
        label_rung_multiple(res, res["rung_multiple_check"])
        results.append(res)
    timing["audit_s"] = round(time.monotonic() - ta, 3)

    ordered = _ordered_on() and not rung_inputs
    ordered_pool = []
    if ordered:
        from research.live_snipe import ordered_ladder as ol
        ordered_pool = list(kept) + list(V2_CFG.get("_tiebreak_extra") or [])
        ordered_top_pool = ordered_pool + list(V2_CFG.get("_top_exposure_extra") or [])
        # Never reintroduce a leg removed by the pre-bet sharp-price audit.
        sharp_bad = set()
        for r in results:
            for d in r.get("dropped") or []:
                if isinstance(d, Mapping) and "sharp_disagreement_gt_7pp" in (d.get("reasons") or []):
                    sharp_bad.add((d.get("ticker"), d.get("side")))

        import os
        _lp = args.combos_path
        if not _lp and not os.environ.get("PYTEST_CURRENT_TEST"):
            _lp = REPO_ROOT / "data" / "real_kalshi_combos.jsonl"
        try:
            _initial_ledger = load_same_day_combos(_lp, slate_date) if _lp else {"leg_sets": {}}
        except Exception:
            _initial_ledger = {"leg_sets": {}}

        def _pool_for(r):
            src = ordered_top_pool if float(r["target_multiple"]) == 1000.0 else ordered_pool
            return [l for l in src if (l.get("ticker"), l.get("side")) not in sharp_bad]

        # Restore legs removed only by a lower-tier-independent audit trim: refill the top
        # tier with any still-qualifying compatible leg before auditing the replacement.
        for r in results:
            r["_ordered_ticket"] = True
        priority = sorted(results, key=lambda r: (float(r["target_multiple"]) != 1000.0,
                                                 -float(r["target_multiple"])))
        reserved = {}
        for r in priority:
            legs = list(r.get("legs") or [])
            if len(legs) < max(2, args.min_legs):
                continue
            top = float(r["target_multiple"]) == 1000.0
            pool_r = _pool_for(r)
            original = list(legs)

            def _taken(x, reserved=reserved):
                k = combo_leg_set(x)
                return k in _initial_ledger["leg_sets"] or k in reserved

            # If the top tier lost legs during auditing, try to fill those places back.
            if top:
                changed = True
                while changed:
                    changed = False
                    mx = int(V2_CFG.get("_kalshi_size_max") or 0)
                    for l in ol.eligible(pool_r, V2_CFG):
                        if mx and len(legs) >= mx:
                            break
                        if _v2()._true_max_compatible(legs, l, V2_CFG):
                            legs.append(dict(l))
                            changed = True

            duplicate = _taken(legs)
            if duplicate:
                def _forbidden_good(x):
                    # An alternative must pass a fresh audit and the mandatory model gate.
                    if _taken(x):
                        return True
                    return False

                replacement = None
                tried = 0
                for x in ol.alternatives(legs, pool_r, V2_CFG, top=top, min_legs=args.min_legs):
                    if _forbidden_good(x):
                        continue
                    tried += 1
                    from research.live_snipe.mandatory_model_gate import gate_legs
                    g = gate_legs(x, floor=float(r.get("model_gate_floor") or .85),
                                  ticket=str(r["label"]), path=PLACER_NAME + ":distinct_build",
                                  log=False, allow_trade_refresh=False)
                    if not g["rejected"]:
                        au = {"skipped": True} if args.skip_audit else run_prebet_audit(
                            {"ticket_id": r["label"], "venue": "kalshi", "slate_date": slate_date,
                             "protected_picks": True, "stake": args.stake,
                             "target_multiple": r["target_multiple"], "legs": [dict(l) for l in x]},
                            live=live, receipt_dir=receipt_dir)
                        if au.get("standing_rules") != "BLOCK" and (args.skip_audit or not audit_refusal_verdict(au)
                                                                  or audit_override_reason(args)):
                            replacement = (x, au)
                            break
                    if tried >= 8:
                        break
                if replacement is not None:
                    k = combo_leg_set(legs)
                    _by = _initial_ledger["leg_sets"].get(k) or reserved.get(k)
                    legs = replacement[0]
                    r["prebet_audit"] = replacement[1]
                    r["distinct_alternative"] = {"stage": "build", "duplicate_of": _by,
                                                 "previous_legs": len(original), "legs": len(legs)}
                elif top and len(legs) != len(original):
                    pass
            if combo_leg_set(legs) != combo_leg_set(original):
                if not r.get("distinct_alternative"):
                    r["prebet_audit"] = {"skipped": True} if args.skip_audit else run_prebet_audit(
                        {"ticket_id": r["label"], "venue": "kalshi", "slate_date": slate_date,
                         "protected_picks": True, "stake": args.stake,
                         "target_multiple": r["target_multiple"], "legs": [dict(l) for l in legs]},
                        live=live, receipt_dir=receipt_dir)
                old_dec = r.get("decision")
                if r["prebet_audit"].get("standing_rules") == "BLOCK" or (
                        not args.skip_audit and audit_refusal_verdict(r["prebet_audit"])):
                    # Keep the previously audited ticket if the replacement audit fails.
                    # A duplicate remains protected by the live duplicate guard.
                    if old_dec in ("dry_run_ready", "pending_live"):
                        legs = original
                        # Re-audit original below only if needed.
                if combo_leg_set(legs) != combo_leg_set(original):
                    _set_rung_legs(r, legs)
                else:
                    r["prebet_audit"] = run_prebet_audit(
                        {"ticket_id": r["label"], "venue": "kalshi", "slate_date": slate_date,
                         "protected_picks": True, "stake": args.stake,
                         "target_multiple": r["target_multiple"], "legs": [dict(l) for l in original]},
                        live=live, receipt_dir=receipt_dir)
                pm = posted_multiplier(r["legs"])
                r["rung_multiple_check"] = rung_multiple_check(r["target_multiple"], pm)
                r.pop("under_target", None)
                r.pop("under_target_note", None)
                label_rung_multiple(r, r["rung_multiple_check"])
            reserved[combo_leg_set(r["legs"])] = r["label"]
            est = ol.estimate(r["legs"], V2_CFG)
            r["estimated_fill_mult"] = round(est, 2)
            r["estimated_payout"] = round(est * float(args.stake), 2)

        # Refresh estimates for tickets with fewer than two legs is unnecessary.
        wave_report["ordered_ladder"] = {
            "enabled": True,
            "top_tier_uncapped": True,
            "fill_curve": V2_CFG.get("_ladder_fill_curve") or ol.DEFAULT_FILL_CURVE,
            "estimate_basis": "recent observed fill/posted ratios; live assignment uses actual RFQ quotes",
        }
    timing["audit_s"] = round(time.monotonic() - ta, 3)

    if live:
        tp = time.monotonic()
        todo = [r for r in results if r["decision"] == "pending_live"]
        # BUG-32: in live mode a pre-bet audit verdict of BLOCK or UNVERIFIED refuses the
        # rung by default (--enforce-audit-pass is kept for backward compatibility and is
        # now implied). Only the explicit --allow-audit-block "<reason>" override lets such
        # a rung through, and the override is logged loudly.
        override_reason = audit_override_reason(args)
        if getattr(args, "allow_audit_block", None) is not None and not override_reason:
            raise LiveGuardError("--allow-audit-block requires a non-empty reason string")
        for r in todo:
            bad = audit_refusal_verdict(r.get("prebet_audit"))
            if not bad:
                continue
            if override_reason:
                r["audit_override"] = {"verdict": bad, "reason": override_reason,
                                       "flag": "--allow-audit-block"}
                print("!!! BUG-32 AUDIT OVERRIDE: %s audit verdict %s allowed through by "
                      "--allow-audit-block, reason: %s" % (r["label"], bad, override_reason),
                      file=sys.stderr)
            else:
                r["decision"] = "refuse_audit_%s" % bad.lower()
                r["refusal_reason"] = "prebet_audit verdict %s refused by default in live mode" % bad
                print("BUG-32: %s refused: pre-bet audit verdict %s (blocks: %s)" % (
                    r["label"], bad, (r.get("prebet_audit") or {}).get("block_checks")), file=sys.stderr)
        todo = [r for r in todo if r["decision"] == "pending_live"]

        # Fill at the best available quote; label rungs below their target with the actual multiple.
        for r in todo:
            chk = rung_multiple_check(r["target_multiple"],
                                      posted_multiplier(r["legs"]) if r.get("legs") else None)
            r["rung_multiple_check"] = chk
            label_rung_multiple(r, chk)
            if chk["far_below_target"]:
                print("GB-214: %s continues at best available quote: %s" % (
                    r["label"], r["actual_multiple_label"]), file=sys.stderr)

        # BUG-32: cross-rung duplicate guard (this run/wave + open same-day ledger rows, read-only).
        import os
        ledger_path = args.combos_path
        if not ledger_path and not os.environ.get("PYTEST_CURRENT_TEST"):
            ledger_path = REPO_ROOT / "data" / "real_kalshi_combos.jsonl"
        try:
            ledger = load_same_day_combos(ledger_path, slate_date) if ledger_path else None
        except Exception as exc:
            ledger = None
            print("BUG-32: could not read combos ledger for duplicate check: %s: %s" % (
                type(exc).__name__, exc), file=sys.stderr)
        registry = ComboRegistry(ledger)
        wave_report["duplicate_guard"] = {
            "ledger_path": str(ledger_path) if ledger_path else None,
            "ledger_open_same_day_rows": (ledger or {}).get("rows", 0)}

        def _delete_rfq_quietly(r):
            if r.get("rfq_id"):
                try:
                    _rq().delete_rfq(transport, r["rfq_id"])
                except Exception:
                    pass

        def _refuse_duplicate(r, dup, stage):
            r["decision"] = "refuse_duplicate_combo (%s %s already bought by %s)" % (
                dup.get("match"), dup.get("market_ticker") or "", dup.get("ticket"))
            r["duplicate_combo"] = dict(dup, stage=stage)
            print("BUG-32: %s refused: duplicate combo %s" % (r["label"], r["duplicate_combo"]),
                  file=sys.stderr)
            _delete_rfq_quietly(r)
            registry.release(r["label"])

        requote_on = not getattr(args, "no_requote", False)
        rq_kw = dict(stake=args.stake, quote_wait_s=args.quote_wait_s, requote=requote_on,
                     requote_rounds=getattr(args, "requote_rounds", 3),
                     requote_time_cap_s=getattr(args, "requote_time_cap_s", 60.0),
                     early_accept_fill_fair=getattr(args, "requote_early_accept", 0.85),
                     swap_candidates=swap_pool, rule_kw=rule_kw,
                     shorten_check=not getattr(args, "no_shorten_check", False),
                     shorten_drop_legs=getattr(args, "shorten_drop_legs", None),
                     shorten_payout_tolerance=getattr(args, "shorten_payout_tolerance", 0.10),
                     min_legs=args.min_legs, min_fill_ratio=getattr(args, "min_fill_ratio", 0.0))
        _rq().validate_shorten_config(rq_kw["shorten_drop_legs"], rq_kw["shorten_payout_tolerance"])
        inversion_on = not getattr(args, "no_inversion_guard", False)

        def _refresh_shorten_ledger():
            if ledger_path:
                fresh = load_same_day_combos(ledger_path, slate_date)
                with registry.lock:
                    for k in ("tickers", "leg_sets"):
                        for kk, vv in fresh[k].items():
                            registry.ledger[k].setdefault(kk, vv)

        def _ordered_validate(r, legs, stage):
            if len(legs) < max(2, args.min_legs) or not ol.combo_ok(legs, V2_CFG):
                return None
            if any(ol.problem(l, V2_CFG, float(V2_CFG.get("floor") or .85)) for l in legs):
                return None
            for l in legs:
                problems = standing_rule_problems(l, **rule_kw)
                if problems and _protected_player_no(l):
                    problems = standing_rule_problems(l, **dict(rule_kw, allow_tiebreak_no=True))
                if problems:
                    return None
            from research.live_snipe.mandatory_model_gate import gate_legs
            g = gate_legs(legs, floor=float(r.get("model_gate_floor") or .85),
                          ticket=str(r.get("label") or ""), path=PLACER_NAME + ":" + stage,
                          log=False, allow_trade_refresh=False, live_routing=True)
            if g["rejected"]:
                return None
            au = run_prebet_audit(
                {"ticket_id": r["label"], "venue": "kalshi", "slate_date": slate_date,
                 "protected_picks": True, "stake": args.stake, "target_multiple": r["target_multiple"],
                 "legs": [dict(l) for l in legs]},
                live=True, receipt_dir=receipt_dir)
            if au.get("standing_rules") == "BLOCK":
                return None
            bad = audit_refusal_verdict(au)
            if bad:
                # An override must never hide a sharp-price disagreement on a replacement.
                if "sharp_disagreement_gt_7pp" in (au.get("block_checks") or []):
                    return None
                if bad != "BLOCK" and bad != "UNVERIFIED":
                    return None
                if not r.get("audit_override"):
                    return None
            return au

        def _ordered_quote_candidate(r, legs, stage, quick=True):
            """Quote a replacement without accepting it. Returns a quoted candidate or None."""
            if r.get("_accept_attempted") or r.get("placed"):
                return None
            if _ordered_taken(r, legs):
                return None
            au = _ordered_validate(r, legs, stage)
            if au is None:
                return None
            label = r["label"]
            # Quote under the same label only after releasing no active claims: use a
            # separate temporary label is unsafe for receipts, so check collisions first.
            # Registering the candidate below is allowed only if this rung does not lose
            # its current claims.
            cand = {k: v for k, v in r.items()
                    if k not in _SHORTEN_FIELDS and k not in
                    ("_shorten_fallback", "_shorten_claims", "duplicate_combo", "refusal_reason",
                     "legs", "_quoted", "_accept_attempted", "mandatory_model_gate_rejected")}
            cand.update(label=label, decision="pending_live", prebet_audit=au)
            _set_rung_legs(cand, legs)
            cand["_combo_registry"] = registry
            cand["_shorten_refresh_ledger"] = _refresh_shorten_ledger
            cand["_shorten_slate_date"] = slate_date
            cand["_shorten_receipt_dir"] = receipt_dir
            dup = registry.check_legs(label, legs)
            if dup:
                return None
            kw = dict(rq_kw)
            if quick:
                kw.update(requote=False, shorten_check=False)
            try:
                quote_rung_live(transport, cand, **kw)
            except Exception:
                if cand.get("rfq_id"):
                    _delete_rfq_quietly(cand)
                _discard_shorten_fallback(transport, cand)
                _ordered_release_except_current(r, cand)
                raise
            dup = None
            if cand.get("_quoted"):
                dup = registry.check_legs(label, cand.get("legs") or [])
                if not dup:
                    dup = registry.check_ticker(label, cand.get("market_ticker"))
            if not cand.get("_quoted") or dup:
                _delete_rfq_quietly(cand)
                _discard_shorten_fallback(transport, cand)
                _ordered_release_except_current(r, cand)
                return None
            return cand

        def _ordered_release_except_current(r, cand=None):
            label = r["label"]
            active_legs = {combo_leg_set(r.get("legs") or [])}
            active_mt = {str(r.get("market_ticker") or "")}
            fb = (r.get("_shorten_fallback") or {}).get("fields") or {}
            if fb:
                active_legs.add(combo_leg_set(fb.get("legs") or []))
                active_mt.add(str(fb.get("market_ticker") or ""))
            if not r.get("_quoted"):
                active_legs.clear()
                active_mt.clear()
            if cand is not None and cand is not r:
                ck = combo_leg_set(cand.get("legs") or [])
                cm = str(cand.get("market_ticker") or "")
                with registry.lock:
                    if ck not in active_legs and registry.claimed_legs.get(ck) == label:
                        del registry.claimed_legs[ck]
                    if cm and cm not in active_mt and registry.claimed_mt.get(cm) == label:
                        del registry.claimed_mt[cm]
            else:
                registry.release(label)
                if r.get("_quoted"):
                    registry.check_legs(label, r.get("legs") or [])
                    if r.get("market_ticker"):
                        registry.check_ticker(label, r.get("market_ticker"))

        def _ordered_taken(r, legs):
            k = combo_leg_set(legs)
            label = r["label"]
            with registry.lock:
                if k in registry.ledger["leg_sets"]:
                    return True
                for store in (registry.bought_legs, registry.claimed_legs):
                    other = store.get(k)
                    if other and other != label:
                        return True
            return False

        def _ordered_adopt(r, cand):
            old = dict(r)
            _discard_shorten_fallback(transport, old)
            if old.get("rfq_id") and old.get("rfq_id") != cand.get("rfq_id"):
                _delete_rfq_quietly(old)
            for k in _SHORTEN_FIELDS:
                r.pop(k, None)
            r.pop("_shorten_fallback", None)
            r.pop("duplicate_combo", None)
            r.pop("refusal_reason", None)
            r.pop("mandatory_model_gate_rejected", None)
            r.update(cand)
            registry.release(r["label"])
            registry.check_legs(r["label"], r["legs"])
            if r.get("market_ticker"):
                registry.check_ticker(r["label"], r["market_ticker"])

        def _ordered_duplicate_alternative(r, dup, stage):
            top = float(r["target_multiple"]) == 1000.0
            original = [dict(l) for l in r.get("legs") or []]
            attempts = 0
            try:
                for x in ol.alternatives(original, _pool_for(r), V2_CFG, top=top, min_legs=args.min_legs):
                    if _ordered_taken(r, x):
                        continue
                    attempts += 1
                    cand = _ordered_quote_candidate(r, x, "distinct_" + stage)
                    if cand is not None:
                        # The original duplicate RFQ, if any, must be closed.
                        _ordered_adopt(r, cand)
                        r["distinct_alternative"] = {
                            "stage": stage, "duplicate_of": dup.get("ticket"),
                            "previous_legs": len(original), "legs": len(r["legs"])}
                        return True
                    if attempts >= 4:
                        break
            except BudgetExceeded as exc:
                r["decision"] = "budget_exceeded: %s" % exc
                return False
            except Exception as exc:
                r["distinct_alternative_error"] = "%s: %s" % (type(exc).__name__, exc)
            _refuse_duplicate(r, dup, stage)
            return False

        def quote_one(r):
            if not ordered:
                return _quote_one_base(r)
            try:
                dup = registry.check_legs(r["label"], r.get("legs") or [])
                if dup:
                    _ordered_duplicate_alternative(r, dup, "pre_quote_leg_set")
                    return r
                # Avoid printing a refusal: the wrapper handles the duplicate itself.
                _quote_one_base(r)
                if str(r.get("decision") or "").startswith("refuse_duplicate_combo"):
                    dup = dict(r.get("duplicate_combo") or {})
                    _ordered_duplicate_alternative(r, dup, dup.get("stage") or "post_quote")
            except BudgetExceeded as exc:
                r["decision"] = "budget_exceeded: %s" % exc
            except Exception as exc:
                r["decision"] = "error: %s: %s" % (type(exc).__name__, exc)
            return r

        def _quote_one_base(r):
            try:
                dup = registry.check_legs(r["label"], r.get("legs") or [])
                if dup:
                    _refuse_duplicate(r, dup, "pre_quote_leg_set")
                    return r
                r["_combo_registry"] = registry
                r["_shorten_refresh_ledger"] = _refresh_shorten_ledger
                r["_shorten_slate_date"] = slate_date
                r["_shorten_receipt_dir"] = receipt_dir
                quote_rung_live(transport, r, **rq_kw)
                if r.get("decision") in ("quoted",) or r.get("_quoted"):
                    dup = registry.check_legs(r["label"], r.get("legs") or [])
                    if not dup:
                        dup = registry.check_ticker(r["label"], r.get("market_ticker"))
                    if dup and r.get("_shorten_fallback"):
                        _restore_full_rung(transport, r, "duplicate_combo: %s" % dup)
                        dup = registry.check_legs(r["label"], r.get("legs") or [])
                        if not dup:
                            dup = registry.check_ticker(r["label"], r.get("market_ticker"))
                    if dup:
                        _refuse_duplicate(r, dup, "post_quote")
                        return r
                else:
                    registry.release(r["label"])
            except BudgetExceeded as exc:
                r["decision"] = "budget_exceeded: %s" % exc
            except Exception as exc:
                r["decision"] = "error: %s: %s" % (type(exc).__name__, exc)
            return r

        def _ordered_repair_model(r, rejected):
            """Drop only legs that failed the final gate and request a fresh quote."""
            if r.get("_accept_attempted") or r.get("placed"):
                return False
            bad = set()
            for x in rejected or []:
                side = x.get("side")
                for l in r.get("legs") or []:
                    if l.get("ticker") == x.get("ticker") and (side is None or side_of(l) == str(side).lower()):
                        bad.add((l.get("ticker"), side_of(l)))
            if not bad:
                return False
            remaining = [dict(l) for l in r["legs"] if (l.get("ticker"), side_of(l)) not in bad]
            # Do not reuse a failed leg in any later alternative of this run.
            for l in r["legs"]:
                if (l.get("ticker"), side_of(l)) in bad:
                    sharp_bad.add((l.get("ticker"), l.get("side")))
            top = float(r["target_multiple"]) == 1000.0
            filled = list(remaining)
            pool_r = sorted(ol.eligible(_pool_for(r), V2_CFG),
                            key=lambda l: ol.rank(l, V2_CFG))
            mx = int(V2_CFG.get("_kalshi_size_max") or 0)
            for l in pool_r:
                if (l.get("ticker"), side_of(l)) in bad:
                    continue
                if not top and len(filled) >= len(r["legs"]):
                    break
                if mx and len(filled) >= mx:
                    break
                if _v2()._true_max_compatible(filled, l, V2_CFG):
                    filled.append(dict(l))
            candidates = [filled]
            if combo_leg_set(remaining) != combo_leg_set(filled):
                candidates.append(remaining)
            for x in candidates:
                if len(x) < max(2, args.min_legs):
                    continue
                cand = _ordered_quote_candidate(r, x, "repair_model_gate")
                if cand is not None:
                    _ordered_adopt(r, cand)
                    r["model_gate_rebuild"] = {
                        "removed": [{"ticker": x0.get("ticker"), "side": x0.get("side"),
                                     "reasons": x0.get("reasons")} for x0 in rejected],
                        "legs": len(r["legs"]), "quote_multiple": r.get("quote_multiple")}
                    return True
            return False


        # ---------------- BP-95 wave guards ----------------
        from scripts import bp95_wave_guards as g95
        bp95_accepted: list = []   # rungs of this wave that were accepted, low -> high
        bp95_report: dict = {"near_duplicates": [], "diversify": [], "labels": [], "skipped": [],
                             "near_dup_overlap": g95.NEAR_DUP_OVERLAP,
                             "h33_cap": g95.H33_SHARED_LEG_CAP, "h33_edge_exemption": g95.H33_EDGE_EXEMPT}
        wave_report["bp95"] = bp95_report

        def _bp95_allin(x):
            q = x.get("chosen_quote") or {}
            try:
                am = _rq().quote_allin_mult(q, args.stake) if q else None
            except Exception:
                am = None
            if am is None:
                am = x.get("quote_multiple")
            return am

        def _bp95_prev(r):
            t = float(r["target_multiple"])
            lower = [a for a in bp95_accepted if float(a["target"]) < t]
            return lower[-1] if lower else None

        def _bp95_quote_alt(r, legs, stage):
            """Quote an alternative leg set without accepting. Returns candidate or None."""
            legs = [dict(l) for l in legs]
            if len(legs) < max(2, args.min_legs):
                return None
            if ordered:
                return _ordered_quote_candidate(r, legs, stage)
            if _ordered_taken(r, legs):
                return None
            kept_, dropped_ = dedupe_conflicts(legs)
            if dropped_ or len(kept_) != len(legs):
                return None
            au = {"skipped": True} if args.skip_audit else run_prebet_audit(
                {"ticket_id": r["label"], "venue": "kalshi", "slate_date": slate_date,
                 "protected_picks": True, "stake": args.stake,
                 "target_multiple": r["target_multiple"], "legs": legs},
                live=True, receipt_dir=receipt_dir)
            if au.get("standing_rules") == "BLOCK" or (not args.skip_audit and audit_refusal_verdict(au)
                                                     and not r.get("audit_override")):
                return None
            from research.live_snipe.mandatory_model_gate import gate_legs
            g = gate_legs(legs, floor=float(r.get("model_gate_floor") or .85), ticket=str(r["label"]),
                          path=PLACER_NAME + ":" + stage, log=False, allow_trade_refresh=False,
                          live_routing=True)
            if g["rejected"]:
                return None
            cand = {k: v for k, v in r.items() if k not in _SHORTEN_FIELDS and k not in
                    ("_shorten_fallback", "_shorten_claims", "duplicate_combo", "refusal_reason",
                     "legs", "_quoted", "_accept_attempted")}
            cand.update(decision="pending_live", prebet_audit=au)
            _set_rung_legs(cand, legs)
            cand["_combo_registry"] = registry
            dup = registry.check_legs(r["label"], legs)
            if dup:
                return None
            kw = dict(rq_kw, requote=False, shorten_check=False)
            try:
                quote_rung_live(transport, cand, **kw)
            except Exception:
                _delete_rfq_quietly(cand)
                _ordered_release_except_current(r, cand)
                return None
            if not cand.get("_quoted") or registry.check_ticker(r["label"], cand.get("market_ticker")):
                _delete_rfq_quietly(cand)
                _ordered_release_except_current(r, cand)
                return None
            return cand

        def _bp95_adopt(r, cand):
            if ordered:
                _ordered_adopt(r, cand)
                return
            old = dict(r)
            if old.get("rfq_id") and old.get("rfq_id") != cand.get("rfq_id"):
                _delete_rfq_quietly(old)
            r.update(cand)
            registry.release(r["label"])
            registry.check_legs(r["label"], r["legs"])
            if r.get("market_ticker"):
                registry.check_ticker(r["label"], r["market_ticker"])

        def _bp95_swap_sets(r, prev):
            """Vetted alternatives that replace legs shared with the previous rung."""
            cur = [dict(l) for l in r.get("legs") or []]
            prev_keys = g95.leg_set(prev["legs"])
            out = []
            if ordered:
                try:
                    for x in ol.alternatives(cur, _pool_for(r), V2_CFG,
                                             top=float(r["target_multiple"]) == 1000.0,
                                             min_legs=args.min_legs):
                        out.append([dict(l) for l in x])
                        if len(out) >= 6:
                            break
                except Exception:
                    pass
            pool = [dict(l) for l in (swap_pool or [])]
            cur_keys = g95.leg_set(cur)
            fresh = [l for l in pool if (str(l.get("ticker")), side_of(l)) not in cur_keys
                     and (str(l.get("ticker")), side_of(l)) not in prev_keys]
            fresh.sort(key=lambda l: -_f(l.get("side_ask")))
            shared_idx = [i for i, l in enumerate(cur) if (str(l.get("ticker")), side_of(l)) in prev_keys]
            shared_idx.sort(key=lambda i: (_f(cur[i].get("model_p")) or 0.0))
            for n_sw in (1, 2, 3):
                if len(shared_idx) < n_sw or len(fresh) < n_sw:
                    continue
                drop = set(shared_idx[:n_sw])
                x = [dict(l) for i, l in enumerate(cur) if i not in drop] + [dict(l) for l in fresh[:n_sw]]
                out.append(x)
            seen, uniq = set(), []
            for x in out:
                k = combo_leg_set(x)
                if k and k != combo_leg_set(cur) and k not in seen:
                    seen.add(k)
                    uniq.append(x)
            return uniq[:6]

        def _bp95_diversify(r):
            """Near-duplicate / shared-leg action before accept. Never refuses."""
            if not r.get("_quoted") or r.get("_accept_attempted") or r.get("placed"):
                return
            prev = _bp95_prev(r)
            near = registry.check_near_duplicate(r["label"], r.get("legs") or [])
            info = {"ticket": r["label"], "near_duplicate": near}
            trig = None
            if prev is not None:
                trig = g95.needs_diversify(r.get("legs") or [], prev["legs"], _bp95_allin(r), prev["allin"])
                info["vs_previous"] = dict(trig, previous_ticket=prev["ticket"])
            if not near and not (trig and trig["trigger"]):
                if trig is not None:
                    r["bp95_shared_check"] = info
                return
            info["action"] = []
            base_allin = _bp95_allin(r)
            chosen = None

            def _still_problem(legs, allin):
                if prev is not None and g95.needs_diversify(legs, prev["legs"], allin, prev["allin"])["trigger"]:
                    return True
                nd = registry.check_near_duplicate(r["label"], legs)
                return bool(nd and not nd.get("identical"))

            if prev is not None:
                tried = 0
                for x in _bp95_swap_sets(r, prev):
                    tried += 1
                    cand = _bp95_quote_alt(r, x, "bp95_diversify_swap")
                    if cand is None:
                        continue
                    ca = _bp95_allin(cand)
                    if not _still_problem(cand.get("legs") or [], ca):
                        chosen = (cand, "swap")
                        break
                    if ca is not None and base_allin is not None and ca > base_allin and chosen is None:
                        chosen = (cand, "swap_better_quote")
                    if chosen is None or chosen[0] is not cand:
                        _delete_rfq_quietly(cand)
                        _ordered_release_except_current(r, cand)
                    if tried >= 3:
                        break
                info["swap_attempts"] = tried
            if chosen is None or chosen[1] != "swap":
                for drop in (5, 3):
                    short, dropped = _rq().shorten_legs(r.get("legs") or [], drop, args.min_legs)
                    if not dropped:
                        continue
                    cand = _bp95_quote_alt(r, short, "bp95_diversify_short")
                    if cand is None:
                        continue
                    ca = _bp95_allin(cand)
                    # shorter ticket is posted when it pays at least 90% of the current best all-in
                    if ca is not None and base_allin and ca >= 0.90 * base_allin - 1e-9:
                        if chosen is not None:
                            _delete_rfq_quietly(chosen[0])
                            _ordered_release_except_current(r, chosen[0])
                        chosen = (cand, "short")
                        break
                    _delete_rfq_quietly(cand)
                    _ordered_release_except_current(r, cand)
            if chosen is not None:
                cand, how = chosen
                info["action"].append(how)
                info["previous_allin_mult"] = base_allin
                _bp95_adopt(r, cand)
                info["new_allin_mult"] = _bp95_allin(r)
                info["new_legs"] = len(r.get("legs") or [])
            else:
                info["action"].append("kept_best_quote")
            near_after = registry.check_near_duplicate(r["label"], r.get("legs") or [])
            if near_after:
                r["near_duplicate"] = near_after
                bp95_report["near_duplicates"].append({"ticket": r["label"], **near_after})
            r["bp95_diversify"] = info
            bp95_report["diversify"].append(info)

        def _bp95_label_and_skip(r):
            """RT-20261230-01. Returns True if the rung was skipped (must not fill)."""
            if not r.get("_quoted"):
                return False
            legs = r.get("legs") or []
            posted = posted_multiplier(legs) if legs else None
            lf = g95.label_fields(r.get("target_multiple"), posted)
            r.update(lf)
            bp95_report["labels"].append({"ticket": r["label"], **lf})
            inv = r.get("ladder_inversion_rebuild") or {}
            lower = [a for a in bp95_accepted if float(a["target"]) < float(r["target_multiple"])]
            cand = {"legs": legs, "posted": posted, "allin": _bp95_allin(r),
                    "label_adjusted": lf["label_adjusted"], "relabeled": lf["relabeled"],
                    "inversion_unresolved": inv.get("resolved") is False}
            reason = g95.rung_skip_reason(cand, lower)
            if reason:
                r["skipped_reason"] = reason
                r["decision"] = "skip_%s" % reason
                r["bp95_skip_detail"] = {"allin": cand["allin"],
                                         "accepted_lower": [{"ticket": a["ticket"], "allin": a["allin"],
                                                             "label_adjusted": a["label_adjusted"]}
                                                            for a in lower]}
                bp95_report["skipped"].append({"ticket": r["label"], "skipped_reason": reason,
                                               "label_original": lf["label_original"],
                                               "label_adjusted": lf["label_adjusted"]})
                print("BP-95: %s not filled: %s (label %s -> %s)" % (
                    r["label"], reason, lf["label_original"], lf["label_adjusted"]), file=sys.stderr)
                _delete_rfq_quietly(r)
                if r.get("_shorten_fallback"):
                    _discard_shorten_fallback(transport, r)
                registry.release(r["label"])
                return True
            return False

        def _bp95_note_accepted(r):
            if r.get("placed") or r.get("_accept_attempted"):
                bp95_accepted.append({"ticket": r["label"], "target": float(r["target_multiple"]),
                                      "legs": [dict(l) for l in r.get("legs") or []],
                                      "allin": _bp95_allin(r),
                                      "label_adjusted": r.get("label_adjusted")})

        # ---------------- GB-228 final-check repair + exposure ----------------
        gb228_wave_tickets: list = []   # accepted in this wave: {ticket, dollars, legs}
        try:
            from research.live_snipe import exposure_report as _gb228_exp
            gb228_prior = _gb228_exp.prior_exposure(ledger_path, slate_date) if ledger_path else []
        except Exception as _exc:
            _gb228_exp, gb228_prior = None, []
            wave_report["gb228_exposure_error"] = "%s: %s" % (type(_exc).__name__, _exc)

        def _gb228_refresh_asks(r):
            """N-20261230-04: re-read live asks for the final legs (same source as the kq accept gate)."""
            legs = r.get("legs") or []
            if not legs or r.get("_accept_attempted") or r.get("placed"):
                return
            try:
                mk, _errs = fetch_markets(transport, [l.get("ticker") for l in legs], workers=min(16, len(legs)))
            except BudgetExceeded:
                raise
            except Exception as exc:
                r["gb228_ask_refresh_error"] = "%s: %s" % (type(exc).__name__, exc)
                return
            changed, new = [], []
            for l in legs:
                m = mk.get(l.get("ticker"))
                ask_field = "yes_ask_dollars" if side_of(l) == "yes" else "no_ask_dollars"
                raw_ask = (m or {}).get(ask_field)
                try:
                    raw_ask = float(raw_ask) if raw_ask not in (None, "") else None
                except (TypeError, ValueError):
                    raw_ask = None
                # Only trust a complete live price; a missing/0/1 ask keeps the quoted-leg record.
                if not m or raw_ask is None or not 0.0 < raw_ask < 1.0:
                    new.append(l)
                    continue
                f = refresh_leg(l, m)
                for k in ("model_gate", "canonical_version", "canonical_p", "side_first"):
                    if k in l:
                        f[k] = l[k]
                if _f(f.get("side_ask")) != _f(l.get("side_ask")):
                    changed.append({"ticker": l.get("ticker"), "side": side_of(l),
                                    "ask_before": l.get("side_ask"), "ask_now": f.get("side_ask")})
                new.append(f)
            if changed:
                r["legs"] = new
                r["posted_mult"] = round(posted_multiplier(new), 2)
                r.setdefault("gb228_ask_refresh", []).extend(changed)

        def _gb228_final_gate(r, stage):
            from research.live_snipe.mandatory_model_gate import gate_legs
            return gate_legs(r.get("legs") or [], floor=getattr(args, "model_gate_floor", None) or 0.85,
                             ticket=str(r.get("label") or ""), path=PLACER_NAME + ":" + stage,
                             log=True, allow_trade_refresh=False, live_routing=True)

        def _gb228_repair(r, rejected, stage, max_rounds=2):
            """Replace only the legs that failed the final check, with a fresh audit and quote
            (via _ordered_repair_model), re-read live asks and re-gate. Returns (ok, gate_result)."""
            g = None
            for rnd in range(1, max_rounds + 1):
                rec = {"stage": stage, "round": rnd,
                       "rejected": [{"ticker": x.get("ticker"), "side": x.get("side"),
                                     "reasons": x.get("reasons")} for x in rejected or []]}
                r.setdefault("final_check_repairs", []).append(rec)
                if not ordered or not _ordered_repair_model(r, rejected):
                    rec["result"] = "no_qualifying_replacement"
                    return False, g
                _gb228_refresh_asks(r)
                g = _gb228_final_gate(r, stage + "_recheck")
                r["mandatory_model_gate"] = g["summary"]
                rec.update(result="repaired" if not g["rejected"] else "recheck_rejected",
                           legs=len(r.get("legs") or []), quote_multiple=r.get("quote_multiple"),
                           prebet_audit_verdict=(r.get("prebet_audit") or {}).get("verdict"))
                if not g["rejected"]:
                    return True, g
                rejected = g["rejected"]
            return False, g

        def _gb228_exposure(r):
            if _gb228_exp is None:
                return
            try:
                r["shared_exposure"] = _gb228_exp.ticket_exposure(
                    r.get("legs") or [], float(args.stake), list(gb228_prior) + list(gb228_wave_tickets))
                ex_ = r["shared_exposure"]
                if ex_["shared_games"] or ex_["shared_players"]:
                    print("GB-228 exposure %s: max $%.2f on one game, $%.2f on one player; shared games %s; "
                          "shared players %s" % (r.get("label"), ex_["max_game_dollars"], ex_["max_player_dollars"],
                                                 sorted(ex_["shared_games"]), sorted(ex_["shared_players"])),
                          file=sys.stderr)
            except Exception as exc:
                r["shared_exposure_error"] = "%s: %s" % (type(exc).__name__, exc)

        def accept_one(r):
            if str(r.get("decision") or "").startswith("refuse_duplicate_combo"):
                return r
            try:
                _bp95_diversify(r)
            except Exception as exc:
                r["bp95_diversify_error"] = "%s: %s" % (type(exc).__name__, exc)
            try:
                r["_combo_registry"] = registry
                if r.get("_shorten_fallback"):
                    problem = None
                    try:
                        _refresh_shorten_ledger()
                        sl = r.get("legs") or []
                        if len(sl) < max(2, args.min_legs):
                            problem = "min_legs"
                        chk_s = rung_multiple_check(r["target_multiple"],
                                                    posted_multiplier(sl) if sl else None)
                        if not problem and chk_s["far_below_target"]:
                            problem = "under_target"
                        dup_s = registry.check_legs(r["label"], sl)
                        if not dup_s:
                            dup_s = registry.check_ticker(r["label"], r.get("market_ticker"))
                        if not problem and dup_s:
                            problem = "duplicate_combo: %s" % dup_s
                        if not problem:
                            kept_s, dropped_s = dedupe_conflicts(sl)
                            if dropped_s or len(kept_s) != len(sl):
                                problem = "dedupe_conflicts"
                        if not problem:
                            from research.live_snipe.mandatory_model_gate import gate_legs
                            gs = gate_legs(sl, floor=getattr(args, "model_gate_floor", None) or 0.85,
                                           ticket=str(r.get("label") or ""),
                                           path=PLACER_NAME + ":shorten_pre_accept",
                                           log=False, allow_trade_refresh=False, live_routing=True)
                            if gs["rejected"]:
                                problem = "mandatory_model_gate"
                    except Exception as exc:
                        problem = "%s: %s" % (type(exc).__name__, exc)
                    if problem:
                        _restore_full_rung(transport, r, problem)
                if r.get("legs"):
                    r["posted_mult"] = round(posted_multiplier(r["legs"]), 2)
                    r["n_legs"] = len(r["legs"])
                # Final legs (after swaps / inversion rebuild): relabel with the actual multiple.
                chk = rung_multiple_check(r["target_multiple"],
                                          posted_multiplier(r["legs"]) if r.get("legs") else None)
                r["rung_multiple_check"] = chk
                if not chk["far_below_target"] and "under_target_note" in r:
                    r.pop("under_target", None)
                    r.pop("under_target_note", None)
                label_rung_multiple(r, chk)
                if chk["far_below_target"] and r.get("_quoted"):
                    print("GB-214: %s before accept continues at best available quote: %s" % (
                        r["label"], r["actual_multiple_label"]), file=sys.stderr)
                if r.get("_quoted"):
                    # re-read the ledger: another process may have bought this combo meanwhile
                    if ledger_path:
                        try:
                            fresh = load_same_day_combos(ledger_path, slate_date)
                            with registry.lock:
                                for k in ("tickers", "leg_sets"):
                                    for kk, vv in fresh[k].items():
                                        registry.ledger[k].setdefault(kk, vv)
                                for k in ("fill_ids", "order_ids"):
                                    for kk, vv in fresh[k].items():
                                        registry.ledger[k].setdefault(kk, set()).update(vv)
                        except Exception:
                            pass
                    dup = registry.check_legs(r["label"], r.get("legs") or [])
                    if not dup:
                        dup = registry.check_ticker(r["label"], r.get("market_ticker"))
                    if dup:
                        if not (ordered and _ordered_duplicate_alternative(r, dup, "pre_accept")):
                            if not ordered:
                                _refuse_duplicate(r, dup, "pre_accept")
                            return r
                if _bp95_label_and_skip(r):
                    return r
                # GB-198: re-run the mandatory model gate on the final legs (after swaps /
                # inversion rebuilds) immediately before accepting the quote.
                # GB-228 (N-20261230-04): on the live asks the kq accept gate will read; a failing
                # leg is replaced (fresh audit + quote) instead of discarding the ticket.
                _gb228_refresh_asks(r)
                _g = _gb228_final_gate(r, "pre_accept")
                r["mandatory_model_gate"] = _g["summary"]
                if ordered and _g["rejected"] and r.get("_quoted") and not r.get("_accept_attempted"):
                    _ok, _g2 = _gb228_repair(r, _g["rejected"], "pre_accept")
                    if _g2 is not None:
                        _g = _g2
                if _g["rejected"] or not r.get("legs"):
                    r["decision"] = "refuse_mandatory_model_gate"
                    r["refusal_reason"] = ("final model gate rejected %d leg(s); no qualifying replacement "
                                           "passed a fresh audit and quote" % len(_g["rejected"]))
                    r["mandatory_model_gate_rejected"] = _g["rejected"]
                    if r.get("rfq_id"):
                        try:
                            _rq().delete_rfq(transport, r["rfq_id"])
                        except Exception:
                            pass
                    return r
                # GB-228 (N-20261230-05): a BLOCK/UNVERIFIED audit on the final legs (including
                # repaired/adopted candidates) may only pass with a recorded explicit override.
                _bad = audit_refusal_verdict(r.get("prebet_audit"))
                if _bad and not (isinstance(r.get("audit_override"), Mapping)
                                 and str(r["audit_override"].get("reason") or "").strip()):
                    r["decision"] = "refuse_audit_%s" % _bad.lower()
                    r["refusal_reason"] = ("final pre-accept audit verdict %s without an explicit override "
                                           "reason (blocks: %s)" % (_bad, (r.get("prebet_audit") or {}).get("block_checks")))
                    if r.get("rfq_id"):
                        try:
                            _rq().delete_rfq(transport, r["rfq_id"])
                        except Exception:
                            pass
                    return r
                if _bad:
                    r["audit_override"] = dict(r["audit_override"], final_verdict=_bad,
                                               final_block_checks=(r.get("prebet_audit") or {}).get("block_checks"))
                _gb228_exposure(r)
                from research.live_snipe.mandatory_model_gate import ModelGateRejected as _MGR
                _kq_tries = 0
                while True:
                    try:
                        accept_quoted_rung(transport, r, min_fill_ratio=args.min_fill_ratio)
                        break
                    except _MGR as exc:
                        # The kq accept gate refuses BEFORE the accept request is sent (no order).
                        if r.get("placed") or "accept_status" in r:
                            raise
                        _kq_tries += 1
                        r["_accept_attempted"] = False
                        _ok, _g3 = (False, None)
                        if _kq_tries <= 1:
                            _ok, _g3 = _gb228_repair(r, exc.rejected, "kq_accept_gate")
                        if not _ok:
                            r["decision"] = "refuse_final_check_no_replacement"
                            r["refusal_reason"] = ("kq accept gate rejected %d leg(s); no qualifying replacement "
                                                   "passed a fresh audit and quote" % len(exc.rejected))
                            r["mandatory_model_gate_rejected"] = exc.rejected
                            if r.get("rfq_id"):
                                try:
                                    _rq().delete_rfq(transport, r["rfq_id"])
                                except Exception:
                                    pass
                            return r
                        _bad = audit_refusal_verdict(r.get("prebet_audit"))
                        if _bad and not (isinstance(r.get("audit_override"), Mapping)
                                         and str(r["audit_override"].get("reason") or "").strip()):
                            r["decision"] = "refuse_audit_%s" % _bad.lower()
                            r["refusal_reason"] = "repaired ticket audit verdict %s without override" % _bad
                            if r.get("rfq_id"):
                                try:
                                    _rq().delete_rfq(transport, r["rfq_id"])
                                except Exception:
                                    pass
                            return r
                        _gb228_exposure(r)
                _bp95_note_accepted(r)
                if r.get("placed") or r.get("_accept_attempted"):
                    gb228_wave_tickets.append({"ticket": r.get("label"), "dollars": float(args.stake),
                                               "legs": [dict(l) for l in r.get("legs") or []]})
                if r.get("placed") or r.get("_accept_attempted"):
                    # an accepted quote may fill late; treat it as bought for duplicate purposes
                    registry.mark_bought(r["label"], r.get("market_ticker"), r.get("legs") or [])
                if not r.get("placed"):
                    registry.release(r["label"])
                if r.get("placed"):
                    try:
                        r["logging"] = log_fill(r, combos_path=args.combos_path,
                                                real_bets_dir=args.real_bets_dir, slate_date=slate_date)
                    except Exception as exc:
                        r["logging_error"] = "%s: %s" % (type(exc).__name__, exc)
            except BudgetExceeded as exc:
                r["decision"] = "budget_exceeded: %s" % exc
                if r.get("rfq_id") and r.get("_quoted"):
                    _rq().delete_rfq(transport, r["rfq_id"])
            except Exception as exc:
                r["decision"] = "error: %s: %s" % (type(exc).__name__, exc)
            return r

        if ordered:
            with ThreadPoolExecutor(max_workers=max(1, len(todo))) as ex:
                list(ex.map(quote_one, todo))

            # Repair model-gate changes and discard unused shortening fallbacks before
            # assigning actual quotes, so acceptance cannot restore a different ordering.
            from research.live_snipe.mandatory_model_gate import gate_legs
            for r in todo:
                if r.get("_shorten_fallback"):
                    _discard_shorten_fallback(transport, r)
                if not r.get("_quoted"):
                    continue
                try:
                    g = gate_legs(r.get("legs") or [], floor=float(r.get("model_gate_floor") or .85),
                                  ticket=str(r["label"]), path=PLACER_NAME + ":ordered_preflight",
                                  log=False, allow_trade_refresh=False, live_routing=True)
                    if g["rejected"]:
                        _ordered_repair_model(r, g["rejected"])
                except Exception as exc:
                    r["ordered_preflight_error"] = "%s: %s" % (type(exc).__name__, exc)

            def _q(r):
                return ol.quote_value(r)

            quoted = sorted([r for r in todo if _q(r) is not None],
                            key=lambda r: float(r["target_multiple"]))
            top_r = next((r for r in quoted if float(r["target_multiple"]) == 1000.0), None)

            # If market-maker discounts put the maximum ticket below another quote,
            # request quotes for other maximum-size combinations with lower leg prices.
            if top_r is not None and len(quoted) > 1:
                lower_best = max((_q(r) for r in quoted if r is not top_r), default=0.0)
                if _q(top_r) + 1e-9 < lower_best:
                    tried = 0
                    try:
                        base = [dict(l) for l in top_r["legs"]]
                        # Replace every leg by the cheapest compatible rung of the same market.
                        cheaper = []
                        for cur in base:
                            opts = [l for l in ol.eligible(_pool_for(top_r), V2_CFG)
                                    if _v2().unit(l) == _v2().unit(cur)
                                    and float(l["side_ask"]) < float(cur["side_ask"]) - 1e-9]
                            choice = cur
                            for l in sorted(opts, key=lambda z: float(z["side_ask"])):
                                rest = base[:] 
                                idx = next(i for i, z in enumerate(base) if z is cur)
                                if _v2()._true_max_compatible(cheaper, l, V2_CFG):
                                    choice = l
                                    break
                            if _v2()._true_max_compatible(cheaper, choice, V2_CFG):
                                cheaper.append(dict(choice))
                        trials = []
                        if len(cheaper) >= len(base) and combo_leg_set(cheaper) != combo_leg_set(base):
                            trials.append(cheaper)
                        for x in ol.alternatives(base, _pool_for(top_r), V2_CFG, top=True,
                                                 min_legs=args.min_legs):
                            if len(x) < len(base):
                                break
                            if ol.posted(x) >= ol.posted(base) - 1e-9:
                                trials.append(x)
                            if len(trials) >= 3:
                                break
                        for x in trials:
                            if _ordered_taken(top_r, x):
                                continue
                            tried += 1
                            cand = _ordered_quote_candidate(top_r, x, "improve_top_quote")
                            if cand is not None:
                                if len(cand["legs"]) >= len(top_r["legs"]) and _q(cand) > _q(top_r):
                                    _ordered_adopt(top_r, cand)
                                else:
                                    _delete_rfq_quietly(cand)
                                    _discard_shorten_fallback(transport, cand)
                                    _ordered_release_except_current(top_r, cand)
                            if _q(top_r) + 1e-9 >= lower_best or tried >= 3:
                                break
                    except Exception as exc:
                        top_r["top_quote_improvement_error"] = "%s: %s" % (type(exc).__name__, exc)

                # Still inverted: quote a distinct subset for lower tickets whose quote
                # exceeds the maximum ticket. Keep the maximum ticket intact.
                for r in quoted:
                    if r is top_r or _q(r) <= _q(top_r) + 1e-9:
                        continue
                    try:
                        cur = list(r["legs"])
                        # Remove legs with the smallest payout contribution, but remove
                        # enough to create a meaningful difference in the quoted price.
                        ordered_drop = sorted(range(len(cur)), key=lambda i: -float(cur[i]["side_ask"]))
                        for nd in (1, 2, 3):
                            if len(cur) - nd < max(2, args.min_legs):
                                break
                            drop = set(ordered_drop[:nd])
                            x = [dict(l) for i, l in enumerate(cur) if i not in drop]
                            if _ordered_taken(r, x):
                                continue
                            cand = _ordered_quote_candidate(r, x, "ordered_lower_quote")
                            if cand is None:
                                continue
                            if _q(cand) <= _q(top_r) + 1e-9:
                                _ordered_adopt(r, cand)
                                break
                            _delete_rfq_quietly(cand)
                            _discard_shorten_fallback(transport, cand)
                            _ordered_release_except_current(r, cand)
                    except Exception as exc:
                        r["lower_quote_adjustment_error"] = "%s: %s" % (type(exc).__name__, exc)

            # Assign actual quoted payouts from lowest tier to highest tier.
            destinations = list(quoted)
            if top_r is not None:
                lower_dest = [r for r in quoted if r is not top_r]
                lower_src = sorted(lower_dest, key=lambda r: (_q(r), len(r.get("legs") or [])))
                mapping = {id(d): s for d, s in zip(lower_dest, lower_src)}
                mapping[id(top_r)] = top_r
                # If another ticket has at least as many legs and pays more, it can become
                # the top ticket without sacrificing the maximum leg count.
                all_sorted = sorted(quoted, key=lambda r: (_q(r), len(r.get("legs") or [])))
                highest = all_sorted[-1]
                if (highest is not top_r and len(highest.get("legs") or []) >= len(top_r.get("legs") or [])
                        and _q(highest) > _q(top_r)):
                    exposure_keys = {ol.key([l]) for l in V2_CFG.get("_top_exposure_extra") or []}
                    top_restricted = any(ol.key([l]) in exposure_keys for l in top_r.get("legs") or [])
                    if not top_restricted:
                        mapping = {id(d): s for d, s in zip(destinations, all_sorted)}
            else:
                all_sorted = sorted(quoted, key=lambda r: (_q(r), len(r.get("legs") or [])))
                mapping = {id(d): s for d, s in zip(destinations, all_sorted)}

            snapshots = {id(r): dict(r) for r in quoted}
            movable = tuple(_SHORTEN_FIELDS) + (
                "collection_status", "rfq_status", "rfq_error", "collection_error",
                "requote_attempts", "requote_rounds", "requote_improved", "requote_stop_reason",
                "requote_deleted_rfqs", "requote_context", "distinct_alternative",
                "model_gate_rebuild", "estimated_fill_mult", "estimated_payout")
            assignment = []
            for d in destinations:
                s0 = mapping[id(d)]
                src = snapshots[id(s0)]
                old_label = src["label"]
                if s0 is not d:
                    au = _ordered_validate(d, src["legs"], "assign_quote")
                    if au is None:
                        au = None
                else:
                    au = src.get("prebet_audit")
                assignment.append((d, src, old_label, au))

            # If a new destination audit fails, retain the source audit for the identical
            # legs only when that source audit itself remains valid; never bypass checks.
            for d, src, old_label, au in assignment:
                original_label = d["label"]
                original_target = d["target_multiple"]
                if original_label != old_label:
                    for k in movable:
                        d.pop(k, None)
                        if k in src:
                            d[k] = src[k]
                    if au is not None:
                        d["prebet_audit"] = au
                    else:
                        # Fail closed: the moved ticket must pass the destination audit.
                        d["_quoted"] = False
                        d["decision"] = "refuse_audit_reassignment"
                        _delete_rfq_quietly(d)
                d["label"] = original_label
                d["target_multiple"] = original_target
                d["ladder_quote_assignment"] = {
                    "source_ticket": old_label,
                    "assigned_ticket": original_label,
                    "quoted_multiple": _q(src) if src.get("_quoted") else src.get("quote_multiple"),
                    "quoted_payout": round(float(src.get("quote_multiple") or 0) * float(args.stake), 2),
                    "basis": "actual_rfq_quote",
                }
            for r in quoted:
                registry.release(r["label"])
            for r in quoted:
                if r.get("_quoted"):
                    registry.check_legs(r["label"], r["legs"])
                    if r.get("market_ticker"):
                        registry.check_ticker(r["label"], r.get("market_ticker"))

            active = [r for r in destinations if r.get("_quoted")]
            values = [_q(r) for r in active]
            wave_report["ordered_quote_assignment"] = [
                {"ticket": r["label"], "legs": len(r["legs"]), "quoted_multiple": _q(r),
                 "source_ticket": r["ladder_quote_assignment"]["source_ticket"]} for r in active]
            wave_report["ordered_quotes_monotonic"] = all(
                a <= b + 1e-9 for a, b in zip(values, values[1:]))
            for r in sorted(todo, key=lambda x: x["target_multiple"]):
                accept_one(r)
        elif todo and inversion_on and len(todo) > 1:
            # Ladder in one run: quote tiers low -> high so each tier can be compared with
            # the tier beneath it before anything is accepted; rebuild an inverted tier once.
            lower = None
            # quote every tier concurrently (each tier runs its own requote loop), then
            # compare tiers low -> high before accepting anything
            with ThreadPoolExecutor(max_workers=len(todo)) as ex:
                list(ex.map(quote_one, todo))
            for r in sorted(todo, key=lambda x: x["target_multiple"]):
                best_mult = r.get("quote_multiple") if r.get("_quoted") else None
                inv = _rq().inversion_check(r["target_multiple"], best_mult, lower)
                if inv and r.get("_shorten_fallback"):
                    full_mult = r["_shorten_fallback"]["fields"].get("quote_multiple")
                    if full_mult is not None and (best_mult is None or full_mult > best_mult):
                        _restore_full_rung(transport, r, "ladder_inversion")
                        best_mult = full_mult
                        inv = _rq().inversion_check(r["target_multiple"], best_mult, lower)
                if inv:
                    inv = dict(inv, rebuilt=False)
                    orig_rfq = r.get("rfq_id")
                    orig_mult = best_mult
                    orig_snapshot = {k: r.get(k) for k in (
                        "legs", "n_legs", "rfq_id", "market_ticker", "quotes", "chosen_quote",
                        "quote_multiple", "chosen_quote_summary", "requote_attempts", "requote_rounds",
                        "requote_improved", "requote_stop_reason", "requote_deleted_rfqs", "_quoted",
                        "shorten_check", "_shorten_fallback", "prebet_audit")}
                    try:
                        new_legs, info = rebuild_inverted_rung(
                            r["legs"], swap_pool, lower_multiple=lower[1], tag=r["target_multiple"],
                            prob_floor=r.get("prob_floor_used"),
                            leg_cap=(caps or {}).get(r["target_multiple"]))
                        inv.update(info)
                        if info.get("rebuild_kind") != "no_alternative_legs":
                            rb = dict(r)
                            rb.pop("_shorten_fallback", None)
                            rb.pop("_shorten_claims", None)
                            rb["legs"] = new_legs
                            rb["decision"] = "pending_live"
                            quote_rung_live(transport, rb, **rq_kw)
                            rb_mult = rb.get("quote_multiple") if rb.get("_quoted") else None
                            inv["rebuild_best_mult"] = rb_mult
                            inv["rebuilt"] = True
                            inv["rebuild_requote_attempts"] = rb.get("requote_attempts")
                            if rb_mult is not None and (orig_mult is None or rb_mult > orig_mult):
                                if orig_rfq and orig_rfq != rb.get("rfq_id"):
                                    _discard_shorten_fallback(transport, r)
                                else:
                                    r.pop("_shorten_fallback", None)
                                for k in orig_snapshot:
                                    if k in rb:
                                        r[k] = rb[k]
                                if "_shorten_fallback" not in rb:
                                    r.pop("_shorten_fallback", None)
                                r["posted_mult"] = round(posted_multiplier(r["legs"]), 2)
                                r["decision"] = "quoted"
                                if orig_rfq and orig_rfq != r.get("rfq_id"):
                                    _rq().delete_rfq(transport, orig_rfq)
                                inv["outcome"] = "rebuild_kept (%.2fx > %.2fx)" % (rb_mult, orig_mult or 0.0)
                            else:
                                _discard_shorten_fallback(transport, rb)
                                if rb.get("rfq_id") and rb.get("rfq_id") != orig_rfq:
                                    _rq().delete_rfq(transport, rb["rfq_id"])
                                inv["outcome"] = "original_kept (rebuild %s)" % (
                                    "no quote" if rb_mult is None else "%.2fx" % rb_mult)
                        else:
                            inv["outcome"] = "not_rebuilt: no alternative legs"
                    except BudgetExceeded as exc:
                        inv["outcome"] = "rebuild_aborted_budget: %s" % exc
                    except Exception as exc:
                        inv["outcome"] = "rebuild_error: %s: %s" % (type(exc).__name__, exc)
                    final_mult = r.get("quote_multiple") if r.get("_quoted") else None
                    inv["final_mult"] = final_mult
                    inv["resolved"] = bool(final_mult is not None and final_mult >= lower[1] - 1e-9)
                    r["ladder_inversion_rebuild"] = inv
                    best_mult = final_mult
                if best_mult is not None:
                    lower = (r["target_multiple"], best_mult)
            for r in sorted(todo, key=lambda x: x["target_multiple"]):
                accept_one(r)
        elif todo:
            def one(r):
                return quote_one(r)

            with ThreadPoolExecutor(max_workers=len(todo)) as ex:
                list(ex.map(one, todo))
            # BP-95: accept low -> high so each rung is compared with the lower rungs
            # already accepted in this wave (labels, inversions, shared legs).
            for r in sorted(todo, key=lambda x: x["target_multiple"]):
                accept_one(r)
        for r in todo:
            if r.get("_shorten_fallback"):
                _discard_shorten_fallback(transport, r)
            for k in ("_shorten_refresh_ledger", "_shorten_slate_date", "_shorten_receipt_dir",
                      "_shorten_claims"):
                r.pop(k, None)
        timing["place_s"] = round(time.monotonic() - tp, 3)

    if V2_CFG is not None:
        wave_report["side_first_gate"] = (
            dict(enabled=True, **side_first_ctx.stats, errors=side_first_ctx.errors[:20])
            if side_first_ctx is not None else dict(enabled=False))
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
        "bp92": {"requote": not getattr(args, "no_requote", False),
                 "requote_rounds": getattr(args, "requote_rounds", 3),
                 "requote_time_cap_s": getattr(args, "requote_time_cap_s", 60.0),
                 "requote_early_accept": getattr(args, "requote_early_accept", 0.85),
                 "tag_cap_ratio": tag_cap_ratio,
                 "prob_floor": prob_floor, "prob_floor_fallback": prob_fallback,
                 "inversion_guard": not getattr(args, "no_inversion_guard", False),
                 "prob_floor_by_tier": {_rung_label(k): {kk: vv for kk, vv in v.items() if kk != "tag_cap"}
                                        for k, v in floor_info.items()}},
        "rungs": results,
    }
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(summary, indent=1, default=str))
    return summary


def _positive_int(value):
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError("must be a positive integer")
    if n < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return n


def _tolerance(value):
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError("must be a number between 0 and 1")
    if not 0 <= n <= 1:
        raise argparse.ArgumentTypeError("must be a number between 0 and 1")
    return n


def build_parser() -> argparse.ArgumentParser:
    class _PlacerParser(argparse.ArgumentParser):
        def parse_known_args(self, args=None, namespace=None):
            ns, extra = super().parse_known_args(args, namespace)
            if getattr(ns, "stake", None) is None:
                ns.stake = default_ticket_stake()
            explicit = getattr(ns, "_explicit_floors", set())
            # A one-off ticket floor applies to every floor the caller did not set separately.
            ticket_floor = None
            if "model_gate_floor" in explicit:
                ticket_floor = ns.model_gate_floor
            elif "prob_floor" in explicit and ns.prob_floor > 0:
                ticket_floor = ns.prob_floor
            if ticket_floor is not None and ticket_floor > 0:
                for name in ("min_price", "prob_floor", "prob_floor_fallback", "model_gate_floor"):
                    if name not in explicit:
                        setattr(ns, name, float(ticket_floor))
            return ns, extra

    class _FloorAction(argparse.Action):
        def __call__(self, parser, namespace, values, option_string=None):
            setattr(namespace, self.dest, values)
            explicit = set(getattr(namespace, "_explicit_floors", set()))
            explicit.add(self.dest)
            setattr(namespace, "_explicit_floors", explicit)

    ap = _PlacerParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pool", help="candidate pool JSON (list of legs or {legs:[...]}); builds the ladder")
    ap.add_argument("--rungs", nargs="*", help="prebuilt rungs as MULT=path, e.g. 100=r100.json")
    ap.add_argument("--ladder", default="50,100,250,500,1000")
    ap.add_argument("--label", default="FAST")
    ap.add_argument("--stake", type=float, default=None,
                    help="dollars per ticket (default: research/bankroll/stake_schedule.py; fallback $2.50)")
    ap.add_argument("--dry-run", action="store_true", default=True, help="default; GET-only")
    ap.add_argument("--live", action="store_true", default=False,
                    help="place real orders (needs --confirm-live PLACE)")
    ap.add_argument("--confirm-live", default="")
    ap.add_argument("--budget-s", type=float, default=90.0)
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--min-price", type=float, action=_FloorAction, default=0.85)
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
    ap.add_argument("--min-fill-ratio", type=float, default=0.0,
                    help="optional minimum fraction of the rung target (default 0: fill at best available quote)")
    ap.add_argument("--enforce-audit-pass", action="store_true", default=False,
                    help="backward compatible: live now refuses audit BLOCK/UNVERIFIED by default anyway")
    ap.add_argument("--allow-audit-block", metavar="REASON", default=None,
                    help="live: explicit override that lets pre-bet audit BLOCK/UNVERIFIED rungs place; "
                         "requires a reason string and is logged loudly")
    ap.add_argument("--skip-audit", action="store_true", default=False)
    # BP-92 requote loop / tag cap / probability floor / inversion guard (all on by default)
    ap.add_argument("--no-requote", action="store_true", default=False,
                    help="disable the requote loop (single RFQ round, old behaviour)")
    ap.add_argument("--requote-rounds", type=int, default=3, help="max RFQ rounds per ticket (default 3)")
    ap.add_argument("--requote-time-cap-s", type=float, default=60.0,
                    help="max seconds spent requoting one ticket (default 60)")
    ap.add_argument("--requote-early-accept", type=float, default=0.85,
                    help="round-1 fill/fair at or above this stops requoting (default 0.85)")
    ap.add_argument("--no-shorten-check", action="store_true", default=False,
                    help="disable the shorter-ticket check (on by default)")
    ap.add_argument("--shorten-drop-legs", type=_positive_int, default=None, metavar="N",
                    help="legs to drop for the shorter ticket (default: try 5, then 3; never below --min-legs)")
    ap.add_argument("--shorten-payout-tolerance", type=_tolerance, default=0.10, metavar="F",
                    help="choose shorter ticket if its all-in payout is at least (1-F) x the full ticket (default 0.10)")
    ap.add_argument("--tag-cap-ratio", type=float, default=1.25,
                    help="stop adding legs once posted reaches this x the tag (default 1.25; <=0 disables)")
    ap.add_argument("--prob-floor", type=float, action=_FloorAction, default=0.85,
                    help="per-leg model_p floor (default 0.85; <=0 disables)")
    ap.add_argument("--prob-floor-fallback", type=float, action=_FloorAction, default=0.85,
                    help="floor used when a tier cannot be built at --prob-floor (default 0.85)")
    ap.add_argument("--no-inversion-guard", action="store_true", default=False,
                    help="disable the ladder inversion rebuild")
    ap.add_argument("--receipt-dir", default=None)
    ap.add_argument("--slate-date", default=None)
    ap.add_argument("--combos-path", default=None)
    ap.add_argument("--real-bets-dir", default=None)
    ap.add_argument("--model-gate-floor", type=float, action=_FloorAction, default=0.85,
                    help="GB-198 mandatory model gate: per-leg model_p floor (default 0.85)")
    ap.add_argument("--leg-policy", choices=("legacy", "v2"), default="v2")
    ap.add_argument("--side-first-gate", choices=("on", "off"), default=None,
                    help="v2 hard filter: reject alts against the model's main-line lean (default on)")
    ap.add_argument("--leg-policy-cfg", default=None)
    ap.add_argument("--no-high-tiebreak", choices=("on", "off"), default=None,
                    help="v2: prefer NO-high over similarly priced YES-low props for minutes-risk players (default on)")
    ap.add_argument("--leg-veto-shadow", action="store_true", default=False,
                    help="GB-219 shadow-only recalibration & miss-veto logger (default OFF; never drops legs)")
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

