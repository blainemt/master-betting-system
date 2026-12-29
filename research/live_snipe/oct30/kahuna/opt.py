import json,math,random
from collections import Counter
P=[r for r in json.load(open('../k16/pool.json')) if r['mult']>=1.0 and r['player']!='Al Horford']
# boosted legs must be a model edge: cal >= book no-vig (when known) and cal >= 50%
XH={('Kevin Durant','points_rebounds_assists'),('Kevin Durant','points'),('Miles Bridges','assists'),('Mikal Bridges','assists'),('Aaron Gordon','points_rebounds_assists'),('Bam Adebayo','points_rebounds_assists'),('Darius Garland','points'),('Darius Garland','points_rebounds_assists'),('Jamal Murray','points'),('Jamal Murray','points_rebounds_assists')}
P=[r for r in P if not (r['side']=='under' and (r['player'],r['stat']) in XH)]
P=[r for r in P if r['mult']==1.0 or (r['cal']>=.5 and (r['nv'] is None or r['cal']>=r['nv']))]
PTS=('points','points_rebounds_assists')
def valid(s,cap):
    if len({r['player'] for r in s})<len(s): return False
    if max(Counter(r['event'] for r in s).values())>cap: return False
    pt=[r['team'] for r in s if r['stat'] in PTS]; return len(pt)==len(set(pt))
def run(key,cap,seed=1):
    random.seed(seed); best=None; Q=sorted(P,key=lambda r:-key(r))
    for it in range(200):
        s=[]
        for r in (Q if it==0 else sorted(Q,key=lambda r:-key(r)*random.uniform(.93,1.07))):
            if valid(s+[r],cap): s.append(r)
            if len(s)==16: break
        if len(s)<16: continue
        for _ in range(2000):
            i=random.randrange(16); r=random.choice(Q[:90]); t=s[:i]+[r]+s[i+1:]
            if valid(t,cap) and math.prod(map(key,t))>math.prod(map(key,s)): s=t
        if not best or math.prod(map(key,s))>math.prod(map(key,best)): best=s
    return sorted(best,key=lambda r:-r["cal"]) if best else None
out={}
for name,key in (('kahuna',lambda r:r['cal']*r['mult']),('mid',lambda r:r['cal']*r['mult']**0.5),('safer',lambda r:r['cal'])):
    for cap in (4,5):
        s=run(key,cap)
        if s: out[name]=s; break
for name,s in out.items():
    m=math.prod(r['mult'] for r in s); p=math.prod(r['cal'] for r in s)
    print(name,'payout %.0f p %.4f%% boosts %d maxgame %d'%(7000*m,p*100,sum(r['mult']>1 for r in s),max(Counter(r['event'] for r in s).values())))
    for i,r in enumerate(s,1): print(' ',i,r['game'],r['start'],r['player'],r['team'],r['side'],r['line'],r['stat'],'%.1f'%(r['cal']*100),r['price'],r['mult'],r['nv'] and round(r['nv']*100,1))
json.dump({k:v for k,v in out.items()},open('slips.json','w'),indent=1)
