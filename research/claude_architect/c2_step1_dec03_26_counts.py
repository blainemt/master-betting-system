#!/usr/bin/env python3
"""C2 Step 1 — EXACT counts-only check on Dec 3-26, 2026 regular NBA props.
Uses /tmp/c2_dec03_26_batches.json (derived from discovery_quotes_le_2026_12_26.parquet,
NO settlements, NO Dec 27+ rows) and Kalshi public batch 1-min candlesticks:
  GET /trade-api/v2/markets/candlesticks?market_tickers=...&period_interval=1
Outputs counts-only JSON (ZERO outcomes/settlements/PNL) to:
  /workspace/master-betting/research/claude_architect/c2_step1_dec03_26_counts.json
"""
import json, time, urllib.request, urllib.error
from pathlib import Path
from collections import defaultdict

BATCH_FILE = "/tmp/c2_dec03_26_batches.json"
OUT_FILE = "/workspace/master-betting/research/claude_architect/c2_step1_dec03_26_counts.json"
API = "https://api.elections.kalshi.com/trade-api/v2/markets/candlesticks"

def fetch_json(url, retries=6):
    delay = 0.25
    for i in range(retries):
        req = urllib.request.Request(url, headers={"User-Agent": "c2-counts-only/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                time.sleep(min(8.0, delay * (2 ** i)))
                continue
            raise
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(min(8.0, delay * (2 ** i)))
    raise RuntimeError("exhausted retries")

def main():
    t0 = time.time()
    batches = json.load(open(BATCH_FILE))
    # Flatten chunks <= 35 tickers (stdlib urllib has no 512KB cap!)
    chunks = []
    for b in batches:
        items = b["items"]
        for i in range(0, len(items), 50):
            chunks.append((b["game_key"], b["game_date_pt"], b["start_ts"], b["end_ts"], items[i:i+50]))

    total = 0
    returned = 0
    missing_tickers = 0
    err_chunks = 0
    http_calls = 0

    all_games, all_dates, all_psg = set(), set(), set()
    ret_games, ret_dates, ret_psg = set(), set(), set()
    traded_in = traded_all = 0

    yes_s_in = yes_s_all = yes_at_all = yes_b_only = yes_s_vol10 = yes_s_vol50 = 0
    no_s_in = no_s_all = no_at_all = no_b_only = no_s_vol10 = no_s_vol50 = 0
    either_in = either_all = both_in = 0

    yes_games, yes_dates, yes_psg = set(), set(), set()
    no_games, no_dates, no_psg = set(), set(), set()
    either_games, either_dates = set(), set()

    by_spread = defaultdict(lambda: defaultdict(int))
    by_series = defaultdict(lambda: defaultdict(int))
    by_date = defaultdict(lambda: defaultdict(int))
    boundary_examples = []
    # Also track YES/NO strict fill counts at tighter/wider quote thresholds
    # and check fractional-cent trades (yes_price_dollars not multiple of 0.01)
    frac_cent_lows = 0

    for idx, (gk, dt, s_ts, e_ts, items) in enumerate(chunks):
        tks = ",".join(x[0] for x in items)
        url = f"{API}?market_tickers={tks}&start_ts={s_ts}&end_ts={e_ts}&period_interval=1"
        http_calls += 1
        try:
            j = fetch_json(url)
        except Exception as exc:
            err_chunks += 1
            total += len(items)
            continue
        if idx + 1 < len(chunks):
            time.sleep(0.12)
        by_t = {m.get("market_ticker") or m.get("ticker"): (m.get("candlesticks") or []) for m in (j.get("markets") or [])}

        for tk, ser, pl, snap, tip, bid, ask in items:
            total += 1
            assert dt <= "2026-12-26", f"DATE LEAK {dt}"
            all_games.add(gk); all_dates.add(dt); all_psg.add((gk, ser, pl))
            cs = by_t.get(tk)
            if cs is None:
                missing_tickers += 1
                continue
            returned += 1
            ret_games.add(gk); ret_dates.add(dt); ret_psg.add((gk, ser, pl))
            sp_c = int(round((ask - bid) * 100))
            sb = "2c" if sp_c == 2 else ("3-4c" if sp_c <= 4 else "5-10c")

            min_l_in = min_l_all = float("inf")
            max_h_in = max_h_all = float("-inf")
            yes_sv = no_sv = 0.0
            has_frac = False
            for c in cs:
                vol = float(c.get("volume_fp") or c.get("volume") or 0.0)
                if vol <= 0:
                    continue
                ept = int(c["end_period_ts"])
                if ept <= snap or ept - 60 >= tip:
                    continue
                p = c.get("price") or {}
                lo_s = p.get("low_dollars") if "low_dollars" in p else p.get("low")
                hi_s = p.get("high_dollars") if "high_dollars" in p else p.get("high")
                interior = (ept - 60 >= snap) and (ept <= tip)
                if lo_s is not None:
                    lo = float(lo_s)
                    if abs(lo * 100 - round(lo * 100)) > 1e-4:
                        has_frac = True
                    if lo < min_l_all: min_l_all = lo
                    if interior and lo < min_l_in: min_l_in = lo
                    if lo < bid - 1e-6:
                        yes_sv += vol
                if hi_s is not None:
                    hi = float(hi_s)
                    if abs(hi * 100 - round(hi * 100)) > 1e-4:
                        has_frac = True
                    if hi > max_h_all: max_h_all = hi
                    if interior and hi > max_h_in: max_h_in = hi
                    if hi > ask + 1e-6:
                        no_sv += vol

            if has_frac:
                frac_cent_lows += 1
            tr_in = min_l_in < float("inf")
            tr_all = min_l_all < float("inf")
            if tr_in: traded_in += 1
            if tr_all: traded_all += 1

            y_si = min_l_in < bid - 1e-6
            y_sa = min_l_all < bid - 1e-6
            y_aa = min_l_all <= bid + 1e-6
            n_si = max_h_in > ask + 1e-6
            n_sa = max_h_all > ask + 1e-6
            n_aa = max_h_all >= ask - 1e-6

            if y_si:
                yes_s_in += 1
                yes_games.add(gk); yes_dates.add(dt); yes_psg.add((gk, ser, pl))
                if yes_sv >= 10: yes_s_vol10 += 1
                if yes_sv >= 50: yes_s_vol50 += 1
            if y_sa:
                yes_s_all += 1
                if not y_si:
                    yes_b_only += 1
                    if len(boundary_examples) < 5:
                        boundary_examples.append({"side": "yes", "tk": tk, "snap": snap, "tip": tip, "bid": bid, "ask": ask, "min_l_all": min_l_all})
            if y_aa: yes_at_all += 1

            if n_si:
                no_s_in += 1
                no_games.add(gk); no_dates.add(dt); no_psg.add((gk, ser, pl))
                if no_sv >= 10: no_s_vol10 += 1
                if no_sv >= 50: no_s_vol50 += 1
            if n_sa:
                no_s_all += 1
                if not n_si:
                    no_b_only += 1
                    if len(boundary_examples) < 10:
                        boundary_examples.append({"side": "no", "tk": tk, "snap": snap, "tip": tip, "bid": bid, "ask": ask, "max_h_all": max_h_all})
            if n_aa: no_at_all += 1

            if y_si or n_si:
                either_in += 1
                either_games.add(gk); either_dates.add(dt)
            if y_sa or n_sa: either_all += 1
            if y_si and n_si: both_in += 1

            for d, k in ((by_spread, sb), (by_series, ser), (by_date, dt)):
                d[k]["n"] += 1
                if tr_in: d[k]["traded_in"] += 1
                if y_si: d[k]["yes_strict_in"] += 1
                if y_aa: d[k]["yes_at_bid_all"] += 1
                if n_si: d[k]["no_strict_in"] += 1
                if n_aa: d[k]["no_at_ask_all"] += 1

    out = {
        "window": "2026-12-03..2026-12-26 (quote_time_log T60, Dec 27+ strictly excluded)",
        "counts_only": True,
        "settlements_opened": False,
        "runtime_sec": round(time.time() - t0, 1),
        "http_calls": http_calls,
        "err_chunks": err_chunks,
        "missing_tickers": missing_tickers,
        "universe": {
            "markets_input": total,
            "markets_returned": returned,
            "psg": len(ret_psg),
            "games": len(ret_games),
            "dates": len(ret_dates),
            "date_list": sorted(ret_dates),
        },
        "fills": {
            "traded_in": traded_in,
            "traded_all": traded_all,
            "frac_cent_markets": frac_cent_lows,
            "yes_strict_in": yes_s_in,
            "yes_strict_all": yes_s_all,
            "yes_boundary_only": yes_b_only,
            "yes_at_bid_all": yes_at_all,
            "yes_strict_psg": len(yes_psg),
            "yes_strict_games": len(yes_games),
            "yes_strict_dates": len(yes_dates),
            "yes_strict_vol_ge_10": yes_s_vol10,
            "yes_strict_vol_ge_50": yes_s_vol50,
            "no_strict_in": no_s_in,
            "no_strict_all": no_s_all,
            "no_boundary_only": no_b_only,
            "no_at_ask_all": no_at_all,
            "no_strict_psg": len(no_psg),
            "no_strict_games": len(no_games),
            "no_strict_dates": len(no_dates),
            "no_strict_vol_ge_10": no_s_vol10,
            "no_strict_vol_ge_50": no_s_vol50,
            "either_strict_in": either_in,
            "either_strict_all": either_all,
            "both_strict_in": both_in,
            "either_games": len(either_games),
            "either_dates": len(either_dates),
            "total_side_fills_in": yes_s_in + no_s_in,
            "total_side_fills_all": yes_s_all + no_s_all,
        },
        "by_spread": {k: dict(v) for k, v in sorted(by_spread.items())},
        "by_series": {k: dict(v) for k, v in sorted(by_series.items())},
        "by_date": {k: dict(v) for k, v in sorted(by_date.items())},
        "boundary_examples": boundary_examples,
    }
    Path(OUT_FILE).write_text(json.dumps(out, indent=2))
    print(json.dumps({k: out[k] for k in ("runtime_sec","http_calls","err_chunks","missing_tickers","universe","fills")}, indent=2))
    print("BY_SPREAD:", json.dumps(out["by_spread"]))
    print("BY_SERIES:", json.dumps(out["by_series"]))

if __name__ == "__main__":
    main()
