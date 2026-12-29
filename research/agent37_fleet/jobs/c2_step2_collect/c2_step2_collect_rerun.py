#!/usr/bin/env python3
"""C2 Step 2 resume, collection only (research only, no scoring, no settlements).

Reuses the frozen c2_step2_resting_limit.py functions unchanged (same ESPN tips,
market whitelist, T-60 candle pick incl. tie-break, qualifies(), trade window,
fill rules, closing-quote rule). Adds only persistence so a session end cannot
lose work, plus the locked order-start correction:

  order_start_ts = max(T0, quote_candle_end_ts); trades at or before it don't count.

Writes (all under research/freebuff_runs/):
  c2_rerun/universe.jsonl      one line per qualifying market (T0, tip, bid0, ask0, candle end)
  c2_rerun/raw_trades.jsonl    one line per market: every non-block trade with T0-2 <= ts <= tip+2, deduped by trade id
  c2_rerun/fills.jsonl         per market: as-run fills (from T0) and corrected fills (from order_start)
  c2_rerun/closing.jsonl       closing quote per (market, variant, fill version)
  c2_rerun/collect_meta.json   counts, overlap with the 4:23 AM run's 41,459 tickers, errors
Stops before scoring. Resumable: markets already in raw_trades.jsonl are skipped.
"""
import json, math, os, sys, time, threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

FR = Path(__file__).resolve().parent
sys.path.insert(0, str(FR))
import c2_step2_resting_limit as S  # noqa: E402

OUT = Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else FR / "c2_rerun"
OUT.mkdir(parents=True, exist_ok=True)
OLD_CACHE = FR / "_c2_step2_trades_cache.jsonl"
MAX_DATE = "2026-12-26"


def parse_t60_with_end(candles, T0):
    """Same selection as S._parse_t60_quote; also returns the chosen candle's end ts."""
    if not candles:
        return {"bid": None, "ask": None, "bar_diff_sec": None, "ept": None}
    best = None
    best_abs = 10 ** 9
    best_neg = False
    best_ept = None
    for c in candles:
        try:
            ept = int(c["end_period_ts"])
        except Exception:
            continue
        ad = abs(ept - T0)
        if ad < best_abs or (ad == best_abs and ept <= T0 and not best_neg):
            best = c
            best_abs = ad
            best_neg = (ept > T0)
            best_ept = ept
    if best is None or best_abs > 120:
        return {"bid": None, "ask": None, "bar_diff_sec": None, "ept": None}
    return {"bid": S.candle_bid_close(best), "ask": S.candle_ask_close(best),
            "bar_diff_sec": int(best_abs), "ept": best_ept}


S._parse_t60_quote = parse_t60_with_end  # scan_t60_quotes resolves it at call time


def load_done(path, key="tk"):
    done = set()
    if path.exists():
        with open(path) as f:
            for line in f:
                try:
                    done.add(json.loads(line)[key])
                except Exception:
                    pass
    return done


def raw_trades_for(tk, T0, tip, cut_ts):
    lo = int(math.floor(T0)) - 2
    hi = int(math.ceil(tip)) + 2
    if hi <= cut_ts:
        segs = [("historical", lo, hi)]
    elif lo >= cut_ts:
        segs = [("live", lo, hi)]
    else:
        segs = [("historical", lo, cut_ts), ("live", cut_ts, hi)]
    raw, capped = [], False
    for ep, s, e in segs:
        tr, _pages, cap = S.fetch_trades_segment(tk, s, e, ep)
        raw.extend(tr)
        capped = capped or cap
    seen, out, n_block, n_dup = set(), [], 0, 0
    for t in raw:
        pt = S.parse_trade(t)
        if pt is None:
            continue
        ts, yp, cnt, blk, tid = pt
        if tid:
            if tid in seen:
                n_dup += 1
                continue
            seen.add(tid)
        if blk:
            n_block += 1
            continue
        out.append([ts, yp, cnt, tid])
    out.sort(key=lambda z: (z[0], str(z[3] or "")))
    return out, capped, n_block, n_dup


def fills_from(trades, start_ts, tip, bid0, ask0):
    w = [(ts, yp, cnt, False, tid) for ts, yp, cnt, tid in trades
         if ts > start_ts + 1e-6 and ts < tip - 1e-6]
    return S.fill_block(w, bid0, ask0), len(w)


def main():
    t0 = time.time()
    print("[start] C2 Step 2 collection-only rerun", flush=True)
    cut_ts, cut_str = S.get_trade_cutoff_epoch()
    espn, espn_audit = S.load_espn_schedule()
    print("[espn]", espn_audit, flush=True)
    markets, _ = S.pull_market_metadata()
    print("[markets]", len(markets), flush=True)
    tips, tips_audit = S.build_event_tips(markets, espn)
    print("[tips]", tips_audit, flush=True)
    scan, scan_audit = S.scan_t60_quotes(markets, tips)
    print("[scanT60]", scan_audit, flush=True)
    universe, ubuild = S.build_universe(markets, tips, scan)
    for tk, u in universe.items():
        u["quote_candle_end_ts"] = scan[tk]["ept"]
        u["order_start_ts"] = max(u["T0"], scan[tk]["ept"])
    del scan, markets
    bad_dates = [tk for tk, u in universe.items() if u["slate_et"] > MAX_DATE]
    assert not bad_dates, f"date cutoff violation: {bad_dates[:5]}"
    print("[universe]", ubuild, flush=True)

    with open(OUT / "universe.jsonl", "w") as f:
        for tk in sorted(universe):
            f.write(json.dumps(universe[tk], separators=(",", ":")) + "\n")

    old = load_done(OLD_CACHE)
    new = set(universe)
    overlap = {"run_0423_tickers": len(old), "rerun_tickers": len(new),
               "in_both": len(old & new), "only_run_0423": len(old - new),
               "only_rerun": len(new - old),
               "only_run_0423_examples": sorted(old - new)[:20],
               "only_rerun_examples": sorted(new - old)[:20]}
    print("[overlap]", {k: v for k, v in overlap.items() if not k.endswith("examples")}, flush=True)

    # trades for the union is not possible (old-only markets have no T0/prices now); fetch rerun universe
    raw_path = OUT / "raw_trades.jsonl"
    fill_path = OUT / "fills.jsonl"
    done = load_done(raw_path)
    todo = sorted(tk for tk in universe if tk not in done)
    print(f"[trades] {len(done)} done, {len(todo)} to fetch", flush=True)
    lock = threading.Lock()
    errs, capped_n = [], 0
    with open(raw_path, "a") as fr, open(fill_path, "a") as ff:
        def work(tk):
            u = universe[tk]
            tr, capped, nb, nd = raw_trades_for(tk, u["T0"], u["tip"], cut_ts)
            f_run, n_run = fills_from(tr, u["T0"], u["tip"], u["bid0"], u["ask0"])
            f_cor, n_cor = fills_from(tr, u["order_start_ts"], u["tip"], u["bid0"], u["ask0"])
            return tk, tr, capped, nb, nd, f_run, n_run, f_cor, n_cor
        with ThreadPoolExecutor(max_workers=S.WORKERS) as ex:
            futs = {ex.submit(work, tk): tk for tk in todo}
            for i, fut in enumerate(as_completed(futs), 1):
                tk = futs[fut]
                try:
                    tk, tr, capped, nb, nd, f_run, n_run, f_cor, n_cor = fut.result()
                except Exception as e:
                    errs.append([tk, f"{type(e).__name__}: {e}"])
                    continue
                with lock:
                    capped_n += int(capped)
                    fr.write(json.dumps({"tk": tk, "capped": capped, "n_block": nb, "n_dup": nd,
                                         "trades": tr}, separators=(",", ":")) + "\n")
                    ff.write(json.dumps({"tk": tk, "as_run": f_run, "n_as_run": n_run,
                                         "corrected": f_cor, "n_corrected": n_cor},
                                        separators=(",", ":")) + "\n")
                if i % 1000 == 0 or i == len(todo):
                    fr.flush(); ff.flush()
                    print(f"[trades] {i}/{len(todo)} errors={len(errs)} capped={capped_n} "
                          f"elapsed={time.time()-t0:.0f}s http={dict(S.HTTP_STATS)}", flush=True)

    # closing quotes for both fill versions, per event, saved to disk
    fills = {}
    with open(fill_path) as f:
        for line in f:
            r = json.loads(line)
            fills[r["tk"]] = r
    cl_path = OUT / "closing.jsonl"
    done_ev = load_done(cl_path, key="event")
    by_event = defaultdict(list)
    for tk, r in fills.items():
        qs = []
        for ver in ("as_run", "corrected"):
            for vkey, fl in (r[ver] or {}).items():
                if fl:
                    qs.append((f"{ver}:{vkey}", fl["ts"]))
        if qs:
            u = universe[tk]
            by_event[u["event_code"]].append((tk, u["tip"], qs))
    events = sorted(e for e in by_event if e not in done_ev)
    print(f"[closing] {len(done_ev)} events done, {len(events)} to fetch", flush=True)
    cl_err = []
    with open(cl_path, "a") as fc:
        def cwork(code):
            items = sorted(by_event[code])
            min_ts = min(ts for _, _, qs in items for _, ts in qs)
            max_tip = max(it[1] for it in items)
            start_ts = int(math.floor(min_ts / 60.0) * 60) - 120
            end_ts = int(math.ceil(max_tip / 60.0) * 60) + 60
            est = max(1, (end_ts - start_ts) // 60 + 3)
            chunk = max(10, min(100, 9000 // est))
            res, inv = {}, 0
            for i in range(0, len(items), chunk):
                out, iv = S.closing_worker((items[i:i + chunk], start_ts, end_ts))
                res.update(out); inv += iv
            return code, res, inv
        with ThreadPoolExecutor(max_workers=12) as ex:
            futs = {ex.submit(cwork, c): c for c in events}
            for i, fut in enumerate(as_completed(futs), 1):
                code = futs[fut]
                try:
                    code, res, inv = fut.result()
                except Exception as e:
                    cl_err.append([code, f"{type(e).__name__}: {e}"])
                    continue
                rows = [{"tk": k[0], "variant": k[1], "q": v} for k, v in res.items()]
                fc.write(json.dumps({"event": code, "invalid_bars": inv, "rows": rows},
                                    separators=(",", ":")) + "\n")
                fc.flush()
                if i % 25 == 0 or i == len(events):
                    print(f"[closing] {i}/{len(events)} errors={len(cl_err)}", flush=True)

    meta = {"trade_cutoff": cut_str, "espn": espn_audit, "tips": tips_audit, "scan": scan_audit,
            "universe": ubuild, "overlap_with_0423_run": overlap,
            "candle_end_after_T0": sum(1 for u in universe.values() if u["quote_candle_end_ts"] > u["T0"]),
            "trade_errors": errs, "trade_capped_markets": capped_n,
            "closing_events": len(by_event), "closing_errors": cl_err,
            "elapsed_s": round(time.time() - t0), "scored": False,
            "note": "Collection only. Not scored. No settlements read."}
    (OUT / "collect_meta.json").write_text(json.dumps(meta, indent=1))
    print("[done]", json.dumps({k: meta[k] for k in ("universe", "candle_end_after_T0", "trade_capped_markets",
                                                    "closing_events", "elapsed_s")}), flush=True)


if __name__ == "__main__":
    main()
