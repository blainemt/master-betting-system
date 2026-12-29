"""CLA-706 analysis passes (research only; read-only inputs; no database; no network).

Inputs (all saved extracts or append-only JSON ledgers, games dated Dec 26, 2026 or earlier):
  R/CLA-640_scripts/t640.jsonl              8,382 graded December ticket-legs (Dec 1-25)
  research/discovery/gb145_rfq_experiments/rfq_round{1,2}_results.json   Dec 26 RFQ base / base+1 quotes
  data/real_bets/*.json  (only files whose rfq_attempts hold full maker quote lists, slate <= Dec 26)
  data/real_kalshi_combos.jsonl  (combo_fill / accept_fill rows with skipped_quotes or quotes, slate <= Dec 26)

Writes result JSON files beside this script. Run:  python3 cla706_analysis.py
"""
from __future__ import annotations

import glob
import json
import math
import os
import statistics as st
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "/workspace/master-betting"
R = f"{REPO}/research/claude_architect/reports"
sys.path.insert(0, HERE)
import cla706_marginal_add as M  # noqa: E402

SEAL = "2026-12-27"
DAILY: dict = defaultdict(float)
CORE = ("KXNBA", "KXNFL", "KXNHL", "KXNCAAMB", "KXNCAAF", "KXMLB", "KXNCAAB")


def dump(name, obj):
    with open(os.path.join(HERE, name), "w") as f:
        json.dump(obj, f, indent=1, default=float)


def zstat(xs):
    xs = [x for x in xs if x is not None]
    if len(xs) < 2:
        return None
    s = math.sqrt(sum(x * x for x in xs))
    return sum(xs) / s if s > 0 else None


# ---------------------------------------------------------------- tickets
def load_tickets():
    legs = defaultdict(list)
    for line in open(f"{R}/CLA-640_scripts/t640.jsonl"):
        r = json.loads(line)
        if r["d"] >= SEAL:
            continue
        legs[r["tk"]].append(r)
    T = []
    for tk, L in legs.items():
        r0 = L[0]
        games = defaultdict(int)
        for x in L:
            games[x.get("g")] += 1
        sg = sum(1 for x in L if games[x.get("g")] >= 2) / len(L)
        T.append({
            "tk": tk, "d": r0["d"], "n": len(L), "n_decl": r0["n"], "A": r0["A"], "P": r0["P"],
            "stake": r0["stake"], "lnpost": math.log(1 / r0["A"]), "lnr": math.log(r0["P"] / r0["A"]),
            "sg": sg, "prot": sum(1 for x in L if x["cls"] == "PROT_YES") / len(L),
            "no": sum(1 for x in L if x["k"].endswith(":no")) / len(L),
            "cbb": sum(1 for x in L if x["sp"] == "cbb") / len(L),
            "legs": [{"k": x["k"], "a": x["a"], "y": x["y"], "g": x.get("g"), "cls": x["cls"], "sp": x["sp"]} for x in L],
        })
    T.sort(key=lambda t: (t["d"], t["tk"]))
    return T


# ---------------------------------------------------------------- T1 walk-forward curve
def t1_curve_wf(T):
    days = sorted({t["d"] for t in T})
    rows = []
    for D in days:
        train = [t for t in T if t["d"] < D]
        test = [t for t in T if t["d"] == D]
        if len(train) < 30:
            continue
        cur = M.PriceCurve.fit([(t["A"], t["P"]) for t in train])
        for t in test:
            pred = {
                "wf": cur.ln_r(t["A"]),
                "fixed670": M.PriceCurve.cla670().ln_r(t["A"]),
                "flatf": math.log((t["A"] + 0.0016) / t["A"]),
                "none": 0.0,
            }
            rows.append({"tk": t["tk"], "d": D, "lnpost": t["lnpost"], "lnr": t["lnr"], **{f"p_{k}": v for k, v in pred.items()}})
    bands = [(0, math.log(10)), (math.log(10), math.log(30)), (math.log(30), math.log(100)),
             (math.log(100), math.log(300)), (math.log(300), 99)]
    names = ["<10x", "10-30x", "30-100x", "100-300x", ">=300x"]
    out = {"n_test": len(rows), "first_test_day": rows[0]["d"] if rows else None, "arms": {}}
    for arm in ("wf", "fixed670", "flatf", "none"):
        res = {}
        for nm, (lo, hi) in zip(names + ["all"], bands + [(0, 99)]):
            sub = [r for r in rows if lo <= r["lnpost"] < hi]
            if not sub:
                continue
            ae = [abs(math.exp(r[f"p_{arm}"] - r["lnr"]) - 1) for r in sub]
            res[nm] = {"n": len(sub), "median_abs_pct_err": round(100 * st.median(ae), 1),
                       "median_signed_lnerr": round(st.median(r[f"p_{arm}"] - r["lnr"] for r in sub), 3),
                       "mean_signed_lnerr": round(st.mean(r[f"p_{arm}"] - r["lnr"] for r in sub), 3)}
        out["arms"][arm] = res
    # day-clustered paired comparison wf vs flatf
    byd = defaultdict(list)
    for r in rows:
        byd[r["d"]].append(abs(r["p_flatf"] - r["lnr"]) - abs(r["p_wf"] - r["lnr"]))
    out["wf_beats_flatf_day_z"] = zstat([sum(v) for v in byd.values()])
    byd2 = defaultdict(list)
    for r in rows:
        byd2[r["d"]].append(abs(r["p_fixed670"] - r["lnr"]) - abs(r["p_wf"] - r["lnr"]))
    out["wf_vs_fixed670_day_z"] = zstat([sum(v) for v in byd2.values()])
    out["final_curve_knots"] = M.PriceCurve.fit([(t["A"], t["P"]) for t in T]).knots
    dump("r1_curve_wf.json", out)
    return out


# ---------------------------------------------------------------- T2 H670-1 regression
def ols(X, y):
    k = len(X[0])
    XtX = [[sum(r[i] * r[j] for r in X) + (1e-3 if (i == j and i > 0) else 0.0) for j in range(k)] for i in range(k)]
    Xty = [sum(r[i] * yy for r, yy in zip(X, y)) for i in range(k)]
    # Gauss-Jordan
    A = [row[:] + [b] for row, b in zip(XtX, Xty)]
    for c in range(k):
        p = max(range(c, k), key=lambda i: abs(A[i][c]))
        A[c], A[p] = A[p], A[c]
        if abs(A[c][c]) < 1e-12:
            return None
        for i in range(k):
            if i != c:
                f = A[i][c] / A[c][c]
                A[i] = [a - f * b for a, b in zip(A[i], A[c])]
    return [A[i][k] / A[i][i] for i in range(k)]


def feats(t, spec):
    x = [1.0, t["lnpost"]]
    if "sg" in spec:
        x.append(t["sg"] * t["lnpost"])
    if "n" in spec:
        x.append(math.log(t["n"]))
    if "prot" in spec:
        x.append(t["prot"] * t["lnpost"])
    if "no" in spec:
        x.append(t["no"] * t["lnpost"])
    return x


def t2_regression(T):
    specs = {"post": (), "post+sg": ("sg",), "post+sg+n": ("sg", "n"), "full": ("sg", "n", "prot", "no")}
    out = {"full_sample": {}, "wf": {}}
    for nm, sp in specs.items():
        b = ols([feats(t, sp) for t in T], [t["lnr"] for t in T])
        out["full_sample"][nm] = [round(v, 4) for v in b] if b else None
    # walk-forward by week: test weeks Dec 8-14, 15-21, 22-25
    weeks = [("2026-12-08", "2026-12-15"), ("2026-12-15", "2026-12-22"), ("2026-12-22", "2026-12-26")]
    for nm, sp in specs.items():
        errs, by_day = [], defaultdict(float)
        for lo, hi in weeks:
            tr = [t for t in T if t["d"] < lo]
            te = [t for t in T if lo <= t["d"] < hi]
            b = ols([feats(t, sp) for t in tr], [t["lnr"] for t in tr])
            if b is None:
                continue
            for t in te:
                e = sum(bi * xi for bi, xi in zip(b, feats(t, sp))) - t["lnr"]
                errs.append(abs(e))
                by_day[t["d"]] += abs(e)
        out["wf"][nm] = {"n": len(errs), "mae_ln": round(st.mean(errs), 4), "by_day": by_day}
    base = out["wf"]["post"]["by_day"]
    for nm in specs:
        d = out["wf"][nm].pop("by_day")
        out["wf"][nm]["gain_vs_post_day_z"] = zstat([base[k] - d[k] for k in base]) if nm != "post" else None
    dump("r2_regression.json", out)
    return out


# ---------------------------------------------------------------- T3 GB-145 base vs base+1
def leg_ask(l):
    return float(l["yes_ask"]) if l.get("side", "yes") == "yes" else float(l["no_ask"])


def quotes_yes(r):
    return sorted((1 - float(q["no_bid_dollars"]), q["creator_id"][:8]) for q in r.get("quotes") or [] if float(q["no_bid_dollars"]) > 0.0015)


def t3_rfq_pairs():
    D = []
    for f in ("rfq_round1_results.json", "rfq_round2_results.json"):
        D += json.load(open(f"{REPO}/research/discovery/gb145_rfq_experiments/{f}"))
    for r in D:
        r["t"] = int(r["ts_pt"][11:13]) * 3600 + int(r["ts_pt"][14:16]) * 60 + int(r["ts_pt"][17:19])
        r["q"] = quotes_yes(r)
        r["A"] = math.prod(leg_ask(l) for l in r["legs"])
    bases = [r for r in D if r["name"].startswith("BASE") and len(r["legs"]) == 4 and r["q"]]
    base_best = [b["q"][0][0] for b in bases]
    base_pa = [b["q"][0][0] / b["A"] for b in bases]
    out = {"n_base_quotes": len(bases), "base_best": base_best,
           "base_best_sd": round(st.pstdev(base_best), 4), "base_PA_mean": round(st.mean(base_pa), 4),
           "base_best_maker_share": sum(1 for b in bases if b["q"][0][1] == "3bfc7aa4") / len(bases),
           "pairs": []}
    curve = M.PriceCurve.cla670()
    for r in D:
        if r["name"].startswith("BASE") and len(r["legs"]) == 4:
            continue
        added = r["legs"][4:]
        tick = [l["ticker"] for l in added]
        core = all(x.startswith(CORE) for x in tick)
        if not r["q"]:
            continue
        # nearest-in-time base quotes before and after: average
        bb = sorted(bases, key=lambda b: abs(b["t"] - r["t"]))[:2]
        Pb = st.mean(b["q"][0][0] for b in bb)
        Ab = st.mean(b["A"] for b in bb)
        a = math.prod(leg_ask(l) for l in added)
        A_base_now = math.prod(leg_ask(l) for l in r["legs"][:4])
        m = r["q"][0][0] / Pb
        # same maker ratio (3bfc7aa4) if quoted on both
        mk_with = [p for p, c in r["q"] if c == "3bfc7aa4"]
        mk_base = [p for b in bb for p, c in b["q"] if c == "3bfc7aa4"]
        m_mk = (mk_with[0] / st.mean(mk_base)) if mk_with and mk_base else None
        base_events = {l["ticker"].split("-")[1][7:] for l in r["legs"][:4]}
        same_game = any(x.split("-")[1][7:] in base_events for x in tick)
        out["pairs"].append({
            "name": r["name"], "core6": core, "same_game": same_game, "n_added": len(added),
            "a_added": round(a, 4), "A_base_now": round(A_base_now, 4), "m_best": round(m, 4),
            "m_same_maker": round(m_mk, 4) if m_mk else None,
            "need_curve": round(a * math.exp(curve.ln_r(A_base_now * a) - curve.ln_r(A_base_now)), 4),
            "need_flatf": round(a * (A_base_now * a + 0.0016) / (A_base_now * a) / ((A_base_now + 0.0016) / A_base_now), 4),
            "n_quotes": len(r["q"]), "best_maker": r["q"][0][1],
            "second_over_best": round(r["q"][1][0] / r["q"][0][0], 4) if len(r["q"]) > 1 else None,
        })
    P = [p for p in out["pairs"] if p["core6"]]
    def summ(sub, key):
        if not sub:
            return None
        ex = [p[key] - p["a_added"] for p in sub if p[key] is not None]
        return {"n": len(ex), "mean_m_minus_ask": round(st.mean(ex), 4), "sd": round(st.pstdev(ex), 4) if len(ex) > 1 else None,
                "se": round(st.pstdev(ex) / math.sqrt(len(ex)), 4) if len(ex) > 1 else None}
    single = [p for p in P if p["n_added"] == 1]
    out["summary"] = {
        "core6_single_best": summ(single, "m_best"),
        "core6_single_same_maker": summ(single, "m_same_maker"),
        "same_game_best": summ([p for p in single if p["same_game"]], "m_best"),
        "cross_game_best": summ([p for p in single if not p["same_game"]], "m_best"),
        "same_game_same_maker": summ([p for p in single if p["same_game"]], "m_same_maker"),
        "cross_game_same_maker": summ([p for p in single if not p["same_game"]], "m_same_maker"),
        "mean_need_curve_minus_ask": round(st.mean(p["need_curve"] - p["a_added"] for p in single), 4),
        "excluded_non_core": [p["name"] for p in out["pairs"] if not p["core6"]],
    }
    dump("r3_rfq_pairs.json", out)
    return out


# ---------------------------------------------------------------- T4 best-quote dispersion on real tickets
def t4_best_quote(T):
    rows = []
    for f in sorted(glob.glob(f"{REPO}/data/real_bets/*.json")):
        s = open(f).read()
        if '"rfq_attempts"' not in s:
            continue
        d = json.loads(s)
        if str(d.get("slate_date", "9999")) >= SEAL:
            continue
        for at in d.get("rfq_attempts") or []:
            q = sorted(float(x["yes_price"]) for x in at.get("quotes") or [] if x.get("yes_price") and float(x["yes_price"]) > 0)
            if not q:
                continue
            rows.append({"src": os.path.basename(f), "posted": float(d.get("posted_mult") or 0), "q": q,
                         "chosen": 1 - float(d["chosen_quote"]["no_bid_dollars"]) if isinstance(d.get("chosen_quote"), dict) and d["chosen_quote"].get("no_bid_dollars") else None})
    for line in open(f"{REPO}/data/real_kalshi_combos.jsonl"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("event") not in ("combo_fill", "accept_fill"):
            continue
        if str(r.get("slate_date", "9999")) >= SEAL:
            continue
        ql = r.get("skipped_quotes") or (r.get("quotes") if isinstance(r.get("quotes"), list) else None)
        if not ql:
            continue
        q = [1 - float(x["no_bid_dollars"]) for x in ql if isinstance(x, dict) and x.get("no_bid_dollars")]
        cq = r.get("chosen_quote")
        if isinstance(cq, dict) and cq.get("no_bid_dollars"):
            q.append(1 - float(cq["no_bid_dollars"]))
        q = sorted(set(x for x in q if 0 < x < 0.999))
        if q:
            rows.append({"src": "ledger:" + str(r.get("tag")), "posted": float(r.get("posted_mult") or 0), "q": q, "chosen": None})
    out = {"n_rfqs": len(rows), "rows": []}
    for r in rows:
        q = r["q"]
        A = 1 / r["posted"] if r["posted"] else None
        rr = {"src": r["src"], "posted": round(r["posted"], 1), "n_quotes": len(q), "best": q[0],
              "best_over_A": round(q[0] / A, 3) if A else None,
              "second_over_best": round(q[1] / q[0], 4) if len(q) > 1 else None,
              "median_over_best": round(st.median(q) / q[0], 4) if len(q) > 2 else None}
        out["rows"].append(rr)
    g = [r["second_over_best"] for r in out["rows"] if r["second_over_best"]]
    out["second_over_best_median"] = round(st.median(g), 4) if g else None
    out["second_over_best_by_band"] = {}
    for nm, lo, hi in (("<30x", 0, 30), ("30-300x", 30, 300), (">=300x", 300, 1e9)):
        sub = [r["second_over_best"] for r in out["rows"] if r["second_over_best"] and lo <= r["posted"] < hi]
        if sub:
            out["second_over_best_by_band"][nm] = {"n": len(sub), "median": round(st.median(sub), 4), "max": max(sub)}
    dump("r4_best_quote.json", out)
    return out


# ---------------------------------------------------------------- T5 K-way partitions with WF curve
def t5_partition(T):
    days = sorted({t["d"] for t in T})
    res = defaultdict(lambda: defaultdict(float))
    for D in days:
        train = [t for t in T if t["d"] < D]
        test = [t for t in T if t["d"] == D and t["n"] >= 4 and t["n"] == t["n_decl"]]
        if len(train) < 30 or not test:
            continue
        cur = M.PriceCurve.fit([(t["A"], t["P"]) for t in train])
        half = "train_era" if D <= "2026-12-14" else "test_era"
        for t in test:
            legs = [M.LegQ(ticker=x["k"], p_hat=x["a"] - 0.01, ask=x["a"], game=x["g"] or x["k"]) for x in t["legs"]]
            ys = {x["k"]: x["y"] for x in t["legs"]}
            S = t["stake"]
            # as placed (actual paid price)
            q_one = math.prod(l.p_hat for l in legs)
            win_one = all(ys[l.ticker] == 1 for l in legs)
            for era in (half, "all"):
                res[era]["tickets"] += 1
                res[era]["stake"] += S
                res[era]["ev_placed"] += S * q_one / t["P"]
                res[era]["real_placed"] += S / t["P"] if win_one else 0.0
                res[era]["pwin_placed"] += q_one
            for K in (1, 2, 3, 4):
                for mode in ("ticker", "game"):
                    if K == 1 and mode == "game":
                        continue
                    parts = M.partition(legs, K, mode=mode)
                    split_ok = not any(len(p) < 2 for p in parts)
                    if not split_ok:          # fall back to one ticket so every arm covers the same tickets
                        parts = [legs]
                    Kx = len(parts)
                    ev = real = 0.0
                    p_none = 1.0
                    for p in parts:
                        A = math.prod(l.ask for l in p)
                        price = A * cur.r(A)
                        q = math.prod(l.p_hat for l in p)
                        ev += (S / Kx) * q / price
                        p_none *= (1 - q)
                        if all(ys[l.ticker] == 1 for l in p):
                            real += (S / Kx) / price
                    key = f"K{K}_{mode}"
                    DAILY[(D, key)] += real - 0.0
                    DAILY[(D, key + "_ev")] += ev
                    for era in (half, "all"):
                        res[era][f"{key}_ev"] += ev
                        res[era][f"{key}_real"] += real
                        res[era][f"{key}_p_any"] += 1 - p_none
                        res[era][f"{key}_n"] += 1
                        res[era][f"{key}_split"] += 1 if split_ok else 0
    out = {}
    for era, d in res.items():
        o = {"tickets": int(d["tickets"]), "stake": round(d["stake"], 2),
             "placed": {"ev_per_$": round(d["ev_placed"] / d["stake"], 3), "real_$": round(d["real_placed"], 2),
                        "mean_p_win": round(d["pwin_placed"] / d["tickets"], 4)}}
        for K in (1, 2, 3, 4):
            for mode in ("ticker", "game"):
                key = f"K{K}_{mode}"
                if d[f"{key}_n"]:
                    o[key] = {"n": int(d[f"{key}_n"]), "n_split": int(d[f"{key}_split"]),
                              "ev_per_$": round(d[f"{key}_ev"] / d["stake"], 3),
                              "real_$": round(d[f"{key}_real"], 2), "mean_p_any_win": round(d[f"{key}_p_any"] / d[f"{key}_n"], 4)}
        out[era] = o
    days_used = sorted({d for d, _ in DAILY})
    zt = {}
    for key in ("K2_ticker", "K2_game", "K3_ticker", "K3_game", "K4_ticker", "K4_game"):
        diff = [DAILY[(d, key)] - DAILY[(d, "K1_ticker")] for d in days_used]
        zt[key + "_real_minus_K1"] = {"days": len(diff), "days_positive": sum(1 for x in diff if x > 0),
                                      "day_z": round(zstat(diff), 2) if zstat(diff) is not None else None}
        dev = [DAILY[(d, key + "_ev")] - DAILY[(d, "K1_ticker_ev")] for d in days_used]
        zt[key + "_ev_minus_K1_days_positive"] = sum(1 for x in dev if x > 0)
    out["day_clustered"] = zt
    dump("r5_partition_wf.json", out)
    return out


# ---------------------------------------------------------------- T6 Dec 26 out-of-time curve check (prices only)
def t6_dec26_oot(T):
    cur = M.PriceCurve.fit([(t["A"], t["P"]) for t in T])
    rg = ols([feats(t, ("sg",)) for t in T], [t["lnr"] for t in T])
    rows = []
    for f in sorted(glob.glob(f"{REPO}/data/real_bets/2026-12-26_*.json")):
        d = json.load(open(f))
        legs = d.get("legs") or []
        if not legs or not d.get("rfq_attempts"):
            continue
        asks = []
        for l in legs:
            a = l.get("side_ask") or l.get("ask")
            asks.append(float(a))
        A = math.prod(asks)
        g = defaultdict(int)
        for l in legs:
            g[l.get("game") or l.get("game_key")] += 1
        sg = sum(1 for l in legs if g[l.get("game") or l.get("game_key")] >= 2) / len(legs)
        q = sorted(float(x["yes_price"]) for at in d["rfq_attempts"] for x in at.get("quotes") or [] if x.get("yes_price") and float(x["yes_price"]) > 0)
        if not q:
            continue
        allin = None
        try:
            allin = float(d["all_in"]) / float(d["order"]["fill_count_fp"]) if d.get("order") and float(d["order"].get("fill_count_fp") or 0) > 0 else None
        except Exception:
            allin = None
        P = allin if allin else q[0] * (1 + 0.07 * (1 - q[0]))
        tt = {"lnpost": math.log(1 / A), "sg": sg}
        rows.append({"src": os.path.basename(f), "n_legs": len(legs), "posted": round(1 / A, 1), "sg": round(sg, 3),
                     "n_quotes": len(q), "P_over_A": round(P / A, 3), "P_src": "fill" if allin else "best_quote+fee",
                     "curve_r": round(cur.r(A), 3),
                     "reg_r": round(math.exp(sum(b * x for b, x in zip(rg, feats(tt, ("sg",))))), 3)})
    out = {"n": len(rows), "rows": rows}
    if rows:
        out["median_lnerr_curve"] = round(st.median(math.log(r["curve_r"] / r["P_over_A"]) for r in rows), 3)
        out["median_lnerr_reg"] = round(st.median(math.log(r["reg_r"] / r["P_over_A"]) for r in rows), 3)
        out["share_actual_below_curve"] = sum(1 for r in rows if r["P_over_A"] < r["curve_r"]) / len(rows)
    # makers vs price on every RFQ with a quote list (T4 rows + Dec 26): ln(best/A) ~ ln posted + ln n_quotes
    r4 = json.load(open(os.path.join(HERE, "r4_best_quote.json")))["rows"]
    X = [[1.0, math.log(r["posted"]), math.log(r["n_quotes"])] for r in r4 if r["best_over_A"] and r["posted"] > 1]
    y = [math.log(r["best_over_A"]) for r in r4 if r["best_over_A"] and r["posted"] > 1]
    out["makers_regression"] = {"n": len(y), "coef_const_lnpost_lnnq": [round(v, 3) for v in ols(X, y)]}
    dump("r6_dec26_oot.json", out)
    return out


if __name__ == "__main__":
    T = load_tickets()
    print("tickets", len(T), "legs", sum(t["n"] for t in T), "n mismatch", sum(1 for t in T if t["n"] != t["n_decl"]))
    print(json.dumps(t1_curve_wf(T), default=float)[:2500])
    print(json.dumps(t2_regression(T), default=float))
    r3 = t3_rfq_pairs()
    print(json.dumps({k: v for k, v in r3.items() if k != "pairs"}, default=float))
    r4 = t4_best_quote(T)
    print(json.dumps({k: v for k, v in r4.items() if k != "rows"}, default=float))
    print(json.dumps(t5_partition(T), default=float))
    r6 = t6_dec26_oot(T)
    print(json.dumps(r6, default=float))
