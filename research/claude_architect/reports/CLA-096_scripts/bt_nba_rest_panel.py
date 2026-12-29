"""CLA-096 NBA rest test and prop-type / side test on real Kalshi legs. Read-only on earlier extracts.

Part A (Reddit 1rsftm6, pysl3f: days rest carries no signal): CLA-058_scripts/pg2.jsonl player-games, 2026-27.
Part B (Reddit 1ra8gnw: overs beat unders, rebounds most predictable, NCAAB worse than NBA):
        CLA-103_scripts/panel_trk.jsonl, tracked Kalshi legs with last pre-game ask/mid and production cal_p.
Part C: rest flag joined to real NBA legs (CLA-053_scripts/nba_panel_box.jsonl) on game id + team.
"""
import json
import math
from collections import defaultdict

BASE = "research/claude_architect/reports/"


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def clustered_mean(vals, cl):
    """mean and cluster-robust SE (clusters = slate dates)."""
    n = len(vals)
    if n == 0:
        return None
    m = sum(vals) / n
    g = defaultdict(float)
    for v, c in zip(vals, cl):
        g[c] += v - m
    G = len(g)
    if G < 2:
        return dict(n=n, mean=round(m, 4), se=None, days=G)
    var = sum(x * x for x in g.values()) / (n * n) * (G / (G - 1))
    return dict(n=n, mean=round(m, 4), se=round(math.sqrt(var), 4), days=G)


def diff(a, b):
    if not a or not b or a["se"] is None or b["se"] is None:
        return None
    d = a["mean"] - b["mean"]
    se = math.sqrt(a["se"] ** 2 + b["se"] ** 2)
    return dict(diff=round(d, 4), se=round(se, 4), z=round(d / se, 2) if se else None)


def part_a():
    rows = [json.loads(l) for l in open(BASE + "CLA-058_scripts/pg2.jsonl")]
    pop = [r for r in rows if r.get("gap") == 0 and not r.get("newteam") and (r.get("b10") or 0) >= 20 and r.get("min", 0) > 0 and (r.get("n") or 0) >= 10 and r.get("trest") is not None and r.get("mp")]
    out = {"player_games": len(pop)}
    b2b = [r for r in pop if r["trest"] < 1.5]
    rest = [r for r in pop if 1.5 <= r["trest"] < 3.5]
    long = [r for r in pop if r["trest"] >= 3.5]
    out["n_b2b_rest1to3_rest4plus"] = [len(b2b), len(rest), len(long)]

    def block(sub):
        d = [r["sd"] for r in sub]
        o = {
            "min_minus_b10": clustered_mean([r["min"] - r["b10"] for r in sub], d),
            "pts_minus_mean20": clustered_mean([r["pts"] - r["mp"] for r in sub], d),
            "reb_minus_mean20": clustered_mean([r["reb"] - r["mr"] for r in sub], d),
            "ast_minus_mean20": clustered_mean([r["ast"] - r["ma"] for r in sub], d),
            "pts_per_min_ratio": clustered_mean([(r["pts"] / r["min"]) / (r["mp"] / r["b10"]) for r in sub if r["mp"] > 4 and r["min"] >= 10], [r["sd"] for r in sub if r["mp"] > 4 and r["min"] >= 10]),
        }
        for st, k in (("pts", "kp10"), ("reb", "kr10"), ("ast", "ka10"), ("pts", "kp25"), ("reb", "kr25"), ("ast", "ka25")):
            s2 = [r for r in sub if r.get(k) is not None and r[k] >= 1]
            o["yes_floor_hit_" + k] = clustered_mean([1.0 if r[st] >= r[k] else 0.0 for r in s2], [r["sd"] for r in s2])
        return o

    A, B, C = block(b2b), block(rest), block(long)
    out["b2b"] = A
    out["rest_1to3"] = B
    out["rest_4plus"] = C
    out["b2b_minus_rest"] = {k: diff(A[k], B[k]) for k in A}
    return out


def part_b():
    rows = [json.loads(l) for l in open(BASE + "CLA-103_scripts/panel_trk.jsonl")]
    rows = [r for r in rows if r.get("a") is not None and r.get("y") is not None]
    out = {}
    cells = defaultdict(list)
    for r in rows:
        cells[(r["sp"], r["fam"], r["sd"], "all")].append(r)
        if r["a"] >= 0.90:
            cells[(r["sp"], r["fam"], r["sd"], "ask>=0.90")].append(r)
    for k in sorted(cells):
        sub = cells[k]
        if len(sub) < 150:
            continue
        d = [r["d"] for r in sub]
        hm = clustered_mean([r["y"] - r["a"] for r in sub], d)
        mid = [r for r in sub if r.get("m") is not None]
        cm = [r for r in sub if r.get("c") is not None]
        out["|".join(k)] = {
            "n": len(sub),
            "days": hm["days"],
            "hit_pct": round(100 * mean([r["y"] for r in sub]), 2),
            "ask_pct": round(100 * mean([r["a"] for r in sub]), 2),
            "hit_minus_ask_pp": round(100 * hm["mean"], 2),
            "se_pp": round(100 * hm["se"], 2) if hm["se"] is not None else None,
            "hit_minus_mid_pp": round(100 * mean([r["y"] - r["m"] for r in mid]), 2) if mid else None,
            "hit_minus_calp_pp": round(100 * mean([r["y"] - r["c"] for r in cm]), 2) if cm else None,
            "brier_ask": round(mean([(r["a"] - r["y"]) ** 2 for r in sub]), 5),
            "brier_mid": round(mean([(r["m"] - r["y"]) ** 2 for r in mid]), 5) if mid else None,
            "brier_calp": round(mean([(r["c"] - r["y"]) ** 2 for r in cm]), 5) if cm else None,
        }
    return out


def part_c():
    trest = {}
    for l in open(BASE + "CLA-058_scripts/pg2.jsonl"):
        r = json.loads(l)
        if r.get("trest") is not None:
            trest[(r["g"], r["t"])] = r["trest"]
    legs = [json.loads(l) for l in open(BASE + "CLA-053_scripts/nba_panel_box.jsonl")]
    out = {"legs": len(legs)}
    cells = defaultdict(list)
    miss = 0
    for r in legs:
        t = trest.get((str(r.get("gid")), r.get("team")))
        if t is None or r.get("ask") is None or r.get("hit") is None:
            miss += 1
            continue
        b = "b2b" if t < 1.5 else "rested"
        cells[(r["side"], b)].append(r)
        cells[(r["side"] + ":" + r["market"], b)].append(r)
    out["unjoined"] = miss
    res = {}
    for k in sorted(cells):
        sub = cells[k]
        cm = clustered_mean([r["hit"] - r["ask"] for r in sub], [r["dt"] for r in sub])
        res[k[0] + "|" + k[1]] = {"n": len(sub), "days": cm["days"], "hit_pct": round(100 * mean([r["hit"] for r in sub]), 2), "ask_pct": round(100 * mean([r["ask"] for r in sub]), 2), "hit_minus_ask_pp": round(100 * cm["mean"], 2), "se_pp": round(100 * cm["se"], 2) if cm["se"] is not None else None}
    out["cells"] = res
    return out


if __name__ == "__main__":
    print(json.dumps({"A_rest_player_games": part_a(), "B_panel_by_family_side": part_b(), "C_rest_on_real_legs": part_c()}, indent=1))
