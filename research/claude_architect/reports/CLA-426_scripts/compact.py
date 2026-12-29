"""Print analysis outputs compactly (one line per leaf block)."""
import json

S = "/workspace/master-betting/research/claude_architect/reports/CLA-426_scripts"
for fn in ("analysis_out.json", "analysis2_out.json"):
    d = json.load(open(f"{S}/{fn}"))
    print("=====", fn)
    for k, v in d.items():
        if k == "case_files_all_misses_pts_pra":
            continue
        if isinstance(v, dict):
            for k2, v2 in v.items():
                print(f"{k}.{k2}: {json.dumps(v2, separators=(',', ':'))}")
        else:
            print(f"{k}: {json.dumps(v, separators=(',', ':'))}")
