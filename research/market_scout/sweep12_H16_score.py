import json,math,random,urllib.request,collections,time
exec(open('research/market_scout/sweep9_H13_legs.py').read().split('# first logged appearance')[0])
lines=open('research/bankroll_scaling/safe_leg_requote_log.jsonl').read().splitlines()
rows.clear()
# BUG FIX (before reading any corrected result; not a rule change): ask_at_place/bid_at_place hold YES prices ("legacy meaning", live_snipe place.py),
# so for NO legs they are the wrong side. Use the side-specific ask (= live_ask) first; ask_at_place only for YES legs.
def walk(rec, ts):
    if not isinstance(rec,dict): return
    ss=rec.get('sets') or []
    if isinstance(ss,dict): ss=list(ss.values())
    for s in ss: walk(s, ts)
    legs=rec.get('legs')
    if isinstance(legs,dict): legs=list(legs.values())
    if isinstance(legs,list):
        for L in legs:
            if not isinstance(L,dict): continue
            t=L.get('ticker'); side=str(L.get('side','yes')).lower()
            a=L.get('ask', L.get('live_ask', L.get('ask_at_place') if side=='yes' else None))
            b=L.get('bid', L.get('live_bid'))
            p=L.get('cal_use', L.get('cal_p', L.get('cons_p', L.get('model_p'))))
            if t and isinstance(a,(int,float)): rows.append(dict(ts=ts,ticker=t,side=side,ask=a,bid=b,p=p))
for i,l in enumerate(lines):
    try:d=json.loads(l)
    except: continue
    n0=len(rows); walk(d, d.get('ts_pt') or d.get('ts_rfq'))
    for r in rows[n0:]: r['line']=i
old={(r['ticker'],r['side']) for r in rows if r['line']<346}
first={}
for r in rows:
    k=(r['ticker'],r['side'])
    if r['line']>=346 and k not in old and k not in first: first[k]=r
L=list(first.values()); print('legs',len(L))
tick=sorted({r['ticker'] for r in L}); res={}
for i in range(0,len(tick),100):
    url='https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers='+','.join(tick[i:i+100])
    d={'markets':[]}
    for att in range(3):
        try: d=json.load(urllib.request.urlopen(url,timeout=30)); break
        except Exception: time.sleep(2)
    for m in d.get('markets',[]): res[m['ticker']]=m
print('fetched',len(res),'of',len(tick))
def fee(p): return math.ceil(round(0.07*p*(1-p)*100,6))/100
S=[]; excl=collections.Counter()
for r in L:
    m=res.get(r['ticker'])
    if not m: excl['missing']+=1; continue
    if m.get('status') not in ('settled','finalized','determined') or m.get('result') not in ('yes','no'): excl[(m.get('status'),m.get('result'))]+=1; continue
    a=r['ask']
    if not (0.01<a<0.99): excl['ask_edge']+=1; continue
    if not isinstance(r.get('p'),(int,float)): excl['no_p']+=1; continue
    win=1.0 if m['result']==r['side'] else 0.0
    c=a+fee(a); c100=a+0.07*a*(1-a)
    S.append(dict(r,win=win,cost=c,roi100=(win-c100)/c100,ev='-'.join(r['ticker'].split('-')[:2])))
print('scored',len(S),'excluded',dict(excl))
def roi(rs):
    c=sum(x['cost'] for x in rs); return sum(x['win']-x['cost'] for x in rs)/c if c else float('nan')
def boot(rs,seed=20261203,n=2000):
    evs=collections.defaultdict(list)
    for x in rs: evs[x['ev']].append(x)
    keys=list(evs); rnd=random.Random(seed); out=[]
    for _ in range(n):
        out.append(roi([x for k in (rnd.choice(keys) for _ in keys) for x in evs[k]]))
    out.sort(); return out[int(.025*n)],out[int(.975*n)]
def summ(name,rs):
    if not rs: print(name,'n=0'); return
    ne=len({x['ev'] for x in rs}); lo,hi=boot(rs) if ne>2 else (float('nan'),)*2
    evo=sorted({x['ev'] for x in rs}); h=set(evo[:len(evo)//2])
    print(f"{name}: n={len(rs)} ev={ne} ROI={roi(rs):+.2%} CI[{lo:+.2%},{hi:+.2%}] C100={sum(x['roi100'] for x in rs)/len(rs):+.2%} hit={sum(x['win'] for x in rs)/len(rs):.3f} meanask={sum(x['ask'] for x in rs)/len(rs):.3f} meanp={sum(x['p'] for x in rs)/len(rs):.3f} halves {roi([x for x in rs if x['ev'] in h]):+.2%}/{roi([x for x in rs if x['ev'] not in h]):+.2%}")
R=[x for x in S if x['p']>=0.80 and x['ask']<0.80]
summ('PRIMARY R (p>=.80, ask<.80)',R)
summ('agree (p>=.80, ask>=.80)',[x for x in S if x['p']>=0.80 and x['ask']>=0.80])
summ('p-cost>=.05',[x for x in S if x['p']-x['cost']>=0.05])
summ('all',S)
for fam,pre in (('NBA props','KXNBA'),('NCAAMB','KXNCAAMB'),('NHL','KXNHL')):
    summ('R '+fam,[x for x in R if x['ticker'].startswith(pre)])
    summ('all '+fam,[x for x in S if x['ticker'].startswith(pre)])
print('R ask buckets'); 
for lo_,hi_ in ((0,0.6),(0.6,0.7),(0.7,0.75),(0.75,0.8)): summ(f' R ask[{lo_},{hi_})',[x for x in R if lo_<=x['ask']<hi_])
json.dump(S,open('research/market_scout/sweep12_H16_results.json','w'))
