"""Pregame NFL report-designation sensitivity. Publication time NOT certified."""
from collections import defaultdict
import pandas as pd
import numpy as np
from v4_replay import ROOT,CACHE,panel,load_spec,fit_recipe,shifted_mean,served_probability,dump,RUN,core
from v4_features import GROUPS
COLS=['n4_vacated_target_share','n4_vacated_carry_share','n4_top_target_out','n4_rb1_out','n4_recent_qb_out','n4_injury_report_coverage']

def injury_features(frame,raw,reports):
 report={k:set(x.loc[x.report_status.isin(['Out','Doubtful']),'gsis_id']) for k,x in reports.groupby(['season','week','team'])};keys=set(report)
 histories=defaultdict(list);queries={d:x for d,x in frame.drop_duplicates(['game_id','player_id']).groupby('date')};actual={d:x for d,x in raw.groupby('date')};out={}
 for day in sorted(set(queries)|set(actual)):
  for r in queries.get(day,pd.DataFrame()).to_dict('records'):
   key=(r['season'],r['week'],r['team']);absent=report.get(key,set());peers={pid:h[-5:] for pid,h in histories.items() if h and h[-1]['team']==r['team'] and (pd.Timestamp(day)-pd.Timestamp(h[-1]['date'])).days<=90}
   means={pid:{s:float(np.mean([x.get(s,0.) for x in h])) for s in ('targets','carries','attempts')} for pid,h in peers.items()}
   shares={s:sum(v[s] for pid,v in means.items() if pid in absent and pid!=r['player_id'])/max(sum(v[s] for v in means.values()),1) for s in ('targets','carries')}
   top=lambda s:bool(means and max(means,key=lambda pid:means[pid][s]) in absent and max(v[s] for v in means.values())>0)
   out[(r['game_id'],r['player_id'])]=dict(zip(COLS,[shares['targets'],shares['carries'],float(top('targets')),float(top('carries')),float(top('attempts')),float(key in keys)]))
  for r in actual.get(day,pd.DataFrame()).to_dict('records'):histories[r['player_id']].append(r)
 return pd.concat([frame,pd.DataFrame([out[(r.game_id,r.player_id)] for r in frame.itertuples()],index=frame.index)],axis=1)

def run():
 from v4_data import load_current
 raw,_=load_current();reports=pd.concat([pd.read_csv(CACHE/f'injuries_{s}.csv') for s in (2023,2024,2025,2026)])
 frame=injury_features(panel(),raw,reports);frame.to_pickle(CACHE/'injury_features.pkl.gz');summary={}
 for market in core.MARKETS:
  path=CACHE/f'replay_injury_{market}.pkl.gz'
  if path.exists():continue
  z=frame[frame.market==market];saved=load_spec(market)
  board=pd.read_pickle(CACHE/f'replay_{market}.pkl.gz');realpath=CACHE/f'replay_2026_real_{market}.pkl.gz'
  if realpath.exists():board=pd.concat([board,pd.read_pickle(realpath)],ignore_index=True)
  board=board[board.season>=2025];parts=[]
  for (season,week),b in board.groupby(['season','week']):
   first=z[(z.season==season)&(z.week==week)].date.min();tr=z[z.date<first];query=z.set_index(['game_id','player_id']).loc[list(zip(b.game_id,b.player_id))].reset_index();b=b.copy()
   for group,cols in [('injury_report',COLS),('full_with_report',GROUPS['full']+COLS)]:
    m=fit_recipe(saved,tr,cols);mu=shifted_mean(m,tr,query);b[group]=served_probability(m.dist,mu,b.strike.to_numpy())
   parts.append(b)
  pd.concat(parts,ignore_index=True).to_pickle(path);summary[market]=len(board);print(market,'injury sensitivity complete',len(board),flush=True)
 dump(RUN/'N_INJURY_COVERAGE.json',dict(markets=summary,report_rows=len(reports),publication_timestamp_columns=[],certified=False,note='Report designations are pregame fields; archive lacks issued/capture timestamps. Sensitivity only, never final participation or realized inactive inference.'))
if __name__=='__main__':run()
