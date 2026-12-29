
import json,math,random,urllib.request,collections,time
L=json.load(open('/tmp/ms_h13_legs.json'))
tick=sorted({r['ticker'] for r in L})
res={}
for i in range(0,len(tick),100):
    url='https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers='+','.join(tick[i:i+100])
    for att in range(3):
        try:
            d=json.load(urllib.request.urlopen(url,timeout=30)); break
        except Exception as e: time.sleep(2); d={'markets':[]}
    for m in d.get('markets',[]): res[m['ticker']]=m
print('fetched',len(res),'of',len(tick))
st=collections.Counter((m.get('status'),m.get('result')) for m in res.values()); print(st.most_common(8))
def fee(p): return math.ceil(round(0.07*p*(1-p)*100,6))/100
S=[]; excl=collections.Counter()
for r in L:
    m=res.get(r['ticker'])
    if not m: excl['missing']+=1; continue
    if m.get('status') not in ('settled','finalized','determined') or m.get('result') not in ('yes','no'): excl[(m.get('status'),m.get('result'))]+=1; continue
    a=r['ask']
    if not (0.01<a<0.99): excl['ask_edge']+=1; continue
    win=1.0 if m['result']==r['side'] else 0.0
    c=a+fee(a); c100=a+0.07*a*(1-a)
    ev='-'.join(r['ticker'].split('-')[:2])
    S.append(dict(r,win=win,cost=c,roi=(win-c)/c,roi100=(win-c100)/c100,ev=ev))
print('scored',len(S),'excluded',dict(excl))
def boot(rows,seed=20261202,n=2000):
    evs=collections.defaultdict(list)
    for x in rows: evs[x['ev']].append(x)
    keys=list(evs); rnd=random.Random(seed); out=[]
    for _ in range(n):
        smp=[x for k in (rnd.choice(keys) for _ in keys) for x in evs[k]]
        out.append(sum(x['win']-x['cost'] for x in smp)/sum(x['cost'] for x in smp))
    out.sort(); return out[int(.025*n)],out[int(.975*n)]
def summ(name,rows):
    if not rows: print(name,'n=0'); return
    roi=sum(x['win']-x['cost'] for x in rows)/sum(x['cost'] for x in rows)
    r100=sum(x['roi100'] for x in rows)/len(rows)
    ne=len({x['ev'] for x in rows}); lo,hi=boot(rows) if ne>2 else (float('nan'),)*2
    hr=sum(x['win'] for x in rows)/len(rows); ma=sum(x['ask'] for x in rows)/len(rows)
    rows2=sorted(rows,key=lambda x:str(x['ts'])); h=len(rows2)//2
    def r(rs): return sum(x['win']-x['cost'] for x in rs)/max(1e-9,sum(x['cost'] for x in rs))
    print(f"{name}: n={len(rows)} ev={ne} ROI={roi:+.2%} CI[{lo:+.2%},{hi:+.2%}] C100meanROI={r100:+.2%} hit={hr:.3f} meanask={ma:.3f} halves {r(rows2[:h]):+.2%}/{r(rows2[h:]):+.2%}")
    return roi
safe=[x for x in S if x['ask']>=0.75]
summ('PRIMARY ask>=0.75',safe)
summ('all',S)
for lo_,hi_ in ((0.75,0.90),(0.90,0.95),(0.95,1.0)): summ(f'[{lo_},{hi_})',[x for x in S if lo_<=x['ask']<hi_])
for s in ('yes','no'): summ('safe '+s,[x for x in safe if x['side']==s])
for sp in ('KXNBA','KXNFL','KXNHL'): summ('safe '+sp,[x for x in safe if x['ticker'].startswith(sp)])
mp=[x for x in S if isinstance(x.get('p'),(int,float))]
val=[x for x in mp if x['p']-x['cost']>=0.02]; nov=[x for x in mp if x['p']-x['cost']<0.02]
summ('H13b value>=2c',val); summ('H13b not-value',nov)
# paired bootstrap diff
evs=collections.defaultdict(list)
for x in mp: evs[x['ev']].append(x)
keys=list(evs); rnd=random.Random(20261202); d=[]
def roi(rs): c=sum(x['cost'] for x in rs); return (sum(x['win']-x['cost'] for x in rs)/c) if c else None
for _ in range(2000):
    smp=[x for k in (rnd.choice(keys) for _ in keys) for x in evs[k]]
    a=roi([x for x in smp if x['p']-x['cost']>=0.02]); b=roi([x for x in smp if x['p']-x['cost']<0.02])
    if a is not None and b is not None: d.append(a-b)
d.sort(); print('H13b diff CI',f"[{d[int(.025*len(d))]:+.2%},{d[int(.975*len(d))]:+.2%}]", 'point', f"{(roi(val) or 0)-(roi(nov) or 0):+.2%}")
hi=[x for x in mp if x['ask']>=0.90]
if hi: print('calib ask>=0.90 with p: n',len(hi),'mean p',round(sum(x['p'] for x in hi)/len(hi),3),'hit',round(sum(x['win'] for x in hi)/len(hi),3),'mean ask',round(sum(x['ask'] for x in hi)/len(hi),3))
json.dump(S,open('/workspace/master-betting/research/market_scout/sweep9_H13_results.json','w'))

