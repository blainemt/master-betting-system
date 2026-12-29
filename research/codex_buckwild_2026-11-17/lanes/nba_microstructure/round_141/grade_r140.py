#!/usr/bin/env python3
"""One-date, post-gate descriptive scorer for the frozen R140 cohort; GET only."""
import base64
import collections
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import urllib.parse
import urllib.request
import uuid

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'round_140'
CUTOFF = dt.datetime(2026, 12, 2, 12, tzinfo=dt.timezone.utc)
PINS = {'PREREG.md': '784d83d478a6c776fef5c913b56c7070656b1f054a42b2583c12d2b0deaf90cc',
        'cohort_2026-12-01.json': '3d53c1d89e716b1f00192f5c96dfa248096095de388aeae584eef01543da64e6',
        'capture_2026-12-01.json.gz': 'ce6b12a0dc101afe11f7418f6d4f24ecb394f2e0b2fa88b16d03d4c1c7ac5045'}


def now():
    return dt.datetime.now(dt.timezone.utc)


def require_cutoff():
    if now() < CUTOFF:
        raise RuntimeError('R140 gate closed: wait until Dec 2, 2026 04:00 PT and terminal status for the entire date')


def fee(p):
    return 0.07*p*(1-p)


def validate(rows, markets):
    """Refuse partial dates or ambiguous/contradictory identities before any score."""
    tickers = [r['second']['ticker'] for r in rows]
    if not tickers or len(set(tickers)) != len(tickers) or set(tickers) != set(markets):
        raise ValueError('missing, extra, empty or duplicate ticker')
    outcomes = {}
    counts = collections.Counter()
    grouped = collections.defaultdict(list)
    for row in rows:
        ticker = row['second']['ticker']
        m = markets[ticker]
        if m.get('ticker') != ticker:
            raise ValueError('mismatched market ticker')
        if m.get('status') not in ('settled', 'finalized'):
            raise ValueError('date not fully terminal')
        result = m.get('result')
        if result not in ('yes', 'no', 'void'):
            raise ValueError('unsupported terminal result')
        counts[result] += 1
        outcomes[ticker] = result
        grouped[row['event']].append(ticker)
    parity_unverified = []
    excluded_events = set()
    for event, names in grouped.items():
        if len(names) > 2:
            raise ValueError('more than two eligible contracts in event')
        if len(names) == 1:
            parity_unverified.append(event)
        elif 'void' in [outcomes[t] for t in names]:
            excluded_events.add(event)
        elif {outcomes[t] for t in names} != {'yes', 'no'}:
            raise ValueError('opposing winner outcomes do not complement')
    return outcomes, counts, excluded_events, parity_unverified


def score(rows, markets):
    outcomes, counts, excluded, unverified = validate(rows, markets)
    cells = collections.defaultdict(list)
    selected = collections.defaultdict(list)
    excluded_void = 0
    for row in rows:
        result = outcomes[row['second']['ticker']]
        if result == 'void' or row['event'] in excluded:
            excluded_void += 1
            continue
        for side in ('YES', 'NO'):
            y = int(result.lower() == side.lower())
            ask = row['second']['ask' if side == 'YES' else 'no_ask']
            for name, key in (('baseline', 'p0_yes'), ('plus', 'pplus_yes'), ('minus', 'pminus_yes'), ('ask', None)):
                p = ask if key is None else (row[key] if side == 'YES' else 1-row[key])
                pp = max(1e-9, min(1-1e-9, p))
                cells[side+'_'+name].append({'p': p, 'y': y, 'll': -(y*math.log(pp)+(1-y)*math.log(1-pp)),
                                            'brier': (p-y)**2, 'changed': bool(row['width_change_sign'])})
            for name in ('plus', 'minus'):
                if name+'_'+side in row['signals']:
                    selected[side+'_'+name].append((y, ask))
    result = {'input_contracts': len(rows), 'input_games': len({r['event'] for r in rows}),
              'terminal_result_counts': dict(counts), 'void_or_paired_void_excluded_contracts': excluded_void,
              'events_with_unverified_opponent_parity': unverified, 'cells': {}, 'selection': {},
              'tests_planned': 4, 'tests_run': 0, 'BH_BY': None,
              'note': 'One date: descriptive only; no confidence interval or inference. Fee proxy and displayed asks are not fills; rules not independently verified.'}
    for side in ('YES', 'NO'):
        for name in ('baseline', 'plus', 'minus', 'ask'):
            values = cells[side+'_'+name]
            if values:
                result['cells'][side+'_'+name] = {'n': len(values), 'hit_rate': sum(v['y'] for v in values)/len(values),
                    'mean_probability': sum(v['p'] for v in values)/len(values),
                    'log_loss': sum(v['ll'] for v in values)/len(values), 'brier': sum(v['brier'] for v in values)/len(values)}
            else:
                result['cells'][side+'_'+name] = {'n': 0, 'hit_rate': None, 'mean_probability': None, 'log_loss': None, 'brier': None}
        for name in ('plus', 'minus'):
            key = side+'_'+name
            v = selected[key]
            stressed = [(y, a+.01) for y, a in v if a+.01 < 1]
            def roi(pairs):
                cost = sum(a+fee(a) for _, a in pairs)
                return (sum(y for y, _ in pairs)-cost)/cost if cost else None
            baseline, challenger = cells[side+'_baseline'], cells[key]
            changed = {}
            for group in (False, True):
                differences = [b['ll']-c['ll'] for b,c in zip(baseline,challenger) if b['changed'] == group]
                changed['changed' if group else 'unchanged'] = {'n': len(differences),
                    'mean_log_loss_gain_vs_midpoint': sum(differences)/len(differences) if differences else None}
            result['selection'][key] = {'n': len(v), 'roi_fee_proxy': roi(v), 'stress_n': len(stressed),
                'stress_excluded': len(v)-len(stressed), 'roi_plus_1c_fee_proxy': roi(stressed), 'subgroups': changed}
    return result


def main():
    require_cutoff()  # Must be before reading cohort, receipts, or issuing requests.
    for name, digest in PINS.items():
        if hashlib.sha256((SOURCE/name).read_bytes()).hexdigest() != digest:
            raise RuntimeError('frozen input hash mismatch: '+name)
    cohort = json.loads((SOURCE/'cohort_2026-12-01.json').read_text())
    if cohort['summary']['date_pt'] != '2026-12-01' or cohort['summary']['capture_sha256'] != PINS['capture_2026-12-01.json.gz']:
        raise RuntimeError('capture/date mismatch')
    rows = cohort['rows']
    names = [r['second']['ticker'] for r in rows]
    if not names or len(set(names)) != len(names):
        raise RuntimeError('invalid cohort identity')
    records = []
    for ticker in names:
        url = 'https://api.elections.kalshi.com/trade-api/v2/markets/'+urllib.parse.quote(ticker, safe='')
        record = {'ticker': ticker, 'url': url, 'start_utc': now().isoformat()}
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'paper-research/1.0', 'Accept': 'application/json'})
            with urllib.request.urlopen(request, timeout=12) as response:
                raw = response.read(1_000_001)
                record['http_status'] = response.status
            if len(raw) > 1_000_000:
                raise ValueError('response exceeds limit')
            record['body_sha256'] = hashlib.sha256(raw).hexdigest()
            record['body_base64'] = base64.b64encode(raw).decode('ascii')
        except Exception as exc:
            record['error'] = type(exc).__name__ + ': ' + str(exc)[:160]
        record['end_utc'] = now().isoformat()
        records.append(record)
    suffix = now().strftime('%Y%m%dT%H%M%S')+'_'+uuid.uuid4().hex[:8]
    receipt = HERE / ('settlement_attempt_'+suffix+'.json')
    with receipt.open('x') as out:
        json.dump({'cohort_sha256': PINS['cohort_2026-12-01.json'], 'records': records}, out, indent=2, sort_keys=True)
        out.write('\n')
    if any('error' in r for r in records):
        raise RuntimeError('incomplete attempt saved; no outcomes scored: '+str(receipt))
    markets = {r['ticker']: json.loads(base64.b64decode(r['body_base64'], validate=True))['market'] for r in records}
    summary = score(rows, markets)
    summary['receipt'] = receipt.name
    summary['receipt_sha256'] = hashlib.sha256(receipt.read_bytes()).hexdigest()
    output = HERE / ('settlement_summary_'+suffix+'.json')
    with output.open('x') as out:
        json.dump(summary, out, indent=2, sort_keys=True)
        out.write('\n')
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
