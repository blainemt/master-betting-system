"""CLA-079 probe 7: inspect the high-keep long tickets (Dec 8-12) for stale-ask or in-game explanations."""
import json, sys, collections
path = sys.argv[1]
tags = set(sys.argv[2].split(","))
rows = [json.loads(l) for l in open(path) if l.strip()]
SKIP = ("legs", "order", "fills", "note", "chosen_quote", "all_quotes", "quote_polls", "pool_filter_drops", "inj_base", "build_env", "place_env", "recheck", "preflight", "pregame_check", "calibration", "gate", "approval", "per_ticker_spend_checks", "post_placement_verification", "protected_picks_legs", "skipped_quotes", "quotes", "games", "cash_after", "cash_before", "reused_legs")
for i, r in enumerate(rows):
    t = r.get("tag") or r.get("ticket_id")
    if t not in tags or "graded_at" in r or r.get("row_type"):
        continue
    if not isinstance(r.get("legs"), list):
        continue
    print("==== line", i + 1, t, r.get("source"))
    print(json.dumps({k: v for k, v in r.items() if k not in SKIP})[:1500])
    L = r["legs"]
    keys = collections.Counter()
    for l in L:
        if isinstance(l, dict):
            for k in l:
                if "ask" in k or "bid" in k or k in ("live", "is_live", "status", "quote_ts", "ts_quote", "tip", "start_time", "game_time_pt", "lead_h", "quote_age_s"):
                    keys[k] += 1
    print("  leg price/time keys:", dict(keys))
    for l in L[:3]:
        print("  leg:", json.dumps({k: v for k, v in l.items() if "ask" in k or "bid" in k or k in ("ticker", "side", "live", "is_live", "status", "quote_ts", "ts_quote", "tip", "start_time", "game_time_pt", "lead_h", "quote_age_s", "sport")})[:500])
    # compare ask fields
    for a, b in (("side_ask", "ask_at_place"), ("side_ask", "ask"), ("side_ask", "live_ask"), ("ask", "ask_at_place"), ("side_ask", "side_ask_topup")):
        pairs = [(l.get(a), l.get(b)) for l in L if isinstance(l, dict) and isinstance(l.get(a), (int, float)) and isinstance(l.get(b), (int, float))]
        if pairs:
            import math
            pa = math.exp(sum(math.log(x) for x, _ in pairs))
            pb = math.exp(sum(math.log(y) for _, y in pairs))
            print("  product %s = %.6g (1/x = %.1f) vs product %s = %.6g (1/x = %.1f) over %d legs" % (a, pa, 1 / pa, b, pb, 1 / pb, len(pairs)))
    sp = collections.Counter((l.get("sport") or (l.get("ticker") or l.get("market_ticker") or "")[:8]) for l in L if isinstance(l, dict))
    print("  sports:", dict(sp))
