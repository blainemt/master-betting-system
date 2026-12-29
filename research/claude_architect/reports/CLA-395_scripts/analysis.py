#!/usr/bin/env python3
"""CLA-395: follow-through on CLA-359 (leg-selection rules by series, Dec 26 tight liquidity).

Reads only JSONL extracts already on disk (no database). Every input row is dated before
2026-12-27; the script asserts this so the Dec 27+ holdout stays sealed.

Inputs
  CLA-359_scripts/placed_legs_d26.jsonl   settled placed contract x side (to Dec 26)
  CLA-361_scripts/tickets.jsonl           162 fully priced, graded tickets (Nov 30 - Dec 26)
  CLA-088_scripts/legs_u.jsonl            graded Dabble legs (Oct 21 - Dec 25)
Output
  CLA-395_scripts/results.json            every number quoted in the report
Run
  python3 -I research/claude_architect/reports/CLA-395_scripts/analysis.py
"""
import json
import math
import os
import re
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(HERE)
SEAL = "2026-12-27"
CORE = {"nba", "nfl", "nhl", "cfb", "mlb"}          # NCAAB ("cbb") excluded from Kalshi tickets
OUT = {}


def load(p):
    with open(p) as fh:
        return [json.loads(x) for x in fh if x.strip()]


# ---------------------------------------------------------------- helpers
def fam(series):
    if "PROT" in series:
        return "prot"
    if re.search(r"TOTAL|SPREAD|GAME|WINMARGIN", series):
        return "line"
    return "prop"


def line_kind(series):
    if "TEAMTOTAL" in series:
        return "TT"
    if "TOTAL" in series:
        return "TOT"
    if "SPREAD" in series or "WINMARGIN" in series:
        return "SPR"
    if series.endswith("GAME"):
        return "ML"
    return None


def is_period(series):
    return bool(re.search(r"1H|1Q|2H|1P", series))


def player_code(ticker):
    parts = ticker.split("-")
    return parts[2] if len(parts) >= 3 else None


def stats(rows, pkey="ask"):
    """Hit, mean price, gap (pts), game- and date-clustered SE (pts), Brier."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    y = sum(r["y"] for r in rows)
    a = sum(r[pkey] for r in rows)
    out = {
        "n": n,
        "games": len({r["gm"] for r in rows}),
        "dates": len({r["date"] for r in rows}),
        "hit": round(100 * y / n, 1),
        "price": round(100 * a / n, 1),
        "gap": round(100 * (y - a) / n, 2),
        "brier": round(sum((r["y"] - r[pkey]) ** 2 for r in rows) / n, 5),
    }
    for ck, name in (("gm", "se_game"), ("date", "se_date")):
        g = defaultdict(float)
        for r in rows:
            g[r[ck]] += r["y"] - r[pkey]
        k = len(g)
        adj = k / (k - 1) if k > 1 else float("nan")
        out[name] = round(100 * math.sqrt(adj * sum(v * v for v in g.values())) / n, 2) if k > 1 else None
    out["z_game"] = round(out["gap"] / out["se_game"], 2) if out.get("se_game") else None
    out["z_date"] = round(out["gap"] / out["se_date"], 2) if out.get("se_date") else None
    # waste w = ln(ask/q)/ln(1/ask) at the pooled level (CLA-374 definition)
    q = y / n
    pa = a / n
    out["waste_w"] = round(math.log(pa / q) / math.log(1 / pa), 3) if 0 < q < 1 else None
    out["kappa_real"] = round(math.log(pa) / math.log(q), 3) if 0 < q < 1 else None
    return out


# ---------------------------------------------------------------- placed legs
P = load(os.path.join(REP, "CLA-359_scripts", "placed_legs_d26.jsonl"))
assert max(r["date"] for r in P) < SEAL, "holdout breach"
legs = []
for r in P:
    if r["ask"] is None or not (0.80 <= r["ask"] <= 0.99) or r["date"] < "2026-11-01":
        continue
    r = dict(r)
    r["fam"] = fam(r["series"])
    r["kind"] = line_kind(r["series"]) if r["fam"] == "line" else None
    r["period"] = is_period(r["series"])
    r["pl"] = player_code(r["t"]) if r["fam"] in ("prot", "prop") else None
    legs.append(r)
OUT["n_legs_80_99_from_nov1"] = len(legs)
core = [r for r in legs if r["sport"] in CORE]
fwd = [r for r in core if r["date"] >= "2026-12-20"]

# A. reproduce CLA-359 section 6 (sport != cbb as in Appendix B; keeps 4 cwbb rows if any)
appb = [r for r in legs if r["sport"] != "cbb" and r["date"] > "2026-12-19"]


def drop_arm(r):
    if r["fam"] == "prot" and r["ask"] < 0.96:
        return "R1"
    if r["fam"] == "line" and r["ask"] < 0.85:
        return "R2"
    return "keep"


OUT["A_reproduce_cla359_s6"] = {"all": stats(appb)}
for k in ("R1", "R2", "keep"):
    OUT["A_reproduce_cla359_s6"][k] = stats([r for r in appb if drop_arm(r) == k])
OUT["A_R1_dec23_26"] = stats([r for r in appb if drop_arm(r) == "R1" and r["date"] >= "2026-12-23"])
OUT["A_keep_dec23_26"] = stats([r for r in appb if drop_arm(r) == "keep" and r["date"] >= "2026-12-23"])

# B. Protected YES by fine price band, Dec 20-26, core sports
prot = [r for r in fwd if r["fam"] == "prot" and r["side"] == "yes"]
bands = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.93), (0.93, 0.95), (0.95, 0.96), (0.96, 0.97),
         (0.97, 0.98), (0.98, 0.995)]
OUT["B_prot_fine_bands"] = {f"{lo:.2f}-{hi:.2f}": stats([r for r in prot if lo <= r["ask"] < hi]) for lo, hi in bands}
OUT["B_prot_96_98"] = stats([r for r in prot if 0.96 <= r["ask"] < 0.98])
OUT["B_prot_98p"] = stats([r for r in prot if r["ask"] >= 0.98])
OUT["B_prot_by_sport_lt96"] = {s: stats([r for r in prot if r["sport"] == s and r["ask"] < 0.96]) for s in ("nba", "nfl")}
OUT["B_prot_by_sport_ge96"] = {s: stats([r for r in prot if r["sport"] == s and r["ask"] >= 0.96]) for s in ("nba", "nfl")}
OUT["B_prot_by_series_lt96"] = {}
for s in sorted({r["series"] for r in prot}):
    sub = [r for r in prot if r["series"] == s and r["ask"] < 0.96]
    if len(sub) >= 15:
        OUT["B_prot_by_series_lt96"][s] = stats(sub)
OUT["B_prot_by_day"] = {}
for d in sorted({r["date"] for r in prot}):
    OUT["B_prot_by_day"][d] = {"lt96": stats([r for r in prot if r["date"] == d and r["ask"] < 0.96]),
                               "ge96": stats([r for r in prot if r["date"] == d and r["ask"] >= 0.96])}

# C. Walk-forward threshold re-discovery for the Protected floor.
# For each test date D, choose t* on Protected YES legs dated < D only:
#   t* = lowest t in GRID such that legs with ask >= t (prior days) have gap >= -1.0 pt and n >= 30.
# If no t qualifies, t* = 0.98. Score dropped (ask < t*) and kept on D.
GRID = [0.85, 0.88, 0.90, 0.92, 0.93, 0.94, 0.95, 0.96, 0.97, 0.98]
allprot = sorted([r for r in core if r["fam"] == "prot" and r["side"] == "yes"], key=lambda r: r["date"])
wf = []
drop_all, keep_all = [], []
for D in sorted({r["date"] for r in allprot if r["date"] >= "2026-12-21"}):
    hist = [r for r in allprot if r["date"] < D]
    tstar = 0.98
    for t in GRID:
        sub = [r for r in hist if r["ask"] >= t]
        if len(sub) >= 30 and 100 * sum(r["y"] - r["ask"] for r in sub) / len(sub) >= -1.0:
            tstar = t
            break
    today = [r for r in allprot if r["date"] == D]
    dr = [r for r in today if r["ask"] < tstar]
    kp = [r for r in today if r["ask"] >= tstar]
    drop_all += dr
    keep_all += kp
    wf.append({"date": D, "n_hist": len(hist), "t_star": tstar, "drop": stats(dr), "keep": stats(kp)})
OUT["C_wf_threshold"] = {"by_day": wf, "drop_pooled": stats(drop_all), "keep_pooled": stats(keep_all),
                         "grid": GRID, "rule": "lowest t with prior-day gap >= -1.0 pt and n >= 30"}

# D. Line legs, core sports, by side x kind x band (all dates from Nov 1) and NO 90+ by sport
lines = [r for r in core if r["fam"] == "line" and not r["period"]]
lb = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.995)]
D_tab = {}
for side in ("no", "yes"):
    for kind in ("TOT", "SPR", "TT", "ML"):
        for lo, hi in lb:
            sub = [r for r in lines if r["side"] == side and r["kind"] == kind and lo <= r["ask"] < hi]
            if len(sub) >= 10:
                D_tab[f"{side}|{kind}|{lo:.2f}-{hi:.2f}"] = stats(sub)
OUT["D_lines"] = D_tab
OUT["D_line_no_tail_by_sport"] = {}
for s in ("nba", "nhl", "nfl", "cfb"):
    sub = [r for r in lines if r["side"] == "no" and r["kind"] in ("TOT", "SPR") and r["ask"] >= 0.90 and r["sport"] == s]
    OUT["D_line_no_tail_by_sport"][s] = stats(sub)
OUT["D_line_no_tail_all"] = stats([r for r in lines if r["side"] == "no" and r["kind"] in ("TOT", "SPR") and r["ask"] >= 0.90])
OUT["D_line_no_8590_all"] = stats([r for r in lines if r["side"] == "no" and r["kind"] in ("TOT", "SPR") and 0.85 <= r["ask"] < 0.90])
OUT["D_line_no_8085_all"] = stats([r for r in lines if r["side"] == "no" and r["kind"] in ("TOT", "SPR") and r["ask"] < 0.85])
OUT["D_total_yes_all"] = stats([r for r in lines if r["side"] == "yes" and r["kind"] == "TOT"])
OUT["D_total_yes_by_band"] = {f"{lo:.2f}-{hi:.2f}": stats([r for r in lines if r["side"] == "yes" and r["kind"] == "TOT" and lo <= r["ask"] < hi]) for lo, hi in lb}

# E. Standard player props by side and band (accuracy evidence for the S2 interpretation question)
props = [r for r in core if r["fam"] == "prop"]
OUT["E_prop_by_side_band"] = {}
for side in ("no", "yes"):
    for lo, hi in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 0.98), (0.98, 0.995)]:
        OUT["E_prop_by_side_band"][f"{side}|{lo:.2f}-{hi:.2f}"] = stats([r for r in props if r["side"] == side and lo <= r["ask"] < hi])
OUT["E_prop_no_train_test"] = {
    "train_le_dec19": stats([r for r in props if r["side"] == "no" and r["date"] < "2026-12-20"]),
    "test_dec20_26": stats([r for r in props if r["side"] == "no" and r["date"] >= "2026-12-20"]),
}
OUT["E_prop_no_by_sport"] = {s: stats([r for r in props if r["side"] == "no" and r["sport"] == s]) for s in ("nba", "nhl", "nfl")}

# F. pcal (builder's calibrated probability) vs ask on the Protected legs that carry it
pc = [dict(r, pmin=min(r["pcal"], r["ask"])) for r in fwd if r["pcal"] is not None and r["fam"] == "prot" and r["side"] == "yes"]
OUT["F_pcal_prot"] = {"ask": stats(pc, "ask"), "pcal": stats(pc, "pcal"), "min_pcal_ask": stats(pc, "pmin")}
pc_lt = [r for r in pc if r["ask"] < 0.96]
OUT["F_pcal_prot_lt96"] = {"ask": stats(pc_lt, "ask"), "pcal": stats(pc_lt, "pcal")}
OUT["F_pcal_gap_bands_prot_lt96"] = {}
for nm, lo, hi in (("pcal_below_ask_2c+", -1, -0.02), ("within_2c", -0.02, 0.02), ("pcal_above_ask_2c+", 0.02, 1)):
    OUT["F_pcal_gap_bands_prot_lt96"][nm] = stats([r for r in pc_lt if lo <= r["pcal"] - r["ask"] < hi])

# G. Same-entity rung-pair test for "switch player" (two Protected YES rungs, same player, same game)
by_ent = defaultdict(list)
for r in prot:
    by_ent[(r["gm"], r["pl"], r["series"])].append(r)
pairs = [(max(v, key=lambda x: x["ask"]), min(v, key=lambda x: x["ask"])) for v in by_ent.values() if len(v) >= 2]
safe = [p[0] for p in pairs]
tight = [p[1] for p in pairs]
both_miss = sum(1 for s, t in pairs if s["y"] == 0 and t["y"] == 0)
OUT["G_prot_same_series_rungs"] = {
    "n_entities_with_2plus_rungs": len(pairs),
    "safest_rung": stats(safe),
    "tightest_rung": stats(tight),
    "tight_miss_given_safe_miss": (sum(1 for s, t in pairs if s["y"] == 0 and t["y"] == 0), sum(1 for s, t in pairs if s["y"] == 0)),
    "tight_miss_given_safe_hit": (sum(1 for s, t in pairs if s["y"] == 1 and t["y"] == 0), sum(1 for s, t in pairs if s["y"] == 1)),
}

# ---------------------------------------------------------------- H. ticket replay
T = load(os.path.join(REP, "CLA-361_scripts", "tickets.jsonl"))
assert max(t["pd"] for t in T) < SEAL


def leg_series(k):
    return k.split("-")[0]


def leg_fail(l):
    """First failing CLA-359 / CLA-395 leg rule for a placed ticket-leg (price rules use the ask; no bid on file)."""
    s = leg_series(l["k"])
    f = fam(s)
    a = l["a"]
    if l["sp"] == "cbb" or s.startswith("KXNCAAMB"):
        return "X1_ncaab"
    if l["sp"] not in CORE:
        return "X2_scope"
    if f == "prop":
        return "S1_std_yes" if l["s"] == "yes" else "S2_player_no"
    if f == "prot":
        if l["s"] != "yes":
            return "P_prot_no"
        if a < 0.96:
            return "R1_prot_lt96"
        return None
    if is_period(s):
        return "B6_period"
    k = line_kind(s)
    if a < 0.85:
        return "R2_line_lt85"
    if l["s"] == "no" and k in ("TOT", "SPR") and a < 0.90:
        return "B1B2_no_8590"
    if l["s"] == "yes" and k == "TOT" and a < 0.96:
        return "B4_total_yes_lt96"
    if l["s"] == "yes" and k == "ML" and a < 0.90:
        return "B5_ml_lt90"
    return None


def entity(l):
    s = leg_series(l["k"])
    f = fam(s)
    tk = l["k"].split(":")[0]
    if f in ("prot", "prop"):
        return ("pl", l["g"], player_code(tk))
    return ("ln", l["g"], line_kind(s), l["s"])


rule_rows = defaultdict(list)
tick_out = []
variants = {"strict": True, "s2_off": False}
for t in T:
    rec = {"tk": t["tk"], "pd": t["pd"], "n": t["n"], "target": t["target"], "won": t["won"], "nm": t["nm"]}
    for vname, s2 in variants.items():
        kept = []
        ents = set()
        per_game = Counter()
        for l in sorted(t["legs"], key=lambda x: -x["a"]):        # safest rung first within entity
            why = leg_fail(l)
            if why == "S2_player_no" and not s2:
                why = None if 0.85 <= l["a"] < 0.98 else "S2off_band"
            if why is None:
                e = entity(l)
                if e in ents:
                    why = "I1I3_entity_dup"
                elif per_game[l["g"]] >= 3:
                    why = "I6_game_cap3"
            if vname == "strict":
                rule_rows[why or "kept"].append({"y": l["y"], "ask": l["a"], "gm": l["g"], "date": t["pd"]})
            if why is None:
                kept.append(l)
                ents.add(entity(l))
                per_game[l["g"]] += 1
        lnM = sum(-math.log(l["a"]) for l in kept)
        rec[vname] = {
            "kept": len(kept),
            "kept_miss": sum(1 for l in kept if l["y"] == 0),
            "kept_exp_miss": round(sum(1 - l["a"] for l in kept), 3),
            "kept_ln_mult": round(lnM, 3),
            "kept_mult": round(math.exp(lnM), 2),
            "games": len({l["g"] for l in kept}),
        }
    tick_out.append(rec)

OUT["H_rule_attribution_strict"] = {k: stats([dict(r, t=None) for r in v]) for k, v in sorted(rule_rows.items())}
for vname in variants:
    ks = [r[vname] for r in tick_out]
    OUT[f"H_tickets_{vname}"] = {
        "tickets": len(ks),
        "mean_legs_before": round(sum(r["n"] for r in tick_out) / len(tick_out), 1),
        "mean_kept": round(sum(k["kept"] for k in ks) / len(ks), 1),
        "share_legs_kept": round(sum(k["kept"] for k in ks) / sum(r["n"] for r in tick_out), 3),
        "kept_zero_miss_tickets": sum(1 for k in ks if k["kept"] > 0 and k["kept_miss"] == 0),
        "kept_le1_miss_tickets": sum(1 for k in ks if k["kept"] > 0 and k["kept_miss"] <= 1),
        "median_kept_mult": sorted(k["kept_mult"] for k in ks)[len(ks) // 2],
        "tickets_kept_mult_ge_100": sum(1 for k in ks if k["kept_mult"] >= 100),
        "tickets_kept_mult_ge_20": sum(1 for k in ks if k["kept_mult"] >= 20),
        "sum_kept_miss": sum(k["kept_miss"] for k in ks),
        "sum_kept_exp_miss": round(sum(k["kept_exp_miss"] for k in ks), 1),
        "mean_original_miss": round(sum(r["nm"] for r in tick_out) / len(tick_out), 2),
    }
# Same comparison restricted to Dec 20-26 placements (Protected era)
late = [r for r in tick_out if r["pd"] >= "2026-12-20"]
OUT["H_tickets_dec20_26"] = {
    "tickets": len(late),
    "orig_mean_legs": round(sum(r["n"] for r in late) / max(len(late), 1), 1),
    "orig_mean_miss": round(sum(r["nm"] for r in late) / max(len(late), 1), 2),
    "strict_mean_kept": round(sum(r["strict"]["kept"] for r in late) / max(len(late), 1), 1),
    "strict_sum_miss_vs_exp": (sum(r["strict"]["kept_miss"] for r in late), round(sum(r["strict"]["kept_exp_miss"] for r in late), 1)),
    "strict_median_mult": sorted(r["strict"]["kept_mult"] for r in late)[len(late) // 2] if late else None,
    "s2off_mean_kept": round(sum(r["s2_off"]["kept"] for r in late) / max(len(late), 1), 1),
    "s2off_sum_miss_vs_exp": (sum(r["s2_off"]["kept_miss"] for r in late), round(sum(r["s2_off"]["kept_exp_miss"] for r in late), 1)),
    "s2off_median_mult": sorted(r["s2_off"]["kept_mult"] for r in late)[len(late) // 2] if late else None,
    "s2off_zero_miss": sum(1 for r in late if r["s2_off"]["kept"] > 0 and r["s2_off"]["kept_miss"] == 0),
    "strict_zero_miss": sum(1 for r in late if r["strict"]["kept"] > 0 and r["strict"]["kept_miss"] == 0),
}
with open(os.path.join(HERE, "ticket_replay.jsonl"), "w") as fh:
    for r in tick_out:
        fh.write(json.dumps(r) + "\n")

# ---------------------------------------------------------------- I. Dabble out-of-sample (Dec 12-25)
DL = load(os.path.join(REP, "CLA-088_scripts", "legs_u.jsonl"))
assert max(r["date"] for r in DL) < SEAL


def dstats(rows):
    n = len(rows)
    if n == 0:
        return {"n": 0}
    y = sum(r["hit"] for r in rows)
    p = sum(r["pf"] for r in rows)
    g = defaultdict(float)
    for r in rows:
        g[r["date"] + r["ev"]] += r["hit"] - r["pf"]
    k = len(g)
    se = 100 * math.sqrt(k / (k - 1) * sum(v * v for v in g.values())) / n if k > 1 else None
    return {"n": n, "events": k, "hit": round(100 * y / n, 1), "p": round(100 * p / n, 1),
            "gap": round(100 * (y - p) / n, 2), "se_event": round(se, 2) if se else None,
            "brier": round(sum((r["hit"] - r["pf"]) ** 2 for r in rows) / n, 4)}


dg = [r for r in DL if r["hit"] is not None and r["pf"] is not None and r["lg"] in ("nba", "nhl")]
pre = [r for r in dg if r["date"] <= "2026-12-11"]
post = [r for r in dg if r["date"] >= "2026-12-12"]
OUT["I_dabble"] = {"pre_all": dstats(pre), "post_all": dstats(post)}
d3 = lambda r: (r["lg"] == "nhl" and r["stat"] == "shots_on_goal" and r["side"] == "less") or (r["lg"] == "nba" and r["stat"] == "threes" and r["side"] == "less")
OUT["I_dabble"]["pre_D3_class"] = dstats([r for r in pre if d3(r)])
OUT["I_dabble"]["post_D3_class"] = dstats([r for r in post if d3(r)])
OUT["I_dabble"]["post_D3_class_pf_ge70"] = dstats([r for r in post if d3(r) and r["pf"] >= 0.70])
OUT["I_dabble"]["post_D3_class_pf_lt70"] = dstats([r for r in post if d3(r) and r["pf"] < 0.70])
OUT["I_dabble"]["post_other"] = dstats([r for r in post if not d3(r)])
OUT["I_dabble"]["post_by_band"] = {f"{lo:.2f}-{hi:.2f}": dstats([r for r in post if lo <= r["pf"] < hi]) for lo, hi in ((0, 0.62), (0.62, 0.70), (0.70, 0.80), (0.80, 1.01))}
OUT["I_dabble"]["pre_by_band"] = {f"{lo:.2f}-{hi:.2f}": dstats([r for r in pre if lo <= r["pf"] < hi]) for lo, hi in ((0, 0.62), (0.62, 0.70), (0.70, 0.80), (0.80, 1.01))}
OUT["I_dabble"]["post_by_cls"] = {}
for key in sorted({(r["lg"], r["stat"], r["side"]) for r in post}):
    sub = [r for r in post if (r["lg"], r["stat"], r["side"]) == key]
    if len(sub) >= 5:
        OUT["I_dabble"]["post_by_cls"]["|".join(key)] = dstats(sub)
# same-player and per-event structure on post-Dec-11 slips (uses legs_u unique legs: structural counts only)
OUT["I_dabble"]["post_slips"] = sorted({r["slip"] for r in post})

with open(os.path.join(HERE, "results.json"), "w") as fh:
    json.dump(OUT, fh, indent=1, sort_keys=False)
print("ok", len(OUT))
