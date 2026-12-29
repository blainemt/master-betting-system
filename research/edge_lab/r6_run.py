"""Offline R6 frozen cross-market residual tests. No live writes or network."""
from pathlib import Path
import csv
import json
import sqlite3
import subprocess
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r5_run as r5
from edge_lab.stats import bh

CONFIG = [
    (11, 'icehockey_nhl', 'player_shots_on_goal', 'player_points'),
    (12, 'basketball_nba', 'player_assists', 'player_rebounds'),
    (13, 'basketball_nba', 'player_rebounds', 'player_assists'),
    (14, 'basketball_nba', 'player_assists', 'player_threes'),
    (15, 'basketball_nba', 'player_points', 'player_rebounds'),
    (16, 'basketball_nba', 'player_threes', 'player_assists'),
]

def main():
    registered = subprocess.check_output(['git', 'show', '6176df1:research/edge_lab/HYPOTHESES_R6.md'], cwd=r5.ROOT)
    assert registered == (HERE/'HYPOTHESES_R6.md').read_bytes()
    r5.self_checks()
    r5.CONFIG = CONFIG
    r5.ev.outcomes = r5.safe_outcomes
    regular, raw_files = r5.regular_games()
    dbpath = r5.ROOT/'data/odds_hist.db'
    source_hash = r5.digest(dbpath)
    db = sqlite3.connect(f'file:{dbpath}?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    db.execute('BEGIN')
    panels, exclusions, coverage = {}, {}, {}
    for sport in sorted({c[1] for c in CONFIG}):
        configs = [c for c in CONFIG if c[1] == sport]
        rows, exc, cov = r5.panel(db, sport, [c[2] for c in configs], [c[3] for c in configs], regular)
        panels.update(rows); exclusions.update(exc); coverage[sport] = cov
        print(sport, {k: len(v) for k,v in rows.items()}, flush=True)
    db.close()
    assert source_hash == r5.digest(dbpath), 'Source changed during run; fail closed'
    result = dict(prereg_commit='6176df1', protocol_sha256=r5.digest(HERE/'HYPOTHESES_R6.md'),
                  runner_sha256=r5.digest(Path(__file__)), adapter_sha256=r5.digest(HERE/'r5_run.py'),
                  source_db_sha256=source_hash, bootstrap_reps=9999, family_size=24,
                  bh_level=.1, coverage=coverage, hypotheses=[], live_comparison='unavailable: no archived timestamp-safe incumbent on this historical cohort',
                  limitations=['Previously exposed history: chronological OOS, not blind confirmation.',
                               'Closing proxies only, no independent later closes or measured CLV.',
                               'Fixed-fit bootstrap excludes training-parameter uncertainty.',
                               'Raw outcome retrieval vintage not certified. No box predictor features.',
                               'No network or Odds API calls; zero spend.'])
    predictions = []
    for number, sport, target, aux in CONFIG:
        try:
            h, rows = r5.evaluate(number, panels.get(number, []))
        except RuntimeError as error:
            cohort=panels.get(number, [])
            train=[r for r in cohort if r['season'] in (2023,2024)]
            test=[r for r in cohort if r['season']==2025]
            h=dict(unavailable=str(error),train_n=len(train),train_games=len({r['event_id'] for r in train}),
                   test_n_available=len(test),test_games_available=len({r['event_id'] for r in test}),
                   endpoints={k:r5.infer([],[],0) for k in 'ABC'})
            rows=[]
        h['id'] = f'R6-{number-10:02}'
        h.update(sport=sport, target=target, auxiliary=aux, exclusions=exclusions.get(str(number), {}))
        values = [(r['y']-r['base'])**2-(r['y']-r['candidate'])**2 for r in rows]
        h['endpoints']['D'] = r5.infer(values, [r['event_id'] for r in rows], 20261029+100*number+4)
        for key,e in h['endpoints'].items():
            e['seed'] = 20261029+100*number+'ABCD'.index(key)+1
        result['hypotheses'].append(h)
        predictions.extend(dict(hypothesis=h['id'], **{k:v for k,v in r.items() if k!='features'}) for r in rows)
        print(h['id'], h['endpoints'], flush=True)
    endpoints = [h['endpoints'][k] for h in result['hypotheses'] for k in 'ABCD']
    for e,q in zip(endpoints, bh([e['p'] for e in endpoints])):
        e['q'] = q
    for h in result['hypotheses']:
        c=h['endpoints']['C']
        h['roi_bh_discovery']=bool(c['q']<=.1 and c['effect'] is not None and c['effect']>0)
        h['go']=bool(c['n']>=200 and c['games']>=100 and all(e['q']<=.1 and e['ci'][0] is not None and e['ci'][0]>0 for e in h['endpoints'].values()))
        h['promoted']=False
    result['survivors']=[h['id'] for h in result['hypotheses'] if h['roi_bh_discovery']]
    result['go']=[h['id'] for h in result['hypotheses'] if h['go']]
    result['fdr_discoveries']=[dict(hypothesis=h['id'],endpoint=k,**e) for h in result['hypotheses'] for k,e in h['endpoints'].items() if e['q']<=.1 and e['effect'] is not None and e['effect']>0]
    used={(sport,r['gid']) for number,sport,_,_ in CONFIG for r in panels.get(number,[])}
    result['raw_outcome_files']=[dict(path=str(raw_files[k].relative_to(r5.ROOT)),sha256=r5.digest(raw_files[k])) for k in sorted(used)]
    result['regular_metadata_files']=[dict(path=str(p.relative_to(r5.ROOT)),sha256=r5.digest(p)) for p in sorted(r5.REGULAR_METADATA_FILES)]
    result['outcome_adapter_exclusions']=r5.OUTCOME_EXCLUSIONS
    with (HERE/'r6_predictions.csv').open('w') as f:
        fields=sorted(set().union(*(r.keys() for r in predictions)))
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(predictions)
    result['predictions_sha256']=r5.digest(HERE/'r6_predictions.csv')
    (HERE/'results_r6.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('ROI BH discoveries:',result['survivors'],'GO:',result['go'],flush=True)

if __name__=='__main__':
    main()
