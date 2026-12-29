"""Read-only real-closing-line diagnostic for the frozen vacated proxy study.
Run python3 -m models.lab.vacated_real. No network or operational-model refits.
"""
import os
os.environ['OMP_NUM_THREADS'] = '2'
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import json
import pickle
import sqlite3
import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import ttest_1samp
from odds_hist.eval import contracts, norm, utc
from odds_hist.models import probability
from models.lab.vacated import ROOT, MARKETS
from models.lab.run import correction, bh

PRA = 'player_points_rebounds_assists'
SPORT = {'nba':'basketball_nba','nfl':'americanfootball_nfl','nhl':'icehockey_nhl'}
PARTS = {'player_points','player_rebounds','player_assists'}


def pra_quotes(db):
    """Sum latest valid P/R/A for the SAME event/player/book; prices unknown.
    Constructing quotes before outcome matching preserves modal strike selection.
    """
    latest={}
    for row in db.execute("SELECT * FROM prop_lines WHERE sport='basketball_nba'"):
        r=dict(row)
        if r['market'] not in PARTS or utc(r['snapshot_ts'])>utc(r['commence_time'])-timedelta(minutes=5):continue
        k=(r['event_id'],norm(r['player']),r['book'],r['market'])
        if k not in latest or utc(r['snapshot_ts'])>utc(latest[k]['snapshot_ts']):latest[k]=r
    groups=defaultdict(dict)
    for (eid,name,book,mk),r in latest.items():groups[(eid,name,book)][mk]=r
    out=[]
    for group in groups.values():
        if set(group)!=PARTS:continue
        values=list(group.values())
        if len({(r['commence_time'],r['home'],r['away']) for r in values})!=1:continue
        r=dict(values[0]);r.update(market=PRA,line=sum(x['line'] for x in values),snapshot_ts=max(x['snapshot_ts'] for x in values),over_price=-110.,under_price=-110.)
        out.append(r)
    return out


def load_contracts(lg):
    filename=ROOT/'data/odds_hist.db'
    with sqlite3.connect(f'file:{filename}?mode=ro',uri=True) as db:
        db.row_factory=sqlite3.Row
        markets=[m for m in MARKETS[lg] if m!=PRA]
        _,modal,coverage=contracts(db,ROOT/'data',SPORT[lg],markets)
        if lg=='nba':
            rows=pra_quotes(db)
            with sqlite3.connect(':memory:') as memory:
                memory.execute('CREATE TABLE prop_lines(sport,event_id,commence_time,home,away,snapshot_ts,book,market,player,line,over_price,under_price)')
                columns=[r[1] for r in memory.execute('pragma table_info(prop_lines)')]
                memory.executemany('INSERT INTO prop_lines VALUES('+','.join('?' for _ in columns)+')',[[r[k] for k in columns] for r in rows])
                _,proxy,pc=contracts(memory,ROOT/'data',SPORT[lg],[PRA])
            for r in proxy:r['proxy']=True;r['market_p']=None
            modal+=proxy;coverage['pra_proxy']=pc
    return modal,coverage


def league(lg):
    sys.path[:0]=[str(ROOT/f'models/v2/{lg}'),str(ROOT/'models/v2/market')]
    from v3_runner import market_frame, folds
    from p0 import Core,NFLCore,ResidualCore
    from models.lab.projection import config
    if lg=='nba':
        import modeling
        modeling.FIXED['pra']=[19.5,29.5,39.5,49.5]
    real,coverage=load_contracts(lg)
    with (ROOT/f'data/vacated_real_{lg}_contracts.pkl').open('wb') as f:pickle.dump((real,coverage),f)
    features=pd.read_pickle(ROOT/f'data/vacated_{lg}_features.pkl')
    df=pd.read_pickle(ROOT/f'models/v2/{lg}/artifacts/p0/features.pkl.gz')
    asof='features_asof' if lg=='nfl' else 'asof'
    if not (df[asof].astype(str)<df.date.astype(str)).all():raise ValueError('Non-prior feature timestamp')
    scored_path=ROOT/f'data/vacated_real_{lg}_scored.pkl'
    if scored_path.exists():
        with scored_path.open('rb') as f:scored=pickle.load(f)
    else:scored=[]
    diagnostics=[]
    for mk,stat in MARKETS[lg].items():
        z=market_frame(df,lg,mk,stat);z['pid']=(z.player_id if lg=='nfl' else z.pid).astype(str);z['gid']=(z.game_id if lg=='nfl' else z.gid).astype(str)
        z=z.merge(features,on=['date','pid','gid'],how='left',validate='many_to_one')
        cols=[c for c in features if c.startswith(('vac_','alloc_','own_'))]+['count','overlap','starter','eb_'+stat]
        z[cols]=z[cols].fillna(0);z['top_out']=z.top_out.fillna(False).astype(bool)
        byid=defaultdict(list)
        for r in real:
            if r['market']==mk:byid[(r['gid'],r['pid'])].append(r)
        completed=[r for r in scored if r['market']==mk]
        if completed and {r['method'] for r in completed}=={'eb','learned'}:
            diagnostics.append(dict(market=mk,matched_modal_contracts=len(byid),overlap_oos=len({(r['gid'],r['pid']) for r in completed})))
            print(lg,mk,'resumed checkpoint',flush=True)
            continue
        n=0
        for hold in [False,True]:
            for fold,tr,va in folds(z,lg,hold):
                if tr.empty or va.empty:continue
                pairs=[(i,r) for i,f in enumerate(va.itertuples()) for r in byid.get((f.gid,f.pid),[])]
                if not pairs:continue
                if not str(tr.date.max())<str(va.date.min()):raise ValueError('Fold leakage')
                cache=ROOT/f'data/vacated_fold_{lg}_{mk}_{fold}.pkl'
                # These are the exact fitted folds used in the original proxy study.
                with cache.open('rb') as f:model,tm,mu=pickle.load(f)
                if len(tm)!=len(tr) or len(mu)!=len(va):raise ValueError('Cached fold does not match panel')
                cfg=config(lg,mk)
                if cfg:
                    cc=cfg['columns'];td,_=correction(tr[cc].to_numpy(float),tr.y.to_numpy()-tm,tr[cc].to_numpy(float));vd,_=correction(tr[cc].to_numpy(float),tr.y.to_numpy()-tm,va[cc].to_numpy(float))
                    tm=np.maximum(.01,tm+td);mu=np.maximum(.01,mu+vd)
                idx=np.array([i for i,_ in pairs]);lines=np.array([r['line'] for _,r in pairs]);pb=probability(model.dist,lines,mu[idx],model.count)
                for method in ['eb','learned']:
                    use=['eb_'+stat] if method=='eb' else cols
                    delta,_=correction(tr[use].to_numpy(float),tr.y.to_numpy()-tm,va[use].to_numpy(float))
                    delta=np.where(va['count'].to_numpy()>0,delta,0);after=np.maximum(.01,mu+delta)
                    pa=probability(model.dist,lines,after[idx],model.count)
                    for (i,r),b,a in zip(pairs,pb,pa):
                        if not np.isclose(float(va.iloc[i].y),r['actual']):raise ValueError('Outcome mismatch')
                        scored.append(dict(r,sport=lg,method=method,pb=float(b),pa=float(a),top=bool(va.iloc[i].top_out),phase='confirmation' if hold else 'discovery',cluster_date=r['date'],feature_date=str(va.iloc[i].date),train_max_date=str(tr.date.max())))
                n+=len(pairs)
        diagnostics.append(dict(market=mk,matched_modal_contracts=len(byid),overlap_oos=n))
        # Checkpoint after every market; never write to the historical DB.
        with (ROOT/f'data/vacated_real_{lg}_scored.pkl').open('wb') as f:pickle.dump(scored,f)
        print(lg,mk,n,flush=True)
    (ROOT/f'data/vacated_real_{lg}_coverage.json').write_text(json.dumps(dict(coverage=coverage,diagnostics=diagnostics),indent=2))


def loss(p,y):
    p=np.clip(np.asarray(p,float),1e-6,1-1e-6);y=np.asarray(y,float)
    return -y*np.log(p)-(1-y)*np.log1p(-p)


def per_row(rows):
    """One-unit model-side bets; fair ROI removes vig, priced ROI keeps it."""
    d=pd.DataFrame(rows); y=d.y.to_numpy(); out={}
    market=np.array([r['market_p'] if r['market_p'] is not None else .5 for r in rows]);known=all(r['market_p'] is not None for r in rows)
    for key in ['pb','pa']:
        p=d[key].to_numpy();side=p>=.5;wins=(side==(y==1)).astype(float)
        price=np.where(side,d.actual_over_decimal,d.actual_under_decimal)
        fair=np.where(side,market,1-market)
        out[key+'_hit']=wins;out[key+'_hit_minus_110_break_even']=wins-110/210;out[key+'_priced_break_even']=1/price;out[key+'_roi110']=wins*(1+100/110)-1;out[key+'_priced_roi']=wins*price-1
        if known:out[key+'_fair_roi']=wins/fair-1
        out[key+'_logloss']=loss(p,y);out[key+'_brier']=(p-y)**2
    if known:
        out['market_logloss']=loss(market,y);out['market_brier']=(market-y)**2
        out['pa_ll_vs_market']=out['market_logloss']-out['pa_logloss']
        out['pb_ll_vs_market']=out['market_logloss']-out['pb_logloss']
    else:
        out['neutral_proxy_logloss']=loss(market,y)
        out['pa_ll_vs_neutral_proxy']=out['neutral_proxy_logloss']-out['pa_logloss']
    out['logloss_lift']=out['pb_logloss']-out['pa_logloss'];out['brier_lift']=out['pb_brier']-out['pa_brier'];out['priced_roi_lift']=out['pa_priced_roi']-out['pb_priced_roi']
    return pd.DataFrame(out,index=d.index).assign(date=d.cluster_date.to_numpy())


def p_greater(values):
    v=np.asarray(values,float)
    if len(v)<2 or not np.isfinite(v).all():return 1.
    if np.std(v)==0:return 0. if v.mean()>0 else 1.
    return float(ttest_1samp(v,0,alternative='greater').pvalue)


def summary(rows):
    if not rows:return dict(n=0,dates=0,confidence='unknown')
    d=per_row(rows);cols=[c for c in d if c!='date'];daily=d.groupby('date')[cols].sum();counts=d.groupby('date').size().to_numpy();sums=daily.to_numpy();rng=np.random.default_rng(20261021)
    means=d[cols].mean();boot=[]
    for _ in range(2000):
        idx=rng.integers(len(daily),size=len(daily));boot.append(sums[idx].sum(axis=0)/counts[idx].sum())
    ci=np.quantile(boot,[.025,.975],axis=0).T
    return dict(n=len(rows),games=len({r['gid'] for r in rows}),dates=len(daily),metrics={k:float(means[k]) for k in cols},ci95={k:v.tolist() for k,v in zip(cols,ci)},p_values={k:p_greater(d.assign(value=d[k]).groupby('date').value.mean()) for k in ['logloss_lift','pa_priced_roi']+(['pa_fair_roi','pa_ll_vs_market'] if 'pa_ll_vs_market' in d else ['pa_ll_vs_neutral_proxy'])},confidence='low')


def pra_pass(subset, confirmation):
    """Conservative retention: positive proxy returns and incremental probability lift.
    Both pooled and later-confirmation subsets must pass; no real PRA odds exist.
    """
    for s in [subset,confirmation]:
        if s.get('n',0)<1:return False
        if s['ci95']['pa_priced_roi'][0]<=0 or s['ci95']['logloss_lift'][0]<=0:return False
        if s.get('q_values',{}).get('pa_priced_roi',1)>.10:return False
    return True


def finish():
    scored=[];coverage={}
    for lg in MARKETS:
        with (ROOT/f'data/vacated_real_{lg}_scored.pkl').open('rb') as f:scored+=pickle.load(f)
        coverage[lg]=json.loads((ROOT/f'data/vacated_real_{lg}_coverage.json').read_text())
    results=[];tests=[]
    for lg,markets in MARKETS.items():
        for mk in markets:
            for method in ['eb','learned']:
                rr=[r for r in scored if r['sport']==lg and r['market']==mk and r['method']==method]
                entry=dict(sport=lg,market=mk,method=method,proxy=mk==PRA,samples={})
                for phase in ['pooled','discovery','confirmation']:
                    for subset in ['all','top_out']:
                        a=[r for r in rr if (phase=='pooled' or r['phase']==phase) and (subset=='all' or r['top'])]
                        s=summary(a);entry['samples'][phase+'_'+subset]=s
                        for test,p in s.get('p_values',{}).items():tests.append((s,test,p))
                results.append(entry)
    # All tested methods/markets/phases/subsets/endpoints enter this added family.
    # Also retain the original lab/vacated hypotheses in the denominator.
    old=json.loads((ROOT/'research/vacated_usage_results.json').read_text())
    prior=json.loads((ROOT/'research/signal_lab_results.json').read_text())['clues']+old['markets']
    qs=bh([r['p_value'] for r in prior]+[p for _,_,p in tests])[len(prior):]
    for (s,test,_),q in zip(tests,qs):s.setdefault('q_values',{})[test]=q
    demotions=[]
    for entry in results:
        original=next(r for r in old['markets'] if r['sport']==entry['sport'] and r['market']==entry['market'] and r['method']==entry['method'])
        entry['synthetic_gate_status']=original.get('synthetic_status',original['status'])
        entry['new_runtime_wiring']=False
        if entry['market']==PRA and entry['method']=='learned':
            entry['retains_live_eligibility']=pra_pass(entry['samples']['pooled_top_out'],entry['samples']['confirmation_top_out'])
            if not entry['retains_live_eligibility']:demotions.append(dict(sport='nba',market=PRA,reason='PRA top-2-out proxy subset does not establish positive -110 ROI and incremental log-loss lift in both pooled and later confirmation date-clustered evidence; research only.'))
        # Single-market real-close evidence is descriptive unless prior gates also pass.
        entry['fdr_surviving_tests']=[dict(sample=sample,endpoint=endpoint,q_value=q) for sample,s in entry['samples'].items() for endpoint,q in s.get('q_values',{}).items() if q<=.10 and s['metrics'].get(endpoint,0)>0]
        entry['fair_roi_survivor']=not entry['proxy'] and any(s.get('q_values',{}).get('pa_fair_roi',1)<=.10 and s['ci95']['pa_fair_roi'][0]>0 for key,s in entry['samples'].items() if key in ('pooled_all','pooled_top_out') and s.get('n',0)>0)
        entry['real_close_survivor']=any(s.get('n',0)>0 and s.get('q_values',{}).get('pa_ll_vs_market',1)<=.1 and s['q_values'].get('pa_priced_roi',1)<=.1 and s['q_values'].get('logloss_lift',1)<=.1 and s['ci95']['pa_priced_roi'][0]>0 and s['ci95']['logloss_lift'][0]>0 for key,s in entry['samples'].items() if key in ('pooled_all','pooled_top_out')) if not entry['proxy'] else False
    notes=[
        'NHL points quotes exist but the original vacated study has no NHL points adjustment; no NHL points candidate is tested or wired here.',
        'REAL pregame closing proxies read only from data/odds_hist.db; no network/API calls. odds_hist.eval.contracts reuses outcomes, alias/event matching, latest valid per-book captures, devig and outcome-independent modal strike selection. Captures must precede recorded start by >=5 minutes. These are captured closing proxies, not guaranteed final executable closes.',
        'One modal contract per player/game/market, not one observation per book. Pushes are excluded by contracts before scoring; an unplayed/DNP outcome is not an under. OOS overlap is restricted to the original vacated lab folds, not newly expanded seasons. Conditional discrete probabilities use odds_hist.models.probability (no-push conditioning); continuous yardage retains the production no-atom approximation. Outcome IDs/values must agree with the prior feature panel.',
        'Production and adjustments reuse the exact cached train-only base folds and train-only ridge correction recipe. Both EB and learned candidates are scored, without fitting to real-line outcomes. Pooled discovery+confirmation is descriptive; later confirmation is also shown. Historical family/feature selection was previously examined; this is not blind prospective evidence.',
        'Model side means over when conditional P(over)>=.5, otherwise under, on every matched nonpush contract, without an edge threshold. Hit rate compares to 52.38095% (-110; approximately 52.4%). Priced ROI is flat one-unit profit at the selected contract book (DraftKings, else alphabetically first); fair/devigged ROI pays 1 / consensus no-vig probability for the selected side, a non-executable vig-free diagnostic. These are distinct from selecting the side by model-minus-market edge.',
        'NBA PRA PROXY: sum latest valid P+R+A closing lines for the same event/player/book, requiring all three components and consistent start/home/away. Pass summed quotes through the same modal/matching helper. No actual PRA over/under prices or market probability exist: -110 assumed both ways; priced ROI here is ASSUMED -110 ROI. Fair ROI and market no-vig log loss/Brier are unavailable. Neutral proxy P(over)=.5 is labeled separately; it is not a real PRA market benchmark. Summed component medians need not be the median of PRA.',
        '2000 deterministic date-cluster bootstrap replicates, pooled-contract weighted means, percentile 95% CIs. Tests use one-sided t tests on equal-weight date mean log-loss lift, adjusted priced and fair ROI >0, and adjusted LL versus market (or neutral proxy). BH q=.10 includes every method/market, pooled/discovery/confirmation, full/top-2 subset, all endpoints (incremental LL, priced ROI, market/neutral LL, and fair ROI where real prices exist), plus prior signal-lab and vacated hypotheses. Correlated repeated diagnostics are counted; no new single-market runtime wiring bypasses existing gates.',
        'PRA retention criterion fixed before this diagnostic: both pooled and later-confirmation top-2-out subsets require positive lower-95%-CI assumed -110 ROI, positive lower-95%-CI production-to-adjustment log-loss lift, and ROI BH q<=.10. Failure demotes all PRA vacated runtime use; EB cannot substitute. Absence is still the original box-score known-pregame PROXY ASSUMPTION, not a verified historical injury announcement. Live-profit confidence unknown.',
    ]
    block=dict(protocol='real closing lines v1',notes=notes,coverage=coverage,results=results,runtime_demotions=demotions,bootstrap_replicates=2000,fdr_tests=len(tests),prior_hypotheses=len(prior),source_db=dict(path='data/odds_hist.db',bytes=(ROOT/'data/odds_hist.db').stat().st_size,mtime_ns=(ROOT/'data/odds_hist.db').stat().st_mtime_ns))
    old['real_closing_lines']=block
    for r in old['markets']:
        if any(r['sport']==d['sport'] and r['market']==d['market'] for d in demotions):
            r['synthetic_status']=r.get('synthetic_status',r['status']);r['status']='research-only; real-close subset gate failed';r['runtime_selected']=False
    policy=dict(blocked_markets=demotions,evidence='research/vacated_usage_results.json#real_closing_lines')
    (ROOT/'models/lab/artifacts/vacated_runtime_policy.json').write_text(json.dumps(policy,indent=2)+'\n')
    for d in demotions:
        path=ROOT/'models/lab/artifacts'/f"vacated_{d['sport']}_{d['market']}.json"
        if path.exists():
            cfg=json.loads(path.read_text());cfg.update(status='research-only',demotion_reason=d['reason']);path.write_text(json.dumps(cfg,indent=2)+'\n')
    (ROOT/'research/vacated_usage_results.json').write_text(json.dumps(old,indent=2,allow_nan=False)+'\n')
    path=ROOT/'research/VACATED_USAGE_RESULTS.md';text=path.read_text().split('\n## Vs real closing lines')[0]
    if demotions:
        text=text.replace('# Vacated usage results\n','# Vacated usage results\n\n**Runtime override from real closes: NBA PRA is research-only; zero live vacated adjustment. The synthetic-stage keep decisions below are historical.**\n',1) if '**Runtime override from real closes:' not in text else text
    text+='\n## Vs real closing lines\n\n'+'\n\n'.join(notes)+'\n\n'
    text+='Runtime decision: '+('; '.join(d['reason'] for d in demotions) or 'PRA retains eligibility under the stated subset gate.')+'\n\n'
    for subset in ['all','top_out']:
        text+=('### Full overlap\n\n' if subset=='all' else '### Top-2 teammate out overlap\n\n')
        text+='| Market / method | N | Hit production → adjusted | Adjusted hit 95% CI | ROI priced production → adjusted | Adjusted priced ROI 95% CI | Fair ROI production → adjusted | LL production → adjusted / market | Brier production → adjusted / market | q priced ROI / fair ROI / vs-market LL |\n|---|---:|---|---|---|---|---|---|---|---|\n'
        for e in results:
            s=e['samples']['pooled_'+subset]
            if not s['n']:text+=f"| {e['sport']}/{e['market']} {e['method']} | 0 | unavailable | — | — | — | — | — | — | — |\n";continue
            m=s['metrics'];c=s['ci95'];q=s['q_values'];pair=lambda key:f"{m['pb_'+key]:.5f} → {m['pa_'+key]:.5f}"
            label=e['sport']+'/'+e['market']+' '+e['method']+(' (PRA proxy; -110 assumed)' if e['proxy'] else '')
            text+=f"| {label} | {s['n']} | {pair('hit')} | {c['pa_hit'][0]:.4f}–{c['pa_hit'][1]:.4f} | {pair('priced_roi')} | {c['pa_priced_roi'][0]:.4f}–{c['pa_priced_roi'][1]:.4f} | "+(pair('fair_roi') if not e['proxy'] else 'unknown')+' | '+pair('logloss')+f" / {m.get('market_logloss','unknown')} | "+pair('brier')+f" / {m.get('market_brier','unknown')} | {q['pa_priced_roi']:.4g} / {q.get('pa_fair_roi','unavailable')} / {q.get('pa_ll_vs_market','unavailable')} |\n"
    text+='\nAll -110 ROIs, before/after CIs, paired lift CIs, benchmark CIs, discovery/confirmation tables and coverage/push exclusions are in the JSON `real_closing_lines` section. Market-versus-adjustment comparisons use the same contracts. Evidence that the market prices absence is assessed by whether adjusted no-vig LL and priced ROI beat that benchmark, not by synthetic hit rate alone.\n'
    text+='\nReal-close FDR survivors (still subject to existing gates; no new wiring): '+(', '.join(e['sport']+'/'+e['market']+' '+e['method'] for e in results if e['real_close_survivor']) or 'none')+'.\n'
    text+='\nFDR-surviving vig-free ROI diagnostics (non-executable; do not imply positive actual-price ROI or better market LL): '+(', '.join(e['sport']+'/'+e['market']+' '+e['method'] for e in results if e['fair_roi_survivor']) or 'none')+'. Sample-specific q-values and CIs are in the JSON.\n'
    singles=[e['samples']['pooled_all'] for e in results if not e['proxy'] and e['samples']['pooled_all']['n']>0]
    if singles and all(s['metrics']['pa_logloss']>s['metrics']['market_logloss'] for s in singles):
        text+='\nOn every full-overlap single-market candidate, adjusted log loss remains worse than the market no-vig benchmark. Incremental improvement over production therefore does not establish an unpriced absence edge; these results are consistent with absence information already being reflected in the close, without proving causal pricing efficiency.\n'
    path.write_text(text)
    print('demotions',demotions,flush=True)


if __name__=='__main__':
    if len(sys.argv)>1:league(sys.argv[1])
    else:
        import subprocess
        for lg in MARKETS:subprocess.run([sys.executable,'-m','models.lab.vacated_real',lg],check=True,cwd=ROOT)
        finish()
