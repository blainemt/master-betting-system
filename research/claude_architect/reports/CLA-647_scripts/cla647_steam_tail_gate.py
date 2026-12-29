#!/usr/bin/env python3
"""CLA-647 shadow gate: steam/news/live-state checks for tail-total and spread
booster legs, plus the level-scaled empirical tail map.

RESEARCH PROTOTYPE. Not executed in the CLA-647 run (python3 was not approved
in the parallel runner). Never imported by production code. It writes shadow
rows only; it never blocks, places, or re-prices a live ticket.

Inputs are plain dicts so the module can sit beside prewarm_pool output:
  leg  = {ticker, sport, kind:"total"|"spread", side:"yes"|"no", strike,
          ask, bid, mid, quote_ts, start_utc, protected:bool, player:bool}
  mkt  = {open_line, close_line, line_ts, book_update_ts,   # Odds API 5M feed
          mid_at_steam_start, steam_ts}
  news = {last_injury_ts, affects_leg:bool}                 # ESPN / Odds API
  live = {state:"pre"|"in"|"half", s1:float|None, tape_ts}  # live_game capture
  hist = {residuals:[...], tc:[...]} training sample, strictly before slate date
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, asdict

SCHEMA = "cla647.steamtail.v1"

# Thresholds (section 5 of the report). Fixed before any forward test.
STEAM_RMS_MULT = 0.75          # bucket boundary in RMS(steam) units
MIN_TRAIN = {"mlb": 200, "ncaab": 200, "nba": 80, "ncaaf": 80, "nhl": 80, "nfl": 80}
NORMAL_OVERSTATES_PP = 2.0     # flag when Normal - empirical >= 2 pp
QUOTE_AFTER_STEAM_MIN = 0      # quote must postdate last steam tick
NEWS_REQUOTE_MIN = 20          # CLA-114: Kalshi lags ESPN 10-20 min
BOOK_AGE_MAX_MIN = 90          # CLA-629/637: quote older than 90 min => requote
UNABSORBED_STEAM_C = 4.0       # CLA-640: >= 4c unabsorbed against => block
HALF_NCAAB = (9.47, 0.425, 0.091)   # last walk-forward fold (rem = b0 + b1*tc + b2*s1)
SIGMA_HALF_NCAAB = 12.63


def phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def empirical_tail(sorted_res: list[float], thr: float, below: bool) -> float:
    n = len(sorted_res)
    i = bisect.bisect_left(sorted_res, thr)
    c = i if below else n - i
    return (c + 0.5) / (n + 1)


@dataclass
class ShadowRow:
    schema: str
    ticker: str
    sport: str
    side: str
    strike: float
    ask: float
    mid: float
    p_normal: float | None
    p_emp: float | None
    p_emp_level: float | None
    steam: float | None
    steam_bucket: str | None
    flag_normal_overstates: bool
    gate_quote_stale_vs_steam: bool
    gate_unabsorbed_steam: bool
    gate_news_requote: bool
    gate_book_age: bool
    gate_inplay: bool
    halftime_p: float | None
    decision_shadow: str     # "PASS" | "REQUOTE" | "VETO_SHADOW"
    reasons: list


def level_scaled_tail(hist: dict, close_line: float, strike: float, side: str) -> float:
    """EL arm: empirical CDF of r/sqrt(tc/mean_tc), evaluated at the scaled distance."""
    tcs = hist["tc"]
    mtc = sum(tcs) / len(tcs)
    scaled = sorted(r / math.sqrt(t / mtc) for r, t in zip(hist["residuals"], tcs))
    lv = math.sqrt(close_line / mtc)
    d = (strike - close_line) / lv
    # NO Over strike  -> final < strike -> residual < d
    # YES Over strike -> final > strike -> residual > d
    return empirical_tail(scaled, d, below=(side == "no"))


def evaluate(leg: dict, mkt: dict, news: dict, live: dict, hist: dict, now_ts: float) -> ShadowRow:
    sp, side, k = leg["sport"], leg["side"], leg["strike"]
    reasons = []
    res = hist.get("residuals") or []
    ok_train = len(res) >= MIN_TRAIN.get(sp, 200)
    p_n = p_e = p_el = None
    steam = bucket = None
    if leg["kind"] == "total" and ok_train and mkt.get("close_line") is not None:
        L = mkt["close_line"]
        sig = math.sqrt(sum(r * r for r in res) / len(res))
        z = (k - L) / sig
        p_n = phi(z) if side == "no" else 1.0 - phi(z)
        p_e = empirical_tail(sorted(res), k - L, below=(side == "no"))
        p_el = level_scaled_tail(hist, L, k, side)
        if mkt.get("open_line") is not None:
            steam = L - mkt["open_line"]
            # bucket kept for logging only: T1/T1b show it adds nothing over EL
            rms = hist.get("steam_rms") or 0.0
            bucket = "u" if steam > STEAM_RMS_MULT * rms else ("d" if steam < -STEAM_RMS_MULT * rms else "f")
    flag_over = p_n is not None and p_el is not None and (p_n - p_el) * 100 >= NORMAL_OVERSTATES_PP
    if flag_over:
        reasons.append("normal_overstates_vs_level_emp")

    g_stale = bool(mkt.get("steam_ts") and leg["quote_ts"] < mkt["steam_ts"] + 60 * QUOTE_AFTER_STEAM_MIN)
    g_unabs = False
    if mkt.get("mid_at_steam_start") is not None and mkt.get("steam_dir_against_leg"):
        g_unabs = (mkt["mid_at_steam_start"] - leg["mid"]) * 100 < UNABSORBED_STEAM_C and abs(mkt.get("steam_size_c", 0)) >= UNABSORBED_STEAM_C
    g_news = bool(news.get("affects_leg") and news.get("last_injury_ts")
                  and leg["quote_ts"] < news["last_injury_ts"] + 60 * NEWS_REQUOTE_MIN)
    g_age = (now_ts - leg["quote_ts"]) / 60 > BOOK_AGE_MAX_MIN or (leg.get("bid") or 0) < 0.30
    g_inplay = live.get("state") in ("in", "half")

    p_half = None
    if live.get("state") == "half" and sp == "ncaab" and live.get("s1") is not None and mkt.get("close_line"):
        b0, b1, b2 = HALF_NCAAB
        need = k - live["s1"] - (b0 + b1 * mkt["close_line"] + b2 * live["s1"])
        p_half = phi(need / SIGMA_HALF_NCAAB) if side == "no" else 1.0 - phi(need / SIGMA_HALF_NCAAB)

    for name, g in (("quote_predates_steam", g_stale), ("unabsorbed_steam_against", g_unabs),
                    ("news_requote_window", g_news), ("stale_or_one_sided_book", g_age),
                    ("in_play_state", g_inplay)):
        if g:
            reasons.append(name)
    if g_unabs or g_inplay or flag_over:
        decision = "VETO_SHADOW"
    elif g_stale or g_news or g_age:
        decision = "REQUOTE"
    else:
        decision = "PASS"
    return ShadowRow(SCHEMA, leg["ticker"], sp, side, k, leg["ask"], leg["mid"], p_n, p_e, p_el,
                     steam, bucket, flag_over, g_stale, g_unabs, g_news, g_age, g_inplay,
                     p_half, decision, reasons)


def to_json(row: ShadowRow) -> dict:
    return asdict(row)
