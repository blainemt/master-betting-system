#!/usr/bin/env python3
"""CLA-249: replicate the box-score cells on every season in data/cbb/team_box_*.parquet.

Reads parquet files only (pandas). No database. Lines come from data/cbb/closing_lines.parquet
(ESPN-served closes; not audited against a book here). One chronological walk-forward runs
across all seasons, so a season is scored with tercile corrections learned on earlier seasons
and earlier dates. Team state resets each season. Output: multiseason249.json."""
import glob
import json
import os
import sys

import pandas as pd

import backtest249 as bt
import foul_matchup as fm

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))


def season_games(tb, lines, conf):
    games = []
    for gid, grp in tb.groupby("game_id", sort=False):
        if len(grp) != 2 or set(grp["team_home_away"]) != {"home", "away"}:
            continue
        g = {"id": str(gid), "final": True, "ot": False, "neutral": False, "players": {}, "box": {}}
        ok = True
        for _, r in grp.iterrows():
            side = r["team_home_away"]
            tid = str(r["team_id"])
            tov = r["total_turnovers"] if pd.notna(r["total_turnovers"]) else r["turnovers"]
            vals = [r["field_goals_attempted"], r["field_goals_made"], r["free_throws_attempted"], r["free_throws_made"],
                    r["offensive_rebounds"], tov, r["fouls"], r["team_score"]]
            if any(pd.isna(v) for v in vals) or vals[0] <= 0:
                ok = False
                break
            g[side] = {"id": tid, "score": int(r["team_score"]), "d1": conf.get(int(r["team_id"]), False)}
            g["box"][tid] = {"fga": int(vals[0]), "fgm": int(vals[1]), "fta": int(vals[2]), "ftm": int(vals[3]),
                             "orb": int(vals[4]), "tov": int(vals[5]), "pf": int(vals[6])}
            g["day"] = str(r["game_date"])[:10]
        if not ok or "home" not in g or "away" not in g:
            continue
        g["d1"] = g["home"]["d1"] and g["away"]["d1"]
        ln = lines.get(int(gid))
        g["close_total"], g["close_spread_home"] = ln if ln else (None, None)
        games.append(g)
    games.sort(key=lambda x: (x["day"], x["id"]))
    return games


def main():
    gm = pd.read_parquet(os.path.join(ROOT, "data/cbb/games.parquet"), columns=["game_id", "season", "home_id", "home_conference", "away_id", "away_conference"])
    cl = pd.read_parquet(os.path.join(ROOT, "data/cbb/closing_lines.parquet"))
    cl = cl[cl["total"].notna() & cl["home_spread"].notna()].sort_values(["game_id", "priority"])
    phases = cl["phase"].value_counts().to_dict()
    cl = cl.drop_duplicates("game_id")
    lines = {int(r.game_id): (float(r.total), float(r.home_spread)) for r in cl.itertuples()}
    res = {"phases": phases, "seasons": {}, "cells": []}
    rows = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "data/cbb/team_box_20*.parquet"))):
        tb = pd.read_parquet(path)
        season = int(tb["season"].iloc[0])
        sg = gm[gm["season"] == season]
        conf = {}
        for r in sg.itertuples():
            conf[int(r.home_id)] = conf.get(int(r.home_id), False) or pd.notna(r.home_conference)
            conf[int(r.away_id)] = conf.get(int(r.away_id), False) or pd.notna(r.away_conference)
        games = season_games(tb, lines, conf)
        F = []
        for g, m, act, _ in fm.walk(games):
            if g["d1"] and m["gfoul"] is not None and act and g["close_total"] is not None and g["close_spread_home"] is not None:
                F.append((g, m, act))
        res["seasons"][season] = {"games": len(games), "lined_d1_feature_games": len(F),
                                  "first": games[0]["day"] if games else None, "last": games[-1]["day"] if games else None}
        for g, m, act in F:
            tot = act["home"]["pts"] + act["away"]["pts"]
            base = {"d": g["day"], "season": season}
            for D in (15, 20, 25, 30):
                rows.setdefault("BOX_NO_OVER+%d:gfoul" % D, []).append(dict(base, x=m["gfoul"], y=int(tot < g["close_total"] + D)))
                rows.setdefault("BOX_YES_OVER-%d:gfoul" % D, []).append(dict(base, x=m["gfoul"], y=int(tot > g["close_total"] - D)))
            if g["close_spread_home"] != 0:
                fh = g["close_spread_home"] < 0
                fmg = (act["home"]["pts"] - act["away"]["pts"]) * (1 if fh else -1)
                sp, x = abs(g["close_spread_home"]), m["dft_home"] * (1 if fh else -1)
                for D in (10, 12, 15):
                    rows.setdefault("BOX_NO_DOG+%d:dft_fav" % D, []).append(dict(base, x=x, y=int(fmg > sp - D)))
                    rows.setdefault("BOX_NO_FAV+%d:dft_fav" % D, []).append(dict(base, x=x, y=int(fmg < sp + D)))
                rows.setdefault("MARGIN_RESID:dft_fav", []).append(dict(base, x=x, y=0, resid=fmg - sp))
            for s, sgn in (("home", 1), ("away", -1)):
                itt = (g["close_total"] - sgn * g["close_spread_home"]) / 2.0
                rows.setdefault("BOX_TEAM_FLOOR-15:ft_add", []).append(dict(base, x=m["ft_add_" + s], y=int(act[s]["pts"] > itt - 15)))
    seasons = sorted(res["seasons"])
    for fam, rr in rows.items():
        if fam.startswith("MARGIN_RESID"):
            out = {"fam": fam, "by_season": {}}
            for s in seasons + ["all"]:
                q = [r for r in rr if s == "all" or r["season"] == s]
                if len(q) < 50:
                    continue
                mx, my = bt.mean([r["x"] for r in q]), bt.mean([r["resid"] for r in q])
                vx = sum((r["x"] - mx) ** 2 for r in q)
                b = sum((r["x"] - mx) * (r["resid"] - my) for r in q) / vx
                sdx = (vx / len(q)) ** 0.5
                by = {}
                for r in q:
                    by[r["d"]] = by.get(r["d"], 0.0) + (r["x"] - mx) * (r["resid"] - my - b * (r["x"] - mx))
                se = (sum(v * v for v in by.values()) ** 0.5) / vx
                out["by_season"][str(s)] = {"n": len(q), "pts_per_sd": b * sdx, "t": b / se if se > 0 else None}
            res["cells"].append(out)
            continue
        R = bt.wf(rr)
        out = {"fam": fam, "by_season": {}}
        for s in seasons + ["all", "pre2027"]:
            q = [r for r in R if s == "all" or (s == "pre2027" and r["season"] < 2027) or r["season"] == s]
            if len(q) < 100:
                continue
            ter = [[r for r in q if r["t"] == t] for t in (0, 1, 2)]
            out["by_season"][str(s)] = {"n": len(q), "days": len({r["d"] for r in q}), "hit": bt.mean([r["y"] for r in q]),
                                        "ter_hit": [bt.mean([r["y"] for r in t]) for t in ter], "ter_n": [len(t) for t in ter],
                                        "d31": bt.cdiff(q), "brier": bt.cbrier(q), "cal_p1": bt.calib(q, "p1")}
        res["cells"].append(out)
    with open(os.path.join(HERE, "multiseason249.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res["phases"]))
    print(json.dumps(res["seasons"]))
    for c in res["cells"]:
        for s, v in c["by_season"].items():
            if "pts_per_sd" in v:
                print("%-26s %-8s n=%5d  margin-vs-spread %+.2f pts per SD  t=%.1f" % (c["fam"], s, v["n"], v["pts_per_sd"], v["t"] or 0))
            else:
                d, b = v["d31"] or {}, v["brier"]
                print("%-26s %-8s n=%5d days=%3d hit=%5.1f thirds=%s gap=%s z=%s | brier %.5f -> %.5f (%+.5f, z %.1f)" % (
                    c["fam"], s, v["n"], v["days"], 100 * v["hit"], "/".join("%.1f" % (100 * h) for h in v["ter_hit"]),
                    "%+.1f" % (100 * d["diff"]) if d else "n/a", "%.1f" % d["z"] if d and d.get("z") is not None else "n/a",
                    b["b0"], b["b1"], b["del"], b["z"] or 0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
