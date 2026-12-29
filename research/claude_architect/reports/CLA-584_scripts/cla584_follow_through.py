#!/usr/bin/env python3
"""CLA-584 follow-through on CLA-543 (cross-sport booster-leg counts).

Reads only JSONL extracts under research/claude_architect/reports/ (no database, no network).
Reuses the CLA-543 game loaders and walk-forward leg builder (imported read-only).
Holdout: every game / ticket leg dated 2026-12-27 or later is dropped.

Tests
  T1  rung-grid same-game coupling surface (total family x margin family), all six sports,
      chronological halves (fit on first half of dates, check on second half)
  T2  NHL walk-forward team-strength favourite proxy: favourite/underdog margin NO coupling with
      tail-total NO; does a rating-gap bucket beat the class rate on Brier (walk-forward)?
  T3  mechanism: winner/loser scoring in joint misses (MLB, NHL, NFL, NBA, NCAAB);
      NHL empty-net-goal counterfactual (2024-25 seasons, eng_x)
  T4  real Kalshi tickets (CLA-305 ticket_legs_rung.jsonl, <= Dec 26): same-game total + margin pairs
  T5  recency-weighted fallback rung table vs expanding (NFL, MLB, NHL multi-season; NBA/NCAAB in-season)
  T6  capacity replay of the MLB/NHL "one team-level booster per game" preference
  T7  Dabble 16-leg slips: NHL vs NBA booster-grade legs by chronological half
  T8  coupling_v2 rung-specific lookup + walk-forward ticket check (prototype in cla584_coupling_v2.py)
Run: python3 -I cla584_follow_through.py   -> results_584.json
"""
import json, math, os, random, sys, statistics as st
from collections import defaultdict, deque

sys.dont_write_bytecode = True  # never leave __pycache__ in sibling briefs' folders

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(R, "CLA-543_scripts"))
import cla543_cross_sport_counts as C  # noqa: E402  (read-only import; main() is guarded)

HOLDOUT = "2026-12-27"
SPORTS = ["NBA", "NCAAB", "NFL", "NCAAF", "MLB", "NHL"]
LOADERS = {"NBA": C.games_nba, "NCAAB": C.games_ncaab, "NFL": C.games_nfl, "NCAAF": C.games_ncaaf,
           "MLB": C.games_mlb, "NHL": C.games_nhl}
OUT = {}


def rd(path):
    with open(os.path.join(R, path)) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def resid(p, y):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return (y - p) / math.sqrt(p * (1 - p))


# ------------------------------------------------------------------ build legs per sport
GAMES, LEGS = {}, {}
for sp in SPORTS:
    g, l = C.build_legs(sp, list(LOADERS[sp]()))
    GAMES[sp] = g
    LEGS[sp] = l


def date_split(dates):
    ds = sorted(set(dates))
    return ds[len(ds) // 2]


# ------------------------------------------------------------------ T1 rung-grid coupling
def pair_stats(rows):
    """rows: list of (pa, ya, pb, yb, d). Joint misses vs independence, phi-like residual corr."""
    n = len(rows)
    if n == 0:
        return dict(n=0)
    both = sum(1 for pa, ya, pb, yb, d in rows if ya == 0 and yb == 0)
    exp = sum((1 - pa) * (1 - pb) for pa, ya, pb, yb, d in rows)
    rho = sum(resid(pa, ya) * resid(pb, yb) for pa, ya, pb, yb, d in rows) / n
    z = (both - exp) / math.sqrt(exp) if exp > 0 else None
    return dict(n=n, both=both, exp=round(exp, 2), ratio=round(both / exp, 2) if exp else None,
                z=round(z, 2) if z is not None else None, rho=round(rho, 4))


def t1_grid(sp, lo=0.80, hi=0.99):
    idx = defaultdict(dict)
    for r in LEGS[sp]:
        idx[r["g"]][(r["c"], r["k"])] = r
    split = date_split([r["d"] for r in LEGS[sp]])
    tr = sorted({(r["c"], r["k"]) for r in LEGS[sp] if r["f"] == "T"})
    mr = sorted({(r["c"], r["k"]) for r in LEGS[sp] if r["f"] == "M"})
    cells = []
    for a in tr:
        for b in mr:
            rows_a, rows_b = [], []
            for g, m in idx.items():
                if a in m and b in m:
                    x, y = m[a], m[b]
                    if lo <= x["p"] <= hi and lo <= y["p"] <= hi:
                        row = (x["p"], x["y"], y["p"], y["y"], x["d"])
                        (rows_a if x["d"] < split else rows_b).append(row)
            if len(rows_a) + len(rows_b) < 100:
                continue
            allr = rows_a + rows_b
            pa_mean = st.mean(r[0] for r in allr); pb_mean = st.mean(r[2] for r in allr)
            cells.append(dict(a="%s%d" % a, b="%s%d" % b, pa=round(pa_mean, 3), pb=round(pb_mean, 3),
                              all=pair_stats(allr), h1=pair_stats(rows_a), h2=pair_stats(rows_b)))
    return dict(split_date=split, cells=cells)


OUT["T1"] = {sp: t1_grid(sp) for sp in SPORTS}


# ------------------------------------------------------------------ T2 NHL favourite proxy
def nhl_ratings():
    """Walk-forward goal-differential rating. Predictions for a date use only earlier dates.
    pred_home_margin = r[h] - r[a] + hfa. Update after each date: r += K * err; season carry 0.6."""
    rows = list(rd("CLA-084_scripts/feat.jsonl"))
    rows = [r for r in rows if r["d"] < HOLDOUT]
    rows.sort(key=lambda r: (r["d"], r["gid"]))
    rate = defaultdict(float)
    hfa_s, hfa_n = 0.0, 0
    K = 0.06
    cur_season = None
    by_date = defaultdict(list)
    for r in rows:
        by_date[r["d"]].append(r)
    out = []
    for d in sorted(by_date):
        day = by_date[d]
        s = day[0]["s"]
        if s != cur_season:
            for t in rate:
                rate[t] *= 0.6
            cur_season = s
        hfa = hfa_s / hfa_n if hfa_n else 0.15
        for r in day:
            pred = rate[r["h"]] - rate[r["a"]] + hfa
            hm = r["hg"] - r["ag"]
            out.append(dict(d=d, g=str(r["gid"]), s=s, pred=pred, hm=hm, tot=r["tot"],
                            eng=r.get("eng_x"), so=r["so"], ot=r["ot"]))
        for r in day:
            pred = rate[r["h"]] - rate[r["a"]] + hfa
            err = (r["hg"] - r["ag"]) - pred
            rate[r["h"]] += K * err
            rate[r["a"]] -= K * err
            hfa_s += r["hg"] - r["ag"]; hfa_n += 1
    return out


def t2():
    G = nhl_ratings()
    # favourite margin fm (positive = favourite won by fm)
    for g in G:
        fav_home = g["pred"] >= 0
        g["fm"] = g["hm"] if fav_home else -g["hm"]
        g["gap"] = abs(g["pred"])
    # walk-forward rates: class rate (expanding) and gap-bucket rate (expanding), by date
    classes = {"FAVN%d" % k: (lambda g, k=k: int(g["fm"] < k)) for k in (3, 4, 5)}
    classes.update({"DOGN%d" % k: (lambda g, k=k: int(-g["fm"] < k)) for k in (3, 4, 5)})
    classes.update({"TA%d" % k: (lambda g, k=k: int(g["tot"] <= k)) for k in (8, 9, 10)})
    # bucket edges fixed from the first 1,000 games' gap distribution (training only)
    first = sorted(g["gap"] for g in G[:1000])
    edges = [first[len(first) // 3], first[2 * len(first) // 3]]

    def bucket(gap):
        return 0 if gap < edges[0] else (1 if gap < edges[1] else 2)

    hits = defaultdict(int); n = defaultdict(int)
    by_date = defaultdict(list)
    for g in G:
        by_date[g["d"]].append(g)
    seen = 0
    legs = []
    for d in sorted(by_date):
        day = by_date[d]
        if seen >= 1000:
            for g in day:
                b = bucket(g["gap"])
                for c, f in classes.items():
                    pc = (hits[(c, None)] + 1) / (n[(c, None)] + 2)
                    pb = (hits[(c, b)] + 1) / (n[(c, b)] + 2)
                    legs.append(dict(d=d, g=g["g"], s=g["s"], c=c, b=b, pc=pc, pb=pb, y=f(g)))
        for g in day:
            b = bucket(g["gap"])
            for c, f in classes.items():
                y = f(g)
                hits[(c, None)] += y; n[(c, None)] += 1
                hits[(c, b)] += y; n[(c, b)] += 1
        seen += len(day)
    # Brier: class rate vs bucket rate, per class, legs with pc in [0.80, 0.99]
    brier = {}
    for c in classes:
        rs = [r for r in legs if r["c"] == c and 0.80 <= r["pc"] <= 0.99]
        if len(rs) < 200:
            continue
        diffs = defaultdict(float); cnt = defaultdict(int)
        for r in rs:
            diffs[r["d"]] += (r["y"] - r["pb"]) ** 2 - (r["y"] - r["pc"]) ** 2
            cnt[r["d"]] += 1
        N = len(rs); m = sum(diffs.values()) / N
        G_ = len(diffs)
        se = math.sqrt(sum((diffs[d] - m * cnt[d]) ** 2 for d in diffs) * G_ / (G_ - 1)) / N
        byb = {}
        for b in (0, 1, 2):
            rb = [r for r in rs if r["b"] == b]
            if rb:
                byb[b] = dict(n=len(rb), hit=round(st.mean(r["y"] for r in rb), 4),
                              pc=round(st.mean(r["pc"] for r in rb), 4), pb=round(st.mean(r["pb"] for r in rb), 4))
        brier[c] = dict(n=N, brier_class=round(sum((r["y"] - r["pc"]) ** 2 for r in rs) / N, 5),
                        brier_bucket=round(sum((r["y"] - r["pb"]) ** 2 for r in rs) / N, 5),
                        diff=round(m, 6), se=round(se, 6), z=round(m / se, 2) if se else None, by_bucket=byb)
    # coupling: TA_k with FAVN_j / DOGN_j on the same game, class-rate p
    idx = defaultdict(dict)
    for r in legs:
        idx[r["g"]][r["c"]] = r
    split = date_split([r["d"] for r in legs])
    coup = []
    for a in ("TA8", "TA9", "TA10"):
        for b in ("FAVN3", "FAVN4", "FAVN5", "DOGN3", "DOGN4"):
            ra, rb = [], []
            for g, m in idx.items():
                if a in m and b in m:
                    x, y = m[a], m[b]
                    if 0.80 <= x["pc"] <= 0.99 and 0.80 <= y["pc"] <= 0.99:
                        row = (x["pc"], x["y"], y["pc"], y["y"], x["d"])
                        (ra if x["d"] < split else rb).append(row)
            if len(ra) + len(rb) >= 100:
                coup.append(dict(a=a, b=b, all=pair_stats(ra + rb), h1=pair_stats(ra), h2=pair_stats(rb)))
    # favourite accuracy of the proxy
    dec = [g for g in G[1000:] if g["hm"] != 0]
    fav_win = st.mean(1 if g["fm"] > 0 else 0 for g in dec)
    return dict(edges=[round(e, 3) for e in edges], fav_win_rate=round(fav_win, 4), n_games=len(G),
                brier=brier, coupling=coup, split_date=split)


OUT["T2"] = t2()


# ------------------------------------------------------------------ T3 mechanism
def t3():
    res = {}
    # generic: for each sport, the CLA-543 headline pair (nearest-0.92 rungs) -> winner/loser points
    heads = {"MLB": ("TN", 6, "FA", 7), "NFL": ("TN", 17, "FN", 17), "NBA": ("TN", 20, "FN", 18),
             "NCAAB": ("TN", 20, "FN", 18), "NHL": ("TA", 9, None, 4)}
    for sp, (ca, ka, cb, kb) in heads.items():
        gs = [g for g in GAMES[sp]]
        rows = []
        for g in gs:
            if sp == "NHL":
                m = abs(g["hm"])
                a_miss = int(not C.outcome(g, ca, ka))
                b_miss = int(m >= kb)
            else:
                if g.get("line") is None or (cb == "FN" and g.get("fs") is None):
                    continue
                m = abs(g["fm"])
                a_miss = int(not C.outcome(g, ca, ka))
                b_miss = int(not C.outcome(g, cb, kb))
            w = (g["tot"] + m) / 2.0; lo_ = (g["tot"] - m) / 2.0
            rows.append((a_miss, b_miss, w, lo_, g.get("line")))
        n = len(rows)
        pa = st.mean(r[0] for r in rows); pb = st.mean(r[1] for r in rows)
        both = [r for r in rows if r[0] and r[1]]
        bmiss = [r for r in rows if r[1]]
        cond = (len(both) / len(bmiss)) if bmiss else None
        res[sp] = dict(pair="%s%d+%s%s" % (ca, ka, cb or "ABS", kb), n=n, p_total_miss=round(pa, 4),
                       p_margin_miss=round(pb, 4), p_total_miss_given_margin_miss=round(cond, 4) if cond is not None else None,
                       lift=round(cond / pa, 2) if cond and pa else None,
                       loser_pts_all=round(st.mean(r[3] for r in rows), 2),
                       loser_pts_blowout=round(st.mean(r[3] for r in bmiss), 2) if bmiss else None,
                       winner_pts_all=round(st.mean(r[2] for r in rows), 2),
                       winner_pts_blowout=round(st.mean(r[2] for r in bmiss), 2) if bmiss else None,
                       both=len(both), n_blowout=len(bmiss))
    # NHL empty-net counterfactual (eng_x available 2024, 2025 seasons)
    rows = [r for r in rd("CLA-084_scripts/feat.jsonl") if r["d"] < HOLDOUT and r.get("eng_x") is not None]
    out = {}
    for label, adj in (("actual", 0), ("eng_removed", 1)):
        for kt, km in ((9, 4), (8, 4), (9, 3), (10, 5)):
            tm = bm = bb = 0
            n = len(rows)
            for r in rows:
                e = r["eng_x"] if adj else 0
                tot = r["tot"] - e
                m = abs(r["hg"] - r["ag"]) - e
                a = tot > kt; b = m >= km
                tm += a; bm += b; bb += a and b
            exp = tm * bm / n
            out["%s_TA%d_M%d" % (label, kt, km)] = dict(n=n, total_miss=tm, margin_miss=bm, both=bb,
                                                     indep=round(exp, 1), ratio=round(bb / exp, 2) if exp else None)
    engs = [r["eng_x"] for r in rows]
    out["eng_rate"] = dict(games=len(rows), games_with_eng=sum(1 for e in engs if e > 0),
                           mean_eng=round(st.mean(engs), 3))
    # share of NHL 4+ margins that need an ENG to reach 4
    big = [r for r in rows if abs(r["hg"] - r["ag"]) >= 4]
    out["margin4_needing_eng"] = dict(n=len(big), with_eng=sum(1 for r in big if abs(r["hg"] - r["ag"]) - r["eng_x"] < 4))
    over9 = [r for r in rows if r["tot"] >= 10]
    out["over9_needing_eng"] = dict(n=len(over9), with_eng=sum(1 for r in over9 if r["tot"] - r["eng_x"] < 10))
    res["NHL_ENG"] = out
    return res


OUT["T3"] = t3()


# ------------------------------------------------------------------ T4 real Kalshi tickets
def t4():
    legs = [r for r in rd("CLA-305_scripts/ticket_legs_rung.jsonl") if r["ld"] < HOLDOUT]
    core = {"nba", "nfl", "nhl", "cbb", "cfb", "mlb"}
    tickets = defaultdict(list)
    for r in legs:
        tickets[r["tk"]].append(r)

    def fam(r):
        if r.get("prop"):
            return None
        ser = r["m"].split("-")[0]
        if "PROT" in ser or "TEAMTOTAL" in ser or "1H" in ser or "1Q" in ser or "2H" in ser:
            return None
        if ser.endswith("TOTAL"):
            return "T"
        if ser.endswith("SPREAD") or ser.endswith("GAME"):
            return "M"
        return None

    pairs = []
    ticket_rows = []
    for tk, ls in tickets.items():
        if any(r["sp"] not in core for r in ls):
            continue
        by_g = defaultdict(list)
        for r in ls:
            f = fam(r)
            if f:
                by_g[(r["sp"], r["m"].split("-")[1])].append((f, r))
        has_pair = False
        for (sp, g), xs in by_g.items():
            T = [r for f, r in xs if f == "T"]; M = [r for f, r in xs if f == "M"]
            T = [r for r in T if r.get("a") is not None and r.get("y") in (0, 1)]
            M = [r for r in M if r.get("a") is not None and r.get("y") in (0, 1)]
            if T and M:
                has_pair = True
                a, b = T[0], M[0]
                ser_b = b["m"].split("-")[0]
                kind = "T%s+%s%s" % (a["s"].upper()[0], "SP" if ser_b.endswith("SPREAD") else "ML", b["s"].upper()[0])
                pairs.append(dict(tk=tk, ld=a["ld"], sp=sp, g=g, kind=kind, ma=a["m"], mb=b["m"],
                                  aa=a["a"], ab=b["a"], ya=a["y"], yb=b["y"]))
        ys = [r["y"] for r in ls if r.get("y") in (0, 1)]
        ticket_rows.append(dict(tk=tk, n=len(ls), misses=sum(1 - y for y in ys), pair=has_pair,
                                sp=sorted({r["sp"] for r in ls}), ld=ls[0]["ld"]))
    # summarise by sport x kind, ticket level and unique pair level
    summ = defaultdict(lambda: dict(tickets=0, both=0, exp=0.0, a_miss=0, b_miss=0))
    uniq = {}
    for p in pairs:
        key = p["sp"] + "|" + p["kind"]
        s = summ[key]
        s["tickets"] += 1
        s["both"] += int(p["ya"] == 0 and p["yb"] == 0)
        s["exp"] += (1 - p["aa"]) * (1 - p["ab"])
        s["a_miss"] += int(p["ya"] == 0); s["b_miss"] += int(p["yb"] == 0)
        uniq[(p["sp"], p["kind"], p["ma"], p["mb"])] = p
    usumm = defaultdict(lambda: dict(pairs=0, both=0, exp=0.0, dates=set(), games=set()))
    for (sp, kind, ma, mb), p in uniq.items():
        s = usumm[sp + "|" + kind]
        s["pairs"] += 1; s["both"] += int(p["ya"] == 0 and p["yb"] == 0)
        s["exp"] += (1 - p["aa"]) * (1 - p["ab"]); s["dates"].add(p["ld"]); s["games"].add(p["g"])
    usumm = {k: dict(pairs=v["pairs"], both=v["both"], exp=round(v["exp"], 2), dates=len(v["dates"]),
                     games=len(v["games"])) for k, v in usumm.items()}
    summ = {k: dict(v, exp=round(v["exp"], 2)) for k, v in summ.items()}
    # ticket outcome: P(<=1 miss) for tickets with vs without a same-game T+M pair, by sport set containing nhl
    def tsum(rows):
        if not rows:
            return dict(n=0)
        return dict(n=len(rows), le1=round(st.mean(1 if r["misses"] <= 1 else 0 for r in rows), 4),
                    clean=round(st.mean(1 if r["misses"] == 0 else 0 for r in rows), 4),
                    mean_legs=round(st.mean(r["n"] for r in rows), 2))
    tk_out = {}
    for sp in ("nhl", "nba", "nfl", "cbb", "cfb"):
        w = [r for r in ticket_rows if sp in r["sp"]]
        tk_out[sp] = dict(with_pair=tsum([r for r in w if r["pair"]]), without=tsum([r for r in w if not r["pair"]]))
    return dict(n_tickets=len(tickets), pair_rows=len(pairs), by_kind_ticket=summ, by_kind_unique=usumm,
                ticket_outcomes=tk_out)


OUT["T4"] = t4()


# ------------------------------------------------------------------ T5 recency-weighted fallback table
def t5(sp, halflives, windows, band=(0.85, 0.98)):
    games = sorted([g for g in GAMES[sp]], key=lambda g: (g["d"], str(g["g"])))
    rungs = [(c, k) for c, ks in C.RUNGS[sp].items() for k in ks]
    est = ["E"] + ["X%d" % h for h in halflives] + ["R%d" % w for w in windows]
    hits = defaultdict(int); n = defaultdict(int)
    xs = {(h, rk): [0.0, 0.0] for h in halflives for rk in rungs}
    win = {(w, rk): deque(maxlen=w) for w in windows for rk in rungs}
    by_date = defaultdict(list)
    for g in games:
        by_date[g["d"]].append(g)
    seen = 0
    rows = []
    for d in sorted(by_date):
        day = by_date[d]
        if seen >= C.MIN_TRAIN[sp]:
            for g in day:
                for rk in rungs:
                    pe = (hits[rk] + 1) / (n[rk] + 2)
                    if not (band[0] <= pe <= band[1]):
                        continue
                    ps = {"E": pe}
                    for h in halflives:
                        s, w_ = xs[(h, rk)]
                        ps["X%d" % h] = (s + 1) / (w_ + 2)
                    for w in windows:
                        q = win[(w, rk)]
                        ps["R%d" % w] = (sum(q) + 1) / (len(q) + 2)
                    rows.append((d, g["season"], C.outcome(g, *rk), ps))
        for g in day:
            for rk in rungs:
                y = C.outcome(g, *rk)
                hits[rk] += y; n[rk] += 1
                for h in halflives:
                    dec = 0.5 ** (1.0 / h)
                    v = xs[(h, rk)]
                    v[0] = v[0] * dec + y; v[1] = v[1] * dec + 1
                for w in windows:
                    win[(w, rk)].append(y)
        seen += len(day)
    out = {}
    N = len(rows)
    for e in est:
        b = sum((y - ps[e]) ** 2 for d, s, y, ps in rows) / N
        hit = sum(y for d, s, y, ps in rows) / N; pm = sum(ps[e] for d, s, y, ps in rows) / N
        res = dict(brier=round(b, 6), hit_minus_p_pp=round(100 * (hit - pm), 2))
        if e != "E":
            dd = defaultdict(float); cnt = defaultdict(int)
            seas = defaultdict(float)
            for d, s, y, ps in rows:
                v = (y - ps[e]) ** 2 - (y - ps["E"]) ** 2
                dd[d] += v; cnt[d] += 1; seas[s] += v
            m = sum(dd.values()) / N; G_ = len(dd)
            se = math.sqrt(sum((dd[x] - m * cnt[x]) ** 2 for x in dd) * G_ / (G_ - 1)) / N
            res.update(diff_vs_E=round(m, 7), se=round(se, 7), z=round(m / se, 2) if se else None,
                       seasons_better=sum(1 for v in seas.values() if v < 0), seasons=len(seas))
        out[e] = res
    # by-season hit - p for E (drift check)
    bys = defaultdict(list)
    for d, s, y, ps in rows:
        bys[s].append((y, ps["E"]))
    drift = {str(s): round(100 * (st.mean(y for y, p in v) - st.mean(p for y, p in v)), 2) for s, v in sorted(bys.items())}
    return dict(rows=N, estimators=out, drift_E_by_season=drift)


OUT["T5"] = {
    "NFL": t5("NFL", [272, 544, 1088], [544, 1088]),
    "MLB": t5("MLB", [600, 1200, 2400], [1200, 2400]),
    "NHL": t5("NHL", [650, 1300, 2600], [1300, 2600]),
    "NBA": t5("NBA", [100], [150]),
    "NCAAB": t5("NCAAB", [400], [800]),
}


# ------------------------------------------------------------------ T6 capacity replay
def t6():
    res = {}
    for sp in SPORTS:
        gpd = defaultdict(set)
        for g in GAMES[sp]:
            gpd[g["d"]].add(str(g["g"]))
        counts = [len(v) for d, v in gpd.items()]
        if sp == "MLB":
            counts = [len(v) for d, v in gpd.items() if d.startswith("2025")]
        elif sp in ("NBA", "NHL", "NFL", "NCAAB", "NCAAF"):
            counts = [len(v) for d, v in gpd.items() if d.startswith("2026-12")]
        cell = {}
        for W in (10, 20, 40):
            for b in (1, 2, 3):
                need = W * b
                fit2 = sum(1 for c in counts if c * 2 * 2 >= need) / len(counts)
                fit1 = sum(1 for c in counts if c * 1 * 2 >= need) / len(counts)
                cell["W%d_b%d" % (W, b)] = dict(two_units=round(fit2, 3), one_unit=round(fit1, 3))
        res[sp] = dict(slates=len(counts), median_games=st.median(counts), fit=cell)
    # real NHL / NBA / NFL waves: how many same-game T+M pairs, and how many free games had no team-level leg
    legs = [r for r in rd("CLA-305_scripts/ticket_legs_rung.jsonl") if r["ld"] < HOLDOUT]
    waves = defaultdict(list)
    for r in legs:
        waves[(r["ld"], r["wv"], r["sp"])].append(r)
    real = defaultdict(lambda: dict(waves=0, waves_with_pair=0, pair_games=0, free_games=0, waves_bite=0))
    for (ld, wv, sp), ls in waves.items():
        if sp not in ("nhl", "nba", "nfl", "cbb"):
            continue
        games = {r["m"].split("-")[1] for r in ls}
        fam = defaultdict(set)
        for r in ls:
            ser = r["m"].split("-")[0]
            if r.get("prop") or "PROT" in ser or "TEAMTOTAL" in ser or "1H" in ser or "1Q" in ser:
                continue
            if ser.endswith("TOTAL"):
                fam[r["m"].split("-")[1]].add("T")
            elif ser.endswith("SPREAD") or ser.endswith("GAME"):
                fam[r["m"].split("-")[1]].add("M")
        pg = sum(1 for g, f in fam.items() if f == {"T", "M"})
        free = sum(1 for g in games if g not in fam)
        s = real[sp]
        s["waves"] += 1; s["waves_with_pair"] += int(pg > 0); s["pair_games"] += pg; s["free_games"] += free
        s["waves_bite"] += int(pg > free)
    res["real_waves"] = dict(real)
    return res


OUT["T6"] = t6()


# ------------------------------------------------------------------ T7 Dabble
def t7():
    slips = [s for s in rd("CLA-111_scripts/wf_slips.jsonl") if (s.get("date") or "9999") < HOLDOUT and len(s.get("legs") or []) == 16]
    legs = []
    for s in slips:
        for l in s["legs"]:
            if l.get("y") in (0, 1) and l.get("pl") is not None:
                legs.append(dict(d=s["date"], lg=l.get("lg"), p=l["pl"], y=l["y"], slip=s["slip"]))
    split = date_split([l["d"] for l in legs]) if legs else None
    out = {}
    for lg in ("nhl", "nba", "nfl"):
        for half, f in (("h1", lambda l: l["d"] < split), ("h2", lambda l: l["d"] >= split)):
            for lo_ in (0.0, 0.70):
                rs = [l for l in legs if l["lg"] == lg and f(l) and l["p"] >= lo_]
                if rs:
                    out["%s_%s_p%.2f" % (lg, half, lo_)] = dict(
                        n=len(rs), dates=len({l["d"] for l in rs}), hit=round(st.mean(l["y"] for l in rs), 4),
                        p=round(st.mean(l["p"] for l in rs), 4),
                        brier=round(st.mean((l["y"] - l["p"]) ** 2 for l in rs), 4))
    # slip level: share of booster-grade (p>=0.70) legs vs hits
    sl = defaultdict(list)
    for l in legs:
        sl[l["slip"]].append(l)
    srows = []
    for k, ls in sl.items():
        if len(ls) < 14:
            continue
        srows.append(dict(n70=sum(1 for l in ls if l["p"] >= 0.70), nhl=sum(1 for l in ls if l["lg"] == "nhl"),
                          hits=sum(l["y"] for l in ls), exp=sum(l["p"] for l in ls), n=len(ls)))
    groups = {}
    for name, f in (("nhl_0-5", lambda r: r["nhl"] <= 5), ("nhl_6-10", lambda r: 6 <= r["nhl"] <= 10),
                    ("nhl_11+", lambda r: r["nhl"] >= 11)):
        rs = [r for r in srows if f(r)]
        if rs:
            groups[name] = dict(slips=len(rs), hits=round(st.mean(r["hits"] for r in rs), 2),
                                exp=round(st.mean(r["exp"] for r in rs), 2),
                                n70=round(st.mean(r["n70"] for r in rs), 2),
                                ge13=sum(1 for r in rs if r["hits"] >= 13))
    return dict(split=split, legs=len(legs), slips=len(srows), by_league=out, slip_groups=groups)


OUT["T7"] = t7()

with open(os.path.join(HERE, "results_584.json"), "w") as f:
    json.dump(OUT, f, indent=1, default=list)
print("wrote results_584.json")
