#!/usr/bin/env python3
"""CLA-496 prototype: fully as-of MLB quick-hook (MLB-04) replay.

Fixes the CLA-447 port's look-ahead (full-season team labels, fixed -0.020 cut):
  * team labels rebuilt per test month from earlier starts only (co-occurrence stand-in;
    in 2027 pass --team-ids to use Stats API team ids instead),
  * tq cut points and L-cell haircuts from earlier months only,
  * paired ticket replay (mid-rank baseline vs tag policies) with a replacement audit,
  * shadow rows in schema cla496.mlb_hook.leg.v2 (action always "none").

NOT RUN in the CLA-496 session (python3 refused by the parallel runner). The jq programs
in README.md produced every number in the report. Research only: reads JSONL extracts,
writes beside itself, never touches a database, the network or live code.

Expected (jq run): f496_wf rows 3556; floor L n 454 exc +0.0223; ceil L n 752 exc -0.0200;
Brier gain z floors -0.73, ceilings +0.54; ceil4 veto-L paired 2 rescued / 11 broken.
"""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

K_TEAM, K_PIT, K_LG = 15, 5, 100
PRIOR_QH, PRIOR_SHORT, PRIOR_PA = 0.12, 0.15, 22.0
SHRINK_CELL = 200
TEST_MONTHS = ("2026-05", "2026-06", "2026-07", "2026-08", "2026-09")


def read_jsonl(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def exit_class(pa, np_):
    if pa <= 9:
        return "OPENER"
    if pa <= 18 and np_ < 85:
        return "QUICK_HOOK"
    if pa <= 18:
        return "PITCH_CAP"
    return "TTO3_REACHED"


# ---------------------------------------------------------------- labels (as of a cut date)
def cooccurrence_labels(starts, pg, cut_date, min_starts=6, share=0.4, min_co=3):
    """CLA-447 try3 rule using only starts dated before cut_date. Returns {starter: label}."""
    by_game = defaultdict(list)
    for r in pg:
        by_game[r["game_pk"]].append(r["pitcher"])
    st_by_game = defaultdict(list)
    for s in starts:
        if s["date"] < cut_date:
            st_by_game[s["gp"]].append(s["pid"])
    co = defaultdict(lambda: defaultdict(int))
    ngames = defaultdict(set)
    for gp, ss in st_by_game.items():
        for s in ss:
            ngames[s].add(gp)
            for p in by_game.get(gp, []):
                if p not in ss:
                    co[s][p] += 1
    edges = []
    for s, g in ngames.items():
        n = len(g)
        if n < min_starts:
            continue
        for p, c in co[s].items():
            if c >= min_co and c >= share * n:
                edges.append((s, p))
    # connected components: label = min node id (matches the jq's 25 min-propagation sweeps)
    lab = {}
    for a, b in edges:
        lab.setdefault(a, a)
        lab.setdefault(b, b)
    for _ in range(25):
        changed = False
        for a, b in edges:
            m = min(lab[a], lab[b])
            if lab[a] != m or lab[b] != m:
                lab[a] = lab[b] = m
                changed = True
        if not changed:
            break
    return {s: lab.get(s) for s in ngames}


# ---------------------------------------------------------------- as-of features
def features(starts, box, labels):
    rows = []
    for s in starts:
        b = box.get((s["gp"], s["pid"]))
        if b is None:
            continue
        rows.append(dict(s, pa=b["pa"], np=b["pitches"], k=b["k"], tm=labels.get(s["pid"])))
    by_date = defaultdict(list)
    for r in rows:
        by_date[r["date"]].append(r)
    new = lambda: {"n": 0, "qh": 0, "nr": 0, "pa": 0}
    team, pit, lg = defaultdict(new), defaultdict(new), new()
    out = []
    for d in sorted(by_date):
        lq = (lg["qh"] + K_LG * PRIOR_QH) / (lg["n"] + K_LG)
        lp = (lg["pa"] + K_LG * PRIOR_PA) / (lg["n"] + K_LG)
        for r in by_date[d]:
            T = team[r["tm"]] if r["tm"] is not None else None
            P = pit[r["pid"]]
            r.update(tn=T["n"] if T else 0,
                     tq=((T["qh"] + K_TEAM * lq) / (T["n"] + K_TEAM) - lq) if T else 0.0,
                     pn=P["n"], ppa=(P["pa"] + K_PIT * lp) / (P["n"] + K_PIT) - lp,
                     sh=int(r["pa"] <= 18), exit_class=exit_class(r["pa"], r["np"]))
            out.append(r)
        for r in by_date[d]:  # update after the day: strictly as-of
            if r["pa"] < 10:
                continue
            u = {"n": 1, "qh": int(r["pa"] <= 18 and r["np"] < 85), "nr": int(r["pa"] <= 18), "pa": r["pa"]}
            for acc in [lg, pit[r["pid"]]] + ([team[r["tm"]]] if r["tm"] is not None else []):
                for k, v in u.items():
                    acc[k] += v
    return out


def jq_floor_pct(sorted_vals, p):
    """Matches jq: $Q[(length*p|floor)]."""
    return sorted_vals[int(math.floor(len(sorted_vals) * p))] if sorted_vals else None


def month_rows(rows, month):
    start = month + "-01"
    Q = sorted(r["tq"] for r in rows if r["date"] < start and r["tn"] >= 10)
    lo, hi = jq_floor_pct(Q, 0.333), jq_floor_pct(Q, 0.667)
    T = [r for r in rows if r["date"] < start and r["tn"] >= 10 and lo is not None and r["tq"] <= lo]
    tf = [r for r in T if r.get("safe")]
    tc = [r for r in T if r.get("csafe")]
    hf = sum(r["safe"]["y"] - r["safe"]["mid"] for r in tf) / (len(tf) + SHRINK_CELL)
    hc = sum(r["csafe"]["y"] - r["csafe"]["nm"] for r in tc) / (len(tc) + SHRINK_CELL)
    out = []
    for r in rows:
        if r["date"][:7] != month:
            continue
        if r["tn"] < 10 or lo is None:
            cell = "NA"
        elif r["tq"] <= lo:
            cell = "L"
        elif r["tq"] >= hi:
            cell = "H"
        else:
            cell = "M"
        out.append(dict(r, lo=lo, hi=hi, hf=hf, hc=hc, nQ=len(Q), cell=cell))
    return out


# ---------------------------------------------------------------- evaluation
def legs(rows, side):
    key, mk, ak = ("safe", "mid", "ask") if side == "floor" else ("csafe", "nm", "na")
    res = []
    for r in rows:
        q = r.get(key)
        if q and q.get(ak) is not None and q[ak] < 1:
            res.append({"date": r["date"], "gp": r["gp"], "pid": r["pid"], "y": q["y"], "m": q[mk],
                        "a": q[ak], "c": r["cell"], "h": r["hf"] if side == "floor" else r["hc"]})
    return res


def excess(L):
    if not L:
        return None
    by_d = defaultdict(float)
    for x in L:
        by_d[x["date"]] += x["y"] - x["m"]
    s, v = sum(by_d.values()), sum(t * t for t in by_d.values())
    return {"n": len(L), "hit": sum(x["y"] for x in L) / len(L), "mid": sum(x["m"] for x in L) / len(L),
            "exc": s / len(L), "z": s / math.sqrt(v) if v > 0 and len(L) >= 5 else None}


def brier_gain(L):
    by_d, tot = defaultdict(float), 0.0
    for x in L:
        p = min(0.995, max(0.01, x["m"] + x["h"])) if x["c"] == "L" else x["m"]
        g = (x["y"] - x["m"]) ** 2 - (x["y"] - p) ** 2
        tot += g
        by_d[x["date"]] += g
    v = sum(t * t for t in by_d.values())
    return {"n": len(L), "z": tot / math.sqrt(v) if v > 0 else None}


def tickets(L, k, score=lambda x: x["m"], keep=lambda x: True):
    """One ticket per date: best leg per game by score, top-k by score. jq ties: stable order."""
    by_d = defaultdict(list)
    for x in L:
        if keep(x):
            by_d[x["date"]].append(dict(x, s=score(x)))
    out = {}
    for d, xs in by_d.items():
        best = {}
        for x in xs:
            if x["gp"] not in best or x["s"] > best[x["gp"]]["s"]:
                best[x["gp"]] = x
        if len(best) < k:
            continue
        pick = sorted(best.values(), key=lambda x: -x["s"])[:k]
        cost = math.prod(x["a"] for x in pick)
        y = min(x["y"] for x in pick)
        out[d] = {"y": y, "cost": cost, "r": y / cost, "legs": [(x["pid"], round(x["m"], 4)) for x in pick]}
    return out


def paired(B, P):
    ds = [d for d in P if d in B]
    n = len(ds)
    if n < 2:
        return None
    dy = [P[d]["y"] - B[d]["y"] for d in ds]
    dr = [P[d]["r"] - B[d]["r"] for d in ds]

    def t(v):
        m = sum(v) / n
        sd = math.sqrt(sum((a - m) ** 2 for a in v) / (n - 1))
        return m, (m / (sd / math.sqrt(n)) if sd > 0 else None)

    my, ty = t(dy)
    mr, tr = t(dr)
    return {"n": n, "rescued": sum(a > 0 for a in dy), "broken": sum(a < 0 for a in dy),
            "dhit": my, "t_hit": ty, "dret": mr, "t_ret": tr}


def shadow_rows(rows):
    for r in rows:
        tags = []
        if r["cell"] == "L":
            tags.append("MLB_HOOK_LONG_LEASH")
        if r["pn"] == 0 and r["date"] <= "2026-04-08":  # first 14 days of the 2026 season
            tags.append("MLB_SEASON_FIRST_START")
        if r["date"][5:7] == "09":
            tags.append("MLB_SEPT_HOOK")
        for kind, key, mk, ak in (("K_FLOOR_YES", "safe", "mid", "ask"), ("K_CEIL_NO", "csafe", "nm", "na")):
            q = r.get(key)
            if not q:
                continue
            yield {"schema_version": "cla496.mlb_hook.leg.v2", "mode": "shadow_replay",
                   "slate_date": r["date"], "game_pk": r["gp"], "pitcher_id": r["pid"],
                   "team_id": r["tm"], "label_source": "cooccurrence_asof",
                   "label_asof_date": r["date"][:7] + "-01", "leg_kind": kind, "rung": q["r"],
                   "ask": q[ak], "mid": q[mk], "is_prot": False,
                   "asof_team_starts": r["tn"], "tq": r["tq"], "tq_cut_lo": r["lo"], "tq_cut_hi": r["hi"],
                   "tq_cut_asof_n": r["nQ"], "tq_cell": r["cell"], "ppa": r["ppa"],
                   "pitcher_starts_season": r["pn"], "tags": tags, "action": "none",
                   "graded": {"y": q["y"], "pa": r["pa"], "np": r["np"], "k": r["k"],
                              "exit_class": r["exit_class"]}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--starts", required=True, help="CLA-447_scripts/s447.jsonl")
    ap.add_argument("--pg", required=True, help="CLA-255_scripts/pg_2026.jsonl")
    ap.add_argument("--team-ids", help="optional JSON {pitcher_id: team_id} (2027: Stats API)")
    ap.add_argument("--out-dir", default=".")
    a = ap.parse_args()
    starts, pg = read_jsonl(a.starts), read_jsonl(a.pg)
    box = {(r["game_pk"], r["pitcher"]): r for r in pg}
    fixed = {int(k): v for k, v in json.load(open(a.team_ids)).items()} if a.team_ids else None
    wf = []
    for mo in TEST_MONTHS:
        labels = fixed if fixed is not None else cooccurrence_labels(starts, pg, mo + "-01")
        rows = features([dict(s) for s in starts], box, labels)
        wf.extend(month_rows(rows, mo))
    out = Path(a.out_dir)
    with open(out / "py_f496_wf.jsonl", "w") as f:
        for r in wf:
            f.write(json.dumps(r) + "\n")
    F, C = legs(wf, "floor"), legs(wf, "ceil")
    cells = {f"{side}_{c}": excess([x for x in L if x["c"] == c])
             for side, L in (("floor", F), ("ceil", C)) for c in ("L", "M", "H", "NA")}
    fb, cb = tickets(F, 3), tickets(C, 4)
    pol = {
        "floor3_tbL": paired(fb, tickets(F, 3, score=lambda x: x["m"] + (0.01 if x["c"] == "L" else 0))),
        "floor3_hardL": paired(fb, tickets(F, 3, score=lambda x: x["m"] + (1 if x["c"] == "L" else 0))),
        "floor3_noH": paired(fb, tickets(F, 3, keep=lambda x: x["c"] != "H")),
        "ceil4_noL": paired(cb, tickets(C, 4, keep=lambda x: x["c"] != "L")),
        "ceil4_tbAvoidL": paired(cb, tickets(C, 4, score=lambda x: x["m"] - (0.01 if x["c"] == "L" else 0))),
    }
    res = {"rows": len(wf), "cells": cells, "brier_floor": brier_gain(F), "brier_ceil": brier_gain(C),
           "base": {"floor3": {"n": len(fb), "hit": sum(t["y"] for t in fb.values()) / max(1, len(fb))},
                    "ceil4": {"n": len(cb), "hit": sum(t["y"] for t in cb.values()) / max(1, len(cb))}},
           "policies": pol}
    json.dump(res, open(out / "py_results_cla496.json", "w"), indent=1, default=str)
    with open(out / "py_shadow_cla496_2026.jsonl", "w") as f:
        for s in shadow_rows(wf):
            f.write(json.dumps(s) + "\n")


if __name__ == "__main__":
    main()
