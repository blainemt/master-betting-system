# Oct 30 ~6:00 PM PT: place ONE $1.50 (incl fees) Kalshi MVE combo >=250x, live legs allowed (one-time exception).
# Authorized by Blaine [pt530u] "Can you make a $1.5 kalshi bet to win over 250x and you can include games going on now";
# steering: 500x nice-to-have, maximize hit chance ("Just be safe make me win"). Guard file + fill/position/order check before any accept.
# Gate: quote >= 80% of posted-price multiplier AND >= 250x. Rebuild legs (live.py + solve2.py) after a refused/no-fill round.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time,math,os,sys,subprocess
ROOT='/workspace/master-betting'; D=ROOT+'/research/live_snipe/oct30/k250'
sys.path.insert(0,ROOT); from research.live_snipe import quote_accept as qa
LOG=ROOT+'/data/live_snipe/combos_2026-10-30.jsonl'; GUARD=D+'/placed.json'; TAG='K250_live'
TARGET_CC=13900; MAX_STAKE=1.50; MIN_MULT=250.0
STOP=time.time()+30*60
uid='<redacted>'
def P(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def log(**k): open(LOG,'a').write(json.dumps(dict(ts=time.time(),**k),default=str)+'\n')
def guard(): return json.load(open(GUARD)) if os.path.exists(GUARD) else {}
def sg(k,v): G=guard(); G[k]=v; json.dump(G,open(GUARD,'w'),indent=1,default=str)
def existing(mt):
    s,f=req('GET',f'/trade-api/v2/portfolio/fills?ticker={mt}&limit=50'); F=[x for x in f.get('fills',[]) if x['market_ticker']==mt]
    s,p=req('GET',f'/trade-api/v2/portfolio/positions?ticker={mt}&limit=50'); Pp=[x for x in p.get('market_positions',[]) if x.get('ticker')==mt and float(x.get('position_fp',x.get('position',0)) or 0)!=0]
    s,o=req('GET',f'/trade-api/v2/portfolio/orders?ticker={mt}&limit=50'); O=[x for x in o.get('orders',[]) if x.get('ticker')==mt and x.get('status') in ('resting','executed')]
    return F,Pp,O
def any_new_fill(since):
    s,f=req('GET','/trade-api/v2/portfolio/fills?limit=5'); return [x for x in f.get('fills',[]) if x['created_time']>=since]
START_ISO=time.strftime('%Y-%m-%dT%H:%M:%S',time.gmtime(time.time()-60))
CH=sys.argv[1]; att=0
while time.time()<STOP:
    att+=1
    if TAG in guard(): P('ALREADY PLACED'); break
    if any_new_fill(START_ISO): P('unexpected new fill since start - stop'); sg(TAG+'_stop',dict(note='new fill seen',fills=any_new_fill(START_ISO))); break
    L=json.load(open(CH))['legs']
    s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(c['ticker'] for c in L)+'&limit=100'); Q={m['ticker']:m for m in j.get('markets',[])}
    bad=[c['ticker'] for c in L if Q.get(c['ticker'],{}).get('status')!='active']
    for c in L:
        m=Q.get(c['ticker'],{}); c['ask_now']=float((m.get('yes_ask_dollars') if c['side']=='yes' else m.get('no_ask_dollars')) or 0)
        if c['ask_now']>c['p'] or c['ask_now']<=0 or c['ask_now']>=0.97: bad.append(('price',c['player'],c['ask_now'],round(c['p'],3)))
    pa=math.prod(c['ask_now'] for c in L)
    if bad or 1/pa<MIN_MULT/0.8*0.98:
        P('rebuild needed',bad,'posted',round(1/pa)); subprocess.run(['python3','cands.py'],cwd=D,capture_output=True); (None if os.environ.get('PREONLY') else subprocess.run(['python3','live.py'],cwd=D,capture_output=True))
        r=subprocess.run(['python3','solve2.py','340',os.environ.get('CAP','4'),'15'],cwd=D,capture_output=True,text=True); P(r.stdout.splitlines()[0] if r.stdout else r.stderr[-300:]); CH=D+'/chosen2_340_'+os.environ.get('CAP','4')+'_15.json'; continue
    json.dump(dict(prod_ask=pa,legs=L),open(D+f'/legs_attempt{att}.json','w'),indent=1)
    s,j=req('POST','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=c['ticker'],event_ticker=c['event'],side=c['side']) for c in L],with_market_payload=True))
    if s!=200: P('create fail',s,j); log(stage='create_fail',tag=TAG,resp=j); time.sleep(20); continue
    mt=j['market_ticker']; F,Pp,O=existing(mt)
    if F or Pp or O: P('EXISTING on',mt); sg(TAG,dict(market=mt,note='existing fill/position/order',fills=F,positions=Pp,orders=O)); break
    s,b=req('GET','/trade-api/v2/portfolio/balance'); bal=float(b.get('balance_dollars') or 0)
    if bal<MAX_STAKE: P('balance too low',bal); sg(TAG+'_stop',dict(note='balance',bal=bal)); break
    P(f'attempt {att} {mt} n {len(L)} posted {1/pa:.1f}x floor {max(MIN_MULT,0.8/pa):.1f}x bal {bal}')
    s,r=req('POST','/trade-api/v2/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TARGET_CC,rest_remainder=False))
    if s not in (200,201): P('rfq fail',s,r); time.sleep(20); continue
    rfq=r['id']; t0=time.time(); result='no_quote'; MM={}
    okm=lambda y: (1/y)>=MIN_MULT
    while time.time()-t0<qa.MAX_COLLECT_S+30:
        s,q=req('GET',f"/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rfq}&limit=100")
        qs=[x for x in q.get('quotes') or [] if x['rfq_id']==rfq and x['status']=='open']
        for x in qs:
            if x.get('no_bid_dollars'): MM[x['creator_id'][:8]]=round(1/(1-float(x['no_bid_dollars'])),1)
        best,why=qa.choose(qs,pa,time.time()-t0,extra_ok=lambda y,p_:okm(y))
        if best is None: time.sleep(4); continue
        y=1-float(best['no_bid_dollars'])
        F,Pp,O=existing(mt)
        if TAG in guard() or F or Pp or O: result='existing'; break
        r2=req('PUT',f"/trade-api/v2/communications/rfqs/{rfq}/quotes/{best['id']}/accept",{"accepted_side":"no"})
        log(stage='accept_sent',tag=TAG,rfq=rfq,quote=best['id'],market=mt,yes=y,resp=r2,attempt=att); P('accept',round(1/y,1),'x',why,r2)
        time.sleep(6); F=existing(mt)[0]
        if not F: time.sleep(10); F=existing(mt)[0]
        if F:
            cnt=sum(float(f['count_fp']) for f in F); yp=float(F[0]['yes_price_dollars']); fee=sum(float(f['fee_cost']) for f in F)
            bal2=req('GET','/trade-api/v2/portfolio/balance')[1].get('balance_dollars')
            rec=dict(tag=TAG,market=mt,rfq=rfq,quote=best['id'],order_id=F[0]['order_id'],contracts=cnt,yes_price=yp,cost=cnt*yp,fees=fee,stake=cnt*yp+fee,max_payout=cnt,mult=round(1/yp,1),prod_ask=pa,n_legs=len(L),placed_at=F[0]['created_time'],balance_after=bal2,maker=best.get('creator_id'),legs_file=D+f'/legs_attempt{att}.json')
            sg(TAG,rec); log(stage='filled',**rec); P('FILLED',rec); result='filled'
        else:
            F,Pp,O=existing(mt)
            if F or Pp or O: sg(TAG,dict(market=mt,note='accept sent; position/order seen',positions=Pp,orders=O)); result='existing'
            else: result='maker_cancel'; sg(f'{TAG}_att{att}_nofill',dict(market=mt,rfq=rfq,mult=round(1/y,1)))
        break
    if result not in ('filled','existing'):
        req('DELETE',f"/trade-api/v2/communications/rfqs/{rfq}")
        sg(f'{TAG}_att{att}_{result}',dict(rfq=rfq,posted=round(1/pa,1),makers=MM,at=time.strftime('%H:%M:%S')))
        P(f'attempt {att} {result} makers {MM}')
        subprocess.run(['python3','cands.py'],cwd=D,capture_output=True); (None if os.environ.get('PREONLY') else subprocess.run(['python3','live.py'],cwd=D,capture_output=True))
        r=subprocess.run(['python3','solve2.py','340',os.environ.get('CAP','4'),'15'],cwd=D,capture_output=True,text=True); P(r.stdout.splitlines()[0] if r.stdout else r.stderr[-300:]); CH=D+'/chosen2_340_'+os.environ.get('CAP','4')+'_15.json'
        time.sleep(10); continue
    break
P('END',json.dumps(guard().get(TAG),default=str))
