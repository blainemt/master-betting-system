"""Independent checks of research snapshots; fresh market/schedule GETs only."""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import sys
sys.dont_write_bytecode = True
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

ROOT = Path('/workspace/master-betting')
BASE = ROOT/'research/codex_nov5_today_retry'
DEST = ROOT/'research/live_snipe/nov5/today_retry'
sys.path.insert(0, str(ROOT))
from research.codex_nov5_today_retry.build_retry import Sources, schedules, key, dt, canonical_team
from research.codex_nov4_kalshi.score import calibrate
from models.sport_priors.team_scores import score_samples, masses, calibrated_masses

def read(p): return json.loads(Path(p).read_text())
def save(p, value):
    with p.open('w') as f: json.dump(value, f, indent=2, allow_nan=False); f.write('\n')

def main():
    hashes = read(BASE/'model_hashes.json')
    for p, digest in hashes.items(): assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==digest, p
    summary = read(BASE/'selection_summary.json')
    tickets = {t: read(DEST/f'chosen_T{t}.json') for t in (100,250,500)}
    assert all(set(d)=={'prod_ask','legs'} for d in tickets.values())
    unique = {r['ticker']:r for d in tickets.values() for r in d['legs']}
    latest = tickets[500]['legs']
    assert len(unique)==len(latest)
    for lower,upper in ((100,250),(250,500)):
        by = {r['ticker']:r for r in tickets[upper]['legs']}
        assert all(r==by[r['ticker']] for r in tickets[lower]['legs'])
    calibration = read(ROOT/'data/iteration/cal_blend_v1.json')
    players = {s:{key(p['display']):p for p in read(ROOT/f'data/predictions/{s}_2026-11-05.json')['players'].values()} for s in ('nba','nhl')}
    artifacts = read(ROOT/'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json')
    original_games = {g['event_id']:g for g in read(BASE/'schedule_verified.json')}
    source = Sources()
    games, schedule_rows = schedules(source)
    payload, quote_at = source.get('markets?'+urlencode(dict(tickers=','.join(unique),limit=1000)))
    markets = {m['ticker']:m for m in payload['markets']}
    assert set(markets)==set(unique)
    collection, collection_at = source.get('multivariate_event_collections/KXMVECROSSCATEGORY-R')
    collection = collection.get('multivariate_contract',collection)
    events = {e['ticker']:e for e in collection['associated_events']}
    differences = []
    quote_rows = []
    now = datetime.now(timezone.utc)
    for ticker,r in unique.items():
        g = games[r['event_id']]
        assert g['state']==r['pregame_state']=='pre'
        assert g['local_start_date']==r['local_start_date']=='2026-11-05'
        assert dt(g['start_utc'])==dt(r['start_utc'])
        assert dt(r['start_utc']).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()=='2026-11-05'
        assert dt(r['start_utc'])>=now+timedelta(minutes=20)
        assert dt(r['start_utc'])>=dt(r['captured_at'])+timedelta(minutes=20)
        assert r['ticker'].startswith(r['series']+'-26NOV05')
        assert r['p']==r['model_p'] and 0<r['p']<1 and math.isfinite(r['p'])
        assert r['price']==r['ask_now'] and .72<=r['price']<=.94
        assert not r['certified']
        assert 'no price input' in r['probability_source'].lower() or r['kind']=='GAME'
        assert r['event'] in events and r['selection']=='yes'
        m = markets[ticker]
        assert m['status']=='active' and m['event_ticker']==r['event'] and m.get('floor_strike')==r['line']
        assert 0<float(m['yes_ask_dollars'])<1 and float(m['yes_ask_size_fp'])>0
        if r['kind']=='PROP':
            player = players[r['sport']][key(r['player'])]
            assert canonical_team(player['team'])==r['team']
            if r['sport']=='nba': assert str(player['event_id'])==r['event_id']
            model=player['markets'][r['market']]
            if model.get('pmf'): raw=max(0.,min(1.,1-sum(model['pmf'][:math.floor(r['line'])+1])))
            else:
                q=model['quantiles'];raw=max(.5/(len(q)+1),min(1-.5/(len(q)+1),1-(sum(v<=r['line'] for v in q)+.5)/(len(q)+1)))
            p=calibrate(raw,calibration['platt']['over|'+r['sport']])
        else:
            assert r['sport'] in ('nba','nhl'), 'Add an exact independent verifier before choosing CBB'
            sim=score_samples([r['home_mean'],r['away_mean']],artifacts[r['sport']])
            side='home' if r['team']==g['home'] else 'away'
            kwargs=dict(selection='over' if r['market'] in ('TOTAL','TEAM_TOTAL') else side)
            if r['market']=='TEAM_TOTAL':kwargs['team']=side
            raw=masses(sim,r['market'],-float(r['line']) if r['market']=='SPREAD' else float(r['line'] or 0),**kwargs)
            mapped=calibrated_masses(raw,artifacts[r['sport']]['calibrators'][r['market']])
            p=min(raw['win'],mapped['win'])
        differences.append(abs(p-r['p']))
        assert abs(p-r['p'])<1e-12,ticker
        quote_rows.append(dict(ticker=ticker,event=m['event_ticker'],status=m['status'],
            floor_strike=m.get('floor_strike'),title=m['title'],
            yes_ask_dollars=m['yes_ask_dollars'],yes_bid_dollars=m.get('yes_bid_dollars'),
            yes_ask_size_fp=m['yes_ask_size_fp'],captured_at=quote_at))
    results=[]
    for target,floor in ((100,140),(250,360),(500,720)):
        d=tickets[target];legs=d['legs'];tickers={r['ticker'] for r in legs}
        assert len(tickers)==len(legs)
        # Distinct player/stat and team-total rungs; observe exchange event caps.
        groups=[(r['event_id'],r['market'],r['player'] if r['kind']=='PROP' or r['market']=='TEAM_TOTAL' else '') for r in legs]
        assert len(groups)==len(set(groups))
        for event,count in Counter(r['event'] for r in legs).items():
            cap=events[event].get('size_max')
            assert not cap or count<=cap
        assert not collection.get('size_max') or len(legs)<=collection['size_max']
        assert len(legs)>=collection.get('size_min',2)
        posted=1/math.prod(r['price'] for r in legs)
        fresh_posted=1/math.prod(float(markets[r['ticker']]['yes_ask_dollars']) for r in legs)
        assert math.isclose(d['prod_ask'],1/posted,rel_tol=1e-12)
        assert posted>=floor and fresh_posted>=floor,(target,posted,fresh_posted)
        results.append(dict(target=target,legs=len(legs),posted_multiplier=posted,
            verified_live_posted_multiplier=fresh_posted,
            sha256=hashlib.sha256((DEST/f'chosen_T{target}.json').read_bytes()).hexdigest()))
    assert all(r['method']=='GET' and r['status']==200 for r in source.receipts+read(BASE/'get_receipts.json'))
    save(BASE/'verification_quotes.json',quote_rows)
    save(BASE/'verification_schedule.json',schedule_rows)
    save(BASE/'verification_receipts.json',source.receipts)
    result=dict(status='PASS',verified_at=now.isoformat(),
        unique_legs=len(unique),independent_model_probabilities_recomputed=len(unique),
        max_model_probability_difference=max(differences),source_hashes_checked=len(hashes),
        nested=True,all_same_day_pregame_with_20min_buffer=True,all_active_with_displayed_ask=True,
        requests='Market, collection metadata and public schedule GETs only',tickets=results)
    save(BASE/'verification.json',result)
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
