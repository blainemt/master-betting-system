# Oct 29 12:40 PM PT: place C1 (alt-everything, 49 legs, Model>=81%) and C2 (NHL no-goal, 26 legs) Kalshi MVE combos, $1.50 cap each incl fees,
# EACH EXACTLY ONCE. Authorized by Blaine [pt317u] + 12:31/12:32/12:35/12:36 PM clarifications. Ledger guard + fill check before any retry.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time,math,os
ROOT='/workspace/master-betting'; D=ROOT+'/research/live_snipe/c1'
import sys as _sys; _sys.path.insert(0,ROOT); from research.live_snipe import quote_accept as qa  # 2026-10-29 quote-acceptance safety gate
LOG=ROOT+'/data/live_snipe/combos_2026-10-29.jsonl'; GUARD=D+'/placed.json'
STOP=time.time()+20*60
TARGET_CC=13900   # $1.39 + ~7% fee ~= $1.49
BETS={'C1_alt_500x':(D+'/legs_C1.json',lambda y,pa: y<=1/500),
      'C2_nhl_nogoal':(ROOT+'/research/live_snipe/c2/legs_C2.json',lambda y,pa: y<=pa*3.5)}
def log(**k): open(LOG,'a').write(json.dumps(dict(ts=time.time(),**k),default=str)+'\n')
def guard(): return json.load(open(GUARD)) if os.path.exists(GUARD) else {}
def fills_for(mt):
    s,f=req('GET',f'/trade-api/v2/portfolio/fills?ticker={mt}&limit=50'); return [x for x in f.get('fills',[]) if x['market_ticker']==mt]
legs={t:json.load(open(f)) for t,(f,_) in BETS.items()}
side=lambda r: r.get('side','yes')
mkts={}
uid='<redacted>'   # RFQ creator_user_id (communications/id has no user_id field)
while time.time()<STOP:
    G=guard(); todo=[t for t in BETS if t not in G]
    if not todo: break
    rfqs={}
    for t in todo:
        L=legs[t]; pa=math.prod(r['ask'] for r in L)
        if t not in mkts:
            s,j=req('POST','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=r['ticker'],event_ticker=r['event'],side=side(r)) for r in L],with_market_payload=True))
            if s!=200: print(t,'create fail',s,j,flush=True); log(stage='create_fail',tag=t,resp=j); continue
            mkts[t]=j['market_ticker']
        mt=mkts[t]
        if fills_for(mt): G[t]=dict(market=mt,note='fill already exists'); json.dump(G,open(GUARD,'w')); continue
        s,r=req('POST','/trade-api/v2/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TARGET_CC,rest_remainder=False))
        if s not in (200,201): print(t,'rfq fail',s,r,flush=True); continue
        rfqs[t]=dict(rfq=r['id'],mt=mt,pa=pa); print(time.strftime('%H:%M:%S'),t,'rfq',r['id'],'n',len(L),'pa',f'{pa:.3e}',flush=True)
    t0=time.time()
    while rfqs and time.time()-t0<max(90,qa.MAX_COLLECT_S+15):
        for t,v in list(rfqs.items()):
            s,q=req('GET',f"/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={v['rfq']}&limit=100")
            qs=[x for x in q.get('quotes') or [] if x['rfq_id']==v['rfq'] and x['status']=='open']
            _best,_why=qa.choose(qs,v['pa'],time.time()-t0,extra_ok=BETS[t][1])   # waits >=30s/2 quotes; refuses < 80% of posted multiplier
            if _best is None: print(time.strftime('%H:%M:%S'),t,_why,flush=True); log(stage='quote_gate',tag=t,rfq=v['rfq'],n=len(qs),why=_why); continue
            for x in [_best]:
                y=1-float(x['no_bid_dollars']); ok=BETS[t][1](y,v['pa'])
                log(stage='quote',tag=t,rfq=v['rfq'],quote=x['id'],yes=y,mult=round(1/y,1),ok=ok)
                print(time.strftime('%H:%M:%S'),t,'quote yes',y,'mult',round(1/y,1),'ok',ok,flush=True)
                if not ok or t in guard() or fills_for(v['mt']): continue
                r=req('PUT',f"/trade-api/v2/communications/rfqs/{v['rfq']}/quotes/{x['id']}/accept",{"accepted_side":"no"})
                log(stage='accept_sent',tag=t,rfq=v['rfq'],quote=x['id'],market=v['mt'],yes=y,resp=r)
                time.sleep(6); F=fills_for(v['mt'])
                if not F: time.sleep(8); F=fills_for(v['mt'])
                if F:
                    cnt=sum(float(f['count_fp']) for f in F); yp=float(F[0]['yes_price_dollars']); fee=sum(float(f['fee_cost']) for f in F)
                    bal=req('GET','/trade-api/v2/portfolio/balance')[1].get('balance_dollars')
                    rec=dict(tag=t,market=v['mt'],rfq=v['rfq'],quote=x['id'],order_id=F[0]['order_id'],contracts=cnt,yes_price=yp,cost=cnt*yp,fees=fee,stake=cnt*yp+fee,max_payout=cnt,mult=round(1/yp,1),prod_ask=v['pa'],n_legs=len(legs[t]),placed_at=F[0]['created_time'],balance_after=bal)
                    G=guard(); G[t]=rec; json.dump(G,open(GUARD,'w'),indent=1); log(stage='filled',**rec); print('FILLED',rec,flush=True)
                    del rfqs[t]; break
                else: print(t,'accept no fill',r,flush=True)
        time.sleep(5)
    for t,v in rfqs.items(): req('DELETE',f"/trade-api/v2/communications/rfqs/{v['rfq']}")
    if [t for t in BETS if t not in guard()]: time.sleep(15)
print('DONE',json.dumps(guard(),default=str),flush=True)
