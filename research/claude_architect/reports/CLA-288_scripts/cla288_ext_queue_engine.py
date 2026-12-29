#!/usr/bin/env python3
"""CLA-288 implementation prototype for the "Queued for Freebuff Pro" items (EXT-001/002/003).

SHADOW / RESEARCH ONLY. Opens no database, places nothing, sends no RFQ, edits no production
file. Every shadow row carries shadow_stake_usd = 0.0 and shadow_only = True.

What it computes, from files on disk:

  A. EXT-001  Line-relative, side-specific empirical tail engine for game TOTALS and SPREADS
              (six core sports). Given a closing line (or the Kalshi ladder's own 50% point) and
              an alternate rung, it returns P(leg hits) for the ceiling side and the floor side
              separately, from strictly earlier games, with optional recency weighting and
              shrinkage toward the symmetric (two-sided average) tail. It also reproduces the
              live symmetric normal formula (research/live_snipe/prewarm_pool.py:863-905) so the
              audit can show where that formula misgrades a booster.
  B. EXT-002b NHL opposing-starter bucket (tag only, no probability change).
  C. EXT-002a Two-speed projection helper (fast minutes, slow per-minute rate) for the model
              side; not a leg input.
  D. EXT-003  Price band, quote role, half-spread cost and ticket value at ask vs mid, in dollars.
  E. Shadow rows (schema in cla288_shadow_schema.json) for the parlay builder, the Dabble 16-leg
              builder and the pre-bet audit.

Subcommands:
    python3 cla288_ext_queue_engine.py walkforward  [--out wf.json] [--legs-out wf_legs.jsonl]
    python3 cla288_ext_queue_engine.py ladder       --snapshot DIR [--asof 2026-12-26] [--out rows.jsonl]
    python3 cla288_ext_queue_engine.py selftest

Inputs (read-only): research/claude_architect/reports/CLA-113_scripts/games_<sport>.jsonl
(one row per game: d date, tc closing total, ft final total, sc closing home spread with
negative = home favoured, hm home margin) and, for `ladder`, a Kalshi events snapshot folder
such as data/raw/weekend_football/20261226T1820/ (url + data wrappers).
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, asdict, field
from typing import Iterable, Optional, Sequence

REPO = "/workspace/master-betting"
GAMES_DIR = os.path.join(REPO, "research/claude_architect/reports/CLA-113_scripts")
CORE_SPORTS = ("nfl", "mlb", "nba", "ncaab", "ncaaf", "nhl")   # six core sports only
SPREAD_SPORTS = ("nfl", "nba", "ncaab", "ncaaf")              # MLB/NHL run/puck lines are fixed 1.5

# Live formula constants, copied from research/live_snipe/prewarm_pool.py:863-864 (1,290 lines,
# last commit c3203d137 2026-12-26 20:48 PST, read 2026-12-27 ~13:50 PST). Re-check before use.
TOTAL_SD = {"nba": 18.0, "ncaab": 16.0, "nfl": 13.5, "ncaaf": 16.0, "nhl": 2.2, "mlb": 4.3}
MARGIN_SD = {"nba": 12.0, "ncaab": 11.0, "nfl": 13.5, "ncaaf": 15.5, "nhl": 2.3, "mlb": 3.0}

# Engine parameters (pre-declared before the walk-forward; see report section 4 and the ledger).
SHRINK_K = 400.0          # pseudo-games pulling a side tail toward the symmetric tail
NORMAL_PRIOR_M = 50.0     # pseudo-games of a fitted normal behind the symmetric tail
RECENCY_HALF_LIFE_SEASONS = 3.0
MIN_SIDE_N = 1000         # effective games needed before the side-specific tail is reported
FLAG_GAP_PP = 1.5         # audit flag when the live formula and the engine differ by >= 1.5 pp
# Side-specific output is switched on only for these (market, sport) pairs; everything else
# reports the symmetric engine. Set from the walk-forward in this brief (report section 4).
SIDE_ACTIVE = {("total", "nfl"), ("total", "mlb")}


# ----------------------------------------------------------------------------- math helpers

def phi(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def phi_inv(p: float) -> float:
    """Inverse normal CDF by bisection (accurate to 1e-10; the live code uses Acklam)."""
    p = min(max(p, 1e-9), 1 - 1e-9)
    lo, hi = -10.0, 10.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if phi(mid) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def live_formula_total_under(main_line: float, alt_line: float, sport: str, p_under_main: float = 0.5) -> float:
    """Port of prewarm_pool.normal_tail_under: P(total < alt_line)."""
    sd = TOTAL_SD.get(sport, 14.0)
    mu = main_line - sd * phi_inv(p_under_main)
    return phi((alt_line - mu) / sd)


def formula_margin_over(center: float, threshold: float, sport: str) -> float:
    """Symmetric normal P(margin > threshold) centred on the line (spread analogue of the live formula)."""
    sd = MARGIN_SD.get(sport, 12.0)
    return 1.0 - phi((threshold - center) / sd)


# ----------------------------------------------------------------------------- data

def season_key(sport: str, d: str) -> int:
    y, m = int(d[0:4]), int(d[5:7])
    if sport in ("nfl", "ncaaf", "nba", "ncaab", "nhl"):
        return y if m >= 7 else y - 1      # season named by its starting year
    return y                               # MLB


def load_games(sport: str, games_dir: str = GAMES_DIR) -> list[dict]:
    path = os.path.join(games_dir, f"games_{sport}.jsonl")
    out = []
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("tc") is None or r.get("ft") is None:
                continue
            r["season"] = season_key(sport, r["d"])
            out.append(r)
    out.sort(key=lambda r: (r["d"], str(r["g"])))
    return out


def total_residual(r: dict) -> float:
    """Final total minus closing total."""
    return float(r["ft"]) - float(r["tc"])


def spread_residual(r: dict) -> Optional[tuple[float, float]]:
    """(favourite margin minus favourite line, favourite line) or None for a pick'em / missing row.

    sc = closing home spread, negative = home favoured; hm = home margin.
    """
    sc, hm = r.get("sc"), r.get("hm")
    if sc is None or hm is None or float(sc) == 0.0:
        return None
    sc, hm = float(sc), float(hm)
    if sc < 0:                    # home favoured by -sc
        fav_line, fav_margin = -sc, hm
    else:                         # away favoured by sc
        fav_line, fav_margin = sc, -hm
    return fav_margin - fav_line, fav_line


# ----------------------------------------------------------------------------- engine (EXT-001)

@dataclass
class TailEngine:
    """Weighted empirical distribution of line-relative residuals from strictly earlier games."""
    sport: str
    market: str                       # "total" or "spread"
    residuals: list = field(default_factory=list)
    weights: list = field(default_factory=list)

    @classmethod
    def fit(cls, sport: str, market: str, residuals: Sequence[float],
            weights: Optional[Sequence[float]] = None) -> "TailEngine":
        w = list(weights) if weights is not None else [1.0] * len(residuals)
        return cls(sport, market, list(map(float, residuals)), w)

    @property
    def n(self) -> int:
        return len(self.residuals)

    @property
    def n_eff(self) -> float:
        s = sum(self.weights)
        s2 = sum(x * x for x in self.weights)
        return (s * s / s2) if s2 > 0 else 0.0

    def _wmean_sd(self) -> tuple[float, float]:
        W = sum(self.weights)
        if W <= 0:
            return 0.0, (TOTAL_SD if self.market == "total" else MARGIN_SD).get(self.sport, 14.0)
        m = sum(w * x for w, x in zip(self.weights, self.residuals)) / W
        v = sum(w * (x - m) ** 2 for w, x in zip(self.weights, self.residuals)) / W
        return m, math.sqrt(max(v, 1e-9))

    def _share(self, pred) -> float:
        W = sum(self.weights)
        if W <= 0:
            return float("nan")
        return sum(w for w, x in zip(self.weights, self.residuals) if pred(x)) / W

    def upper_tail(self, d: float) -> float:
        """Weighted share of games with residual > d (raw, no smoothing)."""
        return self._share(lambda x: x > d)

    def lower_tail(self, d: float) -> float:
        """Weighted share of games with residual < -d (raw, no smoothing)."""
        return self._share(lambda x: x < -d)

    def symmetric_tail(self, d: float) -> float:
        """Average of the two tails, smoothed toward a fitted zero-centred normal with NORMAL_PRIOR_M pseudo-games."""
        _, sd = self._wmean_sd()
        p_norm = 1.0 - phi(d / sd)
        raw = 0.5 * (self.upper_tail(d) + self.lower_tail(d))
        ne = self.n_eff
        return (ne * raw + NORMAL_PRIOR_M * p_norm) / (ne + NORMAL_PRIOR_M)

    def side_tail(self, d: float, side: str) -> float:
        """Side tail ('upper' or 'lower') shrunk toward the symmetric tail with SHRINK_K pseudo-games."""
        raw = self.upper_tail(d) if side == "upper" else self.lower_tail(d)
        sym = self.symmetric_tail(d)
        ne = self.n_eff
        return (ne * raw + SHRINK_K * sym) / (ne + SHRINK_K)

    def p_leg(self, leg_class: str, d: float, use_side: bool = True) -> float:
        """P(leg hits).

        leg_class: 'ceiling' = the outcome stays below line + d (NO on "over line + d", or NO on
                   "favourite wins by over fav_line + d");
                   'floor'   = the outcome stays above line - d (YES on "over line - d", or the
                   favourite margin stays above fav_line - d).
        d: distance from the line to the rung (positive; rungs sit on .5 so there is no push).
        """
        if d < 0:
            raise ValueError("d must be >= 0")
        if leg_class == "ceiling":
            tail = self.side_tail(d, "upper") if use_side else self.symmetric_tail(d)
        elif leg_class == "floor":
            tail = self.side_tail(d, "lower") if use_side else self.symmetric_tail(d)
        else:
            raise ValueError(leg_class)
        return 1.0 - tail


def recency_weights(seasons: Sequence[int], target_season: int,
                    half_life: float = RECENCY_HALF_LIFE_SEASONS) -> list[float]:
    return [0.5 ** ((target_season - s) / half_life) for s in seasons]


def side_active(market: str, sport: str, n_eff: float) -> bool:
    return (market, sport) in SIDE_ACTIVE and n_eff >= MIN_SIDE_N


# ----------------------------------------------------------------------------- walk-forward

TARGETS = (0.85, 0.90, 0.95)


def _leg_lines(center: float, sd: float, q: float) -> tuple[float, float]:
    """Ceiling and floor rungs on .5 at the formula's q-quantile distance."""
    d = sd * phi_inv(q)
    ceil_line = math.floor(center + d) + 0.5
    floor_line = math.floor(center - d) + 0.5
    return ceil_line, floor_line


def walkforward(sport: str, market: str, games: list[dict]) -> list[dict]:
    """Score every test game strictly with earlier games. Returns one row per synthetic leg.

    Models: F = live symmetric normal formula; V1 = symmetric empirical engine;
            V2 = side-specific engine, equal weights; V3 = side-specific engine, recency-weighted
            (multi-season sports only; equals V2 for single-season sports).
    """
    rows = []
    for r in games:
        if market == "total":
            r["_res"], r["_ctr"] = total_residual(r), float(r["tc"])
        else:
            sr = spread_residual(r)
            r["_res"], r["_ctr"] = (sr if sr else (None, None))
    gs = [r for r in games if r["_res"] is not None]
    seasons = sorted({r["season"] for r in gs})
    multi = len(seasons) >= 4
    if multi:
        blocks = [[r for r in gs if r["season"] == s] for s in seasons]
        first_test = 3 if sport == "nfl" else 1       # NFL: test 2018+, as CLA-198; MLB: test 2022+
    else:
        k = 5
        n = len(gs)
        blocks = [gs[i * n // k:(i + 1) * n // k] for i in range(k)]
        first_test = 1
    sd = (TOTAL_SD if market == "total" else MARGIN_SD)[sport]
    for bi in range(first_test, len(blocks)):
        train = [r for b in blocks[:bi] for r in b]
        test = blocks[bi]
        if len(train) < 100 or not test:
            continue
        res = [r["_res"] for r in train]
        e_eq = TailEngine.fit(sport, market, res)
        if multi:
            e_rw = TailEngine.fit(sport, market, res, recency_weights([r["season"] for r in train], test[0]["season"]))
        else:
            e_rw = e_eq
        for r in test:
            c = r["_ctr"]
            outcome = float(r["ft"]) if market == "total" else float(r["_res"]) + c   # fav margin
            for q in TARGETS:
                cl, fl = _leg_lines(c, sd, q)
                for leg_class, line in (("ceiling", cl), ("floor", fl)):
                    d = abs(line - c)
                    if market == "total":
                        f_under = live_formula_total_under(c, line, sport, 0.5)
                        pF = f_under if leg_class == "ceiling" else 1.0 - f_under
                    else:
                        p_over = formula_margin_over(c, line, sport)
                        pF = 1.0 - p_over if leg_class == "ceiling" else p_over
                    hit = int(outcome < line) if leg_class == "ceiling" else int(outcome > line)
                    rows.append({
                        "sport": sport, "market": market, "d": r["d"], "season": r["season"], "block": bi,
                        "g": r["g"], "q": q, "leg_class": leg_class, "line": line, "center": c,
                        "dist": round(d, 3), "hit": hit,
                        "pF": pF, "pV1": e_eq.p_leg(leg_class, d, use_side=False),
                        "pV2": e_eq.p_leg(leg_class, d, use_side=True),
                        "pV3": e_rw.p_leg(leg_class, d, use_side=True),
                        "n_train": len(train), "n_eff_v3": round(e_rw.n_eff, 1),
                    })
    return rows


def clustered_mean(vals: Sequence[float], clusters: Sequence) -> tuple[float, Optional[float]]:
    n = len(vals)
    if n == 0:
        return float("nan"), None
    m = sum(vals) / n
    by = defaultdict(float)
    for v, c in zip(vals, clusters):
        by[c] += v - m
    D = len(by)
    if D < 2:
        return m, None
    se = math.sqrt(D / (D - 1) * sum(s * s for s in by.values())) / n
    return m, se


def summarize(rows: list[dict]) -> list[dict]:
    cells = defaultdict(list)
    for r in rows:
        cells[(r["sport"], r["market"], r["leg_class"], r["q"])].append(r)
    out = []
    for (sp, mk, lc, q), rs in sorted(cells.items()):
        dates = [r["d"] for r in rs]
        hit = sum(r["hit"] for r in rs) / len(rs)
        cell = {"sport": sp, "market": mk, "leg_class": lc, "q": q, "n": len(rs),
                "n_dates": len(set(dates)), "hit": round(hit, 4)}
        b = {}
        for mname in ("pF", "pV1", "pV2", "pV3"):
            ps = [r[mname] for r in rs]
            cell["mean_" + mname] = round(sum(ps) / len(ps), 4)
            b[mname] = [(p - r["hit"]) ** 2 for p, r in zip(ps, rs)]
            cell["brier_" + mname] = round(sum(b[mname]) / len(rs), 5)
        for a, ref in (("pV3", "pF"), ("pV2", "pF"), ("pV3", "pV1"), ("pV2", "pV1")):
            m, se = clustered_mean([x - y for x, y in zip(b[a], b[ref])], dates)
            cell[f"dBrier_{a}_vs_{ref}"] = round(m, 6)
            cell[f"se_{a}_vs_{ref}"] = None if se is None else round(se, 6)
        out.append(cell)
    return out


# ----------------------------------------------------------------------------- Kalshi ladder (market check)

def _f(x) -> Optional[float]:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def read_kalshi_events(snapshot_dir: str, series: Iterable[str]) -> dict[str, list[dict]]:
    want = set(series)
    out = defaultdict(list)
    for f in sorted(glob.glob(os.path.join(snapshot_dir, "*.json"))):
        with open(f) as fh:
            d = json.load(fh)
        m = re.search(r"series_ticker=([A-Z0-9]+)", d.get("url", ""))
        if not m or m.group(1) not in want:
            continue
        for ev in (d.get("data") or {}).get("events", []):
            ev["_fetched_at"] = d.get("fetched_at")
            out[m.group(1)].append(ev)
    return out


def ladder_points_total(ev: dict, max_width: float = 0.05) -> list[tuple[float, float, float, float, str]]:
    """[(strike, yes_mid, yes_bid, yes_ask, ticker)] for tight 'Over X' rungs, sorted by strike."""
    pts = []
    for m in ev.get("markets", []):
        k, b, a = _f(m.get("floor_strike")), _f(m.get("yes_bid_dollars")), _f(m.get("yes_ask_dollars"))
        if k is None or b is None or a is None or a <= 0 or b <= 0 or a - b > max_width + 1e-9:
            continue
        pts.append((k, 0.5 * (a + b), b, a, m.get("ticker")))
    return sorted(pts)


def ladder_points_spread(ev: dict, max_width: float = 0.05):
    """Map both team ladders onto one axis: x = margin of the team named first in the ticker suffix set.

    Returns (team_a, [(x, P(margin_a > x) mid, bid, ask, ticker, side_team)]) where a rung
    'B wins by over k' becomes P(margin_a > -k) = 1 - P(B wins by over k).
    """
    by_team = defaultdict(list)
    for m in ev.get("markets", []):
        t = m.get("ticker", "")
        mm = re.match(r"^.*-([A-Z]+)(\d+)$", t)
        k, b, a = _f(m.get("floor_strike")), _f(m.get("yes_bid_dollars")), _f(m.get("yes_ask_dollars"))
        if not mm or k is None or b is None or a is None or a <= 0 or b <= 0 or a - b > max_width + 1e-9:
            continue
        by_team[mm.group(1)].append((k, 0.5 * (a + b), b, a, t))
    if not by_team:
        return None, []
    teams = sorted(by_team, key=lambda x: -len(by_team[x]))
    ta = teams[0]
    pts = [(k, mid, b, a, t, ta) for (k, mid, b, a, t) in by_team[ta]]
    for tb in teams[1:]:
        pts += [(-k, 1.0 - mid, 1.0 - a, 1.0 - b, t, tb) for (k, mid, b, a, t) in by_team[tb]]
    return ta, sorted(pts)


def interp_survival(pts, x: float) -> Optional[float]:
    """Linear interpolation of P(outcome > x) through ladder points (x_i, s_i); None outside range."""
    xs = [p[0] for p in pts]
    if not pts or x < xs[0] or x > xs[-1]:
        return None
    for (x0, s0, *_), (x1, s1, *_) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            return s0 if x1 == x0 else s0 + (s1 - s0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def ladder_median(pts) -> Optional[float]:
    for (x0, s0, *_), (x1, s1, *_) in zip(pts, pts[1:]):
        if (s0 - 0.5) * (s1 - 0.5) <= 0 and s0 != s1:
            return x0 + (0.5 - s0) * (x1 - x0) / (s1 - s0)
    return None


# ----------------------------------------------------------------------------- EXT-002 helpers

def goalie_start_bucket(p_opp_no1_starts: Optional[float]) -> str:
    """Audit tag only (CLA-198 5.2: no calibration value at 90c+)."""
    if p_opp_no1_starts is None:
        return "unknown"
    if p_opp_no1_starts < 0.35:
        return "backup_likely"
    if p_opp_no1_starts < 0.70:
        return "uncertain"
    return "no1_likely"


def load_goalie_start_table(path: str = os.path.join(REPO, "research/claude_architect/reports/CLA-190_scripts/nhl_goalie_start_wf.jsonl")) -> dict:
    """{(date, team_nhlapi_code): p_team_no1_starts}. Walk-forward probabilities from CLA-190."""
    out = {}
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            out[(r["d"], r["t"])] = r["p"]
    return out


KALSHI_TO_NHLAPI = {"TB": "TBL", "NJ": "NJD", "SJ": "SJS", "LA": "LAK"}


def two_speed_projection(minutes: Sequence[float], stat: Sequence[float],
                         hl_minutes: float = 2.0, hl_rate: float = 20.0) -> Optional[dict]:
    """EXT-002a model-side helper: EWMA minutes (fast) x minute-weighted EWMA per-minute rate (slow).

    Inputs are prior games, oldest first. Not a leg input: CLA-189/190/198 found it loses to the mid.
    """
    if not minutes or len(minutes) != len(stat):
        return None
    n = len(minutes)
    wm = [0.5 ** ((n - 1 - i) / hl_minutes) for i in range(n)]
    wr = [0.5 ** ((n - 1 - i) / hl_rate) * minutes[i] for i in range(n)]
    m_hat = sum(w * m for w, m in zip(wm, minutes)) / sum(wm)
    if sum(wr) <= 0:
        return {"minutes": m_hat, "rate": 0.0, "mean": 0.0}
    rate = sum(w * (s / m if m > 0 else 0.0) for w, s, m in zip(wr, stat, minutes)) / sum(wr)
    return {"minutes": round(m_hat, 4), "rate": round(rate, 6), "mean": round(m_hat * rate, 4)}


# ----------------------------------------------------------------------------- EXT-003 helpers

def price_band(mid: float) -> str:
    for hi, name in ((0.30, "lt30"), (0.50, "30_50"), (0.70, "50_70"), (0.90, "70_90"), (0.95, "90_95")):
        if mid < hi:
            return name
    return "95_plus"


def ticket_value(legs: Sequence[dict], stake_usd: float) -> dict:
    """Dollar value of a parlay ticket at the product of asks, using the leg mid as the hit probability.

    legs: [{"ask": float, "mid": float}] on the leg's own side. Assumes independent legs
    (cross-game; same-game pairs need the correlation overlay, not done here).
    """
    p_all = 1.0
    price_all = 1.0
    for l in legs:
        p_all *= l["mid"]
        price_all *= l["ask"]
    payout = stake_usd / price_all if price_all > 0 else float("nan")
    ev = p_all * payout
    return {"n_legs": len(legs), "p_all_hit_at_mid": round(p_all, 6), "multiplier_at_ask": round(1 / price_all, 4),
            "fair_multiplier_at_mid": round(1 / p_all, 4) if p_all > 0 else None,
            "stake_usd": round(stake_usd, 2), "payout_if_all_hit_usd": round(payout, 2),
            "expected_return_usd": round(ev, 2), "half_spread_cost_usd": round(stake_usd - ev, 2)}


# ----------------------------------------------------------------------------- shadow rows

SCHEMA_VERSION = "cla288.v1"


def shadow_game_line_row(*, ts_utc: str, slate_date: str, sport: str, market: str, ticker: str, side: str,
                         leg_class: str, line: float, center: float, center_source: str,
                         engine: TailEngine, ask: Optional[float], bid: Optional[float],
                         formula_p: Optional[float], consumer_tags: Optional[dict] = None) -> dict:
    """One audit row for a total or spread leg. Read by the parlay builder, Dabble builder and pre-bet audit."""
    d = abs(line - center)
    use_side = side_active(market, sport, engine.n_eff)
    p_sym = engine.p_leg(leg_class, d, use_side=False)
    p_side = engine.p_leg(leg_class, d, use_side=True) if use_side else None
    p_engine = p_side if p_side is not None else p_sym
    mid = None if ask is None or bid is None else round(0.5 * (ask + bid), 4)
    gap_formula = None if formula_p is None else round(100 * (formula_p - p_engine), 2)
    gap_mid = None if mid is None else round(100 * (mid - p_engine), 2)
    flags = []
    reliable = engine.n_eff >= MIN_SIDE_N
    if not reliable:
        flags.append("engine_sample_small")       # no engine-based flag on fewer than MIN_SIDE_N effective games
    if reliable and gap_formula is not None and abs(gap_formula) >= FLAG_GAP_PP:
        flags.append("formula_overrates_leg" if gap_formula > 0 else "formula_underrates_leg")
    if reliable and gap_mid is not None and abs(gap_mid) >= 3.0:
        flags.append("mid_engine_disagree_3pp")
    if ask is not None and bid is not None and ask - bid > 0.05:
        flags.append("wide_quote_gt5c")
    return {
        "schema": SCHEMA_VERSION, "row_type": "game_line_leg", "ts_utc": ts_utc, "slate_date": slate_date,
        "sport": sport, "market": market, "ticker": ticker, "side": side, "leg_class": leg_class,
        "line": line, "center": round(center, 3), "center_source": center_source, "dist": round(d, 3),
        "ask": ask, "bid": bid, "mid": mid, "price_band": None if mid is None else price_band(mid),
        "p_leg_shadow": mid if mid is not None else round(p_engine, 4),   # mid stays the leg probability
        "p_engine": round(p_engine, 4), "p_engine_symmetric": round(p_sym, 4),
        "p_engine_side": None if p_side is None else round(p_side, 4), "side_active": use_side,
        "p_live_formula": None if formula_p is None else round(formula_p, 4),
        "gap_formula_minus_engine_pp": gap_formula, "gap_mid_minus_engine_pp": gap_mid,
        "engine_n": engine.n, "engine_n_eff": round(engine.n_eff, 1), "engine_reliable": reliable,
        "flags": flags, "dabble_applicable": False,
        "shadow_only": True, "shadow_stake_usd": 0.0, **(consumer_tags or {}),
    }


def ladder_shadow_rows(snapshot_dir: str, asof: str, min_mid: float = 0.85) -> tuple[list[dict], list[dict]]:
    """Shadow rows for every tight 85c+ rung (either side) on NFL/NCAAF total and spread ladders.

    The engine is fitted on all games dated before `asof` (no results on or after it are read).
    Returns (rows, per-game market-vs-engine tail comparisons).
    """
    series_map = {"KXNFLTOTAL": ("nfl", "total"), "KXNCAAFTOTAL": ("ncaaf", "total"),
                  "KXNFLSPREAD": ("nfl", "spread"), "KXNCAAFSPREAD": ("ncaaf", "spread")}
    evs = read_kalshi_events(snapshot_dir, series_map)
    engines = {}
    for sp in ("nfl", "ncaaf"):
        g = [r for r in load_games(sp) if r["d"] < asof]
        tgt_season = season_key(sp, asof)
        tres = [total_residual(r) for r in g]
        engines[(sp, "total")] = TailEngine.fit(sp, "total", tres, recency_weights([r["season"] for r in g], tgt_season)
                                                if len({r["season"] for r in g}) >= 4 else None)
        sres = [(spread_residual(r), r["season"]) for r in g]
        sres = [(x[0][0], x[1]) for x in sres if x[0]]
        engines[(sp, "spread")] = TailEngine.fit(sp, "spread", [a for a, _ in sres],
                                                 recency_weights([s for _, s in sres], tgt_season)
                                                 if len({s for _, s in sres}) >= 4 else None)
    rows, comps = [], []
    for series, (sp, mk) in series_map.items():
        eng = engines[(sp, mk)]
        for ev in evs.get(series, []):
            ts = ev.get("_fetched_at") or ""
            if mk == "total":
                pts = ladder_points_total(ev)
                fav = None
            else:
                fav, pts = ladder_points_spread(ev)
            if len(pts) < 3:
                continue
            med = ladder_median(pts)
            if med is None:
                continue
            if mk == "spread" and med < 0:
                # orient to the market favourite: flip the axis so the favourite margin is positive
                pts = sorted([(-x, 1.0 - s, 1.0 - a, 1.0 - b, t, tm) for (x, s, b, a, t, tm) in pts])
                med = -med
            for dist in (10.25, 14.25, 17.25):
                up = interp_survival(pts, med + dist)
                lo_s = interp_survival(pts, med - dist)
                if up is None or lo_s is None:
                    continue
                comps.append({"sport": sp, "market": mk, "event": ev.get("event_ticker"), "median": round(med, 2),
                              "dist": dist, "mkt_upper": round(up, 4), "mkt_lower": round(1 - lo_s, 4),
                              "eng_upper": round(1 - eng.p_leg("ceiling", dist, side_active(mk, sp, eng.n_eff)), 4),
                              "eng_lower": round(1 - eng.p_leg("floor", dist, side_active(mk, sp, eng.n_eff)), 4),
                              "eng_upper_raw": round(eng.upper_tail(dist), 4), "eng_lower_raw": round(eng.lower_tail(dist), 4)})
            for p in pts:
                x, s_mid, s_bid, s_ask, ticker = p[0], p[1], p[2], p[3], p[4]
                # YES on "outcome > x" is a floor when x < median; NO on it is a ceiling when x > median.
                if x < med:
                    leg_class, side, mid, ask, bid = "floor", "yes", s_mid, s_ask, s_bid
                else:
                    leg_class, side, mid, ask, bid = "ceiling", "no", 1 - s_mid, 1 - s_bid, 1 - s_ask
                if mk == "spread" and x < 0:
                    # rung belongs to the underdog ladder: 'dog wins by over -x'; our side is NO on it
                    side = "no"
                if mid < min_mid:
                    continue
                formula = None
                if mk == "total":
                    fu = live_formula_total_under(med, x, sp, 0.5)
                    formula = fu if leg_class == "ceiling" else 1 - fu
                else:
                    po = formula_margin_over(med, x, sp)
                    formula = 1 - po if leg_class == "ceiling" else po
                rows.append(shadow_game_line_row(
                    ts_utc=ts, slate_date=asof, sport=sp, market=mk, ticker=ticker, side=side,
                    leg_class=leg_class, line=x, center=med, center_source="kalshi_ladder_50pct",
                    engine=eng, ask=round(ask, 4), bid=round(bid, 4), formula_p=formula,
                    consumer_tags={"event_ticker": ev.get("event_ticker")}))
    return rows, comps


# ----------------------------------------------------------------------------- CLI

def cmd_walkforward(args) -> int:
    all_rows = []
    for sp in CORE_SPORTS:
        g = load_games(sp)
        all_rows += walkforward(sp, "total", [dict(r) for r in g])
        if sp in SPREAD_SPORTS:
            all_rows += walkforward(sp, "spread", [dict(r) for r in g])
    summ = summarize(all_rows)
    if args.legs_out:
        with open(args.legs_out, "w") as fh:
            for r in all_rows:
                fh.write(json.dumps(r) + "\n")
    with open(args.out, "w") as fh:
        json.dump({"n_leg_rows": len(all_rows), "cells": summ,
                   "params": {"SHRINK_K": SHRINK_K, "NORMAL_PRIOR_M": NORMAL_PRIOR_M,
                              "RECENCY_HALF_LIFE_SEASONS": RECENCY_HALF_LIFE_SEASONS}}, fh, indent=1)
    print(f"wrote {args.out}: {len(summ)} cells from {len(all_rows)} synthetic legs")
    return 0


def cmd_ladder(args) -> int:
    rows, comps = ladder_shadow_rows(args.snapshot, args.asof)
    with open(args.out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    if args.comps_out:
        with open(args.comps_out, "w") as fh:
            for c in comps:
                fh.write(json.dumps(c) + "\n")
    print(f"wrote {len(rows)} shadow rows and {len(comps)} tail comparisons")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("walkforward")
    w.add_argument("--out", default="wf_summary.json")
    w.add_argument("--legs-out", default=None)
    l = sub.add_parser("ladder")
    l.add_argument("--snapshot", required=True)
    l.add_argument("--asof", default="2026-12-26")
    l.add_argument("--out", default="ladder_shadow_rows.jsonl")
    l.add_argument("--comps-out", default=None)
    sub.add_parser("selftest")
    a = ap.parse_args(argv)
    if a.cmd == "walkforward":
        return cmd_walkforward(a)
    if a.cmd == "ladder":
        return cmd_ladder(a)
    import unittest
    here = os.path.dirname(os.path.abspath(__file__))
    suite = unittest.defaultTestLoader.discover(here, pattern="test_cla288*.py")
    return 0 if unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
