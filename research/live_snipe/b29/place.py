# Oct 29: place 4 Kalshi MVE combos, $1.50 each incl fees, each EXACTLY once. Authorized by Blaine 10:57 + 11:28 AM PT.
# Rounds of RFQs until first leg start (4:00 PM PT) minus 10 min. Accept rules per tag. Ledger guard prevents double placement.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time,math,os,datetime
ROOT='/workspace/master-betting'; D=ROOT+'/research/live_snipe/b29'
import sys as _sys; _sys.path.insert(0,ROOT); from research.live_snipe import quote_accept as qa  # 2026-10-29 quote-acceptance safety gate
LOG=ROOT+'/data/live_snipe/combos_2026-10-29.jsonl'; GUARD=D+'/placed.json'
STOP=datetime.datetime(2026,10,29,22,50,tzinfo=datetime.timezone.utc).timestamp()  # 3:50 PM PT
TARGET_CC=13900   # $1.39 cost + ~7% fee ~= $1.49
BETS={'A1_strong_large':('big',lambda y,pa: y<=0.05),
      'A2_strong_soft':('soft',lambda y,pa: y<=0.60),
      'B1_large_700_1000x':('B1',lambda y,pa: 1/1000<=y<=1/700),
      'B2_alt_700_1000x':('B2',lambda y,pa: 1/1000<=y<=1/700)}
def log(**k): open(LOG,'a').write(json.dumps(dict(ts=time.time(),**k),default=str)+'\n')
def guard(): return json.load(open(GUARD)) if os.path.exists(GUARD) else {}
def fills_for(mt):
    s,f=req('GET',f'/trade-api/v2/portfolio/fills?ticker={mt}&limit=50'); return [x for x in f.get('fills',[]) if x['market_ticker']==mt]
legs={t:json.load(open(f'{D}/legs_{m}.json')) for t,(m,_) in BETS.items()}
# B1 variant: 41-leg set (B1a) quoted alongside the 45-leg set; same tag guard, whichever lands 700-1000x first
BETS['B1_large_700_1000x#a']=BETS['B1_large_700_1000x']; legs['B1_large_700_1000x#a']=json.load(open(f'{D}/legs_B1a.json'))
base=lambda t:t.split('#')[0]
mkts={}
while time.time()<STOP:
    G=guard(); todo=[t for t in BETS if base(t) not in G]
    if not todo: break
    rfqs={}
    for t in todo:
        L=legs[t]; pa=math.prod(r['ask'] for r in L)
        if t not in mkts:
            s,j=req('POST','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=r['ticker'],event_ticker=r['event'],side='yes') for r in L],with_market_payload=True))
            if s!=200: print(t,'create fail',s,j,flush=True); log(stage='create_fail',tag=t,resp=j); continue
            mkts[t]=j['market_ticker']
        mt=mkts[t]
        if fills_for(mt): G[base(t)]=dict(market=mt,note='fill already exists'); json.dump(G,open(GUARD,'w')); continue
        s,r=req('POST','/trade-api/v2/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TARGET_CC,rest_remainder=False))
        if s not in (200,201): print(t,'rfq fail',s,r,flush=True); continue
        rfqs[t]=dict(rfq=r['id'],mt=mt,pa=pa); print(time.strftime('%H:%M:%S'),t,'rfq',r['id'],'n',len(L),'pa',f'{pa:.3e}',flush=True)
    t0=time.time()
    while rfqs and time.time()-t0<max(90,qa.MAX_COLLECT_S+15):
        for t,v in list(rfqs.items()):
            s,q=req('GET',"/trade-api/v2/communications/quotes?rfq_creator_user_id=<redacted>&limit=100")
            qs=[x for x in q.get('quotes') or [] if x['rfq_id']==v['rfq'] and x['status']=='open']
            _best,_why=qa.choose(qs,v['pa'],time.time()-t0,extra_ok=BETS[t][1])   # waits >=30s/2 quotes; refuses < 80% of posted multiplier
            if _best is None: print(time.strftime('%H:%M:%S'),t,_why,flush=True); log(stage='quote_gate',tag=t,rfq=v['rfq'],n=len(qs),why=_why); continue
            for x in [_best]:
                y=1-float(x['no_bid_dollars']); ok=BETS[t][1](y,v['pa'])
                log(stage='quote',tag=t,rfq=v['rfq'],quote=x['id'],yes=y,mult=round(1/y,1),ok=ok)
                print(time.strftime('%H:%M:%S'),t,'quote yes',y,'mult',round(1/y,1),'ok',ok,flush=True)
                if not ok or base(t) in guard() or fills_for(v['mt']): continue
                r=req('PUT',f"/trade-api/v2/communications/rfqs/{v['rfq']}/quotes/{x['id']}/accept",{"accepted_side":"no"})
                log(stage='accept_sent',tag=t,rfq=v['rfq'],quote=x['id'],market=v['mt'],yes=y,resp=r)
                time.sleep(6); F=fills_for(v['mt'])
                if not F: time.sleep(8); F=fills_for(v['mt'])
                if F:
                    cnt=sum(float(f['count_fp']) for f in F); yp=float(F[0]['yes_price_dollars']); fee=sum(float(f['fee_cost']) for f in F)
                    bal=req('GET','/trade-api/v2/portfolio/balance')[1].get('balance_dollars')
                    rec=dict(tag=base(t),variant=t,market=v['mt'],rfq=v['rfq'],quote=x['id'],order_id=F[0]['order_id'],contracts=cnt,yes_price=yp,cost=cnt*yp,fees=fee,stake=cnt*yp+fee,max_payout=cnt,mult=round(1/yp,1),prod_ask=v['pa'],n_legs=len(legs[t]),placed_at=F[0]['created_time'],balance_after=bal)
                    G=guard(); G[base(t)]=rec; json.dump(G,open(GUARD,'w'),indent=1); log(stage='filled',**rec); print('FILLED',rec,flush=True)
                    for tt in [k for k in rfqs if base(k)==base(t)]:
                        if tt!=t: req('DELETE',f"/trade-api/v2/communications/rfqs/{rfqs[tt]['rfq']}")
                        del rfqs[tt]
                    break
                else: print(t,'accept no fill',r,flush=True)
        time.sleep(5)
    for t,v in rfqs.items(): req('DELETE',f"/trade-api/v2/communications/rfqs/{v['rfq']}")
    if [t for t in BETS if base(t) not in guard()]: time.sleep(20)
print('DONE',json.dumps(guard(),default=str),flush=True)
