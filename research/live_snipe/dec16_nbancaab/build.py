
import sys,csv,json,math,re,collections,subprocess
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe')
import kq
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
PT=ZoneInfo('America/Los_Angeles'); P='/trade-api/v2'; H='/workspace/master-betting/research/live_snipe/dec16_nbancaab/'
NOW=datetime.now(PT)
def sb(u): return json.loads(subprocess.run(['curl','-s',u],capture_output=True,text=True).stdout)
nba=sb('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261216')
nhl=sb('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261216')
print('NBA',[(e['shortName'],e['status']['type']['name']) for e in nba['events'] if e['date']>='2026-12-17T01:20'])
print('NHL',[(e['shortName'],e['date'][11:16],e['status']['type']['name']) for e in nhl['events']])
G=json.load(open('/workspace/master-betting/research/live_snipe/dec16_nba90_late/pool_G.json'))
T33=json.load(open('/workspace/master-betting/research/live_snipe/dec16_nba90_late/tickets.json'))['tickets']['D16_NBA90_LATE']['legs']
for c in T33: c['fam']='NBA_NO'
# NHL from leg pool
R=list(csv.DictReader(open('/workspace/master-betting/research/slate_planner/2026-12-16_leg_pool_1500.csv')))
NH=[]
for r in R:
    if r['sport']!='NHL' or r['game'] not in ('26DEC16NYICOL','26DEC16VANANA','26DEC16SJVGK'): continue
    if 'pettersson' in r['player'].lower(): continue
    if 'not listed' not in r['injury_status'].split(';')[0].lower(): continue
    t,sd=r['leg_id'].split('|')
    try: pc=float(r['model_p_cal'])
    except: continue
    if pc<0.80: continue
    hh,mm=re.match(r'(\d+):(\d+)',r['tip_pt']).groups(); tip=NOW.replace(hour=int(hh)%12+12,minute=int(mm),second=0,microsecond=0)
    NH.append(dict(t=t,ev='-'.join(t.split('-')[:2]),side=sd,player=r['player'],team=r['team'],game=r['game'],tip=tip.isoformat(),lg='nhl',sport='nhl',stat_type=r['market'],line=float(r['line'] or 0),model_p=float(r['model_p']),p_cal=pc,cal_status=r['cal_status'],inj=r['injury_status'],tier=r['tier'],ser=t.split('-')[0],fam='NHL_'+sd.upper()))
# NCAAB
NC=[]
for r in csv.DictReader(open('/workspace/master-betting/research/ncaab/calibration/calibrated_slate_preview_2026-12-16.csv')):
    fam={'SPREAD':'SPREAD_NO','TOTAL':'TOTAL_NO','GAME':'GAME_NO'}[r['market']]
    if r['side']!='NO': continue
    tip=datetime.fromisoformat(r['tip_pt'])
    if tip<NOW+timedelta(minutes=3): continue
    t=r['ticker']; p=float(r['model_p_raw'] or 0); ps=float(r['shadow_platt_p'] or 0) if r['shadow_platt_p'] else None
    NC.append(dict(t=t,ev='-'.join(t.split('-')[:2]),side='no',player='',team='',game=r['game'],tip=r['tip_pt'],lg='ncaab',sport='ncaab',stat_type=r['market'].lower(),line=float(r['line'] or 0),model_p=p,p_cal=(ps if ps else p),cal_status='UNCALIBRATED_NCAAB_OVERRIDE',inj='n/a team market',tier='',ser=t.split('-')[0],fam='NCAAB_'+fam,sub=r['yes_sub_title']))
ALL=NH+NC+[dict(c) for c in G]
EVS=sorted({c['ev'] for c in ALL}); M={}
def fe(ev):
    s,j=kq.req('GET',P+'/markets?event_ticker=%s&limit=200'%ev); return j.get('markets') or []
with ThreadPoolExecutor(8) as ex:
    for ms in ex.map(fe,EVS):
        for m in ms: M[m['ticker']]=m
qts=datetime.now(timezone.utc).isoformat()
def q(c):
    m=M.get(c['t'])
    if not m or m.get('status') not in ('active','open'): return None
    a=float(m.get(c['side']+'_ask_dollars') or 0); b=float(m.get(c['side']+'_bid_dollars') or 0)
    if not (0.90<=a<1.0) or a-b>0.20: return None
    c=dict(c); c.update(ask=a,bid=b,mid=round((a+b)/2,4),spread=round(a-b,3),quote_ts=qts,market=c['ser'],no_line_equality_risk=0.0,model_below_ask=c['p_cal']<a,alt_cal_p=a,cal_source=c['cal_status'],close_time=m.get('close_time'),exp=m.get('expected_expiration_time'))
    c.setdefault('sub',m.get('yes_sub_title') or c['t']); c.setdefault('k',0)
    return c
L=[x for x in (q(c) for c in ALL) if x]
for c in L:
    if c['lg']=='nba': c['fam']='NBA_NO'
# one per player-stat (nba/nhl) or game+family (ncaab): keep lowest ask >=0.90 (max mult) 
best={}
for c in L:
    key=(c['game'],c['fam'],c['player'],c['stat_type'])
    if c['lg']=='ncaab': key=(c['game'],c['fam'],c['stat_type'], c['t'].split('-')[-1] if c['fam']=='NCAAB_GAME_NO' else '')
    if c['lg']=='nhl' and c['side']=='yes': continue
    if key not in best or c['ask']<best[key]['ask']: best[key]=c
B=sorted(best.values(),key=lambda c:c['ask'])
# NCAAB game_no: only one side per game
seen=set(); B2=[]
for c in B:
    if c['fam']=='NCAAB_GAME_NO':
        if c['game'] in seen: continue
        seen.add(c['game'])
    B2.append(c)
B=B2
print('pool',len(B),collections.Counter(c['fam'] for c in B))
mult=1/math.prod(c['ask'] for c in B); print('max all legs mult',round(mult,1))
for n in (40,50,60,66,70):
    s=B[:n]; print(n, round(1/math.prod(c['ask'] for c in s),1))
json.dump(B,open(H+'pool.json','w'),indent=1,default=str)
