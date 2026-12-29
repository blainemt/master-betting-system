#!/usr/bin/env python3
"""CLA-482 post-mortem audit prototype (research only, stdlib only).

Reads a placed-leg panel (default: CLA-473 pl473.jsonl) and reproduces the
four CLA-482 audits:

  A. rescue accounting: ticket rescues for a drop rule against the exact
     random-drop null, then de-duplicated by distinct miss set and
     clustered by slate date (t over dates);
  B. same-player and cross-player same-game co-miss ratios (game-clustered z);
  C. walk-forward class selector (classes adopted only from earlier dates);
  D. per-leg shadow rows in schema cla482.pm_audit.v1.

No database, network, RFQ or order is touched. Writes only to --out.

    python3 cla482_postmortem_audit.py --selftest
    python3 cla482_postmortem_audit.py --panel PATH --out DIR
"""
import argparse
import json
import math
import os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PANEL = os.path.join(HERE, "..", "CLA-473_scripts", "pl473.jsonl")


def load(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def is_s3(r):
    return ((r["cls"] == "PROT_FLOOR_YES" and r["a"] < 0.96)
            or r["cls"] == "STD_PROP_YES" or r["sport"] == "ncaab")


DROP = {
    "P96": lambda r: r["cls"] == "PROT_FLOOR_YES" and r["a"] < 0.96,
    "STDYES": lambda r: r["cls"] == "STD_PROP_YES",
    "NCAAB": lambda r: r["sport"] == "ncaab",
    "STAND3": is_s3,
    "B85": lambda r: r["a"] < 0.85,
    "WIDE5": lambda r: r.get("w") is not None and r["w"] >= 5,
    "GAMELINE": lambda r: r["cls"] in ("ALT_SPREAD_NO", "TOTAL_FLOOR_YES",
                                       "MONEYLINE_YES", "SPREAD_YES"),
    "TAILNO": lambda r: r["cls"] == "TAIL_TOTAL_NO",
}


def null_p(n, m, k):
    """P(random k-of-n drop removes all m misses), exact."""
    if m == 0 or k < m or k >= n:
        return 0.0
    p = 1.0
    for i in range(m):
        p *= (k - i) / (n - i)
    return p


def tickets(rows, after_s3=False):
    by = defaultdict(list)
    for r in rows:
        by[r["ticket"]].append(r)
    out = []
    for legs in by.values():
        if any(r.get("mid") is None for r in legs):
            continue
        if after_s3:
            legs = [r for r in legs if not is_s3(r)]
            if not legs:
                continue
        out.append(legs)
    return out


def rescue_audit(rows, rule, after_s3=False):
    f = DROP[rule]
    per_date = defaultdict(lambda: [0, 0.0])
    sets, resc, nul = set(), 0, 0.0
    for legs in tickets(rows, after_s3):
        drop = [r for r in legs if f(r)]
        keep = [r for r in legs if not f(r)]
        m = sum(1 - r["y"] for r in legs)
        p0 = null_p(len(legs), m, len(drop)) if keep else 0.0
        hit = bool(drop and keep and all(r["y"] == 1 for r in keep)
                   and any(r["y"] == 0 for r in drop))
        d = legs[0]["d"]
        per_date[d][0] += int(hit)
        per_date[d][1] += p0
        resc += int(hit)
        nul += p0
        if hit:
            sets.add(tuple(sorted(r["tk"] + "|" + r["sd"] for r in drop
                                  if r["y"] == 0)))
    xs = [v[0] - v[1] for v in per_date.values()]
    n = len(xs)
    mu = sum(xs) / n
    sd = math.sqrt(sum((x - mu) ** 2 for x in xs) / (n - 1)) if n > 1 else 0
    return {"rule": rule, "after_s3": after_s3, "rescued": resc,
            "null": round(nul, 2), "distinct_miss_sets": len(sets),
            "dates": n, "excess": round(sum(xs), 2),
            "date_t": round(mu / (sd / math.sqrt(n)), 2) if sd else None,
            "top2_date_share": round(sum(sorted(xs)[-2:]) / sum(xs), 3)
            if sum(xs) > 0 else None}


def unique_legs(rows):
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: r["ts"]):
        if r.get("mid") is None or r.get("b") is None or r["b"] < 0.30:
            continue
        k = r["tk"] + "|" + r["sd"]
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def _pairs(g):
    q = [1 - r["mid"] for r in g]
    m = sum(1 - r["y"] for r in g)
    return m * (m - 1), sum(q) ** 2 - sum(x * x for x in q)


def _zt(items):
    n = len(items)
    dv = [o - e for o, e in items]
    mu = sum(dv) / n
    sd = math.sqrt(sum((x - mu) ** 2 for x in dv) / (n - 1))
    o = sum(i[0] for i in items)
    e = sum(i[1] for i in items)
    return {"groups": n, "obs": o, "exp": round(e, 1),
            "ratio": round(o / e, 2), "z": round(mu / (sd / math.sqrt(n)), 2)}


def comiss(rows):
    U = unique_legs(rows)
    games, units = defaultdict(list), defaultdict(list)
    for r in U:
        games[r["game"]].append(r)
        units[r["unit"]].append(r)
    unit_items = [_pairs(g) for g in units.values() if len(g) >= 2]
    cross = []
    for g in games.values():
        if len(g) < 2:
            continue
        o, e = _pairs(g)
        sub = defaultdict(list)
        for r in g:
            sub[r["unit"]].append(r)
        for s in sub.values():
            so, se = _pairs(s)
            o, e = o - so, e - se
        cross.append((o, e))
    return {"same_player": _zt(unit_items), "cross_player_same_game": _zt(cross)}


def _st(xs):
    n = len(xs)
    if not n:
        return {"n": 0}
    g = sum(r["y"] - r["mid"] for r in xs) / n
    cl = defaultdict(float)
    for r in xs:
        cl[r["game"]] += r["y"] - r["mid"] - g
    se = math.sqrt(sum(v * v for v in cl.values())) / n
    return {"n": n, "gap": round(g * 100, 1),
            "z": round(g / se, 2) if se else None}


def class_selector(rows, min_n=30, min_gap=0.02, min_z=2.0):
    K = [r for r in unique_legs(rows) if not is_s3(r)]
    dates = sorted({r["d"] for r in K})
    sel, rest, adopt = [], [], {}
    for d in dates:
        past = defaultdict(list)
        for r in K:
            if r["d"] < d:
                past[r["cls"]].append(r)
        up = set()
        for c, xs in past.items():
            s = _st(xs)
            if s["n"] >= min_n and s["gap"] >= min_gap * 100 and (s["z"] or 0) >= min_z:
                up.add(c)
        if up:
            adopt[d] = sorted(up)
        for r in K:
            if r["d"] == d:
                (sel if r["cls"] in up else rest).append(r)
    return {"adoptions": adopt, "selected": _st(sel), "rest": _st(rest)}


def shadow_rows(rows, selector_up):
    """cla482.pm_audit.v1: one row per unique placed leg."""
    unit_count = defaultdict(int)
    for r in rows:
        unit_count[(r["ticket"], r["unit"])] += 1
    out = []
    for r in unique_legs(rows):
        out.append({
            "schema": "cla482.pm_audit.v1", "slate_date": r["d"],
            "ticker": r["tk"], "side": r["sd"], "sport": r["sport"],
            "leg_class": r["cls"], "ask": r["a"], "mid": r["mid"],
            "s3_block": is_s3(r),
            "class_wf_status": ("WF_SUPPORTED" if r["cls"] in selector_up
                                else "UNPROVEN"),
            "gameline_unproven": DROP["GAMELINE"](r),
            "same_player_stack": unit_count[(r["ticket"], r["unit"])] >= 2,
            "player_exposure_key": r["unit"],
            "y": r["y"],
        })
    return out


GOLDEN = {
    ("P96", False): {"rescued": 23, "null": 5.82, "distinct_miss_sets": 17},
    ("STAND3", False): {"rescued": 31, "null": 12.1},
    ("GAMELINE", True): {"rescued": 9, "null": 5.53},
    ("TAILNO", True): {"rescued": 0, "null": 1.72},
}


def selftest(panel):
    rows = load(panel)
    for (rule, s3), want in GOLDEN.items():
        got = rescue_audit(rows, rule, s3)
        for k, v in want.items():
            assert abs(got[k] - v) < 0.011, (rule, s3, k, got[k], v)
    cm = comiss(rows)
    assert cm["same_player"]["obs"] == 406, cm
    assert cm["cross_player_same_game"]["obs"] == 3252, cm
    cs = class_selector(rows)
    assert cs["selected"]["n"] == 142, cs
    assert null_p(10, 2, 4) == (4 / 10) * (3 / 9)
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", default=DEFAULT_PANEL)
    ap.add_argument("--out", default=None)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest(a.panel)
        return
    rows = load(a.panel)
    res = {"rescue": [rescue_audit(rows, r, s) for r in DROP for s in (False, True)],
           "comiss": comiss(rows), "selector": class_selector(rows)}
    up = set()
    for v in res["selector"]["adoptions"].values():
        up |= set(v)
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        with open(os.path.join(a.out, "audit_summary.json"), "w") as fh:
            json.dump(res, fh, indent=1)
        with open(os.path.join(a.out, "shadow_pm_audit.jsonl"), "w") as fh:
            for row in shadow_rows(rows, up):
                fh.write(json.dumps(row) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
