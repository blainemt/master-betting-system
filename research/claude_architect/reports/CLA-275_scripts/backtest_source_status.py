#!/usr/bin/env python3
"""CLA-275 walk-forward replay of the source-status gate. Read-only on JSONL extracts.

Every status is computed by source_status.leg_status at a decision time (tip - 180, - 60, - 10 min,
or the recorded placement time), from tracker rows and logger runs stamped at or before that time.
Usage: python3 backtest_source_status.py <S182 dir> <S209 dir> <runs.jsonl> <out.json>
"""
import json
import math
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import source_status as ss  # noqa: E402

S182, S209, RUNS, OUT = sys.argv[1:5]
FOLDS = (("Dec 3-10", "2026-12-03", "2026-12-10"), ("Dec 11-17", "2026-12-11", "2026-12-17"),
         ("Dec 18-23", "2026-12-18", "2026-12-23"), ("Dec 25-26", "2026-12-24", "2026-12-26"))


def fold_of(d):
    for name, lo, hi in FOLDS:
        if lo <= d <= hi:
            return name
    return "other"


def cl(rows, f):
    """mean of f and date-clustered standard error."""
    n = len(rows)
    if not n:
        return {"n": 0}
    vals = [(r["d"], f(r)) for r in rows]
    m = sum(v for _, v in vals) / n
    g = defaultdict(float)
    for d, v in vals:
        g[d] += v - m
    D = len(g)
    se = math.sqrt(D / (D - 1) * sum(x * x for x in g.values())) / n if D > 1 else None
    return {"n": n, "mean": m, "se": se, "D": D}


def cell(rows):
    if not rows:
        return {"n": 0}
    n = len(rows)
    hit = sum(r["y"] for r in rows) / n
    c = cl(rows, lambda r: r["y"] - r["mid"])
    out = {"n": n, "dates": c["D"], "hit": round(hit, 4), "mid": round(sum(r["mid"] for r in rows) / n, 4),
           "ask": round(sum(r["a"] for r in rows) / n, 4),
           "hit_minus_mid_pp": round(100 * c["mean"], 2), "se_pp": None if c["se"] is None else round(100 * c["se"], 2),
           "brier_mid": round(sum((r["y"] - r["mid"]) ** 2 for r in rows) / n, 5),
           "brier_ask": round(sum((r["y"] - r["a"]) ** 2 for r in rows) / n, 5)}
    cp = [r for r in rows if r["cp"] is not None]
    if cp:
        out["cal_p"] = round(sum(r["cp"] for r in cp) / len(cp), 4)
        out["brier_cal_p"] = round(sum((r["y"] - r["cp"]) ** 2 for r in cp) / len(cp), 5)
        out["brier_mid_same_rows"] = round(sum((r["y"] - r["mid"]) ** 2 for r in cp) / len(cp), 5)
        out["n_cal_p"] = len(cp)
    return out


def wf_shift(rows, keyf, k=200.0, warm=5):
    """Expanding-window additive shift per cell, fitted on strictly earlier slates."""
    dates = sorted({r["d"] for r in rows})
    by = defaultdict(list)
    for r in rows:
        by[r["d"]].append(r)
    st, n, b0, b1 = {}, 0, 0.0, 0.0
    for i, d in enumerate(dates):
        if i >= warm:
            for r in by[d]:
                s, m = st.get(keyf(r), (0.0, 0))
                p = min(0.995, max(0.005, r["mid"] + s / (m + k)))
                b0 += (r["y"] - r["mid"]) ** 2; b1 += (r["y"] - p) ** 2; n += 1
        for r in by[d]:
            s, m = st.get(keyf(r), (0.0, 0))
            st[keyf(r)] = (s + r["y"] - r["mid"], m + 1)
    return {"n_test": n, "brier_mid": round(b0 / n, 5) if n else None, "brier_shifted": round(b1 / n, 5) if n else None,
            "delta": round((b1 - b0) / n, 5) if n else None}


# ---- load -----------------------------------------------------------------------------
Q = defaultdict(list)
META = {}
with open(os.path.join(S182, "q.jsonl")) as fh:
    for ln in fh:
        r = json.loads(ln)
        Q[r["l"]].append({"t": r["t"], "mg": r.get("mg"), "a": r.get("a"), "b": r.get("b"), "cp": r.get("cp"),
                          "mp": r.get("mp"), "inj": r.get("inj"), "tip": r.get("tip")})
        META[r["l"]] = (r["tk"], r["sd"], r["s"], r["tip"])
Y, VOID = {}, {}
with open(os.path.join(S209, "asof.jsonl")) as fh:
    for ln in fh:
        r = json.loads(ln)
        Y[r["l"]] = r["y"]
with open(os.path.join(S182, "legs.jsonl")) as fh:
    for ln in fh:
        r = json.loads(ln)
        if r.get("r") is not None:
            VOID[r["l"]] = 1 if r["r"] == "scalar" else 0
            if r["r"] in ("yes", "no") and r["l"] not in Y:
                Y[r["l"]] = 1 if r["r"] == r["sd"] else 0
RUNS_BY = ss.load_runs(RUNS)
res = {"inputs": {"quotes": sum(len(v) for v in Q.values()), "legs": len(Q), "graded": len(Y), "void_known": len(VOID),
                  "runs": len(RUNS_BY.get("ALL", [])), "inj_labels": dict(Counter(x["inj"] for v in Q.values() for x in v).most_common(12))}}

# ---- panel: status at three checkpoints -------------------------------------------------
panel = {180: [], 60: [], 10: []}
voidp = []
LABELS = {m: ss.player_labels(Q, lambda leg, m=m: META[leg][3] - m * 60) for m in (180, 60, 10)}
for leg, rows in Q.items():
    tk, sd, sp, tip = META[leg]
    for cp_min in (180, 60, 10):
        s = ss.leg_status(tk, sd, tip - cp_min * 60, rows, RUNS_BY.get(sp, []), sport=sp,
                          player_label=LABELS[cp_min].get(ss.player_key(tk)))
        if s is None or s["trk_ask"] is None:
            continue
        own = [x for x in rows if x["t"] <= tip - cp_min * 60]
        rec = {"l": leg, "d": s["slate"], "s": sp, "c": s["cls"], "u": s["unit"], "a": s["trk_ask"], "b": s["trk_bid"],
               "mid": s["p_ref"], "cp": s["p_model"], "gate": s["gate"], "flags": s["flags"] + s["telemetry"], "lab": ss.label_class(s["inj_label"]),
               "label": s["inj_label"], "lab_own": ss.label_class(own[-1]["inj"]) if own else "unknown",
               "la": s["look_age_min"], "ca": s["quote_change_age_min"], "vr": s["void_risk"], "hint": s["builder_hint"], "audit": s["audit_check"]}
        if cp_min == 60 and leg in VOID:
            voidp.append(dict(rec, void=VOID[leg]))
        if leg in Y:
            rec["y"] = Y[leg]
            panel[cp_min].append(rec)
res["panel_sizes"] = {str(k): len(v) for k, v in panel.items()}
P = panel[60]

# 1. gate table by price band at T-60
def band(m):
    return "0.95+" if m >= 0.95 else "0.90-0.95" if m >= 0.90 else "0.80-0.90" if m >= 0.80 else "<0.80"

res["gate_by_checkpoint"] = {str(k): {g: cell([r for r in v if r["gate"] == g]) for g in ("ALLOW", "REQUOTE", "BLOCK")} for k, v in panel.items()}
res["gate_ask80_T60"] = {g: cell([r for r in P if r["gate"] == g and r["a"] >= 0.80]) for g in ("ALLOW", "REQUOTE", "BLOCK")}
res["hint_mid90_T60"] = {h: cell([r for r in P if r["hint"] == h and r["mid"] >= 0.90]) for h in ("ok", "swap_player", "unverified", "exclude")}
res["allow_mid90_by_fold_T60"] = {f[0]: cell([r for r in P if r["gate"] == "ALLOW" and r["mid"] >= 0.90 and fold_of(r["d"]) == f[0]]) for f in FOLDS}
res["allow_calibration_T60"] = {s: {b: cell([r for r in P if r["gate"] == "ALLOW" and (s == "all" or r["s"] == s) and band(r["mid"]) == b])
                                    for b in ("0.80-0.90", "0.90-0.95", "0.95+")} for s in ("all", "nba", "nhl", "ncaab")}
res["allow_class_mid90_T60"] = {c: cell([r for r in P if r["gate"] == "ALLOW" and r["mid"] >= 0.90 and r["c"] == c]) for c in ("floor", "ceil", "spr", "tot", "ml")}

# 2. empty book, by fold (ask 0.80+), at T-60 and T-10
def eb(v):
    out = {}
    for name in [f[0] for f in FOLDS] + ["all"]:
        rr = [r for r in v if r["a"] >= 0.80 and "EMPTY_BOOK" in r["flags"] and (name == "all" or fold_of(r["d"]) == name)]
        out[name] = cell(rr)
    return out
res["empty_book_ask80"] = {"T60": eb(P), "T10": eb(panel[10]), "T180": eb(panel[180])}
res["wide_real_bid_ask80_T60"] = cell([r for r in P if r["a"] >= 0.80 and "QUOTE_WIDE_5C" in r["flags"]])
res["empty_book_bid_split_T60"] = {"no_bid": cell([r for r in P if r["a"] >= 0.80 and "EMPTY_BOOK" in r["flags"] and not r["b"]]),
                                   "bid_1_29c": cell([r for r in P if r["a"] >= 0.80 and "EMPTY_BOOK" in r["flags"] and r["b"]]),
                                   "bid_30_59c_wide": cell([r for r in P if r["a"] >= 0.80 and r["b"] and 0.30 <= r["b"] < 0.60 and r["a"] - r["b"] >= 0.08])}

# 3. telemetry flags among ALLOW legs at mid 0.90+ : level and walk-forward shift
A90 = [r for r in P if r["gate"] == "ALLOW" and r["mid"] >= 0.90]
res["flags_allow_mid90_T60"] = {}
for fl in ("MODEL_STALE_6H", "QUOTE_WIDE_5C", "QUOTE_SETTLING", "NO_MODEL_P", "VOID_RISK_INJ"):
    res["flags_allow_mid90_T60"][fl] = {"flagged": cell([r for r in A90 if fl in r["flags"]]), "clear": cell([r for r in A90 if fl not in r["flags"]]),
                                        "walk_forward": {s: wf_shift([r for r in A90 if s == "all" or r["s"] == s], lambda r, fl=fl: (r["s"], fl in r["flags"])) for s in ("all", "nba", "nhl", "ncaab")}}
res["wf_any_flag_mid90"] = wf_shift(A90, lambda r: (r["s"], bool(r["flags"])))
res["wf_sport_only_mid90"] = wf_shift(A90, lambda r: r["s"])
res["wf_class_mid90"] = wf_shift(A90, lambda r: (r["s"], r["c"]))

# 4. look gap (REQUOTE): how much worse is the stale quote than the last pre-game one
last_mid = {}
for leg, rows in Q.items():
    tip = META[leg][3]
    pre = [x for x in rows if x["t"] < tip and x["a"] is not None]
    if pre:
        last_mid[leg] = ss.mid_of(pre[-1]["a"], pre[-1]["b"])
def look_cmp(rr):
    rr = [r for r in rr if r["l"] in last_mid]
    if not rr:
        return {"n": 0}
    n = len(rr)
    return {"n": n, "dates": len({r["d"] for r in rr}), "hit": round(sum(r["y"] for r in rr) / n, 4),
            "brier_asof_mid": round(sum((r["y"] - r["mid"]) ** 2 for r in rr) / n, 5),
            "brier_last_pregame_mid": round(sum((r["y"] - last_mid[r["l"]]) ** 2 for r in rr) / n, 5),
            "mean_abs_move": round(sum(abs(last_mid[r["l"]] - r["mid"]) for r in rr) / n, 4),
            "share_moved_5c": round(sum(1 for r in rr if abs(last_mid[r["l"]] - r["mid"]) >= 0.05) / n, 4)}
res["look_gap_T60"] = {"REQUOTE": look_cmp([r for r in P if r["gate"] == "REQUOTE"]), "ALLOW": look_cmp([r for r in P if r["gate"] == "ALLOW"]),
                       "REQUOTE_by_sport": {s: look_cmp([r for r in P if r["gate"] == "REQUOTE" and r["s"] == s]) for s in ("nba", "nhl", "ncaab")},
                       "REQUOTE_dates": dict(Counter(r["d"] for r in P if r["gate"] == "REQUOTE"))}

# 5. void probability by label, walk-forward (player-game units, NBA and NHL)
units = {}
for r in voidp:
    k = (r["s"], r["d"], r["u"])
    u = units.setdefault(k, {"s": r["s"], "d": r["d"], "lab": r["lab"], "void": 0, "n": 0, "c": r["c"]})
    u["void"] = max(u["void"], r["void"]); u["n"] += 1
    if r["lab"] == "listed":
        u["lab"] = "listed"
U = [u for u in units.values() if u["c"] in ("floor", "ceil")]
units_own = {}
for r in voidp:
    k = (r["s"], r["d"], r["u"])
    u = units_own.setdefault(k, {"s": r["s"], "lab": "not_listed" if r["lab_own"] != "unknown" else "unknown", "void": 0, "c": r["c"]})
    u["void"] = max(u["void"], r["void"])
    if r["lab_own"] == "listed":
        u["lab"] = "listed"
res["void_units_leg_row_label_any_listed"] = {lab: {"units": len(x), "voids": sum(v["void"] for v in x)} for lab in ("listed", "not_listed")
                                               for x in [[u for u in units_own.values() if u["s"] == "nba" and u["c"] in ("floor", "ceil") and u["lab"] == lab]]}
lab_exact = {}
for r in voidp:
    if r["s"] == "nba" and r["c"] in ("floor", "ceil"):
        lab_exact.setdefault((r["d"], r["u"]), (r["label"], r["void"]))
res["void_units_exact_label"] = {str(k): {"units": sum(1 for v in lab_exact.values() if v[0] == k), "voids": sum(v[1] for v in lab_exact.values() if v[0] == k)} for k in {v[0] for v in lab_exact.values()}}
res["void_listed_by_fold"] = {f[0]: {"units": len(x), "voids": sum(u["void"] for u in x)} for f in FOLDS for x in [[u for u in U if u["s"] == "nba" and u["lab"] == "listed" and fold_of(u["d"]) == f[0]]]}
res["void_units"] = {s: {lab: {"units": len(x), "voids": sum(v["void"] for v in x), "void_rate": round(sum(v["void"] for v in x) / len(x), 4) if x else None,
                               "legs": sum(v["n"] for v in x)}
                         for lab in ("listed", "not_listed", "unknown") for x in [[u for u in U if u["s"] == s and u["lab"] == lab]]} for s in ("nba", "nhl")}
dates = sorted({u["d"] for u in U if u["s"] == "nba"})
st, tot = defaultdict(lambda: [0.0, 0]), [0.0, 0]
b_lab = b_base = 0.0; n = 0; calib = defaultdict(lambda: [0.0, 0.0, 0])
for i, d in enumerate(dates):
    today = [u for u in U if u["s"] == "nba" and u["d"] == d]
    if i >= 5:
        for u in today:
            s_, m_ = st[u["lab"]]
            p = (s_ + 0.02 * 20) / (m_ + 20)
            pb = (tot[0] + 0.02 * 20) / (tot[1] + 20)
            b_lab += (u["void"] - p) ** 2; b_base += (u["void"] - pb) ** 2; n += 1
            c = calib[u["lab"]]; c[0] += p; c[1] += u["void"]; c[2] += 1
    for u in today:
        st[u["lab"]][0] += u["void"]; st[u["lab"]][1] += 1; tot[0] += u["void"]; tot[1] += 1
res["void_walk_forward_nba"] = {"n_units_test": n, "brier_label_prior": round(b_lab / n, 5), "brier_base_rate": round(b_base / n, 5),
                                "calibration": {k: {"n": v[2], "mean_pred": round(v[0] / v[2], 4), "void_rate": round(v[1] / v[2], 4)} for k, v in calib.items()},
                                "final_prior": {k: round((v[0] + 0.4) / (v[1] + 20), 4) for k, v in st.items()}}
res["listed_settled_mid90_T60"] = cell([r for r in P if r["s"] == "nba" and r["lab"] == "listed" and r["mid"] >= 0.90 and r["gate"] == "ALLOW"])

# 6. placed legs: status at the recorded placement time
PL = []
with open(os.path.join(S209, "pj.jsonl")) as fh:
    for ln in fh:
        r = json.loads(ln)
        std = ss.std_ticker(r["tk"]) + ":" + r["sd"]
        rows = Q.get(std, [])
        tip = (r.get("q") or {}).get("tip") or r.get("tip0")
        live = bool(r.get("lsr")) or ("LIVE" in str(r.get("tag") or ""))
        s = ss.leg_status(r["tk"], r["sd"], r["pt"], rows, RUNS_BY.get(r["sport"], []), sport=r["sport"],
                          live_p=(r["ask"] if live else None), tip=tip)
        if s is None:
            continue
        PL.append({"d": r["d"], "y": r["y"], "a": r["ask"], "mid": s["p_ref"] if s["p_ref"] is not None else r["ask"], "cp": None,
                   "gate": s["gate"], "flags": s["flags"], "phase": s["phase"], "src": r["src"], "live": live, "has_q": s["trk_ask"] is not None,
                   "prot": s["prot"], "s": r["sport"]})
def pcell(rr):
    if not rr:
        return {"n": 0}
    n = len(rr); c = cl(rr, lambda r: r["y"] - r["a"])
    return {"n": n, "dates": c["D"], "hit": round(sum(r["y"] for r in rr) / n, 4), "ask": round(sum(r["a"] for r in rr) / n, 4),
            "hit_minus_ask_pp": round(100 * c["mean"], 2), "se_pp": None if c["se"] is None else round(100 * c["se"], 2)}
res["placed"] = {"n": len(PL),
                 "by_gate": {g: pcell([r for r in PL if r["gate"] == g]) for g in ("ALLOW", "REQUOTE", "NO_COVERAGE", "BLOCK")},
                 "by_gate_fold": {g: {f[0]: pcell([r for r in PL if r["gate"] == g and fold_of(r["d"]) == f[0]]) for f in FOLDS} for g in ("ALLOW", "NO_COVERAGE", "BLOCK")},
                 "no_coverage_by_sport": dict(Counter(r["s"] for r in PL if r["gate"] == "NO_COVERAGE")),
                 "block_started": {src: pcell([r for r in PL if "PHASE_STARTED_NO_LIVE_P" in r["flags"] and r["src"] == src]) for src in ("dev", "fw")},
                 "block_started_by_phase": {ph: pcell([r for r in PL if "PHASE_STARTED_NO_LIVE_P" in r["flags"] and r["phase"] == ph]) for ph in ("tipping", "live")},
                 "block_started_by_fold": {f[0]: pcell([r for r in PL if "PHASE_STARTED_NO_LIVE_P" in r["flags"] and fold_of(r["d"]) == f[0]]) for f in FOLDS},
                 "block_empty_book": pcell([r for r in PL if "EMPTY_BOOK" in r["flags"]]),
                 "pregame_allow_ask90": {src: pcell([r for r in PL if r["gate"] == "ALLOW" and r["phase"] == "pre" and r["a"] >= 0.90 and r["src"] == src]) for src in ("dev", "fw")},
                 "pregame_allow_ask90_by_fold": {f[0]: pcell([r for r in PL if r["gate"] == "ALLOW" and r["phase"] == "pre" and r["a"] >= 0.90 and fold_of(r["d"]) == f[0]]) for f in FOLDS},
                 "requote_look_stale": pcell([r for r in PL if r["gate"] == "REQUOTE" and "LOOK_STALE_90M" in r["flags"] and r["has_q"]]),
                 "no_coverage": pcell([r for r in PL if r["gate"] == "NO_COVERAGE"]),
                 "live_tagged_after_start": pcell([r for r in PL if r["live"] and r["phase"] in ("tipping", "live")])}

# 7. 16-leg proxy slips per slate: top 16 by rank key, one leg per player-game or game unit
def slips(rank, gated):
    out = []
    by = defaultdict(list)
    for r in P:
        if r["l"] in VOID or r["d"] >= "2026-12-26":
            by[r["d"]].append(r)
    for d in sorted(by):
        pool = [r for r in by[d] if (not gated) or (r["gate"] == "ALLOW" and r["vr"] == "low")]
        pool.sort(key=lambda r: (-r[rank], r["l"]))
        seen, pick = set(), []
        for r in pool:
            if r["u"] in seen:
                continue
            seen.add(r["u"]); pick.append(r)
            if len(pick) == 16:
                break
        if len(pick) == 16:
            out.append({"d": d, "hits": sum(r["y"] for r in pick), "mid": sum(r["mid"] for r in pick), "ask": sum(r["a"] for r in pick),
                        "blocked": sum(1 for r in pick if r["gate"] == "BLOCK"), "listed": sum(1 for r in pick if r["vr"] == "elevated")})
    n = len(out)
    return {"slates": n, "mean_hits_of_16": round(sum(o["hits"] for o in out) / n, 3), "mean_sum_mid": round(sum(o["mid"] for o in out) / n, 3),
            "mean_sum_ask": round(sum(o["ask"] for o in out) / n, 3), "perfect_16": sum(1 for o in out if o["hits"] == 16),
            "slips_15_plus": sum(1 for o in out if o["hits"] >= 15), "blocked_legs_picked": sum(o["blocked"] for o in out),
            "listed_legs_picked": sum(o["listed"] for o in out), "hits_by_slate": [o["hits"] for o in out]}
res["slip16_proxy_T60"] = {"rank_ask_no_gate": slips("a", False), "rank_ask_gated": slips("a", True),
                           "rank_mid_no_gate": slips("mid", False), "rank_mid_gated": slips("mid", True)}
# settled legs only (the y of a void leg is unknown): share of void legs among top-16 picks, T-60, all legs with a known result
def void_in_slips(gated):
    by = defaultdict(list)
    for r in voidp:
        by[r["d"]].append(r)
    tot = v = n = 0
    for d in sorted(by):
        pool = [r for r in by[d] if (not gated) or (r["gate"] == "ALLOW" and r["vr"] == "low")]
        pool.sort(key=lambda r: (-r["mid"], r["l"]))
        seen, pick = set(), []
        for r in pool:
            if r["u"] in seen:
                continue
            seen.add(r["u"]); pick.append(r)
            if len(pick) == 16:
                break
        if len(pick) == 16:
            n += 1; tot += 16; v += sum(r["void"] for r in pick)
    return {"slates": n, "legs": tot, "void_legs": v, "slips_with_void": None}
res["slip16_void_T60"] = {"no_gate": void_in_slips(False), "gated": void_in_slips(True)}

with open(OUT, "w") as fh:
    json.dump(res, fh, indent=1)
print(json.dumps({k: res[k] for k in ("inputs", "panel_sizes", "gate_ask80_T60")}, indent=1))
