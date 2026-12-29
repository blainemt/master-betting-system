#!/usr/bin/env python3
"""CLA-600 shadow gate: yards before contact (NFL-10) x sharp steam x injury news x live state.

RESEARCH PROTOTYPE. NEVER EXECUTED: the Claude Architect parallel runner refuses
`python3 script.py`, so every number in the report came from the inline jq programs
in README.md. Run the self-checks at the bottom (`python3 ybc_live_gate.py --selftest`)
before trusting anything here.

Hard rules baked in:
- Output is shadow only: promoted=False, stake_usd=0.00, p_leg = Kalshi mid (never shifted).
- Tags can HOLD, force a re-quote, or mark VETO_SHADOW / SWITCH_PLAYER. Nothing boosts.
- `*PROT` is required on every YES player prop; Protected Picks stays on for every ticket.
- Player NO ceilings are never proposed (standing order); they are graded for audit only.
- A capped safer rung means switch player, never a tighter rung on the same player.
- NCAAB is out of scope here (NFL topic); no soccer, tennis, UFC.
- No SQLite. Inputs are JSON/JSONL snapshots only.
"""
from __future__ import annotations

import bisect
import json
import math
import sys
from dataclasses import dataclass, field
from typing import Optional

SCHEMA = "cla600.nfl10_live.v1"

# ---- frozen constants (from CLA-321 / CLA-415 / this brief) -------------------------
NX_CUT_LOW = 3.31          # yards per non-explosive carry, lower tercile cut (CLA-321)
NX_CUT_HIGH = 3.83
NX_MIN_CARRIES = 30        # window must hold >= 30 carries, else "thin"
STUFF_VETO = 0.20          # CLA-226 stuff-rate buckets (2026 play-level only)
STUFF_CLEAN = 0.15
ITT_LOW = 19.0
ITT_HIGH = 26.0
TOTAL_DROP_ALARM = -1.5    # sharp consensus game total, close-or-now minus Tuesday open
ITT_DROP_ALARM = -1.5
ITT_DROP_QB_PRESUMED = -2.5
VAC_CARRIES = 10.0         # absent teammate averaged >= 10 carries over his last 4
BREAKOUT_RUNG = 100        # BRK_LOW_EFF applies to YES rushing 100+ only
HT_YES_MIN = 0.95          # in-play YES rushing allowed only at halftime rating >= 0.95
PROT_YES_MIN_ASK = 0.96    # standing CLA-276/296 rule for *PROT YES
MIN_YES_ASK = 0.85

# staleness thresholds (minutes unless noted)
ODDS_AGE_LATE = 20         # T-3h onward
ODDS_AGE_EARLY = 75
PIN_LAST_UPDATE_MAX = 30
INJ_AGE_LATE = 30          # inside T-2h
INJ_AGE_EARLY = 180
NEWS_PENDING_MIN = 20      # CLA-114: Kalshi reprices 10-20 min after the ESPN stamp
QUOTE_AGE_S = 60
QUOTE_WIDTH_C = 5
LIVE_PLAY_AGE_S = 90

# halftime ratio quantiles, fit on 2026 weeks 7-11 (a6/a8 in README); r = (H2 yds + 5) / (mu/2 + 5)
HT_Q_LEVELS = [0.05, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 0.95]
HT_Q = {
    "C": [0.242, 0.293, 0.363, 0.530, 0.636, 0.904, 1.260, 1.448, 1.576, 1.778, 2.111],
    "L": [0.289, 0.344, 0.457, 0.687, 0.866, 1.032, 1.212, 1.647, 1.788, 2.149, 2.950],
    "T": [0.177, 0.202, 0.383, 0.419, 0.593, 0.883, 1.004, 1.304, 1.468, 1.999, 2.291],
}
ACTION_ORDER = ["NONE", "TAG", "REQUOTE", "HOLD", "SWITCH_PLAYER", "VETO_SHADOW"]


def worse(a: str, b: str) -> str:
    return a if ACTION_ORDER.index(a) >= ACTION_ORDER.index(b) else b


# ---- features ----------------------------------------------------------------------
def nx_window(games: list[dict]) -> Optional[float]:
    """Yards per non-explosive carry over the back's last <=8 games this season (strictly before t).

    Each game: {car, ry, r10, r20} where r10 counts 10+ runs (including 20+), r20 counts 20+ runs.
    nx = (ry - 10*(r10 - r20) - 20*r20) / max(car - r10, 1); None when the window has < 30 carries.
    """
    w = games[-8:]
    car = sum(g["car"] for g in w)
    if car < NX_MIN_CARRIES:
        return None
    ry = sum(g["ry"] for g in w)
    r10 = sum(g["r10"] for g in w)
    r20 = sum(g["r20"] for g in w)
    return (ry - 10 * (r10 - r20) - 20 * r20) / max(car - r10, 1)


def eff_bucket(nx: Optional[float]) -> str:
    if nx is None:
        return "thin"
    if nx < NX_CUT_LOW:
        return "low"
    return "mid" if nx < NX_CUT_HIGH else "high"


def itt(total: float, spread_team: float) -> float:
    """Implied team total. spread_team is the team's handicap in Odds API sign
    (negative = team favoured), so ITT = total/2 - spread_team/2."""
    return total / 2.0 - spread_team / 2.0


def rung_median(ks: list[int], p: list[float]) -> float:
    """Pregame median rushing yards from the rung ladder (linear between crossing rungs)."""
    if p[0] < 0.5:
        return ks[0] * p[0] / 0.5
    if p[-1] >= 0.5:
        return float(ks[-1])
    for i in range(len(ks) - 1):
        if p[i] >= 0.5 > p[i + 1]:
            return ks[i] + (ks[i + 1] - ks[i]) * (p[i] - 0.5) / (p[i] - p[i + 1])
    return 60.0


def ht_state(lead_h1: int) -> str:
    if lead_h1 >= 7:
        return "L"
    if lead_h1 <= -7:
        return "T"
    return "C"


def ht_prob(rung: int, yds_h1: int, mu: float, lead_h1: int) -> float:
    """P(final rushing yards >= rung | halftime). Interpolates the empirical ratio CDF."""
    need = rung - yds_h1
    if need <= 0:
        return 1.0
    q = HT_Q[ht_state(lead_h1)]
    r_need = (need + 5.0) / (mu / 2.0 + 5.0)
    # CDF at r_need by linear interpolation over the quantile table, clamped to [0.02, 0.98]
    if r_need <= q[0]:
        cdf = HT_Q_LEVELS[0] * r_need / q[0]
    elif r_need >= q[-1]:
        cdf = 0.98
    else:
        j = bisect.bisect_right(q, r_need) - 1
        lo, hi = q[j], q[j + 1]
        cdf = HT_Q_LEVELS[j] + (HT_Q_LEVELS[j + 1] - HT_Q_LEVELS[j]) * (r_need - lo) / max(hi - lo, 1e-9)
    return min(0.98, max(0.02, 1.0 - cdf))


# ---- staleness ---------------------------------------------------------------------
def staleness(ctx: dict, quote: dict, mins_to_kick: float) -> list[str]:
    fails = []
    late = mins_to_kick <= 180
    if ctx.get("odds_age_min") is None or ctx["odds_age_min"] > (ODDS_AGE_LATE if late else ODDS_AGE_EARLY):
        fails.append("S_ODDS_AGE")
    if ctx.get("pin_last_update_age_min") is not None and ctx["pin_last_update_age_min"] > PIN_LAST_UPDATE_MAX:
        fails.append("S_PIN_STALE")
    if ctx.get("n_books", 0) < 2:
        fails.append("S_BOOKS")
    inj_cap = INJ_AGE_LATE if mins_to_kick <= 120 else INJ_AGE_EARLY
    if ctx.get("inj_age_min") is None or ctx["inj_age_min"] > inj_cap:
        fails.append("S_INJ_AGE")
    if quote.get("age_s") is None or quote["age_s"] > QUOTE_AGE_S:
        fails.append("S_QUOTE_AGE")
    if quote.get("width_c") is None or quote["width_c"] > QUOTE_WIDTH_C:
        fails.append("S_QUOTE_WIDTH")
    if ctx.get("model_snapshot_utc_before_news"):
        fails.append("S_NEWS_HORIZON")
    if ctx.get("in_play"):
        lv = ctx.get("live", {})
        if lv.get("last_play_age_s") is None or lv["last_play_age_s"] > LIVE_PLAY_AGE_S or lv.get("score_mismatch"):
            fails.append("S_LIVE_STATE")
    return fails


# ---- leg scoring -------------------------------------------------------------------
@dataclass
class Leg:
    ticker: str
    side: str            # "yes" | "no"
    rung: int
    series: str          # KXNFLRSHYDS or KXNFLRSHYDSPROT
    player_id: str
    player_name: str
    team: str
    game_id: str
    bid: float
    ask: float
    quote_age_s: float
    model_p: Optional[float] = None
    tags: list = field(default_factory=list)


def score_leg(leg: Leg, ctx: dict, mins_to_kick: float, now_utc: str) -> dict:
    tags: list[str] = []
    action = "NONE"
    mid = (leg.bid + leg.ask) / 2.0
    quote = {"age_s": leg.quote_age_s, "width_c": round((leg.ask - leg.bid) * 100)}
    fails = staleness(ctx, quote, mins_to_kick)
    eff = eff_bucket(ctx.get("nx8"))
    yes = leg.side == "yes"

    # standing-order lints (these are hard rules already; flagged here so the audit sees them)
    if yes and not leg.series.endswith("PROT"):
        tags.append("LINT_YES_NOT_PROT"); action = worse(action, "VETO_SHADOW")
    if yes and leg.series.endswith("PROT") and leg.ask < PROT_YES_MIN_ASK:
        tags.append("LINT_PROT_UNDER_96C"); action = worse(action, "VETO_SHADOW")
    if yes and leg.ask < MIN_YES_ASK:
        tags.append("LINT_YES_UNDER_85C"); action = worse(action, "VETO_SHADOW")
    if not yes:
        tags.append("LINT_PLAYER_NO_CEILING"); action = worse(action, "VETO_SHADOW")

    # steam channel (team level; 5M feed)
    if ctx.get("total_move") is not None and ctx["total_move"] <= TOTAL_DROP_ALARM:
        tags.append("TOTAL_DN15"); action = worse(action, "HOLD" if not ctx.get("cause_known") else "REQUOTE")
    if ctx.get("itt_move") is not None and ctx["itt_move"] <= ITT_DROP_ALARM:
        tags.append("ITT_DN15"); action = worse(action, "REQUOTE")
    if ctx.get("itt_move") is not None and ctx["itt_move"] <= ITT_DROP_QB_PRESUMED and not ctx.get("qb_confirmed"):
        tags.append("QB_ALARM"); action = worse(action, "HOLD")
    if ctx.get("prop_steam_pp") is not None and ctx["prop_steam_pp"] <= -2.0:
        tags.append("PROP_STEAM_AGAINST"); action = worse(action, "REQUOTE")
        if ctx.get("kalshi_moved_pp", 0.0) < 0.5 * abs(ctx["prop_steam_pp"]):
            tags.append("KALSHI_STALE"); action = worse(action, "SWITCH_PLAYER")

    # news channel
    if ctx.get("own_status_change_after_rating"):
        tags.append("OWN_STATUS"); action = worse(action, "VETO_SHADOW")
    if ctx.get("qbchg_live") == 1:
        tags.append("QB_CHANGE"); action = worse(action, "HOLD" if not ctx.get("qb_confirmed") else "REQUOTE")
    if ctx.get("vac_carries") is not None and ctx["vac_carries"] >= VAC_CARRIES:
        tags.append("VAC_RB")
        if ctx.get("news_age_min") is not None and ctx["news_age_min"] < NEWS_PENDING_MIN and ctx.get("kalshi_moved_pp", 0.0) == 0.0:
            tags.append("NEWS_PENDING"); action = worse(action, "HOLD")
        else:
            action = worse(action, "REQUOTE")

    # YBC proxy channel (pregame, slow)
    itt_close = ctx.get("itt_now")
    if eff == "low":
        tags.append("NX_LOW")
        if ctx.get("team_spread_fav", 0) <= -3.5 and yes and leg.rung < BREAKOUT_RUNG:
            tags.append("NX_LOW_DOG_FLOOR"); action = worse(action, "TAG")   # tiebreaker only (CLA-321)
    if yes and leg.rung >= BREAKOUT_RUNG and eff == "low":
        tags.append("BRK_LOW_EFF"); action = worse(action, "SWITCH_PLAYER")
        if itt_close is not None and itt_close <= ITT_LOW:
            tags.append("BRK_LOW_EFF_LOW_ITT")
    if ctx.get("stuff_rate") is not None:
        if ctx["stuff_rate"] >= STUFF_VETO:
            tags.append("STUFF_HIGH")
        elif ctx["stuff_rate"] < STUFF_CLEAN:
            tags.append("STUFF_CLEAN")

    # live state
    ht_p = None
    if ctx.get("in_play"):
        lv = ctx["live"]
        if lv.get("period", 0) >= 3:
            ht_p = ht_prob(leg.rung, lv["yds_h1"], ctx["mu_pre"], lv["lead_h1"])
            if yes and ht_p < HT_YES_MIN:
                tags.append("LIVE_YES_UNDER_95"); action = worse(action, "VETO_SHADOW")
        else:
            tags.append("LIVE_BEFORE_HALF"); action = worse(action, "VETO_SHADOW")

    if fails:
        tags.append("STALE")
        action = worse(action, "HOLD")

    return {
        "schema_version": SCHEMA,
        "ts_decision_utc": now_utc,
        "game_id": leg.game_id,
        "ticker": leg.ticker,
        "side": leg.side,
        "rung": leg.rung,
        "series": leg.series,
        "team": leg.team,
        "player_id": leg.player_id,
        "player_name": leg.player_name,
        "mins_to_kick": mins_to_kick,
        "features": {
            "nx8": ctx.get("nx8"), "eff": eff, "stuff_rate": ctx.get("stuff_rate"),
            "itt_open": ctx.get("itt_open"), "itt_now": itt_close, "itt_move": ctx.get("itt_move"),
            "total_open": ctx.get("total_open"), "total_now": ctx.get("total_now"), "total_move": ctx.get("total_move"),
            "prop_steam_pp": ctx.get("prop_steam_pp"), "qbchg_live": ctx.get("qbchg_live"),
            "vac_carries": ctx.get("vac_carries"), "mu_pre": ctx.get("mu_pre"), "ht_p": ht_p,
        },
        "staleness_fails": fails,
        "kalshi_bid": leg.bid, "kalshi_ask": leg.ask, "kalshi_mid": mid,
        "p_leg": mid,                     # the mid is the leg probability; tags never shift it
        "model_p": leg.model_p,
        "tags": tags,
        "action": action,
        "would_switch_to": None,          # filled by the selector: a different player, never a tighter rung
        "promoted": False,
        "stake_usd": 0.00,
        "outcome": None, "graded_utc": None,
    }


def ticket_lint(rows: list[dict]) -> dict:
    yes = [r for r in rows if r["side"] == "yes"]
    return {
        "schema_version": "cla600.nfl10_live_ticket.v1",
        "n_legs": len(rows),
        "prot_enabled_required": True,
        "all_yes_props_prot": all(r["series"].endswith("PROT") for r in yes),
        "n_player_no": sum(1 for r in rows if r["side"] == "no"),
        "n_hold": sum(1 for r in rows if r["action"] == "HOLD"),
        "n_total_dn15": sum(1 for r in rows if "TOTAL_DN15" in r["tags"]),
        "n_brk_low_eff": sum(1 for r in rows if "BRK_LOW_EFF" in r["tags"]),
        "one_leg_per_player": len({r["player_id"] for r in rows}) == len(rows),
        "est_hit_prob_mid_product": math.prod(r["kalshi_mid"] for r in rows) if rows else None,
        "audit": "FAIL" if any(r["action"] in ("HOLD", "VETO_SHADOW") for r in rows) else "PASS",
        "stake_usd_change": 0.00,
    }


# ---- self-checks (golden values from README) ----------------------------------------
def _selftest() -> None:
    assert eff_bucket(None) == "thin" and eff_bucket(3.0) == "low" and eff_bucket(3.5) == "mid" and eff_bucket(4.0) == "high"
    g = [{"car": 15, "ry": 70, "r10": 2, "r20": 1}, {"car": 16, "ry": 60, "r10": 1, "r20": 0}]
    nx = nx_window(g)
    assert nx is not None and abs(nx - (130 - 10 * 2 - 20 * 1) / 28) < 1e-9
    assert nx_window(g[:1]) is None
    assert abs(itt(44.0, -6.0) - 25.0) < 1e-9
    assert abs(rung_median([25, 40, 50, 60, 75, 100, 125], [0.9, 0.6, 0.4, 0.3, 0.2, 0.1, 0.05]) - 45.0) < 1e-9
    assert ht_prob(25, 30, 50, 0) == 1.0
    assert ht_prob(60, 10, 50, -10) < ht_prob(60, 10, 50, 10)
    leg = Leg("KXNFLRSHYDSPROT-X-Y-25", "yes", 25, "KXNFLRSHYDSPROT", "p1", "A Back", "NE", "2027_01_NE_X", 0.96, 0.97, 10)
    ctx = {"odds_age_min": 5, "n_books": 4, "inj_age_min": 5, "nx8": 3.0, "total_move": -2.0}
    row = score_leg(leg, ctx, 60, "2027-09-12T16:00:00Z")
    assert row["promoted"] is False and row["stake_usd"] == 0.0 and row["p_leg"] == row["kalshi_mid"]
    assert "TOTAL_DN15" in row["tags"] and row["action"] == "HOLD"
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        for line in sys.stdin:
            obj = json.loads(line)
            print(json.dumps(score_leg(Leg(**obj["leg"]), obj["ctx"], obj["mins_to_kick"], obj["now_utc"])))
