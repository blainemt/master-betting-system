import json, urllib.request, urllib.parse, time, re, datetime

BASE = "https://api.elections.kalshi.com/trade-api/v2"
SERIES_5 = ["KXNBAPTSPROT", "KXNBAREBPROT", "KXNBAASTPROT", "KXNBA3PTPROT", "KXNBAPRAPROT"]
SERIES_ALL = SERIES_5 + ["KXNBABLKPROT", "KXNBASTLPROT"]

def get(url, retries=3):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bt05-probe/1.0"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 429 and i < retries - 1:
                time.sleep(1.5 * (i + 1))
                continue
            raise

# 1) Print exact raw schema of 1 HIST candlestick vs 1 LIVE candlestick for 26NOV04
tk = "KXNBAPTSPROT-26NOV04PHIDET-PHITMAXEY0-20"
s_ts, e_ts = 1793835000, 1793836200
hd = get(f"{BASE}/historical/markets/{tk}/candlesticks?start_ts={s_ts}&end_ts={e_ts}&period_interval=1")
ld = get(f"{BASE}/series/KXNBAPTSPROT/markets/{tk}/candlesticks?start_ts={s_ts}&end_ts={e_ts}&period_interval=1")
print("HIST RAW CANDLE:", json.dumps(hd["candlesticks"][-1] if hd.get("candlesticks") else None))
print("LIVE RAW CANDLE:", json.dumps(ld["candlesticks"][-1] if ld.get("candlesticks") else None))

# 2) Test batch /markets/candlesticks on pre-cutoff 26NOV04 market
q = urllib.parse.urlencode({
    "market_tickers": f"{tk},KXNBAPTS-26NOV04PHIDET-PHITMAXEY0-20",
    "start_ts": str(s_ts), "end_ts": str(e_ts), "period_interval": "1"
})
bd = get(f"{BASE}/markets/candlesticks?{q}")
print("BATCH pre-cutoff markets:", [(m.get("market_ticker"), len(m.get("candlesticks", []))) for m in bd.get("markets", [])])

# 3) Check earliest date across ALL pages of /historical/markets for KXNBAPTSPROT and KXNBAREBPROT
print("\n=== FULL HISTORICAL DATE RANGE ===")
for s in SERIES_ALL:
    cursor = ""
    n = 0
    min_open, min_et, max_open = "", "", ""
    # Extract distinct YYMMMDD
    dates = set()
    for _ in range(50):
        u = f"{BASE}/historical/markets?series_ticker={s}&limit=1000" + (f"&cursor={cursor}" if cursor else "")
        d = get(u)
        ms = d.get("markets", [])
        for m in ms:
            if not m.get("ticker", "").startswith(s + "-"):
                continue
            n += 1
            et = m.get("event_ticker", "")
            dm = re.search(r"-(\d{2}[A-Z]{3}\d{2})", et)
            if dm:
                dates.add(dm.group(1))
            ot = m.get("open_time", "")
            if ot and (not min_open or ot < min_open):
                min_open, min_et = ot, et
            if ot and (not max_open or ot > max_open):
                max_open = ot
        cursor = d.get("cursor") or ""
        if not cursor or not ms:
            break
    print(f"{s}: hist_n={n} min_open={min_open} ({min_et}) max_open={max_open} n_dates={len(dates)} dates={sorted(dates)[:10]}..{sorted(dates)[-3:]}")

# 4) Also check /events for earliest NBA PROT date (live + status=settled)
print("\n=== /markets?status=settled count on 26NOV04 via ticker ===")
d_nov04 = get(f"{BASE}/markets?event_ticker=KXNBAPTSPROT-26NOV04PHIDET&limit=1000")
print("26NOV04PHIDET live markets:", len(d_nov04.get("markets", [])))
d_nov03 = get(f"{BASE}/markets?series_ticker=KXNBAPTSPROT&min_close_ts=1793664000&max_close_ts=1793750400&limit=100")
print("26NOV03 window close_ts markets:", len(d_nov03.get("markets", [])), [m["event_ticker"] for m in d_nov03.get("markets", [])[:3]])
d_nov02 = get(f"{BASE}/historical/markets?series_ticker=KXNBAPTSPROT&limit=1000")
nov_pre4 = [m["event_ticker"] for m in d_nov02.get("markets", []) if "26OCT" in m.get("event_ticker","") or "26NOV01" in m.get("event_ticker","") or "26NOV02" in m.get("event_ticker","") or "26NOV03" in m.get("event_ticker","")]
print("pre-Nov4 in first 1000 hist:", len(nov_pre4), set(nov_pre4))
