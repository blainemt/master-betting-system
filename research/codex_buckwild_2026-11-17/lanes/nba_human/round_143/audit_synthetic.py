#!/usr/bin/env python3
"""Offline counterexamples only; no cohort, outcome, price or network access."""
import copy
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('winner_scorer', HERE.parent / 'round_142' / 'score_winner_cohorts.py')
scorer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scorer)

row = {'espn_game_id':'synthetic-1', 'home':'HOU', 'away':'TOR', 'team':'HOU',
       'ticker':'MOCK-TICKER', 'event_ticker':'MOCK-EVENT', 'direction':'YES'}
game = {'header':{'id':'synthetic-1', 'competitions':[{
    'status':{'type':{'name':'STATUS_FINAL','completed':True}},
    'competitors':[{'homeAway':'home','team':{'abbreviation':'HOU'},'score':'110'},
                   {'homeAway':'away','team':{'abbreviation':'TOR'},'score':'100'}]}]}}
market = {'market':{'ticker':'MOCK-TICKER', 'event_ticker':'MOCK-EVENT',
                    'status':'settled', 'result':'yes', 'rules_primary':'Full game winner including overtime'}}

def trial(label, g, m, desired):
    result, errors = scorer.validate(row, g, m)
    accepted = result is not None
    return {'case':label, 'accepted':accepted, 'desired_accepted':desired,
            'control_passes':accepted == desired, 'result':result, 'errors':errors}

results = [trial('valid baseline', game, market, True)]
wrong_event = copy.deepcopy(market)
wrong_event['market']['event_ticker'] = 'MOCK-OTHER-EVENT'
results.append(trial('different event metadata', game, wrong_event, False))
wrong_roles = copy.deepcopy(game)
wrong_roles['header']['competitions'][0]['competitors'][0]['homeAway'] = 'away'
wrong_roles['header']['competitions'][0]['competitors'][1]['homeAway'] = 'home'
results.append(trial('swapped official home-away roles', wrong_roles, market, False))
wrong_terms = copy.deepcopy(market)
wrong_terms['market']['rules_primary'] = 'First-half winner excluding overtime'
results.append(trial('incompatible market rules', game, wrong_terms, False))
wrong_result = copy.deepcopy(market)
wrong_result['market']['result'] = 'no'
results.append(trial('result contradicts final score', game, wrong_result, False))

assert results[0]['control_passes'] and results[-1]['control_passes']
payload = {'scope':'synthetic mock objects only; not observations of actual cohorts',
           'economic_tests':0,'cases':results,
           'note':'validate is one component; earlier capture verification or later external checks might supply missing gates.'}
print(json.dumps(payload,indent=2))
