#!/usr/bin/env python3
"""Paper-only raw pre-tip Kalshi NCAAB quote capture (step 1 of KALSHI_ASK_CAPTURE_DESIGN.md).

Public GETs only, no auth, no trading endpoints. Writes ONLY under research/ncaab/capture/.
Independent of pids 2974746/2974765, recorder, live DBs. Entry point: --once (scheduled externally).
Forecast custody step (official model p before quotes) is NOT in this file yet; quotes are raw.
"""
import argparse, hashlib, json, os, time, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = "https://api.elections.kalshi.com/trade-api/v2"
SERIES = ("KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL", "KXNCAAMB1H",
          "KXNCAAMB1HSPREAD", "KXNCAAMB1HTOTAL", "KXNCAAMBTEAMTOTAL")
MAX_REQ = 200
UA = "NCAABResearch/1.0 public paper capture (no orders)"
KEEP = ("ticker", "event_ticker", "title", "subtitle", "yes_sub_title", "no_sub_title", "status",
        "open_time", "close_time", "expected_expiration_time", "strike_type", "floor_strike", "cap_strike",
        "functional_strike", "custom_strike", "yes_bid", "yes_ask", "no_bid", "no_ask", "last_price",
        "yes_bid_dollars", "yes_ask_dollars", "no_bid_dollars", "no_ask_dollars", "last_price_dollars",
        "yes_bid_size", "yes_ask_size", "volume", "volume_24h", "open_interest", "liquidity")
nreq = 0

def get(url):
    global nreq
    p = urllib.parse.urlsplit(url)
    assert p.scheme == "https" and p.hostname == "api.elections.kalshi.com"
    assert not any(t in p.path.lower() for t in ("/orders", "/rfq", "/portfolio", "/fills", "/order_groups"))
    nreq += 1
    if nreq > MAX_REQ:
        raise RuntimeError("request budget exhausted")
    err = None
    for a in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=45) as r:
                return json.loads(r.read())
        except Exception as e:
            err = e; time.sleep(2 ** a)
    raise err

def px(m, cents_key, dollars_key):
    v = m.get(dollars_key)
    try:
        if v not in (None, ""):
            return float(v)
    except (TypeError, ValueError):
        pass
    v = m.get(cents_key)
    return None if v is None else float(v) / 100.0

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--once", action="store_true"); ap.parse_args()
    now = datetime.now(timezone.utc)
    run_id = now.strftime("%Y-%m-%dT%H:") + ("00" if now.minute < 30 else "30")
    rows, per = [], {}
    for s in SERIES:
        cur, n = "", 0
        while True:
            q = {"series_ticker": s, "status": "open", "limit": "1000"}
            if cur: q["cursor"] = cur
            obj = get(API + "/markets?" + urllib.parse.urlencode(q))
            b = obj.get("markets") or []
            for m in b:
                r = {k: m.get(k) for k in KEEP if k in m}
                yb, ya = px(m, "yes_bid", "yes_bid_dollars"), px(m, "yes_ask", "yes_ask_dollars")
                r.update(series=s, run_id=run_id, observed_at=now.isoformat(), yb=yb, ya=ya,
                         mid=(yb + ya) / 2 if yb is not None and ya is not None and 0 < yb <= ya < 1 else None)
                rows.append(r); n += 1
            cur = obj.get("cursor") or ""
            if not cur or not b: break
        per[s] = n
    out = HERE / "quotes.jsonl"
    seen = set()
    if out.exists():
        # A disk-full write can leave an unterminated final line (seen Dec 19 2026).
        # Drop only that trailing fragment so the file stays valid JSONL; never skip bad lines elsewhere.
        with out.open("rb+") as fb:
            fb.seek(0, 2); size = fb.tell()
            if size:
                fb.seek(size - 1)
                if fb.read(1) != b"\n":
                    pos, cut = size, 0
                    while pos > 0:
                        step = min(65536, pos); pos -= step
                        fb.seek(pos); chunk = fb.read(step)
                        i = chunk.rfind(b"\n")
                        if i >= 0:
                            cut = pos + i + 1; break
                    fb.truncate(cut)
                    print("dropped unterminated trailing fragment:", size - cut, "bytes")
        for line in out.open():
            if line.strip():
                d = json.loads(line); seen.add((d.get("run_id"), d.get("ticker")))
    added = 0
    with out.open("a") as fh:
        for r in rows:
            k = (r["run_id"], r.get("ticker"))
            if k in seen: continue
            fh.write(json.dumps(r, default=str) + "\n"); seen.add(k); added += 1
        fh.flush(); os.fsync(fh.fileno())
    with (HERE / "capture.log").open("a") as fh:
        fh.write(json.dumps({"run_id": run_id, "at": now.isoformat(), "requests": nreq, "added": added, "per_series": per}) + "\n")
    print(run_id, "added", added, per)

if __name__ == "__main__":
    main()

