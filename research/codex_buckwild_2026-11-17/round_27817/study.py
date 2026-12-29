"""One-shot historical relief-K calibration comparison; see committed preregistration."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import subprocess
import warnings
import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.exceptions import ConvergenceWarning
from scipy.special import logit
from scipy.stats import nbinom

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT/'research/codex_manager/look_ledger'
LOOK = LEDGER/'MLB_R27817_RELIEF_PLATT_LOOK.jsonl'
SCORED = LEDGER/'MLB_R27817_RELIEF_PLATT_SCORED.jsonl'
FAMILY = 'mlb|relief_pitcher_strikeout_count|negative_binomial_platt_calibration'
SAMPLE = 'MLB-RELIEF-STRIKEOUTS-2024-2025-PRIOR10'
COMMIT = '23cef60ef'
PREVIOUS = ROOT/'research/codex_buckwild_2026-11-17/round_27816/study.py'
spec = importlib.util.spec_from_file_location('previous_study', PREVIOUS)
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)


def custody():
    if SCORED.exists() or (HERE/'results.json').exists():
        raise RuntimeError('Already scored; sample now closed')
    for p in (HERE/'PREREG.md', LOOK, PREVIOUS):
        expected = subprocess.check_output(['git','show',f'{COMMIT}:{p.relative_to(ROOT)}'],cwd=ROOT)
        if p.read_bytes() != expected:
            raise RuntimeError(f'File differs from committed version: {p}')
    plan = json.loads(LOOK.read_text())
    if (plan['status'],plan['family_id'],plan['sample_id'],plan['sample_look_index']) != ('PLANNED',FAMILY,SAMPLE,3):
        raise RuntimeError('Invalid registration')
    for key, expected in ((FAMILY,set()),(SAMPLE,{'MLB_R27812_RELIEF_K_SCORED.jsonl','MLB_R27816_RELIEF_RECENCY_SCORED.jsonl'})):
        matching = set()
        for p in LEDGER.glob('*SCORED.jsonl'):
            if key in p.read_text(): matching.add(p.name)
        if matching != expected: raise RuntimeError(f'Unexpected previous looks: {key}: {matching}')


def probability(mu, threshold):
    return nbinom.sf(threshold-1, 1/.15, (1/.15)/(1/.15+mu))


def predict(train, test, threshold):
    y = train.strikeOuts.ge(threshold).astype(int).to_numpy()
    if len(train) < 500 or len(np.unique(y)) != 2:
        raise ValueError('Insufficient training observations/classes')
    x = logit(np.clip(probability(train.mu.to_numpy(float),threshold),.001,.999)).reshape(-1,1)
    z = logit(np.clip(probability(test.mu.to_numpy(float),threshold),.001,.999)).reshape(-1,1)
    with warnings.catch_warnings():
        warnings.simplefilter('error', ConvergenceWarning)
        fit = LogisticRegression(C=1.,penalty='l2',solver='lbfgs',max_iter=1000).fit(x,y)
    return fit.predict_proba(z)[:,1], {'intercept':float(fit.intercept_[0]),'slope':float(fit.coef_[0,0])}


def calculate(data, draws=5000):
    train, test = data.loc[data.season.eq(2024)], data.loc[data.season.eq(2025)]
    if test.empty: raise ValueError('No test data')
    codes,games = pd.factorize(test.game_pk,sort=True)
    n=len(games)
    if n<2: raise ValueError('Too few games')
    desc=[]; losses=[]; scores=[]
    for k in (1,2):
        y=test.strikeOuts.ge(k).to_numpy(float)
        p=probability(test.mu.to_numpy(float),k)
        q,coeff=predict(train,test,k)
        mask=(q>=.70)&(q<=.90)
        desc.append({'threshold':k,'mean_baseline':float(p.mean()),'mean_candidate':float(q.mean()),'hit_rate':float(y.mean()),'band_n':int(mask.sum()),'band_mean':float(q[mask].mean()) if mask.any() else None,'band_hit':float(y[mask].mean()) if mask.any() else None,'coefficients':coeff})
        for metric in ('brier','log_loss'):
            if metric=='brier': a,b=(p-y)**2,(q-y)**2
            else:
                pp,qq=np.clip(p,.001,.999),np.clip(q,.001,.999)
                a=-(y*np.log(pp)+(1-y)*np.log1p(-pp))
                b=-(y*np.log(qq)+(1-y)*np.log1p(-qq))
            d=b-a
            losses.append(np.bincount(codes,weights=d,minlength=n))
            scores.append({'threshold':k,'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),'difference':float(d.mean())})
    cluster_n=np.bincount(codes,minlength=n)
    rng=np.random.default_rng(27817)
    boots=[]
    for start in range(0,draws,100):
        weights=rng.multinomial(n,np.full(n,1/n),size=min(100,draws-start))
        boots.append((weights @ np.array(losses).T)/(weights @ cluster_n)[:,None])
    boot=np.concatenate(boots)
    pvals=[]
    for i,s in enumerate(scores):
        s['ci95']=np.quantile(boot[:,i],[.025,.975]).tolist()
        pvals.append((1+np.count_nonzero(np.abs(boot[:,i]-s['difference'])>=abs(s['difference'])))/(draws+1))
    last=0.
    for rank,i in enumerate(np.argsort(pvals)):
        last=max(last,min(1.,(len(pvals)-rank)*pvals[i]))
        scores[i]['holm_p']=float(last)
    return {'n_train':len(train),'n_test':len(test),'n_games':n,'n_pitchers':int(test.player_id.nunique()),'description':desc,'scores':scores}


def main():
    custody()
    files=[ROOT/f'research/mlb_specialist/data/{kind}/{year}.parquet' for kind in ('games','box_pit') for year in range(2022,2026)]
    hashes={str(p.relative_to(ROOT)):previous.sha(p) for p in files}
    g=pd.concat([pd.read_parquet(p,columns=previous.GAMES) for p in files[:4]],ignore_index=True)
    x=pd.concat([pd.read_parquet(p,columns=previous.PITCHERS) for p in files[4:]],ignore_index=True)
    data,counts=previous.prepare(g,x)
    result=calculate(data)
    if any(previous.sha(p)!=hashes[str(p.relative_to(ROOT))] for p in files): raise RuntimeError('Source changed')
    result.update(counts=counts,sources_sha256=hashes,prereg_commit=COMMIT,sklearn_version=sklearn.__version__)
    with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2,allow_nan=False); f.write('\n')
    record={'record_type':'scored_look','status':'SCORED','round':27817,'family_id':FAMILY,'family_look_index':1,'sample_id':SAMPLE,'sample_look_index':3,'max_scored_looks':3,'counts_toward_family_cap':True,'prereg_commit':COMMIT,'scored_at':datetime.now(timezone.utc).isoformat(),'n_appearances':result['n_test'],'n_games':result['n_games'],'holm_p':[s['holm_p'] for s in result['scores']],'report_path':str((HERE/'REPORT.md').relative_to(ROOT)),'results_path':str((HERE/'results.json').relative_to(ROOT)),'note':'Third and final sample look; exposed historical relief appearances; no price or promotion.'}
    with SCORED.open('x') as f: f.write(json.dumps(record,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
