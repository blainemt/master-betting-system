#!/usr/bin/env python3
"""CLA-964 shadow writer prototype (S964-1 strikeout median-reading offset, goalie tag).

UNEXECUTED. python3 needed approval in the session that wrote this file, so it is a
hand port of the jq stage programs in README.md (S1, N2). Run `selftest()` first; its
expected values come from the jq output (first ladder of l964_mlb.jsonl).

Log-only. Nothing here changes a selection probability, a stake or a ticket.
The probability of record stays the tight Kalshi mid. shadow_stake_usd is always 0.0.
Reads plain dicts; opens no database and calls no network service.
"""
from __future__ import annotations

import math
from typing import Dict, Iterable, List, Optional

BETA_OFFSET = 0.65          # frozen; monthly folds 0.62-0.76, full season 0.61-0.67
VETO_GAP_MIN = 0.02         # high-side mid minus median reading
VETO_MID_MIN = 0.90
LEG_MID_LO, LEG_MID_HI = 0.80, 0.99
TIGHT_WIDTH_MAX = 0.05
MIN_TIGHT_RUNGS = 3
P_CLIP = (0.002, 0.998)
CLEAR_NO1_SHARE = 0.60
MIN_PRIOR_TEAM_GAMES = 5
# as-of backup-start frequency by cell, 2026-27 through Dec 26 (report 5.1)
CELL_BACKUP_FREQ = {"nb": 0.408, "b1": 0.953, "b0": 0.174}


def pois_sf(k: int, lam: float) -> float:
    """P(K >= k) for a Poisson with mean lam."""
    if k < 1:
        return 1.0
    term = math.exp(-lam)
    cdf = 0.0
    for i in range(k):
        cdf += term
        term = term * lam / (i + 1)
    return 1.0 - cdf


def solve_lam(k: int, p: float, lo: float = 0.01, hi: float = 30.0, steps: int = 45) -> float:
    """Poisson mean with P(K >= k) == p, by bisection (the survival function rises with the mean)."""
    for _ in range(steps):
        mid = (lo + hi) / 2.0
        if pois_sf(k, mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def _logodds(p: float) -> float:
    return math.log(p / (1.0 - p))


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _clip(p: float) -> float:
    return min(max(p, P_CLIP[0]), P_CLIP[1])


def ladder_features(rungs: Iterable[Dict]) -> Optional[Dict]:
    """rungs: dicts with rung (int, "rung or more strikeouts"), bid, ask (YES side, dollars).

    Returns None when the ladder has fewer than three tight two-sided rungs.
    """
    tight = [
        dict(r, mid=(r["bid"] + r["ask"]) / 2.0)
        for r in rungs
        if r["bid"] > 0.001 and r["ask"] < 0.999 and (r["ask"] - r["bid"]) < TIGHT_WIDTH_MAX + 1e-4
    ]
    tight.sort(key=lambda r: r["rung"])
    if len(tight) < MIN_TIGHT_RUNGS:
        return None
    main = min(tight, key=lambda r: abs(r["mid"] - 0.5))
    line = None
    for lo_r, hi_r in zip(tight, tight[1:]):
        if lo_r["mid"] >= 0.5 > hi_r["mid"]:
            line = (lo_r["rung"] - 0.5) + (lo_r["mid"] - 0.5) / (lo_r["mid"] - hi_r["mid"]) * (
                hi_r["rung"] - lo_r["rung"]
            )
            break
    lam = solve_lam(main["rung"], main["mid"])
    return {"tight": tight, "k_main_rung": main["rung"], "k_main_mid": main["mid"],
            "k_line_l50": line, "lam_med": lam}


def strikeout_rows(rungs: Iterable[Dict]) -> List[Dict]:
    """One shadow row per tail rung with a high-side mid of 0.80 to 0.99."""
    feats = ladder_features(rungs)
    if feats is None:
        return []
    out: List[Dict] = []
    for r in feats["tight"]:
        if r["rung"] == feats["k_main_rung"]:
            continue
        p_yes = pois_sf(r["rung"], feats["lam_med"])
        if r["rung"] < feats["k_main_rung"]:
            side, leg_class = "yes", "k_floor"
            mid_h, bid_h, ask_h, pmed_h = r["mid"], r["bid"], r["ask"], p_yes
        else:
            side, leg_class = "no", "k_ceiling"
            mid_h, bid_h, ask_h, pmed_h = 1.0 - r["mid"], 1.0 - r["ask"], 1.0 - r["bid"], 1.0 - p_yes
        if not (LEG_MID_LO - 1e-4 < mid_h < LEG_MID_HI + 1e-3):
            continue
        gap = mid_h - pmed_h
        p_s964 = _sigmoid(_logodds(mid_h) + BETA_OFFSET * (_logodds(_clip(pmed_h)) - _logodds(mid_h)))
        out.append({
            "sport": "mlb", "side": side, "leg_class": leg_class, "rung": r["rung"],
            "bid": bid_h, "ask": ask_h, "mid": mid_h, "width": ask_h - bid_h,
            "k_main_rung": feats["k_main_rung"], "k_main_mid": feats["k_main_mid"],
            "k_line_l50": feats["k_line_l50"], "lam_med": feats["lam_med"],
            "p_med": pmed_h, "ext1_gap": gap, "p_s964": p_s964,
            "flag_ext1_k_ceil_veto": bool(side == "no" and mid_h >= VETO_MID_MIN - 1e-4 and gap > VETO_GAP_MIN),
            "flag_ext1_k_floor_r2": bool(side == "yes" and r["rung"] == 2 and mid_h >= VETO_MID_MIN - 1e-4),
            "p_of_record": mid_h,      # the tight mid; never replaced by p_s964
            "result": None, "shadow_stake_usd": 0.0,
        })
    return out


def goalie_cell(is_back_to_back: bool, no1_started_previous: Optional[bool]) -> str:
    if not is_back_to_back:
        return "nb"
    return "b1" if no1_started_previous else "b0"


def goalie_tag(away: Dict, home: Dict, starters_confirmed: Optional[Dict] = None) -> Dict:
    """away/home: dicts with prior_games, no1_id, no1_share, is_back_to_back, no1_started_previous.

    starters_confirmed: optional {"away": goalie_id, "home": goalie_id}. Tag only; no probability change.
    """
    ok = away["prior_games"] >= MIN_PRIOR_TEAM_GAMES and home["prior_games"] >= MIN_PRIOR_TEAM_GAMES
    if not ok:
        return {"g_backups_prior": None, "g_backups_true": None, "clear_no1": None, "flag_s964_2": False}
    prior = sum(CELL_BACKUP_FREQ[goalie_cell(t["is_back_to_back"], t.get("no1_started_previous"))]
                for t in (away, home))
    clear = away["no1_share"] >= CLEAR_NO1_SHARE and home["no1_share"] >= CLEAR_NO1_SHARE
    true_n = None
    if starters_confirmed is not None:
        true_n = int(starters_confirmed["away"] != away["no1_id"]) + int(starters_confirmed["home"] != home["no1_id"])
    return {"g_backups_prior": prior, "g_backups_true": true_n, "clear_no1": clear,
            "flag_s964_2": bool(clear and true_n == 2)}


def selftest() -> None:
    # first ladder in l964_mlb.jsonl (2026-03-25, start 823244_608331): values from the jq run
    lam = solve_lam(5, 0.575)
    assert abs(lam - 5.08910496538177) < 1e-6, lam
    assert abs(pois_sf(3, lam) - 0.8826549438950531) < 1e-7
    assert abs(pois_sf(3, 4.96875) - 0.8726911747917911) < 1e-9
    assert abs(pois_sf(5, 4.96875) - 0.5540063323029536) < 1e-9
    assert abs(pois_sf(5, lam) - 0.575) < 1e-9
    # offset arm on the rung-3 floor (own mid 0.91): hand value about 0.893
    p = _sigmoid(_logodds(0.91) + BETA_OFFSET * (_logodds(0.8826549438950531) - _logodds(0.91)))
    assert abs(p - 0.893) < 0.002, p
    assert pois_sf(0, 3.0) == 1.0
    assert goalie_cell(False, None) == "nb" and goalie_cell(True, True) == "b1" and goalie_cell(True, False) == "b0"
    print("selftest ok")


if __name__ == "__main__":
    selftest()
