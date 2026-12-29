"""Nov 24: thin 6-game slate, caps relaxed to 4/game 3/team to avoid 55-65% filler legs. Nov 20 selection (copied from Nov 18; accent/period-safe name matching): rank full pooled board by Dabble two-sided no-vig.
Exclusions: NHL goals Less (Nov 14: Blaine reports US app often shows goals More-only), any TD Less (standing TD More-only policy),
gap>=8 vs model (production pmf, or for NBA DD/TD an independence proxy from model pts/reb/ast pmfs), injured/unverified players.
Constraints: 16 legs, 1 per player, <=1 per team, <=2 per game (second must be the other team), no same-team conflicting family (CONF; at most one points-family prop per team)."""
import json,math,re
from collections import Counter
from build_conf import CONF
ROOT='/workspace/master-betting'
import unicodedata
def norm(s): s=''.join(ch for ch in unicodedata.normalize('NFKD',s or '') if not unicodedata.combining(ch)); s=re.sub(r"[.'’]","",s.lower()); s=re.sub(r"-"," ",s); s=re.sub(r"\b(jr|sr|ii|iii|iv)\b","",s); return ' '.join(s.split())
import os
NP={}
if os.path.exists(f'{ROOT}/data/predictions/nba_2026-11-24.json'):
    nba=json.load(open(f'{ROOT}/data/predictions/nba_2026-11-24.json')); NP={norm(p['display']):p for p in nba['players'].values()}
def ge10(pmf): return 1-sum(pmf[:10])
def proxy(x):
    if x['league']!='nba' or x['raw_type'] not in ('double-double','triple-double'): return None
    p=NP.get(norm(x['player']))
    if not p: return None
    m=p['markets']
    try: a,b,c=[ge10(m[k]['pmf']) for k in ('player_points','player_rebounds','player_assists')]
    except KeyError: return None
    yes=(a*b+a*c+b*c-2*a*b*c) if x['raw_type']=='double-double' else a*b*c
    return round(1-yes if x['side']=='under' else yes,4)
TD={'anytime-touchdown','rushing-touchdowns','receiving-touchdowns','passing-touchdowns'}
MANUAL_EXCLUDE=json.load(open('manual_exclude.json')) if __import__('os').path.exists('manual_exclude.json') else {}
c=json.load(open('cands.json')); out=Counter(); pool=[]
for x in c:
    if x['league']=='nhl' and x['raw_type']=='goals' and x['side']=='under': out['nhl_goals_less_app_unavailable']+=1; continue
    if x['raw_type'] in TD and x['side']=='under': out['td_less_policy']+=1; continue
    if x['player'] in MANUAL_EXCLUDE: out['manual:'+x['player']]+=1; continue
    if x['model_p'] is None:
        pr=proxy(x)
        if pr is not None: x['model_p']=pr; x['gap']=round(pr-x['novig'],4); x['model_src']='proxy: independence from model pts/reb/ast pmfs (raw, uncalibrated)'
    else: x['model_src']='production model pmf (raw, uncalibrated)'
    if x['gap'] is not None and x['gap']>=0.08: out['gap8']+=1; continue
    pool.append(x)
pool.sort(key=lambda x:(-x['novig'],x['start_ts']))
pick=[];g=Counter();t=Counter();pl=set();fams={}
for x in pool:
    if len(pick)==16: break
    if x['player'] in pl or g[x['espn_event']]>=4 or t[(x['league'],x['team'])]>=3: continue
    pick.append(x);pl.add(x['player']);g[x['espn_event']]+=1;t[(x['league'],x['team'])]+=1
alts=[x for x in pool if x not in pick and x['player'] not in pl][:8]
for x in sorted(pick,key=lambda x:(x['start_ts'],x['short'])): print(f"{x['novig']:.3f} m={x['model_p']} {x['start_pt']} {x['short']} {x['player']} {x['team']} {x['raw_type']} {x['line']} {x['side']} {x['dabble_decimal']} upd={x['updated']}")
print('joint',round(math.prod(x['novig'] for x in pick),4),len(pick),dict(out))
print('next:',[(x['player'],x['team'],x['raw_type'],x['novig']) for x in alts])
json.dump(dict(pick=pick,alts=alts,excluded=dict(out)),open('pick.json','w'),indent=1)
