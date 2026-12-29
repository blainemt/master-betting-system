"""CLA-096 re-run: test the ice-time half of the S4 NHL role-change flag (Reddit 1xhloz6).

Flag (strictly earlier games only):
  toi_dec = decayed mean of total ice time (min), half-life 10 games;  toi_l3 = mean of the last 3 games
  role_up = toi_l3 - toi_dec >= 2.0 ; role_down = toi_l3 - toi_dec <= -2.0
  eligibility: >= 10 earlier games and >= 3 games in the last 10 days
Part A: production v3 points pmf (CLA-068_scripts/joined.jsonl) residual by flag, date-clustered SE.
Part B: real Kalshi NHL points legs (CLA-060_scripts/ft_legs.jsonl + ft_results.jsonl), hit minus ask and minus mid.
Power-play ice time by player is not in the cached box scores, so the PP-share half of S4 is NOT tested here.
Read-only. usage (repo root): python3 -I research/claude_architect/reports/CLA-096_scripts/bt_nhl_role.py
"""
import json
import math
import os
from collections import defaultdict
from datetime import date

BOX = "research/nhl/cos050_cos051_2026-12-22/phys/box"
R = "research/claude_architect/reports/"
UP, DOWN, HALF = 2.0, -2.0, 10.0


def mins(s):
    try:
        a, b = s.split(":")
        return int(a) + int(b) / 60.0
    except Exception:
        return None


def dnum(s):
    y, m, d = (int(x) for x in s[:10].split("-"))
    return date(y, m, d).toordinal()


def cl(vals, keys):
    n = len(vals)
    if n == 0:
        return None
    m = sum(vals) / n
    g = defaultdict(float)
    for v, k in zip(vals, keys):
        g[k] += v - m
    G = len(g)
    se = math.sqrt(sum(x * x for x in g.values()) / (n * n) * (G / (G - 1))) if G > 1 else None
    return m, se, G


def fmt(vals, keys, scale=100.0):
    c = cl(vals, keys)
    if c is None:
        return None
    return [round(scale * c[0], 2), round(scale * c[1], 2) if c[1] is not None else None, c[2]]


def build():
    games = []
    for f in sorted(os.listdir(BOX)):
        if not f.endswith(".json"):
            continue
        j = json.load(open(os.path.join(BOX, f)))
        pbs = j.get("playerByGameStats") or {}
        ps = []
        for side in ("awayTeam", "homeTeam"):
            ab = (j.get(side) or {}).get("abbrev")
            for grp in ("forwards", "defense"):
                for p in (pbs.get(side) or {}).get(grp) or []:
                    t = mins(p.get("toi") or "")
                    if t is None:
                        continue
                    ps.append(dict(p=p["playerId"], nm=((p.get("name") or {}).get("default") or "").lower(), T=ab, pos="D" if grp == "defense" else "F", toi=t, pts=p.get("points") or 0))
        games.append(dict(id=j["id"], d=j["gameDate"], P=ps))
    games.sort(key=lambda g: (g["d"], g["id"]))
    hist = defaultdict(list)
    feat = {}
    byname = {}
    i = 0
    while i < len(games):
        k = i
        while k < len(games) and games[k]["d"] == games[i]["d"]:
            k += 1
        day = games[i:k]
        dn = dnum(games[i]["d"])
        for g in day:
            for p in g["P"]:
                h = hist[p["p"]]
                rec = dict(n=len(h), toi=p["toi"], pts=p["pts"], pos=p["pos"], d=g["d"], flag=None, delta=None)
                if len(h) >= 10 and sum(1 for x in h if dn - x[0] <= 10) >= 3:
                    w = [0.5 ** ((len(h) - 1 - a) / HALF) for a in range(len(h))]
                    dec = sum(wi * x[1] for wi, x in zip(w, h)) / sum(w)
                    l3 = sum(x[1] for x in h[-3:]) / 3.0
                    rec["delta"] = l3 - dec
                    rec["dec"] = dec
                    rec["flag"] = "up" if l3 - dec >= UP else "down" if l3 - dec <= DOWN else "none"
                feat[(g["id"], p["p"])] = rec
                byname[(p["T"], g["d"], p["nm"])] = rec
        for g in day:
            for p in g["P"]:
                hist[p["p"]].append((dn, p["toi"]))
        i = k
    return feat, byname


def part_a(feat):
    rows = []
    for l in open(R + "CLA-068_scripts/joined.jsonl"):
        r = json.loads(l)
        f = feat.get((r["id"], r["p"]))
        if f is None or f["flag"] is None or not r.get("pp"):
            continue
        p1 = 1.0 - r["pp"][0]
        p2 = 1.0 - r["pp"][0] - r["pp"][1]
        rows.append(dict(d=r["d"], flag=f["flag"], delta=f["delta"], pos=f["pos"], y1=1.0 if r["pts"] >= 1 else 0.0, y2=1.0 if r["pts"] >= 2 else 0.0, p1=p1, p2=p2, toi_gain=f["toi"] - f["dec"], pm=r.get("pm"), pts=r["pts"]))
    out = {"player_games": len(rows), "dates": len({r["d"] for r in rows}), "window": [min(r["d"] for r in rows), max(r["d"] for r in rows)]}
    out["flag_share_pct"] = {k: round(100.0 * sum(1 for r in rows if r["flag"] == k) / len(rows), 2) for k in ("up", "none", "down")}
    ds = sorted({r["d"] for r in rows})
    mid = ds[len(ds) // 2]
    for name, sub in (("all", rows), ("first_half", [r for r in rows if r["d"] < mid]), ("second_half", [r for r in rows if r["d"] >= mid]), ("forwards", [r for r in rows if r["pos"] == "F"]), ("model_p1>=0.45", [r for r in rows if r["p1"] >= 0.45])):
        blk = {}
        for k in ("up", "none", "down"):
            s = [r for r in sub if r["flag"] == k]
            if not s:
                continue
            dk = [r["d"] for r in s]
            blk[k] = {
                "n": len(s),
                "toi_tonight_minus_decayed_min": fmt([r["toi_gain"] for r in s], dk, 1.0),
                "pred_p1_pct": round(100 * sum(r["p1"] for r in s) / len(s), 2),
                "hit_p1_pct": round(100 * sum(r["y1"] for r in s) / len(s), 2),
                "resid_p1_pp_se_dates": fmt([r["y1"] - r["p1"] for r in s], dk),
                "resid_p2_pp_se_dates": fmt([r["y2"] - r["p2"] for r in s], dk),
                "mean_pts_minus_model_mean": fmt([r["pts"] - r["pm"] for r in s if r["pm"] is not None], [r["d"] for r in s if r["pm"] is not None], 1.0),
                "brier_p1": round(sum((r["p1"] - r["y1"]) ** 2 for r in s) / len(s), 5),
            }
        for k in ("up", "down"):
            if k in blk and "none" in blk:
                a, b = blk[k]["resid_p1_pp_se_dates"], blk["none"]["resid_p1_pp_se_dates"]
                if a[1] and b[1]:
                    se = math.sqrt(a[1] ** 2 + b[1] ** 2)
                    blk[k + "_minus_none_resid_p1"] = [round(a[0] - b[0], 2), round(se, 2), round((a[0] - b[0]) / se, 2)]
        out[name] = blk
    # slope of the residual on delta (per minute), date-clustered
    xs = [r["delta"] for r in rows]
    ys = [r["y1"] - r["p1"] for r in rows]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    g = defaultdict(float)
    for r, x, y in zip(rows, xs, ys):
        g[r["d"]] += (x - mx) * (y - my - b * (x - mx))
    G = len(g)
    se = math.sqrt(sum(v * v for v in g.values()) * G / (G - 1)) / sxx
    out["slope_resid_p1_per_min_pp"] = [round(100 * b, 3), round(100 * se, 3), round(b / se, 2)]
    out["delta_sd_min"] = round(math.sqrt(sxx / len(xs)), 3)
    return out


def part_b(byname):
    res = {}
    for l in open(R + "CLA-060_scripts/ft_results.jsonl"):
        r = json.loads(l)
        res[r["k"]] = r.get("res")
    legs = []
    seen = miss = wide = 0
    for l in open(R + "CLA-060_scripts/ft_legs.jsonl"):
        r = json.loads(l)
        lp = r.get("lastpre") or {}
        y = res.get(r["k"])
        if y not in ("yes", "no") or not lp.get("ask") or not r["k"].startswith("KXNHLPTS"):
            continue
        seen += 1
        w = r["pl"].split(" ")
        nm = (w[0][:1] + ". " + " ".join(w[1:])).lower()
        f = byname.get((r["tm"], r["tip"][:10], nm))
        if f is None or f["flag"] is None:
            miss += 1
            continue
        bid = lp.get("bid")
        if bid is None or lp["ask"] - bid >= 0.05 - 1e-9:
            wide += 1
            continue
        legs.append(dict(d=r["tip"][:10], sd=r["sd"], th=r["th"], ask=lp["ask"], mid=0.5 * (lp["ask"] + bid), cp=lp.get("cp"), y=1.0 if y == r["sd"] else 0.0, flag=f["flag"]))
    out = {"graded_points_legs": seen, "no_flag_or_unjoined": miss, "dropped_width_5c_plus_or_no_bid": wide, "used": len(legs), "dates": len({x["d"] for x in legs})}
    for sd in ("no", "yes"):
        for band in ("all", "ask>=0.85"):
            blk = {}
            for k in ("up", "none", "down"):
                s = [x for x in legs if x["sd"] == sd and x["flag"] == k and (band == "all" or x["ask"] >= 0.85)]
                if not s:
                    continue
                dk = [x["d"] for x in s]
                blk[k] = {"n": len(s), "hit_pct": round(100 * sum(x["y"] for x in s) / len(s), 2), "ask_pct": round(100 * sum(x["ask"] for x in s) / len(s), 2), "hit_minus_ask_pp": fmt([x["y"] - x["ask"] for x in s], dk), "hit_minus_mid_pp": fmt([x["y"] - x["mid"] for x in s], dk), "brier_mid": round(sum((x["mid"] - x["y"]) ** 2 for x in s) / len(s), 5)}
            out[sd + "|" + band] = blk
    return out


if __name__ == "__main__":
    feat, byname = build()
    print(json.dumps({"flag_def": {"up_min": UP, "down_min": DOWN, "half_life_games": HALF}, "A_model_residual": part_a(feat), "B_kalshi_legs": part_b(byname)}, indent=1))
