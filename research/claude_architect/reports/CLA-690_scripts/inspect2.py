import json, collections
R = "/workspace/master-betting/research/claude_architect/reports/"
c = collections.Counter(); ex = {}
for l in open("/workspace/master-betting/research/loss_autopsy/legs_all.jsonl"):
    r = json.loads(l)
    c[(r.get("sport"), r.get("date", "")[:10] > "2026-12-26")] += 1
    if r.get("sport") == "nba" and "x" not in ex:
        ex["x"] = {k: r.get(k) for k in ("placed", "player", "player_team", "team", "event_id", "result", "ask", "cal_p", "ticker", "side", "slate_date", "date")}
print(c); print(ex)
pt = collections.Counter()
for l in open("/workspace/master-betting/research/loss_autopsy/legs_all.jsonl"):
    r = json.loads(l)
    if r.get("sport") == "nba": pt[(r.get("player_team"), len(r.get("placed") or ""))] += 1
print(pt.most_common(8))
ev_t = collections.Counter(json.loads(l)["t"] for l in open(R + "CLA-114_scripts/ev.jsonl"))
print(sorted(ev_t))
segs = collections.Counter()
for l in open(R + "CLA-645_scripts/e645.jsonl"):
    r = json.loads(l)
    if r["s"] == "nba": segs[r["l"].split("-")[2][:3]] += 1
print(sorted(segs))
mx = max(json.loads(l)["d"] for l in open(R + "CLA-645_scripts/e645.jsonl")); print("e645 max d", mx)
import datetime
print("ev max d", datetime.datetime.utcfromtimestamp(max(json.loads(l)["d"] or 0 for l in open(R + "CLA-114_scripts/ev.jsonl"))))
