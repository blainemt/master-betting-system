#!/usr/bin/env python3
"""CLA-477: post-mortem of the "Queued for Freebuff Pro" items (EXT-001/002/003) on placed tickets.

Read-only. Inputs are earlier CLA extracts (JSONL) and the Freebuff queue JSON. No database,
no network, no secrets. Every graded row is dated Dec 26, 2026 or earlier (checked below).
Writes JSON outputs beside this script only.

Run:  python3 -I research/claude_architect/reports/CLA-477_scripts/cla477_ext_postmortem.py
"""
import json, math, os, collections

ROOT = "/workspace/master-betting"
R = ROOT + "/research/claude_architect/reports"
OUT = R + "/CLA-477_scripts"
FOLD_SPLIT = "2026-12-17"  # fold A <= this date, fold B after


def jl(p):
    with open(p) as f:
        return [json.loads(x) for x in f if x.strip()]


def dump(name, obj):
    with open(os.path.join(OUT, name), "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True)


def cell(rows, base="a"):
    """hit - baseline (pp) with date-clustered SE; Brier vs baseline."""
    rows = [r for r in rows if r.get(base) is not None]
    n = len(rows)
    if n == 0:
        return {"n": 0}
    m = sum(r["y"] - r[base] for r in rows) / n
    g = collections.defaultdict(float)
    for r in rows:
        g[r["d"]] += r["y"] - r[base] - m
    D = len(g)
    se = (math.sqrt(D / (D - 1) * sum(v * v for v in g.values())) / n) if D > 1 else None
    out = {
        "n": n, "days": D,
        "base": round(100 * sum(r[base] for r in rows) / n, 2),
        "hit": round(100 * sum(r["y"] for r in rows) / n, 2),
        "gap_pp": round(100 * m, 2),
        "se_pp": round(100 * se, 2) if se else None,
        "z": round(m / se, 2) if se else None,
        "brier": round(sum((r["y"] - r[base]) ** 2 for r in rows) / n, 5),
    }
    # binomial SE as a floor when few dates (CLA-198 trap)
    pbar = sum(r[base] for r in rows) / n
    out["se_binom_pp"] = round(100 * math.sqrt(max(pbar * (1 - pbar), 1e-9) / n), 2)
    return out


def lC(n, k):
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def p_random_rescue(n, m, k):
    if m == 0 or k < m:
        return 0.0
    return math.exp(lC(n - m, k - m) - lC(n, k))


# ----------------------------------------------------------------------------- inputs
legs = jl(R + "/CLA-453_scripts/legs453.jsonl")
tix = {t["tk"]: t for t in jl(R + "/CLA-470_scripts/tickets470.jsonl")}
assert max(l["d"] for l in legs) <= "2026-12-26", "holdout breach"

# fill missing asks from any priced copy of the same market+side (CLA-468 trap)
ask_by = {}
for l in legs:
    if l.get("a") is not None:
        ask_by.setdefault((l["tk"], l["sd"]), l)
for l in legs:
    if l.get("a") is None and (l["tk"], l["sd"]) in ask_by:
        src = ask_by[(l["tk"], l["sd"])]
        l["a"], l["b"], l["mid"] = src["a"], src.get("b"), src.get("mid")
        l["a_filled"] = True
    l["fold"] = "A" if l["d"] <= FOLD_SPLIT else "B"
    a = l.get("a")
    l["cut"] = bool(
        (l["cls"] == "PROT_FLOOR_YES" and a is not None and a < 0.96)
        or l["cls"] == "STD_PROP_YES"
        or l["sport"] == "ncaab"
    )
    # mid anchor rule from CLA-470: naive mid only when the leg's own bid >= 30c
    b = l.get("b")
    l["anc"] = (l["mid"] if (b is not None and b >= 0.30 and l.get("mid") is not None) else a)


def band(a):
    if a is None:
        return "unpriced"
    for lo, hi, nm in [(0, .30, "a<30"), (.30, .50, "b30-50"), (.50, .70, "c50-70"), (.70, .80, "d70-80"),
                       (.80, .85, "e80-85"), (.85, .90, "f85-90"), (.90, .93, "g90-93"), (.93, .96, "h93-96"),
                       (.96, .98, "i96-98"), (.98, 1.01, "j98+")]:
        if lo <= a < hi:
            return nm
    return "?"


for l in legs:
    l["band"] = band(l.get("a"))

uniq = {}
for l in legs:
    if l.get("a") is not None:
        uniq.setdefault((l["tk"], l["sd"]), l)
U = list(uniq.values())

# ----------------------------------------------------------------------------- P1 price bands (EXT-003 H2)
p1 = {}
for scope, filt in [("all_placed", lambda l: True), ("after_standing_cuts", lambda l: not l["cut"])]:
    rows = [l for l in U if filt(l)]
    p1[scope] = {}
    for bnd in sorted(set(l["band"] for l in rows)):
        rb = [l for l in rows if l["band"] == bnd]
        p1[scope][bnd] = {
            "vs_ask": cell(rb, "a"), "vs_anchor": cell(rb, "anc"),
            "A_vs_ask": cell([l for l in rb if l["fold"] == "A"], "a"),
            "B_vs_ask": cell([l for l in rb if l["fold"] == "B"], "a"),
        }
dump("p1_price_bands_unique_legs.json", p1)

# ----------------------------------------------------------------------------- P2 maker-at-bid (EXT-003 H3)
# What a resting maker would have earned per leg, priced at its own bid (b) instead of the ask (a).
p2 = {}
real = [l for l in U if l.get("b") is not None and l["b"] >= 0.30 and l["a"] >= 0.80 and l["sport"] != "ncaab"]
for key in ["side", "cls"]:
    p2[key] = {}
    groups = collections.defaultdict(list)
    for l in real:
        groups[l["sd"] if key == "side" else l["cls"]].append(l)
    for k, rows in sorted(groups.items()):
        p2[key][k] = {"vs_ask_taker": cell(rows, "a"), "vs_mid": cell(rows, "mid"), "vs_bid_maker": cell(rows, "b"),
                      "mean_width_c": round(100 * sum(r["a"] - r["b"] for r in rows) / len(rows), 2)}
p2["side_after_standing_cuts"] = {}
for sd in ("yes", "no"):
    rows = [l for l in real if l["sd"] == sd and not l["cut"]]
    p2["side_after_standing_cuts"][sd] = {"vs_ask_taker": cell(rows, "a"), "vs_mid": cell(rows, "mid"),
                                          "vs_bid_maker": cell(rows, "b")}
dump("p2_maker_at_bid_by_side_class.json", p2)

# ----------------------------------------------------------------------------- P3 tail totals by side and sport (EXT-001)
p3 = {}
tt = [l for l in U if l["cls"] in ("TAIL_TOTAL_NO", "TOTAL_FLOOR_YES")]
for cls in ("TAIL_TOTAL_NO", "TOTAL_FLOOR_YES"):
    for sp in sorted(set(l["sport"] for l in tt)):
        rows = [l for l in tt if l["cls"] == cls and l["sport"] == sp]
        if rows:
            p3[cls + "|" + sp] = {"vs_ask": cell(rows, "a"), "vs_anchor": cell(rows, "anc"),
                                   "A": cell([r for r in rows if r["fold"] == "A"], "a"),
                                   "B": cell([r for r in rows if r["fold"] == "B"], "a"),
                                   "games": len(set(r["game"] for r in rows))}
    rows = [l for l in tt if l["cls"] == cls and l["sport"] != "ncaab"]
    p3[cls + "|core5_ex_ncaab"] = {"vs_ask": cell(rows, "a"), "vs_anchor": cell(rows, "anc"),
                                    "games": len(set(r["game"] for r in rows))}
dump("p3_tail_total_side_by_sport.json", p3)

# ----------------------------------------------------------------------------- P4 ticket counterfactuals
RULES = {
    "BAND_50_70": lambda l: l["a"] is not None and 0.50 <= l["a"] < 0.70,
    "ASK_LT30": lambda l: l["a"] is not None and l["a"] < 0.30,
    "ASK_LT85": lambda l: l["a"] is not None and l["a"] < 0.85,
    "YES_LT90": lambda l: l["sd"] == "yes" and l["a"] is not None and l["a"] < 0.90,
    "NO_ONLY": lambda l: l["sd"] == "yes",  # EXT-003 H3 as a selector: drop every YES leg
    "TT_FLOOR_YES": lambda l: l["cls"] == "TOTAL_FLOOR_YES",  # EXT-001: under-side floors are the thin tail
    "TT_NO_NFL_MLB": lambda l: l["cls"] == "TAIL_TOTAL_NO" and l["sport"] in ("nfl", "mlb"),
    "STANDING_CUTS": lambda l: l["cut"],
}
byt = collections.defaultdict(list)
for l in legs:
    byt[l["ticket"]].append(l)

p4 = {}
for scope in ("raw", "after_standing_cuts"):
    p4[scope] = {}
    for rn, rule in RULES.items():
        if scope == "after_standing_cuts" and rn == "STANDING_CUTS":
            continue
        agg = collections.Counter()
        rnd = 0.0
        resc_mult = []
        for tid, L in byt.items():
            L0 = [l for l in L if not l["cut"]] if scope == "after_standing_cuts" else L
            if not L0:
                agg["emptied_by_cuts"] += 1
                continue
            n = len(L0)
            m = sum(1 for l in L0 if l["y"] == 0)
            D = [l for l in L0 if rule(l)]
            k = len(D)
            dm = sum(1 for l in D if l["y"] == 0)
            agg["tickets"] += 1
            agg["legs"] += n
            agg["dropped"] += k
            agg["drop_miss"] += dm
            agg["drop_win"] += k - dm
            agg["drop_exp_miss_x10"] += sum((1 - l["a"]) for l in D if l["a"] is not None) * 10
            agg["drop_miss_priced"] += sum(1 for l in D if l["a"] is not None and l["y"] == 0)
            agg["drop_unpriced"] += sum(1 for l in D if l["a"] is None)
            agg["clean_before"] += (m == 0)
            if k == n:
                agg["emptied"] += 1
            res = m > 0 and dm == m and k < n
            agg["rescued"] += res
            if res:
                rest = [l for l in L0 if not rule(l)]
                lp = sum(-math.log(l["a"]) for l in rest if l["a"])
                resc_mult.append(round(math.exp(lp), 2))
            if k < n:
                rnd += p_random_rescue(n, m, k)
        d = dict(agg)
        d["drop_exp_miss"] = round(d.pop("drop_exp_miss_x10", 0) / 10, 1)
        d["excess_miss_priced"] = round(d.get("drop_miss_priced", 0) - d["drop_exp_miss"], 1)
        d["random_rescue_expect"] = round(rnd, 2)
        d["rescued_fair_mult_at_ask"] = sorted(resc_mult)
        p4[scope][rn] = d
dump("p4_ticket_counterfactuals.json", p4)

# ----------------------------------------------------------------------------- P5 walk-forward band offset
def sig(x):
    return 1 / (1 + math.exp(-x))


def logit(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def fit_shift(rows, base):
    b = 0.0
    for _ in range(30):
        g = h = 0.0
        for r in rows:
            p = sig(logit(r[base]) + b)
            g += r["y"] - p
            h += p * (1 - p)
        if h == 0:
            break
        b += g / h
    return b


p5 = {}
for base in ("a", "anc"):
    A = [l for l in U if l["fold"] == "A" and not l["cut"] and l.get(base) is not None and 0.5 <= l["a"] < 0.995]
    B = [l for l in U if l["fold"] == "B" and not l["cut"] and l.get(base) is not None and 0.5 <= l["a"] < 0.995]
    shifts = {}
    for bnd in sorted(set(l["band"] for l in A)):
        ra = [l for l in A if l["band"] == bnd]
        shifts[bnd] = fit_shift(ra, base) if len(ra) >= 30 else 0.0
    sse0 = sum((l["y"] - l[base]) ** 2 for l in B)
    sse1 = sum((l["y"] - sig(logit(l[base]) + shifts.get(l["band"], 0.0))) ** 2 for l in B)
    diffs = collections.defaultdict(float)
    for l in B:
        diffs[l["d"]] += (l["y"] - sig(logit(l[base]) + shifts.get(l["band"], 0.0))) ** 2 - (l["y"] - l[base]) ** 2
    nB = len(B)
    mu = (sse1 - sse0) / nB
    Dn = len(diffs)
    se = math.sqrt(Dn / (Dn - 1) * sum((v - mu * 0) ** 2 for v in diffs.values())) / nB if Dn > 1 else None
    p5[base] = {"nA": len(A), "nB": nB, "shifts": {k: round(v, 3) for k, v in shifts.items()},
                "brier_B_base": round(sse0 / nB, 5), "brier_B_shifted": round(sse1 / nB, 5),
                "delta": round(mu, 6), "se_delta_dateclust": round(se, 6) if se else None}
dump("p5_walkforward_band_offset.json", p5)

# ----------------------------------------------------------------------------- P6 Dabble implied-probability bands
dab_raw = jl(R + "/CLA-055_scripts/legs_graded.jsonl")
# q = Dabble no-vig price (recent era only); pm = raw model probability. Unique by leg key.
seen, dab = set(), []
for x in dab_raw:
    if x.get("q") is None or x.get("hit") not in (0, 1) or x["date"] > "2026-12-26":
        continue
    if x.get("league") not in ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb") or x["key"] in seen:
        continue
    seen.add(x["key"])
    x["y"], x["d"], x["a"], x["m"] = x["hit"], x["date"], x["q"], x["pm"]
    dab.append(x)
p6 = {}
for lo, hi in [(0, .55), (.55, .60), (.60, .65), (.65, .70), (.70, 1.01)]:
    rows = [x for x in dab if lo <= x["q"] < hi]
    p6["q_%02d_%02d" % (int(lo * 100), int(min(hi, 1) * 100))] = {
        "vs_novig": cell(rows, "a"), "vs_model": cell(rows, "m"),
        "by_side_vs_novig": {s: cell([r for r in rows if r["side"] == s], "a") for s in sorted(set(r["side"] for r in rows))}}
p6["all_vs_novig"] = cell(dab, "a")
p6["all_vs_model"] = cell(dab, "m")
p6["by_side_vs_novig"] = {s: cell([r for r in dab if r["side"] == s], "a") for s in sorted(set(r["side"] for r in dab))}
p6["by_league_vs_novig"] = {s: cell([r for r in dab if r["league"] == s], "a") for s in sorted(set(r["league"] for r in dab))}
p6["dates"] = [min(x["date"] for x in dab), max(x["date"] for x in dab)] if dab else None
p6["slips"] = len(set(x["slip_id"] for x in dab))
p6["unique_legs"] = len(dab)
dump("p6_dabble_bands.json", p6)

# ----------------------------------------------------------------------------- P7 queue delivery audit
q = json.load(open(ROOT + "/research/freebuff_runs/queue/queue.json"))
items = q["items"] if isinstance(q, dict) else q
stat = collections.Counter()
ext = []
for it in items:
    s = it.get("status")
    rep = it.get("output_report")
    has = bool(rep) and os.path.exists(os.path.join(ROOT, rep))
    stat[(s, has)] += 1
    if str(it.get("id", "")).startswith("EXT-"):
        ext.append({"id": it["id"], "status": s, "report_on_disk": has, "output_report": rep,
                    "json_on_disk": bool(it.get("output_json")) and os.path.exists(os.path.join(ROOT, it["output_json"]))})
import glob
logs = {}
for p in glob.glob(ROOT + "/research/freebuff_runs/logs/*.status.json"):
    base = os.path.basename(p)
    iid = base.split("_")[0]
    try:
        js = json.load(open(p))
    except Exception:
        js = {"_unreadable": True}
    logs.setdefault(iid, []).append({"file": base, "keys": sorted(js.keys())[:20] if isinstance(js, dict) else None,
                                     "state": (js.get("status") or js.get("state") or js.get("outcome")) if isinstance(js, dict) else None,
                                     "reason": (js.get("reason") or js.get("close_reason") or js.get("note")) if isinstance(js, dict) else None})
orphans = [it for it in items if it.get("status") == "launched" and not (it.get("output_report") and os.path.exists(os.path.join(ROOT, it["output_report"])))]
orph_state = collections.Counter()
orph_reason = collections.Counter()
for it in orphans:
    L = logs.get(str(it.get("id")), [])
    if not L:
        orph_state["no_status_log"] += 1
        continue
    orph_state[str(L[-1]["state"])] += 1
    orph_reason[str(L[-1]["reason"])[:80]] += 1
ext_logs = {k: v for k, v in logs.items() if k.startswith("EXT-")}
p7 = {"by_status_and_report_on_disk": {f"{k[0]}|{k[1]}": v for k, v in sorted(stat.items(), key=lambda z: str(z))},
      "ext_items": ext, "launched_without_report": len(orphans),
      "orphan_last_log_state": dict(orph_state), "orphan_top_reasons": dict(orph_reason.most_common(8)),
      "ext_status_logs": ext_logs, "status_log_example_keys": next(iter(logs.values()))[0]["keys"] if logs else None,
      "ext002_work_files": sorted(os.listdir(ROOT + "/research/freebuff_runs/ext002_work")) if os.path.isdir(ROOT + "/research/freebuff_runs/ext002_work") else None}
dump("p7_queue_delivery_audit.json", p7)

# ----------------------------------------------------------------------------- checks
dump("checks.json", {"legs": len(legs), "unique_priced": len(U), "tickets": len(byt),
                     "asks_filled_from_copies": sum(1 for l in legs if l.get("a_filled")),
                     "unpriced_after_fill": sum(1 for l in legs if l.get("a") is None),
                     "max_date": max(l["d"] for l in legs), "dabble_rows": len(dab),
                     "tickets_joined_470": sum(1 for t in byt if t in tix)})
print("ok")
