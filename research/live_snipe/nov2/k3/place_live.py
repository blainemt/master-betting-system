# LIVE copy: Blaine Nov 2 7:45 PM PT [t678u-t682u] 'can you make one right now with the live lines', 'For 1.5', 'Just try all sports', 'Every prop', 'Try to make me a good amount of money'. Live in-game legs, start-time gate removed by his explicit ask.
# Nov 1 day2 copy: Blaine [t639u] 8:49 AM PT "Ok can you use this to make some more bets for $1.50 each maybe make like 3".
# Nov 1 NFL (placed Oct 31 PM PT): Blaine [t622u] 5:07 PM 'nfl bets $1.50 each the way I like it'; 5:11 PM stake $1.50-$2.25.
# Authorized by Blaine [pt570u] + steering 8:32 AM (700-1000x alt-line, legs >=70% Model, prefer 85%+).
# Gate: qa.choose (>=30s/2 quotes, refuse <80% of posted) AND quote >= MIN_MULT. Guard file + fill/position/order check before any accept.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time,math,os,sys,subprocess
_req0=req
def req(m,path,body=None):
    # day2: network handshake timeouts -> retry idempotent GET/DELETE only; never retry POST/PUT (accept/create)
    for i in range(5):
        try: return _req0(m,path,body) if body is not None else _req0(m,path)
        except Exception as e:
            if m not in ('GET','DELETE') or i==4: raise
            time.sleep(2)
from datetime import datetime,timezone
ROOT='/workspace/master-betting'; D=ROOT+'/research/live_snipe/nov2/k3'
sys.path.insert(0,ROOT); from research.live_snipe import quote_accept as qa; from engine import leg_floor
LOG=ROOT+'/data/live_snipe/combos_2026-11-02_k3.jsonl'; GUARD=D+'/placed.json'
TAG=sys.argv[2]; CH=sys.argv[1]; MIN_MULT=float(sys.argv[3]); LO=sys.argv[4]; MINGAP=sys.argv[5] if len(sys.argv)>5 else '-9'
TARGET_CC=int(os.environ.get('AB_CC','13900')); AB_RATIO=max(0.10,float(os.environ.get('AB_RATIO','0.80'))); MAX_STAKE=(3.05 if TARGET_CC>25000 else 2.60 if TARGET_CC>20000 else 2.00) if TARGET_CC>13900 else 1.50; STOP=time.time()+4*60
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
def rebuild():
    P("leg changed - STOP (no rebuild)"); sg(TAG+"_stop",dict(note="leg bad, no rebuild")); sys.exit(0)
def _old_rebuild():
    global CH
    subprocess.run(['python3','cands.py'],cwd=D,capture_output=True)
    subprocess.run(['python3','-c',"import json;C=json.load(open('cands.json'));json.dump([c for c in C if (c['emin'] or 0)>=25 and c['book_nb'] is not None and 'floor not stack-eligible' not in c['flags']],open('cands_f.json','w'))"],cwd=D)
    out=f'chosen_{TAG}_rb.json'
    r=subprocess.run(['python3','solve.py',LO,'7','25',MINGAP,out],cwd=D,capture_output=True,text=True,env=dict(os.environ,CANDS='cands_f.json')); P(r.stdout.splitlines()[0] if r.stdout else r.stderr[-300:]); CH=D+'/'+out
START_ISO=time.strftime('%Y-%m-%dT%H:%M:%S',time.gmtime(time.time()-60)); att=0
while time.time()<STOP:
    att+=1
    if TAG in guard(): P('ALREADY PLACED'); break
    nf=[x for x in any_new_fill(START_ISO)]
    if nf: P('unexpected new fill since start - stop'); sg(TAG+'_stop',dict(note='new fill seen',fills=nf)); break
    L=json.load(open(CH))['legs']; now=datetime.now(timezone.utc)
    s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(c['ticker'] for c in L)+'&limit=100'); Q={m['ticker']:m for m in j.get('markets',[])}
    bad=[c['ticker'] for c in L if Q.get(c['ticker'],{}).get('status')!='active']
    for c in L:
        m=Q.get(c['ticker'],{}); c['ask_now']=float(m.get('yes_ask_dollars') or 0)
        if c['ask_now']<=0 or c['ask_now']>min(0.97,c['p']+0.02): bad.append(('price',c['player'],c['ask_now'],c['price']))
    pa=math.prod(c['ask_now'] for c in L) if all(c['ask_now']>0 for c in L) else 1
    if bad or 1/pa<MIN_MULT/0.8*0.98:
        P('rebuild needed',bad,'posted',round(1/pa)); rebuild(); continue
    json.dump(dict(prod_ask=pa,legs=L),open(D+f'/legs_{TAG}_attempt{att}.json','w'),indent=1)
    s,j=req('POST','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=c['ticker'],event_ticker=c['event'],side='yes') for c in L],with_market_payload=True))
    if s!=200: P('create fail',s,j); log(stage='create_fail',tag=TAG,resp=j); time.sleep(20); continue
    mt=j['market_ticker']; F,Pp,O=existing(mt)
    if F or Pp or O: P('EXISTING on',mt); sg(TAG,dict(market=mt,note='existing fill/position/order',fills=F,positions=Pp,orders=O)); break
    s,b=req('GET','/trade-api/v2/portfolio/balance'); bal=float(b.get('balance_dollars') or 0)
    if bal<MAX_STAKE: P('balance too low',bal); sg(TAG+'_stop',dict(note='balance',bal=bal)); break
    P(f'attempt {att} {mt} n {len(L)} posted {1/pa:.1f}x floor {max(MIN_MULT,0.8/pa):.1f}x bal {bal}')
    s,r=req('POST','/trade-api/v2/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TARGET_CC,rest_remainder=False))
    if s not in (200,201): P('rfq fail',s,r); time.sleep(20); continue
    rfq=r['id']; t0=time.time(); result='no_quote'; MM={}
    while time.time()-t0<qa.MAX_COLLECT_S+30:
        s,q=req('GET',f"/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rfq}&limit=100")
        qs=[x for x in q.get('quotes') or [] if x['rfq_id']==rfq and x['status']=='open' and not x['creator_id'].startswith('<redacted>')]
        for x in qs:
            if x.get('no_bid_dollars'): MM[x['creator_id'][:8]]=round(1/(1-float(x['no_bid_dollars'])),1)
        if AB_RATIO>=0.80: best,why=qa.choose(qs,pa,time.time()-t0,extra_ok=lambda y,p_:(1/y)>=MIN_MULT)
        else:
            el=time.time()-t0; best=None; why='collecting'
            if el>=float(os.environ.get('AB_MINS','30')) and (len(qs)>=1 if os.environ.get('AB_MINS') else (len(qs)>=2 or el>=75)):
                cand=[x for x in qs if x.get('no_bid_dollars') and 0<1-float(x['no_bid_dollars'])<1]
                if cand:
                    bx=min(cand,key=lambda x:1-float(x['no_bid_dollars'])); yb=1-float(bx['no_bid_dollars'])
                    if pa/yb>=AB_RATIO and 1/yb>=MIN_MULT: best=bx; why=f'override accept {1/yb:.1f}x = {pa/yb:.0%} of posted {1/pa:.1f}x (Blaine 8:49 AM t639u, floor {AB_RATIO:.0%})'
                    elif el>=qa.MAX_COLLECT_S: why=f'best {1/yb:.1f}x = {pa/yb:.0%} below floor'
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
            rec=dict(tag=TAG,market=mt,rfq=rfq,quote=best['id'],order_id=F[0]['order_id'],contracts=cnt,yes_price=yp,cost=cnt*yp,fees=fee,stake=cnt*yp+fee,max_payout=cnt,mult=round(1/yp,1),prod_ask=pa,n_legs=len(L),placed_at=F[0]['created_time'],balance_after=bal2,maker=best.get('creator_id'),legs_file=D+f'/legs_{TAG}_attempt{att}.json')
            sg(TAG,rec); log(stage='filled',**rec); P('FILLED',rec); result='filled'
        else:
            F,Pp,O=existing(mt)
            if F or Pp or O: sg(TAG,dict(market=mt,note='accept sent; position/order seen',positions=Pp,orders=O)); result='existing'
            else: result='maker_cancel'; sg(f'{TAG}_att{att}_nofill',dict(market=mt,rfq=rfq,mult=round(1/y,1)))
        break
    if result not in ('filled','existing'):
        req('DELETE',f"/trade-api/v2/communications/rfqs/{rfq}")
        sg(f'{TAG}_att{att}_{result}',dict(rfq=rfq,posted=round(1/pa,1),makers=MM,at=time.strftime('%H:%M:%S')))
        P(f'attempt {att} {result} makers {MM}'); rebuild(); time.sleep(5); continue
    break
P('END',json.dumps(guard().get(TAG),default=str))
