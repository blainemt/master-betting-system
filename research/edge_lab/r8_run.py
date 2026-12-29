"""Frozen R8 margin-conditioned price and grid experiments; offline and research only."""
from pathlib import Path
from collections import defaultdict, Counter
import sys, json, math, sqlite3, subprocess, gzip
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_run as r5
from edge_lab.stats import bh
CONFIG=[(31,'basketball_nba','player_points',None),(32,'basketball_nba','player_rebounds',None),
        (33,'basketball_nba','player_assists',None),(34,'basketball_nba','player_threes',None),
        (35,'icehockey_nhl','player_points',None),(36,'icehockey_nhl','player_shots_on_goal',None)]
COMMIT='6d0b603'
RUN=r5.ROOT/'research/loop_runs/edge_r8_2026-10-30'

def build(db,sport,regular,receipt):
    cfg=[c for c in CONFIG if c[1]==sport]; markets=[c[2] for c in cfg]
    _,modal,cov=r5.ev.contracts(db,r5.ROOT/'data',sport,markets,include_quotes=True)
    panels=defaultdict(list); exclusions=defaultdict(Counter)
    for number,_,target,_ in cfg:
        for r in modal:
            if r['market']!=target or r5.season(r['date']) not in (2023,2024,2025): continue
            reason=None
            if (sport,r['gid']) not in regular: reason='not_certified_regular'
            elif not r5.half(r['line']): reason='non_half_target'
            qs=[q for q in r['quotes'] if r5.valid(q)]
            if not reason and len(qs)<2: reason='fewer_than_two_target_books'
            if reason:
                exclusions[number][reason]+=1; continue
            f,detail=features(qs)
            z={k:r[k] for k in ('event_id','gid','pid','date','player','line','actual','y')}
            z.update(sport=sport,season=r5.season(r['date']),books=len(qs),
                     p0=float(np.median([r5.ev.devig(q['over_price'],q['under_price']) for q in qs])),
                     min_snapshot=min(q['snapshot_ts'] for q in qs),max_snapshot=max(q['snapshot_ts'] for q in qs),
                     commence=qs[0]['commence_time'])
            for side in ('over','under'):
                z[side+'_decimal'],z[side+'_book'],z[side+'_snapshot']=r5.observed_median(qs,side)
            z['features']=[math.log(r['line']+.5)]+f
            assert r['actual']!=r['line']
            assert all((r5.ev.utc(q['commence_time'])-r5.ev.utc(q['snapshot_ts'])).total_seconds()>=300 for q in qs)
            receipt.write(json.dumps(dict(hypothesis=f'R8-{number-30:02}',row=z,quotes=qs,book_features=detail))+'\n')
            panels[number].append(z)
    cov={k:v for k,v in cov.items() if k not in ('unmatched','push_modal_references','push_contracts')}
    return panels,{str(k):dict(v) for k,v in exclusions.items()},cov

def features(qs):
    detail=[]
    for q in qs:
        a=1/r5.ev.decimal(q['over_price']); c=1/r5.ev.decimal(q['under_price'])
        v=a+c-1; p=a/(a+c); w=1/max(.01,v)
        def heap(x):return int(abs(abs(x)-10*math.floor(abs(x)/10+.5))<1e-8)
        detail.append(dict(book=q['book'],v=v,p=p,w=w,hover=heap(q['over_price']),hunder=heap(q['under_price'])))
    x1=sum(z['w']*z['p'] for z in detail)/sum(z['w'] for z in detail)-sum(z['p'] for z in detail)/len(detail)
    x2=sum(z['hover']-z['hunder'] for z in detail)/len(detail)
    return [x1,x2],detail

def main():
    RUN.mkdir(parents=True,exist_ok=True)
    assert subprocess.check_output(['git','show',COMMIT+':research/edge_lab/HYPOTHESES_R8.md'],cwd=r5.ROOT)==(HERE/'HYPOTHESES_R8.md').read_bytes()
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
    result=dict(prereg_commit=COMMIT,protocol_sha256=r5.digest(HERE/'HYPOTHESES_R8.md'),
        runner_sha256=r5.digest(Path(__file__)),adapter_sha256=r5.digest(HERE/'r5_run.py'),
        source_db_sha256=source_hash,bootstrap_reps=9999,family_size=24,bh_level=.1,
        coverage=coverage,hypotheses=[],live_comparison='unavailable: no archived timestamp-safe current-live forecasts on historical cohort',
        limitations=['Previously exposed history; chronological OOS, not blind confirmation.',
        'Margin and price-grid features may proxy source selection; no causal bookmaker information claim.',
        'Closing proxy only; no independent later close or measured CLV.',
        'Fixed-fit game bootstrap omits training parameter uncertainty.',
        'Raw outcome-cache retrieval vintage not certified; no box predictors.',
        'Offline cached data only, zero Odds API calls/spend.'])
    predictions=[]
    for number,sport,target,_ in CONFIG:
        cohort=panels.get(number,[])
        try:
            # Reuse exact frozen estimator/policy; independently seed all R8 inference below.
            h,rows=r5.evaluate(number,cohort)
        except RuntimeError as error:
            train=[r for r in cohort if r['season'] in (2023,2024)]
            h=dict(unavailable=str(error),train_n=len(train),train_games=len({r['event_id'] for r in train}))
            rows=[]
        h['id']=f'R8-{number-30:02}'
        h.update(sport=sport,target=target,exclusions=exclusions.get(str(number),{}),
                 eligible_test_n=sum(r['season']==2025 for r in cohort),
                 eligible_test_games=len({r['event_id'] for r in cohort if r['season']==2025}))
        values=dict(A=[r['ll_gain_nv'] for r in rows],B=[r['ll_gain_base'] for r in rows],
                    C=[r['profit'] for r in rows if r['selected']],
                    D=[(r['y']-r['base'])**2-(r['y']-r['candidate'])**2 for r in rows])
        h['endpoints']={}
        for e,key in enumerate('ABCD',1):
            seed=20261030+100*number+e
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
    (HERE/'results_r8.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('ROI BH discoveries:',result['survivors'],'GO:',result['go'],flush=True)
if __name__=='__main__': main()
