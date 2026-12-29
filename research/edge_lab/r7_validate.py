"""Independent source/forecast/policy/inference audit of frozen R7 artifacts."""
from pathlib import Path
from collections import defaultdict
import sys,json,gzip,math,sqlite3,subprocess
import numpy as np
from scipy.special import expit,logit
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_run as r5
import r7_run as r7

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
    d=json.loads((HERE/'results_r7.json').read_text()); run=r7.RUN
    assert subprocess.check_output(['git','show',r7.COMMIT+':research/edge_lab/HYPOTHESES_R7.md'])==(HERE/'HYPOTHESES_R7.md').read_bytes()
    for key,p in [('protocol_sha256',HERE/'HYPOTHESES_R7.md'),('runner_sha256',HERE/'r7_run.py'),
                  ('adapter_sha256',HERE/'r5_run.py'),('source_db_sha256',r5.ROOT/'data/odds_hist.db'),
                  ('predictions_sha256',run/'predictions.jsonl.gz'),('menu_receipts_sha256',run/'menu_receipts.jsonl.gz')]:
        assert r5.digest(p)==d[key],key
    r5.ev.outcomes=r5.safe_outcomes; regular,_=r5.regular_games(); r5.CONFIG=r7.CONFIG
    db=sqlite3.connect(f'file:{r5.ROOT}/data/odds_hist.db?mode=ro',uri=True);db.row_factory=sqlite3.Row;db.execute('BEGIN')
    source={}; originals={}
    for sport in sorted({c[1] for c in r7.CONFIG}):
        cfg=[c for c in r7.CONFIG if c[1]==sport]
        original,_,_=r5.panel(db,sport,[c[2] for c in cfg],[],regular)
        for number,rows in original.items():
            for row in rows: originals[(f'R7-{number-20:02}',row['event_id'],row['pid'])]=row
        for q in db.execute('SELECT * FROM prop_lines WHERE sport=?',(sport,)):
            q=dict(q)
            if not r5.valid(q) or not math.isfinite(q['line']) or q['line']<0:continue
            if (r5.ev.utc(q['commence_time'])-r5.ev.utc(q['snapshot_ts'])).total_seconds()<300:continue
            key=(sport,q['event_id'],q['market'],q['book'],q['snapshot_ts'])
            name=r5.ev.norm(q['player']);rank=(abs(r5.ev.devig(q['over_price'],q['under_price'])-.5),q['line'])
            m=source.setdefault(key,{})
            if name not in m or rank<m[name][0]: m[name]=(rank,q)
    db.close()
    cohorts=defaultdict(list); receipt_count=book_count=other_count=0
    with gzip.open(run/'menu_receipts.jsonl.gz','rt') as f:
        for line in f:
            rec=json.loads(line); key=(rec['hypothesis'],rec['event_id'],rec['pid']);original=originals[key]
            assert original['line']==rec['line']; qs=[];features=[]
            for m in rec['menus']:
                q=m['target']; own=r5.ev.norm(q['player'])
                assert q['line']==rec['line'] and q['event_id']==rec['event_id']
                sk=(q['sport'],q['event_id'],q['market'],q['book'],q['snapshot_ts'])
                assert source[sk][own][1]==q, 'Target price receipt differs from original source quote'
                # Compare the COMPLETE leave-one-name-out source menu, including ungraded names.
                expected=[v[1] for name,v in sorted(source[sk].items()) if name!=own]
                assert m['others']==expected and len(expected)>=4
                weights=[q0['line']+.5 for q0 in expected]; total=sum(weights)
                ff=[math.log(total),sum((w/total)**2 for w in weights),math.log(len(weights))]
                near(ff,m['features']); features.append(ff); qs.append(q)
                book_count+=1; other_count+=len(expected)
            assert len(qs)>=2 and len({q['book'] for q in qs})==len(qs)
            ff=[math.log(rec['line']+.5)]+np.median(features,axis=0).tolist(); near(ff,rec['features'])
            z=dict(original,features=ff,books=len(qs),p0=float(np.median([r5.ev.devig(q['over_price'],q['under_price']) for q in qs])))
            for side in ('over','under'):
                prices=sorted((r5.ev.decimal(q[side+'_price']),q['book'],q['snapshot_ts']) for q in qs)
                price,book,ts=prices[(len(prices)-1)//2]
                z[side+'_decimal']=price;z[side+'_book']=book;z[side+'_snapshot']=ts
            cohorts[rec['hypothesis']].append(z);receipt_count+=1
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
            for label,width in [('base',1),('candidate',4)]:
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
            seed=20261030+100*int(h['id'][-2:])+e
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
        receipt_contracts=receipt_count,target_book_receipts=book_count,other_quote_receipts=other_count,
        oos_predictions=prediction_count,whole_game_inference=True,one_global_bh=True,earlier_season_only_fit=True,
        complete_outcome_independent_source_menus=True,price_and_policy_reproduction=True)
    (run/'validation.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(audit))
if __name__=='__main__':main()
