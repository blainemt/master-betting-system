#!/usr/bin/env python3
"""CLA-492 pass 2 (research only): passed-winner supply under today's live rules, Dabble 16-leg
replication without NCAAB, and an audit of the CLA-453 shadow file. Reads JSONL extracts only.
Usage: python3 a2_supply_dabble.py <reports_dir> <out_json>
"""
import json, math, sys, collections

R = sys.argv[1]
OUT = sys.argv[2]
HOLD = "2026-12-26"


def load(p):
    with open(p) as f:
        return [json.loads(x) for x in f if x.strip()]


panel = load(R + "/CLA-264_scripts/panel_cls.jsonl")
assert max(r["d"] for r in panel) <= HOLD
shadow = load(R + "/CLA-453_scripts/shadow_cla453_dec26.jsonl")
assert all(r["slate_date"] <= HOLD for r in shadow)
out = {}


def is_ncaab(r):
    return "NCAAMB" in r["se"] or r.get("sp") in ("ncaab", "cbb")


def kind(r):
    if is_ncaab(r):
        return "NCAAB_(banned_live)"
    if r["sd"] == "no":
        return "PLAYER_NO_(banned_live)"
    return "PLAYER_YES_(PROT_twin_only)"


# ---------------------------------------------------------------- A. passed-winner supply by live-rule kind
tight = [r for r in panel if r["qc"] == "TIGHT"]
A = {}
for lo, hi, name in ((0.90, 0.93, "mid_90_93"), (0.93, 0.95, "mid_93_95"), (0.95, 1.01, "mid_95_plus")):
    for scope in ("dec26", "all"):
        v = [r for r in tight if lo <= r["mid"] < hi and (scope == "all" or r["d"] == HOLD)]
        c = collections.defaultdict(lambda: [0, 0])
        for r in v:
            c[kind(r)][0] += 1
            c[kind(r)][1] += r["y"]
        A[name + "|" + scope] = {k: {"n": n, "hit": h} for k, (n, h) in sorted(c.items())}
out["A_tight_supply_by_kind"] = A


# ---------------------------------------------------------------- B. Kalshi-feasible supply: player YES proxy for PROT twin
def ticket(day_rows, pick, per_game):
    rows = sorted([r for r in day_rows if pick(r)], key=lambda r: (-r["mid"], r["l"]))
    ents, games, chosen = set(), collections.Counter(), []
    for r in rows:
        if r["ent"] in ents or games[r["g"]] >= per_game:
            continue
        ents.add(r["ent"]); games[r["g"]] += 1; chosen.append(r)
    return chosen


days = sorted(set(r["d"] for r in panel))
byday = collections.defaultdict(list)
for r in tight:
    byday[r["d"]].append(r)
B = {}
for name, pick, cap in (
        ("yes_mid95_cap3", lambda r: not is_ncaab(r) and r["sd"] == "yes" and r["mid"] >= 0.95, 3),
        ("yes_mid93_cap3", lambda r: not is_ncaab(r) and r["sd"] == "yes" and r["mid"] >= 0.93, 3),
        ("any_nonNCAAB_mid93_cap3_(CLA-453_basis)", lambda r: not is_ncaab(r) and r["mid"] >= 0.93, 3)):
    rows = []
    for d in days:
        ch = ticket(byday[d], pick, cap)
        if not ch:
            rows.append({"d": d, "legs": 0}); continue
        lnm = sum(-math.log(r["a"]) for r in ch)
        miss = sum(1 - r["y"] for r in ch)
        exp_miss = sum(1 - r["mid"] for r in ch)
        rows.append({"d": d, "legs": len(ch), "mult_ask": round(math.exp(lnm), 2), "misses": miss, "exp_miss_mid": round(exp_miss, 2)})
    live = [x for x in rows if x["legs"]]
    B[name] = {"days": len(days), "days_with_legs": len(live),
               "mean_legs": round(sum(x["legs"] for x in live) / max(1, len(live)), 1),
               "mean_mult": round(sum(x["mult_ask"] for x in live) / max(1, len(live)), 2),
               "max_mult": max((x["mult_ask"] for x in live), default=None),
               "clean_days": sum(1 for x in live if x["misses"] == 0),
               "misses": sum(x["misses"] for x in live), "exp_miss_mid": round(sum(x["exp_miss_mid"] for x in live), 1),
               "dec26": next((x for x in rows if x["d"] == HOLD), None)}
out["B_feasible_supply"] = B

# ---------------------------------------------------------------- C. Dabble 16-leg replication (rank by mid, no NCAAB)
C = {}
for name, pick, cap in (("tight_noNCAAB_cap4", lambda r: not is_ncaab(r), 4),
                        ("tight_noNCAAB_cap2", lambda r: not is_ncaab(r), 2),
                        ("tight_withNCAAB_cap4_(reference)", lambda r: True, 4),
                        ("tight_noNCAAB_cap4_mid_le_0.97", lambda r: not is_ncaab(r) and r["mid"] <= 0.97, 4)):
    legs_n = hits = clean = ge15 = 0; br = 0.0; slips = 0; exp_clean = 0.0; mids = 0.0
    per = []
    for d in days:
        ch = ticket(byday[d], pick, cap)[:16]
        if len(ch) < 16:
            per.append({"d": d, "legs": len(ch)}); continue
        slips += 1
        h = sum(r["y"] for r in ch)
        legs_n += 16; hits += h; clean += (h == 16); ge15 += (h >= 15)
        br += sum((r["y"] - r["mid"]) ** 2 for r in ch)
        mids += sum(r["mid"] for r in ch)
        exp_clean += math.prod(r["mid"] for r in ch)
        per.append({"d": d, "legs": 16, "hit": h})
    C[name] = {"slips": slips, "legs": legs_n, "hit_rate": round(100 * hits / max(1, legs_n), 1),
               "mean_mid": round(100 * mids / max(1, legs_n), 1), "brier_mid": round(br / max(1, legs_n), 4),
               "clean_slips": clean, "exp_clean_at_mid": round(exp_clean, 2), "slips_ge15": ge15,
               "dec26": next((x for x in per if x["d"] == HOLD), None)}
out["C_dabble16"] = C

# ---------------------------------------------------------------- D. CLA-453 shadow file audit
D = {"rows": len(shadow)}
D["placed_ts_null"] = sum(1 for r in shadow if r.get("placed_ts") in (None, ""))
D["placed_ts_null_tags"] = sorted(set(r["ticket_tag"] for r in shadow if r.get("placed_ts") in (None, "")))
D["F6_true"] = sum(1 for r in shadow if r["flags"]["F6_reuse_ge3_prior"])
D["F6_true_on_null_ts"] = sum(1 for r in shadow if r["flags"]["F6_reuse_ge3_prior"] and r.get("placed_ts") in (None, ""))
ts_tickets = collections.defaultdict(set)
for r in shadow:
    if r.get("placed_ts"):
        ts_tickets[r["placed_ts"]].add(r["ticket"])
D["timestamps_shared_by_2plus_tickets"] = sum(1 for v in ts_tickets.values() if len(v) > 1)
D["F2_true"] = sum(1 for r in shadow if r["flags"]["F2_floor_breach_mid"])
# F2 recomputed on mid only (drop the min with model_p)
f2mid = [r for r in shadow if r.get("mid") is not None and r["mid"] < 0.80]
D["F2_on_mid_only"] = len(f2mid)
D["F2_minmm_only_extra"] = sum(1 for r in shadow if r["flags"]["F2_floor_breach_mid"] and not (r.get("mid") is not None and r["mid"] < 0.80))
# empty-book mid rows that F2 would wrongly block
D["F2_true_bid_lt30"] = sum(1 for r in shadow if r["flags"]["F2_floor_breach_mid"] and r.get("bid") is not None and r["bid"] < 0.30)
out["D_shadow_audit"] = D

json.dump(out, open(OUT, "w"), indent=1)
print("ok")
