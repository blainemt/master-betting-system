"""CLA-389 reference port: harvest-coverage leg rules C1-C5 (shadow only).

NOT EXECUTED: python3 was refused in the runner that wrote this. The jq programs in
README.md produced every number in the report. Standard library only. This module never
places bets, sends RFQs or edits production code. It only annotates copies of legs.
"""
import math

LN_NEEDED = {100: math.log(100), 250: math.log(250), 500: math.log(500), 1000: math.log(1000)}
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}


def band(p):
    for cut in (0.96, 0.93, 0.90, 0.85):
        if p >= cut:
            return str(int(round(cut * 100)))
    return "lt85"


def flag_asof(flag_hist, sport, slate):
    """flag_hist: rows {d, sp, under, nocov}. Latest run date <= slate, else None."""
    rows = [r for r in flag_hist if r["sp"] == sport and r["d"] <= slate]
    if not rows:
        return None
    r = max(rows, key=lambda x: x["d"])
    if r.get("nocov"):
        return "NO_COVERAGE"
    if r.get("under"):
        return "UNDER_COVERED"
    return None


def ev_tier(cell):
    """cell: {n, delta, se} from settled legs dated before the slate (C4)."""
    if not cell or cell.get("n", 0) < 50:
        return "THIN"
    if cell["delta"] <= -2 * cell["se"]:
        return "MEASURED_NEG"
    return "MEASURED"


def annotate(leg, flag_hist, ev_cells, slate):
    """C1: coverage never moves probability, rank or admission. Returns a copy."""
    out = dict(leg)
    out["hc_flag"] = flag_asof(flag_hist, leg["sport"], slate)
    out["hc_p_shift_logodds"] = 0.0
    out["hc_rank_shift"] = 0
    out["hc_veto"] = False
    key = (leg["sport"], leg["cls"], band(leg["p_card"]))
    cell = ev_cells.get(key)
    out["ev_cell"] = "|".join(key)
    out["ev_tier"] = ev_tier(cell)
    for k in ("p_card", "admit", "rank_key"):
        if k in leg:
            assert out[k] == leg[k]
    return out


def audit_ticket(legs, rung):
    """C3: capacity disclosure; display only, never a block on coverage grounds."""
    lnm = sum(math.log(1.0 / l["ask"]) for l in legs)
    share = {}
    for l in legs:
        share[l["sport"]] = share.get(l["sport"], 0.0) + math.log(1.0 / l["ask"])
    share = {s: (v / lnm if lnm > 0 else 0.0) for s, v in share.items()}
    flags = []
    if lnm < LN_NEEDED[rung]:
        flags.append("CAPACITY_FAIL")
    if share and max(share.values()) > 0.5:
        flags.append("CONCENTRATED:" + max(share, key=share.get))
    return {"schema": "cla389.ticket_coverage.v1", "shadow_only": True, "rung": rung,
            "legs": len(legs), "ln_m": lnm, "ln_m_needed": LN_NEEDED[rung],
            "hc_ln_share": share, "flags": flags, "coverage_effect": "NONE"}


def dabble16(cands):
    """C2: no flagged-sport cap. One leg per player, <= 3 per game, exactly 16 or None."""
    pick, per_game, players = [], {}, set()
    for c in sorted(cands, key=lambda x: -x["p"]):
        if c["sport"] not in CORE6 or c["player"] in players or per_game.get(c["game"], 0) >= 3:
            continue
        pick.append(c)
        players.add(c["player"])
        per_game[c["game"]] = per_game.get(c["game"], 0) + 1
        if len(pick) == 16:
            return pick
    return None  # never ship fewer than 16


def _selftest():
    # Dec 28 pool example C (report section 5): NHL 0.7515 of ln M 0.8850.
    legs = [{"sport": "nhl", "ask": math.exp(-0.7515)}, {"sport": "nfl", "ask": math.exp(-0.1335)}]
    a = audit_ticket(legs, 100)
    assert "CAPACITY_FAIL" in a["flags"] and a["flags"][1] == "CONCENTRATED:nhl"
    assert abs(a["hc_ln_share"]["nhl"] - 0.7515 / 0.885) < 1e-9
    assert ev_tier({"n": 416, "delta": -3.7, "se": 2.1}) == "MEASURED"  # z -1.8: not a veto alone
    assert ev_tier({"n": 391, "delta": -10.0, "se": 2.3}) == "MEASURED_NEG"
    assert ev_tier({"n": 25, "delta": 6.3, "se": 4.3}) == "THIN"
    print("selftest ok")


if __name__ == "__main__":
    _selftest()
