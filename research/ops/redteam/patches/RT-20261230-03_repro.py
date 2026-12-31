"""Repro RT-20261230-03: requote loop early-accepts on the pre-fee quote fill_over_fair >= 0.85,
while the all-in fill_to_fair (after fees) lands below 0.85. Read-only plain-file read."""
import json, sys, statistics
day = sys.argv[1] if len(sys.argv) > 1 else "2026-12-30"
rows = []
for line in open("data/real_kalshi_combos.jsonl"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get("slate_date") == day and r.get("event") == "combo_fill" and r.get("placed"):
        rows.append(r)
ea = [r for r in rows if r.get("requote_stop_reason") == "early_accept_fill_fair"]
bad = [r for r in ea if (r.get("fill_to_fair") or 1) < 0.85]
gaps = [(r.get("chosen_quote_summary") or {}).get("fill_over_fair", 0) - (r.get("fill_to_fair") or 0) for r in rows
        if (r.get("chosen_quote_summary") or {}).get("fill_over_fair") is not None and r.get("fill_to_fair") is not None]
print(f"slate {day}: fills={len(rows)} early_accept_fill_fair={len(ea)} of which all-in fill_to_fair<0.85: {len(bad)}")
for r in bad:
    c = r.get("chosen_quote_summary") or {}
    print(f"  {r['tag']:26s} quote fill_over_fair={c.get('fill_over_fair')} all-in fill_to_fair={r.get('fill_to_fair')} fee=${r.get('fee')} stake=${r.get('stake')}")
print(f"median gap quote fill_over_fair - all-in fill_to_fair: {statistics.median(gaps):.4f} (n={len(gaps)})")
below = [r for r in rows if (r.get("fill_to_fair") or 1) < 0.85]
st = sum(r["stake"] for r in rows)
ev = sum(r["stake"] * (1 - r["fill_to_fair"]) for r in rows if r.get("fill_to_fair") is not None)
print(f"all-in fill_to_fair < 0.85: {len(below)}/{len(rows)}; staked ${st:.2f}; EV given up vs fair (if legs fair at asks) ${ev:.2f}")
