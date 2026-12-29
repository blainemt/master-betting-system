#!/usr/bin/env python3
"""CLA-549 shadow linter: cross-sport "practical rule" as a dependence-cluster rule.

Research/shadow only. Never imported by production code, never places orders,
never sends RFQs, never opens any SQLite database. NOT EXECUTED in the runner
that wrote it (python3 was refused); run `python3 cla549_cluster_rule.py --selftest`
before any use.

Input: a ticket candidate = list of legs, each a dict with
  ticker, side, sport, game, ask, mid (optional), leg_type (optional)
Output: one `cla549.cluster_rule.v1` row per ticket (see report section 7).
"""
from __future__ import annotations

import json
import math
import re
import sys

CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LINE_SERIES = re.compile(r"(TOTAL|SPREAD|WINMARGIN|GAME|ML|1H|1Q|F5|TEAMTOTAL)")
# Ticker third block for player props looks like TEAM + INITIAL + SURNAME + jersey digits.
PLAYER_BLOCK = re.compile(r"^[A-Z]{2,4}[A-Z]+[0-9]+$")

# Measured in CLA-549 (graded legs through Dec 26, test dates Nov 1 onward).
RHO = {
    # (sport, pair_type): residual correlation used for the joint-probability estimate
    ("nba", "same_player"): 0.115, ("nfl", "same_player"): 0.129, ("nhl", "same_player"): 0.067,
    ("nba", "line_cluster"): 0.156, ("nfl", "line_cluster"): 0.193, ("nhl", "line_cluster"): 0.112,
    ("ncaab", "line_cluster"): 0.208, ("ncaaf", "line_cluster"): 0.0,  # NCAAF measured -0.134 on 29 pairs: treat as unknown
}
PAD_ASK = 0.975        # legs asked 98c+ are "padding" (S549-3)
PROT_YES_MIN = 0.96    # standing finding: *PROT YES under 96c fails


def unit_key(leg: dict) -> tuple[str, str]:
    """Dependence unit: ('P', player block) for a player prop, ('L', game) for a game-line leg."""
    parts = leg["ticker"].split("-")
    series = parts[0]
    if len(parts) >= 3 and PLAYER_BLOCK.match(parts[2]) and not LINE_SERIES.search(series):
        return ("P", re.sub(r"[0-9]+$", "", parts[2]))
    return ("L", leg["game"])


def lint(legs: list[dict], protected_picks: bool = True) -> dict:
    flags: list[str] = []
    if not protected_picks:
        flags.append("PROTECTED_PICKS_OFF")
    units: dict[tuple, list[dict]] = {}
    for leg in legs:
        sp = leg.get("sport")
        if sp not in CORE:
            flags.append(f"OUT_OF_SCOPE_SPORT:{sp}")
        if sp == "ncaab":
            flags.append("NCAAB_LIVE_EXCLUDED")
        is_prop_yes = leg["side"] == "yes" and unit_key(leg)[0] == "P"
        if is_prop_yes and "PROT" not in leg["ticker"].split("-")[0]:
            flags.append("YES_PROP_NOT_PROT")
        if is_prop_yes and leg["ask"] < PROT_YES_MIN:
            flags.append("PROT_YES_UNDER_96C")
        if leg["ask"] >= PAD_ASK:
            flags.append("PAD_98C_PLUS")
        units.setdefault((sp,) + unit_key(leg), []).append(leg)

    n_clusters = len(units)
    stacked = {k: v for k, v in units.items() if len(v) >= 2}
    for (sp, kind, _), v in stacked.items():
        flags.append("SAME_PLAYER_STACK" if kind == "P" else "LINE_CLUSTER_STACK")

    # Joint-probability estimate: product of mids within clusters, lifted by pairwise rho.
    log_joint = 0.0
    for (sp, kind, _), v in units.items():
        ps = [x.get("mid") or x["ask"] for x in v]
        p_block = math.prod(ps)
        rho = RHO.get((sp, "same_player" if kind == "P" else "line_cluster"), 0.0)
        lift = 0.0
        for i in range(len(ps)):
            for j in range(i + 1, len(ps)):
                lift += rho * math.sqrt(ps[i] * (1 - ps[i]) * ps[j] * (1 - ps[j]))
        p_block = min(min(ps), p_block + lift)
        log_joint += math.log(p_block)
    ask_prod = math.prod(x["ask"] for x in legs)
    ln_ask = sum(math.log(x["ask"]) for x in legs)
    ln_mid = sum(math.log(x.get("mid") or x["ask"]) for x in legs)
    keep = ln_ask / ln_mid if ln_mid < 0 else None  # CLA-542 keep ratio ln(ask)/ln(mid)
    return {
        "schema": "cla549.cluster_rule.v1",
        "n_legs": len(legs),
        "n_clusters": n_clusters,
        "n_games": len({x["game"] for x in legs}),
        "n_stacked_clusters": len(stacked),
        "p_joint_est": round(math.exp(log_joint), 6),
        "ask_product": round(ask_prod, 6),
        "posted_mult_at_ask": round(1 / ask_prod, 4) if ask_prod > 0 else None,
        "keep_ratio": round(keep, 4) if keep else None,
        "exp_misses_at_mid": round(sum(1 - (x.get("mid") or x["ask"]) for x in legs), 3),
        "flags": sorted(set(flags)),
        "verdict": "BLOCK" if any(f.startswith(("PROTECTED_PICKS_OFF", "YES_PROP_NOT_PROT", "OUT_OF_SCOPE")) for f in flags)
        else ("WARN" if flags else "OK"),
        "live_effect": "none (shadow)",
    }


def _selftest() -> None:
    legs = [
        {"ticker": "KXNHLTOTAL-26DEC26PITCAR-10", "side": "no", "sport": "nhl", "game": "26DEC26PITCAR", "ask": 0.94, "mid": 0.935},
        {"ticker": "KXNHLSPREAD-26DEC26PITCAR-PIT3", "side": "no", "sport": "nhl", "game": "26DEC26PITCAR", "ask": 0.95, "mid": 0.945},
        {"ticker": "KXNBAPTSPROT-26DEC26DENLAL-DENNJOKIC15-20", "side": "yes", "sport": "nba", "game": "26DEC26DENLAL", "ask": 0.97, "mid": 0.965},
    ]
    out = lint(legs)
    assert out["n_clusters"] == 2, out
    assert "LINE_CLUSTER_STACK" in out["flags"], out
    assert out["verdict"] == "WARN", out
    assert out["p_joint_est"] > out["ask_product"] * 0.99
    bad = lint(legs[:1] + [{"ticker": "KXNBAPTS-26DEC26DENLAL-DENNJOKIC15-20", "side": "yes", "sport": "nba", "game": "26DEC26DENLAL", "ask": 0.97}])
    assert bad["verdict"] == "BLOCK", bad
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        for line in sys.stdin:
            if line.strip():
                print(json.dumps(lint(json.loads(line)["legs"])))
