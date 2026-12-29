"""CLA-085 prototype: NBA/NCAAB tail-total and alt-spread booster candidates.

Read-only. Emits candidate dicts for shadow logging. No network, no database, no orders.
NOT EXECUTED in the research runner (python was refused there); hand-checked on two cases
listed in the report, section 10. Tables are the pooled line-relative tables measured in
research/claude_architect/reports/cla-085_nba_and_ncaab_extreme_tail_total_and_alt_spread_boosters_pac.md
(sections 4.1, 5.1, 8.2, 8.3). NCAAB output is shadow-only: the production gate refuses every
NCAAB leg (CoS-037).
"""
from __future__ import annotations

import math
from typing import Optional

YES_ONLY = {"KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE", "KXNCAAMB1H", "KXNCAAWBGAME"}
NCAAB_PREFIXES = ("KXNCAAMB", "KXNCAAWB", "KXNCAAB")

# (hits, n) at each tabulated offset; pooled line-relative tables (report sections 4.1, 5.1)
LADDER = {
    "nba": {
        "no_over": {25: (321, 344), 30: (330, 344), 35: (335, 344), 40: (339, 344)},
        "yes_over": {25: (319, 344), 30: (331, 344), 35: (337, 344), 40: (340, 344)},
        "no_fav": {20: (315, 344), 25: (328, 344), 30: (336, 344), 35: (340, 344)},
    },
    "ncaab": {
        "no_over": {25: (2087, 2233), 30: (2143, 2233), 35: (2179, 2233), 40: (2199, 2233)},
        "yes_over": {25: (2094, 2233), 30: (2162, 2233), 35: (2206, 2233)},
        "no_fav": {20: (2121, 2233), 25: (2184, 2233), 30: (2220, 2233)},
    },
}
# NO underdog by over R: (spread_lo, spread_hi, floor(R)) -> (hits, n); band cells only (sections 8.2, 8.3)
DOG = {
    "nba": [(4.5, 99, 25, (218, 218)), (4.5, 99, 20, (214, 218)), (0, 4.5, 25, (123, 126))],
    "ncaab": [(0, 7, 20, (982, 995)), (7, 12, 15, (390, 398)), (12, 18, 10, (266, 270))],
}


def wilson_lcb(hits: int, n: int, z: float = 1.96) -> float:
    p = hits / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def offset_k(family: str, rung: float, total: float, fav_spread: float) -> int:
    """Largest integer offset whose tabulated leg is no easier than this leg (report section 3.2)."""
    if family == "no_over":
        return math.floor(rung - total)
    if family == "yes_over":
        return math.ceil(total - rung)
    if family == "no_fav":
        return math.floor(rung - fav_spread)
    return math.floor(rung)  # no_dog: absolute rung


def table_cell(sport: str, family: str, k: int, fav_spread: float) -> Optional[tuple]:
    if family == "no_dog":
        best = None
        for lo, hi, kk, cell in DOG[sport]:
            if lo <= fav_spread < hi and k >= kk and (best is None or wilson_lcb(*cell) > wilson_lcb(*best)):
                best = cell
        return best
    rungs = [kk for kk in LADDER[sport][family] if kk <= k]
    return LADDER[sport][family][max(rungs)] if rungs else None


def tier_of(p: float) -> Optional[str]:
    return "A" if p >= 0.95 else "B" if p >= 0.92 else "C" if p >= 0.90 else None


def demote(t: Optional[str]) -> Optional[str]:
    return {"A": "B", "B": "C", "C": None}.get(t)


def evaluate(c: dict) -> dict:
    """c: sport, series, side, family, rung, total, fav_spread, ask, bid, size, lead_min, anchor_age_min,
    on_ticket_game, season_week, star_out (the last two may be None)."""
    out = dict(c, filters=[], tier=None, p_table=None, p_final=None)
    fail = []
    if c["series"] in YES_ONLY and c["side"] == "no":
        fail.append("yes_only_series")
    if c["lead_min"] < 10:
        fail.append("X-2 not_pregame")
    if c["anchor_age_min"] > 30:
        fail.append("X-3 stale_anchor")
    if c["on_ticket_game"]:
        fail.append("X-4 same_game")
    if not (0.90 <= c["ask"] <= 0.985) or (c["ask"] - c["bid"]) > 0.04 or c["size"] < 5:
        fail.append("X-5 quote")
    k = offset_k(c["family"], c["rung"], c["total"], c["fav_spread"])
    early = c["sport"] == "nba" and c["family"] != "no_dog" and (c.get("season_week") or 99) <= 4
    k_eff = k - 3 if early else k  # N-V5: first four weeks of an NBA season need 3 more points
    cell = table_cell(c["sport"], c["family"], k_eff, c["fav_spread"])
    out["offset_k"], out["offset_k_effective"] = k, k_eff
    if cell is None:
        fail.append("offset_below_table")
    out["blocked"] = fail
    out["kalshi_banned"] = c["series"].startswith(NCAAB_PREFIXES)  # CoS-037: shadow only
    if cell is None:
        return out
    out["p_table"] = cell[0] / cell[1]
    out["p_final"] = wilson_lcb(*cell)
    t = t0 = tier_of(out["p_final"])
    sp, fam, sport = c["fav_spread"], c["family"], c["sport"]
    if sport == "nba":
        if early:
            out["filters"].append("N-V5 offset+3")
        if fam == "yes_over" and sp < 7:
            t = demote(t); out["filters"].append("N-V1 demote")
        if fam == "no_over" and (c.get("star_out") or 0) >= 1:
            out["filters"].append("N-V4 prefer")  # logged; never raises a tier
    else:
        if fam == "yes_over" and sp >= 25 and k < 40:
            t = None; out["filters"].append("C-V1 block_below_40")
        if fam == "no_over" and sp < 7 and k < 35:
            t = demote(t); out["filters"].append("C-V2 demote")
        if fam == "no_fav" and c["total"] >= 153 and k < 25:
            t = demote(t); out["filters"].append("C-V3 demote")
        if fam == "no_over" and sp >= 25:
            out["filters"].append("C-P1 prefer")
        if fam == "yes_over" and 12 <= sp < 25:
            out["filters"].append("C-P2 prefer")
    out["tier_before_demotion"], out["tier"] = t0, (None if fail else t)
    out["lambda_lcb"] = (1 - out["p_final"]) / math.log(1 / c["ask"])
    return out
