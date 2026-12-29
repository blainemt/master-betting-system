"""CLA-435 s06: mechanism checks.
(1) NBA NO-ceiling and YES-floor slopes by market (PTS/PRA are free-throw exposed; REB/AST/3PT/STL are not),
    placed vs unplaced tracker legs and placed ticket-legs at the ask.
(2) Realised whistles in the games behind the near-miss 'rescues'.
"""
import json, math, collections

R = "research/claude_architect/reports/"
S = R + "CLA-435_scripts/"
exec(open(S + "s04_universe_wf.py").read().split("print(\"tracker legs kept\"")[0])
src = {json.loads(l)["tk"]: json.loads(l) for l in open(R + "CLA-090_scripts/legs_fl.jsonl")}


def slope(rr, key="p"):
    rr = [r for r in rr if r["z"] is not None and r["s"] != 0]
    n = len(rr)
    if n < 30:
        return None
    xs = [r["s"] * r["z"] for r in rr]
    es = [r["y"] - r[key] for r in rr]
    mx, me = sum(xs) / n, sum(es) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (e - me) for x, e in zip(xs, es)) / sxx
    G = collections.defaultdict(float)
    for r, x, e in zip(rr, xs, es):
        G[r["g"]] += (x - mx) * (e - me - b * (x - mx))
    se = math.sqrt(sum(v * v for v in G.values())) / sxx
    return {"n": n, "games": len(G), "b": round(100 * b, 2), "se": round(100 * se, 2), "t": round(b / se, 2)}


out = {}
print("== tracker NBA by market (pp per z, whistle-favourable direction)")
for m in ("player_points", "player_rebounds", "player_assists", "player_threes"):
    for fam in ("ceiling_no", "floor_yes"):
        for pl in (False, True):
            s_ = slope([r for r in rows if r["sp"] == "nba" and r["m"] == m and r["fam"] == fam and r["placed"] == pl])
            out[f"tracker|{m}|{fam}|{'placed' if pl else 'unplaced'}"] = s_
            print(m, fam, "placed" if pl else "unplaced", s_)

L = [json.loads(l) for l in open(S + "legs435.jsonl")]
DIR = {"PROT_FLOOR_YES": 1, "STD_PROP_YES": 1, "TOTAL_FLOOR_YES": 1, "PROP_CEILING_NO": -1, "TAIL_TOTAL_NO": -1}
U = {}
for r in L:
    if r["a"] is None or r["y"] not in (0, 1) or r["sport"] != "nba":
        continue
    k = r["tk"] + "|" + r["sd"]
    U.setdefault(k, {"mk": r["mk"].replace("PROT", ""), "cls": r["cls"], "s": DIR.get(r["cls"], 0), "z": r["z"],
                     "p": r["a"], "y": r["y"], "g": r["game"]})
print("\n== placed NBA unique legs by market at the ask")
for mk in sorted(set(u["mk"] for u in U.values())):
    for cls in ("PROP_CEILING_NO", "STD_PROP_YES", "PROT_FLOOR_YES"):
        s_ = slope([u for u in U.values() if u["mk"] == mk and u["cls"] == cls])
        if s_:
            out[f"placed|{mk}|{cls}"] = s_
            print(mk, cls, s_)
ft = [u for u in U.values() if u["mk"] in ("KXNBAPTS", "KXNBAPRA")]
nf = [u for u in U.values() if u["mk"] not in ("KXNBAPTS", "KXNBAPRA", "KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL")]
out["placed|FT_exposed"] = slope(ft)
out["placed|not_FT_exposed"] = slope(nf)
print("placed FT-exposed (PTS, PRA)", out["placed|FT_exposed"])
print("placed not FT-exposed (REB, AST, 3PT, STL, BLK)", out["placed|not_FT_exposed"])

# (2) realised whistle in the near-miss games
nba_post_rows = {}
for r in open(R + "CLA-238_scripts/crew_nba.jsonl"):
    r = json.loads(r)
    if r.get("gid"):
        nba_post_rows[str(r["gid"])] = r
print("\n== realised whistle in near-miss games (w = whistles, lgw = league mean, ew = residual; zw = as-of crew z)")
for code in ("26DEC25MIABOS", "26DEC25OKCMIN", "26DEC10DENGSW", "26DEC08SASMEM", "26DEC16DALBKN", "26DEC10DETPHI", "26DEC26DETCHI"):
    rr = [r for r in L if r["game"] == code]
    if not rr:
        continue
    gid = rr[0]["gid"]
    p = nba_post_rows.get(str(gid))
    print(code, "gid", gid, "z", rr[0]["z"], rr[0]["zsrc"],
          "realised" if p else "no realised row", {k: p.get(k) for k in ("w", "lgw", "ew", "f", "t", "zw")} if p else "")
json.dump(out, open(S + "out_s06.json", "w"), indent=1)
