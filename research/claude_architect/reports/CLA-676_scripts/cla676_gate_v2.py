"""CLA-676 booster-engine gate v2 (research prototype, NEVER EXECUTED in the runner).

Research/shadow only. No network, no orders, no RFQs, no SQLite. Pure functions over
prewarm-pool leg dicts plus optional feeds (Kalshi orderbook quote, Odds API stamps,
ESPN status events). The leg probability is always the current tight Kalshi mid.

Parity targets (jq Stage V over the 88 pool builds, see README.md):
  verdict_v1 counts: ANCHOR 968, BOOSTER 1164, SHADOW 3197, FILLER 1668,
  BLOCK (PROT) 13293, HOLD (PROT) 643, HOLD (tail NO) 570.
  choose_booster_per_game with hysteresis=0 and "latest build wins" should reproduce
  77 switches over 50 games when fed the pool's kept legs in build order.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

SCHEMA = "cla676.booster_engine.live.v2"
PT = timezone(timedelta(hours=-8))  # December: PST, no DST

TAIL_NO_TYPES = {"team_total_no", "tail_total_no", "game_total_no"}
YES_ONLY_SERIES = {"KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE"}  # exact base series
CORE_LIVE_SPORTS = {"NBA", "NFL", "NHL", "NCAAF", "MLB"}  # NCAAB blocked on live tickets

WIDTH_MAX = 0.0401          # G1: width <= 4c (float guard)
PROT_MIN_ASK = 0.96         # G0
BOOSTER_MIN_ASK = 0.85
QUOTE_MAX_AGE_S = 60        # G1
BOOK_MAX_AGE_S = 600        # G2
BOOK_MAX_AGE_LAST_HOUR_S = 180
CACHE_PROXY_MAX_MIN = 20    # F_CACHE_FRESH_PROXY (flag only, never a pass)
ANCHOR_WINDOW_HOUR_PT = 8   # G1b
NEWS_WINDOW_S = 1200        # G4
G3_THRESHOLDS = {"NBA": 2.0, "NCAAF": 2.0, "NFL": 1.5, "NHL": 0.25, "MLB": 0.5}
REUSE_CAP = 3
UNIT_CAP_DOLLARS = 10.00
HYSTERESIS = 0.01           # G8


def family(leg: dict) -> str:
    lt = leg.get("leg_type")
    if lt == "prot_yes_floor":
        return "PROT_YES"
    if lt in TAIL_NO_TYPES:
        return "TAIL_TOTAL_NO"
    if lt == "team_total_yes":
        return "TOTAL_YES_FLOOR"
    if lt == "spread_no":
        return "ALT_SPREAD_NO"
    if lt == "moneyline_yes":
        return "ML_YES"
    return "OTHER"


def mid_of(ask: Optional[float], bid: Optional[float]) -> Optional[float]:
    if ask is None or bid is None:
        return None
    return (ask + bid) / 2.0


def _parse_utc(s: Optional[str]) -> Optional[float]:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s[:19]).replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


def lead_minutes(leg: dict, now_ts: float) -> Optional[int]:
    st = _parse_utc(leg.get("start_utc"))
    if st is None:
        return None
    return round((st - now_ts) / 60.0)


def verdict_v1(leg: dict, now_ts: float) -> dict:
    """Parity port of jq Stage V (CLA-643 v1 gate applied to one pool row)."""
    fam = family(leg)
    ask, bid, width = leg.get("side_ask"), leg.get("side_bid"), leg.get("spread")
    lead = lead_minutes(leg, now_ts)
    inj = leg.get("injury_status") or ""
    blk = []
    if leg.get("sport") == "NCAAB":
        blk.append("B_NCAAB")
    if fam == "PROT_YES" and (ask or 0) < PROT_MIN_ASK:
        blk.append("B_PROT_LT96")
    if fam == "PROT_YES" and leg.get("protected") is not True:
        blk.append("B_PROT_FLAG_FALSE")
    if leg.get("phase") != "pregame":
        blk.append("B_LIVE")
    if lead is not None and lead < 0:
        blk.append("B_STARTED")
    if "Out" in inj or "Doubtful" in inj:
        blk.append("B_OWN_STATUS")
    hld = []
    if (width if width is not None else 1) > WIDTH_MAX:
        hld.append("H_WIDE_GT4C")
    if ask is None or bid is None or bid == 0:
        hld.append("H_NO_TWO_SIDED")
    if blk:
        v = "BLOCK"
    elif hld:
        v = "HOLD"
    elif fam == "ALT_SPREAD_NO":
        v = "SHADOW"
    elif fam == "TAIL_TOTAL_NO" and ask >= BOOSTER_MIN_ASK:
        v = "BOOSTER"
    elif fam == "PROT_YES":
        v = "ANCHOR"
    else:
        v = "FILLER"
    return {"fam": fam, "mid": mid_of(ask, bid), "blk": blk, "hld": hld, "v": v, "lead": lead}


def game_day_pt(game_key: str) -> Optional[str]:
    """'26DEC27TBATL' -> '2026-12-27'. Only DEC tokens are needed for this slate window."""
    months = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
              "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}
    if not game_key or len(game_key) < 7 or game_key[2:5] not in months:
        return None
    return f"20{game_key[0:2]}-{months[game_key[2:5]]}-{game_key[5:7]}"


def anchor_window_open(build_ts: float, game_key: str) -> bool:
    """G1b: anchors are evaluated only from game-day builds at or after 08:00 PT."""
    b = datetime.fromtimestamp(build_ts, PT)
    return game_day_pt(game_key) == b.strftime("%Y-%m-%d") and b.hour >= ANCHOR_WINDOW_HOUR_PT


@dataclass
class Feeds:
    quote_ts: Optional[float] = None            # Kalshi orderbook GET time
    book_last_update: Optional[float] = None    # Odds API bookmakers[].markets[].last_update (epoch)
    cons_total_now: Optional[float] = None
    cons_total_at_quote: Optional[float] = None
    commence_ts: Optional[float] = None         # Odds API commence_time (epoch)
    status_source: str = "none"                 # "espn_event" | "pool_label" | "none"
    own_status_evt: Optional[str] = None
    news_stamps: list = field(default_factory=list)  # ESPN Out stamps, 20+ min players, either team
    tickets_holding: int = 0
    unit_dollars: float = 0.0


def gate_leg_v2(leg: dict, now_ts: float, build_ts: float, f: Feeds) -> dict:
    base = verdict_v1(leg, now_ts)
    fam, mid = base["fam"], base["mid"]
    blk, hld = list(base["blk"]), list(base["hld"])
    flag = []
    # G0 recompute: start from Odds API commence, never pool phase / unreliable start
    started = f.commence_ts is not None and now_ts >= f.commence_ts
    if started and "B_STARTED" not in blk:
        blk.append("B_STARTED")
    if leg.get("start_source") != "odds_api_commence":
        flag.append("F_START_UNRELIABLE")
        if f.commence_ts is None:
            hld.append("H_NO_RELIABLE_START")
    series = (leg.get("series") or "").upper()
    if leg.get("side") == "no" and series in YES_ONLY_SERIES:
        blk.append("B_NO_ON_YES_ONLY")
    if leg.get("sport") not in CORE_LIVE_SPORTS and "B_NCAAB" not in blk:
        blk.append("B_NON_CORE")
    if f.tickets_holding >= REUSE_CAP:
        blk.append("B_REUSE_CAP")
    if f.unit_dollars >= UNIT_CAP_DOLLARS:
        blk.append("B_UNIT_CAP_SWITCH_PLAYER")  # switch player; never a tighter rung
    # G1 quote age
    if f.quote_ts is None or now_ts - f.quote_ts > QUOTE_MAX_AGE_S:
        hld.append("H_REQUOTE")
    # G1b anchor window
    if fam == "PROT_YES" and not anchor_window_open(build_ts, leg.get("game_key", "")):
        hld.append("H_TOO_EARLY_FOR_ANCHOR")
    team_leg = fam in ("TAIL_TOTAL_NO", "TOTAL_YES_FLOOR", "ALT_SPREAD_NO")
    lead = base["lead"]
    if team_leg:
        # G2 book stamp: fail closed; cache age is a flag only
        if f.book_last_update is None:
            hld.append("H_NO_BOOK_STAMP")
            sa = leg.get("sharp_age_min")
            if sa is not None and sa <= CACHE_PROXY_MAX_MIN:
                flag.append("F_CACHE_FRESH_PROXY")
        else:
            limit = BOOK_MAX_AGE_LAST_HOUR_S if (lead is not None and lead <= 60) else BOOK_MAX_AGE_S
            if now_ts - f.book_last_update > limit:
                hld.append("H_BOOK_STALE")
            # G3 adverse move after the Kalshi quote -> re-quote (not a veto)
            thr = G3_THRESHOLDS.get(leg.get("sport"))
            if (thr is not None and f.cons_total_now is not None and f.cons_total_at_quote is not None
                    and f.quote_ts is not None and f.book_last_update > f.quote_ts):
                sign = 1.0 if leg.get("side") == "no" else -1.0
                if sign * (f.cons_total_now - f.cons_total_at_quote) >= thr:
                    hld.append("H_ADVERSE_BOOK_MOVE")
    # G4 news window from ESPN events only
    if f.status_source != "espn_event":
        flag.append("F_LABEL_ONLY_STATUS")
        if fam == "PROT_YES":
            hld.append("H_NO_STATUS_SOURCE")
    else:
        if fam == "PROT_YES" and (f.own_status_evt or "") in ("Out", "Doubtful"):
            blk.append("B_OWN_STATUS")
        recent = [s for s in f.news_stamps if 0 <= now_ts - s <= NEWS_WINDOW_S]
        if recent and (f.quote_ts is None or f.quote_ts < max(recent) + NEWS_WINDOW_S):
            hld.append("H_NEWS_WINDOW")
    if leg.get("side_ask") is not None and leg["side_ask"] > 0.985:
        flag.append("F_MAKER_RISK_99C")
    if fam == "ALT_SPREAD_NO":
        flag.append("F_SHADOW_ONLY_FAMILY")
    blk, hld = sorted(set(blk)), sorted(set(hld))
    if blk:
        v = "BLOCK"
    elif hld:
        v = "HOLD_REQUOTE"
    elif fam == "ALT_SPREAD_NO":
        v = "SHADOW_ONLY"
    elif fam == "TAIL_TOTAL_NO" and (leg.get("side_ask") or 0) >= BOOSTER_MIN_ASK:
        v = "ELIGIBLE_BOOSTER"
    elif fam == "PROT_YES":
        v = "ELIGIBLE_ANCHOR"
    else:
        v = "ELIGIBLE_FILLER"
    return {"fam": fam, "mid": mid, "p_leg": mid, "block": blk, "hold": hld,
            "flag": sorted(set(flag)), "verdict": v, "lead_min": lead}


def _rank_key(c: dict):
    return (-(c.get("mid") or 0.0), c.get("width") or 1.0, c.get("ticker") or "")


def choose_booster_per_game(candidates: Iterable[dict], incumbents: dict,
                            hysteresis: float = HYSTERESIS) -> dict:
    """G8: one booster per game_key. candidates: eligible rows with game_key, ticker, side,
    mid, width. incumbents: game_key -> 'ticker:side' from the previous build or wave.
    Returns game_key -> {'pick': row, 'switch': bool, 'switch_dmid': float|None}."""
    by_game: dict = {}
    for c in candidates:
        by_game.setdefault(c["game_key"], []).append(c)
    out = {}
    for gk, rows in by_game.items():
        rows = sorted(rows, key=_rank_key)
        best = rows[0]
        inc_id = incumbents.get(gk)
        inc = next((r for r in rows if f"{r['ticker']}:{r['side']}" == inc_id), None)
        if inc is not None and (best.get("mid") or 0) < (inc.get("mid") or 0) + hysteresis:
            out[gk] = {"pick": inc, "switch": False, "switch_dmid": None}
        else:
            sw = inc_id is not None and f"{best['ticker']}:{best['side']}" != inc_id
            dm = None
            if sw and inc is not None:
                dm = (best.get("mid") or 0) - (inc.get("mid") or 0)
            out[gk] = {"pick": best, "switch": sw, "switch_dmid": dm}
    return out


class HoldTracker:
    """F3: first HOLD build -> first later ELIGIBLE build, per ticker:side."""

    def __init__(self):
        self.open: dict = {}
        self.pairs: list = []

    def observe(self, key: str, build_ts: float, verdict: str, mid: Optional[float]):
        if verdict.startswith("HOLD"):
            self.open.setdefault(key, (build_ts, mid))
        elif verdict.startswith("ELIGIBLE") and key in self.open:
            t0, m0 = self.open.pop(key)
            self.pairs.append({"key": key, "hold_start_ts": t0, "release_ts": build_ts,
                               "hold_wait_min": (build_ts - t0) / 60.0,
                               "release_dmid": None if (mid is None or m0 is None) else mid - m0})


def shadow_row_v2(leg: dict, g: dict, build_id: str, build_ts: float, build_fetched: bool,
                  f: Feeds, g8: Optional[dict] = None, wave_id: Optional[str] = None) -> dict:
    return {
        "schema": SCHEMA, "build_id": build_id, "build_ts": build_ts, "build_fetched": build_fetched,
        "ticker": leg.get("ticker"), "side": leg.get("side"), "sport": leg.get("sport"),
        "game_key": leg.get("game_key"), "leg_type": leg.get("leg_type"), "fam": g["fam"],
        "ask": leg.get("side_ask"), "bid": leg.get("side_bid"), "width": leg.get("spread"),
        "mid": g["mid"], "p_leg": g["p_leg"], "lead_min": g["lead_min"],
        "sharp_p": leg.get("sharp_p"), "sharp_source": leg.get("sharp_source"),
        "sharp_age_min": leg.get("sharp_age_min"), "book_stamp": f.book_last_update,
        "game_day_pt": game_day_pt(leg.get("game_key", "")),
        "anchor_window_open": anchor_window_open(build_ts, leg.get("game_key", "")),
        "start_source": leg.get("start_source"),
        "start_reliable": leg.get("start_source") == "odds_api_commence",
        "status_source": f.status_source, "own_status_evt": f.own_status_evt,
        "booster_incumbent": None if not g8 else g8.get("incumbent"),
        "booster_switch": None if not g8 else g8.get("switch"),
        "switch_dmid": None if not g8 else g8.get("switch_dmid"),
        "wave_id": wave_id, "wave_locked": wave_id is not None,
        "tickets_holding": f.tickets_holding, "unit_dollars": f.unit_dollars,
        "block": g["block"], "hold": g["hold"], "flag": g["flag"], "verdict": g["verdict"],
        "outcome": None, "graded_ts": None,
    }
