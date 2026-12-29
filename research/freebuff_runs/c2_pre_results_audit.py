#!/usr/bin/env python3
"""C2 pre-results audit requested by Claude (m_c9LdLdKVtoe6ndSj):
1. Flag every game (Nov 4 - Dec 26, 359 games) whose ESPN event.date is not on
   a 5-minute mark OR differs by >60s from Kalshi expected_expiration_time - 3h.
   Report counts by month and full flagged list.
2. Break down the 1,109 discovery-qualifying markets (Dec 3 - Dec 26) missing
   a T-60m candle quote by cause, date, and series.

Guardrails:
- Public unauthenticated Kalshi/ESPN endpoints + discovery parquet (<= 2026-12-26).
- NO settlements/results/PNL read or stored (whitelist fields only).
- NO protected DBs touched. NO Dec 27+ games.
"""
import datetime as dt
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from zoneinfo import ZoneInfo

import pyarrow.dataset as ds

API = "https://api.elections.kalshi.com/trade-api/v2"
ESPN_NBA = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
DISCOVERY = Path("/workspace/master-betting/research/claude_architect/c5_v3_discovery/discovery_quotes_le_2026_12_26.parquet")
OUT_JSON = Path("/workspace/master-betting/research/freebuff_runs/c2_pre_results_audit.json")

DATE_MIN = "2026-11-04"
DATE_MAX = "2026-12-26"
DATE_MIN_D = dt.date(2026, 11, 4)
DATE_MAX_D = dt.date(2026, 12, 26)
LOGGED_4 = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
NY = ZoneInfo("America/New_York")
UTC = dt.timezone.utc
MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
KALSHI_TO_ESPN = {
    "WAS": "WSH", "NYK": "NY", "UTA": "UTAH", "NOP": "NO", "SAS": "SA", "GSW": "GS",
}
SPREAD_MIN, SPREAD_MAX, EPS = 0.02, 0.10, 1e-6


def _num(x):
    if x is None or x == "":
        return None
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except Exception:
        return None


def parse_iso_epoch(s):
    if not s:
        return None
    s = str(s).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    d = dt.datetime.fromisoformat(s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=UTC)
    return d.timestamp()


def event_date_iso(code):
    yy = 2000 + int(code[:2])
    mm = MONTHS[code[2:5]]
    dd = int(code[5:7])
    return dt.date(yy, mm, dd).isoformat()


def split_event_code(code):
    tail = code[7:]
    if len(tail) == 6:
        return tail[:3], tail[3:]
    for i in (2, 3, 4):
        a, b = tail[:i], tail[i:]
        if len(a) in (2, 3) and len(b) in (2, 3):
            return a, b
    return tail[:3], tail[3:]


def qualifies(bid, ask):
    if bid is None or ask is None:
        return False
    b, a = float(bid), float(ask)
    if not (math.isfinite(b) and math.isfinite(a) and 0.0 < b < a < 1.0):
        return False
    sp = a - b
    return (sp >= SPREAD_MIN - EPS) and (sp <= SPREAD_MAX + EPS)


def http_get_json(url, tries=4, timeout=25):
    last_err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "c2-audit/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", "replace")[:300]
            except Exception:
                pass
            if e.code == 429 or e.code >= 500:
                time.sleep(0.5 * (2 ** i))
                last_err = (e.code, body)
                continue
            raise RuntimeError(f"HTTP {e.code}: {body}")
        except Exception as e:
            last_err = e
            time.sleep(0.4 * (2 ** i))
    raise RuntimeError(f"Failed {url}: {last_err}")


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


def load_espn():
    sched = {}
    dates = []
    d = DATE_MIN_D
    while d <= DATE_MAX_D:
        dates.append(d)
        d += dt.timedelta(days=1)

    def fetch_day(day):
        j = http_get_json(f"{ESPN_NBA}?dates={day.strftime('%Y%m%d')}", tries=5)
        rows = []
        for e in j.get("events", []) or []:
            tip = int(parse_iso_epoch(e.get("date")))
            comps = e["competitions"][0]["competitors"]
            away = home = None
            for c in comps:
                ab = c["team"]["abbreviation"]
                if c.get("homeAway") == "away":
                    away = ab
                elif c.get("homeAway") == "home":
                    home = ab
            if away and home:
                comp_date = e["competitions"][0].get("date")
                comp_start = e["competitions"][0].get("startDate")
                rows.append((day.isoformat(), away, home, {
                    "tip_epoch": tip,
                    "event_date_raw": e.get("date"),
                    "comp_date_raw": comp_date,
                    "comp_start_raw": comp_start,
                    "game_id": str(e.get("id")),
                    "et_slate": dt.datetime.fromtimestamp(tip, tz=NY).date().isoformat(),
                }))
        return rows

    with ThreadPoolExecutor(max_workers=8) as ex:
        for rows in ex.map(fetch_day, dates):
            for ed, away, home, rec in rows:
                sched[(ed, away, home)] = rec
    return sched


def pull_kalshi_events_exp():
    """Pull KXNBAPTS markets (whitelist only: event_ticker, expected_expiration_time, occurrence_datetime)."""
    min_close = int(dt.datetime(2026, 11, 4, 0, 0, tzinfo=UTC).timestamp())
    max_close = int(dt.datetime(2026, 12, 27, 12, 0, tzinfo=UTC).timestamp())
    ev_exp = defaultdict(list)
    ev_occ = defaultdict(list)
    ev_close = defaultdict(list)
    cur = None
    pages = 0
    while True:
        q = {"series_ticker": "KXNBAPTS", "status": "settled", "min_close_ts": min_close, "max_close_ts": max_close, "limit": 1000}
        if cur:
            q["cursor"] = cur
        j = http_get_json(API + "/markets?" + urllib.parse.urlencode(q))
        ms = j.get("markets", []) or []
        pages += 1
        for m in ms:
            et = m.get("event_ticker") or ""
            if "-" not in et or "PROT" in et or "MVE" in et:
                continue
            code = et.split("-", 1)[1]
            if len(code) < 13:
                continue
            try:
                ed = event_date_iso(code)
            except Exception:
                continue
            if not (DATE_MIN <= ed <= DATE_MAX):
                continue
            exp_t = m.get("expected_expiration_time")
            occ_t = m.get("occurrence_datetime")
            cls_t = m.get("close_time")
            if exp_t:
                ev_exp[code].append(int(parse_iso_epoch(exp_t)))
            if occ_t:
                ev_occ[code].append(int(parse_iso_epoch(occ_t)))
            if cls_t:
                ev_close[code].append(int(parse_iso_epoch(cls_t)))
        cur = j.get("cursor")
        if not cur or pages > 100:
            break
    # Also grab distinct event_codes from all 7 series? Check if any event missing from KXNBAPTS.
    out = {}
    for code in set(ev_exp) | set(ev_occ) | set(ev_close):
        exps = sorted(ev_exp.get(code, []))
        occs = sorted(ev_occ.get(code, []))
        out[code] = {
            "expected_exp_median": exps[len(exps)//2] if exps else None,
            "expected_exp_unique": len(set(exps)),
            "occ_median": occs[len(occs)//2] if occs else None,
            "has_expected_exp": bool(exps),
        }
    return out, pages


def load_discovery_qualifying():
    dset = ds.dataset(str(DISCOVERY), format="parquet")
    f = (
        (ds.field("window") == "T60")
        & (ds.field("sport") == "NBA")
        & (ds.field("side") == "yes")
        & (ds.field("game_date_pt") <= DATE_MAX)
        & (ds.field("game_date_pt") >= "2026-12-03")
        & ds.field("series").isin(LOGGED_4)
    )
    cols = ["ticker", "event_ticker", "series", "game_date_pt", "minutes_to_tip", "snapshot_ts_utc", "bid", "ask"]
    tab = dset.to_table(columns=cols, filter=f)
    dd = tab.to_pydict()
    qual_rows = {}
    all_rows = {}
    disc_ev_tips = defaultdict(list)
    for i in range(tab.num_rows):
        tk = dd["ticker"][i]
        et = dd["event_ticker"][i]
        code = et.split("-", 1)[1]
        b = _num(dd["bid"][i])
        a = _num(dd["ask"][i])
        se = parse_iso_epoch(dd["snapshot_ts_utc"][i])
        mtt = _num(dd["minutes_to_tip"][i])
        if se is not None and mtt is not None:
            disc_ev_tips[code].append(se + mtt * 60.0)
        rec = {
            "ticker": tk, "event_code": code, "series": dd["series"][i],
            "game_date_pt": dd["game_date_pt"][i], "bid": b, "ask": a,
            "snap_epoch": se, "minutes_to_tip": mtt,
        }
        all_rows[tk] = rec
        if qualifies(b, a):
            qual_rows[tk] = rec
    disc_tips = {}
    for code, vals in disc_ev_tips.items():
        vals.sort()
        disc_tips[code] = int(round(vals[len(vals)//2] / 60.0) * 60)
    return all_rows, qual_rows, disc_tips


def fetch_batch(tickers, start_ts, end_ts):
    url = f"{API}/markets/candlesticks?market_tickers={','.join(tickers)}&start_ts={start_ts}&end_ts={end_ts}&period_interval=1"
    try:
        j = http_get_json(url, tries=4)
    except RuntimeError as e:
        if "max candlesticks" in str(e).lower() or "max markets" in str(e).lower():
            if len(tickers) <= 1:
                return {}, {}
            mid = len(tickers) // 2
            r1, e1 = fetch_batch(tickers[:mid], start_ts, end_ts)
            r2, e2 = fetch_batch(tickers[mid:], start_ts, end_ts)
            r1.update(r2); e1.update(e2)
            return r1, e1
        return {}, {t: str(e) for t in tickers}
    out = {}
    for m in j.get("markets", []) or []:
        tk = m.get("market_ticker") or m.get("ticker")
        if tk:
            out[tk] = m.get("candlesticks", []) or []
    return out, {}


def main():
    t0 = time.time()
    print("[1] Loading ESPN + Kalshi metadata + discovery...", flush=True)
    with ThreadPoolExecutor(max_workers=3) as ex:
        f_espn = ex.submit(load_espn)
        f_kal = ex.submit(pull_kalshi_events_exp)
        f_disc = ex.submit(load_discovery_qualifying)
        espn_sched = f_espn.result()
        kal_ev, k_pages = f_kal.result()
        all_disc, qual_disc, disc_tips = f_disc.result()
    print(f"    ESPN={len(espn_sched)} games, Kalshi={len(kal_ev)} events ({k_pages}p), disc_all={len(all_disc)}, disc_qual={len(qual_disc)}, disc_tips={len(disc_tips)}", flush=True)

    # ---- PART 1: Flagged games ----
    # Match every Kalshi event code (359 games) to ESPN
    flagged = []
    by_month = defaultdict(lambda: Counter())
    unmatched_espn = []
    diff_samples = []
    for code in sorted(kal_ev.keys()):
        ed = event_date_iso(code)
        month = ed[:7]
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
        if esp is None:
            unmatched_espn.append(code)
            continue
        tip = esp["tip_epoch"]
        not_5m = (tip % 300) != 0
        k_info = kal_ev[code]
        exp_m3 = (k_info["expected_exp_median"] - 3 * 3600) if k_info["has_expected_exp"] else None
        diff_exp = (tip - exp_m3) if exp_m3 is not None else None
        diff_gt_60 = (diff_exp is not None) and (abs(diff_exp) > 60)
        disc_tip = disc_tips.get(code)
        diff_disc = (tip - disc_tip) if disc_tip is not None else None
        is_flag = not_5m or diff_gt_60
        by_month[month]["total"] += 1
        if k_info["has_expected_exp"]:
            by_month[month]["has_kalshi_exp"] += 1
        if not_5m:
            by_month[month]["not_5min"] += 1
        if diff_gt_60:
            by_month[month]["diff_gt_60s"] += 1
        if not_5m and diff_gt_60:
            by_month[month]["both"] += 1
        if is_flag:
            by_month[month]["flagged"] += 1
            flagged.append({
                "code": code,
                "date": ed,
                "month": month,
                "espn_raw": esp["event_date_raw"],
                "espn_epoch": tip,
                "kalshi_exp_m3_iso": dt.datetime.fromtimestamp(exp_m3, tz=UTC).isoformat().replace("+00:00", "Z") if exp_m3 else None,
                "diff_espn_minus_kalshi_exp_m3_sec": diff_exp,
                "diff_espn_minus_disc_tip_sec": diff_disc,
                "not_5min": not_5m,
                "diff_gt_60s": diff_gt_60,
            })
        elif diff_exp is not None and abs(diff_exp) > 0:
            diff_samples.append((code, diff_exp))

    total_games = sum(c["total"] for c in by_month.values())
    total_flagged = sum(c["flagged"] for c in by_month.values())
    part1 = {
        "total_games": total_games,
        "unmatched_espn": unmatched_espn,
        "total_flagged": total_flagged,
        "pct_flagged": round(100.0 * total_flagged / total_games, 2) if total_games else 0.0,
        "gt_10pct": (total_flagged / total_games > 0.10) if total_games else False,
        "by_month": {m: dict(by_month[m]) for m in sorted(by_month)},
        "non_flagged_nonzero_exp_diffs_count": len(diff_samples),
        "flagged_games": flagged,
    }
    print(f"[1] Games={total_games}, Flagged={total_flagged} ({part1['pct_flagged']}%), >10%? {part1['gt_10pct']}", flush=True)
    for m, c in sorted(part1["by_month"].items()):
        print(f"    {m}: {c}", flush=True)

    # ---- PART 2: Exact breakdown of discovery-qualifying markets missing T-60m candle quote ----
    # Group qual_disc by event_code; use discovery_tip (same as Step 1 for Dec 3-26)
    by_event = defaultdict(list)
    for tk, rec in qual_disc.items():
        by_event[rec["event_code"]].append(tk)

    # First pass: exact Step 1 scan window [floor((T0-120)/60)*60, T0+120]
    groups = []
    for code, tks in sorted(by_event.items()):
        tip = disc_tips[code]
        T0 = tip - 3600
        start_ts = (T0 - 120) // 60 * 60
        end_ts = T0 + 120
        tks.sort()
        for i in range(0, len(tks), 80):
            groups.append((code, T0, start_ts, end_ts, tks[i:i+80]))

    print(f"[2] Scanning {len(qual_disc)} discovery-qualifying tickers in {len(groups)} batches (exact Step 1 window)...", flush=True)
    candle_map = {}
    err_map = {}
    def run_grp(g):
        code, T0, s, e, tks = g
        res, errs = fetch_batch(tks, s, e)
        return g, res, errs

    with ThreadPoolExecutor(max_workers=8) as ex:
        for g, res, errs in ex.map(run_grp, groups):
            code, T0, s, e, tks = g
            for t in tks:
                if t in errs:
                    err_map[t] = errs[t]
                else:
                    candle_map[t] = res.get(t, None)  # None means omitted from batch response!

    # Classify missing (mirror Step 1 parse_quote: bid is None or ask is None or best_abs > 120)
    missing_rows = []
    ok_count = 0
    for tk, rec in qual_disc.items():
        code = rec["event_code"]
        T0 = disc_tips[code] - 3600
        if tk in err_map:
            missing_rows.append((tk, rec, "http_error", err_map[tk], None))
            continue
        cs = candle_map.get(tk)
        if cs is None:
            missing_rows.append((tk, rec, "omitted_from_batch_response", None, None))
            continue
        if len(cs) == 0:
            missing_rows.append((tk, rec, "empty_candlesticks_in_4min_window", None, None))
            continue
        # Step 1 best bar selection
        best = None
        best_abs = 10**9
        best_neg = False
        for c in cs:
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
            missing_rows.append((tk, rec, "no_bar_within_120s", None, best_abs if best else None))
            continue
        b = candle_bid_close(best)
        a = candle_ask_close(best)
        if b is None and a is None:
            missing_rows.append((tk, rec, "bar_present_both_bid_ask_blank", None, best_abs))
        elif b is None:
            missing_rows.append((tk, rec, "bar_present_bid_blank_only", None, best_abs))
        elif a is None:
            missing_rows.append((tk, rec, "bar_present_ask_blank_only", None, best_abs))
        else:
            ok_count += 1

    causes_step1 = Counter(r[2] for r in missing_rows)
    print(f"[2] Pass 1 done: ok={ok_count}, missing={len(missing_rows)}, causes={dict(causes_step1)}", flush=True)

    # Also test single-ticker retry for any omitted_from_batch_response (just like Step 1 fallback)
    omitted = [r for r in missing_rows if r[2] == "omitted_from_batch_response"]
    omitted_retry_res = Counter()
    if omitted:
        print(f"[2] Single-ticker retry on {len(omitted)} omitted_from_batch_response...", flush=True)
        def retry_one(r):
            tk, rec, _, _, _ = r
            T0 = disc_tips[rec["event_code"]] - 3600
            s = (T0 - 120) // 60 * 60
            e = T0 + 120
            res, errs = fetch_batch([tk], s, e)
            if tk in errs:
                return "single_http_error"
            cs = res.get(tk)
            if cs is None:
                return "single_still_omitted"
            if len(cs) == 0:
                return "single_empty_candlesticks"
            return "single_has_candles"
        with ThreadPoolExecutor(max_workers=8) as ex:
            for tag in ex.map(retry_one, omitted[:200]):
                omitted_retry_res[tag] += 1

    # Second pass: for ALL missing_rows, probe WIDE window [T0 - 6h, tip] to distinguish:
    # - truly no candles anywhere before T0 (and when first candle occurs!)
    # - had candles at or before T0 (gap / quiet bar > 2 min before T0)
    # - had candles ONLY after T0 (opened after T-60m)
    # - no candles at all even through tip
    print(f"[2] Pass 2: probing wider window [T0-6h, tip] on ALL {len(missing_rows)} missing tickers (batches of 20? No, single-safe batches of 15)...", flush=True)
    # Wait: max candlesticks per batch is 10000; 6h+1h = 420 bars/ticker -> max ~20 tickers/batch. Use 15!
    # Also test specifically [T0-3600, T0] (60m before) vs [T0, tip] to keep candle counts tiny.
    wide_by_ev = defaultdict(list)
    for tk, rec, cause, _, _ in missing_rows:
        wide_by_ev[rec["event_code"]].append(tk)
    wide_groups = []
    for code, tks in sorted(wide_by_ev.items()):
        tip = disc_tips[code]
        T0 = tip - 3600
        # [T0 - 21600, tip]: max ~420 bars/ticker; chunk 18
        tks.sort()
        for i in range(0, len(tks), 18):
            wide_groups.append((code, T0, tip, T0 - 21600, tip, tks[i:i+18]))

    wide_map = {}
    wide_errs = {}
    def run_wide(g):
        code, T0, tip, s, e, tks = g
        res, errs = fetch_batch(tks, s, e)
        return g, res, errs

    with ThreadPoolExecutor(max_workers=8) as ex:
        for g, res, errs in ex.map(run_wide, wide_groups):
            code, T0, tip, s, e, tks = g
            for t in tks:
                if t in errs:
                    wide_errs[t] = errs[t]
                else:
                    wide_map[t] = res.get(t, [])

    # Classify deep cause + collect stats
    deep_cause = Counter()
    by_date = defaultdict(Counter)
    by_series = defaultdict(Counter)
    gap_age_sec = []
    first_after_sec = []
    sample_examples = defaultdict(list)
    vol_nonzero_before_t0 = 0
    for tk, rec, c1, extra, _ in missing_rows:
        code = rec["event_code"]
        T0 = disc_tips[code] - 3600
        dpt = rec["game_date_pt"]
        se = rec["series"]
        cs = wide_map.get(tk)
        if tk in wide_errs:
            dc = "wide_http_error"
        elif c1 in ("bar_present_both_bid_ask_blank", "bar_present_bid_blank_only", "bar_present_ask_blank_only"):
            dc = c1
        elif not cs:
            dc = "no_candles_in_T7h_to_tip"
        else:
            epts = sorted(int(c["end_period_ts"]) for c in cs if "end_period_ts" in c)
            at_or_before = [t for t in epts if t <= T0]
            in_4m = [t for t in epts if abs(t - T0) <= 120]
            after_t0 = [t for t in epts if t > T0]
            if in_4m:
                # Wait! Wide query found a bar in 4m window that Pass 1 didn't?
                dc = "wide_found_bar_in_4m_anomaly"
            elif at_or_before:
                last_b = at_or_before[-1]
                age = T0 - last_b
                gap_age_sec.append(age)
                # check if that bar had both bid and ask
                c_last = next(c for c in cs if int(c["end_period_ts"]) == last_b)
                if candle_bid_close(c_last) is not None and candle_ask_close(c_last) is not None:
                    dc = "quiet_gap_had_bar_before_T0m2_two_sided"
                else:
                    dc = "quiet_gap_had_bar_before_T0m2_blank_side"
                vol_nonzero_before_t0 += sum(1 for c in cs if int(c["end_period_ts"]) <= T0 and (_num(c.get("volume")) or _num(c.get("volume_fp")) or 0) > 0)
            elif after_t0:
                first_after_sec.append(after_t0[0] - T0)
                dc = "no_candle_before_T0_first_candle_after_T0"
            else:
                dc = "other"
        deep_cause[dc] += 1
        by_date[dpt][dc] += 1
        by_date[dpt]["__total__"] += 1
        by_series[se][dc] += 1
        by_series[se]["__total__"] += 1
        if len(sample_examples[dc]) < 5:
            sample_examples[dc].append({
                "ticker": tk, "date": dpt, "series": se,
                "disc_bid": rec["bid"], "disc_ask": rec["ask"],
                "pass1_cause": c1,
                "disc_snap_minus_T0_sec": round(rec["snap_epoch"] - T0, 1) if rec["snap_epoch"] else None,
            })

    def pct_stats(arr):
        if not arr:
            return None
        a = sorted(arr)
        n = len(a)
        return {
            "n": n, "min": a[0], "p10": a[int(0.1*n)], "p25": a[int(0.25*n)],
            "median": a[n//2], "p75": a[int(0.75*n)], "p90": a[int(0.9*n)], "max": a[-1],
        }

    # Also check how many of the 1,109 had non-null discovery snap inside [T0-120, T0+120] vs far from T0
    snap_offsets = [round((r[1]["snap_epoch"] - (disc_tips[r[1]["event_code"]] - 3600)), 1)
                    for r in missing_rows if r[1]["snap_epoch"] is not None]
    out = {
        "generated_utc": dt.datetime.now(UTC).isoformat(),
        "runtime_sec": round(time.time() - t0, 1),
        "part1_espn_tip_flags": part1,
        "part2_missing_1109": {
            "disc_all_rows": len(all_disc),
            "disc_qualifying_rows": len(qual_disc),
            "step1_window_ok": ok_count,
            "step1_window_missing": len(missing_rows),
            "pass1_causes": dict(causes_step1),
            "omitted_retry_sample_n": min(200, len(omitted)),
            "omitted_retry_results": dict(omitted_retry_res),
            "deep_causes": dict(deep_cause),
            "gap_age_before_T0_sec": pct_stats(gap_age_sec),
            "first_after_T0_sec": pct_stats(first_after_sec),
            "disc_snap_offset_from_T0_sec": pct_stats(snap_offsets),
            "by_series": {k: dict(v) for k, v in sorted(by_series.items())},
            "by_date": {k: dict(v) for k, v in sorted(by_date.items())},
            "samples": dict(sample_examples),
        },
    }
    OUT_JSON.write_text(json.dumps(out, indent=2))
    print(f"DONE in {out['runtime_sec']}s -> {OUT_JSON}", flush=True)
    print("DEEP CAUSES:", json.dumps(out["part2_missing_1109"]["deep_causes"], indent=2), flush=True)
    print("BY SERIES:", json.dumps(out["part2_missing_1109"]["by_series"], indent=2), flush=True)


if __name__ == "__main__":
    main()
