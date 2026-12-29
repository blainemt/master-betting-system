"""CLA-411 p05: Dabble NFL legs from the post-mortem Dabble audit (read-only)."""
import json, collections
ROOT = "/workspace/master-betting/"
d = json.load(open(ROOT + "research/loss_autopsy/dabble_audit.json"))
out = []
slips = collections.Counter()
for s in d["slips"]:
    nfl = [l for l in s.get("legs", []) if l.get("sport") == "nfl"]
    if not nfl:
        continue
    slips[(s["date"], s["slip_id"], s["n_legs"], s["placement"], json.dumps(s["counts"]))] += 1
    for l in nfl:
        out.append(dict(slip=s["slip_id"], date=l.get("game_date") or s["date"], placement=s["placement"], n_legs=s["n_legs"],
                        player=l.get("player"), team=l.get("team"), game=l.get("game"), market=l.get("market"),
                        dside=l.get("dabble_side"), line=l.get("line"), model_p=l.get("model_p"), result=l.get("result"),
                        actual=l.get("actual"), margin=l.get("margin"), key=l.get("key")))
with open(ROOT + "research/claude_architect/reports/CLA-411_scripts/dabble_nfl_legs.jsonl", "w") as fo:
    for r in out:
        fo.write(json.dumps(r) + "\n")
for k in sorted(slips):
    print(k)
print(collections.Counter((r["market"], r["dside"], r["result"]) for r in out))
for r in out:
    if r["market"] in ("RSHYDS", "PASSYDS", "PASS_RUSH_YDS", "SACKS", "RUSH_TDS"):
        print(r["date"], r["slip"], r["player"], r["game"], r["market"], r["dside"], r["line"], r["model_p"], r["result"], r["actual"])
