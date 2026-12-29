"""Independent receipt/forecast/payout/inference audit of the frozen R10 outputs."""
import gzip,json,math,sys
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
from scipy.special import expit,logit
sys.path.insert(0,str(Path(__file__).resolve().parent))
import r5_run as r5
from edge_lab.stats import bh
HERE=Path(__file__).resolve().parent
RUN=r5.ROOT/'research/loop_runs/edge_r9_2026-10-31/r10'

def main():
    result=json.loads((HERE/'results_r10.json').read_text())
    assert result['protocol_sha256']==r5.digest(HERE/'HYPOTHESES_R10.md')
    assert result['predictions_sha256']==r5.digest(RUN/'predictions.jsonl.gz')
    assert result['quote_receipts_sha256']==r5.digest(RUN/'quote_receipts.jsonl.gz')
    receipts={}
    with gzip.open(RUN/'quote_receipts.jsonl.gz','rt') as f:
        for line in f:
            z=json.loads(line); qs=z['quotes']; assert len(qs)>=2
            assert len({q['book'] for q in qs})==len(qs)
            assert all(r5.valid(q) and (r5.ev.utc(q['commence_time'])-r5.ev.utc(q['snapshot_ts'])).total_seconds()>=300 for q in qs)
            assert len({r5.ev.utc(q['commence_time']) for q in qs})==1
            at=r5.ev.utc(qs[0]['commence_time']).astimezone(ZoneInfo('America/New_York'))
            hour=at.hour+at.minute/60
            expected=[math.log(z['line']+.5),math.sin(2*math.pi*hour/24),math.cos(2*math.pi*hour/24),math.sin(2*math.pi*at.weekday()/7),math.cos(2*math.pi*at.weekday()/7)]
            np.testing.assert_allclose(z['features'],expected,atol=1e-14)
            key=(z['hypothesis'],z['event_id'],z['pid']); assert key not in receipts;receipts[key]=z
    rows=[]
    with gzip.open(RUN/'predictions.jsonl.gz','rt') as f:
        rows=[json.loads(line) for line in f]
    for h in result['hypotheses']:
        cohort=[r for r in rows if r['hypothesis']==h['id']]
        assert h['train_dates'][1]<h['test_dates'][0]
        for r in cohort:
            assert r['season']==2025 and r5.half(r['line']) and r['actual']!=r['line']
            z=receipts[r['hypothesis'],r['event_id'],r['pid']]; qs=z['quotes']
            assert all(q['line']==r['line'] for q in qs)
            np.testing.assert_allclose(r['p0'],np.median([r5.ev.devig(q['over_price'],q['under_price']) for q in qs]))
            for side in ('over','under'):
                d,b,t=r5.observed_median(qs,side)
                assert (r[side+'_decimal'],r[side+'_book'],r[side+'_snapshot'])==(d,b,t)
            for forecast in ('base','candidate'):
                fit=h[forecast+'fit']; width=len(fit['means'])
                x=np.clip((np.array(z['features'][:width])-fit['means'])/fit['scales'],-5,5)
                p=np.clip(expit(logit(r['p0'])+fit['coefficients'][0]+x@fit['coefficients'][1:]),1e-6,1-1e-6)
                np.testing.assert_allclose(r[forecast],p,atol=1e-13)
            oe=r['candidate']*r['over_decimal']-1; ue=(1-r['candidate'])*r['under_decimal']-1
            side='over' if oe>=ue else 'under'; sel=max(oe,ue)>=.03 and abs(r['candidate']-r['p0'])>=.03
            assert sel==r['selected']
            if sel:
                assert r['selected_side']==side
                assert r['profit']==(r[side+'_decimal']-1 if bool(r['y'])==(side=='over') else -1)
        y=np.array([r['y'] for r in cohort]);p=np.array([r['candidate'] for r in cohort]);base=np.array([r['base'] for r in cohort]);p0=np.array([r['p0'] for r in cohort])
        values=dict(A=r5.loss(y,p0)-r5.loss(y,p),B=r5.loss(y,base)-r5.loss(y,p),C=[r['profit'] for r in cohort if r['selected']],D=(y-base)**2-(y-p)**2)
        for j,k in enumerate('ABCD',1):
            seed=20261031+100*int(h['id'].split('-')[1])+j
            events=[r['event_id'] for r in cohort if k!='C' or r['selected']]
            expected=r5.infer(values[k],events,seed);actual=h['endpoints'][k]
            assert all(expected[key]==actual[key] for key in ('n','games','reason','p')),(h['id'],k)
            if expected['effect'] is not None:
                np.testing.assert_allclose(expected['effect'],actual['effect'],atol=1e-14,rtol=1e-12)
                np.testing.assert_allclose(expected['ci'],actual['ci'],atol=1e-14,rtol=1e-12)
    endpoints=[h['endpoints'][k] for h in result['hypotheses'] for k in 'ABCD']
    assert len(endpoints)==24
    assert [e['q'] for e in endpoints]==bh([e['p'] for e in endpoints])
    audit=dict(status='PASS',receipts=len(receipts),oos_forecasts=len(rows),endpoints=24,checks='timestamps, cyclic features, price receipts, frozen forecasts, policy, payouts, all bootstrap endpoints, global BH')
    (RUN/'validation.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(audit))
if __name__=='__main__': main()
