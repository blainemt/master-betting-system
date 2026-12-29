"""CLA-599 prototype: 8+ defender box rate (NFL-09) x live sharp-market gate.

SHADOW ONLY. NOT EXECUTED: python3 needed approval in the Claude Architect
runner on 2026-12-28, so nothing here has been run. Write and run the unit
tests sketched at the bottom before trusting any line.

Research only. This module never places orders, never sends or accepts RFQs,
never opens SQLite files, never reads credentials or environment variables.
Inputs are plain dicts already on disk (candidate legs, Odds API featured-odds
snapshots, injury rows with stamps, optional live_state_v1 tape rows). Output
is one shadow row per leg with a verdict in {PASS, FLAG, HOLD, BLOCK,
UNVERIFIED}. Verdicts are advisory and never edit a pool or a ticket.

What the box rate does here: nothing that changes a verdict. Six briefs
(CLA-135, 225, 320, 414, 506, 599) found it null on floors, ceilings,
breakouts and totals. No 2026 box count exists in the repo, and the rate is
uncorrelated with sharp line moves (CLA-599 section 3.4). It is carried as an
inert tag (BOX8_*) so a forward shadow can test it if a 2026 source appears.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import math
from typing import Optional

UTC = dt.timezone.utc

# ---- thresholds (CLA-599 report section 5; change only with a new ledger entry)
SNAPSHOT_MAX_AGE_MIN = 30        # our featured-odds pull must be this fresh
SHARP_MAX_AGE_MIN = 20           # Pinnacle market_last_update, last 3 h (CLA-591)
SHARP_WINDOW_H = 3
INJURY_FRESH_MIN = 20            # CLA-114: Kalshi reprices 10-20 min after the stamp
INACTIVES_MIN_BEFORE = 90        # NFL inactive lists ~90 min before kickoff
RB_SHARE_FOR_VACANCY = 0.10      # CLA-081 vacancy definition
MARGIN_MOVE_REQUOTE = 1.0        # points of team margin since the open
ITT_DROP_QB_ALARM = -2.5         # CLA-591: 22/32 were starter changes
TAPE_MAX_AGE_S = 60              # CLA-124 stale-score trap
PROT_MIN_ASK_YES = 0.96          # standing *PROT YES rule (CLA-276/296)
MIN_ASK_YES = 0.85               # no sub-85c YES
LIVE_NO_MIN_P = 0.95             # in-play NO ceiling needs halftime model >= 0.95
LIVE_NO_VOLUME_VETO = 1.25       # first-half carries / expected half carries
BOX_LIGHT_Z = -0.45              # CLA-225 week-centred cuts (inert tags)
BOX_HEAVY_Z = 0.45
DABBLE_LEGS = 16

# Halftime state model M1, fitted on all 2026 weeks 7-16 before Dec 27
# (h4_m1_coefs.json): logit(p) = logit(q_pre) + b0 + b1*need + b2*lc
#   need = (k - y1) / k, lc = ln((c1 + 1) / (vol4 / 2 + 1))
M1 = {"YES": (2.412, -4.106, 1.055), "NO": (-2.953, 3.174, -0.722)}

SHADOW_FIELDS = [
    "run_ts_utc", "leg_id", "ticker", "side", "family", "player_id", "team",
    "event_id", "kickoff_utc", "minutes_to_kick", "is_prot", "ask", "mid",
    "model_p", "p_used", "rung",
    "box8_d8z", "box8_tag",
    "rb_vacancy_share", "rb_vacancy_fresh", "rated_after_inactives",
    "team_rb_questionable", "injury_event", "injury_age_min",
    "margin_open", "margin_now", "margin_move", "itt_move", "total_move",
    "snapshot_age_min", "sharp_age_min", "n_books",
    "in_game", "period", "tape_age_s", "y1", "c1", "vol4",
    "need", "lc", "p_half", "cr",
    "verdict", "reasons", "shadow_p_adj", "would_change_ticket",
]

ORDER = {"PASS": 0, "FLAG": 1, "HOLD": 2, "UNVERIFIED": 3, "BLOCK": 4}


@dataclasses.dataclass
class Leg:
    leg_id: str
    ticker: str
    side: str                 # "yes" | "no"
    family: str               # "rush" | "pass" | "recv" | "td" | "game" | ...
    player_id: Optional[str]
    team: str
    event_id: str
    kickoff_utc: dt.datetime
    rung: Optional[float]     # yards threshold for player props
    ask: Optional[float]
    mid: Optional[float]
    model_p: Optional[float]
    model_ts_utc: Optional[dt.datetime]   # when model_p was computed
    is_prot: bool
    sport: str = "NFL"


def logit(p: float) -> float:
    p = min(max(p, 0.01), 0.99)
    return math.log(p / (1 - p))


def sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-z))


def box_tag(d8z: Optional[float]) -> str:
    """Inert tag. Never changes a verdict.

    >>> box_tag(None), box_tag(-0.6), box_tag(0.0), box_tag(0.5)
    ('NO_BOX_SOURCE', 'BOX8_DEF_LIGHT', 'BOX8_DEF_MID', 'BOX8_DEF_HEAVY')
    """
    if d8z is None:
        return "NO_BOX_SOURCE"
    if d8z <= BOX_LIGHT_Z:
        return "BOX8_DEF_LIGHT"
    if d8z >= BOX_HEAVY_Z:
        return "BOX8_DEF_HEAVY"
    return "BOX8_DEF_MID"


def halftime_p(q_pre: float, side: str, rung: float, y1: float, c1: int,
               vol4: Optional[float]) -> tuple[float, float, float]:
    """M1 halftime probability for a leg still undecided at half.

    Returns (p_half, need, lc). Caller must check the leg is undecided
    (y1 < rung for both YES floors and NO ceilings).

    >>> round(halftime_p(0.85, "yes", 50, 0, 3, 10)[0], 2) < 0.6
    True
    """
    vol4 = vol4 if vol4 else 10.0
    need = (rung - y1) / rung
    lc = math.log((c1 + 1) / (vol4 / 2 + 1))
    b0, b1, b2 = M1["YES" if side == "yes" else "NO"]
    return sigmoid(logit(q_pre) + b0 + b1 * need + b2 * lc), need, lc


def margin_for_team(home_spread_oddsapi: float, is_home: bool) -> float:
    """Odds API home spread is negative for a home favourite.

    >>> margin_for_team(-3.0, True), margin_for_team(-3.0, False)
    (3.0, -3.0)
    """
    return -home_spread_oddsapi if is_home else home_spread_oddsapi


def _age_min(now: dt.datetime, ts: Optional[dt.datetime]) -> Optional[float]:
    return None if ts is None else (now - ts).total_seconds() / 60


def evaluate(leg: Leg, now: dt.datetime, ctx: dict) -> dict:
    """One shadow row.

    ctx keys (all optional; a missing key degrades to UNVERIFIED, never PASS):
      d8z, is_home, open_home_spread, now_home_spread, open_total, now_total,
      snapshot_ts, sharp_last_update, n_books,
      rb_vacancy_share, rb_vacancy_fresh, inactives_ts,
      team_rb_questionable (bool: a 10%+ share RB is Q/D/O and inactives not out),
      injury_rows: [{"team", "pos", "status", "stamp_utc"}],
      in_game, period, tape_ts, y1, c1, vol4
    """
    reasons: list[str] = []
    verdict = "PASS"

    def bump(v: str, why: str) -> None:
        nonlocal verdict
        reasons.append(why)
        if ORDER[v] > ORDER[verdict]:
            verdict = v

    mtk = (leg.kickoff_utc - now).total_seconds() / 60
    row = {k: None for k in SHADOW_FIELDS}
    row.update(run_ts_utc=now.isoformat(), leg_id=leg.leg_id, ticker=leg.ticker,
               side=leg.side, family=leg.family, player_id=leg.player_id,
               team=leg.team, event_id=leg.event_id,
               kickoff_utc=leg.kickoff_utc.isoformat(), minutes_to_kick=mtk,
               is_prot=leg.is_prot, ask=leg.ask, mid=leg.mid,
               model_p=leg.model_p, rung=leg.rung)

    # G5 structure (standing orders; these are not new rules)
    if leg.sport not in ("NFL", "NCAAF", "NBA", "NHL", "MLB", "NCAAB"):
        bump("BLOCK", "SPORT_OUT_OF_SCOPE")
    if leg.sport == "NCAAB":
        bump("BLOCK", "NCAAB_EXCLUDED_LIVE")
    if leg.side == "yes" and leg.player_id and not leg.is_prot:
        bump("BLOCK", "YES_PROP_NOT_PROT")
    if leg.side == "yes" and leg.ask is not None:
        if leg.is_prot and leg.ask < PROT_MIN_ASK_YES:
            bump("BLOCK", "PROT_YES_ASK_UNDER_96C")
        elif leg.ask < MIN_ASK_YES:
            bump("BLOCK", "YES_ASK_UNDER_85C")

    # p_used = min(model, mid) (CLA-184); never above the market
    p_candidates = [p for p in (leg.model_p, leg.mid) if p is not None]
    row["p_used"] = min(p_candidates) if p_candidates else None
    if row["p_used"] is None:
        bump("UNVERIFIED", "NO_PROBABILITY")

    # G0 box tag (inert)
    row["box8_d8z"] = ctx.get("d8z")
    row["box8_tag"] = box_tag(ctx.get("d8z"))
    reasons.append(row["box8_tag"])

    # G2 staleness
    snap_age = _age_min(now, ctx.get("snapshot_ts"))
    sharp_age = _age_min(now, ctx.get("sharp_last_update"))
    row.update(snapshot_age_min=snap_age, sharp_age_min=sharp_age,
               n_books=ctx.get("n_books"))
    if snap_age is None or snap_age > SNAPSHOT_MAX_AGE_MIN:
        bump("UNVERIFIED", "ODDS_SNAPSHOT_STALE")
    if 0 < mtk <= SHARP_WINDOW_H * 60 and (sharp_age is None or sharp_age > SHARP_MAX_AGE_MIN):
        bump("UNVERIFIED", "SHARP_LINE_STALE")
    if leg.model_ts_utc is not None and ctx.get("snapshot_ts") is not None \
            and leg.model_ts_utc < ctx["snapshot_ts"] and _line_moved(ctx):
        bump("HOLD", "MODEL_RATED_ON_OLD_LINE_RERATE")

    # G3 steam: re-rate and re-quote, never shift p (CLA-599 3.4, CLA-591/597)
    if all(ctx.get(k) is not None for k in ("open_home_spread", "now_home_spread", "is_home")):
        m0 = margin_for_team(ctx["open_home_spread"], ctx["is_home"])
        m1 = margin_for_team(ctx["now_home_spread"], ctx["is_home"])
        row.update(margin_open=m0, margin_now=m1, margin_move=m1 - m0)
        if ctx.get("open_total") is not None and ctx.get("now_total") is not None:
            tmv = ctx["now_total"] - ctx["open_total"]
            row["total_move"] = tmv
            row["itt_move"] = tmv / 2 + (m1 - m0) / 2
        if abs(m1 - m0) >= MARGIN_MOVE_REQUOTE:
            reasons.append("STEAM_MARGIN_MOVE_REQUOTE")   # informational: rating must use now-line
        if row.get("itt_move") is not None and row["itt_move"] <= ITT_DROP_QB_ALARM \
                and leg.family in ("pass", "recv"):
            bump("HOLD", "ITT_DROP_QB_IDENTITY_CHECK")

    # G1 identity / injury news (RB inactive list is the rushing channel)
    row.update(rb_vacancy_share=ctx.get("rb_vacancy_share"),
               rb_vacancy_fresh=ctx.get("rb_vacancy_fresh"),
               team_rb_questionable=ctx.get("team_rb_questionable"))
    inact = ctx.get("inactives_ts")
    row["rated_after_inactives"] = bool(inact and leg.model_ts_utc and leg.model_ts_utc >= inact)
    if leg.family == "rush":
        if ctx.get("team_rb_questionable") and not inact:
            bump("UNVERIFIED", "RB_STATUS_PENDING_WAIT_FOR_INACTIVES")
        if inact and not row["rated_after_inactives"]:
            bump("HOLD", "RERATE_AFTER_INACTIVES")
        if ctx.get("rb_vacancy_fresh") and (ctx.get("rb_vacancy_share") or 0) >= RB_SHARE_FOR_VACANCY:
            reasons.append("VAC_FRESH_SHADOW")            # +2.4 to +2.8 pp shadow, no shift
            row["shadow_p_adj"] = 0.025
    fresh = [r for r in ctx.get("injury_rows", [])
             if r.get("team") == leg.team and r.get("pos") in ("RB", "QB")
             and r.get("stamp_utc") is not None
             and _age_min(now, r["stamp_utc"]) is not None
             and _age_min(now, r["stamp_utc"]) < INJURY_FRESH_MIN]
    if fresh and leg.family in ("rush", "pass", "recv", "td"):
        newest = max(fresh, key=lambda r: r["stamp_utc"])
        row.update(injury_event=f'{newest.get("pos")}:{newest.get("status")}',
                   injury_age_min=_age_min(now, newest["stamp_utc"]))
        bump("BLOCK", "FRESH_INJURY_STAMP_REQUOTE_AFTER_20MIN")

    # G4 live state
    in_game = bool(ctx.get("in_game")) or mtk < 0
    row["in_game"] = in_game
    if in_game:
        tape_age = None if ctx.get("tape_ts") is None else (now - ctx["tape_ts"]).total_seconds()
        row.update(tape_age_s=tape_age, period=ctx.get("period"))
        if tape_age is None or tape_age > TAPE_MAX_AGE_S:
            bump("UNVERIFIED", "TAPE_STALE")
        if leg.family == "rush":
            y1, c1, vol4 = ctx.get("y1"), ctx.get("c1"), ctx.get("vol4")
            row.update(y1=y1, c1=c1, vol4=vol4)
            if leg.side == "yes":
                if y1 is not None and leg.rung is not None and y1 >= leg.rung:
                    reasons.append("ALREADY_CLEARED_ZERO_VALUE")
                else:
                    bump("BLOCK", "G_LIVE_RUSH_1_NO_INPLAY_YES")
            elif None in (y1, c1, leg.model_p, leg.rung):
                bump("UNVERIFIED", "LIVE_STATE_MISSING")
            elif y1 >= leg.rung:
                bump("BLOCK", "NO_CEILING_ALREADY_LOST")
            else:
                p_half, need, lc = halftime_p(leg.model_p, "no", leg.rung, y1, c1, vol4)
                cr = c1 / ((vol4 or 10) / 2 + 0.5)
                row.update(p_half=p_half, need=need, lc=lc, cr=cr)
                if cr >= LIVE_NO_VOLUME_VETO:
                    bump("BLOCK", "LIVE_NO_HIGH_VOLUME_VETO")
                if p_half < LIVE_NO_MIN_P:
                    bump("BLOCK", "LIVE_NO_UNDER_95")

    row["verdict"] = verdict
    row["reasons"] = reasons
    row["would_change_ticket"] = verdict in ("BLOCK", "HOLD", "UNVERIFIED")
    return row


def _line_moved(ctx: dict) -> bool:
    a, b = ctx.get("open_home_spread"), ctx.get("now_home_spread")
    return a is not None and b is not None and abs(a - b) >= MARGIN_MOVE_REQUOTE


# ---- ticket and slip lints (variance policy; Blaine decides caps)
def ticket_lints(rows: list[dict], legs: list[Leg]) -> list[str]:
    """Same-ticket checks for rushing legs (CLA-320 dependence map)."""
    out = []
    players = [l.player_id for l in legs if l.player_id]
    if len(players) != len(set(players)):
        out.append("ONE_LEG_PER_PLAYER")
    rush_yes = [l for l in legs if l.family == "rush" and l.side == "yes"]
    by_event: dict[str, set] = {}
    for l in rush_yes:
        by_event.setdefault(l.event_id, set()).add(l.team)
    if any(len(t) > 1 for t in by_event.values()):
        out.append("OPPOSING_RUSH_FLOORS_CORR_MINUS_0.09")
    return out


def dabble_lint(n_legs: int) -> list[str]:
    return [] if n_legs == DABBLE_LEGS else [f"DABBLE_MUST_BE_{DABBLE_LEGS}_LEGS"]


def rung_switch_rule(safer_rung_capped: bool) -> str:
    """Standing rule: if the safer ceiling rung is at its exposure cap, switch
    to a different player; never drop to a tighter rung on the same player."""
    return "SWITCH_PLAYER" if safer_rung_capped else "KEEP"


# ---- tests to write before use (not run):
# 1. box_tag never changes verdict: evaluate() with d8z in {None, -1, 0, 1}
#    and identical other inputs returns identical verdicts.
# 2. in-play YES rush leg not cleared -> BLOCK G_LIVE_RUSH_1_NO_INPLAY_YES.
# 3. in-play NO ceiling with c1 high (cr >= 1.25) -> BLOCK.
# 4. fresh RB injury stamp 5 min old -> BLOCK; 25 min old -> no BLOCK.
# 5. missing snapshot_ts -> UNVERIFIED (never PASS).
# 6. margin_for_team sign: Odds API home -3 means home favoured by 3.
# 7. p_used never exceeds mid.
