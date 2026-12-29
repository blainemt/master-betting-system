#!/usr/bin/env python3
"""CLA-409 post-mortem prototype: NFL-04 time-to-throw vs opponent pressure.

Research / shadow only. Standard library. NEVER EXECUTED in the CLA-409 session
(the parallel runner refuses python3); the numbers in the report come from the
jq passes recorded in README.md. First job for whoever picks this up: run
`python3 postmortem_nfl04.py --selftest`, then the full run below, and diff the
printed counterfactual table against results_cla409.json.

Inputs (all files, no database):
  --tickets  research/claude_architect/reports/CLA-409_scripts/nfl_tickets_raw.jsonl
             (graded tickets touching NFL legs, built from `leg_grades` rows of
              data/real_kalshi_combos.jsonl; already filtered to legs dated <= 26DEC26)
  --tags     research/claude_architect/reports/CLA-315_scripts/nfl_graded_legs.jsonl
             (CLA-220 shadow tags joined to each unique graded leg)
Output:
  --out      shadow JSONL, schema cla409.nfl04.postmortem.v1 (one row per ticket leg)

Holdout guard: any ticket holding a leg whose ticker date is >= HOLDOUT_START is
dropped BEFORE its outcome fields are read.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict

SCHEMA = "cla409.nfl04.postmortem.v1"
HOLDOUT_START = "261227"  # YYMMDD; results from 2026-12-27 onward are sealed
MONTHS = {m: f"{i:02d}" for i, m in enumerate(
    "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), start=1)}

# Thresholds (frozen; see report section 6)
HEAT_DPR = 1.0          # def_qbhit_z of the opposing defence
SVH_HOLD = 0.5          # SLOW_VS_HEAT: hold_z >= 0.5 and def_qbhit_z >= 0.5
SVH_DPR = 0.5
SLOW_HOLD = 1.0
PROT_SECURE = 0.96
COLLAPSE_MIN_LEGS = 3
COLLAPSE_MIN_MISSES = 3


def date_key(ticker: str) -> str:
    seg = ticker.split("-")[1] if "-" in ticker else ""
    return seg[0:2] + MONTHS.get(seg[2:5], "99") + seg[5:7]


def family(series: str) -> str:
    if "PASS" in series:
        return "qb"
    if "RSH" in series or "RRYDS" in series:
        return "rush"
    if "REC" in series:
        return "rc"
    if series.startswith("KXNFLTD"):
        return "td"
    if series.startswith("KXNFL"):
        return "gm"
    return "oth"


def load_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def enrich(tickets, tags):
    """Join each ticket leg to its CLA-220 tag row on (ticker, side).

    Note the jq trap this avoids: `$g.svh // null` turns False into null.
    """
    g = {(t["tk"], t["side"]): t for t in tags}
    out = []
    for t in tickets:
        if any(date_key(leg["tk"]) >= HOLDOUT_START for leg in t["legs"]):
            continue  # sealed: never read outcome
        legs = []
        for leg in t["legs"]:
            row = g.get((leg["tk"], leg["side"]))
            legs.append({
                "tk": leg["tk"], "side": leg["side"], "o": leg["o"], "ask": leg.get("ask"),
                "prot": (leg.get("ser") or "").endswith("PROT"),
                "fam": family(leg.get("ser") or ""),
                "d": leg["tk"].split("-")[1][0:7],
                "off": row.get("off") if row else None,
                "st": row.get("st") if row else None,
                "svh": row.get("svh") if row else None,
                "hold": row.get("hold") if row else None,
                "dpr": row.get("dpr") if row else None,
            })
        out.append({"t": t["t"], "r": t["r"], "n": t["n"], "m": t["m"], "legs": legs})
    return out


def is_topic(l):
    return l["fam"] in ("qb", "rc")


def is_yes(l):
    return l["side"] == "yes"


def pressure_tag(l):
    svh = l["svh"] is True
    heat = l["dpr"] is not None and l["dpr"] >= HEAT_DPR
    return svh or heat


# Leg-level removal rules (predicate on one leg). Ticket-level rules below.
LEG_RULES = {
    "U_all_topic": lambda l: is_topic(l),
    "R1_prot_lt96": lambda l: is_topic(l) and is_yes(l) and l["prot"] and l["ask"] is not None and l["ask"] < PROT_SECURE,
    "R2_svh_rc_yes": lambda l: l["fam"] == "rc" and is_yes(l) and l["svh"] is True,
    "R3_svh_topic_yes": lambda l: is_topic(l) and is_yes(l) and l["svh"] is True,
    "R4_heat_yes": lambda l: is_topic(l) and is_yes(l) and l["dpr"] is not None and l["dpr"] >= HEAT_DPR,
    "R5_slowqb_yes": lambda l: l["fam"] == "qb" and is_yes(l) and l["hold"] is not None and l["hold"] >= SLOW_HOLD,
    "R7_noqbhist": lambda l: is_topic(l) and l["st"] == "NO_QB_HISTORY",
    "R9_topic_no": lambda l: is_topic(l) and not is_yes(l),
    "R10_yes_lt90": lambda l: is_topic(l) and is_yes(l) and l["ask"] is not None and l["ask"] < 0.90,
    "R11_yes_askless": lambda l: is_topic(l) and is_yes(l) and l["ask"] is None,
}


def _ask_key(l):
    return -(l["ask"] if l["ask"] is not None else 0.0)


def k4_removed(legs):
    """CLA-315 K4 caps per offence, greedy by ask (highest first).

    One QB floor and nothing else from that offence, or up to two receivers.
    jq parity: reduce over sort_by(-(.ask // 0)); Python sort is stable like jq.
    """
    removed = []
    by_off = defaultdict(list)
    for l in legs:
        if is_topic(l) and is_yes(l) and l["off"] is not None:
            by_off[l["off"]].append(l)
    for off in sorted(by_off):
        keep = []
        for l in sorted(by_off[off], key=_ask_key):
            if any(k["fam"] == "qb" for k in keep):
                removed.append(l)
            elif l["fam"] == "qb":
                (keep if not keep else removed).append(l)
            elif len(keep) < 2:
                keep.append(l)
            else:
                removed.append(l)
    return removed


def qb_hub_removed(legs):
    offs_rc = {l["off"] for l in legs if l["fam"] == "rc" and is_yes(l) and l["off"]}
    return [l for l in legs if l["fam"] == "qb" and is_yes(l) and l["off"] in offs_rc]


def offence_cap2_removed(legs):
    by_off = defaultdict(list)
    for l in legs:
        if is_topic(l) and is_yes(l) and l["off"] is not None:
            by_off[l["off"]].append(l)
    out = []
    for off in sorted(by_off):
        out.extend(sorted(by_off[off], key=_ask_key)[2:])
    return out


TICKET_RULES = {
    "R8_qb_hub": qb_hub_removed,
    "R12_K4_qb_hub_caps": k4_removed,
    "R13_offence_cap2": offence_cap2_removed,
}


def counterfactual(tickets, name, remover):
    touched = rh = rm = flips = one = 0
    for t in tickets:
        x = remover(t["legs"])
        h = sum(1 for l in x if l["o"] == "hit")
        m = sum(1 for l in x if l["o"] == "miss")
        touched += bool(x)
        rh += h
        rm += m
        if t["m"] > 0 and m == t["m"]:
            flips += 1
        if t["m"] > 1 and t["m"] - m == 1:
            one += 1
    return {"rule": name, "tickets_touched": touched, "legs_removed": rh + rm,
            "saved_misses": rm, "passed_winners": rh, "flipped_tickets": flips, "to_one_miss": one}


def all_counterfactuals(tickets):
    rows = [counterfactual(tickets, k, (lambda f: (lambda legs: [l for l in legs if f(l)]))(f))
            for k, f in LEG_RULES.items()]
    rows += [counterfactual(tickets, k, f) for k, f in TICKET_RULES.items()]
    return rows


def failure_mode(leg, offence_stats):
    """Classify one missed QB/receiver leg (first matching mode wins)."""
    o = offence_stats.get((leg["d"], leg["off"]), {"n": 0, "miss": 0, "qbm": 0})
    if leg["side"] == "no":
        return "FM3_PLAYER_NO_CEILING"
    if o["n"] >= COLLAPSE_MIN_LEGS and o["miss"] >= COLLAPSE_MIN_MISSES and o["qbm"] >= 1:
        return "FM1_OFFENCE_COLLAPSE"
    if leg["prot"] and leg["ask"] is not None and leg["ask"] < PROT_SECURE:
        return "FM2_PROT_SUB96"
    if leg["ask"] is None:
        return "FM4_ASKLESS"
    if pressure_tag(leg):
        return "FM5_PRESSURE_TAG"
    return "FM6_ISOLATED"


def offence_stats_from_unique(tags):
    """Per (date, offence): unique YES legs, misses, QB misses. Input rows use y in {0,1}."""
    st = defaultdict(lambda: {"n": 0, "miss": 0, "qbm": 0})
    for r in tags:
        if r["side"] != "yes":
            continue
        k = (r["d"], r.get("off"))
        st[k]["n"] += 1
        st[k]["miss"] += 1 - r["y"]
        st[k]["qbm"] += int(r["fam"] == "qb" and r["y"] == 0)
    return st


def shadow_rows(tickets, offence_stats, built_at_utc):
    """One row per ticket leg, schema cla409.nfl04.postmortem.v1. Post-game audit only."""
    for t in tickets:
        k4 = {(l["tk"], l["side"]) for l in k4_removed(t["legs"])}
        for l in t["legs"]:
            if l["fam"] not in ("qb", "rc"):
                continue
            yield {
                "schema": SCHEMA, "built_at_utc": built_at_utc, "ticket": t["t"], "ticket_n_legs": t["n"],
                "ticket_n_miss": t["m"], "leg_ticker": l["tk"], "side": l["side"], "family": l["fam"],
                "prot": l["prot"], "ask": l["ask"], "outcome": l["o"], "offence": l["off"],
                "hold_z": l["hold"], "def_qbhit_z": l["dpr"], "slow_vs_heat": l["svh"],
                "pressure_tag": pressure_tag(l), "k4_would_remove": (l["tk"], l["side"]) in k4,
                "prot_sub96": bool(l["prot"] and l["ask"] is not None and l["ask"] < PROT_SECURE),
                "failure_mode": failure_mode(l, offence_stats) if l["o"] == "miss" else None,
                "promoted": False, "decision_used": False,
            }


def brier(rows, key):
    return sum((r["y"] - r[key]) ** 2 for r in rows) / len(rows)


def walk_forward_shift(rows, cell, k=20.0, min_prior=20):
    """Chronological: for each test date, shift = sum(y-ask)/(n+k) over earlier legs in the same cell."""
    rows = sorted(rows, key=lambda r: r["dk"])
    out = []
    for d in sorted({r["dk"] for r in rows}):
        prior = [r for r in rows if r["dk"] < d]
        if len(prior) < min_prior:
            continue
        for r in (x for x in rows if x["dk"] == d):
            q = [p for p in prior if cell(p) == cell(r)]
            s = sum(p["y"] - p["ask"] for p in q) / (len(q) + k)
            out.append(dict(r, p=min(0.99, max(0.01, r["ask"] + s))))
    return out


def clustered_t(rows, key_a, key_b, cluster="g"):
    d = [((r["y"] - r[key_a]) ** 2 - (r["y"] - r[key_b]) ** 2, r[cluster]) for r in rows]
    n = len(d)
    mu = sum(x for x, _ in d) / n
    g = defaultdict(float)
    gn = defaultdict(int)
    for x, c in d:
        g[c] += x
        gn[c] += 1
    se = math.sqrt(sum((g[c] - mu * gn[c]) ** 2 for c in g)) / n
    return mu, (mu / se if se > 0 else float("nan"))


def _selftest():
    legs = [
        {"tk": "A", "side": "yes", "o": "miss", "ask": 0.90, "fam": "qb", "off": "KC", "prot": True, "svh": False, "hold": -1.2, "dpr": 0.6, "st": "OK", "d": "26DEC21"},
        {"tk": "B", "side": "yes", "o": "hit", "ask": 0.88, "fam": "rc", "off": "KC", "prot": True, "svh": False, "hold": -1.2, "dpr": 0.6, "st": "OK", "d": "26DEC21"},
        {"tk": "C", "side": "yes", "o": "miss", "ask": 0.86, "fam": "rc", "off": "KC", "prot": True, "svh": False, "hold": -1.2, "dpr": 0.6, "st": "OK", "d": "26DEC21"},
        {"tk": "D", "side": "no", "o": "hit", "ask": 0.92, "fam": "rc", "off": "NE", "prot": False, "svh": False, "hold": None, "dpr": -0.2, "st": "NO_QB_HISTORY", "d": "26DEC21"},
    ]
    t = [{"t": "T1", "r": "no", "n": 4, "m": 2, "legs": legs}]
    assert {l["tk"] for l in k4_removed(legs)} == {"B", "C"}, "QB at 0.90 kept; both receivers removed"
    assert {l["tk"] for l in qb_hub_removed(legs)} == {"A"}
    assert offence_cap2_removed(legs) == [legs[2]]
    cf = counterfactual(t, "k4", k4_removed)
    assert cf["saved_misses"] == 1 and cf["passed_winners"] == 1 and cf["flipped_tickets"] == 0
    assert failure_mode(legs[0], {("26DEC21", "KC"): {"n": 9, "miss": 5, "qbm": 2}}) == "FM1_OFFENCE_COLLAPSE"
    assert failure_mode(legs[0], {}) == "FM2_PROT_SUB96"
    assert date_key("KXNFLREC-26DEC27ABCDEF-X-1") == "261227"
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickets")
    ap.add_argument("--tags")
    ap.add_argument("--out")
    ap.add_argument("--built-at-utc", default="")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        _selftest()
        return 0
    tags = load_jsonl(a.tags)
    tags = [r for r in tags if date_key(r["tk"]) < HOLDOUT_START]
    tickets = enrich(load_jsonl(a.tickets), tags)
    for row in all_counterfactuals(tickets):
        print(json.dumps(row))
    if a.out:
        st = offence_stats_from_unique(tags)
        with open(a.out, "w") as fh:
            for row in shadow_rows(tickets, st, a.built_at_utc):
                fh.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
