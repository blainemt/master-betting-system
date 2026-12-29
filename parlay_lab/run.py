"""Run the offline frozen study: python3 -m parlay_lab.run."""
import json,time,hashlib
import numpy as np
import pandas as pd
from .data import ROOT,CACHE,load_contracts,main_legs,alt_legs
from .calib import walk_forward,buckets,inference,loss,topk,fit,bh
from .dependence import pairs,estimate,loglik,rho_mle
from .tickets import simulate

def save(path,obj):
    path.write_text(json.dumps(obj,indent=2,default=lambda x:x.item() if isinstance(x,np.generic) else str(x),allow_nan=False))

def cached(name,fn):
    path=CACHE/(name+'.pkl')
    if path.exists():return pd.read_pickle(path)
    value=fn();pd.to_pickle(value,path);return value

def main():
    started=time.time();CACHE.mkdir(exist_ok=True);(CACHE/'.gitignore').write_text('*\n')
    fingerprint=hashlib.sha256()
    for path in sorted((ROOT/'parlay_lab').glob('*.py')):fingerprint.update(path.read_bytes())
    for path in sorted((ROOT/'data/projection_cache').glob('*.pkl')):fingerprint.update(f'{path.name}:{path.stat().st_size}:{path.stat().st_mtime_ns}'.encode())
    for path in [ROOT/'data/raw/nfl_games.csv',ROOT/'data/dabble_payouts.json',ROOT/'data/correlations.json'] :fingerprint.update(path.read_bytes())
    version=fingerprint.hexdigest();manifest=CACHE/'manifest.json'
    if manifest.exists() and json.loads(manifest.read_text())['fingerprint']!=version:
        for path in CACHE.glob('*.pkl'):path.unlink()
    save(manifest,dict(fingerprint=version,prereg_sha256=hashlib.sha256((ROOT/'research/parlays/PREREG.md').read_bytes()).hexdigest()))
    d,notes=load_contracts();print('Contracts',len(d),flush=True)
    alt,disp=cached('alt',lambda:alt_legs(d));strict_alt,_=cached('strict_alt',lambda:alt_legs(d,True))
    legs=pd.concat([main_legs(d),alt],ignore_index=True);print('Legs',len(legs),flush=True)
    wf=cached('wf',lambda:walk_forward(legs));strict=cached('strict',lambda:walk_forward(pd.concat([main_legs(d),strict_alt],ignore_index=True),strict=True))
    c2=cached('c2',lambda:walk_forward(main_legs(d),source='c2'));c2_strict=cached('c2_strict',lambda:walk_forward(main_legs(d),source='c2',strict=True))
    results={'assumptions':notes,'data':{'contracts':len(d),'legs':len(legs),'season_counts':d.groupby(['sport','season']).size().astype(int).to_dict().__str__()},'dispersion':disp};tests=[]
    print('H1',flush=True)
    results['H1_buckets']=[]
    for label,frame in [('all',wf),('2025+',wf[wf.season>=2025])]:
        for kind,source,x in [('MAIN','p',frame[frame.kind=='MAIN']),('ALT','p',frame[frame.kind=='ALT']),('C2','c2',frame[frame.kind=='MAIN'])]:
            rows=buckets(x,source)
            for r in rows:r.update(period=label,universe=kind)
            results['H1_buckets'].extend(rows)
    scores=[];gates={}
    for variant,frame,source in [('monthly',wf[wf.kind=='MAIN'],'p'),('monthly_ALT',wf[wf.kind=='ALT'],'p'),('strict',strict[strict.kind=='MAIN'],'p'),('strict_ALT',strict[strict.kind=='ALT'],'p'),('C2',c2,'c2'),('C2_strict',c2_strict,'c2')]:
        for period,g in [('all',frame),('2025+',frame[frame.season>=2025])]:
            for sport,x in [('pooled',g)]+list(g.groupby('sport')):
                for method in ['platt','isotonic']:
                    z=x.dropna(subset=[method,source]);r=dict(variant=variant,period=period,sport=sport,method=method)
                    for metric in ['brier','logloss']:
                        delta=loss(z[method],z.y,metric)-loss(z[source],z.y,metric);r[metric]=inference(delta,z.slate)
                        r[metric]['raw']=float(loss(z[source],z.y,metric).mean()) if len(z) else None;r[metric]['recal']=float(loss(z[method],z.y,metric).mean()) if len(z) else None
                    r['topk']={}
                    for k in [10,12,16]:
                        a=topk(z,source,k);b=topk(z,method,k);m=a.merge(b,on='slate');r['topk'][str(k)]=inference(m.hit_y-m.hit_x,m.slate)
                    ci=r['brier']['ci'];gate=ci[1] is not None and ci[1]<0 and all(v['roi'] is not None and v['roi']>=-.01 for v in r['topk'].values());r['point_gate']=gate
                    if period=='2025+' and variant in ['monthly','monthly_ALT','C2']:
                        ident=f'H1:{sport}:{method}' if variant=='monthly' else f'H1:{variant}:{sport}:{method}';p=inference(-(loss(z[method],z.y,'brier')-loss(z[source],z.y,'brier')),z.slate)['p'];tests.append(dict(id=ident,p=min(1,p)));
                        if variant=='monthly':gates[(sport,method)]=r
                    scores.append(r)
    results['H1_scores']=scores
    ece=pd.DataFrame(results['H1_buckets']);results['ECE']=ece.groupby(['period','universe','scope','key'],observed=True).ece_component.sum().reset_index().to_dict('records')
    print('H2',flush=True);h2=[]
    heavy=wf[wf.p>=.714].copy();heavy['band']=pd.cut(heavy.p,[.714,.8,.9,1.00001],right=False)
    for period,frame in [('all',heavy),('2025+',heavy[heavy.season>=2025])]:
        for key,x in frame.groupby(['sport','market','kind','side','band'],observed=True):
            r=dict(zip(['sport','market','kind','side','band'],map(str,key)));r['period']=period;r['edge']=inference(x.y-x.p,x.game);r['returns']={}
            for hold in ([0.] if key[2]=='MAIN' else [.045,.08]):
                dec=x.decimal if key[2]=='MAIN' else (1-hold)/x.p;r['returns'][str(hold)]=inference(x.y*dec-1,x.game)
            ident='H2:'+':'.join(map(str,key))+':'+period;r['id']=ident;tests.append(dict(id=ident,p=r['edge']['p']));h2.append(r)
    results['H2']=h2
    print('H3 pairs',flush=True);pair=cached('pairs',lambda:pairs(wf));h3=[];rho_by_season={};artifact={};app=json.loads((ROOT/'data/correlations.json').read_text())
    mapping={'SP':'same_player','TM-S':'teammates_same_stat','OP-S':'opponents_same_stat'}
    for (sport,typ),g in pair.groupby(['sport','type']):
        print('rho',sport,typ,len(g),flush=True)
        allfit=estimate(g);artifact.setdefault(sport,{})[typ]=allfit
        for season in sorted(wf[wf.sport==sport].season.unique()):
            tr=g[g.season<season]
            if len(tr):rho_by_season.setdefault((sport,int(season)),{})[typ]=rho_mle(*[tr[c].to_numpy() for c in ['p','q','y','z']])
        train=g[g.season<2025];val=g[g.season>=2025]
        if len(train):
            r=estimate(train);r.update(sport=sport,type=typ,period='pre2025',app=app.get('leagues',{}).get(sport,{}).get(mapping.get(typ,''),{}).get('outcome'))
            if len(val):r['validation_gain']=inference(loglik(*[val[c].to_numpy() for c in ['p','q','y','z']],r['rho'])-loglik(*[val[c].to_numpy() for c in ['p','q','y','z']],0),val.game)
            r['id']=f'H3:{sport}:{typ}';tests.append(dict(id=r['id'],p=r['p']));h3.append(r)
        if len(val):
            r=estimate(val);r.update(sport=sport,type=typ,period='2025+ descriptive');h3.append(r)
    results['H3']=h3
    from .report import ladder_diagnostics
    results['LAD']=ladder_diagnostics(wf)
    save(ROOT/'data/parlay_corr_v1.json',dict(version='parlay_corr_v1',through='2026-10-20',leagues=artifact))
    print('H4 tickets',flush=True);from importlib import reload;from . import tickets as ticket_module;reload(ticket_module);tickets=cached('tickets',lambda:ticket_module.simulate(wf,rho_by_season));h4=[]
    for period,frame in [('all',tickets),('2025+',tickets[tickets.season>=2025])]:
        for key,x in frame.groupby(['rule','size','pricing']):
            r=dict(rule=key[0],size=int(key[1]),pricing=key[2],period=period,tickets=len(x),hits=int(x.hit.sum()),hit_rate=float(x.hit.mean()),pred_independent=float(x.independent.sum()),pred_copula=float(x.copula.sum()),median_ratio=float((x.copula/x.independent).median()),roi=inference(x.roi,x.slate))
            for prob in ['independent','copula']:
                # Cluster ratio bootstrap, preserving predictions and realized outcomes.
                grouped=x.groupby('slate')[['hit',prob]].sum();a=grouped.hit.to_numpy();b=grouped[prob].to_numpy();rng=np.random.default_rng(20261021);rat=[]
                for start in range(0,9999,128):
                    ix=rng.integers(len(a),size=(min(128,9999-start),len(a)));den=b[ix].sum(1);rat.extend(np.divide(a[ix].sum(1),den,out=np.zeros(len(ix)),where=den>0))
                r[prob+'_calibration']=dict(ratio=float(a.sum()/b.sum()) if b.sum()>0 else None,ci=np.quantile(rat,[.025,.975]).tolist())
            if 'hedge_ev' in x and x.hedge_ev.notna().any():r['hedge_ev']=float(x.hedge_ev.mean());r['hedge_roi']=inference(x.hedge_roi.dropna(),x.loc[x.hedge_roi.notna(),'slate'])
            r['id']=f'H4:{key}:{period}';tests.append(dict(id=r['id'],p=r['roi']['p']));h4.append(r)
    results['H4']=h4;results['ticket_diagnostics']=dict(psd_adjusted=int(tickets.psd_adjusted.sum()),zero_mc_joint=int((tickets.copula==0).sum()),rho_source='strictly earlier seasons, independence if none')
    qs=bh([t['p'] for t in tests]);qmap={t['id']:q for t,q in zip(tests,qs)};results['tests']=[dict(t,q=q) for t,q in zip(tests,qs)];results['survivors']=[t['id'] for t,q in zip(tests,qs) if q<=.10]
    markets={}
    for (sport,market),x in wf.groupby(['sport','market']):
        x=x[x.kind=='MAIN'];m=fit(x.p,x.y);gate=gates.get((sport,'platt'),{});m=m or {};passing=[method for method in ['platt','isotonic'] if gates.get((sport,method),{}).get('point_gate',False) and qmap.get(f'H1:{sport}:{method}',1)<=.1];m.update(version='parlay_calib_v1',source='MAIN market_p(side)',gate_passed=bool(passing),selected_method=min(passing,key=lambda method:gates[(sport,method)]['brier']['roi']) if passing else 'raw');markets[sport+':'+market]=m
    save(ROOT/'data/parlay_calib_v1.json',dict(version='parlay_calib_v1',through='2026-10-20',markets=markets))
    assumptions=[
      '2025+ was touched by earlier projection research and is not blind. No app code was changed.',
      'Dates in cached panels are treated as local game dates. NFL weeks use the earliest game date in the full raw panel as the block cutoff.',
      'Cold-start rows without 30 earlier observations have no recalibration and are excluded from calibrated comparisons and tickets; pooled fallback spans sports/markets/kinds when a cell has fewer than 500 training rows.',
      'ALT ladder steps continue until support/probability exclusion (maximum 100 steps). Yards use generalized empirical quantiles; atoms prevent exact probability matching. Count alpha uses profiled market-anchored NB likelihood.',
      'ALT prices, 25% SGP hold, Dabble line availability, and Kalshi asks/fees are ASSUMED. Kalshi ALT probability uses D-MKT as a proxy for unavailable market quote.',
      'C3 greedily maximizes a full Gaussian joint probability estimate over all eligible candidates using Genz sequential integration (256 common random draws); final correlated probabilities use 20000 Gaussian simulations, while independent tickets and miss distributions are exact. Eigenvalue clipping repairs non-PSD matrices. Zero MC joint estimates remain zero in probability summaries; SGP prices use a 1/20000 floor.',
      'Daily slates pool NBA and NHL by local date; NFL slates are season-week. Cross-sport latent correlations default to zero because the preregistered dependence cells are sport-specific. Two independent worker processes preserve ordered, seeded slate simulation. Disjointness excludes repeated leg rows within each rule/slate/size/pricing; player-market uniqueness applies within tickets. Dabble has separate MAIN-only one-player pools.',
      'XG pairs are sampled (seed 20261021, cap 200000 per sport); XG rho/lift intervals resample game nodes and weight pairs by both endpoint multiplicities (a two-way game bootstrap).',
      'Rho CIs use 999 game-cluster profile-grid bootstrap replicates; all other intervals use 9999. Rho grid -0.5 to 0.9 with .01 spacing and continuous point refinement; four-node Gaussian quadrature integrates adjacent grid intervals. Top-k ties follow cached input order.',
      'GT uses cached data/raw/nfl_games.csv nflverse close total_line, final scores, and independently devigged over_odds/under_odds; total pushes excluded. Its total marginal is Platt-calibrated weekly on strictly earlier cached games from 2020 onward (all evaluated blocks have at least 500 earlier total observations). LAD is descriptive nested-threshold dependence (mechanical near-one), not a fitted confirmatory test.',
      'H3 and H4 use Platt probabilities fixed in advance of outcome comparison; isotonic is a calibration sensitivity analysis. C2 is a supplied upstream walk-forward forecast; its upstream fitting is not rerun. Strict variant rebuilds D-MKT and recalibrators using earlier seasons.',
      'H1 gate p values are one-sided centered bootstrap tests; adoption additionally requires the preregistered CI and all top-k point constraints and global BH q<=.10. H2 claims also require positive executable ROI lower CI for MAIN.',
      'Underpowered means fewer than 30 games for legs/pairs; tickets report slate cluster counts (rare-event evidence remains weak). All confirmatory tests, including both all-data and 2025+ H2/H4 cells, share one BH family.'
    ];results['assumptions']+=assumptions;results['runtime_seconds']=time.time()-started
    save(ROOT/'research/parlays/results.json',results)
    lines=['# Parlay lab R1 results','',f'Contracts: {len(d):,}; MAIN + derived ALT legs: {len(legs):,}. Runtime: {results["runtime_seconds"]/60:.1f} min. Full breakdowns and CIs: results.json.','', '## H1 calibration','', '| period | universe | sport | bucket | N | mean p | hit | hit − p [95% CI] |','|---|---|---|---|---:|---:|---:|---|']
    for r in results['H1_buckets']:
        if r['scope'] in ['pooled','sport'] and r['mean_p']>=.70:lines.append(f"|{r['period']}|{r['universe']}|{r['key']}|{r['bucket']}|{r['n']}|{r['mean_p']:.3f}|{r['hit']:.3f}|{fmt(r)}|")
    lines+=['','## Recalibration','', '| variant / period / sport / method | ΔBrier [CI] | ΔLogLoss [CI] | Δtop10 / 12 / 16 | adoption |','|---|---|---|---|---|']
    for r in scores:
        if r['sport']=='pooled' or (r['period']=='2025+' and r['variant']=='monthly'):
            gate=r['point_gate'] and qmap.get(f"H1:{r['sport']}:{r['method']}",1)<=.1
            lines.append(f"|{r['variant']} / {r['period']} / {r['sport']} / {r['method']}|{fmt(r['brier'])}|{fmt(r['logloss'])}|{' / '.join(str(round(v['roi'],4)) if v['roi'] is not None else 'NA' for v in r['topk'].values())}|{'PASS' if gate and r['period']=='2025+' and r['variant']=='monthly' else 'NO ADOPTION'}|")
    lines+=['','## H2 heavy juice (largest 24 cells; all cells in JSON)','', '| cell / period | N / games | hit − implied [CI] | ROI [CI] | verdict |','|---|---|---|---|---|']
    for r in sorted(h2,key=lambda r:r['edge']['n'],reverse=True)[:24]:
        ret=next(iter(r['returns'].values()));claim=qmap[r['id']]<=.1 and (r['kind']!='MAIN' or ret['ci'][0]>0)
        lines.append(f"|{r['sport']} {r['market']} {r['kind']} {r['side']} {r['band']} / {r['period']}|{r['edge']['n']} / {r['edge']['clusters']}|{fmt(r['edge'])}|{fmt(ret)}|{'positive' if claim else 'no positive claim'}|")
    lines+=['','## H3 dependence','', '| sport / pair / period | pairs / games | rho [CI] | lift [CI] | app binary rho |','|---|---|---|---|---|---|']
    for r in h3:lines.append(f"|{r['sport']} / {r['type']} / {r['period']}|{r['n']} / {r['games']}{' UNDERPOWERED' if r['underpowered'] else ''}|{r['rho']:.3f} {np.round(r['ci'],3).tolist()}|{r['lift']:.3f} {np.round(r['lift_ci'],3).tolist()}|{r.get('app')}|")
    lines+=['','Validation log-likelihood gains vs rho=0 (2025+, game-cluster CI):','']
    for r in h3:
        if 'validation_gain' in r:lines.append(f"- {r['sport']} {r['type']}: {fmt(r['validation_gain'])}")
    lines+=['','LAD adjacent ALT thresholds are mechanically nested; descriptive lift and counts are in JSON. GT uses cached nflverse totals and closing over/under odds.','']
    lines+=['','## H4 tickets' ,'', '| period / rule / size / pricing | tickets | realized / predicted indep / copula hits | hit rate | ROI [CI] | median copula / indep | realized / copula prediction [CI] |','|---|---|---:|---:|---|---:|---|']
    for r in h4:lines.append(f"|{r['period']} / {r['rule']} / {r['size']} / {r['pricing']}|{r['tickets']}|{r['hits']} / {r['pred_independent']:.2f} / {r['pred_copula']:.2f}|{r['hit_rate']:.4f}|{fmt(r['roi'])}|{r['median_ratio']:.3f}|{r['copula_calibration']}|")
    lines+=['','Ticket calibration ratios (slate-cluster CIs) are in JSON. Zero joint Monte Carlo counts and PSD adjustments: '+str(results['ticket_diagnostics']), '', '16-leg P2 hedge-table secondary EV / realized ROI:', '']
    for r in h4:
        if 'hedge_ev' in r:lines.append(f"- {r['period']} {r['rule']}: EV {r['hedge_ev']:.4f}; ROI {fmt(r['hedge_roi'])}")
    lines+=['','## Statistical tests surviving global FDR q=.10 (additional gate criteria still apply)','']+[f'- {s}' for s in results['survivors']]+['','## ASSUMPTIONS','']+['- '+s for s in results['assumptions']]
    (ROOT/'research/parlays/RESULTS.md').write_text('\n'.join(lines)+'\n');from .report import write_report;write_report(results);print('DONE',len(tickets),'ticket pricing records;',len(results['survivors']),'FDR survivors',flush=True)

def fmt(r):
    return 'NA' if r['roi'] is None else f"{r['roi']:.4f} [{r['ci'][0]:.4f}, {r['ci'][1]:.4f}]"+(' UNDERPOWERED' if r.get('underpowered') else '')

if __name__=='__main__':main()
