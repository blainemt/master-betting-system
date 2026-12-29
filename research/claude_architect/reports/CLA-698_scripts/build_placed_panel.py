#!/usr/bin/env python3
"""CLA-698: placed-leg panel with placement-time bid/ask, joined to graded outcomes.

Inputs (read-only, JSON files only; no database is opened):
  data/real_bets/<slate>_<label>.json        placement records written by fast_parlay_placer.py
  research/claude_architect/reports/CLA-101_scripts/tickets.jsonl   graded leg outcomes (Sep 23 - Dec 26)
Output:
  CLA-698_scripts/placed698.jsonl  one row per unique (ticker, side): first placement quote, outcome

Holdout: slates and leg game dates on or after 2026-12-27 are skipped before any outcome is read.
"""
import glob, json, os, re, sys
from datetime import datetime

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/claude_architect/reports/CLA-698_scripts/placed698.jsonl")
MON = {m: i for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}
CUT = "2026-12-27"


def game_date(ticker):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", ticker)
    if not m or m.group(2) not in MON:
        return None
    return "20%s-%02d-%s" % (m.group(1), MON[m.group(2)], m.group(3))


def parse_pt(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def f(x):
    try:
        return float(x)
    except Exception:
        return None


def leg_class(ticker, side):
    ser = ticker.split("-")[0]
    if "PROT" in ser:
        return "prot_yes_floor" if side == "yes" else "prot_no"
    if any(k in ser for k in ("TOTAL",)) and "TEAM" not in ser:
        return "game_total_" + side
    if "SPREAD" in ser:
        return "game_spread_" + side
    if ser.endswith("GAME") or "ML" in ser or "WIN" in ser:
        return "game_ml_" + side
    return "other_" + side


def main():
    # 1. outcomes, holdout-safe: only legs whose game date < CUT
    outc = {}
    with open(os.path.join(ROOT, "research/claude_architect/reports/CLA-101_scripts/tickets.jsonl")) as fh:
        for line in fh:
            t = json.loads(line)
            for l in t.get("legs") or []:
                d = l.get("d") or game_date(l.get("m") or "")
                if not d or d >= CUT:
                    continue
                if l.get("o") in ("hit", "miss"):
                    outc.setdefault((l["m"], l["s"]), set()).add(l["o"])
    with open(os.path.join(ROOT, "research/claude_architect/reports/CLA-295_scripts/wf_plc.jsonl")) as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("kind") != "leg" or not r.get("d") or r["d"] >= CUT or r.get("y") not in (0, 1):
                continue
            outc.setdefault((r["t"], r["sd"]), set()).add("hit" if r["y"] == 1 else "miss")
    rows = {}
    nfiles = nleg = nbid = 0
    for p in sorted(glob.glob(os.path.join(ROOT, "data/real_bets/*.json"))):
        base = os.path.basename(p)
        slate = base[:10]
        if re.match(r"\d{4}-\d{2}-\d{2}", slate) and slate >= CUT:
            continue
        try:
            rec = json.load(open(p))
        except Exception:
            continue
        recs = rec if isinstance(rec, list) else [rec]
        for rec in recs:
          if not isinstance(rec, dict):
            continue
          nfiles += 1
          t_place = parse_pt(rec.get("logged_at_pt") or rec.get("ts") or rec.get("placed_at"))
          for l in rec.get("legs") or []:
                tk = l.get("market_ticker") or l.get("ticker")
                side = (l.get("side") or "yes").lower()
                if not tk:
                    continue
                gd = game_date(tk)
                if not gd or gd >= CUT:
                    continue
                nleg += 1
                ya, yb = f(l.get("yes_ask")), f(l.get("yes_bid"))
                if ya is None or yb is None or ya <= 0:
                    continue
                nbid += 1
                if side == "yes":
                    ask, bid = ya, yb
                else:
                    ask, bid = 1 - yb, 1 - ya
                key = (tk, side)
                gt = parse_pt(l.get("game_time_pt"))
                row = dict(l=tk + ":" + side, tk=tk, s=side, sp=l.get("sport"), cls=leg_class(tk, side),
                           prot=bool(l.get("protected_picks")) or "PROT" in tk.split("-")[0],
                           ask=round(ask, 4), bid=round(bid, 4), side_ask=f(l.get("side_ask")),
                           mp=f(l.get("model_p")), d=gd, slate=slate, file=base, t=t_place, tip=gt,
                           live_flag=bool(rec.get("live")),
                           inplay=(t_place is not None and gt is not None and t_place >= gt),
                           g=re.sub(r"^[A-Z0-9]+-", "", tk).rsplit("-", 1)[0])
                o = outc.get(key)
                row["y"] = None if not o or len(o) != 1 else (1 if "hit" in o else 0)
                prev = rows.get(key)
                if prev is None or (row["t"] or 9e18) < (prev["t"] or 9e18):
                    if prev is not None:
                        row["n_tix"] = prev.get("n_tix", 1) + 1
                    rows[key] = row
                else:
                    prev["n_tix"] = prev.get("n_tix", 1) + 1
    with open(OUT, "w") as fh:
        for r in rows.values():
            fh.write(json.dumps(r) + "\n")
    graded = sum(1 for r in rows.values() if r["y"] is not None)
    print(json.dumps(dict(files=nfiles, legs_seen=nleg, legs_with_bid=nbid, unique=len(rows), graded=graded)))


if __name__ == "__main__":
    main()
