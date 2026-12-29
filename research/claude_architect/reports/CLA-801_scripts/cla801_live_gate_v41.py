"""CLA-801 live gate v4.1: CLA-774 v4 live layer on the CLA-729 v3 leg gate, fixed.

UNEXECUTED research prototype (python3 needs approval in this runner, so the
tests in test_cla801_live_gate_v41.py were desk-checked, not run). It mirrors
the jq stage-2 program in README.md (p3_v4_gate_by_snapshot.jsonl), which DID
run on all 103 prewarm pool snapshots (Dec 26 19:19 to Dec 28 11:40 PT).

Research only: never places orders, never sends or accepts RFQs, never opens
any database, never reads secrets. Stdlib only.

Fixes versus CLA-774 cla774_live_gate_v4.py (see DEFECTS_CLA774_PORT.md):
  * gate() is pure: it returns a new Verdict and never mutates the Leg, so a
    placement re-gate cannot inherit stale codes from the build gate.
  * H_QUOTE_STALE applies at stage="place" only; at stage="build" the quote is
    the pool scan itself (the pool has no per-leg quote stamp).
  * NHL goalie hold has a release input (goalies_confirmed) and a time proxy
    (pool generated at or after 14:30 PT on the game's PT date).
  * "Active" is a cleared status for both the listed rule and the change rule.
  * Sharp staleness is build-level (minutes since the last snapshot with
    sharp_info.fetched > 0), because per-leg sharp_age_min is 0.0 or null on
    every pool leg (cache mtime, CLA-635).
  * Every ladder rung has a finite posted target, so no rung is "feasible" by
    default.

PT is taken as fixed UTC-8 (PST), as in the jq stage. Valid for the December
slates studied; revisit before March DST.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable, List, Optional, Sequence, Tuple

SCHEMA_LEG = "cla801.leg_gate.v41"
SCHEMA_TICKET = "cla801.ticket.v41"

CORE = frozenset({"NBA", "NFL", "NHL", "MLB", "NCAAF"})   # NCAAB blocked for live tickets
CLEAR_INJURY = frozenset({None, "", "Not listed", "Active"})
TRUSTED_START = frozenset({"odds_api_commence", "espn"})
PROP_KINDS = frozenset({"prot_prop", "player_prop"})
DEFAULT_FLOOR = 0.90
MAX_QUOTE_AGE_MIN = 20.0            # S1, placement only
SHARP_MAX_AGE_MIN = 40.0            # S3, build-level sharp age
EARLY_BUILD_HOURS = 8.0             # S2 flag
NHL_RELEASE_PT = "14:29"            # proxy: generated PT time string > "14:29" means 14:30 or later
PT_OFFSET_S = 8 * 3600
PLAYER_CAP = 1
GAME_CAP = 2
EPS = 0.0001

# Ladder targets: rung (advertised multiplier) -> posted multiplier needed
# (CLA-774: 100x needs about 220x posted at observed fill haircuts).
LADDER_TARGETS: Tuple[Tuple[int, float], ...] = (
    (50, 110.0), (100, 220.0), (250, 650.0), (500, 1600.0), (1000, 3400.0))


def parse_epoch(x) -> Optional[float]:
    """Epoch seconds from an epoch number or an ISO string with Z or +HH:MM offset."""
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip()
    if len(s) < 19:
        return None
    s = s.replace(" ", "T", 1)
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def pt_date(epoch: Optional[float]) -> Optional[str]:
    if epoch is None:
        return None
    return datetime.fromtimestamp(epoch - PT_OFFSET_S, tz=timezone.utc).strftime("%Y-%m-%d")


def jq_round(x: float) -> int:
    """jq round: half away from zero (Python round is half-to-even)."""
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


@dataclass(frozen=True)
class Leg:
    ticker: str
    side: str
    kind: str
    sport: str
    game_key: str
    ask: float
    bid: float
    phase: str = "pregame"
    start_utc: Optional[object] = None          # epoch or ISO string
    start_source: Optional[str] = None
    injury_status: Optional[str] = None
    injury_status_at_build: Optional[str] = None
    prob_source: Optional[str] = None
    goalies_confirmed: Optional[bool] = None    # None -> use the 14:30 PT proxy
    quote_ts: Optional[float] = None            # epoch of the orderbook GET behind ask/bid
    block_override: Optional[bool] = None       # compact fixture rows carry a precomputed block flag
    player_key_override: Optional[str] = None

    @property
    def key(self) -> str:
        return self.ticker + ":" + self.side

    @property
    def mid(self) -> float:
        return (self.ask + self.bid) / 2.0

    @property
    def width(self) -> float:
        return self.ask - self.bid

    @property
    def is_prop(self) -> bool:
        return self.kind in PROP_KINDS

    @property
    def player_key(self) -> Optional[str]:
        if self.player_key_override is not None:
            return self.player_key_override
        if not self.is_prop:
            return None
        parts = self.ticker.split("-")
        return parts[2] if len(parts) > 2 else self.ticker

    @property
    def start_epoch(self) -> Optional[float]:
        return parse_epoch(self.start_utc)


@dataclass(frozen=True)
class Ctx:
    now: float                                  # epoch seconds
    gen_pt: str                                 # pool generated time, PT, "YYYY-MM-DDTHH:MM..."
    sharp_age_build_min: Optional[float] = None
    stage: str = "build"                        # "build" or "place"
    floor: float = DEFAULT_FLOOR


@dataclass(frozen=True)
class Verdict:
    leg: Leg
    verdict: str                                # BLOCK | HOLD_REQUOTE | DEMOTE | ELIGIBLE
    block: Tuple[str, ...] = ()
    hold: Tuple[str, ...] = ()
    flag: Tuple[str, ...] = ()
    quote_age_min: Optional[float] = None
    hours_to_start: Optional[float] = None

    # convenience passthroughs so capped()/ceilings accept Verdicts
    @property
    def key(self) -> str:
        return self.leg.key

    @property
    def ask(self) -> float:
        return self.leg.ask

    @property
    def mid(self) -> float:
        return self.leg.mid

    @property
    def width(self) -> float:
        return self.leg.width

    @property
    def player_key(self) -> Optional[str]:
        return self.leg.player_key

    @property
    def game_key(self) -> str:
        return self.leg.game_key

    @property
    def kind(self) -> str:
        return self.leg.kind

    @property
    def code(self) -> str:
        return {"BLOCK": "B", "HOLD_REQUOTE": "H", "DEMOTE": "D", "ELIGIBLE": "E"}[self.verdict]


def sharp_age_by_snapshot(snapshots: Sequence[dict]) -> List[Optional[int]]:
    """Minutes since the last snapshot (inclusive) with fetched > 0, in time order.

    Each snapshot needs "T" (epoch) and "fetched" (sharp_info.fetched). Returns
    ages aligned with the input sorted by T; None before the first fetch.
    """
    out: List[Optional[int]] = []
    last: Optional[float] = None
    for s in sorted(snapshots, key=lambda r: r["T"]):
        if (s.get("fetched") or 0) > 0:
            last = s["T"]
        out.append(None if last is None else jq_round((s["T"] - last) / 60.0))
    return out


def _blocks(leg: Leg, ctx: Ctx) -> List[str]:
    if leg.block_override is not None:
        return ["B_PRECOMPUTED"] if leg.block_override else []
    a, w, F = leg.ask, leg.width, ctx.floor
    st = leg.start_epoch
    b: List[str] = []
    if leg.phase != "pregame" or (st is not None and ctx.now > st - 1):
        b.append("B_INGAME")
    if leg.sport not in CORE:
        b.append("B_NONCORE_OR_NCAAB")
    if w > 0.0801:
        b.append("B_WIDE_GT8C")
    if a > 0.9901:
        b.append("B_ASK_GT99")
    if F - EPS > a:
        b.append("B_ASK_BELOW_FLOOR")
    if leg.kind == "prot_prop" and leg.side == "yes" and (0.9599 > a or w > 0.0401):
        b.append("B_PROT_YES_LT96_OR_GT4C")
    if leg.is_prop and leg.side == "no":
        b.append("B_PLAYER_NO_CEILING")
    if leg.kind == "player_prop" and leg.side == "yes":
        b.append("B_YES_PROP_NOT_PROT")
    return b


def _norm_inj(s: Optional[str]) -> str:
    return "CLEAR" if s in CLEAR_INJURY else str(s)


def nhl_released(leg: Leg, ctx: Ctx) -> bool:
    if leg.goalies_confirmed is not None:
        return bool(leg.goalies_confirmed)
    return ctx.gen_pt[11:16] > NHL_RELEASE_PT and pt_date(leg.start_epoch) == ctx.gen_pt[0:10]


def gate(leg: Leg, ctx: Ctx) -> Verdict:
    """Pure v4.1 gate. Never mutates `leg`."""
    b = _blocks(leg, ctx)
    h: List[str] = []
    if leg.sport == "NHL" and not nhl_released(leg, ctx):
        h.append("H_NHL_GOALIES_UNCONFIRMED")
    if leg.injury_status not in CLEAR_INJURY:
        h.append("H_INJURY_LISTED")
    if (ctx.stage == "place" and leg.injury_status_at_build is not None
            and _norm_inj(leg.injury_status_at_build) != _norm_inj(leg.injury_status)):
        h.append("H_INJURY_CHANGED")
    if leg.start_source not in TRUSTED_START:
        h.append("H_START_UNTRUSTED")
    sage = ctx.sharp_age_build_min
    if leg.prob_source == "sharp" and (sage is None or sage > SHARP_MAX_AGE_MIN):
        h.append("H_SHARP_STALE")
    qts = leg.quote_ts if leg.quote_ts is not None else (ctx.now if ctx.stage == "build" else None)
    qage = None if qts is None else (ctx.now - qts) / 60.0
    if ctx.stage == "place" and (qage is None or qage > MAX_QUOTE_AGE_MIN):
        h.append("H_QUOTE_STALE")

    st = leg.start_epoch
    hts = None if st is None else (st - ctx.now) / 3600.0
    f: List[str] = []
    dem = ctx.floor - EPS > leg.mid
    if dem and not b:
        f.append("F_ASK_ONLY_ADMIT")
    if not b and leg.width > 0.0501:
        f.append("F_WIDE_5_8C")
    if ctx.stage == "build" and hts is not None and hts > EARLY_BUILD_HOURS:
        f.append("F_EARLY_BUILD_REGATE_AT_PLACEMENT")

    if b:
        v = "BLOCK"
    elif h:
        v = "HOLD_REQUOTE"
    elif dem:
        v = "DEMOTE"
    else:
        v = "ELIGIBLE"
    return Verdict(leg=leg, verdict=v, block=tuple(b), hold=tuple(h), flag=tuple(f),
                   quote_age_min=qage, hours_to_start=hts)


def tau(x) -> float:
    return math.log(x.mid) / math.log(x.ask)


def capped(items: Iterable, key=None, n: Optional[int] = None,
           player_cap: int = PLAYER_CAP, game_cap: int = GAME_CAP,
           excluded_players: Iterable[str] = ()) -> list:
    """Greedy pick in `key` order (stable): <= player_cap props per player, <= game_cap legs per game.

    A capped player is skipped (switch player), never replaced by another rung of the same player.
    """
    seq = list(items) if key is None else sorted(items, key=key)
    per_p = {p: player_cap for p in excluded_players}
    per_g: dict = {}
    out = []
    for x in seq:
        if n is not None and len(out) >= n:
            break
        pk = x.player_key
        if pk is not None and per_p.get(pk, 0) >= player_cap:
            continue
        if per_g.get(x.game_key, 0) >= game_cap:
            continue
        if pk is not None:
            per_p[pk] = per_p.get(pk, 0) + 1
        per_g[x.game_key] = per_g.get(x.game_key, 0) + 1
        out.append(x)
    return out


def kalshi_key(x):
    return (tau(x), -x.mid)


def dabble_key(x):
    return (-x.mid, x.width)


def ticket_stats(legs: Sequence) -> dict:
    if not legs:
        return {"n": 0, "n_games": 0, "posted": 1.0, "fair_mid": 1.0, "p_win_mid": 1.0, "width_tax": 0.0}
    sla = sum(math.log(x.ask) for x in legs)
    slm = sum(math.log(x.mid) for x in legs)
    return {"n": len(legs), "n_games": len({x.game_key for x in legs}),
            "posted": math.exp(-sla), "fair_mid": math.exp(-slm), "p_win_mid": math.exp(slm),
            "width_tax": sla - slm, "tickers": [x.key for x in legs]}


def eligible(verdicts: Iterable[Verdict]) -> List[Verdict]:
    return [v for v in verdicts if v.verdict == "ELIGIBLE"]


def kalshi_ceiling(verdicts: Iterable[Verdict], include_nonblocked: bool = False) -> dict:
    pool = [v for v in verdicts if (v.verdict != "BLOCK" if include_nonblocked else v.verdict == "ELIGIBLE")]
    return ticket_stats(capped(pool, key=kalshi_key))


def rung_check(ceiling_posted: float, target_posted: float) -> dict:
    ok = ceiling_posted >= target_posted
    return {"rung_feasible": ok, "code": None if ok else "RUNG_INFEASIBLE",
            "ceiling_posted": ceiling_posted, "target_posted": target_posted}


def ladder(verdicts: Iterable[Verdict], targets=LADDER_TARGETS) -> list:
    pool = capped(eligible(verdicts), key=kalshi_key)
    ceiling = ticket_stats(pool)["posted"]
    rows = []
    for rung, target in targets:
        chk = rung_check(ceiling, target)
        if not chk["rung_feasible"]:
            rows.append({"rung": rung, **chk})
            continue
        take, acc = [], 0.0
        for x in pool:
            take.append(x)
            acc -= math.log(x.ask)
            if math.exp(acc) >= target:
                break
        rows.append({"rung": rung, **chk, **ticket_stats(take)})
    return rows


def poisson_binomial_misses(ps: Sequence[float]) -> List[float]:
    """d[k] = P(exactly k misses) for independent hit probabilities ps."""
    d = [1.0]
    for p in ps:
        nd = [0.0] * (len(d) + 1)
        for k, v in enumerate(d):
            nd[k] += v * p
            nd[k + 1] += v * (1.0 - p)
        d = nd
    return d


def dabble16(verdicts: Iterable[Verdict]) -> dict:
    take = capped(eligible(verdicts), key=dabble_key, n=16)
    if len(take) < 16:
        return {"n": len(take), "shortfall": 16 - len(take), "code": "DABBLE16_SHORT"}
    ps = [x.mid for x in take]
    d = poisson_binomial_misses(ps)
    return {"n": 16, "n_games": len({x.game_key for x in take}), "p16_mid": d[0],
            "p_le1_miss": d[0] + d[1], "exp_miss": sum(1.0 - p for p in ps),
            "p16_ask": math.exp(sum(math.log(x.ask) for x in take)),
            "n_prot": sum(1 for x in take if x.kind == "prot_prop"),
            "tickers": [x.key for x in take], "code": None}


def regate_and_replace(picks: Sequence[Leg], fresh: Sequence[Verdict], n: int, mode: str = "kalshi") -> dict:
    """Re-gate built picks on fresh quotes; keep survivors; fill by switching player.

    picks: legs chosen at build. fresh: Verdicts from gate(stage="place") on re-fetched quotes.
    A pick whose fresh verdict is not ELIGIBLE (or is missing) is flipped; its player is excluded
    from the refill, so no tighter rung of the same player can replace it.
    """
    by_key = {v.key: v for v in fresh}
    kept, flipped = [], []
    for p in picks:
        v = by_key.get(p.key)
        (kept if v is not None and v.verdict == "ELIGIBLE" else flipped).append(v if v is not None else p)
    kept = capped(kept)                      # survivors still obey caps
    kept_keys = {x.key for x in kept}
    flipped_players = [x.player_key for x in flipped if x.player_key is not None]
    keyf = kalshi_key if mode == "kalshi" else dabble_key
    cands = sorted((v for v in eligible(fresh) if v.key not in kept_keys), key=keyf)
    # seed caps with kept legs, then refill
    per_g: dict = {}
    per_p: dict = {pk: PLAYER_CAP for pk in flipped_players}
    for x in kept:
        per_g[x.game_key] = per_g.get(x.game_key, 0) + 1
        if x.player_key is not None:
            per_p[x.player_key] = per_p.get(x.player_key, 0) + 1
    fill = []
    for x in cands:
        if len(kept) + len(fill) >= n:
            break
        pk = x.player_key
        if pk is not None and per_p.get(pk, 0) >= PLAYER_CAP:
            continue
        if per_g.get(x.game_key, 0) >= GAME_CAP:
            continue
        if pk is not None:
            per_p[pk] = per_p.get(pk, 0) + 1
        per_g[x.game_key] = per_g.get(x.game_key, 0) + 1
        fill.append(x)
    replaced_by = {f.key: (fill[i].key if i < len(fill) else None) for i, f in enumerate(flipped)}
    legs = list(kept) + fill
    return {"legs": legs, "kept": [x.key for x in kept], "flipped": [x.key for x in flipped],
            "replaced_by": replaced_by, "short": max(0, n - len(legs))}


def shadow_leg_row(v: Verdict, ctx: Ctx, verdict_at_build: Optional[str] = None,
                   replaced_by: Optional[str] = None) -> dict:
    leg = v.leg
    return {"schema": SCHEMA_LEG, "stage": ctx.stage, "pool_generated_pt": ctx.gen_pt,
            "quote_ts": leg.quote_ts, "quote_age_min": v.quote_age_min,
            "sharp_age_build_min": ctx.sharp_age_build_min, "hours_to_start": v.hours_to_start,
            "start_source": leg.start_source, "injury_status": leg.injury_status,
            "injury_status_at_build": leg.injury_status_at_build,
            "verdict_at_build": verdict_at_build, "verdict": v.verdict,
            "flipped": (verdict_at_build == "ELIGIBLE" and v.verdict != "ELIGIBLE") if verdict_at_build else False,
            "replaced_by": replaced_by, "block": list(v.block), "hold": list(v.hold), "flag": list(v.flag),
            "ticker": leg.ticker, "side": leg.side, "kind": leg.kind, "sport": leg.sport,
            "game_key": leg.game_key, "player_key": leg.player_key, "ask": leg.ask, "bid": leg.bid,
            "mid": leg.mid, "width": leg.width, "p_leg": leg.mid, "floor": ctx.floor}


def shadow_ticket_row(product: str, label: str, legs: Sequence, ctx: Ctx, rung: Optional[int] = None,
                      target_posted: Optional[float] = None, ceiling_posted_capped: Optional[float] = None,
                      n_flipped_replaced: int = 0, stake_usd: float = 0.0) -> dict:
    st = ticket_stats(legs)
    ps = [x.mid for x in legs]
    d = poisson_binomial_misses(ps) if ps else [1.0]
    ages = [x.quote_age_min for x in legs if isinstance(x, Verdict) and x.quote_age_min is not None]
    return {"schema": SCHEMA_TICKET, "product": product, "label": label, "rung": rung,
            "target_posted": target_posted, "ceiling_posted_capped": ceiling_posted_capped,
            "rung_feasible": None if target_posted is None or ceiling_posted_capped is None
            else ceiling_posted_capped >= target_posted,
            "n_legs": st["n"], "n_games": st["n_games"], "n_flipped_replaced": n_flipped_replaced,
            "max_quote_age_min": max(ages) if ages else None,
            "sharp_age_build_min": ctx.sharp_age_build_min, "posted": st["posted"],
            "fair_mid": st["fair_mid"], "p_win_mid": st["p_win_mid"],
            "exp_miss": sum(1.0 - p for p in ps), "p_le1_miss": d[0] + (d[1] if len(d) > 1 else 0.0),
            "stake_usd": float(stake_usd)}


# ---- compact fixture adapter (p3_pool_legs.jsonl rows) ----

def leg_from_compact(r: dict) -> Leg:
    ticker, side = r["t"].rsplit(":", 1)
    inj = None if r.get("inj") in (None, "null") else r["inj"]
    ss = None if r.get("ss") in (None, "null") else r["ss"]
    ps = None if r.get("ps") in (None, "null") else r["ps"]
    a, w = float(r["a"]), float(r["w"])
    return Leg(ticker=ticker, side=side, kind=r["k"], sport=r["sp"], game_key=r["gk"],
               ask=a, bid=round(a - w, 4), start_utc=r.get("st"), start_source=ss,
               injury_status=inj, prob_source=ps, block_override=bool(r["blk"]),
               player_key_override=r.get("pk"))


def gate_compact_snapshot(snap: dict, sharp_age_build_min: Optional[float]) -> List[Verdict]:
    ctx = Ctx(now=float(snap["T"]), gen_pt=snap["gen"], sharp_age_build_min=sharp_age_build_min,
              stage="build", floor=DEFAULT_FLOOR)
    return [gate(leg_from_compact(r), ctx) for r in snap["L"]]


def verdict_counts(vs: Iterable[Verdict]) -> dict:
    c = {"E": 0, "D": 0, "H": 0, "B": 0}
    for v in vs:
        c[v.code] += 1
    return c
