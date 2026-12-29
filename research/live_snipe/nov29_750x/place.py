"""Nov 29 noon PT ONE-TIME Blaine 750x attempt (five $1 parlays). ALL LEGS UNCALIBRATED / NOT 90/90."""
import json,time,sys,re,urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); uid='<redacted>'; SELF='<redacted>'
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
R={}
for f in ('rfqs_round2.json','rfqs_round3.json','rfqs_round4.json'): R.update(json.load(open(f)))
def now(): return datetime.now(PT).isoformat(timespec='seconds')
def bal():
    for i in range(5):
        s,b=kq.req('GET',P+'/portfolio/balance')
        if 'balance_breakdown' in b: return {x['exchange_index']:float(x['balance']) for x in b['balance_breakdown']}
        time.sleep(2)
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' ii','')).strip()
E=json.load(urllib.request.urlopen(urllib.request.Request('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries',headers={'User-Agent':'Mozilla/5.0'}),timeout=30)); te=now()
EI={norm(x['athlete']['displayName']):x.get('status') for t in E.get('injuries',[]) for x in t.get('injuries',[])}
def quotes(rid):
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rid}&limit=100')
    return [x for x in q.get('quotes') or [] if x.get('rfq_id')==rid and x.get('status')=='open' and not str(x.get('creator_id','')).startswith(SELF) and x.get('no_bid_dollars') is not None and 0<1-float(x['no_bid_dollars'])<1]
for tag in sys.argv[1:]:
    r=R[tag]; rec=dict(r); rec.pop('quotes',None); rec['ts_pt']=now(); rec['source']='nov29_noon_blaine_750x_five_parlays_PLACE'
    rec['calibration']='ALL LEGS UNCALIBRATED / NOT 90/90; one-time Blaine 750x attempt (five $1 parlays); not safe'
    bad=[]
    for l in r['legs']:
        if l['market'] in('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT'):
            st=EI.get(norm(l['leg']),'not listed'); l['injury']+=f'; ESPN recheck {te}: {st}'
            if st not in('not listed','Active'): bad.append((l['leg'],st))
        else: l['injury']+=f'; ESPN team recheck {te}'
    if bad: print(tag,'BAD injury now',bad); continue
    b1=bal(); print(tag,'bal',b1[1])
    qs=sorted(quotes(r['rfq']),key=lambda x:1-float(x['no_bid_dollars']))
    if not qs: print(tag,'no open quotes'); continue
    x=qs[0]; y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp']); fee=0.07*n*y*(1-y); allin=n*y+fee
    print(tag,'quote y',y,'n',n,'est allin $',round(allin,4),'mult',round(n/allin,1),'pct',round((1/y)/r['posted_mult'],3))
    if allin<1.0 or b1[1]<allin+0.05: print(tag,'skip: allin<1 or cash'); continue
    st,resp=kq.req('PUT',P+f"/communications/rfqs/{r['rfq']}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',st,resp)
    F=[]
    for i in range(15):
        time.sleep(4); s,f=kq.req('GET',P+f"/portfolio/fills?ticker={r['mve']}&limit=50")
        F=[z for z in f.get('fills') or [] if z.get('market_ticker')==r['mve']]
        if F: break
    if not F: print(tag,'NO FILL SEEN'); rec.update(placed=False,accept=(st,resp)); open(LOG,'a').write(json.dumps(rec,default=str)+'\n'); continue
    cnt=sum(float(z['count_fp']) for z in F); yp=float(F[0]['yes_price_dollars']); fe=sum(float(z['fee_cost']) for z in F)
    s,o=kq.req('GET',P+f"/portfolio/orders/{F[0]['order_id']}"); b2=bal()
    rec.update(placed=True,chosen=True,order_id=F[0]['order_id'],order_status=(o.get('order') or {}).get('status'),contracts=cnt,fill_yes_price=yp,fee=fe,cost=round(cnt*yp,4),stake_allin=round(cnt*yp+fe,4),
        payout_if_win=cnt,quoted_mult=round(1/y,2),filled_allin_mult=round(cnt/(cnt*yp+fe),2),filled_pct_of_posted=round((1/yp)/r['posted_mult'],4),payout_implied_p=round((cnt*yp+fe)/cnt,6),
        fill_time_utc=F[0]['created_time'],cash_before=b1[1],cash_after=b2[1],quote_obj={k:v for k,v in x.items() if k!='creator_id'},espn_recheck_pt=te)
    print('FILLED',tag,{k:rec[k] for k in('order_id','order_status','contracts','fill_yes_price','fee','stake_allin','filled_allin_mult','filled_pct_of_posted','cash_after')},flush=True)
    open(LOG,'a').write(json.dumps(rec,default=str)+'\n'); json.dump(rec,open(f'placed_{tag}.json','w'),indent=1,default=str)
