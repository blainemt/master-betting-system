# Verbatim copy of the CLA-457 report section 6.3 prototype (unexecuted there), run here for parity.
# cla457_practical_rule_audit.py — shadow audit for the practical-rule post-mortem (CLA-457).
# Pure function; no network, no database, no orders. Unexecuted in the CLA-457 runner.
import math
from collections import Counter, defaultdict

PROT_TWIN_FAMILIES = {
    "KXNBA3PT", "KXNBAAST", "KXNBAPRA", "KXNBAPTS", "KXNBAREB",
    "KXNFLPASSYDS", "KXNFLPASSTDS", "KXNFLREC", "KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLTD",
}
TEAM_UNITS = ("spread", "game_total", "team_total", "moneyline", "ml", "total")

def series_of(ticker):
    return ticker.split("-")[0]

def is_player_unit(unit):
    part = unit.split("|")[1] if "|" in unit else unit
    return not part.startswith(TEAM_UNITS)

def audit_ticket(ticket, wave_copies=None, wave_size=1, p_clean_floor=0.35, fair_cap=100.0):
    legs = ticket["legs"]
    reasons = []
    if ticket.get("protected_picks") is not True:
        reasons.append("BLOCK_PROTECTED_PICKS_UNKNOWN")
    for lg in legs:
        ser = series_of(lg["ticker"])
        if lg["cls"] == "STD_PROP_YES" and lg["side"] == "yes" and ser in PROT_TWIN_FAMILIES:
            reasons.append("BLOCK_STD_YES_PROT_TWIN:" + lg["ticker"])
        if lg["cls"] == "PROT_FLOOR_YES" and lg.get("ask") is not None and lg["ask"] < 0.96:
            reasons.append("WARN_PROT_LT96_NOT_CORE:" + lg["ticker"])
    units = Counter(lg["unit"] for lg in legs)
    dup_units = sorted(u for u, n in units.items() if n > 1 and is_player_unit(u))
    reasons += ["BLOCK_PLAYER_DUP:" + u for u in dup_units]
    asks = [lg["ask"] for lg in legs if lg.get("ask") is not None]
    mids = [(lg["bid"] + lg["ask"]) / 2 for lg in legs if lg.get("ask") is not None and lg.get("bid") is not None]
    priced = len(asks) == len(legs)
    fair_mult = (1.0 / math.prod(asks)) if priced and asks else None
    p_clean_mid = math.prod(mids) if len(mids) == len(legs) and mids else None
    exp_miss_mid = sum(1 - m for m in mids) if len(mids) == len(legs) else None
    if p_clean_mid is None:
        reasons.append("WARN_UNPRICED_LEG")
    elif p_clean_mid < p_clean_floor:
        reasons.append("WARN_EXP_MISS_BUDGET")
    fill_eff = None
    if fair_mult is not None:
        fill_eff = math.exp(-0.33 * max(0.0, math.log(fair_mult / fair_cap)))
        if fair_mult > fair_cap:
            reasons.append("WARN_FILL_HAIRCUT")
    cap = max(1, math.floor(0.4 * wave_size))
    if wave_copies:
        reasons += ["WARN_WAVE_REUSE:" + lg["ticker"] for lg in legs if wave_copies.get(lg["ticker"], 0) > cap]
    games = defaultdict(int)
    for lg in legs:
        games[lg["game"]] += 1
    verdict = "BLOCK" if any(r.startswith("BLOCK") for r in reasons) else ("WARN" if reasons else "PASS")
    return {
        "schema": "cla457.practical_rule.postmortem.v1",
        "ticket": ticket.get("ticket"), "label": ticket.get("label"), "slate_date": ticket.get("slate_date"),
        "n_legs": len(legs), "n_games": len(games), "max_legs_per_game": max(games.values()) if games else 0,
        "n_player_dup_legs": sum(units[u] - 1 for u in dup_units),
        "n_std_yes_prot_twin": sum(1 for r in reasons if r.startswith("BLOCK_STD_YES")),
        "n_prot_lt96": sum(1 for r in reasons if r.startswith("WARN_PROT_LT96")),
        "n_pad985": sum(1 for a in asks if a >= 0.985),
        "fair_mult_ask": fair_mult, "p_clean_mid": p_clean_mid, "exp_miss_mid": exp_miss_mid,
        "pred_fill_eff": fill_eff,
        "dollars_back_per_1_at_mid": (fill_eff * fair_mult * p_clean_mid) if None not in (fill_eff, fair_mult, p_clean_mid) else None,
        "protected_picks": ticket.get("protected_picks"),
        "reasons": reasons, "verdict": verdict, "shadow_only": True,
    }
