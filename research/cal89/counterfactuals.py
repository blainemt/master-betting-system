"""Exhaustive offline supply sensitivity over the retained W8 universe.

No database access, network, production constant assignments, or quote claims.
"""
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

from engine import parlay_rules, placeable

ROOT = Path(__file__).resolve().parents[2]
NUMERIC_REASONS = ('Model probability must be', 'Kalshi yes ask must be',
                   'Model % exceeds Kalshi ask by > ')
LINEUP_REASON = 'Prop requires a starter in the confirmed lineup'


def numeric(row, floor=.89, ask_cap=.90, gap=.15):
    r = placeable.fields(row)
    p, a = r['p_model'], r['ask']
    return (parlay_rules._number(p) and floor <= p <= 1
            and parlay_rules._number(a) and 0 < a <= ask_cap
            and p - a <= gap + 1e-12)


def residual_reasons(row, floor=.89, ask_cap=.90, gap=.15, nhl_lineup_waiver=False):
    r = placeable.fields(row)
    reasons = [s for s in parlay_rules.admit(r)[1]
               if not s.startswith(NUMERIC_REASONS)]
    # An explicit OUT must never be converted into hypothetical IN.
    if (nhl_lineup_waiver and r.get('league') == 'nhl'
            and r.get('player') and not r.get('live')
            and r.get('starter') is not False and r.get('in_lineup') is not False):
        reasons = [s for s in reasons if s != LINEUP_REASON]
    if not numeric(r, floor, ask_cap, gap):
        reasons.append('Counterfactual numeric filter failed')
    return reasons


def summary(rows, floor, ask_cap, gap):
    passing = [r for r in rows if numeric(r, floor, ask_cap, gap)]
    return dict(numeric=len(passing),
                full=sum(not residual_reasons(r, floor, ask_cap, gap) for r in passing),
                nhl_lineup_upper_bound=sum(not residual_reasons(r, floor, ask_cap, gap, True) for r in passing),
                players=len({(r.get('league'), r.get('player')) for r in passing if r.get('player')}),
                games=len({r.get('event_id') for r in passing}),
                calibration=dict(Counter(r.get('calibration') for r in passing)))


def build(rows):
    cohorts = dict(all=rows,
                   nba_props=[r for r in rows if r.get('league') == 'nba' and r.get('player')],
                   nba_yes=[r for r in rows if r.get('league') == 'nba' and r.get('player')
                            and r.get('contract_side', 'yes') == 'yes' and r.get('selection') == 'over'],
                   nhl_props=[r for r in rows if r.get('league') == 'nhl' and r.get('player')])
    return [dict(floor=f, ask_cap=a, gap=g,
                 cohorts={k: summary(v, f, a, g) for k, v in cohorts.items()})
            for f, a, g in itertools.product((.87, .89, .90), (.90, .93, 1.0), (.15, .20))]


def main():
    source = ROOT / 'research/cal89/w8_scarcity.json'
    content = source.read_bytes()
    data = json.loads(content)
    scenarios = build(data['rows'])
    baseline = next(s for s in scenarios if (s['floor'], s['ask_cap'], s['gap']) == (.89, .90, .15))
    lines = ['# Wave12 exhaustive scarcity counterfactuals', '',
             f"Source: `w8_scarcity.json`; as of {data['as_of']}; {len(data['rows'])} retained rows.",
             f"SHA256: `{hashlib.sha256(content).hexdigest()}`.", '',
             'Reproduce: `python3 -m research.cal89.counterfactuals`. No database or production writes.', '',
             'All 18 floor/ask/gap combinations are enumerated. Ask 100¢ and gap 20pp are stress tests, not recommendations. Counts are contracts, not independent players or tickets. Full = remaining current leg gates. NHL upper = remove only missing NHL lineup rejection, preserving explicit OUT and every other gate; it is an optimistic bound for both future confirmed lines and a projected-lines policy, not evidence that any named row is projected or confirmed. No ticket, joint probability, EV, quote freshness or execution gate is evaluated.', '',
             '| Floor | Ask cap | Gap pp | All numeric (Δ) | NBA props / YES | NHL props | Full | NHL lineup upper |',
             '|---:|---:|---:|---:|---:|---:|---:|---:|']
    for s in scenarios:
        c = s['cohorts']; n = c['all']['numeric']
        lines.append(f"| {s['floor']:.0%} | {s['ask_cap']:.0%} | {s['gap']*100:.0f} | {n} ({n-baseline['cohorts']['all']['numeric']:+}) | {c['nba_props']['numeric']} / {c['nba_yes']['numeric']} | {c['nhl_props']['numeric']} | {c['all']['full']} | {c['all']['nhl_lineup_upper_bound']} |")
    lines += ['', '## Composition audit', '',
              '| Floor / ask / gap | Cohort | Players | Games | Numeric calibration labels |',
              '|---|---|---:|---:|---|']
    for s in scenarios:
        for name in ('nba_props', 'nhl_props'):
            c = s['cohorts'][name]
            lines.append(f"| {s['floor']:.0%} / {s['ask_cap']:.0%} / {s['gap']:.0%} | {name} | {c['players']} | {c['games']} | {json.dumps(c['calibration'], sort_keys=True)} |")
    (ROOT / 'research/cal89/W12_COUNTERFACTUALS.md').write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    main()
