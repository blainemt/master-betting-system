"""Schema checks: CLA-085 NBA features, CLA-084 NHL features, NCAAF ESPN summaries (officials/penalties)."""
import json, os, glob
R = "/workspace/master-betting/research/claude_architect/reports"
for f in ["CLA-085_scripts/nba_feat.jsonl", "CLA-084_scripts/feat.jsonl", "CLA-148_scripts/nfl_ref.jsonl",
          "CLA-061_scripts/feat.jsonl"]:
    p = os.path.join(R, f)
    if not os.path.exists(p):
        print("MISSING", f); continue
    with open(p) as fh:
        line = fh.readline()
    d = json.loads(line)
    print("==", f, sorted(d.keys())[:80])
    print(line[:600])

S = "/workspace/master-betting/data/raw/cfb/summary"
files = sorted(glob.glob(S + "/*.json"))
print("cfb summaries", len(files))
n_off = n_pen = 0
ex = None
for fp in files:
    try:
        d = json.load(open(fp))
    except Exception:
        continue
    gi = d.get("gameInfo", {}) or {}
    if gi.get("officials"):
        n_off += 1
    bs = (d.get("boxscore") or {}).get("teams") or []
    for t in bs:
        for st in t.get("statistics", []):
            if "enalt" in (st.get("name", "") + st.get("label", "")):
                n_pen += 1
                if ex is None:
                    ex = st
                break
        break
print("cfb with officials", n_off, "with penalty stat", n_pen, "example", ex)
if files:
    d = json.load(open(files[0]))
    print("top keys", list(d.keys()))
    hd = d.get("header", {}).get("competitions", [{}])[0].get("date")
    print("first date", hd, os.path.basename(files[0]), os.path.basename(files[-1]))
