import collections, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd

D=Path('research/model_continuous/round_216')
SRC=Path('research/model_continuous/round_210/rows.jsonl')
PANEL=Path('data/nba_factors/player_features.pkl')
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''): h.update(block)
    return h.hexdigest()
def team(x): return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(x,x)
src=[json.loads(x) for x in SRC.read_text().splitlines()]
panel=pd.read_pickle(PANEL)[['gid','pid','team','date','min','pm']].copy()
panel.gid=panel.gid.astype(str); panel.pid=panel.pid.astype(str); panel.team=panel.team.map(team)
panel['date']=pd.to_datetime(panel['date'],errors='coerce').dt.strftime('%Y-%m-%d')
panel['min']=pd.to_numeric(panel['min'],errors='coerce'); panel['pm']=pd.to_numeric(panel['pm'],errors='coerce')
lookup={(g,t):z for (g,t),z in panel.groupby(['gid','team'],sort=False)}
rows=[]; excluded=[]; reasons=collections.Counter()
for r in src:
    prior=[]; matched=set(map(str,r['matched_out'].values())); minutes=0.; pm=0.
    for gid in r['prior_games']:
        z=lookup.get((str(gid),r['team']))
        if z is None: reasons['missing_team_game']+=1; continue
        if z.pid.duplicated().any(): reasons['duplicate_player']+=1; continue
        if z.date.isna().any() or not (z.date<r['game_date']).all(): reasons['invalid_date']+=1; continue
        if (~np.isfinite(z['min'])).any() or (z['min']<0).any(): reasons['invalid_minutes']+=1; continue
        z=z[z['min']>0]
        if len(z)<5 or (~np.isfinite(z['pm'])).any(): reasons['invalid_positive_player_records']+=1; continue
        gm=float(z['min'].sum()); gp=float(z[z.pid.isin(matched)]['pm'].sum()); ids=sorted(z[z.pid.isin(matched)].pid.tolist())
        prior.append({'gid':str(gid),'minutes':gm,'out_pm':gp,'matched_ids_present':ids}); minutes+=gm; pm+=gp
    if len(prior)<5 or minutes<200:
        excluded.append({'ticker':r['ticker'],'side':r['side'],'valid_games':len(prior),'minutes':minutes}); continue
    x=48*pm/minutes; s=1 if r['side']=='yes' else -1
    row={k:r[k] for k in ('ticker','side','game','game_date','team','player_id','p','ask','hit','matched_out','unmatched_out','report_utc','start_utc')}
    row.update(prior=prior,minutes=minutes,out_pm=pm,x=x,plus=float(np.clip(r['p']+s*.03*np.clip(x/10,-1,1),.001,.999)),minus=float(np.clip(r['p']-s*.03*np.clip(x/10,-1,1),.001,.999)))
    rows.append(row)
y=np.array([r['hit'] for r in rows]); games=sorted({r['game'] for r in rows}); losses={}; metrics={}; paired={}
for k in ['p','ask','plus','minus']:
    p=np.array([r[k] for r in rows]); q=np.clip(p,.001,.999)
    losses[k]={'brier':(p-y)**2,'logloss':-y*np.log(q)-(1-y)*np.log1p(-q)}
    metrics[k]={'mean':float(p.mean()),**{n:float(v.mean()) for n,v in losses[k].items()}}
rng=np.random.default_rng(216); idx=rng.integers(0,len(games),size=(5000,len(games))) if len(games)>=10 else None
for a,b in [('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')]:
    for name in ('brier','logloss'):
        delta=losses[a][name]-losses[b][name]; result={'mean':float(delta.mean())}
        if idx is not None:
            sums=np.array([sum(delta[i] for i,r in enumerate(rows) if r['game']==g) for g in games]); ns=np.array([sum(r['game']==g for r in rows) for g in games]); result['ci95']=np.percentile(sums[idx].sum(axis=1)/ns[idx].sum(axis=1),[2.5,97.5]).tolist()
        paired[a+'-'+b+'-'+name]=result
out={'input_sha256':{str(p):sha(p) for p in (D/'PREREG.md',SRC,PANEL)},'source_rows':len(src),'excluded':excluded,'history_exclusion_occurrences':dict(reasons),'n':len(rows),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(y.sum()),'yes':sum(r['side']=='yes' for r in rows),'no':sum(r['side']=='no' for r in rows),'unmatched_report_rows':sum(bool(r['unmatched_out']) for r in rows),'zero_x':sum(r['x']==0 for r in rows),'nonzero_x':sum(r['x']!=0 for r in rows),'any_out_in_history':sum(any(a['matched_ids_present'] for a in r['prior']) for r in rows),'x_range':[min(r['x'] for r in rows),max(r['x'] for r in rows)],'max_shift':max(abs(r['plus']-r['p']) for r in rows),'metrics':metrics,'paired':paired}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
(D/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,indent=2))
