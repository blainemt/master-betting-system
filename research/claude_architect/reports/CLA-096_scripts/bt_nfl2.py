"""CLA-096 NFL follow-up: (a) referee terciles at three tail offsets, (b) wind cells walk-forward.

Wind in data/raw/nfl_games.csv is the observed game-time value (nflverse), NOT a forecast, and is blank for many
2022/2023 outdoor games and all of 2026, so a positive result here is an upper bound for a forecast-based flag.
Walk-forward: for test season S the cell rates come only from seasons < S.
"""
import csv
import json
import math
from collections import defaultdict

PATH = "data/raw/nfl_games.csv"


def fnum(x):
    try:
        return float(x)
    except Exception:
        return None


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def load():
    rows = []
    for r in csv.DictReader(open(PATH)):
        tl, hs, as_ = fnum(r["total_line"]), fnum(r["home_score"]), fnum(r["away_score"])
        if tl is None or hs is None or as_ is None or r["game_type"] != "REG":
            continue
        rows.append(dict(s=int(r["season"]), wk=int(r["week"]), d=r["gameday"], gid=r["game_id"], tl=tl, resid=hs + as_ - tl, roof=r["roof"], wind=fnum(r["wind"]), temp=fnum(r["temp"]), ref=(r["referee"] or "").strip()))
    rows.sort(key=lambda x: (x["d"], x["gid"]))
    return rows


def cell(r):
    if r["roof"] in ("dome", "closed"):
        return "indoor"
    if r["wind"] is None:
        return "outdoor_wind_missing"
    if r["wind"] < 10:
        return "outdoor_lt10"
    if r["wind"] < 15:
        return "outdoor_10to14"
    return "outdoor_ge15"


def rate(sub, f):
    n = len(sub)
    k = sum(1 for r in sub if f(r))
    p = k / n if n else float("nan")
    return {"n": n, "hit_pct": round(100 * p, 2), "se_pp": round(100 * math.sqrt(p * (1 - p) / n), 2) if n else None}


def main():
    rows = load()
    out = {}
    # missing wind by season, outdoor games
    miss = {}
    for s in range(2018, 2027):
        o = [r for r in rows if r["s"] == s and r["roof"] not in ("dome", "closed")]
        miss[s] = [sum(1 for r in o if r["wind"] is None), len(o)]
    out["outdoor_wind_missing_by_season"] = miss

    for era, lo, hi in (("2010-2017", 2010, 2017), ("2018-2025", 2018, 2025)):
        e = {}
        for c in ("indoor", "outdoor_lt10", "outdoor_10to14", "outdoor_ge15", "outdoor_wind_missing"):
            sub = [r for r in rows if lo <= r["s"] <= hi and cell(r) == c]
            if not sub:
                continue
            e[c] = {
                "n": len(sub),
                "mean_resid": round(mean([r["resid"] for r in sub]), 2),
                "mean_close": round(mean([r["tl"] for r in sub]), 1),
                "no_over_p10.5": rate(sub, lambda r: r["resid"] < 10.5),
                "no_over_p14.5": rate(sub, lambda r: r["resid"] < 14.5),
                "no_over_p17.5": rate(sub, lambda r: r["resid"] < 17.5),
                "no_under_m10.5": rate(sub, lambda r: r["resid"] > -10.5),
                "no_under_m14.5": rate(sub, lambda r: r["resid"] > -14.5),
            }
        out["wind_cells_" + era] = e

    # walk-forward: base rate vs wind-cell rate, three NO-Over rungs
    wf = {}
    for k in (10.5, 14.5, 17.5):
        recs = []
        for S in range(2014, 2026):
            tr = [r for r in rows if 2006 <= r["s"] < S]
            te = [r for r in rows if r["s"] == S]
            base = mean([1.0 if r["resid"] < k else 0.0 for r in tr])
            cr = {}
            for c in ("indoor", "outdoor_lt10", "outdoor_10to14", "outdoor_ge15", "outdoor_wind_missing"):
                sub = [r for r in tr if cell(r) == c]
                # shrink the cell rate toward the base rate with 200 pseudo-games
                cr[c] = (sum(1.0 if r["resid"] < k else 0.0 for r in sub) + 200 * base) / (len(sub) + 200)
            for r in te:
                y = 1.0 if r["resid"] < k else 0.0
                recs.append((S, cell(r), y, base, cr[cell(r)]))
        windy = [x for x in recs if x[1] in ("outdoor_10to14", "outdoor_ge15")]
        calm = [x for x in recs if x[1] in ("outdoor_lt10", "indoor")]
        by_season = defaultdict(lambda: [0.0, 0])
        for x in recs:
            b = by_season[x[0]]
            b[0] += (x[3] - x[2]) ** 2 - (x[4] - x[2]) ** 2
            b[1] += 1
        d = [(v[0] / v[1]) for v in by_season.values()]
        md = mean(d)
        sd = math.sqrt(sum((x - md) ** 2 for x in d) / (len(d) - 1))
        wf["no_over_close_plus_%s" % k] = {
            "n": len(recs),
            "brier_base": round(mean([(x[3] - x[2]) ** 2 for x in recs]), 5),
            "brier_wind_cells": round(mean([(x[4] - x[2]) ** 2 for x in recs]), 5),
            "season_mean_brier_gain": round(md, 6),
            "season_gain_t": round(md / (sd / math.sqrt(len(d))), 2),
            "seasons_improved": "%d/%d" % (sum(1 for x in d if x > 0), len(d)),
            "windy_ge10": {"n": len(windy), "pred_base_pct": round(100 * mean([x[3] for x in windy]), 2), "pred_cell_pct": round(100 * mean([x[4] for x in windy]), 2), "hit_pct": round(100 * mean([x[2] for x in windy]), 2)},
            "calm_or_indoor": {"n": len(calm), "pred_base_pct": round(100 * mean([x[3] for x in calm]), 2), "pred_cell_pct": round(100 * mean([x[4] for x in calm]), 2), "hit_pct": round(100 * mean([x[2] for x in calm]), 2)},
            "windy_hit_by_season": {str(S): [round(100 * mean([x[2] for x in windy if x[0] == S]), 1), sum(1 for x in windy if x[0] == S)] for S in range(2014, 2026)},
        }
    out["walk_forward_wind"] = wf

    # referee terciles at higher rungs (as-of shrunk index, K=60, prior 3 seasons + season to date)
    hist = defaultdict(list)
    for r in rows:
        h = [x for (s, x) in hist[r["ref"]] if s >= r["s"] - 3] if r["ref"] else []
        r["ref_n"] = len(h)
        r["ref_idx"] = sum(h) / (len(h) + 60.0) if h else 0.0
        if r["ref"]:
            hist[r["ref"]].append((r["s"], r["resid"]))
    ev = [r for r in rows if r["s"] >= 2012 and r["ref_n"] >= 30]
    q = sorted(r["ref_idx"] for r in ev)
    c1, c2 = q[len(q) // 3], q[2 * len(q) // 3]
    out["ref_terciles_pooled_2012plus"] = {
        "cuts": [round(c1, 3), round(c2, 3)],
        "no_over_p14.5": [rate([r for r in ev if (0 if r["ref_idx"] < c1 else 1 if r["ref_idx"] < c2 else 2) == b], lambda r: r["resid"] < 14.5) for b in (0, 1, 2)],
        "no_over_p17.5": [rate([r for r in ev if (0 if r["ref_idx"] < c1 else 1 if r["ref_idx"] < c2 else 2) == b], lambda r: r["resid"] < 17.5) for b in (0, 1, 2)],
    }
    print(json.dumps(out, separators=(",", ":")))


if __name__ == "__main__":
    main()
