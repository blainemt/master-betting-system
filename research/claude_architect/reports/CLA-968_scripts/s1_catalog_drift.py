"""CLA-968 s1: drift of the 'Top 120 scored threads' table since the Dec 27 snapshot saved by CLA-292.
Reads markdown / jsonl only. Prints new entrants, dropped rows, label composition of the current table."""
import json, re, collections
B = "/workspace/master-betting/"
R = B + "research/claude_architect/reports/"

def parse_table(lines):
    rows = []
    for ln in lines:
        m = re.match(r"\|\s*(\d+)\s*\|\s*([\d.]+)\s*\|\s*([^|]+?)\s*\|\s*([\d-]*)\s*\|\s*\[(.*)\]\((\S+?)\)\s*\|\s*(.*?)\s*\|\s*$", ln)
        if not m: continue
        url = m.group(6)
        tid = re.search(r"/comments/([a-z0-9]+)", url)
        rows.append(dict(rank=int(m.group(1)), score=float(m.group(2)), sub=m.group(3), date=m.group(4),
                         title=m.group(5), id=tid.group(1) if tid else None, links=m.group(7)))
    return rows

cat = open(B + "research/discovery/reddit_alpha/catalog.md").read().split("\n")
i0 = next(i for i, l in enumerate(cat) if l.startswith("## Top 120 scored threads"))
i1 = next(i for i, l in enumerate(cat) if i > i0 and l.startswith("## "))
cur = parse_table(cat[i0:i1])
snap = parse_table(open(R + "CLA-292_scripts/catalog_top120_snapshot.md").read().split("\n"))
led = {}
for ln in open(R + "CLA-292_scripts/thread_ledger.jsonl"):
    r = json.loads(ln); led[r["id"]] = r
print("current rows", len(cur), "snapshot rows", len(snap), "ledger", len(led))
cur_ids = {r["id"] for r in cur}; snap_ids = {r["id"] for r in snap}
new = [r for r in cur if r["id"] not in snap_ids]
gone = [r for r in snap if r["id"] not in cur_ids]
print("new entrants", len(new), "dropped", len(gone))
for r in new: print(" NEW", r["rank"], r["score"], r["sub"], r["date"], r["id"], "|", r["title"][:150], "|", r["links"])
for r in gone: print(" GONE", r["rank"], r["score"], r["sub"], r["date"], r["id"], "|", r["title"][:110], "|", led.get(r["id"], {}).get("outcome"))
# label composition of the current table using CLA-292 ledger labels
comp = collections.Counter(led[r["id"]]["outcome"] if r["id"] in led else "UNLABELLED" for r in cur)
print("current composition by CLA-202/292 outcome:", dict(comp))
moved = [(r["rank"], next(s["rank"] for s in snap if s["id"] == r["id"])) for r in cur if r["id"] in snap_ids]
print("rows with rank change", sum(1 for a, b in moved if a != b), "max shift", max(abs(a - b) for a, b in moved))
sc = [(r["id"], r["score"], next(s["score"] for s in snap if s["id"] == r["id"])) for r in cur if r["id"] in snap_ids]
print("rows with score change", sum(1 for _, a, b in sc if abs(a - b) > 1e-9))
# harvest growth: posts by created date
n = 0; byday = collections.Counter(); keys = collections.Counter(); bysub_new = collections.Counter()
for ln in open(B + "research/discovery/reddit_alpha/posts.jsonl"):
    ln = ln.strip()
    if not ln: continue
    try: p = json.loads(ln)
    except Exception: continue
    n += 1
    if n == 1: print("post keys", sorted(p.keys()))
    cu = p.get("created_utc") or p.get("created") or 0
    try:
        import datetime
        d = datetime.datetime.fromtimestamp(float(cu), datetime.timezone.utc).strftime("%Y-%m-%d")
    except Exception:
        d = str(cu)[:10]
    if d >= "2026-12-24": byday[d] += 1
    if d >= "2026-12-27": bysub_new[p.get("subreddit") or p.get("sub")] += 1
print("posts total", n, "created by day since Dec 24:", dict(sorted(byday.items())))
print("posts created Dec 27+ by sub:", dict(bysub_new))
json.dump(dict(new=new, gone=gone, composition=dict(comp), n_cur=len(cur), n_snap=len(snap)),
          open(R + "CLA-968_scripts/o1_catalog_drift.json", "w"), indent=1)
