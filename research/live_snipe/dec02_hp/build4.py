"""Unified pool (NBA props w/ our model p + NCAAB legs w/ reliability-calibrated p) and ticket builder. usage: build2.py counts | build2.py TAGBASE mode N [--dry] [--excl BASES]"""
import json,sys,math,collections
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); TC=10600
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
NB=json.load(open('pool.json')); CB=json.load(open('../dec02_cbb/cbbpool.json'))
import os
GAP_MAX=0.15; THR=float(os.environ.get('THR','0.80'))
U=[]
BADG={'NYKMIL','TORSAS','MEMDET','DENPHI','CHABOS','TBMTL'}
import ladder
NB['legs']=[c for c in NB['legs'] if c['lg'] not in ('nba','nhl')]+ladder.reduce([c for c in NB['legs'] if c['lg'] in ('nba','nhl')]) if os.environ.get('LADDER','1')=='1' else NB['legs']
for c in NB['legs']:
    p=c['model_p']; sd=c.get('side','yes')
    if p<float(os.environ.get('TH','0.85')) or c['ask']>0.97 or c['game'] in BADG or (c['lg']=='nhl' and sd=='yes') or (c['lg']=='nba' and sd=='yes' and c['ask']>=0.95): continue
    U.append(dict(sport=c['lg'],ticker=c['t'],ev=c['ev'],game=c['game'],tip=c['tip'],leg=c['player'],team=c['team'],market=c['ser'],line=f"{c['k']}+",side=sd,ask=c['ask'],bid=c['bid'],model_p=p,cal_p=c['cal_p'],cal_use=ladder.policy_p(dict(c,side=sd,lg=c['lg'])),rank_p=p,fee=c['fee'],
      key=(c['lg'],c['game'],c['player'],c['ser']),pkey=(c['lg'],c['game'],c['player']),espn_status=c['espn_status'],off_status=c['off_status'],snap_status=c['snap_status'],fc_status=c['fc_status'],inj_age_min_at_tip=c['inj_age_min_at_tip'],fc_injury_fetched_at=c['fc_injury_fetched_at'],status=c['status']))
for c in CB:
    p=c['p_cal']
    if p<float(os.environ.get('TH','0.85')) or c['ask']>0.97 or c['game'] in BADG: continue
    grp='ST' if c['mkt'] in('ML','SPREAD') else 'TOT'
    U.append(dict(sport='cbb',ticker=c['t'],ev=c['ev'],game=c['game'],tip=c['tip'],leg=c['title'],team=c['teams'],market='KXNCAAMB'+c['mkt'],line=str(c.get('X','')),side='yes',ask=c['ask'],bid=c['bid'],model_p=c['model_p'],cal_p=p,cal_use=min(c['ask'],p),rank_p=p,fee=c['fee'],
      key=('cbb',c['game'],grp),pkey=('cbb',c['game'],grp),espn_status='n/a',off_status='n/a',snap_status='n/a',fc_status='n/a',inj_age_min_at_tip=None,fc_injury_fetched_at=None,status='active'))
if sys.argv[1]=='counts':
    print('pool legs passing 80%+/gap gate:',collections.Counter(u['sport'] for u in U),'nba games',len({u['game'] for u in U if u['sport']=='nba'}),'cbb games',len({u['game'] for u in U if u['sport']=='cbb'}))
    print('NBA model>=.8 (before gap gate):',sum(1 for c in NB['legs'] if c['lg']=='nba' and c['model_p']>=0.8),'; CBB p_cal>=.8 (before gate):',sum(1 for c in CB if c['p_cal']>=0.8))
    sys.exit()
base,mode,N=sys.argv[1],sys.argv[2],int(sys.argv[3]); DRY='--dry' in sys.argv
excl=set()
if '--excl' in sys.argv:
    try: R0=json.load(open('rfqs.json'))
    except Exception: R0={}
    for b in sys.argv[sys.argv.index('--excl')+1:]:
        for t,r in R0.items():
            if t.startswith(b): excl|={l['ticker'] for l in r['legs']}
# used legs from earlier filled tickets (all dec02 tickets) always excluded
for f in ():
    try: excl|={l['ticker'] for l in json.load(open(f+'.json'))['legs']}
    except Exception: pass
# tickets placed in later runs
import glob
USED=set()
for f in glob.glob('placed_*.json'):
    try: USED|={l['ticker'] for l in json.load(open(f))['legs']}
    except Exception: pass
BADT=set(x.strip() for x in open('bad_teams.txt')) if __import__('os').path.exists('bad_teams.txt') else set()
import guards
cand=[u for u in U if guards.price_ok(u)[0] and not (os.environ.get('EXNHL') and u['sport']=='nhl') and u['ticker'] not in excl and not (u['sport']=='nba' and u['team'] in BADT)]
if mode=='cbbmix': cand=[u for u in cand if u['sport']=='cbb' or True]
cand=sorted(cand,key=lambda u:(u['ticker'] in USED,-u['rank_p'],u['ask']))
sel=[];seen=set();pc=collections.Counter();sides={}
for u in cand:
    if u['key'] in seen: continue
    if u['sport'] in('nba','nhl') and (pc[u['pkey']]>=2 or sides.get(u['pkey'],u['side'])!=u['side']): continue
    if u['sport']=='cbb' and any(s['sport']=='cbb' and s['pkey']==u['pkey'] for s in sel): continue
    if mode=='cbbonly' and u['sport']!='cbb': continue
    sel.append(u);seen.add(u['key']);pc[u['pkey']]+=1;sides[u['pkey']]=u['side']
    if mode=='target':
        if len(sel)>=N or (os.environ.get('POSTED') and math.prod(1/s['ask'] for s in sel)>=float(os.environ['POSTED'])): break
    elif len(sel)>=N: break
import guards
try: sel,_grep,_gpull=guards.run_pre_rfq(sel,DRY)
except guards.GuardError as _e: print('GUARD refuse:',_e); sys.exit(4)
print('GUARDS price_dropped',len(_grep['price_dropped']),'inj_dropped',_grep['inj_dropped'],'max_overlap_with_filled',_grep['overlap'])
pa=math.prod(l['ask'] for l in sel); cj=math.prod(l['cal_use'] for l in sel); print('LEGS_PER',collections.Counter(l['sport'] for l in sel),'used_overlap',sum(1 for l in sel if l['ticker'] in USED),'ask_joint',math.prod(l['ask'] for l in sel)); mj=math.prod(l['model_p'] for l in sel)
print(base,'legs',len(sel),collections.Counter(l['sport'] for l in sel),'posted',round(1/pa,1),'joint',f'{cj:.5f}','model_joint',f'{mj:.5f}','exp_miss',round(sum(1-l['cal_use'] for l in sel),2),'games',len({l['game'] for l in sel}))
for l in sel: print('  ',l['sport'],l['team'][:28],l['leg'][:40],l['line'],'ask',l['ask'],'p',round(l['cal_use'],3))
if DRY: sys.exit()
games=sorted({l['game'] for l in sel})
s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=l['ticker'],event_ticker=l['ev'],side=l.get('side','yes')) for l in sel],with_market_payload=False))
if s!=200: print('create fail',s,str(j)[:600]); sys.exit(2)
mt=j['market_ticker']; s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
if s not in(200,201): print('rfq fail',s,r); sys.exit(3)
try: R=json.load(open('rfqs.json'))
except Exception: R={}
vt=base+'a'
legs=[dict(l,live_ask=l['ask'],live_bid=l['bid']) for l in sel]
R[vt]=dict(model_floor=(float(os.environ['MODEL_FLOOR']) if os.environ.get('MODEL_FLOOR') else None),target_multiple=(int(os.environ['TARGET_MULT']) if os.environ.get('TARGET_MULT') else None),slate_date=datetime.now(PT).strftime('%Y-%m-%d'),paper=False,tag=vt,base=base,n_legs=len(sel),games=games,legs=legs,mve=mt,rfq=r['id'],tc=TC,posted_mult=round(1/pa,2),ask_joint=pa,cal_joint=cj,model_joint=mj,raw_joint=mj,exp_miss=round(sum(1-l['cal_use'] for l in sel),3),inj_base=(_gpull['status'] if _gpull else {}),leg_set_hash=guards.leg_set_hash(sel),ts_rfq=datetime.now(PT).isoformat(timespec='seconds'),label='forced attempt',pool_built=NB['built_pt'],official_pdf=NB['rep'],snap=NB['snap'])
json.dump(R,open('rfqs.json','w'),default=str)
open(LOG,'a').write(json.dumps(dict(ts_pt=R[vt]['ts_rfq'],source='dec02_hp_forced',event='rfq_variant',tag=vt,mve=mt,ticker=mt,rfq=r['id'],tc=TC,n_legs=len(sel),posted_mult=R[vt]['posted_mult'],cal_joint=cj,legs=[dict(t=l['ticker'],bid=l['bid'],ask=l['ask'],p=l['cal_use'],sport=l['sport']) for l in sel]),default=str)+'\n')
print('RFQ',vt,r['id'])
