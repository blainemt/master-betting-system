#!/usr/bin/env python3
"""Fictional-only checks of committed R803 functions. No cohort or API access."""
import ast
import collections
import datetime as dt
import json
import math
import subprocess
from types import SimpleNamespace
from zoneinfo import ZoneInfo

REV = '4d65a714f'
PATH = 'research/codex_buckwild_2026-11-17/round_803/capture.py'
source = subprocess.check_output(['git', 'show', REV + ':' + PATH], text=True)
tree = ast.parse(source)
nodes = [x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name in ('teams', 'prior_ids', 'select')]
assert len(nodes) == 3

class Selector:
    norm = staticmethod(lambda x: x.lower().strip())
    schedule = staticmethod(lambda target, date: target)
    event_map = staticmethod(lambda events, series, date: events)
    rows = staticmethod(lambda event: event)
    same_teams = staticmethod(lambda names, names2: set(names) == set(names2))

spreads = [dict(team=t, strike=k, ask=ask, bid=bid, ticker=f'{t}-{k}')
           for t in ('alpha', 'beta')
           for k, ask, bid in [(1.5, .51, .49), (3.5, .44, .42)]]
r = SimpleNamespace(SERIES=['spread', 'game'], spreads=lambda event, gr: event)
ns = dict(collections=collections, dt=dt, ET=ZoneInfo('America/New_York'), s=Selector(), r=r, math=math)
exec(compile(ast.Module(body=nodes, type_ignores=[]), PATH, 'exec'), ns)

def event(event_id, ids=('A', 'C'), state='post'):
    return {'id': event_id, 'date':'2026-12-01T18:00:00Z', 'status':{'type':{'state':state}},
            'competitions':[{'competitors':[{'team':{'id': i, 'name': n}} for i,n in zip(ids, ('alpha','other'))]}]}

def select(prior):
    target = [dict(id='target', start=dt.datetime(2026,12,2,23,tzinfo=dt.timezone.utc),
                   teams=['alpha','beta'], competitions=[{'competitors':[
                       {'team':{'id':'A','name':'alpha'}}, {'team':{'id':'B','name':'beta'}}]}])]
    return ns['select'](target, prior, {'ev':spreads}, {'ev':{'alpha':{},'beta':{}}},
                        dt.datetime(2026,12,2,14,tzinfo=dt.timezone.utc), dt.date(2026,12,2))

one, counts = select([event('p1')])
assert len(one)==1 and one[0]['spread_team_prior'] and one[0]['p1_yes'] < one[0]['p0_yes']
two, counts2 = select([event('p2', ('B','C'))])
assert len(two)==1 and not two[0]['spread_team_prior'] and two[0]['p1_yes'] > two[0]['p0_yes']
nonfinal, cnon = select([event('p1', state='in')])
assert not nonfinal and cnon['prior_not_final']==1
both, cboth = select([event('p1'),event('p2',('B','D'))])
assert not both and cboth['excluded_not_asymmetric_prior_final']==1
dup, cdup = select([event('p1'),event('p1')])
assert len(dup)==1 and cdup['prior_final_events']==2
malformed = event('p2',('B','D')); del malformed['competitions'][0]['competitors'][1]['team']['id']
missing, cmissing = select([event('p1'), malformed])
assert len(missing)==1 and cmissing['prior_bad_event']==1
print(json.dumps({
  'revision': REV,
  'fictional_checks': {
    'fatigued_spread_team_shifts_down': 'PASS',
    'fatigued_opponent_shifts_up': 'PASS',
    'nonfinal_prior_only_excluded': 'PASS',
    'two_observed_prior_teams_excluded': 'PASS',
    'duplicate_prior_event': 'FAIL: counted twice and selected despite original duplicate-game exclusion',
    'malformed_prior_for_opponent': 'FAIL: prior_bad_event recorded but target selected as asymmetric'
  },
  'fixture_counts': {'duplicate_prior_final_events': cdup['prior_final_events'], 'duplicate_selected': len(dup),
                     'malformed_prior_bad_event': cmissing['prior_bad_event'], 'malformed_selected': len(missing)},
  'validation_calendar_dates': 7,
  'minimum_inference_dates': 10,
  'real_prices_or_outcomes_read': False
}, indent=2))
