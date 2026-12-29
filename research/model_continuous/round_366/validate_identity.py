#!/usr/bin/env python3
"""Read public pregame identity fields only; do not inspect or persist outcomes."""
import csv, datetime as dt, hashlib, importlib.util, json
from pathlib import Path
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FREEZE = ROOT / 'research/model_continuous/freeze_2026-12-02/freeze.csv'
PRIOR = ROOT / 'research/model_continuous/round_353/identity_results.json'
GUARD = ROOT / 'research/model_continuous/round_365/identity_guard.py'
assert hashlib.sha256(FREEZE.read_bytes()).hexdigest() == '5c09f3b86d5469a071484c9ac8755d55dc57fd17bd91132fe48589e93141e1ce'
spec = importlib.util.spec_from_file_location('candidate365', GUARD)
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
prior_ids = {str(x['row']['game_id']) for x in json.loads(PRIOR.read_text())['cases']}
now = dt.datetime.now(dt.timezone.utc)
with FREEZE.open(newline='') as f:
    eligible = [x for x in csv.DictReader(f) if x['status']=='INCLUDED' and x['ask'] and x['game_id'] not in prior_ids and dt.datetime.fromisoformat(x['tip_pt']) > now]
eligible.sort(key=lambda x: (dt.datetime.fromisoformat(x['tip_pt']),x['game_id']))
selected = eligible[:10]

def get(url):
    with urlopen(Request(url, headers={'User-Agent':'Mozilla/5.0'}),timeout=15) as res:
        return json.load(res)

records=[]
for full_row in selected:
    row={k:full_row[k] for k in ('game_id','home','away','ticker','tip_pt')}
    item={'row':row}
    try:
        summary = get('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event='+row['game_id'])
        event_id = str(summary['header']['id'])
        teams = {x['homeAway']:{k:x['team'].get(k) for k in ('id',*c.g.FIELDS)} for x in summary['header']['competitions'][0]['competitors']}
        minimal={'header':{'id':event_id,'competitions':[{'competitors':[{'homeAway':side,'team':teams[side]} for side in ('home','away')]}]}}
        market_raw=get('https://api.elections.kalshi.com/trade-api/v2/markets/'+row['ticker'])['market']
        market={k:market_raw.get(k) for k in ('ticker','yes_sub_title','rules_primary')}
        team_reason=c.g.identity_reason(row,minimal)
        reason=c.identity_reason(row,teams['home'],teams['away'],market)
        event=row['ticker'].rsplit('-',1)[0]
        opposite=event+'-'+c.g.normalize(teams['away']['abbreviation']).upper()
        later=(dt.datetime.fromisoformat(row['tip_pt'])+dt.timedelta(days=1)).isoformat()
        item.update(espn_event_id=event_id,teams=teams,market=market,team_reason=team_reason,guard_reason=reason,
                    opposite_ticker=opposite,opposite_reason=c.identity_reason(row,teams['home'],teams['away'],dict(market,ticker=opposite)),
                    later_tip=later,later_reason=c.identity_reason(dict(row,tip_pt=later),teams['home'],teams['away'],market))
    except (OSError, KeyError, ValueError, TypeError, StopIteration) as exc:
        item['error']=f'{type(exc).__name__}: {exc}'
    records.append(item)
result={'selected_at_utc':now.isoformat(),'freeze_sha256':hashlib.sha256(FREEZE.read_bytes()).hexdigest(),
        'prior_sha256':hashlib.sha256(PRIOR.read_bytes()).hexdigest(),'guard_sha256':hashlib.sha256(GUARD.read_bytes()).hexdigest(),
        'eligible_count':len(eligible),'selected_count':len(selected),'cases':records}
(HERE/'identity_validation.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
print(json.dumps([{'game_id':x['row']['game_id'],'team':x.get('team_reason'),'guard':x.get('guard_reason'),'opposite':x.get('opposite_reason'),'later':x.get('later_reason'),'error':x.get('error')} for x in records],indent=2))
