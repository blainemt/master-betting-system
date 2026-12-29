
import json, time, urllib.request, urllib.parse
from pathlib import Path
from collections import Counter

out_dir = Path("/workspace/master-betting/research/claude_architect/c5_v3_discovery")
target_list = json.loads((out_dir / "discovery_tickers_le_2026_12_26.json").read_text())
targets = set(target_list)
print(f"TARGETS (<=2026-12-26 ONLY): {len(targets)}")

SERIES = [
    "KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL", "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT",
    "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL",
    "KXNHLGAME", "KXNHLPTS", "KXNHLSPREAD", "KXNHLTOTAL",
]

# Strictly bound close window: 2026-12-02 00:00Z .. 2026-12-27 12:00Z (keep ONLY tickers in targets!)
MIN_TS = 1796169600  # 2026-12-02T00:00:00Z
MAX_TS = 1798372800  # 2026-12-27T12:00:00Z
KALSHI = "https://api.elections.kalshi.com/trade-api/v2/markets"
UA = "c5-v3-discovery/1.0 (paper research; public GET only)"

def get_json(params):
    url = KALSHI + "?" + urllib.parse.urlencode(params)
    for k in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read())
        except Exception as e:
            if k == 3: raise
            time.sleep(1.5 * (2 ** k))

found = {}
t0 = time.time()
reqs = 0
for s in SERIES:
    cursor = None
    s_hit = 0
    while True:
        p = {"limit": 1000, "series_ticker": s, "status": "settled", "min_close_ts": MIN_TS, "max_close_ts": MAX_TS}
        if cursor: p["cursor"] = cursor
        j = get_json(p); reqs += 1
        ms = j.get("markets", [])
        for m in ms:
            tk = m.get("ticker")
            if tk in targets:
                found[tk] = {
                    "ticker": tk,
                    "series": s,
                    "status": m.get("status"),
                    "result": m.get("result"),
                    "settlement_value_dollars": m.get("settlement_value_dollars"),
                    "settlement_value": m.get("settlement_value"),
                    "fee_type": m.get("fee_type"),
                    "fee_multiplier": m.get("fee_multiplier"),
                    "expiration_value": m.get("expiration_value"),
                    "close_time": m.get("close_time"),
                }
                s_hit += 1
        cursor = j.get("cursor")
        if not cursor or not ms:
            break
        time.sleep(0.08)
    print(f"  {s:16s}: matched {s_hit:6d} (total {len(found):6d}/{len(targets)}, reqs={reqs}, {time.time()-t0:.1f}s)")

# Fallback for any target ticker not yet returned by series+status=settled
missing = sorted(targets - set(found.keys()))
print(f"MISSING_AFTER_SERIES_SCAN: {len(missing)}")
for i in range(0, len(missing), 100):
    chunk = missing[i:i+100]
    j = get_json({"tickers": ",".join(chunk), "limit": 200}); reqs += 1
    for m in j.get("markets", []):
        tk = m.get("ticker")
        if tk in targets:
            found[tk] = {
                "ticker": tk,
                "series": m.get("event_ticker","").split("-")[0],
                "status": m.get("status"),
                "result": m.get("result"),
                "settlement_value_dollars": m.get("settlement_value_dollars"),
                "settlement_value": m.get("settlement_value"),
                "fee_type": m.get("fee_type"),
                "fee_multiplier": m.get("fee_multiplier"),
                "expiration_value": m.get("expiration_value"),
                "close_time": m.get("close_time"),
            }
    time.sleep(0.08)

still_missing = len(targets - set(found.keys()))
# Verify strict target membership (zero unexpected tickers!)
assert set(found.keys()).issubset(targets)

out_path = out_dir / "settlements_le_2026_12_26.jsonl"
with open(out_path, "w") as fh:
    for tk in sorted(found.keys()):
        fh.write(json.dumps(found[tk]) + "\n")

print(f"DONE in {time.time()-t0:.1f}s, reqs={reqs}, saved={len(found)}, still_missing={still_missing}")
print("STATUS_COUNTS:", Counter(r["status"] for r in found.values()))
print("RESULT_COUNTS:", Counter(r["result"] for r in found.values()))
print("NON_STD_FEE:", Counter((r["fee_type"], r["fee_multiplier"]) for r in found.values()))
scalars = [r for r in found.values() if r["result"] == "scalar" or (r["settlement_value_dollars"] not in (None, "0.0000", "1.0000", "0", "1"))]
print("SCALAR_OR_FRAC_COUNT:", len(scalars))
if scalars:
    print("SCALAR_BY_SERIES:", Counter(r["series"] for r in scalars))
    print("SCALAR_SAMPLE:", scalars[:5])
