"""NFL QB leg-selection and veto rules engine (CLA-312..317).

Research only: never places bets, no network, no database. Every threshold below is a
HYPOTHESIS awaiting the walk-forward test in REPORT.md, not a fitted value.
"""

import datetime as dt
import json
import math
import sys
from pathlib import Path

ENGINE_VERSION = "lane29-0.1"
CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
HOLDOUT_START = dt.date(2026, 12, 28)  # anything on or after this date is rejected
LADDERS = (100, 250, 500, 1000)
PROT = "*PROT"
DABBLE_LEGS = 16

T = {
    "window_games": 8,
    "kalshi_min_p": 0.70,
    "dabble_min_p": 0.55,
    "kalshi_max_legs": 30,
    "dabble_max_per_game": 2,
    "player_cap_usd": 25.0,
    "qb_rush_receiver_joint_factor": 0.95,
    "boost": 0.02,
    # CLA-312
    "ot_min_att": 100, "ot_prior": 0.170, "ot_k": 100, "ot_league": 0.170, "ot_veto": 0.190,
    # CLA-313
    "dir_min_att": 30, "deep_over_veto": 0.30, "under_veto": 0.20,
    "air_conv_veto": 0.45, "twp_btt_gap": 0.010, "btt_min_att": 100,
    # CLA-314
    "ct_min_aimed": 60, "ct_prior": 0.760, "ct_k": 120, "ct_veto": 0.730, "ct_include": 0.775,
    # CLA-315
    "pr_min_db": 100, "pr_league": 0.340, "pr_veto": 0.390, "ttt_slow": 2.85,
    "spill_veto": 0.180, "ol_starter": 0.025, "ol_tackle": 0.015, "ol_cap": 0.10,
    # CLA-316
    "bz_min_db": 50, "bz_high": 0.320, "bz_k": 100, "bz_epa_veto": -0.10, "bz_comp_boost": 0.0,
    # CLA-317
    "man_min_db": 60, "man_high": 0.350, "scr_prior": 0.060, "scr_k": 80, "scr_high": 0.080,
}

PASS_STATS = {"pass_yards", "completions", "pass_tds", "pass_attempts",
              "longest_completion", "interceptions"}
QB_RUSH = {"rush_yards", "rush_attempts"}
RECEIVING = {"receptions", "rec_yards", "longest_reception", "anytime_td_rec"}

COUNT_FIELDS = (
    "attempts", "aimed", "off_target", "catchable", "deep_att", "deep_over", "deep_under",
    "int_att", "int_over", "int_under", "btt", "twp", "deep_intended_air", "deep_completed_air",
    "dropbacks", "pressures", "sacks", "throwaways", "scrambles", "man_db", "man_scrambles",
    "blitz_db", "blitz_att", "blitz_comp", "clean_db", "clean_att", "clean_comp",
)
PART_OF = (
    ("aimed", "attempts"), ("off_target", "aimed"), ("catchable", "aimed"),
    ("deep_over", "deep_att"), ("deep_under", "deep_att"), ("int_over", "int_att"),
    ("int_under", "int_att"), ("btt", "attempts"), ("twp", "attempts"),
    ("pressures", "dropbacks"), ("man_scrambles", "man_db"), ("blitz_comp", "blitz_att"),
    ("clean_comp", "clean_att"),
)


class RuleError(ValueError):
    pass


class HoldoutViolation(RuleError):
    pass


class SportRejected(RuleError):
    pass


class ComboInfeasible(RuleError):
    pass


# ---------------------------------------------------------------- guards

def check_date(value):
    try:
        day = dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise RuleError("bad or missing date: %r" % (value,))
    if day >= HOLDOUT_START:
        raise HoldoutViolation("row dated %s is on/after holdout start %s" % (value, HOLDOUT_START))
    return day


def check_sport(sport):
    if sport not in CORE_SPORTS:
        raise SportRejected("non-core-6 sport: %r" % (sport,))


def _number(value, name, low=None, high=None):
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if ok and low is not None:
        ok = value >= low
    if ok and high is not None:
        ok = value <= high
    if not ok:
        raise RuleError("invalid %s: %r" % (name, value))
    return value


def check_stake(slip):
    if any("unit" in key.lower() for key in slip):
        raise RuleError("dollar-only stakes: unit fields are not allowed")
    if _number(slip.get("stake_usd"), "stake_usd") <= 0:
        raise RuleError("stake_usd must be positive")


def shrink(successes, trials, prior, k):
    return (successes + prior * k) / (trials + k)


# ---------------------------------------------------------------- rolling profile

def rolling(logs, game_date):
    """Sum the last N games strictly before game_date. Holdout rows raise."""
    cutoff = check_date(game_date)
    dated = [(check_date(row.get("date")), row) for row in logs]  # validate ALL rows
    prior = sorted((x for x in dated if x[0] < cutoff), key=lambda x: x[0])
    rows = [row for _, row in prior[-T["window_games"]:]]
    total = {name: 0 for name in COUNT_FIELDS}
    total.update(ttt_sum=0.0, blitz_epa=0.0, clean_epa=0.0, games=len(rows))
    for row in rows:
        for name in COUNT_FIELDS:
            total[name] += _number(row.get(name), name, low=0)
        for part, whole in PART_OF:
            if row[part] > row[whole]:
                raise RuleError("%s exceeds %s" % (part, whole))
        total["ttt_sum"] += _number(row.get("ttt"), "ttt", low=0) * row["dropbacks"]
        total["blitz_epa"] += _number(row.get("blitz_epa"), "blitz_epa")
        total["clean_epa"] += _number(row.get("clean_epa"), "clean_epa")
    return total


# ---------------------------------------------------------------- rule modules
# Each returns {"vetoes": [...], "flags": [...], "boost": float, "metrics": {...}}.

def _result():
    return {"vetoes": [], "flags": [], "boost": 0.0, "metrics": {}}


def _is_deep(leg):
    return leg["stat"] in {"longest_completion", "longest_reception"} or (
        leg.get("role") == "deep" and leg["stat"] == "rec_yards")


def cla312_off_target(leg, s, opp):
    out = _result()
    if leg["direction"] != "over" or leg["stat"] not in {"pass_yards", "completions", "pass_tds"}:
        return out
    if s["aimed"] < T["ot_min_att"]:
        out["vetoes"].append("CLA312_insufficient_sample")
        return out
    raw = shrink(s["off_target"], s["aimed"], T["ot_prior"], T["ot_k"])
    allowed = _number(opp.get("off_target_allowed"), "off_target_allowed", 0, 1)
    adj = raw + (allowed - T["ot_league"])  # tough opponent raises expected off-target rate
    out["metrics"] = {"off_target_adj": round(adj, 4)}
    if adj >= T["ot_veto"]:
        out["vetoes"].append("CLA312_off_target_high")
    return out


def cla313_direction(leg, s, opp):
    out = _result()
    stat, way = leg["stat"], leg["direction"]
    deep_prop = way == "over" and (_is_deep(leg) or stat == "pass_yards")
    int_under = way == "under" and stat == "interceptions"
    td_over = way == "over" and stat == "pass_tds"
    if not (deep_prop or int_under or td_over):
        return out
    if s["deep_att"] + s["int_att"] < T["dir_min_att"]:
        if _is_deep(leg) or int_under:
            out["vetoes"].append("CLA313_insufficient_sample")
        else:
            out["flags"].append("CLA313_insufficient_sample")
        return out
    deep_over = s["deep_over"] / s["deep_att"] if s["deep_att"] else 0.0
    under = (s["deep_under"] + s["int_under"]) / (s["deep_att"] + s["int_att"])
    conv = s["deep_completed_air"] / s["deep_intended_air"] if s["deep_intended_air"] else 0.0
    out["metrics"] = {"deep_overthrow": round(deep_over, 4), "underthrow": round(under, 4),
                      "deep_air_conversion": round(conv, 4)}
    if deep_prop and deep_over >= T["deep_over_veto"]:
        out["vetoes"].append("CLA313_deep_overthrow")
    if deep_prop and conv < T["air_conv_veto"]:
        if _is_deep(leg):
            out["vetoes"].append("CLA313_air_yards_mismatch")
        else:
            out["flags"].append("CLA313_air_yards_mismatch")
    mismatch = (s["attempts"] >= T["btt_min_att"]
                and (s["twp"] - s["btt"]) / s["attempts"] >= T["twp_btt_gap"])
    if mismatch:
        out["flags"].append("CLA313_twp_exceeds_btt")
    if int_under and (under >= T["under_veto"] or mismatch):
        out["vetoes"].append("CLA313_interception_risk")
    return out


def cla314_catchable(leg, s, opp):
    out = _result()
    if leg["direction"] != "over" or leg["stat"] not in {"completions", "receptions"}:
        return out
    if s["aimed"] < T["ct_min_aimed"]:
        out["vetoes"].append("CLA314_insufficient_sample")
        return out
    # Drops are still catchable balls, so receiver drop noise does not lower this rate.
    rate = shrink(s["catchable"], s["aimed"], T["ct_prior"], T["ct_k"])
    out["metrics"] = {"catchable_shrunk": round(rate, 4)}
    if rate < T["ct_veto"]:
        out["vetoes"].append("CLA314_catchable_low")
    elif rate >= T["ct_include"]:
        out["flags"].append("CLA314_inclusion_qualified")
    return out


def cla315_pressure(leg, s, opp, ol):
    out = _result()
    stat, way = leg["stat"], leg["direction"]
    affected = stat in (PASS_STATS - {"interceptions", "pass_attempts"}) | RECEIVING
    int_under = stat == "interceptions" and way == "under"
    if not ((way == "over" and affected) or int_under):
        return out
    if s["dropbacks"] < T["pr_min_db"]:
        out["vetoes"].append("CLA315_insufficient_sample")
        return out
    starters = _number(ol.get("starters_out"), "starters_out", 0, 5)
    tackles = _number(ol.get("tackles_out"), "tackles_out", 0, min(2, starters))
    shock = min(T["ol_cap"], T["ol_starter"] * starters + T["ol_tackle"] * tackles)
    opp_rate = _number(opp.get("pressure_rate"), "pressure_rate", 0, 1)
    pressure = s["pressures"] / s["dropbacks"] + (opp_rate - T["pr_league"]) + shock
    ttt = s["ttt_sum"] / s["dropbacks"]
    spill = (s["sacks"] + s["throwaways"] + s["scrambles"]) / s["dropbacks"]
    out["metrics"] = {"expected_pressure": round(pressure, 4), "time_to_throw": round(ttt, 3),
                      "spillover": round(spill, 4)}
    if pressure >= T["pr_veto"] and (ttt >= T["ttt_slow"] or spill >= T["spill_veto"] or shock > 0):
        out["vetoes"].append("CLA315_pressure")
    return out


def cla316_blitz(leg, s, opp):
    out = _result()
    stat, way = leg["stat"], leg["direction"]
    deep = way == "over" and (_is_deep(leg) or stat == "pass_yards")
    hot = way == "over" and stat == "receptions" and leg.get("role") in {"te", "slot"}
    if not (deep or hot):
        return out
    blitz = _number(opp.get("blitz_rate"), "blitz_rate", 0, 1)
    if blitz < T["bz_high"]:
        return out
    if min(s["blitz_db"], s["clean_db"]) < T["bz_min_db"] or not (s["blitz_att"] and s["clean_att"]):
        if _is_deep(leg):
            out["vetoes"].append("CLA316_insufficient_sample")
        else:
            out["flags"].append("CLA316_insufficient_sample")
        return out
    weight = s["blitz_db"] / (s["blitz_db"] + T["bz_k"])
    epa = weight * (s["blitz_epa"] / s["blitz_db"] - s["clean_epa"] / s["clean_db"])
    comp = weight * (s["blitz_comp"] / s["blitz_att"] - s["clean_comp"] / s["clean_att"])
    out["metrics"] = {"blitz_epa_delta": round(epa, 4), "blitz_comp_delta": round(comp, 4)}
    if deep and epa <= T["bz_epa_veto"]:
        out["vetoes"].append("CLA316_deep_shot_vs_blitz")
    if hot and comp >= T["bz_comp_boost"]:
        out["flags"].append("CLA316_hot_read")
        out["boost"] = T["boost"]
    return out


def cla317_scramble(leg, s, opp):
    out = _result()
    stat, way = leg["stat"], leg["direction"]
    rush = stat in QB_RUSH and leg.get("position") == "QB"
    volume = way == "over" and stat in {"pass_yards", "pass_attempts", "completions"}
    if not (rush or volume):
        return out
    man = _number(opp.get("man_rate"), "man_rate", 0, 1)
    if man < T["man_high"]:
        return out
    if s["man_db"] < T["man_min_db"]:
        out["flags"].append("CLA317_insufficient_sample")
        return out
    rate = shrink(s["man_scrambles"], s["man_db"], T["scr_prior"], T["scr_k"])
    out["metrics"] = {"scramble_vs_man": round(rate, 4)}
    if rate < T["scr_high"]:
        return out
    if volume:
        out["vetoes"].append("CLA317_passing_volume_cap")
    elif way == "over":
        out["flags"].append("CLA317_rush_boost")
        out["boost"] = T["boost"]
    else:
        out["vetoes"].append("CLA317_rush_under_vs_man")
    return out


# ---------------------------------------------------------------- leg evaluation

def direction_of(side):
    table = {"YES": "over", "MORE": "over", "NO": "under", "LESS": "under"}
    if side not in table:
        raise RuleError("unknown side: %r" % (side,))
    return table[side]


def needs_qb_context(leg):
    if leg["sport"] != "NFL" or not leg.get("is_player_prop"):
        return False
    return (leg["stat"] in PASS_STATS | RECEIVING
            or (leg["stat"] in QB_RUSH and leg.get("position") == "QB"))


def evaluate_leg(raw, contexts, platform="kalshi"):
    """Return a shadow record. Holdout, sport and malformed input raise."""
    if platform not in ("kalshi", "dabble"):
        raise RuleError("unknown platform: %r" % (platform,))
    check_sport(raw.get("sport"))
    game_day = check_date(raw.get("game_date"))
    if check_date(raw.get("p_as_of")) > game_day:
        raise RuleError("p_model is dated after the game (leakage)")
    leg = dict(raw, direction=direction_of(raw.get("side")))
    p = _number(raw.get("p_model"), "p_model", 0, 1)
    vetoes, flags, metrics, boost = [], [], {}, 0.0

    if platform == "kalshi" and leg.get("is_player_prop") and leg["side"] == "YES" \
            and not str(leg.get("market", "")).endswith(PROT):
        vetoes.append("PROT_missing")
    if p < T["%s_min_p" % platform]:
        vetoes.append("probability_below_floor")

    if needs_qb_context(leg):
        ctx = contexts.get("%s|%s" % (leg.get("qb"), leg.get("game_id")))
        if ctx is None:
            vetoes.append("missing_qb_context")
        else:
            opp, ol = ctx["opponent"], ctx["ol"]
            for row in (opp, ol):
                if check_date(row.get("as_of")) > game_day:
                    raise RuleError("context is dated after the game (leakage)")
            s = rolling(ctx["logs"], leg["game_date"])
            for result in (cla312_off_target(leg, s, opp), cla313_direction(leg, s, opp),
                           cla314_catchable(leg, s, opp), cla315_pressure(leg, s, opp, ol),
                           cla316_blitz(leg, s, opp), cla317_scramble(leg, s, opp)):
                vetoes += result["vetoes"]
                flags += result["flags"]
                metrics.update(result["metrics"])
                boost = max(boost, result["boost"])

    return {
        "engine_version": ENGINE_VERSION, "mode": "SHADOW", "platform": platform,
        "leg_id": leg["leg_id"], "game_date": leg["game_date"], "sport": leg["sport"],
        "player": leg["player"], "stat": leg["stat"], "side": leg["side"],
        "p_model": p,
        # Boosts are recorded but never used for selection until they pass walk-forward.
        "p_shadow_boosted": round(min(1.0, p + boost), 4),
        "decision": "VETO" if vetoes else "PASS",
        "vetoes": vetoes, "flags": flags, "metrics": metrics,
    }


SHADOW_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "engine_version": {"type": "string"},
        "mode": {"type": "string", "enum": ["SHADOW"]},
        "platform": {"type": "string", "enum": ["kalshi", "dabble"]},
        "leg_id": {"type": "string"}, "game_date": {"type": "string"},
        "sport": {"type": "string", "enum": sorted(CORE_SPORTS)},
        "player": {"type": "string"}, "stat": {"type": "string"},
        "side": {"type": "string", "enum": ["YES", "NO", "MORE", "LESS"]},
        "p_model": {"type": "number"}, "p_shadow_boosted": {"type": "number"},
        "decision": {"type": "string", "enum": ["PASS", "VETO"]},
        "vetoes": {"type": "array"}, "flags": {"type": "array"}, "metrics": {"type": "object"},
    },
}
SHADOW_SCHEMA["required"] = sorted(SHADOW_SCHEMA["properties"])


def validate_shadow(record):
    kinds = {"string": str, "number": (int, float), "array": list, "object": dict}
    if set(record) != set(SHADOW_SCHEMA["required"]):
        raise RuleError("shadow record keys do not match schema")
    for key, rule in SHADOW_SCHEMA["properties"].items():
        value = record[key]
        if not isinstance(value, kinds[rule["type"]]) or isinstance(value, bool):
            raise RuleError("bad type for %s" % key)
        if "enum" in rule and value not in rule["enum"]:
            raise RuleError("bad value for %s" % key)


# ---------------------------------------------------------------- correlation

def rush_receiver_pair(a, b):
    for q, r in ((a, b), (b, a)):
        if (q["sport"] == "NFL" and q.get("position") == "QB" and q["stat"] in QB_RUSH
                and r["stat"] in RECEIVING and q["game_id"] == r["game_id"]
                and q["team"] == r["team"]):
            return True
    return False


def dabble_conflict(a, b):
    """Reason two legs cannot share a Dabble slip, or None."""
    if a["player"] == b["player"]:
        return "same_player"
    if a["game_id"] != b["game_id"] or a["sport"] != "NFL":
        return None
    if rush_receiver_pair(a, b):
        return "qb_rush_with_receiver"
    if a["team"] == b["team"]:
        stats = (a["stat"], b["stat"])
        if any(s in PASS_STATS for s in stats) and any(s in RECEIVING for s in stats):
            return "qb_receiver_stack"
        if all(s in RECEIVING for s in stats):
            return "same_team_receivers"
    elif a["stat"] in PASS_STATS and b["stat"] in PASS_STATS:
        return "opposing_qb_passing"
    return None


def joint_probability(legs):
    """Independence product, penalised per QB-rush/receiver pair. No positive-correlation credit."""
    p = math.prod(leg["p_model"] for leg in legs)
    for i, a in enumerate(legs):
        for b in legs[i + 1:]:
            if rush_receiver_pair(a, b):
                p *= T["qb_rush_receiver_joint_factor"]
    return p


# ---------------------------------------------------------------- slips and routing

def validate_kalshi(combo, contexts, ledger=None, cap=None):
    cap = T["player_cap_usd"] if cap is None else cap
    ledger = ledger or {}
    check_stake(combo)
    errors = []
    if combo.get("protected_picks") is not True:
        errors.append("protected_picks_disabled")
    if combo.get("ladder") not in LADDERS:
        errors.append("unknown_ladder")
    legs = combo.get("legs", [])
    if not 2 <= len(legs) <= T["kalshi_max_legs"]:
        errors.append("leg_count")
    if len({leg["player"] for leg in legs}) != len(legs):
        errors.append("duplicate_player")
    for leg in legs:
        record = evaluate_leg(leg, contexts, "kalshi")
        errors += ["%s:%s" % (leg["leg_id"], v) for v in record["vetoes"]]
        if ledger.get(leg["player"], 0.0) + combo["stake_usd"] > cap:
            errors.append("%s:exposure_cap" % leg["leg_id"])
    if not errors and joint_probability(legs) * combo["ladder"] > 1:
        errors.append("fair_multiple_below_ladder")
    return errors


def route_kalshi(pool, ladder, stake_usd, contexts, ledger, cap=None):
    """Highest-probability legs until fair multiple reaches the ladder.

    A player blocked by the exposure cap is replaced by a DIFFERENT player. The router
    never picks another rung of the capped player and never lowers the ladder.
    """
    cap = T["player_cap_usd"] if cap is None else cap
    check_stake({"stake_usd": stake_usd})
    if ladder not in LADDERS:
        raise RuleError("unknown ladder: %r" % (ladder,))
    records = {}
    for leg in pool:
        if leg["leg_id"] in records:
            raise RuleError("duplicate leg_id: %s" % leg["leg_id"])
        records[leg["leg_id"]] = evaluate_leg(leg, contexts, "kalshi")
    ranked = sorted(pool, key=lambda x: (-x["p_model"], x["leg_id"]))
    legs, players, capped, vetoed, substitutions = [], set(), {}, [], []
    for leg in ranked:
        if legs and joint_probability(legs) * ladder <= 1:
            break
        if records[leg["leg_id"]]["decision"] == "VETO":
            vetoed.append({"leg_id": leg["leg_id"], "vetoes": records[leg["leg_id"]]["vetoes"]})
            continue
        player = leg["player"]
        if player in players or player in capped:
            continue
        if ledger.get(player, 0.0) + stake_usd > cap:
            capped[player] = leg["leg_id"]
            continue
        if len(legs) == T["kalshi_max_legs"]:
            break
        unfilled = [p for p in capped if p not in {s["capped_player"] for s in substitutions}]
        if unfilled:
            substitutions.append({"capped_player": unfilled[0], "replacement_player": player,
                                  "replacement_leg_id": leg["leg_id"]})
        legs.append(leg)
        players.add(player)
    if len(legs) < 2 or joint_probability(legs) * ladder > 1:
        raise ComboInfeasible("cannot reach %dx without breaking a rule; place nothing" % ladder)
    for player in players:
        ledger[player] = ledger.get(player, 0.0) + stake_usd
    joint = joint_probability(legs)
    return {
        "platform": "kalshi", "ladder": ladder, "protected_picks": True, "stake_usd": stake_usd,
        "legs": legs, "joint_p": joint, "fair_multiple": 1 / joint,
        "vetoed": vetoed, "capped_players": sorted(capped), "substitutions": substitutions,
    }


def validate_dabble(slip, contexts):
    check_stake(slip)
    legs = slip.get("legs", [])
    errors = []
    if len(legs) != DABBLE_LEGS:
        errors.append("dabble_requires_exactly_%d_legs" % DABBLE_LEGS)
    if len({leg["leg_id"] for leg in legs}) != len(legs):
        errors.append("duplicate_leg_id")
    per_game = {}
    for i, leg in enumerate(legs):
        record = evaluate_leg(leg, contexts, "dabble")
        errors += ["%s:%s" % (leg["leg_id"], v) for v in record["vetoes"]]
        per_game[leg["game_id"]] = per_game.get(leg["game_id"], 0) + 1
        for other in legs[i + 1:]:
            reason = dabble_conflict(leg, other)
            if reason:
                errors.append("%s+%s:%s" % (leg["leg_id"], other["leg_id"], reason))
    errors += ["%s:too_many_legs_in_game" % g for g, n in per_game.items()
               if n > T["dabble_max_per_game"]]
    return errors


def build_dabble(pool, stake_usd, contexts):
    """Greedy by probability; returns exactly 16 independent legs or raises."""
    legs, per_game = [], {}
    for leg in sorted(pool, key=lambda x: (-x["p_model"], x["leg_id"])):
        if evaluate_leg(leg, contexts, "dabble")["decision"] == "VETO":
            continue
        if per_game.get(leg["game_id"], 0) >= T["dabble_max_per_game"]:
            continue
        if any(dabble_conflict(leg, other) for other in legs):
            continue
        legs.append(leg)
        per_game[leg["game_id"]] = per_game.get(leg["game_id"], 0) + 1
        if len(legs) == DABBLE_LEGS:
            slip = {"platform": "dabble", "stake_usd": stake_usd, "legs": legs}
            errors = validate_dabble(slip, contexts)
            if errors:
                raise RuleError("; ".join(errors))
            return slip
    raise ComboInfeasible("only %d eligible independent legs; need %d" % (len(legs), DABBLE_LEGS))


# ---------------------------------------------------------------- scoring helpers

def score(pairs, bins=10):
    """pairs of (probability, outcome 0/1) -> n, hit rate, mean p, Brier, ECE."""
    if not pairs:
        raise RuleError("nothing to score")
    n = len(pairs)
    buckets = {}
    for p, y in pairs:
        buckets.setdefault(min(bins - 1, int(p * bins)), []).append((p, y))
    ece = sum(abs(sum(y - p for p, y in b)) for b in buckets.values()) / n
    return {"n": n, "hit_rate": sum(y for _, y in pairs) / n,
            "mean_p": sum(p for p, _ in pairs) / n,
            "brier": sum((p - y) ** 2 for p, y in pairs) / n, "ece": ece}


def n_per_arm(p_pass, p_veto, z_alpha=1.959964, z_beta=0.841621):
    """Legs per arm to detect p_pass - p_veto (two-sided, unpooled, independent legs)."""
    var = p_pass * (1 - p_pass) + p_veto * (1 - p_veto)
    return math.ceil((z_alpha + z_beta) ** 2 * var / (p_pass - p_veto) ** 2)


# ---------------------------------------------------------------- synthetic examples

def synthetic_logs(**overrides):
    """Six identical synthetic games for one league-average QB; overrides are per game."""
    base = dict(
        attempts=35, aimed=33, off_target=5, catchable=26, deep_att=5, deep_over=1,
        deep_under=1, int_att=8, int_over=1, int_under=1, btt=2, twp=1,
        deep_intended_air=140, deep_completed_air=75, dropbacks=39, pressures=13, sacks=2,
        throwaways=1, scrambles=2, ttt=2.70, man_db=12, man_scrambles=0, blitz_db=11,
        blitz_att=10, blitz_comp=7, blitz_epa=1.1, clean_db=28, clean_att=25,
        clean_comp=16, clean_epa=2.0,
    )
    base.update(overrides)
    days = ("2026-11-08", "2026-11-15", "2026-11-22", "2026-11-29", "2026-12-06", "2026-12-13")
    return [dict(base, date=day) for day in days]


def synthetic_context(logs=None, opponent=None, ol=None):
    opp = dict(as_of="2026-12-19", off_target_allowed=0.17, pressure_rate=0.34,
               blitz_rate=0.27, man_rate=0.27)
    opp.update(opponent or {})
    line = dict(as_of="2026-12-19", starters_out=0, tackles_out=0)
    line.update(ol or {})
    return {"logs": logs or synthetic_logs(), "opponent": opp, "ol": line}


def synthetic_leg(leg_id, player, team, game_id, stat, p, position="WR", side="YES",
                  qb=None, **extra):
    leg = dict(
        leg_id=leg_id, sport="NFL", game_id=game_id, game_date="2026-12-20",
        p_as_of="2026-12-19", player=player, team=team, position=position, stat=stat,
        side=side, p_model=p, qb=qb or "SynQB-" + team, is_player_prop=True,
        market="SYN-%s-%s%s" % (player, stat, PROT),
    )
    leg.update(extra)
    return leg


def synthetic_pool():
    """32 clean legs: 16 synthetic games x (home QB pass TDs, away receiver yards)."""
    pool, contexts = [], {}
    for g in range(16):
        game, home, away = "SG%02d" % g, "H%02d" % g, "A%02d" % g
        pool.append(synthetic_leg("Q%02d" % g, "SynQB-" + home, home, game, "pass_tds",
                                  round(0.80 - 0.004 * g, 3), position="QB"))
        pool.append(synthetic_leg("R%02d" % g, "SynWR-" + away, away, game, "rec_yards",
                                  round(0.778 - 0.004 * g, 3)))
        for team in (home, away):
            contexts["SynQB-%s|%s" % (team, game)] = synthetic_context()
    return pool, contexts


def build_worked_examples():
    pool, contexts = synthetic_pool()
    # One deliberately bad QB: inaccurate and pressured. It ranks first, then is vetoed.
    bad = synthetic_leg("VETO1", "SynQB-BAD", "BAD", "SGBAD", "pass_yards", 0.85, position="QB")
    contexts["SynQB-BAD|SGBAD"] = synthetic_context(
        synthetic_logs(off_target=9, ttt=3.0), {"pressure_rate": 0.42},
        {"starters_out": 2, "tackles_out": 1})
    capped_player = "SynQB-H00"
    kalshi = []
    for ladder in LADDERS:
        passing = route_kalshi(pool, ladder, 5.0, contexts, {})
        routed = route_kalshi(pool + [bad], ladder, 5.0, contexts, {capped_player: 22.0})
        kalshi.append({
            "ladder": "%dx" % ladder, "stake_usd": 5.0, "protected_picks": True,
            "pass": {"n_legs": len(passing["legs"]), "joint_p": round(passing["joint_p"], 6),
                     "fair_multiple": round(passing["fair_multiple"], 1),
                     "leg_ids": [x["leg_id"] for x in passing["legs"]]},
            "veto": routed["vetoed"],
            "substitute": {"prior_exposure_usd": {capped_player: 22.0}, "cap_usd": T["player_cap_usd"],
                           "swaps": routed["substitutions"], "n_legs": len(routed["legs"]),
                           "joint_p": round(routed["joint_p"], 6),
                           "fair_multiple": round(routed["fair_multiple"], 1)},
        })
    slip = build_dabble(pool, 5.0, contexts)
    shadow = [evaluate_leg(leg, contexts, "kalshi") for leg in (pool[0], bad)]
    return {
        "data": "SYNTHETIC - illustrative only, not evidence of edge",
        "engine_version": ENGINE_VERSION,
        "kalshi": kalshi,
        "dabble_16": {"stake_usd": 5.0, "n_legs": len(slip["legs"]),
                      "leg_ids": [x["leg_id"] for x in slip["legs"]],
                      "independence_joint_p": round(joint_probability(slip["legs"]), 6),
                      "errors": validate_dabble(slip, contexts),
                      "veto_15_legs": validate_dabble(dict(slip, legs=slip["legs"][:15]), contexts)},
        "shadow_records": shadow,
    }


if __name__ == "__main__":
    text = json.dumps(build_worked_examples(), indent=2, sort_keys=True) + "\n"
    if "--write-examples" in sys.argv:
        Path(__file__).with_name("worked_examples.json").write_bytes(text.encode())
    else:
        print(text, end="")
