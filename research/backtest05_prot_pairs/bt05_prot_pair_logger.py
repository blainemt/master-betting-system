#!/usr/bin/env python3
"""
DRAFT ONLY — DO NOT RUN OR SCHEDULE UNTIL BLAINE APPROVES OPTION 1 vs OPTION 2.

Action Inbox Row 8(c) / Backtest 05 — Standalone Read-Only NBA *PROT vs Regular Pair Logger.

Revision v2 (addresses Claude's Dec 26 Logger review):
1. Keeps Protected quotes even when the regular twin request fails (each side is fetched and
   persisted to quotes_raw_*.jsonl immediately upon arrival).
2. Saves scheduled_start_utc, sched_fetched_at_utc, kalshi_game_code, espn_event_id, matchup,
   espn_status, mins_to_sched, ge_60m_pre_sched, and in_t60_window on EVERY market record in
   quotes_raw_*.jsonl (not only completed pairs).
3. Matches pairs on ticker and numeric strike (floor_strike preferred, subtitle N+ -> N-0.5
   fallback), NOT exact title/subtitle wording. Any wording difference (e.g. "(Protected)")
   is logged (wording_diff=True, both subtitles saved) without dropping the pair.
4. Optional pre-game windowing: by default records only from 180 min (3h) before each game
   until scheduled start (override with --record-all-hours or --pre-game-window-min).
   Skips Kalshi polling entirely when ESPN schedule is loaded and no game is in window.
5. Retries transient HTTP/network failures (429/5xx/URLError/timeout) up to 2 times with
   short exponential backoff (never retries 400/401/403/404).

Design guarantees:
- Completely separate from recorder/kalshi_alt.py and all live processes.
- Public unauthenticated HTTP GET requests ONLY (Kalshi public trade-api/v2 + ESPN public NBA scoreboard).
- Zero auth, zero API keys, zero betting/execution, zero writes outside its own output folder.
- Never opens or touches master.db, pm.db, snapshots.db, -wal/-shm, :8787, or any live model/code.

Paired series (ALL listed open/active markets per series — NOT a watchlist):
  1. KXNBAPTSPROT <-> KXNBAPTS   (points)
  2. KXNBAREBPROT <-> KXNBAREB   (rebounds)
  3. KXNBAASTPROT <-> KXNBAAST   (assists)
  4. KXNBA3PTPROT <-> KXNBA3PT   (made 3-pointers)
  5. KXNBAPRAPROT <-> KXNBAPRA   (points+rebounds+assists)
Blocks (KXNBABLKPROT) and steals (KXNBASTLPROT) are intentionally excluded until regular twins exist.

Row 8 check requirements implemented:
- Records exact UTC receive timestamp (received_at_utc) for every quote response.
- Fetches each PROT series and its regular twin back-to-back in separate calls, computes
  pair_fetch_gap_sec = abs(prot_received_at_utc - reg_received_at_utc), reports gap stats per cycle,
  and drops pairs with pair_fetch_gap_sec > 120.0 (2 minutes) from the clean paired CSV
  (raw JSONL retains everything for auditability).
- Fetches and stores scheduled_start_utc as known at snapshot time (plus sched_fetched_at_utc) on
  every raw market record and every pair row, never relying on Kalshi expected_expiration_time.
- Uses cursor pagination to record every listed open/active market in each series (within window).
- Flags ge_60m_pre_sched (>= 60 min before scheduled_start_utc) and in_t60_window
  (60 <= mins_to_sched <= 75) on both raw and paired rows.

Accepted Row 8(a) grading rule & Claude grader note (for separate post-game grader, NOT live polling):
- A Protected leg whose player plays only the first half and misses the line settles at its pre-tip
  fair price (conditional on missing; NOT a neutral void). Grade those at actual
  settlement_value_dollars and keep them in the price test.
- Report cancelled games and players who never entered separately.
- GRADER DEDUP RULE: Use the LAST snapshot at least 60 minutes before scheduled_start_utc per market.
  The in_t60_window flag can mark several snapshots of the same market, so counting every flagged
  row would inflate the sample.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

KALSHI_BASE = "https://api.elections.kalshi.com/trade-api/v2"
ESPN_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"

# Exactly the 5 paired NBA series. Blocks/steals excluded until regular twins exist.
PAIRED_SERIES: tuple[tuple[str, str, str], ...] = (
    ("KXNBAPTSPROT", "KXNBAPTS", "player_points"),
    ("KXNBAREBPROT", "KXNBAREB", "player_rebounds"),
    ("KXNBAASTPROT", "KXNBAAST", "player_assists"),
    ("KXNBA3PTPROT", "KXNBA3PT", "player_threes"),
    ("KXNBAPRAPROT", "KXNBAPRA", "player_points_rebounds_assists"),
)

MAX_PAIR_GAP_SEC = 120.0
DEFAULT_OUT_DIR = Path("/workspace/master-betting/research/backtest05_prot_pairs/data")
DEFAULT_INTERVAL_SEC = 300
DEFAULT_SCHED_TTL_SEC = 600
DEFAULT_PRE_GAME_WINDOW_MIN = 180.0
DEFAULT_RETRIES = 2
RETRYABLE_HTTP_CODES = frozenset({429, 500, 502, 503, 504})
USER_AGENT = "bt05-readonly-prot-pair-logger/1.1 (public-read-only)"

ET = ZoneInfo("America/New_York")
ABBR_MAP = {
    "GS": "GSW",
    "SA": "SAS",
    "NO": "NOP",
    "UTAH": "UTA",
    "WSH": "WAS",
    "PHX": "PHX",
    "NY": "NYK",
    "CHA": "CHA",
}

PAIR_CSV_COLUMNS = [
    "cycle_id",
    "stat_type",
    "prot_series",
    "reg_series",
    "kalshi_game_code",
    "espn_event_id",
    "matchup",
    "scheduled_start_utc",
    "sched_fetched_at_utc",
    "prot_ticker",
    "reg_ticker",
    "player_label",
    "threshold",
    "line",
    "prot_floor_strike",
    "reg_floor_strike",
    "strike_match_basis",
    "yes_sub_title",
    "prot_yes_sub_title",
    "reg_yes_sub_title",
    "wording_diff",
    "prot_yes_bid",
    "prot_yes_ask",
    "prot_yes_bid_size",
    "prot_yes_ask_size",
    "prot_no_bid",
    "prot_no_ask",
    "prot_last_price",
    "reg_yes_bid",
    "reg_yes_ask",
    "reg_yes_bid_size",
    "reg_yes_ask_size",
    "reg_no_bid",
    "reg_no_ask",
    "reg_last_price",
    "ask_basis_prot_minus_reg",
    "prot_received_at_utc",
    "reg_received_at_utc",
    "pair_fetch_gap_sec",
    "prot_mins_to_sched",
    "reg_mins_to_sched",
    "ge_60m_pre_sched",
    "in_t60_window",
    "prot_status",
    "reg_status",
    "prot_expected_exp_utc",
    "reg_expected_exp_utc",
]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_iso_utc(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except Exception:
        return None


def norm_abbr(abbr: str | None) -> str:
    a = (abbr or "").upper().strip()
    return ABBR_MAP.get(a, a)


def http_get_json(
    url: str,
    timeout: float = 20.0,
    retries: int = DEFAULT_RETRIES,
    backoff_sec: float = 1.0,
) -> tuple[dict[str, Any], str, str, float]:
    """Read-only public GET with transient retries. Returns (payload, requested_at_utc, received_at_utc, latency_ms)."""
    last_exc: Exception | None = None
    attempts = max(1, retries + 1)
    for attempt in range(attempts):
        req = Request(url, method="GET", headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        t0 = time.monotonic()
        requested_at = iso_utc(utc_now())
        try:
            with urlopen(req, timeout=timeout) as resp:
                body = resp.read()
            received_at = iso_utc(utc_now())
            latency_ms = round((time.monotonic() - t0) * 1000.0, 2)
            return json.loads(body.decode("utf-8")), requested_at, received_at, latency_ms
        except HTTPError as ex:
            last_exc = ex
            if ex.code not in RETRYABLE_HTTP_CODES or attempt >= attempts - 1:
                raise
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as ex:
            last_exc = ex
            if attempt >= attempts - 1:
                raise
        if backoff_sec > 0:
            time.sleep(backoff_sec * (2 ** attempt))
    assert last_exc is not None
    raise last_exc


def num_dollars(m: dict[str, Any], key: str) -> float | None:
    val = m.get(f"{key}_dollars")
    if val is not None:
        return float(val)
    val = m.get(key)
    return float(val) / 100.0 if val is not None else None


def num_size(m: dict[str, Any], key: str) -> float | None:
    val = m.get(f"{key}_fp", m.get(key))
    return float(val) if val is not None else None


def parse_prop_subtitle(sub: str) -> tuple[str, float | None, float | None]:
    match = re.match(r"(.+?):\s*(\d+(?:\.\d+)?)\+", sub or "")
    if not match:
        return "", None, None
    threshold = float(match.group(2))
    return match.group(1).strip(), threshold, threshold - 0.5


def resolve_strike_line(market: dict[str, Any], fallback_sub: str = "") -> tuple[float | None, str]:
    """Return canonical strike line (floor_strike = N - 0.5 for N+ props) and source tag."""
    fs = market.get("floor_strike")
    if fs is not None and fs != "":
        try:
            return float(fs), "floor_strike"
        except (TypeError, ValueError):
            pass
    _player, _threshold, line = parse_prop_subtitle(fallback_sub)
    if line is not None:
        return line, "subtitle_line"
    return None, "missing"


def extract_game_code(ticker: str) -> str:
    parts = ticker.split("-")
    return parts[1] if len(parts) >= 3 else ""


def reg_ticker_from_prot(prot_ticker: str, prot_series: str, reg_series: str) -> str:
    prefix = prot_series + "-"
    if not prot_ticker.startswith(prefix):
        return ""
    return reg_series + "-" + prot_ticker[len(prefix):]


def schedule_fields_for_market(
    ticker: str,
    received_at_utc: str,
    schedule: dict[str, dict[str, Any]],
    sched_fetched_at_utc: str | None = None,
) -> dict[str, Any]:
    """Compute scheduled-start metadata for a single market quote."""
    game_code = extract_game_code(ticker)
    sr = schedule.get(game_code)
    sched_utc = sr["scheduled_start_utc"] if sr else ""
    sched_fetched = (sr.get("sched_fetched_at_utc") if sr else "") or (sched_fetched_at_utc or "")
    dt_recv = parse_iso_utc(received_at_utc)
    dt_sched = parse_iso_utc(sched_utc)
    mins_to_sched = round((dt_sched - dt_recv).total_seconds() / 60.0, 2) if (dt_sched and dt_recv) else None
    ge_60 = bool(mins_to_sched is not None and mins_to_sched >= 60.0)
    in_t60 = bool(mins_to_sched is not None and 60.0 <= mins_to_sched <= 75.0)
    return {
        "kalshi_game_code": game_code,
        "espn_event_id": sr["espn_event_id"] if sr else "",
        "matchup": sr["matchup"] if sr else "",
        "scheduled_start_utc": sched_utc,
        "sched_fetched_at_utc": sched_fetched,
        "espn_status": sr.get("espn_status", "") if sr else "",
        "mins_to_sched": mins_to_sched,
        "ge_60m_pre_sched": ge_60,
        "in_t60_window": in_t60,
    }


def build_raw_market_record(
    ticker: str,
    w: dict[str, Any],
    schedule: dict[str, dict[str, Any]],
    sched_fetched_at_utc: str | None = None,
) -> dict[str, Any]:
    """Serialize one raw market quote with its scheduled-start metadata attached."""
    m = w["market"]
    rec: dict[str, Any] = {
        "ticker": ticker,
        "event_ticker": w["event_ticker"],
    }
    rec.update(schedule_fields_for_market(ticker, w["received_at_utc"], schedule, sched_fetched_at_utc))
    rec.update({
        "requested_at_utc": w["requested_at_utc"],
        "received_at_utc": w["received_at_utc"],
        "http_latency_ms": w["http_latency_ms"],
        "status": m.get("status"),
        "yes_sub_title": m.get("yes_sub_title"),
        "title": m.get("title"),
        "floor_strike": m.get("floor_strike"),
        "strike_type": m.get("strike_type"),
        "yes_bid_dollars": m.get("yes_bid_dollars"),
        "yes_ask_dollars": m.get("yes_ask_dollars"),
        "yes_bid_size_fp": m.get("yes_bid_size_fp"),
        "yes_ask_size_fp": m.get("yes_ask_size_fp"),
        "no_bid_dollars": m.get("no_bid_dollars"),
        "no_ask_dollars": m.get("no_ask_dollars"),
        "last_price_dollars": m.get("last_price_dollars"),
        "expected_expiration_time": m.get("expected_expiration_time"),
    })
    return rec


def games_in_window(
    schedule: dict[str, dict[str, Any]],
    ref_dt: datetime,
    pre_game_window_min: float,
    early_pad_min: float = 2.0,
    late_pad_min: float = 1.0,
) -> tuple[list[str], float | None]:
    """Return (game_codes near/inside [0, pre_game_window_min], nearest upcoming mins_to_sched)."""
    active: list[str] = []
    upcoming: list[float] = []
    for gc, sr in schedule.items():
        dt_sched = parse_iso_utc(sr.get("scheduled_start_utc"))
        if not dt_sched:
            continue
        mins = (dt_sched - ref_dt).total_seconds() / 60.0
        if mins >= -late_pad_min:
            upcoming.append(mins)
        if -late_pad_min <= mins <= pre_game_window_min + early_pad_min:
            active.append(gc)
    nearest = round(min(upcoming), 2) if upcoming else None
    return sorted(active), nearest


def filter_markets_by_window(
    markets: dict[str, dict[str, Any]],
    schedule: dict[str, dict[str, Any]],
    pre_game_window_min: float | None,
) -> tuple[dict[str, dict[str, Any]], int, int]:
    """
    Keep markets with 0 <= mins_to_sched <= pre_game_window_min.
    If pre_game_window_min is None or schedule is empty, keep all markets.
    Markets whose game_code is absent from a non-empty schedule are kept for safety
    (flagged via n_unscheduled_kept) so an unmapped abbr never drops live quotes.
    """
    if pre_game_window_min is None or not schedule:
        return markets, 0, 0
    kept: dict[str, dict[str, Any]] = {}
    filtered_out = 0
    unscheduled_kept = 0
    for tk, w in markets.items():
        gc = extract_game_code(tk)
        sr = schedule.get(gc)
        if not sr:
            kept[tk] = w
            unscheduled_kept += 1
            continue
        dt_sched = parse_iso_utc(sr.get("scheduled_start_utc"))
        dt_recv = parse_iso_utc(w.get("received_at_utc"))
        if not dt_sched or not dt_recv:
            kept[tk] = w
            unscheduled_kept += 1
            continue
        mins = (dt_sched - dt_recv).total_seconds() / 60.0
        if 0.0 <= mins <= pre_game_window_min:
            kept[tk] = w
        else:
            filtered_out += 1
    return kept, filtered_out, unscheduled_kept


def fetch_espn_schedule(
    dates_yyyymmdd: list[str],
    get_json: Callable[[str], tuple[dict[str, Any], str, str, float]] = http_get_json,
) -> tuple[dict[str, dict[str, Any]], str]:
    """Fetch public ESPN NBA scoreboard for given ET dates, indexed by kalshi_game_code."""
    sched: dict[str, dict[str, Any]] = {}
    fetched_at = iso_utc(utc_now())
    for d in dates_yyyymmdd:
        url = f"{ESPN_SCOREBOARD}?dates={d}"
        data, _req_at, recv_at, _lat = get_json(url)
        fetched_at = recv_at
        for ev in data.get("events", []) or []:
            eid = str(ev.get("id") or "")
            comps = (ev.get("competitions") or [{}])[0].get("competitors") or []
            home = next((c for c in comps if c.get("homeAway") == "home"), None)
            away = next((c for c in comps if c.get("homeAway") == "away"), None)
            if not home or not away:
                continue
            h_ab = norm_abbr(home.get("team", {}).get("abbreviation"))
            a_ab = norm_abbr(away.get("team", {}).get("abbreviation"))
            dt_sched = parse_iso_utc(ev.get("date"))
            if not dt_sched:
                continue
            et_date = dt_sched.astimezone(ET)
            game_code = et_date.strftime("%y%b%d").upper() + a_ab + h_ab
            sched[game_code] = {
                "espn_event_id": eid,
                "kalshi_game_code": game_code,
                "matchup": f"{a_ab}@{h_ab}",
                "scheduled_start_utc": dt_sched.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "sched_fetched_at_utc": recv_at,
                "espn_status": (ev.get("status") or {}).get("type", {}).get("name", ""),
            }
    return sched, fetched_at


def fetch_series_open_markets(
    series_ticker: str,
    get_json: Callable[[str], tuple[dict[str, Any], str, str, float]] = http_get_json,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Paginate ALL open/active markets for one Kalshi series. Returns (markets_by_ticker, pages_meta)."""
    markets: dict[str, dict[str, Any]] = {}
    pages_meta: list[dict[str, Any]] = []
    cursor = ""
    while True:
        params: dict[str, Any] = {
            "series_ticker": series_ticker,
            "status": "open",
            "with_nested_markets": "true",
            "limit": 200,
        }
        if cursor:
            params["cursor"] = cursor
        url = f"{KALSHI_BASE}/events?{urlencode(params)}"
        data, req_at, recv_at, lat_ms = get_json(url)
        page_markets = 0
        for ev in data.get("events", []) or []:
            ev_ticker = ev.get("event_ticker", "")
            for m in ev.get("markets", []) or []:
                if m.get("status") not in ("open", "active"):
                    continue
                tk = m.get("ticker")
                if not tk:
                    continue
                markets[tk] = {
                    "market": m,
                    "event_ticker": ev_ticker,
                    "requested_at_utc": req_at,
                    "received_at_utc": recv_at,
                    "http_latency_ms": lat_ms,
                }
                page_markets += 1
        pages_meta.append({
            "series_ticker": series_ticker,
            "cursor": cursor,
            "requested_at_utc": req_at,
            "received_at_utc": recv_at,
            "http_latency_ms": lat_ms,
            "n_events": len(data.get("events", []) or []),
            "n_open_markets": page_markets,
        })
        cursor = data.get("cursor") or ""
        if not cursor:
            break
    return markets, pages_meta


def build_pairs_for_stat(
    cycle_id: str,
    prot_series: str,
    reg_series: str,
    stat_type: str,
    prot_markets: dict[str, dict[str, Any]],
    reg_markets: dict[str, dict[str, Any]],
    schedule: dict[str, dict[str, Any]],
    max_gap_sec: float = MAX_PAIR_GAP_SEC,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Pair PROT and regular markets on ticker + numeric strike (NOT exact wording).
    Enforce receive-time gap <= max_gap_sec, log any wording differences, attach scheduled start.
    """
    kept: list[dict[str, Any]] = []
    dropped_gap = 0
    unpaired_prot = 0
    matched_reg: set[str] = set()
    mismatch_strike = 0
    wording_diff_count = 0
    missing_strike_count = 0
    missing_sched = 0
    gaps: list[float] = []

    for prot_tk, p_wrap in sorted(prot_markets.items()):
        reg_tk = reg_ticker_from_prot(prot_tk, prot_series, reg_series)
        r_wrap = reg_markets.get(reg_tk)
        if not r_wrap:
            unpaired_prot += 1
            continue
        matched_reg.add(reg_tk)

        pm = p_wrap["market"]
        rm = r_wrap["market"]
        p_sub = (pm.get("yes_sub_title") or pm.get("title") or "").strip()
        r_sub = (rm.get("yes_sub_title") or rm.get("title") or "").strip()

        p_line, p_src = resolve_strike_line(pm, p_sub)
        r_line, r_src = resolve_strike_line(rm, r_sub)
        if p_line is not None and r_line is not None:
            if abs(p_line - r_line) > 1e-6:
                mismatch_strike += 1
                continue
            strike_match_basis = p_src if p_src == r_src else "mixed"
        elif p_line is not None or r_line is not None:
            missing_strike_count += 1
            strike_match_basis = "missing_one"
        else:
            missing_strike_count += 1
            strike_match_basis = "ticker_only"

        wording_diff = bool(p_sub and r_sub and p_sub != r_sub)
        if wording_diff:
            wording_diff_count += 1

        dt_p = parse_iso_utc(p_wrap["received_at_utc"])
        dt_r = parse_iso_utc(r_wrap["received_at_utc"])
        if not dt_p or not dt_r:
            dropped_gap += 1
            continue
        gap_sec = round(abs((dt_p - dt_r).total_seconds()), 3)
        gaps.append(gap_sec)
        if gap_sec > max_gap_sec:
            dropped_gap += 1
            continue

        game_code = extract_game_code(prot_tk)
        sr = schedule.get(game_code)
        sched_utc = sr["scheduled_start_utc"] if sr else ""
        sched_fetched_utc = sr["sched_fetched_at_utc"] if sr else ""
        if not sr:
            missing_sched += 1
        dt_sched = parse_iso_utc(sched_utc)
        prot_mins = round((dt_sched - dt_p).total_seconds() / 60.0, 2) if dt_sched else None
        reg_mins = round((dt_sched - dt_r).total_seconds() / 60.0, 2) if dt_sched else None
        ge_60 = bool(prot_mins is not None and prot_mins >= 60.0 and reg_mins is not None and reg_mins >= 60.0)
        in_t60 = bool(prot_mins is not None and 60.0 <= prot_mins <= 75.0 and reg_mins is not None and reg_mins >= 60.0)

        p_ask = num_dollars(pm, "yes_ask")
        r_ask = num_dollars(rm, "yes_ask")
        basis = round(p_ask - r_ask, 4) if (p_ask is not None and r_ask is not None) else None
        player_label, parsed_thresh, _parsed_line = parse_prop_subtitle(p_sub or r_sub)
        line = p_line if p_line is not None else r_line
        threshold = parsed_thresh if parsed_thresh is not None else (round(line + 0.5, 4) if line is not None else None)

        kept.append({
            "cycle_id": cycle_id,
            "stat_type": stat_type,
            "prot_series": prot_series,
            "reg_series": reg_series,
            "kalshi_game_code": game_code,
            "espn_event_id": sr["espn_event_id"] if sr else "",
            "matchup": sr["matchup"] if sr else "",
            "scheduled_start_utc": sched_utc,
            "sched_fetched_at_utc": sched_fetched_utc,
            "prot_ticker": prot_tk,
            "reg_ticker": reg_tk,
            "player_label": player_label,
            "threshold": threshold,
            "line": line,
            "prot_floor_strike": pm.get("floor_strike"),
            "reg_floor_strike": rm.get("floor_strike"),
            "strike_match_basis": strike_match_basis,
            "yes_sub_title": p_sub,
            "prot_yes_sub_title": p_sub,
            "reg_yes_sub_title": r_sub,
            "wording_diff": wording_diff,
            "prot_yes_bid": num_dollars(pm, "yes_bid"),
            "prot_yes_ask": p_ask,
            "prot_yes_bid_size": num_size(pm, "yes_bid_size"),
            "prot_yes_ask_size": num_size(pm, "yes_ask_size"),
            "prot_no_bid": num_dollars(pm, "no_bid"),
            "prot_no_ask": num_dollars(pm, "no_ask"),
            "prot_last_price": num_dollars(pm, "last_price"),
            "reg_yes_bid": num_dollars(rm, "yes_bid"),
            "reg_yes_ask": r_ask,
            "reg_yes_bid_size": num_size(rm, "yes_bid_size"),
            "reg_yes_ask_size": num_size(rm, "yes_ask_size"),
            "reg_no_bid": num_dollars(rm, "no_bid"),
            "reg_no_ask": num_dollars(rm, "no_ask"),
            "reg_last_price": num_dollars(rm, "last_price"),
            "ask_basis_prot_minus_reg": basis,
            "prot_received_at_utc": p_wrap["received_at_utc"],
            "reg_received_at_utc": r_wrap["received_at_utc"],
            "pair_fetch_gap_sec": gap_sec,
            "prot_mins_to_sched": prot_mins,
            "reg_mins_to_sched": reg_mins,
            "ge_60m_pre_sched": ge_60,
            "in_t60_window": in_t60,
            "prot_status": pm.get("status", ""),
            "reg_status": rm.get("status", ""),
            "prot_expected_exp_utc": pm.get("expected_expiration_time", ""),
            "reg_expected_exp_utc": rm.get("expected_expiration_time", ""),
        })

    gaps_sorted = sorted(gaps)
    stats = {
        "prot_series": prot_series,
        "reg_series": reg_series,
        "n_prot_open": len(prot_markets),
        "n_reg_open": len(reg_markets),
        "n_pairs_kept_le_120s": len(kept),
        "n_pairs_dropped_gt_120s": dropped_gap,
        "n_unpaired_prot": unpaired_prot,
        "n_unpaired_reg": len(reg_markets) - len(matched_reg),
        "n_mismatch_strike": mismatch_strike,
        "n_wording_diff": wording_diff_count,
        "n_missing_strike": missing_strike_count,
        "n_missing_sched": missing_sched,
        "min_gap_sec": gaps_sorted[0] if gaps_sorted else None,
        "median_gap_sec": gaps_sorted[len(gaps_sorted) // 2] if gaps_sorted else None,
        "max_gap_sec": gaps_sorted[-1] if gaps_sorted else None,
    }
    return kept, stats


def append_jsonl(path: Path, obj: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, sort_keys=True) + "\n")


def append_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=PAIR_CSV_COLUMNS)
        if write_header:
            w.writeheader()
        w.writerows(rows)


def _persist_raw_side(
    raw_path: Path,
    cycle_id: str,
    side_label: str,
    series: str,
    mkts: dict[str, dict[str, Any]],
    pages: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any]],
    sched_fetched_at_utc: str | None,
    sched_error: str | None,
    n_filtered_out: int,
    n_unscheduled_kept: int,
) -> None:
    append_jsonl(raw_path, {
        "cycle_id": cycle_id,
        "side": side_label,
        "series": series,
        "sched_fetched_at_utc": sched_fetched_at_utc,
        "sched_error": sched_error,
        "n_markets_saved": len(mkts),
        "n_filtered_out_window": n_filtered_out,
        "n_unscheduled_kept": n_unscheduled_kept,
        "pages": pages,
        "markets": [
            build_raw_market_record(tk, w, schedule, sched_fetched_at_utc)
            for tk, w in sorted(mkts.items())
        ],
    })


def run_cycle(
    out_dir: Path,
    sched_cache: dict[str, Any],
    sched_ttl_sec: float = DEFAULT_SCHED_TTL_SEC,
    max_gap_sec: float = MAX_PAIR_GAP_SEC,
    dry_run: bool = False,
    *,
    get_json: Callable[[str], tuple[dict[str, Any], str, str, float]] = http_get_json,
    pre_game_window_min: float = DEFAULT_PRE_GAME_WINDOW_MIN,
    record_all_hours: bool = False,
    now_dt: datetime | None = None,
) -> dict[str, Any]:
    cycle_dt = now_dt if now_dt is not None else utc_now()
    cycle_id = cycle_dt.strftime("%Y%m%dT%H%M%SZ")
    now_mono = time.monotonic()

    # Refresh public ESPN NBA schedule for ET today & tomorrow (cached by TTL)
    if not sched_cache.get("data") or (now_mono - sched_cache.get("mono", 0.0)) >= sched_ttl_sec:
        et_today = cycle_dt.astimezone(ET).date()
        dates = [et_today.strftime("%Y%m%d"), (et_today + timedelta(days=1)).strftime("%Y%m%d")]
        try:
            sched_data, sched_ts = fetch_espn_schedule(dates, get_json=get_json)
            sched_cache["data"] = sched_data
            sched_cache["fetched_at_utc"] = sched_ts
            sched_cache["mono"] = now_mono
            sched_cache["error"] = None
        except Exception as ex:
            sched_cache["error"] = f"{type(ex).__name__}: {ex}"

    schedule = sched_cache.get("data") or {}
    sched_fetched_at_utc = sched_cache.get("fetched_at_utc")
    sched_error = sched_cache.get("error")
    summary_path = out_dir / "cycle_summaries.jsonl"

    # Skip Kalshi calls when schedule is loaded and no game is within the pre-game window
    effective_window: float | None = None if record_all_hours else pre_game_window_min
    active_games: list[str] = []
    next_game_mins: float | None = None
    if effective_window is not None and schedule:
        active_games, next_game_mins = games_in_window(schedule, cycle_dt, effective_window)
        if not active_games:
            summary = {
                "cycle_id": cycle_id,
                "finished_at_utc": iso_utc(utc_now()),
                "dry_run": dry_run,
                "skipped_outside_window": True,
                "pre_game_window_min": effective_window,
                "next_game_mins_away": next_game_mins,
                "n_schedule_games": len(schedule),
                "sched_fetched_at_utc": sched_fetched_at_utc,
                "sched_error": sched_error,
                "n_pairs_kept_total": 0,
                "series_stats": [],
                "errors": [],
            }
            if not dry_run:
                append_jsonl(summary_path, summary)
            return summary

    all_rows: list[dict[str, Any]] = []
    series_stats: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    raw_path = out_dir / f"quotes_raw_{cycle_dt.astimezone(ET).strftime('%Y-%m-%d')}.jsonl"
    pairs_path = out_dir / f"pairs_snapshot_{cycle_dt.astimezone(ET).strftime('%Y-%m-%d')}.csv"

    for prot_series, reg_series, stat_type in PAIRED_SERIES:
        # Fetch and persist each side independently so a regular failure never drops Protected quotes.
        prot_mkts: dict[str, dict[str, Any]] = {}
        prot_error: str | None = None
        prot_filtered = 0
        prot_unsched = 0
        try:
            raw_prot_mkts, p_pages = fetch_series_open_markets(prot_series, get_json=get_json)
            prot_mkts, prot_filtered, prot_unsched = filter_markets_by_window(
                raw_prot_mkts, schedule, effective_window
            )
            if not dry_run:
                _persist_raw_side(
                    raw_path=raw_path,
                    cycle_id=cycle_id,
                    side_label="prot",
                    series=prot_series,
                    mkts=prot_mkts,
                    pages=p_pages,
                    schedule=schedule,
                    sched_fetched_at_utc=sched_fetched_at_utc,
                    sched_error=sched_error,
                    n_filtered_out=prot_filtered,
                    n_unscheduled_kept=prot_unsched,
                )
        except (HTTPError, URLError, Exception) as ex:
            prot_error = f"{type(ex).__name__}: {ex}"
            errors.append({
                "side": "prot",
                "series": prot_series,
                "prot_series": prot_series,
                "reg_series": reg_series,
                "error": prot_error,
            })

        reg_mkts: dict[str, dict[str, Any]] = {}
        reg_error: str | None = None
        reg_filtered = 0
        reg_unsched = 0
        try:
            raw_reg_mkts, r_pages = fetch_series_open_markets(reg_series, get_json=get_json)
            reg_mkts, reg_filtered, reg_unsched = filter_markets_by_window(
                raw_reg_mkts, schedule, effective_window
            )
            if not dry_run:
                _persist_raw_side(
                    raw_path=raw_path,
                    cycle_id=cycle_id,
                    side_label="reg",
                    series=reg_series,
                    mkts=reg_mkts,
                    pages=r_pages,
                    schedule=schedule,
                    sched_fetched_at_utc=sched_fetched_at_utc,
                    sched_error=sched_error,
                    n_filtered_out=reg_filtered,
                    n_unscheduled_kept=reg_unsched,
                )
        except (HTTPError, URLError, Exception) as ex:
            reg_error = f"{type(ex).__name__}: {ex}"
            errors.append({
                "side": "reg",
                "series": reg_series,
                "prot_series": prot_series,
                "reg_series": reg_series,
                "error": reg_error,
            })

        rows, st = build_pairs_for_stat(
            cycle_id=cycle_id,
            prot_series=prot_series,
            reg_series=reg_series,
            stat_type=stat_type,
            prot_markets=prot_mkts,
            reg_markets=reg_mkts,
            schedule=schedule,
            max_gap_sec=max_gap_sec,
        )
        st["n_filtered_out_window_prot"] = prot_filtered
        st["n_filtered_out_window_reg"] = reg_filtered
        st["n_unscheduled_kept_prot"] = prot_unsched
        st["n_unscheduled_kept_reg"] = reg_unsched
        st["prot_error"] = prot_error
        st["reg_error"] = reg_error
        all_rows.extend(rows)
        series_stats.append(st)

    if not dry_run:
        append_csv(pairs_path, all_rows)

    summary = {
        "cycle_id": cycle_id,
        "finished_at_utc": iso_utc(utc_now()),
        "dry_run": dry_run,
        "skipped_outside_window": False,
        "pre_game_window_min": effective_window,
        "active_window_games": active_games,
        "n_schedule_games": len(schedule),
        "sched_fetched_at_utc": sched_fetched_at_utc,
        "sched_error": sched_error,
        "max_pair_gap_sec_allowed": max_gap_sec,
        "n_pairs_kept_total": len(all_rows),
        "n_pairs_ge_60m_pre_sched": sum(1 for r in all_rows if r["ge_60m_pre_sched"]),
        "n_pairs_in_t60_window": sum(1 for r in all_rows if r["in_t60_window"]),
        "n_pairs_dropped_gt_120s_total": sum(s["n_pairs_dropped_gt_120s"] for s in series_stats),
        "n_wording_diff_total": sum(s["n_wording_diff"] for s in series_stats),
        "n_mismatch_strike_total": sum(s["n_mismatch_strike"] for s in series_stats),
        "series_stats": series_stats,
        "errors": errors,
    }
    if not dry_run:
        append_jsonl(summary_path, summary)
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description="DRAFT: Standalone read-only NBA *PROT vs regular Kalshi pair logger")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--interval-sec", type=int, default=DEFAULT_INTERVAL_SEC)
    ap.add_argument("--sched-ttl-sec", type=int, default=DEFAULT_SCHED_TTL_SEC)
    ap.add_argument("--max-gap-sec", type=float, default=MAX_PAIR_GAP_SEC)
    ap.add_argument("--pre-game-window-min", type=float, default=DEFAULT_PRE_GAME_WINDOW_MIN,
                    help="Only record games starting within this many minutes (default 180 = 3h)")
    ap.add_argument("--record-all-hours", action="store_true",
                    help="Disable pre-game windowing and record all open markets every cycle")
    ap.add_argument("--once", action="store_true", help="Run a single cycle and exit")
    ap.add_argument("--dry-run", action="store_true", help="Fetch and print summary without writing files")
    args = ap.parse_args()

    sched_cache: dict[str, Any] = {}
    while True:
        summary = run_cycle(
            out_dir=args.out_dir,
            sched_cache=sched_cache,
            sched_ttl_sec=args.sched_ttl_sec,
            max_gap_sec=args.max_gap_sec,
            dry_run=args.dry_run,
            pre_game_window_min=args.pre_game_window_min,
            record_all_hours=args.record_all_hours,
        )
        print(json.dumps(summary), flush=True)
        if args.once:
            return 0
        time.sleep(max(30, args.interval_sec))


if __name__ == "__main__":
    sys.exit(main())
