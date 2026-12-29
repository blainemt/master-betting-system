#!/usr/bin/env python3
"""Independent consistency assertions for nightly artifacts; not an issuance audit."""
import json,gzip,hashlib,collections
from pathlib import Path
import numpy as np,pandas as pd
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
read=lambda p:json.loads((O/p).read_text())
t=read('ticket_results.json');z=t['tickets_dec03'];assert z['n']==30 and abs(z['all_in_cost']-31.4636)<1e-7 and z['payout']==0 and abs(z['net']+31.4636)<1e-7
rows=t['graded_unique'];assert len(rows)==len({(r['ticker'],r['side']) for r in rows});assert all(r['date']<='2026-12-03' and r['y'] in (0,1) and 0<r['ask']<1 for r in rows)
native=json.loads((R/'research/strategy_lab/exp180_leg_results.json').read_text())['legs'];assert all(native[r['ticker']]['status'] in ('finalized','settled') and native[r['ticker']]['result'] in ('yes','no') and r['y']==int(native[r['ticker']]['result']==r['side']) for r in rows)
s=read('snapshot_results.json');clv=s['clv_pairs'];assert len(clv)==s['clv']['ticket_leg_occurrences'];assert all(pd.Timestamp(r['placed_at'])<pd.Timestamp(r['later_at'])<=pd.Timestamp(r['snapshot_completed_at'])<pd.Timestamp(r['tip']) for r in clv);assert abs(np.mean([r['change_cents'] for r in clv])-s['clv']['mean_change_cents'])<1e-9
j=pd.read_parquet(O/'joined.parquet');d=j[(j.date=='2026-12-03')&(j.horizon==60)&j.y.isin([0,1])];assert not d[['sport','gid','ticker','side']].duplicated().any();assert (pd.to_datetime(d.fetched_at,utc=True,format='ISO8601')<=pd.to_datetime(d.start_utc,utc=True,format='ISO8601')-pd.Timedelta(minutes=60)).all();pairs=d.pivot_table(index=['sport','gid','ticker'],columns='side',values='y',aggfunc='first').dropna();assert ((pairs.yes+pairs.no)==1).all()
f=read('frozen_refits.json');assert f['fitted_through_pt']=='2026-12-03';assert set(f['fits'])=={'nba|SPREAD','nba|TOTAL','nhl|SPREAD','nhl|TOTAL'};assert all(v['dates'][-1]<='2026-12-03' for v in f['fits'].values());assert hashlib.sha256((O/'analysis_results.json').read_bytes()).hexdigest()==f['input_sha256']['research/nightly_deep_2026-12-04/analysis_results.json']
cf=read('frozen_cbb_refits.json');assert cf['training_input_sha256']==hashlib.sha256((O/'cbb_prereg_receipts.json.gz').read_bytes()).hexdigest();assert cf['code_sha256']==hashlib.sha256((O/'refit_cbb.py').read_bytes()).hexdigest();assert all(v['dates']==['2026-12-03'] and v['games']==22 for v in cf['fits'].values())
with gzip.open(O/'cbb_prereg_receipts.json.gz','rt') as file:c=json.load(file)['graded']
assert all(r['date']=='2026-12-03' and pd.Timestamp(r['observed_at'])<pd.Timestamp(r['start_utc']) for rs in c.values() for r in rs)
# Independently verify that every CBB game underlying the ticket and tracker populations is final.
cbb_final={str(x['id']) for x in read('espn_cbb_final_20261203.json') if x['completed']}
allrows=[json.loads(line) for line in (R/'data/real_kalshi_combos.jsonl').open()];settled={x['ticker'] for x in allrows if x.get('event')=='missed_legs_final_regrade' and x.get('graded_complete')};ticket_games={str(l['game']) for x in allrows if x.get('ticker') in settled and x.get('legs') and str(x.get('ts_pt',''))[:10]=='2026-12-03' for l in x['legs'] if l.get('sport')=='cbb'};assert ticket_games <= cbb_final
tracker_games={str(x['game_id']) for x in (json.loads(line) for line in (R/'research/forward_tracker/log.jsonl').open()) if x.get('sport')=='ncaab' and x.get('tip','')[:10]=='2026-12-03'};assert tracker_games<=cbb_final
shadow_games={r['game'] for v in c.values() for r in v};assert shadow_games<=cbb_final
assert all(e['completed'] for e in read('espn_nfl_final_20261203.json'))
ev=read('events.json');assert all(e['completed'] and e['home_score'] is not None and e['away_score'] is not None for e in ev if e['date']=='2026-12-03' and e['league'] in ('nba','nhl'))
out={'checks':'pass','ticket_unique_binary_sides':len(rows),'ticket_dec03':z['n'],'clv_occurrences':len(clv),'recorder_sides':len(d),'recorder_complementary_pairs':len(pairs),'cbb_new_matched_sides':{k:len(v) for k,v in c.items()},'final_game_checks':{'cbb_ticket_games':len(ticket_games),'cbb_tracker_games':len(tracker_games),'cbb_shadow_games':len(shadow_games),'nba_nhl_games':sum(e['date']=='2026-12-03' and e['league'] in ('nba','nhl') for e in ev)},'limitations':'These checks cannot establish actual pregame candidate issuance, coach identity, feed completeness or execution of leg quotes.'}
(O/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
