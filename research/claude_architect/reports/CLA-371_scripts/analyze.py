"""CLA-371 analysis. Read-only on extract files under research/claude_architect/reports.
No database, no network, no Dec 27+ outcomes (Dec 27 rows are used for prices only).
Usage: python3 analyze.py {a1|a2|a3|a4|a5|reddit}
"""
import json, math, sys, collections
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cla371_rules as RB  # noqa: E402

R = HERE.parent
OUT = HERE / "out"; OUT.mkdir(exist_ok=True)
CUTOFF = "2026-12-27"   # never read outcomes on or after this slate


def rows(p):
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def brier(ps, ys):
    return sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ys) if ys else float("nan")


def eff(hit, ask):
    """multiplier efficiency e = ln(hit/ask)/ln(1/ask) (CLA-363)."""
    if hit <= 0 or ask <= 0 or ask >= 1:
        return float("nan")
    return math.log(hit / ask) / math.log(1 / ask)


def clustered_se(groups):
    """groups: list of (sum_resid, n) per cluster for mean residual. SE of the mean."""
    N = sum(n for _, n in groups); D = len(groups)
    if D < 2 or N == 0:
        return float("nan")
    m = sum(s for s, _ in groups) / N
    v = sum((s - n * m) ** 2 for s, n in groups) * D / (D - 1)
    return math.sqrt(v) / N


def summarize(L, pkey="mid", ckey="slate"):
    """L: list of dicts with y, a (ask), mid, slate/game."""
    if not L:
        return {"n": 0}
    n = len(L); ys = [r["y"] for r in L]
    hit = sum(ys) / n; a = sum(r["a"] for r in L) / n; m = sum(r[pkey] for r in L) / n
    byc = collections.defaultdict(lambda: [0.0, 0])
    for r in L:
        byc[r[ckey]][0] += r["y"] - r["a"]; byc[r[ckey]][1] += 1
    return {"n": n, "clusters": len(byc), "hit": round(hit, 4), "ask": round(a, 4), "mid": round(m, 4),
            "hit_minus_ask_pp": round(100 * (hit - a), 2),
            "se_pp": round(100 * clustered_se(list(byc.values())), 2),
            "e": round(eff(hit, a), 3),
            "brier_mid": round(brier([r[pkey] for r in L], ys), 5),
            "brier_ask": round(brier([r["a"] for r in L], ys), 5)}


def band(a):
    if a < 0.80: return "<80"
    if a < 0.85: return "80-84"
    if a < 0.90: return "85-89"
    if a < 0.95: return "90-94"
    if a < 0.98: return "95-97"
    return "98+"


def wb(w):
    if w <= 0.01: return "w<=1"
    if w <= 0.03: return "w2-3"
    if w <= 0.05: return "w4-5"
    return "w>5"


# ---------------------------------------------------------------- A1
def load_panel():
    L = []
    for r in rows(R / "CLA-268_scripts/stage1_legs_panel.jsonl"):
        if r.get("source") == "d26_res":
            continue        # CLA-363 convention: d26_res duplicates d26_trk quotes
        a, b, y = r.get("a"), r.get("b"), r.get("y")
        if a is None or b is None or y not in (0, 1) or not (0 < a < 1) or b <= 0:
            continue
        if r["slate"] >= CUTOFF:
            continue
        L.append({"slate": r["slate"], "sport": r["sport"], "cls": r["cls"], "game": r["game"],
                  "a": a, "b": b, "mid": (a + b) / 2, "w": round(a - b, 4), "y": y,
                  "band": band(a), "wb": wb(round(a - b, 4)), "player": r.get("player")})
    return L


def a1():
    L = load_panel()
    slates = sorted({r["slate"] for r in L})
    res = {"n_rows": len(L), "slates": [slates[0], slates[-1], len(slates)]}
    # Fixed rule R2+R3 (thresholds from CLA-363 half A) scored on every slate after Dec 14
    def fixed_ok(r):
        return 0.85 <= r["a"] < 0.95 and r["w"] <= 0.03 and r["mid"] >= 0.85
    fwd = [r for r in L if r["slate"] >= "2026-12-15"]
    res["fixed_fwd"] = {
        "admit_all": summarize([r for r in fwd if fixed_ok(r)]),
        "reject_all_80plus": summarize([r for r in fwd if (not fixed_ok(r)) and r["a"] >= 0.80]),
    }
    for sp in ["nba", "nhl", "ncaab", "nfl"]:
        res["fixed_fwd"][f"admit_{sp}"] = summarize([r for r in fwd if fixed_ok(r) and r["sport"] == sp])
    # Cells for the forward half
    cells = collections.defaultdict(list)
    for r in fwd:
        if r["a"] >= 0.80:
            cells[(r["sport"], r["band"], r["wb"])].append(r)
    res["fwd_cells"] = {"|".join(k): summarize(v) for k, v in sorted(cells.items()) if len(v) >= 60}
    # Rolling-origin walk-forward cell selector: learn e on earlier slates only.
    K = 100
    adm, rej = [], []
    daily = []
    for i, d in enumerate(slates):
        if i < 5:
            continue
        past = [r for r in L if r["slate"] < d and r["a"] >= 0.80]
        st = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0])
        for r in past:
            k = (r["sport"], r["cls"], r["band"], r["wb"])
            s = st[k]; s[0] += 1; s[1] += r["y"]; s[2] += r["a"]; s[3] += r["mid"]
        today = [r for r in L if r["slate"] == d and r["a"] >= 0.80]
        da, dr = [], []
        for r in today:
            k = (r["sport"], r["cls"], r["band"], r["wb"])
            s = st.get(k)
            ok = False
            if s and s[0] >= 100:
                n, h, sa, sm = s
                hit_shr = (h + K * sm / n) / (n + K)
                ok = eff(hit_shr, sa / n) >= -0.30
            (da if ok else dr).append(r)
        adm += da; rej += dr
        daily.append({"d": d, "adm": len(da), "rej": len(dr),
                      "adm_hit": round(sum(r["y"] for r in da) / len(da), 3) if da else None,
                      "adm_ask": round(sum(r["a"] for r in da) / len(da), 3) if da else None})
    res["wf_selector"] = {"admit": summarize(adm), "reject": summarize(rej), "daily": daily}
    # Does the WF cell selector add anything over the fixed rule on the forward half?
    adm_f = [r for r in adm if r["slate"] >= "2026-12-15"]
    rej_f = [r for r in rej if r["slate"] >= "2026-12-15"]
    res["wf_vs_fixed_fwd"] = {
        "fixed_and_wf": summarize([r for r in adm_f if fixed_ok(r)]),
        "fixed_not_wf": summarize([r for r in rej_f if fixed_ok(r)]),
        "wf_not_fixed": summarize([r for r in adm_f if not fixed_ok(r)]),
    }
    # Calibration of the mid inside the admitted set (forward half, fixed rule)
    cal = collections.defaultdict(list)
    for r in fwd:
        if fixed_ok(r):
            cal[round(math.floor(r["mid"] * 50) / 50, 2)].append(r)
    res["cal_admitted_fwd"] = {str(k): {"n": len(v), "mid": round(sum(x["mid"] for x in v) / len(v), 4),
                                        "hit": round(sum(x["y"] for x in v) / len(v), 4)} for k, v in sorted(cal.items())}
    # Same-game co-miss inside admitted set: pairs of different players, same game
    by_game = collections.defaultdict(list)
    for r in fwd:
        if fixed_ok(r) and r["sport"] in ("nba", "nhl"):
            by_game[(r["slate"], r["game"])].append(r)
    obs = exp = 0.0; pairs = 0
    for g, v in by_game.items():
        # one leg per player: keep highest-mid leg per player
        bp = {}
        for r in v:
            key = r["player"] or r["cls"]
            if key not in bp or r["mid"] > bp[key]["mid"]:
                bp[key] = r
        v2 = list(bp.values())
        for i in range(len(v2)):
            for j in range(i + 1, len(v2)):
                pairs += 1
                obs += (1 - v2[i]["y"]) * (1 - v2[j]["y"])
                exp += (1 - v2[i]["mid"]) * (1 - v2[j]["mid"])
    res["same_game_comiss_fwd"] = {"pairs": pairs, "obs": round(obs, 1), "exp": round(exp, 1),
                                   "ratio": round(obs / exp, 3) if exp else None}
    json.dump(res, open(OUT / "a1_panel.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k not in ("fwd_cells", "wf_selector")}, indent=1))
    print("WF admit", res["wf_selector"]["admit"]); print("WF reject", res["wf_selector"]["reject"])
    print("cells:")
    for k, v in res["fwd_cells"].items():
        print(" ", k, v["n"], v["hit"], v["ask"], v["hit_minus_ask_pp"], v["se_pp"], v["e"])


# ---------------------------------------------------------------- A2
def a2():
    T = [t for t in rows(R / "CLA-361_scripts/tickets.jsonl") if t["pd"] < CUTOFF]
    uniq = {}
    tl = []
    for t in T:
        for l in t["legs"]:
            if l.get("a") is None or l.get("y") not in (0, 1):
                continue
            row = {"slate": t["pd"], "a": l["a"], "mid": l["a"], "y": l["y"], "cls": l["cls"], "sp": l["sp"],
                   "g": l["g"], "kg": l["kg"], "k": l["k"]}
            tl.append(row)
            uniq.setdefault((t["pd"], l["k"]), row)
    U = list(uniq.values())
    res = {"tickets": len(T), "ticket_legs": len(tl), "unique_legs": len(U)}
    def grp(r):
        c = r["cls"]
        if c == "PROT_YES":
            return "PROT_YES<96" if r["a"] < 0.96 else "PROT_YES>=96"
        return c
    out = {}
    for half, cond in [("all", lambda s: True), ("early<=Dec12", lambda s: s <= "2026-12-12"), ("late>=Dec16", lambda s: s >= "2026-12-16")]:
        g = collections.defaultdict(list)
        for r in U:
            if not cond(r["slate"]):
                continue
            sp = "ncaab" if r["sp"] == "cbb" else "core_ex_ncaab"
            g[(sp, grp(r))].append(r)
        out[half] = {"|".join(k): summarize(v) for k, v in sorted(g.items()) if len(v) >= 20}
    res["by_class"] = out
    # ask band within core ex-NCAAB, all classes except PROT
    g = collections.defaultdict(list)
    for r in U:
        if r["sp"] == "cbb":
            continue
        g[("PROT" if r["cls"] == "PROT_YES" else "nonPROT", band(r["a"]))].append(r)
    res["by_band"] = {"|".join(k): summarize(v) for k, v in sorted(g.items()) if len(v) >= 20}
    # same-game load (ticket-leg level, ex NCAAB)
    g = collections.defaultdict(list)
    for r in tl:
        if r["sp"] == "cbb":
            continue
        kb = "kg1-2" if r["kg"] <= 2 else ("kg3-5" if r["kg"] <= 5 else ("kg6-11" if r["kg"] <= 11 else "kg12+"))
        g[kb].append(r)
    res["by_same_game_load"] = {k: summarize(v) for k, v in sorted(g.items())}
    # ticket-level: rulebook lint replay (subset of lints we can evaluate from the extract)
    lint = collections.Counter(); passes = []
    for t in T:
        legs = [l for l in t["legs"] if l.get("a") is not None]
        f = []
        if any(l["sp"] == "cbb" for l in legs): f.append("NCAAB")
        if any(l["cls"] == "PROT_YES" and l["a"] < 0.96 for l in legs): f.append("PROT<96")
        if any(l["cls"] == "PLAYER_NO" for l in legs): f.append("PLAYER_NO_CEILING")
        if any(l["cls"] == "PLAYER_YES_STD" for l in legs): f.append("YES_NOT_PROT")
        pg = collections.Counter(l["g"] for l in legs)
        if pg and max(pg.values()) > RB.PER_GAME_MAX: f.append("GAME_CAP")
        if any(l["cls"] != "PROT_YES" and l["sp"] != "cbb" and not (0.85 <= l["a"] < 0.95) for l in legs): f.append("BOOSTER_BAND")
        if any(l["cls"] == "PROT_YES" and l["a"] >= 0.98 for l in legs): f.append("PROT_98PLUS")
        if sum(1 for l in legs if l["cls"] == "PROT_YES") > RB.ANCHOR_MAX: f.append("ANCHOR_COUNT")
        for x in f: lint[x] += 1
        if not f: passes.append(t["tk"])
    res["lint_replay"] = {"lint_counts": dict(lint), "n_pass": len(passes),
                          "staked": round(sum(t["stake"] for t in T), 2), "wins": sum(1 for t in T if t["won"]),
                          "exp_wins_at_ask": round(sum(math.prod(l["a"] for l in t["legs"] if l.get("a")) for t in T), 3),
                          "median_exp_misses": sorted(sum(1 - l["a"] for l in t["legs"] if l.get("a")) for t in T)[len(T) // 2],
                          "median_legs": sorted(len(t["legs"]) for t in T)[len(T) // 2]}
    json.dump(res, open(OUT / "a2_placed.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


# ---------------------------------------------------------------- A3 Dabble
def a3():
    D = [r for r in rows(R / "CLA-088_scripts/legs_all.jsonl")
         if r.get("size") == 16 and r.get("hit") in (0, 1) and r.get("date") and r["date"] < CUTOFF and r.get("q") is not None]
    # dedupe by (date, player, stat, line, side)
    U = {}
    for r in D:
        U.setdefault((r["date"], r["player"], r["stat"], r["line"], r["side"]), r)
    U = list(U.values())
    dates = sorted({r["date"] for r in U})
    mid_d = dates[len(dates) // 2]
    res = {"rows16": len(D), "unique": len(U), "dates": [dates[0], dates[-1], len(dates)], "split": mid_d,
           "slips": len({r["slip"] for r in D})}
    def S(L, pk):
        if not L: return {"n": 0}
        n = len(L); h = sum(r["hit"] for r in L) / n; p = sum(r[pk] for r in L) / n
        byd = collections.defaultdict(lambda: [0.0, 0])
        for r in L:
            byd[r["date"]][0] += r["hit"] - r[pk]; byd[r["date"]][1] += 1
        return {"n": n, "days": len(byd), "hit": round(h, 4), "p": round(p, 4), "gap_pp": round(100 * (h - p), 2),
                "se_pp": round(100 * clustered_se(list(byd.values())), 2),
                "brier": round(sum((r[pk] - r["hit"]) ** 2 for r in L) / n, 5)}
    out = {}
    for half, cond in [("early", lambda d: d < mid_d), ("late", lambda d: d >= mid_d), ("all", lambda d: True)]:
        L = [r for r in U if cond(r["date"])]
        o = {}
        for pk in ["q", "pe", "pm", "pf"]:
            LL = [r for r in L if r.get(pk) is not None]
            o[pk] = S(LL, pk)
        both = [r for r in L if r.get("pe") is not None and r.get("pm") is not None]
        o["paired_n"] = len(both)
        o["paired_brier"] = {pk: round(sum((r[pk] - r["hit"]) ** 2 for r in both) / len(both), 5) for pk in ["q", "pe", "pm"]} if both else None
        # q band
        qb = collections.defaultdict(list)
        for r in L:
            qb["q<0.60" if r["q"] < 0.6 else ("q0.60-0.69" if r["q"] < 0.7 else ("q0.70-0.79" if r["q"] < 0.8 else "q0.80+"))].append(r)
        o["q_band"] = {k: S(v, "q") for k, v in sorted(qb.items())}
        # model-over-market gap
        gb = collections.defaultdict(list)
        for r in L:
            if r.get("pe") is None: continue
            gap = r["pe"] - r["q"]
            gb["gap<=0" if gap <= 0 else ("gap0-3" if gap <= 0.03 else ("gap3-6" if gap <= 0.06 else "gap>6"))].append(r)
        o["gap_band"] = {k: S(v, "q") for k, v in sorted(gb.items())}
        # league x side
        ls = collections.defaultdict(list)
        for r in L:
            ls[f"{r['lg']}|{r['side']}"].append(r)
        o["lg_side"] = {k: S(v, "q") for k, v in sorted(ls.items()) if len(v) >= 30}
        out[half] = o
    res["calibration"] = out
    # same-game residual correlation on the same slip vs cross-game
    by_slip = collections.defaultdict(list)
    for r in D:
        by_slip[r["slip"]].append(r)
    sg = []; cg = []
    slipstats = []
    for s, v in by_slip.items():
        if len(v) != 16: continue
        z = []
        for r in v:
            p = min(max(r["q"], 0.02), 0.98)
            z.append(((r["hit"] - p) / math.sqrt(p * (1 - p)), r["ev"]))
        for i in range(16):
            for j in range(i + 1, 16):
                (sg if z[i][1] == z[j][1] else cg).append(z[i][0] * z[j][0])
        hits = sum(r["hit"] for r in v)
        pe_join = math.prod(r["pe"] for r in v if r.get("pe") is not None)
        q_join = math.prod(r["q"] for r in v)
        slipstats.append({"slip": s, "date": v[0]["date"], "hits": hits, "exp_q": round(sum(r["q"] for r in v), 2),
                          "exp_pe": round(sum((r.get("pe") or r["q"]) for r in v), 2),
                          "joint_ratio": round(pe_join / q_join, 2) if q_join else None,
                          "games": len({r["ev"] for r in v}), "max_per_game": max(collections.Counter(r["ev"] for r in v).values()),
                          "lgs": dict(collections.Counter(r["lg"] for r in v))})
    res["resid_corr"] = {"same_game_pairs": len(sg), "same_game_mean_zz": round(sum(sg) / len(sg), 4) if sg else None,
                         "cross_game_pairs": len(cg), "cross_game_mean_zz": round(sum(cg) / len(cg), 4) if cg else None}
    res["slips"] = {"n_complete": len(slipstats), "perfect16": sum(1 for s in slipstats if s["hits"] == 16),
                    "mean_hits": round(sum(s["hits"] for s in slipstats) / len(slipstats), 2),
                    "mean_exp_q": round(sum(s["exp_q"] for s in slipstats) / len(slipstats), 2),
                    "mean_exp_pe": round(sum(s["exp_pe"] for s in slipstats) / len(slipstats), 2),
                    "median_joint_ratio": sorted(s["joint_ratio"] for s in slipstats)[len(slipstats) // 2],
                    "hits_hist": dict(sorted(collections.Counter(s["hits"] for s in slipstats).items())),
                    "max_per_game_hist": dict(sorted(collections.Counter(s["max_per_game"] for s in slipstats).items()))}
    # max_per_game relation to hits shortfall
    mg = collections.defaultdict(list)
    for s in slipstats:
        mg["mpg<=2" if s["max_per_game"] <= 2 else ("mpg3-4" if s["max_per_game"] <= 4 else "mpg5+")].append(s["hits"] - s["exp_q"])
    res["slips"]["shortfall_by_max_per_game"] = {k: {"n": len(v), "mean_hits_minus_exp": round(sum(v) / len(v), 2)} for k, v in sorted(mg.items())}
    json.dump(res, open(OUT / "a3_dabble.json", "w"), indent=1)
    json.dump(slipstats, open(OUT / "a3_slips.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


# ---------------------------------------------------------------- A4 / A5 worked examples (Dec 27 prices only)
def load_shadow():
    legs = []
    for r in rows(R / "CLA-360_scripts/shadow_legs_2026-12-27_1157.jsonl"):
        legs.append(RB.Leg(ticker=r["ticker"], side=r["side"], sport=r["sport"], game=r["game"],
                           leg_type=r["leg_type"], ask=r["ask"], bid=r.get("bid"), player=r.get("player"),
                           in_play="IN_PLAY" in (r.get("flags") or [])))
    return legs


def a4():
    legs = load_shadow()
    as_of = "2026-12-27T11:57:57-08:00"
    shadow = [RB.shadow_row(l, as_of) for l in legs]
    with open(OUT / "shadow_legs_2026-12-27_1157_cla371.jsonl", "w") as f:
        for s in shadow:
            f.write(json.dumps(s) + "\n")
    tc = collections.Counter((s["sport"], s["leg_type"], s["tier"]) for s in shadow)
    vc = collections.Counter(v.split(":")[0] for s in shadow for v in s["vetoes"])
    print("tiers:"); [print(" ", k, v) for k, v in sorted(tc.items(), key=lambda x: -x[1])]
    print("vetoes:", dict(vc))
    used = collections.Counter(); rungs = {}
    for T in [100, 250, 500, 1000]:
        rg = RB.build_rung(legs, T, used_units=used, max_unit_reuse=1)
        rungs[T] = rg
        for l in rg["legs"]:
            lg = next(x for x in legs if x.ticker == l["ticker"])
            used[lg.unit] += 1
        print(T, {k: v for k, v in rg.items() if k != "legs"})
        for l in rg["legs"]:
            print("   ", l)
    # independent ladders (each rung may reuse units: the 'nested ladder' alternative)
    nested = {T: RB.build_rung(legs, T) for T in [100, 250, 500]}
    for T, rg in nested.items():
        print("nested", T, {k: v for k, v in rg.items() if k != "legs"})
    json.dump({"disjoint": rungs, "nested": nested}, open(OUT / "a4_worked_rungs.json", "w"), indent=1)


def a5():
    """Dabble worked example: rebuild the last pre-cutoff delivered slate from its own candidate legs."""
    D = [r for r in rows(R / "CLA-088_scripts/legs_all.jsonl") if r.get("date") and r["date"] < CUTOFF and r.get("q") is not None]
    dates = sorted({r["date"] for r in D})
    out = {}
    for d in dates[-6:]:
        cands = {}
        for r in D:
            if r["date"] == d:
                cands.setdefault((r["player"], r["stat"], r["line"], r["side"]), r)
        C = list(cands.values())
        sel = RB.dabble_select(C)
        hits = sum(c["hit"] for c in sel["legs"] if c.get("hit") in (0, 1))
        dq = [r for r in D if r["date"] == d and r.get("size") == 16]
        out[d] = {"candidates": len(C), "status": sel["status"], "n": sel["n"], "low_q_fill": sel["low_q_fill"],
                  "vetoed": sel["vetoed"], "exp_hits_q": sel["exp_hits_q"],
                  "max_per_game_delivered": max(collections.Counter((r["slip"], r["ev"]) for r in dq).values()) if dq else None,
                  "p16_q": sel["p16_q"], "realised_hits": hits,
                  "delivered_slips": sorted({r["slip"] for r in D if r["date"] == d and r.get("size") == 16})}
        print(d, out[d])
    json.dump(out, open(OUT / "a5_dabble_rebuild.json", "w"), indent=1)


def reddit():
    P = R.parent.parent / "discovery/reddit_alpha/posts.jsonl"
    keep = []
    for r in rows(P):
        if r.get("subreddit") in ("NBAanalytics", "sportsbook"):
            try:
                s = float(r.get("alpha_score") or 0)
            except ValueError:
                s = 0
            keep.append((r["subreddit"], s, r.get("created_date"), int(r.get("num_comments") or 0), (r.get("title") or "")[:120]))
    c = collections.Counter(k[0] for k in keep)
    print(c)
    for sub in ("sportsbook", "NBAanalytics"):
        ks = sorted([k for k in keep if k[0] == sub], key=lambda k: -k[1])[:20]
        print("==", sub)
        for k in ks:
            print(f"  {k[1]:6.1f} {k[2]} c{k[3]:<4} {k[4]}")
    nd = collections.Counter(k[2][:7] for k in keep if k[2])
    print(sorted(nd.items())[-8:])


if __name__ == "__main__":
    globals()[sys.argv[1]]()
