"""CLA-616 p4: walk-forward of leads from p3, DK-move x Kalshi-move interplay,
booster check conditional on goals so far, and a PP-aware live re-price variant."""
import json, math, collections, importlib.util

D = "/workspace/master-betting/research/claude_architect/reports/CLA-616_scripts/"
spec = importlib.util.spec_from_file_location("p3", D + "p3_passes.py")
# p3 is re-imported for its helpers (it re-writes res616.json/live616.jsonl deterministically)
p3 = importlib.util.module_from_spec(spec); spec.loader.exec_module(p3)
cl, wf, TR, ML, cls3, mvbin, live, G = p3.cl, p3.wf, p3.TR, p3.ML, p3.cls3, p3.mvbin, p3.live, p3.G
OUT = {}
NO = [r for r in TR if r["sd"] == "no"]
dkup = lambda r: r.get("dk") is not None and r["dk"]["tc"] - r["dk"]["to"] >= 0.10
def tpup(r):
    dk, st = r.get("dk"), r.get("st")
    if not dk or not st:
        return False
    hp = dk["pc"] - dk["po"]
    return (hp if st["side"] == "home" else -hp) >= 0.02
LV2 = [x for x in live if x["chk"] == 2]
P = lambda x: x["p"]
W = [
    wf(NO, lambda r: cls3(r) == "PP1" and dkup(r), ML, "PP1 NO, DK total up >= 0.10 open-to-close"),
    wf(NO, lambda r: dkup(r), ML, "any NO, DK total up >= 0.10"),
    wf(NO, lambda r: cls3(r) == "PP1" and tpup(r), ML, "PP1 NO, own team no-vig win prob up 2pp+"),
    wf(NO, lambda r: cls3(r) == "PP1" and 0.80 <= ML(r) < 0.85, ML, "PP1 NO, last mid 0.80-0.85"),
    wf(NO, lambda r: 0.80 <= ML(r) < 0.85, ML, "any NO, last mid 0.80-0.85"),
    wf(LV2, lambda x: x["cls"] == "PP1" and x["marg"] == -1, P, "live P2: PP1 NO, trailing by exactly 1"),
    wf(LV2, lambda x: x["cls"] == "PP1" and x["ppo"] >= 2, P, "live P2: PP1 NO, team 2+ PP opps in P1-P2"),
]
OUT["W2"] = W

# halves stability for the DK-up PP1 cell and the band cell
def halves(rows, flag, ref):
    a = [r for r in rows if flag(r) and r["d"] < p3.TRAIN_END]
    b = [r for r in rows if flag(r) and r["d"] >= p3.TRAIN_END]
    return {"early": cl(a, ref), "late": cl(b, ref)}
OUT["halves"] = {
    "PP1_dkup": halves(NO, lambda r: cls3(r) == "PP1" and dkup(r), ML),
    "other_dkup": halves(NO, lambda r: cls3(r) != "PP1" and dkup(r), ML),
    "PP1_band80": halves(NO, lambda r: cls3(r) == "PP1" and 0.80 <= ML(r) < 0.85, ML),
    "PP1_trail1_P2": halves(LV2, lambda x: x["cls"] == "PP1" and x["marg"] == -1, P),
}
# DK total up: did the Kalshi mid follow? (move since T-6h among DK-up PP1 legs)
c = collections.Counter(mvbin(r) for r in NO if cls3(r) == "PP1" and dkup(r))
OUT["dkup_PP1_kalshi_move"] = dict(c)
OUT["dkup_PP1_by_quote_age"] = {
    "age<=60": cl([r for r in NO if cls3(r) == "PP1" and dkup(r) and r["path"]["age_min"] <= 60], ML),
    "age>60": cl([r for r in NO if cls3(r) == "PP1" and dkup(r) and r["path"]["age_min"] > 60], ML)}
OUT["dkup_PP1_by_rung"] = {str(k): cl([r for r in NO if cls3(r) == "PP1" and dkup(r) and r["k"] == k], ML) for k in (1, 2, 3)}
# per-game concentration of the DK-up PP1 cell
pg = collections.defaultdict(lambda: [0, 0.0])
for r in NO:
    if cls3(r) == "PP1" and dkup(r):
        pg[r["gid"]][0] += 1; pg[r["gid"]][1] += r["y"] - ML(r)
OUT["dkup_PP1_games"] = sorted([[g, v[0], round(v[1], 2)] for g, v in pg.items()], key=lambda z: z[2])[:6]
# realised team goals in DK-up games vs others
tgs = collections.defaultdict(list)
for r in NO:
    st = r.get("st")
    if st and r.get("dk"):
        tgs["up" if dkup(r) else "notup"].append(sum(st["tg"][:4]))
OUT["team_goals_dkup"] = {k: round(sum(v) / len(v), 2) for k, v in tgs.items()}

# booster: P3 game goals by P1-P2 PP opps within goals-so-far strata
gg = []
for g in G.values():
    p12 = sum(g["ppo"][s][0] + g["ppo"][s][1] for s in ("home", "away"))
    t12 = sum(g["tg"][s][0] + g["tg"][s][1] for s in ("home", "away"))
    g3 = sum(g["tg"][s][2] for s in ("home", "away"))
    gg.append((p12, t12, g3))
B = {}
for tlo, thi in ((0, 3), (3, 5), (5, 99)):
    for plo, phi in ((0, 4), (4, 99)):
        sub = [x for x in gg if tlo <= x[1] < thi and plo <= x[0] < phi]
        if sub:
            B["t12_%d-%d|p12_%d-%d" % (tlo, thi, plo, phi)] = {"n": len(sub), "g3": round(sum(x[2] for x in sub) / len(sub), 3)}
OUT["booster_strata"] = B

# PP-aware live variant (constants from train half only)
tr_games = [g for g in G.values() if g["start"][:10] < p3.TRAIN_END]
ppo_period = sum(sum(g["ppo"][s][:3]) for g in tr_games for s in ("home", "away")) / (3 * 2 * len(tr_games))
ppo3 = sum(g["ppo"][s][2] for g in tr_games for s in ("home", "away")) / (2 * len(tr_games))
SH = {"PP1": 0.35, "PP2": 0.18, "noPP": 0.05, "unk": 0.10}
def variant(x):
    r = 1 / 3.0
    lam = p3.lam_from(x["pre"], x["k"])
    s = SH[x["cls"]]
    m = (1 - s) + s * (ppo3 + x["carry"] / 120.0) / ppo_period
    return p3.pois_lt(lam * r * m, x["need"])
te = [x for x in LV2 if x["d"] >= p3.TRAIN_END]
for x in te:
    x["pv"] = variant(x)
gain = collections.defaultdict(float)
for x in te:
    gain[x["gid"]] += (x["y"] - x["p"]) ** 2 - (x["y"] - x["pv"]) ** 2
vals = list(gain.values()); n = len(vals); m = sum(vals) / n; sd = math.sqrt(sum((v - m) ** 2 for v in vals) / (n - 1))
OUT["pp_aware_live_variant"] = {"ppo_per_period_train": round(ppo_period, 3), "ppo_P3_train": round(ppo3, 3),
    "test_rows": len(te), "test_games": n, "base": cl(te, lambda x: x["p"]), "variant": cl(te, lambda x: x["pv"]),
    "brier_gain_sum": round(sum(vals), 4), "t": round(m / (sd / math.sqrt(n)), 2)}
te1 = [x for x in te if x["cls"] == "PP1"]
OUT["pp_aware_live_variant"]["PP1_only"] = {"base": cl(te1, lambda x: x["p"]), "variant": cl(te1, lambda x: x["pv"])}
json.dump(OUT, open(D + "res616_leads.json", "w"), indent=1)
for w in W:
    print(json.dumps(w))
print(json.dumps({k: OUT[k] for k in ("halves", "dkup_PP1_kalshi_move", "dkup_PP1_by_quote_age", "dkup_PP1_by_rung", "dkup_PP1_games", "team_goals_dkup", "booster_strata", "pp_aware_live_variant")}))
