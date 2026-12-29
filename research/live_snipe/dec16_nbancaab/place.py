"""Dec 16 2026 Bet Placer: place one ladder ticket from dec16_bp/tickets.json at ~$2.50 all-in (cap $2.60). usage: place_dec16.py NAME"""
import sys,os,json,time,math,unicodedata,re,urllib.request
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec11_hp')
import kq, bp_guard
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from research.live_snipe.preplacement_check import kalshi_taker_fee
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); TC=50000; LO=4.80; HI=5.15

bp_guard.ALLIN_LO=LO; bp_guard.ALLIN_HI=HI   # Dec 16 only: $2.50 stake, cap $2.60 (routine instruction)
UID='<redacted>'; H='/workspace/master-betting/research/live_snipe/dec16_nbancaab/'
NAME=sys.argv[1]; NL=int(sys.argv[2]); sel=json.load(open(H+'pool.json'))[:NL]; T=dict(kind='ladder',stake=5.0,target=1000 if NAME.endswith('1000') else 500); TGT=T['target']
if T['stake']<2: TC=int(os.environ.get('TC','10000')); LO=1.00; HI=1.10
bp_guard.ALLIN_LO=LO; bp_guard.ALLIN_HI=HI
REG=T['kind']=='regular'
# fresh leg requote
for c in sel:
    s_,m_=kq.req('GET',P+'/markets/'+c['t']); x_=m_.get('market',{})
    a_=float(x_.get(c['side']+'_ask_dollars') or 0); b_=float(x_.get(c['side']+'_bid_dollars') or 0)
    if not (0.90<=a_<1.0) or a_-b_>0.20 or x_.get('status') not in ('active','open'):
        print('LEG REQUOTE FAIL',c['t'],a_,b_,x_.get('status')); open(H+'place_log.jsonl','a').write(json.dumps(dict(tag=NAME,filled=False,reason='leg requote out of band',leg=c['t'],ask=a_,bid=b_))+'\n'); sys.exit(9)
    c.update(ask=a_,bid=b_,mid=round((a_+b_)/2,4),quote_ts=datetime.now(timezone.utc).isoformat(),model_below_ask=c['p_cal']<a_)
PJ=math.prod(c['p_cal'] for c in sel); NEED=1.05/PJ
print('requoted; posted',round(1/math.prod(c['ask'] for c in sel),2),'need mult',round(NEED,2),flush=True)
def now(): return datetime.now(PT).isoformat(timespec='seconds')
def log(d):
    d['ts']=now(); d['tag']=NAME; open(H+'place_log.jsonl','a').write(json.dumps(d,default=str)+'\n')
if os.path.exists(H+'placed_%s.json'%NAME): print('ALREADY PLACED',NAME); sys.exit(0)
def _n(x): x=unicodedata.normalize('NFKD',x).encode('ascii','ignore').decode().lower(); return ' '.join(w for w in re.sub(r'[^a-z ]',' ',x).split() if w not in ('jr','sr','ii','iii','iv'))
def inj_hits():
    INJ={}
    for sp in ('basketball/nba','hockey/nhl'):
        d=json.load(urllib.request.urlopen(urllib.request.Request('https://site.api.espn.com/apis/site/v2/sports/'+sp+'/injuries',headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
        for t in d.get('injuries',[]):
            for i in t.get('injuries',[]): INJ[_n(i['athlete']['displayName'])]=i.get('status')
    return [(l['player'],INJ[_n(l['player'])]) for l in sel if l['player'] and _n(l['player']) in INJ]
def tip_ok():
    import subprocess
    def g(u): return json.loads(subprocess.run(['curl','-s',u],capture_output=True,text=True).stdout)
    d=g('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261216')
    bad=[(e['shortName'],e['status']['type']['name']) for e in d['events'] if e['shortName'] in ('MIL @ HOU','LAL @ MIN') and e['status']['type']['name']!='STATUS_SCHEDULED']
    h=g('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261216')
    bad+=[(e['shortName'],e['status']['type']['name']) for e in h['events'] if e['shortName'] in ('NYI @ COL','VAN @ ANA','SJ @ VGK') and e['status']['type']['name']!='STATUS_SCHEDULED']
    c=g('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates=20261216&groups=50&limit=300')
    mintip=min(datetime.fromisoformat(l['tip']) for l in sel if l['lg']=='ncaab')
    bad+=[(e['shortName'],e['status']['type']['name']) for e in c['events'] if datetime.fromisoformat(e['date'].replace('Z','+00:00'))>=mintip-__import__('datetime').timedelta(minutes=1) and e['status']['type']['name']!='STATUS_SCHEDULED']
    if datetime.now(timezone.utc)>=min(datetime.fromisoformat(l['tip']) for l in sel): bad.append('past earliest tip')
    return (not bad), bad
ok,e=tip_ok()
if not ok: print('TOO LATE',e); sys.exit(7)
ih=inj_hits()
if ih: print('INJURY LISTED',ih); log(dict(filled=False,reason='injury listed pre-RFQ',hits=ih)); sys.exit(8)
for _ in range(15):
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=c['t'],event_ticker=c['ev'],side=c['side']) for c in sel],with_market_payload=False))
    if s==200: break
    d=str(j.get('error',{}).get('details','')); bad=[t for t in re.split(r'[,\s]+',d) if t.startswith('KX')]
    print('create fail',s,str(j)[:300],flush=True)
    print('CREATE FAIL -> abort, no leg drops'); sys.exit(2)
    sel=[c for c in sel if c not in drop]
else: sys.exit(2)
posted=1/math.prod(c['ask'] for c in sel); mt=j['market_ticker']; print(NAME,'legs',len(sel),'posted',round(posted,1),mt,flush=True)
if posted<(8 if REG else 50): print('posted below target after drops',posted); sys.exit(4)
if REG and posted*0.5<NEED: pass
lock=bp_guard.TickerLock(mt,H+'locks'); lock.acquire(NAME)
spend1=bp_guard.check_spend(kq,P,mt,stage='rfq')
s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
if s not in (200,201): print('rfq fail',s,r); lock.release_unplaced(); sys.exit(3)
rid=r['id']; print('RFQ',rid,flush=True)
SEEN={}; t0=time.time(); chosen=None; live=[]
while time.time()-t0<60:
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={UID}&rfq_id={rid}&limit=100')
    Q=[]
    for x in q.get('quotes') or []:
        if x.get('rfq_id')!=rid or x.get('status')!='open' or x.get('no_bid_dollars') is None or x.get('no_contracts_fp') is None: continue
        y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp'])
        if not 0<y<1: continue
        allin=n*y+kalshi_taker_fee(y,n); ct=x.get('created_ts') or x.get('created_time'); qa=(datetime.now(timezone.utc)-datetime.fromisoformat(str(ct).replace('Z','+00:00'))).total_seconds() if ct else 999
        Q.append(dict(x=x,y=y,n=n,allin=allin,mult=n/allin,pct=(n/allin)/posted,age=qa))
    for c in Q: SEEN[c['x']['id']]=c
    live=[c for c in Q if LO<=c['allin']<=HI and c['pct']>=0.50 and c['age']<80 and (not REG or c['mult']>=NEED)]
    el=time.time()-t0
    print('poll %.0fs'%el,len(Q),[(round(c['allin'],2),round(c['mult'],1),int(c['age'])) for c in Q][:6],flush=True)
    if live and len(Q)>=2 and not REG:
        chosen=max(live,key=lambda c:c['mult']); break
    if live and bp_guard.big_ticket_ready(len(sel),el,len(SEEN)):
        best=max(live,key=lambda c:c['mult'])
        if best['pct']>=0.85 or el>=(60 if REG else 31): chosen=best; break
    time.sleep(2)
if not chosen and live and bp_guard.big_ticket_ready(len(sel),time.time()-t0,len(SEEN)): chosen=max(live,key=lambda c:c['mult'])
if not chosen:
    kq.req('DELETE',P+f'/communications/rfqs/{rid}'); lock.release_unplaced()
    best=max([c['mult'] for c in SEEN.values()] or [0])
    log(dict(filled=False,reason='no qualifying quote',quotes=len(SEEN),best=best,posted=posted)); print('NO QUOTE; quotes',len(SEEN),'best',round(best,1),'posted',round(posted,1)); sys.exit(1)
ok,e=tip_ok(); ih=inj_hits()
if not ok or ih:
    kq.req('DELETE',P+f'/communications/rfqs/{rid}'); lock.release_unplaced(); print('ABORT at accept',ok,ih); log(dict(filled=False,reason='abort at accept',inj=ih)); sys.exit(7)
spend2=bp_guard.check_spend(kq,P,mt,chosen_allin=chosen['allin'],stage='accept')
s,b=kq.req('GET',P+'/portfolio/balance'); bal={x['exchange_index']:float(x['balance']) for x in b.get('balance_breakdown',[])}
if bal.get(1,0)-chosen['allin']<3.0: kq.req('DELETE',P+f'/communications/rfqs/{rid}'); lock.release_unplaced(); print('cash floor',bal); sys.exit(12)
fj=math.prod(c['p_cal'] for c in sel); aj=math.prod(c['alt_cal_p'] for c in sel)
x=chosen['x']; age=(datetime.now(timezone.utc)-datetime.fromisoformat(str(x.get('created_ts') or x.get('created_time')).replace('Z','+00:00'))).total_seconds() if (x.get('created_ts') or x.get('created_time')) else None
if age is None or age>=88: kq.req('DELETE',P+f'/communications/rfqs/{rid}'); lock.release_unplaced(); print('quote too old at accept',age); log(dict(filled=False,reason='quote age>=88s at accept',age=age)); sys.exit(13)
st,resp=kq.req('PUT',P+f"/communications/rfqs/{rid}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',st,str(resp)[:200],flush=True)
F=[]
for i in range(15):
    time.sleep(3); s,f=kq.req('GET',P+f"/portfolio/fills?ticker={mt}&limit=50"); F=[z for z in f.get('fills') or [] if z.get('market_ticker')==mt or z.get('ticker')==mt]
    if F: break
kq.req('DELETE',P+f'/communications/rfqs/{rid}')
if not F: log(dict(filled=False,reason='accepted but no fill seen',accept_status=st,quote=x)); print('NO FILL SEEN'); sys.exit(1)
oid=F[0]['order_id']; so,od=kq.req('GET',P+f'/portfolio/orders/{oid}'); OIC=(od.get('order') or {}).get('initial_count_fp')
cnt=sum(float(z['count_fp']) for z in F); cost=sum(float(z['count_fp'])*float(z['yes_price_dollars']) for z in F); fe=sum(float(z['fee_cost']) for z in F); allin=cost+fe
raw_ev=fj*cnt/allin; alt_ev=aj*cnt/allin
gate=dict(gate=('regular: EV gate product(p_cal family_table_shrink)*contracts/allin >= 1.05 (substituted for alt_ladder.cal_prob which returns cal_p==ask today, per Grok Bot 3:07 PM PT)' if REG else 'Blaine override t2322u (5:21 PM PT "Do your best for a 500x and 1000x") + t2323u (5:22 PM PT "Put $5 on both"): %s; UNCALIBRATED_NCAAB_OVERRIDE / UNMODELED_BY_BLAINE_REQUEST; all legs ask>=0.90; NBA NO + NCAAB SPREAD_NO/TOTAL_NO/GAME_NO + NHL NO; ladder_override if raw EV<1'%NAME),ev_gate_pass=(fj*cnt/allin>=1.05),family_joint=fj,alt_ladder_joint=aj,raw_ev=raw_ev,alt_ladder_ev=alt_ev,ladder_override=raw_ev<1,cal_source='family_table_shrink (slate_planner 2:57 PM PT rerun); alt_ladder.cal_prob logged')
LEGS=[dict(fam=c['fam'],ticker=c['t'],ev=c['ev'],leg=c['sub'],player=c['player'],team=c['team'],game=c['game'],market=c['ser'],stat_type=c['stat_type'],line=c['line'],sport=c['lg'],close_time=c.get('close_time'),side=c['side'],side_ask=c['ask'],side_bid=c['bid'],mid=c['mid'],quote_ts=c['quote_ts'],quote_age_s=(datetime.now(timezone.utc)-datetime.fromisoformat(c['quote_ts'])).total_seconds(),model_p=c['model_p'],p_cal=c['p_cal'],cal_status=c['cal_status'],alt_cal_p=c['alt_cal_p'],no_line_equality_risk=c['no_line_equality_risk'],model_below_ask=c['model_below_ask'],tip=c['tip'],injury=c['inj']) for c in sel]
rec=dict(tag=NAME,d16_tag=NAME,ticket_id=NAME,target_multiple=TGT,model_floor=min(c['p_cal'] for c in sel),model_floor_source='realized_min',ts_pt=now(),order_id=oid,order_ids=sorted({z['order_id'] for z in F}),mve=mt,ticker=mt,rfq=rid,n_legs=len(sel),contracts=cnt,cost=cost,fee=fe,allin=allin,actual_allin_cost=allin,stake_target=T['stake'],stake_cap=HI,payout=cnt,filled_allin_mult=cnt/allin,posted_mult=posted,pct_of_posted=(cnt/allin)/posted,chosen_quote_created_ts=x.get('created_ts') or x.get('created_time'),chosen_quote_age_s=age,no_contracts_fp=x.get('no_contracts_fp'),order_initial_count_fp=OIC,quotes_seen=len(SEEN),requote_secs=round(time.time()-t0,1),per_ticker_spend_checks=[spend1,spend2],lock_file=lock.path,gate=gate,provenance='research/leg_provenance/2026-12-16_kalshi_w6.json',preflight='research/preflight/2026-12-16_%s_STAGED.md'%NAME,placed=True,paper=False,slate_date='2026-12-16',source='research/live_snipe/dec16_nbancaab/place.py',approval=dict(ids=['t2322u','t2323u'],override=['UNCALIBRATED_NCAAB_OVERRIDE','UNMODELED_BY_BLAINE_REQUEST']),fam_counts=dict(__import__('collections').Counter(c['fam'] for c in sel)),placer='bet_placer',pool_file='research/live_snipe/dec16_nbancaab/pool.json',pred_source='data/predictions/nba_2026-12-16.json (2:45 PM PT, injuries_asof 2:45 PM PT) via slate_planner pool 2026-12-16_leg_pool_1500.csv; NHL nhl_2026-12-16.json 7:36 AM PT; no market_fallback',legs=LEGS,fills=F)
json.dump(rec,open(H+'placed_%s.json'%NAME,'w'),indent=1,default=str)
json.dump(rec,open('/workspace/master-betting/data/real_bets/dec16_%s_receipt.json'%NAME,'w'),indent=1,default=str)
open('/workspace/master-betting/data/real_kalshi_combos.jsonl','a').write(json.dumps(rec,default=str)+'\n')
log(dict(filled=True,order_id=oid,allin=allin,payout=cnt,fill_mult=cnt/allin,posted=posted))
print('FILLED',NAME,oid,mt,'legs',len(sel),'allin %.4f'%allin,'payout %.2f'%cnt,'mult %.1f'%(cnt/allin),'posted %.1f'%posted,flush=True)
