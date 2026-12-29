"""CLA-803 F/G/H: null-table cap study after the wipe-metric fix, within-ticket pair residual decomposition,
and swap feasibility (distinct units needed under a cap vs distinct units available on the slate)."""
import json, math, os, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import p3_waves as W  # noqa: E402
import cla803_team_factor as F  # noqa: E402


def pair_cat(a, b):
    if a["g"] != b["g"]:
        return "cross_game"
    if a["e"] == b["e"] and a["fam"] in F.PLAYER_FAMS and b["fam"] in F.PLAYER_FAMS:
        return "same_player"
    ua, ub = F.leg_unit(a), F.leg_unit(b)
    if ua and ub:
        if ua[1] != ub[1]:
            return "same_game_OT"
        return "same_game_SS" if ua[2] == ub[2] else "same_game_SO"
    if ua or ub:
        return "same_game_player_x_gameline"
    return "same_game_gameline_x_gameline"


def decompose(tick, comp, meta):
    acc = collections.defaultdict(lambda: collections.defaultdict(float))
    npairs = collections.Counter()
    diag = 0.0
    for t in comp:
        legs = tick[t]
        w = meta[t]["wave"]
        for l in legs:
            diag += (l["y"] - l["p"]) ** 2
        for i in range(len(legs)):
            for j in range(i + 1, len(legs)):
                c = pair_cat(legs[i], legs[j])
                acc[c][w] += (legs[i]["y"] - legs[i]["p"]) * (legs[j]["y"] - legs[j]["p"])
                npairs[c] += 1
    out = {"diag_sum": round(diag, 2)}
    for c, g in acc.items():
        s = sum(g.values()); se = math.sqrt(sum(v * v for v in g.values()))
        out[c] = {"pairs": npairs[c], "sum_resid_product": round(s, 2), "x2_contrib_to_sq_dev": round(2 * s, 2),
                  "z_wave": round(s / se, 2) if se else None}
    return out


def feasibility(tick, meta):
    """Per h2 wave: unit-slots S (sum over tickets of distinct units on the ticket); with cap c the wave needs
    at least ceil(S / c) distinct units. Available = distinct units on that slate date among tracker
    (g781 NBA/NHL props, mid >= 0.85) and placed legs (pl762) of the same sports."""
    avail = collections.defaultdict(set)
    for line in open(REP + "/CLA-781_scripts/g781.jsonl"):
        r = json.loads(line)
        if not r["prop"] or r["m"] is None or r["m"] < 0.85:
            continue
        ent = r["l"].split(":")[0].split("-")[2]
        avail[r["d"]].add((r["g"], ent[:3], "over" if r["side"] == "yes" else "under", "trk"))
    waves = collections.defaultdict(list)
    for t, m in meta.items():
        waves[m["wave"]].append(t)
    rows = []
    for wv, ts in sorted(waves.items()):
        if wv[0] <= W.H1_END or len(ts) < 4:
            continue
        units_used = set(); slots = 0
        for t in ts:
            us = {F.leg_unit(l) for l in tick[t]} - {None}
            slots += len(us)
            units_used |= us
        n = len(ts)
        # approximate slate supply: placed units of that date + tracker (game, team-prefix, dir) cells
        placed_units = set()
        for t2, m2 in meta.items():
            if m2["d"] == wv[0]:
                placed_units |= {F.leg_unit(l) for l in tick[t2]} - {None}
        supply = len(placed_units) + len({(g, tp, d) for g, tp, d, _ in avail[wv[0]]
                                          if not any(u[0] == g and u[2] == d for u in placed_units)})
        row = {"wave": f"{wv[0]}/{wv[1]}", "tickets": n, "units_used": len(units_used), "unit_slots": slots,
               "supply_units_approx": supply}
        for share, mn in ((0.25, 3), (0.35, 2), (0.5, 3)):
            cap = max(mn, math.ceil(share * n))
            row[f"need_{share}_{mn}"] = math.ceil(slots / cap)
        rows.append(row)
    return rows


if __name__ == "__main__":
    tick, meta = W.load_waves()
    comp = W.complete_tickets(tick)
    out = {"decompose_all": decompose(tick, comp, meta)}
    print(json.dumps(out["decompose_all"]), flush=True)
    out["feasibility_h2"] = feasibility(tick, meta)
    for r in out["feasibility_h2"]:
        print(json.dumps(r), flush=True)
    out["cap_null_fixed"] = W.cap_study(tick, meta, "null")
    for h in ("h1", "h2", "all"):
        b = out["cap_null_fixed"][h]["1.0|0|0.0"]
        for k in ("1.0|0|0.0", "0.35|2|0.01", "0.25|3|0.01", "0.5|3|0.01"):
            v = out["cap_null_fixed"][h][k]
            print(h, k, v["e_wins"], round(v["e_wins"] / b["e_wins"] - 1, 4), v["mean_p_any_win"],
                  v["mean_worst_unit_wipe"], v["mean_sd_wins"], flush=True)
    json.dump(out, open(HERE + "/p3_extra.json", "w"), indent=1)
