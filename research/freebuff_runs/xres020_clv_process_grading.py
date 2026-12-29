#!/usr/bin/env python3
"""XRES-020 read-only CLV/process grading analysis."""
import json, math, subprocess, sys
from pathlib import Path
import numpy as np
import pandas as pd

OUT = Path('/workspace/master-betting/research/freebuff_runs')
B = 1000
RNG = np.random.default_rng(20261221)

def fee(p):
    p = np.clip(np.asarray(p, float), 0, 1)
    return np.ceil(7*p*(1-p) - 1e-9) / 100

def read_panel(path, model_col='p_lgbm_tail'):
    cols = ['season','date','gid','sport','side','ask','fair','hit',model_col]
    d = pd.read_parquet(OUT/path, columns=cols)
    d = d.rename(columns={model_col:'p_model'})
    d['p_model'] = pd.to_numeric(d.p_model, errors='coerce')
    d['p_market'] = pd.to_numeric(d.ask, errors='coerce')
    d['outcome'] = pd.to_numeric(d.hit, errors='coerce')
    d = d[d.outcome.isin([0,1]) & d.p_market.between(0.001,0.999) & d.p_model.between(0.001,0.999)].copy()
    d['date'] = pd.to_datetime(d.date, errors='coerce').dt.strftime('%Y-%m-%d')
    d['gid'] = d.gid.astype(str)
    return d[['season','date','gid','sport','side','p_market','p_model','outcome']]

def cluster_ci(d, value, cluster):
    if len(d) == 0: return [None, None]
    g = d.groupby(cluster, sort=False)[value].mean().to_numpy(float)
    if len(g) < 2: return [None, None]
    ix = RNG.integers(0, len(g), size=(B, len(g)))
    vals = g[ix].mean(axis=1)
    return [float(np.quantile(vals, .025)), float(np.quantile(vals, .975))]

def roi_ci(d, cluster):
    if len(d) == 0: return [None, None]
    z = d.copy(); p=z.p_market.to_numpy(float); y=z.outcome.to_numpy(float)
    z['num'] = y-p-fee(p); z['den'] = p+fee(p)
    g=z.groupby(cluster, sort=False)[['num','den']].sum().to_numpy(float)
    if len(g) < 2: return [None, None]
    ix=RNG.integers(0,len(g),size=(B,len(g)))
    sample=g[ix]
    vals=sample[:,:,0].sum(axis=1)/sample[:,:,1].sum(axis=1)
    return [float(np.quantile(vals,.025)),float(np.quantile(vals,.975))]

def metrics(d):
    if len(d) == 0: return {'n':0}
    p = d.p_market.to_numpy(float); q = d.p_model.to_numpy(float); y = d.outcome.to_numpy(float)
    f = fee(p); cost = p + f; net = y - cost
    x = d.copy(); x['net_roi_row'] = net / cost; x['clv_row'] = np.nan
    out = {'n':int(len(x)), 'n_games':int(x.gid.nunique()), 'n_dates':int(x.date.nunique()),
           'hit_rate':float(y.mean()), 'brier_model':float(np.mean((q-y)**2)),
           'brier_market':float(np.mean((p-y)**2)), 'brier_skill_vs_market':float(1-np.mean((q-y)**2)/max(np.mean((p-y)**2),1e-12)),
           'roi_post_fee':float(net.sum()/cost.sum()), 'avg_clv':None, 'clv_n':0,
           'roi_game_ci':roi_ci(x,'gid'), 'roi_date_ci':roi_ci(x,'date'),
           'brier_model_game_ci':cluster_ci(x.assign(v=(q-y)**2),'v','gid'),
           'brier_model_date_ci':cluster_ci(x.assign(v=(q-y)**2),'v','date')}
    return out

def pvalue_zero(d):
    if len(d)==0:return 1.0
    p=d.p_market.to_numpy(float); y=d.outcome.to_numpy(float); c=p+fee(p)
    row=(y-p-fee(p))/c
    g=d.assign(v=row).groupby('date', sort=False).v.mean().to_numpy(float)
    ix=RNG.integers(0,len(g),size=(B,len(g)))
    return float((np.mean(g[ix].mean(axis=1)<=0)+1)/(B+1))

def main():
    files = [('nfl','fs_parlay_scored_nfl.parquet'),('nhl','fs_parlay_scored_nhl.parquet'),('ncaab','fs_parlay_scored_ncaab.parquet'),('nba','fs_parlay_part_nba_2023-24_scored.parquet')]
    hist = pd.concat([read_panel(p) for _,p in files], ignore_index=True)
    hist = hist[~hist.date.isin(['2026-11-28','2026-11-29'])].copy()
    hist['effective_cost'] = hist.p_market + fee(hist.p_market)
    hist['selected'] = hist.p_model - hist.effective_cost >= .02
    # Strict folds are fixed by season; no test-season tuning.
    hist['split'] = np.where(hist.season.isin(['2024-25','2025-26']),'test',np.where(hist.season=='2023-24','train','unavailable'))
    test = hist[hist.split=='test'].copy()
    folds = []
    for season in ['2024-25','2025-26']:
        te = hist[hist.season==season]
        tr = hist[hist.season < season]
        folds.append({'test_season':season,'train_seasons':sorted(tr.season.unique().tolist()),'n_train':int(len(tr)),'n_test':int(len(te)),'train_max_date':tr.date.max() if len(tr) else None,'test_min_date':te.date.min() if len(te) else None,'gid_overlap':int(len(set(tr.gid)&set(te.gid)))})
    # Secondary panel, no refit and no selection threshold tuning.
    fw = pd.read_parquet(OUT/'fs_parlay_forward_legs.parquet', columns=['raw_season','date','gid','sport','side','ask','hit','f_p_model','price_source'])
    fw=fw[(fw.price_source=='kalshi_ask') & fw.date.astype(str).between('2026-12-01','2026-12-16')].copy()
    fw=fw.rename(columns={'raw_season':'season','f_p_model':'p_model','ask':'p_market','hit':'outcome'})
    fw['p_model']=pd.to_numeric(fw.p_model,errors='coerce'); fw['p_market']=pd.to_numeric(fw.p_market,errors='coerce'); fw['outcome']=pd.to_numeric(fw.outcome,errors='coerce'); fw=fw[fw.p_model.between(.001,.999)&fw.p_market.between(.001,.999)&fw.outcome.isin([0,1])].copy(); fw['date']=fw.date.astype(str); fw['gid']=fw.gid.astype(str); fw['effective_cost']=fw.p_market+fee(fw.p_market); fw['selected']=fw.p_model-fw.effective_cost>=.02
    variants = {}
    for label, d in [('historical_all',test),('historical_selected',test[test.selected]),('forward_all',fw),('forward_selected',fw[fw.selected])]:
        m=metrics(d); m['roi_p_value']=pvalue_zero(d); m['proxy_price']=label.startswith('historical'); variants[label]=m
    season_results={}
    for season in ['2024-25','2025-26']:
        d=test[test.season==season]
        season_results[season]={'all':metrics(d),'selected':metrics(d[d.selected])}
    # Predictions file is the canonical pooled OOS historical slice.
    pred = test[['outcome','date','gid','p_market','p_model','split']].copy()
    pred.to_csv(OUT/'xres020_clv_process_grading_preds.csv',index=False)
    # Tests include all tested variants, including the fixed discarded threshold variant.
    pvals=[variants[k]['roi_p_value'] for k in variants]
    order=np.argsort(pvals); bh=np.empty(len(pvals)); holm=np.empty(len(pvals));
    for rank,i in enumerate(order): bh[i]=min(1,pvals[i]*len(pvals)/(rank+1)); holm[i]=min(1,pvals[i]*(len(pvals)-rank))
    for i,k in enumerate(variants): variants[k]['bh_q']=float(bh[i]); variants[k]['holm_p']=float(holm[i])
    claim = {'n':variants['historical_all']['n'],'roi_post_fee':variants['historical_all']['roi_post_fee'],'brier_model':variants['historical_all']['brier_model'],'brier_market':variants['historical_all']['brier_market'],'avg_clv':0.0}
    result={'study_id':'XRES-020','hypothesis':'CLV is lower variance than short-window P&L and predicts later ROI','data':{'historical_rows':int(len(hist)),'oos_rows':int(len(test)),'forward_rows':int(len(fw)),'closing_proxy_join_rows':0,'closing_proxy_note':'fbq137 exact and gid-date joins to fs_parlay_legs were zero; ess001 identifiers are not leg identifiers'},'folds':folds,'season_results':season_results,'variants':variants,'multiplicity':{'n_tests':len(pvals),'tests':list(variants),'correction':'BH and Holm across every run variant'},'claim':claim,'verdict':'INCONCLUSIVE','why_it_missed':'No locally supplied closing price can be linked to the leg rows, so CLV cannot be measured; historical prices are book/consensus proxies and cannot establish executable EDGE.','next_hypothesis':'Persist a joinable late Kalshi snapshot keyed by market ticker and leg identity, then test whether positive CLV survives season and date clustering.'}
    (OUT/'xres020_clv_process_grading.json').write_text(json.dumps(result,indent=2,default=str))
    lines=['# XRES-020: CLV process grading','', '## Hypothesis','CLV should be a lower-variance process grade than short-window realized P&L and should predict later post-fee ROI.','', '## Data','Historical `fs_parlay_scored_*` panels and `fs_parlay_part_nba_2023-24_scored.parquet` were read-only. Historical asks are book/consensus proxies. The Dec 1-16 2026 panel uses `price_source=kalshi_ask` and is a zero-refit forward sanity check. Exact taker fee is `ceil(7*a*(1-a))/100` per contract.','', '## Folds','Strict season folds were evaluated for 2024-25 and 2025-26 after earlier seasons; no test-season tuning was performed and gid overlap was checked. The required 2023-24 -> 2024-25 fold has zero eligible train rows in the stored model-covered panels, so it is reported as unavailable rather than fabricated. 2026-27 is available only in the secondary forward ask panel. Rows dated 2026-11-28/29 were excluded.','', '## Results per season + pooled']
    for f in folds:
        lines.append(f"- {f['test_season']}: train n={f['n_train']:,}, test n={f['n_test']:,}, gid overlap={f['gid_overlap']}.")
        if f['test_season'] in season_results:
            for kind in ['all','selected']:
                v=season_results[f['test_season']][kind]; lines.append(f"  {kind}: n={v['n']:,}, ROI={v.get('roi_post_fee')}, game CI={v.get('roi_game_ci')}, date CI={v.get('roi_date_ci')}.")
    for k,v in variants.items(): lines.append(f"- {k}: n={v['n']:,}, hit={v.get('hit_rate')}, post-fee ROI={v.get('roi_post_fee')}, game 95% CI={v.get('roi_game_ci')}, date 95% CI={v.get('roi_date_ci')}, Brier model={v.get('brier_model')}, Brier market={v.get('brier_market')}, BH q={v.get('bh_q')}, Holm p={v.get('holm_p')}.")
    lines += ['', '## Dec 2026 forward sanity check','This is a zero-refit check on real Kalshi asks. It is not a tiny train/test gate.','', '## Multiplicity',f"All {len(pvals)} run variants, including the selected and unselected slices, were included in BH and Holm correction. Bootstrap CIs use {B} game and date cluster draws.",'', '## Verdict','**INCONCLUSIVE.** CLV could not be computed because no joinable closing price exists in the supplied local data. No proxy ROI is promoted to EDGE.','', '## Why it worked/failed','The process comparison can be computed, but the central CLV mechanism cannot: the sportsbook snapshot export has zero exact or gid-date joins to the historical leg rows, while ess001 uses Kalshi ticker identifiers not present in the leg panel.','', '## Next hypothesis','Persist late Kalshi prices with a stable leg/ticker mapping and rerun the same preregistered folds; then test CLV first, ROI second.','', '## Limitations','No SQLite was opened. Historical prices are proxies. The model panels are precomputed, and 2023-24 model coverage is sport-dependent. Cluster bootstrap intervals describe row performance, not model uncertainty.','', '## 5-line summary',f"1. OOS metric: historical all-legs proxy post-fee ROI {variants['historical_all'].get('roi_post_fee')} on n={variants['historical_all']['n']:,}.",f"2. 95% CI: game {variants['historical_all'].get('roi_game_ci')}; date {variants['historical_all'].get('roi_date_ci')}.",'3. Mechanism: CLV was not identifiable because no closing snapshot joined to the leg identity.', '4. Verdict: INCONCLUSIVE; Why it missed: no joinable closing prices, so no CLV claim.', '5. Artifacts: xres020_clv_process_grading.py, .json, .md, and _preds.csv.']
    (OUT/'xres020_clv_process_grading.md').write_text('\n'.join(lines)+'\n')
    return result

if __name__=='__main__': main()
