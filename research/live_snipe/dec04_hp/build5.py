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
NMIN=int(os.environ.get('NMIN','2')); NMAX=int(os.environ.get('NMAX','70')); MAXPG=int(os.environ.get('MAXPG','99'))
EXG=set(x for x in os.environ.get('EXGAMES','').split(',') if x); ONLY=set(os.environ.get('ONLY','nba,nhl,cbb').split(','))
TAG=sys.argv[1]; DRY='--dry' in sys.argv
NOW=datetime.now(timezone.utc); MINLEAD=timedelta(minutes=int(os.environ.get('MINLEAD','40')))
_h,_m=[int(x) for x in os.environ.get('MINTIP_PT','00:00').split(':')]; TIPFLOOR=datetime.now(PT).replace(hour=_h,minute=_m,second=0,microsecond=0).astimezone(timezone.utc)   # legs from games tipping before this PT clock time are skipped
REUSE=os.environ.get('REUSE','0')=='1'
NB=json.load(open('pool.json')); CB=json.load(open('cbbpool.json'))
# Logging only: sportsbook main line on each prop leg. Never used for filters, policy_p, or selection.
_MLX=main_line_log.load_index([g.get('eid') for g in NB.get('games',{}).values() if isinstance(g,dict) and g.get('eid')])
_ASOF=datetime.now(timezone.utc).isoformat()
def _ml(c):
    return main_line_log.for_pool_leg(c, _MLX, games=NB.get('games') or {}, asof=_ASOF)
# Logging only: book_nb / model_incumbent / model_source (daily_plan QuoteIndex + blended) plus ts_quote / lead_h. Never used for filters, policy_p, or selection.
_SLATE=(os.environ.get('SLATE_DATE') or (NB.get('built_pt') or '')[:10] or datetime.now(PT).strftime('%Y-%m-%d'))
_TSQ=NB.get('asks_refetched_pt') or NB.get('built_pt')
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
U=[]
for c in NB['legs']:
    if c['lg']=='nba' and c['team'] in BADT: continue
    lg=c['lg']; sd=c['side']; a=c['ask']; b=c['bid'] or 0
    if lg not in ONLY or c['game'] in EXG: continue
    if datetime.fromisoformat(c['tip'])<NOW+MINLEAD or datetime.fromisoformat(c['tip'])<TIPFLOOR: continue
    if lg=='nhl' and sd=='yes': continue
    if lg=='nhl' and a>float(os.environ.get('NHLMAXASK','0.895')): continue   # R4 002c96813: NHL points NO at ask>=0.90 hit ~10.5pp under ask
    if c['model_p'] is None or c['model_p']>=0.95: continue
    if c['p_adj']<F: continue
    if os.environ.get('CUTS','1')=='1' and ((lg=='nba' and sd=='no' and c['p_adj']>=0.90) or ('PRA' in c['ser'] and a>=0.90)): continue   # Strategy Lab Dec 3: avoid NBA NO cal>=.90 and .90+ PRA
    if F>=0.80 and c['model_p']<MINRAW.get((lg,c['ser'],sd),0.81): continue
    if sd=='yes' and not (0.25<=a<0.95): continue
    if a>0.94 or a<0.50: continue
    if not b or a-b>0.03 or (c.get('ask_size') or 0)<10: continue
    U.append(dict(sport=lg,ticker=c['t'],ev=c['ev'],game=c['game'],tip=c['tip'],leg=c['player'],team=c['team'],market=c['ser'],line=f"{c['k']}+",side=sd,ask=a,bid=b,spread=round(a-b,3),ask_size=c.get('ask_size'),
      model_p=c['model_p'],p_adj=c['p_adj'],shrink_mult=c['shrink_mult'],shrink_cell=c['shrink_cell'],cal_p=c['p_adj'],cal_use=policy_p(lg,sd,a),fee=kalshi_taker_fee(a,1),
      grp=(lg,c['game'],c['player'],c['ser']),pkey=(lg,c['game'],c['player']),espn_status=c['espn_status'],off_status=c['off_status'],snap_status=c['snap_status'],fc_status=c['fc_status'],
      inj_age_min_at_tip=c['inj_age_min_at_tip'],fc_injury_fetched_at=c['fc_injury_fetched_at'],status=c['status'],floor_rule='p_adj_ge_floor',**_ml(c),**_diag(c)))
for c in CB:
    if 'cbb' not in ONLY or c['game'] in EXG or c['p_cal'] is None: continue
    if datetime.fromisoformat(c['tip'])<NOW+MINLEAD or datetime.fromisoformat(c['tip'])<TIPFLOOR: continue
    a=c['ask']; b=c['bid'] or 0; sd=c['bet_side']
    # Blindspots 2026-12-04: CBB cal_use is min(ask, p_cal_regular), not the ask. Floor still applies to cal_use.
    # Haircut (conservative; Exp 166 decides after Dec 4): spread and total get 0.02 off; moneylines stay at min(ask, p_cal).
    cal_use=min(a, c['p_cal'])
    if c['mkt'] in ('SPREAD','TOTAL'):
        cal_use=cal_use-0.02
    if c['model_p']>=0.999 or cal_use<F or a>0.94 or a<0.50 or not b or a-b>0.03: continue
    if c['p_cal']-a>0.15: continue   # model far above market on a game line = known overconfidence (research/cbb/reliability.csv spread/total rows)
    grp='ST' if c['mkt'] in('ML','SPREAD') else 'TOT'
    U.append(dict(sport='cbb',ticker=c['t'],ev=c['ev'],game=c['game'],tip=c['tip'],leg=f"{c['teams']} {c['mkt']} {c.get('X','')} {sd} ({c.get('yes_sub','')})",team=c['teams'],market='KXNCAAMB'+c['mkt'],line=str(c.get('X','')),side=sd,ask=a,bid=b,spread=round(a-b,3),
      ask_size=(c.get('ask_size') if sd=='yes' else c.get('no_ask_size')),model_p=c['model_p'],p_adj=c['p_cal'],shrink_mult=None,shrink_cell='cbb_reliability_regular',cal_p=c['p_cal'],cal_use=cal_use,fee=kalshi_taker_fee(a,1),floor_rule='cal_use_ge_floor',
      grp=('cbb',c['game'],grp),pkey=('cbb',c['game'],grp),espn_status='n/a',off_status='n/a',snap_status='n/a',fc_status='n/a',inj_age_min_at_tip=None,fc_injury_fetched_at=None,status='active',main_line=None,dist_below_main=None,book_home_spread=c.get('book_home_spread'),book_total=c.get('book_total'),book_home=c.get('book_home'),book_away=c.get('book_away'),book_line_source=c.get('book_line_source'),book_line_fetched_at=c.get('book_line_fetched_at'),**leg_diag_log.for_cbb_leg(c, default_ts_quote=c.get('ask_refetched_pt'))))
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
for f in glob.glob('placed_*.json'):
    try: SHARE.update({l['ticker'] for l in json.load(open(f))['legs']})
    except Exception: pass
for t,r in R.items():
    if t[:-1]!=TAG[:-1] and not glob.glob(f'placed_{t[:-1]}*.json') and not os.path.exists(f'skip_{t[:-1]}.flag'): SHARE.update({l['ticker'] for l in r['legs']})
MAXSHARE=int(os.environ.get('MAXSHARE','4'))
U=[u for u in U if SHARE[u['ticker']]<MAXSHARE]
cand=[u for u in U if REUSE or u['ticker'] not in USED|PEND]
REUSED=[u['ticker'] for u in cand if u['ticker'] in USED|PEND]
# ladder: one rung per group, highest model p (p_adj), tie -> higher ask
G={}
for u in cand: G.setdefault(u['grp'],[]).append(u)
lad=[]; ladlog={}
for k,g in G.items():
    best=max(g,key=lambda u:(round(u['p_adj'],3),u['ask']))
    lad.append(dict(best,rungs_considered=[(u['ticker'].rsplit('-',1)[-1],u['side'],round(u['p_adj'],3),u['ask'],u['spread'],u['ask_size']) for u in sorted(g,key=lambda u:-u['p_adj'])],
                    rung_why=f"highest model p_adj {best['p_adj']:.3f} >= floor {F} among {len(g)} unused rungs (ask {best['ask']}, spread {best['spread']}, size {best['ask_size']})"))
def score(u): return (u['ask']>=0.825, u['spread']<=0.02, round(u['cal_use']/u['ask'],3), u['p_adj']-u['ask']-u['fee'], u['ask'])
lad=sorted(lad,key=lambda u:(u['ticker'] in USED|PEND,)+tuple(-x if isinstance(x,(int,float)) else x for x in score(u))) if os.environ.get('SORT','gate') not in ('cheap','cbbfirst') else sorted(lad,key=lambda u:((u['sport']!='cbb') if os.environ.get('SORT')=='cbbfirst' else False,u['ticker'] in USED|PEND,u['ask'],-(u['spread']<=0.02),-u['p_adj']))   # Dec 4 cbbfirst: makers quote CBB legs near posted and discount NHL points NO heavily   # cheap = fewest legs (Strategy Lab Exp153)
sel=[];pg=collections.Counter();pc=collections.Counter();sides={}
# Dec 4 11:25 Blindspots (2026-12-04_ncaab-over-plus-no-blowout-dependence): NCAAB one leg per game, or the positively correlated pair TOTAL-YES + SPREAD-YES only.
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
    if u['sport'] in('nba','nhl') and (pc[u['pkey']]>=2 or sides.get(u['pkey'],u['side'])!=u['side']): continue
    if os.environ.get('CBB_PAIR_RULE','0')=='1' and not cbb_pair_ok(u): continue   # 11:25 pair ban DROPPED 11:40 (Codex Manager 15e289c08: TOTAL-YES+SPREAD-NO joint/product ~1.0); CBB_PAIR_RULE=1 restores
    # overlap: a reused leg is allowed only if, even at NMIN-sized final ticket, shared stays <= OVMAX of the smaller
    if any(u['ticker'] in S and (len([x for x in sel if x['ticker'] in S])+1) > OVMAX*min(len(S),max(NMIN,len(sel)+1)) for S in FILLED_SETS.values()): OVSKIP+=1; continue
    sel.append(u); pg[u['game']]+=1; pc[u['pkey']]+=1; sides[u['pkey']]=u['side']
    if u['sport']=='cbb': cbbg.setdefault(u['game'],[]).append(u)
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
R[TAG]=dict(reuse=REUSE,reused_legs=[l['ticker'] for l in sel if l['ticker'] in USED|PEND],reuse_note=('REUSE=1: distinct-leg pool exhausted for this cell, legs reused from filled tickets' if REUSE else None),build_env={k:os.environ.get(k) for k in ('MINTIP_PT','REUSE','MODEL_FLOOR','TARGET_MULT','NHLMAXASK','CUTS','MAXPG','SORT','FLOOR','TARGET','POSTED','NMIN','NMAX','EXGAMES','ONLY','AVOID_PENDING','MINLEAD','PLACER_ID')},model_floor=F,target_multiple=TGT,floor_test=int(round(F*100)),slate_date='2026-12-04',floor_rule=FLOOR_RULE,paper=False,tag=TAG,base=TAG[:-1],n_legs=len(sel),games=sorted({l['game'] for l in sel}),legs=legs,mve=mt,rfq=r['id'],tc=TC,
  posted_mult=round(1/pa,2),ask_joint=pa,cal_joint=cj,bias_joint=cj,model_joint=mj,raw_joint=mj,adj_model_joint=aj,joint_at_ask_minus_001=a1,outside_risk_gate=outside,exp_miss=round(sum(1-l['p_adj'] for l in sel),3),pair_dependence_multiplier=_dep['multiplier'],pair_dependence=_dep,
  inj_base=(_gpull['status'] if _gpull else {}),leg_set_hash=guards.leg_set_hash(sel),max_overlap_filled=_grep['overlap'],overlap_frac_vs_filled=_ovr,cbb_pair_types=CBB_PAIRS,blindspots_rules_1125='pair ban dropped 11:40 (15e289c08); shared<=50% vs every filled Dec 4 ticket',ts_rfq=datetime.now(PT).isoformat(timespec='seconds'),label='forced attempt (uncalibrated joint; corrected EV<1)',pool_built=NB['built_pt'],official_pdf=NB['rep'],snap=NB['snap'])
json.dump(R,open('rfqs.json','w'),default=str)
open(LOG,'a').write(json.dumps(dict(ts_pt=R[TAG]['ts_rfq'],source='dec04_hp',event='rfq_variant',tag=TAG,mve=mt,ticker=mt,rfq=r['id'],tc=TC,n_legs=len(sel),posted_mult=R[TAG]['posted_mult'],cal_joint=cj,model_floor=F,target_multiple=TGT,floor_test=int(round(F*100)),legs=[dict(t=l['ticker'],side=l['side'],bid=l['bid'],ask=l['ask'],p_adj=l['p_adj'],cal_use=l['cal_use'],sport=l['sport']) for l in sel]),default=str)+'\n')
print('RFQ',TAG,r['id'],mt)
