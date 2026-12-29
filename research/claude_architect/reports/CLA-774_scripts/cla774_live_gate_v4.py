"""CLA-774 live/sharp layer v4 on top of the CLA-729 v3 leg gate.

UNEXECUTED research prototype (python3 is not available to this runner).
It mirrors the jq logic in README.md (N4/N5/N6) plus the timing rules in
report section 4. It never places orders, sends RFQs or touches any database.
Schema: cla774.leg_select.v4 (one row per leg per re-fetch).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable, Optional

CORE = {"NBA", "NFL", "NHL", "MLB", "NCAAF"}          # NCAAB excluded from live tickets
CLEAR_INJURY = {"Not listed", "Active", None, ""}      # v4 fix: Active no longer holds
MAX_VERDICT_AGE_MIN = 20.0                             # S1 (N5: 96.7% ELIG stable <= 20 min)
REBUILD_IF_BUILT_HOURS_BEFORE_TIP = 8.0                # S2 (N1: flips 8.6-11.8% beyond 8 h)
SHARP_MAX_AGE_MIN = 40.0                               # S3 (pool fetch cadence ~30-40 min)
NEWS_HOLD_MIN = 20.0                                   # I3 (CLA-765 L2)
TRUSTED_START = {"odds_api_commence", "espn"}          # CLA-649 Kalshi fallback start trap
PLAYER_CAP, GAME_CAP, NHL_GAME_CAP = 1, 2, 2


def _ts(s: Optional[str]) -> Optional[float]:
    if not s or len(s) < 19:
        return None
    return datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


@dataclass
class Leg:
    ticker: str
    side: str
    kind: str
    sport: str
    game_key: str
    ask: float
    bid: float
    phase: str = "pregame"
    start_utc: Optional[str] = None
    start_source: Optional[str] = None
    injury_status: Optional[str] = None
    injury_status_at_build: Optional[str] = None
    quote_ts: Optional[float] = None          # epoch of the orderbook GET behind ask/bid
    sharp_fetch_ts: Optional[float] = None    # epoch of the Odds API fetch behind any sharp input
    uses_sharp_input: bool = False            # booster vetting relied on sharp/tail context
    last_news_ts: Optional[float] = None      # newest player/teammate news epoch from the feed
    news_in_snapshot: bool = True             # news already reflected in our injury snapshot
    block: list = field(default_factory=list)
    hold: list = field(default_factory=list)
    flag: list = field(default_factory=list)
    verdict: str = ""

    @property
    def mid(self) -> float:
        return (self.ask + self.bid) / 2.0

    @property
    def width(self) -> float:
        return self.ask - self.bid

    @property
    def is_prop(self) -> bool:
        return self.kind in ("prot_prop", "player_prop")

    @property
    def player_key(self) -> Optional[str]:
        return self.ticker.split("-")[2] if self.is_prop else None


def gate(leg: Leg, floor: float, now: float) -> Leg:
    """v3 blocks (CLA-729 section 3.2) + v4 timing, injury and sharp rules."""
    a, m, w = leg.ask, leg.mid, leg.width
    st = _ts(leg.start_utc)
    b = leg.block
    if leg.phase != "pregame" or (st is not None and now >= st):
        b.append("B_INGAME")
    if leg.sport not in CORE:
        b.append("B_NONCORE_OR_NCAAB")
    if w > 0.0801:
        b.append("B_WIDE_GT8C")
    if a > 0.9901:
        b.append("B_ASK_GT99")
    if floor - 0.0001 > a:
        b.append("B_ASK_BELOW_FLOOR")
    if leg.kind == "prot_prop" and leg.side == "yes" and (0.9599 > a or w > 0.0401):
        b.append("B_PROT_YES_LT96_OR_GT4C")
    if leg.is_prop and leg.side == "no":
        b.append("B_PLAYER_NO_CEILING")
    if leg.kind == "player_prop" and leg.side == "yes":
        b.append("B_YES_PROP_NOT_PROT")

    h = leg.hold
    if leg.sport == "NHL":
        h.append("H_NHL_GOALIES_UNCONFIRMED")
    if leg.injury_status not in CLEAR_INJURY:
        h.append("H_INJURY_LISTED")
    if (leg.injury_status_at_build or "Not listed") != (leg.injury_status or "Not listed"):
        h.append("H_INJURY_CHANGED")
    if leg.quote_ts is None or (now - leg.quote_ts) / 60.0 > MAX_VERDICT_AGE_MIN:
        h.append("H_QUOTE_STALE")                       # S1: re-fetch before any verdict counts
    if leg.uses_sharp_input and (leg.sharp_fetch_ts is None or (now - leg.sharp_fetch_ts) / 60.0 > SHARP_MAX_AGE_MIN):
        h.append("H_SHARP_STALE")                       # S3: re-fetch Odds API for booster vetting
    if leg.last_news_ts is not None and not leg.news_in_snapshot and (now - leg.last_news_ts) / 60.0 < NEWS_HOLD_MIN:
        h.append("H_NEWS_IN_FLIGHT")                    # I3
    if leg.start_source not in TRUSTED_START:
        h.append("H_START_UNTRUSTED")

    if floor - 0.0001 > m and not b:
        leg.flag.append("F_ASK_ONLY_ADMIT")
    if w > 0.0501:
        leg.flag.append("F_WIDE_5_8C")
    if st is not None and (st - now) / 3600.0 > REBUILD_IF_BUILT_HOURS_BEFORE_TIP:
        leg.flag.append("F_EARLY_BUILD_REGATE_AT_PLACEMENT")  # S2

    if b:
        leg.verdict = "BLOCK"
    elif h:
        leg.verdict = "HOLD_REQUOTE"
    elif "F_ASK_ONLY_ADMIT" in leg.flag:
        leg.verdict = "DEMOTE"
    else:
        leg.verdict = "ELIGIBLE"
    return leg


def tau(leg: Leg) -> float:
    return math.log(leg.mid) / math.log(leg.ask)


def capped(legs: Iterable[Leg], key) -> list:
    """Greedy pick in `key` order: 1 prop per player, <= 2 legs per game; a capped player is skipped."""
    seen_p, per_g, out = set(), {}, []
    for leg in sorted(legs, key=key):
        pk = leg.player_key
        cap = NHL_GAME_CAP if leg.sport == "NHL" else GAME_CAP
        if (pk is not None and pk in seen_p) or per_g.get(leg.game_key, 0) >= cap:
            continue
        if pk is not None:
            seen_p.add(pk)
        per_g[leg.game_key] = per_g.get(leg.game_key, 0) + 1
        out.append(leg)
    return out


def ticket_stats(legs: list) -> dict:
    if not legs:
        return {"n": 0, "posted": 1.0, "fair_mid": 1.0, "p_win_mid": 1.0, "width_tax": 0.0}
    sla = sum(math.log(x.ask) for x in legs)
    slm = sum(math.log(x.mid) for x in legs)
    return {"n": len(legs), "posted": math.exp(-sla), "fair_mid": math.exp(-slm),
            "p_win_mid": math.exp(slm), "efficiency": math.exp(slm - sla), "width_tax": sla - slm}


def ladder(legs: list, targets=((100, 220.0), (250, 650.0), (500, 1600.0), (1000, None))) -> list:
    elig = [x for x in legs if x.verdict == "ELIGIBLE"]
    pool = capped(elig, key=lambda x: (tau(x), -x.mid, x.ticker))
    ceiling = ticket_stats(pool)["posted"]
    rows = []
    for rung, target in targets:
        if target is not None and ceiling < target:
            rows.append({"rung": rung, "rung_feasible": False, "ceiling_posted": ceiling, "code": "RUNG_INFEASIBLE"})
            continue
        take, acc = [], 0.0
        for x in pool:
            take.append(x)
            acc += -math.log(x.ask)
            if target is not None and math.exp(acc) >= target:
                break
        rows.append({"rung": rung, "rung_feasible": True, **ticket_stats(take)})
    return rows


def poisson_binomial_misses(ps: list) -> list:
    """d[k] = P(exactly k misses)."""
    d = [1.0]
    for p in ps:
        nd = [0.0] * (len(d) + 1)
        for k, v in enumerate(d):
            nd[k] += v * p          # hit: misses unchanged
            nd[k + 1] += v * (1 - p)
        d = nd
    return d


def dabble16(legs: list) -> dict:
    elig = [x for x in legs if x.verdict == "ELIGIBLE"]
    take = capped(elig, key=lambda x: (-x.mid, x.width, x.ticker))[:16]
    if len(take) < 16:
        return {"n": len(take), "shortfall": 16 - len(take), "code": "DABBLE16_SHORT"}
    ps = [x.mid for x in take]
    d = poisson_binomial_misses(ps)
    return {"n": 16, "games": len({x.game_key for x in take}), "p16_mid": d[0],
            "p16_ask": math.exp(sum(math.log(x.ask) for x in take)),
            "exp_miss": 16 - sum(ps), "p_le1_miss": d[0] + d[1]}


def shadow_row(leg: Leg, floor: float, now: float, pool_generated_pt: str) -> dict:
    return {"schema": "cla774.leg_select.v4", "pool_generated_pt": pool_generated_pt,
            "ticker": leg.ticker, "side": leg.side, "kind": leg.kind, "sport": leg.sport,
            "game_key": leg.game_key, "player_key": leg.player_key, "ask": leg.ask, "bid": leg.bid,
            "mid": leg.mid, "width": leg.width, "p_leg": leg.mid, "floor": floor,
            "quote_age_min": None if leg.quote_ts is None else (now - leg.quote_ts) / 60.0,
            "sharp_age_min": None if leg.sharp_fetch_ts is None else (now - leg.sharp_fetch_ts) / 60.0,
            "hours_to_start": None if _ts(leg.start_utc) is None else (_ts(leg.start_utc) - now) / 3600.0,
            "injury_status": leg.injury_status, "injury_status_at_build": leg.injury_status_at_build,
            "block": leg.block, "hold": leg.hold, "flag": leg.flag, "verdict": leg.verdict}
