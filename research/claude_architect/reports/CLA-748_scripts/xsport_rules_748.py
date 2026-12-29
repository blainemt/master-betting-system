"""CLA-748 cross-sport leg-rule prototype (spec cla748.xsport_leg_rules.v1).

Research/shadow only: log_only rows, never places, never alters a pool.
Standard library only. DESK-CHECKED, NOT EXECUTED (python3 was refused in the
runner); the jq programs in README.md are the reference.

Rules: XK4 (tight mid, sport tier), XK5 (*PROT >= 0.96, NBA/NFL), XK6 (one
leg per entity group), XK8 (shared-leg cap 2, no edge exemption), W748-RB
(opposing running-back rushing floors), XD3x (cross-sport Dabble 16).
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict

CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
TIER = {"nba": "tested", "nhl": "tested", "nfl": "spec", "ncaaf": "spec",
        "mlb": "spec", "ncaab": "excluded"}
PROT_SPORTS = {"nba", "nfl"}
MAX_WIDTH = 0.05
MID_CAP = 0.98
PROT_FLOOR = 0.96
SHARED_CAP = 2
DABBLE_LEGS = 16
DABBLE_FLOOR = 0.90

# Market families that count as the same entity for XK6.
# NFL: receptions / receiving yards / longest reception; MLB: K / outs / BF;
# NHL: points / goals / assists. Everything else: player id alone.
FAMILY = {
    "nfl": {"rec": "receiving", "recyds": "receiving", "longrec": "receiving",
            "rshyds": "rushing", "passyds": "passing"},
    "mlb": {"ks": "pitching", "outs": "pitching", "bf": "pitching"},
    "nhl": {"pts": "scoring", "goal": "scoring", "ast": "scoring"},
}


def tier(sport: str) -> str:
    return TIER.get(sport, "excluded")


def entity_group(leg: dict) -> str:
    """XK6 key. One leg per key per ticket or slip.

    Player legs key on sport + player id (all of a player's markets collapse,
    which is stricter than the family map; the family is kept for reporting).
    Team legs key on sport + game + market type so a total and a spread in one
    game stay separate (CLA-722 §3: total x spread independent).
    """
    sport = leg["sport"]
    if leg.get("player_id"):
        return f"{sport}:player:{leg['player_id']}"
    return f"{sport}:game:{leg['game_id']}:{leg.get('market_type', 'line')}"


def market_family(leg: dict) -> str | None:
    stat = (leg.get("stat") or "").lower()
    return FAMILY.get(leg["sport"], {}).get(stat)


def admit(leg: dict, floor: float, now_ts: float, max_age_s: float = 600) -> dict:
    """XK4 + XK5 for one leg on a fresh two-sided quote. Returns a shadow row."""
    reasons: list[str] = []
    sport = leg["sport"]
    bid, ask = leg.get("bid"), leg.get("ask")
    row = {"schema": "cla748.xsport.leg.v1", "sport": sport, "leg_id": leg["leg_id"],
           "entity_group": None, "market_family": None, "is_prot": bool(leg.get("is_prot")),
           "ask": ask, "bid": bid, "mid": None, "width": None, "quote_age_s": None,
           "tier": tier(sport), "decision": "VETO", "p_leg": None, "reasons": reasons,
           "model_edge_vs_ask": None, "lints": [], "action": "log_only", "y": None}
    if sport not in CORE:
        reasons.append("not_core_sport")
        return row
    row["entity_group"] = entity_group(leg)
    row["market_family"] = market_family(leg)
    if row["tier"] == "excluded":
        reasons.append("ncaab_excluded")
        return row
    if bid is None or ask is None:
        reasons.append("no_two_sided_quote")
        row["decision"] = "REREAD"
        return row
    age = now_ts - leg["quote_ts"]
    row["quote_age_s"] = age
    if age > max_age_s:
        reasons.append("stale_quote")
        row["decision"] = "REREAD"
        return row
    width = round(ask - bid, 4)          # round: 5c widths are floats (CLA-328 trap)
    mid = (ask + bid) / 2.0
    row["width"], row["mid"] = width, mid
    if leg.get("model_p") is not None:
        row["model_edge_vs_ask"] = leg["model_p"] - ask   # logged only (XK8: never a key)
    if width > MAX_WIDTH:
        reasons.append("wide_quote")
    if mid > MID_CAP or ask >= MID_CAP:
        reasons.append("98c_veto")
    if mid < floor:
        reasons.append("below_floor")
    player_yes = bool(leg.get("player_id")) and leg.get("side") == "yes"
    if player_yes:
        if sport not in PROT_SPORTS or not leg.get("is_prot"):
            reasons.append("yes_prop_not_prot")
        elif mid < PROT_FLOOR:
            reasons.append("prot_below_96")
    if player_yes is False and leg.get("player_id") and leg.get("side") == "no":
        reasons.append("player_no_ceiling_barred")
    if not reasons:
        row["decision"], row["p_leg"] = "ADMIT", mid
    return row


def _is_rb_rush_floor(leg: dict) -> bool:
    return (leg["sport"] in {"nfl", "ncaaf"} and leg.get("side") == "yes"
            and (leg.get("stat") or "").lower() == "rshyds" and leg.get("pos") == "RB")


def lint_ticket(legs: list[dict], wave_usage: Counter | None = None) -> dict:
    """XK6 (BLOCK), XK8 (BLOCK), W748-RB (WARN). legs are admitted shadow legs."""
    findings: list[dict] = []
    groups = Counter(entity_group(l) for l in legs)
    for g, n in groups.items():
        if n > 1:
            findings.append({"rule": "XK6", "level": "BLOCK", "entity_group": g, "n": n})
    usage = wave_usage or Counter()
    for l in legs:
        if usage[l["leg_id"]] + 1 > SHARED_CAP:
            findings.append({"rule": "XK8", "level": "BLOCK", "leg_id": l["leg_id"],
                             "tickets_after": usage[l["leg_id"]] + 1})
    rb_by_game: dict[str, set] = defaultdict(set)
    for l in legs:
        if _is_rb_rush_floor(l):
            rb_by_game[l["game_id"]].add(l.get("team"))
    for gid, teams in rb_by_game.items():
        if len(teams) >= 2:
            findings.append({"rule": "W748-RB", "level": "WARN", "game_id": gid})
    if any(l["sport"] == "ncaab" for l in legs):
        findings.append({"rule": "K1", "level": "BLOCK", "detail": "ncaab_leg"})
    p_mid = math.prod(l["p_leg"] for l in legs) if legs else None
    status = "BLOCK" if any(f["level"] == "BLOCK" for f in findings) else (
        "WARN" if findings else "PASS")
    return {"lint_status": status, "findings": findings, "p_ticket_mid": p_mid,
            "fair_multiple_mid": (1.0 / p_mid) if p_mid else None}


def build_dabble16_xsport(pool: list[dict], slate: str, floor: float = DABBLE_FLOOR) -> dict:
    """XD3x. pool: admitted-style legs for one date across core sports, each with
    sport, leg_id, game_id, mid (tight reference) and optional player_id.
    NHL legs must already be filtered to post-goalie-report quotes by the caller.
    Never returns a slip with fewer than 16 legs."""
    elig = [l for l in pool
            if l["sport"] in CORE and l["sport"] != "ncaab"
            and l.get("mid") is not None and l.get("width") is not None
            and l["width"] <= MAX_WIDTH and floor <= l["mid"] < MID_CAP]
    games = {l["game_id"] for l in elig}
    G = len(games)
    cap = max(3, math.ceil(DABBLE_LEGS / G)) if G else 0
    by_sport = Counter()
    for gid in games:
        sport = next(l["sport"] for l in elig if l["game_id"] == gid)
        by_sport[sport] += 1
    chosen: list[dict] = []
    seen_groups: set[str] = set()
    per_game: Counter = Counter()
    for l in sorted(elig, key=lambda x: (-x["mid"], x["leg_id"])):
        g = entity_group(l)
        if g in seen_groups or per_game[l["game_id"]] >= cap:
            continue
        chosen.append(l)
        seen_groups.add(g)
        per_game[l["game_id"]] += 1
        if len(chosen) == DABBLE_LEGS:
            break
    row = {"schema": "cla748.xsport.dabble16.v1", "slate": slate, "games_total": G,
           "games_by_sport": dict(by_sport), "game_cap": cap, "thin_slate": G <= 5,
           "eligible_players": len({entity_group(l) for l in elig}),
           "action": "log_only", "hits": None, "lints": []}
    if len(chosen) < DABBLE_LEGS:
        row.update({"status": "NO_SLIP", "legs": [], "min_mid": None, "reason": "supply"})
        return row
    if any(_is_rb_rush_floor(a) and _is_rb_rush_floor(b) and a["game_id"] == b["game_id"]
           and a.get("team") != b.get("team") for i, a in enumerate(chosen) for b in chosen[i + 1:]):
        row["lints"].append("W748-RB")
    row.update({"status": "SLIP", "legs": [l["leg_id"] for l in chosen],
                "min_mid": min(l["mid"] for l in chosen),
                "p_all16_indep": math.prod(l["mid"] for l in chosen)})
    return row


def validate(row: dict) -> list[str]:
    """Shadow-row validator (§9.2)."""
    errs: list[str] = []
    if row.get("action") != "log_only":
        errs.append("action")
    if row.get("schema") == "cla748.xsport.leg.v1":
        if row["sport"] not in CORE:
            errs.append("sport")
        if (row["p_leg"] is not None) != (row["decision"] == "ADMIT"):
            errs.append("p_leg_iff_admit")
        if row["decision"] == "ADMIT" and row["is_prot"] and row["mid"] < PROT_FLOOR:
            errs.append("prot_floor")
        if row["decision"] == "ADMIT" and row["sport"] == "ncaab":
            errs.append("ncaab")
    if row.get("schema") == "cla748.xsport.dabble16.v1" and row.get("status") == "SLIP":
        if len(row["legs"]) != DABBLE_LEGS or len(set(row["legs"])) != DABBLE_LEGS:
            errs.append("dabble16")
    return errs
