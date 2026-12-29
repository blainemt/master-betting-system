"""Registered historical NHL scorer opportunity comparison; paper only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import gzip, hashlib, json, subprocess, time, urllib.request
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT/'research/codex_manager/look_ledger'
LOOK = LEDGER/'NHL_R27823_SCORER_GOALS_LOOK.jsonl'
SCORED = LEDGER/'NHL_R27823_SCORER_GOALS_SCORED.jsonl'
FAMILY = 'nhl|skater_any_goal|prior_shots_shrunk_goal_rate_vs_prior_goals'
SAMPLE = 'NHL-202223-TOP50-POINTS-NONRINK-GOALS-2023-2025'
COMMIT = 'a6929d3e0'
SEASONS = (20222023, 20232024, 20242025)
SOURCES = [ROOT/f'research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_{n}/{name}' for n, name in [(69,'players.csv.gz'),(73,'players.csv.gz'),(74,'extra_players.csv.gz')]]
BASE = 'https://api-web.nhle.com/v1/'


def custody():
    if SCORED.exists() or (HERE/'results.json').exists():
        raise RuntimeError('This look has already been scored')
    for path in (HERE/'PREREG.md',LOOK):
        saved = subprocess.check_output(['git','show',f'{COMMIT}:{path.relative_to(ROOT)}'],cwd=ROOT)
        if saved != path.read_bytes():
            raise RuntimeError('Committed preregistration mismatch')
    rec=json.loads(LOOK.read_text())
    if (rec['status'],rec['family_id'],rec['sample_id']) != ('PLANNED',FAMILY,SAMPLE):
        raise RuntimeError('Invalid look registration')
    for ident in (FAMILY,SAMPLE):
        res=subprocess.run(['rg','-l','-F',ident,str(LEDGER),'-g','*SCORED.jsonl'],capture_output=True,text=True)
        if res.returncode not in (0,1) or res.stdout.strip():
            raise RuntimeError('Ledger indicates prior look or cannot be searched')


def fetch(url):
    error=None
    for attempt in range(3):
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'historical-research/1.0'})
            with urllib.request.urlopen(req,timeout=20) as resp:
                return {'url':url,'retrieved_utc':datetime.now(timezone.utc).isoformat(), 'data':json.load(resp)}
        except Exception as exc:
            error=exc
            time.sleep(1+attempt)
    raise RuntimeError(f'Historical source failed: {url}: {error}')


def validate_logs(ids, records):
    if len(ids)!=50 or len(set(ids))!=50 or any(not isinstance(x,int) or isinstance(x,bool) or x<=0 for x in ids):
        raise ValueError('Invalid leader IDs')
    if set(records) != {(i,s) for i in ids for s in SEASONS}:
        raise ValueError('Missing player-season log')
    rows=[]
    for (pid,season), rec in records.items():
        obj=rec['data']
        if obj.get('seasonId')!=season or obj.get('gameTypeId')!=2 or not isinstance(obj.get('gameLog'),list):
            raise ValueError('Invalid log season or type')
        games=obj['gameLog']
        if season==SEASONS[0] and len(games)<20:
            raise ValueError('Fewer than 20 history season appearances')
        for g in games:
            gid=g.get('gameId'); goal=g.get('goals'); shots=g.get('shots')
            valid_int=lambda x:isinstance(x,int) and not isinstance(x,bool)
            if (not all(valid_int(x) for x in (gid,goal,shots)) or str(gid)[:6] != f'{str(season)[:4]}02' or
                goal<0 or shots<0 or goal>shots):
                raise ValueError('Invalid historical game or stats')
            d=pd.to_datetime(g.get('gameDate'), errors='coerce', utc=True)
            if pd.isna(d) or not (pd.Timestamp(f'{str(season)[:4]}-07-01',tz='UTC') <= d < pd.Timestamp(f'{int(str(season)[:4])+1}-07-01',tz='UTC')):
                raise ValueError('Invalid date')
            rows.append((pid,gid,d,season,goal,shots))
    frame=pd.DataFrame(rows,columns=['player','game','date','season','goals','shots'])
    if frame.duplicated(['player','game']).any() or frame.duplicated(['player','date']).any():
        raise ValueError('Duplicate game or player-date')
    return frame


def make_rows(frame, excluded):
    x=frame.sort_values(['player','date','game'],kind='stable').copy()
    by=x.groupby('player',sort=False)
    x['n']=by.goals.transform(lambda s:s.shift().rolling(20,min_periods=10).count())
    x['g']=by.goals.transform(lambda s:s.shift().rolling(20,min_periods=10).sum())
    x['s']=by.shots.transform(lambda s:s.shift().rolling(20,min_periods=10).sum())
    mask=x.season.isin(SEASONS[1:]) & x.n.notna() & ~x.game.isin(excluded)
    return x.loc[mask].copy()


def metrics(z, draws=5000, seed=27823):
    if z.empty or z.game.nunique()<2: raise ValueError('Insufficient games')
    n,g,s,y=(z[c].to_numpy(float) for c in ('n','g','s','goals'))
    if not ((n>=10)&(n<=20)&(g>=0)&(s>=g)).all(): raise ValueError('Invalid history')
    y=(y>=1).astype(float)
    p=-np.expm1(-g/n); q=-np.expm1(-s/n*(g+3)/(s+30))
    code,games=pd.factorize(z.game,sort=True); ng=len(games)
    rng=np.random.default_rng(seed)
    w=rng.multinomial(ng,np.full(ng,1/ng),size=draws)
    denom=w@np.bincount(code,minlength=ng)
    out=[]; raw=[]
    for kind in ('brier','log_loss'):
        if kind=='brier': a=(p-y)**2; b=(q-y)**2
        else:
            pp=np.clip(p,.001,.999); qq=np.clip(q,.001,.999)
            a=-(y*np.log(pp)+(1-y)*np.log1p(-pp))
            b=-(y*np.log(qq)+(1-y)*np.log1p(-qq))
        d=b-a; point=float(d.mean())
        boot=(w@np.bincount(code,weights=d,minlength=ng))/denom
        pv=(1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/(draws+1)
        raw.append(pv)
        out.append({'metric':kind,'baseline':float(a.mean()),'candidate':float(b.mean()),'difference':point,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    order=np.argsort(raw); adjusted=np.zeros(2); run=0.
    for rank,i in enumerate(order):
        run=max(run,min(1.,(2-rank)*raw[i])); adjusted[i]=run
    for entry,pv in zip(out,adjusted): entry['holm_p']=float(pv)
    band=(q>=.70)&(q<=.90)
    return {'n_player_games':len(z),'n_games':ng,'n_players':int(z.player.nunique()),'season_counts':{str(k):int(v) for k,v in z.groupby('season').size().items()},'baseline_mean':float(p.mean()),'candidate_mean':float(q.mean()),'hit_rate':float(y.mean()),'band_n':int(band.sum()),'band_mean':float(q[band].mean()) if band.any() else None,'band_hit':float(y[band].mean()) if band.any() else None,'scores':out}


def main():
    custody()
    prior_hash={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES}
    # Only identifiers from earlier exposed rink-study extracts are accessed.
    excluded=set()
    for p in SOURCES:
        excluded.update(pd.read_csv(p,usecols=['game_id']).game_id.astype(int).tolist())
    leaders=fetch(BASE+'skater-stats-leaders/20222023/2?categories=points&limit=50')
    plist=leaders['data'].get('points')
    if not isinstance(plist,list) or len(plist)!=50: raise ValueError('Expected exactly 50 official leaders')
    ids=[p.get('id') for p in plist]
    if len(set(ids))!=50: raise ValueError('Duplicate leaders')
    tasks=[(i,s) for i in ids for s in SEASONS]
    def get(k):
        i,s=k
        return k,fetch(BASE+f'player/{i}/game-log/{s}/2')
    with ThreadPoolExecutor(max_workers=5) as pool:
        records=dict(pool.map(get,tasks))
    frame=validate_logs(ids,records)
    archive={'leader_response':leaders,'logs':[{'player':i,'season':s,**records[(i,s)]} for i,s in tasks]}
    raw=json.dumps(archive,sort_keys=True,separators=(',',':')).encode()
    with gzip.open(HERE/'historical_sources.json.gz','wb',compresslevel=9) as f: f.write(raw)
    source_sha=hashlib.sha256(raw).hexdigest()
    z=make_rows(frame,excluded)
    result=metrics(z)
    if prior_hash!={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES}: raise RuntimeError('Exclusion source changed')
    result.update({'prereg_commit':COMMIT,'source_json_sha256':source_sha,'exclusion_source_sha256':prior_hash,'excluded_game_ids':len(excluded),'eligible_prior_filter_rows':int(len(frame)),'excluded_target_player_games':int((frame.season.isin(SEASONS[1:]) & frame.game.isin(excluded)).sum())})
    (HERE/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    entry={'record_type':'scored_look','status':'SCORED','round':27823,'family_id':FAMILY,'family_look_index':1,'sample_id':SAMPLE,'sample_look_index':1,'max_scored_looks':3,'counts_toward_family_cap':True,'prereg_commit':COMMIT,'n_player_games':result['n_player_games'],'n_games':result['n_games'],'holm_p':[r['holm_p'] for r in result['scores']],'report_path':str((HERE/'REPORT.md').relative_to(ROOT)),'results_path':str((HERE/'results.json').relative_to(ROOT)),'note':'Exposed historical goal outcomes, prior rink-study games excluded; no prices or promotion.'}
    SCORED.write_text(json.dumps(entry,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
