#!/usr/bin/env python3
"""CLA-143 prototype: drive / paint-touch twins from ESPN NBA play-by-play, strictly as-of.

STATUS: PROTOTYPE, NEVER EXECUTED. Python was refused in the research runner on 2026-12-26,
so every number in the CLA-143 report came from the single-line jq programs in README.md.
This file restates the same logic for a future shadow logger. Run `--selftest` first and
compare `--build` output against feat143_all.jsonl before trusting it.

Read-only on data/. Writes only where --out points. No database, no network, no orders.

Twin definitions (free play-by-play proxies, NOT NBA tracking):
  drive FGA        field-goal attempt whose ESPN play type contains "Driving"
  paint FGA        2-point attempt with 17 <= x <= 33 and -6 <= y <= 14 (ESPN half-court feet)
  rim FGA          2-point attempt within 4.5 ft of (25, 1.5)
  SF trip drawn    first free throw of a trip that follows a "Shooting Foul" play
  paint touch twin paint FGA + paint-located shooting-foul trips of 2 or 3 shots
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

PAINT_X = (17, 33)
PAINT_Y = (-6, 14)
HOOP = (25.0, 1.5)
RIM_R2 = 4.5 ** 2
MIN_PLAYER_GAMES = 5
MIN_TEAM_GAMES = 5
K_MIN = 100.0      # pseudo-minutes for per-36 rates
K_TEAM = 5.0       # pseudo-games for team rates
FT1 = re.compile(r"Free Throw - 1 of (\d)")


def in_paint(x, y):
    return x is not None and y is not None and PAINT_X[0] <= x <= PAINT_X[1] and PAINT_Y[0] <= y <= PAINT_Y[1]


def et_date(iso):
    """ESPN start time (UTC) -> US Eastern standard date string (UTC-5, as in the jq pass)."""
    dt = datetime.strptime(iso[:16] + ":00Z", "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (dt - timedelta(hours=5)).strftime("%Y-%m-%d")


def extract_game(s):
    """One ESPN summary dict -> {id, date, teams: {abbr: counts}, players: [rows]}."""
    comp = s["header"]["competitions"][0]
    if comp["status"]["type"]["name"] != "STATUS_FINAL":
        return None
    pc = defaultdict(lambda: defaultdict(int))   # athlete id -> counts
    tc = defaultdict(lambda: defaultdict(int))   # team id -> counts
    pending = None                               # last shooting foul not yet matched to a trip
    for p in s.get("plays") or []:
        tt = (p.get("type") or {}).get("text") or ""
        parts = p.get("participants") or []
        aid = (parts[0].get("athlete") or {}).get("id") if parts else None
        tid = (p.get("team") or {}).get("id")
        xy = p.get("coordinate") or {}
        x, y = xy.get("x"), xy.get("y")
        if tt == "Shooting Foul":
            pending = {"paint": in_paint(x, y)}
            continue
        m = FT1.search(tt)
        if m and aid:
            n = int(m.group(1))
            pc[aid]["trips"] += 1
            if pending is not None:
                pc[aid]["sft"] += 1
                tc[tid]["sft"] += 1
                if pending["paint"] and n >= 2:
                    pc[aid]["sftp2"] += 1
            pending = None
            continue
        if p.get("shootingPlay") and "Free Throw" not in tt and aid:
            made = bool(p.get("scoringPlay"))
            three = p.get("pointsAttempted") == 3
            pa = (not three) and in_paint(x, y)
            ra = (not three) and x is not None and (x - HOOP[0]) ** 2 + (y - HOOP[1]) ** 2 <= RIM_R2
            drv = "Driving" in tt
            for k, on in (("pfa", pa), ("ra", ra), ("drv", drv)):
                if on:
                    pc[aid][k] += 1
                    tc[tid][k] += 1
                    if made:
                        pc[aid][k + "m"] += 1
                        tc[tid][k + "m"] += 1
            tc[tid]["fga"] += 1
            if made and len(parts) > 1 and "assists)" in (p.get("text") or "") and pa:
                ast = (parts[1].get("athlete") or {}).get("id")
                if ast:
                    pc[ast]["apa"] += 1
    teams, players = {}, []
    for c in comp["competitors"]:
        teams[c["team"]["abbreviation"]] = dict(tc[c["team"]["id"]], ha=c["homeAway"])
    for t in (s.get("boxscore") or {}).get("players") or []:
        st = t["statistics"][0]
        names = st["names"]
        for a in st.get("athletes") or []:
            v = a.get("stats") or []
            if not v:
                continue
            g = lambda k: v[names.index(k)] if k in names else "0"
            num = lambda z: float(z) if str(z).replace(".", "", 1).isdigit() else 0.0
            fg, ft = g("FG").split("-"), g("FT").split("-")
            aid = a["athlete"]["id"]
            row = {"t": t["team"]["abbreviation"], "id": aid, "n": a["athlete"]["displayName"],
                   "min": num(g("MIN")), "pts": num(g("PTS")), "reb": num(g("REB")), "ast": num(g("AST")),
                   "fga": num(fg[1]) if len(fg) > 1 else 0.0, "ftm": num(ft[0])}
            for k in ("drv", "drvm", "pfa", "pfam", "ra", "sft", "sftp2", "apa", "trips"):
                row[k] = pc[aid][k]
            players.append(row)
    return {"id": s["header"]["id"], "date": et_date(comp["date"]), "teams": teams, "players": players}


class AsOf:
    """Season-to-date sums. Call features() for every game of a date BEFORE update() of that date."""

    def __init__(self):
        self.P = defaultdict(lambda: defaultdict(float))
        self.L5 = defaultdict(list)
        self.T = defaultdict(lambda: defaultdict(float))
        self.L = defaultdict(float)

    def _lg(self, k):
        return self.L[k] / max(self.L["tg"], 1.0)

    def _team(self, own, opp):
        A, B = self.T[own], self.T[opp]
        tpg = lambda s, g, l: (s + K_TEAM * l) / (g + K_TEAM)
        lp, ls, ld = self._lg("pfa"), self._lg("sft"), self._lg("drv")
        return {
            "opa": math.log(tpg(B["opfa"], B["g"], lp) / lp),
            "osf": math.log(tpg(B["osft"], B["g"], ls) / ls),
            "odrv": math.log(tpg(B["odrv"], B["g"], ld) / ld),
            "tpa": math.log(tpg(A["pfa"], A["g"], lp) / lp),
            "opm": math.log(((B["opfm"] + K_TEAM * self._lg("pfam")) / (B["opfa"] + K_TEAM * lp))
                            / (self.L["pfam"] / self.L["pfa"])),
        }

    def features(self, game):
        out = []
        abbr = list(game["teams"])
        lm = self.L["tg"] * 240.0
        for p in game["players"]:
            h = self.P[p["id"]]
            opp = [a for a in abbr if a != p["t"]][0]
            if p["min"] <= 0 or h["g"] < MIN_PLAYER_GAMES:
                continue
            if self.T[p["t"]]["g"] < MIN_TEAM_GAMES or self.T[opp]["g"] < MIN_TEAM_GAMES:
                continue
            l5 = self.L5[p["id"]]
            pm = 0.5 * sum(l5) / len(l5) + 0.5 * h["min"] / h["g"]
            per36 = lambda s, l: (s + K_MIN * l / lm) / (h["min"] + K_MIN) * 36.0
            m = self._team(p["t"], opp)
            f = {
                "drive36": per36(h["drv"], self.L["drv"]),
                "paint36": per36(h["pfa"] + h["sftp2"], self.L["pfa"] + self.L["sftp2"]),
                "rim36": per36(h["ra"], self.L["ra"]),
                "sfd36": per36(h["sft"], self.L["sft"]),
                "apa36": per36(h["apa"], self.L["apa"]),
                "dfr": (h["sft"] + 30 * self.L["sft"] / (self.L["pfa"] + self.L["sft"])) / (h["pfa"] + h["sft"] + 30),
                "ppd": (2 * h["drvm"] + 20 * 2 * self.L["drvm"] / self.L["drv"]) / (h["drv"] + 20),
                "pshare": (h["pfa"] + 9.4) / (h["fga"] + 20),
                "psrc": (2 * h["pfam"] + h["ftm"] + 50 * (2 * self.L["pfam"] + self.L["ftm"]) / self.L["pts"])
                        / (h["pts"] + 50),
            }
            f.update(m)
            f["pms"] = f["psrc"] * (m["opa"] + m["opm"])
            out.append({"gid": game["id"], "date": game["date"], "id": p["id"], "n": p["n"], "t": p["t"],
                        "o": opp, "pm": pm, "hg": h["g"], "f": f})
        return out

    def update(self, game):
        abbr = list(game["teams"])
        for own, opp in ((abbr[0], abbr[1]), (abbr[1], abbr[0])):
            a, b = game["teams"][own], game["teams"][opp]
            T = self.T[own]
            T["g"] += 1
            for k in ("pfa", "pfam", "drv", "sft"):
                T[k] += a.get(k, 0)
                self.L[k] += a.get(k, 0)
            self.L["ra"] += a.get("ra", 0)
            T["opfa"] += b.get("pfa", 0)
            T["opfm"] += b.get("pfam", 0)
            T["odrv"] += b.get("drv", 0)
            T["osft"] += b.get("sft", 0)
            self.L["tg"] += 1
        for p in game["players"]:
            if p["min"] <= 0:
                continue
            h = self.P[p["id"]]
            h["g"] += 1
            for k in ("min", "pts", "fga", "ftm", "drv", "drvm", "pfa", "pfam", "ra", "sft", "sftp2", "apa"):
                h[k] += p[k]
            for k in ("pts", "ftm", "drvm", "sftp2", "apa"):
                self.L[k] += p[k]
            self.L5[p["id"]] = (self.L5[p["id"]] + [p["min"]])[-5:]


def shadow_row(feat, leg, th):
    """Shadow record for one candidate leg. Never changes a probability, a gate or a stake."""
    f = feat["f"]
    ter = lambda v, cut: 0 if v < cut[0] else (1 if v < cut[1] else 2)
    return {
        "schema": "cla143_drive_paint_shadow_v1",
        "ticker": leg.get("ticker"), "slate_date": feat["date"], "espn_game_id": feat["gid"],
        "athlete_id": feat["id"], "side": leg.get("side"), "market": leg.get("market"), "rung": leg.get("thr"),
        "bid": leg.get("bid"), "ask": leg.get("ask"),
        "mid": None if leg.get("bid") is None else (leg["ask"] + leg["bid"]) / 2,
        "width_ok": leg.get("bid") is not None and leg["ask"] - leg["bid"] < 0.05,
        "drive36": f["drive36"], "paint36": f["paint36"], "sfd36": f["sfd36"], "apa36": f["apa36"],
        "opa": f["opa"], "osf": f["osf"], "pms": f["pms"],
        "sfd_tercile": ter(f["sfd36"], th["sfd36"]), "drive_tercile": ter(f["drive36"], th["drive36"]),
        "flag_driver_no_ceiling": leg.get("side") == "no" and ter(f["sfd36"], th["sfd36"]) == 2,
        "action": "LOG_ONLY", "prior_games": feat["hg"], "result": None,
    }


def build(pattern):
    games = []
    for path in sorted(glob.glob(pattern)):
        with open(path) as fh:
            g = extract_game(json.load(fh))
        if g and len(g["teams"]) == 2:
            games.append(g)
    games.sort(key=lambda g: (g["date"], g["id"]))
    state, rows, i = AsOf(), [], 0
    while i < len(games):
        j = i
        while j < len(games) and games[j]["date"] == games[i]["date"]:
            j += 1
        for g in games[i:j]:          # features first: nothing from this date is in the state
            rows.extend(state.features(g))
        for g in games[i:j]:
            state.update(g)
        i = j
    return rows


def selftest():
    assert in_paint(24, 3) and not in_paint(4, 13) and not in_paint(25, 20)
    assert et_date("2026-11-05T00:00Z") == "2026-11-04"
    st = AsOf()
    g = {"id": "1", "date": "2026-11-01", "teams": {"AAA": {"pfa": 40, "pfam": 22, "drv": 18, "sft": 10, "ra": 28, "ha": "home"},
                                                   "BBB": {"pfa": 44, "pfam": 25, "drv": 20, "sft": 11, "ra": 30, "ha": "away"}},
         "players": [{"t": "AAA", "id": "p1", "n": "Test One", "min": 30, "pts": 20, "reb": 5, "ast": 4, "fga": 15, "ftm": 4,
                      "drv": 5, "drvm": 3, "pfa": 8, "pfam": 5, "ra": 6, "sft": 3, "sftp2": 2, "apa": 2, "trips": 3}]}
    assert st.features(g) == [], "no features before any history"
    for _ in range(5):
        st.update(g)
    rows = st.features(g)
    assert len(rows) == 1 and 3.0 < rows[0]["f"]["drive36"] < 6.5, rows
    row = shadow_row(rows[0], {"side": "no", "market": "player_assists", "thr": 8, "bid": 0.92, "ask": 0.94},
                     {"sfd36": (1.17, 1.75), "drive36": (1.94, 3.08)})
    assert row["action"] == "LOG_ONLY" and row["width_ok"]
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--build", help="glob of ESPN NBA summary JSON files, e.g. 'data/raw/nba_v2/summary/*.json'")
    ap.add_argument("--out", default="-")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        sys.exit(0)
    if a.build:
        out = sys.stdout if a.out == "-" else open(a.out, "w")
        for r in build(a.build):
            out.write(json.dumps(r) + "\n")
