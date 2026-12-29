"""Market-offset walk-forward and game-clustered early-line diagnostics.
Run per sport in subprocesses: legacy production pickle module names collide.
"""
import argparse
import json
import math
import os
import sqlite3
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from .pull import data_dir, database
from .eval import ROOT, SPORTS, STATS, contracts, utc, decimal, devig
from .edge_pull import SPECS, RUN_SET
from .report import bh

FEATURES={
 'nba':['min_mean3','min_mean10','starter_rate','usage_share25','rest_days','back_to_back','team_games_since_seen','prior_vacated_minutes','prior_vacated_usage'],
 'nfl':['snap3','snap8','target_share3','target_share8','rest','home'],
 'nhl':['toi_3','toi_10','pp_3','pp_10','team_rest','team_b2b','opp_rest','opp_b2b']}


def snapshot_db(source,root,sport,timing):
    """One synchronized snapshot per event; never blend books across horizons."""
    db=database(root,':memory:')
    rows=source.execute('SELECT * FROM prop_lines WHERE sport=?',(sport,)).fetchall()
    times=defaultdict(set)
    for r in rows:
        lead=(utc(r[2])-utc(r[5])).total_seconds()/3600
        if timing=='close' and 1/12<=lead<=2:times[r[1]].add((r[5],lead))
        elif timing=='t6' and 5.5<=lead<=7:times[r[1]].add((r[5],lead))
        elif timing=='t24_open' and 11.9<=lead<=25:times[r[1]].add((r[5],lead))
    selected={eid:(min(v,key=lambda x:x[1]) if timing=='close' else max(v,key=lambda x:x[1]))[0] for eid,v in times.items()}
    db.executemany('INSERT OR IGNORE INTO prop_lines VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',[tuple(r) for r in rows if selected.get(r[1])==r[5]])
    db.commit()
    return db


def attach_features(lg,rows):
    import numpy as np
    import pandas as pd
    d=pd.read_pickle(ROOT/f'models/v2/{lg}/artifacts/p0/features.pkl.gz')
    stamp='features_asof' if lg=='nfl' else 'asof'
    if not (d[stamp].astype(str)<d.date.astype(str)).all():raise ValueError('Non-prior feature panel')
    if lg=='nba':
        # Prior-game DNP inference is observable after that game, with a 48h buffer.
        # It is a persistence proxy, never the target game's absence membership.
        history=d.groupby(['team','date'])[['missing_minutes','missing_usage']].mean().reset_index()
        history['observed']=pd.to_datetime(history.date)
        d['prior_vacated_minutes']=0.;d['prior_vacated_usage']=0.
        for team,idx in d.groupby('team').groups.items():
            h=history[history.team==team].sort_values('observed')
            q=pd.DataFrame({'cutoff':pd.to_datetime(d.loc[idx,'date'])-pd.Timedelta(days=2),'original':idx}).sort_values('cutoff')
            joined=pd.merge_asof(q,h,left_on='cutoff',right_on='observed',direction='backward')
            for source,target in [('missing_minutes','prior_vacated_minutes'),('missing_usage','prior_vacated_usage')]:
                d.loc[joined.original,target]=joined[source].fillna(0).values
    gid,pid=('game_id','player_id') if lg=='nfl' else ('gid','pid')
    d[gid]=d[gid].astype(str);d[pid]=d[pid].astype(str)
    keys=[gid,pid]+(['market'] if lg=='nfl' else [])
    d=d.set_index(keys)
    for r in rows:
        key=(r['gid'],r['pid'])+((r['market'],) if lg=='nfl' else ())
        if key not in d.index:continue
        f=d.loc[key]
        if isinstance(f,pd.DataFrame):raise ValueError('Duplicate feature identity')
        quote_day=min(q['snapshot_ts'][:10] for q in r['quotes'])
        # A daily asof cannot prove availability within that day. Require an
        # entire earlier UTC day, especially for T24 and back-to-back games.
        if str(f[stamp])[:10]>=quote_day:continue
        x=np.asarray([f[c] for c in FEATURES[lg]],float)
        if not np.isfinite(x).all():continue
        r['x']=x.tolist();r['feature_date']=str(f.date)
    # missing_minutes/missing_usage are deliberately excluded: no announcement-time proof.


def fit_residual(x,y,p,v,q,penalty=20.):
    """Fixed-strength ridge logistic residual with a frozen unit market-logit offset."""
    import numpy as np
    from scipy.special import expit,logit
    from scipy.optimize import minimize
    x=np.asarray(x,float);v=np.asarray(v,float)
    center=x.mean(0);scale=np.maximum(x.std(0),1e-6)
    a=np.column_stack([np.ones(len(x)),np.clip((x-center)/scale,-5,5)])
    b=np.column_stack([np.ones(len(v)),np.clip((v-center)/scale,-5,5)])
    offset=logit(np.clip(p,1e-6,1-1e-6));y=np.asarray(y)
    def objective(w):
        z=offset+a@w
        return np.logaddexp(0,z).sum()-y@z+penalty*(w@w)/2, a.T@(expit(z)-y)+penalty*w
    opt=minimize(objective,np.zeros(a.shape[1]),jac=True,method='L-BFGS-B')
    if not opt.success:raise RuntimeError('Residual optimizer failed')
    return expit(logit(np.clip(q,1e-6,1-1e-6))+b@opt.x)


def residual_forecast(close,allrows):
    for market in sorted({r['market'] for r in allrows}):
        targets=[r for r in allrows if r['market']==market and 'x' in r]
        for fold in sorted({r['feature_date'][:7] for r in targets}):
            cutoff=fold+'-01'
            train=[r for r in close if r['market']==market and 'x' in r and r['feature_date']<cutoff and r['date']<cutoff]
            val=[r for r in targets if r['feature_date'][:7]==fold]
            if len(train)<200 or len({r['event_id'] for r in train})<20:continue
            # One modal contract per player/game in training; no current-game outcomes.
            values=fit_residual([r['x'] for r in train],[r['y'] for r in train],[r['market_p'] for r in train],[r['x'] for r in val],[r['market_p'] for r in val])
            for r,p in zip(val,values):r['residual_p']=float(p);r['residual_cutoff']=max(t['date'] for t in train)



def boundary_guard(stat,key,null=0.):
    """A nonparametric bootstrap degenerates on all-success/all-failure samples."""
    binary={'hit','clv_win','clv_tie','line_clv_win','line_clv_tie','prob_clv_win','prob_clv_tie'}
    if key in binary and stat['effect'] in (0.,1.) and stat['games']>=2:
        from .eval import wilson
        g=stat['games'];stat['ci95']=wilson(g if stat['effect']==1 else 0,g)
        stat['ci_method']='Wilson boundary safeguard using game count; ordinary intervals use game bootstrap'
        if null==.5:
            stat['p_value']=max(stat.get('p_value',1.),2.**(1-g))
    return stat


def cluster_stat(items,key,null=0.,seed=871,reps=3000):
    """Ratio-of-sums game bootstrap; centered bootstrap two-sided null test."""
    import numpy as np
    groups=defaultdict(list)
    for r in items:
        if r.get(key) is not None:groups[r['event_id']].append(float(r[key]))
    n=sum(map(len,groups.values()));g=len(groups)
    if not n:return dict(n=0,games=0,effect=None,ci95=None,p_value=1.)
    sums=np.array([sum(v) for v in groups.values()]);counts=np.array([len(v) for v in groups.values()]);estimate=float(sums.sum()/n)
    if g<2:return dict(n=n,games=g,effect=estimate,ci95=None,p_value=1.)
    rng=np.random.default_rng(seed);values=[]
    for _ in range(reps):
        idx=rng.integers(0,g,g);values.append(sums[idx].sum()/counts[idx].sum())
    values=np.asarray(values)
    p=(1+np.sum(np.abs(values-estimate)>=abs(estimate-null)))/(reps+1)
    # Fewer than ten game clusters is exploratory and cannot reject.
    if g<10:p=1.
    return boundary_guard(dict(n=n,games=g,effect=estimate,ci95=np.quantile(values,[.025,.975]).tolist(),p_value=float(p)),key,null)


def clv(r,close,over):
    if close is None:return {}
    sign=1 if over else -1
    line_move=sign*(close['line']-r['line'])
    out={'line_clv':line_move,'line_clv_win':float(line_move>0),'line_clv_tie':float(line_move==0)}
    if close['line']==r['line']:
        move=sign*(close['market_p']-r['market_p'])
        out.update(prob_clv=move,prob_clv_win=float(move>1e-9),prob_clv_tie=float(abs(move)<=1e-9))
        out['clv_win']=float(move>1e-9);out['clv_tie']=float(abs(move)<=1e-9)
    else:out['clv_win']=float(line_move>0);out['clv_tie']=float(line_move==0)
    return out


def model_test(rows,key,closes):
    z=[r for r in rows if key in r];bets=[];loss=[]
    for r in z:
        loss.append(dict(event_id=r['event_id'],gain=(r['market_p']-r['y'])**2-(r[key]-r['y'])**2))
        diff=r[key]-r['market_p']
        if abs(diff)<.05:continue
        over=diff>0;price=r['actual_over_decimal'] if over else r['actual_under_decimal'];win=int(bool(r['y'])==over)
        bets.append(dict(event_id=r['event_id'],profit=win*price-1,hit=win,be=1/price,hit_lift=win-1/price,**clv(r,closes.get((r['event_id'],r['pid'],r['market'])),over)))
    out=dict(scored=len(z),model_brier=sum((r[key]-r['y'])**2 for r in z)/len(z) if z else None,market_brier=sum((r['market_p']-r['y'])**2 for r in z)/len(z) if z else None,brier_gain=cluster_stat(loss,'gain'),roi=cluster_stat(bets,'profit'),hit_rate=cluster_stat(bets,'hit'),break_even=sum(r['be'] for r in bets)/len(bets) if bets else None,hit_minus_break_even=cluster_stat(bets,'hit_lift'))
    for c in ['clv_win','clv_tie','line_clv','line_clv_win','line_clv_tie','prob_clv','prob_clv_win','prob_clv_tie']:
        out[c]=cluster_stat(bets,c,.5 if c.endswith('win') else 0)
    return out



def close_benchmark(r,reference,over,price):
    if reference is None:return {}
    push=reference.get('actual')==reference['line']
    win=bool(reference.get('y'))==over
    payout=reference['over_decimal'] if over else reference['under_decimal']
    out=dict(close_consensus_profit=0. if push else int(win)*payout-1)
    if reference['line']==r['line']:
        p=reference['market_p'] if over else 1-reference['market_p']
        out['close_price_ev']=p*price-1
    return out


def disagreement(rows,threshold,closes,benchmark_closes=None):
    bets=[]
    for r in rows:
        quotes=r['quotes']
        if len(quotes)<3:continue
        candidates=[]
        for q in quotes:
            peers=[devig(o['over_price'],o['under_price']) for o in quotes if o['book']!=q['book']]
            if len(peers)<2:continue
            p=sum(peers)/len(peers)
            for over in [True,False]:
                price=decimal(q['over_price'] if over else q['under_price']);ev=(p if over else 1-p)*price-1
                candidates.append((ev,q['book'],over,price,p))
        if not candidates:continue
        ev,book,over,price,p=max(candidates)
        if ev<threshold:continue
        win=int(bool(r['y'])==over)
        chosen=next(q for q in quotes if q['book']==book)
        chosen_reference=dict(r,market_p=devig(chosen['over_price'],chosen['under_price']))
        bets.append(dict(event_id=r['event_id'],profit=win*price-1,hit=win,hit_lift=win-1/price,be=1/price,consensus_profit=win*(r['over_decimal'] if over else r['under_decimal'])-1,**close_benchmark(r,(benchmark_closes or closes).get((r['event_id'],r['pid'],r['market'])),over,price),**clv(chosen_reference,closes.get((r['event_id'],r['pid'],r['market'])),over)))
    return dict(roi=cluster_stat(bets,'profit'),consensus_roi=cluster_stat(bets,'consensus_profit'),close_consensus_roi=cluster_stat(bets,'close_consensus_profit'),close_price_ev=cluster_stat(bets,'close_price_ev'),hit_rate=cluster_stat(bets,'hit'),hit_minus_break_even=cluster_stat(bets,'hit_lift'),break_even=sum(r['be'] for r in bets)/len(bets) if bets else None,clv_win=cluster_stat(bets,'clv_win',.5),clv_tie=cluster_stat(bets,'clv_tie'))



LINE_GAPS={'player_reception_yds':5.,'player_receptions':.5,'player_points':1.,'player_threes':.5,'player_shots_on_goal':.5}


def line_disagreement(rows,modal,closes,benchmark_closes=None):
    groups=defaultdict(list)
    for r in rows:groups[(r['event_id'],r['pid'],r['market'])].append(r)
    bets=[]
    for ref in modal:
        if ref['books']<3:continue
        key=(ref['event_id'],ref['pid'],ref['market']);candidates=[]
        for r in groups[key]:
            if r['books']!=1 or r['line']==ref['line']:continue
            gap=abs(r['line']-ref['line'])
            if gap+1e-9<LINE_GAPS[r['market']]:continue
            over=r['line']<ref['line'];q=r['quotes'][0]
            price=decimal(q['over_price'] if over else q['under_price'])
            if not 1.8<=price<=2.2:continue
            candidates.append((gap,price,q['book'],over,r,q))
        if not candidates:continue
        _,price,book,over,r,q=max(candidates,key=lambda c:c[:4])
        push=r['actual']==r['line'];reference_push=ref['actual']==ref['line']
        win=int(bool(r['y'])==over);reference_win=int(bool(ref['y'])==over)
        early=dict(r,market_p=devig(q['over_price'],q['under_price']))
        bets.append(dict(event_id=r['event_id'],profit=0. if push else win*price-1,hit=None if push else win,hit_lift=None if push else win-1/price,be=1/price,push=int(push),consensus_profit=0. if reference_push else reference_win*(ref['over_decimal'] if over else ref['under_decimal'])-1,**close_benchmark(r,(benchmark_closes or closes).get(key),over,price),**clv(early,closes.get(key),over)))
    return dict(roi=cluster_stat(bets,'profit'),consensus_roi=cluster_stat(bets,'consensus_profit'),close_consensus_roi=cluster_stat(bets,'close_consensus_profit'),close_price_ev=cluster_stat(bets,'close_price_ev'),hit_rate=cluster_stat(bets,'hit'),hit_minus_break_even=cluster_stat(bets,'hit_lift'),break_even=sum(r['be'] for r in bets)/len(bets) if bets else None,clv_win=cluster_stat(bets,'clv_win',.5),clv_tie=cluster_stat(bets,'clv_tie'))


def worker(sport):
    root=data_dir();lg=SPORTS[sport];source=sqlite3.connect(root/'odds_hist.db')
    data={};strikes={};modal_pushes={};coverage={};close_pushes=[]
    for timing in ['close','t24_open','t6']:
        db=snapshot_db(source,root,sport,timing)
        allstrikes,rows,cov=contracts(db,root,sport,SPECS[sport][1],include_quotes=True)
        strikes[timing]=allstrikes+cov.get('push_contracts',[])
        modal_pushes[timing]=cov.get('push_modal_references',[])
        data[timing]=rows;coverage[timing]={k:v for k,v in cov.items() if k not in ('unmatched','push_modal_references','push_contracts')}
        if timing=='close':close_pushes=cov.get('push_modal_references',[])
        print(lg,timing,len(rows),flush=True)
        db.close()
    allrows=[r for rows in data.values() for r in rows]
    attach_features(lg,allrows)
    residual_forecast(data['close'],allrows)
    from .models import forecast
    diagnostics=forecast(lg,[r for r in allrows if 'x' in r])
    # Model's legacy forecast groups duplicate gid/pid across horizons correctly.
    closes={(r['event_id'],r['pid'],r['market']):r for r in data['close']+close_pushes}
    tests=[]
    for timing,rows in data.items():
        for market in SPECS[sport][1]:
            z=[r for r in rows if r['market']==market and r['date']>='2025-07-01']
            for key in ['model_p','residual_p']:
                tests.append(dict(sport=lg,timing=timing,market=market,strategy=key,**model_test(z,key,closes if timing!='close' else {})))
            for threshold in [.02,.05,.10]:
                tests.append(dict(sport=lg,timing=timing,market=market,strategy='disagreement',threshold=threshold,**disagreement(z,threshold,closes if timing!='close' else {},benchmark_closes=closes)))
            candidates=[r for r in strikes[timing] if r['market']==market and r['date']>='2025-07-01']
            tests.append(dict(sport=lg,timing=timing,market=market,strategy='line_disagreement',line_gap=LINE_GAPS[market],**line_disagreement(candidates,z+[r for r in modal_pushes[timing] if r['market']==market and r['date']>='2025-07-01'],closes if timing!='close' else {},benchmark_closes=closes)))
    result=dict(sport=lg,coverage=coverage,production=diagnostics,tests=tests,features=FEATURES[lg],rows={t:len(r) for t,r in data.items()},feature_available={t:sum('x' in v for v in r) for t,r in data.items()})
    (root/'iteration'/('edge_search_'+lg+'.json')).write_text(json.dumps(result,indent=2,allow_nan=False))


def report():
    root=data_dir();sports={lg:json.loads((root/'iteration'/('edge_search_'+lg+'.json')).read_text()) for lg in SPORTS.values()}
    tests=[t for s in sports.values() for t in s['tests']]
    hypotheses=[]
    primary=['roi','consensus_roi','close_consensus_roi','brier_gain','hit_minus_break_even','clv_win']
    for i,t in enumerate(tests):
        for name,stat in t.items():
            if isinstance(stat,dict) and 'effect' in stat:
                boundary_guard(stat,'hit' if name=='hit_rate' else name,.5 if name.endswith('win') else 0.)
            if isinstance(stat,dict) and name not in primary:stat.pop('p_value',None)
        for metric in ['roi','consensus_roi','close_consensus_roi','brier_gain','hit_minus_break_even','clv_win']:
            if metric in t:
                hypotheses.append(dict(test=i,metric=metric,**t[metric]))
    for h,q in zip(hypotheses,bh([h['p_value'] for h in hypotheses])):
        h['q_value']=q;h['positive_pass']=q<=.05 and h['effect'] is not None and h['effect']>(.5 if h['metric']=='clv_win' else 0)
        tests[h['test']].setdefault('q_values',{})[h['metric']]=q
    db=sqlite3.connect(root/'odds_hist.db')
    ledger=dict(spent=db.execute('SELECT COALESCE(SUM(cost),0) FROM ledger JOIN runs USING(run_id) WHERE run_set=?',(RUN_SET,)).fetchone()[0],by_sport=dict(db.execute('SELECT sport,SUM(cost) FROM ledger JOIN runs USING(run_id) WHERE run_set=? GROUP BY sport',(RUN_SET,))),remaining=db.execute('SELECT remaining FROM ledger ORDER BY id DESC LIMIT 1').fetchone()[0])
    ledger['listing_calls']=db.execute("SELECT COUNT(*) FROM ledger JOIN runs USING(run_id) WHERE run_set=? AND endpoint NOT LIKE '%/odds?%'",(RUN_SET,)).fetchone()[0]
    if ledger['spent']>10000 or ledger['remaining']<10000:raise ValueError('Budget invariant violated')
    plan=json.loads((root/'logs/edge_search/manifest.json').read_text())
    registration=root/'logs/edge_search/line_preregistration.json'
    line_plan=json.loads(registration.read_text()) if registration.exists() else dict(gaps=LINE_GAPS,status='Unregistered exploratory replication')
    if line_plan['gaps']!=LINE_GAPS:raise ValueError('Line thresholds differ from registration')
    notes=[
      'Primary tests use games dated >= 2025-07-01 (2025 NFL and 2025–26 onward NBA/NHL regular seasons); earlier 2025 games pulled remain training/coverage only. Previously examined seasons and production-family selection prevent a fresh blind-OOS claim.',
      'Close is latest synchronized snapshot within two hours and at least five minutes before start. Early T24/open uses earliest available snapshot 12–25h before start; T6 uses 5.5–7h (allowing corrected start times). Opening is only a proxy; no exhaustive first-listing search. No cross-horizon book mixing.',
      'Market is mean multiplicatively devigged probability at the modal same strike. Model bets require absolute probability edge >=5pp; DraftKings or alphabetical fallback actual quote. One contract/player/game/market per horizon; pushes excluded before scoring.',
      'Residual: market logit coefficient fixed at 1; ridge strength 20 fixed; standardized clipped prior-only features. Monthly expanding prior close-contract training, >=200 contracts and >=20 games. Early residual uses prior closes (distribution shift). No early outcomes enter their own fit.',
      'Target-game vacated minutes/usage from box DNPs lack historical announcement times and are excluded. NBA includes only team prior-game inferred vacated minutes/usage with a conservative two-calendar-day buffer, a persistence proxy rather than target availability. All modeled contracts also require panel asof strictly before the snapshot UTC calendar date, conservatively excluding uncertain same-day feature availability; no intraday publication audit exists and results remain provisional.',
      'Price disagreement uses >=3 books at identical strike; each candidate compared to leave-one-book-out devig consensus, max expected return across book/side, fixed thresholds 2/5/10%. Differing-strike extension requires >=3 modal books and an isolated better strike (yards 5, NBA points 1, other counts .5), price 1.80–2.20. It is frozen in a separate addendum before inspecting its outcomes, after same-strike NFL descriptive results were viewed; interpret as exploratory. Line-strategy candidates and modal references retain pushes during selection; refunded bets have zero profit, and hit rates omit pushes. Model and same-strike strategy outcome pushes are excluded without choosing another strike. Close-consensus ROI settles the close modal contract on the same chosen side at mean close prices (different strike if the line moved); close-price EV uses close no-vig only at equal strike and is descriptive. Best historical quotes are paper execution, no liquidity or availability guarantee.',
      'CLV: chosen over benefits from close line rising, under from falling. At equal strike, positive chosen-side close-minus-early devig probability counts as beating close. Ties count as nonwins, reported separately. Probability CLV only compared at equal strikes. Model CLV uses early consensus; disagreement CLV uses the selected book devig probability. Closing pushes remain valid CLV references. CLV is independent of game outcome.',
      '95% percentile bootstrap with 3000 resamples of whole games, fixed seed; contract-weighted ratios preserve game correlation. Two-sided centered-bootstrap p values, fewer than ten clusters cannot reject; global BH across ROI, contemporaneous and close consensus ROI, Brier gains, hit-minus-break-even, CLV win rate. At all-success/all-failure binary boundaries, Wilson intervals use the game count and CLV p values are bounded below by the two-sided all-game sign probability; ordinary bootstrap intervals would degenerate. CI is marginal, not simultaneous. CLV null .5 includes ties and is conservative for positive CLV.',
      'Game clustering does not address cross-game player/date dependence. No betting-profit guarantee; missing boxes, DNPs and early market coverage can select the sample. Raw credit ledger and frozen manifest permit resumable reproduction.'
    ]
    winners=[h for h in hypotheses if h['positive_pass']]
    result=dict(ledger=ledger,plan=plan,line_preregistration=line_plan,sports=sports,fdr=dict(count=len(hypotheses),method='Global Benjamini-Hochberg, two-sided centered game bootstrap',hypotheses=hypotheses,winners=winners),notes=notes,verdict='Exploratory retrospective diagnostics; no app model/timing change without fresh prospective execution validation.',confidence=dict(app_default_decision='High: retain current defaults pending prospective validation.',edge_persistence='Low: retrospective specification selection and paper execution remain unresolved.'),recommended_app_changes=['Log timestamped book/line/price and injury-publication times for prospective CLV.','Keep current model and timing defaults; expose consensus and best available price as monitoring signals only.','Validate any FDR-positive strategy on a frozen future holdout before enabling bets.'])
    profit_winners=[h for h in winners if h['metric']=='roi']
    accuracy_winners=[h for h in winners if h['metric']=='brier_gain']
    clv_winners=[h for h in winners if h['metric']=='clv_win']
    result['verdict']=f"{len(profit_winners)} positive ROI endpoints, {len(accuracy_winners)} Brier-gain endpoints and {len(clv_winners)} CLV endpoints passed global FDR. Retain model and timing defaults pending prospective execution validation."
    candidates=[tests[h['test']] for h in clv_winners if (tests[h['test']]['roi']['effect'] or 0)>0]
    candidates.sort(key=lambda t:t['clv_win']['games'],reverse=True)
    if candidates:
        result['recommended_app_changes'].append('Prioritize paper timing/price monitoring for '+', '.join(t['sport']+' '+t['market']+' '+t['timing']+' '+t['strategy'] for t in candidates[:2])+'.')
    folder=root/'iteration';(folder/'edge_search.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    def fmt(v):return '—' if v is None else f'{v:.2%}'
    md=['# Edge search','',f"Credits spent {ledger['spent']:,}; remaining {ledger['remaining']:,}. No event listings requested.",'',result['verdict'],'',f"Global FDR: {len(winners)} positive endpoints / {len(hypotheses)} hypotheses; see JSON for every effect, interval and q value.",'','| Sport | Market | Time | Strategy | Bets / games | ROI [95% CI] | ROI q | Close consensus ROI [95% CI] | Hit / BE | Brier gain [95% CI] | CLV win [95% CI] |','|---|---|---|---|---:|---|---:|---|---|---|---|']
    def interval(s,percent=True):
        if s['effect'] is None:return '—'
        f=fmt if percent else lambda v:f'{v:.5f}'
        return f(s['effect'])+(' ['+', '.join(f(v) for v in s['ci95'])+']' if s['ci95'] else '')
    for t in tests:
        q=t.get('q_values',{}).get('roi');r=t['roi']
        md.append('| '+' | '.join([t['sport'],t['market'],t['timing'],t['strategy']+(f" {t['threshold']:.0%}" if 'threshold'in t else ''),f"{r['n']} / {r['games']}",interval(r),'—' if q is None else f'{q:.4f}',interval(t['close_consensus_roi']) if 'close_consensus_roi' in t else '—',fmt(t['hit_rate']['effect'])+' / '+fmt(t['break_even']),interval(t['brier_gain'],False) if 'brier_gain'in t else '—',interval(t['clv_win'])])+' |')
    md+=['','Decision confidence: '+result['confidence']['app_default_decision']+' Edge persistence: '+result['confidence']['edge_persistence'],'','## Methods and limitations','']+['- '+n for n in notes]+['','## Recommended app changes','']+['- '+n for n in result['recommended_app_changes']]
    (folder/'edge_search.md').write_text('\n'.join(md)+'\n')
    dest=ROOT/'data/iteration';dest.mkdir(parents=True,exist_ok=True)
    for ext in ['json','md']:
        a=folder/('edge_search.'+ext);b=dest/a.name
        if a.resolve()!=b.resolve():b.write_bytes(a.read_bytes())
    print(json.dumps(dict(ledger=ledger,hypotheses=len(hypotheses),positive_endpoints=len(winners))))


def main():
    p=argparse.ArgumentParser();p.add_argument('--worker',choices=SPORTS);p.add_argument('--reuse-workers',action='store_true');a=p.parse_args()
    if a.worker:return worker(a.worker)
    root=data_dir();logs=root/'logs/edge_search';logs.mkdir(parents=True,exist_ok=True)
    if not a.reuse_workers:
        for sport,lg in SPORTS.items():
            with (logs/('eval_'+lg+'.log')).open('w') as log:
                subprocess.run([sys.executable,'-m','odds_hist.edge_search','--worker',sport],stdout=log,stderr=subprocess.STDOUT,check=True,env=dict(os.environ,OPENBLAS_NUM_THREADS='2',OMP_NUM_THREADS='2'))
    report()

if __name__=='__main__':main()
