#!/usr/bin/env python3
"""W5-D27: fetch exact T-60m 1-min candle quotes for C2 trade-cache tickers.

Reuses the frozen C2 Step 2 helpers (public unauthenticated Kalshi endpoints only).
Scope: tickers in _c2_step2_trades_cache.jsonl that are present in the local F3
snapshot panel (Dec 3-26, 2026) and have a settled yes/no outcome. Saves only
ticker -> bid0/ask0/bar_diff (no results/settlements written here).
"""
import json, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
WORK = FR / "w5_d27_maker_work"
import sys
sys.path.insert(0, str(FR))
import c2_step2_resting_limit as S  # noqa: E402

KPS = ROOT / "research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet"
CACHE = FR / "_c2_step2_trades_cache.jsonl"
SETT = ROOT / "research/claude_architect/c5_v3_discovery/settlements_le_2026_12_26.jsonl"
OUT = WORK / "w5_d27_maker_t60_quotes.jsonl"
META = WORK / "w5_d27_maker_t60_quotes_meta.json"
NY = ZoneInfo("America/New_York")


def main():
    cache_tks = set()
    with open(CACHE) as f:
        for line in f:
            cache_tks.add(json.loads(line)["tk"])
    sett = set()
    with open(SETT) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("ticker") and r.get("result") in ("yes", "no"):
                sett.add(r["ticker"])
    print("cache tickers", len(cache_tks), "settled", len(sett), flush=True)

    # ticker -> game_start_utc from kps (only Dec 3-26 snapshots exist there)
    kps = pd.read_parquet(KPS, columns=["ticker", "game_start_utc", "series"])
    kps = kps.drop_duplicates("ticker")
    kps = kps[kps["ticker"].isin(cache_tks) & kps["ticker"].isin(sett)].copy()
    print("cache ∩ kps ∩ settled tickers:", len(kps), flush=True)
    kps["event_code"] = kps["ticker"].str.split("-").str[1]
    kps["gst"] = pd.to_datetime(kps["game_start_utc"], utc=True)
    kps["tip"] = kps["gst"].astype("int64") // 10**9
    # group by event code and tip
    groups = defaultdict(list)
    for row in kps.itertuples(index=False):
        groups[(row.event_code, int(row.tip))].append(row.ticker)
    print("event groups:", len(groups), flush=True)

    limiter = S.RateLimiter(0.05)

    def scan_one(item):
        (code, tip), tks = item
        T0 = tip - 3600
        start_ts = (T0 - 120) // 60 * 60
        end_ts = T0 + 120
        limiter.wait()
        try:
            res = S.fetch_live_batch(tks, start_ts, end_ts)
        except Exception:
            res = {}
        missing = [t for t in tks if not res.get(t)]
        for tk in missing:
            limiter.wait()
            try:
                cs = S.fetch_live_batch([tk], start_ts, end_ts).get(tk, [])
            except Exception:
                cs = []
            if not cs:
                limiter.wait()
                try:
                    cs = S.fetch_historical_single(tk, start_ts, end_ts)
                except Exception:
                    cs = []
            res[tk] = cs
        out = []
        for tk in tks:
            q = S._parse_t60_quote(res.get(tk) or [], T0)
            out.append((tk, q.get("bid"), q.get("ask"), q.get("bar_diff_sec"), code, tip))
        return out

    t0 = time.time()
    n_done = 0
    rows = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(scan_one, it) for it in groups.items()]
        for fut in as_completed(futs):
            rows.extend(fut.result())
            n_done += 1
            if n_done % 100 == 0:
                print(f"[scan] {n_done}/{len(groups)} elapsed={time.time()-t0:.1f}s", flush=True)
    out_rows = []
    for tk, bid, ask, bd, code, tip in rows:
        out_rows.append({"tk": tk, "bid0": bid, "ask0": ask, "bar_diff_sec": bd,
                         "event_code": code, "tip": tip})
    with open(OUT, "w") as f:
        for r in out_rows:
            f.write(json.dumps(r) + "\n")
    ok = sum(1 for r in out_rows if r["bid0"] is not None and r["ask0"] is not None)
    meta = {"tickers": len(out_rows), "quotes_ok": ok, "groups": len(groups),
            "elapsed_sec": round(time.time() - t0, 1)}
    META.write_text(json.dumps(meta, indent=1))
    print("wrote", OUT, meta, flush=True)


if __name__ == "__main__":
    main()
