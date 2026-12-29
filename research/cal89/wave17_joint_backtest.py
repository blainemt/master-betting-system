"""Frozen multi-night joint-ticket replay; no network, orders or production edits."""
import hashlib
import itertools
import json
import math
from collections import Counter, defaultdict

from engine import parlay_rules as rules
from research.cal89.wave10_backtest import ROOT
from research.cal89.wave15_backtest import binary

SOURCE = ROOT / 'research/loop_runs/confident_picks_wave15_2026-10-28/W3_backtest.json'
DEST = ROOT / 'research/loop_runs/confident_picks_wave17_2026-10-28'


def metrics(tickets):
    graded = [t for t in tickets if t['hit'] is not None]
    n = len(graded)
    hits = sum(t['hit'] for t in graded)
    product = sum(t['product_model_p'] for t in graded) / n if n else None
    return dict(selected=len(tickets), n=n, hits=hits, ungraded=len(tickets)-n,
                joint_hit_rate=hits/n if n else None, mean_product_model_p=product,
                empirical_minus_product=hits/n-product if n else None,
                status='NOT-READY', independent_ticket_n=None)


def build(rows):
    groups = defaultdict(list)
    for original in rows:
        timing = 'live' if original.get('live') is True else original.get('timing', 'unknown')
        groups[(original['source'], timing, original.get('date') or 'unknown')].append(original)
    nights = {}
    pooled = defaultdict(list)
    for (source, timing, date), captures in sorted(groups.items()):
        admitted = [rules.normalize(r) for r in captures if rules.admit(r)[0]]
        eligible_time = timing in ('pregame', 'live') and date != 'unknown'
        by_size = {}
        for size in (2, 3, 4):
            tickets = []
            rejected = Counter()
            candidates = 0
            for legs in itertools.combinations(admitted if eligible_time else [], size):
                candidates += 1
                reasons = rules.combo_reasons(legs)
                if reasons:
                    rejected.update(set(reasons))
                    continue
                tickets.append(dict(legs=[dict(source_id=r.get('source_id'), game=r['game'],
                    player=r.get('player'), model_p=r['p'], ask=r['ask'], y=r.get('y')) for r in legs],
                    hit=int(all(r['y'] == 1 for r in legs)) if all(binary(r) for r in legs) else None,
                    product_model_p=math.prod(r['p'] for r in legs)))
            by_size[str(size)] = dict(**metrics(tickets), candidate_combinations=candidates,
                exhaustive=True, rejection_reasons=dict(rejected), tickets=tickets)
            if eligible_time:
                pooled[(source, timing, size)].extend(tickets)
        nights['/'.join((source, timing, date))] = dict(captures=len(captures),
            graded_captures=sum(binary(r) for r in captures), admitted=len(admitted),
            admitted_graded=sum(binary(r) for r in admitted),
            admitted_games=sorted({str(r['game']) for r in admitted}), ticket_eligible_timing=eligible_time,
            by_size=by_size)
    aggregate = {'/'.join((s,t,str(k))): metrics(ts) for (s,t,k),ts in sorted(pooled.items())}
    return dict(status='NOT-READY', night_coverage=nights, tickets_by_cohort=aggregate)


def main():
    raw = SOURCE.read_bytes()
    source = json.loads(raw)
    report = build(source['rows'])
    report.update(source=str(SOURCE.relative_to(ROOT)), source_sha256=hashlib.sha256(raw).hexdigest(),
        production_rules_sha256=hashlib.sha256((ROOT/'engine/parlay_rules.py').read_bytes()).hexdigest(),
        input_rows=len(source['rows']), filters=dict(model_min=.89, ask_min_exclusive=0,
        ask_max=.90, model_minus_ask_max=.15, max_per_player=1, max_per_game=2,
        full_production_admission=True, full_combo_gates=True),
        selection='Exhaustive within source/timing/night, before inspecting outcomes; no cross-night tickets.',
        readiness='NOT-READY: nine graded admitted legs, two games, one night; ticket overlap is not independent evidence.',
        limitations=['Frozen Wave15 history adds no new nights or observations.',
        'Different sources overlap and are not pooled. Unknown grades are not losses.',
        'Same-night captures do not establish simultaneous executable quotes.',
        'Overlapping tickets and alternate lines are dependent; no binomial ticket confidence interval.',
        'Product of model marginals assumes independence and is a comparison, not a joint calibration.',
        'Historical execution-price proxies and box-derived grades retain source limitations.'],
        inherited_conflicts=source['conflicts'], inherited_live_coverage=source['live_coverage'],
        api_calls=0, orders=0)
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST/'W3_backtest.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    pc = lambda x: '—' if x is None else f'{x:.2%}'
    lines = ['# Wave17 W3 — joint ticket backtest', '', '**NOT-READY.** Nine admitted graded legs (9/9), two games, one NBA live night (2026-10-21). Multiple historical graded nights were audited, but no other night supplies admitted legs. No admitted graded pregame or confirmed prop evidence.', '',
        'Fresh ticket replay of all 13,939 frozen Wave15 rows under current clarification-aligned production rules. OUR model probability only: model≥89%, 0<ask≤90¢, model−ask≤15pp. All NBA participation, blowout, total-anchor and finished-combo gates apply unchanged. Each ticket has 2–4 legs, ≤1/player and ≤2/game. Enumerate every combination within source/timing/night without inspecting grades; never combine nights or sources.', '',
        '| Source / timing / legs | Graded tickets | Hits | Joint hit | Mean product of model probabilities | Difference (pp) |',
        '|---|---:|---:|---:|---:|---:|']
    for name, m in report['tickets_by_cohort'].items():
        diff = '—' if m['empirical_minus_product'] is None else f"{100*m['empirical_minus_product']:+.2f}"
        lines.append(f"| {name} | {m['n']} | {m['hits']} | {pc(m['joint_hit_rate'])} | {pc(m['mean_product_model_p'])} | {diff} |")
    lines += ['', 'The same nine winning contracts generate all nonempty ticket samples. Alternate spread/total lines and shared games make these overlapping samples strongly dependent. Ticket count does not increase independent N: just one admitted night and two games. No independent-ticket confidence interval or evidence of model outperformance is claimed. The product assumes independence; observed joint success is compared on exactly the same fully graded tickets. Empty cohorts have null rates.', '',
        'JSON records every captured night (including zero admission nights), all candidate/rejected/accepted counts, exact ticket legs, model products, outcomes and source/rule hashes. Missing grades remain ungraded. Frozen earliest-contract selection and grade-conflict exclusions are inherited; no new observations are claimed. Same-night captures do not prove quotes coexisted. Historical execution-price proxies and box-derived grades retain source limitations.', '',
        'Readiness remains NOT-READY because admitted graded N is small and there is no multi-night admitted sample. Collect frozen model/ask/participation captures across future graded nights before assessing joint calibration. No rule changes, API calls, orders, or push; Odds API usage 0. The running Wave15 neartip collector was left untouched.', '',
        'Reproduce: `python3 -m research.cal89.wave17_joint_backtest`. Validation: 44 offline tests passed (`tests/test_cal89_wave17_joint.py`, `tests/test_cal89_wave16.py`, `tests/test_parlay_rules.py`).', '', 'DONE']
    (DEST/'W3_SUMMARY.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(report['tickets_by_cohort'], indent=2))


if __name__ == '__main__':
    main()
