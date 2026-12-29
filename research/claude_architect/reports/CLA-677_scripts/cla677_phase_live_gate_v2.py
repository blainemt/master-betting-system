#!/usr/bin/env python3
"""CLA-677 shadow gate v2: submit-time phase gate + live-ticket pricing + stamped sharp/injury holds.

RESEARCH / SHADOW ONLY. NOT EXECUTED in the CLA-677 run (python3 needs approval in the
parallel runner). It replaces CLA-644's cla644_status_live_gate.py (schema v1) and fixes the
defects listed in section 6 of the CLA-677 report (D1-D12).

It reads a prewarm pool JSON (list of legs or {"legs": [...]}) and optional side files, and
writes one shadow verdict per leg as JSONL. It never places orders, never sends RFQs, never
opens any SQLite file, never imports production modules and never reads environment secrets.

Usage (read-only):
    python3 cla677_phase_live_gate_v2.py --pool data/prewarm_pool/latest_pool.json \
        --ticket-mode pregame \
        --out research/claude_architect/reports/CLA-677_scripts/shadow_cla677_<stamp>.jsonl
    python3 cla677_phase_live_gate_v2.py --selftest
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping, Optional

SCHEMA = "cla677.phase_live_gate.v2"
CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

# ---- thresholds (CLA-677 section 5). [M] measured here, [R] cited, [S] process control.
PREGAME_MIN_LEAD_MIN = 2.0      # [R CLA-673] leg must start >= 2 min after T_submit
SUBMIT_LAG_MIN = 15.0           # [R CLA-673] assumed build->submit lag when no T_submit is given
LIVE_HAIRCUT = 0.05             # [M] walk-forward best arm, t 1.18 (shadow only)
PROT_YES_MIN = 0.96             # [R CLA-296/452/459]
MAX_WIDTH = 0.05                # [R CLA-125/637]
ONE_SIDED_BID = 0.30            # [R CLA-637]
PREGAME_REQUOTE_MIN = 90.0      # [R CLA-607/629]
LIVE_QUOTE_MAX_MIN = 2.0        # [S] in-game quote must be this fresh on a live ticket
SHARP_STAMP_MAX_MIN_PRE = 30.0  # [R CLA-635] bookmaker last_update age, pregame
SHARP_STAMP_MAX_MIN_LIVE = 2.0  # [S] in-play book quote age on a live ticket
SHARP_VETO_GAP = 0.04           # [R CLA-644 X1] veto only
INJURY_LAG_MIN = 20.0           # [R CLA-114] Kalshi lags ESPN 10-20 min
TRUSTED_CLOCKS = {"odds_api_commence", "espn_scoreboard"}


def parse_iso(s: Any) -> Optional[datetime]:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def fnum(x: Any) -> Optional[float]:
    try:
        return None if x is None or x == "" else float(x)
    except (TypeError, ValueError):
        return None


def sport_of(ticker: str) -> str:
    s = ticker.split("-")[0].upper()
    for k, v in (("NCAAMB", "ncaab"), ("NCAAB", "ncaab"), ("NCAAF", "ncaaf"), ("NBA", "nba"),
                 ("NFL", "nfl"), ("NHL", "nhl"), ("MLB", "mlb")):
        if s.startswith("KX" + k):
            return v
    return "other"


def leg_family(series: str, side: str) -> str:
    """Families used in the CLA-677 tables. Mirrors the placer's YES/NO standing rules."""
    s = series.upper()
    if "PROT" in s and side == "yes":
        return "prot_floor_yes"
    if any(x in s for x in ("SPREAD", "TOTAL", "WINMARGIN")):
        return "booster_no" if side == "no" else "game_line_yes"
    if "GAME" in s:
        return "moneyline"
    return "prop_no_ceiling" if side == "no" else "std_prop_yes"


def resolve_clock(leg: Mapping[str, Any], t_submit: datetime) -> dict:
    """D1/D2 fix: phase is recomputed at T_submit from a trusted start clock, never read from
    the pool, and an untrusted or missing clock fails closed."""
    src = str(leg.get("start_source") or "")
    start = parse_iso(leg.get("sharp_commence_utc")) if src == "odds_api_commence" else None
    if start is None and leg.get("espn_start_utc"):
        start, src = parse_iso(leg.get("espn_start_utc")), "espn_scoreboard"
    if start is None or src not in TRUSTED_CLOCKS:
        return {"phase": "unknown", "mins_to_start": None, "clock_source": src or "none"}
    m = (start - t_submit).total_seconds() / 60.0
    return {"phase": "pregame" if m >= PREGAME_MIN_LEAD_MIN else "live",
            "mins_to_start": round(m, 1), "clock_source": src}


def verdict(leg: Mapping[str, Any], *, t_submit: datetime, ticket_mode: str) -> dict:
    t = str(leg.get("ticker") or "")
    side = str(leg.get("side") or "yes").lower()
    series = t.split("-")[0]
    sp = sport_of(t)
    fam = leg_family(series, side)
    ask = fnum(leg.get("side_ask"))
    bid = fnum(leg.get("side_bid"))
    width = fnum(leg.get("spread"))
    clk = resolve_clock(leg, t_submit)
    q_t = parse_iso(leg.get("quote_ts"))
    quote_age = (t_submit - q_t).total_seconds() / 60.0 if q_t else None
    pool_phase = leg.get("phase")

    flags: list = []
    gates: dict = {}
    action = "pass"

    def block(f: str) -> None:
        nonlocal action
        flags.append(f)
        action = "block"

    def hold(f: str) -> None:
        nonlocal action
        flags.append(f)
        if action == "pass":
            action = "hold"

    # ---- identity / standing rules (D7: mirror the placer instead of loosening it)
    if sp not in CORE:
        block("non_core_sport")
    if sp == "ncaab":
        block("ncaab_excluded_live")
    if fam == "std_prop_yes":
        block("yes_prop_not_prot")
    if fam == "game_line_yes":
        block("yes_on_spread_or_total_unsupported")
    if fam == "prop_no_ceiling":
        block("player_no_ceiling_not_allowed")
    if fam == "prot_floor_yes" and ask is not None and ask < PROT_YES_MIN:
        block("prot_yes_under_96c")

    # ---- quote integrity (D3/D4: missing fields hold, never default to 0)
    if ask is None:
        block("ask_missing")
    if width is None or bid is None:
        hold("book_incomplete_requote")
    elif bid < ONE_SIDED_BID:
        block("one_sided_book_news_veto")
    elif width > MAX_WIDTH:
        hold("wide_book_requote")

    # ---- phase gate L0' (D1/D2/D9)
    gates["L0"] = clk["phase"]
    if clk["phase"] == "unknown":
        block("start_clock_untrusted")
    elif clk["phase"] == "live" and ticket_mode == "pregame":
        block("live_leg_on_pregame_ticket")
    elif clk["phase"] == "pregame" and ticket_mode == "live":
        flags.append("pregame_leg_on_live_ticket")  # allowed; priced at its pregame mid
    if pool_phase and pool_phase != clk["phase"]:
        flags.append("pool_phase_stale:%s->%s" % (pool_phase, clk["phase"]))

    # ---- probability (D10: haircut without the 0.85 cap; mid only on a tight two-sided book)
    tight = bid is not None and width is not None and bid >= ONE_SIDED_BID and width <= MAX_WIDTH
    p = None if ask is None else ((ask + bid) / 2.0 if tight else ask)
    if p is not None and clk["phase"] == "live":
        p = max(0.01, ask - LIVE_HAIRCUT)  # anchored on the live ask, as walk-forward tested
        flags.append("live_haircut_5c")

    # ---- staleness (D12: live quotes are checked too)
    if quote_age is None:
        hold("quote_age_unknown")
    elif clk["phase"] == "pregame" and quote_age > PREGAME_REQUOTE_MIN:
        hold("pregame_quote_older_than_90m")
    elif clk["phase"] == "live" and quote_age > LIVE_QUOTE_MAX_MIN:
        hold("live_quote_older_than_2m")

    # ---- injury lag N1 (hold only)
    inj = fnum(leg.get("injury_changed_min"))
    if inj is None:
        gates["N1"] = "NOT_EVALUATED"
    elif inj < INJURY_LAG_MIN:
        gates["N1"] = "HOLD"
        hold("injury_news_inside_kalshi_lag")
    else:
        gates["N1"] = "PASS"

    # ---- sharp veto X1' (veto only; blind gate reports NOT_EVALUATED, never PASS)
    sharp_p = fnum(leg.get("sharp_p"))
    bk_ts = parse_iso(leg.get("sharp_book_last_update"))
    sharp_age = (t_submit - bk_ts).total_seconds() / 60.0 if bk_ts else None
    max_age = SHARP_STAMP_MAX_MIN_LIVE if clk["phase"] == "live" else SHARP_STAMP_MAX_MIN_PRE
    if sharp_p is None or sharp_age is None or sharp_age > max_age or leg.get("prob_stale_pregame") and clk["phase"] == "live":
        gates["X1"] = "NOT_EVALUATED"
    elif ask is not None and sharp_p < ask - SHARP_VETO_GAP:
        gates["X1"] = "BLOCK"
        block("sharp_veto_4c_below_ask")
    else:
        gates["X1"] = "PASS"

    steam = fnum(leg.get("kalshi_steam_2h"))
    if steam is not None:
        flags.append("steam_%s" % ("with" if steam >= 0.02 else "against" if steam <= -0.02 else "flat"))

    return {"schema": SCHEMA, "t_submit": t_submit.isoformat(), "ticket_mode": ticket_mode,
            "ticker": t, "side": side, "sport": sp, "series": series, "family": fam,
            "phase": clk["phase"], "phase_pool": pool_phase, "clock_source": clk["clock_source"],
            "mins_to_start": clk["mins_to_start"], "ask": ask, "bid": bid, "width": width,
            "quote_age_min": None if quote_age is None else round(quote_age, 1),
            "sharp_p": sharp_p, "sharp_book_age_min": None if sharp_age is None else round(sharp_age, 1),
            "sharp_age_min_pool": leg.get("sharp_age_min"), "injury_changed_min": inj,
            "kalshi_steam_2h": steam, "gates": gates,
            "p_shadow": None if p is None else round(min(0.99, p), 4),
            "action": action, "flags": flags}


def _selftest() -> None:
    now = datetime(2026, 12, 20, 2, 0, tzinfo=timezone.utc)
    base = {"ticker": "KXNBAPTSPROT-26DEC19BOSNYK-NYKJBRUNSON3-20", "side": "yes",
            "side_ask": 0.97, "side_bid": 0.95, "spread": 0.02, "quote_ts": now.isoformat(),
            "start_source": "odds_api_commence"}
    pre = dict(base, sharp_commence_utc=(now + timedelta(minutes=45)).isoformat(), phase="pregame")
    assert verdict(pre, t_submit=now, ticket_mode="pregame")["action"] == "pass"
    stale = dict(pre, sharp_commence_utc=(now + timedelta(minutes=1)).isoformat())
    r = verdict(stale, t_submit=now, ticket_mode="pregame")
    assert r["action"] == "block" and "live_leg_on_pregame_ticket" in r["flags"], r
    assert any(f.startswith("pool_phase_stale") for f in r["flags"]), r
    kal = dict(base, start_source="kalshi_occurrence_datetime(unreliable)", phase="pregame")
    assert "start_clock_untrusted" in verdict(kal, t_submit=now, ticket_mode="pregame")["flags"]
    live = dict(base, sharp_commence_utc=(now - timedelta(minutes=30)).isoformat())
    r = verdict(live, t_submit=now, ticket_mode="live")
    assert r["action"] == "pass" and abs(r["p_shadow"] - 0.92) < 1e-9, r
    nob = dict(pre, side_bid=None)
    assert verdict(nob, t_submit=now, ticket_mode="pregame")["action"] == "hold"
    print("selftest ok")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool")
    ap.add_argument("--out")
    ap.add_argument("--ticket-mode", choices=("pregame", "live"), default="pregame")
    ap.add_argument("--t-submit", default=None, help="ISO time of submission; default now + 15 min")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        _selftest()
        return
    raw = json.loads(Path(a.pool).read_text())
    legs = raw.get("legs", raw) if isinstance(raw, dict) else raw
    legs = [l if isinstance(l, dict) else {"ticker": l} for l in legs]
    ts = parse_iso(a.t_submit) or (datetime.now(timezone.utc) + timedelta(minutes=SUBMIT_LAG_MIN))
    with open(a.out, "w") as fh:
        for l in legs:
            fh.write(json.dumps(verdict(l, t_submit=ts, ticket_mode=a.ticket_mode)) + "\n")


if __name__ == "__main__":
    main()
