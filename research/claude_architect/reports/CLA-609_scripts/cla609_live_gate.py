"""CLA-609 NBA-08 live/sharp shadow gate (research prototype; NEVER EXECUTED in the parallel runner).

Shadow only: p_leg is always the Kalshi mid, p_shift is always 0, stake_delta_usd is always 0.
No network calls, no orders, no RFQs, no database access. Inputs are plain JSONL files written by
existing research jobs (pool legs, ESPN/official injury snapshot rows, as-of feature rows).

Reference implementation: the inline jq shadow stage in the CLA-609 report, section 8.2.
"""
from __future__ import annotations

import argparse
import json
import time
from dataclasses import dataclass, field, asdict
from typing import Iterable

SCHEMA = "cla609.nba08.live.v1"
TIER_CUTS = (0.19139903846153847, 0.33872974683544305)  # scs terciles of the CLA-145 feature sample
VSC_THRESHOLD = 8.0          # vacated self-created attempts per game
MAX_QUOTE_AGE_MIN = 10       # re-quote if the leg's last quote is older than this
MAX_WIDTH_C = 5              # CLA-125 quote-width trap
MAX_INJURY_SNAPSHOT_AGE_MIN = 20
CREATOR_WINDOW_GAMES = 6     # same absence window as the CLA-330 backtest
MIN_PRIOR_MINUTES = 20.0     # an Out only counts if the player averaged 20+ minutes over his previous 10


def tier_of(scs: float | None) -> str | None:
    if scs is None:
        return None
    if scs >= TIER_CUTS[1]:
        return "high"
    if scs >= TIER_CUTS[0]:
        return "mid"
    return "low"


@dataclass
class Leg:
    ticker: str
    game: str
    team: str
    player_id: str
    player: str
    market: str          # player_points | player_assists | player_threes | ...
    rung: float
    side: str            # yes | no
    bid: float
    ask: float
    quote_ts: int        # unix seconds of the last quote
    tip_ts: int
    protected: bool


@dataclass
class Features:
    player_id: str
    scs: float | None          # as-of self-created attempt share (games strictly before the slate)
    sc36: float | None         # self-created attempts per 36 minutes
    min20: float | None
    last_game_index: int | None  # 0 = team's most recent game; must be < CREATOR_WINDOW_GAMES


@dataclass
class Status:
    player_id: str
    team: str
    status: str                # Out | Doubtful | Questionable | Day-To-Day | Not listed
    stamp_ts: int | None       # ESPN item stamp or official-report edition time
    seen_ts: int               # when our archive captured it
    prior10_minutes: float


@dataclass
class ShadowRow:
    schema: str
    slate: str
    t_eval: int
    ticker: str
    game: str
    team: str
    player: str
    market: str
    rung: float
    side: str
    mid: float
    ask: float
    width_c: int
    quote_age_min: int
    mins_to_tip: int
    tier: str | None
    scs: float | None
    vsc_out: float
    n_out: int
    news_after_quote: bool
    injury_snapshot_age_min: int | None
    own_status: str
    flags: list[str] = field(default_factory=list)
    p_leg: float = 0.0
    p_shift: float = 0.0
    stake_delta_usd: float = 0.0
    action: str = "NONE"


def vacated_self_created(team: str, leg_player: str, statuses: Iterable[Status],
                         feats: dict[str, Features]) -> tuple[float, int, list[Status]]:
    outs = [s for s in statuses
            if s.team == team and s.player_id != leg_player
            and s.status.startswith("Out") and s.prior10_minutes >= MIN_PRIOR_MINUTES]
    total = 0.0
    for s in outs:
        f = feats.get(s.player_id)
        if f is None or f.sc36 is None or f.min20 is None:
            continue
        if f.last_game_index is None or f.last_game_index >= CREATOR_WINDOW_GAMES:
            continue  # long-term absences are already in the teammates' own history
        total += f.sc36 * f.min20 / 36.0
    return total, len(outs), outs


def evaluate(leg: Leg, feats: dict[str, Features], statuses: list[Status], t_eval: int,
             slate: str, snapshot_ts: int | None) -> ShadowRow:
    mid = round((leg.bid + leg.ask) / 2, 3)
    own = next((s for s in statuses if s.player_id == leg.player_id), None)
    own_status = own.status if own else "Not listed"
    f = feats.get(leg.player_id)
    tier = tier_of(f.scs if f else None)
    vsc, n_out, outs = vacated_self_created(leg.team, leg.player_id, statuses, feats)
    news_after = any((s.stamp_ts or s.seen_ts) > leg.quote_ts for s in outs)
    snap_age = None if snapshot_ts is None else int((t_eval - snapshot_ts) / 60)
    row = ShadowRow(
        schema=SCHEMA, slate=slate, t_eval=t_eval, ticker=leg.ticker, game=leg.game, team=leg.team,
        player=leg.player, market=leg.market, rung=leg.rung, side=leg.side, mid=mid, ask=leg.ask,
        width_c=round((leg.ask - leg.bid) * 100), quote_age_min=int((t_eval - leg.quote_ts) / 60),
        mins_to_tip=int((leg.tip_ts - t_eval) / 60), tier=tier, scs=None if f is None else f.scs,
        vsc_out=round(vsc, 1), n_out=n_out, news_after_quote=news_after,
        injury_snapshot_age_min=snap_age, own_status=own_status, p_leg=mid)
    fl = row.flags
    if leg.side == "yes" and leg.market.startswith("player_") and not leg.protected:
        fl.append("I1_PROT_REQUIRED")
    if own_status.startswith(("Out", "Doubtful")):
        fl.append("G1_OWN_LISTED_OUT")
    elif own_status.startswith(("Questionable", "Day-To-Day", "GTD")):
        fl.append("G1_OWN_DTD")
    if row.width_c > MAX_WIDTH_C:
        fl.append("G0_WIDE_QUOTE")
    if row.quote_age_min > MAX_QUOTE_AGE_MIN:
        fl.append("G0_STALE_QUOTE_REQUOTE")
    if snap_age is None or snap_age > MAX_INJURY_SNAPSHOT_AGE_MIN:
        fl.append("G3_INJURY_SNAPSHOT_STALE")
    if news_after:
        fl.append("G2_NEWS_AFTER_QUOTE_REQUOTE")
    if f is None or f.scs is None:
        fl.append("NO_FEATURE")
    if leg.market == "player_points" and vsc >= VSC_THRESHOLD and tier in ("high", "mid"):
        fl.append("S1_INHERIT_YES_RANK_UP" if leg.side == "yes" else "S1_INHERIT_NO_CEILING_VETO")
    if leg.market == "player_points" and vsc >= VSC_THRESHOLD and tier == "low":
        fl.append("S2_LOW_CREATOR_NO_INHERIT")
    if leg.market == "player_assists" and leg.side == "yes" and tier == "high":
        fl.append("S3_HIGH_CREATOR_AST_YES_WATCH")
    if leg.side == "no" and leg.market.startswith("player_"):
        fl.append("V_PLAYER_NO_CEILING_BANNED_ON_KALSHI")
    return row


def read_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--legs", required=True)
    ap.add_argument("--features", required=True)
    ap.add_argument("--statuses", required=True)
    ap.add_argument("--slate", required=True)
    ap.add_argument("--snapshot-ts", type=int, default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    feats = {r["player_id"]: Features(**r) for r in read_jsonl(a.features)}
    statuses = [Status(**r) for r in read_jsonl(a.statuses)]
    t_eval = int(time.time())
    with open(a.out, "w", encoding="utf-8") as out:
        for r in read_jsonl(a.legs):
            row = evaluate(Leg(**r), feats, statuses, t_eval, a.slate, a.snapshot_ts)
            out.write(json.dumps(asdict(row)) + "\n")


if __name__ == "__main__":
    main()
