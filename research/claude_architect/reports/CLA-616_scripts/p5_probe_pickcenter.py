"""CLA-616 p5: probe ESPN pickcenter (open/close lines) in allowlisted grading summaries."""
import json
ROOT = "/workspace/master-betting/"
gid = "401892870"
d = json.load(open(ROOT + "data/raw/grading/espn_nhl_%s.json" % gid))
for pc in d.get("pickcenter", [])[:2]:
    print(json.dumps(pc)[:2500])
print("odds", json.dumps(d.get("odds"))[:800])
