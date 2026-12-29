#!/usr/bin/env python3
"""CLA-492 core analysis (research only). Reads only JSONL extracts written by CLA-453 / CLA-264.
No database, no network, no secrets. Holdout: asserts every row is dated 2026-12-26 or earlier.
Usage: python3 a1_core.py <reports_dir> <out_json>
"""
import json, math, sys, collections, re

R = sys.argv[1]
OUT = sys.argv[2]
LEGS = R + "/CLA-453_scripts/legs453.jsonl"
PANEL = R + "/CLA-264_scripts/panel_cls.jsonl"
HOLD = "2026-12-26"


def load(p):
    with open(p) as f:
        return [json.loads(x) for x in f if x.strip()]


legs = load(LEGS)
panel = load(PANEL)
assert max(l["d"] for l in legs) <= HOLD, "holdout breach legs"
assert max(r["d"] for r in panel) <= HOLD, "holdout breach panel"
for l in legs:  # second guard on the ticker date token
    m = re.search(r"-26DEC(\d\d)", l["tk"])
    assert m is None or int(m.group(1)) <= 26, l["tk"]

out = {}

# ---------------------------------------------------------------- helpers
ML = {"KXNBAGAME", "KXNFLGAME", "KXNHLGAME", "KXNCAAFGAME", "KXMLBGAME"}
GT = {"KXNBATOTAL", "KXNFLTOTAL", "KXNHLTOTAL", "KXNCAAFTOTAL", "KXMLBTOTAL"}
TT = {"KXNBATEAMTOTAL", "KXNFLTEAMTOTAL", "KXNHLTEAMTOTAL", "KXNCAAFTEAMTOTAL", "KXMLBTEAMTOTAL"}
SP = {"KXNBASPREAD", "KXNFLSPREAD", "KXNHLSPREAD", "KXNCAAFSPREAD", "KXMLBSPREAD"}
BOOST = GT | TT | SP
TAIL = {"KXNHLTOTAL": 9.5, "KXNBATOTAL": 255.5, "KXNFLTOTAL": 58.5}


def prot(l):
    return l["se"].endswith("PROT")


def ncaab(l):
    s = l["se"]
    return any(t in s for t in ("NCAAMB", "NCAAB", "NCAAWB", "CBB")) or l.get("sport") in ("ncaab", "cbb")


def total_line(tk):
    try:
        return float(tk.split("-")[-1])
    except ValueError:
        return None


def live_rules_ok(l, a_field="a"):
    """Approximation of fast_parlay_placer.standing_rule_problems (L342-382) on a graded leg,
    plus the research-only PROT YES >= 96c gate (CLA-394 G1). rules_secondary text and market
    status cannot be checked from the extract."""
    if ncaab(l):
        return False
    s, sd, a, b = l["se"], l["sd"], l.get(a_field), l.get("b")
    if a is None:
        return False
    if sd == "yes":
        if s in ML or s in TT:
            pass
        elif s in BOOST:
            return False
        elif not s.endswith("PROT"):
            return False
    else:
        if s not in BOOST:
            return False
        if s in GT:
            fl = TAIL.get(s)
            ln = total_line(l["tk"])
            if fl is None or ln is None or ln < fl:
                return False
    if not (0.80 <= a <= 0.99):
        return False
    bb = b if b is not None else 0.0
    if a - bb > 0.08 + 1e-9:
        return False
    return True


def g96(l):
    return not (prot(l) and l["sd"] == "yes" and l["a"] is not None and l["a"] < 0.96)


def st(rows, pf):
    """n, games, hit, mean price, hit-price, game-clustered z, Brier."""
    rows = [r for r in rows if pf(r) is not None]
    n = len(rows)
    if n == 0:
        return {"n": 0}
    hit = sum(r["y"] for r in rows) / n
    pr = sum(pf(r) for r in rows) / n
    g = collections.defaultdict(float)
    for r in rows:
        g[r["game"] if "game" in r else r["g"]] += r["y"] - pf(r)
    k = len(g)
    var = sum(v * v for v in g.values()) / (n * n) * (k / (k - 1) if k > 1 else 1)
    se = math.sqrt(var) if var > 0 else float("nan")
    br = sum((r["y"] - pf(r)) ** 2 for r in rows) / n
    return {"n": n, "games": k, "hit": round(100 * hit, 1), "price": round(100 * pr, 1),
            "gap_pp": round(100 * (hit - pr), 1), "z": round((hit - pr) / se, 2) if se == se else None,
            "brier": round(br, 4)}


def paired(rows, f1, f2):
    """mean Brier(f1)-Brier(f2), game-clustered SE."""
    rows = [r for r in rows if f1(r) is not None and f2(r) is not None]
    n = len(rows)
    g = collections.defaultdict(float)
    for r in rows:
        g[r["game"]] += (r["y"] - f1(r)) ** 2 - (r["y"] - f2(r)) ** 2
    k = len(g)
    m = sum(g.values()) / n
    var = sum((v - m * 0) ** 2 for v in g.values()) / (n * n) * (k / (k - 1))
    # cluster-robust SE of a mean: sum over clusters of (cluster sum - n_c*m)^2
    cs = collections.defaultdict(lambda: [0.0, 0])
    for r in rows:
        d = (r["y"] - f1(r)) ** 2 - (r["y"] - f2(r)) ** 2
        cs[r["game"]][0] += d
        cs[r["game"]][1] += 1
    var = sum((s - c * m) ** 2 for s, c in cs.values()) / (n * n) * (k / (k - 1))
    se = math.sqrt(var)
    return {"n": n, "games": k, "diff": round(m, 5), "se": round(se, 5), "z": round(m / se, 2) if se else None}


ASK = lambda r: r["a"]
MID = lambda r: r["mid"]
MINM = lambda r: (min(r["mp"], r["mid"]) if r.get("mp") is not None else r["mid"]) if r.get("mid") is not None else None
ANCH = lambda r: (r["mid"] if (r.get("b") or 0) >= 0.30 else r["a"]) if r.get("a") is not None else None

# unique legs, earliest placement
legs.sort(key=lambda r: (r["ts"] or "", r["ticket"]))
uniq = {}
for r in legs:
    k = r["tk"] + "|" + r["sd"]
    if k not in uniq:
        uniq[k] = r
U = list(uniq.values())
place_count = collections.Counter(r["tk"] + "|" + r["sd"] for r in legs)
for r in U:
    r["nplace"] = place_count[r["tk"] + "|" + r["sd"]]

# ---------------------------------------------------------------- 1. reproduce CLA-453 3.1
rep = {}
for qc in ("TIGHT", "WIDE_5_7C", "WIDE_BID_BACKED", "EMPTY_BOOK", "NO_BID", "OUT_OF_BAND"):
    rep[qc] = {"vs_ask": st([r for r in U if r["qc"] == qc and r["a"] is not None], ASK),
               "vs_mid": st([r for r in U if r["qc"] == qc and r.get("mid") is not None], MID)}
out["p1_reproduce_class"] = {"unique_with_ask": sum(1 for r in U if r["a"] is not None), "by_class": rep}

# ---------------------------------------------------------------- 2. what is left under today's rules
cur = [r for r in U if r["a"] is not None and live_rules_ok(r)]
cur96 = [r for r in cur if g96(r)]
def bucket(r):
    s = r["se"]
    if prot(r):
        return "PROT_YES"
    if s in ML:
        return "ML_YES" if r["sd"] == "yes" else "ML_NO"
    if s in SP:
        return "SPREAD_" + r["sd"].upper()
    if s in GT:
        return "GAMETOTAL_" + r["sd"].upper()
    if s in TT:
        return "TEAMTOTAL_" + r["sd"].upper()
    return "PLAYER_STD_" + r["sd"].upper()
res = {"all_unique_priced": len([r for r in U if r["a"] is not None]),
       "pass_live_rules": len(cur), "pass_live_rules_plus_96": len(cur96)}
bb = collections.defaultdict(list)
for r in cur96:
    bb[(bucket(r), "TIGHT" if r["qc"] == "TIGHT" else ("WIDE" if r["qc"] in ("WIDE_5_7C", "WIDE_BID_BACKED") else r["qc"]))].append(r)
res["by_bucket_class"] = {"|".join(k): {"vs_ask": st(v, ASK), "vs_mid": st([x for x in v if x.get("mid") is not None], MID)} for k, v in sorted(bb.items())}
std_wide_cur = [r for r in cur96 if not prot(r) and r["qc"] in ("WIDE_5_7C", "WIDE_BID_BACKED")]
res["std_wide_residual"] = {"vs_ask": st(std_wide_cur, ASK), "vs_mid": st(std_wide_cur, MID)}
# what the live rules removed from the CLA-453 standard-wide set
sw_all = [r for r in U if r["a"] is not None and not prot(r) and r["qc"] in ("WIDE_5_7C", "WIDE_BID_BACKED")]
why = collections.Counter()
for r in sw_all:
    if ncaab(r):
        why["ncaab"] += 1
    elif not live_rules_ok(r):
        why["blocked_by_live_rules:" + bucket(r)] += 1
    else:
        why["still_allowed:" + bucket(r)] += 1
res["std_wide_cla453_set_fate"] = dict(why)
res["std_wide_cla453_set_n"] = len(sw_all)
out["p2_residual_under_current_rules"] = res

# ---------------------------------------------------------------- 3. probability basis: ask / mid / min(model,mid) / anchor
pb = [r for r in U if r["a"] is not None and r.get("mid") is not None and (r.get("b") or 0) >= 0.30]
pm = [r for r in pb if r.get("mp") is not None]
basis = {
    "all_two_sided": {"n": len(pb), "brier_ask": st(pb, ASK)["brier"], "brier_mid": st(pb, MID)["brier"],
                       "mid_minus_ask": paired(pb, MID, ASK)},
    "with_model": {"n": len(pm), "brier_ask": st(pm, ASK)["brier"], "brier_mid": st(pm, MID)["brier"],
                    "brier_min_model_mid": st(pm, MINM)["brier"],
                    "brier_model": st(pm, lambda r: r["mp"])["brier"],
                    "minmm_minus_mid": paired(pm, MINM, MID),
                    "model_minus_mid": paired(pm, lambda r: r["mp"], MID)},
}
bands = {}
for name, f in (("model_under_mid_2c+", lambda r: r["mp"] - r["mid"] <= -0.02),
                ("within_2c", lambda r: abs(r["mp"] - r["mid"]) < 0.02),
                ("model_over_2_5c", lambda r: 0.02 <= r["mp"] - r["mid"] < 0.05),
                ("model_over_5c+", lambda r: r["mp"] - r["mid"] >= 0.05)):
    v = [r for r in pm if f(r)]
    bands[name] = {"vs_mid": st(v, MID), "brier_minmm": st(v, MINM)["brier"], "brier_model": st(v, lambda r: r["mp"])["brier"],
                   "minmm_minus_mid": paired(v, MINM, MID)}
basis["by_model_gap_band"] = bands
# anchor for empty books (CLA-470)
eb = [r for r in U if r["a"] is not None and r.get("b") is not None and 0 < r["b"] < 0.30]
basis["empty_book_bid_lt30"] = {"vs_ask": st(eb, ASK), "vs_mid_raw": st(eb, lambda r: (r["a"] + r["b"]) / 2)}
# floor admission: legs admitted by ask>=0.80 but with min(model,mid)<0.80 vs mid<0.80
adm = [r for r in pb if r["a"] >= 0.80]
basis["floor80_admission"] = {
    "ask_ge80": st(adm, ASK),
    "ask_ge80_mid_lt80": st([r for r in adm if r["mid"] < 0.80], MID),
    "ask_ge80_mid_ge80_minmm_lt80": st([r for r in adm if r["mid"] >= 0.80 and r.get("mp") is not None and r["mp"] < 0.80], MID),
}
out["p3_probability_basis"] = basis

# ---------------------------------------------------------------- 4. shared-leg-cap edge exemption audit (placer L563-567, SHARED_LEG_EDGE 0.05)
ex = [r for r in pb if r.get("mp") is not None and r["mp"] - r["a"] >= 0.05]
nex = [r for r in pb if r.get("mp") is not None and r["mp"] - r["a"] < 0.05]
out["p4_shared_cap_exemption"] = {
    "exempt_model_minus_ask_ge5": {"vs_ask": st(ex, ASK), "vs_mid": st(ex, MID), "vs_model": st(ex, lambda r: r["mp"]),
                                    "mean_placements": round(sum(r["nplace"] for r in ex) / max(1, len(ex)), 2)},
    "not_exempt": {"vs_ask": st(nex, ASK), "vs_mid": st(nex, MID),
                   "mean_placements": round(sum(r["nplace"] for r in nex) / max(1, len(nex)), 2)},
    "exempt_live_rules_96": {"vs_ask": st([r for r in ex if live_rules_ok(r) and g96(r)], ASK),
                              "vs_mid": st([r for r in ex if live_rules_ok(r) and g96(r)], MID)},
}

# ---------------------------------------------------------------- 5. reuse: per-leg accuracy by placement count
rb = {}
for name, lo, hi in (("1", 1, 1), ("2-3", 2, 3), ("4-7", 4, 7), ("8+", 8, 10 ** 9)):
    v = [r for r in pb if lo <= r["nplace"] <= hi]
    rb[name] = {"vs_mid": st(v, MID), "vs_ask": st(v, ASK), "placements": sum(r["nplace"] for r in v),
                "missed_placements": sum(r["nplace"] for r in v if r["y"] == 0)}
out["p5_reuse_leg_accuracy"] = rb

# ---------------------------------------------------------------- 6. ticket rescues vs exact random-drop null
tickets = collections.defaultdict(list)
for r in legs:
    tickets[r["ticket"] + "|" + (r["tag"] or "")].append(r)
def null_p(n, d, M):
    if M == 0 or d < M:
        return 0.0
    p = 1.0
    for i in range(M):
        p *= (d - i) / (n - i)
    return p
rules = {
    "r1_std_wide": lambda r: (not prot(r)) and r["qc"] in ("WIDE_5_7C", "WIDE_BID_BACKED"),
    "r1b_std_wide_any_class_w5": lambda r: (not prot(r)) and r["w"] is not None and r["w"] >= 5,
    "r6_std_yes_wide": lambda r: (not prot(r)) and r["sd"] == "yes" and r["qc"] in ("WIDE_5_7C", "WIDE_BID_BACKED"),
    "r7_unprot_player_yes": lambda r: (not prot(r)) and r["sd"] == "yes" and r["se"] not in ML and r["se"] not in BOOST,
    "r8_ncaab": lambda r: ncaab(r),
    "S3_prot96_unprotyes_ncaab": lambda r: ncaab(r) or (prot(r) and r["sd"] == "yes" and r["a"] is not None and r["a"] < 0.96) or ((not prot(r)) and r["sd"] == "yes" and r["se"] not in ML and r["se"] not in BOOST),
    "r4_prot_yes_lt96": lambda r: prot(r) and r["sd"] == "yes" and r["a"] is not None and r["a"] < 0.96,
    "r5_r1_or_r4": lambda r: ((not prot(r)) and r["w"] is not None and r["w"] >= 5) or (prot(r) and r["sd"] == "yes" and r["a"] is not None and r["a"] < 0.96),
    "r3_not_tight": lambda r: r["qc"] != "TIGHT",
    "C0_fails_live_rules_or_96": lambda r: not (r["a"] is not None and live_rules_ok(r) and g96(r)),
    "C1_C0_or_std_wide": lambda r: (not (r["a"] is not None and live_rules_ok(r) and g96(r))) or ((not prot(r)) and r["w"] is not None and r["w"] >= 5),
}
tk_out = {"tickets": len(tickets), "clean_as_placed": sum(1 for v in tickets.values() if all(x["y"] == 1 for x in v))}
for name, f in rules.items():
    resc = 0; nullsum = 0.0; one = 0; dropped = 0; dmiss = 0; lnlost = 0.0; lnleft = []
    for v in tickets.values():
        n = len(v); M = sum(1 for x in v if x["y"] == 0)
        D = [x for x in v if f(x)]
        d = len(D); dm = sum(1 for x in D if x["y"] == 0)
        dropped += d; dmiss += dm
        lnlost += sum(-math.log(x["a"]) for x in D if x["a"])
        if M > 0 and dm == M:
            resc += 1
            lnleft.append(sum(-math.log(x["a"]) for x in v if x not in D and x["a"]))
        if M - dm <= 1 and M > 1:
            one += 1
        nullsum += null_p(n, d, M)
    lnleft.sort()
    tk_out[name] = {"rescued": resc, "random_drop_null": round(nullsum, 1),
                    "ratio": round(resc / nullsum, 2) if nullsum else None,
                    "to_le1_miss_from_2plus": one, "legs_dropped": dropped, "missed_dropped": dmiss,
                    "miss_share_of_dropped": round(dmiss / dropped, 3) if dropped else None,
                    "ln_mult_removed": round(lnlost, 1),
                    "rescued_mult_left_median": round(math.exp(lnleft[len(lnleft) // 2]), 2) if lnleft else None,
                    "rescued_mult_left_max": round(math.exp(lnleft[-1]), 2) if lnleft else None}
out["p6_rescue_vs_null"] = tk_out

# ---------------------------------------------------------------- 7. KXNBAREB NO Dec 26 by game
reb = [r for r in U if r["d"] == HOLD and r["se"] == "KXNBAREB" and r["sd"] == "no"]
gg = collections.defaultdict(lambda: [0, 0, 0.0, 0])
for r in reb:
    x = gg[r["game"]]; x[0] += 1; x[1] += r["y"]; x[2] += r["a"] or 0; x[3] += r["nplace"] * (1 - r["y"])
out["p7_reb_no_dec26_by_game"] = {g: {"legs": a, "hit": h, "mean_ask": round(s / a, 3), "missed_placements": mp_} for g, (a, h, s, mp_) in sorted(gg.items())}
out["p7_reb_no_dec26_vs_mid"] = st([r for r in reb if r.get("mid") is not None], MID)

# ---------------------------------------------------------------- 8. standard-wide by date vs mid (stability)
sw = [r for r in pb if not prot(r) and r["qc"] in ("WIDE_5_7C", "WIDE_BID_BACKED")]
bd = collections.defaultdict(list)
for r in sw:
    bd[r["d"]].append(r)
out["p8_std_wide_by_date"] = {d: {"n": len(v), "hit": sum(x["y"] for x in v), "mid_sum": round(sum(x["mid"] for x in v), 2)} for d, v in sorted(bd.items())}
out["p8_std_wide_ex_dec23"] = {"vs_mid": st([r for r in sw if r["d"] != "2026-12-23"], MID), "vs_ask": st([r for r in sw if r["d"] != "2026-12-23"], ASK)}
out["p8_std_wide_all"] = {"vs_mid": st(sw, MID), "vs_ask": st(sw, ASK)}
# by bucket
bk = collections.defaultdict(list)
for r in sw:
    bk[bucket(r)].append(r)
out["p8_std_wide_by_bucket"] = {k: {"vs_mid": st(v, MID), "vs_ask": st(v, ASK)} for k, v in sorted(bk.items())}
# wide x model gap
out["p8_std_wide_by_modelgap"] = {
    "model_over_mid_5c+": st([r for r in sw if r.get("mp") is not None and r["mp"] - r["mid"] >= 0.05], MID),
    "model_within_or_under": st([r for r in sw if r.get("mp") is not None and r["mp"] - r["mid"] < 0.05], MID),
    "no_model": st([r for r in sw if r.get("mp") is None], MID),
}

json.dump(out, open(OUT, "w"), indent=1)
print(json.dumps(out, indent=1)[:200])
