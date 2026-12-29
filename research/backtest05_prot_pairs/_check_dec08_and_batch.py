import json, urllib.request, urllib.parse, time, re, datetime
from collections import defaultdict

BASE = "https://api.elections.kalshi.com/trade-api/v2"
SERIES_5 = ["KXNBAPTSPROT", "KXNBAREBPROT", "KXNBAASTPROT", "KXNBA3PTPROT", "KXNBAPRAPROT"]
SERIES_UNPAIRED = ["KXNBABLKPROT", "KXNBASTLPROT"]
SERIES_ALL = SERIES_5 + SERIES_UNPAIRED
MONTHS = {"JAN":1,"FEB":2,"MAR":3,"APR":4,"MAY":5,"JUN":6,"JUL":7,"AUG":8,"SEP":9,"OCT":10,"NOV":11,"DEC":12}

def get(url, retries=4):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bt05-probe/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            body = ""
            try: body = e.read().decode()[:200]
            except: pass
            if e.code == 429 and i < retries - 1:
                time.sleep(1.5 * (i + 1))
                continue
            raise RuntimeError(f"HTTP {e.code} {url[:120]} :: {body}")

def parse_code_date(et):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})([A-Z]+)$", et)
    if not m:
        return None, None
    yy, mmm, dd, match = m.groups()
    if mmm not in MONTHS:
        return None, None
    return f"20{yy}-{MONTHS[mmm]:02d}-{int(dd):02d}", f"{yy}{mmm}{dd}{match}"

# 1) Check why MEMCCOWARD23-1 on Dec 8 had 0 candles in [T-7h, T-60m]
dm = get(f"{BASE}/markets/KXNBA3PTPROT-26DEC08SASMEM-MEMCCOWARD23-1")
mk = dm.get("market", {})
print("MEMCCOWARD23-1 meta:", {k: mk.get(k) for k in ("ticker","status","open_time","close_time","volume_fp","open_interest_fp")})
# Also test another Dec 8 market (e.g. a PTS/3PT star player in SASMEM)
ev_d = get(f"{BASE}/markets?event_ticker=KXNBA3PTPROT-26DEC08SASMEM&limit=20")
for cand in ev_d.get("markets", [])[:5]:
    tk = cand["ticker"]
    ot = cand.get("open_time", "")
    # T-60m for 2026-12-09T02:30Z is 2026-12-09T01:30Z = 1796779800
    t60 = int(datetime.datetime.fromisoformat("2026-12-09T01:30:00+00:00").timestamp())
    cd = get(f"{BASE}/series/KXNBA3PTPROT/markets/{tk}/candlesticks?start_ts={t60-6*3600}&end_ts={t60}&period_interval=1")
    cs = cd.get("candlesticks", [])
    if cs:
        k = cs[-1]
        rtk = "KXNBA3PT" + tk[len("KXNBA3PTPROT"):]
        rcd = get(f"{BASE}/series/KXNBA3PT/markets/{rtk}/candlesticks?start_ts={t60-6*3600}&end_ts={t60}&period_interval=1")
        rcs = rcd.get("candlesticks", [])
        rk = rcs[-1] if rcs else None
        print(f"DEC08 ALT PAIR: {tk} open={ot} n={len(cs)} age_min={(t60-k['end_period_ts'])/60:.1f} bid={k.get('yes_bid',{}).get('close_dollars')} ask={k.get('yes_ask',{}).get('close_dollars')} vol={k.get('volume_fp')}")
        if rk:
            print(f"  REG: {rtk} n={len(rcs)} age_min={(t60-rk['end_period_ts'])/60:.1f} bid={rk.get('yes_bid',{}).get('close_dollars')} ask={rk.get('yes_ask',{}).get('close_dollars')} vol={rk.get('volume_fp')}")
        break

# 2) Check exact batch error / candle limit on /markets/candlesticks
d_s = get(f"{BASE}/markets?series_ticker=KXNBAPTSPROT&status=settled&limit=100")
tks = [m["ticker"] for m in d_s.get("markets", [])]
t0 = int(time.time()) - 86400 * 3
for bn, win in [(100, 3600), (100, 5400), (100, 7200), (50, 7200), (100, 10800)]:
    q = urllib.parse.urlencode({"market_tickers": ",".join(tks[:bn]), "start_ts": str(t0), "end_ts": str(t0+win), "period_interval": "1"})
    try:
        bd = get(f"{BASE}/markets/candlesticks?{q}")
        print(f"batch={bn} win_min={win//60}: OK ({len(bd.get('markets', []))} mkts)")
    except Exception as e:
        print(f"batch={bn} win_min={win//60}: {str(e)[:140]}")

# 3) Check live /markets/candlesticks batch works for 26DEC21-25 actual slate window!
# Test on 100 settled KXNBAPTSPROT-26DEC22 tickers using real 26DEC22 t60 window
print("\n=== TEST 100-TICKER REAL 60-MIN WINDOW ===")
d22 = get(f"{BASE}/markets?event_ticker=KXNBAPTSPROT-26DEC22DALGSW&limit=200")
t22 = [m["ticker"] for m in d22.get("markets", [])][:100]
t60_22 = int(datetime.datetime.fromisoformat("2026-12-23T02:30:00+00:00").timestamp())
ts0 = time.time()
q = urllib.parse.urlencode({"market_tickers": ",".join(t22), "start_ts": str(t60_22 - 3600), "end_ts": str(t60_22), "period_interval": "1"})
bd = get(f"{BASE}/markets/candlesticks?{q}")
dt = time.time() - ts0
with_ba = 0
in_80_97 = 0
for m in bd.get("markets", []):
    cs = [c for c in m.get("candlesticks", []) if (c.get("end_period_ts") or 0) <= t60_22]
    cs_ba = [c for c in cs if (c.get("yes_bid") or {}).get("close_dollars") is not None and (c.get("yes_ask") or {}).get("close_dollars") is not None]
    if cs_ba:
        with_ba += 1
        ask = float(cs_ba[-1]["yes_ask"]["close_dollars"])
        if 0.80 <= ask <= 0.97:
            in_80_97 += 1
print(f"DALGSW KXNBAPTSPROT: n={len(t22)} fetched={len(bd.get('markets', []))} time={dt:.2f}s with_ba_60m={with_ba} ask_80_97={in_80_97}")
