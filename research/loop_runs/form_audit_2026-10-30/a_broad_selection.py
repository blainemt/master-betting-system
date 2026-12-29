"""Fixed exclusion sensitivity on captured pregame Less pool; not eligibility replay."""
import json
from pathlib import Path
from collections import defaultdict
import pandas as pd
from a_nhl_form import conn,OUT,pt,norm_name,selection,metrics
from scripts.model_reliability import model_source
c=conn(Path('data/master.db'));seen={};missing=0
for rr in c.execute("select p.*,e.start_utc est from pick_log p join events e using(event_id) where p.selection='under' order by p.shown_at,p.id"):
 r=dict(rr)
 if not model_source(r):continue
 if not r['shown_at']<r['est'] or 'placed_in_game' in str(r.get('flags','')):continue
 key=(r['league'],r['event_id'],norm_name(r['player'] or ''),r['market'],r['line'])
 if key not in seen:seen[key]=r
 else:
  old=seen[key]
  if old['model_prob'] is None and r['model_prob'] is not None:
   grade={k:old[k] for k in ['result','actual','graded_at']};seen[key]=r
   if r['result'] not in ('win','loss') and grade['result'] in ('win','loss'):r.update(grade)
  elif old['result'] not in ('win','loss') and r['result'] in ('win','loss'):old.update(result=r['result'],actual=r['actual'],graded_at=r['graded_at'])
rows=[]
for r in seen.values():
 if r['result'] not in ('win','loss'):continue
 if r['model_prob'] is None:missing+=1;continue
 rows.append(dict(player=r['player'] or '',league=r['league'],event_id=str(r['event_id']),date=pt(r['est']),incumbent=r['cal_p'] if r['cal_p'] is not None else r['model_prob'],model_raw=r['model_prob'],y=int(r['result']=='win'),target=r['league']=='nhl' and str(r['market']).endswith('player_points') and r['line']==.5,captured_cal_p=r['cal_p'] is not None))
x=pd.DataFrame(rows);res=dict(source='Earliest model-bearing pregame pick_log Less; later terminal grade attached; cal_p if captured else raw. Not frozen BestN or validated-eligibility replay; missing source model/proxy labels remain a limitation.',missing_model=missing,all=metrics(x,'incumbent'),target=metrics(x[x.target],'incumbent'),exclude_target=selection(x,~x.target),by_league={})
for lg,a in x.groupby('league'):res['by_league'][lg]=dict(before=metrics(a,'incumbent'),exclude_target=selection(a,~a.target))
x.to_json(OUT/'A_broad_less_predictions.json',orient='records',indent=2);(OUT/'A_broad_selection.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n');print('broad',len(x),x.event_id.nunique(),x.date.nunique(),'target',int(x.target.sum()))
