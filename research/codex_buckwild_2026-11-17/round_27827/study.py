"""Single preregistered historical scorer comparison, source integrity quarantined."""
from pathlib import Path
import gzip, hashlib, importlib.util, json, subprocess
import pandas as pd

ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
LEDGER=ROOT/'research/codex_manager/look_ledger'
LOOK=LEDGER/'NHL_R27827_SCORER_GOALS_LOOK.jsonl'
SCORED=LEDGER/'NHL_R27827_SCORER_GOALS_SCORED.jsonl'
FAMILY='nhl|skater_any_goal|prior_shots_shrunk_goal_rate_vs_prior_goals'
SAMPLE='NHL-202223-TOP50-POINTS-NONRINK-GOALS-2023-2025'
COMMIT='f4fc997df'
QUARANTINE={8479343,8470794,8480800}
SEASONS=(20222023,20232024,20242025)
SOURCES=[HERE/'source_audit.json.gz']+[ROOT/f'research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_{n}/{name}' for n,name in [(69,'players.csv.gz'),(73,'players.csv.gz'),(74,'extra_players.csv.gz')]]
spec=importlib.util.spec_from_file_location('prior',ROOT/'research/codex_buckwild_2026-11-17/round_27823/study.py')
prior=importlib.util.module_from_spec(spec); spec.loader.exec_module(prior)

def source_hashes():
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES}

def custody():
    if SCORED.exists() or (HERE/'results.json').exists(): raise RuntimeError('Already scored')
    for p in [HERE/'PREREG.md', LOOK]:
        if subprocess.check_output(['git','show',f'{COMMIT}:{p.relative_to(ROOT)}'],cwd=ROOT)!=p.read_bytes(): raise RuntimeError('Uncommitted protocol or registration')
    note=(HERE/'PREREG.md').read_text()
    for path,h in source_hashes().items():
        if f'{h}  {path}' not in note: raise RuntimeError('Hash mismatch: '+path)
    rec=json.loads(LOOK.read_text())
    if (rec['status'],rec['family_id'],rec['sample_id'])!=('PLANNED',FAMILY,SAMPLE): raise RuntimeError('Registration mismatch')
    for path in LEDGER.glob('*.jsonl'):
        for line in path.read_text().splitlines():
            try: obj=json.loads(line)
            except (ValueError,TypeError): continue
            if obj.get('status')=='SCORED' and (obj.get('family_id')==FAMILY or obj.get('sample_id')==SAMPLE): raise RuntimeError('Prior scored family or sample: '+str(path))

def validate(archive):
    points=archive['leaders']['data']['points']
    ids=[x['id'] for x in points]
    if len(ids)!=50 or len(set(ids))!=50 or not QUARANTINE.issubset(ids): raise ValueError('Leader IDs invalid')
    keep=set(ids)-QUARANTINE
    records=archive['logs']
    keys=[(x['player'],x['season']) for x in records]
    if len(keys)!=150 or len(set(keys))!=150 or set(keys)!={(i,s) for i in ids for s in SEASONS}: raise ValueError('Incomplete or duplicate player-season logs')
    # Reuse the earlier exact 50-leader validator for surviving data by duplicating
    # no observations: implement its row checks explicitly for the 47 players.
    rows=[]
    for rec in records:
        pid,season=rec['player'],rec['season']
        if pid not in keep: continue
        obj=rec['data']; games=obj.get('gameLog')
        if obj.get('seasonId')!=season or obj.get('gameTypeId')!=2 or not isinstance(games,list): raise ValueError('Invalid log identity')
        if season==SEASONS[0] and len(games)<20: raise ValueError('Insufficient history')
        for g in games:
            gid,goal,shots=(g.get(k) for k in ('gameId','goals','shots'))
            valid=lambda v:isinstance(v,int) and not isinstance(v,bool)
            if not all(valid(v) for v in (gid,goal,shots)) or str(gid)[:6]!=f'{str(season)[:4]}02' or goal<0 or shots<0 or goal>shots: raise ValueError('Invalid game or stats')
            date=pd.to_datetime(g.get('gameDate'),errors='coerce',utc=True)
            if pd.isna(date) or not pd.Timestamp(f'{str(season)[:4]}-07-01',tz='UTC')<=date<pd.Timestamp(f'{int(str(season)[:4])+1}-07-01',tz='UTC'): raise ValueError('Invalid date')
            rows.append((pid,gid,date,season,goal,shots))
    frame=pd.DataFrame(rows,columns=['player','game','date','season','goals','shots'])
    if frame.duplicated(['player','game']).any() or frame.duplicated(['player','date']).any(): raise ValueError('Duplicate player/date or game')
    return frame

def eligible_rows(frame, excluded):
    z=prior.make_rows(frame,excluded)
    return z.loc[z.n.ge(10) & z.g.notna() & z.s.notna()].copy()

def main():
    custody(); before=source_hashes()
    with gzip.open(SOURCES[0],'rt') as f: archive=json.load(f)
    frame=validate(archive)
    excluded=set()
    for p in SOURCES[1:]: excluded.update(pd.read_csv(p,usecols=['game_id']).game_id.astype(int).tolist())
    z=eligible_rows(frame,excluded)
    result=prior.metrics(z,draws=5000,seed=27827)
    if before!=source_hashes(): raise RuntimeError('Inputs changed')
    result.update({'prereg_commit':COMMIT,'source_sha256':before,'quarantined_players':sorted(QUARANTINE),'excluded_rink_games':len(excluded),'history_rows':len(frame),'excluded_target_player_games':int((frame.season.isin(SEASONS[1:]) & frame.game.isin(excluded)).sum())})
    (HERE/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    scored={'record_type':'scored_look','status':'SCORED','round':27827,'family_id':FAMILY,'family_look_index':1,'sample_id':SAMPLE,'sample_look_index':1,'max_scored_looks':3,'counts_toward_family_cap':True,'prereg_commit':COMMIT,'n_player_games':result['n_player_games'],'n_games':result['n_games'],'holm_p':[v['holm_p'] for v in result['scores']],'report_path':str((HERE/'REPORT.md').relative_to(ROOT)),'results_path':str((HERE/'results.json').relative_to(ROOT)),'note':'Source-exposed historical sample, three players quarantined, rink-study games excluded, no market or promotion.'}
    SCORED.write_text(json.dumps(scored,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
