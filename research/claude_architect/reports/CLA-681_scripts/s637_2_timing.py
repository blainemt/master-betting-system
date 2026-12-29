"""CLA-681: split the S637-2 NHL points NO drift into the early move (first quote -> T-90)
and the late move (T-90 -> last pre-start quote). Scored against the last mid. Tips < Dec 27."""
import json, math, collections
D = "/workspace/master-betting/research/claude_architect/reports/CLA-681_scripts/"
E = 1e-9


def mid(a, b): return (a + b) / 2 if b >= 0.30 - E else a


def st(v):
    n = len(v)
    if not n: return "n=0"
    res = [y - p for y, p, g in v]; gs = collections.defaultdict(float)
    for (y, p, g), e in zip(v, res): gs[g] += e
    vg = sum(x * x for x in gs.values())
    return "n=%d g=%d hit=%.3f p=%.3f d=%+.2f zg=%s" % (n, len(gs), sum(r[0] for r in v) / n, sum(r[1] for r in v) / n,
                                                        100 * sum(res) / n, round(sum(res) / math.sqrt(vg), 2) if vg else None)


def b(dc): return "<=-3" if dc <= -3 + E else "(-3,-1)" if dc < -1 - E else "[-1,1]" if dc <= 1 + E else ">1"


late = collections.defaultdict(list); early = collections.defaultdict(list); both = collections.defaultdict(list)
for l in open(D + "paths681.jsonl"):
    L = json.loads(l)
    if L["s"] != "nhl" or L["sd"] != "no": continue
    q = L["q"]; m1 = mid(q[-1][1], q[-1][2])
    if not (0.80 - E <= m1 <= 0.99 + E) or (L["tip"] - q[-1][0]) > 5400: continue
    cut = L["tip"] - 5400; pre = [x for x in q if x[0] <= cut]
    if not pre or (cut - q[0][0]) < 3600: continue
    m90 = mid(pre[-1][1], pre[-1][2]); m0 = mid(q[0][1], q[0][2])
    r = (L["y"], m1, L["g"])
    bl = b(round(100 * (m1 - m90), 1)); be = b(round(100 * (m90 - m0), 1))
    late[bl].append(r); early[be].append(r); both[(be, bl)].append(r)
print("NHL NO points; quotes >= 60 min before T-90 and a last quote within 90 min of start; vs last mid")
for k in ("<=-3", "(-3,-1)", "[-1,1]", ">1"): print(" late move  (T-90 -> last) ", k, st(late[k]))
for k in ("<=-3", "(-3,-1)", "[-1,1]", ">1"): print(" early move (first -> T-90)", k, st(early[k]))
print(" early flat & late (-3,-1):", st(both[("[-1,1]", "(-3,-1)")]))
print(" early (-3,-1) & late flat:", st(both[("(-3,-1)", "[-1,1]")]))
