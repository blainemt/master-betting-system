"""CLA-411 p10: NFL tickets in research/loss_autopsy/legs_all.jsonl that are missing from the leg_grades panel (read-only)."""
import json, collections
ROOT = "/workspace/master-betting/"
D = ROOT + "research/claude_architect/reports/CLA-411_scripts/"
panel = set(json.loads(l)["ticket"] for l in open(D + "nfl_legs.jsonl"))
miss_t = collections.defaultdict(list)
for l in open(ROOT + "research/loss_autopsy/legs_all.jsonl"):
    r = json.loads(l)
    if r.get("sport") != "nfl":
        continue
    if r.get("combo") not in panel:
        miss_t[r["combo"]].append(r)
print("legs_all NFL tickets not in panel:", len(miss_t), "legs", sum(len(v) for v in miss_t.values()))
for tk, rr in sorted(miss_t.items(), key=lambda kv: kv[1][0]["slate_date"]):
    r0 = rr[0]
    qb = [(x["player"], x["market"], x["side"], x.get("thr"), x.get("ask"), x["result"]) for x in rr if x["market"] in ("KXNFLRSHYDS", "KXNFLRSHYDSPROT", "KXNFLPASSYDS", "KXNFLPASSYDSPROT", "KXNFLPASSTDS", "KXNFLPASSTDSPROT", "KXNFLPASSCOMP")]
    print(tk[-9:], r0["tag"], r0["slate_date"], "legs", r0["ticket_n_legs"], "missed", r0["ticket_n_missed"], "won_flag", r0["ticket_won"], "nfl", len(rr), "qb-market legs", qb)
