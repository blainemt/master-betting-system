"""CLA-464 P1: source-status post-mortem on placed Kalshi tickets, slates 2026-12-01..2026-12-26.

Read-only. Inputs are earlier research extracts only (no database):
  CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl  (11,130 ticket-legs, status at placement, leg hit 1/0)
  CLA-300_scripts/shadow_tickets_placed_v2.jsonl      (294 tickets, stake, price)
  CLA-300_scripts/combo_grades.jsonl                  (graded combos with hit/miss/void per leg)
Outputs: CLA-464_scripts/out_p1.json and stdout tables.
"""
import json, re, math, random, collections as C

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-464_scripts/"
SEAL = "2026-12-27"
random.seed(464)

v4 = [json.loads(l) for l in open(R + "CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl")]
v4 = [r for r in v4 if r["slate"] < SEAL]
tk_meta = {r["ticket"]: r for r in map(json.loads, open(R + "CLA-300_scripts/shadow_tickets_placed_v2.jsonl"))}
cg = [json.loads(l) for l in open(R + "CLA-300_scripts/combo_grades.jsonl")]


def tid(tk):
    m = re.search(r"(S2026[A-Z0-9]+)", tk or "")
    return m.group(1) if m else None


# best graded row per ticket: fewest unfinalized legs, then latest grade time
cgt = {}
for r in cg:
    t = tid(r["tk"])
    key = (-(r["nu"] or 0), r["ga"] or "")
    if t not in cgt or key > cgt[t][0]:
        cgt[t] = (key, r)
cgt = {k: v[1] for k, v in cgt.items()}


def ask(r):
    for k in ("ask_paid", "trk_ask", "p_ref"):
        v = r.get(k)
        if v is not None and 0 < v < 1:
            return float(v)
    return None


def game(r):
    seg = r["ticker"].split("-")
    return seg[1] if len(seg) > 1 else r["ticker"]


LISTED = {"OUT", "DOUBTFUL", "QUESTIONABLE", "DTD_OTHER"}
FAM = {
    "AFTER_START_LIVE": lambda r: "PHASE_LIVE_NO_LIVE_P" in r["flags"],
    "TIPPING_0_15": lambda r: "PHASE_TIPPING" in r["flags"],
    "AFTER_START_ANY": lambda r: r["phase"] in ("live", "tipping"),
    "UNVERIFIABLE_FEED": lambda r: any(f in r["flags"] for f in ("SPORT_NOT_TRACKED", "NO_TRACKER_QUOTE", "PHASE_UNKNOWN")),
    "LOOK_STALE_90M": lambda r: "LOOK_STALE_90M" in r["flags"],
    "QUOTE_UNCHANGED_90M": lambda r: "QUOTE_UNCHANGED_90M" in r["telemetry"],
    "MODEL_STALE_6H": lambda r: "MODEL_STALE_6H" in r["telemetry"],
    "QUOTE_SETTLING": lambda r: "QUOTE_SETTLING" in r["telemetry"],
    "QUOTE_WIDE_5C": lambda r: "QUOTE_WIDE_5C" in r["telemetry"],
    "AVAIL_LISTED": lambda r: ("VOID_RISK_INJ" in r["flags"]) or (r.get("avail_tier") in LISTED),
    "STATUS_NOT_GREEN": lambda r: r["status"] != "GREEN",
    # context comparator (not a source-status flag): the known dominant failure
    "CTX_PROT_FLOOR_LT96": lambda r: r["cls"] == "floor" and r["prot"] and (ask(r) or 1) < 0.96,
}
FOLD = lambda d: "F1_dec01_12" if d <= "2026-12-12" else ("F2_dec13_20" if d <= "2026-12-20" else "F3_dec21_26")


def clustered(rows, val):
    """mean and game-clustered SE of val(row)."""
    g = C.defaultdict(list)
    for r in rows:
        g[game(r)].append(val(r))
    n = sum(len(v) for v in g.values())
    if n == 0:
        return None, None, 0, 0
    m = sum(sum(v) for v in g.values()) / n
    G = len(g)
    if G < 2:
        return m, None, n, G
    s = sum((sum(v) - m * len(v)) ** 2 for v in g.values())
    se = math.sqrt(s * G / (G - 1)) / n
    return m, se, n, G


out = {"meta": {}, "leg": {}, "ticket": {}, "fold": {}}

# ---------- unique legs (filter-then-unique, earliest placement) ----------
legs_by_key = C.defaultdict(list)
for r in v4:
    legs_by_key[(r["leg"], r["slate"])].append(r)
print("ticket-legs", len(v4), "unique legs", len(legs_by_key), "tickets", len(set(r["ticket"] for r in v4)))
print("ask source", C.Counter("ask_paid" if r.get("ask_paid") else ("trk_ask" if r.get("trk_ask") else ("p_ref" if r.get("p_ref") else "none")) for r in v4))


def uniq(pred):
    res = []
    for k, rows in legs_by_key.items():
        sel = [r for r in rows if pred(r)]
        if sel:
            res.append(min(sel, key=lambda r: r["asof_utc"]))
    return res


print("\n== Unique-leg gap by family (hit - ask, pp; game-clustered SE) ==")
print("family | n_flag G | hit% ask% gap(se) | Brier_ask | never-flagged n gap(se) | hit-mid gap(se) n")
for f, pred in FAM.items():
    fl = [r for r in uniq(pred) if ask(r) is not None]
    nf = [r for r in uniq(lambda r, p=pred: not p(r)) if ask(r) is not None]
    # legs never flagged on any ticket
    flagged_keys = set((r["leg"], r["slate"]) for r in fl)
    nf = [r for r in nf if (r["leg"], r["slate"]) not in flagged_keys]
    m1, s1, n1, g1 = clustered(fl, lambda r: r["result"] - ask(r))
    m0, s0, n0, g0 = clustered(nf, lambda r: r["result"] - ask(r))
    mm, sm, nm, gm = clustered([r for r in fl if r.get("p_ref")], lambda r: r["result"] - r["p_ref"])
    hit = sum(r["result"] for r in fl) / max(1, len(fl))
    am = sum(ask(r) for r in fl) / max(1, len(fl))
    br = sum((r["result"] - ask(r)) ** 2 for r in fl) / max(1, len(fl))
    out["leg"][f] = dict(n=n1, games=g1, hit=hit, ask=am, gap=m1, se=s1, brier_ask=br, n_ctrl=n0, gap_ctrl=m0, se_ctrl=s0,
                         gap_mid=mm, se_mid=sm, n_mid=nm)
    fmt = lambda x: "na" if x is None else "%+.1f" % (100 * x)
    fs = lambda x: "na" if x is None else "%.1f" % (100 * x)
    print("%-22s | %5d %4d | %.1f %.1f %s(%s) | %.4f | %5d %s(%s) | %s(%s) %d" % (
        f, n1, g1, 100 * hit, 100 * am, fmt(m1), fs(s1), br, n0, fmt(m0), fs(s0), fmt(mm), fs(sm), nm))

# by fold for key families
print("\n== Unique-leg gap by fold (pp, SE) ==")
for f in ("AFTER_START_ANY", "AFTER_START_LIVE", "TIPPING_0_15", "LOOK_STALE_90M", "UNVERIFIABLE_FEED", "QUOTE_SETTLING",
          "QUOTE_UNCHANGED_90M", "MODEL_STALE_6H", "AVAIL_LISTED", "CTX_PROT_FLOOR_LT96"):
    row = []
    out["fold"][f] = {}
    for fo in ("F1_dec01_12", "F2_dec13_20", "F3_dec21_26"):
        fl = [r for r in uniq(FAM[f]) if ask(r) is not None and FOLD(r["slate"]) == fo]
        m, s, n, g = clustered(fl, lambda r: r["result"] - ask(r))
        out["fold"][f][fo] = dict(n=n, gap=m, se=s)
        row.append("%s n=%d %s(%s)" % (fo[:2], n, "na" if m is None else "%+.1f" % (100 * m), "na" if s is None else "%.1f" % (100 * s)))
    print("%-22s %s" % (f, " | ".join(row)))

# by sport for after-start
print("\n== After-start unique legs by sport ==")
for sp in ("nba", "nhl", "ncaab", "nfl", "ncaaf"):
    fl = [r for r in uniq(FAM["AFTER_START_ANY"]) if ask(r) is not None and r["sport"] == sp]
    m, s, n, g = clustered(fl, lambda r: r["result"] - ask(r))
    if n:
        print(sp, n, g, "%+.1f" % (100 * m), "na" if s is None else "%.1f" % (100 * s))

# ---------- ticket-level counterfactuals ----------
tickets = C.defaultdict(list)
for r in v4:
    tickets[r["ticket"]].append(r)

agree = C.Counter()
T = []
for t, rows in tickets.items():
    g = cgt.get(t)
    won_v4 = all(r["result"] == 1 for r in rows)
    tr = g["tr"] if g else None
    nv = g["nv"] if g else None
    agree[(won_v4, tr)] += 1
    meta = tk_meta.get(t, {})
    complete = meta.get("n_legs") == meta.get("n_legs_declared")
    T.append(dict(t=t, rows=rows, won=won_v4, tr=tr, nv=nv, complete=complete, slate=rows[0]["slate"],
                  stake=meta.get("placed_stake_usd") or rows[0].get("placed_stake_usd"),
                  price=meta.get("ticket_price") or rows[0].get("ticket_price"), tag=meta.get("ticket_tag")))
print("\nticket agreement (won_v4, combo tr):", dict(agree))
print("tickets", len(T), "complete", sum(x["complete"] for x in T), "won", sum(x["won"] for x in T),
      "stake $%.2f" % sum(x["stake"] or 0 for x in T))
out["meta"]["tickets"] = len(T)
out["meta"]["won"] = sum(x["won"] for x in T)
out["meta"]["stake"] = sum(x["stake"] or 0 for x in T)
out["meta"]["agree"] = {str(k): v for k, v in agree.items()}

# unflagged empirical hit rate by ask band (for swap counterfactual)
def band(a):
    return min(19, int(a * 20))


def swap_table(pred):
    hb = C.defaultdict(lambda: [0, 0])
    for r in uniq(lambda r, p=pred: not p(r)):
        a = ask(r)
        if a is None:
            continue
        hb[band(a)][0] += r["result"]
        hb[band(a)][1] += 1
    return {b: (h + 1) / (n + 2) for b, (h, n) in hb.items()}


def prod(xs):
    p = 1.0
    for x in xs:
        p *= x
    return p


def cf(pred, label, reps=500):
    usable = [x for x in T if all(ask(r) is not None for r in x["rows"]) and len(x["rows"]) >= 2]
    h = swap_table(pred)
    res = dict(n_tickets=len(usable), with_flag=0, flag_legs=0, flag_leg_hits=0, flag_leg_miss=0,
               miss_total=0, miss_on_flag=0, rescued=0, e_null=0.0, rescued_stake=0.0, rescued_payout=0.0,
               won_with_flag=0, won_payout_lost=0.0, swap_e_gain=0.0, swap_e_loss=0.0, one_miss=0, one_miss_flag=0,
               rescued_list=[], by_fold=C.Counter(), e_by_fold=C.Counter())
    placebo_counts = [0] * reps
    for x in usable:
        rows = x["rows"]
        D = [r for r in rows if pred(r)]
        K = [r for r in rows if not pred(r)]
        miss = [r for r in rows if r["result"] == 0]
        res["miss_total"] += len(miss)
        res["miss_on_flag"] += sum(1 for r in miss if pred(r))
        if len(miss) == 1:
            res["one_miss"] += 1
            res["one_miss_flag"] += int(pred(miss[0]))
        if not D or not K:
            continue
        res["with_flag"] += 1
        res["flag_legs"] += len(D)
        res["flag_leg_hits"] += sum(r["result"] for r in D)
        res["flag_leg_miss"] += sum(1 - r["result"] for r in D)
        pk = prod(ask(r) for r in K)
        pdv = prod(ask(r) for r in D)
        e = pk * (1 - pdv)
        res["e_null"] += e
        res["e_by_fold"][FOLD(x["slate"])] += e
        resc = (not x["won"]) and all(pred(r) for r in miss)
        if resc:
            res["rescued"] += 1
            res["by_fold"][FOLD(x["slate"])] += 1
            if x["stake"] and x["price"]:
                res["rescued_stake"] += x["stake"]
                res["rescued_payout"] += x["stake"] * pdv / x["price"]
            res["rescued_list"].append(dict(t=x["t"], tag=x["tag"], slate=x["slate"], n=len(rows), nD=len(D),
                                            miss=[r["leg"] for r in miss], stake=x["stake"], price=x["price"]))
            res["swap_e_gain"] += prod(h.get(band(ask(r)), ask(r)) for r in D)
        if x["won"]:
            res["won_with_flag"] += 1
            if x["stake"] and x["price"]:
                res["won_payout_lost"] += x["stake"] / x["price"] * (1 - pdv)
            res["swap_e_loss"] += 1 - prod(h.get(band(ask(r)), ask(r)) for r in D)
        # placebo: ask-matched random drop of |D| legs from K
        Ks = sorted(K, key=ask)
        for i in range(reps):
            if len(K) < len(D):
                continue
            pool = list(K)
            drop = []
            for d in D:
                ad = ask(d)
                pool.sort(key=lambda r: (abs(ask(r) - ad), random.random()))
                drop.append(pool.pop(0))
            dropset = set(id(r) for r in drop)
            keepmiss = [r for r in rows if r["result"] == 0 and id(r) not in dropset and not pred(r)]
            flagmiss = [r for r in rows if r["result"] == 0 and pred(r)]
            # placebo ticket keeps D legs and drops matched K legs
            if (not x["won"]) and not keepmiss and not flagmiss and any(r["result"] == 0 for r in drop):
                placebo_counts[i] += 1
    pc = sorted(placebo_counts)
    res["placebo_mean"] = sum(pc) / reps
    res["placebo_p95"] = pc[int(0.95 * reps) - 1]
    res["placebo_ge_obs"] = sum(1 for c in pc if c >= res["rescued"]) / reps
    res["by_fold"] = dict(res["by_fold"])
    res["e_by_fold"] = {k: round(v, 3) for k, v in res["e_by_fold"].items()}
    out["ticket"][label] = res
    return res


print("\n== Ticket counterfactual: drop flagged legs (two-sided) ==")
print("family | tix w/flag | flag legs hit/miss | misses on flag / all | 1-miss tix: flag | rescued obs / E_null / placebo mean p95 P(pl>=obs) | won w/flag, payout lost | swap: E gain - E loss")
for f in FAM:
    r = cf(FAM[f], f)
    print("%-22s | %3d | %4d/%4d | %4d/%4d | %d/%d | %d / %.2f / %.2f %d %.2f | %d $%.2f | %+.2f -%.2f" % (
        f, r["with_flag"], r["flag_leg_hits"], r["flag_leg_miss"], r["miss_on_flag"], r["miss_total"],
        r["one_miss_flag"], r["one_miss"], r["rescued"], r["e_null"], r["placebo_mean"], r["placebo_p95"],
        r["placebo_ge_obs"], r["won_with_flag"], r["won_payout_lost"], r["swap_e_gain"], r["swap_e_loss"]))
    if r["rescued_list"]:
        for z in r["rescued_list"][:12]:
            print("     rescued:", z["slate"], z["tag"], "legs", z["n"], "dropped", z["nD"], "stake", z["stake"], "price", z["price"], "miss", z["miss"])
        print("     rescued stake $%.2f, approx payout of shortened tickets $%.2f; by fold %s; E by fold %s" % (
            r["rescued_stake"], r["rescued_payout"], r["by_fold"], r["e_by_fold"]))

# ---------- misses: attribution shares ----------
print("\n== Miss attribution across all ticket-leg misses ==")
allmiss = [r for r in v4 if r["result"] == 0]
print("ticket-leg misses", len(allmiss))
for f, pred in FAM.items():
    k = sum(1 for r in allmiss if pred(r))
    n_all = sum(1 for r in v4 if pred(r))
    print("%-22s misses %4d (%.1f%% of misses) | ticket-legs %5d (%.1f%% of ticket-legs)" % (
        f, k, 100 * k / len(allmiss), n_all, 100 * n_all / len(v4)))

# ---------- walk-forward calibration shift on unique legs ----------
print("\n== Walk-forward offset (learned on earlier slates, k=50 shrink) vs raw ask, unique legs ==")
slates = sorted(set(r["slate"] for r in v4))
for f in ("AFTER_START_ANY", "LOOK_STALE_90M", "UNVERIFIABLE_FEED", "QUOTE_SETTLING", "QUOTE_UNCHANGED_90M", "MODEL_STALE_6H", "AVAIL_LISTED"):
    pred = FAM[f]
    U = [r for r in uniq(lambda r: True) if ask(r) is not None]
    # flag on the earliest-placement copy
    l0 = l1 = 0.0
    n = 0
    acc_s = acc_n = 0
    for d in slates:
        day = [r for r in U if r["slate"] == d and pred(r)]
        off = acc_s / (acc_n + 50)
        for r in day:
            p0 = ask(r)
            p1 = min(0.995, max(0.005, p0 + off))
            l0 += (r["result"] - p0) ** 2
            l1 += (r["result"] - p1) ** 2
            n += 1
        acc_s += sum(r["result"] - ask(r) for r in day)
        acc_n += len(day)
    if n:
        print("%-22s n=%d Brier raw %.5f shifted %.5f diff %+.5f" % (f, n, l0 / n, l1 / n, (l1 - l0) / n))
        out.setdefault("wf", {})[f] = dict(n=n, b0=l0 / n, b1=l1 / n)

for k in out["ticket"]:
    out["ticket"][k].pop("rescued_list_full", None)
json.dump(out, open(OUT + "out_p1.json", "w"), indent=1, default=str)
print("\nwrote out_p1.json")
