# Dec 9 Dabble normal-line calibration: nightly_dabble_grade audit (ESPN box) joined to pick_log model fields (read-only).
import gzip,json,collections,sqlite3
d=json.load(gzip.open('data/iteration/dabble_2026-12-10_rerun/normal_line_audit_2026-10-21_2026-12-09.json.gz'))['Dabble']
x=[r for r in d if r['game_date']=='2026-12-09']
print('Dec 9 audit rows',len(x),collections.Counter(r['result'] for r in x),collections.Counter(r['reason'] for r in x if r['result'] not in('win','loss')).most_common(5))
c=sqlite3.connect('file:data/master.db?mode=ro',uri=True,timeout=60)
ids=[r['id'] for r in x]
pl={}
for i in range(0,len(ids),500):
    q=ids[i:i+500]
    for row in c.execute(f"select id,model_prob,cal_p,market_nv,start_utc,shown_at,leg_key from pick_log where id in ({','.join('?'*len(q))})",q): pl[row[0]]=row
g=[r for r in x if r['result'] in('win','loss')]
print('graded',len(g),'hit %.1f%%'%(100*sum(r['result']=='win' for r in g)/len(g)))
# first pregame row per leg_key
seen={}
for r in sorted(g,key=lambda r:r['shown_at']):
    p=pl.get(r['id'])
    if not p or p[6] in seen: continue
    if p[4] and r['shown_at']>=p[4].replace('Z','+00:00'): continue
    seen[p[6]]=(r,p)
u=list(seen.values()); print('unique pregame legs',len(u))
for lo,hi in ((0,.5),(.5,.6),(.6,.65),(.65,.7),(.7,.75),(.75,1.01)):
    v=[(r,p) for r,p in u if p[1] is not None and lo<=p[1]<hi]
    if v: print(f' model [{lo},{hi}) n {len(v)} hit {100*sum(r["result"]=="win" for r,p in v)/len(v):.1f} model {100*sum(p[1] for r,p in v)/len(v):.1f}')
v=[(r,p) for r,p in u if p[3] is not None]
if v: print(' with market_nv n',len(v),'hit %.1f nv %.1f'%(100*sum(r["result"]=="win" for r,p in v)/len(v),100*sum(p[3] for r,p in v)/len(v)))
