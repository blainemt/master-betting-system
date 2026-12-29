#!/usr/bin/env python3
"""CLA-569 T4: is a Dabble single line anchored on the player's mean or median? (EXT-001 -> Dabble)
Joins graded Dabble legs (CLA-055_scripts/legs_graded.jsonl, Nov 28 - Dec 11) to strictly-prior
player boxes: NBA CLA-053_scripts/box_rows.jsonl, NHL CLA-068_scripts/games.jsonl.
Writes dabble_line_anchor.json.
"""
import json, os, re, statistics, collections, datetime, math

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)


def norm(s):
    return re.sub(r"[^a-z]", "", s.lower())


def jl(p):
    for l in open(p):
        l = l.strip()
        if l:
            try:
                yield json.loads(l)
            except json.JSONDecodeError:
                pass


NBA_STAT = {"threes": ["tpm"], "points": ["pts"], "assists": ["ast"], "rebounds": ["reb"],
            "points_rebounds_assists": ["pts", "reb", "ast"], "points_assists": ["pts", "ast"],
            "points_rebounds": ["pts", "reb"], "rebounds_assists": ["reb", "ast"]}
NHL_STAT = {"shots_on_goal": ["s"], "points": ["g", "a"], "assists": ["a"]}


def main():
    nba = collections.defaultdict(list)
    for r in jl(os.path.join(R, "CLA-053_scripts/box_rows.jsonl")):
        if r.get("min") and r["min"] > 0:
            # ESPN dte is UTC; evening PT games roll to next UTC day -> shift by 8h to get local slate date
            t = datetime.datetime.strptime(r["dte"], "%Y-%m-%dT%H:%MZ") - datetime.timedelta(hours=8)
            nba[norm(r["k"])].append((t.strftime("%Y-%m-%d"), r))
    nhl = collections.defaultdict(list)
    for g in jl(os.path.join(R, "CLA-068_scripts/games.jsonl")):
        if g["d"] < "2026-10-01":
            continue
        for p in g["P"]:
            nhl[norm(p["n"])].append((g["d"], p))
    out = []
    for r in jl(os.path.join(R, "CLA-055_scripts/legs_graded.jsonl")):
        if r.get("hit") is None:
            continue
        lg, st = r["league"], r["stat"]
        if lg == "nba" and st in NBA_STAT:
            ser, keys = nba.get(norm(r["player"]), []), NBA_STAT[st]
        elif lg == "nhl" and st in NHL_STAT:
            ser, keys = nhl.get(norm(r["player"]), []), NHL_STAT[st]
        else:
            continue
        prior = sorted([x for x in ser if x[0] < r["date"]], key=lambda x: x[0])[-20:]
        if len(prior) < 8:
            continue
        vals = [sum(x[1][k] for k in keys) for x in prior]
        M, mu = statistics.median(vals), statistics.fmean(vals)
        out.append({"lg": lg, "st": st, "side": r["side"], "line": r["line"], "hit": r["hit"], "pm": r.get("pm"),
                    "date": r["date"], "M": M, "mu": round(mu, 3), "n_prior": len(prior),
                    "p_less_emp": sum(v < r["line"] for v in vals) / len(vals)})
    summ = {}
    for lg in ("nba", "nhl"):
        rr = [x for x in out if x["lg"] == lg]
        if not rr:
            continue
        summ[lg] = {
            "n": len(rr),
            "mean_line_minus_median": round(statistics.fmean([x["line"] - x["M"] for x in rr]), 3),
            "mean_line_minus_mean": round(statistics.fmean([x["line"] - x["mu"] for x in rr]), 3),
            "mean_abs_line_minus_median": round(statistics.fmean([abs(x["line"] - x["M"]) for x in rr]), 3),
            "mean_abs_line_minus_mean": round(statistics.fmean([abs(x["line"] - x["mu"]) for x in rr]), 3),
            "share_line_below_mean": round(sum(x["line"] < x["mu"] for x in rr) / len(rr), 3),
        }
        for side in ("less", "more"):
            s = [x for x in rr if x["side"] == side]
            if s:
                summ[lg][side] = {"n": len(s), "hit": round(sum(x["hit"] for x in s) / len(s), 4),
                                  "pm": round(statistics.fmean([x["pm"] for x in s if x["pm"] is not None]), 4),
                                  "p_emp_prior20": round(statistics.fmean([x["p_less_emp"] if side == "less" else 1 - x["p_less_emp"] for x in s]), 4)}
        # less legs split by where the line sits relative to the mean
        for nm, f in (("less_line_above_mean", lambda x: x["line"] > x["mu"]), ("less_line_below_mean", lambda x: x["line"] <= x["mu"])):
            s = [x for x in rr if x["side"] == "less" and f(x)]
            if s:
                summ[lg][nm] = {"n": len(s), "hit": round(sum(x["hit"] for x in s) / len(s), 4),
                                "pm": round(statistics.fmean([x["pm"] for x in s if x["pm"] is not None]), 4),
                                "dates": len({x["date"] for x in s})}
    json.dump({"rows": len(out), "summary": summ}, open(os.path.join(HERE, "dabble_line_anchor.json"), "w"), indent=1)
    with open(os.path.join(HERE, "dabble_line_anchor_rows.jsonl"), "w") as f:
        for x in out:
            f.write(json.dumps(x) + "\n")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
