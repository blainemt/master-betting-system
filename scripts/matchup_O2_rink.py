"""O2 rink counting pseudo-contract diagnostics: no live incumbent attribution."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import sys,json,math
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from matchup_O2_replay import read,paths,OUT,bootstrap,metrics
from engine.matchup.nhl_O2_features import extract,XG,ptday,weight,rink_count_multiplier
import pandas as pd
from scipy.stats import poisson

def main():
    # xG irrelevant to count diagnostic; avoid fitting a second quality model.
    source=[]
    for p in paths('pbp'):
        d=read(p)
        if d.get('gameState') in ('OFF','FINAL') and ptday(d)<='2026-10-29':source.append((ptday(d),p))
    teams=defaultdict(list);rinks=defaultdict(list);rows=[]
    for day,p in sorted(source):
        d=read(p);r=extract(d,XG());venue=r['venue'];teamids=[d[s]['abbrev'] for s in ('awayTeam','homeTeam')]
        for side in ('awayTeam','homeTeam'):r['teams'].setdefault(d[side]['abbrev'],{})['sog']=d[side].get('sog',0)
        updates=[]
        for tm in teamids:
            opp=next(t for t in teamids if t!=tm);own=r['teams'][tm];other=r['teams'][opp]
            for stat,prior in [('sog',30),('hits',20),('blocks',15)]:
                def rate(team,key):
                    hh=[v for v in teams[(team,stat)] if v['date']<day]
                    ws=[weight(v['date'],day) for v in hh]
                    return (20*prior+sum(w*v[key] for w,v in zip(ws,hh)))/(20+sum(ws))
                mu=(rate(tm,'count')+rate(opp,'allowed'))/2
                rh=[v for v in rinks[(venue,stat)] if v['date']<day]
                num=sum(weight(v['date'],day)*v['count'] for v in rh);den=sum(weight(v['date'],day)*v['expected'] for v in rh)
                factor=(num+40*prior)/(den+40*prior);candidate=mu*rink_count_multiplier(factor,stat,force=True)
                if day>='2025-07-01':
                    line=math.floor(mu)+.5;y=int(own.get(stat,0)>line)
                    for side in ('over','under'):
                        a=float(poisson.sf(line,mu));b=float(poisson.sf(line,candidate))
                        rows.append(dict(gid=d['id'],date=day,stat=stat,team=tm,side=side,y=y if side=='over' else 1-y,incumbent=a if side=='over' else 1-a,candidate=b if side=='over' else 1-b,line=line,mean=mu,candidate_mean=candidate,feature_asof=max((v['date'] for v in rh),default='1900-01-01'),cohort='2025-26' if day<'2026-07-01' else '2026-27'))
                updates.append((tm,stat,dict(date=day,count=own.get(stat,0),allowed=other.get(stat,0),expected=mu)))
        for tm,stat,z in updates:teams[(tm,stat)].append(z);rinks[(venue,stat)].append(z)
    df=pd.DataFrame(rows);result={}
    for season in ('2025-26','2026-27'):
        result[season]={}
        for stat in ('sog','hits','blocks'):
            a=df[(df.cohort==season)&(df.stat==stat)&(abs(df.candidate-df.incumbent)>1e-10)]
            result[season][stat]={side:dict(before=metrics(z,'incumbent'),after=metrics(z,'candidate'),gain=bootstrap(z,'candidate')) for side,z in [('pooled',a),('over',a[a.side=='over']),('under',a[a.side=='under'])]}
            print('rink pseudo',season,stat,len(a),result[season][stat]['pooled']['gain'],flush=True)
    (OUT/'O2_RINK_PSEUDO_RESULTS.json').write_text(json.dumps(dict(results=result,label='TEAM-GAME PSEUDO lines; prior Poisson comparator, NOT current player live incumbent; no promotion',sources=len(source)),indent=2,default=int))
    df.to_json(OUT/'O2_RINK_PSEUDO_PREDICTIONS.json',orient='records')
if __name__=='__main__':main()
