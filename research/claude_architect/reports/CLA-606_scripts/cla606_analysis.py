"""CLA-606 analysis: NBA-05 (opponent corner / above-the-break 3PA allowance) x sharp books, injury news, live state.

Read-only inputs (no database is opened):
  data/raw/nba_v2/summary/*.json                       ESPN summaries 2026-27 (box + play-by-play with coordinates)
  research/claude_architect/reports/CLA-142_scripts/feat142.jsonl   as-of player-game rows (strictly prior sums)
  research/claude_architect/reports/CLA-232_scripts/legs232.jsonl   tracked + placed Kalshi threes/points legs with lz
  research/claude_architect/reports/CLA-606_scripts/oa_threes.jsonl Odds API threes ladders (open/close), from extract_oddsapi_nba.py
Every row with slate date >= 2026-12-27 is dropped (sealed holdout).
Writes JSON tables beside this script and prints a compact summary.
"""
import glob, json, math, os, re, random
from collections import defaultdict

R = "/workspace/master-betting/research/claude_architect/reports"
OUT = os.path.join(R, "CLA-606_scripts")
SUMM = "/workspace/master-betting/data/raw/nba_v2/summary"
SEAL = "2026-12-27"
LG_CS = 0.276  # league corner share of non-heave threes (CLA-142)


def jl(p):
    with open(p) as f:
        return [json.loads(x) for x in f if x.strip()]


def nk(s):
    s = (s or "").lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", s)
    return re.sub(r"[^a-z]", "", s)


def sd_of(iso):
    # slate date = tip minus 10 h (UTC), the CLA-142 rule
    from datetime import datetime, timedelta
    t = datetime.strptime(iso[:16], "%Y-%m-%dT%H:%M") - timedelta(hours=10)
    return t.strftime("%Y-%m-%d")


def cl_mean(rows, f, key):
    """mean of f over rows with cluster-robust SE by key."""
    xs = [(f(r), key(r)) for r in rows]
    xs = [(v, k) for v, k in xs if v is not None]
    n = len(xs)
    if n == 0:
        return {"n": 0}
    m = sum(v for v, _ in xs) / n
    g = defaultdict(float)
    for v, k in xs:
        g[k] += v - m
    C = len(g)
    se = math.sqrt(sum(d * d for d in g.values()) * C / max(C - 1, 1)) / n if C > 1 else None
    return {"n": n, "C": C, "m": round(m, 4), "se": round(se, 4) if se else None,
            "z": round(m / se, 2) if se else None}


def brier(rows, pf):
    xs = [(pf(r) - r["hit"]) ** 2 for r in rows if pf(r) is not None]
    return round(sum(xs) / len(xs), 5) if xs else None


# ---------------------------------------------------------------- 1. halftime extract from play-by-play
def zone(y):
    if y is None or y > 33 or y < -8:
        return "h"
    return "c" if y <= 9 else "a"


def build_half():
    rows, games = [], {}
    for fp in sorted(glob.glob(os.path.join(SUMM, "*.json"))):
        try:
            d = json.load(open(fp))
        except Exception:
            continue
        comp = d.get("header", {}).get("competitions", [{}])[0]
        dt = comp.get("date")
        if not dt:
            continue
        sd = sd_of(dt)
        if sd >= SEAL:
            continue
        tmap = {c["team"]["id"]: c["team"]["abbreviation"] for c in comp.get("competitors", [])}
        ha = {c["team"]["id"]: c.get("homeAway") for c in comp.get("competitors", [])}
        plays = d.get("plays") or []
        if not plays:
            continue
        P = defaultdict(lambda: defaultdict(int))
        T = defaultdict(lambda: defaultdict(int))
        hs = as_ = None
        for p in plays:
            per = (p.get("period") or {}).get("number", 0)
            if per <= 2:
                hs, as_ = p.get("homeScore", hs), p.get("awayScore", as_)
            if not p.get("shootingPlay") or "Free Throw" in ((p.get("type") or {}).get("text") or ""):
                continue
            if p.get("pointsAttempted") != 3:
                continue
            z = zone((p.get("coordinate") or {}).get("y"))
            if z == "h":
                continue
            half = "1" if per <= 2 else "2"
            made = 1 if p.get("scoringPlay") else 0
            tid = (p.get("team") or {}).get("id")
            parts = p.get("participants") or []
            aid = parts[0]["athlete"]["id"] if parts and parts[0].get("athlete") else None
            if aid:
                P[aid][f"a{half}"] += 1; P[aid][f"m{half}"] += made; P[aid][f"z{z}{half}"] += 1  # zc1/za1 (fixed: key clash with a1)
                P[aid]["tid"] = tid
            if tid:
                T[tid][f"{z}a{half}"] += 1; T[tid][f"m{half}"] += made
        gid = d["header"]["id"]
        hsc = {tid: (hs if ha.get(tid) == "home" else as_) for tid in tmap}
        games[gid] = {"sd": sd, "teams": tmap, "ha": ha, "half_score": hsc, "T": {k: dict(v) for k, v in T.items()}}
        names = {}
        for tb in (d.get("boxscore") or {}).get("players", []):
            tid = tb["team"]["id"]
            for st in tb.get("statistics", [])[:1]:
                nm = st.get("names", [])
                for a in st.get("athletes", []):
                    if not a.get("stats"):
                        continue
                    s = dict(zip(nm, a["stats"]))
                    try:
                        mins = float(s.get("MIN", "0") or 0)
                    except ValueError:
                        mins = 0
                    tp = (s.get("3PT") or "0-0").split("-")
                    aid = a["athlete"]["id"]
                    q = P.get(aid, {})
                    opp = [t for t in tmap if t != tid][0]
                    rows.append({"g": gid, "sd": sd, "id": aid, "nm": a["athlete"]["displayName"], "nk": nk(a["athlete"]["displayName"]),
                                 "t": tmap[tid], "opp": tmap[opp], "min": mins, "tpm": int(tp[0] or 0), "tpa": int(tp[1] or 0),
                                 "a1": q.get("a1", 0), "m1": q.get("m1", 0), "a2": q.get("a2", 0), "m2": q.get("m2", 0),
                                 "c1": q.get("zc1", 0), "ab1": q.get("za1", 0),
                                 "lead_ht": (hsc.get(tid) or 0) - (hsc.get(opp) or 0)})
    return rows, games


# ---------------------------------------------------------------- 2. as-of zone index (re-implemented, flat and zone)
def zone_index(f):
    D, L, W = f["FO"]["D"], f["L"], f["W"]
    if not D or D.get("fga", 0) < 200 or not L or L.get("fga", 0) == 0:
        return None
    cs = (W["c3a"] + 20 * LG_CS) / (W["c3a"] + W["ab3a"] + 20)
    ic = (D["c3a"] / D["fga"]) / (L["c3a"] / L["fga"])
    ia = (D["ab3a"] / D["fga"]) / (L["ab3a"] / L["fga"])
    return {"lz": math.log(cs * ic + (1 - cs) * ia), "lfl": math.log((D["tpa"] / D["fga"]) / (L["tpa"] / L["fga"])),
            "cs": cs, "ic": ic, "ia": ia}


def zc(lz):
    if lz is None:
        return None
    return "HI" if lz >= 0.03 else ("LO" if lz <= -0.03 else "MID")


# ---------------------------------------------------------------- 3. Poisson helpers for live update
def pois_sf(mu, k):
    """P(X >= k) for Poisson(mu)."""
    if k <= 0:
        return 1.0
    s, t = 0.0, math.exp(-mu)
    for i in range(k):
        s += t
        t *= mu / (i + 1)
    return max(0.0, 1.0 - s)


def fit_pois(X, y, it=30, l2=1e-3):
    """Poisson GLM by Newton steps; X rows include intercept."""
    p = len(X[0]); b = [0.0] * p
    b[0] = math.log(max(sum(y) / len(y), 1e-6))
    for _ in range(it):
        g = [0.0] * p; H = [[0.0] * p for _ in range(p)]
        for xi, yi in zip(X, y):
            eta = sum(bj * xj for bj, xj in zip(b, xi)); mu = math.exp(min(eta, 20))
            for j in range(p):
                g[j] += (yi - mu) * xi[j]
                for k in range(p):
                    H[j][k] += mu * xi[j] * xi[k]
        for j in range(p):
            g[j] -= l2 * b[j]; H[j][j] += l2
        # solve H d = g
        A = [row[:] + [g[i]] for i, row in enumerate(H)]
        for c in range(p):
            piv = max(range(c, p), key=lambda r: abs(A[r][c])); A[c], A[piv] = A[piv], A[c]
            for r in range(p):
                if r != c and A[c][c] != 0:
                    fct = A[r][c] / A[c][c]
                    A[r] = [a - fct * bb for a, bb in zip(A[r], A[c])]
        d = [A[i][p] / A[i][i] for i in range(p)]
        b = [bj + dj for bj, dj in zip(b, d)]
        if max(abs(x) for x in d) < 1e-7:
            break
    return b


def main():
    res = {}
    half, games = build_half()
    feat = [r for r in jl(os.path.join(R, "CLA-142_scripts/feat142.jsonl")) if r.get("rt") == "pl" and r["sd"] < SEAL]
    F = {}
    for f in feat:
        zi = zone_index(f)
        if zi is None:
            continue
        W = f["W"]
        F[(f["g"], f["id"])] = {"lz": zi["lz"], "lfl": zi["lfl"], "cs": zi["cs"], "pmin": f["pmin"],
                                "r3": W["tpa"] / W["min"] if W["min"] else 0, "m3": W["tpm"] / max(W["tpa"], 1),
                                "tot": (f.get("ln") or {}).get("tot"), "n": f["n"]}
    # ---- 3a. live: second-half threes given first-half state, walk-forward by date
    H = []
    for h in half:
        a = F.get((h["g"], h["id"]))
        if a is None or h["min"] < 10:
            continue
        H.append({**h, **a})
    dates = sorted({h["sd"] for h in H})
    cut = dates[int(len(dates) * 0.6)]
    def X_of(h, use_lz, use_live):
        exp_half = max(h["r3"] * h["pmin"] / 2, 0.05)
        x = [1.0, math.log(exp_half), math.log(h["a1"] + 0.5), abs(h["lead_ht"]) / 10.0]
        if use_live:
            pass
        if use_lz:
            x.append(h["lz"])
        return x
    tr = [h for h in H if h["sd"] < cut]; te = [h for h in H if h["sd"] >= cut]
    live = {"n_train": len(tr), "n_test": len(te), "cut": cut, "dates": [dates[0], dates[-1]], "arms": {}}
    for arm, ul in (("live_base", False), ("live_plus_lz", True)):
        b = fit_pois([X_of(h, ul, True) for h in tr], [h["m2"] for h in tr])
        out = {"coef": [round(x, 4) for x in b]}
        for k in (1, 2, 3, 4):
            sc = []
            for h in te:
                need = k - h["m1"]
                mu = math.exp(sum(bj * xj for bj, xj in zip(b, X_of(h, ul, True))))
                p = pois_sf(mu, need)
                y = 1 if (h["m1"] + h["m2"]) >= k else 0
                sc.append((p, y, h["g"], need))
            alive = [s for s in sc if s[3] > 0]
            out[f"k{k}"] = {"n_alive": len(alive), "brier_alive": round(sum((p - y) ** 2 for p, y, _, _ in alive) / max(len(alive), 1), 5),
                            "mean_p": round(sum(p for p, _, _, _ in alive) / max(len(alive), 1), 4),
                            "hit": round(sum(y for _, y, _, _ in alive) / max(len(alive), 1), 4)}
        live["arms"][arm] = out
    # paired Brier difference with game-clustered SE (plus_lz minus base) on alive k=1,2 legs
    bb = fit_pois([X_of(h, False, True) for h in tr], [h["m2"] for h in tr])
    bl = fit_pois([X_of(h, True, True) for h in tr], [h["m2"] for h in tr])
    for k in (1, 2, 3):
        rows = []
        for h in te:
            need = k - h["m1"]
            if need <= 0:
                continue
            y = 1 if h["m1"] + h["m2"] >= k else 0
            p0 = pois_sf(math.exp(sum(a * b for a, b in zip(bb, X_of(h, False, True)))), need)
            p1 = pois_sf(math.exp(sum(a * b for a, b in zip(bl, X_of(h, True, True)))), need)
            rows.append({"d": (p1 - y) ** 2 - (p0 - y) ** 2, "g": h["g"]})
        live[f"dbrier_lz_k{k}"] = cl_mean(rows, lambda r: r["d"] * 1e4, lambda r: r["g"])
    # descriptive: 2H 3PA residual vs expectation by lz class and by first-half opponent allowance
    for h in H:
        h["res2"] = h["a2"] - h["r3"] * h["pmin"] / 2
        h["zc"] = zc(h["lz"])
    live["res2_by_lz"] = {c: cl_mean([h for h in H if h["zc"] == c], lambda r: r["res2"], lambda r: r["g"]) for c in ("LO", "MID", "HI")}
    live["res1_by_lz"] = {c: cl_mean([h for h in H if h["zc"] == c], lambda r: r["a1"] - r["r3"] * r["pmin"] / 2, lambda r: r["g"]) for c in ("LO", "MID", "HI")}
    # first-half opponent allowance (team-level 1H 3PA allowed by the opponent, relative to its as-of norm) -> 2H player 3PA
    # proxy: player's own team 1H 3PA above/below the team's mean 1H 3PA across games on disk (in-sample normaliser, descriptive only)
    tm1 = defaultdict(list)
    for gid, g in games.items():
        for tid, ab in g["teams"].items():
            T = g["T"].get(tid, {})
            tm1[ab].append(T.get("ca1", 0) + T.get("aa1", 0))
    tm1m = {k: sum(v) / len(v) for k, v in tm1.items()}
    for h in H:
        g = games[h["g"]]; tid = [t for t, a in g["teams"].items() if a == h["t"]][0]
        T = g["T"].get(tid, {})
        h["team1"] = (T.get("ca1", 0) + T.get("aa1", 0)) - tm1m[h["t"]]
    live["res2_by_team1"] = {lab: cl_mean([h for h in H if fn(h["team1"])], lambda r: r["res2"], lambda r: r["g"])
                             for lab, fn in (("team1H_low<=-3", lambda x: x <= -3), ("mid", lambda x: -3 < x < 3), ("team1H_high>=3", lambda x: x >= 3))}
    # live NO-ceiling and YES-floor cells: final >= k given 1H makes, by lz class (all player-games, model-free)
    cells = {}
    for k in (2, 3, 4):
        for m1 in range(0, k):
            for c in ("LO", "MID", "HI"):
                rr = [h for h in H if h["m1"] == m1 and h["zc"] == c and h["r3"] * h["pmin"] >= 3]
                if len(rr) >= 30:
                    cells[f"k{k}_m1{m1}_{c}"] = {"n": len(rr), "p_reach": round(sum(1 for h in rr if h["tpm"] >= k) / len(rr), 4)}
    live["cells_vol3plus"] = cells
    res["live"] = live
    json.dump(H[:0], open(os.devnull, "w"))
    with open(os.path.join(OUT, "half606.jsonl"), "w") as f:
        for h in H:
            f.write(json.dumps({k: h[k] for k in ("g", "sd", "id", "nm", "t", "opp", "min", "tpm", "tpa", "a1", "m1", "a2", "m2", "c1", "lead_ht", "lz", "lfl", "cs", "r3", "pmin")}) + "\n")

    # ---- 3b. legs: tracked + placed threes legs, joined to book ladders and to injury/absence context
    legs = [l for l in jl(os.path.join(R, "CLA-232_scripts/legs232.jsonl")) if l["ser"].startswith("KXNBA3PT") and l["sd"] < SEAL]
    for l in legs:
        if l["src"] == "trk":
            l["mid"] = (l["ask"] + l["bid"]) / 2 if l.get("ask") is not None and l.get("bid") is not None else None
            l["ok"] = l["mid"] is not None and (l["ask"] - l["bid"]) < 0.05 and l["st"] == "OK"
        else:
            l["mid"] = l.get("ask")
            l["ok"] = l["mid"] is not None and l["st"] == "OK"
        l["nk"] = nk(l["nm"])
    legs = [l for l in legs if l["ok"]]
    oa = jl(os.path.join(OUT, "oa_threes.jsonl"))
    B = {}
    for o in oa:
        c = o.get("close") or {}
        op = o.get("open") or {}
        ct = c.get("ct") or op.get("ct")
        if not ct:
            continue
        B[(sd_of(ct), nk(o["pl"]))] = {"lad": c.get("lad") or {}, "nbk": c.get("nbk"), "line_c": c.get("line"), "pmain_c": c.get("p_over_main"),
                                       "line_o": op.get("line"), "pmain_o": op.get("p_over_main"), "mlu": c.get("mlu_max")}
    oa_dates = sorted({k[0] for k in B})
    J = []
    for l in legs:
        b = B.get((l["sd"], l["nk"]))
        if not b:
            continue
        pk = b["lad"].get(str(l["k"]))
        if pk is None:
            continue
        pb = pk if l["side"] == "yes" else 1 - pk
        mv = None
        if b["line_o"] is not None and b["line_c"] is not None and b["pmain_o"] is not None and b["pmain_c"] is not None:
            if b["line_o"] == b["line_c"]:
                mv = b["pmain_c"] - b["pmain_o"]
            else:
                mv = 0.15 * (1 if b["line_c"] > b["line_o"] else -1)  # a half-point line move ~ 15 pp at the main line
        mv_leg = None if mv is None else (mv if l["side"] == "yes" else -mv)
        J.append({**l, "pb": pb, "nbk": b["nbk"], "mv_leg": mv_leg})
    res["join"] = {"legs_ok": len(legs), "legs_in_oa_dates": sum(1 for l in legs if l["sd"] in oa_dates), "joined": len(J), "oa_dates": [oa_dates[0], oa_dates[-1]] if oa_dates else None,
                   "by_src": {s: sum(1 for j in J if j["src"] == s) for s in ("trk", "plc")}}
    sharp = {}
    for nm, sel in (("all", lambda j: True), ("trk", lambda j: j["src"] == "trk"), ("plc", lambda j: j["src"] == "plc"),
                    ("p85", lambda j: j["mid"] >= 0.85), ("yes_p85", lambda j: j["side"] == "yes" and j["mid"] >= 0.85),
                    ("no_p85", lambda j: j["side"] == "no" and j["mid"] >= 0.85), ("p90", lambda j: j["mid"] >= 0.90)):
        rr = [j for j in J if sel(j)]
        if not rr:
            continue
        sharp[nm] = {"n": len(rr), "hit": round(sum(j["hit"] for j in rr) / len(rr), 4), "mid": round(sum(j["mid"] for j in rr) / len(rr), 4),
                     "book": round(sum(j["pb"] for j in rr) / len(rr), 4),
                     "brier_mid": brier(rr, lambda j: j["mid"]), "brier_book": brier(rr, lambda j: j["pb"]),
                     "brier_blend": brier(rr, lambda j: 0.5 * j["mid"] + 0.5 * j["pb"]),
                     "dB_book_minus_mid_x1e4": cl_mean(rr, lambda j: ((j["pb"] - j["hit"]) ** 2 - (j["mid"] - j["hit"]) ** 2) * 1e4, lambda j: j["sd"]),
                     "hit_minus_mid": cl_mean(rr, lambda j: j["hit"] - j["mid"], lambda j: j["sd"])}
    res["sharp_vs_mid"] = sharp
    # gap bins: book minus mid
    gb = {}
    for lab, fn in (("book<mid-3c", lambda g: g <= -0.03), ("within3c", lambda g: -0.03 < g < 0.03), ("book>mid+3c", lambda g: g >= 0.03)):
        rr = [j for j in J if fn(j["pb"] - j["mid"]) and j["mid"] >= 0.80]
        gb[lab] = cl_mean(rr, lambda j: j["hit"] - j["mid"], lambda j: j["sd"])
    res["gap_bins_p80"] = gb
    # does the book already carry the zone signal?  corr(lz, book-mid) and residual of hit on lz after book
    def corr(a, b):
        n = len(a); ma, mb = sum(a) / n, sum(b) / n
        sa = math.sqrt(sum((x - ma) ** 2 for x in a)); sb = math.sqrt(sum((y - mb) ** 2 for y in b))
        return round(sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb), 4) if sa and sb else None
    yes = [j for j in J if j["side"] == "yes"]
    res["zone_in_book"] = {"corr_lz_bookminusmid_yes": corr([j["lz"] for j in yes], [j["pb"] - j["mid"] for j in yes]),
                           "corr_lz_move_yes": corr([j["lz"] for j in yes if j["mv_leg"] is not None], [j["mv_leg"] for j in yes if j["mv_leg"] is not None]),
                           "n_move": sum(1 for j in yes if j["mv_leg"] is not None)}
    zres = {}
    for c in ("LO", "MID", "HI"):
        for side in ("yes", "no"):
            rr = [j for j in J if zc(j["lz"]) == c and j["side"] == side and j["mid"] >= 0.80]
            zres[f"{side}_{c}"] = {"vs_mid": cl_mean(rr, lambda j: j["hit"] - j["mid"], lambda j: j["sd"]),
                                   "vs_book": cl_mean(rr, lambda j: j["hit"] - j["pb"], lambda j: j["sd"])}
    res["zone_resid_p80"] = zres
    # steam: book open->close move against / with the leg
    st = {}
    for lab, fn in (("against<=-5pp", lambda m: m <= -0.05), ("flat", lambda m: -0.05 < m < 0.05), ("with>=5pp", lambda m: m >= 0.05)):
        for side in ("yes", "no"):
            rr = [j for j in J if j["mv_leg"] is not None and fn(j["mv_leg"]) and j["side"] == side and j["mid"] >= 0.80]
            st[f"{side}_{lab}"] = {"vs_mid": cl_mean(rr, lambda j: j["hit"] - j["mid"], lambda j: j["sd"]),
                                   "vs_book": cl_mean(rr, lambda j: j["hit"] - j["pb"], lambda j: j["sd"])}
    for c in ("LO", "HI"):
        rr = [j for j in J if j["mv_leg"] is not None and j["mv_leg"] <= -0.05 and zc(j["lz"]) == c and j["mid"] >= 0.80]
        st[f"against_x_{c}"] = cl_mean(rr, lambda j: j["hit"] - j["mid"], lambda j: j["sd"])
    res["steam"] = st

    # ---- 3c. injury: fresh absences from box presence (teammate / opponent >= 20 min last game within 4 days, absent tonight)
    from datetime import date
    def dnum(s):
        y, m, d = map(int, s.split("-")); return date(y, m, d).toordinal()
    bygt = defaultdict(list)
    for h in half:
        bygt[(h["t"], h["g"])].append(h)
    tg = defaultdict(list)
    for (t, g), rs in bygt.items():
        tg[t].append((rs[0]["sd"], g, rs))
    VAC = {}
    for t, lst in tg.items():
        lst.sort()
        for i in range(1, len(lst)):
            sd, g, rs = lst[i]; psd, pg, prs = lst[i - 1]
            if dnum(sd) - dnum(psd) > 4:
                VAC[(t, sd)] = None; continue
            here = {r["id"] for r in rs}
            gone = [r for r in prs if r["min"] >= 20 and r["id"] not in here]
            tot3 = sum(r["tpa"] for r in prs) or 1
            VAC[(t, sd)] = {"n_out": len(gone), "vac3": sum(r["tpa"] for r in gone) / tot3, "vacmin": sum(r["min"] for r in gone)}
    # map legs to own team via the half table (player name + slate date)
    who = {(h["sd"], h["nk"]): h["t"] for h in half}
    inj = {}
    LJ = []
    for l in legs:
        t = who.get((l["sd"], l["nk"]))
        if not t:
            continue
        v = VAC.get((t, l["sd"])); vo = VAC.get((l["opp"], l["sd"]))
        if v is None or vo is None:
            continue
        LJ.append({**l, "vac3": v["vac3"], "n_out": v["n_out"], "opp_out_min": vo["vacmin"]})
    for side in ("yes", "no"):
        for lab, fn in (("team_vac3>=0.15", lambda r: r["vac3"] >= 0.15), ("team_vac3_0", lambda r: r["vac3"] == 0),
                        ("opp_lost20min", lambda r: r["opp_out_min"] >= 20), ("opp_intact", lambda r: r["opp_out_min"] == 0)):
            rr = [r for r in LJ if r["side"] == side and fn(r) and r["mid"] >= 0.80]
            inj[f"{side}_{lab}"] = cl_mean(rr, lambda j: j["hit"] - j["mid"], lambda j: j["sd"])
        for c in ("LO", "HI"):
            rr = [r for r in LJ if r["side"] == side and r["opp_out_min"] >= 20 and zc(r["lz"]) == c and r["mid"] >= 0.80]
            inj[f"{side}_opp_lost20min_x_{c}"] = cl_mean(rr, lambda j: j["hit"] - j["mid"], lambda j: j["sd"])
    inj["n_joined"] = len(LJ)
    res["injury"] = inj
    # ---- 3d. staleness of the as-of zone state (legs232 fields)
    stl = {}
    for side in ("yes", "no"):
        for lab, fn in (("fresh_dopp<=3", lambda l: (l.get("d_opp") or 99) <= 3), ("stale_dopp>=6", lambda l: (l.get("d_opp") or 0) >= 6),
                        ("opp_miss0", lambda l: (l.get("miss") or 0) == 0), ("opp_miss>=3", lambda l: (l.get("miss") or 0) >= 3)):
            rr = [l for l in legs if l["side"] == side and fn(l) and l["mid"] >= 0.80]
            stl[f"{side}_{lab}"] = cl_mean(rr, lambda j: j["hit"] - j["mid"], lambda j: j["sd"])
        for c in ("LO", "HI"):
            for lab, fn in (("fresh", lambda l: (l.get("d_opp") or 99) <= 3), ("stale", lambda l: (l.get("d_opp") or 0) >= 6)):
                rr = [l for l in legs if l["side"] == side and zc(l["lz"]) == c and fn(l) and l["mid"] >= 0.80]
                stl[f"{side}_{c}_{lab}"] = cl_mean(rr, lambda j: j["hit"] - j["mid"], lambda j: j["sd"])
    res["staleness"] = stl
    # zone class by source (all eligible legs, p>=0.80) for the record
    zall = {}
    for src in ("trk", "plc"):
        for side in ("yes", "no"):
            for c in ("LO", "MID", "HI"):
                rr = [l for l in legs if l["src"] == src and l["side"] == side and zc(l["lz"]) == c and l["mid"] >= 0.80]
                zall[f"{src}_{side}_{c}"] = cl_mean(rr, lambda j: j["hit"] - j["mid"], lambda j: j["sd"])
    res["zone_all_p80"] = zall
    # parity: re-implemented lz vs legs232 lz on the half table join
    mylz = {(h["sd"], h["nk"]): h["lz"] for h in H}
    pr = [(mylz[(l["sd"], l["nk"])], l["lz"]) for l in legs if (l["sd"], l["nk"]) in mylz and l.get("lz") is not None]
    res["lz_parity"] = {"n": len(pr), "corr": corr([a for a, _ in pr], [b for _, b in pr]) if len(pr) > 2 else None,
                        "mean_abs_diff": round(sum(abs(a - b) for a, b in pr) / max(len(pr), 1), 4)}
    json.dump(res, open(os.path.join(OUT, "cla606_results.json"), "w"), indent=1)
    with open(os.path.join(OUT, "legs606_book.jsonl"), "w") as f:
        for j in J:
            f.write(json.dumps({k: j.get(k) for k in ("src", "ser", "side", "sd", "nm", "opp", "k", "ask", "bid", "mid", "hit", "lz", "pb", "nbk", "mv_leg", "d_opp", "miss")}) + "\n")
    print(json.dumps(res, indent=0)[:12000])


if __name__ == "__main__":
    main()
