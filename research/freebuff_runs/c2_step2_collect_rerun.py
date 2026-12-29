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
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

FR = Path(__file__).resolve().parent
sys.path.insert(0, str(FR))
import c2_step2_resting_limit as S  # noqa: E402

OUT = Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else FR / "c2_rerun"
OUT.mkdir(parents=True, exist_ok=True)
OLD_CACHE = FR / "_c2_step2_trades_cache.jsonl"
MAX_DATE = "2026-12-26"
EXPECTED_GAMES = 359
EXPECTED_MARKETS = 107851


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


def pull_markets_live_and_historical():
    """Frozen pull_market_metadata on /markets, then on /historical/markets (markets that
    passed Kalshi's historical cutoff, Nov 17 as of Dec 27 1 PM PT). Union by ticker, live
    record preferred. Whitelist fields only, exactly as frozen. Restores the 4:23 AM count."""
    live, la = S.pull_market_metadata()
    base = S.API
    S.API = base + "/historical"
    try:
        hist, ha = S.pull_market_metadata()
    finally:
        S.API = base
    markets = {**hist, **live}
    audit = {"live": len(live), "historical": len(hist), "both": len(set(live) & set(hist)),
             "union": len(markets)}
    return markets, audit


def params_of(u):
    return [u["T0"], u["tip"], u["bid0"], u["ask0"], u["order_start_ts"]]


def main():
    t0 = time.time()
    print("[start] C2 Step 2 collection-only rerun v2", flush=True)
    cut_ts, cut_str = S.get_trade_cutoff_epoch()
    espn, espn_audit = S.load_espn_schedule()
    print("[espn]", espn_audit, flush=True)
    # Frozen rule: ESPN scheduled start for every game. No fallback.
    if espn_audit.get("games") != EXPECTED_GAMES:
        raise SystemExit(f"ESPN returned {espn_audit.get('games')} games, need {EXPECTED_GAMES}; stopping")
    markets, m_audit = pull_markets_live_and_historical()
    print("[markets]", m_audit, flush=True)
    if len(markets) != EXPECTED_MARKETS:
        raise SystemExit(f"market list {len(markets)} != {EXPECTED_MARKETS} (4:23 AM run); stopping")
    tips, tips_audit = S.build_event_tips(markets, espn)
    print("[tips]", tips_audit, flush=True)
    if tips_audit.get("source_counts", {}).get("espn_scoreboard") != EXPECTED_GAMES:
        raise SystemExit(f"tips not all from ESPN: {tips_audit.get('source_counts')}; stopping")
    scan, scan_audit = S.scan_t60_quotes(markets, tips)
    print("[scanT60]", scan_audit, flush=True)
    universe, ubuild = S.build_universe(markets, tips, scan)
    for tk, u in universe.items():
        u["quote_candle_end_ts"] = scan[tk]["ept"]
        u["order_start_ts"] = max(u["T0"], scan[tk]["ept"])
    del scan, markets
    bad = [tk for tk, u in universe.items() if not ("2026-11-04" <= u["slate_et"] <= MAX_DATE)]
    if bad:
        raise SystemExit(f"date window violation: {bad[:5]}")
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

    # One line per market holds its params, raw trades and both fill versions (fixes resume desync).
    tr_path = OUT / "trades_and_fills.jsonl"
    done = {}
    if tr_path.exists():
        with open(tr_path) as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("error"):
                    continue
                u = universe.get(r["tk"])
                if u is not None and r.get("params") == params_of(u):
                    done[r["tk"]] = True
    todo = sorted(tk for tk in universe if tk not in done)
    print(f"[trades] {len(done)} reusable, {len(todo)} to fetch", flush=True)

    def work(tk):
        u = universe[tk]
        tr, capped, nb, nd = raw_trades_for(tk, u["T0"], u["tip"], cut_ts)
        f_run, n_run = fills_from(tr, u["T0"], u["tip"], u["bid0"], u["ask0"])
        f_cor, n_cor = fills_from(tr, u["order_start_ts"], u["tip"], u["bid0"], u["ask0"])
        return {"tk": tk, "params": params_of(u), "capped": capped, "n_block_fetched": nb,
                "n_dup": nd, "n_no_trade_id": sum(1 for t in tr if not t[3]), "trades": tr,
                "as_run": f_run, "n_as_run": n_run, "corrected": f_cor, "n_corrected": n_cor}

    with open(tr_path, "a") as fo:
        pending = todo
        for attempt in range(3):  # first pass + 2 retry passes, as in the frozen script
            if not pending:
                break
            failed = []
            with ThreadPoolExecutor(max_workers=S.WORKERS) as ex:
                futs = {ex.submit(work, tk): tk for tk in pending}
                for i, fut in enumerate(as_completed(futs), 1):
                    tk = futs[fut]
                    try:
                        rec = fut.result()
                    except Exception:
                        failed.append(tk)
                        continue
                    fo.write(json.dumps(rec, separators=(",", ":")) + "\n")
                    if i % 1000 == 0 or i == len(pending):
                        fo.flush()
                        print(f"[trades] pass {attempt+1} {i}/{len(pending)} failed={len(failed)} "
                              f"elapsed={time.time()-t0:.0f}s http={dict(S.HTTP_STATS)}", flush=True)
            pending = failed
        for tk in pending:  # explicit error placeholders, never treated as no-fill
            fo.write(json.dumps({"tk": tk, "params": params_of(universe[tk]), "error": True}) + "\n")
        fo.flush()

    # Rebuild the authoritative per-market record from the file (last good line wins).
    recs = {}
    with open(tr_path) as f:
        for line in f:
            r = json.loads(line)
            u = universe.get(r["tk"])
            if u is None or r.get("params") != params_of(u):
                continue
            if r.get("error") and r["tk"] in recs and not recs[r["tk"]].get("error"):
                continue
            recs[r["tk"]] = {k: v for k, v in r.items() if k != "trades"}

    # Closing quotes are recomputed in full every run (fast), so they always match the fills.
    by_event = defaultdict(list)
    for tk, r in recs.items():
        if r.get("error"):
            continue
        qs = []
        for ver in ("as_run", "corrected"):
            for vkey, fl in (r[ver] or {}).items():
                if fl:
                    qs.append((f"{ver}:{vkey}", fl["ts"]))
        if qs:
            by_event[universe[tk]["event_code"]].append((tk, universe[tk]["tip"], qs))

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
        return res, inv

    cl_path = OUT / "closing.jsonl"
    cl_err = []
    with open(cl_path, "w") as fc:
        pending = sorted(by_event)
        for attempt in range(3):
            if not pending:
                break
            failed = []
            with ThreadPoolExecutor(max_workers=12) as ex:
                futs = {ex.submit(cwork, c): c for c in pending}
                for i, fut in enumerate(as_completed(futs), 1):
                    code = futs[fut]
                    try:
                        res, inv = fut.result()
                    except Exception:
                        failed.append(code)
                        continue
                    rows = [{"tk": k[0], "variant": k[1], "q": v} for k, v in res.items()]
                    fc.write(json.dumps({"event": code, "invalid_bars": inv, "rows": rows},
                                        separators=(",", ":")) + "\n")
                    if i % 25 == 0 or i == len(pending):
                        fc.flush()
                        print(f"[closing] pass {attempt+1} {i}/{len(pending)} failed={len(failed)}", flush=True)
            pending = failed
        for code in pending:
            fc.write(json.dumps({"event": code, "error": True, "rows": None}) + "\n")
            cl_err.append(code)

    # Meta computed from the files, not from in-run counters.
    def fill_counts(ver):
        c = Counter()
        for r in recs.values():
            if r.get("error"):
                continue
            for vkey, fl in (r[ver] or {}).items():
                if fl:
                    c[vkey] += 1
        return dict(c)
    cl_rows = []
    with open(cl_path) as f:
        for line in f:
            e = json.loads(line)
            cl_rows.extend(e["rows"] or [])
    cov = Counter()
    for row in cl_rows:
        cov[(row["variant"].split(":")[0], row["q"] is not None)] += 1
    meta = {"version": "v2", "trade_cutoff": cut_str, "espn": espn_audit, "markets": m_audit,
            "tips": tips_audit, "scan": scan_audit, "universe": ubuild,
            "overlap_with_0423_run": overlap,
            "candle_end_after_T0": sum(1 for u in universe.values() if u["quote_candle_end_ts"] > u["T0"]),
            "markets_recorded": len(recs),
            "markets_missing": len(set(universe) - set(recs)),
            "trade_error_markets": sorted(tk for tk, r in recs.items() if r.get("error")),
            "capped_markets": sum(1 for r in recs.values() if r.get("capped")),
            "trades_without_id": sum(r.get("n_no_trade_id", 0) for r in recs.values()),
            "fills_as_run": fill_counts("as_run"), "fills_corrected": fill_counts("corrected"),
            "closing_events": len(by_event), "closing_error_events": cl_err,
            "closing_quote_found": {f"{k[0]}": v for k, v in cov.items() if k[1]},
            "closing_quote_missing": {f"{k[0]}": v for k, v in cov.items() if not k[1]},
            "elapsed_s": round(time.time() - t0), "scored": False,
            "note": "Collection only. Not scored. No settlement or result field read."}
    (OUT / "collect_meta.json").write_text(json.dumps(meta, indent=1))
    print("[done]", json.dumps({k: meta[k] for k in ("universe", "markets_recorded", "markets_missing",
                                                    "capped_markets", "fills_as_run", "fills_corrected",
                                                    "closing_quote_found", "closing_quote_missing",
                                                    "elapsed_s")}), flush=True)


if __name__ == "__main__":
    main()
