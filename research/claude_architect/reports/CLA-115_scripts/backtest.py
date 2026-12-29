"""CLA-115 walk-forward backtest of the probability a pre-bet snapshot should record.
Inputs (read-only): CLA-097_scripts/ft_micro.jsonl (last pre-start quote per tracker leg) and
research/forward_tracker/results.jsonl. Every fitted quantity for test date d uses dates < d only."""
import json
import math
import os
import sys
from collections import defaultdict

ROOT = "/workspace/master-betting/"
HERE = os.path.dirname(os.path.abspath(__file__))
res = {}
for line in open(ROOT + "research/forward_tracker/results.jsonl", encoding="utf-8"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get("ticker") and r.get("result") in ("yes", "no"):
        res[r["ticker"]] = r["result"]
rows = []
for line in open(ROOT + "research/claude_architect/reports/CLA-097_scripts/ft_micro.jsonl", encoding="utf-8"):
    d = json.loads(line)
    tk = d["l"].split(":")[0]
    if tk not in res or d.get("a") is None or d.get("b") is None or d.get("c") is None:
        continue
    mid = (d["a"] + d["b"]) / 2
    rows.append({"day": d["tip"][:10], "gk": d["l"].split("-")[1], "sport": d["sport"], "side": d["side"],
                 "hit": 1 if res[tk] == d["side"] else 0, "ask": d["a"], "mid": mid, "cal": d["c"],
                 "min": min(mid, d["c"]), "a_prev": d.get("a_prev"), "gap_min": d.get("gap_min"),
                 "lead_min": d.get("lead_min"), "spread": d["a"] - d["b"]})
days = sorted({r["day"] for r in rows})
MIN_TRAIN = 7
test_days = days[MIN_TRAIN:]
by_day = defaultdict(list)
for r in rows:
    by_day[r["day"]].append(r)


def band(p):
    return min(19, int(p * 20))


SRC = ("ask", "mid", "cal", "min")
for d in test_days:
    train = [r for dd in days if dd < d for r in by_day[dd]]
    cell = defaultdict(lambda: [0, 0.0])
    br = defaultdict(lambda: defaultdict(lambda: [0, 0.0]))
    for r in train:
        c = cell[(r["sport"], band(r["mid"]))]
        c[0] += 1
        c[1] += r["hit"] - r["mid"]
        for s in SRC:
            b = br[r["sport"]][s]
            b[0] += 1
            b[1] += (r["hit"] - r[s]) ** 2
    best = {sp: min(SRC, key=lambda s: br[sp][s][1] / max(1, br[sp][s][0])) for sp in br}
    for r in by_day[d]:
        n, sm = cell.get((r["sport"], band(r["mid"])), [0, 0.0])
        adj = (sm / n) * (n / (n + 200.0)) if n else 0.0
        r["wf_cell"] = min(0.99, max(0.01, r["mid"] + adj))
        r["wf_select"] = r[best.get(r["sport"], "mid")]
        r["wf_select_src"] = best.get(r["sport"], "mid")
        r["test"] = True
test = [r for r in rows if r.get("test")]
ALL = SRC + ("wf_cell", "wf_select")


def stats(rs, key, cluster="gk"):
    n = len(rs)
    if not n:
        return {"n": 0}
    hit = sum(r["hit"] for r in rs) / n
    p = sum(r[key] for r in rs) / n
    gap = hit - p
    cl = defaultdict(float)
    for r in rs:
        cl[(r["day"], r[cluster]) if cluster == "gk" else r["day"]] += (r["hit"] - r[key]) - gap
    se = math.sqrt(sum(v * v for v in cl.values())) / n
    brier = sum((r["hit"] - r[key]) ** 2 for r in rs) / n
    ll = -sum(math.log(max(1e-6, r[key] if r["hit"] else 1 - r[key])) for r in rs) / n
    return {"n": n, "games": len(cl), "hit": round(hit, 4), "mean_p": round(p, 4), "gap_pp": round(100 * gap, 2),
            "se_pp": round(100 * se, 2), "brier": round(brier, 5), "logloss": round(ll, 4)}


def brier_diff(rs, key, ref="mid"):
    n = len(rs)
    dl = defaultdict(float)
    tot = 0.0
    for r in rs:
        v = (r["hit"] - r[key]) ** 2 - (r["hit"] - r[ref]) ** 2
        tot += v
    m = tot / n
    for r in rs:
        dl[r["day"]] += ((r["hit"] - r[key]) ** 2 - (r["hit"] - r[ref]) ** 2) - m
    return {"diff": round(m, 5), "se": round(math.sqrt(sum(v * v for v in dl.values())) / n, 5), "dates": len(dl)}


out = {"panel": {"rows": len(rows), "days": len(days), "first": days[0], "last": days[-1],
                 "test_rows": len(test), "test_days": len(test_days), "test_first": test_days[0],
                 "train_min_days": MIN_TRAIN,
                 "by_sport": {sp: sum(1 for r in test if r["sport"] == sp) for sp in sorted({r["sport"] for r in test})}}}
out["overall"] = {k: dict(stats(test, k), brier_vs_mid=brier_diff(test, k)) for k in ALL}
out["by_sport"] = {sp: {k: dict(stats([r for r in test if r["sport"] == sp], k),
                                brier_vs_mid=brier_diff([r for r in test if r["sport"] == sp], k)) for k in ALL}
                   for sp in sorted({r["sport"] for r in test})}
out["floors"] = {}
for F in (0.85, 0.90):
    out["floors"][str(F)] = {sp: {k: stats([r for r in test if r[k] >= F and (sp == "all" or r["sport"] == sp)], k)
                                  for k in ALL} for sp in ("all", "nba", "nhl", "ncaab")}
out["reliability_min"] = {}
for sp in ("nba", "nhl", "ncaab"):
    tab = []
    for lo, hi in ((0.5, 0.7), (0.7, 0.8), (0.8, 0.85), (0.85, 0.9), (0.9, 0.93), (0.93, 0.96), (0.96, 1.01)):
        tab.append(dict(band="%.2f-%.2f" % (lo, hi), **stats([r for r in test if r["sport"] == sp and lo <= r["min"] < hi], "min")))
    out["reliability_min"][sp] = tab
# three chronological blocks of the test window, p_true = min(model, mid) at floor 0.90
tb = [test_days[i * len(test_days) // 3:(i + 1) * len(test_days) // 3] for i in range(3)]
out["blocks_floor_0.90"] = [{"days": "%s..%s" % (b[0], b[-1]),
                             **{k: stats([r for r in test if r["day"] in b and r[k] >= 0.90], k) for k in ("ask", "mid", "min", "wf_cell")}}
                            for b in tb]
out["wf_select_choice"] = {sp: dict((s, sum(1 for r in test if r["sport"] == sp and r["wf_select_src"] == s)) for s in SRC)
                           for sp in sorted({r["sport"] for r in test})}
# snapshot staleness: the previous quote against the last one, same legs
st = [r for r in test if r.get("a_prev") is not None]
for r in st:
    r["prev"] = r["a_prev"]
moved = [r for r in st if abs(r["ask"] - r["a_prev"]) >= 0.02 - 1e-9]
fell = [r for r in st if r["ask"] - r["a_prev"] <= -0.02 + 1e-9]
rose = [r for r in st if r["ask"] - r["a_prev"] >= 0.02 - 1e-9]
out["staleness"] = {"legs_with_two_quotes": len(st), "median_gap_min": sorted(r["gap_min"] for r in st)[len(st) // 2],
                    "prev_ask": stats(st, "prev"), "last_ask": stats(st, "ask"),
                    "brier_prev_minus_last": brier_diff(st, "prev", "ask"),
                    "share_moved_2c": round(len(moved) / len(st), 4),
                    "fell_2c": {"vs_prev_ask": stats(fell, "prev"), "vs_last_ask": stats(fell, "ask"), "vs_last_mid": stats(fell, "mid")},
                    "rose_2c": {"vs_prev_ask": stats(rose, "prev"), "vs_last_ask": stats(rose, "ask"), "vs_last_mid": stats(rose, "mid")}}
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
json.dump(out, open(os.path.join(HERE, "out", "backtest_summary.json"), "w"), indent=1)
print(json.dumps(out["panel"]))
print("OVERALL")
for k in ALL:
    print("  ", k, json.dumps(out["overall"][k]))
for sp, v in out["by_sport"].items():
    print("SPORT", sp)
    for k in ALL:
        print("  ", k, json.dumps(v[k]))
for F, v in out["floors"].items():
    for sp, vv in v.items():
        print("FLOOR", F, sp, " | ".join("%s n=%s hit=%s p=%s gap=%s(se %s) brier=%s" % (
            k, x.get("n"), x.get("hit"), x.get("mean_p"), x.get("gap_pp"), x.get("se_pp"), x.get("brier")) for k, x in vv.items()))
for sp, tab in out["reliability_min"].items():
    print("RELIABILITY min", sp, " | ".join("%s n=%s p=%s hit=%s gap=%s(%s)" % (t["band"], t.get("n"), t.get("mean_p"), t.get("hit"), t.get("gap_pp"), t.get("se_pp")) for t in tab))
for b in out["blocks_floor_0.90"]:
    print("BLOCK", b["days"], " | ".join("%s n=%s hit=%s gap=%s" % (k, b[k].get("n"), b[k].get("hit"), b[k].get("gap_pp")) for k in ("ask", "mid", "min", "wf_cell")))
print("WF_SELECT", json.dumps(out["wf_select_choice"]))
print("STALENESS", json.dumps(out["staleness"]))
