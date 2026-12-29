#!/usr/bin/env python3
"""CLA-623 prototype: NCAAB-01 foul-matchup x steam x injury x live-state gate (SHADOW ONLY).

NOT EXECUTED in this brief (python3 needed approval in the worker runner; every number in the
report came from inline jq). This file is a spec-grade port of those passes for a future
shadow writer. It never places orders, never sends RFQs, never opens SQLite, and never reads
credentials. NCAAB is excluded from live Kalshi tickets by standing order, so every row it
writes carries live_eligible=False.

Inputs (all JSON/JSONL, read-only):
  team_state   : as-of per-team foul state (CLA-344 `t_team_state` logic): g, dfr, pfr, fo, fd, asof_date
  league       : as-of league rates {pfr (fouls/poss), ftr}
  w_cuts       : expanding tercile cuts of w from all earlier lined games {c1, c2}
  book_path    : Odds API snapshots for the game (basketball_ncaab only): list of
                 {ts_utc, book, total, spread_home} (open = first snapshot, now = latest)
  kalshi_leg   : {ticker, side, family, threshold, mid, ask, bid, quote_ts_utc, first_mid}
  injuries     : list of {team, player, status, ts_utc, fta_pg, mpg, games}
  live_state   : optional in-game state {period, clock, home_score, away_score,
                 h1_fouls_total, ts_utc, source} (halftime only)
Output: one JSONL row per leg evaluation, schema `cla623.foul_live.leg.v1` (see report §6).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone

CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}

# ---- constants measured in CLA-344 / CLA-623 (Nov 9 - Dec 23, 2026; holdout Dec 27+ sealed)
W_SD = 0.0507            # SD of game expected whistle w (fouls per possession units)
GAP_CUT = 0.015          # |x_home - x_away| cut for a foul-drawing edge (CLA-344)
H1_FOULS_MEAN = 14.93    # NCAAB first-half total fouls, mean (CLA-527 h_ncaab, n 1,631)
H1_FOULS_SD = 4.20
H2_PTS_PER_H1_SD = 1.15  # second-half points per SD of H1 whistle beyond close and H1 score (t 4.1)
H2_SIGMA = 11.07         # residual SD of second-half points given close and H1 score
TOTAL_STEAM_PTS = 2.0    # |close-now minus open| that counts as total steam
SPREAD_STEAM_PTS = 1.0   # |spread move| below which the spread is "flat"

# ---- staleness limits (seconds)
MAX_STATE_AGE_DAYS = 1        # team state must include every completed game through yesterday
MAX_BOOK_AGE_S = 15 * 60      # last Odds API snapshot
MIN_BOOKS = 3                 # consensus quorum
MAX_KALSHI_QUOTE_AGE_S = 5 * 60
MAX_WIDTH_MILLS = 25          # ask - mid <= 2.5c, integer mills (float trap, CLA-344)
MAX_LIVE_STATE_AGE_S = 120


def _age_s(ts: str, now: datetime) -> float:
    t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return (now - t).total_seconds()


def _phi(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)


@dataclass
class Feat:
    w: float | None
    w_class: str
    x_home: float | None
    x_away: float | None
    gap_home: float | None


def matchup_features(home: dict, away: dict, league: dict, cuts: dict) -> Feat:
    if home["g"] < 3 or away["g"] < 3:
        return Feat(None, "NA", None, None, None)
    L = league["pfr"]
    xh = home["dfr"] + away["pfr"] - L
    xa = away["dfr"] + home["pfr"] - L
    w = xh + xa - 2 * L
    wc = "HI" if w >= cuts["c2"] else ("LO" if w < cuts["c1"] else "MID")
    return Feat(w, wc, xh, xa, xh - xa)


def book_moves(path: list[dict], now: datetime) -> dict:
    """Consensus (median across books) open->now move for total and home spread."""
    if not path:
        return {"status": "NO_BOOK_PATH"}
    by_ts: dict[str, list[dict]] = {}
    for r in path:
        by_ts.setdefault(r["ts_utc"], []).append(r)
    ts_sorted = sorted(by_ts)
    first, last = by_ts[ts_sorted[0]], by_ts[ts_sorted[-1]]

    def med(rows, k):
        v = sorted(x[k] for x in rows if x.get(k) is not None)
        return v[len(v) // 2] if v else None

    out = {
        "n_books_now": len({r["book"] for r in last}),
        "book_age_s": _age_s(ts_sorted[-1], now),
        "total_open": med(first, "total"), "total_now": med(last, "total"),
        "spread_open": med(first, "spread_home"), "spread_now": med(last, "spread_home"),
    }
    out["status"] = ("STALE_BOOK" if out["book_age_s"] > MAX_BOOK_AGE_S
                     else "THIN_QUORUM" if out["n_books_now"] < MIN_BOOKS else "OK")
    if out["total_open"] is not None and out["total_now"] is not None:
        m = out["total_now"] - out["total_open"]
        out["total_steam"] = "UP" if m >= TOTAL_STEAM_PTS else ("DOWN" if m <= -TOTAL_STEAM_PTS else "FLAT")
    if out["spread_open"] is not None and out["spread_now"] is not None:
        out["spread_move_home"] = -(out["spread_now"] - out["spread_open"])  # + = toward home
    return out


def injury_flags(injuries: list[dict], home_team: str, away_team: str, now: datetime) -> dict:
    """Top foul drawer OUT (>= 4.0 FTA/g, >= 20 mpg, >= 5 games). Logged only: measured null."""
    flags = {}
    for side, team in (("home", home_team), ("away", away_team)):
        outs = [i for i in injuries if i["team"] == team and i["status"].upper() in ("OUT", "DOUBTFUL")
                and i.get("games", 0) >= 5 and i.get("mpg", 0) >= 20]
        flags[side] = {
            "drawer_out": any(i.get("fta_pg", 0) >= 4.0 for i in outs),
            "regular_out": len(outs) > 0,
            "newest_news_age_s": min((_age_s(i["ts_utc"], now) for i in outs), default=None),
        }
    return flags


def halftime_shift(live: dict | None, now: datetime, leg_family: str) -> dict:
    """In-game NCAAB halftime whistle shift for full-game total legs. Mechanism only; untested vs a live mid."""
    if live is None:
        return {"status": "NO_LIVE_STATE"}
    if live.get("period") != "HALF":
        return {"status": "NOT_HALFTIME"}
    if _age_s(live["ts_utc"], now) > MAX_LIVE_STATE_AGE_S:
        return {"status": "STALE_LIVE_STATE"}
    z1 = (live["h1_fouls_total"] - H1_FOULS_MEAN) / H1_FOULS_SD
    pts = H2_PTS_PER_H1_SD * z1
    # Shift of a ~90% tail probability for a 1-point move: phi(1.2816)/sigma
    dp_per_pt = _phi(1.2816) / H2_SIGMA
    sign = -1 if leg_family == "total_NO_over" else (+1 if leg_family == "total_YES_over" else 0)
    return {"status": "OK", "h1_whistle_z": round(z1, 3), "h2_pts_shift": round(pts, 2),
            "p_shift_shadow": round(sign * pts * dp_per_pt, 4)}


def evaluate_leg(game: dict, leg: dict, team_state: dict, league: dict, cuts: dict,
                 book_path: list[dict], injuries: list[dict], live: dict | None,
                 now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    sport = game["sport"]
    row = {"schema": "cla623.foul_live.leg.v1", "ts_eval_utc": now.isoformat(), "sport": sport,
           "game_id": game["game_id"], "ticker": leg["ticker"], "side": leg["side"],
           "family": leg["family"], "threshold": leg.get("threshold"),
           "live_eligible": False, "live_block": None, "gates": [], "tags": {}}
    if sport not in CORE_SPORTS:
        row["live_block"] = "NON_CORE_SPORT"
        return row
    if sport != "NCAAB":
        row["live_block"] = "TOPIC_IS_NCAAB_ONLY"   # NBA analogue closed (CLA-147/237/611)
        return row
    row["live_block"] = "NCAAB_EXCLUDED_BY_STANDING_ORDER"

    h, a = team_state[game["home"]], team_state[game["away"]]
    stale = [s for s, t in (("home", h), ("away", a))
             if (datetime.fromisoformat(game["slate_date"]) - datetime.fromisoformat(t["asof_date"])).days > MAX_STATE_AGE_DAYS]
    f = matchup_features(h, a, league, cuts)
    row["feat"] = {"w": f.w, "w_z": (f.w / W_SD) if f.w is not None else None, "w_class": f.w_class,
                   "x_home": f.x_home, "x_away": f.x_away, "gap_home": f.gap_home,
                   "g_home": h["g"], "g_away": a["g"], "state_stale_sides": stale}
    if stale:
        row["gates"].append("STALE_TEAM_STATE")

    # Kalshi quote checks
    q_age = _age_s(leg["quote_ts_utc"], now)
    width = round((leg["ask"] - leg["mid"]) * 1000)
    row["quote"] = {"mid": leg["mid"], "ask": leg["ask"], "first_mid": leg.get("first_mid"),
                    "age_s": q_age, "half_width_mills": width}
    if q_age > MAX_KALSHI_QUOTE_AGE_S:
        row["gates"].append("REQUOTE_STALE_KALSHI")
    if width > MAX_WIDTH_MILLS:
        row["gates"].append("WIDE_QUOTE")
    if leg.get("first_mid") is not None and leg["mid"] - leg["first_mid"] <= -0.02:
        row["gates"].append("FELL_2C_USE_REFRESHED_MID")   # CLA-090 stale-probability gate

    bm = book_moves(book_path, now)
    row["book"] = bm
    if bm["status"] != "OK":
        row["gates"].append(bm["status"])
    row["injury"] = injury_flags(injuries, game["home"], game["away"], now)
    row["live"] = halftime_shift(live, now, leg["family"])

    # Probability: always the mid (CLA-184/274/344). Tags rank legs; they never move p.
    row["p_book"] = leg["mid"]
    fam = leg["family"]
    if fam == "total_NO_over":
        row["tags"]["no_over_rank"] = {"HI": "PREFER", "MID": "NEUTRAL", "LO": "LAST"}.get(f.w_class, "NA")
        if f.w_class == "LO" and bm.get("total_steam") == "DOWN":
            row["tags"]["no_over_lo_down"] = "LOG_CAUTION"     # box 82.7% at close+20 (n 162)
    elif fam == "total_YES_over":
        row["tags"]["yes_over"] = "NEUTRAL"                    # mirror null
    elif fam in ("spread", "moneyline") and f.gap_home is not None:
        leg_gap = f.gap_home if leg.get("team_side") == "home" else -f.gap_home
        if leg["side"] == "no":
            leg_gap = -leg_gap
        mv = bm.get("spread_move_home")
        flat = mv is not None and abs(mv) < SPREAD_STEAM_PTS
        row["tags"]["gap_leg"] = round(leg_gap, 4)
        # ATS-type lead only (near 50c); Kalshi 85c+ spread mids show nothing (WITH -0.4 +/- 1.1 pp)
        if leg["mid"] < 0.60 and leg_gap >= GAP_CUT and flat:
            row["tags"]["gap_flat_ats"] = "SHADOW_LEAD_S623_2"
    row["p_shadow_live"] = (round(leg["mid"] + row["live"]["p_shift_shadow"], 4)
                            if row["live"].get("status") == "OK" else None)
    return row


if __name__ == "__main__":
    import sys
    print("prototype only; import evaluate_leg() from a shadow writer", file=sys.stderr)
