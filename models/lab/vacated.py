"""Vacated-workload proxy study and fail-closed runtime helpers (no network).
A box-score absence is ASSUMED known pregame; this is not an injury timestamp.
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ['OMP_NUM_THREADS'] = '2'
import json
import pickle
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone
from itertools import groupby
from pathlib import Path
import numpy as np
import pandas as pd
ROOT = Path(__file__).resolve().parents[2]
MARKETS = {'nba': {'player_points':'points','player_rebounds':'rebounds','player_assists':'assists','player_threes':'threes','player_points_rebounds_assists':'pra'}, 'nfl': {'player_receptions':'receptions','player_reception_yds':'receiving_yards','player_rush_yds':'rushing_yards'}, 'nhl': {'player_shots_on_goal':'sog'}}
WORK = {'nba':['minutes','usage','fga','tpa','assists','rebounds'], 'nfl':['targets','carries','snap'], 'nhl':['toi','pp']}


def rotation(history, team_games, workload, threshold):
    """At least 3 of last 5 team games, last 5 appearances mean >= threshold."""
    recent = [r for r in history if r['gid'] in team_games[-5:]]
    return len(recent) >= 3 and np.mean([r[workload] for r in history[-5:]]) >= threshold


def allocation(player, peers, absent, key):
    """Conserve vacated volume across eligible survivors, favoring same position."""
    weights = [max(p.get(key,0), .01)*(2 if p['position']==absent['position'] else 1) for p in peers]
    own = max(player.get(key,0), .01)*(2 if player['position']==absent['position'] else 1)
    return absent.get(key,0)*own/max(sum(weights), .01)


def raw(lg):
    sys.path[:0] = [str(ROOT/f'models/v2/{lg}'), str(ROOT/'models/v2/market')]
    if lg == 'nba':
        from features import load_games
        rows = [dict(r) for g in load_games() for r in g['rows']]
        # Existing parser omits 3PA; read it directly, keyed by game/player.
        tpa = {}
        for folder in [ROOT/'data/raw/nba_box', ROOT/'data/raw/nba_v2/box']:
            for p in folder.glob('*.json'):
                d=json.loads(p.read_text())
                for t in d.get('players',[]):
                    for s in t.get('statistics',[])[:1]:
                        for a in s.get('athletes',[]):
                            v=dict(zip(s.get('keys',[]), a.get('stats',[])))
                            x=v.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted','0-0')
                            if a.get('athlete',{}).get('id'):tpa[(str(d['id']),str(a['athlete']['id']))]=float(str(x).split('-')[-1])
        for r in rows:
            r['usage']=r['fga']+.44*r['fta']+r['turnovers']; r['tpa']=tpa.get((r['gid'],r['pid']),0);r['pra']=r['points']+r['rebounds']+r['assists']
    elif lg == 'nfl':
        from core import load
        d,_=load(); rows=d.rename(columns={'player_id':'pid','game_id':'gid','player_display_name':'name'}).to_dict('records')
        rows=[r for r in rows if r['position'] in ('WR','TE','RB')]
    else:
        from core import load
        games,toi_stats,_=load();rows=[]
        for game in games:
            for side in ('awayTeam','homeTeam'):
                for group in ('forwards','defense'):
                    for player in game['playerByGameStats'][side].get(group,[]):
                        toi=player.get('toi','0:00').split(':');minutes=float(toi[0])+float(toi[1])/60
                        if minutes<=0:continue
                        pp=toi_stats.get((game['id'],player['playerId']),{}).get('ppTimeOnIce',0)/60
                        rows.append(dict(pid=player['playerId'],gid=game['id'],date=game['gameDate'],team=game[side]['abbrev'],name=player['name']['default'],position=player.get('position','D' if group=='defense' else 'C'),toi=minutes,pp=pp,sog=player.get('sog',0),starter=0))
    for r in rows: r['pid']=str(r['pid']);r['gid']=str(r['gid'])
    return rows


def panel(rows, lg):
    """Only current participant IDs are consulted; all numeric features are prior."""
    hist=defaultdict(list); games=defaultdict(list); pairs=defaultdict(lambda:[0.,0]); out=[]
    keys=WORK[lg]; exposure=keys[0] if lg!='nfl' else 'snap'; threshold={'nba':15,'nfl':.3,'nhl':10}[lg]
    stats=list(MARKETS[lg].values())
    for day,batch in groupby(sorted(rows,key=lambda r:(r['date'],r['gid'])),key=lambda r:r['date']):
        batch=list(batch); updates=[]
        for (gid,team),group in groupby(sorted(batch,key=lambda r:(r['gid'],r['team'])),key=lambda r:(r['gid'],r['team'])):
            current=list(group); active={r['pid'] for r in current}
            prior=[]
            for (t,pid),h in hist.items():
                if t!=team or (pd.Timestamp(day)-pd.Timestamp(h[-1]['date'])).days>90:continue
                if not rotation(h,games[team],exposure,threshold):continue
                z={k:float(np.mean([x.get(k,0) for x in h[-5:]])) for k in keys+stats+['starter']}
                z.update(pid=pid,position=h[-1]['position']); prior.append(z)
            absent=[p for p in prior if p['pid'] not in active]; survivors=[p for p in prior if p['pid'] in active]
            rank=sorted(prior,key=lambda p:p[{'nba':'usage','nfl':'targets','nhl':'toi'}[lg]],reverse=True)[:2]
            for r in current:
                own=next((p for p in prior if p['pid']==r['pid']),None)
                if own is None:continue
                f=dict(pid=r['pid'],gid=gid,date=day,top_out=any(p in rank for p in absent),absent_ids=[p['pid'] for p in absent])
                for k in keys:
                    f['vac_'+k]=sum(p[k] for p in absent)
                    f['alloc_'+k]=sum(allocation(own,survivors,p,k) for p in absent)
                    f['own_'+k]=own[k]
                if lg=='nba':
                    f['vac_usage_share']=sum(p['usage'] for p in absent)/max(sum(p['usage'] for p in prior),.01)
                share_key={'nba':'usage','nfl':'targets','nhl':'toi'}[lg]
                f['own_share']=own[share_key]/max(sum(p[share_key] for p in prior),.01)
                f['overlap']=sum(p['position']==own['position'] for p in absent); f['count']=len(absent);f['starter']=own['starter']
                for stat in stats:
                    # Pair residual split shrunk to position-overlap workload prior (20 pseudo games).
                    prior_effect=sum(allocation(own,survivors,p,exposure) for p in absent)*own[stat]/max(own[exposure],.01)
                    effects=[]
                    for p in absent:
                        on=pairs[(team,r['pid'],p['pid'],stat,False)]; off=pairs[(team,r['pid'],p['pid'],stat,True)]
                        effects.append((off[0]-off[1]*on[0]/max(on[1],1))/(off[1]+20))
                    f['eb_'+stat]=prior_effect*20/(20+sum(pairs[(team,r['pid'],p['pid'],stat,True)][1] for p in absent))+sum(effects)
                    for p in prior:
                        if p['pid']!=r['pid']:updates.append(((team,r['pid'],p['pid'],stat,p['pid'] not in active),float(r.get(stat,0))-own[stat]))
                out.append(f)
            games[team].append(gid)
        for key,v in updates:pairs[key][0]+=v;pairs[key][1]+=1
        for r in batch:hist[(r['team'],r['pid'])].append(r)
    return pd.DataFrame(out)


def snapshot_status(lg, roster, now=None, db_path=None):
    """Map fresh latest player statuses to roster IDs; ambiguous names fail closed."""
    from models.harness import norm_name
    from recorder.storage import path
    now=now or datetime.now(timezone.utc); filename=Path(db_path or path())
    empty=dict(absent=[],questionable=[],flags=['vacated: snapshots missing/stale (>12h)'])
    if not filename.exists():return empty
    try:
        with sqlite3.connect(f'file:{filename}?mode=ro',uri=True) as c:
            c.row_factory=sqlite3.Row
            rows=c.execute('SELECT * FROM injury_snapshot WHERE league=? ORDER BY fetched_at DESC,id DESC',(lg,)).fetchall()
    except sqlite3.Error:return empty
    teamkey=lambda t: ''.join(c for c in t.casefold() if c.isalnum())
    latest={}; fresh=False
    for row in rows:
        try:stamp=datetime.fromisoformat(row['fetched_at'].replace('Z','+00:00'))
        except (ValueError,TypeError):continue
        if stamp.tzinfo is None:stamp=stamp.replace(tzinfo=timezone.utc)
        age=(now-stamp).total_seconds()
        if age<0 or age>43200:continue
        fresh=True; latest.setdefault((teamkey(row['team']),norm_name(row['player'])),row['status'].casefold())
    if not fresh:return empty
    out=dict(absent=[],questionable=[],flags=[])
    for r in roster:
        name=norm_name(r['name']); matches=[s for (t,n),s in latest.items() if n==name and t in (teamkey(r['team']),teamkey(r.get('team_name',r['team'])))]
        if not matches:continue
        if sum(norm_name(x['name'])==name for x in roster)!=1:continue
        status=matches[0]
        if status in ('out','doubtful'):out['absent'].append(str(r['pid']))
        if status=='questionable':out['questionable'].append(str(r['pid']));out['flags'].append('vacated: Questionable '+r['name']+' (no adjustment)')
    return out


def runtime_block(league, market):
    """Real-close demotions persist across report regeneration and promotion."""
    path=ROOT/'models/lab/artifacts/vacated_runtime_policy.json'
    if not path.exists():return None
    for row in json.loads(path.read_text()).get('blocked_markets',[]):
        if row['sport']==league and row['market']==market:return row['reason']
    return None


def runtime_delta(lg, market, features, status, artifact=None):
    """Rejected/unavailable markets return bit-identical zero adjustment."""
    if artifact is None:
        p=ROOT/'models/lab/artifacts'/f'vacated_{lg}_{market}.json'
        artifact=json.loads(p.read_text()) if p.exists() else {}
    if runtime_block(lg,market) or artifact.get('status')!='kept' or status['flags'] and not status['absent']:return 0.
    return float(sum((features.get(k,0)-c)/s*b for k,c,s,b in zip(artifact['columns'],artifact['center'],artifact['scale'],artifact['coefficients']))) if status['absent'] else 0.


def evaluate(lg):
    from models.lab.run import metrics, correction
    from scipy.stats import ttest_1samp
    sys.path[:0]=[str(ROOT/f'models/v2/{lg}'),str(ROOT/'models/v2/market')]
    from v3_runner import folds,market_frame
    from p0 import Core,NFLCore,ResidualCore
    cache=ROOT/f'data/vacated_{lg}_features.pkl'
    if cache.exists():features=pd.read_pickle(cache)
    else:
        features=panel(raw(lg),lg);features.to_pickle(cache)
    df=pd.read_pickle(ROOT/f'models/v2/{lg}/artifacts/p0/features.pkl.gz');result_path=ROOT/f'data/vacated_{lg}.json'
    results=json.loads(result_path.read_text()) if result_path.exists() else []
    if lg=='nba':
        import modeling
        modeling.FIXED['pra']=[19.5,29.5,39.5,49.5]
    for mk,stat in MARKETS[lg].items():
        asof='features_asof' if lg=='nfl' else 'asof'
        if not (df[asof].astype(str)<df.date.astype(str)).all():raise ValueError('Non-pregame baseline feature timestamp')
        saved=pickle.load(open(ROOT/f'models/v2/{lg}/artifacts/p0/{mk}.pkl','rb'))
        z=market_frame(df,lg,mk,stat);z['pid']=z['player_id'].astype(str) if lg=='nfl' else z.pid.astype(str);z['gid']=z['game_id'].astype(str) if lg=='nfl' else z.gid.astype(str)
        z=z.merge(features,on=['date','pid','gid'],how='left',validate='many_to_one')
        cols=[c for c in features if c.startswith(('vac_','alloc_','own_'))]+['count','overlap','starter','eb_'+stat]
        z[cols]=z[cols].fillna(0);z['top_out']=z.top_out.fillna(False).astype(bool)
        for method in ['eb','learned']:
            if any(r['market']==mk and r['method']==method for r in results):continue
            evaluations=[]
            for hold in [False,True]:
                pieces=[]
                for name,tr,va in folds(z,lg,hold):
                    if tr.empty or va.empty:continue
                    import copy
                    fold_cache=ROOT/f'data/vacated_fold_{lg}_{mk}_{name}.pkl'
                    if fold_cache.exists():
                        with fold_cache.open('rb') as fp:model,tm,mu=pickle.load(fp)
                    else:
                        model=copy.deepcopy(saved).fit(tr);tm=model.mean(tr);mu=model.mean(va)
                        with fold_cache.open('wb') as fp:pickle.dump((model,tm,mu),fp)
                    # Current production includes the approved role trend correction, refit train-only.
                    from models.lab.projection import config
                    cfg=config(lg,mk)
                    if cfg:
                        cc=cfg['columns'];td,_=correction(tr[cc].to_numpy(float),tr.y.to_numpy()-tm,tr[cc].to_numpy(float));vd,_=correction(tr[cc].to_numpy(float),tr.y.to_numpy()-tm,va[cc].to_numpy(float));tm=np.maximum(.01,tm+td);mu=np.maximum(.01,mu+vd)
                    if method=='eb':
                        x=tr[['eb_'+stat]].to_numpy(float);v=va[['eb_'+stat]].to_numpy(float)
                    else:x=tr[cols].to_numpy(float);v=va[cols].to_numpy(float)
                    delta,_=correction(x,tr.y.to_numpy()-tm,v)
                    # No absence => no correction, including the fitted intercept.
                    delta=np.where(va['count'].to_numpy()>0,delta,0);after=np.maximum(.01,mu+delta)
                    pieces.append(pd.DataFrame(dict(date=va.date,y=va.y,line=va.line,mu=mu,after=after,sd=max(np.std(tr.y-tm),.1),pb=model.dist.sf(va.line.to_numpy(),mu),pa=model.dist.sf(va.line.to_numpy(),after),top=va.top_out)))
                a=pd.concat(pieces,ignore_index=True); evaluations.append(a)
            summaries=[summarize(a) for a in evaluations]
            a=evaluations[0];_,b=metrics(a.y.values,a.mu.values,a.line.values,a.sd.values,a.pb.values);_,c=metrics(a.y.values,a.after.values,a.line.values,a.sd.values,a.pa.values)
            daily=pd.DataFrame(dict(date=a.date,lift=b-c)).groupby('date').lift.mean();pv=float(ttest_1samp(daily,0,alternative='greater').pvalue) if daily.std()>0 else 1.
            results.append(dict(sport=lg,market=mk,method=method,p_value=pv,discovery=summaries[0],confirmation=summaries[1],full=summarize(pd.concat(evaluations)),confidence='low',status='pending'))
            result_path.write_text(json.dumps(results,allow_nan=False))
            print(lg,mk,method,flush=True)
    (ROOT/f'data/vacated_{lg}.json').write_text(json.dumps(results,allow_nan=False))


def summarize(a):
    from models.lab.run import metrics
    def one(d):
        if d.empty:return {'n':0}
        b,_=metrics(d.y.values,d.mu.values,d.line.values,d.sd.values,d.pb.values);c,_=metrics(d.y.values,d.after.values,d.line.values,d.sd.values,d.pa.values)
        daily=[]
        for date,g in d.groupby('date'):
            llb=-(g.y>g.line).astype(float)*np.log(np.clip(g.pb,1e-6,1-1e-6))-(g.y<=g.line).astype(float)*np.log(np.clip(1-g.pb,1e-6,1-1e-6))
            lla=-(g.y>g.line).astype(float)*np.log(np.clip(g.pa,1e-6,1-1e-6))-(g.y<=g.line).astype(float)*np.log(np.clip(1-g.pa,1e-6,1-1e-6))
            daily.append([len(g),sum(abs(g.y-g.mu)-abs(g.y-g.after)),sum(llb-lla),sum((g.pa>=.5)==(g.y>g.line)),sum(g.y-g.mu),sum(g.y-g.after)])
        daily=np.array(daily);rng=np.random.default_rng(1729);boots=[]
        for _ in range(500):
            s=daily[rng.integers(len(daily),size=len(daily))].sum(axis=0);boots.append(s[1:]/s[0])
        ci=np.quantile(boots,[.025,.975],axis=0).T.tolist()
        return dict(n=len(d),before=b,after=c,residual_before=float((d.y-d.mu).mean()),residual_after=float((d.y-d.after).mean()),ci95=dict(zip(['mae_lift','logloss_lift','hit_rate','residual_before','residual_after'],ci)))
    return dict(all=one(a),top_out=one(a[a.top]))


def report():
    from models.lab.run import bh
    rows=sum([json.loads((ROOT/f'data/vacated_{lg}.json').read_text()) for lg in MARKETS],[])
    prior=json.loads((ROOT/'research/signal_lab_results.json').read_text())['clues']
    qs=bh([r['p_value'] for r in prior+rows])[len(prior):]
    for r,q in zip(rows,qs):
        r['q_value']=q;d=r['discovery']['all'];c=r['confirmation']['all']
        passed=q<=.1 and all(d['after'][k]<d['before'][k] for k in ['mae','rmse','logloss','brier']) and all(c['after'][k]<c['before'][k] for k in ['mae','logloss','brier','ece'])
        r['status']='kept' if passed else 'rejected'
    notes=['PROXY ASSUMPTION: a rotation player absent/DNP/inactive in a box score is treated as known pre-game; most outs are announced pregame. This includes unannounced scratches and noninjury absences, so live edge confidence is unknown.', 'Rotation: prior 5 appearances average >=15 NBA minutes / .30 NFL offensive snap share / 10 NHL TOI minutes, appeared in >=3 of last 5 team games; latest appearance within 90 days. Transfers and inactive roster membership are imperfectly observed. Current remaining-player statistics never enter features. Prior position and starter rate only. Date-batched updates.', 'EB: teammate on/off residual splits with 20 pseudo-game shrinkage toward position-overlap workload priors. Shares are relative to prior eligible rotation workload. Learned: ridge penalty 100 on prior shares/workloads, allocated volume, overlap, prior starter rate, count and EB estimate. No absence => zero adjustment. Intercepts and own-workload controls can correct generic model bias; this is predictive association, not a causal teammate effect.', 'Current saved production family refitted in expanding lab folds, plus train-only refit of currently promoted role correction. Identical rows before/after (including nonrotation rows with zero candidate adjustment). NBA/NHL discovery 2024 season and confirmation 2025; NFL discovery 2021–24 and confirmation 2025. Family selection previously saw discovery data.', 'SYNTHETIC lines: floor prior 10 appearance mean + .5; NFL uses the existing lab recent-average line. Native train-fit probability distributions. This original synthetic stage used no historical odds; real closing proxies are evaluated separately below. Hit rate all decisions; -110 break-even 52.38095% (approximately 52.4%).', 'BH q=.10 uses one-sided paired log-loss t tests on equal-weight game-date clusters and includes both methods/all markets AND the prior signal lab family. Discovery must improve MAE/RMSE/log loss/Brier; later confirmation MAE/log loss/Brier/ECE. 500 deterministic game-date cluster bootstrap replicates; percentile 95% CIs. Full pools discovery and confirmation descriptively; selection uses discovery only.', 'NHL PP TOI is available in cached complete_stats where populated; missing PP TOI is zero, not proven no power-play role. NFL weekly stats omit some zero-touch active players: inferred absence may be participation censoring. Confidence in proxy effects low; live betting profitability unknown.']
    for r in rows:
        if runtime_block(r['sport'],r['market']):
            r['synthetic_status']=r['status'];r['status']='research-only; real-close subset gate failed';r['runtime_selected']=False
    promote_winners(rows)
    notes.append('Runtime selected: '+(', '.join(r['sport']+'/'+r['market']+' '+r['method'] for r in rows if r.get('runtime_selected')) or 'none')+'. Selection uses lower discovery log loss among methods passing both gates. Other markets receive zero adjustment. Native distribution export follows the adjusted mean. Snapshot statuses are latest per normalized name/team and mapped to roster IDs; Out/Doubtful absent, Questionable flagged only. Missing or >12h statuses fail closed. Frozen base family/cutoff must match. Rerun with python3 -m models.lab.vacated; intermediate fold predictions and method results are checkpointed under data/vacated_*; delete those checkpoints to perform a fresh study.')
    out=dict(protocol='vacated usage proxy v1',assumptions=notes,markets=rows)
    previous_path=ROOT/'research/vacated_usage_results.json'
    if previous_path.exists():
        previous=json.loads(previous_path.read_text())
        if 'real_closing_lines' in previous:out['real_closing_lines']=previous['real_closing_lines']
    (ROOT/'research/vacated_usage_results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    lines=['# Vacated usage results','',*notes,'','| Market / method | N | MAE before → after | LL before → after | Brier before → after | ECE before → after | Hit before → after | q | Verdict |','|---|---:|---|---|---|---|---|---:|---|']
    if any(runtime_block(r['sport'],r['market']) for r in rows):lines[2:2]=['**Runtime override from real closes: NBA PRA is research-only; zero live vacated adjustment.**','']
    for r in rows:
        a=r['full']['all'];b,c=a['before'],a['after'];lines.append(f"| {r['sport']}/{r['market']} {r['method']} | {a['n']} | "+' | '.join(f'{b[k]:.5f} → {c[k]:.5f}' for k in ['mae','logloss','brier','ece','hit_rate'])+f" | {r['q_value']:.4g} | {r['status']}; low |")
    lines+=['','## Top-2 prior usage / targets / TOI teammate absent','','| Market / method | N | Residual before → after | MAE lift [95% CI] | LL lift [95% CI] | Hit [95% CI] vs 52.4% |','|---|---:|---|---|---|---|']
    for r in rows:
        a=r['full']['top_out'];b,c=a['before'],a['after'];ci=a['ci95'];lines.append(f"| {r['sport']}/{r['market']} {r['method']} | {a['n']} | {a['residual_before']:.4f} → {a['residual_after']:.4f} | {b['mae']-c['mae']:.5f} {ci['mae_lift']} | {b['logloss']-c['logloss']:.5f} {ci['logloss_lift']} | {c['hit_rate']:.3%} {ci['hit_rate']} |")
    lines+=['','## Later confirmation gates','','| Market / method | N | MAE before → after | LL before → after | Brier before → after | ECE before → after | Runtime selected |','|---|---:|---|---|---|---|---|']
    for r in rows:
        a=r['confirmation']['all'];b,c=a['before'],a['after'];lines.append(f"| {r['sport']}/{r['market']} {r['method']} | {a['n']} | "+' | '.join(f'{b[k]:.6f} → {c[k]:.6f}' for k in ['mae','logloss','brier','ece'])+f" | {r.get('runtime_selected',False)} |")
    lines+=['','All full-sample and subset residual/hit/lift confidence intervals and discovery/confirmation metrics are in the JSON. Rejected markets have no runtime artifact and receive zero adjustment.']
    report_path=ROOT/'research/VACATED_USAGE_RESULTS.md'
    real_section=''
    if report_path.exists() and '\n## Vs real closing lines' in report_path.read_text():real_section='\n## Vs real closing lines'+report_path.read_text().split('\n## Vs real closing lines',1)[1]
    report_path.write_text('\n'.join(lines)+'\n'+real_section)

def promote_winners(rows):
    """One artifact per market; choose surviving method by discovery LL only."""
    import subprocess
    for lg in MARKETS:
        for market in MARKETS[lg]:
            if runtime_block(lg,market):continue
            winners=[r for r in rows if r['sport']==lg and r['market']==market and r['status']=='kept']
            if not winners:
                stale=ROOT/'models/lab/artifacts'/f'vacated_{lg}_{market}.json'
                if stale.exists():stale.unlink()
                continue
            winner=min(winners,key=lambda r:r['discovery']['all']['after']['logloss'])
            subprocess.run([sys.executable,'-m','models.lab.vacated','promote',lg,market,winner['method']],cwd=ROOT,check=True)
            for r in winners:r['runtime_selected']=r is winner


def promote(lg, market, method):
    if runtime_block(lg,market):raise ValueError('Real-close demotion blocks runtime promotion: '+runtime_block(lg,market))
    from models.lab.run import correction
    from models.lab.projection import apply as signal_mean
    sys.path[:0]=[str(ROOT/f'models/v2/{lg}'),str(ROOT/'models/v2/market')]
    from v3_runner import market_frame
    from p0 import Core,NFLCore,ResidualCore
    if lg=='nba':
        import modeling
        modeling.FIXED['pra']=[19.5,29.5,39.5,49.5]
    model=pickle.load(open(ROOT/f'models/v2/{lg}/artifacts/p0/{market}.pkl','rb'))
    df=pd.read_pickle(ROOT/f'models/v2/{lg}/artifacts/p0/features.pkl.gz')
    z=market_frame(df,lg,market,MARKETS[lg][market]);z['pid']=(z.player_id if lg=='nfl' else z.pid).astype(str);z['gid']=(z.game_id if lg=='nfl' else z.gid).astype(str)
    f=pd.read_pickle(ROOT/f'data/vacated_{lg}_features.pkl')
    cols=([c for c in f if c.startswith(('vac_','alloc_','own_'))]+['count','overlap','starter'] if method=='learned' else [])+['eb_'+MARKETS[lg][market]]
    z=z.merge(f,on=['date','pid','gid'],how='left',validate='many_to_one');z=z[z.date<=model.train_max_date];z[cols]=z[cols].fillna(0)
    # Frozen current role correction, with its genuine operational coefficients.
    mu=signal_mean(model,z,lg,market,'9999-01-01')
    x=z[cols].to_numpy(float);_,b=correction(x,z.y.to_numpy()-mu,x)
    scale=x.std(axis=0);scale=np.where(scale>1e-8,scale,1.)
    cfg=dict(status='kept',method=method,columns=cols,center=x.mean(axis=0).tolist(),scale=scale.tolist(),coefficients=b[1:].tolist(),intercept=float(b[0]),train_max_date=str(z.date.max()),base_family=model.family,base_train_max_date=model.train_max_date)
    (ROOT/'models/lab/artifacts'/f'vacated_{lg}_{market}.json').write_text(json.dumps(cfg,indent=2,allow_nan=False)+'\n')


def prepare_daily(lg, roster, date):
    """Build winner features once from historical data and explicit fresh statuses."""
    status=snapshot_status(lg,roster)
    context=dict(status=status,features={},roster=roster)
    active=any(json.loads(p.read_text()).get('status')=='kept' and not runtime_block(lg,p.stem[len('vacated_'+lg+'_'):]) for p in (ROOT/'models/lab/artifacts').glob(f'vacated_{lg}_*.json'))
    if not status['absent'] or not active:
        return context
    members={(r['team'],str(r['pid'])) for r in roster}
    history=[r for r in raw(lg) if r['date']<date and (r['team'],str(r['pid'])) in members]
    latest={(r['team'],str(r['pid'])):r for r in history}
    future=[]
    for r in roster:
        if str(r['pid']) in status['absent']:continue
        prior=latest.get((r['team'],str(r['pid'])))
        if prior is None:continue
        future.append(dict(prior,date=date,gid='live_'+r['team'],pid=str(r['pid'])))
    if future:
        f=panel(history+future,lg)
        context['features']={str(r['pid']):r for r in f[f.date==date].to_dict('records')}
    return context


def adjust_daily(model, means, lg, market, date, context, ids):
    """Apply only materialized winners before native distribution export."""
    path=ROOT/'models/lab/artifacts'/f'vacated_{lg}_{market}.json'
    cfg=json.loads(path.read_text()) if path.exists() else {}
    valid=(not runtime_block(lg,market) and cfg.get('status')=='kept' and cfg.get('base_family')==getattr(model,'family',None)
           and cfg.get('base_train_max_date')==getattr(model,'train_max_date',None)
           and date>cfg.get('train_max_date',date))
    values=np.asarray(means,dtype=float).copy();metadata=[]
    for i,pid in enumerate(ids):
        f=context['features'].get(str(pid),{});status=context['status'];flags=list(status['flags']);delta=0.
        if valid and f.get('count',0)>0 and str(pid) not in status['absent']:
            delta=runtime_delta(lg,market,f,status,cfg)
            delta+=cfg.get('intercept',0.)
            delta=max(.01,values[i]+delta)-values[i];values[i]+=delta
            names=[r['name'] for r in context['roster'] if str(r['pid']) in f.get('absent_ids',[])]
            volume=f.get('alloc_minutes',f.get('alloc_toi',f.get('alloc_snap',0)))
            unit={'nba':'min','nhl':'TOI','nfl':'snap share'}[lg]
            workload='usage' if lg=='nba' else 'targets' if lg=='nfl' else 'PP TOI'
            amount=f.get('alloc_usage',f.get('alloc_targets',f.get('alloc_pp',0)))
            flags.append(f"vacated: +{volume:.2f} {unit} / +{amount:.2f} {workload} from {', '.join(names)}")
        if runtime_block(lg,market):flags.append('vacated: research-only after real-close evaluation; no adjustment')
        elif cfg and not valid:flags.append('vacated: artifact mismatch/cutoff; no adjustment')
        metadata.append(dict(vacated_adj=float(delta),flags=flags))
    return values,metadata


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='promote':promote(*sys.argv[2:])
    elif len(sys.argv)>1:evaluate(sys.argv[1])
    else:
        import subprocess
        for lg in MARKETS:subprocess.run([sys.executable,'-m','models.lab.vacated',lg],check=True,cwd=ROOT)
        report()
