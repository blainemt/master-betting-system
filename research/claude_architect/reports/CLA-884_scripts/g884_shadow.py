"""CLA-884 shadow gate (G884): phase, clock, live-state, news and sharp checks on top of
the CLA-798 bet-check shadow.

NOT EXECUTED. Python is refused in the research runner, so this file was written against
the inline jq passes whose outputs sit beside it (p1..p11). Run the acceptance checks at
the bottom once before relying on it. Shadow only: it returns flags and never blocks.

Times are epoch seconds. A leg dict needs: ask, cls (CLA-798 class), and any of
start, tip, sharp_commence, espn_start, espn_in_progress, live_p, quoted_state_at,
sharp_p, sharp_age_min, is_player.
"""

FEE = 0.07
IN_PLAY_H = -0.030  # pooled, shrunk (k=50) over 245 pre-holdout in-play legs, Dec 23-26
CLASS_H = {"PROT_YES_SUB96": -0.0559, "NCAAB": -0.0275}  # CLA-798 pregame class haircuts

CLOCK_SPREAD_MAX_MIN = 15
START_GUARD_MIN = 15
STATE_AGE_MAX_S = 60
SHARP_AGE_MAX_MIN = 20
SHARP_RICH = 0.05
NEWS_WINDOW_MIN = 360
LIVE_MAX_LEGS = 26
EFF_BLOCK = 0.50
TARGET_REACH_MIN = 0.5
SHARP_MIN_LEGS = 5


def mult_from_price(p):
    """Fill multiple (payout / all-in stake) for a quoted combo price p."""
    return 1.0 / (p * (1.0 + FEE * (1.0 - p)))


def price_from_mult(fm):
    """Inverse of mult_from_price (smaller root of the quadratic)."""
    a = 1.0 + FEE
    return (a - (a * a - 4.0 * FEE / fm) ** 0.5) / (2.0 * FEE)


def leg_gate(leg, now):
    clocks = [c for c in (leg.get("start"), leg.get("tip"), leg.get("sharp_commence"), leg.get("espn_start")) if c]
    if not clocks:
        return {"phase_eff": "unknown", "lead_min": None, "clock_spread_min": None,
                "sharp_ok": False, "cal_p": leg["ask"], "flags": ["NO_CLOCK"]}
    flags = []
    t0 = min(clocks)
    spread = (max(clocks) - t0) / 60.0
    lead = int((t0 - now) // 60)
    live = lead < 0 or leg.get("espn_in_progress") is True
    if spread > CLOCK_SPREAD_MAX_MIN:
        flags.append("CLOCK_CONFLICT")
    if 0 <= lead < START_GUARD_MIN:
        flags.append("START_GUARD")
    if live:
        flags.append("LIVE_LEG")
        if leg.get("live_p") is None:
            flags.append("LIVE_NO_LIVE_P")
        qs = leg.get("quoted_state_at")
        if qs is None or now - qs > STATE_AGE_MAX_S:
            flags.append("LIVE_STATE_STALE")
        if leg["cls"].startswith("PROT_YES"):
            flags.append("LIVE_PROT_YES")
    sp, sa = leg.get("sharp_p"), leg.get("sharp_age_min")
    sharp_ok = sp is not None and sa is not None and sa <= SHARP_AGE_MAX_MIN and not live
    if sp is not None and not sharp_ok:
        flags.append("SHARP_STALE")
    if sharp_ok and leg["ask"] - sp >= SHARP_RICH:
        flags.append("SHARP_ASK_RICH")
    if leg.get("is_player") and lead > NEWS_WINDOW_MIN:
        flags.append("NEWS_WINDOW_OPEN")
    h = IN_PLAY_H if live else CLASS_H.get(leg["cls"], 0.0)
    return {"phase_eff": "live" if live else "pregame", "lead_min": lead, "clock_spread_min": spread,
            "sharp_ok": sharp_ok, "cal_p": min(0.995, max(0.01, leg["ask"] + h)), "flags": flags}


def ticket_gate(legs, gates, quote_price=None, target=None):
    n = len(legs)
    n_live = sum(1 for g in gates if g["phase_eff"] == "live")
    phase = "pregame" if n_live == 0 else ("all_live" if n_live == n else "mixed")
    flags = []
    if phase == "mixed":
        flags.append("MIXED_PHASE")
    if phase == "all_live" and n > LIVE_MAX_LEGS:
        flags.append("LIVE_LONG_TICKET")
    ask_joint = cal_joint = r_sharp = 1.0
    k = 0
    for leg, g in zip(legs, gates):
        ask_joint *= leg["ask"]
        cal_joint *= g["cal_p"]
        if g.get("sharp_ok"):
            r_sharp *= leg["sharp_p"] / leg["ask"]
            k += 1
    out = {"ticket_phase": phase, "n_live": n_live, "ask_joint": ask_joint, "cal_joint_live": cal_joint,
           "r_sharp": r_sharp if k >= SHARP_MIN_LEGS else None, "flags": flags}
    if quote_price:
        fm = mult_from_price(quote_price)
        eff = fm * ask_joint
        out.update({
            "quote_price": quote_price, "tick": round(quote_price * 10000), "fill_mult": fm, "eff": eff,
            "fee_factor": 1.0 / (1.0 + FEE * (1.0 - quote_price)), "maker_ratio": ask_joint / quote_price,
            "eff_sharp": eff * r_sharp if k >= SHARP_MIN_LEGS else None,
            "ev_cal": fm * cal_joint - 1.0,
            "target_reach": (fm / target) if target else None,
        })
        if eff < EFF_BLOCK:
            flags.append("EFF_BLOCK")
        if target and fm / target < TARGET_REACH_MIN:
            flags.append("TARGET_UNREACHABLE")
    return out


def wave_gate(tickets):
    """tickets: list of dicts {tag, n, tick, fill_mult, keys: set of 'ticker|side', live_keys: set}."""
    shared = set.intersection(*[t["keys"] for t in tickets]) if tickets else set()
    live = set().union(*[t["live_keys"] for t in tickets]) if tickets else set()
    same_tick, dominated = [], []
    for a in tickets:
        for b in tickets:
            if a["tag"] == b["tag"]:
                continue
            if a.get("tick") is not None and a.get("tick") == b.get("tick") and a["n"] > b["n"]:
                same_tick.append([a["tag"], b["tag"]])
            if b["n"] <= a["n"] and b["fill_mult"] >= a["fill_mult"] and (b["n"] < a["n"] or b["fill_mult"] > a["fill_mult"]):
                dominated.append({"tag": a["tag"], "by": b["tag"]})
                break
    return {"legs_on_all": len(shared), "shared_live": len(shared & live),
            "same_tick_rungs": same_tick, "dominated_rungs": dominated}


def _self_test():
    assert abs(mult_from_price(0.0019) - 491.95) < 0.02
    assert abs(mult_from_price(0.0017) - 549.81) < 0.02
    assert round(price_from_mult(934.62) * 10000) == 10
    now = 1_000_000
    pre = {"ask": 0.92, "cls": "GAME_NO", "start": now + 3600, "sharp_commence": now + 3600}
    g = leg_gate(pre, now)
    assert g["phase_eff"] == "pregame" and g["flags"] == []
    conflict = {"ask": 0.80, "cls": "GAME_NO", "start": now + 3600 + 170 * 60, "sharp_commence": now + 3600}
    assert "CLOCK_CONFLICT" in leg_gate(conflict, now)["flags"]
    live = {"ask": 0.92, "cls": "PROT_YES_SUB96", "start": now - 1800}
    f = leg_gate(live, now)["flags"]
    assert "LIVE_LEG" in f and "LIVE_NO_LIVE_P" in f and "LIVE_PROT_YES" in f and "LIVE_STATE_STALE" in f
    legs = [pre, live]
    t = ticket_gate(legs, [leg_gate(x, now) for x in legs], quote_price=0.5, target=100)
    assert t["ticket_phase"] == "mixed" and "MIXED_PHASE" in t["flags"] and "TARGET_UNREACHABLE" in t["flags"]
    print("ok")


if __name__ == "__main__":
    _self_test()
