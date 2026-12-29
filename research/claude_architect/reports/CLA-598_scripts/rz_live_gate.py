"""CLA-598 prototype: red-zone / touchdown-family live gate (NOT EXECUTED).

Research prototype only. Python is refused in the Claude Architect parallel
runner, so this file has never run. Port of the rules in
cla-598_live_and_sharp_market_integration_red_zone_snap_share.md, section 4.
It reads nothing and writes nothing by itself: callers pass plain dicts. It
must never be imported by production code, the placer or the pre-bet audit
until Blaine approves a promoted rule.

Before any use: write pytest cases for every gate, run them, then replay the
2022-2023 extracts in CLA-598_scripts/ (td_mv.jsonl, ptd_mv.jsonl) and check
the golden values listed in GOLDEN below.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

SCHEMA = "cla598.rz_live.v1"

# Walk-forward band rates for "team throws >= 1 TD pass", CLA-319 a6: the p0
# carried on the 2026 rows of team_passtd_wf.jsonl, i.e. fit on 2020-2025
# only. Keys are band = clamp(floor((itt-13)/2), 0, 8): band 4 = ITT 21-23,
# band 6 = 25-27, band 8 = 29+. Read by jq in CLA-598 [M].
PASSTD_BAND_RATE = {
    0: 0.610, 1: 0.657, 2: 0.668, 3: 0.730, 4: 0.792, 5: 0.821, 6: 0.865, 7: 0.886, 8: 0.922,
}

GOLDEN = {
    # From CLA-598 [M] results; a replay of the extracts must reproduce these.
    "td_rows_rb_wr_te_2022_2023_with_move": 7700,
    "td_brier_close": 0.1637,
    "td_brier_open": 0.1639,
    "passtd_rows_2022_2023": 1120,
    "passtd_brier_close_band": 0.16300,
    "passtd_brier_open_band": 0.16460,
    "low_snap_td_rows": 2031,      # sn4 < 0.40, RB/WR/TE, 2022-2023
    "low_snap_td_hit": 0.131,
    "low_snap_td_model": 0.164,
}

PASS, FLAG, UNVERIFIED, BLOCK = "PASS", "FLAG", "UNVERIFIED", "BLOCK"
_ORDER = {PASS: 0, FLAG: 1, UNVERIFIED: 2, BLOCK: 3}

# Thresholds (section 4.3 of the report). Every change must be logged in the
# multiple-testing ledger.
SNAPSHOT_MAX_AGE_MIN = 30
PINNACLE_MAX_AGE_MIN = 20          # inside T-3h
MIN_BOOKS = 4
STEAM_ALARM = -2.5                 # ITT move since open, unconfirmed starter
STEAM_WATCH = -1.5
REPRICE_ITT_GAP = 1.0              # model priced at a line >= 1 pt from now
INJURY_FRESH_MIN = 20              # CLA-114: Kalshi reprices 10-20 min late
LOW_SNAP = 0.40                    # sn4 below this: YES anytime-TD veto
PROT_YES_MIN_ASK = 0.96            # existing rule for *PROT YES floors
TAPE_STALE_S = 180                 # unchanged lastPlay.id outside halftime


def passtd_band(itt: float) -> int:
    """Band used by CLA-319 a6. Doctest-style examples (unverified):
    passtd_band(22.0) -> 4 ; passtd_band(12.0) -> 0 ; passtd_band(40.0) -> 8
    """
    return max(0, min(8, int((itt - 13) // 2)))


def itt(total: float, home_spread_oddsapi: float, is_home: bool) -> float:
    """Implied team total. Odds API home spread is NEGATIVE for a home
    favourite (opposite of nflverse spread_line; CLA-591 trap)."""
    s = 1.0 if is_home else -1.0
    return total / 2.0 - s * home_spread_oddsapi / 2.0


@dataclass
class Verdict:
    verdict: str = PASS
    reasons: list = field(default_factory=list)

    def add(self, v: str, code: str) -> None:
        self.reasons.append(code)
        if _ORDER[v] > _ORDER[self.verdict]:
            self.verdict = v


def _mins(a: Optional[str], b: datetime) -> Optional[float]:
    if not a:
        return None
    t = datetime.fromisoformat(a.replace("Z", "+00:00"))
    return (b - t).total_seconds() / 60.0


def gate_leg(leg: dict, game: dict, team: dict, ticket: dict,
             now: Optional[datetime] = None) -> dict:
    """Return one shadow row (schema cla598.rz_live.v1) for one candidate leg.

    leg:   ticker, side, family in {td_yes, td_no, passtd_floor, recv_floor,
           rush_floor, team_total, game_total_tail, other}, is_prot, ask, mid,
           model_p, player_key, sn4, sn_lastw, model_itt (ITT the model used)
    game:  kickoff_utc (latest commence_time), itt_open/itt_now per team,
           total_now, snapshot_ts, pinnacle_last_update, n_books, in_game,
           tape_unchanged_play_s, halftime
    team:  team_prev_week, starter_confirmed, lead_out {RB,WR,TE: player_key},
           injury_stamp_utc (newest skill/QB status row), rsh8
    ticket: legs already on the ticket (list of dicts with family, team, event)
    """
    now = now or datetime.now(timezone.utc)
    v = Verdict()
    fam = leg["family"]
    side = leg.get("side", "yes")
    ask = leg.get("ask")
    mid = leg.get("mid")
    mtk = _mins(game.get("kickoff_utc"), now)
    minutes_to_kick = -mtk if mtk is not None else None

    # G0 standing rules
    if side == "yes" and fam in ("td_yes", "passtd_floor", "recv_floor", "rush_floor") \
            and not leg.get("is_prot"):
        v.add(BLOCK, "G0_YES_PROP_NOT_PROT")
    if side == "no" and fam in ("td_no",):
        v.add(BLOCK, "G0_PLAYER_NO_CEILING")
    if fam == "passtd_floor" and side == "yes" and ask is not None and ask < PROT_YES_MIN_ASK:
        v.add(BLOCK, "G0_PROT_YES_UNDER_96C")

    # G1 in-game: NFL in-game is UNMODELED (CLA-406: -11.1 pp vs ask)
    if game.get("in_game") or (minutes_to_kick is not None and minutes_to_kick <= 0):
        v.add(BLOCK, "G1_NFL_IN_GAME")
        if (game.get("tape_unchanged_play_s") or 0) > TAPE_STALE_S and not game.get("halftime"):
            v.reasons.append("LOG_TAPE_STALE")  # logged for post-mortem only

    # G2 staleness: market feed
    snap_age = _mins(game.get("snapshot_ts"), now)
    if snap_age is None or snap_age > SNAPSHOT_MAX_AGE_MIN:
        v.add(UNVERIFIED, "G2_ODDS_SNAPSHOT_STALE")
    if (game.get("n_books") or 0) < MIN_BOOKS:
        v.add(UNVERIFIED, "G2_FEW_BOOKS")
    pin_age = _mins(game.get("pinnacle_last_update"), now)
    if minutes_to_kick is not None and minutes_to_kick <= 180 and (pin_age is None or pin_age > PINNACLE_MAX_AGE_MIN):
        v.add(FLAG, "G2_PINNACLE_STALE")
    # G2 staleness: red-zone / snap feature (CLA-224 missing-week trap)
    if fam in ("td_yes", "recv_floor", "rush_floor") and leg.get("sn_lastw") != team.get("team_prev_week"):
        v.add(UNVERIFIED, "G2_SNAP_FEATURE_STALE")

    # G3 price at the current line, never the open
    tm = leg.get("team")
    itt_now = game.get("itt_now", {}).get(tm)
    itt_open = game.get("itt_open", {}).get(tm)
    mv = (itt_now - itt_open) if (itt_now is not None and itt_open is not None) else None
    band_p = None
    if fam == "passtd_floor" and itt_now is not None:
        band_p = PASSTD_BAND_RATE[passtd_band(itt_now)]
    if leg.get("model_itt") is not None and itt_now is not None \
            and abs(itt_now - leg["model_itt"]) >= REPRICE_ITT_GAP:
        v.add(UNVERIFIED, "G3_MODEL_PRICED_OFF_STALE_LINE")

    # G4 steam / identity for QB-dependent legs
    qb_dep = fam in ("passtd_floor", "recv_floor", "td_yes", "team_total")
    if qb_dep and mv is not None and not team.get("starter_confirmed"):
        if mv <= STEAM_ALARM:
            v.add(BLOCK, "G4_STEAM_ALARM")
        elif mv <= STEAM_WATCH:
            v.add(FLAG, "G4_STEAM_WATCH")
    inj_age = _mins(team.get("injury_stamp_utc"), now)
    if inj_age is not None and inj_age < INJURY_FRESH_MIN:
        v.add(BLOCK, "G4_FRESH_INJURY_REQUOTE")

    # G5 teammate-out (lead same-position player inactive)
    shadow_adj = None
    lead_out = team.get("lead_out") or {}
    pos = leg.get("pos")
    if pos in lead_out and lead_out[pos]:
        if lead_out[pos] == leg.get("player_key"):
            v.add(BLOCK, "G5_PLAYER_OUT")
        elif fam in ("td_yes", "recv_floor", "rush_floor"):
            v.add(UNVERIFIED, "G5_TEAMMATE_OUT_MODEL_STALE")  # use mid only
            if fam == "td_yes" and leg.get("model_p") is not None:
                shadow_adj = min(0.99, leg["model_p"] + 0.03)  # shadow only

    # G6 low-snap YES anytime-TD veto (shadow -> candidate)
    if fam == "td_yes" and side == "yes" and leg.get("sn4") is not None and leg["sn4"] < LOW_SNAP:
        v.add(BLOCK, "G6_LOW_SNAP_TD_YES")

    # G7 dependence / exposure on the ticket
    same_game = [x for x in ticket.get("legs", []) if x.get("event") == leg.get("event")]
    if fam == "passtd_floor" and any(x.get("family") == "game_total_tail" and x.get("side") == "no"
                                     and x.get("tail") == "over" for x in same_game):
        v.add(FLAG, "G7_PASSTD_WITH_SAME_GAME_NO_OVER")   # resid corr -0.17 (CLA-319)
    if fam == "passtd_floor" and any(x.get("family") == "passtd_floor" and x.get("team") == tm
                                     for x in ticket.get("legs", [])):
        v.add(BLOCK, "G7_DUPLICATE_PASSTD_SAME_TEAM")

    # Probability used: min(model, mid) (CLA-184); band rate joins as a model
    cands = [p for p in (leg.get("model_p"), band_p) if p is not None]
    model_p = min(cands) if cands else None
    if "G5_TEAMMATE_OUT_MODEL_STALE" in v.reasons or "G3_MODEL_PRICED_OFF_STALE_LINE" in v.reasons:
        model_p = None
    p_used = min([p for p in (model_p, mid) if p is not None], default=None)

    return {
        "schema": SCHEMA,
        "run_ts_utc": now.isoformat(),
        "ticker": leg.get("ticker"), "side": side, "family": fam,
        "event_id": leg.get("event"), "team": tm, "player_key": leg.get("player_key"),
        "pos": pos, "minutes_to_kick": minutes_to_kick,
        "ask": ask, "mid": mid, "model_p": leg.get("model_p"), "band_p": band_p,
        "p_used": p_used, "shadow_p_adj": shadow_adj,
        "sn4": leg.get("sn4"), "sn_lastw": leg.get("sn_lastw"), "rsh8": team.get("rsh8"),
        "itt_open": itt_open, "itt_now": itt_now, "itt_move": mv,
        "model_itt": leg.get("model_itt"),
        "snapshot_age_min": snap_age, "pinnacle_age_min": pin_age, "n_books": game.get("n_books"),
        "starter_confirmed": team.get("starter_confirmed"),
        "lead_out": lead_out, "injury_age_min": inj_age,
        "in_game": bool(game.get("in_game")),
        "tape_unchanged_play_s": game.get("tape_unchanged_play_s"),
        "verdict": v.verdict, "reasons": v.reasons,
        "edge_vs_ask": (p_used - ask) if (p_used is not None and ask is not None) else None,
    }
