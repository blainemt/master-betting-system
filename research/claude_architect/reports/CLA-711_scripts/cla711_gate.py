#!/usr/bin/env python3
"""CLA-711 shadow gate v2: as-of market breadth x live/sharp checks (schema cla711.cov_live.v2).

RESEARCH PROTOTYPE. Line-for-line port of ``cla711_gate.jq``. The jq program is
the version that RAN on the fixtures and on the Dec 3-26 placed-leg replay. This
Python file has NOT been executed: the runner refuses python commands. The tests in
``test_cla711_gate.py`` check that it matches the jq outputs saved in
``fx_out.json``.

Stdlib only. It reads a batch dict the caller passes in. It never touches a
database, the network, Kalshi orders or RFQs.

Changes from cla665.cov_live.v1 (see the CLA-711 report, section 5):
  * gmb_asof counts ties correctly. The CLA-665 jq panel used bsearch(t) + 1,
    which undercounts when several tickers share a first-seen stamp; 26% of
    tracker legs were affected. The v1 Python already used bisect_right.
  * The as-of tercile is computed over games of the same sport and date that
    are listed at t (game level, at least 3 games), not over legs.
  * Kalshi mid steam no longer BLOCKs. The current mid is calibrated after
    steam (CLA-711 Q1: 4c+ against legs +1.6 pp vs current mid), so the
    action is REPRICE (p = current mid), followed by the probability-floor
    check.
  * The book steam rule follows CLA-640: unabsorbed book move u = book_move60
    - kalshi_steam60. If u <= -4c, BLOCK. If -4c < u <= -2c, REPRICE to
    min(mid, book_p_now). The book stamp must be <= 10 minutes old.
  * Standing-order checks are built in: core sports only, NCAAB excluded from
    live tickets, *PROT mandatory on YES player props, *PROT YES needs a 96c+
    mid, a 96c+ ask must be <= 4c wide (CLA-701), plus Blaine's probability
    floor.
  * In play: BLOCK unless the batch sets allow_live (Blaine asked). If it does,
    p = min(mid, live_p or 0.85).
  * Consumer views for the parlay builder, the Dabble 16-leg builder (one leg
    per entity, exactly 16 or INSUFFICIENT) and the pre-bet audit.
  * Coverage and listing growth are ANNOTATE_ONLY, and p_shift_cov is 0.
"""
from __future__ import annotations

import bisect
import math
from typing import Any, Optional

SCHEMA = "cla711.cov_live.v2"
BATCH_SCHEMA = "cla711.batch.v2"
CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")

MAX_WIDTH = 0.0501
WIDE_ASK_LEVEL = 0.96
WIDE_ASK_MAX_WIDTH = 0.0401
MIN_BID = 0.30
PROT_YES_MIN_MID = 0.96
QUOTE_AGE_REQUOTE_MIN = 90
KALSHI_STEAM_REPRICE = -0.02
BOOK_UNABSORBED_BLOCK = -0.04
BOOK_UNABSORBED_REPRICE = -0.02
BOOK_STAMP_MAX_MIN = 10
NEWS_HOLD_MIN = 20
LIVE_P_CAP = 0.85
DABBLE_LEGS = 16

RANK = {"FAIL": 4, "BLOCK": 4, "HOLD": 3, "REQUOTE": 2, "REPRICE": 1}
ACTIONS = ["PASS", "REPRICE", "REQUOTE", "HOLD", "BLOCK"]


def jq_round(x: float) -> float:
    """jq round(): half away from zero (Python round() is half to even)."""
    return math.copysign(math.floor(abs(x) + 0.5), x)


def r4(x: Optional[float]) -> Optional[float]:
    return None if x is None else jq_round(x * 10000) / 10000


def cnt(first_seen: list, t: float) -> int:
    """Number of tickers first seen at or before t, counting ties."""
    return bisect.bisect_right(sorted(first_seen), t)


def terc(g: int, peers: list) -> int:
    s = sorted(peers)
    n = len(s)
    if g == 0 or n < 3:
        return 0
    if g < s[n // 3]:
        return 1
    if g < s[(2 * n) // 3]:
        return 2
    return 3


def _rk(v: str) -> int:
    return RANK.get(v, 0)


def evaluate_leg(B: dict, L: dict) -> dict:
    p = L["ticker"].split("-")
    gt = p[1]
    isprot = p[0].endswith("PROT")
    cls = L.get("cls") or ""
    pp = any(k in cls for k in ("PROP", "FLOOR", "PLAYER"))
    now = L.get("now_ts") if L.get("now_ts") is not None else B.get("now_ts")
    fs = B.get("first_seen", {}).get(gt, [])
    g = cnt(fs, now)
    sdk = B.get("sport_date", {}).get(gt)
    peers = []
    if sdk:
        for k, v in B.get("first_seen", {}).items():
            if B.get("sport_date", {}).get(k) == sdk:
                c = cnt(v, now)
                if c > 0:
                    peers.append(c)
    gq = terc(g, peers)
    g0 = cnt(fs, L["screen_ts"]) if L.get("screen_ts") is not None else None
    lead = (L["tip_ts"] - now) / 60
    live = lead <= 0
    mid = (L["bid"] + L["ask"]) / 2
    w = L["ask"] - L["bid"]
    sk = mid - L["first_mid"] if L.get("first_mid") is not None else None
    if L.get("mid_60") is not None:
        s60 = mid - L["mid_60"]
    elif L.get("steam60") is not None:
        s60 = L["steam60"]
    else:
        s60 = None
    if L.get("last_quote_ts") is not None:
        qa = (now - L["last_quote_ts"]) / 60
    else:
        qa = L.get("quote_age_min")
    ba = (now - L["book_stamp_ts"]) / 60 if L.get("book_stamp_ts") is not None else None
    bm = None
    if L.get("book_p_now") is not None and L.get("book_p_60") is not None \
            and ba is not None and ba <= BOOK_STAMP_MAX_MIN:
        bm = L["book_p_now"] - L["book_p_60"]
    u = bm - s60 if (bm is not None and s60 is not None) else None
    na = (now - L["same_team_out_ts"]) / 60 if L.get("same_team_out_ts") is not None else None

    pl = mid
    if live:
        lp = L.get("live_p")
        pl = min(pl, lp if lp is not None else LIVE_P_CAP)
    if u is not None and BOOK_UNABSORBED_BLOCK < u <= BOOK_UNABSORBED_REPRICE:
        pl = min(pl, L["book_p_now"])

    pfloor = B.get("p_floor") or 0
    c = {
        "core_sport": "PASS" if L.get("sport") in CORE_SPORTS else "FAIL",
        "ncaab_excluded": "FAIL" if L.get("sport") == "ncaab" else "PASS",
        "prot_required": "FAIL" if (pp and L.get("side") == "yes" and not isprot) else "PASS",
        "prot_yes_mid": "FAIL" if (isprot and L.get("side") == "yes" and mid < PROT_YES_MIN_MID) else "PASS",
        "width": "PASS" if w <= MAX_WIDTH else "FAIL",
        "wide_ask_96": "FAIL" if (L["ask"] >= WIDE_ASK_LEVEL and w > WIDE_ASK_MAX_WIDTH) else "PASS",
        "bid_floor": "PASS" if L["bid"] >= MIN_BID else "FAIL",
        "p_floor": "PASS" if pl >= pfloor else "FAIL",
        "quote_age": ("NOT_EVALUATED" if qa is None else
                      ("PASS" if qa <= QUOTE_AGE_REQUOTE_MIN else "REQUOTE")),
        "kalshi_steam": ("NOT_EVALUATED" if sk is None else
                         ("REPRICE" if sk <= KALSHI_STEAM_REPRICE else "PASS")),
        "book_steam": ("NOT_EVALUATED" if u is None else
                       ("BLOCK" if u <= BOOK_UNABSORBED_BLOCK else
                        ("REPRICE" if u <= BOOK_UNABSORBED_REPRICE else "PASS"))),
        "news": ("NOT_EVALUATED" if na is None else
                 ("HOLD" if na <= NEWS_HOLD_MIN else "PASS")),
        "in_play": ("PASS" if not live else
                    ("LIVE_P_CAPPED" if B.get("allow_live") else "BLOCK")),
        "coverage": "ANNOTATE_ONLY",
        "listing_burst": "ANNOTATE_ONLY",
    }
    act = ACTIONS[max(_rk(v) for v in c.values())]
    ne = [k for k, v in c.items() if v == "NOT_EVALUATED"]
    ok = act in ("PASS", "REPRICE")
    phase = "LIVE" if live else "PRE"
    row = {
        "schema": SCHEMA, "id": L.get("id"), "decided_at": now,
        "ticker": L["ticker"], "side": L.get("side"), "sport": L.get("sport"), "cls": L.get("cls"),
        "game_token": gt,
        "entity": (gt + "-" + (p[2] if len(p) > 2 else "")) if pp else (gt + "-" + p[0]),
        "gmb_asof": g, "gq_asof": gq, "n_peer_games": len(peers), "gmb_at_screen": g0,
        "listing_growth": r4(g / g0 - 1) if (g0 is not None and g0 > 0) else None,
        "sport_flag": (B.get("sport_flags") or {}).get(L.get("sport")),
        "harvest_live_threads_hi": (B.get("harvest_live_hi") or {}).get(L.get("sport")),
        "lead_min": jq_round(lead * 10) / 10, "in_play": live,
        "mid": r4(mid), "width": r4(w), "steam_k": r4(sk), "steam60": r4(s60),
        "quote_age_min": qa, "book_move60": r4(bm), "book_age_min": ba,
        "book_unabsorbed": r4(u), "news_age_min": na,
        "p_leg": r4(pl), "p_shift_cov": 0, "checks": c, "not_evaluated": ne,
        "action": act, "reasons": [k for k, v in c.items() if _rk(v) > 0],
        "consumers": {
            "parlay_builder": {"eligible": ok, "p_leg": r4(pl), "rank_key": r4(pl)},
            "dabble16": {"eligible": ok and not live, "rank_key": r4(pl)},
            "prebet_audit": {"action": act, "phase": phase,
                             "stratum": f"{phase}|gq{gq}", "complete": len(ne) == 0},
        },
    }
    assert row["p_shift_cov"] == 0
    return row


def dabble16(rows: list) -> dict:
    elig = [r for r in rows if r["consumers"]["dabble16"]["eligible"]]
    elig.sort(key=lambda r: -r["consumers"]["dabble16"]["rank_key"])  # stable, like jq sort_by
    picked: list = []
    for r in elig:
        if len(picked) < DABBLE_LEGS and all(x["entity"] != r["entity"] for x in picked):
            picked.append(r)
    ps = [r["consumers"]["dabble16"]["rank_key"] for r in picked]
    joint = 1.0
    for x in ps:
        joint *= x
    return {
        "status": "OK_16" if len(picked) == DABBLE_LEGS else "INSUFFICIENT",
        "n_legs": len(picked),
        "legs": [r["ticker"] + ":" + r["side"] for r in picked],
        "mean_p": r4(sum(ps) / len(ps)) if ps else None,
        "joint_p_indep": r4(joint) if ps else None,
    }


def run_batch(B: dict) -> dict:
    rows = [evaluate_leg(B, L) for L in B["legs"]]
    return {"schema": BATCH_SCHEMA, "n": len(rows), "rows": rows, "dabble16": dabble16(rows)}


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(run_batch(json.load(open(sys.argv[1]))), indent=1))
