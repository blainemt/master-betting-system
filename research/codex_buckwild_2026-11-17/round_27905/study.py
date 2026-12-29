"""Frozen one-shot play-action / explosive-YAC historical experiment."""
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
import hashlib, importlib.util, json, subprocess
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
LEDGER=ROOT/'research/codex_manager/look_ledger'
FAMILY='nfl|team_pass_yac_ge30|prior_play_action_rate'
SAMPLE='NFL-2024-2025-TEAM-YAC30-PLAYACTION'
COLS=['game_id','season','season_type','week','game_date','home_team','away_team','posteam','defteam','pass_attempt','complete_pass','yards_after_catch','play_action']
spec=importlib.util.spec_from_file_location('prior',HERE.parent/'round_27904'/'study.py')
prior=importlib.util.module_from_spec(spec); spec.loader.exec_module(prior)

def parse(f,year,min_games=240):
    if not set(COLS)<=set(f): raise ValueError('missing columns')
    f=f[(f.season==year)&(f.season_type=='REG')]
    if f.game_id.isna().any(): raise ValueError('missing game id')
    groups=f.groupby('game_id',sort=True)
    if len(groups)<min_games: raise ValueError('insufficient games')
    out=[]
    for gid,g in groups:
        v={}
        for col in ['week','game_date','home_team','away_team']:
            vals=g[col].dropna().unique()
            if len(vals)!=1: raise ValueError(f'{gid}: inconsistent {col}')
            v[col]=vals[0]
        h,a=v['home_team'],v['away_team']; w=int(v['week'])
        if h==a or not 1<=w<=18: raise ValueError('bad identity')
        p=g[g.pass_attempt==1]
        if (~p.play_action.isin([0,1])).any(): raise ValueError(f'{gid}: invalid play action')
        if (~(((p.posteam==h)&(p.defteam==a))|((p.posteam==a)&(p.defteam==h)))).any(): raise ValueError(f'{gid}: invalid team')
        completed=p[p.complete_pass==1]
        if completed.yards_after_catch.isna().any(): raise ValueError(f'{gid}: missing completed pass YAC')
        attempts={}; pa={}; hits={}
        for t in (h,a):
            x=p[p.posteam==t]; attempts[t]=len(x); pa[t]=int(x.play_action.sum())
            if not attempts[t]: raise ValueError('no attempts')
            hits[t]=int(((x.complete_pass==1)&(x.yards_after_catch>=30)).any())
        out.append({'id':str(gid),'season':year,'week':w,'date':str(v['game_date']),'home':h,'away':a,'attempts':attempts,'pa':pa,'hits':hits})
    return out

def features(games):
    hist=defaultdict(list); blocks=defaultdict(list); out=[]
    for g in games: blocks[(g['season'],g['week'])].append(g)
    for (s,w), block in sorted(blocks.items()):
        seen=set()
        for g in block:
            for team,opp in ((g['home'],g['away']),(g['away'],g['home'])):
                if team in seen: raise ValueError('team twice in week')
                seen.add(team); oh=hist[(s,team)][-5:]; dh=hist[(s,opp)][-5:]
                if len(oh)<3 or len(dh)<3: continue
                if any(x['week']>=w or x['date']>=g['date'] for x in oh+dh): raise ValueError('chronology')
                x=[int(team==g['home']),(1+sum(v['hit'] for v in oh))/(2+len(oh)),(1+sum(v['allowed'] for v in dh))/(2+len(dh))]
                rate=(1+sum(v['pa'] for v in oh))/(2+sum(v['attempts'] for v in oh))
                out.append({'id':g['id'],'season':s,'week':w,'x':x,'hurry':rate,'y':g['hits'][team]})
        for g in block:
            for team,opp in ((g['home'],g['away']),(g['away'],g['home'])):
                hist[(s,team)].append({'week':w,'date':g['date'],'hit':g['hits'][team],'allowed':g['hits'][opp],'pa':g['pa'][team],'attempts':g['attempts'][team]})
    return out

def custody():
    paths=[HERE/'PREREG.md',HERE/'study.py',HERE/'test_study.py',HERE.parent/'round_27904'/'study.py',LEDGER/'NFL_R27905_PLAYACTION_YAC_LOOK.jsonl']
    for p in paths:
        if subprocess.check_output(['git','show','HEAD:'+str(p.relative_to(ROOT))],cwd=ROOT)!=p.read_bytes(): raise ValueError('uncommitted '+str(p))
    if (HERE/'results.json').exists() or (HERE/'abort.json').exists(): raise ValueError('already disposed')
    for p in LEDGER.glob('*SCORED*.jsonl'):
        for line in p.read_text().splitlines():
            try: x=json.loads(line)
            except (ValueError,TypeError): continue
            if x.get('family_id')==FAMILY or x.get('sample_id')==SAMPLE: raise ValueError('previous score')

def main():
    custody(); games=[]; sources={}
    for year in range(2022,2026):
        if year==2025: raw=(ROOT/'research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet').read_bytes()
        else:
            with urlopen(f'https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{year}.parquet',timeout=120) as r: raw=r.read()
        digest=hashlib.sha256(raw).hexdigest()
        if digest!=prior.HASHES[year]: raise ValueError('hash mismatch '+str(year))
        data=parse(pd.read_parquet(BytesIO(raw),columns=COLS),year); games.extend(data); sources[str(year)]={'sha256':digest,'games':len(data)}
    rows,coefs=prior.predict(features(games))
    metrics,ngames=prior.score(rows,draws=5000,seed=27905)
    seasons={}
    for s in (2024,2025):
        r=[x for x in rows if x['season']==s]
        seasons[str(s)]={'team_games':len(r),'games':len({x['id'] for x in r}),'hit_rate':float(np.mean([x['y'] for x in r])),'mean_baseline':float(np.mean([x['base'] for x in r])),'mean_candidate':float(np.mean([x['candidate'] for x in r]))}
    out={'family_id':FAMILY,'sample_id':SAMPLE,'sources':sources,'team_games':len(rows),'games':ngames,'seasons':seasons,'coefficient_range':list(map(float,[min(coefs),max(coefs)])),'metrics':metrics,'market':'unavailable'}
    with (HERE/'results.json').open('x') as f: json.dump(out,f,indent=2); f.write('\n')
    print(json.dumps(out,indent=2))
if __name__=='__main__': main()
