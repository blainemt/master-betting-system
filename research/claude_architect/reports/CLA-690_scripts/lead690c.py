import json, sys
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-690_scripts")
import replay690 as rp
legs, ev = rp.load(); rp.attach_events(legs, ev)
P = rp.panel(legs, lo=0.85)
def flag(r):
    return r["sd"] == "yes" and any(e["rel"] == "teammate" and e["kind"] == "out" and 180 <= e["age1"] < 360 for e in r["rel"])
F = [r for r in P if flag(r)]
out = {"S690_2_all": rp.cell(F)}
for h, f in (("H1", lambda d: d <= "2026-12-13"), ("H2", lambda d: d > "2026-12-13")):
    out["S690_2_" + h] = rp.cell([r for r in F if f(r["d"])])
for mk in sorted(set(r["mk"] for r in F)):
    out["S690_2_" + mk] = rp.cell([r for r in F if r["mk"] == mk])
games = {}
for r in F:
    g = games.setdefault(r["g"], [0, 0, 0.0]); g[0] += 1; g[1] += r["y"]; g[2] += r["m1"]
big = max(games.items(), key=lambda kv: kv[1][0])[0]
out["S690_2_drop_biggest_game"] = {"game": big, "n_in_game": games[big][0], "cell": rp.cell([r for r in F if r["g"] != big])}
out["S690_2_games_neg"] = sum(1 for v in games.values() if v[1] < v[2]); out["S690_2_games"] = len(games)
wf = []
for k in (0, 50, 200):
    tm = to = 0.0; n = 0; bt = wr = 0
    for t in sorted(set(r["d"] for r in F)):
        if t < "2026-12-10":
            continue
        tr = [r for r in F if r["d"] < t]; te = [r for r in F if r["d"] == t]
        if not tr or not te:
            continue
        dl = sum(r["y"] - r["m1"] for r in tr) / len(tr) * len(tr) / (len(tr) + k)
        bm = sum((r["m1"] - r["y"]) ** 2 for r in te); bo = sum((min(0.995, max(0.005, r["m1"] + dl)) - r["y"]) ** 2 for r in te)
        tm += bm; to += bo; n += len(te); bt += bo < bm; wr += bo > bm
    wf.append({"k": k, "n_test": n, "brier_mid": round(tm / n, 5), "brier_off": round(to / n, 5), "days_better": bt, "days_worse": wr})
out["S690_2_wf"] = wf
json.dump(out, open(rp.OUT + "lead690c_out.json", "w"), indent=1)
for k, v in out.items():
    print(k, json.dumps(v))
