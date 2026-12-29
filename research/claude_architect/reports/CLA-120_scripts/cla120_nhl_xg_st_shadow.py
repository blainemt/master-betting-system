#!/usr/bin/env python3
"""CLA-120 prototype: as-of NHL expected-goals / special-teams twin and shadow rows.

STATUS: NOT EXECUTED. Python is refused in the research runner, so this file was
written from the jq programs in README.md and has never been run. Run
`python3 cla120_nhl_xg_st_shadow.py --selftest` first; the golden values are the
numbers produced by the jq passes on 2026-12-26.

Research / shadow only. Reads JSON and CSV files, writes one JSONL file. It does
not open any SQLite database, place orders, send RFQs or touch production code.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os
import re
import sys
from collections import defaultdict

# ---------------------------------------------------------------- constants
DIST_CUTS = (8, 15, 22, 30, 40, 55)      # feet
ANG_CUTS = (25, 50)                      # degrees
BIN_PRIOR = 40                           # pseudo-shots toward the distance-band rate
BAND_PRIOR = 50                          # pseudo-shots toward the league rate
TEAM_PRIOR_GAMES = 10
ST_PRIOR_SECONDS = 3000
GOALIE_K_CUR = 1000                      # current-season shrinkage, unblocked shots
GOALIE_K_CMB = 1500
PRIOR_SEASON_WEIGHT = 0.5
MIN_TEAM_GAMES = 8
LG_PP_XG_PER60 = 6.766                   # league power-play xG per 60, Dec 22 state

# Opponent even-strength xG against per game (twin scale). From ladder rows before Dec 3.
OXA_TIGHT_BELOW = 2.0975
OXA_LEAKY_FROM = 2.2126
# Team expected power-play xG for a game (twin scale). From block 1 (Nov 12 to 22).
STXT_HOT_FROM = 0.6259
PP1_SHARE = 0.12                         # power-play shot-attempt share (CLA-083 flag)

# Shadow logit offsets on P(YES k+ points), relative to the model. Half of the pooled
# descriptive offsets in report section 5.4. NOT promoted; logged only.
SHADOW_OFFSETS = {
    ("pp1", "TIGHT"): -0.16, ("pp1", "MID"): 0.0, ("pp1", "LEAKY"): +0.13,
    ("other", "TIGHT"): -0.13, ("other", "MID"): 0.0, ("other", "LEAKY"): 0.0,
}
VENDOR_TEAM_MAP = {"L.A": "LAK", "N.J": "NJD", "S.J": "SJS", "T.B": "TBL"}


# ---------------------------------------------------------------- xG bins
def dist_band(d: float) -> int:
    for i, c in enumerate(DIST_CUTS):
        if d < c:
            return i
    return len(DIST_CUTS)


def ang_band(a: float) -> int:
    for i, c in enumerate(ANG_CUTS):
        if a < c:
            return i
    return len(ANG_CUTS)


def strength_class(s: str) -> str:
    return "e" if s == "ev" else ("s" if s == "sh" else "p")


def bin_key(strength: str, dist: float, ang: float, rebound: int) -> str:
    return f"{strength_class(strength)}{dist_band(dist)}{ang_band(ang)}{int(rebound)}"


def shot_geometry(x: float, y: float, zone: str) -> tuple:
    ax, ay = abs(x), abs(y)
    dx = abs(89 - ax) if zone == "O" else abs(89 + ax)
    dist = math.hypot(dx, ay)
    ang = math.degrees(math.atan2(ay, max(dx, 0.5)))
    return round(dist), round(ang)


def strength_for(side: str, code: str) -> str:
    """situationCode digits: away goalie, away skaters, home skaters, home goalie."""
    if side == "h":
        own_g, own_s, opp_g, opp_s = code[3], int(code[2]), code[0], int(code[1])
    else:
        own_g, own_s, opp_g, opp_s = code[0], int(code[1]), code[3], int(code[2])
    if opp_g == "0":
        return "en"
    if own_g == "0":
        return "x6"
    if own_s > opp_s:
        return "pp"
    if own_s < opp_s:
        return "sh"
    return "ev"


class XgState:
    """Walk-forward state. Call value_game() BEFORE update_game() for each game,
    games sorted by (date, game id)."""

    def __init__(self):
        self.bins = defaultdict(lambda: [0, 0])
        self.bands = defaultdict(lambda: [0, 0])
        self.league = [0, 0]
        self.goalies = defaultdict(lambda: {"fa": 0, "x": 0.0, "g": 0})
        self.teams = defaultdict(lambda: dict(n=0, xf=0.0, xa=0.0, ppx=0.0, pps=0, pkx=0.0, pks=0))
        self.lg = dict(tg=0, ev=0.0, ppx=0.0, pps=0)

    # ---- shot value
    def xg(self, key: str) -> float:
        lr = self.league[1] / self.league[0] if self.league[0] >= 500 else 0.065
        band = self.bands[key[1]]
        band_rate = (band[1] + BAND_PRIOR * lr) / (band[0] + BAND_PRIOR)
        b = self.bins[key]
        return (b[1] + BIN_PRIOR * band_rate) / (b[0] + BIN_PRIOR)

    # ---- league running means
    def lg_ev(self) -> float:
        return self.lg["ev"] / self.lg["tg"] if self.lg["tg"] >= 60 else 2.2

    def lg_pp_rate(self) -> float:
        return self.lg["ppx"] / self.lg["pps"] if self.lg["pps"] >= 20000 else 0.0019

    def lg_pp_sec(self) -> float:
        return self.lg["pps"] / self.lg["tg"] if self.lg["tg"] >= 60 else 290.0

    # ---- features
    def team_features(self, team: str) -> dict:
        t = self.teams[team]
        lev, lpp, lps = self.lg_ev(), self.lg_pp_rate(), self.lg_pp_sec()
        return dict(
            n=t["n"],
            xf=(t["xf"] + TEAM_PRIOR_GAMES * lev) / (t["n"] + TEAM_PRIOR_GAMES),
            xa=(t["xa"] + TEAM_PRIOR_GAMES * lev) / (t["n"] + TEAM_PRIOR_GAMES),
            pp60=(t["ppx"] + ST_PRIOR_SECONDS * lpp) / (t["pps"] + ST_PRIOR_SECONDS) * 3600,
            pk60=(t["pkx"] + ST_PRIOR_SECONDS * lpp) / (t["pks"] + ST_PRIOR_SECONDS) * 3600,
            pps=(t["pps"] + TEAM_PRIOR_GAMES * lps) / (t["n"] + TEAM_PRIOR_GAMES),
            pks=(t["pks"] + TEAM_PRIOR_GAMES * lps) / (t["n"] + TEAM_PRIOR_GAMES),
        )

    def goalie_features(self, goalie_id, prior=None) -> dict:
        c = self.goalies[str(goalie_id)]
        saved = c["x"] - c["g"]
        return dict(fa=c["fa"], cur=saved / (c["fa"] + GOALIE_K_CUR),
                    cmb=gsax_combined(saved, c["fa"], prior))

    # ---- one game: shots = list of [side, strength, dist, ang, type, goal, on, goalie, rebound]
    def value_game(self, game: dict) -> dict:
        out = {"h": dict(ev=0.0, pp=0.0), "a": dict(ev=0.0, pp=0.0), "shots": []}
        for side, s, dist, ang, _ty, goal, _on, gk, reb in game["S"]:
            if s == "en":
                continue
            key = bin_key(s, dist, ang, reb)
            x = self.xg(key)
            out["shots"].append((side, s, key, goal, gk, x))
            if s in ("ev", "pp"):
                out[side][s] += x
        return out

    def update_game(self, game: dict, valued: dict) -> None:
        for _side, _s, key, goal, gk, x in valued["shots"]:
            self.bins[key][0] += 1
            self.bins[key][1] += goal
            self.bands[key[1]][0] += 1
            self.bands[key[1]][1] += goal
            self.league[0] += 1
            self.league[1] += goal
            if gk is not None:
                g = self.goalies[str(gk)]
                g["fa"] += 1
                g["x"] += x
                g["g"] += goal
        for side, opp, team in (("h", "a", game["h"]), ("a", "h", game["a"])):
            t = self.teams[team]
            t["n"] += 1
            t["xf"] += valued[side]["ev"]
            t["xa"] += valued[opp]["ev"]
            t["ppx"] += valued[side]["pp"]
            t["pkx"] += valued[opp]["pp"]
            t["pps"] += game[f"pp_{side}"]
            t["pks"] += game[f"pp_{opp}"]
        self.lg["tg"] += 2
        self.lg["ev"] += valued["h"]["ev"] + valued["a"]["ev"]
        self.lg["ppx"] += valued["h"]["pp"] + valued["a"]["pp"]
        self.lg["pps"] += game["pp_h"] + game["pp_a"]


def gsax_combined(saved_cur: float, fa_cur: int, prior=None) -> float:
    """prior = dict(xg, g, ush) for the previous season, or None."""
    if not prior:
        return saved_cur / (fa_cur + GOALIE_K_CMB)
    return (saved_cur + PRIOR_SEASON_WEIGHT * (prior["xg"] - prior["g"])) / (
        fa_cur + PRIOR_SEASON_WEIGHT * prior["ush"] + GOALIE_K_CMB)


# ---------------------------------------------------------------- labels
def opp_def_label(opp_xa: float) -> str:
    if opp_xa < OXA_TIGHT_BELOW:
        return "TIGHT"
    return "LEAKY" if opp_xa >= OXA_LEAKY_FROM else "MID"


def team_pp_xg(exp_pp_seconds: float, own_pp60: float, opp_pk60: float,
               lg_pp60: float = LG_PP_XG_PER60) -> float:
    return exp_pp_seconds / 3600.0 * own_pp60 * opp_pk60 / lg_pp60


def st_hot(stxt: float, pp_share: float) -> bool:
    return stxt >= STXT_HOT_FROM and pp_share >= PP1_SHARE


def logit(p: float) -> float:
    p = min(max(p, 0.002), 0.998)
    return math.log(p / (1 - p))


def shadow_no_prob(p_yes_model: float, pp1: bool, label: str) -> float:
    off = SHADOW_OFFSETS[("pp1" if pp1 else "other", label)]
    return 1.0 - 1.0 / (1.0 + math.exp(-(logit(p_yes_model) + off)))


# ---------------------------------------------------------------- vendor snapshot
def norm_name(name: str) -> str:
    return re.sub(r"[^a-z]", "", re.sub(r"\(.*\)", "", name).lower())


def vendor_team_xga_rank(rapm_csv: str) -> dict:
    """TOI-weighted team mean of skater RAPM xGA/60 -> label by rank among 32 teams
    (lowest 11 TIGHT, highest 11 LEAKY). A within-snapshot rank avoids level drift."""
    num, den = defaultdict(float), defaultdict(float)
    with open(rapm_csv, newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            team = VENDOR_TEAM_MAP.get(r["Team"], r["Team"])
            toi = float(r["TOI"] or 0)
            num[team] += toi * float(r["xGA/60"] or 0)
            den[team] += toi
    order = sorted((t for t in den if den[t] > 0), key=lambda t: num[t] / den[t])
    out = {}
    for i, t in enumerate(order):
        out[t] = dict(xga=num[t] / den[t], rank=i,
                      label="TIGHT" if i < 11 else ("LEAKY" if i >= len(order) - 11 else "MID"))
    return out


# ---------------------------------------------------------------- shadow rows
def shadow_leg_row(leg: dict, own: dict, opp: dict, opp_goalie: dict, vendor: dict, asof: str) -> dict:
    """leg: ticker, side, stat, rung, player, team, opp, game_id, tip_utc, ask, bid, cal_p,
    p_yes_model, pp_share. own/opp: team_features(). Never blocks or re-prices a leg."""
    exp_sec = (own["pps"] + opp["pks"]) / 2.0
    stxt = team_pp_xg(exp_sec, own["pp60"], opp["pk60"])
    ok = own["n"] >= MIN_TEAM_GAMES and opp["n"] >= MIN_TEAM_GAMES
    label = opp_def_label(opp["xa"]) if ok else "NA"
    pp1 = (leg.get("pp_share") or 0.0) >= PP1_SHARE
    p_no = None
    if ok and leg.get("p_yes_model") is not None and leg["stat"] == "points":
        p_no = round(shadow_no_prob(leg["p_yes_model"], pp1, label), 4)
    return {
        "schema": "cla120.nhl_xg_st.leg.v1", "asof_utc": asof,
        "ticker": leg["ticker"], "game_id": leg["game_id"], "tip_utc": leg["tip_utc"],
        "player": leg["player"], "team": leg["team"], "opp": leg["opp"],
        "stat": leg["stat"], "rung": leg["rung"], "side": leg["side"],
        "ask": leg.get("ask"), "bid": leg.get("bid"), "cal_p": leg.get("cal_p"),
        "own_games": own["n"], "opp_games": opp["n"],
        "opp_xa": round(opp["xa"], 4), "opp_def_label": label,
        "opp_def_label_vendor": (vendor.get(leg["opp"]) or {}).get("label"),
        "opp_pk60": round(opp["pk60"], 3), "own_pp60": round(own["pp60"], 3),
        "exp_pp_sec": round(exp_sec, 1), "team_pp_xg": round(stxt, 4),
        "pp_share": leg.get("pp_share"), "pp1": pp1,
        "st_hot": bool(ok and st_hot(stxt, leg.get("pp_share") or 0.0)),
        "opp_goalie_id": opp_goalie.get("id"), "opp_goalie_gsax_cmb": opp_goalie.get("cmb"),
        "opp_goalie_fa": opp_goalie.get("fa"),
        "p_no_shadow": p_no,
        "action": "LOG_ONLY", "result": None, "graded_utc": None,
    }


def shadow_game_row(game: dict, home: dict, away: dict, gh: dict, ga: dict, asof: str) -> dict:
    lg = LG_PP_XG_PER60
    sec_h, sec_a = (home["pps"] + away["pks"]) / 2.0, (away["pps"] + home["pks"]) / 2.0
    return {
        "schema": "cla120.nhl_xg_st.game.v1", "asof_utc": asof,
        "game_id": game["game_id"], "home": game["home"], "away": game["away"],
        "tip_utc": game["tip_utc"],
        "xev": round((home["xf"] + away["xa"] + away["xf"] + home["xa"]) / 2.0, 4),
        "st_xg": round(team_pp_xg(sec_h, home["pp60"], away["pk60"], lg)
                       + team_pp_xg(sec_a, away["pp60"], home["pk60"], lg), 4),
        "exp_pp_sec": round(sec_h + sec_a, 1),
        "gsax_cmb_sum": (gh.get("cmb") or 0.0) + (ga.get("cmb") or 0.0),
        "veto_would_fire": None,      # copy of the production xG veto decision, for the audit
        "action": "LOG_ONLY", "total": None, "graded_utc": None,
    }


def build_state(shots_jsonl: str) -> XgState:
    games = [json.loads(line) for line in open(shots_jsonl, encoding="utf-8") if line.strip()]
    games.sort(key=lambda g: (g["d"], g["gid"]))
    st = XgState()
    for g in games:
        st.update_game(g, st.value_game(g))
    return st


# ---------------------------------------------------------------- self-test
def selftest() -> int:
    def close(a, b, tol=1e-4):
        return abs(a - b) <= tol
    checks = [
        ("dist bands", (dist_band(7), dist_band(8), dist_band(54), dist_band(55)) == (0, 1, 5, 6)),
        ("angle bands", (ang_band(24), ang_band(25), ang_band(50)) == (0, 1, 2)),
        ("bin key", bin_key("ev", 12, 30, 0) == "e110" and bin_key("x6", 60, 5, 1) == "p601"),
        ("strength home pp", strength_for("h", "1451") == "pp" and strength_for("a", "1451") == "sh"),
        ("strength empty net", strength_for("a", "1560") == "en" and strength_for("h", "1560") == "x6"),
        ("team pp xg", close(team_pp_xg(336.145, 7.3667, 6.4058, 6.766), 0.651236)),
        ("labels", (opp_def_label(1.934), opp_def_label(2.15), opp_def_label(2.475))
         == ("TIGHT", "MID", "LEAKY")),
        ("gsax combined", close(gsax_combined(10.0, 700, dict(xg=147.25, g=126.0, ush=2948.0)),
                                0.0056138, 1e-6)),
        ("logit gap", close(logit(0.153) - logit(0.199), -0.318707)),
        ("shadow no prob", close(shadow_no_prob(0.08, True, "LEAKY"), 0.909894)),
        ("name key", norm_name("Daniil Tarasov (G)") == "daniiltarasov"),
    ]
    bad = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--shots", help="shots.jsonl built by README program P1")
    ap.add_argument("--vendor-dir", help="data/_guardian_paid_feeds/evolving_hockey/<date>")
    ap.add_argument("--teams-out", help="write the as-of team table here (JSON)")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.shots:
        ap.error("--shots is required unless --selftest")
    st = build_state(a.shots)
    vendor = {}
    if a.vendor_dir:
        hits = sorted(glob.glob(os.path.join(a.vendor_dir, "EH_rapm_sk_stats_ev_regular_*.csv")))
        if hits:
            vendor = vendor_team_xga_rank(hits[-1])
    table = {}
    for team in sorted(st.teams):
        f = st.team_features(team)
        f["label"] = opp_def_label(f["xa"]) if f["n"] >= MIN_TEAM_GAMES else "NA"
        f["label_vendor"] = (vendor.get(team) or {}).get("label")
        table[team] = f
    text = json.dumps(table, indent=1, sort_keys=True)
    if a.teams_out:
        with open(a.teams_out, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
