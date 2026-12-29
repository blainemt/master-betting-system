#!/usr/bin/env python3
"""Recheck the predeclared one-game paper capture without scoring losses."""
from collections import Counter
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
S = ROOT / 'research/nightly_deep_2026-12-04'
O = Path(__file__).resolve().parent
read = lambda p: json.loads(p.read_text())
sha = lambda p: sha256(p.read_bytes()).hexdigest()
t = lambda s: datetime.fromisoformat(s.replace('Z', '+00:00'))
f, c = read(S/'forecast_2026020460.json'), read(S/'capture_2026020460.json')
assert c['forecast_sha256'] == sha(S/'forecast_2026020460.json')
assert c['quote_file_sha256'] == sha(S/'quotes_forward_2026020460.json')
assert f['freeze_sha256'] == sha(S/'frozen_nhl_regime.json')
assert f['schedule_receipt_sha256'] == sha(S/'forward_schedule.json')
start, issue = t(f['game_start_utc']), t(f['generated_utc'])
assert t(f['freeze_commit_time']) < t(f['schedule_observed_at']) < issue < start
manifest=f['pbp_manifest']
assert len(manifest)==f['prior_games']
assert len({x['file'] for x in manifest})==len(manifest)
bad=[]
for x in manifest:
    p=S/'nhl_pbp_cache'/x['file']
    if not p.is_file() or sha(p)!=x['sha256'] or x['game_date_pt']>=f['game_date_pt'] or t(x['mtime_utc'])>issue:
        bad.append(x['file'])
assert not bad, bad[:10]
week=read(O/'nhl_schedule_week.json')['body']; ids={x['file'].removesuffix('.json.gz') for x in manifest}
coverage={}
for day in week['gameWeek']:
    if day['date'] in ('2026-12-01','2026-12-02','2026-12-03'):
        games=[g for g in day['games'] if g.get('gameType')==2]
        coverage[day['date']]={'scheduled':len(games),'missing_ids':[str(g['id']) for g in games if str(g['id']) not in ids]}
assert len(coverage)==3
rows=c['records']; selected={}
for market in ('spread','total'):
    rr=[r for r in rows if r['quote']['market']==market]
    assert rr
    for r in rr:
        q=r['quote']; n=q['native_market']; obs=t(q['observed_at_utc'])
        assert issue < obs <= start-timedelta(minutes=60) and q['side']=='yes'
        assert 0<q['bid']<=q['ask']<1 and q['ask_size']>=1 and n['ticker']==q['ticker']
        assert float(n['yes_ask_dollars'])==q['ask'] and float(n['yes_ask_size_fp'])==q['ask_size']
        assert float(n['floor_strike'])==q['line'] and n['strike_type']=='greater'
        key=f"{market}|{q['selection']}|{q['line']}"
        assert r['forecast']==f['predictions'][key]
    rr.sort(key=lambda r:(abs((r['quote']['bid']+r['quote']['ask'])/2-.5),r['quote']['ticker']))
    q=rr[0]['quote']; native=read(O/(market+'_market.json'))['body']['market']
    assert native['ticker']==q['ticker'] and native['status']=='finalized' and native['result'] in ('yes','no')
    assert t(native['settlement_ts'])>start and t(native['settlement_ts'])<t(read(O/(market+'_market.json'))['received_utc'])
    assert native['rules_primary']==q['native_market']['rules_primary'] and float(native['floor_strike'])==q['line']
    selected[market]={'ticker':q['ticker'],'observed_at_utc':q['observed_at_utc'],'age_at_t_minus_60_hours':round(((start-timedelta(minutes=60))-t(q['observed_at_utc'])).total_seconds()/3600,6),'bid':q['bid'],'ask':q['ask'],'ask_size':q['ask_size'],'model_p':rr[0]['forecast']['served_p'],'native_result':native['result'],'settlement_utc':native['settlement_ts']}
g=read(O/'nhl_game.json')['body']; assert str(g['id'])==f['game_id'] and g['gameState'] in ('OFF','FINAL')
assert g['homeTeam']['id']==f['home']['id'] and g['awayTeam']['id']==f['away']['id'] and t(g['startTimeUTC'])==start
hs,as_=g['homeTeam']['score'],g['awayTeam']['score']
assert (hs-as_>1.5)==(selected['spread']['native_result']=='yes')
assert (hs+as_>6.5)==(selected['total']['native_result']=='yes')
out={'game_id':f['game_id'],'start_utc':f['game_start_utc'],'final_score':{'home':hs,'away':as_},'manifest_entries_verified':len(manifest),'schedule_coverage_recent':coverage,'captured_sides_by_market':dict(Counter(r['quote']['market'] for r in rows)),'selected':selected,'qualifying_scores':0,'why_excluded':'No second captured quote to establish freshness at T-60; forward protocol excludes stale quotes but does not define a maximum age. Prior-source receipt and schedule completeness remain only partly corroborated. No loss metrics calculated.'}
(O/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
