"""CLA-367 main analysis: builds the full variant ledger (ledger.csv, ledger.md) and key tables (key.json).

Run: python3 analyze.py   (from this directory). No network, no database.
"""
import collections
import csv
import json
import math
import os

import numpy as np

import cla367_lib as L

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

SPLITS = ["train", "test", "holdout", "test+holdout"]
POPS = ["player_yes", "player_no"]

RULES = {
    "D0": "no rule: all legs (baseline)",
    "D1": "PRIMARY: same-family leg (yes or no) on >=3 of team's previous 5 slate dates",
    "D2": "as D1, earlier legs must be the same leg_type",
    "D3": ">=2 of team's previous 5",
    "D4": ">=4 of team's previous 5",
    "D5": "5 of team's previous 5",
    "D6": "3 of team's previous 3",
    "D7": ">=3 of the player's own previous 5 dates with any leg",
    "D8": ">=3 of the sport's previous 5 player-coverage dates",
    "D9": "D1, both groups limited to teams with >=5 earlier slate dates (full window)",
    "D10": "D1, tight quotes only (ask-bid <= 0.02)",
    "D11": "D1, one leg per player/date/family/leg_type (highest ask)",
}
FLAG_OF = {"D1": "D1", "D2": "D2", "D3": "D3", "D4": "D4", "D5": "D5", "D6": "D6", "D7": "D7", "D8": "D8",
           "D9": "D1", "D10": "D1", "D11": "D1"}


def in_split(r, s):
    if s == "test+holdout":
        return r["split"] in ("test", "holdout")
    return r["split"] == s


def one_per_group(rows):
    best = {}
    for r in rows:
        k = (r["sport"], r["player"], r["date"], r["stat_family"], r["leg_type"])
        b = best.get(k)
        if b is None or (r["ask"], b["kalshi_ticker"]) > (b["ask"], r["kalshi_ticker"]):
            best[k] = r
    keep = set(id(v) for v in best.values())
    return [r for r in rows if id(r) in keep]


def base_filter(d, rows):
    if d == "D9":
        return [r for r in rows if r["n_team_prev"] >= 5]
    if d == "D10":
        return [r for r in rows if r["spread"] <= 0.02 + 1e-9]
    if d == "D11":
        return one_per_group(rows)
    return rows


def cells_full(rows):
    """All cells used for D0 and D1."""
    out = [("pooled", lambda r: True)]
    sports = sorted(set(r["sport"] for r in rows))
    for s in sports:
        out.append(("sport=%s" % s, lambda r, s=s: r["sport"] == s))
    for s, f in sorted(set((r["sport"], r["stat_family"]) for r in rows)):
        out.append(("%s|%s" % (s, f), lambda r, s=s, f=f: r["sport"] == s and r["stat_family"] == f))
    for b in ["0.85-0.89", "0.90-0.95"]:
        out.append(("band=%s" % b, lambda r, b=b: r["band2"] == b))
    for s in sports:
        for b in ["0.85-0.89", "0.90-0.95"]:
            out.append(("%s|band=%s" % (s, b), lambda r, s=s, b=b: r["sport"] == s and r["band2"] == b))
    for s, f in sorted(set((r["sport"], r["stat_family"]) for r in rows)):
        for b in ["0.85-0.89", "0.90-0.95"]:
            out.append(("%s|%s|band=%s" % (s, f, b),
                        lambda r, s=s, f=f, b=b: r["sport"] == s and r["stat_family"] == f and r["band2"] == b))
    for b in ["0.85-0.87", "0.88-0.91", "0.92-0.95"]:
        out.append(("band3=%s" % b, lambda r, b=b: r["band3"] == b))
    for s in sports:
        for b in ["0.85-0.87", "0.88-0.91", "0.92-0.95"]:
            out.append(("%s|band3=%s" % (s, b), lambda r, s=s, b=b: r["sport"] == s and r["band3"] == b))
    return out


def cells_short(rows):
    out = [("pooled", lambda r: True)]
    for s in sorted(set(r["sport"] for r in rows)):
        out.append(("sport=%s" % s, lambda r, s=s: r["sport"] == s))
    for b in ["0.85-0.89", "0.90-0.95"]:
        out.append(("band=%s" % b, lambda r, b=b: r["band2"] == b))
    return out


def stats(rows):
    g = [r["game"] for r in rows]
    d = [r["date"] for r in rows]
    p = L.mean_t([r["profit"] for r in rows], g, d)
    c = L.mean_t([r["gap"] for r in rows], g, d)
    n = len(rows)
    return {
        "n": n,
        "hit": (sum(r["outcome_hit"] for r in rows) / n) if n else float("nan"),
        "ask": (sum(r["ask"] for r in rows) / n) if n else float("nan"),
        "profit": p["mean"], "t_profit": p["t"], "se_profit": p["se"],
        "se_game": p["se_game"], "se_date": p["se_date"], "G_game": p["G_game"], "G_date": p["G_date"],
        "gap": c["mean"], "t_gap": c["t"],
    }


def contrast(rows, flag):
    g = [r["game"] for r in rows]
    d = [r["date"] for r in rows]
    f = [r[flag] for r in rows]
    p = L.diff_t([r["profit"] for r in rows], f, g, d)
    c = L.diff_t([r["gap"] for r in rows], f, g, d)
    return {"diff_profit": p["mean"], "t_diff_profit": p["t"], "diff_gap": c["mean"], "t_diff_gap": c["t"]}


def controlled(rows, flag):
    """profit ~ flag + ask + sport x family FE + date FE; returns coef and larger-cluster t for the flag."""
    n = len(rows)
    f = np.array([r[flag] for r in rows], dtype=float)
    if n < 30 or f.sum() == 0 or f.sum() == n:
        return None
    cols = [np.ones(n), f, np.array([r["ask"] for r in rows])]
    fams = sorted(set((r["sport"], r["stat_family"]) for r in rows))[1:]
    for k in fams:
        cols.append(np.array([1.0 if (r["sport"], r["stat_family"]) == k else 0.0 for r in rows]))
    dates = sorted(set(r["date"] for r in rows))[1:]
    for k in dates:
        cols.append(np.array([1.0 if r["date"] == k else 0.0 for r in rows]))
    X = np.column_stack(cols)
    y = np.array([r["profit"] for r in rows])
    b, sg, Gg = L.ols_cluster(X, y, [r["game"] for r in rows])
    _, sd, Gd = L.ols_cluster(X, y, [r["date"] for r in rows])
    se = L._larger(sg[1], sd[1])
    return {"coef": float(b[1]), "se": se, "t": L._t(float(b[1]), se), "n": n, "n_locked": int(f.sum())}


def fmt(x, nd=4):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return ""
    if isinstance(x, float):
        return ("%+." + str(nd) + "f") % x
    return str(x)


def main():
    rows = L.load()
    pl, parse_stats = L.add_flags(rows)
    ledger = []
    key = {"parse_stats": {"%s_%d" % k: v for k, v in parse_stats.items()}}

    for pop in POPS:
        prow = [r for r in pl if r["leg_type"] == pop]
        for d in ["D0", "D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9", "D10", "D11"]:
            base = base_filter(d, prow) if d != "D0" else prow
            cells = cells_full(base) if d in ("D0", "D1") else cells_short(base)
            for cname, pred in cells:
                crow = [r for r in base if pred(r)]
                for s in SPLITS:
                    srow = [r for r in crow if in_split(r, s)]
                    if not srow:
                        continue
                    vid = "%s.%s.%s" % (d, "yes" if pop == "player_yes" else "no", cname)
                    rec = {"variant": vid, "def": d, "pop": pop, "cell": cname, "rule": RULES[d], "split": s}
                    if d == "D0":
                        a = stats(srow)
                        rec.update({"n_locked": a["n"], "hit_locked": a["hit"], "ask_locked": a["ask"],
                                    "profit_locked": a["profit"], "t_profit_locked": a["t_profit"],
                                    "gap_locked": a["gap"], "t_gap_locked": a["t_gap"],
                                    "G_game": a["G_game"], "G_date": a["G_date"],
                                    "n_not": 0})
                    else:
                        fl = FLAG_OF[d]
                        a = stats([r for r in srow if r[fl] == 1])
                        b = stats([r for r in srow if r[fl] == 0])
                        c = contrast(srow, fl)
                        rec.update({"n_locked": a["n"], "hit_locked": a["hit"], "ask_locked": a["ask"],
                                    "profit_locked": a["profit"], "t_profit_locked": a["t_profit"],
                                    "gap_locked": a["gap"], "t_gap_locked": a["t_gap"],
                                    "G_game": a["G_game"], "G_date": a["G_date"],
                                    "n_not": b["n"], "hit_not": b["hit"], "ask_not": b["ask"],
                                    "profit_not": b["profit"], "t_profit_not": b["t_profit"],
                                    "gap_not": b["gap"], "t_gap_not": b["t_gap"]})
                        rec.update(c)
                    ledger.append(rec)

    # D12 dose table and trend
    dose = []
    for pop in POPS:
        prow = [r for r in pl if r["leg_type"] == pop]
        for sp in ["pooled", "NBA", "NFL", "NHL"]:
            srow = [r for r in prow if sp == "pooled" or r["sport"] == sp]
            srow = [r for r in srow if r["split"] in ("test", "holdout")]
            if len(srow) < 5:
                continue
            for k in range(6):
                krow = [r for r in srow if r["cnt_team_any"] == k]
                if not krow:
                    continue
                a = stats(krow)
                dose.append({"pop": pop, "sport": sp, "count": k, **a})
                ledger.append({"variant": "D12.%s.%s.count=%d" % ("yes" if pop == "player_yes" else "no", sp, k),
                               "def": "D12", "pop": pop, "cell": "%s|count=%d" % (sp, k),
                               "rule": "dose: exactly %d of team's previous 5 slate dates with a same-family leg" % k,
                               "split": "test+holdout", "n_locked": a["n"], "hit_locked": a["hit"],
                               "ask_locked": a["ask"], "profit_locked": a["profit"],
                               "t_profit_locked": a["t_profit"], "gap_locked": a["gap"],
                               "t_gap_locked": a["t_gap"], "G_game": a["G_game"], "G_date": a["G_date"],
                               "n_not": 0})
            n = len(srow)
            X = np.column_stack([np.ones(n), np.array([r["cnt_team_any"] for r in srow], dtype=float)])
            y = np.array([r["profit"] for r in srow])
            b, sg, _ = L.ols_cluster(X, y, [r["game"] for r in srow])
            _, sd, _ = L.ols_cluster(X, y, [r["date"] for r in srow])
            se = L._larger(sg[1], sd[1])
            ledger.append({"variant": "D12.%s.%s.trend" % ("yes" if pop == "player_yes" else "no", sp),
                           "def": "D12", "pop": pop, "cell": "%s|trend" % sp,
                           "rule": "dose trend: OLS slope of profit per extra earlier date (0..5)",
                           "split": "test+holdout", "n_locked": n, "n_not": 0,
                           "diff_profit": float(b[1]), "t_diff_profit": L._t(float(b[1]), se)})
    key["dose"] = dose

    # controlled contrasts
    ctrl = []
    for pop in POPS:
        prow = [r for r in pl if r["leg_type"] == pop and r["split"] in ("test", "holdout")]
        for d in ["D1", "D9", "D2", "D7"]:
            base = base_filter(d, prow)
            for sp in ["pooled", "NBA", "NFL", "NHL"]:
                srow = [r for r in base if sp == "pooled" or r["sport"] == sp]
                c = controlled(srow, FLAG_OF[d])
                if c is None:
                    continue
                ctrl.append({"pop": pop, "def": d, "sport": sp, **c})
                ledger.append({"variant": "%sc.%s.%s" % (d, "yes" if pop == "player_yes" else "no", sp),
                               "def": d + "c", "pop": pop, "cell": "%s|controlled" % sp,
                               "rule": RULES[d] + "; OLS profit ~ flag + ask + family FE + date FE",
                               "split": "test+holdout", "n_locked": c["n_locked"], "n_not": c["n"] - c["n_locked"],
                               "diff_profit": c["coef"], "t_diff_profit": c["t"]})
    key["controlled"] = ctrl

    # D13: split the not-locked group into warm-up (flag impossible) and eligible-but-not-locked
    d13 = []
    for pop in POPS:
        prow = [r for r in pl if r["leg_type"] == pop and r["split"] in ("test", "holdout")]
        tag = "yes" if pop == "player_yes" else "no"
        for sp in ["pooled", "NBA", "NFL", "NHL"]:
            srow = [r for r in prow if sp == "pooled" or r["sport"] == sp]
            if len(srow) < 5:
                continue
            warm = [r for r in srow if r["n_team_prev"] < 3]
            elig = [r for r in srow if r["n_team_prev"] >= 3]
            a = stats(warm) if warm else None
            e1 = stats([r for r in elig if r["D1"] == 1])
            e0 = stats([r for r in elig if r["D1"] == 0])
            c = contrast(elig, "D1") if elig else {}
            if a:
                ledger.append({"variant": "D13.%s.%s.warmup" % (tag, sp), "def": "D13", "pop": pop,
                               "cell": "%s|warmup" % sp,
                               "rule": "warm-up legs: team has fewer than 3 earlier slate dates (flag impossible)",
                               "split": "test+holdout", "n_locked": a["n"], "hit_locked": a["hit"],
                               "ask_locked": a["ask"], "profit_locked": a["profit"],
                               "t_profit_locked": a["t_profit"], "gap_locked": a["gap"],
                               "t_gap_locked": a["t_gap"], "G_game": a["G_game"], "G_date": a["G_date"],
                               "n_not": 0})
            rec = {"variant": "D13.%s.%s.eligible" % (tag, sp), "def": "D13", "pop": pop,
                   "cell": "%s|eligible" % sp,
                   "rule": "D1 inside legs whose team has >=3 earlier slate dates (flag possible)",
                   "split": "test+holdout", "n_locked": e1["n"], "hit_locked": e1["hit"],
                   "ask_locked": e1["ask"], "profit_locked": e1["profit"], "t_profit_locked": e1["t_profit"],
                   "gap_locked": e1["gap"], "t_gap_locked": e1["t_gap"], "G_game": e1["G_game"],
                   "G_date": e1["G_date"], "n_not": e0["n"], "hit_not": e0["hit"], "ask_not": e0["ask"],
                   "profit_not": e0["profit"], "t_profit_not": e0["t_profit"], "gap_not": e0["gap"],
                   "t_gap_not": e0["t_gap"]}
            rec.update(c)
            ledger.append(rec)
            d13.append({"pop": pop, "sport": sp, "warm": a, "elig_locked": e1, "elig_not": e0, **c})
    key["d13"] = d13

    # primary row detail: both clustered SEs, a player-clustered side check, 95% interval
    prim = {}
    for pop in POPS:
        prow = [r for r in pl if r["leg_type"] == pop and r["split"] in ("test", "holdout") and r["D1"] == 1]
        a = stats(prow)
        X = np.ones((len(prow), 1))
        _, sp_, Gp = L.ols_cluster(X, [r["profit"] for r in prow], [(r["sport"], r["player"]) for r in prow])
        dates = sorted(set(r["date"] for r in prow))
        by_date = [np.mean([r["profit"] for r in prow if r["date"] == d]) for d in dates]
        prim[pop] = {"n": a["n"], "profit": a["profit"], "se": a["se_profit"], "se_game": a["se_game"],
                     "se_date": a["se_date"], "se_player": float(sp_[0]), "G_player": Gp,
                     "ci_lo": a["profit"] - 1.96 * a["se_profit"], "ci_hi": a["profit"] + 1.96 * a["se_profit"],
                     "dates": len(dates), "dates_positive": int(sum(1 for v in by_date if v > 0)),
                     "mean_fee": float(np.mean([L.fee(r["ask"]) for r in prow]))}
    key["primary_detail"] = prim

    cols = ["variant", "rule", "split", "n_locked", "hit_locked", "ask_locked", "profit_locked", "t_profit_locked",
            "gap_locked", "t_gap_locked", "n_not", "hit_not", "ask_not", "profit_not", "t_profit_not",
            "gap_not", "t_gap_not", "diff_profit", "t_diff_profit", "diff_gap", "t_diff_gap", "G_game", "G_date"]
    with open(os.path.join(OUT, "ledger.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in ledger:
            w.writerow([r.get(c, "") for c in cols])

    def cell(r, c):
        v = r.get(c, "")
        if v == "" or v is None:
            return ""
        if c in ("n_locked", "n_not", "G_game", "G_date"):
            return str(int(v))
        if c.startswith("t_"):
            return fmt(float(v), 2)
        if c in ("hit_locked", "ask_locked", "hit_not", "ask_not"):
            return "" if math.isnan(float(v)) else "%.3f" % float(v)
        if isinstance(v, float):
            return fmt(v, 4)
        return str(v)

    mcols = ["variant", "split", "n_locked", "hit_locked", "ask_locked", "profit_locked", "t_profit_locked",
             "gap_locked", "t_gap_locked", "n_not", "profit_not", "t_profit_not", "gap_not", "t_gap_not",
             "diff_profit", "t_diff_profit"]
    head = ["variant id", "split", "n (locked / all)", "hit", "ask", "profit", "t", "gap", "t gap",
            "n not", "profit not", "t", "gap not", "t gap", "diff profit", "t diff"]
    with open(os.path.join(OUT, "ledger.md"), "w") as f:
        f.write("| " + " | ".join(head) + " |\n")
        f.write("|" + "|".join(["---"] * len(head)) + "|\n")
        for r in ledger:
            f.write("| " + " | ".join(cell(r, c) for c in mcols) + " |\n")

    key["n_ledger_rows"] = len(ledger)
    key["n_variants"] = len(set(r["variant"] for r in ledger))
    key["n_variants_by_def"] = dict(collections.Counter(r["def"] for r in set(
        (r["variant"], r["def"]) for r in ledger) and [dict(variant=v, **{"def": d}) for v, d in set(
            (r["variant"], r["def"]) for r in ledger)]))
    # extra descriptives
    desc = {}
    for pop in POPS:
        prow = [r for r in pl if r["leg_type"] == pop]
        desc[pop] = {
            "players": len(set((r["sport"], r["player"]) for r in prow)),
            "games": len(set(r["game"] for r in prow)),
            "dates": len(set(r["date"] for r in prow)),
            "locked_players": len(set((r["sport"], r["player"]) for r in prow if r["D1"])),
            "mean_spread_locked": float(np.mean([r["spread"] for r in prow if r["D1"]])),
            "mean_spread_not": float(np.mean([r["spread"] for r in prow if not r["D1"]])),
            "mean_ask_locked": float(np.mean([r["ask"] for r in prow if r["D1"]])),
            "mean_ask_not": float(np.mean([r["ask"] for r in prow if not r["D1"]])),
        }
    key["desc"] = desc
    with open(os.path.join(OUT, "key.json"), "w") as f:
        json.dump(key, f, indent=1, default=float)
    print("ledger rows", key["n_ledger_rows"], "variants", key["n_variants"])
    print(json.dumps(key["n_variants_by_def"], sort_keys=True))
    print(json.dumps(desc, indent=1))
    print(json.dumps(key["parse_stats"]))


if __name__ == "__main__":
    main()
