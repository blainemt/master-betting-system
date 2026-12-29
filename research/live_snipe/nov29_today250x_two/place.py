"""Nov 29 5:44 PM PT Blaine two $1 tickets 250x+. Accept one tag. UNCALIBRATED / NOT 90/90."""
import json,time,sys,re,math,urllib.request,subprocess
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); uid='<redacted>'; SELF='<redacted>'
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
R=json.load(open('rfqs.json'))
def now(): return datetime.now(PT).isoformat(timespec='seconds')
def bal():
    for i in range(5):
        s,b=kq.req('GET',P+'/portfolio/balance')
        if 'balance_breakdown' in b: return {x['exchange_index']:float(x['balance']) for x in b['balance_breakdown']}
        time.sleep(2)
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
E=json.load(urllib.request.urlopen(urllib.request.Request('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries',headers={'User-Agent':'Mozilla/5.0'}),timeout=30)); te=now()
EI={norm(x['athlete']['displayName']):x.get('status') for t in E.get('injuries',[]) for x in t.get('injuries',[])}
subprocess.run(['python3','espn.py'],capture_output=True); ES=json.load(open('espn_live.json'))
def quotes(rid):
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rid}&limit=100')
    return [x for x in q.get('quotes') or [] if x.get('rfq_id')==rid and x.get('status')=='open' and not str(x.get('creator_id','')).startswith(SELF) and x.get('no_bid_dollars') is not None and 0<1-float(x['no_bid_dollars'])<1]
tag=sys.argv[1]; r=R[tag]; rec=dict(r); rec.pop('quotes',None); rec['ts_pt']=now(); rec['source']='nov29_today250x_two_blaine_5_44PM_PLACE'
rec['calibration']='ALL LEGS UNCALIBRATED / NOT 90/90'
bad=[]; esp={}
for g in r['games']:
    x=ES['games'].get(g); esp[g]=dict(status=x['status'],state=x['state'],score=x['score'])
    if x['state']=='post' or (x['state']=='in' and (x['period'] or 0)>2): bad.append((g,'game too far along',x['status']))
for l in r['legs']:
    st=EI.get(norm(l['leg']),'not listed'); l['injury']+=f'; ESPN recheck {te}: {st}'
    if st not in('not listed','Active'): bad.append((l['leg'],st))
    x=ES['games'][l['game']]
    if x['state']=='in':
        BX={norm(n):v for n,v in x['players'].items()}; d=BX.get(norm(l['leg']))
        cur=None
        if d is not None:
            if l['market'].startswith('KXNBA'):
                col={'KXNBAPTS':'PTS','KXNBAREB':'REB','KXNBAAST':'AST','KXNBA3PT':'3PT'}[l['market']]
                try: cur=float(str(d.get(col,'0')).split('-')[0] or 0)
                except: cur=0
                if d.get('didNotPlay'): bad.append((l['leg'],'DNP'))
            else:
                cat={'KXNFLRECYDS':('receiving','YDS'),'KXNFLREC':('receiving','REC'),'KXNFLRSHYDS':('rushing','YDS')}[l['market']]
                try: cur=float((d.get(cat[0]) or {}).get(cat[1],0))
                except: cur=0
        if not cur: bad.append((l['leg'],l['market'],'live at 0 or no box'))
        l['stat_at_accept']=cur; l['stat_state']=f"live {x['status']}"; l['already_hit']=(cur is not None and (cur>=int(l['line'].rstrip('+')) if l['line'].endswith('+') else cur>float(l['line'].lstrip('>'))))
    else: l['stat_at_accept']=None; l['stat_state']=f"pregame ({x['status']})"; l['already_hit']=False
rec['espn_at_accept']=esp; rec['espn_ts']=ES['ts_pt']
print('espn',esp)
if bad: print(tag,'BAD',bad); sys.exit(1)
b1=bal(); print(tag,'bal',b1)
qs=sorted(quotes(r['rfq']),key=lambda x:1-float(x['no_bid_dollars']))
if not qs: print(tag,'no open quotes'); sys.exit(1)
x=qs[0]
from datetime import timezone
age=(datetime.now(timezone.utc)-datetime.fromisoformat(x['created_ts'].replace('Z','+00:00'))).total_seconds(); print('quote age s',round(age))
if age>90: print(tag,'skip: stale quote'); sys.exit(1)
y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp']); fee=0.07*n*y*(1-y); allin=n*y+fee; y1=y-0.0001; allin_tick=n*y1+0.07*n*y1*(1-y1); MINX=float(sys.argv[2]) if len(sys.argv)>2 else 250
pct=(1/y)/r['posted_mult']
print(tag,'quote y',y,'n',n,'est allin $',round(allin,4),'mult',round(n/allin,1),'pct',round(pct,3))
print('one-tick-better est allin',round(allin_tick,4),'allin mult est',round(n/allin,1))
if allin_tick<1.0 or b1[1]<allin+0.05 or pct<0.395 or n/allin<MINX: print(tag,'skip: allin<1 / cash / pct'); sys.exit(1)
st,resp=kq.req('PUT',P+f"/communications/rfqs/{r['rfq']}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',st,resp)
F=[]
for i in range(15):
    time.sleep(4); s,f=kq.req('GET',P+f"/portfolio/fills?ticker={r['mve']}&limit=50")
    F=[z for z in f.get('fills') or [] if z.get('market_ticker')==r['mve']]
    if F: break
if not F: print(tag,'NO FILL SEEN'); rec.update(placed=False,accept=(st,resp)); open(LOG,'a').write(json.dumps(rec,default=str)+'\n'); sys.exit(1)
cnt=sum(float(z['count_fp']) for z in F); yp=float(F[0]['yes_price_dollars']); fe=sum(float(z['fee_cost']) for z in F)
s,o=kq.req('GET',P+f"/portfolio/orders/{F[0]['order_id']}"); b2=bal()
rec.update(placed=True,chosen=True,order_id=F[0]['order_id'],order=o.get('order'),contracts=cnt,fill_yes_price=yp,fee=fe,cost=round(cnt*yp,4),stake_allin=round(cnt*yp+fe,4),
    payout_if_win=cnt,quoted_mult=round(1/y,2),filled_allin_mult=round(cnt/(cnt*yp+fe),2),filled_pct_of_posted=round((1/yp)/r['posted_mult'],4),allin_pct_of_posted=round((cnt/(cnt*yp+fe))/r['posted_mult'],4),
    fill_time_utc=F[0]['created_time'],cash_before=b1,cash_after=b2,quote_obj={k:v for k,v in x.items() if k!='creator_id'},espn_inj_recheck_pt=te)
print('FILLED',tag,{k:rec[k] for k in('order_id','contracts','fill_yes_price','fee','stake_allin','filled_allin_mult','filled_pct_of_posted','cash_after')},flush=True)
open(LOG,'a').write(json.dumps(rec,default=str)+'\n'); json.dump(rec,open(f'placed_{tag}.json','w'),indent=1,default=str)
