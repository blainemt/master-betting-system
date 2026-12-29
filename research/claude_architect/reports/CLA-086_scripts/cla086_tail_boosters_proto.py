"""CLA-086 prototype: NFL / NCAAF / MLB tail-total and alt-spread booster candidates.

NOT EXECUTED. Python was refused in the runner that wrote this file, so it is unrun and
untested. It is a precise statement of the rules in the CLA-086 report (sections 2.4, 7, 8, 9).

Pure functions only: no network, no database, no order or RFQ code. Inputs are plain dicts
that a caller builds from already-saved snapshots. Output rows follow schema "tail_booster/2".

Tables are (k_min, p_cal, p_lb), sorted by k_min descending. p_cal is the pooled hit rate,
p_lb the Wilson 95% lower bound, both measured in the report. Nothing above P_CAP is reported.
"""
import math

P_CAP = 0.98
SPEC = "cla086-v1"

# ---------------------------------------------------------------- NFL (7,504 games, 1999-2026)
NFL = {
    "TC": [(31, .9811, .9777), (28, .9717, .9678), (24, .9503, .9451), (21, .9291, .9231)],
    "TF": [(24, .9768, .9732), (21, .9575, .9527)],
    "SF": [(28, .9816, .9783), (24, .9623, .9577), (21, .9419, .9364)],
}
NFL_SD = {  # NO underdog wins by M.5+, by the favourite's spread band
    "0-3": [(24, .9702, .9631), (21, .9525, .9439)],
    "3.5-7": [(21, .9825, .9772), (17, .9654, .9582), (14, .9439, .9351)],
    "7.5+": [(17, .9801, .9724), (14, .9692, .9601), (10, .9516, .9405)],
}

# ---------------------------------------------------------------- NCAAF (311 games, 2026 only)
NCAAF = {
    "TC": [(35, .9904, .9720), (31, .9807, .9586), (28, .9646, .9378)],
    "TF": [(28, .9904, .9720), (24, .9614, .9338)],
    "SF": [(35, .9871, .9674), (31, .9743, .9501)],
}
NCAAF_SD = {"7.5+": [(14, .9718, .9298)]}  # no class at a spread of 7 or less

# ---------------------------------------------------------------- MLB (10,453 games, 2021-Aug 2025)
MLB_TC = {  # NO Over total+k by closing-total band
    "le7": [(11, .9853, .9745), (10, .9792, .9670), (9, .9658, .9510), (8, .9572, .9411)],
    "7.5-8": [(11, .9818, .9768), (10, .9758, .9702), (9, .9662, .9597), (8, .9514, .9438), (7, .9312, .9224)],
    "8.5-9": [(11, .9810, .9765), (10, .9739, .9687), (9, .9633, .9573), (8, .9493, .9424), (7, .9285, .9205)],
    "9.5-10": [(11, .9765, .9664), (10, .9659, .9542), (9, .9505, .9369)],
    "10.5+": [(11, .9674, .9484), (10, .9520, .9301)],
}
MLB_TF = {  # YES Over total-6
    "le7": [(6, .9743, .9611)], "7.5-8": [(6, .9665, .9600)],
    "8.5-9": [(6, .9411, .9337)], "9.5-10": [(6, .9424, .9279)], "10.5+": [],
}
MLB_SF = {  # NO favourite wins by M.5+ (absolute M), by favourite no-vig moneyline band
    "50-55": [(10, .9901, .9862), (9, .9799, .9747), (8, .9697, .9635), (7, .9586, .9516), (6, .9337, .9250)],
    "55-60": [(10, .9847, .9799), (9, .9771, .9715), (8, .9642, .9573), (7, .9468, .9386)],
    "60-65": [(10, .9807, .9739), (9, .9660, .9574), (8, .9523, .9424)],
    "65+": [(10, .9682, .9580), (9, .9541, .9422), (8, .9358, .9222)],
}
MLB_SD = {  # NO underdog wins by M.5+ (absolute M)
    "50-55": [(8, .9691, .9629), (7, .9575, .9503), (6, .9351, .9265)],
    "55-60": [(8, .9789, .9735), (7, .9705, .9642), (6, .9540, .9463), (5, .9338, .9249)],
    "60-65": [(8, .9873, .9815), (7, .9778, .9706), (6, .9660, .9574), (5, .9443, .9337)],
    "65+": [(8, .9872, .9800), (7, .9824, .9744), (6, .9743, .9650), (5, .9568, .9452)],
}

# ---------------------------------------------------------------- helpers

def offset_k(family, rung, total=None, fav_spread=None):
    """Offset of a half-point rung from the anchor (report section 2.4)."""
    f = math.floor(rung)
    if family == "TC":
        return f - total
    if family == "TF":
        return total - f
    if family == "SF":
        return f - fav_spread
    return f  # SD: absolute margin


def lookup(table, k, demote=0):
    """Largest tabled offset not above k; demote=1 takes the next class in."""
    rows = [r for r in table if k >= r[0]]
    if len(rows) <= demote:
        return None
    kmin, p, lb = rows[demote]
    return kmin, min(p, P_CAP), min(lb, P_CAP)


def tier_of(p_lb, postseason=False):
    t = "A" if p_lb >= 0.95 else "B" if p_lb >= 0.92 else None
    if postseason and t == "A":
        t = "B"
    return t


def price_checks(p_cal, quote, reasons):
    ceil_c = min(math.floor(p_cal * 100), 98)
    floor_c = ceil_c - 5
    ask_c = round(quote["ask"] * 100)
    if ask_c > ceil_c:
        reasons.append("H5_ask_above_ceiling")
    if ask_c < floor_c:
        reasons.append("H6_ask_below_floor")
    if quote.get("spread", 1) > 0.04 or quote.get("size", 0) < 5:
        reasons.append("H5_spread_or_size")
    return ceil_c, floor_c


def anchor_fresh(anchor, max_move):
    return anchor["age_min"] <= 30 and abs(anchor.get("move_since_capture", 0.0)) < max_move


def finish(sport, family, kmin, band, k, p_cal, p_lb, quote, reasons, postseason, prefer=False,
           class_before=None):
    tier = tier_of(p_lb, postseason)
    if tier is None:
        reasons.append("H7_lower_bound")
    price_checks(p_cal, quote, reasons)
    cid = f"{sport}-{family}{kmin}" + (f"-{band}" if band else "")
    return {"schema": "tail_booster/2", "spec_version": SPEC, "sport": sport, "family_code": family,
            "status": "READY" if not reasons else "BLOCKED", "veto_reasons": reasons,
            "offset_k": k, "class_id": cid, "class_before_demotion": class_before or cid,
            "tier": tier, "p_cal": p_cal, "p_lb": p_lb, "prefer": prefer,
            "hit_minus_ask": round(p_cal - quote["ask"], 4),
            "lambda": round((1 - p_cal) / math.log(1 / quote["ask"]), 2),
            "payout_lift": round(1 / quote["ask"], 3)}


def spread_band_nfl(s):
    return "0-3" if s <= 3 else "3.5-7" if s <= 7 else "7.5+"


# ---------------------------------------------------------------- football

def football_candidate(sport, family, rung, anchor, wx, qb, quote, minutes_to_start,
                       postseason=False, optout_known=True):
    """sport in {"NFL","NCAAF"}; family in {"TC","TF","SF","SD"}.

    anchor: {total, fav_spread, age_min, move_since_capture}
    wx:     {roof_state, wind_fc_mph, temp_fc_f}  (forecast values, never observed ones)
    qb:     {home, away, inactives_posted}  statuses CONFIRMED / EXPECTED / UNCERTAIN
    quote:  {ask, bid, spread, size}
    """
    reasons = []
    if minutes_to_start < 10:
        return {"status": "BLOCKED", "veto_reasons": ["H2_in_play_or_too_late"]}
    statuses = (qb.get("home"), qb.get("away"))
    if sport == "NFL":
        if minutes_to_start > 90 or not qb.get("inactives_posted") or any(s != "CONFIRMED" for s in statuses):
            return {"status": "PENDING_QB", "veto_reasons": ["H3"]}
    else:
        if minutes_to_start > 90 or "UNCERTAIN" in statuses or None in statuses:
            return {"status": "PENDING_QB", "veto_reasons": ["H3"]}
        if postseason and not optout_known:
            return {"status": "BLOCKED", "veto_reasons": ["H3_optouts_unknown"]}
    if not anchor_fresh(anchor, 1.0):
        return {"status": "PENDING_ANCHOR", "veto_reasons": ["H8"]}

    roof = wx.get("roof_state", "UNKNOWN")
    outdoor = roof in ("outdoor", "open")
    wind = wx.get("wind_fc_mph")
    temp = wx.get("temp_fc_f")
    if outdoor and wind is None:
        return {"status": "PENDING_ANCHOR", "veto_reasons": ["H8_no_forecast"]}
    w_hi = outdoor and wind >= 15
    cold = outdoor and temp is not None and 25 <= temp < 40
    if family == "TF" and (w_hi or roof == "UNKNOWN"):
        reasons.append("R1_floor_blocked_wind_or_unknown_roof")

    k = offset_k(family, rung, anchor["total"], anchor["fav_spread"])
    band = None
    if family == "SD":
        band = spread_band_nfl(anchor["fav_spread"])
        table = (NFL_SD if sport == "NFL" else NCAAF_SD).get(band, [])
    else:
        table = (NFL if sport == "NFL" else NCAAF)[family]
    base = lookup(table, k, 0)
    demote = 1 if (sport == "NFL" and family == "TC" and cold) else 0
    hit = lookup(table, k, demote)
    if hit is None:
        why = "H1_offset_below_minimum" if base is None else "DEMOTED_OUT"
        return {"status": "BLOCKED" if base is None else "DEMOTED_OUT",
                "veto_reasons": reasons + [why], "offset_k": k}
    kmin, p_cal, p_lb = hit
    before = f"{sport}-{family}{base[0]}" + (f"-{band}" if band else "")
    return finish(sport, family, kmin, band, k, p_cal, p_lb, quote, reasons, postseason,
                  prefer=bool(family == "TC" and w_hi), class_before=before)


# ---------------------------------------------------------------- MLB

def total_band(t):
    return "le7" if t <= 7 else "7.5-8" if t <= 8 else "8.5-9" if t <= 9 else "9.5-10" if t <= 10 else "10.5+"


def fav_band(p):
    return "50-55" if p < 0.55 else "55-60" if p < 0.60 else "60-65" if p < 0.65 else "65+"


def mlb_candidate(family, rung, anchor, ctx, sp, quote, minutes_to_start, postseason=False):
    """anchor: {total, fav_ml_novig, age_min, move_since_capture}
    ctx: {park_is_coors, roof_state, wind_out_fc_mph}
    sp:  {home, away} statuses; both must be CONFIRMED (lineup card).
    """
    reasons = []
    if postseason:
        return {"status": "BLOCKED", "veto_reasons": ["R9_no_postseason_table"]}
    if minutes_to_start < 10:
        return {"status": "BLOCKED", "veto_reasons": ["H2_in_play_or_too_late"]}
    if sp.get("home") != "CONFIRMED" or sp.get("away") != "CONFIRMED":
        return {"status": "PENDING_SP", "veto_reasons": ["H3"]}
    if not anchor_fresh(anchor, 0.5):
        return {"status": "PENDING_ANCHOR", "veto_reasons": ["H8"]}
    coors = bool(ctx.get("park_is_coors"))
    outdoor = ctx.get("roof_state") in ("outdoor", "open")
    wind_out = outdoor and (ctx.get("wind_out_fc_mph") or 0) >= 10
    demote = 0
    if family in ("TC", "TF"):
        band = total_band(anchor["total"])
        table = (MLB_TC if family == "TC" else MLB_TF)[band]
        k = offset_k(family, rung, anchor["total"])
        if family == "TF" and coors:
            reasons.append("R5_floor_blocked_coors")
        if family == "TC":
            demote = (1 if coors else 0) + (1 if wind_out else 0)
    else:
        band = fav_band(anchor["fav_ml_novig"])
        table = (MLB_SF if family == "SF" else MLB_SD)[band]
        k = math.floor(rung)
    base = lookup(table, k, 0)
    hit = lookup(table, k, demote)
    if hit is None:
        return {"status": "BLOCKED" if base is None else "DEMOTED_OUT",
                "veto_reasons": reasons + ["H1_offset_below_minimum" if base is None else "DEMOTED_OUT"],
                "offset_k": k}
    kmin, p_cal, p_lb = hit
    return finish("MLB", family, kmin, band, k, p_cal, p_lb, quote, reasons, False,
                  class_before=f"MLB-{family}{base[0]}-{band}")


# ---------------------------------------------------------------- ranking and exposure

GAME_CAP_USD = {"NFL": 15.0, "MLB": 15.0, "NCAAF": 10.0}
GAME_TICKET_CAP = {"NFL": 2, "MLB": 2, "NCAAF": 1}


def cap_room(c, ledger, ticket_stake_usd):
    """ledger: {game_id: {"stake_usd": float, "tickets": int}} for the slate."""
    used = ledger.get(c["game_id"], {"stake_usd": 0.0, "tickets": 0})
    return (used["stake_usd"] + ticket_stake_usd <= GAME_CAP_USD[c["sport"]]
            and used["tickets"] + 1 <= GAME_TICKET_CAP[c["sport"]])


def rank(cands, ticket_games=(), ticket_teams=(), ledger=None, ticket_stake_usd=5.0, min_block=0.85):
    """One booster per game, none on a game or team already on the ticket.

    A capped game is skipped for the next different game; an inner rung is never substituted.
    """
    ledger = ledger or {}
    ok = [c for c in cands if c.get("status") == "READY" and c["game_id"] not in ticket_games]
    ok.sort(key=lambda c: (c["tier"], -c["p_lb"], not c.get("prefer", False), c["lambda"]))
    out, games, teams, block = [], set(), set(ticket_teams), 1.0
    per_sport, mlb_dates, wind_pref = {}, {}, 0
    max_boosters = 2 if ticket_stake_usd > 10 else 4
    for c in ok:
        if c["game_id"] in games or c["home"] in teams or c["away"] in teams:
            continue
        if not cap_room(c, ledger, ticket_stake_usd):
            continue  # capped: move to a different game
        if per_sport.get(c["sport"], 0) >= max_boosters:
            continue
        if c["sport"] == "MLB" and mlb_dates.get(c["slate_date"], 0) >= 2:
            continue
        if c.get("prefer") and wind_pref >= 2:
            continue
        if block * c["p_lb"] < min_block:
            continue
        out.append(c)
        games.add(c["game_id"]); teams.update((c["home"], c["away"]))
        per_sport[c["sport"]] = per_sport.get(c["sport"], 0) + 1
        if c["sport"] == "MLB":
            mlb_dates[c["slate_date"]] = mlb_dates.get(c["slate_date"], 0) + 1
        wind_pref += 1 if c.get("prefer") else 0
        block *= c["p_lb"]
    return out
