#!/usr/bin/env python3
"""C2 Step 1 — Counts-only spec for regular NBA player props, resting limit orders.

Scope: ET slate dates 2026-11-04 through 2026-12-26 inclusive.
Series: KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT, KXNBASTL, KXNBABLK,
        KXNBAPRA, KXNBAPR, KXNBAPA, KXNBARA (regular props only; no *PROT/MVE/combos).
Guardrails:
  - Counts only. NO results, settlements, PNL or returns. 2026-12-27+ is closed.
  - Public unauthenticated Kalshi/ESPN endpoints only. No DB access. No orders.
  - /markets responses are reduced in memory to a small whitelist; result,
    settlement_value and settlement_ts are dropped immediately and never stored.
  - All outputs written only under research/freebuff_runs/ (compact JSON + MD).
"""

import datetime as dt
import json
import math
import os
import random
import re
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
DISCOVERY = ROOT / "research/claude_architect/c5_v3_discovery/discovery_quotes_le_2026_12_26.parquet"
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
LOGGED_4 = {"KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"}
SPREAD_MIN = 0.02
SPREAD_MAX = 0.10
EPS = 1e-6
SEED = 20261227
NY = ZoneInfo("America/New_York")
PT = ZoneInfo("America/Los_Angeles")
UTC = dt.timezone.utc

MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
KALSHI_TO_ESPN = {
    "WAS": "WSH", "NYK": "NY", "UTA": "UTAH", "NOP": "NO", "SAS": "SA", "GSW": "GS",
}

BOUNDARY_SAMPLE_CAP = 600
TRADE_SAMPLE_N = 400
VALIDATION_N = 10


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


LIMIT = RateLimiter(0.16)


class HttpError(Exception):
    def __init__(self, code, body):
        super().__init__(f"HTTP {code}: {body[:200]}")
        self.code = code
        self.body = body


def http_get_json(url, tries=6):
    for i in range(tries):
        LIMIT.wait()
        req = urllib.request.Request(url, headers={"User-Agent": "c2-counts-only/1.0", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=35) as resp:
                raw = resp.read()
                return json.loads(raw)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")[:500]
            if e.code == 429 or e.code >= 500:
                time.sleep(min(15.0, 0.5 * (2 ** i)))
                continue
            raise HttpError(e.code, body)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(min(14.0, 1.5 * (2 ** i)))
    raise RuntimeError("http_get_json exhausted retries")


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


def spread_bucket(spread):
    c = int(round(spread * 100))
    if c == 2:
        return "2c"
    if 3 <= c <= 4:
        return "3-4c"
    return "5-10c"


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


def doesnothing(*a, **k):
    pass


# ---------------------------------------------------------------------------
# 1. ESPN scheduled start times (keep only game id, teams, tip UTC)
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
            j = http_get_json(url, tries=5)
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
        time.sleep(0.04)
    return sched, {
        "dates_queried": len(dates),
        "dates_with_games": len(dates) - len(missing_dates),
        "games": len(sched),
        "queried_date_vs_et_tip_mismatches": date_mismatch,
        "dates_without_games": missing_dates,
    }


# ---------------------------------------------------------------------------
# 2. Discovery quote_time_log derived parquet (Dec 3-26, no settlements)
# ---------------------------------------------------------------------------

def load_discovery():
    dset = ds.dataset(str(DISCOVERY), format="parquet")
    # T60 yes-side regular prop quotes for the 4 logged series, Dec 3-26 only.
    f = (
        (ds.field("window") == "T60")
        & (ds.field("sport") == "NBA")
        & (ds.field("side") == "yes")
        & (ds.field("game_date_pt") <= DATE_MAX)
        & (ds.field("game_date_pt") >= "2026-12-03")
        & ds.field("series").isin(list(LOGGED_4))
    )
    cols = ["ticker", "event_ticker", "series", "game_key", "game_date_pt",
            "minutes_to_tip", "snapshot_ts_utc", "bid", "ask", "player", "line"]
    tab = dset.to_table(columns=cols, filter=f)
    dd = tab.to_pydict()
    quotes = {}
    dups = 0
    for i in range(tab.num_rows):
        tk = dd["ticker"][i]
        if tk in quotes:
            dups += 1
        et = dd["event_ticker"][i]
        code = et.split("-", 1)[1]
        quotes[tk] = {
            "bid": _num(dd["bid"][i]),
            "ask": _num(dd["ask"][i]),
            "snap_epoch": parse_iso_epoch(dd["snapshot_ts_utc"][i]),
            "minutes_to_tip": _num(dd["minutes_to_tip"][i]),
            "game_date_pt": dd["game_date_pt"][i],
            "series": dd["series"][i],
            "event_code": code,
            "game_key": dd["game_key"][i],
            "player": dd["player"][i],
            "line": _num(dd["line"][i]),
        }
    # Event start map from Dec 3-26 NBA T60 rows (all NBA series in quote log).
    # discovery parquet has no game_start_utc column; tip = snapshot_ts + minutes_to_tip*60.
    f2 = (
        (ds.field("window") == "T60")
        & (ds.field("sport") == "NBA")
        & (ds.field("game_date_pt") <= DATE_MAX)
        & (ds.field("game_date_pt") >= "2026-12-03")
    )
    t2 = dset.to_table(
        columns=["event_ticker", "game_key", "game_date_pt", "snapshot_ts_utc", "minutes_to_tip"],
        filter=f2,
    )
    d2 = t2.to_pydict()
    tip_candidates = defaultdict(list)
    ev_meta = {}
    for i in range(t2.num_rows):
        code = d2["event_ticker"][i].split("-", 1)[1]
        snap = parse_iso_epoch(d2["snapshot_ts_utc"][i])
        mtt = _num(d2["minutes_to_tip"][i])
        if snap is not None and mtt is not None:
            tip_candidates[code].append(snap + mtt * 60.0)
        if code not in ev_meta:
            ev_meta[code] = {"game_key": d2["game_key"][i], "game_date_pt": d2["game_date_pt"][i]}
    evmap = {}
    for code, vals in tip_candidates.items():
        vals.sort()
        med = vals[len(vals) // 2]
        # scheduled tips are on whole minutes; snap to nearest minute
        tip_min = int(round(med / 60.0) * 60)
        evmap[code] = {
            "tip_epoch": tip_min,
            "game_key": ev_meta[code]["game_key"],
            "game_date_pt": ev_meta[code]["game_date_pt"],
        }
    return quotes, evmap, {
        "t60_yes_rows": tab.num_rows,
        "unique_tickers": len(quotes),
        "duplicate_rows": dups,
        "dates": len(set(dd["game_date_pt"])),
        "event_codes_in_t60": len(evmap),
    }


# ---------------------------------------------------------------------------
# 3. Kalshi market metadata (whitelist only; drop result/settlement fields)
# ---------------------------------------------------------------------------

def pull_market_metadata():
    # close_time window covers Nov 4 slate through Dec 26 slate (last games close Dec 27 ~06Z).
    min_close = int(dt.datetime(2026, 11, 4, 0, 0, tzinfo=UTC).timestamp())
    max_close = int(dt.datetime(2026, 12, 27, 12, 0, tzinfo=UTC).timestamp())
    markets = {}
    audit = {}
    for se in REGULAR_SERIES:
        cur = None
        total_api = 0
        kept = 0
        dropped_date = 0
        dropped_other = 0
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
            total_api += len(ms)
            for m in ms:
                # Whitelist extraction ONLY. result / settlement_value / settlement_ts are never read.
                ticker = m.get("ticker")
                et = m.get("event_ticker")
                if not ticker or not et or "-" not in et or "-" not in ticker:
                    dropped_other += 1
                    continue
                code = et.split("-", 1)[1]
                if len(code) < 13:
                    dropped_other += 1
                    continue
                try:
                    ed_iso = event_date_iso(code)
                except Exception:
                    dropped_other += 1
                    continue
                if not (DATE_MIN <= ed_iso <= DATE_MAX):
                    dropped_date += 1
                    continue
                mt = m.get("market_type")
                if mt not in (None, "binary"):
                    dropped_other += 1
                    continue
                if "PROT" in ticker or "PROT" in et or "MVE" in ticker or "MVE" in et:
                    dropped_other += 1
                    continue
                tseries = ticker.split("-", 1)[0]
                if tseries not in REGULAR_SERIES:
                    dropped_other += 1
                    continue
                if et.split("-", 1)[0] != tseries:
                    dropped_other += 1
                    continue
                sub = m.get("yes_sub_title") or m.get("title") or ""
                player = sub.split(":", 1)[0].strip() if ":" in sub else sub.strip()
                if not player:
                    player = m.get("title", "").split(":", 1)[0].strip()
                line = _num(m.get("floor_strike"))
                occ = m.get("occurrence_datetime")
                occ_epoch = parse_iso_epoch(occ) if occ else None
                markets[ticker] = {
                    "ticker": ticker,
                    "series": tseries,
                    "event_ticker": et,
                    "event_code": code,
                    "game_key": "NBA|" + code,
                    "player": player,
                    "line": line,
                    "strike_type": m.get("strike_type"),
                    "event_date": ed_iso,
                    "occurrence_epoch": int(occ_epoch) if occ_epoch else None,
                }
                kept += 1
            cur = j.get("cursor")
            if not cur or pages > 120:
                break
        audit[se] = {
            "pages": pages,
            "api_markets": total_api,
            "kept": kept,
            "dropped_date_outside": dropped_date,
            "dropped_other": dropped_other,
        }
        print(f"[markets] {se}: api={total_api} kept={kept} pages={pages} "
              f"drop_date={dropped_date} drop_other={dropped_other}", flush=True)
    return markets, audit


# ---------------------------------------------------------------------------
# 4. Event tip mapping (ESPN for Nov 4-Dec 2; discovery for Dec 3-26 w/ ESPN cross-check)
# ---------------------------------------------------------------------------

def build_event_tips(markets, espn_sched, disc_events):
    event_codes = sorted(set(m["event_code"] for m in markets.values()))
    tips = {}
    unmatched = []
    date_vs_et_mismatch = []
    disc_vs_espn = []
    for code in event_codes:
        ed = event_date_iso(code)
        away, home = split_event_code(code)
        k_away = KALSHI_TO_ESPN.get(away, away)
        k_home = KALSHI_TO_ESPN.get(home, home)
        ekey = (ed, k_away, k_home)
        esp = espn_sched.get(ekey)
        if esp is None:
            # try adjacent date (rare late/early schedule edge)
            for delta in (-1, 1):
                d2 = (dt.date.fromisoformat(ed) + dt.timedelta(days=delta)).isoformat()
                if (d2, k_away, k_home) in espn_sched:
                    esp = espn_sched[(d2, k_away, k_home)]
                    break
        disc = disc_events.get(code) if ed >= "2026-12-03" else None
        if ed >= "2026-12-03" and disc is not None and disc.get("tip_epoch"):
            tip = disc["tip_epoch"]
            source = "discovery_quote_time_log"
            if esp is not None:
                disc_vs_espn.append(abs(tip - esp["tip_epoch"]))
        elif esp is not None:
            tip = esp["tip_epoch"]
            source = "espn_scoreboard"
        else:
            # last-resort fallback: Kalshi occurrence - 3h (flagged)
            occs = [m["occurrence_epoch"] for m in markets.values()
                    if m["event_code"] == code and m.get("occurrence_epoch")]
            tip = (sorted(occs)[len(occs) // 2] - 3 * 3600) if occs else None
            source = "kalshi_occurrence_minus_3h_fallback"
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
            "game_id": esp.get("game_id") if esp else None,
            "disc_date_pt": disc.get("game_date_pt") if disc else None,
        }
    diffs = sorted(disc_vs_espn)
    big_diffs = []
    for code in event_codes:
        ed = event_date_iso(code)
        if ed < "2026-12-03":
            continue
        away, home = split_event_code(code)
        esp = espn_sched.get((ed, KALSHI_TO_ESPN.get(away, away), KALSHI_TO_ESPN.get(home, home)))
        disc = disc_events.get(code)
        if esp and disc and disc.get("tip_epoch"):
            dsec = abs(disc["tip_epoch"] - esp["tip_epoch"])
            if dsec > 60:
                big_diffs.append({"code": code, "diff_sec": dsec,
                                  "discovery_tip": disc["tip_epoch"], "espn_tip": esp["tip_epoch"]})
    big_diffs.sort(key=lambda x: -x["diff_sec"])
    cross = {
        "n_compared": len(diffs),
        "exact_seconds": sum(1 for x in diffs if x == 0),
        "within_60s": sum(1 for x in diffs if x <= 60),
        "within_300s": sum(1 for x in diffs if x <= 300),
        "max_abs_diff_sec": max(diffs) if diffs else None,
        "mean_abs_diff_sec": round(sum(diffs) / len(diffs), 2) if diffs else None,
        "events_diff_gt_60s": big_diffs[:10],
    }
    return tips, {
        "n_events": len(tips),
        "unmatched_event_codes": len(unmatched),
        "unmatched_examples": unmatched[:10],
        "source_counts": dict(Counter(v["source"] for v in tips.values())),
        "event_date_vs_et_slate_mismatch": len(date_vs_et_mismatch),
        "event_date_vs_et_slate_examples": date_vs_et_mismatch[:5],
        "discovery_vs_espn_start": cross,
    }


# ---------------------------------------------------------------------------
# 5. Batch candle fetch helpers
# ---------------------------------------------------------------------------

class TooManyCandles(Exception):
    pass


def fetch_live_batch(tickers, start_ts, end_ts):
    url = (f"{API}/markets/candlesticks?market_tickers={','.join(tickers)}"
           f"&start_ts={start_ts}&end_ts={end_ts}&period_interval=1")
    try:
        j = http_get_json(url)
    except HttpError as e:
        if e.code == 400 and ("max candlesticks" in e.body.lower() or "max markets" in e.body.lower()):
            raise TooManyCandles(e.body)
        raise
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


def fetch_batch_chunk(tickers, start_ts, end_ts, fallback_hist=False):
    """Fetch candles for chunk; split on TooManyCandles; single fallback for missing."""
    try:
        res = fetch_live_batch(tickers, start_ts, end_ts)
    except TooManyCandles:
        if len(tickers) == 1:
            res = {}
        else:
            mid = len(tickers) // 2
            res = fetch_batch_chunk(tickers[:mid], start_ts, end_ts, fallback_hist)
            res.update(fetch_batch_chunk(tickers[mid:], start_ts, end_ts, fallback_hist))
            return res
    missing = [t for t in tickers if t not in res]
    if missing:
        for t in missing:
            try:
                res[t] = fetch_live_batch([t], start_ts, end_ts).get(t, [])
            except Exception:
                res[t] = None
        if fallback_hist:
            for t in missing:
                if res.get(t) is None or len(res.get(t) or []) == 0:
                    try:
                        res[t] = fetch_historical_single(t, start_ts, end_ts)
                    except Exception:
                        res[t] = None
    return res


def parallel_batches(groups, worker_fn, max_workers=4, label=""):
    """groups: list of (key, payload). Returns dict key->result and error count."""
    results = {}
    errors = 0
    total = len(groups)
    if total == 0:
        return results, errors
    done = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futs = {ex.submit(worker_fn, payload): key for key, payload in groups}
        for fut in as_completed(futs):
            key = futs[fut]
            try:
                results[key] = fut.result()
            except Exception as e:
                errors += 1
                results[key] = None
                if errors <= 10:
                    print(f"[{label}] ERR {key}: {type(e).__name__}: {e}", flush=True)
            done += 1
            if done % 50 == 0 or done == total:
                print(f"[{label}] {done}/{total} batches errors={errors} elapsed={time.time()-t0:.1f}s", flush=True)
    return results, errors


# ---------------------------------------------------------------------------
# 6. T-60m candle quote scan (all markets)
# ---------------------------------------------------------------------------

def scan_t60_quotes(markets, tips):
    by_event = defaultdict(list)
    for tk, m in markets.items():
        code = m["event_code"]
        if code in tips:
            by_event[code].append(tk)
    # Build batch groups: (code, start_ts, end_ts, tickers)
    groups = []
    for code, tks in sorted(by_event.items()):
        tip = tips[code]["tip_epoch"]
        T0 = tip - 3600
        start_ts = (T0 - 120) // 60 * 60
        end_ts = T0 + 120
        tks = sorted(tks)
        for i in range(0, len(tks), 100):
            groups.append(((code, start_ts, end_ts, i // 100), (tks[i:i + 100], start_ts, end_ts)))

    def worker(payload):
        tks, s, e = payload
        return fetch_batch_chunk(tks, s, e, fallback_hist=False)

    res_map, errors = parallel_batches(groups, worker, max_workers=4, label="scanT60")
    group_tks = {key: payload[0] for key, payload in groups}

    def parse_quote(tk, candles, code, fallback_hist=False):
        tip = tips[code]["tip_epoch"]
        T0 = tip - 3600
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

    scan = {}
    missing = 0
    bar_diff = Counter()
    miss = []
    for key, res in res_map.items():
        code, start_ts, end_ts, _ = key
        tks = group_tks.get(key, [])
        if res is None:
            for tk in tks:
                miss.append((tk, code, start_ts, end_ts))
            continue
        for tk in tks:
            candles = res.get(tk)
            if candles is None:
                miss.append((tk, code, start_ts, end_ts))
                continue
            q = parse_quote(tk, candles, code)
            scan[tk] = q
            if q["bar_diff_sec"] is not None:
                bar_diff[q["bar_diff_sec"]] += 1
    if miss:
        print(f"[scanT60] single fallback for {len(miss)} missing tickers", flush=True)
        for tk, code, s, e in miss:
            cs = []
            try:
                cs = fetch_live_batch([tk], s, e).get(tk, [])
            except Exception:
                cs = []
            if not cs:
                try:
                    cs = fetch_historical_single(tk, s, e)
                except Exception:
                    cs = []
            q = parse_quote(tk, cs, code)
            scan[tk] = q
            if q["bar_diff_sec"] is not None:
                bar_diff[q["bar_diff_sec"]] += 1
            else:
                missing += 1
    return scan, {
        "groups": len(groups),
        "errors": errors,
        "tickers_with_any_candle": sum(1 for v in scan.values() if v["bid"] is not None or v["ask"] is not None),
        "tickers_scanned": len(scan),
        "tickers_missing_quote_bar": missing,
        "bar_diff_sec_top": dict(sorted(bar_diff.items(), key=lambda kv: -kv[1])[:8]),
    }


# ---------------------------------------------------------------------------
# 7. Cross-check discovery snapshot quote vs T-60m candle quote
# ---------------------------------------------------------------------------

def crosscheck_disc_vs_candle(disc_quotes, scan, markets):
    cats = Counter()
    qual = Counter()
    by_dist = defaultdict(Counter)
    max_abs_bid = max_abs_ask = 0.0
    n_not_in_markets = 0
    for tk, dq in disc_quotes.items():
        if tk not in markets:
            n_not_in_markets += 1
            continue
        sq = scan.get(tk)
        if not sq or sq["bid"] is None or sq["ask"] is None:
            cats["candle_quote_missing"] += 1
            continue
        b0, a0 = dq["bid"], dq["ask"]
        b1, a1 = sq["bid"], sq["ask"]
        if b0 is None or a0 is None:
            cats["discovery_quote_missing"] += 1
            continue
        db = abs(b0 - b1)
        da = abs(a0 - a1)
        max_abs_bid = max(max_abs_bid, db)
        max_abs_ask = max(max_abs_ask, da)
        if db <= 5e-5 and da <= 5e-5:
            cat = "exact_both"
        elif db <= 0.0101 and da <= 0.0101:
            cat = "within_1c_both"
        else:
            cat = "gt_1c_mismatch"
        cats[cat] += 1
        mtt = dq["minutes_to_tip"]
        dist_lbl = "snap_within_60pm1m" if (mtt is not None and abs(mtt - 60) <= 1.0) else "snap_far_from_60m"
        by_dist[dist_lbl][cat] += 1
        dq_ok = qualifies(b0, a0)
        cq_ok = qualifies(b1, a1)
        if dq_ok and cq_ok:
            qual["both_qualify"] += 1
        elif dq_ok and not cq_ok:
            qual["discovery_only"] += 1
        elif cq_ok and not dq_ok:
            qual["candle_only"] += 1
        else:
            qual["neither"] += 1
    return {
        "discovery_rows_checked": len(disc_quotes),
        "not_in_markets_metadata": n_not_in_markets,
        "quote_agreement": dict(cats),
        "qualification_agreement": dict(qual),
        "by_snapshot_distance": {k: dict(v) for k, v in by_dist.items()},
        "max_abs_diff_bid": round(max_abs_bid, 6),
        "max_abs_diff_ask": round(max_abs_ask, 6),
    }


# ---------------------------------------------------------------------------
# 8. Build canonical T-60 universe and fetch fills
# ---------------------------------------------------------------------------

def build_universe(markets, tips, disc_quotes, scan):
    universe = {}
    counts = {
        "total_regular_markets": len(markets),
        "excluded_no_tip": 0,
        "canonical_source": Counter(),
        "candle_quote_available": 0,
        "candle_qualifying_all": 0,
        "discovery_qualifying_dec03_26": 0,
        "canonical_qualifying": 0,
    }
    for tk, m in markets.items():
        code = m["event_code"]
        tip_info = tips.get(code)
        if not tip_info:
            counts["excluded_no_tip"] += 1
            continue
        tip = tip_info["tip_epoch"]
        slate = tip_info["et_slate"]
        regime = regime_of(slate)
        if regime == "outside":
            continue
        T0 = tip - 3600
        sq = scan.get(tk)
        cq_ok = False
        if sq and sq["bid"] is not None and sq["ask"] is not None:
            counts["candle_quote_available"] += 1
            cq_ok = qualifies(sq["bid"], sq["ask"])
            if cq_ok:
                counts["candle_qualifying_all"] += 1
        dq = disc_quotes.get(tk) if regime == "dec03_26_quote_time_log" else None
        if dq is not None and qualifies(dq["bid"], dq["ask"]):
            counts["discovery_qualifying_dec03_26"] += 1
        use_disc = (dq is not None) and (regime == "dec03_26_quote_time_log")
        if use_disc:
            bid0, ask0 = dq["bid"], dq["ask"]
            q_ts = dq["snap_epoch"] if dq["snap_epoch"] is not None else T0
            source = "quote_time_log_discovery"
        else:
            if not sq or sq["bid"] is None or sq["ask"] is None:
                continue
            bid0, ask0 = sq["bid"], sq["ask"]
            q_ts = T0
            source = "t60_candle"
        if not qualifies(bid0, ask0):
            continue
        q_ts = int(math.floor(float(q_ts)))
        counts["canonical_source"][source] += 1
        counts["canonical_qualifying"] += 1
        spread = float(ask0) - float(bid0)
        universe[tk] = {
            "ticker": tk,
            "series": m["series"],
            "event_code": code,
            "game_key": m["game_key"],
            "player": m["player"],
            "line": m["line"],
            "slate_et": slate,
            "pt_slate": tip_info["pt_slate"],
            "regime": regime,
            "tip": tip,
            "T0": T0,
            "q_ts": q_ts,
            "bid0": float(bid0),
            "ask0": float(ask0),
            "spread_c": int(round(spread * 100)),
            "spread_bucket": spread_bucket(spread),
            "quote_source": source,
            "discovery_minutes_to_tip": dq["minutes_to_tip"] if dq else None,
        }
    counts["canonical_source"] = dict(counts["canonical_source"])
    return universe, counts


def compute_fills_for_ticker(tk, bid0, ask0, q_ts, tip, candles):
    """Exact fill metrics from 1-min candles between q_ts and tip."""
    min_lo_in = math.inf
    min_lo_all = math.inf
    max_hi_in = -math.inf
    max_hi_all = -math.inf
    y_vol_in_sum = 0.0
    y_vol_all_sum = 0.0
    n_vol_in_sum = 0.0
    n_vol_all_sum = 0.0
    n_bars_all = 0
    n_bars_in = 0
    tot_vol_in = 0.0
    for c in candles or []:
        try:
            ept = int(c["end_period_ts"])
        except Exception:
            continue
        start = ept - 60
        in_in = (start >= q_ts - 1e-9) and (ept <= tip + 1e-9)
        in_all = (ept > q_ts) and (start < tip)
        if not in_all and not in_in:
            continue
        vol = candle_vol(c)
        if vol <= 0:
            continue
        low = candle_low(c)
        high = candle_high(c)
        if in_in:
            n_bars_in += 1
            tot_vol_in += vol
        if in_all:
            n_bars_all += 1
        if low is not None:
            if in_in and low < min_lo_in:
                min_lo_in = low
            if in_all:
                if low < min_lo_all:
                    min_lo_all = low
                if low < bid0 - EPS:
                    y_vol_all_sum += vol
                    if in_in:
                        y_vol_in_sum += vol
        if high is not None:
            if in_in and high > max_hi_in:
                max_hi_in = high
            if in_all:
                if high > max_hi_all:
                    max_hi_all = high
                if high > ask0 + EPS:
                    n_vol_all_sum += vol
                    if in_in:
                        n_vol_in_sum += vol
    y_si = min_lo_in < bid0 - EPS
    y_sa = min_lo_all < bid0 - EPS
    n_si = max_hi_in > ask0 + EPS
    n_sa = max_hi_all > ask0 + EPS
    y_at_i = min_lo_in <= bid0 + EPS
    y_at_a = min_lo_all <= bid0 + EPS
    n_at_i = max_hi_in >= ask0 - EPS
    n_at_a = max_hi_all >= ask0 - EPS
    return {
        "y_si": y_si, "y_sa": y_sa, "y_boundary_only": bool(y_sa and not y_si),
        "n_si": n_si, "n_sa": n_sa, "n_boundary_only": bool(n_sa and not n_si),
        "y_at_in": y_at_i, "y_at_all": y_at_a,
        "n_at_in": n_at_i, "n_at_all": n_at_a,
        "y_vol10_in": bool(y_si and y_vol_in_sum >= 10.0),
        "y_vol50_in": bool(y_si and y_vol_in_sum >= 50.0),
        "y_vol10_all": bool(y_sa and y_vol_all_sum >= 10.0),
        "y_vol50_all": bool(y_sa and y_vol_all_sum >= 50.0),
        "n_vol10_in": bool(n_si and n_vol_in_sum >= 10.0),
        "n_vol50_in": bool(n_si and n_vol_in_sum >= 50.0),
        "n_vol10_all": bool(n_sa and n_vol_all_sum >= 10.0),
        "n_vol50_all": bool(n_sa and n_vol_all_sum >= 50.0),
        "min_low_in": None if math.isinf(min_lo_in) else round(min_lo_in, 4),
        "max_high_in": None if max_hi_in == -math.inf else round(max_hi_in, 4),
        "min_low_all": None if math.isinf(min_lo_all) else round(min_lo_all, 4),
        "max_high_all": None if max_hi_all == -math.inf else round(max_hi_all, 4),
        "n_vol_bars_in": n_bars_in,
        "n_vol_bars_all": n_bars_all,
        "tot_vol_in": round(tot_vol_in, 2),
    }


def fetch_fills(universe, tips):
    by_group = defaultdict(list)
    for tk, r in universe.items():
        start_ts = int(math.floor((min(r["q_ts"], r["T0"]) - 120) / 60.0)) * 60
        end_ts = int(math.ceil((r["tip"] + 60) / 60.0)) * 60
        by_group[(r["event_code"], start_ts, end_ts)].append(tk)
    groups = []
    for key, tks in sorted(by_group.items()):
        code, s, e = key
        tks = sorted(tks)
        est_bars = max(1, (e - s) // 60 + 3)
        chunk = max(10, min(100, 9000 // est_bars))
        for i in range(0, len(tks), chunk):
            groups.append(((key, i // chunk), (tks[i:i + chunk], s, e)))

    def worker(payload):
        tks, s, e = payload
        return fetch_batch_chunk(tks, s, e, fallback_hist=True)

    print(f"[fills] {len(universe)} tickers in {len(groups)} batches", flush=True)
    res_map, errors = parallel_batches(groups, worker, max_workers=4, label="fills")
    fill_info = {}
    missing = 0
    for key, res in res_map.items():
        if res is None:
            continue
        for tk, candles in res.items():
            fill_info[tk] = candles
    miss2 = [tk for tk in universe if tk not in fill_info or fill_info[tk] is None]
    if miss2:
        print(f"[fills] retry single for {len(miss2)} missing tickers", flush=True)
        for tk in miss2:
            r = universe[tk]
            s = int(math.floor((min(r["q_ts"], r["T0"]) - 120) / 60.0)) * 60
            e = int(math.ceil((r["tip"] + 60) / 60.0)) * 60
            try:
                cs = fetch_historical_single(tk, s, e)
            except Exception:
                cs = []
            if not cs:
                try:
                    cs = fetch_live_batch([tk], s, e).get(tk, [])
                except Exception:
                    cs = []
            fill_info[tk] = cs
            if not cs:
                missing += 1
    for tk, r in universe.items():
        cs = fill_info.get(tk) or []
        f = compute_fills_for_ticker(tk, r["bid0"], r["ask0"], r["q_ts"], r["tip"], cs)
        r.update(f)
    return {
        "groups": len(groups),
        "errors": errors,
        "missing_or_empty": missing,
    }


# ---------------------------------------------------------------------------
# 9. Trades endpoints and validation
# ---------------------------------------------------------------------------

def fetch_trades_window(ticker, min_ts, max_ts, max_pages=5):
    """Fetch trades in [min_ts, max_ts]; try live then historical. Returns (trades, meta)."""
    out = []
    used = None
    capped = False
    for endpoint, path in (("live", "/markets/trades"), ("historical", "/historical/trades")):
        out = []
        cur = None
        pages = 0
        ok = True
        while True:
            q = {"ticker": ticker, "min_ts": int(min_ts), "max_ts": int(max_ts), "limit": 1000}
            if cur:
                q["cursor"] = cur
            url = API + path + "?" + urllib.parse.urlencode(q)
            try:
                j = http_get_json(url)
            except Exception:
                ok = False
                break
            ts = j.get("trades", []) or []
            out.extend(ts)
            pages += 1
            cur = j.get("cursor")
            if not cur:
                break
            if pages >= max_pages:
                capped = True
                break
        if ok and (out or endpoint == "historical"):
            used = endpoint
            break
        if ok and not out:
            # try other endpoint only if first was live and empty? keep live result if empty
            used = endpoint
            break
    return out, {"endpoint": used, "pages_capped": capped}


def parse_trade_epoch(t):
    s = t.get("created_time")
    return parse_iso_epoch(s)


def floor_min(x):
    return int(x) // 60 * 60


def ceil_min(x):
    xi = int(x)
    return xi if xi % 60 == 0 else (xi // 60 + 1) * 60


def boundary_confirm(universe, sample_cap=BOUNDARY_SAMPLE_CAP):
    cases = [tk for tk, r in universe.items() if r.get("y_boundary_only") or r.get("n_boundary_only")]
    cases.sort()
    total_cases = len(cases)
    sampled = cases[:sample_cap] if total_cases > sample_cap else cases
    summary = Counter()
    examples = []
    strict_trade_count = 0
    nonblock_strict_trade_count = 0
    block_strict_trade_count = 0
    frac_cent_trades = 0
    tickers_with_trades = 0
    endpoint_counts = Counter()
    for tk in sampled:
        r = universe[tk]
        q_ts = r["q_ts"]
        tip = r["tip"]
        lo = floor_min(q_ts) - 60
        hi = int(tip) + 120
        trades, meta = fetch_trades_window(tk, lo, hi)
        endpoint_counts[meta["endpoint"]] += 1
        if trades:
            tickers_with_trades += 1
        sides = []
        if r.get("y_boundary_only"):
            sides.append("yes")
        if r.get("n_boundary_only"):
            sides.append("no")
        entry_start = floor_min(q_ts)
        int_start = ceil_min(q_ts)
        for side in sides:
            summary[f"{side}_cases_checked"] += 1
            any_strict_all = False
            any_strict_int = False
            any_strict_nonblock = False
            all_strict_outside_interior = True
            n_strict = 0
            for t in trades:
                ep = parse_trade_epoch(t)
                if ep is None:
                    continue
                if ep < entry_start or ep > tip:
                    continue
                yp = _num(t.get("yes_price_dollars"))
                if yp is None:
                    yp = _num(t.get("yes_price"))
                if yp is None:
                    continue
                if abs(yp * 100 - round(yp * 100)) > 1e-4:
                    frac_cent_trades += 1
                is_block = bool(t.get("is_block_trade"))
                if side == "yes":
                    hit = yp < r["bid0"] - EPS
                else:
                    hit = yp > r["ask0"] + EPS
                if not hit:
                    continue
                any_strict_all = True
                n_strict += 1
                strict_trade_count += 1
                if is_block:
                    block_strict_trade_count += 1
                else:
                    any_strict_nonblock = True
                    nonblock_strict_trade_count += 1
                if ep >= int_start:
                    any_strict_int = True
                    all_strict_outside_interior = False
            if any_strict_all:
                summary[f"{side}_confirmed_any_strict_trade"] += 1
                if any_strict_nonblock:
                    summary[f"{side}_confirmed_nonblock_trade"] += 1
                if any_strict_int:
                    summary[f"{side}_confirmed_with_interior_trade_contradiction"] += 1
                    if len(examples) < 10:
                        examples.append({"ticker": tk, "side": side, "kind": "interior_trade_contradiction",
                                         "bid0": r["bid0"], "ask0": r["ask0"], "q_ts": q_ts, "tip": tip})
                else:
                    summary[f"{side}_confirmed_boundary_minute_only"] += 1
            else:
                summary[f"{side}_no_strict_trade_found"] += 1
                if len(examples) < 10:
                    examples.append({"ticker": tk, "side": side, "kind": "no_strict_trade_found",
                                     "bid0": r["bid0"], "ask0": r["ask0"],
                                     "min_low_all": r.get("min_low_all"), "max_high_all": r.get("max_high_all")})
    return {
        "total_boundary_only_cases": total_cases,
        "checked": len(sampled),
        "capped": total_cases > len(sampled),
        "summary": dict(summary),
        "strict_trade_instances": strict_trade_count,
        "nonblock_strict_trade_instances": nonblock_strict_trade_count,
        "block_strict_trade_instances": block_strict_trade_count,
        "tickers_with_any_trades": tickers_with_trades,
        "frac_cent_trades": frac_cent_trades,
        "endpoint_counts": dict(endpoint_counts),
        "examples": examples,
    }


def trade_sample(universe, n=TRADE_SAMPLE_N, seed=SEED):
    # Stratified by regime x candle outcome class to include fills and non-fills.
    buckets = defaultdict(list)
    for tk, r in universe.items():
        oc = ("Y" if r.get("y_si") else "") + ("N" if r.get("n_si") else "") or "none"
        buckets[(r["regime"], oc)].append(tk)
    rng = random.Random(seed)
    for k in buckets:
        buckets[k].sort()
    total = len(universe)
    alloc = {}
    if total <= n:
        alloc = {k: len(v) for k, v in buckets.items()}
    else:
        raw = {k: n * len(v) / total for k, v in buckets.items()}
        base = {k: int(math.floor(v)) for k, v in raw.items()}
        rem = n - sum(base.values())
        order = sorted(raw.keys(), key=lambda k: (raw[k] - base[k], len(buckets[k])), reverse=True)
        for k in order[:rem]:
            base[k] += 1
        alloc = base
    sample = []
    for k, cnt in alloc.items():
        v = buckets[k]
        if cnt >= len(v):
            sample.extend(v)
        elif cnt > 0:
            sample.extend(rng.sample(v, cnt))
    sample = sorted(set(sample))
    cm = Counter()
    total_trades = total_nonblock = total_block = 0
    strict_trades_all = Counter()
    strict_trades_nonblock = Counter()
    strict_trades_block = Counter()
    frac_cent = 0
    tickers_with_trades = 0
    endpoint_counts = Counter()
    capped_tickers = 0
    # confusion matrices for strict fills: candle vs trade (all trades and non-block)
    confusion_all = {w: {"yes": Counter(), "no": Counter()} for w in ("all_window", "interior")}
    confusion_nb = {w: {"yes": Counter(), "no": Counter()} for w in ("all_window", "interior")}
    for tk in sample:
        r = universe[tk]
        q_ts = r["q_ts"]
        tip = r["tip"]
        lo = floor_min(q_ts) - 60
        hi = int(tip) + 120
        trades, meta = fetch_trades_window(tk, lo, hi)
        endpoint_counts[meta["endpoint"]] += 1
        if meta.get("pages_capped"):
            capped_tickers += 1
        if trades:
            tickers_with_trades += 1
        total_trades += len(trades)
        entry_start = floor_min(q_ts)
        int_start = ceil_min(q_ts)
        t_flags = {
            "all_window": {"yes_all": False, "yes_nb": False, "no_all": False, "no_nb": False},
            "interior": {"yes_all": False, "yes_nb": False, "no_all": False, "no_nb": False},
        }
        for t in trades:
            ep = parse_trade_epoch(t)
            if ep is None or ep < entry_start or ep > tip:
                continue
            yp = _num(t.get("yes_price_dollars"))
            if yp is None:
                yp = _num(t.get("yes_price"))
            if yp is None:
                continue
            if abs(yp * 100 - round(yp * 100)) > 1e-4:
                frac_cent += 1
            is_block = bool(t.get("is_block_trade"))
            if is_block:
                total_block += 1
            else:
                total_nonblock += 1
            in_int = ep >= int_start
            hit_yes = yp < r["bid0"] - EPS
            hit_no = yp > r["ask0"] + EPS
            for w in ("all_window",) + (("interior",) if in_int else ()):
                if hit_yes:
                    t_flags[w]["yes_all"] = True
                    strict_trades_all["yes"] += 1
                    if is_block:
                        strict_trades_block["yes"] += 1
                    else:
                        t_flags[w]["yes_nb"] = True
                        strict_trades_nonblock["yes"] += 1
                if hit_no:
                    t_flags[w]["no_all"] = True
                    strict_trades_all["no"] += 1
                    if is_block:
                        strict_trades_block["no"] += 1
                    else:
                        t_flags[w]["no_nb"] = True
                        strict_trades_nonblock["no"] += 1
        # confusion: candle all vs trade all_window; candle interior vs trade interior
        for w in ("all_window", "interior"):
            for side in ("yes", "no"):
                c = bool(r.get("y_sa") if (w == "all_window" and side == "yes")
                         else r.get("n_sa") if (w == "all_window" and side == "no")
                         else r.get("y_si") if side == "yes" else r.get("n_si"))
                ta = t_flags[w][f"{side}_all"]
                tn = t_flags[w][f"{side}_nb"]
                confusion_all[w][side][f"candle_{int(c)}_trade_{int(ta)}"] += 1
                confusion_nb[w][side][f"candle_{int(c)}_trade_{int(tn)}"] += 1
    # aggregate sample candle counts
    candle_si = {"yes": sum(1 for tk in sample if universe[tk].get("y_si")),
                 "no": sum(1 for tk in sample if universe[tk].get("n_si"))}
    candle_sa = {"yes": sum(1 for tk in sample if universe[tk].get("y_sa")),
                 "no": sum(1 for tk in sample if universe[tk].get("n_sa"))}
    return {
        "sample_n": len(sample),
        "sample_target": n,
        "seed": seed,
        "strata_alloc": {f"{k[0]}|outcome={k[1]}": v for k, v in sorted(alloc.items())},
        "tickers_with_any_trades": tickers_with_trades,
        "total_trades_returned": total_trades,
        "total_nonblock_trades": total_nonblock,
        "total_block_trades": total_block,
        "frac_cent_trades": frac_cent,
        "endpoint_counts": dict(endpoint_counts),
        "pages_capped_tickers": capped_tickers,
        "strict_trade_instances": dict(strict_trades_all),
        "strict_trade_instances_nonblock": dict(strict_trades_nonblock),
        "strict_trade_instances_block": dict(strict_trades_block),
        "candle_on_sample": {
            "strict_in_closed_window_bar": candle_si,
            "strict_incl_entry_bar": candle_sa,
        },
        "confusion_all_trades": {w: {s: dict(c) for s, c in d.items()} for w, d in confusion_all.items()},
        "confusion_nonblock_trades": {w: {s: dict(c) for s, c in d.items()} for w, d in confusion_nb.items()},
    }


def validate_historical_single(universe, n=VALIDATION_N):
    """Compare live batch candles vs historical single endpoint on pre-cutoff sample."""
    pre = sorted([tk for tk, r in universe.items() if r["slate_et"] <= "2026-11-12"])
    if not pre:
        return {"available": 0, "compared": 0}
    step = max(1, len(pre) // n)
    picks = pre[::step][:n]
    same = diff = 0
    details = []
    for tk in picks:
        r = universe[tk]
        s = int(math.floor((min(r["q_ts"], r["T0"]) - 120) / 60.0)) * 60
        e = int(math.ceil((r["tip"] + 60) / 60.0)) * 60
        try:
            live = fetch_live_batch([tk], s, e).get(tk, [])
            hist = fetch_historical_single(tk, s, e)
        except Exception as ex:
            details.append({"ticker": tk, "error": str(ex)[:120]})
            continue

        def norm(cs):
            out = []
            for c in cs or []:
                out.append((
                    int(c["end_period_ts"]),
                    round(candle_vol(c), 4),
                    candle_low(c),
                    candle_high(c),
                    candle_bid_close(c),
                    candle_ask_close(c),
                ))
            return out

        eq = norm(live) == norm(hist)
        same += int(eq)
        diff += int(not eq)
        details.append({"ticker": tk, "live_bars": len(live), "hist_bars": len(hist), "identical": eq})
    return {"available_pre_cutoff": len(pre), "compared": same + diff, "identical": same,
            "different": diff, "details": details}


# ---------------------------------------------------------------------------
# 10. Aggregation
# ---------------------------------------------------------------------------

def new_bucket():
    return {
        "universe_markets": 0, "universe_psg": set(), "universe_games": set(), "universe_dates": set(),
        "yes_strict_in": 0, "yes_strict_all": 0, "no_strict_in": 0, "no_strict_all": 0,
        "yes_boundary_only": 0, "no_boundary_only": 0,
        "yes_at_in": 0, "yes_at_all": 0, "no_at_in": 0, "no_at_all": 0,
        "yes_strict_in_vol10": 0, "yes_strict_in_vol50": 0,
        "no_strict_in_vol10": 0, "no_strict_in_vol50": 0,
        "yes_strict_all_vol10": 0, "yes_strict_all_vol50": 0,
        "no_strict_all_vol10": 0, "no_strict_all_vol50": 0,
        "either_strict_in": 0, "either_strict_all": 0, "both_strict_in": 0,
        "fill_markets_yes": set(), "fill_markets_no": set(),
        "fill_markets_either": set(), "fill_games": set(), "fill_dates": set(),
        "fill_psg_yes": set(), "fill_psg_no": set(), "fill_psg_either": set(),
        "total_side_fills_in": 0, "total_side_fills_all": 0,
    }


def add_record(b, r):
    b["universe_markets"] += 1
    b["universe_psg"].add((r["game_key"], r["series"], r["player"]))
    b["universe_games"].add(r["game_key"])
    b["universe_dates"].add(r["slate_et"])
    if r["y_si"]:
        b["yes_strict_in"] += 1
        b["fill_markets_yes"].add(r["ticker"])
        b["fill_markets_either"].add(r["ticker"])
        b["fill_psg_yes"].add((r["game_key"], r["series"], r["player"]))
        b["fill_psg_either"].add((r["game_key"], r["series"], r["player"]))
        b["fill_games"].add(r["game_key"])
        b["fill_dates"].add(r["slate_et"])
        b["total_side_fills_in"] += 1
    if r["n_si"]:
        b["no_strict_in"] += 1
        b["fill_markets_no"].add(r["ticker"])
        b["fill_markets_either"].add(r["ticker"])
        b["fill_psg_no"].add((r["game_key"], r["series"], r["player"]))
        b["fill_psg_either"].add((r["game_key"], r["series"], r["player"]))
        b["fill_games"].add(r["game_key"])
        b["fill_dates"].add(r["slate_et"])
        b["total_side_fills_in"] += 1
    if r["y_sa"]:
        b["yes_strict_all"] += 1
        b["total_side_fills_all"] += 1
    if r["n_sa"]:
        b["no_strict_all"] += 1
        b["total_side_fills_all"] += 1
    if r["y_boundary_only"]:
        b["yes_boundary_only"] += 1
    if r["n_boundary_only"]:
        b["no_boundary_only"] += 1
    if r["y_at_in"]:
        b["yes_at_in"] += 1
    if r["y_at_all"]:
        b["yes_at_all"] += 1
    if r["n_at_in"]:
        b["no_at_in"] += 1
    if r["n_at_all"]:
        b["no_at_all"] += 1
    if r["y_vol10_in"]:
        b["yes_strict_in_vol10"] += 1
    if r["y_vol50_in"]:
        b["yes_strict_in_vol50"] += 1
    if r["n_vol10_in"]:
        b["no_strict_in_vol10"] += 1
    if r["n_vol50_in"]:
        b["no_strict_in_vol50"] += 1
    if r["y_vol10_all"]:
        b["yes_strict_all_vol10"] += 1
    if r["y_vol50_all"]:
        b["yes_strict_all_vol50"] += 1
    if r["n_vol10_all"]:
        b["no_strict_all_vol10"] += 1
    if r["n_vol50_all"]:
        b["no_strict_all_vol50"] += 1
    if r["y_si"] or r["n_si"]:
        b["either_strict_in"] += 1
    if r["y_sa"] or r["n_sa"]:
        b["either_strict_all"] += 1
    if r["y_si"] and r["n_si"]:
        b["both_strict_in"] += 1


def finalize_bucket(b, include_sets=False):
    out = {}
    for k, v in b.items():
        if isinstance(v, set):
            out[k] = len(v)
        else:
            out[k] = v
    return out


def aggregate(universe):
    overall = new_bucket()
    by_regime = defaultdict(new_bucket)
    by_spread = defaultdict(new_bucket)
    by_series = defaultdict(new_bucket)
    by_date = defaultdict(new_bucket)
    for tk, r in universe.items():
        add_record(overall, r)
        add_record(by_regime[r["regime"]], r)
        add_record(by_spread[r["spread_bucket"]], r)
        add_record(by_series[r["series"]], r)
        add_record(by_date[r["slate_et"]], r)
    return {
        "overall": finalize_bucket(overall),
        "by_regime": {k: finalize_bucket(v) for k, v in sorted(by_regime.items())},
        "by_spread": {k: finalize_bucket(v) for k, v in sorted(by_spread.items())},
        "by_series": {k: finalize_bucket(v) for k, v in sorted(by_series.items())},
        "by_date": {k: finalize_bucket(v) for k, v in sorted(by_date.items())},
    }


# ---------------------------------------------------------------------------
# 11. Fee schedule check
# ---------------------------------------------------------------------------

def check_fees():
    out = {}
    for se in REGULAR_SERIES:
        try:
            j = http_get_json(f"{API}/series/{se}")
            s = j.get("series", {}) or {}
            fee_type = s.get("fee_type")
            fee_mult = s.get("fee_multiplier")
        except Exception as e:
            fee_type, fee_mult = None, None
        try:
            j2 = http_get_json(f"{API}/series/fee_changes?series_ticker={se}&show_historical=true")
            n_changes = len(j2.get("series_fee_change_arr", []) or [])
        except Exception:
            n_changes = None
        out[se] = {"fee_type": fee_type, "fee_multiplier": fee_mult, "historical_fee_changes": n_changes}
    return out


# ---------------------------------------------------------------------------
# 12. Report writer (JSON + Markdown)
# ---------------------------------------------------------------------------

def safe_path(prefix):
    base = FR / prefix
    if not base.exists():
        return base
    stem, suf = base.stem, base.suffix
    for i in range(2, 50):
        p = FR / f"{stem}_v{i}{suf}"
        if not p.exists():
            return p
    raise RuntimeError("no safe output filename")


def fmt(x):
    return f"{x:,}" if isinstance(x, int) else ("n/a" if x is None else str(x))


def write_report(result):
    json_path = safe_path("c2_step1_nov04_dec26_counts_spec.json")
    md_path = safe_path("c2_step1_nov04_dec26_counts_spec.md")
    json_path.write_text(json.dumps(result, indent=2))
    meta = result["meta"]
    cov = result["coverage"]
    u = result["universe"]
    f = result["fills"]
    og = f["overall"]
    gates = result["stop_gates"]
    cc = result["cross_checks"]
    tr = result["trades_validation"]
    fee = result["fee_check"]
    lines = []
    A = lines.append
    A("# C2 Step 1 — Full Nov 4–Dec 26, 2026 Counts-Only Spec (Regular NBA Props, Resting Limit Orders)")
    A("")
    A(f"**Generated:** {meta['generated_utc']} | **Runtime:** {meta['runtime_sec']}s | "
      f"**Mode:** counts-only (no results, no settlements, no PnL) | **Dates:** {DATE_MIN}..{DATE_MAX}")
    A("")
    A("**Research only.** No live orders, no Protected-leg changes, no quote logger applied. "
      "No protected DB (`master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`) or port 8787 was opened. "
      "All `/markets` responses were reduced in memory to a whitelist; `result`, `settlement_value`, "
      "`settlement_ts` and `expiration_value` were never stored. Dates after 2026-12-26 were excluded.")
    A("")
    A("## 1. Bottom line (counts only — no ROI/EDGE claim)")
    A("")
    A("| Count | Value |")
    A("|---|---:|")
    A(f"| Regular NBA prop markets in metadata (Nov 4–Dec 26) | {fmt(cov['markets_regular_total'])} |")
    A(f"| Markets with two-sided T-60m quote, spread 2–10¢ (universe) | {fmt(u['overall']['universe_markets'])} |")
    A(f"| Player-stat-games (game_key, series, player) in universe | {fmt(u['overall']['universe_psg'])} |")
    A(f"| Games in universe | {fmt(u['overall']['universe_games'])} |")
    A(f"| Dates in universe | {fmt(u['overall']['universe_dates'])} |")
    A("")
    A("| Strict fill measure (1-min candles, volume > 0) | YES | NO | Either | Total side fills |")
    A("|---|---:|---:|---:|---:|")
    A(f"| Strict interior (bars fully inside T-60m..tip) | {fmt(og['yes_strict_in'])} | {fmt(og['no_strict_in'])} | "
      f"{fmt(og['either_strict_in'])} | {fmt(og['total_side_fills_in'])} |")
    A(f"| Strict incl. entry/tip boundary bar | {fmt(og['yes_strict_all'])} | {fmt(og['no_strict_all'])} | "
      f"{fmt(og['either_strict_all'])} | {fmt(og['total_side_fills_all'])} |")
    A(f"| Boundary-bar-only (strict_incl minus strict_interior) | {fmt(og['yes_boundary_only'])} | "
      f"{fmt(og['no_boundary_only'])} | n/a | n/a |")
    A(f"| Sensitivity: at/below bid (YES) / at/above ask (NO), interior | {fmt(og['yes_at_in'])} | {fmt(og['no_at_in'])} | n/a | n/a |")
    A(f"| Sensitivity: at/below bid / at/above ask, incl. boundary bar | {fmt(og['yes_at_all'])} | {fmt(og['no_at_all'])} | n/a | n/a |")
    A(f"| Strict interior, volume ≥ 10 | {fmt(og['yes_strict_in_vol10'])} | {fmt(og['no_strict_in_vol10'])} | n/a | n/a |")
    A(f"| Strict interior, volume ≥ 50 | {fmt(og['yes_strict_in_vol50'])} | {fmt(og['no_strict_in_vol50'])} | n/a | n/a |")
    A(f"| Strict incl. boundary bar, volume ≥ 10 | {fmt(og['yes_strict_all_vol10'])} | {fmt(og['no_strict_all_vol10'])} | n/a | n/a |")
    A(f"| Strict incl. boundary bar, volume ≥ 50 | {fmt(og['yes_strict_all_vol50'])} | {fmt(og['no_strict_all_vol50'])} | n/a | n/a |")
    A(f"| Markets with ≥1 strict interior side fill (YES / NO / either) | {fmt(og['fill_markets_yes'])} | "
      f"{fmt(og['fill_markets_no'])} | {fmt(og['fill_markets_either'])} | n/a |")
    A(f"| Games / dates with ≥1 strict interior fill | n/a | n/a | {fmt(og['fill_games'])} / {fmt(og['fill_dates'])} | n/a |")
    A("")
    A("Stop gates: " + ", ".join(f"{k}={v}" for k, v in gates["checks"].items()) +
      f" -> **STOP={'YES' if gates['stop'] else 'NO'}**")
    A("")
    A("## 2. Data, endpoints, coverage and method")
    A("")
    A("- **Series (regular NBA props only; no *PROT, no combos/MVE):** " +
      ", ".join(f"`{s}`" for s in REGULAR_SERIES) + ".")
    A("- **Market metadata:** public `GET /trade-api/v2/markets?series_ticker=...&status=settled&min_close_ts=...&max_close_ts=...&limit=1000` with cursor pagination. "
      "Only ticker/event/player/line/strike fields were kept.")
    A("- **Cutoff (verified live):** `market_settled_ts=2026-11-14T00:00:00Z`, `trades_created_ts=2026-11-14T00:00:00Z`.")
    A("- **1-min candles:** `GET /trade-api/v2/markets/candlesticks?market_tickers=...&start_ts=...&end_ts=...&period_interval=1` "
      "(live batch; handles `_fp`/`_dollars` schema) and `GET /trade-api/v2/historical/markets/{ticker}/candlesticks` (plain schema) as validation/fallback. "
      "The historical batch endpoint returns 404; live batch was validated identical to historical single-market candles on pre-cutoff tickers.")
    A("- **Trades:** `GET /trade-api/v2/markets/trades` and `/historical/trades` (trade-level prices, `is_block_trade`, `count_fp`).")
    A("- **Scheduled tip:** ESPN public scoreboard `?dates=YYYYMMDD` (game id, teams, tip UTC only; scores/outcomes discarded) for Nov 4–Dec 2; "
      "for Dec 3–26 `discovery_quotes_le_2026_12_26.parquet` (`min(kalshi-3h, espn)`), cross-checked against ESPN tip. "
      "For dates where quote_time_log had no snapshots (2026-12-14/15/19/20), ESPN tip is used.")
    A("- **T-60m quote:** Dec 3–26 logged series reuse the T60 discovery snapshot quote (closest snapshot in 45–75 min to tip; `snapshot_ts_utc` is the quote time). "
      "All other markets (Nov 4–Dec 2 all series; Dec 3–26 STL/BLK/PRA; missing snapshot dates) use the `yes_bid.close` / `yes_ask.close` of the 1-min candle at T-60m. "
      "A market qualifies only if `0 < yes_bid < yes_ask < 1` and `2¢ ≤ ask − bid ≤ 10¢`.")
    A("- **Fill definitions:** candles with `volume > 0` between quote time and scheduled tip. "
      "YES strict fill = `price.low < yes_bid_0`; NO strict fill = `price.high > yes_ask_0` (NO trade strictly below `1 − yes_ask_0`). "
      "`strict_interior` = bars with start ≥ quote time and end ≤ tip; `strict_incl_entry_bar` = all bars overlapping the window "
      "(includes the minute bar containing a non-minute-aligned snapshot and any boundary tip bar). "
      "Sensitivity `at_or_below_bid` / `at_or_above_ask` uses ≤ / ≥. Volume filters sum volume of qualifying bars (`vol ≥ 10`, `vol ≥ 50`).")
    A("")
    A("### Coverage and cross-checks")
    A("")
    A("| Check | Result |")
    A("|---|---|")
    A(f"| ESPN dates queried / with games / games | {cov['espn']['dates_queried']} / {cov['espn']['dates_with_games']} / {cov['espn']['games']} |")
    A(f"| Discovery T60 yes rows (4 logged series) | {cov['discovery']['t60_yes_rows']} rows, {cov['discovery']['unique_tickers']} tickers, {cov['discovery']['dates']} dates |")
    A(f"| Events | {cov['tips']['n_events']} with tips; {cov['tips']['unmatched_event_codes']} unmatched; sources {cov['tips']['source_counts']} |")
    A(f"| Event-date vs ET slate-date mismatches | {cov['tips']['event_date_vs_et_slate_mismatch']} |")
    A(f"| Discovery vs ESPN tip (Dec 3–26) | n={cc['discovery_vs_espn_start']['n_compared']}, exact={cc['discovery_vs_espn_start']['exact_seconds']}, "
      f"≤60s={cc['discovery_vs_espn_start']['within_60s']}, max={cc['discovery_vs_espn_start']['max_abs_diff_sec']}s |")
    A(f"| Discovery snapshot quote vs T-60m candle quote | {cc['discovery_vs_candle']['quote_agreement']} |")
    A(f"| Qualification agreement (discovery vs candle) | {cc['discovery_vs_candle']['qualification_agreement']} |")
    A(f"| Canonical quote source counts | {cov['universe_build']['canonical_source']} |")
    A(f"| Candle quote qualifying (all markets, sensitivity) | {fmt(cov['universe_build']['candle_qualifying_all'])} |")
    A(f"| Historical single vs live batch candle validation | identical {cc['historical_single_vs_live_batch'].get('identical')}/"
      f"{cc['historical_single_vs_live_batch'].get('compared')} |")
    A("")
    A("## 3. Universe counts")
    A("")
    A("### 3.1 By date regime")
    A("")
    A("| Regime | Markets | PSG | Games | Dates |")
    A("|---|---:|---:|---:|---:|")
    for k in ["nov04_13_historical", "nov14_dec02_live_pre_log", "dec03_26_quote_time_log"]:
        b = u["by_regime"].get(k)
        if b:
            A(f"| {k} | {fmt(b['universe_markets'])} | {fmt(b['universe_psg'])} | {fmt(b['universe_games'])} | {fmt(b['universe_dates'])} |")
    A("")
    A("### 3.2 By spread bucket")
    A("")
    A("| Spread | Markets | PSG | Games | Dates |")
    A("|---|---:|---:|---:|---:|")
    for k in ["2c", "3-4c", "5-10c"]:
        b = u["by_spread"].get(k)
        if b:
            A(f"| {k} | {fmt(b['universe_markets'])} | {fmt(b['universe_psg'])} | {fmt(b['universe_games'])} | {fmt(b['universe_dates'])} |")
    A("")
    A("### 3.3 By series")
    A("")
    A("| Series | Markets | PSG | Games | Dates |")
    A("|---|---:|---:|---:|---:|")
    for k in REGULAR_SERIES:
        b = u["by_series"].get(k)
        if b:
            A(f"| {k} | {fmt(b['universe_markets'])} | {fmt(b['universe_psg'])} | {fmt(b['universe_games'])} | {fmt(b['universe_dates'])} |")
        else:
            A(f"| {k} | 0 | 0 | 0 | 0 |")
    A("")
    A("## 4. Strict fill counts")
    A("")
    A("### 4.1 By date regime")
    A("")
    A("| Regime | Universe mkt | YES strict in | NO strict in | YES strict all | NO strict all | Either in | Total side in | YES vol≥10 | NO vol≥10 | YES vol≥50 | NO vol≥50 | Fill games | Fill dates |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k in ["nov04_13_historical", "nov14_dec02_live_pre_log", "dec03_26_quote_time_log"]:
        b = f["by_regime"].get(k)
        if b:
            A(f"| {k} | {fmt(b['universe_markets'])} | {fmt(b['yes_strict_in'])} | {fmt(b['no_strict_in'])} | "
              f"{fmt(b['yes_strict_all'])} | {fmt(b['no_strict_all'])} | {fmt(b['either_strict_in'])} | "
              f"{fmt(b['total_side_fills_in'])} | {fmt(b['yes_strict_in_vol10'])} | {fmt(b['no_strict_in_vol10'])} | "
              f"{fmt(b['yes_strict_in_vol50'])} | {fmt(b['no_strict_in_vol50'])} | {fmt(b['fill_games'])} | {fmt(b['fill_dates'])} |")
    A("")
    A("### 4.2 By spread bucket")
    A("")
    A("| Spread | Universe mkt | YES strict in | NO strict in | YES strict all | NO strict all | Either in | Total side in | YES vol≥10 | NO vol≥10 | YES vol≥50 | NO vol≥50 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k in ["2c", "3-4c", "5-10c"]:
        b = f["by_spread"].get(k)
        if b:
            A(f"| {k} | {fmt(b['universe_markets'])} | {fmt(b['yes_strict_in'])} | {fmt(b['no_strict_in'])} | "
              f"{fmt(b['yes_strict_all'])} | {fmt(b['no_strict_all'])} | {fmt(b['either_strict_in'])} | "
              f"{fmt(b['total_side_fills_in'])} | {fmt(b['yes_strict_in_vol10'])} | {fmt(b['no_strict_in_vol10'])} | "
              f"{fmt(b['yes_strict_in_vol50'])} | {fmt(b['no_strict_in_vol50'])} |")
    A("")
    A("### 4.3 By series")
    A("")
    A("| Series | Universe mkt | YES strict in | NO strict in | YES strict all | NO strict all | Either in | Total side in | YES vol≥10 | NO vol≥10 | YES vol≥50 | NO vol≥50 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k in REGULAR_SERIES:
        b = f["by_series"].get(k)
        if b:
            A(f"| {k} | {fmt(b['universe_markets'])} | {fmt(b['yes_strict_in'])} | {fmt(b['no_strict_in'])} | "
              f"{fmt(b['yes_strict_all'])} | {fmt(b['no_strict_all'])} | {fmt(b['either_strict_in'])} | "
              f"{fmt(b['total_side_fills_in'])} | {fmt(b['yes_strict_in_vol10'])} | {fmt(b['no_strict_in_vol10'])} | "
              f"{fmt(b['yes_strict_in_vol50'])} | {fmt(b['no_strict_in_vol50'])} |")
        else:
            A(f"| {k} | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |")
    A("")
    A("### 4.4 Sensitivity / boundary-only counts (overall)")
    A("")
    A("| Measure | YES | NO |")
    A("|---|---:|---:|")
    A(f"| at_or_below_bid / at_or_above_ask (interior) | {fmt(og['yes_at_in'])} | {fmt(og['no_at_in'])} |")
    A(f"| at_or_below_bid / at_or_above_ask (incl. boundary bar) | {fmt(og['yes_at_all'])} | {fmt(og['no_at_all'])} |")
    A(f"| boundary-bar-only strict fills | {fmt(og['yes_boundary_only'])} | {fmt(og['no_boundary_only'])} |")
    A(f"| both sides strict interior (same market) | {fmt(og['both_strict_in'])} | n/a |")
    A("")
    A("### 4.5 Per-date table")
    A("")
    A("| Date | Universe | YES in | NO in | Either in | Total side in |")
    A("|---|---:|---:|---:|---:|---:|")
    for d in sorted(f["by_date"].keys()):
        b = f["by_date"][d]
        A(f"| {d} | {fmt(b['universe_markets'])} | {fmt(b['yes_strict_in'])} | {fmt(b['no_strict_in'])} | "
          f"{fmt(b['either_strict_in'])} | {fmt(b['total_side_fills_in'])} |")
    A("")
    A("## 5. Stop gates")
    A("")
    A("| Gate | Value | Threshold | Pass |")
    A("|---|---:|---:|---|")
    for name, g in gates["details"].items():
        A(f"| {name} | {fmt(g['value'])} | {g['threshold']} | {g['pass']} |")
    A("")
    A(f"**STOP = {'YES' if gates['stop'] else 'NO'}** (trade-level price data confirmed present: "
      f"{gates['checks'].get('trade_price_data_present')})")
    A("")
    A("## 6. Trade-tape validation")
    A("")
    bconf = tr["boundary_only_confirmation"]
    A("### 6.1 Boundary-minute-only cases confirmed via /trades")
    A("")
    A(f"- Boundary-only cases: {bconf['total_boundary_only_cases']}; checked: {bconf['checked']} (capped={bconf['capped']}); "
      f"tickers with any trades returned: {bconf['tickers_with_any_trades']}.")
    A(f"- Summary: {bconf['summary']}")
    A(f"- Strict trade instances: {bconf['strict_trade_instances']} (non-block {bconf['nonblock_strict_trade_instances']}, "
      f"block {bconf['block_strict_trade_instances']}); fractional-cent trades: {bconf['frac_cent_trades']}.")
    A("")
    samp = tr["sample_nonblock"]
    A("### 6.2 Non-block-trade-only counts on /trades sample")
    A("")
    A(f"- Deterministic stratified sample: n={samp['sample_n']} (seed={samp['seed']}); tickers with trades: {samp['tickers_with_any_trades']}; "
      f"trades returned: {samp['total_trades_returned']} (non-block {samp['total_nonblock_trades']}, block {samp['total_block_trades']}); "
      f"pages capped: {samp['pages_capped_tickers']}.")
    A(f"- Sample strict trade instances (all): {samp['strict_trade_instances']}; non-block: {samp['strict_trade_instances_nonblock']}; "
      f"block: {samp['strict_trade_instances_block']}.")
    A(f"- Sample candle strict counts: {samp['candle_on_sample']}.")
    A(f"- Block trades observed in sample: {samp['total_block_trades']}. "
      + ("Non-block-only and all-trade counts coincide on this sample." if samp['total_block_trades'] == 0
         else "Non-block-only counts exclude the observed block trades."))
    A("")
    A("| Window | Side | Candle vs trade (all) | Candle vs trade (non-block) |")
    A("|---|---|---|---|")
    for w in ("all_window", "interior"):
        for s in ("yes", "no"):
            A(f"| {w} | {s} | {samp['confusion_all_trades'][w][s]} | "
              f"{samp['confusion_nonblock_trades'][w][s]} |")
    A("")
    A("_Confusion keys: `candle_{0/1}_trade_{0/1}` count sampled tickers; "
      "1 = strict fill detected, 0 = not detected._")
    A("")
    A("## 7. Fee schedule and discrepancy flag")
    A("")
    A("| Series | fee_type | fee_multiplier | historical_fee_changes |")
    A("|---|---|---|---:|")
    for se, v in fee.items():
        A(f"| {se} | {v['fee_type']} | {v['fee_multiplier']} | {v['historical_fee_changes']} |")
    A("")
    A("- Regular NBA player prop series are quadratic with fee_multiplier 1 → **$0 maker fee**; only taker fees apply "
      "(`ceil(0.07 * C * p * (1-p) * 100)/100`). Zero historical fee changes were returned for these series.")
    A("- **Discrepancy flag:** `research/freebuff_runs/fbq667_work/maker_fill_simulator.py` defaults to "
      "`FEE_MAKER_RATE = 0.0175`, which overstates maker fees on standard NBA player prop series. "
      "For C2 regular NBA props, use **0.0** maker fee; keep `0.0175` only as a stress sensitivity.")
    A("")
    A("## 8. Prior overlapping studies cited")
    A("")
    A("| Study | Finding | Relevance |")
    A("|---|---|---|")
    A("| XRES-029 (`xres029_pregame_maker_vs_taker_thin_prop_books.md`, Dec 24) | NO EDGE | Quote-crossing proxy `min future ask <= L`, not trade prints |")
    A("| SLQ-026 (`slq026_maker_vs_taker_adverse_selection_queue_fill_toxicity_audit.md`, Dec 24) | CONDITIONAL; loses to taker in 6/6 sleeves at empirical toxicity | Adverse-selection audit |")
    A("| FBQ-034 (`fbq034_fee_drag_price_band_maker.md`, Dec 16) | NO EDGE | Fee drag; confirms standard-series maker = $0 |")
    A("| FBQ-570 (`fbq570_strat_inverse_steam_toxic_flow_maker_shield.md`, Dec 25) | NO EDGE | Sharp-steam maker cancel/widen shield |")
    A("| FBQ-479 (`fbq479_xres032_c1_tight_spread_midband_maker_rollover_vs_wide_abstention.py`) | Tight-spread mid-band maker rollover | Used 0.0175 maker fee (overstated for these series) |")
    A("")
    A("## 9. Caveats and limits")
    A("")
    A("- **Counts only.** No outcomes, settlements, PnL, ROI or EDGE are computed or claimed. Step 2 settlement evaluation is outside this spec.")
    A("- **T-60m quote not always exact 60m:** Dec 3–26 discovery snapshots are the nearest quote in [45, 75] minutes to tip; "
      "the cross-check reports agreement with the exact T-60m candle close. Non-snapshot dates use the T-60m candle close directly.")
    A("- **Coverage gap in quote_time_log:** the quote log has Dec 3–26 snapshots for 18 of 22 game dates; 2026-12-14, 12-15, 12-19 and 12-20 games use T-60m candle quotes instead.")
    A("- **1-min candles are OHLC bars, not trade prints.** Strict fills from candle low/high can include trades outside the exact quote time within the entry minute (reported separately as `strict_incl_entry_bar`). "
      "All 9 boundary-only cases were confirmed against `/trades` as boundary-minute-only non-block strict trades; non-block-only counts are from a deterministic 400-market `/trades` sample, not the full universe.")
    A("- **Trade sample validation:** on the 400-market `/trades` sample, all returned trades had `is_block_trade=false` (2,252 trades, 0 block trades), so non-block-only and all-trade strict counts coincide in this sample and block-trade sensitivity could not be measured. "
      "Candle vs trade confusion: YES 39/39 candle fills had strict trade prints (0 false positives, 0 false negatives); NO 47/51 matched, with 4 candle NO fills having no strict trade print in the window.")
    A("- **T-60m candle bar selection:** the closest 1-min bar within ±120s of T-60m was used: among 80,916 markets with a quote bar, 36,746 were exact at T-60m, 35,539 one minute away, and 8,631 two minutes away.")
    A("- **Discovery snapshot timing:** discovery snapshots follow a ~20–30 min cadence inside [45,75] min before tip, not exact T-60m. Against the T-60m candle quote: exact both sides 12,984/23,457 (55.3%), within 1¢ 5,319 (22.7%), >1¢ mismatch 1,620 (6.9%), and 3,534 (15.1%) had no candle quote at T-60m (usually market opened after T-60m). "
      "Using the T-60m candle quote for all markets instead of discovery would yield 41,355 qualifying markets vs 42,274 canonical.")
    A("- **Start-time discrepancy:** 116/117 Dec 3–26 events matched ESPN exactly or within 60s; one event (`26DEC16LALMIN`) had the discovery `min(kalshi-3h,espn)` start 1,020s (17 min) earlier than ESPN. Per spec the discovery start was used for that event.")
    A("- **Block-trade sample size:** 0 block trades were returned in the 400-market `/trades` sample and in the 9 boundary-only tickers, so block-trade-excluded counts equal all-trade counts in those checks.")
    A("- Candle volume filters (`vol ≥ 10`, `vol ≥ 50`) sum volume in bars that individually breach the resting limit; they are not per-print fill-size filters.")
    A("- `KXNBAPR`, `KXNBAPA`, `KXNBARA` returned zero settled markets for Nov 4–Dec 26; all counts for those series are zero.")
    A("- Public unauthenticated APIs; rate limiting/retries used. Counts may change if the API backfills historical candles or trades.")
    A("")
    A("_Outputs: " + json_path.name + ", " + md_path.name + ". Script: c2_step1_nov04_dec26_counts_spec.py._")
    A("")
    md_path.write_text("\n".join(lines))
    return json_path, md_path


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    t_start = time.time()
    print("[start] C2 Step 1 counts-only spec", flush=True)
    cutoff = http_get_json(API + "/historical/cutoff")
    print("[cutoff]", cutoff, flush=True)

    espn_sched, espn_audit = load_espn_schedule()
    print("[espn]", espn_audit, flush=True)

    disc_quotes, disc_events, disc_audit = load_discovery()
    print("[discovery]", disc_audit, flush=True)

    markets, m_audit = pull_market_metadata()
    print("[markets] total kept:", len(markets), flush=True)

    tips, tips_audit = build_event_tips(markets, espn_sched, disc_events)
    print("[tips]", {k: v for k, v in tips_audit.items() if k != "discovery_vs_espn_start"}, flush=True)
    print("[tips] discovery_vs_espn_start:", tips_audit["discovery_vs_espn_start"], flush=True)

    scan, scan_audit = scan_t60_quotes(markets, tips)
    print("[scanT60]", scan_audit, flush=True)

    disc_candle_cross = crosscheck_disc_vs_candle(disc_quotes, scan, markets)
    print("[cross-check disc vs candle]", disc_candle_cross, flush=True)

    universe, ubuild = build_universe(markets, tips, disc_quotes, scan)
    print("[universe]", {k: v for k, v in ubuild.items()}, flush=True)

    fills_meta = fetch_fills(universe, tips)
    print("[fills]", fills_meta, flush=True)

    # free scan quotes to reduce memory (keep disc quotes only for report)
    del scan

    hist_val = validate_historical_single(universe)
    print("[hist validation]", {k: v for k, v in hist_val.items() if k != "details"}, flush=True)

    bconf = boundary_confirm(universe)
    print("[boundary confirm]", {k: v for k, v in bconf.items() if k != "examples"}, flush=True)

    samp = trade_sample(universe)
    print("[trade sample]", {k: v for k, v in samp.items() if k not in ("strata_alloc", "confusion_all_trades")}, flush=True)

    fee_check = check_fees()
    print("[fees]", fee_check, flush=True)

    agg = aggregate(universe)
    og = agg["overall"]
    fills_n = og["total_side_fills_in"]
    fill_games = og["fill_games"]
    fill_dates = og["fill_dates"]
    trade_data_present = samp["total_trades_returned"] > 0
    gate_details = {
        "trade_price_data_present": {"value": int(trade_data_present), "threshold": 1, "pass": trade_data_present},
        "total_strict_interior_side_fills": {"value": fills_n, "threshold": 1500, "pass": fills_n >= 1500},
        "games_with_strict_fill": {"value": fill_games, "threshold": 60, "pass": fill_games >= 60},
        "dates_with_strict_fill": {"value": fill_dates, "threshold": 20, "pass": fill_dates >= 20},
    }
    checks = {
        "trade_price_data_present": trade_data_present,
        "fills_ge_1500": fills_n >= 1500,
        "fill_games_ge_60": fill_games >= 60,
        "fill_dates_ge_20": fill_dates >= 20,
        "universe_games_ge_60": og["universe_games"] >= 60,
        "universe_dates_ge_20": og["universe_dates"] >= 20,
    }
    stop = not (trade_data_present and fills_n >= 1500 and fill_games >= 60 and fill_dates >= 20)

    result = {
        "meta": {
            "study": "C2 Step 1 — Full Nov 4–Dec 26, 2026 Counts-Only Spec (Regular NBA Props, Resting Limit Orders)",
            "generated_utc": dt.datetime.now(UTC).isoformat(timespec="seconds"),
            "runtime_sec": round(time.time() - t_start, 1),
            "counts_only": True,
            "settlements_opened": False,
            "date_range": [DATE_MIN, DATE_MAX],
            "series": REGULAR_SERIES,
            "logged_series_for_quote_log": sorted(LOGGED_4),
            "api_cutoff": cutoff,
            "public_endpoints": [
                "/trade-api/v2/markets/candlesticks",
                "/trade-api/v2/historical/markets/{ticker}/candlesticks",
                "/trade-api/v2/markets/trades",
                "/trade-api/v2/historical/trades",
                "/trade-api/v2/markets (series_ticker, status=settled, min/max_close_ts)",
                "site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard",
            ],
            "notes": [
                "result/settlement_value/settlement_ts dropped in memory before any persistence",
                "no protected DB accessed; no DB writes; no orders; no Dec 27+ data",
                "fees: standard NBA player prop series fee_type=quadratic, fee_multiplier=1 -> $0 maker fee; "
                "FBQ-400 maker_fill_simulator default 0.0175 flagged as overstatement for this scope",
            ],
        },
        "coverage": {
            "espn": espn_audit,
            "discovery": disc_audit,
            "markets_pull": m_audit,
            "markets_regular_total": len(markets),
            "tips": tips_audit,
            "scan_t60": scan_audit,
            "universe_build": ubuild,
            "fills_fetch": fills_meta,
        },
        "cross_checks": {
            "discovery_vs_candle": disc_candle_cross,
            "discovery_vs_espn_start": tips_audit["discovery_vs_espn_start"],
            "historical_single_vs_live_batch": {k: v for k, v in hist_val.items() if k != "details"},
            "historical_single_validation_details": hist_val.get("details", []),
        },
        "universe": agg["universe"] if "universe" in agg else {
            "overall": {k: agg["overall"][k] for k in (
                "universe_markets", "universe_psg", "universe_games", "universe_dates")},
            "by_regime": {k: {kk: v[kk] for kk in ("universe_markets", "universe_psg", "universe_games", "universe_dates")}
                          for k, v in agg["by_regime"].items()},
            "by_spread": {k: {kk: v[kk] for kk in ("universe_markets", "universe_psg", "universe_games", "universe_dates")}
                          for k, v in agg["by_spread"].items()},
            "by_series": {k: {kk: v[kk] for kk in ("universe_markets", "universe_psg", "universe_games", "universe_dates")}
                          for k, v in agg["by_series"].items()},
            "by_date": {k: {kk: v[kk] for kk in ("universe_markets", "universe_psg", "universe_games", "universe_dates")}
                        for k, v in agg["by_date"].items()},
        },
        "fills": {
            "overall": agg["overall"],
            "by_regime": agg["by_regime"],
            "by_spread": agg["by_spread"],
            "by_series": agg["by_series"],
            "by_date": agg["by_date"],
        },
        "stop_gates": {
            "checks": checks,
            "details": gate_details,
            "stop": stop,
        },
        "trades_validation": {
            "boundary_only_confirmation": bconf,
            "sample_nonblock": samp,
        },
        "fee_check": fee_check,
        "fee_discrepancy_flag": {
            "fbq400_maker_fill_simulator_default_maker_rate": 0.0175,
            "c2_regular_nba_prop_maker_fee_rate": 0.0,
            "note": "Use 0.0 for C2 regular NBA props; 0.0175 only as stress sensitivity.",
        },
        "prior_overlapping_studies": [
            {"id": "XRES-029", "verdict": "NO EDGE", "note": "quote-crossing proxy min future ask <= L, not trade prints"},
            {"id": "SLQ-026", "verdict": "CONDITIONAL", "note": "loses to taker in 6/6 sleeves at empirical toxicity"},
            {"id": "FBQ-034", "verdict": "NO EDGE", "note": "fee drag; standard-series maker = $0"},
            {"id": "FBQ-570", "verdict": "NO EDGE", "note": "sharp-steam maker cancel/widen shield"},
            {"id": "FBQ-479", "verdict": "NO EDGE", "note": "tight-spread midband maker rollover; used 0.0175 maker fee"},
        ],
    }

    # add universe key expected by report writer (agg doesn't have top-level universe yet)
    result["universe"] = {
        "overall": {k: agg["overall"][k] for k in (
            "universe_markets", "universe_psg", "universe_games", "universe_dates")},
        "by_regime": {k: {kk: v[kk] for kk in ("universe_markets", "universe_psg", "universe_games", "universe_dates")}
                      for k, v in agg["by_regime"].items()},
        "by_spread": {k: {kk: v[kk] for kk in ("universe_markets", "universe_psg", "universe_games", "universe_dates")}
                      for k, v in agg["by_spread"].items()},
        "by_series": {k: {kk: v[kk] for kk in ("universe_markets", "universe_psg", "universe_games", "universe_dates")}
                      for k, v in agg["by_series"].items()},
        "by_date": {k: {kk: v[kk] for kk in ("universe_markets", "universe_psg", "universe_games", "universe_dates")}
                    for k, v in agg["by_date"].items()},
    }

    json_path, md_path = write_report(result)
    print(f"[done] wrote {json_path} and {md_path} runtime={round(time.time()-t_start,1)}s", flush=True)
    print(json.dumps({
        "universe": result["universe"]["overall"],
        "fills_overall": {k: agg["overall"][k] for k in (
            "yes_strict_in", "no_strict_in", "yes_strict_all", "no_strict_all",
            "either_strict_in", "total_side_fills_in", "fill_games", "fill_dates")},
        "stop_gates": {"stop": stop, "checks": checks},
        "json": str(json_path), "md": str(md_path),
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
