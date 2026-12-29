"""CLA-583 cross-sport quote-dependence stage (shadow only). NOT EXECUTED:
python3 scripts were refused in the Claude Architect runner on 2026-12-28.

Input: rows of schema cla545.xsport_quote_quality.v1 (CLA-545_scripts/xsport_stage.jq).
Output: rows of schema cla583.xsport_quote_dependence.v1 and ticket-level helpers.

Parity test: run
    python3 cla583_dependence_stage.py < ../CLA-545_scripts/shadow_cla545_2026-12-27.jsonl > /tmp/x.jsonl
and compare with shadow_cla583_2026-12-27.jsonl field by field (jq output; 1,883 rows;
NHL flags S583_NHL_PTS2_NO_TIGHT 65, S583_NHL_TEAMMATE_STACK 46;
NFL S583_FOOTBALL_TEAMMATE_STACK_WATCH 52).

Research only. Nothing here may touch live tickets, Dabble slips or live model code
until Blaine has seen it and said yes. NHL points NO legs are player NO ceilings: the
standing order and the BP-87 NO-leg gate still decide whether such a leg is allowed.
"""
import json
import math
import re
import sys
from collections import defaultdict

PROP_RE = re.compile(r"PTS|REB|AST|3PT|REC|RSH|PASS|TD")
# Pairwise outcome correlation of (y - mid) residuals, measured on Dec 3-26 tight quotes.
# None = untested; treat as unknown and cap exposure instead of adjusting probability.
RHO = {
    ("nhl", "KXNHLPTS", "teammate"): 0.13,   # t7b: 4,931 pairs, 110 games, z 4.58
    ("nhl", "KXNHLPTS", "opponent"): 0.0,    # t7b: -0.010, z -0.53
    ("nba", "PROP", "teammate"): 0.0,        # t7b: +0.006, z 0.32
    ("nba", "PROP", "opponent"): 0.0,        # t7b: -0.009, z -0.75
}


def team_of(game_key, player_code):
    """Longest prefix (4, 3, 2 chars) of the player code that starts or ends the
    team string of the game key (e.g. 26DEC27BOSNJ -> BOSNJ). Handles NJ/LA/SJ/TB."""
    teams = (game_key or "")[7:]
    for n in (4, 3, 2):
        t = (player_code or "")[:n]
        if t and (teams.startswith(t) or teams.endswith(t)):
            return t
    return None


def tag(r):
    parts = (r.get("ticker") or "").split("-")
    series = r.get("series") or ""
    sport = r.get("sport")
    is_prop = (r.get("family") or "") == "PLAYER_PROP" or bool(PROP_RE.search(series))
    try:
        strike = float(parts[-1])
        strike = int(strike) if strike.is_integer() else strike
    except (ValueError, IndexError):
        strike = None
    player = parts[2] if (is_prop and len(parts) >= 4) else None
    team = team_of(r.get("game_key"), player) if player else None
    if sport == "nhl" and series == "KXNHLPTS":
        cc = "NHL_TEAMMATE_SCORING"
    elif sport == "nba" and is_prop:
        cc = "NBA_PROP_INDEPENDENT"
    elif sport in ("nfl", "ncaaf") and is_prop:
        cc = "FOOTBALL_SAME_TEAM_UNTESTED"
    elif sport == "mlb":
        cc = "MLB_RUN_EVENT_UNTESTED"
    else:
        cc = "GAME_LINE"
    out = dict(r)
    out.update({
        "schema": "cla583.xsport_quote_dependence.v1", "rule_version": "cla583-v1",
        "parent_schema": r.get("schema"), "strike": strike, "player_code": player, "team": team,
        "teammate_unit": f"{r.get('game_key')}|{team}" if team else None,
        "coupling_class": cc,
        "rho_teammate": 0.13 if cc == "NHL_TEAMMATE_SCORING" else (0.0 if cc == "NBA_PROP_INDEPENDENT" else None),
        "rho_opponent": 0.0 if cc in ("NHL_TEAMMATE_SCORING", "NBA_PROP_INDEPENDENT") else None,
        "needs_no_leg_gate": bool(is_prop and r.get("side") == "no"),
    })
    return out


def add_unit_counts(rows):
    players = defaultdict(set)
    for x in rows:
        if x["teammate_unit"] and x.get("quote_class") == "TIGHT" and (x.get("p_use") or 0) >= 0.85:
            players[x["teammate_unit"]].add(x["player_code"])
    for x in rows:
        u = x["teammate_unit"]
        x["teammate_unit_tight85_count"] = len(players.get(u, ())) if u else None
        tight85 = x.get("quote_class") == "TIGHT" and (x.get("p_use") or 0) >= 0.85
        cnt = x["teammate_unit_tight85_count"] or 0
        flags = []
        if (x.get("sport") == "nhl" and x.get("series") == "KXNHLPTS" and x.get("side") == "no"
                and x["strike"] == 2 and x.get("quote_class") == "TIGHT"):
            flags.append("S583_NHL_PTS2_NO_TIGHT")
        if x["coupling_class"] == "NHL_TEAMMATE_SCORING" and cnt >= 2 and tight85:
            flags.append("S583_NHL_TEAMMATE_STACK")
        if x["coupling_class"] == "FOOTBALL_SAME_TEAM_UNTESTED" and cnt >= 2 and tight85:
            flags.append("S583_FOOTBALL_TEAMMATE_STACK_WATCH")
        x["cla583_flags"] = flags
    return rows


def ticket_clean_p(legs):
    """Ticket clean probability: product of p_use, times a first-order pair correction
    1 + sum_{i<j} rho_ij * sqrt(q_i q_j / (p_i p_j)) for pairs with a measured rho.
    Pairs with rho None are counted in `untested_pairs` (exposure, not probability).
    NOTE: for a teammate pair the measured rho is between same-side NO outcomes; a
    YES/NO pair on one unit takes a negative sign (CLA-340 trap)."""
    p = [l["p_use"] for l in legs]
    if any(v is None for v in p):
        return {"p_indep": None, "p_dep": None, "untested_pairs": None}
    base = math.prod(p)
    corr, untested = 0.0, 0
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            a, b = legs[i], legs[j]
            if a.get("game_key") != b.get("game_key") or not a.get("teammate_unit") or not b.get("teammate_unit"):
                continue
            rel = "teammate" if a["teammate_unit"] == b["teammate_unit"] else "opponent"
            key = (a.get("sport"), "KXNHLPTS" if a.get("series") == "KXNHLPTS" else "PROP", rel)
            rho = RHO.get(key)
            if rho is None:
                untested += 1
                continue
            sign = 1.0 if a.get("side") == b.get("side") else -1.0
            corr += sign * rho * math.sqrt((1 - a["p_use"]) * (1 - b["p_use"]) / (a["p_use"] * b["p_use"]))
    return {"p_indep": base, "p_dep": base * (1 + corr), "untested_pairs": untested}


if __name__ == "__main__":
    rows = [tag(json.loads(s)) for s in sys.stdin if s.strip()]
    for x in add_unit_counts(rows):
        print(json.dumps(x, separators=(",", ":")))
