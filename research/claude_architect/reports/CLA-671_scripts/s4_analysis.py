"""CLA-671 s4: follow-through analyses on panel671.jsonl (Dec 1-26; Dec 27+ sealed) and CLA-641 fills_rows.

A1 reproduce CLA-641 check values         A2 Dec 26 forward day (unseen by CLA-641)
A3 per-date in-play residuals             A4 pregame-mid anchor for in-play legs
A5 ex-ante gate cells (CLA-641 spec)      A6 ticket-level replay
A7 markup regression robustness           A8 CLA-641 vs CLA-655 minutes-in reconciliation
Writes CLA-671_scripts/s4_results.json and prints a digest.
"""
import json, math, collections
import numpy as np

R = "/workspace/master-betting/research/claude_architect/reports/"
S = R + "CLA-671_scripts/"
rows = [json.loads(l) for l in open(S + "panel671.jsonl")]
OUT = {}


def st(L, pk="a"):
    L = [x for x in L if x.get("hit") is not None and x.get(pk) is not None]
    n = len(L)
    if n == 0:
        return {"n": 0}
    res = sum(x["hit"] - x[pk] for x in L) / n
    g = collections.defaultdict(float)
    for x in L:
        g[x["g"]] += x["hit"] - x[pk] - res
    se = math.sqrt(sum(v * v for v in g.values())) / n
    br = sum((x["hit"] - x[pk]) ** 2 for x in L) / n
    return {"n": n, "games": len(g), "p": round(sum(x[pk] for x in L) / n, 4), "hit": round(sum(x["hit"] for x in L) / n, 4),
            "res": round(res, 4), "se": round(se, 4), "t": (round(res / se, 2) if se > 0 else None), "brier": round(br, 4)}


def uniq(L):
    """CLA-641 convention: one row per ticker:side, earliest placement (max lead)."""
    b = {}
    for x in L:
        if x["lead"] is None:
            continue
        k = x["m"] + ":" + x["s"]
        if k not in b or x["lead"] > b[k]["lead"]:
            b[k] = x
    return list(b.values())


core = [x for x in rows if x["sp"] != "cbb"]
dec25 = uniq([x for x in core if x["src"] == "tl641"])
dec26 = uniq([x for x in core if x["src"] == "j650_d26"])
ip = lambda x: x["lead"] < 0

# ---------------- A1 reproduce
OUT["A1_repro"] = {"inplay": st([x for x in dec25 if ip(x)]), "pregame": st([x for x in dec25 if not ip(x)]),
                   "first20": st([x for x in dec25 if ip(x) and -x["lead"] < 20])}


# ---------------- A2 Dec 26 forward
def cells(U):
    o = {}
    o["inplay"] = st([x for x in U if ip(x)])
    o["pregame"] = st([x for x in U if not ip(x)])
    for lo, hi in [(0, 20), (20, 60), (60, 120), (120, 9999)]:
        o[f"min_in_{lo}_{hi}"] = st([x for x in U if ip(x) and lo <= -x["lead"] < hi])
    for sp in ["nba", "nhl", "nfl", "ncaaf"]:
        o[f"inplay_{sp}"] = st([x for x in U if ip(x) and x["sp"] == sp])
        o[f"pregame_{sp}"] = st([x for x in U if not ip(x) and x["sp"] == sp])
    for sd in ["yes", "no"]:
        o[f"inplay_{sd}"] = st([x for x in U if ip(x) and x["s"] == sd])
    o["inplay_prot"] = st([x for x in U if ip(x) and x["prot"]])
    o["pregame_prot"] = st([x for x in U if not ip(x) and x["prot"]])
    for lo, hi in [(0, 0.85), (0.85, 0.93), (0.93, 0.97), (0.97, 1.01)]:
        o[f"inplay_ask_{lo}_{hi}"] = st([x for x in U if ip(x) and x["a"] is not None and lo <= x["a"] < hi])
        o[f"pregame_ask_{lo}_{hi}"] = st([x for x in U if not ip(x) and x["a"] is not None and lo <= x["a"] < hi])
    return o


OUT["A2_dec26"] = cells(dec26)
OUT["A2_dec1_25"] = cells(dec25)

# ---------------- A3 per-date in-play
pd = {}
for d in sorted(set(x["d"] for x in dec25 + dec26)):
    L = [x for x in dec25 + dec26 if x["d"] == d and ip(x)]
    if L:
        pd[d] = st(L)
OUT["A3_per_date_inplay"] = pd
neg = sum(1 for v in pd.values() if v["n"] >= 10 and v["res"] < 0)
tot = sum(1 for v in pd.values() if v["n"] >= 10)
OUT["A3_sign"] = {"days_n10": tot, "days_negative": neg}

# ---------------- A4 pregame-mid anchor for in-play legs (pm_pre is last pre-tip mid -> before placement)
def anchor(U):
    L = [x for x in U if ip(x) and x.get("pm_pre") is not None and x.get("a") is not None and x.get("hit") is not None]
    o = {"vs_ask": st(L, "a"), "vs_pregame_mid": st(L, "pm_pre")}
    o["ask_minus_pm_mean"] = round(sum(x["a"] - x["pm_pre"] for x in L) / len(L), 4) if L else None
    # paired Brier difference, game-clustered
    if L:
        dif = collections.defaultdict(float)
        for x in L:
            dif[x["g"]] += (x["hit"] - x["a"]) ** 2 - (x["hit"] - x["pm_pre"]) ** 2
        n = len(L); m = sum(dif.values()) / n
        g2 = collections.defaultdict(float)
        for x in L:
            g2[x["g"]] += (x["hit"] - x["a"]) ** 2 - (x["hit"] - x["pm_pre"]) ** 2 - m
        se = math.sqrt(sum(v * v for v in g2.values())) / n
        o["brier_ask_minus_pm"] = {"mean": round(m, 5), "se": round(se, 5), "t": round(m / se, 2) if se else None}
    # floor rule: which legs clear 0.85 on each anchor
    for fl in (0.80, 0.85, 0.90):
        o[f"admit_ask_{fl}"] = st([x for x in L if x["a"] >= fl], "a")
        o[f"admit_pm_{fl}"] = st([x for x in L if x["pm_pre"] >= fl], "pm_pre")
        o[f"ask_ok_pm_fail_{fl}"] = st([x for x in L if x["a"] >= fl and x["pm_pre"] < fl], "a")
    o["by_move"] = {}
    for nm, f in [("ask_rose_3c+", lambda x: x["a"] - x["pm_pre"] >= 0.03), ("flat_lt3c", lambda x: abs(x["a"] - x["pm_pre"]) < 0.03),
                  ("ask_fell_3c+", lambda x: x["a"] - x["pm_pre"] <= -0.03)]:
        LL = [x for x in L if f(x)]
        o["by_move"][nm] = {"vs_ask": st(LL, "a"), "vs_pm": st(LL, "pm_pre")}
    return o


OUT["A4_anchor_dec1_25"] = anchor(dec25)
OUT["A4_anchor_dec26"] = anchor(dec26)
OUT["A4_anchor_pooled"] = anchor(dec25 + dec26)
# pregame control: tracker mid at placement vs fill ask (pregame legs only; mnow is as-of placement)
pg = [x for x in dec25 if not ip(x) and x.get("mnow") is not None]
OUT["A4_pregame_control"] = {"vs_ask": st(pg, "a"), "vs_mnow": st(pg, "mnow")}


# ---------------- A5 ex-ante gate cells (frozen CLA-641 thresholds)
def gates(U):
    o = {}
    G = {
        "G_LIVE_2_first20": lambda x: ip(x) and -x["lead"] < 20,
        "G_LIVE_1_posted25": lambda x: ip(x) and (x.get("posted") or 0) >= 25,
        "G_CUSHION_97": lambda x: ip(x) and (x["a"] or 0) >= 0.97,
        "ANY_INPLAY": lambda x: ip(x),
        "INPLAY_not_blocked_by_G1G2GC": lambda x: ip(x) and -x["lead"] >= 20 and (x.get("posted") or 0) < 25 and (x["a"] or 0) < 0.97,
    }
    for k, f in G.items():
        o[k] = st([x for x in U if f(x)])
    o["posted_known_inplay"] = sum(1 for x in U if ip(x) and x.get("posted") is not None)
    return o


OUT["A5_gates_dec1_25_insample"] = gates(dec25)
OUT["A5_gates_dec26_forward"] = gates(dec26)


# ---------------- A6 ticket-level replay (all ticket-legs, non-NCAAB tickets only; void = removed)
def ticket_replay(src_rows, pregame_res):
    byt = collections.defaultdict(list)
    for x in src_rows:
        byt[x["tk"]].append(x)
    o = collections.Counter()
    exp_actual_ask = 0.0; exp_cf = 0.0; wins = 0; nt = 0
    lost_only_inplay = 0; lost_inplay_involved = 0
    for tk, L in byt.items():
        if any(x["sp"] == "cbb" for x in L):
            continue
        if any(x["lead"] is None for x in L):
            o["skip_unknown_lead"] += 1
            continue
        live = [x for x in L if ip(x)]
        if not live:
            continue
        g = [x for x in L if x["hit"] is not None]
        if any(x["a"] is None for x in g):
            o["skip_no_ask"] += 1
            continue
        nt += 1
        won = all(x["hit"] == 1 for x in g)
        wins += won
        miss_live = [x for x in g if ip(x) and x["hit"] == 0]
        miss_pre = [x for x in g if not ip(x) and x["hit"] == 0]
        if not won and miss_live and not miss_pre:
            lost_only_inplay += 1
        if miss_live:
            lost_inplay_involved += 1
        # promised by asks
        pa = 1.0
        for x in g:
            pa *= x["a"]
        exp_actual_ask += pa
        # counterfactual: pregame legs keep realized outcomes; each in-play leg replaced by a pregame leg at same ask
        pc = 1.0
        for x in g:
            if ip(x):
                pc *= max(0.0, min(1.0, x["a"] + pregame_res))
            else:
                pc *= x["hit"]
        exp_cf += pc
    o.update({"tickets_with_inplay": nt, "realized_wins": wins, "ask_implied_wins": round(exp_actual_ask, 3),
              "cf_expected_wins_replace_inplay": round(exp_cf, 3), "lost_only_on_inplay_legs": lost_only_inplay,
              "lost_with_inplay_miss": lost_inplay_involved})
    return dict(o)


pre_res = OUT["A1_repro"]["pregame"]["res"]
OUT["A6_ticket_dec1_25"] = ticket_replay([x for x in rows if x["src"] == "tl641"], pre_res)
OUT["A6_ticket_dec26"] = ticket_replay([x for x in rows if x["src"] == "j650_d26"], pre_res)

# ---------------- A7 markup robustness (CLA-641 fills_rows, Dec 1-25)
F = [json.loads(l) for l in open(R + "CLA-641_scripts/fills_rows.jsonl")]
F = [f for f in F if f.get("known") is not None and f["known"] >= 0.8 * f["n"] and f["r"] > 0 and f["post"] > 0]


def fe_ols(F, cols):
    days = sorted(set(f["d"] for f in F))
    y = np.array([math.log(f["r"]) for f in F])
    X = np.array([[c(f) for c in cols] for f in F], dtype=float)
    D = np.array([f["d"] for f in F])
    yd = y.copy(); Xd = X.copy()
    for d in days:
        m = D == d
        yd[m] -= yd[m].mean(); Xd[m] -= Xd[m].mean(axis=0)
    XtX = Xd.T @ Xd
    inv = np.linalg.pinv(XtX)
    b = inv @ Xd.T @ yd
    e = yd - Xd @ b
    meat = np.zeros_like(XtX)
    for d in days:
        m = D == d
        s = Xd[m].T @ e[m]
        meat += np.outer(s, s)
    V = inv @ meat @ inv
    return b, np.sqrt(np.diag(V)), len(F), len(days)


base_cols = [lambda f: math.log(f["post"]), lambda f: f["live"] / f["n"]]
b, se, n, nd = fe_ols(F, base_cols)
OUT["A7_base"] = {"b": b.round(4).tolist(), "se": se.round(4).tolist(), "n": n, "days": nd}
ctrl_cols = base_cols + [lambda f: f["n"], lambda f: (f.get("maxg") or 0) / f["n"], lambda f: (f.get("prot") or 0) / f["n"]]
b2, se2, n2, nd2 = fe_ols(F, ctrl_cols)
OUT["A7_controls_nlegs_maxgshare_protshare"] = {"b": b2.round(4).tolist(), "se": se2.round(4).tolist(), "n": n2, "days": nd2}
# leave-one-day-out on the in-play share coefficient
lodo = {}
for d in sorted(set(f["d"] for f in F)):
    FF = [f for f in F if f["d"] != d]
    bb, ss, _, _ = fe_ols(FF, base_cols)
    lodo[d] = round(float(bb[1]), 3)
OUT["A7_lodo_inplay_coef"] = lodo
mixed = sorted(d for d in set(f["d"] for f in F) if any(f["d"] == d and f["live"] > 0 for f in F) and any(f["d"] == d and f["live"] == 0 for f in F))
OUT["A7_mixed_days"] = mixed
# 25x+ only
b3, se3, n3, nd3 = fe_ols([f for f in F if f["post"] >= 25], base_cols)
OUT["A7_posted25plus"] = {"b": b3.round(4).tolist(), "se": se3.round(4).tolist(), "n": n3, "days": nd3}

# ---------------- A8 reconcile CLA-641 (all series) vs CLA-655 (tracker subset, a>=0.80)
trk = [x for x in dec25 if x.get("pm_src") == "pl_join_mlast"]
OUT["A8"] = {
    "all_series_min_in_ge20": st([x for x in dec25 if ip(x) and -x["lead"] >= 20]),
    "all_series_min_in_lt20": st([x for x in dec25 if ip(x) and -x["lead"] < 20]),
    "tracker_subset_a80_min_in_ge20": st([x for x in trk if ip(x) and -x["lead"] >= 20 and x["a"] is not None and x["a"] >= 0.80]),
    "tracker_subset_a80_min_in_lt20": st([x for x in trk if ip(x) and -x["lead"] < 20 and x["a"] is not None and x["a"] >= 0.80]),
    "prot_min_in_ge20": st([x for x in dec25 if ip(x) and -x["lead"] >= 20 and x["prot"]]),
    "nonprot_min_in_ge20": st([x for x in dec25 if ip(x) and -x["lead"] >= 20 and not x["prot"]]),
}

json.dump(OUT, open(S + "s4_results.json", "w"), indent=1)
for k, v in OUT.items():
    print("==", k)
    if isinstance(v, dict) and all(isinstance(z, dict) for z in v.values()):
        for kk, vv in v.items():
            print("  ", kk, vv)
    else:
        print("  ", v)
