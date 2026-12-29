#!/usr/bin/env python3
"""CLA-743 shadow prototype: cross-ticket leg-reuse guard (G-REUSE) and ledger-label lint.

RESEARCH / SHADOW ONLY. Not wired into any placer. Writes JSONL shadow rows; never
blocks, never places, never touches a SQLite database. NOT EXECUTED in the CLA-743 run
(python3 was refused by the runner); the jq programs in the report produced every number.

Feature (pre-bet, computable at build time):
    reuse_count(leg, slate) = number of tickets already built OR placed for the same
    slate_date (all waves, all labels) that contain the same (market_ticker, side).
    The candidate ticket's own copy is NOT counted.

Rule (shadow):
    if reuse_count >= REUSE_CAP (3) -> action SWITCH_PLAYER (different player/market of the
    same class and ask band; never a tighter rung of the same player, per standing order)
    exempt: *PROT YES legs with ask >= 0.96 (no reuse penalty measured: D = +0.1 pp).

Usage:
    python3 -I cla743_reuse_guard.py --slate 2026-12-29 \
        --placed data/real_kalshi_combos.jsonl --candidate /tmp/dry.json \
        --out research/claude_architect/reports/CLA-743_scripts/shadow_reuse.jsonl
"""
import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone

REUSE_CAP = 3                      # a 4th copy of the same leg on one slate is flagged
PROT_EXEMPT_ASK = 0.96
HAIRCUT_PP = {"lo": 0.005, "hi": 0.036}  # measured Dec 1-26 (stratified D = -3.6 pp)
DATE_TOKEN = re.compile(r"-(\d{2})([A-Z]{3})(\d{2})")
MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


def leg_date(ticker: str):
    m = DATE_TOKEN.search(ticker or "")
    if not m:
        return None
    yy, mon, dd = m.groups()
    return f"20{yy}-{MONTHS[mon]:02d}-{dd}"


def leg_key(leg: dict) -> str:
    t = leg.get("ticker") or leg.get("market_ticker")
    return f"{t}:{(leg.get('side') or 'yes').lower()}"


def is_prot_yes(key: str) -> bool:
    ticker, side = key.rsplit(":", 1)
    return "PROT" in ticker.split("-")[0] and side == "yes"


def placed_tickets(path: str, slate: str):
    """Yield leg-key lists for every placed combo whose legs fall on `slate`."""
    seen = set()
    with open(path) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("event") not in ("combo_fill", "combo_placed", "accept_fill"):
                continue
            legs = r.get("legs")
            if not isinstance(legs, list) or not legs or not isinstance(legs[0], dict):
                continue
            ticker = r.get("ticker")
            if ticker in seen:
                continue
            keys = [leg_key(l) for l in legs]
            if any(leg_date(k) == slate for k in keys):
                seen.add(ticker)
                yield ticker, keys


def candidate_legs(path: str):
    with open(path) as fh:
        obj = json.load(fh)
    if isinstance(obj, dict):
        obj = obj.get("legs", [])
    out = []
    for leg in obj:
        if isinstance(leg, str):
            out.append({"ticker": leg, "side": "yes"})
        else:
            out.append(leg)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slate", required=True)
    ap.add_argument("--placed", required=True)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--candidate-id", default="candidate")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    counts = Counter()
    n_tickets = 0
    for _, keys in placed_tickets(a.placed, a.slate):
        n_tickets += 1
        counts.update(set(keys))

    now = datetime.now(timezone.utc).isoformat()
    rows = []
    for leg in candidate_legs(a.candidate):
        k = leg_key(leg)
        ask = leg.get("ask", leg.get("live_ask", leg.get("side_ask")))
        rc = counts.get(k, 0)
        exempt = is_prot_yes(k) and ask is not None and ask >= PROT_EXEMPT_ASK
        flag = (rc >= REUSE_CAP) and not exempt
        rows.append({
            "schema": "cla743_reuse_shadow_v1",
            "written_at_utc": now,
            "slate_date": a.slate,
            "candidate_id": a.candidate_id,
            "leg_key": k,
            "ask": ask,
            "reuse_count_before": rc,
            "slate_tickets_seen": n_tickets,
            "prot_yes_96_exempt": exempt,
            "action": "SWITCH_PLAYER" if flag else "KEEP",
            "p_shadow": (None if ask is None else
                         round(ask - (HAIRCUT_PP["hi"] if flag else HAIRCUT_PP["lo"]), 4)),
            "outcome": None,          # filled by grading join after settlement
            "graded_at": None,
        })
    with open(a.out, "a") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print(json.dumps({"legs": len(rows), "flagged": sum(r["action"] != "KEEP" for r in rows),
                      "slate_tickets_seen": n_tickets}))
    return 0


def ledger_label_lint(legs_all_path: str, combos_path: str):
    """Return label defects found in the CLA-743 audit (section 8). Read-only."""
    sold = {}
    with open(combos_path) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("event") == "close":
                sold[r.get("ticker")] = r
    defects = []
    seen = set()
    with open(legs_all_path) as fh:
        for line in fh:
            r = json.loads(line)
            c = r.get("combo")
            if c in seen:
                continue
            seen.add(c)
            if r.get("placed") is None:
                defects.append({"combo": c, "defect": "PLACED_TS_MISSING"})
            if r.get("ticket_won") and c in sold and (r.get("ticket_n_missed") or 0) > 0:
                defects.append({"combo": c, "defect": "CASHOUT_LABELLED_WON"})
            if r.get("ticket_won") and r.get("ticket_n_missed") is None and c in sold:
                defects.append({"combo": c, "defect": "CASHOUT_WON_UNVERIFIED"})
    return defects


if __name__ == "__main__":
    sys.exit(main())
