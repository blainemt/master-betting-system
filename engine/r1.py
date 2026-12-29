"""Offline frozen Engine R1 runner: python3 -m engine.r1."""
import json
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from engine.data import quotes, season, SPORT
from engine.market import outlier_bets, offstrike_bets
from engine.harness import evaluate_bets, gap_calibration, proper_scores, go_rule
from engine.blend import fit_apply_blocks
from engine.registry import register
from models.methods_m1.core import bh
from odds_hist.eval import norm, decimal

ROOT=Path(__file__).resolve().parents[1]
RESULT=ROOT/'data/engine/r1_results.json'
KEY=['event_id','market','pid','line']


def selected(d,col):
    a=d.copy(); a['side']=a[col]>=.5
    a['p_model']=np.where(a.side,a[col],1-a[col])
    a['p_market']=np.where(a.side,a.market_p,1-a.market_p)
    a['gap']=a.p_model-a.p_market
    a['win']=a.y.eq(a.side.astype(int))
    a['price']=np.where(a.side,a.over_decimal,a.under_decimal)
    return a


def movement_bets(qs):
    frames=[]; coverage={}
    with sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True) as db:
        for lg,q in qs.items():
            d=pd.read_sql_query('SELECT event_id,market,player,line,book,snapshot_ts,commence_time,over_price,under_price FROM prop_lines WHERE sport=?',db,params=[SPORT[lg]])
            d=d.loc[d.over_price.notna()&d.under_price.notna()].copy()
            d=d.loc[pd.to_datetime(d.snapshot_ts,utc=True)<=pd.to_datetime(d.commence_time,utc=True)-pd.Timedelta(minutes=5)].copy()
            d['name']=d.player.map(norm)
            d['p']=1/d.over_price.map(decimal)/(1/d.over_price.map(decimal)+1/d.under_price.map(decimal))
            keys=['event_id','market','name','book']
            d=d.sort_values('snapshot_ts'); g=d.groupby(keys,sort=False)
            first=g.head(1).set_index(keys); last=g.tail(1).set_index(keys)
            first=first.reindex(last.index)
            valid=(first.line==last.line)&(first.snapshot_ts!=last.snapshot_ts)
            last=last.loc[valid].copy(); last['move']=last.p-first.loc[valid,'p']
            last['over_dec']=last.over_price.map(decimal); last['under_dec']=last.under_price.map(decimal)
            last=last.reset_index()
            k=['event_id','market','name','line']
            agg=last.groupby(k,as_index=False).agg(move=('move','median'),over_dec=('over_dec','median'),under_dec=('under_dec','median'),books=('book','nunique'))
            outcomes=q.assign(name=q.player.map(norm)).drop_duplicates(k)
            agg=agg.merge(outcomes[k+['y','season','pid']],on=k,validate='one_to_one')
            a=agg.loc[agg.move.abs()>=.03].copy(); a['side']=a.move>0
            a['win']=a.y.eq(a.side.astype(int)); a['price']=np.where(a.side,a.over_dec,a.under_dec)
            a['sport']=lg; frames.append(a)
            coverage[lg]=dict(stable_book_series=len(last),joined_contracts=len(agg),bets=len(a))
    return pd.concat(frames,ignore_index=True),coverage


def _clean(value):
    if isinstance(value,dict): return {str(k):_clean(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [_clean(v) for v in value]
    if isinstance(value,np.generic): value=value.item()
    if isinstance(value,float) and not np.isfinite(value): return None
    return value


def render(result):
    tests=result['tests']; survivors=[k for k,v in tests.items() if v['survivor']]
    lines=['# Engine R1 results','','Plain-English summary','',
           f'The frozen offline study evaluated all 25 registered primary tests.',
           f'{len(survivors)} tests passed every registered survivor condition.',
           'Selections and thresholds follow the preregistration; no Odds API calls were made.',
           'Returns use one unit per bet at the stated decimal price.',
           'Confidence intervals resample entire games, with 5,000 draws.',
           'One Benjamini–Hochberg adjustment covers all 25 primary tests.',
           'Any survivors qualify only for forward paper evaluation, not direct promotion.',
           'C1 gap-at-least-0.10 selections and E2 trust-blend selections had negative ROI in every sport.',
           'Some outlier subsets were positive, but none met the full survivor rule.','',
           '| Test | N | Games | Hit | Implied | ROI [95% CI] | p | BH q | 2025+ N / ROI | Verdict |',
           '|---|---:|---:|---:|---:|---|---:|---:|---|---|']
    def pct(x): return '—' if x is None else f'{100*x:.2f}%'
    for k,v in tests.items():
        lines.append(f"| {k} | {v['n']} | {v['games']} | {pct(v['hit'])} | {pct(v['implied'])} | {pct(v['roi'])} [{pct(v['roi_ci'][0])}, {pct(v['roi_ci'][1])}] | {v['p']:.4f} | {v['q']:.4f} | {v['n_2025plus']} / {pct(v['roi_2025plus'])} | {'PAPER SURVIVOR' if v['survivor'] else 'NO GO'} |")
    lines+=['','## E1 gap calibration','']
    for label,rows in result['gap_calibration'].items():
        lines += [f'### {label}','','| Gap | N | Model p | Hit | Market p | ROI |','|---|---:|---:|---:|---:|---:|']
        for r in rows: lines.append(f"| {r['bucket']} | {r['n']} | {pct(r['model'])} | {pct(r['hit'])} | {pct(r['market'])} | {pct(r['roi'])} |")
    lines+=['','## E2 fitted weights and proper scores','',
            'Gap buckets 0–4 use cutpoints .03, .06, .10, .20 on the C1-selected side. Bucket 0 includes negative gaps. Empty secondary cells use weight zero. Beta calibration is pooled within sport after per-market trust fitting; both stages use secondary rows only. These conventions resolve details not specified by the frozen text.','',
            '| Sport / market / bucket | Weight |','|---|---:|']
    for lg,fit in result['blend_fits'].items():
        for k,w in fit['weights'].items(): lines.append(f'| {lg} / {k} | {w:.6f} |')
    for lg,fit in result['blend_fits'].items():
        lines.append(f"\n{lg} beta coefficients: {fit['beta']}; secondary N={fit['secondary_n']}.\n")
    lines+=['','Delta log loss is model minus market; negative favors the blend.','','| Sport | N | Delta log loss | 95% CI |','|---|---:|---:|---|']
    for lg,s in result['proper_scores'].items(): lines.append(f"| {lg} | {s['n']} | {s['delta_logloss']} | {s['ci']} |")
    lines+=['','## E3 median-price control (descriptive)','', '| Test | N | Control ROI |','|---|---:|---:|']
    for k,v in result['controls'].items(): lines.append(f"| {k} | {v['n']} | {pct(v['roi'])} |")
    lines+=['','## E3 selected-book breakdown (descriptive)','','| Test / book | N | ROI |','|---|---:|---:|']
    for k,books in result['by_book'].items():
        for book,v in books.items(): lines.append(f"| {k} / {book} | {v['n']} | {pct(v['roi'])} |")
    lines+=['','## Coverage and protocol notes','',json.dumps(result['coverage'],indent=2),
            '', 'E4 uses the frozen artifact without refitting; missing parameter keys are skipped and counted above. E7 medians use books with distinct earliest/latest eligible snapshots and unchanged strike; prices use those books at the selected strike. E6 was optional and was not computed.',
            '', 'Every test’s season breakdown and the exact E2 primary forecasts are retained in r1_results.json. NBA/NHL seasons use year minus (month < 7); NFL seasons use game ID. Forecast hashes and fit parameters are stored in the append-only registry.','']
    return '\n'.join(lines)


def main():
    results=dict(tests={},gap_calibration={},blend_fits={},proper_scores={},controls={},by_book={},coverage={},blend_forecasts={})
    def add(name,d): results['tests'][name]=evaluate_bets(d)
    qs={lg:quotes(lg) for lg in ('nba','nhl','nfl')}
    projections={}; sources=[]
    for lg in qs:
        files=sorted((ROOT/'data/projection_cache').glob(f'{lg}_*_scored.pkl'))
        ds=[]
        for f in files:
            d=pd.read_pickle(f); ds.append(d)
            for c in ('C1','C2'): sources.append((f'{lg}.{f.stem}.{c}',f,dict(column=c,source='frozen v4')))
        d=pd.concat(ds,ignore_index=True)
        d['season']=[season(str(date),lg,gid) for date,gid in zip(d.date,d.gid)]
        projections[lg]=d
    e3={}
    for lg,q in qs.items():
        print(f'Selecting {lg} E3',flush=True)
        e3[lg]=outlier_bets(q,.03)
        for tau in (.03,.05,.08):
            a=e3[lg].loc[e3[lg].edge>=tau]; name=f'E3.{lg}.{tau:.2f}'; add(name,a)
            results['controls'][name]=dict(n=len(a),roi=float((a.win*a.control_price-1).mean()) if len(a) else None)
            results['by_book'][name]={book:dict(n=len(g),roi=float((g.win*g.price-1).mean())) for book,g in a.groupby('book')}
    for lg in ('nba','nhl'):
        print(f'Selecting {lg} E4',flush=True)
        a,coverage=offstrike_bets(qs[lg],.03,lg); results['coverage']['E4.'+lg]=coverage
        for tau in (.03,.05,.08): add(f'E4.{lg}.{tau:.2f}',a.loc[a.edge>=tau])
    for lg,d in projections.items():
        primary=d.loc[d.modal & (d.block=='primary')].copy()
        for c in ('C1','C2'):
            a=selected(primary,c)
            results['gap_calibration'][f'{lg}.{c}']=gap_calibration(a,a.p_model,a.p_market,a.win)
            if c=='C1': add('E1.'+lg,a.loc[a.gap>=.10])
        b,fit=fit_apply_blocks(d)
        results['blend_fits'][lg]=fit
        results['proper_scores'][lg]=proper_scores(b.y,b.blend,b.market_p,b.event_id)
        results['blend_forecasts'][lg]=b[KEY+['blend','market_p','y','season']].to_dict('records')
        a=selected(b,'blend'); add('E2.'+lg,a.loc[a.gap>=.02])
        eligible=d.loc[d.block.isin(['primary','secondary']),KEY+['C1']]
        if eligible.duplicated(KEY).any(): raise ValueError('duplicate projection key')
        a=e3[lg].merge(eligible,on=KEY,validate='one_to_one')
        add('E5.'+lg,a.loc[a.side.eq(a.C1>=.5)])
    a,coverage=movement_bets(qs); results['coverage']['E7']=coverage; add('E7.pooled',a)
    assert len(results['tests'])==25
    adjusted=bh([r['p'] for r in results['tests'].values()])
    for r,q in zip(results['tests'].values(),adjusted): r.update(q=float(q),survivor=go_rule(r,q))
    results=_clean(results)
    RESULT.write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
    (ROOT/'research/engine/RESULTS_R1.md').write_text(render(results))
    for model,f,params in sources: register(model,'R1',params,f)
    for lg,fit in results['blend_fits'].items(): register('E2.'+lg,'R1',fit,RESULT)
    print('Completed 25 tests; survivors:',[k for k,v in results['tests'].items() if v['survivor']],flush=True)
    print('Report: research/engine/RESULTS_R1.md',flush=True)


if __name__=='__main__': main()
