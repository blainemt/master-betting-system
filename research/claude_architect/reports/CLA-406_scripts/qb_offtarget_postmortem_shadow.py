"""CLA-406 shadow prototype: QB off-target post-mortem and pre-bet lint.

NOT EXECUTED. Python was refused in the Claude Architect runner on 2026-12-27;
every number in the CLA-406 report comes from the jq programs in README.md.
Run the self-test at the bottom before trusting this file.

Research/shadow only. It never places orders, never sends RFQs, never writes
outside the directory given by --out, and reads no SQLite database.

Inputs (all JSON/JSONL, read-only):
  --pop      team-game rows with as-of features (schema of CLA-406_scripts/pop.jsonl)
  --weights  JSON {"w": [b0, b_inacc, b_def, b_itt, b_nohist, b_home]} fitted on
             seasons strictly before the forecast season (walk-forward)
  --ticket   candidate ticket JSON: {"ticket_id":..., "decision_ts":...,
             "legs": [{"ticker":..., "side":..., "ask":..., "game_id":..., "team":...,
                        "family":..., "player_key":...}]}
  --out      output JSONL path (shadow rows, one per NFL leg)
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict

OT_CPOE_CUT = -6.46        # bottom 20% of starter CPOE, 2020-2026 games with >= 15 attempts
OT_HI = 0.263              # top quintile of 2026 walk-forward P(off-target game)
OT_LO = 0.143              # bottom quintile
PROT_QB_MIN_ASK = 0.96     # existing standing rule; CLA-406 re-confirms it for QB floors
MAX_LEGS_PER_PLAYER = 1    # lint only (variance), not a hit-rate rule
MAX_YES_PER_PASSER = 2     # lint only (exposure), not a hit-rate rule
QB_LINKED = {"qb_pass", "recv", "td", "team_total", "side"}


def sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def features(row: dict) -> list[float]:
    """Exactly the six regressors used in the CLA-406 walk-forward fit."""
    inacc = row.get("inacc")
    dz = row.get("dz") or {}
    itt = row.get("itt")
    return [
        1.0,
        0.0 if inacc is None else float(inacc),          # as-of last-8 CPOE-based inaccuracy of expected starter
        0.0 if not dz else float(dz["m"]) / 5.0,          # opponent mean CPOE allowed, last 8 prior games
        ((22.0 if itt is None else float(itt)) - 22.0) / 4.0,  # implied team total from the close (use current line pre-close)
        1.0 if row.get("nh") == 1 else 0.0,               # no-history starter flag
        float(row.get("home") or 0),
    ]


def p_offtarget(row: dict, w: list[float]) -> float:
    x = features(row)
    return sigmoid(sum(a * b for a, b in zip(w, x)))


def risk_band(p: float) -> str:
    if p >= OT_HI:
        return "hi"
    if p < OT_LO:
        return "lo"
    return "mid"


def lint_ticket(ticket: dict, pop_index: dict, w: list[float]) -> list[dict]:
    legs = ticket["legs"]
    per_player = defaultdict(list)
    per_passer = defaultdict(list)
    for i, leg in enumerate(legs):
        if not str(leg.get("ticker", "")).startswith("KXNFL"):
            continue
        if leg.get("side") == "yes" and leg.get("player_key"):
            per_player[(leg["game_id"], leg["player_key"])].append(i)
        if leg.get("side") == "yes" and leg.get("family") in QB_LINKED and leg.get("team"):
            per_passer[(leg["game_id"], leg["team"])].append(i)

    rows = []
    for i, leg in enumerate(legs):
        if not str(leg.get("ticker", "")).startswith("KXNFL"):
            continue
        key = f'{leg.get("game_id")}|{leg.get("team")}'
        tg = pop_index.get(key)
        p = p_offtarget(tg, w) if tg else None
        reasons = []
        status = "PASS"
        is_prot = "PROT" in leg["ticker"].split("-")[0]
        if leg.get("family") == "qb_pass" and leg.get("side") == "yes" and is_prot:
            if leg.get("ask") is not None and leg["ask"] < PROT_QB_MIN_ASK:
                reasons.append("prot_qb_floor_under_96c")
                status = "BLOCK"   # restates the existing standing rule
        if leg.get("side") == "yes" and leg.get("player_key"):
            if len(per_player[(leg["game_id"], leg["player_key"])]) > MAX_LEGS_PER_PLAYER:
                reasons.append("same_player_multi_leg")
                status = "FLAG" if status == "PASS" else status
        if leg.get("side") == "yes" and leg.get("family") in QB_LINKED:
            if len(per_passer[(leg["game_id"], leg["team"])]) > MAX_YES_PER_PASSER:
                reasons.append("passer_cluster_over_2")
                status = "FLAG" if status == "PASS" else status
        rows.append({
            "schema_version": 1,
            "feature_set": "qb_offtarget_postmortem_v1",
            "mode": "shadow",
            "ticket_id": ticket.get("ticket_id"),
            "decision_ts": ticket.get("decision_ts"),
            "leg_index": i,
            "ticker": leg["ticker"],
            "side": leg.get("side"),
            "family": leg.get("family"),
            "game_id": leg.get("game_id"),
            "team": leg.get("team"),
            "ask": leg.get("ask"),
            "p_offtarget": p,
            "ot_band": None if p is None else risk_band(p),
            "passer_cluster_size": len(per_passer.get((leg.get("game_id"), leg.get("team")), [])),
            "same_player_legs": len(per_player.get((leg.get("game_id"), leg.get("player_key")), [])),
            "audit_status": status,
            "shadow_reasons": reasons,
            "p_shift": 0.0,          # no probability adjustment is promoted
            "action": "none",        # shadow: never removes or adds a leg
        })
    return rows


def _selftest() -> None:
    w = [-1.365, 0.111, -0.276, -0.331, -0.075, 0.074]   # 2026 fold weights from the report
    row = {"inacc": 0.0, "dz": {"m": 0.0}, "itt": 22.0, "nh": 0, "home": 0}
    assert abs(p_offtarget(row, w) - sigmoid(-1.365)) < 1e-12
    assert risk_band(0.30) == "hi" and risk_band(0.10) == "lo" and risk_band(0.20) == "mid"
    t = {"ticket_id": "T", "decision_ts": "2026-12-28T10:00:00-08:00", "legs": [
        {"ticker": "KXNFLPASSYDSPROT-26DEC21NEKC-KCPMAHOMES15-150", "side": "yes", "ask": 0.92,
         "game_id": "G", "team": "KC", "family": "qb_pass", "player_key": "KCPMAHOMES15"},
        {"ticker": "KXNFLPASSYDSPROT-26DEC21NEKC-KCPMAHOMES15-200", "side": "yes", "ask": 0.70,
         "game_id": "G", "team": "KC", "family": "qb_pass", "player_key": "KCPMAHOMES15"},
        {"ticker": "KXNFLRECYDSPROT-26DEC21NEKC-KCTKELCE87-25", "side": "yes", "ask": 0.97,
         "game_id": "G", "team": "KC", "family": "recv", "player_key": "KCTKELCE87"},
    ]}
    out = lint_ticket(t, {"G|KC": row}, w)
    assert out[0]["audit_status"] == "BLOCK" and "same_player_multi_leg" in out[0]["shadow_reasons"]
    assert "passer_cluster_over_2" in out[2]["shadow_reasons"] and out[2]["audit_status"] == "FLAG"
    assert all(r["action"] == "none" for r in out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pop")
    ap.add_argument("--weights")
    ap.add_argument("--ticket")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        _selftest()
        print("selftest ok")
        return
    with open(a.weights) as f:
        w = json.load(f)["w"]
    pop_index = {}
    with open(a.pop) as f:
        for line in f:
            r = json.loads(line)
            pop_index[f'{r["g"]}|{r["tm"]}'] = r
    with open(a.ticket) as f:
        ticket = json.load(f)
    with open(a.out, "a") as f:
        for row in lint_ticket(ticket, pop_index, w):
            f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
