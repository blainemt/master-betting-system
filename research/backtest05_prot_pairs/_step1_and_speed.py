import json, urllib.request, urllib.parse, time, datetime, re

BASE = "https://api.elections.kalshi.com/trade-api/v2"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"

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

def get_espn_sched(ymd):
    d = get(f"{ESPN}?dates={ymd}")
    out = {}
    for ev in d.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        dt = comp.get("date") or ev.get("date")
        teams = {}
        for c in comp.get("competitors", []):
            teams[c.get("homeAway")] = c.get("team", {}).get("abbreviation", "")
        away = teams.get("away", "")
        home = teams.get("home", "")
        # Normalize ESPN abbreviations to Kalshi
        norm = {"GS": "GSW", "SA": "SAS", "NO": "NOP", "NY": "NYK", "WSH": "WAS", "UTAH": "UTA", "PHO": "PHX"}
        away = norm.get(away, away)
        home = norm.get(home, home)
        out[f"{away}{home}"] = dt
    return out

def parse_candle_ba(c, mode):
    if mode == "hist":
        b = (c.get("yes_bid") or {}).get("close")
        a = (c.get("yes_ask") or {}).get("close")
        vol = c.get("volume")
    else:
        b = (c.get("yes_bid") or {}).get("close_dollars")
        a = (c.get("yes_ask") or {}).get("close_dollars")
        vol = c.get("volume_fp")
    return b, a, vol

def pick_t60(candles, t60_ts, mode):
    elig = [c for c in candles if (c.get("end_period_ts") or 0) <= t60_ts]
    with_ba = []
    for c in elig:
        b, a, v = parse_candle_ba(c, mode)
        if b is not None and a is not None:
            with_ba.append((c["end_period_ts"], b, a, v))
    if not with_ba:
        return None
    with_ba.sort(key=lambda x: x[0])
    ts, b, a, v = with_ba[-1]
    return {"end_ts": ts, "age_min": round((t60_ts - ts) / 60.0, 2), "yes_bid": b, "yes_ask": a, "vol": v, "n_candles_in_win": len(elig), "n_ba_in_win": len(with_ba)}

# Pick 5 settled Protected markets + regular twins across 5 distinct dates spanning Oct 20 - Dec 25:
# 1) 2026-10-20 (earliest!) - KXNBAPTSPROT
# 2) 2026-11-04 (cutoff boundary) - KXNBAREBPROT
# 3) 2026-11-20 (mid-Nov live) - KXNBAASTPROT
# 4) 2026-12-08 (early Dec live) - KXNBA3PTPROT
# 5) 2026-12-22 (recent Dec live) - KXNBAPRAPROT
targets = [
    ("2026-10-20", "20261020", "KXNBAPTSPROT", "KXNBAPTS", "26OCT20", True),
    ("2026-11-04", "20261104", "KXNBAREBPROT", "KXNBAREB", "26NOV04", False),
    ("2026-11-20", "20261120", "KXNBAASTPROT", "KXNBAAST", "26NOV20", False),
    ("2026-12-08", "20261208", "KXNBA3PTPROT", "KXNBA3PT", "26DEC08", False),
    ("2026-12-22", "20261222", "KXNBAPRAPROT", "KXNBAPRA", "26DEC22", False),
]

def find_one_settled_event(ps, code, is_hist):
    if is_hist:
        cursor = ""
        for _ in range(30):
            u = f"{BASE}/historical/markets?series_ticker={ps}&limit=1000" + (f"&cursor={cursor}" if cursor else "")
            d = get(u)
            for m in d.get("markets", []):
                if f"-{code}" in m.get("event_ticker", ""):
                    return m["ticker"], m["event_ticker"], m.get("status")
            cursor = d.get("cursor") or ""
            if not cursor:
                break
        return None, None, None
    else:
        # Use /events?series_ticker=...
        cursor = ""
        for _ in range(10):
            u = f"{BASE}/events?series_ticker={ps}&limit=200" + (f"&cursor={cursor}" if cursor else "")
            d = get(u)
            for ev in d.get("events", []):
                if f"-{code}" in ev.get("event_ticker", ""):
                    md = get(f"{BASE}/markets?event_ticker={ev['event_ticker']}&limit=50")
                    for m in md.get("markets", []):
                        if m.get("status") in ("finalized", "settled"):
                            return m["ticker"], m["event_ticker"], m.get("status")
            cursor = d.get("cursor") or ""
            if not cursor:
                break
        return None, None, None

step1 = []
for sdate, ymd, ps, rs, code, is_hist in targets:
    sched = get_espn_sched(ymd)
    tk, ev, st = find_one_settled_event(ps, code, is_hist)
    if not tk:
        step1.append({"date": sdate, "ps": ps, "error": "no market found"})
        continue
    # Extract matchup suffix after code
    m = re.search(rf"-{code}([A-Z]+)$", ev)
    matchup = m.group(1) if m else ""
    sched_utc = sched.get(matchup)
    if not sched_utc:
        step1.append({"date": sdate, "ps": ps, "ev": ev, "matchup": matchup, "error": f"no espn sched; keys={list(sched.keys())}"})
        continue
    sched_ts = int(datetime.datetime.fromisoformat(sched_utc.replace("Z", "+00:00")).timestamp())
    t60 = sched_ts - 3600
    s_ts = t60 - 6 * 3600  # 6h lookback ending strictly at T-60m
    rtk = rs + tk[len(ps):]

    row = {
        "date": sdate, "ps": ps, "rs": rs, "status": st,
        "prot_ticker": tk, "reg_ticker": rtk,
        "scheduled_start_utc": sched_utc, "t60_utc": datetime.datetime.fromtimestamp(t60, datetime.timezone.utc).isoformat(),
    }
    for label, url, mode in [
        ("prot_live", f"{BASE}/series/{ps}/markets/{tk}/candlesticks?start_ts={s_ts}&end_ts={t60}&period_interval=1", "live"),
        ("reg_live",  f"{BASE}/series/{rs}/markets/{rtk}/candlesticks?start_ts={s_ts}&end_ts={t60}&period_interval=1", "live"),
        ("prot_hist", f"{BASE}/historical/markets/{tk}/candlesticks?start_ts={s_ts}&end_ts={t60}&period_interval=1", "hist"),
        ("reg_hist",  f"{BASE}/historical/markets/{rtk}/candlesticks?start_ts={s_ts}&end_ts={t60}&period_interval=1", "hist"),
    ]:
        try:
            cd = get(url)
            row[label] = pick_t60(cd.get("candlesticks", []), t60, mode)
        except urllib.error.HTTPError as e:
            row[label] = {"http_error": e.code}
        except Exception as e:
            row[label] = {"err": str(e)}
    # Also test batch endpoint on Oct 20
    if is_hist:
        q = urllib.parse.urlencode({"market_tickers": f"{tk},{rtk}", "start_ts": str(s_ts), "end_ts": str(t60), "period_interval": "1"})
        try:
            bd = get(f"{BASE}/markets/candlesticks?{q}")
            row["batch_oct20"] = [(x.get("market_ticker"), len(x.get("candlesticks", []))) for x in bd.get("markets", [])]
        except urllib.error.HTTPError as e:
            row["batch_oct20"] = f"HTTP {e.code}"
    step1.append(row)

print("=== STEP 1 (5 DISTINCT DATES, OCT 20 - DEC 22) ===")
print(json.dumps(step1, indent=2))

# Also benchmark 10 batch=100 calls? No, do 3 calls on Dec 22 KXNBAPTSPROT to measure throughput
t0 = time.time()
d22 = get(f"{BASE}/markets?series_ticker=KXNBAPTSPROT&status=settled&limit=300")
tks = [m["ticker"] for m in d22.get("markets", [])]
t_mid = time.time()
for i in range(0, len(tks), 100):
    sub = tks[i:i+100]
    q = urllib.parse.urlencode({"market_tickers": ",".join(sub), "start_ts": str(int(time.time())-86400*3), "end_ts": str(int(time.time())-86400*3+7200), "period_interval": "1"})
    bd = get(f"{BASE}/markets/candlesticks?{q}")
print(f"BENCHMARK: list 300={t_mid-t0:.2f}s, 3x batch=100 candles={time.time()-t_mid:.2f}s")
