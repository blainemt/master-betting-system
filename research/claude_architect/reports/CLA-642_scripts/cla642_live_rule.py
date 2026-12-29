#!/usr/bin/env python3
"""CLA-642 prototype: the GB-145 "practical rule from the experiments", live/sharp edition.

Research / shadow only. NOT EXECUTED in the CLA-642 runner (python3 needs approval there);
every number in the report comes from the inline jq passes listed in README.md.

What it does (pure functions, no network, no orders, no RFQs, no SQLite):
  1. leg_gate()        -> per-leg verdict BLOCK / HOLD_REQUOTE / ELIGIBLE (+ flags)
  2. build_ticket()    -> new-game-first sequencer with team caps and capped-player switching
  3. requote_guard()   -> judge one RFQ re-quote after an added leg (best-maker presence)
  4. ticket_audit()    -> pre-bet audit record (schema cla642_ticket_audit.v1)
  5. postmortem()      -> attribute each missed leg after settlement

Standing rules are hard-coded: Protected Picks on every Kalshi parlay, *PROT on every YES
player prop, no NCAAB legs on live tickets, Dabble exactly 16 legs, a capped player is
replaced by a different player (never by a tighter rung), stakes in dollars.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable

SCHEMA_LEG = "cla642_live_rule_leg.v1"
SCHEMA_TICKET = "cla642_ticket_audit.v1"

# ---- thresholds (section 4 of the report) -------------------------------------------
MAX_QUOTE_AGE_MIN = 10.0          # Kalshi side quote age at submit
MAX_SHARP_AGE_MIN_GAME_LINE = 30.0  # per-market book last_update age (not cache mtime)
NEWS_HOLD_MIN = 20.0              # after any Out/Doubtful stamp in the same game (CLA-114/635)
NHL_GOALIE_HOLD = True            # NHL legs wait for confirmed starters (~2:30 PM PT)
SHARP_MOVE_HOLD_PP = 2.0          # book move since our Kalshi quote that forces a re-quote
MAX_WIDTH = 0.05                  # side ask - bid
PROT_SECURE_ASK = 0.96            # *PROT YES counted as a secure 90%+ leg only at 96c+
BAND_LO, BAND_HI = 0.85, 0.97     # stacking band (98c+ padding stopped, CLA-178)
NHL_SAME_TEAM_NO_POINTS_CAP = 2   # per team per ticket (rho +0.12 same-team, section 3.1)
DABBLE_SAME_TEAM_SIDE_CAP = 2     # per team-side per 16-leg slip (shadow, section 3.6)
DABBLE_LEGS = 16
REQUOTE_MIN_CREDIT_NEW_GAME = 0.97
REQUOTE_MIN_CREDIT_SAME_GAME = 1.00  # same-game add must not cost payout at all
FULL_CREDIT_MAX_POSTED = 25.0     # above this, fills paid 25-85% of posted (CLA-178)
SUBMIT_WITHIN_S = 60.0            # last re-quote to submit


@dataclass
class Leg:
    ticker: str
    side: str                 # "yes" / "no"
    sport: str                # NBA NFL NHL NCAAB NCAAF MLB
    game_key: str
    leg_type: str             # prot_yes_floor, player_no_ceiling, tail_total_no, spread_no, ...
    ask: float
    bid: float
    quote_ts: float           # unix seconds of the side quote we would price from
    start_ts: float
    protected: bool = False
    player: str | None = None
    team: str | None = None   # team code for player legs; None for game lines
    phase: str = "pregame"    # pregame / live
    live_p: float | None = None        # live-state probability (CLA-617 NHL Poisson, CLA-602/605 NBA tables)
    live_state_ts: float | None = None
    injury_status: str = "Not listed"
    sharp_p: float | None = None
    sharp_book_last_update_ts: float | None = None
    sharp_move_pp_since_quote: float | None = None
    flags: list = field(default_factory=list)

    @property
    def mid(self) -> float:
        return (self.ask + self.bid) / 2.0

    @property
    def width(self) -> float:
        return self.ask - self.bid

    @property
    def unit_key(self) -> str:
        return f"{self.game_key}:{self.player or self.ticker.split('-')[0]}"

    @property
    def team_key(self) -> str:
        return f"{self.game_key}:{self.team or 'GAME'}"

    @property
    def is_player_prop(self) -> bool:
        return self.player is not None


def kappa(leg: Leg) -> float:
    """Survival cost per unit of payout: ln(mid)/ln(ask). Lower is better; 1.0 = fair."""
    return math.log(max(leg.mid, 1e-6)) / math.log(max(min(leg.ask, 0.999999), 1e-6))


def leg_gate(leg: Leg, now_ts: float, game_news: dict[str, float]) -> dict:
    """Per-leg verdict. game_news maps game_key -> unix ts of the latest Out/Doubtful stamp."""
    block, flag = [], []
    sp = leg.sport.upper()
    if sp not in {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}:
        block.append("NON_CORE_SPORT")
    if sp == "NCAAB":
        block.append("NCAAB_OFF_TICKET")
    if leg.side == "yes" and leg.is_player_prop and not leg.protected:
        block.append("YES_PROP_NOT_PROT")
    if leg.width > MAX_WIDTH + 1e-9:
        block.append("WIDE_QUOTE")
    if leg.injury_status not in ("Not listed", "Active", "", None):
        block.append("OWN_INJURY_TAG")          # void risk on its own *PROT floor
    if leg.phase != "pregame":
        fresh_live = (leg.live_p is not None and leg.live_state_ts is not None
                      and now_ts - leg.live_state_ts <= 60)
        if not fresh_live:
            block.append("LIVE_NEEDS_LIVE_P")    # live ask misleads (-5.5 pp, CLA-635)
    # freshness: probabilities come from the CURRENT mid only; never carried forward
    age_min = (now_ts - leg.quote_ts) / 60.0
    if age_min > MAX_QUOTE_AGE_MIN:
        flag.append("REQUOTE_STALE_QUOTE")
    t_news = game_news.get(leg.game_key)
    if t_news is not None and (now_ts - t_news) / 60.0 < NEWS_HOLD_MIN:
        flag.append("HOLD_GAME_NEWS")            # whole game re-quoted, no probability shift
    if leg.sharp_book_last_update_ts is not None and leg.leg_type in ("spread_no", "tail_total_no",
                                                                       "team_total_no", "team_total_yes",
                                                                       "moneyline"):
        if (now_ts - leg.sharp_book_last_update_ts) / 60.0 > MAX_SHARP_AGE_MIN_GAME_LINE:
            flag.append("SHARP_STALE")
    if leg.sharp_move_pp_since_quote is not None and abs(leg.sharp_move_pp_since_quote) >= SHARP_MOVE_HOLD_PP:
        flag.append("HOLD_SHARP_MOVE")           # steam passes through; wait for Kalshi to follow
    if leg.protected and leg.side == "yes" and leg.ask < PROT_SECURE_ASK:
        flag.append("PROT_UNDER_96")
    if not (BAND_LO <= leg.mid <= BAND_HI):
        flag.append("OUT_OF_BAND")
    if block:
        verdict = "BLOCK"
    elif any(f.startswith("HOLD") or f == "REQUOTE_STALE_QUOTE" for f in flag):
        verdict = "HOLD_REQUOTE"
    else:
        verdict = "ELIGIBLE"
    return {"schema": SCHEMA_LEG, "ticker": leg.ticker, "side": leg.side, "sport": sp,
            "game_key": leg.game_key, "team_key": leg.team_key, "unit_key": leg.unit_key,
            "leg_type": leg.leg_type, "p_leg": round(leg.mid, 4), "ask": leg.ask, "width": round(leg.width, 4),
            "quote_age_min": round(age_min, 1), "minutes_to_start": round((leg.start_ts - now_ts) / 60.0, 1),
            "kappa": round(kappa(leg), 4), "block": block, "flag": flag, "verdict": verdict}


def build_ticket(legs: Iterable[Leg], gates: dict[str, dict], target_posted: float,
                 max_legs: int = 12, used_units: set | None = None) -> list[Leg]:
    """New-game-first sequencer. Only ELIGIBLE legs. One leg per unit (player or line family).
    NHL: at most 2 player NO points legs per team. Capped player -> different player, never a
    tighter rung on the same player (the same unit is simply skipped)."""
    used_units = set(used_units or ())
    pool = [l for l in legs if gates[l.ticker]["verdict"] == "ELIGIBLE"
            and "OUT_OF_BAND" not in gates[l.ticker]["flag"]]
    pool.sort(key=lambda l: (kappa(l), -l.mid))
    ticket: list[Leg] = []
    games, team_counts = set(), {}
    posted = 1.0
    for pass_same_game in (False, True):
        for l in pool:
            if len(ticket) >= max_legs or posted >= target_posted:
                return ticket
            if l in ticket or l.unit_key in used_units:
                continue
            if (l.game_key in games) != pass_same_game:
                continue
            if (l.sport.upper() == "NHL" and l.is_player_prop and l.side == "no"
                    and team_counts.get(l.team_key, 0) >= NHL_SAME_TEAM_NO_POINTS_CAP):
                continue
            ticket.append(l)
            used_units.add(l.unit_key)
            games.add(l.game_key)
            team_counts[l.team_key] = team_counts.get(l.team_key, 0) + 1
            posted /= l.ask
    return ticket


def requote_guard(before: dict, after: dict, added: Leg, same_game: bool) -> dict:
    """before/after: {"best_mult": float, "best_maker": str, "makers": {maker: mult}, "ts": float}.
    Credit = (after / before) / (1 / ask_added). Accept only if the best maker from `before`
    is still quoting and credit clears the bar."""
    face = 1.0 / added.ask
    credit = (after["best_mult"] / before["best_mult"]) / face if before["best_mult"] > 0 else 0.0
    maker_kept = before.get("best_maker") in after.get("makers", {})
    bar = REQUOTE_MIN_CREDIT_SAME_GAME if same_game else REQUOTE_MIN_CREDIT_NEW_GAME
    ok = maker_kept and credit >= bar and after["best_mult"] > before["best_mult"]
    if before["best_mult"] * face > FULL_CREDIT_MAX_POSTED:
        reason_extra = "ABOVE_25X_PARTIAL_CREDIT_EXPECTED"
    else:
        reason_extra = None
    return {"credit": round(credit, 4), "maker_kept": maker_kept, "accept": ok,
            "note": reason_extra, "same_game": same_game}


def ticket_audit(ticket: list[Leg], gates: dict[str, dict], now_ts: float, stake_usd: float,
                 protected_picks_on: bool, last_requote_ts: float, venue: str = "kalshi") -> dict:
    hard = []
    if venue == "kalshi" and not protected_picks_on:
        hard.append("PROTECTED_PICKS_OFF")
    if venue == "dabble" and len(ticket) != DABBLE_LEGS:
        hard.append("DABBLE_NOT_16")
    if any(gates[l.ticker]["verdict"] != "ELIGIBLE" for l in ticket):
        hard.append("NON_ELIGIBLE_LEG")
    if now_ts - last_requote_ts > SUBMIT_WITHIN_S:
        hard.append("REQUOTE_TOO_OLD")
    units = [l.unit_key for l in ticket]
    if len(units) != len(set(units)):
        hard.append("DUPLICATE_UNIT")
    if venue == "dabble":
        tside = {}
        for l in ticket:
            k = (l.team_key, l.side)
            tside[k] = tside.get(k, 0) + 1
        if any(v > DABBLE_SAME_TEAM_SIDE_CAP for v in tside.values()):
            hard.append("DABBLE_TEAM_SIDE_CLUSTER")   # shadow-only flag until promoted
    p_ticket = math.prod(l.mid for l in ticket)
    posted = 1.0 / math.prod(l.ask for l in ticket) if ticket else 0.0
    return {"schema": SCHEMA_TICKET, "venue": venue, "n_legs": len(ticket),
            "games": len({l.game_key for l in ticket}), "p_ticket_indep": round(p_ticket, 5),
            "posted_mult": round(posted, 3), "stake_usd": round(stake_usd, 2),
            "max_quote_age_min": max((gates[l.ticker]["quote_age_min"] for l in ticket), default=None),
            "hard_fail": hard, "verdict": "PASS" if not hard else "FAIL",
            "legs": [gates[l.ticker] for l in ticket]}


def postmortem(audit: dict, outcomes: dict[str, int], news_after_lock: dict[str, bool],
               live_moves: dict[str, float]) -> list[dict]:
    """Attribute each missed leg. outcomes: ticker -> 1 hit / 0 miss / -1 void."""
    out = []
    misses_by_team = {}
    for g in audit["legs"]:
        if outcomes.get(g["ticker"]) == 0:
            misses_by_team[g["team_key"]] = misses_by_team.get(g["team_key"], 0) + 1
    for g in audit["legs"]:
        y = outcomes.get(g["ticker"])
        if y != 0:
            continue
        cause = "PRICED_RISK"                      # leg lost at its mid; no process error
        if g["quote_age_min"] > MAX_QUOTE_AGE_MIN:
            cause = "STALE_QUOTE_AT_SUBMIT"
        elif news_after_lock.get(g["game_key"]):
            cause = "NEWS_AFTER_LOCK"
        elif misses_by_team.get(g["team_key"], 0) >= 2:
            cause = "SAME_TEAM_CLUSTER"
        elif "PROT_UNDER_96" in g["flag"]:
            cause = "PROT_UNDER_96"
        out.append({"ticker": g["ticker"], "cause": cause, "p_leg": g["p_leg"],
                    "live_move_pp": live_moves.get(g["ticker"])})
    return out


if __name__ == "__main__":
    # Tiny self-check (synthetic legs only; nothing is fetched).
    t0 = 1_798_400_000.0
    legs = [
        Leg("KXNHLPTS-26DEC28AAABBB-AAAX1-1", "no", "NHL", "26DEC28AAABBB", "player_no_ceiling",
            0.91, 0.89, t0 - 60, t0 + 7200, player="X1", team="AAA"),
        Leg("KXNHLPTS-26DEC28AAABBB-AAAX2-1", "no", "NHL", "26DEC28AAABBB", "player_no_ceiling",
            0.92, 0.90, t0 - 60, t0 + 7200, player="X2", team="AAA"),
        Leg("KXNHLPTS-26DEC28AAABBB-AAAX3-1", "no", "NHL", "26DEC28AAABBB", "player_no_ceiling",
            0.93, 0.91, t0 - 60, t0 + 7200, player="X3", team="AAA"),
        Leg("KXNBAREBPROT-26DEC28CCCDDD-CCCY1-2", "yes", "NBA", "26DEC28CCCDDD", "prot_yes_floor",
            0.97, 0.95, t0 - 1200, t0 + 9000, protected=True, player="Y1", team="CCC"),
    ]
    gates = {l.ticker: leg_gate(l, t0, {}) for l in legs}
    for g in gates.values():
        print(g["ticker"], g["verdict"], g["flag"])
    tk = build_ticket(legs, gates, target_posted=50.0)
    assert len([l for l in tk if l.team == "AAA"]) <= NHL_SAME_TEAM_NO_POINTS_CAP
    assert gates[legs[3].ticker]["verdict"] == "HOLD_REQUOTE"   # 20-minute-old quote
    print("ok", [l.ticker for l in tk])
