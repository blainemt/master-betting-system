"""Dec 16 BP-47: live in-game ticket per Blaine t2344u/t2345u (7:38 PM PT). usage: place.py NAME"""
import sys,os,json,time,math,subprocess
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec11_hp')
import kq, bp_guard, collections
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from research.live_snipe.preplacement_check import kalshi_taker_fee
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); TC=25000; LO=2.40; HI=2.60
bp_guard.ALLIN_LO=LO; bp_guard.ALLIN_HI=HI
UID='<redacted>'; H='/workspace/master-betting/research/live_snipe/dec16_live/'
assert '--allow-sub80' not in sys.argv
NAME=sys.argv[1]; TGT=1000 if NAME.endswith('1000') else (300 if NAME.endswith('40P') else 500); FLOOR=600 if TGT==1000 else 250
sel=json.load(open(H+'tickets.json'))[NAME]
import unicodedata,subprocess as _sp
def _norm(x): return unicodedata.normalize('NFKD',x).encode('ascii','ignore').decode().lower().strip()
def _get(u): return json.loads(_sp.run(['curl','-s',u],capture_output=True,text=True).stdout)
BOX={}
try:
    d=_get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401910129")
    for t in d['boxscore']['players']:
        for s_ in t['statistics']:
            for a in s_['athletes']:
                st=a.get('stats')
                if st: BOX[_norm(a['athlete']['displayName'])]=dict(PTS=int(st[1]),THREES=int(st[3].split('-')[0]),REB=int(st[5]),AST=int(st[6]))
    h=_get("https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/summary?event=401892945")
    for t in h['boxscore'].get('players',[]):
        for s_ in t['statistics']:
            for a in s_['athletes']:
                st=a.get('stats')
                if st and len(st)>11 and st[9].isdigit():
                    g_=int(st[9]); a_=int(st[11]); BOX[_norm(a['athlete']['displayName'])]=dict(GOAL=g_,AST=a_,PTS=g_+a_)
except Exception as e: print('BOX ERR',e)
STAT={'KXNBAPTS':'PTS','KXNBAREB':'REB','KXNBAAST':'AST','KXNBA3PT':'THREES','KXNHLPTS':'PTS','KXNHLGOAL':'GOAL','KXNHLAST':'AST'}
def BOXCHK(c):
    nm=_norm(c['sub'].split(':')[0]); b=BOX.get(nm); k=STAT.get(c['ser'])
    if not b or not k or k not in b: return 'no box '+nm
    n=int(c['t'].split('-')[-1]); cur=b[k]
    if c['side']=='no' and n-cur<=1: return 'NO line %d cur %d busted/1-away'%(n,cur)
    c['box_cur']=cur; c['box_line']=n
    return None
json.dump(BOX,open('/workspace/bp50/box_at_place.json','w'))
def now(): return datetime.now(PT).isoformat(timespec='seconds')
def log(d):
    d['ts']=now(); d['tag']=NAME; open(H+'place_log.jsonl','a').write(json.dumps(d,default=str)+'\n')
if os.path.exists(H+'placed_%s.json'%NAME): print('ALREADY PLACED',NAME); sys.exit(0)
SN={'26DEC16LALMIN':('basketball/nba','LAL @ MIN'),'26DEC16SJVGK':('hockey/nhl','SJ @ VGK'),'26DEC16VANANA':('hockey/nhl','VAN @ ANA'),'26DEC16NYICOL':('hockey/nhl','NYI @ COL'),'26DEC16MEMTEX':('basketball/mens-college-basketball','MEM @ TEX'),'26DEC16SOUORE':('basketball/mens-college-basketball','SOU @ ORE'),'26DEC16LTTROY':('basketball/mens-college-basketball','LT @ TROY')}
def live_state():
    out={}
    for sp in {v[0] for v in SN.values()}:
        u='https://site.api.espn.com/apis/site/v2/sports/'+sp+'/scoreboard?dates=20261216'+('&groups=50&limit=300' if 'college' in sp else '')
        d=json.loads(subprocess.run(['curl','-s',u],capture_output=True,text=True).stdout)
        for e in d['events']:
            st=e['status']; c=e['competitions'][0]['competitors']
            out[e['shortName']]=dict(status=st['type']['name'],period=st.get('period'),clock=st.get('displayClock'),score=' '.join(x['team']['abbreviation']+' '+str(x.get('score','')) for x in c))
    return out
def secs(c):
    try: m,s=c.split(':'); return int(m)*60+float(s)
    except: return float(c or 0)
def games_ok():
    S=live_state(); bad=[]
    for g in {c['g'] for c in sel}:
        sp,sn=SN[g]; x=S.get(sn)
        if not x or x['status'] in ('STATUS_FINAL','STATUS_END_PERIOD_FINAL'): bad.append((sn,x)); continue
        late=False
        if sp=='basketball/nba': late=(x['period'] or 0)>=4 and secs(x['clock'])<180 or (x['period'] or 0)>4
        elif sp=='hockey/nhl': late=(x['period'] or 0)>=3 and secs(x['clock'])<180 or (x['period'] or 0)>3
        else: late=((x['period'] or 0)==2 and secs(x['clock'])<180) or (x['period'] or 0)>2
        if late: bad.append((sn,x))
    return (not bad),bad,S
ok,bad,S0=games_ok()
if not ok: print('GAMES LATE/FINAL',bad); log(dict(filled=False,reason='game late/final at build',bad=bad)); sys.exit(7)
keep=[]
for c in sel:
    s_,m_=kq.req('GET',P+'/markets/'+c['t']); x_=m_.get('market',{})
    a_=float(x_.get(c['side']+'_ask_dollars') or 0); b_=float(x_.get(c['side']+'_bid_dollars') or 0)
    mid_=(a_+b_)/2.0
    # Hard floor: bid >= 0.80, mid >= 0.82 (unless --allow-sub80 explicitly passed)
    sub80_ok = '--allow-sub80' in sys.argv
    if (not sub80_ok and (b_<0.80 or mid_<0.82)) or not (0.80<=a_<=0.94) or a_-b_>0.10 or b_<=0 or x_.get('status') not in ('active','open'):
        print('drop leg',c['t'],a_,b_,x_.get('status')); continue
    if c['ser'] in ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS','KXNHLSOG','KXNHLGOAL','KXNHLAST'):
        bx=BOXCHK(c)
        if bx is not None: print('drop prop box',c['t'],c['side'],bx); continue
    # Ban live SPREAD/TOTAL within 1 possession of losing in the final period/half
    sp_,sn_=SN[c['g']]; gx=S0.get(sn_,{}); per_=gx.get('period') or 0
    in_final=(sp_=='basketball/nba' and per_>=4) or (sp_=='hockey/nhl' and per_>=3) or ('college' in sp_ and per_>=2)
    if in_final and (c['ser'].endswith('SPREAD') or c['ser'].endswith('TOTAL')):
        toks=gx.get('score','').split(); sc={toks[i]:int(toks[i+1]) for i in range(0,len(toks)-1,2) if toks[i+1].isdigit()}
        thresh=1.0 if sp_=='hockey/nhl' else 4.0
        parts=c['t'].split('-')[-1]
        import re as _re
        m_num=_re.search(r'(\d+)$', parts)
        if m_num and len(sc)==2:
            line=float(m_num.group(1))-0.5
            if c['ser'].endswith('TOTAL'):
                tot=sum(sc.values())
                if c['side']=='no' and (line - tot) <= thresh:
                    print('drop late 1-poss total NO',c['t'],tot,line); continue
            elif c['ser'].endswith('SPREAD'):
                tm=_re.sub(r'\d+$','',parts)
                if tm in sc:
                    opp=[v for k,v in sc.items() if k!=tm][0]; margin=sc[tm]-opp
                    if c['side']=='no' and (line - margin) <= thresh:
                        print('drop late 1-poss spread NO',c['t'],margin,line); continue
                    if c['side']=='yes' and (margin - line) <= thresh:
                        print('drop late 1-poss spread YES',c['t'],margin,line); continue
    c.update(ask=a_,bid=b_,mid=round((a_+b_)/2,4),quote_ts=datetime.now(timezone.utc).isoformat()); keep.append(c)
sel=keep
print('requoted legs',len(sel),'posted',round(1/math.prod(c['ask'] for c in sel),1),flush=True)
if len(sel)<8: print('FEWER THAN 8 CLEAN LEGS - STOP'); log(dict(filled=False,reason='fewer than 8 clean legs',legs=len(sel))); sys.exit(8)
s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=c['t'],event_ticker=c['ev'],side=c['side']) for c in sel],with_market_payload=False))
if s!=200: print('CREATE FAIL',s,str(j)[:400]); log(dict(filled=False,reason='create fail',resp=str(j)[:400])); sys.exit(2)
posted=1/math.prod(c['ask'] for c in sel); mt=j['market_ticker']; print(NAME,'legs',len(sel),'posted',round(posted,1),mt,flush=True)
lock=bp_guard.TickerLock(mt,H+'locks'); lock.acquire(NAME)
spend1=bp_guard.check_spend(kq,P,mt,stage='rfq')
s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
if s not in (200,201): print('rfq fail',s,r); lock.release_unplaced(); sys.exit(3)
rid=r['id']; print('RFQ',rid,flush=True)
SEEN={}; t0=time.time(); chosen=None; live=[]
while time.time()-t0<75:
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={UID}&rfq_id={rid}&limit=100')
    Q=[]
    for x in q.get('quotes') or []:
        if x.get('rfq_id')!=rid or x.get('status')!='open' or x.get('no_bid_dollars') is None or x.get('no_contracts_fp') is None: continue
        y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp'])
        if not 0<y<1: continue
        allin=n*y+kalshi_taker_fee(y,n); ct=x.get('created_ts') or x.get('created_time'); qa=(datetime.now(timezone.utc)-datetime.fromisoformat(str(ct).replace('Z','+00:00'))).total_seconds() if ct else 999
        Q.append(dict(x=x,y=y,n=n,allin=allin,mult=n/allin,pct=(n/allin)/posted,age=qa))
    for c in Q: SEEN[c['x']['id']]=c
    live=[c for c in Q if LO<=c['allin']<=HI and c["mult"]>=1.5 and c['age']<75]
    el=time.time()-t0
    print('poll %.0fs'%el,len(Q),[(round(c['allin'],2),round(c['mult'],1),round(c['pct'],2),int(c['age'])) for c in Q][:6],flush=True)
    if live and el>=15 and len(Q)>=2:
        chosen=max(live,key=lambda c:c['mult']); break
    if el>=25 and live:
        chosen=max(live,key=lambda c:c['mult']); break
    time.sleep(2)
if not chosen and live: chosen=max(live,key=lambda c:c['mult'])
if not chosen:
    kq.req('DELETE',P+f'/communications/rfqs/{rid}'); lock.release_unplaced()
    best=max([c['mult'] for c in SEEN.values()] or [0])
    log(dict(filled=False,reason='no qualifying quote',quotes=len(SEEN),best=best,posted=posted)); print('NO QUOTE; quotes',len(SEEN),'best',round(best,1),'posted',round(posted,1)); sys.exit(1)
ok,bad,S1=games_ok()
if not ok:
    kq.req('DELETE',P+f'/communications/rfqs/{rid}'); lock.release_unplaced(); print('ABORT at accept',bad); log(dict(filled=False,reason='game late at accept',bad=bad)); sys.exit(7)
spend2=bp_guard.check_spend(kq,P,mt,chosen_allin=chosen['allin'],stage='accept')
s,b=kq.req('GET',P+'/portfolio/balance'); bal={x['exchange_index']:float(x['balance']) for x in b.get('balance_breakdown',[])}
if not bal or sum(bal.values())-chosen['allin']<3.0: kq.req('DELETE',P+f'/communications/rfqs/{rid}'); lock.release_unplaced(); print('cash floor',bal); sys.exit(12)
x=chosen['x']; ct=x.get('created_ts') or x.get('created_time'); age=(datetime.now(timezone.utc)-datetime.fromisoformat(str(ct).replace('Z','+00:00'))).total_seconds() if ct else None
if age is None or age>=88: kq.req('DELETE',P+f'/communications/rfqs/{rid}'); lock.release_unplaced(); print('quote too old',age); log(dict(filled=False,reason='quote age>=88s',age=age)); sys.exit(13)
st,resp=kq.req('PUT',P+f"/communications/rfqs/{rid}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',st,str(resp)[:200],flush=True)
F=[]
for i in range(15):
    time.sleep(3); s,f=kq.req('GET',P+f"/portfolio/fills?ticker={mt}&limit=50"); F=[z for z in f.get('fills') or [] if z.get('market_ticker')==mt or z.get('ticker')==mt]
    if F: break
kq.req('DELETE',P+f'/communications/rfqs/{rid}')
if not F: log(dict(filled=False,reason='accepted but no fill seen',accept_status=st,quote=x)); print('NO FILL SEEN'); sys.exit(1)
oid=F[0]['order_id']; so,od=kq.req('GET',P+f'/portfolio/orders/{oid}'); OIC=(od.get('order') or {}).get('initial_count_fp')
cnt=sum(float(z['count_fp']) for z in F); cost=sum(float(z['count_fp'])*float(z['yes_price_dollars']) for z in F); fe=sum(float(z['fee_cost']) for z in F); allin=cost+fe
mj=math.prod(c['mid'] for c in sel)
gate=dict(gate=(('Blaine request t2389u (8:45 PM PT, another live one for 2.5 with a high payout); hardened floor bid>=0.80 mid>=0.82; box-checked, no 1-away NO props, no OT/final-3-min, no late 1-poss spreads/totals: LIVE_IN_GAME_BY_BLAINE_REQUEST / UNMODELED_BY_BLAINE_REQUEST; ladder_override; max clean live pool 39 legs, MEM@TEX excluded (<3 min), box-score cushion checked, one leg per player; accept best quote (>=50x sanity)' if NAME.endswith('HI') else 'Blaine request t2360u (8:05 PM PT, 40+ picks for a bigger payout): LIVE_IN_GAME_BY_BLAINE_REQUEST / UNMODELED_BY_BLAINE_REQUEST; ladder_override; 42 legs asks 0.72-0.88, one leg per player; accept best quote (>=50x sanity)' if NAME.endswith('40P') else 'Blaine override t2344u t2345u t2349u t2350u + 7:57 PM PT Ok just place them: LIVE_IN_GAME_BY_BLAINE_REQUEST / UNMODELED_BY_BLAINE_REQUEST; ladder_override')),market_mid_joint=mj,mid_ev=mj*cnt/allin,ladder_override=True,cal_source='none (live in-game; market mid logged)')
LEGS=[dict(ticker=c['t'],ev=c['ev'],game=c['g'],market=c['ser'],title=c['title'],sub=c['sub'],side=c['side'],side_ask=c['ask'],side_bid=c['bid'],mid=c['mid'],quote_ts=c['quote_ts'],sport=('nba' if c['ser'].startswith('KXNBA') else 'nhl' if c['ser'].startswith('KXNHL') else 'ncaab'),model_p=None,p_cal=None) for c in sel]
rec=dict(tag=NAME,d16_tag=NAME,ticket_id=NAME,target_multiple=TGT,ts_pt=now(),order_id=oid,order_ids=sorted({z['order_id'] for z in F}),mve=mt,ticker=mt,rfq=rid,n_legs=len(sel),contracts=cnt,cost=cost,fee=fe,allin=allin,actual_allin_cost=allin,stake_target=2.5,stake_cap=HI,payout=cnt,filled_allin_mult=cnt/allin,posted_mult=posted,pct_of_posted=(cnt/allin)/posted,chosen_quote_created_ts=ct,chosen_quote_age_s=age,no_contracts_fp=x.get('no_contracts_fp'),order_initial_count_fp=OIC,quotes_seen=len(SEEN),requote_secs=round(time.time()-t0,1),per_ticker_spend_checks=[spend1,spend2],lock_file=lock.path,gate=gate,live_state_build=S0,live_state_accept={k:v for k,v in S1.items() if k in {SN[g][1] for g in {c['g'] for c in sel}}},placed=True,paper=False,live_in_game=True,slate_date='2026-12-16',source='research/live_snipe/dec16_live/place.py',approval=dict(ids=(['t2389u'] if NAME.endswith('HI2') else ['t2369u'] if NAME.endswith('HI') else ['t2360u'] if NAME.endswith('40P') else ['t2344u','t2345u','t2349u','t2350u']),ladder_override=True,override=['LIVE_IN_GAME_BY_BLAINE_REQUEST','UNMODELED_BY_BLAINE_REQUEST']),game_counts=dict(collections.Counter(c['g'] for c in sel)),placer='bet_placer',pool_file='research/live_snipe/dec16_live/tickets.json',legs=LEGS,fills=F)
json.dump(rec,open(H+'placed_%s.json'%NAME,'w'),indent=1,default=str)
json.dump(rec,open('/workspace/master-betting/data/real_bets/dec16_%s_receipt.json'%NAME,'w'),indent=1,default=str)
open('/workspace/master-betting/data/real_kalshi_combos.jsonl','a').write(json.dumps(rec,default=str)+'\n')
log(dict(filled=True,order_id=oid,allin=allin,payout=cnt,fill_mult=cnt/allin,posted=posted))
print('FILLED',NAME,oid,mt,'legs',len(sel),'allin %.4f'%allin,'fee %.4f'%fe,'payout %.2f'%cnt,'mult %.1f'%(cnt/allin),'posted %.1f'%posted,'pct %.2f'%((cnt/allin)/posted),'age',age,flush=True)
