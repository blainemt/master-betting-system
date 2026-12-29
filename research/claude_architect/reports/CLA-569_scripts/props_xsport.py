#!/usr/bin/env python3
"""CLA-569 T2 + T3: EXT-001 (median vs mean centring, side-specific tails) and
EXT-002 (per-stat decay half-lives) transferred to player props in NBA, NCAAB, NHL, NFL.

Inputs (JSONL extracts from earlier briefs; no database is opened):
  CLA-053_scripts/box_rows.jsonl       NBA 2026-27 player boxes
  CLA-069_scripts/pbp_game_2027.jsonl  NCAAB 2026-27 player boxes (pl arrays)
  CLA-069_scripts/game_feats_2027.jsonl  NCAAB game dates
  CLA-068_scripts/games.jsonl          NHL 2026-27 skater boxes
  CLA-066_scripts/pg.jsonl             NFL 2020-2025 weekly player rows
Every feature for game i uses only that player's games on strictly earlier dates.
Tune = first half of scoring dates, test = second half (chronological split).
Writes props_xsport.json.
"""
import json, math, os, collections, statistics

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
HL = [2, 5, 10, 20, 40, 80]
KS = [1.0, 1.5, 2.0]
MINPRIOR = 10


def jl(path):
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def Phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


# ---------- build per-sport player series: {sport: {player: [(date, {stat: val})...]}} ----------
def build():
    S = {}
    # NBA
    nba = collections.defaultdict(list)
    for r in jl(os.path.join(R, "CLA-053_scripts/box_rows.jsonl")):
        if r.get("min") is None or r["min"] <= 0:
            continue
        nba[r["k"]].append((r["dte"][:10], {"min": r["min"], "pts": r["pts"], "reb": r["reb"],
                                             "ast": r["ast"], "tpm": r["tpm"]}))
    S["nba"] = nba
    # NCAAB
    day = {}
    for r in jl(os.path.join(R, "CLA-069_scripts/game_feats_2027.jsonl")):
        day[str(r["id"])] = r["day"]
    cbb = collections.defaultdict(list)
    for r in jl(os.path.join(R, "CLA-069_scripts/pbp_game_2027.jsonl")):
        d = day.get(str(r["id"]))
        if d is None:
            continue
        for tid, rows in (r.get("pl") or {}).items():
            for a in rows:
                pid, st, mn, pts, reb, ast = a[0], a[1], a[2], a[3], a[4], a[5]
                if mn is None or mn <= 0:
                    continue
                cbb[pid].append((d, {"min": mn, "pts": pts, "reb": reb, "ast": ast}))
    S["ncaab"] = cbb
    # NHL (no TOI on disk in this extract)
    nhl = collections.defaultdict(list)
    for g in jl(os.path.join(R, "CLA-068_scripts/games.jsonl")):
        if g.get("d", "") < "2026-10-01":  # drop preseason
            continue
        for p in g.get("P", []):
            nhl[p["p"]].append((g["d"], {"sog": p["s"], "pts": p["g"] + p["a"]}))
    S["nhl"] = nhl
    # NFL (regular + post; pseudo-date = season*100 + week for ordering)
    nfl = collections.defaultdict(list)
    for r in jl(os.path.join(R, "CLA-066_scripts/pg.jsonl")):
        w = r["w"] + (30 if r.get("st") == "POST" else 0)
        d = f"{r['s']}-{w:02d}"
        nfl[r["pid"]].append((d, {"pos": r.get("pos"), "tgt": r["tgt"], "rec": r["rec"], "recy": r["recy"],
                                  "car": r["car"], "ry": r["ry"], "att": r["att"], "py": r["py"]}))
    S["nfl"] = nfl
    for s in S:
        for k in S[s]:
            S[s][k].sort(key=lambda x: x[0])
    return S


# eligibility of a prior window for a stat: a "prop-like" player (has a real line)
ELIG = {
    ("nba", "pts"): lambda pm: pm["min"] >= 20 and pm["pts"] >= 8,
    ("nba", "reb"): lambda pm: pm["min"] >= 20 and pm["reb"] >= 3,
    ("nba", "ast"): lambda pm: pm["min"] >= 20 and pm["ast"] >= 2,
    ("nba", "tpm"): lambda pm: pm["min"] >= 20 and pm["tpm"] >= 1,
    ("ncaab", "pts"): lambda pm: pm["min"] >= 22 and pm["pts"] >= 8,
    ("ncaab", "reb"): lambda pm: pm["min"] >= 22 and pm["reb"] >= 4,
    ("ncaab", "ast"): lambda pm: pm["min"] >= 22 and pm["ast"] >= 2,
    ("nhl", "sog"): lambda pm: pm["sog"] >= 1.5,
    ("nhl", "pts"): lambda pm: pm["pts"] >= 0.4,
    ("nfl", "recy"): lambda pm: pm["tgt"] >= 4,
    ("nfl", "rec"): lambda pm: pm["tgt"] >= 4,
    ("nfl", "ry"): lambda pm: pm["car"] >= 8,
    ("nfl", "py"): lambda pm: pm["att"] >= 20,
}
# composite decomposition: stat = volume x rate (volume stat, rate denominator)
COMPOSITE = {
    ("nba", "pts"): "min", ("nba", "reb"): "min", ("nba", "ast"): "min", ("nba", "tpm"): "min",
    ("ncaab", "pts"): "min", ("ncaab", "reb"): "min", ("ncaab", "ast"): "min",
    ("nfl", "recy"): "tgt", ("nfl", "rec"): "tgt", ("nfl", "ry"): "car", ("nfl", "py"): "att",
}
WIN = {"nba": 20, "ncaab": 15, "nhl": 20, "nfl": 16}


def ewma(vals, h):
    # vals oldest -> newest
    n = len(vals)
    w = [0.5 ** ((n - 1 - i) / h) for i in range(n)]
    sw = sum(w)
    return sum(a * b for a, b in zip(w, vals)) / sw


def clustered_mean(pairs):
    """pairs: list of (cluster, value) -> mean, se"""
    by = collections.defaultdict(list)
    for c, v in pairs:
        by[c].append(v)
    n = sum(len(v) for v in by.values())
    if n == 0:
        return None, None, 0
    mu = sum(sum(v) for v in by.values()) / n
    G = len(by)
    if G < 2:
        return mu, None, n
    s = sum((sum(v) - mu * len(v)) ** 2 for v in by.values())
    return mu, math.sqrt(G / (G - 1) * s) / n, n


def main():
    S = build()
    rows = []  # one per (sport, stat, player-game)
    for (sport, stat), elig in ELIG.items():
        vol = COMPOSITE.get((sport, stat))
        for pid, ser in S[sport].items():
            if sport == "nfl":
                pos_ok = {"recy": ("WR", "TE", "RB"), "rec": ("WR", "TE", "RB"), "ry": ("RB", "QB", "WR"),
                          "py": ("QB",)}[stat]
            for i in range(MINPRIOR, len(ser)):
                d, cur = ser[i]
                if sport == "nfl" and cur.get("pos") not in pos_ok:
                    continue
                prior = [x for x in ser[:i] if x[0] < d]
                if len(prior) < MINPRIOR:
                    continue
                win = prior[-WIN[sport]:]
                pm = {k: statistics.fmean([x[1][k] for x in win]) for k in win[-1][1] if k != "pos"}
                if not elig(pm):
                    continue
                vals = [x[1][stat] for x in win]
                M = statistics.median(vals)
                mu = statistics.fmean(vals)
                sd = statistics.pstdev(vals)
                if sd <= 0:
                    continue
                full = [x[1][stat] for x in prior[-80:]]
                proj = {h: ewma(full, h) for h in HL}
                comp = {}
                if vol:
                    fv = [x[1][vol] for x in prior[-80:]]
                    for hv in HL:
                        ev = ewma(fv, hv)
                        for hr in HL:
                            num = ewma(full, hr)
                            den = ewma(fv, hr)
                            comp[(hv, hr)] = ev * (num / den) if den > 0 else ev * 0
                rows.append({"s": sport, "st": stat, "d": d, "y": cur[stat], "M": M, "mu": mu, "sd": sd,
                             "proj": proj, "comp": comp})

    out = {"n_rows": collections.Counter(f"{r['s']}:{r['st']}" for r in rows)}
    # ---------- T2: centring and side-specific tails ----------
    t2 = {}
    for key in sorted({(r["s"], r["st"]) for r in rows}):
        rr = [r for r in rows if (r["s"], r["st"]) == key]
        dates = sorted({r["d"] for r in rr})
        cut = dates[len(dates) // 2]
        tune = [r for r in rr if r["d"] < cut]
        test = [r for r in rr if r["d"] >= cut]
        rec = {"n": len(rr), "n_test": len(test), "players": None,
               "mean_minus_median_sd": round(statistics.fmean([(r["mu"] - r["M"]) / r["sd"] for r in rr]), 3),
               "p_over_median": round(sum(r["y"] > r["M"] for r in rr) / len(rr), 4),
               "p_under_median": round(sum(r["y"] < r["M"] for r in rr) / len(rr), 4),
               "p_at_or_over_mean": round(sum(r["y"] >= r["mu"] for r in rr) / len(rr), 4)}
        for k in KS:
            fl = lambda r: 1 if r["y"] > r["M"] - k * r["sd"] else 0   # YES floor hit
            ce = lambda r: 1 if r["y"] < r["M"] + k * r["sd"] else 0   # NO ceiling hit
            # empirical on all, and halves
            def hr(sub, f):
                return sum(f(r) for r in sub) / len(sub) if sub else None
            # predictions for test rows
            tf, tc = hr(tune, fl), hr(tune, ce)
            pairs = collections.defaultdict(list)
            for r in test:
                for side, f, ptab in (("floor", fl, tf), ("ceil", ce, tc)):
                    y = f(r)
                    p_sym = Phi(k)
                    if side == "floor":
                        p_mu = Phi((r["mu"] - (r["M"] - k * r["sd"])) / r["sd"])
                    else:
                        p_mu = Phi(((r["M"] + k * r["sd"]) - r["mu"]) / r["sd"])
                    pairs["tab_vs_sym"].append((r["d"], (ptab - y) ** 2 - (p_sym - y) ** 2))
                    pairs["mu_vs_sym"].append((r["d"], (p_mu - y) ** 2 - (p_sym - y) ** 2))
                    pairs["tab_vs_mu"].append((r["d"], (ptab - y) ** 2 - (p_mu - y) ** 2))
            rk = {"floor_hit": round(hr(rr, fl), 4), "ceil_hit": round(hr(rr, ce), 4),
                  "floor_hit_tune": round(tf, 4), "floor_hit_test": round(hr(test, fl), 4),
                  "ceil_hit_tune": round(tc, 4), "ceil_hit_test": round(hr(test, ce), 4),
                  "normal_sym": round(Phi(k), 4)}
            for nm, pr in pairs.items():
                mu_, se_, n_ = clustered_mean(pr)
                rk[nm] = [mu_, se_, n_]
            rec[f"k{k}"] = rk
        t2[f"{key[0]}:{key[1]}"] = rec
    out["T2_centring_tails"] = t2

    # ---------- T3: half-lives ----------
    t3 = {}
    for key in sorted({(r["s"], r["st"]) for r in rows}):
        rr = [r for r in rows if (r["s"], r["st"]) == key]
        dates = sorted({r["d"] for r in rr})
        cut = dates[len(dates) // 2]
        tune = [r for r in rr if r["d"] < cut]
        test = [r for r in rr if r["d"] >= cut]
        mse = lambda sub, f: sum((f(r) - r["y"]) ** 2 for r in sub) / len(sub)
        direct_tune = {h: mse(tune, lambda r, h=h: r["proj"][h]) for h in HL}
        hbest = min(direct_tune, key=direct_tune.get)
        rec = {"direct_mse_tune": {h: round(v, 3) for h, v in direct_tune.items()}, "h_direct_best": hbest}
        base = 10
        pr = [(r["d"], (r["proj"][hbest] - r["y"]) ** 2 - (r["proj"][base] - r["y"]) ** 2) for r in test]
        mu_, se_, n_ = clustered_mean(pr)
        rec["test_direct_best_minus_h10"] = [mu_, se_, n_]
        rec["test_mse_h10"] = round(mse(test, lambda r: r["proj"][base]), 3)
        if rr[0]["comp"]:
            ct = {hh: mse(tune, lambda r, hh=hh: r["comp"][hh]) for hh in rr[0]["comp"]}
            cb = min(ct, key=ct.get)
            rec["comp_best_tune"] = {"h_volume": cb[0], "h_rate": cb[1], "mse": round(ct[cb], 3)}
            pr2 = [(r["d"], (r["comp"][cb] - r["y"]) ** 2 - (r["proj"][base] - r["y"]) ** 2) for r in test]
            pr3 = [(r["d"], (r["comp"][cb] - r["y"]) ** 2 - (r["proj"][hbest] - r["y"]) ** 2) for r in test]
            rec["test_comp_minus_h10"] = list(clustered_mean(pr2))
            rec["test_comp_minus_direct_best"] = list(clustered_mean(pr3))
        t3[f"{key[0]}:{key[1]}"] = rec
    out["T3_halflives"] = t3
    out["n_rows"] = dict(out["n_rows"])
    with open(os.path.join(HERE, "props_xsport.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)


if __name__ == "__main__":
    main()
