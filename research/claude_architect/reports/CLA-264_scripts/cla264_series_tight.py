#!/usr/bin/env python3
"""CLA-264 series tight-liquidity prototype: Python port of cla264_stages.jq.

NOT EXECUTED in the research runner (python3 was refused there). The jq definitions in
cla264_stages.jq are the tested reference; tests/vectors.json holds the shared expectations.

Read-only by design: reads JSON/JSONL files and writes JSON/JSONL shadow files. It never
opens a database, never calls an exchange, never creates an order or an RFQ.

Usage:
    python3 cla264_series_tight.py --selftest
    python3 cla264_series_tight.py build --quotes stage_a_quotes_2026-12-27.jsonl \
        --monitor series_monitor_asof_2026-12-27.json --asof 2026-12-27T08:15:00 \
        --out shadow_series_tight_2026-12-27.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, Iterable, List, Mapping, Optional

RULE_VERSION = "cla264-v1"
SCHEMA = "cla264.series_tight.v1"
EPS = 1e-4
BAND_LO, BAND_HI = 0.80, 0.98       # ask band, dollars
MIN_SIZE = 5                        # contracts displayed at the ask
EMPTY_BID = 0.30                    # bid below this is an empty book
WIDE_BACKED_C, WIDE_C = 8, 5        # width classes, cents
AT_START_MIN = 5.0                  # minutes to the start
PROT_FLOOR = 0.96                   # Protected YES keeps the mid at or above this ask
PROT_OFF_90_95, PROT_OFF_80_89 = 0.068, 0.046
MON_MIN_LEGS, MON_MIN_DATES, MON_Z, MON_GAP = 300, 5, 2.0, 0.03

PROT_STATS = (
    "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBAPRA", "KXNBASTL", "KXNBABLK",
    "KXNBASTOCK", "KXNBA2D", "KXNBA3D", "KXNFLPASSYDS", "KXNFLPASSTDS", "KXNFLPASSINT",
    "KXNFLREC", "KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLRRYDS", "KXNFLTD",
)
YES_ONLY = ("KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE")
_PERIOD = re.compile(r"(1H|1Q|1P)(SPREAD|TOTAL)")


def jq_round(x: float) -> float:
    """jq rounds half away from zero; Python's round() does not."""
    return math.copysign(math.floor(abs(x) + 0.5), x)


def r4(x: float) -> float:
    return jq_round(x * 10000) / 10000


def sport_of(series: str) -> str:
    for prefix, sport in (("KXNBA", "nba"), ("KXNHL", "nhl"), ("KXNFL", "nfl"), ("KXNCAAF", "ncaaf"),
                          ("KXNCAAMB", "ncaab"), ("KXNCAAB", "ncaab"), ("KXMLB", "mlb")):
        if series.startswith(prefix):
            return sport
    return "other"


def family_of(series: str) -> str:
    if series.endswith("PROT"):
        return "PROT_PROP"
    if "TEAMTOTAL" in series:
        return "TEAM_TOTAL"
    if _PERIOD.search(series):
        return "PERIOD_LINE"
    if "TOTAL" in series:
        return "TOTAL"
    if "SPREAD" in series or "WINMARGIN" in series:
        return "SPREAD"
    if series.endswith(("GAME", "1H", "1Q", "1P", "RACE")):
        return "MONEYLINE"
    if "FIRSTGOAL" in series or "FIRSTTD" in series or "FIRSTBASKET" in series:
        return "FIRST_SCORER"
    return "PLAYER_PROP"


def classify(row: Mapping[str, Any]) -> Dict[str, Any]:
    """One market side in, one shadow row out. ask/bid are for the selected side, in dollars."""
    ticker, side = row["ticker"], row.get("side")
    tk = ticker.split("-")
    se = tk[0]
    game = tk[1] if len(tk) > 1 else ""
    third = tk[2] if len(tk) > 2 else ""
    sp, fam = sport_of(se), family_of(se)
    isprop = fam in ("PLAYER_PROP", "PROT_PROP", "FIRST_SCORER")
    ask, bid = row.get("ask"), row.get("bid")
    size, lead, state = row.get("ask_size"), row.get("lead_min"), row.get("game_state")
    model_p = row.get("model_p")
    two = ask is not None and bid is not None and bid > 0
    w = int(jq_round((ask - bid) * 100)) if two else None
    mid = r4((ask + bid) / 2) if two else None

    if sp == "other":
        qc = "NOT_CORE_SPORT"
    elif ask is None:
        qc = "NO_ASK"
    elif not two:
        qc = "NO_BID"
    elif state in ("live", "final") or (lead is not None and lead < AT_START_MIN):
        qc = "IN_PLAY_OR_AT_START"
    elif ask < BAND_LO - EPS or ask > BAND_HI + EPS:
        qc = "OUT_OF_BAND"
    elif size is not None and size < MIN_SIZE:
        qc = "THIN"
    elif bid < EMPTY_BID - EPS:
        qc = "EMPTY_BOOK"
    elif w >= WIDE_BACKED_C:
        qc = "WIDE_BID_BACKED"
    elif w >= WIDE_C:
        qc = "WIDE_5_7C"
    else:
        qc = "TIGHT"

    if qc in ("NOT_CORE_SPORT", "NO_ASK", "NO_BID"):
        p0 = None
    elif qc == "EMPTY_BOOK" and model_p is not None:
        p0 = min(mid, model_p)
    else:
        p0 = mid
    prot_yes = fam == "PROT_PROP" and side == "yes"
    if p0 is None:
        p = None
    elif prot_yes and ask < 0.90 - EPS:
        p = min(p0, r4(ask - PROT_OFF_80_89))
    elif prot_yes and ask < PROT_FLOOR - EPS:
        p = min(p0, r4(ask - PROT_OFF_90_95))
    else:
        p = p0
    src = None if p is None else ("prot_band_offset" if p != p0 else ("min_mid_model" if p != mid else "mid"))

    blocks: List[str] = []
    if qc != "TIGHT":
        blocks.append("quote_" + qc.lower())
    if sp == "ncaab":
        blocks.append("ncaab_excluded_from_kalshi_parlays")
    if side == "no" and se in YES_ONLY:
        blocks.append("yes_only_event")
    if side == "yes" and fam in ("PLAYER_PROP", "FIRST_SCORER"):
        blocks.append("yes_prop_use_prot_twin" if se in PROT_STATS else "yes_prop_no_prot_series")
    shadow = ["prot_yes_below_96c"] if (prot_yes and ask is not None and ask < PROT_FLOOR - EPS) else []

    if qc == "TIGHT":
        audit = "PASS"
    elif qc in ("WIDE_5_7C", "WIDE_BID_BACKED", "THIN", "OUT_OF_BAND"):
        audit = "WARN"
    else:
        audit = "FAIL"

    return {
        "schema": SCHEMA, "rule_version": RULE_VERSION, "ticker": ticker, "side": side,
        "series": se, "sport": sp, "family": fam, "game_key": game,
        "entity_key": game + "|" + (third if isprop else fam),
        "ladder_key": "-".join(tk[0:3] if isprop else tk[0:2]) + ":" + str(side),
        "ask": ask, "bid": bid, "ask_size": size, "width_c": w, "mid": mid,
        "model_p": model_p, "cal_p": row.get("cal_p"), "lead_min": lead,
        "quote_class": qc, "p_use": p, "p_source": src, "audit": audit,
        "kalshi_parlay_ok": not blocks,
        "kalshi_parlay_ok_shadow": (not blocks) and (not shadow),
        "dabble_ref_ok": qc == "TIGHT" and fam == "PLAYER_PROP",
        "blocks": blocks, "shadow_flags": shadow,
        "prot_twin_ticker": (se + "PROT" + ticker[len(se):])
        if (side == "yes" and fam == "PLAYER_PROP" and se in PROT_STATS) else None,
        "std_twin_ticker": (se[:-4] + ticker[len(se):]) if fam == "PROT_PROP" else None,
    }


def kalshi_market_to_sides(m: Mapping[str, Any], lead_min: Optional[float] = None) -> List[Dict[str, Any]]:
    """Raw Kalshi market JSON to a YES row and a NO row. The NO ask is filled by the YES bid size."""
    def f(key: str) -> Optional[float]:
        v = m.get(key)
        return None if v in (None, "") else float(v)
    state = None if m.get("status", "active") == "active" else "final"
    base = {"ticker": m["ticker"], "lead_min": lead_min, "game_state": state}
    return [
        dict(base, side="yes", ask=f("yes_ask_dollars"), bid=f("yes_bid_dollars"), ask_size=f("yes_ask_size_fp")),
        dict(base, side="no", ask=f("no_ask_dollars"), bid=f("no_bid_dollars"), ask_size=f("yes_bid_size_fp")),
    ]


def stage_a_asof(log_rows: Iterable[Mapping[str, Any]], slate_date: str, asof: str) -> List[Dict[str, Any]]:
    """Last tracker quote per leg at or before `asof` and before the start. Times are Pacific
    wall-clock strings 'YYYY-MM-DDTHH:MM:SS'; a later row wins a tie on the timestamp."""
    best: Dict[str, Dict[str, Any]] = {}
    count: Dict[str, int] = defaultdict(int)
    first: Dict[str, str] = {}
    keep = ("leg", "ticker", "side", "sport", "market", "player", "team", "threshold", "event",
            "game_id", "teams", "ask", "bid", "model_p", "cal_p", "injury")
    for r in log_rows:
        if r.get("leg") is None or r.get("ask") is None or not r.get("tip") or not r.get("logged_at"):
            continue
        tip, t = r["tip"][:19], r["logged_at"][:19]
        if tip[:10] != slate_date or not (t <= asof and t < tip):
            continue
        leg = r["leg"]
        count[leg] += 1
        first[leg] = min(first.get(leg, t), t)
        if leg not in best or t >= best[leg]["t"]:
            best[leg] = dict({k: r.get(k) for k in keep}, tip=tip, t=t)
    return [dict(best[k], nq=count[k], first_t=first[k]) for k in sorted(best)]


def monitor_cells(rows: Iterable[Mapping[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """rows: graded TIGHT legs from strictly earlier dates, with d, se, sd, mid, y."""
    cells: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
    for r in rows:
        cells[r["se"] + "|" + r["sd"]].append(r)
    out: Dict[str, Dict[str, Any]] = {}
    for cell, rs in cells.items():
        n = len(rs)
        gap = sum(r["y"] - r["mid"] for r in rs) / n
        by_date: Dict[str, float] = defaultdict(float)
        for r in rs:
            by_date[r["d"]] += r["y"] - r["mid"] - gap
        dates = len(by_date)
        se = math.sqrt((dates / (dates - 1)) * sum(v * v for v in by_date.values())) / n if dates > 1 else None
        if n < MON_MIN_LEGS or dates < MON_MIN_DATES or not se:
            status = "INSUFFICIENT"
        elif gap / se <= -MON_Z and gap <= -MON_GAP:
            status = "WATCH_LOW"
        elif gap / se >= MON_Z and gap >= MON_GAP:
            status = "WATCH_HIGH"
        else:
            status = "OK"
        out[cell] = {"n": n, "dates": dates, "hit": r4(sum(r["y"] for r in rs) / n),
                     "mid": r4(sum(r["mid"] for r in rs) / n), "gap": r4(gap),
                     "se": None if se is None else r4(se),
                     "z": None if not se else jq_round(gap / se * 100) / 100, "status": status}
    return out


def pick(rows: Iterable[Mapping[str, Any]], k: int, max_per_game: int, exact: bool) -> Dict[str, Any]:
    """Top-k by p_use, one leg per entity. A leg at its exposure cap blocks its whole entity:
    switch player (or game), never drop to a tighter rung. exact=True returns a slip only when
    exactly k legs were found (Dabble: k=16)."""
    cands = sorted((r for r in rows if r.get("eligible") is True), key=lambda r: (-r["p_use"], r["ticker"]))
    used, blocked = set(), set()
    per_game: Dict[str, int] = defaultdict(int)
    out: List[Mapping[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    for x in cands:
        if len(out) >= k:
            break
        ent, game = x["entity_key"], x["game_key"]
        why = None
        if ent in blocked:
            why = "cap_switch_entity"
        elif ent in used:
            why = "entity_already_used"
        elif x.get("at_cap") is True:
            blocked.add(ent)
            why = "exposure_cap"
        elif per_game[game] >= max_per_game:
            why = "game_cap"
        if why:
            skipped.append({"ticker": x["ticker"], "side": x.get("side"), "why": why})
            continue
        used.add(ent)
        per_game[game] += 1
        out.append(x)
    if exact and len(out) != k:
        return {"status": "NO_SLIP", "reason": "eligible_legs_short", "n": len(out), "legs": [], "skipped": skipped}
    return {"status": "OK", "n": len(out), "legs": out, "skipped": skipped}


def _epoch(ts: str) -> float:
    return datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S").timestamp()


def build_shadow_rows(quotes: Iterable[Mapping[str, Any]], monitor: Mapping[str, Any], asof: str) -> List[Dict[str, Any]]:
    """Stage B + C: classify stage A quotes and attach timing, tracker context and the monitor cell."""
    now = _epoch(asof)
    cells = monitor.get("cells", {})
    rows = []
    for q in quotes:
        lead = jq_round((_epoch(q["tip"]) - now) / 60 * 10) / 10
        age = jq_round((now - _epoch(q["t"])) / 60 * 10) / 10
        c = classify({"ticker": q["ticker"], "side": q["side"], "ask": q.get("ask"), "bid": q.get("bid"),
                      "model_p": q.get("model_p"), "cal_p": q.get("cal_p"), "lead_min": lead})
        c.update({"slate_date": q["tip"][:10], "asof_ts": asof + "-08:00", "quote_ts": q["t"] + "-08:00",
                  "start_ts": q["tip"] + "-08:00", "quote_age_min": age})
        for key in ("player", "team", "market", "threshold", "event", "game_id", "injury"):
            c[key] = q.get(key)
        c["series_monitor"] = cells.get(c["series"] + "|" + str(c["side"]), {"status": "INSUFFICIENT", "n": 0})
        rows.append(c)
    return rows


def series_table(rows: Iterable[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    by: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
    for r in rows:
        by[r["series"]].append(r)
    out = []
    for se in sorted(by):
        rs = by[se]
        tight = [r for r in rs if r["quote_class"] == "TIGHT"]
        n_cls = lambda c: sum(1 for r in rs if r["quote_class"] == c)  # noqa: E731
        out.append({
            "series": se, "sport": rs[0]["sport"], "legs": len(rs),
            "games": len({r["game_key"] for r in rs}),
            "in_band": sum(1 for r in rs if r["ask"] is not None and BAND_LO - EPS <= r["ask"] <= BAND_HI + EPS),
            "tight80": len(tight),
            "tight85": sum(1 for r in tight if r["ask"] >= 0.85 - EPS),
            "tight90": sum(1 for r in tight if r["ask"] >= 0.90 - EPS),
            "tight95": sum(1 for r in tight if r["ask"] >= 0.95 - EPS),
            "tight_yes": sum(1 for r in tight if r["side"] == "yes"),
            "tight_no": sum(1 for r in tight if r["side"] == "no"),
            "wide_5_7c": n_cls("WIDE_5_7C"), "wide_bid_backed": n_cls("WIDE_BID_BACKED"),
            "empty_book": n_cls("EMPTY_BOOK"), "no_bid": n_cls("NO_BID"), "at_start": n_cls("IN_PLAY_OR_AT_START"),
            "kalshi_parlay_ok": sum(1 for r in rs if r["kalshi_parlay_ok"]),
            "dabble_ref_ok": sum(1 for r in rs if r["dabble_ref_ok"]),
            "mean_p_use_tight": r4(sum(r["p_use"] for r in tight) / len(tight)) if tight else None,
        })
    return out


def postmortem(rows: Iterable[Mapping[str, Any]], price: str = "p_use", cluster: str = "slate_date") -> Dict[str, Any]:
    """Hit rate, gap to `price`, clustered SE and Brier for graded rows (each needs y)."""
    rs = [r for r in rows if r.get("y") is not None and r.get(price) is not None]
    n = len(rs)
    if n == 0:
        return {"n": 0}
    gap = sum(r["y"] - r[price] for r in rs) / n
    by: Dict[Any, float] = defaultdict(float)
    for r in rs:
        by[r.get(cluster)] += r["y"] - r[price] - gap
    d = len(by)
    se = math.sqrt((d / (d - 1)) * sum(v * v for v in by.values())) / n if d > 1 else None
    return {"n": n, "clusters": d, "hit": r4(sum(r["y"] for r in rs) / n), "p": r4(sum(r[price] for r in rs) / n),
            "gap": r4(gap), "se": None if se is None else r4(se),
            "brier": r4(sum((r["y"] - r[price]) ** 2 for r in rs) / n)}


def _read_jsonl(path: str) -> List[Dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def selftest() -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "tests", "vectors.json"), encoding="utf-8") as fh:
        vectors = json.load(fh)
    bad = []
    for v in vectors:
        got = classify(v["in"])
        bad += [(v["id"], k, want, got.get(k)) for k, want in v["exp"].items() if got.get(k) != want]
    for item in bad:
        print("FAIL", item)
    print("selftest ok" if not bad else "selftest failed: %d" % len(bad))
    return 0 if not bad else 1


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    b = sub.add_parser("build", help="classify stage A quotes into a shadow file")
    b.add_argument("--quotes", required=True)
    b.add_argument("--monitor", required=True)
    b.add_argument("--asof", required=True, help="Pacific wall clock, YYYY-MM-DDTHH:MM:SS")
    b.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if args.cmd == "build":
        with open(args.monitor, encoding="utf-8") as fh:
            monitor = json.load(fh)
        rows = build_shadow_rows(_read_jsonl(args.quotes), monitor, args.asof)
        with open(args.out, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")
        print("wrote %d rows to %s" % (len(rows), args.out))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
