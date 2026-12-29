#!/usr/bin/env python3
"""CLA-191 prototype: pricing / devig audit checks for tail legs (shadow only).

NOT EXECUTED in the research runner (Python is refused there). The numbers in the
report were produced by the jq programs in README.md; this file is a port of the
same arithmetic for the Bet Placer / Guardian team to review and unit-test.

Reads nothing from SQLite. Writes one JSONL shadow file. Places no orders.

Checks implemented
  M1  median_anchor   count-model tail probability re-derived with the main total
                      treated as a priced median (MLB totals; any skewed count total)
  M2  line_table      walk-forward line-relative frequency table keyed by line type
                      (half / integer) and main-total price tercile
  M3  move_pp         first-to-last move in probability points, news / no-news tag
  M4  spread_tax      per-leg ask-over-mid cost and its compounding over a ticket
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, asdict
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

# Walk-forward value on MLB 2021-2025 (grid 0.03..0.20, every fold chose 0.12).
MLB_NB_ALPHA = 0.12
# Flag thresholds (report section 9).
MEAN_ANCHOR_GAP_PP = 2.0      # model p above the median-anchored p by this much
MOVE_FLAG_PP = 3.0            # win-chance-point move that forces a re-price
MAX_TIGHT_WIDTH = 0.05        # quotes wider than this are not used as a mid


# ----------------------------------------------------------------- M1
def nb_cdf(mu: float, alpha: float, kmax: int = 45) -> List[float]:
    """F[k] = P(T <= k) for a negative binomial with mean mu, var mu + alpha*mu^2."""
    r = 1.0 / alpha
    p = math.exp(r * math.log(r / (r + mu)))
    q = mu / (r + mu)
    out, c = [p], p
    for k in range(kmax):
        p = p * (k + r) / (k + 1) * q
        c += p
        out.append(c)
    return out


def p_over(mu: float, alpha: float, line: float, kmax: int = 45) -> float:
    """P(T > line), push refunded on integer lines."""
    f = nb_cdf(mu, alpha, kmax)
    fl = int(math.floor(line))
    if line == fl:
        push = f[fl] - f[fl - 1]
        return (1.0 - f[fl]) / (1.0 - push)
    return 1.0 - f[fl]


def solve_mu(line: float, p_over_novig: float, alpha: float,
             lo: float = 3.0, hi: float = 20.0, kmax: int = 45) -> float:
    """Mean such that the model reproduces the devigged over price at the main line.

    p_over_novig = 0.5 gives the pure 'line is the median' inversion.
    """
    for _ in range(22):
        mid = 0.5 * (lo + hi)
        if p_over(mid, alpha, line, kmax) < p_over_novig:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def tail_probs(line: float, p_over_novig: float, alpha: float = MLB_NB_ALPHA
               ) -> Dict[str, Dict[int, float]]:
    """Ceiling (NO over) and floor (YES over) probabilities under both anchors."""
    mu_mean = line
    mu_price = solve_mu(line, p_over_novig, alpha)
    out: Dict[str, Dict[int, float]] = {"mean_ceiling": {}, "price_ceiling": {},
                                        "mean_floor": {}, "price_floor": {}}
    fa, fc = nb_cdf(mu_mean, alpha), nb_cdf(mu_price, alpha)
    for j in (2, 3, 4, 5, 6):                      # NO over floor(line)+j+0.5
        k = int(math.floor(line)) + j
        out["mean_ceiling"][j], out["price_ceiling"][j] = fa[k], fc[k]
    for j in (2, 3, 4, 5):                         # YES over ceil(line)-j-0.5
        k = int(math.ceil(line)) - j
        if k >= 1:
            out["mean_floor"][j], out["price_floor"][j] = 1 - fa[k - 1], 1 - fc[k - 1]
    return out


# ----------------------------------------------------------------- M2
@dataclass
class LineTable:
    """Line-relative frequency table built only from games before the as-of date."""
    cells: Dict[str, Dict[str, Tuple[int, float]]]   # cell -> rung -> (n, rate)
    pseudo: int = 100

    @staticmethod
    def price_tercile(p_over_novig: float) -> str:
        r = round(p_over_novig * 50) / 50
        return "u" if r < 0.49 else ("e" if r <= 0.51 else "o")

    @classmethod
    def fit(cls, games: Iterable[dict]) -> "LineTable":
        """games: {line, p_over, total} with game date strictly before the as-of date."""
        acc: Dict[str, Dict[str, List[int]]] = {}
        for g in games:
            ty = "i" if g["line"] == math.floor(g["line"]) else "h"
            for cell in (ty, ty + cls.price_tercile(g["p_over"])):
                d = acc.setdefault(cell, {})
                for j in (2, 3, 4, 5, 6):
                    d.setdefault(f"c{j}", []).append(int(g["total"] <= math.floor(g["line"]) + j))
                for j in (2, 3, 4, 5):
                    d.setdefault(f"f{j}", []).append(int(g["total"] >= math.ceil(g["line"]) - j))
        return cls({c: {r: (len(v), sum(v) / len(v)) for r, v in d.items()}
                    for c, d in acc.items()})

    def prob(self, line: float, p_over_novig: float, rung: str) -> Optional[float]:
        ty = "i" if line == math.floor(line) else "h"
        base = self.cells.get(ty, {}).get(rung)
        cell = self.cells.get(ty + self.price_tercile(p_over_novig), {}).get(rung)
        if base is None:
            return None
        if cell is None:
            return base[1]
        n, rate = cell
        return (n * rate + self.pseudo * base[1]) / (n + self.pseudo)


# ----------------------------------------------------------------- M3
def move_pp(first_mid: float, last_mid: float) -> float:
    return 100.0 * (last_mid - first_mid)


def move_bucket(pp: float) -> str:
    if pp <= -3: return "dn3+"
    if pp <= -1: return "dn1-3"
    if pp < 1:   return "flat"
    if pp < 3:   return "up1-3"
    return "up3+"


def has_news(event_times: Sequence[float], t_first: float, t_last: float) -> bool:
    """True when any ESPN status event for either team in the game falls in the window."""
    return any(t_first <= t <= t_last for t in event_times)


# ----------------------------------------------------------------- M4
def spread_tax(legs: Sequence[dict]) -> dict:
    """legs: {ask, bid}. Returns the ask product relative to the mid product."""
    tight = [l for l in legs if l.get("bid") is not None and 0 <= l["ask"] - l["bid"] <= MAX_TIGHT_WIDTH]
    ln = sum(math.log(((l["ask"] + l["bid"]) / 2) / l["ask"]) for l in tight)
    return {"n_legs": len(legs), "n_tight": len(tight),
            "mid_over_ask_product": math.exp(ln) if tight else None,
            "mean_half_spread_pp": (100 * sum((l["ask"] - l["bid"]) / 2 for l in tight) / len(tight)) if tight else None}


# ----------------------------------------------------------------- shadow row
@dataclass
class ShadowRow:
    asof_utc: str
    ticker: str
    sport: str
    leg_class: str                 # floor_yes | ceiling_no | tail_total_no | tail_total_yes
    side: str
    ask: Optional[float]
    bid: Optional[float]
    mid: Optional[float]
    model_p: Optional[float]
    sharp_p: Optional[float]       # live sharp anchor (prewarm_pool.normal_tail_under), if attached
    p_mean_anchor: Optional[float]
    p_price_anchor: Optional[float]
    p_line_table: Optional[float]
    line_table_n: Optional[int]
    main_line: Optional[float]
    main_p_over_novig: Optional[float]
    first_mid: Optional[float]
    move_pp: Optional[float]
    move_bucket: Optional[str]
    news_in_window: Optional[bool]
    flags: List[str]
    action: str = "shadow_only"
    result: Optional[int] = None   # filled by the post-mortem join


def audit_leg(leg: dict, table: Optional[LineTable] = None) -> ShadowRow:
    """Build one shadow row. Never blocks a ticket; action is always shadow_only."""
    sport = str(leg.get("sport", "")).lower()
    if sport not in CORE_SPORTS:
        raise ValueError("outside the six core sports")
    ask, bid = leg.get("ask"), leg.get("bid")
    tight = ask is not None and bid is not None and 0 <= ask - bid <= MAX_TIGHT_WIDTH
    mid = (ask + bid) / 2 if tight else None
    flags: List[str] = []
    p_mean = p_price = p_tab = None
    n_tab = None
    line, pov = leg.get("main_line"), leg.get("main_p_over_novig")
    rung = leg.get("rung_code")                    # e.g. "c6", "f5"
    if sport == "mlb" and line is not None and pov is not None and rung:
        tp = tail_probs(line, pov)
        key = ("ceiling" if rung[0] == "c" else "floor")
        j = int(rung[1:])
        p_mean = tp[f"mean_{key}"].get(j)
        p_price = tp[f"price_{key}"].get(j)
        if table is not None:
            p_tab = table.prob(line, pov, rung)
        # Report rule (section 8.1): the reference is the lower of the two anchors.
        ref = None if (p_mean is None or p_price is None) else min(p_mean, p_price)
        mp = leg.get("model_p")
        if mp is not None and ref is not None and 100 * (mp - ref) >= MEAN_ANCHOR_GAP_PP:
            flags.append("MODEL_ABOVE_MEDIAN_ANCHOR")
        sp = leg.get("sharp_p")
        if sp is not None and ref is not None and 100 * (sp - ref) >= MEAN_ANCHOR_GAP_PP:
            flags.append("SHARP_ABOVE_MEDIAN_ANCHOR")
    fm = leg.get("first_mid")
    mv = move_pp(fm, mid) if (fm is not None and mid is not None) else None
    if mv is not None and abs(mv) >= MOVE_FLAG_PP:
        flags.append("MOVE_3PP_REPRICE")
    if not tight:
        flags.append("NO_TIGHT_QUOTE")
    return ShadowRow(asof_utc=leg.get("asof_utc", ""), ticker=leg.get("ticker", ""), sport=sport,
                     leg_class=leg.get("leg_class", ""), side=leg.get("side", ""), ask=ask, bid=bid,
                     mid=mid, model_p=leg.get("model_p"), sharp_p=leg.get("sharp_p"),
                     p_mean_anchor=p_mean, p_price_anchor=p_price,
                     p_line_table=p_tab, line_table_n=n_tab, main_line=line, main_p_over_novig=pov,
                     first_mid=fm, move_pp=mv, move_bucket=(move_bucket(mv) if mv is not None else None),
                     news_in_window=leg.get("news_in_window"), flags=flags)


def write_shadow(rows: Iterable[ShadowRow], path: str) -> int:
    n = 0
    with open(path, "a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(asdict(r), sort_keys=True) + "\n")
            n += 1
    return n


if __name__ == "__main__":
    # Golden values to assert once this file is run outside the research runner
    # (from README.md, MLB line 8.5 at an even price, alpha 0.12):
    #   solve_mu(8.5, 0.5, 0.12) should sit about 0.5 runs above 8.5.
    print("mu(8.5, 0.50) =", round(solve_mu(8.5, 0.5, MLB_NB_ALPHA), 3))
    print(json.dumps(tail_probs(8.5, 0.5), indent=1))
