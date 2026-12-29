
import sys,json; sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); import kq
from concurrent.futures import ThreadPoolExecutor
d=json.load(open('kalshi_pull.json'))
fills=d['fills']['body']['fills']
sel=[f for f in fills if f['created_time']>='2026-12-12T08']
tk={}
for f in sel: tk.setdefault(f['ticker'],[]).append(f)
def get(t):
    s,b=kq.req('GET','/trade-api/v2/markets/'+t); return t,b.get('market',{})
with ThreadPoolExecutor(6) as ex: mk=dict(ex.map(get,list(tk)))
legs=sorted({l['market_ticker'] for m in mk.values() for l in m.get('mve_selected_legs',[])})
with ThreadPoolExecutor(6) as ex: lm=dict(ex.map(get,legs))
json.dump({'combos':mk,'legs':lm},open('since_dec12.json','w'),indent=1)
sett={s['ticker']:s for s in d['settlements']['body']['settlements']}
for t,fs in tk.items():
    m=mk[t]; L=m.get('mve_selected_legs',[])
    cost=sum(float(f['count_fp'])*float(f['yes_price_dollars']) for f in fs)
    cnt=sum(float(f['count_fp']) for f in fs)
    lost=[l for l in L if lm[l['market_ticker']].get('result') in ('yes','no') and lm[l['market_ticker']]['result']!=l['side']]
    won=sum(1 for l in L if lm[l['market_ticker']].get('result')==l['side'])
    st=sett.get(t)
    print('=====',t[-6:],'orders',[f['order_id'] for f in fs],'filled',fs[0]['created_time'],'contracts',cnt,'cost',round(cost,4),'status',m.get('status'),'result',m.get('result'),'legs',len(L),'won',won,'settled',st and (st['settled_time'],st['market_result'],st['revenue'],st.get('fee_cost')))
    for l in lost:
        x=lm[l['market_ticker']]
        print('    MISSED',l['side'].upper(),'|',x.get('yes_sub_title') or x.get('title'),'| result',x.get('result'),'|',l['market_ticker'])

