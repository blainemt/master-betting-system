import json, glob, os
from collections import Counter

def load_jsonl(p):
    rows = []
    errs = 0
    with open(p) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                errs += 1
    return rows, errs

paths = [
    "/workspace/master-betting/data/real_kalshi_combos.jsonl",
    "/workspace/master-betting/data/real_kalshi_combos_backfill.jsonl",
    "/tmp/place_combo_cli_refusals.jsonl",
]
for p in paths:
    if not os.path.exists(p):
        print(f"MISSING: {p}")
        continue
    rows, errs = load_jsonl(p)
    print(f"\n=== {p} (n={len(rows)}, errs={errs}) ===")
    if not rows:
        continue
    keys = Counter()
    for r in rows:
        if isinstance(r, dict):
            keys.update(r.keys())
    print("top keys:", keys.most_common(45))
    for k in ("status", "action", "outcome", "kind", "type", "accepted", "declined", "ok", "placed", "live", "source", "mode", "event", "decision", "result", "reason", "refusal_reason"):
        vals = Counter(str(r.get(k)) for r in rows if isinstance(r, dict) and k in r)
        if vals:
            print(f"  {k}:", vals.most_common(12))
    for k in sorted(keys.keys()):
        if any(t in k.lower() for t in ("ts", "time", "date", "quote", "rfq", "bid", "ask", "leg", "price", "created", "maker", "creator", "slate", "receipt", "snap", "book", "reject", "declin", "refus", "accept")):
            cnt = sum(1 for r in rows if isinstance(r, dict) and r.get(k) not in (None, "", [], {}))
            if cnt > 0:
                sample = next(r[k] for r in rows if isinstance(r, dict) and r.get(k) not in (None, "", [], {}))
                stype = type(sample).__name__
                if isinstance(sample, list) and sample and isinstance(sample[0], dict):
                    srepr = f"len={len(sample)} item_keys={sorted(sample[0].keys())[:22]}"
                elif isinstance(sample, dict):
                    srepr = f"keys={sorted(sample.keys())[:25]}"
                else:
                    srepr = repr(sample)[:80]
                print(f"  field {k}: {cnt}/{len(rows)} ({stype}) {srepr}")

ls_files = sorted(glob.glob("/workspace/master-betting/data/live_snipe/combos_*.jsonl"))
print(f"\n=== data/live_snipe/combos_*.jsonl ({len(ls_files)} files) ===")
for p in ls_files:
    rows, errs = load_jsonl(p)
    keys = sorted(set(k for r in rows if isinstance(r, dict) for k in r.keys()))
    statuses = Counter(str(r.get("status") or r.get("action") or r.get("outcome") or r.get("accepted")) for r in rows if isinstance(r, dict))
    print(f"  {os.path.basename(p)}: n={len(rows)} errs={errs} keys={keys[:20]} statuses={statuses.most_common(5)}")

rb_files = sorted(glob.glob("/workspace/master-betting/data/real_bets/*.json"))
print(f"\n=== data/real_bets/*.json ({len(rb_files)} files) ===")
declined_files = [os.path.basename(p) for p in rb_files if any(w in os.path.basename(p).lower() for w in ("rfq", "declin", "refus", "quote", "reject", "fail", "abort", "skip"))]
print("rfq/declined/etc named files:", declined_files)
print("earliest 5:", [os.path.basename(p) for p in rb_files[:5]])
print("latest 5:", [os.path.basename(p) for p in rb_files[-5:]])

# Check /tmp and data/logs for quote/rfq/refusal files
for pat in ["/tmp/*rfq*", "/tmp/*combo*", "/tmp/*quote*", "/tmp/*place_combo*", "/workspace/master-betting/data/logs/*rfq*", "/workspace/master-betting/data/logs/*combo*", "/workspace/master-betting/data/logs/*quote*"]:
    hits = sorted(glob.glob(pat))
    if hits:
        print(f"glob {pat}: {hits[:20]} (total {len(hits)})")

# Check scripts/place_combo.py and any other script for quote logging targets
print("\n=== grep for declined/rejected quote files in repo (non-research) ===")
