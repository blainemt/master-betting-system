#!/usr/bin/env python3
"""CLA-795 s2: market-universe test of the CLA-745 early-window failure mode on the NBA in-game Kalshi grid.

Input: grid795.jsonl (s1). Output: s2_results.json.
Universe: rungs whose side ask is in [0.85, 0.99) at a grid point; first observation per (ticker, side, window)
so each contract contributes at most once per window. Game = event. Dates are PT slate dates Dec 11-26.

Parts
  A. Period table (all dates): residual vs ask and vs mid by window, fine minute bin, lane class, ask band.
  B. Chronological walk-forward (expanding window by date, first test date = 4th date):
     probability arms ask, mid, ask - h_w, mid - h_w (h_w per window trained on earlier dates, clipped [0, 0.15]);
     veto arm: W* in {0,5,10,15,20,30,45,60} minimising training sum(y - ask) over legs with m < W.
"""
import json, os, collections, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cl795 import cell, paired_brier, reliability, ece, win, FINE

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOWS = [0, 5, 10, 15, 20, 30, 45, 60]


def load():
    R = []
    for l in open(os.path.join(HERE, "grid795.jsonl")):
        r = json.loads(l)
        if not (0.85 <= r["ask"] < 0.99):
            continue
        r["g"] = r["e"]
        r["win"] = win(r["m"])
        R.append(r)
    # first observation per (tk, side, window)
    R.sort(key=lambda r: r["ts"])
    seen, F = set(), []
    for r in R:
        k = (r["tk"], r["side"], r["win"])
        if k in seen:
            continue
        seen.add(k)
        F.append(r)
    return R, F


def band(a):
    return "0.85-0.90" if a < 0.90 else ("0.90-0.95" if a < 0.95 else "0.95-0.99")


def part_a(F, R):
    out = {}
    out["by_window"] = {w: {"vs_ask": cell([r for r in F if r["win"] == w]),
                            "vs_mid": cell([r for r in F if r["win"] == w], p="mid")}
                        for w in ("ip_0_20", "ip_20_60", "ip_60p")}
    out["by_window_allrows"] = {w: cell([r for r in R if r["win"] == w]) for w in ("ip_0_20", "ip_20_60", "ip_60p")}
    fine = {}
    # fine bins use first observation per (tk, side, fine bin)
    seen, FF = set(), []
    for r in R:
        b = next(f"{lo}-{hi if hi < 10**6 else '+'}" for lo, hi in FINE if lo <= r["m"] < hi)
        k = (r["tk"], r["side"], b)
        if k in seen:
            continue
        seen.add(k)
        FF.append(dict(r, fb=b))
    for lo, hi in FINE:
        b = f"{lo}-{hi if hi < 10**6 else '+'}"
        s = [r for r in FF if r["fb"] == b]
        fine[b] = {"vs_ask": cell(s), "vs_mid": cell(s, p="mid"), "mean_width": round(sum(r["w"] for r in s) / len(s), 4) if s else None}
    out["by_fine_bin"] = fine
    out["by_class_window"] = {c: {w: cell([r for r in F if r["cls"] == c and r["win"] == w])
                                  for w in ("ip_0_20", "ip_20_60", "ip_60p")}
                              for c in ("SPREAD_YES", "SPREAD_NO", "TOTAL_YES_FLOOR", "TOTAL_NO_OVER")}
    out["by_band_window"] = {b: {w: cell([r for r in F if band(r["ask"]) == b and r["win"] == w])
                                 for w in ("ip_0_20", "ip_20_60", "ip_60p")}
                             for b in ("0.85-0.90", "0.90-0.95", "0.95-0.99")}
    out["by_width_window"] = {wb: {w: cell([r for r in F if (r["w"] <= 0.02) == (wb == "w<=2c") and r["win"] == w])
                                   for w in ("ip_0_20", "ip_20_60", "ip_60p")} for wb in ("w<=2c", "w>2c")}
    out["by_date_0_20"] = {d: cell([r for r in F if r["d"] == d and r["win"] == "ip_0_20"])
                           for d in sorted({r["d"] for r in F})}
    # leave-one-game-out range on 0-20
    s = [r for r in F if r["win"] == "ip_0_20"]
    games = sorted({r["g"] for r in s})
    loo = [cell([r for r in s if r["g"] != g])["res_pp"] for g in games]
    neg = sum(1 for g in games if cell([r for r in s if r["g"] == g])["res_pp"] < 0)
    out["loo_0_20"] = {"min": min(loo), "max": max(loo), "games": len(games), "games_negative": neg}
    out["reliability"] = {w: {"ask": reliability([r for r in F if r["win"] == w]),
                              "mid": reliability([r for r in F if r["win"] == w], p="mid"),
                              "ece_ask": ece([r for r in F if r["win"] == w]),
                              "ece_mid": ece([r for r in F if r["win"] == w], p="mid")}
                          for w in ("ip_0_20", "ip_20_60", "ip_60p")}
    return out


def choose_W(train):
    best, bw = 0.0, 0
    for W in WINDOWS[1:]:
        s = sum(r["y"] - r["ask"] for r in train if r["m"] < W)
        if s < best:
            best, bw = s, W
    return bw


def part_b(F):
    dates = sorted({r["d"] for r in F})
    test_dates = dates[3:]
    fwd, chosen = [], {}
    for D in test_dates:
        tr = [r for r in F if r["d"] < D]
        te = [r for r in F if r["d"] == D]
        h = {}
        for w in ("ip_0_20", "ip_20_60", "ip_60p"):
            s = [r for r in tr if r["win"] == w]
            h[w] = (min(0.15, max(0.0, sum(r["ask"] - r["y"] for r in s) / len(s))) if len(s) >= 20 else 0.0,
                    min(0.15, max(0.0, sum(r["mid"] - r["y"] for r in s) / len(s))) if len(s) >= 20 else 0.0)
        W = choose_W(tr)
        chosen[D] = W
        for r in te:
            fwd.append(dict(r, p_hask=r["ask"] - h[r["win"]][0], p_hmid=r["mid"] - h[r["win"]][1],
                            vetoed=r["m"] < W, W=W))
    out = {"test_dates": test_dates, "chosen_W": chosen,
           "n_fwd": len(fwd), "games_fwd": len({r["g"] for r in fwd})}
    out["arms"] = {a: cell(fwd, p=a) for a in ("ask", "mid", "p_hask", "p_hmid")}
    out["paired_vs_ask"] = {a: paired_brier(fwd, "ask", a) for a in ("mid", "p_hask", "p_hmid")}
    out["paired_vs_mid"] = {a: paired_brier(fwd, "mid", a) for a in ("p_hmid",)}
    out["arms_by_window"] = {w: {a: cell([r for r in fwd if r["win"] == w], p=a) for a in ("ask", "mid", "p_hask", "p_hmid")}
                             for w in ("ip_0_20", "ip_20_60", "ip_60p")}
    out["veto_fwd"] = {"blocked": cell([r for r in fwd if r["vetoed"]]),
                       "kept": cell([r for r in fwd if not r["vetoed"]]),
                       "blocked_vs_mid": cell([r for r in fwd if r["vetoed"]], p="mid"),
                       "kept_vs_mid": cell([r for r in fwd if not r["vetoed"]], p="mid")}
    # fixed W = 20 (the CLA-745 rule) forward on the same test dates
    out["fixed20_fwd"] = {"blocked": cell([r for r in fwd if r["m"] < 20]), "kept": cell([r for r in fwd if r["m"] >= 20])}
    # 90c+ sub-band
    f90 = [r for r in fwd if r["ask"] >= 0.90]
    out["fwd_90plus"] = {w: {"ask": cell([r for r in f90 if r["win"] == w]), "mid": cell([r for r in f90 if r["win"] == w], p="mid")}
                         for w in ("ip_0_20", "ip_20_60", "ip_60p")}
    out["fwd_class_window"] = {c: {w: cell([r for r in fwd if r["cls"] == c and r["win"] == w])
                                   for w in ("ip_0_20", "ip_20_60", "ip_60p")}
                               for c in ("SPREAD_YES", "SPREAD_NO", "TOTAL_YES_FLOOR", "TOTAL_NO_OVER")}
    return out, fwd


def main():
    R, F = load()
    res = {"universe": {"rows_85_99": len(R), "first_obs": len(F), "games": len({r["g"] for r in F}),
                        "dates": sorted({r["d"] for r in F})}}
    res["A"] = part_a(F, R)
    res["B"], fwd = part_b(F)
    json.dump(res, open(os.path.join(HERE, "s2_results.json"), "w"), indent=1)
    print(json.dumps({"universe": res["universe"], "by_window": res["A"]["by_window"], "loo": res["A"]["loo_0_20"],
                      "B_arms": res["B"]["arms"], "B_paired": res["B"]["paired_vs_ask"], "W": res["B"]["chosen_W"],
                      "veto": res["B"]["veto_fwd"], "fixed20": res["B"]["fixed20_fwd"]}, indent=1))


if __name__ == "__main__":
    main()
