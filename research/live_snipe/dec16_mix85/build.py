import sys,csv,json,math,re,collections,subprocess
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe')
import kq
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
PT=ZoneInfo('America/Los_Angeles'); P='/trade-api/v2'; H='/workspace/master-betting/research/live_snipe/dec16_mix85/'
NOW=datetime.now(PT); AMIN=0.85
def sb(u): return json.loads(subprocess.run(['curl','-s',u],capture_output=True,text=True).stdout)
nba=sb('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261216')
nhl=sb('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261216')
ncb=sb('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates=20261216&groups=50&limit=300')
NBAOK={e['shortName'] for e in nba['events'] if e['status']['type']['name']=='STATUS_SCHEDULED'}
NHLOK={e['shortName'] for e in nhl['events'] if e['status']['type']['name']=='STATUS_SCHEDULED'}
print('NBA sched',NBAOK); print('NHL sched',NHLOK)
NCB_START=[datetime.fromisoformat(e['date'].replace('Z','+00:00')) for e in ncb['events'] if e['status']['type']['name']!='STATUS_SCHEDULED']
NCB_SCHED=[(e['shortName'],e['date']) for e in ncb['events'] if e['status']['type']['name']=='STATUS_SCHEDULED']
print('NCAAB sched',len(NCB_SCHED),sorted({d for _,d in NCB_SCHED})[:6])
lastStarted=max(NCB_START) if NCB_START else None
R=list(csv.DictReader(open('/workspace/master-betting/research/slate_planner/2026-12-16_leg_pool_1500.csv')))
ALL=[]
G={'26DEC16LALMIN':('LAL @ MIN',NBAOK,'nba'),'26DEC16SJVGK':('SJ @ VGK',NHLOK,'nhl')}
for r in R:
    if r['game'] not in G: continue
    sn,ok,lg=G[r['game']]
    if sn not in ok: continue
    t,sd=r['leg_id'].split('|')
    if sd!='no': continue
    if 'pettersson' in r['player'].lower(): continue
    if 'not listed' not in r['injury_status'].lower() or any(k in r['injury_status'].lower() for k in ('out','questionable','doubtful','day-to-day')): continue
    try: pc=float(r['model_p_cal'])
    except: continue
    if pc<0.80: continue
    hh,mm=re.match(r'(\d+):(\d+)',r['tip_pt']).groups(); tip=NOW.replace(hour=int(hh)%12+12,minute=int(mm),second=0,microsecond=0)
    ALL.append(dict(t=t,ev='-'.join(t.split('-')[:2]),side='no',player=r['player'],team=r['team'],game=r['game'],tip=tip.isoformat(),lg=lg,sport=lg,stat_type=r['market'],line=float(r['line'] or 0),model_p=float(r['model_p']),p_cal=pc,cal_status=r['cal_status'],inj=r['injury_status'],tier=r['tier'],ser=t.split('-')[0],fam=lg.upper()+'_NO'))
for r in csv.DictReader(open('/workspace/master-betting/research/ncaab/calibration/calibrated_slate_preview_2026-12-16.csv')):
    if r['side']!='NO': continue
    fam={'SPREAD':'SPREAD_NO','TOTAL':'TOTAL_NO','GAME':'GAME_NO'}.get(r['market'])
    if not fam: continue
    tip=datetime.fromisoformat(r['tip_pt'])
    if tip<NOW+timedelta(minutes=5): continue
    t=r['ticker']; p=float(r['model_p_raw'] or 0); ps=float(r['shadow_platt_p']) if r['shadow_platt_p'] else None
    ALL.append(dict(t=t,ev='-'.join(t.split('-')[:2]),side='no',player='',team='',game=r['game'],tip=r['tip_pt'],lg='ncaab',sport='ncaab',stat_type=r['market'].lower(),line=float(r['line'] or 0),model_p=p,p_cal=(ps if ps else p),cal_status='UNCALIBRATED_NCAAB_OVERRIDE',inj='n/a team market',tier='',ser=t.split('-')[0],fam='NCAAB_'+fam,sub=r['yes_sub_title']))
EVS=sorted({c['ev'] for c in ALL}); M={}
def fe(ev):
    s,j=kq.req('GET',P+'/markets?event_ticker=%s&limit=200'%ev); return j.get('markets') or []
with ThreadPoolExecutor(8) as ex:
    for ms in ex.map(fe,EVS):
        for m in ms: M[m['ticker']]=m
qts=datetime.now(timezone.utc).isoformat()
def q(c):
    m=M.get(c['t'])
    if not m or m.get('status')!='active': return None
    a=float(m.get(c['side']+'_ask_dollars') or 0); b=float(m.get(c['side']+'_bid_dollars') or 0)
    if not (AMIN<=a<1.0) or a-b>0.20: return None
    c=dict(c); c.update(ask=a,bid=b,mid=round((a+b)/2,4),spread=round(a-b,3),quote_ts=qts,market=c['ser'],no_line_equality_risk=0.0,model_below_ask=c['p_cal']<a,alt_cal_p=a,cal_source=c['cal_status'],close_time=m.get('close_time'),exp=m.get('expected_expiration_time'))
    c.setdefault('sub',m.get('yes_sub_title') or c['t']); c.setdefault('k',0)
    return c
L=[x for x in (q(c) for c in ALL) if x]
best={}
for c in L:
    key=(c['game'],c['fam'],c['player'],c['stat_type'])
    if c['lg']=='ncaab': key=(c['game'],c['fam'])
    if key not in best or c['ask']<best[key]['ask']: best[key]=c
B=sorted(best.values(),key=lambda c:c['ask'])
# assists-NO cap 2/team
ac=collections.Counter(); B2=[]
for c in B:
    if c['lg']=='nba' and c['stat_type']=='assists':
        if ac[c['team']]>=2: continue
        ac[c['team']]+=1
    B2.append(c)
B=B2
print('pool',len(B),collections.Counter(c['fam'] for c in B))
acc=1
for i,c in enumerate(B):
    acc/=c['ask']
    if acc>=480: print('reach500 at',i+1,round(acc,1)); break
print('max all',round(1/math.prod(c['ask'] for c in B),1))
json.dump(B,open(H+'pool.json','w'),indent=1,default=str)
