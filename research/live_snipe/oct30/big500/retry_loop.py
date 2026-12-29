# Oct 30 retry loop for Blaine's approved $2.35 ~455x 14-leg combo (C_500x). Authorized [pt425u] + keep-trying [pt431u].
# Same terms: ~$2.35 incl fees, floor 400x AND >=80% of posted (quote gate). Fill/position/order check before every attempt.
# Stops at 16:25 PT, any leg <5 min to start, or injury gate failure (no swaps).
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time,math,os,sys,subprocess
from datetime import datetime,timezone,timedelta
ROOT='/workspace/master-betting'; D=ROOT+'/research/live_snipe/oct30/big500'
sys.path.insert(0,ROOT); from research.live_snipe import quote_accept as qa
from engine import injury_gate as ig
LOG=ROOT+'/data/live_snipe/combos_2026-10-30.jsonl'; GUARD=D+'/placed.json'; TAG='C_500x'
TARGET_CC=22000; FLOOR_MULT=400
# 2:25 PM PT update [pt431u via parent]: stake up to $3.00 incl fees; accept if payout >= ~$1000 (>=$980) and quote >=80% posted. Prefer lowest stake.
MAX_CC=28000; MIN_PAYOUT=980.0; exp_mult=400.0
import collections
DEADLINE=datetime(2026,10,30,23,25,tzinfo=timezone.utc)  # 4:25 PM PT
uid='<redacted>'
def P(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def log(**k): open(LOG,'a').write(json.dumps(dict(ts=time.time(),**k),default=str)+'\n')
def guard(): return json.load(open(GUARD)) if os.path.exists(GUARD) else {}
def R(m,p,b=None):
    for i in range(6):
        s,j=req(m,p,b)
        if s!=429: return s,j
        w=min(30*(2**i),300); P('429 backoff',w); time.sleep(w)
    return s,j
def existing(mt):
    s,f=R('GET',f'/trade-api/v2/portfolio/fills?ticker={mt}&limit=50'); F=[x for x in f.get('fills',[]) if x['market_ticker']==mt]
    s,p=R('GET',f'/trade-api/v2/portfolio/positions?ticker={mt}&limit=50'); Pp=[x for x in p.get('market_positions',[]) if x.get('ticker')==mt and float(x.get('position_fp',x.get('position',0)) or 0)!=0]
    s,o=R('GET',f'/trade-api/v2/portfolio/orders?ticker={mt}&limit=50'); O=[x for x in o.get('orders',[]) if x.get('ticker')==mt and x.get('status') in ('resting','executed')]
    return F,Pp,O
Dr=json.load(open(ROOT+'/research/live_snipe/oct30/combo_500x_draft.json'))['chosen']
PV={r['ticker']:r for r in json.load(open(ROOT+'/research/loop_runs/preview_2026-10-30/preview_refresh_1145.json'))['all_list_a_rows']}
def precheck():
    now=datetime.now(timezone.utc); E=ig.load(now)
    tk=[l['ticker'] for l in Dr['legs']]
    s,j=R('GET','/trade-api/v2/markets?tickers='+','.join(tk)+'&limit=100'); Q={m['ticker']:m for m in j['markets']}
    out=[];bad=[]
    for l in Dr['legs']:
        r=PV[l['ticker']]; f=E.fields(r); m=Q[l['ticker']]
        ask=float(m['yes_ask_dollars'] if l['side']=='yes' else m['no_ask_dollars'])
        pre=datetime.fromisoformat(r['start_utc'])>now+timedelta(minutes=5)
        inj=f.get('injury_soft_ok') and not f.get('injury_blocked')
        if not pre or m['status']!='active': bad.append(('not_pregame',l['player'],m['status']))
        if not inj: bad.append(('injury',l['player'],f.get('injury_status')))
        out.append(dict(l,ask_now=ask))
    return out,bad
att=0
while datetime.now(timezone.utc)<DEADLINE:
    att+=1
    if TAG in guard(): P('ALREADY PLACED',guard()[TAG]); break
    L,bad=precheck()
    if bad: P('STOP precheck',bad); log(stage='retry_stop',tag=TAG,bad=bad); G=guard(); G[f'retry_stop_{time.strftime("%H%M")}']=dict(bad=bad); json.dump(G,open(GUARD,'w'),indent=1); break
    json.dump(L,open(D+'/legs_live.json','w'),indent=1)
    pa=math.prod(r['ask_now'] for r in L)
    s,j=R('POST','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=r['ticker'],event_ticker=r['event'],side=r['side']) for r in L],with_market_payload=True))
    if s!=200: P('create fail',s,j); time.sleep(120); continue
    mt=j['market_ticker']
    F,Pp,O=existing(mt)
    if F or Pp or O: P('EXISTING fill/pos/order — stop',len(F),len(Pp),len(O)); G=guard(); G[TAG]=dict(market=mt,note='existing fill/position/order found by retry loop',fills=F,positions=Pp,orders=O); json.dump(G,open(GUARD,'w'),indent=1,default=str); break
    s,b=R('GET','/trade-api/v2/portfolio/balance'); bal=float(b.get('balance_dollars',b.get('balance',0)/100 if isinstance(b.get('balance'),int) else 0) or 0)
    if bal<2.4: P('balance too low',bal); break
    P(f'attempt {att} market {mt} posted {1/pa:.1f}x bal {bal}')
    TARGET_CC=int(min(MAX_CC,max(22000,round(1000/exp_mult*10000/100)*100))); P('target cost',TARGET_CC/10000,'exp_mult',round(exp_mult,1))
    s,r=R('POST','/trade-api/v2/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TARGET_CC,rest_remainder=False))
    if s not in (200,201): P('rfq fail',s,r); time.sleep(120); continue
    rfq=r['id']; t0=time.time(); result='no_quote'; bestseen=None; COST=TARGET_CC/10000; MM={}
    okm=lambda m_: m_*COST>=MIN_PAYOUT
    while time.time()-t0<qa.MAX_COLLECT_S+30 and datetime.now(timezone.utc)<DEADLINE:
        s,q=R('GET',f"/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rfq}&limit=100")
        qs=[x for x in q.get('quotes') or [] if x['rfq_id']==rfq and x['status']=='open']
        for x in qs:
            if x.get('no_bid_dollars'): MM[x['creator_id'][:8]]=round(1/(1-float(x['no_bid_dollars'])),1)
        if qs: bm=max(1/(1-float(x['no_bid_dollars'])) for x in qs if x.get('no_bid_dollars')); bestseen=max(bestseen or 0,bm)
        best,why=qa.choose(qs,pa,time.time()-t0,extra_ok=lambda y,p_:okm(1/y))
        if best is None: time.sleep(5); continue
        y=1-float(best['no_bid_dollars'])
        if not okm(1/y) or (1/y)<0.8/pa: time.sleep(5); continue
        F,Pp,O=existing(mt)
        if TAG in guard() or F or Pp: result='existing'; break
        r2=R('PUT',f"/trade-api/v2/communications/rfqs/{rfq}/quotes/{best['id']}/accept",{"accepted_side":"no"})
        log(stage='accept_sent',tag=TAG,rfq=rfq,quote=best['id'],market=mt,yes=y,resp=r2,attempt=f'retry{att}'); P('accept',round(1/y,1),'x',r2)
        time.sleep(6); F=existing(mt)[0]
        if not F: time.sleep(10); F=existing(mt)[0]
        if F:
            cnt=sum(float(f['count_fp']) for f in F); yp=float(F[0]['yes_price_dollars']); fee=sum(float(f['fee_cost']) for f in F)
            bal2=R('GET','/trade-api/v2/portfolio/balance')[1].get('balance_dollars')
            rec=dict(tag=TAG,market=mt,rfq=rfq,quote=best['id'],order_id=F[0]['order_id'],contracts=cnt,yes_price=yp,cost=cnt*yp,fees=fee,stake=cnt*yp+fee,max_payout=cnt,mult=round(1/yp,1),prod_ask=pa,n_legs=len(L),placed_at=F[0]['created_time'],balance_after=bal2,maker=best.get('creator_id'))
            G=guard(); G[TAG]=rec; json.dump(G,open(GUARD,'w'),indent=1); log(stage='filled',**rec); P('FILLED',rec); result='filled'
        else:
            # verify no position/order before treating as maker cancel
            F,Pp,O=existing(mt)
            if F or Pp or O: G=guard(); G[TAG]=dict(market=mt,note='accept sent; position/order seen',positions=Pp,orders=O); json.dump(G,open(GUARD,'w'),indent=1,default=str); result='existing'
            else: result='maker_cancel'; G=guard(); G[f'C_500x_retry{att}_nofill']=dict(market=mt,rfq=rfq,quote=best['id'],maker=best.get('creator_id'),mult=round(1/y,1),outcome='maker cancelled after accept; 0 fills/orders/positions verified',at=time.strftime('%H:%M:%S')); json.dump(G,open(GUARD,'w'),indent=1)
        break
    if result not in ('filled','existing'):
        R('DELETE',f"/trade-api/v2/communications/rfqs/{rfq}")
        if result=='no_quote':
            G=guard(); G[f'C_500x_retry{att}_refused']=dict(rfq=rfq,best_mult_seen=round(bestseen or 0,1),posted=round(1/pa,1),outcome=f'no quote meeting payout>=$980 at cost {COST} and >=80% posted; RFQ closed',makers=MM,at=time.strftime('%H:%M:%S')); json.dump(G,open(GUARD,'w'),indent=1)
        P(f'attempt {att} {result} best_seen {round(bestseen or 0,1)}x makers {MM}')
    if result in ('filled','existing'): break
    oth=[v for k,v in MM.items() if not k.startswith('<redacted>')]
    exp_mult=max(oth) if oth else 400.0
    time.sleep(120 if result=='no_quote' else 60)
P('LOOP END',json.dumps(guard().get(TAG),default=str))
