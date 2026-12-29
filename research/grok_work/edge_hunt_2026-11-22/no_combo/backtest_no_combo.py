#!/usr/bin/env python3
"""Deep-NO-rung combo backtest. Paper only, reads ../legs_{lg}.json (last pregame Kalshi ask <=6h pre-start, settled).
Per-leg calibration + combo simulation using REAL joint outcomes (correlation preserved by construction)."""
import json,math,random,collections,datetime as dt,sys
random.seed(7)
FEE=0.07
def fee(p): return FEE*p*(1-p)
SPLIT={'nfl':'2026-11-13','nba':'2026-11-10','nhl':'2026-11-10'}
def pt_date(s):
    return (dt.datetime.fromisoformat(s.replace('Z','+00:00'))-dt.timedelta(hours=8)).date().isoformat()
out={}
def legstats(L):
    n=len(L);
    if not n: return None
    h=sum(x['hit'] for x in L); a=sum(x['ask'] for x in L); c=sum(x['ask']+fee(x['ask']) for x in L)
    # clustered SE by event on (hit-cost)
    g=collections.defaultdict(list)
    for x in L: g[x['event']].append(x['hit']-x['ask']-fee(x['ask']))
    m=(h-c)/n; G=len(g)
    var=sum((sum(v)-m*len(v))**2 for v in g.values())/(n*n)*G/max(G-1,1)
    se=math.sqrt(var)
    return dict(n=n,games=G,hit=round(h/n,4),ask=round(a/n,4),edge_pp_vs_cost=round(100*m,2),se_pp=round(100*se,2),
                lcb90_pp=round(100*(m-1.2816*se),2),roi_single=round((h-c)/c*100,2),hit_over_ask=round(h/a,4))
def combo_sim(L,k,maxpg,lo,hi,trials=400):
    # by slate date; sample k legs, distinct tickers & players, <=maxpg per game. price=prod(ask), combo fee once.
    bydate=collections.defaultdict(list)
    for x in L:
        if lo<=x['ask']<hi: bydate[pt_date(x['start'])].append(x)
    res=[];perdate={}
    for d,P in bydate.items():
        if len({x['event'] for x in P})*maxpg<k: continue
        wins=0;ret=0;cnt=0;mult=0
        for _ in range(trials):
            random.shuffle(P); pick=[];pg=collections.Counter();pl=set()
            for x in P:
                if pg[x['event']]>=maxpg or (x['player'] and x['player'] in pl): continue
                pick.append(x);pg[x['event']]+=1;pl.add(x['player'])
                if len(pick)==k: break
            if len(pick)<k: continue
            pr=math.prod(x['ask'] for x in pick); cost=pr+fee(pr)
            w=all(x['hit'] for x in pick); wins+=w; ret+=(1/cost if w else 0); cnt+=1; mult+=1/cost
        if cnt: perdate[d]=dict(p_win=wins/cnt,ev=ret/cnt-1,mult=mult/cnt,trials=cnt,pool=len(P)); 
    if not perdate: return None
    ds=sorted(perdate); evs=[perdate[d]['ev'] for d in ds]
    m=sum(evs)/len(evs); sd=(sum((e-m)**2 for e in evs)/max(len(evs)-1,1))**.5
    return dict(k=k,maxpg=maxpg,band=f'{lo}-{hi}',slates=len(ds),avg_mult=round(sum(perdate[d]['mult'] for d in ds)/len(ds),2),
                p_win=round(sum(perdate[d]['p_win'] for d in ds)/len(ds),4),
                implied_p=round(sum(1/perdate[d]['mult'] for d in ds)/len(ds),4),
                ev=round(m,4),ev_se=round(sd/math.sqrt(len(ds)),4),
                slates_won_any=sum(perdate[d]['p_win']>0 for d in ds))
for lg in ('nfl','nba','nhl'):
    A=[x for x in json.load(open(f'../legs_{lg}.json')) if x['side']=='NO' and x['mins_before']<=360 and x['market'].startswith('PROP')]
    R=out[lg]={}
    for lo,hi in ((0.85,0.90),(0.90,0.94),(0.94,0.97),(0.97,0.99),(0.90,0.98)):
        B=[x for x in A if lo<=x['ask']<hi]
        for sp,f in (('disc',lambda x:x['start'][:10]<SPLIT[lg]),('hold',lambda x:x['start'][:10]>=SPLIT[lg]),('all',lambda x:True)):
            R[f'{lo}-{hi}|{sp}']=legstats([x for x in B if f(x)])
        for mk in sorted({x['market'] for x in B}):
            R[f'{lo}-{hi}|{mk}|all']=legstats([x for x in B if x['market']==mk])
    C=out[lg+'_combo']=[]
    for (k,lo,hi) in ((22,0.90,0.98),(22,0.92,0.99),(30,0.90,0.98),(15,0.85,0.95),(25,0.85,0.95),(35,0.88,0.97),(45,0.88,0.97)):
        for maxpg in (2,4):
            for sp,f in (('disc',lambda x:x['start'][:10]<SPLIT[lg]),('hold',lambda x:x['start'][:10]>=SPLIT[lg])):
                r=combo_sim([x for x in A if f(x)],k,maxpg,lo,hi)
                if r: r['split']=sp; C.append(r)
json.dump(out,open('backtest_no_combo.json','w'),indent=1)
for lg in ('nfl','nba','nhl'):
    print('==',lg)
    for kk,v in out[lg].items():
        if v and v['n']>=60 and kk.count('|')==1: print(kk,v)
    for kk,v in out[lg].items():
        if v and v['n']>=150 and kk.count('|')==2 and '0.90-0.98' in kk: print(kk,v)
    for r in out[lg+'_combo']: print(r)
