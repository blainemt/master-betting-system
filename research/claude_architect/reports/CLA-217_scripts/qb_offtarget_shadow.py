#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLA-217 prototype: as-of QB off-target / inaccurate-throw features (SHADOW ONLY).

What it does
------------
1. Builds a per team-game "state" table of quarterback accuracy features that
   use only games strictly before the game being predicted (nflverse weekly
   player rows + nflverse games file).
2. Annotates Kalshi NFL legs (by ticker) and Dabble NFL legs with those
   features and writes shadow rows that the parlay builder, the Dabble 16-leg
   builder and the pre-bet audit can read.
3. Scores graded shadow rows (hit rate, mean probability, Brier, date-clustered
   contrast) and evaluates the promotion gate.

What it never does
------------------
It never changes a probability (``p_shift`` is the constant 0.0), never changes
a rung, never removes or reorders a leg, never touches the Protected setting or
a stake, and its audit status is the constant ``PASS``.  The walk-forward
evidence (CLA-127, CLA-217 report section 5) is a null.

Scope: NFL only.  The stat does not exist for NBA, NHL, NCAAB, NCAAF or MLB;
legs from those sports get an ``in_scope: false`` row and nothing else.

Dependencies: Python 3.8+ standard library only.  Reads CSV/JSONL files given
on the command line.  Opens no database and no network connection.

Reference implementation: the jq programs in README.md (J1 state table, TS
upcoming slate, J2 Kalshi legs, D1 Dabble legs, S1 scoring, V1 walk-forward).
The golden values in tests/ and the saved .jsonl outputs beside this file were
produced by those programs on 2026-12-27.  This file was NOT executed in the
runner that wrote it (Python is refused there); run
``python3 -m unittest test_qb_offtarget_shadow -v`` before use.

Examples
--------
  python3 qb_offtarget_shadow.py state \
      --weekly data/raw/nfl_week_2025.csv \
               data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv \
      --games data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv \
      --pff data/_guardian_paid_feeds/pff/2026-12-26/passing_summary.csv \
      --pff-date 2026-12-26 --season 2026 --built 2026-12-27 \
      --out team_state_2026.jsonl

  python3 qb_offtarget_shadow.py annotate --state team_state_2026.jsonl \
      --legs legs.jsonl --venue kalshi --out shadow_rows.jsonl

  python3 qb_offtarget_shadow.py score --rows shadow_rows.jsonl
"""
from __future__ import annotations

import argparse
import csv
import datetime as _dt
import json
import math
import re
import sys
from collections import defaultdict
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA_VERSION = 1
FEATURE_SET = "qb_offtarget_v1"

# ---- feature constants (CLA-127 section 3; frozen) -------------------------
WINDOW_GAMES = 8          # last 8 qualifying games
MIN_GAME_ATT = 10         # a game qualifies with at least 10 attempts
MIN_WINDOW_ATT = 80       # below this the window is "nohist"
K_PSEUDO = 150.0          # pseudo-attempts for shrinkage
LG_INCOMP = 0.349967341606793   # 2020-2021 league incompletion rate

# (c1, c2, c9) = 33rd, 67th, 90th percentile of qb_inacc8 over all REG
# team-games of the seasons before the key season.  Refit every August with
# fit_cuts(); a season after the last key reuses the last key's cuts.
CUTS_BY_SEASON: Dict[int, Tuple[float, float, float]] = {
    2022: (-1.711, 0.174, 2.035),
    2023: (-1.449, 0.425, 2.124),
    2024: (-1.449, 0.426, 2.274),
    2025: (-1.512, 0.340, 2.159),
    2026: (-1.536, 0.321, 2.224),
}

# ---- venue vocabularies ----------------------------------------------------
KALSHI_TO_NFLVERSE = {"JAC": "JAX", "LAR": "LA"}
NFLVERSE_TO_KALSHI = {v: k for k, v in KALSHI_TO_NFLVERSE.items()}
DABBLE_TO_NFLVERSE = {"JAC": "JAX", "LAR": "LA", "WSH": "WAS"}
MONTH_NUM = {"JAN": "01", "FEB": "02", "SEP": "09", "OCT": "10",
             "NOV": "11", "DEC": "12"}
MONTH_ABBR = {v: k for k, v in MONTH_NUM.items()}
PLAYER_STATS = ("PASSYDS", "PASSTDS", "PASSCOMP", "PASSINT",
                "RECYDS", "REC", "RSHYDS", "TD")
NAME_SUFFIXES = ("JR", "SR", "II", "III", "IV")

_GAME_CODE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})([A-Z]+)$")


# ---------------------------------------------------------------------------
# loaders
# ---------------------------------------------------------------------------
def _num(v, default=None):
    """Parse a CSV cell to float; '' and 'NA' give ``default``."""
    if v is None:
        return default
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if s == "" or s == "NA":
        return default
    try:
        return float(s)
    except ValueError:
        return default


def load_weekly_csv(paths: Sequence[str],
                    positions: Optional[Sequence[str]] = ("QB",)) -> List[dict]:
    """nflverse weekly player rows -> passer-game rows.

    Keeps rows with at least one attempt.  ``positions`` defaults to QB only,
    which is what the reference table used; pass ``None`` to keep every passer.
    Row shape: pid, nm (display name), s, w, g, tm, cmp, att, cpoe, pay.
    """
    rows: List[dict] = []
    for path in paths:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                att = _num(r.get("attempts"), 0.0)
                if att <= 0:
                    continue
                if positions and r.get("position") not in positions:
                    continue
                rows.append({
                    "pid": r.get("player_id"),
                    "nm": r.get("player_display_name") or r.get("player_name"),
                    "s": int(r["season"]),
                    "w": int(r["week"]),
                    "g": r.get("game_id"),
                    "tm": r.get("team"),
                    "cmp": _num(r.get("completions"), 0.0),
                    "att": att,
                    "cpoe": _num(r.get("passing_cpoe")),
                    "pay": _num(r.get("passing_air_yards"), 0.0),
                })
    return rows


def load_jsonl(path: str) -> List[dict]:
    out: List[dict] = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def load_passer_jsonl(path: str) -> List[dict]:
    """Compact passer rows (same shape as load_weekly_csv), e.g. the fixture."""
    return [r for r in load_jsonl(path)
            if r.get("pid") is not None and (r.get("att") or 0) > 0]


def load_games_csv(path: str, min_season: int = 2021) -> List[dict]:
    """nflverse games file -> game dicts.  spread_line > 0 = home favoured."""
    games: List[dict] = []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            season = int(r["season"])
            if season < min_season:
                continue
            games.append({
                "g": r["game_id"], "s": season, "gt": r.get("game_type"),
                "w": int(r["week"]), "d": r.get("gameday"),
                "kt": r.get("gametime"),
                "espn": (r.get("espn") or None),
                "a": r["away_team"], "h": r["home_team"],
                "as": _num(r.get("away_score")), "hs": _num(r.get("home_score")),
                "sp": _num(r.get("spread_line")), "tl": _num(r.get("total_line")),
            })
    return games


def load_pff_snapshot(path: str, capture_date: str) -> dict:
    """PFF passing_summary.csv -> dated snapshot.

    ``capture_date`` (YYYY-MM-DD) is the day the file was captured.  The
    snapshot is season-to-date, so it may only be attached to games whose
    game day is strictly later than the capture date (see pff_fields).
    """
    players: Dict[str, dict] = {}
    num = den = 0.0
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if r.get("position") != "QB":
                continue
            acc = _num(r.get("accuracy_percent"))
            aimed = _num(r.get("aimed_passes"), 0.0)
            if acc is None or aimed <= 0:
                continue
            players[r["player"]] = {"adj_incomp": 100.0 - acc, "aimed": aimed}
            num += aimed * (100.0 - acc)
            den += aimed
    return {"capture_date": capture_date,
            "league": (num / den) if den else None,
            "players": players}


# ---------------------------------------------------------------------------
# as-of features
# ---------------------------------------------------------------------------
class PasserIndex:
    """Passer rows indexed by player and by team timeline."""

    def __init__(self, rows: Iterable[dict]):
        self.by_pid: Dict[str, List[dict]] = defaultdict(list)
        primary: Dict[Tuple[str, str], dict] = {}
        for src in rows:
            r = dict(src)
            r["t"] = int(r["s"]) * 100 + int(r["w"])
            self.by_pid[r["pid"]].append(r)
            key = (r["g"], r["tm"])
            cur = primary.get(key)
            # ">=": on an attempts tie the later row wins, as jq max_by does
            if cur is None or r["att"] >= cur["att"]:
                primary[key] = r
        for v in self.by_pid.values():
            v.sort(key=lambda x: x["t"])
        self.team_line: Dict[str, List[dict]] = defaultdict(list)
        for (g, tm), r in primary.items():
            self.team_line[tm].append(
                {"t": r["t"], "g": g, "qb": r["pid"], "nm": r.get("nm")})
        for v in self.team_line.values():
            v.sort(key=lambda x: x["t"])

    def expected_starter(self, team: str, t: int) -> Optional[dict]:
        """Primary passer (most attempts) of the team's latest game before t."""
        prev = None
        for e in self.team_line.get(team, []):
            if e["t"] < t:
                prev = e
            else:
                break
        return prev

    def window(self, pid: Optional[str], season: int, week: int) -> List[dict]:
        """Last 8 games with >= 10 attempts, strictly before (season, week),
        from this season or the previous one."""
        if not pid:
            return []
        t = season * 100 + week
        hist = [r for r in self.by_pid.get(pid, [])
                if r["t"] < t and r["s"] >= season - 1
                and r["att"] >= MIN_GAME_ATT]
        return hist[-WINDOW_GAMES:]


def cuts_for(season: int) -> Optional[Tuple[float, float, float]]:
    if season in CUTS_BY_SEASON:
        return CUTS_BY_SEASON[season]
    last = max(CUTS_BY_SEASON)
    if season > last:
        return CUTS_BY_SEASON[last]
    return None


def fit_cuts(inacc_values: Sequence[float]) -> Tuple[float, float, float]:
    """33rd / 67th / 90th percentile cuts from training-season values."""
    sv = sorted(v for v in inacc_values if v is not None)
    n = len(sv)
    if n < 3:
        raise ValueError("need at least 3 training values")
    return (sv[n // 3], sv[(2 * n) // 3], sv[int(math.floor(0.9 * n))])


def asof_features(index: PasserIndex, pid: Optional[str], season: int,
                  week: int,
                  cuts: Optional[Tuple[float, float, float]] = None) -> dict:
    """Accuracy features for ``pid`` known before (season, week)."""
    hist = index.window(pid, season, week)
    ha = sum(r["att"] for r in hist)
    out = {
        "qb_win_att": int(ha), "qb_win_games": len(hist),
        "qb_inacc8": None, "qb_incomp8": None, "qb_rawinc8": None,
        "qb_adot8": None, "qb_acc_bucket": "nohist",
        "qb_worst10": 0, "qb_nohist": 1,
    }
    if ha < MIN_WINDOW_ATT:
        return out
    cpoe_att = sum((r.get("cpoe") or 0.0) * r["att"] for r in hist)
    comp = sum(r["cmp"] for r in hist)
    inacc = -cpoe_att / (ha + K_PSEUDO)
    incomp = ((ha - comp) + K_PSEUDO * LG_INCOMP) / (ha + K_PSEUDO)
    c = cuts if cuts is not None else cuts_for(season)
    if c is None:
        bucket = "uncut"
    elif inacc < c[0]:
        bucket = "accurate"
    elif inacc >= c[1]:
        bucket = "inaccurate"
    else:
        bucket = "mid"
    out.update({
        "qb_inacc8": inacc, "qb_incomp8": incomp,
        "qb_rawinc8": 1.0 - comp / ha,
        "qb_adot8": sum(r.get("pay") or 0.0 for r in hist) / ha,
        "qb_acc_bucket": bucket,
        "qb_worst10": int(c is not None and inacc >= c[2]),
        "qb_nohist": 0,
    })
    return out


def pff_fields(pff: Optional[dict], name: Optional[str],
               gameday: Optional[str]) -> dict:
    """Dated PFF fields; null unless the capture predates the game day."""
    blank = {"pff_adj_incompletion": None, "pff_aimed": None,
             "pff_adj_incompletion_shrunk": None, "provider_capture_ts": None}
    if not pff or not name or not gameday:
        return blank
    if not (gameday > pff["capture_date"]):      # same-day capture is refused
        return blank
    p = pff["players"].get(name)
    if p is None or pff.get("league") is None:
        return blank
    shrunk = ((p["aimed"] * p["adj_incomp"] + K_PSEUDO * pff["league"])
              / (p["aimed"] + K_PSEUDO))
    return {"pff_adj_incompletion": round(p["adj_incomp"], 1),
            "pff_aimed": int(p["aimed"]),
            "pff_adj_incompletion_shrunk": round(shrunk, 2),
            "provider_capture_ts": pff["capture_date"]}


def team_state_rows(index: PasserIndex, games: Iterable[dict],
                    pff: Optional[dict] = None,
                    starters: Optional[Dict[Tuple[str, str], dict]] = None,
                    built: Optional[str] = None) -> List[dict]:
    """One row per (game, team).

    ``starters`` optionally maps (game_id, team) to
    {"pid": ..., "name": ..., "source": "announced" | "depth_chart"}; without
    it the expected starter is the previous game's primary passer.
    """
    rows: List[dict] = []
    for gm in games:
        t = gm["s"] * 100 + gm["w"]
        for team, opp, home in ((gm["a"], gm["h"], 0), (gm["h"], gm["a"], 1)):
            itt = None
            if gm.get("tl") is not None and gm.get("sp") is not None:
                itt = ((gm["tl"] + gm["sp"]) / 2.0 if home
                       else (gm["tl"] - gm["sp"]) / 2.0)
            ov = (starters or {}).get((gm["g"], team))
            if ov:
                pid, name = ov.get("pid"), ov.get("name")
                source, asof_t = ov.get("source", "announced"), None
            else:
                pv = index.expected_starter(team, t)
                if pv:
                    pid, name, source, asof_t = pv["qb"], pv["nm"], "prev_game", pv["t"]
                else:
                    pid, name, source, asof_t = None, None, "none", None
            row = {
                "schema_version": SCHEMA_VERSION, "feature_set": FEATURE_SET,
                "mode": "shadow", "state_built": built,
                "game_id": gm["g"], "espn_event": gm.get("espn"),
                "season": gm["s"], "week": gm["w"],
                "game_type": gm.get("gt"), "gameday": gm.get("d"),
                "kickoff_et": gm.get("kt"), "team": team, "opp": opp,
                "home": home, "close_spread_home": gm.get("sp"),
                "close_total": gm.get("tl"), "implied_team_total": itt,
                "played": int(gm.get("hs") is not None),
                "starter_id": pid, "starter_name": name,
                "starter_source": source, "state_asof_t": asof_t,
            }
            row.update(asof_features(index, pid, gm["s"], gm["w"]))
            row.update(pff_fields(pff, name, gm.get("d")))
            row.update({"pfr_bad_throw": None, "ftn_uncatchable": None,
                        "p_shift": 0.0, "action": "none"})
            rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# leg parsing
# ---------------------------------------------------------------------------
def to_kalshi(team: str) -> str:
    return NFLVERSE_TO_KALSHI.get(team, team)


def kalshi_game_code(gameday: str, away: str, home: str) -> str:
    """('2026-12-21', 'NE', 'KC') -> '26DEC21NEKC'."""
    return (gameday[2:4] + MONTH_ABBR[gameday[5:7]] + gameday[8:10]
            + to_kalshi(away) + to_kalshi(home))


def parse_kalshi_nfl_ticker(ticker: str) -> Optional[dict]:
    """'KXNFLPASSYDSPROT-26DEC21NEKC-KCPMAHOMES15-150' -> parts, else None."""
    parts = str(ticker or "").upper().split("-")
    if len(parts) < 2 or not parts[0].startswith("KXNFL"):
        return None
    series = parts[0][5:]
    is_prot = series.endswith("PROT")
    stat = series[:-4] if is_prot else series
    m = _GAME_CODE.match(parts[1])
    if not m or m.group(2) not in MONTH_NUM:
        return None
    tail = parts[2] if len(parts) > 2 else ""
    digits = re.sub(r"[^0-9]", "", parts[-1]) if len(parts) > 2 else ""
    return {
        "series": parts[0], "stat": stat, "is_prot": is_prot,
        "game_code": parts[1],
        "date": "20%s-%s-%s" % (m.group(1), MONTH_NUM[m.group(2)], m.group(3)),
        "tail": tail,
        "threshold": int(digits) if digits else None,
        "is_player_prop": stat in PLAYER_STATS,
    }


def resolve_leg_team(tail: str, away: str, home: str) -> Optional[str]:
    """Team whose Kalshi code prefixes the ticker's third segment."""
    cands = [tm for tm in (away, home) if tail.startswith(to_kalshi(tm))]
    if not cands:
        return None
    return max(cands, key=lambda tm: len(to_kalshi(tm)))


def name_key(display_name: Optional[str]) -> str:
    """'Patrick Mahomes' -> 'PMAHOMES'; 'Michael Penix Jr.' -> 'MPENIX'."""
    toks = [re.sub(r"[^A-Z]", "", tok)
            for tok in (display_name or "").upper().split(" ")]
    toks = [tok for tok in toks if tok and tok not in NAME_SUFFIXES]
    if not toks:
        return ""
    return toks[0][:1] + "".join(toks[1:])


def leg_family(parsed: dict, side: str) -> str:
    if parsed["is_player_prop"]:
        if side == "yes":
            return "prot_floor" if parsed["is_prot"] else "yes_unprotected"
        return "no_ceiling"
    if parsed["stat"] == "GAME":
        return "moneyline"
    return "tail_total_spread"


def stat_group(stat: str) -> str:
    if stat.startswith("PASS"):
        return "qb_passing"
    if stat.startswith("REC"):
        return "receiving"
    if stat == "RSHYDS":
        return "rushing"
    if stat == "TD":
        return "anytime_td"
    return "game"


def dabble_stat_group(stat: Optional[str]) -> str:
    """Dabble stat name -> group.  'defense' legs (sacks, tackles) depend on
    the OPPOSING quarterback, so their qb_scope is 'opp_expected_starter'."""
    s = str(stat or "").lower().replace("-", "_")
    if s.startswith("pass"):
        return "qb_passing"
    if s.startswith("rush_rec"):
        return "rushing_receiving"
    if s.startswith("rec"):
        return "receiving"
    if s.startswith("rush"):
        return "rushing"
    if "td" in s or "touchdown" in s:
        return "anytime_td"
    if "sack" in s or "tackle" in s:
        return "defense"
    return "other"


# ---------------------------------------------------------------------------
# placement timing
# ---------------------------------------------------------------------------
def _nth_sunday(year: int, month: int, n: int) -> _dt.date:
    first = _dt.date(year, month, 1)
    return first + _dt.timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))


def et_utc_offset_hours(gameday: str) -> int:
    """US Eastern offset on a calendar day: -4 from the second Sunday of March
    up to (not including) the first Sunday of November, otherwise -5."""
    day = _dt.date(int(gameday[0:4]), int(gameday[5:7]), int(gameday[8:10]))
    start = _nth_sunday(day.year, 3, 2)
    end = _nth_sunday(day.year, 11, 1)
    return -4 if start <= day < end else -5


def placed_in_game(decision_ts: Optional[str], gameday: Optional[str],
                   kickoff_et: Optional[str]) -> Tuple[Optional[bool], str]:
    """(in_game, source); in_game is None when it cannot be decided.

    A full ISO timestamp with a UTC offset is compared with kickoff (a
    placement at the kickoff second counts as in game).  A bare date decides
    only when it differs from the game day."""
    ts = str(decision_ts or "").strip()
    if not ts or not gameday:
        return None, "unknown"
    if len(ts) >= 19 and kickoff_et:
        try:
            when = _dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
            hh, mm = (int(x) for x in str(kickoff_et).split(":")[:2])
        except ValueError:
            return None, "unknown"
        if when.tzinfo is None:
            return None, "unknown"
        kick_local = _dt.datetime(int(gameday[0:4]), int(gameday[5:7]),
                                  int(gameday[8:10]), hh, mm)
        kick_utc = (kick_local
                    - _dt.timedelta(hours=et_utc_offset_hours(gameday))
                    ).replace(tzinfo=_dt.timezone.utc)
        return when >= kick_utc, "derived_from_kickoff"
    day = ts[:10]
    if day < gameday:
        return False, "derived_from_date"
    if day > gameday:
        return True, "derived_from_date"
    return None, "unknown"


# ---------------------------------------------------------------------------
# shadow rows
# ---------------------------------------------------------------------------
_QB_FIELDS = ("starter_id", "starter_name", "starter_source", "state_asof_t",
              "qb_inacc8", "qb_incomp8", "qb_win_att", "qb_win_games",
              "qb_acc_bucket", "qb_worst10", "qb_nohist",
              "pff_adj_incompletion", "pff_aimed",
              "pff_adj_incompletion_shrunk", "pfr_bad_throw",
              "ftn_uncatchable", "provider_capture_ts")


class StateTable:
    """Lookup over team-state rows."""

    def __init__(self, rows: Iterable[dict]):
        self.by_key: Dict[Tuple[str, str], dict] = {}
        self.by_kalshi: Dict[str, Tuple[str, str, str]] = {}
        self.by_team: Dict[str, List[dict]] = defaultdict(list)
        self.by_espn: Dict[Tuple[str, str], dict] = {}
        for r in rows:
            self.by_key[(r["game_id"], r["team"])] = r
            self.by_team[r["team"]].append(r)
            if r.get("espn_event"):
                self.by_espn[(str(r["espn_event"]), r["team"])] = r
            if r.get("home") == 1 and r.get("gameday"):
                code = kalshi_game_code(r["gameday"], r["opp"], r["team"])
                self.by_kalshi[code] = (r["game_id"], r["opp"], r["team"])
        for v in self.by_team.values():
            v.sort(key=lambda x: (x.get("gameday") or "", x["game_id"]))


def _base_row(venue: str, leg_index: Optional[int]) -> dict:
    return {"schema_version": SCHEMA_VERSION, "feature_set": FEATURE_SET,
            "mode": "shadow", "venue": venue, "leg_index": leg_index,
            "in_scope": True, "shadow_reasons": [],
            "p_shift": 0.0, "action": "none", "audit_status": "PASS"}


def _price_fields(leg: dict) -> dict:
    ask, bid = leg.get("ask"), leg.get("bid")
    width = (ask - bid) if (ask is not None and bid is not None) else None
    mid = ((ask + bid) / 2.0) if width is not None else leg.get("mid")
    supplied = leg.get("placed_in_game")
    actual = leg.get("kalshi_value")
    if actual is None:
        actual = leg.get("actual")
    return {"ask": ask, "bid": bid, "mid": mid, "quote_width": width,
            "p_model": leg.get("model_p", leg.get("p_model")),
            "p_cal": leg.get("cal_p", leg.get("p_cal")),
            "stake_usd": float(leg.get("stake_usd") or 0.0),
            "placed_in_game": bool(supplied) if supplied is not None else False,
            "placed_in_game_source": ("input" if supplied is not None
                                      else "unknown"),
            "result": leg.get("result"),
            "actual": actual}


def shadow_row_kalshi(leg: dict, table: StateTable,
                      leg_index: Optional[int] = None) -> dict:
    """Shadow row for one Kalshi leg.  Always returns a row; never raises on
    an unknown ticker; never proposes an action."""
    ticker = str(leg.get("ticker") or leg.get("market_ticker")
                 or leg.get("t") or "").upper()
    side = str(leg.get("side") or "").strip().lower()
    row = _base_row("kalshi", leg_index)
    row.update({"decision_ts": leg.get("decision_ts") or leg.get("placed"),
                "ticket_id": leg.get("ticket_id") or leg.get("combo"),
                "ticker": ticker, "market_ticker": ticker, "leg_ticker": ticker,
                "side": side})
    parsed = parse_kalshi_nfl_ticker(ticker)
    if parsed is None:
        row["in_scope"] = False
        row["shadow_reasons"].append("not_nfl_ticker")
        return row
    row.update({
        "sport": "nfl", "series": parsed["series"], "stat": parsed["stat"],
        "threshold": parsed["threshold"], "is_prot": parsed["is_prot"],
        "prot_rule_ok": (parsed["is_prot"]
                         if (parsed["is_player_prop"] and side == "yes")
                         else True),
        "leg_family": leg_family(parsed, side),
        "stat_group": stat_group(parsed["stat"]),
        "game_id": None, "team": None, "qb_scope": None,
        "starter_is_leg_player": None, "opp_qb_acc_bucket": None,
        "g_inacc": None, "g_nohist": None,
    })
    for k in _QB_FIELDS:
        row[k] = None
    gm = table.by_kalshi.get(parsed["game_code"])
    if gm is None:
        row["shadow_reasons"].append("game_not_in_state")
        row.update(_price_fields(leg))
        return row
    gid, away, home = gm
    row["game_id"] = gid
    both = [table.by_key.get((gid, away)), table.by_key.get((gid, home))]
    vals = [b.get("qb_inacc8") for b in both if b is not None]
    if len(vals) == 2 and None not in vals:
        row["g_inacc"] = (vals[0] + vals[1]) / 2.0
    row["g_nohist"] = sum(int(b.get("qb_nohist") or 0)
                          for b in both if b is not None)
    if parsed["stat"] == "TOTAL":
        row["qb_scope"] = "game_both"
    else:
        team = resolve_leg_team(parsed["tail"], away, home)
        if team is None:
            row["shadow_reasons"].append("team_not_resolved")
        else:
            opp = home if team == away else away
            f = table.by_key.get((gid, team))
            o = table.by_key.get((gid, opp))
            row["team"] = team
            row["qb_scope"] = "team_expected_starter"
            if o is not None:
                row["opp_qb_acc_bucket"] = o.get("qb_acc_bucket")
            if f is None:
                row["shadow_reasons"].append("team_state_missing")
            else:
                for k in _QB_FIELDS:
                    row[k] = f.get(k)
                if parsed["stat"].startswith("PASS"):
                    token = re.sub(r"[0-9]", "",
                                   parsed["tail"][len(to_kalshi(team)):])
                    same = (token == name_key(f.get("starter_name")))
                    row["starter_is_leg_player"] = same
                    if same:
                        row["qb_scope"] = "self"
                    else:
                        row["shadow_reasons"].append(
                            "leg_qb_is_not_expected_starter")
    row.update(_price_fields(leg))
    if leg.get("placed_in_game") is None:
        # the ledger gives a placement time, not a flag: compare with kickoff
        home_row = table.by_key.get((gid, home)) or {}
        flag, source = placed_in_game(row.get("decision_ts"),
                                      home_row.get("gameday"),
                                      home_row.get("kickoff_et"))
        row["placed_in_game"] = bool(flag)
        row["placed_in_game_source"] = source
    return row


def shadow_row_dabble(leg: dict, table: StateTable,
                      leg_index: Optional[int] = None,
                      slate_date: Optional[str] = None) -> dict:
    """Shadow row for one Dabble leg.

    Reads the keys build_dabble16_v2.py uses (player, team, league, stat,
    line, side, event_id, market_fair_p, p_est, model_p) and, as fallbacks,
    the graded-ledger names (lg, ev, date, slip, pm, pf, q).  The game is
    joined on the ESPN event id when the state table has it, otherwise on the
    team's first game on or after the slate date.  The QB fields describe the
    leg's own team; opp_* fields describe the opponent, which is the
    quarterback that matters for a defensive stat (qb_scope says which)."""
    row = _base_row("dabble", leg_index)
    league = str(leg.get("league") or leg.get("lg") or "").lower()
    side = str(leg.get("side") or "").strip().lower()
    line = leg.get("line")
    event = leg.get("event_id") or leg.get("espn_event") or leg.get("ev")
    row.update({
        "decision_ts": (leg.get("ts_quote") or leg.get("decision_ts")
                        or leg.get("date")),
        "slip_id": leg.get("slip_id") or leg.get("slip"),
        "sport": league, "player": leg.get("player"),
        "stat": leg.get("stat"), "line": line, "side": side,
        "leg_key": "|".join(str(x) for x in (
            league, leg.get("player"), leg.get("stat"), side, line)),
        "event_id": event,
        "leg_family": "dabble", "slip_action": "keep",
    })
    if league != "nfl":
        row["in_scope"] = False
        row["shadow_reasons"].append("sport_has_no_qb_feature")
        return row
    group = dabble_stat_group(leg.get("stat"))
    row.update({"stat_group": group, "game_id": None, "team": None,
                "qb_scope": None, "join_method": None,
                "join_date_rule_agrees": None})
    for k in _QB_FIELDS:
        row[k] = None
    row.update({"opp_qb_acc_bucket": None, "opp_qb_worst10": None,
                "opp_qb_nohist": None})
    team = DABBLE_TO_NFLVERSE.get(str(leg.get("team") or "").upper(),
                                  str(leg.get("team") or "").upper())
    day = slate_date or str(row["decision_ts"] or "")[:10]
    by_event = table.by_espn.get((str(event), team)) if event else None
    cand = [r for r in table.by_team.get(team, [])
            if not day or (r.get("gameday") or "") >= day]
    by_date = cand[0] if cand else None
    f = by_event if by_event is not None else by_date
    if f is None:
        row["shadow_reasons"].append("team_state_missing")
    else:
        o = table.by_key.get((f["game_id"], f["opp"])) or {}
        agrees = None
        if by_event is not None and by_date is not None:
            agrees = (by_event["game_id"] == by_date["game_id"])
        row.update({
            "game_id": f["game_id"], "team": team,
            "qb_scope": ("opp_expected_starter" if group == "defense"
                         else "team_expected_starter"),
            "join_method": ("event_id" if by_event is not None
                            else "first_game_on_or_after_date"),
            "join_date_rule_agrees": agrees,
            "opp_qb_acc_bucket": o.get("qb_acc_bucket"),
            "opp_qb_worst10": o.get("qb_worst10"),
            "opp_qb_nohist": o.get("qb_nohist"),
        })
        for k in _QB_FIELDS:
            row[k] = f.get(k)
    row.update({"p_model": leg.get("model_p", leg.get("pm")),
                "p_est": leg.get("p_est", leg.get("pf")),
                "market_fair_p": leg.get("market_fair_p", leg.get("q")),
                "stake_usd": float(leg.get("stake_usd") or 0.0),
                "result": leg.get("result"), "actual": leg.get("actual")})
    return row


def annotate_legs(legs: Sequence[dict], table: StateTable, venue: str,
                  slate_date: Optional[str] = None) -> List[dict]:
    """One row per input leg, same order, same count (a Dabble slip of 16
    legs yields exactly 16 rows)."""
    out: List[dict] = []
    for i, leg in enumerate(legs):
        if venue == "dabble":
            out.append(shadow_row_dabble(leg, table, i, slate_date))
        else:
            out.append(shadow_row_kalshi(leg, table, i))
    assert len(out) == len(legs)
    return out


def audit_check(row: dict) -> dict:
    """Check row in the shape research/preflight/prebet_audit.py emits
    (pillar, check, status, detail, leg_index, ticker).  Status is the
    constant PASS so it cannot change a receipt's verdict."""
    if not row.get("in_scope"):
        detail = "no QB accuracy feature for this leg"
    else:
        detail = ("qb=%s bucket=%s inacc8=%s win_att=%s worst10=%s nohist=%s "
                  "scope=%s source=%s reasons=%s (shadow; p_shift=0)") % (
            row.get("starter_name"), row.get("qb_acc_bucket"),
            (None if row.get("qb_inacc8") is None
             else round(row["qb_inacc8"], 3)),
            row.get("qb_win_att"), row.get("qb_worst10"),
            row.get("qb_nohist"), row.get("qb_scope"),
            row.get("starter_source"),
            ",".join(row.get("shadow_reasons") or []) or "-")
    return {"pillar": "availability_context", "check": "qb_offtarget_shadow",
            "status": "PASS", "detail": detail,
            "leg_index": row.get("leg_index"),
            "ticker": row.get("ticker") or row.get("leg_key")}


def envelope(rows: List[dict], generated_at: str,
             inputs: Optional[dict] = None, venue: str = "kalshi") -> dict:
    """File-level wrapper in the style of research/live_snipe/shadow.py."""
    env = {"schema_version": SCHEMA_VERSION, "feature_set": FEATURE_SET,
           "generated_at": generated_at, "mode": "shadow",
           "accepted": False, "order_ready": False,
           "authorization": "none: annotation only, no order, no RFQ",
           "venue": venue, "inputs": inputs or {},
           "n_rows": len(rows), "rows": rows}
    if venue == "dabble":
        env["slip_len"] = len(rows)
        env["slip_len_ok"] = (len(rows) == 16)
    return env


# ---------------------------------------------------------------------------
# scoring and promotion gate
# ---------------------------------------------------------------------------
def _outcome(row: dict) -> Optional[int]:
    r = row.get("result")
    if r in ("hit", "won", "win") or r is True or r == 1:
        return 1
    if r in ("miss", "lost", "loss") or r is False or r == 0:
        return 0
    return None


def _eligible(row: dict, prob_key: str, pregame_only: bool,
              max_width: Optional[float]) -> Optional[Tuple[float, int]]:
    y = _outcome(row)
    p = row.get(prob_key)
    if y is None or p is None:
        return None
    if pregame_only and (row.get("placed_in_game")
                         or row.get("placed_in_game_source") == "unknown"):
        return None       # in game, or timing could not be verified
    w = row.get("quote_width")
    if max_width is not None and w is not None and w >= max_width:
        return None
    return float(p), y


def score_rows(rows: Iterable[dict], prob_key: str = "ask",
               group_key: str = "qb_acc_bucket", pregame_only: bool = True,
               max_width: Optional[float] = 0.05) -> Dict[str, dict]:
    """Hit rate, mean probability, gap and Brier per group."""
    groups: Dict[str, List[Tuple[float, int]]] = defaultdict(list)
    for r in rows:
        e = _eligible(r, prob_key, pregame_only, max_width)
        if e is not None:
            groups[str(r.get(group_key))].append(e)
    out: Dict[str, dict] = {}
    for k in sorted(groups):
        v = groups[k]
        n = len(v)
        hits = sum(y for _, y in v)
        mean_p = sum(p for p, _ in v) / n
        out[k] = {"n": n, "hits": hits, "hit_rate": hits / n,
                  "mean_p": mean_p, "gap": hits / n - mean_p,
                  "brier": sum((p - y) ** 2 for p, y in v) / n}
    return out


def flag_contrast(rows: Iterable[dict], flag: Callable[[dict], bool],
                  prob_key: str = "ask", date_key: str = "decision_ts",
                  pregame_only: bool = True,
                  max_width: Optional[float] = 0.05,
                  cluster_key: Optional[str] = None) -> dict:
    """(hit - p) of flagged legs minus unflagged legs, clustered SE.

    Clusters are decision dates unless ``cluster_key`` names a row field;
    use ``cluster_key="game_id"`` for the stricter per-game clustering."""
    data: List[Tuple[str, bool, float]] = []
    for r in rows:
        e = _eligible(r, prob_key, pregame_only, max_width)
        if e is None:
            continue
        cluster = (str(r.get(cluster_key)) if cluster_key
                   else str(r.get(date_key) or "")[:10])
        data.append((cluster, bool(flag(r)), e[1] - e[0]))
    flagged = [d for d in data if d[1]]
    rest = [d for d in data if not d[1]]
    res = {"n_flag": len(flagged), "n_rest": len(rest)}
    if not flagged or not rest:
        return res
    mh = sum(d[2] for d in flagged) / len(flagged)
    mo = sum(d[2] for d in rest) / len(rest)
    by_day: Dict[str, float] = defaultdict(float)
    for day, is_flag, err in data:
        if is_flag:
            by_day[day] += (err - mh) / len(flagged)
        else:
            by_day[day] -= (err - mo) / len(rest)
    c = len(by_day)
    res.update({"gap_flag": mh, "gap_rest": mo, "diff": mh - mo,
                "clusters": c, "se": None, "z": None})
    if c > 1:
        se = math.sqrt(sum(v * v for v in by_day.values()) * c / (c - 1))
        res["se"] = se
        res["z"] = ((mh - mo) / se) if se > 0 else None
    return res


def default_flag(row: dict) -> bool:
    return row.get("qb_worst10") == 1 or row.get("qb_nohist") == 1


def promotion_gate(rows: Iterable[dict],
                   flag: Callable[[dict], bool] = default_flag,
                   weeks_logged: int = 0, min_legs: int = 200,
                   min_flagged: int = 60, min_diff: float = 0.03,
                   stop_flagged: int = 300, stop_weeks: int = 8,
                   stop_diff: float = 0.02,
                   cluster_key: Optional[str] = None) -> dict:
    """Real-price criterion (report section 8, criterion 5) and stop rule.

    A ``pass`` here is necessary, not sufficient: criteria 1-4 (dated charted
    source, walk-forward gain, continuous control, leak canary) are checked
    offline."""
    c = flag_contrast(list(rows), flag, cluster_key=cluster_key)
    n = c["n_flag"] + c["n_rest"]
    out = {"contrast": c, "n": n, "status": "insufficient_sample"}
    if n >= min_legs and c["n_flag"] >= min_flagged and c.get("z") is not None:
        ok = abs(c["diff"]) >= min_diff and abs(c["z"]) >= 1.96
        out["status"] = "pass_real_price_criterion" if ok else "fail"
    if (c["n_flag"] >= stop_flagged and weeks_logged >= stop_weeks
            and c.get("diff") is not None and abs(c["diff"]) < stop_diff):
        out["status"] = "stop_logging"
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _write_jsonl(path: str, rows: Iterable[dict]) -> int:
    n = 0
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=False) + "\n")
            n += 1
    return n


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    st = sub.add_parser("state", help="build the team-game state table")
    st.add_argument("--weekly", nargs="+", required=True)
    st.add_argument("--games", required=True)
    st.add_argument("--pff")
    st.add_argument("--pff-date")
    st.add_argument("--season", type=int)
    st.add_argument("--unplayed-only", action="store_true")
    st.add_argument("--built")
    st.add_argument("--out", required=True)

    an = sub.add_parser("annotate", help="write shadow rows for legs")
    an.add_argument("--state", required=True)
    an.add_argument("--legs", required=True)
    an.add_argument("--venue", choices=("kalshi", "dabble"), default="kalshi")
    an.add_argument("--slate-date")
    an.add_argument("--out", required=True)

    sc = sub.add_parser("score", help="score graded shadow rows")
    sc.add_argument("--rows", required=True)
    sc.add_argument("--prob-key", default="ask")
    sc.add_argument("--weeks-logged", type=int, default=0)

    args = ap.parse_args(argv)

    if args.cmd == "state":
        if bool(args.pff) != bool(args.pff_date):
            ap.error("--pff and --pff-date go together")
        index = PasserIndex(load_weekly_csv(args.weekly))
        games = load_games_csv(args.games)
        if args.season:
            games = [g for g in games if g["s"] == args.season]
        if args.unplayed_only:
            games = [g for g in games if g.get("hs") is None]
        pff = load_pff_snapshot(args.pff, args.pff_date) if args.pff else None
        rows = team_state_rows(index, games, pff=pff, built=args.built)
        n = _write_jsonl(args.out, rows)
        print("wrote %d team-state rows to %s" % (n, args.out))
        return 0

    if args.cmd == "annotate":
        table = StateTable(load_jsonl(args.state))
        legs = load_jsonl(args.legs)
        rows = annotate_legs(legs, table, args.venue, args.slate_date)
        n = _write_jsonl(args.out, rows)
        print("wrote %d shadow rows to %s" % (n, args.out))
        if args.venue == "dabble" and n != 16:
            print("note: slip has %d legs; Dabble slips are always 16" % n,
                  file=sys.stderr)
        return 0

    if args.cmd == "score":
        rows = load_jsonl(args.rows)
        report = {
            "by_bucket": score_rows(rows, prob_key=args.prob_key),
            "by_family": score_rows(rows, prob_key=args.prob_key,
                                    group_key="leg_family"),
            "gate": promotion_gate(rows, weeks_logged=args.weeks_logged),
            "gate_game_clustered": promotion_gate(
                rows, weeks_logged=args.weeks_logged, cluster_key="game_id"),
        }
        print(json.dumps(report, indent=2))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
