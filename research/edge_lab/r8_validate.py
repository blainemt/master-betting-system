"""Independent source/forecast/policy/inference audit of frozen R8 artifacts."""
from pathlib import Path
from collections import defaultdict
import sys,json,gzip,math,sqlite3,subprocess
import numpy as np
from scipy.special import expit,logit
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_run as r5
import r8_run as r8

def near(a,b):
    assert np.allclose(a,b,atol=1e-12,rtol=1e-10),(a,b)

def bootstrap(values,events,seed):
    if not values:return dict(n=0,games=0,effect=None,ci=[None,None],p=1.,reason='empty')
    games=sorted(set(events)); groups=[[v for v,g in zip(values,events) if g==game] for game in games]
    sums=np.array([sum(g) for g in groups]); counts=np.array([len(g) for g in groups])
    obs=float(np.mean(values)); rng=np.random.Generator(np.random.PCG64(seed)); draws=[]
    for _ in range(9999):
        ix=rng.integers(0,len(games),len(games))
        draws.append(float(sums[ix].sum()/counts[ix].sum()))
    reason='underpowered' if len(games)<30 else 'constant' if np.ptp(values)<=1e-15 else 'measured'
    return dict(n=len(values),games=len(games),effect=obs,ci=np.quantile(draws,[.025,.975]).tolist(),
                p=(1+sum(d-obs>=obs for d in draws))/10000 if reason=='measured' else 1.,reason=reason)

def main():
    d=json.loads((HERE/'results_r8.json').read_text()); run=r8.RUN
    assert subprocess.check_output(['git','show',r8.COMMIT+':research/edge_lab/HYPOTHESES_R8.md'])==(HERE/'HYPOTHESES_R8.md').read_bytes()
    for key,p in [('protocol_sha256',HERE/'HYPOTHESES_R8.md'),('runner_sha256',HERE/'r8_run.py'),
                  ('adapter_sha256',HERE/'r5_run.py'),('source_db_sha256',r5.ROOT/'data/odds_hist.db'),
                  ('predictions_sha256',run/'predictions.jsonl.gz'),('quote_receipts_sha256',run/'quote_receipts.jsonl.gz')]:
        assert r5.digest(p)==d[key],key
    r5.ev.outcomes=r5.safe_outcomes; regular,_=r5.regular_games(); r5.CONFIG=r8.CONFIG
    db=sqlite3.connect(f'file:{r5.ROOT}/data/odds_hist.db?mode=ro',uri=True);db.row_factory=sqlite3.Row;db.execute('BEGIN')
    originals={}; source={}
    for sport in sorted({c[1] for c in r8.CONFIG}):
        cfg=[c for c in r8.CONFIG if c[1]==sport]
        original,_,_=r5.panel(db,sport,[c[2] for c in cfg],[],regular)
        for number,rows in original.items():
            for row in rows: originals[(f'R8-{number-30:02}',row['event_id'],row['pid'])]=row
        _,modal,_=r5.ev.contracts(db,r5.ROOT/'data',sport,[c[2] for c in cfg],include_quotes=True)
        for row in modal:
            source[sport,row['market'],row['event_id'],row['pid']]=[q for q in row['quotes'] if r5.valid(q)]
    db.close()
    cohorts=defaultdict(list); receipt_count=book_count=0
    with gzip.open(run/'quote_receipts.jsonl.gz','rt') as f:
        for line in f:
            rec=json.loads(line); z=rec['row']; key=(rec['hypothesis'],z['event_id'],z['pid']); original=originals[key]
            assert z['line']==original['line'] and r5.half(z['line'])
            qs=source[z['sport'],next(h['target'] for h in d['hypotheses'] if h['id']==rec['hypothesis']),z['event_id'],z['pid']]
            assert qs==rec['quotes'] and len(qs)>=2
            v=[];p=[];heaps=[]; details=[]
            for quote in qs:
                assert (r5.ev.utc(quote['commence_time'])-r5.ev.utc(quote['snapshot_ts'])).total_seconds()>=300
                over=1/r5.ev.decimal(quote['over_price']); under=1/r5.ev.decimal(quote['under_price'])
                v.append(over+under-1);p.append(over/(over+under))
                ho=int(abs(abs(quote['over_price'])/10-round(abs(quote['over_price'])/10))<1e-9)
                hu=int(abs(abs(quote['under_price'])/10-round(abs(quote['under_price'])/10))<1e-9)
                heaps.append(ho-hu)
                details.append(dict(book=quote['book'],v=v[-1],p=p[-1],w=1/max(.01,v[-1]),hover=ho,hunder=hu))
            for expected,reported in zip(details,rec['book_features']):
                assert expected['book']==reported['book']
                for k in ('v','p','w','hover','hunder'):near(expected[k],reported[k])
            w=1/np.maximum(.01,v)
            ff=[math.log(z['line']+.5),float(np.average(p,weights=w)-np.mean(p)),float(np.mean(heaps))]
            near(ff,z['features'])
            for k,val in original.items():
                if k!='features':assert z[k]==val,(k,z[k],val)
            cohorts[rec['hypothesis']].append(dict(original,features=ff))
            receipt_count+=1;book_count+=len(qs)
    assert receipt_count==len(originals), 'Missing/duplicate eligible cohort receipts'
    preds=defaultdict(list)
    with gzip.open(run/'predictions.jsonl.gz','rt') as f:
        for line in f:
            r=json.loads(line);preds[r['hypothesis']].append(r)
    endpoint_ps=[]; endpoint_q=[]; prediction_count=0
    for h in d['hypotheses']:
        cohort=cohorts[h['id']]; train=[r for r in cohort if r['season'] in (2023,2024)]; test=[r for r in cohort if r['season']==2025]
        assert len(train)==h['train_n'] and len(test)==h['eligible_test_n']
        assert len({r['event_id'] for r in train})==h['train_games']
        assert max(r['date'] for r in train)<min(r['date'] for r in test)
        rows=preds[h['id']]
        if 'unavailable' in h: assert not rows
        else:
            assert len(rows)==len(test)
            by={(r['event_id'],r['pid']):r for r in test}
            for label,width in [('base',1),('candidate',3)]:
                fit=h[label+'fit']; means=np.array(fit['means']); scales=np.array(fit['scales']);beta=np.array(fit['coefficients'])
                raw=np.array([r['features'][:width] for r in train]);near(raw.mean(axis=0),means);near(np.maximum(raw.std(axis=0),1e-6),scales)
                x=np.column_stack([np.ones(len(train)),np.clip((raw-means)/scales,-5,5)])
                eta=logit([r['p0'] for r in train])+x@beta; y=np.array([r['y'] for r in train])
                near(float(np.sum(np.logaddexp(0,eta)-y*eta)+10*np.sum(beta**2)),fit['objective'])
                assert np.max(np.abs(x.T@(expit(eta)-y)+20*beta))<.02
                for r in rows:
                    expected=by[(r['event_id'],r['pid'])];near(r['features'],expected['features']);near(r['p0'],expected['p0'])
                    assert r['actual']==expected['actual'] and r['y']==expected['y']
                    x0=np.r_[1.,np.clip((np.array(r['features'][:width])-means)/scales,-5,5)]
                    near(r[label],float(np.clip(expit(logit(r['p0'])+x0@beta),1e-6,1-1e-6)))
            for r in rows:
                ex=by[(r['event_id'],r['pid'])]
                for side in ('over','under'):
                    for suffix in ('decimal','book','snapshot'):assert r[side+'_'+suffix]==ex[side+'_'+suffix]
                oe=r['candidate']*r['over_decimal']-1;ue=(1-r['candidate'])*r['under_decimal']-1
                side='over' if oe>=ue else 'under';selected=max(oe,ue)>=.03 and abs(r['candidate']-r['p0'])>=.03
                assert r['selected']==selected and r['selected_side']==(side if selected else '')
                profit=r[side+'_decimal']-1 if bool(r['y'])==(side=='over') else -1.
                assert r['profit']==(profit if selected else None)
                near(r['ll_gain_nv'],r5.loss(r['y'],r['p0'])-r5.loss(r['y'],r['candidate']))
                near(r['ll_gain_base'],r5.loss(r['y'],r['base'])-r5.loss(r['y'],r['candidate']))
        for e,k in enumerate('ABCD',1):
            selected=[r for r in rows if k!='C' or r['selected']]
            vals=[r['ll_gain_nv'] if k=='A' else r['ll_gain_base'] if k=='B' else r['profit'] if k=='C' else (r['y']-r['base'])**2-(r['y']-r['candidate'])**2 for r in selected]
            seed=20261030+100*(30+int(h['id'][-2:]))+e
            actual=bootstrap(vals,[r['event_id'] for r in selected],seed);reported=h['endpoints'][k]
            for key in ('n','games','reason','effect','p','ci'):
                if key in ('effect','ci') and actual['effect'] is not None:near(actual[key],reported[key])
                else:assert actual[key]==reported[key],(h['id'],k,key)
            assert reported['seed']==seed
            endpoint_ps.append(actual['p']);endpoint_q.append(reported['q'])
        prediction_count+=len(rows)
    order=np.argsort(endpoint_ps);q=np.minimum.accumulate((np.array(endpoint_ps)[order]*24/np.arange(1,25))[::-1])[::-1]
    restored=np.empty(24);restored[order]=np.minimum(1,q);near(restored,endpoint_q)
    # Whole-game dependence and no-inference safeguards, independent of observed results.
    assert bootstrap([1.,-1.,1.,-1.],['a','a','b','b'],7)['ci']==[0.,0.]
    assert bootstrap([1.,-1.],['a','b'],7)['p']==1.
    assert bootstrap([],[],7)['p']==1.
    for group in ('raw_outcome_files','regular_metadata_files'):
        for f in d[group]:assert r5.digest(r5.ROOT/f['path'])==f['sha256']
    audit=dict(status='PASS',hypotheses=6,endpoints=24,bootstrap_draws_per_endpoint=9999,
        receipt_contracts=receipt_count,target_book_receipts=book_count,
        oos_predictions=prediction_count,whole_game_inference=True,one_global_bh=True,earlier_season_only_fit=True,
        complete_original_target_quotes=True,price_and_policy_reproduction=True)
    (run/'validation.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(audit))
if __name__=='__main__':main()
