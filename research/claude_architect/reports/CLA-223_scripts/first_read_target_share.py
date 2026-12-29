#!/usr/bin/env python3
"""CLA-223 / catalog NFL-07: first-read target share. Shadow prototype, Python reference port.

Research only. Reads JSONL extracts and writes a shadow JSONL file. No database, no
network, no order, RFQ or trading call anywhere in this module. PROMOTED is a constant.

IMPORTANT: this file was NOT executed in the authoring session. The parallel runner
refused every python3 call, so the implementation that actually ran is the set of jq
programs in README.md. This module is a line-for-line port of those programs, and the
golden values in test_first_read_target_share.py are the numbers the jq programs
printed. Run the tests before relying on this port.

Three information tiers
    charted    FTN `read_thrown` joined to play-by-play targets (file not readable in
               this repo today; contract in the report, section 6)
    twin_only  box-score stand-ins from the nflverse weekly player file
    none       fewer than MIN_WINDOW_GAMES usable games

Input row shapes (all JSONL)
    pg rows     {pid, nm, pos, s, w, st, g, tm, tgt, ray}   one per player-game
                (reports/CLA-066_scripts/pg.jsonl)
    sched rows  {g, s, w, gameday, gametime_et, away, home, final}
    roster rows {pid, tm, status}                            latest weekly roster
    panel rows  reports/CLA-133_scripts/fr.jsonl             for the band table
    target rows {g, s, w, tm, receiver_id, pos, read_thrown, is_screen_pass}
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

try:  # Python 3.9+
    from zoneinfo import ZoneInfo

    _ET = ZoneInfo("America/New_York")
except Exception:  # pragma: no cover - fallback is standard time only
    _ET = None

# --------------------------------------------------------------------------- constants
SCHEMA_VERSION = "cla223.nfl07.v1"
FEATURE_SET = "nfl07_first_read_target_share"
PROMOTED = False  # never flipped by code; see report section 8

WINDOW_GAMES = 8  # player's last 8 regular-season games, this or the previous season
MIN_WINDOW_GAMES = 4
PANEL_MIN_LAST4_TARGETS = 3.0  # CLA-081 eligibility: last-four average of 3+ targets
BAND_CUTS = (0.10, 0.13, 0.16, 0.19, 0.22, 0.26)  # 8-game target share -> bands 0..6
K_SHRINK = 30  # pseudo-rows toward the position rate
RUNGS = {"recy": (15, 25, 40, 50, 75, 100, 125), "rec": (2, 3, 4, 5, 6, 8, 10)}

ALPHA_POOL_SHARE = 0.274  # share of the WR+TE target pool (panel 75th percentile)
ALPHA_LEAD = 0.5  # led the team in targets in half the window games
THIN_SHARE = 0.10  # panel 10th percentile of target share
VOLATILE_CV = 0.484  # SD / mean of single-game share (panel 75th percentile)
FADING_TREND = -0.043  # last-3 share minus 8-game share (panel 10th percentile)
RISING_TREND = 0.05  # panel 90th percentile
DEEP_ROLE_AYS = 0.30  # WR share of WR+TE air yards (threshold from CLA-133)

MIN_CHARTED_TEAM_FR = 60  # team first-read targets needed in the window
MIN_CHARTED_COVERAGE = 0.90  # share of the player's window targets with a read label

READ_CLASSES = {"1": "fr", "2": "r2", "CHK": "chk", "SD": "sd", "DES": "des"}
KALSHI_CODES = {"JAX": "JAC", "LA": "LAR"}

FEATURE_KEYS = (
    "fr_share", "fr_rate", "fr_targets", "team_fr_targets", "read2_share",
    "checkdown_share", "designed_share", "scramble_share", "fr_per_route",
    "charted_coverage", "ts", "fra_twin", "ays", "lead", "ts3", "ts_trend", "ts_cv",
    "ts_min", "team_rb_share", "last4_targets_avg", "ts_band",
)
P_TWIN_KEYS = (
    "rec2_yes", "rec3_yes", "rec4_yes", "recy15_yes", "recy25_yes", "recy40_yes",
    "rec6_no", "rec8_no", "recy75_no", "recy100_no",
)
SHADOW_KEYS = (
    "schema_version", "feature_set", "mode", "generated_at_utc", "sport", "game_id",
    "season", "week", "gameday", "kickoff_et", "kickoff_utc", "espn_event_id",
    "kalshi_teams", "team", "opponent", "home_away", "player_id", "player_name",
    "player_key", "position", "roster_status", "status", "first_read_tier",
    "asof_through_week_code", "window_games", "window_targets", "window_team_targets",
    "features", "p_twin", "p_twin_cell_n", "flags", "applies_to", "promoted", "action",
    "leg_adjust_pp", "max_stake_change_usd", "notes",
)
ALLOWED_STATUS = {"OK_CHARTED", "OK_TWIN_ONLY", "OUT_OF_PANEL", "NO_HISTORY"}
ALLOWED_TIER = {"charted", "twin_only", "none"}
ALLOWED_FLAGS = {
    "FR_TWIN_ALPHA", "FR_TWIN_THIN_SHARE", "FR_TWIN_VOLATILE", "FR_TWIN_FADING",
    "FR_TWIN_RISING", "FR_TWIN_DEEP_ROLE", "FR_TWIN_SHORT_WINDOW", "ROSTER_NOT_ACTIVE",
    "FR_CHARTED_ALPHA", "FR_CHARTED_SECONDARY",
}
APPLIES_TO = ["wr_te_receptions", "wr_te_receiving_yards"]
NOTES = "shadow only; twin is a box-score stand-in, not a charted first read"


# --------------------------------------------------------------------------- primitives
def r4(x):
    """Round to 4 decimals the way jq does (half away from zero). None passes through."""
    if x is None:
        return None
    v = x * 10000.0
    return math.copysign(math.floor(abs(v) + 0.5), v) / 10000.0


def week_code(season, week):
    return int(season) * 100 + int(week)


def band(ts, cuts=BAND_CUTS):
    """Band index = number of cuts at or below the share (0.0999 -> 0, 0.10 -> 1, 0.26 -> 6)."""
    return sum(1 for c in cuts if c <= ts)


def _truthy(v):
    return v in (1, 1.0, True, "1", "1.0", "true", "TRUE", "True")


def read_class(read_thrown, is_screen_pass=0):
    """Classify one charted target. A screen is 'des' whatever the read label says."""
    if _truthy(is_screen_pass):
        return "des"
    key = "" if read_thrown is None else str(read_thrown).strip().upper()
    if key.endswith(".0"):
        key = key[:-2]
    return READ_CLASSES.get(key, "unk")


def player_key(name):
    """Lower-case letters only. Suffixes such as 'jr' are kept."""
    return "".join(ch for ch in (name or "").lower() if "a" <= ch <= "z")


def kickoff_utc(gameday, gametime_et):
    """Schedule date and Eastern clock time -> aware UTC datetime."""
    naive = datetime.strptime(f"{gameday} {gametime_et}", "%Y-%m-%d %H:%M")
    if _ET is not None:
        return naive.replace(tzinfo=_ET).astimezone(timezone.utc)
    return (naive + timedelta(hours=5)).replace(tzinfo=timezone.utc)


def _iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- tables
def team_game_totals(pg_rows):
    """(game, team) -> all targets, WR+TE targets, RB targets, WR+TE air yards, max targets."""
    tot = {}
    for r in pg_rows:
        d = tot.setdefault((r["g"], r["tm"]), {"at": 0, "wt": 0, "rb": 0, "ay": 0, "mx": 0})
        tgt = r.get("tgt") or 0
        d["at"] += tgt
        d["mx"] = max(d["mx"], tgt)
        if r.get("pos") in ("WR", "TE"):
            d["wt"] += tgt
            d["ay"] += r.get("ray") or 0
        elif r.get("pos") == "RB":
            d["rb"] += tgt
    return tot


def player_histories(pg_rows):
    """pid -> WR/TE rows sorted by week code."""
    hist = defaultdict(list)
    for r in pg_rows:
        if r.get("pos") in ("WR", "TE"):
            hist[r["pid"]].append({
                "t": week_code(r["s"], r["w"]), "s": int(r["s"]), "g": r["g"], "tm": r["tm"],
                "tgt": r.get("tgt") or 0, "ray": r.get("ray") or 0,
                "nm": r.get("nm"), "pos": r["pos"],
            })
    for rows in hist.values():
        rows.sort(key=lambda x: x["t"])
    return dict(hist)


def team_game_lists(pg_rows):
    """team -> [{t, g}] sorted by week code, one entry per week."""
    seen = defaultdict(dict)
    for r in pg_rows:
        seen[r["tm"]].setdefault(week_code(r["s"], r["w"]), r["g"])
    return {tm: [{"t": t, "g": g} for t, g in sorted(d.items())] for tm, d in seen.items()}


# --------------------------------------------------------------------------- twin tier
def twin_window(history, totals, t, season):
    """Rows strictly before week code t, this or the previous season, last WINDOW_GAMES."""
    prior = [r for r in history if r["t"] < t and r["s"] >= season - 1][-WINDOW_GAMES:]
    win = []
    for r in prior:
        tg = totals.get((r["g"], r["tm"]))
        if tg and tg["at"] > 0 and tg["wt"] > 0:
            win.append((r, tg))
    return win


def twin_features(win):
    """Box-score twins for one window. Returns (n, player targets, team targets, dict or None)."""
    n = len(win)
    pt = sum(r["tgt"] for r, _ in win)
    team_t = sum(tg["at"] for _, tg in win)
    pool = sum(tg["wt"] for _, tg in win)
    air = sum(tg["ay"] for _, tg in win)
    if n < MIN_WINDOW_GAMES or team_t <= 0 or pool <= 0:
        return n, pt, team_t, None
    shares = [r["tgt"] / tg["at"] for r, tg in win]
    mean = sum(shares) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in shares) / n)
    h3, h4 = win[-3:], win[-4:]
    tw = {
        "ts": pt / team_t,
        "fra": pt / pool,
        "ays": (sum(r["ray"] for r, _ in win) / air) if air > 0 else None,
        "rbsh": sum(tg["rb"] for _, tg in win) / team_t,
        "tsmin": min(shares),
        "tssd": sd,
        "lead": sum(1 for r, tg in win if r["tgt"] == tg["mx"]) / n,
        "ts3": sum(r["tgt"] for r, _ in h3) / sum(tg["at"] for _, tg in h3),
        "l4": sum(r["tgt"] for r, _ in h4) / 4.0,
    }
    return n, pt, team_t, tw


def twin_flags(tw, pos, n):
    if tw is None:
        return []
    flags = []
    trend = tw["ts3"] - tw["ts"]
    if tw["fra"] >= ALPHA_POOL_SHARE and tw["lead"] >= ALPHA_LEAD:
        flags.append("FR_TWIN_ALPHA")
    if tw["ts"] < THIN_SHARE:
        flags.append("FR_TWIN_THIN_SHARE")
    if tw["tssd"] / (tw["ts"] + 0.0001) >= VOLATILE_CV:
        flags.append("FR_TWIN_VOLATILE")
    if trend <= FADING_TREND:
        flags.append("FR_TWIN_FADING")
    if trend >= RISING_TREND:
        flags.append("FR_TWIN_RISING")
    if pos == "WR" and (tw["ays"] or 0) >= DEEP_ROLE_AYS:
        flags.append("FR_TWIN_DEEP_ROLE")
    if n < WINDOW_GAMES:
        flags.append("FR_TWIN_SHORT_WINDOW")
    return flags


# --------------------------------------------------------------------------- band lookup
def load_panel(path):
    """reports/CLA-133_scripts/fr.jsonl -> rows the band table needs."""
    out = []
    for r in read_jsonl(path):
        if r.get("tw"):
            out.append({"mk": r["mk"], "k": r["k"], "s": r["s"], "w": r["w"],
                        "y": r["y"], "ts": r["tw"]["ts"]})
    return out


def build_band_table(panel_rows, max_week_code=None):
    """Empirical rung hit rates by position and target-share band, shrunk to the position rate.

    Pass max_week_code to keep only rows strictly before a week (walk-forward use).
    """
    rows = [r for r in panel_rows
            if max_week_code is None or week_code(r["s"], r["w"]) < max_week_code]
    counts = {}
    for r in rows:
        for key in (f'{r["mk"]}|{r["k"]}|{band(r["ts"])}', f'{r["mk"]}|{r["k"]}'):
            c = counts.setdefault(key, [0] * 8)
            c[0] += 1
            for j in range(7):
                c[j + 1] += r["y"][j]
    cells = {}
    for key, v in counts.items():
        parts = key.split("|")
        p = counts[parts[0] + "|" + parts[1]]
        cells[key] = {
            "n": v[0],
            "p": [r4((v[j + 1] + K_SHRINK * (p[j + 1] / p[0])) / (v[0] + K_SHRINK))
                  for j in range(7)],
        }
    return {
        "schema": "cla223.band_table.v1",
        "cuts": list(BAND_CUTS),
        "k_shrink": K_SHRINK,
        "rungs": {k: list(v) for k, v in RUNGS.items()},
        "trained_through": max((week_code(r["s"], r["w"]) for r in rows), default=None),
        "n_rows": len(rows),
        "cells": cells,
    }


def p_twin(table, pos, b):
    """Reference base rates for one position and band. Returns (dict or None, cell size)."""
    cr = table["cells"].get(f"rec|{pos}|{b}")
    cy = table["cells"].get(f"recy|{pos}|{b}")
    if cr is None or cy is None:
        return None, None
    out = {
        "rec2_yes": cr["p"][0], "rec3_yes": cr["p"][1], "rec4_yes": cr["p"][2],
        "recy15_yes": cy["p"][0], "recy25_yes": cy["p"][1], "recy40_yes": cy["p"][2],
        "rec6_no": r4(1 - cr["p"][4]), "rec8_no": r4(1 - cr["p"][5]),
        "recy75_no": r4(1 - cy["p"][4]), "recy100_no": r4(1 - cy["p"][5]),
    }
    return out, cr["n"]


# --------------------------------------------------------------------------- charted tier
def charted_features(target_rows, t, window_games=None):
    """First-read shares from charted targets strictly before week code t.

    target_rows: one dict per target (FTN joined to play-by-play on game and play id).
    window_games: optional {receiver_id: iterable of game ids}; when given, the player's
    counts and his team's denominators use only those games (his twin window).
    Screens and checkdowns are counted in their own classes, never as first reads.
    """
    rows = []
    for r in target_rows:
        if week_code(r["s"], r["w"]) < t:
            rows.append(dict(r, c=read_class(r.get("read_thrown"), r.get("is_screen_pass"))))
    by_player, by_team = defaultdict(list), defaultdict(list)
    for r in rows:
        by_player[r["receiver_id"]].append(r)
        by_team[r["tm"]].append(r)
    out = {}
    for pid, pr in by_player.items():
        tm = pr[0]["tm"]
        games = None if window_games is None else set(window_games.get(pid, ()))
        mine = [r for r in pr if games is None or r["g"] in games]
        pool = [r for r in by_team[tm] if games is None or r["g"] in games]
        if not mine:
            continue
        c = Counter(r["c"] for r in mine)
        tc = Counter(r["c"] for r in pool)
        n = len(mine)

        def shr(k, c=c, tc=tc):
            return r4(c.get(k, 0) / tc[k]) if tc.get(k, 0) > 0 else None

        out[pid] = {
            "receiver_id": pid, "pos": pr[0].get("pos"), "targets": n,
            "fr_targets": c.get("fr", 0), "team_fr_targets": tc.get("fr", 0),
            "fr_share": shr("fr"), "fr_rate": r4(c.get("fr", 0) / n),
            "read2_share": shr("r2"), "checkdown_share": shr("chk"),
            "designed_share": shr("des"), "scramble_share": shr("sd"),
            "charted_coverage": r4((n - c.get("unk", 0)) / n),
        }
    return out


def charted_ok(cf, min_team_fr=MIN_CHARTED_TEAM_FR, min_coverage=MIN_CHARTED_COVERAGE):
    return bool(cf) and cf["team_fr_targets"] >= min_team_fr and cf["charted_coverage"] >= min_coverage


# --------------------------------------------------------------------------- shadow rows
def validate_shadow_row(row):
    """Raise ValueError unless the row is a legal, inert shadow row. Returns the row."""
    if set(row) != set(SHADOW_KEYS):
        raise ValueError(f"key set mismatch: {sorted(set(row) ^ set(SHADOW_KEYS))}")
    if row["schema_version"] != SCHEMA_VERSION or row["mode"] != "shadow":
        raise ValueError("wrong schema_version or mode")
    if row["sport"] != "NFL":
        raise ValueError("sport must be NFL")
    if row["promoted"] is not False or row["action"] != "NONE":
        raise ValueError("shadow rows cannot be promoted or carry an action")
    if row["leg_adjust_pp"] != 0 or row["max_stake_change_usd"] != 0:
        raise ValueError("shadow rows cannot change a probability or a dollar stake")
    if row["status"] not in ALLOWED_STATUS or row["first_read_tier"] not in ALLOWED_TIER:
        raise ValueError("unknown status or tier")
    if set(row["features"]) != set(FEATURE_KEYS):
        raise ValueError("feature key set mismatch")
    if not set(row["flags"]) <= ALLOWED_FLAGS:
        raise ValueError(f"unknown flag in {row['flags']}")
    if row["p_twin"] is not None:
        if row["status"] not in ("OK_TWIN_ONLY", "OK_CHARTED"):
            raise ValueError("p_twin is only allowed on OK rows")
        if set(row["p_twin"]) != set(P_TWIN_KEYS):
            raise ValueError("p_twin key set mismatch")
        for v in row["p_twin"].values():
            if not (isinstance(v, (int, float)) and 0.0 <= v <= 1.0):
                raise ValueError("p_twin value outside [0, 1]")
    json.dumps(row, allow_nan=False)  # raises ValueError on NaN or infinity
    return row


def make_shadow_row(gm, side, pid, last_row, n, pt, team_t, tw, band_table, roster_row,
                    espn_event_id, now, charted=None):
    team, opp, home_away = side
    pos = last_row["pos"]
    eligible = tw is not None and tw["l4"] >= PANEL_MIN_LAST4_TARGETS
    b = band(tw["ts"], tuple(band_table["cuts"])) if tw is not None else None
    pt_obj, cell_n = (p_twin(band_table, pos, b) if eligible else (None, None))
    flags = twin_flags(tw, pos, n)
    if roster_row is None or roster_row.get("status") != "ACT" or roster_row.get("tm") != team:
        flags.append("ROSTER_NOT_ACTIVE")
    use_charted = tw is not None and charted_ok(charted)
    cf = charted if use_charted else {}
    features = {
        "fr_share": cf.get("fr_share"), "fr_rate": cf.get("fr_rate"),
        "fr_targets": cf.get("fr_targets"), "team_fr_targets": cf.get("team_fr_targets"),
        "read2_share": cf.get("read2_share"), "checkdown_share": cf.get("checkdown_share"),
        "designed_share": cf.get("designed_share"), "scramble_share": cf.get("scramble_share"),
        "fr_per_route": None,  # needs a routes source; none on disk
        "charted_coverage": cf.get("charted_coverage"),
        "ts": r4(tw["ts"]) if tw else None,
        "fra_twin": r4(tw["fra"]) if tw else None,
        "ays": r4(tw["ays"]) if tw else None,
        "lead": r4(tw["lead"]) if tw else None,
        "ts3": r4(tw["ts3"]) if tw else None,
        "ts_trend": r4(tw["ts3"] - tw["ts"]) if tw else None,
        "ts_cv": r4(tw["tssd"] / (tw["ts"] + 0.0001)) if tw else None,
        "ts_min": r4(tw["tsmin"]) if tw else None,
        "team_rb_share": r4(tw["rbsh"]) if tw else None,
        "last4_targets_avg": r4(tw["l4"]) if tw else None,
        "ts_band": b,
    }
    if tw is None:
        status, tier = "NO_HISTORY", "none"
    elif not eligible:
        status, tier = "OUT_OF_PANEL", ("charted" if use_charted else "twin_only")
    elif use_charted:
        status, tier = "OK_CHARTED", "charted"
    else:
        status, tier = "OK_TWIN_ONLY", "twin_only"
    ko = kickoff_utc(gm["gameday"], gm["gametime_et"])
    row = {
        "schema_version": SCHEMA_VERSION, "feature_set": FEATURE_SET, "mode": "shadow",
        "generated_at_utc": _iso(now), "sport": "NFL", "game_id": gm["g"],
        "season": gm["s"], "week": gm["w"], "gameday": gm["gameday"],
        "kickoff_et": gm["gametime_et"], "kickoff_utc": _iso(ko),
        "espn_event_id": espn_event_id,
        "kalshi_teams": KALSHI_CODES.get(gm["away"], gm["away"]) + KALSHI_CODES.get(gm["home"], gm["home"]),
        "team": team, "opponent": opp, "home_away": home_away,
        "player_id": pid, "player_name": last_row["nm"], "player_key": player_key(last_row["nm"]),
        "position": pos,
        "roster_status": (roster_row or {}).get("status"),
        "status": status, "first_read_tier": tier,
        "asof_through_week_code": last_row["t"],
        "window_games": n, "window_targets": pt, "window_team_targets": team_t,
        "features": features, "p_twin": pt_obj, "p_twin_cell_n": cell_n,
        "flags": flags, "applies_to": list(APPLIES_TO),
        "promoted": PROMOTED, "action": "NONE",
        "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0,
        "notes": NOTES,
    }
    return validate_shadow_row(row)


def upcoming_shadow(pg_rows, sched_rows, band_table, roster=None, espn_events=None,
                    now=None, charted_targets=None):
    """One row per WR/TE per team for every scheduled game that has not kicked off.

    A player gets a row when his latest stat row before the game is with that team and
    falls in one of the team's last two games. Nothing at or after the game's week code
    is read. roster: {pid: {tm, status}}. espn_events: {game_id: espn event id}.
    """
    now = now or datetime.now(timezone.utc)
    roster = roster or {}
    espn_events = espn_events or {}
    reg = [r for r in pg_rows if r.get("st") == "REG"]
    totals = team_game_totals(reg)
    hist = player_histories(reg)
    team_games = team_game_lists(reg)
    out = []
    for gm in sched_rows:
        if gm.get("final") is not False:
            continue
        if kickoff_utc(gm["gameday"], gm["gametime_et"]) <= now:
            continue
        t = week_code(gm["s"], gm["w"])
        for side in ((gm["away"], gm["home"], "away"), (gm["home"], gm["away"], "home")):
            team = side[0]
            last2 = [x["g"] for x in team_games.get(team, []) if x["t"] < t][-2:]
            for pid in sorted(hist):
                prior = [r for r in hist[pid] if r["t"] < t]
                if not prior:
                    continue
                last_row = prior[-1]
                if last_row["tm"] != team or last_row["g"] not in last2:
                    continue
                win = twin_window(hist[pid], totals, t, int(gm["s"]))
                n, pt, team_t, tw = twin_features(win)
                charted = None
                if charted_targets is not None:
                    games = {pid: [r["g"] for r, _ in win]}
                    charted = charted_features(charted_targets, t, games).get(pid)
                out.append(make_shadow_row(gm, side, pid, last_row, n, pt, team_t, tw,
                                           band_table, roster.get(pid),
                                           espn_events.get(gm["g"]), now, charted))
    return out


# --------------------------------------------------------------------------- I/O and CLI
def read_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, allow_nan=False) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-223 NFL-07 first-read target share (shadow only)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    bt = sub.add_parser("band-table", help="build the band lookup from the CLA-133 panel")
    bt.add_argument("--panel", required=True)
    bt.add_argument("--out", required=True)

    sh = sub.add_parser("shadow", help="write shadow rows for games not yet kicked off")
    sh.add_argument("--pg", required=True)
    sh.add_argument("--sched", required=True)
    sh.add_argument("--band-table", required=True)
    sh.add_argument("--roster")
    sh.add_argument("--events", help="JSONL with game_id and espn_event_id")
    sh.add_argument("--charted-targets", help="JSONL of charted targets (section 6 contract)")
    sh.add_argument("--generated-at", help="ISO UTC time, e.g. 2026-12-27T13:36:06Z")
    sh.add_argument("--out", required=True)

    a = ap.parse_args(argv)
    if a.cmd == "band-table":
        table = build_band_table(load_panel(a.panel))
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(table, fh)
        print(f"band table: {table['n_rows']} rows, {len(table['cells'])} cells")
        return 0

    with open(a.band_table, "r", encoding="utf-8") as fh:
        table = json.load(fh)
    roster = {}
    if a.roster:
        roster = {r["pid"]: r for r in read_jsonl(a.roster) if r.get("src") == "ro"}
    events = {}
    if a.events:
        events = {r["game_id"]: r.get("espn_event_id") for r in read_jsonl(a.events) if "game_id" in r}
    now = None
    if a.generated_at:
        now = datetime.strptime(a.generated_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    charted = read_jsonl(a.charted_targets) if a.charted_targets else None
    rows = upcoming_shadow(read_jsonl(a.pg), read_jsonl(a.sched), table, roster, events, now, charted)
    write_jsonl(a.out, rows)
    print(f"shadow rows: {len(rows)}; status: {dict(Counter(r['status'] for r in rows))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
