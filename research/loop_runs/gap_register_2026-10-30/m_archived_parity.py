"""Offline historical issue-time diagnosis; no source artifacts rewritten."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'models/v2/nfl'),str(ROOT/'models/v2/market'),str(ROOT)]
from v4_replay import core,load_spec,signal_mean,np
from v3_features import enrich
from p0 import nfl_opportunity
from datetime import datetime
from zoneinfo import ZoneInfo
OUT=Path(__file__).parent

def main():
 raw,g=core.load();rows=[]
 archive=__import__('pandas').read_pickle(ROOT/'data/raw/nfl_factors/games_table.pickle').set_index('game_id')
 for gid in g.index.intersection(archive.index):
  if gid.startswith('2026_07_'): g.loc[gid,'roof']=archive.loc[gid,'roof']
 for path in sorted((ROOT/'data/predictions').glob('nfl_2026-10-25.json')):
  payload=json.loads(path.read_text());date=payload['date'];issued=payload['generated']
  cutoff=min(date,datetime.fromisoformat(issued).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat())
  history=raw[raw.date<cutoff];future=[]
  for p in payload['players'].values():
   pid=p.get('athlete_id');gid=p.get('event_id');h=history[history.player_id.eq(pid)]
   if h.empty or gid not in g.index:continue
   gg=g.loc[gid];future.append(dict(player_id=pid,player_display_name=p['display'],position=h.iloc[-1].position,team=p['team'],season=gg.season,week=gg.week,game_id=gid,date=date,future=True))
  f=core.build(history,g,future=future);f=f[f.date==date];f=nfl_opportunity(enrich(f,history,g),history)
  for market in core.MARKETS:
   m=load_spec(market);v=f[f.market==market]
   if v.empty:continue
   for recipe in ('base','current_signal'):
    mu=m.mean(v) if recipe=='base' else signal_mean(m,v,'nfl',market,date)
    for i,r in enumerate(v.itertuples()):
     target=payload['players'][core.norm_name(r.player_display_name)]['markets'].get(market)
     if not target:continue
     export=m.dist.export(float(mu[i]));a=np.asarray(target.get('pmf',target.get('quantiles')));b=np.asarray(export.get('pmf',export.get('quantiles')))
     err=max(abs(float(target['mean'])-float(export['mean'])),float(np.max(abs(a-b)))) if a.shape==b.shape else None
     rows.append(dict(file=path.name,market=market,player=r.player_display_name,recipe=recipe,issue_cutoff=cutoff,history_max_date=history.date.max(),max_error=err,passed=err is not None and err<=1e-8))
  (OUT/'M_PARITY_ARCHIVED_ROOF.json').write_text(json.dumps(dict(rows=rows),indent=2)+'\n')
  print(path.name,cutoff,flush=True)
 (OUT/'M_PARITY_ARCHIVED_ROOF.json').write_text(json.dumps(dict(rows=rows),indent=2)+'\n')
if __name__=='__main__':main()
