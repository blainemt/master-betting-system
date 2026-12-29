#!/usr/bin/env python3
"""CLA-698 second pass: selection bias of top-per-game picks, slip product calibration,
same-set ask-vs-mid Brier, corrected NCAAB ask-cap cell, and the Dec 26 placed-leg panel.
Reads only CLA-645 e645.jsonl and CLA-698 placed698.jsonl (JSONL extracts)."""
import json, math, os, random, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wf698 as W  # noqa: E402

OUTD = W.OUTD
random.seed(6982)


def main():
    rows = W.load()
    out = {}

    # (a) NCAAB: admitted by min(cal, ask) but rejected by min(cal, mid)
    a = {}
    for F in (0.85, 0.90):
        ga = {r["l"]: r for r in W.tag(rows, "G2a", F) if r["s"] == "ncaab"}
        gc = {r["l"] for r in W.tag(rows, "G2", F)}
        for win in ("train", "test"):
            extra = [r for r in ga.values() if r["l"] not in gc and r["win"] == win]
            a["%s_%s" % (F, win)] = {"vs_mid": W.cell(extra), "vs_ask": W.cell([dict(r, p=r["a1"]) for r in extra])} if len(extra) >= 10 else {"n": len(extra)}
    out["a_ncaab_askcap_extra"] = a

    # (b) top-per-game selection bias under G2 (floor 0.85): top-mid leg in its game vs the rest
    b = {}
    for F in (0.85, 0.90):
        adm = W.tag(rows, "G2", F)
        byg = defaultdict(list)
        for r in adm:
            byg[(r["d"], r["g"])].append(r)
        top, rest, top_multi = [], [], []
        for k, v in byg.items():
            v = sorted(v, key=lambda r: (-r["p"], r["l"]))
            top.append(v[0])
            if len(v) >= 3:
                top_multi.append(v[0])
            rest.extend(v[1:])
        for win in ("train", "test"):
            for sp in ("all", "nba", "ncaab", "nhl"):
                f = lambda rs: [r for r in rs if r["win"] == win and (sp == "all" or r["s"] == sp)]
                t, rr, tm = f(top), f(rest), f(top_multi)
                if len(t) < 20:
                    continue
                b["%s_%s_%s" % (F, win, sp)] = {"top": W.cell(t), "rest": W.cell(rr) if len(rr) >= 20 else {"n": len(rr)},
                                                "top_of_3plus": W.cell(tm) if len(tm) >= 20 else {"n": len(tm)}}
    out["b_top_per_game"] = b

    # (c) random one-per-game slips with a RANDOM admitted leg per game (no max-price pick)
    c = {"by_slate": [], "summary": {}}
    for F in (0.90,):
        for pol in ("PL", "G2"):
            adm = W.tag(rows, pol, F)
            byd = defaultdict(lambda: defaultdict(list))
            for r in adm:
                byd[r["d"]][r["g"]].append(r)
            for d in sorted(byd):
                games = list(byd[d].values())
                for k in (8, 16):
                    if len(games) < k:
                        continue
                    S = 600
                    real = st = 0.0
                    for _ in range(S):
                        gs = random.sample(games, k)
                        pick = [random.choice(g) for g in gs]
                        real += all(r["y"] == 1 for r in pick)
                        st += math.prod(r["p"] for r in pick)
                    c["by_slate"].append({"policy": pol, "floor": F, "d": d, "win": "train" if d < W.SPLIT else "test",
                                          "k": k, "games": len(games), "real": round(real / S, 4), "stated": round(st / S, 4)})
    for x in c["by_slate"]:
        key = "%s|%s|k%d" % (x["policy"], x["win"], x["k"])
        s = c["summary"].setdefault(key, {"slates": 0, "real": 0, "stated": 0, "slates_real_below": 0})
        s["slates"] += 1; s["real"] += x["real"]; s["stated"] += x["stated"]; s["slates_real_below"] += x["real"] < x["stated"]
    for s in c["summary"].values():
        s["real"] = round(s["real"] / s["slates"], 4); s["stated"] = round(s["stated"] / s["slates"], 4)
        s["ratio"] = round(s["real"] / s["stated"], 3)
    out["c_random_leg_slips"] = c

    # (d) same-set Brier: on every leg PL admits, score ask vs mid as the probability
    d = {}
    for F in (0.85, 0.90):
        pl = W.tag(rows, "PL", F)
        for win in ("train", "test"):
            for cls in ("all", "player_yes_floor", "player_no_ceiling", "total_no_booster", "spread_no_booster"):
                rs = [r for r in W.by_class(pl, cls) if r["win"] == win]
                if len(rs) < 30:
                    continue
                ba = sum((r["y"] - r["a1"]) ** 2 for r in rs) / len(rs)
                bm = sum((r["y"] - r["m1"]) ** 2 for r in rs) / len(rs)
                # paired, game-clustered SE of the Brier difference
                dg = defaultdict(float)
                for r in rs:
                    dg[r["g"]] += (r["y"] - r["m1"]) ** 2 - (r["y"] - r["a1"]) ** 2
                mean = (bm - ba)
                se = math.sqrt(sum((v - mean * 0) ** 2 for v in dg.values())) / len(rs)
                # centre per game
                cnt = defaultdict(int)
                for r in rs:
                    cnt[r["g"]] += 1
                se = math.sqrt(sum((dg[g] - mean * cnt[g]) ** 2 for g in dg)) / len(rs)
                d["%s_%s_%s" % (F, win, cls)] = {"n": len(rs), "games": len(dg), "brier_ask": round(ba, 5), "brier_mid": round(bm, 5),
                                                 "mid_minus_ask": round(mean, 5), "se": round(se, 5), "z": round(mean / se, 2) if se else None}
    out["d_same_set_brier"] = d

    # (e) Dec 26 placed-leg panel (single slate): calibration vs ask and vs mid by class and width
    e = {}
    P = [json.loads(l) for l in open(os.path.join(OUTD, "placed698.jsonl"))]
    P = [r for r in P if r.get("y") in (0, 1) and r["d"] < "2026-12-27"]
    for r in P:
        r["m"] = (r["ask"] + r["bid"]) / 2
        r["w"] = round(r["ask"] - r["bid"], 4)
        r["g"] = r["g"] or r["tk"]
    groups = {
        "all": lambda r: True,
        "prot_yes_floor": lambda r: r["cls"] == "prot_yes_floor",
        "prot_yes_ask96plus": lambda r: r["cls"] == "prot_yes_floor" and r["ask"] >= 0.96,
        "prot_yes_ask_lt96": lambda r: r["cls"] == "prot_yes_floor" and r["ask"] < 0.96,
        "prot_yes_mid96plus": lambda r: r["cls"] == "prot_yes_floor" and r["m"] >= 0.96,
        "prot_yes_ask96_mid_lt96": lambda r: r["cls"] == "prot_yes_floor" and r["ask"] >= 0.96 and r["m"] < 0.96,
        "width_le5c": lambda r: r["w"] <= 0.05 + 1e-9,
        "width_gt5c": lambda r: r["w"] > 0.05 + 1e-9,
        "ask90_mid_lt90": lambda r: r["ask"] >= 0.90 and r["m"] < 0.90,
        "ask90_mid90": lambda r: r["ask"] >= 0.90 and r["m"] >= 0.90,
        "player_no": lambda r: r["s"] == "no" and r["cls"].startswith("other"),
        "game_no_booster": lambda r: r["s"] == "no" and r["cls"].startswith("game_"),
        "inplay_at_place": lambda r: r.get("inplay"),
    }
    for name, fn in groups.items():
        rs = [r for r in P if fn(r)]
        if len(rs) < 8:
            e[name] = {"n": len(rs)}
            continue
        e[name] = {"vs_ask": W.cell([dict(r, p=r["ask"]) for r in rs]), "vs_mid": W.cell([dict(r, p=r["m"]) for r in rs]),
                   "mean_width": round(sum(r["w"] for r in rs) / len(rs), 4),
                   "dates": sorted({r["d"] for r in rs})}
    out["e_placed_dec26"] = e
    with open(os.path.join(OUTD, "r9_second_pass.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote r9_second_pass.json")


if __name__ == "__main__":
    main()
