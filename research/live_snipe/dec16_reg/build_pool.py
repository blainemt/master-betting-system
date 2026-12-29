"""Dec 16 2026 Bet Placer builder: requote calibrated pool (slate_planner 2:59 PM PT rerun), screen, write pool + ticket plan."""
import sys,os,csv,json,math,re,collections
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe')
import kq
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); P='/trade-api/v2'; H='/workspace/master-betting/research/live_snipe/dec16_reg'
NOW=datetime.now(PT)
POOL='/workspace/master-betting/research/slate_planner/2026-12-16_leg_pool_1500.csv'
SER={'points':'PTS','rebounds':'REB','assists':'AST','threes':'3PT'}
FC=json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-16.json'))['players']
FCL={k.lower():v for k,v in FC.items()}
MK={'points':'player_points','rebounds':'player_rebounds','assists':'player_assists','threes':'player_threes'}
def f(x):
    try: return float(x)
    except: return None
R=list(csv.DictReader(open(POOL))); drops=collections.Counter(); C=[]
for r in R:
    t,sd=r['leg_id'].split('|'); pl=r['player']; pc=f(r['model_p_cal']); p=f(r['model_p']); line=f(r['line'])
    if 'pettersson' in pl.lower(): drops['pettersson']+=1; continue
    if r['sport'] not in ('NBA','NHL'): drops['sport']+=1; continue
    if pc is None or pc<0.80 or r['cal_status']!='family_table_shrink': drops['cal']+=1; continue
    if p is None or p<0.50: drops['rawp']+=1; continue
    if r['market']=='threes' and sd=='no' and line is not None and line+0.5<=5: drops['threesNO<=5']+=1; continue
    if r['market']=='assists' and pc<0.88: drops['assists<0.88']+=1; continue
    hh,mm=re.match(r'(\d+):(\d+)',r['tip_pt']).groups(); tip=NOW.replace(hour=int(hh)%12+12,minute=int(mm),second=0,microsecond=0)
    if tip<=NOW: drops['started']+=1; continue
    C.append(dict(t=t,ev=t.rsplit('-',1)[0].rsplit('-',1)[0] if False else '-'.join(t.split('-')[:2]),side=sd,player=pl,team=r['team'],game=r['game'],tip=tip.isoformat(),lg=r['sport'].lower(),sport=r['sport'].lower(),stat_type=r['market'],line=line,k=int(line+0.5),model_p=p,p_cal=pc,cal_status=r['cal_status'],inj=r['injury_status'],tier=r['tier']))
# live requote by event
EVS=sorted({c['ev'] for c in C}); Q={}
for ev in EVS:
    s,m=kq.req('GET',f'{P}/markets?event_ticker={ev}&limit=500'); qt=datetime.now(timezone.utc)
    if s!=200: print('quote fail',ev,s); continue
    for x in m.get('markets',[]): Q[x['ticker']]=(x,qt)
out=[]
for c in C:
    if c['t'] not in Q: drops['no_live_quote']+=1; continue
    x,qt=Q[c['t']]
    if x.get('status') not in ('active','open'): drops['not_open']+=1; continue
    a=f(x.get(c['side']+'_ask_dollars')); b=f(x.get(c['side']+'_bid_dollars'))
    if not a or not b: drops['no_px']+=1; continue
    if not (0.85<=a<0.95): drops['ask_band']+=1; continue
    if a-b>0.20: drops['spread>20c']+=1; continue
    if c['p_cal']>a+0.05: drops['gap_veto']+=1; continue
    v=FCL.get(c['player'].lower()) if c['lg']=='nba' else None; eq=None
    if v and MK[c['stat_type']] in v.get('markets',{}):
        pm=v['markets'][MK[c['stat_type']]]['pmf']; eq=round(pm[c['k']] if c['side']=='no' and c['k']<len(pm) else (pm[c['k']] if c['k']<len(pm) else 0),4)
        st=str(v.get('injury_effective_status') or '').lower()
        if st not in ('','active','none','available','null','not listed'): drops['fc_inj']+=1; continue
    c.update(ask=a,bid=b,mid=round((a+b)/2,4),quote_ts=qt.isoformat(),spread=round(a-b,3),ser=c['t'].split('-')[0],sub=f"{c['player']}: {c['k']}+",no_line_equality_risk=eq,model_below_ask=c['p_cal']<a,market=c['t'].split('-')[0],cal_source=c['cal_status'])
    out.append(c)
print('cands',len(C),'live ok',len(out),dict(drops))
print(collections.Counter((c['lg'],c['stat_type'],c['side']) for c in out))
json.dump(dict(built_pt=NOW.isoformat(),legs=out),open(H+'/pool_live.json','w'),indent=0)
