"""CLA-776 a2: first executed test of the CLA-732 player-NO-ceiling lint, with the as-of production
forecast as the "trailing median", plus forecast drift between copies and before tip.

No fitted parameters: thresholds are the ones CLA-732 wrote down (line - median <= 1) plus one
pre-declared looser variant (<= 2) and a model-vs-ask variant. Output: a2_out.json
"""
import json, sys, collections, math, glob, os, bisect, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
import common as C

rows = C.load()
STATS = {"KXNBAREB": "REB", "KXNBAAST": "AST", "KXNBAPTS": "PTS", "KXNBA3PT": "3PT", "KXNBAPRA": "PRA",
         "KXNBASTL": "STL", "KXNBABLK": "BLK"}
nba_no = [o for o in rows if o["s"] == "nba" and C.leg_type(o) == "pn" and o["mk"] in STATS and C.priced(o)]
for o in nba_no:
    o["stat"] = STATS[o["mk"]]
    o["cush"] = (o["line"] - o["fc_med"]) if o.get("fc_med") is not None else None
U = C.uniq(nba_no)
out = {"n_copies": len(nba_no), "n_unique": len(U)}

# 1. class baseline and by stat
out["all_unique"] = C.gap_stats(U)
out["all_copies"] = C.gap_stats(nba_no)
out["by_stat"] = {s: C.gap_stats([o for o in U if o["stat"] == s]) for s in STATS.values()}
withfc = [o for o in U if o.get("fc_pside") is not None]
out["with_forecast_unique"] = C.gap_stats(withfc)
out["with_forecast_model"] = C.gap_stats(withfc, p="fc_pside")

# 2. lint variants (unique legs; copies in brackets)
def cells(pred, name):
    a = [o for o in withfc if pred(o)]
    b = [o for o in withfc if not pred(o)]
    ac = [o for o in nba_no if o.get("fc_pside") is not None and pred(o)]
    return {"rule": name, "flag": C.gap_stats(a), "flag_model": C.gap_stats(a, p="fc_pside"),
            "rest": C.gap_stats(b), "flag_copies": C.gap_stats(ac),
            "flag_by_half": {h: C.gap_stats([o for o in a if (o["d"] <= "2026-12-16") == (h == "Dec1-16")])
                             for h in ("Dec1-16", "Dec17-26")}}

out["lint"] = [
    cells(lambda o: o["cush"] is not None and o["cush"] <= 1, "L1: line - median <= 1 (CLA-732 spec)"),
    cells(lambda o: o["cush"] is not None and o["cush"] <= 2, "L2: line - median <= 2"),
    cells(lambda o: o["fc_pside"] < o["a"] - 0.05, "M5: model P(NO) < ask - 5pp"),
    cells(lambda o: o["fc_pside"] < 0.80, "M80: model P(NO) < 0.80"),
]
# cushion table
ct = collections.defaultdict(list)
for o in withfc:
    c = o["cush"]
    ct["<=0" if c <= 0 else ("1" if c == 1 else ("2" if c == 2 else ("3-4" if c <= 4 else "5+")))].append(o)
out["by_cushion"] = {k: C.gap_stats(v) | {"model": C.gap_stats(v, p="fc_pside")["p"]} for k, v in sorted(ct.items())}
# injury status of the NO-ceiling player
it = collections.defaultdict(list)
for o in withfc:
    it[o.get("inj") or "none"].append(o)
out["by_player_injury_status"] = {k: C.gap_stats(v) for k, v in it.items()}

# 3. model sorting inside NO ceilings: AUC of model P(NO) and of model-ask vs outcome (unique legs)
def auc(rs, key):
    pos = [key(o) for o in rs if o["y"] == 1]; neg = [key(o) for o in rs if o["y"] == 0]
    if not pos or not neg:
        return None
    neg.sort(); s = 0.0
    for p in pos:
        lo = bisect.bisect_left(neg, p); hi = bisect.bisect_right(neg, p)
        s += lo + 0.5 * (hi - lo)
    return round(s / (len(pos) * len(neg)), 4)
out["auc"] = {"ask": auc(withfc, lambda o: o["a"]), "model": auc(withfc, lambda o: o["fc_pside"]),
              "model_minus_ask": auc(withfc, lambda o: o["fc_pside"] - o["a"]),
              "cushion_z": auc([o for o in withfc if o.get("fc_sd")], lambda o: (o["line"] - 0.5 - o["fc_mean"]) / o["fc_sd"])}

# 4. ticket kill test: lint drop, standalone and after the hand rules, all tickets in p776
T = C.tickets_of(rows)
for o in rows:
    if o["s"] == "nba" and C.leg_type(o) == "pn" and o.get("fc_med") is not None:
        o["cush"] = o["line"] - o["fc_med"]
L1 = lambda o: o.get("cush") is not None and C.leg_type(o) == "pn" and o["cush"] <= 1
STLBLK = lambda o: o["mk"] in ("KXNBASTL", "KXNBABLK") and o["side"] == "no"
H = lambda o: C.hand_rule(o) is not None
out["kill"] = {
    "L1_standalone": C.kill_test(T, L1),
    "L1_after_hand": C.kill_test([[o for o in L if not H(o)] for L in T], L1),
    "STL_BLK_NO_standalone": C.kill_test(T, STLBLK),
    "all_nba_player_NO_after_hand": C.kill_test([[o for o in L if not H(o)] for L in T],
                                                lambda o: o["s"] == "nba" and C.leg_type(o) == "pn"),
}

# 5. forecast drift between the snapshot at first placement and the last snapshot before tip
ROOT = "/workspace/master-betting"
MK = {"KXNBAREB": "player_rebounds", "KXNBAAST": "player_assists", "KXNBAPTS": "player_points",
      "KXNBA3PT": "player_threes", "KXNBAPRA": "player_points_rebounds_assists"}
files = collections.defaultdict(list)
for p in glob.glob(f"{ROOT}/data/predictions/nba_2026-12-*.json"):
    b = os.path.basename(p); d = b[4:14]
    if d > "2026-12-26" or "provenance" in b:
        continue
    try:
        j = json.load(open(p))
        files[d].append((dt.datetime.fromisoformat(j["generated"].replace("Z", "+00:00")).timestamp(), p))
    except Exception:
        pass
cache = {}
def snap(p):
    if p not in cache:
        j = json.load(open(p))
        cache[p] = {"".join(ch for ch in (v.get("display") or k).lower() if ch.isalpha()): v for k, v in j["players"].items()}
    return cache[p]
drift = []
for o in withfc:
    if not o.get("tip") or o["mk"] not in MK:
        continue
    tip = dt.datetime.fromisoformat(o["tip"].replace("Z", "+00:00")).timestamp()
    pre = sorted(x for x in files.get(o["d"], []) if x[0] < tip)
    if not pre:
        continue
    v = snap(pre[-1][1]).get("".join(ch for ch in o["pl"].split(":")[0].lower() if ch.isalpha()))
    if not v or not v.get("markets", {}).get(MK[o["mk"]]):
        continue
    pmf = v["markets"][MK[o["mk"]]]["pmf"]
    pno_last = sum(pmf[:o["line"]])
    o["pno_last"] = pno_last
    o["drift"] = pno_last - o["fc_pside"]
    o["last_inj"] = v.get("injury_effective_status")
    o["last_age_min"] = (pre[-1][0] - o["t"]) / 60 if o.get("t") else None
    drift.append(o)
dc = collections.defaultdict(list)
for o in drift:
    x = o["drift"]
    dc["down>=5pp" if x <= -0.05 else ("down2-5" if x <= -0.02 else ("flat" if x < 0.02 else "up>=2"))].append(o)
out["drift_n"] = len(drift)
out["drift"] = {k: C.gap_stats(v) | {"model_at_place": C.gap_stats(v, p="fc_pside")["p"],
                                     "model_last": C.gap_stats(v, p="pno_last")["p"]} for k, v in sorted(dc.items())}
out["brier_drift"] = {"ask": C.gap_stats(drift)["brier"], "model_at_place": C.gap_stats(drift, p="fc_pside")["brier"],
                      "model_last": C.gap_stats(drift, p="pno_last")["brier"],
                      "min_ask_last": C.gap_stats([o | {"m": min(o["a"], o["pno_last"])} for o in drift], p="m")["brier"]}
json.dump(out, open(f"{C.R}/CLA-776_scripts/a2_out.json", "w"), indent=1)
with open(f"{C.R}/CLA-776_scripts/a2_nba_no_unique.jsonl", "w") as f:
    for o in withfc:
        f.write(json.dumps({k: o.get(k) for k in ("d", "tk", "l", "stat", "line", "a", "y", "fc_mean", "fc_sd", "fc_med", "fc_pside",
                                                    "cush", "inj", "copies", "t", "lead", "pno_last", "drift", "last_inj")}) + "\n")
print(json.dumps(out, indent=1))
