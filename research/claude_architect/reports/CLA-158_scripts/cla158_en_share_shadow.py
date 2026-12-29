#!/usr/bin/env python3
"""CLA-158 empty-net share: shadow prototype (state extraction, as-of indices, flip tag).

NOT EXECUTED in the authoring session (Python was refused in that runner; all report
numbers came from inline jq). Run `python3 cla158_en_share_shadow.py --selftest` first
and expect PASS.

Reads NHL play-by-play JSON files only. Never opens a SQLite database. Writes nothing
unless --out is given, and then only under research/shadow/. No live path reads its output.
The indices are logged, never applied to a probability: CLA-158 rejected the tilt.
"""
import argparse
import glob
import json
import os
import sys
from collections import defaultdict

# Frozen constants (CLA-158 section 3.4): state shares of points / SOG before 2026-11-01.
W_PE, W_PX, W_SE, W_SX = 0.0454, 0.0339, 0.0061, 0.0256
K_EV, K_GM = 20.0, 10.0  # prior weights: involvement events, team games
ID_KEYS = (
    "winningPlayerId", "losingPlayerId", "hittingPlayerId", "hitteePlayerId",
    "shootingPlayerId", "blockingPlayerId", "playerId", "scoringPlayerId",
    "assist1PlayerId", "assist2PlayerId", "committedByPlayerId", "drawnByPlayerId",
)
SUM_KEYS = ("ev", "eo", "xo", "g", "a", "s", "g_eo", "a_eo", "s_eo", "g_xo", "a_xo", "s_xo")


def _secs(play):
    m, s = play["timeInPeriod"].split(":")
    return (play["periodDescriptor"]["number"] - 1) * 1200 + int(m) * 60 + int(s)


def extract_game(g):
    """Seconds by state per side and per-skater involvement / stat parts for one game."""
    hid = g["homeTeam"]["id"]
    roster = {r["playerId"]: ("h" if r["teamId"] == hid else "a", r["positionCode"])
              for r in g["rosterSpots"]}
    plays = [p for p in g["plays"] if p["periodDescriptor"]["periodType"] != "SO"]
    sec = {"h": {"en_for": 0, "x6": 0}, "a": {"en_for": 0, "x6": 0}}
    P = defaultdict(lambda: defaultdict(int))
    for i, p in enumerate(plays):
        sc = p.get("situationCode") or "1551"  # away goalie, away skaters, home skaters, home goalie
        ap, hp = sc[0] == "0", sc[3] == "0"
        nxt = plays[i + 1] if i + 1 < len(plays) else None
        same = nxt is not None and nxt["periodDescriptor"]["number"] == p["periodDescriptor"]["number"]
        dur = _secs(nxt) - _secs(p) if same else 0
        if ap:
            sec["h"]["en_for"] += dur
            sec["a"]["x6"] += dur
        if hp:
            sec["a"]["en_for"] += dur
            sec["h"]["x6"] += dur
        d = p.get("details") or {}
        ty = p["typeDescKey"]
        for key in ID_KEYS:
            pid = d.get(key)
            if pid is None or pid not in roster:
                continue
            side = roster[pid][0]
            enf = int((side == "h" and ap) or (side == "a" and hp))  # opposing goalie pulled
            own = int((side == "h" and hp) or (side == "a" and ap))  # own goalie pulled
            r = P[pid]
            r["ev"] += 1
            r["eo"] += enf
            r["xo"] += own
            if ty == "goal" and key == "scoringPlayerId":
                r["g"] += 1
                r["s"] += 1
                r["g_eo"] += enf
                r["s_eo"] += enf
                r["g_xo"] += own
                r["s_xo"] += own
            if ty == "goal" and key in ("assist1PlayerId", "assist2PlayerId"):
                r["a"] += 1
                r["a_eo"] += enf
                r["a_xo"] += own
            if ty == "shot-on-goal" and key == "shootingPlayerId":
                r["s"] += 1
                r["s_eo"] += enf
                r["s_xo"] += own
    skaters = {}
    for pid, (side, pos) in roster.items():
        if pos == "G":
            continue
        row = {k: int(P[pid].get(k, 0)) for k in SUM_KEYS}
        row.update(side=side, pos=pos)
        skaters[pid] = row
    return {"id": g["id"], "d": g["gameDate"], "h": g["homeTeam"]["abbrev"],
            "a": g["awayTeam"]["abbrev"], "sec": sec, "P": skaters}


def indices(A, T, O, L):
    """As-of indices. A: player prior sums {ev, tev, eo, teo, xo, txo}; T, O: team and
    opponent prior sums {n, seo, sxo}; L: league prior sums {seo, n} (n = team-games)."""
    evsh = A["ev"] / A["tev"]
    reo = ((A["eo"] + K_EV * evsh) / (A["teo"] + K_EV)) / evsh
    rxo = ((A["xo"] + K_EV * evsh) / (A["txo"] + K_EV)) / evsh
    ls = L["seo"] / L["n"]
    tseo = (T["seo"] + K_GM * ls) / (T["n"] + K_GM)
    osxo = (O["sxo"] + K_GM * ls) / (O["n"] + K_GM)
    tsxo = (T["sxo"] + K_GM * ls) / (T["n"] + K_GM)
    oseo = (O["seo"] + K_GM * ls) / (O["n"] + K_GM)
    ceo = tseo * osxo / ls ** 2
    cxo = tsxo * oseo / ls ** 2
    return {
        "evsh": evsh, "reo": reo, "rxo": rxo, "ceo": ceo, "cxo": cxo,
        "xeo": reo * ceo, "xxo": rxo * cxo,
        "Fp": 1 + W_PE * reo * (ceo - 1) + W_PX * rxo * (cxo - 1),
        "Fs": 1 + W_SE * reo * (ceo - 1) + W_SX * rxo * (cxo - 1),
    }


def build_asof(games):
    """Walk forward by date. Yields (game, player_id, prior_player, prior_team, prior_opp,
    prior_league); every prior uses games on strictly earlier dates only."""
    pl = defaultdict(lambda: defaultdict(float))
    tm = defaultdict(lambda: defaultdict(float))
    lg = defaultdict(float)
    by_date = defaultdict(list)
    for g in games:
        by_date[g["d"]].append(g)
    for d in sorted(by_date):
        day = sorted(by_date[d], key=lambda x: x["id"])
        for g in day:  # emit with the state before this date
            for pid, r in g["P"].items():
                t, o = (g["h"], g["a"]) if r["side"] == "h" else (g["a"], g["h"])
                yield g, pid, dict(pl[pid]), dict(tm[t]), dict(tm[o]), dict(lg)
        for g in day:  # then update
            tot = {s: defaultdict(int) for s in ("h", "a")}
            for r in g["P"].values():
                for k in ("ev", "eo", "xo"):
                    tot[r["side"]][k] += r[k]
            for pid, r in g["P"].items():
                a = pl[pid]
                a["n"] += 1
                for k in ("ev", "eo", "xo"):
                    a[k] += r[k]
                a["tev"] += tot[r["side"]]["ev"]
                a["teo"] += tot[r["side"]]["eo"]
                a["txo"] += tot[r["side"]]["xo"]
            for side, abbr in (("h", g["h"]), ("a", g["a"])):
                tm[abbr]["n"] += 1
                tm[abbr]["seo"] += g["sec"][side]["en_for"]
                tm[abbr]["sxo"] += g["sec"][side]["x6"]
            lg["n"] += 2
            lg["seo"] += g["sec"]["h"]["en_for"] + g["sec"]["a"]["en_for"]


def flip_tag(side, k, total, en_for, x6):
    """Post-mortem tag for a settled leg with threshold k (stat >= k is the YES outcome)."""
    cleared = total >= k
    needed = cleared and (total - en_for - x6) < k
    return {
        "flip_en_for": cleared and (total - en_for) < k,
        "flip_6v5": cleared and (total - x6) < k,
        "flip_any": needed,
        "leg_lost_to_state": side == "no" and needed,
        "leg_won_by_state": side == "yes" and needed,
    }


def _selftest():
    # Golden row: CLA-158 report section 9.3 (game 2026020417, player 8481542).
    f = indices({"ev": 306, "tev": 5223, "eo": 7, "teo": 63, "xo": 15, "txo": 122},
                {"n": 25, "seo": 550, "sxo": 1327}, {"n": 25, "seo": 970, "sxo": 453},
                {"seo": 25563, "n": 828})
    gold = {"evsh": 0.058587, "reo": 1.680487, "rxo": 1.943869, "ceo": 0.560223,
            "cxo": 1.791400, "Fp": 1.018599}
    ok = all(abs(f[k] - v) < 5e-6 for k, v in gold.items())
    ok &= flip_tag("no", 2, 2, 1, 0)["leg_lost_to_state"] is True
    ok &= flip_tag("no", 2, 3, 1, 0)["flip_any"] is False
    ok &= flip_tag("yes", 1, 1, 0, 1)["leg_won_by_state"] is True
    ok &= flip_tag("no", 1, 0, 0, 0)["flip_any"] is False
    pd = lambda n: {"number": n, "periodType": "REG"}
    g = {"id": 1, "gameDate": "2026-01-01", "homeTeam": {"id": 10, "abbrev": "HHH"},
         "awayTeam": {"id": 20, "abbrev": "AAA"},
         "rosterSpots": [{"playerId": 1, "teamId": 10, "positionCode": "C"},
                         {"playerId": 2, "teamId": 20, "positionCode": "D"}],
         "plays": [
             {"periodDescriptor": pd(3), "timeInPeriod": "18:30", "situationCode": "0651",
              "typeDescKey": "faceoff", "details": {"winningPlayerId": 2, "losingPlayerId": 1}},
             {"periodDescriptor": pd(3), "timeInPeriod": "19:10", "situationCode": "0651",
              "typeDescKey": "goal", "details": {"scoringPlayerId": 1}},
             {"periodDescriptor": pd(3), "timeInPeriod": "20:00", "situationCode": "1551",
              "typeDescKey": "period-end"}]}
    x = extract_game(g)
    ok &= x["sec"]["h"]["en_for"] == 90 and x["sec"]["a"]["x6"] == 90
    ok &= x["P"][1]["g_eo"] == 1 and x["P"][1]["eo"] == 2 and x["P"][2]["xo"] == 1
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--pbp-dir", help="directory of NHL play-by-play JSON files")
    ap.add_argument("--date", help="emit index rows for games on this date (YYYY-MM-DD)")
    ap.add_argument("--out", help="output JSONL path under research/shadow/nhl_en_share/")
    a = ap.parse_args()
    if a.selftest:
        return _selftest()
    if not (a.pbp_dir and a.date):
        ap.error("--pbp-dir and --date are required unless --selftest")
    games = []
    for fp in sorted(glob.glob(os.path.join(a.pbp_dir, "*.json"))):
        with open(fp) as fh:
            games.append(extract_game(json.load(fh)))
    rows = []
    for g, pid, A, T, O, L in build_asof(games):
        if g["d"] != a.date or A.get("n", 0) < 10 or T.get("n", 0) < 5 or O.get("n", 0) < 5:
            continue
        if not A.get("ev") or not A.get("tev") or not L.get("n"):
            continue
        r = g["P"][pid]
        row = {"schema_version": "cla158.share.v1", "date": g["d"], "game_id": g["id"],
               "player_id": pid, "team": g["h"] if r["side"] == "h" else g["a"],
               "opp": g["a"] if r["side"] == "h" else g["h"], "n_prior_games": int(A["n"])}
        row.update({k: round(v, 6) for k, v in indices(A, T, O, L).items()})
        rows.append(row)
    if a.out:
        if "research/shadow/" not in os.path.abspath(a.out).replace(os.sep, "/"):
            ap.error("--out must be under research/shadow/")
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w") as fh:
            for row in rows:
                fh.write(json.dumps(row) + "\n")
    print(json.dumps({"date": a.date, "rows": len(rows)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
