"""LC-1 live cushion evaluator (CLA-124 prototype, version lc1_v2_2026-12-26).

STATUS: written, NOT executed. Python is refused in the Claude Architect
parallel runner, so this file has never been run. Treat it as reviewed
pseudocode until ticket C2 in the CLA-124 report adds a unit test.

Research / shadow use only. It places nothing, requests nothing and reads no
database. Tables live in lc1_tables.json beside this file.

Conventions (report section 2)
------------------------------
rem     regulation seconds left. Overtime states are rejected.
slack   NO legs: the largest remaining count the leg survives.
        Total "NO Over X.5": floor(X.5) - current total.
        Player "NO L+": L - 1 - banked.
need    YES Over X.5: floor(X.5) + 1 - current total.
NO legs use the EARLIER mark (smallest mark >= rem). YES legs use the LATER
mark (largest mark <= rem). Before the first mark there is no rule.
Tier A values in the tables already include one shock.
"""

import json
import os
from math import floor

_HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(_HERE, "lc1_tables.json")) as _f:
    T = json.load(_f)

VERSION = T["version"]
CORE = set(T["sports"])


def earlier_mark(table, rem):
    marks = [int(m) for m in table if int(m) >= rem]
    return min(marks) if marks else None


def later_mark(table, rem):
    first = max(int(m) for m in table)
    if rem > first:
        return None
    marks = [int(m) for m in table if int(m) <= rem]
    return max(marks) if marks else None


def band_index(edges, value):
    i = 0
    for k, e in enumerate(edges):
        if value >= e:
            i = k
    return i


def mlb_state(margin):
    if margin == 0:
        return 0
    if margin == 1:
        return 1
    if margin >= 2:
        return 2
    return 3 if margin >= -2 else 4


def _cell(table, key, idx):
    v = table[str(key)]
    return v[idx] if isinstance(v, list) else v


def game_leg(sport, leg_class, line, st):
    """Return dict(cushion, a_min, b_min, mark, band) or None when no rule."""
    cfg = T.get(sport)
    if not cfg:
        return None  # NFL and anything without a table
    total = st["home"] + st["away"]
    margin = st["home"] - st["away"]
    if sport == "mlb":
        mark = st.get("inning_done")
        if mark not in (5, 6, 7, 8):
            return None
        band = mlb_state(margin)
    else:
        mark = None
        if sport == "nba":
            band = band_index(cfg["margin_edges"], abs(margin))
        elif sport == "ncaab":
            band = band_index(cfg["margin_edges"], abs(margin))
        elif sport == "nhl":
            band = min(abs(margin), 3)
        else:
            band = 0
    rem = st.get("rem")

    if leg_class == "total_no" and "total_no_A" in cfg:
        m = mark if sport == "mlb" else earlier_mark(cfg["total_no_A"], rem)
        if m is None:
            return None
        return {"cushion": floor(line) - total, "a_min": _cell(cfg["total_no_A"], m, band),
                "b_min": _cell(cfg["total_no_B"], m, band), "mark": m, "band": band}
    if leg_class == "team_total_no" and "team_total_no_A" in cfg:
        m = earlier_mark(cfg["team_total_no_A"], rem)
        if m is None:
            return None
        return {"cushion": floor(line) - st[st["team"]], "a_min": cfg["team_total_no_A"][str(m)],
                "b_min": None, "mark": m, "band": band}
    if leg_class == "total_yes" and "total_yes_A" in cfg:
        m = later_mark(cfg["total_yes_A"], rem)
        if m is None:
            return None
        need = floor(line) + 1 - total
        if need <= 0:
            return None  # decided leg: no payout, do not emit
        # cushion is expressed so that cushion >= a_min means "qualifies"
        return {"cushion": cfg["total_yes_A"][str(m)] - need, "a_min": 0, "b_min": None,
                "mark": m, "band": band, "need": need}
    if leg_class == "leader_wins" and "leader_B" in cfg:
        m = mark if sport == "mlb" else earlier_mark(cfg["leader_B"], rem)
        if m is None or str(m) not in cfg["leader_B"]:
            return None
        # Tier B only: a_min None means the leg can never be Tier A
        return {"cushion": abs(margin), "a_min": None, "b_min": cfg["leader_B"][str(m)],
                "mark": m, "band": band}
    return None


def player_no(sport, stat, rung, banked, prior_rate, checkpoint):
    """NO ceiling "NO rung+". checkpoint is the index of the last COMPLETED
    checkpoint (NBA 0..2, NHL 0..4) or None. prior_rate needs 10+ prior games."""
    if checkpoint is None or prior_rate is None:
        return None
    cfg = T["nba_players"] if sport == "nba" else T["nhl_players"] if sport == "nhl" else None
    if not cfg or stat not in cfg:
        return None
    tab = cfg[stat]
    if tab["band"] == "mu_rem":
        s = cfg["share"][stat][checkpoint]
        value = (1 - s) * (8 * prior_rate + banked) / (8 + s)
    else:
        value = prior_rate
    i = band_index(tab["edges"], value)
    out = {"cushion": rung - 1 - banked, "a_min": tab["A"][checkpoint][i], "b_min": None,
           "mark": checkpoint, "band": i, "mu_rem": value}
    if tab.get("tier_cap") == "B":
        out["b_min"], out["a_min"] = out["a_min"], None
    return out


def evaluate(leg, st):
    """leg: sport, leg_class, side, line, is_player, stat, rung, series.
    st: rem, home, away, team, inning_done, overtime, state_age_s, banked,
    prior_rate, checkpoint, no_ask. Returns a partial shadow row."""
    sport = leg["sport"]
    row = {"version": VERSION, "sport": sport, "leg_class": leg.get("leg_class"),
           "tier": None, "reasons": [], "model_p": None}
    if sport not in CORE:
        row["reasons"].append("sport_out_of_scope")
        return row
    if leg.get("is_player") and leg["side"] == "yes":
        if not str(leg.get("series", "")).endswith("PROT"):
            row["reasons"].append("yes_player_prop_must_be_PROT")
        row["reasons"].append("no_live_yes_floor_class")
        return row
    if st.get("overtime"):
        row["reasons"].append("overtime_blackout")
        return row
    if st.get("state_age_s", 0) > 60:
        row["reasons"].append("stale_state")
        return row

    if leg.get("is_player"):
        res = player_no(sport, leg["stat"], leg["rung"], st["banked"],
                        st.get("prior_rate"), st.get("checkpoint"))
    else:
        res = game_leg(sport, leg["leg_class"], leg["line"], st)
    if res is None:
        row["reasons"].append("no_rule_for_class_or_time")
        return row
    row.update(res)
    c = res["cushion"]
    if res["a_min"] is not None and c >= res["a_min"]:
        row["tier"] = "A"
    elif res["b_min"] is not None and c >= res["b_min"]:
        row["tier"] = "B"
    else:
        row["reasons"].append("cushion_below_table")

    ask = st.get("no_ask") if leg["side"] == "no" else st.get("yes_ask")
    if row["tier"] == "A" and ask is not None:
        if ask >= 1.0:
            row["tier"] = None
            row["reasons"].append("decided_leg_no_payout")
        elif ask <= 0.96:
            row["tier"] = None
            row["reasons"].append("feed_suspect_cheap_tier_a")
    if T.get(sport, {}) and T[sport].get("shadow_only") and row["tier"] == "A":
        row["reasons"].append("sport_shadow_only")
    return row


def pick_ceiling(candidates, capped):
    """Exposure rule. candidates: dicts {player, rung, tier, surplus}, any
    order. capped: set of (player, rung) at their exposure cap. A capped rung
    is skipped, and so is every rung on the same player that is tighter
    (lower) than a capped rung. The pick then comes from another player, or
    from a looser rung on the same player. It never drops to a tighter rung."""
    capped_by_player = {}
    for player, rung in capped:
        capped_by_player.setdefault(player, []).append(rung)
    ok = []
    for c in candidates:
        if c["tier"] != "A" or (c["player"], c["rung"]) in capped:
            continue
        if any(c["rung"] < r for r in capped_by_player.get(c["player"], [])):
            continue
        ok.append(c)
    return max(ok, key=lambda c: c["surplus"]) if ok else None
