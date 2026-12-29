#!/usr/bin/env python3
"""Explicitly exploratory audit of the second, timestamped price source."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import gzip
import json
import re
import sqlite3

import numpy as np

import experiment as e


def aliases(code, sport):
    groups = {'nba': [('GS', 'GSW'), ('NO', 'NOP'), ('NY', 'NYK'), ('SA', 'SAS'),
                      ('WSH', 'WAS'), ('PHO', 'PHX'), ('UTAH', 'UTA'), ('BRK', 'BKN')],
              'nhl': [('SJ', 'SJS'), ('LA', 'LAK'), ('TB', 'TBL'), ('NJ', 'NJD'), ('WAS', 'WSH')],
              'nfl': [('LA', 'LAR'), ('WSH', 'WAS'), ('JAC', 'JAX')]}
    for group in groups.get(sport, []):
        if code in group:
            return set(group)
    return {code}


def fixture_keys(s, event):
    h, a = aliases(event['home_abbr'], s['sport']), aliases(event['away_abbr'], s['sport'])
    day = datetime.fromisoformat(s['date']).strftime('%y%b%d').upper()
    return {day+ac+hc for ac in a for hc in h}, h, a


def raw_number(m, key):
    v = m.get(key+'_dollars')
    if v is not None:
        return float(v)
    return float(m[key])/100 if m.get(key) is not None else None


def ladder_constraint(r, s, event):
    """Explicit dated fixture + native-ID + half-point greater semantics."""
    tokens, home, away = fixture_keys(s, event)
    event_token = r['kalshi_event'].split('-')[-1]
    if event_token not in tokens or r['league'] != s['sport']:
        return None
    if r['event_id'] and str(r['event_id']) != str(s['event_id']):
        return None
    m = json.loads(r['raw_json'])
    strike = m.get('floor_strike')
    if not isinstance(strike, (float, int)) or abs(strike % 1 - .5) > 1e-8:
        return None
    if m.get('strike_type') != 'greater' or m.get('market_type') != 'binary':
        return None
    if not m.get('rules_primary') or not m.get('rules_secondary'):
        return None
    if m.get('status') not in ('active', 'open') or m.get('result'):
        return None
    if r['market'] == 'TOTAL':
        if not re.search(r'over\s+'+re.escape(str(float(strike))), m.get('yes_sub_title', ''), re.I):
            return None
        return float(strike), True
    suffix = r['ticker'].split('-')[-1]
    match = re.match(r'^([A-Z]+)\d', suffix)
    if not match:
        return None
    team = match[1]
    if team in home and team not in away:
        return float(strike), True
    if team in away and team not in home:
        return -float(strike), False
    return None


def prepare():
    e.verify_lock()
    if (e.HERE/'ladder_forecast_lock.json').exists():
        verify()
        print('Supplemental lock already exists and matches.')
        return
    raw = e.read_rows('input_schedule.jsonl.gz')
    events = e.read_rows('input_events.jsonl.gz')
    schedule, _ = e.schedules(raw, events)
    event_map = {v['event_id']: v for v in events}
    with gzip.open(e.HERE/'input_scores.json.gz', 'rt') as f:
        scores = json.load(f)
    h = {sp: e.all_histories(scores[sp], sp) for sp in e.SPORTS}
    artifacts = e.load('model_artifacts.json')
    bytoken = defaultdict(list)
    for s in schedule:
        tokens, _, _ = fixture_keys(s, event_map[s['event_id']])
        for token in tokens:
            bytoken[token].append(s)
    entries, closes, excluded = {}, {}, Counter()
    c = sqlite3.connect(f'file:{e.ROOT}/data/snapshots.db?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    scanned, matched = 0, Counter()
    for r in c.execute("""SELECT * FROM kalshi_ladder_snapshot WHERE market IN ('SPREAD','TOTAL')
                           AND fetched_at>='2026-10-28' AND fetched_at<'2026-11-04' ORDER BY id"""):
        scanned += 1
        r = dict(r)
        ss = bytoken.get(r['kalshi_event'].split('-')[-1], [])
        if len(ss) != 1:
            excluded['outside_registered_fixture_or_ambiguous_token'] += 1
            continue
        s = ss[0]
        parsed = ladder_constraint(r, s, event_map[s['event_id']])
        if parsed is None:
            excluded['fixture_or_raw_semantics_not_verified'] += 1
            continue
        at = e.stamp(r['fetched_at'])
        if not at or at >= e.stamp(s['start']):
            excluded['not_strictly_prestart'] += 1
            continue
        ya, na = r['yes_ask'], r['no_ask']
        if ya is None or na is None or not 0 < ya < 1 or not 0 < na < 1 or ya+na < 1-1e-9:
            excluded['invalid_or_crossed_paired_asks'] += 1
            continue
        m = json.loads(r['raw_json'])
        if any(abs(r[k]-raw_number(m, k)) > 1e-8 for k in ('yes_ask', 'no_ask')):
            excluded['raw_and_normalized_ask_disagree'] += 1
            continue
        if any(r[k+'_bid'] is not None and r[k+'_bid'] > r[k+'_ask'] for k in ('yes', 'no')):
            excluded['crossed_native_bid_ask'] += 1
            continue
        key = r['ticker']
        pair = dict(snapshot=r, fixture={k: v for k, v in s.items() if k != 'receipts'},
                    threshold=parsed[0], yes_is_upper=parsed[1])
        if e.stamp(s['decision'])-timedelta(hours=24) <= at <= e.stamp(s['decision']):
            old = entries.get(key)
            if old is None or (at, r['id']) > (e.stamp(old['snapshot']['fetched_at']), old['snapshot']['id']):
                entries[key] = pair
            matched[s['date']+':'+s['sport']] += 1
        if e.stamp(s['start'])-timedelta(minutes=15) <= at < e.stamp(s['start']):
            old = closes.get(key)
            if old is None or (at, r['id']) > (e.stamp(old['snapshot']['fetched_at']), old['snapshot']['id']):
                closes[key] = pair
    c.close()
    forecasts, close_rows = [], []
    for ticker, pair in sorted(entries.items()):
        q, s = pair['snapshot'], pair['fixture']
        sport = s['sport']
        x, asof = e.features(h[sport], sport, s['date'], s['season'], s['home'], s['away'])
        art = artifacts[sport]
        assert asof < s['date'] and art['residual_cutoff'] < s['date']
        means = np.array(art['coef']) @ ((np.array(x)-art['feature_mean'])/art['feature_scale'])+art['intercept']
        market = q['market']
        center = means.sum() if market == 'TOTAL' else means[0]-means[1]
        sd = art['residual_sd']['total' if market == 'TOTAL' else 'margin']
        pu = e.tail(center, sd, pair['threshold'])
        py = pu if pair['yes_is_upper'] else 1-pu
        age = (e.stamp(s['decision'])-e.stamp(q['fetched_at'])).total_seconds()/60
        for side in ('yes', 'no'):
            upper = pair['yes_is_upper'] == (side == 'yes')
            selection = ('over' if upper else 'under') if market == 'TOTAL' else ('home' if upper else 'away')
            ask = q[side+'_ask']
            other = q['no_ask' if side == 'yes' else 'yes_ask']
            prob = py if side == 'yes' else 1-py
            row = dict(row_key=ticker+':'+side, sport=sport, event_id=s['event_id'], event_key=s['event_key'],
                date=s['date'], home=s['home'], away=s['away'], home_name=s['home_name'], away_name=s['away_name'],
                market=market, selection=selection,
                line=pair['threshold'] if market == 'TOTAL' or not upper else -pair['threshold'],
                threshold=pair['threshold'], upper=upper, decision=s['decision'], start=s['start'],
                quote_at=q['fetched_at'], quote_id=q['id'], quote_age_minutes=age, fresh=age <= 15,
                ticker=ticker, venue_side=side, ask=ask, other_ask=other, model_p=prob,
                market_p=ask/(ask+other), risk_p=max(.001, prob-.05), cost=e.unit_cost(ask),
                is_normal=e.is_normal(next(v for v in schedule if v['event_id'] == s['event_id']), market, pair['threshold']),
                raw_rules_verified=True, original_forecast_issued=False, historical_depth_verified=False,
                displayed_size=q.get(side+'_ask_size'), features_asof=asof)
            for veto, normal, label in [(False, False, 'control'), (True, False, 'veto'), (True, True, 'normal')]:
                row[label+'_rejections'] = e.admission(row, veto, normal)
            forecasts.append(row)
            z = closes.get(ticker)
            if z:
                zz = z['snapshot']
                ca, cb = zz[side+'_ask'], zz['no_ask' if side == 'yes' else 'yes_ask']
                close_rows.append(dict(row_key=row['row_key'], close_at=zz['fetched_at'],
                    close_quote_id=zz['id'], close_fair=ca/(ca+cb), exact_ticker_verified=True))
    selections = {}
    for max_age, name in [(15, 'fresh'), (1440, 'age24h')]:
        rr = [r for r in forecasts if r['quote_age_minutes'] <= max_age]
        for veto, normal, label in [(False, False, 'control'), (True, False, 'veto'), (True, True, 'normal')]:
            selections[label+'_'+name] = e.select_rows(rr, veto, normal)
    e.write_rows('ladder_entries.jsonl.gz', list(entries.values()))
    e.write_rows('ladder_closing_snapshots.jsonl.gz', list(closes.values()))
    e.write_rows('ladder_forecasts.jsonl.gz', forecasts)
    e.write_rows('ladder_closes.jsonl.gz', close_rows)
    e.save('ladder_selections.json', selections)
    e.save('ladder_coverage.json', dict(scanned=scanned, matched_snapshots=dict(matched), exclusions=dict(excluded),
        entry_tickers=len(entries), side_rows=len(forecasts),
        fresh_side_rows=dict(Counter(r['date']+':'+r['sport'] for r in forecasts if r['fresh'])),
        fresh_events={d: len({r['event_id'] for r in forecasts if r['date'] == d and r['fresh']})
                      for d in sorted({r['date'] for r in forecasts})}))
    names = ['SOURCE_RECONCILIATION.md', 'source_reconciliation.py', 'ladder_entries.jsonl.gz',
             'ladder_closing_snapshots.jsonl.gz', 'ladder_forecasts.jsonl.gz', 'ladder_closes.jsonl.gz',
             'ladder_selections.json', 'ladder_coverage.json']
    e.save('ladder_forecast_lock.json', dict(locked_at=e.now(), exploratory=True, prior_finals_already_seen=True,
        hashes={name: e.digest(e.HERE/name) for name in names}, main_lock_sha256=e.digest(e.HERE/'forecast_lock.json')))
    print(json.dumps(dict(selected={k: len(v) for k, v in selections.items()}, rows=len(forecasts)), indent=2))


def verify():
    e.verify_lock()
    for name, sha in e.load('ladder_forecast_lock.json')['hashes'].items():
        if e.digest(e.HERE/name) != sha:
            raise RuntimeError('Supplemental lock changed: '+name)


def grade():
    verify()
    raw = e.load('input_outcomes.json')
    out = dict(game_lines={r['event_key']: r for r in raw['game_lines']}, master={r['event_id']: r for r in raw['master']})
    closes = {r['row_key']: r for r in e.read_rows('ladder_closes.jsonl.gz')}
    rows = [r | closes.get(r['row_key'], {}) | e.grade_row(r, out) for r in e.read_rows('ladder_forecasts.jsonl.gz')]
    e.write_rows('ladder_graded.jsonl.gz', rows)
    metrics = {}
    selections = e.load('ladder_selections.json')
    for period, pred in [('primary_date_exploratory', lambda r: r['date'] == '2026-11-02'),
                         ('earlier_diagnostic', lambda r: r['date'] < '2026-11-02'), ('all_exploratory', lambda r: True)]:
        block = metrics[period] = {}
        for key, ids in selections.items():
            ids = set(ids)
            block[key] = e.summary([r for r in rows if pred(r) and r['row_key'] in ids])
        for label, cutoff in [('all_fresh', 0), ('p85_fresh', .85), ('p90_fresh', .90), ('p95_fresh', .95)]:
            block[label] = e.summary([r for r in rows if pred(r) and r['fresh'] and r['model_p'] >= cutoff])
        block['by_sport_market'] = {sport+':'+market: e.summary([r for r in rows if pred(r) and r['fresh'] and r['sport'] == sport and r['market'] == market])
                                    for sport in e.SPORTS for market in ['SPREAD', 'TOTAL']}
    e.save('ladder_metrics.json', dict(exploratory=True, periods=metrics))
    print(json.dumps(metrics['primary_date_exploratory'], indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('stage', choices=['prepare', 'grade'])
    a = p.parse_args()
    {'prepare': prepare, 'grade': grade}[a.stage]()
