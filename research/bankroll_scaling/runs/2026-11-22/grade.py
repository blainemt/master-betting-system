import json,sys,glob,os
sys.path.insert(0,'.')
from kenv import req
R='/workspace/master-betting/'
s,b=req('GET','/trade-api/v2/portfolio/balance'); print('BAL',s,b)
S={};cur='';raw=[]
while True:
    s,st=req('GET','/trade-api/v2/portfolio/settlements?limit=200'+(f'&cursor={cur}' if cur else ''))
    raw+=st.get('settlements',[])
    for x in st.get('settlements',[]): S[x['ticker']]=x
    cur=st.get('cursor')
    if not cur or not st.get('settlements'): break
json.dump(raw,open('settlements_raw.json','w'),indent=1)
print('settlements',len(raw))
rows=[json.loads(l) for l in open(R+'data/real_kalshi_combos.jsonl') if l.strip()]
out=[]
for r in rows:
    if not r.get('id','').startswith(('kalshi_nov21','kalshi_nov22')): continue
    t=r.get('market_ticker'); x=S.get(t)
    legs=json.load(open(R+r['legs_file'])) if r.get('legs_file') and os.path.exists(R+r['legs_file']) else []
    res={}
    tk=[l['ticker'] for l in legs]
    for i in range(0,len(tk),90):
        s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(tk[i:i+90])+'&limit=100')
        for m in j.get('markets',[]): res[m['ticker']]=(m.get('result'),m.get('status'))
    for l in legs: l['result'],l['mstatus']=res.get(l['ticker'],(None,None))
    miss=[dict(leg=l.get('leg'),ask=l.get('market_ask'),model=l.get('model_p'),res=l['result'],st=l['mstatus']) for l in legs if l['result']!='yes']
    o=dict(id=r['id'],stake=r.get('stake'),mult=r.get('multiplier'),payout=r.get('max_payout'),order=r.get('order_id'),ticker=t,
        settled=bool(x),result=(x or {}).get('market_result'),revenue=((x or {}).get('revenue') or 0)/100 if x else None,
        nlegs=len(legs),hits=sum(l['result']=='yes' for l in legs),misses=miss)
    out.append(o); json.dump(legs,open(f"legs_{r['id']}.json",'w'),indent=1)
    print(o['id'],o['stake'],o['mult'],o['settled'],o['result'],o['revenue'],f"{o['hits']}/{o['nlegs']}",'MISS:',[(m['leg'],m['ask'],m['model'],m['res']) for m in miss][:12])
json.dump(out,open('graded_nov21_22.json','w'),indent=1)
# non-pipeline cross-category fills
s,f=req('GET','/trade-api/v2/portfolio/fills?limit=100'); fl=f.get('fills',[])
json.dump(fl,open('fills_raw.json','w'),indent=1)
for x in fl:
    oid=x.get('order_id','')
    if oid[:8] in ('01a20124','01a20139','01a201ab'):
        st=S.get(x['ticker'])
        print('XCAT',oid,x['ticker'],x.get('count_fp') or x.get('count'),x.get('yes_price_dollars') or x.get('yes_price'),x.get('created_time'),'SETTLED' if st else 'open',st and (st.get('market_result'),st.get('revenue')))
s,p=req('GET','/trade-api/v2/portfolio/positions?limit=200&count_filter=position')
for m in p.get('market_positions',[]): print('OPEN',m['ticker'],m.get('position_fp') or m.get('position'),m.get('market_exposure_dollars'))
