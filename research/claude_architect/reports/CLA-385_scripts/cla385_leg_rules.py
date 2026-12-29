#!/usr/bin/env python3
"""CLA-385 leg-selection rules for the "Candidate X handles" topic (shadow only).

Status: WRITTEN BUT NOT EXECUTED. python3 was refused in the parallel runner on
2026-12-27; every number in the report comes from the jq programs in README.md.
`--selftest` re-derives the README check values from the CLA-287 shadow rows.

This module never places orders, never sends RFQs, never opens a database and
never reads a Dec 27+ outcome (rows with y == null are skipped).

Usage:
  python3 cla385_leg_rules.py shadow --rows S287/s3_shadow_rows.jsonl --out out.jsonl
  python3 cla385_leg_rules.py lint --ticket ticket.json
  python3 cla385_leg_rules.py --selftest
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

SCHEMA = "cla385.handle_leg_rules.v1"
REPO = Path("/workspace/master-betting")
S287 = REPO / "research/claude_architect/reports/CLA-287_scripts"

# Thresholds (report section 6). Integer cents avoid the 0.95 - 0.90 float trap.
IXG_CUT = 0.591            # MoneyPuck 2025-26 individual xG per 60, tercile cut
MIN_ASK_C = 90             # NHL NO points universe floor (ask, cents)
MAX_WIDTH_C = 4            # ask - bid, integer cents
MAX_ASK_C = 97             # 98c+ veto (CLA-363)
MAX_NHL_NO_PTS_PER_TEAM = 1
MAX_NHL_NO_PTS_PER_GAME = 2
TWO_LETTER = ("LA", "NJ", "SJ", "TB")


def cents(x: float) -> int:
    return int(round(x * 100))


def first_team(teams: str) -> str:
    if len(teams) == 6:
        return teams[:3]
    if len(teams) == 4:
        return teams[:2]
    if teams[:2] in TWO_LETTER:
        return teams[:2]
    return teams[:3]


def game_and_team(ticker: str) -> tuple[str, str]:
    """KXNHLPTS-26DEC26TBFLA-FLAAEKBLAD5-2 -> ('26DEC26TBFLA', '26DEC26TBFLA:A')."""
    parts = ticker.split("-")
    game, seg = parts[1], parts[2]
    side = "H" if seg.startswith(first_team(game[7:])) else "A"
    return game, f"{game}:{side}"


def classify(row: dict) -> dict:
    """Return the rule class and builder action for one NHL NO points leg."""
    ask_c = cents(row["ask"])
    width_c = cents(row["ask"]) - cents(row["bid"])
    thr = row.get("threshold")
    side = row.get("side")
    ix = row.get("ixg60_prior")
    reasons = []
    if side != "no":
        reasons.append("side_not_no")
    if thr not in (2, 3):
        reasons.append("threshold_not_2_or_3")
    if ask_c < MIN_ASK_C:
        reasons.append("ask_below_90c")
    if width_c > MAX_WIDTH_C:
        reasons.append("quote_width_5c_plus")
    if ask_c > MAX_ASK_C:
        reasons.append("ask_98c_plus_veto")
    if reasons:
        return {"rule_class": "OUT", "action": "exclude", "reasons": reasons}
    if ix is None:
        return {"rule_class": "R4", "action": "neutral", "reasons": ["no_prior_row"]}
    if ix < IXG_CUT and thr == 2:
        return {"rule_class": "R1", "action": "prefer", "reasons": []}
    if ix < IXG_CUT and thr == 3:
        return {"rule_class": "R2", "action": "neutral", "reasons": ["flag_no3_no_gain"]}
    if thr == 3:
        # High-ixG forward NO 3+: the "NO ceiling on an active scorer" pattern.
        return {"rule_class": "R3", "action": "demote", "reasons": ["scorer_no3_ceiling"]}
    return {"rule_class": "R3", "action": "neutral", "reasons": []}


def lint_ticket(legs: list[dict]) -> list[dict]:
    """Ticket-level caps for NHL NO points legs (report rules N4 to N7)."""
    findings = []
    nhl = [l for l in legs if l["ticker"].startswith("KXNHLPTS-") and l.get("side") == "no"]
    by_team, by_game, by_player = defaultdict(list), defaultdict(list), defaultdict(list)
    for l in nhl:
        g, t = game_and_team(l["ticker"])
        by_team[t].append(l["ticker"])
        by_game[g].append(l["ticker"])
        by_player[l["ticker"].split("-")[2]].append(l["ticker"])
    for t, xs in by_team.items():
        if len(xs) > MAX_NHL_NO_PTS_PER_TEAM:
            findings.append({"rule": "N4_team_cap", "level": "BLOCK", "key": t, "legs": xs})
    for g, xs in by_game.items():
        if len(xs) > MAX_NHL_NO_PTS_PER_GAME:
            findings.append({"rule": "N5_game_cap", "level": "BLOCK", "key": g, "legs": xs})
    for p, xs in by_player.items():
        if len(xs) > 1:
            findings.append({"rule": "N6_one_rung_per_player", "level": "BLOCK", "key": p, "legs": xs})
    for l in legs:
        if l["ticker"].startswith("KXNHLPTS-") and l.get("side") == "yes" and not l.get("prot"):
            findings.append({"rule": "P1_prot_on_yes_props", "level": "BLOCK", "key": l["ticker"]})
    return findings


def shadow_rows(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        c = classify(r)
        game, team = game_and_team(r["ticker"])
        out.append({
            "schema": SCHEMA,
            "slate_date": r["slate_date"],
            "leg": r["leg"],
            "ticker": r["ticker"],
            "game_key": game,
            "team_key": team,
            "player_key": r.get("player_key"),
            "threshold": r.get("threshold"),
            "ask": r["ask"],
            "bid": r["bid"],
            "mid": r["mid"],
            "width_c": cents(r["ask"]) - cents(r["bid"]),
            "ixg60_prior": r.get("ixg60_prior"),
            "ixg_source": "moneypuck_2025_26_individual_xg_per60",
            "rule_class": c["rule_class"],
            "builder_action": c["action"],
            "reasons": c["reasons"],
            "p_leg": r["mid"],
            "p_leg_source": "kalshi_mid",
            "handle_source": "moneypuckdotcom",
            "live_effect": "none_shadow_only",
        })
    return out


def load_jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def clustered_se(rows: list[dict]) -> float:
    by_d = defaultdict(float)
    for r in rows:
        by_d[r["slate_date"]] += r["y"] - r["mid"]
    return math.sqrt(sum(v * v for v in by_d.values())) / len(rows)


def poisson_binomial_cdf(m: int, ps: list[float]) -> float:
    dist = [1.0]
    for q in ps:
        nxt = [0.0] * (len(dist) + 1)
        for k, v in enumerate(dist):
            nxt[k] += v * (1 - q)
            nxt[k + 1] += v * q
        dist = nxt
    return sum(dist[: m + 1])


def selftest() -> int:
    rows = load_jsonl(S287 / "s3_shadow_rows.jsonl")
    u = [r for r in rows if r.get("in_universe") is True and r.get("y") is not None]
    assert len(u) == 681, len(u)
    assert len({r["slate_date"] for r in u}) == 15
    r1 = [r for r in u if r.get("builder_hint") == "prefer"]
    r3 = [r for r in u if r.get("flag") is False]
    assert (len(r1), sum(r["y"] for r in r1)) == (169, 163)
    assert (len(r3), sum(r["y"] for r in r3)) == (427, 388)
    d1 = sum(r["y"] - r["mid"] for r in r1) / len(r1)
    assert round(d1 * 1000) / 10 == 4.3, d1
    assert round(clustered_se(r1) * 1000) / 10 == 2.0
    # Classifier must agree with CLA-287 hints on every universe row, except
    # the 3 universe rows at 98c+ (1 of them a "prefer"), which the added
    # 98c+ veto moves to OUT.
    vetoed = 0
    for r in u:
        c = classify(r)
        if cents(r["ask"]) > MAX_ASK_C:
            assert c["rule_class"] == "OUT"
            vetoed += 1
            continue
        if r.get("builder_hint") == "prefer":
            assert c["rule_class"] == "R1", (r["leg"], c)
    assert vetoed == 3, vetoed
    act = {"2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12", "2026-12-16",
           "2026-12-17", "2026-12-18", "2026-12-21", "2026-12-26"}
    g = [r for r in r1 if r["slate_date"] in act]
    miss = sum(1 - r["y"] for r in g)
    assert (len(g), miss) == (93, 1)
    p = poisson_binomial_cdf(miss, [1 - r["mid"] for r in g])
    assert abs(p - 0.00455) < 0.00001, p
    # Same-team pair double misses.
    by_d = defaultdict(list)
    for r in u:
        by_d[r["slate_date"]].append(r)
    same_team = [0, 0]
    for legs in by_d.values():
        for i in range(len(legs)):
            for j in range(i + 1, len(legs)):
                a, b = legs[i], legs[j]
                if a["player_key"] == b["player_key"]:
                    continue
                ga, ta = game_and_team(a["ticker"])
                gb, tb = game_and_team(b["ticker"])
                if ga == gb and ta == tb:
                    same_team[0] += 1
                    same_team[1] += (1 - a["y"]) * (1 - b["y"])
    assert same_team == [1039, 17], same_team
    print("selftest ok")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", choices=["shadow", "lint"])
    ap.add_argument("--rows")
    ap.add_argument("--ticket")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.cmd == "shadow":
        out = shadow_rows(load_jsonl(Path(a.rows)))
        Path(a.out).write_text("".join(json.dumps(r) + "\n" for r in out))
        return 0
    if a.cmd == "lint":
        legs = json.loads(Path(a.ticket).read_text())
        legs = legs["legs"] if isinstance(legs, dict) else legs
        findings = lint_ticket(legs)
        print(json.dumps(findings, indent=1))
        return 1 if any(f["level"] == "BLOCK" for f in findings) else 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
