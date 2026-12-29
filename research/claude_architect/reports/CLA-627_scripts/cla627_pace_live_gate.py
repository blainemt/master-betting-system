#!/usr/bin/env python3
"""CLA-627 pace / live / sharp-market gate prototype (research only).

NOT EXECUTED: python3 was refused in the runner that wrote this file.
Spec: ../cla-627_live_and_sharp_market_integration_possession_length_and_tran.md (section 7).

What it does
  * computes the pace third and live-pace features for a candidate leg;
  * applies gates G0-G5 (re-quote / hold / block / price-source rules);
  * attaches $0 shadow flags S1-S3;
  * emits one JSON line in schema cla627.pace_live.leg.v1.

It never changes a probability: p_used is always the (re-quoted) Kalshi mid.
It places no orders, sends no RFQs, reads no SQLite database and needs no credentials.
Input and output are plain JSON lines (stdin -> stdout).
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

SCHEMA = "cla627.pace_live.leg.v1"

# Thresholds (report section 7.2).
POOL_MAX_AGE_MIN = 15        # G0
QUOTE_MAX_AGE_MIN = 120      # G1
KAL_MOVE_MIN = 0.02          # G3, Kalshi mid move since T-6h
BOOK_MOVE_MIN = 1.5          # G3, Odds API 5M / DK points move since pool snapshot
STATE_MAX_AGE_S = 90         # G4
LAST_PLAY_MAX_AGE_S = 120    # G4
OWN_MODEL_NO_OVER_HAIRCUT = 0.03  # G5, only if an own halftime model is consulted
H1_SURPRISE_MIN = 5.0        # S3, possessions
SLOW85_LO, SLOW85_HI = 0.85, 0.90  # S1 band
NCAAB_FASTFLAT_MID = 0.85    # S2
NCAAB_FASTFLAT_MOVE = 2.0    # S2


@dataclass
class PaceCuts:
    """Game-level 1/3 and 2/3 quantiles of apl_g (seconds), trailing 21 days."""
    fast: float
    slow: float

    def third(self, apl_g: Optional[float]) -> Optional[str]:
        if apl_g is None:
            return None
        if apl_g >= self.slow:
            return "slow"
        if apl_g < self.fast:
            return "fast"
        return "mid"


def quantile(sorted_vals: list[float], q: float) -> float:
    """Same index rule as the jq passes: element at floor(n*q)."""
    return sorted_vals[int(len(sorted_vals) * q)]


def cuts_from_games(game_apl: dict[str, float]) -> PaceCuts:
    """One value per game, so a game with many legs is not over-weighted."""
    vals = sorted(game_apl.values())
    return PaceCuts(fast=quantile(vals, 1 / 3), slow=quantile(vals, 2 / 3))


def apl_exp(apl_o_s: float, apl_d_o: float, league_apl: float) -> float:
    return apl_o_s + apl_d_o - league_apl


def apl_g(apl_o_s: float, apl_d_s: float, apl_o_o: float, apl_d_o: float, league_apl: float) -> float:
    """CLA-163 definition: mean of the two sides' expected possession length."""
    return (apl_exp(apl_o_s, apl_d_o, league_apl) + apl_exp(apl_o_o, apl_d_s, league_apl)) / 2


def live_p48(poss_est_total: float, elapsed_s: float, sport: str) -> Optional[float]:
    """Per-team possessions per 48 (NBA) or per 40 (NCAAB) so far."""
    if elapsed_s <= 0 or poss_est_total <= 0:
        return None
    reg = 2880.0 if sport == "nba" else 2400.0
    return poss_est_total / 2.0 * reg / elapsed_s


def live_ppp(points_total: float, poss_est_total: float) -> Optional[float]:
    return points_total / poss_est_total if poss_est_total > 0 else None


def h1_surprise(h1_poss: float, close_total: float, alpha: float, beta: float) -> float:
    """First-half combined possessions minus a fit on the close (alpha, beta from the trailing 30 days)."""
    return h1_poss - (alpha + beta * close_total)


@dataclass
class Gate:
    id: str
    action: str
    prio: int = 2

    def as_dict(self) -> dict:
        return {"id": self.id, "action": self.action, "prio": self.prio}


@dataclass
class Result:
    gates: list[Gate] = field(default_factory=list)
    shadow: list[str] = field(default_factory=list)
    p_source: str = "last_mid"


def evaluate(leg: dict, cuts: Optional[PaceCuts], now: datetime) -> dict:
    """Apply G0-G5 and S1-S3 to one leg dict (fields as in the report's schema table)."""
    res = Result()
    sport = leg.get("sport")
    mid = leg.get("mid")
    pace_third = cuts.third(leg.get("apl_g")) if (cuts and sport == "nba") else leg.get("pace_third")

    # G0 freshness
    if (leg.get("pool_age_min") or 0) > POOL_MAX_AGE_MIN or leg.get("quote_age_min") is None:
        res.gates.append(Gate("G0", "REBUILD", 1))
    qa = leg.get("quote_age_min")
    # G1 stale quote, priority 1 in slow games
    if qa is not None and qa > QUOTE_MAX_AGE_MIN:
        res.gates.append(Gate("G1", "REQUOTE", 1 if pace_third == "slow" else 2))
    # G2 news after quote
    if (leg.get("out_after_q") or 0) >= 1 or leg.get("news_newer_than_quote"):
        res.gates.append(Gate("G2", "REQUOTE"))
        if leg.get("book_moved") and not leg.get("kalshi_moved"):
            res.gates.append(Gate("G2", "HOLD_10M"))
    # G3 steam drift
    km, bm = leg.get("kal_move"), leg.get("book_move")
    if (km is not None and abs(km) >= KAL_MOVE_MIN) or (bm is not None and abs(bm) >= BOOK_MOVE_MIN):
        res.gates.append(Gate("G3", "REQUOTE"))
    # G4 / G5 live
    if leg.get("live"):
        if ((leg.get("state_age_s") or 0) > STATE_MAX_AGE_S
                or (leg.get("last_play_age_s") or 0) > LAST_PLAY_MAX_AGE_S
                or leg.get("score_mismatch")
                or (leg.get("live_ppp") is not None and not (0.85 <= leg["live_ppp"] <= 1.35))):
            res.gates.append(Gate("G4", "BLOCK", 1))
        if leg.get("is_tail_total") and leg.get("side") == "no" and leg.get("over_market"):
            res.p_source = "live_mid"
    if any(g.action == "REQUOTE" for g in res.gates) and leg.get("mid_requoted") is not None:
        if res.p_source != "live_mid":
            res.p_source = "requoted_mid"
        mid_used = leg["mid_requoted"]
    else:
        mid_used = mid

    # Shadow flags ($0, logging only)
    if (sport == "nba" and leg.get("side") == "yes" and mid_used is not None
            and SLOW85_LO <= mid_used < SLOW85_HI and pace_third == "slow"
            and not any(g.action in ("BLOCK", "HOLD_10M", "REBUILD") for g in res.gates)):
        res.shadow.append("SLOW85")
    if (sport == "ncaab" and leg.get("market") == "total" and leg.get("side") == "no"
            and mid_used is not None and mid_used >= NCAAB_FASTFLAT_MID
            and leg.get("pace_third") == "fast" and bm is not None and abs(bm) < NCAAB_FASTFLAT_MOVE):
        res.shadow.append("NCAAB_FASTFLAT_NO")
    if sport == "ncaab" and leg.get("live") and leg.get("h1_u") is not None and abs(leg["h1_u"]) >= H1_SURPRISE_MIN:
        res.shadow.append("H1_PACE_SURPRISE")

    own = leg.get("own_model_p")
    shadow_p = None
    if own is not None and leg.get("is_tail_total") and leg.get("side") == "no" and leg.get("over_market"):
        shadow_p = max(0.0, own - OWN_MODEL_NO_OVER_HAIRCUT)

    return {
        "schema": SCHEMA,
        "eval_ts": now.astimezone(timezone.utc).isoformat(),
        "slate_date": leg.get("slate_date"),
        "sport": sport,
        "ticker": leg.get("ticker"),
        "side": leg.get("side"),
        "game_id": leg.get("game_id"),
        "mid": mid, "ask": leg.get("ask"), "width": leg.get("width"),
        "mid_t6": leg.get("mid_t6"), "kal_move": km,
        "book_move": bm, "book_src": leg.get("book_src"),
        "quote_age_min": qa,
        "out_after_q": leg.get("out_after_q"), "news_ts": leg.get("news_ts"),
        "apl_g": leg.get("apl_g"), "tr_g": leg.get("tr_g"), "pace_third": pace_third,
        "cuts": [cuts.fast, cuts.slow] if cuts else None,
        "live": bool(leg.get("live")),
        "state_age_s": leg.get("state_age_s"), "last_play_age_s": leg.get("last_play_age_s"),
        "live_p48": leg.get("live_p48"), "live_ppp": leg.get("live_ppp"), "h1_u": leg.get("h1_u"),
        "gates": [g.as_dict() for g in res.gates],
        "p_used": mid_used,          # never shifted by any CLA-627 feature
        "p_source": res.p_source,
        "shadow": res.shadow,
        "shadow_p": shadow_p,
        "outcome": None, "settled_ts": None,
        "requote_delta": (leg["mid_requoted"] - mid) if (leg.get("mid_requoted") is not None and mid is not None) else None,
    }


def main() -> int:
    """stdin: first line {"cuts": {"fast": x, "slow": y}} (optional), then one leg per line."""
    now = datetime.now(timezone.utc)
    cuts = None
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        obj = json.loads(line)
        if "cuts" in obj and "ticker" not in obj:
            cuts = PaceCuts(**obj["cuts"])
            continue
        sys.stdout.write(json.dumps(evaluate(obj, cuts, now)) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
