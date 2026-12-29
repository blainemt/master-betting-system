"""CFB v2 weekly shadow forecasts from prior-week results only."""
from collections import defaultdict
from pathlib import Path
import json
import numpy as np,pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from model import gt_probability
from build_cfb_v2 import data,rate,M,T
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
def mean(x):return float(np.mean(x)) if x else 0.
def cfb_v2_shadow(target,slate):
 past=data();current=data([2026]);known={g['event'] for g in current}
 # Later final game boxes are appended only once their dated summaries exist.
 from models.v2.cfb.data import parse_summary
 for path in (HERE/'cfb_summaries').glob('*.json'):
  try:
   gs,_=parse_summary(json.loads(path.read_text()))
   if not gs:continue
   g=gs[0]
   if not g['completed'] or g['event'] in known:continue
   g['teams'].sort(key=lambda t:not t['home']);g['odds']=[]
   for t in g['teams']:
    try:
     plays=float(t['stats'].get('totalOffensivePlays',65));t['plays']=plays if 20<=plays<=120 else 65.
    except (TypeError,ValueError):t['plays']=65.
   current.append(g);known.add(g['event'])
  except (KeyError,ValueError,TypeError,IndexError):continue
 target_week=(pd.Timestamp(target)-pd.Timedelta(days=pd.Timestamp(target).dayofweek)).strftime('%Y-%m-%d')
 current=[g for g in current if g['date']<target_week];all_teams={t['id'] for g in past+current+slate for t in g['teams']};ids=sorted(all_teams);ix={v:i for i,v in enumerate(ids)};n=len(ids)
 prior=np.zeros(2*n);prior_pace=np.full(n,65.)
 for season in range(2021,2026):
  oo,dd,pp,cc=rate([g for g in past if g['season']==season],ids,ix,prior,prior_pace);prior=.6*np.r_[oo,dd];prior_pace=65+.6*(pp-65)
 old=pd.read_parquet(HERE/'cfb_v2_features.parquet').sort_values(['date','event']);hist=defaultdict(list);homehist=defaultdict(list)
 source={g['event']:g for g in past}
 for r in old.itertuples():
  g=source[r.event];h,a=g['teams'];mr=r.margin-r.expected_m;tr=r.total-r.expected_t
  hist[h['id']].append({'date':g['date'],'m':mr,'t':tr});hist[a['id']].append({'date':g['date'],'m':-mr,'t':tr})
  if not g['neutral']:homehist[h['id']].append(mr)
 rivalry={frozenset(x['teams']) for x in json.loads((ROOT/'data/ref/rivalries_cfb.json').read_text())['pairs']}
 groups=defaultdict(list)
 for g in current:
  w=(pd.Timestamp(g['date'])-pd.Timedelta(days=pd.Timestamp(g['date']).dayofweek)).strftime('%Y-%m-%d');groups[w].append(g)
 groups[target_week]=slate;before=[];current_features=[];target_rows=[]
 for week,today in sorted(groups.items()):
  oo,dd,pace,count=rate(before,ids,ix,prior,prior_pace);rows=[]
  for g in today:
   ht,at=g['teams'];h=ix[ht['id']];a=ix[at['id']];hs=hist[ht['id']];aw=hist[at['id']];asof=max([q['date'] for q in hs+aw],default=None)
   if asof is not None and asof>=g['date']:raise ValueError('same-day CFB feature')
   hp=pace[h];ap=pace[a];eh=(.42+oo[h]-dd[a])*hp+(1.25 if not g['neutral'] else 0);ea=(.42+oo[a]-dd[h])*ap-(1.25 if not g['neutral'] else 0)
   hr=min(60,(pd.Timestamp(g['date'])-pd.Timestamp(hs[-1]['date'])).days) if hs else 7;ar=min(60,(pd.Timestamp(g['date'])-pd.Timestamp(aw[-1]['date'])).days) if aw else 7
   r={'event':g['event'],'date':g['date'],'features_asof':asof,'expected_m':eh-ea,'expected_t':eh+ea,'pace':(hp+ap)/2,'off_diff':oo[h]-oo[a],'def_diff':dd[h]-dd[a],'rest_diff':hr-ar,'rest_sum':hr+ar,'form3_diff':mean([q['m'] for q in hs[-3:]])-mean([q['m'] for q in aw[-3:]]),'form5_diff':mean([q['m'] for q in hs[-5:]])-mean([q['m'] for q in aw[-5:]]),'totalform3':(mean([q['t'] for q in hs[-3:]])+mean([q['t'] for q in aw[-3:]]))/2,'totalform5':(mean([q['t'] for q in hs[-5:]])+mean([q['t'] for q in aw[-5:]]))/2,'hfa_team':sum(homehist[ht['id']])/(len(homehist[ht['id']])+10),'neutral':int(g['neutral']),'rivalry':int(frozenset([ht.get('abbr'),at.get('abbr')]) in rivalry),'min_games':min(count[h],count[a])}
   if week<target_week:r.update({'margin':ht['score']-at['score'],'total':ht['score']+at['score']})
   rows.append(r)
  if week==target_week:target_rows=rows;continue
  for g,r in zip(today,rows):
   ht,at=g['teams'];mr=r['margin']-r['expected_m'];tr=r['total']-r['expected_t'];hist[ht['id']].append({'date':g['date'],'m':mr,'t':tr});hist[at['id']].append({'date':g['date'],'m':-mr,'t':tr})
   if not g['neutral']:homehist[ht['id']].append(mr)
  current_features.extend(rows);before.extend(today)
 train=pd.concat([old,pd.DataFrame(current_features)],ignore_index=True);train=train[train.date<target_week];test=pd.DataFrame(target_rows)
 if test.empty or len(train)<300:raise ValueError('CFB v2 has no target rows or training history')
 for label,cols in [('margin',M),('total',T)]:
  model=make_pipeline(StandardScaler(),Ridge(alpha=100));model.fit(train[cols],train[label]);resid=train[label].to_numpy()-model.predict(train[cols]);pool=np.mean(resid**2);early=train.min_games.to_numpy()<3
  s0=np.sqrt(((resid[early]**2).sum()+100*pool)/(early.sum()+100));s1=np.sqrt(((resid[~early]**2).sum()+100*pool)/((~early).sum()+100))
  test['mean_'+label]=model.predict(test[cols]);test['sd_'+label]=np.where(test.min_games<3,s0,s1)
 test['p_home_win']=gt_probability(test.mean_margin,test.sd_margin,0,no_ties=True);lookup={g['event']:g for g in slate}
 return [{'sport':'cfb','game_id':str(r.event),'start_utc':lookup[r.event]['start_utc'],'game':lookup[r.event]['label'],'features_asof':r.features_asof,'training_max_date':str(train.date.max()),'mean_margin':float(r.mean_margin),'sd_margin':float(r.sd_margin),'mean_total':float(r.mean_total),'sd_total':float(r.sd_total),'p_home_win':float(r.p_home_win),'min_prior_games':int(r.min_games),'model':'cfb_v2_ppp_ridge'} for r in test.itertuples()],{'prior_final_games':len(current),'training_games':len(train),'week_cutoff':target_week}
