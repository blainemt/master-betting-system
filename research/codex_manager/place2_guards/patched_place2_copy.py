"""Dec 2 forced-attempt placer. usage: place.py [--wait SECS] TAG1 [TAG2..]  (variants of ONE ticket; places at most one).
Rechecks every leg right before accept: game pregame, ESPN NBA/NHL injuries, official PDF, newest raw snapshot, forecast fresh (check_leg_prechecks: stale/late-scratch/90-min/p>=0.999). OWN RFQs only; quote age<85s; >=40% of posted; all-in>=1.00 incl 5-tick buffer; cal EV>=0.40."""
import json,time,sys,re,math,urllib.request,subprocess,glob,os
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/tmp')
sys.path.insert(0,os.path.join('/workspace/master-betting','research/codex_manager/place2_guards'))
from place2_guards import new_out_drop, reject_yes_ge_95c, enforce_min_quote
import kq
from research.live_snipe.preplacement_check import kalshi_taker_fee
from scripts.place_combo import check_leg_prechecks, load_forecast_injuries, append_combo_row
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); ET=ZoneInfo('America/New_York'); uid='<redacted>'; SELF='<redacted>'; EVMIN=float(os.environ.get('EVMIN','0.40')); SHR=0.9756
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
args=sys.argv[1:]; WAIT=0
import glob as _g
if args and args[0]=='--wait': WAIT=int(args[1]); args=args[2:]
tags=args; R=json.load(open(sys.argv[0].replace('place2.py','rfqs.json') if False else 'rfqs.json'))
for _t in tags:
    if _g.glob(f'accepted_{_t[:-1]}*.lock') or _g.glob(f'placed_{_t[:-1]}*.json'):
        print('GUARD: a ticket for base',_t[:-1],'was already accepted/placed; refusing to run'); sys.exit(9)
def now(): return datetime.now(PT).isoformat(timespec='seconds')
def bal():
    for i in range(5):
        s,b=kq.req('GET',P+'/portfolio/balance')
        if 'balance_breakdown' in b: return {x['exchange_index']:float(x['balance']) for x in b['balance_breakdown']}
        time.sleep(2)
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
FX={'NY':'NYK','UTAH':'UTA','GS':'GSW','SJ':'SJS','NJ':'NJD','SA':'SAS','NO':'NOP','WSH':'WAS'}
def recheck(r):
    """returns (bad list, evidence dict)"""
    bad=[]; te=now()
    ST={}
    nowu=datetime.now(timezone.utc)
    for sp,lg in (('basketball/nba','nba'),('hockey/nhl','nhl')):
        for e in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates=20261202')['events']:
            c=e['competitions'][0]; t={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}; a,h=t['away'],t['home']
            code=(FX.get(a,a)+FX.get(h,h)) if lg=='nba' else a+('UTA' if h=='UTAH' else h)
            tip=datetime.fromisoformat(e['date'].replace('Z','+00:00'))
            ST[(lg,code)]=e['status']['type']['state']=='pre' and tip>nowu-timedelta(minutes=25)
    CB={}
    try:
        for e in J('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates=20261202&groups=50&limit=400')['events']:
            tip=datetime.fromisoformat(e['date'].replace('Z','+00:00')); CB[str(e['id'])]=e['status']['type']['state']=='pre' and tip>nowu-timedelta(minutes=25)
    except Exception as ex: bad.append(('ESPN NCAAM scoreboard',str(ex)))
    fresh_ok=True
    try:
        EN=J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries'); EHN=J('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries')
        if not isinstance(EN.get('injuries'),list) or not isinstance(EHN.get('injuries'),list): raise ValueError('invalid ESPN injuries')
    except Exception as ex:
        bad.append(('injury feeds',str(ex))); EN={'injuries':[]}; EHN={'injuries':[]}; fresh_ok=False
    EI={norm(x['athlete']['displayName']):x.get('status') for t in EN.get('injuries',[]) for x in t.get('injuries',[])}
    EH={norm(x['athlete']['displayName']):x.get('status') for t in EHN.get('injuries',[]) for x in t.get('injuries',[])}
    rep=None; REP={}
    t0=datetime.now(ET).replace(second=0,microsecond=0); t0-=timedelta(minutes=t0.minute%15)
    for i in range(0,40):
        s=(t0-timedelta(minutes=15*i)).strftime('%I_%M%p')
        try:
            d=urllib.request.urlopen(urllib.request.Request(f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-02_{s}.pdf',headers={'User-Agent':'Mozilla/5.0'}),timeout=20).read(); open('rep_now.pdf','wb').write(d); rep=s; break
        except Exception: continue
    if rep is None: bad.append(('official NBA PDF','not found')); 
    else:
        subprocess.run(['pdftotext','-layout','rep_now.pdf','rep_now.txt'])
        for ln in open('rep_now.txt'):
            for m in re.finditer(r"([A-Z][A-Za-z'\.\- ]+?), ([A-Z][A-Za-z'\.\-]+(?: [A-Z][A-Za-z'\.\-]+)?)\s{2,}(Out|Questionable|Doubtful|Probable|Available)",ln):
                last=re.split(r'\s{2,}',m.group(1))[-1].strip(); REP[norm(m.group(2)+' '+last)]=m.group(3)
    try:
        snaps=sorted(glob.glob('/workspace/master-betting/data/raw/nba_v2/injuries/2026-12-02_T*.json'),key=os.path.getmtime); SN=json.load(open(snaps[-1]))
        SNS={norm(x['athlete']['displayName']):x.get('status') for t in SN['injuries'] for x in t.get('injuries',[])}
    except Exception as ex:
        bad.append(('injury snapshot',str(ex))); snaps=['unavailable']; SNS={}; fresh_ok=False
    FP='/workspace/master-betting/data/predictions/nba_2026-12-02.json'; F=json.load(open(FP)); info=load_forecast_injuries(F)
    VN={}
    for v in F['players'].values(): VN.setdefault(norm(v['display']),[]).append(v)
    # fresh_out: team abbr -> names Out in ESPN NBA, official PDF, newest snapshot
    team_of={n:v[0]['team'] for n,v in VN.items()}
    fresh={}
    for n in {n for n,s in EI.items() if s=='Out'}|{n for n,s in REP.items() if s=='Out'}|{n for n,s in SNS.items() if s=='Out'}:
        if n in team_of: fresh.setdefault(team_of[n],[]).append(VN[n][0]['display'])
    # Include team-labelled ESPN reports for both sports, including players absent from the forecast.
    for feed in (EN,EHN):
        for t in feed['injuries']:
            team=t.get('team',{}).get('abbreviation')
            for x in t.get('injuries',[]):
                name=x.get('athlete',{}).get('displayName','')
                team_key=team or team_of.get(norm(name))
                if x.get('status')=='Out':
                    if not team_key or not name: fresh_ok=False
                    else: fresh.setdefault(team_key,[]).append(name)
    # starters proxy: top-8 projected minutes per team among non-Out, plus every forecast-Out player (so stale check covers all)
    ts={}
    for v in F['players'].values():
        ts.setdefault(v['team'],[]).append(v)
    team_starters={}
    for t,vs in ts.items():
        act=sorted([v for v in vs if (v.get('injury_effective_status') or v.get('injury_status'))!='Out'],key=lambda v:-(v.get('projected_minutes') or 0))[:8]
        team_starters[t]=[v['display'] for v in act]+[v['display'] for v in vs if (v.get('injury_effective_status') or v.get('injury_status'))=='Out']
    rot_out_other={t:[n for n in names if n not in [norm(x) for x in []]] for t,names in fresh.items()}
    for l in r['legs']:
        G=(l['sport'],l['game'])
        if l['sport']=='cbb':
            if not CB.get(str(l['game'])): bad.append((l['leg'],'cbb game not pregame'))
            l['injury_at_entry']='NCAAB: no injury feed in model; ESPN game state pre'; continue
        if not ST.get(G): bad.append((l['leg'],'game not pregame/too close to tip'))
        if l['sport']=='nba':
            n=norm(l['leg']); rs=REP.get(n,'not listed'); es=EI.get(n,'not listed'); ss=SNS.get(n,'not listed')
            vs=[v for v in VN.get(n,[]) if v['team']==l['team']]
            l['injury_at_entry']=f'official NBA PDF {rep} ET: {rs}; ESPN NBA {te}: {es}; snapshot {os.path.basename(snaps[-1])}: {ss}; forecast eff {vs[0].get("injury_effective_status") if vs else None}'
            if rs not in('not listed','Available') or es not in('not listed','Active') or ss not in('not listed','Active'): bad.append((l['leg'],rs,es,ss))
            if len(vs)!=1: bad.append((l['leg'],'not in forecast')); continue
            v=vs[0]
            if v.get('injury_effective_status') not in('Not listed','Available',None): bad.append((l['leg'],'forecast status',v.get('injury_effective_status')))
            l['inj_age_min_at_tip']=v.get('injury_age_min_at_tip'); l['fc_injury_fetched_at']=v.get('injury_fetched_at')
            leg=dict(ticker=l['ticker'],team=l['team'],player=l['leg'],tip=l['tip'],model_p=l['model_p'],cal_p=l['cal_p'])
            ff,w=check_leg_prechecks([leg],live=True,forecast_out=info['forecast_out'],fresh_out=fresh,team_starters=team_starters,forecast_fetched_at=v.get('injury_fetched_at'),log_refusals=False)
            if ff: bad.append((l['leg'],[x['reason'] for x in ff]))
        else:
            es=EH.get(norm(l['leg']),'not listed'); l['injury_at_entry']=f'ESPN NHL injuries {te}: {es}; no official NHL feed; goalie/lineup not independently confirmed'
            if es not in('not listed','Active'): bad.append((l['leg'],es))
            if l['model_p']>=0.999: bad.append((l['leg'],'p>=0.999'))
    # market still active
    s,j=kq.req('GET',P+'/markets?limit=200&tickers='+','.join(l['ticker'] for l in r['legs']))
    A={m['ticker']:m for m in j['markets']}
    for l in r['legs']:
        m=A.get(l['ticker'])
        if not m or m['status']!='active': bad.append((l['leg'],'market not active'))
        else: l['ask_at_place']=float(m['yes_ask_dollars']); l['bid_at_place']=float(m['yes_bid_dollars'] or 0)
    _, rejected=reject_yes_ge_95c(r['legs'])
    _, dropped=new_out_drop(r['legs'],fresh if fresh_ok else None,info['forecast_out'],fresh_ok=fresh_ok)
    bad.extend((x['leg']['leg'],x['reason']) for x in rejected+dropped)
    return bad,dict(rep=rep,te=te,snap=os.path.basename(snaps[-1]),fc_fetched_at=F.get('fetched_at'),guard_fresh=fresh,guard_baseline=info['forecast_out'],guard_fresh_ok=fresh_ok)
def quotes(rid):
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rid}&limit=100')
    return [x for x in q.get('quotes') or [] if x.get('rfq_id')==rid and x.get('status')=='open' and not str(x.get('creator_id','')).startswith(SELF) and x.get('no_bid_dollars') is not None and 0<1-float(x['no_bid_dollars'])<1]
def cands(b1):
    out=[]
    for tag in tags:
        r=R[tag]
        for x in quotes(r['rfq']):
            age=(datetime.now(timezone.utc)-datetime.fromisoformat(x['created_ts'].replace('Z','+00:00'))).total_seconds()
            y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp']); allin=n*y+kalshi_taker_fee(y,n)
            tick=0.0001 if y<0.1 else 0.001; y5=max(y-int(os.environ.get('TICKBUF','1'))*tick,tick); allin5=n*y5+kalshi_taker_fee(y5,n)
            pct=(1/y)/r['posted_mult']; ev=r['cal_joint']*n/allin; why=[]
            if age>=60: why.append('age %d'%age)
            quote_ok, quote_reasons, _ = enforce_min_quote({'pct':pct},os.environ.get('MINPCT'))
            if not quote_ok: why.extend(quote_reasons)
            if allin<1.0: why.append('allin<1')
            if allin5<1.0: why.append('allin5<1')
            if 1/y<float(os.environ.get('MINQ','0')): why.append('quote mult<MINQ')
            if ev<EVMIN: why.append(f'EV {ev:.3f}')
            if b1[1]<allin+0.05: why.append('cash short')
            out.append(dict(tag=tag,x=x,age=age,y=y,n=n,allin=allin,allin5=allin5,pct=pct,ev=ev,why=why))
    return out
b1=bal(); t_end=time.time()+WAIT; ok=[]
while True:
    cs=cands(b1); ok=[c for c in cs if not c['why']]
    print(now(),'cands',len(cs),'ok',len(ok),[(c['tag'],round(c['age']),round(1/c['y'],1),round(c['pct'],2),round(c['ev'],3),c['why']) for c in sorted(cs,key=lambda c:-c['ev'])[:3]],flush=True)
    if ok or time.time()>t_end: break
    time.sleep(8)
if not ok:
    open(LOG,'a').write(json.dumps(dict(ts_pt=now(),source='dec02_hp_forced',event='skip',tags=tags,best=[{k:v for k,v in c.items() if k!='x'} for c in sorted(cs,key=lambda c:-c['ev'])[:3]]),default=str)+'\n'); sys.exit(1)
c=max(ok,key=lambda c:c['ev']); tag=c['tag']; r=R[tag]
bad,ev=recheck(r)
_, rejected=reject_yes_ge_95c(r['legs'])
_, dropped=new_out_drop(r['legs'],ev['guard_fresh'] if ev['guard_fresh_ok'] else None,ev['guard_baseline'],fresh_ok=ev['guard_fresh_ok'])
bad.extend((x['leg']['leg'],x['reason']) for x in rejected+dropped)
if bad:
    print(tag,'RECHECK BAD',bad); r['bad']=bad
    _nm={b[0] for b in bad}
    with open('bad_teams.txt','a') as _f:
        for _l in r['legs']:
            if _l['leg'] in _nm and _l['sport']=='nba': _f.write(_l['team']+'\n')
    json.dump(R,open('rfqs.json','w'),default=str); sys.exit(2)
# re-select freshest candidate after recheck
cs=cands(b1); ok=[z for z in cs if z['tag']==tag and not z['why'] or (z['tag']==tag and z['why']==['age %d'%z['age']] and z['age']<85)]
ok=[z for z in cs if z['tag']==tag and z['age']<85 and all(not w.startswith(('pct','allin','EV','cash','quote mult<MINQ')) for w in z['why'])]
if not ok: print('no fresh quote after recheck'); sys.exit(3)
c=max(ok,key=lambda z:z['ev']); x=c['x']; y=c['y']
rec={k:v for k,v in r.items()}; rec.update(ts_pt=now(),source='dec02_hp_forced',ticker=r['mve'],label='forced attempt/high-payout',chosen_quote={k:v for k,v in x.items() if k!='creator_id'},quote_age_s=round(c['age']),pct_of_posted_quote=round(c['pct'],4),cal_EV_quote=round(c['ev'],3),est_allin=round(c['allin'],4),est_allin_5ticks_better=round(c['allin5'],4),recheck=ev)
# Re-pull both ESPN feeds immediately before accepting the fixed combo.
try:
    feeds=[J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries'),J('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries')]
    fresh2={team:list(names) for team,names in ev['guard_fresh'].items()}
    for feed in feeds:
        if not isinstance(feed.get('injuries'),list): raise ValueError('invalid ESPN injuries')
        for t in feed['injuries']:
            team=t.get('team',{}).get('abbreviation')
            for injury in t.get('injuries',[]):
                if injury.get('status')=='Out':
                    if not team: raise ValueError('Out entry missing team')
                    fresh2.setdefault(team,[]).append(injury['athlete']['displayName'])
    _, dropped=new_out_drop(r['legs'],fresh2,ev['guard_baseline'],fresh_ok=True)
except Exception as ex:
    print('FINAL INJURY RECHECK FAILED',str(ex)); sys.exit(4)
_, rejected=reject_yes_ge_95c(r['legs'])
if dropped or rejected:
    print('FINAL GUARD BAD',[(v['leg']['leg'],v['reason']) for v in dropped+rejected]); sys.exit(4)
st,resp=kq.req('PUT',P+f"/communications/rfqs/{r['rfq']}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',tag,st,resp,flush=True)
if st in(200,201,204): open(f'accepted_{tag}.lock','w').write(now())
F=[]
for i in range(12):
    time.sleep(3); s,f=kq.req('GET',P+f"/portfolio/fills?ticker={r['mve']}&limit=50")
    F=[z for z in f.get('fills') or [] if z.get('market_ticker')==r['mve']]
    if F: break
if not F:
    print(tag,'NO FILL SEEN'); rec.update(placed=False,accept=(st,resp)); open(LOG,'a').write(json.dumps(dict(rec,event='accept_nofill'),default=str)+'\n'); sys.exit(1)
oid=F[0]['order_id']; s,f2=kq.req('GET',P+f"/portfolio/fills?order_id={oid}&limit=50"); F2=[z for z in f2.get('fills') or [] if z.get('order_id')==oid] or F
cnt=sum(float(z['count_fp']) for z in F2); cost=sum(float(z['count_fp'])*float(z['yes_price_dollars']) for z in F2); fe=sum(float(z['fee_cost']) for z in F2)
s,o=kq.req('GET',P+f"/portfolio/orders/{oid}"); b2=bal(); yp=cost/cnt; allin=cost+fe
rec.update(placed=True,event='accept_fill',order_id=oid,fills=F2,order=o.get('order'),contracts=cnt,fill_yes_price=round(yp,6),fee=fe,cost=round(cost,4),stake_allin=round(allin,4),payout_if_win=cnt,
  filled_allin_mult=round(cnt/allin,2),payout_multiple_allin=round(cnt/allin,2),filled_pct_of_posted=round((1/yp)/r['posted_mult'],4),cal_EV_filled=round(r['cal_joint']*cnt/allin,3),hist_offset_EV=round(r.get('hist_joint',r['cal_joint'])*cnt/allin,3),raw_joint_EV=round(r.get('raw_joint',r['model_joint'])*cnt/allin,3),
  shrink_per_leg_assumed=SHR,shrunk_EV=round(r['cal_joint']*cnt/allin*SHR**r['n_legs'],3),EV_model_p_at_fill=round(r['model_joint']*cnt/allin,3),model_joint_p=r['model_joint'],cal_joint_p=r['cal_joint'],
  EV_note='cal EV and shrunk EV < 1.0 -> forced attempt at Blaine Dec 2 1:49 PM PT explicit request (50x/100x/250x/500x+ $1 parlays)',cash_before=b1,cash_after=b2)
print('FILLED',tag,{k:rec[k] for k in('order_id','contracts','fill_yes_price','fee','stake_allin','filled_allin_mult','filled_pct_of_posted','cal_EV_filled','shrunk_EV','cash_after')},flush=True)
open(LOG,'a').write(json.dumps(rec,default=str)+'\n'); json.dump(rec,open(f'placed_{tag}.json','w'),indent=1,default=str)
try: append_combo_row(rec,ticket_id=tag,placer='research/live_snipe/dec02_hp/place.py')
except Exception as e: print('append fail',e)
