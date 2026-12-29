import json, math, sys, collections
sys.path.insert(0,'.')
from spec_helpers import key
P=json.load(open('pool.json')); used=set(P['used'])
nhl=[c for c in P['U'] if c['ticker'] not in used]
nfl=json.load(open('nfl29/pool_nfl.json'))
ALL=[c for c in nhl+nfl if c['p']>=0.70 and c['ask_now']<=c['p'] and c['ask_size']>=10]
def sc(c): return math.log(1/c['ask_now'])/math.log(1/c['p'])
def build(target, avoid=set(), minp=0.70, maxper=5, sports=None):
    pool=[c for c in ALL if c['p']>=minp and (sports is None or c['sport'] in sports)]
    by=collections.defaultdict(list)
    for c in pool: by[c['game']].append(c)
    for g in by: by[g].sort(key=lambda c:(c['ticker'] in avoid, -sc(c), -c['p']))
    games=sorted(by, key=lambda g:-sc(by[g][0]))
    legs=[]; usedp=set()
    for rnd in range(maxper):
        for g in games:
            if math.prod(c['ask_now'] for c in legs or [dict(ask_now=1)])<=1/target: break
            cand=[c for c in by[g] if key(c['player']) not in usedp]
            if not cand: continue
            have={l['team'] for l in legs if l['game']==g}
            pref=[c for c in cand if c['team'] not in have] or cand
            c=pref[0]; legs.append(c); usedp.add(key(c['player']))
    return legs
def summ(t,legs):
    pa=math.prod(c['ask_now'] for c in legs); mj=math.prod(c['p'] for c in legs)
    print(t,'n',len(legs),'posted',round(1/pa,1),'model_joint',f'{mj:.4%}','fair_mult',round(1/mj,1),'games',len({c['game'] for c in legs}),'maxper',collections.Counter(c['game'] for c in legs).most_common(1)[0][1],'sports',dict(collections.Counter(c['sport'] for c in legs)),'minp',round(min(c['p'] for c in legs),3))
if __name__=='__main__':
    print('pool',len(ALL),collections.Counter(c['sport'] for c in ALL),'games',len({c['game'] for c in ALL}))
    out={}
    avoid=set()
    for tag,t in (('BIG250',float(sys.argv[1]) if len(sys.argv)>1 else 800),('BIG500',float(sys.argv[2]) if len(sys.argv)>2 else 1600),('BIG750',float(sys.argv[3]) if len(sys.argv)>3 else 2600)):
        L=build(t,avoid); summ(tag,L); out[tag]=L; avoid|={c['ticker'] for c in L}
        json.dump(L,open(f'legs_{tag}.json','w'),indent=1,default=str)
