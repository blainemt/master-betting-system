#!/usr/bin/env python3
"""CLA-910 shadow writer and forward scorer: NBA self-creation tier (catalog NBA-07), pass 4.

STATUS: NOT EXECUTED. python3 needs approval in the parallel-worker runner, so every
number in the CLA-910 report came from the inline jq programs listed in README.md.
This file is the Python port of those stages. Run test_selfcheck() before trusting it.

LOG ONLY. This module never changes a leg probability, never vetoes a leg, never
talks to Kalshi and never opens a SQLite database. The leg probability stays the
Kalshi mid (p_leg = mid). Inputs are JSONL files; output is a JSONL shadow feed.

Schema id: cla910.nba07.tier_shadow.v1
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from typing import Dict, Iterable, List, Optional

SCHEMA = "cla910.nba07.tier_shadow.v1"

# Frozen constants. Tier cuts are the 33rd/67th percentiles of pre-Dec-3 feature rows
# (CLA-608). The SD proxy is the CLA-145 formula. Do not re-fit these on graded data.
TIER_H = 5.2            # sc36 >= 5.2 self-created attempts per 36 minutes -> "H"
TIER_L = 2.6            # sc36 <  2.6 -> "L"; otherwise "M"
SD_A = 1.6              # sd_proxy = 1.6 * sqrt(m20 + 1)
WIDTH_BLOCK_C = 5       # execution guard from CLA-125/CLA-781 (not a CLA-910 rule)
MAX_FEATURE_AGE_DAYS = 14
HOLDOUT_FIRST_SEALED = "2026-12-27"   # do not grade these dates until Blaine opens them

SERIES = {"KXNBAPTS": "PTS", "KXNBAREB": "REB", "KXNBAAST": "AST", "KXNBA3PT": "3PT",
          "KXNBAPTSPROT": "PTSPROT", "KXNBAREBPROT": "REBPROT",
          "KXNBAASTPROT": "ASTPROT", "KXNBA3PTPROT": "3PTPROT"}


def tier_of(sc36: Optional[float]) -> Optional[str]:
    if sc36 is None:
        return None
    if sc36 >= TIER_H:
        return "H"
    if sc36 < TIER_L:
        return "L"
    return "M"


def parse_ticker(ticker: str) -> Optional[dict]:
    """KXNBAREB-26DEC26CHAATL-ATLNALEXANDERWALKER7-8 -> series, game token, player token, rung."""
    p = ticker.split("-")
    if len(p) != 4 or p[0] not in SERIES:
        return None
    try:
        k = float(p[3])
    except ValueError:
        return None
    return {"series": SERIES[p[0]], "game": p[1], "tok": p[2], "k": k}


def load_features(path: str) -> Dict[str, List[dict]]:
    """tok910.jsonl rows: {tok, dt, sc36, scs, um, scm, a3sh, m20, min20, pl}.
    Each row must already be strictly as-of (built only from games before dt)."""
    by_tok: Dict[str, List[dict]] = defaultdict(list)
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            by_tok[r["tok"]].append(r)
    for rows in by_tok.values():
        rows.sort(key=lambda r: r["dt"])
    return by_tok


def asof_feature(by_tok: Dict[str, List[dict]], tok: str, slate_date: str) -> Optional[dict]:
    """Last feature row dated on or before the slate date (same-date rows are pre-game)."""
    best = None
    for r in by_tok.get(tok, ()):
        if r["dt"] <= slate_date:
            best = r
        else:
            break
    return best


def _days(a: str, b: str) -> int:
    from datetime import date
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def shadow_row(leg: dict, by_tok: Dict[str, List[dict]]) -> Optional[dict]:
    """leg: {ticker, side, bid, ask, slate_date}. Returns one shadow row or None."""
    tk = parse_ticker(leg["ticker"])
    if tk is None:
        return None
    bid, ask = leg.get("bid"), leg.get("ask")
    if bid is None or ask is None or bid <= 0:
        return None
    mid = (ask + bid) / 2.0
    width_c = round((ask - bid) * 100)
    f = asof_feature(by_tok, tk["tok"], leg["slate_date"])
    tier = tier_of(f["sc36"]) if f else None
    age = _days(f["dt"], leg["slate_date"]) if f else None
    z = None
    if f and tk["series"].startswith("PTS") and f.get("m20") is not None:
        sd = SD_A * math.sqrt(f["m20"] + 1.0)
        z = ((tk["k"] - 0.5 - f["m20"]) / sd) if leg["side"] == "no" else ((f["m20"] - tk["k"] + 0.5) / sd)
    flags: List[str] = []
    stale = age is not None and age > MAX_FEATURE_AGE_DAYS
    if tier and not stale and width_c <= WIDTH_BLOCK_C and mid >= 0.90:
        base = tk["series"].replace("PROT", "")
        if base == "REB" and tier == "L":
            flags.append("REB_LC_90")            # lead: +4.0 pp vs mid in-sample, WF t 2.26
        if leg["side"] == "yes" and tier == "H":
            flags.append("YES_H_FLOOR_90")       # lead: -1.7 pp vs mid, L minus H paired t 2.59
        if leg["side"] == "yes" and tier == "L":
            flags.append("YES_L_FLOOR_90")
        if base == "PTS" and leg["side"] == "no" and tier == "H" and (f.get("m20") or 0) >= 20:
            flags.append("STAR_NO_90")           # CLA-144 audit cell, 26 legs, not forward-tested
    return {
        "schema": SCHEMA,
        "leg_id": f'{leg["ticker"]}:{leg["side"]}',
        "slate_date": leg["slate_date"],
        "series": tk["series"], "side": leg["side"], "k": tk["k"],
        "mid": round(mid, 4), "ask": ask, "width_c": width_c,
        "p_leg": round(mid, 4),                  # never shifted by this module
        "tier": tier, "sc36": (f or {}).get("sc36"),
        "eff_gap": (None if not f or f.get("um") is None or f.get("scm") is None
                    else round(f["um"] - f["scm"], 4)),
        "feature_date": (f or {}).get("dt"), "feature_age_days": age, "feature_stale": stale,
        "m20": (f or {}).get("m20"), "z_cushion": (None if z is None else round(z, 3)),
        "flags": flags,
        "retired_flags": ["LC_NO"],              # low-creator points NO: failed on unseen legs
        "action": "LOG_ONLY",
        "y": None,                               # filled by the grader after settlement
    }


def write_shadow(legs: Iterable[dict], by_tok: Dict[str, List[dict]], out_path: str) -> int:
    n = 0
    with open(out_path, "w") as out:
        for leg in legs:
            row = shadow_row(leg, by_tok)
            if row is not None:
                out.write(json.dumps(row, sort_keys=True) + "\n")
                n += 1
    return n


def forward_score(rows: Iterable[dict], flag: str, control) -> dict:
    """Per-date paired score for one flag against a control set.

    rows: graded shadow rows (y in {0,1}). control(row) -> True for comparison legs.
    Statistic: per slate date, mean(y - mid) on flagged legs minus mean(y - mid) on control
    legs; t = mean / (sd / sqrt(dates)). Promotion needs t >= 3.0 on dates after the holdout
    is opened, at least 20 dates and 300 flagged legs (report section 9)."""
    by_date: Dict[str, Dict[str, List[float]]] = defaultdict(lambda: {"f": [], "c": []})
    n_flag = 0
    for r in rows:
        if r.get("y") is None or r["slate_date"] < HOLDOUT_FIRST_SEALED:
            continue
        resid = r["y"] - r["mid"]
        if flag in r.get("flags", ()):
            by_date[r["slate_date"]]["f"].append(resid)
            n_flag += 1
        elif control(r):
            by_date[r["slate_date"]]["c"].append(resid)
    diffs = [sum(v["f"]) / len(v["f"]) - sum(v["c"]) / len(v["c"])
             for v in by_date.values() if v["f"] and v["c"]]
    n = len(diffs)
    if n < 2:
        return {"flag": flag, "dates": n, "n_flag": n_flag, "t": None}
    mu = sum(diffs) / n
    sd = math.sqrt(sum((d - mu) ** 2 for d in diffs) / (n - 1))
    t = mu / (sd / math.sqrt(n)) if sd > 0 else None
    return {"flag": flag, "dates": n, "n_flag": n_flag, "mean_pp": round(mu * 100, 2),
            "t": (None if t is None else round(t, 2)),
            "promote": bool(t is not None and t >= 3.0 and n >= 20 and n_flag >= 300)}


def test_selfcheck() -> None:
    """Golden checks against the jq run (see README.md). Unexecuted in the CLA-910 session."""
    assert tier_of(5.2) == "H" and tier_of(2.59) == "L" and tier_of(3.44) == "M"
    tk = parse_ticker("KXNBAPTS-26DEC03CLECHI-CHIBHIELD8-10")
    assert tk == {"series": "PTS", "game": "26DEC03CLECHI", "tok": "CHIBHIELD8", "k": 10.0}
    feats = {"CHIBHIELD8": [{"tok": "CHIBHIELD8", "dt": "2026-12-03", "sc36": 3.4437,
                             "um": 0.2581, "scm": 0.2694, "m20": 7.0833}]}
    row = shadow_row({"ticker": "KXNBAPTS-26DEC03CLECHI-CHIBHIELD8-10", "side": "yes",
                      "bid": 0.70, "ask": 0.71, "slate_date": "2026-12-03"}, feats)
    assert row["tier"] == "M" and row["width_c"] == 1 and abs(row["mid"] - 0.705) < 1e-9
    assert row["p_leg"] == row["mid"] and row["action"] == "LOG_ONLY" and row["flags"] == []
    # z = (7.0833 - 10 + 0.5) / (1.6 * sqrt(8.0833)) = -0.531
    assert abs(row["z_cushion"] - (-0.531)) < 0.002
    reb = shadow_row({"ticker": "KXNBAREB-26DEC03CLECHI-CHIBHIELD8-2", "side": "yes",
                      "bid": 0.92, "ask": 0.93, "slate_date": "2026-12-20"},
                     {"CHIBHIELD8": [{"tok": "CHIBHIELD8", "dt": "2026-12-03", "sc36": 1.0}]})
    assert reb["feature_stale"] is True and reb["flags"] == []      # 17 days old: no flag


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selfcheck":
        test_selfcheck()
        print("selfcheck ok")
    elif len(sys.argv) == 4:
        feats_ = load_features(sys.argv[1])
        with open(sys.argv[2]) as fh_:
            legs_ = [json.loads(x) for x in fh_]
        print(write_shadow(legs_, feats_, sys.argv[3]), "rows")
    else:
        print("usage: cla910_creation_tier_shadow.py FEATURES.jsonl LEGS.jsonl OUT.jsonl | --selfcheck")
