#!/usr/bin/env python3
"""Read only R138/139 pregame receipts; never requests or reads outcome sources."""
import base64, gzip, hashlib, json
from collections import Counter
from datetime import datetime
from pathlib import Path

LANE = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / 'audit_results.json'
def dt(s): return datetime.fromisoformat(s.replace('Z', '+00:00'))
def digest(b): return hashlib.sha256(b).hexdigest()
def check(round_no):
    d = LANE / f'round_{round_no}'
    cohort_path = d / ('cohort.json' if round_no == 138 else 'cohort_v2.json')
    cohort = json.loads(cohort_path.read_bytes())
    receipt_bytes = (d / 'receipt.json.gz').read_bytes()
    receipt = json.loads(gzip.decompress(receipt_bytes))
    receipt_checks = []
    sources = []
    for item in receipt['receipts']:
        raw = base64.b64decode(item['body_b64'], validate=True)
        receipt_checks.append(item['status'] == 200 and digest(raw) == item['sha256'])
        sources.append((item, json.loads(raw)))
    schedules = [obj for r,obj in sources if 'dates=20261201' in r['url']]
    venues = [obj for r,obj in sources if '/events?' in r['url']]
    assert len(schedules) == len(venues) == 1
    results = []
    for row in cohort['rows']:
        event = [e for e in schedules[0]['events'] if e['id'] == row['espn_game_id']]
        match = [(e,m) for e in venues[0]['events'] for m in e['markets'] if m['ticker'] == row['ticker']]
        book = [(r,o) for r,o in sources if r['url'].endswith('/'+row['ticker']+'/orderbook?depth=1')]
        checks = {}
        checks['unique_schedule_event'] = len(event) == 1
        checks['unique_venue_market'] = len(match) == 1
        checks['unique_book'] = len(book) == 1
        if len(event)==len(match)==len(book)==1:
            e, (ve, vm), (br, bo) = event[0], match[0], book[0]
            comp=e['competitions'][0]
            sides={x['homeAway']:x['team']['abbreviation'] for x in comp['competitors']}
            # The archived ESPN ID and name identify its NY abbreviation as Kalshi NYK.
            normalized={x['homeAway']:('NYK' if x['team']['abbreviation']=='NY' and x['team']['id']=='18' and x['team']['displayName']=='New York Knicks' else x['team']['abbreviation']) for x in comp['competitors']}
            eticker=row['ticker'].rsplit('-',1)[0]
            checks['event_ticker_consistent'] = ve['event_ticker']==vm['event_ticker']==eticker
            checks['schedule_sides_literal'] = sides == {'home':row['home'],'away':row['away']}
            checks['schedule_sides_and_start_with_ny_alias'] = normalized == {'home':row['home'],'away':row['away']} and dt(e['date'])==dt(row['start_utc']) and comp['status']['type']['name']=='STATUS_SCHEDULED'
            checks['event_teams_and_team_subtitle'] = ve['sub_title'].startswith(f"{row['away']} vs {row['home']}") and row['ticker'].endswith('-'+row['team']) and row['team'] in normalized.values() and vm['yes_sub_title']==row['subtitle']
            checks['winner_terms_match_capture'] = vm['rules_primary']==row['rules_primary'] and vm['rules_secondary']==row['rules_secondary'] and vm['market_type']=='binary' and vm['status']=='active' and vm['title']==row['subtitle']+' wins' and vm['rules_primary'].startswith('If '+row['subtitle']+' wins the ')
            rules=(vm['rules_primary']+' '+vm['rules_secondary']).lower()
            checks['overtime_explicit_in_market_rules'] = 'overtime' in rules
            checks['book_hash_time_link'] = br['sha256']==row['book_sha256'] and br['end_utc']==row['book_end_utc'] and br['start_utc']==row['book_start_utc']
            bids=bo['orderbook_fp']['no_dollars' if row['direction']=='YES' else 'yes_dollars']
            best=max((float(p),float(q)) for p,q in bids)
            checks['ask_and_depth'] = abs(1-best[0]-row['ask'])<1e-9 and abs(best[1]-row['depth'])<1e-9 and best[1]>=1
            checks['pre_tip_60_minutes'] = (dt(row['start_utc'])-dt(br['end_utc'])).total_seconds()>=3600
            checks['fee_and_stress'] = abs(row['fee_proxy']-.07*row['ask']*(1-row['ask']))<1e-9 and abs(row['stress_ask']-row['ask']-.01)<1e-9
            lag = (dt(row['start_utc'])-dt(br['end_utc'])).total_seconds()/3600
        else: lag=None
        results.append({'ticker':row['ticker'],'game_id':row['espn_game_id'],'factor':row['factor'],'side':row['direction'],'pregame_hours':lag,'checks':checks})
    fields = sorted({k for r in results for k in r['checks']})
    return {'round':round_no,'cohort_sha256':digest(cohort_path.read_bytes()),'receipt_sha256':digest(receipt_bytes),'receipt_matches_cohort':digest(receipt_bytes)==cohort['receipt_sha256'],'response_hashes_ok':sum(receipt_checks),'response_count':len(receipt_checks),'rows':len(results),'games':len({r['game_id'] for r in results}),'markets':len({r['ticker'] for r in results}),'fields':{k:dict(Counter('pass' if r['checks'].get(k) is True else 'fail' if r['checks'].get(k) is False else 'unknown' for r in results)) for k in fields},'min_pregame_hours':min(r['pregame_hours'] for r in results if r['pregame_hours'] is not None),'max_pregame_hours':max(r['pregame_hours'] for r in results if r['pregame_hours'] is not None),'row_results':results}

if __name__=='__main__':
    report={'scope':'R138/R139 original pregame source verification only; no outcome requests','studies':[check(138),check(139)]}
    OUT.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps([{k:v for k,v in study.items() if k!='row_results'} for study in report['studies']],indent=2))
