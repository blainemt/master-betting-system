#!/usr/bin/env python3
"""CLA-301 driver: parity checks, forward pricing test, shadow files, sealed forecast.

    python3 -B -I run_followthrough.py <repo_root> <step> [...]

Steps: parity_a, parity_b, forward, hist_side, shadow, d26_legs
Everything is read from JSON / JSONL files; outputs go to this folder.
No result of a game dated 2026-12-27 or later is read: the Dec 27 steps use
placement-time receipt fields and pre-game tracker quotes only.
"""
import json
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rfq_shadow_v2 as m  # noqa: E402

REPORTS = os.path.dirname(HERE)
V1 = os.path.join(REPORTS, "CLA-265_scripts")


def out_json(name, obj):
    with open(os.path.join(HERE, name), "w") as fh:
        json.dump(obj, fh, indent=1)


def tickets_for(slate):
    rows = []
    for t in m.read_jsonl(os.path.join(HERE, "receipts_placement.jsonl")):
        if not t["file"].startswith(slate) or not t.get("fill_price"):
            continue
        if any(l["side_ask"] is None for l in t["legs"]):
            continue
        rows.append(t)
    return sorted(rows, key=lambda t: t["ts_pt"])


# ------------------------------------------------------------------ parity
def parity_a(root):
    d = os.path.join(root, "research", "discovery", "gb145_rfq_experiments")
    rfqs = []
    for name in ("rfq_round1_results.json", "rfq_round2_results.json"):
        with open(os.path.join(d, name)) as fh:
            rfqs.extend(json.load(fh))
    got = m.rfq_observations(rfqs)
    want = m.read_jsonl(os.path.join(V1, "stage_a_rfq_obs.jsonl"))
    bad = []
    for g, w in zip(got, want):
        for k in w:
            if k == "added":
                wa = [{kk: vv for kk, vv in a.items() if kk != "graded_y"} for a in w["added"]]
                ok = m.same(g["added"], wa, 1e-9)
            else:
                ok = m.same(g.get(k), w[k], 1e-9)
            if not ok:
                bad.append((w["name"], k))
    bases = [r for r in got if r["is_base"]]
    var = [r for r in got if not r["is_base"]]

    def med(xs):
        return m.median([x for x in xs if x is not None])

    def cell(same_game, rnd):
        rows = [r for r in var if r["in_scope"] and r["same_game"] == same_game and r["round"] == rnd]
        return {"n": len(rows), "ref_present": sum(bool(r["ref_present"]) for r in rows),
                "med_ln_rho_ref": med([r["ln_rho_ref"] for r in rows]), "med_d_ref": med([r["d_ref"] for r in rows])}

    res = {"rows_python": len(got), "rows_jq": len(want), "field_mismatches": bad,
           "bases": len(bases), "quotes": sum(r["n_quotes"] for r in got),
           "real_quotes": sum(r["n_real_quotes"] for r in got),
           "makers": len({q["m"] for r in got for q in r["makers"]}),
           "in_scope_variants": sum(r["in_scope"] for r in var),
           "ref_base_ln_rho": [round(next(q["ln_rho"] for q in r["makers"] if q["m"] == "3bfc7aa4"), 4) for r in bases],
           "indep_r1": cell(False, 1), "indep_r2": cell(False, 2), "same_r1": cell(True, 1), "same_r2": cell(True, 2)}
    out_json("res_parity_stage_a.json", res)
    print(json.dumps(res))


def parity_b(root):
    obs = m.read_jsonl(os.path.join(REPORTS, "CLA-079_scripts", "obs.jsonl"))
    got = m.curve_walk_forward(obs)
    with open(os.path.join(V1, "stage_b_curve_wf.json")) as fh:
        want = json.load(fh)
    bad = []
    for k in ("n_rows", "n_days", "first_day", "last_day", "test_rows", "test_days", "first_test_day"):
        if got[k] != want[k]:
            bad.append(k)
    ws = {s["k"]: s for s in want["summary"]}
    for s in got["summary"]:
        if not m.same(s, ws[s["k"]], 1e-9):
            bad.append("summary:" + s["k"])
    for r in ("r1", "r2", "r3", "r4"):
        if not m.same(got["final"]["F"][r], want["final"]["F"][r], 1e-9):
            bad.append("final:" + r)
    if not m.close(got["final"]["f"], want["final"]["f"], 1e-12):
        bad.append("final:f")
    for g, w in zip(got["fits"], want["fits"]):
        if g["day"] != w["day"] or not m.same(g["F"], w["F"], 1e-9) or not m.close(g["f"], w["f"], 1e-12):
            bad.append("fits:" + g["day"])
    res = {"mismatches": bad, "summary_all": got["summary"][0], "final": got["final"]}
    out_json("res_parity_stage_b.json", res)
    print(json.dumps(res))


# ------------------------------------------------------------------ forward pricing test
def family(t):
    f = t["file"]
    return "PROT" if "_PROT_" in f else "YES90" if "YES90" in f else "NO90" if "NO90" in f else "OTHER"


def forward(root, slate="2026-12-27"):
    T = tickets_for(slate)
    rows = []
    for t in T:
        legs = t["legs"]
        A = math.prod(l["side_ask"] for l in legs)
        P = t["fill_price"]
        t0 = m.epoch(t["ts_pt"])
        starts = [m.epoch(l["start_utc"]) for l in legs if l.get("start_utc")]
        games = defaultdict(int)
        for l in legs:
            games[l["ticker"].split("-")[1]] += 1
        rows.append({"id": t["file"][11:-5], "fam": family(t), "ts": t["ts_pt"], "A": A, "P": P,
                     "u": -math.log(A), "q": -math.log(P), "r": m.region(1 / A), "n": len(legs),
                     "n_yes": sum(l["side"] == "yes" for l in legs), "n_games": len(games),
                     "max_pg": max(games.values()),
                     "pregame_all": bool(starts) and len(starts) == len(legs) and min(starts) > t0,
                     "mins_first": (min(starts) - t0) / 60 if starts else None,
                     "gap": P - A, "stake": t["stake"], "contracts": t["contracts"], "fee": t["fee"]})
    for i, x in enumerate(rows):
        E = rows[:i]
        Er = [e for e in E if e["r"] == x["r"]]
        heavy = x["n_yes"] / x["n"] >= 0.5
        Ef = [e for e in E if (e["n_yes"] / e["n"] >= 0.5) == heavy]
        q = {}
        q["product"] = -math.log(m.price_product(x["A"]))
        q["curve"] = -math.log(m.price_curve(x["A"]))
        q["floor"] = -math.log(m.price_floor(x["A"]))
        q["curve_anchor"] = q["curve"] + m.day_anchor([e["q"] - e["pred"]["curve"] for e in Er])
        q["floor_anchor_log"] = q["floor"] + m.day_anchor([e["q"] - e["pred"]["floor"] for e in Er])
        # exploratory (chosen after seeing 2026-12-27): additive dollar anchors
        q["x_floor_day_pooled"] = -math.log(m.price_floor(x["A"], m.floor_anchor([e["gap"] for e in E])))
        q["x_floor_day_side"] = -math.log(m.price_floor(x["A"], m.floor_anchor([e["gap"] for e in Ef])))
        q["x_side_switch"] = q["floor"] if heavy else q["product"]
        x["pred"] = q
        x["err"] = {k: x["q"] - v for k, v in q.items()}
        x["yes_heavy"] = heavy
    keys = list(rows[0]["pred"].keys())

    def agg(sel):
        if not sel:
            return None
        return {"n": len(sel), **{k: {"mae": round(sum(abs(x["err"][k]) for x in sel) / len(sel), 3),
                                      "bias": round(sum(x["err"][k] for x in sel) / len(sel), 3)} for k in keys}}

    res = {"slate": slate, "n": len(rows), "all_pregame": all(x["pregame_all"] for x in rows),
           "by_family": {f: agg([x for x in rows if x["fam"] == f]) for f in sorted({x["fam"] for x in rows})},
           "by_region": {r: agg([x for x in rows if x["r"] == r]) for r in sorted({x["r"] for x in rows})},
           "yes_heavy": agg([x for x in rows if x["yes_heavy"]]), "no_heavy": agg([x for x in rows if not x["yes_heavy"]]),
           "all": agg(rows),
           "gap_usd": {f: {"median": m.median([x["gap"] for x in rows if x["fam"] == f]),
                           "min": min(x["gap"] for x in rows if x["fam"] == f),
                           "max": max(x["gap"] for x in rows if x["fam"] == f)} for f in sorted({x["fam"] for x in rows})},
           "tickets": [{"id": x["id"], "fam": x["fam"], "hms": x["ts"][11:19], "n": x["n"], "n_yes": x["n_yes"],
                        "games": x["n_games"], "max_pg": x["max_pg"], "mins_first": round(x["mins_first"]),
                        "posted": round(1 / x["A"], 1), "r": x["r"], "fill_gross": round(1 / x["P"], 1),
                        "allin": round(x["contracts"] / x["stake"], 1), "gap_usd": round(x["gap"], 5),
                        "pred_gross": {k: round(math.exp(v), 1) for k, v in x["pred"].items()},
                        "err": {k: round(v, 3) for k, v in x["err"].items()}} for x in rows]}
    # legs that bought nothing: tickets filled at the same price as a shorter sibling
    out_json("res_forward_%s.json" % slate, res)
    print(json.dumps({k: res[k] for k in ("n", "all_pregame", "by_family", "by_region", "yes_heavy", "no_heavy", "all", "gap_usd")}))
    for t in res["tickets"]:
        print(json.dumps({k: t[k] for k in ("id", "posted", "r", "fill_gross", "gap_usd", "pred_gross", "err")}))


# ------------------------------------------------------------------ historical side-family check (<= 2026-12-26)
def hist_side(root):
    obs = m.read_jsonl(os.path.join(REPORTS, "CLA-079_scripts", "obs.jsonl"))
    R = []
    for o in obs:
        if not (o.get("all_core") and o.get("A") and o.get("P") and o.get("day") and o.get("src") == "fill"):
            continue
        if o.get("in_game") or not o.get("n") or o.get("n_yes") is None or o["A"] >= 0.02:
            continue
        R.append({"day": o["day"], "A": o["A"], "P": o["P"], "gap": o["P"] - o["A"], "ys": o["n_yes"] / o["n"],
                  "n": o["n"], "mpg": o.get("max_per_game"), "lr": math.log(o["P"] / o["A"])})
    D = sorted({x["day"] for x in R})

    def bucket(A):
        p = 1 / A
        return "50-300x" if p < 300 else "300-3000x" if p < 3000 else "3000x+"

    desc = {}
    for fam, sel in (("yes_heavy", lambda x: x["ys"] >= 0.5), ("no_heavy", lambda x: x["ys"] < 0.5)):
        for b in ("50-300x", "300-3000x", "3000x+"):
            rows = [x for x in R if sel(x) and bucket(x["A"]) == b]
            if rows:
                desc[fam + "|" + b] = {"n": len(rows), "days": len({x["day"] for x in rows}),
                                       "median_gap_usd": round(m.median([x["gap"] for x in rows]), 5),
                                       "median_ln_rho": round(m.median([x["lr"] for x in rows]), 3)}
    test = []
    for d in D[5:]:
        tr = [x for x in R if x["day"] < d]
        if len(tr) < 8:
            continue
        f_pool = m.median([x["gap"] for x in tr])
        for x in [x for x in R if x["day"] == d]:
            heavy = x["ys"] >= 0.5
            fam = [e["gap"] for e in tr if (e["ys"] >= 0.5) == heavy]
            f_fam = m.median(fam) if len(fam) >= 5 else f_pool
            q = -math.log(x["P"])
            test.append({"day": d, "heavy": heavy,
                         "e_pool": abs(q + math.log(x["A"] + max(f_pool, 0))),
                         "e_fam": abs(q + math.log(x["A"] + max(f_fam, 0))),
                         "e_prod": abs(q + math.log(x["A"]))})

    def agg(rows):
        return None if not rows else {"n": len(rows), "days": len({x["day"] for x in rows}),
                                      "mae_product": round(sum(x["e_prod"] for x in rows) / len(rows), 3),
                                      "mae_floor_pooled": round(sum(x["e_pool"] for x in rows) / len(rows), 3),
                                      "mae_floor_by_side": round(sum(x["e_fam"] for x in rows) / len(rows), 3)}

    per_day = {}
    for d in sorted({x["day"] for x in test}):
        rows = [x for x in test if x["day"] == d]
        per_day[d] = round(sum(x["e_pool"] - x["e_fam"] for x in rows) / len(rows), 4)
    diffs = list(per_day.values())
    mean = sum(diffs) / len(diffs)
    sd = math.sqrt(sum((x - mean) ** 2 for x in diffs) / (len(diffs) - 1)) if len(diffs) > 1 else None
    res = {"fills_pregame_posted_50x_plus": len(R), "days": len(D), "describe": desc,
           "walk_forward": {"all": agg(test), "yes_heavy": agg([x for x in test if x["heavy"]]),
                            "no_heavy": agg([x for x in test if not x["heavy"]])},
           "day_mean_gain_by_side": round(mean, 4), "day_t": None if not sd else round(mean / (sd / math.sqrt(len(diffs))), 2),
           "test_days": len(diffs)}
    out_json("res_hist_side_family.json", res)
    print(json.dumps(res))


# ------------------------------------------------------------------ shadow files + sealed forecast for the placed tickets
def shadow(root, slate="2026-12-27"):
    twins = m.build_twin_lookup(m.read_jsonl(os.path.join(HERE, "pool_%s_1200.jsonl" % slate)))
    T = tickets_for(slate)
    leg_rows, ticket_rows, uniq = [], [], {}
    for t in T:
        legs = [m.leg_shadow(m.leg_from_pool(l, t["ts_pt"], twins)) for l in t["legs"]]
        for l in legs:
            uniq.setdefault(l["leg"], l)
        row = m.ticket_shadow({"ticket_id": t["file"][11:-5], "stake_usd": t["requested_stake"], "legs": legs})
        row["actual"] = {"fill_price": t["fill_price"], "contracts": t["contracts"], "stake_usd": t["stake"],
                         "allin_mult": round(t["contracts"] / t["stake"], 2)}
        ticket_rows.append(row)
    leg_rows = list(uniq.values())
    with open(os.path.join(HERE, "shadow_rfq_legs_%s_placed.jsonl" % slate), "w") as fh:
        for l in leg_rows:
            fh.write(json.dumps(l) + "\n")
    with open(os.path.join(HERE, "shadow_rfq_tickets_%s_placed.jsonl" % slate), "w") as fh:
        for r in ticket_rows:
            fh.write(json.dumps(r) + "\n")

    def cls_stats(rows):
        n = len(rows)
        tw = [l for l in rows if l["twin_mid"] is not None]
        return {"n": n, "mean_ask": round(sum(l["ask"] for l in rows) / n, 4),
                "mean_mid": round(sum(l["mid"] for l in rows) / n, 4),
                "mean_p_hit": round(sum(l["p_hit"] for l in rows) / n, 4),
                "mean_width": round(sum(l["width"] for l in rows) / n, 4),
                "L1": sum(l["label"] == "L1_INEFF" for l in rows),
                "with_twin": len(tw),
                "mean_prot_premium": None if not tw else round(sum(l["prot_premium"] for l in tw) / len(tw), 4),
                "expected_hits_ask": round(sum(l["ask"] for l in rows), 2),
                "expected_hits_mid": round(sum(l["mid"] for l in rows), 2),
                "expected_hits_p_hit": round(sum(l["p_hit"] for l in rows), 2)}

    by_cls = defaultdict(list)
    for l in leg_rows:
        by_cls[l["leg_class"]].append(l)
    tw = [l for l in leg_rows if l["twin_mid"] is not None]
    flags = defaultdict(int)
    for l in leg_rows:
        for f in l["flags"]:
            flags[f] += 1
    actions = defaultdict(int)
    for l in leg_rows:
        actions[l["kalshi_action"]] += 1
    sealed = {"schema": "cla301.sealed_forecast.v1", "slate": slate, "written": "2026-12-27 afternoon PT",
              "inputs": "placement-time receipt quotes and the 12:00 PT tracker slot only; no result opened",
              "scoring": "per unique leg: outcome 1/0; compare hit rate and Brier of ask, mid and p_hit by leg_class; "
                         "per ticket: wins against sum of p_survive under each probability",
              "unique_legs": len(leg_rows), "by_class": {k: cls_stats(v) for k, v in sorted(by_cls.items())},
              "all": cls_stats(leg_rows),
              "tickets": [{"id": r["ticket_id"], "n_legs": r["n_legs"], "p_survive_ask": r["p_survive_at_ask"],
                           "p_survive_mid": r["p_survive_at_mid"], "p_survive_p_hit": r["p_survive"],
                           "exp_misses_p_hit": r["exp_misses"]} for r in ticket_rows],
              "expected_wins": {"ask": round(sum(r["p_survive_at_ask"] for r in ticket_rows), 4),
                                "mid": round(sum(r["p_survive_at_mid"] for r in ticket_rows), 4),
                                "p_hit": round(sum(r["p_survive"] for r in ticket_rows), 4)},
              "legs": [{"leg": l["leg"], "cls": l["leg_class"], "ask": l["ask"], "mid": l["mid"], "p_hit": l["p_hit"],
                        "src": l["p_hit_src"]} for l in sorted(leg_rows, key=lambda l: l["leg"])]}
    out_json("sealed_forecast_%s.json" % slate, sealed)
    prem = sorted(l["prot_premium"] for l in tw)
    res = {"tickets": len(ticket_rows), "unique_legs": len(leg_rows), "leg_keys": len(leg_rows[0]),
           "ticket_keys": len(ticket_rows[0]), "flags": dict(flags), "actions": dict(actions),
           "by_class": sealed["by_class"], "all": sealed["all"], "expected_wins": sealed["expected_wins"],
           "twin": {"n": len(tw), "median_premium": m.median(prem) if prem else None,
                    "share_prot_mid_above_twin": None if not prem else round(sum(x > 0 for x in prem) / len(prem), 3),
                    "p10": prem[len(prem) // 10] if prem else None, "p90": prem[(len(prem) * 9) // 10] if prem else None},
           "verdicts": {v: sum(r["audit_verdict"] == v for r in ticket_rows) for v in ("PASS", "REVIEW", "FAIL")},
           "ticket_flags": {f: sum(f in r["flags"] for r in ticket_rows) for f in sorted({f for r in ticket_rows for f in r["flags"]})},
           "tickets_table": [{"id": r["ticket_id"], "n": r["n_legs"], "units": r["n_units"], "dup_units": len(r["same_units"]),
                              "posted": r["posted_mult"], "credit": r["floor_credit"],
                              "pred_floor": r["price_models"]["floor"]["gross_mult"],
                              "pred_curve": r["price_models"]["curve"]["gross_mult"],
                              "actual_gross": round(1 / r["actual"]["fill_price"], 1),
                              "p_surv": r["p_survive"], "p_surv_ask": r["p_survive_at_ask"], "exp_miss": r["exp_misses"],
                              "verdict": r["audit_verdict"]} for r in ticket_rows]}
    out_json("res_shadow_%s.json" % slate, res)
    print(json.dumps(res))


# ------------------------------------------------------------------ Dec 26 placed legs: ask against mid (results <= Dec 26)
def d26_legs(root):
    y = {}
    for r in m.read_jsonl(os.path.join(REPORTS, "CLA-175_scripts", "tl.jsonl")):
        if r.get("d") == "2026-12-26" and r.get("y") in (0, 1):
            y[(r["m"], r["s"])] = r["y"]
    T = [t for t in tickets_for("2026-12-26") if all(l.get("side_bid") is not None for l in t["legs"])]
    uniq = {}
    for t in T:
        late = "LATE" in t["file"]
        for l in t["legs"]:
            if "26DEC26" not in l["ticker"]:
                continue
            k = (l["ticker"], l["side"])
            if k not in uniq:
                uniq[k] = dict(l, late=late, first_ts=t["ts_pt"])
    rows = []
    for k, l in uniq.items():
        if k not in y or not l["side_bid"]:
            continue
        a, b = l["side_ask"], l["side_bid"]
        mid = (a + b) / 2
        w = a - b
        kap = math.log(a) / math.log(mid) if 0 < mid < 1 and a < 1 else None
        rows.append({"g": l["ticker"].split("-")[1], "a": a, "mid": mid, "y": y[k], "late": l["late"],
                     "tight": b >= m.EMPTY_BID and w <= m.WIDE and (kap is None or kap >= m.KAPPA_MIN),
                     "prot": m.is_prot_ticker(l["ticker"]), "side": l["side"]})

    def stats(sel):
        n = len(sel)
        if n == 0:
            return None
        hit = sum(x["y"] for x in sel) / n
        byg = defaultdict(list)
        for x in sel:
            byg[x["g"]].append(x)
        G = len(byg)

        def cse(fn):
            tot = [sum(fn(x) for x in v) for v in byg.values()]
            return round(math.sqrt(G / max(G - 1, 1) * sum(v * v for v in tot)) / n * 100, 1)

        ma, mm = sum(x["a"] for x in sel) / n, sum(x["mid"] for x in sel) / n
        return {"n": n, "games": G, "ask": round(ma * 100, 1), "mid": round(mm * 100, 1), "hit": round(hit * 100, 1),
                "hit_minus_ask_pp": round((hit - ma) * 100, 1), "se_ask": cse(lambda x: x["y"] - x["a"]),
                "hit_minus_mid_pp": round((hit - mm) * 100, 1), "se_mid": cse(lambda x: x["y"] - x["mid"]),
                "brier_ask": round(sum((x["y"] - x["a"]) ** 2 for x in sel) / n, 4),
                "brier_mid": round(sum((x["y"] - x["mid"]) ** 2 for x in sel) / n, 4)}

    early = [x for x in rows if not x["late"]]
    res = {"tickets_with_bids": len(T), "unique_legs": len(uniq), "graded": len(rows),
           "daytime_all": stats(early), "daytime_tight": stats([x for x in early if x["tight"]]),
           "daytime_wide": stats([x for x in early if not x["tight"]]),
           "daytime_ask90": stats([x for x in early if x["a"] >= 0.90]),
           "daytime_no": stats([x for x in early if x["side"] == "no"]),
           "daytime_yes": stats([x for x in early if x["side"] == "yes"]),
           "late_in_play": stats([x for x in rows if x["late"]])}
    out_json("res_d26_placed_legs.json", res)
    print(json.dumps(res))


if __name__ == "__main__":
    root, step = sys.argv[1], sys.argv[2]
    {"parity_a": parity_a, "parity_b": parity_b, "forward": forward, "hist_side": hist_side,
     "shadow": shadow, "d26_legs": d26_legs}[step](root)
