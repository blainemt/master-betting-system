#!/usr/bin/env python3
"""Paper-only logger for the tennis heavy-favourite forward test (TENNIS_HEAVYFAV_PREREG.md).

Read-only: uses Kalshi's public market-data endpoints (no auth, no orders). Never touches any DB or live process.
Not scheduled; run by hand at least every 24 h (lookback 36 h). Appends to JSONL files in this folder only.

Modes
  capture  one pass: log the T-6h pregame snapshot for eligible matches whose snapshot time has passed in the last
           LOOKBACK_H hours (candles are history, so a missed hour can still be captured later).
  grade    one pass: for logged legs whose market has settled, append the settlement and per-leg result.
  report   print n and mean (hit - cost) with a match-clustered bootstrap CI (interim look only at n>=150 per prereg).
"""
import json, math, os, random, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

B = "https://api.elections.kalshi.com/trade-api/v2"
HERE = os.path.dirname(os.path.abspath(__file__))
LEGS = os.path.join(HERE, "tennis_heavyfav_legs.jsonl")
SETTLED = os.path.join(HERE, "tennis_heavyfav_settled.jsonl")
SERIES = {"KXATPCHALLENGERMATCH": "ATP Challenger", "KXITFMATCH": "ITF men", "KXITFWMATCH": "ITF women", "KXWTAMATCH": "WTA"}
FREEZE_UTC = datetime.fromisoformat("2026-12-09T13:15:00+00:00").timestamp()  # freeze: Dec 9 2026 5:15 AM PT
SNAP_H = 6.0          # snapshot = T_start - 6 h
WINDOW_MIN = 90       # candle must end within 90 min before the snapshot time
LOOKBACK_H = 36
MID_MIN = 0.90
SPREAD_MAX = 0.05
fee = lambda a: 0.07 * a * (1 - a)


def get(path, params=None):
    url = B + path + ("?" + urllib.parse.urlencode(params) if params else "")
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "paper-research"}), timeout=30) as r:
                return json.load(r)
        except Exception:
            time.sleep(2 * (i + 1))
    return {}


def t(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() if s else None


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def read(fn):
    if not os.path.exists(fn):
        return []
    with open(fn) as f:
        return [json.loads(l) for l in f if l.strip()]


def append(fn, row):
    with open(fn, "a") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")


def fnum(d, *keys):
    for k in keys:
        v = d.get(k) if isinstance(d, dict) else None
        if v not in (None, ""):
            try:
                return float(v)
            except ValueError:
                pass
    return None


def batch_candles(tickers, start, end):
    """Batch hourly candles (<=20 tickers per call) -> {ticker: [candles]}."""
    out = {}
    for i in range(0, len(tickers), 20):
        chunk = tickers[i:i + 20]
        d = get("/markets/candlesticks", {"market_tickers": ",".join(chunk), "start_ts": int(start), "end_ts": int(end), "period_interval": 60})
        for m in d.get("markets", []):
            out[m.get("market_ticker")] = m.get("candlesticks", [])
    return out


def side_quote(c, side):
    yb = fnum(c.get("yes_bid", {}), "close_dollars", "close")
    ya = fnum(c.get("yes_ask", {}), "close_dollars", "close")
    if yb is None or ya is None:
        return None
    return (yb, ya) if side == "yes" else (1 - ya, 1 - yb)


def capture():
    now = time.time()
    logged = {r["event"] for r in read(LEGS)}
    n_new = 0
    for series, tier in SERIES.items():
        ev = {}
        cur = None
        lo_ts = int(max(FREEZE_UTC, now - (LOOKBACK_H + SNAP_H + 2) * 3600))
        for _ in range(10):
            p = {"series_ticker": series, "limit": 200, "with_nested_markets": "true", "min_close_ts": lo_ts}
            if cur:
                p["cursor"] = cur
            d = get("/events", p)
            for e in d.get("events", []):
                for m in e.get("markets", []):
                    ev.setdefault(e["event_ticker"], {})[m["ticker"]] = m
            cur = d.get("cursor")
            if not cur or not d.get("events"):
                break
        pend = []
        for event, mk in ev.items():
            if event in logged or len(mk) != 2:
                continue
            ms = list(mk.values())
            t_start = t(ms[0].get("occurrence_datetime") or ms[0].get("expected_expiration_time"))
            if not t_start:
                continue
            snap = t_start - SNAP_H * 3600
            if snap < FREEZE_UTC or snap > now or snap < now - LOOKBACK_H * 3600:
                continue
            pend.append((event, mk, t_start, snap))
        if not pend:
            continue
        lo = min(x[3] for x in pend) - WINDOW_MIN * 60
        hi = max(x[3] for x in pend) + 60
        if hi - lo > 4000 * 60:
            lo = hi - 4000 * 60
        cand = batch_candles([tk for x in pend for tk in x[1]], lo, hi)
        for event, mk, t_start, snap in pend:
            quotes = {}
            for tk in mk:
                cs = [c for c in cand.get(tk, []) if snap - WINDOW_MIN * 60 <= c["end_period_ts"] <= snap]
                if not cs:
                    continue
                q = side_quote(cs[-1], "yes")
                if q:
                    quotes[tk] = (q, cs[-1]["end_period_ts"])
            if len(quotes) != 2:
                continue
            # favourite = higher mid of the two contracts
            mids = {k: (v[0][0] + v[0][1]) / 2 for k, v in quotes.items()}
            fav = max(mids, key=mids.get)
            (bid, ask), cts = quotes[fav]
            favm = mk[fav]
            reason = None
            if not (0 < bid and ask < 1 and ask > bid):
                reason = "no two-sided quote"
            elif round(ask - bid, 4) > SPREAD_MAX:
                reason = f"spread {ask - bid:.2f} > {SPREAD_MAX}"
            elif round(mids[fav], 4) < MID_MIN:
                continue  # not a heavy favourite: not recorded
            row = {"logged_at_utc": iso(now), "series": series, "tier": tier, "event": event, "ticker": fav,
                   "title": favm.get("title"), "t_start_utc": iso(t_start), "snapshot_target_utc": iso(snap),
                   "candle_end_utc": iso(cts), "bid": round(bid, 4), "ask": round(ask, 4), "mid": round(mids[fav], 4),
                   "cost": round(ask + fee(ask), 4), "qualifies": reason is None, "exclude_reason": reason,
                   "volume": favm.get("volume_fp")}
            append(LEGS, row)
            logged.add(event)
            n_new += 1
    print(f"capture: {n_new} events appended to {os.path.basename(LEGS)}")


def grade():
    legs = [r for r in read(LEGS) if r["qualifies"]]
    done = {r["event"] for r in read(SETTLED)}
    todo = [r for r in legs if r["event"] not in done]
    n = 0
    for i in range(0, len(todo), 20):
        chunk = todo[i:i + 20]
        d = get("/events", {"tickers": ",".join(r["event"] for r in chunk), "with_nested_markets": "true", "limit": 200})
        by_tk = {}
        for e in d.get("events", []):
            for m in e.get("markets", []):
                by_tk[m["ticker"]] = m
        for r in chunk:
            mk = by_tk.get(r["ticker"])
            if mk is None:
                mk = get(f"/markets/{r['ticker']}").get("market") or get(f"/historical/markets/{r['ticker']}").get("market") or {}
            res = mk.get("result")
            if mk.get("status") not in ("settled", "finalized") or not res:
                continue
            scalar = res not in ("yes", "no")
            hit = None if scalar else (1.0 if res == "yes" else 0.0)  # scalar = fair-price settlement: excluded
            append(SETTLED, {"graded_at_utc": iso(time.time()), "event": r["event"], "ticker": r["ticker"], "result": res,
                             "settlement_value": fnum(mk, "settlement_value_dollars"), "hit": hit, "cost": r["cost"],
                             "pnl": None if hit is None else round(hit - r["cost"], 4), "scalar_excluded": scalar})
            done.add(r["event"])
            n += 1
    print(f"grade: {n} legs graded into {os.path.basename(SETTLED)}")


def report():
    rows = list({r["event"]: r for r in read(SETTLED) if not r["scalar_excluded"] and r["pnl"] is not None}.values())
    n = len(rows)
    if not n:
        print("report: 0 graded qualifying legs")
        return
    x = [r["pnl"] for r in rows]
    mean = sum(x) / n
    rnd = random.Random(9)
    bs = sorted(sum(x[rnd.randrange(n)] for _ in range(n)) / n for _ in range(4000))
    lo, hi = bs[int(0.05 * 4000)], bs[int(0.95 * 4000) - 1]  # one-sided 95% -> lower 5% bound
    hits = sum(r["hit"] for r in rows) / n
    cost = sum(r["cost"] for r in rows) / n
    tag = "FINAL (n>=300)" if n >= 300 else ("INTERIM allowed (n>=150)" if n >= 150 else "NO LOOK (n<150)")
    print(f"report: n={n} legs, hit={hits:.4f}, mean cost={cost:.4f}, mean(hit-cost)={mean:+.4f}, "
          f"one-sided 95% lower bound={lo:+.4f}, upper={hi:+.4f} | {tag}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "capture"
    {"capture": capture, "grade": grade, "report": report}[mode]()
