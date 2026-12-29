"""Offline A2. Never builds forecasts, accesses network, or writes production data."""
import hashlib
import json
import sqlite3
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, logit
from engine import tail_runtime as runtime
from models.v2 import runtime as raw_runtime
from models.harness import norm_name
from .audit import ROOT, DEST, metrics, chronological, beta_fit

SEED = 20261021
REPS = 2000
FIXED = {'points': [9.5,14.5,19.5,24.5,29.5], 'rebounds': [3.5,5.5,7.5,9.5],
         'assists': [2.5,4.5,6.5,8.5], 'threes': [.5,1.5,2.5,3.5]}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ll(y, p):
    p = np.clip(np.asarray(p), 1e-9, 1-1e-9)
    return -np.asarray(y)*np.log(p)-(1-np.asarray(y))*np.log1p(-p)


def bootstrap(dates, y, before, after):
    grouped = pd.DataFrame(dict(date=np.asarray(dates), gain=ll(y,before)-ll(y,after))).groupby('date').gain.agg(['sum','size']).to_numpy()
    rng = np.random.default_rng(SEED)
    values = []
    for _ in range(REPS):
        z = grouped[rng.integers(len(grouped), size=len(grouped))].sum(axis=0)
        values.append(z[0]/z[1])
    return dict(reps=REPS, seed=SEED, date_clusters=len(grouped), improvement_ci95=np.quantile(values,[.025,.975]).tolist())


def reliability_gate(before, after):
    old = {b['bucket']:b for b in before['reliability']}
    new = {b['bucket']:b for b in after['reliability']}
    checks=[]
    for k in sorted(set(old)|set(new)):
        a,b = old.get(k),new.get(k)
        if max((a or {}).get('n',0),(b or {}).get('n',0)) < 30:
            continue
        if a is None or b is None:
            checks.append(dict(bucket=k,passed=False,reason='eligible bucket lacks paired reference'))
            continue
        n,q=b['n'],b['actual'];z=1.959963984540054
        half=z*np.sqrt(q*(1-q)/n+z*z/(4*n*n))/(1+z*z/n)
        change=abs(b['gap'])-abs(a['gap'])
        checks.append(dict(bucket=k,passed=bool(change<=half),gap_increase=change,wilson_half_width=float(half)))
    return checks


def blend_fit(p,m,y,w):
    offset=(1-w)*logit(np.clip(p,1e-6,1-1e-6))+w*logit(np.clip(m,1e-6,1-1e-6))
    y=np.asarray(y)
    fit=minimize_scalar(lambda c:np.mean(np.logaddexp(0,offset+c)-y*(offset+c)),bounds=(-20,20),method='bounded')
    if not fit.success: raise ValueError('blend fit failed')
    c=float(fit.x)
    return lambda p,m:expit((1-w)*logit(np.clip(p,1e-6,1-1e-6))+w*logit(np.clip(m,1e-6,1-1e-6))+c), [1-w,w,c]


def refit_map(tr, va, te):
    def x(d): return np.column_stack([logit(np.clip(d.raw,1e-6,1-1e-6)),logit(np.clip(d.market_p,1e-6,1-1e-6)),np.ones(len(d))])
    a=x(tr);y=tr.y.to_numpy()
    fit=minimize(lambda c:np.mean(np.logaddexp(0,a@c)-y*(a@c)),[1.,0.,0.],jac=lambda c:a.T@(expit(a@c)-y)/len(y),method='BFGS')
    if not fit.success and np.linalg.norm(fit.jac)>1e-4: raise ValueError('refit failed')
    beta=beta_fit(tr.raw,tr.y)
    return dict(market_blend=dict(coef=fit.x.tolist(),validation=metrics(va.y,expit(x(va)@fit.x)),test=metrics(te.y,expit(x(te)@fit.x))),
                book_strike_beta=dict(validation=metrics(va.y,beta(va.raw)),test=metrics(te.y,beta(te.raw))))


def experiment(d, nba=False):
    split=chronological(d)
    if split is None: return dict(status='insufficient dates')
    tr,va,te=split
    result=dict(split={k:dict(n=len(x),dates=[str(x.date.min()),str(x.date.max())],unique_dates=x.date.nunique()) for k,x in zip(['train','validation','test'],split)})
    if any(len(x)<n for x,n in zip(split,[200,100,100])) or tr.y.nunique()<2:
        return dict(result,status='minimum N/class guard failed')
    pred={'served':(va.p.to_numpy(),te.p.to_numpy())};params={}
    beta=beta_fit(tr.p,tr.y);pred['beta']=(beta(va.p),beta(te.p))
    for w in [.25,.5,.75]:
        f,c=blend_fit(tr.p.to_numpy(),tr.market_p.to_numpy(),tr.y.to_numpy(),w)
        name=f'market_blend_{w}';pred[name]=(f(va.p.to_numpy(),va.market_p.to_numpy()),f(te.p.to_numpy(),te.market_p.to_numpy()));params[name]=c
    scored={k:dict(validation=metrics(va.y,v),test=metrics(te.y,t)) for k,(v,t) in pred.items()}
    chosen=min(scored,key=lambda k:(scored[k]['validation']['log_loss'],scored[k]['validation']['brier'],k))
    base=scored['served']['test'];after=scored[chosen]['test']
    checks=reliability_gate(base,after);boot=bootstrap(te.date,te.y,te.p,pred[chosen][1])
    gates=dict(brier=after['brier']<base['brier'],log_loss=after['log_loss']<base['log_loss'],ece=after['ece']<=base['ece'],reliability=all(x['passed'] for x in checks),bootstrap=boot['improvement_ci95'][0]>0)
    result.update(status='evaluated',baseline=base,chosen=chosen,selected=after,candidates=scored,parameters=params,
                  reliability_checks=checks,bootstrap=boot,gates={k:bool(v) for k,v in gates.items()},metric_pass=bool(all(gates.values())),shipped=False)
    if nba: result['refit_current_map']=refit_map(tr,va,te)
    return result


def adjust_rows(d,sport,raw_col):
    results=[runtime.adjust(sport,r.market,'over',float(getattr(r,raw_col)),float(r.market_p)) for r in d.itertuples()]
    return np.array([r['p_if_plays'] for r in results]),dict(Counter(r['method'] for r in results))


def daily_replay(d,sport):
    rows=[]
    for r in d.itertuples():
        for day in [r.date,(pd.Timestamp(r.date)-pd.Timedelta(days=1)).strftime('%Y-%m-%d')]:
            body=raw_runtime._load(sport,day)
            if not body: continue
            p=raw_runtime.probabilities(sport,day,r.player,r.market,float(r.line))
            if not p: continue
            if p.get('saturated') or p.get('rejected'): break
            player=body.get('players',{}).get(norm_name(r.player),{})
            market=player.get('markets',{}).get(r.market,{})
            if player.get('cold_start') or str(player.get('injury_status') or '').lower()=='out' or (market.get('pmf') and market['pmf'][0]>=.999): break
            # Cached payload must actually predate the game date, not a retrospective rebuild.
            if str(body.get('generated',''))[:10]>=r.date: break
            rows.append((r.Index,p['over']));break
    return rows


def oof_replay(d,sport,stat,selection):
    """Exact retained strikes only. No final parameters or inferred distribution."""
    mk=d.market.iloc[0];chosen=selection['chosen'];art=ROOT/f'models/v2/{sport}/artifacts/p0'
    if chosen.endswith('_empirical'):
        return d.iloc[:0].copy(),dict(reason='Current empirical distribution has no saved per-fold probability arrays; older NB arrays rejected.',sources=[])
    cv=art/f'{mk}_cv.npz';hold=art/f'{mk}_{chosen}_holdout.npz'
    if not cv.exists() or not hold.exists():
        return d.iloc[:0].copy(),dict(reason='Chosen-family retained arrays missing',sources=[])
    features=pd.read_pickle(art/'features.pkl.gz')
    if sport=='nfl':
        f=features[features.market.eq(mk)].copy();f['id']=f.game_id.astype(str)+':'+f.player_id.astype(str)
        linecols=['line','fixed_line'];f['prior_ok']=f.features_asof.notna() & (f.features_asof<f.date)
    else:
        f=features.copy();f['id']=f.gid.astype(str)+':'+f.pid.astype(str)
        f['line']=np.floor(f[stat+'_prior10' if sport=='nba' else stat+'_10'])+.5
        fixed=FIXED[stat] if sport=='nba' else ([1.5,2.5,3.5] if stat=='sog' else [.5,1.5])
        linecols=['line']
        for j,line in enumerate(fixed):
            col=f'fixed_{j}';f[col]=line;linecols.append(col)
        f['prior_ok']=f['asof'].notna() & (f['asof']<f.date)
    f=f[['id','date','prior_ok']+linecols].drop_duplicates(['id','date']).set_index(['id','date'])
    rows=[]
    for path in [cv,hold]:
        with np.load(path,allow_pickle=True) as z:
            for j,col in enumerate(linecols):
                a=pd.DataFrame(dict(id=z['id'].astype(str),date=z['date'].astype(str),raw=z['p'][:,j],target=z['target']))
                a=a.join(f[[col,'prior_ok']],on=['id','date'],validate='many_to_one').rename(columns={col:'line'})
                rows.append(a)
    a=pd.concat(rows,ignore_index=True).dropna(subset=['line','raw']);a=a[a.prior_ok.eq(True)]
    a=a.drop_duplicates(['id','date','line'])
    x=d.copy();x['id']=x.gid.astype(str)+':'+x.pid.astype(str)
    x=x.merge(a[['id','date','line','raw','target']],on=['id','date','line'],validate='one_to_one')
    x=x[np.isclose(x.actual,x.target,atol=0,rtol=0)].copy()
    return x,dict(reason='Retained chosen-family OOF exact-strike replay; historical daily signal/vacated adjustments and export quantization not retained. Not exact served-input proof.',sources=[dict(path=str(p.relative_to(ROOT)),sha256=digest(p)) for p in [cv,hold]],family=chosen)


def run():
    prereg=DEST/'PREREG_A2.md'
    if not prereg.exists(): raise RuntimeError('A2 prereg required')
    prior=json.loads((DEST/'results.json').read_text())
    result=dict(prereg_sha256=digest(prereg),prior_results_sha256=digest(DEST/'results.json'),promotion='none',panels={},missing={},artifact_sha256=digest(ROOT/'data/engine/tail_calibrator.json'),
                raw_path='top_lists.model_prob -> models.v2.runtime.probabilities; NOT projection_v4 C1',
                limitations=['OOF family replay lacks frozen historical daily signal/vacated corrections and export discretization; not exact served-input equivalence.',
                             'Current tail artifact was fitted using examined evaluation seasons, so incumbent scores are contaminated, not independent OOS validation.',
                             'Matched market no-vig median uses cached quote aggregation; historical list consensus construction is not frozen.',
                             'Counterfactual adjust(C1) results cannot authorize production changes. Played-only caches exclude DNP/scratch risk.'])
    result['code_sha256']={p:digest(ROOT/p) for p in ['engine/tail_runtime.py','models/v2/runtime.py','top_lists.py','alt50.py','game_model.py']}
    with sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True) as db:
        result['cached_quote_market_counts']=[dict(sport=s,market=m,n=n) for s,m,n in db.execute('SELECT sport,market,count(*) FROM prop_lines GROUP BY sport,market')]
    for key,old in prior['panels'].items():
        sport,stat=key.split('|');path=ROOT/old['source']
        if digest(path)!=old['sha256']: raise RuntimeError('prior panel changed: '+key)
        d=pd.read_pickle(path);d=d[d.block.eq('primary')].drop_duplicates(['event_id','market','pid','line']).copy()
        good=~d.actual.eq(d.line)&d.y.isin([0,1])&np.isfinite(d.C1)&d.C1.between(0,1)&d['asof'].notna()&(d['asof']<d.date)&d.team_asof.notna()&(d.team_asof<d.date)&np.isfinite(d.market_p)
        d=d[good].reset_index(drop=True)
        selection=json.loads((ROOT/f'models/v2/{sport}/results.json').read_text())['markets'][d.market.iloc[0]]
        d['raw']=d.C1;d['p'],methods=adjust_rows(d,sport,'C1')
        p=dict(source=old['source'],sha256=digest(path),eligible_n=len(d),current_family=selection['chosen'],
               c1_counterfactual=dict(methods=methods,equal_n=int(np.sum(np.abs(d.p-d.C1)<=1e-6)),equal_fraction=float(np.mean(np.abs(d.p-d.C1)<=1e-6)),experiment=experiment(d,nba=sport=='nba')))
        daily=daily_replay(d,sport);p['exact_daily_matched_n']=len(daily)
        if daily:
            x=d.loc[[i for i,_ in daily]].copy();x['raw']=[v for _,v in daily];meta=dict(reason='Frozen earlier-published daily runtime payload',sources=[])
        else:
            x,meta=oof_replay(d.drop(columns=['raw']),sport,stat,selection)
        p['replay_provenance']=meta;p['reconstructed_n']=len(x)
        if len(x):
            x['p'],meth=adjust_rows(x,sport,'raw');p['replay_methods']=meth
            p['served_vs_c1']=dict(n=len(x),equal_n=int(np.sum(np.abs(x.p-x.C1)<=1e-6)),equal_fraction=float(np.mean(np.abs(x.p-x.C1)<=1e-6)),raw_equal_fraction=float(np.mean(np.abs(x.raw-x.C1)<=1e-6)),mean_absolute_difference=float(np.mean(np.abs(x.p-x.C1))))
            p['experiment']=experiment(x,nba=sport=='nba')
        else: p['served_vs_c1']=None;p['experiment']=dict(status='missing exact current-family raw historical inputs')
        p['shipping_blockers']=['Exact historical daily inputs/consensus are not established.','Incumbent tail artifact uses evaluation-season outcomes.']
        result['panels'][key]=p
        print(key,'replay',len(x),'selected',p['experiment'].get('chosen'),'gates',p['experiment'].get('gates'),flush=True)
    contracts=pd.read_pickle(ROOT/'data/projection_cache/nfl_contracts.pkl')
    for key in ['nfl|passing_yards','nfl|targets6','nba|alt_spreads']:
        result['missing'][key]=dict(status='No comparable cached exact-contract scored panel',contract_n=int(contracts.market.eq('player_pass_yds' if 'passing' in key else 'targets6').sum()) if key.startswith('nfl') else None)
    result['missing']['nba|alt_spreads']['status']='No comparable scored panel; NBA game fallback is retired by models.v2.runtime.RETIRED_GAME_LEAGUES and game_model.win_prob. Historical retired artifacts cannot stand in for current served Model %. Playerless game rows bypass tail adjustment.'
    result['artifact_unchanged']=result['artifact_sha256']==digest(ROOT/'data/engine/tail_calibrator.json')
    (DEST/'results_a2.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    report(result)
    return result


def report(r):
    lines=['## A2: served-path calibration','','No production change shipped. Model % remains unchanged. The live raw adapter reads daily P0 distributions, whereas C1 is a different projection_v4 research model. Missing NFL/NHL-points tail maps therefore do not establish C1 equivalence. Exact historical daily replay is unavailable on this cohort. Exact-strike retained current-family OOF replay is shown separately; it lacks historical signal/vacated corrections and quantile export details. Older-family arrays are rejected for empirical NBA points/rebounds.','','Current incumbent maps were fit using the evaluation season. Their test scores below are retrospective incumbent comparisons, not proof the existing map holds up out-of-sample. No promotion can use these cohorts without resolving daily-input provenance and incumbent contamination.','','| Market | Eligible C1 N | Exact daily N | OOF replay N | Served-family replay = C1 fraction | Counterfactual adjust(C1) = C1 fraction |','|---|---:|---:|---:|---:|---:|']
    for key,p in r['panels'].items():
        key=key.replace('|',' / ')
        eq=p['served_vs_c1'];lines.append(f"| {key} | {p['eligible_n']} | {p['exact_daily_matched_n']} | {p['reconstructed_n']} | {eq['equal_fraction'] if eq else 'missing'} | {p['c1_counterfactual']['equal_fraction']} |")
    lines+=['','Raw-family differences arise before tail adjustment. NBA and NHL SOG additionally use current market-blend maps on matched strikes. Counterfactual identity in raw NFL/NHL points means only that adjust leaves C1 unchanged when given C1; it does not mean the live adapter emits C1. All scoring targets are over-side p_if_plays, before the play multiplier, excluding pushes.','','### Exact-strike current-family replay test scores','','| Market | N | Selected | Baseline Brier | After Brier | Baseline LL | After LL | Baseline ECE | After ECE | LL gain CI | Metric pass |','|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|']
    for key,p in r['panels'].items():
        key=key.replace('|',' / ')
        e=p['experiment']
        if e['status']!='evaluated': lines.append(f"| {key} | | {e['status']} | | | | | | | | |");continue
        a,b=e['baseline'],e['selected'];lines.append(f"| {key} | {a['n']} | {e['chosen']} | {a['brier']:.6f} | {b['brier']:.6f} | {a['log_loss']:.6f} | {b['log_loss']:.6f} | {a['ece']:.6f} | {b['ece']:.6f} | {e['bootstrap']['improvement_ci95']} | {e['metric_pass']} |")
    lines+=['','### Test reliability','','bucket is the equal-width probability decile index; pred and hit are means within that forecast’s bucket. Rebinning can change N. Counterfactual tables cover markets whose current-family replay is missing; they are explicitly diagnostic.','','| Evidence | Market | Forecast | Bucket | N | Pred | Hit |','|---|---|---|---:|---:|---:|---:|']
    for key,p in r['panels'].items():
        key=key.replace('|',' / ')
        e=p['experiment'];label='current-family OOF'
        if e['status']!='evaluated': e=p['c1_counterfactual']['experiment'];label='C1 counterfactual only'
        if e['status']!='evaluated':continue
        for name,m in [('served baseline',e['baseline']),(e['chosen'],e['selected'])]:
            for b in m['reliability']:lines.append(f"| {label} | {key} | {name} | {b['bucket']} | {b['n']} | {b['predicted']:.6f} | {b['actual']:.6f} |")
    lines+=['','### Counterfactual C1 comparison (not served Model %)','','| Market | N | Selected | Brier before / after | LL before / after | ECE before / after |','|---|---:|---|---|---|---|']
    for key,p in r['panels'].items():
        key=key.replace('|',' / ')
        e=p['c1_counterfactual']['experiment']
        if e['status']!='evaluated':continue
        a,b=e['baseline'],e['selected'];lines.append(f"| {key} | {a['n']} | {e['chosen']} | {a['brier']:.6f} / {b['brier']:.6f} | {a['log_loss']:.6f} / {b['log_loss']:.6f} | {a['ece']:.6f} / {b['ece']:.6f} |")
    lines+=['','### Selection, failures and incumbent refits','']
    for key,p in r['panels'].items():
        key=key.replace('|',' / ')
        e=p['experiment'];lines.append(f"- {key}: {p['replay_provenance']['reason']} " + (f"Validation chose {e['chosen']}; failed test gates: {', '.join(k for k,v in e['gates'].items() if not v) or 'none'}. Promotion blocked by provenance/contamination." if e['status']=='evaluated' else e['status']+'.'))
        if 'refit_current_map' in e:
            for name,v in e['refit_current_map'].items():
                m=v['test'];lines.append(f"  Train-only incumbent refit {name}: test N={m['n']}, Brier={m['brier']:.6f}, LL={m['log_loss']:.6f}, ECE={m['ece']:.6f}.")
    lines+=['','### Missing markets and updated per-sport readiness','']
    for key,p in r['missing'].items():lines.append(f"- {key.replace('|',' / ')}: {p['status']}; cached contract N={p['contract_n'] if p['contract_n'] is not None else 'not established'}.")
    for sport in ['nba','nfl','nhl']:
        ps=[p for k,p in r['panels'].items() if k.startswith(sport+'|')];n=sum(p['reconstructed_n'] for p in ps);passes=sum(p['experiment'].get('metric_pass',False) for p in ps)
        lines.append(f"- {sport.upper()}: exact-strike current-family replay N={n}; selected metric passes={passes}. Not ready for promotion: historical daily input equivalence is missing; existing fitted maps include examined seasons where present. New frozen pregame evidence is required.")
    lines+=['','Full date splits, source hashes, every validation/test candidate score, reliability, bootstrap and refit diagnostics are in results_a2.json. Candidates retain train-only fits. No prior audit recomputation, Odds API calls, orders, commits or process changes.','','Reproduce: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m models.accuracy.served_a2`. Tests: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q tests/test_tail_runtime.py models/accuracy`.','']
    if r.get('validation'):
        lines.append('Validation: '+r['validation']['summary']+'. Production artifact hash unchanged: '+str(r['artifact_unchanged'])+'.\n')
    path=DEST/'RESULTS.md';original=path.read_text().split('\n## A2: served-path calibration')[0].rstrip();path.write_text(original+'\n\n'+'\n'.join(lines))


if __name__=='__main__':run()
