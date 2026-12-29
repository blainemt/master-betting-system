#!/usr/bin/env python3
"""CLA-458 booster-engine post-mortem: component tagger, pre-bet lint, rule replay, shadow writer.

RESEARCH / SHADOW ONLY. Not wired into any live path. This file was written while python3 was refused in
the Claude Architect parallel runner, so it has NOT been executed. Every number in the CLA-458 report
comes from the inline jq programs in README.md, which this module mirrors. A test should first assert
that `replay(load_tickets(TK458), RULESETS["R8"])` reproduces res_cf_rules.jsonl row "R8 R7+spread"
(193 tickets, 25 clean, exp_clean 19.35).

Inputs are JSONL files only. It never opens a SQLite database and never calls Kalshi.
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

HERE = Path(__file__).resolve().parent
TK458 = HERE / "tk458.jsonl"

PROT_ASK_FLOOR = 0.96          # *PROT YES below this is blocked (switch player, never a tighter rung)
NFL_RUSH_NO_FLOOR = 0.95       # NFL rushing-yards NO ceilings below this: shadow veto (V-RUSH)
TAIL_NO_BAND = (0.85, 0.97)    # tail-total / team-total NO booster admission band
COPY_CAP_PER_SLATE = 1         # a contract may appear on at most this many tickets per slate (CLA-269)
GAME_LEVEL_LEGS_PER_GAME = 1   # one total/spread/team-total leg per game (CLA-403/451)


def series(ticker: str) -> str:
    return ticker.split("-")[0]


def game_key(ticker: str) -> str:
    parts = ticker.split("-")
    return parts[1] if len(parts) > 1 else ""


def component(leg: dict) -> str:
    """Blueprint component of one leg. Same precedence as the jq `comp` function."""
    s, sd, sp, a = series(leg["t"]), leg["sd"], leg["sp"], leg.get("a") or 0.0
    if sp == "ncaab":
        return "X_ncaab"
    if "PROT" in s:
        if sd == "yes":
            return "C6_prot96" if a >= PROT_ASK_FLOOR else "C6_protlt96"
        return "C6_prot_no"
    if "TEAMTOTAL" in s:
        return "C1_tt_no" if sd == "no" else "C1_tt_yes"
    if "TOTAL" in s:
        return "C1_total_no" if sd == "no" else "C1_total_yes"
    if "SPREAD" in s or "WINMARGIN" in s:
        return "C1_spread_no" if sd == "no" else "C1_spread_yes"
    if "GAME" in s or "ML" in s:
        return "A_ml_yes" if sd == "yes" else "A_ml_no"
    return "C2_no_ceiling" if sd == "no" else "S_std_yes"


# --- veto predicates (keys match the jq `veto` function) -------------------------------------------
VETO = {
    "prot":   lambda l: l["c"] == "C6_protlt96",
    "ncaab":  lambda l: l["c"] == "X_ncaab",
    "std":    lambda l: l["c"] == "S_std_yes",
    "spread": lambda l: l["c"] == "C1_spread_no",
    "anch":   lambda l: l["c"] in ("A_ml_yes", "A_ml_no", "C1_spread_yes"),
    "n98":    lambda l: l["c"] == "C2_no_ceiling" and l["a"] >= 0.98,
    "rush":   lambda l: l["c"] == "C2_no_ceiling" and l["ser"] == "KXNFLRSHYDS" and l["a"] < NFL_RUSH_NO_FLOOR,
    "nlt85":  lambda l: l["c"] == "C2_no_ceiling" and l["a"] < 0.85,
    "tail":   lambda l: l["c"] in ("C1_total_no", "C1_tt_no"),
}
RULESETS = {
    "R0": [], "R1": ["prot"], "R2": ["ncaab"], "R3": ["std"], "R4": ["spread"],
    "R7": ["prot", "ncaab", "std"], "R8": ["prot", "ncaab", "std", "spread"],
    "R15": ["prot", "ncaab", "std", "spread", "rush"],
    "R16": ["prot", "ncaab", "std", "tail"],
}


def load_tickets(path: Path) -> list[dict]:
    out = []
    with open(path) as fh:
        for line in fh:
            if line.strip():
                out.append(json.loads(line))
    return out


def replay(tickets: Iterable[dict], keys: list[str]) -> dict:
    rows = []
    for tk in tickets:
        if not tk.get("priced"):
            continue
        kept = [l for l in tk["legs"] if not any(VETO[k](l) for k in keys)]
        if not kept:
            continue
        pa = math.prod(l["a"] for l in kept)
        rows.append({"n": len(kept), "m": sum(1 - l["y"] for l in kept), "pa": pa, "d": tk["d"]})
    clean = sum(1 for r in rows if r["m"] == 0)
    exp = sum(r["pa"] for r in rows)
    var = sum(r["pa"] * (1 - r["pa"]) for r in rows)
    ret = sum(1 / r["pa"] for r in rows if r["m"] == 0) / max(len(rows), 1)
    return {"tickets": len(rows), "clean": clean, "exp_clean": round(exp, 2),
            "rho": round(clean / exp, 2) if exp else None,
            "z": round((clean - exp) / math.sqrt(var), 2) if var else None,
            "ret_per_1": round(ret, 3)}


# --- pre-bet lint ---------------------------------------------------------------------------------
@dataclass
class LintResult:
    verdict: str = "PASS"                 # PASS | WARN | BLOCK
    hard: list[str] = field(default_factory=list)
    soft: list[str] = field(default_factory=list)


def lint_ticket(legs: list[dict], slate_copies: dict[str, int]) -> LintResult:
    """legs: [{t, sd, sp, a}] for one candidate ticket. slate_copies: contract -> tickets already built today."""
    res = LintResult()
    games: dict[str, int] = {}
    for l in legs:
        l = dict(l, c=component(l), ser=series(l["t"]), g=game_key(l["t"]))
        if l["c"] == "X_ncaab":
            res.hard.append(f"H1_ncaab:{l['t']}")
        if l["c"] == "S_std_yes":
            res.hard.append(f"H2_yes_prop_not_prot:{l['t']}")
        if l["c"] == "C6_protlt96":
            res.hard.append(f"H3_prot_yes_below_96c:{l['t']}")
        if slate_copies.get(l["t"], 0) >= COPY_CAP_PER_SLATE:
            res.hard.append(f"H4_copy_cap:{l['t']}")
        if l["c"].startswith("C1_"):
            games[l["g"]] = games.get(l["g"], 0) + 1
        if l["c"] == "C1_spread_no":
            res.soft.append(f"S1_spread_no_shadow_only:{l['t']}")
        if VETO["rush"](l):
            res.soft.append(f"S2_nfl_rush_no_below_95c:{l['t']}")
        if l["c"] == "C2_no_ceiling" and l["a"] >= 0.98:
            res.soft.append(f"S3_98c_no_ceiling_filler:{l['t']}")
    for g, n in games.items():
        if n > GAME_LEVEL_LEGS_PER_GAME:
            res.hard.append(f"H5_game_level_legs_per_game:{g}={n}")
    res.verdict = "BLOCK" if res.hard else ("WARN" if res.soft else "PASS")
    return res


# --- shadow writer --------------------------------------------------------------------------------
SHADOW_SCHEMA = "cla458.booster_postmortem.leg.v1"


def shadow_rows(slate_date: str, legs: list[dict], built_at_utc: str) -> list[dict]:
    """One row per candidate leg. No outcome field: outcomes are joined later by the grader."""
    rows = []
    for l in legs:
        c = component(l)
        l2 = dict(l, c=c, ser=series(l["t"]))
        rows.append({
            "schema": SHADOW_SCHEMA, "slate_date": slate_date, "built_at_utc": built_at_utc,
            "ticker": l["t"], "side": l["sd"], "sport": l["sp"], "series": l2["ser"],
            "game": game_key(l["t"]), "component": c, "ask": l.get("a"), "bid": l.get("b"),
            "p_leg": None if l.get("a") is None or l.get("b") is None else round((l["a"] + l["b"]) / 2, 4),
            "tail_no_band": c in ("C1_total_no", "C1_tt_no") and TAIL_NO_BAND[0] <= (l.get("a") or 0) <= TAIL_NO_BAND[1],
            "flags": [k for k in ("prot", "ncaab", "std", "spread", "rush", "n98") if VETO[k](l2)],
        })
    return rows


if __name__ == "__main__":
    tks = load_tickets(TK458)
    for name, keys in RULESETS.items():
        print(name, json.dumps(replay(tks, keys)))
    sys.exit(0)
