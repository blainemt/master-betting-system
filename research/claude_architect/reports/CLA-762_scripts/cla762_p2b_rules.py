"""CLA-762 pass 2b shadow rules (research prototype; never changes selection; no I/O to trading APIs).

S762-5  team-script exposure flag across a wave (exposure only, all sports with player legs).
S762-6  Dabble 16: no same-team opposite-direction player pair; S762-4 (NHL opposite-team guard) WITHDRAWN.
ticket_p_coupled  pairwise miss-coupling correction for the pre-bet audit (display only).
"""
import math
from collections import defaultdict
from typing import Dict, List, Optional, Sequence, Tuple

from p2b_analysis_helpers import split_game, team_of

SCHEMA_TEAM = "cla762.team_script_exposure.v1"
SCHEMA_DABBLE = "cla762.dabble16_v2.v1"
CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
PLAYER_FAMS = {"PROT_FLOOR_YES", "STD_PROP_YES", "PROP_CEILING_NO"}

# Pair miss-coupling ratios r = P(both miss) / independence, from p2b_cluster2.json (placed legs, Dec 3-26),
# shrunk toward 1 with k = 30 expected double misses: r_s = 1 + (r - 1) * E / (E + 30).
RAW_R = {("nba", "SS"): (1.661, 18.06), ("nba", "SO"): (0.421, 11.89), ("nba", "OT"): (0.847, 33.05),
         ("nfl", "SS"): (2.27, 4.40), ("nfl", "SO"): (0.0, 2.93), ("nfl", "OT"): (0.693, 8.66),
         ("nhl", "SS"): (1.235, 46.97), ("nhl", "OT"): (0.78, 50.03)}


def shrunk_r(sport: str, cat: str, k: float = 30.0) -> float:
    r, e = RAW_R.get((sport, cat), (1.0, 0.0))
    return 1.0 + (r - 1.0) * e / (e + k)


def leg_unit(leg: Dict) -> Optional[Tuple[str, str, str]]:
    """(game, team, direction) for a player leg; None for game-level legs."""
    if leg.get("fam") not in PLAYER_FAMS:
        return None
    a, h = split_game(leg["g"], [leg["e"]] + list(leg.get("_game_entities", [])))
    t = team_of(leg["e"], a, h)
    if t is None:
        return None
    return (leg["g"], t, "over" if leg.get("side", "yes") == "yes" else "under")


def attach_game_entities(legs: Sequence[Dict]) -> None:
    """Give every leg the entity list of its game (across the whole wave) so the team split uses coverage."""
    ents = defaultdict(set)
    for l in legs:
        ents[l["g"]].add(l["e"])
    for l in legs:
        l["_game_entities"] = sorted(ents[l["g"]])


def team_script_exposure(tickets: Sequence[Sequence[Dict]], cap_share: float = 0.25, cap_min: int = 2) -> Dict:
    """tickets: list of tickets, each a list of legs {leg, sp, fam, g, e, side, p}.
    A unit (game, team, direction) is over cap when more than max(cap_min, ceil(cap_share * n_tickets))
    distinct tickets carry at least one player leg in it. Exposure flag only."""
    attach_game_entities([l for t in tickets for l in t])
    n = len(tickets)
    cap = max(cap_min, math.ceil(cap_share * n))
    carriers = defaultdict(set)
    for ti, t in enumerate(tickets):
        for leg in t:
            u = leg_unit(leg)
            if u:
                carriers[u].add(ti)
    over = {"|".join(u): sorted(v) for u, v in carriers.items() if len(v) > cap}
    flagged = sorted({ti for v in over.values() for ti in v})
    return {"schema": SCHEMA_TEAM, "n_tickets": n, "cap_tickets_per_unit": cap,
            "units_over_cap": over, "tickets_flagged": flagged,
            "action": "SHADOW_FLAG_ONLY", "selection_effect": "none"}


def pair_cat(a: Tuple[str, str, str], b: Tuple[str, str, str]) -> str:
    if a[0] != b[0]:
        return "XG"                      # different games: independent (CLA-087)
    if a[1] != b[1]:
        return "OT"
    return "SS" if a[2] == b[2] else "SO"


def ticket_p_coupled(legs: Sequence[Dict]) -> Dict:
    """Second-order correction: P(i,j both hit) = p_i p_j + (r - 1) m_i m_j, so the ticket probability
    is multiplied by prod_pairs [1 + (r - 1) m_i m_j / (p_i p_j)]. Display only; never raises p_use."""
    p_ind = math.prod(l["p"] for l in legs)
    if not all("_game_entities" in l for l in legs):
        attach_game_entities(legs)
    adj = 1.0
    units = [(l, leg_unit(l)) for l in legs]
    for i in range(len(units)):
        for j in range(i + 1, len(units)):
            (li, ui), (lj, uj) = units[i], units[j]
            if ui is None or uj is None:
                continue
            c = pair_cat(ui, uj)
            if c == "XG":
                continue
            r = shrunk_r(li["sp"], c)
            mi, mj = 1 - li["p"], 1 - lj["p"]
            adj *= 1 + (r - 1) * mi * mj / (li["p"] * lj["p"])
    # The pairwise product is a second-order approximation; with many same-unit pairs it overshoots.
    return {"p_indep": round(p_ind, 6), "p_coupled": round(p_ind * adj, 6), "coupling_factor": round(adj, 5),
            "approx_reliable": 0.8 <= adj <= 1.25, "use": "AUDIT_DISPLAY_ONLY"}


def dabble16_v2(rows: Sequence[Dict], max_per_game: int = 2) -> Dict:
    """rows: {leg, sport, game, entity, team, direction ('over'|'under'), p_use, action}.
    OK legs only, NCAAB excluded, core sports only, highest p_use first, one leg per player,
    <= max_per_game per game, and no same-team opposite-direction pair (S762-6).
    Exactly 16 legs or NOT_BUILDABLE."""
    cand = [r for r in rows if r.get("action", "OK") == "OK" and r["sport"].lower() in CORE
            and r["sport"].lower() != "ncaab"]
    cand.sort(key=lambda r: -r["p_use"])
    picked: List[Dict] = []
    seen = set()
    per_game: Dict[str, List[Dict]] = defaultdict(list)
    rejected_so = 0
    for r in cand:
        if len(picked) == 16:
            break
        if r["entity"] in seen or len(per_game[r["game"]]) >= max_per_game:
            continue
        if any(o.get("team") == r.get("team") and o.get("direction") != r.get("direction") for o in per_game[r["game"]]):
            rejected_so += 1
            continue
        picked.append(r)
        seen.add(r["entity"])
        per_game[r["game"]].append(r)
    if len(picked) != 16:
        return {"schema": SCHEMA_DABBLE, "status": "NOT_BUILDABLE", "n_legs": 0, "legs": [],
                "rejected_same_team_opp_dir": rejected_so, "promotion_status": "SHADOW_ONLY"}
    return {"schema": SCHEMA_DABBLE, "status": "BUILT", "n_legs": 16, "legs": [r["leg"] for r in picked],
            "expected_hits": round(sum(r["p_use"] for r in picked), 3),
            "p_all16_indep": round(math.prod(r["p_use"] for r in picked), 5),
            "rejected_same_team_opp_dir": rejected_so, "promotion_status": "SHADOW_ONLY"}
