"""CLA-706 prototype: marginal effect of adding one leg, best quote, live / sharp gate (shadow only).

Successor to CLA-670 `cla670_gate.py` (G670). Research only:
  * never places orders, never sends or accepts RFQs, never reads any database;
  * every output is a shadow row (`cla706.marginal_add_live.v3`) that the parlay builder,
    the Dabble 16-leg builder and the pre-bet audit can read; nothing here changes a live decision.

What is new versus G670
  1. `PriceCurve.fit` refits the RFQ markup curve r(A) = P/A walk-forward from earlier-day fills
     (CLA-670 hard-coded knots fitted on the whole of December, which is in-sample).
  2. `select_best_quote` scores every maker quote on one RFQ: payout credit vs the curve,
     poor-quote tag (relative to the curve), and the best-vs-second gap (the "best quote" half of the topic).
  3. `partition` / `partition_report` give the K = 1..4 split alternative (ticker cut or
     same-game-kept) with EV per dollar and P(at least one ticket wins).
  4. `decide` fixes 13 G670 defects (see report section 7): class derived from the ticker,
     exact-cent width test, phase recomputed from the tip clock, steam gate NOT_EVALUATED when
     the book open is missing, injury edition checked for every player prop, empty-half split bug.
  5. `dabble_pick` returns exactly 16 legs by p_hat or ABSTAIN.

Run the tests:  python3 test_cla706.py
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Iterable

SCHEMA = "cla706.marginal_add_live.v3"

# ---------------------------------------------------------------------------- thresholds
MAX_QUOTE_AGE_S = 300          # CLA-607/629
MAX_WIDTH_C = 5                # cents, CLA-125 (compared in integer cents, G670 float defect)
MAX_BOOK_AGE_S = 600           # two missed Odds API 5M polls
MAX_INJ_EDITION_AGE_S = 900    # inside T-90, CLA-114
INJ_WINDOW_MIN = 90
TAU = 0.02                     # cost budget per add (fraction of need)
LIVE_HAIRCUT = 0.04            # shadow, CLA-640 L1
U85_HAIRCUT = 0.04             # shadow, CLA-670 U85
PROT_YES_MIN_ASK = 0.96        # standing rule (CLA-296/648/693)
QUOTE_POOR_REL = 0.70          # display tag when credit < 0.70 x curve credit (CLA-706 r10: the G670 absolute
                               # 0.15 rule would have rejected 21% of December fills, 31% at 300x+)
BEST_GAP_WARN = 1.05           # second-best price / best price above this -> tag BEST_GAP
ADV_MOVE = -0.02               # book move against the leg
ADV_GAP = -0.04                # book now minus ask
U_REQUOTE = -0.04
U_TAG_FOR = 0.02
DABBLE_LEGS = 16
SG_SURCHARGE = 0.06            # shadow: GB-145 Dec 26 same-maker base+1 pairs, same-game adds +6.1c (n 8)
E_LO, E_HI = 0.09, 0.415       # observed range of the markup elasticity (Dec 26 ex-outlier .. Dec 15-21 week)

CORE6 = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
SERIES_SPORT = [("KXNCAAMB", "ncaab"), ("KXNCAAB", "ncaab"), ("KXNCAAF", "ncaaf"), ("KXNBA", "nba"),
                ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb")]
# team-level series stems (everything else under a core prefix is treated as a player prop)
TEAM_STEMS = ("TOTAL", "SPREAD", "GAME", "TEAMTOTAL", "1HTOTAL", "1HSPREAD", "2HTOTAL", "1QTOTAL",
              "1PTOTAL", "F5TOTAL", "F5SPREAD", "RL", "WINNER", "ML")


# ---------------------------------------------------------------------------- price curve
BAND_EDGES = (math.log(10), math.log(30), math.log(100), math.log(300))


def _median(xs: list[float]) -> float:
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


@dataclass
class PriceCurve:
    """ln r piecewise linear in ln(posted) = ln(1/A); through (0, 0); last-segment slope beyond."""
    knots: list[tuple[float, float]]
    tail_slope: float
    n_fit: int = 0

    @classmethod
    def cla670(cls) -> "PriceCurve":
        return cls([(1.19, 0.0227), (2.61, 0.162), (4.20, 0.323), (5.09, 0.435), (6.93, 0.813)], 0.206, 221)

    @classmethod
    def fit(cls, fills: Iterable[tuple[float, float]], min_n: int = 8) -> "PriceCurve":
        """fills: (A = product of leg asks, P = paid price per contract incl. fees). Earlier days only."""
        pts = [(math.log(1 / A), math.log(P / A)) for A, P in fills if 0 < A < 1 and P > 0]
        if len(pts) < min_n:
            return cls.cla670()
        bands: list[list[tuple[float, float]]] = [[] for _ in range(len(BAND_EDGES) + 1)]
        for x, y in pts:
            bands[sum(1 for e in BAND_EDGES if x >= e)].append((x, y))
        # merge any band with fewer than min_n fills into its upper neighbour (last into lower)
        merged: list[list[tuple[float, float]]] = []
        carry: list[tuple[float, float]] = []
        for b in bands:
            carry = carry + b
            if len(carry) >= min_n:
                merged.append(carry)
                carry = []
        if carry:
            if merged:
                merged[-1] = merged[-1] + carry
            else:
                merged.append(carry)
        knots = [(_median([p[0] for p in b]), _median([p[1] for p in b])) for b in merged]
        # pool-adjacent-violators so ln r never falls with ticket length
        vals = [[k[1], 1, k[0]] for k in knots]
        i = 0
        while i < len(vals) - 1:
            if vals[i][0] > vals[i + 1][0]:
                w = vals[i][1] + vals[i + 1][1]
                vals[i] = [(vals[i][0] * vals[i][1] + vals[i + 1][0] * vals[i + 1][1]) / w, w,
                           (vals[i][2] * vals[i][1] + vals[i + 1][2] * vals[i + 1][1]) / w]
                del vals[i + 1]
                i = max(i - 1, 0)
            else:
                i += 1
        knots = [(v[2], max(v[0], 0.0)) for v in vals]
        if len(knots) >= 2 and knots[-1][0] > knots[-2][0]:
            tail = max((knots[-1][1] - knots[-2][1]) / (knots[-1][0] - knots[-2][0]), 0.0)
        else:
            tail = knots[-1][1] / knots[-1][0] if knots[-1][0] > 0 else 0.0
        return cls([(round(x, 4), round(y, 4)) for x, y in knots], round(tail, 4), len(pts))

    def ln_r(self, A: float) -> float:
        x = math.log(1.0 / A)
        k = self.knots
        if x <= k[0][0]:
            return k[0][1] * x / k[0][0] if k[0][0] > 0 else 0.0
        if x >= k[-1][0]:
            return k[-1][1] + (x - k[-1][0]) * self.tail_slope
        for (x0, y0), (x1, y1) in zip(k, k[1:]):
            if x0 <= x < x1:
                return y0 + (x - x0) * (y1 - y0) / (x1 - x0)
        raise ValueError(A)

    def r(self, A: float) -> float:
        return math.exp(self.ln_r(A))

    def credit(self, A: float) -> float:
        """Share of the ask-product payout the market keeps for us: A / P."""
        return 1.0 / self.r(A)


def need_curve(ask: float, A_base: float, curve: PriceCurve) -> float:
    """Break-even hit probability for adding a leg at `ask` to a base whose ask product is A_base."""
    return ask * math.exp(curve.ln_r(A_base * ask) - curve.ln_r(A_base))


# ---------------------------------------------------------------------------- classification
def classify(ticker: str, side: str) -> dict:
    """Derive sport, series and leg class from the ticker (G670 trusted caller flags)."""
    series = ticker.split("-")[0].upper()
    sport = None
    for pre, sp in SERIES_SPORT:
        if series.startswith(pre):
            sport = sp
            stem = series[len(pre):]
            break
    else:
        stem = series
    is_prot = stem.endswith("PROT")
    stem_np = stem[:-4] if is_prot else stem
    is_team = any(stem_np == s or stem_np.endswith(s) for s in TEAM_STEMS) and not is_prot
    is_player = sport is not None and not is_team
    side = side.lower()
    if is_player and side == "yes":
        cls = "PROT_YES" if is_prot else "UNPROT_YES_PROP"
    elif is_player and side == "no":
        cls = "PLAYER_NO"
    elif side == "yes":
        cls = "TEAM_YES"
    else:
        cls = "TAIL_NO"
    return {"sport": sport, "series": series, "is_player_prop": is_player, "is_prot": is_prot, "cls": cls}


# ---------------------------------------------------------------------------- best quote
@dataclass
class Quote:
    maker: str
    yes_price: float      # price we would pay per contract (1 - maker no_bid)


def select_best_quote(quotes: list[Quote], A: float, curve: PriceCurve) -> dict:
    """Pick the lowest price; score it against the curve; never accepts anything."""
    q = sorted((x for x in quotes if 0 < x.yes_price < 0.999), key=lambda x: x.yes_price)
    if not q:
        return {"action": "NO_QUOTE", "tags": ["NO_QUOTE"], "n_quotes": 0}
    best = q[0]
    c_obs = A / best.yes_price
    c_curve = curve.credit(A)
    tags = []
    second = q[1].yes_price / best.yes_price if len(q) > 1 else None
    if second is not None and second > BEST_GAP_WARN:
        tags.append("BEST_GAP")
    if len(q) == 1:
        tags.append("SINGLE_MAKER")
    action = "TAKE_BEST"               # display only: the best available quote; accepting is never automatic
    if c_obs < QUOTE_POOR_REL * c_curve:
        tags.append("QUOTE_POOR")
    return {"action": action, "tags": tags, "n_quotes": len(q), "best_maker": best.maker,
            "best_price": best.yes_price, "c_obs": c_obs, "c_curve": c_curve,
            "payout_shortfall_vs_curve_pct": 100 * (1 - c_obs / c_curve),
            "second_over_best": second, "payout_per_dollar": 1.0 / best.yes_price}


# ---------------------------------------------------------------------------- partitions
@dataclass
class LegQ:
    ticker: str
    p_hat: float
    ask: float
    game: str = ""


def partition(legs: list[LegQ], K: int, mode: str = "ticker") -> list[list[LegQ]]:
    """Split a leg list into K tickets. 'ticker': sort by ticker, contiguous near-equal cuts.
    'game': keep each game's legs together, greedily balancing ln(ask product) across tickets."""
    if K <= 1:
        return [list(legs)]
    if mode == "ticker":
        s = sorted(legs, key=lambda l: l.ticker)
        n = len(s)
        cuts = [round(i * n / K) for i in range(K + 1)]
        return [s[cuts[i]:cuts[i + 1]] for i in range(K)]
    if mode == "game":
        groups: dict[str, list[LegQ]] = {}
        for l in legs:
            groups.setdefault(l.game or l.ticker, []).append(l)
        order = sorted(groups.values(), key=lambda g: (sum(math.log(x.ask) for x in g), g[0].ticker))
        bins: list[list[LegQ]] = [[] for _ in range(K)]
        load = [0.0] * K
        for g in order:
            j = max(range(K), key=lambda i: (load[i], -i))   # least negative ln A first
            bins[j].extend(g)
            load[j] += sum(math.log(x.ask) for x in g)
        return bins
    raise ValueError(mode)


def ev_per_dollar(parts: list[list[LegQ]], curve: PriceCurve) -> float:
    """Equal stake on each non-empty part. Empty parts are refused (G670 counted them as EV 1)."""
    if not parts or any(len(p) == 0 for p in parts):
        raise ValueError("empty ticket in partition")
    tot = 0.0
    for p in parts:
        A = math.prod(l.ask for l in p)
        tot += math.prod(l.p_hat for l in p) / (A * curve.r(A))
    return tot / len(parts)


def p_any_win(parts: list[list[LegQ]]) -> float:
    pn = 1.0
    for p in parts:
        pn *= 1 - math.prod(l.p_hat for l in p)
    return 1 - pn


def partition_report(legs: list[LegQ], curve: PriceCurve, stake: float, Ks=(1, 2, 3, 4)) -> list[dict]:
    """Display-only alternatives; the rung structure is Blaine's call."""
    out = []
    for K in Ks:
        for mode in (("ticker",) if K == 1 else ("ticker", "game")):
            parts = partition(legs, K, mode)
            if any(len(p) < 2 for p in parts):
                continue
            out.append({"K": K, "mode": mode, "stake_each": round(stake / K, 2),
                        "posted": [round(1 / math.prod(l.ask for l in p), 1) for p in parts],
                        "ev_per_dollar": round(ev_per_dollar(parts, curve), 4),
                        "p_any_win": round(p_any_win(parts), 4)})
    return out


# ---------------------------------------------------------------------------- per-leg gate
@dataclass
class Leg:
    ticker: str
    side: str
    ask: float
    bid: float
    quote_age_s: int | None
    tip_epoch: int | None
    own_status_changed_after_quote: bool = False
    injury_edition_age_s: int | None = None
    book_p_open: float | None = None
    book_p_now: float | None = None
    book_age_s: int | None = None
    kalshi_mid_open: float | None = None
    safer_rung_capped: bool = False
    game: str = ""


@dataclass
class Ctx:
    A_base: float
    stake: float
    curve: PriceCurve
    protected_picks_on: bool = True
    live_requested: bool = False
    ticket_label: str = ""
    base_games: frozenset = frozenset()


def decide(L: Leg, C: Ctx, t: int) -> dict:
    c = classify(L.ticker, L.side)
    ask_c, bid_c = round(L.ask * 100), round(L.bid * 100)
    mid = (ask_c + bid_c) / 200
    width_c = ask_c - bid_c
    if L.tip_epoch is None:
        phase = "UNKNOWN"
    else:
        phase = "LIVE" if t >= L.tip_epoch else "PRE"
    mins_to_tip = None if L.tip_epoch is None else (L.tip_epoch - t) / 60
    tags: list[str] = []
    row = {"schema": SCHEMA, "ticker": L.ticker, "side": L.side, "sport": c["sport"], "cls": c["cls"],
           "ticket_label": C.ticket_label, "t": t, "tip": L.tip_epoch, "phase": phase,
           "ask": L.ask, "mid": mid, "width_c": width_c, "quote_age_s": L.quote_age_s,
           "book_p_open": L.book_p_open, "book_p_now": L.book_p_now, "book_age_s": L.book_age_s,
           "A_base": C.A_base, "u": None, "adv": None, "steam_eval": "NOT_EVALUATED",
           "r_hat_base": None, "r_hat_with": None, "need_curve": None, "p_hat": None,
           "p_hat_u85": None, "p_hat_live": None, "cost_pct": None, "cost_dollars": None,
           "need_lo": None, "need_hi": None, "need_sg": None}

    def out(action: str) -> dict:
        row["tags"] = tags
        row["action"] = action
        return row

    # 0 hard standing orders -> BLOCK
    if c["sport"] not in CORE6:
        tags.append("SPORT_NOT_CORE6"); return out("BLOCK")
    if c["sport"] == "ncaab":
        tags.append("NCAAB_LIVE_EXCLUDED"); return out("BLOCK")
    if c["cls"] == "UNPROT_YES_PROP":
        tags.append("YES_PROP_NOT_PROT"); return out("BLOCK")
    if c["cls"] == "PROT_YES" and ask_c < round(PROT_YES_MIN_ASK * 100):
        tags.append("PROT_UNDER_96"); return out("BLOCK")
    if c["cls"] == "PLAYER_NO":
        tags.append("PLAYER_NO_CEILING"); return out("BLOCK")
    if not C.protected_picks_on:
        tags.append("PROTECTED_PICKS_OFF"); return out("BLOCK")
    if L.safer_rung_capped:
        tags.append("SWITCH_PLAYER"); return out("BLOCK")
    if phase == "UNKNOWN":
        tags.append("NO_TIP_CLOCK"); return out("BLOCK")
    if phase == "LIVE" and not C.live_requested:
        tags.append("LIVE_NOT_REQUESTED"); return out("BLOCK")

    # 1 freshness -> REQUOTE
    if L.quote_age_s is None or L.quote_age_s > MAX_QUOTE_AGE_S or width_c > MAX_WIDTH_C:
        tags.append("STALE_OR_WIDE"); return out("REQUOTE")
    if L.own_status_changed_after_quote:
        tags.append("OWN_NEWS"); return out("REQUOTE")
    if (c["is_player_prop"] and mins_to_tip is not None and mins_to_tip <= INJ_WINDOW_MIN
            and (L.injury_edition_age_s is None or L.injury_edition_age_s > MAX_INJ_EDITION_AGE_S)):
        tags.append("INJURY_EDITION_STALE"); return out("REQUOTE")
    if L.book_p_now is not None and (L.book_age_s is None or L.book_age_s > MAX_BOOK_AGE_S):
        tags.append("BOOK_STALE"); return out("REQUOTE")

    # 2 steam -> REQUOTE + HOLD one poll (CLA-670 real-leg WF null: no p shift)
    if L.book_p_open is not None and L.book_p_now is not None:
        row["steam_eval"] = "EVALUATED"
        mv = L.book_p_now - L.book_p_open
        adv = mv <= ADV_MOVE + 1e-9 and (L.book_p_now - L.ask) <= ADV_GAP + 1e-9
        row["adv"] = adv
        if L.kalshi_mid_open is not None:
            row["u"] = mv - (mid - L.kalshi_mid_open)
        if adv or (row["u"] is not None and row["u"] <= U_REQUOTE + 1e-9):
            tags.append("ADV"); return out("REQUOTE")
        if row["u"] is not None and row["u"] >= U_TAG_FOR - 1e-9:
            tags.append("STEAM_FOR")
    else:
        tags.append("STEAM_NOT_EVALUATED")

    # 3 probability: p = tight mid; shadow arms logged
    p = mid
    if 80 <= ask_c < 85:
        row["p_hat_u85"] = L.ask - U85_HAIRCUT
        tags.append("U85")
    if phase == "LIVE":
        row["p_hat_live"] = mid - LIVE_HAIRCUT
        p = row["p_hat_live"]          # live adds only when Blaine asked; haircut applied
        tags.append("LIVE_HAIRCUT")

    # 4 price of the add
    need = need_curve(L.ask, C.A_base, C.curve)
    cost = 1 - p / need
    row.update({"r_hat_base": C.curve.r(C.A_base), "r_hat_with": C.curve.r(C.A_base * L.ask),
                "need_curve": need, "p_hat": p, "cost_pct": 100 * cost,
                "cost_dollars": C.stake * max(cost, 0.0),
                "need_lo": L.ask ** (1 - E_LO), "need_hi": L.ask ** (1 - E_HI)})
    if L.game and L.game in C.base_games:
        row["need_sg"] = need + SG_SURCHARGE          # shadow only; action still uses need_curve
        tags.append("SAME_GAME_ADD")
    if p >= need:
        return out("ADD")
    if cost <= TAU:
        return out("ADD_COSTED")
    return out("REJECT_COST")


# ---------------------------------------------------------------------------- Dabble 16
def dabble_pick(cands: list[dict], n: int = DABBLE_LEGS) -> dict:
    """cands: rows with ticker, p_hat, action. Exactly 16 legs or ABSTAIN; one leg per ticker."""
    ok = [c for c in cands if c.get("action") in ("ADD", "ADD_COSTED") and c.get("p_hat") is not None]
    seen, pick = set(), []
    for c in sorted(ok, key=lambda c: (-c["p_hat"], c["ticker"])):
        base = c["ticker"]
        if base in seen:
            continue
        seen.add(base)
        pick.append(c)
        if len(pick) == n:
            break
    if len(pick) < n:
        return {"action": "ABSTAIN", "n_eligible": len(pick), "legs": []}
    return {"action": "SLIP_16", "legs": [c["ticker"] for c in pick],
            "p_all": math.prod(c["p_hat"] for c in pick),
            "exp_misses": sum(1 - c["p_hat"] for c in pick)}


# ---------------------------------------------------------------------------- schema
SHADOW_FIELDS = {
    "schema": str, "ticker": str, "side": str, "sport": (str, type(None)), "cls": str,
    "ticket_label": str, "t": int, "tip": (int, type(None)), "phase": str,
    "ask": float, "mid": float, "width_c": int, "quote_age_s": (int, type(None)),
    "book_p_open": (float, type(None)), "book_p_now": (float, type(None)), "book_age_s": (int, type(None)),
    "A_base": float, "u": (float, type(None)), "adv": (bool, type(None)), "steam_eval": str,
    "r_hat_base": (float, type(None)), "r_hat_with": (float, type(None)), "need_curve": (float, type(None)),
    "p_hat": (float, type(None)), "p_hat_u85": (float, type(None)), "p_hat_live": (float, type(None)),
    "cost_pct": (float, type(None)), "cost_dollars": (float, type(None)),
    "need_lo": (float, type(None)), "need_hi": (float, type(None)), "need_sg": (float, type(None)),
    "tags": list, "action": str,
}
ACTIONS = {"ADD", "ADD_COSTED", "REQUOTE", "BLOCK", "REJECT_COST"}


def validate_row(row: dict) -> list[str]:
    errs = []
    for k, typ in SHADOW_FIELDS.items():
        if k not in row:
            errs.append(f"missing {k}")
        elif not isinstance(row[k], typ) or (typ is int and isinstance(row[k], bool)):
            errs.append(f"type {k}={type(row[k]).__name__}")
    if row.get("action") not in ACTIONS:
        errs.append("bad action")
    if row.get("schema") != SCHEMA:
        errs.append("bad schema")
    return errs


# ---------------------------------------------------------------------------- ticket-level shadow rows
TICKET_SCHEMA = "cla706.ticket_length.v1"
DABBLE_SCHEMA = "cla706.dabble16.v1"


def ticket_row(label: str, legs: list[LegQ], stake: float, curve: PriceCurve,
               quotes: list[Quote] | None = None) -> dict:
    """One row per finished candidate ticket: length tax, split alternatives, best-quote check. Display only."""
    A = math.prod(l.ask for l in legs)
    row = {"schema": TICKET_SCHEMA, "ticket_label": label, "n_legs": len(legs), "A": A,
           "posted": 1 / A, "r_hat": curve.r(A), "credit_curve": curve.credit(A),
           "ev_per_dollar": ev_per_dollar([legs], curve), "p_win": math.prod(l.p_hat for l in legs),
           "same_game_share": _sg_share(legs), "alternatives": partition_report(legs, curve, stake),
           "quote_check": select_best_quote(quotes, A, curve) if quotes else None,
           "curve_n_fit": curve.n_fit, "stake": stake}
    return row


def _sg_share(legs: list[LegQ]) -> float:
    c: dict[str, int] = {}
    for l in legs:
        c[l.game] = c.get(l.game, 0) + 1
    return sum(1 for l in legs if c[l.game] >= 2) / len(legs) if legs else 0.0


def dabble_row(label: str, cands: list[dict]) -> dict:
    r = dabble_pick(cands)
    return {"schema": DABBLE_SCHEMA, "label": label, **r}
