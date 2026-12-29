#!/usr/bin/env python3
"""CLA-347 pace rules: Python port of stage_r_pace_rules.jq.

STATUS: NEVER EXECUTED. Python is refused in the headless worker that wrote this file.
The jq stage ran inline and produced shadow_cla347_pace_rules_2026-12-27.jsonl; run
`python3 cla347_pace_rules.py --selftest` in a normal shell to compare this port with it.

Shadow only: every row carries prob_adjustment 0. Nothing here places a bet, sends an RFQ,
opens a database or changes a builder decision. Stakes are dollars.

Inputs (JSONL):
  - CLA-253 `cla253.poss.v1` rows with row == "game_side" (two per game, built before tip)
  - ticket rows: {"src": "ticket", "ticket_id", "venue": "kalshi"|"dabble", "rung", "stake",
                  "protected_picks": bool, "legs": [{"sport", "game_id", "kind", "side",
                  "prot", "player", "stat", "line"}]}
    kind is one of player_floor, player_ceiling, total_yes_over, total_no_over, spread, moneyline.
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
# Frozen as-of cuts (games before 2026-12-25, 107 games). Re-estimate weekly from earlier slates only.
PACE_SLOW_MAX = 98.50      # expected possessions per team, lower third
PACE_FAST_MIN = 100.50     # upper third
MISMATCH_MIN = 0.3433      # |team expected possession length - game expected length|, seconds, upper third
MATCHED_MAX = 0.1697
CLOSE_SPREAD = 4.0         # |closing spread| under 4 points
GAME_LEG_CAP = {"kalshi": 2, "dabble": 3}
WAVE_GAME_SHARE_CAP = 0.25
WAVE_MIN_TICKETS = 8
SEV_ORDER = ("BLOCK", "WARN")


def jq_round(x, places):
    """jq `round` rounds half away from zero; Python round() is half-to-even."""
    m = 10 ** places
    v = x * m
    return (math.floor(v + 0.5) if v >= 0 else -math.floor(-v + 0.5)) / m


def game_rows(rows):
    by_game = defaultdict(list)
    for r in rows:
        if r.get("row") == "game_side":
            by_game[r["game_id"]].append(r)
    out = []
    for gid in sorted(by_game):
        sides = sorted(by_game[gid], key=lambda r: r["home_away"])  # away, home
        a = sides[0]
        pe = a["matchup"]["poss_exp"]
        mm = abs(a["matchup"]["apl_exp"] - a["matchup"]["apl_g"])
        spread = a["market"].get("spread")
        sp = abs(spread) if spread is not None else 99
        flags = []
        if mm >= MISMATCH_MIN:
            flags.append("L1_MISMATCH_YES_FLOOR")
        if sp < CLOSE_SPREAD:
            flags.append("L2_CLOSE_SPREAD_YES_OVER_FLOOR")
        out.append({
            "schema": "cla347.pace_rules.v1", "row": "game", "sport": a["sport"], "slate": a["slate"],
            "game_id": gid, "away": sides[0]["team"], "home": sides[1]["team"], "tip_utc": a["tip_utc"],
            "source_status": "OK" if all(s["status"] == "OK" for s in sides) else "STALE",
            "total": a["market"].get("total"), "spread": spread,
            "poss_exp": jq_round(pe, 2),
            "pace_cell": "SLOW" if pe <= PACE_SLOW_MAX else "FAST" if pe >= PACE_FAST_MIN else "MID",
            "mismatch_sec": jq_round(mm, 3),
            "mismatch_cell": "MISMATCH" if mm >= MISMATCH_MIN else "MATCHED" if mm <= MATCHED_MAX else "MID",
            "close_spread": sp < CLOSE_SPREAD,
            "prob_adjustment": 0, "builder_action": "none", "shadow_only": True, "log_flags": flags,
        })
    return out


def lint_ticket(t, gm):
    legs = t["legs"]
    venue = t["venue"]
    f = []
    for i, l in enumerate(legs):
        g = gm.get(l["game_id"])
        is_player = l["kind"].startswith("player")
        if l["sport"] not in CORE:
            f.append({"code": "SPORT_OUT_OF_SCOPE", "sev": "BLOCK", "leg_idx": i})
        if venue == "kalshi" and l["sport"] == "NCAAB":
            f.append({"code": "NCAAB_NOT_ON_LIVE_TICKETS", "sev": "BLOCK", "leg_idx": i})
        if venue == "kalshi" and l["side"] == "yes" and is_player and l.get("prot") is not True:
            f.append({"code": "YES_PROP_NOT_PROT", "sev": "BLOCK", "leg_idx": i})
        if venue == "kalshi" and l["side"] == "no" and is_player:
            f.append({"code": "PLAYER_NO_CEILING", "sev": "BLOCK", "leg_idx": i})
        if g is not None and l["kind"] == "player_floor" and g["mismatch_cell"] == "MISMATCH":
            f.append({"code": "L1_MISMATCH_YES_FLOOR", "sev": "INFO", "leg_idx": i, "game_id": l["game_id"]})
        if g is not None and l["kind"] == "total_yes_over" and g["close_spread"]:
            f.append({"code": "L2_CLOSE_SPREAD_YES_OVER_FLOOR", "sev": "INFO", "leg_idx": i, "game_id": l["game_id"]})
        if g is None and l["sport"] == "NBA":
            f.append({"code": "PACE_ROW_MISSING", "sev": "INFO", "leg_idx": i})
    if venue == "kalshi" and t.get("protected_picks") is not True:
        f.append({"code": "PROTECTED_PICKS_OFF", "sev": "BLOCK"})
    if venue == "dabble" and len(legs) != 16:
        f.append({"code": "DABBLE_NOT_16_LEGS", "sev": "BLOCK", "n": len(legs)})
    by_game = defaultdict(list)
    for l in legs:
        by_game[l["game_id"]].append(l)
    for gid in sorted(by_game):
        if len(by_game[gid]) > GAME_LEG_CAP[venue]:
            f.append({"code": "GAME_LEG_CAP", "sev": "WARN", "game_id": gid, "n": len(by_game[gid])})
    by_player = defaultdict(int)
    for l in legs:
        if l.get("player") is not None:
            by_player[l["sport"] + "|" + l["player"]] += 1
    for key in sorted(by_player):
        if by_player[key] > 1:
            f.append({"code": "PLAYER_REPEATED", "sev": "BLOCK", "player": key.split("|", 1)[1]})
    for gid in sorted(by_game):
        ls = by_game[gid]
        if len(ls) > 1 and any(l["kind"].startswith("total") for l in ls):
            f.append({"code": "TAIL_TOTAL_SHARES_GAME", "sev": "WARN", "game_id": gid})
    sevs = {x["sev"] for x in f}
    verdict = next((s for s in SEV_ORDER if s in sevs), "PASS")
    mix = defaultdict(int)
    for l in legs:
        mix[(gm.get(l["game_id"]) or {}).get("pace_cell") or "NA"] += 1
    return {"schema": "cla347.ticketlint.v1", "row": "ticket", "ticket_id": t["ticket_id"], "venue": venue,
            "rung": t.get("rung"), "stake_dollars": t["stake"], "n_legs": len(legs),
            "pace_mix": dict(sorted(mix.items())), "verdict": verdict, "findings": f,
            "prob_adjustment": 0, "shadow_only": True}


def wave_row(tickets):
    kt = [t for t in tickets if t["venue"] == "kalshi"]
    wave = sum(t["stake"] for t in kt)
    dollars = defaultdict(float)
    for t in kt:
        for gid in {l["game_id"] for l in t["legs"]}:
            dollars[gid] += t["stake"]
    per_game = [{"game_id": g, "dollars": dollars[g], "share": jq_round(dollars[g] / wave, 3)} for g in sorted(dollars)]
    over = [p["game_id"] for p in per_game if p["share"] > WAVE_GAME_SHARE_CAP]
    verdict = "NOT_EVALUATED_UNDER_8_TICKETS" if len(kt) < WAVE_MIN_TICKETS else "WARN" if over else "PASS"
    return {"schema": "cla347.wave.v1", "row": "wave", "venue": "kalshi", "n_tickets": len(kt),
            "wave_dollars": wave, "cap_share": WAVE_GAME_SHARE_CAP, "per_game": per_game,
            "over_cap": over, "verdict": verdict}


def run(rows):
    games = game_rows(rows)
    gm = {g["game_id"]: g for g in games}
    tickets = [r for r in rows if r.get("src") == "ticket"]
    return games + [lint_ticket(t, gm) for t in tickets] + [wave_row(tickets)]


def load(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def selftest():
    rows = load(HERE.parent / "CLA-253_scripts" / "shadow_poss_nba_2026-12-27.jsonl") + load(HERE / "fixtures_tickets_2026-12-27.jsonl")
    got = run(rows)
    want = load(HERE / "shadow_cla347_pace_rules_2026-12-27.jsonl")
    bad = [(i, g, w) for i, (g, w) in enumerate(zip(got, want)) if g != w]
    print(f"rows got {len(got)} want {len(want)} mismatches {len(bad)}")
    for i, g, w in bad[:5]:
        print(i, json.dumps(g, sort_keys=True)[:300], "\n  !=", json.dumps(w, sort_keys=True)[:300])
    return 0 if not bad and len(got) == len(want) else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    for row in run([json.loads(line) for line in sys.stdin if line.strip()]):
        print(json.dumps(row, separators=(",", ":")))
