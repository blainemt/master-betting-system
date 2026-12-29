#!/usr/bin/env python3
import hashlib,json,math
from pathlib import Path
D=Path(__file__).resolve().parent
blob=(D.parent/'round_188/cohort.json').read_bytes()
src=json.loads(blob);out=json.loads((D/'cohort.json').read_text());res=json.loads((D/'results.json').read_text())
assert hashlib.sha256(blob).hexdigest()==res['source_sha256']
assert set(src)==set(out)=={'train','test'}
checks=0
for split in ('train','test'):
    assert len(src[split])==len(out[split])==res['splits'][split]['n']
    assert len({r['game_id'] for r in out[split]})==res['splits'][split]['games']
    assert sum(r['y'] for r in out[split])==res['splits'][split]['hits']
    assert sorted({r['date'] for r in out[split]})==res['splits'][split]['dates']
    for s,r in zip(src[split],out[split]):
        for k,v in s.items():assert r[k]==v
        if r['h']:
            ds=r['box_features']; shares=[]
            for side in ('home','away'):
                d=ds[side];assert d['latest_date']<r['date']
                minutes=d['latest_minutes']; people=set(d['meeting_athletes'])
                assert len(minutes)>=5 and len(people)>=5
                share=sum(float(v) for k,v in minutes.items() if k in people)/sum(map(float,minutes.values()))
                assert abs(share-d['share'])<1e-12
                shares.append(share)
            assert abs(r['q']-(shares[0]-shares[1]))<1e-12
            assert abs(r['z']-shares[0]*shares[1])<1e-12
        else:assert r['q']==r['z']==0
        checks+=1
for kind in ('comparator','candidate'):
    b=res['fit'][kind];grad=list(b)
    for r in out['train']:
        x=[1,r['h'],r['q']]+([r['z']] if kind=='candidate' else [])
        lin=math.log(r['mid']/(1-r['mid']))+sum(a*c for a,c in zip(x,b));p=1/(1+math.exp(-lin))
        for i in range(len(b)):grad[i]+=(p-r['y'])*x[i]
    assert math.sqrt(sum(g*g for g in grad))<1e-6
    for r in out['test']:
        x=[1,r['h'],r['q']]+([r['z']] if kind=='candidate' else [])
        lin=math.log(r['mid']/(1-r['mid']))+sum(a*c for a,c in zip(x,b))
        assert abs(1/(1+math.exp(-lin))-r[kind+'_189'])<1e-12
for kind in ('candidate','comparator','mid','ask'):
    rows=out['test']; p=[r[kind+'_189'] if kind in ('candidate','comparator') else r[kind] for r in rows]
    brier=sum((v-r['y'])**2 for v,r in zip(p,rows))/len(rows)
    ll=sum(-r['y']*math.log(max(.001,min(.999,v)))-(1-r['y'])*math.log1p(-max(.001,min(.999,v))) for v,r in zip(p,rows))/len(rows)
    assert abs(brier-res['metrics'][kind]['brier'])<1e-12 and abs(ll-res['metrics'][kind]['logloss'])<1e-12
for other in ('comparator','ask'):
    for metric in ('brier','logloss'):
        assert abs(res['candidate_minus'][other][metric]-(res['metrics']['candidate'][metric]-res['metrics'][other][metric]))<1e-12
v={'source_sha256_match':True,'rows_checked':checks,'source_fields_unchanged':True,'prior_dates_and_minutes_shares_checked':True,'fit_gradients_and_test_predictions_checked':True,'scores_and_differences_checked':True,'limitations':'Did not reconstruct the source price cohort, source archive history, actual opposing stints or historical receipt times.'}
(D/'verification.json').write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(v,indent=2))
