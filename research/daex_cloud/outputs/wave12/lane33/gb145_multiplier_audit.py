"""Synthetic audit of GB-145 style combo-multiplier math across the core 6 (CLA-580).

Research only: never places bets, no network or database access, standard library only.
Every input below is SYNTHETIC and declared, not measured.
"""

import datetime as dt
import json
import math
import sys
from pathlib import Path

SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
LAST_DATE = dt.date(2026, 12, 26)
SYNTHETIC_DATE = "2026-12-26"
LADDERS = (100, 250, 500, 1000)
PROT = "*PROT"
DABBLE_LEGS = 16
FEE_RATE = 0.07      # assumed fee on profit; not a verified venue schedule
MARKUP = 0.01        # assumed quote above true hit probability, per leg
STAKE_USD = 5.0
CAP_USD = 25.0
MAX_PER_GAME = 3
PLAYERS_PER_GAME = 4

# Declared synthetic sport profiles: slate size, safe-rung probability range, and
# relative joint penalty per same-game leg pair. None of these are estimates.
PROFILES = {
    "NBA":   {"games": 8,  "p_high": 0.82, "p_low": 0.72, "penalty": 0.03},
    "NFL":   {"games": 14, "p_high": 0.80, "p_low": 0.70, "penalty": 0.05},
    "NHL":   {"games": 8,  "p_high": 0.80, "p_low": 0.68, "penalty": 0.04},
    "NCAAB": {"games": 40, "p_high": 0.82, "p_low": 0.70, "penalty": 0.03},
    "NCAAF": {"games": 30, "p_high": 0.81, "p_low": 0.69, "penalty": 0.05},
    "MLB":   {"games": 14, "p_high": 0.79, "p_low": 0.69, "penalty": 0.02},
}


class AuditError(ValueError):
    pass


# ---------------------------------------------------------------- math

def _prob(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value) or not 0 < value < 1:
        raise AuditError("%s must be strictly between 0 and 1: %r" % (name, value))
    return value


def _fee(rate):
    if not 0 <= rate < 1:
        raise AuditError("fee rate must be in [0, 1): %r" % (rate,))
    return rate


def gross_multiplier(quotes):
    if not quotes:
        raise AuditError("no legs")
    return 1.0 / math.prod(_prob(q, "quote") for q in quotes)


def net_return(gross, fee_rate=FEE_RATE):
    """Total returned per $1 staked on a win, with the fee charged on profit only."""
    if gross < 1:
        raise AuditError("gross multiplier below 1")
    return 1 + (gross - 1) * (1 - _fee(fee_rate))


def gross_needed_for_net(target_net, fee_rate=FEE_RATE):
    return 1 + (target_net - 1) / (1 - _fee(fee_rate))


def joint_independent(probs):
    if not probs:
        raise AuditError("no legs")
    return math.prod(_prob(p, "probability") for p in probs)


def same_game_pairs(game_ids):
    counts = {}
    for game in game_ids:
        counts[game] = counts.get(game, 0) + 1
    return sum(n * (n - 1) // 2 for n in counts.values())


def joint_penalised(probs, game_ids, penalty):
    """Declared penalty: independence product x (1 - penalty) ** same-game pairs."""
    if not 0 <= penalty < 1:
        raise AuditError("penalty must be in [0, 1)")
    if len(probs) != len(game_ids):
        raise AuditError("probs and game_ids differ in length")
    return joint_independent(probs) * (1 - penalty) ** same_game_pairs(game_ids)


def expected_value(joint_p, gross, fee_rate=FEE_RATE):
    """Expected profit per $1 staked."""
    return joint_p * net_return(gross, fee_rate) - 1


def expected_hits_needed(ratio, z_alpha=1.959964, z_beta=0.841621):
    """Expected wins (under the model) to detect true joint p = ratio x model p (Poisson)."""
    if not (ratio > 0 and ratio != 1):
        raise AuditError("ratio must be positive and not 1")
    return ((z_alpha + z_beta) / (2 * (1 - math.sqrt(ratio)))) ** 2


# ---------------------------------------------------------------- legs and routing

def check_leg(leg, platform="kalshi"):
    if leg.get("sport") not in SPORTS:
        raise AuditError("sport not in core 6: %r" % (leg.get("sport"),))
    try:
        day = dt.date.fromisoformat(leg.get("date"))
    except (TypeError, ValueError):
        raise AuditError("bad date: %r" % (leg.get("date"),))
    if day > LAST_DATE:
        raise AuditError("date after %s is not allowed: %s" % (LAST_DATE, day))
    _prob(leg.get("p"), "p")
    _prob(leg.get("quote"), "quote")
    if platform == "kalshi" and leg.get("side") == "YES" \
            and not str(leg.get("market", "")).endswith(PROT):
        raise AuditError("YES player prop without *PROT: %s" % leg.get("market"))


def make_pool(sport, label=None):
    """Synthetic pool. `label` relabels another sport's numbers (identical-input control)."""
    prof = PROFILES[sport]
    tag = label or sport
    games, total = prof["games"], prof["games"] * PLAYERS_PER_GAME
    pool = []
    for i in range(total):
        p = round(prof["p_high"] - (prof["p_high"] - prof["p_low"]) * i / (total - 1), 6)
        player = "SYN-%s-P%03d" % (tag, i)
        for rung, rung_p in (("safe", p), ("tight", round(p - 0.15, 6))):
            pool.append({
                "sport": tag, "date": SYNTHETIC_DATE, "player": player, "rung": rung,
                "game": "%s-G%02d" % (tag, i % games), "side": "YES", "p": rung_p,
                "quote": round(rung_p + MARKUP, 6),
                "market": "SYN-%s-%s%s" % (player, rung, PROT),
            })
    return pool


def route(pool, ladder=None, n_legs=None, ledger=None, stake=STAKE_USD, cap=CAP_USD,
          platform="kalshi", protected_picks=True):
    """Pick safe-rung legs by probability until gross >= ladder, or exactly n_legs.

    A capped player is skipped entirely: the replacement is another player's safe rung,
    never a tighter rung. Returns None when the target cannot be reached (place nothing).
    """
    if platform == "kalshi":
        if protected_picks is not True:
            raise AuditError("Kalshi combos must keep Protected Picks enabled")
        if ladder not in LADDERS:
            raise AuditError("unknown ladder: %r" % (ladder,))
    elif platform == "dabble":
        if n_legs != DABBLE_LEGS:
            raise AuditError("Dabble slips are exactly %d legs" % DABBLE_LEGS)
    else:
        raise AuditError("unknown platform: %r" % (platform,))
    if isinstance(stake, bool) or not isinstance(stake, (int, float)) or stake <= 0:
        raise AuditError("stake must be a positive dollar amount")
    ledger = ledger or {}
    for leg in pool:
        check_leg(leg, platform)
    legs, players, per_game, skipped = [], set(), {}, []
    safe = sorted((x for x in pool if x["rung"] == "safe"),
                  key=lambda x: (-x["p"], x["player"]))
    for leg in safe:
        if leg["player"] in players or per_game.get(leg["game"], 0) >= MAX_PER_GAME:
            continue
        if ledger.get(leg["player"], 0) + stake > cap:
            skipped.append(leg["player"])
            continue
        legs.append(leg)
        players.add(leg["player"])
        per_game[leg["game"]] = per_game.get(leg["game"], 0) + 1
        if n_legs is not None and len(legs) == n_legs:
            return {"legs": legs, "skipped_capped": skipped}
        if n_legs is None and gross_multiplier([x["quote"] for x in legs]) >= ladder:
            return {"legs": legs, "skipped_capped": skipped}
    return None


def evaluate(legs, penalty, fee_rate=FEE_RATE):
    probs = [x["p"] for x in legs]
    games = [x["game"] for x in legs]
    gross = gross_multiplier([x["quote"] for x in legs])
    independent = joint_independent(probs)
    penalised = joint_penalised(probs, games, penalty)
    return {
        "n_legs": len(legs),
        "same_game_pairs": same_game_pairs(games),
        "gross_multiplier": round(gross, 4),
        "net_return": round(net_return(gross, fee_rate), 4),
        "joint_p_independent": round(independent, 8),
        "joint_p_penalised": round(penalised, 8),
        "ev_per_dollar_independent": round(expected_value(independent, gross, fee_rate), 4),
        "ev_per_dollar_penalised": round(expected_value(penalised, gross, fee_rate), 4),
    }


# ---------------------------------------------------------------- report data

def build_summary():
    per_sport = {}
    for sport in SPORTS:
        prof, pool = PROFILES[sport], make_pool(sport)
        ladders = {}
        for ladder in LADDERS:
            result = route(pool, ladder=ladder)
            if result is None:
                ladders["%dx" % ladder] = {"feasible": False}
                continue
            row = evaluate(result["legs"], prof["penalty"])
            top = result["legs"][0]["player"]
            swapped = route(pool, ladder=ladder, ledger={top: CAP_USD})
            row["feasible"] = True
            row["net_reaches_ladder"] = row["net_return"] >= ladder
            row["cap_substitution"] = {"capped_player": top, "feasible": False} if swapped is None \
                else dict(evaluate(swapped["legs"], prof["penalty"]),
                          capped_player=top, feasible=True)
            ladders["%dx" % ladder] = row
        slip = route(pool, n_legs=DABBLE_LEGS, platform="dabble")
        dabble = evaluate(slip["legs"], prof["penalty"])
        per_sport[sport] = {
            "profile": prof,
            "kalshi": ladders,
            "dabble_16": {k: dabble[k] for k in (
                "n_legs", "same_game_pairs", "joint_p_independent", "joint_p_penalised")},
        }

    legs20 = [0.77] * 20
    gross_fair = gross_multiplier(legs20)
    gross_marked = gross_multiplier([0.78] * 20)
    p20 = joint_independent(legs20)
    control = {s: evaluate(route(make_pool("NFL", label=s), ladder=250)["legs"], 0.05)
               for s in SPORTS}
    return {
        "label": "SYNTHETIC - no real quotes, outcomes or out-of-sample edge",
        "assumptions": {"fee_on_profit": FEE_RATE, "quote_markup_per_leg": MARKUP,
                        "max_legs_per_game": MAX_PER_GAME, "date": SYNTHETIC_DATE},
        "identical_input_control_all_equal": all(v == control["NFL"] for v in control.values()),
        "worked_20_legs_p077": {
            "joint_p": round(p20, 8),
            "gross_at_fair_quotes": round(gross_fair, 4),
            "ev_at_fair_quotes": round(expected_value(p20, gross_fair), 6),
            "gross_at_1c_markup": round(gross_marked, 4),
            "ev_at_1c_markup": round(expected_value(p20, gross_marked), 4),
        },
        "gross_needed_for_net_target": {
            "%dx" % t: round(gross_needed_for_net(t), 4) for t in LADDERS},
        "fee_sensitivity_net_at_gross_1000": {
            str(f): round(net_return(1000, f), 4) for f in (0.0, 0.02, 0.07, 0.10)},
        "expected_hits_to_detect_joint_ratio": {
            str(r): round(expected_hits_needed(r), 2) for r in (0.5, 0.8)},
        "sports": per_sport,
    }


if __name__ == "__main__":
    text = json.dumps(build_summary(), indent=2, sort_keys=True) + "\n"
    if "--write" in sys.argv:
        Path(__file__).with_name("results_summary.json").write_bytes(text.encode())
    else:
        print(text, end="")
