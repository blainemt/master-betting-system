#!/usr/bin/env python3
"""CLA-714 gate v2 prototype: submit-time leg gate + ticket audit + wave grade.

Research / shadow only. It places nothing, sends no RFQ, opens no database, reads no
environment variable and imports no production module. NOT EXECUTED in the CLA-714 runner
(python3 needs approval there); the executed reference is the jq mirror in README.md, which
passes every fixture in fixtures_gate_v2.jsonl and produced shadow_v2_placed_dec01_25.jsonl.

What changed from CLA-664 v1 (cla664_harvest_gate.py), with the evidence for each change:
  1. Floor = Blaine's requested floor, not a fixed 0.90. *PROT YES keeps max(floor, 0.96).
     (P1: a fixed 0.90 floor fails 2,055 of 3,167 placed ticket-legs, i.e. every ticket.)
  2. Every leg is re-quoted at submit; there is no "re-quote only wide legs" short cut.
     (P4: narrow-at-screen legs that later fail the gate hit 2.1 pts under their ask, NBA.)
  3. A missing or old submit quote is NO_QUOTE (blocks), never PASS.
     (P1 coverage: the tracker logs 2 of 1,257 placed *PROT ticket-legs; submit must GET.)
  4. Phase is checked against an authoritative start; IN_PLAY blocks.
     (P1: 162 unique placed in-play legs hit 0.870 against a fill ask of 0.907.)
  5. Exposure: a leg already on MAX_LEG_TICKETS open tickets for the slate -> EXPOSURE_SWITCH
     (switch player; never drop to a tighter rung). Exposure rule, not an accuracy rule (P7).
  6. model_gap = model/cal p - mid is written for audit only and never raises p_leg (P2).
  7. Wave CLV grade carries a bias warning: on placed waves it under-states realised loss by
     about 2.3 pts and correlates 0.22 with realised across waves (P6).

Usage:
    python3 cla714_gate_v2.py test                      # unit tests (fixtures + inline cases)
    python3 cla714_gate_v2.py placed --in placed_join.jsonl --out shadow_v2.jsonl
    python3 cla714_gate_v2.py tickets --in shadow_v2.jsonl --out tickets_v2.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import unittest
from typing import Dict, Iterable, List, Optional

LEG_SCHEMA = "cla714.gate_leg.v2"
TICKET_SCHEMA = "cla714.gate_ticket.v2"
WAVE_SCHEMA = "cla714.wave_grade.v2"

MIN_BID = 0.30            # bid below this = one-sided book (CLA-637, CLA-664 F7)
MAX_WIDTH = 0.05          # clean width; P5: 1-5c books calibrated to the mid, 6-8c are not
CAP_ASK = 0.985           # multiplier-efficiency cap (CLA-664 F5/F9)
PROT_FLOOR = 0.96         # *PROT YES research floor (CLA-276/296/648)
STEAM_ABS = 0.02          # drift flag
SHARP_GAP = 0.04          # |book fair - mid| against the leg (CLA-640/643)
QUOTE_MAX_AGE_S = 60      # submit quote must be this fresh (CLA-664 F2)
NEWS_CLEAR_MAX_AGE_S = 1800
MAX_LEG_TICKETS = 3       # open tickets per leg per slate before EXPOSURE_SWITCH (P7)
MODEL_GAP_FLAG = 0.03     # cal/model p above mid by this much -> audit flag (P2)
SLACK = 1e-4

ACTIONS = ("PASS", "NO_QUOTE", "HOLD_REQUOTE", "BLOCK_PHASE", "BLOCK_BOOK", "FAIL_STALE",
           "FAIL_FLOOR", "FAIL_CAP98", "EXPOSURE_SWITCH")


def r3(x: Optional[float]) -> Optional[float]:
    return None if x is None else round(x * 1000) / 1000


def book_quality(bid: Optional[float], ask: Optional[float]) -> str:
    if bid is None or ask is None:
        return "NO_BOOK"
    if bid < MIN_BID - SLACK / 10:
        return "ONE_SIDED"
    if (ask - bid) > MAX_WIDTH + SLACK:
        return "WIDE"
    return "CLEAN"


def mid(bid: Optional[float], ask: Optional[float]) -> Optional[float]:
    if bid is None or ask is None:
        return None
    return (bid + ask) / 2.0


def leg_class(ticker: str, side: str, market: str) -> str:
    prot = "PROT" in ticker.split("-")[0]
    is_prop = market.lower().startswith("player") or prot or any(
        k in ticker.split("-")[0] for k in ("PTS", "REB", "AST", "3PT", "STL", "BLK", "SOG", "GOAL", "SAVE", "YDS", "REC", "TD"))
    if is_prop:
        if side == "yes":
            return "prot_yes" if prot else "prop_yes_unprot"
        return "prop_no"
    return "game_" + side


def asof_quote(history: List[List[float]], t: int, slack_s: int = 60) -> Optional[List[float]]:
    """history rows: [t, ask, bid, ...]; returns the last row stamped <= t + slack_s."""
    best = None
    for row in history:
        if row[0] <= t + slack_s and (best is None or row[0] >= best[0]):
            best = row
    return best


def gate_leg_v2(*, cls: str, phase: str, bid: Optional[float], ask: Optional[float],
                quote_age_s: Optional[float], floor: float, news: str = "NOT_EVALUATED",
                sharp: str = "NOT_EVALUATED", hold_polls: int = 0, open_tickets_with_leg: int = 0,
                require_news: bool = False) -> str:
    """Decision order (report section 5.2). First matching rule wins."""
    if quote_age_s is None or bid is None or ask is None:
        return "NO_QUOTE"
    if quote_age_s > QUOTE_MAX_AGE_S:
        return "HOLD_REQUOTE"
    if phase == "IN_PLAY":
        return "BLOCK_PHASE"
    if phase not in ("PREGAME",):
        return "HOLD_REQUOTE"                      # UNKNOWN start: get the authoritative start
    bq = book_quality(bid, ask)
    if bq != "CLEAN":
        return "BLOCK_BOOK"
    if news == "FRESH_NEWS" or (require_news and news == "NOT_EVALUATED"):
        return "HOLD_REQUOTE"
    if sharp == "STALE_KALSHI":
        return "FAIL_STALE" if hold_polls >= 2 else "HOLD_REQUOTE"
    p = mid(bid, ask)
    eff = max(floor, PROT_FLOOR) if cls == "prot_yes" else floor
    if p < eff - SLACK:
        return "FAIL_FLOOR"
    if ask > CAP_ASK - SLACK:
        return "FAIL_CAP98"
    if open_tickets_with_leg >= MAX_LEG_TICKETS:
        return "EXPOSURE_SWITCH"
    return "PASS"


def shadow_row_placed(j: Dict, floor: float, max_age_min: float = 180.0) -> Dict:
    """Replay row for one placed ticket-leg from placed_join.jsonl (jq stage S2 mirror).

    Historical replay: the tracker logs about hourly, so the as-of quote is accepted up to
    max_age_min old (the live gate uses QUOTE_MAX_AGE_S). Exposure uses the order of
    placement inside the slate (j['reuse_rank'], 0-based) when present."""
    ok_quote = j.get("qa") is not None and j.get("qage") is not None and j["qage"] <= max_age_min
    bid, ask_q = (j.get("qb"), j.get("qa")) if ok_quote else (None, None)
    ip = j.get("tip") is not None and j.get("pt") is not None and j["pt"] >= j["tip"]
    cls = leg_class(j["k"].split(":")[0], j["side"], j.get("mk") or "")
    if ip:
        act = "BLOCK_PHASE"          # in-play legs block whatever the (pre-tip) quote says
    elif not ok_quote:
        act = "NO_QUOTE"
    else:
        act = gate_leg_v2(cls=cls, phase="PREGAME", bid=bid, ask=ask_q, quote_age_s=0,
                          floor=floor, open_tickets_with_leg=j.get("reuse_rank", 0))
    m = mid(bid, ask_q)
    return {
        "schema": LEG_SCHEMA, "combo": j.get("combo"), "tag": j.get("tag"), "date": j.get("date"),
        "leg": j["k"], "sport": j.get("s"), "cls": cls, "event": j.get("ev"),
        "player_or_team": j.get("pl"), "t_submit": j.get("pt"), "start_ts": j.get("tip"),
        "start_source": "tracker_tip", "phase_at_submit": "IN_PLAY" if ip else "PREGAME",
        "quote_age_min": j.get("qage") if ok_quote else None, "quote_source": "forward_tracker",
        "bid_submit": bid, "ask_submit": ask_q, "book_submit": book_quality(bid, ask_q),
        "mid_submit": r3(m), "p_leg": r3(m), "fill_ask": j.get("ask"),
        "model_p": j.get("cal"), "model_gap": r3(j["cal"] - m) if (m is not None and j.get("cal") is not None) else None,
        "model_gap_flag": bool(m is not None and j.get("cal") is not None and j["cal"] - m >= MODEL_GAP_FLAG - SLACK),
        "news_state": "NOT_EVALUATED", "sharp_state": "NOT_EVALUATED",
        "open_tickets_with_leg": j.get("reuse_rank", 0), "floor": floor,
        "kalshi_eligible": j.get("s") not in ("cbb", "ncaab"), "action": act, "y": j.get("y"),
    }


def ticket_audit(rows: Iterable[Dict]) -> List[Dict]:
    """Group leg rows by combo -> one ticket row (schema cla714.gate_ticket.v2)."""
    by: Dict[str, List[Dict]] = {}
    for r in rows:
        by.setdefault(r["combo"], []).append(r)
    out = []
    for combo, legs in by.items():
        acts: Dict[str, int] = {}
        for r in legs:
            acts[r["action"]] = acts.get(r["action"], 0) + 1
        p_ask = math.prod(r["fill_ask"] for r in legs if r.get("fill_ask") is not None)
        p_mid = math.prod((r["p_leg"] if r.get("p_leg") is not None else r["fill_ask"])
                          for r in legs if r.get("fill_ask") is not None)
        n = len(legs)
        if acts.get("BLOCK_PHASE"):
            verdict = "BLOCK"
        elif acts.get("PASS", 0) == n:
            verdict = "PASS"
        elif acts.get("NO_QUOTE", 0) + acts.get("HOLD_REQUOTE", 0) > 0 and \
                acts.get("PASS", 0) + acts.get("NO_QUOTE", 0) + acts.get("HOLD_REQUOTE", 0) == n:
            verdict = "REQUOTE"
        else:
            verdict = "REBUILD"
        out.append({"schema": TICKET_SCHEMA, "combo": combo, "date": legs[0].get("date"),
                    "tag": legs[0].get("tag"), "n_legs": n, "actions": acts,
                    "p_ticket_ask": r3(p_ask), "p_ticket_mid": r3(p_mid),
                    "prot_yes_legs": sum(1 for r in legs if r["cls"] == "prot_yes"),
                    "unprot_yes_prop_legs": sum(1 for r in legs if r["cls"] == "prop_yes_unprot"),
                    "ncaab_legs": sum(1 for r in legs if not r["kalshi_eligible"]),
                    "verdict": verdict})
    return out


def wave_grade(rows: Iterable[Dict]) -> Dict:
    """Post-mortem wave grade. clv = later clean pre-start mid - fill ask; realised = y - fill ask.
    P6: on placed waves mean clv -0.7 pts against realised -3.0, wave corr 0.22. So the grade
    reports both and never lets clv stand in for realised."""
    rows = [r for r in rows if r.get("clv") is not None and r.get("y") is not None]
    if not rows:
        return {"schema": WAVE_SCHEMA, "n": 0}
    n = len(rows)
    return {"schema": WAVE_SCHEMA, "n": n, "mean_clv": r3(sum(r["clv"] for r in rows) / n),
            "mean_realised": r3(sum(r["y"] - r["fill_ask"] for r in rows) / n),
            "clv_bias_note": "clv under-states realised loss by ~2.3 pts on placed waves (CLA-714 P6)",
            "use": "direction only; grade on realised hits"}


def sixteen(rows: Iterable[Dict], lo: float = 0.85, hi: float = 0.97) -> List[Dict]:
    """Dabble 16: PASS legs in [lo, hi) ranked by p_leg, <=2 per game, 1 per player-market,
    exactly 16 or empty (CLA-664 F6)."""
    cand = [r for r in rows if r.get("action") == "PASS" and r.get("p_leg") is not None
            and lo - SLACK < r["p_leg"] < hi]
    cand.sort(key=lambda r: r["p_leg"], reverse=True)
    out, units, games = [], set(), {}
    for r in cand:
        if len(out) == 16:
            break
        unit = "-".join(r["leg"].split(":")[0].split("-")[0:3])
        g = r.get("event")
        if unit in units or games.get(g, 0) >= 2:
            continue
        out.append(r)
        units.add(unit)
        games[g] = games.get(g, 0) + 1
    return out if len(out) == 16 else []


# ----------------------------------------------------------------------------- tests
HERE = os.path.dirname(os.path.abspath(__file__))


class GateV2Tests(unittest.TestCase):
    def test_fixtures(self):
        path = os.path.join(HERE, "fixtures_gate_v2.jsonl")
        with open(path) as f:
            for line in f:
                if not line.strip():
                    continue
                c = json.loads(line)
                got = gate_leg_v2(cls=c["cls"], phase=c["phase"], bid=c["bid"], ask=c["ask"],
                                  quote_age_s=c["age_s"], floor=c["floor"], news=c["news"],
                                  sharp=c["sharp"], hold_polls=c["polls"],
                                  open_tickets_with_leg=c["reuse"], require_news=c["req_news"])
                self.assertEqual(got, c["expect"], c["id"])

    def test_book_quality(self):
        self.assertEqual(book_quality(0.29, 0.95), "ONE_SIDED")
        self.assertEqual(book_quality(0.90, 0.95), "CLEAN")
        self.assertEqual(book_quality(0.89, 0.95), "WIDE")
        self.assertEqual(book_quality(None, 0.95), "NO_BOOK")

    def test_leg_class(self):
        self.assertEqual(leg_class("KXNBAPTSPROT-26DEC20X-Y", "yes", "player_points"), "prot_yes")
        self.assertEqual(leg_class("KXNBAREB-26DEC01NYKCHI-CHIMBUZELIS14-2", "yes", "KXNBAREB"), "prop_yes_unprot")
        self.assertEqual(leg_class("KXNHLTOTAL-26DEC20A-9", "no", "total"), "game_no")

    def test_asof(self):
        h = [[100, 0.9, 0.89], [200, 0.92, 0.91], [400, 0.95, 0.94]]
        self.assertEqual(asof_quote(h, 250)[0], 200)
        self.assertEqual(asof_quote(h, 350)[0], 400)   # within the 60 s slack
        self.assertIsNone(asof_quote(h, 10))

    def test_ticket_audit(self):
        legs = [{"combo": "C", "action": "PASS", "fill_ask": 0.9, "p_leg": 0.9, "cls": "game_no", "kalshi_eligible": True},
                {"combo": "C", "action": "BLOCK_PHASE", "fill_ask": 0.9, "p_leg": 0.85, "cls": "game_no", "kalshi_eligible": True}]
        t = ticket_audit(legs)[0]
        self.assertEqual(t["verdict"], "BLOCK")
        self.assertAlmostEqual(t["p_ticket_ask"], 0.81, places=3)
        self.assertAlmostEqual(t["p_ticket_mid"], 0.765, places=3)

    def test_sixteen_exact(self):
        rows = [{"leg": "KXA-G%d-P%d:yes" % (i // 2, i), "event": "g%d" % (i // 2), "p_leg": 0.90,
                 "action": "PASS"} for i in range(40)]
        self.assertEqual(len(sixteen(rows)), 16)
        self.assertEqual(sixteen(rows[:10]), [])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["test", "placed", "tickets"])
    ap.add_argument("--in", dest="inp")
    ap.add_argument("--out")
    ap.add_argument("--floor", type=float, default=0.85)
    a = ap.parse_args(argv)
    if a.mode == "test":
        res = unittest.TextTestRunner(verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(GateV2Tests))
        return 0 if res.wasSuccessful() else 1
    with open(a.inp) as f:
        rows = [json.loads(x) for x in f if x.strip()]
    if a.mode == "placed":
        rows = [j for j in rows if j.get("res") != "void"]
        rows.sort(key=lambda j: (j.get("date") or "", j.get("pt") or 0))
        seen: Dict[tuple, set] = {}
        out = []
        for j in rows:
            key = (j.get("date"), j["k"])
            j["reuse_rank"] = len(seen.setdefault(key, set()) - {j.get("combo")})
            seen[key].add(j.get("combo"))
            out.append(shadow_row_placed(j, a.floor))
    else:
        out = ticket_audit(rows)
    with open(a.out, "w") as g:
        for r in out:
            g.write(json.dumps(r, separators=(",", ":")) + "\n")
    print("rows", len(out), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
