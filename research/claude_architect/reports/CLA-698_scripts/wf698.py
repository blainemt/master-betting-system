#!/usr/bin/env python3
"""CLA-698 walk-forward validation of the CLA-645 / CLA-675 placement gate.

Read-only inputs (JSONL extracts built by CLA-645; no database is opened):
  research/claude_architect/reports/CLA-645_scripts/e645.jsonl  (32,356 graded tracker legs, Dec 3-26)
Outputs: CLA-698_scripts/r*.json

Policies are evaluated at the LAST pre-tip tracker quote (placement proxy) unless named SCR_*:
  PL   : production placer today  -> side ask in [floor, 0.99], ask-bid <= 0.08, p_leg = ask
  G2   : CLA-675 gate v2          -> width <= 0.05, bid >= 0.30, qual >= floor, p_leg = mid
         qual = min(cal_p, mid) for NCAAB, mid elsewhere
  G2a  : CLA-645 NCAAB variant    -> as G2 but NCAAB qual = min(cal_p, ask)
  G2m  : as G2, NCAAB qual = mid (no model cap)
  SCR  : stale morning screen     -> PL rule applied to the FIRST quote, p_leg = first ask, no re-check
Train = Dec 3-16, test = Dec 17-26. Nothing is fitted on the test window.
"""
import json, math, os, random, sys
from collections import defaultdict

ROOT = "/workspace/master-betting/research/claude_architect/reports"
OUTD = os.path.join(ROOT, "CLA-698_scripts")
SPLIT = "2026-12-17"
random.seed(698)


def load():
    rows = []
    for line in open(os.path.join(ROOT, "CLA-645_scripts/e645.jsonl")):
        r = json.loads(line)
        if r.get("y") not in (0, 1) or r["d"] >= "2026-12-27":
            continue
        side = r["l"].rsplit(":", 1)[1]
        mk = r["mk"]
        if mk.startswith("player_"):
            cls = "player_yes_floor" if side == "yes" else "player_no_ceiling"
        elif mk == "total":
            cls = "total_no_booster" if side == "no" else "total_yes"
        elif mk == "spread":
            cls = "spread_no_booster" if side == "no" else "spread_yes"
        else:
            cls = "ml_yes" if side == "yes" else "ml_no"
        r["side"], r["cls"] = side, cls
        r["win"] = "train" if r["d"] < SPLIT else "test"
        for k in ("0", "1"):
            a, b = r.get("a" + k), r.get("b" + k)
            r["m" + k] = None if a is None or b is None else (a + b) / 2
            r["w" + k] = None if a is None or b is None else round(a - b, 4)
        rows.append(r)
    return rows


# ---------------------------------------------------------------- policies
def pol_PL(r, F, k="1"):
    a, w = r.get("a" + k), r.get("w" + k)
    if a is None or w is None:
        return None
    return a if (F <= a <= 0.99 and w <= 0.08 + 1e-9) else None


def qual_mid(r, k, ncaab_rule):
    m = r["m" + k]
    if r["s"] != "ncaab" or ncaab_rule == "mid":
        return m
    c = r.get("c" + k)
    if c is None:
        return None
    return min(c, m) if ncaab_rule == "cal_mid" else min(c, r["a" + k])


def pol_G(r, F, ncaab_rule="cal_mid", wmax=0.05, bmin=0.30, k="1"):
    a, b, w = r.get("a" + k), r.get("b" + k), r.get("w" + k)
    if a is None or b is None or a > 0.99:
        return None
    if w > wmax + 1e-9 or b < bmin - 1e-9:
        return None
    q = qual_mid(r, k, ncaab_rule)
    if q is None or q < F - 1e-9:
        return None
    return r["m" + k]


POLICIES = {
    "PL": lambda r, F: pol_PL(r, F),
    "G2": lambda r, F: pol_G(r, F, "cal_mid"),
    "G2a": lambda r, F: pol_G(r, F, "cal_ask"),
    "G2m": lambda r, F: pol_G(r, F, "mid"),
    "SCR": lambda r, F: pol_PL(r, F, k="0"),
}


# ---------------------------------------------------------------- stats
def cell(rs, pkey="p"):
    n = len(rs)
    if n == 0:
        return {"n": 0}
    hit = sum(r["y"] for r in rs) / n
    p = sum(r[pkey] for r in rs) / n
    brier = sum((r["y"] - r[pkey]) ** 2 for r in rs) / n
    # game-clustered SE of mean residual y - p
    res = defaultdict(float)
    for r in rs:
        res[r["g"]] += (r["y"] - r[pkey]) - (hit - p)
    G = len(res)
    se = math.sqrt(sum(v * v for v in res.values())) / n if G > 1 else None
    resh = defaultdict(float)
    for r in rs:
        resh[r["g"]] += r["y"] - hit
    se_h = math.sqrt(sum(v * v for v in resh.values())) / n if G > 1 else None
    return {"n": n, "games": G, "days": len({r["d"] for r in rs}), "hit": round(100 * hit, 2),
            "p": round(100 * p, 2), "gap_pp": round(100 * (hit - p), 2),
            "se_gap": None if se is None else round(100 * se, 2),
            "se_hit": None if se_h is None else round(100 * se_h, 2), "brier": round(brier, 5)}


def tag(rs, pol, F):
    out = []
    f = POLICIES[pol]
    for r in rs:
        p = f(r, F)
        if p is not None:
            q = dict(r)
            q["p"] = p
            out.append(q)
    return out


def diff_boot(a, b, reps=1000):
    """Cluster bootstrap (by game) of hit(a) - hit(b); a and b may share games."""
    games = sorted({r["g"] for r in a} | {r["g"] for r in b})
    ga, gb = defaultdict(list), defaultdict(list)
    for r in a:
        ga[r["g"]].append(r["y"])
    for r in b:
        gb[r["g"]].append(r["y"])
    obs = sum(r["y"] for r in a) / len(a) - sum(r["y"] for r in b) / len(b)
    ds = []
    for _ in range(reps):
        sa = na = sb = nb = 0
        for _g in range(len(games)):
            g = games[random.randrange(len(games))]
            sa += sum(ga[g]); na += len(ga[g]); sb += sum(gb[g]); nb += len(gb[g])
        if na and nb:
            ds.append(sa / na - sb / nb)
    ds.sort()
    m = sum(ds) / len(ds)
    sd = math.sqrt(sum((d - m) ** 2 for d in ds) / (len(ds) - 1))
    return {"diff_pp": round(100 * obs, 2), "se_pp": round(100 * sd, 2),
            "z": round(obs / sd, 2) if sd > 0 else None,
            "ci95_pp": [round(100 * ds[int(0.025 * len(ds))], 2), round(100 * ds[int(0.975 * len(ds)) - 1], 2)]}


def dump(name, obj):
    with open(os.path.join(OUTD, name), "w") as fh:
        json.dump(obj, fh, indent=1)
    print("wrote", name)


CLASSES = ["all", "player_yes_floor", "player_no_ceiling", "total_no_booster", "spread_no_booster",
           "total_yes", "spread_yes", "ml_yes"]


def by_class(rs, c):
    return rs if c == "all" else [r for r in rs if r["cls"] == c]


def main():
    rows = load()
    print("legs", len(rows))
    # ---------------- R1: policy x class x window x floor
    r1 = []
    for F in (0.85, 0.90):
        for pol in POLICIES:
            adm = tag(rows, pol, F)
            for win in ("train", "test"):
                for sp in ("all", "nba", "ncaab", "nhl"):
                    for c in CLASSES:
                        rs = [r for r in by_class(adm, c) if r["win"] == win and (sp == "all" or r["s"] == sp)]
                        if len(rs) < 20:
                            continue
                        x = cell(rs)
                        x.update(floor=F, policy=pol, window=win, sport=sp, cls=c)
                        r1.append(x)
    dump("r1_policy_cells.json", r1)

    # ---------------- R2: what G2 removes from PL (PL \ G2), and kept vs removed
    r2 = []
    for F in (0.85, 0.90):
        pl = {r["l"]: r for r in tag(rows, "PL", F)}
        g2 = {r["l"] for r in tag(rows, "G2", F)}
        for win in ("train", "test"):
            for c in CLASSES:
                kept = [r for r in pl.values() if r["l"] in g2 and r["win"] == win and (c == "all" or r["cls"] == c)]
                rem = [r for r in pl.values() if r["l"] not in g2 and r["win"] == win and (c == "all" or r["cls"] == c)]
                if len(rem) < 15 or len(kept) < 15:
                    continue
                remw = [r for r in rem if r["w1"] > 0.05 + 1e-9]
                remm = [r for r in rem if r["w1"] <= 0.05 + 1e-9]
                x = {"floor": F, "window": win, "cls": c,
                     "kept": cell(kept), "removed": cell(rem),
                     "removed_vs_mid": cell([dict(r, p=r["m1"]) for r in rem]),
                     "removed_wide_6to8c": cell(remw) if len(remw) >= 10 else {"n": len(remw)},
                     "removed_narrow_qual_below_floor": cell(remm) if len(remm) >= 10 else {"n": len(remm)},
                     "kept_minus_removed": diff_boot(kept, rem),
                     "pl_all": cell(kept + rem)}
                x["removed_share"] = round(len(rem) / (len(rem) + len(kept)), 4)
                x["removed_hit_minus_floor_pp"] = round(x["removed"]["hit"] - 100 * F, 2)
                r2.append(x)
    dump("r2_removed_vs_kept.json", r2)

    # ---------------- R3: daily walk-forward on test dates (and train for reference)
    r3 = []
    for F in (0.85, 0.90):
        pl, g2 = tag(rows, "PL", F), tag(rows, "G2", F)
        days = sorted({r["d"] for r in rows})
        for d in days:
            a = [r for r in pl if r["d"] == d]
            b = [r for r in g2 if r["d"] == d]
            if len(a) < 20 or len(b) < 20:
                continue
            r3.append({"floor": F, "d": d, "win": "train" if d < SPLIT else "test",
                       "PL": cell(a), "G2": cell(b),
                       "g2_hit_minus_pl_hit": round(cell(b)["hit"] - cell(a)["hit"], 2),
                       "pl_gap_vs_ask": cell(a)["gap_pp"], "g2_gap_vs_mid": cell(b)["gap_pp"]})
    summ = {}
    for F in (0.85, 0.90):
        for win in ("train", "test"):
            ds = [x for x in r3 if x["floor"] == F and x["win"] == win]
            if not ds:
                continue
            summ["%s_%s" % (F, win)] = {
                "days": len(ds),
                "days_g2_hit_higher": sum(1 for x in ds if x["g2_hit_minus_pl_hit"] > 0),
                "days_g2_brier_lower": sum(1 for x in ds if x["G2"]["brier"] < x["PL"]["brier"]),
                "days_pl_gap_negative": sum(1 for x in ds if x["pl_gap_vs_ask"] < 0),
                "days_g2_gap_within_1pp": sum(1 for x in ds if abs(x["g2_gap_vs_mid"]) <= 1.0),
                "mean_daily_g2_minus_pl_pp": round(sum(x["g2_hit_minus_pl_hit"] for x in ds) / len(ds), 2)}
    dump("r3_daily_wf.json", {"days": r3, "summary": summ})

    # ---------------- R4: reliability tables (test window) for PL (vs ask) and G2 (vs mid)
    bins = [(0.85, 0.88), (0.88, 0.90), (0.90, 0.92), (0.92, 0.94), (0.94, 0.96), (0.96, 0.98), (0.98, 1.0)]
    r4 = []
    for pol in ("PL", "G2", "SCR"):
        adm = [r for r in tag(rows, pol, 0.85)]
        for win in ("train", "test"):
            for c in ("all", "player_yes_floor", "player_no_ceiling", "total_no_booster", "spread_no_booster"):
                for lo, hi in bins:
                    rs = [r for r in by_class(adm, c) if r["win"] == win and lo <= r["p"] < hi + (1e-9 if hi == 1.0 else 0)]
                    if len(rs) < 15:
                        continue
                    x = cell(rs)
                    x.update(policy=pol, window=win, cls=c, bin="%.2f-%.2f" % (lo, hi))
                    r4.append(x)
    dump("r4_reliability.json", r4)

    # ---------------- R5: threshold selection on TRAIN only, then score on TEST
    grid = []
    for basis in ("ask", "mid"):
        for wmax in (0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.08):
            for bmin in (0.0, 0.30, 0.50):
                grid.append((basis, wmax, bmin))

    def adm_grid(rs, F, basis, wmax, bmin):
        out = []
        for r in rs:
            a, b, w = r["a1"], r["b1"], r["w1"]
            if a is None or b is None or a > 0.99 or w > wmax + 1e-9 or b < bmin - 1e-9:
                continue
            q = r["a1"] if basis == "ask" else qual_mid(r, "1", "cal_mid")
            if q is None or q < F - 1e-9:
                continue
            out.append(dict(r, p=(a if basis == "ask" else r["m1"])))
        return out

    r5 = {"grid": [], "selected": {}}
    for F in (0.85, 0.90):
        tr = [r for r in rows if r["win"] == "train"]
        te = [r for r in rows if r["win"] == "test"]
        base_tr = len(adm_grid(tr, F, "ask", 0.08, 0.0))
        best = None
        for basis, wmax, bmin in grid:
            a_tr = adm_grid(tr, F, basis, wmax, bmin)
            a_te = adm_grid(te, F, basis, wmax, bmin)
            ctr, cte = cell(a_tr), cell(a_te)
            vol = len(a_tr) / base_tr
            # pre-registered objective: maximise realized TRAIN hit rate subject to keeping >= 60% of PL volume
            ok = vol >= 0.60
            r5["grid"].append({"floor": F, "basis": basis, "wmax": wmax, "bmin": bmin, "train_vol_share": round(vol, 3),
                               "eligible": ok, "train": ctr, "test": cte})
            if ok and (best is None or ctr["hit"] > best[0]):
                best = (ctr["hit"], basis, wmax, bmin, cte, ctr)
        r5["selected"][str(F)] = {"basis": best[1], "wmax": best[2], "bmin": best[3], "train": best[5], "test": best[4],
                                  "PL_test": cell(adm_grid(te, F, "ask", 0.08, 0.0)),
                                  "G2_test": cell(tag(te, "G2", F))}
    dump("r5_threshold_wf.json", r5)

    # ---------------- R6: 16-leg slips per slate (one leg per game, ranked by policy p)
    r6 = {"deterministic": [], "random": []}
    for F in (0.85, 0.90):
        for pol in ("PL", "G2", "SCR"):
            adm = tag(rows, pol, F)
            byd = defaultdict(list)
            for r in adm:
                byd[r["d"]].append(r)
            for d in sorted(byd):
                best = {}
                for r in sorted(byd[d], key=lambda r: (-r["p"], r["l"])):
                    best.setdefault(r["g"], r)
                legs = list(best.values())
                if len(legs) < 16:
                    continue
                top = sorted(legs, key=lambda r: (-r["p"], r["l"]))[:16]
                hits = sum(r["y"] for r in top)
                r6["deterministic"].append({"floor": F, "policy": pol, "d": d, "win": "train" if d < SPLIT else "test",
                                            "games_avail": len(legs), "hits": hits, "exp_hits": round(sum(r["p"] for r in top), 3),
                                            "all16": int(hits == 16),
                                            "p_all16_stated": round(math.prod(r["p"] for r in top), 4)})
                # random one-per-game slips of size k: realized all-hit vs stated product
                for k in (4, 8, 16):
                    if len(legs) < k:
                        continue
                    S = 400
                    win_n = 0
                    pst = 0.0
                    lr = 0.0
                    for _ in range(S):
                        pick = random.sample(legs, k)
                        allh = all(r["y"] == 1 for r in pick)
                        win_n += allh
                        pr = math.prod(r["p"] for r in pick)
                        pst += pr
                    r6["random"].append({"floor": F, "policy": pol, "d": d, "win": "train" if d < SPLIT else "test",
                                         "k": k, "pool_games": len(legs), "realized_allhit": round(win_n / S, 4),
                                         "stated_allhit": round(pst / S, 4)})
    agg = {}
    for x in r6["deterministic"]:
        key = "%s|%s|%s" % (x["floor"], x["policy"], x["win"])
        a = agg.setdefault(key, {"slates": 0, "hits": 0, "exp": 0.0, "all16": 0, "p16": 0.0})
        a["slates"] += 1; a["hits"] += x["hits"]; a["exp"] += x["exp_hits"]; a["all16"] += x["all16"]; a["p16"] += x["p_all16_stated"]
    for a in agg.values():
        s = a["slates"]
        a.update(hits_per_slate=round(a["hits"] / s, 2), exp_per_slate=round(a["exp"] / s, 2),
                 p16_stated_mean=round(a["p16"] / s, 3))
    agg2 = {}
    for x in r6["random"]:
        key = "%s|%s|%s|k%d" % (x["floor"], x["policy"], x["win"], x["k"])
        a = agg2.setdefault(key, {"slates": 0, "real": 0.0, "stated": 0.0})
        a["slates"] += 1; a["real"] += x["realized_allhit"]; a["stated"] += x["stated_allhit"]
    for a in agg2.values():
        a["real"] = round(a["real"] / a["slates"], 4); a["stated"] = round(a["stated"] / a["slates"], 4)
        a["ratio_real_over_stated"] = round(a["real"] / a["stated"], 3) if a["stated"] else None
    r6["summary_deterministic"] = agg
    r6["summary_random"] = agg2
    dump("r6_slips.json", r6)

    # ---------------- R7: NCAAB qualifier variants (research/Dabble only; NCAAB never on live Kalshi)
    r7 = []
    for F in (0.85, 0.90):
        for pol in ("G2", "G2a", "G2m"):
            adm = [r for r in tag(rows, pol, F) if r["s"] == "ncaab"]
            for win in ("train", "test"):
                for c in ("all", "total_no_booster", "spread_no_booster", "total_yes", "spread_yes", "ml_yes"):
                    rs = [r for r in by_class(adm, c) if r["win"] == win]
                    if len(rs) < 20:
                        continue
                    x = cell(rs)
                    x.update(floor=F, policy=pol, window=win, cls=c)
                    r7.append(x)
        # legs admitted by mid-only but rejected by the cal cap: do they hit below the floor?
        gm = {r["l"]: r for r in tag(rows, "G2m", F) if r["s"] == "ncaab"}
        gc = {r["l"] for r in tag(rows, "G2", F)}
        ga = {r["l"] for r in tag(rows, "G2a", F)}
        for win in ("train", "test"):
            cut_c = [r for r in gm.values() if r["l"] not in gc and r["win"] == win]
            cut_a_only = [r for r in gm.values() if r["l"] in gc and r["l"] not in ga and r["win"] == win]
            r7.append({"floor": F, "window": win, "policy": "CAP_REMOVED(mid-only admits, min(cal,mid) rejects)",
                       **(cell(cut_c) if len(cut_c) >= 10 else {"n": len(cut_c)})})
            r7.append({"floor": F, "window": win, "policy": "ASKCAP_EXTRA_REMOVED(min(cal,mid) admits, min(cal,ask) rejects)",
                       **(cell(cut_a_only) if len(cut_a_only) >= 10 else {"n": len(cut_a_only)})})
    dump("r7_ncaab_qualifier.json", r7)

    # ---------------- R8: per-leg value ratio hit/ask (combo multiplier efficiency) by policy
    r8 = []
    for F in (0.85, 0.90):
        for pol in ("PL", "G2", "SCR"):
            adm = tag(rows, pol, F)
            for win in ("train", "test"):
                for c in ("all", "player_yes_floor", "player_no_ceiling", "total_no_booster", "spread_no_booster"):
                    rs = [r for r in by_class(adm, c) if r["win"] == win]
                    if len(rs) < 20:
                        continue
                    hit = sum(r["y"] for r in rs) / len(rs)
                    ask_k = "a0" if pol == "SCR" else "a1"
                    ask = sum(r[ask_k] for r in rs) / len(rs)
                    lnv = math.log(hit / ask)
                    r8.append({"floor": F, "policy": pol, "window": win, "cls": c, "n": len(rs),
                               "hit": round(100 * hit, 2), "mean_ask": round(100 * ask, 2),
                               "ln_value_per_leg": round(lnv, 4),
                               "ev_ratio_10leg": round(math.exp(10 * lnv), 3),
                               "ev_ratio_30leg": round(math.exp(30 * lnv), 3)})
    dump("r8_value_ratio.json", r8)


if __name__ == "__main__":
    main()
