#!/usr/bin/env python3
"""CLA-735 post-mortem / pre-bet audit helpers (research prototype, SHADOW ONLY).

STATUS: NOT EXECUTED. python3 was refused in the CLA-735 worker session. The executed
reference is the inline jq stage saved as g735_strict_g7.jq (21/21 fixtures pass in jq,
see README). This port mirrors it line for line; run test_cla735_postmortem_audit.py
before any use and diff against g735_fixtures.jsonl.

Three functions:
  strict_g7(leg)               -> None | G7 code. Strict mirror of
                                  research/live_snipe/fast_parlay_placer.py:342-382
                                  (standing_rule_problems) for ticker:side strings,
                                  including the BP-88 tail-total line floor (:77, :224-238)
                                  and period-series NO (not in TEAM_BOOSTER_SERIES).
  prior_copies(rows)           -> rows with `prior_copies`: number of tickets on the same
                                  slate date that already carry the leg, strictly earlier
                                  placement ts (known at build time; S735-1).
  ticket_audit(legs, stake)    -> honest p, posted multiplier, kappa-implied efficiency,
                                  S735 flags. Never changes selection.
Stdlib only. Never places orders, never reads a database.
"""
import math
import re
from collections import defaultdict

BOOSTER = {
    "KXNBASPREAD", "KXNFLSPREAD", "KXNHLSPREAD", "KXNCAAFSPREAD", "KXMLBSPREAD",
    "KXNBATOTAL", "KXNFLTOTAL", "KXNHLTOTAL", "KXNCAAFTOTAL", "KXMLBTOTAL",
    "KXNBATEAMTOTAL", "KXNFLTEAMTOTAL", "KXNHLTEAMTOTAL", "KXNCAAFTEAMTOTAL", "KXMLBTEAMTOTAL",
}
GAME_TOTAL = {"KXNBATOTAL", "KXNFLTOTAL", "KXNHLTOTAL", "KXNCAAFTOTAL", "KXMLBTOTAL"}
TAIL_FLOOR = {"KXNHLTOTAL": 9.5, "KXNBATOTAL": 255.5, "KXNFLTOTAL": 58.5}
PERIOD_RE = re.compile(r"^KX(NBA|NHL|NFL|NCAAF)(1H|1Q|2H|1P)")
EXCLUDED_RE = re.compile(r"NCAAMB|NCAAB|CBB")
PROT_FLOOR_MID = 0.955          # *PROT YES floor on the submit mid (CLA-713 sec 4.2, CLA-296)
PRIOR_COPY_CAP = 5              # S735-1 shadow flag threshold
PROT96_ASK_FOR_100X_LEGS = 0.985


def _line(parts):
    if len(parts) >= 3 and re.fullmatch(r"[0-9]+", parts[-1]):
        return float(parts[-1]) - 0.5
    return None


def strict_g7(leg):
    """leg = 'TICKER:side'. Returns None (legal) or a G7 code. Mirrors g735_strict_g7.jq."""
    ticker, side = leg.rsplit(":", 1)
    parts = ticker.split("-")
    s = parts[0]
    line = _line(parts)
    if EXCLUDED_RE.search(s):
        return "G7_EXCLUDED_SPORT"
    if side == "yes":
        if "GAME" in s or "TEAMTOTAL" in s:
            return None
        if s in BOOSTER:
            return "G7_YES_BOOSTER"
        if "PROT" not in s:                     # series token only: player name PROTAS is not a match
            return "G7_YES_NOT_PROT"
        return None                              # live: also needs 'designated as protected'
    if s not in BOOSTER:
        if PERIOD_RE.search(s):
            return "G7_PERIOD_NO"
        if "GAME" in s:
            return "G7_ML_NO"
        return "G7_PLAYER_NO"
    if s in GAME_TOTAL:
        fl = TAIL_FLOOR.get(s)
        if fl is None:
            return "G7_TAIL_NO_FLOOR_RULE"
        if line is None:
            return "G7_TAIL_LINE_UNKNOWN"
        if fl > line + 1e-9:
            return "G7_TAIL_BELOW_FLOOR"
    return None


def prior_copies(rows):
    """rows: dicts with d (slate date), leg, ts (sortable string), ticket.
    Adds prior_copies = count of earlier tickets on the same slate carrying the leg."""
    by = defaultdict(list)
    for r in rows:
        by[(r["d"], r["leg"])].append(r)
    out = []
    for _, grp in by.items():
        for i, r in enumerate(sorted(grp, key=lambda x: x["ts"])):
            out.append(dict(r, prior_copies=i))
    return out


def ticket_audit(legs, stake_dollars, protected_picks=True):
    """legs: dicts with leg, p (submit mid), ask, prior_copies (optional), fam (optional).
    Returns a cla735.ticket_audit.v1 row. Shadow only."""
    flags, g7s = [], {}
    p_honest, posted = 1.0, 1.0
    for l in legs:
        code = strict_g7(l["leg"])
        if code:
            g7s[l["leg"]] = code
        if l.get("p") is None or not l.get("ask"):
            flags.append("NO_SUBMIT_MID:" + l["leg"])
            continue
        p_honest *= l["p"]
        posted /= l["ask"]
        if l["leg"].endswith(":yes") and "PROT" in l["leg"].split("-")[0] and l["p"] < PROT_FLOOR_MID:
            flags.append("PROT_LT96_MID:" + l["leg"])
        if l.get("prior_copies", 0) >= PRIOR_COPY_CAP:
            flags.append("S735_1_PRIOR_COPIES:" + l["leg"])
    if not protected_picks:
        flags.append("PROTECTED_PICKS_OFF")
    n = len(legs)
    # kappa = ln(P_honest) / ln(1/posted): < 1 means the posted multiplier overpays the honest odds
    kappa = (math.log(p_honest) / -math.log(posted)) if posted > 1 and p_honest > 0 else None
    action = "BLOCK" if (g7s or not protected_picks) else ("WARN" if flags else "OK")
    return {
        "schema": "cla735.ticket_audit.v1", "n_legs": n, "protected_picks": protected_picks,
        "g7": g7s, "flags": flags, "p_honest": p_honest, "posted_multiplier": posted,
        "kappa": kappa, "stake_dollars": stake_dollars,
        "expected_return_dollars_posted": stake_dollars * posted * p_honest,
        "action": action, "selection_effect": "none", "promotion_status": "SHADOW_ONLY",
    }


def kappa_family(hits, n, mean_ask):
    """Family multiplier efficiency: kappa = ln(hit) / ln(ask); EV per $1 at multiplier M = M**(1-kappa).
    Zero-miss cells use (n - 0.5)/n so kappa stays finite."""
    h = hits / n if hits < n else (n - 0.5) / n
    k = math.log(h) / math.log(mean_ask)
    return {"kappa": k, "ev_per_dollar_100x": 100 ** (1 - k),
            "legs_for_100x": math.log(100) / -math.log(mean_ask)}
