"""Pure, paper-only adapter for explicitly pre-play football states.

No IO, fitting, settlement processing, or source-custody claims live here.
"""

from math import isfinite


def _number(value, name):
    if isinstance(value, bool):
        raise ValueError(f"invalid {name}")
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"invalid {name}") from exc
    if not isfinite(result):
        raise ValueError(f"invalid {name}")
    return result


def pre_snap_state(row, *, home_spread, spread_is_pregame, spread_is_home_oriented):
    """Return a state without consuming any play outcome or final score.

    Home spread's precise sign convention must be fixed consistently by the
    caller; a declaration alone does not independently prove timestamp custody.
    """
    if spread_is_pregame is not True or spread_is_home_oriented is not True:
        raise ValueError("spread must be declared pregame and home-oriented")
    spread = _number(home_spread, "home spread")
    home, away, offense = row.get("home_team"), row.get("away_team"), row.get("posteam")
    if not home or not away or home == away or offense not in (home, away):
        raise ValueError("ambiguous possession or teams")
    down = _number(row.get("down"), "down")
    if down not in (1, 2, 3, 4):
        raise ValueError("not a down-bearing snap")
    period = _number(row.get("qtr"), "period")
    seconds = _number(row.get("game_seconds_remaining"), "clock")
    if period not in (1, 2, 3, 4):
        raise ValueError("period outside regulation")
    if not (3600 - 900 * period <= seconds <= 4500 - 900 * period):
        raise ValueError("clock inconsistent with period")
    home_score = _number(row.get("total_home_score"), "home score")
    away_score = _number(row.get("total_away_score"), "away score")
    if min(home_score, away_score) < 0 or not home_score.is_integer() or not away_score.is_integer():
        raise ValueError("invalid pre-play score")
    return {"score_diff": int(home_score - away_score), "seconds_remaining": seconds,
            "home_possession": int(offense == home), "period": int(period),
            "home_spread": spread}


def select_states(rows, *, game_id, elapsed_boundaries, home_spread,
                  spread_is_pregame, spread_is_home_oriented):
    """Select first supplied down-bearing snap on/after each boundary.

    Caller must supply legitimate pre-snap rows in trusted chronological order;
    selection must not depend on post-play type. Reject mixed games and
    increasing regulation clocks; caller must validate source ordering first.
    """
    rows = list(rows)
    if not game_id or any(row.get("game_id") != game_id for row in rows):
        raise ValueError("missing or mixed game identity")
    boundaries = [_number(value, "boundary") for value in elapsed_boundaries]
    if any(not 0 <= value < 3600 for value in boundaries):
        raise ValueError("boundary outside regulation")
    if boundaries != sorted(set(boundaries)):
        raise ValueError("boundaries must be strictly increasing")
    states = []
    previous_clock = float("inf")
    previous_period = 1
    identities = {(row.get("home_team"), row.get("away_team")) for row in rows}
    if len(identities) > 1:
        raise ValueError("inconsistent team identity")
    for row in rows:
        state = pre_snap_state(row, home_spread=home_spread,
                               spread_is_pregame=spread_is_pregame,
                               spread_is_home_oriented=spread_is_home_oriented)
        if state["seconds_remaining"] > previous_clock or state["period"] < previous_period:
            raise ValueError("nonchronological regulation clock")
        previous_clock = state["seconds_remaining"]
        previous_period = state["period"]
        states.append(state)
    result = []
    for boundary in boundaries:
        state = next((state for state in states
                      if 3600 - state["seconds_remaining"] >= boundary), None)
        result.append(None if state is None else {"boundary": boundary, **state})
    return result
