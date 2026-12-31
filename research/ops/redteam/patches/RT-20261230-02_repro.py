"""Repro RT-20261230-02: the BUG-32 duplicate guard matches exact leg sets only, so near-duplicate
rungs (>=80% overlap) pass. Read-only: reads data/real_kalshi_combos.jsonl as a plain file.

Usage: python3 RT-20261230-02_repro.py [placer_source]
  default placer_source = research/live_snipe/fast_parlay_placer.py (current, tracked)
  pass a patched copy to show the proposed check_near_duplicate catches the pairs.
"""
import importlib.util, json, sys, itertools
src = sys.argv[1] if len(sys.argv) > 1 else "research/live_snipe/fast_parlay_placer.py"
sys.path.insert(0, ".")
spec = importlib.util.spec_from_file_location("fpp_under_test", src)
fpp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fpp)

fills = {}
for line in open("data/real_kalshi_combos.jsonl"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get("slate_date") == "2026-12-30" and r.get("event") == "combo_fill" and r.get("placed"):
        fills[r["tag"]] = r

def overlap(a, b):
    A, B = set(fpp.combo_leg_set(a["legs"])), set(fpp.combo_leg_set(b["legs"]))
    return len(A & B) / min(len(A), len(B)), A == B

has_near = hasattr(fpp.ComboRegistry, "check_near_duplicate")
print("placer source:", src, "| has check_near_duplicate:", has_near)
exact_caught = near_pairs = near_caught = 0
for ta, tb in itertools.combinations(sorted(fills, key=lambda t: fills[t]["ts_pt"]), 2):
    a, b = fills[ta], fills[tb]
    frac, same = overlap(a, b)
    if frac < 0.80:
        continue
    # registry seeded with the earlier ticket as already bought today
    led = {"tickers": {}, "leg_sets": {fpp.combo_leg_set(a["legs"]): ta}, "fill_ids": {}, "order_ids": {}}
    reg = fpp.ComboRegistry(led)
    exact = reg.check_legs(tb, b["legs"])
    near = reg.check_near_duplicate(tb, b["legs"]) if has_near else None
    if same:
        exact_caught += bool(exact)
        kind = "IDENTICAL"
    else:
        near_pairs += 1
        near_caught += bool(near)
        kind = "NEAR"
    print(f"  {kind:9s} {ta:26s} -> {tb:26s} overlap={frac:.3f} exact_guard={'HIT' if exact else 'miss'} near_guard={'-' if not has_near else ('HIT' if near else 'miss')}")
print(f"identical pairs caught by exact guard: {exact_caught}; near-duplicate pairs: {near_pairs}, caught by near guard: {near_caught}")
