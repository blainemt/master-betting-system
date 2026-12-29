"""Offline projection signal lab. Run: python3 -m models.lab.run.
No network, no runtime artifact mutation. Cached feature provenance is required.
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
import json
import copy
import pickle
import sys
import subprocess
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm, ttest_1samp
ROOT = Path(__file__).resolve().parents[2]


def bh(p):
    p = np.asarray(p); order = np.argsort(p); out = np.empty(len(p))
    out[order] = np.minimum(1, np.minimum.accumulate((p[order]*len(p)/np.arange(1,len(p)+1))[::-1])[::-1])
    return out.tolist()


def metrics(y, mu, line, sd, probabilities=None):
    p = np.clip(norm.sf((line-mu)/sd) if probabilities is None else probabilities, 1e-6, 1-1e-6)
    truth = y > line
    loss = -truth.astype(float)*np.log(p)-(~truth)*np.log1p(-p)
    ece = sum(np.mean(mask)*abs(np.mean(p[mask])-np.mean(truth[mask])) for i in range(10) if (mask := (p >= i/10)&(p < (i+1)/10)).any())
    hit = float(np.mean((p >= .5) == truth))
    return dict(n=len(y), mae=float(np.mean(abs(y-mu))), rmse=float(np.sqrt(np.mean((y-mu)**2))), logloss=float(loss.mean()), brier=float(np.mean((p-truth)**2)), ece=float(ece), hit_rate=hit, hit_minus_110_break_even=hit-110/210), loss


def correction(train_x, residual, test_x):
    center = np.mean(train_x, axis=0); scale = np.std(train_x, axis=0)
    scale = np.where(scale > 1e-8, scale, 1.)
    a = np.column_stack([np.ones(len(train_x)), (train_x-center)/scale])
    b = np.linalg.solve(a.T@a + np.eye(a.shape[1])*100, a.T@residual)
    return np.column_stack([np.ones(len(test_x)), (test_x-center)/scale])@b, b


def league_run(lg):
    sys.path[:0] = [str(ROOT/'models/v2/market'), str(ROOT/f'models/v2/{lg}')]
    from v3_runner import market_frame, folds
    from p0 import Core, NFLCore, ResidualCore
    if lg == 'nba':
        import modeling
        modeling.FIXED['pra'] = [19.5,29.5,39.5,49.5]
    df = pd.read_pickle(ROOT/f'models/v2/{lg}/artifacts/p0/features.pkl.gz')
    asof = 'features_asof' if lg == 'nfl' else 'asof'
    if not (df[asof].astype(str) < df.date.astype(str)).all():
        raise ValueError('Non-pregame feature timestamp')
    config = {'nba': {'player_points':'points','player_rebounds':'rebounds','player_assists':'assists','player_threes':'threes','player_points_rebounds_assists':'pra'}, 'nhl': {'player_shots_on_goal':'sog','player_points':'points'}, 'nfl': {'targets6':'targets','player_receptions':'receptions','player_reception_yds':'receiving_yards','player_pass_yds':'passing_yards','player_rush_yds':'rushing_yards'}}[lg]
    rows=[]; packages=[]
    for mk, stat in config.items():
        path=ROOT/f'models/v2/{lg}/artifacts/p0/{mk}.pkl'
        if not path.exists(): continue
        saved=pickle.load(path.open('rb'));z=market_frame(df,lg,mk,stat)
        clues = {'nba': {'role/minutes trend':['min_mean3','min_mean10'], 'pace':['team_pace','opponent_pace'], 'rest/back-to-back':['rest_days','back_to_back'], 'travel':['travel_km','east_zones'], 'opponent allowed by position':[stat+'_opp_position'] if stat!='pra' else ['points_opp_position','rebounds_opp_position','assists_opp_position']}, 'nhl': {'role/TOI trend':['toi_3','toi_10','pp_3','pp_10'], 'pace':['team_sf_10','opp_sf_10'], 'opponent allowed':['opp_sa_10','opp_ga_10'], 'rest/back-to-back':['team_rest','team_b2b','opp_rest','opp_b2b'], 'travel':['travel_km','east_zones']}, 'nfl': {'role/snap trend':['snap3','snap8'], 'target share trend':['target_share3','target_share8'], 'opponent allowed by position':['opp_targets_allowed','opp_yards_allowed'], 'rest':['rest'], 'historical weather proxy':['prior_temp','prior_wind']}}[lg]
        # Contemporaneous game-line timestamps are absent; do not treat closing totals as pregame.
        baseline='synthetic half-point recent '+('10 appearance average' if lg!='nfl' else '8 appearance average (targets fixed 5.5)')
        sets=[]
        for hold in (False,True):
            pieces=[]
            for name,tr,va in folds(z,lg,hold):
                if not len(tr) or not len(va):continue
                m=copy.deepcopy(saved).fit(tr)
                tm=m.mean(tr);vm=m.mean(va)
                sd=max(float(np.std(tr.y.to_numpy()-tm)),.1)
                needed=list(dict.fromkeys(c for group in clues.values() for c in group))
                needed += [c for c in ('sog_p0_chain','assists_p0_rate150') if c in tr and c not in needed]
                pieces.append((tr[needed+['y']].copy(),va[needed+['y','date','line']].copy(),tm,vm,sd,m.dist))
            sets.append(pieces)
        for clue,cols in clues.items():
            data=[];effects=[]
            for tr,va,tm,vm,sd,dist in sets[0]:
                tx=tr[cols].to_numpy(float);vx=va[cols].to_numpy(float)
                if not np.isfinite(tx).all() or not np.isfinite(vx).all():raise ValueError('Missing feature')
                delta,b=correction(tx,tr.y.to_numpy()-tm,vx);effects.append(float(b[1]))
                data.append(pd.DataFrame(dict(date=va.date,y=va.y,line=va.line,mu=vm,after=np.maximum(.01,vm+delta),sd=sd,pb=dist.sf(va.line.to_numpy(),vm),pa=dist.sf(va.line.to_numpy(),np.maximum(.01,vm+delta)))))
            a=pd.concat(data,ignore_index=True);before,bl=metrics(a.y.to_numpy(),a.mu.to_numpy(),a.line.to_numpy(),a.sd.to_numpy(),a.pb.to_numpy());after,al=metrics(a.y.to_numpy(),a.after.to_numpy(),a.line.to_numpy(),a.sd.to_numpy(),a.pa.to_numpy())
            daily=pd.DataFrame(dict(date=a.date,lift=bl-al)).groupby('date').lift.mean()
            pv=float(ttest_1samp(daily,0,alternative='greater').pvalue) if len(daily)>1 and daily.std()>0 else 1.
            rows.append(dict(clue=clue,sport=lg,market=mk,baseline=baseline,n=len(a),effect_size=float(np.mean(effects)),effect_units='coefficient on first feature per training SD; intercept and joint clue controls fitted',baseline_residual_mean=float((a.y-a.line).mean()),model_residual_mean=float((a.y-a.mu).mean()),before=before,after=after,oos_lift={k:before[k]-after[k] for k in ['mae','rmse','logloss','brier']},p_value=pv,clusters=len(daily),confidence='low',status='pending'))
        if (lg, mk) in [('nhl','player_shots_on_goal'), ('nba','player_assists')]:
            name = 'shrunk last-season rate x recent TOI NB' if lg=='nhl' else 'recent minutes x shrunk assists rate NB'
            chain = 'sog_p0_chain' if lg=='nhl' else 'assists_p0_rate150'
            evaluations=[]; discovery=None
            for pieces in sets:
                frames=[]
                for tr,va,tm,vm,sd,dist in pieces:
                    candidate=Core('lab_refinement_nb2',[],chain,True).fit(tr)
                    cm=candidate.mean(va)
                    frames.append(pd.DataFrame(dict(date=va.date,y=va.y,line=va.line,mu=vm,after=cm,sd=sd,pb=dist.sf(va.line.to_numpy(),vm),pa=candidate.dist.sf(va.line.to_numpy(),cm))))
                a=pd.concat(frames,ignore_index=True)
                b,bl=metrics(a.y.to_numpy(),a.mu.to_numpy(),a.line.to_numpy(),a.sd.to_numpy(),a.pb.to_numpy())
                c,al=metrics(a.y.to_numpy(),a.after.to_numpy(),a.line.to_numpy(),a.sd.to_numpy(),a.pa.to_numpy())
                evaluations.append(dict(before=b,after=c))
                if discovery is None:
                    daily=pd.DataFrame(dict(date=a.date,lift=bl-al)).groupby('date').lift.mean()
                    pv=float(ttest_1samp(daily,0,alternative='greater').pvalue) if daily.std()>0 else 1.
                    discovery=dict(clue=name,sport=lg,market=mk,baseline=baseline,n=len(a),effect_size=float((a.after-a.mu).mean()),effect_units='mean stat projection shift',before=b,after=c,oos_lift={k:b[k]-c[k] for k in ['mae','rmse','logloss','brier']},p_value=pv,clusters=len(daily),confidence='low',status='pending',refinement=True)
            discovery['confirmation']=evaluations[1]
            rows.append(discovery)
        packages.append((mk,baseline,sets,clues))
        print(lg,mk,'done',flush=True)
    # Save fold means/features locally so BH is global before confirmation selection.
    with (ROOT/f'data/lab_{lg}.pkl').open('wb') as f:pickle.dump(packages,f)
    (ROOT/f'data/lab_{lg}.json').write_text(json.dumps(rows,allow_nan=False))


def main():
    if len(sys.argv)>1:league_run(sys.argv[1]);return
    for lg in ([] if os.environ.get('SIGNAL_LAB_REPORT_ONLY') else ['nba','nhl','nfl']):
        subprocess.run([sys.executable,str(Path(__file__).resolve()),lg],check=True,cwd=ROOT)
    sys.path[:0]=[str(ROOT),str(ROOT/'models/v2/market'),str(ROOT/'models/v2/nfl')]
    rows=sum([json.loads((ROOT/f'data/lab_{lg}.json').read_text()) for lg in ['nba','nhl','nfl']],[])
    from models.lab.snapshots import evaluate as evaluate_snapshots
    snapshot_rows, snapshot_pending = evaluate_snapshots()
    rows.extend(snapshot_rows)
    for r,q in zip(rows,bh([r['p_value'] for r in rows])):
        r['q_value']=q;r['status']='survivor' if q<=.10 and all(v>0 for v in r['oos_lift'].values()) else 'rejected'
    models=[]
    for lg in ['nba','nhl','nfl']:
        packages=pickle.load((ROOT/f'data/lab_{lg}.pkl').open('rb'))
        for mk,baseline,sets,clues in packages:
            y=np.concatenate([va.y.to_numpy() for tr,va,tm,vm,sd,dist in sets[0]])
            line=np.concatenate([va.line.to_numpy() for tr,va,tm,vm,sd,dist in sets[0]])
            lm,_=metrics(y,line,line,np.ones(len(y)),np.full(len(y),.5))
            for r in rows:
                if r['sport']==lg and r['market']==mk:
                    r['line_baseline_metrics']=lm
                    r['line_residual_mean']=float(np.mean(y-line))
                    r['lift_vs_synthetic_line']={k:lm[k]-r['after'][k] for k in ['mae','rmse','logloss','brier']}
    for lg in ['nba','nhl','nfl']:
        packages=pickle.load((ROOT/f'data/lab_{lg}.pkl').open('rb'))
        for mk,baseline,sets,clues in packages:
            selected=[r['clue'] for r in rows if r['sport']==lg and r['market']==mk and r['status']=='survivor' and not r.get('refinement') and not r.get('snapshot_clue')]
            cols=list(dict.fromkeys(c for clue in selected for c in clues[clue]))
            data=[]
            for tr,va,tm,vm,sd,dist in sets[1]:
                delta,_=correction(tr[cols].to_numpy(float),tr.y.to_numpy()-tm,va[cols].to_numpy(float)) if cols else (np.zeros(len(va)),None)
                data.append(pd.DataFrame(dict(y=va.y,line=va.line,mu=vm,after=np.maximum(.01,vm+delta),sd=sd,pb=dist.sf(va.line.to_numpy(),vm),pa=dist.sf(va.line.to_numpy(),np.maximum(.01,vm+delta)))))
            a=pd.concat(data,ignore_index=True)
            b,_=metrics(a.y.to_numpy(),a.mu.to_numpy(),a.line.to_numpy(),a.sd.to_numpy(),a.pb.to_numpy());c,_=metrics(a.y.to_numpy(),a.after.to_numpy(),a.line.to_numpy(),a.sd.to_numpy(),a.pa.to_numpy())
            passed=bool(cols) and all(c[k]<b[k] for k in ['mae','logloss','brier','ece'])
            artifact=ROOT/f'models/lab/artifacts/{lg}_{mk}.json'
            promoted=passed and artifact.exists()
            models.append(dict(sport=lg,market=mk,baseline=baseline,before=b,after=c,selected_clues=selected,gate_passed=passed,runtime_changed=promoted))
            for r in rows:
                if r['sport']==lg and r['market']==mk and r['status']=='survivor' and not r.get('refinement') and not r.get('snapshot_clue'):r['status']=('kept (paper-only runtime)' if promoted else 'survivor; ready for promotion') if passed else 'rejected on confirmation'
    for r in rows:
        if r.get('refinement'):
            c=r['confirmation']; r['status']='rejected' if r['status']!='survivor' or not all(c['after'][k]<c['before'][k] for k in ['mae','logloss','brier','ece']) else 'research survivor; runtime withheld'
    for r in snapshot_rows:
        c=r['confirmation']
        if r['status']=='survivor':
            r['status']='research survivor; runtime withheld' if all(c['after'][k]<c['before'][k] for k in ['mae','logloss','brier','ece']) else 'rejected on confirmation'
    import sqlite3
    db=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True)
    captures=dict(forecast_sources=db.execute('select source,count(*),sum(best_over is not null),sum(best_under is not null),sum(close_nv is not null) from forecasts group by source').fetchall(),prop_quote_range=db.execute("select count(*),min(fetched_at),max(fetched_at) from quotes where market like 'PROP:%'").fetchone(),graded_date_range=db.execute('select min(start_utc),max(start_utc) from forecasts where actual is not null').fetchone(), forecasts=db.execute('select count(*) from forecasts').fetchone()[0],graded=db.execute('select count(*) from forecasts where actual is not null').fetchone()[0],capper_picks=db.execute('select count(*) from capper_picks').fetchone()[0])
    unavailable=['late injuries/vacated usage: NBA absence membership derived from realized participation; no timestamped historical announcements','goalie confirmation: starter from box score; no confirmation timestamps','line movement: quote captures lack verified historical box-score linkage for this lab','game total/spread and blowout: NFL cached closing game lines lack capture timestamps; NBA/NHL no historical market lines','NFL man/zone and WR/CB: no coverage or assignment data','NFL forecast weather: only historical prior-game weather; not game-day forecasts','referee crews: NFL schedule has referee names but no full crew or pregame publication timestamps; NBA/NHL no crew features','capper consensus (research/X_CAPPERS.md): no historical timestamped graded picks','injury/usage clues NFL/NHL: no timestamped availability data','NFL travel distance: schedule venues exist but no geocoded venue/travel feature panel; rest is tested separately']
    notes=['Historical prop quotes are not joined by verified player/game identity: all tested thresholds are SYNTHETIC, not executable book lines. All 260 NFL forecasts are fixed-six-target study rows with no prices or closing fair probability. All cached prop quotes were fetched on 2026-10-21, outside the historical discovery/confirmation games; no executable historical prop-line panel is available.', 'Target is actual minus synthetic line; correction target is actual minus refitted current model mean. Line residual means are descriptive, not evidence of betting edge.', 'Expanding chronological folds: NBA/NHL 2024 season discovery, 2025 season confirmation; NFL 2021–2024 discovery, 2025 confirmation. Feature asof must precede game date. Same-day outcomes never enter training.', 'Current saved family/feature specification is reused and refitted per fold. Original family selection used some discovery data: confirmation is the stronger evidence, not a pristine new prospective test.', 'Probability metrics use the current native NB/empirical distribution refitted on training data, holding distribution parameters fixed for mean corrections. Integer targets use half-point thresholds; no pushes.', 'BH q=0.10 globally across every tested clue/market; one-sided paired log-loss improvement on equal-weight game-date clusters. Coefficients use train-only standardized features; correlated clues can overlap.', 'A survivor must also improve MAE, RMSE, log loss and Brier. Joint survivors face a later confirmation gate on MAE, log loss, Brier and ECE. Only candidates passing all confirmation metrics are materialized by models.lab.promote and applied by the daily NBA/NFL generators. Artifacts must match the base family/cutoff and precede the forecast date. Gains on synthetic lines remain paper-only; live betting edge is unknown.', 'Feature coefficients include a train-fitted intercept: improvements can include general mean-bias correction, not necessarily unique explanatory power of the named clue. No causal attribution. Effect size is the first named feature coefficient per train SD; joint clue coefficients are not a single causal effect.', 'Hit rate uses all synthetic-line decisions; -110 break-even is 52.38095%. Actual-price hit rate/ROI: untestable without executable historical prices.', 'NHL shrunk-rate/TOI NB and NBA assists minutes x rate are explicit native-distribution ablations, included in global BH and separately confirmed. Both replacement refinements fail the gate, so current NBA assists and NHL SOG models remain in place. Confidence in live betting edge: unknown.']
    untestable_rows=[dict(clue=x.split(':',1)[0],sport_market='NHL points' if x.startswith('goalie') else 'NFL props' if x.startswith(('NFL','referee')) else 'all applicable props',baseline='none',n=0,effect_size=None,oos_lift=None,q_value=None,status='untestable: no suitable pregame data',reason=x,confidence='unknown') for x in unavailable]
    out=dict(snapshot_status=snapshot_pending,protocol='projection signal lab v1',captures=captures,clues=rows,models=models,untestable=untestable_rows,caveats=notes)
    (ROOT/'research/signal_lab_results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    lines=['# Signal lab results','',*notes,'','Cached captures: '+str(captures),'','| Clue | Sport/market | Baseline | N | Effect / SD | OOS lift MAE / RMSE / LL / Brier | BH q | Verdict |','|---|---|---|---:|---:|---|---:|---|']
    for r in rows:lines.append(f"| {r['clue']} | {r['sport']}/{r['market']} | {r['baseline']} | {r['n']} | {r['effect_size']:.4g} | "+' / '.join(f'{r["oos_lift"][k]:.5g}' for k in ['mae','rmse','logloss','brier'])+f" | {r['q_value']:.4g} | {r['status']} (low confidence) |")
    for r in untestable_rows:lines.append(f"| {r['clue']} | {r['sport_market']} | unavailable | 0 | — | — | — | untestable: no suitable pregame data (unknown) |")
    lines+=['','## Confirmation: current projection mean vs joint surviving corrections','','| Market | N | MAE before → after | Log loss before → after | Brier before → after | ECE before → after | Gate |','|---|---:|---|---|---|---|---|']
    for m in models:lines.append(f"| {m['sport']}/{m['market']} | {m['before']['n']} | "+' | '.join(f'{m["before"][k]:.5f} → {m["after"][k]:.5f}' for k in ['mae','logloss','brier','ece'])+f" | {m['gate_passed']} |")
    lines+=['','## Refinement confirmation','','| Refinement | N | MAE before → after | Log loss before → after | Brier before → after | ECE before → after | Verdict |','|---|---:|---|---|---|---|---|']
    for r in rows:
        if r.get('refinement'):
            c=r['confirmation'];lines.append(f"| {r['clue']} | {c['before']['n']} | "+' | '.join(f"{c['before'][k]:.5f} → {c['after'][k]:.5f}" for k in ['mae','logloss','brier','ece'])+f" | {r['status']} |")
    lines+=['','## Synthetic-line hit rates (confirmation)','','These are all-decision hit rates, with no price or minimum-edge selection. Break-even at −110 is 52.38095%; actual-price evaluation is unavailable.','','| Market | N | Current hit rate | Candidate hit rate | Candidate minus break-even |','|---|---:|---:|---:|---:|']
    for m in models:
        b,c=m['before'],m['after'];lines.append(f"| {m['sport']}/{m['market']} | {b['n']} | {b['hit_rate']:.3%} | {c['hit_rate']:.3%} | {c['hit_minus_110_break_even']:.3%} |")
    lines+=['','## Prospective snapshot clues','']+[f"- {r['sport']}/{r['market']} {r['clue']}: {r['status']}" for r in snapshot_pending]
    lines+=['','## Untestable: no suitable pregame data','']+['- '+x for x in unavailable]
    (ROOT/'research/SIGNAL_LAB_RESULTS.md').write_text('\n'.join(lines)+'\n')

if __name__=='__main__':main()
