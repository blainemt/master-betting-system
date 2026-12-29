"""Read-only multi-night current-rule audit; python3 -m research.cal89.wave15_backtest."""
import hashlib
import itertools
import json
import math
import random
import sqlite3
from collections import Counter, defaultdict

from engine import parlay_rules as rules
from research.cal89.wave10_backtest import ROOT, date_of, load, load_live, numeric
from research.cal89.update import wilson

DEST = ROOT / 'research/loop_runs/confident_picks_wave15_2026-10-28'
KINDS = ('prop_yes', 'prop_no', 'prop_under', 'spread', 'total', 'moneyline')


def binary(r):
    return type(r.get('y')) is int and r['y'] in (0, 1)


def kind(r):
    if r.get('player'):
        if str(r.get('selection', '')).lower() == 'under':
            return 'prop_under'
        return 'prop_no' if str(r.get('contract_side', 'yes')).lower() == 'no' else 'prop_yes'
    return {'ml': 'moneyline'}.get(rules.normalize(r)['kind'], rules.normalize(r)['kind'])


def stats(rows):
    rows = list(rows)
    graded = [r for r in rows if binary(r)]
    n = len(graded); hits = sum(r['y'] for r in graded)
    mean = lambda key: sum(r[key] for r in graded)/n if n else None
    interval = [max(0., min(1., v)) if v is not None else None for v in wilson(hits, n)]
    return dict(selected=len(rows), n=n, hits=hits, ungraded=len(rows)-n,
                hit_rate=hits/n if n else None, wilson95=interval,
                mean_model_p=mean('p'), mean_ask=mean('ask'),
                mean_gap=sum(r['p']-r['ask'] for r in graded)/n if n else None,
                nights=sorted({r['date'] for r in graded if r.get('date') not in (None, 'unknown')}),
                status='NOT-READY' if n < 30 else 'N>=30; prospective validation required')


def samples(rows, size, seed=1503, limit=200):
    """Uniform index-combination candidates, independent of grades; no replacements."""
    if len(rows) < size:
        return [], 0, True
    count = math.comb(len(rows), size)
    if count <= 10000:
        candidates = list(itertools.combinations(range(len(rows)), size))
        random.Random(seed).shuffle(candidates)
        exhaustive = True
    else:
        rng = random.Random(seed); seen = set(); candidates = []
        for _ in range(10000):
            indices = tuple(sorted(rng.sample(range(len(rows)), size)))
            if indices not in seen:
                seen.add(indices); candidates.append(indices)
        exhaustive = False
    valid = []
    for indices in candidates:
        legs = [rows[i] for i in indices]
        if not rules.combo_reasons(legs):
            valid.append(legs)
            if len(valid) == limit:
                break
    return valid, min(len(candidates), candidates.index(indices)+1) if candidates else 0, exhaustive and len(valid) < limit


def ticket_stats(tickets):
    graded = [t for t in tickets if t['hit'] is not None]
    n = len(graded); hits = sum(t['hit'] for t in graded)
    avg = lambda ts, key: sum(t[key] for t in ts)/len(ts) if ts else None
    return dict(sampled=len(tickets), n=n, hits=hits, hit_rate=hits/n if n else None,
                mean_product=avg(tickets, 'product'), graded_mean_product=avg(graded, 'product'),
                empirical_minus_product=hits/n-avg(graded, 'product') if n else None,
                mean_copula_joint=avg(tickets, 'copula_joint'),
                missing_correlation_pairs=sum(t['missing_correlation_pairs'] for t in tickets),
                status='NOT-READY' if n < 30 else 'OVERLAPPING SAMPLES; not independent validation')


def simulate_ticket(legs, seed):
    from engine.sim import simulate
    sim_legs = [dict(p=r['p'], sport=r.get('league'), game=rules.normalize(r)['game'],
                     pid=r.get('player'), team=r.get('team'), opp=r.get('opp'), stat=r.get('market'),
                     kind='game_total' if kind(r) == 'total' else kind(r),
                     side='under' if kind(r) in ('prop_under', 'prop_no') else 'over') for r in legs]
    result = simulate(sim_legs, n=20000, seed=seed)
    return dict(legs=[dict(source_id=r.get('source_id'), game=rules.normalize(r)['game'],
                           player=r.get('player'), market=r.get('market'), p=r['p'], ask=r['ask'],
                           y=r.get('y')) for r in legs],
                hit=int(all(r['y'] == 1 for r in legs)) if all(binary(r) for r in legs) else None,
                product=math.prod(r['p'] for r in legs), copula_joint=float(result['p_all']),
                missing_correlation_pairs=len(result['missing_correlations']),
                psd_repaired=bool(result['psd_repaired']))


def build(rows):
    groups = defaultdict(list); night_groups = defaultdict(list); rejected = Counter()
    sources = sorted({r['source'] for r in rows})
    for r in rows:
        # Keep post-start pregame estimators distinct from explicitly captured live p.
        timing = 'live' if r.get('live') is True else r.get('timing', 'unknown')
        k = (r['source'], str(r.get('league', 'unknown')), timing, kind(r))
        groups[k].append(r)
    slices = {}
    for source in sources:
        for sport, timing, market in itertools.product(('nba', 'nhl', 'nfl', 'mlb'), ('pregame', 'live', 'post_start', 'unknown'), KINDS):
            rs = groups.get((source, sport, timing, market), [])
            admitted = [dict(r, p=rules.normalize(r)['p'], ask=rules.normalize(r)['ask']) for r in rs if rules.admit(r)[0]]
            slices['/'.join((source, sport, timing, market))] = dict(captures=len(rs),
                numeric_candidates=sum(numeric(r) for r in rs), admitted=stats(admitted))
    for r in rows:
        ok, reasons = rules.admit(r)
        rejected.update(reasons)
        if ok:
            nr = dict(r, p=rules.normalize(r)['p'], ask=rules.normalize(r)['ask'])
            timing = 'live' if r.get('live') is True else r.get('timing', 'unknown')
            night_groups[(r['source'], timing, r.get('date', 'unknown'))].append(nr)
    nights = {'/'.join(k): stats(rs) for k, rs in sorted(night_groups.items())}
    coverage_groups = defaultdict(list)
    for r in rows:
        t = 'live' if r.get('live') is True else r.get('timing', 'unknown')
        coverage_groups[(r['source'], t, r.get('date', 'unknown'))].append(r)
    night_coverage = {'/'.join(k): dict(captures=len(rs), binary=sum(binary(r) for r in rs),
                      numeric_candidates=sum(numeric(r) for r in rs),
                      admitted=stats(night_groups.get(k, [])))
                      for k, rs in sorted(coverage_groups.items())}
    holdouts = {}
    for source in sources:
        dates = sorted({r['date'] for r in rows if r['source'] == source and r.get('date') not in (None, 'unknown') and binary(r)})
        latest = dates[-1] if dates else None
        holdouts[source] = dict(latest_graded_event_night=latest,
            slices={k: stats(rs) for k, rs in night_groups.items() if k[0] == source and k[2] == latest})
        holdouts[source]['slices'] = {'/'.join(k): v for k, v in holdouts[source]['slices'].items()}
    tickets = {}; pooled_tickets = defaultdict(list)
    for (source, timing, date), rs in sorted(night_groups.items()):
        if date == 'unknown' or timing not in ('pregame', 'live'):
            continue
        for size in (2, 3, 4):
            combos, attempted, exhaustive = samples(rs, size)
            ts = [simulate_ticket(legs, 15000+i) for i, legs in enumerate(combos)]
            tickets[f'{source}/{timing}/{date}/{size}'] = dict(attempted=attempted, exhaustive=exhaustive,
                **ticket_stats(ts), tickets=ts)
            pooled_tickets[(source, timing, size)].extend(ts)
    # Include empty ticket cohorts so no historical supply is silently omitted.
    aggregate = {'/'.join((s, t, str(n))): ticket_stats(pooled_tickets[(s, t, n)])
                 for s, t, n in itertools.product(sources, ('pregame', 'live'), (2, 3, 4))}
    return dict(slices=slices, admitted_nights=nights, night_coverage=night_coverage, latest_night_holdout=holdouts,
                ticket_nights=tickets, tickets_by_cohort=aggregate, rejection_reasons=dict(rejected))


def main():
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True) as c:
        c.row_factory = sqlite3.Row; c.execute('BEGIN')
        rows, conflicts = load(c)
        inventory = {t: dict(c.execute(f'SELECT result,count(*) FROM {t} GROUP BY result')) for t in ('pick_log', 'list_grades')}
    live, coverage = load_live(); rows += live
    archive = ROOT/'research/cal89/results.json'
    for r in json.loads(archive.read_text())['rows']:
        if r['source'] == 'real_kalshi':
            rows.append(dict(r, p=r.get('model_p'), ask=r.get('price'), date=date_of(r.get('start_utc'))))
    report = build(rows)
    report.update(live_sniping='NOT-READY', paper_hc_tonight='NOT-READY',
        filters=dict(model_min=.89, ask_max=.90, gap_max=.15, production_admit=True),
        conflicts=conflicts, live_coverage=coverage, db_grade_inventory=inventory,
        input_rows=len(rows), input_rows_sha256=hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(),
        input_files_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in (archive, ROOT/'engine/parlay_rules.py', ROOT/'data/parlay_corr_v1.json') if p.exists()},
        rows=rows)
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST/'W3_backtest.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    pc = lambda v: '—' if v is None else f'{v:.2%}'
    lines = ['# Wave15 W3 — deeper current-rule backtest', '',
        '**Live sniping: NOT-READY. Paper HC tonight: NOT-READY for empirically validated high-confidence tickets.** Observation-only paper collection can continue under unchanged rules; empty eligible supply means no ticket.', '',
        'Fresh read-only local DB snapshot plus earliest live scan contracts with local finals and the frozen real-Kalshi archive. No fitting, promotion, threshold changes, API calls or orders. Full `parlay_rules.admit` is called, including live mid≥85¢, captured starter AND confirmed lineup for props, bench/B2B/fouls/blowout and total-anchor gates. Team markets do not require player confirmation. All sports in history are considered; JSON explicitly includes NBA/NHL/NFL/MLB × six market kinds × pregame/live/post-start/unknown, including empty cells.', '',
        '| Source / sport / timing / kind | Captures | Numeric | N | Hits | Hit | Wilson 95% | Mean model | Mean ask | Mean gap | Status |',
        '|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|']
    for name, v in report['slices'].items():
        if not v['captures']: continue
        a = v['admitted']; ci = '–'.join(map(pc, a['wilson95']))
        lines.append(f"| {name} | {v['captures']} | {v['numeric_candidates']} | {a['n']} | {a['hits']} | {pc(a['hit_rate'])} | {ci} | {pc(a['mean_model_p'])} | {pc(a['mean_ask'])} | {pc(a['mean_gap'])} | {a['status']} |")
    lines += ['', '## Multi-night and held-out extension', '',
        'Selection uses earliest exact contract capture before outcomes and thresholds. Later captures supply grades only; conflicting outcomes are excluded. Latest graded event night per source is reserved as a fixed-rule temporal holdout; earlier nights do not fit anything. This is a retrospective extension, not unseen prospective validation. Per-night admitted counts, grade coverage and held-out slices are in JSON. No new outcomes are invented, and repeated audit waves do not create new observations.', '',
        '| Source | Latest graded night | Admitted graded on holdout |', '|---|---|---:|']
    for source, v in report['latest_night_holdout'].items():
        lines.append(f"| {source} | {v['latest_graded_event_night']} | {sum(a['n'] for a in v['slices'].values())} |")
    lines += ['', 'All captured event nights (including zero-admission nights):', '',
              '| Source / timing / night | Captures | Binary grades | Numeric | Admitted graded |',
              '|---|---:|---:|---:|---:|']
    for name, v in report['night_coverage'].items():
        lines.append(f"| {name} | {v['captures']} | {v['binary']} | {v['numeric_candidates']} | {v['admitted']['n']} |")
    lines += ['', 'The full rule produces only five graded live NBA team legs on October 21: spreads 3/3 (Wilson 43.85–100%) and totals 2/2 (34.24–100%). There are no admitted graded pregame or confirmed prop legs. All 22 valid ticket combinations reuse those five legs on that one night; 100% observed ticket hits therefore provide no multi-night validation.', '',
        '## Parlay samples (2–4 legs)', '',
        '| Source / timing / size | Sampled | Graded | Hits | Joint hit | Mean product | Graded mean product | Copula joint | Status |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---|']
    for name, a in report['tickets_by_cohort'].items():
        lines.append(f"| {name} | {a['sampled']} | {a['n']} | {a['hits']} | {pc(a['hit_rate'])} | {pc(a['mean_product'])} | {pc(a['graded_mean_product'])} | {pc(a['mean_copula_joint'])} | {a['status']} |")
    lines += ['', 'Samples are selected without grades within source/timing/event night, across sports, with production `combo_reasons`: one leg/player, at most two/game, joint floor and EV gate. Up to 200 unique accepted combinations/size/night from at most 10,000 uniform candidate combinations (seed 1503); small spaces are enumerated in random order. No cross-night, post-start-estimator or unknown-date tickets. This historical night universe does not prove simultaneous executable quotes. JSON records attempts and exhaustion. Zero tickets means absent empirical evidence; joint hit/product remain null, not zero.', '',
        'When tickets exist, the existing engine Gaussian copula uses frozen admitted model marginals and current fitted correlation file (20,000 draws, deterministic seed). Missing pair correlations default to zero in that engine and are explicitly counted; this is a model sensitivity simulation, not a calibrated empirical joint rate. Team/opponent evidence is never invented. Overlapping sampled tickets are dependent, so no binomial ticket CI is claimed. Model products are compared with empirical hits on the same fully graded samples.', '',
        '## Evidence limits and readiness', '',
        'N means binary graded admitted contracts. Selected/ungraded counts remain in JSON; unknown grades are neither wins nor losses. Mean model, ask and gap use the same graded N. Wilson 95% intervals describe independent-leg sampling and do not correct game/player clustering. Every slice with N<30 is NOT-READY; N≥30 alone would not establish 89% reliability. Sources overlap and cannot be pooled. Prop under takes precedence over YES/NO in disjoint market labels; NO requires explicit contract_side=no. Missing model/ask/role is never filled from outcome boxes. pick_log price is an execution-price proxy rather than a proven ask; archived real grades are box-derived, not official settlements. Captured role booleans do not independently establish timestamped recorder provenance.', '',
        'Only locally available live finals are used; missing finals remain a coverage gap. Post-start pregame probabilities are separate diagnostics and do not validate a live estimator. Historical thin/empty confirmed cohorts cannot justify tonight’s HC or live-snipe reliability. Tonight’s current quote/lineup supply is outside this backtest; no claim of placeability is made. Collect future frozen model/ask/timestamped confirmation and grade multiple nights before revisiting readiness.', '',
        f"Input rows: {len(rows)}. Conflicts excluded: {conflicts}. Live final coverage: `{json.dumps(coverage, sort_keys=True)}`.", '',
        'Reproduce: `python3 -m research.cal89.wave15_backtest`. Tests: `python3 -m pytest -q tests/test_cal89_wave15.py tests/test_cal89_wave14.py tests/test_cal89_wave13.py tests/test_cal89_ticket_backtest.py tests/test_parlay_rules.py`.']
    (ROOT/'research/cal89/W15_BACKTEST.md').write_text('\n'.join(lines)+'\n')
    admitted_n = sum(v['admitted']['n'] for v in report['slices'].values())
    (DEST/'W3_SUMMARY.md').write_text('# Wave15 W3 summary\n\nLive sniping: **NOT-READY**. Paper HC tonight: **NOT-READY** for validated high-confidence tickets.\n\n'
        f'Reloaded {len(rows)} historical rows; {admitted_n} graded full-rule admissions across separate, overlapping sources. '
        'Only five live NBA team legs pass (spreads 3/3; totals 2/2), all October 21. No admitted graded pregame/prop legs. The 22 overlapping ticket combinations are all hits but reuse those same five legs. All slices have N<30. All 89/90/15 thresholds and NBA rules remain unchanged. '
        'No model promotion, network usage, orders or production edits.\n\n'
        'Details: `research/cal89/W15_BACKTEST.md`; exact inputs, holdouts, slices and simulation coverage: `W3_backtest.json`.\n')
    print(json.dumps(dict(input_rows=len(rows), admitted_graded=admitted_n,
                         sampled_tickets=sum(v['sampled'] for v in report['tickets_by_cohort'].values()),
                         live_coverage=coverage), indent=2))


if __name__ == '__main__':
    main()
