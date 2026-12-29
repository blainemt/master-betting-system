"""CLA-803 I/J: exact E[wins] per cap policy (sum of exact factor-model ticket probabilities; the Monte Carlo
E[wins] in p3_waves.py carries about +-5% noise in h2), and robustness of the cross-game residual term."""
import json, math, os, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import p3_waves as W  # noqa: E402
import p3_extra as X  # noqa: E402
import cla803_team_factor as F  # noqa: E402

tick, meta = W.load_waves()
waves = collections.defaultdict(list)
for t, m in meta.items():
    waves[m["wave"]].append(t)
out = {"exact_e_wins": {}}
for tn in ("null", "tracker_all", "placed_all", "tracker_h1", "placed_h1"):
    tab = W.TABLES[tn]
    acc = collections.defaultdict(lambda: collections.defaultdict(float))
    for wv, ts in sorted(waves.items()):
        ts.sort(key=lambda t: meta[t]["tsu"])
        tickets = [tick[t] for t in ts]
        half = "h1" if wv[0] <= W.H1_END else "h2"
        for share, mn in W.POLICIES:
            cap = F.exposure_cap(tickets, share, mn)
            for cost in ((0.0,) if share >= 1 else (0.0, 0.01, 0.02)):
                tk2 = F.apply_swaps_synthetic(tickets, cap, cost) if cap["swaps"] else tickets
                e = sum(F.ticket_p_factor(t, tab)["p_factor"] for t in tk2)
                ei = sum(math.prod(l["p"] for l in t) for t in tk2)
                for h in (half, "all"):
                    acc[h][f"{share}|{mn}|{cost}"] += e
                    acc[h][f"{share}|{mn}|{cost}|indep"] += ei
    res = {}
    for h, d in acc.items():
        base = d["1.0|0|0.0"]
        res[h] = {k: {"e_wins": round(v, 4), "vs_as_built": round(v / base - 1, 4)} for k, v in d.items()
                  if not k.endswith("indep")}
        res[h]["as_built_indep"] = round(d["1.0|0|0.0|indep"], 4)
    out["exact_e_wins"][tn] = res
    print(tn, json.dumps({h: {k: v for k, v in r.items() if k in ("1.0|0|0.0", "0.35|2|0.01", "0.25|3|0.01",
                                                                  "0.5|3|0.01", "0.35|2|0.0", "as_built_indep")}
                          for h, r in res.items()}), flush=True)

# cross-game residual robustness: by half, top waves, leave-top-wave-out
comp = W.complete_tickets(tick)
by_w = collections.defaultdict(float)
by_h = collections.defaultdict(float)
nt = collections.Counter()
for t in comp:
    legs = tick[t]
    s = 0.0
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            if X.pair_cat(legs[i], legs[j]) == "cross_game":
                s += (legs[i]["y"] - legs[i]["p"]) * (legs[j]["y"] - legs[j]["p"])
    w = meta[t]["wave"]
    by_w[w] += s
    by_h["h1" if w[0] <= W.H1_END else "h2"] += s
    nt[w] += 1
top = sorted(by_w.items(), key=lambda kv: kv[1])[:5]
tot = sum(by_w.values())
rest = [v for k, v in by_w.items() if k != top[0][0]]
out["cross_game"] = {"total": round(tot, 2), "by_half": {k: round(v, 2) for k, v in by_h.items()},
                     "most_negative_waves": [{"wave": f"{k[0]}/{k[1]}", "sum": round(v, 2), "tickets": nt[k]} for k, v in top],
                     "drop_top_wave_total": round(sum(rest), 2),
                     "drop_top_wave_z": round(sum(rest) / math.sqrt(sum(v * v for v in rest)), 2)}
print(json.dumps(out["cross_game"]), flush=True)
json.dump(out, open(HERE + "/p3_exact.json", "w"), indent=1)
