#!/usr/bin/env python3
"""Fixed round-131 historical replay; reads no current season or sealed inputs."""
import csv, hashlib, json, math
from collections import Counter, defaultdict, deque
from datetime import date, timedelta
from pathlib import Path
import numpy as np

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/codex_buckwild_2026-11-17/lanes/fc_signals_allsports/round_131'
SOURCE = OUT / 'source_slice.csv'
counts=Counter(); groups=defaultdict(list); digest=hashlib.sha256()
with SOURCE.open(newline='') as f:
    for row in csv.DictReader(f):
        try:
            season=int(row['season']); d=date.fromisoformat(row['game_date'])
        except (ValueError, TypeError):
            counts['invalid_date_or_season']+=1; continue
        if not (2021 <= season <= 2025 and date(season,10,1) <= d <= date(season+1,6,30)):
            continue
        # Hash only filtered data so no current-season outcomes are read or retained.
        digest.update(json.dumps(row,sort_keys=True,separators=(',',':')).encode()+b'\n')
        counts['filtered_rows']+=1
        groups[row['gid']].append(row)

candidates=[]
for gid, rows in groups.items():
    try:
        if not gid or len(rows)!=2: raise ValueError('pair')
        sides={r['side']:r for r in rows}
        if set(sides)!={'home','away'}: raise ValueError('sides')
        h,a=sides['home'],sides['away']
        if h['season']!=a['season'] or h['game_date']!=a['game_date'] or not h['team'] or not a['team'] or h['team']==a['team']: raise ValueError('identity')
        shots=[int(h['sog']),int(a['sog'])]; goals=[int(h['goals']),int(a['goals'])]; attempts=[int(h['attempts']),int(a['attempts'])]
        if any(x<0 for x in shots+goals+attempts) or any(g>s for g,s in zip(goals,shots)) or any(s>a for s,a in zip(shots,attempts)): raise ValueError('values')
        candidates.append(dict(gid=gid,season=int(h['season']),day=date.fromisoformat(h['game_date']), home=h['team'],away=a['team'],away_sog=shots[1],away_attempts=attempts[1],away_goals=goals[1]))
    except (ValueError,KeyError,TypeError): counts['invalid_games']+=1
teamday=Counter((g['season'],g['day'],g[side]) for g in candidates for side in ('home','away'))
games=[]
for g in candidates:
    if any(teamday[(g['season'],g['day'],g[side])]!=1 for side in ('home','away')): counts['ambiguous_games']+=1
    else: games.append(g)
games.sort(key=lambda g:(g['day'],g['gid']))
counts['valid_games']=len(games)
league=deque(maxlen=200); rate_league=deque(maxlen=200); rate_home=defaultdict(lambda:deque(maxlen=20)); away_hist=defaultdict(lambda:deque(maxlen=20)); home_hist=defaultdict(lambda:deque(maxlen=20)); last={}; home_shots=defaultdict(lambda:deque(maxlen=20))
byday=defaultdict(list)
for g in games: byday[g['day']].append(g)
all_days=sorted(byday); pointer=0; scored=[]
def poisson_tail(mu):
    term=math.exp(-mu); cdf=term
    for k in range(1,3): term*=mu/k; cdf+=term
    return max(.005,min(.995,1-cdf))
for day in all_days:
    while pointer<len(all_days) and all_days[pointer] <= day-timedelta(days=2):
        for old in byday[all_days[pointer]]:
            val=old['away_goals']; league.append(val); rate_league.append((old['away_sog'],old['away_attempts'])); rate_home[(old['season'],old['away'])].append((old['away_sog'],old['away_attempts'])); home_shots[(old['season'],old['home'])].append(old['away_sog'])
            away_hist[(old['season'],old['away'])].append(val)
            home_hist[(old['season'],old['home'])].append(val)
        pointer+=1
    for g in byday[day]:
        ah=away_hist[(g['season'],g['away'])]; hh=home_hist[(g['season'],g['home'])]
        if len(league)<200: counts['exclude_league_history']+=1; continue
        if len(ah)<10 or len(hh)<10: counts['exclude_team_history']+=1; continue
        L=sum(league)/len(league)
        if L<=0: counts['exclude_nonpositive_league']+=1; continue
        bhist=rate_home[(g['season'],g['away'])]
        if sum(x[1] for x in rate_league)<=0 or sum(x[1] for x in bhist)<=0: counts['exclude_zero_shots']+=1; continue
        ref=sum(x[0] for x in rate_league)/len(rate_league)
        a=max(-1.,min(1.,(sum(v[0] for v in bhist)/len(bhist)-ref)/10.))
        home_sog=home_shots[(g['season'],g['home'])]
        d=max(-1.,min(1.,(sum(home_sog)/len(home_sog)-ref)/10.))
        s=a*d
        A=(sum(ah)+10*L)/(len(ah)+10); D=(sum(hh)+10*L)/(len(hh)+10)
        mu=max(.5,min(7,A*D/L+.15*a+.15*d))
        scored.append({'gid':g['gid'],'season':g['season'],'day':day.isoformat(),'s':s,'y':int(g['away_goals']>=3),'base':poisson_tail(mu),'higher':poisson_tail(max(.5,min(7,mu+.15*s))),'lower':poisson_tail(max(.5,min(7,mu-.15*s)))})
    for g in byday[day]:
        last[(g['season'],g['away'])]=day; last[(g['season'],g['home'])]=day
counts['scored_games']=len(scored)

def metrics(rows):
    y=np.array([r['y'] for r in rows],dtype=float)
    output={'games':len(rows),'dates':len({r['day'] for r in rows}),'signal':{'negative':sum(r['s']<0 for r in rows),'zero':sum(r['s']==0 for r in rows),'positive':sum(r['s']>0 for r in rows),'mean':float(np.mean([r['s'] for r in rows])) if rows else None,'median':float(np.median([r['s'] for r in rows])) if rows else None,'min':min([r['s'] for r in rows],default=None),'max':max([r['s'] for r in rows],default=None)},'observed':float(y.mean()) if len(y) else None}
    for name in ['base','higher','lower']:
        p=np.array([r[name] for r in rows],dtype=float)
        output[name]={'mean':float(p.mean()),'calibration':float((p-y).mean()),'logloss':float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))),'brier':float(np.mean((p-y)**2))} if len(p) else None
    return output

def adjust(p, factor):
    m=len(p); order=np.argsort(p); q=np.ones(m); running=1.
    for idx in range(m-1,-1,-1):
        j=order[idx]; running=min(running,p[j]*m*factor/(idx+1)); q[j]=min(1.,running)
    return q.tolist()

rng=np.random.default_rng(131131); tests=[]
for season in [2024,2025]:
    rows=[r for r in scored if r['season']==season]
    n=len(rows); dates=sorted({r['day'] for r in rows}); dindex={d:i for i,d in enumerate(dates)}
    eligible=n>=100 and len(dates)>=20 and sum(r['s']!=0 for r in rows)>=30
    for name in ['higher','lower']:
        result={'season':season,'direction':name,'estimable':eligible,'p':1.0}
        if eligible:
            y=np.array([r['y'] for r in rows]); pb=np.array([r['base'] for r in rows]); pc=np.array([r[name] for r in rows])
            delta=(-y*np.log(pb)-(1-y)*np.log1p(-pb))-(-y*np.log(pc)-(1-y)*np.log1p(-pc))
            effect=float(delta.mean()); gb=np.empty(5000); db=np.empty(5000)
            di=np.array([dindex[r['day']] for r in rows]); sums=np.bincount(di,weights=delta,minlength=len(dates)); sizes=np.bincount(di,minlength=len(dates))
            for i in range(5000):
                gb[i]=delta[rng.integers(n,size=n)].mean()
                ix=rng.integers(len(dates),size=len(dates)); db[i]=sums[ix].sum()/sizes[ix].sum()
            p=1. if effect==0 and np.all(gb==0) else max((1+int(np.sum(np.abs(gb-effect)>=abs(effect))))/5001, (1+int(np.sum(np.abs(db-effect)>=abs(effect))))/5001)
            result.update(effect=effect,game_ci=np.quantile(gb,[.025,.975]).tolist(),date_ci=np.quantile(db,[.025,.975]).tolist(),p=float(p))
        tests.append(result)
tests += [{'season':None,'direction':x,'estimable':False,'p':1.0} for x in ['economic_higher','economic_lower']]
ps=[t['p'] for t in tests]; bh=adjust(ps,1); by=adjust(ps,sum(1/i for i in range(1,len(ps)+1)))
for t,b,y in zip(tests,bh,by): t['bh_q']=b; t['by_q']=y
result={'filtered_source_sha256':digest.hexdigest(),'counts':dict(counts),'discovery':metrics([r for r in scored if r['season'] in (2021,2022,2023)]),'validation':{str(y):metrics([r for r in scored if r['season']==y]) for y in (2024,2025)},'tests':tests,'seed':131131,'bootstrap_draws':5000}
with (OUT/'results.json').open('w') as f: json.dump(result,f,indent=2,sort_keys=True); f.write('\n')
with (OUT/'scored.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=['gid','season','day','s','y','base','higher','lower']); writer.writeheader(); writer.writerows(scored)
print(json.dumps(result,indent=2,sort_keys=True))
