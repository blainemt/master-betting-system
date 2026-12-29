
import json,csv,re
from pathlib import Path
d=Path("/workspace/master-betting/data/_guardian_paid_feeds/bball_index/2026-12-26")
raw=json.loads((d/"lebron_raw.json").read_text())
with open(d/"lebron_2026-12-26.csv",newline="",encoding="utf-8-sig") as f: rows=list(csv.DictReader(f))
print(len(raw),len(rows))
print("same identities",all(str(a[0])==b["rank"] and a[1]==b["team"] and a[2]==b["player"] for a,b in zip(raw,rows)))
ids=[re.search(r"/nba/player/([^/?]+)",r["player_url"]) for r in rows]
print("ids",sum(bool(i) for i in ids),len(set(i.group(1) for i in ids if i)))
