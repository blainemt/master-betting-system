"""One registered exploratory historical free-throw-attempt interaction look."""
import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
LEDGER = Path('research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl')
SOURCE = HERE.parent/'round_150/player_free_throw_attempts_2003.parquet'
SOURCE_HASH = '050f1d5422b6702d20f8c349a565c4a5fa26484451dcb28fb047fa0460fc5563'
SAMPLE = 'NBA-FREE-THROW-ATTEMPTS-2002-03-R150'
FAMILIES = ['nba|player_free_throw_attempts_alt|b2b_x_ewm3_form_interaction', 'nba|player_free_throw_attempts_alt|matchup_x_baseline_favorite_orientation']

def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec);spec.loader.exec_module(obj);return obj

assembler=module('r150',HERE.parent/'round_150/study.py')
evaluator=module('r138',HERE.parent/'round_138/study.py')

def check_ledger(records,legacy,prereg_hash):
    own=[r for r in records if r.get('round')==153 and r.get('lane')=='alt_line_coeffs']
    if len(own)!=1 or own[0].get('record_type')!='planned_look' or own[0].get('status')!='PLANNED_EXPLORATORY' or own[0].get('sample_id')!=SAMPLE or own[0].get('family_ids')!=FAMILIES or own[0].get('prereg_sha256')!=prereg_hash:
        raise RuntimeError('missing, consumed or incorrect registration')
    for r in records:
        family_set=set(r.get('family_ids',[])) | {r.get('family_id')}
        if r.get('record_type')=='scored_look' and family_set.intersection(FAMILIES):
            raise RuntimeError('interaction family already scored')
    overlap=[r for r in records if any(x in str(r.get('sample_id','')).lower() for x in ('2002-03','2002-2003')) and r.get('record_type') in ('scored_look','sample_closure')]
    if len(overlap)!=1 or overlap[0].get('round')!=150 or overlap[0].get('record_type')!='scored_look':
        raise RuntimeError('overlap sample changed or closed')
    if any(any(x in str(r.get('sample_id','')).lower() for x in ('2002-03','2002-2003')) for r in legacy):
        raise RuntimeError('legacy overlap')

def main():
    if (HERE/'results.json').exists(): raise RuntimeError('already scored')
    rel=str((HERE/'PREREG.md').relative_to(Path.cwd()))
    subprocess.run(['git','cat-file','-e','252bc7cb1:'+rel],check=True)
    subprocess.run(['git','diff','--quiet','252bc7cb1','--',rel],check=True)
    records=[json.loads(x) for x in LEDGER.read_text().splitlines() if x.strip()]
    legacy=json.loads(Path('research/model_continuous/look_ledger/ledger.json').read_text())['samples']
    check_ledger(records,legacy,hashlib.sha256((HERE/'PREREG.md').read_bytes()).hexdigest())
    digest=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    if digest!=SOURCE_HASH:raise RuntimeError('source hash mismatch')
    cols=['game_id','athlete_id','team_id','opponent_team_id','game_date','season','season_type','did_not_play','minutes','free_throws_attempted']
    data=pd.read_parquet(SOURCE,columns=cols)
    if not data.season.eq(2003).all() or not data.season_type.eq(2).all():raise RuntimeError('unexpected season')
    data=data.rename(columns={'game_id':'gid','athlete_id':'pid','team_id':'team','opponent_team_id':'opp','game_date':'date','did_not_play':'dnp','minutes':'min','free_throws_attempted':'free_attempts'})
    events,counts=assembler.assemble(data[assembler.COLS])
    results={kind:evaluator.evaluate(events,kind) for kind in ('fatigue_form','matchup_orientation')}
    metrics=[m for result in results.values() for m in (result['metrics'] if result['metrics'] else [None,None])]
    for item,adj in zip(metrics,assembler.holm([m['raw_for_holm'] if m else 1. for m in metrics])):
        if item is not None: del item['raw_for_holm']; item['holm_p']=float(adj)
    out={'sample':SAMPLE,'source_sha256':digest,'counts':counts,'assembled_events':len(events),'results':results}
    with (HERE/'results.json').open('x') as f:json.dump(out,f,indent=2);f.write('\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()
