#!/usr/bin/env python3
"""CLA-513 prototype: NHL opponent point-shot allowance (cross-sport analog of NBA-05).

STATUS: written, NEVER EXECUTED. The Claude Architect parallel runner refuses python3,
so every number in the report comes from the inline jq programs in README.md.
Before any use, run `python3 nhl_point_allowance.py --selftest` and then
`--golden <pbp_dir> <nhl_panel513.jsonl>` to check parity with the jq panel.

Research / shadow only. Writes LOG_ONLY rows. Never touches live models, tickets,
RFQs, master.db, pm.db, snapshots.db or any SQLite file.

Feature (exact definition, matches jq P2):
  shot zone of an SOG or goal (shootout excluded), NHL API coordinates:
      dist = sqrt((89 - |x|)^2 + y^2)
      c (close) if dist <= 25 ft, m (mid) if 25 < dist <= 45, f (point/far) if dist > 45
  state strictly before the slate date (all games of earlier dates; no same-day games):
      D[team]  = SOG allowed by zone, summed over the team's prior games, and g = games
      L        = league SOG by zone summed over all prior team-games, and g = team-games
      P[player]= the player's own SOG by zone
  eligibility: player prior SOG >= 15, opponent prior games >= 8
  lpf  = log( (D[opp].f / D[opp].g) / (L.f / L.g) )        # opponent point-SOG allowance index
  lf   = log( (D[opp].tot / D[opp].g) / (L.tot / L.g) )    # flat SOG allowance index
  w_z  = (P_z + 10 * L_z / L_tot) / (P_tot + 10)           # shrunk player zone mix
  lz   = log( sum_z w_z * (D[opp].z / D[opp].g) / (L.z / L.g) )
  tilt = lz - lf
Flags (defencemen only; cut points are the train-period terciles, Oct 21 - Nov 19):
  DPT_HI if lpf >= +0.061 ; DPT_LO if lpf < -0.059 ; else DPT_MID
"""
import argparse
import glob
import json
import math
import os
import sys
from collections import defaultdict

SCHEMA = "cla513.nhl_dpoint.v1"
CUT_LO = -0.059
CUT_HI = 0.061
MIN_PLAYER_SOG = 15
MIN_OPP_GAMES = 8
SHRINK = 10.0
# Shadow-only pmf tilt: p'(k) proportional to p(k) * F**k, F = exp(GAMMA * z_lpf), |z| capped at 2.
# GAMMA from the train-window mean fit (0.081 SOG per SD on mean ~1.40) -> about 0.058; logged, never applied.
GAMMA = 0.058
LPF_MEAN = 0.0  # set from train window when re-fitting; jq panel mean is close to 0
LPF_SD = 0.1105


def shot_zone(x, y):
    dist = math.sqrt((89.0 - abs(float(x))) ** 2 + float(y) ** 2)
    if dist <= 25.0:
        return "c"
    if dist <= 45.0:
        return "m"
    return "f"


def parse_game(pbp):
    """Return one game record shaped like nhl_zone_games.jsonl."""
    roster = {str(r["playerId"]): {"t": r["teamId"], "pos": r.get("positionCode")} for r in pbp.get("rosterSpots", [])}
    home, away = pbp["homeTeam"]["id"], pbp["awayTeam"]["id"]
    shots = []
    for pl in pbp.get("plays", []):
        if pl.get("typeDescKey") not in ("shot-on-goal", "goal"):
            continue
        if pl.get("periodDescriptor", {}).get("periodType") == "SO":
            continue
        d = pl.get("details", {})
        if d.get("xCoord") is None or d.get("yCoord") is None:
            continue
        sh = d.get("shootingPlayerId") or d.get("scoringPlayerId")
        shots.append({"tm": d.get("eventOwnerTeamId"), "sh": sh, "z": shot_zone(d["xCoord"], d["yCoord"])})
    T = []
    for t in (home, away):
        T.append({"t": t, **{z: sum(1 for s in shots if s["tm"] == t and s["z"] == z) for z in "cmf"}})
    P = defaultdict(lambda: {"c": 0, "m": 0, "f": 0})
    PT = {}
    for s in shots:
        if s["sh"] is None:
            continue
        P[s["sh"]][s["z"]] += 1
        PT[s["sh"]] = s["tm"]
    return {"id": pbp["id"], "d": pbp["gameDate"], "h": home, "a": away, "R": roster, "T": T,
            "P": [{"p": p, "t": PT[p], **v} for p, v in P.items()]}


def _tot(r):
    return r["c"] + r["m"] + r["f"]


class AsOfState:
    def __init__(self):
        self.P = defaultdict(lambda: {"c": 0, "m": 0, "f": 0, "g": 0})
        self.D = defaultdict(lambda: {"c": 0, "m": 0, "f": 0, "g": 0})
        self.L = {"c": 0, "m": 0, "f": 0, "g": 0}

    def update_day(self, games):
        for g in games:
            for x in g["T"]:
                y = [o for o in g["T"] if o["t"] != x["t"]][0]
                acc = self.D[str(y["t"])]
                for z in "cmf":
                    acc[z] += x[z]
                    self.L[z] += x[z]
                acc["g"] += 1
                self.L["g"] += 1
            for q in g["P"]:
                acc = self.P[str(q["p"])]
                for z in "cmf":
                    acc[z] += q[z]
                acc["g"] += 1

    def features(self, player_id, opp_team_id):
        pp = self.P.get(str(player_id))
        dd = self.D.get(str(opp_team_id))
        L = self.L
        if pp is None or dd is None or _tot(pp) < MIN_PLAYER_SOG or dd["g"] < MIN_OPP_GAMES or L["g"] == 0:
            return None
        Lt = _tot(L)
        w = {z: (pp[z] + SHRINK * L[z] / Lt) / (_tot(pp) + SHRINK) for z in "cmf"}
        ix = {z: (dd[z] / dd["g"]) / (L[z] / L["g"]) for z in "cmf"}
        fl = (_tot(dd) / dd["g"]) / (Lt / L["g"])
        lz = math.log(sum(w[z] * ix[z] for z in "cmf"))
        lf = math.log(fl)
        return {"lf": lf, "lz": lz, "tilt": lz - lf, "lpf": math.log(ix["f"]), "lpc": math.log(ix["c"]),
                "wf": w["f"], "wc": w["c"], "psog": _tot(pp), "og": dd["g"],
                "opp_point_sog_pg": dd["f"] / dd["g"], "league_point_sog_pg": L["f"] / L["g"]}


def flag(pos, lpf):
    if pos != "D" or lpf is None:
        return None
    if lpf >= CUT_HI:
        return "DPT_HI"
    if lpf < CUT_LO:
        return "DPT_LO"
    return "DPT_MID"


def tilt_pmf(pmf, lpf):
    z = max(-2.0, min(2.0, (lpf - LPF_MEAN) / LPF_SD))
    F = math.exp(GAMMA * z)
    w = [p * F ** k for k, p in enumerate(pmf)]
    s = sum(w)
    return [v / s for v in w]


def tail(pmf, k):
    return sum(pmf[k:])


def shadow_row(slate_date, game_id, player, opp_team_id, feats, prod_pmf, created_utc):
    """player: dict with id, name, pos, team_id. prod_pmf: production SOG pmf list."""
    lpf = feats["lpf"] if feats else None
    fl = flag(player["pos"], lpf)
    row = {"schema": SCHEMA, "slate_date": slate_date, "game_id": game_id,
           "player_id": player["id"], "player": player["name"], "pos": player["pos"],
           "team_id": player["team_id"], "opp_team_id": opp_team_id,
           "lpf": lpf, "lf": feats and feats["lf"], "tilt": feats and feats["tilt"],
           "opp_games": feats and feats["og"], "player_prior_sog": feats and feats["psog"],
           "opp_point_sog_pg": feats and feats["opp_point_sog_pg"],
           "league_point_sog_pg": feats and feats["league_point_sog_pg"],
           "prod_mu": sum(k * p for k, p in enumerate(prod_pmf)),
           "prod_p1": tail(prod_pmf, 1), "prod_p2": tail(prod_pmf, 2), "prod_p3": tail(prod_pmf, 3),
           "flag": fl, "shadow_p2": None, "shadow_p3": None,
           "no_ceiling_caution": fl == "DPT_HI", "action": "LOG_ONLY", "created_utc": created_utc}
    if fl is not None:
        t = tilt_pmf(prod_pmf, lpf)
        row["shadow_p2"], row["shadow_p3"] = tail(t, 2), tail(t, 3)
    return row


def build_panel(pbp_dir):
    games = []
    for fn in sorted(glob.glob(os.path.join(pbp_dir, "*.json"))):
        with open(fn) as fh:
            games.append(parse_game(json.load(fh)))
    by_day = defaultdict(list)
    for g in games:
        by_day[g["d"]].append(g)
    st = AsOfState()
    out = {}
    for d in sorted(by_day):
        for g in by_day[d]:
            for pid, r in g["R"].items():
                opp = g["a"] if r["t"] == g["h"] else g["h"]
                f = st.features(pid, opp)
                if f is not None:
                    out[f"{g['id']}|{pid}"] = f
        st.update_day(by_day[d])
    return out


def golden(pbp_dir, panel_path, tol=1e-9):
    feats = build_panel(pbp_dir)
    n = bad = 0
    with open(panel_path) as fh:
        for line in fh:
            r = json.loads(line)
            f = feats.get(f"{r['id']}|{r['p']}")
            n += 1
            if f is None or any(abs(f[k] - r[k]) > tol for k in ("lf", "lz", "lpf", "tilt", "wf")):
                bad += 1
    print(json.dumps({"rows": n, "mismatch": bad}))
    return bad == 0


def selftest():
    assert shot_zone(89, 0) == "c" and shot_zone(-89, 0) == "c"
    assert shot_zone(64, 0) == "c" and shot_zone(63, 0) == "m"
    assert shot_zone(44, 0) == "m" and shot_zone(43, 0) == "f"
    assert shot_zone(-34, 8) == "f"  # sample play 91 in 2026020600 (55.6 ft)
    st = AsOfState()
    st.D["7"] = {"c": 90, "m": 80, "f": 90, "g": 9}
    st.L = {"c": 1000, "m": 900, "f": 600, "g": 100}
    st.P["1"] = {"c": 2, "m": 3, "f": 10, "g": 9}
    f = st.features("1", "7")
    assert abs(f["lpf"] - math.log((90 / 9) / (600 / 100))) < 1e-12
    assert abs(f["lf"] - math.log((260 / 9) / (2500 / 100))) < 1e-12
    assert abs(f["wf"] - (10 + 10 * 600 / 2500) / 25) < 1e-12
    assert st.features("1", "8") is None
    assert flag("D", 0.07) == "DPT_HI" and flag("D", -0.06) == "DPT_LO" and flag("D", 0.0) == "DPT_MID"
    assert flag("F", 0.5) is None
    pmf = [0.3, 0.35, 0.2, 0.1, 0.05]
    assert tail(tilt_pmf(pmf, 0.2), 2) > tail(pmf, 2)
    assert abs(sum(tilt_pmf(pmf, -0.2)) - 1) < 1e-12
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--golden", nargs=2, metavar=("PBP_DIR", "PANEL"))
    a = ap.parse_args()
    if a.selftest:
        selftest()
    elif a.golden:
        sys.exit(0 if golden(*a.golden) else 1)
    else:
        ap.print_help()
