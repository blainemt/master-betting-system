#!/usr/bin/env python3
"""Independent receipts/mechanics checks; never changes model or selections."""
from collections import defaultdict
import gzip
import json
from pathlib import Path
import math
import re

import experiment as e
import source_reconciliation as s


def run():
    e.verify_lock()
    s.verify()
    all_rows = []
    source_checks = {}
    for prefix in ('', 'ladder_'):
        rows = e.read_rows(prefix+'forecasts.jsonl.gz')
        graded = {r['row_key']: r for r in e.read_rows(prefix+'graded.jsonl.gz')}
        for r in rows:
            assert not {'y', 'home_score', 'away_score', 'actual'} & r.keys()
            assert r['features_asof'] < r['date']
            assert e.stamp(r['quote_at']) <= e.stamp(r['decision']) < e.stamp(r['start'])
            assert 0 <= r['quote_age_minutes'] <= 1440
            assert abs((e.stamp(r['start'])-e.stamp(r['decision'])).total_seconds()-1800) < 1e-6
        by_event = defaultdict(list)
        for r in rows:
            by_event[(r['event_id'], r['market'], r['threshold'], r.get('ticker'))].append(r)
        for pp in by_event.values():
            assert len(pp) == 2
            assert abs(sum(r['model_p'] for r in pp)-1) < 1e-10
            yy = [graded[r['row_key']]['y'] for r in pp]
            if None not in yy:
                assert sum(yy) == 1
        selection = e.load(prefix+'selections.json')
        index = {r['row_key']: r for r in rows}
        for label, ids in selection.items():
            selected = [index[k] for k in ids]
            assert len({r['event_id'] for r in selected}) == len(selected)
            assert all(not e.admission(r, veto=label.startswith(('veto', 'normal')), normal=label.startswith('normal')) for r in selected)
            assert all(r['quote_age_minutes'] <= (15 if label.endswith('fresh') else 1440) for r in selected)
        source_checks[prefix or 'master_'] = dict(forecast_rows=len(rows), complementary_groups=len(by_event),
                                                locked_labels_absent=True, asof_checks=True, selectors_verified=True)
        all_rows.extend(rows)
    # Same own-model probabilities across price sources, despite different asks/times.
    same = defaultdict(list)
    for r in all_rows:
        same[(r['sport'], r['event_id'], r['market'], r['threshold'], r['upper'])].append(r['model_p'])
    cross_source_max_difference = max(max(v)-min(v) for v in same.values())
    assert cross_source_max_difference < 1e-10
    semantic_checks = 0
    for pair in e.read_rows('ladder_entries.jsonl.gz'):
        q = pair['snapshot']
        body = json.loads(q['raw_json'])
        strike = body['floor_strike']
        assert abs(q['line']-(strike if q['market'] == 'TOTAL' else -strike)) < 1e-8
        if q['market'] == 'SPREAD':
            assert re.search(r'wins by over\s+'+re.escape(str(float(strike))), body['yes_sub_title'])
        suffix = q['ticker'].split('-')[-1]
        assert int(re.search(r'(\d+)$', suffix)[1]) == math.ceil(strike)
        semantic_checks += 1
    # Direct parity with the earlier saved G01 receipt, at identical offered lines.
    prior = Path(e.ROOT/'research/codex_100ideas_2026-11-02/game_predictions.jsonl.gz')
    with gzip.open(prior, 'rt') as f:
        old = [json.loads(x) for x in f if json.loads(x)['experiment'] == 'G01']
    index = {(r['event_key'], r['market'], r['line']): r['model_p'] for r in all_rows
             if r['selection'] in ('home', 'over')}
    differences = []
    for r in old:
        key = r['event_key'], {'moneyline': 'ML', 'spread': 'SPREAD', 'total': 'TOTAL'}[r['market']], r['line']
        if key in index:
            differences.append(abs(r['p']-index[key]))
    assert differences and max(differences) < 1e-10
    official_matches = []
    if (e.HERE/'official_market_checks.json').exists():
        api = e.load('official_market_checks.json')
        markets = {r['data']['market']['ticker']: r['data']['market'] for r in api
                   if r.get('status') == 200 and r.get('data', {}).get('market')}
        selected_ids = set(e.load('ladder_selections.json')['control_age24h'])
        for r in e.read_rows('ladder_graded.jsonl.gz'):
            if r['row_key'] not in selected_ids:
                continue
            market = markets.get(r['ticker'])
            assert market and market['result'] in ('yes', 'no')
            assert r['y'] == int(market['result'] == r['venue_side'])
            official_matches.append(r['row_key'])
    e.save('verification.json', dict(checked_at=e.now(), sources=source_checks,
        original_G01_matching_receipts=len(differences), original_G01_max_p_difference=max(differences),
        cross_source_max_p_difference=cross_source_max_difference,
        ladder_native_strike_semantic_checks=semantic_checks,
        selected_official_settlement_matches=official_matches,
        all_checks_passed=True, source_reconciliation_exploratory=True))
    print(json.dumps(e.load('verification.json'), indent=2))


if __name__ == '__main__':
    run()
