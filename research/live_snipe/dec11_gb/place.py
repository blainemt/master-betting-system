"""Place one fixed-leg $1 Kalshi combo from gb_tickets.json. usage: place.py NAME"""
import sys,json,time,math
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe')
import kq
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from research.live_snipe.preplacement_check import kalshi_taker_fee
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); TC=10500
UID='<redacted>'
NAME=sys.argv[1]
T=json.load(open('/workspace/gb_fun/gb_tickets.json'))['tickets'][NAME]
sel=T['legs']
def now(): return datetime.now(PT).isoformat(timespec='seconds')
def log(d):
    d['ts']=now(); d['tag']=NAME
    open('/workspace/gb_fun/place_log.jsonl','a').write(json.dumps(d,default=str)+'\n')
# duplicate guard
for f in ['/workspace/gb_fun/placed_%s.json'%NAME]:
    try: json.load(open(f)); print('ALREADY PLACED',NAME); sys.exit(0)
    except FileNotFoundError: pass
s,o=kq.req('GET',P+'/portfolio/orders?limit=20')
today=[x for x in o.get('orders',[]) if x.get('created_time','')>'2026-12-10T23:40']
if today: print('NOTE orders since 3:40 PM PT:',[(x['created_time'],x['ticker'],x['status']) for x in today],flush=True)
def earliest_ok():
    e=min(datetime.fromisoformat(l['start_iso']) for l in sel)
    return datetime.now(PT) <= e+timedelta(minutes=10), e
ok,e=earliest_ok()
if not ok: print('TOO CLOSE to earliest tip',e); sys.exit(7)
for _ in range(40):
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=c['t'],event_ticker=c['ev'],side=c['side']) for c in sel],with_market_payload=False))
    if s==200: break
    d=str(j.get('error',{}).get('details','')); bad=[t for t in d.split(',') if t]
    print('create fail',s,str(j)[:220],flush=True)
    drop=[c for c in sel if c['t'] in bad[-1:]] if bad else sel[-1:]
    if not drop: drop=sel[-1:]
    sel=[c for c in sel if c not in drop]
else: sys.exit(2)
posted=1/math.prod(c['ask'] for c in sel); print(NAME,'legs',len(sel),'posted',round(posted,1),flush=True)
mt=j['market_ticker']
s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
if s==409:
    s2,x=kq.req('GET',P+f'/communications/rfqs?market_ticker={mt}&status=open&limit=20')
    for q in x.get('rfqs') or []:
        if q.get('creator_id')=='d627b2a9a3d29b0ef4a36a7281619b24eee2ac7ac8534c41963771d69cf13d57': kq.req('DELETE',P+f"/communications/rfqs/{q['id']}")
    s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
if s not in (200,201): print('rfq fail',s,r); sys.exit(3)
rid=r['id']; print('RFQ',rid,mt,flush=True)
SEEN={}; t0=time.time(); chosen=None
while time.time()-t0<45:
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={UID}&rfq_id={rid}&limit=100')
    Q=[]
    for x in q.get('quotes') or []:
        if x.get('rfq_id')!=rid or x.get('status')!='open' or x.get('no_bid_dollars') is None or x.get('no_contracts_fp') is None: continue
        y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp'])
        if not 0<y<1: continue
        allin=n*y+kalshi_taker_fee(y,n); Q.append(dict(x=x,y=y,n=n,allin=allin,mult=n/allin))
    for c in Q: SEEN[c['x']['id']]=c
    live=[c for c in Q if 0.50<=c['allin']<=3.00]
    print('poll',len(Q),[round(c['allin'],2) for c in Q],flush=True)
    if live and time.time()-t0>=12: chosen=max(live,key=lambda c:c['mult']); break
    time.sleep(3)
if not chosen:
    kq.req('DELETE',P+f'/communications/rfqs/{rid}'); log(dict(filled=False,reason='no quote',quotes=len(SEEN),best=max([c['mult'] for c in SEEN.values()] or [0]),posted=posted))
    print('NO QUOTE; quotes',len(SEEN),'best',round(max([c['mult'] for c in SEEN.values()] or [0]),1)); sys.exit(1)
ok,e=earliest_ok()
if not ok:
    kq.req('DELETE',P+f'/communications/rfqs/{rid}'); print('TOO CLOSE at accept'); sys.exit(7)
bal={}
for _ in range(10):
    s,b=kq.req('GET',P+'/portfolio/balance')
    if 'balance_breakdown' in b: bal={x['exchange_index']:float(x['balance']) for x in b['balance_breakdown']}; break
    time.sleep(2)
if bal.get(1,0)<chosen['allin']+0.01:
    kq.req('DELETE',P+f'/communications/rfqs/{rid}'); print('cash short',bal); sys.exit(12)
x=chosen['x']; st,resp=kq.req('PUT',P+f"/communications/rfqs/{rid}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',st,str(resp)[:200],flush=True)
F=[]
for i in range(12):
    time.sleep(3); s,f=kq.req('GET',P+f"/portfolio/fills?ticker={mt}&limit=50"); F=[z for z in f.get('fills') or [] if z.get('market_ticker')==mt]
    if F: break
kq.req('DELETE',P+f'/communications/rfqs/{rid}')
if not F: log(dict(filled=False,reason='accepted but no fill seen',accept_status=st)); print('NO FILL SEEN'); sys.exit(1)
oid=F[0]['order_id']; cnt=sum(float(z['count_fp']) for z in F); cost=sum(float(z['count_fp'])*float(z['yes_price_dollars']) for z in F); fe=sum(float(z['fee_cost']) for z in F); allin=cost+fe
rec=dict(tag=NAME,ts_pt=now(),order_id=oid,mve=mt,rfq=rid,legs=sel,n_legs=len(sel),contracts=cnt,cost=cost,fee=fe,allin=allin,payout=cnt,fill_mult=cnt/allin if allin else None,posted=posted,fills=F)
json.dump(rec,open('/workspace/gb_fun/placed_%s.json'%NAME,'w'),indent=1,default=str)
json.dump(rec,open('/workspace/master-betting/data/real_bets/dec10_%s_receipt.json'%NAME,'w'),indent=1,default=str)
log(dict(filled=True,order_id=oid,allin=allin,payout=cnt,fill_mult=cnt/allin))
print('FILLED',NAME,oid,'legs',len(sel),'allin %.4f'%allin,'payout %.2f'%cnt,'mult %.1f'%(cnt/allin),'posted %.1f'%posted,flush=True)
