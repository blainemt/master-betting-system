#!/usr/bin/env python3
"""CLA-603 prototype: contested/uncontested rebound share x live sharp steam x injury news.

Research / shadow only. NEVER EXECUTED in the authoring session (python3 script.py is refused in
the Claude Architect parallel runner). Run `python3 reb_share_live_gate.py --selftest` first.

Standard library only. It never places orders, never sends RFQs, never opens any SQLite file,
and every shadow row carries promoted=False and stake_usd=0.00.

Inputs (all JSON / JSONL, read-only):
  * as-of player rows in the CLA-229 `stage_b_asof.jsonl` shape (id, nm, t, g, slate, pos, pmin,
    r36, gms, cz, oz, csh, act{min,reb} for completed games only)
  * candidate legs: {ticker, side, k, ask, bid, quote_ts_utc, g, t, nm, player_id}
  * game-line snapshots (Odds API featured markets): {g, ts_utc, total, home_spread, book}
  * injury snapshots (ESPN / official report): {player_id, t, status, item_ts_utc, seen_ts_utc}
  * live state (research/live_game/capture live_state_v1) plus per-player half rebounds when known
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

SCHEMA = "cla603.nba02_live.v1"

# Frozen thresholds (section 5 of the report). Do not tune on Dec 27+ outcomes.
Z_TERCILE = 0.43              # share z tercile cut (CLA-139/229 convention)
VAC_MIN_PREV = 20             # absent player must have played >= 20 min in team's previous game
VAC_EXP_REB = 4.0             # vacated expected rebounds (r36 * pmin / 36 summed) for VAC4
BIG_EXP_REB = 7.0             # an absent player with >= 7 expected rebounds (or pos C) is a "big"
BLOW_SPREAD = 10.0            # |closing spread| >= 10 => BLOWOUT_RISK tag
TOTAL_MOVE = 2.0              # |total_now - total_open| >= 2 => TOT_STEAM tag + re-quote
SPREAD_WIDEN = 2.0            # |spread_now| - |spread_open| >= 2 => SPREAD_WIDEN tag
VAC_NO_SHIFT_SHADOW = 0.032   # walk-forward shrunk shift (diagnostic only; never applied live)
HOT_H1 = 2.0                  # live: H1 rebounds - expected H1 >= 2 => H1_HOT
PROT_YES_MIN_ASK = 0.96       # standing *PROT YES rebounds floor ask (CLA-324)

# Staleness (minutes unless noted)
ODDS_SNAP_MAX_LATE = 20       # inside T-3h
ODDS_SNAP_MAX_EARLY = 75
INJ_SNAP_MAX_LATE = 30        # inside T-2h
INJ_SNAP_MAX_EARLY = 180
ASOF_WINDOW_MAX_DAYS = 4      # latest box game in the as-of window must be <= 4 days before slate
QUOTE_MAX_AGE_S = 300
QUOTE_MAX_WIDTH = 0.05
NEWS_SETTLE_MIN = 20          # Kalshi reprices teammates 10-20 min after the ESPN stamp (CLA-114)
LIVE_TAPE_MAX_AGE_S = 120


def _ts(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def _mins(a: datetime, b: datetime) -> float:
    return (a - b).total_seconds() / 60.0


def tercile(z: Optional[float]) -> str:
    if z is None:
        return "na"
    if z >= Z_TERCILE:
        return "hi"
    if z <= -Z_TERCILE:
        return "lo"
    return "mid"


def mid_price(ask: Optional[float], bid: Optional[float]) -> Optional[float]:
    if ask is None:
        return None
    if bid is not None and bid > 0:
        return (ask + bid) / 2.0
    return ask


# --------------------------------------------------------------------------------------------
# Vacancy (injury channel)
# --------------------------------------------------------------------------------------------
@dataclass
class Vacancy:
    n_out: int = 0
    vac_exp_reb: float = 0.0
    big_out: int = 0
    outs: List[str] = field(default_factory=list)
    source: str = "box_prev_game"   # or "injury_feed" live


def vacancy_from_feed(prev_game_rows: List[dict], out_ids: Iterable[str]) -> Vacancy:
    """Live definition: players who played >= VAC_MIN_PREV min in the team's previous game and are
    listed OUT (or inactive) in the latest non-stale injury snapshot."""
    out = set(out_ids)
    v = Vacancy(source="injury_feed")
    for r in prev_game_rows:
        if r.get("id") not in out or (r.get("act") or {}).get("min", 0) < VAC_MIN_PREV:
            continue
        er = (r["r36"] * r["pmin"] / 36.0) if r.get("r36") is not None and r.get("pmin") else 0.0
        v.n_out += 1
        v.vac_exp_reb += er
        v.outs.append(r.get("nm", r["id"]))
        if r.get("pos") == "C" or er >= BIG_EXP_REB:
            v.big_out += 1
    return v


def vacancy_from_box(team_games: List[dict]) -> Dict[str, Vacancy]:
    """Backtest definition (matches CLA-603 vac603.jsonl): team_games sorted by slate, each
    {g, players:[{id,nm,pos,min,er}]}; absence = played >= 20 min last game, no row today."""
    res: Dict[str, Vacancy] = {}
    for prev, cur in zip(team_games, team_games[1:]):
        now = {p["id"] for p in cur["players"]}
        v = Vacancy()
        for p in prev["players"]:
            if p["min"] < VAC_MIN_PREV or p["id"] in now:
                continue
            er = p.get("er") or 0.0
            v.n_out += 1
            v.vac_exp_reb += er
            v.outs.append(p["nm"])
            if p.get("pos") == "C" or er >= BIG_EXP_REB:
                v.big_out += 1
        res[cur["g"]] = v
    return res


# --------------------------------------------------------------------------------------------
# Context and staleness
# --------------------------------------------------------------------------------------------
@dataclass
class GameCtx:
    g: str
    tip_utc: datetime
    total_open: Optional[float] = None
    total_now: Optional[float] = None
    spread_open: Optional[float] = None   # home spread, nflverse-style sign irrelevant (abs used)
    spread_now: Optional[float] = None
    odds_snap_ts: Optional[datetime] = None
    pin_last_update_ts: Optional[datetime] = None
    inj_snap_ts: Optional[datetime] = None
    last_news_item_ts: Optional[datetime] = None   # newest ESPN item stamp touching either roster
    asof_last_game: Dict[str, str] = field(default_factory=dict)  # team -> slate of last box game


def staleness(ctx: GameCtx, leg: dict, team: str, now: datetime, slate: str) -> List[str]:
    fails: List[str] = []
    to_tip = _mins(ctx.tip_utc, now)
    if ctx.odds_snap_ts is None:
        fails.append("ODDS_MISSING")
    else:
        lim = ODDS_SNAP_MAX_LATE if to_tip <= 180 else ODDS_SNAP_MAX_EARLY
        if _mins(now, ctx.odds_snap_ts) > lim:
            fails.append("ODDS_STALE")
    if ctx.inj_snap_ts is None:
        fails.append("INJ_MISSING")
    else:
        lim = INJ_SNAP_MAX_LATE if to_tip <= 120 else INJ_SNAP_MAX_EARLY
        if _mins(now, ctx.inj_snap_ts) > lim:
            fails.append("INJ_STALE")
    last = ctx.asof_last_game.get(team)
    if last is None:
        fails.append("ASOF_MISSING")
    else:
        gap = (datetime.fromisoformat(slate) - datetime.fromisoformat(last)).days
        if gap > ASOF_WINDOW_MAX_DAYS:
            fails.append("ASOF_STALE")
    qts = _ts(leg.get("quote_ts_utc"))
    if qts is None or (now - qts).total_seconds() > QUOTE_MAX_AGE_S:
        fails.append("QUOTE_STALE")
    if leg.get("ask") is not None and leg.get("bid") is not None and leg["ask"] - leg["bid"] > QUOTE_MAX_WIDTH:
        fails.append("QUOTE_WIDE")
    if ctx.last_news_item_ts is not None and qts is not None:
        if _mins(qts, ctx.last_news_item_ts) < NEWS_SETTLE_MIN:
            fails.append("NEWS_UNSETTLED")
    return fails


# --------------------------------------------------------------------------------------------
# Leg scoring (pregame)
# --------------------------------------------------------------------------------------------
ACTION_RANK = {"NONE": 0, "TAG": 1, "REQUOTE": 2, "HOLD": 3, "VETO_SHADOW": 4}


def _bump(cur: str, new: str) -> str:
    return new if ACTION_RANK[new] > ACTION_RANK[cur] else cur


def score_leg(leg: dict, asof: dict, ctx: GameCtx, vac: Vacancy, now: datetime, slate: str,
              is_prot: bool) -> dict:
    tags: List[str] = []
    action = "NONE"
    side = leg["side"]
    m = mid_price(leg.get("ask"), leg.get("bid"))
    fails = staleness(ctx, leg, leg["t"], now, slate)

    ct, ot = tercile(asof.get("cz")), tercile(asof.get("oz"))
    tags.append("NBA02_INERT")  # share split is not a selection signal (CLA-139/229/324/418)

    if vac.vac_exp_reb >= VAC_EXP_REB:
        tags.append("VAC4")
        if side == "no":
            tags.append("VAC4_NO_LEAN")          # shadow: market over-adjusts teammate lines
        elif m is not None and m >= 0.90:
            tags.append("VAC4_YES90_WATCH")      # shadow: 90%+ YES floors ran -3.9 pp
    if vac.big_out:
        tags.append("BIG_OUT")

    if ctx.total_open is not None and ctx.total_now is not None:
        if abs(ctx.total_now - ctx.total_open) >= TOTAL_MOVE:
            tags.append("TOT_STEAM")
            action = _bump(action, "REQUOTE")
    if ctx.spread_now is not None:
        if abs(ctx.spread_now) >= BLOW_SPREAD:
            tags.append("BLOWOUT_RISK")
        if ctx.spread_open is not None and abs(ctx.spread_now) - abs(ctx.spread_open) >= SPREAD_WIDEN:
            tags.append("SPREAD_WIDEN")
            action = _bump(action, "REQUOTE")

    if "NEWS_UNSETTLED" in fails:
        action = _bump(action, "HOLD")
    if side == "yes" and is_prot and (leg.get("ask") or 0) < PROT_YES_MIN_ASK:
        tags.append("PROT_UNDER_96")
        action = _bump(action, "VETO_SHADOW")    # existing standing gate, restated, not new
    if side == "no" and leg.get("is_player_ceiling", True):
        tags.append("NO_CEILING_RULE")           # standing rule: no player NO ceiling traps
        action = _bump(action, "VETO_SHADOW")
    if fails:
        tags.append("STALE")                     # gates may fire; nothing may boost
    if action == "NONE" and len(tags) > 1:
        action = "TAG"

    return {
        "schema_version": SCHEMA,
        "ts_decision_utc": now.isoformat().replace("+00:00", "Z"),
        "slate_date": slate, "game_id": ctx.g, "tip_utc": ctx.tip_utc.isoformat().replace("+00:00", "Z"),
        "ticker": leg["ticker"], "side": side, "k": leg.get("k"), "is_prot": is_prot,
        "team": leg["t"], "player_id": leg.get("player_id"), "player_name": leg.get("nm"),
        "pos": asof.get("pos"), "gms": asof.get("gms"), "pmin": asof.get("pmin"), "r36": asof.get("r36"),
        "csh": asof.get("csh"), "cz": asof.get("cz"), "oz": asof.get("oz"), "cz_t": ct, "oz_t": ot,
        "vac_exp_reb": round(vac.vac_exp_reb, 2), "vac_n_out": vac.n_out, "vac_big_out": vac.big_out,
        "vac_outs": vac.outs, "vac_source": vac.source,
        "total_open": ctx.total_open, "total_now": ctx.total_now,
        "spread_open": ctx.spread_open, "spread_now": ctx.spread_now,
        "odds_snap_age_min": None if ctx.odds_snap_ts is None else round(_mins(now, ctx.odds_snap_ts), 1),
        "inj_snap_age_min": None if ctx.inj_snap_ts is None else round(_mins(now, ctx.inj_snap_ts), 1),
        "kalshi_ask": leg.get("ask"), "kalshi_bid": leg.get("bid"), "kalshi_mid": m,
        "p_leg": m,                               # mid is the leg probability; never shifted live
        "p_shadow_vac_shift": (None if m is None or "VAC4_NO_LEAN" not in tags
                               else min(m + VAC_NO_SHIFT_SHADOW, 0.995)),
        "stale_fails": fails, "tags": tags, "action": action,
        "would_switch_to": None, "promoted": False, "stake_usd": 0.00,
        "outcome": None, "graded_utc": None,
    }


# --------------------------------------------------------------------------------------------
# Live (in-game) note: post-mortem / monitor only; live legs are UNMODELED, cash-out locked OFF
# --------------------------------------------------------------------------------------------
def halftime_note(asof: dict, h1_reb: int, tape_age_s: float) -> dict:
    if asof.get("r36") is None or not asof.get("pmin"):
        return {"live_tag": None, "reason": "no_asof"}
    if tape_age_s > LIVE_TAPE_MAX_AGE_S:
        return {"live_tag": None, "reason": "tape_stale"}
    e_half = asof["r36"] * asof["pmin"] / 72.0
    d1 = h1_reb - e_half
    tag = None
    if d1 >= HOT_H1:
        tag = "H1_HOT_OZHI" if tercile(asof.get("oz")) == "hi" else "H1_HOT"
    # Measured: H2 residual +0.42 reb after a hot H1 (+0.8-0.9 for oz-hi, +0.1-0.4 for oz-lo);
    # never a reason to sell a live NO ceiling on the hot player.
    return {"live_tag": tag, "e_half": round(e_half, 2), "d1": round(d1, 2)}


# --------------------------------------------------------------------------------------------
# Self-test
# --------------------------------------------------------------------------------------------
def _selftest() -> None:
    assert tercile(0.5) == "hi" and tercile(-0.5) == "lo" and tercile(0.1) == "mid" and tercile(None) == "na"
    assert mid_price(0.96, 0.94) == 0.95 and mid_price(0.9, None) == 0.9
    tg = [
        {"g": "G1", "players": [{"id": "1", "nm": "Big", "pos": "C", "min": 30, "er": 9.0},
                                 {"id": "2", "nm": "Wing", "pos": "F", "min": 32, "er": 5.0}]},
        {"g": "G2", "players": [{"id": "2", "nm": "Wing", "pos": "F", "min": 34, "er": 5.0}]},
    ]
    v = vacancy_from_box(tg)["G2"]
    assert v.n_out == 1 and v.big_out == 1 and abs(v.vac_exp_reb - 9.0) < 1e-9
    now = datetime(2026, 12, 28, 23, 0, tzinfo=timezone.utc)
    ctx = GameCtx(g="G2", tip_utc=datetime(2026, 12, 29, 0, 30, tzinfo=timezone.utc),
                  total_open=220.5, total_now=223.0, spread_open=-6.5, spread_now=-10.5,
                  odds_snap_ts=datetime(2026, 12, 28, 22, 50, tzinfo=timezone.utc),
                  inj_snap_ts=datetime(2026, 12, 28, 22, 45, tzinfo=timezone.utc),
                  last_news_item_ts=datetime(2026, 12, 28, 22, 30, tzinfo=timezone.utc),
                  asof_last_game={"AAA": "2026-12-26"})
    leg = {"ticker": "KXNBAREB-X-AAAWING2-6", "side": "yes", "k": 6, "ask": 0.93, "bid": 0.91,
           "quote_ts_utc": "2026-12-28T22:58:00Z", "g": "G2", "t": "AAA", "nm": "Wing", "player_id": "2"}
    asof = {"pos": "F", "gms": 20, "pmin": 32.0, "r36": 6.0, "cz": 0.6, "oz": -0.1, "csh": 0.33}
    row = score_leg(leg, asof, ctx, v, now, "2026-12-28", is_prot=True)
    assert row["schema_version"] == SCHEMA and row["promoted"] is False and row["stake_usd"] == 0.00
    assert "VAC4" in row["tags"] and "VAC4_YES90_WATCH" in row["tags"] and "BIG_OUT" in row["tags"]
    assert "TOT_STEAM" in row["tags"] and "BLOWOUT_RISK" in row["tags"] and "SPREAD_WIDEN" in row["tags"]
    assert "PROT_UNDER_96" in row["tags"] and row["action"] == "VETO_SHADOW"
    assert row["p_leg"] == 0.92 and row["p_shadow_vac_shift"] is None
    assert row["stale_fails"] == [], row["stale_fails"]
    # NEWS_UNSETTLED: quote taken 10 min after a news stamp -> HOLD at least
    leg2 = dict(leg, quote_ts_utc="2026-12-28T22:40:00Z", ask=0.97, bid=0.96)
    row2 = score_leg(leg2, asof, ctx, v, datetime(2026, 12, 28, 22, 41, tzinfo=timezone.utc),
                     "2026-12-28", is_prot=True)
    assert "NEWS_UNSETTLED" in row2["stale_fails"] and ACTION_RANK[row2["action"]] >= ACTION_RANK["HOLD"]
    leg3 = dict(leg, side="no", ask=0.82, bid=0.80, is_player_ceiling=True)
    row3 = score_leg(leg3, asof, ctx, v, now, "2026-12-28", is_prot=False)
    assert "VAC4_NO_LEAN" in row3["tags"] and row3["action"] == "VETO_SHADOW"
    assert abs(row3["p_shadow_vac_shift"] - (0.81 + VAC_NO_SHIFT_SHADOW)) < 1e-9
    ctx_old = GameCtx(g="G2", tip_utc=ctx.tip_utc, asof_last_game={"AAA": "2026-12-20"})
    assert "ASOF_STALE" in staleness(ctx_old, leg, "AAA", now, "2026-12-28")
    h = halftime_note({"r36": 10.0, "pmin": 36.0, "oz": 0.9}, 8, 30)
    assert h["live_tag"] == "H1_HOT_OZHI" and h["e_half"] == 5.0
    assert halftime_note({"r36": 10.0, "pmin": 36.0}, 8, 500)["reason"] == "tape_stale"
    print("selftest OK")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs", help="candidate legs JSONL (shadow scoring)")
    ap.add_argument("--out", help="shadow output JSONL path under research/")
    a = ap.parse_args()
    if a.selftest or not a.legs:
        _selftest()
        return
    raise SystemExit("Wire loaders for asof/odds/injury snapshots before batch scoring (see report section 6).")


if __name__ == "__main__":
    main()
