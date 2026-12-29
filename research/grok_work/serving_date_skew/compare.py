"""Train/serve date skew check (paper only, writes nothing outside this folder).
Training dates games by box 'date'[:10] (UTC). predict_daily serves with until=<local slate date>
and make3(...,date=<local slate date>). Compare current serving vs UTC-consistent serving
(until/make date = the event's UTC start date) for the Nov 11 slate."""
import json,sys,pickle
from pathlib import Path
import numpy as np, pandas as pd
ROOT=Path('/workspace/master-betting'); H=ROOT/'models/v2/nba'
sys.path[:0]=[str(H),str(H.parent/'market'),str(ROOT)]
from data import scoreboard, regular_events
from features import load_games
from v3_features import build3
from modeling import predict
from models.lab.projection import apply as signal_mean
DATE=sys.argv[1] if len(sys.argv)>1 else '2026-11-11'
ev=regular_events(scoreboard(DATE)); games=load_games()
pred=json.load(open(ROOT/f'data/predictions/nba_{DATE}.json'))['players']
P=list(pred.values()) if isinstance(pred,dict) else pred
utc={str(e['id']):e['date'][:10] for e in ev}
_,s_old=build3(games,until=DATE,history_only=True)
_,s_new=build3(games,until=max(utc.values()),history_only=True)
sel=json.load(open(H/'results.json'))['markets']
B={m:pickle.load(open(H/'artifacts/v3'/(m+'.pkl'),'rb')) for m in sel if sel[m]['chosen'].startswith('v3_')}
rows=[];fo=[];fn=[]
for p in P:
    eid=str(p['event_id']); pid=str(p['athlete_id'])
    ev_=next(e for e in ev if str(e['id'])==eid); cc=ev_['competitions'][0]['competitors']
    me=next(c for c in cc if c['team']['abbreviation']==p['team']); opp=next(c for c in cc if c is not me)['team']['abbreviation']
    home=int(me['homeAway']=='home')
    a,_,_=s_old.make3(pid,p['team'],opp,home,DATE,[]); b,_,_=s_new.make3(pid,p['team'],opp,home,utc[eid],[])
    fo.append(a); fn.append(b)
    rows.append(dict(name=p['display'],team=p['team'],inj=p['injury_status'],hn_old=a['history_n'],hn_new=b['history_n'],
        rest_old=a['rest_days'],rest_new=b['rest_days'],b2b_old=a['back_to_back'],b2b_new=b['back_to_back']))
R=pd.DataFrame(rows); fo=pd.DataFrame(fo); fn=pd.DataFrame(fn)
for f in (fo,fn): f['pra_prior10']=f.points_prior10+f.rebounds_prior10+f.assists_prior10
pickle.dump((R,fo,fn),open(Path(__file__).parent/f'feat_{DATE}.pkl','wb'))
for m,b in B.items():
    R[m+'_old']=np.asarray(signal_mean(b,fo,'nba',m,DATE)); R[m+'_new']=np.asarray(signal_mean(b,fn,'nba',m,DATE))
R.to_csv(Path(__file__).parent/f'diff_{DATE}.csv',index=False)
act=R[R.inj.str.lower()!='out']
print('players',len(R),'non-out',len(act))
print('history_n changed',(act.hn_old!=act.hn_new).sum(),'| b2b old',int(act.b2b_old.sum()),'new',int(act.b2b_new.sum()),'| b2b mismatched',int((act.b2b_old!=act.b2b_new).sum()))
print(act.groupby('team')[['hn_old','hn_new','rest_old','rest_new','b2b_old','b2b_new']].median().to_string())
for m in B:
    d=act[m+'_new']-act[m+'_old']; rel=d/act[m+'_old'].clip(lower=0.5)
    print(m,'mean abs diff %.3f  p90 abs %.3f  mean signed %.3f  |rel|>5%%: %d'%(d.abs().mean(),d.abs().quantile(.9),d.mean(),(rel.abs()>.05).sum()))
