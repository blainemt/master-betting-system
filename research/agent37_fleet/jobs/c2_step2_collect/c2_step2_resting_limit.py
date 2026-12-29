#!/usr/bin/env python3
"""C2 Step 2 — Frozen Single-Market Resting Limit Order Test (Nov 4–Dec 26, 2026).

Scope: ET slate dates 2026-11-04 through 2026-12-26 inclusive.
Series: KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT, KXNBASTL, KXNBABLK,
        KXNBAPRA, KXNBAPR, KXNBAPA, KXNBARA (regular NBA props only; no *PROT/MVE/combos).

Research only. Public unauthenticated Kalshi/ESPN endpoints only.
No local databases are opened. No orders, no logger, no live model edits.
Market metadata is reduced in memory to a small whitelist before persistence.
All outputs are written only under research/freebuff_runs/ and
research/claude_architect/c2_step2_resting_limit.*.

Frozen spec (pre-registered before any price-outcome look):
  - Order: 10 contracts resting at the bid, placed at T-60m before scheduled start
    (ESPN scheduled tip), never moved or cancelled, expires at scheduled start.
    YES limit price = yes_bid_0; NO limit price = 100c - yes_ask_0.
    T-60m quote = 1-min candle two-sided quote on EVERY date (closest bar within
    +/-120s of T-60m, yes_bid.close / yes_ask.close). Starting spread filter 2c-10c.
  - Fills: public trades API (/markets/trades and /historical/trades), fully
    paginated. Only trades strictly after T-60m and strictly before scheduled
    start. Block trades dropped. Harsh fill = cumulative >= 10 contracts traded
    strictly through our price; generous fill = cumulative >= 10 contracts traded
    at or through our price. Exact fill timestamp = first trade where cumulative
    eligible volume reaches >= 10 contracts.
  - Score (cents, side held): closing_mid_side - entry_price_side - maker_fee_cents.
    closing_mid_side = last two-sided quote midpoint from 1-min candles strictly
    after the fill and strictly before scheduled start.
    Primary maker fee 0.0c. Stress 1: fee 0.0175*P*(1-P) (unrounded and
    cent-rounded). Stress 2: no quote after fill = total loss (-entry_price_side).
  - Primary unit: one player-stat-game (game_key, series, player) counts once
    (average across strikes within PSG). Strike-level reported separately.
    Cluster SE by game and by date separately; larger SE used for t-stat.
  - YES and NO judged separately.
"""

import argparse
import datetime as dt
import json
import math
import os
import statistics
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from zoneinfo import ZoneInfo

import pyarrow.dataset as ds

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
ARCH = ROOT / "research/claude_architect"
DISCOVERY = ARCH / "c5_v3_discovery/discovery_quotes_le_2026_12_26.parquet"
API = "https://api.elections.kalshi.com/trade-api/v2"
ESPN_NBA = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"

DATE_MIN = "2026-11-04"
DATE_MAX = "2026-12-26"
DATE_MIN_D = dt.date(2026, 11, 4)
DATE_MAX_D = dt.date(2026, 12, 26)
REGIMES = [
    ("nov04_13_historical", "2026-11-04", "2026-11-13"),
    ("nov14_dec02_live_pre_log", "2026-11-14", "2026-12-02"),
    ("dec03_26_quote_time_log", "2026-12-03", "2026-12-26"),
]
REGULAR_SERIES = [
    "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBASTL",
    "KXNBABLK", "KXNBAPRA", "KXNBAPR", "KXNBAPA", "KXNBARA",
]
SPREAD_MIN = 0.02
SPREAD_MAX = 0.10
EPS = 1e-6
CONTRACTS = 10.0
FEE_STRESS_RATE = 0.0175
PRIMARY_FEE_CENTS = 0.0
CUTOFF_TRADES_FALLBACK = "2026-11-14T00:00:00Z"
NY = ZoneInfo("America/New_York")
PT = ZoneInfo("America/Los_Angeles")
UTC = dt.timezone.utc
OUT_BASE = "c2_step2_resting_limit"
CACHE_PATH = FR / "_c2_step2_trades_cache.jsonl"
SENSITIVITY_EVENT = "26DEC16LALMIN"

MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
KALSHI_TO_ESPN = {
    "WAS": "WSH", "NYK": "NY", "UTA": "UTAH", "NOP": "NO", "SAS": "SA", "GSW": "GS",
}

REQ_INTERVAL = 0.05
WORKERS = 16
TRADE_MAX_PAGES = 25
TRADE_BATCH_CACHE_FLUSH = 100


class RateLimiter:
    def __init__(self, min_interval):
        self.min_interval = min_interval
        self.lock = threading.Lock()
        self.next_time = 0.0

    def wait(self):
        with self.lock:
            now = time.time()
            if self.next_time > now:
                w = self.next_time - now
            else:
                w = 0.0
            self.next_time = max(now, self.next_time) + self.min_interval
        if w > 0:
            time.sleep(w)


LIMIT = RateLimiter(REQ_INTERVAL)
HTTP_STATS = Counter()


class HttpError(Exception):
    def __init__(self, code, body):
        super().__init__(f"HTTP {code}: {body[:200]}")
        self.code = code
        self.body = body


class TooManyCandles(Exception):
    pass


def http_get_json(url, tries=8):
    for i in range(tries):
        LIMIT.wait()
        req = urllib.request.Request(
            url, headers={"User-Agent": "c2-step2-research/1.0", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=35) as resp:
                HTTP_STATS["ok"] += 1
                return json.loads(resp.read())
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")[:600]
            if e.code == 400 and ("max candlesticks" in body.lower() or "max markets" in body.lower()):
                raise TooManyCandles(body)
            if e.code == 429:
                HTTP_STATS["429"] += 1
                wait = 2.5 * (2 ** min(i, 4))
                ra = e.headers.get("Retry-After") if e.headers else None
                try:
                    if ra:
                        wait = max(wait, float(ra))
                except Exception:
                    pass
                time.sleep(min(30.0, wait))
                continue
            if e.code >= 500:
                HTTP_STATS["5xx"] += 1
                time.sleep(min(20.0, 1.0 * (2 ** min(i, 4))))
                continue
            raise HttpError(e.code, body)
        except Exception:
            if i == tries - 1:
                raise
            HTTP_STATS["net_err"] += 1
            time.sleep(min(12.0, 0.75 * (2 ** i)))
    raise RuntimeError("http_get_json retries exhausted: " + url[:160])


def parse_iso_epoch(s):
    if s is None:
        return None
    try:
        return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def event_date_iso(ec):
    y = 2000 + int(ec[0:2])
    mo = MONTHS[ec[2:5].upper()]
    da = int(ec[5:7])
    return dt.date(y, mo, da).isoformat()


def split_event_code(ec):
    return ec[7:10], ec[10:13]


def regime_of(date_iso):
    for name, lo, hi in REGIMES:
        if lo <= date_iso <= hi:
            return name
    return "outside"


def spread_bucket_cents(spread_c):
    c = int(round(spread_c))
    if c == 2:
        return "2c"
    if 3 <= c <= 4:
        return "3-4c"
    return "5-10c"


def entry_bucket_cents(entry_c):
    if entry_c < 20.0:
        return "lt20c"
    if entry_c < 40.0:
        return "20-40c"
    if entry_c < 60.0:
        return "40-60c"
    if entry_c <= 80.0:
        return "60-80c"
    return "gt80c"


def series_group_of(series):
    if series in ("KXNBAPTS", "KXNBAREB"):
        return "pts_reb"
    if series in ("KXNBAAST", "KXNBA3PT"):
        return "ast_3pt"
    return "other_regular"


def qualifies(bid, ask):
    if bid is None or ask is None:
        return False
    try:
        b = float(bid)
        a = float(ask)
    except Exception:
        return False
    if not (math.isfinite(b) and math.isfinite(a)):
        return False
    if not (0.0 < b < a < 1.0):
        return False
    sp = a - b
    return (sp >= SPREAD_MIN - EPS) and (sp <= SPREAD_MAX + EPS)


def _num(x):
    if x is None or x == "":
        return None
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except Exception:
        return None


def candle_vol(c):
    v = _num(c.get("volume_fp"))
    if v is None:
        v = _num(c.get("volume"))
    return v if v is not None else 0.0


def candle_low(c):
    p = c.get("price")
    if not isinstance(p, dict):
        return None
    s = p.get("low_dollars")
    if s is None:
        s = p.get("low")
    return _num(s)


def candle_high(c):
    p = c.get("price")
    if not isinstance(p, dict):
        return None
    s = p.get("high_dollars")
    if s is None:
        s = p.get("high")
    return _num(s)


def candle_bid_close(c):
    b = c.get("yes_bid")
    if not isinstance(b, dict):
        return None
    s = b.get("close_dollars")
    if s is None:
        s = b.get("close")
    return _num(s)


def candle_ask_close(c):
    a = c.get("yes_ask")
    if not isinstance(a, dict):
        return None
    s = a.get("close_dollars")
    if s is None:
        s = a.get("close")
    return _num(s)


# ---------------------------------------------------------------------------
# 1. ESPN scheduled start times (game id, teams, tip UTC only)
# ---------------------------------------------------------------------------

def load_espn_schedule():
    sched = {}
    dates = []
    d = DATE_MIN_D
    while d <= DATE_MAX_D:
        dates.append(d)
        d += dt.timedelta(days=1)
    date_mismatch = 0
    missing_dates = []
    for d in dates:
        ds_str = d.strftime("%Y%m%d")
        url = f"{ESPN_NBA}?dates={ds_str}"
        try:
            j = http_get_json(url, tries=6)
        except Exception as e:
            print(f"[espn] ERR {ds_str}: {e}", flush=True)
            missing_dates.append(d.isoformat())
            continue
        evs = j.get("events", []) or []
        if not evs:
            missing_dates.append(d.isoformat())
            continue
        for e in evs:
            try:
                tip_epoch = int(parse_iso_epoch(e.get("date")))
                comps = e["competitions"][0]["competitors"]
                away = home = None
                for c in comps:
                    ab = c["team"]["abbreviation"]
                    if c.get("homeAway") == "away":
                        away = ab
                    elif c.get("homeAway") == "home":
                        home = ab
                if away is None or home is None:
                    continue
                et_slate = dt.datetime.fromtimestamp(tip_epoch, tz=NY).date().isoformat()
                if et_slate != d.isoformat():
                    date_mismatch += 1
                sched[(d.isoformat(), away, home)] = {
                    "tip_epoch": tip_epoch,
                    "game_id": str(e.get("id")),
                    "et_slate": et_slate,
                }
            except Exception as ex:
                print(f"[espn] parse error {ds_str}: {ex}", flush=True)
        time.sleep(0.02)
    return sched, {
        "dates_queried": len(dates),
        "dates_with_games": len(dates) - len(missing_dates),
        "games": len(sched),
        "queried_date_vs_et_tip_mismatches": date_mismatch,
        "dates_without_games": missing_dates,
    }


# ---------------------------------------------------------------------------
# 2. Market metadata (whitelist only)
# ---------------------------------------------------------------------------

def _pull_series(se, min_close, max_close):
    out = {}
    audit = {"pages": 0, "api_markets": 0, "kept": 0, "dropped_date_outside": 0, "dropped_other": 0}
    cur = None
    pages = 0
    while True:
        q = {
            "series_ticker": se,
            "status": "settled",
            "min_close_ts": min_close,
            "max_close_ts": max_close,
            "limit": 1000,
        }
        if cur:
            q["cursor"] = cur
        url = API + "/markets?" + urllib.parse.urlencode(q)
        j = http_get_json(url)
        ms = j.get("markets", []) or []
        pages += 1
        audit["api_markets"] += len(ms)
        for m in ms:
            # Whitelist extraction only.
            ticker = m.get("ticker")
            et = m.get("event_ticker")
            if not ticker or not et or "-" not in et or "-" not in ticker:
                audit["dropped_other"] += 1
                continue
            code = et.split("-", 1)[1]
            if len(code) < 13:
                audit["dropped_other"] += 1
                continue
            try:
                ed_iso = event_date_iso(code)
            except Exception:
                audit["dropped_other"] += 1
                continue
            if not (DATE_MIN <= ed_iso <= DATE_MAX):
                audit["dropped_date_outside"] += 1
                continue
            mt = m.get("market_type")
            if mt not in (None, "binary"):
                audit["dropped_other"] += 1
                continue
            if "PROT" in ticker or "PROT" in et or "MVE" in ticker or "MVE" in et:
                audit["dropped_other"] += 1
                continue
            tseries = ticker.split("-", 1)[0]
            if tseries not in REGULAR_SERIES:
                audit["dropped_other"] += 1
                continue
            if et.split("-", 1)[0] != tseries:
                audit["dropped_other"] += 1
                continue
            sub = m.get("yes_sub_title") or m.get("title") or ""
            player = sub.split(":", 1)[0].strip() if ":" in sub else sub.strip()
            if not player:
                player = m.get("title", "").split(":", 1)[0].strip()
            line = _num(m.get("floor_strike"))
            occ = m.get("occurrence_datetime")
            occ_epoch = parse_iso_epoch(occ) if occ else None
            out[ticker] = {
                "ticker": ticker,
                "series": tseries,
                "event_ticker": et,
                "event_code": code,
                "game_key": "NBA|" + code,
                "player": player,
                "line": line,
                "event_date": ed_iso,
                "occurrence_epoch": int(occ_epoch) if occ_epoch else None,
            }
        cur = j.get("cursor")
        if not cur or pages > 140:
            break
    audit["pages"] = pages
    audit["kept"] = len(out)
    return se, out, audit


def pull_market_metadata():
    # Close-time window covers the 2026-11-04 through 2026-12-26 ET slate.
    min_close = int(dt.datetime(2026, 11, 4, 0, 0, tzinfo=UTC).timestamp())
    max_close = int((dt.datetime(2026, 12, 26, 23, 59, 59, tzinfo=NY) + dt.timedelta(hours=13)).timestamp())
    markets = {}
    audit = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = [ex.submit(_pull_series, se, min_close, max_close) for se in REGULAR_SERIES]
        for fut in as_completed(futs):
            se, out, a = fut.result()
            markets.update(out)
            audit[se] = a
            print(f"[markets] {se}: api={a['api_markets']} kept={a['kept']} pages={a['pages']}", flush=True)
    return markets, audit


def build_event_tips(markets, espn_sched):
    event_codes = sorted(set(m["event_code"] for m in markets.values()))
    tips = {}
    unmatched = []
    date_vs_et_mismatch = []
    for code in event_codes:
        ed = event_date_iso(code)
        away, home = split_event_code(code)
        k_away = KALSHI_TO_ESPN.get(away, away)
        k_home = KALSHI_TO_ESPN.get(home, home)
        esp = espn_sched.get((ed, k_away, k_home))
        if esp is None:
            for delta in (-1, 1):
                d2 = (dt.date.fromisoformat(ed) + dt.timedelta(days=delta)).isoformat()
                if (d2, k_away, k_home) in espn_sched:
                    esp = espn_sched[(d2, k_away, k_home)]
                    break
        if esp is not None:
            tip = int(esp["tip_epoch"])
            source = "espn_scoreboard"
            gid = esp.get("game_id")
        else:
            occs = [m["occurrence_epoch"] for m in markets.values()
                    if m["event_code"] == code and m.get("occurrence_epoch")]
            tip = (sorted(occs)[len(occs) // 2] - 3 * 3600) if occs else None
            source = "kalshi_occurrence_minus_3h_fallback"
            gid = None
            if tip is None:
                unmatched.append(code)
                continue
        tip = int(tip)
        et_slate = dt.datetime.fromtimestamp(tip, tz=NY).date().isoformat()
        pt_slate = dt.datetime.fromtimestamp(tip, tz=PT).date().isoformat()
        if et_slate != ed:
            date_vs_et_mismatch.append({"code": code, "event_date": ed, "et_slate": et_slate})
        tips[code] = {
            "tip_epoch": tip,
            "et_slate": et_slate,
            "pt_slate": pt_slate,
            "event_date": ed,
            "source": source,
            "game_id": gid,
        }
    return tips, {
        "n_events": len(tips),
        "unmatched_event_codes": len(unmatched),
        "unmatched_examples": unmatched[:10],
        "source_counts": dict(Counter(v["source"] for v in tips.values())),
        "event_date_vs_et_slate_mismatch": len(date_vs_et_mismatch),
        "event_date_vs_et_slate_examples": date_vs_et_mismatch[:5],
    }


# ---------------------------------------------------------------------------
# 3. Candle endpoint helpers
# ---------------------------------------------------------------------------

def fetch_live_batch(tickers, start_ts, end_ts):
    url = (f"{API}/markets/candlesticks?market_tickers={','.join(tickers)}"
           f"&start_ts={start_ts}&end_ts={end_ts}&period_interval=1")
    j = http_get_json(url)
    out = {}
    for m in j.get("markets", []) or []:
        tk = m.get("market_ticker") or m.get("ticker")
        if tk:
            out[tk] = m.get("candlesticks", []) or []
    return out


def fetch_historical_single(ticker, start_ts, end_ts):
    url = f"{API}/historical/markets/{ticker}/candlesticks?start_ts={start_ts}&end_ts={end_ts}&period_interval=1"
    j = http_get_json(url)
    return j.get("candlesticks", []) or []


def fetch_batch_chunk(tickers, start_ts, end_ts):
    try:
        res = fetch_live_batch(tickers, start_ts, end_ts)
    except TooManyCandles:
        if len(tickers) == 1:
            res = {}
        else:
            mid = len(tickers) // 2
            res = fetch_batch_chunk(tickers[:mid], start_ts, end_ts)
            res.update(fetch_batch_chunk(tickers[mid:], start_ts, end_ts))
            return res
    missing = [t for t in tickers if t not in res]
    for t in missing:
        try:
            res[t] = fetch_live_batch([t], start_ts, end_ts).get(t, [])
        except Exception:
            res[t] = None
    for t in missing:
        if not res.get(t):
            try:
                res[t] = fetch_historical_single(t, start_ts, end_ts)
            except Exception:
                res[t] = None
    return res


# ---------------------------------------------------------------------------
# 4. T-60m candle quote scan (all dates, candle only)
# ---------------------------------------------------------------------------

def _parse_t60_quote(candles, T0):
    if not candles:
        return {"bid": None, "ask": None, "bar_diff_sec": None}
    best = None
    best_abs = 10 ** 9
    best_neg = False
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
    if best is None or best_abs > 120:
        return {"bid": None, "ask": None, "bar_diff_sec": None}
    return {"bid": candle_bid_close(best), "ask": candle_ask_close(best), "bar_diff_sec": int(best_abs)}


def scan_t60_quotes(markets, tips):
    by_event = defaultdict(list)
    for tk, m in markets.items():
        if m["event_code"] in tips:
            by_event[m["event_code"]].append(tk)
    groups = []
    for code, tks in sorted(by_event.items()):
        tip = tips[code]["tip_epoch"]
        T0 = tip - 3600
        start_ts = (T0 - 120) // 60 * 60
        end_ts = T0 + 120
        tks = sorted(tks)
        for i in range(0, len(tks), 100):
            groups.append((code, tks[i:i + 100], start_ts, end_ts))

    def worker(task):
        code, tks, s, e = task
        T0 = tips[code]["tip_epoch"] - 3600
        cs_map = fetch_batch_chunk(tks, s, e)
        out = {}
        for tk in tks:
            out[tk] = _parse_t60_quote(cs_map.get(tk), T0)
        return out

    scan = {}
    errors = 0
    failed_tks = []
    done = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(worker, task): task for task in groups}
        for fut in as_completed(futs):
            task = futs[fut]
            try:
                scan.update(fut.result())
            except Exception as exn:
                errors += 1
                if errors <= 10:
                    print(f"[scanT60] ERR {task[0]}: {type(exn).__name__}: {exn}", flush=True)
                failed_tks.extend(task[1])
            done += 1
            if done % 100 == 0 or done == len(groups):
                print(f"[scanT60] {done}/{len(groups)} errors={errors} elapsed={time.time()-t0:.1f}s", flush=True)
    if failed_tks:
        print(f"[scanT60] retry singles for {len(failed_tks)} tickers", flush=True)
        for tk in failed_tks:
            m = markets[tk]
            info = tips.get(m["event_code"])
            if not info:
                continue
            T0 = info["tip_epoch"] - 3600
            s = (T0 - 120) // 60 * 60
            e = T0 + 120
            cs = None
            try:
                cs = fetch_live_batch([tk], s, e).get(tk, [])
            except Exception:
                cs = None
            if not cs:
                try:
                    cs = fetch_historical_single(tk, s, e)
                except Exception:
                    cs = None
            scan[tk] = _parse_t60_quote(cs, T0)
    bar_diff = Counter()
    for q in scan.values():
        if q["bar_diff_sec"] is not None:
            bar_diff[q["bar_diff_sec"]] += 1
    audit = {
        "groups": len(groups),
        "errors": errors,
        "tickers_scanned": len(scan),
        "tickers_with_any_candle": sum(
            1 for v in scan.values() if v["bid"] is not None or v["ask"] is not None),
        "bar_diff_sec_top": dict(sorted(bar_diff.items(), key=lambda kv: -kv[1])[:8]),
    }
    return scan, audit


def build_universe(markets, tips, scan):
    universe = {}
    counts = {
        "total_regular_markets": len(markets),
        "excluded_no_tip": 0,
        "candle_quote_available": 0,
        "candle_qualifying": 0,
    }
    for tk, m in markets.items():
        info = tips.get(m["event_code"])
        if not info:
            counts["excluded_no_tip"] += 1
            continue
        tip = info["tip_epoch"]
        slate = info["et_slate"]
        regime = regime_of(slate)
        if regime == "outside":
            continue
        T0 = tip - 3600
        sq = scan.get(tk)
        if not sq or sq["bid"] is None or sq["ask"] is None:
            continue
        counts["candle_quote_available"] += 1
        if not qualifies(sq["bid"], sq["ask"]):
            continue
        bid0 = float(sq["bid"])
        ask0 = float(sq["ask"])
        spread_c = (ask0 - bid0) * 100.0
        counts["candle_qualifying"] += 1
        universe[tk] = {
            "ticker": tk,
            "series": m["series"],
            "series_group": series_group_of(m["series"]),
            "event_code": m["event_code"],
            "game_key": m["game_key"],
            "player": m["player"],
            "line": m["line"],
            "slate_et": slate,
            "pt_slate": info["pt_slate"],
            "regime": regime,
            "tip": tip,
            "T0": T0,
            "bid0": bid0,
            "ask0": ask0,
            "spread_c": spread_c,
            "spread_bucket": spread_bucket_cents(spread_c),
            "quote_bar_diff_sec": sq["bar_diff_sec"],
        }
    return universe, counts


# ---------------------------------------------------------------------------
# 5. Trades fetch + fill detection
# ---------------------------------------------------------------------------

def get_trade_cutoff_epoch():
    try:
        j = http_get_json(API + "/historical/cutoff")
    except Exception:
        j = {}
    s = j.get("trades_created_ts") or CUTOFF_TRADES_FALLBACK
    ep = parse_iso_epoch(s)
    return (int(ep) if ep else int(parse_iso_epoch(CUTOFF_TRADES_FALLBACK))), s


def fetch_trades_segment(ticker, min_ts, max_ts, endpoint, max_pages=TRADE_MAX_PAGES):
    path = "/markets/trades" if endpoint == "live" else "/historical/trades"
    out = []
    cur = None
    pages = 0
    capped = False
    while True:
        q = {"ticker": ticker, "min_ts": int(min_ts), "max_ts": int(max_ts), "limit": 1000}
        if cur:
            q["cursor"] = cur
        j = http_get_json(API + path + "?" + urllib.parse.urlencode(q))
        tr = j.get("trades", []) or []
        out.extend(tr)
        pages += 1
        cur = j.get("cursor")
        if not cur or not tr:
            if cur and not tr:
                capped = True
            break
        if pages >= max_pages:
            capped = True
            break
    return out, pages, capped


def parse_trade(t):
    ts = parse_iso_epoch(t.get("created_time"))
    if ts is None:
        return None
    yp = _num(t.get("yes_price_dollars"))
    if yp is None:
        yp = _num(t.get("yes_price"))
        if yp is not None and yp > 1.5:
            yp = yp / 100.0
    if yp is None:
        return None
    cnt = _num(t.get("count_fp"))
    if cnt is None:
        cnt = _num(t.get("count"))
    if cnt is None or cnt <= 0:
        return None
    return (float(ts), float(yp), float(cnt), bool(t.get("is_block_trade")), t.get("trade_id"))


def cum_fill(trades, cond, threshold=CONTRACTS):
    cum = 0.0
    n = 0
    for ts, yp, cnt, blk, tid in trades:
        if cond(yp):
            cum += cnt
            n += 1
            if cum >= threshold - 1e-9:
                return {"ts": ts, "cum": round(cum, 2), "n_trades": n}
    return None


def fill_block(trades, bid0, ask0):
    return {
        "yes_harsh": cum_fill(trades, lambda p: p < bid0 - EPS),
        "yes_generous": cum_fill(trades, lambda p: p <= bid0 + EPS),
        "no_harsh": cum_fill(trades, lambda p: p > ask0 + EPS),
        "no_generous": cum_fill(trades, lambda p: p >= ask0 - EPS),
    }


def analyze_trades_for_ticker(task):
    tk, T0, tip, bid0, ask0, cut_ts = task
    lo = int(math.floor(T0)) - 2
    hi = int(math.ceil(tip)) + 2
    if hi <= cut_ts:
        segs = [("historical", lo, hi)]
    elif lo >= cut_ts:
        segs = [("live", lo, hi)]
    else:
        segs = [("historical", lo, cut_ts), ("live", cut_ts, hi)]
    raw = []
    pages_total = 0
    capped = False
    for ep, s, e in segs:
        tr, pages, cap = fetch_trades_segment(tk, s, e, ep)
        raw.extend(tr)
        pages_total += pages
        capped = capped or cap
    seen = set()
    trades = []
    n_block = 0
    n_returned = 0
    for t in raw:
        pt = parse_trade(t)
        if pt is None:
            continue
        n_returned += 1
        ts, yp, cnt, blk, tid = pt
        if not (ts > T0 + 1e-6 and ts < tip - 1e-6):
            continue
        if tid:
            if tid in seen:
                continue
            seen.add(tid)
        if blk:
            n_block += 1
            continue
        trades.append(pt)
    trades.sort(key=lambda z: (z[0], str(z[4] or "")))
    return tk, {
        "n_window": len(trades),
        "n_block": n_block,
        "n_returned": n_returned,
        "pages": pages_total,
        "capped": capped,
        "fills": fill_block(trades, bid0, ask0),
    }


def load_trade_cache():
    out = {}
    if not CACHE_PATH.exists():
        return out
    try:
        with open(CACHE_PATH, "r") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                tk = rec.get("tk")
                if tk:
                    out[tk] = rec["v"]
    except Exception as e:
        print(f"[cache] read error: {e}", flush=True)
    return out


def fetch_all_trades(universe, use_cache=True):
    cut_ts, cut_str = get_trade_cutoff_epoch()
    trade_results = load_trade_cache() if use_cache else {}
    if trade_results:
        trade_results = {tk: v for tk, v in trade_results.items() if tk in universe}
        print(f"[trades] cache loaded {len(trade_results)} tickers", flush=True)
    tasks = [
        (tk, u["T0"], u["tip"], u["bid0"], u["ask0"], cut_ts)
        for tk, u in sorted(universe.items()) if tk not in trade_results
    ]
    print(f"[trades] {len(tasks)} tickers to fetch (cutoff={cut_str}, interval={REQ_INTERVAL}, workers={WORKERS})",
          flush=True)
    cache_f = open(CACHE_PATH, "a") if use_cache else None
    failed = []
    errors = 0
    done = 0
    t0 = time.time()
    pending_write = 0
    try:
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            for start in range(0, len(tasks), 2000):
                batch = tasks[start:start + 2000]
                futs = {ex.submit(analyze_trades_for_ticker, t): t[0] for t in batch}
                for fut in as_completed(futs):
                    tk = futs[fut]
                    try:
                        rtk, comp = fut.result()
                    except Exception as e:
                        errors += 1
                        failed.append(tk)
                        if errors <= 10:
                            print(f"[trades] ERR {tk}: {type(e).__name__}: {e}", flush=True)
                        done += 1
                        continue
                    trade_results[rtk] = comp
                    if cache_f is not None:
                        cache_f.write(json.dumps({"tk": rtk, "v": comp}, separators=(",", ":")) + "\n")
                        pending_write += 1
                        if pending_write >= TRADE_BATCH_CACHE_FLUSH:
                            cache_f.flush()
                            pending_write = 0
                    done += 1
                    if done % 1000 == 0 or done == len(tasks):
                        print(f"[trades] {done}/{len(tasks)} errors={errors} elapsed={time.time()-t0:.1f}s "
                              f"http={dict(HTTP_STATS)}", flush=True)
                if cache_f is not None:
                    cache_f.flush()
    finally:
        if cache_f is not None:
            cache_f.close()
    # retry passes for failed tickers
    for attempt in range(2):
        if not failed:
            break
        print(f"[trades] retry pass {attempt + 1} for {len(failed)} failed tickers", flush=True)
        retry_failed = []
        for tk in failed:
            u = universe[tk]
            task = (tk, u["T0"], u["tip"], u["bid0"], u["ask0"], cut_ts)
            try:
                rtk, comp = analyze_trades_for_ticker(task)
                trade_results[rtk] = comp
                if cache_f is not None:
                    pass
            except Exception as e:
                retry_failed.append(tk)
        failed = retry_failed
    for tk in failed:
        trade_results[tk] = {"error": True, "fills": {}, "n_window": 0, "n_block": 0,
                             "n_returned": 0, "pages": 0, "capped": False}
    n_block_total = sum(v.get("n_block", 0) for v in trade_results.values() if isinstance(v, dict))
    capped_tickers = sorted(tk for tk, v in trade_results.items()
                            if isinstance(v, dict) and v.get("capped"))
    error_tickers = sorted(tk for tk, v in trade_results.items()
                           if isinstance(v, dict) and v.get("error"))
    meta = {
        "trade_endpoint_cutoff_utc": cut_str,
        "tickers": len(trade_results),
        "block_trades_dropped": n_block_total,
        "pagination_capped_tickers": len(capped_tickers),
        "pagination_capped_examples": capped_tickers[:20],
        "trade_fetch_error_tickers": len(error_tickers),
        "trade_fetch_error_examples": error_tickers[:20],
        "http_stats": dict(HTTP_STATS),
        "elapsed_sec": round(time.time() - t0, 1),
    }
    return trade_results, meta


# ---------------------------------------------------------------------------
# 6. Closing quotes strictly after fill and strictly before scheduled start
# ---------------------------------------------------------------------------

def closing_worker(task):
    items, start_ts, end_ts = task
    tks = [it[0] for it in items]
    cs_map = fetch_batch_chunk(tks, start_ts, end_ts)
    out = {}
    invalid = 0
    for tk, tip, qs in items:
        bars = []
        for c in cs_map.get(tk) or []:
            try:
                ept = int(c["end_period_ts"])
            except Exception:
                continue
            b = candle_bid_close(c)
            a = candle_ask_close(c)
            if b is None or a is None:
                continue
            bars.append((ept, b, a))
        bars.sort(key=lambda z: z[0])
        for vkey, fts in qs:
            best = None
            for ept, b, a in bars:
                if ept <= fts + 1e-6:
                    continue
                if ept >= tip - 1e-6:
                    continue
                if not (0.0 < b <= a < 1.0):
                    invalid += 1
                    continue
                best = (ept, b, a)
            if best is None:
                out[(tk, vkey)] = None
            else:
                out[(tk, vkey)] = {
                    "mid_yes": (best[1] + best[2]) / 2.0,
                    "bid": best[1],
                    "ask": best[2],
                    "ept": best[0],
                }
    return out, invalid


def fetch_closing_quotes(universe, trade_results):
    queries = defaultdict(list)
    for tk, tr in trade_results.items():
        fills = tr.get("fills") or {}
        for vkey, f in fills.items():
            if f:
                queries[tk].append((vkey, f["ts"]))
    by_event = defaultdict(list)
    for tk, qs in queries.items():
        u = universe[tk]
        by_event[u["event_code"]].append((tk, u["tip"], qs))
    tasks = []
    for code, items in sorted(by_event.items()):
        items.sort()
        min_ts = min(ts for _, _, qs in items for _, ts in qs)
        max_tip = max(it[1] for it in items)
        start_ts = int(math.floor(min_ts / 60.0) * 60) - 120
        end_ts = int(math.ceil(max_tip / 60.0) * 60) + 60
        est_bars = max(1, (end_ts - start_ts) // 60 + 3)
        chunk = max(10, min(100, 9000 // est_bars))
        for i in range(0, len(items), chunk):
            tasks.append((items[i:i + chunk], start_ts, end_ts))
    closing = {}
    invalid_total = 0
    errors = 0
    done = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(closing_worker, task): task for task in tasks}
        for fut in as_completed(futs):
            task = futs[fut]
            try:
                out, inv = fut.result()
                closing.update(out)
                invalid_total += inv
            except Exception as e:
                errors += 1
                if errors <= 10:
                    print(f"[closing] ERR batch: {type(e).__name__}: {e}", flush=True)
                for tk, tip, qs in task[0]:
                    for vkey, _ in qs:
                        closing[(tk, vkey)] = None
            done += 1
            if done % 100 == 0 or done == len(tasks):
                print(f"[closing] {done}/{len(tasks)} errors={errors} elapsed={time.time()-t0:.1f}s", flush=True)
    meta = {
        "tickers_with_fills": len(queries),
        "fill_queries": sum(len(v) for v in queries.values()),
        "batches": len(tasks),
        "errors": errors,
        "invalid_two_sided_bars_skipped": invalid_total,
    }
    return closing, meta


# ---------------------------------------------------------------------------
# 7. Scoring, PSG aggregation, cluster SE, decision
# ---------------------------------------------------------------------------

def build_scored_records(side, variant, universe, trade_results, closing):
    recs = []
    for tk in sorted(trade_results.keys()):
        tr = trade_results[tk]
        fills = tr.get("fills") or {}
        vkey = f"{side.lower()}_{variant}"
        f = fills.get(vkey)
        if not f:
            continue
        u = universe[tk]
        if side == "YES":
            entry_c = 100.0 * u["bid0"]
        else:
            entry_c = 100.0 * (1.0 - u["ask0"])
        cm = closing.get((tk, vkey))
        if cm is not None:
            mid_yes_c = 100.0 * cm["mid_yes"]
            close_side_c = mid_yes_c if side == "YES" else (100.0 - mid_yes_c)
        else:
            close_side_c = None
        p = entry_c / 100.0
        fee_unrounded_c = 100.0 * FEE_STRESS_RATE * p * (1.0 - p)
        order_fee_cents = math.ceil(round(CONTRACTS * fee_unrounded_c, 6) - 1e-9)
        fee_cent_rounded_c = order_fee_cents / CONTRACTS
        if close_side_c is not None:
            sp = close_side_c - entry_c
            score_primary = sp
            score_fee_un = sp - fee_unrounded_c
            score_fee_cr = sp - fee_cent_rounded_c
        else:
            score_primary = None
            score_fee_un = None
            score_fee_cr = None
        recs.append({
            "ticker": tk,
            "game_key": u["game_key"],
            "date": u["slate_et"],
            "regime": u["regime"],
            "series": u["series"],
            "series_group": u["series_group"],
            "player": u["player"],
            "spread_c": u["spread_c"],
            "spread_bucket": u["spread_bucket"],
            "entry_c": entry_c,
            "entry_bucket": entry_bucket_cents(entry_c),
            "fill_ts": f["ts"],
            "fill_cum": f["cum"],
            "has_quote": close_side_c is not None,
            "closing_mid_c": close_side_c,
            "score_primary_c": score_primary,
            "score_fee_unrounded_c": score_fee_un,
            "score_fee_cent_c": score_fee_cr,
            "noquote_loss_c": -entry_c,
        })
    return recs


def build_psg_obs(recs, score_key="score_primary_c", noquote_loss=False):
    groups = defaultdict(list)
    for r in recs:
        v = r.get(score_key)
        if v is None:
            if noquote_loss:
                v = r["noquote_loss_c"]
            else:
                continue
        groups[(r["game_key"], r["series"], r["player"])].append((v, r))
    obs = []
    for (gk, se, pl), items in groups.items():
        vals = [x[0] for x in items]
        r0 = items[0][1]
        obs.append({
            "game_key": gk,
            "date": r0["date"],
            "regime": r0["regime"],
            "series": se,
            "series_group": r0["series_group"],
            "spread_c": sum(r["spread_c"] for _, r in items) / len(items),
            "entry_c": sum(r["entry_c"] for _, r in items) / len(items),
            "player": pl,
            "score": sum(vals) / len(vals),
            "n_strikes": len(items),
            "n_noquote": sum(1 for _, r in items if not r["has_quote"]),
        })
    return obs


def cluster_se(vals, clusters):
    n = len(vals)
    if n < 2:
        return None
    mean = sum(vals) / n
    sums = defaultdict(float)
    for v, g in zip(vals, clusters):
        sums[g] += (v - mean)
    G = len(sums)
    if G < 2:
        return None
    s = sum(v * v for v in sums.values())
    return math.sqrt((G / (G - 1.0)) * s) / n


def summarize_obs(obs, key="score"):
    vals = [o[key] for o in obs]
    n = len(vals)
    if n == 0:
        return {"n": 0, "n_games": 0, "n_dates": 0, "mean_cents": None, "median_cents": None,
                "se_cluster_game": None, "se_cluster_date": None, "se_used": None,
                "t_stat": None, "pct_positive": None}
    mean = sum(vals) / n
    se_g = cluster_se(vals, [o["game_key"] for o in obs])
    se_d = cluster_se(vals, [o["date"] for o in obs])
    cands = [x for x in (se_g, se_d) if x is not None]
    se = max(cands) if cands else None
    t = None
    if se is not None and se > 0:
        t = mean / se
    return {
        "n": n,
        "n_games": len(set(o["game_key"] for o in obs)),
        "n_dates": len(set(o["date"] for o in obs)),
        "mean_cents": round(mean, 4),
        "median_cents": round(statistics.median(vals), 4),
        "se_cluster_game": None if se_g is None else round(se_g, 4),
        "se_cluster_date": None if se_d is None else round(se_d, 4),
        "se_used": None if se is None else round(se, 4),
        "t_stat": None if t is None else round(t, 3),
        "pct_positive": round(100.0 * sum(1 for v in vals if v > 0) / n, 2),
    }


def summarize_unit(recs, score_key="score_primary_c", noquote_loss=False):
    psg_obs = build_psg_obs(recs, score_key, noquote_loss)
    psg_sum = summarize_obs(psg_obs)
    if score_key == "score_primary_c" and not noquote_loss:
        strike_recs = [r for r in recs if r.get(score_key) is not None]
    elif noquote_loss:
        strike_recs = [{"game_key": r["game_key"], "date": r["date"],
                        "score": (r.get(score_key) if r.get(score_key) is not None else r["noquote_loss_c"])}
                       for r in recs]
    else:
        strike_recs = [r for r in recs if r.get(score_key) is not None]
    strike_sum = summarize_obs(strike_recs)
    return psg_sum, strike_sum


def split_table(obs, bucket_fn, order_keys=None):
    groups = defaultdict(list)
    for o in obs:
        groups[bucket_fn(o)].append(o)
    keys = order_keys if order_keys else sorted(groups.keys())
    out = {}
    for k in keys:
        items = groups.get(k, [])
        s = summarize_obs(items)
        out[k] = {
            "n_psg": s["n"],
            "n_games": s["n_games"],
            "mean_cents": s["mean_cents"],
            "se_used": s["se_used"],
            "t_stat": s["t_stat"],
            "pct_positive": s["pct_positive"],
        }
    return out


def evaluate_side(side, universe, trade_results, closing):
    out = {"side": side}
    fills = {v: [tk for tk, tr in trade_results.items()
                 if (tr.get("fills") or {}).get(f"{side.lower()}_{v}")]
             for v in ("harsh", "generous")}
    for v in ("harsh", "generous"):
        tks = fills[v]
        psgs = set((universe[tk]["game_key"], universe[tk]["series"], universe[tk]["player"]) for tk in tks)
        games = set(universe[tk]["game_key"] for tk in tks)
        dates = set(universe[tk]["slate_et"] for tk in tks)
        out[v + "_fills"] = {
            "markets": len(tks),
            "psg": len(psgs),
            "games": len(games),
            "dates": len(dates),
        }
    # primary unit = PSG
    h_recs = build_scored_records(side, "harsh", universe, trade_results, closing)
    g_recs = build_scored_records(side, "generous", universe, trade_results, closing)
    h_psg = build_psg_obs(h_recs, "score_primary_c")
    h_psg_sum = summarize_obs(h_psg)
    h_strike_sum = summarize_obs(
        [{"game_key": r["game_key"], "date": r["date"], "score": r["score_primary_c"]}
         for r in h_recs if r["score_primary_c"] is not None])
    g_psg = build_psg_obs(g_recs, "score_primary_c")
    g_psg_sum = summarize_obs(g_psg)
    g_strike_sum = summarize_obs(
        [{"game_key": r["game_key"], "date": r["date"], "score": r["score_primary_c"]}
         for r in g_recs if r["score_primary_c"] is not None])

    # no-quote-after-fill diagnostics & stress 2
    h_noquote_mkts = [r for r in h_recs if not r["has_quote"]]
    h_psg_all = set((r["game_key"], r["series"], r["player"]) for r in h_recs)
    h_psg_with_quote = set((r["game_key"], r["series"], r["player"])
                           for r in h_recs if r["has_quote"])
    h_psg_noquote = h_psg_all - h_psg_with_quote
    g_noquote_mkts = [r for r in g_recs if not r["has_quote"]]
    g_psg_all = set((r["game_key"], r["series"], r["player"]) for r in g_recs)
    g_psg_with_quote = set((r["game_key"], r["series"], r["player"])
                           for r in g_recs if r["has_quote"])

    h_stress2_psg = build_psg_obs(h_recs, "score_primary_c", noquote_loss=True)
    h_stress2_sum = summarize_obs(h_stress2_psg)
    g_stress2_psg = build_psg_obs(g_recs, "score_primary_c", noquote_loss=True)
    g_stress2_sum = summarize_obs(g_stress2_psg)

    # stress 1 fee (no-quote excluded, same as primary)
    h_fee_un_psg = build_psg_obs(h_recs, "score_fee_unrounded_c")
    h_fee_un_sum = summarize_obs(h_fee_un_psg)
    h_fee_cr_psg = build_psg_obs(h_recs, "score_fee_cent_c")
    h_fee_cr_sum = summarize_obs(h_fee_cr_psg)

    out["harsh"] = {
        "primary_unit": "PSG",
        "psg": h_psg_sum,
        "strike_level": h_strike_sum,
        "no_quote_after_fill": {
            "markets": len(h_noquote_mkts),
            "psg": len(h_psg_noquote),
            "psg_all_filled": len(h_psg_all),
        },
        "stress_fee_0_0175": {
            "unrounded": h_fee_un_sum,
            "cent_rounded": h_fee_cr_sum,
        },
        "stress_noquote_total_loss": {
            "psg": h_stress2_sum,
        },
    }
    out["generous"] = {
        "primary_unit": "PSG",
        "psg": g_psg_sum,
        "strike_level": g_strike_sum,
        "no_quote_after_fill": {
            "markets": len(g_noquote_mkts),
            "psg": len(g_psg_all - g_psg_with_quote),
            "psg_all_filled": len(g_psg_all),
        },
        "stress_noquote_total_loss": {
            "psg": g_stress2_sum,
        },
    }
    # descriptive splits (PSG-level harsh, description only)
    out["splits_harsh_psg"] = {
        "by_series_group": split_table(h_psg, lambda o: o["series_group"],
                                       order_keys=["pts_reb", "ast_3pt", "other_regular"]),
        "by_spread_bucket": split_table(h_psg, lambda o: spread_bucket_cents(o["spread_c"]),
                                        order_keys=["2c", "3-4c", "5-10c"]),
        "by_entry_bucket": split_table(h_psg, lambda o: entry_bucket_cents(o["entry_c"]),
                                       order_keys=["lt20c", "20-40c", "40-60c", "60-80c", "gt80c"]),
        "by_regime": split_table(h_psg, lambda o: o["regime"],
                                 order_keys=[r[0] for r in REGIMES]),
    }
    out["splits_harsh_strike"] = {
        "by_series_group": split_table(
            [{"game_key": r["game_key"], "date": r["date"], "series_group": r["series_group"],
              "spread_c": r["spread_c"], "entry_c": r["entry_c"], "score": r["score_primary_c"]}
             for r in h_recs if r["score_primary_c"] is not None],
            lambda o: o["series_group"], order_keys=["pts_reb", "ast_3pt", "other_regular"]),
        "by_spread_bucket": split_table(
            [{"game_key": r["game_key"], "date": r["date"], "series_group": r["series_group"],
              "spread_c": r["spread_c"], "entry_c": r["entry_c"], "score": r["score_primary_c"]}
             for r in h_recs if r["score_primary_c"] is not None],
            lambda o: spread_bucket_cents(o["spread_c"]), order_keys=["2c", "3-4c", "5-10c"]),
        "by_entry_bucket": split_table(
            [{"game_key": r["game_key"], "date": r["date"], "series_group": r["series_group"],
              "spread_c": r["spread_c"], "entry_c": r["entry_c"], "score": r["score_primary_c"]}
             for r in h_recs if r["score_primary_c"] is not None],
            lambda o: entry_bucket_cents(o["entry_c"]),
            order_keys=["lt20c", "20-40c", "40-60c", "60-80c", "gt80c"]),
        "by_regime": split_table(
            [{"game_key": r["game_key"], "date": r["date"], "regime": r["regime"],
              "series_group": r["series_group"], "spread_c": r["spread_c"],
              "entry_c": r["entry_c"], "score": r["score_primary_c"]}
             for r in h_recs if r["score_primary_c"] is not None],
            lambda o: o["regime"], order_keys=[r[0] for r in REGIMES]),
    }
    # decision table
    harsh_fill_psg_n = out["harsh_fills"]["psg"]
    harsh_fill_mkt_n = out["harsh_fills"]["markets"]
    gen_mean = g_psg_sum["mean_cents"]
    h_mean = h_psg_sum["mean_cents"]
    h_t = h_psg_sum["t_stat"]
    s_fee_un = h_fee_un_sum["mean_cents"]
    s_fee_cr = h_fee_cr_sum["mean_cents"]
    s_noq = h_stress2_sum["mean_cents"]
    reasons = []
    if harsh_fill_psg_n < 1000:
        decision = "Too small to say"
        reasons.append(f"harsh filled PSGs={harsh_fill_psg_n} < 1000 (markets={harsh_fill_mkt_n})")
        if harsh_fill_mkt_n >= 1000:
            reasons.append("FLAG: markets>=1000 while PSG<1000; gate uses primary PSG unit")
    elif gen_mean is not None and gen_mean <= 0:
        decision = "Killed"
        reasons.append(f"generous PSG mean={gen_mean}c <= 0")
    elif (h_mean is not None and h_mean > 0 and h_t is not None and h_t >= 3.0
          and s_fee_un is not None and s_fee_un > 0
          and s_fee_cr is not None and s_fee_cr > 0
          and s_noq is not None and s_noq > 0):
        decision = "Write forward test on new games"
        reasons.append(f"harsh PSG mean={h_mean}c > 0, t={h_t} >= 3.0, all stress means > 0")
    else:
        decision = "Parked"
        reasons.append(
            f"harsh mean={h_mean}c (t={h_t}), generous mean={gen_mean}c, "
            f"fee stress unrounded={s_fee_un}c cent-rounded={s_fee_cr}c, noquote stress={s_noq}c")
    out["decision"] = decision
    out["decision_reason"] = "; ".join(reasons)
    return out


# ---------------------------------------------------------------------------
# 8. Sensitivity for 26DEC16LALMIN (discovery tip 1,020s earlier than ESPN)
# ---------------------------------------------------------------------------

def discovery_tip_for_event(game_key):
    try:
        d = ds.dataset(str(DISCOVERY), format="parquet")
        f = ((ds.field("window") == "T60") & (ds.field("sport") == "NBA")
             & (ds.field("game_key") == game_key))
        t = d.to_table(columns=["snapshot_ts_utc", "minutes_to_tip"], filter=f)
        dd = t.to_pydict()
        vals = []
        for s, m in zip(dd["snapshot_ts_utc"], dd["minutes_to_tip"]):
            ep = parse_iso_epoch(s)
            mm = _num(m)
            if ep is not None and mm is not None:
                vals.append(ep + mm * 60.0)
        if vals:
            vals.sort()
            med = vals[len(vals) // 2]
            return int(round(med / 60.0) * 60)
    except Exception as e:
        print(f"[sensitivity] discovery tip read failed: {e}", flush=True)
    return None


def sensitivity_check(markets, tips, universe, trade_results, closing, primary_side_res):
    ev_markets = {tk: m for tk, m in markets.items() if m["event_code"] == SENSITIVITY_EVENT}
    if not ev_markets or SENSITIVITY_EVENT not in tips:
        return {"available": False, "note": "event not present"}
    espn_tip = tips[SENSITIVITY_EVENT]["tip_epoch"]
    disc_tip = discovery_tip_for_event("NBA|" + SENSITIVITY_EVENT)
    if disc_tip is None:
        return {"available": False, "note": "discovery tip not found", "espn_tip": espn_tip}
    alt_tips = {SENSITIVITY_EVENT: {
        "tip_epoch": disc_tip,
        "et_slate": tips[SENSITIVITY_EVENT]["et_slate"],
        "pt_slate": tips[SENSITIVITY_EVENT]["pt_slate"],
        "event_date": tips[SENSITIVITY_EVENT]["event_date"],
        "source": "discovery_quote_time_log_sensitivity",
    }}
    alt_scan, alt_scan_audit = scan_t60_quotes(ev_markets, alt_tips)
    alt_universe, alt_build = build_universe(ev_markets, alt_tips, alt_scan)
    alt_trades, alt_meta = fetch_all_trades(alt_universe, use_cache=False)
    alt_closing, alt_close_meta = fetch_closing_quotes(alt_universe, alt_trades)
    ev_universe = {tk: u for tk, u in universe.items()
                   if u["game_key"] == "NBA|" + SENSITIVITY_EVENT}
    ev_trades = {tk: trade_results[tk] for tk in ev_universe if tk in trade_results}
    ev_closing = {k: v for k, v in closing.items() if k[0] in ev_universe}
    alt_sides = {}
    for side in ("YES", "NO"):
        alt_side = evaluate_side(side, alt_universe, alt_trades, alt_closing)
        prim_event_side = evaluate_side(side, ev_universe, ev_trades, ev_closing)
        alt_sides[side] = {
            "alt_universe_markets": len(alt_universe),
            "primary_event_universe_markets": len(ev_universe),
            "alt_harsh_fills": alt_side["harsh_fills"],
            "alt_generous_fills": alt_side["generous_fills"],
            "alt_harsh_psg": alt_side["harsh"]["psg"],
            "alt_generous_psg": alt_side["generous"]["psg"],
            "alt_decision": alt_side["decision"],
            "primary_event_subset": {
                "harsh_fills": prim_event_side["harsh_fills"],
                "generous_fills": prim_event_side["generous_fills"],
                "harsh_psg": prim_event_side["harsh"]["psg"],
                "generous_psg": prim_event_side["generous"]["psg"],
                "decision": prim_event_side["decision"],
                "note": "primary run uses ESPN tip for this event too",
            },
        }
    return {
        "available": True,
        "event_code": SENSITIVITY_EVENT,
        "game_key": "NBA|" + SENSITIVITY_EVENT,
        "espn_tip_epoch": espn_tip,
        "discovery_tip_epoch": disc_tip,
        "diff_sec": abs(espn_tip - disc_tip),
        "alt_universe_build": alt_build,
        "alt_trades_meta": {k: v for k, v in alt_meta.items() if k not in ("http_stats",)},
        "alt_closing_meta": alt_close_meta,
        "by_side": alt_sides,
        "note": "Minor sensitivity check only; primary run uses ESPN tip consistently for all events.",
    }


# ---------------------------------------------------------------------------
# 9. Outputs (JSON, ledger, markdown)
# ---------------------------------------------------------------------------

def is_git_tracked(path):
    try:
        import subprocess
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(ROOT), capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_write_path(path):
    path = Path(path)
    if path.exists() and is_git_tracked(path):
        stem, suf = path.stem, path.suffix
        for i in range(2, 50):
            cand = path.with_name(f"{stem}_v{i}{suf}")
            if not cand.exists():
                return cand
        raise RuntimeError(f"no safe filename for {path}")
    return path


def append_ledger_entry(result, universe, trade_results):
    HERE = str(FR)
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import frozen_evaluator as fe
    try:
        import experiment_ledger as el
        commit = el.current_git_commit()
    except Exception:
        commit = None
    study_id = "C2-STEP2-RESTING-LIMIT"
    variant_id = "C2_STEP2_HARSH_BID_RESTING_10C_T60_CANDLE_YES_NO"
    log_path = FR / "experiment_log.jsonl"
    # idempotency: do not append twice
    try:
        for line in open(log_path, "r"):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("study_id") == study_id and r.get("variant_id") == variant_id:
                return {"appended": False, "already_present": True, "path": str(log_path), "row": r}
    except Exception:
        pass
    t_yes = result["tests"]["YES"]
    t_no = result["tests"]["NO"]
    decisions = {"YES": t_yes["decision"], "NO": t_no["decision"]}
    any_fwd = any(d == "Write forward test on new games" for d in decisions.values())
    row = {
        "ts_pt": fe.now_pt(),
        "study_id": study_id,
        "variant_id": variant_id,
        "parent_variant": None,
        "family": "c2_single_market_resting_limit",
        "status": "keep" if any_fwd else "discard",
        "n": t_yes["harsh"]["psg"]["n"] + t_no["harsh"]["psg"]["n"],
        "n_psg_yes": t_yes["harsh"]["psg"]["n"],
        "n_psg_no": t_no["harsh"]["psg"]["n"],
        "n_filled_psg_yes": t_yes["harsh_fills"]["psg"],
        "n_filled_psg_no": t_no["harsh_fills"]["psg"],
        "n_filled_markets_yes": t_yes["harsh_fills"]["markets"],
        "n_filled_markets_no": t_no["harsh_fills"]["markets"],
        "decision_yes": decisions["YES"],
        "decision_no": decisions["NO"],
        "tests": {
            "YES": {
                "decision": decisions["YES"],
                "harsh_fills_psg": t_yes["harsh_fills"]["psg"],
                "harsh_fills_markets": t_yes["harsh_fills"]["markets"],
                "harsh_psg_mean_cents": t_yes["harsh"]["psg"]["mean_cents"],
                "harsh_psg_se_used": t_yes["harsh"]["psg"]["se_used"],
                "harsh_psg_t": t_yes["harsh"]["psg"]["t_stat"],
                "strike_level_mean_cents": t_yes["harsh"]["strike_level"]["mean_cents"],
                "generous_psg_mean_cents": t_yes["generous"]["psg"]["mean_cents"],
                "stress_fee_unrounded_mean_cents": t_yes["harsh"]["stress_fee_0_0175"]["unrounded"]["mean_cents"],
                "stress_fee_cent_rounded_mean_cents": t_yes["harsh"]["stress_fee_0_0175"]["cent_rounded"]["mean_cents"],
                "stress_noquote_total_loss_mean_cents": t_yes["harsh"]["stress_noquote_total_loss"]["psg"]["mean_cents"],
                "no_quote_markets": t_yes["harsh"]["no_quote_after_fill"]["markets"],
                "no_quote_psg": t_yes["harsh"]["no_quote_after_fill"]["psg"],
            },
            "NO": {
                "decision": decisions["NO"],
                "harsh_fills_psg": t_no["harsh_fills"]["psg"],
                "harsh_fills_markets": t_no["harsh_fills"]["markets"],
                "harsh_psg_mean_cents": t_no["harsh"]["psg"]["mean_cents"],
                "harsh_psg_se_used": t_no["harsh"]["psg"]["se_used"],
                "harsh_psg_t": t_no["harsh"]["psg"]["t_stat"],
                "strike_level_mean_cents": t_no["harsh"]["strike_level"]["mean_cents"],
                "generous_psg_mean_cents": t_no["generous"]["psg"]["mean_cents"],
                "stress_fee_unrounded_mean_cents": t_no["harsh"]["stress_fee_0_0175"]["unrounded"]["mean_cents"],
                "stress_fee_cent_rounded_mean_cents": t_no["harsh"]["stress_fee_0_0175"]["cent_rounded"]["mean_cents"],
                "stress_noquote_total_loss_mean_cents": t_no["harsh"]["stress_noquote_total_loss"]["psg"]["mean_cents"],
                "no_quote_markets": t_no["harsh"]["no_quote_after_fill"]["markets"],
                "no_quote_psg": t_no["harsh"]["no_quote_after_fill"]["psg"],
            },
        },
        "prior_related_tests": {
            "GH-014": {
                "script": "gh014_kalshi_maker_fill_hazard.py",
                "scope": "pooled pregame+in-game KXNBAPTS/KXNBAREB/KXNBA1H at $0 maker fee + game-winner series at 0.0175",
                "naive_through_d1c_prop_subgroup": {"F1": -0.0470, "F2": -0.0671},
                "touch_d1c": {"F1": -0.0249, "F2": -0.0486},
                "overlapping_dates": "through 2026-12-17",
            },
            "GH-023/FBQ-450": {
                "note": "1,260 fills, -2.13 pp adverse selection, -0.97% ROI at bid",
            },
            "also_related": ["XRES-029", "SLQ-026", "FBQ-034", "FBQ-570", "FBQ-479"],
        },
        "harness_version": "c2_step2_frozen_spec/1.0",
        "git_commit": commit,
        "description": (
            "C2 Step 2 frozen resting-limit test: 10 contracts at bid, T-60m candle quote (all dates), "
            "2-10c spread, trades-API fills excl. blocks (harsh through / generous touch), "
            "closing-mid score vs entry, PSG primary unit, cluster SE game/date, YES and NO judged separately."
        ),
        "research_only": True,
    }
    fe.append_log(dict(row), str(log_path))
    return {"appended": True, "path": str(log_path), "row": row}


def fmt(x, nd=2):
    if x is None:
        return "n/a"
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, int):
        return f"{x:,}"
    if isinstance(x, float):
        return f"{x:,.{nd}f}"
    return str(x)


def write_markdown(result, md_path):
    L = []
    A = L.append
    meta = result["meta"]
    cov = result["coverage"]
    uni = result["universe"]
    fl = result["fills"]
    tests = result["tests"]
    A("# C2 Step 2 — Frozen Single-Market Resting Limit Order Test (Regular NBA Props, Nov 4–Dec 26, 2026)")
    A("")
    A(f"**Generated:** {meta['generated_utc']} | **Runtime:** {meta['runtime_sec']}s | "
      f"**Dates:** {DATE_MIN}..{DATE_MAX} (ET slate) | **Research only**")
    A("")
    A("**Research only.** No live orders, no quote logger applied, no Protected-leg changes, no live model edits. "
      "No local database was opened; port 8787 was not touched. Dates after 2026-12-26 were excluded. "
      "All market metadata responses were reduced in memory to a small whitelist before persistence.")
    A("")
    A("## 1. Bottom line (per side, independently)")
    A("")
    A("| Side | Harsh fills (PSG) | Harsh fills (markets) | Harsh PSG mean (¢) | Larger SE (¢) | t | "
      "Generous PSG mean (¢) | Decision |")
    A("|---|---:|---:|---:|---:|---:|---:|---|")
    for side in ("YES", "NO"):
        t = tests[side]
        hp = t["harsh"]["psg"]
        A(f"| {side} | {fmt(t['harsh_fills']['psg'])} | {fmt(t['harsh_fills']['markets'])} | "
          f"{fmt(hp['mean_cents'], 3)} | {fmt(hp['se_used'], 3)} | {fmt(hp['t_stat'], 2)} | "
          f"{fmt(t['generous']['psg']['mean_cents'], 3)} | **{t['decision']}** |")
    A("")
    for side in ("YES", "NO"):
        A(f"- **{side} decision:** **{tests[side]['decision']}** — {tests[side]['decision_reason']}.")
    A("")
    A("**History caveat:** these dates were studied before — history can **kill** C2, never confirm it. "
      "A pass only leads to a forward paper test on new games (no live orders).")
    A("")
    A("## 2. Frozen spec summary")
    A("")
    A("- **Order:** 10 contracts resting at the bid, placed at T-60m before scheduled start (ESPN tip), never moved or cancelled, expires at scheduled start.")
    A("- **Entry price:** YES = `yes_bid_0`; NO = `100¢ - yes_ask_0`.")
    A("- **T-60m quote:** 1-min candle two-sided quote on **every date** (`yes_bid.close` / `yes_ask.close`, closest bar within ±120s of T-60m).")
    A("- **Starting spread filter:** 2¢ to 10¢ inclusive (`0 < yes_bid_0 < yes_ask_0 < 100¢`).")
    A("- **Fills:** public trades API (`/markets/trades` + `/historical/trades`, fully paginated), trades strictly after T-60m and strictly before scheduled start, block trades excluded.")
    A("- **Harsh fill:** cumulative ≥ 10 contracts traded strictly through our price (YES `yes_price < bid0`; NO `yes_price > ask0`).")
    A("- **Generous fill:** cumulative ≥ 10 contracts traded at or through our price (YES `yes_price ≤ bid0`; NO `yes_price ≥ ask0`).")
    A("- **Score (¢):** `closing_mid_side - entry_price_side - maker_fee_cents`; closing mid = last valid two-sided 1-min candle midpoint strictly after the fill and strictly before scheduled start.")
    A("- **Fees:** primary maker fee $0 (verified `fee_type=quadratic`, `fee_multiplier=1` on regular NBA prop series). Stress 1: `0.0175*P*(1-P)` (unrounded and cent-rounded). Stress 2: no quote after fill = total loss `-entry_price_side`.")
    A("- **Primary unit:** one player-stat-game (game_key, series, player) counts once (average across strikes within PSG); strike-level reported separately. Cluster SE by game and by date; larger SE used for t.")
    A("")
    A("## 3. Universe and coverage")
    A("")
    A("| Item | Value |")
    A("|---|---:|")
    A(f"| Regular NBA prop markets in metadata (Nov 4–Dec 26) | {fmt(cov['markets_regular_total'])} |")
    A(f"| Markets with T-60m candle quote | {fmt(cov['universe_build']['candle_quote_available'])} |")
    A(f"| Universe markets (two-sided quote, spread 2–10¢) | {fmt(cov['universe_build']['candle_qualifying'])} |")
    A(f"| Universes PSGs / games / dates | {fmt(uni['overall']['psg'])} / {fmt(uni['overall']['games'])} / {fmt(uni['overall']['dates'])} |")
    A(f"| ESPN dates queried / with games / games | {fmt(cov['espn']['dates_queried'])} / {fmt(cov['espn']['dates_with_games'])} / {fmt(cov['espn']['games'])} |")
    A(f"| Events with tips / unmatched / sources | {fmt(cov['tips']['n_events'])} / {fmt(cov['tips']['unmatched_event_codes'])} / {cov['tips']['source_counts']} |")
    A(f"| Event-date vs ET slate mismatch | {fmt(cov['tips']['event_date_vs_et_slate_mismatch'])} |")
    A(f"| Step 1 candle-qualifying cross-check | {fmt(cov['step1_cross_check'].get('step1_candle_qualifying_all'))} |")
    A("")
    A("### 3.1 Universe by date regime")
    A("")
    A("| Regime | Markets | PSG | Games | Dates |")
    A("|---|---:|---:|---:|---:|")
    for k, v in uni["by_regime"].items():
        A(f"| {k} | {fmt(v['markets'])} | {fmt(v['psg'])} | {fmt(v['games'])} | {fmt(v['dates'])} |")
    A("")
    A("### 3.2 Universe by series")
    A("")
    A("| Series | Markets | PSG | Games | Dates |")
    A("|---|---:|---:|---:|---:|")
    for k, v in uni["by_series"].items():
        A(f"| {k} | {fmt(v['markets'])} | {fmt(v['psg'])} | {fmt(v['games'])} | {fmt(v['dates'])} |")
    A("")
    A("## 4. Fill counts (trades API, block trades excluded)")
    A("")
    A(f"- Block trades dropped (in window): **{fmt(fl['block_trades_dropped'])}**")
    A(f"- Tickers where trade pagination hit a cap: **{fmt(fl['pagination_capped_tickers'])}**"
      + (f" (examples: {fl['pagination_capped_examples'][:5]})" if fl['pagination_capped_tickers'] else ""))
    A(f"- Trade fetch error tickers (after retries): **{fmt(fl['trade_fetch_error_tickers'])}**")
    A(f"- Trade endpoint cutoff: `{meta['trade_endpoint_cutoff_utc']}` (`/historical/trades` for earlier trades, `/markets/trades` after).")
    A("")
    A("| Side | Variant | Filled markets | Filled PSGs | Games | Dates |")
    A("|---|---|---:|---:|---:|---:|")
    for side in ("YES", "NO"):
        for v in ("harsh", "generous"):
            f = tests[side][v + "_fills"]
            A(f"| {side} | {v} | {fmt(f['markets'])} | {fmt(f['psg'])} | {fmt(f['games'])} | {fmt(f['dates'])} |")
    A("")
    A("## 5. Primary scores (in cents per contract; PSG unit)")
    A("")
    A("| Side | Unit | n | Mean (¢) | Median (¢) | SE game | SE date | SE used | t | % positive |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for side in ("YES", "NO"):
        for label, key in (("Harsh", "harsh"), ("Generous", "generous")):
            for ulabel, src in (("PSG", tests[side][key]["psg"]), ("Strike", tests[side][key]["strike_level"])):
                A(f"| {side} | {label} {ulabel} | {fmt(src['n'])} | {fmt(src['mean_cents'], 3)} | "
                  f"{fmt(src['median_cents'], 3)} | {fmt(src['se_cluster_game'], 3)} | "
                  f"{fmt(src['se_cluster_date'], 3)} | {fmt(src['se_used'], 3)} | {fmt(src['t_stat'], 2)} | "
                  f"{fmt(src['pct_positive'], 1)} |")
    A("")
    A("### 5.1 Stress checks (harsh, PSG unit)")
    A("")
    A("| Side | Stress | n PSG | Mean (¢) | SE used | t |")
    A("|---|---|---:|---:|---:|---:|")
    for side in ("YES", "NO"):
        t = tests[side]
        for label, src in (
            ("Fee 0.0175 unrounded", t["harsh"]["stress_fee_0_0175"]["unrounded"]),
            ("Fee 0.0175 cent-rounded", t["harsh"]["stress_fee_0_0175"]["cent_rounded"]),
            ("No quote after fill = total loss", t["harsh"]["stress_noquote_total_loss"]["psg"]),
            ("Generous no quote = total loss", t["generous"]["stress_noquote_total_loss"]["psg"]),
        ):
            A(f"| {side} | {label} | {fmt(src['n'])} | {fmt(src['mean_cents'], 3)} | "
              f"{fmt(src['se_used'], 3)} | {fmt(src['t_stat'], 2)} |")
    A("")
    A("No-quote-after-fill counts (never dropped silently):")
    A("")
    A("| Side | Variant | Markets no-quote | PSGs no-quote | PSGs all filled |")
    A("|---|---|---:|---:|---:|")
    for side in ("YES", "NO"):
        for v in ("harsh", "generous"):
            nq = tests[side][v]["no_quote_after_fill"]
            A(f"| {side} | {v} | {fmt(nq['markets'])} | {fmt(nq['psg'])} | {fmt(nq['psg_all_filled'])} |")
    A("")
    A("## 6. Decision table application (per side)")
    A("")
    A("| Rule | YES | NO |")
    A("|---|---|---|")
    A(f"| Harsh filled PSGs (gate uses primary PSG unit) | {fmt(tests['YES']['harsh_fills']['psg'])} | {fmt(tests['NO']['harsh_fills']['psg'])} |")
    A(f"| Harsh filled markets (reported) | {fmt(tests['YES']['harsh_fills']['markets'])} | {fmt(tests['NO']['harsh_fills']['markets'])} |")
    A(f"| Generous PSG mean (¢) | {fmt(tests['YES']['generous']['psg']['mean_cents'], 3)} | {fmt(tests['NO']['generous']['psg']['mean_cents'], 3)} |")
    A(f"| Harsh PSG mean (¢) | {fmt(tests['YES']['harsh']['psg']['mean_cents'], 3)} | {fmt(tests['NO']['harsh']['psg']['mean_cents'], 3)} |")
    A(f"| Harsh PSG t | {fmt(tests['YES']['harsh']['psg']['t_stat'], 2)} | {fmt(tests['NO']['harsh']['psg']['t_stat'], 2)} |")
    A(f"| Stress fee unrounded (¢) | {fmt(tests['YES']['harsh']['stress_fee_0_0175']['unrounded']['mean_cents'], 3)} | {fmt(tests['NO']['harsh']['stress_fee_0_0175']['unrounded']['mean_cents'], 3)} |")
    A(f"| Stress fee cent-rounded (¢) | {fmt(tests['YES']['harsh']['stress_fee_0_0175']['cent_rounded']['mean_cents'], 3)} | {fmt(tests['NO']['harsh']['stress_fee_0_0175']['cent_rounded']['mean_cents'], 3)} |")
    A(f"| Stress no-quote total loss (¢) | {fmt(tests['YES']['harsh']['stress_noquote_total_loss']['psg']['mean_cents'], 3)} | {fmt(tests['NO']['harsh']['stress_noquote_total_loss']['psg']['mean_cents'], 3)} |")
    A(f"| **Decision** | **{tests['YES']['decision']}** | **{tests['NO']['decision']}** |")
    A("")
    A("## 7. Required descriptive splits (harsh fills, PSG unit; description only — cannot rescue a failed side)")
    A("")
    for side in ("YES", "NO"):
        A(f"### 7.{1 if side == 'YES' else 2} Side {side}")
        A("")
        A("| Split | Bucket | n PSG | Mean (¢) | SE used | t |")
        A("|---|---|---:|---:|---:|---:|")
        for split_name, label in (
            ("by_series_group", "Series group"),
            ("by_spread_bucket", "Spread bucket"),
            ("by_entry_bucket", "Entry price bucket"),
            ("by_regime", "Date regime"),
        ):
            for bucket, v in tests[side]["splits_harsh_psg"][split_name].items():
                A(f"| {label} | {bucket} | {fmt(v['n_psg'])} | {fmt(v['mean_cents'], 3)} | "
                  f"{fmt(v['se_used'], 3)} | {fmt(v['t_stat'], 2)} |")
        A("")
        A("_PSG buckets use the PSG mean entry price and mean spread across its filled strikes; "
          "entry buckets: <20, 20–40, 40–60, 60–80, >80 (exactly 80 is in 60–80). "
          "Series groups: `pts_reb` = KXNBAPTS+KXNBAREB; `ast_3pt` = KXNBAAST+KXNBA3PT; "
          "`other_regular` = KXNBASTL+KXNBABLK+KXNBAPRA (KXNBAPR/KXNBAPA/KXNBARA had zero markets). "
          "Strike-level split means are in the JSON (`splits_harsh_strike`)._")
        A("")
    A("## 8. Sensitivity: 26DEC16LALMIN (discovery tip 1,020s earlier than ESPN)")
    A("")
    sens = result.get("sensitivity_26DEC16LALMIN", {})
    if sens.get("available"):
        A(f"- ESPN tip epoch `{sens['espn_tip_epoch']}` vs discovery tip epoch `{sens['discovery_tip_epoch']}` "
          f"(diff {sens['diff_sec']}s). Primary run uses ESPN tip for all events; this is a minor sensitivity check only.")
        A(f"- Sensitivity universe (event only): {fmt(sens['alt_universe_build']['candle_qualifying'])} markets.")
        A("")
        A("| Side | Run | Universe mkt | Harsh fills (PSG / mkt) | Harsh PSG mean (¢) | Generous PSG mean (¢) | Decision |")
        A("|---|---|---:|---:|---:|---:|---|")
        for side in ("YES", "NO"):
            b = sens["by_side"][side]
            pe = b["primary_event_subset"]
            A(f"| {side} | Primary (ESPN tip) | {fmt(b['primary_event_universe_markets'])} | "
              f"{fmt(pe['harsh_fills']['psg'])} / {fmt(pe['harsh_fills']['markets'])} | "
              f"{fmt(pe['harsh_psg']['mean_cents'], 3)} | {fmt(pe['generous_psg']['mean_cents'], 3)} | {pe['decision']} |")
            A(f"| {side} | Sensitivity (discovery tip) | {fmt(b['alt_universe_markets'])} | "
              f"{fmt(b['alt_harsh_fills']['psg'])} / {fmt(b['alt_harsh_fills']['markets'])} | "
              f"{fmt(b['alt_harsh_psg']['mean_cents'], 3)} | {fmt(b['alt_generous_psg']['mean_cents'], 3)} | {b['alt_decision']} |")
        A("")
    else:
        A(f"- Not available: {sens.get('note')}")
        A("")
    A("## 9. Prior related studies and multiple-testing ledger")
    A("")
    A("| Study | Finding / scope | Relevance |")
    A("|---|---|---|")
    A("| GH-014 (`gh014_kalshi_maker_fill_hazard.py`) | Pooled pregame+in-game `KXNBAPTS`/`KXNBAREB`/`KXNBA1H` at $0 maker fee + game-winner series at 0.0175; naive `through\\|d1c` prop subgroup F1 -4.70%, F2 -6.71%; `touch\\|d1c` F1 -2.49%, F2 -4.86%; overlapping dates through Dec 17, 2026 | Earlier related test |")
    A("| GH-023 / FBQ-450 | 1,260 fills, -2.13 pp adverse selection, -0.97% ROI at bid | Related quote-crossing sim |")
    A("| XRES-029 | NO EDGE (quote-crossing proxy) | Earlier related |")
    A("| SLQ-026 | CONDITIONAL; loses to taker at empirical toxicity | Earlier related |")
    A("| FBQ-034 | NO EDGE (fee drag; standard-series maker $0) | Earlier related |")
    A("| FBQ-570 | NO EDGE (sharp-steam maker shield) | Earlier related |")
    A("| FBQ-479 | NO EDGE (tight-spread mid-band maker rollover) | Earlier related |")
    A("")
    led = result.get("ledger", {})
    A(f"- Ledger entry appended to `experiment_log.jsonl`: **{led.get('appended')}**"
      + (f" (already present: {led.get('already_present')})" if led.get("already_present") else "")
      + f" — one logical entry with two tests (YES, NO), study_id `{led.get('row', {}).get('study_id')}`, "
        f"variant `{led.get('row', {}).get('variant_id')}`.")
    A("")
    A("## 10. Caveats and limits")
    A("")
    A("- **History can kill C2, never confirm it.** Dates Nov 4–Dec 26, 2026 were studied before; a pass only justifies a forward paper test on new games.")
    A("- **Research only:** no live orders, no logger applied, no Protected-leg changes, no live model edits.")
    A("- **Trades vs queue:** harsh/generous fills use public trade prints; queue position is unobservable in history. Generous is the optimistic bound (first in queue); harsh requires trades strictly through our price.")
    A("- **1-min candles are OHLC bars:** the T-60m quote is the closest 1-min bar within ±120s (bar-close bid/ask); closing mid uses the last valid two-sided bar strictly between the fill timestamp and the scheduled start (bar end timestamps).")
    A("- **No-quote stress:** filled markets with no valid two-sided quote strictly after fill and strictly before scheduled start are counted and re-scored as total loss in stress check 2, never dropped silently.")
    A("- **Fee stress:** `0.0175*P*(1-P)` shown unrounded (per contract) and cent-rounded (10-contract order fee rounded up to the cent, divided by 10). Primary maker fee is $0 for these series (`fee_type=quadratic`, `fee_multiplier=1`).")
    A("- **Cluster SE:** CR-style cluster-robust SE with G/(G-1) correction on PSG-level observations, clustered separately by game and by date; the larger SE is used for t (conservative).")
    A("- **Block trades:** dropped; count reported above.")
    A("- **Public unauthenticated APIs:** rate-limited/retried; historical trade endpoint used for trades before the verified cutoff and live endpoint after it (straddling windows are split).")
    A("- **26DEC16LALMIN:** discovery start was 1,020s earlier than ESPN; primary run uses ESPN tip throughout and the event is flagged in sensitivity only.")
    A("")
    A(f"_Outputs: {Path(result['meta']['json_path']).name}, {Path(result['meta']['md_path']).name}. "
      f"Script: c2_step2_resting_limit.py._")
    A("")
    md_path.write_text("\n".join(L))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def universe_summary(universe):
    by_regime = defaultdict(lambda: {"markets": 0, "psg": set(), "games": set(), "dates": set()})
    by_series = defaultdict(lambda: {"markets": 0, "psg": set(), "games": set(), "dates": set()})
    by_spread = defaultdict(lambda: {"markets": 0, "psg": set(), "games": set(), "dates": set()})
    overall = {"markets": 0, "psg": set(), "games": set(), "dates": set()}
    for tk, u in universe.items():
        key_psg = (u["game_key"], u["series"], u["player"])
        for d in (overall, by_regime[u["regime"]], by_series[u["series"]], by_spread[u["spread_bucket"]]):
            d["markets"] += 1
            d["psg"].add(key_psg)
            d["games"].add(u["game_key"])
            d["dates"].add(u["slate_et"])
    def fin(d):
        return {"markets": d["markets"], "psg": len(d["psg"]), "games": len(d["games"]), "dates": len(d["dates"])}
    return {
        "overall": fin(overall),
        "by_regime": {k: fin(v) for k, v in sorted(by_regime.items())},
        "by_series": {k: fin(v) for k, v in sorted(by_series.items())},
        "by_spread": {k: fin(v) for k, v in sorted(by_spread.items())},
    }


def main():
    t_start = time.time()
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", type=int, default=0, help="run on a few events only; no outputs written")
    args = ap.parse_args()
    print("[start] C2 Step 2 resting limit test", flush=True)

    cutoff_epoch, cutoff_str = get_trade_cutoff_epoch()
    print(f"[cutoff] trades_created_ts={cutoff_str} epoch={cutoff_epoch}", flush=True)

    espn_sched, espn_audit = load_espn_schedule()
    print("[espn]", espn_audit, flush=True)

    markets, m_audit = pull_market_metadata()
    n_markets_total = len(markets)
    print("[markets] total kept:", n_markets_total, flush=True)

    tips, tips_audit = build_event_tips(markets, espn_sched)
    print("[tips]", tips_audit, flush=True)

    if args.smoke:
        events = sorted(set(m["event_code"] for m in markets.values()),
                        key=lambda c: event_date_iso(c))
        n = max(1, args.smoke)
        if n >= len(events):
            picks = set(events)
        else:
            idxs = sorted(set(int(round(i * (len(events) - 1) / (n - 1))) for i in range(n))) if n > 1 else [0]
            picks = set(events[i] for i in idxs)
        markets = {tk: m for tk, m in markets.items() if m["event_code"] in picks}
        tips = {k: v for k, v in tips.items() if k in picks}
        print(f"[smoke] events={sorted(picks)} markets={len(markets)}", flush=True)

    scan, scan_audit = scan_t60_quotes(markets, tips)
    print("[scanT60]", scan_audit, flush=True)

    universe, ubuild = build_universe(markets, tips, scan)
    print("[universe]", ubuild, flush=True)
    del scan
    sens_markets = {tk: m for tk, m in markets.items() if m["event_code"] == SENSITIVITY_EVENT}
    del markets

    trade_results, trades_meta = fetch_all_trades(universe, use_cache=not args.smoke)
    print("[trades]", {k: v for k, v in trades_meta.items() if not k.startswith("examples")}, flush=True)

    closing, closing_meta = fetch_closing_quotes(universe, trade_results)
    print("[closing]", closing_meta, flush=True)

    side_res = {}
    for side in ("YES", "NO"):
        side_res[side] = evaluate_side(side, universe, trade_results, closing)
        t = side_res[side]
        print(f"[{side}] harsh_fills={t['harsh_fills']} generous_fills={t['generous_fills']} "
              f"harsh_psg_mean={t['harsh']['psg']['mean_cents']} t={t['harsh']['psg']['t_stat']} "
              f"gen_mean={t['generous']['psg']['mean_cents']} decision={t['decision']}", flush=True)

    if args.smoke:
        print("[smoke] done; no outputs written", flush=True)
        print(json.dumps({"scan": scan_audit, "universe": ubuild, "trades": trades_meta,
                          "closing": closing_meta,
                          "tests": {s: {"harsh_fills": side_res[s]["harsh_fills"],
                                        "generous_fills": side_res[s]["generous_fills"],
                                        "harsh_psg": side_res[s]["harsh"]["psg"],
                                        "generous_psg": side_res[s]["generous"]["psg"],
                                        "strike_harsh": side_res[s]["harsh"]["strike_level"],
                                        "decision": side_res[s]["decision"]}
                                    for s in ("YES", "NO")}}, indent=1), flush=True)
        return

    # cross-check with Step 1 candle-qualifying count (derived JSON, read-only)
    step1_cc = {}
    try:
        s1 = json.loads((FR / "c2_step1_nov04_dec26_counts_spec.json").read_text())
        s1ub = s1.get("coverage", {}).get("universe_build", {})
        step1_cc = {
            "step1_candle_qualifying_all": s1ub.get("candle_qualifying_all"),
            "step1_candle_quote_available": s1ub.get("candle_quote_available"),
            "note": "Step 1 used discovery tip for Dec 3-26 events; Step 2 uses ESPN tip for all events "
                    "(differs only for 26DEC16LALMIN).",
        }
    except Exception as e:
        step1_cc = {"note": f"Step 1 cross-check unavailable: {e}"}

    sens = sensitivity_check(sens_markets, tips, universe, trade_results, closing, side_res)
    print("[sensitivity]", {k: v for k, v in sens.items() if k in ("available", "diff_sec", "note")}, flush=True)

    uni_sum = universe_summary(universe)
    fills_overview = {
        "block_trades_dropped": trades_meta["block_trades_dropped"],
        "pagination_capped_tickers": trades_meta["pagination_capped_tickers"],
        "pagination_capped_examples": trades_meta["pagination_capped_examples"],
        "trade_fetch_error_tickers": trades_meta["trade_fetch_error_tickers"],
        "trade_fetch_error_examples": trades_meta["trade_fetch_error_examples"],
    }
    tests_out = {}
    for side in ("YES", "NO"):
        sr = side_res[side]
        tests_out[side] = {
            "harsh_fills": sr["harsh_fills"],
            "generous_fills": sr["generous_fills"],
            "harsh": sr["harsh"],
            "generous": sr["generous"],
            "splits_harsh_psg": sr["splits_harsh_psg"],
            "splits_harsh_strike": sr["splits_harsh_strike"],
            "decision": sr["decision"],
            "decision_reason": sr["decision_reason"],
        }

    out_doc = {
        "meta": {
            "study": "C2 Step 2 — Frozen Single-Market Resting Limit Order Test (Regular NBA Props, Nov 4–Dec 26, 2026)",
            "script": "c2_step2_resting_limit.py",
            "generated_utc": dt.datetime.now(UTC).isoformat(timespec="seconds"),
            "runtime_sec": round(time.time() - t_start, 1),
            "research_only": True,
            "date_range": [DATE_MIN, DATE_MAX],
            "series": REGULAR_SERIES,
            "contracts": CONTRACTS,
            "order_offset_sec_before_tip": 3600,
            "spread_filter_cents": [2, 10],
            "t60_quote_source": "1-min candle yes_bid.close / yes_ask.close, closest bar within +/-120s of T-60m (all dates)",
            "scheduled_start_source": "ESPN scoreboard (all dates)",
            "fill_source": "public trades API (/markets/trades and /historical/trades), strictly (T-60m, tip), block trades excluded",
            "trade_endpoint_cutoff_utc": trades_meta["trade_endpoint_cutoff_utc"],
            "primary_maker_fee_cents": PRIMARY_FEE_CENTS,
            "stress_fee_rate": FEE_STRESS_RATE,
            "cluster_se": "PSG level; cluster by game and by date separately; larger SE used for t",
        },
        "coverage": {
            "espn": espn_audit,
            "markets_pull": m_audit,
            "markets_regular_total": n_markets_total,
            "tips": tips_audit,
            "scan_t60": scan_audit,
            "universe_build": ubuild,
            "trades_fetch": trades_meta,
            "closing_quotes": closing_meta,
            "step1_cross_check": step1_cc,
        },
        "universe": uni_sum,
        "fills": fills_overview,
        "tests": tests_out,
        "sensitivity_26DEC16LALMIN": sens,
    }

    # write JSON first (freebuff_runs + claude_architect copies)
    json_path = safe_write_path(FR / f"{OUT_BASE}.json")
    json_path.write_text(json.dumps(out_doc, indent=2))
    arch_json = safe_write_path(ARCH / f"{OUT_BASE}.json")
    arch_json.write_text(json.dumps(out_doc, indent=2))
    arch_py = safe_write_path(ARCH / f"{OUT_BASE}.py")
    if Path(__file__).resolve() != Path(arch_py).resolve():
        arch_py.write_bytes(Path(__file__).read_bytes())

    # append ledger entry (one logical entry with two tests)
    led = append_ledger_entry(out_doc, universe, trade_results)
    out_doc["ledger"] = led
    json_path.write_text(json.dumps(out_doc, indent=2))
    arch_json.write_text(json.dumps(out_doc, indent=2))

    out_doc["meta"]["json_path"] = str(json_path)
    out_doc["meta"]["md_path"] = str(FR / f"{OUT_BASE}.md")
    out_doc["meta"]["runtime_sec"] = round(time.time() - t_start, 1)

    # remove intermediate trade cache after successful completion (disk hygiene)
    try:
        if CACHE_PATH.exists():
            CACHE_PATH.unlink()
        for tmp in (FR / "_c2_step2_trades_cache.jsonl.tmp",):
            if tmp.exists():
                tmp.unlink()
    except Exception as e:
        print("[cleanup] cache unlink failed:", e, flush=True)

    # markdown is written LAST so the done_file only fires after full completion
    md_path = safe_write_path(FR / f"{OUT_BASE}.md")
    write_markdown(out_doc, md_path)
    arch_md = safe_write_path(ARCH / f"{OUT_BASE}.md")
    arch_md.write_text(md_path.read_text())

    print(f"[done] wrote {json_path}, {arch_json}, {arch_py}, {md_path}, {arch_md} "
          f"runtime={round(time.time()-t_start,1)}s", flush=True)
    print(json.dumps({
        "decisions": {s: tests_out[s]["decision"] for s in ("YES", "NO")},
        "harsh_fills": {s: tests_out[s]["harsh_fills"] for s in ("YES", "NO")},
        "harsh_psg_mean": {s: tests_out[s]["harsh"]["psg"]["mean_cents"] for s in ("YES", "NO")},
        "harsh_psg_t": {s: tests_out[s]["harsh"]["psg"]["t_stat"] for s in ("YES", "NO")},
        "generous_psg_mean": {s: tests_out[s]["generous"]["psg"]["mean_cents"] for s in ("YES", "NO")},
        "ledger_appended": led.get("appended"),
    }, indent=1), flush=True)


if __name__ == "__main__":
    main()
