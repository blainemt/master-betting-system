import json, glob, os
from collections import Counter

# 1. Inspect leg dicts + quote fields in real_bets/*.json
print("=== REAL_BETS DETAILED ===")
rb_files = sorted(glob.glob("/workspace/master-betting/data/real_bets/*.json"))
leg_key_combos = Counter()
file_ts_keys = Counter()
all_quote_files = []
skipped_quote_files = []
declined_like = []
for p in rb_files:
    bn = os.path.basename(p)
    try:
        d = json.load(open(p))
    except Exception:
        continue
    if not isinstance(d, dict):
        continue
    for k in d.keys():
        if any(w in k.lower() for w in ("ts", "time", "date", "at", "snap")):
            if d[k] not in (None, "", [], {}):
                file_ts_keys[k] += 1
    if d.get("all_quotes") or d.get("quotes") or d.get("rfq_attempts"):
        all_quote_files.append((bn, len(d.get("all_quotes") or d.get("quotes") or []), len(d.get("rfq_attempts") or [])))
    if d.get("skipped_quotes"):
        skipped_quote_files.append((bn, len(d.get("skipped_quotes") or [])))
    st = str(d.get("status", "")).lower()
    dec = str(d.get("decision", "")).lower()
    if any(w in st or w in dec or w in bn.lower() for w in ("declin", "reject", "refus", "cancel", "skip", "abort", "no_fill")):
        declined_like.append((bn, d.get("status"), d.get("decision"), bool(d.get("rfq") or d.get("rfq_id"))))
    legs = d.get("legs")
    if isinstance(legs, list) and legs and isinstance(legs[0], dict):
        lk = tuple(sorted(k for k in legs[0].keys() if any(w in k.lower() for w in ("bid", "ask", "mid", "ts", "time", "age", "quote", "snap", "live", "pregame", "in_game", "game", "start", "tip"))))
        if lk:
            leg_key_combos[lk] += 1

print("all_quotes/quotes/rfq_attempts files:", len(all_quote_files), all_quote_files[:15])
print("skipped_quotes files:", len(skipped_quote_files), skipped_quote_files[:15])
print("declined_like files:", len(declined_like), declined_like[:15])
print("top file ts keys:", file_ts_keys.most_common(25))
print("top leg key combos (filtered):", leg_key_combos.most_common(12))

# Sample one recent real_bets file with leg_bid_ask AND leg_ts
for p in reversed(rb_files):
    try:
        d = json.load(open(p))
    except Exception:
        continue
    if not isinstance(d, dict): continue
    legs = d.get("legs")
    if isinstance(legs, list) and legs and isinstance(legs[0], dict):
        lk = legs[0].keys()
        if any("bid" in k.lower() for k in lk) and any("ask" in k.lower() for k in lk) and any("ts" in k.lower() or "time" in k.lower() for k in lk):
            print("\nSample real_bets with leg bid+ask+ts:", os.path.basename(p))
            print("  top keys:", sorted(d.keys())[:35])
            print("  chosen_quote/quote:", type(d.get("chosen_quote") or d.get("quote")).__name__, str(d.get("chosen_quote") or d.get("quote"))[:250])
            print("  leg[0]:", json.dumps(legs[0], default=str)[:400])
            break

# 2. Sample one recent 2026-12-26 real_bets file
for p in rb_files:
    if "2026-12-26_D26LATE_PROT_100X" in p:
        d = json.load(open(p))
        print("\nSample 2026-12-26_D26LATE_PROT_100X.json:")
        print("  top keys:", sorted(d.keys())[:45])
        if d.get("legs"):
            print("  leg[0] keys:", sorted(d["legs"][0].keys()))
            print("  leg[0]:", json.dumps(d["legs"][0], default=str)[:400])
        break

# 3. Inspect live_snipe sample rows with quote/rfq
print("\n=== LIVE_SNIPE SAMPLES ===")
for bn in ["combos_2026-10-21.jsonl", "combos_2026-10-29.jsonl", "combos_2026-10-30.jsonl", "combos_2026-11-02_k3.jsonl"]:
    p = f"/workspace/master-betting/data/live_snipe/{bn}"
    rows = [json.loads(l) for l in open(p) if l.strip()]
    q_rows = [r for r in rows if r.get("stage") in ("quote", "quote_only", "quote_gate")]
    print(f"  {bn}: total={len(rows)}, quote_stages={len(q_rows)}")
    if q_rows:
        print("    sample quote_stage:", json.dumps(q_rows[0], default=str)[:320])
    elif rows:
        print("    sample row[0]:", json.dumps(rows[0], default=str)[:320])

# 4. Inspect real_kalshi_combos.jsonl rows with all_quotes / quotes / skipped_quotes / rfq_attempts
print("\n=== REAL_KALSHI_COMBOS QUOTE ARRAYS ===")
rc = [json.loads(l) for l in open("/workspace/master-betting/data/real_kalshi_combos.jsonl") if l.strip()]
for field in ("all_quotes", "quotes", "skipped_quotes", "rfq_attempts", "chosen_quote"):
    hits = [r for r in rc if r.get(field)]
    print(f"  field {field}: {len(hits)} rows")
    if hits and field != "chosen_quote":
        print(f"    sample tags: {[h.get('tag') or h.get('ref_id') for h in hits[:10]]}")
# Check if any real_kalshi_combos rows have status declined/rejected/not placed
non_fill_events = Counter()
for r in rc:
    if r.get("rfq_id") or r.get("rfq") or r.get("chosen_quote") or r.get("quote_id"):
        non_fill_events[(r.get("event"), r.get("decision"), r.get("placed"), r.get("status"))] += 1
print("  rows with rfq/quote grouped by (event, decision, placed, status):", non_fill_events.most_common(20))

# 5. Check real_kalshi_combos.jsonl leg keys on rows with chosen_quote
leg_has_ba = 0
leg_has_ts = 0
chosen_total = 0
for r in rc:
    if r.get("chosen_quote"):
        chosen_total += 1
        legs = r.get("legs")
        if isinstance(legs, list) and legs and isinstance(legs[0], dict):
            all_lk = set().union(*(x.keys() for x in legs if isinstance(x, dict)))
            if any("bid" in k.lower() for k in all_lk) and any("ask" in k.lower() for k in all_lk):
                leg_has_ba += 1
            if any(w in k.lower() for k in all_lk for w in ("ts", "time", "captured", "snap")):
                leg_has_ts += 1
print(f"  real_kalshi_combos with chosen_quote={chosen_total}, leg_bid_ask={leg_has_ba}, leg_ts={leg_has_ts}")
# Print sample leg keys from chosen_quote rows
sample_leg_keys = Counter()
for r in rc:
    if r.get("chosen_quote") and isinstance(r.get("legs"), list) and r["legs"] and isinstance(r["legs"][0], dict):
        sample_leg_keys[tuple(sorted(r["legs"][0].keys()))] += 1
print("  top leg schemas in chosen_quote rows:", sample_leg_keys.most_common(6))
