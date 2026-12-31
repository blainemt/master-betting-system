"""Repro RT-20261230-01: ladder rungs filled far below their labels, inverted vs lower rungs, and
higher rungs built with fewer legs. Read-only plain-file read of data/real_kalshi_combos.jsonl."""
import json, sys
day = sys.argv[1] if len(sys.argv) > 1 else "2026-12-30"
rows = []
for line in open("data/real_kalshi_combos.jsonl"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get("slate_date") == day and r.get("event") == "combo_fill" and r.get("placed"):
        rows.append(r)
rows.sort(key=lambda r: r["ts_pt"])
print(f"{'tag':28s} {'time':8s} {'target':>6s} {'posted':>7s} {'filled':>7s} {'legs':>4s} {'p/t':>6s} inversion_outcome")
far = 0
for r in rows:
    t, p = r.get("target_multiple"), r.get("posted_mult")
    ratio = p / t if t and p is not None else float("nan")
    if t and t >= 25 and p is not None and p < 0.5 * t:
        far += 1
    inv = (r.get("ladder_inversion_rebuild") or {}).get("outcome", "")
    print(f"{r['tag']:28s} {r['ts_pt'][11:19]:8s} {t or 0:6g} {p if p is not None else float('nan'):7.2f} {r.get('filled_mult') or float('nan'):7.2f} {r.get('n_legs') or 0:4d} {ratio:6.3f} {inv}")
print(f"\nrungs with posted < 50% of target: {far}/{len(rows)}")
inv_unres = [r["tag"] for r in rows if (r.get("ladder_inversion_rebuild") or {}).get("resolved") is False]
print("inversion detected but unresolved, filled anyway:", inv_unres)
