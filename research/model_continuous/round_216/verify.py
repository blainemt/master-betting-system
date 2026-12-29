import collections, hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_216')
src=[json.loads(s) for s in Path('research/model_continuous/round_210/rows.jsonl').read_text().splitlines()]
rows=[json.loads(s) for s in (D/'rows.jsonl').read_text().splitlines()]; result=json.loads((D/'results.json').read_text())
panel=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','team','date','min','pm']].copy()
panel['gid']=panel.gid.astype(str);panel['pid']=panel.pid.astype(str)
panel['team']=panel.team.replace({'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'})
panel['date']=pd.to_datetime(panel['date'],errors='coerce').dt.strftime('%Y-%m-%d')
groups={(g,t):z.to_dict('records') for (g,t),z in panel.groupby(['gid','team'])}
assert len(src)==len(rows)==result['n']==77
for a,b in zip(src,rows):
    assert all(a[k]==b[k] for k in ('ticker','side','game','game_date','team','player_id','p','ask','hit','matched_out','unmatched_out'))
    total=0.; impact=0.
    for gid,record in zip(a['prior_games'],b['prior']):
        assert str(gid)==record['gid']; z=groups[(str(gid),a['team'])]
        assert len({v['pid'] for v in z})==len(z)
        assert all(v['date'] is not None and v['date']<a['game_date'] and math.isfinite(float(v['min'])) and float(v['min'])>=0 for v in z)
        z=[v for v in z if float(v['min'])>0]; assert len(z)>=5 and all(math.isfinite(float(v['pm'])) for v in z)
        m=sum(float(v['min']) for v in z); out=set(map(str,a['matched_out'].values())); p=sum(float(v['pm']) for v in z if v['pid'] in out); ids=sorted(v['pid'] for v in z if v['pid'] in out)
        assert math.isclose(m,record['minutes'],abs_tol=1e-8) and p==record['out_pm'] and ids==record['matched_ids_present']
        total+=m;impact+=p
    assert len(b['prior'])>=5 and total>=200 and math.isclose(total,b['minutes'],abs_tol=1e-8) and impact==b['out_pm']
    x=48*impact/total; assert math.isclose(x,b['x'],abs_tol=1e-12)
    sign=1 if a['side']=='yes' else -1
    for key,d in [('plus',1),('minus',-1)]:
        q=max(.001,min(.999,a['p']+d*sign*.03*max(-1,min(1,x/10))))
        assert math.isclose(q,b[key],abs_tol=1e-12)
loss={}
for key in ('p','ask','plus','minus'):
    vals=[]
    for row in rows:
        p=row[key];y=row['hit'];q=max(.001,min(.999,p)); vals.append(((p-y)**2, -y*math.log(q)-(1-y)*math.log(1-q)))
    loss[key]=vals
    for j,metric in enumerate(('brier','logloss')):
        assert math.isclose(sum(v[j] for v in vals)/len(vals),result['metrics'][key][metric],abs_tol=1e-12)
    assert math.isclose(sum(row[key] for row in rows)/len(rows),result['metrics'][key]['mean'],abs_tol=1e-12)
games=sorted(set(r['game'] for r in rows));indices=np.random.default_rng(216).integers(0,len(games),size=(5000,len(games)))
for a,b in [('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')]:
    for j,name in enumerate(('brier','logloss')):
        delta=[loss[a][i][j]-loss[b][i][j] for i in range(len(rows))]; gs=[[delta[i] for i,r in enumerate(rows) if r['game']==g] for g in games]
        samples=[sum(sum(gs[k]) for k in idx)/sum(len(gs[k]) for k in idx) for idx in indices]
        rec=result['paired'][a+'-'+b+'-'+name]
        assert math.isclose(sum(delta)/len(delta),rec['mean'],abs_tol=1e-12)
        assert np.allclose(np.percentile(samples,[2.5,97.5]),rec['ci95'],atol=1e-12,rtol=0)
for file,h in result['input_sha256'].items():
    assert hashlib.sha256(Path(file).read_bytes()).hexdigest()==h
assert len(games)==result['games'] and len({r['game_date'] for r in rows})==result['dates'] and sum(r['hit'] for r in rows)==result['hits']
assert sum(bool(r['unmatched_out']) for r in rows)==result['unmatched_report_rows']
assert sum(r['x']!=0 for r in rows)==result['nonzero_x']
print(json.dumps({'verified_rows':len(rows),'history_occurrences':sum(len(r['prior']) for r in rows),'distinct_history_games':len({v['gid'] for r in rows for v in r['prior']}),'bootstrap_draws':len(indices),'paired_metrics':10,'input_hashes':len(result['input_sha256']),'status':'PASS'},indent=2))
