#!/usr/bin/env python3
"""CLA-622 NHL-10 empty-net live gate: research prototype, shadow only.

NEVER EXECUTED in the authoring runner (python3 was refused there); the logic
mirrors the inline jq programs in README.md. This module places no orders,
reads no SQLite database, and touches no production code. It only:

  1. builds empirical late-game state cells from a state panel (st622.jsonl
     layout) using games strictly before an as-of date;
  2. rates one in-game NHL leg against the Kalshi mid, applying
       R1  STALE_EN lockout   (57:00+, margin 1-2, state or quote > 20 s old)
       R2  EN_NEAR_STRIKE_CAP (54:00+, margin 1-2, NO side within 1 goal)
       R3  mid anchor         (model is a reference only)
       F622-3 band haircut    (-3 pp on model sides above 0.90);
  3. writes one shadow JSON line per evaluation (schema cla622.nhl10.live.v1).

Usage:
  python3 cla622_en_live_gate.py --selftest
  python3 cla622_en_live_gate.py --panel st622.jsonl --asof 2026-12-28 \
      --legs legs.jsonl --out shadow.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

SCHEMA = "cla622.nhl10.live.v1"
EN_WINDOW_T = 3240      # 54:00 elapsed
EN_HOT_T = 3420         # 57:00 elapsed
FRESH_S = 20.0          # R1 freshness bound
SHRINK = 20.0           # pseudo-games toward the Poisson prior
BAND_HI = 0.90
BAND_HAIRCUT = 0.03
GAP_FLAG = 0.05
MIN_CELL = 10


def grid_t(t: float) -> int:
    """Snap elapsed seconds down to the checkpoint grid used by st622."""
    t = max(0.0, min(float(t), 3599.0))
    if t < 2400:
        return int(t // 300) * 300
    return min(int(t // 60) * 60, 3540)


def _pois(k: int, mu: float) -> float:
    return math.exp(-mu) * mu ** k / math.factorial(k)


def m0_margin_ge(lead: int, remaining_s: float, lam: float, k: float) -> float:
    """P(final leader margin >= k) under independent Poisson, OT/SO 50/50 margin 1."""
    mu = lam * remaining_s
    tot = 0.0
    for x in range(9):
        for y in range(9):
            w = _pois(x, mu) * _pois(y, mu)
            m = lead + x - y
            if m == 0:
                tot += 0.5 * w * (1 >= k) + 0.5 * w * (-1 >= k)
            elif m >= k:
                tot += w
    return tot


@dataclass
class Cells:
    asof: str
    lam: float                                    # non-EN goals per team-second
    cells: Dict[Tuple[int, int], List[Tuple[int, int]]] = field(default_factory=dict)

    @classmethod
    def build(cls, panel: Iterable[dict], asof: str) -> "Cells":
        rows = [r for r in panel if r["d"] < asof]
        last20 = [r for r in rows if r["T"] == 2400]
        if not last20:
            raise ValueError("no training rows before asof")
        ne = sum(r["rh"] + r["ra"] - r["reh"] - r["rea"] for r in last20)
        lam = ne / (len(last20) * 2 * 1200)
        cells: Dict[Tuple[int, int], List[Tuple[int, int]]] = {}
        for r in rows:
            add = r["H"] + r["A"] - r["h"] - r["a"]
            if r["h"] == r["a"]:
                cells.setdefault((r["T"], 0), []).extend(
                    [(r["H"] - r["A"], add), (r["A"] - r["H"], add)])
                continue
            if r["h"] > r["a"]:
                lead, fm = r["h"] - r["a"], r["H"] - r["A"]
            else:
                lead, fm = r["a"] - r["h"], r["A"] - r["H"]
            if lead <= 3:
                cells.setdefault((r["T"], lead), []).append((fm, add))
        return cls(asof=asof, lam=lam, cells=cells)

    def prob_yes(self, market: str, strike: float, t: float, sel_margin: int,
                 total_now: int, shrink: bool = True) -> Tuple[Optional[float], int]:
        """P(YES) for KXNHLSPREAD (selected team wins by > strike) or KXNHLTOTAL (total > strike)."""
        lead = abs(sel_margin)
        if lead > 3:
            return None, 0
        tg = grid_t(t)
        cell = self.cells.get((tg, lead), [])
        n = len(cell)
        if n < MIN_CELL:
            return None, n
        if market == "SPREAD":
            if sel_margin >= 0:
                k = sum(1 for fm, _ in cell if fm > strike)
            else:
                k = sum(1 for fm, _ in cell if -fm > strike)
            if shrink and sel_margin != 0:
                prior = (m0_margin_ge(lead, 3600 - tg, self.lam, math.floor(strike) + 1)
                         if sel_margin > 0 else
                         1.0 - m0_margin_ge(lead, 3600 - tg, self.lam, -math.floor(strike)))
                return (k + SHRINK * prior) / (n + SHRINK), n
            return k / n, n
        if market == "TOTAL":
            k = sum(1 for _, add in cell if total_now + add > strike)
            return k / n, n
        raise ValueError(f"unsupported market {market}")


def rate_leg(leg: dict, state: dict, quote: dict, cells: Cells, now: float) -> dict:
    """Return one shadow row. leg: ticker, side ('yes'/'no'), market, strike, sel ('H'/'A').
    state: period, sec_remaining, home_score, away_score, fetched_at, last_play_age_s.
    quote: ts, yes_ask, yes_bid, no_ask, no_bid."""
    period = int(state["period"])
    t = 3600 - float(state["sec_remaining"])
    hs, as_ = int(state["home_score"]), int(state["away_score"])
    L = abs(hs - as_)
    sel_margin = (hs - as_) if leg.get("sel", "H") == "H" else (as_ - hs)
    total_now = hs + as_
    dist = (leg["strike"] - sel_margin) if leg["market"] == "SPREAD" else (leg["strike"] - total_now)
    en_window = t >= EN_WINDOW_T and L in (1, 2) and period == 3
    en_hot = t >= EN_HOT_T and L in (1, 2) and period == 3
    state_age = now - float(state["fetched_at"])
    quote_age = now - float(quote["ts"])
    side = leg["side"]
    ask = quote["yes_ask"] if side == "yes" else quote["no_ask"]
    bid = quote["yes_bid"] if side == "yes" else quote["no_bid"]
    mid = (ask + bid) / 2 if ask is not None and bid is not None else None
    row = {
        "schema": SCHEMA, "ts": now, "event_id": leg.get("event_id"), "ticker": leg["ticker"],
        "side": side, "market": leg["market"], "period": period, "T": t, "L": L,
        "s": sel_margin, "dist": dist, "state_age_s": state_age, "quote_age_s": quote_age,
        "last_play_age_s": state.get("last_play_age_s"), "ask": ask, "bid": bid, "mid": mid,
        "p_m2": None, "p_m2_raw": None, "cell_n": 0, "p_leg": None, "gate": None, "flags": [],
        "en_window": en_window, "en_hot": en_hot, "steam_ml": leg.get("steam_ml"),
        "steam_tot": leg.get("steam_tot"), "gk_conf": leg.get("gk_conf"),
        "cells_asof": cells.asof, "outcome": None, "en_made": None, "x6_made": None,
    }
    if period > 3:
        row["gate"] = "OT_OUT_OF_SCOPE"
        return row
    if en_hot and (state_age > FRESH_S or quote_age > FRESH_S):
        row["gate"] = "STALE_EN"                                   # R1
        return row
    if mid is None:
        row["gate"] = "NO_QUOTE"
        return row
    p_yes, n = cells.prob_yes(leg["market"], leg["strike"], t, sel_margin, total_now)
    row["cell_n"] = n
    if p_yes is not None:
        p_side = p_yes if side == "yes" else 1.0 - p_yes
        row["p_m2_raw"] = p_side
        row["p_m2"] = p_side - BAND_HAIRCUT if p_side > BAND_HI else p_side   # F622-3
    p_leg = mid                                                    # R3
    if row["p_m2"] is not None:
        if en_window and side == "no" and dist < 1:
            p_leg = min(row["p_m2"], mid)                          # R2
            row["flags"].append("EN_NEAR_STRIKE_CAP")
        if abs(row["p_m2"] - mid) > GAP_FLAG:
            row["flags"].append("MODEL_FEED_CHECK")
    if t >= 3000 and side == "no" and ((leg["market"] == "SPREAD" and dist >= 1)
                                       or (leg["market"] == "TOTAL" and dist >= 2)) \
            and 0.85 <= ask <= 0.98:
        row["flags"].append("BEYOND_REACH_LEAD")                   # F622-2 log only
    row["p_leg"] = p_leg
    return row


def _synthetic_panel() -> List[dict]:
    """Deterministic fixture: 40 games, leader up 1 at every late checkpoint;
    half the games end +2 via one empty-net goal at 59:00, half end +1."""
    rows = []
    for g in range(40):
        d = "2026-11-%02d" % (1 + g % 28)
        en = g % 2 == 0
        H, A = (3, 1) if en else (2, 1)
        for T in list(range(0, 2400, 300)) + list(range(2400, 3600, 60)):
            h = 2 if T >= 2400 else 1
            a = 1 if T >= 1200 else 0
            if T >= 3540 and en:
                h = 3
            rem_en = 1 if (en and T < 3540) else 0
            rows.append({"g": str(g), "src": "fx", "d": d, "T": T, "h": h, "a": a, "H": H, "A": A,
                         "reh": rem_en, "rea": 0, "rxh": 0, "rxa": 0,
                         "rh": H - h, "ra": A - a})
    return rows


def selftest() -> int:
    panel = _synthetic_panel()
    cells = Cells.build(panel, "2026-12-01")
    assert cells.lam >= 0   # the fixture has no non-EN goal after 40:00, so lam == 0 here
    p, n = cells.prob_yes("SPREAD", 1.5, 3420, 1, 3, shrink=False)
    assert n == 40 and abs(p - 0.5) < 1e-9, (p, n)
    p2, _ = cells.prob_yes("TOTAL", 3.5, 3420, 1, 3, shrink=False)
    assert abs(p2 - 0.5) < 1e-9, p2
    assert grid_t(3459) == 3420 and grid_t(2399) == 2100 and grid_t(3599) == 3540
    assert abs(m0_margin_ge(1, 0.0001, cells.lam, 1) - 1.0) < 1e-3
    leg = {"ticker": "KXNHLSPREAD-FX-HOME2", "side": "no", "market": "SPREAD", "strike": 1.5, "sel": "H"}
    state = {"period": 3, "sec_remaining": 180, "home_score": 2, "away_score": 1,
             "fetched_at": 1000.0, "last_play_age_s": 79.0}
    quote = {"ts": 1000.0, "yes_ask": 0.42, "yes_bid": 0.40, "no_ask": 0.60, "no_bid": 0.58}
    stale = rate_leg(leg, state, quote, cells, now=1080.0)
    assert stale["gate"] == "STALE_EN" and stale["en_hot"], stale
    fresh = rate_leg(leg, state, quote, cells, now=1010.0)
    assert fresh["gate"] is None and "EN_NEAR_STRIKE_CAP" in fresh["flags"], fresh
    assert fresh["p_leg"] <= fresh["mid"] + 1e-12
    early = dict(state, sec_remaining=900)
    r_early = rate_leg(leg, early, quote, cells, now=1080.0)
    assert r_early["gate"] is None and not r_early["en_hot"] and r_early["p_leg"] == r_early["mid"]
    ot = rate_leg(leg, dict(state, period=4), quote, cells, now=1010.0)
    assert ot["gate"] == "OT_OUT_OF_SCOPE"
    print("selftest ok")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--panel")
    ap.add_argument("--asof")
    ap.add_argument("--legs", help="JSONL rows: {leg, state, quote, now}")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not (a.panel and a.asof and a.legs and a.out):
        ap.error("--panel, --asof, --legs and --out are required")
    with open(a.panel) as f:
        cells = Cells.build((json.loads(x) for x in f if x.strip()), a.asof)
    n = 0
    with open(a.legs) as fin, open(a.out, "w") as fout:
        for line in fin:
            if not line.strip():
                continue
            r = json.loads(line)
            fout.write(json.dumps(rate_leg(r["leg"], r["state"], r["quote"], cells, r["now"])) + "\n")
            n += 1
    print(f"wrote {n} shadow rows to {a.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
