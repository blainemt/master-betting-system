#!/usr/bin/env python3
"""Score the single eligible R138 validation game after its original gate."""
import base64
import datetime as dt
import gzip
import hashlib
import json
import math
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'round_138' / 'cohort.json'

def get(url):
    t0 = dt.datetime.now(dt.timezone.utc).isoformat()
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'paper-research-grader/1.0'}), timeout=20) as resp:
        raw = resp.read(4_194_305)
        if len(raw) > 4_194_304:
            raise ValueError('response too large')
        status = resp.status
    return json.loads(raw), {'url': url, 'start_utc': t0, 'end_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'status': status, 'sha256': hashlib.sha256(raw).hexdigest(), 'body_b64': base64.b64encode(raw).decode()}

def main():
    data = SRC.read_bytes()
    cohort = json.loads(data)
    rows = cohort['rows']
    if len(rows) != 4 or len({r['espn_game_id'] for r in rows}) != 1 or len({r['ticker'] for r in rows}) != 1:
        raise ValueError('unexpected cohort shape')
    latest = max(dt.datetime.fromisoformat(r['start_utc']) for r in rows)
    if dt.datetime.now(dt.timezone.utc) < latest + dt.timedelta(hours=8):
        raise ValueError('original eight-hour gate not reached')
    gid, ticker = rows[0]['espn_game_id'], rows[0]['ticker']
    evidence = []
    try:
        espn, rec = get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?' + urllib.parse.urlencode({'event': gid}))
        evidence.append(rec)
        market, rec = get('https://api.elections.kalshi.com/trade-api/v2/markets/' + urllib.parse.quote(ticker, safe=''))
        evidence.append(rec)
        comp = espn['header']['competitions'][0]
        teams = {x['homeAway']: (x['team']['abbreviation'], int(x['score'])) for x in comp['competitors']}
        if str(espn['header']['id']) != gid or not comp['status']['type']['completed']:
            raise ValueError('ESPN game identity or completion failed')
        if teams['home'][0] != 'HOU' or teams['away'][0] != 'TOR' or min(teams['home'][1], teams['away'][1]) < 0 or teams['home'][1] == teams['away'][1]:
            raise ValueError('ESPN team/score check failed')
        m = market['market']
        if m['ticker'] != ticker or m['status'] not in ('settled', 'finalized') or m['result'] not in ('yes', 'no'):
            raise ValueError('venue not finally binary settled for frozen ticker')
        if (m['result'] == 'yes') != (teams['home'][1] > teams['away'][1]):
            raise ValueError('venue result disagrees with independent game score')
        records = []
        for r in rows:
            y = int((m['result'] == 'yes') == (r['direction'] == 'YES'))
            a = r['ask']
            fee = .07 * a * (1-a)
            stress = a + .01
            sf = .07 * stress * (1-stress)
            records.append({'factor': r['factor'], 'direction': r['direction'], 'y': y, 'ask': a, 'fee': fee, 'profit': y-a-fee, 'roi': (y-a-fee)/(a+fee), 'stress_profit': y-stress-sf, 'stress_roi': (y-stress-sf)/(stress+sf), 'ask_brier': (a-y)**2, 'ask_log_loss': -(y*math.log(a)+(1-y)*math.log1p(-a))})
        out = {'status': 'scored', 'cohort_sha256': hashlib.sha256(data).hexdigest(), 'game_id': gid, 'ticker': ticker, 'teams': teams, 'venue_result': m['result'], 'records': records, 'family_slots': 6, 'game_count': 1, 'date_count': 1, 'slot_p_bh_by': 1, 'ci': None}
    except Exception as exc:
        out = {'status': 'unscored', 'error': str(exc), 'cohort_sha256': hashlib.sha256(data).hexdigest()}
    with gzip.open(HERE / 'r138_outcome_receipts.json.gz', 'xt') as f:
        json.dump(evidence, f)
    with (HERE / 'r138_score.json').open('x') as f:
        json.dump(out, f, indent=2)
        f.write('\n')
    print(json.dumps(out, indent=2))

if __name__ == '__main__':
    main()
