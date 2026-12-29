#!/usr/bin/env python3
"""CLA-154 shadow logger prototype: NHL team and player penalty-drawing features
(catalog row NHL-06).

NOT EXECUTED. Python is refused in the research runner, so every number in the
CLA-154 report came from inline jq. Run `python3 cla154_penalty_draw_shadow.py
--selftest` from the repo root first; it rebuilds the feature table and must
print PASS (it compares itself with the jq-built pen.jsonl and feat.jsonl that
sit beside this file).

Reads JSON / JSONL only. Opens no database, sends no order or RFQ, edits no
production file. Output is a zero-dollar shadow log.
"""
import argparse
import glob
import json
import os
import sys
from collections import defaultdict

PBP_GLOB = "research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json"
BOX_GLOB = "research/nhl/cos050_cos051_2026-12-22/phys/box/*.json"
HERE = os.path.dirname(os.path.abspath(__file__))

TEAM_PRIOR_GAMES = 10        # pseudo-games at the running league mean
PLAYER_PRIOR_SEC = 12000     # pseudo ice time (200 minutes) at the league rate
LEAGUE_PPO_START = 3.0       # used until 40 team-games are in the state
LEAGUE_DRAW_START = 0.000147  # per second, until 2,000,000 skater-seconds
LEAGUE_TAKE_START = 0.000155
MIN_TEAM_GAMES = 8           # both teams, else no flag
MIN_PLAYER_GAMES = 10
IDX_HIGH, IDX_LOW = 1.08, 0.93   # shadow labels only; roughly the outer thirds
FEATURE_VERSION = "cla154_v1"


def _secs(period, mmss):
    m, s = mmss.split(":")
    return (period - 1) * 1200 + int(m) * 60 + int(s)


def _units(desc, type_code, duration):
    """Power-play chances a penalty can create. Fights, misconducts, game
    misconducts and penalty shots create none; a double minor counts two."""
    if desc == "fighting":
        return 0
    if type_code == "MIN":
        return duration / 2
    if type_code in ("BEN", "MAJ", "MAT"):
        return 1
    return 0


def parse_game(pbp):
    """One play-by-play file -> game dict with net power-play chances per side."""
    hid = pbp["homeTeam"]["id"]
    events = []
    for p in pbp.get("plays", []):
        if p.get("typeDescKey") != "penalty":
            continue
        if p["periodDescriptor"].get("periodType") == "SO":
            continue
        d = p.get("details", {})
        dur = d.get("duration") or 0
        events.append({
            "t": _secs(p["periodDescriptor"]["number"], p["timeInPeriod"]),
            "sd": "h" if d.get("eventOwnerTeamId") == hid else "a",
            "u": _units(d.get("descKey"), d.get("typeCode"), dur),
            "cb": d.get("committedByPlayerId"),
            "db": d.get("drawnByPlayerId"),
        })
    by_t = defaultdict(lambda: {"h": 0, "a": 0})
    for e in events:
        by_t[e["t"]][e["sd"]] += e["u"]
    ppo_h = sum(max(0, g["a"] - g["h"]) for g in by_t.values())
    ppo_a = sum(max(0, g["h"] - g["a"]) for g in by_t.values())
    for e in events:  # coincidental = both sides penalised at the same second
        g = by_t[e["t"]]
        e["c"] = 1 if (g["h"] > 0 and g["a"] > 0) else 0
    return {"gid": pbp["id"], "d": pbp["gameDate"],
            "h": pbp["homeTeam"]["abbrev"], "a": pbp["awayTeam"]["abbrev"],
            "ppo_h": ppo_h, "ppo_a": ppo_a, "P": events}


def parse_box(box):
    """One box score -> list of (player id, side, ice seconds) for skaters."""
    out = []
    for side, key in (("h", "homeTeam"), ("a", "awayTeam")):
        blk = box["playerByGameStats"][key]
        for pl in blk.get("forwards", []) + blk.get("defense", []):
            m, s = pl["toi"].split(":")
            toi = int(m) * 60 + int(s)
            if toi > 0:
                out.append((pl["playerId"], side, toi))
    return out


class State:
    """Running sums. Call features() for a game BEFORE update() with it."""

    def __init__(self):
        self.T = defaultdict(lambda: {"n": 0, "dr": 0, "tk": 0})
        self.PL = defaultdict(lambda: {"n": 0, "toi": 0, "dr": 0, "tk": 0})
        self.LG = {"tg": 0, "ppo": 0, "toi": 0, "dr": 0, "tk": 0}

    def league(self):
        L = self.LG
        lo = L["ppo"] / L["tg"] if L["tg"] >= 40 else LEAGUE_PPO_START
        ldr = L["dr"] / L["toi"] if L["toi"] >= 2000000 else LEAGUE_DRAW_START
        ltk = L["tk"] / L["toi"] if L["toi"] >= 2000000 else LEAGUE_TAKE_START
        return lo, ldr, ltk

    def team(self, t, lo):
        x = self.T[t]
        k = TEAM_PRIOR_GAMES
        return {"n": x["n"], "dr": (x["dr"] + k * lo) / (x["n"] + k),
                "tk": (x["tk"] + k * lo) / (x["n"] + k)}

    def features(self, home, away, player_ids=()):
        """Pre-game features for a matchup. xo = expected power-play chances
        for a side, xk = expected times short-handed (the other side's xo)."""
        lo, ldr, ltk = self.league()
        H, A = self.team(home, lo), self.team(away, lo)
        xo_h, xo_a = H["dr"] * A["tk"] / lo, A["dr"] * H["tk"] / lo
        players = {}
        for pid in player_ids:
            p = self.PL[pid]
            m = PLAYER_PRIOR_SEC
            players[pid] = {
                "n": p["n"],
                "dr60": (p["dr"] + m * ldr) / (p["toi"] + m) * 3600,
                "tk60": (p["tk"] + m * ltk) / (p["toi"] + m) * 3600,
            }
        return {"lo": lo, "nh": H["n"], "na": A["n"], "xo_h": xo_h,
                "xo_a": xo_a, "H": H, "A": A, "players": players}

    def update(self, game, box_rows):
        ev = [e for e in game["P"] if e["u"] > 0 and e["c"] == 0]
        dr, tk = defaultdict(int), defaultdict(int)
        for e in ev:
            if e["db"] is not None:
                dr[e["db"]] += 1
            if e["cb"] is not None:
                tk[e["cb"]] += 1
        h, a = self.T[game["h"]], self.T[game["a"]]
        h["n"] += 1; h["dr"] += game["ppo_h"]; h["tk"] += game["ppo_a"]
        a["n"] += 1; a["dr"] += game["ppo_a"]; a["tk"] += game["ppo_h"]
        self.LG["tg"] += 2
        self.LG["ppo"] += game["ppo_h"] + game["ppo_a"]
        for pid, _side, toi in box_rows:
            p = self.PL[pid]
            p["n"] += 1; p["toi"] += toi; p["dr"] += dr[pid]; p["tk"] += tk[pid]
            self.LG["toi"] += toi
            self.LG["dr"] += dr[pid]
            self.LG["tk"] += tk[pid]


def build_state(pbp_glob=PBP_GLOB, box_glob=BOX_GLOB, before_date=None, trace=None):
    """Replay finished games in (date, game id) order. Games dated on or after
    `before_date` are skipped, so the state never sees the slate it scores."""
    boxes = {}
    for f in glob.glob(box_glob):
        with open(f) as fh:
            b = json.load(fh)
        boxes[b["id"]] = parse_box(b)
    games = []
    for f in glob.glob(pbp_glob):
        with open(f) as fh:
            games.append(parse_game(json.load(fh)))
    games.sort(key=lambda g: (g["d"], g["gid"]))
    st = State()
    for g in games:
        if before_date is not None and g["d"] >= before_date:
            continue
        if trace is not None:
            trace[g["gid"]] = (g, st.features(g["h"], g["a"]))
        st.update(g, boxes.get(g["gid"], []))
    return st


def shadow_row(st, leg, run_ts):
    """leg: dict with slate_date, game_id, home, away, team, player_id, player,
    market, side, rung, ask, bid, cal_p. Returns one shadow-log row."""
    f = st.features(leg["home"], leg["away"], [leg["player_id"]])
    own_home = leg["team"] == leg["home"]
    xo = f["xo_h"] if own_home else f["xo_a"]
    xk = f["xo_a"] if own_home else f["xo_h"]
    p = f["players"][leg["player_id"]]
    ok = min(f["nh"], f["na"]) >= MIN_TEAM_GAMES
    flags = []
    if ok and xo / f["lo"] >= IDX_HIGH:
        flags.append("PP_CHANCES_HIGH")
    if ok and xo / f["lo"] <= IDX_LOW:
        flags.append("PP_CHANCES_LOW")
    if ok and xk / f["lo"] >= IDX_HIGH:
        flags.append("SHORTHANDED_HIGH")
    if not ok:
        flags.append("THIN_TEAM_HISTORY")
    if p["n"] < MIN_PLAYER_GAMES:
        flags.append("THIN_PLAYER_HISTORY")
    return {
        "feature_version": FEATURE_VERSION, "run_ts": run_ts,
        "slate_date": leg["slate_date"], "game_id": leg["game_id"],
        "team": leg["team"], "player_id": leg["player_id"], "player": leg.get("player"),
        "market": leg["market"], "side": leg["side"], "rung": leg["rung"],
        "ask": leg.get("ask"), "bid": leg.get("bid"), "cal_p": leg.get("cal_p"),
        "n_home_games": f["nh"], "n_away_games": f["na"], "league_ppo": round(f["lo"], 4),
        "xo": round(xo, 4), "xk": round(xk, 4),
        "xo_idx": round(xo / f["lo"], 4), "xk_idx": round(xk / f["lo"], 4),
        "player_games": p["n"], "dr60": round(p["dr60"], 4), "tk60": round(p["tk60"], 4),
        "flags": flags, "stake_usd": 0.0, "action": "LOG_ONLY",
        # filled by the grader after the game, never before:
        "result": None, "own_ppo": None, "own_pko": None,
        "player_drawn": None, "player_taken": None,
    }


def selftest():
    pen = [json.loads(l) for l in open(os.path.join(HERE, "pen.jsonl"))]
    ref = {g["gid"]: g for g in pen}
    feat = {}
    for l in open(os.path.join(HERE, "feat.jsonl")):
        r = json.loads(l)
        if r.get("k") == "g":
            feat[r["gid"]] = r
    trace = {}
    build_state(trace=trace)
    bad = 0
    for gid, (g, f) in trace.items():
        r, q = ref[gid], feat[gid]
        if (g["ppo_h"], g["ppo_a"]) != (r["ppo_h"], r["ppo_a"]):
            bad += 1
        if abs(f["xo_h"] - q["xo_h"]) > 1e-9 or abs(f["xo_a"] - q["xo_a"]) > 1e-9:
            bad += 1
    total = sum(g["ppo_h"] + g["ppo_a"] for g, _ in trace.values())
    ok = bad == 0 and len(trace) == 600 and total == 3559
    print("PASS" if ok else "FAIL bad=%d games=%d chances=%s" % (bad, len(trace), total))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs", help="JSONL of candidate legs (see shadow_row)")
    ap.add_argument("--slate-date", help="YYYY-MM-DD; games on or after it are not used")
    ap.add_argument("--run-ts", default="")
    ap.add_argument("--out", help="shadow JSONL to append to (under research/ only)")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    if not (a.legs and a.slate_date and a.out):
        ap.error("--legs, --slate-date and --out are required")
    if not os.path.abspath(a.out).startswith(os.path.abspath("research") + os.sep):
        ap.error("--out must be under research/")
    st = build_state(before_date=a.slate_date)
    with open(a.legs) as fh, open(a.out, "a") as out:
        for line in fh:
            out.write(json.dumps(shadow_row(st, json.loads(line), a.run_ts)) + "\n")


if __name__ == "__main__":
    main()
