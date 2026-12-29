#!/usr/bin/env python3
"""Tag and grade Bd's NHL points-NO legs at ask >= 0.90 as R4 out-of-sample data.

Hypothesis (Model Researcher R4, 002c96813; LEGS_FINDINGS_DEC03): NHL player-points
NO at ask >= 0.90 hits about 10.5 points under the ask (TEST 2025-26: hit .8435 vs
ask .9485, gap -10.50, n=850, 175 games).

Source ticket: research/live_snipe/dec03_hp/placed_Bd.json, order
01a23d23-f768-71d2-9692-3c2bf63df178, placed 2026-12-03 10:21:33 AM PT.
Blindspots note: research/blindspots/2026-12-03_bd-nhl-no-90-block-bypassed.md.

Usage (from repo root):
  python3 research/forward_checks/r4_nhl_no90_grade.py          # ingest new + grade settled
  python3 research/forward_checks/r4_nhl_no90_grade.py --no-fetch
Idempotent: appends only new tagged legs; fills result only when a pending market settles.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fc_common as C

LEGS = HERE / "r4_nhl_no90_oos.jsonl"
REPORT = HERE / "r4_nhl_no90_report.json"
DEFAULT_TICKET = C.ROOT / "research/live_snipe/dec03_hp/placed_Bd.json"
TARGET_ORDER = "01a23d23-f768-71d2-9692-3c2bf63df178"
ASK_MIN = 0.90
HYPOTHESIS = (
    "NHL points NO at ask >= 0.90 hits ~10.5 pts under the ask "
    "(R4 002c96813; TEST 2025-26 hit .8435 vs ask .9485)"
)


def leg_key(row: dict) -> tuple:
    return (row.get("order_id"), row.get("ticker"), str(row.get("side") or "").lower())


def ingest(path: Path) -> list[dict]:
    rec = json.loads(path.read_text())
    order_id = rec.get("order_id") or rec.get("order", {}).get("order_id")
    if TARGET_ORDER and order_id != TARGET_ORDER:
        raise SystemExit(f"expected order {TARGET_ORDER}, got {order_id} in {path}")
    tagged = []
    for L in rec.get("legs") or []:
        if not C.is_nhl_points(L):
            continue
        if str(L.get("side") or "").lower() != "no":
            continue
        ask = C.ask_of(L)
        if ask is None or ask < ASK_MIN:
            continue
        src = C.ask_source_of(L)
        tagged.append({
            "tracker": "r4_nhl_no90_oos",
            "hypothesis": HYPOTHESIS,
            "order_id": order_id,
            "tag": rec.get("tag"),
            "placed_time_pt": rec.get("ts_pt"),
            "ticker": L["ticker"],
            "leg": L.get("leg"),
            "side": "no",
            "sport": L.get("sport") or "nhl",
            "market": L.get("market") or "KXNHLPTS",
            "game": L.get("game"),
            "tip": L.get("tip"),
            "ask": ask,
            "ask_source": src,
            "ask_resolution": C.ask_resolution_note(L, ask, src),
            "ask_at_place_raw": C.fnum(L.get("ask_at_place")),
            "yes_ask_at_place": C.fnum(L.get("yes_ask_at_place")),
            "yes_bid_at_place": C.fnum(L.get("yes_bid_at_place"), L.get("bid_at_place")),
            "implied_no_ask": (
                round(1.0 - C.fnum(L.get("yes_bid_at_place"), L.get("bid_at_place")), 4)
                if C.fnum(L.get("yes_bid_at_place"), L.get("bid_at_place")) is not None
                else None
            ),
            "side_ask": C.fnum(L.get("side_ask")),
            "live_ask": C.fnum(L.get("live_ask"), L.get("ask")),
            "cal_use": C.fnum(L.get("cal_use")),
            "source_file": str(path.relative_to(C.ROOT)) if path.is_relative_to(C.ROOT) else str(path),
            "market_status": None,
            "result": None,
            "hit": None,
            "settled_time": None,
            "graded_at_pt": None,
        })
    return tagged


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ticket", type=Path, default=DEFAULT_TICKET)
    ap.add_argument("--no-fetch", action="store_true")
    args = ap.parse_args()

    existing = C.load_jsonl(LEGS)
    have = {leg_key(r) for r in existing}
    new_rows = [r for r in ingest(args.ticket) if leg_key(r) not in have]
    if new_rows:
        C.append_jsonl(LEGS, new_rows)
        print(f"ingested {len(new_rows)} new NHL NO >= {ASK_MIN:.2f} legs -> {LEGS}")
    else:
        print(f"no new legs to ingest ({len(existing)} already tagged)")

    rows = C.load_jsonl(LEGS)
    n_new_settled = 0
    if not args.no_fetch:
        now = C.now_pt_iso()
        updated = []
        for r in rows:
            if r.get("result") in C.SETTLED_RESULT:
                updated.append(r)
                continue
            try:
                m = C.public_market(r["ticker"])
            except Exception as e:
                print(f"[warn] {r['ticker']}: {e}")
                updated.append(r)
                continue
            u = C.grade_row(r, m, now)
            if u.get("result") in C.SETTLED_RESULT and r.get("result") not in C.SETTLED_RESULT:
                n_new_settled += 1
                print(f"settled {u['ticker']} result={u['result']} hit={u['hit']} ask={u['ask']}")
            elif u.get("void") and not r.get("void"):
                print(f"void {u['ticker']} result={u.get('result')} status={u.get('market_status')}")
            updated.append(u)
        C.write_jsonl_atomic(LEGS, updated)
        rows = updated

    s = C.summarize(rows, "NHL PTS NO >=.90")
    # Also report vs the R4 historical gap of -0.105
    if s["n"]:
        s["r4_historical_gap"] = -0.105
        s["gap_vs_r4_hist"] = round(s["gap"] - (-0.105), 6)
    out = {
        "tracker": "r4_nhl_no90_oos",
        "hypothesis": HYPOTHESIS,
        "run_at_pt": C.now_pt_iso(),
        "legs_file": str(LEGS.relative_to(C.ROOT)),
        "n_tagged": len(rows),
        "n_newly_settled": n_new_settled,
        "summary": s,
        "ask_convention": (
            "side_ask if present; else NO: 1-bid_at_place (ask_at_place is the YES "
            "quote on these receipts); else live_ask/ask. Never raw ask_at_place on NO."
        ),
    }
    REPORT.write_text(json.dumps(out, indent=2) + "\n")
    print(C.fmt_summary(s))
    print(f"tagged {len(rows)} (target is forward OOS for R4; not yet a test of -10.5 until n is large)")
    print(f"wrote {REPORT}")


if __name__ == "__main__":
    main()
