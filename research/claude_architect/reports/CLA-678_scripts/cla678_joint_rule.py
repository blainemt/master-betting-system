"""CLA-678 prototype: joint-probability and same-team credit rule for the GB-145
practical rule (live/sharp edition, CLA-642 v2).

Research / shadow only. Standard library only. NOT EXECUTED in the CLA-678
runner (python3 needs approval there); the golden values in _selftest() were
computed with inline jq (see README.md, pass P8 and the calculator call).

What it changes relative to CLA-642 (cla642_live_rule.py):
  * R7 (Kalshi NHL "<= 2 NO-points legs per team") is retired as a within-ticket
    survival rule. In the standard collection (all legs must hit) positive
    same-team dependence RAISES ticket survival. The add is instead priced:
    accept a same-team NHL NO-points add only if maker credit >= the joint
    breakeven bar (about 0.991 at rho 0.069), not the flat 1.00 same-game bar.
  * Adds p_ticket_joint (pairwise Bahadur correction, NHL same-team NO points
    only) next to p_ticket_indep in the audit. Display/audit only.
  * Dabble team-side cap (CLA-642 R7 shadow) retired.
  * Pool adapter that closes the fail-open defects found in the desk check
    (port_desk_check.md #1, #2, #4, #5, #6, #7, #16).

Nothing here changes a leg probability: p_leg is the current side mid.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence

SCHEMA_LEG = "cla678_leg.v1"
SCHEMA_PAIR = "cla678_pair.v1"
SCHEMA_TICKET = "cla678_ticket_joint.v1"

# Pre-specified prior: NHL box-score + production pmf, Oct 21 - Dec 2 2026,
# same-team residual correlation of "points <= 1" (P1, 27,320 pairs, SE 0.010).
# Estimated on data strictly before the Kalshi panel it was tested on.
RHO_NHL_SAME_TEAM_PTS_NO = 0.069
NHL_PTS_SERIES = ("KXNHLPTS",)
SAME_GAME_CREDIT_BAR = 1.00     # CLA-642 R8, every other same-game add
NEW_GAME_CREDIT_BAR = 0.97      # CLA-642 R8
WIDTH_MAX = 0.0501
QUOTE_AGE_MAX_MIN = 10.0
PROT_SECURE_ASK = 0.96
CORE6 = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
OFF_TICKET = {"NCAAB"}           # standing order: no NCAAB legs on live tickets
INJURY_PASS = {"not listed", "active"}
GAME_LINE_KINDS = {"spread", "total", "team_total", "moneyline", "game"}


@dataclass
class Leg:
    ticker: str
    side: str
    sport: str
    series: str
    kind: str
    game_key: str
    team: Optional[str]
    player_seg: Optional[str]
    protected: bool
    ask: Optional[float]
    bid: Optional[float]
    start_ts: Optional[float]
    quote_ts: float
    injury_status: Optional[str]
    phase: str
    live_p: Optional[float] = None
    live_state_ts: Optional[float] = None
    block: List[str] = field(default_factory=list)
    flag: List[str] = field(default_factory=list)

    @property
    def mid(self) -> Optional[float]:
        if self.ask is None:
            return None
        b = 0.0 if self.bid is None else self.bid
        return (self.ask + b) / 2.0

    @property
    def width(self) -> float:
        if self.ask is None:
            return 1.0
        b = 0.0 if self.bid is None else self.bid
        return self.ask - b

    @property
    def is_player_prop(self) -> bool:
        return self.player_seg is not None and self.kind not in GAME_LINE_KINDS

    @property
    def unit_key(self) -> str:
        if self.is_player_prop:
            return self.game_key + ":" + "".join(c for c in self.player_seg if not c.isdigit())
        return self.game_key + ":" + self.series

    @property
    def team_key(self) -> str:
        return self.game_key + ":" + (self.team or "?")


def _iso_ts(s: Optional[str]) -> Optional[float]:
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()


def leg_from_pool(d: dict, generated_ts: float) -> Leg:
    """Adapter from a prewarm pool leg (side_ask/side_bid/start_utc) to Leg.

    Team for player legs comes from the ticker's player segment (first 3
    letters), because the pool leaves `team` null on player legs (desk check #2).
    quote_ts falls back to the pool generation time until per-leg stamps exist.
    """
    ticker = d.get("ticker") or d.get("market_ticker") or ""
    parts = ticker.split("-")
    series = d.get("series") or parts[0]
    kind = (d.get("kind") or d.get("leg_type") or "").lower()
    player_seg = parts[2] if len(parts) > 2 and kind not in GAME_LINE_KINDS else None
    team = d.get("team") or (player_seg[:3] if player_seg else None)
    return Leg(
        ticker=ticker,
        side=(d.get("side") or "yes").lower(),
        sport=(d.get("sport") or "").upper(),
        series=series,
        kind=kind,
        game_key=d.get("game_key") or (parts[1] if len(parts) > 1 else ""),
        team=team,
        player_seg=player_seg,
        protected=bool(d.get("protected")) and series.endswith("PROT"),
        ask=d.get("side_ask"),
        bid=d.get("side_bid"),
        start_ts=_iso_ts(d.get("start_utc")),
        quote_ts=float(d.get("quote_ts") or generated_ts),
        injury_status=d.get("injury_status"),
        phase=d.get("phase") or "unknown",
    )


def gate(leg: Leg, now_ts: float) -> Leg:
    """CLA-642 leg gate with the desk-check fail-open defects closed.

    Hold/requote flags make the verdict HOLD_REQUOTE; blocks make it BLOCK.
    Missing evidence is NOT_EVALUATED (hold), never PASS.
    """
    b, f = leg.block, leg.flag
    if leg.sport not in CORE6:
        b.append("SCOPE_NOT_CORE6")
    if leg.sport in OFF_TICKET:
        b.append("NCAAB_OFF_TICKET")
    if leg.ask is None:
        b.append("NO_QUOTE")
    elif leg.width > WIDTH_MAX:
        b.append("WIDE_QUOTE")
    if leg.side == "yes" and leg.is_player_prop and not leg.protected:
        b.append("YES_PROP_NOT_PROT")
    if leg.is_player_prop:
        st = (leg.injury_status or "").strip().lower()
        if not st:
            f.append("INJURY_NOT_EVALUATED")
        elif st not in INJURY_PASS:
            b.append("OWN_INJURY_TAG")
    in_play = leg.phase != "pregame" or (leg.start_ts is not None and now_ts >= leg.start_ts)
    if in_play and (leg.live_p is None or leg.live_state_ts is None or now_ts - leg.live_state_ts > 60):
        b.append("LIVE_NEEDS_LIVE_P")
    if (now_ts - leg.quote_ts) / 60.0 > QUOTE_AGE_MAX_MIN:
        f.append("REQUOTE_STALE_QUOTE")
    if leg.kind in GAME_LINE_KINDS:
        f.append("SHARP_NOT_EVALUATED")  # pool has no per-market book last_update
    if leg.side == "yes" and leg.protected and leg.ask is not None and leg.ask < PROT_SECURE_ASK:
        f.append("PROT_UNDER_96")
    return leg


def verdict(leg: Leg) -> str:
    if leg.block:
        return "BLOCK"
    holds = {"REQUOTE_STALE_QUOTE", "INJURY_NOT_EVALUATED", "SHARP_NOT_EVALUATED"}
    if any(x in holds or x.startswith("HOLD") for x in leg.flag):
        return "HOLD_REQUOTE"
    return "ELIGIBLE"


def pair_rho(a: Leg, b: Leg) -> float:
    """Residual correlation used for the joint probability. Only NHL same-team
    NO points legs on different players carry a non-zero value (CLA-642 A2,
    CLA-678 P1/P3). NBA same-team, opposing-team and cross-game pairs are 0."""
    if a.unit_key == b.unit_key:
        return 0.0
    if (a.sport == b.sport == "NHL" and a.series in NHL_PTS_SERIES and b.series in NHL_PTS_SERIES
            and a.side == b.side == "no" and a.game_key == b.game_key and a.team and a.team == b.team):
        return RHO_NHL_SAME_TEAM_PTS_NO
    return 0.0


def pair_factor(pa: float, pb: float, rho: float) -> float:
    """P(both hit) / (pa*pb) for a pair with residual correlation rho."""
    if rho == 0.0:
        return 1.0
    return 1.0 + rho * math.sqrt((1 - pa) * (1 - pb) / (pa * pb))


def p_ticket_joint(legs: Sequence[Leg]) -> Dict[str, float]:
    """Product of mids, plus a second-order Bahadur correction over NHL
    same-team NO-points pairs. Exact for one pair; first-order for clusters."""
    ps = [lg.mid for lg in legs]
    p_ind = 1.0
    for p in ps:
        p_ind *= p
    corr = 0.0
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            r = pair_rho(legs[i], legs[j])
            if r:
                corr += pair_factor(ps[i], ps[j], r) - 1.0
    return {"p_ticket_indep": p_ind, "p_ticket_joint": p_ind * (1.0 + corr), "joint_corr": corr}


def same_team_credit_bar(ticket: Sequence[Leg], add: Leg) -> float:
    """Credit bar for adding `add` to `ticket`.

    New game: 0.97. Same game, no modelled dependence: 1.00.
    NHL same-team NO points: the joint breakeven 1 / (1 + sum of pair terms),
    i.e. the survival gain the dependence buys (about 0.991 at mids 0.877)."""
    same_game = [lg for lg in ticket if lg.game_key == add.game_key]
    if not same_game:
        return NEW_GAME_CREDIT_BAR
    gain = sum(pair_factor(lg.mid, add.mid, pair_rho(lg, add)) - 1.0 for lg in same_game)
    if gain <= 0.0:
        return SAME_GAME_CREDIT_BAR
    return 1.0 / (1.0 + gain)


def pair_row(a: Leg, b: Leg) -> dict:
    r = pair_rho(a, b)
    return {
        "schema": SCHEMA_PAIR,
        "ticker_a": a.ticker, "ticker_b": b.ticker,
        "game_key": a.game_key, "same_team": a.team == b.team,
        "p_a": a.mid, "p_b": b.mid, "rho": r,
        "p_both_indep": a.mid * b.mid,
        "p_both_joint": a.mid * b.mid * pair_factor(a.mid, b.mid, r),
        "credit_bar": 1.0 / pair_factor(a.mid, b.mid, r) if r else SAME_GAME_CREDIT_BAR,
    }


def ticket_row(legs: Sequence[Leg], now_ts: float, stake_usd: float, venue: str,
               protected_picks_on: bool) -> dict:
    v = venue.strip().lower()
    hard = []
    if v not in {"kalshi", "dabble"}:
        hard.append("UNKNOWN_VENUE")
    if v == "kalshi" and not protected_picks_on:
        hard.append("PROTECTED_PICKS_OFF")
    if v == "dabble" and len(legs) != 16:
        hard.append("DABBLE_NOT_16")
    units = [lg.unit_key for lg in legs]
    if len(set(units)) != len(units):
        hard.append("DUPLICATE_UNIT")
    if v == "kalshi" and any(verdict(lg) != "ELIGIBLE" for lg in legs):
        hard.append("NON_ELIGIBLE_LEG")
    pj = p_ticket_joint(legs) if all(lg.mid is not None for lg in legs) else {}
    return {
        "schema": SCHEMA_TICKET, "venue": v, "n_legs": len(legs),
        "games": len({lg.game_key for lg in legs}), "stake_usd": round(float(stake_usd), 2),
        **pj, "hard_fail": hard, "verdict": "FAIL" if hard else "PASS",
        "evaluated_ts": now_ts,
    }


def _selftest() -> None:
    def mk(tk, team, mid=0.877):
        return Leg(ticker=tk, side="no", sport="NHL", series="KXNHLPTS", kind="player_points",
                   game_key="26DEC20AAABBB", team=team, player_seg=tk.split("-")[2], protected=False,
                   ask=mid, bid=mid, start_ts=None, quote_ts=0.0, injury_status="Not listed",
                   phase="pregame")
    a = mk("KXNHLPTS-26DEC20AAABBB-AAAJSMITH9-2", "AAA")
    b = mk("KXNHLPTS-26DEC20AAABBB-AAAPJONES3-2", "AAA")
    c = mk("KXNHLPTS-26DEC20AAABBB-BBBKLEE7-2", "BBB")
    assert pair_rho(a, b) == RHO_NHL_SAME_TEAM_PTS_NO and pair_rho(a, c) == 0.0
    pr = pair_row(a, b)
    assert abs(pr["p_both_joint"] - 0.776572099) < 1e-6        # jq golden
    assert abs(pr["credit_bar"] - 0.990415) < 1e-4              # 0.769129 / 0.776572
    assert same_team_credit_bar([a], c) == SAME_GAME_CREDIT_BAR
    # six legs: two same-team pairs in two games + two singles (jq golden 0.46383418)
    legs = [a, b]
    for g in ("26DEC20CCCDDD", "26DEC20EEEFFF", "26DEC20GGGHHH"):
        x = mk("KXNHLPTS-%s-%sXA1-2" % (g, g[7:10]), g[7:10]); x.game_key = g
        legs.append(x)
    y = mk("KXNHLPTS-26DEC20CCCDDD-CCCXB2-2", "CCC"); y.game_key = "26DEC20CCCDDD"
    legs.append(y)
    pj = p_ticket_joint(legs)
    assert abs(pj["p_ticket_indep"] - 0.4549855) < 1e-6
    assert abs(pj["p_ticket_joint"] - 0.4638342) < 2e-4         # second-order vs exact pair product
    print("cla678 selftest ok")


if __name__ == "__main__":
    _selftest()
