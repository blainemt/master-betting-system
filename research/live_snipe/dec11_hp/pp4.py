"""Dec 10 2026 copy of dec09_hp/pp4.py: one-CBB-game-line-per-ticket cap is ACTIVE BY DEFAULT (env CBB_ONE_LINE default '1'; do NOT set CBB_ONE_LINE=0 for Dec 10). CBB alt-spread NO legs need a non-raw edge source (guards.pool_filter_reason). Dec 8 6:03 live wave placer over fw_pool.json (Grok Bot 5:10/5:11). usage: pp3.py TAG TARGET POSTED  env: CAPS, MINALLIN, WAIT, PROBE, DRY, ROUNDS"""
import sys,os,json,math,time,re,glob,collections,urllib.request
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/tmp')
import kq
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from research.live_snipe.preplacement_check import kalshi_taker_fee
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from leg_log_fields import leg_fields,script_name,ticket_model_floor,finalize_ticket_floor  # logging only
from slate_of import receipt_slate  # Bugs BUG-012: receipt slate_date from placed leg tickers
import guards  # correlation firm-avoid (Correlation Analyst v2)
import bp_guard, atexit  # Dec 11 2026 Bet Placer Step A: spend guard, lock, leg screen, fill floor, gate string
from slate_of import slate_date, kalshi_token, espn_dates  # Dec 9 2026: slate date from --date / SLATE_DATE / today PT
SLATE=slate_date(); KTOK=kalshi_token(SLATE); EDATES=espn_dates(SLATE)
SCRIPT='pp4.py'
try: from exec_log_fields import ExecLog  # logging only (execution-audit fields)
except Exception: ExecLog=None
XL=ExecLog() if ExecLog else None
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles')
_ARGV=[a for a in sys.argv]
if '--date' in _ARGV:
    _i=_ARGV.index('--date'); del _ARGV[_i:_i+2]
_ARGV=[a for a in _ARGV if not a.startswith('--date=')]
TAG,TGT,POSTED=_ARGV[1],int(_ARGV[2]),float(_ARGV[3])
NMAX=int(os.environ.get('MAXLEGS',os.environ.get('NMAX','40')))   # Dec 9 2026 (Grok Bot): leg cap 99 -> 40 (10-50x band, fewest legs)
TC=int(os.environ.get('TC','10500')); MINALLIN=float(os.environ.get('MINALLIN','1')); CAP_SINCE=os.environ.get('CAP_SINCE','16:30')
EXCL=set(x for x in os.environ.get('EXCL','').split(',') if x)
# Dec 9 2026: game list / tips / ESPN names come from the slate's ESPN scoreboard (dates=SLATE), matched to the Kalshi game
# code by team abbreviations (e.g. SASMEM = SAS @ MEM, ESPN NBA abbrev SA -> SAS). The Dec 8 6:03 table is kept as a fallback.
TIPS_DEC08={'SASMEM':'18:30','USCUSD':'18:30','LBSUSJSU':'19:00','MERASU':'19:00','SUUWASH':'19:00','SEASJ':'19:00'}
ESPN_DEC08={'SASMEM':('basketball/nba','SA @ MEM'),'SEASJ':('hockey/nhl','SEA @ SJ'),'USCUSD':('basketball/mens-college-basketball','USC @ USD'),
      'LBSUSJSU':('basketball/mens-college-basketball','LBSU @ SJSU'),'MERASU':('basketball/mens-college-basketball','MER @ ASU'),'SUUWASH':('basketball/mens-college-basketball','SUU @ WASH')}
def _name_match(k,e):
    n=lambda x: re.sub(r'[^a-z ]','',str(x).lower().replace('st.','state')).strip()
    k,e=n(k),n(e)
    return bool(k) and bool(e) and (k==e or k in e or e in k)
ESPN_SPORT={'nba':'basketball/nba','nhl':'hockey/nhl','cbb':'basketball/mens-college-basketball'}
_FX={'SA':'SAS','NY':'NYK','UTAH':'UTA','GS':'GSW','NO':'NOP','WSH':'WAS','SJ':'SJS'}
def slate_games(pool_legs):
    """game code -> dict(lg, sp, state, tip_utc, espn_id, names) from ESPN scoreboard of the slate date."""
    want={}
    for l in pool_legs:
        if l.get('game'): want.setdefault(l['game'], l.get('lg'))
    out={}
    for lg,sp in ESPN_SPORT.items():
        codes=[g for g,x in want.items() if x==lg]
        if not codes: continue
        try: evs=J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates={EDATES}'+('&groups=50&limit=400' if lg=='cbb' else ''))['events']
        except Exception as ex: print('espn scoreboard fail',sp,ex); evs=[]
        rows=[]
        for e in evs:
            c=e['competitions'][0]; t={x['homeAway']:x['team']['abbreviation'].upper() for x in c['competitors']}
            a,h=t['away'],t['home']
            nm={x['homeAway']:x['team'] for x in c['competitors']}
            rows.append(dict(names=[nm['away'].get('location') or nm['away'].get('shortDisplayName') or '', nm['home'].get('location') or nm['home'].get('shortDisplayName') or ''],codes={a+h,_FX.get(a,a)+_FX.get(h,h),_FX.get(a,a)+h,a+_FX.get(h,h)},state=e['status']['type']['state'],
                             tip=datetime.fromisoformat(e['date'].replace('Z','+00:00')),espn_id=str(e['id']),sn=e.get('shortName')))
        for g in codes:
            hit=[r for r in rows if g in r['codes']]
            if len(hit)==1: out[g]=dict(hit[0],lg=lg,sp=sp)
        # Fallback for codes whose Kalshi abbreviations differ from ESPN's (e.g. CAMPDAV vs CAM @ DAV, RMUDUQ vs RMU @ DUQ):
        # use the Kalshi GAME event title 'Away vs Home' and match ESPN team names.
        for g in codes:
            if g in out: continue
            try:
                s_,m_=kq.req('GET',f"{P}/{ {'nba':'events/KXNBAGAME','nhl':'events/KXNHLGAME','cbb':'events/KXNCAAMBGAME'}[lg] }-{KTOK}{g}")
                title=str((m_.get('event') or {}).get('title') or '')
            except Exception: title=''
            if ' vs ' not in title and ' vs. ' not in title: continue
            ka,kh=[x.strip() for x in re.split(r' vs\.? ',title,maxsplit=1)]
            hit=[r for r in rows if _name_match(ka,r['names'][0]) and _name_match(kh,r['names'][1])]
            if not hit:   # neutral-site games can list home/away swapped between Kalshi and ESPN; same game either way for the pregame check
                hit=[r for r in rows if _name_match(ka,r['names'][1]) and _name_match(kh,r['names'][0])]
            if len(hit)==1: out[g]=dict(hit[0],lg=lg,sp=sp,match='kalshi_title_names')
    return out
def POOL_LEGS_FOR_GAMES():
    try: return json.load(open(os.environ.get('POOLFILE','fw_pool.json')))['legs']
    except Exception as ex: print('pool read fail (game list)',ex); return []
SG={}
now=lambda: datetime.now(PT).isoformat(timespec='seconds')
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
def pre_games():
    """Pregame gate per game code. Slate ESPN scoreboard (dates=SLATE): state must be 'pre' and now <= tip-3min.
    Games not matched on the slate scoreboard fall back to the Dec 8 table only when SLATE is 2026-12-08; otherwise not pregame."""
    ok={}; cache={}
    global SG
    SG=slate_games(POOL_LEGS_FOR_GAMES())
    unmatched=[]
    for g in sorted({l['game'] for l in POOL_LEGS_FOR_GAMES() if l.get('game')}):
        r=SG.get(g)
        if r is not None:
            ok[g]=(r['state']=='pre' and ((os.environ.get('NOTIPCUT') or datetime.now(timezone.utc)<=r['tip']-timedelta(minutes=3))))
            continue
        if SLATE=='2026-12-08' and g in ESPN_DEC08:
            sp,sn=ESPN_DEC08[g]
            if sp not in cache:
                try: cache[sp]=J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates={EDATES}'+('&groups=50&limit=400' if 'college' in sp else ''))['events']
                except Exception: cache[sp]=[]
            st=[e['status']['type']['state'] for e in cache[sp] if e.get('shortName')==sn]
            h,m=map(int,TIPS_DEC08[g].split(':')); tip=datetime.now(PT).replace(hour=h,minute=m,second=0,microsecond=0)
            ok[g]=(bool(st) and st[0]=='pre' and ((os.environ.get('NOTIPCUT') or datetime.now(PT)<=tip-timedelta(minutes=3))))
            continue
        unmatched.append(g); ok[g]=False
    if unmatched: print('pregame: games not found on ESPN slate',SLATE,'scoreboard -> treated as not pregame:',unmatched)
    for l in json.load(open(os.environ.get('POOLFILE','fw_pool.json')))['legs']:
        if l.get('src')=='live_ingame' and l['game'] not in ok:
            sp,sn=l['espn']
            if sp not in cache:
                try: cache[sp]=J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates={EDATES}'+('&groups=50&limit=400' if 'college' in sp else ''))['events']
                except Exception: cache[sp]=[]
            st=[e['status']['type']['state'] for e in cache[sp] if e.get('shortName')==sn]
            ok[l['game']]=bool(st) and st[0]=='in'
    return ok
def inj_set():
    S=set()
    for sp in ('basketball/nba','hockey/nhl'):
        for t in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/injuries').get('injuries',[]):
            for i in t.get('injuries',[]):
                p=i['athlete']['displayName'].replace('.','').replace("'",'').split(); S.add((p[0][0]+''.join(p[1:])).upper().replace('-','').replace('JR','').replace('III','').replace('II',''))
    return S
def inj_hit(seg,S):
    s=re.sub(r'\d+$','',seg); return any(k and (s[3:].startswith(k) or s[2:].startswith(k)) for k in S)
def share():
    c=collections.Counter(); seen=set()
    for line in open('/workspace/master-betting/data/real_kalshi_combos.jsonl'):
        try: p=json.loads(line)
        except Exception: continue
        if str(p.get('slate_date') or p.get('date') or p.get('ts_pt') or '')[:10]!=POOL_SLATE and POOL_SLATE not in str(p.get('ts_pt') or p.get('placed_at') or ''): continue
        oid=p.get('order_id'); 
        if oid in seen: continue
        seen.add(oid); c.update({(l.get('ticker') or l.get('market_ticker') or l.get('t')) for l in p.get('legs') or [] if isinstance(l,dict)})
    for f in glob.glob('placed_*.json'):
        p=json.load(open(f))
        if p.get('order_id') in seen: continue
        seen.add(p.get('order_id')); c.update({l['ticker'] for l in p['legs']})
    return c
POOL=json.load(open(os.environ.get('POOLFILE','fw_pool.json'))); L=POOL['legs']
POOLFILE_USED=os.path.abspath(os.environ.get('POOLFILE','fw_pool.json'))  # logging only
POOL_SLATE=receipt_slate([l.get('t') for l in L],SLATE)  # Bugs BUG-012: share() filter matches the receipt slate
POOL_DROPS=collections.Counter(); _POOL_DROP_SEEN=set(); SCREEN_LOG=[]
def build(cap,okg):
    U=share(); G=collections.defaultdict(list)
    for l in L:
        if l['t'] in EXCL or U[l['t']]>=3 or not okg.get(l['game']): continue
        if l['ask']<float(os.environ.get('ASK_FLOOR','0.85')) or (l.get('pre') is not None and l['pre']>l['ask']+0.05):   # Dec 11: ask band floor + gap veto enforced here too
            if (l['t'],l['side'],'af') not in _POOL_DROP_SEEN: _POOL_DROP_SEEN.add((l['t'],l['side'],'af')); POOL_DROPS['ask<floor or gap veto']+=1
            continue
        _sc=bp_guard.leg_screen(l)   # Dec 11 2026 Step A(5): spread > 20c or raw model_p < 0.50 -> screen 'spread_or_lowp'
        if _sc:
            if (l['t'],l['side'],'sc') not in _POOL_DROP_SEEN: _POOL_DROP_SEEN.add((l['t'],l['side'],'sc')); POOL_DROPS[_sc]+=1; SCREEN_LOG.append(dict(ticker=l['t'],side=l['side'],screen=_sc,ask=l.get('ask'),bid=l.get('bid'),p_raw=l.get('p_raw'),pre=l.get('pre')))
            continue
        _r=guards.pool_filter_reason(l)   # Dec 9 2026 Grok Bot: ask >= ASK_CEIL (0.95) or CBB totals YES -> excluded before ladder rung choice
        if _r:
            if (l['t'],l['side']) not in _POOL_DROP_SEEN: _POOL_DROP_SEEN.add((l['t'],l['side'])); POOL_DROPS[_r]+=1
            continue
        G[tuple(l['lad'])].append(l)
    lad=[(max([l for l in v if l['ask']<=cap],key=lambda l:l['ask']) if any(l['ask']<=cap for l in v) else min(v,key=lambda l:l['ask'])) for v in G.values()]
    # Blindspots pass 95 / Bugs BUG-017: assembly = >=0.825 band first, then LOWEST ask first (fewest legs to the target), same as build5 RANK_ASK.
    # Highest ask stays the rung choice inside each ladder (above). SORTDESC=1 restores the old highest-ask-first order; SORTASC=1 = plain ascending.
    lad.sort(key=lambda l:(-l['ask'] if os.environ.get('SORTDESC') else ((l['ask'],) if os.environ.get('SORTASC') else (l['ask']<0.825,l['ask']))))
    sel=[]; prod=1.0; side_by_player={}; totg=collections.Counter(); astno=collections.Counter()
    CORR_DROPS=[]
    for l in lad:
        if l['prop'] and l['lg']=='nba':
            if side_by_player.get(l['player'],l['side'])!=l['side']: continue
            if l['ser']=='KXNBAAST' and l['side']=='no' and astno[l['team']]>=2: continue
            if l['ser']=='KXNBAPTS' and any(x['ser']=='KXNBAPTS' and x['team']==l['team'] and x['side']!=l['side'] for x in sel): continue
        if os.environ.get('CBB_ONE_LINE','1')=='1' and l['src']!='live_ingame' and l['lg']=='cbb' and (l['total'] or l['ser'].endswith('SPREAD')) and sum(1 for x in sel if x['src']!='live_ingame' and x['lg']=='cbb' and (x['total'] or x['ser'].endswith('SPREAD')))>=1: continue
        if l['total']:
            if totg[l['game']]>=1: continue
        if guards.corr_firm_avoid_enabled():   # Correlation Analyst v2 firm-avoid (Dec 9): drop this lower-ranked candidate if it conflicts with a selected leg
            _cr,_cx=guards.corr_conflict_with_selected(l,sel)
            if _cr: _rec=guards.corr_drop_record(l,_cx,_cr,'%s assembly'%SCRIPT,TAG); guards.log_corr_drop(_rec); CORR_DROPS.append(_rec) if _rec not in CORR_DROPS else None; continue
        sel.append(l); prod*=l['ask']
        if l['prop'] and l['lg']=='nba': side_by_player[l['player']]=l['side']
        if l['total']: totg[l['game']]+=1
        if l['ser']=='KXNBAAST' and l['side']=='no': astno[l['team']]+=1
        if 1/prod>=POSTED or len(sel)>=NMAX: break
    build.corr_drops=list(CORR_DROPS)
    return sel,1/prod
okg=pre_games()
if os.environ.get('GAMES'): okg={g:(v and g in os.environ['GAMES'].split(',')) for g,v in okg.items()}
print('pregame',okg,flush=True)
for cap in [float(x) for x in os.environ.get('FWCAPS','0.97,0.95,0.93,0.92,0.91,0.90,0.89,0.88,0.87,0.86,0.85').split(',')]:
    sel,posted=build(cap,okg)
    if posted>=POSTED: break
print(TAG,'cap',cap,'legs',len(sel),'games',dict(collections.Counter(l['game'] for l in sel)),'src',dict(collections.Counter(l['src'] for l in sel)),'posted',round(posted,1),flush=True)
print('slate',SLATE,'ask_ceil',guards.ask_ceil(),'nmax',NMAX,'pool legs dropped by ceiling/CBB-totals (distinct legs, pool',len(L),'legs):',dict(POOL_DROPS),flush=True)
if os.environ.get('DRY'):
    print('DRY sort_order',('desc' if os.environ.get('SORTDESC') else ('asc' if os.environ.get('SORTASC') else 'asc_band_0.825')),'n_legs',len(sel),'posted',round(posted,2),flush=True)  # BUG-017: dry runs write no receipt, so print the receipt's sort_order/n_legs
    for l in sel: print('  ',l['t'],l['side'],l['ask'],l['src'],None if l['pre'] is None else round(l['pre'],3))
    _dr=dict(tag=TAG,dry=True,ts_pt=now(),source=script_name(__file__),gate=bp_guard.gate_string(TGT,NMAX,POSTED),target_multiple=TGT,slate_date=SLATE,n_legs=len(sel),posted_mult=round(posted,2),
             legs=[dict(ticker=c['t'],side=c['side'],ask=c['ask'],p=c['pre'],p_source=c['src'],**leg_fields(c)) for c in sel],model_floor=ticket_model_floor(),screen_removals=SCREEN_LOG,pool_filter_drops=dict(POOL_DROPS))
    finalize_ticket_floor(_dr); json.dump(_dr,open(os.environ.get('DRY_OUT',f'dry_{TAG}.json'),'w'),indent=1,default=str)
    print('DRY receipt',os.environ.get('DRY_OUT',f'dry_{TAG}.json'),'model_floor',_dr.get('model_floor'),_dr.get('model_floor_source'),flush=True)
    sys.exit()
if len(sel)<4 or posted<float(os.environ.get('MINPOSTED',str(0.5*TGT))): print('too few/low'); sys.exit(5)
for _ in range(80):
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=c['t'],event_ticker=c['ev'],side=c['side']) for c in sel],with_market_payload=False))
    if s==200: break
    d=str(j.get('error',{}).get('details','')); bad=[t for t in d.split(',') if t]
    print('create fail',s,str(j)[:220],flush=True)
    drop=[c for c in sel if c['t'] in bad[-1:]] if bad else sel[-1:]
    if not drop: drop=sel[-1:]
    sel=[c for c in sel if c not in drop]
else: sys.exit(2)
posted=1/math.prod(c['ask'] for c in sel); print('after dedup legs',len(sel),'posted',round(posted,1),flush=True)
mt=j['market_ticker']
if not all(pre_games().get(c['game']) for c in sel): print('GAME STARTED/too close before RFQ'); sys.exit(6)
# Dec 11 Step A(4): per-ticker spend guard + one lock per combo ticker BEFORE the RFQ create
LOCK=bp_guard.TickerLock(mt); ACCEPTED=[False]; SPEND_CHECKS=[]
try:
    SPEND_CHECKS.append(bp_guard.check_spend(kq,P,mt,None,'rfq_create')); LOCK.acquire(TAG)
except bp_guard.GuardRefused as _g: print('SPEND GUARD REFUSED',_g,flush=True); sys.exit(20)
atexit.register(lambda: None if ACCEPTED[0] else LOCK.release_unplaced())
s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
if s==409:
    s2,x=kq.req('GET',P+f'/communications/rfqs?market_ticker={mt}&status=open&limit=20')
    for q in x.get('rfqs') or []:
        if q.get('creator_id')=='d627b2a9a3d29b0ef4a36a7281619b24eee2ac7ac8534c41963771d69cf13d57': kq.req('DELETE',P+f"/communications/rfqs/{q['id']}")
    s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
if s not in(200,201): print('rfq fail',s,r); sys.exit(3)
rid=r['id']; print('RFQ',TAG,rid,mt,flush=True)
uid='<redacted>'
def bal():
    for _ in range(8):
        s,b=kq.req('GET',P+'/portfolio/balance')
        if 'balance_breakdown' in b: return {x['exchange_index']:float(x['balance']) for x in b['balance_breakdown']}
        time.sleep(2)
    return {}
SEEN={}; t0=time.time()
def qlist():
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rid}&limit=100'); out=[]
    if os.environ.get('QDBG'): print('qraw',s,uid,str(q)[:300],flush=True)
    for x in q.get('quotes') or []:
        if x.get('rfq_id')!=rid or x.get('status')!='open' or x.get('no_bid_dollars') is None or x.get('no_contracts_fp') is None: continue   # Dec 9: skip quotes missing no_contracts_fp (KeyError seen 2:21 PM PT)
        y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp'])
        if not 0<y<1: continue
        allin=n*y+kalshi_taker_fee(y,n); out.append(dict(x=x,y=y,n=n,allin=allin,mult=n/allin,pct=(1/y)/posted,pct_allin=(n/allin)/posted if posted else None))  # pct = pre-fee; pct_allin = all-in (fee incl.), logging only
    return out
def logq(acc,reason):
    open('rfq_quotes.jsonl','a').write(json.dumps(dict(ts=now(),tag=TAG,rfq_id=rid,mve=mt,legs=[dict(ticker=c['t'],side=c['side'],side_ask=c['ask'],p=c['pre'],p_source=c['src']) for c in sel],ask_product=math.prod(c['ask'] for c in sel),posted_mult=round(posted,2),n_quotes=len(SEEN),
      all_quotes=[dict(implied_mult=round(1/c['y'],2),allin_mult=round(c['mult'],2),allin=round(c['allin'],4),pct_of_posted=round(c['pct'],3),pct_of_posted_allin=(round(c['pct_allin'],4) if c.get('pct_allin') is not None else None)) for c in sorted(SEEN.values(),key=lambda c:-c['mult'])],accepted=acc,reason=reason,min_allin_mult=MINALLIN))+'\n')
WAIT=int(os.environ.get('WAIT','120')); chosen=None
while time.time()-t0<WAIT:
    Q=qlist()
    for c in Q: SEEN[c['x']['id']]=c
    try:
        if XL: XL.note_poll(Q,SEEN)  # logging only
    except Exception: pass
    ok=[c for c in SEEN.values() if c['x']['id'] in {q['x']['id'] for q in Q} and bp_guard.ALLIN_LO<=c['allin']<=bp_guard.ALLIN_HI and c['mult']>=MINALLIN and bp_guard.fill_ok(c.get('pct_allin'))]   # Step A(6): fill floor 0.50
    _el=time.time()-t0; _best=max([c['pct_allin'] for c in ok] or [None],key=lambda v:-1 if v is None else v)
    if ok and _el>=int(os.environ.get('SHOP','20')) and bp_guard.shop_ok(len(sel),_el,len(SEEN),_best,WAIT-6): chosen=max(ok,key=lambda c:c['mult']); break
    LAST_OK=ok
    time.sleep(4)
if chosen is None and globals().get('LAST_OK') and bp_guard.big_ticket_ready(len(sel),time.time()-t0,len(SEEN)): chosen=max(LAST_OK,key=lambda c:c['mult'])   # wait ran out below 0.85: best quote that still clears the 0.50 floor
REQUOTE_S=round(time.time()-t0,1)
best=max([c['mult'] for c in SEEN.values()] or [0])
if not chosen or os.environ.get('PROBE'):
    kq.req('DELETE',P+f'/communications/rfqs/{rid}'); logq(False,'probe' if os.environ.get('PROBE') else 'no quote >= MINALLIN within 1.00-1.10'); print('NO FILL; best allin mult',round(best,1),'quotes',len(SEEN),flush=True); sys.exit(1)
ok3=pre_games(); bad=[c['game'] for c in sel if not ok3.get(c['game'])]
if bad: kq.req('DELETE',P+f'/communications/rfqs/{rid}'); logq(False,'game started/too close: '+','.join(bad)); print('GAME STARTED',bad); sys.exit(7)
S=inj_set(); ib=[c['t'] for c in sel if c['prop'] and inj_hit(c['player'],S)]
if ib: kq.req('DELETE',P+f'/communications/rfqs/{rid}'); logq(False,'injury recheck: '+','.join(ib)); print('INJURY',ib); sys.exit(8)
inj_ts=now()
if bal().get(1,0)<chosen['allin']+0.01: kq.req('DELETE',P+f'/communications/rfqs/{rid}'); logq(False,'cash short'); print('cash short'); sys.exit(12)
try:  # LOG-ONLY (Bet Placer, Dec 3 instruction: never skip a placement on the posted fraction): record chosen quote's all-in pct of posted
    open('rfq_quotes.jsonl','a').write(json.dumps(dict(ts=now(),tag=TAG,rfq_id=rid,mve=mt,event='pre_accept',posted_mult=round(posted,2),chosen_allin_mult=round(chosen['mult'],4),chosen_implied_mult=round(1/chosen['y'],4),chosen_allin=round(chosen['allin'],4),pct_of_posted_allin=(round(chosen['mult']/posted,4) if posted else None),pct_of_posted_prefee=round(chosen['pct'],4),log_only=True))+'\n')
except Exception as _e: print('pre-accept pct log error',_e,flush=True)
try:
    if XL: XL.mark_accept()  # logging only
except Exception: pass
# Dec 11 Step A(4): spend guard again right before the accept; EV gate on calibrated p (cal_use) of every leg
try: SPEND_CHECKS.append(bp_guard.check_spend(kq,P,mt,chosen['allin'],'accept'))
except bp_guard.GuardRefused as _g: kq.req('DELETE',P+f'/communications/rfqs/{rid}'); logq(False,'spend guard: '+str(_g)); print('SPEND GUARD REFUSED',_g,flush=True); sys.exit(21)
_cal=[c.get('cal_use') for c in sel]
if any(v is None for v in _cal): kq.req('DELETE',P+f'/communications/rfqs/{rid}'); logq(False,'EV gate: leg without calibrated p'); print('EV GATE: leg lacks calibrated p'); sys.exit(22)
CAL_JOINT=math.prod(_cal); QUOTE_EV=CAL_JOINT*chosen['n']/chosen['allin']; EV_MIN=float(os.environ.get('EV_MIN','1.05'))
print('EV gate cal_joint',round(CAL_JOINT,6),'quote_ev',round(QUOTE_EV,4),'min',EV_MIN,flush=True)
if QUOTE_EV<EV_MIN: kq.req('DELETE',P+f'/communications/rfqs/{rid}'); logq(False,f'EV gate fail {QUOTE_EV:.4f}<{EV_MIN}'); print('EV GATE FAIL'); sys.exit(23)
ACCEPT_TS=datetime.now(timezone.utc)
x=chosen['x']; ACCEPTED[0]=True; st,resp=kq.req('PUT',P+f"/communications/rfqs/{rid}/quotes/{x['id']}/accept",{'accepted_side':'no'}); print('ACCEPT',st,str(resp)[:200],flush=True)
F=[]
for i in range(12):
    time.sleep(3); s,f=kq.req('GET',P+f"/portfolio/fills?ticker={mt}&limit=50"); F=[z for z in f.get('fills') or [] if z.get('market_ticker')==mt]
    if F: break
kq.req('DELETE',P+f'/communications/rfqs/{rid}')
if not F: logq(False,'accepted but no fill seen'); print('NO FILL SEEN'); sys.exit(1)
oid=F[0]['order_id']; cnt=sum(float(z['count_fp']) for z in F); cost=sum(float(z['count_fp'])*float(z['yes_price_dollars']) for z in F); fe=sum(float(z['fee_cost']) for z in F); allin=cost+fe
s,o=kq.req('GET',P+f'/portfolio/orders/{oid}')
def why(c):
    if c['src']=='live_ingame': return f"live_ingame leg (Blaine 6:15 'even live do like 3'): ask {c['ask']} >= 0.85 at score/clock {c['sub']}; safe side"
    if c['src'].startswith('model'): return f"GATE3 model leg: pre-blend p {c['pre']:.3f} within [ask-0.03, ask+0.05) of ask {c['ask']}; ask>=0.78; deepest rung <= cap {cap}"
    return f"market_fallback: no model p for this market; ask {c['ask']} >= 0.85; highest-price rung <= cap {cap} on its ladder"+("; under-first total (Bucknell rule 5:11)" if c['under'] else "")
rec=dict(tag=TAG,ts_pt=now(),source=script_name(__file__),gate=bp_guard.gate_string(TGT,NMAX,POSTED),blend_gate_applied=False,model_gate_applied=True,order_id=oid,mve=mt,ticker=mt,rfq=rid,contracts=cnt,fill_yes_price=round(cost/cnt,6),fee=fe,stake_allin=round(allin,4),filled_allin_mult=round(cnt/allin,2),pct_of_posted=round((cnt/allin)/posted,4),posted_mult=round(posted,2),payout=round(cnt,2),
  target_multiple=TGT,sort_order=('desc' if os.environ.get('SORTDESC') else ('asc' if os.environ.get('SORTASC') else 'asc_band_0.825')),n_legs=len(sel),slate_date=receipt_slate([c['t'] for c in sel],SLATE),ask_ceil=guards.ask_ceil(),cbb_totals_yes_exclude=guards.cbb_totals_yes_excluded(),pool_filter_drops=dict(POOL_DROPS),nmax=NMAX,paper=False,forced_attempt=True,market_fallback=any(c['src']=='market_fallback' for c in sel),under_target=(cnt/allin<0.70*TGT),injury_recheck_pt=inj_ts,pregame_check=ok3,order_status=o.get('order',{}).get('status'),cash_after=bal(),
  live_ingame=any(c['src']=='live_ingame' for c in sel),pred_source=f'nba/nhl_{SLATE}_rerun.json (Issues 6:07) for GATE3 NBA/NHL props; cbbpool.json for CBB',legs=[dict(sport=c['lg'],ticker=c['t'],ev=c['ev'],game=c['game'],side=c['side'],ask=c['ask'],p=c['pre'],p_source=c['src'],leg=c['sub'],market=c['ser'],pick_rationale=why(c),**leg_fields(c)) for c in sel],pool_file=POOLFILE_USED,model_floor=ticket_model_floor())
# LOG-ONLY (Dec 9): correlation firm-avoid drops for this ticket
try: rec.setdefault('corr_firm_avoid_drops',list(getattr(build,'corr_drops',[]) or []))
except Exception: pass
# LOG-ONLY (execution-audit fields, Bet Placer Dec 9 2026): runs after the fill; never raises; cannot change selection/accept
try:
    if XL:
        for _k,_v in XL.ticket_fields(kq,P,chosen,SEEN,oid,F,o,posted,rec.get('legs'),sel,POOLFILE_USED).items(): rec.setdefault(_k,_v)
except Exception as _e: print('exec-log fields error (ignored)',type(_e).__name__,flush=True)
# Dec 11 Step A(3): explicit quote/order fields + per-leg quote_age_s; spend checks; EV gate
try:
    _x=chosen['x']; _ca=_x.get('created_ts') or _x.get('created_time')
    _age=(ACCEPT_TS-datetime.fromisoformat(str(_ca).replace('Z','+00:00'))).total_seconds() if _ca else None
    rec['chosen_quote_core']=dict(id=_x.get('id'),created_ts=_ca,no_contracts_fp=_x.get('no_contracts_fp'),no_bid_dollars=_x.get('no_bid_dollars'),allin=round(chosen['allin'],4),pct_of_posted_allin=round(chosen['pct_allin'],4))
    rec['quote_age_s']=_age; rec['order_initial_count_fp']=(o.get('order') or {}).get('initial_count_fp')
    rec['fills_core']=[dict(order_id=z.get('order_id'),count_fp=z.get('count_fp'),yes_price_dollars=z.get('yes_price_dollars'),fee_cost=z.get('fee_cost'),created_time=z.get('created_time'),quote_age_s=_age) for z in F]
    for _l in rec.get('legs') or []: _l['quote_age_s']=_age
    rec.update(per_ticker_spend_checks=SPEND_CHECKS,ev_gate=dict(decision='pass',cal_joint=CAL_JOINT,quote_ev=QUOTE_EV,ev_min=EV_MIN),requote_seconds=REQUOTE_S,n_quotes=len(SEEN),fill_fair_target=bp_guard.FILL_FAIR_TARGET,fill_floor=bp_guard.FILL_FLOOR,screen_removals=SCREEN_LOG,lock_file=LOCK.path)
except Exception as _e: print('step-A field log error (ignored)',_e,flush=True)
finalize_ticket_floor(rec)  # LOG-ONLY (Bugs BUG-034): model_floor = min(model_p), source 'realized_min', when MODEL_FLOOR is unset
json.dump(rec,open(f'placed_{TAG}.json','w'),indent=1,default=str); logq(True,'accepted')
print('FILLED',{k:rec[k] for k in('order_id','contracts','stake_allin','filled_allin_mult','order_status','cash_after')},flush=True)
open('/workspace/master-betting/data/real_kalshi_combos.jsonl','a').write(json.dumps(dict(rec,ticket_id=TAG,placer=script_name(__file__)),default=str)+'\n')
