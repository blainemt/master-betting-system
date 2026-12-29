#!/usr/bin/env python3
"""CLA-447 prototype: as-of manager/pitcher quick-hook index, exit-class post-mortem,
cell walk-forward and shadow rows (schema cla447.mlb_hook.leg.v1).

NOT RUN in the CLA-447 session (python3 refused by the parallel runner); the jq passes
in README.md produced every number in the report. Research only: reads JSONL extracts,
writes beside itself, never touches a database, the network or live code.

Usage:
  python3 cla447_hook_postmortem.py \
      --starters ../CLA-351_scripts/starters351.jsonl \
      --pg ../CLA-255_scripts/pg_2026.jsonl \
      --labels team_cluster_try3.json \
      --out-dir .
"""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

K_TEAM, K_PIT, K_LG = 15, 5, 100
PRIOR_QH, PRIOR_SHORT, PRIOR_PA = 0.12, 0.15, 22.0
SHRINK_CELL = 200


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


def build_features(starters, pg, labels):
    box = {(r["game_pk"], r["pitcher"]): r for r in pg}
    lab = {x["s"]: x["lab"] for x in labels["starter_labels"]}
    rows = []
    for s in starters:
        b = box.get((s["gp"], s["pid"]))
        if b is None:
            continue
        rows.append(dict(s, pa=b["pa"], np=b["pitches"], k=b["k"], tm=lab.get(s["pid"])))
    rows.sort(key=lambda r: r["date"])
    new = lambda: {"n": 0, "qh": 0, "nr": 0, "pa": 0}
    team, pit, lg = defaultdict(new), defaultdict(new), new()
    out, by_date = [], defaultdict(list)
    for r in rows:
        by_date[r["date"]].append(r)
    for d in sorted(by_date):
        lq = (lg["qh"] + K_LG * PRIOR_QH) / (lg["n"] + K_LG)
        lr = (lg["nr"] + K_LG * PRIOR_SHORT) / (lg["n"] + K_LG)
        lp = (lg["pa"] + K_LG * PRIOR_PA) / (lg["n"] + K_LG)
        for r in by_date[d]:
            T = team[r["tm"]] if r["tm"] is not None else None
            P = pit[r["pid"]]
            r.update(
                tn=T["n"] if T else 0,
                tq=((T["qh"] + K_TEAM * lq) / (T["n"] + K_TEAM) - lq) if T else 0.0,
                tr=((T["nr"] + K_TEAM * lr) / (T["n"] + K_TEAM) - lr) if T else 0.0,
                pn=P["n"],
                ppa=(P["pa"] + K_PIT * lp) / (P["n"] + K_PIT) - lp,
                sh=int(r["pa"] <= 18),
                qhr=int(10 <= r["pa"] <= 18 and r["np"] < 85),
                exit_class=exit_class(r["pa"], r["np"]),
            )
            out.append(r)
        for r in by_date[d]:  # update after the day: strictly as-of
            if r["pa"] < 10:
                continue
            u = {"n": 1, "qh": int(r["pa"] <= 18 and r["np"] < 85), "nr": int(r["pa"] <= 18), "pa": r["pa"]}
            for acc in ([lg, pit[r["pid"]]] + ([team[r["tm"]]] if r["tm"] is not None else [])):
                for k, v in u.items():
                    acc[k] += v
    return out


def legs(rows, side):
    res = []
    for r in rows:
        if side == "floor" and r.get("safe"):
            res.append(dict(r, y=r["safe"]["y"], m=r["safe"]["mid"], a=r["safe"]["ask"]))
        if side == "ceil" and r.get("csafe"):
            res.append(dict(r, y=r["csafe"]["y"], m=r["csafe"]["nm"], a=r["csafe"]["na"]))
    return res


def excess(L):
    if not L:
        return None
    by_d = defaultdict(float)
    for x in L:
        by_d[x["date"]] += x["y"] - x["m"]
    s = sum(by_d.values())
    v = sum(t * t for t in by_d.values())
    return {"n": len(L), "hr": sum(x["y"] for x in L) / len(L), "mid": sum(x["m"] for x in L) / len(L),
            "exc": s / len(L), "z": s / math.sqrt(v) if v > 0 else None}


def pct(vals, p):
    s = sorted(vals)
    return s[int((len(s) - 1) * p)] if s else None


def cell_walkforward(L, side_cell, months=("2026-05", "2026-06", "2026-07", "2026-08", "2026-09")):
    L = [x for x in L if x["tn"] >= 10]
    dsum, dvar_by_d, n_in, folds = 0.0, defaultdict(float), 0, []
    for mo in months:
        tr = [x for x in L if x["date"] < mo + "-01"]
        te = [x for x in L if x["date"][:7] == mo]
        cut = pct([x["tq"] for x in tr], 0.333 if side_cell == "L" else 0.667)
        inc = (lambda x: x["tq"] <= cut) if side_cell == "L" else (lambda x: x["tq"] >= cut)
        trc = [x for x in tr if inc(x)]
        h = sum(x["y"] - x["m"] for x in trc) / (len(trc) + SHRINK_CELL)
        for x in te:
            p = min(0.995, max(0.01, x["m"] + h)) if inc(x) else x["m"]
            d = (x["y"] - x["m"]) ** 2 - (x["y"] - p) ** 2
            dsum += d
            dvar_by_d[x["date"]] += d
            n_in += int(inc(x))
        folds.append({"mo": mo, "cut": cut, "h": h})
    var = sum(v * v for v in dvar_by_d.values())
    return {"folds": folds, "n_in": n_in, "z": dsum / math.sqrt(var) if var > 0 else None}


def shadow_rows(rows):
    for r in rows:
        tags = []
        if r["tn"] >= 10 and r["tq"] <= -0.020:
            tags.append("MLB_HOOK_LONG_LEASH")
        if r["date"][5:7] == "09":
            tags.append("MLB_SEPT_HOOK")
        for kind, key in (("K_FLOOR_YES", "safe"), ("K_CEIL_NO", "csafe")):
            q = r.get(key)
            if not q:
                continue
            yield {
                "schema_version": "cla447.mlb_hook.leg.v1", "mode": "shadow_replay",
                "slate_date": r["date"], "game_pk": r["gp"], "pitcher_id": r["pid"],
                "team_label": r["tm"], "leg_kind": kind, "rung": q["r"],
                "ask": q.get("ask", q.get("na")), "mid": q.get("mid", q.get("nm")), "is_prot": False,
                "asof_team_starts": r["tn"], "tq": r["tq"], "ppa": r["ppa"], "pitcher_starts": r["pn"],
                "sept_flag": r["date"][5:7] == "09", "tags": tags, "action": "none",
                "graded": {"y": q["y"], "pa": r["pa"], "np": r["np"], "k": r["k"], "exit_class": r["exit_class"]},
            }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--starters", required=True)
    ap.add_argument("--pg", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--out-dir", default=".")
    a = ap.parse_args()
    rows = build_features(read_jsonl(a.starters), read_jsonl(a.pg), json.load(open(a.labels)))
    out = Path(a.out_dir)
    with open(out / "py_f447.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    F, C = legs(rows, "floor"), legs(rows, "ceil")
    res = {
        "floor_by_exit": {c: excess([x for x in F if x["exit_class"] == c]) for c in
                          ("OPENER", "QUICK_HOOK", "PITCH_CAP", "TTO3_REACHED")},
        "floor_all": excess(F), "ceil_all": excess(C),
        "ceil_L": excess([x for x in C if x["tn"] >= 10 and x["tq"] <= -0.020]),
        "floor_L": excess([x for x in F if x["tn"] >= 10 and x["tq"] <= -0.020]),
        "wf_ceil_L": cell_walkforward(C, "L"), "wf_floor_L": cell_walkforward(F, "L"),
    }
    json.dump(res, open(out / "py_results.json", "w"), indent=1, default=str)
    with open(out / "py_shadow_cla447_2026.jsonl", "w") as f:
        for s in shadow_rows(rows):
            f.write(json.dumps(s) + "\n")
    # Expected (jq run): floor_all n 2037 hr .9205; ceil_L n 946 exc -.0252; wf_ceil_L z 1.48; wf_floor_L z 2.33


if __name__ == "__main__":
    main()
