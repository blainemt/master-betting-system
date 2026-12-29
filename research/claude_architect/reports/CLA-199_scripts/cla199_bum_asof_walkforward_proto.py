#!/usr/bin/env python3
"""CLA-199 prototype: as-of BUM / CALL / SELL rebuild and chronological walk-forward on MLB strikeout rungs.

STATUS: UNEXECUTED. The parallel runner that wrote this file refuses Python, and multi-season pitch
locations are not on disk (only research/mlb_specialist/samples/sc.csv, one day). Treat every line as a
specification until the self-checks at the bottom pass on a real run.

What it does
  1. Scores every taken pitch against a league strike curve fitted ONLY on the trailing 365 days before the
     first day of the pitch's month (no same-month or future pitches enter the curve).
  2. Sums per game: CALL, SELL (close true balls), RB (routine true balls), CSAE (net called strikes above
     expected), BUM surprisal weights. Identity checked per game: CSAE = CALL + 2 * (SELL + RB).
  3. Builds per-umpire as-of indices from plate games on strictly earlier dates.
  4. Tests, by season and pooled, with date-clustered errors:
       B1 fidelity      season-level odd/even and year-to-year correlations of BUM raw, CALL, SELL
       B2 persistence   game BUM raw / game CALL on the as-of index
       B3 direction     game CSAE on as-of BUM; partial of BUM given as-of SELL (the CLA-199 question)
       B4 response      starter strikeout and walk residuals on as-of NCS and on as-of BUM
       B5 leg cells     YES 2+/3+/4+ and NO 8+/9+/10+ hit rate by as-of BUM third (cuts from earlier seasons)
  Real Kalshi legs and totals are scored by passing the per-game index file written here into
  CLA-096_scripts/bt_mlb_ump.py (ticket B-T3); that script already holds the audited leg and totals joins.

Inputs (read-only)
  --statcast  glob of pitch-level parquet with: game_pk, game_date, at_bat_number, pitch_number, plate_x,
              plate_z, sz_top, sz_bot, description, stand
  --orig      optional JSONL {game_pk, at_bat_number, pitch_number, original_call} for 2026+ challenged pitches
  games/box   research/freebuff_runs/fbq529_work/games_20xx.parquet (hp_ump_id) and box_starters_20xx.parquet
usage (repo root): python3 research/claude_architect/reports/CLA-199_scripts/cla199_bum_asof_walkforward_proto.py \
           --statcast "/path/statcast_20*.parquet" --out research/claude_architect/reports/CLA-199_scripts/out_bum_wf.json
"""
import argparse
import glob
import json
import math
import os
from collections import defaultdict

import pyarrow.parquet as pq

D = "research/freebuff_runs/fbq529_work"
HW_FT = 17.0 / 2.0 / 12.0      # half plate width, feet
R_FT = 1.45 / 12.0             # ball radius, feet
BIN_IN = 0.25                  # curve bin, inches
MAX_IN = 6.0                   # beyond this the call is treated as certain
CLOSE_G = 0.90                 # "close" = league accuracy under 90%
G_CAP = 0.995                  # cap inside the surprisal weight
K_CALL, K_SELL, K_BUM, K_NCS = 9.5, 8.0, 8.5, 9.0   # shrink, plate games (CLA-095 section 5.2)
MIN_UMP = 30                   # prior plate games before an umpire is ranked
LG_K, LG_BB, PRIOR_BF = 0.225, 0.082, 150.0        # same pitcher baseline as CLA-096
TAKE = {"called_strike": 1, "ball": 0, "blocked_ball": 0}


def edge_distance(x, z, top, bot, stand):
    """Signed distance in inches to the ball-touch boundary; positive = true strike. Corners are not rounded."""
    mh = HW_FT + R_FT - abs(x)
    mt = top + R_FT - z
    mb = z - (bot - R_FT)
    m = min(mh, mt, mb)
    if m == mh:
        inside = (stand == "R" and x < 0) or (stand == "L" and x > 0)
        edge = "in" if inside else "out"
    else:
        edge = "top" if m == mt else "bot"
    return m * 12.0, edge


def month_key(d):
    return int(d[0:4]) * 12 + int(d[5:7]) - 1


def load_takes(pattern, orig_path):
    orig = {}
    if orig_path:
        for line in open(orig_path):
            r = json.loads(line)
            orig[(r["game_pk"], r["at_bat_number"], r["pitch_number"])] = r["original_call"]
    cols = ["game_pk", "game_date", "at_bat_number", "pitch_number", "plate_x", "plate_z", "sz_top", "sz_bot", "description", "stand"]
    out = []
    for f in sorted(glob.glob(pattern)):
        for r in pq.read_table(f, columns=cols).to_pylist():
            desc = orig.get((r["game_pk"], r["at_bat_number"], r["pitch_number"]), r["description"])
            if desc not in TAKE or None in (r["plate_x"], r["plate_z"], r["sz_top"], r["sz_bot"]):
                continue
            d, edge = edge_distance(r["plate_x"], r["plate_z"], r["sz_top"], r["sz_bot"], r["stand"])
            b = int(math.floor(max(-MAX_IN, min(MAX_IN - 1e-9, d)) / BIN_IN))
            out.append((str(r["game_date"])[:10], r["game_pk"], edge, b, d, TAKE[desc]))
    out.sort()
    return out


def build_curves(takes):
    """curve[m][(edge, bin)] = (n, strikes) over the 12 calendar months before month m."""
    by_month = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for dt, _, edge, b, _, cs in takes:
        c = by_month[month_key(dt)][(edge, b)]
        c[0] += 1
        c[1] += cs
    curves = {}
    for m in sorted(by_month):
        acc = defaultdict(lambda: [0, 0])
        for back in range(1, 13):
            for k, v in by_month.get(m - back, {}).items():
                acc[k][0] += v[0]
                acc[k][1] += v[1]
        curves[m] = acc
    return curves


def p_strike(curve, edge, b):
    n = s = 0
    for rad in range(0, 5):                      # widen until 200 pitches
        n = s = 0
        for bb in range(b - rad, b + rad + 1):
            v = curve.get((edge, bb))
            if v:
                n += v[0]
                s += v[1]
        if n >= 200:
            break
    if n < 50:
        return None
    return min(0.999, max(0.001, (s + 0.5) / (n + 1.0)))


def score_games(takes, curves):
    G = defaultdict(lambda: defaultdict(float))
    for dt, pk, edge, b, d, cs in takes:
        curve = curves.get(month_key(dt))
        p = p_strike(curve, edge, b) if curve else None
        if p is None:
            continue
        strike = d > 0
        g = p if strike else 1.0 - p
        ok = 1 if (cs == 1) == strike else 0
        w = -math.log(1.0 - min(g, G_CAP))
        a = G[pk]
        a["date"] = dt
        a["takes"] += 1
        a["call"] += ok - g
        a["csae"] += cs - p
        a["ew"] += (1.0 - g) * w
        a["aw"] += (1 - ok) * w
        if not strike:
            a["sell" if g < CLOSE_G else "rb"] += cs - p
            if g >= CLOSE_G and cs == 1:
                a["blown_b2s"] += 1
        elif g >= CLOSE_G and cs == 0:
            a["blown_s2b"] += 1
        a["csae_" + edge] += cs - p
    for a in G.values():
        a["bum_raw"] = 100.0 * (1.0 - a["aw"] / a["ew"]) if a["ew"] > 0 else 0.0
        a["ident_gap"] = a["call"] + 2.0 * (a["sell"] + a["rb"]) - a["csae"]     # must be ~0
    return G


def slope(xs, ys, keys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    g = defaultdict(float)
    for x, y, k in zip(xs, ys, keys):
        g[k] += (x - mx) * (y - my - b * (x - mx))
    c = len(g)
    se = math.sqrt(sum(v * v for v in g.values()) * c / (c - 1)) / sxx
    return {"n": n, "slope": round(b, 4), "se": round(se, 4), "z": round(b / se, 2), "clusters": c}


def partial2(x1, x2, ys, keys):
    """OLS of y on centred x1 and x2 with a date-cluster sandwich; returns the x1 coefficient given x2."""
    n = len(ys)
    m1, m2, my = sum(x1) / n, sum(x2) / n, sum(ys) / n
    a = [v - m1 for v in x1]
    b = [v - m2 for v in x2]
    y = [v - my for v in ys]
    s11, s22, s12 = sum(v * v for v in a), sum(v * v for v in b), sum(u * v for u, v in zip(a, b))
    det = s11 * s22 - s12 * s12
    b1 = (s22 * sum(u * v for u, v in zip(a, y)) - s12 * sum(u * v for u, v in zip(b, y))) / det
    b2 = (s11 * sum(u * v for u, v in zip(b, y)) - s12 * sum(u * v for u, v in zip(a, y))) / det
    g = defaultdict(lambda: [0.0, 0.0])
    for u, v, yy, k in zip(a, b, y, keys):
        e = yy - b1 * u - b2 * v
        g[k][0] += u * e
        g[k][1] += v * e
    m11 = sum(v[0] * v[0] for v in g.values())
    m22 = sum(v[1] * v[1] for v in g.values())
    m12 = sum(v[0] * v[1] for v in g.values())
    var1 = (s22 * s22 * m11 - 2 * s22 * s12 * m12 + s12 * s12 * m22) / (det * det)
    se = math.sqrt(var1 * len(g) / (len(g) - 1))
    return {"n": n, "b_bum_given_sell": round(b1, 5), "se": round(se, 5), "z": round(b1 / se, 2), "b_sell": round(b2, 4)}


def cl_mean(vals, keys):
    n = len(vals)
    m = sum(vals) / n
    g = defaultdict(float)
    for v, k in zip(vals, keys):
        g[k] += v - m
    c = len(g)
    return round(100 * m, 2), round(100 * math.sqrt(sum(x * x for x in g.values()) / (n * n) * c / (c - 1)), 2), n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--statcast", required=True)
    ap.add_argument("--orig", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    takes = load_takes(args.statcast, args.orig)
    G = score_games(takes, build_curves(takes))

    games, starts = {}, defaultdict(list)
    for y in (2023, 2024, 2025, 2026):
        for r in pq.read_table(os.path.join(D, "games_%d.parquet" % y)).to_pylist():
            if r["game_type"] == "R" and r["status"] == "Final" and r["hp_ump_id"] and r["game_pk"] in G:
                games[r["game_pk"]] = dict(pk=r["game_pk"], s=r["season"], d=str(r["official_date"])[:10], ump=r["hp_ump_id"])
        for r in pq.read_table(os.path.join(D, "box_starters_%d.parquet" % y)).to_pylist():
            if r["gamesStarted"] == 1 and r["battersFaced"]:
                starts[r["game_pk"]].append(dict(pid=r["pitcher_id"], K=r["strikeOuts"], BB=r["baseOnBalls"], BF=r["battersFaced"]))
    order = sorted(games.values(), key=lambda g: (g["d"], g["pk"]))

    U = defaultdict(lambda: defaultdict(float))     # umpire running sums
    P = defaultdict(lambda: [0.0, 0.0, 0.0])        # pitcher K, BB, BF to date
    LG = defaultdict(lambda: [0.0, 0.0, 0])         # season: sum kres, sum bbres, games
    EWBAR = [0.0, 0]                                # league mean expected weight per game, to date
    rows, by_season_idx = [], defaultdict(list)
    i = 0
    while i < len(order):
        j = i
        while j < len(order) and order[j]["d"] == order[i]["d"]:
            j += 1
        day = order[i:j]
        pend = []
        for g in day:                                # READ state first
            a, u = G[g["pk"]], U[g["ump"]]
            n = u["n"]
            ewbar = EWBAR[0] / EWBAR[1] if EWBAR[1] else 15.0
            idx = dict(n=n,
                       bum=100.0 * (1.0 - (u["aw"] + K_BUM * ewbar) / (u["ew"] + K_BUM * ewbar)),
                       call=u["call"] / (n + K_CALL), sell=u["sell"] / (n + K_SELL), ncs=u["csae"] / (n + K_NCS))
            kres = bbres = None
            st = starts.get(g["pk"]) or []
            if len(st) == 2:
                kres = bbres = 0.0
                for s in st:
                    pk_, pb_, pf_ = P[s["pid"]]
                    kres += s["K"] - s["BF"] * (pk_ + LG_K * PRIOR_BF) / (pf_ + PRIOR_BF)
                    bbres += s["BB"] - s["BF"] * (pb_ + LG_BB * PRIOR_BF) / (pf_ + PRIOR_BF)
                lg = LG[g["s"]]
                pend.append((g["s"], kres, bbres))
                if lg[2]:
                    kres, bbres = kres - lg[0] / lg[2], bbres - lg[1] / lg[2]
            rows.append(dict(pk=g["pk"], d=g["d"], s=g["s"], ump=g["ump"], idx=idx, game=dict(a), kres=kres, bbres=bbres, st=st))
        for g in day:                                # THEN update
            a, u = G[g["pk"]], U[g["ump"]]
            u["n"] += 1
            for k in ("aw", "ew", "call", "sell", "csae"):
                u[k] += a[k]
            EWBAR[0] += a["ew"]
            EWBAR[1] += 1
            for s in starts.get(g["pk"]) or []:
                p = P[s["pid"]]
                p[0] += s["K"]
                p[1] += s["BB"]
                p[2] += s["BF"]
        for s, k, b in pend:
            LG[s][0] += k
            LG[s][1] += b
            LG[s][2] += 1
        i = j

    ev = [r for r in rows if r["s"] >= 2024 and r["idx"]["n"] >= MIN_UMP]
    out = {"status": "prototype run", "games_scored": len(rows), "eval_games": len(ev),
           "max_ident_gap": max(abs(r["game"]["ident_gap"]) for r in rows),
           "idx_mean": {k: round(sum(r["idx"][k] for r in ev) / len(ev), 4) for k in ("bum", "call", "sell", "ncs")}}
    key = [r["d"] for r in ev]
    out["B2_persistence"] = {"bum": slope([r["idx"]["bum"] for r in ev], [r["game"]["bum_raw"] for r in ev], key),
                             "call": slope([r["idx"]["call"] for r in ev], [r["game"]["call"] for r in ev], key)}
    out["B3_direction"] = {"csae_on_bum": slope([r["idx"]["bum"] for r in ev], [r["game"]["csae"] for r in ev], key),
                           "csae_on_sell": slope([r["idx"]["sell"] for r in ev], [r["game"]["csae"] for r in ev], key),
                           "csae_on_ncs": slope([r["idx"]["ncs"] for r in ev], [r["game"]["csae"] for r in ev], key),
                           "bum_given_sell": partial2([r["idx"]["bum"] for r in ev], [r["idx"]["sell"] for r in ev], [r["game"]["csae"] for r in ev], key)}
    kk = [r for r in ev if r["kres"] is not None]
    out["B4_response"] = {}
    for name, f in (("ncs", lambda r: r["idx"]["ncs"]), ("bum", lambda r: r["idx"]["bum"])):
        for yv in ("kres", "bbres"):
            out["B4_response"]["%s_on_%s" % (yv, name)] = slope([f(r) for r in kk], [r[yv] for r in kk], [r["d"] for r in kk])
            for s in (2024, 2025, 2026):
                ss = [r for r in kk if r["s"] == s]
                if len(ss) > 200:
                    out["B4_response"]["%s_on_%s_%d" % (yv, name, s)] = slope([f(r) for r in ss], [r[yv] for r in ss], [r["d"] for r in ss])
    cells = defaultdict(lambda: defaultdict(lambda: ([], [])))
    for s in (2024, 2025, 2026):
        prior = sorted(r["idx"]["bum"] for r in rows if r["s"] < s and r["idx"]["n"] >= MIN_UMP)
        if len(prior) < 300:
            continue
        c1, c2 = prior[len(prior) // 3], prior[2 * len(prior) // 3]
        for r in (x for x in kk if x["s"] == s):
            t = "low_bum" if r["idx"]["bum"] < c1 else "mid_bum" if r["idx"]["bum"] < c2 else "high_bum"
            for stt in r["st"]:
                for leg, hit in (("YES 2+", stt["K"] >= 2), ("YES 3+", stt["K"] >= 3), ("YES 4+", stt["K"] >= 4),
                                 ("NO 8+", stt["K"] < 8), ("NO 9+", stt["K"] < 9), ("NO 10+", stt["K"] < 10)):
                    for scope in ("all", str(s)):
                        v, k = cells[leg + "|" + scope][t]
                        v.append(1.0 if hit else 0.0)
                        k.append(r["d"])
    out["B5_leg_cells_hit_se_n"] = {leg: {t: cl_mean(v, k) for t, (v, k) in d.items()} for leg, d in cells.items()}
    with open(args.out, "w") as f:
        json.dump(out, f, indent=1)
    with open(os.path.splitext(args.out)[0] + "_game_idx.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(dict(pk=r["pk"], d=r["d"], s=r["s"], ump=r["ump"], idx=r["idx"], game=r["game"])) + "\n")
    # Self-checks before any number is quoted:
    #   max_ident_gap < 1e-6; idx_mean within 0.05 SD of zero for call, sell, ncs; B2 t >= 4 in every season;
    #   season-level BUM raw year-to-year r within 0.10 of the thread value 0.726 (B1, compute from the game file).
    print(json.dumps({k: out[k] for k in ("games_scored", "eval_games", "max_ident_gap", "idx_mean")}))


if __name__ == "__main__":
    main()
