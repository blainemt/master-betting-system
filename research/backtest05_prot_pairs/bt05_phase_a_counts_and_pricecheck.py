#!/usr/bin/env python3
"""Backtest 05 Phase A: Step 1 (filtered counts, NO RESULTS) & Step 2 (quote_time_log price check).

Strict zero-leakage guarantees:
- NEVER stores or reads result, settlement_value, settlement_value_dollars, settlement_ts, expiration_value.
- NEVER touches protected live DBs (master.db, pm.db, snapshots.db, :8787) or odds_hist.db.
- Excludes all slate dates >= 2026-12-27.
"""
import csv
import datetime
import glob
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from decimal import Decimal
from zoneinfo import ZoneInfo

import pyarrow.parquet as pq

BASE = "https://api.elections.kalshi.com/trade-api/v2"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
OUT_DIR = "/workspace/master-betting/research/backtest05_prot_pairs"
QTL_DIR = "/workspace/master-betting/research/model_continuous/quote_time_log/log"
ET = ZoneInfo("America/New_York")

PROT_TO_REG = {
    "KXNBAPTSPROT": "KXNBAPTS",
    "KXNBAREBPROT": "KXNBAREB",
    "KXNBAASTPROT": "KXNBAAST",
    "KXNBA3PTPROT": "KXNBA3PT",
    "KXNBAPRAPROT": "KXNBAPRA",
}
REG_SERIES = set(PROT_TO_REG.values())
SERIES_5 = list(PROT_TO_REG.keys())
MONTHS = {"JAN":1,"FEB":2,"MAR":3,"APR":4,"MAY":5,"JUN":6,"JUL":7,"AUG":8,"SEP":9,"OCT":10,"NOV":11,"DEC":12}
TEAM_NORM = {"GS": "GSW", "SA": "SAS", "NO": "NOP", "NY": "NYK", "WSH": "WAS", "UTAH": "UTA", "PHO": "PHX"}

DATE_MIN = "2026-11-04"
DATE_MAX = "2026-12-26"

def get_json(url, retries=5):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bt05-phase-a/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < retries - 1:
                time.sleep(1.5 * (2 ** i))
                continue
            body = ""
            try:
                body = e.read().decode()[:200]
            except Exception:
                pass
            raise RuntimeError(f"HTTP {e.code} for {url[:120]}: {body}")
        except Exception:
            if i < retries - 1:
                time.sleep(1.0 * (i + 1))
                continue
            raise

def to_cents_float(x):
    """Exact rounded cents (as int) and float dollars, or None."""
    if x is None or x == "":
        return None
    d = Decimal(str(x))
    return float(d), int((d * 100).to_integral_value())

def parse_ticker(tk):
    """Parse KXNBAPTSPROT-26NOV04MIALAC-LACBLOPEZ11-6 -> (series, sdate, game_code, matchup, player, line)."""
    parts = (tk or "").split("-")
    if len(parts) < 4:
        return None
    series, ev_part, player = parts[0], parts[1], parts[2]
    line = "-".join(parts[3:])
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})([A-Z]+)$", ev_part)
    if not m:
        return None
    yy, mmm, dd, matchup = m.groups()
    if mmm not in MONTHS:
        return None
    sdate = f"20{yy}-{MONTHS[mmm]:02d}-{int(dd):02d}"
    return {
        "series": series,
        "sdate": sdate,
        "game_code": ev_part,
        "matchup": matchup,
        "player": player,
        "player_stat_game": f"{series}|{ev_part}|{player}",
        "line": line,
    }

def reg_twin(tk, series):
    reg_s = PROT_TO_REG[series]
    assert tk.startswith(series + "-")
    return reg_s + tk[len(series):]

def iso_to_ts(s):
    if not s:
        return None
    return int(datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())

def run_step2_price_check():
    print("=== STEP 2: Price check (Kalshi 1m candle vs quote_time_log, regular NBA props) ===", flush=True)
    files = sorted(glob.glob(os.path.join(QTL_DIR, "snap_*.parquet")))
    # Group files by calendar date extracted from filename snap_YYYYMMDDTHHMMZ.parquet
    by_day = defaultdict(list)
    for f in files:
        bn = os.path.basename(f)
        m = re.match(r"snap_(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})Z\.parquet", bn)
        if not m:
            continue
        day = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        if "2026-12-03" <= day <= "2026-12-27":
            by_day[day].append(f)

    # Pick up to 2 snapshots per day (preferring active evening/afternoon UTC slots with NBA pregame props)
    chosen = []
    for day in sorted(by_day.keys()):
        fs = by_day[day]
        # pick ~2-3 evenly spaced files per day
        if len(fs) <= 2:
            chosen.extend(fs)
        else:
            chosen.append(fs[len(fs)//3])
            chosen.append(fs[(2*len(fs))//3])

    series_seen_all = set()
    # Collect up to 100 unique tickers per snapshot, preferring near T-60m when available
    batches = []
    for f in chosen:
        try:
            tbl = pq.read_table(
                f,
                columns=["series", "ticker", "snapshot_ts_utc", "game_date_pt", "minutes_to_tip", "pregame", "yes_ask", "yes_bid", "side"],
            )
        except Exception as e:
            print(f"  warn reading {f}: {e}", flush=True)
            continue
        d = tbl.to_pydict()
        # Keep only regular paired NBA props, side == 'yes', pregame == True, game_date_pt <= 2026-12-26
        rows_near = []
        rows_other = []
        seen_tk = set()
        snap_ts = None
        for i in range(len(d["series"])):
            ser = d["series"][i]
            if ser not in REG_SERIES:
                continue
            series_seen_all.add(ser)
            if d["side"][i] != "yes":
                continue
            if not d["pregame"][i]:
                continue
            gdate = d["game_date_pt"][i]
            if not gdate or gdate > DATE_MAX or gdate < "2026-12-01":
                continue
            ya = d["yes_ask"][i]
            yb = d["yes_bid"][i]
            if ya is None or ya <= 0 or ya >= 1:
                continue
            tk = d["ticker"][i]
            if tk in seen_tk:
                continue
            seen_tk.add(tk)
            sts_str = d["snapshot_ts_utc"][i]
            try:
                sts = iso_to_ts(sts_str)
            except Exception:
                continue
            if snap_ts is None:
                snap_ts = sts
            mtt = d["minutes_to_tip"][i]
            rec = {
                "ticker": tk,
                "series": ser,
                "game_date_pt": gdate,
                "snap_ts": sts,
                "snap_ts_utc": sts_str,
                "minutes_to_tip": float(mtt) if mtt is not None else None,
                "qtl_ask": float(ya),
                "qtl_bid": float(yb) if yb is not None else None,
            }
            if mtt is not None and 45 <= float(mtt) <= 75:
                rows_near.append(rec)
            else:
                rows_other.append(rec)
        # Take up to 100 tickers (prioritizing near T-60m)
        picked = rows_near[:100]
        if len(picked) < 100:
            step = max(1, len(rows_other) // max(1, (100 - len(picked))))
            for r in rows_other[::step]:
                if len(picked) >= 100:
                    break
                picked.append(r)
        if picked:
            batches.append((os.path.basename(f), picked))

    # Also check whether KXNBAPRA exists anywhere across ALL files (quick metadata check)
    has_pra = "KXNBAPRA" in series_seen_all
    print(f"  Selected {len(batches)} snapshots covering {sum(len(b[1]) for b in batches)} candidate regular prop quotes; series seen: {sorted(series_seen_all)}", flush=True)

    # Fetch 1m candlesticks in [min_ts - 120, max_ts + 60] (each snapshot takes ~1-2 min to run so keep window <= 10 min)
    comparisons = []
    no_candle_60s = 0
    errors = 0

    def check_batch(item):
        fn, recs = item
        min_ts = min(r["snap_ts"] for r in recs)
        max_ts = max(r["snap_ts"] for r in recs)
        # Cap window to 10 min; 100 tickers * 10 min = 1000 << 10000
        start_ts = min_ts - 120
        end_ts = min(max_ts + 60, start_ts + 900)
        q = urllib.parse.urlencode({
            "market_tickers": ",".join(r["ticker"] for r in recs),
            "start_ts": str(start_ts),
            "end_ts": str(end_ts),
            "period_interval": "1",
        })
        d = get_json(f"{BASE}/markets/candlesticks?{q}")
        by_tk = {}
        for entry in d.get("markets", []):
            by_tk[entry.get("market_ticker")] = entry.get("candlesticks", [])
        out_ok = []
        out_miss = 0
        for r in recs:
            cands = by_tk.get(r["ticker"], [])
            best = None
            best_abs = 999999
            best_prior = None
            best_prior_lag = 999999
            for c in cands:
                ets = c.get("end_period_ts")
                a = (c.get("yes_ask") or {}).get("close_dollars")
                b = (c.get("yes_bid") or {}).get("close_dollars")
                if ets is None or a is None:
                    continue
                diff_s = ets - r["snap_ts"]  # >0 means candle closes after snap
                ad = abs(diff_s)
                if ad <= 60:
                    # tie-break preferring candle closing <= snap_ts
                    if ad < best_abs or (ad == best_abs and diff_s <= 0):
                        best_abs = ad
                        best = (ets, float(a), float(b) if b is not None else None, diff_s)
                if 0 <= (r["snap_ts"] - ets) <= 60:
                    lag = r["snap_ts"] - ets
                    if lag < best_prior_lag:
                        best_prior_lag = lag
                        best_prior = (ets, float(a), float(b) if b is not None else None, -lag)
            if best is None:
                out_miss += 1
                continue
            ets, ca, cb, diff_s = best
            ask_diff_c = round((ca - r["qtl_ask"]) * 100, 4)
            rec = {
                "snapshot_file": fn,
                "ticker": r["ticker"],
                "series": r["series"],
                "game_date_pt": r["game_date_pt"],
                "minutes_to_tip": r["minutes_to_tip"],
                "snap_ts": r["snap_ts"],
                "candle_end_ts": ets,
                "time_diff_s": diff_s,
                "qtl_ask": r["qtl_ask"],
                "candle_ask": ca,
                "qtl_bid": r["qtl_bid"],
                "candle_bid": cb,
                "ask_diff_cents": ask_diff_c,
                "abs_ask_diff_cents": abs(ask_diff_c),
                "has_prior_60s": best_prior is not None,
                "prior_ask_diff_cents": round((best_prior[1] - r["qtl_ask"]) * 100, 4) if best_prior else None,
            }
            out_ok.append(rec)
        return out_ok, out_miss

    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(check_batch, b) for b in batches]
        for fut in as_completed(futs):
            try:
                ok, miss = fut.result()
                comparisons.extend(ok)
                no_candle_60s += miss
            except Exception as e:
                errors += 1
                print(f"  step2 batch err: {e}", flush=True)

    # Summarize
    def summarize_slice(rows):
        if not rows:
            return {"n": 0}
        diffs = sorted(r["abs_ask_diff_cents"] for r in rows)
        signed = [r["ask_diff_cents"] for r in rows]
        n = len(rows)
        exact = sum(1 for d in diffs if d <= 0.001)
        w1 = sum(1 for d in diffs if d <= 1.001)
        w2 = sum(1 for d in diffs if d <= 2.001)
        w5 = sum(1 for d in diffs if d <= 5.001)
        return {
            "n": n,
            "exact_0c": exact,
            "exact_0c_pct": round(100 * exact / n, 2),
            "within_1c": w1,
            "within_1c_pct": round(100 * w1 / n, 2),
            "within_2c": w2,
            "within_2c_pct": round(100 * w2 / n, 2),
            "within_5c": w5,
            "within_5c_pct": round(100 * w5 / n, 2),
            "mean_abs_cents": round(sum(diffs) / n, 3),
            "median_abs_cents": round(diffs[n // 2], 3),
            "p95_abs_cents": round(diffs[int(0.95 * (n - 1))], 3),
            "max_abs_cents": round(diffs[-1], 3),
            "mean_signed_cents_candle_minus_qtl": round(sum(signed) / n, 3),
        }

    near_t60 = [r for r in comparisons if r["minutes_to_tip"] is not None and 45 <= r["minutes_to_tip"] <= 75]
    prior_only = [
        {"abs_ask_diff_cents": abs(r["prior_ask_diff_cents"]), "ask_diff_cents": r["prior_ask_diff_cents"]}
        for r in comparisons if r["has_prior_60s"]
    ]
    # Also breakdown ask in [0.80, 0.97]
    high_prob = [r for r in comparisons if 0.80 <= r["qtl_ask"] <= 0.97]
    by_ser = {}
    for ser in sorted({r["series"] for r in comparisons}):
        by_ser[ser] = summarize_slice([r for r in comparisons if r["series"] == ser])
    dates_comp = sorted({r["game_date_pt"] for r in comparisons})
    by_date = {}
    for dt in dates_comp:
        by_date[dt] = summarize_slice([r for r in comparisons if r["game_date_pt"] == dt])

    # Top mismatches (to diagnose if any)
    big_diffs = sorted([r for r in comparisons if r["abs_ask_diff_cents"] > 1.001], key=lambda x: -x["abs_ask_diff_cents"])[:10]

    overall = summarize_slice(comparisons)
    passed = (overall.get("n", 0) >= 200) and (overall.get("within_1c_pct", 0) >= 95.0)
    res = {
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "snapshots_sampled": len(batches),
        "candidate_pairs": sum(len(b[1]) for b in batches),
        "no_candle_within_60s": no_candle_60s,
        "batch_errors": errors,
        "dates_compared": dates_comp,
        "num_dates_compared": len(dates_comp),
        "series_seen": sorted(series_seen_all),
        "has_kxnbapra_in_sampled_qtl": has_pra,
        "overall_abs_le_60s": overall,
        "prior_candle_0_to_60s": summarize_slice(prior_only),
        "near_t60_45_to_75m": summarize_slice(near_t60),
        "qtl_ask_080_to_097": summarize_slice(high_prob),
        "by_series": by_ser,
        "by_date": by_date,
        "top_diffs_gt_1c": big_diffs,
        "step2_gate_pass": passed,
        "gate_rule": "n >= 200 and within_1c_pct >= 95.0",
    }
    out_path = os.path.join(OUT_DIR, "bt05_step2_price_check_2026-12-26.json")
    with open(out_path, "w") as f:
        json.dump(res, f, indent=2)
    print(f"  STEP 2 RESULT: n={overall.get('n',0)} | exact={overall.get('exact_0c_pct')}% | <=1c={overall.get('within_1c_pct')}% | <=2c={overall.get('within_2c_pct')}% | p95={overall.get('p95_abs_cents')}c | max={overall.get('max_abs_cents')}c | PASS={passed}", flush=True)
    print(f"  prior 0..60s: {res['prior_candle_0_to_60s']}", flush=True)
    print(f"  near T-60 (45-75m): {res['near_t60_45_to_75m']}", flush=True)
    print(f"  ask 0.80-0.97: {res['qtl_ask_080_to_097']}", flush=True)
    return res

def fetch_all_live_markets(series):
    out = []
    cursor = ""
    for _ in range(120):
        u = f"{BASE}/markets?series_ticker={series}&limit=1000" + (f"&cursor={urllib.parse.quote(cursor)}" if cursor else "")
        d = get_json(u)
        ms = d.get("markets", [])
        for m in ms:
            tk = m.get("ticker", "")
            if not tk.startswith(series + "-"):
                continue
            # STRICT ALLOWLIST: zero result/settlement fields!
            out.append({
                "ticker": tk,
                "event_ticker": m.get("event_ticker", ""),
                "open_time": m.get("open_time", ""),
                "close_time": m.get("close_time", ""),
                "status": m.get("status", ""),
                "series": series,
            })
        cursor = d.get("cursor") or ""
        if not cursor or not ms:
            break
    return out

def fetch_espn_schedule(dates):
    # Fetch each date plus next day so postponed games show up cleanly
    s = set(dates)
    for dt in list(dates):
        d0 = datetime.date.fromisoformat(dt)
        s.add((d0 + datetime.timedelta(days=1)).isoformat())
    all_d = sorted(s)
    sched_map = {}  # (espn_et_date, matchup) -> (sched_ts_utc, espn_et_date)
    # Also index by matchup -> list of (espn_et_date, sched_ts_utc) to spot postponed games
    by_matchup = defaultdict(list)

    def one(sd):
        ymd = sd.replace("-", "")
        d = get_json(f"{ESPN}?dates={ymd}")
        rows = []
        for ev in d.get("events", []):
            comp = (ev.get("competitions") or [{}])[0]
            dt = comp.get("date") or ev.get("date")
            if not dt:
                continue
            dt_utc = datetime.datetime.fromisoformat(dt.replace("Z", "+00:00"))
            et_date = dt_utc.astimezone(ET).date().isoformat()
            ts = int(dt_utc.timestamp())
            teams = {}
            for c in comp.get("competitors", []):
                ab = c.get("team", {}).get("abbreviation", "")
                ab = TEAM_NORM.get(ab, ab)
                teams[c.get("homeAway")] = ab
            if teams.get("away") and teams.get("home"):
                mu = f"{teams['away']}{teams['home']}"
                rows.append((sd, et_date, mu, ts, dt))
        return rows

    with ThreadPoolExecutor(max_workers=4) as ex:
        for rows in ex.map(one, all_d):
            for sd, et_date, mu, ts, dt_iso in rows:
                sched_map[(et_date, mu)] = (ts, dt_iso)
                # Also record under ESPN query date if different (e.g. postponed?)
                if (sd, mu) not in sched_map:
                    by_matchup[(sd, mu)].append((et_date, ts, dt_iso))
    return sched_map, by_matchup

def tally_add(bucket_sets, m):
    bucket_sets["markets"] += 1
    bucket_sets["psg"].add(m["psg"])
    bucket_sets["games"].add(m["game_code"])
    bucket_sets["dates"].add(m["sdate"])

def new_bucket():
    return {"markets": 0, "psg": set(), "games": set(), "dates": set()}

def fmt_bucket(b):
    return {
        "markets": b["markets"],
        "player_stat_games": len(b["psg"]),
        "games": len(b["games"]),
        "dates": len(b["dates"]),
    }

def run_step1_filtered_counts():
    print("\n=== STEP 1: Filtered counts (Nov 4 - Dec 26, NO RESULTS) ===", flush=True)
    now_ts = int(time.time())

    # 1) Fetch live catalogs for the 5 paired Protected series
    all_raw = []
    for s in SERIES_5:
        ms = fetch_all_live_markets(s)
        print(f"  catalog {s}: {len(ms)} live markets", flush=True)
        all_raw.extend(ms)

    # Filter to DATE_MIN..DATE_MAX
    s1_raw = []
    skip_outside_dates = 0
    skip_bad_ticker = 0
    for m in all_raw:
        p = parse_ticker(m["ticker"])
        if not p:
            skip_bad_ticker += 1
            continue
        if p["sdate"] < DATE_MIN or p["sdate"] > DATE_MAX:
            skip_outside_dates += 1
            continue
        m.update(p)
        m["psg"] = p["player_stat_game"]
        s1_raw.append(m)

    all_dates = sorted({m["sdate"] for m in s1_raw})
    print(f"  Step 1a live paired Nov 4-Dec 26: {len(s1_raw)} markets, {len(all_dates)} dates ({all_dates[0]}..{all_dates[-1]}); outside_dates={skip_outside_dates} bad_ticker={skip_bad_ticker}", flush=True)

    # 2) Fetch ESPN scheduled start times (no scores/box scores)
    sched_map, by_matchup = fetch_espn_schedule(all_dates)
    print(f"  ESPN games mapped (by ET date): {len(sched_map)}", flush=True)

    # Sequential funnel buckets
    b_raw = new_bucket()
    b_sched_match = new_bucket()
    b_open_t60 = new_bucket()
    b_has_ba_90m = new_bucket()
    b_ask_80_97 = new_bucket()        # doc 05 original rule
    b_bid_gt0 = new_bucket()
    b_spread_le10 = new_bucket()
    b_age_le10 = new_bucket()         # MAIN FILTER

    # Extra tracking for postponed/dropped games
    no_espn_match_games = set()
    postponed_date_mismatch_games = set()
    closed_before_t60 = 0
    opened_after_t60 = 0
    future_t60 = 0
    bad_times = 0

    live_by_t60 = defaultdict(list)
    for m in s1_raw:
        tally_add(b_raw, m)
        key = (m["sdate"], m["matchup"])
        sc = sched_map.get(key)
        if not sc:
            # Check if postponed/shifted date
            if by_matchup.get(key):
                postponed_date_mismatch_games.add((m["sdate"], m["game_code"], by_matchup[key][0][0]))
            else:
                no_espn_match_games.add((m["sdate"], m["game_code"]))
            continue
        sched_ts, dt_iso = sc
        t60 = sched_ts - 3600
        if t60 > now_ts:
            future_t60 += 1
            continue
        m["sched_ts"] = sched_ts
        m["sched_iso"] = dt_iso
        m["t60"] = t60
        tally_add(b_sched_match, m)

        ot = iso_to_ts(m["open_time"])
        ct = iso_to_ts(m["close_time"])
        if ot is None or ct is None:
            bad_times += 1
            continue
        if ot > t60:
            opened_after_t60 += 1
            continue
        if ct <= t60:
            closed_before_t60 += 1
            continue
        tally_add(b_open_t60, m)
        live_by_t60[t60].append(m)

    print(f"  After ESPN ET date match: {fmt_bucket(b_sched_match)} | no_match_games={len(no_espn_match_games)} postponed_games={len(postponed_date_mismatch_games)}", flush=True)
    if no_espn_match_games:
        print(f"    no_espn_match_games sample: {sorted(no_espn_match_games)[:10]}", flush=True)
    if postponed_date_mismatch_games:
        print(f"    postponed_date_mismatch_games: {sorted(postponed_date_mismatch_games)[:10]}", flush=True)
    print(f"  After open_time<=T-60m & close_time>T-60m: {fmt_bucket(b_open_t60)} | opened_after={opened_after_t60} closed_before={closed_before_t60}", flush=True)

    # 3) Fetch 1m candlesticks for all open-at-T-60m Protected markets in [T-150m, T-60m]
    batches = []
    for t60, ms in sorted(live_by_t60.items()):
        for i in range(0, len(ms), 100):
            batches.append((t60, ms[i:i+100]))
    print(f"  Fetching Protected 1m candlesticks: {len(batches)} batches (90m window, 3 workers)...", flush=True)

    def fetch_prot_batch(item):
        t60, ms = item
        tks = [m["ticker"] for m in ms]
        q = urllib.parse.urlencode({
            "market_tickers": ",".join(tks),
            "start_ts": str(t60 - 90 * 60),
            "end_ts": str(t60),
            "period_interval": "1",
        })
        d = get_json(f"{BASE}/markets/candlesticks?{q}")
        by_tk = {}
        for entry in d.get("markets", []):
            tk = entry.get("market_ticker")
            best_ts = -1
            best = None
            for c in entry.get("candlesticks", []):
                ets = c.get("end_period_ts")
                if ets is None or ets > t60:
                    continue
                b = (c.get("yes_bid") or {}).get("close_dollars")
                a = (c.get("yes_ask") or {}).get("close_dollars")
                if b is not None and a is not None and ets > best_ts:
                    best_ts = ets
                    best = (ets, b, a, c.get("volume_fp"))
            by_tk[tk] = best
        return t60, ms, by_tk

    prot_quotes_path = os.path.join(OUT_DIR, "bt05_phase_a_prot_quotes_nov04_dec26.jsonl")
    qual_doc05 = []  # ask in [0.80, 0.97]
    prot_errors = 0
    done = 0

    with open(prot_quotes_path, "w") as out_f, ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(fetch_prot_batch, b) for b in batches]
        for fut in as_completed(futs):
            done += 1
            try:
                t60, ms, by_tk = fut.result()
            except Exception as e:
                prot_errors += 1
                print(f"  prot batch err ({done}/{len(batches)}): {e}", flush=True)
                continue
            for m in ms:
                qres = by_tk.get(m["ticker"])
                if not qres:
                    continue
                ets, b_str, a_str, vol = qres
                bf, bc = to_cents_float(b_str)
                af, ac = to_cents_float(a_str)
                age_s = t60 - ets
                spread_c = ac - bc
                tally_add(b_has_ba_90m, m)
                in_80_97 = (80 <= ac <= 97)
                in_bid_gt0 = in_80_97 and (bc > 0)
                in_spread_le10 = in_bid_gt0 and (spread_c <= 10)
                in_main = in_spread_le10 and (age_s <= 600)
                if in_80_97:
                    tally_add(b_ask_80_97, m)
                    rec = {
                        "ticker": m["ticker"],
                        "reg_ticker": reg_twin(m["ticker"], m["series"]),
                        "series": m["series"],
                        "sdate": m["sdate"],
                        "game_code": m["game_code"],
                        "player": m["player"],
                        "psg": m["psg"],
                        "line": m["line"],
                        "sched_ts": m["sched_ts"],
                        "t60": t60,
                        "candle_end_ts": ets,
                        "age_s": age_s,
                        "prot_bid": bf,
                        "prot_ask": af,
                        "prot_bid_c": bc,
                        "prot_ask_c": ac,
                        "spread_c": spread_c,
                        "vol_fp": vol,
                        "in_doc05": True,
                        "in_bid_gt0": in_bid_gt0,
                        "in_spread_le10": in_spread_le10,
                        "in_main": in_main,
                    }
                    out_f.write(json.dumps(rec) + "\n")
                    qual_doc05.append(rec)
                if in_bid_gt0:
                    tally_add(b_bid_gt0, m)
                if in_spread_le10:
                    tally_add(b_spread_le10, m)
                if in_main:
                    tally_add(b_age_le10, m)
            if done % 100 == 0 or done == len(batches):
                print(f"    prot progress {done}/{len(batches)} (doc05={b_ask_80_97['markets']}, main={b_age_le10['markets']}, errs={prot_errors})", flush=True)

    # 4) Fetch regular twin 1m candles for all qual_doc05 markets, checking EXACT SAME MINUTE match!
    # Group by t60
    reg_by_t60 = defaultdict(list)
    for r in qual_doc05:
        reg_by_t60[r["t60"]].append(r)
    reg_batches = []
    for t60, rs in sorted(reg_by_t60.items()):
        for i in range(0, len(rs), 100):
            reg_batches.append((t60, rs[i:i+100]))
    print(f"  Fetching Regular twin 1m candles for {len(qual_doc05)} doc05 markets ({len(reg_batches)} batches, 90m window)...", flush=True)

    def fetch_reg_batch(item):
        t60, rs = item
        tks = [r["reg_ticker"] for r in rs]
        q = urllib.parse.urlencode({
            "market_tickers": ",".join(tks),
            "start_ts": str(t60 - 90 * 60),
            "end_ts": str(t60),
            "period_interval": "1",
        })
        d = get_json(f"{BASE}/markets/candlesticks?{q}")
        by_tk = {}
        for entry in d.get("markets", []):
            tk = entry.get("market_ticker")
            # Map ets -> (bid_str, ask_str, vol) AND track latest <= t60
            cmap = {}
            latest_ts = -1
            for c in entry.get("candlesticks", []):
                ets = c.get("end_period_ts")
                if ets is None or ets > t60:
                    continue
                b = (c.get("yes_bid") or {}).get("close_dollars")
                a = (c.get("yes_ask") or {}).get("close_dollars")
                if b is not None and a is not None:
                    cmap[ets] = (b, a, c.get("volume_fp"))
                    if ets > latest_ts:
                        latest_ts = ets
            by_tk[tk] = (cmap, latest_ts)
        return rs, by_tk

    twin_path = os.path.join(OUT_DIR, "bt05_phase_a_pairs_nov04_dec26.jsonl")
    reg_errors = 0
    done = 0
    b_main_twin_any_90m = new_bucket()
    b_main_twin_same_min_le10 = new_bucket()
    b_main_twin_same_min_le10_bidgt0 = new_bucket()
    b_main_twin_latest_le10 = new_bucket()

    # Check if held Protected dates exist vs rest
    HELD_DATES_ALL = {"2026-11-27", "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-25", "2026-12-26"}
    b_main_held = new_bucket()
    b_main_nonheld = new_bucket()
    by_series_main = defaultdict(new_bucket)

    with open(twin_path, "w") as out_f, ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(fetch_reg_batch, b) for b in reg_batches]
        for fut in as_completed(futs):
            done += 1
            try:
                rs, by_tk = fut.result()
            except Exception as e:
                reg_errors += 1
                print(f"  reg batch err ({done}/{len(reg_batches)}): {e}", flush=True)
                continue
            for r in rs:
                info = by_tk.get(r["reg_ticker"])
                reg_has_any = False
                reg_same_min = None
                reg_latest = None
                if info:
                    cmap, latest_ts = info
                    if latest_ts >= 0:
                        reg_has_any = True
                        lb, la, lv = cmap[latest_ts]
                        lbf, lbc = to_cents_float(lb)
                        laf, lac = to_cents_float(la)
                        reg_latest = {
                            "reg_latest_end_ts": latest_ts,
                            "reg_latest_age_s": r["t60"] - latest_ts,
                            "reg_latest_bid": lbf,
                            "reg_latest_ask": laf,
                            "reg_latest_bid_c": lbc,
                            "reg_latest_ask_c": lac,
                        }
                    if r["candle_end_ts"] in cmap:
                        sb, sa, sv = cmap[r["candle_end_ts"]]
                        sbf, sbc = to_cents_float(sb)
                        saf, sac = to_cents_float(sa)
                        reg_same_min = {
                            "reg_same_end_ts": r["candle_end_ts"],
                            "reg_same_bid": sbf,
                            "reg_same_ask": saf,
                            "reg_same_bid_c": sbc,
                            "reg_same_ask_c": sac,
                            "reg_same_vol_fp": sv,
                        }
                out_rec = dict(r)
                out_rec["reg_has_any_90m"] = reg_has_any
                if reg_latest:
                    out_rec.update(reg_latest)
                if reg_same_min:
                    out_rec.update(reg_same_min)
                    out_rec["has_same_min_twin"] = True
                else:
                    out_rec["has_same_min_twin"] = False
                out_f.write(json.dumps(out_rec) + "\n")

                if r["in_main"]:
                    if r["sdate"] in HELD_DATES_ALL:
                        tally_add(b_main_held, r)
                    else:
                        tally_add(b_main_nonheld, r)
                    tally_add(by_series_main[r["series"]], r)
                    if reg_has_any:
                        tally_add(b_main_twin_any_90m, r)
                    if reg_latest and reg_latest["reg_latest_age_s"] <= 600:
                        tally_add(b_main_twin_latest_le10, r)
                    if reg_same_min:
                        tally_add(b_main_twin_same_min_le10, r)
                        if reg_same_min["reg_same_bid_c"] > 0:
                            tally_add(b_main_twin_same_min_le10_bidgt0, r)

    # Free memory check & assemble summary
    main_stats = fmt_bucket(b_age_le10)
    passed = (main_stats["markets"] >= 1500) and (main_stats["dates"] >= 20)

    summary = {
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "date_range": [DATE_MIN, DATE_MAX],
        "results_opened": False,
        "odds_hist_db_opened": False,
        "protected_live_dbs_touched": False,
        "funnel": {
            "1_live_5_paired_series_nov04_dec26": fmt_bucket(b_raw),
            "2_espn_et_date_matched_not_postponed": fmt_bucket(b_sched_match),
            "3_open_at_t60_open_le_t60_close_gt_t60": fmt_bucket(b_open_t60),
            "4_has_bid_ask_candle_90m": fmt_bucket(b_has_ba_90m),
            "5_prot_ask_080_to_097_doc05_rule": fmt_bucket(b_ask_80_97),
            "6_prot_bid_gt_0": fmt_bucket(b_bid_gt0),
            "7_spread_le_10c": fmt_bucket(b_spread_le10),
            "8_candle_age_le_10m_MAIN_FILTER": main_stats,
        },
        "main_filter_twin_coverage": {
            "twin_any_candle_90m": fmt_bucket(b_main_twin_any_90m),
            "twin_latest_age_le_10m": fmt_bucket(b_main_twin_latest_le10),
            "twin_exact_same_minute_both_le_10m": fmt_bucket(b_main_twin_same_min_le10),
            "twin_exact_same_minute_both_le_10m_reg_bid_gt0": fmt_bucket(b_main_twin_same_min_le10_bidgt0),
        },
        "main_filter_split_held_vs_other": {
            "held_dates_list": sorted(HELD_DATES_ALL),
            "held_dates": fmt_bucket(b_main_held),
            "non_held_dates": fmt_bucket(b_main_nonheld),
        },
        "main_filter_by_series": {s: fmt_bucket(by_series_main[s]) for s in SERIES_5},
        "drops_and_diagnostics": {
            "outside_date_range": skip_outside_dates,
            "bad_ticker_parse": skip_bad_ticker,
            "no_espn_match_games": sorted(no_espn_match_games),
            "postponed_date_mismatch_games": sorted(postponed_date_mismatch_games),
            "future_t60_markets": future_t60,
            "bad_open_close_times": bad_times,
            "opened_after_t60_markets": opened_after_t60,
            "closed_before_t60_markets": closed_before_t60,
            "prot_batch_errors": prot_errors,
            "reg_batch_errors": reg_errors,
        },
        "step1_gate_pass": passed,
        "gate_rule": "main_filter markets >= 1500 and dates >= 20",
        "artifacts": {
            "prot_quotes_jsonl": prot_quotes_path,
            "pairs_jsonl": twin_path,
        },
    }
    out_path = os.path.join(OUT_DIR, "bt05_step1_filtered_counts_2026-12-26.json")
    with open(out_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\n=== STEP 1 COMPLETE (PASS={passed}) ===", flush=True)
    for k, v in summary["funnel"].items():
        print(f"  {k}: {v}", flush=True)
    print(f"  twin exact same minute (both <=10m): {summary['main_filter_twin_coverage']['twin_exact_same_minute_both_le_10m']}", flush=True)
    print(f"  twin exact same minute (both <=10m, reg bid>0): {summary['main_filter_twin_coverage']['twin_exact_same_minute_both_le_10m_reg_bid_gt0']}", flush=True)
    print(f"  held vs non-held: held={summary['main_filter_split_held_vs_other']['held_dates']} | non-held={summary['main_filter_split_held_vs_other']['non_held_dates']}", flush=True)
    return summary

if __name__ == "__main__":
    t0 = time.time()
    if "--step1-only" in sys.argv:
        s1 = run_step1_filtered_counts()
        print(f"\nSTEP 1 DONE in {time.time() - t0:.1f}s | step1_pass={s1['step1_gate_pass']}", flush=True)
    else:
        s2 = run_step2_price_check()
        if not s2["step2_gate_pass"]:
            print("\nSTOPPING AFTER STEP 2: did not pass gate!", flush=True)
            sys.exit(2)
        s1 = run_step1_filtered_counts()
        print(f"\nPHASE A DONE in {time.time() - t0:.1f}s | step2_pass={s2['step2_gate_pass']} | step1_pass={s1['step1_gate_pass']}", flush=True)
