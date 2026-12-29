"""Audit saved R12 receipts without fitting or changing the registered experiment."""
from collections import Counter,defaultdict
import gzip,json,math,sys
from pathlib import Path
import numpy as np
from scipy.special import expit,logit
from scipy.stats import norm
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r12_run as run
r5=run.r5
RUN=run.RUN


def bootstrap(values,events,seed):
    values=np.asarray(values,float);games=sorted(set(events))
    if not len(values):return dict(n=0,games=0,effect=None,ci=[None,None],p=1.,reason='empty')
    grouped={g:values[np.array(events)==g] for g in games}
    sums=np.array([grouped[g].sum() for g in games]);counts=np.array([len(grouped[g]) for g in games])
    rng=np.random.Generator(np.random.PCG64(seed));draws=[]
    for start in range(0,9999,128):
        indices=rng.integers(0,len(games),size=(min(128,9999-start),len(games)))
        draws.extend((sums[indices].sum(1)/counts[indices].sum(1)).tolist())
    observed=float(np.mean(values));reason='underpowered' if len(games)<30 else 'constant' if np.ptp(values)<=1e-15 else 'measured'
    p=(1+int(np.sum(np.asarray(draws)-observed>=observed)))/10000 if reason=='measured' else 1.
    return dict(n=len(values),games=len(games),effect=observed,ci=np.quantile(draws,[.025,.975]).tolist(),p=p,reason=reason)


def forecast(fit,features,p0):
    z=np.clip((np.array(features)-fit['means'])/fit['scales'],-5,5)
    return float(np.clip(expit(logit(p0)+fit['coefficients'][0]+z@np.array(fit['coefficients'][1:])),1e-6,1-1e-6))


def main():
    result=json.loads((HERE/'results_r12.json').read_text())
    for file in result['source_files']:assert r5.digest(run.ROOT/file['path'])==file['sha256'],file
    receipts={};convolution_checks=0
    with gzip.open(RUN/'quote_history_receipts.jsonl.gz','rt') as f:
        for line in f:
            r=json.loads(line);key=(r['hypothesis'],r['event_id'],r['pid']);assert key not in receipts;receipts[key]=r
    # Source history is rebuilt from local PBP/weekly totals, including unquoted games.
    weekly,hist,_,exc,_=run.load_history();assert exc==result['history_exclusions']
    by_date=defaultdict(list)
    for (gid,pid),w in weekly.items():by_date[w['date'],pid].append(w)
    for (hyp,event,pid),rec in receipts.items():
        qs=rec['quotes'];kind=run.CONFIG[int(hyp[-2:])-1][2]
        date=r5.ev.local_date(qs[0]['commence_time'])
        targets=by_date[date,pid];assert len(targets)==1
        position=targets[0]['position']
        cutoff=min([date]+[r5.ev.local_date(q['snapshot_ts']) for q in qs])
        expected=[x for x in hist[pid,kind] if x['date']<cutoff and x['position']==position][-25:]
        assert rec['history']==expected and len(expected)>=10
        assert all(r5.ev.utc(q['snapshot_ts'])<=r5.ev.utc(q['commence_time'])-run.r5.ev.timedelta(minutes=5) for q in qs)
    rows=defaultdict(list)
    with gzip.open(RUN/'predictions.jsonl.gz','rt') as f:
        for line in f:rows[json.loads(line)['hypothesis']].append(json.loads(line))
    for h in result['hypotheses']:
        number=int(h['id'][-2:]);market,positions,kind=run.CONFIG[number-1]
        for r in rows[h['id']]:
            rec=receipts[h['id'],r['event_id'],r['pid']];qs=rec['quotes'];past=rec['history']
            assert r['season']==2025 and r['gid'].startswith('2025_')
            assert r5.half(r['line']) and len({q['book'] for q in qs})>=2
            assert all(r5.valid(q) and q['line']==r['line'] and q['event_id']==r['event_id'] and (r5.ev.utc(q['commence_time'])-r5.ev.utc(q['snapshot_ts'])).total_seconds()>=300 for q in qs)
            cutoff=min([r['date']]+[r5.ev.local_date(q['snapshot_ts']) for q in qs])
            expected=[x for x in hist[r['pid'],kind] if x['date']<cutoff and x['position']==r['position']][-25:]
            assert past==expected and len(past)>=10
            marks=np.array([v for x in past for v in x['marks']]);assert len(marks)>=30
            m=max(1,int(math.floor(np.mean([len(x['marks']) for x in past])+.5)));assert m==r['opportunities']
            mu=float(m*marks.mean());variance=float(m*marks.var());assert np.isclose(mu,r['mu']) and np.isclose(variance,r['variance'])
            # Independent direct polynomial convolution, no FFT or runner tail routine.
            pmf=np.bincount(marks-marks.min())/len(marks);out=np.array([1.])
            for _ in range(m):out=np.convolve(out,pmf)
            support=np.arange(len(out))+m*marks.min()
            cp=float(np.clip(out[support>r['line']].sum(),1e-6,1-1e-6))
            gp=float(np.clip(norm.sf((math.floor(r['line'])+.5-mu)/math.sqrt(variance)) if variance else float(mu>r['line']),1e-6,1-1e-6))
            assert np.isclose(cp,r['raw_candidate'],atol=1e-10) and np.isclose(gp,r['raw_base'],atol=1e-12)
            convolution_checks+=1
            p0=float(np.median([r5.ev.devig(q['over_price'],q['under_price']) for q in qs]));assert p0==r['p0']
            candidate_features=[math.log(r['line']+.5),float(logit(cp)-logit(p0))]
            normal_features=[math.log(r['line']+.5),float(logit(gp)-logit(p0))]
            assert np.allclose(candidate_features,r['features']) and np.allclose(normal_features,r['normal_features'])
            assert np.isclose(forecast(h['candidatefit'],candidate_features,p0),r['candidate'],atol=1e-10)
            assert np.isclose(forecast(h['basefit'],normal_features,p0),r['base'],atol=1e-10)
            for side in ('over','under'):
                ordered=sorted(qs,key=lambda q:(r5.ev.decimal(q[side+'_price']),q['book']));q=ordered[(len(ordered)-1)//2]
                assert r[side+'_decimal']==r5.ev.decimal(q[side+'_price']) and r[side+'_book']==q['book'] and r[side+'_snapshot']==q['snapshot_ts']
            oe=r['candidate']*r['over_decimal']-1;ue=(1-r['candidate'])*r['under_decimal']-1
            side='over' if oe>=ue else 'under';selected=max(oe,ue)>=.03 and abs(r['candidate']-p0)>=.03
            assert selected==r['selected']
            if selected:
                assert r['selected_side']==side
                assert r['profit']==(r[side+'_decimal']-1 if bool(r['y'])==(side=='over') else -1)
            official=weekly[r['gid'],r['pid']]
            stat={'receiving':'receiving_yards','rushing':'rushing_yards','catch':'receptions'}[kind]
            assert float(official[stat] or 0)==r['actual'] and int(r['actual']>r['line'])==r['y']
        cohort=rows[h['id']];y=np.array([r['y'] for r in cohort]);b=np.array([r['base'] for r in cohort]);c=np.array([r['candidate'] for r in cohort]);p=np.array([r['p0'] for r in cohort])
        vals=dict(A=r5.loss(y,p)-r5.loss(y,c),B=r5.loss(y,b)-r5.loss(y,c),C=[r['profit'] for r in cohort if r['selected']],D=(y-b)**2-(y-c)**2)
        for endpoint in 'ABCD':
            e=h['endpoints'][endpoint];events=[r['event_id'] for r in cohort if endpoint!='C' or r['selected']]
            rebuilt=bootstrap(vals[endpoint],events,e['seed'])
            for key in ('n','games','reason'):assert rebuilt[key]==e[key]
            if e['effect'] is not None:
                assert np.isclose(rebuilt['effect'],e['effect'],atol=1e-14) and np.allclose(rebuilt['ci'],e['ci'],atol=1e-12)
            assert rebuilt['p']==e['p']
    endpoints=[h['endpoints'][k] for h in result['hypotheses'] for k in 'ABCD']
    # Benjamini-Hochberg independently reconstructed.
    order=np.argsort([e['p'] for e in endpoints]);q=np.ones(24);running=1.
    for rank in range(24,0,-1):
        index=order[rank-1];running=min(running,endpoints[index]['p']*24/rank);q[index]=running
    assert np.allclose(q,[e['q'] for e in endpoints])
    audit=dict(status='PASS',receipt_rows=len(receipts),oos_predictions=sum(map(len,rows.values())),direct_convolutions=convolution_checks,endpoints=24,source_history_rebuilt=True,source_files=len(result['source_files']))
    (RUN/'validation.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(audit))

if __name__=='__main__':main()
