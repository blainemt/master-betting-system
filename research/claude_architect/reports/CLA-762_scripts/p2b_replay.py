"""CLA-762 pass 2b: replay S762-5 (team-script exposure) and ticket_p_coupled on placed waves (Dec 3-26).
Uses pl762.jsonl (valid-book placed ticket-legs only), so ticket outcomes are over the valid legs seen."""
import json, os, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla762_p2b_rules as R  # noqa: E402

pl = [json.loads(l) for l in open(HERE + "/pl762.jsonl")]
waves = collections.defaultdict(lambda: collections.defaultdict(list))
for r in pl:
    waves[(r["d"], r["tag"].split("_")[0])][r["t"]].append(r)   # wave = slate date + label (rungs pooled)

out = {"waves": 0, "tickets": 0, "flagged": 0, "by_sport_units_over": collections.Counter(),
       "unit_miss_rate_over_cap": [0, 0], "unit_miss_rate_under_cap": [0, 0], "worst_units": []}
cf = []
units_all = []
LEG = []
for (d, tag), tk in waves.items():
    tickets = list(tk.values())
    out["waves"] += 1
    out["tickets"] += len(tickets)
    res = R.team_script_exposure(tickets)
    out["flagged"] += len(res["tickets_flagged"])
    # unit-level: did the unit have >= 1 miss among its player legs?
    unit_legs = collections.defaultdict(dict)
    for t in tickets:
        for leg in t:
            u = R.leg_unit(leg)
            if u:
                unit_legs["|".join(u)][leg["leg"]] = leg["y"]
    pmap = {l["leg"]: l["p"] for t in tickets for l in t}
    for u, ls in unit_legs.items():
        over_ = u in res["units_over_cap"]
        for lg, y in ls.items():
            LEG.append({"over": over_, "p": pmap[lg], "y": y, "g": u.split("|")[0]})
        miss = int(any(y == 0 for y in ls.values()))
        key = "unit_miss_rate_over_cap" if u in res["units_over_cap"] else "unit_miss_rate_under_cap"
        out[key][0] += miss
        out[key][1] += 1
        if u in res["units_over_cap"]:
            out["by_sport_units_over"][ls and next(iter(tickets))[0]["sp"]] += 0
            sp = [l for t in tickets for l in t if "|".join(R.leg_unit(l) or ("", "", "")) == u][0]["sp"]
            out["by_sport_units_over"][sp] += 1
            units_all.append({"wave": f"{d}/{tag}", "unit": u, "tickets": len(res["units_over_cap"][u]),
                              "legs": len(ls), "misses": sum(1 for y in ls.values() if y == 0), "sp": sp})
    for t in tickets:
        c = R.ticket_p_coupled(t)
        cf.append(c["coupling_factor"])
out["by_sport_units_over"] = dict(out["by_sport_units_over"])
out["worst_units"] = sorted(units_all, key=lambda x: (-x["misses"] * x["tickets"]))[:10]
cf.sort()
out["coupling_factor_quantiles"] = {q: cf[int(q * (len(cf) - 1))] for q in (0.01, 0.1, 0.5, 0.9, 0.99)}
out["coupling_factor_mean"] = round(sum(cf) / len(cf), 5)
for k in ("unit_miss_rate_over_cap", "unit_miss_rate_under_cap"):
    m, n = out[k]
    out[k] = {"units": n, "units_with_miss": m, "rate": round(m / n, 4) if n else None}
for flag in (True, False):
    v = [r for r in LEG if r["over"] == flag]
    res_g = collections.defaultdict(float)
    for r in v:
        res_g[r["g"]] += r["y"] - r["p"]
    den = sum(x * x for x in res_g.values()) ** 0.5
    out["leg_level_over_cap" if flag else "leg_level_under_cap"] = {
        "leg_wave_rows": len(v), "hit": round(sum(r["y"] for r in v) / len(v), 4),
        "mid": round(sum(r["p"] for r in v) / len(v), 4),
        "gap_pp": round(100 * sum(r["y"] - r["p"] for r in v) / len(v), 2),
        "z_game": round(sum(res_g.values()) / den, 2) if den else None}
json.dump(out, open(HERE + "/p2b_replay.json", "w"), indent=1)
print(json.dumps(out, indent=1))
