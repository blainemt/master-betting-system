"""CLA-096 NFL tests on data/raw/nfl_games.csv (nflverse game file). Read-only.

T1 referee total-tendency index (as-of, shrunk) vs residual to the closing total, walk-forward.
T2 overtime eras: residual and tail rates in overtime games before/after the 2025 rule.
T3 early-season market accuracy (weeks 1-3 vs later).
T4 rest (post-bye, short week).
All features use only games with an earlier date than the scored game.
"""
import csv
import json
import math
from collections import defaultdict

PATH = "data/raw/nfl_games.csv"
K_SHRINK = 60.0  # games of prior weight on a referee's mean residual
TAIL = 10.5  # points above/below the closing total


def fnum(x):
    try:
        return float(x)
    except Exception:
        return None


def load():
    rows = []
    for r in csv.DictReader(open(PATH)):
        tl = fnum(r["total_line"])
        hs, as_ = fnum(r["home_score"]), fnum(r["away_score"])
        if tl is None or hs is None or as_ is None:
            continue
        rows.append(
            dict(
                gid=r["game_id"],
                s=int(r["season"]),
                wk=int(r["week"]),
                gt=r["game_type"],
                d=r["gameday"],
                tot=hs + as_,
                tl=tl,
                resid=hs + as_ - tl,
                ot=r["overtime"] == "1",
                ref=(r["referee"] or "").strip(),
                sp=fnum(r["spread_line"]),
                hr=fnum(r["home_rest"]),
                ar=fnum(r["away_rest"]),
                roof=r["roof"],
                wind=fnum(r["wind"]),
            )
        )
    rows.sort(key=lambda x: (x["d"], x["gid"]))
    return rows


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def sd(xs):
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) if len(xs) > 1 else float("nan")


def cluster_slope(xs, ys, cl):
    """OLS slope of y on x with intercept, cluster-robust SE by cl."""
    n = len(xs)
    mx, my = mean(xs), mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    a = my - b * mx
    g = defaultdict(float)
    for x, y, c in zip(xs, ys, cl):
        g[c] += (x - mx) * (y - a - b * x)
    G = len(g)
    v = sum(v * v for v in g.values()) / (sxx * sxx) * (G / (G - 1))
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = sum((y - my) ** 2 for y in ys)
    return dict(n=n, slope=round(b, 4), se=round(math.sqrt(v), 4), z=round(b / math.sqrt(v), 2), corr=round(sxy / math.sqrt(sxx * syy), 4), clusters=G)


def rate(rows, f):
    n = len(rows)
    k = sum(1 for r in rows if f(r))
    p = k / n if n else float("nan")
    se = math.sqrt(p * (1 - p) / n) if n else float("nan")
    return dict(n=n, k=k, rate=round(100 * p, 2), se=round(100 * se, 2))


def main():
    rows = load()
    out = {}
    out["n_games_with_close"] = len(rows)
    out["seasons"] = [rows[0]["s"], rows[-1]["s"]]
    out["resid_sd_2010plus"] = round(sd([r["resid"] for r in rows if r["s"] >= 2010]), 2)

    # ---- T1 referee as-of index
    hist = defaultdict(list)  # ref -> list of (season, resid)
    for r in rows:
        h = [x for (s, x) in hist[r["ref"]] if s >= r["s"] - 3] if r["ref"] else []
        r["ref_n"] = len(h)
        r["ref_idx"] = sum(h) / (len(h) + K_SHRINK) if h else 0.0
        r["ref_raw"] = mean(h) if h else None
        if r["ref"]:
            hist[r["ref"]].append((r["s"], r["resid"]))
    ev = [r for r in rows if r["s"] >= 2010 and r["ref_n"] >= 30]
    out["T1_ref_index"] = {
        "eval_games": len(ev),
        "idx_sd": round(sd([r["ref_idx"] for r in ev]), 3),
        "raw_mean_sd": round(sd([r["ref_raw"] for r in ev]), 3),
        "slope_resid_on_idx": cluster_slope([r["ref_idx"] for r in ev], [r["resid"] for r in ev], [(r["s"], r["wk"]) for r in ev]),
        "slope_by_era": {
            era: cluster_slope([r["ref_idx"] for r in ev if lo <= r["s"] <= hi], [r["resid"] for r in ev if lo <= r["s"] <= hi], [(r["s"], r["wk"]) for r in ev if lo <= r["s"] <= hi])
            for era, lo, hi in [("2010-2015", 2010, 2015), ("2016-2020", 2016, 2020), ("2021-2026", 2021, 2026)]
        },
    }
    # year-over-year stability of a referee's season mean residual
    by = defaultdict(list)
    for r in rows:
        if r["ref"] and r["s"] >= 2003:
            by[(r["ref"], r["s"])].append(r["resid"])
    pairs = [(mean(v), mean(by[(ref, s + 1)])) for (ref, s), v in by.items() if len(v) >= 10 and len(by.get((ref, s + 1), [])) >= 10]
    xs, ys = [p[0] for p in pairs], [p[1] for p in pairs]
    mx, my = mean(xs), mean(ys)
    yoy = sum((x - mx) * (y - my) for x, y in pairs) / math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
    per_season_sd = sd(xs)
    out["T1_ref_yoy"] = {"ref_season_pairs": len(pairs), "yoy_corr": round(yoy, 4), "sd_of_ref_season_means": round(per_season_sd, 2), "noise_sd_expected_n16": round(out["resid_sd_2010plus"] / 4.0, 2)}
    # extreme referee-seasons: what happened next season
    ext = sorted(pairs, key=lambda p: p[0])
    lo5, hi5 = ext[: max(1, len(ext) // 10)], ext[-max(1, len(ext) // 10):]
    out["T1_ref_extremes_next_season"] = {
        "bottom_decile_mean_then_next": [round(mean([p[0] for p in lo5]), 2), round(mean([p[1] for p in lo5]), 2)],
        "top_decile_mean_then_next": [round(mean([p[0] for p in hi5]), 2), round(mean([p[1] for p in hi5]), 2)],
    }
    # walk-forward tail-leg test: NO Over (close + 10.5) and NO Under (close - 10.5) by index tercile
    wf = []
    for S in range(2012, 2027):
        tr = [r for r in ev if r["s"] < S]
        te = [r for r in ev if r["s"] == S]
        if len(tr) < 300 or not te:
            continue
        q = sorted(r["ref_idx"] for r in tr)
        c1, c2 = q[len(q) // 3], q[2 * len(q) // 3]
        base = mean([1.0 if r["resid"] < TAIL else 0.0 for r in tr])
        cell = {}
        for b in (0, 1, 2):
            sub = [r for r in tr if (0 if r["ref_idx"] < c1 else 1 if r["ref_idx"] < c2 else 2) == b]
            cell[b] = mean([1.0 if r["resid"] < TAIL else 0.0 for r in sub])
        for r in te:
            b = 0 if r["ref_idx"] < c1 else 1 if r["ref_idx"] < c2 else 2
            wf.append(dict(S=S, b=b, y=1.0 if r["resid"] < TAIL else 0.0, yu=1.0 if r["resid"] > -TAIL else 0.0, p0=base, p1=cell[b]))
    out["T1_wf_no_over_close_plus_10p5"] = {
        "n": len(wf),
        "hit_by_idx_tercile_low_mid_high": [rate([w for w in wf if w["b"] == b], lambda w: w["y"] == 1.0) for b in (0, 1, 2)],
        "no_under_hit_by_tercile": [rate([w for w in wf if w["b"] == b], lambda w: w["yu"] == 1.0) for b in (0, 1, 2)],
        "brier_base_rate": round(mean([(w["p0"] - w["y"]) ** 2 for w in wf]), 5),
        "brier_tercile_cells": round(mean([(w["p1"] - w["y"]) ** 2 for w in wf]), 5),
        "mean_pred_base": round(100 * mean([w["p0"] for w in wf]), 2),
        "realized": round(100 * mean([w["y"] for w in wf]), 2),
    }

    # ---- T2 overtime eras
    reg = [r for r in rows if r["gt"] == "REG"]
    eras = [("2012-2016", 2012, 2016), ("2017-2024", 2017, 2024), ("2025-2026", 2025, 2026)]
    t2 = {}
    for name, lo, hi in eras:
        sub = [r for r in reg if lo <= r["s"] <= hi]
        ot = [r for r in sub if r["ot"]]
        no = [r for r in sub if not r["ot"]]
        close = [r for r in sub if r["sp"] is not None and abs(r["sp"]) <= 3.0]
        t2[name] = {
            "games": len(sub),
            "ot_share_pct": round(100 * len(ot) / len(sub), 2),
            "ot_share_spread_le3_pct": round(100 * sum(1 for r in close if r["ot"]) / max(1, len(close)), 2),
            "ot_mean_resid": round(mean([r["resid"] for r in ot]), 2),
            "non_ot_mean_resid": round(mean([r["resid"] for r in no]), 2),
            "ot_over_close_plus_10p5": rate(ot, lambda r: r["resid"] > TAIL),
            "non_ot_over_close_plus_10p5": rate(no, lambda r: r["resid"] > TAIL),
            "all_over_close_plus_10p5": rate(sub, lambda r: r["resid"] > TAIL),
            "ot_mean_total": round(mean([r["tot"] for r in ot]), 2),
        }
    out["T2_overtime_eras"] = t2

    # ---- T3 early season
    t3 = {}
    for name, f in [("wk1-3", lambda r: r["wk"] <= 3), ("wk4-9", lambda r: 4 <= r["wk"] <= 9), ("wk10-18", lambda r: r["wk"] >= 10)]:
        sub = [r for r in reg if r["s"] >= 2010 and f(r)]
        t3[name] = {
            "n": len(sub),
            "mae_vs_close": round(mean([abs(r["resid"]) for r in sub]), 2),
            "sd_resid": round(sd([r["resid"] for r in sub]), 2),
            "mean_resid": round(mean([r["resid"] for r in sub]), 2),
            "no_over_plus_10p5_hit": rate(sub, lambda r: r["resid"] < TAIL),
            "no_under_minus_10p5_hit": rate(sub, lambda r: r["resid"] > -TAIL),
        }
    out["T3_week_buckets_2010plus"] = t3

    # ---- T4 rest
    t4 = {}
    for name, f in [
        ("both_std_6to8", lambda r: r["hr"] and r["ar"] and 6 <= r["hr"] <= 8 and 6 <= r["ar"] <= 8),
        ("any_short_le4", lambda r: r["hr"] and r["ar"] and min(r["hr"], r["ar"]) <= 4),
        ("any_post_bye_ge13", lambda r: r["hr"] and r["ar"] and max(r["hr"], r["ar"]) >= 13),
    ]:
        sub = [r for r in reg if r["s"] >= 2010 and f(r)]
        m = mean([r["resid"] for r in sub])
        t4[name] = {"n": len(sub), "mean_resid": round(m, 2), "se": round(sd([r["resid"] for r in sub]) / math.sqrt(len(sub)), 2), "no_over_plus_10p5_hit": rate(sub, lambda r: r["resid"] < TAIL)}
    out["T4_rest_2010plus"] = t4

    # ---- T5 wind (outdoor, 2010-2025; 2026 wind blank)
    t5 = {}
    for name, f in [("wind_lt10", lambda r: r["wind"] is not None and r["wind"] < 10), ("wind_10to14", lambda r: r["wind"] is not None and 10 <= r["wind"] < 15), ("wind_ge15", lambda r: r["wind"] is not None and r["wind"] >= 15)]:
        sub = [r for r in reg if 2010 <= r["s"] <= 2025 and r["roof"] in ("outdoors", "open") and f(r)]
        t5[name] = {"n": len(sub), "mean_resid": round(mean([r["resid"] for r in sub]), 2), "se": round(sd([r["resid"] for r in sub]) / math.sqrt(max(1, len(sub))), 2), "no_over_plus_10p5_hit": rate(sub, lambda r: r["resid"] < TAIL)}
    out["T5_wind_outdoor_2010_2025"] = t5

    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
