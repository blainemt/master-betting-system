#!/usr/bin/env python3
"""CLA-088 prototype: sharp-anchored leg scoring and exact-16 slip diagnostics for Dabble.

Research prototype only. It reads no file, opens no database, calls no API and places nothing.

STATUS: NOT EXECUTED in the CLA-088 session (python3 was denied in that runner). The golden
values in self_test() were computed independently with jq in that session (report section 8.3),
so the first thing to do with this file is:

    python3 research/claude_architect/reports/CLA-088_scripts/dabble_anchor_score.py

which runs self_test() and prints PASS or the first failing check.

Pipeline (report section 6):
    book quotes -> anchor (tier T1..T4, de-vigged, staleness-checked, line-translated if needed)
    model p     -> shrink toward the anchor on the log-odds scale (default weight 0)
    shrunk p    -> per-cell Platt calibrator, shrunk to identity while the cell is small
    leg         -> eligibility codes (every leg needs a model AND an anchor)
    16 legs     -> Poisson-binomial diagnostics, with and without a common slate shock
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import median
from typing import Dict, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------------------------
# Constants (report section 6.6 lists every threshold with its evidence label)
# ---------------------------------------------------------------------------------------------
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}   # never soccer, tennis, UFC, other
N_LEGS = 16                                                    # a Dabble slip is always exactly 16 legs
SHARP_BOOKS = ("pinnacle", "circasports", "betonlineag")
MAJOR_BOOKS = ("fanduel", "draftkings", "betmgm", "williamhill_us", "betrivers", "fanatics",
               "espnbet", "bovada")
MAX_BOOK_QUOTE_AGE_MIN = 20.0      # Odds API market last_update older than this is ignored
MAX_DABBLE_PRICE_AGE_MIN = 30.0    # Dabble price_updated older than this cannot be the anchor (T4)
ANCHOR_DISPERSION_FLAG = 0.06      # max-min of per-book fair p above this -> flag
SHARP_DABBLE_GAP_CAP = 0.08        # |sharp anchor - Dabble no-vig| above this -> leg excluded
MODEL_ABOVE_ANCHOR_CAP = 0.07      # model - anchor above this, with anchor < 0.75 -> excluded
MODEL_ABOVE_EXEMPT_ANCHOR = 0.75
MODEL_BELOW_ANCHOR_FLAG = 0.10     # flag only (report section 3.3: these legs beat the market, n = 24)
MAX_UPLIFT = 0.02                  # final p may sit at most 2 points above the anchor
MAX_DOWN = 0.05                    # and at most 5 points below it
DEFAULT_W = {"nba": 0.0, "nhl": 0.0, "nfl": 0.0, "ncaab": 0.0, "ncaaf": 0.0, "mlb": 0.0}
PLATT_N0 = 300                     # pseudo-count that shrinks a cell calibrator toward identity
PROB_FLOOR = 0.70
PROB_TARGET = 0.80
MAX_PER_GAME = 4
MAX_PER_TEAM = 3
SLATE_TAU = 0.25                   # sd of the common log-odds shock used for the dispersed tails
HEDGE_16 = (10000.0, 250.0, 20.0, 8.0, 3.0, 1.0, 0.5)   # payout per $1 by number of misses 0..6


# ---------------------------------------------------------------------------------------------
# Basic maths
# ---------------------------------------------------------------------------------------------
def clip(p: float, lo: float = 0.01, hi: float = 0.99) -> float:
    return lo if p < lo else hi if p > hi else p


def logit(p: float) -> float:
    p = clip(p)
    return math.log(p / (1.0 - p))


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


# ---------------------------------------------------------------------------------------------
# De-vig
# ---------------------------------------------------------------------------------------------
def devig_proportional(dec_sel: float, dec_opp: float) -> float:
    a, b = 1.0 / dec_sel, 1.0 / dec_opp
    return a / (a + b)


def devig_power(dec_sel: float, dec_opp: float) -> float:
    """Solve (1/d_sel)^k + (1/d_opp)^k = 1 for k by bisection; return (1/d_sel)^k."""
    a, b = 1.0 / dec_sel, 1.0 / dec_opp
    f = lambda k: a ** k + b ** k - 1.0   # decreasing in k because 0 < a, b < 1
    lo, hi = 0.2, 5.0
    if f(lo) < 0 or f(hi) > 0:
        return devig_proportional(dec_sel, dec_opp)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return a ** lo


def devig_conservative(dec_sel: float, dec_opp: float) -> Tuple[float, float, float]:
    """Return (p_used, p_proportional, p_power). The lower value is used: at a 6-7% prop hold the
    two methods differ by 1-3 points on an 85-90% favourite (CLA-041 section 4)."""
    pp, pw = devig_proportional(dec_sel, dec_opp), devig_power(dec_sel, dec_opp)
    return min(pp, pw), pp, pw


# ---------------------------------------------------------------------------------------------
# Line translation (a book quotes 1.5 where Dabble quotes 0.5 or 2.5)
# ---------------------------------------------------------------------------------------------
def poisson_sf(k: int, lam: float) -> float:
    """P(X > k) for X ~ Poisson(lam), k >= -1."""
    if k < 0:
        return 1.0
    term = math.exp(-lam)
    cdf = term
    for i in range(1, k + 1):
        term *= lam / i
        cdf += term
    return max(0.0, 1.0 - cdf)


def translate_over_poisson(p_over_book: float, book_line: float, target_line: float) -> float:
    """Find lam with P(X > book_line) = p_over_book, return P(X > target_line).
    Use only for low-count stats (NHL shots/points/assists, NBA threes/steals/blocks)."""
    kb, kt = math.floor(book_line), math.floor(target_line)
    lo, hi = 1e-6, 80.0
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        if poisson_sf(kb, mid) < p_over_book:
            lo = mid
        else:
            hi = mid
    return poisson_sf(kt, 0.5 * (lo + hi))


# ---------------------------------------------------------------------------------------------
# Anchor
# ---------------------------------------------------------------------------------------------
@dataclass
class BookQuote:
    book: str
    line: float
    dec_over: float
    dec_under: float
    age_min: float            # minutes since the book's market last_update, at scoring time


@dataclass
class Anchor:
    p: Optional[float]
    tier: str                 # T1 pinnacle, T2 sharp set, T3 majors, T3b translated, T4 dabble, T5 none
    n_books: int = 0
    books: List[str] = field(default_factory=list)
    dispersion: Optional[float] = None
    translated: bool = False
    p_dabble_novig: Optional[float] = None
    flags: List[str] = field(default_factory=list)


def _fair(q: BookQuote, selection: str) -> float:
    sel, opp = (q.dec_over, q.dec_under) if selection == "over" else (q.dec_under, q.dec_over)
    return devig_conservative(sel, opp)[0]


def build_anchor(quotes: Sequence[BookQuote], line: float, selection: str,
                 dabble_dec_sel: Optional[float], dabble_dec_opp: Optional[float],
                 dabble_age_min: Optional[float], low_count_stat: bool) -> Anchor:
    """selection is 'over' (Dabble More) or 'under' (Dabble Less)."""
    flags: List[str] = []
    p_dab = None
    if dabble_dec_sel and dabble_dec_opp:
        p_dab = devig_proportional(dabble_dec_sel, dabble_dec_opp)   # Dabble overround is about zero
    fresh = [q for q in quotes if q.age_min <= MAX_BOOK_QUOTE_AGE_MIN and q.dec_over > 1 and q.dec_under > 1]
    if len(fresh) < len(quotes):
        flags.append("STALE_BOOK_QUOTES_DROPPED:%d" % (len(quotes) - len(fresh)))
    exact = {q.book: _fair(q, selection) for q in fresh if abs(q.line - line) < 1e-9}
    sharp = {b: p for b, p in exact.items() if b in SHARP_BOOKS}
    major = {b: p for b, p in exact.items() if b in MAJOR_BOOKS}

    def out(vals: Dict[str, float], tier: str, translated: bool = False) -> Anchor:
        disp = max(vals.values()) - min(vals.values()) if len(vals) > 1 else None
        if disp is not None and disp > ANCHOR_DISPERSION_FLAG:
            flags.append("ANCHOR_DISPERSED")
        return Anchor(median(vals.values()), tier, len(vals), sorted(vals), disp, translated, p_dab, flags)

    if "pinnacle" in sharp:
        return out(sharp, "T1")
    if sharp and len(exact) >= 2:
        return out(sharp, "T2")
    if len(major) >= 3:
        return out(major, "T3")
    if low_count_stat:
        tr: Dict[str, float] = {}
        for q in fresh:
            if q.book in SHARP_BOOKS or q.book in MAJOR_BOOKS:
                p_over = devig_conservative(q.dec_over, q.dec_under)[0]
                p_t = translate_over_poisson(p_over, q.line, line)
                tr[q.book] = p_t if selection == "over" else 1.0 - p_t
        if len(tr) >= 3:
            return out(tr, "T3b", translated=True)
    if p_dab is not None and dabble_age_min is not None and dabble_age_min <= MAX_DABBLE_PRICE_AGE_MIN:
        return Anchor(p_dab, "T4", 0, ["dabble"], None, False, p_dab, flags)
    if p_dab is not None:
        flags.append("STALE_DABBLE_PRICE")
    return Anchor(None, "T5", 0, [], None, False, p_dab, flags)


# ---------------------------------------------------------------------------------------------
# Shrink and calibrate
# ---------------------------------------------------------------------------------------------
def shrink_to_anchor(p_model: float, p_anchor: float, w: float,
                     max_uplift: float = MAX_UPLIFT, max_down: float = MAX_DOWN) -> float:
    """logit(p) = logit(anchor) + w * (logit(model) - logit(anchor)), then bounded around the anchor.
    w = 0 returns the anchor. The walk-forward fits in report section 4 never supported w > 0.15."""
    p = sigmoid(logit(p_anchor) + w * (logit(p_model) - logit(p_anchor)))
    return max(p_anchor - max_down, min(p_anchor + max_uplift, p))


def platt_shrunk(p: float, a: float, b: float, n: int, n0: int = PLATT_N0) -> float:
    """Cell calibrator logit(p') = a + b*logit(p), shrunk to identity by n/(n+n0)."""
    lam = n / float(n + n0)
    return sigmoid(lam * a + (1.0 + lam * (b - 1.0)) * logit(p))


# ---------------------------------------------------------------------------------------------
# Leg scoring
# ---------------------------------------------------------------------------------------------
@dataclass
class LegInput:
    sport: str
    player: str
    team: str
    game_id: str
    stat: str
    side: str                        # 'more' or 'less'
    line: float
    multiplier: float                # Dabble per-leg tag, 0.5 .. 1.0
    p_model: Optional[float]         # from a registered model (report section 6.4); None = UNMODELED
    model_id: Optional[str]
    quotes: Sequence[BookQuote] = ()
    dabble_dec_sel: Optional[float] = None
    dabble_dec_opp: Optional[float] = None
    dabble_age_min: Optional[float] = None
    low_count_stat: bool = False
    period: str = "full_game"
    availability_ok: bool = True     # injury / minutes / goalie / app-offered gates, computed upstream
    standing_exclusion: Optional[str] = None   # e.g. 'NHL_GOALS_LESS_NOV25', 'NFL_PROPS_OFF_COS028'


def score_leg(leg: LegInput, w_by_sport: Dict[str, float] = DEFAULT_W,
              calibrators: Optional[Dict[str, Tuple[float, float, int]]] = None) -> Dict:
    """Return the shadow row for one leg (report section 9.1). calibrators maps a cell key
    'sport|stat|side' to (a, b, n)."""
    reasons: List[str] = []
    if leg.sport not in CORE_SPORTS:
        reasons.append("NON_CORE_SPORT")
    if leg.period != "full_game":
        reasons.append("PERIOD_NOT_FULL_GAME")
    if not (0.5 - 1e-9 <= leg.multiplier <= 1.0 + 1e-9):
        reasons.append("MULTIPLIER_OUTSIDE_0.5_1.0")
    if not leg.availability_ok:
        reasons.append("AVAILABILITY_GATE")
    if leg.standing_exclusion:
        reasons.append("STANDING_EXCLUSION:" + leg.standing_exclusion)
    if leg.p_model is None or not leg.model_id:
        reasons.append("UNMODELED")
    selection = "over" if leg.side == "more" else "under"
    anc = build_anchor(leg.quotes, leg.line, selection, leg.dabble_dec_sel, leg.dabble_dec_opp,
                       leg.dabble_age_min, leg.low_count_stat)
    if anc.p is None:
        reasons.append("UNANCHORED")
    flags = list(anc.flags)
    p_shrunk = p_cal = gap = None
    cell = "%s|%s|%s" % (leg.sport, leg.stat, leg.side)
    cal_state = "identity_pending"
    if anc.p is not None and leg.p_model is not None:
        gap = leg.p_model - anc.p
        if gap > MODEL_ABOVE_ANCHOR_CAP and anc.p < MODEL_ABOVE_EXEMPT_ANCHOR:
            reasons.append("MODEL_ABOVE_ANCHOR_GT_7PP")
        if -gap > MODEL_BELOW_ANCHOR_FLAG:
            flags.append("MODEL_BELOW_ANCHOR_GT_10PP")
        if anc.tier != "T4" and anc.p_dabble_novig is not None \
                and abs(anc.p - anc.p_dabble_novig) > SHARP_DABBLE_GAP_CAP:
            reasons.append("SHARP_DABBLE_GAP_GT_8PP")
        p_shrunk = shrink_to_anchor(leg.p_model, anc.p, w_by_sport.get(leg.sport, 0.0))
        p_cal = p_shrunk
        if calibrators and cell in calibrators:
            a, b, n = calibrators[cell]
            p_cal = platt_shrunk(p_shrunk, a, b, n)
            cal_state = "platt_shrunk_n%d" % n
    return dict(sport=leg.sport, player=leg.player, team=leg.team, game_id=leg.game_id, stat=leg.stat,
                side=leg.side, line=leg.line, multiplier=leg.multiplier,
                p_model=leg.p_model, model_id=leg.model_id,
                p_anchor=anc.p, anchor_tier=anc.tier, anchor_books=anc.books, anchor_n_books=anc.n_books,
                anchor_dispersion=anc.dispersion, anchor_translated=anc.translated,
                p_dabble_novig=anc.p_dabble_novig, gap_model_minus_anchor=gap,
                p_shrunk=p_shrunk, p_final=p_cal, calibrator_cell=cell, calibrator_state=cal_state,
                eligible=(not reasons), reasons=reasons, flags=flags)


# ---------------------------------------------------------------------------------------------
# Slip maths
# ---------------------------------------------------------------------------------------------
def poisson_binomial(ps: Sequence[float]) -> List[float]:
    """pmf of the number of hits; index = hits."""
    d = [1.0]
    for p in ps:
        nd = [0.0] * (len(d) + 1)
        for k, v in enumerate(d):
            nd[k] += v * (1.0 - p)
            nd[k + 1] += v * p
        d = nd
    return d


def tail(pmf: Sequence[float], k: int) -> float:
    return sum(pmf[k:])


def hedge_value(pmf: Sequence[float], scale: float = 1.0, lam: float = 1.0) -> float:
    """Gross return per $1 on the 16-pick Hedge table. scale = app all-hit total / 10,000.
    lam = 1: every tier scales with the slip total (CLA-019 H_prop). lam = 0: only the top tier (H_top)."""
    n = len(pmf) - 1
    v = scale * HEDGE_16[0] * pmf[n]
    for m in range(1, len(HEDGE_16)):
        v += (scale ** lam) * HEDGE_16[m] * pmf[n - m]
    return v


def dispersed_pmf(ps: Sequence[float], tau: float = SLATE_TAU) -> List[float]:
    """Mixture over a common log-odds shock in {-2,-1,0,1,2}*tau with weights {1,4,6,4,1}/16."""
    out = [0.0] * (len(ps) + 1)
    for n, wt in ((-2, 1), (-1, 4), (0, 6), (1, 4), (2, 1)):
        pmf = poisson_binomial([sigmoid(logit(p) + n * tau) for p in ps])
        for k, v in enumerate(pmf):
            out[k] += wt / 16.0 * v
    return out


def slip_diagnostics(ps: Sequence[float], app_total: Optional[float] = None,
                     stake_dollars: float = 1.0, tau: float = SLATE_TAU) -> Dict:
    if len(ps) != N_LEGS:
        raise ValueError("a Dabble slip is exactly 16 legs")
    ind, dis = poisson_binomial(ps), dispersed_pmf(ps, tau)
    d = dict(n_legs=N_LEGS, expected_hits=sum(ps), avg_p=sum(ps) / N_LEGS, min_p=min(ps),
             legs_ge_80=sum(1 for p in ps if p >= PROB_TARGET), legs_lt_70=sum(1 for p in ps if p < PROB_FLOOR),
             p16_ind=ind[16], p_ge15_ind=tail(ind, 15), p_ge14_ind=tail(ind, 14), p_ge13_ind=tail(ind, 13),
             p16_disp=dis[16], p_ge15_disp=tail(dis, 15), p_ge13_disp=tail(dis, 13))
    if app_total is not None:
        s = app_total / 10000.0
        d.update(app_total=app_total, stake_dollars=stake_dollars,
                 ev_dollars_h_prop=stake_dollars * hedge_value(ind, s, 1.0),
                 ev_dollars_h_top=stake_dollars * hedge_value(ind, s, 0.0),
                 p_payout_ge_stake_h_prop=tail(ind, 16 - max([m for m in range(7) if (s * HEDGE_16[m]) >= 1.0],
                                                             default=-1)) if s * HEDGE_16[0] >= 1.0 else 0.0)
    return d


# ---------------------------------------------------------------------------------------------
# Exact-16 selection
# ---------------------------------------------------------------------------------------------
def select_16(rows: Sequence[Dict], max_per_game: int = MAX_PER_GAME,
              max_per_team: int = MAX_PER_TEAM) -> Tuple[List[Dict], Optional[str]]:
    """Probability-first greedy. Returns (16 legs, None) or ([], 'NO_SLIP: ...'). Never returns a
    shorter slip. Player rule: a player's candidate lines are tried best-first; if the best line is
    blocked by a cap, the player is skipped and the slot goes to another player. A riskier line of
    the same player is never substituted."""
    tier_rank = {"T1": 0, "T2": 1, "T3": 2, "T3b": 3, "T4": 4}
    pool = [r for r in rows if r["eligible"] and r["p_final"] is not None]
    pool.sort(key=lambda r: (-round(r["p_final"], 3), tier_rank.get(r["anchor_tier"], 9), -r["multiplier"]))
    out: List[Dict] = []
    seen_players, per_game, per_team = set(), {}, {}
    team_sides: Dict[Tuple[str, str], set] = {}
    for r in pool:
        if len(out) == N_LEGS:
            break
        pl = (r["sport"], r["player"])
        if pl in seen_players:
            continue
        seen_players.add(pl)                      # best line decides; no fallback to a riskier line
        g, t = (r["sport"], r["game_id"]), (r["sport"], r["team"])
        if per_game.get(g, 0) >= max_per_game or per_team.get(t, 0) >= max_per_team:
            continue
        sides = team_sides.setdefault(t, set())
        if sides and r["side"] not in sides:      # no More and Less on the same team (report 3.6)
            continue
        sides.add(r["side"])
        per_game[g] = per_game.get(g, 0) + 1
        per_team[t] = per_team.get(t, 0) + 1
        out.append(r)
    if len(out) < N_LEGS:
        return [], "NO_SLIP: %d eligible legs fit the constraints (pool %d); a slip must be exactly 16" % (
            len(out), len(pool))
    return out, None


# ---------------------------------------------------------------------------------------------
# Self test (golden values computed with jq in the CLA-088 session)
# ---------------------------------------------------------------------------------------------
def self_test() -> None:
    def chk(name: str, got: float, want: float, tol: float = 2e-4) -> None:
        if abs(got - want) > tol:
            raise AssertionError("%s: got %.6f want %.6f" % (name, got, want))

    chk("devig_prop", devig_proportional(1.48, 3.12), 0.678261, 1e-5)
    chk("devig_power", devig_power(1.48, 3.12), 0.677277, 1e-5)
    chk("shrink", shrink_to_anchor(0.82, 0.567, 0.15, max_uplift=1.0, max_down=1.0), 0.612215, 1e-5)
    chk("shrink_w0", shrink_to_anchor(0.82, 0.567, 0.0), 0.567, 1e-9)
    het = poisson_binomial([0.60 + 0.02 * i for i in range(16)])
    chk("het_E", sum(k * v for k, v in enumerate(het)), 12.0)
    chk("het_p16", het[16], 0.008867, 1e-5)
    chk("het_ge15", tail(het, 15), 0.059093, 1e-5)
    chk("het_ge13", tail(het, 13), 0.400738, 1e-5)
    chk("G60", hedge_value(poisson_binomial([0.6] * 16)), 4.8145, 1e-3)
    chk("G70", hedge_value(poisson_binomial([0.7] * 16)), 42.4714, 1e-3)
    chk("G85", hedge_value(poisson_binomial([0.85] * 16)), 802.7587, 1e-2)
    u85 = poisson_binomial([0.85] * 16)
    chk("u85_ge13", tail(u85, 13), 0.7899)
    chk("u85_p16", u85[16], 0.074251, 1e-5)
    d85 = dispersed_pmf([0.85] * 16, 0.25)
    chk("d85_ge13", tail(d85, 13), 0.7711)
    chk("d85_ge15", tail(d85, 15), 0.2917)
    chk("d85_p16", d85[16], 0.08255, 1e-5)
    # structural checks (no golden value needed)
    assert abs(translate_over_poisson(poisson_sf(1, 2.2), 1.5, 1.5) - poisson_sf(1, 2.2)) < 1e-6
    a = build_anchor([BookQuote("pinnacle", 0.5, 4.6, 1.19, 5.0)], 0.5, "under", 1.15, 5.5, 10.0, True)
    assert a.tier == "T1" and 0.78 < a.p < 0.82
    a4 = build_anchor([], 0.5, "under", 1.15, 5.5, 10.0, True)
    assert a4.tier == "T4"
    a5 = build_anchor([], 0.5, "under", 1.15, 5.5, 400.0, True)
    assert a5.tier == "T5" and "STALE_DABBLE_PRICE" in a5.flags
    leg = LegInput("nba", "X", "AAA", "g1", "double_double", "less", 0.5, 0.5, None, None,
                   dabble_dec_sel=1.15, dabble_dec_opp=5.5, dabble_age_min=5.0)
    assert "UNMODELED" in score_leg(leg)["reasons"]
    rows = [dict(eligible=True, p_final=0.8, anchor_tier="T1", multiplier=0.5, sport="nba",
                 player="p%d" % i, team="t%d" % (i % 10), game_id="g%d" % (i % 5), side="less")
            for i in range(15)]
    assert select_16(rows)[1] is not None          # 15 legs is never a slip
    print("PASS")


if __name__ == "__main__":
    self_test()
