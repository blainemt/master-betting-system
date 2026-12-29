# Step 1a: coverage by id-sampling (PK lookups only), read-only
import sys,time,json; sys.path.insert(0,'.')
from _ro import ro
c=ro('/workspace/master-betting/data/snapshots.db')
out={}
for t,mx in [('kalshi_ladder_snapshot',6191453),('line_snapshot',5672103)]:
    rows=[]
    step=mx//40
    for i in list(range(1,mx,step))+[mx]:
        r=c.execute(f"select id,league,source,fetched_at from {t} where id>=? limit 1",(i,)).fetchone()
        rows.append(r); print(t,r,flush=True)
    out[t]=rows
json.dump(out,open('step1_coverage.json','w'),indent=1)
