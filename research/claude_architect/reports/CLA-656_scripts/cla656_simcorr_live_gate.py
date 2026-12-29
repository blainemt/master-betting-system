"""CLA-656 prototype: Simulation & Correlation x live/sharp pre-placement gate (SHADOW ONLY).

NOT EXECUTED: python3 needed approval in the CLA-656 runner. The jq stage that produced
shadow_cla656_pool_20261228_0431.jsonl (README.md, program S1) is the reference; a port
must reproduce its summary exactly: 171 legs -> BLOCK 122 (PROT_UNDER_96), HOLD_REQUOTE 49,
flags ALT_SAME_PLAYER_SWITCH_PLAYER 76, ANTI_ALIGNED_WITH_OWN_TEAM_SPREAD_NO 124,
ANTI_ALIGNED_DROP_GAME_LEG_FIRST 8, NHL_TAIL_MARGIN_ONE_EXPOSURE 14 when run with
now == gen_utc + 2 h (all quotes stale).

Research only. Reads a pool JSON and writes JSONL verdicts. No network, no orders, no RFQs,
no SQLite. Never imported by production code.

Design rules (evidence in the CLA-656 report):
  * leg probability = side mid for TIGHT / WIDE_5_7C / WIDE_BID_BACKED quotes, ask when the
    book is one-sided (bid < 0.30). No probability shift for steam, news, quote age, teammate
    drift, date drift or correlation (corr_credit = 0).
  * correlation only changes WHICH legs share a ticket, never p.
  * steam / news / stale quote => HOLD_REQUOTE for the whole game, not a re-price.
  * a gate that could not run is NOT_EVALUATED, never PASS.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable

PROT_FLOOR = 0.96            # *PROT YES needs mid >= 96c (CLA-276/296/471)
ONE_SIDED_BID = 0.30         # bid below this => mid is meaningless, use ask (CLA-471 trap)
REQUOTE_MAX_AGE_MIN = 10.0   # quote age at submit (CLA-642 shadow)
GAME_STEAM_CENTS = 0.03      # any leg in game moved >= 3c in last 60 min => re-quote game
NHL_NO_POINTS_TEAM_CAP = 2   # CLA-642 same-team rho +0.12
NBA_BLOWOUT_MARGIN = 18      # CLA-656 P4/P6: H2 scorers -1.5 (lead) / -1.0 (trail) points
LIVE_STATE_COEF = {"lead18": -1.49, "trail18": -0.98, "closelead": 0.63}  # fold-2 M1, shadow
H2_POINTS_SD = 5.0           # CLA-656 P4 residual SD of H2 points (ppg >= 10)


@dataclass
class Verdict:
    ticker: str
    game_key: str
    sport: str
    kind: str
    side: str
    team: str | None
    player_key: str | None
    quote_class: str
    p_leg: float
    p_source: str
    block: list = field(default_factory=list)
    flag: list = field(default_factory=list)
    hold: list = field(default_factory=list)
    not_evaluated: list = field(default_factory=list)
    verdict: str = "ELIGIBLE"


def quote_class(ask: float, bid: float | None) -> str:
    bid = bid or 0.0
    if bid < ONE_SIDED_BID:
        return "ONE_SIDED"
    w = ask - bid
    if w <= 0.05 + 1e-9:
        return "TIGHT"
    if w <= 0.07 + 1e-9:
        return "WIDE_5_7C"
    return "WIDE_BID_BACKED"


def leg_p(ask: float, bid: float | None) -> tuple[float, str]:
    qc = quote_class(ask, bid)
    if qc == "ONE_SIDED":
        return ask, "ask"
    return (ask + (bid or 0.0)) / 2.0, "mid"


def _seg(ticker: str) -> str:
    parts = ticker.split("-")
    return parts[2] if len(parts) > 2 else ""


def team_of(leg: dict) -> str | None:
    seg = _seg(leg["ticker"])
    if leg.get("kind") == "prot_prop":
        # NBA/NHL tickers carry a 3-letter team prefix; NFL has 2-letter teams -> unknown
        return seg[:3] if leg.get("sport") in ("NBA",) else None
    return re.sub(r"[0-9]", "", seg) or None


def player_key(leg: dict) -> str | None:
    if leg.get("kind") != "prot_prop":
        return None
    return leg["game_key"] + ":" + re.sub(r"[0-9]", "", _seg(leg["ticker"]))


def _age_min(now: datetime, stamp: str | None) -> float | None:
    if not stamp:
        return None
    t = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return (now - t).total_seconds() / 60.0


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def live_floor_state_p(p_live_mid: float, team_margin: int, period: int) -> float:
    """SHADOW: shift a live NBA points YES floor for the halftime script (CLA-656 M1).

    Logged beside the live mid; never used for ranking or placement until promoted.
    """
    if period < 3:
        return p_live_mid
    if team_margin >= NBA_BLOWOUT_MARGIN:
        d = LIVE_STATE_COEF["lead18"]
    elif team_margin <= -NBA_BLOWOUT_MARGIN:
        d = LIVE_STATE_COEF["trail18"]
    elif 0 < team_margin < 10:
        d = LIVE_STATE_COEF["closelead"]
    else:
        return p_live_mid
    p = min(max(p_live_mid, 1e-4), 1 - 1e-4)
    # invert the normal floor: z = Phi^-1(p); shift by d / SD
    lo, hi = -8.0, 8.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if norm_cdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return norm_cdf((lo + hi) / 2.0 + d / H2_POINTS_SD)


def gate(pool: Iterable[dict], now: datetime, quote_stamp: str | None,
         game_moves_60m: dict | None = None, book_stamp: dict | None = None) -> list[Verdict]:
    legs = list(pool)
    for l in legs:
        l["_p"], l["_ps"] = leg_p(l["side_ask"], l.get("side_bid"))
        l["_tm"] = team_of(l)
        l["_pk"] = player_key(l)
    spread_no = {(l["game_key"], l["_tm"]) for l in legs if l.get("kind") == "spread" and l["side"] == "no"}
    primary: dict = {}
    for l in legs:
        if l["_pk"] and (l["_pk"] not in primary or l["_p"] > primary[l["_pk"]]["_p"]):
            primary[l["_pk"]] = l
    nhl_no_games: dict = {}
    for l in legs:
        if l.get("sport") == "NHL" and l.get("kind") in ("team_total", "spread") and l["side"] == "no":
            nhl_no_games[l["game_key"]] = nhl_no_games.get(l["game_key"], 0) + 1
    age = _age_min(now, quote_stamp)
    out = []
    for l in legs:
        v = Verdict(l["ticker"], l["game_key"], l.get("sport", ""), l.get("kind", ""), l["side"],
                    l["_tm"], l["_pk"], quote_class(l["side_ask"], l.get("side_bid")),
                    round(l["_p"], 4), l["_ps"])
        if l.get("kind") == "prot_prop" and l["side"] == "yes" and l["_p"] < PROT_FLOOR:
            v.block.append("PROT_UNDER_96")
        if l.get("sport") == "NCAAB":
            v.block.append("NCAAB_OFF_TICKET")
        if l.get("kind", "").endswith("prop") and l["side"] == "yes" and not l.get("protected"):
            v.block.append("YES_PROP_NOT_PROT")
        if l.get("phase") == "live":
            v.block.append("LIVE_NEEDS_STATE_P")
        if re.search(r"out|doubtful|questionable|day-to-day", str(l.get("injury_status") or ""), re.I):
            v.block.append("OWN_INJURY_TAG_HOLD")
        if l["_pk"] and primary[l["_pk"]] is not l:
            v.flag.append("ALT_SAME_PLAYER_SWITCH_PLAYER")
        if l.get("kind") == "prot_prop" and (l["game_key"], l["_tm"]) in spread_no:
            v.flag.append("ANTI_ALIGNED_WITH_OWN_TEAM_SPREAD_NO")
        if l.get("kind") == "spread" and l["side"] == "no" and any(
                x.get("kind") == "prot_prop" and x["game_key"] == l["game_key"] and x["_tm"] == l["_tm"] for x in legs):
            v.flag.append("ANTI_ALIGNED_DROP_GAME_LEG_FIRST")
        if l.get("sport") == "NHL" and l["side"] == "no" and nhl_no_games.get(l["game_key"], 0) > 1:
            v.flag.append("NHL_TAIL_MARGIN_ONE_EXPOSURE")
        if age is None or age > REQUOTE_MAX_AGE_MIN:
            v.hold.append("REQUOTE_STALE_QUOTE_GT10MIN")
        if game_moves_60m is None:
            v.not_evaluated.append("GAME_STEAM_SYNC")
        elif game_moves_60m.get(l["game_key"], 0.0) >= GAME_STEAM_CENTS:
            v.hold.append("REQUOTE_GAME_STEAM_SYNC")
        if book_stamp is None or book_stamp.get(l["game_key"]) is None:
            v.hold.append("STEAM_GATE_NOT_EVALUATED_NO_BOOK_STAMP")
        if v.block:
            v.verdict = "BLOCK"
        elif "ALT_SAME_PLAYER_SWITCH_PLAYER" in v.flag:
            v.verdict = "ALT_ONLY"
        elif v.hold:
            v.verdict = "HOLD_REQUOTE"
        out.append(v)
    return out


def ticket_lint(tickets: list[list[dict]]) -> list[dict]:
    """Per-ticket correlation lint. p never changes; only membership is checked."""
    res = []
    for i, legs in enumerate(tickets):
        players = [player_key(l) for l in legs if player_key(l)]
        dup_players = len(players) - len(set(players))
        nhl_no_team: dict = {}
        for l in legs:
            if l.get("sport") == "NHL" and l.get("kind", "").endswith("prop") and l["side"] == "no":
                k = (l["game_key"], _seg(l["ticker"])[:3])
                nhl_no_team[k] = nhl_no_team.get(k, 0) + 1
        anti = 0
        for a in legs:
            for b in legs:
                if a is b:
                    continue
                if a.get("kind") == "prot_prop" and b.get("kind") == "spread" and b["side"] == "no" \
                        and a["game_key"] == b["game_key"] and team_of(a) == team_of(b):
                    anti += 1
        p_joint = 1.0
        for l in legs:
            p_joint *= leg_p(l["side_ask"], l.get("side_bid"))[0]
        res.append({"ticket": i, "legs": len(legs), "p_joint_indep": round(p_joint, 6),
                    "corr_credit": 0, "dup_players": dup_players,
                    "nhl_no_team_over_cap": sum(1 for v in nhl_no_team.values() if v > NHL_NO_POINTS_TEAM_CAP),
                    "anti_aligned_pairs": anti})
    return res


def dabble16_miss_pmf(p: float, vr: float) -> list[float]:
    """Beta-binomial miss-count pmf for 16 legs at common hit p with variance ratio vr."""
    n, q = 16, 1 - p
    if vr <= 1.0001:
        return [math.comb(n, k) * q ** k * p ** (n - k) for k in range(n + 1)]
    rho = (vr - 1) / (n - 1)
    s = (1 - rho) / rho
    a, b = q * s, p * s

    def lbeta(x, y):
        return math.lgamma(x) + math.lgamma(y) - math.lgamma(x + y)

    return [math.exp(math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
                     + lbeta(k + a, n - k + b) - lbeta(a, b)) for k in range(n + 1)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--now", required=True, help="ISO UTC time the gate is evaluated")
    ap.add_argument("--quote-stamp", default=None, help="ISO UTC time the pool quotes were fetched")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with open(a.pool) as f:
        raw = json.load(f)
    legs = raw["legs"] if isinstance(raw, dict) else raw
    now = datetime.fromisoformat(a.now.replace("Z", "+00:00")).astimezone(timezone.utc)
    verdicts = gate(legs, now, a.quote_stamp)
    with open(a.out, "w") as f:
        for v in verdicts:
            f.write(json.dumps({"brief": "CLA-656", "gen_utc": a.now, **v.__dict__}) + "\n")


if __name__ == "__main__":
    main()
