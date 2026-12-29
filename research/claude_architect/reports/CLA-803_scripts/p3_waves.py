"""CLA-803 C/D/E: ticket miss-count dispersion, S803-5 cap tuning by wave simulation, Dabble slip SO check.

C  Complete placed tickets (all legs in pl762 = n_legs of the settled combo): observed squared deviation of
   the miss count against Var under independence and under the factor model (h1-fit tables on h2 tickets).
D  Waves (slate date + label, rungs pooled, as pass 2b) re-simulated under three factor tables (null,
   tracker-fit, placed-fit) and nine cap policies, with ideal switch-player swaps priced at p_cost 0 / 0.01.
   Tune on h1 waves (Dec 3-15), report h2 (Dec 16-26).
E  Graded Dabble slips (CLA-088 legs_u.jsonl): miss count vs expectation for slips with / without a
   same-team opposite-direction (SO) pair.
Read-only inputs: pl762.jsonl, data/real_kalshi_combos.jsonl (leg_grades rows), legs_u.jsonl, p3_fit.json.
"""
import json, math, os, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(REP, "../../.."))
sys.path.insert(0, HERE)
sys.path.insert(0, REP + "/CLA-762_scripts")
import cla803_team_factor as F  # noqa: E402
from p2b_analysis_helpers import split_game, team_of  # noqa: E402

H1_END = "2026-12-15"
FIT = {c["cell"]: c for c in json.load(open(HERE + "/p3_fit.json")) if "best" in c}
FIT_X = {}
if os.path.exists(HERE + "/p3_fit_nhl_ext.json"):
    FIT_X = {c["cell"]: c for c in json.load(open(HERE + "/p3_fit_nhl_ext.json")) if "best" in c}


def tab_from(cells):
    t = {sp: {"lam": 0.0, "rho_ot": 0.0} for sp in F.CORE}
    for sp, cell in cells.items():
        c = FIT_X.get(cell) or FIT.get(cell)
        if c:
            t[sp] = {"lam": c["best"]["lam"], "rho_ot": c["best"]["rho_ot"]}
    return t


TABLES = {
    "null": tab_from({}),
    "tracker_all": tab_from({"nba": "tracker_nba_all", "nhl": "tracker_nhl_all", "nfl": "placed_nfl_all"}),
    "placed_all": tab_from({"nba": "placed_nba_all", "nhl": "placed_nhl_all", "nfl": "placed_nfl_all"}),
    "tracker_h1": tab_from({"nba": "tracker_nba_h1", "nhl": "tracker_nhl_h1"}),
    "placed_h1": tab_from({"nba": "placed_nba_h1", "nhl": "placed_nhl_h1"}),
}


def load_waves():
    pl = [json.loads(l) for l in open(REP + "/CLA-762_scripts/pl762.jsonl")]
    attach = collections.defaultdict(set)
    for r in pl:
        attach[r["g"]].add(r["e"])
    split = {g: split_game(g, sorted(es)) for g, es in attach.items()}
    tick = collections.defaultdict(list)
    meta = {}
    for r in pl:
        a, h = split[r["g"]]
        leg = {"leg": r["leg"], "sp": r["sp"], "fam": r["fam"], "g": r["g"], "e": r["e"], "side": r["side"],
               "p": min(0.995, max(0.005, r["p"])), "y": r["y"],
               "team": team_of(r["e"], a, h) if r["fam"] in F.PLAYER_FAMS else None}
        tick[r["t"]].append(leg)
        m = meta.setdefault(r["t"], {"d": r["d"], "wave": (r["d"], r["tag"].split("_")[0]), "tsu": r["tsu"]})
        m["tsu"] = min(m["tsu"], r["tsu"])
    # de-duplicate a leg listed twice on one ticket
    for t in tick:
        seen = {}
        for l in tick[t]:
            seen.setdefault(l["leg"], l)
        tick[t] = list(seen.values())
    return tick, meta


def complete_tickets(tick):
    lg = {}
    for line in open(ROOT + "/data/real_kalshi_combos.jsonl"):
        if '"leg_grades"' not in line:
            continue
        r = json.loads(line)
        if r.get("row_type") != "leg_grades":
            continue
        s = r["ticker"].split("-")[1] if r["ticker"].count("-") >= 2 else r["ticker"]
        lg[s] = {"n": r["n_legs"], "res": r["ticket_result"], "nm": r["n_miss"], "nv": r.get("n_void") or 0}
    return {t: lg[t] for t in tick if t in lg and lg[t]["n"] == len(tick[t]) and lg[t]["nv"] == 0}


def dispersion(tick, comp, meta, table, sel):
    rows = []
    for t, info in comp.items():
        if not sel(meta[t]["d"]):
            continue
        legs = tick[t]
        M = sum(1 for l in legs if l["y"] == 0)
        E = sum(1 - l["p"] for l in legs)
        Vi = sum(l["p"] * (1 - l["p"]) for l in legs)
        cov = 0.0
        for i in range(len(legs)):
            for j in range(i + 1, len(legs)):
                cov += F.leg_var_cov(legs[i], legs[j], table)
        rows.append({"t": t, "w": meta[t]["wave"], "M": M, "E": E, "Vi": Vi, "Vf": Vi + 2 * cov,
                     "nm_check": info["nm"]})
    if not rows:
        return None
    d2 = sum((r["M"] - r["E"]) ** 2 for r in rows)
    out = {"tickets": len(rows), "waves": len({r["w"] for r in rows}),
           "miss_obs": sum(r["M"] for r in rows), "miss_exp": round(sum(r["E"] for r in rows), 2),
           "sum_sq_dev": round(d2, 2), "sum_var_indep": round(sum(r["Vi"] for r in rows), 2),
           "sum_var_factor": round(sum(r["Vf"] for r in rows), 2),
           "nm_matches_leg_grades": sum(1 for r in rows if r["M"] == r["nm_check"])}
    for key in ("Vi", "Vf"):
        g = collections.defaultdict(float)
        for r in rows:
            g[r["w"]] += (r["M"] - r["E"]) ** 2 - r[key]
        s = sum(g.values()); se = math.sqrt(sum(v * v for v in g.values()))
        out[f"excess_{key}"] = round(s, 2)
        out[f"z_wave_{key}"] = round(s / se, 2) if se else None
    return out


POLICIES = [(1.0, 0)] + [(s, m) for s in (0.5, 0.35, 0.25, 0.15) for m in (2, 3)]


def cap_study(tick, meta, table_name, n_sims=400):
    table = TABLES[table_name]
    waves = collections.defaultdict(list)
    for t, m in meta.items():
        waves[m["wave"]].append(t)
    res = collections.defaultdict(lambda: collections.defaultdict(float))
    for wv, ts in sorted(waves.items()):
        ts.sort(key=lambda t: meta[t]["tsu"])
        tickets = [tick[t] for t in ts]
        half = "h1" if wv[0] <= H1_END else "h2"
        for share, mn in POLICIES:
            cap = F.exposure_cap(tickets, share, mn)
            for cost in ((0.0,) if share >= 1 else (0.0, 0.01)):
                tk2 = F.apply_swaps_synthetic(tickets, cap, cost) if cap["swaps"] else tickets
                sim = F.simulate_wave(tk2, n_sims=n_sims, seed=hash(wv) % 10007, table=table)
                key = f"{share}|{mn}|{cost}"
                for h in (half, "all"):
                    r = res[h][key] if False else None
                    acc = res[(h, key)]
                    acc["waves"] += 1
                    acc["tickets"] += len(tickets)
                    acc["e_wins"] += sim["e_wins"]
                    acc["p_any_win_sum"] += sim["p_any_win"]
                    acc["wipe_sum"] += sim["worst_unit_wipe_share"]
                    acc["sd_sum"] += sim["sd_wins"]
                    acc["swap_legs"] += cap["n_swap_legs"]
                    acc["tickets_touched"] += len(cap["tickets_touched"])
                    acc["sum_p_indep"] += sum(math.prod(l["p"] for l in t) for t in tk2)
    out = {}
    for (h, key), a in res.items():
        if not isinstance(h, str) or h not in ("h1", "h2", "all"):
            continue
        out.setdefault(h, {})[key] = {"waves": int(a["waves"]), "tickets": int(a["tickets"]),
                                      "e_wins": round(a["e_wins"], 3),
                                      "mean_p_any_win": round(a["p_any_win_sum"] / a["waves"], 4),
                                      "mean_worst_unit_wipe": round(a["wipe_sum"] / a["waves"], 4),
                                      "mean_sd_wins": round(a["sd_sum"] / a["waves"], 4),
                                      "swap_legs": int(a["swap_legs"]), "tickets_touched": int(a["tickets_touched"]),
                                      "sum_p_indep": round(a["sum_p_indep"], 3)}
    return out


def dabble_check(table):
    du = [json.loads(l) for l in open(REP + "/CLA-088_scripts/legs_u.jsonl")]
    slips = collections.defaultdict(list)
    for r in du:
        if r.get("hit") not in (0, 1) or r.get("pf") is None or r.get("date", "9") > "2026-12-26":
            continue
        slips[r["slip"]].append(r)
    rows = []
    for s, legs in slips.items():
        if len(legs) != 16:
            continue
        so = ss = 0
        for i in range(len(legs)):
            for j in range(i + 1, len(legs)):
                a, b = legs[i], legs[j]
                if a["ev"] != b["ev"] or not a.get("team") or a["team"] != b["team"] or a["player"] == b["player"]:
                    continue
                if (a["side"] == "more") == (b["side"] == "more"):
                    ss += 1
                else:
                    so += 1
        M = sum(1 for l in legs if l["hit"] == 0)
        E = sum(1 - l["pf"] for l in legs)
        rows.append({"slip": s, "M": M, "E": E, "so": so, "ss": ss, "all16": int(M == 0)})
    out = {"slips_16": len(rows)}
    for lab, f in (("with_SO", lambda r: r["so"] > 0), ("no_SO", lambda r: r["so"] == 0),
                   ("with_SS", lambda r: r["ss"] > 0), ("no_SS", lambda r: r["ss"] == 0)):
        v = [r for r in rows if f(r)]
        if v:
            out[lab] = {"slips": len(v), "mean_miss": round(sum(r["M"] for r in v) / len(v), 3),
                        "mean_exp_miss": round(sum(r["E"] for r in v) / len(v), 3),
                        "all16": sum(r["all16"] for r in v),
                        "mean_pairs": round(sum(r["so"] if "SO" in lab else r["ss"] for r in v) / len(v), 2)}
    return out


if __name__ == "__main__":
    tick, meta = load_waves()
    comp = complete_tickets(tick)
    res = {"tables": TABLES, "tickets_total": len(tick), "tickets_complete": len(comp),
           "complete_won": sum(1 for v in comp.values() if v["res"] == "yes")}
    res["C_dispersion"] = {
        "all_null": dispersion(tick, comp, meta, TABLES["null"], lambda d: True),
        "all_tracker_all_insample": dispersion(tick, comp, meta, TABLES["tracker_all"], lambda d: True),
        "all_placed_all_insample": dispersion(tick, comp, meta, TABLES["placed_all"], lambda d: True),
        "h2_null": dispersion(tick, comp, meta, TABLES["null"], lambda d: d > H1_END),
        "h2_tracker_h1fit": dispersion(tick, comp, meta, TABLES["tracker_h1"], lambda d: d > H1_END),
        "h2_placed_h1fit": dispersion(tick, comp, meta, TABLES["placed_h1"], lambda d: d > H1_END),
    }
    print(json.dumps(res["C_dispersion"], indent=1), flush=True)
    res["E_dabble"] = dabble_check(TABLES["null"])
    print(json.dumps(res["E_dabble"]), flush=True)
    res["D_cap"] = {}
    for tn in ("null", "tracker_all", "placed_all"):
        res["D_cap"][tn] = cap_study(tick, meta, tn)
        print(tn, json.dumps(res["D_cap"][tn].get("all", {}).get("1.0|0|0.0")), flush=True)
    json.dump(res, open(HERE + "/p3_waves.json", "w"), indent=1)
