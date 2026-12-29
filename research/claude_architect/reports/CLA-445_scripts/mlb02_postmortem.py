"""CLA-445 MLB-02 post-mortem stage (shadow only). NOT EXECUTED in the authoring session:
python3 was refused in the runner. Port of stage S, P2 and P3 in README.md; verify against
shadow_postmortem_2026.jsonl and res_p2_veto_two_sided.json / res_p3_ticket_counterfactual.json
before any use.

Research only. Reads JSONL files; never opens a database, never places or edits orders.
Chase is a logged tag: chase_action is always "none" (CLA-351 R1, confirmed here).
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from typing import Iterable

SCHEMA = "cla445.mlb02.postmortem.v1"
PROT_MIN_ASK = 0.96     # *PROT YES floor rule (standing order + CLA-276/296)
DABBLE_MIN_ASK = 0.93   # CLA-351 R9
VETOES = {
    "V1_lo": lambda r: r["tag"] == "lo",
    "V2_opp_below": lambda r: r["fo"] < 0,
    "V3_pit_below": lambda r: r["fp"] < 0,
    "V4_hi": lambda r: r["tag"] == "hi",
    "V5_both_below": lambda r: r["dp"] == "BB",
    "V6_both_above": lambda r: r["dp"] == "AA",
}


def dp_cell(fp: float, fo: float) -> str:
    return ("A" if fp > 0 else "B") + ("A" if fo > 0 else "B")


def attribution(kind: str, y: int, tag: str) -> str:
    if y == 1:
        return "HIT"
    if tag == "warmup":
        return "MISS_TAG_WARMUP"
    if (kind == "FLOOR" and tag == "lo") or (kind == "CEILING" and tag == "hi"):
        return "MISS_CHASE_CONSISTENT"
    if (kind == "FLOOR" and tag == "hi") or (kind == "CEILING" and tag == "lo"):
        return "MISS_CHASE_CONTRARY"
    return "MISS_CHASE_NEUTRAL"


def shadow_rows(st: dict) -> Iterable[dict]:
    """st: one st445.jsonl row (starters351 + klo, khi, dp)."""
    dp = st.get("dp") or dp_cell(st["fp"], st["fo"])
    for kind, side, leg in (("FLOOR", "yes", st.get("safe")), ("CEILING", "no", st.get("csafe"))):
        if leg is None:
            continue
        ask = leg.get("ask", leg.get("na"))
        mid = leg.get("mid", leg.get("nm"))
        y = leg["y"]
        exact = st["klo"] == st["khi"]
        if y == 1:
            margin = None
        elif kind == "FLOOR":
            margin = (leg["r"] - st["khi"]) if exact else None
        else:
            margin = st["klo"] - leg["r"] + 1  # lower bound only (ladder stops at the ceiling rung)
        row = {"tag": st["tag"], "fp": st["fp"], "fo": st["fo"], "dp": dp}
        yield {
            "schema": SCHEMA, "slate_date": st["date"], "game_pk": st["gp"], "pitcher_id": st["pid"],
            "leg_kind": kind, "side": side, "rung": leg["r"], "ask_pre": ask, "mid_pre": mid, "y": y,
            "resid": y - mid, "ch_sum": st["ch"], "f_pch": st["fp"], "f_och": st["fo"],
            "ch_cls": st["tag"], "dp_cell": dp, "k_lo": st["klo"], "k_hi": st["khi"],
            "depth_observed": y == 1 or exact, "miss_margin": margin,
            "attribution": attribution(kind, y, st["tag"]),
            "would_veto": {k: f(row) for k, f in VETOES.items()},
            "policy": {"chase_action": "none", "prot_eligible": kind == "FLOOR" and ask >= PROT_MIN_ASK,
                       "dabble_eligible": kind == "FLOOR" and ask >= DABBLE_MIN_ASK,
                       "ceiling_banned": kind == "CEILING"},
        }


def clustered(rows: list[dict]) -> dict:
    """Mean residual with a slate-date clustered SE (sqrt(sum_d (sum res_d)^2) / n)."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    by_d: dict[str, float] = defaultdict(float)
    for r in rows:
        by_d[r["slate_date"]] += r["resid"]
    se = math.sqrt(sum(v * v for v in by_d.values())) / n
    return {"n": n, "hit": sum(r["y"] for r in rows) / n, "mid": sum(r["mid_pre"] for r in rows) / n,
            "res": sum(r["resid"] for r in rows) / n, "se": se,
            "miss": sum(1 for r in rows if r["y"] == 0)}


def veto_two_sided(rows: list[dict], kind: str) -> dict:
    """P2: for each veto, vetoed set (misses rescued = miss, winners lost = n - miss) vs kept."""
    legs = [r for r in rows if r["leg_kind"] == kind]
    out = {"all": clustered(legs)}
    for v in VETOES:
        out[v] = {"vetoed": clustered([r for r in legs if r["would_veto"][v]]),
                  "kept": clustered([r for r in legs if not r["would_veto"][v]])}
    return out


def ticket_counterfactual(rows: list[dict], k: int, rule: str, tb: int = 1) -> dict:
    """P3: per slate, top-k floors by ask (tie-break pitcher id * tb) under baseline and rule."""
    floors = [r for r in rows if r["leg_kind"] == "FLOOR"]
    by_d: dict[str, list[dict]] = defaultdict(list)
    for r in floors:
        by_d[r["slate_date"]].append(r)

    def pick(legs: list[dict], rl: str) -> list[dict]:
        if rl in VETOES:
            legs = [r for r in legs if not r["would_veto"][rl]]
        if rl == "BB_first":
            key = lambda r: (0 if r["dp_cell"] == "BB" else 1, -r["ask_pre"], tb * r["pitcher_id"])
        else:
            key = lambda r: (-r["ask_pre"], tb * r["pitcher_id"])
        return sorted(legs, key=key)[:k]

    res = {"slates": 0, "changed": 0, "base_allhit": 0, "rule_allhit": 0}
    for legs in by_d.values():
        b, x = pick(legs, "base"), pick(legs, rule)
        if len(b) < k or len(x) < k:
            continue
        res["slates"] += 1
        res["changed"] += sorted(r["pitcher_id"] for r in b) != sorted(r["pitcher_id"] for r in x)
        res["base_allhit"] += min(r["y"] for r in b)
        res["rule_allhit"] += min(r["y"] for r in x)
    return res


def main(path: str) -> None:
    rows = []
    with open(path) as fh:
        for line in fh:
            rows.extend(shadow_rows(json.loads(line)))
    print(json.dumps({"floors": veto_two_sided(rows, "FLOOR"), "ceilings": veto_two_sided(rows, "CEILING")},
                     default=float)[:2000])


if __name__ == "__main__":
    main(sys.argv[1])
