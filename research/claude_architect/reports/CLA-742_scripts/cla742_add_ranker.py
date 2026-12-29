"""CLA-742 prototype G742: add ranking by multiplier efficiency, floored split display,
Protected Picks audit and settlement-completeness guard.

Research / shadow only. NOT EXECUTED in the CLA-742 session (python3 was refused there);
every number in the report comes from inline jq programs recorded in cla742_jq_stages.md.
Stdlib only. Never places, quotes or RFQs anything.

What changes relative to CLA-706 G706 (cla706_marginal_add.py):
  * decide() in G706 compares p_hat (tight mid) with need = ask^(1-e). Because mid <= ask < need,
    no leg can ever be ADD, and at e = 0.32 it REJECTs 97.8% of December placed legs (report §3).
    G742 keeps G706's BLOCK / REQUOTE gates, but replaces the accept/reject meter with a
    ranking by eta = kappa_hat - 1 + e, then fills legs greedily to Blaine's requested multiple.
  * Split display is floored: all-in P/A of a part is at least R_FLOOR = 1.05 (taker fee 1.069 x
    short-ticket quote/A ~0.98). The unfloored power law shows EV per $ above 1 (report §6.3).
  * Post-mortems must not read settlement n_missed unless graded_complete is True (report §4.2).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

SCHEMA_LEG = "cla742.add_rank.v1"
SCHEMA_TICKET = "cla742.ticket_audit.v1"

E_DEFAULT = 0.19          # Dec 26 fill slope (CLA-706 §2.3); display band uses E_LO/E_HI
E_LO, E_HI = 0.09, 0.415
R_FLOOR = 1.05            # minimum all-in P/A for any ticket or split part
VALID_MIN_BID = 0.30      # CLA-713 valid-book rule
VALID_MAX_WIDTH = 0.08
INVALID_BOOK_HAIRCUT = 0.01   # p_hat = ask - 1c when the book is not valid (CLA-706 convention)
PROT_YES_MIN_ASK = 0.96
DABBLE_LEGS = 16


@dataclass
class Cand:
    ticker: str
    side: str
    ask: float
    bid: float | None
    game: str
    entity: str
    cls: str                 # derived from the ticker by CLA-706 classify(); never a caller label
    blocked: list[str] = field(default_factory=list)   # G706 BLOCK / REQUOTE reasons, already computed


def p_hat(ask: float, bid: float | None) -> tuple[float, bool]:
    """Leg probability. Tight mid on a valid book, ask - 1c otherwise.

    Trap (report §2): on invalid books the pool 'mid' sits ~37c under the ask (bid near 0).
    Never use (ask + bid) / 2 when the book is not valid.
    """
    if bid is not None and bid >= VALID_MIN_BID and (ask - bid) <= VALID_MAX_WIDTH + 1e-9:
        return (ask + bid) / 2.0, True
    return ask - INVALID_BOOK_HAIRCUT, False


def kappa_hat(ask: float, p: float) -> float:
    """ln p / ln ask. 1.0 means the leg's probability cost equals its multiplier contribution."""
    if not (0.0 < p < 1.0 and 0.0 < ask < 1.0):
        return math.inf
    return math.log(p) / math.log(ask)


def eta(ask: float, p: float, e: float = E_DEFAULT) -> float:
    """EV-per-$ loss per unit of ln(multiplier) contributed by the leg.

    ln(EV per $) changes by -[ln(ask/p) + e*ln(1/ask)] when the leg is added; dividing by
    ln(1/ask) gives kappa_hat - 1 + e. Lower is better.
    """
    return kappa_hat(ask, p) - 1.0 + e


def add_cost(ask: float, p: float, e: float = E_DEFAULT) -> dict:
    spread = math.log(ask / p)
    markup = e * math.log(1.0 / ask)
    return {"spread_cost": spread, "markup_cost": markup, "total_cost": spread + markup}


def rank_and_build(cands: list[Cand], target_posted: float, floor_p: float,
                   e: float = E_DEFAULT, entity_cap: int = 1) -> tuple[list[dict], list[Cand]]:
    """Greedy build to Blaine's requested posted multiple.

    Order: legal legs with p_hat >= floor_p first, by eta ascending (ticker as tie-break), then
    nothing else: legs under the floor are never used to reach the target. If the target cannot be
    reached, the ticket is returned short and tagged TARGET_SHORT (Blaine decides).
    entity_cap = 1 implements 'switch player, never a tighter rung on the same player'.
    """
    rows, chosen = [], []
    need = math.log(target_posted)
    have = 0.0
    per_entity: dict[str, int] = {}
    scored = []
    for c in cands:
        p, valid = p_hat(c.ask, c.bid)
        tags = list(c.blocked)
        if c.cls == "PROT_YES" and c.ask < PROT_YES_MIN_ASK:
            tags.append("PROT_YES_UNDER_96C")          # belt and braces; G706 BLOCK covers it
        if p < floor_p:
            tags.append("UNDER_BLAINE_FLOOR")
        if not valid:
            tags.append("NO_VALID_BOOK")
        scored.append((c, p, valid, eta(c.ask, p, e), tags))
    scored.sort(key=lambda s: (s[3], s[0].ticker))
    rank = 0
    for c, p, valid, et, tags in scored:
        rank += 1
        hard = [t for t in tags if t not in ("NO_VALID_BOOK",)]
        sel = False
        if not hard and have < need:
            if per_entity.get(c.entity, 0) >= entity_cap:
                tags.append("ENTITY_CAP_SWITCH_PLAYER")
            else:
                sel = True
                chosen.append(c)
                per_entity[c.entity] = per_entity.get(c.entity, 0) + 1
                have += -math.log(c.ask)
        same_game = any(x.game == c.game for x in chosen if x is not c)   # shadow SAME_GAME tag
        rows.append({
            "schema": SCHEMA_LEG, "ticker": c.ticker, "side": c.side, "cls": c.cls,
            "game": c.game, "entity": c.entity, "ask": c.ask, "bid": c.bid,
            "width_c": None if c.bid is None else int(round((c.ask - c.bid) * 100)),
            "p_hat": round(p, 4), "valid_book": valid,
            "kappa_hat": None if math.isinf(kappa_hat(c.ask, p)) else round(kappa_hat(c.ask, p), 4),
            "eta": None if math.isinf(et) else round(et, 4),
            **{k: round(v, 5) for k, v in add_cost(c.ask, p, e).items()},
            "e_used": e, "rank": rank, "selected": sel,
            "cum_ln_posted": round(have, 4), "target_ln_posted": round(need, 4),
            "same_game_as_selected": same_game, "tags": tags,
        })
    if have < need:
        for r in rows:
            r["tags"].append("TARGET_SHORT")
    return rows, chosen


def split_display(legs: list[tuple[float, float, str]], P_all_in: float, stake: float,
                  K: int, e: float = E_DEFAULT) -> dict:
    """Display-only K-way split. legs = [(ask, p_hat, ticker)]. Price each part from the ticket's
    own fill: P_i = A_i * max(R_FLOOR, r * (A / A_i)^e), r = P / A. Parts need >= 2 legs."""
    A = math.prod(a for a, _, _ in legs)
    r = P_all_in / A
    if len(legs) < 2 * K or K == 1:
        pw = math.prod(p for _, p, _ in legs)
        return {"K": 1, "ev": pw * stake / P_all_in, "p_any_win": pw, "parts": 1}
    srt = sorted(legs, key=lambda x: x[2])
    n = len(srt)
    parts = [srt[(i * n) // K:((i + 1) * n) // K] for i in range(K)]
    ev, p_none = 0.0, 1.0
    floored = 0
    for part in parts:
        Ai = math.prod(a for a, _, _ in part)
        ri = r * (A / Ai) ** e
        if ri < R_FLOOR:
            floored += 1
        Pi = Ai * max(R_FLOOR, ri)
        pw = math.prod(p for _, p, _ in part)
        ev += pw * (stake / K) / Pi
        p_none *= (1.0 - pw)
    return {"K": K, "ev": ev, "ev_per_dollar": ev / stake, "p_any_win": 1.0 - p_none,
            "parts": K, "parts_floored": floored}


def protected_picks_audit(receipt: dict) -> list[str]:
    """Pre-bet / post-bet audit tags for the standing Protected Picks order.

    In the ledger, protected_picks_count equals the number of *PROT legs (12 of 12 checked), and no
    lost ticket Dec 21-26 recorded revenue above $0: Protected Picks is per-leg protection, not a
    one-miss payout. 20 of 37 Dec 26 receipts had protected_picks = false.
    """
    tags = []
    if receipt.get("protected_picks") is not True:
        tags.append("PP_OFF_VIOLATES_STANDING_ORDER")
    legs = receipt.get("legs") or []
    tickers = [(l.get("ticker") or l.get("market_ticker") or "") if isinstance(l, dict) else str(l)
               for l in legs]
    if receipt.get("protected_picks_count") not in (None, sum("PROT" in t for t in tickers)):
        tags.append("PP_COUNT_MISMATCH")
    return tags


def usable_miss_count(settlement_row: dict) -> int | None:
    """Settlement rows are written at the first miss. Dec 26: 20 of 39 rows said n_missed = 1 with
    4-60 legs unfinalized; full grading shows 1 of 35 tickets lost by exactly one leg."""
    if settlement_row.get("graded_complete") is True and not settlement_row.get("n_unfinalized"):
        return settlement_row.get("n_missed")
    return None


def dabble_row(cands: list[Cand], label: str) -> dict:
    """Exactly 16 legs or ABSTAIN. Rank by p_hat (Dabble has no RFQ markup), one leg per entity."""
    pool = []
    seen = set()
    for c in sorted(cands, key=lambda c: (-p_hat(c.ask, c.bid)[0], c.ticker)):
        if c.blocked or c.entity in seen:
            continue
        seen.add(c.entity)
        pool.append(c)
    if len(pool) < DABBLE_LEGS:
        return {"schema": "cla742.dabble16.v1", "label": label, "action": "ABSTAIN", "n_eligible": len(pool)}
    legs = pool[:DABBLE_LEGS]
    ps = [p_hat(c.ask, c.bid)[0] for c in legs]
    return {"schema": "cla742.dabble16.v1", "label": label, "action": "SLIP_16",
            "legs": [c.ticker for c in legs], "p_all": math.prod(ps), "exp_misses": sum(1 - p for p in ps)}
