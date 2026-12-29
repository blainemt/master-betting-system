#!/usr/bin/env python3
"""Preregistered synthetic fixture cases. None are market observations."""
from dataclasses import replace
import json
from pathlib import Path
from replay import Quote, Decision, replay

D = Decision('fixture', 'yes', 1000, 1300, 'mid')
def q(t, seq, yes=40, no=50, **kw):
    return Quote('fixture', t, seq, yes, no, 1, 1, **kw)
def case(name, decision, quotes, expected, stress=0):
    got = replay(decision, quotes, stress)
    status, reason = expected
    return dict(name=name, expected=[status,reason], actual=[got['status'],got['reason']],
                passed=(got['status'],got['reason']) == expected)

cases = [
 ('fresh_120', D, [q(880,1),q(1000,2),q(1120,3),q(1240,4)], ('complete_non_crossing','covered_to_expiry'),0),
 ('stale_121', D, [q(879,1)], ('ineligible','stale_initial_book'),0),
 ('yes_touch', D, [q(1000,1),q(1100,2,no=55),q(1200,3,no=55),q(1240,4,no=55)], ('complete_non_crossing','covered_to_expiry'),0),
 ('yes_through', D, [q(1000,1),q(1100,2,no=56)], ('crossing_only','strict_through'),0),
 ('no_through', replace(D,side='no'), [q(1000,1),q(1100,2,yes=46)], ('crossing_only','strict_through'),0),
 ('gap_before_cross', D, [q(1000,1),q(1121,2,no=56)], ('censored','quote_gap'),0),
 ('missing_expiry', D, [q(1000,1),q(1100,2)], ('censored','missing_expiry_observation'),0),
 ('halt', D, [q(1000,1),q(1100,2,status='halt')], ('censored','halt_or_unknown_status'),0),
 ('duplicate_sequence', D, [q(1000,1),q(1100,1,no=56)], ('censored','sequence_or_time_gap'),0),
 ('sequence_gap', D, [q(1000,1),q(1100,3,no=56)], ('censored','sequence_or_time_gap'),0),
 ('zero_depth', D, [replace(q(1000,1),no_size=0)], ('ineligible','invalid_initial_book'),0),
 ('future_only_no_lookahead', D, [q(1001,1,no=56)], ('ineligible','no_initial_book'),0),
 ('base_passive', D, [q(1000,1,yes=40,no=59)], ('censored','missing_expiry_observation'),0),
 ('stress_marketable', D, [q(1000,1,yes=40,no=59)], ('ineligible','marketable'),1),
 ('bid_plus_one_above_mid', replace(D,rule='bid+1c'), [q(1000,1,yes=40,no=59)], ('ineligible','bid_plus_one_above_mid'),0),
 ('negative_price', replace(D,rule='mid-2c'), [q(1000,1,yes=0,no=99)], ('ineligible','price_out_of_range'),0),
 ('cross_at_expiry', D, [q(1000,1),q(1120,2),q(1240,3,no=56)], ('complete_non_crossing','covered_to_expiry'),0),
 ('duplicate_time', D, [q(1000,1),q(1000,2)], ('ineligible','prior_chronology'),0),
 ('wrong_ticker', D, [replace(q(1000,1),ticker='wrong')], ('ineligible','invalid_identity_or_clock'),0),
 ('invalid_later_book', D, [q(1000,1),replace(q(1100,2),yes_size=0)], ('censored','invalid_subsequent_book'),0),
 ('no_side_base', replace(D,side='no'), [q(1000,1),q(1120,2),q(1240,3)], ('complete_non_crossing','covered_to_expiry'),0),
 ('post_terminal_ignored', D, [q(1000,1),q(1100,2,no=56),q(1090,9)], ('crossing_only','strict_through'),0),
 ('time_reversal', D, [q(1000,1),q(999,2)], ('ineligible','prior_chronology'),0),
 ('exact_120_gap', D, [q(1000,1),q(1120,2,no=56)], ('crossing_only','strict_through'),0),
 ('stress_crossing', D, [q(1000,1),q(1100,2,no=55)], ('crossing_only','strict_through'),1),
 ('stress_out_of_range', replace(D,rule='mid'), [q(1000,1,yes=98,no=0)], ('ineligible','price_out_of_range'),1),
]
results=[case(*c) for c in cases]
out=dict(prereg_commit='05dcda69b', synthetic_only=True, fixtures=len(results),
         passed=sum(x['passed'] for x in results), failures=sum(not x['passed'] for x in results), cases=results)
Path(__file__).with_name('results.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='cases'},indent=2))
for x in results:
    if not x['passed']: print('FAIL',x)
raise SystemExit(bool(out['failures']))
