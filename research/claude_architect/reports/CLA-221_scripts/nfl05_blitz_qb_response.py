#!/usr/bin/env python3
"""CLA-221 prototype: opponent blitz rate and quarterback response (catalog item NFL-05).

SHADOW ONLY. This module computes features and writes shadow rows. It never opens a
database, never calls a trading or RFQ endpoint, never changes a leg, a rung, a price,
a multiplier or a stake. PROMOTED is a constant and the validator rejects any row that
says otherwise.

EXECUTION STATUS (2026-12-27): the research runner that produced CLA-221 refuses every
Python invocation, so THIS FILE HAS NOT BEEN EXECUTED. The numbers in the report and the
shadow file `shadow_nfl05_2026w16.jsonl` were produced by the jq programs in README.md,
which implement the same definitions line for line. `test_nfl05_blitz_qb_response.py`
holds the expected values those programs printed, so the first run of the tests is the
check that this port agrees with them.

Three information tiers, best first:

  ftn       FTN charting joined to nflverse play-by-play: blitz rate is the share of
            valid dropbacks with n_blitzers >= 1. Not readable in the research runner.
  rush5     Same code path with n_pass_rushers >= 5 as the blitz definition (works on
            the participation file when FTN is absent).
  box_twin  Box-score stand-in used for every number in the report: quarterback hits by
            defensive backs per opponent dropback (a blitz signature), and all
            quarterback hits per dropback (a pressure signature).

Standard library only. Usage:

  python3 nfl05_blitz_qb_response.py build-week \
      --dtg ../CLA-131_scripts/dtg.jsonl --qb qb_pg.jsonl --sched sched221.jsonl \
      --season 2026 --week 16 --generated-at 2026-12-27T13:36:00Z \
      --out shadow_nfl05_2026w16.py.jsonl
  python3 nfl05_blitz_qb_response.py validate --rows shadow_nfl05_2026w16.jsonl
  python3 -m unittest test_nfl05_blitz_qb_response -v
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

# --------------------------------------------------------------------------------------
# Constants. Every threshold used in the report is here and nowhere else.
# --------------------------------------------------------------------------------------
SCHEMA_VERSION = "cla221.nfl05.v1"
FEATURE_SET = "nfl05_blitz_qb_response"
PROMOTED = False                 # never flipped by code; promotion is a human decision

WINDOW_GAMES = 8                 # short defence window (games strictly before the game)
WINDOW_GAMES_LONG = 16           # long window; its rank defines the blitz bucket
MIN_GAMES = 4                    # fewer prior games -> features are missing, never zero
MAX_SEASON_GAP = 1               # a defence window reaches back one season at most
SHRINK_DROPBACKS = 150.0         # pseudo-dropbacks at the league prior
PRIOR_MAX_SEASON = 2021          # league priors are frozen on seasons <= 2021
MIN_TEAMS_FOR_RANK = 8           # no within-week rank with fewer rated defences
LO_RANK = 0.3334                 # rank below this -> "lo"
HI_RANK = 0.6667                 # rank at or above this -> "hi"
GAME_LO = 0.408                  # mean of the two defences' ranks below this -> "lo"
GAME_HI = 0.592                  # at or above this -> "hi"

QB_HISTORY_GAMES = 24            # quarterback response window (games)
QB_MAX_SEASON_GAP = 2
QB_MIN_ATT = 15                  # a game counts only with this many attempts
QB_HI_RANK = 0.667               # a prior opponent was "blitz-heavy" at or above this
QB_MIN_HI_GAMES = 2
QB_MIN_OTHER_GAMES = 3
QB_SHRINK_GAMES = 4.0            # response is multiplied by n_hi / (n_hi + 4)
RESP_BAD = -0.342                # yards per dropback; at or below -> "bad" (CLA-131 cut)
RESP_GOOD = 0.127                # at or above -> "good" (CLA-131 cut)

FTN_MAX_BLITZERS = 8             # counts above this are charting errors (file has 52, 63)
FTN_MAX_RUSHERS = 11
FTN_MAX_INVALID_SHARE = 0.02     # a game above this share gives nothing to blitz windows
FTN_LEAGUE_BLITZ_PRIOR = 0.27    # same prior as build_nfl_tactical.py:196
FTN_MIN_LEAGUE_DROPBACKS = 2000  # below this the as-of league rate falls back to the prior
FTN_SHRINK_DROPBACKS = 150.0
FTN_QB_SHRINK_BLITZED = 60.0     # response is multiplied by nb / (nb + 60)
FTN_QB_MIN_DROPBACKS = 20        # per split
CHECKDOWN_READS = ("CHK",)

BUCKETS = (None, "lo", "mid", "hi")
RESP_BUCKETS = (None, "bad", "mid", "good")
ALLOWED_FLAGS = (
    "HI_BLITZ", "LO_BLITZ", "HI_PRESSURE", "LO_PRESSURE",
    "HI_BLITZ_BAD_RESPONSE", "HI_BLITZ_GOOD_RESPONSE", "QB_CHANGE",
    "GAME_HI_BLITZ_PAIR", "GAME_LO_BLITZ_PAIR",
    "GAME_HI_PRESSURE_PAIR", "GAME_LO_PRESSURE_PAIR",
)
APPLIES_TO = [
    "qb_pass_yards", "qb_completions", "qb_pass_tds", "qb_interceptions", "qb_rush_yards",
    "rb_receptions", "rb_rec_yards", "wr_te_receptions", "wr_te_rec_yards",
    "def_sacks", "game_total", "alt_spread",
]
FEATURE_KEYS = (
    "def_dbhit_rate_8", "def_dbhit_rate_16", "def_qbhit_rate_8", "def_sack_rate_8",
    "def_games_8", "def_games_16", "def_dropbacks_8", "def_dropbacks_16",
    "def_blitz_rank", "def_blitz_rank_8", "def_pressure_rank",
    "qb_resp_ypd", "qb_resp_sack", "qb_resp_games_hi", "qb_resp_games_other",
    "game_blitz_mean_rank", "game_pressure_mean_rank",
    "ftn_def_blitz_rate_16", "ftn_def_rush5_rate_16", "ftn_blitz_invalid_share",
    "ftn_qb_ypd_vs_blitz", "ftn_qb_sack_vs_blitz", "ftn_qb_chk_shift",
    "ftn_matchup_ypd_shift",
)
REQUIRED_KEYS = (
    "schema_version", "feature_set", "generated_at_utc", "sport", "game_id", "season",
    "week", "gameday", "gametime_et", "kickoff_utc", "pregame", "espn_event_id",
    "kalshi_teams", "away_team", "home_team", "team", "opponent", "home_away", "tier",
    "status", "asof_cutoff_t", "def_last_game_t", "expected_qb_id", "expected_qb_name",
    "expected_qb_last_t", "listed_qb_id", "listed_qb_name", "qb_change", "features",
    "blitz_bucket", "pressure_bucket", "qb_resp_bucket", "game_blitz_bucket",
    "game_pressure_bucket", "flags", "applies_to", "promoted", "action",
    "leg_adjust_pp", "max_stake_change_usd", "notes",
)
KALSHI_CODES = {"JAX": "JAC", "LA": "LAR"}   # nflverse -> Kalshi game-code spelling


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------
def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")


def tcode(season, week):
    """Week code used everywhere for ordering: season * 100 + week."""
    return int(season) * 100 + int(week)


def kalshi_code(team):
    return KALSHI_CODES.get(team, team)


def bucket3(rank):
    """Tercile label of a within-week rank in [0, 1]."""
    if rank is None:
        return None
    if rank < LO_RANK:
        return "lo"
    if rank < HI_RANK:
        return "mid"
    return "hi"


def game_bucket(mean_rank):
    """Label for the mean of the two defences' ranks (tails of the pair distribution)."""
    if mean_rank is None:
        return None
    if mean_rank < GAME_LO:
        return "lo"
    if mean_rank < GAME_HI:
        return "mid"
    return "hi"


def resp_bucket(value):
    if value is None:
        return None
    if value <= RESP_BAD:
        return "bad"
    if value < RESP_GOOD:
        return "mid"
    return "good"


def shrunk_rate(num, den, mu, k):
    """(num + k * mu) / (den + k): k pseudo-observations at the prior rate mu."""
    return (num + k * mu) / (den + k)


def _nth_sunday(year, month, n):
    first_day = date(year, month, 1)
    first_sunday = 1 + (6 - first_day.weekday()) % 7
    return date(year, month, first_sunday + 7 * (n - 1))


def et_utc_offset_hours(day):
    """Hours to add to US Eastern wall time to get UTC (4 in daylight time, else 5)."""
    start = _nth_sunday(day.year, 3, 2)
    end = _nth_sunday(day.year, 11, 1)
    return 4 if start <= day < end else 5


def kickoff_utc(gameday, gametime_et):
    """gameday 'YYYY-MM-DD' and gametime 'HH:MM' (Eastern) -> aware UTC datetime or None."""
    if not gameday or not gametime_et:
        return None
    y, m, d = (int(x) for x in gameday.split("-"))
    hh, mm = (int(x) for x in gametime_et.split(":")[:2])
    wall = datetime(y, m, d, hh, mm, tzinfo=timezone.utc)
    return wall + timedelta(hours=et_utc_offset_hours(date(y, m, d)))


def parse_utc(stamp):
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def iso_utc(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------------------
# Input tables from the nflverse weekly player files (port of CLA-131 programs P1 and P2)
# --------------------------------------------------------------------------------------
def _num(value):
    if value is None or value == "" or value == "NA":
        return 0.0
    try:
        return float(value)
    except ValueError:
        return 0.0


def tables_from_weekly(paths):
    """Return (dtg_rows, qb_rows) from nflverse weekly player CSVs.

    dtg_rows: one row per defence team-game with keys
        g, d (defence), o (offence), s, w, t, qh, sk, dbqh, att, osk
    qb_rows: one row per quarterback-game with keys
        pid, nm, s, w, g, tm, opp, att, cmp, py, sk, car

    A defence-game is emitted when the opposing offence recorded a pass attempt or a
    sack. (The jq original also required one defender with any defensive stat; that is
    true of every real game.)
    """
    agg = {}
    qb_rows = []

    def slot(game_id, defence, offence, season, week):
        key = (game_id, defence)
        if key not in agg:
            agg[key] = {"g": game_id, "d": defence, "o": offence, "s": season, "w": week,
                        "t": tcode(season, week), "qh": 0.0, "sk": 0.0, "dbqh": 0.0,
                        "att": 0.0, "osk": 0.0}
        return agg[key]

    for path in paths:
        with open(path, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                season = int(_num(r.get("season")))
                week = int(_num(r.get("week")))
                game_id = r.get("game_id")
                team = r.get("team")
                opp = r.get("opponent_team")
                qh = _num(r.get("def_qb_hits"))
                dsk = _num(r.get("def_sacks"))
                if qh > 0 or dsk > 0:
                    a = slot(game_id, team, opp, season, week)
                    a["qh"] += qh
                    a["sk"] += dsk
                    if r.get("position_group") == "DB":
                        a["dbqh"] += qh
                att = _num(r.get("attempts"))
                osk = _num(r.get("sacks_suffered"))
                if att > 0 or osk > 0:
                    a = slot(game_id, opp, team, season, week)
                    a["att"] += att
                    a["osk"] += osk
                if r.get("position") == "QB" and att > 0:
                    qb_rows.append({
                        "pid": r.get("player_id"), "nm": r.get("player_display_name"),
                        "s": season, "w": week, "g": game_id, "tm": team, "opp": opp,
                        "att": att, "cmp": _num(r.get("completions")),
                        "py": _num(r.get("passing_yards")), "sk": osk,
                        "car": _num(r.get("carries")),
                    })
    dtg_rows = [a for a in agg.values() if (a["att"] + a["osk"]) > 0]
    dtg_rows.sort(key=lambda a: (a["t"], a["g"], a["d"]))
    return dtg_rows, qb_rows


# --------------------------------------------------------------------------------------
# Tier C: box-score twin (the tier every reported number uses)
# --------------------------------------------------------------------------------------
def _dropbacks(row):
    return row["att"] + row["osk"]


def league_priors(dtg_rows, max_season=PRIOR_MAX_SEASON):
    """Frozen league rates per dropback: (defensive-back QB hits, all QB hits)."""
    rows = [r for r in dtg_rows if r["s"] <= max_season]
    db = sum(_dropbacks(r) for r in rows)
    if db <= 0:
        raise ValueError("no dropbacks in the prior seasons")
    return sum(r["dbqh"] for r in rows) / db, sum(r["qh"] for r in rows) / db


def window_state(prior_rows, lgb, lgp):
    """As-of state of one defence from its earlier games (already filtered and sorted).

    Returns counts always, and the four rates only when at least MIN_GAMES games exist.
    """
    h8 = prior_rows[-WINDOW_GAMES:]
    h16 = prior_rows[-WINDOW_GAMES_LONG:]
    st = {
        "n8": len(h8), "n16": len(h16),
        "db8": sum(_dropbacks(r) for r in h8), "db16": sum(_dropbacks(r) for r in h16),
        "dbqh8": sum(r["dbqh"] for r in h8), "dbqh16": sum(r["dbqh"] for r in h16),
        "qh8": sum(r["qh"] for r in h8), "sk8": sum(r["sk"] for r in h8),
        "last_t": prior_rows[-1]["t"] if prior_rows else None,
        "bz": None, "bz16": None, "pr": None, "dsk": None,
        "bzr": None, "bz16r": None, "prr": None,
    }
    if len(h8) >= MIN_GAMES:
        st["bz"] = shrunk_rate(st["dbqh8"], st["db8"], lgb, SHRINK_DROPBACKS)
        st["bz16"] = shrunk_rate(st["dbqh16"], st["db16"], lgb, SHRINK_DROPBACKS)
        st["pr"] = shrunk_rate(st["qh8"], st["db8"], lgp, SHRINK_DROPBACKS)
        st["dsk"] = st["sk8"] / st["db8"] if st["db8"] > 0 else None
    return st


def add_ranks(states):
    """Within-week ranks among the rated defences playing that week (in place).

    rank = (number of defences with a strictly lower value) / (n - 1), so 0 is the
    lowest and 1 the highest. No rank when fewer than MIN_TEAMS_FOR_RANK are rated.
    """
    rated = [s for s in states if s.get("bz") is not None]
    n = len(rated)
    if n < MIN_TEAMS_FOR_RANK:
        return
    for s in rated:
        s["bzr"] = sum(1 for v in rated if v["bz"] < s["bz"]) / (n - 1)
        s["bz16r"] = sum(1 for v in rated if v["bz16"] < s["bz16"]) / (n - 1)
        s["prr"] = sum(1 for v in rated if v["pr"] < s["pr"]) / (n - 1)


def prior_games(def_rows_sorted, cutoff_t, season):
    """Rows of one defence strictly before cutoff_t and at most one season back."""
    return [r for r in def_rows_sorted
            if r["t"] < cutoff_t and season - r["s"] <= MAX_SEASON_GAP]


def build_twin_history(dtg_rows, lgb, lgp):
    """As-of state for every historical game: {(game_id, offence): state}.

    Each state is computed only from the defence's games before that game, and ranked
    against the other defences playing in the same week. Used for backtests and to tag
    each of a quarterback's earlier opponents as blitz-heavy or not.
    """
    by_def = defaultdict(list)
    for r in dtg_rows:
        by_def[r["d"]].append(r)
    out = {}
    by_week = defaultdict(list)
    for defence, rows in by_def.items():
        rows.sort(key=lambda r: r["t"])
        for cur in rows:
            st = window_state(prior_games(rows, cur["t"], cur["s"]), lgb, lgp)
            st.update({"g": cur["g"], "d": defence, "o": cur["o"], "s": cur["s"],
                       "w": cur["w"], "t": cur["t"]})
            out[(cur["g"], cur["o"])] = st
            by_week[cur["t"]].append(st)
    for states in by_week.values():
        add_ranks(states)
    return out


def expected_qb(qb_rows, team, cutoff_t):
    """Primary passer of the team's most recent game before cutoff_t, or None."""
    rows = [r for r in qb_rows
            if r["tm"] == team and r["att"] > 0 and tcode(r["s"], r["w"]) < cutoff_t]
    if not rows:
        return None
    last_t = max(tcode(r["s"], r["w"]) for r in rows)
    cands = [r for r in rows if tcode(r["s"], r["w"]) == last_t]
    return max(cands, key=lambda r: (r["att"], r.get("py", 0), str(r.get("pid"))))


def qb_response_twin(qb_games, cutoff_t, season, rank_lookup):
    """Whole-game quarterback response to blitz-heavy opponents (box-twin tier).

    qb_games: this quarterback's game rows. rank_lookup: {(game_id, team): opponent's
    16-game blitz rank as known before that game}. Returns yards per dropback and sack
    rate against blitz-heavy opponents minus the same against everyone else, shrunk by
    n_hi / (n_hi + QB_SHRINK_GAMES). None when the history is too thin.
    """
    hist = [r for r in qb_games
            if tcode(r["s"], r["w"]) < cutoff_t
            and season - r["s"] <= QB_MAX_SEASON_GAP
            and r["att"] >= QB_MIN_ATT]
    hist.sort(key=lambda r: tcode(r["s"], r["w"]))
    hist = hist[-QB_HISTORY_GAMES:]
    tagged = [(r, rank_lookup.get((r["g"], r["tm"]))) for r in hist]
    tagged = [(r, k) for r, k in tagged if k is not None]
    hi = [r for r, k in tagged if k >= QB_HI_RANK]
    other = [r for r, k in tagged if k < QB_HI_RANK]
    out = {"nh": len(hi), "nl": len(other), "r_ypd": None, "r_sk": None}
    if len(hi) >= QB_MIN_HI_GAMES and len(other) >= QB_MIN_OTHER_GAMES:
        db_hi = sum(r["att"] + r["sk"] for r in hi)
        db_ot = sum(r["att"] + r["sk"] for r in other)
        if db_hi > 0 and db_ot > 0:
            shrink = len(hi) / (len(hi) + QB_SHRINK_GAMES)
            out["r_ypd"] = shrink * (sum(r["py"] for r in hi) / db_hi
                                     - sum(r["py"] for r in other) / db_ot)
            out["r_sk"] = shrink * (sum(r["sk"] for r in hi) / db_hi
                                    - sum(r["sk"] for r in other) / db_ot)
    return out


# --------------------------------------------------------------------------------------
# Tier A / B: charted blitz (FTN) or five-plus rushers. Tested on synthetic fixtures only.
# --------------------------------------------------------------------------------------
def sanitize_ftn(play):
    """Classify one charted dropback.

    Returns (state, blitz, rush5) with state one of
      'ok'           counts usable; blitz and rush5 are 0 or 1
      'missing'      a count is absent (play not charted)
      'invalid'      a count is outside the plausible range (the 2026 file has 52 and 63)
      'inconsistent' more blitzers than pass rushers
    Bad counts are dropped, never clipped: a clipped 52 would be scored as a blitz.
    """
    raw_b = play.get("n_blitzers")
    raw_r = play.get("n_pass_rushers")
    if raw_b is None or raw_r is None or raw_b == "" or raw_r == "":
        return ("missing", None, None)
    try:
        nb = float(raw_b)
        nr = float(raw_r)
    except (TypeError, ValueError):
        return ("missing", None, None)
    if nb != nb or nr != nr:          # NaN
        return ("missing", None, None)
    if not (0 <= nb <= FTN_MAX_BLITZERS and 0 <= nr <= FTN_MAX_RUSHERS):
        return ("invalid", None, None)
    if nb > nr:
        return ("inconsistent", None, None)
    return ("ok", 1 if nb >= 1 else 0, 1 if nr >= 5 else 0)


def ftn_game_table(plays):
    """One row per (game, defence) from charted dropbacks.

    plays: dict rows with game_id, season, week, defteam, posteam, n_blitzers,
    n_pass_rushers. A game whose share of 'invalid' rows exceeds FTN_MAX_INVALID_SHARE is
    marked dropped and contributes nothing to any blitz window.
    """
    agg = {}
    for p in plays:
        key = (p["game_id"], p["defteam"])
        a = agg.get(key)
        if a is None:
            a = {"game_id": p["game_id"], "defteam": p["defteam"], "posteam": p["posteam"],
                 "season": int(p["season"]), "week": int(p["week"]),
                 "t": tcode(p["season"], p["week"]),
                 "dropbacks": 0, "valid": 0, "blitz": 0, "rush5": 0,
                 "invalid": 0, "inconsistent": 0, "missing": 0}
            agg[key] = a
        a["dropbacks"] += 1
        state, blitz, rush5 = sanitize_ftn(p)
        if state == "ok":
            a["valid"] += 1
            a["blitz"] += blitz
            a["rush5"] += rush5
        else:
            a[state] += 1
    out = []
    for a in agg.values():
        a["invalid_share"] = a["invalid"] / a["dropbacks"] if a["dropbacks"] else 0.0
        a["dropped"] = a["invalid_share"] > FTN_MAX_INVALID_SHARE
        out.append(a)
    out.sort(key=lambda a: (a["t"], a["game_id"], a["defteam"]))
    return out


def ftn_league_rate(game_rows, cutoff_t, field="blitz", fallback=FTN_LEAGUE_BLITZ_PRIOR):
    """League rate from every clean game strictly before cutoff_t; fallback when thin."""
    num = 0
    den = 0
    for g in game_rows:
        if g["t"] < cutoff_t and not g["dropped"]:
            num += g[field]
            den += g["valid"]
    if den < FTN_MIN_LEAGUE_DROPBACKS:
        return fallback
    return num / den


def ftn_defence_asof(game_rows, defteam, cutoff_t, season, mu, field="blitz"):
    """Shrunk blitz (or five-plus rusher) rate of one defence before cutoff_t."""
    prior = [g for g in game_rows
             if g["defteam"] == defteam and g["t"] < cutoff_t
             and season - g["season"] <= MAX_SEASON_GAP]
    prior.sort(key=lambda g: g["t"])
    h8 = prior[-WINDOW_GAMES:]
    h16 = prior[-WINDOW_GAMES_LONG:]
    out = {"games_8": len(h8), "games_16": len(h16), "rate_8": None, "rate_16": None,
           "valid_8": 0, "valid_16": 0, "invalid_share_16": None, "dropped_games_16": 0}
    if len(h8) < MIN_GAMES or mu is None:
        return out

    def rate(window):
        clean = [g for g in window if not g["dropped"]]
        den = sum(g["valid"] for g in clean)
        num = sum(g[field] for g in clean)
        return shrunk_rate(num, den, mu, FTN_SHRINK_DROPBACKS), den

    out["rate_8"], out["valid_8"] = rate(h8)
    out["rate_16"], out["valid_16"] = rate(h16)
    total = sum(g["dropbacks"] for g in h16)
    out["invalid_share_16"] = sum(g["invalid"] for g in h16) / total if total else None
    out["dropped_games_16"] = sum(1 for g in h16 if g["dropped"])
    return out


def ftn_qb_response(plays, passer_id, cutoff_t, season):
    """Play-level quarterback splits: blitzed dropbacks minus the rest, shrunk.

    plays need passer_id, game_id, season, week, n_blitzers, n_pass_rushers,
    yards_gained, sack, read_thrown, is_screen_pass, qb_scramble. Only 'ok' plays from
    the quarterback's last QB_HISTORY_GAMES games before cutoff_t are used.
    """
    mine = [p for p in plays
            if p.get("passer_id") == passer_id
            and tcode(p["season"], p["week"]) < cutoff_t
            and season - int(p["season"]) <= QB_MAX_SEASON_GAP]
    games = sorted({(tcode(p["season"], p["week"]), p["game_id"]) for p in mine})
    keep = {g for _, g in games[-QB_HISTORY_GAMES:]}

    def blank():
        return {"n": 0, "yards": 0.0, "sacks": 0.0, "chk": 0.0, "scr": 0.0}

    b, o = blank(), blank()
    for p in mine:
        if p["game_id"] not in keep:
            continue
        state, blitz, _ = sanitize_ftn(p)
        if state != "ok":
            continue
        tgt = b if blitz else o
        tgt["n"] += 1
        tgt["yards"] += _num(p.get("yards_gained"))
        tgt["sacks"] += _num(p.get("sack"))
        is_chk = p.get("read_thrown") in CHECKDOWN_READS or _num(p.get("is_screen_pass")) > 0
        tgt["chk"] += 1.0 if is_chk else 0.0
        tgt["scr"] += _num(p.get("qb_scramble"))
    out = {"blitzed_dropbacks": b["n"], "other_dropbacks": o["n"],
           "ypd_vs_blitz": None, "sack_vs_blitz": None, "chk_shift": None,
           "scramble_vs_blitz": None}
    if b["n"] < FTN_QB_MIN_DROPBACKS or o["n"] < FTN_QB_MIN_DROPBACKS:
        return out
    shrink = b["n"] / (b["n"] + FTN_QB_SHRINK_BLITZED)
    out["ypd_vs_blitz"] = shrink * (b["yards"] / b["n"] - o["yards"] / o["n"])
    out["sack_vs_blitz"] = shrink * (b["sacks"] / b["n"] - o["sacks"] / o["n"])
    out["chk_shift"] = shrink * (b["chk"] / b["n"] - o["chk"] / o["n"])
    out["scramble_vs_blitz"] = shrink * (b["scr"] / b["n"] - o["scr"] / o["n"])
    return out


def matchup_ypd_shift(def_blitz_rate, league_blitz_rate, qb_ypd_vs_blitz):
    """Expected change in yards per dropback from facing more or fewer blitzes than
    average: (defence rate - league rate) * (quarterback's blitz-minus-rest split)."""
    if def_blitz_rate is None or league_blitz_rate is None or qb_ypd_vs_blitz is None:
        return None
    return (def_blitz_rate - league_blitz_rate) * qb_ypd_vs_blitz


# --------------------------------------------------------------------------------------
# Shadow rows
# --------------------------------------------------------------------------------------
def make_flags(blitz_b, pressure_b, resp_b, qb_change, game_blitz_b, game_pressure_b):
    flags = []
    if blitz_b == "hi":
        flags.append("HI_BLITZ")
    elif blitz_b == "lo":
        flags.append("LO_BLITZ")
    if pressure_b == "hi":
        flags.append("HI_PRESSURE")
    elif pressure_b == "lo":
        flags.append("LO_PRESSURE")
    if blitz_b == "hi" and resp_b == "bad":
        flags.append("HI_BLITZ_BAD_RESPONSE")
    if blitz_b == "hi" and resp_b == "good":
        flags.append("HI_BLITZ_GOOD_RESPONSE")
    if qb_change:
        flags.append("QB_CHANGE")
    if game_blitz_b == "hi":
        flags.append("GAME_HI_BLITZ_PAIR")
    elif game_blitz_b == "lo":
        flags.append("GAME_LO_BLITZ_PAIR")
    if game_pressure_b == "hi":
        flags.append("GAME_HI_PRESSURE_PAIR")
    elif game_pressure_b == "lo":
        flags.append("GAME_LO_PRESSURE_PAIR")
    return flags


def make_shadow_row(game, team, opponent, home_away, def_state, qb, resp, listed_id,
                    listed_name, game_blitz_mean, game_pressure_mean, generated_at_utc,
                    cutoff_t, ftn=None):
    """Assemble one shadow row. `ftn` is an optional dict of charted features."""
    ko = kickoff_utc(game.get("gameday"), game.get("gametime_et"))
    now = parse_utc(generated_at_utc)
    eq_id = qb["pid"] if qb else None
    qb_change = bool(listed_id) and eq_id is not None and listed_id != eq_id
    r_ypd = None if qb_change else resp.get("r_ypd")
    r_sk = None if qb_change else resp.get("r_sk")
    blitz_b = bucket3(def_state.get("bz16r"))
    pressure_b = bucket3(def_state.get("prr"))
    resp_b = resp_bucket(r_ypd)
    gbb = game_bucket(game_blitz_mean)
    gpb = game_bucket(game_pressure_mean)
    ftn = ftn or {}
    features = {
        "def_dbhit_rate_8": def_state.get("bz"),
        "def_dbhit_rate_16": def_state.get("bz16"),
        "def_qbhit_rate_8": def_state.get("pr"),
        "def_sack_rate_8": def_state.get("dsk"),
        "def_games_8": def_state.get("n8"),
        "def_games_16": def_state.get("n16"),
        "def_dropbacks_8": def_state.get("db8"),
        "def_dropbacks_16": def_state.get("db16"),
        "def_blitz_rank": def_state.get("bz16r"),
        "def_blitz_rank_8": def_state.get("bzr"),
        "def_pressure_rank": def_state.get("prr"),
        "qb_resp_ypd": r_ypd,
        "qb_resp_sack": r_sk,
        "qb_resp_games_hi": resp.get("nh"),
        "qb_resp_games_other": resp.get("nl"),
        "game_blitz_mean_rank": game_blitz_mean,
        "game_pressure_mean_rank": game_pressure_mean,
        "ftn_def_blitz_rate_16": ftn.get("def_blitz_rate_16"),
        "ftn_def_rush5_rate_16": ftn.get("def_rush5_rate_16"),
        "ftn_blitz_invalid_share": ftn.get("blitz_invalid_share"),
        "ftn_qb_ypd_vs_blitz": ftn.get("qb_ypd_vs_blitz"),
        "ftn_qb_sack_vs_blitz": ftn.get("qb_sack_vs_blitz"),
        "ftn_qb_chk_shift": ftn.get("qb_chk_shift"),
        "ftn_matchup_ypd_shift": ftn.get("matchup_ypd_shift"),
    }
    has_ftn = ftn.get("def_blitz_rate_16") is not None
    if def_state.get("bz16r") is None and not has_ftn:
        status = "NO_HISTORY"
    else:
        status = "OK_FTN" if has_ftn else "OK_TWIN"
    return {
        "schema_version": SCHEMA_VERSION,
        "feature_set": FEATURE_SET,
        "generated_at_utc": generated_at_utc,
        "sport": "NFL",
        "game_id": game["g"],
        "season": game["s"],
        "week": game["w"],
        "gameday": game.get("gameday"),
        "gametime_et": game.get("gametime_et"),
        "kickoff_utc": iso_utc(ko) if ko else None,
        "pregame": bool(ko and ko > now),
        "espn_event_id": game.get("espn"),
        "kalshi_teams": kalshi_code(game["away"]) + kalshi_code(game["home"]),
        "away_team": game["away"],
        "home_team": game["home"],
        "team": team,
        "opponent": opponent,
        "home_away": home_away,
        "tier": "ftn" if has_ftn else "box_twin",
        "status": status,
        "asof_cutoff_t": cutoff_t,
        "def_last_game_t": def_state.get("last_t"),
        "expected_qb_id": eq_id,
        "expected_qb_name": qb.get("nm") if qb else None,
        "expected_qb_last_t": tcode(qb["s"], qb["w"]) if qb else None,
        "listed_qb_id": listed_id or None,
        "listed_qb_name": listed_name or None,
        "qb_change": qb_change,
        "features": features,
        "blitz_bucket": blitz_b,
        "pressure_bucket": pressure_b,
        "qb_resp_bucket": resp_b,
        "game_blitz_bucket": gbb,
        "game_pressure_bucket": gpb,
        "flags": make_flags(blitz_b, pressure_b, resp_b, qb_change, gbb, gpb),
        "applies_to": list(APPLIES_TO),
        "promoted": PROMOTED,
        "action": "NONE",
        "leg_adjust_pp": 0.0,
        "max_stake_change_usd": 0.0,
        "notes": "shadow only; box twin is not a charted blitz rate",
    }


def build_week(dtg_rows, qb_rows, sched_rows, season, week, generated_at_utc, history=None):
    """Shadow rows (two per game) for one scheduled week, from data before that week."""
    cutoff = tcode(season, week)
    lgb, lgp = league_priors(dtg_rows)
    if history is None:
        history = build_twin_history(dtg_rows, lgb, lgp)
    rank_lookup = {k: v["bz16r"] for k, v in history.items() if v.get("bz16r") is not None}
    games = [g for g in sched_rows if g["s"] == season and g["w"] == week]
    by_def = defaultdict(list)
    for r in dtg_rows:
        by_def[r["d"]].append(r)
    states = {}
    for g in games:
        for team in (g["away"], g["home"]):
            if team not in states:
                rows = sorted(by_def.get(team, []), key=lambda r: r["t"])
                states[team] = window_state(prior_games(rows, cutoff, season), lgb, lgp)
    add_ranks(list(states.values()))
    qb_by_pid = defaultdict(list)
    for r in qb_rows:
        qb_by_pid[r["pid"]].append(r)
    out = []
    for g in games:
        s_home, s_away = states[g["home"]], states[g["away"]]
        both = s_home.get("bz16r") is not None and s_away.get("bz16r") is not None
        gb = (s_home["bz16r"] + s_away["bz16r"]) / 2 if both else None
        gp = (s_home["prr"] + s_away["prr"]) / 2 if both else None
        sides = (
            (g["away"], g["home"], "away", g.get("away_qb_id"), g.get("away_qb_name")),
            (g["home"], g["away"], "home", g.get("home_qb_id"), g.get("home_qb_name")),
        )
        for team, opp, ha, listed_id, listed_name in sides:
            qb = expected_qb(qb_rows, team, cutoff)
            if qb:
                resp = qb_response_twin(qb_by_pid[qb["pid"]], cutoff, season, rank_lookup)
            else:
                resp = {"nh": 0, "nl": 0, "r_ypd": None, "r_sk": None}
            out.append(make_shadow_row(g, team, opp, ha, states[opp], qb, resp, listed_id,
                                       listed_name, gb, gp, generated_at_utc, cutoff))
    return out


def validate_shadow_row(row):
    """Return a list of problems; an empty list means the row honours the contract."""
    errs = ["missing " + k for k in REQUIRED_KEYS if k not in row]
    if errs:
        return errs
    if row["schema_version"] != SCHEMA_VERSION:
        errs.append("schema_version")
    if row["sport"] != "NFL":
        errs.append("sport must be NFL")
    if row["promoted"] is not False:
        errs.append("promoted must be false")
    if row["action"] != "NONE":
        errs.append("action must be NONE")
    if row["leg_adjust_pp"] != 0:
        errs.append("leg_adjust_pp must be 0")
    if row["max_stake_change_usd"] != 0:
        errs.append("max_stake_change_usd must be 0 dollars")
    if row["tier"] not in ("box_twin", "ftn", "rush5"):
        errs.append("tier")
    if row["status"] not in ("OK_TWIN", "OK_FTN", "NO_HISTORY"):
        errs.append("status")
    for key in ("blitz_bucket", "pressure_bucket", "game_blitz_bucket", "game_pressure_bucket"):
        if row[key] not in BUCKETS:
            errs.append(key)
    if row["qb_resp_bucket"] not in RESP_BUCKETS:
        errs.append("qb_resp_bucket")
    if not isinstance(row["features"], dict):
        errs.append("features must be an object")
        return errs
    for key in FEATURE_KEYS:
        if key not in row["features"]:
            errs.append("features." + key)
    if any(f not in ALLOWED_FLAGS for f in row["flags"]):
        errs.append("unknown flag")
    if ("HI_BLITZ" in row["flags"]) != (row["blitz_bucket"] == "hi"):
        errs.append("HI_BLITZ flag disagrees with blitz_bucket")
    if ("LO_BLITZ" in row["flags"]) != (row["blitz_bucket"] == "lo"):
        errs.append("LO_BLITZ flag disagrees with blitz_bucket")
    if ("QB_CHANGE" in row["flags"]) != bool(row["qb_change"]):
        errs.append("QB_CHANGE flag disagrees with qb_change")
    if row["qb_change"] and row["features"].get("qb_resp_ypd") is not None:
        errs.append("response must be null when the listed quarterback changed")
    if row["status"] == "NO_HISTORY" and row["blitz_bucket"] is not None:
        errs.append("NO_HISTORY row carries a bucket")
    if row["team"] not in (row["away_team"], row["home_team"]):
        errs.append("team not in game")
    return errs


# --------------------------------------------------------------------------------------
# Consumer helpers (what the parlay builder, the Dabble builder and the audit would call)
# --------------------------------------------------------------------------------------
def leg_family(series):
    """Map a Kalshi series to a leg family. *PROT series map like their base series."""
    base = series[:-4] if series.endswith("PROT") else series
    if base.startswith("KXNFLPASS"):
        return "qb"
    if base.startswith("KXNFLREC"):
        return "recv"
    if base.startswith("KXNFLRSH"):
        return "rush"
    if base.startswith("KXNFLTD") or base in ("KXNFLANYTD", "KXNFL2TD", "KXNFLFIRSTTD"):
        return "td"
    return "game"


def parse_kalshi_leg(ticker):
    """'KXNFLRECYDSPROT-26DEC27SFKC-SFGKITTLE85-40' -> (series, 'SFKC', 'SFGKITTLE85')."""
    parts = ticker.split("-")
    series = parts[0]
    code = parts[1][7:] if len(parts) > 1 and len(parts[1]) > 7 else ""
    seg = parts[2] if len(parts) > 2 else ""
    return series, code, seg


def rows_for_leg(rows, ticker):
    """Return (team_row_or_None, game_rows) for a Kalshi leg ticker.

    Player and team legs get the row of the leg's own team (features describe the
    defence that team faces). Totals have no team: use the game-level buckets, which
    are identical on both rows of the game.
    """
    _, code, seg = parse_kalshi_leg(ticker)
    game_rows = [r for r in rows if r["kalshi_teams"] == code]
    for r in game_rows:
        if seg.startswith(kalshi_code(r["team"])):
            return r, game_rows
    return None, game_rows


def audit_context(rows, ticker):
    """Context dict for the pre-bet audit receipt. Never a status above INFO."""
    series, _, _ = parse_kalshi_leg(ticker)
    team_row, game_rows = rows_for_leg(rows, ticker)
    row = team_row or (game_rows[0] if game_rows else None)
    if row is None or not row.get("pregame"):
        return {"feed": FEATURE_SET, "status": "NO_ROW", "action": "NONE"}
    return {
        "feed": FEATURE_SET,
        "status": "INFO",
        "action": "NONE",
        "leg_family": leg_family(series),
        "tier": row["tier"],
        "team": team_row["team"] if team_row else None,
        "opponent": team_row["opponent"] if team_row else None,
        "blitz_bucket": team_row["blitz_bucket"] if team_row else None,
        "pressure_bucket": team_row["pressure_bucket"] if team_row else None,
        "qb_resp_bucket": team_row["qb_resp_bucket"] if team_row else None,
        "game_blitz_bucket": row["game_blitz_bucket"],
        "game_pressure_bucket": row["game_pressure_bucket"],
        "flags": list(team_row["flags"]) if team_row else
                 [f for f in row["flags"] if f.startswith("GAME_")],
        "leg_adjust_pp": 0.0,
        "max_stake_change_usd": 0.0,
    }


# --------------------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build-week", help="write shadow rows for one scheduled week")
    b.add_argument("--dtg", help="defence team-game JSONL (CLA-131 dtg.jsonl)")
    b.add_argument("--qb", help="quarterback game JSONL (qb_pg.jsonl)")
    b.add_argument("--weekly", nargs="*", help="nflverse weekly CSVs (instead of --dtg/--qb)")
    b.add_argument("--sched", required=True, help="schedule JSONL (sched221.jsonl)")
    b.add_argument("--season", type=int, required=True)
    b.add_argument("--week", type=int, required=True)
    b.add_argument("--generated-at", required=True, help="UTC, e.g. 2026-12-27T13:36:00Z")
    b.add_argument("--out", required=True)
    v = sub.add_parser("validate", help="check a shadow file against the contract")
    v.add_argument("--rows", required=True)
    args = ap.parse_args(argv)

    if args.cmd == "build-week":
        if args.weekly:
            dtg_rows, qb_rows = tables_from_weekly(args.weekly)
        elif args.dtg and args.qb:
            dtg_rows, qb_rows = read_jsonl(args.dtg), read_jsonl(args.qb)
        else:
            ap.error("give --weekly, or both --dtg and --qb")
        rows = build_week(dtg_rows, qb_rows, read_jsonl(args.sched), args.season,
                          args.week, args.generated_at)
        bad = [(r["game_id"], r["team"], validate_shadow_row(r)) for r in rows]
        bad = [x for x in bad if x[2]]
        if bad:
            print("refusing to write: %d invalid rows, first %r" % (len(bad), bad[0]),
                  file=sys.stderr)
            return 2
        write_jsonl(args.out, rows)
        print("wrote %d shadow rows (%d pregame) to %s"
              % (len(rows), sum(1 for r in rows if r["pregame"]), args.out))
        return 0

    rows = read_jsonl(args.rows)
    problems = 0
    for r in rows:
        errs = validate_shadow_row(r)
        if errs:
            problems += 1
            print(r.get("game_id"), r.get("team"), errs)
    print("%d rows, %d with problems" % (len(rows), problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
