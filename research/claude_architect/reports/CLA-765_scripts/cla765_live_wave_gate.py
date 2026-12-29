"""cla765.live_wave_gate.v1 -- research prototype (NOT EXECUTED in the authoring runner).

Shadow-only checks that sit on top of cla708.found_live.v3.1 (CLA-738) leg rows and
the cla738.wave_audit.v1 ticket audit. Adds:

  L1  injury-feed freshness gate (NBA/NHL/NFL player YES legs)
  L2  news-in-flight hold (teammate Out first seen < 20 min ago)
  L3  first-20-live-minutes block for PROT YES and ALT_SPREAD_NO
  L4  price memory: p_leg = min(mid_now, first-wave mid of the same contract on the slate)
  L5  steam evidence state for classes the tracker never quotes (PROT, tail-total, alt-spread)
  W3  one YES series per player-game per ticket (switch player, never a tighter rung)
  W1E player-game entity reuse audit (variance metric, soft cap)

Nothing here raises p, a rung or a stake. Nothing places orders or sends RFQs.
Stdlib only. Inputs are plain dicts; see the report section 7 for the schema.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Iterable

SCHEMA_LEG = "cla765.live_leg.v1"
SCHEMA_WAVE = "cla765.wave_audit.v2"

FEED_MAX_AGE_MIN = {"nba": 10, "nhl": 10, "nfl": 15}   # L1
NEWS_HOLD_MIN = 20                                   # L2: Kalshi lags ESPN 10-20 min (CLA-114)
LIVE_BLOCK_MIN = 20                                  # L3: CLA-641 / this brief section 4
PM_EPS = 1e-4                                        # L4
STEAM_MAX_AGE_MIN = 10                               # L5 sharp-book snapshot freshness
STEAM_AGAINST = -0.03                                # L5 60-min move against the leg
YES_PROP = {"PROT_FLOOR_YES", "STD_PROP_YES"}
TRACKER_BLIND = {"PROT_FLOOR_YES", "TAIL_TOTAL_NO", "ALT_SPREAD_NO", "TOTAL_FLOOR_YES"}


def entity(row: dict) -> str:
    """game|player for player props, ticker otherwise (ticker = SERIES-GAME-TEAMPLAYERnn-rung)."""
    parts = row["ticker"].split("-")
    if row.get("cls", "") in YES_PROP or row.get("cls") == "PROP_CEILING_NO":
        if len(parts) > 2:
            return parts[1] + "|" + parts[2].rstrip("0123456789")
    return row["ticker"]


def series(row: dict) -> str:
    return row["ticker"].split("-")[0]


def live_leg_checks(row: dict, ctx: dict) -> dict:
    """row: a cla708 v3.1 leg row (mid, cls, sport, minutes_to_start_corrected, ...).
    ctx: {injury_feed_age_min: {team: float}, teammate_news_first_seen_min: float|None,
          first_wave_mid: float|None, steam: {age_min: float|None, move_60: float|None}}
    Returns the v31 row with a "live765" block; decision can only get stricter."""
    out = dict(row)
    blocks, holds, notes = [], [], []
    sport = (row.get("sport") or "").lower()
    cls = row.get("cls") or ""
    mid = row.get("mid")

    # L1 injury feed freshness (team of the player)
    team = row.get("team")
    if cls in YES_PROP and sport in FEED_MAX_AGE_MIN:
        age = (ctx.get("injury_feed_age_min") or {}).get(team)
        if age is None:
            holds.append("L1_injury_feed_missing")
        elif age > FEED_MAX_AGE_MIN[sport]:
            holds.append("L1_injury_feed_stale")

    # L2 news in flight: teammate Out first seen by us less than NEWS_HOLD_MIN ago
    seen = ctx.get("teammate_news_first_seen_min")
    if cls == "PROT_FLOOR_YES" and seen is not None and seen < NEWS_HOLD_MIN:
        holds.append("L2_news_in_flight_hold")

    # L3 first 20 live minutes (corrected clock, GSU+20 from CLA-738)
    mts = row.get("minutes_to_start_corrected")
    if mts is not None and -LIVE_BLOCK_MIN < mts <= 0 and cls in ("PROT_FLOOR_YES", "ALT_SPREAD_NO"):
        blocks.append("L3_first20_live_block")
    if mts is not None and mts <= 0 and cls == "PROT_FLOOR_YES" and mid is not None and mid >= 0.96:
        notes.append("L3_inplay_prot96_shadow_only")   # no graded outcomes yet

    # L4 price memory
    p_leg = row.get("p_leg", mid)
    fw = ctx.get("first_wave_mid")
    if p_leg is not None and fw is not None and fw < p_leg - PM_EPS:
        notes.append("L4_price_memory_cut")
        p_leg = fw

    # L5 steam evidence
    st = ctx.get("steam") or {}
    if cls in TRACKER_BLIND and st.get("age_min") is None:
        notes.append("L5_steam_unobserved_class")
    elif st.get("age_min") is not None and st["age_min"] > STEAM_MAX_AGE_MIN:
        notes.append("L5_steam_stale")
    elif st.get("move_60") is not None and st["move_60"] <= STEAM_AGAINST:
        notes.append("L5_steamed_against_use_current_mid")   # CLA-645: current mid is calibrated

    decision = row.get("decision", "PASS")
    if blocks:
        decision = "BLOCK"
    elif holds and decision in ("PASS", "REPLACE"):
        decision = "REQUOTE"
    # R96 re-check after price memory: a PROT leg cut below 0.96 must be replaced
    if cls == "PROT_FLOOR_YES" and p_leg is not None and p_leg < 0.96 and decision == "PASS":
        decision = "REPLACE"
        notes.append("R96_after_price_memory")
    out.update({"decision": decision, "p_leg": p_leg,
                "live765": {"schema": SCHEMA_LEG, "blocks": blocks, "holds": holds, "notes": notes}})
    return out


def _prod(xs: Iterable[float | None]) -> float | None:
    p = 1.0
    for x in xs:
        if x is None:
            return None
        p *= x
    return p


def wave_audit_v2(legs: list[dict]) -> list[dict]:
    """legs: one dict per ticket-leg on ONE slate/wave set, with ticket, tag, ticker, cls,
    pv (placer mid // mid // ask), pm (price-memory p) and optional y, tmN, tmK.
    Mirrors stage_wave_v2.jq (run on history in this brief)."""
    by_ticket = defaultdict(list)
    tickets_by_tk = defaultdict(set)
    tickets_by_ent = defaultdict(set)
    for leg in legs:
        by_ticket[leg["ticket"]].append(leg)
        tickets_by_tk[leg["ticker"]].add(leg["ticket"])
        tickets_by_ent[entity(leg)].add(leg["ticket"])
    n_t = len(by_ticket)
    rows = []
    for t, ls in sorted(by_ticket.items()):
        if not ls:
            continue
        n_r96 = sum(1 for l in ls if l["cls"] == "PROT_FLOOR_YES" and (l.get("pv") is None or l["pv"] < 0.96))
        reuse_ent = {entity(l): len(tickets_by_ent[entity(l)]) for l in ls}
        max_ent = max(reuse_ent.values())
        stack = defaultdict(set)
        for l in ls:
            if l["cls"] in YES_PROP:
                stack[entity(l)].add(series(l))
        n_stack = sum(1 for s in stack.values() if len(s) > 1)
        n_pm = sum(1 for l in ls if l.get("pv") is not None and l.get("pm") is not None and l["pm"] < l["pv"] - PM_EPS)
        r96 = n_r96 > 0
        w1e = n_t > 2 and max_ent >= max(3, math.ceil(n_t / 2))
        w3 = n_stack > 0
        decision = "REBUILD_R96" if r96 else "DIVERSIFY_W1E" if w1e else "UNSTACK_W3" if w3 else "OK"
        graded = all(l.get("y") is not None for l in ls)
        rows.append({
            "schema": SCHEMA_WAVE, "ticket": t, "tag": ls[0].get("tag"), "n_legs": len(ls),
            "n_tickets_slate": n_t, "n_r96": n_r96,
            "max_reuse": max(len(tickets_by_tk[l["ticker"]]) for l in ls),
            "max_reuse_ent": max_ent, "top_ent": max(reuse_ent, key=reuse_ent.get),
            "n_stack": n_stack, "n_pm_cut": n_pm,
            "p_ticket_mid": _prod(l.get("pv") for l in ls), "p_ticket_pm": _prod(l.get("pm") for l in ls),
            "n_news_in_flight": sum(1 for l in ls if (l.get("tmN") or 0) > 0 and l.get("tmK") is False),
            "r96": r96, "w1e": w1e, "w3": w3, "decision": decision,
            "y_ticket": (int(all(l["y"] == 1 for l in ls)) if graded else None),
            "misses": (sum(1 for l in ls if l["y"] == 0) if graded else None),
        })
    return rows


def unstack_w3(ticket_legs: list[dict], pool: list[dict]) -> list[dict]:
    """Keep the highest-mid YES series per player-game; replace the others with a PASS
    leg of the same class from a DIFFERENT player-game entity not already on the ticket.
    Never a tighter rung on the same player. If no candidate, drop the leg and log."""
    keep, used = [], set()
    groups = defaultdict(list)
    for l in ticket_legs:
        groups[entity(l) if l["cls"] in YES_PROP else ("_", l["ticker"])].append(l)
    for key, ls in groups.items():
        ls = sorted(ls, key=lambda r: -(r.get("pv") or 0))
        keep.append(ls[0])
        used.add(entity(ls[0]))
        for extra in ls[1:]:
            cand = [c for c in pool if c.get("decision") == "PASS" and c["cls"] == extra["cls"]
                    and entity(c) not in used and (c.get("pv") or 0) >= (extra.get("pv") or 0)]
            if cand:
                best = max(cand, key=lambda c: c.get("pv") or 0)
                keep.append(dict(best, w3_replaced=extra["ticker"]))
                used.add(entity(best))
    return keep


if __name__ == "__main__":
    demo = [
        {"ticket": "A", "ticker": "KXNBAASTPROT-26DEC26MEMLAC-LACBINGRAM7-2", "cls": "PROT_FLOOR_YES", "pv": 0.89, "pm": 0.87},
        {"ticket": "A", "ticker": "KXNBAREBPROT-26DEC26MEMLAC-LACBINGRAM7-2", "cls": "PROT_FLOOR_YES", "pv": 0.95, "pm": 0.95},
        {"ticket": "B", "ticker": "KXNBAASTPROT-26DEC26MEMLAC-LACBINGRAM7-2", "cls": "PROT_FLOOR_YES", "pv": 0.89, "pm": 0.89},
        {"ticket": "C", "ticker": "KXNBAPTSPROT-26DEC26TORORL-TORIQUICKLEY5-10", "cls": "PROT_FLOOR_YES", "pv": 0.97, "pm": 0.97},
    ]
    out = {r["ticket"]: r for r in wave_audit_v2(demo)}
    assert out["A"]["n_stack"] == 1 and out["A"]["decision"] == "REBUILD_R96"
    assert out["C"]["decision"] == "OK" and out["A"]["max_reuse_ent"] == 2
    print("ok")
