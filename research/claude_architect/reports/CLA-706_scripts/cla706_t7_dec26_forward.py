"""T7: Dec 26 forward day (pre-seal slate; legs with a ticker date token of 26DEC27 or later are dropped).

Uses data/real_kalshi_combos.jsonl combo_fill rows (slate_date 2026-12-26) and their latest grading rows.
Scores: (a) Dec 1-25 price curve out of time on all Dec 26 fills; (b) leg calibration vs ask-1c by class
and ask band (U85 shadow); (c) per-leg realized minus need_curve; (d) K-split replay.
"""
import json
import math
import os
import re
import statistics as st
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla706_analysis as AN  # noqa: E402
import cla706_marginal_add as M  # noqa: E402

LEDGER = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
MON = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}


def token_date(tk):
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)", tk)
    if not m:
        return None
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}"


def f(x):
    try:
        return float(x)
    except Exception:
        return None


fills, grades = {}, {}
for line in open(LEDGER):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if str(r.get("slate_date")) != "2026-12-26":
        continue
    e = r.get("event")
    tk = r.get("ticker") or r.get("market_ticker")
    if e == "combo_fill" and isinstance(r.get("legs"), list) and tk not in fills:
        fills[tk] = r
    elif e in ("settlement", "leg_grades_update", "missed_legs_final_regrade"):
        grades.setdefault(tk, []).append(r)


def norm_leg_id(x):
    if isinstance(x, dict):
        return (x.get("ticker") or x.get("market_ticker") or "") + ":" + str(x.get("side") or "").lower()
    s = str(x)
    return s if ":" in s else s + ":"


def final_sets(rows):
    """Latest grading row wins. Hits are label strings 'title SIDE'; misses carry tickers in missed_legs_detail."""
    rows = sorted(rows, key=lambda r: str(r.get("graded_at") or r.get("settled_pt") or ""))
    hit, miss, complete = set(), set(), False
    for r in rows:
        h = r.get("hit_legs_final")
        if isinstance(h, list) and h:
            hit = {str(x) for x in h}
        det = r.get("missed_legs_detail")
        if isinstance(det, list):
            miss = {(d.get("ticker") or "") + ":" + str(d.get("side") or "").lower() for d in det if isinstance(d, dict)}
        complete = bool(r.get("graded_complete")) and not (r.get("n_unfinalized") or 0)
    return hit, miss, complete


sample = None
tickets, leg_rows = [], []
for tk, r in fills.items():
    legs = r["legs"]
    hit, miss, complete = final_sets(grades.get(tk, []))
    if sample is None and (hit or miss):
        sample = (sorted(hit)[:2], sorted(miss)[:2])
    L = []
    sealed = False
    for l in legs:
        t = l.get("ticker") or l.get("market_ticker")
        side = str(l.get("side") or "yes").lower()
        a = f(l.get("side_ask")) or f(l.get("ask"))
        d = token_date(t) or "9999"
        if d >= AN.SEAL:
            sealed = True
        lid = t + ":" + side
        lab = str(l.get("title") or "") + " " + side.upper()
        y = 0 if lid in miss else (1 if lab in hit else None)
        L.append({"t": t, "side": side, "a": a, "y": y, "d": d, "g": l.get("game") or l.get("game_key") or t.split("-")[1]})
    A = math.prod(x["a"] for x in L) if all(x["a"] for x in L) else None
    allin, cts = f(r.get("all_in") or r.get("allin")), f(r.get("contracts"))
    P = allin / cts if allin and cts else None
    tickets.append({"tk": tk, "tag": r.get("tag"), "A": A, "P": P, "stake": allin, "legs": L, "sealed_leg": sealed,
                    "n_quotes": r.get("quotes_seen"), "complete": complete})

T = AN.load_tickets()
cur = M.PriceCurve.fit([(t["A"], t["P"]) for t in T])
out = {"n_fills": len(tickets), "grade_id_sample": sample,
       "tickets_with_sealed_leg": sum(1 for t in tickets if t["sealed_leg"]),
       "tickets_complete": sum(1 for t in tickets if t["complete"]),
       "legs_total": sum(len(t["legs"]) for t in tickets),
       "legs_graded": sum(1 for t in tickets for x in t["legs"] if x["y"] is not None),
       "legs_ungraded_unsealed": sum(1 for t in tickets for x in t["legs"] if x["y"] is None and x["d"] < AN.SEAL)}

# (a) curve out of time, prices only
pr = [t for t in tickets if t["A"] and t["P"]]
errs = [cur.ln_r(t["A"]) - math.log(t["P"] / t["A"]) for t in pr]
out["curve_oot"] = {"n": len(pr), "median_signed_lnerr": round(st.median(errs), 3),
                    "share_curve_above_actual": round(sum(1 for e in errs if e > 0) / len(errs), 3),
                    "median_posted": round(st.median(1 / t["A"] for t in pr), 1)}
sl = AN.ols([[1.0, math.log(1 / t["A"])] for t in pr if 1 / t["A"] >= 10],
            [math.log(t["P"] / t["A"]) for t in pr if 1 / t["A"] >= 10])
out["curve_oot"]["dec26_slope_e"] = round(sl[1], 3)

# (b) unique-leg calibration on graded, unsealed legs
uniq = {}
for t in tickets:
    if not t["complete"]:
        continue
    for x in t["legs"]:
        if x["y"] is None or x["d"] >= AN.SEAL or x["a"] is None:
            continue
        k = x["t"] + ":" + x["side"]
        uniq.setdefault(k, {**x, "cls": M.classify(x["t"], x["side"])["cls"], "sport": M.classify(x["t"], x["side"])["sport"]})


def cell(rows):
    if not rows:
        return None
    g = defaultdict(float)
    for x in rows:
        g[x["g"]] += x["y"] - (x["a"] - 0.01)
    return {"n": len(rows), "games": len(g), "hit": round(100 * st.mean(x["y"] for x in rows), 1),
            "ask": round(100 * st.mean(x["a"] for x in rows), 1),
            "brier_ask_m1": round(st.mean((x["y"] - (x["a"] - 0.01)) ** 2 for x in rows), 4),
            "z_vs_ask_m1": round(AN.zstat(list(g.values())), 2) if len(g) > 1 else None}


U = list(uniq.values())
out["legs_all"] = cell(U)
out["by_class"] = {c: cell([x for x in U if x["cls"] == c]) for c in sorted({x["cls"] for x in U})}
out["by_sport"] = {s: cell([x for x in U if x["sport"] == s]) for s in sorted({str(x["sport"]) for x in U}) if s != "None"}
bands = [("<0.80", 0, 0.80), ("0.80-0.85 (U85)", 0.80, 0.85), ("0.85-0.90", 0.85, 0.90), ("0.90-0.96", 0.90, 0.96), (">=0.96", 0.96, 1.01)]
out["by_ask_band"] = {nm: cell([x for x in U if lo <= x["a"] < hi]) for nm, lo, hi in bands}
u85 = [x for x in U if 0.80 <= x["a"] < 0.85]
if u85:
    out["u85_check"] = {"n": len(u85), "hit": round(st.mean(x["y"] for x in u85), 3),
                        "p_ask_m1": round(st.mean(x["a"] - 0.01 for x in u85), 3),
                        "p_u85": round(st.mean(x["a"] - 0.04 for x in u85), 3),
                        "brier_ask_m1": round(st.mean((x["y"] - x["a"] + 0.01) ** 2 for x in u85), 4),
                        "brier_u85": round(st.mean((x["y"] - x["a"] + 0.04) ** 2 for x in u85), 4)}

# (c) ticket-leg realized minus marginal need (the leg as the last add on its own ticket)
rn = []
for t in tickets:
    if t["sealed_leg"] or not t["A"] or not t["complete"]:
        continue
    for x in t["legs"]:
        if x["y"] is None:
            continue
        need = M.need_curve(x["a"], t["A"] / x["a"], cur)
        rn.append((t["tk"], x["y"] - need, x["y"] - (x["a"] - 0.01), need - x["a"]))
if rn:
    byt = defaultdict(float)
    for tk, d, _, _ in rn:
        byt[tk] += d
    out["realized_minus_need"] = {"ticket_legs": len(rn), "tickets": len(byt),
                                  "mean_pp": round(100 * st.mean(d for _, d, _, _ in rn), 2),
                                  "mean_need_minus_ask_pp": round(100 * st.mean(n for _, _, _, n in rn), 2),
                                  "ticket_z": round(AN.zstat(list(byt.values())), 2)}

# (d) K-split replay on complete, unsealed, fully graded tickets
res = defaultdict(float)
for t in tickets:
    if t["sealed_leg"] or not t["complete"] or not t["A"] or not t["P"] or any(x["y"] is None for x in t["legs"]) or len(t["legs"]) < 4:
        continue
    legs = [M.LegQ(x["t"] + ":" + x["side"], x["a"] - 0.01, x["a"], x["g"]) for x in t["legs"]]
    ys = {x["t"] + ":" + x["side"]: x["y"] for x in t["legs"]}
    S = t["stake"]
    level = math.log(t["P"] / t["A"]) - cur.ln_r(t["A"])     # this ticket's own level offset (known at fill)
    res["tickets"] += 1
    res["stake"] += S
    res["placed_real"] += S / t["P"] if all(ys.values()) else 0.0
    res["placed_ev"] += S * math.prod(l.p_hat for l in legs) / t["P"]
    for K in (2, 3, 4):
        parts = M.partition(legs, K, "ticker")
        if any(len(p) < 2 for p in parts):
            parts = [legs]
        for p in parts:
            A = math.prod(l.ask for l in p)
            price = A * math.exp(cur.ln_r(A) + level * (cur.ln_r(A) / cur.ln_r(t["A"]) if cur.ln_r(t["A"]) > 0 else 0))
            res[f"K{K}_ev"] += (S / len(parts)) * math.prod(l.p_hat for l in p) / price
            if all(ys[l.ticker] for l in p):
                res[f"K{K}_real"] += (S / len(parts)) / price
out["split_dec26"] = {k: round(v, 3) for k, v in res.items()}
AN.dump("r9_dec26_forward.json", out)
print(json.dumps(out, indent=1))
