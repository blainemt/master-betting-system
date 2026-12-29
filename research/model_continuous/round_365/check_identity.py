#!/usr/bin/env python3
"""Identity metadata only; never inspect outcomes or contact a service."""
import datetime as dt
import hashlib
import json
from pathlib import Path
from identity_guard import identity_reason

here = Path(__file__).resolve().parent
source = here.parent / 'round_353/identity_results.json'
raw = source.read_bytes()
cases = json.loads(raw)['cases']
assert len(cases) == 5
records = []
for case in cases:
    row, home, away, market = (case['row'], case['home_team'], case['away_team'], case['market'])
    rule = market['rules_primary']
    assert ' vs ' in rule and ' then the market resolves to Yes.' in rule
    pre, rest = rule.split(' wins the ', 1)
    first, rest = rest.split(' vs ', 1)
    second, rest = rest.split(" men's college basketball game originally scheduled for ", 1)
    date, suffix = rest.split(', then the market resolves to Yes.', 1)
    assert suffix == ''
    replacements = {
        'opponent': rule.replace(first + ' vs ', 'Unrelated College vs ', 1),
        'home_in_matchup': rule.replace(' vs ' + second + " men's", " vs Unrelated College men's", 1),
        'selection': rule.replace(pre + ' wins the ', 'If Unrelated College wins the ', 1),
        'rule_date': rule.replace(date, 'Dec 3, 2026', 1),
        'resolution': rule.replace('resolves to Yes.', 'resolves to No.', 1),
        'extra_condition': rule + ' Only if played indoors.',
        'extra_opponent': rule.replace(first + ' vs ', first + ' and Unrelated College vs ', 1),
    }
    variants = [('original', row, market)]
    variants += [(label, row, dict(market, rules_primary=value)) for label, value in replacements.items()]
    variants += [('market_ticker', row, dict(market, ticker=market['ticker']+'X')),
                 ('frozen_ticker', dict(row, ticker=row['ticker']+'X'), market),
                 ('tip_date', dict(row, tip_pt=(dt.datetime.fromisoformat(row['tip_pt'])+dt.timedelta(days=1)).isoformat()), market),
                 ('naive_tip', dict(row, tip_pt=dt.datetime.fromisoformat(row['tip_pt']).replace(tzinfo=None).isoformat()), market)]
    for label, r, m in variants:
        records.append({'game_id':row['game_id'], 'variant':label, 'reason':identity_reason(r,home,away,m)})
# Explicit ambiguity and positive controls use invented identities; no outcomes.
home={'location':'Alpha University','abbreviation':'ALP'}
away={'location':'Beta University','abbreviation':'BET'}
row={'ticker':'KXNCAAMBGAME-26DEC02BETALP-ALP','tip_pt':'2026-12-02T16:00:00-08:00'}
market={'ticker':row['ticker'],'yes_sub_title':'Alpha University','rules_primary':"If Alpha University wins the Beta University vs Alpha University men's college basketball game originally scheduled for Dec 2, 2026, then the market resolves to Yes."}
for label, r, h, a, m in [('synthetic_original',row,home,away,market),
                          ('synthetic_reversed_order',row,home,away,dict(market,rules_primary=market['rules_primary'].replace('Beta University vs Alpha University','Alpha University vs Beta University'))),
                          ('synthetic_ambiguous_team',row,home,dict(away,location='Alpha University'),market)]:
    records.append({'game_id':'synthetic','variant':label,'reason':identity_reason(r,h,a,m)})
output={'source_sha256':hashlib.sha256(raw).hexdigest(), 'guard_sha256':hashlib.sha256((here/'identity_guard.py').read_bytes()).hexdigest(), 'records':records}
(here/'identity_results.json').write_text(json.dumps(output,indent=2)+'\n')
print(json.dumps({'records':len(records), 'accepted':sum(r['reason'] is None for r in records), 'rejected':sum(r['reason'] is not None for r in records), 'by_variant':{v:[r['reason'] for r in records if r['variant']==v] for v in sorted({r['variant'] for r in records})}},indent=2))
