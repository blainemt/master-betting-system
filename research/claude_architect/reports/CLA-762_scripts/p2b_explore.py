"""CLA-762 pass 2b: explore NCAAF ladder logs and cfb game outcomes (read-only)."""
import gzip, json, glob, collections, os, sys

ROOT = "/workspace/master-betting"
LD = ROOT + "/research/ncaaf_specialist/ladder_log"
files = sorted(f for f in glob.glob(LD + "/ladders_*.csv.gz"))
print(len(files), "ladder files")
series = collections.Counter()
events = collections.Counter()
npass = 0
sample = []
for f in files:
    try:
        with gzip.open(f, "rt") as fh:
            for line in fh:
                if line.startswith("#pass"):
                    npass += 1
                    if npass < 3:
                        sample.append(line.strip())
                    continue
                t = line.split(",", 1)[0]
                parts = t.split("-")
                series[parts[0]] += 1
                if len(parts) > 1:
                    events[parts[1]] += 1
                if len(sample) < 12:
                    sample.append(line.strip())
    except Exception as e:
        print("ERR", os.path.basename(f), e)
print("passes", npass)
print(series)
print(len(events), "events")
for e, c in sorted(events.items()):
    print(e, c)
print("\n".join(sample))

g = [json.loads(l) for l in open(ROOT + "/data/raw/cfb/games.jsonl")]
print(len(g), "games; keys:", sorted(g[0].keys()))
dec = [x for x in g if x.get("date", "") >= "2026-12-08"]
print(len(dec), "games from Dec 8")
for x in dec[:3]:
    print({k: x[k] for k in x if k not in ("venue",)})
