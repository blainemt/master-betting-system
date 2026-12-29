"""CLA-804 live/sharp/news submit-time layer, v2 (fixes CLA-773's cla773_live_layer.py).

RESEARCH PROTOTYPE. Stdlib only. Reads JSONL rows, writes JSONL shadow rows. It sends
nothing, places nothing, and opens no database. It is a line-for-line port of
live_layer_v2.jq. The jq version WAS executed in the CLA-804 session: 16/16 fixtures
passed, plus a 1,741-row kept-set replay and a 28,159-row pool replay. This Python
file was NOT executed, because python3 needs approval in the architect runner. Run
`python3 cla804_live_layer.py --selftest` to check parity with the jq fixtures.

The layer never ADDS a leg. Actions:
  KEEP               passes v2.1 and every live check
  HOLD_REFRESH       a data source is stale; fetch it and re-run (bounded; see DROP_STALE)
  DROP_STALE         a hold was not cleared within 5 min, or less than 10 min to the start
  REPRICE            the submit ask moved more than 1c, or a *PROT leg left the 96c/30c band;
                     re-run v2.1 on the new quote
  DROP_REPRICE_LOOP  the quote still moves after 2 reprices
  BLOCK_INPLAY       the earliest trusted clock has passed, or there is no clock (fail closed)
  BLOCK_OWN_STATUS   the player's own status is Out or Doubtful
  BLOCK_RULE_NCAAB   NCAAB leg on a live ticket (standing order)
  BLOCK_RULE_SPORT   not one of the six core sports
  <v2.1 action>      passed through unchanged; never re-admitted

Shadow flags never change the action until promoted (CLA-804 section 6).
Thresholds are pre-registered (CLA-773 section 5 plus the CLA-804 fixes). None was fitted
on outcomes.
"""

import json
import sys
from typing import Optional, List, Dict, Any

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
INJURY_SPORTS = {"nba", "nfl", "nhl", "mlb"}       # MLB = confirmed lineup snapshot
KALSHI_QUOTE_MAX_AGE_S = 60
REPRICE_CENTS = 0.0101                             # strictly more than 1c (float-safe)
MAX_REPRICES = 2
STEAM_AGAINST = -0.03
INJURY_SNAPSHOT_MAX_AGE_S = 900
SHARP_CHANGE_MAX_AGE_S = 600
HOLD_MAX_S = 300
HOLD_MIN_LEAD_S = 600
OCCURRENCE_SHIFT_S = 10800  # Kalshi occurrence_datetime sits 170-180 min after the true start (CLA-804 q2)
PROT96_ASK = 0.96
PROT96_BID = 0.30
REBUY_RISE = 0.0199


def canon_class(cls: Optional[str]) -> str:
    """Fix D1: CLA-773 tested cls == 'PROT_YES_96', but j741 says PROT_FLOOR_YES and the
    pool says prot_yes_floor, so its *PROT checks never fired on real rows."""
    c = (cls or "").upper()
    if "PROT" in c:
        return "PROT_YES"
    if "CEILING" in c:
        return "PROP_CEILING_NO"
    if "SPREAD" in c:
        return "ALT_SPREAD_NO"
    if "TOTAL_YES" in c or "TOTAL_FLOOR" in c:
        return "TOTAL_YES_FLOOR"
    if "TOTAL_NO" in c:
        return "TAIL_TOTAL_NO"
    return "OTHER"


def effective_tip(r: Dict[str, Any]):
    """Fix D2/D3: the earliest trusted clock. A Kalshi occurrence time (or a pool start_utc
    whose start_source is null or 'kalshi_occurrence_datetime(unreliable)') is shifted
    back 3 h before it is compared."""
    occ = r.get("tip_occ")
    cands = [("sched", r.get("tip_sched")), ("espn", r.get("tip_espn")),
             ("oddsapi", r.get("tip_oddsapi")),
             ("occ_minus_3h", occ - OCCURRENCE_SHIFT_S if occ is not None else None)]
    cands = [(s, t) for s, t in cands if t is not None and t > 0]   # fix D12: `if t` drops 0
    if not cands:
        return None, None
    s, t = min(cands, key=lambda x: x[1])
    return t, s


def _hold(r, tip, reason):
    hs = r.get("hold_started")
    if (hs is not None and r["now"] - hs > HOLD_MAX_S) or (tip - r["now"] < HOLD_MIN_LEAD_S):
        return "DROP_STALE", reason            # fix D5: holds are bounded
    return "HOLD_REFRESH", reason


def steam(r) -> Optional[float]:
    """Fix D9: fall back to the pool build path (about 15-min builds, 45-75 min back),
    which covers *PROT and boosters. The tracker covers neither."""
    if r.get("mid_now") is not None and r.get("mid_60") is not None:
        return r["mid_now"] - r["mid_60"]
    if r.get("pool_mid_now") is not None and r.get("pool_mid_60") is not None:
        return r["pool_mid_now"] - r["pool_mid_60"]
    return None


def decide(r, c, tip):
    if r.get("sport") not in CORE6:
        return "BLOCK_RULE_SPORT", None        # fix D14: no assert crash in batch mode
    if r["sport"] == "ncaab" and r.get("live_ticket") is not False:
        return "BLOCK_RULE_NCAAB", None        # fix D6
    if r.get("v21_action") != "PASS":
        return r.get("v21_action"), None
    if tip is None:
        return "BLOCK_INPLAY", "TIP_SOURCE_MISSING"
    now = r["now"]
    if now >= tip:
        return "BLOCK_INPLAY", "STARTED"
    a, qts = r.get("ask_submit"), r.get("quote_ts")
    if a is None or qts is None or now - qts > KALSHI_QUOTE_MAX_AGE_S:
        return _hold(r, tip, "QUOTE_STALE")
    ab = r.get("ask_build")
    if ab is not None and abs(a - ab) > REPRICE_CENTS:
        if (r.get("reprice_n") or 0) >= MAX_REPRICES:
            return "DROP_REPRICE_LOOP", None   # fix D4
        return "REPRICE", "ASK_MOVED"
    if c == "PROT_YES" and (a < PROT96_ASK or (r.get("bid_submit") or 0) < PROT96_BID):
        return "REPRICE", "PROT_BAND_EXIT"
    own = r.get("own_status") or ""
    if "Out" in own or "Doubtful" in own:
        return "BLOCK_OWN_STATUS", None        # fix D7
    if c in ("PROT_YES", "PROP_CEILING_NO") and r["sport"] in INJURY_SPORTS:
        ts = r.get("inj_snap_ts")
        if ts is None or now - ts > INJURY_SNAPSHOT_MAX_AGE_S:
            return _hold(r, tip, "INJURY_SNAPSHOT_STALE")   # cleared by a submit-time fetch
    return "KEEP", None


def flags(r, c) -> List[str]:
    f = []
    if r.get("inj_unseen") is True:
        f.append("NEWS_PUBLIC_UNSEEN")
    own = r.get("own_status") or ""
    if "Questionable" in own or "Day-To-Day" in own:
        f.append("OWN_STATUS_QUESTIONABLE")
    if c in ("TAIL_TOTAL_NO", "ALT_SPREAD_NO"):
        sc = r.get("sharp_change_ts")             # fix D11: change time from snapshot diffs only
        if sc is None:
            f.append("SHARP_CHANGE_UNKNOWN")
        elif r["now"] - sc > SHARP_CHANGE_MAX_AGE_S:
            f.append("SHARP_STALE")
    m = steam(r)
    if m is None:
        f.append("STEAM_BLIND")
    elif m <= STEAM_AGAINST:
        f.append("STEAM_AGAINST")
    fw, a = r.get("first_wave_price"), r.get("ask_submit")
    if fw is not None and a is not None and a - fw > REBUY_RISE:
        f.append("REBUY_AFTER_RISE")
    return f


def layer(r: Dict[str, Any]) -> Dict[str, Any]:
    c = canon_class(r.get("cls"))
    tip, src = effective_tip(r)
    action, reason = decide(r, c, tip)
    a = r.get("ask_submit")
    fw = r.get("first_wave_price")
    p = None if a is None else min(a, fw if fw is not None else a)   # fix D10: documented
    out = dict(r)
    out.update(schema="cla804.live_layer.v2", cls_canon=c, tip_eff=tip, tip_src=src,
               lead_min=None if tip is None else (tip - r["now"]) // 60,
               action=action, reason=reason, flags=flags(r, c), p_leg=p)
    return out


def selftest(path: str) -> int:
    bad = 0
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            o = layer(r)
            ok = o["action"] == r["expect"]
            ok = ok and not (set(r.get("expect_flags", [])) - set(o["flags"]))
            if r.get("expect_p_leg") is not None:
                ok = ok and abs(o["p_leg"] - r["expect_p_leg"]) < 1e-9
            print(r["id"], o["action"], "ok" if ok else "FAIL")
            bad += 0 if ok else 1
    return bad


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        sys.exit(selftest(sys.argv[2] if len(sys.argv) > 2 else "fixtures804.jsonl"))
    for line in sys.stdin:                      # JSONL in, JSONL shadow rows out
        print(json.dumps(layer(json.loads(line))))
