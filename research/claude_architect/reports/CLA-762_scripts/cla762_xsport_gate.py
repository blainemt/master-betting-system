"""CLA-762 cross-sport transfer of the CLA-713 live gate v2 (shadow only).

Research prototype. NOT EXECUTED in the CLA-762 session: python3 was refused
in the parallel worker, so every number in the report comes from the inline jq
programs listed in README.md. This port mirrors those programs; run
test_cla762_xsport_gate.py before trusting it.

Nothing here places orders, sends RFQs, opens a database or changes a ticket.
Every output row carries selection_effect="none" and
promotion_status="SHADOW_ONLY".
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, List, Optional, Sequence

SCHEMA_LEG = "cla762.xsport_leg.v1"
SCHEMA_PAIR = "cla762.same_game_pair.v1"
SCHEMA_DABBLE = "cla762.dabble16_xsport.v1"

CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
LIVE_BLOCKED_SPORTS = ("ncaab",)          # standing order: no NCAAB legs live
PROT_SPORTS = ("nba", "nfl")              # CLA-542: *PROT series exist only here
PROT_FLOOR_MID = 0.955                    # CLA-713 / this report: floor on the mid
MOVE_C = 2                                # |steam| >= 2c counts as moved
F2F_MIN_GAP_MIN = 30                      # earlier fill must be >= 30 min older
REUSE_CAP = 5                             # S713-2: more than 5 prior copies -> flag
TIGHT_BID_MIN = 0.30
TIGHT_WIDTH_MAX = 0.05
SETTLE_C = 0.01

# Phase sources per sport (G4). "tracker" = forward tracker tip time.
PHASE_SOURCE = {
    "nba": "tracker_tip",
    "nhl": "tracker_tip",
    "ncaab": "tracker_tip",
    "nfl": "nflverse_schedule",          # data/raw/nfl_games.csv gameday+gametime (ET)
    "ncaaf": "espn_cfb_games_start",     # data/raw/cfb/games.jsonl startDate
    "mlb": "statsapi_schedule",          # gameDate (UTC); not on disk for 2027 yet
}

# Kalshi -> nflverse team-code fixes used in the kickoff join (100% match Dec 6-26).
NFL_CODE_FIX = {"JAX": "JAC", "LA": "LAR"}
MONTHS = ["", "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


# ---------------------------------------------------------------- time helpers
def pt_local_to_utc(ts: str) -> datetime:
    """Placement ts and tracker strings are Pacific local (UTC-8 in December)."""
    base = datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")
    return (base + timedelta(hours=8)).replace(tzinfo=timezone.utc)


def nfl_kickoff_map(rows: Iterable[Dict[str, str]]) -> Dict[str, datetime]:
    """rows: nflverse game rows with gameday, gametime (ET), away_team, home_team.

    Returns {kalshi_game_token: kickoff_utc}. Token = YY + MON + DD + away + home.
    ET is UTC-5 in December (the jq stage hard-codes +5 h; DST is not handled).
    """
    out: Dict[str, datetime] = {}
    for r in rows:
        y, m, d = r["gameday"].split("-")
        away = NFL_CODE_FIX.get(r["away_team"], r["away_team"])
        home = NFL_CODE_FIX.get(r["home_team"], r["home_team"])
        tok = f"{y[2:]}{MONTHS[int(m)]}{d}{away}{home}"
        ko = datetime.strptime(f"{r['gameday']}T{r['gametime']}", "%Y-%m-%dT%H:%M")
        out[tok] = (ko + timedelta(hours=5)).replace(tzinfo=timezone.utc)
    return out


# ------------------------------------------------- fill-to-fill steam (S762-1)
def f2f_steam(placements: Sequence[Dict]) -> List[Dict]:
    """placements: every valid-book placement row of ONE leg (keys ts, p).

    Mirrors the pl762 jq stage: rows sorted by placement time; for each row the
    screen is the latest earlier fill at least 30 min older. Adds f2f (cents),
    f2f_gap (min), p_prev and prior (count of strictly earlier placements).
    Uses only information known at that row's placement time.
    """
    rows = sorted(placements, key=lambda r: pt_local_to_utc(r["ts"]))
    out = []
    for i, c in enumerate(rows):
        tc = pt_local_to_utc(c["ts"])
        prev = None
        for r in rows[:i]:
            if pt_local_to_utc(r["ts"]) <= tc - timedelta(minutes=F2F_MIN_GAP_MIN):
                prev = r  # rows are sorted, so the last match is the latest
        prior = sum(1 for r in rows[:i] if pt_local_to_utc(r["ts"]) < tc)
        row = dict(c)
        if prev is not None:
            row["f2f"] = round(100 * (c["p"] - prev["p"]))
            row["f2f_gap"] = math.floor((tc - pt_local_to_utc(prev["ts"])).total_seconds() / 60)
            row["p_prev"] = prev["p"]
        else:
            row["f2f"] = row["f2f_gap"] = row["p_prev"] = None
        row["prior"] = prior
        row["widx"] = i
        out.append(row)
    return out


# --------------------------------------------------- settle event (S713-1 test)
@dataclass
class SettleEvent:
    ev: str                      # "MOVE" | "FLAT"
    m: float                     # mid at the move (or middle quote for FLAT)
    direction: Optional[str] = None
    m0: Optional[float] = None
    m_set: Optional[float] = None
    delay_min: Optional[int] = None
    m_last: Optional[float] = None
    lead_min: Optional[int] = None


def settle_event(quotes: Sequence[Dict], tip_utc: datetime) -> Optional[SettleEvent]:
    """quotes: tracker rows {t (utc datetime), a, b} for one leg.

    Keeps pregame tight quotes (bid >= 0.30, width <= 5c). The event is the
    first consecutive pair whose mid changes by >= 2c with the new mid in
    [0.80, 0.98]. "Settled" is the first later quote whose mid is within 1c of
    the quote before it. With no move the row is FLAT at the middle quote.
    """
    q = [(x["t"], (x["a"] + x["b"]) / 2) for x in quotes
         if x.get("a") is not None and x.get("b") is not None
         and x["b"] >= TIGHT_BID_MIN and (x["a"] - x["b"]) <= TIGHT_WIDTH_MAX + 1e-9
         and x["t"] < tip_utc]
    q.sort(key=lambda z: z[0])
    n = len(q)
    if n <= 2:
        return None
    i = next((k for k in range(1, n)
              if abs(q[k][1] - q[k - 1][1]) >= 0.0199 and 0.7999 < q[k][1] < 0.9801), None)
    if i is None:
        mid = q[n // 2]
        return SettleEvent("FLAT", mid[1], lead_min=math.floor((tip_utc - mid[0]).total_seconds() / 60))
    j = next((k for k in range(i + 1, n) if abs(q[k][1] - q[k - 1][1]) < SETTLE_C + 0.0001), None)
    return SettleEvent(
        "MOVE", q[i][1],
        direction="UP" if q[i][1] > q[i - 1][1] else "DN",
        m0=q[i - 1][1],
        m_set=q[j][1] if j is not None else None,
        delay_min=math.floor((q[j][0] - q[i][0]).total_seconds() / 60) if j is not None else None,
        m_last=q[-1][1],
        lead_min=math.floor((tip_utc - q[i][0]).total_seconds() / 60),
    )


# ----------------------------------------------- same-game pair coupling (S713-3)
def pair_coupling(legs: Sequence[Dict], p_key: str = "p") -> Dict:
    """legs: one row per (game, entity) with g, ent, y (1 hit / 0 miss), p.

    Returns observed vs expected double misses over all distinct-entity pairs
    in each game, split same team (first 3 entity letters equal) vs opposite,
    with a game-clustered z = sum_g(obs-exp) / sqrt(sum_g (obs-exp)^2).
    """
    by_game: Dict[str, List[Dict]] = defaultdict(list)
    for r in legs:
        by_game[r["g"]].append(r)

    def cell(pairs):
        if not pairs:
            return {"n": 0}
        resid = defaultdict(float)
        for g, both, e in pairs:
            resid[g] += both - e
        den = math.sqrt(sum(v * v for v in resid.values()))
        return {"n": len(pairs), "games": len(resid),
                "obs": sum(b for _, b, _ in pairs),
                "exp": round(sum(e for _, _, e in pairs), 2),
                "z": round(sum(resid.values()) / den, 2) if den > 0 else None}

    same, opp = [], []
    for g, rows in by_game.items():
        for a in range(len(rows)):
            for b in range(a + 1, len(rows)):
                ra, rb = rows[a], rows[b]
                both = 1 if (ra["y"] == 0 and rb["y"] == 0) else 0
                e = (1 - ra[p_key]) * (1 - rb[p_key])
                (same if ra["ent"][:3] == rb["ent"][:3] else opp).append((g, both, e))
    return {"schema": SCHEMA_PAIR, "all": cell(same + opp), "same_team": cell(same), "opp_team": cell(opp)}


# ---------------------------------------------------------- leg shadow row
@dataclass
class XSportLeg:
    leg: str
    sport: str
    family: str
    game: str
    entity: str
    p_use: float                       # submit mid; never raised
    lead_min: Optional[int] = None
    steam_trk_c: Optional[int] = None  # tracker screen at placement - 90 min
    f2f_c: Optional[int] = None        # earlier own fill >= 30 min older
    prior_copies: int = 0              # build-time count on this slate
    flags: List[str] = field(default_factory=list)


def xsport_leg_shadow(x: XSportLeg) -> Dict:
    """Shadow-only flags; never changes selection, never raises p_use."""
    flags = list(x.flags)
    sp = x.sport.lower()
    if sp not in CORE_SPORTS:
        flags.append("SPORT_OUT_OF_SCOPE")
    if sp in LIVE_BLOCKED_SPORTS:
        flags.append("NCAAB_LIVE_BLOCKED")
    if x.lead_min is None:
        flags.append(f"G4_PHASE_NOT_EVALUATED:{PHASE_SOURCE.get(sp, 'none')}")
    elif x.lead_min <= 0:
        flags.append("G4_IN_PLAY")
    if x.family == "PROT_FLOOR_YES":
        if sp not in PROT_SPORTS:
            flags.append("PROT_SERIES_NOT_LISTED_FOR_SPORT")
        if x.p_use < PROT_FLOOR_MID:
            flags.append("PROT_BELOW_955_MID")      # SWAP to another player, never a tighter rung
    moved_trk = x.steam_trk_c is not None and abs(x.steam_trk_c) >= MOVE_C
    moved_f2f = x.f2f_c is not None and abs(x.f2f_c) >= MOVE_C
    if moved_trk or moved_f2f:
        flags.append("S713_1_MOVED_REQUOTE_ONLY")   # safety re-quote, no veto (this report)
    if x.steam_trk_c is None and x.f2f_c is None:
        flags.append("STEAM_NOT_EVALUATED")
    if x.prior_copies > REUSE_CAP:
        flags.append("S713_2_REUSE_CAP_EXPOSURE")
    return {
        "schema": SCHEMA_LEG, "leg": x.leg, "sport": sp, "family": x.family,
        "game": x.game, "entity": x.entity, "p_use": x.p_use,
        "lead_min": x.lead_min, "phase_source": PHASE_SOURCE.get(sp),
        "steam_trk_c": x.steam_trk_c, "f2f_c": x.f2f_c, "prior_copies": x.prior_copies,
        "flags": flags,
        "shadow": {
            "S762_1_moved_any": bool(moved_trk or moved_f2f),
            "S762_2_reuse_over_cap": x.prior_copies > REUSE_CAP,
            "S762_3_prot_floor_fail": x.family == "PROT_FLOOR_YES" and x.p_use < PROT_FLOOR_MID,
        },
        "selection_effect": "none", "promotion_status": "SHADOW_ONLY",
    }


# ---------------------------------------------------------- Dabble 16, by sport
def dabble16_xsport(rows: Sequence[Dict], max_per_game: int = 2, min_p: float = 0.0,
                    nhl_no_same_team_pair: bool = True) -> Dict:
    """rows: candidate legs {leg, sport, game, entity, team, p_use, action}.

    Same rule set as CLA-713 dabble16(): OK legs only, highest p_use first, one
    leg per player, at most max_per_game legs per game, exactly 16 or
    NOT_BUILDABLE. NCAAB is excluded. Shadow option (S762-4): in NHL, the
    second leg of a game must come from the other team (exposure guard only;
    the tracker deficit did not replicate on placed legs).
    """
    cand = [r for r in rows if r.get("action", "OK") == "OK" and r["sport"].lower() != "ncaab"
            and r["sport"].lower() in CORE_SPORTS and r["p_use"] >= min_p]
    cand.sort(key=lambda r: -r["p_use"])
    picked: List[Dict] = []
    seen_player = set()
    per_game: Dict[str, List[Dict]] = defaultdict(list)
    for r in cand:
        if len(picked) == 16:
            break
        if r["entity"] in seen_player or len(per_game[r["game"]]) >= max_per_game:
            continue
        if (nhl_no_same_team_pair and r["sport"].lower() == "nhl"
                and any(o.get("team") == r.get("team") for o in per_game[r["game"]])):
            continue
        picked.append(r)
        seen_player.add(r["entity"])
        per_game[r["game"]].append(r)
    if len(picked) != 16:
        return {"schema": SCHEMA_DABBLE, "status": "NOT_BUILDABLE", "n_legs": 0, "legs": [],
                "max_per_game": max_per_game, "promotion_status": "SHADOW_ONLY"}
    exp_hits = sum(r["p_use"] for r in picked)
    p_all = math.prod(r["p_use"] for r in picked)
    return {"schema": SCHEMA_DABBLE, "status": "BUILT", "n_legs": 16, "legs": [r["leg"] for r in picked],
            "max_per_game": max_per_game, "expected_hits": round(exp_hits, 3),
            "p_all16_indep": round(p_all, 5), "promotion_status": "SHADOW_ONLY"}
