"""CLA-935 walk-forward harness for MLB-05 (velocity decline) against the Kalshi mid.

Research / shadow only. Pure standard library. Reads one JSONL of graded
strikeout-ladder quotes and writes a JSON result. Never opens a database, never
calls an API, never places or prices an order.

Input row (the CLA-259 `legs259.jsonl` layout):
    d     slate date, YYYY-MM-DD
    g     game id
    p     pitcher id
    rung  strikeout rung (YES = rung or more strikeouts)
    y     1 if the YES side settled true, else 0
    bid   last pre-game YES bid (0-1)
    ask   last pre-game YES ask (0-1)
    d3    as-of three-start fastball velocity change in mph, or null

Usage:
    python3 cla935_wf.py --selftest
    python3 cla935_wf.py --legs legs259.jsonl --out res_wf.json [--shadow shadow.jsonl]
"""
import argparse
import json
import math
import random
from collections import defaultdict

SCHEMA = "cla935.mlb05.wf.shadow.v1"
B_FROZEN = 0.16      # log-odds per mph, fitted on 2023-2025 outcomes by CLA-307
CLIP = 2.0           # mph
RIDGE = 1.0
PRIOR_LEGS = 20000   # weight of the frozen coefficient in the blended arm
MIN_TRAIN = 1500
CUT = 0.5            # mph, class boundary fixed by CLA-307
OBF = {2: 1.977, 3: 2.004, 4: 2.024, 5: 2.040, 6: 2.053, 7: 2.063}

CLASSES = {
    "ALL": lambda r: True,
    "MID_10_90": lambda r: 0.10 <= r["mid"] <= 0.90,
    "RT25": lambda r: r["mid"] <= 0.25,
    "F85": lambda r: r["ask"] >= 0.85,
    "F90": lambda r: r["ask"] >= 0.90,
    "F96": lambda r: r["ask"] >= 0.96,
    "N85": lambda r: (1 - r["bid"]) >= 0.85,
    "N90": lambda r: (1 - r["bid"]) >= 0.90,
    "N95": lambda r: (1 - r["bid"]) >= 0.95,
}
NO_SIDE = {"N85", "N90", "N95"}


def lo(p):
    p = min(max(p, 0.005), 0.995)
    return math.log(p / (1 - p))


def sig(x):
    return 1 / (1 + math.exp(-x))


def vclass(d3):
    if d3 is None:
        return "MISS"
    if d3 <= -CUT:
        return "DN"
    if d3 >= CUT:
        return "UP"
    return "FLAT"


def prep(rows):
    out = []
    for r in rows:
        if r.get("bid") is None or r.get("ask") is None or r.get("y") is None:
            continue
        mid = (r["bid"] + r["ask"]) / 2
        d3 = r.get("d3")
        out.append({"d": r["d"], "mo": r["d"][:7], "g": r["g"], "p": r["p"], "rung": r["rung"],
                    "pg": "%s_%s" % (r["g"], r["p"]), "y": int(r["y"]), "bid": r["bid"], "ask": r["ask"],
                    "mid": mid, "o": lo(mid), "d3": d3,
                    "x": 0.0 if d3 is None else max(-CLIP, min(CLIP, d3)), "cls": vclass(d3)})
    return out


def fit_slope(rows, iters=12):
    """One-parameter offset logit, P(y) = sig(lo(mid) + b * x), ridge on b."""
    b = 0.0
    for _ in range(iters):
        g = -RIDGE * b
        h = RIDGE
        for r in rows:
            q = sig(r["o"] + b * r["x"])
            g += (r["y"] - q) * r["x"]
            h += q * (1 - q) * r["x"] * r["x"]
        b += g / h
    return b


def cmean(vals, keys):
    """Mean and cluster-robust standard error of the mean."""
    n = len(vals)
    if n == 0:
        return None
    mu = sum(vals) / n
    s = defaultdict(float)
    for v, k in zip(vals, keys):
        s[k] += v - mu
    se = math.sqrt(sum(x * x for x in s.values())) / n
    return {"m": mu, "se": se, "z": (mu / se if se > 0 else 0.0), "n": n, "clusters": len(s)}


def walk_forward(rows):
    months = sorted({r["mo"] for r in rows})
    scored = []
    folds = []
    for m in months:
        tr = [r for r in rows if r["mo"] < m and r["d3"] is not None]
        if len(tr) < MIN_TRAIN:
            continue
        b_exp = fit_slope(tr)
        b_bl = (PRIOR_LEGS * B_FROZEN + len(tr) * b_exp) / (PRIOR_LEGS + len(tr))
        te = [r for r in rows if r["mo"] == m]
        for r in te:
            s = dict(r)
            s["p_mid"] = r["mid"]
            s["p_frz"] = sig(r["o"] + B_FROZEN * r["x"])
            s["p_exp"] = sig(r["o"] + b_exp * r["x"])
            s["p_bl"] = sig(r["o"] + b_bl * r["x"])
            scored.append(s)
        folds.append({"test_month": m, "train_legs": len(tr), "test_legs": len(te),
                      "b_expanding": round(b_exp, 4), "b_blend": round(b_bl, 4)})
    return scored, folds


def class_table(scored):
    out = {}
    for name, f in CLASSES.items():
        sel = [r for r in scored if f(r)]
        if not sel:
            out[name] = {"n": 0}
            continue
        no = name in NO_SIDE
        n = len(sel)
        hit = sum((1 - r["y"]) if no else r["y"] for r in sel) / n
        price = sum((1 - r["bid"]) if no else r["ask"] for r in sel) / n
        row = {"n": n, "hit": round(hit, 4), "price": round(price, 4),
               "brier_mid": round(sum((r["p_mid"] - r["y"]) ** 2 for r in sel) / n, 5)}
        for arm in ("p_frz", "p_exp", "p_bl"):
            d = [(r[arm] - r["y"]) ** 2 - (r["p_mid"] - r["y"]) ** 2 for r in sel]
            cp = cmean(d, [r["p"] for r in sel])
            cd = cmean(d, [r["d"] for r in sel])
            row["d_brier_" + arm] = {"m": round(cp["m"], 6), "z_pitcher": round(cp["z"], 2),
                                     "z_date": round(cd["z"], 2)}
        cells = {}
        for c in ("DN", "FLAT", "UP", "MISS"):
            cs = [r for r in sel if r["cls"] == c]
            if cs:
                v = [((1 - r["y"]) - (1 - r["bid"])) if no else (r["y"] - r["ask"]) for r in cs]
                cm = cmean(v, [r["pg"] for r in cs])
                cells[c] = {"n": len(cs), "hit_minus_price_pp": round(100 * cm["m"], 2),
                            "se_pp": round(100 * cm["se"], 2)}
        row["cells"] = cells
        out[name] = row
    return out


def calibration(scored, arm, edges=(0.0, 0.10, 0.25, 0.50, 0.75, 0.85, 0.90, 0.96, 1.0001)):
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        sel = [r for r in scored if a <= r[arm] < b]
        if sel:
            out.append({"lo": a, "hi": round(min(b, 1.0), 2), "n": len(sel),
                        "p": round(sum(r[arm] for r in sel) / len(sel), 4),
                        "hit": round(sum(r["y"] for r in sel) / len(sel), 4)})
    return out


def sequential(scored):
    months = sorted({r["mo"] for r in scored})
    k = len(months)
    c = OBF.get(k, 2.06)
    out = []
    for i, m in enumerate(months, 1):
        sel = [r for r in scored if r["mo"] <= m]
        d = [(r["p_frz"] - r["y"]) ** 2 - (r["p_mid"] - r["y"]) ** 2 for r in sel]
        cm = cmean(d, [r["p"] for r in sel])
        out.append({"through": m, "n": len(sel), "d_brier": round(cm["m"], 6), "z_pitcher": round(cm["z"], 2),
                    "obf_bound": round(c * math.sqrt(k / i), 2), "bar_t3": abs(cm["z"]) >= 3.0})
    return out


def ladder_sum(rows):
    """One row per start: R = sum over rungs of (y - mid); OLS on x with date clusters."""
    st = {}
    for r in rows:
        if r["d3"] is None:
            continue
        s = st.setdefault(r["pg"], {"d": r["d"], "x": r["x"], "R": 0.0, "n": 0})
        s["R"] += r["y"] - r["mid"]
        s["n"] += 1
    S = list(st.values())
    n = len(S)
    if n < 10:
        return {"n": n}
    mx = sum(s["x"] for s in S) / n
    my = sum(s["R"] for s in S) / n
    sxx = sum((s["x"] - mx) ** 2 for s in S)
    b = sum((s["x"] - mx) * (s["R"] - my) for s in S) / sxx
    cl = defaultdict(float)
    for s in S:
        cl[s["d"]] += (s["x"] - mx) * ((s["R"] - my) - b * (s["x"] - mx))
    se = math.sqrt(sum(v * v for v in cl.values())) / sxx
    return {"n_starts": n, "strikeouts_per_mph_unpriced": round(b, 4), "se": round(se, 4), "z": round(b / se, 2)}


def selection_replay(scored, ks=(4, 8, 16), floor=0.85):
    """Per date, one floor per pitcher: top K by ask against top K by the frozen-tilt probability."""
    by = defaultdict(list)
    for r in scored:
        if r["ask"] >= floor:
            by[r["d"]].append(r)
    out = {}
    for k in ks:
        base_h = tilt_h = n = days = swaps = 0
        for d, legs in by.items():
            best = {}
            for r in legs:
                if r["p"] not in best or r["ask"] > best[r["p"]]["ask"]:
                    best[r["p"]] = r
            cand = list(best.values())
            if len(cand) < k:
                continue
            a = sorted(cand, key=lambda r: (-r["ask"], r["p"]))[:k]
            t = sorted(cand, key=lambda r: (-r["p_frz"], r["p"]))[:k]
            base_h += sum(r["y"] for r in a)
            tilt_h += sum(r["y"] for r in t)
            swaps += len({r["p"] for r in t} - {r["p"] for r in a})
            n += k
            days += 1
        out["K%d" % k] = {"days": days, "legs": n, "swaps": swaps,
                          "hit_by_ask": round(base_h / n, 4) if n else None,
                          "hit_by_tilt": round(tilt_h / n, 4) if n else None}
    return out


def shadow_row(r):
    """Per-leg shadow record. Never an order, never a probability handed to a builder."""
    return {"schema": SCHEMA, "slate_date": r["d"], "game_id": r["g"], "pitcher_id": r["p"], "rung": r["rung"],
            "yes_bid": r["bid"], "yes_ask": r["ask"], "mid": round(r["mid"], 4), "d3_mph": r["d3"],
            "velo_class": r["cls"], "p_mid": round(r["p_mid"], 4), "p_shadow_frozen": round(r["p_frz"], 4),
            "p_shadow_blend": round(r["p_bl"], 4), "lock_zone": r["ask"] >= 0.85 or (1 - r["bid"]) >= 0.85,
            "prot_floor_zone": r["ask"] >= 0.96, "action": "SHADOW_ONLY", "promoted": False,
            "y": r["y"]}


def run(raw):
    rows = prep(raw)
    scored, folds = walk_forward(rows)
    return {"schema": SCHEMA, "legs_in": len(rows), "legs_scored": len(scored), "folds": folds,
            "classes": class_table(scored), "calibration_frozen": calibration(scored, "p_frz"),
            "calibration_mid": calibration(scored, "p_mid"), "sequential_frozen": sequential(scored),
            "ladder_sum_all": ladder_sum(rows), "selection_replay": selection_replay(scored)}, scored


def pois_ge(mu, r):
    t = math.exp(-mu)
    c = t
    for k in range(1, r):
        t *= mu / k
        c += t
    return max(0.0, 1 - c)


def synth(seed, slope, days=180, starters=10):
    rnd = random.Random(seed)
    rows = []
    for i in range(days):
        mo = 4 + i // 30
        d = "2026-%02d-%02d" % (mo, 1 + i % 30)
        for s in range(starters):
            pid = rnd.randrange(1, 160)
            mu = rnd.uniform(4.0, 7.0)
            d3 = None if rnd.random() < 0.10 else rnd.gauss(0, 0.7)
            x = 0.0 if d3 is None else max(-CLIP, min(CLIP, d3))
            u = rnd.random()
            for rung in range(2, 10):
                pm = round(pois_ge(mu, rung), 2)
                if pm < 0.03 or pm > 0.97:
                    continue
                pt = sig(lo(pm) + slope * x)
                rows.append({"d": d, "g": i * 100 + s, "p": pid, "rung": rung, "y": 1 if u < pt else 0,
                             "bid": round(pm - 0.01, 2), "ask": round(pm + 0.01, 2), "d3": d3})
    return rows


def selftest():
    # 5,400 synthetic starts give a slope SE near 0.045, so the planted slope is
    # set to 0.40 and the tolerance to +-0.15 (about 3 SE). A first draft planted
    # 0.16 on 1,800 starts and could not tell it from zero (estimate 0.039).
    res, scored = run(synth(7, 0.40, starters=30))
    assert res["legs_scored"] > 5000, res["legs_scored"]
    last = res["folds"][-1]["b_expanding"]
    assert 0.25 < last < 0.55, last
    allc = res["classes"]["ALL"]["d_brier_p_frz"]
    assert allc["m"] < 0 and allc["z_pitcher"] < -2.0, allc
    assert res["ladder_sum_all"]["z"] > 2.0, res["ladder_sum_all"]
    sh = shadow_row(scored[0])
    assert sh["action"] == "SHADOW_ONLY" and sh["promoted"] is False
    res0, _ = run(synth(11, 0.0, starters=30))
    last0 = res0["folds"][-1]["b_expanding"]
    assert abs(last0) < 0.15, last0
    all0 = res0["classes"]["ALL"]["d_brier_p_frz"]
    assert all0["m"] > -0.0003, all0
    print(json.dumps({"selftest": "ok", "planted_0.40": {"folds": res["folds"], "ALL": res["classes"]["ALL"]["d_brier_p_frz"],
                                                           "F90": res["classes"]["F90"]["d_brier_p_frz"],
                                                           "F90_n": res["classes"]["F90"]["n"],
                                                           "F96_n": res["classes"]["F96"]["n"],
                                                           "ladder_sum": res["ladder_sum_all"],
                                                           "sequential": res["sequential_frozen"],
                                                           "selection": res["selection_replay"]},
                      "planted_0.00": {"b_last": last0, "ALL": all0, "ladder_sum": res0["ladder_sum_all"]}}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs")
    ap.add_argument("--out")
    ap.add_argument("--shadow")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    with open(a.legs) as fh:
        raw = [json.loads(x) for x in fh if x.strip()]
    res, scored = run(raw)
    if a.out:
        with open(a.out, "w") as fh:
            json.dump(res, fh, indent=1)
    if a.shadow:
        with open(a.shadow, "w") as fh:
            for r in scored:
                fh.write(json.dumps(shadow_row(r)) + "\n")
    print(json.dumps({"legs_scored": res["legs_scored"], "folds": res["folds"]}))


if __name__ == "__main__":
    main()
