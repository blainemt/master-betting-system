#!/usr/bin/env python3
"""CLA-795 s4: strict walk-forward of the CLA-745 in-play rules on placed legs, plus a game-matched market control.

Inputs (read-only, derived JSONL, no database):
  CLA-704_scripts/u704.jsonl  (Dec 1-26 placed non-NCAAB legs, one per source+ticker:side, true lead, result)
  CLA-671_scripts/panel671.jsonl (ticket-level copies)
  CLA-795_scripts/grid795.jsonl (s1, NBA in-game market grid)
Output: s4_results.json
"""
import json, os, sys, collections, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cl795 import cell, paired_brier, win

R0 = "/workspace/master-betting/research/claude_architect/reports"
WINDOWS = [0, 5, 10, 15, 20, 30, 45, 60]


def lane(r):
    ser, s = r["ser"], r["s"]
    if "TOTAL" in ser:
        return "TAIL_TOTAL_NO" if s == "no" else "TOTAL_YES"
    if "SPREAD" in ser or "GAME" in ser or ser in ("KXNBA1H",):
        return "GAME_LINE"
    if r["prot"] and s == "yes":
        return "PROT_YES"
    if s == "no":
        return "PLAYER_NO_CEILING"
    return "STD_YES_PROP"


def twin(r):
    if r["lead"] >= 0:
        return "pre_0_10" if r["lead"] < 10 else "pre_10p"
    return win(-r["lead"])


def load_u():
    U = []
    for l in open(f"{R0}/CLA-704_scripts/u704.jsonl"):
        r = json.loads(l)
        if r["a"] is None or r["hit"] is None or r["sp"] == "cbb":
            continue
        r["y"], r["ask"] = r["hit"], r["a"]
        r["mip"] = -r["lead"]
        r["w"] = twin(r)
        r["lane"] = lane(r)
        U.append(r)
    return U


def choose_W(train):
    best, bw = 0.0, 0
    for W in WINDOWS[1:]:
        s = sum(r["y"] - r["ask"] for r in train if 0 < r["mip"] <= W)
        if s < best:
            best, bw = s, W
    return bw


def p1_walkforward(U):
    ip = [r for r in U if r["lead"] < 0]
    days = sorted({r["d"] for r in ip})
    out, fwd = {"days": days, "chosen_W": {}}, []
    for D in days[1:]:
        tr = [r for r in ip if r["d"] < D]
        if len(tr) < 20:
            continue
        W = choose_W(tr)
        out["chosen_W"][D] = W
        for r in ip:
            if r["d"] == D:
                fwd.append(dict(r, W=W, blocked=0 < r["mip"] <= W))
    out["n_fwd"], out["games_fwd"] = len(fwd), len({r["g"] for r in fwd})
    out["learned_blocked"] = cell([r for r in fwd if r["blocked"]])
    out["learned_kept"] = cell([r for r in fwd if not r["blocked"]])
    out["fixed20_blocked"] = cell([r for r in fwd if r["mip"] <= 20])
    out["fixed20_kept"] = cell([r for r in fwd if r["mip"] > 20])
    out["all_inplay_fwd"] = cell(fwd)
    out["by_window_fwd"] = {w: cell([r for r in fwd if r["w"] == w]) for w in ("ip_0_20", "ip_20_60", "ip_60p")}
    out["by_day_window_fwd"] = {D: {w: cell([r for r in fwd if r["d"] == D and r["w"] == w]) for w in ("ip_0_20", "ip_20_60", "ip_60p")}
                                for D in sorted({r["d"] for r in fwd})}
    return out, fwd


def market_game_window():
    """Market residual (first observation per tk/side/window, 85-99c) per (game code, window)."""
    seen, G = set(), collections.defaultdict(lambda: [0, 0.0, 0.0])
    rows = [json.loads(l) for l in open(os.path.join(HERE, "grid795.jsonl"))]
    rows.sort(key=lambda r: r["ts"])
    for r in rows:
        if not (0.85 <= r["ask"] < 0.99):
            continue
        w = win(r["m"])
        k = (r["tk"], r["side"], w)
        if k in seen:
            continue
        seen.add(k)
        gc = r["tk"].split("-")[1]
        G[(gc, w)][0] += 1
        G[(gc, w)][1] += r["y"] - r["ask"]
        G[(gc, w)][2] += r["y"] - r["mid"]
    return {k: {"n": v[0], "res": v[1] / v[0], "res_mid": v[2] / v[0]} for k, v in G.items()}


def p2_game_matched(U, MG):
    ip = [r for r in U if r["lead"] < 0 and r["sp"] == "nba"]
    out = {}
    for w in ("ip_0_20", "ip_20_60", "ip_60p"):
        s = [r for r in ip if r["w"] == w and (r["g"], w) in MG]
        if not s:
            out[w] = {"n": 0}
            continue
        adj = [dict(r, y_adj=r["y"] - MG[(r["g"], w)]["res"]) for r in s]
        out[w] = {"placed_raw": cell(s),
                  "placed_minus_market_game_shock": cell(adj, y="y_adj"),
                  "market_same_games": round(100 * sum(MG[(r["g"], w)]["res"] for r in s) / len(s), 2),
                  "games": len({r["g"] for r in s}),
                  "unmatched_nba_legs": len([r for r in ip if r["w"] == w]) - len(s)}
        # game-level pairs for correlation
        gg = collections.defaultdict(list)
        for r in s:
            gg[r["g"]].append(r["y"] - r["ask"])
        xs = [MG[(g, w)]["res"] for g in gg]
        ys = [sum(v) / len(v) for v in gg.values()]
        if len(xs) > 2:
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
            sxx = sum((a - mx) ** 2 for a in xs)
            syy = sum((b - my) ** 2 for b in ys)
            out[w]["game_corr"] = round(sxy / math.sqrt(sxx * syy), 3) if sxx > 0 and syy > 0 else None
            out[w]["game_pairs"] = [{"g": g, "n": len(gg[g]), "placed": round(100 * y, 1), "market": round(100 * x, 1)}
                                    for g, x, y in zip(gg.keys(), xs, ys)]
    return out


def p3_lanes(U, fwd_days):
    out = {}
    for scope, S in (("all_dec1_26", U), ("fwd_days", [r for r in U if r["d"] in fwd_days])):
        o = {}
        for ln in ("PROT_YES", "STD_YES_PROP", "PLAYER_NO_CEILING", "TAIL_TOTAL_NO", "TOTAL_YES", "GAME_LINE", "ASK90PLUS"):
            if ln == "ASK90PLUS":
                L = [r for r in S if r["ask"] >= 0.90]
            else:
                L = [r for r in S if r["lane"] == ln]
            o[ln] = {w: cell([r for r in L if r["w"] == w]) for w in ("pre_10p", "pre_0_10", "ip_0_20", "ip_20_60", "ip_60p")}
        out[scope] = o
    return out


def p4_move(U):
    ip = [r for r in U if r["lead"] < 0 and r["pm_pre"] is not None]
    out = {}
    for w in ("ip_0_20", "ip_20_60", "ip_60p"):
        s = [r for r in ip if r["w"] == w]
        o = {}
        for name, f in (("ask<=pre_mid", lambda r: r["ask"] - r["pm_pre"] <= 0.0),
                        ("ask_up_0_5c", lambda r: 0.0 < r["ask"] - r["pm_pre"] <= 0.05),
                        ("ask_up_gt5c", lambda r: r["ask"] - r["pm_pre"] > 0.05)):
            o[name] = cell([r for r in s if f(r)])
        o["vs_pre_mid"] = cell([dict(r, pmp=r["pm_pre"]) for r in s], p="pmp")
        out[w] = o
    return out


def p5_ticket_factor(fwd_days):
    """Out-of-sample win-probability factor: residuals per window trained on days before the ticket's day."""
    P = [json.loads(l) for l in open(f"{R0}/CLA-671_scripts/panel671.jsonl")]
    U = load_u()
    ip = [r for r in U if r["lead"] < 0]
    T = collections.defaultdict(list)
    for r in P:
        if r.get("sp") == "cbb":
            continue
        T[(r["d"], r["tk"])].append(r)
    res = []
    for (d, tk), legs in T.items():
        if d not in fwd_days:
            continue
        tr = [r for r in ip if r["d"] < d]
        rr = {}
        for w in ("ip_0_20", "ip_20_60", "ip_60p"):
            s = [r for r in tr if r["w"] == w]
            rr[w] = sum(r["y"] - r["ask"] for r in s) / len(s) if len(s) >= 20 else 0.0
        f, f20, n_ip = 1.0, 1.0, 0
        for r in legs:
            if r.get("lead") is None or r["lead"] >= 0 or r.get("a") in (None, 0):
                continue
            w = win(-r["lead"])
            n_ip += 1
            f *= max(0.0, (r["a"] + rr[w]) / r["a"])
            if w == "ip_0_20":
                f20 *= max(0.0, (r["a"] + rr[w]) / r["a"])
        if n_ip:
            res.append({"d": d, "tk": tk, "n_ip": n_ip, "f": f, "f20": f20})
    if not res:
        return {"tickets": 0}
    return {"tickets": len(res), "mean_factor_oos": round(sum(x["f"] for x in res) / len(res), 3),
            "mean_factor_0_20_oos": round(sum(x["f20"] for x in res) / len(res), 3),
            "median_factor_oos": round(sorted(x["f"] for x in res)[len(res) // 2], 3)}


def main():
    U = load_u()
    res = {"n_legs": len(U), "n_inplay": sum(1 for r in U if r["lead"] < 0)}
    res["P1"], fwd = p1_walkforward(U)
    fwd_days = set(res["P1"]["chosen_W"].keys())
    MG = market_game_window()
    res["P2"] = p2_game_matched(U, MG)
    res["P3"] = p3_lanes(U, fwd_days)
    res["P4"] = p4_move(U)
    res["P5"] = p5_ticket_factor(fwd_days)
    # paired Brier: blanket in-play haircut arms are CLA-745's; here only the veto (selection) is tested.
    json.dump(res, open(os.path.join(HERE, "s4_results.json"), "w"), indent=1)
    print(json.dumps({k: res[k] for k in ("n_legs", "n_inplay")}, indent=1))
    P1 = res["P1"]
    print("W", P1["chosen_W"])
    for k in ("all_inplay_fwd", "learned_blocked", "learned_kept", "fixed20_blocked", "fixed20_kept"):
        print(k, P1[k])
    for w, v in P1["by_window_fwd"].items():
        print("fwd", w, v)
    for w, v in res["P2"].items():
        print("P2", w, {k: v[k] for k in v if k != "game_pairs"})
    print("P5", res["P5"])


if __name__ == "__main__":
    main()
