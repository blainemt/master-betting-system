#!/usr/bin/env python3
"""CLA-703 booster count v2.2 shadow prototype (research only).

NOT EXECUTED IN THIS RUNNER. python3 needed approval in the Claude Architect
parallel runner on 2026-12-28, so this file is a line-by-line port of the jq
stages that DID run:

    stage_f_leg_features.jq  -> leg_features(row)
    stage_t_ticket_count.jq  -> ticket_count(obj)
    stage_d_dabble16.jq      -> dabble16(obj)

The expected outputs written by those jq stages are in expected_*.jsonl, and
test_cla703_v22.py asserts this port reproduces them field by field.

Scope and safety:
- Reads pool-style rows as data. Never calls Kalshi, the Odds API or any
  database. Never places orders or RFQs. Writes shadow JSONL only.
- Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Anything else BLOCKs.
- Kalshi: NCAAB BLOCK, unprotected YES player props BLOCK, player NO ceilings
  BLOCK, *PROT YES needs a fresh mid of at least 0.96, Protected Picks must be
  on (ticket_count returns an error otherwise).
- Dabble: exactly 16 legs on 16 different events, or no slip at all (SHORT).
- Two-sided mids are never capped at 0.97 (CLA-669 section 3.1b); the 0.97
  ceiling here is a booster band edge, not a cap.

Usage (on a box that allows Python):
    python3 cla703_booster_count_v22.py --legs pool_rows.jsonl --venue dabble --out shadow.jsonl
    python3 cla703_booster_count_v22.py --ticket ticket.json
    python3 cla703_booster_count_v22.py --dabble slate.json
"""

import argparse
import json
import math
import re
import sys

LEG_SCHEMA = "cla703.leg_features.v22"
TICKET_SCHEMA = "cla703.ticket_count.v22"
DABBLE_SCHEMA = "cla703.dabble16.v22"

CORE6 = ("nba", "nfl", "nhl", "ncaab", "cbb", "ncaam", "ncaamb", "ncaaf", "mlb")
NCAAB_LABELS = ("ncaab", "cbb", "ncaam", "ncaamb")
POOLED_DN2_RATE = 0.0865  # pooled DN2 base rate of in-band tight legs, Dec 3-26 (c703)
DABBLE_LEGS = 16


def _alt(value, default):
    """jq `value // default`: null AND false fall through to the default."""
    if value is None or value is False:
        return default
    return value


def _jq_round(x):
    """jq round(): half away from zero (C round)."""
    return math.floor(abs(x) + 0.5) * (1 if x >= 0 else -1)


def _r6(x):
    return _jq_round(x * 1000000) / 1000000


def _prod(values):
    out = 1
    for v in values:
        out = out * v
    return out


def _sum(values):
    """jq add over a non-empty list; callers handle the empty case."""
    out = None
    for v in values:
        out = v if out is None else out + v
    return out


def leg_class(series, side, is_prot):
    if series == "":
        return "unknown"
    if "TOTAL" in series:
        return "tail_total"
    if re.search("SPREAD|GAME", series):
        return "team_line"
    if side == "yes":
        if series.endswith("PROT") or is_prot is True:
            return "prot_yes"
        return "unprot_yes_prop"
    if side == "no":
        return "player_no"
    return "unknown"


def leg_features(row):
    """Port of stage_f_leg_features.jq (def legf)."""
    r = row
    sp = str(_alt(r.get("sport"), "")).lower()
    tk = _alt(r.get("ticker"), "")
    se = _alt(r.get("series"), "")
    sd = str(_alt(r.get("side"), "")).lower()
    vn = str(_alt(r.get("venue"), "kalshi")).lower()
    core = sp in CORE6
    nc = (sp in NCAAB_LABELS) or tk.startswith("KXNCAAMB")
    cls = leg_class(se, sd, r.get("is_prot"))

    now = r.get("k_mid_now")
    first = r.get("k_mid_first")
    age = r.get("requote_age_s")
    w_now = r.get("k_width_now")
    w_first = r.get("k_width_first")

    if now is None:
        rq = "MISSING"
    elif age is None or age > 60 or w_now is None or w_now > 5:
        rq = "STALE"
    else:
        rq = "FRESH"
    pf = now if rq == "FRESH" else None
    dk = _r6(now - first) if (now is not None and first is not None) else None
    ft = (w_first is not None) and (5 >= w_first)
    nev = len(_alt(r.get("event"), "")) == 0

    kb = []
    if not core:
        kb.append("SPORT")
    if nc:
        kb.append("NCAAB")
    if cls == "unknown":
        kb.append("CLASS_UNKNOWN")
    if cls == "unprot_yes_prop":
        kb.append("UNPROT_YES_PROP")
    if cls == "player_no":
        kb.append("PLAYER_NO_CEILING")
    if nev:
        kb.append("EVENT_MISSING")
    if cls == "prot_yes" and pf is not None and 0.96 > pf:
        kb.append("PROT_FLOOR_96")

    db = []
    if not core:
        db.append("SPORT")
    if nev:
        db.append("EVENT_MISSING")
    if cls == "unknown":
        db.append("CLASS_UNKNOWN")

    fe = max(_alt(r.get("floor"), 0), 0.85)
    if pf is None:
        bok = False
    elif cls == "prot_yes":
        bok = pf >= max(fe, 0.96) and 0.99 >= pf
    elif cls == "unknown":
        bok = False
    else:
        bok = pf >= fe and 0.97 >= pf

    tg = []
    if nc and ft and dk is not None and (0 - 0.02) >= dk:
        tg.append("NCAAB_DN2")
    if nc and cls in ("team_line", "tail_total") and pf is not None and pf >= 0.95:
        tg.append("NCAAB_TOP_TAIL")
    if cls == "player_no":
        tg.append("STALE_SENSITIVE")
    if not ft:
        tg.append("FIRST_QUOTE_WIDE")

    blk = db if vn == "dabble" else kb
    if len(blk) > 0:
        dec = "BLOCK"
    elif rq != "FRESH":
        dec = "REQUOTE"
    elif vn == "dabble" and "NCAAB_DN2" in tg:
        dec = "DROP_SHADOW_DN2"
    elif not bok:
        dec = "DROP_BAND"
    else:
        dec = "KEEP"

    out = dict(r)
    out.update({
        "schema": LEG_SCHEMA,
        "venue_eff": "dabble" if vn == "dabble" else "kalshi",
        "core6": core,
        "is_ncaab": nc,
        "leg_class": cls,
        "requote_status": rq,
        "p_fresh": pf,
        "d_kal_day": dk,
        "first_tight": ft,
        "floor_eff": fe,
        "band_ok": bok,
        "kalshi_block": kb,
        "dabble_block": db,
        "tags": tg,
        "decision": dec,
        "requote_priority": _alt(r.get("move_hazard"), POOLED_DN2_RATE),
    })
    return out


def _keep_one_per_event(legs):
    """Sort KEEP legs by (p_fresh desc, ticker) and keep the first per event."""
    keep = [x for x in legs if x.get("decision") == "KEEP"]
    keep.sort(key=lambda x: (0 - x["p_fresh"], x.get("ticker") or ""))
    seen = set()
    out = []
    for x in keep:
        ev = x.get("event")
        if ev in seen:
            continue
        seen.add(ev)
        out.append(x)
    return out


def ticket_count(obj):
    """Port of stage_t_ticket_count.jq (def tcount). Input {ticket_meta, legs: [stage F rows]}."""
    meta = obj.get("ticket_meta") or {}
    if meta.get("protected_picks") is not True:
        return {"schema": TICKET_SCHEMA, "error": "PROTECTED_PICKS_REQUIRED", "ticket_meta": obj.get("ticket_meta")}
    tgt = _alt(meta.get("target"), 0.75)
    tv = "dabble" if str(_alt(meta.get("venue"), "kalshi")).lower() == "dabble" else "kalshi"
    legs_all = _alt(obj.get("legs"), [])
    legs = [x for x in legs_all if x.get("venue_eff") == tv]
    mm = len(legs_all) - len(legs)
    cand = _keep_one_per_event(legs)
    pr = 1
    chosen = []
    for x in cand:
        if pr * x["p_fresh"] >= tgt:
            pr = pr * x["p_fresh"]
            chosen.append(x)
    queue = [x for x in legs if x.get("decision") == "REQUOTE"]
    queue_sorted = sorted(queue, key=lambda x: (0 - x["requote_priority"], x.get("ticker") or ""))
    if any(x.get("k_mid_first") is None for x in chosen):
        stale = None
    else:
        stale = _prod(x["k_mid_first"] for x in chosen)
    misses = _sum(1 - x["p_fresh"] for x in chosen)
    return {
        "schema": TICKET_SCHEMA,
        "ticket_meta": obj.get("ticket_meta"),
        "target": tgt,
        "venue": tv,
        "n_venue_mismatch": mm,
        "n_candidates": len(cand),
        "n_legs": len(chosen),
        "legs": [x["ticker"] for x in chosen],
        "predicted_clean_fresh": pr,
        "predicted_clean_stale": stale,
        "expected_misses_fresh": _alt(misses, 0),
        "prob_status": "FRESH" if len(queue) == 0 else "STALE_NOT_EVALUATED",
        "n_requote_pending": len(queue),
        "requote_order": [x["ticker"] for x in queue_sorted],
    }


def dabble16(obj):
    """Port of stage_d_dabble16.jq (def dab16). Never returns a slip that is not exactly 16 legs."""
    legs_all = _alt(obj.get("legs"), [])
    legs = [x for x in legs_all if x.get("venue_eff") == "dabble"]
    mm = len(legs_all) - len(legs)
    cand = _keep_one_per_event(legs)
    n = len(cand)
    if n >= DABBLE_LEGS:
        s = cand[0:DABBLE_LEGS]
        return {
            "schema": DABBLE_SCHEMA,
            "ticket_meta": obj.get("ticket_meta"),
            "status": "OK",
            "n_available": n,
            "n_venue_mismatch": mm,
            "legs": [x["ticker"] for x in s],
            "predicted_clean": _prod(x["p_fresh"] for x in s),
            "expected_misses": _sum(1 - x["p_fresh"] for x in s),
        }
    return {
        "schema": DABBLE_SCHEMA,
        "ticket_meta": obj.get("ticket_meta"),
        "status": "SHORT",
        "n_available": n,
        "n_venue_mismatch": mm,
        "legs": [],
        "predicted_clean": None,
        "expected_misses": None,
    }


def shadow_rows(rows, path=None):
    """Write shadow rows as JSONL to path (or stdout). Returns the row count."""
    fh = open(path, "w") if path else sys.stdout
    try:
        n = 0
        for row in rows:
            fh.write(json.dumps(row, sort_keys=False) + "\n")
            n += 1
        return n
    finally:
        if path:
            fh.close()


def _read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-703 booster count v2.2 shadow prototype (research only)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--legs", help="JSONL of pool-style leg rows; writes stage F shadow rows")
    g.add_argument("--ticket", help="JSON {ticket_meta, legs: [raw leg rows]}; prints the ticket count")
    g.add_argument("--dabble", help="JSON {ticket_meta, legs: [raw leg rows]}; prints the Dabble 16 slip")
    ap.add_argument("--venue", choices=["kalshi", "dabble"], help="override venue for --legs rows")
    ap.add_argument("--out", help="output path for --legs (default stdout)")
    a = ap.parse_args(argv)
    if a.legs:
        rows = _read_jsonl(a.legs)
        if a.venue:
            rows = [dict(x, venue=a.venue) for x in rows]
        shadow_rows((leg_features(x) for x in rows), a.out)
        return 0
    path = a.ticket or a.dabble
    with open(path) as fh:
        obj = json.load(fh)
    obj = dict(obj, legs=[leg_features(x) for x in obj.get("legs") or []])
    res = ticket_count(obj) if a.ticket else dabble16(obj)
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
