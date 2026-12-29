"""CLA-107 analysis. Read-only over JSON / JSONL files. Standard library only.
Run: python3 -I analyze.py <section>
Sections: timing, repeat, dropoff, ladder, pairs, legs, tickets, rungs
"""
import json, glob, math, sys, re, collections, statistics as st
from datetime import datetime, timezone

ROOT = "/workspace/master-betting/"
REP = ROOT + "research/claude_architect/reports/"
OBS = REP + "CLA-079_scripts/obs.jsonl"
DSA = REP + "CLA-057_scripts/dataset_a_dedup.jsonl"
REQ = ROOT + "research/bankroll_scaling/safe_leg_requote_log.jsonl"
KMS = ROOT + "research/market_scout/combo_multiplier_mechanics_2026-12-26.json"
GB = ROOT + "research/discovery/gb145_rfq_experiments/"
RUNG_PRICE = {100: 0.0093, 250: 0.0037, 500: 0.0018, 1000: 0.0009}


def ts(s):
    if not s or not isinstance(s, str):
        return None
    s = s.strip().replace("Z", "+00:00")
    m = re.match(r"^(.*\.\d{1,6})\d*([+-]\d\d:\d\d)$", s)
    if m:
        s = m.group(1) + m.group(2)
    m = re.match(r"^(.*T\d\d:\d\d:\d\d)\.(\d{1,5})([+-]\d\d:\d\d)$", s)
    if m:
        s = m.group(1) + "." + m.group(2).ljust(6, "0") + m.group(3)
    try:
        d = datetime.fromisoformat(s)
    except Exception:
        return None
    if d.tzinfo is None:
        return None
    return d.timestamp()


def allin(p):
    return 1.0 / (p * (1 + 0.07 * (1 - p)))


def med(x):
    x = [v for v in x if v is not None]
    return st.median(x) if x else None


def q(x, f):
    x = sorted(v for v in x if v is not None)
    if not x:
        return None
    i = f * (len(x) - 1)
    lo = int(math.floor(i)); hi = min(lo + 1, len(x) - 1)
    return x[lo] + (x[hi] - x[lo]) * (i - lo)


def fmt(v, n=3):
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:.{n}f}"
    return str(v)


def load_obs():
    rows = []
    for l in open(OBS):
        r = json.loads(l)
        if not r.get("all_core") or not r.get("A") or not r.get("P"):
            continue
        r["posted"] = 1.0 / r["A"]
        r["keep"] = r["A"] / r["P"]
        r["allin"] = allin(r["P"])
        n = r.get("n") or 0
        r["prot_class"] = "PROT_ALL" if (n and r.get("n_prot") == n) else ("PROT_NONE" if not r.get("n_prot") else "PROT_MIX")
        rows.append(r)
    return rows


def pbucket(p):
    for lo, hi, name in ((0, 20, "<20"), (20, 100, "20-100"), (100, 300, "100-300"), (300, 1000, "300-1000"), (1000, 3000, "1000-3000"), (3000, 1e12, ">=3000")):
        if lo <= p < hi:
            return name


PB = ["<20", "20-100", "100-300", "300-1000", "1000-3000", ">=3000"]


def lbucket(n):
    for lo, hi, name in ((0, 11, "1-10"), (11, 26, "11-25"), (26, 41, "26-40"), (41, 61, "41-60"), (61, 91, "61-90"), (91, 999, "91+")):
        if lo <= n < hi:
            return name


LB = ["1-10", "11-25", "26-40", "41-60", "61-90", "91+"]


# ---------------------------------------------------------------- timing
def timing():
    print("== GB-145 quote latency (seconds from script start stamp; stamp has 1 s resolution)")
    lat_by_maker = collections.defaultdict(list)
    first_best = 0; n_rfq = 0; upd = 0; nq_all = 0; spread = []
    for f in ("rfq_round1_results.json", "rfq_round2_results.json"):
        for r in json.load(open(GB + f)):
            t0 = ts(r.get("ts_pt"))
            qs = r.get("quotes") or []
            if not qs or t0 is None:
                continue
            n_rfq += 1
            rows = []
            for x in qs:
                c = ts(x.get("created_ts")); u = ts(x.get("updated_ts"))
                p = 1 - float(x["no_bid_dollars"])
                nq_all += 1
                if c is not None and u is not None and abs(u - c) > 0.001:
                    upd += 1
                rows.append((c, p, x.get("creator_id", "")[:8]))
                lat_by_maker[x.get("creator_id", "")[:8]].append(c - t0)
            rows.sort()
            spread.append(rows[-1][0] - rows[0][0])
            best = min(rows, key=lambda z: z[1])
            if best[0] == rows[0][0]:
                first_best += 1
    print("rfqs", n_rfq, "quotes", nq_all, "quotes with updated_ts != created_ts", upd)
    print("first-in-time quote was best on", first_best, "of", n_rfq)
    print("spread between first and last quote creation: median %.3f s, p90 %.3f s, max %.3f s" % (med(spread), q(spread, 0.9), max(spread)))
    for m, v in sorted(lat_by_maker.items(), key=lambda z: -len(z[1])):
        print("  maker", m, "n", len(v), "median latency %.2f" % med(v), "min %.2f max %.2f" % (min(v), max(v)))

    print("\n== requote log: age of the best quote when read / accepted")
    ages_q = []; ages_acc = []; rows_acc = []
    skip_ages = []; skip_why = collections.Counter()
    for l in open(REQ):
        try:
            d = json.loads(l)
        except Exception:
            continue
        ev = d.get("event")
        if ev == "quotes" and d.get("age_s") is not None:
            ages_q.append(float(d["age_s"]))
        if ev in ("accept_fill", "accept_fill_reconstructed"):
            a = d.get("quote_age_s", d.get("age_s"))
            if a is not None:
                ages_acc.append(float(a))
                rows_acc.append((float(a), d.get("pct_of_posted") or d.get("filled_pct_of_posted"), d.get("posted_mult")))
        if ev == "skip":
            for b in d.get("best") or []:
                if b.get("age") is not None:
                    skip_ages.append(float(b["age"]))
                for w in b.get("why") or []:
                    skip_why[re.sub(r"\d+", "N", w)] += 1
    for name, v in (("quotes events age_s", ages_q), ("accepted quote age", ages_acc), ("skip best age", skip_ages)):
        if v:
            print(name, "n", len(v), "p10 %.1f median %.1f p90 %.1f max %.1f" % (q(v, 0.1), med(v), q(v, 0.9), max(v)))
    print("skip reasons:", skip_why.most_common(12))
    lo = [r for r in rows_acc if r[0] < 20 and r[1]]; hi = [r for r in rows_acc if r[0] >= 20 and r[1]]
    print("accepted with age<20s: n", len(lo), "median pct_of_posted", fmt(med([r[1] for r in lo])), "| age>=20s: n", len(hi), fmt(med([r[1] for r in hi])))

    print("\n== receipts: time from accepted quote creation to fill; quote_age_s")
    gaps = []; qa = []; by_rung = collections.defaultdict(list)
    for f in sorted(glob.glob(ROOT + "data/real_bets/*.json")):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        cq = d.get("chosen_quote") or {}
        c = ts(cq.get("created_ts")); u = ts(cq.get("updated_ts"))
        ft = None
        for fl in d.get("fills") or []:
            if isinstance(fl, dict):
                ft = ts(fl.get("created_time")) or ft
        if ft is None and isinstance(d.get("order"), dict):
            ft = ts(d["order"].get("created_time"))
        if c is not None and ft is not None:
            g = ft - c
            if -5 < g < 3600:
                gaps.append(g)
                pm = d.get("posted_mult")
                if pm:
                    by_rung[pbucket(float(pm))].append(g)
        if d.get("quote_age_s") is not None:
            try:
                qa.append(float(d["quote_age_s"]))
            except Exception:
                pass
    print("accepted-quote age at fill: n", len(gaps), "p10 %.1f median %.1f p90 %.1f max %.1f" % (q(gaps, 0.1), med(gaps), q(gaps, 0.9), max(gaps)))
    for b in PB:
        if by_rung.get(b):
            print("  posted", b, "n", len(by_rung[b]), "median age %.1f s" % med(by_rung[b]))
    if qa:
        print("quote_age_s field: n", len(qa), "median %.1f p90 %.1f" % (med(qa), q(qa, 0.9)))


# ---------------------------------------------------------------- repeat RFQs of the same combo market
def repeat():
    rfq2mve = {}
    obs = collections.defaultdict(list)
    for l in open(REQ):
        try:
            d = json.loads(l)
        except Exception:
            continue
        if d.get("rfq") and d.get("mve"):
            rfq2mve[d["rfq"]] = d["mve"]
    for l in open(REQ):
        try:
            d = json.loads(l)
        except Exception:
            continue
        t = ts(d.get("ts_pt")) or ts(d.get("ts_rfq"))
        mve = d.get("mve") or rfq2mve.get(d.get("rfq"))
        price = None
        if d.get("best_yes") is not None:
            price = float(d["best_yes"])
        elif d.get("fill_yes_price") is not None:
            price = float(d["fill_yes_price"])
        if mve and price and t:
            obs[mve].append((t, price, d.get("rfq"), d.get("event"), d.get("posted_mult"), d.get("source")))
    n_multi = 0; res = []
    for mve, v in obs.items():
        rf = {}
        for t, p, r, ev, pm, src in sorted(v):
            if r not in rf:
                rf[r] = (t, p, pm, src)
            else:
                rf[r] = (rf[r][0], min(rf[r][1], p), rf[r][2] or pm, src)
        if len(rf) < 2:
            continue
        n_multi += 1
        seq = sorted(rf.values())
        t0, p0, pm0, src = seq[0]
        for t1, p1, pm1, _ in seq[1:]:
            res.append((t1 - t0, p0, p1, math.log(p0 / p1), pm0 or pm1, src))
    print("combo markets with 2+ distinct RFQs carrying a price:", n_multi, "pairs", len(res))
    if not res:
        return
    same = sum(1 for r in res if abs(r[3]) < 1e-9); better = sum(1 for r in res if r[3] > 1e-9); worse = sum(1 for r in res if r[3] < -1e-9)
    print("later RFQ best price: same", same, "better", better, "worse", worse)
    for lo, hi in ((0, 60), (60, 300), (300, 1800), (1800, 1e9)):
        g = [r for r in res if lo <= r[0] < hi]
        if g:
            print("  gap %5.0f-%6.0f s: n %2d same %2d better %2d worse %2d median ln gain %+.3f" % (lo, min(hi, 99999), len(g), sum(1 for r in g if abs(r[3]) < 1e-9), sum(1 for r in g if r[3] > 1e-9), sum(1 for r in g if r[3] < -1e-9), med([r[3] for r in g])))
    for r in sorted(res, key=lambda z: -abs(z[3]))[:12]:
        print("   gap %.0fs  %.4f -> %.4f  ln gain %+.3f posted %s src %s" % (r[0], r[1], r[2], r[3], r[4], r[5]))

    rounds = json.load(open(ROOT + "research/market_scout/large_parlay/rounds_dataset.json"))
    g = collections.defaultdict(list)
    for r in rounds:
        t = ts(r.get("ts"))
        if t and r.get("q") and r.get("posted"):
            g[(r.get("src"), r.get("tag"), round(float(r["posted"]), 1), r.get("n"))].append((t, float(r["q"]), r.get("nq")))
    pairs = []
    for k, v in g.items():
        if len(v) >= 2:
            v.sort()
            for t1, q1, _ in v[1:]:
                pairs.append((t1 - v[0][0], math.log(q1 / v[0][1]), k))
    print("rounds_dataset: same src+tag+posted+n quoted 2+ times:", len(pairs))
    if pairs:
        print("  same", sum(1 for p in pairs if abs(p[1]) < 1e-9), "better", sum(1 for p in pairs if p[1] > 1e-9), "worse", sum(1 for p in pairs if p[1] < -1e-9), "median gap s %.0f" % med([p[0] for p in pairs]), "median ln gain %+.3f" % med([p[1] for p in pairs]))


# ---------------------------------------------------------------- dropoff
def comp_count(quotes, tol):
    qs = sorted(x for x in quotes if x and x > 0)
    if not qs:
        return None
    return sum(1 for x in qs if x <= qs[0] * tol)


def dropoff():
    rows = load_obs()
    print("core obs", len(rows), collections.Counter(r["src"] for r in rows), collections.Counter(r["prot_class"] for r in rows))
    print("\n== by posted bucket x PROT class: n | median legs | median nq | share nq<=2 | median quotes within 1.25x of best | median 2nd/best gap | median keep | share P<=0.0010")
    for pc in ("ALL", "PROT_ALL", "PROT_MIX", "PROT_NONE"):
        for b in PB:
            g = [r for r in rows if pbucket(r["posted"]) == b and (pc == "ALL" or r["prot_class"] == pc)]
            if not g:
                continue
            nq = [(r.get("nq") if r.get("nq") else (len(r["quotes"]) if len(r.get("quotes") or []) > 1 else None)) for r in g]
            nqv = [x for x in nq if x]
            cc = [comp_count(r["quotes"], 1.25) for r in g if len(r.get("quotes") or []) >= 2]
            gap = []
            for r in g:
                qs = sorted(r.get("quotes") or [])
                if len(qs) >= 2 and qs[0] > 0:
                    gap.append(qs[1] / qs[0] - 1)
            print("%-9s %-9s n %3d legs %5s nq %4s (n=%d) nq<=2 %5s comp1.25 %4s (n=%d) gap2 %6s keep %6s floor %5s" % (
                pc, b, len(g), fmt(med([r["n"] for r in g if r.get("n")]), 0), fmt(med(nqv), 1), len(nqv),
                fmt(sum(1 for x in nqv if x <= 2) / len(nqv), 2) if nqv else "-", fmt(med(cc), 1), len(cc), fmt(med(gap), 3), fmt(med([r["keep"] for r in g]), 3),
                fmt(sum(1 for r in g if r["P"] <= 0.00105) / len(g), 2)))
    print("\n== keep by leg-count bucket within posted bucket (median keep, n)")
    print("posted     " + "  ".join("%-12s" % l for l in LB))
    for b in PB:
        cells = []
        for lb in LB:
            g = [r["keep"] for r in rows if pbucket(r["posted"]) == b and r.get("n") and lbucket(r["n"]) == lb]
            cells.append("%5s (%3d)  " % (fmt(med(g), 3), len(g)))
        print("%-10s " % b + "  ".join(cells))
    print("\n== nq by leg-count bucket (median nq, share nq<=2, n with nq)")
    for lb in LB:
        g = [r for r in rows if r.get("n") and lbucket(r["n"]) == lb]
        nqv = [(r.get("nq") if r.get("nq") else (len(r["quotes"]) if len(r.get("quotes") or []) > 1 else None)) for r in g]
        nqv = [x for x in nqv if x]
        if nqv:
            print(lb, "n", len(g), "nq median", med(nqv), "min", min(nqv), "share<=2 %.2f" % (sum(1 for x in nqv if x <= 2) / len(nqv)), "n_nq", len(nqv))
    print("\n== dominant band (largest share of ln posted) x posted bucket: median keep (n)")
    bands = ["lt80", "b80_85", "b85_90", "b90_95", "b95_98", "gt98"]
    print("posted     " + "  ".join("%-12s" % l for l in bands))
    for b in PB:
        cells = []
        for bd in bands:
            g = []
            for r in rows:
                bl = r.get("band_ln") or {}
                if not bl or pbucket(r["posted"]) != b:
                    continue
                dom = max(bl.items(), key=lambda z: z[1])[0]
                if dom == bd:
                    g.append(r["keep"])
            cells.append("%5s (%3d)  " % (fmt(med(g), 3), len(g)))
        print("%-10s " % b + "  ".join(cells))
    print("\n== winning maker by posted bucket (rows with a maker id)")
    for b in PB:
        c = collections.Counter(r["maker"] for r in rows if r.get("maker") and pbucket(r["posted"]) == b)
        if c:
            print(b, dict(c.most_common(6)))
    print("\n== winning maker by PROT class, posted>=20")
    for pc in ("PROT_ALL", "PROT_MIX", "PROT_NONE"):
        c = collections.Counter(r["maker"] for r in rows if r.get("maker") and r["posted"] >= 20 and r["prot_class"] == pc)
        print(pc, dict(c.most_common(6)))
    print("\n== requote log: rfq_variant rows and whether any priced row exists for the same RFQ id")
    priced = set(); variants = []
    for l in open(REQ):
        try:
            d = json.loads(l)
        except Exception:
            continue
        ev = d.get("event")
        if ev == "rfq_variant":
            variants.append(d)
        elif d.get("rfq") and (d.get("best_yes") is not None or d.get("fill_yes_price") is not None or d.get("n_quotes")):
            priced.add(d["rfq"])
    c = collections.defaultdict(lambda: [0, 0])
    for d in variants:
        pm = d.get("posted_mult")
        if not pm:
            continue
        b = pbucket(float(pm))
        c[b][0] += 1
        if d.get("rfq") in priced:
            c[b][1] += 1
    for b in PB:
        if b in c:
            print(b, "variants", c[b][0], "with a priced row", c[b][1])


# ---------------------------------------------------------------- ladder
def ladder():
    rows = [r for r in load_obs() if r.get("tag") and r.get("day")]
    groups = collections.defaultdict(list)
    for r in rows:
        pre = re.sub(r"_(\d+X?|MAX|\d+x)(_B)?$", "", r["tag"])
        if pre == r["tag"]:
            continue
        groups[(r["day"], pre)].append(r)
    seg = collections.defaultdict(list)
    print("== within-wave ladders (same day and tag prefix), sorted by posted; slope = d ln(quote) / d ln(posted) between neighbours")
    for (day, pre), g in sorted(groups.items()):
        if len(g) < 2:
            continue
        g.sort(key=lambda r: r["posted"])
        tsv = [ts(r.get("ts")) for r in g if ts(r.get("ts"))]
        span = (max(tsv) - min(tsv)) / 60 if len(tsv) >= 2 else None
        pc = collections.Counter(r["prot_class"] for r in g).most_common(1)[0][0]
        line = []
        for i, r in enumerate(g):
            s = ""
            if i:
                p0 = g[i - 1]
                du = math.log(r["posted"] / p0["posted"])
                if du > 0.25:
                    sl = math.log(p0["P"] / r["P"]) / du
                    s = " slope %.2f" % sl
                    mid = math.sqrt(r["posted"] * p0["posted"])
                    seg[(pc if pc == "PROT_ALL" else "OTHER", pbucket(mid))].append(sl)
                    seg[("ALL", pbucket(mid))].append(sl)
            line.append("[%s n%d posted %.0f P %.4f allin %.0f keep %.2f mk %s%s]" % (r["tag"].replace(pre, ""), r.get("n") or 0, r["posted"], r["P"], r["allin"], r["keep"], (r.get("maker") or "-")[:4], s))
        if day >= "2026-12-20" or len(g) >= 4:
            print(day, pre, pc, "span_min", fmt(span, 1), "in_game", any(r.get("in_game") for r in g))
            for x in line:
                print("    ", x)
    print("\n== slope between neighbouring rungs by midpoint posted bucket")
    for k in ("ALL", "PROT_ALL", "OTHER"):
        for b in PB:
            v = seg.get((k, b))
            if v:
                print("%-9s %-10s n %2d median %.2f p25 %.2f p75 %.2f share<=0.10 %.2f share<0 %.2f" % (k, b, len(v), med(v), q(v, 0.25), q(v, 0.75), sum(1 for x in v if x <= 0.10) / len(v), sum(1 for x in v if x < 0) / len(v)))


# ---------------------------------------------------------------- pairs (KMS-14 nested pairs)
def pairs():
    d = json.load(open(KMS))
    P = d["pairs_detail"]
    core = ("KXNBA", "KXNFL", "KXNHL", "KXNCAAMB", "KXNCAAF", "KXMLB", "KXNCAAB")
    P = [p for p in P if all(any(a.startswith(c) for c in core) for a in p.get("added", [])) and not p.get("dup_of_quote")]
    print("core nested pairs", len(P))

    def band(a):
        if a < 0.80: return "<80"
        if a < 0.85: return "80-85"
        if a < 0.90: return "85-90"
        if a < 0.95: return "90-95"
        return "95+"
    def bb(x):
        return pbucket(x)
    print("== retention (real lift / theoretical lift) by base posted bucket x added-leg band; single-band additions only")
    cell = collections.defaultdict(list)
    for p in P:
        bs = set(band(a) for a in p["added_asks"])
        if len(bs) != 1:
            continue
        cell[(bb(p["base_posted"]), bs.pop())].append(p)
    for b in PB:
        for bd in ("<80", "80-85", "85-90", "90-95", "95+"):
            g = cell.get((b, bd))
            if g:
                ret = [x["retention"] for x in g]
                el = [math.log(x["real_lift"]) / math.log(x["theo_lift"]) for x in g if x["real_lift"] > 0 and x["theo_lift"] > 1]
                print("base %-10s add %-6s n %2d median retention %.3f elasticity %.2f share lift<=1 %.2f same_game %d base legs median %s" % (b, bd, len(g), med(ret), med(el), sum(1 for x in g if x["real_lift"] <= 1.0) / len(g), sum(1 for x in g if x.get("relation") == "same_game"), fmt(med([x["base_n"] for x in g]), 0)))
    print("== by base leg count")
    for lb in LB:
        g = [p for p in P if lbucket(p["base_n"]) == lb]
        if g:
            el = [math.log(x["real_lift"]) / math.log(x["theo_lift"]) for x in g if x["real_lift"] > 0 and x["theo_lift"] > 1]
            print("base legs %-6s n %3d median elasticity %.2f median base posted %.0f share lift<=1 %.2f" % (lb, len(g), med(el), med([x["base_posted"] for x in g]), sum(1 for x in g if x["real_lift"] <= 1.0) / len(g)))
    print("== by base quote price (where is the floor)")
    for lo, hi in ((0.01, 1), (0.004, 0.01), (0.002, 0.004), (0.0012, 0.002), (0, 0.0012)):
        g = [p for p in P if lo <= 1.0 / p["base_mult"] < hi]
        if g:
            el = [math.log(x["real_lift"]) / math.log(x["theo_lift"]) for x in g if x["real_lift"] > 0 and x["theo_lift"] > 1]
            print("base price [%.4f, %.4f) n %3d median elasticity %.2f share zero-or-negative lift %.2f" % (lo, hi, len(g), med(el), sum(1 for x in g if x["real_lift"] <= 1.0) / len(g)))


# ---------------------------------------------------------------- legs
TEAM_SUFFIX = ("GAME", "SPREAD", "TOTAL", "TEAMTOTAL")


def leg_class(r):
    s = r["series"]
    side = r["side"]
    if "PROT" in s:
        return "PROT_YES" if side == "yes" else "PROT_NO"
    if any(s.endswith(x) for x in TEAM_SUFFIX):
        return "TEAM_YES" if side == "yes" else "TEAM_NO"
    return "PLAYER_YES_STD" if side == "yes" else "PLAYER_NO"


def lband(a):
    if 0.80 <= a < 0.85: return "80-85"
    if 0.85 <= a < 0.90: return "85-90"
    if 0.90 <= a < 0.95: return "90-95"
    if 0.95 <= a <= 0.98: return "95-98"
    return None


def load_legs():
    core = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb", "cbb", "cfb", "ncaamb"}
    rows = []; sp = collections.Counter()
    for l in open(DSA):
        r = json.loads(l)
        sp[r.get("sport")] += 1
        if r.get("ask") is None or r.get("y") is None or (r.get("sport") or "").lower() not in core:
            continue
        b = lband(float(r["ask"]))
        if not b:
            continue
        r["band"] = b; r["cls"] = leg_class(r); r["ask"] = float(r["ask"]); r["y"] = int(r["y"])
        rows.append(r)
    return rows, sp


def clus_se(rows):
    by = collections.defaultdict(lambda: [0.0, 0])
    for r in rows:
        by[r["date"]][0] += r["y"] - r["ask"]; by[r["date"]][1] += 1
    n = len(rows); G = len(by)
    if G < 2:
        return None
    mean = sum(v[0] for v in by.values()) / n
    s = sum((v[0] - v[1] * mean) ** 2 for v in by.values())
    return math.sqrt(s * G / (G - 1)) / n


def kappa(h, a):
    if not h or h <= 0 or h >= 1 or a >= 1:
        return None
    return math.log(1 / h) / math.log(1 / a)


def legs():
    rows, sp = load_legs()
    print("sports in file:", dict(sp))
    dates = sorted(set(r["date"] for r in rows))
    print("priced settled core legs 80-98c:", len(rows), "dates", len(dates), dates[0], dates[-1])
    print(collections.Counter(r["cls"] for r in rows))
    print("\n== in-sample by class x band: n, dates, mean ask, hit, hit-ask pts (day-clustered SE), Brier(ask), kappa")
    for c in ("PROT_YES", "PLAYER_YES_STD", "PLAYER_NO", "TEAM_YES", "TEAM_NO", "ALL"):
        for b in ("80-85", "85-90", "90-95", "95-98", "80-98"):
            g = [r for r in rows if (c == "ALL" or r["cls"] == c) and (b == "80-98" or r["band"] == b)]
            if len(g) < 25:
                continue
            a = sum(r["ask"] for r in g) / len(g); h = sum(r["y"] for r in g) / len(g)
            br = sum((r["y"] - r["ask"]) ** 2 for r in g) / len(g)
            se = clus_se(g)
            print("%-15s %-6s n %4d d %2d ask %.4f hit %.4f gap %+5.2f (%s) brier %.4f kappa %s" % (c, b, len(g), len(set(r["date"] for r in g)), a, h, 100 * (h - a), fmt(100 * se if se else None, 2), br, fmt(kappa(h, a), 2)))
    print("\n== chronological walk-forward (expanding window by date; first 12 dates burn-in)")
    K = 150.0
    by_date = collections.defaultdict(list)
    for r in rows:
        by_date[r["date"]].append(r)
    acc = collections.defaultdict(lambda: [0.0, 0])
    test = []
    for i, d in enumerate(dates):
        if i >= 12:
            for r in by_date[d]:
                k = (r["cls"], r["band"])
                s, n = acc[k]
                off = s / (n + K)
                kc = (r["cls"],)
                s2, n2 = acc[kc]
                r2 = dict(r)
                r2["p_adj"] = min(0.995, max(0.5, r["ask"] + off))
                r2["prior_gap_cell"] = (s / n) if n >= 100 else None
                r2["prior_n_cell"] = n
                r2["prior_gap_cls"] = (s2 / n2) if n2 >= 150 else None
                test.append(r2)
        for r in by_date[d]:
            for k in ((r["cls"], r["band"]), (r["cls"],)):
                acc[k][0] += r["y"] - r["ask"]; acc[k][1] += 1
    n = len(test)
    print("test legs", n, "test dates", len(set(r["date"] for r in test)), "hit %.4f mean ask %.4f" % (sum(r["y"] for r in test) / n, sum(r["ask"] for r in test) / n))
    print("Brier ask %.5f | ask+cell offset %.5f | base rate %.5f" % (sum((r["y"] - r["ask"]) ** 2 for r in test) / n, sum((r["y"] - r["p_adj"]) ** 2 for r in test) / n, sum((r["y"] - sum(x["y"] for x in test) / n) ** 2 for r in test) / n))
    print("log loss ask %.5f | adj %.5f" % (-sum(math.log(r["ask"] if r["y"] else 1 - r["ask"]) for r in test) / n, -sum(math.log(r["p_adj"] if r["y"] else 1 - r["p_adj"]) for r in test) / n))
    print("\n== test period by class x band")
    tk = {}
    for c in ("PROT_YES", "PLAYER_YES_STD", "PLAYER_NO", "TEAM_YES", "TEAM_NO", "ALL"):
        for b in ("80-85", "85-90", "90-95", "95-98", "80-98"):
            g = [r for r in test if (c == "ALL" or r["cls"] == c) and (b == "80-98" or r["band"] == b)]
            if len(g) < 25:
                continue
            a = sum(r["ask"] for r in g) / len(g); h = sum(r["y"] for r in g) / len(g)
            se = clus_se(g)
            tk[(c, b)] = (len(g), a, h, kappa(h, a))
            print("%-15s %-6s n %4d d %2d ask %.4f hit %.4f gap %+5.2f (%s) brier_ask %.4f brier_adj %.4f kappa %s" % (c, b, len(g), len(set(r["date"] for r in g)), a, h, 100 * (h - a), fmt(100 * se if se else None, 2), sum((r["y"] - r["ask"]) ** 2 for r in g) / len(g), sum((r["y"] - r["p_adj"]) ** 2 for r in g) / len(g), fmt(kappa(h, a), 2)))
    print("\n== does a class's PRIOR record predict its later record? (selection rule fixed before each test date)")
    for name, f in (("cell prior gap >= +0.5 pt (n>=100)", lambda r: r["prior_gap_cell"] is not None and r["prior_gap_cell"] >= 0.005),
                    ("cell prior gap in (-0.5,+0.5)", lambda r: r["prior_gap_cell"] is not None and -0.005 < r["prior_gap_cell"] < 0.005),
                    ("cell prior gap <= -0.5 pt", lambda r: r["prior_gap_cell"] is not None and r["prior_gap_cell"] <= -0.005),
                    ("cell prior gap <= -2 pt", lambda r: r["prior_gap_cell"] is not None and r["prior_gap_cell"] <= -0.02),
                    ("no prior (n<100)", lambda r: r["prior_gap_cell"] is None)):
        g = [r for r in test if f(r)]
        if g:
            a = sum(r["ask"] for r in g) / len(g); h = sum(r["y"] for r in g) / len(g); se = clus_se(g)
            print("%-36s n %4d ask %.4f hit %.4f gap %+5.2f (%s) kappa %s" % (name, len(g), a, h, 100 * (h - a), fmt(100 * se if se else None, 2), fmt(kappa(h, a), 2)))
    print("\n== calibration of the ask in the test period (deciles of ask)")
    for lo in (0.80, 0.82, 0.84, 0.86, 0.88, 0.90, 0.92, 0.94, 0.96):
        g = [r for r in test if lo <= r["ask"] < lo + 0.02 or (lo == 0.96 and r["ask"] == 0.98)]
        if g:
            a = sum(r["ask"] for r in g) / len(g); h = sum(r["y"] for r in g) / len(g)
            print("ask %.2f-%.2f n %4d mean ask %.4f hit %.4f gap %+5.2f" % (lo, lo + 0.02, len(g), a, h, 100 * (h - a)))
    json.dump({"%s|%s" % k: v for k, v in tk.items()}, open(REP + "CLA-107_scripts/leg_test_cells.json", "w"), indent=1)


# ---------------------------------------------------------------- tickets
def tickets():
    rows = [r for r in load_obs() if r["src"] == "fill" and r.get("day") and (r.get("outcome") or {}).get("lg_complete")]
    legs_rows, _ = load_legs()
    by_date = collections.defaultdict(list)
    for r in legs_rows:
        by_date[r["date"]].append(r)
    dates = sorted(by_date)
    print("graded core fills with asks:", len(rows), "days", len(set(r["day"] for r in rows)))
    out = []
    for r in sorted(rows, key=lambda z: z["day"]):
        prior = [x for d in dates if d < r["day"] for x in by_date[d]]
        if len(prior) < 500:
            continue
        a = sum(x["ask"] for x in prior) / len(prior); h = sum(x["y"] for x in prior) / len(prior)
        k = kappa(h, a) or 1.0
        o = r["outcome"]
        nl = o.get("lg_n_legs") or r.get("n") or 0
        exp_miss_ask = None
        if r.get("mean_ask") and r.get("n"):
            exp_miss_ask = r["n"] * (1 - r["mean_ask"])
        out.append({"day": r["day"], "tag": r.get("tag"), "n": r.get("n"), "posted": r["posted"], "P": r["P"], "allin": r["allin"], "prot": r["prot_class"],
                    "p_ask": r["A"], "p_k": r["A"] ** k, "kappa_prior": k, "miss": o.get("lg_n_miss"), "won": 1 if o.get("lg_n_miss") == 0 and not o.get("lg_n_void") else (1 if o.get("won") else 0),
                    "exp_miss": exp_miss_ask})
    n = len(out)
    print("walk-forward test tickets", n, "days", len(set(o["day"] for o in out)), "kappa_prior range %.3f-%.3f" % (min(o["kappa_prior"] for o in out), max(o["kappa_prior"] for o in out)))
    w = sum(o["won"] for o in out)
    print("wins", w, "expected at ask product %.2f" % sum(o["p_ask"] for o in out), "expected at ask^kappa_prior %.2f" % sum(o["p_k"] for o in out), "expected at fill price %.2f" % sum(o["P"] for o in out))
    print("Brier: ask product %.5f | ask^kappa %.5f | fill price %.5f | zero %.5f" % (sum((o["won"] - o["p_ask"]) ** 2 for o in out) / n, sum((o["won"] - o["p_k"]) ** 2 for o in out) / n, sum((o["won"] - o["P"]) ** 2 for o in out) / n, sum(o["won"] ** 2 for o in out) / n))
    print("\n== by all-in rung class: n, wins, expected(ask), expected(ask^k), misses actual / expected at ask, share <=1 miss")
    for lo, hi, name in ((0, 50, "<50x"), (50, 175, "100x rung (50-175)"), (175, 375, "250x rung (175-375)"), (375, 750, "500x rung (375-750)"), (750, 1e9, "1000x rung (750+)")):
        g = [o for o in out if lo <= o["allin"] < hi]
        if not g:
            continue
        gm = [o for o in g if o["miss"] is not None and o["exp_miss"]]
        print("%-22s n %3d wins %d exp_ask %.2f exp_k %.2f | miss %s / %s ratio %s | <=1 miss %d | median legs %s median posted %.0f" % (name, len(g), sum(o["won"] for o in g), sum(o["p_ask"] for o in g), sum(o["p_k"] for o in g), sum(o["miss"] for o in gm), fmt(sum(o["exp_miss"] for o in gm), 1), fmt(sum(o["miss"] for o in gm) / sum(o["exp_miss"] for o in gm), 2) if gm else "-", sum(1 for o in g if o["miss"] is not None and o["miss"] <= 1), fmt(med([o["n"] for o in g if o["n"]]), 0), med([o["posted"] for o in g])))
    print("\n== by PROT class")
    for pc in ("PROT_ALL", "PROT_MIX", "PROT_NONE"):
        g = [o for o in out if o["prot"] == pc]
        gm = [o for o in g if o["miss"] is not None and o["exp_miss"]]
        if g:
            print("%-9s n %3d wins %d exp_ask %.2f | misses %s / %s ratio %s | median misses %s median legs %s" % (pc, len(g), sum(o["won"] for o in g), sum(o["p_ask"] for o in g), sum(o["miss"] for o in gm), fmt(sum(o["exp_miss"] for o in gm), 1), fmt(sum(o["miss"] for o in gm) / sum(o["exp_miss"] for o in gm), 2) if gm else "-", fmt(med([o["miss"] for o in gm]), 1), fmt(med([o["n"] for o in g if o["n"]]), 0)))
    print("\n== by leg count")
    for lb in LB:
        g = [o for o in out if o["n"] and lbucket(o["n"]) == lb]
        gm = [o for o in g if o["miss"] is not None and o["exp_miss"]]
        if g:
            print("%-6s n %3d wins %d exp_ask %.2f | miss ratio %s | median misses %s | min misses %s" % (lb, len(g), sum(o["won"] for o in g), sum(o["p_ask"] for o in g), fmt(sum(o["miss"] for o in gm) / sum(o["exp_miss"] for o in gm), 2) if gm else "-", fmt(med([o["miss"] for o in gm]), 1), min([o["miss"] for o in gm]) if gm else "-"))


# ---------------------------------------------------------------- rungs
def rungs():
    rows = load_obs()
    pre = [r for r in rows if not r.get("in_game")]
    print("core obs", len(rows), "not flagged in-game", len(pre))
    print("== share of quotes at or below the $5 rung price, by posted band (not in-game); ALL | PROT_ALL | recent (Dec 16-26)")
    edges = [50, 100, 150, 200, 300, 400, 600, 800, 1200, 1600, 2400, 3200, 4800, 6400, 1e12]
    for i in range(len(edges) - 1):
        lo, hi = edges[i], edges[i + 1]
        out = "%6.0f-%-6s" % (lo, ("%.0f" % hi) if hi < 1e11 else "up")
        for name, g in (("ALL", [r for r in pre if lo <= r["posted"] < hi]), ("PROT", [r for r in pre if lo <= r["posted"] < hi and r["prot_class"] == "PROT_ALL"]), ("REC", [r for r in pre if lo <= r["posted"] < hi and (r.get("day") or "") >= "2026-12-16"])):
            if g:
                out += " | %s n %3d " % (name, len(g)) + " ".join("%4.2f" % (sum(1 for r in g if r["P"] <= RUNG_PRICE[k] + 1e-9) / len(g)) for k in (100, 250, 500, 1000)) + " keep %.2f" % med([r["keep"] for r in g])
            else:
                out += " | %s n   0 " % name + " " * 24
        print(out)
    print("\n== posted multiple of quotes that landed inside each rung (price at or below the rung price, above the next rung price)")
    nxt = {100: 0.0037, 250: 0.0018, 500: 0.0009, 1000: 0.0}
    for k in (100, 250, 500, 1000):
        for name, g in (("ALL", pre), ("PROT_ALL", [r for r in pre if r["prot_class"] == "PROT_ALL"]), ("NOT_PROT_ALL", [r for r in pre if r["prot_class"] != "PROT_ALL"]), ("REC_DEC16+", [r for r in pre if (r.get("day") or "") >= "2026-12-16"])):
            gg = [r for r in g if nxt[k] + 1e-9 < r["P"] <= RUNG_PRICE[k] + 1e-9]
            if gg:
                print("%5dx %-13s n %3d posted p10 %.0f p25 %.0f median %.0f p75 %.0f | legs median %s | keep median %.2f | min posted %.0f" % (k, name, len(gg), q([r["posted"] for r in gg], 0.1), q([r["posted"] for r in gg], 0.25), med([r["posted"] for r in gg]), q([r["posted"] for r in gg], 0.75), fmt(med([r["n"] for r in gg if r.get("n")]), 0), med([r["keep"] for r in gg]), min(r["posted"] for r in gg)))
    print("\n== lowest posted multiple with P(quote reaches rung) >= 50% and >= 80% (logistic in ln posted, all not-in-game obs with posted >= 20; day-level leave-one-out range)")
    def fit(g, k):
        xs = [math.log(r["posted"]) for r in g]; ys = [1 if r["P"] <= RUNG_PRICE[k] + 1e-9 else 0 for r in g]
        if sum(ys) < 5 or sum(ys) > len(ys) - 5:
            return None
        mx = sum(xs) / len(xs)
        b0, b1 = 0.0, 1.0
        for _ in range(60):
            g0 = g1 = h00 = h01 = h11 = 0.0
            for x, y in zip(xs, ys):
                z = b0 + b1 * (x - mx); p = 1 / (1 + math.exp(-max(-30, min(30, z))))
                g0 += y - p; g1 += (y - p) * (x - mx)
                w = p * (1 - p) + 1e-9
                h00 += w; h01 += w * (x - mx); h11 += w * (x - mx) ** 2
            h00 += 1e-3; h11 += 1e-3
            det = h00 * h11 - h01 * h01
            b0 += (h11 * g0 - h01 * g1) / det; b1 += (-h01 * g0 + h00 * g1) / det
        if b1 <= 0:
            return None
        return (math.exp(mx - b0 / b1), math.exp(mx + (math.log(4) - b0) / b1), b1)
    base = [r for r in pre if r["posted"] >= 20]
    days = sorted(set(r.get("day") for r in base if r.get("day")))
    for k in (100, 250, 500, 1000):
        for name, g in (("ALL", base), ("PROT_ALL", [r for r in base if r["prot_class"] == "PROT_ALL"]), ("REC_DEC16+", [r for r in base if (r.get("day") or "") >= "2026-12-16"])):
            f = fit(g, k)
            if not f:
                print("%5dx %-11s n %3d reached %3d : no stable fit" % (k, name, len(g), sum(1 for r in g if r["P"] <= RUNG_PRICE[k] + 1e-9)))
                continue
            loo = []
            if name == "ALL":
                for d in days:
                    ff = fit([r for r in g if r.get("day") != d], k)
                    if ff:
                        loo.append(ff[0])
            print("%5dx %-11s n %3d reached %3d : posted50 %.0f posted80 %.0f slope %.2f %s" % (k, name, len(g), sum(1 for r in g if r["P"] <= RUNG_PRICE[k] + 1e-9), f[0], f[1], f[2], ("LOO posted50 range %.0f-%.0f" % (min(loo), max(loo))) if loo else ""))
    print("\n== walk-forward check of the rung-reach rule: for each test day, posted50 fitted on earlier days; share of that day's quotes at posted >= posted50 that reached the rung")
    for k in (100, 250, 500):
        hit = tot = 0; below_hit = below_tot = 0
        for i, d in enumerate(days):
            if i < 6:
                continue
            f = fit([r for r in base if (r.get("day") or "") < d], k)
            if not f:
                continue
            for r in base:
                if r.get("day") != d:
                    continue
                reached = r["P"] <= RUNG_PRICE[k] + 1e-9
                if r["posted"] >= f[0]:
                    tot += 1; hit += reached
                else:
                    below_tot += 1; below_hit += reached
        if tot:
            print("%5dx at/above prior posted50: reached %d of %d (%.2f) | below: %d of %d (%.2f)" % (k, hit, tot, hit / tot, below_hit, below_tot, below_hit / max(1, below_tot)))
    print("\n== price floor: distribution of P for posted >= 3000 (not in-game)")
    c = collections.Counter(round(r["P"], 4) for r in pre if r["posted"] >= 3000)
    print(sorted(c.items()))
    c = collections.Counter(round(r["P"], 4) for r in pre if r["posted"] >= 3000 and r["prot_class"] == "PROT_ALL")
    print("PROT_ALL:", sorted(c.items()))


if __name__ == "__main__":
    {"timing": timing, "repeat": repeat, "dropoff": dropoff, "ladder": ladder, "pairs": pairs, "legs": legs, "tickets": tickets, "rungs": rungs}[sys.argv[1]]()
