"""Nov 29 Blaine live-games 500x attempt: accept ONE quote. ALL LEGS UNCALIBRATED / NOT 90/90."""
import json,time,sys,re,subprocess
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); uid='<redacted>'; SELF='<redacted>'
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
R=json.load(open('rfqs.json')); tag=sys.argv[1]; r=R[tag]
def now(): return datetime.now(PT).isoformat(timespec='seconds')
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
def bal():
    for i in range(5):
        s,b=kq.req('GET',P+'/portfolio/balance')
        if 'balance_breakdown' in b: return {x['exchange_index']:float(x['balance']) for x in b['balance_breakdown']}
        time.sleep(2)
subprocess.run(['python3','espn.py'],capture_output=True); E=json.load(open('espn_live.json'))
bad=[]
for l in r['legs']:
    g=E['games'][l['game']]; l['ingame_check']=f"ESPN {E['ts_pt']}: {g['status']} {g['score']}"
    if g['state']!='in': bad.append((l['leg'],'game not live'))
    if not l['leg'].endswith(' ML'):
        ok=norm(l['leg']) in {norm(n) for n in g['players']}; l['ingame_check']+=f"; in box score={ok}; stats={g['players'].get(l['leg'])}"
        if not ok: bad.append((l['leg'],'not in box'))
if bad: print('BAD',bad); sys.exit()
s,q=kq.req('GET',P+f"/communications/quotes?rfq_creator_user_id={uid}&rfq_id={r['rfq']}&limit=100")
qs=sorted([x for x in q.get('quotes') or [] if x.get('rfq_id')==r['rfq'] and x.get('status')=='open' and not str(x.get('creator_id','')).startswith(SELF) and x.get('no_bid_dollars') is not None and 0<1-float(x['no_bid_dollars'])<1],key=lambda x:1-float(x['no_bid_dollars']))
if not qs: print('no open quotes'); sys.exit()
b1=bal(); x=qs[0]; y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp']); fee=0.07*n*y*(1-y); allin=n*y+fee
pct=(1/y)/r['posted_mult']; print('quote y',y,'n',n,'allin',round(allin,4),'mult',round(n/allin,1),'pct',round(pct,3),'bal1',b1[1])
if r['n_legs']<40 or allin<1.0 or pct<0.40 or b1[1]<allin+0.02: print('skip rule'); sys.exit()
st,resp=kq.req('PUT',P+f"/communications/rfqs/{r['rfq']}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',st,resp)
rec=dict(r); rec['ts_pt']=now(); rec['source']='nov29_live40plus_PLACE'; rec['calibration']='ALL LEGS UNCALIBRATED / NOT 90/90; ranking only'
F=[]
for i in range(15):
    time.sleep(4); s,f=kq.req('GET',P+f"/portfolio/fills?ticker={r['mve']}&limit=50")
    F=[z for z in f.get('fills') or [] if z.get('market_ticker')==r['mve']]
    if F: break
if not F: print('NO FILL SEEN'); rec.update(placed=False,accept=(st,resp)); open(LOG,'a').write(json.dumps(rec,default=str)+'\n'); sys.exit()
cnt=sum(float(z['count_fp']) for z in F); yp=float(F[0]['yes_price_dollars']); fe=sum(float(z['fee_cost']) for z in F)
s,o=kq.req('GET',P+f"/portfolio/orders/{F[0]['order_id']}"); b2=bal()
rec.update(placed=True,order_id=F[0]['order_id'],order_status=(o.get('order') or {}).get('status'),contracts=cnt,fill_yes_price=yp,fee=fe,cost=round(cnt*yp,4),stake_allin=round(cnt*yp+fe,4),
    payout_if_win=cnt,quoted_mult=round(1/y,2),filled_allin_mult=round(cnt/(cnt*yp+fe),2),filled_pct_of_posted=round((1/yp)/r['posted_mult'],4),allin_pct_of_posted=round((cnt/(cnt*yp+fe))/r['posted_mult'],4),
    fill_time_utc=F[0]['created_time'],cash_before=b1,cash_after=b2,quote_obj={k:v for k,v in x.items() if k!='creator_id'},espn_recheck_pt=E['ts_pt'])
print('FILLED',{k:rec[k] for k in('order_id','order_status','contracts','fill_yes_price','fee','stake_allin','filled_allin_mult','filled_pct_of_posted','cash_after')},flush=True)
open(LOG,'a').write(json.dumps(rec,default=str)+'\n'); json.dump(rec,open(f'placed_{tag}.json','w'),indent=1,default=str)
