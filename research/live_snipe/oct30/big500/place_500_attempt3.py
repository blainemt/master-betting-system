# Oct 30 ~2:13 PM PT: place 14-leg ~500x combo ONCE, ~$2.35 incl fees. Authorized by Blaine [pt425u] ("Yes" to place for $2.35 to win ~$1,000).
# Quote gate (>=30s, >=2 quotes, best only, >=80% of posted) + hard floor 400x. Guard file + fill check before any accept.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time,math,os,sys
ROOT='/workspace/master-betting'; D=ROOT+'/research/live_snipe/oct30/big500'
sys.path.insert(0,ROOT); from research.live_snipe import quote_accept as qa
LOG=ROOT+'/data/live_snipe/combos_2026-10-30.jsonl'; GUARD=D+'/placed.json'; TAG='C_500x'
TARGET_CC=22000   # $2.20 + ~7% fee ~= $2.35
FLOOR_MULT=400
def log(**k): open(LOG,'a').write(json.dumps(dict(ts=time.time(),**k),default=str)+'\n')
def guard(): return json.load(open(GUARD)) if os.path.exists(GUARD) else {}
def fills_for(mt):
    s,f=req('GET',f'/trade-api/v2/portfolio/fills?ticker={mt}&limit=50'); return [x for x in f.get('fills',[]) if x['market_ticker']==mt]
if TAG in guard(): print('ALREADY PLACED',guard()[TAG]); sys.exit()
L=json.load(open(D+'/legs_live.json')); pa=math.prod(r['ask_now'] for r in L)
uid='<redacted>'
s,j=req('POST','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=r['ticker'],event_ticker=r['event'],side=r['side']) for r in L],with_market_payload=True))
if s!=200: print('create fail',s,j); log(stage='create_fail',tag=TAG,resp=j); sys.exit()
mt=j['market_ticker']; print('market',mt,'posted',round(1/pa,1),flush=True)
if fills_for(mt): G=guard(); G[TAG]=dict(market=mt,note='fill already exists'); json.dump(G,open(GUARD,'w')); print('FILL EXISTS'); sys.exit()
s,r=req('POST','/trade-api/v2/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TARGET_CC,rest_remainder=False))
if s not in (200,201): print('rfq fail',s,r); sys.exit()
rfq=r['id']; print(time.strftime('%H:%M:%S'),'rfq',rfq,flush=True)
t0=time.time(); done=False
extra=lambda y,pa_: (1/y)>=FLOOR_MULT
while not done and time.time()-t0<qa.MAX_COLLECT_S+15:
    s,q=req('GET',f"/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rfq}&limit=100")
    qs=[x for x in q.get('quotes') or [] if x['rfq_id']==rfq and x['status']=='open' and not x['creator_id'].startswith('<redacted>')]  # attempt3: exclude maker that last-look-cancelled twice
    best,why=qa.choose(qs,pa,time.time()-t0,extra_ok=extra)
    if best is None: print(time.strftime('%H:%M:%S'),why,flush=True); log(stage='quote_gate',tag=TAG,rfq=rfq,n=len(qs),why=why); time.sleep(5); continue
    y=1-float(best['no_bid_dollars']); print(time.strftime('%H:%M:%S'),'best yes',y,'mult',round(1/y,1),flush=True)
    log(stage='quote',tag=TAG,rfq=rfq,quote=best['id'],yes=y,mult=round(1/y,1))
    if (1/y)<FLOOR_MULT or (1/y)<0.8/pa: print('REFUSED'); break
    if TAG in guard() or fills_for(mt): print('fill exists, stop'); break
    r=req('PUT',f"/trade-api/v2/communications/rfqs/{rfq}/quotes/{best['id']}/accept",{"accepted_side":"no"})
    log(stage='accept_sent',tag=TAG,rfq=rfq,quote=best['id'],market=mt,yes=y,resp=r); print('accept',r,flush=True)
    time.sleep(6); F=fills_for(mt)
    if not F: time.sleep(10); F=fills_for(mt)
    if F:
        cnt=sum(float(f['count_fp']) for f in F); yp=float(F[0]['yes_price_dollars']); fee=sum(float(f['fee_cost']) for f in F)
        bal=req('GET','/trade-api/v2/portfolio/balance')[1].get('balance_dollars')
        rec=dict(tag=TAG,market=mt,rfq=rfq,quote=best['id'],order_id=F[0]['order_id'],contracts=cnt,yes_price=yp,cost=cnt*yp,fees=fee,stake=cnt*yp+fee,max_payout=cnt,mult=round(1/yp,1),prod_ask=pa,n_legs=len(L),placed_at=F[0]['created_time'],balance_after=bal)
        G=guard(); G[TAG]=rec; json.dump(G,open(GUARD,'w'),indent=1); log(stage='filled',**rec); print('FILLED',rec,flush=True)
    else: print('accept sent but no fill seen; NOT retrying',flush=True); G=guard(); G[TAG]=dict(market=mt,note='accept sent, fill unconfirmed - check before any retry'); json.dump(G,open(GUARD,'w'))
    done=True
if not done or TAG not in guard(): req('DELETE',f"/trade-api/v2/communications/rfqs/{rfq}")
print('DONE',json.dumps(guard(),default=str))
