"""Offline scan -> select -> rescan -> freshness -> accept-stub demonstration.

Run: python -m research.live_snipe.dry_run --demo
Or:  python -m research.live_snipe.dry_run --fixture /path/to/fixture.json
Fixture keys: plan (legs, market, rfq, yes_price, amount), scan_rows,
fresh_rows, quote, quote_fetched_at, now (Unix seconds). No timestamps are renewed.
No network clients or real accept callbacks are supported.

Not authorized to snipe without Blaine's explicit yes on exact legs/price/amount.
"""
import argparse
import copy
import json
import math
from pathlib import Path

from engine import parlay_rules
from research.live_snipe import freshness, select_combo
from research.live_snipe.live_placeable import rebuild_snapshot
from research.live_snipe.shadow import evidence_reasons

AUTHORIZATION = "not authorized to snipe without Blaine's explicit yes on exact legs/price/amount"


def demo_fixture():
    """Synthetic observations, deliberately independent of real markets/orders."""
    now = 1_792_620_000.0
    row = dict(ticker='OFFLINE-DEMO-PROP', game='OFFLINE-A@B', who='Demo Player',
               stat='pts', est=.99, p_model=.99, live_estimated=True,
               ask=.89, bid=.87, starter=True, fouls=1, period=2, margin=2,
               state='in', scan_ts=now, quote_ts=now, model_ts=now,
               market_status='active', est_stale=False)
    plan = dict(legs=[dict(row)], market='OFFLINE-COMBO', rfq='OFFLINE-RFQ',
                yes_price=.95, amount=10)
    return dict(plan=plan, scan_rows=[dict(row)], fresh_rows=[dict(row)],
                quote=dict(status='open', rfq_id=plan['rfq'],
                           market_ticker=plan['market'], yes_price=.95),
                quote_fetched_at=now, now=now)


def run(fixture):
    """Run only local fixture data; return a JSON-serializable audit record.

    Selection must retain every planned ticker. A smaller ticket is not the exact
    plan and cannot reach the stub. The stub is local and cannot be overridden.
    """
    fixture = copy.deepcopy(fixture)
    events = []
    result = dict(would_accept=False, accepted=False, events=events,
                  authorization=AUTHORIZATION, reasons=[])
    try:
        plan = fixture['plan']
        amount = plan['amount']
        if (isinstance(amount, bool) or not isinstance(amount, (int, float))
                or not math.isfinite(amount) or amount <= 0):
            raise ValueError('Plan amount must be positive and finite')
        tickers = [leg['ticker'] for leg in plan['legs']]
        if not tickers or len(set(tickers)) != len(tickers):
            raise ValueError('Plan requires unique, nonempty legs')
        for row in fixture['scan_rows'] + fixture['fresh_rows']:
            problems = evidence_reasons(row, fixture['now'])
            if problems:
                raise ValueError('; '.join(problems))
        rows = [rebuild_snapshot(r) for r in fixture['scan_rows'] if r['ticker'] in tickers]
        if len(rows) != len(tickers) or {r['ticker'] for r in rows} != set(tickers):
            raise ValueError('Scan must contain every exact planned leg once')
        events.append(dict(stage='scan', tickers=[r['ticker'] for r in rows]))
        selected = parlay_rules.select([select_combo.to_leg(r) for r in rows], stake=amount)
        events.append(dict(stage='select', tickers=[r['ticker'] for r in selected['legs']]))
        if {r['ticker'] for r in selected['legs']} != set(tickers):
            result['reasons'] = ['Selection did not retain exact planned legs']
            result['selection_rejections'] = [reasons for _, reasons in selected['rejected']]
            return result
        events.append(dict(stage='rescan', tickers=tickers))
        fresh_rows = [rebuild_snapshot(r) for r in fixture['fresh_rows']]
        verdict = freshness.check(plan, fresh_rows, fixture['quote'],
                                  fixture['quote_fetched_at'], now=fixture['now'])
        events.append(dict(stage='freshness_check', ok=verdict['ok'], reasons=verdict['reasons']))
        result.update(reasons=verdict['reasons'], verdict=verdict)
        if verdict['ok']:
            # This is the only accept stub: append evidence, never submit anything.
            events.append(dict(stage='accept_stub', would_accept=True, tickers=tickers,
                               market=plan.get('market'), rfq=plan.get('rfq'),
                               yes_price=verdict['yes_price'], amount=amount))
            result['would_accept'] = True
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        result['reasons'] = [f'Invalid fixture: {exc}']
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--demo', action='store_true')
    source.add_argument('--fixture', type=Path)
    args = parser.parse_args(argv)
    fixture = demo_fixture() if args.demo else json.loads(args.fixture.read_text())
    result = run(fixture)
    print(json.dumps(result, indent=2))
    return 0 if result['would_accept'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
