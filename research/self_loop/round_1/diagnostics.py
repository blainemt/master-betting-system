#!/usr/bin/env python3
"""Reproduce descriptive subgroup/constraint tables from locked forecasts."""
import experiment as e
import source_reconciliation as s


def run():
    e.verify_lock()
    s.verify()
    rows = e.read_rows('ladder_graded.jsonl.gz')
    groups = {}
    for sport in e.SPORTS:
        for market in ('SPREAD', 'TOTAL'):
            rr = [r for r in rows if r['fresh'] and r['model_p'] >= .85 and
                  r['sport'] == sport and r['market'] == market]
            if rr:
                cost = sum(r['cost'] for r in rr)
                wins = sum(r['y'] for r in rr if r['y'] is not None)
                groups[sport+':'+market] = dict(n=len(rr), events=len({r['event_id'] for r in rr}),
                    dates=len({r['date'] for r in rr}), mean_p=sum(r['model_p'] for r in rr)/len(rr),
                    wins=wins, hit=wins/len(rr), debit=cost, roi=wins/cost-1,
                    exact_ticker_close_coverage=sum('close_fair' in r for r in rr)/len(rr))
    e.save('ladder_subgroups.json', groups)
    constraints = {}
    for prefix in ('', 'ladder_'):
        rr = [r for r in e.read_rows(prefix+'forecasts.jsonl.gz') if r['fresh'] and r['model_p'] >= .85]
        possible = [r for r in rr if r['cost']-r['market_p'] <= .02+1e-12]
        edge = [r for r in rr if not r['control_rejections']]
        constraints[prefix or 'master'] = dict(p85_fresh_rows=len(rr),
            fee_spread_headroom_compatible_rows=len(possible), edge_pass_rows_before_fixture_cap=len(edge),
            min_cost_minus_fair_among_edge_pass=min((r['cost']-r['market_p'] for r in edge), default=None),
            max_cost_minus_fair_among_edge_pass=max((r['cost']-r['market_p'] for r in edge), default=None))
    e.save('constraint_diagnostics.json', constraints)
    print('Subgroup and quote-headroom tables reproduced.')


if __name__ == '__main__':
    run()
