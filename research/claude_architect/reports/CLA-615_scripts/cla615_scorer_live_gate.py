#!/usr/bin/env python3
"""CLA-615 prototype: arena official-scorer SOG term x live state, steam and news.

RESEARCH / SHADOW ONLY. It was never executed: the runner refuses python3. The jq passes in
README.md are the reference. It places no orders, sends no RFQs, opens no SQLite file and
reads no secrets. It writes one shadow JSONL row per candidate SOG leg.

Design verdict (report section 4): the rink term is LOG-ONLY. It never moves a probability,
never boosts a leg and never vetoes one. The live parts that do act are feed-integrity and
staleness gates (HOLD / REQUOTE / BLOCK) and an overdispersion guard on live SOG NO
ceilings.

Usage (shadow):
  python3 cla615_scorer_live_gate.py --legs legs.jsonl --rinks state241_YYYYMMDD.jsonl \
      --tape research/live_game/capture/YYYY-MM-DD.jsonl --out shadow_cla615_YYYYMMDD.jsonl
  python3 cla615_scorer_live_gate.py --selftest
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

SCHEMA = "cla615.nhl03.live.v1"

# ---- thresholds (all from the report; none are fitted on Dec 27+ data) ----
RINK_BUCKET_CUT = 0.008        # CLA-241 own-form bucket edge on e82
RINK_WEIGHT = 0.0              # log-only: walk-forward z -1.2 (live), -0.9 (pregame, CLA-241)
TAPE_MAX_AGE_S = 120           # last_play_age_s above this -> HOLD
FEED_MAX_AGE_S = 90            # player SOG count fetched more than 90 s ago -> HOLD
STEAM_TOTAL_GOALS = 0.25       # effective-total move since pool build -> REQUOTE
STEAM_ML_PP = 2.0              # no-vig moneyline move in pp since pool build -> REQUOTE
INTERMISSION_ONLY = True       # live SOG decisions only at the 1st or 2nd intermission
LIVE_NO_HAIRCUT = 0.02         # live Poisson NO-Over legs ran 1.6 pp short at p_over <= 0.15
LIVE_NO_MAX_POVER = 0.10       # after the haircut, a NO Over leg needs p_over + haircut <= this
LIVE_YES_MIN = 0.90            # live YES Over: Poisson p >= 0.90 (85-90% band hit 84% vs 88%)
POISSON_SCALE = 0.95           # cs fitted on Oct 28-Nov 30
FRAC_LEFT = {1: 0.6667, 2: 0.3333}


def utc(ts: str) -> datetime:
    return datetime.fromisoformat(ts[:19]).replace(tzinfo=timezone.utc)


def poisson_tail(lam: float, need: int) -> float:
    """P(X >= need) for X ~ Poisson(lam)."""
    if need <= 0:
        return 1.0
    acc, term = 0.0, math.exp(-lam)
    for i in range(need):
        if i > 0:
            term *= lam / i
        acc += term
    return max(0.0, 1.0 - acc)


@dataclass
class Rink:
    team: str
    e82: float
    n_eff: float
    seasons_same_sign: int
    cutoff: str

    @property
    def bucket(self) -> str:
        if self.e82 >= RINK_BUCKET_CUT:
            return "high"
        if self.e82 <= -RINK_BUCKET_CUT:
            return "low"
        return "mid"


def load_rinks(path: str) -> dict[str, Rink]:
    out: dict[str, Rink] = {}
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("kind") != "rink":
                continue
            out[r["team"]] = Rink(r["team"], float(r["e82"]), float(r["n_eff"]),
                                  int(r.get("seasons_same_sign", 0)), r["cutoff"])
    return out


@dataclass
class LiveState:
    period: int
    sec_remaining: int
    in_intermission: bool
    last_play_age_s: float
    score_mismatch: bool
    fetched_utc: str
    is_final: bool = False


@dataclass
class Leg:
    leg_id: str
    venue: str                    # "dabble" (SOG lives only there; Kalshi lists no SOG series)
    game_id: str
    game_date: str
    host: str
    player: str
    player_team: str
    is_home: bool
    side: str                     # "over" | "under"
    line: float                   # 0.5 / 1.5 / 2.5 / 3.5
    prior_rate: float             # pre-game SOG per game, strictly prior
    p_pregame: float              # production / market probability of the stated side
    sog_now: Optional[int] = None
    sog_now_fetched_utc: Optional[str] = None
    sog_alt_source: Optional[int] = None  # second feed (NHL api vs ESPN) for reconciliation
    total_open_eff: Optional[float] = None
    total_now_eff: Optional[float] = None
    ml_open_nv: Optional[float] = None
    ml_now_nv: Optional[float] = None
    news_since_build: list = field(default_factory=list)  # e.g. ["goalie_flip", "skater_scratch:<id>"]


def evaluate(leg: Leg, rinks: dict[str, Rink], state: Optional[LiveState], now_utc: str) -> dict:
    flags: list[str] = []
    action = "PASS"
    rk = rinks.get(leg.host)
    own = rinks.get(leg.player_team)

    # 1. rink term: log only
    rink_e = rk.e82 if rk else None
    if rk is None:
        flags.append("RINK_MISSING")

    # 2. news: re-quote, never shift (CLA-114, CLA-605)
    if any(n.startswith("skater_scratch") and leg.player in n for n in leg.news_since_build):
        action = "BLOCK"
        flags.append("OWN_SCRATCH")
    elif leg.news_since_build:
        action = "REQUOTE"
        flags.append("NEWS_SINCE_BUILD")

    # 3. steam: re-quote on a material move (the rink is unrelated to steam: r 0.10, n 117)
    if leg.total_open_eff is not None and leg.total_now_eff is not None:
        if abs(leg.total_now_eff - leg.total_open_eff) >= STEAM_TOTAL_GOALS:
            action = action if action == "BLOCK" else "REQUOTE"
            flags.append("TOTAL_STEAM")
    if leg.ml_open_nv is not None and leg.ml_now_nv is not None:
        if abs(leg.ml_now_nv - leg.ml_open_nv) * 100 >= STEAM_ML_PP:
            action = action if action == "BLOCK" else "REQUOTE"
            flags.append("ML_STEAM")

    p_live = None
    if state is not None and not state.is_final:
        # 4. feed integrity and staleness
        age_tape = state.last_play_age_s
        age_feed = None
        if leg.sog_now_fetched_utc:
            age_feed = (utc(now_utc) - utc(leg.sog_now_fetched_utc)).total_seconds()
        if state.score_mismatch:
            flags.append("SCORE_MISMATCH")
        if age_tape is not None and age_tape > TAPE_MAX_AGE_S:
            flags.append("TAPE_STALE")
        if age_feed is None or age_feed > FEED_MAX_AGE_S:
            flags.append("SOG_FEED_STALE")
        if leg.sog_alt_source is not None and leg.sog_now is not None and leg.sog_alt_source != leg.sog_now:
            flags.append("SOG_SOURCE_DISAGREE")  # 12.7% of games differ by >=1 team SOG at the final
        if INTERMISSION_ONLY and not state.in_intermission:
            flags.append("NOT_INTERMISSION")
        if any(f in flags for f in ("SCORE_MISMATCH", "TAPE_STALE", "SOG_FEED_STALE",
                                    "SOG_SOURCE_DISAGREE", "NOT_INTERMISSION")):
            if action != "BLOCK":
                action = "HOLD"
        # 5. live probability (rink weight 0; no in-game pace term: z +1.75 worse)
        if leg.sog_now is not None and state.period in FRAC_LEFT:
            k = int(math.floor(leg.line)) + 1
            need = k - leg.sog_now
            lam = POISSON_SCALE * leg.prior_rate * FRAC_LEFT[state.period] * math.exp(RINK_WEIGHT * (rink_e or 0.0))
            p_over = poisson_tail(lam, need)
            if need <= 0:
                p_over = 1.0
                flags.append("SETTLED_OVER")
            if leg.side == "over":
                p_live = p_over
                if p_live < LIVE_YES_MIN and need > 0 and action == "PASS":
                    action = "BELOW_BAR"
            else:
                p_live = 1.0 - min(1.0, p_over + LIVE_NO_HAIRCUT) if need > 0 else 0.0
                if need > 0 and p_over + LIVE_NO_HAIRCUT > LIVE_NO_MAX_POVER and action == "PASS":
                    action = "BELOW_BAR"
                if need <= 0:
                    action = "BLOCK"

    return {
        "schema": SCHEMA,
        "leg_id": leg.leg_id,
        "venue": leg.venue,
        "game_id": leg.game_id,
        "game_date": leg.game_date,
        "host_rink": leg.host,
        "player": leg.player,
        "is_home": leg.is_home,
        "side": leg.side,
        "line": leg.line,
        "p_pregame": leg.p_pregame,
        "p_live": p_live,
        "rink_e82": rink_e,
        "rink_bucket": rk.bucket if rk else None,
        "rink_cutoff": rk.cutoff if rk else None,
        "own_rink_e82": own.e82 if own else None,
        "rink_weight_applied": RINK_WEIGHT,
        "p_shift_from_rink": 0.0,
        "period": state.period if state else 0,
        "sog_now": leg.sog_now,
        "flags": flags,
        "action": action,
        "evaluated_utc": now_utc,
    }


def _selftest() -> int:
    rinks = {"CAR": Rink("CAR", -0.040, 300, 3, "2026-12-26"), "TOR": Rink("TOR", 0.002, 300, 1, "2026-12-26")}
    st = LiveState(period=2, sec_remaining=1200, in_intermission=True, last_play_age_s=30,
                   score_mismatch=False, fetched_utc="2026-12-20T02:00:00Z")
    base = dict(venue="dabble", game_id="g1", game_date="2026-12-20", host="CAR", player="p1",
                player_team="TOR", is_home=False, prior_rate=3.0, p_pregame=0.6,
                sog_now_fetched_utc="2026-12-20T02:00:30Z")
    now = "2026-12-20T02:01:00Z"
    ok = True
    # rink never shifts p
    r = evaluate(Leg(leg_id="a", side="over", line=2.5, sog_now=3, **base), rinks, st, now)
    ok &= r["p_shift_from_rink"] == 0.0 and r["rink_bucket"] == "low" and r["p_live"] == 1.0
    # NO Over 3.5 with 1 SOG after P2: lam = 0.95*3*0.3333 = 0.95, need 3 -> p_over ~0.072 + 0.02 <= 0.10
    r = evaluate(Leg(leg_id="b", side="under", line=3.5, sog_now=1, **base), rinks, st, now)
    ok &= r["action"] == "PASS" and abs(r["p_live"] - (1 - poisson_tail(0.95 * 3 * 0.3333, 3) - 0.02)) < 1e-9
    # stale feed -> HOLD
    r = evaluate(Leg(leg_id="c", side="under", line=3.5, sog_now=1, **{**base, "sog_now_fetched_utc": "2026-12-20T01:50:00Z"}), rinks, st, now)
    ok &= r["action"] == "HOLD" and "SOG_FEED_STALE" in r["flags"]
    # sources disagree -> HOLD
    r = evaluate(Leg(leg_id="d", side="under", line=3.5, sog_now=1, sog_alt_source=2, **base), rinks, st, now)
    ok &= r["action"] == "HOLD"
    # total steam pregame -> REQUOTE
    r = evaluate(Leg(leg_id="e", side="over", line=0.5, total_open_eff=6.0, total_now_eff=6.3, **base), rinks, None, now)
    ok &= r["action"] == "REQUOTE" and r["p_live"] is None
    # own scratch -> BLOCK
    r = evaluate(Leg(leg_id="f", side="over", line=0.5, news_since_build=["skater_scratch:p1"], **base), rinks, None, now)
    ok &= r["action"] == "BLOCK"
    # live period, not intermission -> HOLD
    st2 = LiveState(2, 600, False, 10, False, now)
    r = evaluate(Leg(leg_id="g", side="under", line=3.5, sog_now=1, **base), rinks, st2, now)
    ok &= r["action"] == "HOLD"
    print("selftest", "OK" if ok else "FAIL")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs")
    ap.add_argument("--rinks")
    ap.add_argument("--tape", help="live_state_v1 JSONL; latest row per event is used")
    ap.add_argument("--out")
    ap.add_argument("--now")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return _selftest()
    rinks = load_rinks(a.rinks)
    states: dict[str, LiveState] = {}
    if a.tape:
        with open(a.tape) as fh:
            for line in fh:
                try:
                    t = json.loads(line)
                except json.JSONDecodeError:
                    continue  # tape has a few truncated lines
                if t.get("sport", "").lower() not in ("nhl", "hockey"):
                    continue
                states[str(t.get("event_id"))] = LiveState(
                    period=int(t.get("period") or 0), sec_remaining=int(t.get("sec_remaining") or 0),
                    in_intermission=bool(t.get("in_intermission", False)),
                    last_play_age_s=float(t.get("last_play_age_s") or 0),
                    score_mismatch=bool(t.get("score_mismatch_sb_vs_pbp", False)),
                    fetched_utc=t.get("fetched_utc", ""), is_final=bool(t.get("is_final", False)))
    now = a.now or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(a.legs) as fh, open(a.out, "w") as out:
        for line in fh:
            d = json.loads(line)
            leg = Leg(**{k: v for k, v in d.items() if k in Leg.__dataclass_fields__})
            out.write(json.dumps(evaluate(leg, rinks, states.get(leg.game_id), now)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
