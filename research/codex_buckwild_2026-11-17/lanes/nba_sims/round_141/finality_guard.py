#!/usr/bin/env python3
"""Conservative offline gate for saved ESPN game and Kalshi market objects.

Run only on properly embargo-released receipts, never fetches data. This gate
is an extra safeguard, not proof of provider accuracy or actual execution.
"""
import argparse
import datetime as dt
import json
import math
from zoneinfo import ZoneInfo


def validate(ids, tickers, games, markets):
    if not ids or not tickers:
        raise ValueError('empty frozen cohort')
    by_id = {}
    for game in games:
        ident = str(game['id'])
        if ident in by_id:
            raise ValueError('duplicate game')
        by_id[ident] = game
    if set(by_id) != set(map(str, ids)):
        raise ValueError('missing or extra game')
    for game in by_id.values():
        comp = game['competitions'][0]
        st = comp['status']['type']
        if st.get('name') != 'STATUS_FINAL' or st.get('state') != 'post' or st.get('completed') is not True:
            raise ValueError('not normal final')
        teams = comp['competitors']
        if len(teams) != 2 or {x.get('homeAway') for x in teams} != {'home', 'away'}:
            raise ValueError('invalid competitors')
        for team in teams:
            value = float(team['score'])
            if not math.isfinite(value) or value <= 0 or value != int(value):
                raise ValueError('invalid score')
    if set(markets) != set(tickers):
        raise ValueError('missing or extra market')
    nonbinary = []
    for ticker, market in markets.items():
        if market.get('ticker') != ticker or market.get('status') not in ('settled', 'finalized'):
            raise ValueError('market not final')
        result = market.get('result')
        value = market.get('settlement_value_dollars', market.get('settlement_value'))
        if result not in ('yes', 'no') or value is None:
            nonbinary.append(ticker)
            continue
        try:
            number = float(value)
            expected = (1 if result == 'yes' else 0) * (1 if market.get('settlement_value_dollars') is not None else 100)
            if not math.isfinite(number) or abs(number - expected) > 1e-9:
                nonbinary.append(ticker)
        except (ValueError, TypeError):
            nonbinary.append(ticker)
    return {'normal_final_games': len(by_id), 'markets': len(markets), 'nonbinary_or_ambiguous': nonbinary}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('receipt', help='saved JSON with ids, tickers, games and markets')
    args = parser.parse_args()
    if dt.datetime.now(ZoneInfo('America/Los_Angeles')) < dt.datetime(2026, 12, 2, 10, tzinfo=ZoneInfo('America/Los_Angeles')):
        raise RuntimeError('R140 outcomes sealed until Dec 2 10:00 PT')
    with open(args.receipt) as f:
        data = json.load(f)
    print(json.dumps(validate(data['ids'], data['tickers'], data['games'], data['markets']), indent=2))

if __name__ == '__main__':
    main()
