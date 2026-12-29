#!/usr/bin/env python3
"""CLA-121 prototype: MLB tail-total booster candidates for 2027 (shadow only).

NOT EXECUTED. The research runner refuses python3, so nothing here has been run or tested.
Every coefficient and threshold is read from cla121_model_v1.json (report section 7); the
numbers in that file were fitted with the jq programs in README.md.

This module creates no order, RFQ or stake. It reads parquet/CSV/JSON inputs only and writes
shadow rows. It never opens a SQLite database.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

SPEC_VERSION = "cla121-v1"
HERE = Path(__file__).resolve().parent
MODEL = json.loads((HERE / "cla121_model_v1.json").read_text())
P_CAP = MODEL["p_cap"]                      # 0.98: no leg is ever reported above this


# --------------------------------------------------------------------------- probability
def is_whole(total: float) -> bool:
    return abs(total - round(total)) < 0.01


def _logistic(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def p_bust_ceiling(rung: float, total: float, over_novig: float, gap_penalty: float = 0.0) -> float:
    """P(final total > rung) for a NO Over leg. rung is the X.5 strike; total and over_novig are
    the sharp anchor's main number and its no-vig over probability. gap_penalty (runs) is the sum
    of flag demotions; it shortens the gap before the lookup."""
    c = MODEL["ceiling"]
    g = (rung - total) - gap_penalty
    z = (c["b0"] + c["b_gap"] * (g - 8.5) + c["b_total"] * (total - 8.5)
         + c["b_whole"] * (1.0 if is_whole(total) else 0.0)
         + c["b_price"] * ((over_novig - 0.5) * 10.0))
    return _logistic(z)


def p_miss_floor(rung: float, total: float, over_novig: float, gap_penalty: float = 0.0) -> float:
    """P(final total < rung) for a YES Over leg at a rung far below the close."""
    c = MODEL["floor"]
    g = (total - rung) - gap_penalty
    z = (c["b0"] + c["b_gap"] * (g - 6.0) + c["b_total"] * (total - 8.5)
         + c["b_whole"] * (1.0 if is_whole(total) else 0.0)
         + c["b_price"] * ((over_novig - 0.5) * 10.0))
    return _logistic(z)


def tier(p_cal: float, p_lb: float) -> Optional[str]:
    t = MODEL["tiers"]
    if p_cal >= t["A"]["p_cal"] and p_lb >= t["A"]["p_lb"]:
        return "A"
    if p_cal >= t["B"]["p_cal"] and p_lb >= t["B"]["p_lb"]:
        return "B"
    return None


# --------------------------------------------------------------------------- as-of features
def shrink(total: float, n: float, prior: float, m0: float) -> float:
    return (total + m0 * prior) / (n + m0)


def offence_form(team_rows, season: int, as_of: str, league_rpg: float, prev_rpg: Optional[float]) -> float:
    """Season-to-date runs per game, games strictly before as_of, shrunk with 30 games at a prior
    that is half last season's team rate and half the league mean."""
    rows = [r for r in team_rows if r["season"] == season and r["date"] < as_of]
    prior = 0.5 * prev_rpg + 0.5 * league_rpg if prev_rpg is not None else league_rpg
    return shrink(sum(r["runs_scored"] for r in rows), len(rows), prior, 30.0)


def park_log_factor(home_at_venue, home_team_road) -> float:
    """Shrunk log run factor keyed on (venue id, home team). Inputs are lists of game totals from
    games strictly before the decision date. Zero until both samples reach 20 games."""
    a, b = len(home_at_venue), len(home_team_road)
    if a < 20 or b < 20:
        return 0.0
    raw = math.log((sum(home_at_venue) / a) / (sum(home_team_road) / b))
    return raw * a / (a + 243.0)


def wind_out_mph(speed_mph: Optional[float], toward_deg: Optional[float], cf_bearing_deg: float) -> float:
    """Signed forecast wind component along the home-plate-to-centre-field axis (positive = out)."""
    if speed_mph is None or toward_deg is None:
        return 0.0
    return speed_mph * math.cos(math.radians(toward_deg - cf_bearing_deg))


def umpire_index(resid_sum: float, games: int, m0: Optional[float] = None) -> float:
    """Plate umpire run index: mean of (final total - closing total) over his earlier plate games in
    the same regime (2026 onward = challenge system), shrunk with m0 games at zero."""
    m0 = MODEL["umpire"]["m0_games"] if m0 is None else m0
    return resid_sum / (games + m0)


# --------------------------------------------------------------------------- candidate
@dataclass
class Game:
    game_pk: int
    slate_date: str
    start_utc: str
    minutes_to_start: float
    venue_id: int
    home: str
    away: str
    roof_state: str                      # outdoor | open | closed | dome | UNKNOWN
    anchor_total: Optional[float]
    anchor_over_novig: Optional[float]
    anchor_age_min: Optional[float]
    anchor_move: Optional[float]
    sp_status_home: str                  # CONFIRMED | PROBABLE | UNKNOWN
    sp_status_away: str
    off_form: Optional[float] = None     # both teams, minus twice the league mean
    park_lf: Optional[float] = None
    wind_out_fc: Optional[float] = None
    temp_fc: Optional[float] = None
    forecast_age_h: Optional[float] = None
    ump_id: Optional[int] = None
    ump_known_ts: Optional[str] = None
    ump_run_idx: Optional[float] = None
    ump_games: Optional[int] = None
    bp_prev_extras: Optional[bool] = None
    sp_thin: Optional[bool] = None
    postseason: bool = False


@dataclass
class Quote:
    ticker: str
    family: str                          # total_ceiling | total_floor
    rung: float
    ask: Optional[float]
    bid: Optional[float]
    size: Optional[float]


@dataclass
class Row:
    out: dict = field(default_factory=dict)


def flags_for(g: Game) -> dict:
    f = MODEL["flags"]
    outdoor = g.roof_state in ("outdoor", "open")
    return {
        "F1_COORS": g.venue_id == f["coors_venue_id"],
        "F2_HOT_OFFENCE": g.off_form is not None and g.off_form >= f["hot_offence_min"],
        "F3_WIND_OUT": outdoor and (g.wind_out_fc or 0.0) >= f["wind_out_min_mph"],
        "F4_WIND_IN": outdoor and (g.wind_out_fc or 0.0) <= -f["wind_out_min_mph"],
        "F5_HEAT": outdoor and g.temp_fc is not None and g.temp_fc >= f["heat_min_f"],
        "F6_COOL": outdoor and g.temp_fc is not None and g.temp_fc < f["cool_max_f"],
        "F7_HITTER_PARK": g.park_lf is not None and g.park_lf > f["park_lf_hi"] and g.venue_id != f["coors_venue_id"],
        "F8_PITCHER_PARK": g.park_lf is not None and g.park_lf < -f["park_lf_hi"],
        "F9_BP_EXTRAS": bool(g.bp_prev_extras),
        "F10_SP_THIN": bool(g.sp_thin),
        "F11_UMP_HIGH": g.ump_run_idx is not None and g.ump_run_idx >= f["ump_idx_hi"],
        "F12_UMP_LOW": g.ump_run_idx is not None and g.ump_run_idx <= -f["ump_idx_hi"],
        "F13_UNKNOWN_ROOF": g.roof_state == "UNKNOWN",
        "F14_POSTSEASON": g.postseason,
        "F15_HIGH_TOTAL": g.anchor_total is not None and g.anchor_total >= f["high_total_min"],
    }


def gap_penalty(family: str, fl: dict) -> tuple[float, float]:
    """(enforced, shadow) gap penalties in runs. Only the enforced part changes the emitted class."""
    d = MODEL["demotions"][family]
    enforced = sum(d["enforce"].get(k, 0.0) for k, v in fl.items() if v)
    shadow = sum(d["shadow"].get(k, 0.0) for k, v in fl.items() if v)
    return enforced, shadow


def evaluate(g: Game, q: Quote) -> dict:
    fl = flags_for(g)
    veto: list[str] = []
    status = "READY"
    gates = {k: True for k in ("H1", "H2", "H3", "H5", "H6", "H7", "H8")}
    gates["H4"] = None                                   # independence is set by the ticket builder

    if g.anchor_total is None or g.anchor_over_novig is None:
        return {"status": "PENDING_ANCHOR", "veto_reasons": ["no_anchor"], "flags": fl, "gates": gates}
    if g.postseason:
        gates["H1"] = False; veto.append("postseason_no_table")
    if g.anchor_total > MODEL["max_anchor_total"]:
        gates["H1"] = False; veto.append("anchor_total_10.5_or_more")
    lo, hi = MODEL["ceiling"]["price_clip"]
    g.anchor_over_novig = min(max(g.anchor_over_novig, lo), hi)
    if g.minutes_to_start < 10:
        gates["H2"] = False; veto.append("inside_T-10_or_in_play")
    if g.sp_status_home != "CONFIRMED" or g.sp_status_away != "CONFIRMED":
        gates["H3"] = False; status = "PENDING_SP"
    lim = MODEL["freshness"]
    if (g.anchor_age_min or 1e9) > lim["anchor_max_age_min"] or abs(g.anchor_move or 0.0) >= lim["anchor_max_move_runs"]:
        gates["H8"] = False; veto.append("stale_or_moved_anchor")
    if g.roof_state in ("outdoor", "open") and (g.forecast_age_h is None or g.forecast_age_h > lim["forecast_max_age_h"]):
        gates["H8"] = False; veto.append("stale_forecast")

    enforced, shadow = gap_penalty(q.family, fl)
    if q.family == "total_ceiling":
        raw_gap = q.rung - g.anchor_total
        p_base = 1.0 - p_bust_ceiling(q.rung, g.anchor_total, g.anchor_over_novig)
        p_enf = 1.0 - p_bust_ceiling(q.rung, g.anchor_total, g.anchor_over_novig, enforced)
        p_shadow = 1.0 - p_bust_ceiling(q.rung, g.anchor_total, g.anchor_over_novig, enforced + shadow)
        min_gap = MODEL["min_gap"]["total_ceiling"]
    else:
        raw_gap = g.anchor_total - q.rung
        p_base = 1.0 - p_miss_floor(q.rung, g.anchor_total, g.anchor_over_novig)
        p_enf = 1.0 - p_miss_floor(q.rung, g.anchor_total, g.anchor_over_novig, enforced)
        p_shadow = 1.0 - p_miss_floor(q.rung, g.anchor_total, g.anchor_over_novig, enforced + shadow)
        min_gap = MODEL["min_gap"]["total_floor"]
        if fl["F1_COORS"] or fl["F13_UNKNOWN_ROOF"]:
            gates["H1"] = False; veto.append("floor_blocked_coors_or_unknown_roof")
    if raw_gap - enforced < min_gap:
        gates["H1"] = False; veto.append("gap_below_minimum")

    # Umpire term: logged only (report section 5.3). It never changes p_cal or the tier.
    u_cap = MODEL["umpire"]["max_abs_logit"]
    ump_logit = max(-u_cap, min(u_cap, 0.35 * (g.ump_run_idx or 0.0)))

    p_cal = min(p_enf, P_CAP)
    p_lb = p_cal - MODEL["p_lb_margin"][q.family]
    t = tier(p_cal, p_lb)
    if t is None:
        gates["H7"] = False; veto.append("below_tier_B")
    if q.ask is None or q.bid is None:
        gates["H5"] = False; veto.append("no_two_sided_quote")
    else:
        ceiling_c = min(math.floor(100 * p_cal) / 100.0, 0.98)
        if q.ask > ceiling_c or (q.ask - q.bid) > 0.04 or (q.size or 0) < 5:
            gates["H5"] = False; veto.append("ask_above_class_ceiling_or_thin")
        if q.ask < ceiling_c - 0.05:
            gates["H6"] = False; veto.append("ask_below_class_floor")
    if veto and status == "READY":
        status = "BLOCKED"

    return {
        "schema": "tail_booster/2", "spec_version": SPEC_VERSION, "sport": "MLB",
        "series": "KXMLBTOTAL", "family": q.family, "game_id": g.game_pk, "ticker": q.ticker,
        "side": "no" if q.family == "total_ceiling" else "yes", "rung": q.rung,
        "gap": raw_gap, "gap_after_enforced": raw_gap - enforced, "whole_close": is_whole(g.anchor_total),
        "p_base": round(p_base, 4), "p_cal": round(p_cal, 4), "p_lb": round(p_lb, 4),
        "p_shadow": round(min(p_shadow, P_CAP), 4), "ump_logit": round(ump_logit, 4),
        "tier": t, "flags": fl, "gates": gates,
        "status": status, "veto_reasons": veto,
        "lambda": None if not q.ask else round((1 - p_cal) / math.log(1 / q.ask), 3),
        "rules": {"protected_picks_ticket_required": True, "yes_player_prop": False,
                  "prot_series_required": False, "core_six_sports_only": True,
                  "dabble_slip_legs": 16, "capped_rung_action": "switch_game"},
        "notes": "Display and grading only. This record creates no order, RFQ or stake.",
    }


# --------------------------------------------------------------------------- grading
def grade(rows: Iterable[dict]) -> dict:
    """Nightly grader over shadow rows that carry `hit` (bool). Returns hit rate, mean p_cal,
    Brier of p_cal and of the ask, by tier and by each flag."""
    rows = [r for r in rows if r.get("hit") is not None and r.get("status") in ("READY", "BLOCKED")]
    def stats(rs):
        n = len(rs)
        if not n:
            return {"n": 0}
        hit = sum(1 for r in rs if r["hit"]) / n
        out = {"n": n, "hit": hit, "p_cal": sum(r["p_cal"] for r in rs) / n,
               "brier_p": sum((r["p_cal"] - (1.0 if r["hit"] else 0.0)) ** 2 for r in rs) / n}
        priced = [r for r in rs if r.get("ask")]
        if priced:
            out["brier_ask"] = sum((r["ask"] - (1.0 if r["hit"] else 0.0)) ** 2 for r in priced) / len(priced)
        return out
    out = {"all": stats(rows)}
    for t in ("A", "B"):
        out[f"tier_{t}"] = stats([r for r in rows if r.get("tier") == t])
    flag_names = sorted({k for r in rows for k in r.get("flags", {})})
    for k in flag_names:
        out[k] = {"flagged": stats([r for r in rows if r["flags"].get(k)]),
                  "unflagged": stats([r for r in rows if not r["flags"].get(k)])}
    return out


if __name__ == "__main__":
    raise SystemExit("Prototype only: import the functions; wire inputs per report section 11.")
