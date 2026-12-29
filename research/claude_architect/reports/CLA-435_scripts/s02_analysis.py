"""CLA-435 s02: referee-whistle failure-mode analysis.

Inputs: legs435.jsonl, dabble435.jsonl (from s01_join.py), CLA-090 tracker legs, CLA-341 Dabble NHL crew.
Writes: out_s02.json (all tables) and prints a readable summary.

Conventions
  z      : season-centred, strictly as-of crew whistle z (NBA/NCAAB whistles per game, NHL PP chances/60)
  bucket : LOW z < -0.4307, MID, HIGH z > +0.4307 (standard-normal terciles); EXT = |z| >= 1
  dir s  : +1 when more whistle should help the leg (YES floors, total YES), -1 when it should hurt
           (NO ceilings, total NO / tail-total NO), 0 for spreads and moneylines
  excess : sum(ask - y); positive = more misses than the ask implied
  SE     : clustered by game
"""
import json, math, collections, datetime

R = "research/claude_architect/reports/"
S = R + "CLA-435_scripts/"
T3 = 0.4307


def jl(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def bucket(z):
    if z is None:
        return "NA"
    return "LOW" if z < -T3 else ("HIGH" if z > T3 else "MID")


DIR = {"PROT_FLOOR_YES": 1, "STD_PROP_YES": 1, "TOTAL_FLOOR_YES": 1, "PROP_CEILING_NO": -1,
       "TAIL_TOTAL_NO": -1, "ALT_SPREAD_NO": 0, "SPREAD_YES": 0, "MONEYLINE_YES": 0, "MONEYLINE_NO": 0}


def cell(rows, p="a"):
    """rows need y, p-field, g (cluster key). Returns n, games, hit, price, diff(pp), se(pp), excess."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    hit = sum(r["y"] for r in rows) / n
    pr = sum(r[p] for r in rows) / n
    d = hit - pr
    G = collections.defaultdict(list)
    for r in rows:
        G[r["g"]].append(r["y"] - r[p] - d)
    se = math.sqrt(sum(sum(v) ** 2 for v in G.values())) / n if n > 1 else float("nan")
    return {"n": n, "games": len(G), "hit": round(hit * 100, 1), "price": round(pr * 100, 1),
            "diff_pp": round(d * 100, 1), "se_pp": round(se * 100, 1),
            "z": round(d / se, 2) if se > 0 else None, "excess": round(sum(r[p] - r["y"] for r in rows), 2)}


def slope(rows, p="a"):
    """OLS of (y - p) on x with clustered SE (no intercept centring: x is signed z)."""
    xs = [r["x"] for r in rows]
    es = [r["y"] - r[p] for r in rows]
    n = len(rows)
    if n < 20:
        return None
    mx, me = sum(xs) / n, sum(es) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (e - me) for x, e in zip(xs, es)) / sxx
    G = collections.defaultdict(float)
    for r, x, e in zip(rows, xs, es):
        G[r["g"]] += (x - mx) * (e - me - b * (x - mx))
    se = math.sqrt(sum(v * v for v in G.values())) / sxx
    return {"n": n, "games": len(G), "b_pp_per_z": round(b * 100, 2), "se": round(se * 100, 2),
            "t": round(b / se, 2) if se > 0 else None}


out = {}
L0 = jl(S + "legs435.jsonl")
for r in L0:
    r["g"] = r["game"] or r["tk"]
    r["b"] = bucket(r["z"])
    r["s"] = DIR.get(r["cls"], 0)
    r["x"] = (r["s"] * r["z"]) if r["z"] is not None else None
L = [r for r in L0 if r["a"] is not None and r["y"] in (0, 1)]
print("ticket-legs with ask and grade", len(L), "of", len(L0))

# ---------- 1. unique-leg cells (placed) -----------------------------------------------------
uniq = {}
for r in L:
    u = uniq.setdefault(r["tk"] + "|" + r["sd"], dict(r, a_list=[], copies=0))
    u["a_list"].append(r["a"])
    u["copies"] += 1
for u in uniq.values():
    u["a"] = sum(u["a_list"]) / len(u["a_list"])
U = list(uniq.values())
print("unique placed legs", len(U), "ticket-legs", len(L))
tab1 = {}
for sp in ("nba", "nhl", "ncaab"):
    for cls in sorted(set(u["cls"] for u in U if u["sport"] == sp)):
        rows = [u for u in U if u["sport"] == sp and u["cls"] == cls]
        if len(rows) < 30:
            continue
        for b in ("LOW", "MID", "HIGH", "NA"):
            c = cell([u for u in rows if u["b"] == b])
            if c["n"]:
                tab1[f"{sp}|{cls}|{b}"] = c
out["placed_unique_cells"] = tab1
print("\n== placed unique legs by crew bucket (hit vs ask)")
for k, v in tab1.items():
    print(k, v)

# extremes
tab1x = {}
for sp in ("nba", "nhl", "ncaab"):
    for cls in ("PROT_FLOOR_YES", "STD_PROP_YES", "PROP_CEILING_NO", "TAIL_TOTAL_NO", "TOTAL_FLOOR_YES", "ALT_SPREAD_NO"):
        rows = [u for u in U if u["sport"] == sp and u["cls"] == cls and u["z"] is not None]
        for nm, f in (("z<=-1", lambda z: z <= -1), ("z>=1", lambda z: z >= 1)):
            c = cell([u for u in rows if f(u["z"])])
            if c.get("n", 0) >= 10:
                tab1x[f"{sp}|{cls}|{nm}"] = c
out["placed_unique_extremes"] = tab1x
print("\n== extremes")
for k, v in tab1x.items():
    print(k, v)

# ---------- 2. signed slopes ------------------------------------------------------------------
tab2 = {}
for sp in ("nba", "nhl", "ncaab", "all"):
    rows = [u for u in U if u["x"] is not None and u["s"] != 0 and (sp == "all" or u["sport"] == sp)]
    tab2[f"placed|{sp}|signed"] = slope(rows)
    for cls in ("PROT_FLOOR_YES", "STD_PROP_YES", "PROP_CEILING_NO", "TAIL_TOTAL_NO", "TOTAL_FLOOR_YES"):
        rr = [u for u in rows if u["cls"] == cls]
        s_ = slope(rr)
        if s_:
            tab2[f"placed|{sp}|{cls}"] = s_
out["placed_signed_slopes"] = tab2
print("\n== signed slopes (pp of hit-minus-ask per +1 z in the whistle-favourable direction)")
for k, v in tab2.items():
    print(k, v)

# ---------- 3. realised-whistle bound ---------------------------------------------------------
# tercile cut-points of the realised whistle residual per sport over the distinct games here
games_wr = collections.defaultdict(dict)
for u in U:
    if u["wr"] is not None:
        games_wr[u["sport"]][u["g"]] = u["wr"]
cuts = {}
for sp, gm in games_wr.items():
    v = sorted(gm.values())
    if len(v) >= 9:
        cuts[sp] = (v[len(v) // 3], v[2 * len(v) // 3])
out["realised_cuts"] = {k: [round(a, 3), round(b, 3)] for k, (a, b) in cuts.items()}


def rb(u):
    c = cuts.get(u["sport"])
    if c is None or u["wr"] is None:
        return "NA"
    return "rLOW" if u["wr"] < c[0] else ("rHIGH" if u["wr"] >= c[1] else "rMID")


tab3 = {}
for sp in ("nba", "nhl", "ncaab"):
    for cls in ("PROT_FLOOR_YES", "STD_PROP_YES", "PROP_CEILING_NO", "TAIL_TOTAL_NO", "TOTAL_FLOOR_YES", "ALT_SPREAD_NO"):
        rows = [u for u in U if u["sport"] == sp and u["cls"] == cls]
        if len(rows) < 30:
            continue
        for b in ("rLOW", "rMID", "rHIGH"):
            c = cell([u for u in rows if rb(u) == b])
            if c["n"]:
                tab3[f"{sp}|{cls}|{b}"] = c
out["realised_whistle_cells"] = tab3
print("\n== bound: by REALISED whistle tercile (not knowable pregame)")
for k, v in tab3.items():
    print(k, v)

# forecast power: corr(z, realised) over distinct games
corr = {}
for sp in ("nba", "nhl", "ncaab"):
    pairs = {}
    for u in U:
        if u["sport"] == sp and u["z"] is not None and u["wr"] is not None:
            pairs[u["g"]] = (u["z"], u["wr"])
    if len(pairs) > 10:
        xs, ys = zip(*pairs.values())
        n = len(xs)
        mx, my = sum(xs) / n, sum(ys) / n
        cv = sum((a - mx) * (b - my) for a, b in pairs.values())
        corr[sp] = {"games": n, "r": round(cv / math.sqrt(sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys)), 3)}
out["z_vs_realised_corr"] = corr
print("\n== corr(pregame/as-of z, realised whistle) on placed games", corr)

# ---------- 4. ticket counterfactuals ---------------------------------------------------------
TK = collections.defaultdict(list)
for r in L0:
    TK[r["ticket"]].append(r)
tickets = {}
for t, legs in TK.items():
    miss = [l for l in legs if l["y"] == 0]
    tickets[t] = {"legs": legs, "miss": len(miss), "won": len(miss) == 0, "stake": legs[0]["stake"] or 0,
                  "contracts": legs[0]["contracts"] or 0, "d": legs[0]["d"]}
print("\ntickets", len(tickets), "won clean", sum(t["won"] for t in tickets.values()),
      "<=1 miss", sum(t["miss"] <= 1 for t in tickets.values()))
out["ticket_summary"] = {"tickets": len(tickets), "won": sum(t["won"] for t in tickets.values()),
                         "le1miss": sum(t["miss"] <= 1 for t in tickets.values()),
                         "median_legs": sorted(len(t["legs"]) for t in tickets.values())[len(tickets) // 2],
                         "median_miss": sorted(t["miss"] for t in tickets.values())[len(tickets) // 2]}

SCORING_NO = ("PROP_CEILING_NO", "TAIL_TOTAL_NO")
FLOOR_YES = ("PROT_FLOOR_YES", "STD_PROP_YES", "TOTAL_FLOOR_YES")
RULES = {
    "W1_high_crew_veto_scoring_NO": lambda l: l["cls"] in SCORING_NO and l["z"] is not None and l["z"] > T3,
    "W2_low_crew_veto_floor_YES": lambda l: l["cls"] in FLOOR_YES and l["z"] is not None and l["z"] < -T3,
    "W3_W1_plus_W2": lambda l: (l["cls"] in SCORING_NO and l["z"] is not None and l["z"] > T3)
    or (l["cls"] in FLOOR_YES and l["z"] is not None and l["z"] < -T3),
    "W4_ext_high_veto_scoring_NO": lambda l: l["cls"] in SCORING_NO and l["z"] is not None and l["z"] >= 1,
    "W5_ext_low_veto_floor_YES": lambda l: l["cls"] in FLOOR_YES and l["z"] is not None and l["z"] <= -1,
    "W6_tail_total_NO_high_crew": lambda l: l["cls"] == "TAIL_TOTAL_NO" and l["z"] is not None and l["z"] > T3,
    "W7_missing_crew_fail_closed_tail_NO": lambda l: l["cls"] == "TAIL_TOTAL_NO" and l["sport"] in ("nba", "nhl") and l["z"] is None,
    "W8_bp88_deployed_veto_tail_NO": lambda l: l["cls"] == "TAIL_TOTAL_NO" and bool(l.get("veto")),
    "O1_ORACLE_realised_high_scoring_NO": lambda l: l["cls"] in SCORING_NO and rb(l) == "rHIGH",
    "O2_ORACLE_realised_low_floor_YES": lambda l: l["cls"] in FLOOR_YES and rb(l) == "rLOW",
}
tab4 = {}
for nm, f in RULES.items():
    vet = rem_miss = rem_win = 0
    exc = 0.0
    rescued = []
    touched_won = 0
    gain = 0.0
    for t, T in tickets.items():
        v = [l for l in T["legs"] if l["a"] is not None and f(l)]
        if not v:
            continue
        vet += len(v)
        rem_miss += sum(1 for l in v if l["y"] == 0)
        rem_win += sum(1 for l in v if l["y"] == 1)
        exc += sum(l["a"] - l["y"] for l in v)
        prod = 1.0
        for l in v:
            prod *= l["a"]
        left_miss = T["miss"] - sum(1 for l in v if l["y"] == 0)
        if T["won"]:
            touched_won += 1
            gain -= T["contracts"] * (1 - prod)  # payout shrinks when legs are removed
        elif left_miss == 0:
            rescued.append(t)
            gain += T["contracts"] * prod  # approx payout of the shortened combo
    tab4[nm] = {"ticket_legs_vetoed": vet, "misses_removed": rem_miss, "winners_removed": rem_win,
                "excess_removed": round(exc, 2), "tickets_rescued": len(rescued),
                "won_tickets_touched": touched_won, "approx_usd_delta": round(gain, 2), "rescued": rescued}
out["ticket_counterfactuals"] = tab4
print("\n== ticket counterfactuals (all placed tickets; approx $ = rescued payout - shrunk payouts)")
for k, v in tab4.items():
    print(k, {kk: vv for kk, vv in v.items() if kk != "rescued"}, v["rescued"][:5])

# miss attribution: share of all ticket-leg misses sitting in each whistle-adverse cell
adv = collections.Counter()
allm = 0
for r in L:
    if r["y"] == 0:
        allm += 1
        if r["z"] is None:
            adv["no_crew"] += 1
        elif r["s"] == 0:
            adv["dir0"] += 1
        elif r["x"] < -T3:
            adv["adverse"] += 1
        elif r["x"] > T3:
            adv["favourable"] += 1
        else:
            adv["neutral"] += 1
out["miss_attribution"] = {"all_ticket_leg_misses": allm, **adv}
print("\n== ticket-leg misses by whistle alignment", allm, dict(adv))
# same for all ticket-legs (base shares)
base = collections.Counter()
for r in L:
    if r["z"] is None:
        base["no_crew"] += 1
    elif r["s"] == 0:
        base["dir0"] += 1
    elif r["x"] < -T3:
        base["adverse"] += 1
    elif r["x"] > T3:
        base["favourable"] += 1
    else:
        base["neutral"] += 1
out["ticket_leg_alignment_base"] = dict(base)
print("   base shares", dict(base))
for k in ("adverse", "neutral", "favourable"):
    rows = [r for r in L if r["z"] is not None and r["s"] != 0 and
            ((k == "adverse" and r["x"] < -T3) or (k == "favourable" and r["x"] > T3) or (k == "neutral" and -T3 <= r["x"] <= T3))]
    out.setdefault("ticket_leg_alignment_cells", {})[k] = cell(rows)
    print("  ", k, cell(rows))

json.dump(out, open(S + "out_s02.json", "w"), indent=1)
