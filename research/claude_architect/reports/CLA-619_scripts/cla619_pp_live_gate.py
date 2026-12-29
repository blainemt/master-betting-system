#!/usr/bin/env python3
"""CLA-619 shadow gate: NHL penalty / power-play value x sharp steam, lineup news, live state.

RESEARCH / SHADOW ONLY. This module never changes a leg probability (p_used is always the
Kalshi mid), never talks to Kalshi or any order path, never opens a database. It reads
JSON inputs prepared by other tools and writes shadow JSONL rows (schema cla619.nhl07.live.v1).

NOT EXECUTED in the authoring session (python3 needed approval in the parallel runner).
The logic mirrors the jq passes in README.md; run `python3 cla619_pp_live_gate.py --selftest`
before any use.

Gates (see report section 6):
  G1  steam freshness      BLOCK  NHL total / team total / booster legs on a stale quote
  G1b steam tail S619-1    LOG    NO Over 8.5 / 9.5 boosters when the sharp total moved up > 0.10 goals
  G2  lineup news          BLOCK  legs on a team whose PP regular was scratched < 20 min ago
  G2b PP-unit lint         LINT   two PP1 skaters of one team on one ticket
  G3  live event freeze    NOTRADE within 90 s of a goal / penalty
  G3b ladder vs tape       NOTRADE tape total below the Kalshi ladder's settled rungs
  G3c PP near line         NOTRADE active PP with >= 60 s left and rung within 2 goals
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from typing import Iterable

SCHEMA = "cla619.nhl07.live.v1"

# --- constants (report sections 4.1 and 6) -------------------------------------------------
PP_EXTRA_GOALS_PER_S = 0.00074      # generous; measured 0.00065 pre-Dec 9
STEAM_UP = 0.10                     # goals of implied-total move
STEAM_REQUOTE_MIN_DL = 0.05         # a sharp update that moved lambda this much invalidates older Kalshi reads
SHARP_MAX_AGE_S = 900
KALSHI_MAX_AGE_S = 300
NEWS_BLOCK_S = 1200                 # NBA lag carried over (CLA-114); unverified for NHL
PP1_THRESHOLD = 0.20
PP2_THRESHOLD = 0.10
LIVE_EVENT_FREEZE_S = 90
LIVE_PP_MIN_LEFT_S = 60
LIVE_NEAR_LINE_GOALS = 2
TAPE_MAX_PLAY_AGE_S = 120


# --- penalty intervals and live state ------------------------------------------------------
def penalty_duration(ptype: str) -> int:
    if ptype in ("Minor", "Bench"):
        return 120
    if ptype == "Double Minor":
        return 240
    if ptype == "Major":
        return 300
    return 0  # Misconduct, Game misconduct: no power play


def penalty_intervals(pens: list[dict], home_id: str, away_id: str, max_period: int = 3) -> list[dict]:
    """Coincidental penalties at the same clock second cancel pairwise (jq `ivs`).

    pens: [{"t": elapsed_game_seconds, "tm": team_id, "ty": penaltyType, "per": period}]
    returns [{"tm": penalized_team, "d": seconds, "s0": start}]
    """
    by_t: dict[int, list[dict]] = {}
    for p in pens:
        if p.get("per", 1) > max_period:
            continue
        d = penalty_duration(p["ty"])
        if d <= 0:
            continue
        by_t.setdefault(int(p["t"]), []).append({"tm": p["tm"], "d": d})
    out: list[dict] = []
    for t in sorted(by_t):
        grp = by_t[t]
        h = sorted(x["d"] for x in grp if x["tm"] == home_id)
        a = sorted(x["d"] for x in grp if x["tm"] == away_id)
        c = min(len(h), len(a))
        out += [{"tm": home_id, "d": d, "s0": t} for d in h[c:]]
        out += [{"tm": away_id, "d": d, "s0": t} for d in a[c:]]
    return out


@dataclass
class PPState:
    side: str            # "home" (home on PP), "away", "ev"
    pp_left_s: float     # nominal seconds left for the PP side (0 at even strength)
    n_active: int


def pp_state(intervals: list[dict], goals: list[dict], s: float, home_id: str, away_id: str) -> PPState:
    """Leak-free state at elapsed second s (jq E3).

    A minor ends early only on an opposing power-play goal already scored (t <= s).
    pp_left uses the nominal end, never a future goal.
    """
    active = []
    for iv in intervals:
        if not (iv["s0"] <= s < iv["s0"] + iv["d"]):
            continue
        if iv["d"] == 120:
            ended = any(
                g["tm"] != iv["tm"] and g.get("str") == "power-play" and iv["s0"] < g["t"] <= s
                for g in goals
            )
            if ended:
                continue
        active.append(iv)
    n_h = sum(1 for iv in active if iv["tm"] == home_id)   # penalties against home
    n_a = sum(1 for iv in active if iv["tm"] == away_id)
    if n_h > n_a:
        side, pen_team = "away", home_id
    elif n_a > n_h:
        side, pen_team = "home", away_id
    else:
        return PPState("ev", 0.0, len(active))
    left = max(iv["s0"] + iv["d"] - s for iv in active if iv["tm"] == pen_team)
    return PPState(side, float(left), len(active))


# --- Poisson helpers -----------------------------------------------------------------------
def poisson_tail(n: int, lam: float) -> float:
    """P(N >= n), N ~ Poisson(lam)."""
    if n <= 0:
        return 1.0
    p = math.exp(-lam)
    s = 0.0
    for j in range(n):
        s += p
        p *= lam / (j + 1)
    return max(0.0, 1.0 - s)


def solve_lambda(n: int, target: float, lo: float = 0.0001, hi: float = 12.0, iters: int = 40) -> float:
    for _ in range(iters):
        c = (lo + hi) / 2
        if poisson_tail(n, c) < target:
            lo = c
        else:
            hi = c
    return (lo + hi) / 2


def american_to_prob(odds: float | str) -> float:
    x = float(odds)
    return (-x) / (-x + 100.0) if x < 0 else 100.0 / (x + 100.0)


def steam_lambda(line: float, over_odds, under_odds) -> float:
    """Implied total lambda from a devigged Over price at a half-goal line (jq `lam`)."""
    po, pu = american_to_prob(over_odds), american_to_prob(under_odds)
    p_over = po / (po + pu)
    return solve_lambda(int(math.floor(line + 0.5)), p_over, 0.5, 12.0)


def pp_dp(mid: float, need_n: int, pp_left_s: float, side: str) -> float:
    """Logged-only PP-state price shift for an Over-k rung (report 4.2)."""
    if side == "ev" or need_n <= 0 or not (0.02 < mid < 0.98):
        return 0.0
    lam = solve_lambda(need_n, mid)
    return poisson_tail(need_n, lam + PP_EXTRA_GOALS_PER_S * pp_left_s) - mid


# --- gates ---------------------------------------------------------------------------------
def pp_unit(pp1: float | None) -> str:
    if pp1 is None:
        return "none"
    if pp1 >= PP1_THRESHOLD:
        return "PP1"
    if pp1 >= PP2_THRESHOLD:
        return "PP2"
    return "none"


def steam_class(steam: float | None) -> str | None:
    if steam is None:
        return None
    if steam > STEAM_UP:
        return "up"
    if steam < -STEAM_UP:
        return "down"
    return "flat"


@dataclass
class Leg:
    ticker: str
    side: str
    rung: float | None
    leg_kind: str            # player_points | total | team_total | booster | spread | winner
    team: str | None
    player: str | None
    mid: float
    ask: float | None
    bid: float | None
    kalshi_read_ts: float    # unix seconds
    slate_date: str
    pp1: float | None = None


@dataclass
class GameCtx:
    lam_open: float | None
    lam_now: float | None
    sharp_update_ts: float | None          # book_last_update of the snapshot behind lam_now
    last_big_move_ts: float | None         # latest sharp update with |d lambda| >= STEAM_REQUOTE_MIN_DL
    xo: float | None = None
    vac_pp: dict = field(default_factory=dict)       # team -> summed as-of PP rate of scratched PP1 regulars
    news_ts: dict = field(default_factory=dict)      # team -> unix seconds the change was first visible
    absentees: dict = field(default_factory=dict)    # team -> [names]


def gate_pregame(leg: Leg, g: GameCtx, now: float) -> dict:
    flags: list[str] = []
    steam = None if (g.lam_open is None or g.lam_now is None) else g.lam_now - g.lam_open
    sharp_age = None if g.sharp_update_ts is None else now - g.sharp_update_ts
    k_age = now - leg.kalshi_read_ts
    after = None if g.last_big_move_ts is None else leg.kalshi_read_ts >= g.last_big_move_ts
    if leg.leg_kind in ("total", "team_total", "booster"):
        if after is False or (sharp_age is not None and sharp_age > SHARP_MAX_AGE_S) or k_age > KALSHI_MAX_AGE_S \
                or sharp_age is None:
            flags.append("BLOCK_G1_STEAM_STALE")
        if leg.side == "no" and leg.rung in (8.5, 9.5) and steam is not None and steam > STEAM_UP:
            flags.append("LOG_S619_STEAM_UP")
    vac = g.vac_pp.get(leg.team or "", 0.0)
    nts = g.news_ts.get(leg.team or "")
    news_age = None if nts is None else now - nts
    if vac > 0 and nts is not None:
        if (news_age is not None and news_age < NEWS_BLOCK_S) or leg.kalshi_read_ts < nts + NEWS_BLOCK_S:
            flags.append("BLOCK_G2_LINEUP_REQUOTE")
    decision = "BLOCK" if any(f.startswith("BLOCK") for f in flags) else ("LOG" if flags else "PASS")
    return {
        "lam_open": g.lam_open, "lam_now": g.lam_now, "steam": steam, "steam_class": steam_class(steam),
        "sharp_age_s": sharp_age, "kalshi_after_steam": after, "kalshi_age_s": k_age, "xo": g.xo,
        "vac_pp": vac, "news_age_s": news_age, "absentees": g.absentees.get(leg.team or "", []),
        "flags": flags, "decision": decision,
    }


@dataclass
class LiveCtx:
    s: float                       # elapsed regulation seconds
    total: int                     # tape total
    tape_mismatch: bool
    tape_play_age_s: float | None
    ladder: list[tuple[float, float]]   # [(k, yes_bid)] for Over-k rungs of this game
    last_goal_wc: float | None
    last_pen_wc: float | None
    state: PPState


def ladder_total(ladder: list[tuple[float, float]]) -> float | None:
    settled = [k for k, yb in ladder if yb is not None and yb >= 0.99]
    return (max(settled) + 0.5) if settled else None


def gate_live(leg: Leg, lc: LiveCtx, quote_ts: float) -> dict:
    flags: list[str] = []
    ages = [quote_ts - w for w in (lc.last_goal_wc, lc.last_pen_wc) if w is not None and w <= quote_ts]
    last_age = min(ages) if ages else None
    if last_age is not None and last_age < LIVE_EVENT_FREEZE_S:
        flags.append("NOTRADE_G3_EVENT")
    lt = ladder_total(lc.ladder)
    tape_ok = (not lc.tape_mismatch) and (lt is None or lc.total >= lt) and \
        (lc.tape_play_age_s is None or lc.tape_play_age_s < TAPE_MAX_PLAY_AGE_S)
    if not tape_ok:
        flags.append("NOTRADE_G3_TAPE")
    need_n = None
    dp = None
    if leg.leg_kind in ("total", "booster") and leg.rung is not None:
        need_n = int(round(leg.rung + 0.5 - lc.total))
        dp = pp_dp(leg.mid, need_n, lc.state.pp_left_s, lc.state.side)
        if lc.state.side != "ev" and lc.state.pp_left_s >= LIVE_PP_MIN_LEFT_S and 0 < need_n <= LIVE_NEAR_LINE_GOALS:
            flags.append("NOTRADE_G3_PP_NEAR")
    return {
        "pp_side": lc.state.side, "pp_left_s": lc.state.pp_left_s, "last_event_age_s": last_age,
        "ladder_total": lt, "tape_ok": tape_ok, "need_n": need_n, "pp_dp": dp,
        "flags": flags, "decision": "BLOCK" if flags else "PASS",
    }


def lint_ticket(legs: Iterable[Leg]) -> list[str]:
    """G2b: at most one PP1 skater per team per ticket; caller switches player (never a tighter rung)."""
    seen: dict[str, str] = {}
    out = []
    for lg in legs:
        if lg.leg_kind != "player_points" or pp_unit(lg.pp1) != "PP1" or not lg.team:
            continue
        if lg.team in seen:
            out.append(f"LINT_G2B_PP_UNIT:{lg.team}:{seen[lg.team]}+{lg.ticker}")
        else:
            seen[lg.team] = lg.ticker
    return out


def shadow_row(leg: Leg, phase: str, ts_iso: str, gate: dict, pp1: float | None = None) -> dict:
    row = {
        "schema": SCHEMA, "ts": ts_iso, "slate_date": leg.slate_date, "ticker": leg.ticker,
        "side": leg.side, "rung": leg.rung, "leg_kind": leg.leg_kind, "phase": phase,
        "mid": leg.mid, "ask": leg.ask, "bid": leg.bid, "p_used": leg.mid,
        "pp1": pp1 if pp1 is not None else leg.pp1, "pp_unit": pp_unit(pp1 if pp1 is not None else leg.pp1),
        "outcome": None, "pp_driven": None, "mech": None,
    }
    for k in ("lam_open", "lam_now", "steam", "steam_class", "sharp_age_s", "kalshi_after_steam", "kalshi_age_s",
              "xo", "vac_pp", "news_age_s", "absentees", "pp_side", "pp_left_s", "last_event_age_s",
              "ladder_total", "tape_ok", "need_n", "pp_dp"):
        row[k] = gate.get(k)
    row["flags"] = gate.get("flags", [])
    row["decision"] = gate.get("decision", "PASS")
    return row


# --- self-test -----------------------------------------------------------------------------
def _selftest() -> int:
    fails = 0

    def check(name, cond):
        nonlocal fails
        if not cond:
            fails += 1
            print("FAIL", name)
        else:
            print("ok  ", name)

    H, A = "11", "5"
    pens = [
        {"t": 1145, "tm": H, "ty": "Minor", "per": 2},   # coincidental roughing pair (report E1 example)
        {"t": 1145, "tm": A, "ty": "Minor", "per": 2},
        {"t": 2007, "tm": H, "ty": "Minor", "per": 3},   # real PP for away
        {"t": 2500, "tm": A, "ty": "Misconduct", "per": 3},
    ]
    iv = penalty_intervals(pens, H, A)
    check("coincidental pair cancels, misconduct ignored", iv == [{"tm": H, "d": 120, "s0": 2007}])
    goals_none: list[dict] = []
    st = pp_state(iv, goals_none, 2050, H, A)
    check("away on PP at 2050 with 77 s left", st.side == "away" and abs(st.pp_left_s - 77) < 1e-9)
    goals_pp = [{"t": 2060, "tm": A, "str": "power-play"}]
    check("PP still on at 2050 when the PP goal is in the future (no look-ahead)",
          pp_state(iv, goals_pp, 2050, H, A).side == "away")
    check("PP over at 2070 after the PP goal", pp_state(iv, goals_pp, 2070, H, A).side == "ev")
    major = penalty_intervals([{"t": 100, "tm": A, "ty": "Major", "per": 1}], H, A)
    check("major not ended by PP goal",
          pp_state(major, [{"t": 150, "tm": H, "str": "power-play"}], 200, H, A).side == "home")

    check("poisson tail n<=0", poisson_tail(0, 2.0) == 1.0)
    lam = solve_lambda(3, 0.40)
    check("solve_lambda inverts tail", abs(poisson_tail(3, lam) - 0.40) < 1e-6)
    # DK example from report: o5.5 -135 / u5.5 +114 -> lambda near 6
    l_open = steam_lambda(5.5, -135, 114)
    check("steam lambda plausible", 5.5 < l_open < 7.0)
    # rung needing 9 goals at 10c (pre-game-like): full-PP shift under 1c (report 4.1)
    check("deep tail rung PP shift < 0.01", 0 < pp_dp(0.10, 9, 120, "home") < 0.01)
    # rung needing 1 goal late at 10c: shift is several cents -> why G3c freezes near-line states
    check("need-1 late rung PP shift > 0.03", pp_dp(0.10, 1, 120, "home") > 0.03)
    check("ev shift is zero", pp_dp(0.40, 2, 120, "ev") == 0.0)

    now = 1_800_000_000.0
    g = GameCtx(lam_open=6.0, lam_now=6.2, sharp_update_ts=now - 100, last_big_move_ts=now - 100)
    boost = Leg("KXNHLTOTAL-26DEC26AAABBB-9", "no", 8.5, "booster", None, None, 0.83, 0.84, 0.82, now - 200,
                "2026-12-26")
    r = gate_pregame(boost, g, now)
    check("G1 blocks a Kalshi read older than the last sharp move", "BLOCK_G1_STEAM_STALE" in r["flags"])
    check("S619-1 logged on steam up", "LOG_S619_STEAM_UP" in r["flags"])
    fresh = Leg(boost.ticker, "no", 8.5, "booster", None, None, 0.83, 0.84, 0.82, now - 30, "2026-12-26")
    r2 = gate_pregame(fresh, g, now)
    check("G1 passes a fresh read", "BLOCK_G1_STEAM_STALE" not in r2["flags"] and r2["decision"] == "LOG")

    g2 = GameCtx(6.0, 6.0, now - 60, now - 3600, vac_pp={"NJ": 0.3}, news_ts={"NJ": now - 600},
                 absentees={"NJ": ["X"]})
    pl = Leg("KXNHLPTS-26DEC26NJDET-NJAB1-2", "no", 2, "player_points", "NJ", "A B", 0.88, 0.89, 0.87, now - 30,
             "2026-12-26", pp1=0.15)
    check("G2 blocks inside 20 min of lineup news", "BLOCK_G2_LINEUP_REQUOTE" in gate_pregame(pl, g2, now)["flags"])

    t1 = Leg("T1", "yes", 1, "player_points", "NJ", "P1", 0.8, 0.81, 0.79, now, "2026-12-26", pp1=0.25)
    t2 = Leg("T2", "yes", 1, "player_points", "NJ", "P2", 0.8, 0.81, 0.79, now, "2026-12-26", pp1=0.30)
    t3 = Leg("T3", "yes", 1, "player_points", "DET", "P3", 0.8, 0.81, 0.79, now, "2026-12-26", pp1=0.30)
    check("G2b flags two PP1 skaters of one team", len(lint_ticket([t1, t2, t3])) == 1)

    # T1 case from the report: tape 3 goals, ladder settled through 3.5 -> tape stale
    lc = LiveCtx(s=2500, total=3, tape_mismatch=False, tape_play_age_s=30,
                 ladder=[(1.5, 0.99), (2.5, 0.99), (3.5, 0.99), (4.5, 0.90)],
                 last_goal_wc=now - 94, last_pen_wc=None, state=PPState("ev", 0, 0))
    live_leg = Leg("KXNHLTOTAL-x-9", "no", 9.5, "total", None, None, 0.99, 0.995, 0.99, now, "2026-12-10")
    rl = gate_live(live_leg, lc, now)
    check("G3b catches tape behind ladder", "NOTRADE_G3_TAPE" in rl["flags"])
    lc2 = LiveCtx(2500, 4, False, 30, [(3.5, 0.99)], now - 30, None, PPState("home", 100, 1))
    near = Leg("KXNHLTOTAL-x-6", "yes", 5.5, "total", None, None, 0.45, 0.46, 0.44, now, "2026-12-10")
    rl2 = gate_live(near, lc2, now)
    check("G3 event freeze and PP near-line", "NOTRADE_G3_EVENT" in rl2["flags"] and "NOTRADE_G3_PP_NEAR" in rl2["flags"])

    row = shadow_row(boost, "pre", "2026-12-26T22:00:00Z", r)
    check("shadow row p_used is the mid", row["p_used"] == boost.mid and row["schema"] == SCHEMA)
    print("selftest:", "PASS" if fails == 0 else f"{fails} FAIL")
    return 1 if fails else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs", help="JSONL of candidate legs (Leg fields)")
    ap.add_argument("--games", help="JSON {event_key: GameCtx fields}")
    ap.add_argument("--now", type=float, help="unix seconds (default: max kalshi_read_ts)")
    ap.add_argument("--out", help="shadow JSONL output path (under research/ only)")
    a = ap.parse_args(argv)
    if a.selftest:
        return _selftest()
    if not (a.legs and a.games and a.out):
        ap.error("--legs, --games and --out are required unless --selftest")
    with open(a.games) as fh:
        games = {k: GameCtx(**v) for k, v in json.load(fh).items()}
    legs = []
    with open(a.legs) as fh:
        for line in fh:
            line = line.strip()
            if line:
                d = json.loads(line)
                legs.append((d.pop("game_key"), Leg(**d)))
    now = a.now or max(lg.kalshi_read_ts for _, lg in legs)
    import datetime as _dt
    ts_iso = _dt.datetime.fromtimestamp(now, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(a.out, "a") as out:
        for key, lg in legs:
            g = games.get(key)
            if g is None:
                continue
            out.write(json.dumps(shadow_row(lg, "pre", ts_iso, gate_pregame(lg, g, now))) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
