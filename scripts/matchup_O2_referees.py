"""Final-report referee ORACLE sensitivity; zero certified pregame assignments."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1');os.environ.setdefault('OMP_NUM_THREADS','1')
import sys,json,gzip,time,urllib.request,pickle,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from matchup_O2_replay import read,paths,OUT,metrics,bootstrap,market_quote,tail_runtime
from engine.matchup.nhl_O2_features import ptday,extract,XG
from engine.matchup.nhl_O2_referees import CrewState,crew_multiplier
import pandas as pd
import numpy as np

def main():
    cache=ROOT/'data/raw/matchup_O2/rightrail';cache.mkdir(exist_ok=True)
    df=pd.read_json(OUT/'O2_PREDICTIONS.json',convert_dates=False);receipts=json.load(open(OUT/'O2_RECEIPTS.json'));features={(int(r['gid']),int(r['pid']),r['cut']):r for r in receipts}
    games=[];fetches=[];lookup={}
    for p in paths('pbp'):
        d=read(p);day=ptday(d)
        if d.get('gameState') not in ('OFF','FINAL') or day>'2026-10-29':continue
        gid=d['id'];rr=ROOT/f'data/raw/nhl_rightrail/{gid}.json.gz'
        if not rr.exists():rr=cache/f'{gid}.json.gz'
        if not rr.exists() and day>='2026-10-01':
            url=f'https://api-web.nhle.com/v1/gamecenter/{gid}/right-rail';receipt=dict(gid=gid,url=url)
            try:
                with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Public NHL research'}),timeout=25) as f:raw=f.read(4000000)
                data=json.loads(raw)
                with gzip.open(rr,'wb') as f:f.write(raw)
                receipt['status']='cached'
            except Exception as e:receipt.update(status='unavailable',error=str(e)[:150])
            fetches.append(receipt);time.sleep(1)
        rrdata=read(rr) if rr.exists() else {};refs=[r['fullName']['default'] for r in (rrdata.get('gameInfo') or {}).get('referees',[])]
        r=extract(d,XG());teams=[d[s]['abbrev'] for s in ('homeTeam','awayTeam')];calls={t:r['teams'].get(t,{}).get('taken',0) for t in teams}
        games.append(dict(date=day,gid=gid,teams=teams,calls=calls,refs=refs));lookup[int(gid)]=refs
    # Target reports supply identity only for the explicitly oracle panel. Their
    # calls/stats never teach their own or earlier history features.
    for gid in sorted(set(int(v) for v in df.gid)):
        if lookup.get(gid):continue
        rr=ROOT/f'data/raw/nhl_rightrail/{gid}.json.gz'
        if not rr.exists():rr=cache/f'{gid}.json.gz'
        if not rr.exists():
            url=f'https://api-web.nhle.com/v1/gamecenter/{gid}/right-rail';receipt=dict(gid=gid,url=url,target_identity_only=True)
            try:
                with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Public NHL research'}),timeout=25) as f:raw=f.read(4000000)
                with gzip.open(rr,'wb') as f:f.write(raw)
                receipt['status']='cached'
            except Exception as e:receipt.update(status='unavailable',error=str(e)[:150])
            fetches.append(receipt);time.sleep(1)
        rrdata=read(rr) if rr.exists() else {}
        lookup[gid]=[r['fullName']['default'] for r in (rrdata.get('gameInfo') or {}).get('referees',[])]
    state=CrewState()
    for r in sorted(games,key=lambda r:(r['date'],r['gid'])):state.add(r['date'],r['teams'],r['calls'],r['refs'])
    models={st:pickle.load(open(ROOT/f'models/v2/nhl/artifacts/p0/player_{st}.pkl','rb')) for st in ('points','shots_on_goal')}
    rows=[]
    for r in df.to_dict('records'):
        refs=lookup.get(int(r['gid']),[])
        if not refs:continue
        f=state.feature(refs,r['feature_cut']);assert f['asof']<r['feature_cut'];m=models[r['stat']];assert m.train_max_date<r['feature_cut']
        pp=features[(int(r['gid']),int(r['pid']),r['feature_cut'])]['ppshare'];mul=crew_multiplier(f,pp,r['stat'],force=True)
        mu=r['mu_candidate']*mul;strike=r['line'] if r['side']=='over' else math.ceil(r['line'])-1
        prob=float(m.dist.sf(np.array([strike]),np.array([mu]))[0]);prob=prob if r['side']=='over' else 1-prob
        r['oracle_referee']=tail_runtime.adjust('nhl','player_'+r['stat'],r['side'],prob,market_quote(r.get('nv')))['prob']
        r['referee_asof']=f['asof'];r['referee_assignment_certified']=False;r['refs']=refs;rows.append(r)
    df=pd.DataFrame(rows);results={}
    for stat in ('points','shots_on_goal'):
        a=df[(df.stat==stat)&(abs(df.oracle_referee-df.incumbent)>1e-10)]
        results[stat]={side:dict(before=metrics(z,'incumbent'),after=metrics(z,'oracle_referee'),gain=bootstrap(z,'oracle_referee')) for side,z in [('pooled',a),('over',a[a.side=='over']),('under',a[a.side=='under'])]}
        print('ORACLE referee',stat,len(a),results[stat]['pooled']['gain'],flush=True)
    (OUT/'O2_REFEREE_RESULTS.json').write_text(json.dumps(dict(candidates=results,certified_pregame_rows=0,history_games=len(games),history_games_with_refs=sum(bool(r['refs']) for r in games),fetched=fetches,label='ORACLE final target crew identity; unavailable pregame, no promotion'),indent=2,default=int))
    df.to_json(OUT/'O2_REFEREE_PREDICTIONS.json',orient='records')
if __name__=='__main__':main()
