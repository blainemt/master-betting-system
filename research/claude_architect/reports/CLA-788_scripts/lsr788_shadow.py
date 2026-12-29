#!/usr/bin/env python3
"""CLA-788 shadow scorer (UNEXECUTED prototype; research only).

Layers on CLA-754 lsr754_v1 and CLA-725 lsr725_v1. It never places orders,
sends RFQs or edits live code. It reads a pool-like list of legs plus a
re-read quote, and writes one `cla788.wf_reread.v1` JSON line per leg.

Rules (from the CLA-788 report, section 4):
  X1'  p_use = mid_now (no build-mid weight, no per-class offset)
  X2'  booster trigger = p_now < FLOOR, where p_now = Phi(signed cushion_now
       / sigma_wf). Not "total moved >= 1.5 pts". Swap = farther strike on the
       same game if caps allow (a safer rung), else another game's booster.
  X9   NHL player NO ceilings: research only (standing order bans NO ceiling
       traps on live tickets); log the floor-loss rate.
"""
import json
import math
import sys

FLOOR = 0.90
K_BOOSTER = 1.5
MIN_PRIOR_GAMES = 40


def phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


class WalkForwardSigma:
    """Expanding-window close-residual SD per sport, prior dates only."""

    def __init__(self):
        self.n, self.ss = {}, {}

    def sigma(self, sport):
        n = self.n.get(sport, 0)
        if n < MIN_PRIOR_GAMES:
            return None
        return math.sqrt(self.ss[sport] / n)

    def update(self, sport, residual):
        # Call only after the game's date is fully scored (no same-day leakage).
        self.n[sport] = self.n.get(sport, 0) + 1
        self.ss[sport] = self.ss.get(sport, 0.0) + residual * residual


def booster_p(strike, line_now, sigma, over_no=True):
    """P(NO wins) for an Over-NO (over_no) or Under-NO booster."""
    cushion = (strike - line_now) if over_no else (line_now - strike)
    return phi(cushion / sigma), cushion / sigma


def score_leg(leg, sig):
    mid_now = (leg["ask_now"] + leg["bid_now"]) / 2.0
    row = {
        "schema": "cla788.wf_reread.v1", "mode": "shadow", "promotes": False,
        "ticker": leg["ticker"], "side": leg["side"], "sport": leg["sport"],
        "leg_type": leg["leg_type"], "mid_build": leg.get("mid_build"),
        "mid_now": round(mid_now, 4), "p_use": round(mid_now, 4),
        "verdict": "KEEP", "swap_to": None, "tags": [],
    }
    if leg["leg_type"] in ("tail_total_no", "tail_margin_no"):
        s = sig.sigma(leg["sport"])
        if s is None:
            row["tags"].append("SIGMA_WARMUP")
        else:
            p_now, c_now = booster_p(leg["strike"], leg["line_now"], s, leg["over_no"])
            p_b, c_b = booster_p(leg["strike"], leg["line_build"], s, leg["over_no"])
            row.update({"sigma_wf": round(s, 3), "cushion_build_sigma": round(c_b, 3),
                        "cushion_now_sigma": round(c_now, 3), "p_model_build": round(p_b, 4),
                        "p_model_now": round(p_now, 4)})
            # p_use is the lower of the market mid and the line-model probability
            row["p_use"] = round(min(mid_now, p_now), 4)
            if row["p_use"] < FLOOR:
                row["verdict"] = "SWAP"
                far = leg["line_now"] + K_BOOSTER * s if leg["over_no"] else leg["line_now"] - K_BOOSTER * s
                far = math.floor(far) + 0.5 if leg["over_no"] else math.ceil(far) - 0.5
                row["swap_to"] = {"same_game_strike": far, "fallback": "other_game_booster"}
                row["tags"].append("BOOSTER_REREAD_BELOW_FLOOR")
    elif row["p_use"] < FLOOR:
        row["verdict"] = "SWAP"
        row["swap_to"] = {"prefer": ["different_player", "different_game"], "never": "tighter_rung_same_player"}
        row["tags"].append("REREAD_BELOW_FLOOR")
    if leg["sport"] == "NHL" and leg["side"] == "no" and leg["leg_type"] == "player_prop":
        row["tags"].append("NHL_NO_CEILING_RESEARCH_ONLY")
    if leg["sport"] == "NCAAB":
        row["verdict"] = "BLOCK"
        row["tags"].append("NCAAB_EXCLUDED")
    return row


def main(path):
    sig = WalkForwardSigma()
    for game in json.load(open(path)).get("sigma_history", []):
        sig.update(game["sport"], game["residual"])
    for leg in json.load(open(path))["legs"]:
        print(json.dumps(score_leg(leg, sig)))


if __name__ == "__main__":
    main(sys.argv[1])
