#!/usr/bin/env python3
"""CLA-713 live/sharp gate v2 (follow-through on CLA-667). Research prototype.

Pure functions, stdlib only. Never imported by production code, never sends an
order or RFQ, never reads a database. Three shadow schemas:

  cla713.live_gate_leg.v2     one row per candidate leg (parlay builder, Dabble
                              builder and pre-bet audit all read this)
  cla713.live_gate_ticket.v2  one row per candidate Kalshi parlay ticket
  cla713.dabble16.v2          one row per Dabble slip build attempt (always 16
                              legs or NOT_BUILDABLE, never another count)

Hard rules encoded (mirror research/live_snipe/fast_parlay_placer.py:342-382):
  * p_use is the tight submit mid. No gate or shadow signal ever raises it.
  * YES player props must be *PROT and protected (rules text); *PROT YES floor
    0.96 on the submit mid. Player NO legs are blocked. Moneyline NO is blocked.
  * YES on spread / game-total markets is unsupported (placer); game-total NO
    needs a vetted extreme-tail certificate (placer extreme_tail_problem).
  * NCAAB, soccer, tennis, UFC and non-core sports are blocked for live tickets.
  * Protected Picks must be on for every Kalshi ticket.
  * Floor failure -> SWAP to a different player or leg, never a tighter rung.
  * NOT_EVALUATED never counts as PASS.
"""
import math

SCHEMA_LEG = "cla713.live_gate_leg.v2"
SCHEMA_TICKET = "cla713.live_gate_ticket.v2"
SCHEMA_DABBLE = "cla713.dabble16.v2"

PROT_FLOOR = 0.96
DEFAULT_FLOOR = 0.85
MIN_BID = 0.30
TIGHT_W = 0.0501          # <= 5c: calibrated class (CLA-667 sec. 4.6)
MAX_W = 0.0801            # pool max_spread default 0.08 (prewarm_pool.py:286)
HIGH_BAND = 0.955         # 96c+ band: width > 4c ran -12 pp (CLA-701)
HIGH_BAND_MAX_W = 0.0401
STEAM_RECHECK_C = 2
STEAM_AGAINST_C = 4
QUOTE_MAX_AGE_MIN = 30
ACTION_RANK = {"OK": 0, "REQUOTE": 1, "SWAP": 2, "BLOCK": 3}

EXCLUDED_TOKENS = ("NCAAMB", "NCAAB", "NCAAWB", "CBB", "SOCCER", "MLS", "EPL", "LALIGA", "SERIEA",
                   "BUNDES", "LIGUE1", "UCL", "UEL", "FIFA", "TENNIS", "ATP", "WTA", "UFC", "MMA")
CORE = (("NCAAF", "ncaaf"), ("NBA", "nba"), ("NFL", "nfl"), ("NHL", "nhl"), ("MLB", "mlb"))
TAIL_TOTAL_MIN_LINE = {"KXNHLTOTAL": 9.5, "KXNBATOTAL": 255.5, "KXNFLTOTAL": 58.5}


def series_of(ticker):
    return str(ticker or "").split("-")[0].upper()


def sport_of(series):
    s = series.upper()
    if any(tok in s for tok in EXCLUDED_TOKENS):
        return "excluded"
    for tok, name in CORE:
        if tok in s:
            return name
    return "unknown"


def leg_family(series, side):
    s = series.upper()
    side = (side or "yes").lower()
    yes = side == "yes"
    if "PROT" in s:
        return "PROT_FLOOR_YES" if yes else "PROT_NO"
    if s.endswith("TEAMTOTAL"):
        return "TEAM_TOTAL_YES" if yes else "TEAM_TOTAL_NO"
    if s.endswith("TOTAL"):
        return "TOTAL_FLOOR_YES" if yes else "TAIL_TOTAL_NO"
    if s.endswith("SPREAD"):
        return "SPREAD_YES" if yes else "ALT_SPREAD_NO"
    if s.endswith("GAME"):
        return "MONEYLINE_YES" if yes else "MONEYLINE_NO"
    return "STD_PROP_YES" if yes else "PROP_CEILING_NO"


def parse_ticker(ticker):
    """KXNBAREBPROT-26DEC21CHIMIA-MIAGANTETOKOUNMPO7-8 -> (game, entity, rung)."""
    p = str(ticker or "").split("-")
    game = p[1] if len(p) > 1 else None
    entity = p[2] if len(p) > 2 else game
    rung = p[3] if len(p) > 3 else None
    return game, entity, rung


def _mid(a, b):
    if a is None or b is None or b <= 0:
        return None
    return (a + b) / 2.0


def _worse(cur, new):
    return new if ACTION_RANK[new] > ACTION_RANK[cur] else cur


def standing_flags(family, sport, *, protected_rule_text=True, tail_cert=None, line=None, series=""):
    """G7: placer standing rules. Returns list of BLOCK flags (empty = passes)."""
    f = []
    if sport == "excluded":
        f.append("G7_EXCLUDED_SPORT")
    elif sport == "unknown":
        f.append("G7_UNKNOWN_SPORT")
    if family == "STD_PROP_YES":
        f.append("G7_YES_PROP_NOT_PROT")
    elif family in ("PROP_CEILING_NO", "PROT_NO", "MONEYLINE_NO"):
        f.append("G7_NON_TEAM_NO")
    elif family in ("SPREAD_YES", "TOTAL_FLOOR_YES"):
        f.append("G7_UNSUPPORTED_YES")
    elif family == "PROT_FLOOR_YES" and not protected_rule_text:
        f.append("G7_NOT_DESIGNATED_PROTECTED")
    elif family == "TAIL_TOTAL_NO":
        floor = TAIL_TOTAL_MIN_LINE.get(series.upper())
        if floor is None or line is None or line + 1e-9 < floor or tail_cert is not True:
            f.append("G7_TAIL_TOTAL_NOT_CERTIFIED")
    return f


def leg_gate(leg, *, floor=DEFAULT_FLOOR, now_minus_tip_min=None, quote_age_min=None,
             steam_settled=False, own_status=None, sharp_ts_verified=False,
             dk_dir=None, dk_asof=False, tail_cert=None, line=None, protected_rule_text=True,
             apply_standing=True):
    """One candidate leg -> cla713.live_gate_leg.v2 row.

    leg keys: ticker, side, ask, bid (submit book), mid_screen (tight screen mid or None),
              inj_screen, inj_submit (injury labels), optional sport override.
    now_minus_tip_min: minutes from the authoritative start (ESPN/Kalshi event, never
              pool start_utc) to submit; negative = pregame; None = unknown.
    steam_settled: True when a re-quote 10+ min later shows two tight quotes within 1c.
    own_status: the leg's own player's injury status at submit (props only).
    apply_standing: False only for research replays of old tickets (market-state flags).
    """
    ticker = leg.get("ticker")
    side = (leg.get("side") or "yes").lower()
    series = series_of(ticker)
    sport = leg.get("sport") or sport_of(series)
    if leg.get("sport") == "ncaab":
        sport = "excluded"
    family = leg_family(series, side)
    game, entity, rung = parse_ticker(ticker)
    fl = max(floor, PROT_FLOOR) if family == "PROT_FLOOR_YES" else floor
    flags, action, evaluated = [], "OK", []

    if apply_standing:
        sf = standing_flags(family, sport, protected_rule_text=protected_rule_text,
                            tail_cert=tail_cert, line=line, series=series)
        if sf:
            flags += sf
            action = "BLOCK"
        evaluated.append("G7")

    # G4 phase
    if now_minus_tip_min is None:
        flags.append("G4_PHASE_UNKNOWN")
        action = "BLOCK"
    elif now_minus_tip_min >= 0:
        flags.append("G4_IN_PLAY")
        action = "BLOCK"
    evaluated.append("G4")

    # G3 book state at submit
    ask, bid = leg.get("ask"), leg.get("bid")
    p_use = None
    width = None
    if ask is None or bid is None or bid <= 0:
        flags.append("G3_NO_TWO_SIDED_BOOK")
        action = "BLOCK"
    else:
        width = round(ask - bid, 4)
        p_use = _mid(ask, bid)
        if bid < MIN_BID:
            flags.append("G3_EMPTY_BOOK")
            action = "BLOCK"
        elif width > MAX_W:
            flags.append("G3_WIDE_OVER_8C")
            action = "BLOCK"
        elif p_use >= HIGH_BAND and width > HIGH_BAND_MAX_W:
            flags.append("G3_HIGH_BAND_WIDE")
            action = _worse(action, "REQUOTE")
        elif width > TIGHT_W:
            flags.append("G3_WIDE_5_8C_PRICE_AT_MID")
        if quote_age_min is None:
            flags.append("G3_QUOTE_AGE_NOT_EVALUATED")
        elif quote_age_min > QUOTE_MAX_AGE_MIN:
            flags.append("G3_STALE_QUOTE")
            action = _worse(action, "REQUOTE")
    evaluated.append("G3")

    # G2 steam since the screen (honest: both quotes known at submit)
    steam_c = None
    ms = leg.get("mid_screen")
    if p_use is not None and ms is not None:
        steam_c = int(round((p_use - ms) * 100))
        if abs(steam_c) >= STEAM_RECHECK_C:
            flags.append("G2_STEAM_RECHECK_%s" % ("UP" if steam_c > 0 else "DN"))
        if steam_c <= -STEAM_AGAINST_C and not steam_settled:
            flags.append("G2_STEAM_AGAINST_4C_UNSETTLED")
            action = _worse(action, "REQUOTE")
        evaluated.append("G2")
    else:
        flags.append("G2_NOT_EVALUATED")

    # Floor on the submit mid (never the ask, never the screen mid)
    if p_use is not None and p_use + 1e-9 < fl:
        flags.append("FLOOR_FAIL_AT_SUBMIT_MID")
        action = _worse(action, "SWAP")

    # G5 news
    inj_s, inj_p = leg.get("inj_screen"), leg.get("inj_submit")
    if inj_s is not None or inj_p is not None:
        if (inj_s or "") != (inj_p or ""):
            flags.append("G5_NEWS_CHANGED")
            action = _worse(action, "REQUOTE")
        evaluated.append("G5")
    if own_status and str(own_status).lower() in ("out", "doubtful", "suspended", "inactive"):
        flags.append("G5_OWN_PLAYER_%s" % str(own_status).upper())
        action = "BLOCK"

    # G1 as-of certificate for sharp inputs (flag only; cannot boost or PASS)
    if not sharp_ts_verified:
        flags.append("G1_SHARP_AGE_UNVERIFIED")

    # Shadow-only signals (never selection, never p)
    shadow = {}
    if dk_dir is not None and steam_c is not None:
        shadow["S667_1_both_for"] = bool(steam_c >= 2 and dk_dir == "FOR")
        shadow["S667_1_input_asof"] = bool(dk_asof)

    return {"schema": SCHEMA_LEG, "leg": "%s:%s" % (ticker, side), "ticker": ticker, "side": side,
            "sport": sport, "series": series, "family": family, "game": game, "entity": entity,
            "rung": rung, "floor_used": fl, "ask": ask, "bid": bid, "width": width,
            "mid_screen": ms, "mid_submit": p_use, "p_use": p_use, "steam_c": steam_c,
            "quote_age_min": quote_age_min, "now_minus_tip_min": now_minus_tip_min,
            "flags": flags, "gates_evaluated": evaluated, "action": action, "shadow": shadow,
            "selection_effect": "none", "promotion_status": "SHADOW_ONLY"}


def ticket_gate(leg_rows, *, stake_dollars, protected_picks=True, max_legs_per_game=2,
                label=None, fill_multiplier=None):
    """Aggregate leg rows into one cla713.live_gate_ticket.v2 row.

    fill_multiplier: the quoted RFQ payout multiple if known (posted multiplier otherwise).
    """
    flags, action = [], "OK"
    if not protected_picks:
        flags.append("T_PROTECTED_PICKS_OFF")
        action = "BLOCK"
    ids = [r["leg"] for r in leg_rows]
    if len(ids) != len(set(ids)):
        flags.append("T_DUPLICATE_LEG")
        action = "BLOCK"
    ents = [(r["game"], r["entity"]) for r in leg_rows if r["family"] in ("PROT_FLOOR_YES", "STD_PROP_YES", "PROP_CEILING_NO")]
    if len(ents) != len(set(ents)):
        flags.append("T_SAME_PLAYER_STACK_SWAP")   # stacked same-player legs ran -3.8 pp (CLA-282)
        action = _worse(action, "SWAP")
    per_game = {}
    for r in leg_rows:
        per_game[r["game"]] = per_game.get(r["game"], 0) + 1
    if max_legs_per_game and max(per_game.values() or [0]) > max_legs_per_game:
        flags.append("T_GAME_CAP_EXCEEDED")
        action = _worse(action, "SWAP")
    for r in leg_rows:
        action = _worse(action, r["action"])
    p_honest, p_screen, posted = 1.0, 1.0, 1.0
    for r in leg_rows:
        if r["p_use"] is None or r["ask"] is None or r["ask"] <= 0:
            p_honest = None
            break
        p_honest *= r["p_use"]
        p_screen *= r["mid_screen"] if r["mid_screen"] is not None else r["p_use"]
        posted *= 1.0 / r["ask"]
    mult = fill_multiplier if fill_multiplier else (posted if p_honest is not None else None)
    exp_return = (stake_dollars * p_honest * mult) if (p_honest is not None and mult) else None
    return {"schema": SCHEMA_TICKET, "label": label, "n_legs": len(leg_rows),
            "protected_picks": bool(protected_picks), "legs": ids,
            "leg_actions": {k: sum(1 for r in leg_rows if r["action"] == k) for k in ACTION_RANK},
            "p_honest": p_honest, "p_screen": (p_screen if p_honest is not None else None),
            "screen_overstatement": (p_screen / p_honest if p_honest else None),
            "posted_multiplier": (posted if p_honest is not None else None),
            "multiplier_used": mult, "stake_dollars": stake_dollars,
            "expected_return_dollars": (round(exp_return, 4) if exp_return is not None else None),
            "flags": flags, "action": action, "selection_effect": "none",
            "promotion_status": "SHADOW_ONLY"}


def dabble16(leg_rows, *, max_per_game=1, min_p=0.80, allowed_sports=("nba", "nfl", "nhl", "ncaaf", "mlb")):
    """Build exactly 16 legs from OK leg rows, ranked by p_use (the calibrated mid).

    One leg per player always; max_per_game legs per game (default 1, CLA-642 errors
    cluster by team). Returns NOT_BUILDABLE rather than any other leg count.
    """
    pool = [r for r in leg_rows if r["action"] == "OK" and r["p_use"] is not None
            and r["p_use"] >= min_p and r["sport"] in allowed_sports]
    pool.sort(key=lambda r: (-r["p_use"], r["width"] if r["width"] is not None else 1.0, r["leg"]))
    picked, games, ents = [], {}, set()
    for r in pool:
        g, e = r["game"], (r["game"], r["entity"])
        if games.get(g, 0) >= max_per_game or e in ents:
            continue
        picked.append(r)
        games[g] = games.get(g, 0) + 1
        ents.add(e)
        if len(picked) == 16:
            break
    if len(picked) != 16:
        return {"schema": SCHEMA_DABBLE, "status": "NOT_BUILDABLE", "n_available": len(picked),
                "legs": [], "n_legs": 0, "expected_hits": None, "p_all16_indep": None,
                "promotion_status": "SHADOW_ONLY"}
    ps = [r["p_use"] for r in picked]
    return {"schema": SCHEMA_DABBLE, "status": "BUILT", "n_legs": 16,
            "legs": [r["leg"] for r in picked], "max_per_game": max_per_game,
            "expected_hits": round(sum(ps), 4), "p_all16_indep": round(math.prod(ps), 6),
            "note": "p_all16_indep assumes independence; same-team clustering lowers it",
            "promotion_status": "SHADOW_ONLY"}
