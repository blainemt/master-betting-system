"""Read-only inventory and fail-closed adapters for unavailable pregame evidence."""
import json,sys,hashlib
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import pandas as pd
from engine.matchup.nfl_P2_situations import valid_receipt,weather_values
OUT=ROOT/'research/loop_runs/matchup_2026-10-30';CACHE=ROOT/'data/raw/matchup_P2'

def officials_history(pbp,games):
 """Observed game referee penalty tendency; target assignment still needs receipt."""
 d=pbp[pbp.play_type.isin(['pass','run','no_play'])].copy()
 d['penalty']=pd.to_numeric(d.penalty,errors='coerce').fillna(0)
 d['penalty_yards']=pd.to_numeric(d.penalty_yards,errors='coerce').fillna(0)
 d['plays']=1.
 d=d.groupby('game_id')[['penalty','penalty_yards','plays']].sum().reset_index()
 return d.merge(games[['game_id','gameday','referee']],on='game_id',validate='one_to_one')

def crew_tendency(history,receipt,decision,kickoff,game_id):
 if not valid_receipt(receipt,decision,kickoff,game_id,'crew_assignment'):return None
 try:
  day=pd.Timestamp(decision).tz_convert('America/Los_Angeles').date().isoformat()
  h=history[history.gameday.lt(day)]
  w=2**(-(pd.Timestamp(day)-pd.to_datetime(h.gameday)).dt.days/112.)
  league=(float((h.penalty*w).sum())+200*.13)/(float((h.plays*w).sum())+200)
  c=h.referee.eq(receipt['referee']);n=float((h.loc[c,'plays']*w[c]).sum())
  return {'penalty_per_play':(float((h.loc[c,'penalty']*w[c]).sum())+500*league)/(n+500),'effective_plays':n,'prior_plays':500,'feature_max_date':h.gameday.max() if len(h) else None}
 except (KeyError,TypeError,ValueError):return None

def dated_context(receipt,decision,kickoff,game_id,kind):
 """Accept source-timestamped OL/coordinator facts only; never final snap labels."""
 if kind not in ('ol_injury','coordinator'):raise ValueError(kind)
 if not valid_receipt(receipt,decision,kickoff,game_id,kind):return None
 try:
  effective=pd.Timestamp(receipt['effective_at'])
  if effective.tzinfo is None or effective>pd.Timestamp(decision):return None
  return receipt['facts'] if isinstance(receipt['facts'],dict) else None
 except (KeyError,TypeError,ValueError):return None

def inventory():
 result={'weather':[],'injuries':{},'passing_markets':{},'participation':{},'officials':{'pregame_assignment_receipts':0,'note':'Final schedule referee is not a timestamped pregame assignment'},'coordinator':{'timestamped_change_table':False}}
 for p in sorted((ROOT/'data/raw/nfl_v4').glob('weather_*.json')):
  rp=p.with_name(p.name+'.receipt.json')
  if not rp.exists():continue
  try:
   r=json.loads(rp.read_text());d=json.loads(p.read_text())
   result['weather'].append({'path':str(p.relative_to(ROOT)),'captured_at':r.get('fetched_at'),'url':r.get('url'),'hour_count':len(d.get('hourly',{}).get('time',[]))})
  except (ValueError,TypeError):continue
 for y in (2023,2024,2025):
  p=ROOT/f'data/raw/nfl_factors/injuries_{y}.csv'
  if p.exists():
   d=pd.read_csv(p,low_memory=False);ol=d[d.position.isin(['T','G','C','OT','OG','OL'])];result['injuries'][str(y)]={'rows':len(d),'OL_rows':len(ol),'columns':d.columns.tolist(),'publication_timestamp_available':False}
  p=ROOT/f'data/raw/nfl_factors/participation_{y}.csv'
  if p.exists():
   d=pd.read_csv(p,usecols=lambda c:c in ['route','defense_man_zone_type','offense_players'],low_memory=False)
   result['participation'][str(y)]={'rows':len(d),'nonmissing':{c:int(d[c].notna().sum()) for c in d},'note':'Route labels refer to play-level targeted route, not every player route participation'}
 for market in ['player_pass_yds','targets6','player_pass_attempts','player_pass_completions','player_anytime_td','player_pass_tds']:
  p=ROOT/f'data/raw/nfl_v4/replay_{market}.pkl.gz'
  if p.exists():
   d=pd.read_pickle(p);q=d[d.kind.eq('real')];result['passing_markets'][market]={'real':len(q),'paired_no_vig':int(q.market_p.notna().sum())}
  else:result['passing_markets'][market]={'real':0,'paired_no_vig':0,'note':'No replay cohort; raw archive inventory separate'}
 (OUT/'P2_CONTEXT_INVENTORY.json').write_text(json.dumps(result,indent=2)+'\n')
 return result
if __name__=='__main__':
 d=inventory();print('P2 context:',len(d['weather']),'cached weather captures; zero certified crew/OL/coordinator cohorts; full inventory P2_CONTEXT_INVENTORY.json')
