#!/usr/bin/env python3
"""CLA-633 shadow gate: MLB-05 velocity/spin decline x sharp-market path x news x live state.

SHADOW ONLY. Never places, sizes, cancels or RFQs anything. Every output row carries
action="none_shadow_only" and stake_usd=0. Not wired into any production module.

Inputs per leg (dicts; see report section 7 for the full schema):
  leg:   sport, venue ('kalshi'|'dabble'), market ('K_FLOOR_YES'|'K_CEIL_NO'|'K_MAIN'),
         side ('yes'|'no'), rung, bid, ask (YES-side prices), mid_6h (YES mid ~6 h before
         first pitch or None), quote_ts, first_pitch_ts (unix s), prot (bool, Kalshi YES props)
  velo:  d_l3, d_last, last_drop (most recent start mean minus base, drift-adjusted),
         flag, missing_reason, last_start_end_ts, feature_built_ts, slate_ts
  news:  probable_confirmed_ts (or None), scratched (bool)
  book:  consensus_move_pp_against (Odds API pitcher_strikeouts at the leg's rung, signed
         against our side) or None
  live:  optional {fb_pitches, fb_velo_live, v_base}
"""
import math

SCHEMA = "cla633.mlb05.velo_live.shadow.v1"
B_FROZEN = 0.16          # CLA-307, fitted on 2023-2025 outcomes only
D_CAP = 2.0
LOCK = 0.85
DECL = -0.5
GAIN = 0.5
PATH_C = 0.02
IL_DROP = -1.0
QUOTE_MAX_AGE_S = 60 * 60
PROBABLE_WINDOW_S = 90 * 60
VELO_MAX_AGE_DAYS = 14
BOOK_FLAG_PP = 2.0
BOOK_BLOCK_PP = 4.0
LIVE_MIN_FB = 10
LIVE_DOWN = -1.5

SEV = {"PASS": 0, "INFO": 1, "SHADOW_WATCH": 2, "SHADOW_HOLD": 3, "SHADOW_VETO": 4, "NO_SIGNAL": -1}


def _lo(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def _sig(x):
    return 1 / (1 + math.exp(-x))


def _clip(x):
    return max(-D_CAP, min(D_CAP, x))


def side_price(leg):
    """(our ask, our mid, our 6h mid) for the side we would buy."""
    mid = (leg["bid"] + leg["ask"]) / 2
    if leg["side"] == "yes":
        return leg["ask"], mid, leg.get("mid_6h")
    m6 = leg.get("mid_6h")
    return 1 - leg["bid"], 1 - mid, (None if m6 is None else 1 - m6)


def evaluate(leg, velo, news=None, book=None, live=None):
    news = news or {}
    tags = []
    verdict = "PASS"

    def bump(v, tag):
        nonlocal verdict
        tags.append(tag)
        if SEV[v] > SEV[verdict]:
            verdict = v

    row = {"schema": SCHEMA, "action": "none_shadow_only", "stake_usd": 0,
           "rating_source": "market_mid", "sport": leg.get("sport"), "venue": leg.get("venue"),
           "market": leg.get("market"), "side": leg.get("side"), "rung": leg.get("rung")}
    if leg.get("sport") != "MLB":
        row.update({"verdict": "NO_SIGNAL", "tags": ["NON_CORE_OR_NON_MLB"], "p_mid": None, "p_tilt": None})
        return row

    ask, mid, mid6 = side_price(leg)
    row["ask_side"] = round(ask, 4)
    row["p_mid"] = round(mid, 4)

    if leg.get("venue") == "kalshi" and leg["side"] == "yes" and not leg.get("prot", False):
        bump("SHADOW_VETO", "PROT_MISSING_ON_YES_PROP")
    if news.get("scratched"):
        bump("SHADOW_VETO", "PROBABLE_SCRATCHED")

    # velocity feature freshness
    dv = None
    d3 = velo.get("d_l3")
    stale = False
    if velo.get("last_start_end_ts") is not None and velo.get("feature_built_ts") is not None:
        if velo["feature_built_ts"] < velo["last_start_end_ts"]:
            stale = True
            bump("SHADOW_WATCH", "VELO_FEATURE_PREDATES_LAST_START")
    if velo.get("last_start_end_ts") is not None and velo.get("slate_ts") is not None:
        if (velo["slate_ts"] - velo["last_start_end_ts"]) / 86400.0 > VELO_MAX_AGE_DAYS:
            stale = True
            bump("SHADOW_WATCH", "VELO_LAST_START_GT14D")
    if d3 is not None and not stale:
        dv = _clip(d3)
    row["dv"] = None if dv is None else round(dv, 3)

    lock = ask >= LOCK
    yes_floor = leg["side"] == "yes" and leg.get("market") == "K_FLOOR_YES"
    no_ceil = leg["side"] == "no" and leg.get("market") == "K_CEIL_NO"

    if d3 is None:
        if lock and yes_floor:
            bump("SHADOW_VETO", "VELO_MISSING_FLOOR:" + str(velo.get("missing_reason")))
        elif lock and no_ceil:
            bump("SHADOW_WATCH", "VELO_MISSING_CEILING:" + str(velo.get("missing_reason")))
    elif dv is not None:
        if lock and yes_floor and dv <= DECL:
            bump("SHADOW_VETO", "FLOOR_DECLINER_SWITCH_PITCHER")
        if lock and no_ceil and dv >= GAIN:
            bump("SHADOW_VETO", "CEILING_GAINER")
        if lock and yes_floor and dv >= GAIN:
            bump("INFO", "FLOOR_GAINER_RANK_UP")

    # IL precursor: big drop in the most recent start -> news watch on the probable listing
    if velo.get("last_drop") is not None and velo["last_drop"] <= IL_DROP:
        conf = news.get("probable_confirmed_ts")
        if conf is None or leg["first_pitch_ts"] - conf > PROBABLE_WINDOW_S:
            bump("SHADOW_HOLD", "IL_PRECURSOR_UNCONFIRMED_PROBABLE")
        else:
            bump("INFO", "IL_PRECURSOR_CONFIRMED")

    # Kalshi path and quote freshness
    if mid6 is None:
        bump("INFO", "NO_6H_QUOTE")
    elif lock and yes_floor and abs(mid - mid6) >= PATH_C:
        bump("SHADOW_WATCH", "PATH_UNSETTLED_6H")
    if leg.get("quote_ts") is not None and leg["first_pitch_ts"] - leg["quote_ts"] > QUOTE_MAX_AGE_S:
        bump("SHADOW_WATCH", "QUOTE_OLDER_THAN_60M")

    # sharp-book steam (Odds API pitcher_strikeouts); passes through independently of velocity
    if book and book.get("consensus_move_pp_against") is not None:
        mv = book["consensus_move_pp_against"]
        if mv >= BOOK_BLOCK_PP:
            bump("SHADOW_VETO", "BOOK_STEAM_AGAINST_BLOCK")
        elif mv >= BOOK_FLAG_PP:
            bump("SHADOW_WATCH", "BOOK_STEAM_AGAINST_FLAG")

    # live in-game state (informational only; never a placement input)
    if live and live.get("fb_pitches", 0) >= LIVE_MIN_FB and live.get("v_base") is not None:
        ld = live["fb_velo_live"] - live["v_base"]
        row["live_fb_delta"] = round(ld, 2)
        if ld <= LIVE_DOWN:
            bump("INFO", "LIVE_VELO_DOWN")

    # frozen ladder tilt (shadow probability; never replaces the mid for selection)
    if dv is not None:
        p_yes = _sig(_lo((leg["bid"] + leg["ask"]) / 2) + B_FROZEN * dv)
        row["p_tilt"] = round(p_yes if leg["side"] == "yes" else 1 - p_yes, 4)
    else:
        row["p_tilt"] = None
    row["verdict"] = verdict
    row["tags"] = tags
    return row
