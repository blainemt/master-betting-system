import json,math,random
P=[r for r in json.load(open('pool.json')) if r['mult']<=1.0 and r['player']!='Al Horford']
P.sort(key=lambda r:-r['cal']); LO,HI=3000/7000,4000/7000
PTS=('points','points_rebounds_assists')
def valid(s):
    if len({r['player'] for r in s})<len(s): return False
    from collections import Counter
    if max(Counter(r['event'] for r in s).values())>4: return False
    pt=[r['team'] for r in s if r['stat'] in PTS]
    return len(pt)==len(set(pt))
def score(s):
    m=math.prod(r['mult'] for r in s)
    return math.prod(r['cal'] for r in s) if LO<=m<=HI else 0
best=None;random.seed(1)
for it in range(300):
    s=[]
    for r in (P if it==0 else sorted(P,key=lambda r:-r['cal']*random.uniform(.9,1.1))):
        if valid(s+[r]): s.append(r)
        if len(s)==16: break
    # local search swaps
    for _ in range(3000):
        i=random.randrange(16); r=random.choice(P[:80])
        t=s[:i]+[r]+s[i+1:]
        if not valid(t): continue
        cs,ct=score(s),score(t)
        if ct>cs or (cs==0 and abs(math.log(math.prod(x['mult'] for x in t))-math.log(.5))<abs(math.log(math.prod(x['mult'] for x in s))-math.log(.5))): s=t
    if score(s)>0 and (not best or score(s)>score(best)): best=s
s=sorted(best,key=lambda r:-r['cal']); m=math.prod(r['mult'] for r in s)
used={r['player'] for r in s}; bk=[]
for r in P:
    if r['player'] in used or r['player'] in {b['player'] for b in bk}: continue
    bk.append(r)
    if len(bk)==4: break
json.dump(dict(picks=s,backups=bk,mult=m,payout=7000*m,p=score(s)),open('slip.json','w'),indent=1)
print('payout %.0f mult %.3f P %.4f%%'%(7000*m,m,score(s)*100))
for i,r in enumerate(s+bk,1): print(i,r['game'],r['start'],r['player'],r['team'],r['side'],r['line'],r['stat'],'%.1f'%(r['cal']*100),r['price'],r['mult'])
