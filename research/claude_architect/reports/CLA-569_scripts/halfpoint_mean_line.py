#!/usr/bin/env python3
"""CLA-569 T5: if a single-line book (Dabble) posts the half-point line nearest the player's prior mean,
how often does the under ("less") win, by sport and stat? Walk-forward: prior games only.
Reuses build()/ELIG/WIN from props_xsport.py. Writes halfpoint_mean_line.json.
"""
import json, os, sys, math, statistics, collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import props_xsport as P  # noqa: E402


def half_line(x):
    return math.floor(x) + 0.5


def main():
    S = P.build()
    res = {}
    for (sport, stat), elig in P.ELIG.items():
        by_d = collections.defaultdict(list)
        for pid, ser in S[sport].items():
            if sport == "nfl":
                pos_ok = {"recy": ("WR", "TE", "RB"), "rec": ("WR", "TE", "RB"), "ry": ("RB", "QB", "WR"),
                          "py": ("QB",)}[stat]
            for i in range(P.MINPRIOR, len(ser)):
                d, cur = ser[i]
                if sport == "nfl" and cur.get("pos") not in pos_ok:
                    continue
                prior = [x for x in ser[:i] if x[0] < d][-P.WIN[sport]:]
                if len(prior) < P.MINPRIOR:
                    continue
                pm = {k: statistics.fmean([x[1][k] for x in prior]) for k in prior[-1][1] if k != "pos"}
                if not elig(pm):
                    continue
                vals = [x[1][stat] for x in prior]
                mu, M = statistics.fmean(vals), statistics.median(vals)
                L_mean = half_line(mu)
                L_med = half_line(M) if M != int(M) or True else M
                by_d[d].append((1 if cur[stat] < L_mean else 0, 1 if cur[stat] < half_line(M) else 0))
        n = sum(len(v) for v in by_d.values())
        if not n:
            continue
        out = {}
        for j, nm in ((0, "p_less_at_mean_line"), (1, "p_less_at_median_line")):
            mu_ = sum(sum(x[j] for x in v) for v in by_d.values()) / n
            G = len(by_d)
            s = sum((sum(x[j] for x in v) - mu_ * len(v)) ** 2 for v in by_d.values())
            out[nm] = round(mu_, 4)
            out[nm + "_se"] = round(math.sqrt(G / (G - 1) * s) / n, 4)
        out["n"] = n
        out["dates"] = len(by_d)
        res[f"{sport}:{stat}"] = out
    json.dump(res, open(os.path.join(HERE, "halfpoint_mean_line.json"), "w"), indent=1)
    for k, v in res.items():
        print(k, v)


if __name__ == "__main__":
    main()
