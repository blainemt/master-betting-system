#!/usr/bin/env python3
"""CLA-740 shadow evaluator (research prototype, NOT EXECUTED in the authoring runner).

Reads placement receipts in the data/real_bets/<date>_<tag>.json format and writes
one shadow row per ticket-leg (schema cla740_shadow_v1, report section 7.4).
It never places, modifies or quotes orders, never opens a database, and only
reads the receipt files passed on the command line.

Usage:
    python3 cla740_shadow.py --receipts R1.json R2.json ... --out shadow_<date>.jsonl \
        [--class-gaps gaps.json] [--now-utc 2026-12-29T01:00:00Z]

All thresholds come from report section 7.2. Every jq-computed number in the report
was produced independently of this file; check parity on the fixtures in
`TestShadow` before using it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import sys
import unittest
from typing import Iterable

SCHEMA = "cla740_shadow_v1"

# Section 7.2 thresholds
PROT_YES_FLOOR = 0.96
WIDE_SPREAD = 0.05
SHARED_NO_ASK = 0.95
SHARED_NO_SHARE = 0.20
POSTED_CEILING_X_TARGET = 2.0
SHORT_FILL_RATIO = 0.50
WAVE_JACCARD_MAX = 0.50
MODEL_GAP_LABEL = 0.08
EARLY_PROP_SECONDS = 3 * 3600

# Walk-forward class gaps as of games settled on or before 2026-12-26 (report section 7.3).
DEFAULT_CLASS_GAPS = {"asof": "2026-12-26", "prot96": -0.057, "ncaab": -0.030, "other": 0.005}

_PROT_SERIES = re.compile(r"^KX[A-Z0-9]*PROT$")
_NCAAB_SERIES = re.compile(r"^KXNCAAM?B")
_PROP_SERIES = re.compile(r"^KX(NBA|NHL|NFL|NCAAF|NCAAMB|NCAAB|MLB)(PTS|REB|AST|3PT|BLK|STL|SOG|GOAL|PASS|RUSH|REC|HIT|KS|TB)")


def series_of(ticker: str) -> str:
    return (ticker or "").split("-", 1)[0]


def is_prot_yes(leg: dict) -> bool:
    # Test the series suffix, not a substring (player name "Protas" trap, CLA-712).
    return leg.get("side", "yes") == "yes" and bool(_PROT_SERIES.match(series_of(leg.get("ticker", ""))))


def is_ncaab(leg: dict) -> bool:
    return bool(_NCAAB_SERIES.match(series_of(leg.get("ticker", ""))))


def is_prop(leg: dict) -> bool:
    return bool(leg.get("player")) or bool(_PROP_SERIES.match(series_of(leg.get("ticker", ""))))


def leg_id(leg: dict) -> str:
    return f"{leg.get('ticker') or leg.get('market_ticker')}:{leg.get('side', 'yes')}"


def leg_ask(leg: dict) -> float | None:
    for k in ("side_ask", "ask"):
        v = leg.get(k)
        if isinstance(v, (int, float)):
            return float(v)
    return None


def leg_spread(leg: dict) -> float | None:
    a, b = leg.get("yes_ask"), leg.get("yes_bid")
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return round(float(a) - float(b), 4)
    return None


def parse_utc(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def game_started(leg: dict, now_utc: dt.datetime | None) -> bool:
    sb = leg.get("scoreboard") or {}
    state = sb.get("state")
    if state is not None:
        return state != "pre"
    start = parse_utc(leg.get("start_utc"))
    if start is not None and now_utc is not None:
        return start <= now_utc
    return False  # unknown -> not flagged (the audit's own UNVERIFIED path covers it)


def class_gap(leg: dict, gaps: dict) -> float:
    a = leg_ask(leg)
    if a is not None and is_prot_yes(leg) and a < PROT_YES_FLOOR:
        return gaps["prot96"]
    if is_ncaab(leg):
        return gaps["ncaab"]
    return gaps["other"]


def clip(p: float, lo: float = 0.001, hi: float = 0.999) -> float:
    return max(lo, min(hi, p))


def jaccard(a: Iterable[str], b: Iterable[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def ticket_legs(rec: dict) -> list[dict]:
    legs = rec.get("legs") or []
    return [g for g in legs if isinstance(g, dict)]


def wave_of(tag: str) -> str:
    # D26EVE_PROT_250X -> D26EVE ; D26W2_80_100X -> D26W2 ; D26_80_50X -> D26
    return (tag or "").split("_", 1)[0]


def evaluate_ticket(rec: dict, slate: list[dict], gaps: dict, now_utc: dt.datetime | None) -> list[dict]:
    """Return shadow rows for one receipt. `slate` holds every receipt of the same slate date
    placed at or before this one (including this one); the wave is the tag prefix."""
    tag = rec.get("tag") or rec.get("ticket") or rec.get("ticket_id") or ""
    legs = ticket_legs(rec)
    ids = [leg_id(g) for g in legs]
    asks = [leg_ask(g) for g in legs]
    priced = all(a is not None and a > 0 for a in asks) and len(asks) > 0
    posted = (1.0 / math.prod(asks)) if priced else None
    target = rec.get("target_multiple")
    fill = rec.get("fill_multiple") or rec.get("filled_mult")
    fill_ratio = (fill / posted) if (fill and posted) else None

    others_same_wave = [r for r in slate if r is not rec and wave_of(r.get("tag") or "") == wave_of(tag)]
    jmax = max((jaccard(ids, [leg_id(g) for g in ticket_legs(r)]) for r in others_same_wave), default=0.0)

    n_slate = max(1, len(slate))
    carry = {}
    for r in slate:
        for i in {leg_id(g) for g in ticket_legs(r)}:
            carry[i] = carry.get(i, 0) + 1

    actions = []
    if posted is not None and isinstance(target, (int, float)) and target > 0 and posted > POSTED_CEILING_X_TARGET * target:
        actions.append("R3_posted_ceiling")
    if fill_ratio is not None and fill_ratio < SHORT_FILL_RATIO:
        actions.append("R4_short_fill")
    if jmax > WAVE_JACCARD_MAX:
        actions.append("R5_wave_overlap")

    p_ask = math.prod(asks) if priced else None
    p_cls = math.prod(clip(a + class_gap(g, gaps)) for g, a in zip(legs, asks)) if priced else None

    placed_at = parse_utc(rec.get("ts_utc")) or (parse_utc(rec.get("ts_pt")).astimezone(dt.timezone.utc) if parse_utc(rec.get("ts_pt")) else None)
    rows = []
    for g, i, a in zip(legs, ids, asks):
        flags, labels = [], []
        sp = leg_spread(g)
        share = carry.get(i, 0) / n_slate
        if a is not None and is_prot_yes(g) and a < PROT_YES_FLOOR:
            flags.append("R1_prot96_swap")
        if is_ncaab(g):
            flags.append("R2_ncaab_off")
        if game_started(g, now_utc or placed_at):
            flags.append("R6_started")
        if sp is not None and sp >= WIDE_SPREAD - 1e-9:
            flags.append("R7_wide")
        if g.get("side") == "no" and a is not None and a < SHARED_NO_ASK and share > SHARED_NO_SHARE:
            flags.append("S1_shared_no_shadow")
        mp = g.get("model_p")
        basis = str(g.get("model_p_basis") or "")
        if mp is None or "no model probability" in basis:
            labels.append("L2_no_model_p")
        elif a is not None and isinstance(mp, (int, float)) and mp - a >= MODEL_GAP_LABEL:
            labels.append("L1_model_gap")
        start = parse_utc(g.get("start_utc"))
        if is_prop(g) and start is not None and placed_at is not None and (start - placed_at).total_seconds() > EARLY_PROP_SECONDS:
            labels.append("L3_early_prop")
        rows.append({
            "schema": SCHEMA,
            "slate_date": rec.get("slate_date"),
            "ticket": tag,
            "wave": wave_of(tag),
            "ts_eval_pt": dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).isoformat(timespec="seconds"),
            "leg": i,
            "sport": (g.get("sport") or "").lower() or None,
            "ask": a,
            "spread": sp,
            "is_prot_yes": is_prot_yes(g),
            "is_ncaab": is_ncaab(g),
            "flags": flags,
            "labels": labels,
            "share_day": round(share, 4),
            "ticket_posted_mult": round(posted, 2) if posted else None,
            "ticket_target": target,
            "ticket_fill_ratio": round(fill_ratio, 4) if fill_ratio is not None else None,
            "ticket_jaccard_max": round(jmax, 4),
            "ticket_actions": actions,
            "p_ticket_ask": p_ask,
            "p_ticket_class": p_cls,
            "class_gap_asof": gaps.get("asof"),
            "outcome": None,
            "graded_at": None,
        })
    return rows


def run(receipt_paths: list[str], out_path: str, gaps: dict, now_utc: dt.datetime | None) -> int:
    recs = []
    for p in receipt_paths:
        with open(p) as fh:
            r = json.load(fh)
        if isinstance(r, dict) and r.get("legs"):
            recs.append(r)
    recs.sort(key=lambda r: (r.get("slate_date") or "", r.get("ts_pt") or ""))
    n = 0
    with open(out_path, "w") as out:
        for k, rec in enumerate(recs):
            slate = [r for r in recs[: k + 1] if r.get("slate_date") == rec.get("slate_date")]
            for row in evaluate_ticket(rec, slate, gaps, now_utc):
                out.write(json.dumps(row) + "\n")
                n += 1
    return n


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--receipts", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--class-gaps")
    ap.add_argument("--now-utc")
    a = ap.parse_args(argv)
    gaps = dict(DEFAULT_CLASS_GAPS)
    if a.class_gaps:
        with open(a.class_gaps) as fh:
            gaps.update(json.load(fh))
    n = run(a.receipts, a.out, gaps, parse_utc(a.now_utc))
    print(f"wrote {n} shadow rows to {a.out}")
    return 0


# ---------------------------------------------------------------- tests (unexecuted)
def _leg(t, side="yes", ask=0.9, bid=None, **kw):
    g = {"ticker": t, "side": side, "side_ask": ask, "yes_ask": ask if side == "yes" else None,
         "yes_bid": bid, "start_utc": "2026-12-30T01:00:00+00:00", "scoreboard": {"state": "pre"}}
    g.update(kw)
    return g


class TestShadow(unittest.TestCase):
    def test_prot_suffix_not_substring(self):
        self.assertTrue(is_prot_yes(_leg("KXNBAPTSPROT-26DEC29AB-ABX1-10")))
        self.assertFalse(is_prot_yes(_leg("KXNHLPTS-26DEC29AB-ABPROTAS1-1")))  # Protas trap
        self.assertFalse(is_prot_yes(_leg("KXNBAPTSPROT-26DEC29AB-ABX1-10", side="no")))

    def test_prot96_and_ncaab_flags(self):
        rec = {"tag": "D29_X_100X", "slate_date": "2026-12-29", "target_multiple": 100,
               "legs": [_leg("KXNBAPTSPROT-26DEC29AB-ABX1-10", ask=0.93),
                        _leg("KXNBAPTSPROT-26DEC29AB-ABY1-10", ask=0.97),
                        _leg("KXNCAAMBGAME-26DEC29CD-CD", ask=0.9)]}
        rows = evaluate_ticket(rec, [rec], DEFAULT_CLASS_GAPS, None)
        self.assertEqual(rows[0]["flags"], ["R1_prot96_swap"])
        self.assertEqual(rows[1]["flags"], [])
        self.assertIn("R2_ncaab_off", rows[2]["flags"])

    def test_posted_ceiling_and_short_fill(self):
        legs = [_leg(f"KXNBAREBPROT-26DEC29AB-AB{i}-4", ask=0.5) for i in range(10)]  # posted 1024x
        rec = {"tag": "D29_Y_250X", "slate_date": "2026-12-29", "target_multiple": 250,
               "fill_multiple": 300.0, "legs": legs}
        acts = evaluate_ticket(rec, [rec], DEFAULT_CLASS_GAPS, None)[0]["ticket_actions"]
        self.assertIn("R3_posted_ceiling", acts)   # 1024 > 2 x 250
        self.assertIn("R4_short_fill", acts)       # 300/1024 = 0.29

    def test_wave_overlap(self):
        legs = [_leg(f"KXNBAREBPROT-26DEC29AB-AB{i}-4", ask=0.97) for i in range(10)]
        a = {"tag": "D29W1_100X", "slate_date": "2026-12-29", "legs": legs[:9]}
        b = {"tag": "D29W1_250X", "slate_date": "2026-12-29", "legs": legs}
        rows = evaluate_ticket(b, [a, b], DEFAULT_CLASS_GAPS, None)
        self.assertAlmostEqual(rows[0]["ticket_jaccard_max"], 0.9)
        self.assertIn("R5_wave_overlap", rows[0]["ticket_actions"])

    def test_started_and_wide(self):
        g = _leg("KXNBAPTSPROT-26DEC29AB-ABX1-10", ask=0.97, bid=0.90, scoreboard={"state": "in"})
        rec = {"tag": "D29_Z", "slate_date": "2026-12-29", "legs": [g]}
        flags = evaluate_ticket(rec, [rec], DEFAULT_CLASS_GAPS, None)[0]["flags"]
        self.assertIn("R6_started", flags)
        self.assertIn("R7_wide", flags)            # 0.07 spread

    def test_class_probability(self):
        rec = {"tag": "D29_P", "slate_date": "2026-12-29",
               "legs": [_leg("KXNBAPTSPROT-26DEC29AB-ABX1-10", ask=0.90), _leg("KXNBAGAME-26DEC29AB-AB", ask=0.90)]}
        r = evaluate_ticket(rec, [rec], DEFAULT_CLASS_GAPS, None)[0]
        self.assertAlmostEqual(r["p_ticket_ask"], 0.81)
        self.assertAlmostEqual(r["p_ticket_class"], (0.90 - 0.057) * (0.90 + 0.005))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        unittest.main(argv=[sys.argv[0]])
    else:
        sys.exit(main())
