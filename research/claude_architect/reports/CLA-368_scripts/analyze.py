"""CLA-368 main analysis. Reads only the public export; writes only under ./out/.

Usage: python3 analyze.py [n_tickets]
"""
import collections
import csv
import json
import math
import os
import sys
import time

import numpy as np

import cla368_lib as L

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
NT = int(sys.argv[1]) if len(sys.argv) > 1 else L.N_TICKETS

t0 = time.time()
rows = L.load()
print("loaded", len(rows), "rows; sha256 ok")

# ---------------------------------------------------------------- leg-level calibration
def leg_stats(sub):
    games = [r["game"] for r in sub]
    dates = [r["date"] for r in sub]
    gap = [r["hit"] - r["ask"] for r in sub]
    pr = [L.leg_profit(r["hit"], r["ask"]) for r in sub]
    ratio = [r["hit"] / r["ask"] for r in sub]
    a = L.mean_t_two_way(gap, games, dates)
    b = L.mean_t_two_way(pr, games, dates)
    c = L.mean_t_two_way([x - 1.0 for x in ratio], games, dates)
    m = L.mean_t_two_way([r["hit"] - (r["ask"] + r["bid"]) / 2.0 for r in sub], games, dates)
    return {"n": len(sub), "games": a["G_game"], "dates": a["G_date"],
            "half_spread": float(np.mean([r["width"] / 2.0 for r in sub])) if sub else float("nan"),
            "mid_gap": m["mean"], "mid_gap_t": m["t"],
            "hit": float(np.mean([r["hit"] for r in sub])) if sub else float("nan"),
            "ask": float(np.mean([r["ask"] for r in sub])) if sub else float("nan"),
            "gap": a["mean"], "gap_se": a["se"], "gap_t": a["t"],
            "gap_se_game": a["se_game"], "gap_se_date": a["se_date"],
            "profit": b["mean"], "profit_se": b["se"], "profit_t": b["t"],
            "ratio_m1": c["mean"], "ratio_t": c["t"]}


leg_tab = []
for pname, (pf_, _) in L.POOLS.items():
    for s in L.SPLITS + ("all",):
        sub = [r for r in rows if pf_(r) and (s == "all" or L.split_of(r["date"]) == s)]
        if sub:
            d = leg_stats(sub)
            d.update(group="pool", key=pname, split=s)
            leg_tab.append(d)
for s in L.SPLITS + ("all",):
    base = [r for r in rows if s == "all" or L.split_of(r["date"]) == s]
    cells = collections.defaultdict(list)
    for r in base:
        cells[("ask", "%.2f" % r["ask"])].append(r)
        if r["width"] <= 0.0501:
            cells[("ask_tight5", "%.2f" % r["ask"])].append(r)
        cells[("width", L.width_bucket(r))].append(r)
        cells[("sport_type", r["sport"] + "/" + r["leg_type"])].append(r)
        cells[("family_side", r["stat_family"] + "/" + r["side"])].append(r)
    for (g, k), sub in sorted(cells.items()):
        d = leg_stats(sub)
        d.update(group=g, key=k, split=s)
        leg_tab.append(d)
with open(os.path.join(OUT, "leg_calibration.json"), "w") as f:
    json.dump(leg_tab, f, indent=0)
print("leg calibration rows", len(leg_tab), "t=%.1fs" % (time.time() - t0))

# ---------------------------------------------------------------- ticket simulation
METRICS = ("x_nofee", "x_leg", "x_combo", "win", "pa", "mult")
date_rows = []       # per (pool, size, selection, date)
exact_rows = []      # closed-form RANDOM check per (pool, size, date)
for pname, (pfilt, _) in L.POOLS.items():
    bdg = L.by_date_game([r for r in rows if pfilt(r)])
    for date, games in bdg.items():
        da = L.DateArrays(games)
        for size in L.SIZES:
            if len(da.games) < size:
                continue
            exact_rows.append({"pool": pname, "size": size, "date": date,
                               "exact_nofee": L.exact_uniform_ev(games, size),
                               "exact_leg": L.exact_uniform_ev(
                                   games, size, lambda r: r["hit"] / (r["ask"] + L.fee(r["ask"])))})
            for sel in L.SELECTIONS:
                rng = L.date_rng(L.SEED, date, size, pname + "|" + sel)
                li = L.sample_tickets(da, size, NT, rng, sel)
                win, pa, pfee = L.ticket_arrays(da, li)
                date_rows.append({
                    "pool": pname, "size": size, "sel": sel, "date": date, "split": L.split_of(date),
                    "n": NT, "n_games": len(da.games), "n_legs": len(da.legs),
                    "x_nofee": float((win / pa).sum()),
                    "x_leg": float((win / pfee).sum()),
                    "x_combo": float((win / (pa + L.fee(pa))).sum()),
                    "win": float(win.sum()), "pa": float(pa.sum()), "mult": float((1.0 / pa).sum()),
                    "n_distinct": int(len({tuple(sorted(t)) for t in li.tolist()})),
                })
    print("pool", pname, "done t=%.1fs" % (time.time() - t0))

with open(os.path.join(OUT, "date_level.jsonl"), "w") as f:
    for d in date_rows:
        f.write(json.dumps(d) + "\n")
with open(os.path.join(OUT, "exact_random.jsonl"), "w") as f:
    for d in exact_rows:
        f.write(json.dumps(d) + "\n")

# ---------------------------------------------------------------- ledger
grp = collections.defaultdict(list)
for d in date_rows:
    grp[(d["pool"], d["size"], d["sel"], d["split"])].append(d)
    grp[(d["pool"], d["size"], d["sel"], "all")].append(d)

ledger = []
vid = 0
vids = {}
for pname in L.POOLS:
    for size in L.SIZES:
        for sel in L.SELECTIONS:
            vid += 1
            vids[(pname, size, sel)] = "V%03d" % vid
for (pname, size, sel, split), ds in sorted(grp.items(), key=lambda kv: (vids[kv[0][:3]], kv[0][3])):
    dn = {d["date"]: d["n"] for d in ds}
    stats = {}
    for m in ("x_nofee", "x_leg", "x_combo", "win", "pa", "mult"):
        stats[m] = L.date_cluster_from_sums({d["date"]: d[m] for d in ds}, dn)
    G, N = stats["x_nofee"][2], stats["x_nofee"][3]
    base = {"variant": vids[(pname, size, sel)], "pool": pname, "size": size, "selection": sel,
            "split": split, "dates": G, "tickets": N,
            "win_rate": stats["win"][0], "mean_fair_prob": stats["pa"][0],
            "mean_payout_multiple": stats["mult"][0],
            "median_games_per_date": float(np.median([d["n_games"] for d in ds]))}
    for feemode, key in (("nofee", "x_nofee"), ("legfee", "x_leg")):
        mx, sx = stats[key][0], stats[key][1]
        for h in L.HAIRCUTS:
            row = dict(base)
            mean = h * mx - 1.0
            se = h * sx if not math.isnan(sx) else float("nan")
            row.update(fee=feemode, haircut=h, mean=mean, se=se, t=L.tstat(mean, se),
                       priced_variant="%s_%s_h%03d" % (base["variant"], feemode, round(h * 100)))
            ledger.append(row)
    mx, sx = stats["x_combo"][0], stats["x_combo"][1]
    row = dict(base)
    row.update(fee="combofee", haircut=1.0, mean=mx - 1.0, se=sx, t=L.tstat(mx - 1.0, sx),
               priced_variant="%s_combofee_h100" % base["variant"])
    ledger.append(row)

cols = ["priced_variant", "variant", "pool", "size", "selection", "fee", "haircut", "split", "dates",
        "tickets", "mean", "se", "t", "win_rate", "mean_fair_prob", "mean_payout_multiple",
        "median_games_per_date"]
with open(os.path.join(OUT, "ledger_long.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    for r in ledger:
        w.writerow({c: r[c] for c in cols})
with open(os.path.join(OUT, "ledger_long.json"), "w") as f:
    json.dump(ledger, f)
print("ledger rows", len(ledger), "rules", len(vids), "t=%.1fs" % (time.time() - t0))

# sampler check against the closed form (RANDOM only)
ex = {(d["pool"], d["size"], d["date"]): d for d in exact_rows}
worst = 0.0
tot = collections.defaultdict(lambda: [0.0, 0.0, 0])
for d in date_rows:
    if d["sel"] != "RANDOM":
        continue
    e = ex[(d["pool"], d["size"], d["date"])]
    diff = d["x_nofee"] / d["n"] - e["exact_nofee"]
    worst = max(worst, abs(diff))
    a = tot[(d["pool"], d["size"], d["split"])]
    a[0] += d["x_nofee"] / d["n"]
    a[1] += e["exact_nofee"]
    a[2] += 1
chk = [{"pool": k[0], "size": k[1], "split": k[2], "dates": v[2], "sampled": v[0] / v[2] - 1,
        "exact": v[1] / v[2] - 1} for k, v in sorted(tot.items())]
with open(os.path.join(OUT, "sampler_vs_exact.json"), "w") as f:
    json.dump({"worst_single_date_abs_diff": worst, "by_cell": chk}, f, indent=0)
print("sampler vs exact: worst single-date abs diff %.4f; worst pooled abs diff %.5f" % (
    worst, max(abs(c["sampled"] - c["exact"]) for c in chk)))
print("done t=%.1fs" % (time.time() - t0))
