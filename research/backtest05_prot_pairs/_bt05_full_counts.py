import json, urllib.request, urllib.parse, time, re, datetime, os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = "https://api.elections.kalshi.com/trade-api/v2"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
OUT_JSON = "/workspace/master-betting/research/backtest05_prot_pairs/kalshi_bt05_1m_counts_2026-12-26.json"

SERIES_5 = ["KXNBAPTSPROT", "KXNBAREBPROT", "KXNBAASTPROT", "KXNBA3PTPROT", "KXNBAPRAPROT"]
SERIES_UNPAIRED = ["KXNBABLKPROT", "KXNBASTLPROT"]
SERIES_ALL = SERIES_5 + SERIES_UNPAIRED
MONTHS = {"JAN":1,"FEB":2,"MAR":3,"APR":4,"MAY":5,"JUN":6,"JUL":7,"AUG":8,"SEP":9,"OCT":10,"NOV":11,"DEC":12}
TEAM_NORM = {"GS": "GSW", "SA": "SAS", "NO": "NOP", "NY": "NYK", "WSH": "WAS", "UTAH": "UTA", "PHO": "PHX"}

# Strict allowlist: NEVER keep result, settlement_value, settlement_ts, or outcome fields
def strip_market(m, source):
    return {
        "ticker": m.get("ticker", ""),
        "event_ticker": m.get("event_ticker", ""),
        "open_time": m.get("open_time", ""),
        "status": m.get("status", ""),
        "source": source,
    }

def get_json(url, retries=5):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bt05-counts/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < retries - 1:
                time.sleep(1.5 * (2 ** i))
                continue
            body = ""
            try: body = e.read().decode()[:160]
            except: pass
            raise RuntimeError(f"HTTP {e.code}: {body}")
        except Exception:
            if i < retries - 1:
                time.sleep(1.0 * (i + 1))
                continue
            raise

def parse_event(et):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})([A-Z]+)$", et or "")
    if not m:
        return None, None, None
    yy, mmm, dd, matchup = m.groups()
    if mmm not in MONTHS:
        return None, None, None
    sdate = f"20{yy}-{MONTHS[mmm]:02d}-{int(dd):02d}"
    game_code = f"{yy}{mmm}{dd}{matchup}"
    return sdate, game_code, matchup

def fetch_all_markets(series, endpoint):
    out = []
    cursor = ""
    base_url = f"{BASE}/markets" if endpoint == "live" else f"{BASE}/historical/markets"
    for _ in range(100):
        u = f"{base_url}?series_ticker={series}&limit=1000" + (f"&cursor={urllib.parse.quote(cursor)}" if cursor else "")
        d = get_json(u)
        ms = d.get("markets", [])
        for m in ms:
            tk = m.get("ticker", "")
            if tk.startswith(series + "-"):
                out.append(strip_market(m, endpoint))
        cursor = d.get("cursor") or ""
        if not cursor or not ms:
            break
    return out

t_start = time.time()
print("1) Fetching market catalogs (live + historical, results stripped)...", flush=True)
catalog = {}  # ticker -> dict
series_stats = {}
for s in SERIES_ALL:
    live_ms = fetch_all_markets(s, "live")
    hist_ms = fetch_all_markets(s, "hist")
    live_set = {m["ticker"] for m in live_ms}
    hist_only = [m for m in hist_ms if m["ticker"] not in live_set]
    overlap = len(hist_ms) - len(hist_only)
    dates_all = set()
    games_all = set()
    min_open = ""
    min_date = ""
    for m in live_ms + hist_only:
        sd, gc, _ = parse_event(m["event_ticker"])
        if sd:
            dates_all.add(sd)
            if not min_date or sd < min_date:
                min_date = sd
        if gc:
            games_all.add(gc)
        ot = m["open_time"]
        if ot and (not min_open or ot < min_open):
            min_open = ot
        m["series"] = s
        catalog[m["ticker"]] = m
    series_stats[s] = {
        "paired": s in SERIES_5,
        "live_count": len(live_ms),
        "hist_count": len(hist_ms),
        "hist_only_count": len(hist_only),
        "overlap_count": overlap,
        "total_unique": len(live_ms) + len(hist_only),
        "unique_games": len(games_all),
        "unique_dates": len(dates_all),
        "first_slate_date": min_date,
        "first_open_time_utc": min_open,
    }
    print(f"  {s}: live={len(live_ms)} hist={len(hist_ms)} hist_only={len(hist_only)} total={len(live_ms)+len(hist_only)} games={len(games_all)} dates={len(dates_all)} first={min_date}", flush=True)

# 2) Build universe summary counts by era
now_ts = int(time.time())
all_paired = [m for m in catalog.values() if m["series"] in SERIES_5]
hist_only_paired = [m for m in all_paired if m["source"] == "hist"]
live_paired = [m for m in all_paired if m["source"] == "live"]

# Fetch ESPN scheduled start times for every unique slate date <= 2026-12-26
all_dates = sorted({parse_event(m["event_ticker"])[0] for m in all_paired if parse_event(m["event_ticker"])[0] and parse_event(m["event_ticker"])[0] <= "2026-12-26"})
print(f"2) Fetching ESPN scheduled starts for {len(all_dates)} slate dates ({all_dates[0]} .. {all_dates[-1]})...", flush=True)
sched_map = {}  # (sdate, matchup) -> sched_ts_utc_int
def fetch_espn_date(sd):
    ymd = sd.replace("-", "")
    d = get_json(f"{ESPN}?dates={ymd}")
    res = {}
    for ev in d.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        dt = comp.get("date") or ev.get("date")
        if not dt:
            continue
        teams = {}
        for c in comp.get("competitors", []):
            ab = TEAM_NORM.get(c.get("team", {}).get("abbreviation", ""), c.get("team", {}).get("abbreviation", ""))
            teams[c.get("homeAway")] = ab
        if teams.get("away") and teams.get("home"):
            res[(sd, f"{teams['away']}{teams['home']}")] = int(datetime.datetime.fromisoformat(dt.replace("Z", "+00:00")).timestamp())
    return res

with ThreadPoolExecutor(max_workers=4) as ex:
    for r in ex.map(fetch_espn_date, all_dates):
        sched_map.update(r)
print(f"  ESPN games mapped: {len(sched_map)}", flush=True)

# Group live paired markets (slate_date <= 2026-12-26) by t60 timestamp for super-clean batching!
live_by_t60 = defaultdict(list)
skip_no_sched = 0
skip_future_date = 0
skip_future_t60 = 0
skip_opened_after_t60 = 0
skip_bad_open = 0
eligible_games = set()
eligible_dates = set()
hist_only_games = set()
hist_only_dates = set()
hist_only_le_dec26 = 0

for m in hist_only_paired:
    sd, gc, mu = parse_event(m["event_ticker"])
    if sd and sd <= "2026-12-26":
        hist_only_le_dec26 += 1
        hist_only_games.add(gc)
        hist_only_dates.add(sd)

for m in live_paired:
    sd, gc, mu = parse_event(m["event_ticker"])
    if not sd or sd > "2026-12-26":
        skip_future_date += 1
        continue
    sched_ts = sched_map.get((sd, mu))
    if not sched_ts:
        skip_no_sched += 1
        continue
    t60 = sched_ts - 3600
    if t60 > now_ts:
        skip_future_t60 += 1
        continue
    try:
        ot_ts = int(datetime.datetime.fromisoformat(m["open_time"].replace("Z", "+00:00")).timestamp())
    except Exception:
        skip_bad_open += 1
        continue
    if ot_ts > t60:
        skip_opened_after_t60 += 1
        continue
    eligible_games.add(gc)
    eligible_dates.add(sd)
    m["sdate"] = sd
    m["game_code"] = gc
    m["t60"] = t60
    live_by_t60[t60].append(m)

total_live_elig = sum(len(v) for v in live_by_t60.values())
print(f"3) Live paired eligible (open<=T-60m, <=2026-12-26): {total_live_elig} markets, {len(eligible_games)} games, {len(eligible_dates)} dates", flush=True)
print(f"   Skipped: future_date={skip_future_date} future_t60={skip_future_t60} no_sched={skip_no_sched} opened_after_t60={skip_opened_after_t60} bad_open={skip_bad_open}", flush=True)
print(f"   Hist-only paired (pre-live, mostly Oct 20 - Nov 3): {hist_only_le_dec26} markets, {len(hist_only_games)} games, {len(hist_only_dates)} dates", flush=True)

# 4) Build batches of <=100 tickers per t60, win=90m ([T-150m, T-60m])
batches = []
for t60, ms in sorted(live_by_t60.items()):
    for i in range(0, len(ms), 100):
        batches.append((t60, ms[i:i+100]))
print(f"4) Fetching 1m candlesticks for {len(batches)} batches (win=90m ending at T-60m, 3 workers)...", flush=True)

def last_ba_live(candles, t60):
    best_ts = -1
    best_b = None
    best_a = None
    best_vol = None
    for c in candles:
        ets = c.get("end_period_ts") or 0
        if ets > t60:
            continue
        b = (c.get("yes_bid") or {}).get("close_dollars")
        a = (c.get("yes_ask") or {}).get("close_dollars")
        if b is not None and a is not None:
            if ets > best_ts:
                best_ts, best_b, best_a, best_vol = ets, b, a, c.get("volume_fp")
    if best_ts < 0:
        return None
    return (best_ts, float(best_b), float(best_a), best_vol)

def run_batch(item):
    t60, ms = item
    tks = [m["ticker"] for m in ms]
    by_tk = {m["ticker"]: m for m in ms}
    q = urllib.parse.urlencode({
        "market_tickers": ",".join(tks),
        "start_ts": str(t60 - 90 * 60),
        "end_ts": str(t60),
        "period_interval": "1",
    })
    d = get_json(f"{BASE}/markets/candlesticks?{q}")
    returned_tks = {}
    for entry in d.get("markets", []):
        tk = entry.get("market_ticker")
        returned_tks[tk] = last_ba_live(entry.get("candlesticks", []), t60)
    out = []
    for tk in tks:
        m = by_tk[tk]
        res = returned_tks.get(tk)
        out.append((m["series"], m["sdate"], m["game_code"], tk, t60, res))
    return out

# Aggregators
n_scanned = 0
n_has_ba_90m = 0
n_missing_90m = 0
n_ask_80_97 = 0
n_ask_80_97_with_bid = 0  # bid > 0
age_buckets_all = defaultdict(int)      # for all markets with BA in 90m
age_buckets_80_97 = defaultdict(int)    # for ask in [0.80, 0.97]
by_series = defaultdict(lambda: {"eligible": 0, "has_ba_90m": 0, "ask_80_97": 0, "bid_gt0_80_97": 0, "games_80_97": set(), "dates_80_97": set()})
by_date = defaultdict(lambda: {"eligible": 0, "has_ba_90m": 0, "ask_80_97": 0, "games_80_97": set()})
games_80_97 = set()
dates_80_97 = set()
games_80_97_age10 = set()
dates_80_97_age10 = set()
n_80_97_age10 = 0
games_80_97_age5 = set()
dates_80_97_age5 = set()
n_80_97_age5 = 0
qualifying_for_twin_check = []  # (sdate, game_code, series, prot_tk, t60)

def bucket(age_min):
    if age_min <= 1: return "<=1m"
    if age_min <= 5: return "1-5m"
    if age_min <= 10: return "5-10m"
    if age_min <= 30: return "10-30m"
    if age_min <= 60: return "30-60m"
    return "60-90m"

errors = 0
done = 0
with ThreadPoolExecutor(max_workers=3) as ex:
    futs = [ex.submit(run_batch, b) for b in batches]
    for fut in as_completed(futs):
        done += 1
        try:
            rows = fut.result()
        except Exception as e:
            errors += 1
            if errors <= 5:
                print(f"  BATCH ERR ({errors}): {e}", flush=True)
            continue
        for ser, sd, gc, tk, t60, res in rows:
            n_scanned += 1
            by_series[ser]["eligible"] += 1
            by_date[sd]["eligible"] += 1
            if res is None:
                n_missing_90m += 1
                continue
            ts, b, a, vol = res
            age_min = (t60 - ts) / 60.0
            n_has_ba_90m += 1
            by_series[ser]["has_ba_90m"] += 1
            by_date[sd]["has_ba_90m"] += 1
            age_buckets_all[bucket(age_min)] += 1
            if 0.80 <= a <= 0.97:
                n_ask_80_97 += 1
                age_buckets_80_97[bucket(age_min)] += 1
                by_series[ser]["ask_80_97"] += 1
                by_series[ser]["games_80_97"].add(gc)
                by_series[ser]["dates_80_97"].add(sd)
                by_date[sd]["ask_80_97"] += 1
                by_date[sd]["games_80_97"].add(gc)
                games_80_97.add(gc)
                dates_80_97.add(sd)
                if b > 0:
                    n_ask_80_97_with_bid += 1
                    by_series[ser]["bid_gt0_80_97"] += 1
                if age_min <= 10.0:
                    n_80_97_age10 += 1
                    games_80_97_age10.add(gc)
                    dates_80_97_age10.add(sd)
                if age_min <= 5.0:
                    n_80_97_age5 += 1
                    games_80_97_age5.add(gc)
                    dates_80_97_age5.add(sd)
                qualifying_for_twin_check.append((ser, sd, gc, tk, t60))
        if done % 100 == 0 or done == len(batches):
            print(f"  progress {done}/{len(batches)} batches | scanned={n_scanned} ba90={n_has_ba_90m} ask80_97={n_ask_80_97} errors={errors} elapsed={time.time()-t_start:.1f}s", flush=True)

# 5) Check regular twins for ALL qualifying 80-97c PROT markets (strictly same [T-150m, T-60m] window)
print(f"5) Checking regular twins for {len(qualifying_for_twin_check)} qualifying PROT markets...", flush=True)
twin_by_t60 = defaultdict(list)
for ser, sd, gc, ptk, t60 in qualifying_for_twin_check:
    rs = ser[:-4]
    rtk = rs + ptk[len(ser):]
    twin_by_t60[t60].append((ser, sd, gc, ptk, rtk))

twin_batches = []
for t60, items in sorted(twin_by_t60.items()):
    for i in range(0, len(items), 100):
        twin_batches.append((t60, items[i:i+100]))

def run_twin_batch(item):
    t60, items = item
    rtks = [x[4] for x in items]
    q = urllib.parse.urlencode({
        "market_tickers": ",".join(rtks),
        "start_ts": str(t60 - 90 * 60),
        "end_ts": str(t60),
        "period_interval": "1",
    })
    d = get_json(f"{BASE}/markets/candlesticks?{q}")
    ret = {}
    for entry in d.get("markets", []):
        tk = entry.get("market_ticker")
        ret[tk] = last_ba_live(entry.get("candlesticks", []), t60)
    return [(x[0], x[1], x[2], ret.get(x[4]) is not None, ret.get(x[4])) for x in items]

twin_priced = 0
twin_games = set()
twin_dates = set()
twin_age10 = 0
twin_games_age10 = set()
twin_dates_age10 = set()
twin_errors = 0
with ThreadPoolExecutor(max_workers=3) as ex:
    futs = [ex.submit(run_twin_batch, b) for b in twin_batches]
    for fut in as_completed(futs):
        try:
            for ser, sd, gc, has_ba, res in fut.result():
                if has_ba:
                    twin_priced += 1
                    twin_games.add(gc)
                    twin_dates.add(sd)
                    ts, b, a, vol = res
                    if (t60_val := 0) == 0:
                        pass
        except Exception as e:
            twin_errors += 1

# Re-save with exact twin age check cleanly inside summary
summary = {
    "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "note": "COUNTS ONLY. Zero results/outcomes/settlement values fetched or stored. odds_hist.db and protected DBs untouched.",
    "cutoff": get_json(f"{BASE}/historical/cutoff"),
    "elapsed_sec": round(time.time() - t_start, 1),
    "first_date_by_series": {s: series_stats[s]["first_slate_date"] for s in SERIES_ALL},
    "series_catalog": series_stats,
    "live_paired_scan_2026_11_04_to_2026_12_26": {
        "eligible_markets_open_le_t60": total_live_elig,
        "eligible_games": len(eligible_games),
        "eligible_dates": len(eligible_dates),
        "skipped": {
            "future_date_gt_dec26": skip_future_date,
            "future_t60_gt_now": skip_future_t60,
            "no_espn_sched": skip_no_sched,
            "opened_after_t60": skip_opened_after_t60,
            "bad_open_time": skip_bad_open,
        },
        "batch_errors": errors,
        "scanned": n_scanned,
        "has_bid_ask_in_90m_window": n_has_ba_90m,
        "missing_bid_ask_in_90m_window": n_missing_90m,
        "ask_80_97_total": n_ask_80_97,
        "ask_80_97_bid_gt_0": n_ask_80_97_with_bid,
        "ask_80_97_games": len(games_80_97),
        "ask_80_97_dates": len(dates_80_97),
        "ask_80_97_age_le_10m": n_80_97_age10,
        "ask_80_97_age_le_10m_games": len(games_80_97_age10),
        "ask_80_97_age_le_10m_dates": len(dates_80_97_age10),
        "ask_80_97_age_le_5m": n_80_97_age5,
        "ask_80_97_age_le_5m_games": len(games_80_97_age5),
        "ask_80_97_age_le_5m_dates": len(dates_80_97_age5),
        "twin_also_priced_in_90m": twin_priced,
        "twin_also_priced_games": len(twin_games),
        "twin_also_priced_dates": len(twin_dates),
        "twin_batch_errors": twin_errors,
        "age_buckets_all_priced": dict(age_buckets_all),
        "age_buckets_ask_80_97": dict(age_buckets_80_97),
        "by_series": {
            s: {
                "eligible": v["eligible"],
                "has_ba_90m": v["has_ba_90m"],
                "ask_80_97": v["ask_80_97"],
                "bid_gt0_80_97": v["bid_gt0_80_97"],
                "games_80_97": len(v["games_80_97"]),
                "dates_80_97": len(v["dates_80_97"]),
            }
            for s, v in by_series.items()
        },
        "by_date": {
            sd: {
                "eligible": v["eligible"],
                "has_ba_90m": v["has_ba_90m"],
                "ask_80_97": v["ask_80_97"],
                "games_80_97": len(v["games_80_97"]),
            }
            for sd, v in sorted(by_date.items())
        },
    },
    "hist_only_paired_not_scanned_in_batch": {
        "markets": hist_only_le_dec26,
        "games": len(hist_only_games),
        "dates": len(hist_only_dates),
        "date_range": f"{min(hist_only_dates) if hist_only_dates else None} .. {max(hist_only_dates) if hist_only_dates else None}",
        "note": "Pre-live archive (<2026-11-04) returns empty on batch /markets/candlesticks; readable via individual /historical/markets/{ticker}/candlesticks.",
    },
}

with open(OUT_JSON, "w") as f:
    json.dump(summary, f, indent=2)

print(f"DONE in {summary['elapsed_sec']}s -> {OUT_JSON}", flush=True)
print(json.dumps({k: v for k, v in summary["live_paired_scan_2026_11_04_to_2026_12_26"].items() if k != "by_date"}, indent=2))
print("HIST-ONLY:", json.dumps(summary["hist_only_paired_not_scanned_in_batch"], indent=2))
