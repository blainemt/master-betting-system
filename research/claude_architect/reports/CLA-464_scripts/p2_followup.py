"""CLA-464 P2: confound checks, conditional kill test, payout join, voids, Dec 26 receipt join.
Read-only; slates before 2026-12-27 only."""
import json, re, math, glob, collections as C
import importlib.util

R = "/workspace/master-betting/research/claude_architect/reports/"
spec = importlib.util.spec_from_file_location("p1h", R + "CLA-464_scripts/p1_helpers.py")
H = importlib.util.module_from_spec(spec)
spec.loader.exec_module(H)
v4, T, FAM, ask, game, clustered, uniq, FOLD = H.v4, H.T, H.FAM, H.ask, H.game, H.clustered, H.uniq, H.FOLD
SEAL = "2026-12-27"
out = {}

def pp(m, s):
    return ("na" if m is None else "%+.1f" % (100 * m)) + "(" + ("na" if s is None else "%.1f" % (100 * s)) + ")"

# ---------- 1. confound: residual excluding sub-96c PROT floors, and by sport / class ----------
prot96 = FAM["CTX_PROT_FLOOR_LT96"]
print("== Gap by family, excluding sub-96c PROT floors; by sport; by class ==")
for f in ("QUOTE_SETTLING", "TIPPING_0_15", "AFTER_START_LIVE", "AFTER_START_ANY", "QUOTE_WIDE_5C", "LOOK_STALE_90M"):
    pred = FAM[f]
    U = [r for r in uniq(pred) if ask(r) is not None]
    Ux = [r for r in U if not prot96(r)]
    m, s, n, g = clustered(Ux, lambda r: r["result"] - ask(r))
    line = "%-18s exPROT96 n=%d G=%d %s |" % (f, n, g, pp(m, s))
    for sp in ("nba", "nhl", "ncaab", "nfl"):
        m2, s2, n2, g2 = clustered([r for r in Ux if r["sport"] == sp], lambda r: r["result"] - ask(r))
        if n2:
            line += " %s n=%d %s" % (sp, n2, pp(m2, s2))
    line += " |"
    for cl in ("floor", "ceil", "tot", "spr", "ml"):
        m3, s3, n3, g3 = clustered([r for r in Ux if r["cls"] == cl], lambda r: r["result"] - ask(r))
        if n3:
            line += " %s n=%d %s" % (cl, n3, pp(m3, s3))
    print(line)
    out.setdefault("confound", {})[f] = dict(n=n, G=g, gap=m, se=s)

# settling: ask bands, kind of last change, change age
print("\n== QUOTE_SETTLING detail (ex sub-96c PROT) ==")
U = [r for r in uniq(FAM["QUOTE_SETTLING"]) if ask(r) is not None and not prot96(r)]
for lo, hi in ((0, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)):
    m, s, n, g = clustered([r for r in U if lo <= ask(r) < hi], lambda r: r["result"] - ask(r))
    print(" ask %.2f-%.2f n=%d %s" % (lo, hi, n, pp(m, s)))
for k in ("first", "px_dn"):
    m, s, n, g = clustered([r for r in U if r.get("last_change_kind") == k], lambda r: r["result"] - ask(r))
    print(" kind %s n=%d %s" % (k, n, pp(m, s)))
for lo, hi in ((0, 10), (10, 20), (20, 36)):
    m, s, n, g = clustered([r for r in U if r.get("quote_change_age_min") is not None and lo <= r["quote_change_age_min"] < hi], lambda r: r["result"] - ask(r))
    print(" change age %d-%d min n=%d %s" % (lo, hi, n, pp(m, s)))
# drop size
for lo, hi in ((-1, -0.03), (-0.03, -0.01), (-0.01, 0.0001)):
    m, s, n, g = clustered([r for r in U if r.get("d_mid") is not None and lo <= r["d_mid"] < hi], lambda r: r["result"] - ask(r))
    print(" d_mid %.2f..%.2f n=%d %s" % (lo, hi, n, pp(m, s)))
# placebo: legs whose last change was a price RISE within 35 min (same freshness, opposite direction)
UP = [r for r in uniq(lambda r: r.get("last_change_kind") == "px_up" and r.get("quote_change_age_min") is not None and r["quote_change_age_min"] <= 35) if ask(r) is not None and not prot96(r)]
m, s, n, g = clustered(UP, lambda r: r["result"] - ask(r))
print(" mirror: px_up within 35 min n=%d %s" % (n, pp(m, s)))
out["settle_mirror_up"] = dict(n=n, gap=m, se=s)
FL = [r for r in uniq(lambda r: r.get("last_change_kind") in ("px_flat", "model_only") and r.get("quote_change_age_min") is not None and r["quote_change_age_min"] <= 35) if ask(r) is not None and not prot96(r)]
m, s, n, g = clustered(FL, lambda r: r["result"] - ask(r))
print(" mirror: flat/model-only change within 35 min n=%d %s" % (n, pp(m, s)))
out["settle_mirror_flat"] = dict(n=n, gap=m, se=s)

# ---------- 2. conditional kill test on tickets ----------
print("\n== Conditional kill test: tickets whose unflagged legs all hit ==")
def prod(xs):
    p = 1.0
    for x in xs:
        p *= x
    return p
for f in ("AFTER_START_ANY", "TIPPING_0_15", "QUOTE_SETTLING", "UNVERIFIABLE_FEED", "LOOK_STALE_90M", "QUOTE_UNCHANGED_90M", "MODEL_STALE_6H", "QUOTE_WIDE_5C", "CTX_PROT_FLOOR_LT96"):
    pred = FAM[f]
    nc = ok = 0
    ek = 0.0
    var = 0.0
    for x in T:
        rows = x["rows"]
        if any(ask(r) is None for r in rows):
            continue
        D = [r for r in rows if pred(r)]
        K = [r for r in rows if not pred(r)]
        if not D or not K or any(r["result"] == 0 for r in K):
            continue
        nc += 1
        pk = 1 - prod(ask(r) for r in D)
        ek += pk
        var += pk * (1 - pk)
        ok += int(any(r["result"] == 0 for r in D))
    z = (ok - ek) / math.sqrt(var) if var > 0 else None
    print("%-20s cond tickets %d | killed by flagged legs obs %d exp %.2f z %s" % (f, nc, ok, ek, "na" if z is None else "%.2f" % z))
    out.setdefault("kill", {})[f] = dict(n=nc, obs=ok, exp=ek, z=z)

# ---------- 3. payout join: max payout per ticket from settlement rows ----------
P = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
mp = {}
for line in open(P):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get("event") != "settlement":
        continue
    if (r.get("slate_date") or "0000") >= SEAL:
        continue
    t = H.tid(r.get("ticker"))
    v = r.get("payout_if_won") or r.get("max_payout") or r.get("contracts")
    if t and v:
        try:
            mp[t] = float(v)
        except Exception:
            pass
print("\npayout join: tickets with max payout", sum(1 for x in T if x["t"] in mp), "of", len(T))
for f in ("QUOTE_SETTLING", "TIPPING_0_15", "AFTER_START_ANY", "CTX_PROT_FLOOR_LT96"):
    pred = FAM[f]
    res = H.cf(pred, f, reps=1)
    pay = 0.0
    stake = 0.0
    nn = 0
    for z in res["rescued_list"]:
        if z["t"] in mp:
            x = next(y for y in T if y["t"] == z["t"])
            pdv = prod(ask(r) for r in x["rows"] if pred(r))
            pay += mp[z["t"]] * pdv
            stake += x["stake"] or 0
            nn += 1
    print("%-20s rescued %d (with payout %d): stake $%.2f, shortened payout approx $%.2f" % (f, res["rescued"], nn, stake, pay))
    out.setdefault("rescue_dollars", {})[f] = dict(rescued=res["rescued"], with_payout=nn, stake=stake, payout=pay)

# ---------- 4. voids on graded combos joined to placement status ----------
print("\n== Voids on graded combos (combo_grades), slates < Dec 27 ==")
vt = C.Counter()
vlegs = []
for t, g in H.cgt.items():
    for l in g["legs"]:
        if l["o"] == "void":
            vlegs.append((t, l))
print("void ticket-legs", len(vlegs), "tickets", len(set(t for t, l in vlegs)))
v4idx = {(r["ticket"], r["ticker"]): r for r in v4}
joined = [(t, l, v4idx.get((t, l["mt"]))) for t, l in vlegs]
print("void legs with a v4 status row", sum(1 for j in joined if j[2]))
print("void legs by sport", C.Counter((l["sp"] or "").lower() for t, l in vlegs))
print("void legs PROT", sum(1 for t, l in vlegs if "PROT" in l["mt"].split("-")[0]))
waste = sum(-math.log(l["a"]) for t, l in vlegs if l.get("a"))
print("multiplier waste sum ln(1/a) over void ticket-legs %.2f (= x%.2f on one ticket)" % (waste, math.exp(waste)))
vtk = set(t for t, l in vlegs)
print("void tickets that also missed", sum(1 for t in vtk if H.cgt[t]["nm"] > 0), "of", len(vtk))
out["voids"] = dict(legs=len(vlegs), tickets=len(vtk), waste=waste)

# ---------- 5. Dec 26 receipts: per-leg checks vs leg result ----------
print("\n== Dec 26 pre-bet receipts: per-leg checks vs results ==")
files = sorted(glob.glob("/workspace/master-betting/research/preflight/receipts/2026-12-26/*.json"))
res26 = {}
for r in v4:
    if r["slate"] == "2026-12-26":
        res26.setdefault(r["ticker"], r)
cnt = C.Counter()
chk = C.defaultdict(lambda: [0, 0, 0.0])
verdicts = C.Counter()
blocks = C.Counter()
for fpath in files:
    rc = json.load(open(fpath))
    verdicts[rc.get("verdict")] += 1
    for b in rc.get("blocks") or []:
        blocks[b.get("check")] += 1
    for lg in rc.get("legs") or []:
        v = res26.get(lg.get("ticker"))
        cnt["legs"] += 1
        if v is None or ask(v) is None:
            continue
        cnt["joined"] += 1
        for k, st in (lg.get("checks") or {}).items():
            c = chk[(k, st)]
            c[0] += 1
            c[1] += v["result"]
            c[2] += ask(v)
print("receipts", len(files), dict(verdicts), dict(cnt))
print("block checks", blocks.most_common(10))
for (k, st), (n, h, a) in sorted(chk.items()):
    print(" %-12s %-12s n=%4d hit %.1f%% ask %.1f%% gap %+.1f" % (k, st, n, 100 * h / n, 100 * a / n, 100 * (h - a) / n))
json.dump(out, open(R + "CLA-464_scripts/out_p2.json", "w"), indent=1, default=str)
