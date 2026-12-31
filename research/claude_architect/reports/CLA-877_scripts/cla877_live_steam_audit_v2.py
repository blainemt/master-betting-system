"""CLA-877 shadow layer `cla877.live_steam_audit.v2` (UNEXECUTED in the research runner).

Pure functions only: no I/O, no network, no orders. The same decision logic ran
as jq (`stage_v2_shadow.jq`) on the Dec 29 2026 11:53 PM PT pool build.

Differences from the CLA-805 port (see DEFECTS_CLA805_PORT.md):
  D3  steam in integer half-cents from the books; flag needs a true 2c (<= -4)
  D4  twin fallback only when both twin quotes are fresh, else NOT_EVALUATED
  D7  model gap tested on the raw value
  D9  start source must be odds_api_commence, else BLOCK (fail closed)
  D11 an unmeasured leg is WARN, not PASS
  D12 protected = series prefix ends in PROT (never a ticker substring)
  D1/D8/D14 alarm on unique legs, game from the ticker, three-way verdict + WATCH
"""
from math import sqrt

STEAM_AGAINST_HC = -4      # true 2c, in half-cents
PROT_FLOOR_HC = 191        # mid >= 0.955
MODEL_GAP = 0.05
TWIN_SCREEN_MAX_MIN = 60
TWIN_NOW_MAX_MIN = 30


def cents(x):
    return int(x * 100 + 0.5)


def book(bid, ask):
    """Return (bid_c, ask_c) for a valid book, else None."""
    if bid is None or ask is None:
        return None
    b, a = cents(bid), cents(ask)
    if b >= 30 and 1 <= a - b <= 8 and a <= 99:
        return (b, a)
    return None


def steam_hc(now, screen):
    if now is None or screen is None:
        return None
    return (now[0] + now[1]) - (screen[0] + screen[1])


def twin_steam_hc(now, twin_screen, twin_screen_age_min, twin_now_age_min):
    """Fallback for *PROT legs: current PROT book minus the twin book at the screen."""
    if twin_screen_age_min is None or twin_now_age_min is None:
        return None
    if twin_screen_age_min > TWIN_SCREEN_MAX_MIN or twin_now_age_min > TWIN_NOW_MAX_MIN:
        return None
    return steam_hc(now, twin_screen)


def evaluate(leg, screen_leg=None, twin=None):
    ticker = leg["ticker"]
    parts = ticker.split("-")
    series = parts[0]
    game = parts[1] if len(parts) > 1 else None
    prot = series.endswith("PROT")
    side = leg.get("side") or "yes"
    now = book(leg.get("side_bid"), leg.get("side_ask"))
    scr = book(screen_leg.get("side_bid"), screen_leg.get("side_ask")) if screen_leg else None
    h = steam_hc(now, scr)
    source = "POOL_SNAPSHOT" if h is not None else "NOT_EVALUATED"
    if h is None and prot and now is not None and twin:
        h = twin_steam_hc(now, book(twin.get("bid"), twin.get("ask")),
                          twin.get("screen_age_min"), twin.get("now_age_min"))
        if h is not None:
            source = "PROT_TWIN_TRACKER"
    mid_hc = None if now is None else now[0] + now[1]
    flags = []
    kind = leg.get("kind")
    if leg.get("sport") == "NCAAB":
        flags.append("NCAAB")
    if leg.get("phase") != "pregame":
        flags.append("PHASE_NOT_PREGAME")
    elif leg.get("start_source") != "odds_api_commence":
        flags.append("START_UNVERIFIED")
    if now is None:
        flags.append("INVALID_BOOK")
    if prot and mid_hc is not None and mid_hc < PROT_FLOOR_HC:
        flags.append("PROT_UNDER_955")
    if h is not None and h <= STEAM_AGAINST_HC:
        flags.append("STEAM_AGAINST_2C")
    if h == -3:
        flags.append("STEAM_HALF_CENT_AUDIT")
    if now is not None and h is None:
        flags.append("STEAM_NOT_EVALUATED")
    sharp_priced = (leg.get("prob_source") or "") not in ("model", "NO_MODEL_P", "")
    if sharp_priced and leg.get("sharp_age_min") is None:
        flags.append("SHARP_AGE_UNKNOWN")

    if "NCAAB" in flags or (kind == "prot_prop" and (not prot or side != "yes")):
        act = "BLOCK"
    elif "PHASE_NOT_PREGAME" in flags or "START_UNVERIFIED" in flags:
        act = "BLOCK"
    elif now is None:
        act = "REQUOTE"
    elif "PROT_UNDER_955" in flags:
        act = "SWAP"           # different player; never a tighter rung on the same player
    else:
        act = "PASS"
    shadow = act
    if act == "PASS":
        if "STEAM_AGAINST_2C" in flags:
            shadow = "REQUOTE"
        elif "STEAM_NOT_EVALUATED" in flags or "SHARP_AGE_UNKNOWN" in flags:
            shadow = "WARN"
    p_use = None if mid_hc is None else mid_hc / 200.0
    best_p = leg.get("best_p")
    gap_above = (best_p is not None and p_use is not None and best_p - p_use >= MODEL_GAP - 1e-9)
    return {
        "schema": "cla877.live_steam_audit.v2", "leg": ticker + ":" + side, "game": game,
        "sport": leg.get("sport"), "kind": kind, "protected": prot,
        "phase": leg.get("phase"), "start_source": leg.get("start_source"),
        "bid_c": None if now is None else now[0], "ask_c": None if now is None else now[1],
        "mid_hc": mid_hc, "steam_hc": h, "steam_source": source,
        "sharp_age_min": leg.get("sharp_age_min"), "prob_source": leg.get("prob_source"),
        "rank_p_current": leg.get("rank_p"), "p_use": p_use, "flags": flags,
        "audit": {"S769_1": bool(h is not None and h <= STEAM_AGAINST_HC and gap_above)},
        "action_live_rules": act, "action_shadow": shadow,
        "promotion_status": "SHADOW_ONLY", "y": None,
    }


def dabble_16(rows):
    """Exactly 16 legs or an empty slip. Caller re-quotes REQUOTE legs first."""
    seen, slip = set(), []
    ok = [r for r in rows if r["action_shadow"] in ("PASS", "WARN") and r["p_use"] is not None]
    for r in sorted(ok, key=lambda r: -r["p_use"]):
        ent = (r["game"], r["leg"].split("-")[2].split(":")[0].rstrip("0123456789"))
        if ent in seen:
            continue
        seen.add(ent)
        slip.append(r)
        if len(slip) == 16:
            return slip
    return []


def _cell(rows):
    uniq = {}
    for r in rows:                       # unique legs, first copy
        uniq.setdefault(r["leg"], r)
    rows = list(uniq.values())
    n = len(rows)
    if n == 0:
        return {"n": 0, "gap": None, "z": None, "se": None}
    by_game = {}
    for r in rows:
        g = r.get("game") or r["leg"].split("-")[1]
        by_game[g] = by_game.get(g, 0.0) + (r["y"] - r["p_use"])
    s = sum(by_game.values())
    v = sum(x * x for x in by_game.values())
    return {"n": n, "gap": 100.0 * s / n, "z": (s / sqrt(v)) if v > 0 else None,
            "se": (100.0 * sqrt(v) / n) if v > 0 else None}


def selection_alarm(placed, universe):
    p, u = _cell(placed), _cell(universe)
    out = {"schema": "cla877.selection_alarm.v2", "placed": p, "universe": u,
           "diff": None, "diff_z": None, "verdict": "THIN"}
    if p["n"] == 0 or u["n"] == 0:
        return out
    out["diff"] = p["gap"] - u["gap"]
    if p["se"] and u["se"]:
        out["diff_z"] = out["diff"] / sqrt(p["se"] ** 2 + u["se"] ** 2)
    if u["n"] >= 300 and u["gap"] <= -5 and u["z"] is not None and u["z"] <= -3.0:
        out["verdict"] = "LEG_FEATURE_CANDIDATE"
    elif p["n"] < 30 or u["n"] < 30:
        out["verdict"] = "THIN"
    elif p["z"] is not None and p["z"] <= -2.0 and out["diff"] <= -10:
        out["verdict"] = "BUILDER_SELECTION"
    elif p["n"] >= 60 and out["diff"] <= -10 and out["diff_z"] is not None and out["diff_z"] <= -2.0:
        out["verdict"] = "WATCH"
    else:
        out["verdict"] = "NONE"
    return out


def _selftest():
    # true 2c drop on a team market -> PASS live, REQUOTE shadow
    leg = {"ticker": "KXNBASPREAD-26DEC30AAABBB-AAA9", "side": "no", "sport": "NBA", "kind": "spread",
           "phase": "pregame", "start_source": "odds_api_commence", "side_bid": 0.90, "side_ask": 0.92,
           "prob_source": "sharp", "sharp_age_min": 3.0}
    r = evaluate(leg, {"side_bid": 0.92, "side_ask": 0.94})
    assert r["steam_hc"] == -4 and r["action_live_rules"] == "PASS" and r["action_shadow"] == "REQUOTE"
    # 1.5c drop -> audit only
    r = evaluate(leg, {"side_bid": 0.92, "side_ask": 0.93})
    assert r["steam_hc"] == -3 and r["action_shadow"] == "PASS" and "STEAM_HALF_CENT_AUDIT" in r["flags"]
    # no screen -> WARN
    assert evaluate(leg)["action_shadow"] == "WARN"
    # *PROT under the floor -> SWAP; at the floor (95/96) -> PASS
    prot = dict(leg, ticker="KXNBAREBPROT-26DEC30AAABBB-AAAJDOE1-4", side="yes", kind="prot_prop",
                prob_source="model", side_bid=0.94, side_ask=0.96)
    assert evaluate(prot, {"side_bid": 0.94, "side_ask": 0.96})["action_live_rules"] == "SWAP"
    prot2 = dict(prot, side_bid=0.95, side_ask=0.96)
    assert evaluate(prot2, {"side_bid": 0.95, "side_ask": 0.96})["action_live_rules"] == "PASS"
    # Protas is not protected; unverified start and NCAAB block
    protas = dict(prot2, ticker="KXNHLPTS-26DEC30AAABBB-WSHAPROTAS21-1")
    assert evaluate(protas)["action_live_rules"] == "BLOCK"
    assert evaluate(dict(leg, start_source="espn_schedule"))["action_live_rules"] == "BLOCK"
    assert evaluate(dict(leg, sport="NCAAB"))["action_live_rules"] == "BLOCK"
    return "ok"


if __name__ == "__main__":
    print(_selftest())
