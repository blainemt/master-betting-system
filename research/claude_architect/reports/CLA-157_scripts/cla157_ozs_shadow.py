#!/usr/bin/env python3
"""CLA-157 offensive-zone start index: shadow builder (prototype).

NOT EXECUTED in the research runner (python3 is refused there). Run
`python3 cla157_ozs_shadow.py --selftest` before any other use.

Research / shadow only. Reads NHL play-by-play JSON files and one MoneyPuck
prior-season CSV, writes one JSONL row per skater for a slate. It never opens
a database, never places an order, never edits production files.

Feature (report section 3):
  twin count  : for every 5-on-5 faceoff, each skater who appears in any
                event from the faceoff up to 40 seconds later (and before the
                next faceoff) is credited with one on-ice faceoff in the zone
                seen from the skater's own team.
  rel_twin    : O / (O + D) minus the as-of mean of the skater's position
                group (F or D) over the skaters on the slate.
  rel_prior   : prior-season MoneyPuck 5on5 oZoneShiftStarts /
                (oZone + dZone) minus the position-group mean (needs >= 40).
  ozs_idx     : n/(n+K) * rel_twin + K/(n+K) * rel_prior, n = O + D, K = 30.
"""
import argparse
import csv
import glob
import json
import sys
from collections import defaultdict

K_SHRINK = 30
WINDOW_S = 40
MIN_PRIOR_STARTS = 40
MIN_TEAM_GAMES = 5
HOME_EDGE_CUT = 0.017
PLAYER_KEYS = (
    "winningPlayerId", "losingPlayerId", "shootingPlayerId", "scoringPlayerId",
    "assist1PlayerId", "assist2PlayerId", "blockingPlayerId", "hittingPlayerId",
    "hitteePlayerId", "playerId", "committedByPlayerId", "drawnByPlayerId",
)
FLIP = {"O": "D", "D": "O", "N": "N"}


def _secs(play):
    mm, ss = play["timeInPeriod"].split(":")
    return (play["periodDescriptor"]["number"] - 1) * 1200 + int(mm) * 60 + int(ss)


def game_counts(game):
    """Return {player_id: {"O": n, "D": n, "N": n}} for 5-on-5 faceoffs and
    team faceoff counts seen from the home side."""
    home_id = game["homeTeam"]["id"]
    side, pos = {}, {}
    for r in game["rosterSpots"]:
        side[r["playerId"]] = "h" if r["teamId"] == home_id else "a"
        pos[r["playerId"]] = r["positionCode"]
    out = defaultdict(lambda: {"O": 0, "D": 0, "N": 0})
    team = {"O": 0, "D": 0, "N": 0}
    cur, seen = None, set()
    for p in game["plays"]:
        if p["periodDescriptor"].get("periodType") == "SO" or "details" not in p:
            continue
        d = p["details"]
        t = _secs(p)
        if p["typeDescKey"] == "faceoff":
            z = d.get("zoneCode", "N")
            # zoneCode is written from the faceoff winner's side
            zh = z if d.get("eventOwnerTeamId") == home_id else FLIP[z]
            five = p.get("situationCode", "1551") == "1551"
            cur, seen = {"t": t, "zh": zh, "five": five}, set()
            if five:
                team[zh] += 1
        if cur is None or not cur["five"] or t - cur["t"] > WINDOW_S:
            continue
        for k in PLAYER_KEYS:
            pid = d.get(k)
            if pid is None or pid in seen or pid not in side or pos[pid] == "G":
                continue
            seen.add(pid)
            z = cur["zh"] if side[pid] == "h" else FLIP[cur["zh"]]
            out[pid][z] += 1
    return dict(out), team, side, pos


def load_prior(csv_path):
    """MoneyPuck skaters CSV, prior season, situation == 5on5."""
    prior = {}
    with open(csv_path, newline="") as fh:
        for r in csv.DictReader(fh):
            if r["situation"] != "5on5":
                continue
            o, d = float(r["I_F_oZoneShiftStarts"]), float(r["I_F_dZoneShiftStarts"])
            if o + d >= MIN_PRIOR_STARTS:
                prior[int(r["playerId"])] = (o / (o + d), "D" if r["position"] == "D" else "F")
    return prior


def build_state(games, before_date):
    """Sum twin counts and team faceoff counts over games dated strictly
    before `before_date`. Returns (skater_state, team_state)."""
    state = defaultdict(lambda: {"O": 0, "D": 0, "N": 0, "pg": "F"})
    tstate = defaultdict(lambda: {"O": 0, "D": 0, "g": 0})
    for g in games:
        if g["gameDate"] >= before_date:
            continue
        counts, team, _side, pos = game_counts(g)
        for pid, c in counts.items():
            s = state[pid]
            s["O"] += c["O"]
            s["D"] += c["D"]
            s["N"] += c["N"]
            s["pg"] = "D" if pos[pid] == "D" else "F"
        h, a = tstate[g["homeTeam"]["abbrev"]], tstate[g["awayTeam"]["abbrev"]]
        h["O"] += team["O"]
        h["D"] += team["D"]
        h["g"] += 1
        a["O"] += team["D"]   # the home side's defensive zone is the away side's offensive zone
        a["D"] += team["O"]
        a["g"] += 1
    return state, tstate


def team_share(tstate, team):
    t = tstate.get(team)
    if t is None or t["g"] < MIN_TEAM_GAMES or t["O"] + t["D"] == 0:
        return None
    return t["O"] / (t["O"] + t["D"])


def index_rows(state, tstate, prior, slate_players, cuts, asof):
    """slate_players: list of dicts with player_id, game_id, team, opp,
    pos_group and is_home."""
    def pos_mean(pg):
        o = sum(state[p["player_id"]]["O"] for p in slate_players if p["pos_group"] == pg)
        d = sum(state[p["player_id"]]["D"] for p in slate_players if p["pos_group"] == pg)
        return o / (o + d) if o + d > 0 else 0.5

    def prior_mean(pg):
        v = [prior[p["player_id"]][0] for p in slate_players
             if p["pos_group"] == pg and p["player_id"] in prior]
        return sum(v) / len(v) if v else 0.5

    tm = {pg: pos_mean(pg) for pg in ("F", "D")}
    pm = {pg: prior_mean(pg) for pg in ("F", "D")}
    rows = []
    for p in slate_players:
        s = state[p["player_id"]]
        n = s["O"] + s["D"]
        rel_twin = (s["O"] / n - tm[p["pos_group"]]) if n > 0 else 0.0
        has_prior = p["player_id"] in prior
        rel_prior = (prior[p["player_id"]][0] - pm[p["pos_group"]]) if has_prior else 0.0
        idx = n / (n + K_SHRINK) * rel_twin + K_SHRINK / (n + K_SHRINK) * rel_prior
        terc = 0 if idx < cuts[0] else (1 if idx < cuts[1] else 2)
        ts, os_ = team_share(tstate, p["team"]), team_share(tstate, p["opp"])
        edge = (ts - os_) if ts is not None and os_ is not None else None
        rows.append({
            "schema": "cla157_ozs_shadow_v1", "asof": asof, "game_id": p["game_id"],
            "player_id": p["player_id"], "team": p["team"], "opp": p["opp"],
            "pos_group": p["pos_group"], "twin_oz": s["O"], "twin_dz": s["D"],
            "twin_nz": s["N"], "n_twin": n, "rel_twin": round(rel_twin, 4),
            "rel_prior": round(rel_prior, 4) if has_prior else None,
            "ozs_idx": round(idx, 4), "ozs_tercile": terc, "cuts": list(cuts),
            "team_oz_share": round(ts, 4) if ts is not None else None,
            "opp_oz_share": round(os_, 4) if os_ is not None else None,
            "team_edge": round(edge, 4) if edge is not None else None,
            "flag_low_ozs_points_no_watch": bool(terc == 0 and p["pos_group"] == "F"),
            "flag_low_ozs_sog_floor_note": bool(terc == 0),
            "flag_home_edge_watch": bool(p.get("is_home") and edge is not None
                                         and edge >= HOME_EDGE_CUT),
            "shadow_only": True, "graded": None,
        })
    return rows


def _selftest():
    def fo(t, zone, owner, w, l, code="1551"):
        return {"typeDescKey": "faceoff", "timeInPeriod": "%02d:%02d" % (t // 60, t % 60),
                "periodDescriptor": {"number": 1, "periodType": "REG"}, "situationCode": code,
                "details": {"zoneCode": zone, "eventOwnerTeamId": owner,
                            "winningPlayerId": w, "losingPlayerId": l}}

    def shot(t, pid, owner):
        return {"typeDescKey": "shot-on-goal", "timeInPeriod": "%02d:%02d" % (t // 60, t % 60),
                "periodDescriptor": {"number": 1, "periodType": "REG"}, "situationCode": "1551",
                "details": {"zoneCode": "O", "eventOwnerTeamId": owner, "shootingPlayerId": pid}}

    game = {"gameDate": "2026-10-01", "homeTeam": {"id": 1, "abbrev": "H"},
            "awayTeam": {"id": 2, "abbrev": "A"},
            "rosterSpots": [{"playerId": 11, "teamId": 1, "positionCode": "C"},
                            {"playerId": 12, "teamId": 1, "positionCode": "D"},
                            {"playerId": 21, "teamId": 2, "positionCode": "C"},
                            {"playerId": 22, "teamId": 2, "positionCode": "L"}],
            "plays": [fo(0, "O", 1, 11, 21),      # home wins in home OZ
                      shot(10, 12, 1),             # inside 40 s: credited
                      shot(55, 22, 2),             # 55 s later: not credited
                      fo(100, "O", 2, 21, 11),     # away wins in away OZ = home DZ
                      shot(120, 22, 2),            # credited to away winger as O
                      fo(200, "O", 1, 11, 21, "1541")]}  # not 5-on-5: ignored
    counts, team, _s, _p = game_counts(game)
    assert counts[11] == {"O": 1, "D": 1, "N": 0}, counts[11]
    assert counts[21] == {"O": 1, "D": 1, "N": 0}, counts[21]
    assert counts[12] == {"O": 1, "D": 0, "N": 0}, counts[12]
    assert counts[22] == {"O": 1, "D": 0, "N": 0}, counts[22]
    assert team == {"O": 1, "D": 1, "N": 0}, team
    state, tstate = build_state([game], "2026-10-02")
    st0, ts0 = build_state([game], "2026-10-01")
    assert len(st0) == 0 and len(ts0) == 0, "same-day game must not enter the state"
    assert tstate["H"] == {"O": 1, "D": 1, "g": 1} and tstate["A"] == {"O": 1, "D": 1, "g": 1}
    slate = [{"player_id": 11, "game_id": 9, "team": "H", "opp": "A", "pos_group": "F", "is_home": True},
             {"player_id": 22, "game_id": 9, "team": "A", "opp": "H", "pos_group": "F", "is_home": False}]
    rows = index_rows(state, tstate, {11: (0.60, "F")}, slate, (-0.033, 0.057), "2026-10-02T00:00:00Z")
    assert rows[0]["n_twin"] == 2 and rows[1]["n_twin"] == 1
    assert rows[0]["rel_prior"] == 0.0 and rows[1]["rel_prior"] is None
    assert rows[0]["team_edge"] is None, "under five team games the edge must be null"
    assert not rows[0]["flag_home_edge_watch"]
    assert all(r["shadow_only"] for r in rows)
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--pbp-glob", help="play-by-play JSON files for the season so far")
    ap.add_argument("--prior-csv", help="MoneyPuck skaters CSV for the previous season")
    ap.add_argument("--slate-json", help="list of {player_id, game_id, team, opp, pos_group}")
    ap.add_argument("--slate-date", help="YYYY-MM-DD; only earlier games are used")
    ap.add_argument("--cuts", default="-0.033,0.057", help="tercile cuts learned on earlier dates")
    ap.add_argument("--out", help="output JSONL (shadow directory only)")
    a = ap.parse_args()
    if a.selftest:
        _selftest()
        return 0
    games = [json.load(open(f)) for f in sorted(glob.glob(a.pbp_glob))]
    prior = load_prior(a.prior_csv)
    slate = json.load(open(a.slate_json))
    cuts = tuple(float(x) for x in a.cuts.split(","))
    state, tstate = build_state(games, a.slate_date)
    with open(a.out, "w") as fh:
        for r in index_rows(state, tstate, prior, slate, cuts, a.slate_date + "T00:00:00Z"):
            fh.write(json.dumps(r) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
