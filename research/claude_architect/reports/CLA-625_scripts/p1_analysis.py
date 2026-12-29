#!/usr/bin/env python3
"""CLA-625 P1-P9: bench-depth / minutes-stability x steam, news and in-game state.

Reads CLA-625_scripts/j625.jsonl (built by p0_build.py) and CLA-033 pq_2026_27.jsonl (points history).
Writes one JSON per pass into CLA-625_scripts/ and prints a compact summary. Research only.
Every look is counted in LOOKS for the multiple-testing ledger.
"""
import json, math, collections, sys

R = "/workspace/master-betting/research/claude_architect/reports"
D = R + "/CLA-625_scripts"
LOOKS = collections.Counter()


def jl(p):
    with open(p) as f:
        return [json.loads(x) for x in f if x.strip()]


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def cse(rows, f):
    """mean and game-clustered SE of f over rows"""
    if not rows:
        return None, None
    vals = [f(r) for r in rows]
    m = sum(vals) / len(vals)
    g = collections.defaultdict(float)
    for r, v in zip(rows, vals):
        g[r["g"]] += v - m
    n = len(rows)
    k = len(g)
    se = math.sqrt(sum(x * x for x in g.values()) * (k / (k - 1) if k > 1 else 1)) / n
    return m, se


def cell(rows, price="ml", tag=None, fam="misc"):
    if tag is not None:
        LOOKS[fam] += 1
    if not rows:
        return {"n": 0}
    m, se = cse(rows, lambda r: r["y"] - r[price])
    return {"n": len(rows), "gm": len({r["g"] for r in rows}), "hit": round(100 * sum(r["y"] for r in rows) / len(rows), 1),
            "p": round(100 * sum(r[price] for r in rows) / len(rows), 1), "res": round(100 * m, 1),
            "se": round(100 * se, 1) if se is not None else None,
            "z": round(m / se, 2) if se else None,
            "brier": round(sum((r["y"] - r[price]) ** 2 for r in rows) / len(rows), 5)}


def main():
    J = jl(D + "/j625.jsonl")
    for r in J:
        r["y"] = r["hit"] if r["src"] == "panel" else (1 if r.get("res") == "hit" else (0 if r.get("res") in ("miss", "lose", "loss") else None))
    # tracked panel filter (CLA-161 common filter) + quote join
    P = [r for r in J if r["src"] == "panel" and r.get("b") and (r.get("pn") or 0) >= 5 and r.get("bid") is not None
         and (r["ask"] - r["bid"]) < 0.05 and r.get("y") is not None and r.get("tip") is not None]
    for r in P:
        r["VS"] = (r.get("psr") or 0) >= 0.5 and r.get("pmsd") is not None and r["pmsd"] >= 6.0
        r["ST"] = (r.get("psr") or 0) >= 0.5
        r["DR"] = r["b"].get("n10m") is not None and r["b"]["n10m"] >= 9.6
        r["STAR"] = (r.get("pmm") or 0) >= 30
        r["mv"] = (r["ml"] - r["me"]) if r.get("me") is not None else None
    out = {}

    # ---- P0 baseline + join check
    eq = sum(1 for r in P if abs(r["ask"] - r["al"]) < 1e-9)
    mins = [r for r in J if r.get("recmin") is not None and r.get("rmin") is not None]
    seen = {}
    for r in mins:
        seen[(r["g"], r["id"])] = (r["recmin"], r["rmin"])
    diffs = [abs(a - b) for a, b in seen.values() if b > 0]
    within2 = sum(1 for x in diffs if x <= 2) / max(1, len(diffs))
    out["P0"] = {"panel_legs": len(P), "ask_eq_last_tracker_ask": eq, "dates": [min(r["sd"] for r in P), max(r["sd"] for r in P)],
                 "games": len({r["g"] for r in P}),
                 "minutes_recon_playergames": len(diffs), "minutes_recon_within2": round(within2, 3),
                 "minutes_recon_mae": round(sum(diffs) / max(1, len(diffs)), 2),
                 "VS_NO_80": cell([r for r in P if r["VS"] and r["side"] == "no" and r["ask"] >= 0.80], "ml", 1, "P0"),
                 "nonVS_NO_80": cell([r for r in P if not r["VS"] and r["side"] == "no" and r["ask"] >= 0.80], "ml", 1, "P0"),
                 "VS_NO_80_vs_ask": cell([r for r in P if r["VS"] and r["side"] == "no" and r["ask"] >= 0.80], "al", 1, "P0"),
                 "DR_YES_90": cell([r for r in P if r["DR"] and r["side"] == "yes" and r["ask"] >= 0.90], "ml", 1, "P0"),
                 "nonDR_YES_90": cell([r for r in P if not r["DR"] and r["side"] == "yes" and r["ask"] >= 0.90], "ml", 1, "P0")}

    # ---- P1 Kalshi steam (first T-6h quote -> last pre-tip quote) x flag
    def mvb(r):
        if r["mv"] is None:
            return None
        return "dn2" if r["mv"] <= -0.02 else ("up2" if r["mv"] >= 0.02 else "flat")
    p1 = {}
    for side in ("yes", "no"):
        for fl in ("VS", "DR", "STAR"):
            for v in (True, False):
                for b in ("dn2", "flat", "up2"):
                    rows = [r for r in P if r["side"] == side and r[fl] == v and mvb(r) == b and r["ml"] >= 0.70]
                    c = cell(rows, "ml", 1, "P1")
                    if rows:
                        c["res_vs_early"] = round(100 * sum(r["y"] - r["me"] for r in rows) / len(rows), 1)
                    p1[f"{side}|{fl}={v}|{b}"] = c
    out["P1"] = p1

    # projected-minutes change in the tracker (minutes news the tracker itself saw)
    p1b = {}
    for side in ("yes", "no"):
        for b, lo, hi in (("pmn_dn2", -99, -2), ("pmn_flat", -2, 2), ("pmn_up2", 2, 99)):
            rows = [r for r in P if r["side"] == side and r.get("pmn_e") is not None and r.get("pmn_l") is not None
                    and lo <= (r["pmn_l"] - r["pmn_e"]) < hi and r["ml"] >= 0.70]
            c = cell(rows, "ml", 1, "P1b")
            if rows:
                c["mid_move_c"] = round(100 * sum(r["ml"] - r["me"] for r in rows if r.get("me") is not None) / len(rows), 1)
                c["real_min_minus_pmn_l"] = round(sum((r.get("rmin") or 0) - r["pmn_l"] for r in rows) / len(rows), 2)
            p1b[f"{side}|{b}"] = c
    out["P1b"] = p1b

    # ---- P2 DraftKings spread level and move x flag (blowout minutes risk)
    p2 = {}
    for side in ("yes", "no"):
        for fl in ("VS", "STAR", "DR"):
            for nm, fn in (("abs_sp_ge10", lambda r: abs(r["tsp"]) >= 10), ("abs_sp_lt5", lambda r: abs(r["tsp"]) < 5),
                           ("sp_move_ge1.5", lambda r: abs(r["tsp"] - r["tspo"]) >= 1.5), ("tot_move_ge2", lambda r: abs(r["tc"] - r["to"]) >= 2)):
                rows = [r for r in P if r["side"] == side and r[fl] and r.get("tsp") is not None and r["ml"] >= 0.80 and fn(r)]
                p2[f"{side}|{fl}|{nm}"] = cell(rows, "ml", 1, "P2")
    # minutes mechanism: realised minutes minus window mean by abs close spread x role
    mech = {}
    pg = {}
    for r in P:
        if r.get("tsp") is not None and r.get("rmin") is not None and r.get("pmm") is not None:
            pg[(r["g"], r["id"])] = r
    for role, fn in (("VS", lambda r: r["VS"]), ("stable_starter", lambda r: r["ST"] and not r["VS"]), ("bench", lambda r: not r["ST"])):
        for nm, lo, hi in (("sp0_5", 0, 5), ("sp5_10", 5, 10), ("sp10p", 10, 99)):
            rows = [r for r in pg.values() if fn(r) and lo <= abs(r["tsp"]) < hi and r["rmin"] > 0]
            if rows:
                d = [r["rmin"] - r["pmm"] for r in rows]
                m = sum(d) / len(d)
                sd = math.sqrt(sum((x - m) ** 2 for x in d) / max(1, len(d) - 1))
                short8 = sum(1 for r in rows if r["rmin"] <= r["pmm"] - 8) / len(rows)
                mech[f"{role}|{nm}"] = {"n": len(rows), "dmin": round(m, 2), "sd": round(sd, 2), "short8": round(100 * short8, 1)}
    out["P2"] = p2
    out["P2_mech"] = mech

    # ---- P3 injury news x depth: minutes mechanism (player-game), then price
    def vmb(r):
        v = r.get("vm") or 0
        return "v0" if v == 0 else ("v20_40" if v < 40 else ("v40_60" if v < 60 else "v60p"))
    n10 = sorted(r["b"]["n10m"] for r in P if r["b"].get("n10m") is not None)
    t1, t2 = n10[len(n10) // 3], n10[2 * len(n10) // 3]
    for r in P:
        x = r["b"].get("n10m")
        r["depth"] = None if x is None else ("shallow" if x < t1 else ("mid" if x < t2 else "deep"))
    mech3 = {}
    pg3 = {}
    for r in P:
        if r.get("rmin") is not None and r.get("pmm") is not None and r["rmin"] > 0:
            pg3[(r["g"], r["id"])] = r
    for role, fn in (("starter", lambda r: r["ST"]), ("bench", lambda r: not r["ST"])):
        for dp in ("shallow", "mid", "deep"):
            for vb in ("v0", "v20_40", "v40_60", "v60p"):
                rows = [r for r in pg3.values() if fn(r) and r["depth"] == dp and vmb(r) == vb]
                if len(rows) >= 10:
                    d = [r["rmin"] - r["pmm"] for r in rows]
                    m = sum(d) / len(d)
                    sd = math.sqrt(sum((x - m) ** 2 for x in d) / max(1, len(d) - 1))
                    mech3[f"{role}|{dp}|{vb}"] = {"n": len(rows), "dmin": round(m, 2), "se": round(sd / math.sqrt(len(rows)), 2)}
                    LOOKS["P3_mech"] += 1
    out["P3_mech"] = {"depth_cuts_n10m": [t1, t2], "cells": mech3}
    p3 = {}
    for side in ("yes", "no"):
        for role, fn in (("starter", lambda r: r["ST"]), ("bench", lambda r: not r["ST"])):
            for dp in ("shallow", "mid", "deep"):
                for vb in ("v0", "v20_40", "v40p"):
                    rows = [r for r in P if r["side"] == side and fn(r) and r["depth"] == dp and r["ml"] >= 0.80
                            and (vmb(r) == vb or (vb == "v40p" and vmb(r) in ("v40_60", "v60p")))]
                    p3[f"{side}|{role}|{dp}|{vb}"] = cell(rows, "ml", 1, "P3")
    # pooled pre-signed inheritance test: shallow starters with v40p gain minutes -> YES up / NO down
    def sgn(r):
        return 1 if r["side"] == "yes" else -1
    pre = [r for r in P if r["ST"] and r["depth"] == "shallow" and (r.get("vm") or 0) >= 40 and r["ml"] >= 0.70]
    m, se = cse(pre, lambda r: (r["y"] - r["ml"]) * sgn(r))
    LOOKS["P3"] += 1
    p3["presigned_shallow_starter_v40p"] = {"n": len(pre), "gm": len({r["g"] for r in pre}), "signed_res": round(100 * m, 1) if pre else None,
                                           "se": round(100 * se, 1) if pre else None}
    pre2 = [r for r in P if r["ST"] and r["depth"] == "deep" and (r.get("vm") or 0) >= 40 and r["ml"] >= 0.70]
    m, se = cse(pre2, lambda r: (r["y"] - r["ml"]) * sgn(r))
    LOOKS["P3"] += 1
    p3["presigned_deep_starter_v40p"] = {"n": len(pre2), "gm": len({r["g"] for r in pre2}), "signed_res": round(100 * m, 1) if pre2 else None,
                                        "se": round(100 * se, 1) if pre2 else None}
    out["P3"] = p3

    # ---- P4 the volatile-starter NO flag, split by news and steam
    base = [r for r in P if r["side"] == "no" and r["ask"] >= 0.80]
    p4 = {}
    for nm, fn in (("no_teammate_out", lambda r: r["nout"] == 0), ("teammate_out", lambda r: r["nout"] > 0),
                   ("flat_mid", lambda r: mvb(r) == "flat"), ("moved_mid", lambda r: mvb(r) in ("dn2", "up2")),
                   ("out_after_quote", lambda r: r["out_after_q"] > 0),
                   ("own_listed", lambda r: (r.get("inj") or "Not listed") != "Not listed"),
                   ("own_not_listed", lambda r: (r.get("inj") or "Not listed") == "Not listed"),
                   ("abs_sp_ge10", lambda r: r.get("tsp") is not None and abs(r["tsp"]) >= 10),
                   ("abs_sp_lt10", lambda r: r.get("tsp") is not None and abs(r["tsp"]) < 10),
                   ("quote_le60_before_tip", lambda r: r["tl"] <= 60), ("quote_gt120_before_tip", lambda r: r["tl"] > 120)):
        for v in (True, False):
            rows = [r for r in base if r["VS"] == v and fn(r)]
            p4[f"VS={v}|{nm}"] = cell(rows, "ml", 1, "P4")
    # miss decomposition for flagged NO legs: minutes up vs rate
    fl = [r for r in base if r["VS"] and r["y"] == 0 and r.get("rmin") is not None]
    p4["VS_NO_miss_minutes_up6"] = sum(1 for r in fl if r["rmin"] >= r["pmm"] + 6)
    p4["VS_NO_miss_n"] = len(fl)
    fl2 = [r for r in base if not r["VS"] and r["ST"] and r["y"] == 0 and r.get("rmin") is not None]
    p4["stable_starter_NO_miss_minutes_up6_share"] = round(sum(1 for r in fl2 if r["rmin"] >= r["pmm"] + 6) / max(1, len(fl2)), 3)
    p4["VS_NO_miss_minutes_up6_share"] = round(p4["VS_NO_miss_minutes_up6"] / max(1, len(fl)), 3)
    out["P4"] = p4

    # ---- P5 halftime re-price with and without a minutes-pace term (points legs)
    pqs = jl(R + "/CLA-033_scripts/pq_2026_27.jsonl")
    H = collections.defaultdict(list)
    for p in pqs:
        H[p["id"]].append((p["d"], sum(p["pts"])))
    for v in H.values():
        v.sort()
    import datetime as dt

    def ptdate(s):
        t = dt.datetime.strptime(s[:16], "%Y-%m-%dT%H:%M") - dt.timedelta(hours=8)
        return t.strftime("%Y-%m-%d")
    hrows = []
    for r in P:
        if r["mk"] != "player_points" or r.get("h1pts") is None or r.get("h1min") is None or r.get("h1mar") is None:
            continue
        hist = [x[1] for x in H.get(r["id"], []) if ptdate(x[0]) < r["sd"]][-10:]
        if len(hist) < 5:
            continue
        mu = sum(hist) / len(hist)
        sd = math.sqrt(sum((x - mu) ** 2 for x in hist) / (len(hist) - 1))
        need = r["thr"] - r["h1pts"]
        if need <= 0:
            continue
        s = max(sd, 0.3 * mu, 2) / math.sqrt(2)
        p_simple = phi((0.5 * mu - need + 0.5) / s)
        # minutes-aware: second-half minutes = window mean minus H1 minutes, clipped [0, 26]; blowout shave
        ppm = mu / max(1.0, r["pmm"])
        m2 = min(26.0, max(0.0, r["pmm"] - r["h1min"]))
        if abs(r["h1mar"]) >= 20 and r["ST"]:
            m2 *= 0.8
        mu2 = ppm * m2
        s2 = max(sd, 0.3 * mu, 2) * math.sqrt(max(m2, 1.0) / max(r["pmm"], 1.0))
        p_min = phi((mu2 - need + 0.5) / s2)
        yes = r["side"] == "yes"
        hrows.append({"g": r["g"], "sd": r["sd"], "y": r["y"], "side": r["side"], "VS": r["VS"], "DR": r["DR"], "ST": r["ST"],
                      "ps": p_simple if yes else 1 - p_simple, "pm": p_min if yes else 1 - p_min,
                      "h1dev": r["h1min"] - r["pmm"] / 2, "h1mar": r["h1mar"], "ml": r["ml"]})
    p5 = {"n": len(hrows)}
    for side in ("yes", "no"):
        rs = [h for h in hrows if h["side"] == side]
        for arm in ("ps", "pm"):
            for nm, lo, hi in (("90p", 0.9, 1.01), ("80_90", 0.8, 0.9), ("60_80", 0.6, 0.8), ("40_60", 0.4, 0.6)):
                rows = [h for h in rs if lo <= h[arm] < hi]
                p5[f"{side}|{arm}|{nm}"] = cell(rows, arm, 1, "P5")
        for nm, fn in (("h1dev_le-4", lambda h: h["h1dev"] <= -4), ("h1dev_ge4", lambda h: h["h1dev"] >= 4),
                       ("blowout20", lambda h: abs(h["h1mar"]) >= 20), ("VS", lambda h: h["VS"]), ("DR", lambda h: h["DR"])):
            rows = [h for h in rs if fn(h) and h["ps"] >= 0.8]
            p5[f"{side}|simple80p|{nm}"] = cell(rows, "ps", 1, "P5")
            p5[f"{side}|minutes80p|{nm}"] = cell(rows, "pm", 1, "P5")
        # overall Brier both arms on all re-priced legs, with game-clustered paired t
        g = collections.defaultdict(float)
        for h in rs:
            g[h["g"]] += (h["y"] - h["ps"]) ** 2 - (h["y"] - h["pm"]) ** 2
        vals = list(g.values())
        if len(vals) > 2:
            mg = sum(vals) / len(vals)
            sdg = math.sqrt(sum((x - mg) ** 2 for x in vals) / (len(vals) - 1))
            p5[f"{side}|brier_simple"] = round(sum((h["y"] - h["ps"]) ** 2 for h in rs) / len(rs), 5)
            p5[f"{side}|brier_minutes"] = round(sum((h["y"] - h["pm"]) ** 2 for h in rs) / len(rs), 5)
            p5[f"{side}|gain_t_minutes_over_simple"] = round(mg / (sdg / math.sqrt(len(vals))), 2)
            LOOKS["P5"] += 1
    out["P5"] = p5
    with open(D + "/p5_rows.jsonl", "w") as f:
        for h in hrows:
            f.write(json.dumps(h) + "\n")

    # ---- P6 walk-forward on pre-registered arms: train <= Dec 14, test Dec 15-25
    def wf(name, flagfn, signfn, rows_all):
        tr = [r for r in rows_all if r["sd"] <= "2026-12-14" and flagfn(r)]
        te = [r for r in rows_all if r["sd"] > "2026-12-14"]
        if not tr:
            return {"arm": name, "ntr": 0}
        raw = sum((r["y"] - r["ml"]) * signfn(r) for r in tr) / len(tr)
        sh = raw * len(tr) / (len(tr) + 100)
        g = collections.defaultdict(float)
        nf = 0
        for r in te:
            p2 = r["ml"]
            if flagfn(r):
                nf += 1
                p2 = min(0.995, max(0.005, r["ml"] + sh * signfn(r)))
            g[r["g"]] += (r["y"] - r["ml"]) ** 2 - (r["y"] - p2) ** 2
        vals = list(g.values())
        mg = sum(vals) / len(vals)
        sdg = math.sqrt(sum((x - mg) ** 2 for x in vals) / (len(vals) - 1))
        LOOKS["P6"] += 1
        return {"arm": name, "ntr": len(tr), "raw_pp": round(100 * raw, 1), "shift_pp": round(100 * sh, 1), "nte_flag": nf,
                "gte_flag": len({r["g"] for r in te if flagfn(r)}), "t": round(mg / (sdg / math.sqrt(len(vals))), 2) if sdg > 0 else None}
    p6 = []
    no80 = [r for r in P if r["side"] == "no" and r["ask"] >= 0.80]
    p6.append(wf("VS_NO_80_all", lambda r: r["VS"], lambda r: 1, no80))
    p6.append(wf("VS_NO_80_no_teammate_out", lambda r: r["VS"] and r["nout"] == 0, lambda r: 1, no80))
    p6.append(wf("VS_NO_80_flat_mid", lambda r: r["VS"] and mvb(r) == "flat", lambda r: 1, no80))
    yes90 = [r for r in P if r["side"] == "yes" and r["ask"] >= 0.90]
    p6.append(wf("DR_YES_90", lambda r: r["DR"], lambda r: 1, yes90))
    all70 = [r for r in P if r["ml"] >= 0.70]
    p6.append(wf("shallow_starter_v40p_inherit", lambda r: r["ST"] and r["depth"] == "shallow" and (r.get("vm") or 0) >= 40,
                 lambda r: 1 if r["side"] == "yes" else -1, all70))
    out["P6"] = p6

    # ---- P7 *PROT legs (src prot) with the flags
    PR = [r for r in J if r["src"] == "prot" and r.get("y") is not None and r.get("b")]
    for r in PR:
        r["ml"] = r["ask"]
        r["VS"] = (r.get("psr") or 0) >= 0.5 and r.get("pmsd") is not None and r["pmsd"] >= 6.0
        r["DR"] = r["b"].get("n10m") is not None and r["b"]["n10m"] >= 9.6
    out["P7"] = {"prot_all": cell(PR, "ml", 1, "P7"),
                 "prot_VS": cell([r for r in PR if r["VS"]], "ml", 1, "P7"),
                 "prot_DR": cell([r for r in PR if r["DR"]], "ml", 1, "P7"),
                 "prot_teammate_out": cell([r for r in PR if r["nout"] > 0], "ml", 1, "P7"),
                 "prot_dates": sorted({r["sd"] for r in PR})}

    out["LOOKS"] = dict(LOOKS)
    out["LOOKS_total"] = sum(LOOKS.values())
    for k, v in out.items():
        with open(D + f"/{k.lower()}.json", "w") as f:
            json.dump(v, f, indent=1)
    json.dump(out, sys.stdout, indent=None)


if __name__ == "__main__":
    main()
