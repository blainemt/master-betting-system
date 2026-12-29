"""CLA-443 a1: two-sided post-mortem of placed tickets against possession-type rules.

Input: CLA-443_scripts/legs443.jsonl (b1_build.py). Writes res_*.json beside it and prints a digest.
All features are strictly as-of (CLA-254 stage B leak check: 0 failures). Realised fields are used
only for the mechanism attribution (section D), never to define a rule.
"""
import json, math, collections, datetime

R = "/workspace/master-betting/research/claude_architect/reports/CLA-443_scripts/"
L = [json.loads(l) for l in open(R + "legs443.jsonl")]
RES = {}


def gkey(r):
    return r.get("gid") or r["game"]


def cell(rows, by_slate=False):
    rows = [r for r in rows if r["a"] is not None]
    n = len(rows)
    if n == 0:
        return dict(n=0)
    h = sum(r["y"] for r in rows)
    sa = sum(r["a"] for r in rows)
    cl = collections.defaultdict(float)
    for r in rows:
        cl[gkey(r)] += r["y"] - r["a"]
    v = sum(x * x for x in cl.values())
    cs = collections.defaultdict(float)
    for r in rows:
        cs[r["d"]] += r["y"] - r["a"]
    vs = sum(x * x for x in cs.values())
    out = dict(n=n, h=h, hit=round(100 * h / n, 1), ask=round(100 * sa / n, 1), pp=round(100 * (h - sa) / n, 1),
               xs_miss=round(sa - h, 1), z_game=round((h - sa) / math.sqrt(v), 2) if v > 0 else None,
               z_slate=round((h - sa) / math.sqrt(vs), 2) if vs > 0 else None, games=len(cl), slates=len(cs),
               brier_ask=round(sum((r["a"] - r["y"]) ** 2 for r in rows) / n, 4))
    return out


def uniq(rows):
    g = collections.defaultdict(list)
    for r in rows:
        g[r["tk"] + "|" + r["sd"]].append(r)
    out = []
    for k, v in g.items():
        u = dict(v[0])
        asks = [x["a"] for x in v if x["a"] is not None]
        u["a"] = sum(asks) / len(asks) if asks else None
        u["copies"] = len(v)
        out.append(u)
    return out


def band(a):
    if a is None:
        return None
    return "96+" if a >= 0.96 else ("90-95" if a >= 0.90 else ("85-89" if a >= 0.85 else "<85"))


# ---------------- A. coverage ----------------
cov = collections.Counter()
for r in L:
    cov[(r["sport"], r["cls"], "feat" if r["x"] else "nofeat", "realised" if r["r"] else "-")] += 1
RES["A_coverage"] = [dict(sport=k[0], cls=k[1], feat=k[2], realised=k[3], n=v) for k, v in sorted(cov.items())]
dates_prot = collections.Counter(r["d"] for r in L if r["cls"] == "PROT_FLOOR_YES")
RES["A_prot_dates"] = dict(sorted(dates_prot.items()))

# ---------------- B. NBA prop cells ----------------
nba_props = [r for r in L if r["sport"] == "nba" and r["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES", "PROP_CEILING_NO") and r["x"]]
FL = ["TR_DEP_HI", "LATE_SCORER", "LATE_CLOCK_HI", "TR_ENV_HI", "TR_ENV_LO", "OPP_TR_ALLOW_HI", "OPP_TR_DENY", "G_TR_HI", "G_TR_LO"]
B = []
U_props = uniq(nba_props)
for cls in ("PROT_FLOOR_YES", "STD_PROP_YES", "PROP_CEILING_NO"):
    for f in FL + ["NONE"]:
        sel = (lambda r: not r["flags"]) if f == "NONE" else (lambda r, f=f: f in r["flags"])
        tl = [r for r in nba_props if r["cls"] == cls and sel(r)]
        ul = [r for r in U_props if r["cls"] == cls and sel(r)]
        B.append(dict(cls=cls, flag=f, ticket_legs=cell(tl), unique=cell(ul)))
RES["B_nba_prop_cells"] = B

# ---------------- C. candidate rules, two-sided ----------------
def is_yes_prop(r):
    return r["sport"] == "nba" and r["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES")


RULES = {
    "R1_S1_prot_under96_trdep": lambda r: r["cls"] == "PROT_FLOOR_YES" and r["a"] is not None and r["a"] < 0.96 and "TR_DEP_HI" in r["flags"],
    "R2_yes_trdep_starved": lambda r: is_yes_prop(r) and "TR_DEP_HI" in r["flags"] and ("G_TR_LO" in r["flags"] or "OPP_TR_DENY" in r["flags"]),
    "R2b_yes_trdep_any": lambda r: is_yes_prop(r) and "TR_DEP_HI" in r["flags"],
    "R3_no_ceiling_trdep_fast": lambda r: r["sport"] == "nba" and r["cls"] == "PROP_CEILING_NO" and "TR_DEP_HI" in r["flags"] and ("TR_ENV_HI" in r["flags"] or "OPP_TR_ALLOW_HI" in r["flags"]),
    "R4_yes_late_scorer_grind": lambda r: is_yes_prop(r) and "LATE_SCORER" in r["flags"] and "LATE_CLOCK_HI" in r["flags"],
    "R5_nba_tail_no_gtr_hi": lambda r: r["sport"] == "nba" and r["cls"] == "TAIL_TOTAL_NO" and "G_TR_HI" in r["flags"],
    "R6_nba_total_yes_gtr_lo": lambda r: r["sport"] == "nba" and r["cls"] == "TOTAL_FLOOR_YES" and "G_TR_LO" in r["flags"],
    "R7_ncaab_tail_no_gtr_hi": lambda r: r["sport"] == "ncaab" and r["cls"] == "TAIL_TOTAL_NO" and "G_TR_HI" in r["flags"],
    "R7b_ncaab_tail_no_gtr_lo": lambda r: r["sport"] == "ncaab" and r["cls"] == "TAIL_TOTAL_NO" and "G_TR_LO" in r["flags"],
    "R8_ncaab_total_yes_gtr_hi": lambda r: r["sport"] == "ncaab" and r["cls"] == "TOTAL_FLOOR_YES" and "G_TR_HI" in r["flags"],
    "R8b_ncaab_total_yes_gtr_lo": lambda r: r["sport"] == "ncaab" and r["cls"] == "TOTAL_FLOOR_YES" and "G_TR_LO" in r["flags"],
    "R9_nba_altspread_no_gtr_hi": lambda r: r["sport"] == "nba" and r["cls"] == "ALT_SPREAD_NO" and "G_TR_HI" in r["flags"],
}
# the comparison (unflagged) population of each rule, used for replacement probabilities
BASE = {
    "R1_S1_prot_under96_trdep": lambda r: r["cls"] == "PROT_FLOOR_YES" and r["a"] is not None and r["a"] < 0.96 and r["x"] and "TR_DEP_HI" not in r["flags"],
    "R2_yes_trdep_starved": lambda r: is_yes_prop(r) and r["x"] and not ("TR_DEP_HI" in r["flags"] and ("G_TR_LO" in r["flags"] or "OPP_TR_DENY" in r["flags"])),
    "R2b_yes_trdep_any": lambda r: is_yes_prop(r) and r["x"] and "TR_DEP_HI" not in r["flags"],
    "R3_no_ceiling_trdep_fast": lambda r: r["sport"] == "nba" and r["cls"] == "PROP_CEILING_NO" and r["x"] and not ("TR_DEP_HI" in r["flags"] and ("TR_ENV_HI" in r["flags"] or "OPP_TR_ALLOW_HI" in r["flags"])),
    "R4_yes_late_scorer_grind": lambda r: is_yes_prop(r) and r["x"] and not ("LATE_SCORER" in r["flags"] and "LATE_CLOCK_HI" in r["flags"]),
}
for k in RULES:
    if k not in BASE:
        cls_k = {"R5": "TAIL_TOTAL_NO", "R6": "TOTAL_FLOOR_YES", "R7": "TAIL_TOTAL_NO", "R8": "TOTAL_FLOOR_YES", "R9": "ALT_SPREAD_NO"}[k[:2]]
        sp = "ncaab" if k.startswith(("R7", "R8")) else "nba"
        BASE[k] = (lambda r, cls_k=cls_k, sp=sp, k=k: r["sport"] == sp and r["cls"] == cls_k and r["x"] and not RULES[k](r))

tickets = collections.defaultdict(list)
for r in L:
    tickets[r["ticket"]].append(r)


def rep_prob(rule, U):
    """Replacement hit probability by (date, ask band) from unique unflagged legs of the rule's population."""
    base = [u for u in U if BASE[rule](u) and u["a"] is not None]
    by = collections.defaultdict(list)
    by_band = collections.defaultdict(list)
    for u in base:
        by[(u["d"], band(u["a"]))].append(u["y"])
        by_band[band(u["a"])].append(u["y"])
    def p(r):
        b = band(r["a"])
        v = by.get((r["d"], b), [])
        if len(v) >= 10:
            return sum(v) / len(v), "slate_band"
        w = by_band.get(b, [])
        if w:
            return sum(w) / len(w), "band_all"
        if r["a"] is not None:
            return r["a"], "ask"
        allv = [u["y"] for u in base]
        return (sum(allv) / len(allv) if allv else 0.9), "pool_all"
    return p


U_all = uniq(L)
C = {}
for rule, fn in RULES.items():
    flagged = [r for r in L if fn(r)]
    uf = [u for u in U_all if fn(u)]
    early = [u for u in uf if u["d"] <= "2026-12-16"]
    late = [u for u in uf if u["d"] > "2026-12-16"]
    base_u = [u for u in U_all if BASE[rule](u)]
    pr = rep_prob(rule, U_all)
    rescued_remove = rescued_switch = 0.0
    broken_switch = 0.0
    usd_remove = usd_switch = 0.0
    clean_payout_cut = 0.0
    n_t = n_clean = n_rescue_cand = 0
    tk_rows = []
    for tid, legs in tickets.items():
        F = [r for r in legs if fn(r)]
        if not F:
            continue
        n_t += 1
        miss = [r for r in legs if r["y"] == 0]
        fmiss = [r for r in F if r["y"] == 0]
        stake, contracts = legs[0]["stake"], legs[0]["contracts"]
        prod_a = 1.0
        for r in F:
            prod_a *= (r["a"] or 1.0)
        prep = 1.0
        for r in F:
            prep *= pr(r)[0]
        if len(miss) == 0:
            n_clean += 1
            clean_payout_cut += contracts * (1 - prod_a)          # removal: still wins, smaller payout
            broken_switch += (1 - prep)
            usd_switch -= (1 - prep) * contracts
            tk_rows.append(dict(ticket=tid, d=legs[0]["d"], tag=legs[0]["tag"], status="clean", flagged=len(F), payout=round(contracts, 2), p_keep_switch=round(prep, 3)))
        elif len(miss) == len(fmiss):
            n_rescue_cand += 1
            rescued_remove += 1
            usd_remove += contracts * prod_a - stake
            rescued_switch += prep
            usd_switch += prep * contracts - stake * prep
            tk_rows.append(dict(ticket=tid, d=legs[0]["d"], tag=legs[0]["tag"], status="rescuable", flagged=len(F), misses=len(miss), stake=stake, payout_full=round(contracts, 2), payout_after_removal=round(contracts * prod_a, 2), p_rescue_switch=round(prep, 3)))
    usd_remove -= clean_payout_cut
    C[rule] = dict(ticket_legs=len(flagged), tickets_touched=n_t, clean_touched=n_clean, rescuable=n_rescue_cand,
                   unique=cell(uf), unique_early=cell(early), unique_late=cell(late), comparison=cell(base_u),
                   remove=dict(rescued=rescued_remove, usd_net=round(usd_remove, 2), clean_payout_cut_usd=round(clean_payout_cut, 2)),
                   switch=dict(exp_rescued=round(rescued_switch, 3), exp_clean_broken=round(broken_switch, 3), usd_net=round(usd_switch, 2)),
                   tickets=tk_rows[:30])
RES["C_rules"] = C

# ticket baseline
tk_sum = collections.Counter()
for tid, legs in tickets.items():
    m = sum(1 for r in legs if r["y"] == 0)
    tk_sum["n"] += 1
    tk_sum["clean"] += (m == 0)
    tk_sum["one_miss"] += (m == 1)
    tk_sum["stake"] += legs[0]["stake"]
    tk_sum["won_usd"] += legs[0]["contracts"] if m == 0 else 0
RES["C_ticket_baseline"] = dict(tk_sum)

# ---------------- D. mechanism attribution (realised, slates to Dec 25) ----------------
def mech(rows, side):
    rows = [r for r in rows if r["r"] and r["r"].get("tr_short") is not None]
    out = {}
    for lab, sub in (("miss", [r for r in rows if r["y"] == 0]), ("hit", [r for r in rows if r["y"] == 1])):
        n = len(sub)
        if n == 0:
            out[lab] = dict(n=0)
            continue
        if side == "yes":
            starved = sum(1 for r in sub if r["r"]["tr_short"] <= -3)
            env = sum(1 for r in sub if (r["r"].get("team_tr_surprise") or 0) <= -0.03)
        else:
            starved = sum(1 for r in sub if r["r"]["tr_short"] >= 4)
            env = sum(1 for r in sub if (r["r"].get("team_tr_surprise") or 0) >= 0.03)
        mins = [r for r in sub if r.get("box") and r["box"].get("min") is not None and r["box"].get("min20")]
        mloss = sum(1 for r in mins if (r["box"]["min"] < 0.75 * r["box"]["min20"]) if side == "yes") if side == "yes" else sum(1 for r in mins if r["box"]["min"] > 1.15 * r["box"]["min20"])
        out[lab] = dict(n=n, tr_shock=starved, tr_shock_pct=round(100 * starved / n, 1), team_env_shock=env,
                        team_env_shock_pct=round(100 * env / n, 1), mean_tr_short=round(sum(r["r"]["tr_short"] for r in sub) / n, 2),
                        with_minutes=len(mins), minutes_shock=mloss, minutes_shock_pct=round(100 * mloss / len(mins), 1) if mins else None)
    return out


Uy = [u for u in U_props if u["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES") and u["mk"] in ("PTS", "PRA", "3PT")]
Un = [u for u in U_props if u["cls"] == "PROP_CEILING_NO" and u["mk"] in ("PTS", "PRA", "3PT")]
RES["D_mechanism"] = dict(
    yes_scoring_all=mech(Uy, "yes"),
    yes_scoring_trdep=mech([u for u in Uy if "TR_DEP_HI" in u["flags"]], "yes"),
    yes_scoring_other=mech([u for u in Uy if "TR_DEP_HI" not in u["flags"]], "yes"),
    no_scoring_all=mech(Un, "no"),
    no_scoring_trdep=mech([u for u in Un if "TR_DEP_HI" in u["flags"]], "no"),
)
# game-level: tail totals and total floors with realised transition surprise
def gmech(rows):
    rows = [r for r in rows if r["r"] and r["r"].get("g_tr_surprise") is not None]
    o = {}
    for lab, sub in (("miss", [r for r in rows if r["y"] == 0]), ("hit", [r for r in rows if r["y"] == 1])):
        n = len(sub)
        o[lab] = dict(n=n, mean_surprise=round(sum(r["r"]["g_tr_surprise"] for r in sub) / n, 4) if n else None,
                      hi_shock=sum(1 for r in sub if r["r"]["g_tr_surprise"] >= 0.03), lo_shock=sum(1 for r in sub if r["r"]["g_tr_surprise"] <= -0.03),
                      mean_poss=round(sum(r["r"]["poss"] for r in sub) / n, 1) if n else None)
    return o


RES["D_game_mechanism"] = {f"{sp}_{c}": gmech([u for u in U_all if u["sport"] == sp and u["cls"] == c])
                           for sp in ("nba", "ncaab") for c in ("TAIL_TOTAL_NO", "TOTAL_FLOOR_YES", "ALT_SPREAD_NO")}

# ---------------- E. walk-forward shift per rule (unique legs, expanding window) ----------------
def walk_forward(rule, prior=50):
    fn = RULES[rule]
    pop = [u for u in U_all if (fn(u) or BASE[rule](u)) and u["a"] is not None]
    dates = sorted(set(u["d"] for u in pop))
    test_rows = []
    for d in dates:
        if d < "2026-12-10":
            continue
        tr = [u for u in pop if u["d"] < d and fn(u)]
        trb = [u for u in pop if u["d"] < d and not fn(u)]
        # shift = flagged residual minus unflagged residual, shrunk
        if not tr:
            sh = 0.0
        else:
            rf = sum(u["y"] - u["a"] for u in tr) / (len(tr) + prior)
            rb = sum(u["y"] - u["a"] for u in trb) / (len(trb) + prior) if trb else 0.0
            sh = rf - rb
        for u in pop:
            if u["d"] == d and fn(u):
                p = min(0.99, max(0.01, u["a"] + sh))
                test_rows.append((u, p, sh))
    if not test_rows:
        return dict(n=0)
    n = len(test_rows)
    b_ask = sum((u["a"] - u["y"]) ** 2 for u, p, s in test_rows) / n
    b_adj = sum((p - u["y"]) ** 2 for u, p, s in test_rows) / n
    cl = collections.defaultdict(float)
    for u, p, s in test_rows:
        cl[gkey(u)] += (p - u["y"]) ** 2 - (u["a"] - u["y"]) ** 2
    se = math.sqrt(sum(v * v for v in cl.values())) / n
    return dict(n=n, slates=len(set(u["d"] for u, p, s in test_rows)), hit=round(100 * sum(u["y"] for u, p, s in test_rows) / n, 1),
                ask=round(100 * sum(u["a"] for u, p, s in test_rows) / n, 1), p_adj=round(100 * sum(p for u, p, s in test_rows) / n, 1),
                brier_ask=round(b_ask, 5), brier_adj=round(b_adj, 5), d_brier=round(b_adj - b_ask, 5), z=round((b_adj - b_ask) / se, 2) if se > 0 else None,
                shift_range=[round(min(s for u, p, s in test_rows), 3), round(max(s for u, p, s in test_rows), 3)])


RES["E_walk_forward"] = {k: walk_forward(k) for k in RULES}

# ---------------- F. S1 by date and stat (placed only) ----------------
s1 = [u for u in U_all if RULES["R1_S1_prot_under96_trdep"](u)]
s1b = [u for u in U_all if BASE["R1_S1_prot_under96_trdep"](u)]
RES["F_s1_by_date"] = {d: dict(flag=cell([u for u in s1 if u["d"] == d]), rest=cell([u for u in s1b if u["d"] == d])) for d in sorted(set(u["d"] for u in s1 + s1b))}
RES["F_s1_by_stat"] = {m: dict(flag=cell([u for u in s1 if u["mk"] == m]), rest=cell([u for u in s1b if u["mk"] == m])) for m in sorted(set(u["mk"] for u in s1 + s1b))}
RES["F_s1_players"] = collections.Counter(u.get("player") for u in s1 if u["y"] == 0).most_common(15)
RES["F_s1_copies"] = dict(flag_ticket_legs=sum(u["copies"] for u in s1), flag_missed_ticket_legs=sum(u["copies"] for u in s1 if u["y"] == 0),
                          all_prot_missed_ticket_legs=sum(u["copies"] for u in U_all if u["cls"] == "PROT_FLOOR_YES" and u["y"] == 0))

json.dump(RES, open(R + "res_a1.json", "w"), indent=1, default=str)

# --------- digest ---------
print("BASELINE", RES["C_ticket_baseline"])
print("PROT dates", RES["A_prot_dates"])
for b in B:
    t, u = b["ticket_legs"], b["unique"]
    if u.get("n", 0) >= 30:
        print("B", b["cls"], b["flag"], "U n=%s hit=%s ask=%s pp=%s zg=%s zs=%s g=%s" % (u["n"], u["hit"], u["ask"], u["pp"], u["z_game"], u["z_slate"], u["games"]), "| TL n=%s pp=%s xs=%s" % (t["n"], t["pp"], t["xs_miss"]))
for k, v in C.items():
    u = v["unique"]
    print("C", k, "TL", v["ticket_legs"], "tk", v["tickets_touched"], "clean", v["clean_touched"], "resc", v["rescuable"],
          "| U", {x: u.get(x) for x in ("n", "hit", "ask", "pp", "z_game", "z_slate", "games")},
          "| early pp", v["unique_early"].get("pp"), v["unique_early"].get("n"), "late pp", v["unique_late"].get("pp"), v["unique_late"].get("n"),
          "| cmp pp", v["comparison"].get("pp"), v["comparison"].get("n"), "| remove", v["remove"], "| switch", v["switch"])
for k, v in RES["E_walk_forward"].items():
    print("E", k, v)
print("D", json.dumps(RES["D_mechanism"]))
print("Dg", json.dumps(RES["D_game_mechanism"]))
for d, v in RES["F_s1_by_date"].items():
    print("F", d, {x: v["flag"].get(x) for x in ("n", "hit", "ask", "pp")}, {x: v["rest"].get(x) for x in ("n", "hit", "ask", "pp")})
for d, v in RES["F_s1_by_stat"].items():
    print("Fs", d, {x: v["flag"].get(x) for x in ("n", "hit", "ask", "pp")}, {x: v["rest"].get(x) for x in ("n", "hit", "ask", "pp")})
print("Fp", RES["F_s1_players"], RES["F_s1_copies"])
