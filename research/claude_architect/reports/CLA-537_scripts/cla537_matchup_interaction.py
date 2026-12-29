#!/usr/bin/env python3
"""CLA-537 prototype: cross-sport "inducer x susceptibility" matchup-interaction tags.

RESEARCH / SHADOW ONLY. This module was written but NEVER EXECUTED: python3 needed
approval in the parallel runner. The numbers in the report came from the jq
programs in README.md. Port the jq goldens into tests before trusting this file.

It does not place bets, send RFQs, touch production code, or open any SQLite
database. Inputs are JSONL extracts under research/claude_architect/reports/.

Generic idea (MLB-02 abstracted):
    inducer trait   I  (pitcher chase-induction / K stuff, defence sack rate,
                        defence 3PA allowance, forecheck pressure)
    susceptibility  S  (lineup O-swing / K rate, QB sack-proneness,
                        offence 3PA appetite, puck-carrier looseness)
    claim           outcome depends on z_I * z_S beyond the multiplicative
                    (log5) composition of the two main effects.

Everything is as-of: features use strictly earlier dates (or earlier weeks)
within the current season, shrunk toward the league rate to date.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from dataclasses import dataclass, asdict
from typing import Dict, Iterable, List, Optional

SCHEMA = "cla537.matchup_interaction.v1"


def logit(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def log5(p_a: float, p_b: float, p_lg: float) -> float:
    o = (p_a / (1 - p_a)) * (p_b / (1 - p_b)) / (p_lg / (1 - p_lg))
    return o / (1 + o)


@dataclass
class Shrunk:
    num: float = 0.0
    den: float = 0.0
    n_games: int = 0

    def rate(self, prior: float, k: float) -> float:
        return (self.num + k * prior) / (self.den + k)


# Shrinkage constants and gates used in the measured tests
K_SHRINK = {
    "mlb_k": 150.0,      # opponent K drawn, pseudo-PA (CLA-525 convention)
    "nfl_sack": 100.0,   # dropbacks
    "nfl_int": 150.0,    # attempts
    "bball_3pa": 200.0,  # FGA, NBA and NCAAB
}
MIN_PRIOR_GAMES = {"mlb": 3, "nfl": 3, "nba": 4, "ncaab": 4}

# Measured coefficients (report section 3). Used only to decorate shadow rows.
# Negative = sub-multiplicative (the opposite of the chase hypothesis).
MEASURED_BETA = {
    "mlb_k_vs_log5": -0.166,   # per-PA K residual on z_p*z_o, t -3.3, 11,109 starts
    "nfl_sack": -0.036,        # t -1.4
    "nfl_int": -0.006,         # t -0.7
    "ncaab_3pa_share": -0.045, # t -0.9
    "nba_3pa_share": +0.290,   # t +2.3, Dec only; null on legs
}


@dataclass
class ShadowRow:
    schema: str
    sport: str
    slate_date: str            # local slate date (PT)
    game_id: str
    actor: str                 # pitcher / QB / team abbreviation
    opponent: str
    z_inducer: float
    z_susceptible: float
    x: float                   # z_inducer * z_susceptible
    cell: str                  # "HH", "LL", "HL", "LH", "MID"
    n_prior_actor: int
    n_prior_opp: int
    base_rate_mult: float      # multiplicative/log5 expectation per opportunity
    implied_adj: float         # MEASURED_BETA * x (shadow only, never applied)
    action: str                # always "none" in v1
    tag: Optional[str]         # e.g. "MLB_K_HH_STACK" lint tag for model-vs-mid audits
    notes: str


def tercile_cell(z_i: float, z_s: float, cut_i: float, cut_s: float) -> str:
    hi_i, lo_i = z_i >= cut_i, z_i <= -cut_i
    hi_s, lo_s = z_s >= cut_s, z_s <= -cut_s
    if hi_i and hi_s:
        return "HH"
    if lo_i and lo_s:
        return "LL"
    if hi_i and lo_s:
        return "HL"
    if lo_i and hi_s:
        return "LH"
    return "MID"


# ---------------------------------------------------------------- MLB
def mlb_rows(starts: Iterable[dict]) -> List[ShadowRow]:
    """starts: rows shaped like CLA-525_scripts/mlb_wd.jsonl (k_s, kd, kdr, gp, pid, bat, d)."""
    out = []
    for r in starts:
        if r.get("k_s") is None or r.get("npa", 0) < 300 or r.get("n", 0) < 3:
            continue
        lk = r["kd"] / r["kdr"]
        zp = math.log(r["k_s"] / lk)
        zo = math.log(r["kdr"])
        x = zp * zo
        cell = tercile_cell(zp, zo, math.log(1.1), math.log(1.05))
        p5 = log5(r["k_s"], r["kd"], lk)
        tag = "MLB_K_HH_STACK" if cell == "HH" else None
        out.append(ShadowRow(SCHEMA, "MLB", r["d"], str(r["gp"]), str(r["pid"]), str(r["bat"]),
                             zp, zo, x, cell, r["n"], int(r["npa"]), p5,
                             MEASURED_BETA["mlb_k_vs_log5"] * x, "none", tag,
                             "HH stacks over-forecast K/PA by about 2 pp vs log5 (2023-25); floors null"))
    return out


# ---------------------------------------------------------------- NFL
def nfl_rows(qb_weeks: List[dict]) -> List[ShadowRow]:
    """qb_weeks: rows shaped like CLA-537_scripts/nfl_qb.jsonl, all QB rows, REG only."""
    by_week = defaultdict(list)
    for r in qb_weeks:
        by_week[(r["y"], r["w"])].append(r)
    Q: Dict[str, Shrunk] = defaultdict(Shrunk)
    D: Dict[str, Shrunk] = defaultdict(Shrunk)
    L: Dict[int, Shrunk] = defaultdict(Shrunk)
    out = []
    for (y, w) in sorted(by_week):
        G = by_week[(y, w)]
        lg = L[y].num / L[y].den if L[y].den > 1500 else 0.068
        for r in G:
            if r["att"] < 15:
                continue
            q, d = Q[f"{y}|{r['nm']}"], D[f"{y}|{r['O']}"]
            if q.n_games < MIN_PRIOR_GAMES["nfl"] or d.n_games < MIN_PRIOR_GAMES["nfl"]:
                continue
            sq, sd = q.rate(lg, K_SHRINK["nfl_sack"]), d.rate(lg, K_SHRINK["nfl_sack"])
            zq, zd = math.log(sq / lg), math.log(sd / lg)
            x = zq * zd
            cell = tercile_cell(zd, zq, 0.15, 0.15)
            out.append(ShadowRow(SCHEMA, "NFL", f"{y}-W{w:02d}", r["g"], r["nm"], r["O"],
                                 zd, zq, x, cell, q.n_games, d.n_games, sq * sd / lg,
                                 MEASURED_BETA["nfl_sack"] * x, "none",
                                 "NFL_SACK_HH_WATCH" if cell == "HH" else None,
                                 "HH half-floor passing-yard miss 10% vs 4.3% (n 40); watch only"))
        for r in G:  # update after emitting (as-of)
            db = r["att"] + r["sk"]
            if r["att"] >= 15:
                Q[f"{y}|{r['nm']}"].num += r["sk"]; Q[f"{y}|{r['nm']}"].den += db
                Q[f"{y}|{r['nm']}"].n_games += 1
            D[f"{y}|{r['O']}"].num += r["sk"]; D[f"{y}|{r['O']}"].den += db
            L[y].num += r["sk"]; L[y].den += db
        for opp in {r["O"] for r in G}:
            D[f"{y}|{opp}"].n_games += 1
    return out


# ---------------------------------------------------------------- NBA / NCAAB
def bball_3pa_rows(games: List[dict], sport: str) -> List[ShadowRow]:
    """games: {g, day, T: [{id, fg: [m, a], tp: [m, a]}, x2]} sorted by day (PT slate date)."""
    O: Dict[str, Shrunk] = defaultdict(Shrunk)
    F: Dict[str, Shrunk] = defaultdict(Shrunk)
    Lg = Shrunk()
    out = []
    by_day = defaultdict(list)
    for g in games:
        by_day[g["day"]].append(g)
    for day in sorted(by_day):
        D = by_day[day]
        lg = Lg.num / Lg.den if Lg.den > (5000 if sport == "NBA" else 20000) else (0.42 if sport == "NBA" else 0.39)
        for g in D:
            for i in (0, 1):
                a, b = g["T"][i], g["T"][1 - i]
                o, f = O[a["id"]], F[b["id"]]
                if o.n_games < MIN_PRIOR_GAMES[sport.lower()] or f.n_games < MIN_PRIOR_GAMES[sport.lower()]:
                    continue
                zo = logit(o.rate(lg, K_SHRINK["bball_3pa"])) - logit(lg)
                zd = logit(f.rate(lg, K_SHRINK["bball_3pa"])) - logit(lg)
                x = zo * zd
                cell = tercile_cell(zd, zo, 0.10, 0.10)
                beta = MEASURED_BETA["nba_3pa_share" if sport == "NBA" else "ncaab_3pa_share"]
                base = 1 / (1 + math.exp(-(logit(lg) + zo + zd)))
                out.append(ShadowRow(SCHEMA, sport, day, g["g"], a["id"], b["id"], zd, zo, x, cell,
                                     o.n_games, f.n_games, base, beta * x, "none", None,
                                     "3PA-share interaction; null on Kalshi threes/points legs"))
        for g in D:
            for i in (0, 1):
                a, b = g["T"][i], g["T"][1 - i]
                for acc in (O[a["id"]], F[b["id"]], Lg):
                    acc.num += a["tp"][1]; acc.den += a["fg"][1]
                O[a["id"]].n_games += 1; F[b["id"]].n_games += 1
    return out


def write_jsonl(rows: List[ShadowRow], path: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        for r in rows:
            fh.write(json.dumps(asdict(r)) + "\n")
    import os
    os.replace(tmp, path)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="CLA-537 shadow writer (research only)")
    ap.add_argument("--sport", required=True, choices=["MLB", "NFL", "NBA", "NCAAB"])
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows_in = [json.loads(l) for l in open(a.input) if l.strip()]
    if a.sport == "MLB":
        rows = mlb_rows(rows_in)
    elif a.sport == "NFL":
        rows = nfl_rows(rows_in)
    else:
        rows = bball_3pa_rows(rows_in, a.sport)
    write_jsonl(rows, a.out)
    print(f"{len(rows)} shadow rows -> {a.out}")
