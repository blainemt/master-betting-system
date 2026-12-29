"""Replay saved 2026 posted strikes; never reuse their archived model probabilities."""
from v4_replay import *

def run():
 frame=panel();quotes=json.loads((ROOT/'research/loop_runs/form_audit_2026-10-30/D_SAVED_FORECASTS.json').read_text());rows=[];excluded=[]
 for q in quotes:
  if q['league']!='nfl':continue
  market=q['market'].removeprefix('PROP:');candidates=frame[(frame.date==q['date'])&(frame.market==market)&frame.player_display_name.map(core.norm_name).eq(core.norm_name(q['player']))]
  if len(candidates)!=1:excluded.append(dict(player=q['player'],date=q['date'],reason='ambiguous or no eligible played feature row'));continue
  r=candidates.iloc[0];actual=float(r.y);truth=float(actual>q['line']);side_truth=truth if q['side']=='over' else 1-truth
  if actual==q['line']:continue
  if side_truth!=q['y']:excluded.append(dict(player=q['player'],date=q['date'],reason='saved grade disagrees with nflverse actual'));continue
  rows.append(dict(game_id=r.game_id,player_id=r.player_id,date=r.date,season=int(r.season),week=int(r.week),market=market,actual=actual,strike=q['line'],truth=int(truth),kind='real',first_capture=q['first_capture'],market_p=np.nan))
 board=pd.DataFrame(rows).drop_duplicates(['game_id','player_id','market','strike']) if rows else pd.DataFrame()
 for market,group in board.groupby('market'):
  output=CACHE/f'replay_2026_real_{market}.pkl.gz'
  if output.exists():continue
  z=frame[frame.market==market];saved=load_spec(market);parts=[]
  for (season,week),b in group.groupby(['season','week']):
   first=frame[(frame.season==season)&(frame.week==week)].date.min();tr=z[z.date<first];va=b.merge(z,on=['game_id','player_id','market'],suffixes=('','_feature'),validate='many_to_one')
   # Candidate frame must use the feature panel's pseudo-line target and identity fields.
   query=z.set_index(['game_id','player_id']).loc[list(zip(b.game_id,b.player_id))].reset_index();b=b.copy()
   m=fit_recipe(saved,tr);mu=shifted_mean(m,tr,query);b['incumbent']=served_probability(m.dist,mu,b.strike.to_numpy());b['train_max_date']=str(tr.date.max())
   for name,cols in GROUPS.items():
    cm=fit_recipe(saved,tr,cols);mu=shifted_mean(cm,tr,query);b[name]=served_probability(cm.dist,mu,b.strike.to_numpy())
   parts.append(b)
  pd.concat(parts,ignore_index=True).to_pickle(output);print(market,'2026 real strikes',len(group),flush=True)
 dump(RUN/'N_REAL2026_COVERAGE.json',dict(saved_records=len(quotes),matched_contracts=len(board),excluded=excluded,source='Wave D immutable pregame contract inventory; probabilities recomputed from weekly earlier-date refits, not retained OOF',games=int(board.game_id.nunique()) if len(board) else 0))
if __name__=='__main__':run()
