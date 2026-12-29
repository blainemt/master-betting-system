"""CLA-443 p0: inspect input schemas (read-only)."""
import json, collections, sys
R = "/workspace/master-betting/research/claude_architect/reports/"

def rows(p, n=None):
    out = []
    with open(R + p) as f:
        for i, l in enumerate(f):
            if n and i >= n:
                break
            out.append(json.loads(l))
    return out

B = rows("CLA-254_scripts/stage_b_asof.jsonl")
nba = [b for b in B if b["sport"] == "nba"]
print(len(B), len(nba))
r = [b for b in nba if b.get("f") and b.get("tg") != 1][-1]
print({k: (v if k != "pl" else v[:2]) for k, v in r.items()})
t = [b for b in nba if b.get("tg") == 1][0]
print({k: (v if k != "pl" else v[:2]) for k, v in t.items()})
print(collections.Counter(b["slate"] for b in nba if b.get("tg") == 1))
nc = [b for b in B if b["sport"] == "ncaab" and b.get("f")][-1]
print({k: (v if k != "pl" else v[:2]) for k, v in nc.items()})
print("---- stage A nba")
A = rows("CLA-254_scripts/stage_a_nba.jsonl", 1)[0]
print({k: (v if k != "pl" else v[:2]) for k, v in A.items()})
print("---- shadow")
S = rows("CLA-254_scripts/shadow_ptype_all_targets.jsonl")
print(collections.Counter((s.get("sport"), s.get("kind"), s.get("slate")) for s in S))
print([s for s in S if s.get("kind") == "player"][0])
print([s for s in S if s.get("kind") == "team"][0])
print("---- legs254")
L = rows("CLA-254_scripts/legs254.jsonl", 2)
print(L[0])
print("---- fwd26")
print(rows("CLA-254_scripts/fwd26_254.jsonl", 1)[0])
print("---- prot254")
print(rows("CLA-254_scripts/prot254.jsonl", 1)[0])
print("---- dabble254")
print(rows("CLA-254_scripts/dabble254.jsonl", 1)[0])
print("---- pm unseen")
print(rows("CLA-254_scripts/postmortem_ptype_unseen_dec22_23_26.jsonl", 1)[0])
print("---- CLA-164 feats")
print(rows("CLA-164_scripts/game_ptype_feats.jsonl", 1)[0])
print("---- CLA-164 kal_legs")
print(rows("CLA-164_scripts/kal_legs.jsonl", 1)[0])
print("---- legs424c")
print(rows("CLA-424_scripts/legs424c.jsonl", 1)[0])
