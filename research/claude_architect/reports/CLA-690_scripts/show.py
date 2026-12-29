import json, sys
o = json.load(open("/workspace/master-betting/research/claude_architect/reports/CLA-690_scripts/replay690_out.json"))
sec = sys.argv[1]
x = o[sec]
if isinstance(x, dict):
    for k, v in x.items():
        if isinstance(v, dict) and all(isinstance(w, dict) for w in v.values()):
            print("==", k)
            for k2, v2 in v.items():
                print("  ", k2, json.dumps(v2))
        else:
            print(k, json.dumps(v))
else:
    for v in x:
        print(json.dumps(v))
