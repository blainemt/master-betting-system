import json, collections
D = "/workspace/master-betting/research/claude_architect/reports/CLA-690_scripts/"
p = json.load(open(D + "placed690.json"))
z = [x for x in p if x["bucket"] == "0-20"]
print("0-20 placed legs", len(z), collections.Counter(x["d"] for x in z), collections.Counter(x["g"] for x in z))
print("max placed date", max(x["d"] for x in p))
