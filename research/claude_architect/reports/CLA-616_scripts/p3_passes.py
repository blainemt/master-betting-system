"""CLA-616 p3: analysis passes A-G + walk-forward. Writes res_*.json beside this file.

Base probability for every tracked leg = last pre-tip Kalshi mid of the side (mid_last).
Residual = hit - reference, mean with game-clustered SE.
"""
import json, math, collections

D = "/workspace/master-betting/research/claude_architect/reports/CLA-616_scripts/"
J = [json.loads(l) for l in open(D + "j616.jsonl")]
G = {g["gid"]: g for g in (json.loads(l) for l in open(D + "g616.jsonl"))}
TR = [r for r in J if r["src"] in ("trk_dec03_21", "ft_dec26") and r.get("path")]
PL = [r for r in J if r["src"] == "placed_dec01_22" and not r["dup"] and r["ask"] is not None]
TRAIN_END = "2026-12-13"  # train: slate dates < Dec 13 ; test: >= Dec 13
RES = {}


def cl(rows, ref):
    """hit rate, mean ref, residual (pp) and game-clustered SE (pp), Brier of ref."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    res = [(r["y"] - ref(r)) for r in rows]
    by = collections.defaultdict(float)
    for r, e in zip(rows, res):
        by[r["gid"]] += e
    m = sum(res) / n
    se = math.sqrt(sum((v - m * sum(1 for r in rows if r["gid"] == g)) ** 2 for g, v in by.items())) / n if len(by) > 1 else None
    return {"n": n, "games": len(by), "hit": round(100 * sum(r["y"] for r in rows) / n, 1),
            "ref": round(100 * sum(ref(r) for r in rows) / n, 1), "res": round(100 * m, 1),
            "se": round(100 * se, 1) if se else None,
            "brier": round(sum((r["y"] - ref(r)) ** 2 for r in rows) / n, 4)}


def cls3(r):
    return r["cls"] if r["cls"] in ("PP1", "PP2", "noPP") else "unk"


ML = lambda r: r["path"]["mid_last"]

# ---------- calibration of the last mid by class ----------
cal = {}
for sd in ("no", "yes"):
    for c in ("PP1", "PP2", "noPP", "unk", "ALL"):
        rows = [r for r in TR if r["sd"] == sd and (c == "ALL" or cls3(r) == c)]
        cal[sd + "|" + c] = cl(rows, ML)
bands = {}
for lo, hi in ((0, .8), (.8, .85), (.85, .9), (.9, .95), (.95, 1.01)):
    for c in ("PP1", "other"):
        rows = [r for r in TR if r["sd"] == "no" and lo <= ML(r) < hi and ((cls3(r) == "PP1") == (c == "PP1"))]
        bands["%.2f-%.2f|%s" % (lo, hi, c)] = cl(rows, ML)
RES["cal"] = {"by_class": cal, "no_bands": bands}

# ---------- A: Kalshi move since T-6h x class ----------
def mvbin(r):
    p = r["path"]
    ref = p["mid_t6"] if p["mid_t6"] is not None else p["mid_first"]
    m = p["mid_last"] - ref
    return "up" if m >= 0.02 else ("dn" if m <= -0.02 else "flat")

A = {}
for c in ("PP1", "PP2", "noPP", "unk"):
    for b in ("up", "dn", "flat"):
        rows = [r for r in TR if r["sd"] == "no" and cls3(r) == c and mvbin(r) == b]
        A[c + "|" + b] = cl(rows, ML)
# stale-reference check: would the T-6h mid have been worse?
rows6 = [r for r in TR if r["sd"] == "no" and r["path"]["mid_t6"] is not None]
A["ref_t6_vs_last"] = {"last": cl(rows6, ML), "t6": cl(rows6, lambda r: r["path"]["mid_t6"])}
for b in ("up", "dn"):
    rr = [r for r in rows6 if mvbin(r) == b]
    A["moved_%s_t6ref" % b] = cl(rr, lambda r: r["path"]["mid_t6"])
    A["moved_%s_lastref" % b] = cl(rr, ML)
RES["A_kalshi_move"] = A

# ---------- B: DraftKings total / team-prob moves x class ----------
B = {}
def dkbins(r):
    dk = r.get("dk")
    st = r.get("st")
    if not dk:
        return None, None
    tm = dk["tc"] - dk["to"]
    tb = "up" if tm >= 0.10 else ("dn" if tm <= -0.10 else "flat")
    pb = None
    if st:
        hp = dk["pc"] - dk["po"]
        tp = hp if st["side"] == "home" else -hp
        pb = "up" if tp >= 0.02 else ("dn" if tp <= -0.02 else "flat")
    return tb, pb

for c in ("PP1", "other"):
    for b in ("up", "dn", "flat"):
        rows = [r for r in TR if r["sd"] == "no" and ((cls3(r) == "PP1") == (c == "PP1")) and dkbins(r)[0] == b]
        B["total|" + c + "|" + b] = cl(rows, ML)
        rows = [r for r in TR if r["sd"] == "no" and ((cls3(r) == "PP1") == (c == "PP1")) and dkbins(r)[1] == b]
        B["teamprob|" + c + "|" + b] = cl(rows, ML)
# closing total level
for c in ("PP1", "other"):
    for lo, hi in ((0, 6.0), (6.0, 6.4), (6.4, 9)):
        rows = [r for r in TR if r["sd"] == "no" and r.get("dk") and ((cls3(r) == "PP1") == (c == "PP1")) and lo <= r["dk"]["tc"] < hi]
        B["tc_%.1f-%.1f|%s" % (lo, hi, c)] = cl(rows, ML)
RES["B_dk_move"] = B

# ---------- C: PP-role news ----------
C = {}
for c in ("PP1", "PP2", "noPP"):
    for rc in ("up", "down", "none"):
        rows = [r for r in TR if r["sd"] == "no" and cls3(r) == c and r["rc"] == rc]
        C["role|" + c + "|" + rc] = cl(rows, ML)
st_rows = [r for r in TR if r["sd"] == "no" and r.get("st") and r["st"].get("unit_mates")]
for c in ("PP1", "PP2", "noPP"):
    for mo in (0, 1):
        rows = [r for r in st_rows if cls3(r) == c and min(r["st"]["mates_out"], 1) == mo]
        C["mates_out|%s|%d" % (c, mo)] = cl(rows, ML)
# news vs quote timing: mates_out and last quote older than 60 min before tip
for mo in (0, 1):
    for old in (False, True):
        rows = [r for r in st_rows if min(r["st"]["mates_out"], 1) == mo and (r["path"]["age_min"] > 60) == old]
        C["mates_out%d|quote_older_60m=%s" % (mo, old)] = cl(rows, ML)
# realised share shock as an oracle (what the news would need to predict)
for c in ("PP1", "PP2"):
    for lab, f in (("share_drop", lambda r: r["sh10"] is not None and r["st"]["team_pp_sec"] > 0 and r["st"]["pp_sec"] / max(r["st"]["team_pp_sec"], 1) < r["sh10"] - 0.25),
                   ("share_up", lambda r: r["sh10"] is not None and r["st"]["team_pp_sec"] > 0 and r["st"]["pp_sec"] / max(r["st"]["team_pp_sec"], 1) > r["sh10"] + 0.25)):
        rows = [r for r in st_rows if cls3(r) == c and f(r)]
        C["oracle|%s|%s" % (c, lab)] = cl(rows, ML)
RES["C_news"] = C

# ---------- D: staleness and width ----------
Dd = {}
for c in ("PP1", "other"):
    for lo, hi in ((0, 60), (60, 180), (180, 360), (360, 1e9)):
        rows = [r for r in TR if r["sd"] == "no" and ((cls3(r) == "PP1") == (c == "PP1")) and lo <= r["path"]["age_min"] < hi]
        Dd["age_%d-%d|%s" % (lo, min(hi, 9999), c)] = cl(rows, ML)
    for wb, f in (("w<=3c", lambda w: w <= 0.0301), ("w4-5c", lambda w: 0.0301 < w <= 0.0501), ("w>5c", lambda w: w > 0.0501)):
        rows = [r for r in TR if r["sd"] == "no" and ((cls3(r) == "PP1") == (c == "PP1")) and f(r["path"]["w_last"])]
        Dd[wb + "|" + c] = cl(rows, ML)
RES["D_stale_width"] = Dd

# ---------- E: live intermission state ----------
def lam_from(pno, k):
    """Poisson rate with P(X >= k) = 1 - pno."""
    tgt = 1 - pno
    lo, hi = 1e-6, 10.0
    for _ in range(60):
        m = (lo + hi) / 2
        cdf = sum(math.exp(-m) * m ** i / math.factorial(i) for i in range(k))
        if 1 - cdf < tgt:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def pois_lt(lam, need):
    return sum(math.exp(-lam) * lam ** i / math.factorial(i) for i in range(need))


live = []
for r in TR:
    st = r.get("st")
    if not st or r["sd"] != "no" or r["stat"] != "points":
        continue
    pno = ML(r)
    if not (0.02 < pno < 0.995):
        continue
    lam = lam_from(pno, r["k"])
    for chk, rem in ((1, 2 / 3.0), (2, 1 / 3.0)):
        sofar = sum(st["pts"][:chk])
        need = r["k"] - sofar
        if need <= 0:
            continue  # NO already lost: not an open leg
        p_live = pois_lt(lam * rem, need)
        tg, og = sum(st["tg"][:chk]), sum(st["og"][:chk])
        live.append({"gid": r["gid"], "d": r["d"], "chk": chk, "cls": cls3(r), "k": r["k"], "need": need, "y": r["y"],
                     "p": p_live, "pre": pno, "ppo": sum(st["ppo"][:chk]), "oppo": sum(st["oppo"][:chk]),
                     "carry": st["carry"] if chk == 2 else 0, "marg": tg - og, "gtot": tg + og,
                     "ppo3": st["ppo"][2], "pid": st["pid"], "pts3": st["pts"][2] + st["pts"][3] if chk == 2 else None})
E = {}
P = lambda r: r["p"]
for chk in (1, 2):
    rows = [x for x in live if x["chk"] == chk]
    E["all|P%d" % chk] = cl(rows, P)
    for lo, hi in ((0, .8), (.8, .9), (.9, .95), (.95, 1.01)):
        E["band%.2f|P%d" % (lo, chk)] = cl([x for x in rows if lo <= x["p"] < hi], P)
    for c in ("PP1", "PP2", "noPP", "unk"):
        E["cls|%s|P%d" % (c, chk)] = cl([x for x in rows if x["cls"] == c], P)
    for c in ("PP1", "other"):
        sub = [x for x in rows if (x["cls"] == "PP1") == (c == "PP1")]
        for b, f in (("ppo0", lambda x: x["ppo"] == 0), ("ppo1", lambda x: x["ppo"] == 1), ("ppo2+", lambda x: x["ppo"] >= 2)):
            E["%s|%s|P%d" % (c, b, chk)] = cl([x for x in sub if f(x)], P)
        for b, f in (("trail2+", lambda x: x["marg"] <= -2), ("trail1", lambda x: x["marg"] == -1), ("tied", lambda x: x["marg"] == 0), ("lead1+", lambda x: x["marg"] >= 1)):
            E["%s|%s|P%d" % (c, b, chk)] = cl([x for x in sub if f(x)], P)
        if chk == 2:
            E["%s|carry|P2" % c] = cl([x for x in sub if x["carry"] > 0], P)
            E["%s|gtot5+|P2" % c] = cl([x for x in sub if x["gtot"] >= 5], P)
RES["E_live"] = E

# within-game penalty persistence (team-games) and P3 goals vs earlier PP opportunities
tgm = []
for g in G.values():
    for s in ("home", "away"):
        tgm.append({"p12": g["ppo"][s][0] + g["ppo"][s][1], "p3": g["ppo"][s][2], "carry": g["carry"][s] > 0,
                    "g3": g["tg"][s][2], "ppg3": g["tppg"][s][2]})
def corr(xs, ys):
    n = len(xs); mx = sum(xs) / n; my = sum(ys) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys)); sx = math.sqrt(sum((a - mx) ** 2 for a in xs)); sy = math.sqrt(sum((b - my) ** 2 for b in ys))
    return round(sxy / (sx * sy), 3)
F = {"team_games": len(tgm), "corr_ppo12_ppo3": corr([x["p12"] for x in tgm], [x["p3"] for x in tgm]),
     "corr_ppo12_g3": corr([x["p12"] for x in tgm], [x["g3"] for x in tgm])}
for lo, hi in ((0, 1), (1, 3), (3, 99)):
    sub = [x for x in tgm if lo <= x["p12"] < hi]
    F["p12_%d-%d" % (lo, hi)] = {"n": len(sub), "ppo3": round(sum(x["p3"] for x in sub) / len(sub), 3), "g3": round(sum(x["g3"] for x in sub) / len(sub), 3), "ppg3": round(sum(x["ppg3"] for x in sub) / len(sub), 3)}
for cv in (True, False):
    sub = [x for x in tgm if x["carry"] == cv]
    F["carry_%s" % cv] = {"n": len(sub), "g3": round(sum(x["g3"] for x in sub) / len(sub), 3), "ppg3": round(sum(x["ppg3"] for x in sub) / len(sub), 3)}
# game level: P3 total goals by combined P1-P2 PP opportunities
gg = []
for g in G.values():
    p12 = sum(g["ppo"][s][0] + g["ppo"][s][1] for s in ("home", "away"))
    t12 = sum(g["tg"][s][0] + g["tg"][s][1] for s in ("home", "away"))
    g3 = sum(g["tg"][s][2] for s in ("home", "away"))
    gg.append({"p12": p12, "t12": t12, "g3": g3, "tot": sum(sum(g["tg"][s][:3]) for s in ("home", "away"))})
for lo, hi in ((0, 3), (3, 5), (5, 99)):
    sub = [x for x in gg if lo <= x["p12"] < hi]
    F["game_p12_%d-%d" % (lo, hi)] = {"n": len(sub), "g3": round(sum(x["g3"] for x in sub) / len(sub), 3), "p_tot10+": round(sum(1 for x in sub if x["tot"] >= 10) / len(sub), 4)}
F["corr_game_p12_g3"] = corr([x["p12"] for x in gg], [x["g3"] for x in gg])
F["game_tot10+"] = sum(1 for x in gg if x["tot"] >= 10)
# PP share of points by class (state rows, all legs' players, unique player-games)
seenpg = set(); pc = collections.defaultdict(lambda: [0, 0])
for r in J:
    st = r.get("st")
    if not st:
        continue
    kk = (r["gid"], st["pid"])
    if kk in seenpg:
        continue
    seenpg.add(kk)
    pc[cls3(r)][0] += sum(st["pts"]); pc[cls3(r)][1] += sum(st["ppts"])
F["pp_point_share_by_class"] = {c: {"pts": v[0], "pp_pts": v[1], "share": round(v[1] / max(v[0], 1), 3)} for c, v in pc.items()}
RES["F_penalty_persistence_tail"] = F

# ---------- G: placed legs by class (ask reference) ----------
Gp = {}
for st_ in ("points", "goals", "assists"):
    for c in ("PP1", "PP2", "noPP", "unk"):
        Gp[st_ + "|" + c] = cl([r for r in PL if r["stat"] == st_ and cls3(r) == c and r["sd"] == "no"], lambda r: r["ask"])
RES["G_placed"] = Gp

# ---------- W: walk-forward on candidate leads ----------
def wf(rows, flag, ref, name, shrink=100):
    tr = [r for r in rows if r["d"] < TRAIN_END]
    te = [r for r in rows if r["d"] >= TRAIN_END]
    ftr = [r for r in tr if flag(r)]
    if not ftr:
        return {"name": name, "n_train_flag": 0}
    shift = sum(r["y"] - ref(r) for r in ftr) / len(ftr) * len(ftr) / (len(ftr) + shrink)
    fte = [r for r in te if flag(r)]
    gains = collections.defaultdict(float)
    for r in fte:
        p0 = ref(r); p1 = min(max(p0 + shift, 0.01), 0.995)
        gains[r["gid"]] += (r["y"] - p0) ** 2 - (r["y"] - p1) ** 2
    vals = list(gains.values())
    n = len(vals)
    if n < 2:
        return {"name": name, "shift_pp": round(100 * shift, 2), "n_test_flag": len(fte)}
    m = sum(vals) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in vals) / (n - 1))
    return {"name": name, "n_train_flag": len(ftr), "shift_pp": round(100 * shift, 2), "n_test_flag": len(fte), "test_games": n,
            "test_res_pp": round(100 * sum(r["y"] - ref(r) for r in fte) / max(len(fte), 1), 2),
            "brier_gain_sum": round(sum(vals), 4), "t": round(m / (sd / math.sqrt(n)), 2) if sd > 0 else None}

W = []
NO = [r for r in TR if r["sd"] == "no"]
W.append(wf(NO, lambda r: cls3(r) == "PP1" and mvbin(r) == "dn", ML, "PP1 NO, Kalshi mid fell 2c+ since T-6h"))
W.append(wf(NO, lambda r: cls3(r) == "PP1" and r["path"]["age_min"] > 360, ML, "PP1 NO, last quote > 6h before tip"))
W.append(wf(NO, lambda r: r["path"]["age_min"] > 360, ML, "any NO, last quote > 6h before tip"))
W.append(wf(NO, lambda r: r["path"]["w_last"] > 0.0501, ML, "any NO, width > 5c"))
W.append(wf(NO, lambda r: r.get("dk") is not None and r["dk"]["tc"] < 6.0, ML, "any NO, DK closing total < 6.0 (effective)"))
W.append(wf(NO, lambda r: r.get("st") is not None and r["st"].get("mates_out", 0) >= 1 and cls3(r) in ("PP1", "PP2"), ML, "PP1/PP2 NO, a PP1 unit mate not dressed"))
W.append(wf(NO, lambda r: cls3(r) == "PP1" and r["rc"] == "up", ML, "PP1 NO, role up last game"))
LV2 = [x for x in live if x["chk"] == 2]
LV1 = [x for x in live if x["chk"] == 1]
W.append(wf(LV2, lambda x: x["cls"] == "PP1" and x["marg"] <= -1, P, "live P2: PP1 NO, team trailing"))
W.append(wf(LV2, lambda x: x["cls"] == "PP1" and x["carry"] > 0, P, "live P2: PP1 NO, PP carrying into P3"))
W.append(wf(LV2, lambda x: x["cls"] == "PP1", P, "live P2: PP1 NO (class only)"))
W.append(wf(LV2, lambda x: True, P, "live P2: all NO (model level)"))
W.append(wf(LV1, lambda x: True, P, "live P1: all NO (model level)"))
W.append(wf(LV1, lambda x: x["cls"] == "PP1" and x["ppo"] >= 2, P, "live P1: PP1 NO, team 2+ PP opps in P1"))
RES["W_walkforward"] = W
RES["meta"] = {"tracked_legs": len(TR), "tracked_no": len(NO), "tracked_yes": len(TR) - len(NO), "games": len(set(r["gid"] for r in TR)),
               "dates": sorted(set(r["d"] for r in TR)), "placed_unique": len(PL), "live_rows": len(live),
               "live_open_P1": len(LV1), "live_open_P2": len(LV2), "train_end": TRAIN_END}
json.dump(RES, open(D + "res616.json", "w"), indent=1)
with open(D + "live616.jsonl", "w") as f:
    for x in live:
        f.write(json.dumps(x) + "\n")
print(json.dumps(RES["meta"]))
