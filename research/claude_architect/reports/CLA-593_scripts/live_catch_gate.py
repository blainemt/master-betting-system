"""CLA-593 prototype: live and sharp-market gate for NFL receiving legs (catalog NFL-03).

Research / shadow only. NOT EXECUTED in the authoring session (python was refused in the
Claude Architect runner); every expected value in test_live_catch_gate.py comes from the jq run
recorded in README.md. Run the tests before trusting anything here.

Never places orders, never sends RFQs, never opens a SQLite database, never reads secrets.
The optional parquet loader reads data/odds_api_historical/event_odds/sport=nfl/* only.

Rules implemented (report sections in brackets):
  S1-S5 staleness checks            [5.3]
  ST1-ST3 sharp-book steam rules    [5.4]
  N1-N4 injury / QB news rules      [5.5]
  G-LIVE-REC-1 live in-game gate    [5.6]
Catch-rate flags are carried for ORDERING ONLY and never change a probability.
"""
from __future__ import annotations

import bisect
import json
import math
import re
import sys
from dataclasses import dataclass, field, asdict
from typing import Optional

SCHEMA = "cla593.nfl03.live.v1"

# Halftime state model, Split B fit (2026 weeks 7-12). Order: const, mu/2, H1 stat, H1 targets.
REC_B1 = [0.0182, 0.7775, -0.0604, 0.1222]
YDS_B1 = [0.9537, 0.8213, -0.0357, 1.0414]
# Empirical quantiles of (y2 + 5) / (fit + 5) on the fit set (n = 415).
YDS_RATIO_Q = [(0.02, 0.142), (0.05, 0.174), (0.10, 0.192), (0.20, 0.254), (0.30, 0.347),
               (0.40, 0.540), (0.50, 0.745), (0.60, 0.922), (0.70, 1.253), (0.80, 1.694),
               (0.90, 2.296), (0.95, 2.921), (0.98, 3.409)]

LIVE_NO_MIN_STATE = 0.95
LIVE_NO_MIN_ASK = 0.95
MODEL_OVER_MID_FLAG = 0.05
STEAM_PP = 2.0
QUOTE_MAX_AGE_S = 60
QUOTE_MAX_WIDTH = 0.05
BOOK_MAX_AGE_S = 600
BOOK_MIN_N = 2
MODEL_MAX_AGE_S_LATE = 1800
LIVE_MAX_PLAY_AGE_S = 90
NEWS_PENDING_S = 1200
ITT_DROP = 1.5

# ---------------------------------------------------------------- play-text classifier
_NM = r"[A-Z][a-z]{0,2}\.(?:St\. )?[A-Z][A-Za-z'\-]+"


def classify(text: str) -> Optional[dict]:
    """Port of CLA-219 P1 (plus nothing else). Returns {cls, r, q, dep} or None."""
    t = text.split("TWO-POINT CONVERSION")[0]
    if re.search(r"No Play|spiked", t) or " pass " not in t:
        return None
    mq = re.search(r"([A-Z][a-z]{0,2}\.[A-Za-z'\-]+) pass ", t)
    q = mq.group(1) if mq else None
    md = re.search(r" pass (?:incomplete )?(short|deep)", t)
    dep = md.group(1) if md else None
    if "INTERCEPTED" in t:
        mr = re.search(r"intended for (" + _NM + ")", t)
        c = {"cls": "INT", "r": mr.group(1) if mr else None}
    elif " pass incomplete" in t:
        m = re.search(r" pass incomplete(?: short| deep)?(?: left| middle| right)? to (" + _NM + ")(.*)", t)
        if m is None:
            c = {"cls": "NOTGT", "r": None}
        elif m.group(2).startswith(" ("):
            c = {"cls": "PD", "r": m.group(1)}
        elif m.group(2).startswith(" ["):
            c = {"cls": "HIT", "r": m.group(1)}
        else:
            c = {"cls": "CLEAN", "r": m.group(1)}
    else:
        m = re.search(r" pass(?: short| deep)?(?: left| middle| right)? to (" + _NM + ")", t)
        if m is None:
            return None
        c = {"cls": "CMP", "r": m.group(1)}
    if c["r"] is not None:
        c["r"] = c["r"].replace(" ", "")
    c.update(q=q, dep=dep)
    return c


def h1_counts(espn_summary: dict, receiver_key: str, team: str, through_period: int = 2) -> dict:
    """Targets, receptions, yards, uncatchable-like targets for one receiver through a period.
    Also returns team target and uncatchable counts for the same window."""
    out = {"t": 0, "c": 0, "y": 0, "u": 0, "tt": 0, "tu": 0}
    fix = {"WSH": "WAS", "LAR": "LA"}
    for d in (espn_summary.get("drives") or {}).get("previous") or []:
        tm = fix.get((d.get("team") or {}).get("abbreviation"), (d.get("team") or {}).get("abbreviation"))
        if tm != team:
            continue
        for p in d.get("plays") or []:
            if p.get("text") is None or (p.get("period") or {}).get("number", 9) > through_period:
                continue
            c = classify(p["text"])
            if c is None or c["r"] is None:
                continue
            unc = c["cls"] in ("CLEAN", "HIT")
            out["tt"] += 1
            out["tu"] += int(unc)
            if c["r"] == receiver_key:
                out["t"] += 1
                out["u"] += int(unc)
                if c["cls"] == "CMP":
                    out["c"] += 1
                    out["y"] += int(p.get("statYardage") or 0)
    return out


# ---------------------------------------------------------------- halftime state model
def poisson_tail(lam: float, k: int) -> float:
    """P(N >= k) for N ~ Poisson(lam)."""
    if k <= 0:
        return 1.0
    s, term = 0.0, math.exp(-lam)
    for i in range(k):
        s += term
        term *= lam / (i + 1)
    return max(0.0, 1.0 - s)


def _ratio_cdf(x: float) -> float:
    qs = [q for q, _ in YDS_RATIO_Q]
    vs = [v for _, v in YDS_RATIO_Q]
    if x <= vs[0]:
        return qs[0] * x / vs[0] if vs[0] > 0 else 0.0
    if x >= vs[-1]:
        return min(1.0, qs[-1] + (1 - qs[-1]) * (1 - math.exp(-(x - vs[-1]))))
    i = bisect.bisect_left(vs, x)
    x0, x1, q0, q1 = vs[i - 1], vs[i], qs[i - 1], qs[i]
    return q0 + (q1 - q0) * (x - x0) / (x1 - x0)


def h2_fit(market: str, mu_full: float, h1_stat: float, h1_targets: float) -> float:
    b = REC_B1 if market == "rec" else YDS_B1
    return b[0] + b[1] * (mu_full / 2.0) + b[2] * h1_stat + b[3] * h1_targets


def p_state(market: str, side: str, rung: int, mu_full: float, h1: dict) -> Optional[float]:
    """Probability the leg wins given the halftime state. None if already settled."""
    s1 = h1["c"] if market == "rec" else h1["y"]
    if s1 >= rung:
        return None  # YES already won / NO already lost
    need = rung - s1
    fit = h2_fit(market, mu_full, s1, h1["t"])
    if market == "rec":
        q = poisson_tail(max(fit, 0.05), int(need))
    else:
        f = max(fit, 1.0)
        q = 1.0 - _ratio_cdf((need + 5.0) / (f + 5.0))
    return q if side == "yes" else 1.0 - q


# ---------------------------------------------------------------- rule inputs
@dataclass
class Quote:
    mid: float
    ask: float
    bid: float
    age_s: float


@dataclass
class Book:
    fair_now: Optional[float] = None   # devigged over-probability at the leg rung, toward YES
    fair_ref: Optional[float] = None
    n_books: int = 0
    age_s: Optional[float] = None
    itt_move: Optional[float] = None   # receiver team implied total now - Tuesday open (ST3)


@dataclass
class News:
    own_status_changed: bool = False
    qb_changed_unrated: bool = False
    teammate_out: bool = False
    stamp_age_s: Optional[float] = None
    mid_moved_since_stamp: bool = False


@dataclass
class LiveState:
    period: int
    clock: str
    last_play_age_s: float
    score_mismatch: bool
    score_consistent_with_prev: bool


@dataclass
class Leg:
    ticker: str
    side: str
    market: str  # rec | recy
    rung: int
    player_key: str
    team: str
    event_id: str
    kickoff_utc: str
    lead_min: float
    p_model: float
    model_age_s: float
    rated_before_last_news: bool
    vol4: Optional[float] = None
    mu_full: Optional[float] = None
    catch_flags: dict = field(default_factory=dict)


def decide(leg: Leg, quote: Quote, book: Book, news: News, live: Optional[LiveState] = None,
           h1: Optional[dict] = None, ts_utc: str = "") -> dict:
    reasons, stale = [], []
    width = quote.ask - quote.bid
    if quote.age_s > QUOTE_MAX_AGE_S or width >= QUOTE_MAX_WIDTH:
        stale.append("S1")
    if leg.rated_before_last_news:
        stale.append("S2")
    if book.age_s is None or book.age_s > BOOK_MAX_AGE_S or book.n_books < BOOK_MIN_N:
        steam_state, steam_pp = "UNKNOWN", None
        stale.append("S3")
    else:
        mv = (book.fair_now - book.fair_ref) * 100.0
        steam_pp = mv if leg.side == "yes" else -mv
        steam_state = "AGAINST" if steam_pp <= -STEAM_PP else ("FOR" if steam_pp >= STEAM_PP else "OK")
    if 0 <= leg.lead_min <= 120 and leg.model_age_s > MODEL_MAX_AGE_S_LATE:
        stale.append("S4")

    # news
    if news.own_status_changed:
        news_state = "OWN_STATUS"
    elif news.qb_changed_unrated:
        news_state = "QB_CHANGE"
    elif news.stamp_age_s is not None and news.stamp_age_s < NEWS_PENDING_S and not news.mid_moved_since_stamp:
        news_state = "PENDING"
    elif news.teammate_out:
        news_state = "TEAMMATE_OUT"
    else:
        news_state = "OK"

    decision, p_use, live_obj = "ALLOW", min(leg.p_model, quote.mid), None
    if "S1" in stale:
        decision = "REQUOTE"; reasons.append("S1_quote_stale_or_wide")
    if "S2" in stale or "S4" in stale:
        decision = "REQUOTE"; reasons.append("S2_S4_rerate")
    if steam_state == "AGAINST":
        decision = "REQUOTE"; reasons.append("ST1_steam_against")
    gl_steam = "UNKNOWN" if book.itt_move is None else ("DOWN" if book.itt_move <= -ITT_DROP else "OK")
    if gl_steam == "DOWN" and leg.side == "yes":
        decision = "BLOCK"; reasons.append("ST3_itt_drop_yes")
    if news_state == "OWN_STATUS":
        decision = "BLOCK"; reasons.append("N1_own_status")
    if news_state == "QB_CHANGE" and leg.side == "yes":
        decision = "BLOCK"; reasons.append("N2_qb_change_yes")
    if news_state == "PENDING":
        decision = "HOLD"; reasons.append("N4_news_pending")

    if leg.lead_min < 0:  # in play
        fresh = bool(live and live.last_play_age_s < LIVE_MAX_PLAY_AGE_S and not live.score_mismatch
                     and live.score_consistent_with_prev and h1 is not None)
        ps = None
        if fresh and leg.mu_full is not None:
            ps = p_state(leg.market, leg.side, leg.rung, leg.mu_full, h1)
        live_obj = {"period": live.period if live else None, "clock": live.clock if live else None,
                    "c_so_far": (h1 or {}).get("c"), "y_so_far": (h1 or {}).get("y"),
                    "t_so_far": (h1 or {}).get("t"),
                    "team_unc_share_h1": ((h1 or {}).get("tu", 0) / (h1 or {}).get("tt", 1)) if (h1 or {}).get("tt") else None,
                    "p_state": ps, "fresh": fresh}
        if not fresh:
            decision = "BLOCK"; reasons.append("S5_stale_state")
        elif leg.side == "yes":
            decision = "BLOCK"; reasons.append("G1_live_yes_receiving")
        elif ps is None:
            decision = "BLOCK"; reasons.append("G1_already_lost")
        elif live.period <= 2:
            decision = "BLOCK"; reasons.append("G1_pre_halftime_unmodeled")
        elif ps < LIVE_NO_MIN_STATE:
            decision = "BLOCK"; reasons.append("G1_state_below_0.95")
        elif quote.ask < LIVE_NO_MIN_ASK:
            decision = "BLOCK"; reasons.append("G1_ask_below_0.95")
        else:
            if ps - quote.mid > MODEL_OVER_MID_FLAG:
                reasons.append("G1_model_over_mid_flag")
            p_use = min(ps, quote.mid)

    return {
        "schema": SCHEMA, "ts_utc": ts_utc, "phase": "LIVE" if leg.lead_min < 0 else "PRE",
        "ticker": leg.ticker, "side": leg.side, "series": leg.ticker.split("-")[0],
        "event_id": leg.event_id, "player": leg.player_key, "team": leg.team, "market": leg.market,
        "rung": leg.rung, "kickoff_utc": leg.kickoff_utc, "lead_min": leg.lead_min,
        "p_model": leg.p_model, "mid": quote.mid, "ask": quote.ask, "width": round(width, 4),
        "p_use": p_use, "vol4": leg.vol4, "catch_flags": leg.catch_flags, "stale_flags": stale,
        "book_fair": book.fair_now, "book_ref": book.fair_ref, "steam_pp": steam_pp,
        "kalshi_lag_pp": None if book.fair_now is None else round((book.fair_now - quote.mid) * 100, 2),
        "book_n": book.n_books, "book_age_s": book.age_s, "steam_state": steam_state,
        "itt_move": book.itt_move, "gl_steam": gl_steam,
        "news_state": news_state, "live": live_obj, "decision": decision, "reasons": reasons,
        "result": None,
    }


# ---------------------------------------------------------------- optional archive loader
def load_nfl_book_props(base: str, kind: str = "close"):
    """Slim the Odds API NFL event-odds parquet to receiving rows. Needs pandas + pyarrow.
    Columns seen in the footers: requested_date, event_id, commence_time, home_team, away_team,
    bookmaker, book_last_update, market, market_last_update, outcome, player, point, price."""
    import glob
    import os
    import pandas as pd  # noqa: WPS433
    keep = {"player_receptions", "player_receptions_alternate",
            "player_reception_yds", "player_reception_yds_alternate"}
    frames = []
    for f in sorted(glob.glob(os.path.join(base, "sport=nfl", "kind=%s" % kind, "*.parquet"))):
        df = pd.read_parquet(f)
        df = df[df["market"].isin(keep)]
        if not df.empty:
            frames.append(df)
    return pd.concat(frames) if frames else pd.DataFrame()


if __name__ == "__main__":
    for line in sys.stdin:
        rec = json.loads(line)
        print(json.dumps(decide(Leg(**rec["leg"]), Quote(**rec["quote"]), Book(**rec.get("book", {})),
                                News(**rec.get("news", {})),
                                LiveState(**rec["live"]) if rec.get("live") else None,
                                rec.get("h1"), rec.get("ts_utc", ""))))
