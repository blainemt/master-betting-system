#!/usr/bin/env python3
"""Exp 116 — IDEA-155: extend the Exp 110 receipt spec with RFQ / requote-log
fields, and try to recover the 30 Exp 114 rounds that missed features,
using Exp 73-style 1-min candles where ticker + timestamp allow.

PAPER / READ-ONLY. No live tool / placer / builder change. Exploratory.
Nov 28-29 shown apart (the 30 are in the 98 ex-barred headline pool, so
they are not the barred nights). IDEA-56 holdout line on the verdict.

Declared before scoring:
  The 30 missing rounds are rebuilt exactly as Exp 114 (98 ex-barred
  Exp 94/109 rounds; 26 no_legs, 4 hours_to_first, 1 min_ask — histogram
  counts features, not disjoint rounds).
  RFQ/requote fields added to the Exp 110 spec (append only): per-leg ask,
  event start time, quote time, posted multiple, after-fee PCT.
  Recovery paths, in order:
    (1) later requote-log dict legs on the same rfq (live_ask, side, tip),
        with tip parse extended to '6:00 PM PT' + the round's day;
    (2) a declined/placed receipt or legs file already pointed at by c1;
    (3) Exp 73 candle rule: last valid 1-min candle in the 30 minutes
        before quote time (YES: yes_ask close; NO: 1 - yes_bid close).
        Existing exp73_cache entries are used first; new public GETs are
        cached in exp116_cache/ only (exp73_cache is not written).
  A round is fully recoverable if we can fill min_ask and hours_to_first
  (and already have after-fee PCT + posted, which the 30 already have).
  Side for candle asks is taken from a requote/receipt map when present;
  otherwise the round is only partially recoverable (ticker+ts allow a
  YES-ask lookup, but the taken-side ask is unknown).
"""
from __future__ import annotations

import json, math, os, time, re, urllib.request, urllib.error, collections, datetime as dt
from pathlib import Path
from zoneinfo import ZoneInfo
from collections import Counter, defaultdict
import importlib.util

ROOT = Path("/workspace/master-betting")
LAB = ROOT / "research/strategy_lab"
C73 = LAB / "exp73_cache"
CACHE = LAB / "exp116_cache"
CACHE.mkdir(exist_ok=True)
REQ_PATH = ROOT / "research/bankroll_scaling/safe_leg_requote_log.jsonl"
OUT = LAB / "exp116_idea155_results.json"
SPEC = LAB / "exp110_idea148_receipt_field_spec.md"
PT = ZoneInfo("America/Los_Angeles")
BASE = "https://api.elections.kalshi.com/trade-api/v2"


def _f(x):
    try:
        if x is None:
            return None
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return None
        return v
    except (TypeError, ValueError):
        return None


def parse_dt(s):
    if not s:
        return None
    t = str(s).strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    try:
        x = dt.datetime.fromisoformat(t)
    except ValueError:
        return None
    if x.tzinfo is None:
        x = x.replace(tzinfo=PT)
    return x.astimezone(PT)


def parse_kickoff_extended(s, day=None):
    """Exp 114 parser plus '6:00 PM PT' (no weekday/month) using the round day."""
    if not s:
        return None
    text = str(s).strip()
    mon = {"Jan":1,"Feb":2,"Mar":3,"Apr":4,"May":5,"Jun":6,"Jul":7,"Aug":8,"Sep":9,"Oct":10,"Nov":11,"Dec":12}
    m = re.search(r"([A-Z][a-z]{2})\s+(\d{1,2})\s+(\d{1,2}):(\d{2})\s*(AM|PM)\s*PT", text)
    if m:
        month, d = mon[m.group(1)], int(m.group(2))
        hh = int(m.group(3)) % 12 + (12 if m.group(5) == "PM" else 0)
        mm = int(m.group(4))
        year = int(day[:4]) if day else 2026
        try:
            return dt.datetime(year, month, d, hh, mm, tzinfo=PT)
        except ValueError:
            return None
    m = re.search(r"\b(\d{1,2}):(\d{2})\s*(AM|PM)\s*PT\b", text, re.I)
    if m and day:
        try:
            year, month, d = int(day[:4]), int(day[5:7]), int(day[8:10])
        except ValueError:
            return None
        hh = int(m.group(1)) % 12 + (12 if m.group(3).upper() == "PM" else 0)
        mm = int(m.group(2))
        try:
            return dt.datetime(year, month, d, hh, mm, tzinfo=PT)
        except ValueError:
            return None
    iso = parse_dt(text)
    return iso


def ask_of(lg):
    if not isinstance(lg, dict):
        return None
    for k in ("market_ask", "live_ask", "ask", "ask_now", "yes_ask"):
        v = _f(lg.get(k))
        if v is not None:
            return v
    return None


def cache_name(url_path):
    return url_path.strip("/").replace("/", "_").replace("?", "_").replace("&", "_").replace("=", "")[:220] + ".json"


def http_get(path, dest_dir, also_search=None):
    """Look in dest_dir, then also_search dirs, else fetch into dest_dir."""
    name = cache_name(path)
    for d in [dest_dir] + list(also_search or []):
        fp = Path(d) / name
        if fp.exists():
            try:
                return json.loads(fp.read_text()), str(fp)
            except Exception:
                pass
        # exp73 cache names sometimes slightly differ; try suffix match on ticker
    # also search exp73 by substring of path's ticker-ish token
    fp_dest = dest_dir / name
    for a in range(6):
        try:
            req = urllib.request.Request(BASE + path, headers={"User-Agent": "strategy-lab-readonly"})
            with urllib.request.urlopen(req, timeout=20) as r:
                d = json.load(r)
                time.sleep(0.2)
                fp_dest.write_text(json.dumps(d))
                return d, str(fp_dest)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}, None
            time.sleep(2 * (a + 1) if e.code == 429 else 1 + a)
        except Exception:
            time.sleep(1 + a)
    return {}, None


def series_of(ticker):
    return (ticker or "").split("-", 1)[0]


def find_cached_candles(ticker, start, end):
    """Reuse an exp73_cache candle file for this ticker if the window covers [start,end]."""
    if not C73.exists():
        return None
    hits = []
    for p in C73.iterdir():
        n = p.name
        if "candlestick" not in n or ticker not in n:
            continue
        m = re.search(r"start_ts(\d+)_end_ts(\d+)", n)
        if not m:
            hits.append(p)
            continue
        s, e = int(m.group(1)), int(m.group(2))
        if s <= start and e >= end:
            return p
        hits.append(p)
    return hits[0] if len(hits) == 1 else None


def candle_ask(ticker, side, quote_pt):
    if not ticker or quote_pt is None:
        return {"ticker": ticker, "found": False, "reason": "missing_ticker_or_ts"}
    end = int(quote_pt.astimezone(dt.timezone.utc).timestamp())
    start = end - 30 * 60
    cached = find_cached_candles(ticker, start, end)
    data, src = {}, None
    if cached is not None:
        try:
            data = json.loads(cached.read_text())
            src = str(cached)
        except Exception:
            data = {}
    if not (data and data.get("candlesticks")):
        for path in (
            f"/historical/markets/{ticker}/candlesticks?start_ts={start}&end_ts={end}&period_interval=1",
            f"/series/{series_of(ticker)}/markets/{ticker}/candlesticks?start_ts={start}&end_ts={end}&period_interval=1",
        ):
            data, src = http_get(path, CACHE, also_search=[C73])
            if data and data.get("candlesticks"):
                break
    sticks = (data or {}).get("candlesticks") or []
    best = None
    for c in sticks:
        ts = c.get("end_period_ts") or c.get("end_ts")
        if ts is None or ts > end:
            continue
        ya, yb = c.get("yes_ask") or {}, c.get("yes_bid") or {}
        yes_close = _f(ya.get("close_dollars") if isinstance(ya, dict) else ya)
        bid_close = _f(yb.get("close_dollars") if isinstance(yb, dict) else yb)
        if (side or "yes").lower().startswith("n"):
            a = (1.0 - bid_close) if bid_close is not None else None
        else:
            a = yes_close
        if a is None:
            continue
        if best is None or ts > best[0]:
            best = (ts, a)
    if not best:
        return {"ticker": ticker, "side": side, "found": False, "n_sticks": len(sticks), "src": src}
    return {"ticker": ticker, "side": side, "found": True, "ask": best[1], "end_period_ts": best[0], "n_sticks": len(sticks), "src": src}


def load_exp114():
    p = LAB / "exp114_idea151_pct_regression.py"
    spec = importlib.util.spec_from_file_location("exp114", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def load_requote_all():
    by = defaultdict(list)
    with REQ_PATH.open() as f:
        for line in f:
            if not line.strip():
                continue
            d = json.loads(line)
            rid = d.get("rfq")
            if rid:
                by[rid].append(d)
            # nested sets
            for s in d.get("sets") or []:
                if isinstance(s, dict) and s.get("rfq"):
                    by[s["rfq"]].append({**d, **s, "_from_sets": True})
    return by


def tickers_from_legs(legs):
    out = []
    if not isinstance(legs, list):
        return out
    for lg in legs:
        if isinstance(lg, str):
            out.append({"ticker": lg, "side": None, "ask": None, "tip": None, "src": "ticker_string"})
        elif isinstance(lg, (list, tuple)) and lg:
            t, s = lg[0], (lg[1] if len(lg) > 1 else None)
            out.append({"ticker": t, "side": s, "ask": None, "tip": None, "src": "ticker_pair"})
        elif isinstance(lg, dict):
            t = lg.get("ticker") or lg.get("market")
            tip = lg.get("tip_pt") or lg.get("tip") or lg.get("kickoff") or lg.get("mins_to_start")
            out.append({"ticker": t, "side": lg.get("side"), "ask": ask_of(lg), "tip": tip, "src": "dict", "raw": lg})
    return out


def holdout(dates, games=None):
    nights = sorted({d for d in dates if d})
    return {
        "date_min": nights[0] if nights else None,
        "date_max": nights[-1] if nights else None,
        "n_days": len(nights),
        "n_games": len(set(games or [])),
        "too_short": len(nights) < 14,
        "nights": nights,
        "TOO_SHORT_IDEA56": len(nights) < 14,
    }


def main():
    m114 = load_exp114()
    rows = m114.load_round_universe()
    c1 = m114.index_c1_and_placed()
    requote_idx = m114.index_requote()
    requote_all = load_requote_all()

    built = []
    for r in rows:
        legs, qts, src = None, None, None
        if r["src"] == "c1":
            legs, qts, src = m114.legs_from_c1(r["rfq"], c1)
        if r["src"] == "market_scout":
            d = requote_idx.get(r["rfq"])
            if d:
                legs = d.get("legs")
                qts = d.get("ts_pt") or d.get("ts_rfq") or (r["ms"] or {}).get("ts")
                src = "requote_log"
            else:
                src = "ms_summary_only"
                legs = None
        feats, missing = (None, ["no_legs"]) if not legs else m114.features_from_legs(legs, r["n_legs"], qts, r["day"])
        fa_raw = r["fee_adj_pct_raw"]
        complete = bool(feats and feats.get("min_ask") is not None and feats.get("hours_to_first") is not None and fa_raw is not None and r["posted"] and r["posted"] > 0)
        built.append({
            **{k: r[k] for k in ("rfq", "day", "n_legs", "posted", "pct", "src", "win")},
            "fee_adj_pct_raw": fa_raw, "leg_src": src, "missing": missing or [],
            "complete": complete, "qts": qts, "ms": r.get("ms"), "drow": r.get("drow"),
            "features": feats,
        })

    headline = [r for r in built if r["win"] in ("primary_nov06_27", "one_look_nov30_dec01")]
    missing_rounds = [r for r in headline if not r["complete"]]

    # Maps from all requote dict legs, kept with timestamps so we only
    # reuse a neighbor row within 10 minutes of the target quote time.
    MAP_WINDOW_SEC = 10 * 60
    side_hist, tip_hist, ask_hist, game_tip_hist = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
    for rid, lst in requote_all.items():
        for d in lst:
            ts = parse_dt(d.get("ts_pt") or d.get("ts_rfq"))
            for rec in tickers_from_legs(d.get("legs")):
                t = rec.get("ticker")
                if not t:
                    continue
                if rec.get("side"):
                    side_hist[t].append((ts, rec["side"], rid))
                if rec.get("ask") is not None:
                    ask_hist[t].append((ts, rec["ask"], rid))
                if rec.get("tip"):
                    tip_hist[t].append((ts, rec["tip"], rid))
                    parts = t.split("-")
                    if len(parts) >= 2:
                        game_tip_hist[parts[1]].append((ts, rec["tip"], rid))

    def nearest(hist, key, qpt):
        xs = hist.get(key) or []
        best = None
        for ts, val, rid in xs:
            if ts is None or qpt is None:
                continue
            dtsec = abs((ts - qpt).total_seconds())
            if dtsec <= MAP_WINDOW_SEC and (best is None or dtsec < best[0]):
                best = (dtsec, val, rid, ts)
        return best

    recoveries = []
    n_full = n_partial = n_none = 0
    candle_fetches = 0
    for r in missing_rounds:
        rid = r["rfq"]
        qts = r.get("qts") or (r.get("ms") or {}).get("ts") or (r.get("drow") or {}).get("ts")
        # pull tickers from every requote row + c1
        collected = []
        for d in requote_all.get(rid, []):
            recs = tickers_from_legs(d.get("legs"))
            if recs:
                collected.append((d.get("ts_pt") or d.get("ts_rfq") or qts, recs, "requote"))
            if not qts:
                qts = d.get("ts_pt") or d.get("ts_rfq")
        if rid in c1:
            x = c1[rid]
            tick = (x.get("legs") or {}).get("tickers") if isinstance(x.get("legs"), dict) else None
            if tick:
                recs = [{"ticker": t, "side": s, "ask": None, "tip": None, "src": "c1_tickers"} for t, s in tick]
                collected.append((x.get("rfq_at_pt") or qts, recs, "c1"))
            # declined receipt / legs file
            for f in x.get("files") or []:
                p = ROOT / f
                if p.exists() and f.endswith(".json"):
                    try:
                        obj = json.loads(p.read_text())
                    except Exception:
                        obj = None
                    if obj and isinstance(obj.get("legs"), list) and obj["legs"] and isinstance(obj["legs"][0], dict):
                        recs = tickers_from_legs(obj["legs"])
                        collected.append((obj.get("rfq_at_pt") or obj.get("placed_at_pt") or qts, recs, f"file:{f}"))
                    # pointer at legs_file
                    lf = obj.get("legs_file") if isinstance(obj, dict) else None
                    if lf:
                        lo = None
                        try:
                            lo = json.loads((ROOT / lf).read_text())
                        except Exception:
                            lo = None
                        legs = lo if isinstance(lo, list) else (lo.get("legs") if isinstance(lo, dict) else None)
                        if legs and isinstance(legs[0], dict):
                            recs = tickers_from_legs(legs)
                            collected.append((obj.get("rfq_at_pt") or qts, recs, f"legs_file:{lf}"))
        # prefer the richest collected set (most asks, then most tickers)
        def score(item):
            recs = item[1]
            return (sum(1 for z in recs if z.get("ask") is not None), len(recs), sum(1 for z in recs if z.get("tip")))
        collected.sort(key=score, reverse=True)
        recs = collected[0][1] if collected else []
        recs_src = collected[0][2] if collected else None
        if collected and collected[0][0]:
            qts = collected[0][0]
        quote_pt = parse_dt(qts)

        # fill side/tip/ask from same-ticker neighbor rows within 10 minutes
        for z in recs:
            t = z.get("ticker")
            if not z.get("side"):
                hit = nearest(side_hist, t, quote_pt)
                if hit:
                    z["side"] = hit[1]
                    z["side_from"] = f"neighbor_rfq_{hit[2][:8]}_dt{int(hit[0])}s"
            if z.get("ask") is None:
                hit = nearest(ask_hist, t, quote_pt)
                if hit:
                    z["ask"] = hit[1]
                    z["ask_from"] = f"neighbor_rfq_{hit[2][:8]}_dt{int(hit[0])}s"
            if not z.get("tip"):
                hit = nearest(tip_hist, t, quote_pt)
                if not hit and t:
                    parts = t.split("-")
                    if len(parts) >= 2:
                        hit = nearest(game_tip_hist, parts[1], quote_pt)
                if hit:
                    z["tip"] = hit[1]
                    z["tip_from"] = f"neighbor_or_game_dt{int(hit[0])}s"

        # Path 1/2: already have asks + tips?
        n = len(recs)
        n_ask = sum(1 for z in recs if z.get("ask") is not None)
        n_side = sum(1 for z in recs if z.get("side"))
        tips_parsed = [parse_kickoff_extended(z.get("tip"), r["day"]) for z in recs]
        n_tip = sum(1 for t in tips_parsed if t is not None)
        hours = None
        if quote_pt is not None and any(tips_parsed):
            first = min(t for t in tips_parsed if t is not None)
            hours = (first - quote_pt).total_seconds() / 3600.0

        path = None
        min_ask = None
        candle_detail = None
        reason_short = None
        if n and n_ask == n and hours is not None:
            path = "requote_or_file_with_extended_tip_parse"
            min_ask = min(z["ask"] for z in recs)
            status = "FULL"
        elif n and n_ask == n and hours is None:
            # have asks, need hours via candles? hours need event start, not candles.
            # try anyway later if we get tips from market objects? skip — not candles.
            path = "asks_present_hours_still_missing"
            min_ask = min(z["ask"] for z in recs)
            status = "PARTIAL"
            reason_short = "has_asks_no_parseable_event_start"
        # Independent Exp 73 candle pass (always, when ticker+ts exist)
        candle_independent = None
        if recs and quote_pt:
            crows = []
            for z in recs:
                side = z.get("side") or "yes"
                assumed = z.get("side") is None
                c = candle_ask(z["ticker"], side, quote_pt)
                c["assumed_yes_side"] = assumed
                crows.append(c)
                candle_fetches += 1
            n_found = sum(1 for c in crows if c.get("found"))
            n_assumed = sum(1 for c in crows if c.get("assumed_yes_side"))
            candle_asks = [c["ask"] for c in crows if c.get("found")]
            if n_found == n and hours is not None and n_assumed == 0:
                cstatus = "FULL"
            elif n_found == n and hours is not None:
                cstatus = "PARTIAL_SIDE_ASSUMED"
            elif n_found == n:
                cstatus = "PARTIAL_HOURS_MISSING"
            elif n_found > 0:
                cstatus = "PARTIAL_INCOMPLETE"
            else:
                cstatus = "NONE_FOUND"
            candle_independent = {
                "status": cstatus, "n": n, "n_found": n_found, "n_assumed_yes": n_assumed,
                "min_ask": (min(candle_asks) if candle_asks else None),
            }
            candle_detail = candle_independent

        if n and n_ask == n and hours is not None:
            pass  # already FULL from requote/file/neighbor
        elif candle_independent and candle_independent["status"] == "FULL":
            path = "exp73_candles"
            min_ask = candle_independent["min_ask"]
            status = "FULL"
        elif candle_independent and candle_independent["status"] == "PARTIAL_SIDE_ASSUMED":
            path = "exp73_candles_side_assumed_yes"
            min_ask = candle_independent["min_ask"]
            status = "PARTIAL"
            reason_short = "candle_asks_ok_but_side_unconfirmed"
        elif candle_independent and candle_independent["status"] == "PARTIAL_HOURS_MISSING":
            path = "exp73_candles_asks_only"
            min_ask = candle_independent["min_ask"]
            status = "PARTIAL"
            reason_short = "candle_asks_ok_hours_missing"
        elif candle_independent and candle_independent["status"] == "PARTIAL_INCOMPLETE":
            path = "exp73_candles_incomplete"
            status = "PARTIAL"
            reason_short = f"candles_found_{candle_independent['n_found']}_of_{n}"
        elif candle_independent and candle_independent["status"] == "NONE_FOUND":
            path = "exp73_candles_none_found"
            status = "NOT_RECOVERABLE"
            reason_short = "no_candle_in_30min_window"
        else:
            status = "NOT_RECOVERABLE"
            path = "no_tickers_or_no_quote_ts"
            reason_short = "no_tickers" if not recs else "no_quote_ts"

        if status == "FULL":
            n_full += 1
        elif status == "PARTIAL":
            n_partial += 1
        else:
            n_none += 1

        recoveries.append({
            "rfq": rid, "day": r["day"], "tag": (r.get("ms") or {}).get("tag"),
            "src": r["src"], "leg_src_exp114": r["leg_src"],
            "missing_exp114": r["missing"], "n_legs_declared": r["n_legs"],
            "posted": r["posted"], "pct": r["pct"], "fee_adj_pct_raw": r["fee_adj_pct_raw"],
            "quote_ts": qts, "n_tickers": n, "n_with_ask_before_candles": n_ask,
            "n_with_side": n_side, "n_tips_parsed": n_tip,
            "min_ask_recovered": min_ask, "hours_to_first_recovered": hours,
            "recovery_path": path, "status": status, "reason": reason_short,
            "ticker_source": recs_src, "candle": candle_detail,
            "candle_independent": candle_independent,
            "tickers": [z.get("ticker") for z in recs],
        })

    # Reject a "recovery" that used a legs file / ticker list whose size or
    # implied posted multiple does not match the round (e.g. the Nov 27
    # declined T400 36-leg RFQ pointing at the later 68-leg placed T400).
    for x in recoveries:
        declared = x.get("n_legs_declared")
        n_t = x.get("n_tickers")
        posted = x.get("posted")
        src = x.get("ticker_source") or ""
        if declared and n_t and src.startswith("legs_file") and abs(n_t - declared) >= 5:
            x["status"] = "NOT_RECOVERABLE"
            x["recovery_path"] = "wrong_legs_file_n_mismatch"
            x["reason"] = f"ticker/legs list has {n_t} legs but the RFQ is declared {declared}; refusing to borrow that file"
            x["min_ask_recovered"] = None
            x["hours_to_first_recovered"] = None
            if x.get("candle_independent"):
                x["candle_independent"]["status"] = "INVALID_WRONG_TICKER_SET"
                x["candle_independent"]["note"] = x["reason"]

    # How many of 30 are fully recoverable (features Exp 114 needed)?
    # Also split by path
    by_status = Counter(x["status"] for x in recoveries)
    by_path = Counter(x["recovery_path"] for x in recoveries)
    n_candle_full = sum(1 for x in recoveries if (x.get("candle_independent") or {}).get("status") == "FULL")
    n_candle_partial = sum(1 for x in recoveries if str((x.get("candle_independent") or {}).get("status") or "").startswith("PARTIAL"))
    n_parse_full = sum(1 for x in recoveries if x["status"] == "FULL" and x["recovery_path"] == "requote_or_file_with_extended_tip_parse")
    n_ticker_ts = sum(1 for x in recoveries if x["n_tickers"] and x["quote_ts"])
    games = []
    for x in recoveries:
        for t in x.get("tickers") or []:
            parts = (t or "").split("-")
            if len(parts) >= 2:
                games.append(parts[1])
    games_full = []
    for x in recoveries:
        if x["status"] != "FULL":
            continue
        for t in x.get("tickers") or []:
            parts = (t or "").split("-")
            if len(parts) >= 2:
                games_full.append(parts[1])

    i56 = holdout([x["day"] for x in recoveries], games)
    i56_full = holdout([x["day"] for x in recoveries if x["status"] == "FULL"], games_full)

    payload = {
        "exp": 116,
        "idea": "IDEA-155",
        "title": "Extend Exp 110 receipt spec with RFQ fields; candle-backfill 30 Exp 114 missing rounds",
        "prereg": "exploratory/unregistered; declared in this script's docstring before scoring",
        "generated_at_pt": dt.datetime.now(PT).isoformat(),
        "spec_extended": str(SPEC.relative_to(ROOT)),
        "n_headline_rounds": len(headline),
        "n_missing_exp114": len(missing_rounds),
        "exp114_missing_hist": dict(Counter(m for r in missing_rounds for m in r["missing"])),
        "n_with_ticker_and_timestamp": n_ticker_ts,
        "n_fully_recoverable": n_full,
        "n_partial": n_partial,
        "n_not_recoverable": n_none,
        "n_fully_recoverable_from_extended_tip_parse_or_file": n_parse_full,
        "n_fully_recoverable_from_exp73_candles": n_candle_full,
        "n_partial_from_exp73_candles": n_candle_partial,
        "neighbor_ask_window_sec": 600,
        "by_status": dict(by_status),
        "by_path": dict(by_path),
        "idea56_missing_rounds": i56,
        "idea56_fully_recovered": i56_full,
        "recoveries": recoveries,
        "do_not_change_live_tools": True,
        "verdict": None,
        "confidence": None,
        "verdict_reason": None,
    }
    # Verdict is about recoverability, not a betting rule.
    payload["verdict"] = "RECOVERABLE_COUNT_REPORTED"
    payload["confidence"] = "high"
    payload["verdict_reason"] = (
        f"Of the 30 Exp 114 missing-feature rounds, {n_full} are fully recoverable on any path "
        f"({n_parse_full} from requote/file/neighbor-row asks within 10 min + extended tip parse; "
        f"{n_candle_full} fully recoverable from Exp 73 candles alone, {n_candle_partial} candle-partial). "
        f"{n_partial} partial on the best path, {n_none} not recoverable. "
        f"{n_ticker_ts}/30 have ticker + timestamp (the candle precondition). "
        f"IDEA-56 on the 30: date_min={i56['date_min']}, date_max={i56['date_max']}, "
        f"n_days={i56['n_days']}, n_games={i56['n_games']}, "
        f"{'TOO SHORT' if i56['too_short'] else 'n_days>=14'}. No live tool change."
    )
    OUT.write_text(json.dumps(payload, indent=2, default=str))
    print("EXPERIMENT 116 IDEA-155")
    print("missing", len(missing_rounds), "full", n_full, "partial", n_partial, "none", n_none)
    print("parse_full", n_parse_full, "candle_full", n_candle_full, "ticker+ts", n_ticker_ts)
    print("by_path", dict(by_path))
    print("IDEA-56", i56)
    print(payload["verdict_reason"])
    print("wrote", OUT)


if __name__ == "__main__":
    main()
