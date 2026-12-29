#!/usr/bin/env python3
"""CLA-479 harvest-flag shadow writer (research only; NOT executed in the authoring session).

Purpose: tag every candidate or placed Kalshi ticket-leg with the pre-bet flags derived from the
reddit_alpha catalog section 2 ("Top actionable discoveries"), plus the standing S3 cuts and a reuse
counter, and write one shadow JSONL row per leg (schema cla479.harvest_flags.leg.v1) and one per
ticket (cla479.harvest_flags.ticket.v1). It never places orders, never sends RFQs, never opens a
database, and never reads results dated Dec 27, 2026 or later.

The jq programs in README.md are the reference. First run:  python3 cla479_harvest_flags_shadow.py --selftest
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from datetime import datetime
from typing import Iterable

SCHEMA_LEG = "cla479.harvest_flags.leg.v1"
SCHEMA_TICKET = "cla479.harvest_flags.ticket.v1"
SEALED_FROM = "2026-12-27"  # holdout: never grade legs on or after this date in research

# Thresholds (report section 7). Shadow-only unless marked STANDING.
PROT_FLOOR = 0.96          # STANDING: *PROT YES legs need ask >= 96c
STEAM_AG_C = -2            # pre-placement mid drift against our side, cents (catalog #6)
H12_HOURS = 12.0           # placement at least 12 h before start (catalog #7)
WIDE_C = 5                 # quote width in cents (reference rule from CLA-453)
REUSE_WARN = 5             # same leg on 5+ tickets of one slate


def mid_of(bid, ask):
    if bid is None or ask is None or bid < 0.30:  # empty-book trap: bid under 30c gives no usable mid
        return None
    return round((bid + ask) / 2.0, 4)


def hours_to_start(placed_ts: str | None, start_ts: str | None):
    if not placed_ts or not start_ts:
        return None
    a = datetime.fromisoformat(placed_ts)
    b = datetime.fromisoformat(start_ts)
    return round((b - a).total_seconds() / 3600.0, 3)


def s3_flags(leg: dict) -> list[str]:
    out = []
    if leg.get("cls") == "PROT_FLOOR_YES" and leg["ask"] < PROT_FLOOR:
        out.append("S3_PROT_LT96")
    if leg.get("cls") == "STD_PROP_YES":
        out.append("S3_STD_YES")
    if leg.get("sport") == "ncaab":
        out.append("S3_NCAAB")
    return out


def harvest_flags(leg: dict) -> list[str]:
    out = []
    ask, mid = leg["ask"], leg.get("mid")
    if ask < 0.85:
        out.append("H15_B_LT85")
    if ask >= 0.98:
        out.append("H15_B98_EFFICIENCY")
    tla, tlb = leg.get("tl_ask"), leg.get("tl_bid")
    if mid is not None and tla is not None and tlb is not None and tlb > 0:
        pmv = round((mid - (tla + tlb) / 2.0) * 100)
        leg["pmv"] = pmv
        if pmv <= STEAM_AG_C:
            out.append("H6_STEAM_AGAINST")
    hrs = hours_to_start(leg.get("placed_ts"), leg.get("start_ts"))
    leg["hrs"] = hrs
    if hrs is not None and hrs < 0:
        out.append("H7_INPLAY")
    if hrs is not None and hrs >= H12_HOURS:
        out.append("H7_H12")
    if leg.get("width_c") is not None and leg["width_c"] >= WIDE_C:
        out.append("REF_WIDE5")
    if leg.get("cal_p") is not None and abs(leg["cal_p"] - ask) < 1e-9:
        out.append("H4_PROB_IS_ASK_PROXY")
    return out


def leg_rows(legs: Iterable[dict]) -> list[dict]:
    legs = [dict(x) for x in legs]
    for x in legs:
        x["mid"] = x.get("mid", mid_of(x.get("bid"), x.get("ask")))
    reuse = Counter((x["ticker"], x["side"]) for x in legs)
    rows = []
    for x in legs:
        s3 = s3_flags(x)
        hf = harvest_flags(x)
        n_reuse = reuse[(x["ticker"], x["side"])]
        rows.append({
            "schema": SCHEMA_LEG,
            "slate_date": x["slate_date"],
            "ticket_id": x.get("ticket_id"),
            "ticker": x["ticker"],
            "side": x["side"],
            "sport": x.get("sport"),
            "cls": x.get("cls"),
            "ask": x["ask"],
            "bid": x.get("bid"),
            "mid": x["mid"],
            "p_leg": x["mid"],  # mid is the leg probability (CLA-274, CLA-463)
            "pmv_c": x.get("pmv"),
            "hrs_to_start": x.get("hrs"),
            "reuse_n": n_reuse,
            "reuse_warn": n_reuse >= REUSE_WARN,
            "standing_s3": s3,
            "harvest_flags": hf,
            "shadow_only": True,
            "sealed": x["slate_date"] >= SEALED_FROM,
        })
    return rows


def random_drop_null(n: int, misses: int, k: int) -> float:
    """P(a random k-of-n drop removes every miss), Π_{i<M} (k−i)/(n−i) (CLA-473)."""
    if misses == 0 or k < misses or k >= n:
        return 0.0
    p = 1.0
    for i in range(misses):
        p *= (k - i) / (n - i)
    return p


def ticket_counterfactual(rows: list[dict], rule) -> dict:
    """rows: graded leg rows (need 'y'); rule(row) -> True means drop. Sealed rows are refused."""
    if any(r["sealed"] for r in rows):
        raise ValueError("sealed holdout row passed to a research counterfactual")
    by_t: dict[str, list[dict]] = {}
    for r in rows:
        by_t.setdefault(r["ticket_id"], []).append(r)
    out = {"tickets": 0, "rescued": 0, "random_null": 0.0, "dropped_hits": 0, "dropped_misses": 0}
    for legs in by_t.values():
        drop = [r for r in legs if rule(r)]
        keep = [r for r in legs if not rule(r)]
        m = sum(1 - r["y"] for r in legs)
        out["tickets"] += 1
        out["dropped_hits"] += sum(r["y"] for r in drop)
        out["dropped_misses"] += sum(1 - r["y"] for r in drop)
        if drop and keep and all(r["y"] == 1 for r in keep) and any(r["y"] == 0 for r in drop):
            out["rescued"] += 1
        if keep:
            out["random_null"] += random_drop_null(len(legs), m, len(drop))
    out["random_null"] = round(out["random_null"], 4)
    return out


def ticket_rows(rows: list[dict]) -> list[dict]:
    by_t: dict[str, list[dict]] = {}
    for r in rows:
        by_t.setdefault(r["ticket_id"], []).append(r)
    out = []
    for t, legs in by_t.items():
        mids = [r["mid"] for r in legs if r["mid"] is not None]
        out.append({
            "schema": SCHEMA_TICKET,
            "ticket_id": t,
            "n_legs": len(legs),
            "n_standing_s3": sum(1 for r in legs if r["standing_s3"]),
            "n_harvest_flagged": sum(1 for r in legs if r["harvest_flags"]),
            "n_reuse_warn": sum(1 for r in legs if r["reuse_warn"]),
            "n_inplay": sum(1 for r in legs if "H7_INPLAY" in r["harvest_flags"]),
            "p_all_mid": math.prod(mids) if len(mids) == len(legs) else None,
            "mult_ask": math.prod(1.0 / r["ask"] for r in legs),
            "verdict": "SHADOW_LOG_ONLY",
        })
    return out


def _selftest() -> None:
    base = dict(slate_date="2026-12-20", sport="nba", bid=0.94, tl_ask=0.95, tl_bid=0.94,
                placed_ts="2026-12-20T12:00:00-08:00", start_ts="2026-12-20T16:00:00-08:00", width_c=1)
    legs = [
        dict(base, ticket_id="T1", ticker="A", side="yes", cls="PROT_FLOOR_YES", ask=0.95, y=0),
        dict(base, ticket_id="T1", ticker="B", side="no", cls="PROP_CEILING_NO", ask=0.95, y=1),
        dict(base, ticket_id="T2", ticker="B", side="no", cls="PROP_CEILING_NO", ask=0.95, y=1),
        dict(base, ticket_id="T2", ticker="C", side="no", cls="TAIL_TOTAL_NO", ask=0.90, bid=0.89,
             tl_ask=0.93, tl_bid=0.92, start_ts="2026-12-20T11:00:00-08:00", y=1),
    ]
    rows = leg_rows(legs)
    for r, src in zip(rows, legs):
        r["y"] = src["y"]
    assert rows[0]["standing_s3"] == ["S3_PROT_LT96"], rows[0]
    assert rows[1]["reuse_n"] == 2 and not rows[1]["reuse_warn"]
    assert "H6_STEAM_AGAINST" in rows[3]["harvest_flags"], rows[3]
    assert "H7_INPLAY" in rows[3]["harvest_flags"], rows[3]
    assert rows[3]["pmv_c"] == -3
    cf = ticket_counterfactual(rows, lambda r: bool(r["standing_s3"]))
    assert cf["rescued"] == 1 and abs(cf["random_null"] - 0.5) < 1e-9, cf
    assert abs(random_drop_null(10, 2, 4) - (4 / 10) * (3 / 9)) < 1e-12
    sealed = [dict(rows[0], sealed=True)]
    try:
        ticket_counterfactual(sealed, lambda r: True)
        raise AssertionError("sealed row accepted")
    except ValueError:
        pass
    t = ticket_rows(rows)
    assert len(t) == 2 and t[0]["verdict"] == "SHADOW_LOG_ONLY"
    print("selftest ok")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs", help="JSONL of candidate or placed legs (fields as in _selftest)")
    ap.add_argument("--out-legs")
    ap.add_argument("--out-tickets")
    a = ap.parse_args(argv)
    if a.selftest:
        _selftest()
        return 0
    if not (a.legs and a.out_legs and a.out_tickets):
        ap.error("--legs, --out-legs and --out-tickets are required")
    with open(a.legs) as fh:
        legs = [json.loads(line) for line in fh if line.strip()]
    rows = leg_rows(legs)
    with open(a.out_legs, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    with open(a.out_tickets, "w") as fh:
        for r in ticket_rows(rows):
            fh.write(json.dumps(r) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
