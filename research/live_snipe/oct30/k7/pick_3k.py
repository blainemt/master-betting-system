import json,math,itertools
P=json.load(open('pool.json')); P.sort(key=lambda r:-r['cal'])
def ok(s,r):
    early=r['start'].startswith('4:30')
    if any(x['player']==r['player'] for x in s): return False
    if sum(x['event']==r['event'] for x in s)>=(2 if early else 3): return False
    if r['stat'] in ('points','points_rebounds_assists') and any(x['team']==r['team'] and x['stat'] in ('points','points_rebounds_assists') for x in s): return False
    return True
def build(n,base,target=3000,forced=()):
    s=list(forced)
    for r in P:
        if len(s)==n: break
        if r in s or not ok(s,r): continue
        m=base*math.prod(x['mult'] for x in s+[r])
        if m<target: continue
        s.append(r)
    m=base*math.prod(x['mult'] for x in s)
    return s,m,math.prod(x['cal'] for x in s)
res=[]
s,m,p=build(16,10000); res.append(('16-pick hedge',s,m,p))
boosts=[r for r in P if r['mult']>1][:12]
best=None
for k in (1,2):
    for comb in itertools.combinations(boosts,k):
        if 2500*math.prod(x['mult'] for x in comb)<3000: continue
        cs=[]
        if not all(ok(cs,c) or cs.append(c) for c in comb): pass
        s2,m2,p2=build(15,2500,forced=comb)
        if len(s2)==15 and m2>=3000 and (not best or p2>best[3]): best=('15-pick hedge',s2,m2,p2)
res.append(best)
for name,s,m,p in res: print(name,'mult %.0f P(all) %.4f%%'%(m,p*100))
name,s,m,p=max(res,key=lambda x:x[3])
used={r['player'] for r in s}; bk=[]
for r in P:
    if len(bk)==4: break
    if r['player'] in used or r['mult']<1: continue
    if ok(s+bk,r) or True:
        if ok([x for x in s]+bk,r) or r['start'][0]!='4': bk.append(r)
json.dump(dict(structure=name,picks=sorted(s,key=lambda r:-r['cal']),backups=bk,mult=m,p=p),open('slip3k.json','w'),indent=1)
print('CHOSEN',name)
for i,r in enumerate(sorted(s,key=lambda r:-r['cal'])+bk,1): print(i,r['game'],r['start'],r['player'],r['team'],r['side'],r['line'],r['stat'],'%.1f'%(r['cal']*100),r['price'],r['mult'])
