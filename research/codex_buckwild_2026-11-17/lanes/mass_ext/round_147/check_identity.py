#!/usr/bin/env python3
"""Offline adversarial tests of R141 selector using invented records only.

No frozen receipts, quotes, outcomes, network, or other cohorts are read.
"""
import copy
import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
source = Path(__file__).resolve().parent.parent / 'round_141'
sys.path.insert(0, str(source))
spec = importlib.util.spec_from_file_location('r141capture', source / 'capture.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

D = dt.datetime(2026, 12, 1, 12, tzinfo=dt.timezone.utc)
schedule = [{'id': 'fixture-game', 'date': '2026-12-01T20:00:00Z',
             'status': {'type': {'state': 'pre'}},
             'competitions': [{'competitors': [
                 {'team': {'displayName': 'Alpha'}},
                 {'team': {'displayName': 'Beta'}}]}]}]
suffix = '26DEC01ALPHABETA'
we = 'KXNCAAMBGAME-' + suffix
se = 'KXNCAAMBSPREAD-' + suffix

def market(ticker, event, subtitle):
    return {'ticker': ticker, 'event_ticker': event, 'status': 'active',
            'yes_sub_title': subtitle, 'yes_bid_dollars': '0.45',
            'yes_ask_dollars': '0.55', 'no_ask_dollars': '0.55',
            'yes_bid_size_fp': '4.00', 'yes_ask_size_fp': '4.00',
            'rules_primary': 'Fixture primary', 'rules_secondary': 'Fixture secondary'}

def fixtures(duplicate=False):
    alpha = market(we + '-A', we, 'Alpha')
    beta = market(we + ('-A' if duplicate else '-B'), we, 'Beta')
    spread = market(se + '-A5', se, 'Alpha wins by over 5.5 points')
    spread.update(strike_type='greater', cap_strike=None, floor_strike=5.5)
    return [{'event_ticker': we, 'markets': [alpha, beta]}], [{'event_ticker': se, 'markets': [spread]}]

def run(duplicate):
    w, s = fixtures(duplicate)
    selected, counts = module.select(copy.deepcopy(schedule), w, s, D)
    # Independently recover the subtitle from the raw dict as the selector does;
    # this is the document actually used for price and rules.
    by_ticker = {m['ticker']: m for m in w[0]['markets']}
    chosen = selected[0] if selected else None
    return {'selected_games': len(selected),
            'selected_team': chosen['team'] if chosen else None,
            'raw_ticker_subtitle': by_ticker[chosen['winner_ticker']]['yes_sub_title'] if chosen else None,
            'selected_ticker': chosen['winner_ticker'] if chosen else None,
            'excluded': {k: v for k, v in counts.items() if k.startswith('game_excluded_')}}

normal = run(False)
adversarial = run(True)
assert normal['selected_games'] == 1 and normal['selected_team'] == normal['raw_ticker_subtitle'].lower()
assert adversarial['selected_games'] == 1 and adversarial['selected_team'] != adversarial['raw_ticker_subtitle'].lower()
print(json.dumps({'fixtures_only': True, 'normal': normal, 'duplicate_ticker': adversarial}, indent=2))
