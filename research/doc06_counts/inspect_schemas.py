import json, glob, os
from collections import Counter

def load_jsonl(p):
    rows = []
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows

# 1. Full live_snipe summary
print("=== LIVE_SNIPE ===")
for p in sorted(glob.glob("/workspace/master-betting/data/live_snipe/combos_*.jsonl")):
    rows = load_jsonl(p)
    stages = Counter(str(r.get("stage")) for r in rows)
    has_q = sum(1 for r in rows if r.get("quote"))
    has_rfq = sum(1 for r in rows if r.get("rfq"))
    has_ord = sum(1 for r in rows if r.get("order_id"))
    print(f"{os.path.basename(p)}: n={len(rows)} stages={dict(stages)} quote={has_q} rfq={has_rfq} order_id={has_ord}")
    if rows:
        r0 = rows[0]
        print("  sample keys:", sorted(r0.keys()))
        if r0.get("quote"):
            print("  quote keys:", sorted(r0["quote"].keys()) if isinstance(r0["quote"], dict) else type(r0["quote"]))
        if r0.get("rfq"):
            print("  rfq keys:", sorted(r0["rfq"].keys()) if isinstance(r0["rfq"], dict) else type(r0["rfq"]))
        for lk in ("legs", "leg_quotes", "legs_file", "market_quotes"):
            if lk in r0:
                print(f"  {lk}:", type(r0[lk]).__name__, repr(r0[lk])[:140])

# 2. real_kalshi_combos.jsonl — all quote/rfq/leg/time keys
print("\n=== REAL_KALSHI_COMBOS.JSONL ===")
rc = load_jsonl("/workspace/master-betting/data/real_kalshi_combos.jsonl")
events = Counter(str(r.get("event")) for r in rc)
print("event counts:", events.most_common(30))
row_types = Counter(str(r.get("row_type")) for r in rc)
print("row_type counts:", row_types.most_common(20))
all_keys = Counter()
for r in rc: all_keys.update(r.keys())
print("quote/rfq/leg/ts keys:")
for k in sorted(all_keys):
    kl = k.lower()
    if any(w in kl for w in ("quote", "rfq", "bid", "ask", "leg", "age", "ts", "placed", "accepted", "declin", "reject", "refus", "maker", "creator", "snap", "pregame", "live")):
        sample = next((r[k] for r in rc if r.get(k) not in (None, "", [], {})), None)
        s = ""
        if isinstance(sample, list) and sample and isinstance(sample[0], dict):
            s = f"list[{len(sample)}] keys={sorted(sample[0].keys())[:25]}"
        elif isinstance(sample, dict):
            s = f"dict keys={sorted(sample.keys())[:25]}"
        else:
            s = repr(sample)[:80]
        print(f"  {k}: {all_keys[k]}  sample={s}")

# 3. real_kalshi_combos_backfill.jsonl
print("\n=== REAL_KALSHI_COMBOS_BACKFILL.JSONL ===")
bf = load_jsonl("/workspace/master-betting/data/real_kalshi_combos_backfill.jsonl")
print("n=", len(bf))
bf_keys = Counter()
for r in bf: bf_keys.update(r.keys())
print("keys:", bf_keys.most_common(30))
print("events:", Counter(str(r.get("event")) for r in bf).most_common(10))

# 4. /tmp/place_combo_cli_refusals.jsonl
print("\n=== /tmp/place_combo_cli_refusals.jsonl ===")
if os.path.exists("/tmp/place_combo_cli_refusals.jsonl"):
    cr = load_jsonl("/tmp/place_combo_cli_refusals.jsonl")
    print("n=", len(cr))
    if cr:
        print("keys:", sorted(set(k for r in cr for k in r.keys())))
        print("stages/reasons:", Counter(str(r.get("stage") or r.get("reason") or r.get("reasons"))[:60] for r in cr).most_common(10))

# 5. real_bets sample of declined file + count of files with quotes / legs / bid / ask
print("\n=== REAL_BETS SCAN ===")
rb_files = sorted(glob.glob("/workspace/master-betting/data/real_bets/*.json"))
has_all_quotes = 0
has_chosen_quote = 0
has_rfq = 0
has_leg_bid_ask = 0
has_quote_ts = 0
has_declined = 0
for p in rb_files:
    try:
        d = json.load(open(p))
    except Exception:
        continue
    if not isinstance(d, dict):
        continue
    if d.get("all_quotes") or d.get("quotes"): has_all_quotes += 1
    if d.get("chosen_quote") or d.get("quote"): has_chosen_quote += 1
    if d.get("rfq") or d.get("rfq_id"): has_rfq += 1
    if d.get("declined") or "declined" in str(d.get("status","")).lower() or "declined" in os.path.basename(p).lower(): has_declined += 1
    legs = d.get("legs")
    if isinstance(legs, list) and legs and isinstance(legs[0], dict):
        lk = set().union(*(x.keys() for x in legs if isinstance(x, dict)))
        if any("bid" in k.lower() for k in lk) and any("ask" in k.lower() for k in lk):
            has_leg_bid_ask += 1
        if any("ts" in k.lower() or "time" in k.lower() for k in lk):
            has_quote_ts += 1
print(f"files={len(rb_files)} all_quotes/quotes={has_all_quotes} chosen_quote/quote={has_chosen_quote} rfq={has_rfq} declined={has_declined} leg_bid_ask={has_leg_bid_ask} leg_ts={has_quote_ts}")

# Check declined file structure
dp = "/workspace/master-betting/data/real_bets/kalshi_nov27_T400_rfq_declined_2026-11-27.json"
if os.path.exists(dp):
    print("declined file keys:", sorted(json.load(open(dp)).keys()))
