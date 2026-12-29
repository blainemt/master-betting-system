#!/usr/bin/env python3
"""CLA-565 shadow writer: cross-sport sharp-account / niche-model flags.

RESEARCH ONLY. Never executed in the authoring session (python3 needed
approval in the parallel runner). Reads only JSONL panels under
research/claude_architect/reports/ and writes shadow rows; it opens no
database, sends no order or RFQ, and changes no live code.

Schema: cla565.sharp_transfer_shadow.v1 (one row per candidate leg).
Flags are labels for audit/post-mortem only; p_use always equals the
Kalshi mid (the mid is the leg probability, CLA-274 / CLA-545).

Self-test: --selftest must reproduce the README P4 check value
(NBA YES floor legs filled by the shadow maker rule: 544 legs,
82.2% hit, -2.9 pp against the last mid) from CLA-185 featx.jsonl.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "cla565.sharp_transfer_shadow.v1"
HOLDOUT_START = "2026-12-27"  # results on/after this date stay sealed
SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

# Thresholds (fixed before any forward data; see report section 5)
TIGHT_W = 0.05          # max ask-bid width for a usable quote
DIP_TICK = 0.01         # resting price = first bid + 1c
BOOK_GAP = 0.03         # |book fair - Kalshi first mid| for S565-2
FLB_MIN = 0.85          # S565-4 favourite band floor


def norm_sport(s: str | None) -> str | None:
    if s is None:
        return None
    s = s.lower()
    return {"cbb": "ncaab", "cfb": "ncaaf"}.get(s, s)


def floor_dip_flag(row: dict) -> bool:
    """S565-1: NBA YES floor whose ask dipped to first bid + 1c after listing."""
    fa, fmid, amin = row.get("fa"), row.get("fmid"), row.get("amin")
    if fa is None or fmid is None or amin is None:
        return False
    first_bid = 2 * fmid - fa
    rest = first_bid + DIP_TICK
    # Same float tolerance as the jq stage: compare in integer cents.
    rest_c, fa_c, amin_c = round(rest * 100), round(fa * 100), round(amin * 100)
    return rest_c < fa_c and amin_c <= rest_c


def book_gap(row: dict) -> float | None:
    """S565-2: as-of book open fair minus FIRST Kalshi mid (our side)."""
    bo = row.get("bo")
    p = bo.get("p") if isinstance(bo, dict) else row.get("pbo")
    if p is None or row.get("fmid") is None:
        return None
    return p - row["fmid"]


def build_row(row: dict) -> dict | None:
    sport = norm_sport(row.get("s") or row.get("sp") or row.get("sport"))
    if sport not in SPORTS:
        return None
    d = row.get("d") or row.get("date")
    a, b = row.get("a"), row.get("b")
    if a is None or b is None or (a - b) > TIGHT_W + 1e-9:
        return None
    mid = row.get("mid", (a + b) / 2)
    side = row.get("sd") or row.get("side")
    cls = row.get("c")
    flags = []
    if sport == "nba" and side == "yes" and cls == "floor" and a >= 0.80 and floor_dip_flag(row):
        flags.append("S565_1_FLOOR_DIP")
    g = book_gap(row)
    if g is not None and abs(g) >= BOOK_GAP:
        flags.append("S565_2_BOOK_GAP_UP" if g > 0 else "S565_2_BOOK_GAP_DN")
    if sport == "ncaab" and cls == "tot" and g is not None and g <= -BOOK_GAP:
        flags.append("S565_3_NCAAB_TOT_DISAGREE")  # research only; NCAAB banned live
    graded = d is not None and d < HOLDOUT_START and row.get("y") is not None
    return {
        "schema": SCHEMA,
        "leg": row.get("l") or row.get("t"),
        "sport": sport,
        "date": d,
        "side": side,
        "cls": cls,
        "ask": a,
        "bid": b,
        "mid": round(mid, 4),
        "first_ask": row.get("fa"),
        "first_mid": row.get("fmid"),
        "amin": row.get("amin"),
        "book_gap_open": None if g is None else round(g, 4),
        "flags": flags,
        "p_use": round(mid, 4),
        "live_effect": "none",
        "y": row.get("y") if graded else None,
    }


def read_jsonl(path: Path):
    with path.open() as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                yield obj


def selftest(featx: Path) -> int:
    n = hits = 0
    gap_sum = 0.0
    for r in read_jsonl(featx):
        if r.get("s") != "nba" or r.get("sd") != "yes":
            continue
        need = ("a", "b", "fa", "fmid", "amin", "y", "mid")
        if any(r.get(k) is None for k in need):
            continue
        if (r["a"] - r["b"]) > TIGHT_W or r.get("d", "9") >= HOLDOUT_START:
            continue
        if not (0.80 <= r["fa"] < 0.99):
            continue
        if not floor_dip_flag(r):
            continue
        n += 1
        hits += r["y"]
        gap_sum += r["y"] - r["mid"]
    ok = n == 544 and round(100 * hits / n, 1) == 82.2 and round(100 * gap_sum / n, 1) == -2.9
    print(json.dumps({"n": n, "hit": round(100 * hits / max(n, 1), 1),
                      "v_last": round(100 * gap_sum / max(n, 1), 1), "ok": ok}))
    # Note: the jq stage compares floats directly; if n differs by a few legs,
    # the integer-cent comparison above is the cause; report both, do not tune.
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--selftest", type=Path, help="path to CLA-185 featx.jsonl")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest(args.selftest)
    if not args.inp or not args.out:
        ap.error("--in and --out are required unless --selftest is given")
    with args.out.open("w") as fh:
        for r in read_jsonl(args.inp):
            row = build_row(r)
            if row is not None:
                fh.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
