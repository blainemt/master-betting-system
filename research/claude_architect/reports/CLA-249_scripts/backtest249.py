#!/usr/bin/env python3
"""CLA-249 walk-forward backtest of the foul-matchup shadow fields.

Reads only JSONL files: games249.jsonl (stage 1 of foul_matchup.py) and two leg extracts
written by earlier briefs (CLA-119 Kalshi totals, CLA-090 Kalshi spreads). No database.

Every cell is scored chronologically (expanding window, nothing from a date is used on
that date): baseline p0 = earlier hit rate of the cell (box legs) or the last pregame
Kalshi mid (real legs); tercile cuts from earlier feature values; p1 = p0 + shrunk mean
of (hit - p0) in that tercile on earlier dates (100 pseudo-rows). Standard errors are
clustered by date. Output: backtest249.json and a printed table."""
import json
import math
import os
import re
import sys

import foul_matchup as fm

HERE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(HERE)
MIN_N, PSEUDO = 150, 100.0


def mean(v):
    return sum(v) / len(v) if v else None


def pearson(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    va, vb = sum((x - ma) ** 2 for x in a), sum((y - mb) ** 2 for y in b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb) if va > 0 and vb > 0 else None


def wf(rows):
    """rows: dicts with d (date string), y (0/1), x (feature) and optional p (price baseline)."""
    days = {}
    for r in rows:
        days.setdefault(r["d"], []).append(r)
    xs, st, pb, out = [], [[0.0, 0], [0.0, 0], [0.0, 0]], [0.0, 0], []
    for d in sorted(days):
        sx = sorted(xs)
        cut = [sx[len(sx) // 3], sx[2 * len(sx) // 3]] if len(sx) >= MIN_N else None
        pe = pb[0] / pb[1] if pb[1] >= MIN_N else None
        ev = []
        for r in days[d]:
            p0 = r["p"] if r.get("p") is not None else pe
            t = fm.tercile(r["x"], cut)
            p1 = None
            if p0 is not None and t is not None:
                p1 = min(0.999, max(0.001, p0 + st[t][0] / (st[t][1] + PSEUDO)))
            ev.append(dict(r, p0=p0, t=t, p1=p1))
        out += ev
        xs += [r["x"] for r in days[d]]
        pb[0] += sum(r["y"] for r in days[d]); pb[1] += len(days[d])
        for r in ev:
            if r["p0"] is not None and r["t"] is not None:
                st[r["t"]][0] += r["y"] - r["p0"]; st[r["t"]][1] += 1
    return [r for r in out if r["p1"] is not None]


def cdiff(R):
    A, B = [r for r in R if r["t"] == 2], [r for r in R if r["t"] == 0]
    if len(A) < 5 or len(B) < 5:
        return None
    ma, mb = mean([r["y"] - r["p0"] for r in A]), mean([r["y"] - r["p0"] for r in B])
    na, nb = len(A), len(B)
    by = {}
    for r in A:
        by[r["d"]] = by.get(r["d"], 0.0) + (r["y"] - r["p0"] - ma) / na
    for r in B:
        by[r["d"]] = by.get(r["d"], 0.0) - (r["y"] - r["p0"] - mb) / nb
    se = math.sqrt(sum(v * v for v in by.values()))
    return {"diff": ma - mb, "se": se, "z": (ma - mb) / se if se > 0 else None}


def cbrier(R):
    n = len(R)
    dl = [(r["y"] - r["p1"]) ** 2 - (r["y"] - r["p0"]) ** 2 for r in R]
    delta = sum(dl) / n
    by, cnt = {}, {}
    for r, v in zip(R, dl):
        by[r["d"]] = by.get(r["d"], 0.0) + v; cnt[r["d"]] = cnt.get(r["d"], 0) + 1
    se = math.sqrt(sum((by[d] - cnt[d] * delta) ** 2 for d in by)) / n
    return {"b0": mean([(r["y"] - r["p0"]) ** 2 for r in R]), "b1": mean([(r["y"] - r["p1"]) ** 2 for r in R]),
            "del": delta, "se": se, "z": delta / se if se > 0 else None}


def calib(R, key):
    """Reliability of probability `key` in fixed bins."""
    bins = [(0.0, 0.80), (0.80, 0.90), (0.90, 0.95), (0.95, 1.01)]
    out = []
    for lo, hi in bins:
        q = [r for r in R if lo <= r[key] < hi]
        if q:
            out.append({"bin": "%.2f-%.2f" % (lo, min(hi, 1.0)), "n": len(q), "p": mean([r[key] for r in q]), "hit": mean([r["y"] for r in q])})
    return out


def rep(fam, rows):
    R = wf(rows)
    if len(R) < 30:
        return {"fam": fam, "n_in": len(rows), "n": len(R), "note": "too few scored rows"}
    dates = sorted({r["d"] for r in R})
    half = dates[len(dates) // 2]
    ter = []
    for t in (0, 1, 2):
        q = [r for r in R if r["t"] == t]
        ter.append({"n": len(q), "hit": mean([r["y"] for r in q]), "p0": mean([r["p0"] for r in q]), "p1": mean([r["p1"] for r in q])})
    return {"fam": fam, "n_in": len(rows), "n": len(R), "days": len(dates), "first": dates[0], "last": dates[-1],
            "hit": mean([r["y"] for r in R]), "p0": mean([r["p0"] for r in R]), "p1": mean([r["p1"] for r in R]),
            "ter": ter, "d31": cdiff(R), "h1": cdiff([r for r in R if r["d"] < half]), "h2": cdiff([r for r in R if r["d"] >= half]),
            "brier": cbrier(R), "cal_p0": calib(R, "p0"), "cal_p1": calib(R, "p1")}


def promotion_check(cell, min_gap, min_z=2.5, need_n_outer=None):
    """CLA-159 section 8.3 gates, applied to a rep() cell built from NEW dates only."""
    d, b = cell.get("d31"), cell.get("brier")
    if not d or not b:
        return {"pass": False, "reason": "cell not evaluable"}
    checks = {"gap": d["diff"] >= min_gap, "z": (d["z"] or 0) >= min_z,
              "same_sign_halves": bool(cell["h1"] and cell["h2"] and cell["h1"]["diff"] > 0 and cell["h2"]["diff"] > 0),
              "brier_z": (b["z"] or 0) <= -2.0}
    if need_n_outer:
        checks["sample"] = min(cell["ter"][0]["n"], cell["ter"][2]["n"]) >= need_n_outer
    return {"pass": all(checks.values()), "checks": checks}


def main():
    games = fm.read_jsonl(os.path.join(HERE, "games249.jsonl"))
    res = {"cells": [], "meta": {"games": len(games), "first": games[0]["day"], "last": games[-1]["day"]}}
    feats, prow = [], []
    for g, m, act, pl in fm.walk(games, with_players=True):
        feats.append(fm.flat_feature_row(g, m, act))
        if pl and act:
            real = {p["aid"]: p for side in ("home", "away") for p in g["players"].get(g[side]["id"], [])}
            for side in ("home", "away"):
                for p in pl[side]:
                    if p["athlete_id"] in real and p["mean_pts"] >= 8:
                        prow.append(dict(p, d=g["day"], pts=real[p["athlete_id"]]["pts"], fta=real[p["athlete_id"]]["fta"],
                                         minutes=real[p["athlete_id"]]["min"], opp_pfr=m["away" if side == "home" else "home"]["pfr"]))
    fm.write_jsonl(os.path.join(HERE, "feat249.jsonl"), feats)
    F = [r for r in feats if r["d1"] and r["gfoul"] is not None and r["act"] and r["close_total"] is not None and r["close_spread_home"] is not None]
    by_id = {r["id"]: r for r in feats if r["gfoul"] is not None}
    res["meta"].update(feature_games=len([r for r in feats if r["gfoul"] is not None]), lined_d1_feature_games=len(F),
                       days=len({r["day"] for r in F}), player_rows=len(prow))

    # --- parity with the CLA-159 table (jq build, play-by-play possessions)
    ref = {}
    for r in fm.read_jsonl(os.path.join(REP, "CLA-159_scripts", "tg159.jsonl")):
        ref.setdefault(r["id"], {})[r["s"]] = r
    j = [(by_id[i], s) for i, s in ref.items() if i in by_id and "h" in s and "a" in s]
    res["parity"] = {"ref_games": len(ref), "joined": len(j),
                     "same_day": sum(1 for a, s in j if a["day"] == s["h"]["day"]),
                     "r_gfoul": pearson([a["gfoul"] for a, s in j], [s["h"]["foul_add"] + s["a"]["foul_add"] for a, s in j]),
                     "r_ft_add_home": pearson([a["ft_add_home"] for a, s in j], [s["h"]["ft_add"] for a, s in j]),
                     "max_abs_ft_add_home": max(abs(a["ft_add_home"] - s["h"]["ft_add"]) for a, s in j),
                     "mean_gfoul_mine": mean([a["gfoul"] for a, s in j]),
                     "mean_gfoul_ref": mean([s["h"]["foul_add"] + s["a"]["foul_add"] for a, s in j])}

    # --- stage one: does the matchup predict the whistle?
    side_rows = []
    for r in F:
        for s, o, sgn in (("home", "away", 1), ("away", "home", -1)):
            a = r["act"][s]
            itt = (r["close_total"] - sgn * r["close_spread_home"]) / 2.0
            side_rows.append({"d": r["day"], "ft_add": r["ft_add_" + s], "ft_mult": r["ft_mult_" + s], "foul_add": r["foul_add_" + s],
                              "ftr": a["fta"] / a["fga"], "fta": a["fta"], "exp_fta": r["exp_fta_" + s],
                              "opf_rate": r["act"][o]["pf"] / a["poss"], "pts": a["pts"], "itt": itt})
    sx = sorted(side_rows, key=lambda q: q["ft_add"])
    n3 = len(sx) // 3
    res["stage_one"] = {"team_games": len(side_rows),
                        "r_ft_add_ftr": pearson([q["ft_add"] for q in side_rows], [q["ftr"] for q in side_rows]),
                        "r_ft_mult_ftr": pearson([q["ft_mult"] for q in side_rows], [q["ftr"] for q in side_rows]),
                        "r_foul_add_fouls_drawn": pearson([q["foul_add"] for q in side_rows], [q["opf_rate"] for q in side_rows]),
                        "r_ft_add_pts_minus_itt": pearson([q["ft_add"] for q in side_rows], [q["pts"] - q["itt"] for q in side_rows]),
                        "exp_fta_bias": mean([q["fta"] - q["exp_fta"] for q in side_rows]),
                        "exp_fta_mae": mean([abs(q["fta"] - q["exp_fta"]) for q in side_rows]),
                        "resid_sd_ftr": math.sqrt(mean([(q["ftr"] - q["ft_add"]) ** 2 for q in side_rows])),
                        "thirds": [{"n": len(c), "ft_add": mean([q["ft_add"] for q in c]), "ftr": mean([q["ftr"] for q in c]),
                                    "fta": mean([q["fta"] for q in c]), "exp_fta": mean([q["exp_fta"] for q in c]),
                                    "pts_minus_itt": mean([q["pts"] - q["itt"] for q in c])}
                                   for c in (sx[:n3], sx[n3:2 * n3], sx[2 * n3:])]}

    # --- box-score legs
    for D in (15, 20, 25, 30):
        res["cells"].append(rep("BOX_NO_OVER+%d:gfoul" % D, [{"d": r["day"], "x": r["gfoul"], "y": int(r["act"]["home"]["pts"] + r["act"]["away"]["pts"] < r["close_total"] + D)} for r in F]))
        res["cells"].append(rep("BOX_YES_OVER-%d:gfoul" % D, [{"d": r["day"], "x": r["gfoul"], "y": int(r["act"]["home"]["pts"] + r["act"]["away"]["pts"] > r["close_total"] - D)} for r in F]))
    for D in (10, 12, 15):
        sp = []
        for r in F:
            if r["close_spread_home"] == 0:
                continue
            fav_home = r["close_spread_home"] < 0
            fmg = (r["act"]["home"]["pts"] - r["act"]["away"]["pts"]) * (1 if fav_home else -1)
            sp.append({"d": r["day"], "x": r["dft_home"] * (1 if fav_home else -1), "fm": fmg, "sp": abs(r["close_spread_home"])})
        res["cells"].append(rep("BOX_NO_DOG+%d:dft_fav" % D, [dict(q, y=int(q["fm"] > q["sp"] - D)) for q in sp]))
        res["cells"].append(rep("BOX_NO_FAV+%d:dft_fav" % D, [dict(q, y=int(q["fm"] < q["sp"] + D)) for q in sp]))
    for D in (10, 15):
        res["cells"].append(rep("BOX_TEAM_FLOOR-%d:ft_add" % D, [{"d": q["d"], "x": q["ft_add"], "y": int(q["pts"] > q["itt"] - D)} for q in side_rows]))
        res["cells"].append(rep("BOX_TEAM_NO_CEIL+%d:ft_add" % D, [{"d": q["d"], "x": q["ft_add"], "y": int(q["pts"] < q["itt"] + D)} for q in side_rows]))

    # --- player proxies (no priced NCAAB player legs on disk)
    hi = [p for p in prow if p["drawer_class"] == "HI"]
    res["cells"].append(rep("PL_FLOOR25:ALL:opp_ftr_d", [{"d": p["d"], "x": p["opp_ftr_d_index"], "y": int(p["pts"] >= 0.25 * p["mean_pts"])} for p in prow]))
    res["cells"].append(rep("PL_FLOOR25:HI:opp_pfr", [{"d": p["d"], "x": p["opp_pfr"], "y": int(p["pts"] >= 0.25 * p["mean_pts"])} for p in hi]))
    res["cells"].append(rep("PL_FLOOR35:HI:opp_pfr", [{"d": p["d"], "x": p["opp_pfr"], "y": int(p["pts"] >= 0.35 * p["mean_pts"])} for p in hi]))
    res["cells"].append(rep("PL_NO_CEIL200:HI:opp_pfr", [{"d": p["d"], "x": p["opp_pfr"], "y": int(p["pts"] < 2.0 * p["mean_pts"])} for p in hi]))
    res["cells"].append(rep("PL_BREAKOUT150:HI:opp_pfr", [{"d": p["d"], "x": p["opp_pfr"], "y": int(p["pts"] >= 1.5 * p["mean_pts"])} for p in hi]))
    res["player_stage_one"] = {}
    for cls in ("HI", "LO"):
        q = sorted([p for p in prow if p["drawer_class"] == cls], key=lambda p: p["opp_ftr_d_index"])
        k = len(q) // 3
        res["player_stage_one"][cls] = [{"n": len(c), "fta": mean([p["fta"] for p in c]), "exp_fta": mean([p["exp_fta"] for p in c]),
                                         "pts_over_mean": mean([p["pts"] for p in c]) / mean([p["mean_pts"] for p in c])}
                                        for c in (q[:k], q[k:2 * k], q[2 * k:])]

    # --- real Kalshi total legs (last pregame mid is the baseline)
    kt = [r for r in fm.read_jsonl(os.path.join(REP, "CLA-119_scripts", "kal_tot2.jsonl"))
          if r.get("la") is not None and r.get("lm") is not None and 2 * (r["la"] - r["lm"]) < 0.05 and r["gid"] in by_id]
    for r in kt:
        r["x"], r["p"], r["y"] = by_id[r["gid"]]["gfoul"], r["lm"], r["hit"]
    res["meta"]["kalshi_total_legs"] = len(kt)
    for sd in ("no", "yes"):
        res["cells"].append(rep("KAL_TOTAL_%s:all:gfoul" % sd.upper(), [r for r in kt if r["sd"] == sd]))
        res["cells"].append(rep("KAL_TOTAL_%s:ask90:gfoul" % sd.upper(), [r for r in kt if r["sd"] == sd and r["la"] >= 0.90]))
        one = {}
        for r in kt:
            if r["sd"] == sd and r["lm"] >= 0.90 and (r["gid"] not in one or r["lm"] < one[r["gid"]]["lm"]):
                one[r["gid"]] = r
        res["cells"].append(rep("KAL_TOTAL_%s:H1_one_per_game_mid90:gfoul" % sd.upper(), list(one.values())))

    # --- real Kalshi spread legs: x = named team's foul edge, signed so that higher = leg should do better
    ks, side_ok = [], [0, 0]
    with open(os.path.join(REP, "CLA-090_scripts", "legs_fl.jsonl"), "r", encoding="utf-8") as fh:
        for line in fh:
            if '"ncaab"' not in line or '"spread"' not in line:
                continue
            r = json.loads(line)
            if r.get("m") != "spread" or r.get("la") is None or r.get("lm") is None or 2 * (r["la"] - r["lm"]) >= 0.05 or r.get("gid") not in by_id:
                continue
            ev = re.sub(r"^KXNCAAMBSPREAD-\d{2}[A-Z]{3}\d{2}", "", r["e"])
            ab = re.sub(r"\d+$", "", r["tk"].rsplit("-", 1)[-1])
            named = "home" if ev.endswith(ab) and not ev.startswith(ab) else ("away" if ev.startswith(ab) and not ev.endswith(ab) else None)
            if named is None or r.get("hit") is None or r.get("thr") is None:
                continue
            f = by_id[r["gid"]]
            if not f["act"]:
                continue
            margin = (f["act"]["home"]["pts"] - f["act"]["away"]["pts"]) * (1 if named == "home" else -1)
            yes_hit = margin > r["thr"]
            side_ok[0] += int((yes_hit if r["sd"] == "yes" else not yes_hit) == bool(r["hit"])); side_ok[1] += 1
            edge = f["dft_home"] * (1 if named == "home" else -1)
            ks.append({"d": r["tip"][:10], "x": edge * (1 if r["sd"] == "yes" else -1), "p": r["lm"], "y": r["hit"], "sd": r["sd"], "la": r["la"]})
    res["meta"]["kalshi_spread_legs"] = len(ks)
    res["meta"]["kalshi_spread_side_check"] = side_ok
    res["cells"].append(rep("KAL_SPREAD:all_sides:ask90:signed_edge", [r for r in ks if r["la"] >= 0.90]))
    res["cells"].append(rep("KAL_SPREAD:all_sides:all:signed_edge", ks))
    res["cells"].append(rep("KAL_SPREAD_NO:ask90:signed_edge", [r for r in ks if r["la"] >= 0.90 and r["sd"] == "no"]))

    # --- dry run of the promotion gates on the in-sample cells (NOT a promotion test: needs dates after 2026-12-23)
    cells = {c["fam"]: c for c in res["cells"]}
    res["promotion_dry_run"] = {
        "H1": promotion_check(cells["KAL_TOTAL_NO:H1_one_per_game_mid90:gfoul"], 0.03, need_n_outer=600),
        "H2": promotion_check(cells["KAL_SPREAD:all_sides:ask90:signed_edge"], 0.0)}
    with open(os.path.join(HERE, "backtest249.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)

    def pct(v):
        return "  n/a" if v is None else "%5.1f" % (100 * v)
    print(json.dumps(res["meta"]))
    print("parity", json.dumps({k: (round(v, 5) if isinstance(v, float) else v) for k, v in res["parity"].items()}))
    print("stage_one", json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in res["stage_one"].items() if k != "thirds"}))
    for t in res["stage_one"]["thirds"]:
        print("  third", json.dumps({k: round(v, 3) for k, v in t.items()}))
    print("player_stage_one", json.dumps({k: [{a: round(b, 3) for a, b in t.items()} for t in v] for k, v in res["player_stage_one"].items()}))
    print("%-44s %5s %4s %5s %5s | %-23s | %6s %5s %5s %5s | %8s %8s %9s %5s" % ("cell", "n", "days", "hit", "p0", "hit by third (n)", "gap", "z", "z_h1", "z_h2", "brier0", "brier1", "delta", "z"))
    for c in res["cells"]:
        if "ter" not in c:
            print("%-44s %5d  %s" % (c["fam"], c["n"], c.get("note")))
            continue
        d, b = c["d31"] or {}, c["brier"]
        print("%-44s %5d %4d %s %s | %s | %6s %5s %5s %5s | %.5f %.5f %+.5f %5.1f" % (
            c["fam"], c["n"], c["days"], pct(c["hit"]), pct(c["p0"]),
            " ".join("%s(%d)" % (pct(t["hit"]).strip(), t["n"]) for t in c["ter"]),
            "%+.1f" % (100 * d["diff"]) if d else "n/a", "%.1f" % d["z"] if d and d.get("z") is not None else "n/a",
            "%.1f" % c["h1"]["z"] if c["h1"] and c["h1"]["z"] is not None else "n/a",
            "%.1f" % c["h2"]["z"] if c["h2"] and c["h2"]["z"] is not None else "n/a",
            b["b0"], b["b1"], b["del"], b["z"] or 0))
    print("promotion_dry_run", json.dumps(res["promotion_dry_run"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
