# Oct 30 Dabble: 2 slips x 20 ranked picks (top 16 intended). From moreless_2026-10-30 contracts (current Dabble line,
# injury-gated, pregame). Rank by calibrated score. Exclusions: NHL SOG Less (raw>=85% hit 13/21 vs 89.5% Model),
# known model-minus-book gap >=15pp. One pick per player per slip, max 2 per game per slip; slip 2 uses no slip-1 top-16 player.
import json,sys
from datetime import datetime,timezone
src=sys.argv[1] if len(sys.argv)>1 else '/workspace/master-betting/research/loop_runs/moreless_2026-10-30/preview_contracts_handoff.json'
a=json.load(open(src)); now=datetime.now(timezone.utc)
def ok(r):
    if not (r.get('injury_soft_ok') and r.get('rankable')) or r.get('injury_blocked'): return False
    if datetime.fromisoformat(r['start_utc'].replace('Z','+00:00'))<=now: return False
    if r['league']=='nhl' and r['stat']=='shots_on_goal' and r['side']=='under': return False
    if r.get('gap') is not None and r['gap']>=.15: return False
    # moreless_2026-10-30 60-70% band audit: overrated cohorts (upper hit-minus-Model CI < 0)
    if r['league']=='nba' and r['side']=='under' and r['stat']=='rebounds': return False   # 57.0% vs 64.2%
    if r['league']=='nba' and r['side']=='over' and r['stat'] in ('points','points_rebounds_assists'): return False  # 37.8% / 50.0%
    return r.get('calibrated') is not None
pool=sorted([r for r in a if ok(r)],key=lambda r:-r['calibrated'])
def slip(exclude):
    out=[];pl=set();g={}
    for r in pool:
        if r['player'] in pl or r['player'] in exclude or g.get(r['event_id'],0)>=2: continue
        out.append(r);pl.add(r['player']);g[r['event_id']]=g.get(r['event_id'],0)+1
        if len(out)==20: break
    return out
s1=slip(set()); s2=slip({r['player'] for r in s1[:16]})
def fmt(r,i): return dict(rank=i,player=r['player'],game=r['game'],start_pt=r['start_pt'],pick=('More' if r['side']=='over' else 'Less'),line=r['line'],stat=r['stat'],model=round(r['model'],4),calibrated=round(r['calibrated'],4),book_no_vig=r.get('book_no_vig'),gap=r.get('gap'),exp_min=r.get('expected_minutes'),injury=r.get('injury_status_display'),line_captured=r['board_fetched_at'])
import math
def pb(ps):
    d=[1.0]
    for p in ps:
        n=[0.0]*(len(d)+1)
        for k,v in enumerate(d): n[k]+=v*(1-p); n[k+1]+=v*p
        d=n
    return d
# PrizePicks 6-pick Flex: top 6 by calibrated, one per game, distinct players
flex=[];gs=set();pl=set()
for r in pool:
    if r['event_id'] in gs or r['player'] in pl: continue
    flex.append(r);gs.add(r['event_id']);pl.add(r['player'])
    if len(flex)==6: break
dist=pb([r['calibrated'] for r in flex])
res_flex=dict(picks=[fmt(r,i+1) for i,r in enumerate(flex)],p6=dist[6],p5=dist[5],p4=dist[4],exp_per_dollar=25*dist[6]+2*dist[5]+0.4*dist[4])
res={'prizepicks_flex':res_flex}
for k,s in (('slip1',s1),('slip2',s2)):
    top=[x['calibrated'] for x in s[:16]]
    res[k]=dict(picks=[fmt(r,i+1) for i,r in enumerate(s)],p_16_of_16=math.prod(top),mean_cal_top16=sum(top)/len(top))
res['built_at']=now.isoformat();res['source']=src;res['pool']=len(pool)
json.dump(res,open('dabble_slips.json','w'),indent=1)
for k in ('slip1','slip2'):
    print(k,'P(16/16) indep %.4f%%'%(res[k]['p_16_of_16']*100),'mean cal %.1f'%(res[k]['mean_cal_top16']*100))
    for p in res[k]['picks']: print('  %2d %-24s %-8s %s %-5s %s %s cal %.1f raw %.1f'%(p['rank'],p['player'],p['game'],p['start_pt'],p['pick'],p['line'],p['stat'],p['calibrated']*100,p['model']*100))

f=res['prizepicks_flex'];print('FLEX P6 %.2f%% P5 %.2f%% P4 %.2f%% exp/$ %.3f'%(f['p6']*100,f['p5']*100,f['p4']*100,f['exp_per_dollar']))
for p in f['picks']: print('  ',p['player'],p['game'],p['start_pt'],p['pick'],p['line'],p['stat'],'cal %.1f'%(p['calibrated']*100))
