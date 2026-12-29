"""CLA-464 P3: receipt start-blocks vs results; settling at 85c+ by fold and WF Brier; kill-test leg clustering;
Dabble 16-leg no-void arithmetic. Read-only; slates < 2026-12-27."""
import json, glob, math, collections as C
import importlib.util
R = "/workspace/master-betting/research/claude_architect/reports/"
spec = importlib.util.spec_from_file_location("p1h", R + "CLA-464_scripts/p1_helpers.py")
H = importlib.util.module_from_spec(spec)
spec.loader.exec_module(H)
v4, T, FAM, ask, clustered, uniq, FOLD = H.v4, H.T, H.FAM, H.ask, H.clustered, H.uniq, H.FOLD
prot96 = FAM["CTX_PROT_FLOOR_LT96"]
out = {}
pp = lambda m, s: ("na" if m is None else "%+.1f" % (100 * m)) + "(" + ("na" if s is None else "%.1f" % (100 * s)) + ")"

# 1. receipt start blocks
res26 = {}
for r in v4:
    if r["slate"] == "2026-12-26":
        res26.setdefault(r["ticker"], r)
st = C.defaultdict(lambda: [0, 0, 0.0])
seen = set()
for f in sorted(glob.glob("/workspace/master-betting/research/preflight/receipts/2026-12-26/*.json")):
    rc = json.load(open(f))
    started = set(b.get("ticker") for b in rc.get("blocks") or [] if b.get("check") == "zero_closed_settled_started")
    for lg in rc.get("legs") or []:
        t = lg.get("ticker")
        v = res26.get(t)
        if v is None or ask(v) is None or t in seen:
            continue
        seen.add(t)
        k = ("started_block" if t in started else "not_started", v["phase"])
        c = st[k]
        c[0] += 1; c[1] += v["result"]; c[2] += ask(v)
print("== Dec 26 receipt start-block vs v4 phase (unique legs) ==")
for k, (n, h, a) in sorted(st.items()):
    print(" ", k, "n=%d hit %.1f%% ask %.1f%% gap %+.1f" % (n, 100 * h / n, 100 * a / n, 100 * (h - a) / n))
out["receipt_start"] = {str(k): v for k, v in st.items()}

# 2. settling at 85c+ ex PROT96, by fold; WF Brier for a shift learned on earlier slates
print("\n== QUOTE_SETTLING, ask >= 0.85, ex sub-96c PROT ==")
U = [r for r in uniq(FAM["QUOTE_SETTLING"]) if ask(r) is not None and ask(r) >= 0.85 and not prot96(r)]
m, s, n, g = clustered(U, lambda r: r["result"] - ask(r))
print(" pooled n=%d G=%d %s" % (n, g, pp(m, s)))
for fo in ("F1_dec01_12", "F2_dec13_20", "F3_dec21_26"):
    m, s, n, g = clustered([r for r in U if FOLD(r["slate"]) == fo], lambda r: r["result"] - ask(r))
    print(" ", fo, "n=%d %s" % (n, pp(m, s)))
Ulo = [r for r in uniq(FAM["QUOTE_SETTLING"]) if ask(r) is not None and ask(r) < 0.85 and not prot96(r)]
for fo in ("F1_dec01_12", "F2_dec13_20", "F3_dec21_26"):
    m, s, n, g = clustered([r for r in Ulo if FOLD(r["slate"]) == fo], lambda r: r["result"] - ask(r))
    print("  <85c", fo, "n=%d %s" % (n, pp(m, s)))
# WF: unique legs at ask>=0.85 ex PROT96; settling flag shift learned on earlier slates
A = [r for r in uniq(lambda r: True) if ask(r) is not None and ask(r) >= 0.85 and not prot96(r)]
slates = sorted(set(r["slate"] for r in A))
acc = {True: [0.0, 0], False: [0.0, 0]}
l0 = l1 = 0.0; n = 0
for d in slates:
    day = [r for r in A if r["slate"] == d]
    for r in day:
        fl = FAM["QUOTE_SETTLING"](r)
        a = ask(r)
        off = acc[fl][0] / (acc[fl][1] + 50)
        p1 = min(0.995, max(0.005, a + off))
        l0 += (r["result"] - a) ** 2; l1 += (r["result"] - p1) ** 2; n += 1
    for r in day:
        fl = FAM["QUOTE_SETTLING"](r)
        acc[fl][0] += r["result"] - ask(r); acc[fl][1] += 1
print(" WF two-cell shift (settling vs not), 85c+ ex PROT96: n=%d Brier raw %.5f shifted %.5f diff %+.5f" % (n, l0 / n, l1 / n, (l1 - l0) / n))
out["settle85_wf"] = dict(n=n, b0=l0 / n, b1=l1 / n)

# 3. kill test: unique killing-miss sets
print("\n== Kill test with reused-leg clustering ==")
for f in ("QUOTE_SETTLING", "MODEL_STALE_6H", "QUOTE_UNCHANGED_90M", "CTX_PROT_FLOOR_LT96", "UNVERIFIABLE_FEED"):
    pred = FAM[f]
    sets = C.Counter()
    for x in T:
        rows = x["rows"]
        if any(ask(r) is None for r in rows):
            continue
        D = [r for r in rows if pred(r)]
        K = [r for r in rows if not pred(r)]
        if not D or not K or any(r["result"] == 0 for r in K):
            continue
        ms = tuple(sorted(r["leg"] for r in D if r["result"] == 0))
        if ms:
            sets[ms] += 1
    legs = set(l for s in sets for l in s)
    print(" %-20s killed tickets %d, distinct miss sets %d, distinct miss legs %d, top %s" % (
        f, sum(sets.values()), len(sets), len(legs), sets.most_common(2)))
    out.setdefault("kill_cluster", {})[f] = dict(tickets=sum(sets.values()), sets=len(sets), legs=len(legs))

# 4. after-start legs: phase x minutes after start bands (unique legs, ex PROT96)
print("\n== After-start unique legs by minutes after scheduled start (ex sub-96c PROT) ==")
U = [r for r in uniq(FAM["AFTER_START_ANY"]) if ask(r) is not None and not prot96(r) and r.get("min_to_tip") is not None]
for lo, hi in ((-15, 0.01), (-60, -15), (-120, -60), (-1e9, -120)):
    m, s, n, g = clustered([r for r in U if lo <= r["min_to_tip"] < hi], lambda r: r["result"] - ask(r))
    print("  %s..%s min n=%d %s" % (lo, hi, n, pp(m, s)))
# pre-game control by the same ask band
Pre = [r for r in uniq(lambda r: r["phase"] == "pre") if ask(r) is not None and not prot96(r)]
m, s, n, g = clustered(Pre, lambda r: r["result"] - ask(r))
print("  pre-game control n=%d %s" % (n, pp(m, s)))
out["prectl"] = dict(n=n, gap=m, se=s)

# multiplier spent on after-start legs (passed-winner side): sum ln(1/a) over ticket-legs
for f in ("AFTER_START_ANY", "QUOTE_SETTLING"):
    w = sum(-math.log(ask(r)) for r in v4 if FAM[f](r) and ask(r))
    nt = sum(1 for r in v4 if FAM[f](r) and ask(r))
    print(" %s ticket-legs %d, total log-multiplier %.1f (mean x%.3f per leg)" % (f, nt, w, math.exp(w / max(1, nt))))

# 5. Dabble 16-leg arithmetic (CLA-300 void table v2)
vt = dict(NOT_LISTED=0.0072, PROBABLE=0.0176, QUESTIONABLE_OLD=0.0134, QUESTIONABLE_FRESH=0.2364, OUT=0.4416)
print("\n== Dabble 16-leg no-void probability ==")
for k, v in vt.items():
    print("  one %s leg + 15 unlisted: %.3f" % (k, (1 - v) * (1 - vt["NOT_LISTED"]) ** 15))
print("  16 unlisted: %.3f" % ((1 - vt["NOT_LISTED"]) ** 16))
json.dump(out, open(R + "CLA-464_scripts/out_p3.json", "w"), indent=1, default=str)
