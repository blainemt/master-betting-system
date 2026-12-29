#!/usr/bin/env python3
"""CLA-251 walk-forward check of the bench-minutes-stability shadow flags.

Reads only JSON / JSONL extracts (no database). Writes backtest_results.json,
forward_ledger_2026-12-26.jsonl and postmortem_placed_misses_dec01_dec25.jsonl
beside this file. Features come from bench_minutes_stability.BoxIndex, so every
number below is computed by the prototype itself, not copied from CLA-161.

Run:  python3 -B backtest_cla251.py
"""
import json
import math
import os
from collections import defaultdict

import bench_minutes_stability as B

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(R, "..", "..", ".."))
G147 = os.path.join(R, "CLA-147_scripts", "g147.jsonl")
LEGS161 = os.path.join(R, "CLA-161_scripts", "nba_legs161.jsonl")
FWD26 = os.path.join(R, "CLA-236_scripts", "fwd26_legs.jsonl")
PLACED = os.path.join(REPO, "research", "loss_autopsy", "legs_all.jsonl")
SHRINK = 50.0


def pct(v, q):
    s = sorted(v)
    return s[min(len(s) - 1, int(q * len(s)))] if s else None


def cs(rows, f):
    """Mean of f and its standard error clustered on slate date."""
    n = len(rows)
    if n == 0:
        return None, None, 0
    m = sum(f(r) for r in rows) / n
    tot, cnt = defaultdict(float), defaultdict(int)
    for r in rows:
        tot[r["sd"]] += f(r)
        cnt[r["sd"]] += 1
    d = [tot[k] - cnt[k] * m for k in tot]
    c = len(d)
    se = math.sqrt(sum(x * x for x in d) * c / (c - 1)) / n if c > 1 else None
    return m, se, c


def summ(rows, price="ask"):
    if not rows:
        return {"n": 0}
    n = len(rows)
    m, se, c = cs(rows, lambda r: r["y"] - r[price])
    return {"n": n, "dates": c, "hits": sum(r["y"] for r in rows),
            "hit_pct": round(100 * sum(r["y"] for r in rows) / n, 1),
            "price_pct": round(100 * sum(r[price] for r in rows) / n, 1),
            "diff_pts": round(100 * m, 1), "se_pts": None if se is None else round(100 * se, 1),
            "z": None if not se else round(m / se, 2),
            "brier": round(sum((r["y"] - r[price]) ** 2 for r in rows) / n, 5)}


def clip(p):
    return min(0.995, max(0.01, p))


def wf_arm(fam, keyfit, q="mid"):
    """Walk-forward shift arm. keyfit(train) returns a cell function. First 4 dates train only."""
    dates = sorted({r["sd"] for r in fam})
    out = []
    for d in dates[4:]:
        train = [r for r in fam if r["sd"] < d]
        test = [r for r in fam if r["sd"] == d]
        if not train or not test:
            continue
        d0 = sum(r["y"] - r[q] for r in train) / len(train)
        cell = keyfit(train)
        acc = defaultdict(lambda: [0.0, 0])
        for r in train:
            a = acc[cell(r)]
            a[0] += r["y"] - r[q]
            a[1] += 1
        for r in test:
            s, n = acc.get(cell(r), (0.0, 0))
            sh = (s + SHRINK * d0) / (n + SHRINK)
            out.append(dict(r, cellkey=cell(r), p_base=clip(r[q] + d0), p_arm=clip(r[q] + sh), shift=sh))
    if not out:
        return None
    n = len(out)
    b = lambda k: sum((r["y"] - r[k]) ** 2 for r in out) / n
    m, se, c = cs(out, lambda r: (r["y"] - r["p_arm"]) ** 2 - (r["y"] - r["p_base"]) ** 2)
    m2, se2, _ = cs(out, lambda r: (r["y"] - r["p_arm"]) ** 2 - (r["y"] - r[q]) ** 2)
    return {"test_legs": n, "test_dates": c, "hit_pct": round(100 * sum(r["y"] for r in out) / n, 1),
            "brier_mid": round(b(q), 5), "brier_base": round(b("p_base"), 5), "brier_arm": round(b("p_arm"), 5),
            "arm_minus_base": [round(m, 6), None if se is None else round(se, 6)],
            "arm_minus_mid": [round(m2, 6), None if se2 is None else round(se2, 6)], "rows": out}


def tercile_fit(feature):
    def fit(train):
        v = [r[feature] for r in train if r.get(feature) is not None]
        lo, hi = pct(v, 1 / 3), pct(v, 2 / 3)
        return lambda r: None if r.get(feature) is None else (0 if r[feature] < lo else (1 if r[feature] < hi else 2))
    return fit


def flag_fit(name):
    return lambda train: (lambda r: bool(r[name]))


def main():
    idx = B.BoxIndex.from_games(B.load_jsonl(G147))
    res = {"box_games": sum(len(v) for v in idx.by_team.values()) // 2, "state_cutoff": idx.max_slate}

    # ---------------- A. tracked panel (CLA-161 leg table, features recomputed here) ----------
    panel, prot = [], []
    for leg in B.load_jsonl(LEGS161):
        ps, b, team, _ = idx.state_as_of(leg.get("id") or "x", leg["sd"])
        fl = B.flags(ps, b)
        row = {"sd": leg["sd"], "side": leg["side"], "mk": leg["mk"], "ask": leg["ask"], "bid": leg.get("bid"),
               "cp": leg.get("cp"), "id": leg.get("id"), "pn": (ps or {}).get("pn", 0),
               "psr": (ps or {}).get("psr"), "pmsd": (ps or {}).get("pmsd"), "pmm": (ps or {}).get("pmm"),
               "pmed": (ps or {}).get("pmed"), "n_short": (ps or {}).get("n_short"),
               "stale": B.days_between(ps["last_game_sd"], leg["sd"]) if ps else None,
               "n10m": (b or {}).get("n10m"), "inst": (b or {}).get("inst"), "has_b": b is not None,
               "vol": fl["flag_vol_starter"], "deep": fl["flag_deep_rot"], "starter": fl["is_starter"]}
        if leg["src"] == "panel":
            if b is None or row["pn"] < 5 or leg.get("bid") is None or leg["hit"] is None:
                continue
            if leg["ask"] - leg["bid"] >= 0.05:
                continue
            row["y"] = leg["hit"]
            row["mid"] = (leg["ask"] + leg["bid"]) / 2
            panel.append(row)
        elif leg.get("res") in ("hit", "miss") and b is not None:
            row["y"] = 1 if leg["res"] == "hit" else 0
            prot.append(row)
    res["panel_legs"] = len(panel)
    res["panel_dates"] = len({r["sd"] for r in panel})
    no80 = [r for r in panel if r["side"] == "no" and r["ask"] >= 0.80]
    yes90 = [r for r in panel if r["side"] == "yes" and r["ask"] >= 0.90]
    no90 = [r for r in no80 if r["ask"] >= 0.90]

    A = {}
    A["no80_frozen_flag_IS"] = {"flagged": summ([r for r in no80 if r["vol"]]),
                                "unflagged": summ([r for r in no80 if not r["vol"]])}
    A["no90_frozen_flag_IS"] = {"flagged": summ([r for r in no90 if r["vol"]]),
                                "unflagged": summ([r for r in no90 if not r["vol"]])}
    A["no80_90_frozen_flag_IS"] = {"flagged": summ([r for r in no80 if r["vol"] and r["ask"] < 0.9]),
                                   "unflagged": summ([r for r in no80 if not r["vol"] and r["ask"] < 0.9])}
    # as-of cut: 80th percentile of pmsd on earlier NO 80c+ legs
    dates = sorted({r["sd"] for r in no80})
    wf, cuts = [], []
    for d in dates[4:]:
        cut = pct([r["pmsd"] for r in no80 if r["sd"] < d], 0.8)
        cuts.append(round(cut, 2))
        wf += [dict(r, wfl=bool(r["starter"] and r["pmsd"] >= cut)) for r in no80 if r["sd"] == d]
    worse = tot = 0
    for d in dates[4:]:
        f = [r for r in wf if r["sd"] == d and r["wfl"]]
        u = [r for r in wf if r["sd"] == d and not r["wfl"]]
        if f and u:
            tot += 1
            worse += int(sum(r["y"] - r["ask"] for r in f) / len(f) < sum(r["y"] - r["ask"] for r in u) / len(u))
    A["no80_asof_cut_WF"] = {"cut_range": [min(cuts), max(cuts)], "flagged": summ([r for r in wf if r["wfl"]]),
                             "unflagged": summ([r for r in wf if not r["wfl"]]),
                             "dates_flagged_worse": [worse, tot]}
    # frozen 6.0 flag on the same test dates (the definition the forward test freezes)
    test_dates = set(dates[4:])
    A["no80_frozen_flag_test_dates"] = {
        "flagged": summ([r for r in no80 if r["vol"] and r["sd"] in test_dates]),
        "unflagged": summ([r for r in no80 if not r["vol"] and r["sd"] in test_dates])}
    arm = wf_arm(no80, flag_fit("vol"))
    rows = arm.pop("rows")
    A["no80_flag_shift_arm_WF"] = arm
    fl_rows = [r for r in rows if r["vol"]]
    A["no80_flag_shift_arm_WF"]["flagged_only"] = {
        "n": len(fl_rows),
        "brier_mid": round(sum((r["y"] - r["mid"]) ** 2 for r in fl_rows) / len(fl_rows), 5),
        "brier_arm": round(sum((r["y"] - r["p_arm"]) ** 2 for r in fl_rows) / len(fl_rows), 5),
        "brier_cp": round(sum((r["y"] - r["cp"]) ** 2 for r in fl_rows if r["cp"] is not None)
                          / max(1, sum(1 for r in fl_rows if r["cp"] is not None)), 5)}
    cal = []
    for lo, hi in ((0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)):
        for fv in (True, False):
            c = [r for r in rows if lo <= r["ask"] < hi and r["vol"] == fv]
            if c:
                n = len(c)
                cal.append({"band": [lo, hi], "flagged": fv, "n": n,
                            "ask": round(100 * sum(r["ask"] for r in c) / n, 1),
                            "mid": round(100 * sum(r["mid"] for r in c) / n, 1),
                            "shifted": round(100 * sum(r["p_arm"] for r in c) / n, 1),
                            "realised": round(100 * sum(r["y"] for r in c) / n, 1)})
    A["no80_calibration_WF"] = cal
    # team-feature arms (the rejected features) and the player SD arm
    arms = {}
    for fam_name, fam in (("yes90", yes90), ("no90", no90)):
        for feat in ("inst", "n10m", "pmsd"):
            a = wf_arm([r for r in fam if r.get(feat) is not None], tercile_fit(feat))
            if a:
                a.pop("rows")
                arms[fam_name + "_" + feat] = a
    A["tercile_arms_WF"] = arms
    A["yes90_deep_rot_IS"] = {"flagged": summ([r for r in yes90 if r["deep"]]),
                              "unflagged": summ([r for r in yes90 if not r["deep"]])}
    A["prot_yes"] = {"all": summ(prot), "deep": summ([r for r in prot if r["deep"]]),
                     "not_deep": summ([r for r in prot if not r["deep"]]),
                     "vol_starter": summ([r for r in prot if r["vol"]]),
                     "not_vol": summ([r for r in prot if not r["vol"]]),
                     "ask_ge_96": summ([r for r in prot if r["ask"] >= 0.96]),
                     "ask_lt_96": summ([r for r in prot if r["ask"] < 0.96])}
    # mechanism columns added by this prototype (in-sample description, not a rule)
    st80 = [r for r in no80 if r["starter"]]
    A["mechanism_starters_no80_IS"] = {
        "n_short_0": summ([r for r in st80 if r["n_short"] == 0]),
        "n_short_1": summ([r for r in st80 if r["n_short"] == 1]),
        "n_short_2plus": summ([r for r in st80 if r["n_short"] >= 2]),
        "flag_and_short0": summ([r for r in st80 if r["vol"] and r["n_short"] == 0]),
        "flag_and_short1plus": summ([r for r in st80 if r["vol"] and r["n_short"] >= 1]),
        "noflag_and_short1plus": summ([r for r in st80 if not r["vol"] and r["n_short"] >= 1]),
        "median_minus_mean_ge_2": summ([r for r in st80 if r["pmed"] - r["pmm"] >= 2]),
        "median_minus_mean_lt_2": summ([r for r in st80 if r["pmed"] - r["pmm"] < 2]),
        "flag_stale_gt7d": summ([r for r in st80 if r["vol"] and r["stale"] > 7]),
        "flag_fresh": summ([r for r in st80 if r["vol"] and r["stale"] <= 7])}
    res["A_panel"] = A

    # ---------------- B. placed tickets (loss-autopsy ledger) ---------------------------------
    names = defaultdict(set)
    for g in B.load_jsonl(G147):
        for p in g["players"]:
            names[B.name_key(p["n"])].add(str(p["id"]))
    seen, placed, pm = set(), [], []
    for leg in B.load_jsonl(PLACED):
        if leg.get("sport") != "nba" or leg.get("result") not in ("hit", "miss"):
            continue
        key = (leg["ticker"], leg["side"], leg["slate_date"])
        if key in seen:
            continue
        seen.add(key)
        pid = leg.get("player_id")
        if not pid:
            c = names.get(B.name_key(leg.get("player")), set())
            pid = list(c)[0] if len(c) == 1 else None
        if not pid or leg.get("ask") is None:
            continue
        ps, b, team, _ = idx.state_as_of(pid, leg["slate_date"])
        if ps is None:
            continue
        fl = B.flags(ps, b)
        row = {"sd": leg["slate_date"], "side": leg["side"], "ask": leg["ask"], "y": int(leg["result"] == "hit"),
               "vol": fl["flag_vol_starter"], "deep": fl["flag_deep_rot"], "starter": fl["is_starter"],
               "pn": ps["pn"], "prot": B.is_prot_ticker(leg["ticker"]), "market": leg.get("market")}
        placed.append(row)
        if row["y"] == 0:
            srow = {"pmm": ps["pmm"], "flag_vol_starter": row["vol"], "flag_deep_rot": row["deep"]}
            tags = B.postmortem_tags({"side": leg["side"], "hit": 0}, srow, leg.get("minutes"), leg.get("game_margin_abs"))
            pm.append({"schema": B.SCHEMA + ".pm", "slate_date": leg["slate_date"], "ticker": leg["ticker"],
                       "side": leg["side"], "ask": leg["ask"], "player_id": pid, "minutes": leg.get("minutes"),
                       "pmm": round(ps["pmm"], 2), "pmsd": None if ps["pmsd"] is None else round(ps["pmsd"], 2),
                       "tags": tags})
    pl = [r for r in placed if r["pn"] >= 5]
    Bres = {"unique_legs_with_state": len(placed),
            "no_flagged": summ([r for r in pl if r["side"] == "no" and r["vol"]]),
            "no_unflagged": summ([r for r in pl if r["side"] == "no" and not r["vol"]]),
            "no80_flagged": summ([r for r in pl if r["side"] == "no" and r["vol"] and r["ask"] >= 0.8]),
            "no80_unflagged": summ([r for r in pl if r["side"] == "no" and not r["vol"] and r["ask"] >= 0.8]),
            "yes_starter_flagged": summ([r for r in pl if r["side"] == "yes" and r["vol"]]),
            "yes_starter_unflagged": summ([r for r in pl if r["side"] == "yes" and r["starter"] and not r["vol"]]),
            "yes90_deep": summ([r for r in pl if r["side"] == "yes" and r["ask"] >= 0.9 and r["deep"]]),
            "yes90_not_deep": summ([r for r in pl if r["side"] == "yes" and r["ask"] >= 0.9 and not r["deep"]])}
    tagc = defaultdict(lambda: defaultdict(int))
    for r in pm:
        for t in r["tags"]:
            tagc[r["side"]][t] += 1
        tagc[r["side"]]["_misses"] += 1
    Bres["postmortem_tag_counts"] = {k: dict(v) for k, v in tagc.items()}
    res["B_placed"] = Bres
    with open(os.path.join(HERE, "postmortem_placed_misses_dec01_dec25.jsonl"), "w") as fh:
        for r in pm:
            fh.write(json.dumps(r) + "\n")

    # ---------------- C. forward day: 2026-12-26 (no leg of this slate was in CLA-161) --------
    fwd, ledger = [], []
    for leg in B.load_jsonl(FWD26):
        if not leg.get("m") or not leg.get("id") or leg.get("ask") is None or leg.get("y") is None:
            continue
        slate = B.slate_date(leg["dt"])
        ps, b, team, _ = idx.state_as_of(leg["id"], slate)
        fl = B.flags(ps, b)
        row = {"sd": slate, "side": leg["side"], "ask": leg["ask"], "y": leg["y"], "prot": bool(leg.get("prot")),
               "ser": leg.get("ser"), "vol": fl["flag_vol_starter"], "deep": fl["flag_deep_rot"],
               "starter": fl["is_starter"], "pn": (ps or {}).get("pn", 0), "has_b": b is not None}
        fwd.append(row)
        ledger.append({"schema": B.SCHEMA + ".ledger", "slate_date": slate, "ticker": leg["tkr"], "side": leg["side"],
                       "ask": leg["ask"], "tickets": leg.get("n_tk"), "player_id": leg["id"], "team": leg.get("t"),
                       "pn": row["pn"], "psr": (ps or {}).get("psr"),
                       "pmm": None if not ps else round(ps["pmm"], 2),
                       "pmsd": None if not ps or ps["pmsd"] is None else round(ps["pmsd"], 2),
                       "n10m": None if not b else round(b["n10m"], 2),
                       "flag_vol_starter": row["vol"], "flag_deep_rot": row["deep"], "placed": True,
                       "result": "hit" if leg["y"] == 1 else "miss"})
    f5 = [r for r in fwd if r["pn"] >= 5]
    res["C_forward_2026-12-26"] = {
        "matched_legs": len(fwd), "with_state": len(f5), "slates": sorted({r["sd"] for r in fwd}),
        "no_flagged": summ([r for r in f5 if r["side"] == "no" and r["vol"]]),
        "no_unflagged": summ([r for r in f5 if r["side"] == "no" and not r["vol"]]),
        "no80_flagged": summ([r for r in f5 if r["side"] == "no" and r["vol"] and r["ask"] >= 0.8]),
        "no80_unflagged": summ([r for r in f5 if r["side"] == "no" and not r["vol"] and r["ask"] >= 0.8]),
        "prot_yes_all": summ([r for r in f5 if r["prot"] and r["side"] == "yes"]),
        "prot_yes_deep": summ([r for r in f5 if r["prot"] and r["side"] == "yes" and r["deep"] and r["has_b"]]),
        "prot_yes_not_deep": summ([r for r in f5 if r["prot"] and r["side"] == "yes" and not r["deep"] and r["has_b"]]),
        "prot_yes_vol_starter": summ([r for r in f5 if r["prot"] and r["side"] == "yes" and r["vol"]]),
        "yes90_deep": summ([r for r in f5 if r["side"] == "yes" and r["ask"] >= 0.9 and r["deep"]]),
        "yes90_not_deep": summ([r for r in f5 if r["side"] == "yes" and r["ask"] >= 0.9 and not r["deep"]])}
    with open(os.path.join(HERE, "forward_ledger_2026-12-26.jsonl"), "w") as fh:
        for r in ledger:
            fh.write(json.dumps(r) + "\n")

    with open(os.path.join(HERE, "backtest_results.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
