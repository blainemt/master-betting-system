"""Registered unpriced exploratory shot-attempt interaction study."""
import hashlib
import importlib.util
import io
import json
import subprocess
import urllib.request
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
LEDGER = Path('research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl')
SOURCE = HERE / 'player_field_goal_attempts_2002.parquet'
URL = 'https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_player_boxscores/player_box_2002.parquet'
SAMPLE = 'NBA-FIELD-GOAL-ATTEMPTS-2001-02-R156'
FAMILIES = ['nba|player_field_goal_attempts_alt|b2b_x_ewm3_form_interaction', 'nba|player_field_goal_attempts_alt|matchup_x_baseline_favorite_orientation']
COLS = ['game_id','athlete_id','team_id','opponent_team_id','game_date','season','season_type','did_not_play','minutes','field_goals_attempted']

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec); spec.loader.exec_module(obj); return obj

assembler = module('r154', HERE.parent / 'round_154/study.py')
evaluator = module('r138', HERE.parent / 'round_138/study.py')

def check_ledger(records, legacy, digest):
    own = [r for r in records if r.get('round') == 156 and r.get('lane') == 'alt_line_coeffs']
    if len(own) != 1 or own[0].get('record_type') != 'planned_look' or own[0].get('status') != 'PLANNED_EXPLORATORY' or own[0].get('sample_id') != SAMPLE or own[0].get('family_ids') != FAMILIES or own[0].get('prereg_sha256') != digest:
        raise RuntimeError('missing, consumed, or incorrect registration')
    for family in FAMILIES:
        if sum(r.get('record_type') == 'scored_look' and (r.get('family_id') == family or family in r.get('family_ids', [])) for r in records) >= 3:
            raise RuntimeError('closed family')
    def overlaps(r):
        s = str(r.get('sample_id', '')).lower()
        return '2001-02' in s or '2001-2002' in s
    if any(overlaps(r) and r.get('record_type') in ('scored_look','sample_closure') for r in records) or any(overlaps(r) for r in legacy):
        raise RuntimeError('overlapping sample or closure')

def main():
    if SOURCE.exists() or (HERE / 'results.json').exists(): raise RuntimeError('source or results already exist')
    rel = str((HERE / 'PREREG.md').relative_to(Path.cwd()))
    subprocess.run(['git','cat-file','-e','74e0e90ff:'+rel],check=True)
    subprocess.run(['git','diff','--quiet','74e0e90ff','--',rel],check=True)
    records = [json.loads(x) for x in LEDGER.read_text().splitlines() if x.strip()]
    legacy = json.loads(Path('research/model_continuous/look_ledger/ledger.json').read_text())['samples']
    check_ledger(records, legacy, hashlib.sha256((HERE / 'PREREG.md').read_bytes()).hexdigest())
    deps = {}
    for num in (138,154):
        path = HERE.parent / f'round_{num}/study.py'
        subprocess.run(['git','diff','--quiet','HEAD','--',str(path)],check=True)
        deps[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    req = urllib.request.Request(URL, headers={'User-Agent':'paper-research/1.0'})
    with urllib.request.urlopen(req,timeout=90) as response: raw = response.read(150_000_001)
    if len(raw)>150_000_000: raise RuntimeError('archive exceeds limit')
    data = pd.read_parquet(io.BytesIO(raw),columns=COLS)
    data = data.loc[data.season.eq(2002) & data.season_type.eq(2)].copy()
    if data.empty: raise RuntimeError('no regular-season 2002 data')
    data.to_parquet(SOURCE,index=False)
    selected_hash = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    data = data.rename(columns={'game_id':'gid','athlete_id':'pid','team_id':'team','opponent_team_id':'opp','game_date':'date','did_not_play':'dnp','minutes':'min','field_goals_attempted':'field_attempts'})
    # R154 filters on 2003. Adjust the copied season tag only after filtering to 2002.
    data['season'] = 2003
    events, counts = assembler.assemble(data[assembler.COLS])
    results = {kind:evaluator.evaluate(events,kind) for kind in ('fatigue_form','matchup_orientation')}
    metrics = [m for result in results.values() for m in (result['metrics'] if result['metrics'] else [None,None])]
    for item, adj in zip(metrics,assembler.holm([m['raw_for_holm'] if m else 1. for m in metrics])):
        if item is not None: del item['raw_for_holm']; item['holm_p'] = float(adj)
    out = {'sample':SAMPLE,'source_url':URL,'raw_sha256':hashlib.sha256(raw).hexdigest(),'selected_sha256':selected_hash,'dependencies_sha256':deps,'counts':counts,'assembled_events':len(events),'results':results}
    with (HERE/'results.json').open('x') as f: json.dump(out,f,indent=2); f.write('\n')
    print(json.dumps(out,indent=2))

if __name__ == '__main__': main()
