"""Over-side shift LOGO test (pre-stated 2026-11-11 ~00:10 PT, before fitting):
Model p = P(over). Fit one logit shift d on 3 dates, apply to held-out 4th (Nov 5/6/7/10 frozen panels, ESPN finals).
SUCCESS iff held-out LL(shifted) < LL(model) on >=3/4 dates AND pooled game-cluster bootstrap CI of LL(shift)-LL(model) < 0.
Also report vs market and vs fixed 50/50. Paper only."""
import gzip,json,math,random,sys
sys.path.insert(0,'../lateout_retro')
ROOT='/workspace/master-betting'
exec(open('../lateout_retro/analyze.py').read().split("Q=('")[0])  # ll, box
L=lambda p:math.log(p/(1-p));S=lambda x:1/(1+math.exp(-x))
cl=lambda p:min(1-1e-4,max(1e-4,p))
P={'2026-11-05':'../lateout_retro/panel_2026-11-05_frozen.jsonl.gz','2026-11-06':'../lateout_retro/panel_2026-11-06_frozen.jsonl.gz',
 '2026-11-07':'../lateout_retro/panel_2026-11-07_frozen.jsonl.gz','2026-11-10':'../minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz'}
D={}
for d,f in P.items():
    R=[json.loads(l) for l in gzip.open(f,'rt')];B={g:box(g) for g in {r['g'] for r in R}};rows=[]
    for r in R:
        s=B[r['g']].get(r['player'])
        if s is None:continue
        r['y']=int(s[r['market'].replace('PROP:','')]>=math.ceil(r['line']));r['p']=cl(r['p']);r['m']=cl(r['m']);rows.append(r)
    D[d]=rows
def fit(rows):
    best=None
    for i in range(-100,101):
        dd=i/200;v=sum(ll(S(L(r['p'])+dd),r['y']) for r in rows)
        if best is None or v<best[0]:best=(v,dd)
    return best[1]
out={};allr=[]
for d in D:
    tr=[r for k in D if k!=d for r in D[k]];dd=fit(tr);te=D[d]
    for r in te:r['ps']=S(L(r['p'])+dd);r['pb']=(r['p']+r['m'])/2
    n=len(te);f=lambda k:round(sum(ll(r[k],r['y']) for r in te)/n,4)
    out[d]=dict(n=n,games=len({r['g'] for r in te}),shift=dd,mean_p=round(sum(r['p'] for r in te)/n,3),hit=round(sum(r['y'] for r in te)/n,3),
      LL_model=f('p'),LL_shift=f('ps'),LL_mkt=f('m'),LL_5050=f('pb'));allr+=te
G={};[G.setdefault(r['g'],[]).append(ll(r['ps'],r['y'])-ll(r['p'],r['y'])) for r in allr]
gs=list(G);random.seed(7);bs=[]
for _ in range(2000):
    s=[random.choice(gs) for _ in gs];v=[x for g in s for x in G[g]];bs.append(sum(v)/len(v))
bs.sort();pooled=sum(x for g in gs for x in G[g])/len(allr)
wins=sum(out[d]['LL_shift']<out[d]['LL_model'] for d in out)
out['pooled']=dict(n=len(allr),games=len(gs),dLL=round(pooled,4),ci=[round(bs[50],4),round(bs[1949],4)],wins=f'{wins}/4',
  LL_model=round(sum(ll(r['p'],r['y']) for r in allr)/len(allr),4),LL_shift=round(sum(ll(r['ps'],r['y']) for r in allr)/len(allr),4),
  LL_mkt=round(sum(ll(r['m'],r['y']) for r in allr)/len(allr),4),LL_5050=round(sum(ll(r['pb'],r['y']) for r in allr)/len(allr),4))
out['success']=wins>=3 and bs[1949]<0
json.dump(out,open('result.json','w'),indent=1);print(json.dumps(out,indent=1))
