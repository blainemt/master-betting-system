"""CLA-443 a3: does the placed TR_DEP_HI YES gap survive (a) ask band, (b) a pre-bet role/minutes control
(last-20 average minutes from CLA-424 legs424c), (c) the tracked universe at the same bands?
Also: miss decomposition (minutes loss vs efficiency/transition) and an offset-logit fit with
game-clustered sandwich errors on unique placed YES legs.
"""
import json, math, collections, re, unicodedata

R = "/workspace/master-betting/research/claude_architect/reports/"
O = R + "CLA-443_scripts/"
L = [json.loads(l) for l in open(O + "legs443.jsonl")]
RES = {}

# min20 for every placed NBA prop leg: same-game or carried-forward rows of legs424c
M20 = {}
for l in open(R + "CLA-424_scripts/legs424c.jsonl"):
    r = json.loads(l)
    M20[r["ticket"] + "|" + r["tk"] + "|" + r["sd"]] = (r.get("min20"), r.get("min"), r.get("src"), r.get("cz"), r.get("sdp"), r.get("m20"))


def uniq(rows):
    g = collections.defaultdict(list)
    for r in rows:
        g[r["tk"] + "|" + r["sd"]].append(r)
    out = []
    for v in g.values():
        u = dict(v[0]); u["a"] = sum(x["a"] for x in v) / len(v); u["copies"] = len(v)
        m = [M20.get(x["ticket"] + "|" + x["tk"] + "|" + x["sd"]) for x in v]
        m = [t for t in m if t and t[0] is not None]
        u["min20"] = m[0][0] if m else None
        u["min_real"] = m[0][1] if m else None
        u["box_src"] = m[0][2] if m else None
        out.append(u)
    return out


def cell(rows):
    rows = [r for r in rows if r.get("a") is not None]
    n = len(rows)
    if not n:
        return dict(n=0)
    h = sum(r["y"] for r in rows); sa = sum(r["a"] for r in rows)
    cl = collections.defaultdict(float)
    for r in rows:
        cl[r.get("gid") or r.get("game")] += r["y"] - r["a"]
    v = sum(x * x for x in cl.values())
    return dict(n=n, hit=round(100 * h / n, 1), ask=round(100 * sa / n, 1), pp=round(100 * (h - sa) / n, 1),
                z=round((h - sa) / math.sqrt(v), 2) if v > 0 else None, g=len(cl))


def band(a):
    return "96+" if a >= 0.96 else ("90-95" if a >= 0.90 else ("85-89" if a >= 0.85 else "<85"))


YES = uniq([r for r in L if r["sport"] == "nba" and r["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES") and r["x"] and r["a"] is not None])
for u in YES:
    u["trdep"] = "TR_DEP_HI" in u["flags"]
print("yes unique", len(YES), "with min20", sum(1 for u in YES if u["min20"] is not None))

# (a) band table placed
RES["band_placed"] = [dict(band=b, trdep=t, **cell([u for u in YES if band(u["a"]) == b and u["trdep"] == t])) for b in ("<85", "85-89", "90-95", "96+") for t in (True, False)]

# (c) universe by band (tracked legs254, quote under 5c)
MK = {"player_points": "PTS", "player_rebounds": "REB", "player_assists": "AST", "player_threes": "3PT"}
U = []
for l in open(R + "CLA-254_scripts/legs254.jsonl"):
    r = json.loads(l)
    if not r.get("mt") or r.get("ask") is None or r.get("bid") is None or r["ask"] - r["bid"] >= 0.05 or r["side"] != "yes":
        continue
    U.append(dict(d=r["d"], gid=r["gid"], a=r["ask"], y=r["hit"], trdep=r["x"]["trp"] >= 0.05, ppg=r.get("ppg")))
RES["band_universe_tracked"] = [dict(band=b, trdep=t, **cell([u for u in U if band(u["a"]) == b and u["trdep"] == t])) for b in ("<85", "85-89", "90-95", "96+") for t in (True, False)]

# (b) role control: min20 tiers
def mt(m):
    return None if m is None else ("<24" if m < 24 else ("24-30" if m < 30 else "30+"))
RES["min20_placed"] = [dict(min20=k, trdep=t, **cell([u for u in YES if mt(u["min20"]) == k and u["trdep"] == t])) for k in ("<24", "24-30", "30+") for t in (True, False)]
RES["min20_share"] = {str(t): collections.Counter(mt(u["min20"]) for u in YES if u["trdep"] == t) for t in (True, False)}

# miss decomposition with realised minutes (same-game box only)
dec = {}
for t in (True, False):
    s = [u for u in YES if u["trdep"] == t and u["box_src"] == "same_game" and u["min_real"] is not None and u["min20"]]
    ml = [u for u in s if u["min_real"] < 0.75 * u["min20"]]
    ok = [u for u in s if u["min_real"] >= 0.75 * u["min20"]]
    dec[str(t)] = dict(n=len(s), minutes_loss=cell(ml), minutes_ok=cell(ok),
                       misses=sum(1 for u in s if u["y"] == 0), misses_minutes=sum(1 for u in ml if u["y"] == 0))
RES["miss_decomposition"] = dec

# offset logit: y ~ logit(ask) offset + b1*trdep + b2*[min20<24] + b3*[ask<0.85]; Newton + game-clustered sandwich
def lg(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def fit(rows, feats):
    k = len(feats)
    b = [0.0] * k
    for _ in range(25):
        g = [0.0] * k; H = [[0.0] * k for _ in range(k)]
        for r in rows:
            x = [f(r) for f in feats]
            eta = lg(r["a"]) + sum(bi * xi for bi, xi in zip(b, x))
            p = 1 / (1 + math.exp(-eta))
            for i in range(k):
                g[i] += (r["y"] - p) * x[i]
                for j in range(k):
                    H[i][j] += p * (1 - p) * x[i] * x[j]
        step = solve(H, g)
        b = [bi + si for bi, si in zip(b, step)]
        if max(abs(s) for s in step) < 1e-8:
            break
    # sandwich
    Hinv = inv(H)
    cl = collections.defaultdict(lambda: [0.0] * k)
    for r in rows:
        x = [f(r) for f in feats]
        p = 1 / (1 + math.exp(-(lg(r["a"]) + sum(bi * xi for bi, xi in zip(b, x)))))
        c = cl[r.get("gid") or r["game"]]
        for i in range(k):
            c[i] += (r["y"] - p) * x[i]
    Mm = [[sum(c[i] * c[j] for c in cl.values()) for j in range(k)] for i in range(k)]
    V = mul(mul(Hinv, Mm), Hinv)
    return [dict(b=round(b[i], 3), se=round(math.sqrt(V[i][i]), 3), z=round(b[i] / math.sqrt(V[i][i]), 2)) for i in range(k)]


def solve(A, y):
    n = len(y); M = [row[:] + [y[i]] for i, row in enumerate(A)]
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(M[r][i])); M[i], M[piv] = M[piv], M[i]
        for r in range(n):
            if r != i:
                f = M[r][i] / M[i][i]
                M[r] = [a - f * c for a, c in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]


def inv(A):
    n = len(A)
    return [list(col) for col in zip(*[solve(A, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)])]


def mul(A, B):
    return [[sum(A[i][t] * B[t][j] for t in range(len(B))) for j in range(len(B[0]))] for i in range(len(A))]


rows = [u for u in YES if u["min20"] is not None]
F = {"const": lambda r: 1.0, "trdep": lambda r: 1.0 if r["trdep"] else 0.0, "min20_lt24": lambda r: 1.0 if r["min20"] < 24 else 0.0,
     "ask_lt85": lambda r: 1.0 if r["a"] < 0.85 else 0.0, "prot": lambda r: 1.0 if r["prot"] else 0.0}
RES["logit_trdep_only"] = dict(zip(["const", "trdep"], fit(rows, [F["const"], F["trdep"]])))
RES["logit_full"] = dict(zip(["const", "trdep", "min20_lt24", "ask_lt85", "prot"], fit(rows, [F["const"], F["trdep"], F["min20_lt24"], F["ask_lt85"], F["prot"]])))
RES["logit_rows"] = len(rows)
# without Dec 21 and Dec 26 (the two dates that carried the CLA-349 lead)
rows2 = [u for u in rows if u["d"] not in ("2026-12-21", "2026-12-26")]
RES["logit_full_excl_dec21_26"] = dict(zip(["const", "trdep", "min20_lt24", "ask_lt85", "prot"], fit(rows2, [F["const"], F["trdep"], F["min20_lt24"], F["ask_lt85"], F["prot"]])))
RES["logit_rows_excl"] = len(rows2)

json.dump(RES, open(O + "res_a3.json", "w"), indent=1, default=str)
for k, v in RES.items():
    print(k, json.dumps(v, default=str))
