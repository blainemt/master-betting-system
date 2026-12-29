#!/usr/bin/env python3
"""Check identity metadata only; no game results are evaluated."""
import datetime as dt
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / 'research/codex_manager/cbb_market_identity/score_market_identity.json'
GUARD = ROOT / 'research/model_continuous/round_351/identity_guard.py'
spec = importlib.util.spec_from_file_location('guard351', GUARD)
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
raw = SOURCE.read_bytes()
source = json.loads(raw)
cases = source['dec2_identity_dry_run']
assert len(cases) == 5
results = []
for case in cases:
    row = {k:case['row'][k] for k in ('game_id', 'home', 'away', 'ticker', 'tip_pt')}
    home, away = case['espn_teams']['home'], case['espn_teams']['away']
    market = {k:case['market'][k] for k in ('ticker', 'yes_sub_title', 'rules_primary')}
    summary = {'header': {'id': case['espn_header_id'], 'competitions': [{'competitors': [
        {'homeAway':'home', 'team':home}, {'homeAway':'away', 'team':away}]}]}}
    teams_reason = c.g.identity_reason(row, summary)
    original = c.g.market_identity_reason(row, home, away, market)
    candidate = c.market_identity_reason(row, home, away, market)
    assert teams_reason == case['identity_reason']
    assert original == case['market_identity_reason']
    event, _ = row['ticker'].rsplit('-', 1)
    changed_market = dict(market, ticker=event + '-' + c.g.normalize(away['abbreviation']).upper())
    assert changed_market['ticker'] != market['ticker']
    day_later = (dt.datetime.fromisoformat(row['tip_pt']) + dt.timedelta(days=1)).isoformat()
    changed_row = dict(row, tip_pt=day_later)
    results.append({'row':row, 'espn_header_id':case['espn_header_id'], 'home_team':home, 'away_team':away,
                    'market':market, 'team_identity_reason':teams_reason,
                    'original_market_reason':original, 'candidate_reason':candidate,
                    'mutated_opposing_ticker':changed_market['ticker'],
                    'opposing_ticker_reason':c.market_identity_reason(row, home, away, changed_market),
                    'mutated_tip_pt':day_later,
                    'next_day_reason':c.market_identity_reason(changed_row, home, away, market)})
output = {'source':str(SOURCE.relative_to(ROOT)), 'source_sha256':hashlib.sha256(raw).hexdigest(),
          'guard_sha256':hashlib.sha256(GUARD.read_bytes()).hexdigest(),
          'source_checked_at_utc':source['checked_at_utc'], 'cases':results,
          'count':len(results), 'team_identity_accepted':sum(r['team_identity_reason'] is None for r in results),
          'original_market_accepted':sum(r['original_market_reason'] is None for r in results),
          'candidate_accepted':sum(r['candidate_reason'] is None for r in results),
          'mutations':2*len(results),
          'mutation_rejected':sum(r[k] is not None for r in results for k in ('opposing_ticker_reason','next_day_reason'))}
(HERE/'identity_results.json').write_text(json.dumps(output, indent=2)+'\n')
print(json.dumps({k:v for k,v in output.items() if k != 'cases'},indent=2))
print(json.dumps([{'home':r['row']['home'], 'candidate':r['candidate_reason'],
                   'ticker_mutation':r['opposing_ticker_reason'], 'date_mutation':r['next_day_reason']} for r in results],indent=2))
