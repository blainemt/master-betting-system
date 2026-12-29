"""CLA-715 niche-repo x live/sharp gate, schema cla715.niche_live_gate.v2.

Research/shadow prototype. It reads gate-input dicts (schema cla715.gate_input.v1)
and returns shadow rows. It never places orders, sends RFQs, opens databases,
calls the network, or changes a leg's probability or rank: p_leg is always the
current two-sided Kalshi mid (capped at 0.85 in play), never the repo model.

Reference implementation: the inline jq program in g715_gate.jq. That program was
executed on 7,358 placed ticket-legs, 975 Dec 28 forward legs and the 16 fixtures
in g715_fixtures.jsonl (16/16 pass). This Python port mirrors it line by line.
python3 needed approval in the runner that wrote it, so the port itself has not
been executed. Run the tests with:

    python3 -m unittest research/claude_architect/reports/CLA-715_scripts/cla715_niche_live_gate.py

v2 changes from CLA-660 v1: explicit verdict (PASS / HOLD_REQUOTE / BLOCK),
MODEL_USABLE and REPO_EV_USABLE flags, the *PROT floor reads the submit ask,
an opaque ctx passthrough for post-mortem joins, and HOLD_INJURY_NOT_EVALUATED
for player props only.
"""
from __future__ import annotations

import json
import math
import os
import unittest
from typing import Any, Dict, List, Optional

SCHEMA = "cla715.niche_live_gate.v2"
CORE_SPORTS = ["nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"]
LIVE_EXCLUDED = {"ncaab"}

MAX_WIDTH_C = 5            # CLA-125 quote-width trap
STEAM_C = 0.02             # Kalshi steam bucket edge
STEAM_MIN_WINDOW_MIN = 60  # steam needs a 60-min mid path
EV_GAP = 0.02              # repo EV = model >= mid + 2c (information only)
MODEL_STALE_MIN = 720      # model snapshot 12 h+ old
REQUOTE_MIN = 90           # quote older than 90 min -> re-quote
NEWS_HOLD_MIN = 20         # Kalshi lags ESPN 10-20 min (CLA-114)
BOOK_STALE_MIN = 10        # Odds API last_update, never cache mtime
PROT_YES_FLOOR = 0.96      # *PROT YES floor
INPLAY_P_CAP = 0.85        # shadow price for in-play legs


def _r(x: float, n: int) -> float:
    return round(x * 10 ** n) / 10 ** n


def evaluate(x: Dict[str, Any]) -> Dict[str, Any]:
    ask, bid = x.get("ask"), x.get("bid")
    mid = (ask + bid) / 2.0 if (ask is not None and bid is not None and bid > 0) else None
    w = None if mid is None else round((ask - bid) * 100)
    now, tip = x["now"], x.get("tip")
    inplay = tip is not None and now >= tip
    qt = x.get("quote_t")
    qa = None if qt is None else (now - qt) / 60.0
    st = None
    if mid is not None and x.get("mid_prev") is not None and x.get("mid_prev_t") is not None and qt is not None:
        if (qt - x["mid_prev_t"]) / 60.0 >= STEAM_MIN_WINDOW_MIN:
            st = mid - x["mid_prev"]
    mt = x.get("model_t")
    ma = None if mt is None else (now - mt) / 60.0
    mp = x.get("model_p")
    gap = None if (mp is None or mid is None) else mp - mid
    inj_f, inj_n, inj_ct = x.get("inj_first"), x.get("inj_now"), x.get("inj_change_t")
    news = (inj_f is not None and inj_n is not None and inj_f != inj_n) or (
        inj_ct is not None and mt is not None and inj_ct > mt)
    stale = ma is not None and ma >= MODEL_STALE_MIN
    usable = gap is not None and not stale and not news
    if st is None:
        sb = "NOT_EVALUATED"
    elif st <= -STEAM_C:
        sb = "DOWN"
    elif st >= STEAM_C:
        sb = "UP"
    else:
        sb = "FLAT"
    bt = x.get("book_t")
    bk = "NOT_EVALUATED" if bt is None else ("STALE" if (now - bt) / 60.0 > BOOK_STALE_MIN else "FRESH")
    a_sub = x.get("ask_submit") if x.get("ask_submit") is not None else ask
    sport, side = x.get("sport"), x.get("side")
    is_prop, is_prot = bool(x.get("is_prop")), bool(x.get("is_prot"))

    h: List[str] = []
    if sport not in CORE_SPORTS:
        h.append("BLOCK_NON_CORE_SPORT")
    if sport in LIVE_EXCLUDED:
        h.append("BLOCK_LIVE_EXCLUDED_SPORT")
    if is_prop and side == "yes" and not is_prot:
        h.append("BLOCK_YES_PROP_WITHOUT_PROT")
    if is_prot and side == "yes" and a_sub is not None and a_sub < PROT_YES_FLOOR:
        h.append("BLOCK_PROT_YES_UNDER_96C")
    if inplay:
        h.append("BLOCK_IN_PLAY_ON_PREGAME_TICKET")
    if w is not None and w > MAX_WIDTH_C:
        h.append("EXCLUDE_WIDE_QUOTE")
    if mid is None:
        h.append("HOLD_NO_QUOTE")
    if qa is None or qa > REQUOTE_MIN:
        h.append("REQUOTE_STALE_QUOTE")
    if inj_ct is not None and (now - inj_ct) / 60.0 < NEWS_HOLD_MIN:
        h.append("HOLD_NEWS_20MIN")
    if is_prop and inj_n is None:
        h.append("HOLD_INJURY_NOT_EVALUATED")
    h = sorted(set(h))

    s660 = (sport == "nba" and mid is not None and 0.80 <= mid < 0.90 and sb == "DOWN" and usable
            and gap < EV_GAP and (w if w is not None else 99) <= MAX_WIDTH_C)
    if any(c.startswith("BLOCK") or c.startswith("EXCLUDE") for c in h):
        verdict = "BLOCK"
    elif h:
        verdict = "HOLD_REQUOTE"
    else:
        verdict = "PASS"
    p_leg = None if mid is None else (min(mid, INPLAY_P_CAP) if inplay else mid)
    return {
        "schema": SCHEMA, "leg": x.get("leg"), "sport": sport, "market": x.get("market"), "side": side,
        "ask": ask, "bid": bid, "ask_submit": a_sub, "mid": mid, "width_c": w,
        "quote_age_min": None if qa is None else round(qa),
        "steam_c": None if st is None else _r(st * 100, 1), "steam": sb,
        "model_p": mp, "model_gap_c": None if gap is None else _r(gap * 100, 1),
        "model_age_min": None if ma is None else round(ma),
        "overclaim_log": _r(math.log(mp / mid), 4) if (mp and mid and mp > 0) else None,
        "flags": {"IN_PLAY_AT_SUBMIT": inplay, "MODEL_STALE": stale, "MODEL_PRE_NEWS": news,
                  "MODEL_USABLE": usable, "REPO_EV_INFO": gap is not None and gap >= EV_GAP,
                  "REPO_EV_USABLE": usable and gap >= EV_GAP, "S660_1_VETO_SHADOW": s660,
                  "BOOK": bk, "BOOK_MOVE_AGAINST": x.get("book_move")},
        "holds": h, "verdict": verdict, "p_leg": p_leg,
        "selection_effect": "none_shadow_only", "ctx": x.get("ctx"),
    }


def ticket_audit(rows: List[Dict[str, Any]], stake_usd: float, builder: str = "kalshi") -> Dict[str, Any]:
    """Ticket line for the pre-bet audit. Prices at the mid product; Kelly never used."""
    p = 1.0
    oc = 0.0
    n_oc = 0
    for r in rows:
        if r.get("p_leg") is not None:
            p *= r["p_leg"]
        if r.get("overclaim_log") is not None:
            oc += r["overclaim_log"]
            n_oc += 1
    blocked = [r["leg"] for r in rows if r["verdict"] == "BLOCK"]
    held = [r["leg"] for r in rows if r["verdict"] == "HOLD_REQUOTE"]
    games = {}
    for r in rows:
        g = (r.get("leg") or "").split("-")[1] if "-" in (r.get("leg") or "") else None
        games[g] = games.get(g, 0) + 1
    return {
        "schema": SCHEMA + ".ticket", "builder": builder, "n_legs": len(rows),
        "stake_usd": round(stake_usd, 2), "p_ticket_mid": round(p, 6),
        "model_overclaim_x": round(math.exp(oc), 3) if n_oc else None,
        "expected_misses_mid": round(sum(1 - r["p_leg"] for r in rows if r.get("p_leg") is not None), 3),
        "blocked_legs": blocked, "held_legs": held,
        "s660_1_count": sum(1 for r in rows if r["flags"]["S660_1_VETO_SHADOW"]),
        "max_legs_per_game": max(games.values()) if games else 0,
        "dabble_16_ok": (len(rows) == 16) if builder == "dabble" else None,
        "ticket_verdict": "BLOCK" if blocked else ("HOLD_REQUOTE" if held else "PASS"),
    }


FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "g715_fixtures.jsonl")


class GateFixtureTest(unittest.TestCase):
    def test_fixtures(self):
        with open(FIXTURES) as fh:
            cases = [json.loads(line) for line in fh if line.strip()]
        self.assertEqual(len(cases), 16)
        for c in cases:
            out = evaluate(c["input"])
            for k, want in c["expect"].items():
                got = out[k] if k in out else out["flags"].get(k, "MISSING")
                with self.subTest(case=c["case"], key=k):
                    if isinstance(want, float) and isinstance(got, float):
                        self.assertAlmostEqual(want, got, places=6)
                    else:
                        self.assertEqual(want, got)

    def test_p_leg_never_model(self):
        with open(FIXTURES) as fh:
            for line in fh:
                c = json.loads(line)
                out = evaluate(c["input"])
                if out["p_leg"] is not None and not out["flags"]["IN_PLAY_AT_SUBMIT"]:
                    self.assertEqual(out["p_leg"], out["mid"])

    def test_ticket_audit_dabble_16(self):
        with open(FIXTURES) as fh:
            row = evaluate(json.loads(fh.readline())["input"])
        t = ticket_audit([row] * 16, 5.0, builder="dabble")
        self.assertTrue(t["dabble_16_ok"])
        self.assertEqual(t["ticket_verdict"], "PASS")
        self.assertAlmostEqual(t["p_ticket_mid"], round(0.905 ** 16, 6))
        t15 = ticket_audit([row] * 15, 5.0, builder="dabble")
        self.assertFalse(t15["dabble_16_ok"])


if __name__ == "__main__":
    unittest.main()
