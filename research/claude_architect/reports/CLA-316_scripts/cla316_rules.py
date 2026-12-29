#!/usr/bin/env python3
"""CLA-316 leg-selection rule engine for NFL-05 (opponent blitz rate and QB response).

Research prototype. It opens no database, makes no network or trading call, and changes no ticket:
while PROMOTED is False every blitz finding is level SHADOW or INFO and `action` stays "NONE".
The caps and standing-order checks are reported as PROPOSED_VETO so a reviewer can see what would bind.
"""
from collections import Counter, defaultdict

SCHEMA = "cla316.nfl05.rules.v1"
PROMOTED = False
CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
LIVE_TICKET_BLOCKED = {"NCAAB"}                      # standing order: no CBB legs on live tickets
CFG = {
    "MAX_YES_PER_QB_CLUSTER_PER_TICKET": 3,          # carried from CLA-312; blitz gives no reason to change it
    "MAX_LEGS_PER_PLAYER_PER_TICKET": 1,
    "MAX_CLUSTER_SHARE_OF_LADDER": 0.5,
    "DABBLE_LEGS": 16,
    "DABBLE_MAX_PER_CLUSTER": 2,
    "HI_BLITZ_RANK": 0.90, "HI_BLITZ_RATE": 0.33, "LO_BLITZ_RATE": 0.21,
    "HI_PRESSURE_RANK": 2.0 / 3.0,
    "MIN_DEF_GAMES": 4, "MIN_COVERAGE": 0.95,
}
PASS_FAMILIES = {"QB_PASS_FLOOR", "RECV_FLOOR"}
PLAYER_FAMILIES = {"QB_PASS_FLOOR", "RECV_FLOOR", "RB_RUSH_FLOOR", "PLAYER_NO_CEILING"}


def tercile(rank):
    if rank is None or rank != rank:
        return None
    return "lo" if rank < 1 / 3 else ("mid" if rank < 2 / 3 else "hi")


def blitz_context(row):
    """row: one line of tg_features (offence team in one game) or None."""
    if not row or row.get("r5") is None or row.get("r5") != row.get("r5"):
        return {"status": "NO_CHARTING", "blitz_bucket": None, "pressure_bucket": None}
    if row.get("n_hist", 0) < CFG["MIN_DEF_GAMES"] or (row.get("cov") or 0) < CFG["MIN_COVERAGE"]:
        return {"status": "THIN_CHARTING", "blitz_bucket": None, "pressure_bucket": None}
    return {"status": "OK_CHARTED", "r5": row["r5"], "r5_rank": row.get("r5_rank"), "prs_rank": row.get("prs_rank"),
            "blitz_bucket": tercile(row.get("r5_rank")), "pressure_bucket": tercile(row.get("prs_rank")),
            "hi_blitz_extreme": bool((row.get("r5_rank") is not None and row["r5_rank"] == row["r5_rank"]
                                      and row["r5_rank"] >= CFG["HI_BLITZ_RANK"]) or row["r5"] >= CFG["HI_BLITZ_RATE"]),
            "lo_blitz_extreme": bool(row["r5"] <= CFG["LO_BLITZ_RATE"])}


def cluster_key(leg):
    """Legs behind one quarterback: same game, same offence."""
    return f'{leg["game"]}|{leg["team"]}' if leg.get("team") else None


def evaluate_leg(leg, ctx, prob_floor=0.90):
    """leg keys: sport, family, side, ticker, player, game, team, p (leg probability, already min(model, mid)),
    listed_qb, priced_qb, placed_after_kickoff.  Returns a list of findings."""
    f = []
    sport = leg.get("sport", "NFL")
    if sport not in CORE_SPORTS:
        f.append(("SPORT_NOT_CORE", "PROPOSED_VETO", "only the six core sports are allowed"))
    if sport in LIVE_TICKET_BLOCKED and leg.get("live_ticket", True):
        f.append(("NCAAB_LIVE_BLOCK", "PROPOSED_VETO", "no NCAAB legs on live tickets"))
    fam = leg.get("family")
    if fam in PLAYER_FAMILIES and leg.get("side", "yes") == "yes" and "PROT" not in (leg.get("ticker") or ""):
        f.append(("PROT_REQUIRED", "PROPOSED_VETO", "YES player prop must be a *PROT market"))
    if leg.get("p") is None or leg["p"] < prob_floor:
        f.append(("BELOW_PROB_FLOOR", "PROPOSED_VETO", f'leg probability under {prob_floor:.2f}; blitz context never lifts it'))
    if leg.get("placed_after_kickoff"):
        f.append(("IN_GAME", "PROPOSED_VETO", "pre-game features do not apply to a leg bought after kickoff"))
    if fam in PASS_FAMILIES | {"RB_RUSH_FLOOR"} and leg.get("listed_qb") and leg.get("priced_qb") \
            and leg["listed_qb"] != leg["priced_qb"]:
        f.append(("STARTER_CHANGED", "PROPOSED_VETO", "listed starter differs from the one the probability was built on; re-price"))
    if sport != "NFL":
        return f
    st = ctx.get("status")
    if st != "OK_CHARTED":
        f.append(("BLITZ_" + str(st), "INFO", "no usable charted blitz data; caps still apply"))
        return f
    f.append(("BLITZ_CONTEXT", "INFO", f'blitz {ctx["blitz_bucket"]}, pressure {ctx["pressure_bucket"]}'))
    if fam == "RB_RUSH_FLOOR" and ctx["hi_blitz_extreme"]:
        f.append(("S1_RUSH_FLOOR_VS_HI_BLITZ", "SHADOW", "lead under forward test; tie-break against this leg only"))
    if fam == "RB_RUSH_FLOOR" and ctx["lo_blitz_extreme"]:
        f.append(("S1B_RUSH_FLOOR_VS_LO_BLITZ", "SHADOW", "lead under forward test; tie-break for this leg only"))
    if fam in PASS_FAMILIES and ctx.get("prs_rank") is not None and ctx["prs_rank"] == ctx["prs_rank"] \
            and ctx["prs_rank"] >= CFG["HI_PRESSURE_RANK"]:
        f.append(("S2_PASS_FLOOR_VS_HI_PRESSURE", "SHADOW", "soft lead; tie-break against this leg only"))
    return f


def evaluate_ticket(legs):
    """Ticket-level caps and separation. Returns findings as (rule, level, detail)."""
    f = []
    cl = Counter(cluster_key(l) for l in legs if l.get("family") in PASS_FAMILIES and l.get("side", "yes") == "yes")
    for k, n in cl.items():
        if k and n > CFG["MAX_YES_PER_QB_CLUSTER_PER_TICKET"]:
            f.append(("CAP_QB_CLUSTER", "PROPOSED_VETO", f"{n} YES passing legs behind one quarterback ({k})"))
    pl = Counter((l.get("game"), l.get("player")) for l in legs if l.get("player"))
    for k, n in pl.items():
        if n > CFG["MAX_LEGS_PER_PLAYER_PER_TICKET"]:
            f.append(("CAP_PLAYER", "PROPOSED_VETO", f"{n} legs on {k[1]}"))
    pass_games = {l["game"] for l in legs if l.get("family") in PASS_FAMILIES}
    for l in legs:
        if l.get("family") == "GAME_TAIL_NO_OVER" and l.get("game") in pass_games:
            f.append(("SEP_NO_OVER_SAME_GAME", "PROPOSED_VETO", f'NO-Over booster shares {l["game"]} with passing floors'))
    return f


def evaluate_ladder(tickets):
    """tickets: list of {"label", "stake_usd", "legs"}.  Cluster share across the ladder and dollars exposed."""
    n = len(tickets)
    on, usd = defaultdict(int), defaultdict(float)
    for t in tickets:
        for k in {cluster_key(l) for l in t["legs"] if l.get("family") in PLAYER_FAMILIES and cluster_key(l)}:
            on[k] += 1
            usd[k] += float(t["stake_usd"])
    out = []
    for k in on:
        share = on[k] / n
        out.append({"cluster": k, "tickets": on[k], "share": round(share, 3), "stake_exposed_usd": round(usd[k], 2),
                    "binds": bool(n >= 2 and share > CFG["MAX_CLUSTER_SHARE_OF_LADDER"])})
    return sorted(out, key=lambda r: -r["share"])


def pick_replacement(blocked_leg, candidates, used_players=(), full_clusters=()):
    """Switch players, never tighten: the replacement is the highest-probability candidate on a different player
    whose cluster is not full. A tighter rung on the blocked player is never returned."""
    ok = [c for c in candidates
          if c.get("player") != blocked_leg.get("player") and c.get("player") not in used_players
          and cluster_key(c) not in full_clusters]
    if not ok:
        return None
    shadow_against = {"S1_RUSH_FLOOR_VS_HI_BLITZ", "S2_PASS_FLOOR_VS_HI_PRESSURE"}
    return sorted(ok, key=lambda c: (-round(c["p"], 2), len(shadow_against & set(c.get("shadow_flags", ()))), -c["p"]))[0]


def dabble_check(legs):
    f = []
    if len(legs) != CFG["DABBLE_LEGS"]:
        f.append(("DABBLE_NOT_16", "PROPOSED_VETO", f"slip has {len(legs)} legs; it must have exactly 16"))
    cl = Counter(cluster_key(l) for l in legs if l.get("family") in PLAYER_FAMILIES and cluster_key(l))
    for k, n in cl.items():
        if n > CFG["DABBLE_MAX_PER_CLUSTER"]:
            f.append(("DABBLE_CLUSTER_CAP", "PROPOSED_VETO", f"{n} legs behind one quarterback ({k})"))
    return f


def shadow_row(leg, ctx, findings, generated_at_utc):
    blitz = [r for r, lvl, _ in findings if lvl == "SHADOW"]
    return {"schema_version": SCHEMA, "feature_set": "nfl05_blitz_rules", "generated_at_utc": generated_at_utc,
            "sport": leg.get("sport", "NFL"), "game": leg.get("game"), "team": leg.get("team"), "player": leg.get("player"),
            "ticker": leg.get("ticker"), "side": leg.get("side", "yes"), "family": leg.get("family"), "p_leg": leg.get("p"),
            "charting_status": ctx.get("status"), "def_rush5_rate": ctx.get("r5"), "def_rush5_rank": ctx.get("r5_rank"),
            "def_pressure_rank": ctx.get("prs_rank"), "blitz_bucket": ctx.get("blitz_bucket"),
            "pressure_bucket": ctx.get("pressure_bucket"), "shadow_flags": blitz,
            "proposed_vetoes": [r for r, lvl, _ in findings if lvl == "PROPOSED_VETO"],
            "cluster": cluster_key(leg), "promoted": PROMOTED, "action": "NONE", "leg_adjust_pp": 0.0,
            "max_stake_change_usd": 0.0}
