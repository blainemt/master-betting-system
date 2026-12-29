"""Nov 30 tonight: accept best quote on OUR OWN rfq for one tag. UNCALIBRATED / NOT 90/90.
Rules: quote <90s old; >=40% of posted (strict); all-in stays >=$1.00 if price improves 5 ticks; model EV floor (argv[2]); pregame; ESPN injury recheck."""
import json,time,sys,re,math,urllib.request
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); uid='<redacted>'; SELF='<redacted>'
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
R=json.load(open('rfqs.json')); tag=sys.argv[1]; EVMIN=float(sys.argv[2]); r=R[tag]
def now(): return datetime.now(PT).isoformat(timespec='seconds')
def bal():
    for i in range(5):
        s,b=kq.req('GET',P+'/portfolio/balance')
        if 'balance_breakdown' in b: return {x['exchange_index']:float(x['balance']) for x in b['balance_breakdown']}
        time.sleep(2)
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
E=J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries'); te=now()
EI={norm(x['athlete']['displayName']):x.get('status') for t in E.get('injuries',[]) for x in t.get('injuries',[])}
SB=J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261130')
ST={}
for e in SB['events']:
    c=e['competitions'][0]; t={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}
    FX={'WSH':'WAS'}; ST[FX.get(t['away'],t['away'])+t['home']]=e['status']['type']['state']
rec={k:v for k,v in r.items() if k!='quotes'}; rec.update(ts_pt=now(),source='nov30_tonight_blaine_added10_PLACE',calibration='ALL LEGS UNCALIBRATED / NOT 90/90')
bad=[]
for g in r['games']:
    if ST.get(g)!='pre': bad.append((g,'not pregame',ST.get(g)))
for l in r['legs']:
    st=EI.get(norm(l['leg']),'not listed'); l['injury_at_entry']=l['injury']+f'; ESPN recheck {te}: {st}'
    if st not in('not listed','Active'): bad.append((l['leg'],st))
if bad: print(tag,'BAD',bad); sys.exit(1)
def quotes(rid):
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rid}&limit=100')
    return [x for x in q.get('quotes') or [] if x.get('rfq_id')==rid and x.get('status')=='open' and not str(x.get('creator_id','')).startswith(SELF) and x.get('no_bid_dollars') is not None and 0<1-float(x['no_bid_dollars'])<1]
b1=bal(); print(tag,'bal',b1)
qs=sorted(quotes(r['rfq']),key=lambda x:1-float(x['no_bid_dollars']))
if not qs: print(tag,'no open quotes'); sys.exit(1)
x=qs[0]; age=(datetime.now(timezone.utc)-datetime.fromisoformat(x['created_ts'].replace('Z','+00:00'))).total_seconds()
y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp']); fee=0.07*n*y*(1-y); allin=n*y+fee
tick=0.0001 if y<0.1 else 0.001; y5=max(y-5*tick,tick); allin5=n*y5+0.07*n*y5*(1-y5)
pct=(1/y)/r['posted_mult']; ev=r['model_joint']*n/allin
print(tag,'age',round(age),'y',y,'n',n,'allin',round(allin,4),'allin5',round(allin5,4),'mult',round(n/allin,2),'pct',round(pct,4),'modelEV',round(ev,3))
rec.update(chosen_quote={k:v for k,v in x.items() if k!='creator_id'},quote_age_s=round(age),pct_of_posted_quote=round(pct,4),model_EV_quote=round(ev,3),est_allin=round(allin,4),est_allin_5ticks_better=round(allin5,4))
why=[]
if age>=90: why.append('stale quote')
if not pct>=0.40: why.append('pct<40%')
if allin5<1.0: why.append('allin could drop <$1')
if ev<EVMIN: why.append(f'model EV {ev:.3f} < {EVMIN}')
if b1[1]<allin+0.05: why.append('shard1 cash short')
if why:
    print(tag,'SKIP',why); rec.update(placed=False,skip=why); open(LOG,'a').write(json.dumps(dict(rec,event='skip'),default=str)+'\n'); sys.exit(1)
st,resp=kq.req('PUT',P+f"/communications/rfqs/{r['rfq']}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',st,resp)
F=[]
for i in range(15):
    time.sleep(4); s,f=kq.req('GET',P+f"/portfolio/fills?ticker={r['mve']}&limit=50")
    F=[z for z in f.get('fills') or [] if z.get('market_ticker')==r['mve']]
    if F: break
if not F: print(tag,'NO FILL SEEN'); rec.update(placed=False,accept=(st,resp)); open(LOG,'a').write(json.dumps(dict(rec,event='accept_nofill'),default=str)+'\n'); sys.exit(1)
oid=F[0]['order_id']; s,f2=kq.req('GET',P+f"/portfolio/fills?order_id={oid}&limit=50"); F2=[z for z in f2.get('fills') or [] if z.get('order_id')==oid] or F
cnt=sum(float(z['count_fp']) for z in F2); cost=sum(float(z['count_fp'])*float(z['yes_price_dollars']) for z in F2); fe=sum(float(z['fee_cost']) for z in F2)
s,o=kq.req('GET',P+f"/portfolio/orders/{oid}"); b2=bal()
yp=cost/cnt
rec.update(placed=True,event='accept_fill',order_id=oid,fills=F2,order=o.get('order'),contracts=cnt,fill_yes_price=round(yp,6),fee=fe,cost=round(cost,4),stake_allin=round(cost+fe,4),payout_if_win=cnt,
    filled_allin_mult=round(cnt/(cost+fe),2),filled_pct_of_posted=round((1/yp)/r['posted_mult'],4),allin_pct_of_posted=round((cnt/(cost+fe))/r['posted_mult'],4),
    model_EV_filled=round(r['model_joint']*cnt/(cost+fe),3),fill_time_utc=F2[0]['created_time'],cash_before=b1,cash_after=b2,espn_inj_recheck_pt=te)
print('FILLED',tag,{k:rec[k] for k in('order_id','contracts','fill_yes_price','fee','stake_allin','filled_allin_mult','filled_pct_of_posted','allin_pct_of_posted','model_EV_filled','cash_after')},flush=True)
open(LOG,'a').write(json.dumps(rec,default=str)+'\n'); json.dump(rec,open(f'placed_{tag}.json','w'),indent=1,default=str)
