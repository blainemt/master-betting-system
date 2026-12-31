"""Red-team ladder audit: reads data/real_kalshi_combos.jsonl (plain read) and reports, per slate,
rung label vs posted/filled multiple, payout inversions across rungs, identical/near-duplicate leg sets,
stake overruns, audit verdicts at placement, and fill/fair. Usage: python3 ladder_audit.py 2026-12-30"""
import json, sys, itertools, statistics
day = sys.argv[1] if len(sys.argv) > 1 else "2026-12-30"
fills = []
for line in open("data/real_kalshi_combos.jsonl"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get("slate_date") == day and r.get("event") == "combo_fill" and r.get("placed"):
        fills.append(r)
def legs(r):
    return frozenset((x.get("market_ticker") or x.get("ticker"), x.get("side")) for x in r.get("legs") or [])
print(f"slate {day}: {len(fills)} combo fills, staked ${sum(r.get('stake') or 0 for r in fills):.2f}")
far = [r for r in fills if r.get("target_multiple") and r.get("posted_mult") is not None and r["target_multiple"] >= 25 and r["posted_mult"] < 0.5 * r["target_multiple"]]
print(f"posted < 50% of rung target: {len(far)}/{len(fills)}")
ratios = [r["posted_mult"] / r["target_multiple"] for r in fills if r.get("target_multiple") and r.get("posted_mult") is not None]
if ratios:
    print(f"posted/target ratio: median {statistics.median(ratios):.3f}, min {min(ratios):.4f}, max {max(ratios):.3f}")
big = [r for r in fills if (r.get("target_multiple") or 0) >= 500]
print("500x/1000x rungs:", [(r["tag"], r.get("posted_mult"), r.get("filled_mult")) for r in big])
ff = [r["fill_to_fair"] for r in fills if r.get("fill_to_fair") is not None]
print(f"fill_to_fair: n={len(ff)} median {statistics.median(ff):.3f}, below 0.85: {sum(1 for x in ff if x < 0.85)}")
over = [(r["tag"], r.get("requested_stake"), r.get("stake")) for r in fills if r.get("requested_stake") and (r.get("stake") or 0) > r["requested_stake"] * 1.02]
print("stake > requested*1.02:", over)
print("audit verdicts:", {v: sum(1 for r in fills if str(r.get("prebet_audit_verdict")) == v) for v in sorted({str(r.get("prebet_audit_verdict")) for r in fills})})
print("identical leg sets:")
for a, b in itertools.combinations(fills, 2):
    if legs(a) and legs(a) == legs(b):
        print(f"  {a['tag']} == {b['tag']} ({len(legs(a))} legs) posted {a.get('posted_mult')} / {b.get('posted_mult')}")
print("near-duplicates (>=80% of smaller set shared, not identical):")
for a, b in itertools.combinations(fills, 2):
    A, B = legs(a), legs(b)
    if A and B and A != B:
        sh = len(A & B)
        if sh / min(len(A), len(B)) >= 0.8:
            print(f"  {a['tag']} ~ {b['tag']}: shared {sh} of {len(A)}/{len(B)}")
print("payout inversions within a wave (higher rung label posted lower multiple than a lower rung placed within 30 min):")
from datetime import datetime
def ts(r): return datetime.fromisoformat(r["ts_pt"])
for a, b in itertools.permutations(fills, 2):
    ta, tb = a.get("target_multiple") or 0, b.get("target_multiple") or 0
    if ta < tb and a.get("posted_mult") is not None and b.get("posted_mult") is not None and b["posted_mult"] < a["posted_mult"] and abs((ts(a) - ts(b)).total_seconds()) <= 1800:
        print(f"  {b['tag']} (target {tb:g}, posted {b['posted_mult']}) < {a['tag']} (target {ta:g}, posted {a['posted_mult']})")
