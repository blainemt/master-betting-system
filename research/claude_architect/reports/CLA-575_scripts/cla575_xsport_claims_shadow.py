"""CLA-575 cross-sport external-claim shadow (prototype, NOT EXECUTED).

Research only. python3 needed approval in the Claude Architect parallel runner on
Dec 28, 2026, so every number in the report came from inline jq. This port mirrors
the jq programs in README.md; check it against the stored outputs before use:

    t3_rank_rules_by_sport.json, t4_team_dueness_by_sport.json,
    shadow_claim_cards_2026-12-26.jsonl

It never opens a database, never sends an order or RFQ, and writes only to the
path passed on the command line.
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict

SCHEMA_CARD = "cla575.xsport_claim_card.v1"
SCHEMA_STREAK = "cla575.team_streak.v1"


# ---------------------------------------------------------------------------
# 1. Team residual streak (dueness) features, one row per game, no leakage.
#    State is updated only after a whole date is scored.
# ---------------------------------------------------------------------------
def team_streak_rows(games: list[dict]) -> list[dict]:
    """games: {sp,d,h,a,L,T}; L may be None (NHL: no close on disk)."""
    out = []
    by_sport = defaultdict(list)
    for g in games:
        if g.get("T") is not None and g["d"] < "2026-12-27":
            by_sport[g["sp"]].append(g)
    for sp, rows in by_sport.items():
        rows.sort(key=lambda g: g["d"])
        days = defaultdict(list)
        for g in rows:
            days[g["d"]].append(g)
        tm: dict[str, list[float]] = {}
        n = s1 = s2 = 0.0
        nt = st = 0.0
        for d in sorted(days):
            scored = []
            for g in days[d]:
                if g.get("L") is not None:
                    line, mkt = g["L"], True
                elif nt >= 200:
                    line, mkt = round((st / nt) * 2) / 2, False
                else:
                    continue
                H, A = tm.get(g["h"], []), tm.get(g["a"], [])
                last = H[-3:] + A[-3:]
                sg = math.sqrt(s2 / n - (s1 / n) ** 2) if n >= 100 else None
                r = g["T"] - line
                scored.append({
                    "schema": SCHEMA_STREAK, "sp": sp, "d": d, "h": g["h"], "a": g["a"],
                    "L": line, "mkt": mkt, "T": g["T"], "r": r, "sg": sg,
                    "nh": len(H), "na": len(A),
                    "oh": sum(1 for x in H[-3:] if x > 0), "uh": sum(1 for x in H[-3:] if x < 0),
                    "oa": sum(1 for x in A[-3:] if x > 0), "ua": sum(1 for x in A[-3:] if x < 0),
                    "m3": (sum(last) / len(last)) if last else None,
                })
            out.extend(scored)
            for x in scored:
                n += 1
                s1 += x["r"]
                s2 += x["r"] ** 2
                tm[x["h"]] = (tm.get(x["h"], []) + [x["r"]])[-10:]
                tm[x["a"]] = (tm.get(x["a"], []) + [x["r"]])[-10:]
            for g in days[d]:
                nt += 1
                st += g["T"]
    return out


def streak_state(row: dict) -> str | None:
    """cold = 5+ of the two teams' last 6 team-games went under the line."""
    if row["nh"] < 3 or row["na"] < 3 or row["sg"] is None:
        return None
    if row["uh"] + row["ua"] >= 5:
        return "cold"
    if row["oh"] + row["oa"] >= 5:
        return "hot"
    return "mid"


def clustered_slope(rows: list[dict], x: str = "m3", y: str = "r") -> dict:
    """OLS slope of y on x with date-clustered sandwich SE (matches jq `slope`)."""
    rows = [r for r in rows if r.get(x) is not None]
    nobs = len(rows)
    xb = sum(r[x] for r in rows) / nobs
    yb = sum(r[y] for r in rows) / nobs
    sxx = sum((r[x] - xb) ** 2 for r in rows)
    b = sum((r[x] - xb) * (r[y] - yb) for r in rows) / sxx
    by_d = defaultdict(float)
    for r in rows:
        by_d[r["d"]] += (r[x] - xb) * ((r[y] - yb) - b * (r[x] - xb))
    se = math.sqrt(sum(u * u for u in by_d.values())) / sxx
    return {"b": b, "se": se, "z": b / se}


# ---------------------------------------------------------------------------
# 2. Per-sport ranking rule replay (mid vs model vs edge), one leg per game.
# ---------------------------------------------------------------------------
def pick(legs: list[dict], key, k: int) -> list[dict]:
    seen, out = set(), []
    for leg in sorted(legs, key=lambda l: -key(l)):
        if len(out) >= k:
            break
        if leg["g"] in seen:
            continue
        seen.add(leg["g"])
        out.append(leg)
    return out


def rank_rules(legs: list[dict]) -> list[dict]:
    pool = [l for l in legs if l.get("tight") and l.get("mid") is not None
            and l.get("c") is not None and l.get("a") is not None and l["mid"] >= 0.8]
    res = []
    for sp in sorted({l["sp"] for l in pool}):
        k = 4 if sp == "nhl" else 8
        slates = []
        by_d = defaultdict(list)
        for l in pool:
            if l["sp"] == sp:
                by_d[l["d"]].append(l)
        for d, ls in sorted(by_d.items()):
            if len({l["g"] for l in ls}) < k:
                continue
            slates.append({
                "d": d,
                "mid": sum(l["y"] for l in pick(ls, lambda l: l["mid"], k)),
                "model": sum(l["y"] for l in pick(ls, lambda l: l["c"], k)),
                "edge": sum(l["y"] for l in pick(ls, lambda l: l["c"] - l["a"], k)),
            })
        res.append({"sp": sp, "k": k, "slates": len(slates), "slips": slates})
    return res


# ---------------------------------------------------------------------------
# 3. Claim card (shadow, log only).
# ---------------------------------------------------------------------------
def claim_card(leg: dict) -> dict:
    flags = []
    if leg.get("in_top16_edge") and not leg.get("in_top16_mid"):
        flags.append("EDGE_ONLY_PICK")
    if leg.get("label") != "AGREE":
        flags.append("MODEL_GAP_LABEL")
    if leg["mid"] < 0.85:
        flags.append("BELOW_85")
    if leg["sp"] == "ncaab":
        flags.append("LIVE_EXCLUDED_SPORT")
    return {
        "schema": SCHEMA_CARD, "d": leg["d"], "sp": leg["sp"], "g": leg["g"],
        "ty": leg["ty"], "sd": leg["sd"], "mid": leg["mid"], "model": leg.get("c"),
        "ask": leg.get("a"), "p_leg": leg["mid"], "rank_key": "mid",
        "rank_mid": leg.get("rank_mid"), "rank_edge": leg.get("rank_edge"),
        "in_top16_mid": leg.get("in_top16_mid"), "in_top16_edge": leg.get("in_top16_edge"),
        "alert_label": leg.get("label"), "flags": flags,
        "claims": ["C1", "C2", "C3", "C8"], "action": "LOG_ONLY", "y": leg.get("y"),
    }


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: cla575_xsport_claims_shadow.py <b_ranked_bt.jsonl> <out.jsonl>")
        return 2
    with open(argv[1]) as fh:
        legs = [json.loads(line) for line in fh if line.strip()]
    cards = [claim_card(l) for l in legs
             if l["d"] == "2026-12-26" and l.get("tight") and l.get("mid") is not None]
    with open(argv[2], "w") as fh:
        for c in cards:
            fh.write(json.dumps(c) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
