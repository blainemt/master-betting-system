import json,sys
sys.path.insert(0,'.')
from kenv import req
S={};cur=''
while True:
    s,st=req('GET','/trade-api/v2/portfolio/settlements?limit=200'+(f'&cursor={cur}' if cur else ''))
    for x in st.get('settlements',[]): S[x['ticker']]=x
    cur=st.get('cursor')
    if not cur or not st.get('settlements'): break
rows=[json.loads(l) for l in open('/workspace/master-betting/data/real_kalshi_combos.jsonl') if l.strip()]
out=[]
for r in rows:
    x=S.get(r.get('market_ticker'))
    out.append(dict(id=r.get('id') or r.get('order_id') or r.get('market_ticker'),date=(r.get('placed_at') or '')[:10],stake=r.get('stake') or r.get('cost'),mult=r.get('multiplier'),size=r.get('size'),payout=r.get('max_payout'),
        result=(x or {}).get('market_result'),revenue=((x or {}).get('revenue') or 0)/100 if x else None, src=r.get('source'), in_game=r.get('in_game')))
json.dump(out,open('graded_all.json','w'),indent=1)
# leg results nov20
L={}
for T in ('T1_27','T2_25','T3_24'):
    legs=json.load(open(f'/workspace/master-betting/data/real_bets/kalshi_nov20_{T}leg_legs.json'))
    tk=[l['ticker'] for l in legs]
    s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(tk)+'&limit=100')
    M={m['ticker']:m for m in j.get('markets',[])}
    for l in legs:
        l['result']=M.get(l['ticker'],{}).get('result')
    L[T]=legs
    miss=[(l['leg'],l['market_ask'],l['model_p']) for l in legs if l['result']!='yes']
    print(T,len(legs),'hit',sum(l['result']=='yes' for l in legs),'miss',miss)
json.dump(L,open('nov20_legs_graded.json','w'),indent=1)
print(len(out),sum(1 for o in out if o['result'] is None))
