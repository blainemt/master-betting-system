import json
p = "/workspace/master-betting/research/freebuff_runs/xres_live_2137144555770396715_work/a37_out/000/output/price_band_ladder_results.json"
o = json.load(open(p))
print(list(o.keys()) if isinstance(o, dict) else type(o))
for k in ("verdict", "summary", "conclusion", "headline", "decision", "go_no_go", "final_verdict"):
    if isinstance(o, dict) and k in o:
        print(k, json.dumps(o[k])[:3000])
def walk(x, path="", depth=0):
    if depth > 2:
        return
    if isinstance(x, dict):
        for k, v in x.items():
            if isinstance(v, (str, int, float, bool)) and any(w in k.lower() for w in ("verdict", "edge", "promot", "brier", "hit")):
                print(path + "/" + k, str(v)[:200])
            walk(v, path + "/" + k, depth + 1)
walk(o)
print(open("/workspace/master-betting/research/freebuff_runs/xres_live_2137144555770396715_work/a37_out/000/logs/stdout.log").read())
