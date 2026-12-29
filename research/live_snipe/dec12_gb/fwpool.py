"""Dec 8 6:03 wave pool (Grok Bot 5:10/5:11). Model legs: GATE3 (ask>=0.78, veto pre<ask-0.03 or pre>=ask+0.05).
No-model legs: market_fallback at ask>=0.85. Totals: under-first (5:11 Bucknell rule). Writes fw_pool.json."""
import sys,os,json,re,urllib.request,collections
sys.path.insert(0,'/tmp'); import kq
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); P='/trade-api/v2'
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from slate_of import slate_date, kalshi_token, espn_dates
import guards
SLATE=slate_date(); KTOK=kalshi_token(SLATE); EDATES=espn_dates(SLATE)   # Dec 9 2026: slate date from --date / SLATE_DATE / today PT (was hard-coded Dec 8)
print('fwpool slate',SLATE,'kalshi token',KTOK,'espn dates',EDATES,'ask_ceil',guards.ask_ceil(),'cbb_totals_yes_exclude',guards.cbb_totals_yes_excluded())
GAMES_DEC08={'SASMEM':'nba','SEASJ':'nhl','USCUSD':'cbb','LBSUSJSU':'cbb','MERASU':'cbb','SUUWASH':'cbb'}   # Dec 8 6:03 wave list (kept only for the Dec 8 slate)
def discover_games():
    """Games on the slate: Kalshi GAME-series events carrying the slate date token. FW_GAMES=code:lg,... overrides."""
    if os.environ.get('FW_GAMES'):
        return {x.split(':')[0].strip().upper():x.split(':')[1].strip().lower() for x in os.environ['FW_GAMES'].split(',') if ':' in x}
    if SLATE=='2026-12-08': return dict(GAMES_DEC08)
    G={}
    for lg,ser in (('nba','KXNBAGAME'),('nhl','KXNHLGAME'),('cbb','KXNCAAMBGAME')):
        cur=None
        for _ in range(20):
            s,m=kq.req('GET',f'{P}/events?series_ticker={ser}&limit=200'+(f'&cursor={cur}' if cur else ''))
            for e in m.get('events',[]):
                seg=e['event_ticker'].split('-')[1]
                if seg.startswith(KTOK) and len(seg)>len(KTOK): G[seg[len(KTOK):]]=lg
            cur=m.get('cursor')
            if not cur: break
    return G
GAMES=discover_games()
print('fwpool games',len(GAMES),dict(collections.Counter(GAMES.values())),sorted(GAMES))
SER={'nba':['KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL','KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBASTL','KXNBABLK'],
     'nhl':['KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNHLGOAL','KXNHLAST','KXNHLPTS'],
     'cbb':['KXNCAAMBGAME','KXNCAAMBSPREAD','KXNCAAMBTOTAL']}
FLOOR_M=0.78; FLOOR_F=0.85; ASKMAX=float(os.environ.get('FW_ASKMAX','0.97')); MAXSPRD=0.05
EXPL=[x.strip().lower() for x in os.environ.get('EXPLAYERS','').split(',') if x.strip()]
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
# fresh injuries (any listed status = excluded): NBA + NHL
INJ=set(); INJ_TS=datetime.now(PT).isoformat(timespec='seconds')
for sp in ('basketball/nba','hockey/nhl'):
    try:
        for t in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/injuries').get('injuries',[]):
            for i in t.get('injuries',[]):
                n=i['athlete']['displayName']; parts=n.replace('.','').replace("'",'').split()
                INJ.add((parts[0][0]+''.join(parts[1:])).upper().replace('-','').replace('JR','').replace('III','').replace('II',''))
    except Exception as e: print('injury fetch fail',sp,e)
def inj_hit(seg):
    s=re.sub(r'\d+$','',seg)[3:] if len(seg)>3 else seg   # strip team prefix (SAS/MEM/SEA/SJ)
    s2=re.sub(r'\d+$','',seg)[2:]
    return any(k and (s.startswith(k) or s2.startswith(k)) for k in INJ)
# model pools
# Model Researcher (Dec 9): cbbpool.json is written unanchored; apply the same NCAAB market anchor as build5 (lines 33-38) before MOD is built.
# Kill switch NCAAB_MKT_ANCHOR=0. The anchor only lowers p_cal. Any failure -> warning, continue unanchored.
CBB_ANCHOR_STATS=None
try:
    if os.path.exists('cbbpool.json'):
        _CBD=json.load(open('cbbpool.json')); _CBL=_CBD if isinstance(_CBD,list) else next(v for v in _CBD.values() if isinstance(v,list))
        sys.path.insert(0,'/workspace/master-betting')
        from research.cbb import market_anchor as _MA
        CBB_ANCHOR_STATS=_MA.apply(_CBL)
        print('cbb market anchor:',CBB_ANCHOR_STATS)
        _CB_ANCHORED=_CBL
except Exception as _e:
    print('WARNING cbb market anchor SKIPPED (p_cal unchanged):',repr(_e)); _CB_ANCHORED=None
MOD={}
for f in (('cbbpool.json',) if os.environ.get('STALE_NBANHL','1')=='1' else ('pool.json','cbbpool.json')):  # 6:01 Data Guardian: NBA/NHL preds stale (Dec 7) -> model p MISSING
    if f=='cbbpool.json' and globals().get('_CB_ANCHORED') is not None: L=_CB_ANCHORED   # anchored in-memory copy (no file write)
    else:
        D=json.load(open(f)); L=D if isinstance(D,list) else next(v for v in D.values() if isinstance(v,list))
    for x in L:
        sd=x.get('bet_side') or x.get('side'); pre=x.get('p_cal') if f=='cbbpool.json' else x.get('p_adj')
        MOD[(x['t'],sd)]=dict(pre=pre,player=x.get('player'),tip=x.get('tip'),p_cal=(pre if f=='cbbpool.json' else None),p_raw=(x.get('model_p') if f=='cbbpool.json' else None))   # Bugs BUG-026: keep raw CBB model p (pre is the calibrated/anchored p_cal)   # Dec 9: carry CBB reliability p_cal for provenance (logging only)
# derive cbb NO model p from YES p_cal when missing
for (t,sd),v in list(MOD.items()):
    if sd=='no' and v['pre'] is None and (t,'yes') in MOD and MOD[(t,'yes')]['pre'] is not None:
        v['pre']=1-MOD[(t,'yes')]['pre']; v['derived']=True

# 6:07 Issues: fresh reruns (nba/nhl_2026-12-08_rerun.json) -> GATE3 for NBA/NHL props that have a rerun p
RR={}; RRFILE={}; RRMK={'KXNBAPTS':'player_points','KXNBAREB':'player_rebounds','KXNBAAST':'player_assists','KXNBA3PT':'player_threes','KXNHLPTS':'player_points'}
RRTEAM={'SASMEM':('SA','SAS','MEM'),'SEASJ':('SEA','SJ','SJS')}   # Dec 8 aliases; other games: split the Kalshi code via the slate's ESPN abbreviations
_ESPN_ABBR={}
def _espn_abbr(lg):
    if lg in _ESPN_ABBR: return _ESPN_ABBR[lg]
    sp={'nba':'basketball/nba','nhl':'hockey/nhl','cbb':'basketball/mens-college-basketball'}[lg]; A=set()
    try:
        for e in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates={EDATES}'+('&groups=50&limit=400' if lg=='cbb' else ''))['events']:
            for x in e['competitions'][0]['competitors']: A.add(x['team']['abbreviation'].upper())
    except Exception as ex: print('espn abbr fetch fail',lg,ex)
    _ESPN_ABBR[lg]=A; return A
def rr_teams(lg,g):
    if g in RRTEAM: return RRTEAM[g]
    A=_espn_abbr(lg); out=set()
    if lg=='nba': A=set(A)|{_NBA_KALSHI.get(a,a) for a in A}   # Bugs BUG-015: Kalshi NBA codes NYK/GSW/SAS/NOP/UTA/WAS vs ESPN NY/GS/SA/NO/UTAH/WSH
    for i in range(2,len(g)-1):
        if g[:i] in A and g[i:] in A: out|={g[:i],g[i:]}
    return tuple(out)
for _lg in ('nba','nhl'):
    try:
        _fp=next((f for f in (f'/workspace/master-betting/data/predictions/{_lg}_{SLATE}_rerun.json', f'/workspace/master-betting/data/predictions/{_lg}_{SLATE}.json') if os.path.exists(f)),None)
        if _fp is None: print('rerun/predictions missing for',_lg,SLATE); continue
        RRFILE[_lg]=os.path.basename(_fp)
        _d=json.load(open(_fp))
        for _k,_v in _d['players'].items(): RR[(_lg,_k.lower())]=_v
    except Exception as e: print('rerun load fail',_lg,e)
_TEAMNORM={'NJ':'NJD','SJ':'SJS','LA':'LAK','TB':'TBL'}
_NBA_KALSHI={'NY':'NYK','GS':'GSW','SA':'SAS','NO':'NOP','UTAH':'UTA','WSH':'WAS'}   # Bugs BUG-015 (NBA only; NHL keeps WSH/UTA as is)
def _tn(t,lg=None): t=str(t or '').upper(); return _NBA_KALSHI.get(t,t) if lg=='nba' else _TEAMNORM.get(t,t)
def rr_p(lg,g,ser,sub,sd):
    mk=RRMK.get(ser); mm=re.match(r'(.+?):\s*(\d+)\+',sub or '')
    if not mk or not mm: return None
    v=RR.get((lg,mm.group(1).strip().lower()))
    if not v or _tn(v.get('team'),lg) not in {_tn(t,lg) for t in rr_teams(lg,g)} or mk not in v['markets']: return None
    if str(v.get('injury_effective_status') or '').lower() not in ('','active','none','available','null','not listed'): return None
    pmf=v['markets'][mk]['pmf']; k=int(mm.group(2)); py=sum(pmf[k:])
    return py if sd=='yes' else 1-py
out=[]; drops=collections.Counter()
for g,lg in GAMES.items():
    for ser in SER[lg]:
        s,m=kq.req('GET',f'{P}/markets?event_ticker={ser}-{KTOK}{g}&status=open&limit=500')
        for x in m.get('markets',[]):
            t=x['ticker']; segs=t.split('-'); last=segs[-1]
            for sd in ('yes','no'):
                a=float(x[f'{sd}_ask_dollars'] or 0); b=float(x[f'{sd}_bid_dollars'] or 0)
                if a<=0 or b<=0 or a-b>MAXSPRD or a>ASKMAX: drops['price/spread']+=1; continue
                if guards.over_ask_ceil(a): drops['ask>=ceil %.2f'%guards.ask_ceil()]+=1; continue   # Dec 9 2026 Grok Bot: ask ceiling
                if guards.cbb_totals_yes_excluded() and lg=='cbb' and 'TOTAL' in ser and sd=='yes': drops['cbb totals YES excluded']+=1; continue   # Dec 9 2026 Grok Bot
                team=re.match(r'[A-Z]+',segs[2] if len(segs)>2 else '') ; tm=team.group(0) if team else ''
                prop=len(segs)==4
                # ladder key
                lad=(ser,g,segs[2]) if prop else ((ser,g) if re.fullmatch(r'\d+',last) or ser.endswith('GAME') else (ser,g,re.sub(r'\d+$','',last)))
                if ser.endswith('SPREAD'): lad=(ser,g)   # both teams' spreads one ladder (Kalshi conflicts)
                sub=x.get('yes_sub_title') or ''
                txt=(sub+' '+t).lower()
                if any(n in txt for n in EXPL): drops['player exclude']+=1; continue
                if prop and inj_hit(segs[2]): drops['injury list (Q/O/D/DTD)']+=1; continue
                memish=(segs[2].startswith('MEM') if len(segs)>2 else False)
                if g=='SASMEM':
                    if sd=='yes' and memish: drops['MEM YES']+=1; continue
                    if prop and memish: drops['MEM prop (Coward Q-dependent)']+=1; continue
                    if ser=='KXNBASPREAD' and sd=='no' and segs[2].startswith('SAS'): drops['SA spread NO (MEM-favoring)']+=1; continue
                    if 'WEMBANYAMA' in t and sd=='no': drops['Wemby NO (Kornet out)']+=1; continue
                    if 'VASSELL' in t and ser=='KXNBAREB' and sd=='no': drops['Vassell reb NO (Kornet out)']+=1; continue
                if lg=='nhl' and ser=='KXNHLPTS' and sd=='no': drops['NHL points-NO (no TOI)']+=1; continue
                istotal=ser.endswith('TOTAL')
                if istotal and sd=='yes' and a<0.90: drops['over below 0.90 (no main-line overs)']+=1; continue
                mv=MOD.get((t,sd)); pre=mv['pre'] if mv else None
                if lg in ('nba','nhl') and prop and pre is None:
                    _p=rr_p(lg,g,ser,sub,sd)
                    if _p is not None: mv=dict(pre=_p,rerun=True); pre=_p
                if pre is not None:
                    if a<FLOOR_M: drops['model leg ask<0.78']+=1; continue
                    if pre<a-0.03: drops['model veto pre<ask-0.03']+=1; continue
                    if pre>=a+0.05: drops['model gap pre>=ask+0.05']+=1; continue
                    src='model_derived(1-p_yes)' if mv.get('derived') else ('model_rerun_'+RRFILE.get(lg,'?') if mv.get('rerun') else 'model')
                else:
                    if mv is not None or (t,'yes' if sd=='no' else 'no') in MOD and MOD[(t,'yes' if sd=='no' else 'no')]['pre'] is not None and lg!='cbb':
                        pass
                    if a<FLOOR_F: drops['market_fallback ask<0.85']+=1; continue
                    src='market_fallback'
                out.append(dict(t=t,ev=x['event_ticker'],ser=ser,side=sd,ask=a,bid=b,game=g,lg=lg,lad=list(lad),src=src,pre=pre,p_cal=((mv or {}).get('p_cal') if src.startswith('model') else None),p_raw=((mv or {}).get('p_raw') if src.startswith('model') else None),sub=sub,team=tm,prop=prop,total=istotal,
                                under=(istotal and sd=='no'),player=segs[2] if prop else None))
# Routine rule (Dec 9): every leg needs a model probability. Default: drop src=market_fallback, and src=live_ingame with no live_p.
# Opt-out: ALLOW_MKT_FALLBACK=1 (default off). Source field = leg 'src' (fwpool has no separate model_source).
# Dec 10 2026: optional FW_EXCLUDE_LG=nba (comma list; default none) drops whole leagues from the pool, e.g. NBA until the 2:45 PM PT injury run.
_xl={x.strip().lower() for x in os.environ.get('FW_EXCLUDE_LG','').split(',') if x.strip()}
if _xl:
    _k=[]
    for l in out:
        if l['lg'] in _xl: drops['FW_EXCLUDE_LG '+l['lg']]+=1; continue
        _k.append(l)
    out=_k
# Dec 10 2026 (Grok Bot): CBB alt-spread NO legs need a non-raw edge source (guards.cbb_spread_no_edge); none exists today -> all dropped here.
_k2=[]
for l in out:
    if guards.cbb_spread_no_edge_required() and guards.is_cbb_spread_no(l) and not guards.cbb_spread_no_edge(l)[0]:
        drops['cbb alt-spread NO: no non-raw edge source']+=1; continue
    _k2.append(l)
out=_k2
ALLOW_MF=os.environ.get('ALLOW_MKT_FALLBACK','0')=='1'
mf_drop=collections.Counter(); _keep=[]
for l in out:
    _src=str(l.get('model_source') or l.get('src') or '')
    if not ALLOW_MF and (_src=='market_fallback' or (_src=='live_ingame' and l.get('live_p') is None)):
        mf_drop[(l.get('lg'),_src)]+=1; continue
    _keep.append(l)
out=_keep
print('model-probability rule: ALLOW_MKT_FALLBACK=%s dropped %d by sport/src %s'%('1' if ALLOW_MF else '0',sum(mf_drop.values()),{'%s/%s'%k:v for k,v in mf_drop.items()}))
for _k,_v in mf_drop.items(): drops['no model p: %s/%s'%_k]+=_v
# totals: under-first, one total per game (game total ladder); team totals: under-first per team
final=[]; byg=collections.defaultdict(list)
for l in out:
    if l['total']: byg[tuple(l['lad'])].append(l)
    else: final.append(l)
for k,v in byg.items():
    unders=[l for l in v if l['under']]; overs=[l for l in v if not l['under']]
    final+= unders if unders else overs
FW_OUT=os.environ.get('FW_OUT','fw_pool.json')   # output path override (tests write to /tmp)
json.dump(dict(ts=datetime.now(PT).isoformat(timespec='seconds'),slate_date=SLATE,kalshi_token=KTOK,ask_ceil=guards.ask_ceil(),cbb_totals_yes_exclude=guards.cbb_totals_yes_excluded(),games=GAMES,injuries_fetched=INJ_TS,n=len(final),drops=dict(drops),legs=final,cbb_market_anchor=CBB_ANCHOR_STATS,allow_mkt_fallback=ALLOW_MF),open(FW_OUT,'w'),indent=0)
c=collections.Counter((l['game'],l['src']) for l in final)
print('fw_pool',len(final),dict(c)); print('drops',dict(drops)); print('ladders',len({tuple(l['lad']) for l in final}))
