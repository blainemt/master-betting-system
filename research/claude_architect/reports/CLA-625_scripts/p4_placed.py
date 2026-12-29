#!/usr/bin/env python3
"""CLA-625 P13: S2 bench next-man-up flag on placed Kalshi legs (CLA-250 legs250_joined src=placed/prot/fwd26)
and on graded Dabble NBA legs (CLA-161 dabble_nba161). Teammate Outs from CLA-114 ev.jsonl keyed by team + PT tip date.
No outcome on or after 2026-12-27 is used."""
import json, collections, datetime as dt, math

R = "/workspace/master-betting/research/claude_architect/reports"


def jl(p):
    return [json.loads(x) for x in open(p) if x.strip()]


def ptd(ep):
    return (dt.datetime.utcfromtimestamp(ep) - dt.timedelta(hours=8)).strftime("%Y-%m-%d")


outs = collections.defaultdict(dict)
for e in jl(R + "/CLA-114_scripts/ev.jsonl"):
    if e.get("d") is None or e.get("tip") is None or not (e.get("to") or "").startswith("Out"):
        continue
    if (e.get("b10") or 0) < 20 or e.get("min") != 0 or e["d"] >= e["tip"]:
        continue
    outs[(e["t"], ptd(e["tip"]))][e["id"]] = e["b10"]


def vm(team, date, pid):
    return sum(v for k, v in outs.get((team, date), {}).items() if k != pid)


def summ(rows, pk):
    if not rows:
        return {"n": 0}
    n = len(rows)
    h = sum(r["y"] for r in rows) / n
    p = sum(r[pk] for r in rows) / n
    cl = collections.defaultdict(float)
    for r in rows:
        cl[r["cl"]] += (r["y"] - r[pk]) - (h - p)
    k = len(cl)
    se = math.sqrt(sum(x * x for x in cl.values()) * k / max(1, k - 1)) / n
    return {"n": n, "clusters": k, "hit": round(100 * h, 1), "price": round(100 * p, 1), "res": round(100 * (h - p), 1), "se": round(100 * se, 1)}


L = [r for r in jl(R + "/CLA-250_scripts/legs250_joined.jsonl") if r.get("src") in ("placed", "prot", "fwd26")
     and r.get("y") is not None and r.get("ask") is not None and r["sd"] < "2026-12-27"]
seen = set()
U = []
for r in L:
    k = (r["src"], r.get("tk"), r["side"]) if r["src"] == "placed" else (r["src"], r["sd"], r["id"], r.get("stat"), r.get("thr"), r["side"])
    if k in seen:
        continue
    seen.add(k)
    r["cl"] = r["sd"] + "|" + (r.get("tm") or "")
    r["vm"] = vm(r.get("tm"), r["sd"], r["id"])
    r["bench"] = (r.get("P") or {}).get("sr10") is not None and r["P"]["sr10"] < 0.5
    U.append(r)
out = {}
for src in ("placed", "prot", "fwd26"):
    rows = [r for r in U if r["src"] == src and r["side"] == "yes" and r["ask"] >= 0.80]
    out[src] = {"bench_vm20p": summ([r for r in rows if r["bench"] and r["vm"] >= 20], "ask"),
                "bench_vm0": summ([r for r in rows if r["bench"] and r["vm"] == 0], "ask"),
                "starter_vm20p": summ([r for r in rows if not r["bench"] and r["vm"] >= 20], "ask"),
                "dates": sorted({r["sd"] for r in rows})[:1] + sorted({r["sd"] for r in rows})[-1:]}

D = [r for r in jl(R + "/CLA-161_scripts/dabble_nba161.jsonl") if r.get("hit") is not None and r["date"] < "2026-12-27"]
for r in D:
    r["y"] = r["hit"]
    r["cl"] = r["date"] + "|" + (r.get("team") or "")
    r["vm"] = vm(r.get("team"), r["date"], r.get("id"))
    r["bench"] = r.get("psr") is not None and r["psr"] < 0.5
    r["pf"] = r.get("pf") if r.get("pf") is not None else 0.0
out["dabble"] = {"more_bench_vm20p": summ([r for r in D if r["side"] == "more" and r["bench"] and r["vm"] >= 20], "pf"),
                 "more_bench_vm0": summ([r for r in D if r["side"] == "more" and r["bench"] and r["vm"] == 0], "pf"),
                 "less_vs": summ([r for r in D if r["side"] == "less" and (r.get("psr") or 0) >= 0.5 and (r.get("pmsd") or 0) >= 6], "pf"),
                 "less_other_starters": summ([r for r in D if r["side"] == "less" and (r.get("psr") or 0) >= 0.5 and r.get("pmsd") is not None and r["pmsd"] < 6], "pf"),
                 "n_with_window": sum(1 for r in D if r.get("psr") is not None), "dates": [min(r["date"] for r in D), max(r["date"] for r in D)],
                 "out_coverage_note": "ev.jsonl starts Nov 25; earlier Dabble dates have vm = 0 by construction"}
D2 = [r for r in D if r["date"] >= "2026-11-25"]
out["dabble_since_nov25"] = {"more_bench_vm20p": summ([r for r in D2 if r["side"] == "more" and r["bench"] and r["vm"] >= 20], "pf"),
                             "more_bench_vm0": summ([r for r in D2 if r["side"] == "more" and r["bench"] and r["vm"] == 0], "pf"),
                             "less_vs": summ([r for r in D2 if r["side"] == "less" and (r.get("psr") or 0) >= 0.5 and (r.get("pmsd") or 0) >= 6], "pf")}
json.dump(out, open(R + "/CLA-625_scripts/p13_placed_dabble.json", "w"), indent=1)
print(json.dumps(out))
