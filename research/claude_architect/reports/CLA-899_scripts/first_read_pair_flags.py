#!/usr/bin/env python3
"""CLA-899 prototype: QB-receiver pair flags for NFL-07 (first-read target share).

STATUS: UNEXECUTED. This file was written in a runner that refuses Python, so
it has never been run. It is a line-for-line port of the inline jq programs in
README.md (A1 pair join, the `grp` and `g5` labels). Run
`python3 -m unittest test_first_read_pair_flags.py` before trusting it.

SAFETY (hard-coded, not configurable):
  * Research and shadow output only. Nothing here places an order, creates or
    accepts an RFQ, or talks to Kalshi, Dabble or any network service.
  * Nothing here changes a probability: every shadow row carries p_shift 0,
    stake_change_usd 0 and promoted False.
  * No SQLite. Inputs and outputs are JSONL files; main() refuses any path
    that looks like a database or a -wal / -shm file.

Standard library only.
"""

import argparse
import json
import sys
from datetime import datetime, timezone

SCHEMA = "cla899.pair.v1"
WINDOW = 16
TILT_THR = 0.03
BREAKOUT_P75 = 0.30
BREAKOUT_P100 = 0.15

# Hard locks. Do not turn these into parameters.
P_SHIFT = 0
STAKE_CHANGE_USD = 0
PROMOTED = False

_FORBIDDEN_SUFFIXES = (".db", ".sqlite", ".sqlite3", "-wal", "-shm")


def _refuse_db(path):
    low = str(path).lower()
    if low.endswith(_FORBIDDEN_SUFFIXES):
        raise ValueError("refusing to open a database file: %s" % path)
    return path


# ---------------------------------------------------------------------------
# A1: pair fields
# ---------------------------------------------------------------------------

def pair_fields(team_schedule, player_targets, team_targets, game_id, team,
                player_id, window=WINDOW):
    """Port of the A1 jq program for one (player, team, game).

    team_schedule : list of dicts for ONE team, each with keys
                    'g' (game id), 'd' (ISO date string), 'qb' (starter id).
                    Any order; it is sorted by 'd' here (stable, like jq
                    sort_by).
    player_targets: dict keyed (player_id, game_id, team) -> targets (int).
                    A missing key means the player has no weekly row for this
                    team in that game. A zero is a real row.
    team_targets  : dict keyed (game_id, team) -> team targets in that game.

    Returns None when game_id is not in the schedule (the jq program drops the
    row). Otherwise a dict with q, nq, no, ps, po, t16.

    Only the `window` team-games BEFORE game_id are read, so nothing from the
    game being scored, or from any later game, can enter.
    """
    sch = sorted(team_schedule, key=lambda r: r["d"])
    ids = [r["g"] for r in sch]
    if game_id not in ids:
        return None
    ix = ids.index(game_id)  # first match, as jq index()
    q = sch[ix]["qb"]
    prev = sch[max(0, ix - window):ix]

    same_t = same_tt = other_t = other_tt = 0
    nq = no = 0
    for h in prev:
        t = player_targets.get((player_id, h["g"], team))
        if t is None:
            continue  # no row for this team in that game
        tt = team_targets.get((h["g"], team)) or 0
        if h["qb"] == q:
            nq += 1
            same_t += t
            same_tt += tt
        else:
            no += 1
            other_t += t
            other_tt += tt

    def _ratio(num, den, n):
        # jq returns null when there are no games; a zero denominator would be
        # a jq error (it never occurred on the panel). Return None for both.
        if n == 0 or den == 0:
            return None
        return num / den

    return {
        "q": q,
        "nq": nq,
        "no": no,
        "ps": _ratio(same_t, same_tt, nq),
        "po": _ratio(other_t, other_tt, no),
        "t16": _ratio(same_t + other_t, same_tt + other_tt, nq + no),
    }


# ---------------------------------------------------------------------------
# Group labels
# ---------------------------------------------------------------------------

def pair_group(row, thr=TILT_THR):
    """`grp` label: FAV / NEU / UNF / NEWQB / SAME / THIN.

    Strict inequalities, exactly as the jq: a tilt of exactly `thr` is NEU.
    NEWQB (nq == 0) includes NEWTEAM rows; use g5() to separate them.
    """
    nq = row["nq"]
    no = row["no"]
    if nq > 1 and no > 1:
        ps = row["ps"]
        po = row["po"]
        if (ps - po) > thr:
            return "FAV"
        if (po - ps) > thr:
            return "UNF"
        return "NEU"
    if nq == 0:
        return "NEWQB"
    if no < 2 and nq > 3:
        return "SAME"
    return "THIN"


def g5(row):
    """`g5` label: NEWTEAM (t16 null) / NEWPAIR (nq 0, t16 present) / KNOWN.

    NEWTEAM means "no weekly row for this team in the team's previous 16
    team-games". On the 2022-26 panel 166 of 178 such rows were a first game
    for the team and 12 were same-team players back after a long absence.
    """
    if row.get("t16") is None:
        return "NEWTEAM"
    if row["nq"] == 0:
        return "NEWPAIR"
    return "KNOWN"


# ---------------------------------------------------------------------------
# Shadow row
# ---------------------------------------------------------------------------

def shadow_row(slate_date, game_id, team, player_id, player_name, position,
               fields, share8=None, p75=None, p100=None,
               starter_source="unknown", asof_utc=None):
    """Build one `cla899.pair.v1` shadow row.

    fields : the dict returned by pair_fields().
    p75    : pre-game probability (model) or Kalshi YES mid for 75+ receiving
             yards, or None. In scope as a breakout at >= 0.30.
    p100   : same for 100+ receiving yards. In scope at >= 0.15.
    starter_source : where the starter id came from (for example
             'depth_chart', 'announced', 'nflverse_realised'). The live feed
             must use a pre-kick source; the backtest used the realised
             starter.

    The row never changes a probability or a stake. `action` is "NONE" unless
    the row is NEW_PAIR and a breakout rung is in scope, in which case it is
    the shadow label "SHADOW_VETO_YES_BREAKOUT". That label is a log entry,
    not an instruction to any placer.
    """
    row = dict(fields)
    grp = pair_group(row)
    grp5 = g5(row)

    tags = []
    if grp5 == "NEWPAIR":
        tags.append("NEW_PAIR")
    if grp5 == "NEWTEAM":
        tags.append("NEW_TEAM_DEBUT")
    if grp == "FAV":
        tags.append("PAIR_FAV")
    if grp == "UNF":
        tags.append("PAIR_UNF")

    scope = {
        "yes_75": bool(p75 is not None and p75 >= BREAKOUT_P75),
        "yes_100": bool(p100 is not None and p100 >= BREAKOUT_P100),
    }
    in_scope = scope["yes_75"] or scope["yes_100"]
    action = ("SHADOW_VETO_YES_BREAKOUT"
              if ("NEW_PAIR" in tags and in_scope) else "NONE")

    ps = row.get("ps")
    po = row.get("po")
    tilt = (ps - po) if (ps is not None and po is not None) else None

    if asof_utc is None:
        asof_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    return {
        "schema": SCHEMA,
        "asof_utc": asof_utc,
        "slate_date": slate_date,
        "game_id": game_id,
        "team": team,
        "player_id": player_id,
        "player_name": player_name,
        "position": position,
        "starter_qb_id": row.get("q"),
        "starter_source": starter_source,
        "n_pair_games_16": row.get("nq"),
        "n_other_games_16": row.get("no"),
        "pair_share": ps,
        "other_share": po,
        "share16": row.get("t16"),
        "share8": share8,
        "pair_tilt": tilt,
        "tags": tags,
        "breakout_scope": scope,
        "action": action,
        "p_shift": P_SHIFT,
        "stake_change_usd": STAKE_CHANGE_USD,
        "promoted": PROMOTED,
        # Grading fields, filled later by the forward grader, never here.
        "mid_yes_75": None,
        "mid_yes_100": None,
        "result_75": None,
        "result_100": None,
    }


# ---------------------------------------------------------------------------
# JSONL plumbing
# ---------------------------------------------------------------------------

def _read_jsonl(path):
    _refuse_db(path)
    out = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def build_lookups(schedule_rows, weekly_rows):
    """schedule_rows: {g, d, tm, qb} team-game rows.
    weekly_rows  : {pid, g, tm, t} player-game rows (every row with a target,
                   plus zero-target WR/TE rows), regular season.

    Returns (schedule_by_team, player_targets, team_targets).
    """
    schedule_by_team = {}
    for r in schedule_rows:
        schedule_by_team.setdefault(r["tm"], []).append(
            {"g": r["g"], "d": r["d"], "qb": r.get("qb")})
    player_targets = {}
    team_targets = {}
    for r in weekly_rows:
        t = r.get("t") or 0
        player_targets[(r["pid"], r["g"], r["tm"])] = t
        key = (r["g"], r["tm"])
        team_targets[key] = team_targets.get(key, 0) + t
    return schedule_by_team, player_targets, team_targets


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="CLA-899 pair-flag shadow writer (research only; "
                    "no orders, no probability changes, no SQLite).")
    ap.add_argument("--schedule", required=True,
                    help="JSONL team-games: g, d, tm, qb (pre-kick starter "
                         "for the slate games)")
    ap.add_argument("--weekly", required=True,
                    help="JSONL player-games: pid, g, tm, t")
    ap.add_argument("--slate", required=True,
                    help="JSONL slate rows: slate_date, game_id, team, "
                         "player_id, player_name, position, and optional "
                         "share8, p75, p100, starter_source")
    ap.add_argument("--out", required=True, help="JSONL shadow rows to write")
    ap.add_argument("--asof-utc", default=None)
    args = ap.parse_args(argv)

    for p in (args.schedule, args.weekly, args.slate, args.out):
        _refuse_db(p)

    sched, ptg, ttg = build_lookups(_read_jsonl(args.schedule),
                                    _read_jsonl(args.weekly))
    n_in = n_out = 0
    with open(args.out, "w", encoding="utf-8") as out:
        for s in _read_jsonl(args.slate):
            n_in += 1
            f = pair_fields(sched.get(s["team"], []), ptg, ttg,
                            s["game_id"], s["team"], s["player_id"])
            if f is None:
                continue  # game not in the schedule: no row, as in A1
            row = shadow_row(
                slate_date=s.get("slate_date"),
                game_id=s["game_id"],
                team=s["team"],
                player_id=s["player_id"],
                player_name=s.get("player_name"),
                position=s.get("position"),
                fields=f,
                share8=s.get("share8"),
                p75=s.get("p75"),
                p100=s.get("p100"),
                starter_source=s.get("starter_source", "unknown"),
                asof_utc=args.asof_utc,
            )
            out.write(json.dumps(row, sort_keys=True) + "\n")
            n_out += 1
    sys.stderr.write("cla899 pair flags: %d slate rows in, %d shadow rows "
                     "out (shadow only)\n" % (n_in, n_out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
