"""CLA-443 b2: replay the prototype tagger on the Dec 26 placed tickets (settled history; Dec 27+ not read).
Feed: CLA-254 shadow rows for slate 2026-12-26 (features as of Dec 25 or earlier).
Writes tickets_dec26.json, shadow_pm_dec26.jsonl and prints a summary; cross-checks T1 against legs443 flags.
"""
import json, collections, sys
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-443_scripts")
import cla443_pm_tagger as T

R = "/workspace/master-betting/research/claude_architect/reports/"
O = R + "CLA-443_scripts/"
L = [json.loads(l) for l in open(O + "legs443.jsonl")]
feed = [json.loads(l) for l in open(R + "CLA-254_scripts/shadow_ptype_all_targets.jsonl")]
tk = collections.OrderedDict()
for r in L:
    if r["d"] != "2026-12-26":
        continue
    t = tk.setdefault(r["ticket"], dict(ticket=r["ticket"], stake=r["stake"], tag=r["tag"], legs=[]))
    t["legs"].append(dict(tk=r["tk"], sd=r["sd"], a=r["a"], y=r["y"]))
tickets = list(tk.values())
json.dump(tickets, open(O + "tickets_dec26.json", "w"))
rows = T.run(feed, tickets, "2026-12-26", settled=True)
with open(O + "shadow_pm_dec26.jsonl", "w") as f:
    for r in rows:
        f.write(json.dumps(r, separators=(",", ":")) + "\n")
legs = [r for r in rows if r["kind"] == "leg"]
tks = [r for r in rows if r["kind"] == "ticket"]
print("tickets", len(tks), "legs", len(legs), collections.Counter(r["verdict"] for r in legs))
print("rules", collections.Counter(x for r in legs for x in r["rules"]))
print("nba prop feed status", collections.Counter(r["feed_status"] for r in legs if r["feed_status"] != "NA"))
t1 = [r for r in legs if r["verdict"] == "VETO_SHADOW"]
print("T1 legs", len(t1), "hit", sum(r["y"] for r in t1), "mean ask", round(sum(r["ask"] for r in t1) / max(1, len(t1)), 3))
rest = [r for r in legs if r["mk"] and r["sd"] == "yes" and r["verdict"] != "VETO_SHADOW" and r["ask"] is not None and r["ask"] < 0.96 and r["feed_status"] in ("OK", "OK_STALE")]
print("other NBA YES <96 legs", len(rest), "hit", sum(r["y"] for r in rest), "mean ask", round(sum(r["ask"] for r in rest) / max(1, len(rest)), 3))
print("tickets rescuable by T1", sum(1 for t in tks if t["rescuable_by_t1"]), "misses per ticket", sorted(t["misses"] for t in tks))
print("pm modes", collections.Counter(r.get("pm_mode") for r in legs if r["verdict"] == "VETO_SHADOW"))
print("slate", [r for r in rows if r["kind"] == "slate"][0])
# cross-check with legs443 flags (b1 used stage B directly)
b1 = set((r["ticket"], r["tk"]) for r in L if r["d"] == "2026-12-26" and r["sport"] == "nba" and r["sd"] == "yes" and r["a"] is not None and r["a"] < 0.96 and "TR_DEP_HI" in r["flags"] and r["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES"))
pt = set((r["ticket"], r["tk"]) for r in t1)
print("cross-check b1 vs tagger: both", len(b1 & pt), "b1 only", len(b1 - pt), "tagger only", len(pt - b1))
print("b1-only sample", list(b1 - pt)[:5], "tagger-only sample", list(pt - b1)[:5])
