#!/usr/bin/env python3
"""CLA-956 carry-increment shadow writer (S956-1). LOG ONLY.

NOT EXECUTED: python3 was refused in the runner that produced the report, so this file is a
port of the jq stages in PROGRAMS.md (S1, S3) and has never been run or tested. The jq stages
are the reference implementation. Check parity on f956.jsonl before trusting any output.

Research only. Reads JSONL files given on the command line, writes one JSONL file. It never
opens a database, never calls an exchange and never changes cal_p, gates, sizing or tickets.

Usage (after parity is checked):
    python3 cla956_carry_shadow.py --box pg.jsonl --legs legs.jsonl --out shadow.jsonl

--box  : player-games, oldest to newest per player, fields s (season label), ts, d, id,
         min, pts, reb, ast. Only games with min > 0 are used.
--legs : candidate legs with fields ticker, player_id, stat (pts|reb|ast), side (yes|no),
         strike, ask, bid, slate (YYYY-MM-DD).
"""
import argparse
import json
import math

HR = [3, 8, 20, 40, 80, 160, 320, 1e6]
STATS = ("pts", "reb", "ast")
PHI = {"pts": 3.71815093777101, "reb": 1.6308380569715075, "ast": 1.3890307124406092}
LEAGUE = {"pts": 0.478619566570554, "reb": 0.1813257248217608, "ast": 0.11074119060196363}
PRIOR_MIN = 60.0
MIN_HALF_LIFE = 3.0
BETA_IC_YES = 0.417          # frozen: YES standard legs before 2026-12-21
MIN_SEASON_GAMES = 8
EXCLUDE_GAMES = {"401838140", "401838141", "401838142", "401838143"}   # All-Star exhibition


class State:
    """Exponentially weighted sums. Most recent game has weight 1."""

    def __init__(self):
        self.R = {h: {"pts": 0.0, "reb": 0.0, "ast": 0.0, "min": 0.0} for h in HR}
        self.m = 0.0
        self.w = 0.0
        self.n = 0

    def update(self, g):
        for h in HR:
            d = 0.5 ** (1.0 / h)
            row = self.R[h]
            for k in ("pts", "reb", "ast", "min"):
                row[k] = row[k] * d + g[k]
        d3 = 0.5 ** (1.0 / MIN_HALF_LIFE)
        self.m = self.m * d3 + g["min"]
        self.w = self.w * d3 + 1.0
        self.n += 1

    def rate(self, stat, h):
        row = self.R[h]
        return (row[stat] + PRIOR_MIN * LEAGUE[stat]) / (row["min"] + PRIOR_MIN)

    def minutes(self):
        return self.m / self.w if self.w > 0 else None


def phi_cdf(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def clip(x, lo, hi):
    return max(lo, min(hi, x))


def logodds(p):
    return math.log(p / (1.0 - p))


def build_states(box_rows, slate):
    """Return {player_id: (carry, season)} using only games dated before `slate`."""
    by_player = {}
    for r in box_rows:
        if r.get("min", 0) <= 0 or r.get("g") in EXCLUDE_GAMES or r["d"] >= slate:
            continue
        by_player.setdefault(r["id"], []).append(r)
    current = None
    latest = None
    for games in by_player.values():
        for g in games:
            if latest is None or g["ts"] > latest:
                latest, current = g["ts"], g["s"]
    out = {}
    for pid, games in by_player.items():
        games.sort(key=lambda r: r["ts"])
        carry, season, label = State(), State(), None
        for g in games:
            if g["s"] != label:
                season, label = State(), g["s"]
            carry.update(g)
            season.update(g)
        if label != current:
            season = State()        # no game yet in the current season
        out[pid] = (carry, season, current)
    return out


def features(carry, season, stat, side, strike, mid):
    """side: 'yes' or 'no'. Returns None when the player has too few games this season."""
    if season.n < MIN_SEASON_GAMES:
        return None
    sgn = 1.0 if side == "yes" else -1.0
    m = season.minutes()
    mc = carry.minutes()
    # Same terms as jq stage S3: the carry projections use the carry state's own minutes.
    mu_old = season.rate(stat, 80) * m             # muO: CLA-190 rule (in-season, rate 80)
    mu_carry80 = carry.rate(stat, 80) * mc         # muC: carry, rate 80
    mu_new = carry.rate(stat, 20) * mc             # muN: carry, rate 20
    sd_old = math.sqrt(PHI[stat] * mu_old)
    i_c = sgn * (mu_carry80 - mu_old) / sd_old
    i_no = sgn * (mu_new - mu_old) / sd_old
    p_new = clip(phi_cdf(sgn * (mu_new - (strike - 0.5)) / math.sqrt(PHI[stat] * mu_new)), 0.02, 0.98)
    lm = logodds(clip(mid, 0.01, 0.99))
    p_shadow = 1.0 / (1.0 + math.exp(-(lm + BETA_IC_YES * i_c))) if side == "yes" else None
    return {"rate80_season": season.rate(stat, 80), "rate80_carry": carry.rate(stat, 80),
            "rate20_carry": carry.rate(stat, 20), "min3_season": m, "mu_new": mu_new,
            "mu_cla190": mu_old, "iC": i_c, "iNO": i_no, "p_model_new": p_new,
            "p_shadow_mid_plus_iC": p_shadow}


def shadow_row(leg, state_triplet):
    carry, season, _ = state_triplet
    mid = (leg["ask"] + leg["bid"]) / 2.0
    feat = features(carry, season, leg["stat"], leg["side"], leg["strike"], mid)
    flags = []
    if feat is not None and leg["side"] == "yes" and mid >= 0.90 and feat["iC"] <= 0:
        flags.append("CARRY_BELOW_SEASON")
    return {"schema": "cla956.carry_shadow.v1", "ticker": leg["ticker"],
            "is_prot": leg["ticker"].split("-", 1)[0].endswith("PROT"),
            "player_id": leg["player_id"], "stat": leg["stat"], "side": leg["side"],
            "strike": leg["strike"], "ask": leg["ask"], "bid": leg["bid"], "mid": mid,
            "width_c": round((leg["ask"] - leg["bid"]) * 100),
            "state": {"n_season": season.n, "n_career": carry.n},
            "feat": feat, "flags": flags, "action": "log_only",
            "result": None, "actual": None, "graded_at": None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--box", required=True)
    ap.add_argument("--legs", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with open(a.box) as f:
        box = [json.loads(x) for x in f if x.strip()]
    with open(a.legs) as f:
        legs = [json.loads(x) for x in f if x.strip()]
    cache = {}
    with open(a.out, "w") as out:
        for leg in legs:
            slate = leg["slate"]
            if slate not in cache:
                cache[slate] = build_states(box, slate)
            st = cache[slate].get(leg["player_id"])
            if st is None:
                continue
            out.write(json.dumps(shadow_row(leg, st)) + "\n")


if __name__ == "__main__":
    main()
