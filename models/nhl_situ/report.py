"""Assemble transparent NHL study verdict; never writes production artifacts."""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
from models.nhl_situ import analysis as A
from models.nhl_situ.round2 import OUT


def clean(x):
    if isinstance(x,dict):return {str(k):clean(v) for k,v in x.items()}
    if isinstance(x,list):return [clean(v) for v in x]
    if isinstance(x,(float,np.floating)):return float(x) if math.isfinite(x) else None
    if isinstance(x,np.integer):return int(x)
    return x


def fmt(x):return 'unavailable' if x is None else f'{x:.6f}'


def digest(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def main():
    r=json.loads((OUT/'round1.json').read_text());r2=json.loads((OUT/'round2.json').read_text());scores=json.loads((OUT/'scores.json').read_text());lad=json.loads((OUT/'ladder_scores.json').read_text())
    for mk in ('ML','TOT','PL','SOG','PTS'):
        for model,paper in scores[mk].get('paper',{}).items():
            r['models'][f'C-{mk}-{model.upper()}']['paper']=paper
    tests={**r['tests'],**{k:v for k,v in r['models'].items() if k.startswith('C-')},**r2['factors'],**r2['calibration']}
    ps={k:((v.get('test',v).get('p')) if v.get('test',v).get('p') is not None else 1.) for k,v in tests.items()}
    qs=A.bh(ps)
    survivors=[];research_cal=[]
    for k,v in tests.items():
        v['q']=qs[k];v['GO']=False
        if k in r2['calibration']:
            v['research_survivor']=bool(v.get('metric_gate') and qs[k]<.10)
            v['production_survivor']=False
            v['blocked_by']='No verified matching earlier-only production baseline; C1/C2/Poisson are research models, served replay tests raw family, not incumbent tail calibration. Compare incumbent tail calibration separately before any adoption.'
            if v['research_survivor']:research_cal.append(k)
        elif not k.startswith('C-'):
            pap=v.get('paper') or {};allp=pap.get('all',{});conf=pap.get('y2025',{})
            estimate=(v.get('y2025') or v).get('corr')
            v['original_go_gates']=bool(qs[k]<.10 and estimate is not None and estimate>0 and allp.get('n',0)>=200 and (allp.get('roi_ci') or [-1])[0]>0 and conf.get('roi',-1)>0)
            if v['original_go_gates']:survivors.append(k)
    # A single factor has no calibrated probability mapping; no untested adjustment is shipped.
    d=A.load_props();g=pd.read_pickle(OUT/'games_analysis.pkl')
    inputs={}
    for name in ('nhl_sog_scored.pkl','nhl_points_scored.pkl','nhl_situ/player_feats.pkl','nhl_situ/team_feats.pkl','nhl_situ/prop_prices.pkl'):
        p=OUT.parents[1]/'data/projection_cache'/name;inputs[name]=dict(bytes=p.stat().st_size,sha256=digest(p))
    p=OUT.parents[1]/'data/engine/quotes_nhl.pkl';inputs['quotes_nhl.pkl']=dict(bytes=p.stat().st_size,sha256=digest(p))
    integrity=dict(prop_contracts=len(d),duplicate_contracts=int(d.duplicated(['event_id','market','pid','line']).sum()),missing_median=int(d.market_p.isna().sum()),pushes=int((d.actual==d.line).sum()),projection_asof_violations=int((d['asof'].astype(str)>=d['date'].astype(str)).sum()),median_vs_mean_changed=int((abs(d.market_p-d.mean_book_market_p)>1e-12).sum()),counts=d.groupby(['mkt','season']).size().to_dict())
    result=dict(verdict='NO PRODUCTION SHIP',family_size=len(tests),bh_q=.10,original=r,round2=r2,scores=scores,ladder=lad,tests=tests,research_calibration_survivors=research_cal,factor_profit_gate_survivors=survivors,production_survivors=[],wired_in_changes=[],integrity=integrity,input_fingerprints=inputs,verification=(OUT/'pytest.log').read_text().strip())
    (OUT/'results.json').write_text(json.dumps(clean(result),indent=2,allow_nan=False))
    L=['# NHL factor study results','','**Verdict: NO PRODUCTION SHIP.** No original situational factor or combined model qualifies. SOG research calibration improves; points calibration fails. Production probabilities and list ordering are untouched.','',f'The unified BH family contains {len(tests)} hypotheses at q={result["bh_q"]:.2f}; missing hypotheses remain in the family with p=1. Research calibration survivors: '+(', '.join(research_cal) or 'none')+'. No production survivors.','', '## Data and validity','',f'Cached completed games: {len(g)}; close ML coverage: {int(g.close_p_ml.notna().sum())}. Referee-feature coverage: {r["meta"]["refs_cov"]:.6f}. Prop modal contracts: {len(d)}. Duplicate contracts: {integrity["duplicate_contracts"]}; missing paired-book median: {integrity["missing_median"]}; pushes: {integrity["pushes"]}; projection as-of violations: {integrity["projection_asof_violations"]}. Mean-to-median correction changed {integrity["median_vs_mean_changed"]} prop baselines.','', '| Season start | Games | ML closes | SOG contracts | Points contracts |','|---|---:|---:|---:|---:|']
    for S,n in g.groupby('season'):
        L.append(f'| {S} | {len(n)} | {int(n.close_p_ml.notna().sum())} | {int(((d.mkt=="SOG")&(d.season==S)).sum())} | {int(((d.mkt=="PTS")&(d.season==S)).sum())} |')
    L+=['','Training uses earlier seasons; selection uses season-start 2024; confirmation uses 2025 onward. These seasons were exposed in related prior studies, so this is time-split OOS, not a fresh blind holdout. Cached ESPN closes exclude live providers; prop prices are latest-book pregame closing proxies, not guaranteed executable final closes. Median probabilities use paired-book no-vig values at the exact strike. ROI uses median decimal prices, which are synthetic consensus prices.','', 'Target-game starter, dressed lineup, and referee identities are CTK assumptions read retrospectively. They lack historical publication clocks; historical prop quotes may predate news. All associated tests are conditional research, not deployable historical availability evidence. Missing features are not silently observed zeros; combined models use training-derived imputation. Referee coverage limits that family.','', 'Audit corrections after preliminary outputs: median versus mean market probabilities; paper factors restricted to top signed tercile. Corrections frozen before the final rerun, with no outcome-driven alternative selected. Pre-execution corrections: restore P15; empirical null-centered bootstrap tails; confirmatory primary p-values; remove shootout-only added goal for regulation modeling. `opp_ewm10` was mislabelled opponent allowance and both hypotheses are unavailable, retained at p=1. Full history is in PREREG_R2.md.','', 'Goals prices, timestamped GSAx, confirmed same-day PP1/line promotions, and real historical alt prices are unavailable. Lagged PP share is a role proxy. Individual Corsi/Fenwick, shot-rate and line-overlap extensions remain in the separate shot-rate research scope specified by FEATURES.md; no claim those tests were run here.','', '## Proper scores on identical confirmatory rows','', '| Market | Candidate | N | Brier | Log loss | ECE |','|---|---|---:|---:|---:|---:|']
    for mk,z in scores.items():
        if mk=='dispersion_training':continue
        for model,m in z['confirmation2025plus'].items():L.append(f'| {mk} | {model} | {m["n"]} | {fmt(m.get("brier"))} | {fmt(m.get("logloss"))} | {fmt(m.get("ece"))} |')
    L+=['','Smaller is better. Combined feature models fail the proper-score gates; no probability mapping is fitted or shipped from single-factor association. Selection scores and every reliability cell are in results.json.','', '## Factor tests and paper gates','', '| Test | Market | Selection corr | Confirm N | Confirm corr | p | BH q | Paper N | ROI | ROI CI | Confirm ROI | GO |','|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|']
    for k,v in {**r['tests'],**r2['factors']}.items():
        c=v.get('y2025') or v;a=(v.get('paper') or {}).get('all',{});b=(v.get('paper') or {}).get('y2025',{});ci=a.get('roi_ci');cs='unavailable' if not ci else '['+', '.join(fmt(x) for x in ci)+']'
        L.append(f'| {k} | {v.get("market")} | {fmt(v.get("selection2024",{}).get("corr"))} | {c.get("n",0)} | {fmt(c.get("corr"))} | {fmt(v.get("p"))} | {fmt(v["q"])} | {a.get("n",0)} | {fmt(a.get("roi"))} | {cs} | {fmt(b.get("roi"))} | no |')
    L+=['','No factor passes the original combined significance/profit gates. Positive descriptive associations are not probability adjustments. Open-to-close associations and gap buckets are in results.json.','', '## Combined confirmatory tests','', '| Test | N | Market minus model log loss | CI | Market minus model Brier | BH q |','|---|---:|---:|---|---:|---:|']
    for k,v in r['models'].items():
        if not k.startswith('C-'):continue
        t=v['test'];L.append(f'| {k} | {t["n"]} | {fmt(t.get("dll"))} | {t.get("dll_ci")} | {fmt(t.get("dbrier"))} | {fmt(v["q"])} |')
    L+=['','## Probability calibration','', '| Baseline | Fit N | Confirm N | Method | Raw Brier | Cal Brier | Raw LL | Cal LL | Raw ECE | Cal ECE | BH q | Research pass |','|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|']
    for k,v in r2['calibration'].items():
        if 'raw' not in v:L.append(f'| {k} | unavailable | | | | | | | | | | no |');continue
        a=v['raw'];b=v['calibrated'];L.append(f'| {k} | {v["train_n"]} | {a["n"]} | {v["kind"]} | {fmt(a["brier"])} | {fmt(b["brier"])} | {fmt(a["logloss"])} | {fmt(b["logloss"])} | {fmt(a["ece"])} | {fmt(b["ece"])} | {fmt(v["q"])} | {v["research_survivor"]} |')
    L+=['','C1 is cached NB research projection; C2 is cached market-anchored research projection. Neither is relabelled as the production Model %. Served replay uses retained fold-fitted v3 probability arrays at exact saved fixed strikes, joined to real modal contracts. Final-bundle distribution parameters were found to include confirmatory dates, so the preliminary mean-based replay was discarded. No interpolation or final parameters enter the reported replay. This tests the raw production family, not improvement over the current incumbent tail calibration. It covers only seasons and strikes present in those OOF arrays, narrower than the projection cache. Production also has a separate `engine.tail_runtime` calibrator; the assumption that points is necessarily raw today is unsafe. No existing tail-calibration artifact was changed.','', '## Alt-ladder audit','',f'Training-only dispersion: {fmt(lad["dispersion_training"]["estimate"])}; cluster-bootstrap CI {lad["dispersion_training"]["ci"]}; supports NB: {lad["dispersion_training"]["supports_nb"]}. MA-NB is not evaluated because the training dispersion gate fails.','', '| Model | Period | Games | Pooled legs | Brier | LL | High-confidence N | Predicted | Realized |','|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for name,periods in lad['models'].items():
        for period,z in periods.items():
            m=z['pooled'];hi=z['ge80'];L.append(f'| {name} | {period} | {z["games"]} | {m["n"]} | {fmt(m["brier"])} | {fmt(m["logloss"])} | {hi["n"]} | {fmt(hi["pred"])} | {fmt(hi["hit"])} |')
    L+=['','Pooled thresholds overlap and are dependent; they are descriptive, not an independent-bet sample. Per-threshold Brier, log loss and reliability with N are in ladder_scores.json and results.json. No historical alt-price ROI or deployment claim is possible.','', '## Reliability: all confirmatory model probabilities','', '| Market | Model | Bucket | N | Mean prediction | Hit rate |','|---|---|---|---:|---:|---:|']
    for mk,z in scores.items():
        if mk=='dispersion_training':continue
        for model,m in z['confirmation2025plus'].items():
            for b in m['bins']:L.append(f'| {mk} | {model} | {b["lo"]:.1f}–{b["hi"]:.1f} | {b["n"]} | {fmt(b["pred"])} | {fmt(b["hit"])} |')
    L+=['','## Calibration reliability','', '| Baseline | Version | Bucket | N | Mean prediction | Hit rate |','|---|---|---|---:|---:|---:|']
    for name,z in r2['calibration'].items():
        for kind in ('raw','calibrated'):
            for b in z.get(kind,{}).get('bins',[]):L.append(f'| {name} | {kind} | {b["lo"]:.1f}–{b["hi"]:.1f} | {b["n"]} | {fmt(b["pred"])} | {fmt(b["hit"])} |')
    L+=['','## Verification and changes','',result['verification'],'','Research code and reports only in `models/nhl_situ/` and `research/nhl_factors/`. No production wiring, shared negative-results edit, paid API calls, order requests, commits, or process restarts. The pre-existing fetch.py edit is preserved and its fetcher was never run. Reproduce with the modules `run`, `round2`, `score_audit`, `paper_audit`, `ladder_audit`, then `report`, using OPENBLAS_NUM_THREADS=1 and OMP_NUM_THREADS=1. Input fingerprints are recorded in results.json. Negative findings are recorded here because the shared research/NEGATIVE_RESULTS.md is outside this worker’s assigned ownership.']
    (OUT/'RESULTS.md').write_text('\n'.join(L)+'\n')
    print(json.dumps(dict(family=len(tests),factor_survivors=survivors,research_calibration_survivors=research_cal,integrity=clean(integrity)),indent=2))

if __name__=='__main__':main()
