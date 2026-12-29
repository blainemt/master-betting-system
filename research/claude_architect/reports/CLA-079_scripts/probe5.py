"""CLA-079 probe 5: other quote sources (ladder CSV, rounds_dataset, requote log, KMS-14 json)."""
import json, sys, csv, collections, os
base = sys.argv[1]
p = os.path.join(base, "research/market_scout/RFQ_LADDER_2026-12-01.csv")
rows = list(csv.DictReader(open(p)))
print("ladder rows", len(rows))
print("allowed_leg_misses", collections.Counter(r["allowed_leg_misses"] for r in rows))
print("tests", collections.Counter(r["test"] for r in rows))
for r in rows:
    print(r["test"], r["variant"], r["n_legs"], r["n_games"], r["allowed_leg_misses"], r["quote_best_yes_price"], r["quote_multiple"], r["n_quotes"], r["product_leg_asks"], r["ratio_quote_over_product_raw"], r["leg_ask_min"], r["leg_ask_median"], r["leg_ask_max"])
p = os.path.join(base, "research/market_scout/large_parlay/rounds_dataset.json")
d = json.load(open(p))
print("rounds_dataset type", type(d).__name__, len(d))
first = d[0] if isinstance(d, list) else d[list(d)[0]]
print(json.dumps(first)[:1500])
if isinstance(d, list):
    kc = collections.Counter()
    for r in d:
        for k in r:
            kc[k] += 1
    print(kc.most_common(60))
p = os.path.join(base, "research/bankroll_scaling/safe_leg_requote_log.jsonl")
if os.path.exists(p):
    L = [json.loads(l) for l in open(p) if l.strip()]
    print("requote log rows", len(L))
    kc = collections.Counter()
    for r in L:
        for k in r:
            kc[k] += 1
    print(kc.most_common(60))
    print(json.dumps(L[-1])[:1500])
p = os.path.join(base, "research/market_scout/combo_multiplier_mechanics_2026-12-26.json")
d = json.load(open(p))
print("kms14 keys", list(d)[:40] if isinstance(d, dict) else type(d))
if isinstance(d, dict):
    for k, v in d.items():
        s = json.dumps(v)
        print("  ", k, type(v).__name__, len(s), s[:200])
