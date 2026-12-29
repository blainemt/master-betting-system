#!/usr/bin/env python3
"""New Markets Scout: Kalshi settled-market calibration check (read-only public API).
For each series: pull settled markets (last DAYS days), take the hourly candle closing
<= close_time - LEAD_H hours (pregame), record yes bid/ask/mid + result.
Output: one small CSV per run (research/new_markets/data/calib_<series>.csv)."""
import json, sys, time, urllib.request, urllib.error, urllib.parse, csv, os, datetime as dt
B = "https://api.elections.kalshi.com/trade-api/v2"
DAYS = int(os.environ.get("DAYS", "120")); LEAD_H = float(os.environ.get("LEAD_H", "6")); CAP = int(os.environ.get("CAP", "2500"))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"); os.makedirs(OUT, exist_ok=True)

def get(path, params):
    url = B + path + "?" + urllib.parse.urlencode(params)
    for i in range(6):
        try:
            with urllib.request.urlopen(url, timeout=30) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read()[:300]
            if e.code in (400, 404): print("HTTP", e.code, body, file=sys.stderr); return {}
            time.sleep(3 * (i + 1))
        except Exception as e:
            time.sleep(3 * (i + 1))
    raise RuntimeError(url)

def ts(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()

def run(series):
    now = time.time(); mk = []; cur = None
    while True:
        p = {"series_ticker": series, "status": "settled", "limit": 1000, "min_close_ts": int(now - DAYS * 86400)}
        if cur: p["cursor"] = cur
        d = get("/markets", p); mk += d.get("markets", []); cur = d.get("cursor")
        if not cur or not d.get("markets") or len(mk) >= CAP: break
        time.sleep(0.1)
    mk = [m for m in mk if m.get("result") in ("yes", "no")][:CAP]
    rows = []
    mk.sort(key=lambda m: m["close_time"])
    for i in range(0, len(mk), 25):
        chunk = mk[i:i + 25]; byt = {m["ticker"]: m for m in chunk}
        ct = [ts(m["close_time"]) for m in chunk]
        d = get("/markets/candlesticks", {"market_tickers": ",".join(byt), "start_ts": int(min(ct) - 36 * 3600),
                                           "end_ts": int(max(ct) - LEAD_H * 3600 + 60), "period_interval": 60})
        for x in d.get("markets", []):
            m = byt.get(x.get("market_ticker"));
            if not m: continue
            cut = ts(m["close_time"]) - LEAD_H * 3600
            c = [c for c in x.get("candlesticks", []) if c["end_period_ts"] <= cut and c["end_period_ts"] >= cut - 30 * 3600]
            if not c: continue
            c = c[-1]
            try:
                b = float(c["yes_bid"]["close_dollars"]); a = float(c["yes_ask"]["close_dollars"])
            except Exception: continue
            if not (0 < b and a < 1 and a > b): continue
            rows.append({"series": series, "ticker": m["ticker"], "event": m["event_ticker"], "close_time": m["close_time"],
                         "bid": b, "ask": a, "mid": round((a + b) / 2, 4), "y": 1 if m["result"] == "yes" else 0,
                         "volume": m.get("volume_fp"), "oi_pre": c.get("open_interest_fp"), "title": m.get("title", "")[:80]})
        time.sleep(0.15)
    fn = os.path.join(OUT, f"calib_{series}.csv")
    if rows:
        with open(fn, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(series, "settled", len(mk), "priced", len(rows), flush=True)


def run_hist(series, since="2025-06-01"):
    """Markets settled before Kalshi's historical cutoff: /historical/markets + per-market candles."""
    lo = dt.datetime.fromisoformat(since + "T00:00:00+00:00").timestamp(); mk = []; cur = None
    while True:
        p = {"series_ticker": series, "limit": 1000}
        if cur: p["cursor"] = cur
        d = get("/historical/markets", p); got = d.get("markets", []); mk += got; cur = d.get("cursor")
        if not cur or not got or len(mk) >= CAP * 2: break
        time.sleep(0.1)
    mk = [m for m in mk if m.get("result") in ("yes", "no") and ts(m["close_time"]) >= lo][:CAP]
    rows = []
    for m in mk:
        cut = ts(m["close_time"]) - LEAD_H * 3600
        d = get(f"/historical/markets/{m['ticker']}/candlesticks", {"start_ts": int(cut - 30 * 3600), "end_ts": int(cut + 60), "period_interval": 60})
        c = [c for c in d.get("candlesticks", []) if c["end_period_ts"] <= cut]
        time.sleep(0.08)
        if not c: continue
        c = c[-1]
        try: b = float(c["yes_bid"]["close"]); a = float(c["yes_ask"]["close"])
        except Exception: continue
        if not (0 < b and a < 1 and a > b): continue
        rows.append({"series": series, "ticker": m["ticker"], "event": m["event_ticker"], "close_time": m["close_time"],
                     "bid": b, "ask": a, "mid": round((a + b) / 2, 4), "y": 1 if m["result"] == "yes" else 0,
                     "volume": m.get("volume_fp") or m.get("volume"), "oi_pre": c.get("open_interest"), "title": m.get("title", "")[:80]})
    fn = os.path.join(OUT, f"calibhist_{series}.csv")
    if rows:
        with open(fn, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("HIST", series, "settled", len(mk), "priced", len(rows), flush=True)

if __name__ == "__main__":
    f = run_hist if os.environ.get("HIST") else run
    for s in sys.argv[1:]: f(s)
