"""cla484_practical_rule_audit_v2.py - shadow pre-bet audit for the CLA-457 practical rule,
corrected after CLA-484 executed the CLA-457 prototype on the 277 placed tickets.

Research/shadow only: pure functions, no network, no database, no orders, no RFQs.
Nothing here is wired into fast_parlay_placer.py or the pre-bet gate.

Changes from the CLA-457 prototype (section 6.3 of that report):
  D1  P2 mirrored only a static 11-family list without the Dec-20 date rule, so it flagged 1,285
      ticket-legs instead of 584. v2 mirrors the live placer rule instead
      (fast_parlay_placer.py:359-367: every YES player prop must be *PROT) and reports twin
      availability separately.
  D2  P6 blocked every ticket whose ledger row lacks a Protected Picks flag (230 of 277),
      so the audit returned BLOCK or WARN on all 277 tickets and carried no signal.
      v2 blocks only an explicit False on the request; a missing flag is LOG_PP_UNKNOWN.
  D3  P5 required P(clean at mid) >= 0.35. With mid <= ask that forces fair <= 2.86x, so the
      100x cap never bound and 220 of 223 priced tickets warned. v2 replaces it with a
      rung-relative value check: value_ratio = fill_eff(fair) * prod(mid/ask).
  D4  The schema listed p_le1_miss_mid but the code never computed it. v2 computes it.
  D5  P3 (*PROT YES under 96c) is promoted from WARN to SWAP in shadow, and P1 duplicates
      carry a suggested switch-player substitute (same-day pool, ask within 0.02).
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Iterable, Mapping, Optional, Sequence

SCHEMA = "cla484.practical_rule.audit.v2"
TEAM_UNIT_TOKENS = ("spread", "game_total", "team_total", "moneyline", "total")
TEAM_YES_OK_PREFIX = ("KXNBAGAME", "KXNFLGAME", "KXNHLGAME", "KXNCAAFGAME", "KXMLBGAME",
                      "KXNBATEAMTOTAL", "KXNFLTEAMTOTAL", "KXNHLTEAMTOTAL", "KXNCAAFTEAMTOTAL", "KXMLBTEAMTOTAL")
PROT_FLOOR = 0.96
SWAP_TOL = (0.02, 0.05)
FILL_SLOPE = 0.33
FILL_KNEE = 100.0
VALUE_RATIO_WARN = 0.50


def series_of(ticker: str) -> str:
    return str(ticker).split("-")[0]


def is_player_unit(unit: str) -> bool:
    part = unit.split("|")[1] if "|" in unit else unit
    return not any(part == t or part.startswith(t + "_") for t in TEAM_UNIT_TOKENS)


def is_player_prop(leg: Mapping) -> bool:
    return is_player_unit(str(leg.get("unit") or ""))


def fill_eff(fair_mult: Optional[float]) -> Optional[float]:
    if fair_mult is None or fair_mult <= 0:
        return None
    return math.exp(-FILL_SLOPE * max(0.0, math.log(fair_mult / FILL_KNEE)))


def poisson_binomial_le1(ps: Sequence[float]) -> tuple:
    p0, p1 = 1.0, 0.0
    for p in ps:
        p0, p1 = p0 * p, p1 * p + p0 * (1 - p)
    return p0, p0 + p1


def leg_mid(leg: Mapping) -> Optional[float]:
    a, b = leg.get("ask"), leg.get("bid")
    if a is None:
        return None
    if b is None:
        return None
    return (a + b) / 2.0


def intrinsic_veto(leg: Mapping, slate_prot_series: Optional[set] = None) -> list:
    """Leg-level reasons that do not depend on the rest of the ticket."""
    why = []
    ser = series_of(leg["ticker"])
    side = str(leg.get("side") or "yes").lower()
    if side == "yes" and is_player_prop(leg) and "PROT" not in ser and not ser.startswith(TEAM_YES_OK_PREFIX):
        twin = None if slate_prot_series is None else ((ser + "PROT") in slate_prot_series)
        why.append("BLOCK_STD_YES_NOT_PROT" + ("" if twin is None else (":TWIN" if twin else ":NO_TWIN")))
    if "PROT" in ser and side == "yes" and leg.get("ask") is not None and leg["ask"] < PROT_FLOOR:
        why.append("SWAP_PROT_LT96")
    if str(leg.get("sport") or "").lower() == "ncaab":
        why.append("BLOCK_NCAAB_LIVE_EXCLUSION")
    return why


def suggest_swap(old: Mapping, ticket_legs: Sequence[Mapping], pool: Iterable[Mapping],
                 slate_prot_series: Optional[set] = None) -> Optional[Mapping]:
    """Switch-player substitute: same-day pool leg not on the ticket, unit (player or team
    market) not on the ticket, no intrinsic veto, ask within 0.02 of the old ask (then 0.05).
    Ranked by |ask difference|, then highest ask, then ticker (deterministic)."""
    tks = {l["ticker"] for l in ticket_legs}
    units = {l["unit"] for l in ticket_legs if l is not old}
    target = old.get("ask") if old.get("ask") is not None else 0.92
    cands = [c for c in pool if c["ticker"] not in tks and c["unit"] not in units and c.get("ask") is not None
             and not intrinsic_veto(c, slate_prot_series)]
    for tol in SWAP_TOL:
        cc = [c for c in cands if abs(c["ask"] - target) <= tol + 1e-9]
        if cc:
            cc.sort(key=lambda c: (abs(c["ask"] - target), -c["ask"], c["ticker"]))
            return cc[0]
    return None


def audit_ticket(ticket: Mapping, *, pool: Optional[Sequence[Mapping]] = None,
                 slate_prot_series: Optional[set] = None, wave_copies: Optional[Mapping] = None,
                 shared_cap: int = 2) -> dict:
    legs = list(ticket["legs"])
    reasons: list = []
    swaps: list = []
    pp = ticket.get("protected_picks")
    if pp is False:
        reasons.append("BLOCK_PROTECTED_PICKS_OFF")
    elif pp is None:
        reasons.append("LOG_PP_UNKNOWN")
    per_leg = []
    for lg in legs:
        why = intrinsic_veto(lg, slate_prot_series)
        per_leg.append(why)
        for w in why:
            reasons.append(w + ":" + lg["ticker"])
    # P1: one leg per player unit; keep the highest-ask leg, flag the rest
    by_unit = defaultdict(list)
    for i, lg in enumerate(legs):
        by_unit[lg["unit"]].append(i)
    dup_idx = set()
    for u, ix in by_unit.items():
        if len(ix) > 1 and is_player_unit(u):
            ix_sorted = sorted(ix, key=lambda i: (-(legs[i].get("ask") or 0.0), legs[i]["ticker"]))
            for i in ix_sorted[1:]:
                dup_idx.add(i)
                reasons.append("SWAP_PLAYER_DUP:" + legs[i]["ticker"])
    swap_idx = sorted(dup_idx | {i for i, w in enumerate(per_leg) if any(x.startswith(("SWAP", "BLOCK")) for x in w)})
    if pool is not None:
        work = list(legs)
        for i in swap_idx:
            sub = suggest_swap(legs[i], work, pool, slate_prot_series)
            swaps.append({"old": legs[i]["ticker"], "old_ask": legs[i].get("ask"),
                          "new": None if sub is None else sub["ticker"], "new_ask": None if sub is None else sub["ask"]})
            if sub is not None:
                work[i] = dict(sub)
    asks = [lg.get("ask") for lg in legs]
    priced = all(a is not None for a in asks) and bool(asks)
    fair = (1.0 / math.prod(asks)) if priced else None
    mids = [leg_mid(lg) for lg in legs]
    mid_ok = all(m is not None for m in mids) and bool(mids)
    p_clean_mid = p_le1_mid = exp_miss_mid = value_ratio = None
    if mid_ok:
        p_clean_mid, p_le1_mid = poisson_binomial_le1(mids)
        exp_miss_mid = sum(1 - m for m in mids)
    fe = fill_eff(fair)
    if mid_ok and priced:
        value_ratio = fe * math.prod(m / a for m, a in zip(mids, asks))
        if value_ratio < VALUE_RATIO_WARN:
            reasons.append("WARN_LOW_VALUE_RATIO")
    elif not priced:
        reasons.append("WARN_UNPRICED_LEG")
    if fair is not None and fair > FILL_KNEE:
        reasons.append("WARN_FILL_HAIRCUT")
    if wave_copies:
        for lg in legs:
            if wave_copies.get(lg["ticker"], 0) > shared_cap:
                reasons.append("WARN_WAVE_REUSE:" + lg["ticker"])
    games = Counter(lg.get("game") for lg in legs)
    heads = {r.split(":")[0] for r in reasons}
    verdict = ("BLOCK" if any(h.startswith("BLOCK") for h in heads) else
               "SWAP" if any(h.startswith("SWAP") for h in heads) else
               "WARN" if any(h.startswith("WARN") for h in heads) else "PASS")
    return {
        "schema": SCHEMA, "ticket": ticket.get("ticket"), "label": ticket.get("label"),
        "slate_date": ticket.get("slate_date"), "n_legs": len(legs), "n_games": len(games),
        "max_legs_per_game": max(games.values()) if games else 0,
        "n_player_dup_legs": len(dup_idx),
        "n_std_yes_not_prot": sum(1 for r in reasons if r.startswith("BLOCK_STD_YES_NOT_PROT")),
        "n_prot_lt96": sum(1 for r in reasons if r.startswith("SWAP_PROT_LT96")),
        "n_ncaab": sum(1 for r in reasons if r.startswith("BLOCK_NCAAB")),
        "n_pad985": sum(1 for a in asks if a is not None and a >= 0.985),
        "fair_mult_ask": fair, "p_clean_mid": p_clean_mid, "p_le1_miss_mid": p_le1_mid,
        "exp_miss_mid": exp_miss_mid, "pred_fill_eff": fe, "value_ratio": value_ratio,
        "protected_picks": pp, "swaps": swaps, "n_swaps_unfilled": sum(1 for s in swaps if s["new"] is None),
        "reasons": reasons, "verdict": verdict, "shadow_only": True,
    }
