#!/usr/bin/env python3
"""CLA-966 shadow tagger S966-1: NBA/NHL period side markets, as-of team lean.

UNEXECUTED. Written as a port of the inline jq programs P13, P17 and P18 in
README.md (python3 needs approval in the research runner). Research-only: it
places no orders, creates no RFQs, opens no database and makes no network
call. It reads only the JSONL paths passed on the command line and writes one
JSONL file. Standard library only. live_effect is always "none".

Input rows (one period market per line, the per939_raw.jsonl layout):
  tk, sp, per, mt, ev, d, b, a, sfx, r
  b / a = YES bid / ask; sfx = ticker suffix; r = 1 if settled YES (graded rows).

Definitions (mirror of the jq):
  tight      bid > 0.001, ask < 0.999, ask - bid < 0.0501
  side leg   mt in (SPREAD, WIN) and sfx != "TIE"; team = sfx minus digits/dots
  rg         per game-period-team mean(y - mid) over that team's tight side rungs
  lean L     sum of rg on strictly earlier dates, same team and period type,
             divided by (count + 5)
  x          L_own - L_opp
  g          fewer of the two teams' prior game dates; rows need g > 2
  flag       HI if x > 0.05, LO if x < -0.045, else MD
  late       period in (4Q, 2H)
  fav        mean pre-game period WIN mid: > 0.55 FAV, < 0.45 DOG, else EVEN

Differences from the jq, on purpose:
  * Team history is keyed by (sport, team). The jq built g with the team code
    alone, so eight codes shared by an NBA and an NHL club (BOS, CHI, DAL, DET,
    MIN, PHI, TOR, UTA) pooled both clubs' dates. Set POOL_SHARED_CODES = True
    to reproduce the jq g exactly. x is the same either way.
  * Ungraded (forward) rows are tagged too; the jq panel held graded rows only.
  * Results dated after --max-result-date are never read (holdout guard).
Dates must sort chronologically as strings (MM-DD inside one season, or ISO).
"""
import argparse
import json
import math
import re
from collections import defaultdict

SCHEMA = "cla966.period_team_lean.v1"
SHRINK_K = 5
HI_CUT = 0.05
LO_CUT = -0.045
MIN_G = 3                 # jq: g > 2
TAIL_YES_MID = 0.1501     # jq: .m < 0.1501
LATE = ("4Q", "2H")
POOL_SHARED_CODES = False


def read_jsonl(path):
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def two_sided(r):
    return float(r["b"]) > 0.001 and float(r["a"]) < 0.999


def tight(r):
    return two_sided(r) and (float(r["a"]) - float(r["b"])) < 0.0501


def is_side(r):
    return r.get("mt") in ("SPREAD", "WIN") and r.get("sfx") != "TIE"


def team_of(r):
    return re.sub(r"[0-9.]", "", r["sfx"])


def mid(r):
    return (float(r["a"]) + float(r["b"])) / 2.0


def jq_round3(v):
    return math.floor(v * 1000.0 + 0.5) / 1000.0


def gkey(sp, tm):
    return tm if POOL_SHARED_CODES else (sp, tm)


def result_of(r, max_result_date):
    """Read the result only for dates inside the unsealed window."""
    if max_result_date is not None and r["d"] > max_result_date:
        return None
    v = r.get("r")
    return None if v is None else float(v)


def build(rows, only_date=None, max_result_date="12-26"):
    """Return (tagged_rows, outcomes) where outcomes[i] is y or None."""
    side = [r for r in rows if is_side(r) and tight(r)]
    teams = defaultdict(set)
    for r in side:
        teams[r["ev"]].add(team_of(r))

    acc = defaultdict(list)            # (sp, tm, per, d, ev) -> [y - mid]
    for r in side:
        y = result_of(r, max_result_date)
        if y is not None:
            acc[(r["sp"], team_of(r), r["per"], r["d"], r["ev"])].append(y - mid(r))
    hist = defaultdict(list)           # (sp, tm, per) -> [(d, rg)]
    dates = defaultdict(set)           # team key -> {d}
    for (sp, tm, per, d, _ev), v in acc.items():
        hist[(sp, tm, per)].append((d, sum(v) / len(v)))
        dates[gkey(sp, tm)].add(d)

    wsum = defaultdict(list)           # (ev, team) -> [WIN mid], any width
    for r in rows:
        if r.get("mt") == "WIN" and r.get("sfx") != "TIE" and two_sided(r):
            wsum[(r["ev"], r["sfx"])].append(mid(r))

    def lean(sp, tm, per, d):
        prior = [rg for (dd, rg) in hist[(sp, tm, per)] if dd < d]
        return sum(prior) / (len(prior) + SHRINK_K)

    def prior_dates(sp, tm, d):
        return sum(1 for dd in dates[gkey(sp, tm)] if dd < d)

    out, ys = [], []
    for r in side:
        if only_date is not None and r["d"] != only_date:
            continue
        pair = teams[r["ev"]]
        if len(pair) != 2:
            continue
        tm = team_of(r)
        opp = [t for t in sorted(pair) if t != tm][0]
        g = min(prior_dates(r["sp"], tm, r["d"]), prior_dates(r["sp"], opp, r["d"]))
        if g < MIN_G:
            continue
        l_own = lean(r["sp"], tm, r["per"], r["d"])
        l_opp = lean(r["sp"], opp, r["per"], r["d"])
        x = l_own - l_opp
        flag = "HI" if x > HI_CUT else ("LO" if x < LO_CUT else "MD")
        w = wsum.get((r["ev"], tm))
        if not w:
            fav = "NA"
        else:
            wp = jq_round3(sum(w) / len(w))
            fav = "FAV" if wp > 0.55 else ("DOG" if wp < 0.45 else "EVEN")
        m = mid(r)
        tail = m < TAIL_YES_MID
        if flag == "HI" and tail:
            action = "SHADOW_VETO_NO"
        elif flag == "LO" and tail:
            action = "SHADOW_PREFER_NO"
        else:
            action = "NONE"
        out.append({
            "schema": SCHEMA, "asof": r["d"], "tk": r.get("tk"), "ev": r["ev"],
            "sp": r["sp"], "per": r["per"], "mt": r["mt"], "team": tm, "opp": opp,
            "yes_mid": m, "yes_bid": float(r["b"]), "yes_ask": float(r["a"]),
            "lean_own": l_own, "lean_opp": l_opp, "x": x, "g": g, "flag": flag,
            "late": r["per"] in LATE, "fav": fav, "action": action,
            "live_effect": "none",
        })
        ys.append(result_of(r, max_result_date))
    return out, ys


def score(tagged, ys, sport="NBA", tail_only=False, late=None):
    """HI minus LO YES-gap difference with a date-clustered SE (jq dse).

    Returns [n_hi, n_lo, diff_pp, se_pp, z] or None when a side is empty.
    The per-date sums keep the covariance between mirrored legs.
    """
    hi, lo = [], []
    for row, y in zip(tagged, ys):
        if y is None or row["sp"] != sport:
            continue
        if tail_only and not row["yes_mid"] < TAIL_YES_MID:
            continue
        if late is not None and row["late"] != late:
            continue
        e = (row["asof"], y - row["yes_mid"])
        if row["flag"] == "HI":
            hi.append(e)
        elif row["flag"] == "LO":
            lo.append(e)
    nh, nl = len(hi), len(lo)
    if nh == 0 or nl == 0:
        return None
    diff = sum(v for _, v in hi) / nh - sum(v for _, v in lo) / nl
    by_date = defaultdict(float)
    for d, v in hi:
        by_date[d] += v / nh
    for d, v in lo:
        by_date[d] -= v / nl
    se = math.sqrt(sum(s * s for s in by_date.values()))
    z = round(diff / se, 2) if se > 0 else None
    return [nh, nl, round(diff * 100, 2), round(se * 100, 2), z]


def main():
    ap = argparse.ArgumentParser(description="CLA-966 S966-1 shadow tagger (research only)")
    ap.add_argument("markets", nargs="+", help="JSONL period-market files (history plus rows to tag)")
    ap.add_argument("--date", default=None, help="tag only this date (same format as field d)")
    ap.add_argument("--max-result-date", default="12-26", help="results after this date are never read")
    ap.add_argument("--out", required=True, help="output JSONL path")
    ap.add_argument("--score", action="store_true", help="print HI minus LO checks on graded rows")
    args = ap.parse_args()

    rows = []
    for path in args.markets:
        rows.extend(read_jsonl(path))
    tagged, ys = build(rows, only_date=args.date, max_result_date=args.max_result_date)
    with open(args.out, "w", encoding="utf-8") as fh:
        for row in tagged:
            fh.write(json.dumps(row, separators=(",", ":")) + "\n")
    summary = {"schema": SCHEMA, "rows": len(tagged), "live_effect": "none"}
    for name in ("SHADOW_VETO_NO", "SHADOW_PREFER_NO", "NONE"):
        summary[name] = sum(1 for row in tagged if row["action"] == name)
    if args.score:
        # jq P18 goldens on f966_s3 (g pooled, so set POOL_SHARED_CODES = True to
        # match): diff_all [8381, 8327, 6.03, 2.23, 2.7], diff_c [2478, 2572,
        # 4.48, 1.84, 2.44], diff_late_all [2515, 2669, 13.52, 4.38, 3.09].
        summary["diff_all"] = score(tagged, ys)
        summary["diff_c"] = score(tagged, ys, tail_only=True)
        summary["diff_late_all"] = score(tagged, ys, late=True)
        summary["diff_early_all"] = score(tagged, ys, late=False)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
