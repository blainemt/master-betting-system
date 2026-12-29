"""Frozen offline M1 study: python3 -m models.methods_m1.run [--sport ...] [--quick]."""
import os
os.environ['OPENBLAS_NUM_THREADS']='2'
os.environ['OMP_NUM_THREADS']='2'
import argparse
import hashlib
import json
import time
from pathlib import Path
import numpy as np
import pandas as pd
from .core import (SEED, prob, loss, bootstrap, bh, training_rows, features,
                   components, conformal_confidence, seasons, MAB, DGB)

ROOT=Path(__file__).resolve().parents[2]
MARKETS={'nba':['points','rebounds','assists','threes'],'nhl':['points','sog'],
         'nfl':['receptions','receiving_yards','rushing_yards']}
BASES=['B0','B1','B2']; SCORES=['Q1','Q2','Q3','Q4']; SLICES=[.05,.10,.25]

def scores(d,pred,residuals,yards):
    cp = np.column_stack([prob(components(d)[:,i],d.line,d.alpha.to_numpy(),d.sigma.to_numpy() if yards else None) for i in range(9)]+[pred['B1'][0],pred['B2'][0]])
    out={}
    for b,(p,mu,sd) in pred.items():
        side=p>.5; ps=np.where(side,p,1-p); ms=np.where(side,d.market_p,1-d.market_p)
        price=np.where(side,d.over_decimal,d.under_decimal)
        pcs=np.where(side[:,None],cp,1-cp)
        agreement=np.all((cp>.5)==side[:,None],axis=1)
        out[b]={
            'Q1':conformal_confidence(mu,sd,d.line.to_numpy(),side,residuals[b]),
            'Q2':np.where(agreement,np.median(pcs-1/price[:,None],axis=1)/(cp.std(axis=1)+.01),-np.inf),
            'Q3':np.abs(p-.5),
            'Q4':np.where(((d.market_p.to_numpy()>.5)==side)&(ps>=ms),ms,-np.inf),
            'ev':ps*price>1,'side':side,'price':price,'ps':ps}
    return out

def bet_metrics(d,s,mask,reps):
    side=s['side'][mask]; price=s['price'][mask]; z=d.loc[mask]
    if not len(z):return {'n':0,'games':0,'hit':None,'implied':None,'hit_minus_implied':None,'roi':None,'ci':[None,None],'p':1.,'profit_dollars':0.,'best_price_roi':None}
    win=z.y.to_numpy().astype(bool)==side; profit=win*price-1
    result={'n':len(z),'games':int(z.event_id.nunique()),'hit':float(win.mean()),'implied':float(np.mean(1/price)),
            'hit_minus_implied':float(np.mean(win-1/price)),'roi':float(profit.mean()),'profit_dollars':float(100*profit.sum())}
    result.update(bootstrap(z.event_id,profit,reps))
    # Cache's actual_* are one actual book, not best available prices. Never relabel.
    result['best_price_roi']=None
    return result

def quantile(a,q):
    return float(np.quantile(a,q,method='inverted_cdf'))

def reliability(d,s,mask):
    n=int(mask.sum())
    if not n:return {'n':0,'predicted':None,'hit':None,'implied':None,'roi':None}
    win=d.y.to_numpy()[mask].astype(bool)==s['side'][mask]
    return {'n':n,'predicted':float(s['ps'][mask].mean()),'hit':float(win.mean()),
            'implied':float(np.mean(1/s['price'][mask])),'roi':float(np.mean(win*s['price'][mask]-1))}

def evaluate(sport,stat,reps):
    start=time.monotonic(); key=f'{sport}_{stat}'; cache=ROOT/'data/projection_cache'
    d=pd.read_pickle(cache/f'{key}_scored.pkl').reset_index(drop=True)
    panel=pd.read_pickle(cache/f'{key}_predictions.pkl').reset_index(drop=True)
    yards='yards' in stat; cols=features(panel,sport)
    # Verify direct products are already in stat units, without selecting on outcomes.
    errors={f'{o}/{r}':float(np.max(np.abs(d.mu-d['o_'+o]*d['r_'+r]))) for o in ['last5','ewma3','ewma5','ewma10','ridge','xgb'] for r in ['ewma','ridge','xgb']}
    pair=min(errors,key=errors.get)
    if errors[pair]>1e-4:raise ValueError(f'{key}: mu not on component o*r scale')
    out={'features':cols,'component_scale':{'matching_pair':pair,'max_abs_error':errors[pair],'action':'direct o*r; no rescaling'},
         'fits':{},'selective':{},'proper':{},'risk_coverage':{},'q4_reliability':{},'overall_reliability':{}}
    target_masks={'S':d.block.eq('secondary').to_numpy(),
                  'P':(d.block.eq('primary') & ~((sport=='nhl') & d.date.ge('2026-07-01'))).to_numpy()}
    if sport=='nhl':target_masks['F']=(d.block.eq('primary') & d.date.ge('2026-07-01')).to_numpy()
    for season in ['S','P']:
        test=d.loc[target_masks[season]]
        test_year=2024 if season=='S' else 2025
        # Use actual season boundary, not first available contract date.
        test_start=f'{test_year}-07-01'
        earlier=training_rows(d,sport,test_year,test_start)
        dates=np.sort(earlier.date.unique()); split=dates[int(.8*len(dates))]
        fit_contract=earlier[earlier.date<split]
        cal=earlier[earlier.date.ge(split)&earlier.modal].reset_index(drop=True)
        pt=training_rows(panel,sport,test_year,test_start)
        pt=pt[pt.date<split].copy()
        # Panel as-of guards apply to each player's and team's contextual history.
        for c in ['asof','team_asof']:
            if c in pt:
                pt=pt[pt[c].notna() & (pt[c].astype(str)<pt.date.astype(str))]
        assert len(cal)>0 and len(fit_contract)>0 and len(pt)>5
        assert fit_contract.date.max()<cal.date.min()<test_start
        print(f'{key} {season}: B1 fit {len(fit_contract)}, DGB fit {len(pt)}, calibration {len(cal)}',flush=True)
        mab=MAB().fit(fit_contract,yards)
        dgb=DGB().fit(pt,cols,yards)
        out['fits'][season]={'test_start':test_start,'split_date':str(split),'fit_contract_n':len(fit_contract),
            'fit_contract_max_date':str(fit_contract.date.max()),'panel_max_date':str(pt.date.max()),
            'panel_seasons':sorted(int(x) for x in seasons(pt,sport).unique()),
            'calibration_n':len(cal),'calibration_min_date':str(cal.date.min()),'calibration_max_date':str(cal.date.max()),
            'B1':mab.audit,'B2':dgb.audit}
        def predict(z):return {'B0':(z.C2.to_numpy(),z.mu.to_numpy(),z.sigma.to_numpy()),'B1':mab.predict(z),'B2':dgb.predict(z)}
        pc=predict(cal)
        residuals={b:np.abs(cal.stat.to_numpy()-v[1])/np.maximum(v[2],.001) for b,v in pc.items()}
        out['fits'][season]['conformal_residual_quantiles']={b:np.quantile(r,[0,.1,.25,.5,.75,.9,.95,.99,1]).tolist() for b,r in residuals.items()}
        cs=scores(cal,pc,residuals,yards)
        cutoffs={b:{q:{str(f):quantile(cs[b][q],1-f) for f in SLICES} for q in SCORES} for b in BASES}
        out['fits'][season]['cutoffs']=cutoffs
        # F deliberately reuses P's fit, calibration residuals and thresholds.
        for label in ([season,'F'] if season=='P' and sport=='nhl' else [season]):
            z=d.loc[target_masks[label]].reset_index(drop=True)
            if z.empty:continue
            pred=predict(z); sc=scores(z,pred,residuals,yards); modal=z.modal.to_numpy(bool)
            out['proper'][label]={}
            for b in ['B1','B2']:
                pp=pred[b][0]; diff=loss(z.y,z.market_p)-loss(z.y,pp)
                proper={'n':len(z),'games':int(z.event_id.nunique()),'delta_logloss':float(diff.mean()),
                        'logloss':float(loss(z.y,pp).mean()),'market_logloss':float(loss(z.y,z.market_p).mean()),
                        'brier':float(np.mean((z.y.to_numpy()-pp)**2)), 'market_brier':float(np.mean((z.y-z.market_p)**2))}
                proper.update(bootstrap(z.event_id,diff,reps))
                proper['brier_delta']=proper['market_brier']-proper['brier']
                proper['brier_inference']=bootstrap(z.event_id,(z.y-z.market_p)**2-(z.y.to_numpy()-pp)**2,reps)
                out['proper'][label][b]=proper
            for b in BASES:
                s=sc[b]
                for q in SCORES:
                    valid=modal&s['ev']&np.isfinite(s[q])
                    for f in SLICES:
                        name=f'{b}/{q}/{f:g}'
                        mask=valid&(s[q]>=cutoffs[b][q][str(f)])
                        a=bet_metrics(z,s,mask,reps);a['coverage']=float(mask.sum()/max(1,modal.sum()))
                        out['selective'].setdefault(name,{})[label]=a
                    curve=[]
                    for decile in range(1,11):
                        cutoff=quantile(cs[b][q],1-decile/10)
                        mask=valid&(s[q]>=cutoff)
                        # Curves descriptive: no bootstrap multiplicity beyond fixed family.
                        a=reliability(z,s,mask)
                        a.update({'target_coverage':decile/10,'coverage':float(mask.sum()/max(1,modal.sum())),
                                  'hit_minus_implied':None if not mask.any() else a['hit']-a['implied']})
                        curve.append(a)
                    out['risk_coverage'].setdefault(f'{b}/{q}',{})[label]=curve
                rows=[]
                for lo in np.arange(.70,.95,.05):
                    hi=round(lo+.05,2)
                    mask=modal&s['ev']&np.isfinite(s['Q4'])&(s['Q4']>=lo-1e-12)&(s['Q4']<hi if hi<.95 else s['Q4']<=hi)
                    a=reliability(z,s,mask);a.update({'low':round(lo,2),'high':hi});rows.append(a)
                out['q4_reliability'].setdefault(b,{})[label]=rows
                if b!='B0':
                    rows=[]
                    for lo in np.arange(0,1,.1):
                        pp=pred[b][0];mask=(pp>=lo)&(pp<lo+.1)
                        rows.append({'low':round(lo,1),'high':round(lo+.1,1),'n':int(mask.sum()),
                            'predicted_over':float(pp[mask].mean()) if mask.any() else None,
                            'observed_over':float(z.y.to_numpy()[mask].mean()) if mask.any() else None})
                    out['overall_reliability'].setdefault(b,{})[label]=rows
        print(f'{key} {season} done; {time.monotonic()-start:.1f}s cumulative',flush=True)
    return out

def finalize(markets):
    family=[]
    for key,m in markets.items():
        for name,a in m['selective'].items():family.append((a.get('P',{}).get('p',1.),a,'selective'))
        for b in ['B1','B2']:
            a={k:v[b] for k,v in m['proper'].items()};family.append((a.get('P',{}).get('p',1.),a,'proper'))
    qs=bh([a[0] for a in family]+[1.]*(342-len(family)))
    for (_,a,kind),q in zip(family,qs):
        if 'P' not in a:continue
        p=a['P'];s=a.get('S',{});f=a.get('F',{})
        p['q']=float(q)
        if kind=='selective':
            go=p['n']>=200 and p['ci'][0] is not None and p['ci'][0]>0 and q<.05 and p['hit_minus_implied']>0 and (s.get('roi') or 0)>0
            if f.get('n',0)>=50 and (f.get('roi') or 0)<0:go=False
        else:go=p['ci'][0] is not None and p['ci'][0]>0 and q<.05 and (s.get('delta_logloss') or 0)>0
        p['verdict']='GO' if go else 'NO-GO'
    # S q values are descriptive BH in the same fixed family, not confirmatory gates.
    sq=bh([a.get('S',{}).get('p',1.) for _,a,_ in family]+[1.]*(342-len(family)))
    for (_,a,_),q in zip(family,sq):
        if 'S' in a:a['S']['q']=float(q)

def clean(x):
    if isinstance(x,dict):return {str(k):clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [clean(v) for v in x]
    if isinstance(x,(float,np.floating)):return float(x) if np.isfinite(x) else ('negative_infinity' if x<0 else None)
    if isinstance(x,np.integer):return int(x)
    return x

def fmt(x):
    if x is None:return '—'
    if isinstance(x,list):return '['+', '.join(fmt(v) for v in x)+']'
    if isinstance(x,float):return f'{x:.4f}'
    return str(x)

def write(output):
    markets=output['markets']; lines=['# M1 results — caveats',
        '', '**S/P are non-blind. Median-price interpolation may not be executable. Synthetic joint: none; no parlay or joint-probability experiment was performed.**',
        '', 'Frozen PREREG_METHODS.md is unchanged. F is NHL ≥2026-07-01 and excluded from P. All inference resamples whole event_id games, pooled row weighting, seed 20261021, '+str(output['bootstrap_reps'])+' draws. Positive Δlogloss favors model. P BH spans the fixed 342-test family; S q is descriptive with the same family. Empty tests have p=1.',
        '', 'Split-conformal implementation: fixed first 80% of distinct earlier contract dates for fitting, last 20% of dates for held-out modal calibration and score cutoffs; B1/B2 remain fixed after fitting. S permits only T, P/F only T+S. Panel training also precedes the split and test boundary, with player/team as-of checks. Five seeded random folds within that earlier fit panel supply stage-2 residual targets. Variance target is the frozen raw squared residual (stat−OOF mean)²; positive floor 1e-6 permits gamma fitting. Count alpha floor is 1e-4. Yard sigma uses cached row sigma, never empirical EDF. MAB yard inversion uses the frozen analytic line+sigma*Phi^-1(p); Normal scoring uses integer continuity correction and conditions away pushes, so that analytic mean is an approximation for integer strikes.',
        '', 'Cutoff quantiles use inverse empirical CDF (including invalid-score −∞); invalid scores never bet; ties are retained. EV filter is applied after cutoff construction. Q1 includes its finite-sample conformal correction. All o×r products are used directly; scale checks and fit/feature audits are in JSON. Best-price ROI is unavailable: the cache stores median and one actual book, not a best-price quote. No source data, negative-results log, paper models, or production files are changed under the requested file restriction.',
        '', '| Market | Base | Score | Slice | P bets/games | Hit | Implied | Hit−implied | P ROI [95% CI] | p | BH q | S ROI | F N/ROI | Verdict |',
        '|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---|']
    for key,m in markets.items():
        for name,a in m['selective'].items():
            b,q,f=name.split('/');p=a.get('P',{});s=a.get('S',{});fresh=a.get('F',{})
            lines.append(f"| {key} | {b} | {q} | {float(f):.0%} | {p.get('n',0)}/{p.get('games',0)} | {fmt(p.get('hit'))} | {fmt(p.get('implied'))} | {fmt(p.get('hit_minus_implied'))} | {fmt(p.get('roi'))} {fmt(p.get('ci'))} | {fmt(p.get('p'))} | {fmt(p.get('q'))} | {fmt(s.get('roi'))} | {fresh.get('n',0)}/{fmt(fresh.get('roi'))} | {p.get('verdict','NO-GO')} |")
    lines += ['', '| Market | Base | Season | N | Δlogloss [95% CI] | p | q | ΔBrier | Verdict (P) |','|---|---|---|---:|---|---:|---:|---:|---|']
    for key,m in markets.items():
        for season,bs in m['proper'].items():
            for b,a in bs.items():lines.append(f"| {key} | {b} | {season} | {a['n']} | {fmt(a['delta_logloss'])} {fmt(a['ci'])} | {fmt(a['p'])} | {fmt(a.get('q'))} | {fmt(a['brier_delta'])} | {a.get('verdict','descriptive')} |")
    lines+=['','Risk–coverage deciles below are cumulative top-score slices, with cutoffs from earlier held-out modal rows. Each cell lists realized coverage / ROI / hit−implied; all seasons and exact numbers are in JSON.', '', '| Market | Base/score | P deciles 10%,20%,…,100% (coverage/ROI/hit−implied) |','|---|---|---|']
    for key,m in markets.items():
        for name,a in m['risk_coverage'].items():
            cells=['/'.join(fmt(x.get(k)) for k in ['coverage','roi','hit_minus_implied']) for x in a.get('P',[])]
            lines.append(f"| {key} | {name} | {'; '.join(cells)} |")
    lines+=['','Q4 reliability uses modal rows passing Q4 and positive model EV; bins refer to market side probability. No joint returns are inferred.','', '| Market | Base | Season | Market band | N | Mean model p(side) | Hit | Implied | ROI |','|---|---|---|---|---:|---:|---:|---:|---:|']
    for key,m in markets.items():
        for b,seasons in m['q4_reliability'].items():
            for season,rows in seasons.items():
                for a in rows:lines.append(f"| {key} | {b} | {season} | {a['low']:.0%}–{a['high']:.0%} | {a['n']} | {fmt(a['predicted'])} | {fmt(a['hit'])} | {fmt(a['implied'])} | {fmt(a['roi'])} |")
    lines+=['','B1/B2 overall reliability uses all strikes. Cells show N:mean predicted over/observed over for consecutive 10-percentage-point probability bins.', '', '| Market | Base | Season | Bins 0–10%,10–20%,…,90–100% |','|---|---|---|---|']
    for key,m in markets.items():
        for b,blocks in m['overall_reliability'].items():
            for season,rows in blocks.items():
                cells=[str(a['n'])+':'+fmt(a['predicted_over'])+'/'+fmt(a['observed_over']) for a in rows]
                lines.append(f"| {key} | {b} | {season} | {'; '.join(cells)} |")
    lines+=['','Brier bootstrap intervals, fit parameters, cutoff values, conformal residual quantiles, coverage and F diagnostics are recorded in data/iteration/methods_m1.json.']
    (ROOT/'research/projection/RESULTS_METHODS.md').write_text('\n'.join(lines)+'\n')
    (ROOT/'data/iteration/methods_m1.json').write_text(json.dumps(clean(output),indent=2,allow_nan=False)+'\n')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--sport',choices=list(MARKETS));parser.add_argument('--quick',action='store_true');args=parser.parse_args()
    start=time.monotonic();markets={};reps=200 if args.quick else 5000
    for sport in ([args.sport] if args.sport else MARKETS):
        for stat in MARKETS[sport]:
            markets[f'{sport}_{stat}']=evaluate(sport,stat,reps)
            finalize(markets)
            output={'seed':SEED,'bootstrap_reps':reps,'bh_family':342,'quick':args.quick,
                'elapsed_seconds':time.monotonic()-start,'markets':markets,
                'prereg_sha256':hashlib.sha256((ROOT/'research/projection/PREREG_METHODS.md').read_bytes()).hexdigest(),
                'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob('*.py')},
                'network_used':False,'split_fraction':.8}
            write(output)
            if args.quick:break
        if args.quick:break
    print(f"Completed {len(markets)} markets in {time.monotonic()-start:.1f}s",flush=True)

if __name__=='__main__':main()
