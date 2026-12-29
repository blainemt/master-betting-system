"""Frozen R11 scheduled clock and weekly context experiments; offline and research only."""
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
COMMIT='33b0445'
RUN=r5.ROOT/'research/loop_runs/edge_r11_2026-10-31'

ORIGINAL_FIT=r5.fit_predict
def conditional_fit(train,test,number,candidate):
    width=3 if candidate else 2
    subset=lambda rows:[dict(r,features=r['features'][:width]) for r in rows]
    return ORIGINAL_FIT(subset(train),subset(test),number,True)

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
    histories=defaultdict(list)
    for row in r5.safe_outcomes(r5.ROOT/'data',r5.ev.SPORTS[sport]):
        if (sport,row['gid']) in regular:
            histories[row['pid']].append(row)
    for rows in histories.values(): rows.sort(key=lambda r:(r['date'],r['gid']))
    from bisect import bisect_left
    from scipy.stats import nbinom
    from scipy.special import logit
    priors={}
    for number,_,target,_ in cfg:
        stat=r5.ev.STATS[r5.ev.SPORTS[sport]][target]
        validval=lambda r: stat in r and math.isfinite(r[stat]) and r[stat]>=0 and float(r[stat]).is_integer()
        training=[r[stat] for rows in histories.values() for r in rows if r5.season(r['date']) in (2023,2024) and validval(r)]
        assert len(training)>=500
        league=float(np.mean(training)); alpha=max(.0001,(float(np.var(training))-league)/league**2)
        priors[str(number)]=dict(n=len(training),mean=league,alpha=alpha)
        kept=[]; exc=Counter(exclusions.get(str(number),{}))
        for r in panels.get(number,[]):
            qs=source[(r['event_id'],target,r['pid'])]
            cutoff=min(r5.ev.utc(q['snapshot_ts']).date().isoformat() for q in qs)
            rows=histories.get(r['pid'],[])
            stop=bisect_left([o['date'] for o in rows],cutoff)
            hist=rows[max(0,stop-25):stop]
            if len(hist)<10:
                exc['fewer_than_ten_prior_appearances']+=1; continue
            if not all(validval(o) for o in hist) or len({o['gid'] for o in hist})!=len(hist):
                exc['invalid_or_duplicate_history']+=1; continue
            vals=np.array([o[stat] for o in hist]); n=len(vals)
            mu=float((vals.sum()+10*league)/(n+10)); size=1/alpha
            znb=float(nbinom.pmf(0,size,size/(size+mu)))
            pnb=float(nbinom.sf(r['line'],size,size/(size+mu)))
            zh=float((np.sum(vals==0)+25*znb)/(n+25))
            ph=float((1-zh)*pnb/(1-znb))
            clip=lambda x:float(np.clip(x,1e-6,1-1e-6))
            r.update(pnb=clip(pnb),ph=clip(ph),mu=mu,znb=znb,zh=zh,history_cutoff=cutoff)
            r['features'] += [float(logit(clip(pnb))-logit(r['p0'])),float(logit(clip(ph))-logit(clip(pnb)))]
            receipt.write(json.dumps(dict(hypothesis=f'R11-{number-20:02}',event_id=r['event_id'],pid=r['pid'],
                line=r['line'],features=r['features'],history=[dict(gid=o['gid'],date=o['date'],value=o[stat]) for o in hist],
                cutoff=cutoff,prior=priors[str(number)],quotes=qs))+'\n')
            kept.append(r)
        panels[number]=kept; exclusions[str(number)]=dict(exc)
    cov['hurdle_priors']=priors
    return panels,exclusions,cov

def main():
    RUN.mkdir(parents=True,exist_ok=True)
    assert subprocess.check_output(['git','show',COMMIT+':research/edge_lab/HYPOTHESES_R11.md'],cwd=r5.ROOT)==(HERE/'HYPOTHESES_R11.md').read_bytes()
    r5.self_checks(); r5.ev.outcomes=r5.safe_outcomes
    r5.fit_predict=conditional_fit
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
    result=dict(prereg_commit=COMMIT,protocol_sha256=r5.digest(HERE/'HYPOTHESES_R11.md'),
        runner_sha256=r5.digest(Path(__file__)),adapter_sha256=r5.digest(HERE/'r5_run.py'),
        source_db_sha256=source_hash,bootstrap_reps=9999,family_size=24,bh_level=.1,
        coverage=coverage,hypotheses=[],live_comparison='unavailable: no archived timestamp-safe current-live forecasts on historical cohort',
        limitations=['Previously exposed history; chronological OOS, not blind confirmation.',
        'Zero hurdle rescales positive NB tail; unconditional mean changes; not a causal participation model.',
        'Closing proxy only; no independent later close or measured CLV.',
        'Fixed-fit game bootstrap omits training parameter uncertainty.',
        'Prior-game box predictors have uncertified retrieval vintage; strict earlier-UTC-day cutoff.',
        'Offline cached data only, zero Odds API calls/spend.'])
    predictions=[]
    for number,sport,target,_ in CONFIG:
        cohort=panels.get(number,[])
        try:
            # Reuse exact frozen estimator/policy; independently seed all R11 inference below.
            h,rows=r5.evaluate(number,cohort)
        except RuntimeError as error:
            train=[r for r in cohort if r['season'] in (2023,2024)]
            h=dict(unavailable=str(error),train_n=len(train),train_games=len({r['event_id'] for r in train}))
            rows=[]
        h['id']=f'R11-{number-20:02}'
        h.update(sport=sport,target=target,exclusions=exclusions.get(str(number),{}),
                 eligible_test_n=sum(r['season']==2025 for r in cohort),
                 eligible_test_games=len({r['event_id'] for r in cohort if r['season']==2025}))
        values=dict(A=[r['ll_gain_nv'] for r in rows],B=[r['ll_gain_base'] for r in rows],
                    C=[r['profit'] for r in rows if r['selected']],
                    D=[(r['y']-r['base'])**2-(r['y']-r['candidate'])**2 for r in rows])
        h['endpoints']={}
        for e,key in enumerate('ABCD',1):
            seed=20261101+100*(number-20)+e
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
    (HERE/'results_r11.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')

    print('ROI BH discoveries:',result['survivors'],'GO:',result['go'],flush=True)
if __name__=='__main__': main()
