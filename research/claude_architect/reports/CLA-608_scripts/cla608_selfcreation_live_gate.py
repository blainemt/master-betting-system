"""CLA-608 shadow gate: self-created shot creation (catalog NBA-07) x live news, steam, in-game state.

RESEARCH / SHADOW ONLY. Never places orders, never sends RFQs, never opens SQLite.
NOT EXECUTED: python3 is refused in the Claude Architect parallel runner. The logic is a
port of the inline jq passes in ../cla-608_*.md (passes A-E, W). Treat as a spec until a
human runs tests against the jq outputs in this folder.

Inputs (all dicts):
  leg   : {ticker, side ('yes'|'no'), rung k, player_id, team, game_id, tip_utc,
           quote: {ask, bid, t_utc}, quote_t6h_mid or None, is_prot (bool)}
  hist  : as-of player history strictly before the slate date (PT):
           {sc36, m20, lsd, min20, n_games}
  news  : list of {player_id, team, status ('Out'...), stamped_utc, b10_minutes, sca_per_game}
  live  : optional halftime state {h1_pts, h1_fouls, margin} (team perspective)
  books : optional {total_open, total_close, team_spread_open, team_spread_close}
Output: one shadow row per leg, schema 'cla608.nba07.live.v1'.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict, field
from typing import Optional

SCHEMA = "cla608.nba07.live.v1"

# Tier cut points fixed on player-games dated before 2026-12-03 (feat145, n=1,190).
SC36_HIGH = 5.2
SC36_LOW = 2.6

STALE_QUOTE_MIN = 360          # last quote older than 6 h before tip -> re-quote
MAX_WIDTH = 0.05               # CLA-125 quote-width trap
NEWS_LAG_MIN = 20              # CLA-114: Kalshi lags ESPN 10-20 min
CREATOR_OUT_SCA = 6.0          # absent teammate's as-of self-created attempts per game
BLOWOUT_MARGIN = 15
PROT_YES_MIN_ASK = 0.96        # standing CLA-276/296 finding for *PROT YES


def tier(sc36: Optional[float]) -> str:
    if sc36 is None:
        return "NA"
    if sc36 >= SC36_HIGH:
        return "H"
    if sc36 < SC36_LOW:
        return "L"
    return "M"


def phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def halftime_p(side: str, k: float, m20: float, lsd: float, h1_pts: int, h1_fouls: int) -> float:
    """Normal second-half re-price (pass E). Calibrated: YES 69.7 rated / 69.6 hit (608 legs)."""
    need = k - h1_pts
    if side == "yes" and need <= 0:
        return 1.0
    if side == "no" and need <= 0:
        return 0.0
    mu = 0.5 * m20 * (0.85 if h1_fouls >= 3 else 1.0)
    sd = max(2.0, lsd / math.sqrt(2.0))
    z = (need - 0.5 - mu) / sd
    p = (1.0 - phi(z)) if side == "yes" else phi(z)
    return min(0.995, max(0.005, p))


@dataclass
class ShadowRow:
    schema: str
    ticker: str
    side: str
    tier: str
    p_book: Optional[float]           # last tracker mid: the leg probability (never shifted)
    p_half: Optional[float] = None    # halftime model, only when live state given
    verdict: str = "PASS"             # PASS | REQUOTE | VETO | SHADOW_ONLY
    flags: list = field(default_factory=list)
    notes: list = field(default_factory=list)


def evaluate(leg: dict, hist: dict, news: list, now_utc: int,
             live: Optional[dict] = None, books: Optional[dict] = None) -> dict:
    side = leg["side"]
    q = leg.get("quote") or {}
    ask, bid = q.get("ask"), q.get("bid")
    mid = (ask + bid) / 2 if ask is not None and bid is not None else None
    tr = tier(hist.get("sc36"))
    row = ShadowRow(SCHEMA, leg["ticker"], side, tr, mid)

    # --- G0 standing rules (hard) ---
    if side == "no":
        row.flags.append("NO_CEILING_NOT_LIVE")      # player NO ceilings banned on Kalshi tickets
        row.verdict = "SHADOW_ONLY"
    if side == "yes" and not leg.get("is_prot"):
        row.flags.append("YES_PROP_NOT_PROT")
        row.verdict = "VETO"
    if side == "yes" and leg.get("is_prot") and ask is not None and ask < PROT_YES_MIN_ASK:
        row.notes.append("PROT_YES_UNDER_96C")

    # --- G1 staleness / book quality ---
    if mid is None or bid in (None, 0):
        row.flags.append("EMPTY_BOOK")
        row.verdict = "VETO"
    else:
        if ask - bid > MAX_WIDTH:
            row.flags.append("WIDE_QUOTE")
            row.verdict = "VETO" if row.verdict == "PASS" else row.verdict
        age_min = (now_utc - q["t_utc"]) / 60
        if age_min > STALE_QUOTE_MIN or (leg["tip_utc"] - q["t_utc"]) / 60 > STALE_QUOTE_MIN:
            row.flags.append("STALE_QUOTE_6H")
            if row.verdict == "PASS":
                row.verdict = "REQUOTE"

    # --- G2 injury news timing (creator out) ---
    outs = [n for n in news if n["team"] == leg["team"] and n["player_id"] != leg["player_id"]
            and str(n["status"]).startswith("Out") and n.get("b10_minutes", 0) >= 20]
    max_sca = max([n.get("sca_per_game", 0.0) for n in outs], default=0.0)
    if max_sca >= CREATOR_OUT_SCA:
        row.flags.append("CREATOR_OUT")
    fresh = [n for n in outs if n["stamped_utc"] >= q.get("t_utc", 0) - NEWS_LAG_MIN * 60]
    if fresh:
        row.flags.append("NEWS_AFTER_QUOTE")         # quote may not reflect the news
        if row.verdict == "PASS":
            row.verdict = "REQUOTE"

    # --- G3 sportsbook steam: logged only (passes A/B null; never shifts p) ---
    if books:
        dt = books["total_close"] - books["total_open"]
        if dt <= -2:
            row.notes.append("DK_TOTAL_DOWN_2")        # shadow lead, WF t 1.87
        if books.get("team_spread_close") is not None and books["team_spread_close"] <= -10 and tr == "H":
            row.notes.append("STAR_CREATOR_FAV10")     # shadow lead, WF t 1.35
    if leg.get("quote_t6h_mid") is not None and mid is not None:
        mv = mid - leg["quote_t6h_mid"]
        if abs(mv) >= 0.02:
            row.notes.append("KALSHI_MOVE_2C_%s" % ("UP" if mv > 0 else "DN"))

    # --- G4 shadow leads (rank / Dabble Less only; no probability shift) ---
    if side == "no" and tr == "L":
        row.notes.append("LC_NO_LEAD")                 # low-creator NO ceiling, WF t 1.6 pregame
        if "CREATOR_OUT" in row.flags:
            row.notes.append("LC_NO_CREATOR_OUT")
    if side == "yes" and tr == "L" and "CREATOR_OUT" in row.flags:
        row.notes.append("LC_YES_NO_INHERIT")          # do not boost finisher floors on news

    # --- G5 live halftime state (research only; live cash-out stays locked OFF) ---
    if live and hist.get("m20") is not None and hist.get("lsd") is not None:
        row.p_half = halftime_p(side, leg["k"], hist["m20"], hist["lsd"], live["h1_pts"], live["h1_fouls"])
        if side == "yes" and tr == "H" and live["margin"] >= BLOWOUT_MARGIN:
            row.notes.append("STAR_BLOWOUT_SIT_RISK")  # -19 pp vs model in-sample, WF t 1.2
        if side == "no" and tr == "L" and live["margin"] <= -BLOWOUT_MARGIN:
            row.notes.append("LC_TRAIL15_NO")          # WF t 2.55

    return asdict(row)
