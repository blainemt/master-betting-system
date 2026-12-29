#!/usr/bin/env python3
"""CLA-681 second pass: empty-book test for one-sided legs, ask vs mid on wide books,
A5 print, S637-2 cell composition, placed wide legs, post-hold live fill count.
Research only; JSONL inputs; tips < 2026-12-27 for every outcome read."""
import json, math, re, collections
from datetime import datetime, timezone, timedelta

R = "/workspace/master-betting/research/claude_architect/reports/"
D = R + "CLA-681_scripts/"
PT = timezone(timedelta(hours=-8)); EPS = 1e-9


def mid(a, b): return (a + b) / 2.0 if b >= 0.30 - EPS else a


def state(a, b):
    if b < 0.30 - EPS: return "OS"
    w = a - b
    return "T5" if w <= 0.05 + EPS else ("W10" if w <= 0.10 + EPS else "WX")


def stat(rows):
    n = len(rows)
    if not n: return "n=0"
    res = [y - p for y, p, g in rows]; gs = collections.defaultdict(float)
    for (y, p, g), e in zip(rows, res): gs[g] += e
    vg = sum(v * v for v in gs.values()); t = sum(res)
    return "n=%d g=%d hit=%.3f p=%.3f d=%+.2f zg=%s" % (n, len(gs), sum(r[0] for r in rows) / n, sum(r[1] for r in rows) / n,
                                                        100 * t / n, round(t / math.sqrt(vg), 2) if vg else None)


legs = {}
for l in open(D + "paths681.jsonl"):
    r = json.loads(l); legs[r["l"]] = r
out = {}

# (a) empty-book test: for one-sided last quotes, is the other side of the same ticker also logged, and what is ask_yes+ask_no?
os_rows = []; pair = collections.Counter(); sums = []; mk = collections.Counter(); rung = collections.Counter()
for k, L in legs.items():
    q = L["q"]; a, b = q[-1][1], q[-1][2]
    m1 = mid(a, b)
    if not (0.80 - EPS <= m1 <= 0.99 + EPS) or state(a, b) != "OS":
        continue
    other = legs.get(L["tk"] + ":" + ("no" if L["sd"] == "yes" else "yes"))
    if other:
        oa, ob = other["q"][-1][1], other["q"][-1][2]
        pair["other_side_logged|other_" + state(oa, ob)] += 1
        sums.append(round(a + oa, 2))
    else:
        pair["other_side_not_logged"] += 1
    # implied other-side ask from this side's bid: other_ask = 1 - this_bid
    sums.append(None)
    mk[(L["s"], L["mk"], L["sd"])] += 1
    rung[L["tk"].split("-")[-1]] += 1
    os_rows.append(dict(s=L["s"], sd=L["sd"], ask=a, bid=b, implied_other_ask=round(1 - b, 2), y=L["y"]))
ss = sorted(x for x in sums if x is not None)
out["a_pairs"] = dict(pair); out["a_ask_sum_quartiles_when_both_logged"] = [ss[len(ss) // 4], ss[len(ss) // 2], ss[3 * len(ss) // 4]] if ss else None
out["a_market_side"] = {"|".join(k): v for k, v in mk.items()}
out["a_rung_suffix"] = dict(rung.most_common(12))
ioa = sorted(r["implied_other_ask"] for r in os_rows)
out["a_implied_other_ask_quartiles"] = [ioa[len(ioa) // 4], ioa[len(ioa) // 2], ioa[3 * len(ioa) // 4]]
out["a_both_asks_ge_0_85_share"] = round(sum(1 for r in os_rows if r["ask"] >= 0.85 and r["implied_other_ask"] >= 0.85) / len(os_rows), 3)
out["a_hit_all_os"] = stat([(r["y"], 0.5, r["s"]) for r in os_rows])
# all-quote OS share by sport (any quote of the leg, not only last)
print(json.dumps(out, indent=1))

# (b) wide two-sided books: hit vs mid and vs ask (last pre-tip quote)
for sp in ("nba", "nhl", "ncaab"):
    for st in ("T5", "W10", "WX"):
        rm, ra, rb = [], [], []
        for L in legs.values():
            if L["s"] != sp: continue
            a, b = L["q"][-1][1], L["q"][-1][2]
            m = mid(a, b)
            if not (0.80 - EPS <= m <= 0.99 + EPS) or state(a, b) != st: continue
            rm.append((L["y"], m, L["g"])); ra.append((L["y"], a, L["g"])); rb.append((L["y"], b, L["g"]))
        print("b", sp, st, "vs mid:", stat(rm), "| vs ask:", stat(ra), "| vs bid:", stat(rb))

# (c) A5 table print
A = json.load(open(D + "res681.json"))
print("c A5 (sport|market|width|age): hit-last mid")
for k, s in A["A5"].items():
    if s.get("n", 0) >= 30:
        print("  ", k, "n=%d g=%d d=%+.2f zg=%s" % (s["n"], s["games"], s["diff_pp"], s["z_game"]))

# (d) S637-2 cell composition
cell = []; allno = collections.defaultdict(list)
for L in legs.values():
    if L["s"] != "nhl" or L["sd"] != "no": continue
    q = L["q"]; m1 = mid(q[-1][1], q[-1][2])
    if not (0.80 - EPS <= m1 <= 0.99 + EPS): continue
    if (L["tip"] - q[-1][0]) / 60 > 90 or (q[-1][0] - q[0][0]) < 7200: continue
    dc = round(100 * (m1 - mid(q[0][1], q[0][2])), 1)
    b = "<=-3" if dc <= -3 + EPS else "(-3,-1)" if dc < -1 - EPS else "[-1,1]" if dc <= 1 + EPS else "(1,3)" if dc < 3 - EPS else ">=3"
    allno[b].append((L["y"], m1, L["g"]))
    if b == "(-3,-1)":
        cell.append(L)
print("d NHL NO drift buckets vs last mid:")
for b in ("<=-3", "(-3,-1)", "[-1,1]", "(1,3)", ">=3"):
    print("   ", b, stat(allno[b]))
pl = collections.Counter(L["pl"] for L in cell); rg = collections.Counter(L["tk"].split("-")[-1] for L in cell)
print("d cell players:", len(pl), "top5:", pl.most_common(5), "rungs:", dict(rg))
exc = [L for L in cell if L["pl"] not in dict(pl.most_common(5))]
print("d cell without top-5 players:", stat([(L["y"], mid(L["q"][-1][1], L["q"][-1][2]), L["g"]) for L in exc]))
for r_ in rg:
    print("d rung", r_, stat([(L["y"], mid(L["q"][-1][1], L["q"][-1][2]), L["g"]) for L in cell if L["tk"].split("-")[-1] == r_]))

# (e) placed wide legs (game date < Dec 27) and (f) live fills after the Dec 27 12:36 PT hold (counts only)
MON = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
res = {}
for line in open("/workspace/master-betting/research/forward_tracker/results.jsonl"):
    try: r = json.loads(line)
    except Exception: continue
    if r.get("status") == "finalized" and r.get("result") in ("yes", "no"): res[r["ticker"]] = r["result"]
post_hold = collections.Counter(); wide = []
for line in open("/workspace/master-betting/data/real_kalshi_combos.jsonl"):
    try: r = json.loads(line)
    except Exception: continue
    ts = str(r.get("ts_pt") or "")
    if r.get("placed") and r.get("live") and ts >= "2026-12-27T12:36":
        post_hold[(ts[:10], (r.get("placer") or "?").split("/")[-1], r.get("prebet_audit_verdict"))] += 1
    if not r.get("placed") or not isinstance(r.get("legs"), list): continue
    for lg in r["legs"]:
        if not isinstance(lg, dict): continue
        tk = lg.get("ticker"); a = lg.get("side_ask"); b = lg.get("side_bid")
        if tk is None or a is None or b is None: continue
        m = re.match(r"(\d\d)([A-Z]{3})(\d\d)", tk.split("-")[1]) if "-" in tk else None
        if not m or "20%s-%02d-%s" % (m.group(1), MON.get(m.group(2), 0), m.group(3)) >= "2026-12-27": continue
        if state(float(a), float(b)) in ("W10", "WX"):
            sd = lg.get("side") or "yes"
            wide.append(dict(ticket=r.get("ticket_id") or r.get("ticket"), tk=tk, sd=sd, ask=a, bid=b, phase=lg.get("phase"),
                             ts=ts[:16], start=lg.get("start_utc"), y=None if tk not in res else int(res[tk] == sd)))
print("e placed wide legs:", len(wide))
for w in wide:
    print("   ", w)
print("f live placed fills at/after 2026-12-27 12:36 PT (date, placer, audit verdict):", dict(post_hold))
