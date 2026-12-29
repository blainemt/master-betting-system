"""Offline Wave D diagnostics. Writes only D_* outputs in this directory."""
import sys,json,sqlite3,hashlib
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from models.accuracy.served_a2 import oof_replay
RUN=Path(__file__).resolve().parent
PT=ZoneInfo('America/Los_Angeles')
FEATURES={'recent_stat':['form3','form5'],'opportunity_trend':['usage3','usage5'], 'snap_trend':['snap3','snap5'],'target_share_trend':['share3','share5'],'opponent_position':['defense'],'rest':['rest_days','short','bye'],'home':['at_home'],'new_team':['new_team']}
STATS={'receptions':'receptions','receiving_yards':'receiving_yards','rushing_yards':'rushing_yards'}

def dump(name,x):
 def default(v):
  if isinstance(v,np.generic):return v.item()
  raise TypeError(type(v))
 (RUN/name).write_text(json.dumps(x,indent=2,default=default,allow_nan=False)+'\n')

def prior_features():
 games=pd.read_csv(ROOT/'data/raw/nfl_games.csv',low_memory=False).set_index('game_id')
 w=pd.concat([pd.read_csv(p,low_memory=False) for p in sorted((ROOT/'data/raw').glob('nfl_week_*.csv'))],ignore_index=True)
 w=w[w.season_type.eq('REG') & w.game_id.isin(games.index)].drop_duplicates(['game_id','player_id']).copy()
 # Convert documented local Eastern kickoff to PT, rather than assuming UTC dates.
 def day(g):
  t=g.gametime if isinstance(g.gametime,str) else '13:00'
  return datetime.fromisoformat(str(g.gameday)+'T'+t).replace(tzinfo=ZoneInfo('America/New_York')).astimezone(PT).date().isoformat()
 dates={gid:day(g) for gid,g in games.iterrows()}
 w['date']=w.game_id.map(dates)
 raw=pd.read_pickle(ROOT/'data/projection_cache/nfl_raw.pkl').drop_duplicates(['gid','pid'])
 w=w.merge(raw[['gid','pid','snap_pct']],left_on=['game_id','player_id'],right_on=['gid','pid'],how='left',validate='one_to_one')
 w=w.sort_values(['player_id','date','game_id'])
 out=[]
 for pid,p in w.groupby('player_id',sort=False):
  for r in p.itertuples():
   prior=p[p.date.lt(r.date)]
   h=prior[prior.season.eq(r.season)]
   g=games.loc[r.game_id];home=r.team==g.home_team
   base=dict(gid=r.game_id,pid=pid,feature_date=r.date,at_home=float(home),new_team=float(len(prior)>0 and prior.team.iloc[-1]!=r.team),rest_days=float(g.home_rest if home else g.away_rest))
   base['short']=float(base['rest_days']<=5);base['bye']=float(base['rest_days']>=12)
   for stat in STATS:
    f=dict(base,stat_name=stat)
    for prefix,col in [('form',stat),('usage','carries' if stat=='rushing_yards' else 'targets'),('snap','snap_pct'),('share','target_share')]:
     a=pd.to_numeric(h[col],errors='coerce').dropna()
     for n in [3,5]:
      v=np.nan
      if len(a)>=3:
       recent=a.iloc[-n:];scale=a.std(ddof=0)+1 if prefix in ['form','usage'] else 1
       v=(recent.mean()-a.mean())*len(recent)/(len(recent)+5)/scale
      f[prefix+str(n)]=v
    out.append(f)
 f=pd.DataFrame(out)
 # Defense rates vs position. Shrink against strictly earlier league totals.
 defense=[]
 for stat in STATS:
  den='carries' if stat=='rushing_yards' else 'targets'
  a=w.groupby(['date','opponent_team','position'],as_index=False).agg(num=(stat,'sum'),den=(den,'sum')).sort_values('date')
  state={};ln=ld=0.
  requests=w[['game_id','player_id','date','opponent_team','position']].drop_duplicates()
  byday={day:x for day,x in requests.groupby('date')}
  for day in sorted(set(a.date)|set(requests.date)):
   for r in byday.get(day,pd.DataFrame()).itertuples():
    n,d=state.get((r.opponent_team,r.position),(0.,0.));league=ln/ld if ld else np.nan
    defense.append(dict(gid=r.game_id,pid=r.player_id,stat_name=stat,defense=(n+50*league)/(d+50)-league if ld else np.nan))
   for r in a[a.date.eq(day)].itertuples():
    n,d=state.get((r.opponent_team,r.position),(0.,0.));state[r.opponent_team,r.position]=(n+r.num,d+r.den);ln+=r.num;ld+=r.den
 return f.merge(pd.DataFrame(defense),on=['gid','pid','stat_name'],validate='one_to_one'),dict(weekly_rows=len(w),weekly_games=int(w.game_id.nunique()),weekly_dates=int(w.date.nunique()),min_date=w.date.min(),max_date=w.date.max())

def offset_fit_predict(train,test,cols):
 X=train[cols].to_numpy(float);T=test[cols].to_numpy(float)
 mean=X.mean(0);sd=X.std(0);sd[sd<1e-12]=1
 X=(X-mean)/sd;T=(T-mean)/sd
 y=train.y.to_numpy(float);p=np.clip(train.raw.to_numpy(float),.001,.999);off=np.log(p/(1-p));b=np.zeros(X.shape[1])
 for _ in range(30):
  q=1/(1+np.exp(-np.clip(off+X@b,-30,30)));grad=X.T@(q-y)+20*b;H=(X.T*(q*(1-q)))@X+20*np.eye(len(b));step=np.linalg.solve(H,grad);b-=step
  if np.max(np.abs(step))<1e-9:break
 p=np.clip(test.raw.to_numpy(float),.001,.999)
 return np.clip(1/(1+np.exp(-(np.log(p/(1-p))+np.clip(T@b,-.5,.5)))),.001,.999)

def reliability(y,p):
 bins=[]
 for k in range(10):
  ix=(p>=k/10)&((p<(k+1)/10) if k<9 else (p<=1))
  bins.append(dict(decile=k,n=int(ix.sum()),predicted=float(p[ix].mean()) if ix.any() else None,hit=float(y[ix].mean()) if ix.any() else None))
 ece=sum(b['n']*abs(b['predicted']-b['hit']) for b in bins if b['n'])/len(y)
 return dict(ece=ece,deciles=bins)

def interval_sums(a,gids):
 # A column: numerator for one metric, or total counts. Paired whole-game draws.
 keys,codes=np.unique(gids,return_inverse=True);sums=np.zeros((len(keys),a.shape[1]));np.add.at(sums,codes,a)
 rng=np.random.default_rng(10302026);vals=[]
 for _ in range(50):
  draw=rng.integers(0,len(keys),size=(100,len(keys)));t=sums[draw].sum(1);vals.append(t[:,:-1]/np.maximum(t[:,-1:],1))
 q=np.quantile(np.concatenate(vals),[.025,.975],axis=0)
 return q.T.tolist()

def metrics(d):
 y=d.y.to_numpy(float);b=np.clip(d.raw.to_numpy(float),.001,.999);p=d.candidate.to_numpy(float)
 lb=-(y*np.log(b)+(1-y)*np.log(1-b));lp=-(y*np.log(p)+(1-y)*np.log(1-p));gb=(b-y)**2-(p-y)**2;gl=lb-lp
 ci=interval_sums(np.c_[gb,gl,np.ones(len(d))],d.gid.to_numpy())
 sides={}
 for side in ['More','Less']:
  yy=y if side=='More' else 1-y;bb=b if side=='More' else 1-b;pp=p if side=='More' else 1-p
  boards=d[['gid','date','pid','line']].copy();boards['y']=yy;boards['b']=bb;boards['p']=pp
  old=boards.sort_values(['date','b','gid','pid','line'],ascending=[True,False,True,True,True]).groupby('date',sort=False).head(20)
  new=boards.sort_values(['date','p','gid','pid','line'],ascending=[True,False,True,True,True]).groupby('date',sort=False).head(20)
  agg=boards[['gid']].drop_duplicates().set_index('gid')
  for name,x in [('old',old),('new',new)]:
   v=x.groupby('gid').y.agg(['sum','count']);agg[name+'_sum']=v['sum'];agg[name+'_count']=v['count']
  agg=agg.fillna(0)
  # Ratios have separate denominators after resampling.
  ar=agg.to_numpy();rng=np.random.default_rng(10302026);diff=[]
  for _ in range(50):
   t=ar[rng.integers(0,len(ar),size=(100,len(ar)))].sum(1);diff.extend((t[:,2]/np.maximum(t[:,3],1)-t[:,0]/np.maximum(t[:,1],1)).tolist())
  sides[side]=dict(brier_before=float(np.mean((bb-yy)**2)),brier_after=float(np.mean((pp-yy)**2)),logloss_before=float(lb.mean()),logloss_after=float(lp.mean()),brier_gain=float(gb.mean()),brier_gain_ci=ci[0],logloss_gain=float(gl.mean()),logloss_gain_ci=ci[1],reliability_before=reliability(yy,bb),reliability_after=reliability(yy,pp),fixed_hit_before=float(yy.mean()),fixed_hit_after=float(yy.mean()),top20_n=len(old),top20_before=float(old.y.mean()),top20_after=float(new.y.mean()),top20_gain=float(new.y.mean()-old.y.mean()),top20_gain_ci=np.quantile(diff,[.025,.975]).tolist())
 return dict(n=len(d),games=int(d.gid.nunique()),dates=int(d.date.nunique()),first_date=d.date.min(),last_date=d.date.max(),sides=sides,loss_ci_pass=bool(ci[0][0]>0 and ci[1][0]>0),promoted=False,incumbent_certified=False)

def inventory():
 c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
 events={r['event_id']:dict(r) for r in c.execute('select * from events') if r['league'] in ['nfl','cfb']}
 rows=[dict(r) for r in c.execute("select * from pick_log where league in ('nfl','cfb')")]
 grades={(r['snapshot_id'],r['idx']):r['result'] for r in c.execute('select * from list_grades')}
 for s in c.execute('select * from list_snapshots'):
  for i,r in enumerate(json.loads(s['rows_json'])):
   if r.get('league') in ['nfl','cfb']:
    rows.append(dict(r,shown_at=s['created_at'],result=grades.get((s['id'],i))))
 first={};outcomes={};conflicts=set()
 def key(r):return (r.get('event_id'),r.get('player'),r.get('market'),r.get('selection'),r.get('line'))
 for r in rows:
  if r.get('result') not in ['win','loss']:continue
  k=key(r)
  if k in outcomes and outcomes[k]!=r['result']:conflicts.add(k)
  outcomes[k]=r['result']
 for r in sorted(rows,key=lambda x:x.get('shown_at') or '9999'):
  e=events.get(r.get('event_id'));p=r.get('model_prob');stamp=r.get('shown_at');k=key(r)
  if not e or not stamp or k in conflicts or k not in outcomes or not isinstance(p,(int,float)) or not 0<p<1:continue
  try:
   dt=datetime.fromisoformat(stamp.replace('Z','+00:00'));ko=datetime.fromisoformat(e['start_utc'].replace('Z','+00:00'))
   if dt>=ko:continue
  except (ValueError,TypeError):continue
  if 'placed_in_game' in str(r.get('flags')):continue
  if k not in first:first[k]=dict(event_id=e['event_id'],league=e['league'],date=ko.astimezone(PT).date().isoformat(),player=r.get('player'),market=r.get('market'),side=r.get('selection'),line=r.get('line'),p=p,y=int(outcomes[k]=='win'),model_version=r.get('model_version'),first_capture=stamp)
 c.close();saved=list(first.values());dump('D_SAVED_FORECASTS.json',saved)
 return dict(events=len(events),raw_records=len(rows),dedup_graded_pregame_model=len(saved),games=len({r['event_id'] for r in saved}),dates=sorted({r['date'] for r in saved}),by_league={lg:sum(r['league']==lg for r in saved) for lg in ['nfl','cfb']},conflicting_contracts=len(conflicts))

def main():
 features,cov=prior_features();dump('D_INVENTORY.json',dict(raw=cov,saved=inventory()))
 selection=json.loads((ROOT/'models/v2/nfl/results.json').read_text())
 result={};predictions=[]
 for stat in STATS:
  d=pd.read_pickle(ROOT/f'data/projection_cache/nfl_{stat}_scored.pkl').drop_duplicates(['gid','pid','market','line'])
  d=d[d.actual.ne(d.line)&d.y.isin([0,1])&d['asof'].notna()&(d['asof']<d.date)&d.team_asof.notna()&(d.team_asof<d.date)].copy()
  d,meta=oof_replay(d,'nfl',stat,selection['markets'][d.market.iloc[0]])
  d=d.merge(features[features.stat_name.eq(stat)].drop(columns='stat_name'),on=['gid','pid'],validate='many_to_one')
  if not d.feature_date.eq(d.date).all():raise ValueError('PT date mismatch')
  result[stat]=dict(reference=meta,incumbent_certified=False,input_n=len(d),features={})
  for name,cols in FEATURES.items():
   a=d[np.isfinite(d[cols]).all(axis=1)&d.raw.between(0,1)].copy();a['week']=pd.to_datetime(a.date).dt.to_period('W-SUN').astype(str);parts=[]
   for week,t in a[a.date.ge('2024-01-01')].groupby('week',sort=True):
    cutoff=(pd.Timestamp(t.date.min())-pd.Timedelta(days=3)).strftime('%Y-%m-%d');tr=a[a.date.lt(cutoff)]
    if len(tr)<100 or tr.gid.nunique()<20:continue
    t=t.copy();t['candidate']=offset_fit_predict(tr,t,cols);t['train_max_date']=tr.date.max();t['feature']=name;t['stat']=stat;parts.append(t)
   if not parts:result[stat]['features'][name]=dict(status='insufficient earlier training coverage',n=0,promoted=False);continue
   x=pd.concat(parts);x=x[(x.candidate-x.raw).abs()>1e-12]
   if x.empty:result[stat]['features'][name]=dict(status='no affected contracts',n=0,promoted=False);continue
   result[stat]['features'][name]=metrics(x)
   predictions+=x[['event_id','gid','pid','date','market','line','y','raw','candidate','train_max_date','feature','stat']].to_dict('records')
   print(stat,name,result[stat]['features'][name]['n'],flush=True)
 dump('D_RESULTS.json',result);dump('D_PREDICTIONS.json',predictions)
if __name__=='__main__':main()
