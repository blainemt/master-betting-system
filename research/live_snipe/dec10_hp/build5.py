"""Dec 3 2026 floor-test ticket builder (NBA/NHL props from pool.json with per-family shrink p_adj; NCAAB alt spread/total/ML from cbbpool.json, reliability p_cal).
usage: FLOOR=0.80 TARGET=100 POSTED=150 [NMIN=..] [NMAX=..] [MAXPG=99] [EXGAMES=a,b] [ONLY=nba,nhl,cbb] build5.py TAG [--dry]
When the 40% quote floor is waived (MINPCT<0.40 or QUOTE_FLOOR_WAIVED=1), default POSTED is 1.4x TARGET (band WAIVED_POSTED_LO/HI=1.0-1.4, close to the maker cap) and a POSTED above the band is refused unless WAIVED_POSTED_OK=1.
Per (market group) ladder: among rungs not used by other dec03 tickets, keep the rung with highest model p (>= FLOOR), ties -> higher ask.
cal_use = probability policy (NBA YES .973*ask, NBA NO ask-.015, NHL NO ask-.015 / ask-.105 if ask>=.90, NCAAB min(ask, p_cal_regular) for ML, min(ask, p_cal_regular)-0.02 for spread/total). Floor gate: NBA/NHL on p_adj (floor_rule='p_adj_ge_floor'); CBB on cal_use (floor_rule='cal_use_ge_floor'). Model p never used as cal_use. Do not rewrite historical floor_rule labels."""
import json,sys,os,math,collections,glob
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); import kq
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import guards
import main_line_log
import leg_diag_log
from research.live_snipe.preplacement_check import kalshi_taker_fee
from research.risk.overlap import default_posted_mult, waived_posted_check, is_quote_floor_waived
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); TC=int(os.environ.get('TC','10600'))
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
F=float(os.environ['FLOOR']); TGT=int(os.environ['TARGET'])
_waived=is_quote_floor_waived()
if 'POSTED' in os.environ:
    POSTED=float(os.environ['POSTED'])
    _ok,_w=waived_posted_check(POSTED,TGT,lowered=_waived)
    if not _ok and os.environ.get('WAIVED_POSTED_OK')!='1':
        print('GUARD waived posted:',_w,'-> not building'); sys.exit(6)
else:
    POSTED=default_posted_mult(TGT, waived=_waived)
NMIN=int(os.environ.get('NMIN','2')); NMAX=int(os.environ.get('NMAX','40'))   # Dec 9 2026 (Grok Bot): 70 -> 40; 10-50x target band, fewest legs: 50x needs 25 legs at ask 0.85, 38 at 0.90, 47 at 0.92
MAXPG=int(os.environ.get('MAXPG','99'))
EXG=set(x for x in os.environ.get('EXGAMES','').split(',') if x); ONLY=set(os.environ.get('ONLY','nba,nhl,cbb').split(','))
TAG=sys.argv[1]; DRY='--dry' in sys.argv
NOW=datetime.now(timezone.utc); MINLEAD=timedelta(minutes=int(os.environ.get('MINLEAD','40')))
_h,_m=[int(x) for x in os.environ.get('MINTIP_PT','00:00').split(':')]; TIPFLOOR=datetime.now(PT).replace(hour=_h,minute=_m,second=0,microsecond=0).astimezone(timezone.utc)   # legs from games tipping before this PT clock time are skipped
REUSE=os.environ.get('REUSE','0')=='1'
NB=json.load(open('pool.json')); CB=json.load(open('cbbpool.json'))
# Dec 8 2026 (Model Researcher, PREREG 04dd07f8e): NCAAB total/spread p_cal := min(p_cal, market-anchored p). Kill switch: env NCAAB_MKT_ANCHOR=0. Only lowers p_cal.
try:
    from research.cbb import market_anchor as _MA
    print('cbb market anchor:',_MA.apply(CB))
except Exception as _e:
    print('cbb market anchor SKIPPED (p_cal unchanged):',repr(_e))
# Logging only: sportsbook main line on each prop leg. Never used for filters, policy_p, or selection.
_MLX=main_line_log.load_index([g.get('eid') for g in NB.get('games',{}).values() if isinstance(g,dict) and g.get('eid')])
_ASOF=datetime.now(timezone.utc).isoformat()
def _ml(c):
    return main_line_log.for_pool_leg(c, _MLX, games=NB.get('games') or {}, asof=_ASOF)
# Logging only: book_nb / model_incumbent / model_source (daily_plan QuoteIndex + blended) plus ts_quote / lead_h. Never used for filters, policy_p, or selection.
_SLATE=(os.environ.get('SLATE_DATE') or (NB.get('built_pt') or '')[:10] or datetime.now(PT).strftime('%Y-%m-%d'))
_TSQ=NB.get('asks_refetched_pt') or NB.get('built_pt')
from slate_of import receipt_slate  # Bugs BUG-012: receipt slate_date from placed leg tickers (SLATE_DATE env first)
def _diag(c):
    return leg_diag_log.for_pool_leg(c, _MLX, games=NB.get('games') or {}, asof=_ASOF, slate_date=_SLATE, default_ts_quote=_TSQ)

import livegate
LIVEBAD,_LIVEINFO=livegate.blocked(10)   # Dec 3 4:10 PM: real ESPN game state; drop any game not 'pre' or tipping within 10 min
EXG=EXG|LIVEBAD
def policy_p(lg,side,a):
    if lg=='nba': return a*0.973 if side=='yes' else a-0.015
    if lg=='nhl': return a-0.105 if (side=='no' and a>=0.90) else a-0.015
    return a
MINRAW={('nba','KXNBA3PT','no'):0.85,('nba','KXNBAAST','no'):0.83}
BADT=set(x.strip() for x in open('bad_teams.txt')) if os.path.exists('bad_teams.txt') else set()   # NBA teams with forecast-vs-fresh injury disagreement (e.g. CLE: Mobley Q->Out)
EXPL=set(x.strip().lower() for x in os.environ.get('EXPLAYERS','').split(',') if x.strip())   # Dec 8 NHL Specialist drops
U=[]
for c in NB['legs']:
    if (c.get('player') or '').lower() in EXPL: continue
    if c['lg']=='nba' and c['team'] in BADT: continue
    lg=c['lg']; sd=c['side']; a=c['ask']; b=c['bid'] or 0
    if lg not in ONLY or c['game'] in EXG: continue
    if datetime.fromisoformat(c['tip'])<NOW+MINLEAD or datetime.fromisoformat(c['tip'])<TIPFLOOR: continue
    if lg=='nhl' and sd=='yes': continue
    if lg=='nhl' and a>float(os.environ.get('NHLMAXASK','0.895')): continue   # R4 002c96813: NHL points NO at ask>=0.90 hit ~10.5pp under ask
    if c['model_p'] is None or c['model_p']>=float(os.environ.get('MODELMAX','0.95')): continue
    if c['p_adj']<F: continue
    if os.environ.get('CUTS','1')=='1' and ((lg=='nba' and sd=='no' and c['p_adj']>=0.90) or ('PRA' in c['ser'] and a>=0.90)): continue   # Strategy Lab Dec 3: avoid NBA NO cal>=.90 and .90+ PRA
    if F>=0.80 and c['model_p']<MINRAW.get((lg,c['ser'],sd),0.81): continue
    if sd=='yes' and not (0.25<=a<float(os.environ.get('ASKMAX_YES','0.95'))): continue
    if a>float(os.environ.get('ASKMAX','0.94')) or a<0.50: continue
    if not b or a-b>float(os.environ.get('MAXSPREAD','0.03')) or (c.get('ask_size') or 0)<10: continue
    U.append(dict(sport=lg,ticker=c['t'],ev=c['ev'],game=c['game'],tip=c['tip'],leg=c['player'],team=c['team'],market=c['ser'],line=f"{c['k']}+",side=sd,ask=a,bid=b,spread=round(a-b,3),ask_size=c.get('ask_size'),
      model_p=c['model_p'],p_adj=c['p_adj'],shrink_mult=c['shrink_mult'],shrink_cell=c['shrink_cell'],cal_p=c['p_adj'],cal_use=policy_p(lg,sd,a),fee=kalshi_taker_fee(a,1),
      grp=(lg,c['game'],c['player'],c['ser']),pkey=(lg,c['game'],c['player']),espn_status=c['espn_status'],off_status=c['off_status'],snap_status=c['snap_status'],fc_status=c['fc_status'],
      inj_age_min_at_tip=c['inj_age_min_at_tip'],fc_injury_fetched_at=c['fc_injury_fetched_at'],status=c['status'],floor_rule='p_adj_ge_floor',**_ml(c),**_diag(c)))
for c in CB:
    if 'cbb' not in ONLY or c['game'] in EXG or c['p_cal'] is None: continue
    if datetime.fromisoformat(c['tip'])<NOW+MINLEAD or datetime.fromisoformat(c['tip'])<TIPFLOOR: continue
    a=c['ask']; b=c['bid'] or 0; sd=c['bet_side']
    # Blindspots 2026-12-08: CBB cal_use is min(ask, p_cal_regular), not the ask. Floor still applies to cal_use.
    # Haircut (conservative; Exp 166 decides after Dec 4): spread and total get 0.02 off; moneylines stay at min(ask, p_cal).
    cal_use=min(a, c['p_cal'])
    if c['mkt'] in ('SPREAD','TOTAL'):
        cal_use=cal_use-0.02
    if c['model_p']>=0.999 or cal_use<F or a>float(os.environ.get('ASKMAX','0.94')) or a<0.50 or not b or a-b>float(os.environ.get('MAXSPREAD','0.03')): continue
    if c['p_cal']-a>0.15 and os.environ.get('GATE3')!='1': continue   # GATE3 uses its own +0.05 gap veto instead   # model far above market on a game line = known overconfidence (research/cbb/reliability.csv spread/total rows)
    grp=c['mkt'] if os.environ.get('LADDER_BY_SERIES')=='1' else ('ST' if c['mkt'] in('ML','SPREAD') else 'TOT')   # LADDER_BY_SERIES=1: ML and SPREAD are separate ladders
    U.append(dict(sport='cbb',ticker=c['t'],ev=c['ev'],game=c['game'],tip=c['tip'],leg=f"{c['teams']} {c['mkt']} {c.get('X','')} {sd} ({c.get('yes_sub','')})",team=c['teams'],market='KXNCAAMB'+c['mkt'],line=str(c.get('X','')),side=sd,ask=a,bid=b,spread=round(a-b,3),
      ask_size=(c.get('ask_size') if sd=='yes' else c.get('no_ask_size')),model_p=c['model_p'],p_adj=c['p_cal'],shrink_mult=None,shrink_cell='cbb_reliability_regular',cal_p=c['p_cal'],cal_use=cal_use,fee=kalshi_taker_fee(a,1),floor_rule='cal_use_ge_floor',
      grp=('cbb',c['game'],grp),pkey=('cbb',c['game'],grp),espn_status='n/a',off_status='n/a',snap_status='n/a',fc_status='n/a',inj_age_min_at_tip=None,fc_injury_fetched_at=None,status='active',p_cal_preanchor=c.get('p_cal_preanchor'),p_mkt_anchor=c.get('p_mkt_anchor'),mkt_anchor_src=c.get('mkt_anchor_src'),main_line=None,dist_below_main=None,book_home_spread=c.get('book_home_spread'),book_total=c.get('book_total'),book_home=c.get('book_home'),book_away=c.get('book_away'),book_line_source=c.get('book_line_source'),book_line_fetched_at=c.get('book_line_fetched_at'),**leg_diag_log.for_cbb_leg(c, default_ts_quote=c.get('ask_refetched_pt'))))
# Dec 9 2026 (Grok Bot): ask ceiling ASK_CEIL (default 0.95; legs with ask >= ASK_CEIL excluded) + all CBB totals YES excluded. Applied before BLEND/ladder so the
# highest-ask rung of each ladder is the highest rung below the ceiling. Counts printed.
_n0=len(U); U=guards.pool_filter(U,'build5 pool'); print('ask_ceil',guards.ask_ceil(),'cbb_totals_yes_exclude',guards.cbb_totals_yes_excluded(),'pool',_n0,'->',len(U),'dropped',guards.pool_filter_drops('build5 pool'))
# Dec 8 2:35 PM PT (Blaine OK): rank/filter on calibrated model+market blend (data/iteration/cal_blend_v1.json); floors apply to blend_p; drop |model_p-ask|>DIVMAX unless confirmed.
if os.environ.get('BLEND')=='1':
    _BP=json.load(open('/workspace/master-betting/data/iteration/cal_blend_v1.json'))
    _lgt=lambda p: math.log(min(max(p,1e-6),1-1e-6)/(1-min(max(p,1e-6),1-1e-6))); _sgm=lambda z: 1/(1+math.exp(-z))
    DIVMAX=float(os.environ.get('DIVMAX','0.10')); _U=[]; _bdrop=collections.Counter()
    for u in U:
        if u['sport']=='nba' and u['side']=='yes' and str(u.get('team','')).upper() in ('MEM','MEMPHIS','MEMPHIS GRIZZLIES'): _bdrop['MEM YES (Blaine 4:08)']+=1; continue
        if os.environ.get('GATE3')=='1':   # Grok Bot 4:41 market_rank_model_veto_v1
            pre=u.get('p_adj_preblend',u['p_adj'])   # pre-blend calibrated (cbb: p_cal)
            if pre is None: _bdrop['g3 no model p']+=1; continue
            if u["ask"]<float(os.environ.get("G3ASKMIN","0.85")): _bdrop['g3 ask<%s'%os.environ.get("G3ASKMIN","0.85")]+=1; continue
            if pre<u['ask']-0.03: _bdrop['g3 model<ask-0.03 veto']+=1; continue
            if pre>=u['ask']+0.05: _bdrop['g3 model>=ask+0.05 gap']+=1; continue
            if u['sport']=='nhl' and 'PTS' in u['market'].upper() and u['side']=='no': _bdrop['g3 nhl points-NO skipped (no TOI)']+=1; continue
            if u['sport']=='cbb' and u['market']=='KXNCAAMBTOTAL' and u['side']=='yes' and u['ask']<0.90: _bdrop['g3 cbb over ask<0.90']+=1; continue
            u['p_adj_preblend']=pre; u['blend_p']=u['ask']; u['blend_source']='market_rank_model_veto_v1 (rank=ask; model veto only)'; _U.append(u); continue
        if abs(u['model_p']-u['ask'])>DIVMAX: _bdrop['div>%.2f'%DIVMAX]+=1; continue
        if u['sport'] in ('nba','nhl'):
            k=('over' if u['side']=='yes' else 'under')+'|'+u['sport']
            if k in _BP['blend']:
                a_,b_,c_=_BP['blend'][k]; bp=_sgm(a_+b_*_lgt(u['model_p'])+c_*_lgt(u['ask'])); src='cal_blend_v1 blend %s (market=Kalshi side ask)'%k
            else: _bdrop['no blend params']+=1; continue
            u['p_adj_preblend']=u['p_adj']; u['p_adj']=bp; u['cal_p_preblend']=u['cal_p']
            if bp<F: _bdrop['blend<floor']+=1; continue
            if bp<=u['ask']: _bdrop['blend<=ask (Correlation Analyst)']+=1; continue
            if os.environ.get('GATE2')=='1':
                _fee=0.07*u['ask']*(1-u['ask'])
                if bp<u['ask']+_fee: _bdrop['blend<ask+fee (GATE2 4:23)']+=1; continue
                if (u['p_adj_preblend']<float(os.environ['PREBLEND_MIN'])) if os.environ.get('PREBLEND_MIN') else (u['p_adj_preblend']<u['ask']+_fee): _bdrop['model_preblend gate (GATE2 4:23 / 4:39 PREBLEND_MIN)']+=1; continue
            if u['sport']=='nba' and u['side']=='yes' and bp<float(os.environ.get('NBA_YES_MIN','0.90')): _bdrop['nba_yes<0.90 (CLV)']+=1; continue
        else:
            bp=u['cal_use']; src='cbb: no cal_blend_v1 params; min(ask,p_cal_regular)-haircut'
            if os.environ.get('GATE2')=='1':
                if os.environ.get('CBB_GATE2_OK')!='1': _bdrop['cbb no blend (GATE2 4:23)']+=1; continue
                if u['p_adj']<u['ask']+0.07*u['ask']*(1-u['ask']): _bdrop['cbb model<ask+fee (GATE2)']+=1; continue
        u['blend_p']=bp; u['blend_source']=src; _U.append(u)
    print('BLEND kept',len(_U),'of',len(U),dict(_bdrop),collections.Counter((u['sport'],u['game']) for u in _U)); U=_U; GATE_DROPS=dict(_bdrop); json.dump(dict(gate_drops=GATE_DROPS,gate=('market_rank_model_veto_v1' if os.environ.get('GATE3')=='1' else 'gate2'),blend_gate_applied=os.environ.get('GATE3')!='1',model_gate_applied=True,kept=len(_U)),open(f'gate_{sys.argv[1]}.json','w'))
# tickers used by other dec03 tickets (placed or pending RFQ variants of other bases)
USED=set()
for f in glob.glob('placed_*.json'):
    try: USED|={l['ticker'] for l in json.load(open(f))['legs']}
    except Exception: pass
try: R=json.load(open('rfqs.json'))
except Exception: R={}
PEND=set()
for t,r in R.items():
    if t[:-1]!=TAG[:-1] and os.environ.get('AVOID_PENDING','1')=='1' and not os.path.exists(f'skip_{t[:-1]}.flag'): PEND|={l['ticker'] for l in r['legs']}
# Dec 4 leg-share cap: no leg in more than MAXSHARE tickets (9 planned -> 4 = ~50%), counting filled + pending variants of other bases.
SHARE=collections.Counter()
_CAPSINCE=os.environ.get('CAP_SINCE')   # Grok Bot 4:49: count only tickets filled at/after HH:MM PT (e.g. 16:30)
def _cap_after(p):
    if not _CAPSINCE: return True
    t=str(p.get('ts_pt') or '')
    return len(t)>=16 and t[11:16]>=_CAPSINCE
for f in glob.glob('placed_*.json'):
    try:
        _p=json.load(open(f))
        if _cap_after(_p): SHARE.update({l['ticker'] for l in _p['legs']})
    except Exception: pass
print('CAP_SINCE',_CAPSINCE,'leg-share counts from',{f:json.load(open(f)).get('ts_pt') for f in glob.glob('placed_*.json') if _cap_after(json.load(open(f)))})
for t,r in R.items():
    if t[:-1]!=TAG[:-1] and not glob.glob(f'placed_{t[:-1]}*.json') and not os.path.exists(f'skip_{t[:-1]}.flag') and not _CAPSINCE: SHARE.update({l['ticker'] for l in r['legs']})
MAXSHARE=min(3,int(os.environ.get('MAXSHARE','4')))   # Correlation Analyst Dec 8 3:43 PM: a leg on at most 3 tickets/day
U=[u for u in U if SHARE[u['ticker']]<MAXSHARE]
cand=[u for u in U if REUSE or u['ticker'] not in USED|PEND]
REUSED=[u['ticker'] for u in cand if u['ticker'] in USED|PEND]
RANK_ASK=os.environ.get('RANK_ASK','1')=='1'   # MR-42 (a1af0fab3, Grok Bot Dec 9): default ON = ask-only ranking; RANK_ASK=0 restores the old model/edge ranking
# ladder: one rung per group, highest model p (p_adj), tie -> higher ask
G={}
for u in cand: G.setdefault(u['grp'],[]).append(u)
lad=[]; ladlog={}
for k,g in G.items():
    if RANK_ASK: best=max(g,key=lambda u:u['ask'])   # MR-42 (a1af0fab3): rank by ask only (highest first); no model/edge tiebreak
    else: best=max(g,key=lambda u:(u['ask'],round(u['p_adj'],3)) if os.environ.get('GATE3')=='1' else (round(u['p_adj'],3),u['ask']))   # GATE3 (4:41): rank ladder rungs by Kalshi side price
    lad.append(dict(best,rungs_considered=[(u['ticker'].rsplit('-',1)[-1],u['side'],round(u['p_adj'],3),u['ask'],u['spread'],u['ask_size']) for u in (sorted(g,key=lambda u:-u['ask']) if RANK_ASK else sorted(g,key=lambda u:-u['p_adj']))],
                    rung_why=f"highest model p_adj {best['p_adj']:.3f} >= floor {F} among {len(g)} unused rungs (ask {best['ask']}, spread {best['spread']}, size {best['ask_size']})"))
def score(u): return (u['ask']>=0.825, u['spread']<=0.02, round(u['cal_use']/u['ask'],3), u['p_adj']-u['ask']-u['fee'], u['ask'])
if os.environ.get('SORT','gate') not in ('cheap','cbbfirst'):
    if RANK_ASK: lad=sorted(lad,key=lambda u:(u['ticker'] in USED|PEND,u['ask']<0.825,u['ask']))   # MR-42 + Blindspots pass 91: assembly = unused-first, >=0.825 band first, then LOWEST ask first (fewest legs to target); ask-highest kept only for rung choice; no edge terms
    else: lad=sorted(lad,key=lambda u:(u['ticker'] in USED|PEND,)+tuple(-x if isinstance(x,(int,float)) else x for x in score(u)))
else:
    lad=sorted(lad,key=lambda u:((u['sport']!='cbb') if os.environ.get('SORT')=='cbbfirst' else False,u['ticker'] in USED|PEND,u['ask'])+( () if RANK_ASK else (-(u['spread']<=0.02),-u['p_adj'])))   # Dec 4 cbbfirst / cheap = fewest legs (ascending ask)
if os.environ.get('SORT')=='safe': lad=sorted(lad,key=lambda u:(u['ticker'] in USED|PEND,(u['sport']=='cbb' and u['market']=='KXNCAAMBTOTAL' and u['side']=='yes') if os.environ.get('OVERS_LAST','1')=='1' else False)+((u['ask'],) if RANK_ASK else (-u.get('blend_p',u['p_adj']),)))   # Grok Bot 4:35: gated college unders/spreads/MLs first, overs (deepest rung via ladder) last
sel=[];pg=collections.Counter();pc=collections.Counter();sides={}
CORR_DROPS=[]
# Dec 4 11:25 Blindspots (2026-12-08_ncaab-over-plus-no-blowout-dependence): NCAAB one leg per game, or the positively correlated pair TOTAL-YES + SPREAD-YES only.
# Dec 4 11:25 Blindspots: shared legs <= OVERLAP_MAX (0.5) of the smaller ticket vs EVERY filled Dec 4 ticket, credited cells included; no REUSE override.
FILLED_SETS={}
for f in glob.glob('placed_*.json'):
    try: _p=json.load(open(f)); FILLED_SETS[_p['tag']]={l['ticker'] for l in _p['legs']}
    except Exception: pass
OVMAX=float(os.environ.get('OVERLAP_MAX','0.5'))
cbbg={}
def cbb_pair_ok(u):
    if u['sport']!='cbb': return True
    prev=cbbg.get(u['game'],[])
    if not prev: return True
    if len(prev)>=2: return False
    a=prev[0]; kinds={(a['market'],a['side']),(u['market'],u['side'])}
    return kinds=={('KXNCAAMBTOTAL','yes'),('KXNCAAMBSPREAD','yes')}
def pair_type(game_legs):
    if len(game_legs)==1: return 'single'
    return '+'.join(sorted(f"{l['market'].replace('KXNCAAMB','')}-{l['side'].upper()}" for l in game_legs))
OVSKIP=0
for u in lad:
    if pg[u['game']]>=MAXPG: continue
    if u['sport']=='cbb' and os.environ.get('CBB_ONE_TOTAL')=='1' and ('TOTAL' in u['market']) and any(x['sport']=='cbb' and x['game']==u['game'] and 'TOTAL' in x['market'] for x in sel): continue   # Grok Bot 4:35: no college game twice in over/over form
    if u['sport'] in('nba','nhl') and (pc[u['pkey']]>=2 or sides.get(u['pkey'],u['side'])!=u['side']): continue
    if os.environ.get('CBB_PAIR_RULE','0')=='1' and not cbb_pair_ok(u): continue   # 11:25 pair ban DROPPED 11:40 (Codex Manager 15e289c08: TOTAL-YES+SPREAD-NO joint/product ~1.0); CBB_PAIR_RULE=1 restores
    # overlap: a reused leg is allowed only if, even at NMIN-sized final ticket, shared stays <= OVMAX of the smaller
    if any(u['ticker'] in S and (len([x for x in sel if x['ticker'] in S])+1) > OVMAX*min(len(S),max(NMIN,len(sel)+1)) for S in FILLED_SETS.values()): OVSKIP+=1; continue
    if u['sport'] in('nba','nhl') and u['side']=='no' and u['ask']>=0.75 and u['p_adj']-u['ask']<0.05 and sum(1 for x in sel if x['sport'] in('nba','nhl') and x['side']=='no' and x['ask']>=0.75 and x['p_adj']-x['ask']<0.05)>=int(os.environ.get('MAXPROPNO','999')): continue   # Market Scout sweep 14 (Dec 8): cap plain high-ask pro prop NO legs
    if os.environ.get('CORR_RULES','1')=='1' and u['sport']=='nba':   # research/correlation/correlation_rules.json pairing_rules (5dedd0400), Dec 8 3:22 PM
        if u['market']=='KXNBAAST' and u['side']=='no' and sum(1 for x in sel if x['sport']=='nba' and x['market']=='KXNBAAST' and x['side']=='no' and x['team']==u['team'])>=2: continue
        if u['market']=='KXNBAPTS' and any(x['sport']=='nba' and x['market']=='KXNBAPTS' and x['team']==u['team'] and x['side']!=u['side'] for x in sel): continue
    if guards.corr_firm_avoid_enabled():   # Correlation Analyst v2 firm-avoid (Dec 9): drop this lower-ranked candidate if it conflicts with a selected leg
        _cr,_cx=guards.corr_conflict_with_selected(u,sel)
        if _cr: guards.log_corr_drop(guards.corr_drop_record(u,_cx,_cr,'build5 assembly',TAG)); CORR_DROPS.append(guards.corr_drop_record(u,_cx,_cr,'build5 assembly',TAG)); continue
    if os.environ.get('CAPS','1')=='1':   # Dec 8 3:49 PM: <=MAXCBB paper-model CBB legs, <=MAXNHLNO NHL points-NO legs per ticket; light on NBA REB, CBB over/ML
        if u['sport']=='cbb' and (sum(1 for x in sel if x['sport']=='cbb')>=int(os.environ.get('MAXCBB','2')) or (os.environ.get('CBB_LIGHT','1')=='1' and (u['market']=='KXNCAAMBML' or (u['market']=='KXNCAAMBTOTAL' and u['side']=='yes')))): continue
        if u['sport']=='nhl' and sum(1 for x in sel if x['sport']=='nhl')>=int(os.environ.get('MAXNHLNO','1')): continue
        if u['sport']=='nba' and u['market']=='KXNBAREB' and os.environ.get('NBA_REB_LIGHT','1')=='1': continue
    sel.append(u); pg[u['game']]+=1; pc[u['pkey']]+=1; sides[u['pkey']]=u['side']
    if u['sport']=='cbb': cbbg.setdefault(u['game'],[]).append(u)
    if os.environ.get('LADDER_BY_SERIES')=='1' and u['sport']=='cbb':
        _opp=lambda m: any(x['sport']=='cbb' and x['game']==u['game'] and x['market']==m and x['side']!=u['side'] for x in sel[:-1])
        if (u['market']=='KXNCAAMBML' and _opp('KXNCAAMBSPREAD')) or (u['market']=='KXNCAAMBSPREAD' and _opp('KXNCAAMBML')):
            sel.pop(); pg[u['game']]-=1; print('  SKIP',u['ticker'],u['side'],'ML/spread opposite sides same game'); continue
    if len(sel)>=NMAX or (len(sel)>=NMIN and math.prod(1/s['ask'] for s in sel)>=POSTED): break
_ovr={t:round(len([x for x in sel if x['ticker'] in S])/max(1,min(len(S),len(sel))),3) for t,S in FILLED_SETS.items()}
if _ovr and max(_ovr.values())>OVMAX: print('GUARD overlap vs filled >',OVMAX,_ovr,'-> not building'); sys.exit(5)
CBB_PAIRS={g:pair_type(v) for g,v in cbbg.items()}
for l in sel:
    if l['sport']=='cbb': l['cbb_pair_type']=CBB_PAIRS[l['game']]
print('overlap_frac_vs_filled',_ovr,'cbb_pair_types',dict(collections.Counter(CBB_PAIRS.values())),'ov_skipped',OVSKIP)
try: sel,_grep,_gpull=guards.run_pre_rfq(sel,DRY)
except guards.GuardError as _e: print('GUARD refuse:',_e); sys.exit(4)
pa=math.prod(l['ask'] for l in sel); cj=math.prod(l['cal_use'] for l in sel); mj=math.prod(l['model_p'] for l in sel); aj=math.prod(l['p_adj'] for l in sel); a1=math.prod(max(0.01,l['ask']-0.01) for l in sel)
outside=any(l['ask']<0.825 for l in sel)
# Same-game NCAAB dependence audit: ask joint unchanged; model/cal joints stay
# independent unless a measured bucket's upper CI is < 0.98 (current table: none).
_dep={'multiplier':1.0,'n_pairs':0,'n_applied':0,'pairs':[],'error':None}
try:
    from research.codex_manager.ncaab_pair_dependence.dep_ratio import adjust_joints
    _adj=adjust_joints(mj,cj,aj,sel)
    mj,cj,aj=_adj['model_joint'],_adj['cal_joint'],_adj['adj_model_joint']
    _info=_adj['pair_dependence']
    _dep={'multiplier':_adj['pair_dependence_multiplier'],'n_pairs':_info['n_pairs'],'n_applied':_info['n_applied'],
          'pairs':[{k:p.get(k) for k in ('game','pair_type','role','d_total','d_spread','T_leg','S_leg','applied_ratio')} for p in _info['pairs']],
          'error':None}
    if _dep['multiplier']!=1.0:
        print('pair-dependence multiplier',_dep['multiplier'],'applied',_dep['n_applied'],'of',_dep['n_pairs'],'pairs')
    elif _dep['n_pairs']:
        print('pair-dependence logged',_dep['n_pairs'],'same-game CBB pairs; multiplier 1.0 (no upper CI < 0.98)')
except Exception as _e:
    _dep['error']=str(_e)
    print('pair-dependence adjust skipped:',_e)
# Honest label + assert: every accepted leg must clear the floor variable its floor_rule names. Gates are not loosened.
for l in sel:
    rule=l.get('floor_rule')
    if l['sport'] in ('nba','nhl'):
        assert rule=='p_adj_ge_floor' and l['p_adj']>=F, (l.get('ticker'),l['sport'],rule,l['p_adj'],F)
    elif l['sport']=='cbb':
        assert rule=='cal_use_ge_floor' and l['cal_use']>=F, (l.get('ticker'),l['sport'],rule,l['cal_use'],F)
    else:
        raise AssertionError(('unknown sport for floor_rule',l.get('ticker'),l['sport'],rule))
FLOOR_RULE='+'.join(sorted({l['floor_rule'] for l in sel}))
print(TAG,'floor',F,'target',TGT,'legs',len(sel),dict(collections.Counter(l['sport'] for l in sel)),'games',len({l['game'] for l in sel}),'posted',round(1/pa,1),'ask_joint',f'{pa:.5f}','bias_joint',f'{cj:.5f}','raw_joint',f'{mj:.5f}','adj_model_joint',f'{aj:.5f}','joint@ask-.01',f'{a1:.5f}','outside_gate',outside,'overlap',_grep['overlap'],'inj_dropped',_grep['inj_dropped'])
# LOG-ONLY (Dec 9): per-leg cal_source label next to build5's existing cal_use / cal_p (exp157 v2.2 cal_of = cal_use else cal_p). Values unchanged.
try:
    for l in sel:
        if l.get('cal_source') is None:
            l['cal_source']=('cbb_cal_use_min_ask_pcal' if l['sport']=='cbb' else 'build5_policy_cal_use') if l.get('cal_use') is not None else ('p_cal' if l.get('cal_p') is not None else 'none')
except Exception as _e: print('cal logging error (ignored)',type(_e).__name__)
for l in sel: print('  ',l['sport'],l['game'],l['tip'][11:16],l['leg'][:46],l['market'],l['line'],l['side'],'ask',l['ask'],'sp',l['spread'],'p_adj',round(l['p_adj'],3),'raw',round(l['model_p'],3))
if len(sel)<NMIN: print('too few legs'); sys.exit(5)
if 1/pa<float(os.environ.get('MINPOSTED_FRAC','0.8'))*TGT: print('posted %.1f below %.0f%% of target %d -> not building (pool exhausted)'%(1/pa,100*float(os.environ.get('MINPOSTED_FRAC','0.8')),TGT)); sys.exit(5)
if DRY: sys.exit()
s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=l['ticker'],event_ticker=l['ev'],side=l['side']) for l in sel],with_market_payload=False))
if s!=200: print('create fail',s,str(j)[:600]); sys.exit(2)
mt=j['market_ticker']; s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
if s not in(200,201): print('rfq fail',s,r); sys.exit(3)
R=json.load(open('rfqs.json')) if os.path.exists('rfqs.json') else {}
legs=[dict({k:v for k,v in l.items() if k not in('grp','pkey')},live_ask=l['ask'],live_bid=l['bid']) for l in sel]
R[TAG]=dict(reuse=REUSE,reused_legs=[l['ticker'] for l in sel if l['ticker'] in USED|PEND],reuse_note=('REUSE=1: distinct-leg pool exhausted for this cell, legs reused from filled tickets' if REUSE else None),build_env={k:os.environ.get(k) for k in ('MINTIP_PT','REUSE','MODEL_FLOOR','TARGET_MULT','NHLMAXASK','CUTS','MAXPG','SORT','FLOOR','TARGET','POSTED','NMIN','NMAX','EXGAMES','ONLY','AVOID_PENDING','MINLEAD','PLACER_ID')},model_floor=F,target_multiple=TGT,floor_test=int(round(F*100)),corr_firm_avoid_drops=CORR_DROPS,rank_ask=RANK_ASK,ask_ceil=guards.ask_ceil(),cbb_totals_yes_exclude=guards.cbb_totals_yes_excluded(),pool_filter_drops=guards.pool_filter_drops(),target_band=[10,50],slate_date=receipt_slate([l['ticker'] for l in sel],_SLATE),floor_rule=FLOOR_RULE,paper=False,tag=TAG,base=TAG[:-1],n_legs=len(sel),games=sorted({l['game'] for l in sel}),legs=legs,mve=mt,rfq=r['id'],tc=TC,
  posted_mult=round(1/pa,2),ask_joint=pa,cal_joint=cj,bias_joint=cj,model_joint=mj,raw_joint=mj,adj_model_joint=aj,joint_at_ask_minus_001=a1,outside_risk_gate=outside,exp_miss=round(sum(1-l['p_adj'] for l in sel),3),pair_dependence_multiplier=_dep['multiplier'],pair_dependence=_dep,
  inj_base=(_gpull['status'] if _gpull else {}),leg_set_hash=guards.leg_set_hash(sel),max_overlap_filled=_grep['overlap'],overlap_frac_vs_filled=_ovr,cbb_pair_types=CBB_PAIRS,blindspots_rules_1125='pair ban dropped 11:40 (15e289c08); shared<=50% vs every filled Dec 4 ticket',ts_rfq=datetime.now(PT).isoformat(timespec='seconds'),label='forced attempt (uncalibrated joint; corrected EV<1)',pool_built=NB['built_pt'],official_pdf=NB['rep'],snap=NB['snap'])
json.dump(R,open('rfqs.json','w'),default=str)
open(LOG,'a').write(json.dumps(dict(ts_pt=R[TAG]['ts_rfq'],source=os.path.basename(os.path.dirname(os.path.abspath(__file__))),event='rfq_variant',tag=TAG,mve=mt,ticker=mt,rfq=r['id'],tc=TC,n_legs=len(sel),posted_mult=R[TAG]['posted_mult'],cal_joint=cj,model_floor=F,target_multiple=TGT,floor_test=int(round(F*100)),legs=[dict(t=l['ticker'],side=l['side'],bid=l['bid'],ask=l['ask'],p_adj=l['p_adj'],cal_use=l['cal_use'],sport=l['sport']) for l in sel]),default=str)+'\n')
print('RFQ',TAG,r['id'],mt)
