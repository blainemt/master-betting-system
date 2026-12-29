"""CLA-808 G766 v2: *PROT YES twin/injury/in-play gate (research prototype, shadow only).

Pure function port of stage_g766v2.jq. NOT EXECUTED in the CLA-808 runner (python3 refused);
the jq stage is the executed reference and fixtures_expected.jsonl is its output.

Input row (one candidate *PROT YES leg at one clock), all times epoch seconds UTC:
  stage, build, now, leg, sport, series, player, rung, side, ask, bid,
  start, start_src, inj_label, inj_ts, inj_changed, model_gen, model_p,
  twin_tk, twin_src in {placer_get, pool_get, tracker, none}, twin = {t, a, b} | None
Output row: schema cla808.g766.v2 (see report section 6).

No network, no orders, no file writes. Research only.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from typing import Any, Mapping, Optional

SCHEMA = "cla808.g766.v2"

CFG = {
    "floor": 0.90,             # Blaine's requested probability floor (pass the live value)
    "a96": 0.96,               # *PROT YES ask anchor band (CLA-741/766)
    "maxage": {"placer_get": 60, "pool_get": 900, "tracker": 5400},
    "inj_max_s": 1800,
    "r_prot": 0.011,           # early-exit protection rate, 11/972 unique graded legs Dec 1-26
    "prem_shadow_c": 3,
    "gap96_c": 90,
    "ok_start": ["odds_api_commence", "espn", "espn_scoreboard", "verified"],
    "ok_inj": ["active", "not listed", "available", "probable"],
    "allow_inplay": False,
}


def _c(x: float) -> int:
    """Integer cents, round-half-away-from-zero like jq round (CLA-718 float trap)."""
    v = x * 100.0
    return int(v + 0.5) if v >= 0 else -int(-v + 0.5)


def _r1(x: Optional[float]) -> Optional[float]:
    if x is None:
        return None
    v = x * 10.0
    r = int(v + 0.5) if v >= 0 else -int(-v + 0.5)
    return r / 10.0


def _iso(t: Optional[float]) -> Optional[str]:
    if t is None:
        return None
    return datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def twin_ticker(prot_ticker: str) -> str:
    """Strip PROT from the series segment only (Protas trap, CLA-709/712)."""
    head, *rest = prot_ticker.split("-")
    return "-".join([head.replace("PROT", "", 1)] + rest)


def is_prot_yes(x: Mapping[str, Any]) -> bool:
    return "PROT" in str(x.get("series") or "") and (x.get("side") or "yes") == "yes"


def g766v2(x: Mapping[str, Any], cfg: Mapping[str, Any] = CFG) -> dict:
    k = cfg
    if not is_prot_yes(x):
        return {"schema": SCHEMA, "stage": x.get("stage"), "leg": x.get("leg"),
                "verdict": "N/A", "reasons": [], "shadow": []}
    now = x["now"]
    ask = x["ask"]
    bid = x.get("bid")
    tq = x.get("twin")
    tage = None
    if tq is not None and tq.get("a") is not None and tq.get("b") is not None and tq["b"] > 0:
        tage = now - tq["t"]
    tmax = k["maxage"].get(x.get("twin_src") or "tracker", 0)
    tfresh = tage is not None and 0 <= tage <= tmax
    tm = (_c(tq["a"]) + _c(tq["b"])) / 2 if tfresh else None
    pm = (_c(ask) + _c(bid)) / 2 if (bid is not None and bid > 0) else None
    prem = (_c(ask) - tm) if tm is not None else None
    pv = k["r_prot"] * tm if tm is not None else None
    xs = (pm - tm - pv) if (tm is not None and pm is not None) else None
    if ask >= k["a96"]:
        pu = ask
    elif tm is not None:
        pu = tm / 100
    else:
        pu = None
    start = x.get("start")
    sv = start is not None and (x.get("start_src") or "") in k["ok_start"]
    inplay = bool(sv and now >= start)
    iage = None if x.get("inj_ts") is None else now - x["inj_ts"]
    il = str(x.get("inj_label") or "").lower()

    hard = []
    if not sv:
        hard.append("START_UNVERIFIED")
    if inplay and not k["allow_inplay"]:
        hard.append("INPLAY_PROT_PRETIP_FAIR")
    if ask < k["a96"]:
        hard.append("PROT_YES_LT_96")
    if ask < k["a96"] and tm is None:
        hard.append("NO_FRESH_TWIN")
    if pu is None or pu < k["floor"]:
        hard.append("P_USE_BELOW_FLOOR")
    if il != "" and il not in k["ok_inj"]:
        hard.append("INJURY_DESIGNATED")
    hold = []
    if iage is None or iage < 0 or iage > k["inj_max_s"]:
        hold.append("INJ_SOURCE_STALE")
    if x.get("inj_changed") is True:
        hold.append("INJ_CHANGED_REQUOTE")
    sh = []
    if prem is not None and ask < k["a96"]:
        sh.append("PREM_GE_3C" if prem >= k["prem_shadow_c"] else "PREM_LT_3C")
    if ask >= k["a96"] and tm is not None and tm < k["gap96_c"]:
        sh.append("TWIN_GAP_96")
    if ask < k["a96"] and pu is not None and pu >= k["floor"]:
        sh.append("TWIN_FLOOR_WOULD_PASS")
    if xs is not None and xs >= 2:
        sh.append("EXCESS_PREM_GE_2C")

    p_ev = None if pu is None else round(pu * (1 + k["r_prot"]) * 10000) / 10000
    verdict = "BLOCK" if hard else ("HOLD" if hold else "PASS")
    mg = x.get("model_gen")
    return {
        "schema": SCHEMA, "stage": x.get("stage"), "build": x.get("build"), "now_utc": _iso(now),
        "leg": x.get("leg"), "sport": x.get("sport"), "series": x.get("series"),
        "player": x.get("player"), "rung": x.get("rung"),
        "prot_ask": ask, "prot_bid": bid, "prot_mid_c": pm,
        "prot_w_c": (_c(ask) - _c(bid)) if pm is not None else None,
        "twin_ticker": x.get("twin_tk"), "twin_src": "none" if tq is None else x.get("twin_src"),
        "twin_age_s": tage, "twin_fresh": tfresh, "twin_mid_c": tm,
        "twin_w_c": (_c(tq["a"]) - _c(tq["b"])) if tfresh else None,
        "prot_premium_c": prem, "prot_value_c": _r1(pv), "excess_premium_c": _r1(xs),
        "p_use": pu, "p_hit": pu, "p_ev": p_ev,
        "dabble_p": (tm / 100) if tm is not None else None,
        "start_utc": _iso(start) if start else None, "start_src": x.get("start_src"),
        "start_verified": sv, "inplay": inplay,
        "min_since_start": _r1((now - start) / 60) if sv else None,
        "inj_label": x.get("inj_label"), "inj_age_s": iage,
        "model_age_h": _r1((now - mg) / 3600) if mg else None,
        "model_p": x.get("model_p"),
        "verdict": verdict, "reasons": hard + hold, "shadow": sh, "y": None,
    }


def settle_value(result: str, fair: Optional[float]) -> Optional[float]:
    """Grading helper (post-seal only). *PROT early exit settles 'scalar' at the pre-tip fair
    price; the house grader books it void. For the ticket all-hit event it is NOT a hit."""
    if result == "yes":
        return 1.0
    if result == "no":
        return 0.0
    if result == "scalar":
        return fair
    return None


def main(argv=None) -> int:
    for line in sys.stdin:
        line = line.strip()
        if line:
            print(json.dumps(g766v2(json.loads(line)), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
