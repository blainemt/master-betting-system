"""Frozen R10 scheduled clock and weekly context experiments; offline and research only."""
from pathlib import Path
from collections import defaultdict, Counter
import sys, json, math, sqlite3, subprocess, gzip
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_run as r5
from edge_lab.stats import bh
CONFIG=[(21,'basketball_nba','player_points',None),(22,'basketball_nba','player_rebounds',None),
        (23,'basketball_nba','player_assists',None),(24,'basketball_nba','player_threes',None),
        (25,'icehockey_nhl','player_points',None),(26,'icehockey_nhl','player_shots_on_goal',None)]
COMMIT='c94a12c'
RUN=r5.ROOT/'research/loop_runs/edge_r9_2026-10-31/r10'

def build(db,sport,regular,receipt):
    cfg=[c for c in CONFIG if c[1]==sport]
    r5.CONFIG=CONFIG
    original=r5.ev.contracts
    source={}
    def capture(*args,**kwargs):
        contracts,modal,coverage=original(*args,**kwargs)
        for row in modal:
            source[(row['event_id'],row['market'],row['pid'])]=[q for q in row['quotes'] if r5.valid(q)]
        return contracts,modal,coverage
    r5.ev.contracts=capture
    try:
        panels,exclusions,cov=r5.panel(db,sport,[c[2] for c in cfg],[],regular)
    finally:
        r5.ev.contracts=original
    from zoneinfo import ZoneInfo
    for number,_,target,_ in cfg:
        kept=[]; exc=Counter(exclusions.get(str(number),{}))
        for r in panels.get(number,[]):
            qs=source[(r['event_id'],target,r['pid'])]
            starts={r5.ev.utc(q['commence_time']) for q in qs}
            if len(starts)!=1:
                exc['conflicting_start_times']+=1; continue
            at=next(iter(starts)).astimezone(ZoneInfo('America/New_York'))
            hour=at.hour+at.minute/60
            cyclic=[math.sin(2*math.pi*hour/24),math.cos(2*math.pi*hour/24),
                    math.sin(2*math.pi*at.weekday()/7),math.cos(2*math.pi*at.weekday()/7)]
            r['features']+=cyclic
            receipt.write(json.dumps(dict(hypothesis=f'R10-{number-20:02}',event_id=r['event_id'],pid=r['pid'],
                line=r['line'],features=r['features'],eastern_start=at.isoformat(),quotes=qs))+'\n')
            kept.append(r)
        panels[number]=kept; exclusions[str(number)]=dict(exc)
    return panels,exclusions,cov

def main():
    RUN.mkdir(parents=True,exist_ok=True)
    assert subprocess.check_output(['git','show',COMMIT+':research/edge_lab/HYPOTHESES_R10.md'],cwd=r5.ROOT)==(HERE/'HYPOTHESES_R10.md').read_bytes()
    r5.self_checks(); r5.ev.outcomes=r5.safe_outcomes
    regular,raw_files=r5.regular_games()
    dbpath=r5.ROOT/'data/odds_hist.db'; source_hash=r5.digest(dbpath)
    db=sqlite3.connect(f'file:{dbpath}?mode=ro',uri=True); db.row_factory=sqlite3.Row; db.execute('BEGIN')
    panels={}; exclusions={}; coverage={}
    with gzip.open(RUN/'quote_receipts.jsonl.gz','wt',compresslevel=1) as receipt:
        for sport in sorted({c[1] for c in CONFIG}):
            rows,exc,cov=build(db,sport,regular,receipt)
            panels.update(rows); exclusions.update(exc); coverage[sport]=cov
            print(sport,{k:len(v) for k,v in rows.items()},flush=True)
    db.close()
    assert source_hash==r5.digest(dbpath),'Source database changed; fail closed'
    result=dict(prereg_commit=COMMIT,protocol_sha256=r5.digest(HERE/'HYPOTHESES_R10.md'),
        runner_sha256=r5.digest(Path(__file__)),adapter_sha256=r5.digest(HERE/'r5_run.py'),
        source_db_sha256=source_hash,bootstrap_reps=9999,family_size=24,bh_level=.1,
        coverage=coverage,hypotheses=[],live_comparison='unavailable: no archived timestamp-safe current-live forecasts on historical cohort',
        limitations=['Previously exposed history; chronological OOS, not blind confirmation.',
        'Scheduled Eastern clock is a context proxy, not venue-local body clock or a causal mechanism.',
        'Closing proxy only; no independent later close or measured CLV.',
        'Fixed-fit game bootstrap omits training parameter uncertainty.',
        'Raw outcome-cache retrieval vintage not certified; no box predictors.',
        'Offline cached data only, zero Odds API calls/spend.'])
    predictions=[]
    for number,sport,target,_ in CONFIG:
        cohort=panels.get(number,[])
        try:
            # Reuse exact frozen estimator/policy; independently seed all R10 inference below.
            h,rows=r5.evaluate(number,cohort)
        except RuntimeError as error:
            train=[r for r in cohort if r['season'] in (2023,2024)]
            h=dict(unavailable=str(error),train_n=len(train),train_games=len({r['event_id'] for r in train}))
            rows=[]
        h['id']=f'R10-{number-20:02}'
        h.update(sport=sport,target=target,exclusions=exclusions.get(str(number),{}),
                 eligible_test_n=sum(r['season']==2025 for r in cohort),
                 eligible_test_games=len({r['event_id'] for r in cohort if r['season']==2025}))
        values=dict(A=[r['ll_gain_nv'] for r in rows],B=[r['ll_gain_base'] for r in rows],
                    C=[r['profit'] for r in rows if r['selected']],
                    D=[(r['y']-r['base'])**2-(r['y']-r['candidate'])**2 for r in rows])
        h['endpoints']={}
        for e,key in enumerate('ABCD',1):
            seed=20261031+100*(number-20)+e
            events=[r['event_id'] for r in rows if key!='C' or r['selected']]
            h['endpoints'][key]=dict(r5.infer(values[key],events,seed),seed=seed)
        result['hypotheses'].append(h)
        predictions.extend(dict(hypothesis=h['id'],**r) for r in rows)
        print(h['id'],h['endpoints'],flush=True)
    endpoints=[h['endpoints'][k] for h in result['hypotheses'] for k in 'ABCD']
    for e,q in zip(endpoints,bh([e['p'] for e in endpoints])): e['q']=q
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
    with gzip.open(RUN/'predictions.jsonl.gz','wt',compresslevel=6) as f:
        for row in predictions: f.write(json.dumps(row,default=lambda value:value.item())+'\n')
    result['predictions_sha256']=r5.digest(RUN/'predictions.jsonl.gz')
    result['quote_receipts_sha256']=r5.digest(RUN/'quote_receipts.jsonl.gz')
    (HERE/'results_r10.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    (RUN/'results_r9.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('ROI BH discoveries:',result['survivors'],'GO:',result['go'],flush=True)
if __name__=='__main__': main()
