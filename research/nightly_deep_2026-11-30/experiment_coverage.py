import json,hashlib,gzip,collections
from pathlib import Path
import pandas as pd
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
p=O/'joined.parquet';e=O/'events.json';x=pd.read_parquet(p);x=x[(x.sport=='nba')&(x.market=='TOTAL')&(x.horizon==60)&(x.side=='yes')&(x.date=='2026-11-29')].copy();x['distance']=((x.ask+x.bid)/2-.5).abs();x=x.sort_values(['gid','distance','ticker']).drop_duplicates('gid');events=[r for r in json.loads(e.read_text()) if r['league']=='nba'];em={str(r['event_id']):r for r in events};seq=collections.defaultdict(list)
for r in sorted(events,key=lambda v:v['start_utc']):
 for t in (r['home_abbr'],r['away_abbr']):seq[t].append(r)
c=collections.Counter();c['quoted_games']=len(x)
for z in x.itertuples():
 g=em.get(str(z.gid));
 if not g:continue
 c['own_event_found']+=1;qt=pd.to_datetime(z.fetched_at,utc=True);own=bool(g.get('updated_at') and pd.to_datetime(g['updated_at'],utc=True)<=qt)
 c['own_updated_before_quote']+=own
 nexts=[r for r in seq[g['away_abbr']] if r['start_utc']>g['start_utc']]
 if not nexts:continue
 c['next_event_found']+=1;nxt=nexts[0];ok=bool(nxt.get('updated_at') and pd.to_datetime(nxt['updated_at'],utc=True)<=qt);c['next_updated_before_quote']+=ok;c['both_updated_before_quote']+=own and ok
paper=R/'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz';a=json.load(gzip.open(paper,'rt'));sog=[r for r in a['candidates_included'] if r['league']=='nhl' and ('shot' in r['market'].lower() or 'SOG' in r['ticker'])]
out={'nov29_road_trip':dict(c),'road_trip_eligible_scored':0,'new_nhl_rebound_interaction':{'paper_sog_candidates':len(sog),'eligible_forward_games':0,'reason':'New prereg was committed Nov 30 01:05 PT; no game after freeze has been enrolled or settled. The inspected Nov 29 paper pool has no NHL SOG candidates and does not establish goalie-confirmation or shot-event receipt custody.'},'limitations':'updated_at is a record-update timestamp, not verified prequote schedule receipt; this audit is limited to the saved event/quote extract and cannot certify a pass even if update precedes quote. Missing next-event data is excluded, not zero. Road-trip forward cohort additionally requires prediction freeze; none identified.','inputs_sha256':{str(a.relative_to(R)):hashlib.sha256(a.read_bytes()).hexdigest() for a in (p,e,paper)}}
(O/'experiment_coverage.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
