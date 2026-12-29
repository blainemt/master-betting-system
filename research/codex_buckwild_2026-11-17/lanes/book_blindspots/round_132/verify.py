#!/usr/bin/env python3
"""Independent point reconstruction from the retained event slice."""
import gzip,hashlib,json
from pathlib import Path
import pandas as pd
D=Path(__file__).resolve().parent
expected=json.loads((D/'followup_results.json').read_text())
events=pd.read_csv(D/'selected_pbp.csv.gz',low_memory=False)
rows=[]
for season in ('2024-25','2025-26'):
    approved={int(x['gid']) for x in expected['games'] if x['season']==season and x['valid']}
    g=events[events.gameId.isin(approved)].copy()
    g=g[(g.actionType.fillna('').str.lower()=='substitution') &
        (g.subType.fillna('').str.lower()=='in')].copy()
    g['personId']=pd.to_numeric(g.personId,errors='coerce')
    g=g[g.personId.notna() & (g.personId>0)].drop_duplicates(['gameId','personId'])
    box=pd.read_parquet(Path('research/codex_buckwild_2026-11-17/lanes/nba_sims/round_50')/('game_logs_'+season+'.parquet'),
                        columns=['game_id','player_id','season','minutes'])
    assert box.season.eq(season).all()
    box['game_id']=pd.to_numeric(box.game_id,errors='raise')
    box['player_id']=pd.to_numeric(box.player_id,errors='raise')
    box=box[box.game_id.isin(approved)]
    assert not box.duplicated(['game_id','player_id']).any()
    m=g.merge(box,how='left',left_on=['gameId','personId'],right_on=['game_id','player_id'],validate='one_to_one',indicator=True)
    mismatch=(m.minutes.isna() | m.minutes.le(0)).sum()
    rows.append({'season':season,'entries':len(m),'mismatch':int(mismatch)})
    assert len(m)==sum(x['entries'] for x in expected['games'] if x['season']==season and x['valid'])
    assert mismatch==sum(x['mismatch'] for x in expected['games'] if x['season']==season and x['valid'])
with gzip.open(D/'receipts.json.gz','rt') as f:
    receipts=json.load(f)
assert len(receipts)==40 and all(r['status']==403 for r in receipts)
assert all(hashlib.sha256(bytes.fromhex(r['response_hex'])).hexdigest()==r['sha256'] for r in receipts)
out={'point_reconstruction':rows,'http_receipts_hash_checked':len(receipts),
     'limitations':'Does not independently verify calendar, historical provenance, game selection, source completeness, entry semantics, confidence intervals or sample construction.'}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
