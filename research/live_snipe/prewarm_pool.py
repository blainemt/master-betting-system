#!/usr/bin/env python3
"""Pre-warmed live/pregame Kalshi candidate pool (GB-153).

Refreshes, ideally every 15 minutes, a ready-to-fire candidate pool so
research/live_snipe/fast_parlay_placer.py can build and dry-run (or place) the
100x / 250x / 500x / 1000x ladder without re-scanning markets.

Steps
  1. GET the KXMVECROSSCATEGORY-R collection (combo-eligible events), keep events on the
     slate date(s) in core series.
  2. Fetch every relevant series concurrently (ThreadPoolExecutor), paginated.
  3. Build legs:
       * YES *PROT player floors (series contains PROT, rules_secondary says
         'designated as protected'), one safest rung per player+stat,
       * team-level legs: moneyline YES favourites, spread NO (alt cushion),
         game-total NO (extreme tail unders, e.g. NHL NO Over 9.5), team-total NO/YES,
       * never player NO ceilings, never unprotected YES player props,
       * never soccer / tennis / UFC or women's college basketball. Men's NCAAB and
         NCAAF are included by default; --exclude-ncaab disables men's NCAAB.
  4. Join structured probabilities: model_p from data/predictions/*.json (pmf or
     quantile forecasts), sharp_p from The Odds API (devigged Pinnacle/sharp consensus,
     cached payloads reused when fresh). best_p = model/sharp blend; legs with no
     source are flagged NO_MODEL_P.
  5. Standing-rule filter + same-game conflict dedupe (reusing fast_parlay_placer),
     plus team-total YES vs game-total NO consistency.
  6. Write data/prewarm_pool/latest_pool.json, rung_{100,250,500,1000}X.json,
     placer_compat_pool.json and timestamped copies.

READ-ONLY toward Kalshi: only GET requests are issued (guarded transport). No orders,
no RFQs, no collections. Never opens master.db / pm.db / snapshots.db.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import statistics
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research.live_snipe import fast_parlay_placer as fp  # noqa: E402
from research.live_snipe.mandatory_model_gate import DEFAULT_FLOOR as LEG_FLOOR  # noqa: E402

PT = ZoneInfo("America/Los_Angeles")
TRADE = "/trade-api/v2"
COLLECTION = "KXMVECROSSCATEGORY-R"
OUT_DIR = REPO_ROOT / "data" / "prewarm_pool"
PRED_DIR = REPO_ROOT / "data" / "predictions"
PAID_DIR = REPO_ROOT / "data" / "_guardian_paid_feeds"
RUNGS = (100, 250, 500, 1000)

CORE_PREFIX = {"NBA": "nba", "NHL": "nhl", "NFL": "nfl", "NCAAF": "ncaaf", "NCAAB": "ncaab", "MLB": "mlb"}
NCAAB_PREFIXES = ("KXNCAAMB", "KXNCAAB")
EXCLUDED_TOKENS = ("NCAAWB", "SOCCER", "EPL", "MLS", "LALIGA", "SERIEA", "BUNDES",
                   "LIGUE1", "UCL", "UEL", "FIFA", "TENNIS", "ATP", "WTA", "ITF", "UFC", "MMA")
PERIOD_TOKENS = ("1H", "2H", "1Q", "2Q", "3Q", "4Q", "1P", "2P", "3P", "PRECISE")
ODDS_SPORT = {"nba": "basketball_nba", "nhl": "icehockey_nhl", "nfl": "americanfootball_nfl",
              "ncaaf": "americanfootball_ncaaf", "mlb": "baseball_mlb", "ncaab": "basketball_ncaab"}
SHARP_BOOKS = ("pinnacle", "circa", "circasports", "bookmaker", "betonlineag", "lowvig")
MAJOR_BOOKS = ("draftkings", "fanduel", "betmgm", "williamhill_us", "espnbet", "fanatics")

# series suffix -> model market key
PROP_STAT = {
    "PTS": "player_points", "REB": "player_rebounds", "AST": "player_assists", "3PT": "player_threes",
    "PRA": "player_points_rebounds_assists", "STL": "player_steals", "BLK": "player_blocks",
    "PASSYDS": "player_pass_yds", "RECYDS": "player_reception_yds", "RSHYDS": "player_rush_yds",
    "REC": "player_receptions", "PASSTDS": "player_pass_tds", "PASSCOMP": "player_pass_completions",
    "GOAL": "player_goals", "SHOT": "player_shots_on_goal", "SOG": "player_shots_on_goal",
}
MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT",
                                     "NOV", "DEC"], 1)}


def now_pt() -> datetime:
    return datetime.now(PT)


def fnum(x: Any) -> Optional[float]:
    try:
        if x in (None, ""):
            return None
        return float(x)
    except (TypeError, ValueError):
        return None


def norm_name(s: Any) -> str:
    s = "".join(c for c in unicodedata.normalize("NFKD", str(s or "")) if not unicodedata.combining(c))
    s = re.sub(r"[.'\u2019]", "", s.lower()).replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(s.split())


def date_token(d) -> str:
    return d.strftime("%y") + d.strftime("%b").upper() + d.strftime("%d")


def series_sport(series: str) -> Optional[str]:
    s = series.upper()
    if any(tok in s for tok in EXCLUDED_TOKENS):
        return None
    if s.startswith("KXNCAAF"):
        return "ncaaf"
    if s.startswith(NCAAB_PREFIXES):
        return "ncaab"
    for p, name in (("KXNBA", "nba"), ("KXNHL", "nhl"), ("KXNFL", "nfl"), ("KXMLB", "mlb")):
        if s.startswith(p):
            return name
    return None


def is_ncaab_series(series: str) -> bool:
    return series.upper().startswith(NCAAB_PREFIXES)


def market_kind(series: str) -> Optional[str]:
    """prot_prop | moneyline | spread | game_total | team_total | None (ignored)."""
    s = series.upper()
    if "PRECISE" in s:
        return None
    from research.live_snipe.period_model import is_live_period_series, parse_period, period_kind
    if is_live_period_series(s):
        pk = period_kind(s)
        return {"GAME": "moneyline", "SPREAD": "spread", "TOTAL": "game_total", "TEAMTOTAL": "team_total"}.get(pk)
    body = s[2:]
    if parse_period(s) is not None or any(tok in body[3:] for tok in PERIOD_TOKENS if tok != "3P"):
        return None
    if "PROT" in s:
        return "prot_prop"
    if s.endswith("TEAMTOTAL"):
        return "team_total"
    if s.endswith("TOTAL"):
        return "game_total"
    if s.endswith("SPREAD"):
        return "spread"
    if s.endswith("GAME"):
        return "moneyline"
    return None


def event_date_token(event_ticker: str) -> Optional[str]:
    parts = str(event_ticker).split("-")
    if len(parts) < 2:
        return None
    m = re.match(r"^(\d{2}[A-Z]{3}\d{2})", parts[1])
    return m.group(1) if m else None


# ---------------------------------------------------------------- fetching
class GetOnly:
    """Counts calls and refuses anything but GET."""

    def __init__(self, req):
        self.req = req
        self.calls = 0
        self.non_get = 0

    def __call__(self, method, path, body=None):
        if method.upper() != "GET":
            self.non_get += 1
            raise RuntimeError("prewarm pool is GET-only; refused %s %s" % (method, path))
        self.calls += 1
        return self.req(method, path, body)


def default_req():
    from research.live_snipe import kq
    return kq.req


def get_json(transport, path, retries=3):
    delay = 0.4
    last = None
    for i in range(retries + 1):
        try:
            s, b = transport("GET", path)
        except Exception as exc:  # network
            s, b = 0, {"error": str(exc)}
        if s == 200:
            return b
        last = "http %s" % s
        if s in (400, 401, 403, 404):
            break
        time.sleep(delay)
        delay *= 2
    raise RuntimeError("%s failed: %s" % (path.split("?")[0], last))


def fetch_series_markets(transport, series: str) -> list:
    out, cur = [], ""
    for _ in range(20):
        path = "%s/markets?series_ticker=%s&status=open&limit=1000" % (TRADE, series)
        if cur:
            path += "&cursor=" + cur
        b = get_json(transport, path)
        out.extend(b.get("markets") or [])
        cur = b.get("cursor")
        if not cur:
            break
    return out


def scan_markets(transport, date_tokens: Iterable[str], *, include_ncaab=True, workers=12) -> dict:
    coll = get_json(transport, "%s/multivariate_event_collections/%s" % (TRADE, COLLECTION))
    mc = coll.get("multivariate_contract") or coll
    eligible = set(mc.get("associated_event_tickers") or [])
    toks = set(date_tokens)
    events = {e for e in eligible if event_date_token(e) in toks}
    series = sorted({e.split("-")[0] for e in events
                     if market_kind(e.split("-")[0]) and series_sport(e.split("-")[0])
                     and (include_ncaab or not is_ncaab_series(e.split("-")[0]))})
    markets_by_series: dict = {}
    errors: dict = {}

    def one(se):
        try:
            return se, fetch_series_markets(transport, se), None
        except Exception as exc:
            return se, [], str(exc)

    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(series) or 1))) as ex:
        for se, ms, err in ex.map(one, series):
            if err:
                errors[se] = err
            markets_by_series[se] = [m for m in ms if m.get("event_ticker") in events]
    return {"eligible_events": len(eligible), "slate_events": len(events), "series": series,
            "markets_by_series": markets_by_series, "errors": errors,
            "events": sorted(events)}


# ---------------------------------------------------------------- leg building
def side_prices(m: Mapping[str, Any], side: str):
    ya, yb = fnum(m.get("yes_ask_dollars")) or 0.0, fnum(m.get("yes_bid_dollars")) or 0.0
    na, nb = fnum(m.get("no_ask_dollars")) or 0.0, fnum(m.get("no_bid_dollars")) or 0.0
    return (ya, yb) if side == "yes" else (na, nb)


def parse_iso(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except Exception:
        return None


def base_leg(m: Mapping[str, Any], side: str, kind: str, sport: str, now: datetime) -> dict:
    ask, bid = side_prices(m, side)
    t = m["ticker"]
    start = parse_iso(m.get("occurrence_datetime"))
    return {
        "ticker": t, "market_ticker": t, "event_ticker": m.get("event_ticker"),
        "side": side, "kind": kind, "sport": sport.upper(), "series": fp.series_of(t),
        "title": (m.get("no_sub_title") if side == "no" else None) or m.get("yes_sub_title") or m.get("title"),
        "yes_sub_title": m.get("yes_sub_title"), "market_title": m.get("title"),
        "game_key": fp.game_key(t, m.get("event_ticker")),
        "side_ask": ask, "side_bid": bid, "spread": round(ask - bid, 4),
        "volume": fnum(m.get("volume_fp") if m.get("volume_fp") is not None else m.get("volume")),
        "open_interest": fnum(m.get("open_interest_fp") if m.get("open_interest_fp") is not None else m.get("open_interest")),
        "yes_ask": fnum(m.get("yes_ask_dollars")), "yes_bid": fnum(m.get("yes_bid_dollars")),
        "no_ask": fnum(m.get("no_ask_dollars")), "no_bid": fnum(m.get("no_bid_dollars")),
        "floor_strike": m.get("floor_strike"), "status": m.get("status"),
        "rules_secondary": m.get("rules_secondary") or "",
        "start_utc": start.isoformat() if start else None,
        "phase": ("live" if start and start <= now else "pregame"),
        "protected": "PROT" in fp.series_of(t),
        "fetch_ok": True,
    }


def prop_player_and_rung(m: Mapping[str, Any]):
    title = str(m.get("yes_sub_title") or m.get("title") or "")
    player = title.split(":")[0].strip()
    fs = fnum(m.get("floor_strike"))
    rung = None
    mm = re.search(r"(\d+(?:\.\d+)?)\+", title)
    if mm:
        rung = float(mm.group(1))
    elif fs is not None:
        rung = math.floor(fs) + 1.0
    return player, rung


def build_candidates(markets_by_series: Mapping[str, list], now: datetime, *, min_price=0.80,
                    max_price=0.99, max_spread=0.08, include_ncaab=True) -> tuple:
    legs, rejected = [], []

    def rej(m, side, why):
        rejected.append({"ticker": m.get("ticker"), "side": side, "reason": why})

    for se, ms in markets_by_series.items():
        kind = market_kind(se)
        sport = series_sport(se)
        if sport == "ncaab" and not include_ncaab:
            continue
        if not kind or not sport:
            continue
        for m in ms:
            if m.get("status") not in ("active", "open"):
                continue
            if kind == "prot_prop":
                if sport == "ncaab":
                    continue
                leg = base_leg(m, "yes", kind, sport, now)
                if fp.PROTECTED_RULE_TEXT not in leg["rules_secondary"]:
                    rej(m, "yes", "rules_secondary lacks 'designated as protected'")
                    continue
                player, rung = prop_player_and_rung(m)
                leg.update(player=player, rung=rung, leg_type="prot_yes_floor")
                legs.append(leg)
            elif kind == "moneyline":
                leg = base_leg(m, "yes", kind, sport, now)
                leg.update(team=fp.leg_team({"ticker": m["ticker"]}) or m["ticker"].split("-")[-1],
                           leg_type="moneyline_yes")
                legs.append(leg)
            elif kind == "spread":
                leg = base_leg(m, "no", kind, sport, now)
                leg.update(team=fp.leg_team(leg), line=fnum(m.get("floor_strike")), leg_type="spread_no")
                legs.append(leg)
            elif kind == "game_total":
                leg = base_leg(m, "no", kind, sport, now)
                leg.update(line=fp.total_line_of(dict(leg, floor_strike=m.get("floor_strike"))),
                           leg_type="tail_total_no")
                floor = fp.TAIL_TOTAL_MIN_LINE.get(se.upper())
                if se.upper() == "KXNCAAMBTOTAL":
                    from research.live_snipe.college_game_lines import NCAAB_TOTAL_WATCH
                    if leg["line"] is None:
                        rej(m, "no", "game-total NO line unknown")
                        continue
                    leg.update(watch_item=True, watch_reason=NCAAB_TOTAL_WATCH)
                    legs.append(leg)
                    continue
                if floor is None:
                    rej(m, "no", "game-total NO on %s has no vetted extreme-tail rule" % se)
                    continue
                if leg["line"] is None or leg["line"] + 1e-9 < floor:
                    rej(m, "no", "game-total NO line %s below extreme-tail floor %s (never tighter rungs)"
                        % (leg["line"], floor))
                    continue
                legs.append(leg)
            elif kind == "team_total":
                for side in ("no", "yes"):
                    leg = base_leg(m, side, kind, sport, now)
                    leg.update(team=fp.leg_team(leg), line=fnum(m.get("floor_strike")),
                               leg_type="team_total_" + side)
                    legs.append(leg)
    kept = []
    for l in legs:
        a = l["side_ask"]
        if not (min_price <= a <= max_price):
            rejected.append({"ticker": l["ticker"], "side": l["side"], "reason": "price %.2f outside band" % a})
            continue
        if l["spread"] > max_spread + 1e-9:
            rejected.append({"ticker": l["ticker"], "side": l["side"], "reason": "spread %.2f > %.2f" % (l["spread"], max_spread)})
            continue
        kept.append(l)
    return kept, rejected


def _player_key(l):
    parts = l["ticker"].split("-")
    return (l["series"], parts[2] if len(parts) > 2 else l["ticker"], norm_name(l.get("player")))


def alternate_conflicts_retained(alt, pool) -> bool:
    """GB-213: an alternate rung contradicts the retained pool only when the SAME market
    ticker is already retained on the opposite side. A different contract side on another
    market in the same v2 unit (e.g. a moneyline YES next to spread NO rungs) is not a
    contradiction, and the ladder builder still takes one leg per unit."""
    side = alt.get("side")
    return any(o.get("ticker") == alt.get("ticker") and o.get("side") != side for o in pool)


def collapse_alternates(legs: list) -> tuple:
    """Keep one leg per player+stat (safest = highest side_ask, tie -> lower rung),
    one moneyline per game, one team-total per team+side, one spread NO per team,
    one game-total NO per game (prefer the extreme tail: highest line within 0.90-0.98)."""
    dropped = []
    groups: dict = {}
    from research.live_snipe.period_model import parse_period
    for l in legs:
        k = l["kind"]
        per = parse_period(l.get("series") or str(l.get("ticker") or "").split("-")[0]) or "FG"
        if k == "prot_prop":
            key = ("prop",) + _player_key(l)
        elif k == "moneyline":
            key = ("ml", l["game_key"], per)
        elif k == "team_total":
            key = ("tt", l["game_key"], l.get("team"), l["side"], per)
        elif k == "spread":
            key = ("sp", l["game_key"], l.get("team"), per)
        elif k == "game_total":
            key = ("gt", l["game_key"], per)
        else:
            key = ("x", l["ticker"], l["side"])
        groups.setdefault(key, []).append(l)
    out = []
    for key, g in groups.items():
        if key[0] == "gt":
            def score(l):
                a = l["side_ask"]
                in_band = 0.90 <= a <= 0.985
                return (in_band, (l.get("line") or 0) if in_band else a, a)
            g = sorted(g, key=score, reverse=True)
        elif key[0] == "prop":
            g = sorted(g, key=lambda l: (-l["side_ask"], l.get("rung") or 0, l["ticker"]))
        else:
            # safest rung that is still <= 0.98 (avoid 0.99 legs that add ~nothing but risk)
            g = sorted(g, key=lambda l: (-(l["side_ask"] if l["side_ask"] <= 0.98 else 0.98 - (l["side_ask"] - 0.98)),
                                        l["ticker"]))
        out.append(g[0])
        for l in g[1:]:
            dropped.append({"ticker": l["ticker"], "side": l["side"], "reason": "alternate rung; kept %s %s" % (g[0]["ticker"], g[0]["side"]),
                            "stage": "collapse"})
    return out, dropped


def dedupe_same_game(legs: list) -> tuple:
    """Placer dedupe (dupes, max 1 total/team-total NO per game, max 1 spread NO per team)
    plus: drop a team-total YES that contradicts a kept game-total NO in the same game is NOT
    a conflict (both can win), but drop team-total NO when the same team's team-total YES
    is kept only if lines cross; keep it simple and drop the lower-probability one when the
    same team has both sides. Also at most one moneyline-equivalent per game: if a moneyline
    YES and a spread NO on the OTHER team both exist, keep both (they are positively related)
    but drop a spread NO on the same team as the moneyline favourite when it is weaker."""
    # Pool stage: dedupe exact (ticker, side) duplicates only; ticket-level logical & opposite-lean
    # conflicts are enforced by leg_policy_v2._conflicts() / fast_parlay_placer.dedupe_conflicts()
    # AFTER mandatory_model_gate so a rejected prop never pre-emptively drops a valid total/spread.
    seen_ts, kept, dropped = set(), [], []
    for l in legs:
        k = (l.get("ticker"), l.get("side"))
        if k in seen_ts:
            dropped.append({"ticker": l.get("ticker"), "side": l.get("side"), "reason": "duplicate ticker+side", "stage": "dedupe"})
            continue
        seen_ts.add(k)
        kept.append(l)
    by_team: dict = {}
    for l in kept:
        if l["kind"] == "team_total":
            by_team.setdefault((l["game_key"], l.get("team")), []).append(l)
    drop_ids = set()
    for key, g in by_team.items():
        sides = {l["side"] for l in g}
        if len(sides) > 1:
            yes = [l for l in g if l["side"] == "yes"][0]
            no = [l for l in g if l["side"] == "no"][0]
            if (yes.get("line") or 0) >= (no.get("line") or 0):
                loser = min(g, key=lambda l: l["side_ask"])
                drop_ids.add(id(loser))
                dropped.append({"ticker": loser["ticker"], "side": loser["side"],
                                "reason": "same team team-total YES/NO crossing conflict", "stage": "dedupe"})
    # game-total NO plus team-total YES in same game: correlated but not contradictory; keep both.
    return [l for l in kept if id(l) not in drop_ids], dropped


# ---------------------------------------------------------------- model probabilities
def _latest_prediction_files(slate_dates: list) -> dict:
    """sport -> {date: newest prediction file for that date}."""
    files: dict = {}
    for sport in ("nba", "nhl", "nfl", "cfb", "mlb", "ncaab"):
        for d in slate_dates:
            cands = glob.glob(str(PRED_DIR / ("%s_%s*.json" % (sport, d.isoformat()))))
            cands = [c for c in cands if not Path(c).name.startswith(("games", "%s_games_" % sport))
                     and not c.endswith(".provenance.json")]
            if cands:
                files.setdefault(sport, {})[d.isoformat()] = max(cands, key=os.path.getmtime)
    return files


def load_models(slate_dates: list) -> dict:
    models: dict = {}
    for sport, by_date in _latest_prediction_files(slate_dates).items():
        key = "ncaaf" if sport == "cfb" else sport
        for d, path in by_date.items():
            try:
                data = json.loads(Path(path).read_text())
            except Exception:
                continue
            players = data.get("players") or {}
            idx = {}
            if isinstance(players, dict):
                for k, p in players.items():
                    idx[norm_name(p.get("display") or k)] = p
            models.setdefault(key, {})[d] = {"path": str(Path(path).relative_to(REPO_ROOT)),
                                            "generated": data.get("generated"), "players": idx,
                                            "injuries_asof": data.get("injuries_asof") or data.get("fetched_at")}
    return models


def leg_date(leg: Mapping[str, Any]) -> Optional[str]:
    tok = event_date_token(leg.get("event_ticker") or leg.get("ticker"))
    if not tok:
        return None
    try:
        return "%04d-%02d-%02d" % (2000 + int(tok[:2]), MONTHS[tok[2:5]], int(tok[5:7]))
    except Exception:
        return None


def _model_for_leg(leg, models):
    by_date = models.get(leg["sport"].lower()) or {}
    d = leg_date(leg)
    if d in by_date:
        return by_date[d]
    return None


def _pmf_ge(pmf, rung: float) -> Optional[float]:
    if not pmf:
        return None
    k = int(math.ceil(rung - 1e-9))
    if k <= 0:
        return 1.0
    if k >= len(pmf):
        return 0.0
    return float(sum(pmf[k:]))


def _quantile_gt(q, x: float) -> Optional[float]:
    """q: 99 quantile values at levels 0.01..0.99. Return P(X > x)."""
    if not q:
        return None
    n = len(q)
    levels = [(i + 1) / (n + 1) for i in range(n)]
    if x <= q[0]:
        return 1.0 - levels[0] * max(0.0, x / q[0]) if q[0] > 0 else 1.0 - levels[0]
    if x >= q[-1]:
        return max(0.0, (1.0 - levels[-1]) * 0.5)
    for i in range(n - 1):
        if q[i] <= x <= q[i + 1]:
            if q[i + 1] == q[i]:
                cdf = levels[i + 1]
            else:
                cdf = levels[i] + (levels[i + 1] - levels[i]) * (x - q[i]) / (q[i + 1] - q[i])
            return float(1.0 - cdf)
    return None


def _rare_prop(leg: Mapping[str, Any], mdl: Mapping[str, Any], stat_code: str) -> Optional[dict]:
    """GB-216: NBA steals/blocks/stocks/double-double from the rare-stat sidecar."""
    try:
        from research.live_snipe import rare_prop_model as rpm
    except Exception:  # noqa: BLE001
        return None
    day = leg_date(leg)
    if not day:
        return None
    rp = rpm.lookup(day).get(norm_name(leg.get("player")))
    if not rp:
        return None
    base = mdl["players"].get(norm_name(leg.get("player"))) or {}
    status = str(base.get("injury_status") or base.get("injury_effective_status") or "")
    common = {"model_source": "data/predictions/rare/nba_rare_%s.json" % day,
              "model_generated": mdl.get("generated") or rp.get("_generated"),
              "injury_status": status or None,
              "injury_fetched_at": base.get("injury_fetched_at") or mdl.get("injuries_asof"),
              "projected_minutes": base.get("projected_minutes"), "game_tip_utc": base.get("game_tip_utc")}
    side = str(leg.get("side") or "yes").lower()
    if stat_code == "2D":
        py = ((rp.get("markets") or {}).get("player_double_double") or {}).get("p_yes")
        if py is None:
            return None
        val = float(py) if side == "yes" else 1.0 - float(py)
        return dict(common, model_p=round(min(max(val, 0.0), 1.0), 4), model_market="player_double_double",
                    model_method="rolling_rate", model_mean=None)
    mk = {"STL": "player_steals", "BLK": "player_blocks", "STOCK": "player_stocks"}[stat_code]
    m = (rp.get("markets") or {}).get(mk) or {}
    rung = leg.get("rung")
    if rung is None or not m.get("pmf"):
        return None
    val = _pmf_ge(m["pmf"], rung)
    if val is None:
        return None
    if side != "yes":
        val = 1.0 - val
    return dict(common, model_p=round(min(max(val, 0.0), 1.0), 4), model_market=mk,
                model_method="nb_rolling", model_mean=m.get("mean"))


def model_prob_for_prop(leg: Mapping[str, Any], models: Mapping[str, Any]) -> Optional[dict]:
    sport = leg["sport"].lower()
    mdl = _model_for_leg(leg, models)
    se = leg["series"]
    body = se[2:]
    for p in ("NCAAF", "NBA", "NHL", "NFL", "MLB"):
        if body.startswith(p):
            body = body[len(p):]
            break
    stat_code = body.replace("PROT", "")
    if not mdl:
        if sport == "nba" and stat_code in ("STL", "BLK", "STOCK", "2D"):
            return _rare_prop(leg, {"players": {}}, stat_code)
        return None
    mk = PROP_STAT.get(stat_code) or {"STOCK": "player_stocks"}.get(stat_code)
    if sport == "nba" and stat_code in ("STL", "BLK", "STOCK", "2D"):
        rare = _rare_prop(leg, mdl, stat_code)
        if rare:
            return rare
    if not mk:
        return None
    p = mdl["players"].get(norm_name(leg.get("player")))
    if not p:
        return None
    status = str(p.get("injury_status") or p.get("injury_effective_status") or "")
    m = (p.get("markets") or {}).get(mk)
    if not m:
        return None
    rung = leg.get("rung")
    if rung is None:
        return None
    if m.get("pmf"):
        val = _pmf_ge(m["pmf"], rung)
        method = "pmf"
    elif m.get("quantiles"):
        val = _quantile_gt(m["quantiles"], rung - 0.5)
        method = "quantiles"
    else:
        return None
    if val is None:
        return None
    return {"model_p": round(min(max(val, 0.0), 1.0), 4), "model_market": mk, "model_method": method,
            "model_source": mdl["path"], "model_generated": mdl.get("generated") or rp.get("_generated"),
            "injury_status": status or None, "injury_fetched_at": p.get("injury_fetched_at") or mdl.get("injuries_asof"),
            "projected_minutes": p.get("projected_minutes"), "game_tip_utc": p.get("game_tip_utc"),
            "model_mean": m.get("mean")}


# ---------------------------------------------------------------- sharp probabilities
def _curl_json(url: str, dest: Path, timeout=40) -> Optional[Any]:
    import subprocess
    tmp = dest.with_suffix(".tmp")
    r = subprocess.run(["curl", "-sS", "-m", str(timeout), "-o", str(tmp), "-w", "%{http_code}", url],
                       capture_output=True, text=True)
    if r.stdout.strip() == "200" and tmp.exists():
        os.replace(tmp, dest)
        try:
            return json.loads(dest.read_text())
        except Exception:
            return None
    if tmp.exists():
        tmp.unlink()
    return None


def load_sharp_payloads(sports: Iterable[str], cache_dir: Path, *, max_age_min=20.0, allow_fetch=True,
                       prop_max_age_min=720.0) -> tuple:
    """Game odds (h2h/spreads/totals incl. alternates) per sport, cached. Reuses any fresh
    cached payload found under cache_dir or known Dabble odds caches."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = os.environ.get("ODDS_API_KEY")
    payloads, info = {}, {"sources": {}, "fetched": 0, "errors": []}
    search_dirs = [cache_dir, Path("/tmp/dab_v2_test/odds_cache")] + [Path(p) for p in sorted(glob.glob("/tmp/dab_v2_test/*/odds_cache"))]
    for sport in sports:
        sk = ODDS_SPORT.get(sport)
        if not sk:
            continue
        dest = cache_dir / ("game_%s.json" % sport)
        fresh = dest.exists() and (time.time() - dest.stat().st_mtime) < max_age_min * 60
        if not fresh and allow_fetch and key:
            url = ("https://api.the-odds-api.com/v4/sports/%s/odds?regions=us,eu&markets=h2h,spreads,totals"
                   "&oddsFormat=decimal&apiKey=%s" % (sk, key))
            if _curl_json(url, dest) is not None:
                info["fetched"] += 1
        if dest.exists():
            try:
                payloads[sport] = {"game": json.loads(dest.read_text()),
                                   "age_min": round((time.time() - dest.stat().st_mtime) / 60, 1)}
                info["sources"][sport] = str(dest)
            except Exception:
                pass
        props = []
        for d in search_dirs:
            for p in sorted(glob.glob(str(d / ("props_%s_*.json" % sport)))):
                try:
                    props.append({"path": p, "age_min": round((time.time() - os.path.getmtime(p)) / 60, 1),
                                  "data": json.loads(Path(p).read_text())})
                except Exception:
                    continue
        newest: dict = {}
        for pr in props:
            bn = os.path.basename(pr["path"])
            if bn not in newest or pr["age_min"] < newest[bn]["age_min"]:
                newest[bn] = pr
        props = [pr for pr in newest.values() if pr["age_min"] <= prop_max_age_min]
        if props:
            payloads.setdefault(sport, {})["props"] = props
            info.setdefault("prop_caches", {})[sport] = [{"path": pr["path"], "age_min": pr["age_min"]} for pr in props]
    return payloads, info


def _devig_two_way(a: float, b: float) -> float:
    ia, ib = 1.0 / a, 1.0 / b
    return ia / (ia + ib)


def build_sharp_game_index(payloads: Mapping[str, Any]) -> dict:
    """sport -> list of events with devigged markets."""
    idx: dict = {}
    for sport, rec in payloads.items():
        game = rec.get("game")
        if not isinstance(game, list):
            continue
        evs = []
        for ev in game:
            e = {"home": ev.get("home_team"), "away": ev.get("away_team"),
                 "commence": ev.get("commence_time"), "h2h": {}, "spreads": {}, "totals": {},
                 "age_min": rec.get("age_min")}
            for b in ev.get("bookmakers") or []:
                bk = b.get("key")
                mk = {m.get("key"): m for m in b.get("markets") or []}
                h = mk.get("h2h")
                if h:
                    prices = {o.get("name"): o.get("price") for o in h.get("outcomes") or []}
                    if e["home"] in prices and e["away"] in prices and min(prices.values()) > 1:
                        e["h2h"].setdefault(e["home"], {})[bk] = _devig_two_way(prices[e["home"]], prices[e["away"]])
                        e["h2h"].setdefault(e["away"], {})[bk] = _devig_two_way(prices[e["away"]], prices[e["home"]])
                sp = mk.get("spreads")
                if sp:
                    outs = {o.get("name"): o for o in sp.get("outcomes") or []}
                    if e["home"] in outs and e["away"] in outs:
                        for team, other in ((e["home"], e["away"]), (e["away"], e["home"])):
                            pt, po = outs[team].get("price"), outs[other].get("price")
                            if pt and po and pt > 1 and po > 1:
                                e["spreads"].setdefault((team, float(outs[team].get("point") or 0)), {})[bk] = _devig_two_way(pt, po)
                tt = mk.get("totals")
                if tt:
                    outs = {(o.get("name") or "").lower(): o for o in tt.get("outcomes") or []}
                    if "over" in outs and "under" in outs:
                        po, pu = outs["over"].get("price"), outs["under"].get("price")
                        if po and pu and po > 1 and pu > 1:
                            line = float(outs["over"].get("point") or 0)
                            e["totals"].setdefault(line, {"over": {}, "under": {}})
                            e["totals"][line]["over"][bk] = _devig_two_way(po, pu)
                            e["totals"][line]["under"][bk] = _devig_two_way(pu, po)
            evs.append(e)
        idx[sport] = evs
    return idx


def build_sharp_prop_index(payloads: Mapping[str, Any]) -> dict:
    idx: dict = {}
    stat_map = {
        "player_points": "player_points", "player_rebounds": "player_rebounds", "player_assists": "player_assists",
        "player_threes": "player_threes", "player_points_rebounds_assists": "player_points_rebounds_assists",
        "player_steals": "player_steals", "player_blocks": "player_blocks",
        "player_pass_yds": "player_pass_yds", "player_reception_yds": "player_reception_yds",
        "player_rush_yds": "player_rush_yds", "player_receptions": "player_receptions",
        "player_pass_tds": "player_pass_tds", "player_goals": "player_goals",
        "player_shots_on_goal": "player_shots_on_goal",
    }
    for sport, rec in payloads.items():
        for pr in rec.get("props") or []:
            d = pr["data"]
            for b in d.get("bookmakers") or []:
                for m in b.get("markets") or []:
                    base = m["key"][:-len("_alternate")] if m["key"].endswith("_alternate") else m["key"]
                    stat = stat_map.get(base)
                    if not stat:
                        continue
                    for o in m.get("outcomes") or []:
                        side = (o.get("name") or "").lower()
                        if side not in ("over", "under"):
                            continue
                        pt = fnum(o.get("point"))
                        price = fnum(o.get("price"))
                        if pt is None or not price or price <= 1:
                            continue
                        k = (sport, norm_name(o.get("description")), stat, pt)
                        idx.setdefault(k, {"over": {}, "under": {}, "age_min": pr["age_min"], "path": pr["path"]})
                        idx[k][side][b.get("key")] = price
    return idx


def consensus(per_book: Mapping[str, float]) -> Optional[tuple]:
    if not per_book:
        return None
    sharp = {k: v for k, v in per_book.items() if k in SHARP_BOOKS}
    major = {k: v for k, v in per_book.items() if k in MAJOR_BOOKS}
    use = sharp or major or dict(per_book)
    return round(statistics.median(use.values()), 4), ("sharp" if sharp else "major" if major else "all"), len(per_book)


def _team_match(kalshi_name: str, odds_name: str) -> bool:
    a, b = norm_name(kalshi_name), norm_name(odds_name)
    if not a or not b:
        return False
    if a == b or b.endswith(" " + a) or a in b.split() or b.startswith(a + " "):
        return True
    # Kalshi abbreviations: 'Los Angeles C' / 'Los Angeles L', 'New York J', 'St Louis'
    ta, tb = a.split(), b.split()
    if len(ta) >= 2 and len(tb) >= 2 and len(ta[-1]) == 1 and tb[-1].startswith(ta[-1]) and ta[:-1] == tb[:len(ta) - 1]:
        return True
    return False


def attach_sharp(leg: dict, game_idx: Mapping[str, list], prop_idx: Mapping, team_names: Mapping) -> None:
    sport = leg["sport"].lower()
    if leg["kind"] == "prot_prop":
        se = leg["series"][2:]
        for p in ("NCAAF", "NBA", "NHL", "NFL", "MLB"):
            if se.startswith(p):
                se = se[len(p):]
                break
        stat = PROP_STAT.get(se.replace("PROT", ""))
        rung = leg.get("rung")
        if not stat or rung is None:
            return
        line = rung - 0.5
        rec = prop_idx.get((sport, norm_name(leg.get("player")), stat, line))
        if not rec:
            return
        per = {}
        for bk, dec in rec["over"].items():
            o = rec["under"].get(bk)
            if o:
                per[bk] = _devig_two_way(dec, o)
        method = "devig_two_way"
        if not per:
            # Alternate ladders are often quoted Over-only. Estimate the hold from the same
            # player+stat two-way lines and remove half of it from the one-sided implied.
            holds = []
            for (sp2, pl2, st2, ln2), r2 in prop_idx.items():
                if sp2 == sport and pl2 == norm_name(leg.get("player")) and st2 == stat:
                    for bk, dec in r2["over"].items():
                        o = r2["under"].get(bk)
                        if o:
                            holds.append(1.0 / dec + 1.0 / o - 1.0)
            hold = statistics.median(holds) if holds else 0.06
            for bk, dec in rec["over"].items():
                per[bk] = min(0.995, (1.0 / dec) / (1.0 + hold / 2.0))
            method = "one_sided_over_hold_adj"
        c = consensus(per)
        if c:
            leg.update(sharp_p=c[0], sharp_tier=c[1], sharp_books=c[2], sharp_age_min=rec["age_min"],
                       sharp_source="odds_api_props:" + method)
        return
    evs = game_idx.get(sport) or []
    code = leg["game_key"]
    m = re.match(r"^\d{2}[A-Z]{3}\d{2}(?:\d{4})?(.*)$", code)
    teams_blob = m.group(1) if m else code
    # identify the two teams of this game via moneyline team names
    names = team_names.get((sport, code)) or {}
    if len(names) < 2:
        return
    match = None
    for e in evs:
        hits = sum(1 for nm in names.values() if _team_match(nm, e["home"]) or _team_match(nm, e["away"]))
        if hits >= 2:
            match = e
            break
    if not match:
        return
    leg["sharp_commence_utc"] = match.get("commence")
    from research.live_snipe.period_model import is_live_period_series, parse_period
    if parse_period(leg.get("series") or str(leg.get("ticker") or "").split("-")[0]) is not None:
        if is_live_period_series(leg.get("series") or str(leg.get("ticker") or "").split("-")[0]) and leg.get("model_p") is None:
            try:
                from research.live_snipe.game_line_model import game_model_lookup
                gl = game_model_lookup(leg)
                if gl and gl.get("model_p") is not None:
                    leg["model_p"] = gl["model_p"]
                    leg["model_generated"] = gl.get("generated")
                    leg["model_source"] = gl.get("source")
            except Exception:
                pass
        return

    def odds_team(code_):
        nm = names.get(code_)
        if not nm:
            return None
        for t in (match["home"], match["away"]):
            if _team_match(nm, t):
                return t
        return None

    if leg["kind"] == "moneyline":
        t = odds_team(leg.get("team"))
        c = consensus(match["h2h"].get(t) or {}) if t else None
        if c:
            leg.update(sharp_p=c[0], sharp_tier=c[1], sharp_books=c[2], sharp_source="odds_api_h2h",
                       sharp_age_min=match["age_min"])
    elif leg["kind"] == "game_total" and leg["side"] == "no":
        line = leg.get("line")
        if line is None or not match["totals"]:
            return
        if line in match["totals"]:
            c = consensus(match["totals"][line]["under"])
            method = "exact_line"
        else:
            main = min(match["totals"], key=lambda x: abs(x - statistics.median(match["totals"].keys())))
            c0 = consensus(match["totals"][main]["under"])
            if not c0:
                return
            c = (round(normal_tail_under(main, line, sport, c0[0]), 4), c0[1], c0[2])
            method = "normal_shift_from_main_%.1f" % main
        if c:
            leg.update(sharp_p=c[0], sharp_tier=c[1], sharp_books=c[2], sharp_source="odds_api_totals:" + method,
                       sharp_age_min=match["age_min"])
    elif leg["kind"] == "team_total":
        line = leg.get("line")
        t = odds_team(leg.get("team"))
        if line is None or not t or not match["totals"]:
            return
        main = min(match["totals"], key=lambda x: abs(x - statistics.median(match["totals"].keys())))
        c0 = consensus(match["totals"][main]["over"])
        if not c0:
            return
        p_over_main = c0[0]
        sd_t = TOTAL_SD.get(sport, 14.0)
        mu_game = main + sd_t * _phi_inv(p_over_main)
        share = 0.5
        ml = consensus(match["h2h"].get(t) or {})
        if ml:
            margin = MARGIN_SD.get(sport, 12.0) * _phi_inv(ml[0])  # expected margin for team t
            share = min(0.8, max(0.2, 0.5 + margin / (2.0 * max(mu_game, 1e-6))))
        mu_team = mu_game * share
        sd_team = sd_t / math.sqrt(2)
        p_over = 1 - _phi((float(line) - mu_team) / sd_team)
        p = p_over if leg["side"] == "yes" else 1 - p_over
        leg.update(sharp_p=round(p, 4), sharp_tier=c0[1], sharp_books=c0[2],
                   sharp_source="odds_api_derived_team_total:main_%.1f" % main,
                   sharp_age_min=match["age_min"])
    elif leg["kind"] == "spread" and leg["side"] == "no":
        # NO on 'TEAM wins by over L' = TEAM fails to cover -L = opponent +L
        t = odds_team(leg.get("team"))
        line = leg.get("line")
        if not t or line is None or not match["spreads"]:
            return
        key = (t, -float(line))
        if key in match["spreads"]:
            c = consensus(match["spreads"][key])
            if c:  # probability TEAM covers -L; NO wins when it does not
                leg.update(sharp_p=round(1 - c[0], 4), sharp_tier=c[1], sharp_books=c[2],
                           sharp_source="odds_api_spreads:exact", sharp_age_min=match["age_min"])
        else:
            ml = consensus(match["h2h"].get(t) or {})
            if ml:
                # margin model: P(margin_team > line) approximated from ML via sport sd
                p_no = 1 - normal_margin_cover(ml[0], float(line), sport)
                leg.update(sharp_p=round(p_no, 4), sharp_tier=ml[1], sharp_books=ml[2],
                           sharp_source="odds_api_spreads:ml_margin_model", sharp_age_min=match["age_min"])


TOTAL_SD = {"nba": 18.0, "ncaab": 16.0, "nfl": 13.5, "ncaaf": 16.0, "nhl": 2.2, "mlb": 4.3}
MARGIN_SD = {"nba": 12.0, "ncaab": 11.0, "nfl": 13.5, "ncaaf": 15.5, "nhl": 2.3, "mlb": 3.0}


def _phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def _phi_inv(p):
    # Acklam approximation
    p = min(max(p, 1e-6), 1 - 1e-6)
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    pl = 0.02425
    if p < pl:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > 1 - pl:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


def normal_tail_under(main_line: float, alt_line: float, sport: str, p_under_main: float) -> float:
    """Shift a devigged main-line under probability to an alternate line with a normal model."""
    sd = TOTAL_SD.get(sport, 14.0)
    mu = main_line - sd * _phi_inv(p_under_main)
    return _phi((alt_line - mu) / sd)


def normal_margin_cover(p_win: float, line: float, sport: str) -> float:
    """P(team wins by more than `line`) from its devigged moneyline probability."""
    sd = MARGIN_SD.get(sport, 12.0)
    mu = sd * _phi_inv(p_win)
    return 1 - _phi((line - mu) / sd)


def team_name_index(markets_by_series: Mapping[str, list]) -> dict:
    idx: dict = {}
    for se, ms in markets_by_series.items():
        if market_kind(se) != "moneyline":
            continue
        sport = series_sport(se) or ("ncaab" if is_ncaab_series(se) else None)
        for m in ms:
            code = m["ticker"].split("-")[-1]
            gk = fp.game_key(m["ticker"], m.get("event_ticker"))
            nm = m.get("yes_sub_title") or ""
            idx.setdefault((sport, gk), {})[code] = nm
    return idx



# ---------------------------------------------------------------- extreme tail-total NO vetting (BP-88)
TAIL_CTX_CACHE = "tail_ctx_cache.json"
TAIL_CTX_MAX_AGE_S = 6 * 3600


def _consensus_from_sharp_index(game_idx: Mapping[str, list]) -> dict:
    """sport -> [{'home','away','total','spread'}] using the main total line (over p closest to 0.5)."""
    out: dict = {}
    for sport, evs in game_idx.items():
        rows = []
        for e in evs:
            totals = e.get("totals") or {}
            if not totals:
                continue
            def bal(line):
                c = consensus(totals[line]["over"])
                return abs((c[0] if c else 0.5) - 0.5)
            main = min(totals, key=lambda x: (bal(x), x))
            spread = None
            h = consensus(e["h2h"].get(e["home"]) or {}) if e.get("h2h") else None
            if h:
                spread = round(h[0], 4)
            rows.append({"home": e.get("home"), "away": e.get("away"), "total": float(main),
                         "home_win_p": spread})
        out[sport] = rows
    return out


def load_tail_context(dates: list, out_dir: Path) -> tuple:
    """Fast local BP-88 context (goalies, xG, refs, NBA pace). The slow parquet consensus
    loader is skipped; consensus totals come from the sharp odds payloads instead.
    Cached to out_dir for TAIL_CTX_MAX_AGE_S."""
    cache = Path(out_dir) / TAIL_CTX_CACHE
    key = [d.isoformat() for d in dates]
    try:
        if cache.exists() and time.time() - cache.stat().st_mtime < TAIL_CTX_MAX_AGE_S:
            c = json.loads(cache.read_text())
            if c.get("dates") == key:
                return c["ctx"], "cache"
    except Exception:
        pass
    from research.live_snipe import tail_total_boosters as tb
    ctx = {
        "goalie_confirmations": tb.load_nhl_goalie_confirmations(dates),
        "goalie_roles": tb.load_goalie_roles(dates),
        "xg_data": tb.load_evolving_hockey_xg(dates),
        "ref_data": tb.load_nhl_referee_crews(dates),
        "nba_context": tb.load_nba_context(dates),
    }
    try:
        write_json(cache, {"dates": key, "ctx": ctx})
    except Exception:
        pass
    return ctx, "loaded"


def vet_tail_total_legs(legs: list, game_idx: Mapping[str, list], team_names: Mapping, ctx: Mapping) -> tuple:
    """Mark game-total NO legs tail_vetted True/False via tail_total_boosters (BP-88).
    model_p for the check = leg model_p, else sharp_p (devigged / tail-shifted consensus)."""
    from research.live_snipe import tail_total_boosters as tb
    cons_idx = _consensus_from_sharp_index(game_idx)
    kept, dropped = [], []
    for l in legs:
        if l.get("kind") != "game_total":
            kept.append(l)
            continue
        if fp.series_of(l.get("ticker")) == "KXNCAAMBTOTAL" and l.get("side") == "no":
            from research.live_snipe.college_game_lines import NCAAB_TOTAL_WATCH
            l.update(watch_item=True, watch_reason=NCAAB_TOTAL_WATCH)
            kept.append(l)
            continue
        sport = l["sport"].lower()
        names = team_names.get((sport, l["game_key"])) or {}
        match = None
        for row in cons_idx.get(sport) or []:
            if len(names) >= 2 and sum(1 for nm in names.values()
                                       if _team_match(nm, row["home"]) or _team_match(nm, row["away"])) >= 2:
                match = row
                break
        probe = dict(l)
        if probe.get("model_p") is None and probe.get("sharp_p") is not None:
            probe["model_p"] = probe["sharp_p"]
            l["tail_model_p_source"] = "sharp_p"
        elif probe.get("model_p") is not None:
            l["tail_model_p_source"] = "model_p"
        consensus_map = None
        if match:
            consensus_map = {sport: {}}
            # key by the tail_total_boosters game identity when derivable; also pass on the leg
            probe["consensus_total"] = match["total"]
            l["consensus_total"] = match["total"]
        kw = dict(ctx)
        try:
            v = tb.evaluate_tail_total_booster(probe, **kw)
            ok, reasons = bool(v.ok), list(v.reasons)
        except Exception as exc:
            ok, reasons = False, ["tail_vet_error: %s: %s" % (type(exc).__name__, exc)]
        if match is None:
            ok = False
            reasons.append("consensus_total_unmatched (fail-closed)")
        l["tail_vetted"] = ok
        l["tail_vet_reasons"] = reasons
        if ok:
            l["leg_type"] = "tail_total_no"
            kept.append(l)
        else:
            dropped.append({"ticker": l["ticker"], "side": l["side"], "reasons": reasons, "stage": "tail_vet"})
    return kept, dropped

def combine_probs(leg: dict) -> None:
    mp, sp = leg.get("model_p"), leg.get("sharp_p")
    if mp is not None and sp is not None:
        leg["best_p"], leg["prob_source"] = round(0.5 * mp + 0.5 * sp, 4), "model+sharp"
    elif sp is not None:
        leg["best_p"], leg["prob_source"] = sp, "sharp"
    elif mp is not None:
        leg["best_p"], leg["prob_source"] = mp, "model"
    else:
        leg["best_p"], leg["prob_source"] = None, "NO_MODEL_P"
        leg["market_implied_p"] = round(leg["side_ask"], 4)
    leg["rank_p"] = round(leg_rank_p(leg), 4)


# ---------------------------------------------------------------- ladder + output
def leg_rank_p(l: Mapping[str, Any]) -> float:
    """Ranking probability: trust structured best_p when present, blended with price;
    otherwise use the side ask (market-implied)."""
    bp = l.get("best_p")
    a = l.get("side_ask") or 0
    if l.get("phase") == "live":
        return a
    if bp is None:
        return a
    return 0.5 * bp + 0.5 * a


def build_rungs(pool: list) -> dict:
    ordered = sorted(pool, key=lambda l: (-leg_rank_p(l), -l["side_ask"], l["ticker"]))
    targets = {100: 220.0, 250: 650.0, 500: 1600.0}
    rungs = {}
    for r in RUNGS:
        if r == 1000:
            rungs[r] = [dict(l) for l in ordered]
            continue
        chosen, p = [], 1.0
        for l in ordered:
            chosen.append(dict(l))
            p *= 1.0 / l["side_ask"]
            if len(chosen) >= 2 and p >= targets[r]:
                break
        rungs[r] = chosen
    return rungs


def posted(legs) -> Optional[float]:
    if not legs:
        return None
    p = 1.0
    for l in legs:
        p /= l["side_ask"]
    return round(p, 2)


def joint_p(legs) -> Optional[float]:
    ps = [l.get("best_p") if l.get("best_p") is not None else l["side_ask"] for l in legs]
    if not ps:
        return None
    return round(math.prod(ps), 6)


def strip_for_output(l: Mapping[str, Any]) -> dict:
    d = dict(l)
    d.pop("rules_secondary", None)
    return d


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=str))
    os.replace(tmp, path)


def placer_compatible(legs: list) -> list:
    """Subset that survives fast_parlay_placer standing rules."""
    out = []
    for l in legs:
        probs = fp.standing_rule_problems(dict(l, fetch_ok=True), min_price=0.80, max_price=0.99, max_spread=0.08)
        if not probs:
            out.append(l)
    return out


def no_high_tiebreak_candidates(markets_by_series: Mapping[str, list], pool: list, models: Mapping, now: datetime) -> list:
    """Separate protected NO-high alternatives; only the v2 tie-break may use them."""
    yes = [l for l in pool if l.get("kind") == "prot_prop" and l.get("side") == "yes"
           and l.get("sport") in ("NBA", "NHL") and (fnum(l.get("side_ask")) or 0) >= LEG_FLOOR]
    prices = {sp: [float(l["side_ask"]) for l in yes if l.get("sport") == sp] for sp in ("NBA", "NHL")}
    if not yes:
        return []
    best = {}
    for se, ms in markets_by_series.items():
        sp = (series_sport(se) or "").upper()
        if market_kind(se) != "prot_prop" or sp not in ("NBA", "NHL") or not prices[sp]:
            continue
        for m in ms:
            try:
                if m.get("status") not in ("active", "open"):
                    continue
                ask, bid = side_prices(m, "no")
                if not LEG_FLOOR <= ask <= 0.95 or bid <= 0 or ask - bid > 0.08 + 1e-9:
                    continue
                if not any(abs(ask - x) <= 0.02 + 1e-9 for x in prices[sp]):
                    continue
                leg = base_leg(m, "no", "prot_prop", sp, now)
                if fp.PROTECTED_RULE_TEXT not in leg["rules_secondary"]:
                    continue
                player, rung = prop_player_and_rung(m)
                if rung is None:
                    continue
                leg.update(player=player, rung=rung, leg_type="prot_no_high_tiebreak",
                           occurrence_utc=leg.get("start_utc"))
                mp = model_prob_for_prop(leg, models)
                if not mp:
                    continue
                leg.update(mp)
                mean, prob = fnum(leg.get("model_mean")), fnum(leg.get("model_p"))
                if mean is None or prob is None or rung - 0.5 <= mean or prob < LEG_FLOOR or prob < ask - 1e-9:
                    continue
                if sp == "NBA" and (fnum(leg.get("projected_minutes")) or 0) < 25:
                    continue
                # Keep multiple price levels so the placer can still find a close-price match.
                key = (_player_key(leg), int(round(ask * 100)))
                if key not in best or prob > best[key]["model_p"]:
                    best[key] = leg
            except (KeyError, TypeError, ValueError):
                continue
    return [strip_for_output(best[k]) for k in sorted(best)]


def run(args) -> dict:
    t0 = time.monotonic()
    now = now_pt()
    slate = datetime.fromisoformat(args.date).date() if args.date else now.date()
    dates = [slate] + ([slate + timedelta(days=1)] if args.include_next_day else [])
    tokens = [date_token(d) for d in dates]
    transport = GetOnly(args.req or default_req())
    scan = scan_markets(transport, tokens, include_ncaab=args.include_ncaab, workers=args.workers)
    t_scan = time.monotonic() - t0
    mbs = scan["markets_by_series"]
    cands, rejected = build_candidates(mbs, now, min_price=args.min_price, max_price=args.max_price,
                                       max_spread=args.max_spread, include_ncaab=args.include_ncaab)
    ncaab = [l for l in cands if l["sport"] == "NCAAB"]
    collapsed, drop_collapse = collapse_alternates(cands)
    retained_alternates = set()
    if not getattr(args, "all_rungs", False):
        # Give v2 the qualifying price band on every line, not only the previously safest rung.
        try:
            from research.live_snipe import leg_policy_v2 as _v2
            _pcfg = _v2.load_cfg()
        except (OSError, ValueError):
            _pcfg = {}
        if _pcfg.get("sweet_spot_preference", False):
            kept_ids = {id(l) for l in collapsed}
            extra = []
            remaining = []
            removed = {(d["ticker"], d.get("side")) for d in drop_collapse}
            for l in cands:
                ask = fnum(l.get("side_ask"))
                if (id(l) not in kept_ids and (l.get("ticker"), l.get("side")) in removed
                        and l.get("sport") in _pcfg.get("allowed_sports", [])
                        and ask is not None and _pcfg["min_ask"] - 1e-9 <= ask <= min(.95, _pcfg["max_ask"]) + 1e-9):
                    extra.append(l)
                    retained_alternates.add((l.get("ticker"), l.get("side")))
            for d in drop_collapse:
                if (d["ticker"], d.get("side")) not in retained_alternates:
                    remaining.append(d)
            collapsed = collapsed + extra
            drop_collapse = remaining
    if getattr(args, "all_rungs", False):  # leg policy v2 chooses the rung itself
        collapsed, drop_collapse = [l for l in cands if l["sport"] in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF")], []

    # Attach in-house college game-line probabilities and verified start times.
    from research.live_snipe import college_game_lines as cg
    college_starts = cg.StartTimes(REPO_ROOT)
    for l in collapsed:
        if cg.college_sport(l):
            m, err = cg.model(l, now=now)
            if m:
                l.update(model_p=m["model_p"], model_generated=m["generated"], model_source=m["source"])
            else:
                l["college_model_note"] = err
        if l.get("sport") in ("NCAAB", "NCAAF"):
            info = college_starts.get(l)
            if info:
                l["game_tip_utc"] = info["start"]
                l["start_utc"] = info["start"]
                if info.get("state") in ("in", "post") or datetime.fromisoformat(info["start"]) <= now:
                    l["phase"] = "live"


    # GB-216: refresh NBA rare-stat forecasts (steals/blocks/stocks/double-double) with every
    # pool rebuild, so they are fresh before the 4:30 AM and 3:25 PM ladders.
    try:
        from research.live_snipe import rare_prop_model as _rpm
        for _d in dates:
            _p = _rpm.OUT_DIR / ("nba_rare_%s.json" % _d.isoformat())
            if not _p.exists() or time.time() - _p.stat().st_mtime > 3 * 3600:
                _rpm.write(_d.isoformat())
    except Exception:  # noqa: BLE001
        pass
    models = load_models(dates)
    for l in collapsed:
        if l["kind"] == "prot_prop":
            mp = model_prob_for_prop(l, models)
            if mp:
                l.update(mp)
    for l in collapsed:
        l["occurrence_utc"] = l.get("start_utc")
    sports = sorted({l["sport"].lower() for l in collapsed})
    out_dir = Path(args.out_dir)
    cache = (OUT_DIR if out_dir.resolve() == (OUT_DIR / "all_rungs").resolve() else out_dir) / "odds_cache"
    payloads, sharp_info = load_sharp_payloads(sports, cache, max_age_min=args.odds_max_age_min,
                                               allow_fetch=not args.no_odds_fetch)
    game_idx = build_sharp_game_index(payloads)
    prop_idx = build_sharp_prop_index(payloads)
    tnames = team_name_index(mbs)
    for l in collapsed:
        attach_sharp(l, game_idx, prop_idx, tnames)
    game_commence: dict = {}
    for l in collapsed:
        if l.get("sharp_commence_utc"):
            game_commence.setdefault((l["sport"], l["game_key"]), l["sharp_commence_utc"])
    for l in collapsed:
        if not l.get("sharp_commence_utc"):
            c = game_commence.get((l["sport"], l["game_key"]))
            if not c:
                # fall back to the sharp event list by team names of this game
                names = tnames.get((l["sport"].lower(), l["game_key"])) or {}
                for e in game_idx.get(l["sport"].lower()) or []:
                    if len(names) >= 2 and sum(1 for nm in names.values() if _team_match(nm, e["home"]) or _team_match(nm, e["away"])) >= 2:
                        c = e.get("commence")
                        break
            if c:
                l["sharp_commence_utc"] = c
                game_commence.setdefault((l["sport"], l["game_key"]), c)
        st = parse_iso(l.get("sharp_commence_utc"))
        if st is not None:
            l["start_utc"] = st.isoformat()
            l["start_source"] = "odds_api_commence"
            l["phase"] = "live" if st <= now else "pregame"
        elif l.get("game_tip_utc") and l.get("sport") in ("NCAAB", "NCAAF"):
            l["start_source"] = "espn_schedule"
        else:
            l["start_source"] = "kalshi_occurrence_datetime(unreliable)"
        if l["phase"] == "live":
            # Pregame model / sharp snapshots are stale once a game is live: keep them for
            # reference but rank live legs by the live Kalshi price.
            stale = [k for k in ("model_p", "sharp_p") if l.get(k) is not None]
            if stale:
                l["prob_stale_pregame"] = True
            l["live_note"] = "model_p/sharp_p are pregame estimates (stale in live); rank_p uses live Kalshi price"
        combine_probs(l)

    # injury gate: drop props for players listed Out
    inj_drop = [l for l in collapsed if str(l.get("injury_status") or "").lower() in ("out", "injured reserve", "suspended")]
    collapsed = [l for l in collapsed if l not in inj_drop]
    # probability gate: drop legs whose structured probability is far below price band
    prob_drop = []
    kept = []
    for l in collapsed:
        bp = l.get("best_p")
        if bp is not None and bp < args.min_best_p:
            prob_drop.append({"ticker": l["ticker"], "side": l["side"], "reason": "best_p %.3f < %.2f" % (bp, args.min_best_p),
                              "stage": "prob_gate"})
        else:
            kept.append(l)
    tail_ctx_source = None
    drop_tail = []
    if any(l.get("kind") == "game_total" for l in kept):
        try:
            tail_ctx, tail_ctx_source = load_tail_context(dates, out_dir)
        except Exception as exc:
            tail_ctx, tail_ctx_source = {}, "error: %s" % exc
        kept, drop_tail = vet_tail_total_legs(kept, game_idx, tnames, tail_ctx)
    if getattr(args, "all_rungs", False):
        pool, drop_dedupe = kept, []
    elif retained_alternates:
        primary = [l for l in kept if (l.get("ticker"), l.get("side")) not in retained_alternates]
        alternates = [l for l in kept if (l.get("ticker"), l.get("side")) in retained_alternates]
        pool, drop_dedupe = dedupe_same_game(primary)
        rungs_primary = pool
        # Retain alternatives for v2, excluding sides that directly contradict a retained primary leg.
        seen_pool = {(l.get("ticker"), l.get("side")) for l in pool}
        opposite = {}
        for l in pool:
            opposite.setdefault(l.get("ticker"), set()).add(l.get("side"))
        for l in alternates:
            k = (l.get("ticker"), l.get("side"))
            if k in seen_pool:
                continue
            if opposite.get(l.get("ticker"), set()) - {l.get("side")}:
                continue
            # GB-213: an alternate rung is only a contradiction when the SAME market is
            # retained on the opposite side (checked above). Comparing contract sides across
            # a whole v2 unit dropped in-band spread NO rungs whenever the game's moneyline
            # YES was retained, and in-band team-total rungs whenever the other side of a
            # team total was retained, even though the ladder builder takes one leg per unit.
            # Every gate (85% floor, recal ask+fee, side-first, max ask, vetoes) still applies.
            pool.append(l)
            seen_pool.add(k)
    else:
        pool, drop_dedupe = dedupe_same_game(kept)
    pool.sort(key=lambda l: (-leg_rank_p(l), l["ticker"]))
    if getattr(args, "all_rungs", False):
        rungs = {}
    elif retained_alternates:
        # Prebuilt tickets keep their original one-rung construction.
        primary_pool = [l for l in pool if (l.get("ticker"), l.get("side")) not in retained_alternates]
        rungs = build_rungs(primary_pool)
    else:
        rungs = build_rungs(pool)
    compat = placer_compatible(pool)

    stamp = now.strftime("%Y%m%dT%H%M")
    generated = now.isoformat(timespec="seconds")
    n_struct = sum(1 for l in pool if l.get("prob_source") != "NO_MODEL_P")
    summary = {
        "generated_pt": generated, "slate_dates": [d.isoformat() for d in dates], "date_tokens": tokens,
        "mode": "dry_run_read_only", "kalshi_get_calls": transport.calls, "kalshi_non_get_calls": transport.non_get,
        "scan_s": round(t_scan, 2), "total_s": round(time.monotonic() - t0, 2),
        "eligible_events": scan["eligible_events"], "slate_events": scan["slate_events"],
        "series_scanned": scan["series"], "series_errors": scan["errors"],
        "markets_scanned": sum(len(v) for v in mbs.values()),
        "candidates_in_band": len(cands), "pool_legs": len(pool),
        "pool_by_type": _count(pool, "leg_type"), "pool_by_sport": _count(pool, "sport"),
        "pool_by_phase": _count(pool, "phase"),
        "structured_prob_legs": n_struct, "no_model_p_legs": len(pool) - n_struct,
        "prob_source_counts": _count(pool, "prob_source"),
        "model_p_legs": sum(1 for l in pool if l.get("model_p") is not None),
        "sharp_p_legs": sum(1 for l in pool if l.get("sharp_p") is not None),
        "model_files": {k: {d: {"path": v["path"], "generated": v["generated"]} for d, v in bd.items()}
                           for k, bd in models.items()},
        "sharp_info": sharp_info,
        "ncaab_team_legs_excluded": 0,
        "ncaab_legs_included": sum(1 for l in pool if l.get("sport") == "NCAAB"),
        "watch_items": [{"ticker": l["ticker"], "side": l["side"], "reason": l["watch_reason"]}
                        for l in pool if l.get("watch_item")],
        "dropped": {"collapse": len(drop_collapse), "dedupe": len(drop_dedupe), "prob_gate": len(prob_drop),
                    "injury_out": len(inj_drop), "price_or_rules": len(rejected)},
        "placer_compatible_legs": len(compat),
        "tail_vet_dropped": len(drop_tail), "tail_ctx_source": tail_ctx_source,
        "rungs": {str(r): {"legs": len(v), "posted_mult": posted(v), "joint_best_p": joint_p(v),
                          "prot_yes": sum(1 for l in v if l["kind"] == "prot_prop"),
                          "team_legs": sum(1 for l in v if l["kind"] != "prot_prop")}
                  for r, v in rungs.items()},
    }
    try:
        no_high_alts = no_high_tiebreak_candidates(mbs, pool, models, now)
    except Exception:
        # Optional alternatives must not prevent the normal pool from being written.
        no_high_alts = []
    latest = dict(summary, legs=[strip_for_output(l) for l in pool],
                  no_high_tiebreak_legs=no_high_alts,
                  dropped_detail={"dedupe": drop_dedupe, "prob_gate": prob_drop, "tail_vet": drop_tail,
                                  "injury_out": [{"ticker": l["ticker"]} for l in inj_drop]},
                  placer_command=("python3 research/live_snipe/fast_parlay_placer.py --leg-policy v2 "
                                  "--ladder 50,100,250,500,1000 --pool "
                                  "data/prewarm_pool/placer_compat_pool.json --dry-run"))
    if getattr(args, "all_rungs", False):
        cmd = ("python3 research/live_snipe/fast_parlay_placer.py --leg-policy v2 --ladder 50,100,250,500,1000 "
               "--pool %s/placer_compat_pool.json --dry-run" % out_dir)
        latest["placer_command"] = summary["placer_command"] = cmd
    write_json(out_dir / "latest_pool.json", latest)
    write_json(out_dir / ("pool_%s.json" % stamp), latest)
    try:
        from research.telemetry.background import queue_prewarm_pool
        queue_prewarm_pool(latest, mbs, cands, rejected, drop_collapse, inj_drop,
                           include_ncaab=args.include_ncaab)
    except Exception:
        pass
    for r, v in rungs.items():
        doc = {"rung": "%dX" % r, "generated_pt": generated, "n_legs": len(v), "posted_mult": posted(v),
               "joint_best_p": joint_p(v), "protected_picks": True, "paper_only": True,
               "legs": [strip_for_output(l) for l in v]}
        write_json(out_dir / ("rung_%dX.json" % r), doc)
    write_json(out_dir / "placer_compat_pool.json",
               {"generated_pt": generated, "note": "subset passing fast_parlay_placer standing rules",
                "legs": [strip_for_output(l) for l in compat], "no_high_tiebreak_legs": no_high_alts})
    if ncaab:
        write_json(out_dir / "ncaab_team_legs_separate.json", {"generated_pt": generated,
                                                             "legs": [strip_for_output(l) for l in ncaab]})
    return summary


def _count(legs, key):
    out: dict = {}
    for l in legs:
        out[str(l.get(key))] = out.get(str(l.get(key)), 0) + 1
    return dict(sorted(out.items()))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", default=None, help="slate date YYYY-MM-DD (default today PT)")
    ap.add_argument("--include-next-day", action="store_true", help="also include tomorrow's pregame slate")
    ap.add_argument("--include-ncaab", action=argparse.BooleanOptionalAction, default=True,
                    help="include men's NCAAB (default); --no-include-ncaab or --exclude-ncaab disables it")
    ap.add_argument("--exclude-ncaab", dest="include_ncaab", action="store_false")
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--min-price", type=float, default=0.80)
    ap.add_argument("--max-price", type=float, default=0.99)
    ap.add_argument("--max-spread", type=float, default=0.08)
    ap.add_argument("--min-best-p", type=float, default=0.70)
    ap.add_argument("--odds-max-age-min", type=float, default=20.0)
    ap.add_argument("--no-odds-fetch", action="store_true", help="use cached Odds API payloads only")
    ap.add_argument("--all-rungs", action="store_true", help="keep every rung for --leg-policy v2")
    ap.add_argument("--loop", action="store_true", help="refresh every --interval-min minutes")
    ap.add_argument("--interval-min", type=float, default=15.0)
    args = ap.parse_args(argv)
    args.req = None
    if args.all_rungs and Path(args.out_dir).resolve() == OUT_DIR.resolve():
        args.out_dir = str(OUT_DIR / "all_rungs")
    while True:
        s = run(args)
        print(json.dumps({k: s[k] for k in ("generated_pt", "date_tokens", "total_s", "markets_scanned", "pool_legs",
                                           "pool_by_type", "pool_by_sport", "pool_by_phase", "structured_prob_legs",
                                           "no_model_p_legs", "prob_source_counts", "placer_compatible_legs",
                                           "kalshi_get_calls", "kalshi_non_get_calls", "rungs")}, default=str))
        if not args.loop:
            return 0
        time.sleep(max(60.0, args.interval_min * 60))


if __name__ == "__main__":
    sys.exit(main())
