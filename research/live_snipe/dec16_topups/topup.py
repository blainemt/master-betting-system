"""BP-38 Dec 16 top-up +$2.50 on an existing >300x combo (Blaine [t2289u] 3:42 PM PT). usage: topup.py PARENT"""
import sys,os,json,time,math,unicodedata,re,urllib.request
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); 
import kq
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
from research.live_snipe.preplacement_check import kalshi_taker_fee
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); TC=25000; LO=2.20; HI=2.60
UID='<redacted>'; H='/workspace/master-betting/research/live_snipe/dec16_topups/'
PARENT=sys.argv[1]; NAME=PARENT+'_TOPUP'
D=json.load(open('/workspace/master-betting/data/real_bets/dec16_%s_receipt.json'%PARENT)); MT=D['ticker']; sel=D['legs']
os.makedirs(H+'locks',exist_ok=True)
def now(): return datetime.now(PT).isoformat(timespec='seconds')
def log(d):
    d['ts']=now(); d['tag']=NAME; open(H+'topup_log.jsonl','a').write(json.dumps(d,default=str)+'\n')
if os.path.exists(H+'placed_%s.json'%NAME): print('ALREADY PLACED',NAME); sys.exit(0)
LOCK=H+'locks/%s.topup.lock'%MT
try:
    fd=os.open(LOCK,os.O_CREAT|os.O_EXCL|os.O_WRONLY); os.write(fd,(NAME+' '+now()).encode()); os.close(fd)
except FileExistsError: print('LOCK HELD',LOCK); sys.exit(5)
def spend():
    s,fl=kq.req('GET',P+'/portfolio/fills?ticker=%s&limit=100'%MT)
    F=[z for z in fl.get('fills') or [] if (z.get('market_ticker')==MT or z.get('ticker')==MT) and z.get('action')=='buy']
    return sum(float(z['count_fp'])*float(z['yes_price_dollars'])+float(z['fee_cost']) for z in F), sorted({z['order_id'] for z in F}), F
def _n(x): x=unicodedata.normalize('NFKD',x or '').encode('ascii','ignore').decode().lower(); return ' '.join(w for w in re.sub(r'[^a-z ]',' ',x).split() if w not in ('jr','sr','ii','iii','iv'))
def inj_hits():
    INJ={}
    for sp in ('basketball/nba','hockey/nhl'):
        d=json.load(urllib.request.urlopen(urllib.request.Request('https://site.api.espn.com/apis/site/v2/sports/'+sp+'/injuries',headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
        for t in d.get('injuries',[]):
            for i in t.get('injuries',[]): INJ[_n(i['athlete']['displayName'])]=i.get('status')
    return [(l['player'],INJ[_n(l['player'])]) for l in sel if l.get('player') and _n(l['player']) in INJ]
def getm(t):
    s,m=kq.req('GET',P+'/markets/'+t); return t,m.get('market',{})
def requote():
    with ThreadPoolExecutor(8) as ex: M=dict(ex.map(getm,[l['ticker'] for l in sel]))
    bad=[]; prod=1.0; asks={}
    for l in sel:
        m=M[l['ticker']]; a=float(m.get(l['side']+'_ask_dollars') or 0); b=float(m.get(l['side']+'_bid_dollars') or 0)
        if m.get('status') not in ('active','open'): bad.append((l['ticker'],l.get('leg'),m.get('status')))
        if a<=0: bad.append((l['ticker'],l.get('leg'),'no ask'))
        asks[l['ticker']]=a; prod*=a if a>0 else 1
    return bad,1/prod,asks
def tip_ok():
    e=min(datetime.fromisoformat(l['tip']) for l in sel); return datetime.now(PT)<e and datetime.now(PT)<datetime(2026,12,16,15,58,tzinfo=PT), e
def skip(reason,**kw):
    log(dict(filled=False,skipped=True,reason=reason,**kw)); print('SKIP',NAME,reason,kw); os.remove(LOCK); sys.exit(6)
sp0,oids0,F0=spend(); print(NAME,MT,'existing spend %.4f'%sp0,'orders',oids0,flush=True)
if sp0>=3.50: skip('already topped up / spend >= $3.50',spend=sp0,orders=oids0)
ok,e=tip_ok()
if not ok: skip('too late',earliest_tip=str(e))
bad,posted,asks=requote()
if bad: skip('leg market not active / started',bad=bad)
ih=inj_hits()
if ih: skip('injury listed',hits=ih)
s,cm=kq.req('GET',P+'/markets/'+MT); cst=cm.get('market',{}).get('status')
if cst not in ('active','open'): skip('combo market not active',status=cst)
print('requoted; posted now %.1f; combo status %s'%(posted,cst),flush=True)
s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=MT,target_cost_centi_cents=TC,rest_remainder=False))
rfq_mode='existing_combo_ticker'
if s not in (200,201):
    print('direct rfq fail',s,str(r)[:300],flush=True)
    s2,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=c['ticker'],event_ticker=c['ev'],side=c['side']) for c in sel],with_market_payload=False))
    if s2!=200: skip('rfq and recreate failed',rfq=[s,r],create=[s2,j])
    MT2=j['market_ticker']; print('recreated combo',MT2,'same as original?',MT2==MT,flush=True)
    if MT2!=MT:
        spx,_,_=0,None,None
        s,fl=kq.req('GET',P+'/portfolio/fills?ticker=%s&limit=100'%MT2); 
    MT=MT2; rfq_mode='recreated_same_legs'
    s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=MT,target_cost_centi_cents=TC,rest_remainder=False))
    if s not in (200,201): skip('rfq failed after recreate',rfq=[s,r])
rid=r['id']; print('RFQ',rid,rfq_mode,flush=True)
SEEN={}; t0=time.time(); chosen=None
while time.time()-t0<45:
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={UID}&rfq_id={rid}&limit=100')
    Q=[]
    for x in q.get('quotes') or []:
        if x.get('rfq_id')!=rid or x.get('status')!='open' or x.get('no_bid_dollars') is None or x.get('no_contracts_fp') is None: continue
        y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp'])
        if not 0<y<1: continue
        allin=n*y+kalshi_taker_fee(y,n); ct=x.get('created_ts') or x.get('created_time'); qa=(datetime.now(timezone.utc)-datetime.fromisoformat(str(ct).replace('Z','+00:00'))).total_seconds() if ct else 999
        Q.append(dict(x=x,y=y,n=n,allin=allin,mult=n/allin,pct=(n/allin)/posted,age=qa))
    for c in Q: SEEN[c['x']['id']]=c
    live=[c for c in Q if LO<=c['allin']<=HI and c['pct']>=0.50 and c['mult']>300 and c['age']<85]
    el=time.time()-t0
    print('poll %.1fs'%el,len(Q),[(round(c['allin'],3),round(c['mult'],1),round(c['pct'],2),int(c['age'])) for c in Q][:8],flush=True)
    if live and (len(Q)>=2 or max(c['pct'] for c in live)>=0.55):
        chosen=max(live,key=lambda c:c['mult']); break
    time.sleep(1)
if not chosen:
    kq.req('DELETE',P+f'/communications/rfqs/{rid}'); os.remove(LOCK)
    best=max([c['mult'] for c in SEEN.values()] or [0])
    log(dict(filled=False,reason='no qualifying quote',quotes=len(SEEN),best=best,posted=posted,seen=[(round(c['allin'],3),round(c['mult'],1),round(c['pct'],3)) for c in SEEN.values()]))
    print('NO QUOTE; quotes',len(SEEN),'best',round(best,1),'posted',round(posted,1)); sys.exit(1)
ok,e=tip_ok(); ih=inj_hits(); bad,_,_=requote(); sp1,oids1,_=spend()
if not ok or ih or bad or sp1>=3.50:
    kq.req('DELETE',P+f'/communications/rfqs/{rid}'); os.remove(LOCK); print('ABORT at accept',ok,ih,bad,sp1); log(dict(filled=False,reason='abort at accept',inj=ih,bad=bad,spend=sp1)); sys.exit(7)
if sp1+chosen['allin']>5.30:
    kq.req('DELETE',P+f'/communications/rfqs/{rid}'); os.remove(LOCK); print('would exceed 5.30',sp1,chosen['allin']); log(dict(filled=False,reason='total would exceed 5.30')); sys.exit(7)
s,b=kq.req('GET',P+'/portfolio/balance'); bal={x['exchange_index']:float(x['balance']) for x in b.get('balance_breakdown',[])}
if bal.get(1,0)-chosen['allin']<3.0: kq.req('DELETE',P+f'/communications/rfqs/{rid}'); os.remove(LOCK); print('cash floor',bal); sys.exit(12)
x=chosen['x']; age=(datetime.now(timezone.utc)-datetime.fromisoformat(str(x.get('created_ts') or x.get('created_time')).replace('Z','+00:00'))).total_seconds()
if age>=88: kq.req('DELETE',P+f'/communications/rfqs/{rid}'); os.remove(LOCK); print('quote too old',age); sys.exit(13)
st,resp=kq.req('PUT',P+f"/communications/rfqs/{rid}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',st,str(resp)[:200],flush=True)
F=[]
for i in range(15):
    time.sleep(3); sp2,oids2,Fall=spend(); F=[z for z in Fall if z['order_id'] not in oids0]
    if F: break
kq.req('DELETE',P+f'/communications/rfqs/{rid}')
if not F: log(dict(filled=False,reason='accepted but no fill seen',accept_status=st,quote=x)); print('NO FILL SEEN',st); sys.exit(1)
oid=F[0]['order_id']; so,od=kq.req('GET',P+f'/portfolio/orders/{oid}'); OIC=(od.get('order') or {}).get('initial_count_fp')
cnt=sum(float(z['count_fp']) for z in F); cost=sum(float(z['count_fp'])*float(z['yes_price_dollars']) for z in F); fe=sum(float(z['fee_cost']) for z in F); allin=cost+fe
spF,oidsF,FallF=spend(); prior_cnt=sum(float(z['count_fp']) for z in FallF if z['order_id'] in oids0)
pcs=[c['p_cal'] for c in sel if c.get('p_cal') is not None]
LEGS=[dict(l,side_ask_topup=asks.get(l['ticker'])) for l in sel]
rec=dict(tag=NAME,d16_tag=NAME,ticket_id=NAME,topup_of=PARENT,blaine_auth='[t2289u] 3:42 PM PT',model_floor=min(pcs) if pcs else None,model_floor_source='realized_min (parent receipt legs)',ts_pt=now(),order_id=oid,order_ids=sorted({z['order_id'] for z in F}),mve=MT,ticker=MT,rfq=rid,rfq_mode=rfq_mode,n_legs=len(sel),contracts=cnt,cost=cost,fee=fe,allin=allin,actual_allin_cost=allin,stake_target=2.5,stake_cap=HI,payout=cnt,filled_allin_mult=cnt/allin,posted_mult=posted,pct_of_posted=(cnt/allin)/posted,chosen_quote_created_ts=x.get('created_ts') or x.get('created_time'),chosen_quote_age_s=age,no_contracts_fp=x.get('no_contracts_fp'),order_initial_count_fp=OIC,quotes_seen=len(SEEN),requote_secs=round(time.time()-t0,1),prior_spend=sp0,prior_orders=oids0,combined_spend=spF,combined_payout=prior_cnt+cnt,lock_file=LOCK,placed=True,paper=False,slate_date='2026-12-16',source='research/live_snipe/dec16_topups/topup.py',placer='bet_placer',injury_check='ESPN injuries API at RFQ and at accept; no hits',legs=LEGS,fills=F,chosen_quote=x)
json.dump(rec,open(H+'placed_%s.json'%NAME,'w'),indent=1,default=str)
json.dump(rec,open('/workspace/master-betting/data/real_bets/dec16_%s_topup_receipt.json'%PARENT,'w'),indent=1,default=str)
log(dict(filled=True,order_id=oid,allin=allin,payout=cnt,fill_mult=cnt/allin,posted=posted,combined_spend=spF))
print('FILLED',NAME,oid,MT,'allin %.4f'%allin,'payout %.2f'%cnt,'mult %.1f'%(cnt/allin),'posted %.1f'%posted,'pct %.3f'%((cnt/allin)/posted),'age %.1f'%age,'combined spend %.4f'%spF,'combined payout %.2f'%(prior_cnt+cnt),flush=True)
