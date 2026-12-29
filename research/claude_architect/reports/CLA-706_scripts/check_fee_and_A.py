"""Cross-check t640 P and A against the ledger's chosen quote and posted multiple (read-only)."""
import json
import statistics as st

R = "/workspace/master-betting/research/claude_architect/reports"
tk = {}
for line in open(f"{R}/CLA-640_scripts/t640.jsonl"):
    r = json.loads(line)
    tk.setdefault(r["tk"], r)
rows = []
for line in open("/workspace/master-betting/data/real_kalshi_combos.jsonl"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get("event") not in ("combo_fill", "accept_fill"):
        continue
    t = r.get("ticker") or r.get("mve") or r.get("market_ticker")
    if t not in tk:
        continue
    cq = r.get("chosen_quote")
    if not isinstance(cq, dict) or not cq.get("no_bid_dollars"):
        continue
    q = 1 - float(cq["no_bid_dollars"])
    pm = r.get("posted_mult")
    try:
        pm = float(pm)
    except Exception:
        pm = None
    x = tk[t]
    rows.append({"d": x["d"], "post_t640": round(1 / x["A"], 1), "post_ledger": pm, "P_t640": x["P"], "quote": q,
                 "P_over_quote": x["P"] / q, "quote_over_A": q * (1 / x["A"]),
                 "quote_over_Aledger": q * pm if pm else None})
print(len(rows))
print("median P/quote (fee+slippage)", round(st.median(r["P_over_quote"] for r in rows), 4))
print("median posted ratio ledger/t640", round(st.median(r["post_ledger"] / r["post_t640"] for r in rows if r["post_ledger"]), 4))
for band, lo, hi in (("<30", 0, 30), ("30-300", 30, 300), ("300+", 300, 1e9)):
    sub = [r for r in rows if lo <= r["post_t640"] < hi]
    if sub:
        print(band, len(sub), "quote/A(t640)", round(st.median(r["quote_over_A"] for r in sub), 3),
              "quote/A(ledger)", round(st.median(r["quote_over_Aledger"] for r in sub if r["quote_over_Aledger"]), 3),
              "P/A", round(st.median(r["P_t640"] * r["post_t640"] for r in sub), 3))
for r in rows[:8]:
    print(r)
