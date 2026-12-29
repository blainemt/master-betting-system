import json, urllib.request, urllib.parse, time, datetime

BASE = "https://api.elections.kalshi.com/trade-api/v2"
SERIES_5 = ["KXNBAPTSPROT", "KXNBAREBPROT", "KXNBAASTPROT", "KXNBA3PTPROT", "KXNBAPRAPROT"]
SERIES_ALL = SERIES_5 + ["KXNBABLKPROT", "KXNBASTLPROT"]

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "bt05-probe/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())

print("=== HISTORICAL MARKETS CHECK (single page + check ticker prefix) ===")
for s in SERIES_ALL:
    # Check if /historical/markets actually honors series_ticker or ignores it
    hd = get(f"{BASE}/historical/markets?series_ticker={s}&limit=10")
    ms = hd.get("markets", [])
    sample_tks = [m.get("ticker", "") for m in ms[:3]]
    matched = sum(1 for m in ms if m.get("ticker", "").startswith(s + "-"))
    print(f"{s}: returned={len(ms)} matched_prefix={matched} sample_tks={sample_tks}")

print("\n=== CHECK EARLIEST LIVE MARKETS (26NOV04) IN HISTORICAL CANDLESTICK ENDPOINT ===")
# Earlier probe found min_open=2026-11-04T00:11:30Z (KXNBAPTSPROT-26NOV04PHIDET)
test_events = [
    ("KXNBAPTSPROT", "KXNBAPTS", "KXNBAPTSPROT-26NOV04PHIDET"),
    ("KXNBAREBPROT", "KXNBAREB", "KXNBAREBPROT-26NOV04PHIDET"),
    ("KXNBAPRAPROT", "KXNBAPRA", "KXNBAPRAPROT-26NOV05MIAGSW"),
    ("KXNBABLKPROT", "KXNBABLK", "KXNBABLKPROT-26NOV12DALMIN"),
    ("KXNBAPTSPROT", "KXNBAPTS", "KXNBAPTSPROT-26NOV20"),
]
for ps, rs, ev in test_events[:4]:
    d = get(f"{BASE}/markets?event_ticker={ev}&limit=5")
    ms = d.get("markets", [])
    if not ms:
        print(f"event {ev}: 0 live markets")
        continue
    m = ms[0]
    tk = m["ticker"]
    rtk = rs + tk[len(ps):]
    ot = m.get("open_time", "")
    ct = m.get("close_time", "")
    et = m.get("expected_expiration_time", "")
    ot_ts = int(datetime.datetime.fromisoformat(ot.replace("Z", "+00:00")).timestamp())
    exp_ts = int(datetime.datetime.fromisoformat((et or ct).replace("Z", "+00:00")).timestamp())
    # Use a 3h window inside the market's open window
    s_ts = max(ot_ts, exp_ts - 6 * 3600)
    e_ts = min(exp_ts - 3600, s_ts + 3 * 3600)
    if e_ts <= s_ts:
        s_ts, e_ts = ot_ts, ot_ts + 3 * 3600
    print(f"event={ev} tk={tk} status={m.get('status')} open={ot} close={ct}")
    for label, url in [
        ("LIVE", f"{BASE}/series/{ps}/markets/{tk}/candlesticks?start_ts={s_ts}&end_ts={e_ts}&period_interval=1"),
        ("HIST", f"{BASE}/historical/markets/{tk}/candlesticks?start_ts={s_ts}&end_ts={e_ts}&period_interval=1"),
        ("REG_LIVE", f"{BASE}/series/{rs}/markets/{rtk}/candlesticks?start_ts={s_ts}&end_ts={e_ts}&period_interval=1"),
        ("REG_HIST", f"{BASE}/historical/markets/{rtk}/candlesticks?start_ts={s_ts}&end_ts={e_ts}&period_interval=1"),
    ]:
        try:
            cd = get(url)
            cs = cd.get("candlesticks", [])
            sample = None
            if cs:
                k = cs[-1]
                sample = {"end_ts": k.get("end_period_ts"), "yes_bid": k.get("yes_bid", {}).get("close_dollars"), "yes_ask": k.get("yes_ask", {}).get("close_dollars"), "vol": k.get("volume_fp")}
            print(f"  {label}: n={len(cs)} sample={sample}")
        except urllib.error.HTTPError as e:
            print(f"  {label}: HTTP {e.code} {e.read().decode()[:120]}")
        except Exception as e:
            print(f"  {label}: ERR {e}")

print("\n=== CHECK EARLIER THAN NOV 4 (e.g. 26NOV03, 26NOV01, 26OCT25) ===")
for dt in ["26OCT25", "26OCT31", "26NOV01", "26NOV02", "26NOV03", "26NOV04", "26NOV05"]:
    # Use historical/markets with ticker filter? Check /events instead
    d = get(f"{BASE}/events?series_ticker=KXNBAPTSPROT&limit=200")
    evs = [e.get("event_ticker", "") for e in d.get("events", [])]
    # Also try with status=settled
    if dt == "26OCT25":
        ds = get(f"{BASE}/events?series_ticker=KXNBAPTSPROT&status=settled&limit=200")
        print("  /events status=settled total_returned:", len(ds.get("events", [])), "cursor_present:", bool(ds.get("cursor")))
        sevs = sorted(e.get("event_ticker", "") for e in ds.get("events", []))
        print("  first 5 settled events:", sevs[:5], "last 5:", sevs[-5:])
    break

print("\n=== BATCH ENDPOINT TEST ===")
d_sample = get(f"{BASE}/markets?series_ticker=KXNBAPTSPROT&status=settled&limit=100")
tks = [m["ticker"] for m in d_sample.get("markets", [])]
ev0 = d_sample["markets"][0].get("event_ticker")
ot0 = d_sample["markets"][0].get("open_time")
print(f"fetched {len(tks)} settled KXNBAPTSPROT tickers, first={tks[0]} ev={ev0} open={ot0}")
ot0_ts = int(datetime.datetime.fromisoformat(ot0.replace("Z", "+00:00")).timestamp())
for batch_n in [10, 50, 100]:
    sub = tks[:batch_n]
    q = urllib.parse.urlencode({"market_tickers": ",".join(sub), "start_ts": str(ot0_ts), "end_ts": str(ot0_ts + 3600), "period_interval": "1"})
    try:
        bd = get(f"{BASE}/markets/candlesticks?{q}")
        print(f"  batch={batch_n}: OK markets={len(bd.get('markets', []))}")
    except urllib.error.HTTPError as e:
        print(f"  batch={batch_n}: HTTP {e.code} {e.read().decode()[:160]}")
