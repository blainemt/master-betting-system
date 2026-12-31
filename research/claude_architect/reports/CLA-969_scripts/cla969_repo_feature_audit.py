#!/usr/bin/env python3
"""CLA-969 repo-feature audit: shadow-only prototype (standard library only).

STATUS: NOT RUN. python3 is refused in the CLA-969 runner, so this file was
written against the inline jq stages recorded in README.md and has never been
executed. Treat every line as unverified until `python3 -m unittest
test_cla969_repo_feature_audit.py` passes against fixture_expected_chk.jsonl
(which the jq feature stage produced).

What it does
  1. As-of pitcher features from per-start rows (strictly earlier dates only):
     Bernoulli suppression z on strikeouts per batter faced against the as-of
     league rate, cumulative Drama share log2 C(PA, K) / PA, mean per-start
     Drama share, dispersion index, market-residual rating (decay 0.7 on ladder
     hits minus the ladder sum of mids). Needs 3 prior starts and 40 batters.
  2. Walk-forward cell haircut: sum of earlier residuals / (n + 200).
  3. Walk-forward bin-selector audit: a cell is adopted when its earlier legs
     number 30 or more and the leg-level z is 2 or more, vetoed at -2 or less;
     plus the hindsight version on the full sample and a date-clustered z.
  4. Shadow writer: one JSON line per leg, schema cla969.repo_feature_shadow.v1.

What it never does: change a price, a rank, a pool or a ticket; open a
database; call the network; place or quote anything. Every row is written with
action "shadow_only" and result null.

Two deliberate differences from the jq run of 2026-12-30 (see README defects):
  * band() adds 1e-9 before comparing, so a 93c mid stored as
    0.9299999999999999 lands in 93-96 (the jq run put it in 90-93; defect D1).
  * starts_from_legs() drops repeated (date, gp, pid, rung) rows by default
    (the jq run kept the 22 repeated rows of game 824816; defect D2).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "cla969.repo_feature_shadow.v1"
ACTION = "shadow_only"
MIN_PRIOR_STARTS = 3
MIN_PRIOR_PA = 40
DECAY = 0.7
SHRINK_N = 200.0
SEL_MIN_N = 30
SEL_Z = 2.0
BAND_EPS = 1e-9

# Tercile cuts from the 315 feature-bearing starts before 2026-05-01 (pass S1 check).
CUTS_PRE_MAY_2026: Dict[str, Tuple[float, float]] = {
    "zk": (-0.5397931058398433, 0.6211249843083362),
    "elo": (-0.49853881278538836, 0.3769719699960522),
    "disp": (0.4580627705627707, 0.84058795637743),
    "drm": (0.5990007915512094, 0.6789699075227911),
}
FEATURE_LETTER = {"zk": "z", "elo": "e", "disp": "d", "drm": "m"}


# ---------------------------------------------------------------- features
def log2_choose(n: float, k: float) -> float:
    """log2 of the binomial coefficient C(n, k), via lgamma (as the jq l2c)."""
    return (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)) / math.log(2)


def h2(p: float) -> float:
    """Binary entropy in bits; 0 outside (0, 1)."""
    if p <= 0 or p >= 1:
        return 0.0
    return -(p * math.log(p) + (1 - p) * math.log(1 - p)) / math.log(2)


def starts_from_legs(legs: Iterable[dict], dedupe: bool = True) -> List[dict]:
    """Collapse ladder legs (date, gp, pid, r, y, m, kk, pa, ...) to one row per start."""
    seen = set()
    by_start: Dict[Tuple[str, int, int], List[dict]] = defaultdict(list)
    for leg in legs:
        key = (leg["date"], leg["gp"], leg["pid"], leg["r"])
        if dedupe and key in seen:
            continue
        seen.add(key)
        by_start[key[:3]].append(leg)
    out = []
    for (d, gp, pid) in sorted(by_start):
        rows = by_start[(d, gp, pid)]
        first = rows[0]
        out.append({
            "d": d, "gp": gp, "pid": pid, "kk": first.get("kk"), "pa": first.get("pa"),
            "ks": first.get("ks"), "bfe": first.get("bfe"), "rest": first.get("rest"),
            "nr": len(rows), "ek": sum(r["m"] for r in rows),
            "hits": sum(r["y"] for r in rows),
        })
    return out


def asof_features(starts: Iterable[dict]) -> List[dict]:
    """Add as-of features to per-start rows {d, gp, pid, kk, pa, ek, hits}.

    State is updated only after every start of a date has been emitted, so no
    same-date start (and no later start) reaches a feature or the league rate.
    """
    rows = sorted(starts, key=lambda s: (s["d"], s.get("gp", 0), s["pid"]))
    hist: Dict[str, List[dict]] = defaultdict(list)
    lk = 0.0
    lpa = 0.0
    out: List[dict] = []
    i = 0
    while i < len(rows):
        j = i
        while j < len(rows) and rows[j]["d"] == rows[i]["d"]:
            j += 1
        group = rows[i:j]
        plg = (lk / lpa) if lpa > 0 else None
        for s in group:
            h = hist[str(s["pid"])]
            n = len(h)
            k_cum = sum(x["k"] for x in h)
            pa_cum = sum(x["pa"] for x in h)
            f = dict(s)
            f.update(np=n, cK=k_cum, cPA=pa_cum, plg=plg)
            feats = dict(rt=None, zk=None, drc=None, h2=None, drm=None, disp=None,
                         elo=None, rmean=None)
            ok = (n >= MIN_PRIOR_STARTS and pa_cum >= MIN_PRIOR_PA and plg is not None
                  and 0 < plg < 1 and 0 < k_cum < pa_cum)
            if ok:
                rt = k_cum / pa_cum
                pos = [x for x in h if x["pa"] > 0]
                e = 0.0
                w = 0.0
                for x in h:  # oldest first; the latest start gets weight 1
                    e = e * DECAY + x["R"]
                    w = w * DECAY + 1.0
                feats = dict(
                    rt=rt,
                    zk=(k_cum - pa_cum * plg) / math.sqrt(pa_cum * plg * (1 - plg)),
                    drc=log2_choose(pa_cum, k_cum) / pa_cum,
                    h2=h2(rt),
                    drm=sum(log2_choose(x["pa"], x["k"]) / x["pa"] for x in pos) / len(pos),
                    disp=sum((x["k"] - x["pa"] * rt) ** 2 for x in h) / (pa_cum * rt * (1 - rt)),
                    elo=e / w,
                    rmean=sum(x["R"] for x in h) / n,
                )
            f.update(feats)
            out.append(f)
        for s in group:
            hist[str(s["pid"])].append({"k": s["kk"], "pa": s["pa"], "R": s["hits"] - s["ek"]})
            lk += s["kk"]
            lpa += s["pa"]
        i = j
    return out


def tercile(x: Optional[float], cuts: Tuple[float, float]) -> Optional[str]:
    if x is None:
        return None
    lo, hi = cuts
    if lo > x:
        return "L"
    if x > hi:
        return "H"
    return "M"


# ---------------------------------------------------------------- legs
def band(p: float) -> str:
    q = p + BAND_EPS
    if q >= 0.96:
        return "96+"
    if q >= 0.93:
        return "93-96"
    if q >= 0.90:
        return "90-93"
    if q >= 0.85:
        return "85-90"
    return "lt85"


def fold_leg(leg: dict) -> dict:
    """Fold a YES-quoted rung onto its favoured side. F = YES floor, C = NO ceiling."""
    m = leg["m"]
    side = "F" if m >= 0.5 else "C"
    p = m if side == "F" else 1 - m
    y = leg.get("y")
    hit = None if y is None else (y if side == "F" else 1 - y)
    ask = leg.get("ask") if side == "F" else (None if leg.get("bid") is None else 1 - leg["bid"])
    return {"sd": side, "p": p, "hit": hit, "q": ask, "band": band(p)}


def feature_cells(row: dict) -> List[str]:
    """Selector cells of one folded leg: feature letter + tercile | side | band."""
    cells = []
    for name, letter in FEATURE_LETTER.items():
        t = row.get("t_" + name)
        if t is not None:
            cells.append("%s%s|%s|%s" % (letter, t, row["sd"], row["band"]))
    return cells


# ---------------------------------------------------------------- walk-forward
def _by_date(rows: Sequence[dict]) -> List[List[dict]]:
    groups: Dict[str, List[dict]] = defaultdict(list)
    for r in rows:
        groups[r["d"]].append(r)
    return [groups[d] for d in sorted(groups)]


def wf_cell_haircut(rows: Sequence[dict], cells_of: Callable[[dict], List[str]]) -> List[dict]:
    """Return copies of rows (date order) with hc = [haircut per cell] from earlier dates.

    haircut = sum of earlier residuals e / (n + 200). Rows with e None (ungraded)
    receive a haircut but never update the state.
    """
    state: Dict[str, List[float]] = defaultdict(lambda: [0.0, 0.0])
    out = []
    for group in _by_date(rows):
        for r in group:
            c = cells_of(r)
            o = dict(r)
            o["hc"] = [state[k][0] / (state[k][1] + SHRINK_N) for k in c]
            o["nn"] = [state[k][1] for k in c]
            out.append(o)
        for r in group:
            if r.get("e") is None:
                continue
            for k in cells_of(r):
                state[k][0] += r["e"]
                state[k][1] += 1
    return out


def _cell_z(s: Sequence[float]) -> float:
    """Leg-level z of a cell state [sum e, sum p(1-p), n]; 0 below the minimum n."""
    if s[2] >= SEL_MIN_N and s[1] > 0:
        return s[0] / math.sqrt(s[1])
    return 0.0


def selector_audit(rows: Sequence[dict], cells_of: Callable[[dict], List[str]]) -> dict:
    """Walk-forward and hindsight bin selector on rows {d, p, e}.

    Returns {"rows": rows with wf_boost / wf_veto, "cells": final state,
             "hind_boost": [...], "hind_veto": [...]}.
    A row with no cell is never flagged (min of an empty list must not read as a veto).
    """
    state: Dict[str, List[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])
    out = []
    for group in _by_date(rows):
        for r in group:
            zs = [_cell_z(state[k]) for k in cells_of(r)]
            o = dict(r)
            o["wf_boost"] = bool(zs) and max(zs) >= SEL_Z
            o["wf_veto"] = bool(zs) and min(zs) <= -SEL_Z
            out.append(o)
        for r in group:
            if r.get("e") is None:
                continue
            for k in cells_of(r):
                s = state[k]
                s[0] += r["e"]
                s[1] += r["p"] * (1 - r["p"])
                s[2] += 1
    cells = {k: {"n": int(s[2]), "z": _cell_z(s)} for k, s in state.items() if s[2] >= SEL_MIN_N}
    return {
        "rows": out,
        "cells": cells,
        "hind_boost": sorted(k for k, c in cells.items() if c["z"] >= SEL_Z),
        "hind_veto": sorted(k for k, c in cells.items() if c["z"] <= -SEL_Z),
    }


def clustered_stat(rows: Sequence[dict]) -> dict:
    """Mean residual in points and its date-clustered z (cluster = slate date)."""
    graded = [r for r in rows if r.get("e") is not None]
    n = len(graded)
    if n == 0:
        return {"n": 0}
    by_d: Dict[str, float] = defaultdict(float)
    for r in graded:
        by_d[r["d"]] += r["e"]
    total = sum(by_d.values())
    se = math.sqrt(sum(v * v for v in by_d.values()))
    return {"n": n, "dates": len(by_d), "ex_pp": round(100 * total / n, 2),
            "z": (round(total / se, 2) if se > 0 else None)}


# ---------------------------------------------------------------- shadow writer
def shadow_rows(legs: Iterable[dict], starts_feat: Iterable[dict], sport: str = "MLB",
                cuts: Dict[str, Tuple[float, float]] = CUTS_PRE_MAY_2026) -> List[dict]:
    """One shadow row per leg at 85c+ on its favoured side. Flags only; no price or rank."""
    feat = {(s["d"], s["gp"], s["pid"]): s for s in starts_feat}
    rows = []
    for leg in legs:
        f = feat.get((leg["date"], leg["gp"], leg["pid"]), {})
        fold = fold_leg(leg)
        if fold["band"] == "lt85":
            continue
        row = {"d": leg["date"], "gp": leg["gp"], "pid": leg["pid"], "r": leg["r"],
               "ticker": leg.get("ticker"), "m": leg["m"], "p": fold["p"], "sd": fold["sd"],
               "band": fold["band"], "q": fold["q"],
               "e": (None if fold["hit"] is None else fold["hit"] - fold["p"])}
        for name in FEATURE_LETTER:
            row[name] = f.get(name)
            row["t_" + name] = tercile(f.get(name), cuts[name])
        rows.append(row)
    audited = selector_audit(rows, feature_cells)["rows"]
    out = []
    for r in audited:
        out.append({
            "schema": SCHEMA,
            "leg_key": r["ticker"] or "%s|%s|%s|%s" % (r["d"], r["gp"], r["pid"], r["r"]),
            "slate": r["d"],
            "sport": sport,
            "leg_class": ("YES_FLOOR" if r["sd"] == "F" else "NO_CEILING") + "_" + r["band"],
            "side": "yes" if r["sd"] == "F" else "no",
            "mid": round(r["p"], 4),
            "ask": (None if r["q"] is None else round(r["q"], 4)),
            "features": {name: r[name] for name in FEATURE_LETTER},
            "terciles": {name: r["t_" + name] for name in FEATURE_LETTER},
            "wf_boost": r["wf_boost"],
            "wf_veto": r["wf_veto"],
            "action": ACTION,
            "result": None,
        })
    return out


def _read_jsonl(path: str) -> List[dict]:
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-969 repo-feature shadow writer (shadow only)")
    ap.add_argument("--legs", required=True, help="JSONL of ladder legs (date, gp, pid, r, m, bid, ask, y, kk, pa)")
    ap.add_argument("--out", required=True, help="shadow JSONL to write")
    ap.add_argument("--keep-duplicates", action="store_true", help="keep repeated (date, gp, pid, r) rows")
    args = ap.parse_args(argv)
    legs = _read_jsonl(args.legs)
    graded = [l for l in legs if l.get("y") is not None and l.get("kk") is not None]
    starts = asof_features(starts_from_legs(graded, dedupe=not args.keep_duplicates))
    rows = shadow_rows(legs, starts)
    with open(args.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")
    sys.stderr.write("wrote %d shadow rows (action=%s)\n" % (len(rows), ACTION))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
