"""CLA-425 foul-trouble post-mortem tagger, pre-bet shadow row and ticket lint.

NEVER EXECUTED: python3 was refused in the runner that wrote it. The executed
reference is the inline jq in README.md (E1, A3, A4, A8). Before any use, run it
on R/CLA-425_scripts/p425.jsonl and check that the tag counts match
a8_miss_tags.json and the flag cells match a3_flags_placed.jsonl.

Research only. Nothing here changes a probability, drops a leg, or touches
Protected Picks / *PROT. Consumers must treat every field as log-only.
"""
from __future__ import annotations

import json
import sys
from typing import Iterable

SCHEMA_PM = "cla425.nba09.pm.v1"
SCHEMA_PRE = "cla425.nba09.prebet.v1"

# Frozen CLA-236 cuts (section 2.3 of that report). Do not tune.
FT_HI = 0.15
FT_LO = 0.08
PFT_HI = 0.17
P5_HI = 0.12
PF36_HI = 3.5
MIN_GAMES = 8
MIN_SHORT_RATIO = 0.8


def leg_class(leg: dict) -> str:
    if leg.get("prot") and leg.get("side") == "yes":
        return "PYES"
    return "SYES" if leg.get("side") == "yes" else "SNO"


def foul_state(ev: dict | None) -> bool:
    """Any realised foul-trouble state: 2+ in Q1 or 3+ by half (f), 4+ through Q3, 5+."""
    if not ev:
        return False
    return bool(ev.get("f") or ev.get("q3") or ev.get("p5"))


def minutes_short(row: dict) -> bool:
    b10, mins = row.get("b10"), row.get("min")
    return b10 is not None and mins is not None and mins < MIN_SHORT_RATIO * b10


def miss_tag(row: dict) -> str:
    """Post-mortem tag; same precedence as README A8. Apply to settled legs only."""
    if row.get("m") is not True:
        return "UNMATCHED"
    fs, ms = foul_state(row.get("ev")), minutes_short(row)
    if fs and ms:
        return "FOUL_BENCH"
    if (row.get("ev") or {}).get("fo"):
        return "FOUL_OUT_NO_SHORT"
    if fs:
        return "FOUL_NO_LOSS"
    if ms:
        return "MIN_SHORT_NO_FOUL"
    return "OTHER"


def foul_direction(row: dict) -> str | None:
    """Which way a realised foul state pushed the leg. NO ceilings benefit."""
    if not foul_state(row.get("ev")):
        return None
    return "against_leg" if row.get("side") == "yes" else "for_leg"


def prebet_flags(a: dict, pos: str | None, prot: bool, side: str) -> list[str]:
    """Log-only flags from strictly-earlier features (CLA-236 stage B `a`)."""
    n = a.get("n") or 0
    out: list[str] = []
    if n < MIN_GAMES:
        return ["THIN_SAMPLE"]
    ftr, pft = a.get("ftr"), a.get("pft")
    if ftr is not None and ftr >= FT_HI:
        out.append("FT_HI")
        if pos == "C":
            out.append("BIG_FT_HI")
    if ftr is not None and ftr < FT_LO:
        out.append("FT_LO")
    if pft is not None and pft >= PFT_HI:
        out.append("PFT17")
    if (a.get("p5r") or 0) >= P5_HI:
        out.append("P5_HI")
    if (a.get("pf36") or 0) >= PF36_HI:
        out.append("PF36_HI")
    # Watch fields named in the report (section 7). Neither has a selection effect.
    if prot and side == "yes" and ftr is not None and ftr < FT_LO:
        out.append("PROT_FT_LO_WATCH")
    if side == "yes" and (a.get("p5r") or 0) >= P5_HI:
        out.append("LATE_FOUL_LIMIT_WATCH")
    return out


def prebet_row(leg: dict, asof: dict | None, slate: str, generated_at: str) -> dict:
    a = (asof or {}).get("a") or {}
    flags = prebet_flags(a, (asof or {}).get("pos"), bool(leg.get("prot")), leg.get("side", "yes"))
    return {
        "schema": SCHEMA_PRE,
        "slate": slate,
        "generated_at": generated_at,
        "ticker": leg.get("ticker") or leg.get("tkr"),
        "side": leg.get("side"),
        "leg_class": leg_class(leg),
        "ask": leg.get("ask"),
        "player_id": (asof or {}).get("id"),
        "games_asof": a.get("n"),
        "ftr": a.get("ftr"),
        "p_ft_tonight": a.get("pft"),
        "p5_rate": a.get("p5r"),
        "flags": flags,
        "prob_adjustment": 0.0,
        "consumer": {"parlay_builder": "ignore", "dabble_builder": "ignore", "prebet_audit": "log_only"},
    }


def pm_row(row: dict) -> dict:
    return {
        "schema": SCHEMA_PM,
        "slate": row.get("dt"),
        "ticker": row.get("tkr"),
        "side": row.get("side"),
        "leg_class": leg_class(row),
        "ask": row.get("ask"),
        "hit": row.get("y"),
        "tickets_carrying": row.get("ntk"),
        "sole_miss_tickets": row.get("sole"),
        "matched": row.get("m") is True,
        "pf_by_period": row.get("q"),
        "ev": row.get("ev"),
        "min": row.get("min"),
        "min10": row.get("b10"),
        "foul_direction": foul_direction(row),
        "pm_tag": miss_tag(row),
        # The production tag rule (box fouls >= 5, any side) is kept beside the
        # new one for comparison only.
        "legacy_foul_trouble": (row.get("pf") or 0) >= 5,
    }


def ticket_lint(ticket_legs: Iterable[dict]) -> dict:
    """Per-ticket count of foul flags. Informational only; never blocks."""
    legs = list(ticket_legs)
    yes = [l for l in legs if l.get("side") == "yes"]
    return {
        "n_legs": len(legs),
        "yes_legs": len(yes),
        "yes_ft_hi": sum(1 for l in yes if "FT_HI" in l.get("flags", [])),
        "prot_ft_lo_watch": sum(1 for l in legs if "PROT_FT_LO_WATCH" in l.get("flags", [])),
        "action": "none",
    }


def main(path: str) -> None:
    counts: dict[str, dict[str, int]] = {}
    with open(path) as fh:
        for line in fh:
            row = json.loads(line)
            if not row.get("m") or row.get("min") is None:
                continue
            c, t = leg_class(row), miss_tag(row)
            key = "miss" if row.get("y") == 0 else "hit"
            counts.setdefault(f"{c}:{key}", {}).setdefault(t, 0)
            counts[f"{c}:{key}"][t] += 1
    print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "p425.jsonl")
