"""CLA-144 inspection helper 2 (read-only)."""
import json, glob, collections

R = "/workspace/master-betting/"
RP = R + "research/claude_architect/reports/"


def rows(path, limit=None):
    out = []
    with open(path) as f:
        for i, line in enumerate(f):
            if limit and i >= limit:
                break
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def main():
    d = json.load(open(R + "data/raw/nba_v2/summary/401909088.json"))
    bp = d["boxscore"]["players"][0]
    st = bp["statistics"][0]
    print("box names", st["names"])
    a = st["athletes"][0]
    print("ath keys", list(a.keys()), a["athlete"].get("displayName"), a.get("starter"), a.get("didNotPlay"), a["stats"],
          a["athlete"].get("position"))
    n = 0
    for p in d["plays"]:
        if "block" in p.get("text", "") and n < 3:
            print("BLOCK", json.dumps(p)[:500])
            n += 1
    n = 0
    for p in d["plays"]:
        if p["type"]["text"].startswith("Free Throw") and n < 2:
            print("FT", json.dumps(p)[:400])
            n += 1
        if "Technical" in p["type"]["text"]:
            print("TECH", json.dumps(p)[:400])
    # slim: block example
    fs = sorted(glob.glob(R + "data/nba_factors/summary_slim/*.json"))
    s = json.load(open(fs[0]))
    n = 0
    for p in s["plays"]:
        if "block" in p.get("x", "") and n < 2:
            print("SLIM BLOCK", p)
            n += 1
        if p.get("t") == "Substitution" and n < 3:
            print("SLIM SUB", p)
            n += 1
    c = collections.Counter(p.get("t") for p in s["plays"])
    print("slim types", c.most_common(12))
    # date range slim
    ds = []
    for f in fs[:3] + fs[-3:]:
        ds.append(json.load(open(f))["date"])
    print("slim dates", ds)
    # nba_panel markets
    P = rows(RP + "CLA-053_scripts/nba_panel.jsonl")
    print("panel n", len(P), collections.Counter((r["market"], r["side"]) for r in P))
    print("panel dates", sorted(collections.Counter(r["tip"][:10] for r in P).items()))
    print("thr by market", {m: sorted(set(r["thr"] for r in P if r["market"] == m)) for m in set(r["market"] for r in P)})
    W = rows(RP + "CLA-085_scripts/nba_wf_legs.jsonl", 3)
    for w in W:
        print("wf", json.dumps(w)[:600])
    L = rows(RP + "CLA-088_scripts/legs_u.jsonl", 3)
    for w in L:
        print("dab", json.dumps(w)[:600])
    cb = sorted(glob.glob(R + "data/cbb/summaries/*.json"))
    print("cbb files", len(cb))
    if cb:
        c0 = json.load(open(cb[100]))
        print(list(c0.keys()))
        pl = c0.get("plays", [])
        print("cbb plays", len(pl))
        for p in pl[10:16]:
            print(json.dumps(p)[:350])
    B = rows(RP + "CLA-053_scripts/box_rows.jsonl", 2)
    for w in B:
        print("box53", json.dumps(w)[:500])
    Fo = rows(RP + "CLA-102_scripts/nba_floor_oof.jsonl", 8)
    for w in Fo[3:6]:
        print("floor_oof", json.dumps(w)[:500])
    O = rows(RP + "CLA-082_scripts/oof_all.jsonl", 40)
    for w in O[-2:]:
        print("oof82", json.dumps(w)[:700])


if __name__ == "__main__":
    main()
