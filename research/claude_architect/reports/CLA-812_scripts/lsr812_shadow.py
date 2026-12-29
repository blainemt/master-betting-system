#!/usr/bin/env python3
"""CLA-812 leg-selection shadow scorer `lsr812_v1` (research only; never gates).

Fixes the six defects found in CLA-788's unexecuted lsr788_shadow.py
(see report section 6) and adds the CLA-812 rules:

  R1  p_use = min(mid_now, best_p_now) when a model/sharp p exists, else mid_now.
      No build weight, no class offset, no width haircut (T2: haircut loses).
  R2  Booster (team-level NO tail) re-read: p_model_now = Phi(cushion / sigma),
      sigma keyed by (sport, family). Trigger SWAP on p_use < floor.
  R3  Swap target must be FARTHER from the current line than the current strike
      (a safer rung). If not, fall back to another game's booster. Never tighter.
  R4  NFL game/team total boosters: plain sigma, but k >= 2.0 and the shadow tag
      WARN_NFL_TOTAL_FAT_TAIL. T1 shows Normal overstates NFL total tails by
      0.6-0.7 pp at 93%+, yet a multiplier fitted on the first half (x1.08)
      LOSES on the second half (T4), so NFL_TOTAL_SIGMA_MULT stays 1.0.
  R5  *PROT YES player floors: ask >= 0.96, width < 5c, p_use >= floor.
  R6  Vetoes: NCAAB, unprotected YES player prop, player NO ceiling, width >= 5c,
      lead < 10 min, lead > 12 h (HOLD, re-read later), missing model/sharp p (WARN).
  R7  Caps: <= 3 legs per game, <= 1 booster per game, 1 leg per player per ticket,
      a leg in <= 2 tickets per wave (placer rule).
"""
import json
import math
import sys

FLOOR = 0.90
PROT_MIN_ASK = 0.96
MAX_WIDTH_C = 4
K_BOOSTER = 1.5
NFL_TOTAL_SIGMA_MULT = 1.0   # T4: fitted 1.08 fails walk-forward; do not raise without a forward test
NFL_TOTAL_MIN_K = 2.0
MIN_PRIOR_GAMES = 40
GAME_CAP = 3
BOOSTER_CAP_PER_GAME = 1


def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


class WalkForwardSigma:
    """Expanding-window close-residual SD keyed by (sport, family); prior dates only."""

    def __init__(self):
        self.n, self.ss = {}, {}

    def update(self, sport, family, residual):
        k = (sport, family)
        self.n[k] = self.n.get(k, 0) + 1
        self.ss[k] = self.ss.get(k, 0.0) + residual * residual

    def sigma(self, sport, family):
        k = (sport, family)
        if self.n.get(k, 0) < MIN_PRIOR_GAMES:
            return None
        s = math.sqrt(self.ss[k] / self.n[k])
        if sport == "NFL" and family == "total":
            s *= NFL_TOTAL_SIGMA_MULT
        return s


def cushion(strike, line_now, upper_tail):
    """Signed distance from the expected value to the strike, in points.

    upper_tail=True: NO on 'over strike' (total over, or team wins by over strike).
    For margins, line_now is the expected margin of the team named in the
    market (= minus that team's spread).
    """
    return (strike - line_now) if upper_tail else (line_now - strike)


def farther_strike(line_now, sigma, upper_tail, k=K_BOOSTER):
    if upper_tail:
        return math.floor(line_now + k * sigma) + 0.5
    return math.ceil(line_now - k * sigma) - 0.5


def is_booster(leg):
    return leg.get("side") == "no" and leg.get("family") in ("total", "margin")


def score_leg(leg, sig, floor=FLOOR):
    a, b = leg["ask_now"], leg["bid_now"]
    mid = (a + b) / 2.0
    width_c = round(100 * (a - b))
    bp = leg.get("best_p_now")
    p_use = min(mid, bp) if bp is not None else mid
    row = {"schema": "cla812.lsr.v1", "mode": "shadow", "promotes": False,
           "ticker": leg["ticker"], "side": leg["side"], "sport": leg["sport"],
           "leg_type": leg.get("leg_type"), "game_key": leg.get("game_key"),
           "ask_now": a, "bid_now": b, "width_c": width_c, "mid_now": round(mid, 4),
           "best_p_now": bp, "p_use": round(p_use, 4), "floor": floor,
           "verdict": "PASS", "swap_to": None, "tags": []}
    t = row["tags"]
    lead = leg.get("lead_min")
    if leg["sport"] == "NCAAB":
        t.append("BLOCK_NCAAB")
    if leg.get("leg_type") == "player_prop":
        if leg["side"] == "no":
            t.append("BLOCK_PLAYER_NO_CEILING")
        elif not leg.get("protected"):
            t.append("BLOCK_YES_PROP_NOT_PROT")
        elif a < PROT_MIN_ASK:
            t.append("BLOCK_PROT_ASK_LT_96")
    if width_c > MAX_WIDTH_C:
        t.append("BLOCK_WIDTH_GE_5C")
    if lead is not None and lead < 10:
        t.append("BLOCK_LEAD_LT_10M")
    if lead is not None and lead > 720:
        t.append("HOLD_LEAD_GT_12H")
    if bp is None:
        t.append("WARN_NO_MODEL_OR_SHARP_P")
    if a > 0 and p_use > 0 and math.log(a / p_use) > 0.025:
        t.append("WARN_ASK_ABOVE_P_USE_2_5PCT")   # R8: multiplier inefficiency (CLA-725 anchor gate)
    if is_booster(leg) and leg.get("line_now") is not None:
        s = sig.sigma(leg["sport"], leg["family"])
        if s is None:
            t.append("SIGMA_WARMUP")
        else:
            up = leg["upper_tail"]
            c = cushion(leg["strike"], leg["line_now"], up)
            p_model = phi(c / s)
            row.update({"sigma_wf": round(s, 3), "cushion_now_sigma": round(c / s, 3),
                        "p_model_now": round(p_model, 4)})
            if leg["sport"] == "NFL" and leg["family"] == "total" and c / s < NFL_TOTAL_MIN_K:
                t.append("WARN_NFL_TOTAL_FAT_TAIL")
            p_use = min(p_use, p_model)
            row["p_use"] = round(p_use, 4)
            if p_use < floor:
                far = farther_strike(leg["line_now"], s, up)
                safer = (far > leg["strike"]) if up else (far < leg["strike"])
                if safer:
                    row["swap_to"] = {"same_game_strike": far, "needs_caps_ok": True,
                                      "fallback": "other_game_booster"}
                else:
                    row["swap_to"] = {"same_game_strike": None, "fallback": "other_game_booster",
                                      "why": "same-k strike is not farther than the current strike"}
                t.append("BOOSTER_REREAD_BELOW_FLOOR")
    if row["p_use"] < floor and "BOOSTER_REREAD_BELOW_FLOOR" not in t:
        t.append("BLOCK_P_USE_LT_FLOOR")
        if leg.get("leg_type") == "player_prop":
            row["swap_to"] = {"prefer": ["different_player", "different_game"],
                              "never": "tighter_rung_same_player"}
    if any(x.startswith("BLOCK") for x in t):
        row["verdict"] = "BLOCK"
    elif "BOOSTER_REREAD_BELOW_FLOOR" in t:
        row["verdict"] = "SWAP"
    elif "HOLD_LEAD_GT_12H" in t:
        row["verdict"] = "HOLD"
    return row


def apply_caps(rows, legs):
    """Ticket-level caps on PASS rows, safest p_use first. Mutates rows."""
    per_game, boost_game, players = {}, {}, set()
    order = sorted(range(len(rows)), key=lambda i: -rows[i]["p_use"])
    for i in order:
        r, leg = rows[i], legs[i]
        if r["verdict"] != "PASS":
            continue
        g = leg.get("game_key")
        pl = leg.get("player")
        if per_game.get(g, 0) >= GAME_CAP:
            r["verdict"] = "CAP"
            r["tags"].append("CAP_GAME")
            continue
        if is_booster(leg) and boost_game.get(g, 0) >= BOOSTER_CAP_PER_GAME:
            r["verdict"] = "CAP"
            r["tags"].append("CAP_BOOSTER_PER_GAME")
            continue
        if pl and pl in players:
            r["verdict"] = "CAP"
            r["tags"].append("CAP_PLAYER_SWITCH_PLAYER_NOT_RUNG")
            continue
        per_game[g] = per_game.get(g, 0) + 1
        if is_booster(leg):
            boost_game[g] = boost_game.get(g, 0) + 1
        if pl:
            players.add(pl)
    return rows


def rung_feasibility(rows, target_mult):
    """Legs needed to reach a posted multiple from PASS legs, safest first."""
    asks = sorted((r["ask_now"] for r in rows if r["verdict"] == "PASS"), reverse=True)
    m, n, p = 1.0, 0, 1.0
    for a, r in zip(asks, sorted((r for r in rows if r["verdict"] == "PASS"), key=lambda r: -r["ask_now"])):
        if m >= target_mult:
            break
        m /= a
        p *= r["p_use"]
        n += 1
    return {"target": target_mult, "reached": m >= target_mult, "legs": n,
            "posted_mult": round(m, 2), "joint_p_use": p}


def main(path):
    doc = json.load(open(path))
    sig = WalkForwardSigma()
    for g in doc.get("sigma_history", []):
        sig.update(g["sport"], g["family"], g["residual"])
    legs = doc["legs"]
    rows = apply_caps([score_leg(l, sig) for l in legs], legs)
    for r in rows:
        print(json.dumps(r))


if __name__ == "__main__":
    main(sys.argv[1])
