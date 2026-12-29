#!/usr/bin/env python3
"""Exp 158 / IDEA-216: receipt side_ask check for the experiment-cycle hook.

PAPER / READ-ONLY. Does not edit the hash-locked exp157_floor_tier_score_v2.py.
Report only: never blocks the cycle (exit 0 unless usage is wrong).

For each receipt in the window, every leg:
  - missing side_ask -> MISSING_SIDE_ASK
  - NO legs with side_ask and bid_at_place present:
      |side_ask - (1 - bid_at_place)| > 0.02 -> MISMATCH
      (bid_at_place is the YES bid on older receipts; 1 - bid_at_place is the
      place-time NO ask. Tolerance is 2 cents.)
  - NO legs with side_ask but no bid_at_place -> CANNOT_CHECK (reported, not a mismatch)

Usage (cycle hook, default window Dec 3+):
  python3 exp158_receipt_side_check.py
  python3 exp158_receipt_side_check.py --start 2026-12-02   # Dec 2 test (expect missing side_ask)
  python3 exp158_receipt_side_check.py --receipt PATH
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

PT = timezone(timedelta(hours=-8))
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/strategy_lab"
SNIPE = ROOT / "research/live_snipe"
REAL_BETS = ROOT / "data/real_bets"
JSONL = ROOT / "data/real_kalshi_combos.jsonl"
OUT = HERE / "exp158_receipt_side_check_results.json"
TOL = 0.02


def now_pt():
    return datetime.now(PT).strftime("%Y-%m-%d %I:%M:%S %p PT")


def fnum(*vals):
    for v in vals:
        if v is None or v == "":
            continue
        try:
            return float(v)
        except (TypeError, ValueError):
            continue
    return None


def night_of(rec):
    if rec.get("slate_date"):
        return str(rec["slate_date"])[:10]
    for k in ("ts_pt", "ts_rfq", "placed_at", "ts", "created_time", "date", "night"):
        v = rec.get(k)
        if v:
            s = str(v)
            if len(s) >= 10 and s[0:4].isdigit():
                return s[:10]
    return None


def iter_receipt_files(extra):
    paths = []
    if SNIPE.exists():
        for pat in ("placed_*.json", "*dry_receipt*.json", "dry_placed_*.json", "paper_placed_*.json"):
            paths.extend(SNIPE.rglob(pat))
    if REAL_BETS.exists():
        for p in REAL_BETS.glob("*"):
            if p.is_file() and p.suffix == ".json" and "receipt" in p.name.lower():
                paths.append(p)
    for p in extra:
        paths.append(Path(p))
    seen, out = set(), []
    for p in paths:
        rp = p.resolve() if p.exists() else p
        if rp in seen or not p.exists():
            continue
        seen.add(rp)
        out.append(p)
    return out


def load_receipts(extra):
    recs = []
    for p in iter_receipt_files(extra):
        try:
            obj = json.loads(p.read_text())
        except Exception:
            continue
        items = obj if isinstance(obj, list) else [obj]
        for rec in items:
            if not isinstance(rec, dict) or not isinstance(rec.get("legs"), list):
                continue
            if not rec["legs"] or not isinstance(rec["legs"][0], dict):
                continue
            rec = dict(rec)
            rec["_src_path"] = str(p.relative_to(ROOT)) if str(p).startswith(str(ROOT)) else str(p)
            recs.append(rec)
    if JSONL.exists():
        for line in JSONL.open():
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            legs = r.get("legs") or []
            if not (isinstance(legs, list) and legs and isinstance(legs[0], dict)):
                continue
            r = dict(r)
            r["_src_path"] = "data/real_kalshi_combos.jsonl"
            recs.append(r)
    return recs


def check_leg(leg):
    side = str(leg.get("side") or "yes").lower()
    sa = fnum(leg.get("side_ask"))
    bp = fnum(leg.get("bid_at_place"))
    row = dict(
        ticker=leg.get("ticker") or leg.get("t"),
        side=side,
        side_ask=sa,
        bid_at_place=bp,
        one_minus_bid_at_place=None if bp is None else round(1.0 - bp, 6),
        status=None,
        abs_diff=None,
    )
    if sa is None:
        row["status"] = "MISSING_SIDE_ASK"
        return row
    if side != "no":
        row["status"] = "OK_YES"
        return row
    if bp is None:
        row["status"] = "CANNOT_CHECK"
        return row
    diff = abs(sa - (1.0 - bp))
    row["abs_diff"] = round(diff, 6)
    row["status"] = "MISMATCH" if diff > TOL + 1e-12 else "OK"
    return row


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2026-12-03", help="inclusive slate date (PT). Cycle default: 2026-12-03")
    ap.add_argument("--receipt", action="append", default=[], help="extra receipt path (repeatable)")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args(argv)

    recs = load_receipts(args.receipt)
    seen = set()
    recs_sorted = sorted(recs, key=lambda r: 0 if "placed_" in str(r.get("_src_path", "")) else 1)
    tickets = []
    for rec in recs_sorted:
        night = night_of(rec)
        if night is None or night < args.start:
            continue
        tag = rec.get("tag") or rec.get("ticker") or rec.get("mve")
        key = (tag, rec.get("order_id"), len(rec.get("legs") or []))
        if key in seen:
            continue
        seen.add(key)
        legs = [check_leg(z) for z in rec["legs"] if isinstance(z, dict)]
        tickets.append(dict(
            tag=tag,
            source=rec.get("_src_path"),
            night=night,
            paper=rec.get("paper"),
            n_legs=len(legs),
            n_no=sum(1 for x in legs if x["side"] == "no"),
            n_missing_side_ask=sum(1 for x in legs if x["status"] == "MISSING_SIDE_ASK"),
            n_mismatch=sum(1 for x in legs if x["status"] == "MISMATCH"),
            n_cannot_check=sum(1 for x in legs if x["status"] == "CANNOT_CHECK"),
            n_ok=sum(1 for x in legs if x["status"] in ("OK", "OK_YES")),
            missing=[x for x in legs if x["status"] == "MISSING_SIDE_ASK"],
            mismatches=[x for x in legs if x["status"] == "MISMATCH"],
            cannot_check=[x for x in legs if x["status"] == "CANNOT_CHECK"],
        ))

    n_t = len(tickets)
    n_miss = sum(t["n_missing_side_ask"] for t in tickets)
    n_mis = sum(t["n_mismatch"] for t in tickets)
    n_cc = sum(t["n_cannot_check"] for t in tickets)
    out = dict(
        exp=158,
        idea="IDEA-216",
        paper_only=True,
        report_only=True,
        does_not_block=True,
        generated_at_pt=now_pt(),
        window_start=args.start,
        tolerance_cents=2,
        check="NO-leg |side_ask - (1 - bid_at_place)| <= 0.02; also report missing side_ask",
        n_tickets=n_t,
        n_missing_side_ask=n_miss,
        n_mismatch=n_mis,
        n_cannot_check=n_cc,
        tickets=tickets,
        verdict=("CLEAN" if n_t and n_miss == 0 and n_mis == 0
                 else "NO_RECEIPTS" if n_t == 0
                 else "ISSUES_REPORTED"),
    )
    Path(args.out).write_text(json.dumps(out, indent=2) + "\n")

    lines = [
        f"Exp 158 / IDEA-216 receipt side_ask check. REPORT ONLY, does not block. {out['generated_at_pt']}",
        f"Window start {args.start}. Tolerance 2c on |side_ask - (1 - bid_at_place)| for NO legs.",
        f"n_tickets={n_t}  missing_side_ask={n_miss}  mismatches={n_mis}  cannot_check={n_cc}  verdict={out['verdict']}",
    ]
    if n_t == 0:
        lines.append("No receipts in this window.")
    for t in tickets:
        lines.append(
            f"  [{t['night']}] {t['tag']}  n={t['n_legs']} NO={t['n_no']}  "
            f"missing={t['n_missing_side_ask']} mismatch={t['n_mismatch']} cannot_check={t['n_cannot_check']}  "
            f"src={t['source']}"
        )
        for x in t["mismatches"]:
            lines.append(
                f"    MISMATCH {x['ticker']} side={x['side']} side_ask={x['side_ask']} "
                f"1-bid_at_place={x['one_minus_bid_at_place']} abs_diff={x['abs_diff']}"
            )
        if t["n_missing_side_ask"]:
            tks = [x["ticker"] for x in t["missing"][:5]]
            more = t["n_missing_side_ask"] - len(tks)
            lines.append("    MISSING_SIDE_ASK " + ", ".join(str(x) for x in tks) + (f" (+{more} more)" if more > 0 else ""))
    lines.append("Exit 0 (report only). Cycle may continue.")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
