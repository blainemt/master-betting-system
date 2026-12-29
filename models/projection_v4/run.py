"""Run offline: python3 -m models.projection_v4.run [--sport nba|nhl|nfl]."""
import os
os.environ.setdefault('OMP_NUM_THREADS','2')
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
import argparse
import hashlib
import json
import sqlite3
import time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit,logit
from sklearn.linear_model import LogisticRegression
from odds_hist.eval import SPORTS,contracts,devig,decimal
from .panels import ROOT,CACHE,MARKETS,panel,lag_features
from .fit import walkforward,block,OPPS,RATES
from .metrics import probability,loss,cluster_ci,decompose,score,bh


def joined(sport):
    path=CACHE/f'{sport}_contracts.pkl'
    if path.exists():return pd.read_pickle(path)
    full=next(k for k,v in SPORTS.items() if v==sport)
    with sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True) as db:
        rows,modal,coverage=contracts(db,ROOT/'data',full,list(MARKETS[sport]),include_quotes=True)
    keys={(r['event_id'],r['market'],r['pid'],r['line']) for r in modal}
    for r in rows:
        r['modal']=(r['event_id'],r['market'],r['pid'],r['line']) in keys
        q=r.pop('quotes');r['market_p']=float(np.median([devig(x['over_price'],x['under_price']) for x in q]))
        for side in ('over','under'):r[side+'_decimal']=float(np.median([decimal(x[side+'_price']) for x in q]))
    (CACHE/f'{sport}_coverage.json').write_text(json.dumps({k:v for k,v in coverage.items() if k not in ('unmatched','push_contracts','push_modal_references')},indent=2))
    d=pd.DataFrame(rows);d.to_pickle(path);return d


def distribution(d,op,rate,kind):
    mu=np.maximum(d['o_'+op]*d['r_'+rate],1e-6).to_numpy();d=d.copy();d['mu']=mu
    for c in ('nb','poisson','empirical','alpha','sigma'):d[c]=np.nan
    for fold in sorted(d.fold.unique()):
        ix=d.fold.eq(fold);tr=(d.date<fold)&d.mu.notna()
        t=d[tr];y=t.actual.to_numpy();m=t.mu.to_numpy()
        # All calibration observations are earlier out-of-fold projections.
        alpha=max(0.,float(np.sum((y-m)**2-m)/max(np.sum(m*m),1))) if len(t)>=100 else .1
        residual=(y-m)/np.sqrt(np.maximum(m,1))
        if len(residual)<100:residual=np.linspace(-3,3,101)
        vm=d.loc[ix,'mu'].to_numpy();line=d.loc[ix,'line'].to_numpy()
        d.loc[ix,'alpha']=alpha;d.loc[ix,'sigma']=np.sqrt(vm+alpha*vm*vm)
        for name in ('nb','poisson','empirical'):d.loc[ix,name]=probability(vm,line,alpha,name,residual)
    return d


def blend(d,selected):
    d=d.copy();d['C1']=d[selected];d['C2']=d.market_p
    z=((d.mu-d.line)/d.sigma.clip(lower=.1)).clip(-10,10)
    x=np.column_stack([logit(d.market_p.clip(1e-6,1-1e-6)),z])
    for fold in sorted(d.fold.unique()):
        tr=(d.date<fold).to_numpy();va=d.fold.eq(fold).to_numpy()
        if tr.sum()<200 or d.loc[tr,'y'].nunique()<2:continue
        m=LogisticRegression(C=1.,max_iter=300).fit(x[tr],d.loc[tr,'y'])
        d.loc[va,'C2']=m.predict_proba(x[va])[:,1]
    return d


def opportunity_table(d):
    out={};base=(d.o_ewma5-d.opp)**2
    for k in OPPS:
        e=d['o_'+k]-d.opp
        # Paired RMSE improvement bootstrap: sample same dates for both models.
        a=pd.DataFrame({'date':d.date,'candidate':e**2,'baseline':base}).groupby('date').agg(candidate=('candidate','sum'),baseline=('baseline','sum'),n=('candidate','size')).to_numpy()
        ci=None
        if len(a)>1:
            rng=np.random.default_rng(20261021);values=[]
            for j in range(20):
                sums=a[rng.integers(len(a),size=(250,len(a)))].sum(axis=1)
                values.extend((np.sqrt(sums[:,1]/sums[:,2])-np.sqrt(sums[:,0]/sums[:,2])).tolist())
            ci=np.quantile(values,[.025,.975]).tolist()
        out[k]=dict(n=len(d),mae=float(e.abs().mean()),rmse=float(np.sqrt(np.mean(e**2))),bias=float(e.mean()),rmse_gain_vs_ewma5=float(np.sqrt(base.mean())-np.sqrt(np.mean(e**2))),rmse_gain_ci95=ci,zero_opportunity=int((d.opp==0).sum()),zero_miss=int(((d.opp==0)&(d['o_'+k]>0)).sum()))
    return out


def evaluate_sport(sport):
    raw=panel(sport);lines=joined(sport);result={}
    for market,stat in MARKETS[sport].items():
        opportunity='carries' if stat=='rushing_yards' else ('targets' if sport=='nfl' else 'opportunity')
        f,cols=lag_features(raw,opportunity,stat);f=walkforward(f,cols,sport,stat)
        good=f.dropna(subset=['o_'+k for k in OPPS]+['r_'+k for k in RATES]).copy()
        good['block']=block(good,sport)
        z=lines[lines.market.eq(market)].drop(columns=['date']).merge(good,on=['gid','pid'],how='inner',validate='many_to_one')
        if z.empty:raise ValueError(f'No matched forecasts for {sport} {market}')
        sec=z[z.block.eq('secondary')].drop_duplicates(['gid','pid'])
        if sec.empty:raise ValueError(f'No secondary block for {sport} {market}')
        best=min(OPPS,key=lambda k:np.mean((sec['o_'+k]-sec.opp)**2))
        rate=min(RATES,key=lambda k:np.mean((sec['o_'+best]*sec['r_'+k]-sec.stat)**2))
        z=distribution(z,best,rate,stat)
        dist_names=['nb','poisson']+(['empirical'] if 'yards' in stat else [])
        secondary=z.block.eq('secondary');dist=min(dist_names,key=lambda k:loss(z.loc[secondary,'y'],z.loc[secondary,k]).mean())
        z=blend(z,dist)
        z.to_pickle(CACHE/f'{sport}_{stat}_scored.pkl')
        prior=json.loads((ROOT/f'data/iteration/odds_hist_eval_{sport}.json').read_text())['markets'].get(market,{})
        out=dict(sport=sport,stat=stat,opportunity=opportunity,best_opportunity=best,best_rate=rate,best_distribution=dist,selection='secondary unique joined player-games, opportunity RMSE then stat MSE; distribution secondary joined-contract logloss',prior_production=prior,blocks={},coverage=dict(raw_rows=len(raw),predicted_rows=len(good),matched_contracts=len(z),zero_opportunity_raw=int((raw[opportunity]==0).sum()),snap_missing_fraction=float(raw.snap_pct.isna().mean()) if 'snap_pct' in raw else None,pp_toi_fraction=float(raw.pp_toi.notna().mean()) if 'pp_toi' in raw else None))
        for name in ('secondary','primary'):
            b=z[z.block.eq(name)];unique=b.drop_duplicates(['gid','pid'])
            if b.empty:continue
            out['blocks'][name]=dict(n=len(b),dates=b.date.nunique(),decomposition=decompose(unique.stat,unique.opp,unique['o_'+best],unique['r_'+rate]),opportunity_models=opportunity_table(unique),distribution={k:float(loss(b.y,b[k]).mean()) for k in dist_names},market_logloss=float(loss(b.y,b.market_p).mean()),candidates={k:score(b,k) for k in ('C1','C2')})
            out['blocks'][name]['distribution']['naive_poisson_logloss']=float(loss(b.y,b.poisson).mean())
            naive=float(loss(b.y,b.poisson).mean());fitted=float(loss(b.y,b.nb).mean());market_ll=float(loss(b.y,b.market_p).mean())
            out['blocks'][name]['distribution']['naive_minus_fitted_gap']=naive-fitted
            out['blocks'][name]['distribution']['fraction_naive_market_gap_removed']=(naive-fitted)/(naive-market_ll) if abs(naive-market_ll)>1e-12 else None
        if sport=='nhl':
            fresh=z[z.date.ge('2026-07-01')];out['fresh_2026_27']={k:score(fresh,k) for k in ('C1','C2')}
        # DNP diagnostics on listed raw box rows, outside played-outcome line scoring.
        diagnostic=good[good.block.isin(['primary','secondary'])]
        out['listed_box_opportunity_diagnostics']=opportunity_table(diagnostic)
        result[sport+' '+market]=out
        print(f'FINISHED {sport} {market}: {best}, {rate}, {dist}',flush=True)
    return result


def finalize(results):
    tests=[]
    for key,v in results.items():
        for c in ('C1','C2'):
            s=v['blocks'].get('primary',{}).get('candidates',{}).get(c,{'p_value':1})
            tests.append((key,c,s.get('p_value',1)))
    # Missing sports in a partial CLI invocation retain conservative p=1 in fixed 18 family.
    qs=bh([t[2] for t in tests]+[1.]*(18-len(tests)))
    for (key,c,_),q in zip(tests,qs):
        v=results[key];p=v['blocks'].get('primary',{}).get('candidates',{}).get(c,{})
        s=v['blocks'].get('secondary',{}).get('candidates',{}).get(c,{})
        p['q_value']=q
        p['go']=bool(p.get('ci95') and p['ci95'][0]>0 and q<.05 and p.get('bets',0)>=200 and p.get('roi_ci95') and p['roi_ci95'][0]>0 and (s.get('lift') or 0)>0 and (s.get('roi') or 0)>0)
    for v in results.values():v['verdict']='GO' if any(x.get('go') for x in v['blocks'].get('primary',{}).get('candidates',{}).values()) else 'NO-GO'
    return results


def fmt(v):
    if v is None:return 'n/a'
    if isinstance(v,list):return '['+', '.join(fmt(x) for x in v)+']'
    return f'{v:.5f}' if isinstance(v,(float,np.floating)) else str(v)


def write(results):
    notes='''# Projection v4 — preregistered local study

All nine fixed markets, two candidates, global BH family of 18. Positive Δlogloss means market loss minus candidate loss. Cluster t intervals use equal-weight date means (odds_hist.report.comparison); bootstrap and point loss/Brier/ROI use pooled rows with whole-date resampling (5000, seed 20261021). The clustered t interval and BH q govern the confirmatory loss gate; the bootstrap interval is also reported. All line contracts enter proper scores; paper uses one outcome-independent modal strike, |p−p_mkt|≥.03, median decimal price. Market p is the median of independently no-vigged paired quotes. Pushes are excluded by contracts(); predictions condition on no push. Even-book-count median decimal prices may interpolate between quotes and are not guaranteed executable. NFL seasons use the game_id season, including January regular-season games.

Selection uses only 2024-25 NBA/NHL and 2024 NFL secondary data: opportunity RMSE, then full-stat MSE for rate, then distribution logloss. Primary is NBA/NHL 2025-26, NFL 2025, plus NHL 2026-27 to date; frozen candidates are scored once. Monthly/weekly expanding refits have training dates strictly before block start. Historical player features shift by one appearance; team depth and strength use previous team games; missed-previous status and prior-rotation absence counts never use current-game teammate absences. Usual rotation means at least three appearances in the prior five team games; the previous game absence count is lagged again before use. NBA/NHL blowout proxy is the absolute difference in prior team-game scoring; NFL also has closing spread/total. Features may use earlier games in the evaluation month, as available before each game. EWMA rate uses five-opportunity-game equivalents of empirical-Bayes prior; ridge/XGB predict rate with exposure weights. XGB has 300 trees, depth 4, learning rate .05, seed 20261021. Dispersion and normalized yard residuals fit earlier out-of-fold predictions; initialization before 100 observations uses alpha .1 and a fixed residual grid. C2 logistic fits earlier joined rows; before 200 rows it equals market. No parameter tuning on primary. An initial engineering smoke build exposed provisional NBA and NHL-points primary scores before an audit added the specified prior-game rotation-absence count and NBA/NHL strength differential and corrected NBA UTC-day overlaps to local game days, with a strict player/team as-of guard. NFL scoring labels were also corrected to use the season encoded in game_id, so January regular-season games stay with the preceding fall. Those incomplete-feature caches were discarded; the completed feature recipe was then frozen and evaluated once. This further reinforces the non-blind status and is not an untouched confirmation. Fresh NHL means new relative to the prior v2/v3 work; its points block was also exposed during these engineering smoke checks.

Caveats: Primary 2025 blocks are non-blind: earlier v2/v3 examined them. NHL 2026-27 is shown separately as fresh. Same secondary block selects and describes models: its reported scores are selection-biased, and secondary-selected recipes in retrospective C2/distribution history are not an independent nested validation. Closing NFL spread/total are used only for blowout/pace context: these closing values are known only at kickoff, later than some prop snapshots, and have a timing/leakage caveat. NBA dates use America/New_York game days; home uses ESPN summary away/home ordering. Same-date repeat appearances are conservatively excluded; both player and team feature as-of dates must be earlier than the game day. Raw boxes have no publication timestamps; corrected data may differ from contemporaneous records. NFL snap names use normalized exact matching, missing snaps become zero only in lagged feature matrices; coverage is reported in JSON. NFL player weekly rows omit many DNPs; NHL boxes omit many scratches. No current inactive roster is reconstructed. Zero-opportunity diagnostics cover only listed raw rows; contract scoring inherits played-only joins and cannot measure betting exposure to DNPs. Oracle rate is undefined at zero opportunity (count reported); the two oracle MSE drops overlap and need not sum to total or be positive. Opportunity share is the raw fractional MSE drop, not a causal variance allocation.

Historical public projected minutes/PP-unit captures are absent; comparison is forward-only, unavailable here. NHL actual PP TOI is used where captured, otherwise PP points/goals share is a proxy; both enter only lagged features. No Odds API/network calls; no production imports, forecasts or pick logs changed. Prior production results are copied into JSON for comparison, but probability refits are not run: the requested calibration fallback compares this new mean under naive Poisson versus earlier-OOF-fitted NegBin dispersion, not a claim to isolate calibration of the prior production mean. Yard EDF additionally tests heteroscedastic residual shape. Dispersion includes opportunity/rate prediction errors and is not pure outcome randomness. Poisson is the naive fallback benchmark, not falsely labelled as the production distribution. Prior production log losses use different eligible rows and mean-book p, so comparisons to them are descriptive only.

'''
    md=[notes,'| Market | Block | MSE | Oracle opportunity MSE | Oracle rate MSE | Opportunity share |','|---|---|---:|---:|---:|---:|']
    for key,v in results.items():
        for block_name,b in v['blocks'].items():
            a=b['decomposition'];md.append(f"| {key} | {block_name} | {fmt(a['mse'])} | {fmt(a['oracle_opportunity_mse'])} | {fmt(a['oracle_rate_mse'])} | {fmt(a['opportunity_share'])} |")
    md+=['','Opportunity comparisons use identical unique joined player-game rows within each market/block. Gain CI is paired date-bootstrap RMSE(EWMA5) − RMSE(candidate).','', '| Market | Block | Opportunity model | MAE | RMSE | Bias | RMSE gain vs EWMA5 [95% CI] |','|---|---|---|---:|---:|---:|---|']
    for key,v in results.items():
        for bn,b in v['blocks'].items():
            for k,a in b['opportunity_models'].items():md.append(f"| {key} | {bn} | {k}{' (selected)' if k==v['best_opportunity'] else ''} | {fmt(a['mae'])} | {fmt(a['rmse'])} | {fmt(a['bias'])} | {fmt(a['rmse_gain_vs_ewma5'])} {fmt(a['rmse_gain_ci95'])} |")
    md+=['','| Market | Selected opportunity / rate / distribution | Listed zero-opportunity rows (test blocks) | Zero misses | Snap missing fraction | PP TOI capture fraction |','|---|---|---:|---:|---:|---:|']
    for key,v in results.items():
        a=v['listed_box_opportunity_diagnostics'][v['best_opportunity']];cov=v['coverage']
        md.append(f"| {key} | {v['best_opportunity']} / {v['best_rate']} / {v['best_distribution']} | {a['zero_opportunity']} | {a['zero_miss']} | {fmt(cov['snap_missing_fraction'])} | {fmt(cov['pp_toi_fraction'])} |")
    md+=['','Listed-box zero-opportunity diagnostic (both test blocks; includes only raw roster rows that exist, not reconstructed scratches):','', '| Market | Candidate opportunity model | Listed test rows | Zero opportunities | Predicted-positive zero misses |','|---|---|---:|---:|---:|']
    for key,v in results.items():
        for k,a in v['listed_box_opportunity_diagnostics'].items():
            md.append(f"| {key} | {k} | {a['n']} | {a['zero_opportunity']} | {a['zero_miss']} |")
    md+=['','| Market | Block | Naive Poisson LL | Fitted NB LL | EDF yards LL | Market LL | Prior production LL (all prior rows) |','|---|---|---:|---:|---:|---:|---:|']
    for key,v in results.items():
        for bn,b in v['blocks'].items():
            a=b['distribution'];prior=v['prior_production'].get('model',{}).get('logloss')
            md.append(f"| {key} | {bn} | {fmt(a.get('poisson'))} | {fmt(a.get('nb'))} | {fmt(a.get('empirical'))} | {fmt(b['market_logloss'])} | {fmt(prior)} |")
    md+=['','| Market | Block | Candidate | n | ΔLL [cluster t CI] | Bootstrap ΔLL CI | ΔBrier [bootstrap CI] | BH q (primary) | Bets | ROI [bootstrap CI] | Verdict |','|---|---|---|---:|---|---|---|---:|---:|---|---|']
    for key,v in results.items():
        for bn,b in v['blocks'].items():
            for c,a in b['candidates'].items():md.append(f"| {key} | {bn} | {c} | {a.get('n',0)} | {fmt(a.get('lift'))} {fmt(a.get('ci95'))} | {fmt(a.get('bootstrap_ci95'))} | {fmt(a.get('brier_lift'))} {fmt(a.get('brier_ci95'))} | {fmt(a.get('q_value'))} | {a['bets']} | {fmt(a['roi'])} {fmt(a['roi_ci95'])} | {('GO' if a.get('go') else 'NO-GO') if bn=='primary' else 'selection block'} |")
    md+=['','Calibration fallback: positive change means fitted NB improves on the same mean with naive Poisson. Fraction is (naive LL − fitted LL)/(naive LL − market LL), and is not a decomposition of the old production mean.','', '| Market | Block | Naive-to-NB LL reduction | Fraction of naive gap to market removed |','|---|---|---:|---:|']
    for key,v in results.items():
        for bn,b in v['blocks'].items():
            a=b['distribution'];md.append(f"| {key} | {bn} | {fmt(a.get('naive_minus_fitted_gap'))} | {fmt(a.get('fraction_naive_market_gap_removed'))} |")
    md+=['','Fresh NHL 2026-27 (separate descriptive evidence; included in preregistered primary):','']
    for key,v in results.items():
        if 'fresh_2026_27' in v:
            for c,a in v['fresh_2026_27'].items():md.append(f"- {key} {c}: n={a.get('n',0)}, ΔLL={fmt(a.get('lift'))}, CI={fmt(a.get('ci95'))}, bets={a.get('bets',0)}, ROI={fmt(a.get('roi'))}, CI={fmt(a.get('roi_ci95'))}.")
    (ROOT/'research/projection/RESULTS.md').write_text('\n'.join(md)+'\n')
    path=ROOT/'research/NEGATIVE_RESULTS.md';old=path.read_text();new=[]
    old='\n'.join(line for line in old.splitlines() if not (line.startswith('| 2026-10-21 | ') and ' | Projection v4 opportunity × rate | ' in line))+'\n'
    for key,v in results.items():
        if v['verdict']=='NO-GO':
            marker=f'| 2026-10-21 | {key} | Projection v4 opportunity × rate'
            if marker not in old:
                a=v['blocks'].get('primary',{}).get('candidates',{}).get('C1',{})
                new.append(f"{marker} | C1 ΔLL {fmt(a.get('lift'))} CI {fmt(a.get('ci95'))}; ROI {fmt(a.get('roi'))} CI {fmt(a.get('roi_ci95'))}; {a.get('bets',0)} bets; full C1/C2 tests in research/projection/RESULTS.md | NO-GO |")
    if new:path.write_text(old.rstrip()+'\n'+'\n'.join(new)+'\n')
    for key,v in results.items():
        b=v['blocks'].get('primary',{});a=b.get('opportunity_models',{}).get(v['best_opportunity'],{});base=b.get('opportunity_models',{}).get('ewma5',{})
        print(f"{key}: opportunity MSE share={fmt(b.get('decomposition',{}).get('opportunity_share'))}; best={v['best_opportunity']} RMSE={fmt(a.get('rmse'))} vs EWMA5={fmt(base.get('rmse'))}; gain CI={fmt(a.get('rmse_gain_ci95'))}; {v['verdict']}")
        for c,s in b.get('candidates',{}).items():print(f"  {c}: ΔLL={fmt(s.get('lift'))} CI={fmt(s.get('ci95'))}; ROI={fmt(s.get('roi'))} CI={fmt(s.get('roi_ci95'))}; n bets={s.get('bets',0)}; q={fmt(s.get('q_value'))}")


def provenance():
    folders=['nba_v2/box','nba_box','nhl_v2/box','nhl_box','nhl_v2/stats','nhl_v2/complete_stats','nfl_v2']
    paths=[]
    for folder in folders:
        pattern='snap_counts_*.csv' if folder=='nfl_v2' else '*.json'
        paths.extend((ROOT/'data/raw'/folder).glob(pattern))
    paths.extend((ROOT/'data/raw').glob('nfl_week_*.csv'))
    paths.append(ROOT/'data/raw/nfl_games.csv')
    records=[(str(p.relative_to(ROOT)),p.stat().st_size,p.stat().st_mtime_ns) for p in sorted(paths)]
    return dict(prereg_sha256=hashlib.sha256((ROOT/'research/projection/PREREG.md').read_bytes()).hexdigest(),raw_files=len(records),raw_metadata_sha256=hashlib.sha256(json.dumps(records).encode()).hexdigest(),code_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(__file__).parent.glob('*.py'))},cache_policy='Raw and contract snapshots persist until explicitly cleared; model source and feature signatures invalidate prediction caches.',network_used=False)


def main():
    p=argparse.ArgumentParser();p.add_argument('--sport',choices=list(MARKETS));args=p.parse_args();start=time.monotonic()
    CACHE.mkdir(parents=True,exist_ok=True);results={}
    for sport in ([args.sport] if args.sport else MARKETS):
        r=evaluate_sport(sport);(CACHE/f'{sport}_results.json').write_text(json.dumps(r,indent=2));results.update(r)
    if args.sport:
        for sport in MARKETS:
            path=CACHE/f'{sport}_results.json'
            if sport!=args.sport and path.exists():results.update(json.loads(path.read_text()))
    results=finalize(results)
    output={'seed':20261021,'bootstrap_reps':5000,'bh_tests':18,'elapsed_seconds':time.monotonic()-start,'markets':results,'provenance':provenance()}
    (ROOT/'data/iteration/projection_v4.json').write_text(json.dumps(output,indent=2,allow_nan=False))
    write(results)
    print(f'Runtime {time.monotonic()-start:.1f}s',flush=True)

if __name__=='__main__':main()
