#!/usr/bin/env python3
"""CLA-953 horizon re-check shadow writer (schema cla953.horizon_recheck.v1).

UNEXECUTED PROTOTYPE. python3 was refused in the runner that wrote this file, so
neither main() nor _self_test() has ever been run. The reference implementation
is the inline jq shadow writer in README.md; desk-check this port against it.

Standard library only. Reads tracker-style quote rows (JSONL with leg, ticker,
side, sport, market, game_id, tip, logged_at, ask, bid) and writes one shadow
row per leg that was quoted tight at 90c+ at the selection checkpoint.

Research only. It never reads results, never opens SQLite, never calls the
network and never places, requests or accepts an order. `outcome` is always
written as null; a grader fills it after the holdout opens.

Usage: python3 cla953_horizon_recheck_shadow.py QUOTES.jsonl [DATE_MIN DATE_MAX]
       python3 cla953_horizon_recheck_shadow.py --self-test
"""
import json
import math
import sys
from datetime import datetime

SCHEMA = "cla953.horizon_recheck.v1"
SEL_S = 21600        # selection checkpoint: 6 hours before start
NOW_S = 600          # re-check checkpoint: 10 minutes before start
FLOOR = 0.90         # ask floor for a 90c+ leg
MAX_WIDTH = 0.0501   # tight quote: ask minus bid at most 5c (float-safe)
UP_C = 0.0099        # rose 1c or more
FELL_C = 0.0199      # fell 2c or more


def _lead_s(row):
    """Seconds from the quote to the scheduled start (positive = pre-start)."""
    tip = datetime.fromisoformat(row["tip"])
    logged = datetime.fromisoformat(row["logged_at"])
    return int((tip - logged).total_seconds())


def _round1(x):
    """Round to one decimal, halves away from zero (matches jq `round`)."""
    v = x * 10.0
    return (math.floor(v + 0.5) if v >= 0 else -math.floor(-v + 0.5)) / 10.0


def classify(sport, market, side):
    if sport == "nba":
        return "NBA_YES" if side == "yes" else "NBA_NO"
    if sport == "nhl":
        return "NHL_NO" if side == "no" else "NHL_YES"
    if market == "moneyline":
        return "CBB_ML"
    return "CBB_TOT" if market == "total" else "CBB_SPR"


def asof(quotes, checkpoint_s):
    """Quote in force at the checkpoint: the latest row at least checkpoint_s
    before start. The tracker writes a row only when a quote changes, so the
    last changed row is carried forward."""
    ok = [q for q in quotes if q["h"] >= checkpoint_s]
    return min(ok, key=lambda q: q["h"]) if ok else None


def build_rows(quote_rows, sel_s=SEL_S, now_s=NOW_S, date_min=None, date_max=None):
    legs = {}
    for r in quote_rows:
        if r.get("ask") is None or r.get("bid") is None:
            continue
        if not r.get("tip") or not r.get("logged_at"):
            continue
        h = _lead_s(r)
        if h <= 0:          # in-play or post-start rows are never used
            continue
        legs.setdefault(r["leg"], []).append(dict(r, h=h))
    out = []
    for leg in sorted(legs):
        quotes = legs[leg]
        base = min(quotes, key=lambda q: q["h"])   # static fields: row nearest start
        slate = base["tip"][0:10]
        if date_min and slate < date_min:
            continue
        if date_max and slate > date_max:
            continue
        sel = asof(quotes, sel_s)
        now = asof(quotes, now_s)
        if sel is None or now is None:
            continue
        if sel["ask"] < FLOOR or (sel["ask"] - sel["bid"]) >= MAX_WIDTH:
            continue
        sel_mid = (sel["ask"] + sel["bid"]) / 2.0
        now_mid = (now["ask"] + now["bid"]) / 2.0
        keep = now["ask"] >= FLOOR and (now["ask"] - now["bid"]) < MAX_WIDTH
        if now_mid - sel_mid > UP_C:
            mv = "UP"
        elif sel_mid - now_mid > UP_C:
            mv = "DN"
        else:
            mv = "ST"
        flags = []
        if not keep:
            flags.append("RECHECK_FAIL_90")
        if sel_mid - now_mid > FELL_C:
            flags.append("FELL_2C")
        if mv == "UP":
            flags.append("ROSE_1C")
        out.append({
            "schema": SCHEMA,
            "slate_date": slate,
            "leg": leg,
            "ticker": base["ticker"],
            "side": base["side"],
            "sport": base["sport"],
            "cls": classify(base["sport"], base.get("market"), base["side"]),
            "game_id": base.get("game_id"),
            "sel_checkpoint_s": sel_s,
            "sel_ask": sel["ask"],
            "sel_bid": sel["bid"],
            "sel_mid": sel_mid,
            "sel_quote_lead_s": sel["h"],
            "now_checkpoint_s": now_s,
            "now_ask": now["ask"],
            "now_bid": now["bid"],
            "now_mid": now_mid,
            "now_quote_lead_s": now["h"],
            "move_c": _round1((now_mid - sel_mid) * 100.0),
            "mv": mv,
            "keep90": keep,
            "p_use": now_mid,                       # leg probability = late mid
            "p_alt_min": min(now_mid, sel_mid),     # logged only; rejected as a rule
            "flags": flags,
            "outcome": None,
        })
    return out


def _q(leg, sport, market, side, logged_at, ask, bid):
    return {"leg": leg, "ticker": leg.split(":")[0], "side": side, "sport": sport,
            "market": market, "game_id": "g1", "tip": "2026-12-27T19:00:00-08:00",
            "logged_at": logged_at, "ask": ask, "bid": bid}


def _self_test():
    rows = [
        # stable: one quote 7h out, never changes
        _q("A:no", "nba", "player_points", "no", "2026-12-27T12:00:00-08:00", 0.93, 0.91),
        # faller: 92.5 mid at 7h, 86.0 mid at 1h -> fails the re-check
        _q("B:yes", "nba", "player_rebounds", "yes", "2026-12-27T12:00:00-08:00", 0.94, 0.91),
        _q("B:yes", "nba", "player_rebounds", "yes", "2026-12-27T18:00:00-08:00", 0.87, 0.85),
        # riser: 91.0 mid at 7h, 93.5 mid at 30 min
        _q("C:no", "nhl", "player_points", "no", "2026-12-27T12:00:00-08:00", 0.92, 0.90),
        _q("C:no", "nhl", "player_points", "no", "2026-12-27T18:30:00-08:00", 0.94, 0.93),
        # row inside the last 10 minutes must be ignored by the re-check
        _q("C:no", "nhl", "player_points", "no", "2026-12-27T18:55:00-08:00", 0.80, 0.78),
        # in-play row must be ignored entirely
        _q("A:no", "nba", "player_points", "no", "2026-12-27T19:30:00-08:00", 0.50, 0.48),
    ]
    out = {r["leg"]: r for r in build_rows(rows)}
    assert set(out) == {"A:no", "B:yes", "C:no"}, sorted(out)
    a, b, c = out["A:no"], out["B:yes"], out["C:no"]
    assert a["mv"] == "ST" and a["keep90"] and a["flags"] == [] and a["move_c"] == 0.0
    assert a["cls"] == "NBA_NO" and a["sel_quote_lead_s"] == 25200 == a["now_quote_lead_s"]
    assert b["mv"] == "DN" and not b["keep90"]
    assert b["flags"] == ["RECHECK_FAIL_90", "FELL_2C"] and b["move_c"] == -6.5
    assert abs(b["p_use"] - 0.86) < 1e-9 and abs(b["p_alt_min"] - 0.86) < 1e-9
    assert c["mv"] == "UP" and c["keep90"] and c["flags"] == ["ROSE_1C"]
    assert c["cls"] == "NHL_NO" and c["now_quote_lead_s"] == 1800 and c["move_c"] == 2.5
    assert abs(c["p_use"] - 0.935) < 1e-9 and abs(c["p_alt_min"] - 0.91) < 1e-9
    assert all(r["outcome"] is None and r["schema"] == SCHEMA for r in out.values())
    print("self-test ok: 3 legs")


def main(argv):
    if len(argv) >= 2 and argv[1] == "--self-test":
        _self_test()
        return 0
    if len(argv) < 2:
        print(__doc__)
        return 2
    date_min = argv[2] if len(argv) > 2 else None
    date_max = argv[3] if len(argv) > 3 else None
    with open(argv[1], "r", encoding="utf-8") as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    for row in build_rows(rows, date_min=date_min, date_max=date_max):
        sys.stdout.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
