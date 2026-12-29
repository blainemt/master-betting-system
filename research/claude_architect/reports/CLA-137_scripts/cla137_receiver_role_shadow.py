#!/usr/bin/env python3
"""CLA-137 shadow feature builder: receiver catch-efficiency, depth-role and snap-role twins.

STATUS: prototype, NEVER EXECUTED. The Claude Architect parallel runner refuses Python,
so this file was written from the jq programs in README.md (which did run) and has not
been tested. Treat the jq programs as the specification and unit-test this port against
the golden values in README.md before any use.

Research only. Reads CSV files, writes one JSONL file. It places no bets, opens no
SQLite database, and changes no probability: every output row carries stake_usd = 0.

Inputs
  --weekly   one or more nflverse weekly player-stat CSVs (data/raw/nfl_week_20xx.csv)
  --snaps    one or more nflverse snap-count CSVs (data/raw/nfl_v2/snap_counts_20xx.csv)
  --season / --week   the slate to score (features use games strictly before it)
Output
  JSONL, one row per WR/TE with a usable window (schema in the report, section 9).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict

PRIOR_SEASONS = (2020, 2021)          # expected-rate curves are frozen on these seasons
ADOT_EDGES = (2, 5, 8, 11, 14, 18)    # game depth-of-target bins
WINDOW_GAMES = 8
MIN_GAMES, MIN_TARGETS = 4, 15
SHRINK_TGT, SHRINK_REC = 30, 15

# Tercile / decile cuts measured on 2022-2025 rows (report section 8). Re-fit each season.
ADOT_TOP_THIRD = {"WR": 12.0, "TE": 7.4}
SNSH_BOTTOM_DECILE = {"WR": 0.50, "TE": 0.47}


def name_key(name: str) -> str:
    k = re.sub(r"[^a-z]", "", name.lower())
    return re.sub(r"(jr|sr|iii|ii|iv)$", "", k)


def num(v: str) -> float:
    try:
        return float(v) if v not in ("", "NA") else 0.0
    except ValueError:
        return 0.0


def adot_bin(adot: float) -> int:
    for i, edge in enumerate(ADOT_EDGES):
        if adot < edge:
            return i
    return len(ADOT_EDGES)


def load_weekly(paths):
    rows = []
    for path in paths:
        with open(path, newline="") as fh:
            for r in csv.DictReader(fh):
                if r["season_type"] != "REG" or r["position"] not in ("WR", "TE", "RB"):
                    continue
                tgt = num(r["targets"])
                if tgt <= 0:
                    continue
                rows.append({
                    "pid": r["player_id"], "nm": r["player_display_name"], "pos": r["position"],
                    "s": int(num(r["season"])), "w": int(num(r["week"])), "g": r["game_id"],
                    "tm": r["team"], "tgt": tgt, "rec": num(r["receptions"]),
                    "recy": num(r["receiving_yards"]), "ray": num(r["receiving_air_yards"]),
                    "yac": num(r["receiving_yards_after_catch"]),
                })
    for r in rows:
        r["t"] = r["s"] * 100 + r["w"]
        r["b"] = adot_bin(r["ray"] / r["tgt"])
    return rows


def load_snaps(paths):
    share = {}
    for path in paths:
        with open(path, newline="") as fh:
            for r in csv.DictReader(fh):
                pct = num(r.get("offense_pct", "0"))
                if pct > 0:
                    share[(r["game_id"], name_key(r["player"]))] = pct
    return share


def expected_curves(rows):
    """Catch rate and YAC per reception by position and depth bin, PRIOR_SEASONS only."""
    acc = defaultdict(lambda: [0.0, 0.0, 0.0])            # (pos, bin) -> rec, tgt, yac
    tot = defaultdict(lambda: [0.0, 0.0, 0.0])
    for r in rows:
        if r["s"] in PRIOR_SEASONS:
            for key, d in (((r["pos"], r["b"]), acc), (r["pos"], tot)):
                d[key][0] += r["rec"]; d[key][1] += r["tgt"]; d[key][2] += r["yac"]
    curves = {}
    for pos, (rec, tgt, yac) in tot.items():
        c0, y0 = rec / tgt, yac / rec
        for b in range(len(ADOT_EDGES) + 1):
            brec, btgt, byac = acc[(pos, b)]
            curves[(pos, b)] = ((brec + 20 * c0) / (btgt + 20), (byac + 10 * y0) / (brec + 10))
    return curves


def build(rows, snaps, season, week):
    curves = expected_curves(rows)
    for r in rows:
        cr, yr = curves[(r["pos"], r["b"])]
        r["ex"], r["ey"] = r["tgt"] * cr, r["rec"] * yr
    team = defaultdict(lambda: [0.0, 0.0, 0.0])           # (game, team) -> rec, tgt, ex
    for r in rows:
        t = team[(r["g"], r["tm"])]
        t[0] += r["rec"]; t[1] += r["tgt"]; t[2] += r["ex"]
    hist = defaultdict(list)
    for r in rows:
        if r["pos"] != "RB":
            hist[r["pid"]].append(r)
    now = season * 100 + week
    out = []
    for pid, games in hist.items():
        games.sort(key=lambda r: r["t"])
        h = [r for r in games if r["t"] < now and r["s"] >= season - 1][-WINDOW_GAMES:]
        T = sum(r["tgt"] for r in h)
        if len(h) < MIN_GAMES or T < MIN_TARGETS:
            continue
        R = sum(r["rec"] for r in h)
        ex = sum(r["ex"] for r in h)
        mate = [0.0, 0.0, 0.0]
        for r in h:
            t = team[(r["g"], r["tm"])]
            mate[0] += t[0] - r["rec"]; mate[1] += t[1] - r["tgt"]; mate[2] += t[2] - r["ex"]
        sn = [snaps.get((r["g"], name_key(r["nm"]))) for r in h]
        sn = [x for x in sn if x]
        pos, last = h[-1]["pos"], h[-1]
        croe = (R - ex) / (T + SHRINK_TGT)
        qcroe = (mate[0] - mate[2]) / (mate[1] + SHRINK_TGT)
        adot = sum(r["ray"] for r in h) / T
        snsh = sum(sn) / len(sn) if len(sn) >= 3 else None
        out.append({
            "schema": "cla137.receiver_role_shadow.v1", "season": season, "week": week,
            "player_id": pid, "player": last["nm"], "position": pos, "team": last["tm"],
            "window_games": len(h), "window_targets": T,
            "max_feature_game": last["g"],
            "croe8": round(croe, 4), "crel8": round(croe - qcroe, 4),
            "yacoe8": round((sum(r["yac"] for r in h) - sum(r["ey"] for r in h)) / (R + SHRINK_REC), 3),
            "adot8": round(adot, 2),
            "snsh8": None if snsh is None else round(snsh, 3),
            "snmin4": None if snsh is None else round(min(sn[-4:]), 3),
            "flag_deep_role_no_ceiling": bool(adot >= ADOT_TOP_THIRD[pos]),
            "flag_part_time_no_ceiling": bool(snsh is not None and snsh < SNSH_BOTTOM_DECILE[pos]),
            "probability_adjustment": 0.0, "stake_usd": 0, "mode": "shadow",
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weekly", nargs="+", required=True)
    ap.add_argument("--snaps", nargs="*", default=[])
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = load_weekly(a.weekly)
    # As-of guard: build() only reads games with season*100+week below the slate being scored.
    feats = build(rows, load_snaps(a.snaps), a.season, a.week)
    with open(a.out, "w") as fh:
        for f in feats:
            fh.write(json.dumps(f) + "\n")
    print(f"wrote {len(feats)} shadow rows to {a.out} (stake_usd = 0 on every row)")


if __name__ == "__main__":
    main()
