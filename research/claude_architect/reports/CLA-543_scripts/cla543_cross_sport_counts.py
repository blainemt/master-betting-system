#!/usr/bin/env python3
"""CLA-543 cross-sport transfer of booster-leg counts.

Reads only JSONL extracts written by earlier briefs under
research/claude_architect/reports/ (no database, no network).
Holdout: every game dated 2026-12-27 or later is dropped on load.

Outputs (beside this script):
  legs_<sport>.jsonl      one row per game x class x rung, walk-forward p and outcome y
  results.json            every table quoted in the CLA-543 report
Run:  python3 -I cla543_cross_sport_counts.py  (from any directory)
"""
import json, math, os, random, statistics as st
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)  # research/claude_architect/reports
HOLDOUT = "2026-12-27"


def rd(path):
    with open(os.path.join(R, path)) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


# ---------------------------------------------------------------- game tables
# Each game: sport, d (slate date), g (id), season, line (closing total or None),
# tot (final total), fs (favourite spread magnitude or None), fm (favourite margin),
# hm (home margin, used for NHL), absolute (True when no closing line exists)

def games_nba():
    for r in rd("CLA-085_scripts/nba_feat.jsonl"):
        yield dict(sport="NBA", d=r["d"], g=r["id"], season=2027, line=r["ou"], tot=r["total"],
                   fs=r["fs"], fm=r["fm"])


def games_ncaab():
    for r in rd("CLA-061_scripts/feat.jsonl"):
        if r.get("ou") is None or r.get("sp") is None:
            continue
        yield dict(sport="NCAAB", d=r["day"], g=r["id"], season=2027, line=r["ou"], tot=r["tot"],
                   fs=abs(r["sp"]), fm=r["fm"])


def games_nfl():
    for r in rd("CLA-086_scripts/nfl_raw.jsonl"):
        sp = r["sp"]
        hm = r["hs"] - r["as"]
        fm = hm if sp >= 0 else -hm
        yield dict(sport="NFL", d=r["d"], g=r["g"], season=r["s"], line=r["tl"], tot=r["hs"] + r["as"],
                   fs=abs(sp), fm=fm)


def games_ncaaf():
    for r in rd("CLA-062_scripts/gx.jsonl"):
        if r.get("t") is None or r.get("s") is None or r.get("tp") is None:
            continue
        s = r["s"]
        fm = r["hm"] if s <= 0 else -r["hm"]
        yield dict(sport="NCAAF", d=r["d"], g=r["e"], season=2026, line=r["t"], tot=r["tp"],
                   fs=abs(s), fm=fm)


def games_mlb():
    for r in rd("CLA-086_scripts/mlb_wx_clean.jsonl"):
        if r.get("tl") is None or r.get("mlc") is None:
            continue
        fm = r["m"] if r["mlc"] >= 0.5 else -r["m"]
        yield dict(sport="MLB", d=r["d"], g=r["pk"], season=r["y"], line=r["tl"], tot=r["tot"],
                   fs=None, fm=fm)


def games_nhl():
    for r in rd("CLA-084_scripts/feat.jsonl"):
        yield dict(sport="NHL", d=r["d"], g=r["gid"], season=r["s"], line=None, tot=r["tot"],
                   fs=None, fm=None, hm=r["hg"] - r["ag"])


# ---------------------------------------------------------------- classes
# family: T = game total unit, M = margin unit (spread + moneyline merged, CLA-305)
# class codes: TN NO Over (line + k); TY YES Over (line - k); FN NO favourite wins by more
# than (fs + k); DN NO underdog wins by k or more; absolute variants for MLB margins and NHL.
RUNGS = {
    "NBA":   {"TN": [12, 16, 20, 24], "TY": [12, 16, 20, 24], "FN": [10, 14, 18, 22], "DN": [6, 10, 14]},
    "NCAAB": {"TN": [12, 16, 20, 24], "TY": [12, 16, 20, 24], "FN": [10, 14, 18, 22], "DN": [6, 10, 14]},
    "NFL":   {"TN": [10, 14, 17, 21], "TY": [10, 14, 17],     "FN": [10, 14, 17, 21], "DN": [7, 10, 14]},
    "NCAAF": {"TN": [14, 17, 21, 24], "TY": [14, 17, 21],     "FN": [14, 17, 21, 24], "DN": [10, 14, 17]},
    "MLB":   {"TN": [3, 4, 5, 6],     "TY": [4, 5, 6],        "FA": [5, 6, 7],        "DN": [3, 4, 5]},
    "NHL":   {"TA": [8, 9, 10],       "YA": [2, 3],           "HN": [3, 4, 5],        "AN": [3, 4, 5]},
}
FAMILY = {"TN": "T", "TY": "T", "TA": "T", "YA": "T", "FN": "M", "DN": "M", "FA": "M", "HN": "M", "AN": "M"}


def outcome(g, c, k):
    """1 if the booster side wins. Thresholds follow Kalshi X.5 conventions."""
    if c == "TN":   # NO Over floor(line+k)+0.5
        return int(g["tot"] <= math.floor(g["line"] + k))
    if c == "TY":   # YES Over floor(line-k)+0.5
        return int(g["tot"] > math.floor(g["line"] - k))
    if c == "FN":   # NO favourite wins by floor(fs+k)+0.5 or more
        return int(g["fm"] <= math.floor(g["fs"] + k))
    if c == "DN":   # NO underdog wins by k or more
        return int(-g["fm"] < k)
    if c == "FA":   # MLB: NO favourite wins by k or more
        return int(g["fm"] < k)
    if c == "TA":   # NHL: NO Over k+0.5 goals
        return int(g["tot"] <= k)
    if c == "YA":   # NHL: YES Over k+0.5 goals
        return int(g["tot"] > k)
    if c == "HN":   # NHL: NO home wins by k or more
        return int(g["hm"] < k)
    if c == "AN":   # NHL: NO away wins by k or more
        return int(-g["hm"] < k)
    raise ValueError(c)


MIN_TRAIN = {"NBA": 100, "NCAAB": 300, "NCAAF": 80, "NFL": 500, "MLB": 1000, "NHL": 1000}


def build_legs(sport, games):
    """Walk-forward: p for a slate = (hits + 1) / (n + 2) over games on strictly earlier dates."""
    games = [g for g in games if g["d"] < HOLDOUT]
    games.sort(key=lambda g: (g["d"], str(g["g"])))
    hits = defaultdict(int); n = defaultdict(int); seen = 0
    legs = []
    by_date = defaultdict(list)
    for g in games:
        by_date[g["d"]].append(g)
    for d in sorted(by_date):
        day = by_date[d]
        if seen >= MIN_TRAIN[sport]:
            for g in day:
                for c, ks in RUNGS[sport].items():
                    for k in ks:
                        key = (c, k)
                        p = (hits[key] + 1) / (n[key] + 2)
                        legs.append(dict(sp=sport, d=d, g=str(g["g"]), s=g["season"], c=c, f=FAMILY[c],
                                         k=k, p=round(p, 5), y=outcome(g, c, k), ntr=n[key]))
        for g in day:
            for c, ks in RUNGS[sport].items():
                for k in ks:
                    hits[(c, k)] += outcome(g, c, k); n[(c, k)] += 1
        seen += len(day)
    return games, legs


# ---------------------------------------------------------------- statistics
def clustered_se(rows, val, key="d"):
    """SE of the mean of val over rows, clustered by key."""
    groups = defaultdict(list)
    for r in rows:
        groups[r[key]].append(val(r))
    N = sum(len(v) for v in groups.values())
    if N == 0 or len(groups) < 2:
        return float("nan")
    m = sum(sum(v) for v in groups.values()) / N
    s2 = sum((sum(x - m for x in v)) ** 2 for v in groups.values())
    G = len(groups)
    return math.sqrt(s2 * G / (G - 1)) / N


def calib(rows):
    n = len(rows)
    if n == 0:
        return dict(n=0)
    hit = sum(r["y"] for r in rows) / n
    pm = sum(r["p"] for r in rows) / n
    brier = sum((r["y"] - r["p"]) ** 2 for r in rows) / n
    brier_base = None
    return dict(n=n, slates=len({r["d"] for r in rows}), games=len({r["g"] for r in rows}),
                hit=round(hit, 4), p=round(pm, 4), diff_pp=round(100 * (hit - pm), 2),
                se_pp=round(100 * clustered_se(rows, lambda r: r["y"] - r["p"]), 2),
                brier=round(brier, 5))


def resid(r):
    p = min(max(r["p"], 1e-4), 1 - 1e-4)
    return (r["y"] - p) / math.sqrt(p * (1 - p))


def pick_unit_rows(legs, target=0.92, lo=0.85, hi=0.98):
    """One row per game x class: the rung whose walk-forward p is nearest target within [lo, hi]."""
    by = defaultdict(list)
    for r in legs:
        if lo <= r["p"] <= hi:
            by[(r["g"], r["c"])].append(r)
    out = []
    for key, rs in by.items():
        out.append(min(rs, key=lambda r: (abs(r["p"] - target), -r["k"])))
    return out


def dispersion(rows):
    """Per-slate misses vs expected; D = sum (m-e)^2 / sum var; mean within-slate cross-game residual corr."""
    by = defaultdict(list)
    for r in rows:
        by[r["d"]].append(r)
    num = den = 0.0
    pair_num = 0.0; pair_n = 0
    m_tot = e_tot = 0.0
    slate_stats = []
    for d, rs in by.items():
        m = sum(1 - r["y"] for r in rs); e = sum(1 - r["p"] for r in rs); v = sum(r["p"] * (1 - r["p"]) for r in rs)
        num += (m - e) ** 2; den += v; m_tot += m; e_tot += e
        z = [resid(r) for r in rs]
        s1 = sum(z); s2 = sum(x * x for x in z)
        pair_num += s1 * s1 - s2; pair_n += len(z) * (len(z) - 1)
        slate_stats.append((d, s1, s2, len(z)))
    rho = pair_num / pair_n if pair_n else float("nan")
    # slate bootstrap SE for rho
    rng = random.Random(543)
    boots = []
    for _ in range(400):
        smp = [slate_stats[rng.randrange(len(slate_stats))] for _ in slate_stats]
        pn = sum(s1 * s1 - s2 for _, s1, s2, _n in smp); pc = sum(nn * (nn - 1) for *_x, nn in smp)
        if pc:
            boots.append(pn / pc)
    se = st.pstdev(boots) if boots else float("nan")
    return dict(units=len(rows), slates=len(by), misses=int(m_tot), expected=round(e_tot, 1),
                z=round((m_tot - e_tot) / math.sqrt(den), 2) if den else None,
                D=round(num / den, 2) if den else None, rho_cross=round(rho, 4), rho_se=round(se, 4),
                units_per_slate_median=st.median([s[3] for s in slate_stats]))


def within_game(legs, c1, c2):
    """Residual correlation and joint misses between class c1 and c2 rungs (nearest 0.92) on one game."""
    u = pick_unit_rows(legs)
    a = {r["g"]: r for r in u if r["c"] == c1}
    b = {r["g"]: r for r in u if r["c"] == c2}
    pairs = [(a[g], b[g]) for g in a if g in b]
    if len(pairs) < 30:
        return dict(pairs=len(pairs))
    za = [resid(x) for x, _ in pairs]; zb = [resid(y) for _, y in pairs]
    n = len(pairs)
    rho = sum(x * y for x, y in zip(za, zb)) / n
    both = sum(1 for x, y in pairs if x["y"] == 0 and y["y"] == 0)
    exp = sum((1 - x["p"]) * (1 - y["p"]) for x, y in pairs)
    # cluster bootstrap by date
    byd = defaultdict(list)
    for (x, y), p1, p2 in zip(pairs, za, zb):
        byd[x["d"]].append(p1 * p2)
    keys = list(byd)
    rng = random.Random(5431)
    boots = []
    for _ in range(400):
        smp = [byd[keys[rng.randrange(len(keys))]] for _ in keys]
        tot = sum(len(s) for s in smp)
        boots.append(sum(sum(s) for s in smp) / tot)
    return dict(pairs=n, rho=round(rho, 3), rho_se=round(st.pstdev(boots), 3), both_miss=both,
                both_miss_indep=round(exp, 1), ratio=round(both / exp, 2) if exp else None,
                k1=round(st.mean(x["k"] for x, _ in pairs), 1), k2=round(st.mean(y["k"] for _, y in pairs), 1))


def poisson_binomial(ps):
    dist = [1.0]
    for p in ps:
        q = 1 - p
        nd = [0.0] * (len(dist) + 1)
        for i, v in enumerate(dist):
            nd[i] += v * p      # index = misses
            nd[i + 1] += v * q
        dist = nd
    return dist


def ticket_sim(legs, L, policy, n_per_slate=40, seed=0):
    """Random booster-only tickets from one slate.
    policy 'unit': at most one leg per (game, family); 'game': at most one leg per game."""
    u = pick_unit_rows(legs, target=0.92, lo=0.88, hi=0.97)
    by = defaultdict(list)
    for r in u:
        by[r["d"]].append(r)
    rng = random.Random(seed)
    out = []
    for d in sorted(by):
        rs = by[d]
        # collapse to one row per unit (game, family): keep the row nearest 0.92
        units = {}
        for r in rs:
            key = (r["g"], r["f"])
            if key not in units or abs(r["p"] - 0.92) < abs(units[key]["p"] - 0.92):
                units[key] = r
        pool = list(units.values())
        if policy == "game":
            games = {}
            for r in pool:
                games.setdefault(r["g"], []).append(r)
            if len(games) < L:
                continue
        elif len(pool) < L:
            continue
        for _ in range(n_per_slate):
            if policy == "game":
                gs = rng.sample(sorted(games), L)
                t = [rng.choice(games[g]) for g in gs]
            else:
                t = rng.sample(pool, L)
            dist = poisson_binomial([r["p"] for r in t])
            misses = sum(1 - r["y"] for r in t)
            out.append(dict(d=d, f_le1=dist[0] + dist[1], f_clean=dist[0], le1=int(misses <= 1),
                            clean=int(misses == 0), exp_miss=sum(1 - r["p"] for r in t), misses=misses,
                            same_game_pairs=L - len({r["g"] for r in t})))
    return out


def summarize_tickets(ts):
    if not ts:
        return dict(n=0)
    n = len(ts)
    return dict(n=n, slates=len({t["d"] for t in ts}),
                exp_miss=round(st.mean(t["exp_miss"] for t in ts), 3),
                misses=round(st.mean(t["misses"] for t in ts), 3),
                f_le1=round(st.mean(t["f_le1"] for t in ts), 4), le1=round(st.mean(t["le1"] for t in ts), 4),
                le1_se=round(clustered_se(ts, lambda t: t["le1"] - t["f_le1"]), 4),
                f_clean=round(st.mean(t["f_clean"] for t in ts), 4), clean=round(st.mean(t["clean"] for t in ts), 4),
                brier_le1=round(st.mean((t["le1"] - t["f_le1"]) ** 2 for t in ts), 5),
                same_game_pairs=round(st.mean(t["same_game_pairs"] for t in ts), 2))


def cross_sport_rho(all_units):
    """Mean residual correlation between unit rows of two different sports on the same date."""
    by = defaultdict(lambda: defaultdict(list))
    for r in all_units:
        by[r["d"]][r["sp"]].append(resid(r))
    num = 0.0; cnt = 0; dates = 0
    per_pair = defaultdict(lambda: [0.0, 0])
    for d, sp in by.items():
        if len(sp) < 2:
            continue
        dates += 1
        ks = sorted(sp)
        for i in range(len(ks)):
            for j in range(i + 1, len(ks)):
                a = sum(sp[ks[i]]); b = sum(sp[ks[j]])
                c = len(sp[ks[i]]) * len(sp[ks[j]])
                num += a * b; cnt += c
                per_pair[ks[i] + "-" + ks[j]][0] += a * b; per_pair[ks[i] + "-" + ks[j]][1] += c
    return dict(dates=dates, pairs=cnt, rho=round(num / cnt, 4) if cnt else None,
                by_pair={k: dict(pairs=v[1], rho=round(v[0] / v[1], 4)) for k, v in per_pair.items() if v[1] >= 500})


# ---------------------------------------------------------------- Kalshi placed legs (CLA-305 extract)
def kalshi_placed():
    seen = {}
    for r in rd("CLA-305_scripts/ticket_legs_rung.jsonl"):
        if r["ld"] >= HOLDOUT:
            continue
        key = (r["m"], r["s"])
        if key not in seen or r["ld"] < seen[key]["ld"]:
            seen[key] = r
    rows = list(seen.values())
    def cls(r):
        series = r["m"].split("-")[0]
        if r["prop"]:
            if r["s"] == "yes":
                return "PROT_FLOOR_YES" if r["prot"] else "STD_PROP_YES"
            return "PROP_CEILING_NO"
        if "TEAMTOTAL" in series:
            return "TEAM_TOTAL_" + r["s"].upper()
        if "TOTAL" in series:
            return "TAIL_TOTAL_NO" if r["s"] == "no" else "TOTAL_FLOOR_YES"
        if "SPREAD" in series or "WINMARGIN" in series:
            return "ALT_SPREAD_NO" if r["s"] == "no" else "SPREAD_YES"
        if "GAME" in series:
            return "MONEYLINE_" + r["s"].upper()
        return "OTHER_" + r["s"].upper()
    out = defaultdict(list)
    for r in rows:
        if r.get("a") is None or r.get("y") is None:
            continue
        if not (0.80 <= r["a"] <= 0.98):
            continue
        out[(r["sp"], cls(r))].append(dict(d=r["ld"], y=r["y"], p=r["a"], g=r["m"]))
    res = {}
    for (sp, c), rs in sorted(out.items()):
        if len(rs) >= 20:
            cb = calib(rs)
            cb["vs"] = "ask"
            res[sp + "|" + c] = cb
    return res


# ---------------------------------------------------------------- Dabble 16-leg slips (CLA-111 extract)
def dabble():
    by = defaultdict(list)
    for s in rd("CLA-111_scripts/wf_slips.jsonl"):
        if not s.get("date") or s["date"] >= HOLDOUT:
            continue
        for lg in s["legs"]:
            if lg.get("y") is None or lg.get("pl") is None:
                continue
            by[(lg.get("lg") or "?").upper()].append(dict(d=s["date"], y=lg["y"], p=lg["pl"], g=lg.get("ev") or s["slip"]))
    res = {}
    for sp, rs in sorted(by.items()):
        c = calib(rs)
        c["legs_p_ge_0.80"] = sum(1 for r in rs if r["p"] >= 0.80)
        c["legs_p_ge_0.70"] = sum(1 for r in rs if r["p"] >= 0.70)
        c["hit_p_ge_0.70"] = round(st.mean(r["y"] for r in rs if r["p"] >= 0.70), 4) if c["legs_p_ge_0.70"] else None
        res[sp] = c
    return res


# ---------------------------------------------------------------- main
def main():
    loaders = dict(NBA=games_nba, NCAAB=games_ncaab, NFL=games_nfl, NCAAF=games_ncaaf, MLB=games_mlb, NHL=games_nhl)
    out = dict(coverage={}, calibration={}, calibration_by_band={}, calibration_by_season={}, dispersion={},
               within_game={}, tickets={}, rung_rates={})
    all_units = []
    for sp, fn in loaders.items():
        games, legs = build_legs(sp, list(fn()))
        with open(os.path.join(HERE, "legs_%s.jsonl" % sp.lower()), "w") as f:
            for r in legs:
                f.write(json.dumps(r) + "\n")
        per_slate = defaultdict(int)
        for g in games:
            per_slate[g["d"]] += 1
        sl = sorted(per_slate.values())
        out["coverage"][sp] = dict(games=len(games), slates=len(per_slate), first=min(per_slate), last=max(per_slate),
                                   scored_legs=len(legs), scored_slates=len({r["d"] for r in legs}),
                                   games_per_slate_median=st.median(sl), p10=sl[len(sl) // 10], p90=sl[(9 * len(sl)) // 10])
        band = [r for r in legs if 0.85 <= r["p"] <= 0.98]
        out["calibration"][sp] = calib(band)
        out["calibration_by_band"][sp] = {b: calib([r for r in band if lo <= r["p"] < hi])
                                          for b, lo, hi in (("85-90", .85, .90), ("90-95", .90, .95), ("95-98", .95, .981))}
        out["calibration_by_season"][sp] = {str(s): calib([r for r in band if r["s"] == s]) for s in sorted({r["s"] for r in band})}
        # last-train rung rates (for the spec's lookup table)
        last = {}
        for r in legs:
            last[(r["c"], r["k"])] = r["p"]
        out["rung_rates"][sp] = {"%s%d" % ck: round(p, 4) for ck, p in sorted(last.items())}
        units = pick_unit_rows(legs)
        all_units += units
        out["dispersion"][sp] = {"all_units": dispersion(units)}
        for c in RUNGS[sp]:
            out["dispersion"][sp][c] = dispersion([r for r in units if r["c"] == c])
        fam = {"NHL": [("TA", "HN"), ("TA", "AN"), ("YA", "HN")], "MLB": [("TN", "FA"), ("TN", "DN"), ("TY", "FA")]}
        pairs = fam.get(sp, [("TN", "FN"), ("TN", "DN"), ("TY", "FN"), ("TY", "DN")])
        out["within_game"][sp] = {"%s~%s" % p: within_game(legs, *p) for p in pairs}
        out["tickets"][sp] = {}
        for L in (4, 6, 8):
            for pol in ("unit", "game"):
                out["tickets"][sp]["L%d_%s" % (L, pol)] = summarize_tickets(ticket_sim(legs, L, pol, seed=L))
    out["cross_sport"] = cross_sport_rho(all_units)
    out["kalshi_placed"] = kalshi_placed()
    out["dabble"] = dabble()
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)
    print(json.dumps(out["coverage"], indent=1))


if __name__ == "__main__":
    main()
