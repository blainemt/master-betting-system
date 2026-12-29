"""Offline frozen-history ticket audit. No DB, network, orders, or policy writes."""
import ast
import hashlib
import itertools
import json
import math
from collections import defaultdict

import hc_scanner
from engine import parlay_rules as rules
from research.cal89.wave10_backtest import ROOT, numeric

OUT = ROOT / 'research/loop_runs/confident_picks_wave12_2026-10-28'


def estimates(legs):
    ps = [rules.normalize(r)['p'] for r in legs]
    groups = defaultdict(list)
    for r, p in zip(legs, ps):
        groups[rules.normalize(r)['game']].append(p)
    probabilities = dict(independent=math.prod(ps),
        same_game_common_uniform=math.prod(min(v) for v in groups.values()),
        frechet_lower=max(0., sum(ps) - len(ps) + 1), frechet_upper=min(ps))
    multiple = rules.quote_estimate([r['ask'] for r in legs])['est_payout_multiple']
    return dict(payout_multiple=multiple, joint_p=probabilities,
                ev_per_dollar={k: p * multiple - 1 for k, p in probabilities.items()})


def analyze(rows):
    """Choose by model/price only; grades enter exclusively after selection."""
    # Enforce captured flags before the scanner's display-row adaptation.
    result = hc_scanner.scan([r for r in rows if rules.admit(r)[0]], pool_limit=30)
    tickets = []
    for ticket in result['combos']:
        legs = ticket['legs']
        graded = all(r.get('y') in (0, 1) for r in legs)
        hit = int(all(r['y'] == 1 for r in legs)) if graded else None
        estimate = estimates(legs)
        tickets.append(dict(size=len(legs), legs=[{k: r.get(k) for k in
            ('source_id', 'game', 'player', 'market', 'selection', 'line', 'p', 'ask', 'y')} for r in legs],
            **estimate, observed_hit=hit,
            realized_return_per_dollar=hit * estimate['payout_multiple'] - 1 if graded else None))
    return dict(admitted=result['admitted'], searched=result['searched'], truncated=result['truncated'],
                failures=result['failures'], tickets=tickets)


def build(rows, fixture):
    groups = defaultdict(list)
    for r in rows:
        groups['/'.join((r['source'], r['timing'], r['date']))].append(r)
    nights = {}
    for name, rs in sorted(groups.items()):
        joint = [r for r in rs if numeric(r)]
        role = [r for r in joint if not r.get('player') or
                (r.get('starter') is True and r.get('in_lineup') is True)]
        # Full-rule structural counts exclude the combo joint/EV gates.
        structural = {str(n): sum(not rules.ticket_reasons(c) for c in itertools.combinations(role, n))
                      for n in (2, 3, 4)}
        nights[name] = dict(captures=len(rs), binary=sum(r.get('y') in (0, 1) for r in rs),
            numeric=len(joint), numeric_role=len(role), numeric_role_size_possible={str(n): len(role) >= n for n in (2, 3, 4)},
            full_rule_structural_counts=structural,
            **analyze(rs))
    cohorts = {}
    for name in sorted({k.rsplit('/', 1)[0] for k in nights}):
        ns = [v for k, v in nights.items() if k.rsplit('/', 1)[0] == name]
        sizes = {}
        for n in (2, 3, 4):
            ts = [t for v in ns for t in v['tickets'] if t['size'] == n]
            graded = [t for t in ts if t['observed_hit'] is not None]
            sizes[str(n)] = dict(nights_with_ticket=len(ts), nights=len(ns), graded_tickets=len(graded),
                wins=sum(t['observed_hit'] for t in graded),
                observed_hit_rate=sum(t['observed_hit'] for t in graded)/len(graded) if graded else None,
                mean_realized_return=sum(t['realized_return_per_dollar'] for t in graded)/len(graded) if graded else None)
        cohorts[name] = sizes
    base = analyze(fixture)
    confirmed = [dict(r, starter=True, in_lineup=True) for r in fixture]
    synthetic = analyze(confirmed)
    synthetic['valid_combinations'] = {str(n): sum(not rules.combo_reasons(c)
        for c in itertools.combinations(confirmed, n)) for n in (2, 3, 4)}
    return dict(nights=nights, cohorts=cohorts, synthetic_baseline=base, synthetic_confirmed=synthetic)


def main():
    history = ROOT/'research/cal89/w11_backtest.json'
    fixture_path = ROOT/'tests/test_nhl_confirm_to_tickets.py'
    # Read the literal fixture without executing test setup or opening databases.
    tree = ast.parse(fixture_path.read_text())
    candidates = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == 'CANDIDATES' for t in node.targets))
    fixture = [dict(r, p=r['p_model'], game=r['event_id']) for r in candidates]
    report = build(json.loads(history.read_text())['rows'], fixture)
    report['inputs_sha256'] = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in (history, fixture_path)}
    (ROOT/'research/cal89/w12_ticket_backtest.json').write_text(json.dumps(report, indent=2)+'\n')
    lines = ['# Wave12 ticket backtest — paper only; NOT-READY', '',
        'Frozen Wave11 earliest-contract history; source/timing cohorts overlap and are never pooled. PT event nights include only captured nights, not an all-calendar opportunity denominator. All captures enter selection; missing grades stay missing. Best independent-model ticket per size is selected before inspecting outcomes using the unchanged scanner (pool limit 30). Numeric gate is p≥.89, ask≤.90, p−ask≤.15; props additionally require captured starter and confirmed-lineup flags. Full eligibility also retains all risk, identity, uniqueness, game-cap, joint-floor and EV gates. Archived flags do not independently prove timely recorder evidence or simultaneous executable quotes.', '',
        '| Source/timing | Size | Nights with full ticket / captured nights | Graded | Wins | Hit rate | Realized net / $1 |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for cohort, sizes in report['cohorts'].items():
        for size, v in sizes.items():
            lines.append(f"| {cohort} | {size} | {v['nights_with_ticket']}/{v['nights']} | {v['graded_tickets']} | {v['wins']} | {v['observed_hit_rate']} | {v['mean_realized_return']} |")
    lines += ['', '| Source/timing/night | Captures | Binary | Numeric | Numeric + role | Full admitted |', '|---|---:|---:|---:|---:|---:|']
    for name, v in report['nights'].items():
        lines.append(f"| {name} | {v['captures']} | {v['binary']} | {v['numeric']} | {v['numeric_role']} | {v['admitted']} |")
    lines += ['', '## W6 counterfactual confirmation', '',
        f"Frozen 28-leg fixture: baseline admits {report['synthetic_baseline']['admitted']}; synthetic starter/in_lineup flags admit {report['synthetic_confirmed']['admitted']}. No outcomes or confirmation records are invented. This reproduces the scanner-stage W6 pool, not its recorder integration proof.", '',
        '| Size | Valid combinations | Independent hit | Same-game dependence hit | All-dependence hit bounds | EV independent | EV same-game | EV bounds |', '|---|---:|---:|---:|---|---:|---:|---|']
    for t in synthetic_tickets(report):
        p, e = t['joint_p'], t['ev_per_dollar']
        lines.append(f"| {t['size']} | {report['synthetic_confirmed']['valid_combinations'][str(t['size'])]} | {p['independent']:.4%} | {p['same_game_common_uniform']:.4%} | {p['frechet_lower']:.4%}–{p['frechet_upper']:.4%} | {e['independent']:.4%} | {e['same_game_common_uniform']:.4%} | {e['frechet_lower']:.4%}–{e['frechet_upper']:.4%} |")
    lines += ['', 'Independent joint p is the product of model marginals. Same-game common-uniform assumes perfectly positively dependent successes inside each game (joint=min p), with independent games. Fréchet bounds allow arbitrary dependence across all legs and preserve the same marginals; neither scenario is a fitted correlation estimate. Bounds reflect dependence only, not model calibration error. Positive association can raise all-hit probability; this does not validate the model.', '',
        'EV = joint p × estimated payout multiple − 1, net per $1, using production fitted markup and displayed fee. The production EV gate excludes the displayed fee; a passing ticket can have negative fee-inclusive EV. Quotes are estimates, not historical RFQs. Synthetic tickets have no empirical hit rate. Overlapping tickets/nights are not independent trials; no significance claims or annualized returns are justified. Zero eligible tickets means no ticket-level validation, not a measured zero hit rate.', '',
        'Numeric + role counts describe leg availability only; size_possible in JSON is a count-only upper bound, before duplicate-player, game-cap, risk and EV exclusions. Full-rule structural counts and actual selected tickets are separate. Unknown dates, if present, are not inferred.\n\nFull ticket identities, probability scenarios, per-night counts and input SHA256s: `research/cal89/w12_ticket_backtest.json`.', '',
        'Reproduce: `python3 -m research.cal89.ticket_backtest`']
    (OUT/'TICKET_BACKTEST.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(report['cohorts'], indent=2))


def synthetic_tickets(report):
    return sorted(report['synthetic_confirmed']['tickets'], key=lambda t: t['size'])


if __name__ == '__main__':
    main()
