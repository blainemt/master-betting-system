"""CLA-591 prototype: QB off-target x live sharp-market gate (SHADOW ONLY).

NOT EXECUTED (python was refused in the Claude Architect runner on 2026-12-28).
Run the doctests / write unit tests before trusting any line of this.

Research only. This module never places orders, never sends RFQs, never opens
SQLite files, and never reads credentials. It consumes:
  * a candidate leg list (dicts, see LegIn),
  * a per-team "QB context" dict built from the CLA-217 as-of table,
  * Odds API featured-odds snapshots already on disk (open + latest),
  * optional injury-status rows (ESPN / official report) with stamps,
  * optional live_state_v1 tape rows,
and emits one shadow row per leg (schema SHADOW_FIELDS) with a verdict in
{PASS, FLAG, BLOCK, UNVERIFIED}. Verdicts are advisory; nothing here edits a
pool or a ticket.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
import statistics
from typing import Iterable, Optional

UTC = dt.timezone.utc

# ---- thresholds (from CLA-591 report section 4; change only with a new ledger entry)
OPEN_MIN_AGE_H = 48          # open snapshot must be 2-8 days before kickoff
OPEN_MAX_AGE_H = 192
SHARP_MAX_AGE_MIN = 20       # Pinnacle market_last_update older than this pre-tip => stale
SHARP_P90_AGE_MIN = 15       # observed p90 at the close snapshot, 2021-2023
SNAPSHOT_MAX_AGE_MIN = 30    # our own featured-odds pull must be fresher than this
ITT_DROP_ALARM = -2.5        # team implied total drop => QB-change alarm (22/32 = 69% precision)
ITT_DROP_WATCH = -1.5        # watch level (38/118 = 32% precision)
BOOK_QUORUM = 4              # books needed for a consensus line
STARTER_CONFIRM_MIN_BEFORE = 90   # inactive lists ~90 min before kickoff
PROT_MIN_ASK_QB_YES = 0.96   # existing rule, re-confirmed by CLA-406
MAX_QB_LINKED_YES_PER_PASSER = 2  # CLA-406 lint (exposure, not hit rate)

SHADOW_FIELDS = [
    "run_ts_utc", "leg_id", "ticker", "side", "sport", "family", "player_id",
    "team", "passer_id", "event_id", "kickoff_utc", "minutes_to_kick",
    "ask", "model_p", "p_used",
    "acc_bucket", "acc_w10", "acc_nohist", "inacc_shrunk",
    "expected_starter", "listed_starter", "starter_confirmed", "starter_change",
    "itt_open", "itt_now", "itt_move", "tl_move", "sharp_book", "sharp_age_min",
    "snapshot_age_min", "n_books", "steam_flag",
    "injury_event", "injury_stamp_utc", "injury_age_min",
    "in_game", "tape_age_s", "tape_mismatch",
    "verdict", "reasons", "shadow_p_adj", "would_change_ticket",
]


@dataclasses.dataclass
class LegIn:
    leg_id: str
    ticker: str
    side: str            # "yes" / "no"
    family: str          # qb_pass | recv | td | team_total | side | game_total | other
    player_id: Optional[str]
    team: str
    passer_id: Optional[str]   # the QB this leg depends on (own team) or None
    event_id: str
    kickoff_utc: dt.datetime
    ask: Optional[float]
    model_p: Optional[float]
    is_prot: bool


def _parse(ts: Optional[str]) -> Optional[dt.datetime]:
    if not ts:
        return None
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))


def implied_team_total(total: float, home_spread_oddsapi: float, is_home: bool) -> float:
    """Odds API home spread is negative for a home favourite.

    >>> implied_team_total(48.0, -3.0, True)
    25.5
    >>> implied_team_total(48.0, -3.0, False)
    22.5
    """
    sg = 1.0 if is_home else -1.0
    return total / 2.0 - sg * home_spread_oddsapi / 2.0


def consensus_line(rows: list[dict], event_id: str) -> Optional[dict]:
    """Median home spread and total over books in one snapshot; Pinnacle kept separately."""
    sp = [r["point"] for r in rows if r["event_id"] == event_id and r["market"] == "spreads"
          and r["outcome"] == r["home_team"]]
    tl = [r["point"] for r in rows if r["event_id"] == event_id and r["market"] == "totals"
          and r["outcome"] == "Over"]
    if len(sp) < BOOK_QUORUM or len(tl) < BOOK_QUORUM:
        return None
    pin = [r for r in rows if r["event_id"] == event_id and r["bookmaker"] == "pinnacle"]
    pin_lu = max((_parse(r.get("market_last_update")) for r in pin), default=None, key=lambda x: x or dt.datetime.min.replace(tzinfo=UTC))
    # kickoff from the LATEST row for the event (stale commence_time trap)
    ct = max(_parse(r["commence_time"]) for r in rows if r["event_id"] == event_id)
    return {"sp": statistics.median(sp), "tl": statistics.median(tl), "n_books": len(set(
        r["bookmaker"] for r in rows if r["event_id"] == event_id)), "pin_lu": pin_lu, "kickoff": ct}


def evaluate_leg(leg: LegIn, now: dt.datetime, qb_ctx: dict, open_line: Optional[dict],
                 now_line: Optional[dict], snapshot_ts: Optional[dt.datetime],
                 injuries: list[dict], tape: Optional[dict], is_home: bool,
                 ticket_passer_counts: dict) -> dict:
    """Return one shadow row. qb_ctx: {bk, w10, nh, inacc, expected_starter, listed_starter,
    starter_confirmed} for leg.team. injuries: rows {player_id, team, status, stamp_utc, is_qb}.
    tape: latest live_state_v1 row for the event or None."""
    reasons: list[str] = []
    verdict = "PASS"

    def worst(v: str) -> None:
        nonlocal verdict
        order = {"PASS": 0, "FLAG": 1, "UNVERIFIED": 2, "BLOCK": 3}
        if order[v] > order[verdict]:
            verdict = v

    mtk = (leg.kickoff_utc - now).total_seconds() / 60.0
    qb_dep = leg.family in ("qb_pass", "recv", "td", "team_total", "side") and leg.passer_id is not None

    # G0 standing rules (already enforced elsewhere; repeated so the shadow row is self-contained)
    if leg.side == "yes" and leg.family in ("qb_pass", "recv", "td") and not leg.is_prot:
        worst("BLOCK"); reasons.append("G0_yes_prop_not_prot")
    if leg.side == "yes" and leg.family == "qb_pass" and leg.ask is not None and leg.ask < PROT_MIN_ASK_QB_YES:
        worst("BLOCK"); reasons.append("G0_prot_qb_yes_under_96c")

    # G1 in-game: NFL in-game legs are UNMODELED; CLA-406 measured -11.1 pp vs ask
    in_game = mtk <= 0
    tape_age = tape_mis = None
    if in_game:
        worst("BLOCK"); reasons.append("G1_nfl_in_game_unmodeled")
        if tape:
            tape_age = tape.get("last_play_age_s"); tape_mis = tape.get("score_mismatch_sb_vs_pbp")

    # G2 staleness of our sharp snapshot
    snap_age = None if snapshot_ts is None else (now - snapshot_ts).total_seconds() / 60.0
    sharp_age = None
    if now_line is None or snap_age is None or snap_age > SNAPSHOT_MAX_AGE_MIN:
        worst("UNVERIFIED"); reasons.append("G2_no_fresh_sharp_snapshot")
    else:
        if now_line.get("pin_lu") is not None:
            sharp_age = (now - now_line["pin_lu"]).total_seconds() / 60.0
            if sharp_age > SHARP_MAX_AGE_MIN and 0 < mtk < 180:
                worst("FLAG"); reasons.append("G2_pinnacle_stale")
        if now_line["n_books"] < BOOK_QUORUM:
            worst("UNVERIFIED"); reasons.append("G2_book_quorum")

    # G3 steam on the team implied total (QB-change detector, not a hit-rate adjuster)
    itt_o = itt_n = mv = tlmv = None
    steam = "none"
    if open_line and now_line:
        itt_o = implied_team_total(open_line["tl"], open_line["sp"], is_home)
        itt_n = implied_team_total(now_line["tl"], now_line["sp"], is_home)
        mv = itt_n - itt_o
        tlmv = now_line["tl"] - open_line["tl"]
        if mv <= ITT_DROP_ALARM:
            steam = "alarm"
        elif mv <= ITT_DROP_WATCH:
            steam = "watch"

    # G4 starter identity (the only channel that moved lines in 2021-2023)
    change = qb_ctx.get("listed_starter") not in (None, qb_ctx.get("expected_starter"))
    confirmed = bool(qb_ctx.get("starter_confirmed"))
    qb_inj = [i for i in injuries if i.get("team") == leg.team and i.get("is_qb")]
    last_inj = max(qb_inj, key=lambda i: i["stamp_utc"], default=None)
    inj_age = None if last_inj is None else (now - _parse(last_inj["stamp_utc"])).total_seconds() / 60.0
    if qb_dep:
        if steam == "alarm" and not confirmed:
            worst("BLOCK"); reasons.append("G4_itt_drop_alarm_starter_unconfirmed")
        elif steam == "watch" and not confirmed:
            worst("FLAG"); reasons.append("G4_itt_drop_watch")
        if last_inj is not None and inj_age is not None and inj_age < 20 and not confirmed:
            # CLA-114: Kalshi moves 10-20 min after the ESPN stamp; our archive lags ~21 min
            worst("BLOCK"); reasons.append("G4_fresh_qb_injury_news_requote")
        if leg.family == "qb_pass" and change:
            worst("BLOCK"); reasons.append("G4_qb_leg_on_non_starter")
        if mtk < STARTER_CONFIRM_MIN_BEFORE and not confirmed:
            worst("UNVERIFIED"); reasons.append("G4_inactives_not_seen")

    # G5 exposure lint (CLA-406 / CLA-312): no accuracy-based veto
    if qb_dep and leg.side == "yes":
        n = ticket_passer_counts.get(leg.passer_id, 0)
        if n >= MAX_QB_LINKED_YES_PER_PASSER:
            worst("FLAG"); reasons.append("G5_passer_cluster_cap")

    # Shadow-only probability note: accuracy bucket does NOT adjust p (six nulls on NFL-01).
    p_used = leg.ask if leg.ask is not None else leg.model_p
    if leg.model_p is not None and leg.ask is not None:
        p_used = min(leg.model_p, leg.ask)   # min(model, mid/ask) anchor rule (CLA-184)

    return {
        "run_ts_utc": now.isoformat(), "leg_id": leg.leg_id, "ticker": leg.ticker, "side": leg.side,
        "sport": "NFL", "family": leg.family, "player_id": leg.player_id, "team": leg.team,
        "passer_id": leg.passer_id, "event_id": leg.event_id, "kickoff_utc": leg.kickoff_utc.isoformat(),
        "minutes_to_kick": round(mtk, 1), "ask": leg.ask, "model_p": leg.model_p, "p_used": p_used,
        "acc_bucket": qb_ctx.get("bk"), "acc_w10": qb_ctx.get("w10"), "acc_nohist": qb_ctx.get("nh"),
        "inacc_shrunk": qb_ctx.get("inacc"), "expected_starter": qb_ctx.get("expected_starter"),
        "listed_starter": qb_ctx.get("listed_starter"), "starter_confirmed": confirmed,
        "starter_change": change, "itt_open": itt_o, "itt_now": itt_n, "itt_move": mv, "tl_move": tlmv,
        "sharp_book": "pinnacle", "sharp_age_min": sharp_age, "snapshot_age_min": snap_age,
        "n_books": None if now_line is None else now_line["n_books"], "steam_flag": steam,
        "injury_event": None if last_inj is None else last_inj.get("status"),
        "injury_stamp_utc": None if last_inj is None else last_inj.get("stamp_utc"),
        "injury_age_min": inj_age, "in_game": in_game, "tape_age_s": tape_age, "tape_mismatch": tape_mis,
        "verdict": verdict, "reasons": reasons, "shadow_p_adj": None, "would_change_ticket": None,
    }


def write_shadow(rows: Iterable[dict], path: str) -> None:
    """Append-only JSONL; never overwrite (immutable pre-bet snapshot rule)."""
    with open(path, "a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps({k: r.get(k) for k in SHADOW_FIELDS}, default=str) + "\n")


if __name__ == "__main__":
    import doctest
    doctest.testmod()
