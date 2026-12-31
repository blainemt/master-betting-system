#!/usr/bin/env python3
"""CLA-971 shadow prototype: cla971.rule_wf_shadow.v2 (additions to cla944.rule_wf_shadow.v1).

SHADOW ONLY and UNEXECUTED (python3 needs approval in the worker runner; run `--selftest` before use).
Reads a ticket's legs, writes one dict. It never places, quotes or blocks anything and imports
nothing from production code.

Adds to the CLA-944 row:
  ret_hat          fill multiple x product of leg mids (expected payout per $1 if each leg hits at its mid)
  toll_leg_pct     -100 ln(ret_hat) / n, split into spread_leg_pct and maker_leg_pct
  survive_hat_pair product of mids with a same-team pair term for NHL NO points legs (S971-1, shadow)
  labels           RET_UNDER_HALF, NHL_SAME_TEAM_STACK, NHL_TEAM_CAP_EXCEEDED, UNDER_TARGET_10, AUDIT_UNVERIFIED
"""
import json
import math
import sys

RHO_NHL_SAME_TEAM = 0.156   # frozen 2026-12-30 (1,085 legs, 15 dates, SE 0.036); do not refit in place
FEE = 0.07                  # inferred from fills (CLA-884), not checked against Kalshi terms


def price_from_mult(fm):
    """Combo price p solving fm = 1 / (p * (1 + FEE * (1 - p)))."""
    return (1.07 - math.sqrt(1.07 ** 2 - 4 * FEE / fm)) / (2 * FEE)


def shadow_row(legs, stake=None, payout=None, target=None, audit=None, fill_mult_hat=None):
    """legs: dicts with ask, bid (may be None), game, team (may be None), nhl_no_points (bool)."""
    n = len(legs)
    ask_prod = math.prod(l["ask"] for l in legs)
    all_bid = all(l.get("bid") for l in legs)
    mids = [(l["ask"] + l["bid"]) / 2 for l in legs] if all_bid else None
    mid_prod = math.prod(mids) if mids else None
    fm = (payout / stake) if stake and payout else fill_mult_hat
    row = {"schema": "cla971.rule_wf_shadow.v2", "n": n, "G": len({l["game"] for l in legs}),
           "posted": 1 / ask_prod, "ask_prod": ask_prod, "mid_prod": mid_prod,
           "target_multiple": target, "audit_verdict": audit, "labels": []}
    if fm:
        row["eff"] = fm * ask_prod
        row["maker_leg_pct"] = -100 * math.log(row["eff"]) / n
    if fm and mid_prod:
        row["ret_hat"] = fm * mid_prod
        row["toll_leg_pct"] = -100 * math.log(row["ret_hat"]) / n
        row["spread_leg_pct"] = -100 * math.log(mid_prod / ask_prod) / n
        if row["ret_hat"] < 0.50:
            row["labels"].append("RET_UNDER_HALF")
    teams = {}
    for l in legs:
        if l.get("nhl_no_points") and l.get("team") and l.get("bid"):
            m = (l["ask"] + l["bid"]) / 2
            teams.setdefault((l["game"], l["team"]), []).append(math.sqrt((1 - m) / m))
    pair_sum = sum((sum(t) ** 2 - sum(x * x for x in t)) / 2 for t in teams.values())
    row["nhl_same_team_pairs"] = sum(len(t) * (len(t) - 1) // 2 for t in teams.values())
    row["rho_used"] = RHO_NHL_SAME_TEAM
    if mid_prod and pair_sum > 0:
        row["survive_hat_pair"] = min(min(mids), mid_prod * (1 + RHO_NHL_SAME_TEAM * pair_sum))
        row["labels"].append("NHL_SAME_TEAM_STACK")
    if any(len(t) >= 3 for t in teams.values()):
        row["labels"].append("NHL_TEAM_CAP_EXCEEDED")
    if fm and target:
        row["under_target"] = fm / target
        if row["under_target"] < 0.10:
            row["labels"].append("UNDER_TARGET_10")
    if audit in (None, "UNVERIFIED"):
        row["labels"].append("AUDIT_UNVERIFIED")
    return row


def _self_test():
    # Dec 30 fill D30_AM_500X: four legs, one per game (jq values: eff 1.013, ret_hat 0.932)
    legs = [{"ask": 0.91, "bid": 0.88, "game": "a"}, {"ask": 0.91, "bid": 0.87, "game": "b"},
            {"ask": 0.90, "bid": 0.86, "game": "c"}, {"ask": 0.93, "bid": 0.89, "game": "d"}]
    r = shadow_row(legs, stake=2.4985, payout=3.65, target=500, audit="UNVERIFIED")
    assert abs(r["eff"] - 1.013) < 0.002 and abs(r["ret_hat"] - 0.932) < 0.002
    assert "UNDER_TARGET_10" in r["labels"] and "AUDIT_UNVERIFIED" in r["labels"]
    assert "RET_UNDER_HALF" not in r["labels"] and r["nhl_same_team_pairs"] == 0
    # two NHL teammates at a 0.90 mid: lift = 1 + 0.156 * (0.1 / 0.9)
    nhl = [{"ask": 0.91, "bid": 0.89, "game": "g", "team": "BUF", "nhl_no_points": True},
           {"ask": 0.91, "bid": 0.89, "game": "g", "team": "BUF", "nhl_no_points": True}]
    r = shadow_row(nhl, audit="PASS")
    assert abs(r["survive_hat_pair"] / r["mid_prod"] - (1 + 0.156 / 9)) < 1e-9
    assert r["labels"] == ["NHL_SAME_TEAM_STACK"]
    # opposite teams: no pair term
    opp = [dict(nhl[0]), dict(nhl[0], team="CGY")]
    assert "survive_hat_pair" not in shadow_row(opp, audit="PASS")
    # fee round trip
    assert abs(price_from_mult(1 / (0.5 * 1.035)) - 0.5) < 1e-9
    return "selftest ok"


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        print(_self_test())
    else:
        t = json.load(sys.stdin)
        print(json.dumps(shadow_row(t["legs"], t.get("stake"), t.get("payout"), t.get("target"),
                                    t.get("audit"), t.get("fill_mult_hat"))))
