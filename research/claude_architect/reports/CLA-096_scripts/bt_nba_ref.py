"""CLA-096 NBA crew-chief over/under test (Reddit thread 1ruguog claim: +10.9 / -10.0 points vs the posted total).

Inputs (read-only extracts written by earlier briefs):
  CLA-067_scripts/pg.jsonl        -> officials per game (first listed = crew chief, ESPN order) for 2026-27
  CLA-078_scripts/nba_2027_ou.jsonl -> ESPN/DraftKings closing total and final score
Tests: (a) spread of crew-chief mean residuals vs a permutation null, (b) odd/even split-half correlation,
(c) as-of walk-forward index slope, (d) the two named officials in 2026-27.
"""
import json
import math
import random
from collections import defaultdict

BASE = "research/claude_architect/reports/"


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def sd(xs):
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) if len(xs) > 1 else float("nan")


def corr(xs, ys):
    mx, my = mean(xs), mean(ys)
    den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else float("nan")


def main():
    off = {}
    for l in open(BASE + "CLA-067_scripts/pg.jsonl"):
        r = json.loads(l)
        if r.get("off"):
            off[r["id"]] = r["off"]
    games = []
    for l in open(BASE + "CLA-078_scripts/nba_2027_ou.jsonl"):
        r = json.loads(l)
        if r.get("ou") and r.get("sc") and r["id"] in off:
            games.append(dict(id=r["id"], d=r["d"], resid=sum(r["sc"]) - r["ou"], chief=off[r["id"]][0], crew=off[r["id"]]))
    games.sort(key=lambda g: (g["d"], g["id"]))
    out = {"games": len(games), "resid_mean": round(mean([g["resid"] for g in games]), 2), "resid_sd": round(sd([g["resid"] for g in games]), 2)}

    by = defaultdict(list)
    for g in games:
        by[g["chief"]].append(g["resid"])
    q = {k: v for k, v in by.items() if len(v) >= 8}
    means = {k: mean(v) for k, v in q.items()}
    out["chiefs_total"] = len(by)
    out["chiefs_ge8_games"] = len(q)
    out["games_per_chief_ge8_mean"] = round(mean([len(v) for v in q.values()]), 1)
    out["observed_sd_of_chief_means"] = round(sd(list(means.values())), 2)
    out["observed_max_min_chief_mean"] = [round(max(means.values()), 2), round(min(means.values()), 2)]

    # permutation null: shuffle residuals across games, keep each chief's game count
    random.seed(96)
    res = [g["resid"] for g in games]
    chiefs = [g["chief"] for g in games]
    sds, mxs, mns = [], [], []
    for _ in range(4000):
        random.shuffle(res)
        b = defaultdict(list)
        for c, x in zip(chiefs, res):
            b[c].append(x)
        mm = [mean(v) for k, v in b.items() if len(v) >= 8]
        sds.append(sd(mm))
        mxs.append(max(mm))
        mns.append(min(mm))
    obs = out["observed_sd_of_chief_means"]
    out["null_sd_of_chief_means_mean"] = round(mean(sds), 2)
    out["null_sd_p_value_one_sided"] = round(sum(1 for s in sds if s >= obs) / len(sds), 3)
    out["null_expected_max_min"] = [round(mean(mxs), 2), round(mean(mns), 2)]

    # split-half reliability (odd/even games per chief)
    xs, ys = [], []
    for k, v in q.items():
        a, b2 = v[0::2], v[1::2]
        if len(a) >= 4 and len(b2) >= 4:
            xs.append(mean(a))
            ys.append(mean(b2))
    out["split_half"] = {"chiefs": len(xs), "corr_odd_even": round(corr(xs, ys), 3)}

    # as-of walk-forward: shrunk prior mean residual of tonight's chief (K=30) vs tonight's residual
    hist = defaultdict(list)
    X, Y = [], []
    for g in games:
        h = hist[g["chief"]]
        if len(h) >= 5:
            X.append(sum(h) / (len(h) + 30.0))
            Y.append(g["resid"])
        hist[g["chief"]].append(g["resid"])
    mx, my = mean(X), mean(Y)
    sxx = sum((x - mx) ** 2 for x in X)
    b = sum((x - mx) * (y - my) for x, y in zip(X, Y)) / sxx
    e = [y - my - b * (x - mx) for x, y in zip(X, Y)]
    se = math.sqrt(sum(v * v for v in e) / (len(X) - 2) / sxx)
    out["asof_index"] = {"n": len(X), "slope": round(b, 3), "se_iid": round(se, 3), "corr": round(corr(X, Y), 4), "idx_sd": round(sd(X), 3)}

    # sign persistence first half -> second half of the sample
    half = len(games) // 2
    f, s2 = defaultdict(list), defaultdict(list)
    for i, g in enumerate(games):
        (f if i < half else s2)[g["chief"]].append(g["resid"])
    both = [(mean(f[k]), mean(s2[k])) for k in f if len(f[k]) >= 4 and len(s2.get(k, [])) >= 4]
    out["first_half_vs_second_half"] = {"chiefs": len(both), "corr": round(corr([p[0] for p in both], [p[1] for p in both]), 3), "same_sign_share": round(mean([1.0 if p[0] * p[1] > 0 else 0.0 for p in both]), 3)}

    named = {}
    for nm in ("Ed Malloy", "Mark Lindsay"):
        as_chief = by.get(nm, [])
        any_role = [g["resid"] for g in games if nm in g["crew"]]
        named[nm] = {"chief_games": len(as_chief), "chief_mean_resid": round(mean(as_chief), 2) if as_chief else None, "any_role_games": len(any_role), "any_role_mean_resid": round(mean(any_role), 2) if any_role else None}
    out["named_2026_27"] = named
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
