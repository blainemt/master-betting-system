"""Paper-only. Pregame factor: |recent-3 avail minutes blend - projected minutes| (both pregame).
Hypothesis: model-vs-market logloss deficit is larger when projected minutes disagree with recent minutes.
Exploratory on Nov 9 (props_round_32 paired_rows); rule frozen for Nov 10 confirmation. promotion=false."""
import gzip,json,math,random
from collections import defaultdict
P='/workspace/master-betting/research/overnight_nov3/props_round_32/evidence/nov9_evaluation/paired_rows.jsonl.gz'
R=[json.loads(l) for l in gzip.open(P,'rt')]
def ll(p,y):p=min(1-1e-6,max(1e-6,p));return -(y*math.log(p)+(1-y)*math.log(1-p))
rows=[]
for r in R:
    y=r.get('conditional_stat_y')
    if y is None or r.get('side')!='yes' or r.get('market_p') is None or r.get('projected_minutes') is None or r.get('candidate_minutes') is None: continue
    # candidate_minutes = 0.23*proj + 0.77*recent3 -> recent3 implied
    gap=(r['candidate_minutes']-r['projected_minutes'])/0.769839
    rows.append(dict(g=r['identity'][0],gap=gap,p=r['original_p'],m=r['market_p'],y=y,sel=r.get('selected')))
print('n',len(rows),'games',len({r['g'] for r in rows}))
def stats(sub):
    d=[ll(r['p'],r['y'])-ll(r['m'],r['y']) for r in sub]
    return sum(d)/len(d)
def boot(lo_sub,hi_sub,B=2000):
    games=sorted({r['g'] for r in lo_sub+hi_sub});rng=random.Random(7);out=[]
    bl=defaultdict(list);bh=defaultdict(list)
    for r in lo_sub:bl[r['g']].append(r)
    for r in hi_sub:bh[r['g']].append(r)
    for _ in range(B):
        s=[rng.choice(games) for _ in games]
        L=[x for g in s for x in bl[g]];H=[x for g in s for x in bh[g]]
        if L and H: out.append(stats(H)-stats(L))
    out.sort();return out[int(.025*len(out))],out[int(.975*len(out))]
res={}
for T in (2,3,4,5):
    hi=[r for r in rows if abs(r['gap'])>=T];lo=[r for r in rows if abs(r['gap'])<T]
    if len(hi)<50: continue
    # direction-aware: does model p err in direction of the gap? overs with gap<0 (recent<proj) should be too high
    res[T]=dict(n_hi=len(hi),n_lo=len(lo),games_hi=len({r['g'] for r in hi}),dLL_hi=stats(hi),dLL_lo=stats(lo),diff=stats(hi)-stats(lo),ci=boot(lo,hi),
      hit_hi=sum(r['y'] for r in hi)/len(hi),p_hi=sum(r['p'] for r in hi)/len(hi),m_hi=sum(r['m'] for r in hi)/len(hi))
# directional: rows where recent < proj by >=3 (minutes down) -> model overconfident on yes?
for name,f in (('recent_below_proj3',lambda r:r['gap']<=-3),('recent_above_proj3',lambda r:r['gap']>=3)):
    s=[r for r in rows if f(r)]
    res[name]=dict(n=len(s),games=len({r['g'] for r in s}),hit=sum(r['y'] for r in s)/max(1,len(s)),p=sum(r['p'] for r in s)/max(1,len(s)),m=sum(r['m'] for r in s)/max(1,len(s)),dLL=stats(s) if s else None)
json.dump(res,open('result.json','w'),indent=1);print(json.dumps(res,indent=1))
