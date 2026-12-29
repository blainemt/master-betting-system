"""Dec 2 forced-attempt placer. usage: place.py [--wait SECS] TAG1 [TAG2..]  (variants of ONE ticket; places at most one).
Rechecks every leg right before accept: game pregame, ESPN NBA/NHL injuries, official PDF, newest raw snapshot, forecast fresh (check_leg_prechecks: stale/late-scratch/90-min/p>=0.999). OWN RFQs only; quote age<85s; >=40% of posted; all-in>=1.00 incl 5-tick buffer; cal EV>=0.40. Same-day overlap cap (OVERLAP_THRESH=0.5 of the smaller ticket, OVERLAP_CAP_OK=1 to override) unless the fill earns cell credit; effective_n_bets and max_tickets_per_game (log only) written on every accept; pct_of_posted = all-in/posted on every fill. Waived 40% floor posts at 1.0-1.4x the cell target (WAIVED_POSTED_LO/HI, WAIVED_POSTED_OK=1 to override)."""
import json,time,sys,re,math,urllib.request,subprocess,glob,os
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/tmp')
import kq
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import guards
from research.live_snipe.preplacement_check import kalshi_taker_fee
from scripts.place_combo import check_leg_prechecks, load_forecast_injuries, append_combo_row
from research.risk.overlap import flags as overlap_flags, load_filled_same_day, overlap_refusal, effective_n_bets as _effective_n_bets, max_tickets_per_game as _max_tickets_per_game, pct_of_posted as _pct_of_posted, waived_posted_check, earns_cell_credit
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); ET=ZoneInfo('America/New_York'); uid='<redacted>'; SELF='<redacted>'; EVMIN=float(os.environ.get('EVMIN','0.40')); SHR=0.9756
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
args=sys.argv[1:]; WAIT=0
import glob as _g
if args and args[0]=='--wait': WAIT=int(args[1]); args=args[2:]
try: POL=guards.quote_policy(os.environ,WAIT)
except guards.GuardError as _e:
    print('GUARD quote floor:',_e); sys.exit(5)
SEEN=set(); T0=time.time(); OV=overlap_flags()
def _filled_today(exclude_tag=None):
    return load_filled_same_day(slate_date=datetime.now(ET).strftime('%Y-%m-%d'), placed_dir=os.path.dirname(os.path.abspath(__file__)), exclude_tag=exclude_tag)
tags=args; R=json.load(open(sys.argv[0].replace('place2.py','rfqs.json') if False else 'rfqs.json'))

# Market Scout sweep 16 (Dec 8 3:07 PM): log every RFQ round's quotes, accepted or not, to rfq_quotes.jsonl (logging only).
import atexit as _ax
LASTCS=[]
def _log_rfq_quotes():
    try:
        from datetime import datetime as _dt; from zoneinfo import ZoneInfo as _Z
        for _t in tags:
            _r=R.get(_t) or {}; _L=_r.get('legs') or []
            _mine=[c for c in LASTCS if c['tag']==_t]; _b=max(_mine,key=lambda c:1/c['y']) if _mine else None
            _acc=os.path.exists(f'placed_{_t}.json')
            _ok=[c for c in _mine if not c['why']]
            _reason=('accepted' if _acc else ('no quotes' if not _mine else ('all quotes refused: '+'; '.join(sorted({w for c in _mine for w in c['why']}))[:400] if not _ok else 'acceptable quote not accepted (guard/recheck/timeout; see place log)')))
            _asks=[float(l.get('side_ask') or l.get('ask')) for l in _L]
            open('rfq_quotes.jsonl','a').write(json.dumps(dict(ts=_dt.now(_Z('America/Los_Angeles')).isoformat(timespec='seconds'),tag=_t,rfq_id=_r.get('rfq'),mve=_r.get('mve'),
                legs=[dict(ticker=l.get('ticker'),side=l.get('side'),side_ask=float(l.get('side_ask') or l.get('ask')),blend_p=l.get('blend_p')) for l in _L],
                ask_product=math.prod(_asks) if _asks else None,posted_mult=_r.get('posted_mult'),n_quotes=len(_mine),
                best_quote=(dict(yes_price=_b['y'],implied_mult=round(1/_b['y'],2),contracts=_b['n'],allin=round(_b['allin'],4),allin_mult=round(_b['n']/_b['allin'],2),fee=round(_b['allin']-_b['n']*_b['y'],6),pct_of_posted=round(_b['pct'],4),why=_b['why']) if _b else None),
                all_quotes=[dict(implied_mult=round(1/c['y'],2),pct_of_posted=round(c['pct'],4),why=c['why']) for c in sorted(_mine,key=lambda c:-1/c['y'])],
                accepted=_acc,reason=_reason),default=str)+'\n')
    except Exception as _e: print('rfq_quotes log error',_e)
_ax.register(_log_rfq_quotes)
for _t in tags:
    if _g.glob(f'accepted_{_t[:-1]}*.lock') or _g.glob(f'placed_{_t[:-1]}*.json'):
        print('GUARD: a ticket for base',_t[:-1],'was already accepted/placed; refusing to run'); sys.exit(9)
_AP=os.path.join(os.path.dirname(os.path.abspath(__file__)),'ACTIVE_PLACER.txt')
if os.path.exists(_AP):
    _own=[x.split('=',1)[1].strip() for x in open(_AP) if x.startswith('OWNER=')]
    if _own and os.environ.get('PLACER_ID')!=_own[0]:
        print('GUARD single placer: ACTIVE_PLACER.txt owner is',_own[0],'and PLACER_ID is',os.environ.get('PLACER_ID'),'-> refusing'); sys.exit(13)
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
        for e in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates=20261208')['events']:
            c=e['competitions'][0]; t={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}; a,h=t['away'],t['home']
            code=(FX.get(a,a)+FX.get(h,h)) if lg=='nba' else a+('UTA' if h=='UTAH' else h)
            tip=datetime.fromisoformat(e['date'].replace('Z','+00:00'))
            ST[(lg,code)]=e['status']['type']['state']=='pre' and tip>nowu-timedelta(minutes=25)
    CB={}
    try:
        for e in J('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates=20261208&groups=50&limit=400')['events']:
            tip=datetime.fromisoformat(e['date'].replace('Z','+00:00')); CB[str(e['id'])]=e['status']['type']['state']=='pre' and tip>nowu-timedelta(minutes=25)
    except Exception as ex: bad.append(('ESPN NCAAM scoreboard',str(ex)))
    EN=J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries'); EHN=J('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries')
    EI={norm(x['athlete']['displayName']):x.get('status') for t in EN.get('injuries',[]) for x in t.get('injuries',[])}
    EH={norm(x['athlete']['displayName']):x.get('status') for t in EHN.get('injuries',[]) for x in t.get('injuries',[])}
    rep=None; REP={}
    t0=datetime.now(ET).replace(second=0,microsecond=0); t0-=timedelta(minutes=t0.minute%15)
    for i in range(0,40):
        s=(t0-timedelta(minutes=15*i)).strftime('%I_%M%p')
        try:
            d=urllib.request.urlopen(urllib.request.Request(f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-08_{s}.pdf',headers={'User-Agent':'Mozilla/5.0'}),timeout=20).read(); open('rep_now.pdf','wb').write(d); rep=s; break
        except Exception: continue
    if rep is None: bad.append(('official NBA PDF','not found')); 
    else:
        subprocess.run(['pdftotext','-layout','rep_now.pdf','rep_now.txt'])
        for ln in open('rep_now.txt'):
            for m in re.finditer(r"([A-Z][A-Za-z'\.\- ]+?), ([A-Z][A-Za-z'\.\-]+(?: [A-Z][A-Za-z'\.\-]+)?)\s{2,}(Out|Questionable|Doubtful|Probable|Available)",ln):
                last=re.split(r'\s{2,}',m.group(1))[-1].strip(); REP[norm(m.group(2)+' '+last)]=m.group(3)
    snaps=sorted(glob.glob('/workspace/master-betting/data/raw/nba_v2/injuries/2026-12-08_T*.json'),key=os.path.getmtime); SN=json.load(open(snaps[-1]))
    SNS={norm(x['athlete']['displayName']):x.get('status') for t in SN['injuries'] for x in t.get('injuries',[])}
    FP='/workspace/master-betting/data/predictions/nba_2026-12-08.json'; F=json.load(open(FP)); info=load_forecast_injuries(F)
    VN={}
    for v in F['players'].values(): VN.setdefault(norm(v['display']),[]).append(v)
    # fresh_out: team abbr -> names Out in ESPN NBA, official PDF, newest snapshot
    team_of={n:v[0]['team'] for n,v in VN.items()}
    fresh={}
    for n in {n for n,s in EI.items() if s=='Out'}|{n for n,s in REP.items() if s=='Out'}|{n for n,s in SNS.items() if s=='Out'}:
        if n in team_of: fresh.setdefault(team_of[n],[]).append(VN[n][0]['display'])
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
            ff,w=check_leg_prechecks([leg],live=True,forecast_out=info['forecast_out'],fresh_out=fresh,team_starters=team_starters,forecast_fetched_at=v.get('injury_fetched_at'),log_refusals=False,**({'max_forecast_age_s':1e9} if os.environ.get('BINDING_FRESH_PULL')=='1' else {}))
            if os.environ.get('BINDING_FRESH_PULL')=='1': l['injury_binding_check']=f'forecast injury age at tip {l.get("inj_age_min_at_tip")} min (>90, T-75 rerun not yet run): binding check = fresh official NBA PDF {rep} ET + ESPN pulled {te} PT within 2 min of accept'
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
        else:
            l['ask_at_place']=float(m['yes_ask_dollars']); l['bid_at_place']=float(m['yes_bid_dollars'] or 0)  # YES prices (legacy meaning)
            l['yes_ask_at_place']=l['ask_at_place']; l['yes_bid_at_place']=l['bid_at_place']
            _no=(l.get('side','yes')=='no')
            l['side_ask']=float((m.get('no_ask_dollars') if _no else m.get('yes_ask_dollars')) or 0); l['side_bid']=float((m.get('no_bid_dollars') if _no else m.get('yes_bid_dollars')) or 0); l['side_spread']=round(l['side_ask']-l['side_bid'],4)
    return bad,dict(rep=rep,te=te,snap=os.path.basename(snaps[-1]),fc_fetched_at=F.get('fetched_at'))
def _meta_guard(r):
    """Dec 3 floor-test scoring fields (Strategy Lab Exp151): refuse to accept without them."""
    mf=r.get('model_floor'); tm=r.get('target_multiple')
    if mf is None and os.environ.get('MODEL_FLOOR'): r['model_floor']=mf=float(os.environ['MODEL_FLOOR'])
    if tm is None and os.environ.get('TARGET_MULT'): r['target_multiple']=tm=int(os.environ['TARGET_MULT'])
    r.setdefault('slate_date',datetime.now(PT).strftime('%Y-%m-%d')); r.setdefault('paper',False)
    if mf is None or round(float(mf),2) not in (0.50,0.70,0.75,0.80,0.85) or tm not in (25,50,100,250,500,750,1000):
        print('GUARD meta: model_floor in {0.70,0.75,0.80,0.85} and target_multiple in {50,100,250,500,750,1000} required (set MODEL_FLOOR/TARGET_MULT or build4 fields) ->',mf,tm,'-> refusing accept'); sys.exit(10)
    for l in r['legs']:
        if l.get('side_ask') is None or float(l['side_ask'])<=0: print('GUARD meta: leg missing side_ask',l.get('ticker')); sys.exit(10)
    r.setdefault('floor_rule','cal_ge_floor')
    # Blindspots 2026-12-08 (Bd): NHL points NO at ask>=0.90 is priced at ask-0.105 and cannot clear an 80% floor. Hard refusal, no env override.
    for l in r['legs']:
        if 'KXNHLPTS' in str(l.get('ticker')) and l.get('side')=='no' and max(float(l.get('side_ask') or 0),float(l.get('ask') or 0))>=0.90:
            print('GUARD NHL NO >=0.90:',l.get('ticker'),l.get('side_ask'),'-> refusing accept'); sys.exit(11)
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
            SEEN.add(x.get('id')); why+=guards.quote_ok(1/y,r['posted_mult'],POL)
            _tm=r.get('target_multiple')
            if os.environ.get('MINALLIN') and (n/allin)<float(os.environ['MINALLIN']): why.append('allin_mult %.1f<MINALLIN %s (Blaine 4:39)'%(n/allin,os.environ['MINALLIN']))
            if _tm and (n/allin)<0.70*float(_tm) and os.environ.get('UNDER_TARGET_OK')!='1': why.append('allin_mult %.1f<70%% of target %s'%(n/allin,_tm))   # Blaine 12/3 3:50 PM: UNDER_TARGET_OK=1 allows an honestly-labeled under_target fill (no cell credit)   # Blaine 12/3 1:26 PM: GCa filled 31x on a 50x cell; hard, not env-overridable
            if not OV['overlap_cap_ok']:
                _ok,_w,_=overlap_refusal(r['legs'], _filled_today(exclude_tag=tag), thresh=OV['overlap_thresh'], earns_cell_credit=(False if os.environ.get('OVERLAP_ALL','1')=='1' else earns_cell_credit(n/allin,_tm)))
                if not _ok: why.append(_w)
            if POL['lowered'] and not OV['waived_posted_ok']:
                _ok,_w=waived_posted_check(r.get('posted_mult'), r.get('target_multiple'), True, lo=OV['waived_posted_lo'], hi=OV['waived_posted_hi'])
                if not _ok: why.append(_w)
            if allin<1.0: why.append('allin<1')
            if allin5<1.0: why.append('allin5<1')
            if ev<EVMIN: why.append(f'EV {ev:.3f}')
            if b1[1]<allin+0.05: why.append('cash short')
            out.append(dict(tag=tag,x=x,age=age,y=y,n=n,allin=allin,allin5=allin5,pct=pct,ev=ev,why=why))
    return out
b1=bal(); t_end=time.time()+WAIT; ok=[]
while True:
    cs=cands(b1); ok=[c for c in cs if not c['why']]; LASTCS[:]=cs
    print(now(),'cands',len(cs),'ok',len(ok),[(c['tag'],round(c['age']),round(1/c['y'],1),round(c['pct'],2),round(c['ev'],3),c['why']) for c in sorted(cs,key=lambda c:-c['ev'])[:3]],flush=True)
    if guards.ready_to_accept(time.time()-T0,SEEN,len(ok),POL) and time.time()-T0>=float(os.environ.get('SHOP_S','0')): break
    if time.time()>t_end:
        if POL['lowered'] and ok: print('GUARD: lowered MINPCT needs >=%ds shop and >=%d distinct quotes; had %d quotes -> refusing'%(POL['shop_wait'],POL['min_quotes'],len(SEEN))); ok=[]
        break
    time.sleep(8)
if not ok:
    open(LOG,'a').write(json.dumps(dict(ts_pt=now(),source='dec08_hp',event='skip',tags=tags,best=[{k:v for k,v in c.items() if k!='x'} for c in sorted(cs,key=lambda c:-c['ev'])[:3]]),default=str)+'\n'); sys.exit(1)
c=max(ok,key=lambda c:(1/c['y'],c['ev'])) if POL['lowered'] else max(ok,key=lambda c:c['ev']); tag=c['tag']; r=R[tag]
bad,ev=recheck(r)
if bad:
    print(tag,'RECHECK BAD',bad); r['bad']=bad
    _nm={b[0] for b in bad}
    with open('bad_teams.txt','a') as _f:
        for _l in r['legs']:
            if _l['leg'] in _nm and _l['sport']=='nba': _f.write(_l['team']+'\n')
    json.dump(R,open('rfqs.json','w'),default=str); sys.exit(2)
# re-select freshest candidate after recheck
cs=cands(b1); ok=[z for z in cs if z['tag']==tag and not z['why'] or (z['tag']==tag and z['why']==['age %d'%z['age']] and z['age']<85)]
ok=[z for z in cs if z['tag']==tag and z['age']<85 and all(not w.startswith(('pct','allin','EV','cash','overlap','posted')) for w in z['why'])]
if not ok: print('no fresh quote after recheck'); sys.exit(3)
# ---- guards (injury pull, price, duplicate leg set) right before accept ----
def _team_of():
    t={}
    for fp in ('/workspace/master-betting/data/predictions/nba_2026-12-08.json','/workspace/master-betting/data/predictions/nhl_2026-12-08.json'):
        try:
            for v in json.load(open(fp))['players'].values(): t[guards.norm(v['display'])]=('nba:' if '/nba_' in fp else 'nhl:')+str(v['team'])
        except Exception: pass
    return t
def _pdf_status():
    return {n:s for n,s in REP_LAST.items()} if 'REP_LAST' in globals() else {}
def _guard_before_accept(r):
    try:
        pull=guards.fetch_injuries(J,pdf_status=None); guards.assert_pull_fresh(pull)
    except guards.GuardError as e: print('GUARD injury pull:',e,'-> refusing accept'); sys.exit(6)
    try: base=r.get('inj_base') or guards.snapshot_status(json.load(open('/workspace/master-betting/data/raw/nba_v2/injuries/'+json.load(open('pool.json'))['snap'])))
    except Exception as e: print('GUARD cannot load injury base snapshot:',e); sys.exit(6)
    kept,dropped=guards.injury_guard(r['legs'],base,pull['status'],_team_of())
    if dropped: print('GUARD injury: new flags since snapshot ->',dropped,'-> refusing accept'); r['guard_injury_dropped']=dropped; json.dump(R,open('rfqs.json','w'),default=str); sys.exit(6)
    for l in r['legs']:
        l.setdefault('ask',l.get('live_ask')); ok_,why=guards.price_ok(l)
        if not ok_: print('GUARD price:',l.get('ticker'),why,'-> refusing accept'); sys.exit(7)
    try: guards.dup_check(r['legs'],exclude_tag=r['tag'])
    except guards.DuplicateLegSet as e: print('GUARD',e); sys.exit(8)
    return pull
c=max(ok,key=lambda z:(1/z['y'],z['ev'])) if POL['lowered'] else max(ok,key=lambda z:z['ev']); x=c['x']; y=c['y']
_PULL=_guard_before_accept(r)
_meta_guard(r)
_FILL=_filled_today(exclude_tag=tag)
_cred=earns_cell_credit(c['n']/c['allin'], r.get('target_multiple'))
if os.environ.get('OVERLAP_ALL','1')=='1': _cred=False   # Dec 4 11:25 Blindspots: overlap cap applies to credited cells too
_ok,_w,_ovd=overlap_refusal(r['legs'], _FILL, thresh=OV['overlap_thresh'], earns_cell_credit=_cred)
if not _ok and not OV['overlap_cap_ok']:
    print('GUARD overlap cap:',_w,'-> refusing accept'); sys.exit(14)
_ok,_w=waived_posted_check(r.get('posted_mult'), r.get('target_multiple'), POL['lowered'], lo=OV['waived_posted_lo'], hi=OV['waived_posted_hi'])
if not _ok and not OV['waived_posted_ok']:
    print('GUARD waived posted:',_w,'-> refusing accept'); sys.exit(15)
_ENB=_effective_n_bets(_FILL+[dict(tag=tag,legs=r['legs'])], thresh=OV['overlap_thresh'])
_MTPG=_max_tickets_per_game(r['legs'], _FILL)
print('effective_n_bets',_ENB,'max_overlap_filled',_ovd.get('shared'),'vs',_ovd.get('other_tag'),'max_tickets_per_game',_MTPG['max_tickets_per_game'],_MTPG['max_tickets_per_game_game'],flush=True)
rec={k:v for k,v in r.items()}; rec.update(ts_pt=now(),source='dec08_hp',ticker=r['mve'],label='forced attempt/high-payout',chosen_quote={k:v for k,v in x.items() if k!='creator_id'},quote_age_s=round(c['age']),pct_of_posted_quote=round(c['pct'],4),cal_EV_quote=round(c['ev'],3),est_allin=round(c['allin'],4),est_allin_5ticks_better=round(c['allin5'],4),recheck=ev)
rec.update(effective_n_bets=_ENB,effective_n_bets_method='risk/cluster_overlap: connected components, overlap > thresh of the smaller ticket\'s legs',max_tickets_per_game=_MTPG['max_tickets_per_game'],max_tickets_per_game_game=_MTPG['max_tickets_per_game_game'],max_overlap_filled=_ovd.get('shared'),overlap_thresh=OV['overlap_thresh'],overlap_vs=_ovd.get('other_tag'))
try: guards.assert_pull_fresh(_PULL)
except guards.GuardError as e: print('GUARD injury pull stale at accept:',e); sys.exit(6)
rec['quote_pct_of_posted_waiver']=('40%%-of-posted accept rule WAIVED for this attempt on Blaine words (4:09 PM PT: get a 750 or 500 one in; 4:03 PM: as high as you can go). MINPCT=%s MINQ=%s'%(os.environ.get('MINPCT'),os.environ.get('MINQ'))) if POL['lowered'] else None
rec['place_env']={k:os.environ.get(k) for k in ('MODEL_FLOOR','TARGET_MULT','NHLMAXASK','CUTS','MAXPG','SORT','FLOOR','TARGET','POSTED','EXGAMES','ONLY','MINPCT','MINQ','EVMIN','TICKBUF','PLACER_ID','OVERLAP_THRESH','OVERLAP_CAP_OK','WAIVED_POSTED_LO','WAIVED_POSTED_HI','WAIVED_POSTED_OK','QUOTE_FLOOR_WAIVED')}
_bnow=bal()
if _bnow is None or sum(_bnow.values())-c['allin']<float(os.environ.get('UNBET_FLOOR','1.0')) or _bnow.get(1,0)<c['allin']+0.02: print('GUARD cash: total',_bnow,'all-in',round(c['allin'],4),'would leave <$1 unbet or shard1 short -> refusing'); sys.exit(12)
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
  filled_allin_mult=round(cnt/allin,2),payout_multiple_allin=round(cnt/allin,2),filled_pct_of_posted=round((1/yp)/r['posted_mult'],4),pct_of_posted=(round(_pct_of_posted(cnt/allin,r.get('posted_mult')),4) if r.get('posted_mult') else None),cal_EV_filled=round(r['cal_joint']*cnt/allin,3),hist_offset_EV=round(r.get('hist_joint',r['cal_joint'])*cnt/allin,3),raw_joint_EV=round(r.get('raw_joint',r['model_joint'])*cnt/allin,3),
  shrink_per_leg_assumed=SHR,shrunk_EV=round(r['cal_joint']*cnt/allin*SHR**r['n_legs'],3),EV_model_p_at_fill=round(r['model_joint']*cnt/allin,3),model_joint_p=r['model_joint'],cal_joint_p=r['cal_joint'],
  EV_note='corrected EV (probability policy joint) < 1.0 -> forced attempt per standing order (best $1 ticket per target)',cash_before=b1,cash_after=b2,
  corrected_EV=round(r['cal_joint']*cnt/allin,4),logged_EV_adj_model=round(r.get('adj_model_joint',0)*cnt/allin,4),EV_at_ask_minus_001=round(r.get('joint_at_ask_minus_001',0)*cnt/allin,4),EV_raw_model=round(r['model_joint']*cnt/allin,4),
  binding_injury_check=os.environ.get('BINDING_FRESH_PULL')=='1',under_target=bool(r.get('target_multiple') and cnt/allin<0.70*float(r['target_multiple'])),pct_of_target=round(cnt/allin/float(r['target_multiple']),4) if r.get('target_multiple') else None,max_legs_note='Kalshi collection size_max=0 (no cap); 101 and 110-leg combos created and quoted in test; Blaine capped this experiment at 100 legs')
print('FILLED',tag,{k:rec[k] for k in('order_id','contracts','fill_yes_price','fee','stake_allin','filled_allin_mult','filled_pct_of_posted','pct_of_posted','cal_EV_filled','shrunk_EV','effective_n_bets','max_overlap_filled','max_tickets_per_game','max_tickets_per_game_game','cash_after')},flush=True)
open(LOG,'a').write(json.dumps(rec,default=str)+'\n'); json.dump(rec,open(f'placed_{tag}.json','w'),indent=1,default=str)
open('/workspace/master-betting/research/bankroll_scaling/ticket_meta.jsonl','a').write(json.dumps(dict(ticker=rec['mve'],order_id=rec.get('order_id'),ts_pt=now(),model_floor=rec['model_floor'],target_multiple=rec['target_multiple'],slate_date=rec['slate_date'],paper=rec['paper'],floor_rule=rec['floor_rule'],pct_of_posted=rec.get('pct_of_posted'),effective_n_bets=rec.get('effective_n_bets'),max_overlap_filled=rec.get('max_overlap_filled'),max_tickets_per_game=rec.get('max_tickets_per_game'),max_tickets_per_game_game=rec.get('max_tickets_per_game_game'),legs=[dict(ticker=l['ticker'],side=l.get('side','yes'),game=l.get('game'),side_ask=l.get('side_ask'),side_bid=l.get('side_bid'),cal_use=l.get('cal_use'),cal_p=l.get('cal_p')) for l in r['legs']]),default=str)+'\n')
try: append_combo_row(rec,ticket_id=tag,placer='research/live_snipe/dec08_hp/place2.py')
except Exception as e: print('append fail',e)
