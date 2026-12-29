"""CLA-613 NHL live shot-state gate: prototype, shadow only.

UNEXECUTED: python was refused in the Claude Architect parallel runner on
2026-12-28. The jq programs in README.md are the reference implementation.
Port logic mirrors them; check parity before any use.

Research-only. Never places bets, never sends RFQs, never touches live
models. It only emits shadow rows. Inputs are ESPN NHL summary JSON (plays),
a live_state_v1 tape row, a Kalshi quote dict, an optional book-line dict,
and as-of player rates computed from strictly earlier games.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from typing import Optional

VERSION = "nhl613-v1"
SHOT_TYPES = {"Shot", "Goal", "Missed", "Blocked"}

# Shrinkage targets from the Oct 28 - Dec 26 2026 ESPN extract (report section 1).
MU_SOG = {"F": 1.641, "D": 1.284}
ON_SHARE = {"F": 0.5138, "D": 0.4250}
# Live M0 fit, last walk-forward fold (Dec 13-26 test). Per state k.
M0_BETA = {1: (-0.004, 1.029, -0.010), 2: (-0.039, 1.088, -0.009)}
# Silent-shooter multipliers on P(1+ more SOG) (report section 7).
SILENT_MULT = {1: 0.92, 2: 0.80}
CLOCK_RATE_FLOOR = 0.30

# Staleness thresholds (report section 5).
MAX_TAPE_AGE_S = 90
MAX_PLAY_AGE_S = 120
MAX_QUOTE_AGE_LIVE_S = 60
MAX_QUOTE_AGE_PRE_S = 15 * 60
MAX_WIDTH = 0.05
MAX_BOOK_AGE_S = 10 * 60
MIN_NEWS_SETTLE_S = 20 * 60


@dataclass
class PeriodState:
    k: int
    x: int = 0      # SOG so far (Shot + Goal)
    a: int = 0      # attempts so far (SOG + blocked + missed)
    bl: int = 0
    ms: int = 0
    g: int = 0
    ap: int = 0

    @property
    def pts(self) -> int:
        return self.g + self.ap

    @property
    def silent(self) -> bool:
        return self.a == 0

    @property
    def f(self) -> float:
        return (3 - self.k) / 3.0


def _shooter(play: dict) -> Optional[str]:
    for p in play.get("participants") or []:
        if p.get("type") in ("shooter", "scorer"):
            return str((p.get("athlete") or {}).get("id"))
    return None


def period_state(plays: list, pid: str, k: int) -> PeriodState:
    """Count the player's shot events in periods 1..k (same rules as the jq extract)."""
    st = PeriodState(k=k)
    pid = str(pid)
    for e in plays:
        per = (e.get("period") or {}).get("number")
        if per is None or per > k:
            continue
        ty = (e.get("type") or {}).get("text")
        if ty in SHOT_TYPES and _shooter(e) == pid:
            if ty in ("Shot", "Goal"):
                st.x += 1
            if ty == "Goal":
                st.g += 1
            if ty == "Blocked":
                st.bl += 1
            if ty == "Missed":
                st.ms += 1
        if ty == "Goal":
            for p in e.get("participants") or []:
                if p.get("type") == "assister" and str((p.get("athlete") or {}).get("id")) == pid:
                    st.ap += 1
    st.a = st.x + st.bl + st.ms
    return st


def shrunk_sog_rate(pn: int, ps: float, pos: str, k0: float = 5.0) -> float:
    return (ps + k0 * MU_SOG[pos]) / (pn + k0)


def shrunk_rate(pn: int, total: float, mu: float, k0: float = 5.0) -> float:
    return (total + k0 * mu) / (pn + k0)


def poisson_sf(mu: float, j: int) -> float:
    """P(N >= j) for N ~ Poisson(mu)."""
    if j <= 0:
        return 1.0
    term, cdf = math.exp(-mu), 0.0
    for i in range(j):
        if i > 0:
            term *= mu / i
        cdf += term
    return max(0.0, 1.0 - cdf)


def nb_sf(mu: float, theta: float, j: int) -> float:
    """P(N >= j) for negative binomial with mean mu, size theta (theta -> inf = Poisson)."""
    if j <= 0:
        return 1.0
    if theta is None or theta > 1e6:
        return poisson_sf(mu, j)
    p = theta / (theta + mu)
    term = p ** theta  # P(0)
    cdf = term
    for i in range(1, j):
        term *= (i - 1 + theta) / i * (1 - p)
        cdf += term
    return max(0.0, 1.0 - cdf)


def live_sog_prob(lam: float, pos: str, st: PeriodState, line: int,
                  theta: Optional[float] = None) -> dict:
    """P(final SOG >= line) given state after period k. Returns prob and flags."""
    b0, b1, b2 = M0_BETA[st.k]
    dd = 1.0 if pos == "D" else 0.0
    mu = max(0.02, b0 + b1 * lam * st.f + b2 * dd * st.f)
    need = line - st.x
    if need <= 0:
        return {"p": 1.0, "mu": mu, "flags": ["ALREADY_WON"]}
    p = nb_sf(mu, theta, need) if theta else poisson_sf(mu, need)
    flags = ["POISSON_TAIL"] if not theta else []
    if st.silent and st.x == 0:
        p *= SILENT_MULT[st.k]
        flags.append("SILENT")
    return {"p": p, "mu": mu, "flags": flags}


def live_points_no(rate: float, st: PeriodState) -> dict:
    """P(no point rest of game) for a player with 0 points so far."""
    if st.pts > 0:
        return {"p": 0.0, "flags": ["ALREADY_LOST"]}
    r_eff = max(rate, CLOCK_RATE_FLOOR)
    flags = ["CLOCK_FLOOR"] if rate < CLOCK_RATE_FLOOR else []
    return {"p": math.exp(-r_eff * st.f), "flags": flags}


def live_goal_no(goal_rate: float, st: PeriodState) -> dict:
    if st.g > 0:
        return {"p": 0.0, "flags": ["ALREADY_LOST"]}
    return {"p": math.exp(-goal_rate * st.f), "flags": []}


def staleness_checks(now_ts: float, tape: dict, quote: dict, book: Optional[dict] = None,
                     lineup: Optional[dict] = None, live: bool = True,
                     last_news_ts: Optional[float] = None) -> dict:
    """Return {'ok': bool, 'checks': {...}, 'reasons': [...]} per report section 5."""
    checks, reasons = {}, []

    def chk(name, ok, val):
        checks[name] = {"ok": bool(ok), "value": val}
        if not ok:
            reasons.append(name)

    if live:
        age = now_ts - float(tape.get("ts", 0))
        chk("STALE_STATE", age <= MAX_TAPE_AGE_S, age)
        lpa = tape.get("last_play_age_s")
        in_int = bool(tape.get("intermission"))
        chk("STALE_PLAY", in_int or (lpa is not None and lpa <= MAX_PLAY_AGE_S), lpa)
        chk("SCORE_MISMATCH", not tape.get("score_mismatch_sb_vs_pbp", False),
            tape.get("score_mismatch_sb_vs_pbp"))
    qage = now_ts - float(quote.get("ts", 0))
    chk("STALE_QUOTE", qage <= (MAX_QUOTE_AGE_LIVE_S if live else MAX_QUOTE_AGE_PRE_S), qage)
    bid, ask = quote.get("bid"), quote.get("ask")
    width = (ask - bid) if (bid is not None and ask is not None) else None
    chk("WIDE_QUOTE", width is not None and width <= MAX_WIDTH + 1e-9, width)
    if book is not None:
        bage = now_ts - float(book.get("book_last_update_ts", 0))
        chk("STALE_BOOK", bage <= MAX_BOOK_AGE_S, bage)
    if lineup is not None:
        chk("GOALIES_UNCONFIRMED", lineup.get("home_goalie") == "CONFIRMED"
            and lineup.get("away_goalie") == "CONFIRMED", lineup)
    if last_news_ts is not None:
        settle = now_ts - last_news_ts
        refreshed = float(quote.get("ts", 0)) > last_news_ts
        chk("NEWS_UNSETTLED", settle >= MIN_NEWS_SETTLE_S or refreshed, settle)
    return {"ok": not reasons, "checks": checks, "reasons": reasons}


def gate(leg: dict, p_model: float, checks: dict) -> dict:
    """PASS/HOLD/VETO/NO_RATE. Never rates above the calibrated mid (min(model, mid))."""
    if not checks["ok"]:
        return {"verdict": "NO_RATE", "p_used": None}
    mid = leg.get("mid")
    p_used = p_model if mid is None else min(p_model, mid)
    floor = leg.get("floor", 0.85)
    if p_used < floor:
        return {"verdict": "VETO", "p_used": p_used}
    if mid is None:
        return {"verdict": "HOLD", "p_used": p_used}  # no venue price: shadow only
    return {"verdict": "PASS", "p_used": p_used}


@dataclass
class ShadowRow:
    ts_utc: str
    event_id: str
    ticker: str
    player_id: str
    player: str
    pos: str
    leg_kind: str
    state_k: int
    sec_remaining: Optional[int]
    x_k: int
    a_k: int
    bl_k: int
    ms_k: int
    pts_k: int
    silent_k: bool
    lam: Optional[float]
    r: Optional[float]
    blk_share_pre: Optional[float]
    sil_rate_pre: Optional[float]
    p_model: Optional[float]
    p_used: Optional[float]
    mid: Optional[float]
    ask: Optional[float]
    width: Optional[float]
    checks: dict = field(default_factory=dict)
    flags: list = field(default_factory=list)
    verdict: str = "NO_RATE"
    nhl_game_id: Optional[str] = None
    version: str = VERSION
    outcome: Optional[int] = None  # grader fills after settlement only


def evaluate_leg(now_ts: float, ts_utc: str, leg: dict, plays: list, asof: dict,
                 tape: dict, quote: dict, book=None, lineup=None, last_news_ts=None,
                 theta=None) -> dict:
    """One shadow evaluation. `leg` keys: kind, ticker, event_id, player_id, player,
    pos, line (SOG), floor, mid. `asof` keys: lam, r, gl, blk_share_pre, sil_rate_pre."""
    k = int(tape.get("period_completed", 0))
    if k not in (1, 2):
        k = 1 if k < 1 else 2
    st = period_state(plays, leg["player_id"], k)
    chk = staleness_checks(now_ts, tape, quote, book, lineup, live=True, last_news_ts=last_news_ts)
    kind = leg["kind"]
    if kind == "SOG_FLOOR":
        res = live_sog_prob(asof["lam"], leg["pos"], st, int(leg["line"]), theta)
    elif kind == "POINTS_NO":
        res = live_points_no(asof["r"], st)
    elif kind == "GOAL_NO":
        res = live_goal_no(asof["gl"], st)
    else:  # TOTAL_NO / SPREAD: shot state is a logged null control; use the mid
        res = {"p": leg.get("mid") or 0.0, "flags": ["SHOT_STATE_NULL"]}
    g = gate(leg, res["p"], chk)
    bid, ask = quote.get("bid"), quote.get("ask")
    row = ShadowRow(
        ts_utc=ts_utc, event_id=str(leg["event_id"]), ticker=leg["ticker"],
        player_id=str(leg.get("player_id")), player=leg.get("player", ""), pos=leg.get("pos", ""),
        leg_kind=kind, state_k=k, sec_remaining=tape.get("sec_remaining"),
        x_k=st.x, a_k=st.a, bl_k=st.bl, ms_k=st.ms, pts_k=st.pts, silent_k=st.silent,
        lam=asof.get("lam"), r=asof.get("r"), blk_share_pre=asof.get("blk_share_pre"),
        sil_rate_pre=asof.get("sil_rate_pre"), p_model=res["p"], p_used=g["p_used"],
        mid=leg.get("mid"), ask=ask,
        width=(ask - bid) if (ask is not None and bid is not None) else None,
        checks=chk["checks"], flags=res["flags"] + chk["reasons"], verdict=g["verdict"],
        nhl_game_id=leg.get("nhl_game_id"),
    )
    return asdict(row)


if __name__ == "__main__":
    # Smoke example (synthetic). Expected: silent after P2 -> SILENT flag, p scaled by 0.80.
    plays = [
        {"type": {"text": "Blocked"}, "period": {"number": 1},
         "participants": [{"type": "shooter", "athlete": {"id": "1"}}]},
        {"type": {"text": "Shot"}, "period": {"number": 2},
         "participants": [{"type": "shooter", "athlete": {"id": "2"}}]},
    ]
    st1 = period_state(plays, "1", 2)
    assert (st1.x, st1.a, st1.bl) == (0, 1, 1) and not st1.silent
    st3 = period_state(plays, "3", 2)
    assert st3.silent
    r = live_sog_prob(1.6, "F", st3, 1)
    assert "SILENT" in r["flags"]
    assert abs(live_points_no(0.1, st3)["p"] - math.exp(-0.30 / 3)) < 1e-12
    print("ok")
