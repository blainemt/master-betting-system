#!/usr/bin/env python3
"""CLA-840 two-sided ticket counterfactual + shadow lint (research prototype).

DESK-CHECKED, NOT EXECUTED (the parallel runner refuses python3). The jq
programs in README.md are the reference implementation; this file mirrors them.

Reads only JSONL post-mortem files (no SQLite, no network, no orders):
  research/loss_autopsy/legs_all.jsonl
Writes one shadow row per ticket (schema cla840.ticket_cf.v1) to stdout or --out.

Usage (research only):
  python3 postmortem_cf_840.py --legs research/loss_autopsy/legs_all.jsonl \
      --max-date 2026-12-26 --out /tmp/cla840_cf.jsonl
Forward use requires --forward and writes action=log_only rows only.
"""
import argparse
import json
import re
import sys
from collections import defaultdict

SEALED = re.compile(r"26DEC2[789]|26DEC3")
CORE = {"nba", "nfl", "nhl", "cbb", "ncaab", "ncaaf", "mlb"}
RULES = ("NC", "K5", "PY", "K6", "B1")


def leg_class(r):
    sport = r.get("sport")
    mkt = r.get("market") or ""
    side = r.get("side") or "yes"
    ask = r.get("ask")
    if sport in ("cbb", "ncaab"):
        return "ncaab"
    if "PROT" in mkt:
        return "prot96" if ask is not None and ask >= 0.96 else "protlt96"
    if "TOTAL" in mkt:
        return "tt_" + side
    if "SPREAD" in mkt:
        return "spr_" + side
    if "GAME" in mkt or mkt.endswith("ML"):
        return "ml_" + side
    return "prop_yes" if side == "yes" else "prop_no"


def player_key(leg):
    if leg["c"].startswith(("prop", "prot")):
        parts = leg["tk"].split("-")
        return parts[2] if len(parts) > 2 else None
    return None


def total_key(leg):
    return leg["g"] if leg["c"].startswith("tt_") else None


def keep_max(legs, keyf):
    """One leg per key, keep the highest ask (safest rung). Null keys pass."""
    out, best = [], {}
    for l in legs:
        k = keyf(l)
        if k is None:
            out.append(l)
        elif k not in best or l["ask"] > best[k]["ask"]:
            best[k] = l
    return out + list(best.values())


def apply_rules(legs, rules):
    r = list(legs)
    if "NC" in rules:
        r = [l for l in r if l["c"] != "ncaab"]
    if "K5" in rules:
        r = [l for l in r if l["c"] != "protlt96"]
    if "PY" in rules:  # unprotected YES prop: must be *PROT; convert, then K5
        r = [l for l in r if l["c"] != "prop_yes" or l["ask"] >= 0.96]
    if "K6" in rules:
        r = keep_max(r, player_key)
    if "B1" in rules:
        r = keep_max(r, total_key)
    return r


def prod(xs):
    p = 1.0
    for x in xs:
        p *= x
    return p


def summarize(legs):
    graded = [l for l in legs if l["y"] is not None]
    return {
        "n": len(graded),
        "miss": sum(1 for l in graded if l["y"] == 0),
        "exp_miss": round(sum(1 - l["ask"] for l in graded), 4),
        "win": bool(graded) and all(l["y"] == 1 for l in graded),
        "prod_ask": prod(l["ask"] for l in graded),
    }


def load(path, max_date):
    tickets = defaultdict(dict)
    meta = {}
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("date", "") > max_date or SEALED.search(r.get("ticker", "")):
                continue
            if r.get("sport") not in CORE or r.get("ask") is None:
                continue
            res = r.get("result")
            y = 1 if res == "hit" else 0 if res == "miss" else None
            if res == "unfinalized":
                meta.setdefault(r["combo"], {})["unf"] = True
            leg = {"tk": r["ticker"], "side": r.get("side", "yes"), "ask": r["ask"],
                   "y": y, "g": r["ticker"].split("-")[1], "sport": r["sport"]}
            leg["c"] = leg_class(r)
            tickets[r["combo"]][leg["tk"] + ":" + leg["side"]] = leg
            m = meta.setdefault(r["combo"], {})
            m.update(tag=r.get("tag"), date=r.get("date"), tn=r.get("ticket_n_legs"))
    return tickets, meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs", required=True)
    ap.add_argument("--max-date", default="2026-12-26")
    ap.add_argument("--forward", action="store_true",
                    help="required to read slates after 2026-12-26 (shadow only)")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.max_date > "2026-12-26" and not a.forward:
        sys.exit("holdout: Dec 27+ outcomes are sealed for research folds")
    tickets, meta = load(a.legs, a.max_date)
    out = open(a.out, "w") if a.out else sys.stdout
    for combo, legmap in tickets.items():
        m = meta[combo]
        legs = list(legmap.values())
        if m.get("unf") or (m.get("tn") is not None and m["tn"] != len(legs)):
            continue  # incomplete ticket; Dec 26 rows have tn null (CLA-840 trap 2)
        base = summarize(legs)
        kept = apply_rules(legs, RULES)
        cf = summarize(kept)
        removed = [l for l in legs if l not in kept]
        row = {
            "schema": "cla840.ticket_cf.v1", "combo": combo, "tag": m["tag"],
            "slate": m["date"], "base": base, "all_rules": cf,
            "removed": {"n": len(removed),
                        "miss": sum(1 for l in removed if l["y"] == 0),
                        "hit": sum(1 for l in removed if l["y"] == 1),
                        "by_class": {c: sum(1 for l in removed if l["c"] == c)
                                     for c in sorted({l["c"] for l in removed})}},
            "refill_win_prob": (base["prod_ask"] / cf["prod_ask"]) if cf["win"] and cf["n"] else 0.0,
            "fair_return_per_dollar": (1 / cf["prod_ask"]) if cf["win"] and cf["n"] >= 2 else 0.0,
            "kill_leg_class": [l["c"] for l in kept if l["y"] == 0] if cf["miss"] <= 2 else None,
            "action": "log_only", "would_place": False,
        }
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
