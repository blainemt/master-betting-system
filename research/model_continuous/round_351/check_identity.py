"""Synthetic-only cases; reads no outcomes or live data."""
import hashlib
import json
from pathlib import Path
import identity_guard as c

HERE = Path(__file__).resolve().parent
row = {'home':'G Washington','away':'SE Louisiana','ticker':'KXNCAAMBGAME-26DEC01SELAGW-GW','tip_pt':'2026-12-01T16:00:00-08:00'}
home = {'id':'45','location':'George Washington','displayName':'George Washington Revolutionaries','abbreviation':'GW'}
away = {'id':'2545','location':'SE Louisiana','displayName':'SE Louisiana Lions','abbreviation':'SELA'}
market = {'ticker':row['ticker'],'yes_sub_title':'George Washington','rules_primary':'If George Washington wins the Southeastern Louisiana vs George Washington game'}

def case(name, expected, row_change=None, home_change=None, away_change=None, market_change=None):
    r, h, a, m = row | (row_change or {}), home | (home_change or {}), away | (away_change or {}), market | (market_change or {})
    return {'case':name,'expected_accept':expected,
            'original':c.g.market_identity_reason(r,h,a,m),
            'round347':c.legacy.market_identity_reason(r,h,a,m),
            'candidate':c.market_identity_reason(r,h,a,m)}

cases = [
    case('alias away-home positive', True),
    case('alias home-away positive', True, market_change={'rules_primary':'If George Washington wins the George Washington vs Southeastern Louisiana game'}),
    case('original away name positive', True, market_change={'rules_primary':'If George Washington wins the SE Louisiana vs George Washington game'}),
    case('market ticker differs', False, market_change={'ticker':'KXNCAAMBGAME-26DEC01SELAGW-SELA'}),
    case('wrong ticker date', False, row_change={'ticker':'KXNCAAMBGAME-26DEC02SELAGW-GW'}, market_change={'ticker':'KXNCAAMBGAME-26DEC02SELAGW-GW'}),
    case('wrong game date', False, row_change={'tip_pt':'2026-12-02T16:00:00-08:00'}),
    case('wrong ticker selection', False, row_change={'ticker':'KXNCAAMBGAME-26DEC01SELAGW-SELA'}, market_change={'ticker':'KXNCAAMBGAME-26DEC01SELAGW-SELA'}),
    case('unrelated opponent mention', False, market_change={'rules_primary':'If George Washington wins the Delaware vs George Washington game; Southeastern Louisiana is elsewhere'}),
    case('extra opponent inserted', False, market_change={'rules_primary':'If George Washington wins the Southeastern Louisiana vs Delaware vs George Washington game'}),
    case('extra wording after matchup', False, market_change={'rules_primary':'If George Washington wins the Southeastern Louisiana vs George Washington game or any other game'}),
    case('wrong opponent', False, market_change={'rules_primary':'If George Washington wins the Delaware vs George Washington game'}),
    case('wrong away id alias', False, away_change={'id':'2546'}),
    case('wrong away abbreviation', False, away_change={'abbreviation':'SLU'}),
    case('wrong away location', False, away_change={'location':'South Louisiana'}),
    case('wrong home subtitle', False, market_change={'yes_sub_title':'SE Louisiana'}),
    case('naive tip date', False, row_change={'tip_pt':'2026-12-01T16:00:00'}),
]
for item in cases:
    assert (item['candidate'] is None) == item['expected_accept'], item
output = {'source':'hand-constructed metadata only', 'cases':cases,
          'count':len(cases),'expected_positive':sum(x['expected_accept'] for x in cases),
          'expected_negative':sum(not x['expected_accept'] for x in cases),
          'original_negative_accepts':sum(not x['expected_accept'] and x['original'] is None for x in cases),
          'round347_negative_accepts':sum(not x['expected_accept'] and x['round347'] is None for x in cases),
          'candidate_negative_accepts':sum(not x['expected_accept'] and x['candidate'] is None for x in cases),
          'candidate_positive_rejects':sum(x['expected_accept'] and x['candidate'] is not None for x in cases),
          'sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [HERE/'identity_guard.py', HERE/'check_identity.py']}}
(HERE/'synthetic_results.json').write_text(json.dumps(output,indent=2)+'\n')
print(json.dumps(output,indent=2))
