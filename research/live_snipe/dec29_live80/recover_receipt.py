import sys,json,os
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live80')
import place_base as p

label='D29_LIVE80_1000X'
path=p.ROOT+f'data/real_bets/2026-12-29_{label}.json'
assert not os.path.exists(path)
for line in open(p.ROOT+'data/real_kalshi_combos.jsonl'):
 try:d=json.loads(line)
 except:continue
 assert not(d.get('ticket')==label and d.get('placed'))

pending_path=p.D+f'pending_{label}.json'
pending=json.load(open(pending_path))
rec=json.load(open(p.D+'latest_1000X.json'))
mt=pending['market_ticker']
assert rec['rfq']['rfq_id']==pending['rfq_id']
readonly=lambda:p.fp.Transport(p.fp.default_req(),allow_writes=False,deadline=p.time.monotonic()+120)
t=readonly()
p.transport=readonly

s,b=p.transport_get(t,p.fp.TRADE+'/portfolio/fills?ticker='+mt+'&limit=100')
assert s==200
fills=b['fills'];assert len(fills)==1
s,b=p.transport_get(t,p.fp.TRADE+'/portfolio/orders?ticker='+mt+'&limit=50')
assert s==200
orders=[o for o in b.get('orders',[]) if o.get('order_id') in {f['order_id'] for f in fills}]
s,b=p.transport_get(t,p.fp.TRADE+'/markets/'+mt)
assert s==200
actual={(x['market_ticker'],x['side']) for x in b['market']['mve_selected_legs']}
assert actual=={(l['ticker'],l['side']) for l in rec['legs']}
q=next(q for q in rec['rfq']['quotes'] if q['id']==pending['quote_id'])

before=219.4688
after=json.load(open(p.D+'balance_D29_LIVE80.json'))['after']
cost=sum(float(f['count_fp'])*float(f['yes_price_dollars'])+float(f.get('fee_cost') or 0) for f in fills)
assert abs((before-after)-cost)<.001

row=p.log(1000,label,rec,q,fills,orders,before,after,204)
# Preserve actual fill time and document recovery.
row['ts_pt']=p.datetime.fromisoformat(fills[0]['created_time'].replace('Z','+00:00')).astimezone(p.PT).isoformat()
row['receipt_recovered']=True
row['recovery_note']='Kalshi fill confirmed; original receipt was interrupted by a balance rate limit. Leg details are the saved quote-time snapshot; the final check passed before acceptance.'
p.save(path,row)
pending.update(state='filled',order_id=row['order_id'])
p.save(pending_path,pending)
