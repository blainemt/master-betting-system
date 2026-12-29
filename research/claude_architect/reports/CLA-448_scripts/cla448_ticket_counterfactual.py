#!/usr/bin/env python3
"""CLA-448 ticket-level counterfactual for the MLB velocity-decline veto (shadow only).

NEVER EXECUTED in the authoring session (python3 refused in the parallel runner); the
numbers in the report come from the equivalent jq passes in README.md. Research only:
reads JSONL extracts, writes one shadow JSONL. No database, no network, no orders.

Usage:
  python3 cla448_ticket_counterfactual.py \
      --legs ../CLA-259_scripts/legs259.jsonl \
      --out shadow_cla448_ticket_cf.jsonl --n 3 5 8
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
from collections import defaultdict
from typing import Callable, Iterable

SCHEMA = "cla448.mlb05.ticket_cf.v1"
LO, HI = 0.85, 0.97          # leg price band (98c+ vetoed elsewhere)
DN, UP = -0.5, 0.5           # mph thresholds, fixed from CLA-307 2023-2025 outcome floors
H2_START = "2026-07-01"


def velo_class(d3: float | None) -> str:
    if d3 is None:
        return "MISS"
    if d3 <= DN:
        return "DN"
    if d3 < UP:
        return "FLAT"
    return "UP"


def candidate_legs(rows: Iterable[dict]) -> list[dict]:
    out = []
    for r in rows:
        if r.get("mid") is None or r.get("bid") is None or r.get("ask") is None:
            continue
        base = {"d": r["d"], "g": r["g"], "p": r["p"], "rung": r["rung"], "d3": r.get("d3")}
        if LO <= r["ask"] <= HI:
            out.append({**base, "side": "yes", "price": r["ask"], "pm": r["mid"], "hit": r["y"] == 1})
        no_ask = 1.0 - r["bid"]
        if LO <= no_ask <= HI:
            out.append({**base, "side": "no", "price": no_ask, "pm": 1.0 - r["mid"], "hit": r["y"] == 0})
    for leg in out:
        leg["cls"] = velo_class(leg["d3"])
        leg["di"] = (dt.date.fromisoformat(leg["d"]) - dt.date(1970, 1, 1)).days
    return out


POLICIES: dict[str, Callable[[dict], bool]] = {
    "base": lambda l: True,
    "veloyes": lambda l: l["side"] == "no" or l["cls"] in ("FLAT", "UP"),
    "veloyesm": lambda l: l["side"] == "no" or l["cls"] != "DN",
    "velono": lambda l: l["side"] == "yes" or l["cls"] != "UP",
    "velo": lambda l: (l["cls"] in ("FLAT", "UP")) if l["side"] == "yes" else (l["cls"] != "UP"),
    "placebo": lambda l: (l["p"] + l["di"]) % 4 != 0,
}


def build_ticket(day_legs: list[dict], policy: str, n: int) -> list[dict]:
    """One leg per pitcher (his highest-p eligible leg): switch player, never a tighter rung."""
    best: dict[int, dict] = {}
    for leg in day_legs:
        if not POLICIES[policy](leg):
            continue
        cur = best.get(leg["p"])
        if cur is None or leg["pm"] > cur["pm"]:
            best[leg["p"]] = leg
    ranked = sorted(best.values(), key=lambda l: (-l["pm"], l["p"]))
    return ranked[:n]


def key(leg: dict) -> str:
    return f'{leg["p"]}{leg["side"]}{leg["rung"]}'


def run(legs: list[dict], pools=("yes", "no", "mix"), ns=(3, 5, 8)) -> list[dict]:
    by_day: dict[str, list[dict]] = defaultdict(list)
    for leg in legs:
        by_day[leg["d"]].append(leg)
    rows = []
    for pool in pools:
        for n in ns:
            for d in sorted(by_day):
                day = [l for l in by_day[d] if pool == "mix" or l["side"] == pool]
                tickets = {pol: build_ticket(day, pol, n) for pol in POLICIES}
                if any(len(t) != n for t in tickets.values()):
                    continue  # paired by date: every policy must fill the ticket
                base_keys = {key(l) for l in tickets["base"]}
                base_won = all(l["hit"] for l in tickets["base"])
                for pol, t in tickets.items():
                    keys = {key(l) for l in t}
                    q = math.prod(l["pm"] for l in t)
                    c = math.prod(l["price"] for l in t)
                    won = all(l["hit"] for l in t)
                    removed = [l for l in tickets["base"] if key(l) not in keys]
                    added = [l for l in t if key(l) not in base_keys]
                    rows.append({
                        "schema": SCHEMA, "date": d, "half": "H1" if d < H2_START else "H2",
                        "pool": pool, "n_legs": n, "policy": pol,
                        "legs": [{"p": l["p"], "g": l["g"], "side": l["side"], "rung": l["rung"],
                                  "price": round(l["price"], 4), "p_mid": round(l["pm"], 4),
                                  "d3": l["d3"], "cls": l["cls"], "hit": l["hit"]} for l in t],
                        "p_ticket_mid": round(q, 5), "cost_product_ask": round(c, 5),
                        "won": won, "base_won": base_won,
                        "removed_hits": [l["hit"] for l in removed],
                        "added_hits": [l["hit"] for l in added],
                        "ret_per_dollar": round((1.0 / c if won else 0.0) - 1.0, 5),
                    })
    return rows


def summarise(rows: list[dict]) -> list[dict]:
    cells: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        cells[(r["pool"], r["n_legs"], r["policy"])].append(r)
    out = []
    for (pool, n, pol), rs in sorted(cells.items()):
        won = sum(r["won"] for r in rs)
        exp = sum(r["p_ticket_mid"] for r in rs)
        var = sum(r["p_ticket_mid"] * (1 - r["p_ticket_mid"]) for r in rs)
        rem = [h for r in rs for h in r["removed_hits"]]
        add = [h for r in rs for h in r["added_hits"]]
        out.append({
            "pool": pool, "n_legs": n, "policy": pol, "dates": len(rs), "won": won,
            "expected": round(exp, 1), "z_vs_mid": round((won - exp) / math.sqrt(var), 2) if var > 0 else None,
            "brier": round(sum((r["p_ticket_mid"] - r["won"]) ** 2 for r in rs) / len(rs), 4),
            "removed": [len(rem), sum(rem)], "added": [len(add), sum(add)],
            "base_only_win": sum(r["base_won"] and not r["won"] for r in rs),
            "policy_only_win": sum(r["won"] and not r["base_won"] for r in rs),
        })
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, nargs="+", default=[3, 5, 8])
    a = ap.parse_args()
    with open(a.legs) as fh:
        legs = candidate_legs(json.loads(line) for line in fh if line.strip())
    rows = run(legs, ns=tuple(a.n))
    with open(a.out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    for s in summarise(rows):
        print(json.dumps(s))


if __name__ == "__main__":
    main()
