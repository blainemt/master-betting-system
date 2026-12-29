#!/usr/bin/env python3
"""CLA-667 shadow gate: repo-derived live/sharp checks for one candidate leg.

Research prototype. Pure functions, stdlib only. Never imported by production.
Schema: cla667.repo_live_gate.v1. It never raises a leg probability; p_use is
always the current tight-quote mid (or BLOCK). Boost-type signals are written to
shadow fields only.

Usage (replay): python3 -I cla667_repo_live_gate.py legs667.jsonl out.jsonl 2026-12-26
"""
import json, sys

FLOOR_DEFAULT = 0.90
PROT_FLOOR = 0.96
STEAM_RECHECK_C = 2      # |mid_now - mid_screen| >= 2c -> re-check floor at mid_now
STEAM_BLOCK_C = 4        # down move >= 4c that is not yet in a tight quote -> block (CLA-640)
QUOTE_MAX_AGE_MIN = 30   # last tight quote older than this at submit -> re-quote
MAX_WIDTH = 0.0501
MIN_BID = 0.30


def tight(a, b):
    return a is not None and b is not None and b >= MIN_BID and (a - b) <= MAX_WIDTH


def gate(leg, *, floor=FLOOR_DEFAULT, now_minus_tip_min=None, quote_age_min=None,
         sharp_ts_verified=False, dk_dir=None):
    """leg keys: sport, series, side, aD,mD (screen), aP,bP or mP (submit), injD, injP.
    now_minus_tip_min: minutes from authoritative start to submit (negative = pregame).
    quote_age_min: age of the submit quote. dk_dir: 'FOR'/'AGAINST'/'FLAT'/None."""
    flags, action = [], "OK"
    sport = leg.get("sport") or leg.get("sp")
    series = str(leg.get("series") or leg.get("se") or "")
    prot = "PROT" in series
    fl = max(floor, PROT_FLOOR) if (prot and leg.get("side", leg.get("sd")) == "yes") else floor

    # G4 phase, recomputed at submit from the authoritative start (never pool start_utc)
    if now_minus_tip_min is None:
        flags.append("G4_PHASE_UNKNOWN")
        action = "BLOCK"
    elif now_minus_tip_min >= 0:
        flags.append("G4_IN_PLAY")
        action = "BLOCK"

    # NCAAB stays research only for live tickets
    if sport == "ncaab":
        flags.append("NCAAB_RESEARCH_ONLY")
        action = "BLOCK"

    mP = leg.get("mP")
    if mP is None:
        flags.append("G3_NO_TIGHT_QUOTE_AT_SUBMIT")
        action = "BLOCK"
        p_use = None
    else:
        p_use = mP
        if quote_age_min is not None and quote_age_min > QUOTE_MAX_AGE_MIN and action != "BLOCK":
            flags.append("G3_STALE_QUOTE_REQUOTE")
            action = "REQUOTE"
        mD = leg.get("mD")
        if mD is not None:
            sc = round((mP - mD) * 100)
            if abs(sc) >= STEAM_RECHECK_C:
                flags.append("G2_STEAM_RECHECK_%s" % ("UP" if sc > 0 else "DN"))
            if sc <= -STEAM_BLOCK_C:
                flags.append("G2_STEAM_AGAINST_4C")
        if p_use < fl and action != "BLOCK":
            flags.append("FLOOR_FAIL_AT_SUBMIT_MID")
            action = "SWAP"   # switch player/leg; never a tighter rung on the same player

    # G5 news label change since screen (non-NCAAB props)
    if (leg.get("injD") or "") != (leg.get("injP") or ""):
        flags.append("G5_NEWS_RECHECK")
        if action == "OK":
            action = "REQUOTE"

    # G1 as-of certificate for sharp inputs
    if not sharp_ts_verified:
        flags.append("G1_SHARP_AGE_UNVERIFIED")   # cannot boost; cannot count as PASS

    # G6 two-source consensus: shadow only
    shadow = {}
    if dk_dir is not None and mP is not None and leg.get("mD") is not None:
        k = round((mP - leg["mD"]) * 100)
        if k >= 2 and dk_dir == "FOR":
            shadow["S667_1_both_for"] = True
    return {"schema": "cla667.repo_live_gate.v1", "leg": leg.get("l"), "sport": sport,
            "series": series, "side": leg.get("side", leg.get("sd")), "floor_used": fl,
            "mid_screen": leg.get("mD"), "mid_submit": mP, "p_use": p_use,
            "steam_c": (None if (mP is None or leg.get("mD") is None) else round((mP - leg["mD"]) * 100)),
            "flags": flags, "action": action, "shadow": shadow,
            "selection_effect": "none", "promotion_status": "SHADOW_ONLY"}


def main(src, dst, date):
    n = 0
    with open(src) as f, open(dst, "w") as g:
        for line in f:
            r = json.loads(line)
            if r["d"] != date:
                continue
            out = gate(r, now_minus_tip_min=-r["ldP"], quote_age_min=None)
            out["y"] = r["y"]   # graded replay only (Dec 26, pre-holdout)
            g.write(json.dumps(out) + "\n")
            n += 1
    print(n)


if __name__ == "__main__":
    main(*sys.argv[1:4])
