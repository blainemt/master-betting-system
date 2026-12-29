"""Single preregistered, unpriced, exploratory NBA blocks interaction look."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import urllib.request

import pandas as pd

HERE = Path(__file__).resolve().parent
LEDGER = Path('research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl')
SAMPLE = 'NBA-PRA-2003-04-R145'
FAMILIES = ('nba|player_blocks_alt|b2b_x_ewm3_form_interaction', 'nba|player_blocks_alt|matchup_x_baseline_favorite_orientation')
URL = 'https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_player_boxscores/player_box_2004.parquet'

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

blocks = module('blocks136', HERE.parent/'round_136/study.py')
interactions = module('interactions138', HERE.parent/'round_138/study.py')

def assemble(data):
    if not data.season.eq(2004).all() or not data.season_type.eq(2).all():
        raise ValueError('season filter violated')
    data = data.rename(columns={'game_id':'gid','athlete_id':'pid','team_id':'team','opponent_team_id':'opp','game_date':'date','did_not_play':'dnp','minutes':'min','blocks':'block'}).copy()
    data['season'] = 2019  # Only after strict 2004 filter; R136's assembler is fixed to 2019.
    return blocks.assemble(data[blocks.COLS])

def check_ledger(records, legacy):
    own = [r for r in records if r.get('round') == 146 and r.get('lane') == 'alt_line_coeffs']
    if len(own) != 1 or own[0].get('record_type') != 'planned_look' or own[0].get('status') != 'PLANNED_EXPLORATORY' or own[0].get('sample_id') != SAMPLE or own[0].get('family_ids') != list(FAMILIES):
        raise RuntimeError('missing, duplicated or consumed planned registration')
    if own[0].get('prereg_sha256') != hashlib.sha256((HERE/'PREREG.md').read_bytes()).hexdigest():
        raise RuntimeError('prereg hash mismatch')
    for r in records:
        if r is own[0]:
            continue
        if r.get('record_type') == 'scored_look' and any(f in r.get('family_ids', [r.get('family_id')]) for f in FAMILIES):
            raise RuntimeError('interaction family already scored')
        if '2003-04' in r.get('sample_id', '') and r.get('record_type') not in ('planned_look', 'scored_look'):
            raise RuntimeError('unexpected overlapping sample record')
    overlap = [r for r in records if '2003-04' in r.get('sample_id', '') and r.get('record_type') == 'scored_look']
    if len(overlap) != 1 or overlap[0].get('round') != 145:
        raise RuntimeError('overlapping sample count changed')
    if any('2003-04' in json.dumps(r) or '2003-2004' in json.dumps(r) for r in legacy):
        raise RuntimeError('legacy overlap')

def main():
    if (HERE/'results.json').exists() or (HERE/'player_blocks_2004.parquet').exists():
        raise RuntimeError('source or results already exist')
    prereg = HERE/'PREREG.md'
    rel = str(prereg.relative_to(Path.cwd()))
    subprocess.run(['git','cat-file','-e','0c2fd9ce1:'+rel], check=True)
    subprocess.run(['git','diff','--quiet','0c2fd9ce1','--',rel], check=True)
    records = [json.loads(line) for line in LEDGER.read_text().splitlines() if line.strip()]
    legacy = json.loads(Path('research/model_continuous/look_ledger/ledger.json').read_text())['samples']
    check_ledger(records, legacy)
    with urllib.request.urlopen(urllib.request.Request(URL, headers={'User-Agent':'paper-research/1.0'}), timeout=90) as response:
        raw = response.read(150_000_001)
    if len(raw) > 150_000_000:
        raise RuntimeError('archive exceeds limit')
    cols = ['game_id','athlete_id','team_id','opponent_team_id','game_date','season','season_type','did_not_play','minutes','blocks']
    data = pd.read_parquet(io.BytesIO(raw), columns=cols)
    data = data.loc[(data.season == 2004) & (data.season_type == 2)].copy()
    if data.empty:
        raise RuntimeError('no eligible season rows')
    source = HERE/'player_blocks_2004.parquet'
    data.to_parquet(source, index=False)
    events, counts = assemble(data)
    results = {kind: interactions.evaluate(events, kind) for kind in ('fatigue_form','matchup_orientation')}
    metrics = [m for result in results.values() for m in (result['metrics'] if result['metrics'] else [None,None])]
    for item, adj in zip(metrics, blocks.holm([m['raw_for_holm'] if m else 1. for m in metrics])):
        if item is not None:
            del item['raw_for_holm']
            item['holm_p'] = float(adj)
    out = {'sample':SAMPLE,'source_url':URL,'raw_sha256':hashlib.sha256(raw).hexdigest(),'selected_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'counts':counts,'assembled_events':len(events),'results':results}
    with (HERE/'results.json').open('x') as f:
        json.dump(out,f,indent=2); f.write('\n')
    print(json.dumps(out,indent=2))

if __name__ == '__main__':
    main()
