"""CLA-597 prototype: NFL-07 first-read / target-share live and sharp-market gate.

RESEARCH PROTOTYPE ONLY. Never executed in the authoring runner (python3 script.py
was refused); every number in the report came from the inline jq programs in README.md.
Standard library only. It reads only CSV/JSONL files passed on the command line.
It never opens SQLite, never places orders or RFQs, and never reads secrets.

Every emitted row has promoted=False and stake_usd=0.0.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

SCHEMA = "cla597.nfl07_live.v1"

# Thresholds (fixed from 2022-23 discovery; do not tune on forward data)
ITT_ALARM_DROP = -2.5       # CLA-591: drop >= 2.5 was a starter change 22/32
ITT_REQUOTE_DROP = -1.5     # floors -4..-7 pp (not significant) -> re-quote only
ITT_LOW = 19.0              # breakout shadow tag
VAC_SHARE = 0.10            # vacancy tag (dead OOS; tag only)
BREAKOUT_MIN_YDS = 75
BREAKOUT_MAX_MID = 0.45

# Staleness limits (minutes)
ODDS_AGE_LATE = 20.0        # T-3h onward
ODDS_AGE_EARLY = 75.0
PIN_AGE = 30.0
INJ_AGE_LATE = 30.0         # inside T-2h
INJ_AGE_EARLY = 180.0
QUOTE_AGE_S = 300.0
QUOTE_WIDTH_C = 5.0


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def build_team_games(nfl_games_csv: str, min_season: int = 2021):
    """nflverse games.csv -> {(game_id, team): row} with closing ITT, starter, qbchg, qs8.

    Mirrors the jq program that built tg.jsonl (home ITT = total/2 + spread_line/2).
    """
    rows = []
    with open(nfl_games_csv, newline="") as fh:
        for r in csv.DictReader(fh):
            s = int(r["season"])
            if s < min_season:
                continue
            sp, tl = _num(r["spread_line"]), _num(r["total_line"])
            for tm, home, qb in ((r["away_team"], 0, r["away_qb_id"]), (r["home_team"], 1, r["home_qb_id"])):
                itt = None
                if sp is not None and tl is not None:
                    itt = tl / 2 + (sp / 2 if home else -sp / 2)
                rows.append({"g": r["game_id"], "s": s, "w": int(r["week"]), "d": r["gameday"],
                             "tm": tm, "home": home, "itt": itt, "qb": qb or None})
    by_team = defaultdict(list)
    for r in rows:
        by_team[(r["tm"], r["s"])].append(r)
    out = {}
    for _, lst in by_team.items():
        lst.sort(key=lambda r: r["w"])
        for i, r in enumerate(lst):
            prev = lst[i - 1] if i > 0 else None
            r["pqb"] = prev["qb"] if prev else None
            r["qbchg"] = (None if prev is None or not r["qb"] or not prev["qb"]
                          else int(r["qb"] != prev["qb"]))
            window = lst[max(0, i - 8):i]
            r["qs8"] = sum(1 for p in window if p["qb"] == r["qb"])
            r["npv"] = len(window)
            out[(r["g"], r["tm"])] = r
    return out


@dataclass
class TeamCtx:
    itt_open: Optional[float] = None
    itt_now: Optional[float] = None
    itt_close: Optional[float] = None
    odds_snap_age_min: Optional[float] = None
    pin_last_update_age_min: Optional[float] = None
    qb_prev: Optional[str] = None
    qb_expected: Optional[str] = None
    qb_confirmed: bool = False
    hours_since_identity_news: Optional[float] = None
    inj_snap_age_min: Optional[float] = None
    inactives_seen: bool = False
    fvmax: Optional[float] = None
    fvs: Optional[float] = None
    minutes_to_kick: Optional[float] = None

    @property
    def itt_move(self):
        if self.itt_open is None or self.itt_now is None:
            return None
        return self.itt_now - self.itt_open

    @property
    def qbchg_live(self):
        if not self.qb_prev or not self.qb_expected:
            return None
        return int(self.qb_prev != self.qb_expected)

    @property
    def qb_alarm(self):
        m = self.itt_move
        quiet = self.hours_since_identity_news is None or self.hours_since_identity_news >= 6
        return m is not None and m <= ITT_ALARM_DROP and quiet


@dataclass
class Leg:
    ticker: str
    side: str            # "yes" / "no"
    market: str          # "recy" (yards) / "rec" (receptions)
    line: float
    team: str
    player_id: str
    player_name: str
    pos: str
    ts8: Optional[float] = None
    rk8: Optional[int] = None
    kalshi_mid: Optional[float] = None
    kalshi_ask: Optional[float] = None
    quote_age_s: Optional[float] = None
    quote_width_c: Optional[float] = None
    model_p: Optional[float] = None
    extra: dict = field(default_factory=dict)

    @property
    def is_breakout(self):
        if self.side != "yes":
            return False
        if self.market == "recy" and self.line >= BREAKOUT_MIN_YDS:
            return True
        return self.kalshi_mid is not None and self.kalshi_mid <= BREAKOUT_MAX_MID


def staleness(ctx: TeamCtx, leg: Leg):
    fails = []
    late = ctx.minutes_to_kick is not None and ctx.minutes_to_kick <= 180
    lim = ODDS_AGE_LATE if late else ODDS_AGE_EARLY
    if ctx.odds_snap_age_min is None or ctx.odds_snap_age_min > lim:
        fails.append("odds_snapshot")
    if ctx.pin_last_update_age_min is not None and ctx.pin_last_update_age_min > PIN_AGE:
        fails.append("pinnacle_stale")
    inj_lim = INJ_AGE_LATE if (ctx.minutes_to_kick is not None and ctx.minutes_to_kick <= 120) else INJ_AGE_EARLY
    if ctx.inj_snap_age_min is None or ctx.inj_snap_age_min > inj_lim:
        fails.append("injury_snapshot")
    if leg.quote_age_s is None or leg.quote_age_s > QUOTE_AGE_S:
        fails.append("quote_age")
    if leg.quote_width_c is None or leg.quote_width_c > QUOTE_WIDTH_C:
        fails.append("quote_width")
    return fails


_RANK = {"NONE": 0, "TAG": 1, "HOLD": 2, "VETO_SHADOW": 3}


def score_leg(leg: Leg, ctx: TeamCtx, game: dict, now_utc: Optional[str] = None):
    tags, action, requote = [], "NONE", False

    def bump(a):
        nonlocal action
        if _RANK[a] > _RANK[action]:
            action = a

    if ctx.qb_alarm and not ctx.qb_confirmed:
        tags.append("QB_ALARM"); bump("HOLD")
    if leg.is_breakout and ctx.qbchg_live == 1:
        tags.append("BRK_QB_CHANGE"); bump("VETO_SHADOW")
    m = ctx.itt_move
    if m is not None and m <= ITT_REQUOTE_DROP:
        tags.append("ITT_DROP15"); requote = True; bump("TAG")
    if leg.is_breakout and ctx.itt_close is not None and ctx.itt_close <= ITT_LOW:
        tags.append("ITT_LOW19"); bump("TAG")
    if ctx.fvmax is not None and ctx.fvmax >= VAC_SHARE and (leg.rk8 or 0) >= 2:
        tags.append("VAC_BENEF"); bump("TAG")
    fails = staleness(ctx, leg)
    if fails:
        tags.append("STALE")   # gates above still stand; nothing may boost
    tags.append("NO_FTN")      # true first-read share (FTN read_thrown) unavailable
    return {
        "schema_version": SCHEMA,
        "ts_decision_utc": now_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "slate_date": game.get("d"), "game_id": game.get("g"), "kickoff_utc": game.get("kickoff_utc"),
        "ticker": leg.ticker, "side": leg.side, "rung": leg.line, "market": leg.market,
        "team": leg.team, "player_id": leg.player_id, "player_name": leg.player_name, "pos": leg.pos,
        "ts8": leg.ts8, "rk8": leg.rk8,
        "itt_open": ctx.itt_open, "itt_now": ctx.itt_now, "itt_move": m, "itt_close": ctx.itt_close,
        "odds_snap_age_min": ctx.odds_snap_age_min, "pin_last_update_age_min": ctx.pin_last_update_age_min,
        "qb_prev": ctx.qb_prev, "qb_expected": ctx.qb_expected, "qbchg_live": ctx.qbchg_live,
        "qb_confirmed": ctx.qb_confirmed, "qb_alarm": ctx.qb_alarm,
        "inj_snap_age_min": ctx.inj_snap_age_min, "inactives_seen": ctx.inactives_seen,
        "fvmax": ctx.fvmax, "fvs": ctx.fvs,
        "kalshi_mid": leg.kalshi_mid, "kalshi_ask": leg.kalshi_ask,
        "quote_age_s": leg.quote_age_s, "quote_width_c": leg.quote_width_c,
        "model_p": leg.model_p,
        "stale_checks_failed": fails, "requote_required": requote,
        "tags": tags, "action": action, "would_switch_to": None,
        "promoted": False, "stake_usd": 0.0,
        "outcome": None, "graded_utc": None,
    }


# ---------------- backtest helpers (mirror a4 / a5 jq programs) ----------------

def clustered(rows, f, key="g"):
    n = len(rows)
    if n < 2:
        return {"n": n}
    m = sum(f(r) for r in rows) / n
    groups = defaultdict(list)
    for r in rows:
        groups[r[key]].append(f(r))
    c = len(groups)
    if c < 2:
        return {"n": n, "mean": m}
    s = sum((sum(v) - len(v) * m) ** 2 for v in groups.values())
    se = math.sqrt(c / (c - 1) * s) / n
    return {"n": n, "mean": m, "se": se, "z": (m / se if se > 0 else None)}


def legs_for(rows, mk):
    out = []
    for r in rows:
        if mk == "b75" and r.get("b75") and r["b75"]["p"] >= 0.30:
            out.append(dict(r, y=r["b75"]["y"], p=r["b75"]["p"]))
        elif mk == "b100" and r.get("b100") and r["b100"]["p"] >= 0.15:
            out.append(dict(r, y=r["b100"]["y"], p=r["b100"]["p"]))
        elif mk in ("f80", "f85", "f90") and r.get(mk):
            out.append(dict(r, y=r[mk]["y"], p=r[mk]["p"]))
    return out


def oos_brier(rows, mk, flag, train=lambda r: r["s"] <= 2023, test=lambda r: r["s"] >= 2024, shrink=100):
    L = legs_for(rows, mk)
    tr = [r for r in L if train(r) and flag(r)]
    if not tr:
        return None
    raw = sum(r["y"] - r["p"] for r in tr) / len(tr)
    sh = raw * len(tr) / (len(tr) + shrink)
    te = []
    for r in L:
        if not test(r):
            continue
        q = min(0.999, max(0.001, r["p"] + sh)) if flag(r) else r["p"]
        te.append(dict(r, d=(r["p"] - r["y"]) ** 2 - (q - r["y"]) ** 2))
    return {"train_n": len(tr), "shift": sh, "raw_shift": raw, "gain": clustered(te, lambda r: r["d"])}


def main(argv):
    # usage: first_read_live_gate.py jn.jsonl   -> prints the a5 qbchg rows
    rows = [json.loads(l) for l in open(argv[1]) if l.strip()]
    for mk in ("b75", "b100"):
        print(mk, json.dumps(oos_brier(rows, mk, lambda r: r.get("qbchg") == 1)))


if __name__ == "__main__":
    main(sys.argv)
