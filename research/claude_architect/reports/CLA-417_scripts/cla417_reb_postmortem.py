#!/usr/bin/env python3
"""CLA-417 rebound-chance conversion post-mortem and pre-bet shadow tagger.

Research prototype. NEVER EXECUTED in the authoring session (python3 was refused in the
parallel runner); every number in the report came from the inline jq programs in
README.md. Run `python3 cla417_reb_postmortem.py --selftest` before any use.

Inert by construction: every row it writes has promoted=False, action="NONE", stake_usd=0.
It never places, sizes, or edits tickets and never opens a database.

Inputs (all JSONL, read-only):
  --legs      unique legs in the p417.jsonl layout (tkr, side, prot, ask, k, y?, ntk,
              c20s, cvp, hot, pbs, mu0, pmin, last)
  --box       optional realised player-games in the CLA-228 hist228.jsonl layout
              (id, d, sec, dc, oc, dr, orb, min)
  --slate     slate date YYYY-MM-DD (as-of date for staleness)
Outputs:
  --out-prebet      one cla417.reb.prebet.v1 row per leg
  --out-postmortem  one cla417.reb.postmortem.v1 row per graded leg with a box row
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from typing import Dict, Iterable, List, Optional

CHANCES_PER_SECOND = 65.0 / 2160.0  # ~65 on-floor rebound chances per 36 minutes (CLA-138)
MINUTES_SHOCK_RATIO = 0.75          # realised / expected seconds below this = minutes shock
EARLY_EXIT_RATIO = 0.50             # below this the miss is the kind Protection could cover
LOW_CHANCE_PER36 = 55.0             # on-floor chances per 36 below this = chance-volume miss
PROT_GATE_LO, PROT_GATE_HI = 0.90, 0.96
THIN_ASK, THIN_PBS = 0.90, 0.90
MODEL_SAFER_GAP = 0.05
STALE_DAYS = 3
EXPOSURE_SHARE_CAP = 0.25           # share of a wave's tickets carrying one leg

PREBET_SCHEMA = "cla417.reb.prebet.v1"
POSTMORTEM_SCHEMA = "cla417.reb.postmortem.v1"


def decompose(sec: float, chances: float, rebounds: float, pmin: float, c20s: float) -> Dict[str, float]:
    """Exact identity: rebounds - expected = d_minutes + d_chances + d_conversion."""
    se = pmin * 60.0
    re = CHANCES_PER_SECOND
    ra = chances / sec if sec > 0 else 0.0
    ca = rebounds / chances if chances > 0 else 0.0
    expected = se * re * c20s
    d_min = (sec - se) * re * c20s
    d_ch = sec * (ra - re) * c20s
    d_cv = sec * ra * (ca - c20s)
    return {
        "expected": expected,
        "d_minutes": d_min,
        "d_chances": d_ch,
        "d_conversion": d_cv,
        "residual": rebounds - expected - (d_min + d_ch + d_cv),
        "minutes_ratio": sec / se if se > 0 else None,
        "chances_per36": chances / sec * 2160.0 if sec > 0 else None,
        "conversion_real": ca,
    }


def miss_class(minutes_ratio: Optional[float], chances_per36: Optional[float]) -> str:
    if minutes_ratio is not None and minutes_ratio < EARLY_EXIT_RATIO:
        return "EARLY_EXIT"
    if minutes_ratio is not None and minutes_ratio < MINUTES_SHOCK_RATIO:
        return "MINUTES_SHOCK"
    if chances_per36 is not None and chances_per36 < LOW_CHANCE_PER36:
        return "CHANCE_VOLUME"
    return "CONVERSION_DRAW"


def dominant_term(d: Dict[str, float]) -> str:
    terms = {"minutes": d["d_minutes"], "chances": d["d_chances"], "conversion": d["d_conversion"]}
    return max(terms, key=lambda k: abs(terms[k]))


def stale_days(last: Optional[str], slate: str) -> Optional[int]:
    if not last:
        return None
    return (dt.date.fromisoformat(slate) - dt.date.fromisoformat(last)).days


def prebet_flags(leg: dict, slate: str, wave_tickets: Optional[int] = None) -> List[str]:
    """Shadow flags. None of these is promoted; see report section 8."""
    f: List[str] = []
    ask = leg.get("ask")
    side = leg.get("side")
    pbs = leg.get("pbs")
    if ask is None:
        return ["NO_ASK"]
    if leg.get("prot") and side == "yes" and PROT_GATE_LO <= ask < PROT_GATE_HI:
        f.append("PROT_YES_90_96")          # reference: CLA-394 G1 price gate
    if ask >= THIN_ASK and pbs is not None and pbs < THIN_PBS:
        f.append("THIN_BINOMIAL")           # CLA-138 shadow flag
    sd = stale_days(leg.get("last"), slate)
    if side == "no" and pbs is not None and pbs - ask >= MODEL_SAFER_GAP:
        f.append("NO_MODEL_SAFER")
        if sd is not None and sd > STALE_DAYS:
            f.append("NO_MODEL_SAFER_STALE")
    if sd is not None and sd > STALE_DAYS:
        f.append("STALE_HISTORY")
    if wave_tickets and leg.get("ntk") and leg["ntk"] / wave_tickets > EXPOSURE_SHARE_CAP:
        f.append("WAVE_EXPOSURE")
    cvp = leg.get("cvp")
    if cvp is not None:                     # logged only: null in this review
        if side == "yes" and cvp < -0.2:
            f.append("LOG_LOWCONV_YES")
        if side == "no" and cvp > 0.2:
            f.append("LOG_HICONV_NO")
    return f


def prebet_row(leg: dict, slate: str, wave_tickets: Optional[int] = None) -> dict:
    flags = prebet_flags(leg, slate, wave_tickets)
    mu0 = leg.get("mu0")
    k = leg.get("k")
    return {
        "schema": PREBET_SCHEMA,
        "slate_date": slate,
        "ticker": leg.get("tkr"),
        "side": leg.get("side"),
        "protected": bool(leg.get("prot")),
        "rung": k,
        "ask": leg.get("ask"),
        "leg_p_booked": leg.get("ask"),     # book the mid/ask, never the ladder (CLA-323)
        "ladder_p_side": leg.get("pbs"),
        "conv_shrunk_20": leg.get("c20s"),
        "conv_vs_position_log": leg.get("cvp"),
        "conv_hot_log": leg.get("hot"),
        "cushion_mean_over_rung": (mu0 / k) if (mu0 is not None and k) else None,
        "stale_days": stale_days(leg.get("last"), slate),
        "tickets_carrying": leg.get("ntk"),
        "flags": flags,
        "promoted": False,
        "action": "NONE",
        "stake_usd": 0.0,
    }


def postmortem_row(leg: dict, box: Optional[dict]) -> Optional[dict]:
    if leg.get("y") is None or box is None:
        return None
    if leg.get("pmin") is None or leg.get("c20s") is None:
        return None
    ch = box["dc"] + box["oc"]
    rb = box["dr"] + box["orb"]
    d = decompose(box["sec"], ch, rb, leg["pmin"], leg["c20s"])
    return {
        "schema": POSTMORTEM_SCHEMA,
        "ticker": leg.get("tkr"),
        "side": leg.get("side"),
        "protected": bool(leg.get("prot")),
        "rung": leg.get("k"),
        "ask": leg.get("ask"),
        "result": "hit" if leg["y"] == 1 else "miss",
        "rebounds": rb,
        "chances": ch,
        "minutes_box": box.get("min"),
        **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items()},
        "miss_class": miss_class(d["minutes_ratio"], d["chances_per36"]) if leg["y"] == 0 else None,
        "dominant_term": dominant_term(d) if leg["y"] == 0 else None,
        "protection_coverable": (leg["y"] == 0 and d["minutes_ratio"] is not None
                                 and d["minutes_ratio"] < EARLY_EXIT_RATIO),
        "tickets_carrying": leg.get("ntk"),
        "sole_miss_tickets": leg.get("sole"),
    }


def ticket_drop_replay(ticket_legs: List[dict], drop) -> dict:
    """Drop flagged legs from one ticket; multiplier = 1/prod(ask) of what is left (approximation)."""
    kept = [l for l in ticket_legs if not drop(l)]
    base_miss = sum(1 for l in ticket_legs if l.get("res") == "miss")
    new_miss = sum(1 for l in kept if l.get("res") == "miss")
    mult = 1.0
    for l in kept:
        if l.get("res") != "void" and l.get("ask"):
            mult /= l["ask"]
    return {"base_miss": base_miss, "new_miss": new_miss, "flipped": base_miss > 0 and new_miss == 0,
            "dropped": len(ticket_legs) - len(kept), "multiplier": mult}


def read_jsonl(path: str) -> Iterable[dict]:
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def _selftest() -> None:
    d = decompose(1800, 60, 3, 30, 0.1)
    assert abs(d["d_minutes"]) < 1e-9
    assert abs(d["d_chances"] - 0.583333) < 1e-5, d
    assert abs(d["d_conversion"] + 3.0) < 1e-9, d
    assert abs(d["expected"] - 5.416667) < 1e-5, d
    assert abs(d["residual"]) < 1e-9
    assert miss_class(0.4, 70) == "EARLY_EXIT"
    assert miss_class(0.7, 70) == "MINUTES_SHOCK"
    assert miss_class(1.0, 50) == "CHANCE_VOLUME"
    assert miss_class(1.0, 65) == "CONVERSION_DRAW"
    leg = {"tkr": "KXNBAREBPROT-26DEC28AAABBB-AAAXPLAYER1-4", "side": "yes", "prot": True, "ask": 0.93,
           "k": 4, "pbs": 0.88, "mu0": 7.0, "cvp": -0.3, "last": "2026-12-20", "ntk": 9}
    f = prebet_flags(leg, "2026-12-28", wave_tickets=30)
    assert f == ["PROT_YES_90_96", "THIN_BINOMIAL", "STALE_HISTORY", "WAVE_EXPOSURE", "LOG_LOWCONV_YES"], f
    no_leg = {"side": "no", "ask": 0.86, "pbs": 0.97, "last": "2026-12-20", "cvp": 0.5}
    f2 = prebet_flags(no_leg, "2026-12-26")
    assert f2 == ["NO_MODEL_SAFER", "NO_MODEL_SAFER_STALE", "STALE_HISTORY", "LOG_HICONV_NO"], f2
    row = prebet_row(leg, "2026-12-28", 30)
    assert row["promoted"] is False and row["action"] == "NONE" and row["stake_usd"] == 0.0
    assert abs(row["cushion_mean_over_rung"] - 1.75) < 1e-9
    t = [{"res": "hit", "ask": 0.9, "f": False}, {"res": "miss", "ask": 0.8, "f": True}]
    r = ticket_drop_replay(t, lambda l: l["f"])
    assert r["flipped"] and abs(r["multiplier"] - 1 / 0.9) < 1e-9
    print("selftest ok")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs")
    ap.add_argument("--box")
    ap.add_argument("--slate")
    ap.add_argument("--wave-tickets", type=int)
    ap.add_argument("--out-prebet")
    ap.add_argument("--out-postmortem")
    a = ap.parse_args(argv)
    if a.selftest:
        _selftest()
        return 0
    if not (a.legs and a.slate):
        ap.error("--legs and --slate are required")
    legs = list(read_jsonl(a.legs))
    boxes: Dict[str, dict] = {}
    if a.box:
        for b in read_jsonl(a.box):
            boxes[f"{b['id']}|{b['d']}"] = b
    if a.out_prebet:
        with open(a.out_prebet, "w") as fh:
            for leg in legs:
                fh.write(json.dumps(prebet_row(leg, a.slate, a.wave_tickets)) + "\n")
    if a.out_postmortem:
        with open(a.out_postmortem, "w") as fh:
            for leg in legs:
                row = postmortem_row(leg, boxes.get(f"{leg.get('id')}|{leg.get('dt')}"))
                if row is not None:
                    fh.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
