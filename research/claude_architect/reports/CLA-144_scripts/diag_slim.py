"""CLA-144 diagnostic: why do slim (2025-26) play points differ from final scores?"""
import glob, json, collections, sys
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-144_scripts")
import cla144_build as B

fs = sorted(glob.glob(B.SLIM_GLOB))
diffs = collections.Counter()
ex = []
n = 0
lastscore_ok = 0
for f in fs[:400]:
    d = json.load(open(f))
    G = B.norm_slim(f)
    tot = {t: 0 for t in G["teams"]}
    noath = 0
    for e in G["ev"]:
        t, x = e["t"], e["x"]
        if t.startswith("Free Throw"):
            if " makes " in x:
                if e["tm"] in tot:
                    tot[e["tm"]] += 1
            continue
        if " makes " in x and t != "Substitution":
            v = 3 if "three point" in x.lower() else 2
            if e["tm"] in tot:
                tot[e["tm"]] += v
            if not e["ath"]:
                noath += 1
    pl = d["plays"]
    last = pl[-1] if pl else {}
    for tid, info in G["teams"].items():
        df = tot[tid] - info["s"]
        diffs[df] += 1
        if df != 0 and len(ex) < 6:
            ex.append((f.split("/")[-1], tid, info, tot[tid], last.get("h"), last.get("a"), len(pl), noath, d["date"]))
    hs = [i for i in G["teams"].values() if i["ha"] == "home"][0]["s"]
    if last.get("h") == hs:
        lastscore_ok += 1
    n += 1
print("games", n, "last play home score == final", lastscore_ok)
print(sorted(diffs.items())[:40])
for e in ex:
    print(e)
# text variety for made shots
c = collections.Counter()
d = json.load(open(fs[0]))
for p in d["plays"]:
    if " makes " in p.get("x", "") and not p["t"].startswith("Free"):
        w = p["x"].split(" makes ")[1]
        c[" ".join(w.split()[:3])] += 1
print(c.most_common(25))
