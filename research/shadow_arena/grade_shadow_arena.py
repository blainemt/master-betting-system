#!/usr/bin/env python3
"""Grade Shadow Arena paper tickets (GB-153). Read-only; never places or modifies bets.

Kalshi legs: GET /markets/{ticker} (concurrent) -> result yes/no when settled/finalized.
Dabble legs: ESPN box scores through research/dabble_tracking/backtest_gb151/grade_lib.py
(local saved boxes; optional --fetch-boxes downloads missing public ESPN summaries).
Ticket result: win if every leg won (pushes/voids ignored), loss if any leg lost,
pending otherwise. Writes graded slate back (grade section) and
research/shadow_arena/strategy_hit_rates.json aggregated across all slates.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
SLATES = REPO / "research" / "shadow_arena" / "slates"
RATES = REPO / "research" / "shadow_arena" / "strategy_hit_rates.json"
PT = ZoneInfo("America/Los_Angeles")


def fetch_kalshi_results(tickers, req=None, workers=12) -> dict:
    if req is None:
        from research.live_snipe import kq
        req = kq.req
    out = {}

    def one(t):
        try:
            s, b = req("GET", "/trade-api/v2/markets/%s" % t)
        except Exception as exc:
            return t, {"error": str(exc)}
        if s != 200:
            return t, {"error": "http %s" % s}
        m = b.get("market") or {}
        return t, {"status": m.get("status"), "result": (m.get("result") or "").lower()}

    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(tickers) or 1))) as ex:
        for t, r in ex.map(one, sorted(set(tickers))):
            out[t] = r
    return out


def grade_kalshi_leg(leg, res) -> str:
    r = (res or {}).get("result") or ""
    status = (res or {}).get("status") or ""
    if r in ("yes", "no"):
        return "win" if r == leg.get("side", "yes") else "loss"
    if r in ("void", "cancelled") or status in ("voided",):
        return "void"
    return "pending"


def _grade_lib():
    p = REPO / "research" / "dabble_tracking" / "backtest_gb151"
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
    import grade_lib  # type: ignore
    return grade_lib


def fetch_box(lg, eid, dest_dir: Path):
    import subprocess
    sport = {"nba": "basketball/nba", "nhl": "hockey/nhl", "nfl": "football/nfl",
             "ncaab": "basketball/mens-college-basketball", "ncaaf": "football/college-football",
             "mlb": "baseball/mlb"}.get(lg)
    if not sport:
        return False
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / ("%s_%s.json" % (lg, eid))
    url = "https://site.api.espn.com/apis/site/v2/sports/%s/summary?event=%s" % (sport, eid)
    subprocess.run(["curl", "-sS", "-m", "30", "-o", str(dest), url], capture_output=True)
    try:
        return "boxscore" in json.loads(dest.read_text())
    except Exception:
        return False


def grade_dabble_leg(leg, gl, fetch_missing=False, box_dir=None) -> tuple:
    lg = str(leg.get("league") or "").lower()
    eid = leg.get("espn_event")
    if not eid:
        return "pending", None
    side = leg.get("selection") or leg.get("side")
    res, val = gl.grade(lg, str(eid), leg.get("player"), leg.get("stat"), side, leg.get("line"))
    if res == "no_box" and fetch_missing and box_dir is not None:
        if fetch_box(lg, eid, box_dir):
            gl.SRC.insert(0, str(box_dir))
            gl._cache.clear()
            res, val = gl.grade(lg, str(eid), leg.get("player"), leg.get("stat"), side, leg.get("line"))
    if res in ("no_box", "not_found", "unsupported"):
        return "pending", val
    return res, val


def ticket_result(leg_results) -> str:
    if any(r == "loss" for r in leg_results):
        return "loss"
    if all(r in ("win", "push", "void") for r in leg_results) and leg_results:
        return "win"
    return "pending"


def grade_slate(path: Path, *, req=None, fetch_missing_boxes=False, kalshi_results=None) -> dict:
    doc = json.loads(path.read_text())
    kt = [l["ticker"] for t in doc["tickets"] for l in t["legs"] if l.get("venue") == "kalshi"]
    results = kalshi_results if kalshi_results is not None else (fetch_kalshi_results(kt, req=req) if kt else {})
    gl = None
    box_dir = REPO / "research" / "shadow_arena" / "boxes"
    for t in doc["tickets"]:
        leg_results = []
        for l in t["legs"]:
            if l.get("venue") == "dabble":
                if gl is None:
                    gl = _grade_lib()
                    if box_dir.exists() and str(box_dir) not in gl.SRC:
                        gl.SRC.insert(0, str(box_dir))
                r, val = grade_dabble_leg(l, gl, fetch_missing_boxes, box_dir)
                if r == "pending" and l.get("grade") in ("win", "loss", "push", "void"):
                    r = l["grade"]
                l["grade"] = r
                if val is not None:
                    l["actual"] = val
            else:
                k = grade_kalshi_leg(l, results.get(l["ticker"]))
                if k != "pending" or l.get("grade") not in ("win", "loss", "push", "void"):
                    l["grade"] = k
            leg_results.append(l["grade"])
        t["legs_won"] = sum(1 for r in leg_results if r == "win")
        t["legs_lost"] = sum(1 for r in leg_results if r == "loss")
        t["legs_pending"] = sum(1 for r in leg_results if r == "pending")
        t["status"] = ticket_result(leg_results)
    doc["graded_pt"] = datetime.now(PT).isoformat(timespec="seconds")
    doc["grade_summary"] = summarize([doc])
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=1, default=str))
    os.replace(tmp, path)
    return doc


def summarize(docs) -> dict:
    agg: dict = {}
    for doc in docs:
        for t in doc.get("tickets", []):
            b = agg.setdefault(t["bucket"], {"tickets": 0, "won": 0, "lost": 0, "pending": 0,
                                            "legs": 0, "legs_won": 0, "legs_lost": 0, "legs_pending": 0})
            b["tickets"] += 1
            b[{"win": "won", "loss": "lost"}.get(t.get("status"), "pending")] += 1
            for l in t["legs"]:
                b["legs"] += 1
                g = l.get("grade", "pending")
                b["legs_won" if g == "win" else "legs_lost" if g == "loss" else "legs_pending"] += 1
    for b in agg.values():
        settled = b["won"] + b["lost"]
        b["ticket_hit_rate"] = round(b["won"] / settled, 4) if settled else None
        ls = b["legs_won"] + b["legs_lost"]
        b["leg_hit_rate"] = round(b["legs_won"] / ls, 4) if ls else None
    return agg


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", default=None, help="slate YYYY-MM-DD (default: all slates)")
    ap.add_argument("--fetch-boxes", action="store_true", help="download missing public ESPN box scores")
    a = ap.parse_args(argv)
    paths = [SLATES / ("%s.json" % a.date)] if a.date else sorted(SLATES.glob("*.json"))
    docs = []
    for p in paths:
        if p.exists():
            docs.append(grade_slate(p, fetch_missing_boxes=a.fetch_boxes))
    all_docs = []
    for p in sorted(SLATES.glob("*.json")):
        try:
            all_docs.append(json.loads(p.read_text()))
        except Exception:
            continue
    rates = {"updated_pt": datetime.now(PT).isoformat(timespec="seconds"),
             "slates": [d.get("slate_date") for d in all_docs], "by_bucket": summarize(all_docs)}
    RATES.write_text(json.dumps(rates, indent=1))
    print(json.dumps({"graded": [d.get("slate_date") for d in docs], "by_bucket": rates["by_bucket"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
