#!/usr/bin/env python3
"""CLA-161 bench-depth minutes stability: shadow feature builder (prototype).

NEVER EXECUTED in the research runner (Python was refused there). The numbers in
the CLA-161 report came from the jq programs in README.md. Run `--selftest`
against nba_bench_state.jsonl before trusting any output of this file.

Reads only JSON / JSONL files. Opens no SQLite database, places nothing,
writes one JSONL file under the path given by --out.

Inputs
  --box   JSONL of games in the CLA-147 g147.jsonl layout:
          {id, dt (UTC ISO), teams:[{a, s}], players:[{t, id, n, s, min}]}
  --legs  optional JSONL of candidate legs:
          {leg_id, player_id, slate_date (YYYY-MM-DD), side, market, ask}
Output rows follow the shadow schema in report section 10.
"""
import argparse
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

TEAM_WINDOW = 10        # team games in the window
TEAM_MIN_GAMES = 5      # below this the team state is null
PLAYER_WINDOW = 10      # games the player appeared in
PLAYER_MIN_GAMES = 5
BLOWOUT_MARGIN = 15     # NBA; the NCAAB twin uses 20 and a window of 8
ROT_MINUTES = 10        # a "rotation player" played at least this many minutes
DEEP_ROT_CUT = 9.6      # mean count of 10+ minute players, last 10 team games
VOL_SD_CUT = 6.0        # sample SD of the player's minutes, last 10 games played
STARTER_RATE = 0.5      # share of those games started


def mean(v):
    return sum(v) / len(v) if v else None


def sd(v):
    if len(v) < 2:
        return None
    m = mean(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def jaccard(a, b):
    a, b = set(a), set(b)
    u = a | b
    return len(a & b) / len(u) if u else None


def slate_date(dt_iso):
    """Tip time (UTC) minus 10 hours, as a date string."""
    t = datetime.strptime(dt_iso[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    return (t - timedelta(hours=10)).strftime("%Y-%m-%d")


def team_game_rows(game):
    """One row per team for one finished game."""
    rows = []
    for t in game["teams"]:
        opp = [o for o in game["teams"] if o["a"] != t["a"]][0]
        pl = [(p["id"], 1 if p.get("s") else 0, p.get("min") or 0)
              for p in game["players"] if p["t"] == t["a"] and (p.get("min") or 0) > 0]
        rows.append({
            "g": game["id"], "sd": slate_date(game["dt"]), "dt": game["dt"], "t": t["a"],
            "mar": t["s"] - opp["s"], "pl": pl,
            "bm": sum(m for _, s, m in pl if s == 0),
            "rot": sorted(i for i, _, m in pl if m >= ROT_MINUTES),
            "st": sorted(i for i, s, _ in pl if s == 1),
        })
    return rows


def bench_state(window):
    """Team bench-stability state from a list of that team's games, oldest first."""
    if len(window) < TEAM_MIN_GAMES:
        return None
    bm = [w["bm"] for w in window]
    n10 = [len(w["rot"]) for w in window]
    jac = [jaccard(window[k]["rot"], window[k - 1]["rot"]) for k in range(1, len(window))]
    stc = [len(set(window[k]["st"]) - set(window[k - 1]["st"])) for k in range(1, len(window))]
    nb = [w["bm"] for w in window if abs(w["mar"]) < BLOWOUT_MARGIN]
    ids = sorted({i for w in window for i, _, _ in w["pl"]})
    bench_sds = []
    for pid in ids:
        seen = [(s, m) for w in window for i, s, m in w["pl"] if i == pid]
        if len(seen) < 3 or mean([s for s, _ in seen]) >= 0.5:
            continue
        mins = []
        for w in window:
            hit = [m for i, _, m in w["pl"] if i == pid]
            mins.append(hit[0] if hit else 0)
        if mean(mins) >= 5:
            bench_sds.append(sd(mins))
    return {
        "n": len(window), "bsd": sd(bm), "bmm": mean(bm),
        "bsdnb": sd(nb) if len(nb) >= 4 else None,
        "n10m": mean(n10), "n10sd": sd(n10),
        "jac": mean([j for j in jac if j is not None]), "stchg": mean(stc),
        "bpl": mean(bench_sds) if bench_sds else None, "nbp": len(bench_sds),
    }


def build(games):
    """Returns (team -> rows oldest first, player -> [(sd, team, started, minutes)])."""
    by_team = defaultdict(list)
    by_player = defaultdict(list)
    for g in games:
        for r in team_game_rows(g):
            by_team[r["t"]].append(r)
            for pid, s, m in r["pl"]:
                by_player[pid].append((r["sd"], r["t"], s, m))
    for t in by_team:
        by_team[t].sort(key=lambda r: r["dt"])
    for p in by_player:
        by_player[p].sort()
    return by_team, by_player


def state_as_of(by_team, by_player, player_id, slate):
    """Strictly earlier slate dates only. Returns None when the player is unknown."""
    hist = [h for h in by_player.get(player_id, []) if h[0] < slate]
    if not hist:
        return None
    team = hist[-1][1]
    h10 = hist[-PLAYER_WINDOW:]
    prior = [r for r in by_team.get(team, []) if r["sd"] < slate]
    b = bench_state(prior[-TEAM_WINDOW:])
    mins = [m for _, _, _, m in h10]
    out = {
        "team": team, "bench": b, "pn": len(h10),
        "psr": mean([s for _, _, s, _ in h10]), "pmm": mean(mins), "pmsd": sd(mins),
        "last_game_sd": hist[-1][0],
    }
    ok = out["pn"] >= PLAYER_MIN_GAMES and out["pmsd"] is not None
    out["flag_vol_starter"] = bool(ok and out["psr"] >= STARTER_RATE and out["pmsd"] >= VOL_SD_CUT)
    out["flag_deep_rot"] = bool(b is not None and b["n10m"] >= DEEP_ROT_CUT)
    return out


def shadow_row(leg, st):
    b = (st or {}).get("bench") or {}
    return {
        "schema": "cla161_bench_stability_shadow_v1",
        "leg_id": leg.get("leg_id"), "slate_date": leg.get("slate_date"),
        "player_id": leg.get("player_id"), "side": leg.get("side"),
        "market": leg.get("market"), "ask": leg.get("ask"),
        "team": (st or {}).get("team"), "last_game_sd": (st or {}).get("last_game_sd"),
        "pn": (st or {}).get("pn"), "psr": (st or {}).get("psr"),
        "pmm": (st or {}).get("pmm"), "pmsd": (st or {}).get("pmsd"),
        "n10m": b.get("n10m"), "n10sd": b.get("n10sd"), "bsd": b.get("bsd"),
        "bsdnb": b.get("bsdnb"), "bpl": b.get("bpl"), "jac": b.get("jac"),
        "stchg": b.get("stchg"), "team_games": b.get("n"),
        "flag_vol_starter": (st or {}).get("flag_vol_starter", False),
        "flag_deep_rot": (st or {}).get("flag_deep_rot", False),
        "action": "LOG_ONLY",
    }


def selftest(by_team, ref_path):
    """Compare the post-game state with nba_bench_state.jsonl (`post` block)."""
    bad = n = 0
    with open(ref_path) as fh:
        for line in fh:
            ref = json.loads(line)
            if ref.get("post") is None:
                continue
            rows = by_team[ref["t"]]
            i = [k for k, r in enumerate(rows) if r["g"] == ref["g"]][0]
            got = bench_state(rows[max(0, i - TEAM_WINDOW + 1): i + 1])
            n += 1
            for k in ("bsd", "n10m", "jac", "stchg", "bpl"):
                a, b = got.get(k), ref["post"].get(k)
                if (a is None) != (b is None) or (a is not None and abs(a - b) > 1e-6):
                    bad += 1
                    break
    print(f"selftest: {n} team-games compared, {bad} mismatches")
    return bad == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--box", required=True)
    ap.add_argument("--legs")
    ap.add_argument("--out")
    ap.add_argument("--selftest", help="path to nba_bench_state.jsonl")
    a = ap.parse_args()
    with open(a.box) as fh:
        games = [json.loads(x) for x in fh if x.strip()]
    by_team, by_player = build(games)
    if a.selftest:
        sys.exit(0 if selftest(by_team, a.selftest) else 1)
    if a.legs and a.out:
        with open(a.legs) as fh, open(a.out, "w") as out:
            for line in fh:
                leg = json.loads(line)
                st = state_as_of(by_team, by_player, leg["player_id"], leg["slate_date"])
                out.write(json.dumps(shadow_row(leg, st)) + "\n")


if __name__ == "__main__":
    main()
