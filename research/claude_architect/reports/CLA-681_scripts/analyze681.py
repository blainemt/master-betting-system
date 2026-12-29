#!/usr/bin/env python3
"""CLA-681 follow-through on CLA-637: one-sided book anatomy, width-filtered staleness re-check,
as-of horizon gate replay, S637-2 robustness, ESPN news join and placed-leg exposure.

Research only: reads JSONL extracts, never SQLite, never the network, never credentials.
All tips < 2026-12-27 (holdout sealed). Writes res_*.json beside this file and prints a summary.

Conventions
  mid(a,b)   = (a+b)/2 if b >= 0.30 else a          (standing CLA-470 anchor)
  state(a,b) = OS (bid < 0.30) | T5 (two-sided, width <= 5c) | W10 (5-10c) | WX (> 10c)
  residual   = y - p ; z_game = sum(res)/sqrt(sum_g (sum_g res)^2) ; z_date likewise by PT tip date
"""
import json, math, re, sys, collections
from datetime import datetime, timezone, timedelta

R = "/workspace/master-betting/research/claude_architect/reports/"
D = R + "CLA-681_scripts/"
PT = timezone(timedelta(hours=-8))
EPS = 1e-9


def mid(a, b):
    return (a + b) / 2.0 if b >= 0.30 - EPS else a


def state(a, b):
    if b < 0.30 - EPS:
        return "OS"
    w = a - b
    if w <= 0.05 + EPS:
        return "T5"
    if w <= 0.10 + EPS:
        return "W10"
    return "WX"


def pt_date(ts):
    return datetime.fromtimestamp(ts, PT).strftime("%Y-%m-%d")


def stat(rows):
    """rows: list of (y, p, game, date). Returns dict with hit-p in pp and clustered z."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    sy = sum(r[0] for r in rows); sp = sum(r[1] for r in rows)
    res = [r[0] - r[1] for r in rows]
    gs = collections.defaultdict(float); ds = collections.defaultdict(float)
    for r, e in zip(rows, res):
        gs[r[2]] += e; ds[r[3]] += e
    vg = sum(v * v for v in gs.values()); vd = sum(v * v for v in ds.values())
    tot = sum(res)
    out = {"n": n, "games": len(gs), "dates": len(ds), "hit": round(sy / n, 4), "p": round(sp / n, 4),
           "diff_pp": round(100 * tot / n, 2),
           "z_game": round(tot / math.sqrt(vg), 2) if vg > 0 else None,
           "z_date": round(tot / math.sqrt(vd), 2) if vd > 0 else None,
           "brier": round(sum((r[0] - r[1]) ** 2 for r in rows) / n, 5)}
    return out


LEDGER = []


def look(family, name, s):
    LEDGER.append({"family": family, "look": name, "n": s.get("n"), "diff_pp": s.get("diff_pp"),
                   "z_game": s.get("z_game")})
    return s


legs = [json.loads(l) for l in open(D + "paths681.jsonl")]
for L in legs:
    L["date"] = pt_date(L["tip"])
    q = L["q"]
    a1, b1 = q[-1][1], q[-1][2]
    L["m1"] = mid(a1, b1); L["st1"] = state(a1, b1); L["age1"] = (L["tip"] - q[-1][0]) / 60.0
    L["ever_os"] = any(state(x[1], x[2]) == "OS" for x in q)

scope = [L for L in legs if 0.80 - EPS <= L["m1"] <= 0.99 + EPS]
OUT = {}

# ---------------------------------------------------------------- A1: last-quote state anatomy
a1 = {}
for sp in ("nba", "nhl", "ncaab"):
    for st in ("T5", "W10", "WX", "OS"):
        rr = [(L["y"], L["m1"], L["g"], L["date"]) for L in scope if L["s"] == sp and L["st1"] == st]
        a1[sp + "|" + st] = look("A1_last_state", sp + "|" + st, stat(rr))
    # one-sided detail: last two-sided mid before the final one-sided run
    det = []
    for L in scope:
        if L["s"] != sp or L["st1"] != "OS":
            continue
        q = L["q"]; i = len(q) - 1
        while i >= 0 and state(q[i][1], q[i][2]) == "OS":
            i -= 1
        flip_t = q[i + 1][0]
        pre = q[i] if i >= 0 else None
        det.append(dict(l=L["l"], y=L["y"], sd=L["sd"], mk=L["mk"], g=L["g"], date=L["date"],
                        ask=q[-1][1], bid=q[-1][2], m_pre=None if pre is None else mid(pre[1], pre[2]),
                        st_pre=None if pre is None else state(pre[1], pre[2]),
                        flip_to_tip_min=round((L["tip"] - flip_t) / 60, 1),
                        pre_to_flip_min=None if pre is None else round((flip_t - pre[0]) / 60, 1),
                        os_quotes=len(q) - 1 - i, n=len(q)))
    OUT["A1_os_detail_" + sp] = det
    pre_rows = [(d["y"], d["m_pre"], d["g"], d["date"]) for d in det if d["m_pre"] is not None]
    a1[sp + "|OS_vs_prior_two_sided_mid"] = look("A1_last_state", sp + "|OS_vs_mpre", stat(pre_rows))
    a1[sp + "|OS_by_side"] = {s: stat([(d["y"], d["ask"], d["g"], d["date"]) for d in det if d["sd"] == s])
                             for s in ("yes", "no")}
    a1[sp + "|OS_never_two_sided"] = sum(1 for d in det if d["m_pre"] is None)
    ft = sorted(d["flip_to_tip_min"] for d in det)
    a1[sp + "|OS_flip_to_tip_min_quartiles"] = [ft[len(ft) // 4], ft[len(ft) // 2], ft[3 * len(ft) // 4]] if ft else None
    bids = sorted(d["bid"] for d in det)
    a1[sp + "|OS_bid_quartiles"] = [bids[len(bids) // 4], bids[len(bids) // 2], bids[3 * len(bids) // 4]] if bids else None
    # A2: recovered books (one-sided at some point, last quote two-sided tight)
    rr = [(L["y"], L["m1"], L["g"], L["date"]) for L in scope if L["s"] == sp and L["ever_os"] and L["st1"] == "T5"]
    a1[sp + "|recovered_T5"] = look("A2_recovered", sp, stat(rr))
OUT["A1"] = a1

# ---------------------------------------------------------------- A3: as-of horizon gate replay
a3 = {}
for H in (360, 180, 90, 30):
    for sp in ("nba", "nhl", "ncaab"):
        cells = collections.defaultdict(list); trans = collections.Counter()
        tr_out = collections.defaultdict(list)
        for L in legs:
            if L["s"] != sp:
                continue
            cut = L["tip"] - H * 60
            qs = [x for x in L["q"] if x[0] <= cut]
            if not qs:
                continue
            a, b = qs[-1][1], qs[-1][2]
            mH = mid(a, b)
            if not (0.80 - EPS <= mH <= 0.99 + EPS):
                continue
            stH = state(a, b); ageH = (cut - qs[-1][0]) / 60.0
            key = stH if stH != "T5" else ("T5_age>240" if ageH > 240 else "T5_age<=240")
            cells[key].append((L["y"], mH, L["g"], L["date"]))
            trans[(stH, L["st1"])] += 1
            tr_out[stH + "->" + L["st1"]].append((L["y"], mH, L["g"], L["date"]))
        a3["H%d|%s" % (H, sp)] = {
            "cells_vs_asof_mid": {k: look("A3_horizon", "H%d|%s|%s" % (H, sp, k), stat(v)) for k, v in sorted(cells.items())},
            "transition_counts": {"%s->%s" % k: v for k, v in sorted(trans.items())},
            "T5_then_OS_vs_asof_mid": stat(tr_out.get("T5->OS", [])),
            "OS_then_T5_vs_asof_mid": stat(tr_out.get("OS->T5", [])),
        }
OUT["A3"] = a3

# ---------------------------------------------------------------- A5: width re-check of quote-age gradients
def ageb(m):
    return "0-90" if m < 90 else ("90-240" if m < 240 else ("240-360" if m < 360 else ">360"))


a5 = {}
for L in scope:
    pass
grp = collections.defaultdict(list)
for L in scope:
    for wcls in ("ALL", "T5", "OS"):
        if wcls == "T5" and L["st1"] != "T5":
            continue
        if wcls == "OS" and L["st1"] != "OS":
            continue
        grp[(L["s"], L["mk"], wcls, ageb(L["age1"]))].append((L["y"], L["m1"], L["g"], L["date"]))
for k in sorted(grp):
    a5["|".join(k)] = look("A5_age_width", "|".join(k), stat(grp[k]))
OUT["A5"] = a5

# ---------------------------------------------------------------- A6: S637-2 robustness
def drift_bucket(dc):
    if dc <= -3 + EPS: return "<=-3"
    if dc < -1 - EPS: return "(-3,-1)"
    if dc <= 1 + EPS: return "[-1,1]"
    if dc < 3 - EPS: return "(1,3)"
    return ">=3"


a6 = {}
dr = []
for L in scope:
    q = L["q"]
    if L["age1"] > 90 or (q[-1][0] - q[0][0]) < 120 * 60:
        continue
    m0 = mid(q[0][1], q[0][2])
    dc = round(100 * (L["m1"] - m0), 1)
    tight_both = state(q[0][1], q[0][2]) == "T5" and L["st1"] == "T5"
    dr.append(dict(L=L, m0=m0, dc=dc, b=drift_bucket(dc), tight=tight_both))
for sp in ("nhl", "nba", "ncaab"):
    for side in ("no", "yes", "all"):
        for tflag in ("all_widths", "tight_both"):
            sub = [x for x in dr if x["L"]["s"] == sp and (side == "all" or x["L"]["sd"] == side)
                   and (tflag == "all_widths" or x["tight"])]
            c = [x for x in sub if x["b"] == "(-3,-1)"]
            if not c:
                continue
            key = "%s|%s|%s" % (sp, side, tflag)
            a6[key] = {
                "vs_last_mid": look("A6_s637_2", key, stat([(x["L"]["y"], x["L"]["m1"], x["L"]["g"], x["L"]["date"]) for x in c])),
                "vs_first_mid": stat([(x["L"]["y"], x["m0"], x["L"]["g"], x["L"]["date"]) for x in c]),
                "half_to_dec14": stat([(x["L"]["y"], x["L"]["m1"], x["L"]["g"], x["L"]["date"]) for x in c if x["L"]["date"] <= "2026-12-14"]),
                "half_after_dec14": stat([(x["L"]["y"], x["L"]["m1"], x["L"]["g"], x["L"]["date"]) for x in c if x["L"]["date"] > "2026-12-14"]),
                "band_80_85": stat([(x["L"]["y"], x["L"]["m1"], x["L"]["g"], x["L"]["date"]) for x in c if x["L"]["m1"] < 0.85]),
                "band_85_up": stat([(x["L"]["y"], x["L"]["m1"], x["L"]["g"], x["L"]["date"]) for x in c if x["L"]["m1"] >= 0.85]),
                "all_buckets_vs_last": {b: stat([(x["L"]["y"], x["L"]["m1"], x["L"]["g"], x["L"]["date"]) for x in sub if x["b"] == b])
                                        for b in ("<=-3", "(-3,-1)", "[-1,1]", "(1,3)", ">=3")},
            }
# walk-forward of the simple S637-2 rule (NHL NO, drift in (-3,-1)c -> use first mid), prior dates only for activation
nhl = sorted([x for x in dr if x["L"]["s"] == "nhl" and x["L"]["sd"] == "no"], key=lambda x: x["L"]["date"])
dates = sorted(set(x["L"]["date"] for x in nhl))
wf = []
for i, dd in enumerate(dates):
    prior = [x for x in nhl if x["L"]["date"] < dd and x["b"] == "(-3,-1)"]
    if len(set(x["L"]["date"] for x in prior)) < 3:
        continue
    gain = sum((x["L"]["y"] - x["L"]["m1"]) ** 2 - (x["L"]["y"] - x["m0"]) ** 2 for x in prior)
    on = gain > 0       # rule switched on only if it helped on prior dates
    for x in nhl:
        if x["L"]["date"] != dd:
            continue
        p = x["m0"] if (on and x["b"] == "(-3,-1)") else x["L"]["m1"]
        wf.append(((x["L"]["y"] - p) ** 2 - (x["L"]["y"] - x["L"]["m1"]) ** 2, x["L"]["g"], on and x["b"] == "(-3,-1)"))
gs = collections.defaultdict(float)
for d_, g, _ in wf:
    gs[g] += d_
tot = sum(d_ for d_, _, _ in wf); vg = sum(v * v for v in gs.values())
a6["wf_rule_first_mid_nhl_no"] = {"legs_scored": len(wf), "legs_switched": sum(1 for w in wf if w[2]),
                                  "dates": len(set(x["L"]["date"] for x in nhl)) ,
                                  "mean_dBrier": round(tot / max(1, len(wf)), 6),
                                  "z_game": round(tot / math.sqrt(vg), 2) if vg > 0 else None}
LEDGER.append({"family": "A6_s637_2", "look": "wf_rule", "n": len(wf), "z_game": a6["wf_rule_first_mid_nhl_no"]["z_game"]})
OUT["A6"] = a6

# ---------------------------------------------------------------- A4: NBA ESPN news join for one-sided books
def norm(s):
    s = (s or "").lower()
    s = re.sub(r"[^a-z ]", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(s.split())


ev = [json.loads(l) for l in open(R + "CLA-114_scripts/ev.jsonl")]
ev = [e for e in ev if e.get("ty") != "clr"]
for e in ev:
    e["ts"] = e["d"] if e.get("d") else e.get("tseen")
cov_dates = collections.Counter(pt_date(e["tip"]) for e in ev if e.get("tip"))
by_game_name = collections.defaultdict(list); by_game = collections.defaultdict(list)
for e in ev:
    by_game_name[(str(e["g"]), norm(e["nm"]))].append(e)
    by_game[str(e["g"])].append(e)
covered = set(k for k, v in cov_dates.items() if v >= 5)
a4 = {"covered_dates": sorted(covered)}
nba_scope = [L for L in scope if L["s"] == "nba" and L["date"] in covered]
rows = collections.defaultdict(list)
for L in nba_scope:
    q = L["q"]
    if L["st1"] == "OS":
        i = len(q) - 1
        while i >= 0 and state(q[i][1], q[i][2]) == "OS":
            i -= 1
        tref = q[i + 1][0]
    else:
        tref = q[-1][0]
    own = [e for e in by_game_name.get((str(L["g"]), norm(L["pl"])), []) if e["ts"] and tref - 180 * 60 <= e["ts"] <= tref + 60 * 60]
    mates = [e for e in by_game.get(str(L["g"]), []) if e["ts"] and norm(e["nm"]) != norm(L["pl"]) and
             tref - 180 * 60 <= e["ts"] <= tref + 60 * 60 and (e.get("b10") or 0) >= 20]
    own_any = [e for e in by_game_name.get((str(L["g"]), norm(L["pl"])), [])]
    k = L["st1"]
    rows[k].append(dict(y=L["y"], sd=L["sd"], own=bool(own), mate=bool(mates), own_any=bool(own_any),
                        own_min=(own_any[-1].get("min") if own_any else None)))
for k, v in rows.items():
    n = len(v)
    a4[k] = {"n": n, "own_event_in_window": sum(r["own"] for r in v), "own_event_any_time": sum(r["own_any"] for r in v),
             "teammate20_event_in_window": sum(r["mate"] for r in v),
             "own_event_and_zero_min": sum(1 for r in v if r["own_any"] and r["own_min"] == 0),
             "hit_own_any": round(sum(r["y"] for r in v if r["own_any"]) / max(1, sum(r["own_any"] for r in v)), 3),
             "hit_no_own": round(sum(r["y"] for r in v if not r["own_any"]) / max(1, sum(not r["own_any"] for r in v)), 3)}
OUT["A4"] = a4

# ---------------------------------------------------------------- A7: placed legs by book state at placement
MON = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
res = {}
for line in open("/workspace/master-betting/research/forward_tracker/results.jsonl"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get("status") == "finalized" and r.get("result") in ("yes", "no"):
        res[r["ticker"]] = r["result"]


def leg_date(tk):
    p = tk.split("-")
    if len(p) < 2:
        return None
    m = re.match(r"(\d\d)([A-Z]{3})(\d\d)", p[1])
    if not m or m.group(2) not in MON:
        return None
    return "20%s-%02d-%s" % (m.group(1), MON[m.group(2)], m.group(3))


a7c = collections.Counter(); a7r = collections.defaultdict(list); placers = collections.Counter()
seen = set()
for line in open("/workspace/master-betting/data/real_kalshi_combos.jsonl"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if not r.get("placed") or not isinstance(r.get("legs"), list):
        continue
    plc = (r.get("placer") or "unknown").split("/")[-1]
    for lg in r["legs"]:
        if not isinstance(lg, dict):
            continue
        tk = lg.get("ticker") or lg.get("market_ticker")
        a, b = lg.get("side_ask"), lg.get("side_bid")
        if tk is None or a is None or b is None:
            a7c[("no_quote_fields", plc)] += 1
            continue
        dt = leg_date(tk)
        if dt is None or dt >= "2026-12-27":
            a7c[("dec27plus_or_undated", plc)] += 1
            continue
        sd = lg.get("side") or "yes"
        key = (r.get("ticket_id") or r.get("ticket"), tk, sd)
        if key in seen:
            continue
        seen.add(key)
        st = state(float(a), float(b)); a7c[(st, plc)] += 1; placers[plc] += 1
        if tk in res:
            y = 1 if res[tk] == sd else 0
            a7r[st].append((y, mid(float(a), float(b)), tk.split("-")[1] if "-" in tk else tk, dt))
OUT["A7"] = {"counts_by_state_placer": {"%s|%s" % k: v for k, v in sorted(a7c.items())},
             "graded_vs_anchor_by_state": {k: look("A7_placed", k, stat(v)) for k, v in a7r.items()},
             "placers": dict(placers)}

OUT["ledger"] = LEDGER
json.dump(OUT, open(D + "res681.json", "w"), indent=1, default=str)

# ---------------------------------------------------------------- summary print
def short(s):
    if not s or not s.get("n"):
        return "n=0"
    return "n=%d g=%d hit=%.3f p=%.3f d=%+.2f zg=%s zd=%s B=%.5f" % (s["n"], s["games"], s["hit"], s["p"], s["diff_pp"], s["z_game"], s["z_date"], s["brier"])


print("== A1/A2")
for k, v in a1.items():
    print(k, short(v) if isinstance(v, dict) and "n" in v else v)
print("== A3")
for k, v in a3.items():
    print(k, v["transition_counts"])
    for c, s in v["cells_vs_asof_mid"].items():
        print("   ", c, short(s))
    print("    T5->OS", short(v["T5_then_OS_vs_asof_mid"]), "| OS->T5", short(v["OS_then_T5_vs_asof_mid"]))
print("== A4", json.dumps(a4))
print("== A6")
for k, v in a6.items():
    if k.startswith("wf"):
        print(k, v); continue
    print(k, "last:", short(v["vs_last_mid"]), "| first:", short(v["vs_first_mid"]))
    print("    h1", short(v["half_to_dec14"]), "| h2", short(v["half_after_dec14"]))
    print("    80-85", short(v["band_80_85"]), "| 85+", short(v["band_85_up"]))
print("== A7", json.dumps(OUT["A7"]["counts_by_state_placer"]))
for k, v in OUT["A7"]["graded_vs_anchor_by_state"].items():
    print("  ", k, short(v))
print("ledger looks:", len(LEDGER))
