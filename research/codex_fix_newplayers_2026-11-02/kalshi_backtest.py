#!/usr/bin/env python3
"""Read-only coherent-slate Kalshi quote replay; no bet placement.

Normal lines use the nearest Kalshi rung to an earlier captured balanced Dabble
main line. A separate market-centered proxy is labelled for dates without that
reference. Product-of-ask ROI is hypothetical: no combination RFQ is fabricated.
"""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import gzip
import json
import math
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from backtest import ROOT, connect, instant, save, metrics, calibration_csv
from build_normal_combo import build, search
from models.nba_hierarchical import load_games, State, probability, MARKETS, VERSION
from models.harness import norm_name

PT = ZoneInfo('America/Los_Angeles')


def candidates(quote_rows, projections, references, artifact):
    """All candidates including DNPs: outcomes are not inputs to selection."""
    by = defaultdict(list)
    for r in quote_rows:
        by[(r['event_id'], norm_name(r['player']), r['market'].removeprefix('PROP:'))].append(r)
    normal, proxy, alts, all_rows = [], [], [], []
    for key, quotes in by.items():
        proj = projections.get((key[0], key[1]))
        if not proj or key[2] not in MARKETS:
            continue
        ref = references.get(key)
        valid = [q for q in quotes if q['yes_ask'] and q['no_ask'] and 0 < q['yes_ask'] < 1 and 0 < q['no_ask'] < 1]
        if not valid:
            continue
        centered = min(valid, key=lambda q: (abs(q['yes_ask']/(q['yes_ask']+q['no_ask'])-.5), q['ticker']))
        main = min(valid, key=lambda q: (abs(q['line']-ref['line']), abs(q['yes_ask']/(q['yes_ask']+q['no_ask'])-.5), q['ticker'])) if ref else None
        # Nearest available normal rung; price guard prevents a distant tiny alt
        # from being relabelled main when Kalshi doesn't list the sportsbook line.
        max_distance = 2.5 if key[2] == 'player_points' else 1.
        if main and abs(main['line']-ref['line']) > max_distance:
            main = None
        for q in valid:
            for side, ask in [('over', q['yes_ask']), ('under', q['no_ask'])]:
                p = probability(proj, key[2], q['line'], side, artifact)
                r = dict(player=q['player'], player_key=key[1], event_id=q['event_id'], market=key[2], line=q['line'],
                         selection=side, ticker=q['ticker'], ask=ask, model_p=p, model_policy=VERSION,
                         calibration_status='research_only', captured_at=q['fetched_at'], start_utc=q['start_utc'],
                         state='pre', board_verified=True, group=proj['group'],
                         is_main=bool(main and q['ticker'] == main['ticker']),
                         main_line_source='Dabble_prior_balanced_main_nearest_Kalshi_rung' if main and q['ticker'] == main['ticker'] else None,
                         reference_line=ref['line'] if ref else None, reference_captured_at=ref['fetched_at'] if ref else None,
                         market_no_vig=(q['yes_ask'] if side == 'over' else q['no_ask'])/(q['yes_ask']+q['no_ask']),
                         log_cost=-math.log(ask), log_p=math.log(p), edge=p-ask)
                all_rows.append(r)
                if r['is_main']:
                    normal.append(r)
                if q['ticker'] == centered['ticker']:
                    proxy.append(dict(r, is_main=True, main_line_source='market_center_proxy_not_verified_sportsbook_main'))
                # Easier yes alts, no repeated player allowed in the selector.
                if side == 'over' and ask >= .75 and (main is None or q['line'] < main['line']):
                    alts.append(r)
    return normal, proxy, alts, all_rows


def outcome(combo, actuals):
    if not combo:
        return None
    results = []; unknown = []
    for r in combo['legs']:
        actual = actuals.get((r['event_id'], r['player_key']))
        if actual is None:
            results.append(None); unknown.append(r['ticker']); continue
        v = actual[MARKETS[r['market']]]
        # Kalshi supplied half-point lines represent integer >= thresholds.
        win = v > r['line'] if r['selection'] == 'over' else v < r['line']
        results.append(bool(win))
        r.update(actual=v, result='win' if win else 'loss')
    # A known loser resolves the conjunction, even if another leg is scalar/DNP.
    won = False if False in results else None if None in results else True
    return dict(won=won, unresolved=unknown, n_legs=combo['n_legs'],
                multiplier=combo['indicative_gross_multiplier'],
                gross_roi=None if won is None else (combo['indicative_gross_multiplier'] if won else 0)-1,
                roi_5pct_surcharge=None if won is None else (combo['indicative_gross_multiplier']/1.05 if won else 0)-1)


def summary(replays, strategy):
    selected = [r[strategy] for r in replays if r.get(strategy)]
    resolved = [r for r in selected if r['outcome']['won'] is not None]
    n = len(resolved); wins = sum(r['outcome']['won'] for r in resolved)
    return dict(slates=len(replays), combos=len(selected), resolved=n, wins=wins,
                hit_rate=wins/n if n else None,
                roi=sum(r['outcome']['gross_roi'] for r in resolved)/n if n else None,
                roi_5pct_surcharge=sum(r['outcome']['roi_5pct_surcharge'] for r in resolved)/n if n else None,
                stake_assumption='one equal unit per feasible slate, refunds/scalars unresolved unless another leg loses',
                pricing='hypothetical product of single-leg asks; no matching historical combo RFQ')


def run():
    artifact = json.loads((HERE/'model_artifact.json').read_text())
    games = load_games(ROOT); event_games = {g['gid']: g for g in games}
    c = connect('snapshots')
    snapshots = [dict(r) for r in c.execute("""SELECT event_id,start_utc,ticker,market,player,line,yes_ask,no_ask,fetched_at
        FROM kalshi_ladder_snapshot WHERE league='nba' ORDER BY fetched_at,id""")]
    c.close()
    audit = Counter(snapshot_rows=len(snapshots))
    # Persist the exact read-only extract for reproducibility if recorder advances.
    with gzip.open(HERE/'kalshi_quote_extract.jsonl.gz', 'wt') as f:
        for r in snapshots:
            f.write(json.dumps(r)+'\n')
    by_day = defaultdict(list)
    for g in games:
        day = instant(g['start']).astimezone(PT).date().isoformat()
        if '2026-10-20' <= day < '2026-11-02':
            by_day[day].append(g)
    # Prepare strict prior-only projections for ALL quoted players, including DNPs.
    queries = defaultdict(set)
    for r in snapshots:
        if str(r['event_id']) in event_games:
            queries[event_games[r['event_id']]['date']].add((str(r['event_id']), norm_name(r['player'])))
    state = State(); names = {}; projections = {}; dates = defaultdict(list)
    for g in games:
        dates[g['date']].append(g)
    for day, gs in sorted(dates.items()):
        for gid, name in queries.get(day, []):
            if name in names:
                projections[(gid, name)] = state.project(names[name], day)
        for g in gs:
            state.update(g['rows'])
            for r in g['rows']:
                names[norm_name(r['name'])] = r['pid']
    actuals = {(r['gid'], norm_name(r['name'])): r for g in games for r in g['rows']}
    b = connect('dabble_board')
    boards = [dict(r) for r in b.execute("SELECT * FROM board WHERE league='nba' ORDER BY fetched_at")]
    b.close()
    replays = []; calibration = []; selected_calibration = []; all_candidates = []
    for day, gs in sorted(by_day.items()):
        ids = {g['gid'] for g in gs}; first_start = min(instant(g['start']) for g in gs)
        decision = first_start-timedelta(minutes=30)
        latest = {}
        for r in snapshots:
            fetched = instant(r['fetched_at']); start = instant(r['start_utc'])
            if (str(r['event_id']) in ids and fetched and start and fetched <= decision < start
                and 0 <= (decision-fetched).total_seconds() <= 24*3600):
                latest[r['ticker']] = r
        refs = {}
        for r in boards:
            captured, start = instant(r['fetched_at']), instant(r['start_utc'])
            if not captured or not start or not captured <= decision < start or (decision-captured).total_seconds() > 24*3600:
                continue
            # Balanced prices establish a main-line reference without using outcomes.
            if not r['over_price'] or not r['under_price'] or not 1.7 <= r['over_price'] <= 2.4 or not 1.7 <= r['under_price'] <= 2.4:
                continue
            matching = [g for g in gs if abs((instant(g['start'])-start).total_seconds()) < 60
                        and norm_name(r['game'].replace(' @ ', ' at ')) == norm_name(g['game'])]
            for g in matching:
                key = (g['gid'], norm_name(r['player']), 'player_'+r['stat'])
                # Reject simultaneous start collisions by verifying player prior team.
                if key[:2] in projections and projections[key[:2]]:
                    refs[key] = r
        normal, proxy, alts, pool = candidates(list(latest.values()), projections, refs, artifact)
        all_candidates.extend(dict(r, decision_at=decision.isoformat(), slate=day) for r in pool)
        result = dict(date=day, asof=decision.isoformat(), snapshot_rungs=len(latest),
                      normal_candidate_sides=len(normal), proxy_candidate_sides=len(proxy), alt_yes_candidates=len(alts))
        for label, rows in [('normal', normal), ('center_proxy', proxy)]:
            built = build(rows, decision, research_only=True, max_age_minutes=24*60)
            combo = built['combo']
            result[label] = dict(combo=combo, outcome=outcome(combo, actuals)) if combo else None
            result[label+'_rejections'] = built['rejections']
        # Same edge rule as normal selector; exactly 40 easy yes legs and same payout
        # target. No arbitrary padding if the slate cannot satisfy constraints.
        alt_pool = [r for r in alts if r['edge'] >= .03]
        combo = search(alt_pool, min_legs=40, max_legs=40, max_per_event=8, beam=3000)
        result['alt40_edge'] = dict(combo=combo, outcome=outcome(combo, actuals)) if combo else None
        # Also replay the high-probability padding recipe irrespective of edge.
        combo = search(alts, min_legs=40, max_legs=40, max_per_event=8, beam=3000)
        result['alt40_padding'] = dict(combo=combo, outcome=outcome(combo, actuals)) if combo else None
        for label in ('normal', 'center_proxy', 'alt40_edge', 'alt40_padding'):
            if not result[label]:
                continue
            for r in result[label]['combo']['legs']:
                if r.get('result') in ('win', 'loss'):
                    selected_calibration.append(dict(cohort=label, date=day, market=r['market'], side=r['selection'],
                        group=r['group'], venue='Kalshi', y=int(r['result'] == 'win'),
                        before=r['market_no_vig'], after=r['model_p'], after_raw=r['model_p'], ask=r['ask']))
        for label, rs in [('normal', normal), ('center_proxy', proxy)]:
            for r in rs:
                # Calibration conditional on played, with scalar/DNP exclusions counted.
                a = actuals.get((r['event_id'], r['player_key']))
                if a is None:
                    audit['main_calibration_DNP_or_missing'] += 1; continue
                value = a[MARKETS[r['market']]]
                y = int(value > r['line'] if r['selection'] == 'over' else value < r['line'])
                calibration.append(dict(cohort=label, date=day, venue='Kalshi', market=r['market'],
                    side=r['selection'], group=r['group'], y=y, before=r['market_no_vig'], after=r['model_p'], after_raw=r['model_p'], ask=r['ask'],
                    ticker=r['ticker'], actual=value))
        replays.append(result)
        print(day, 'rungs', len(latest), 'main',len(normal),
              'combos', {k: result[k]['combo']['n_legs'] if result.get(k) else 0 for k in ['normal','center_proxy','alt40_edge','alt40_padding']}, flush=True)
    save('kalshi_replays.json', replays)
    sums = {k: summary(replays, k) for k in ('normal', 'center_proxy', 'alt40_edge', 'alt40_padding')}
    sums['per_leg'] = {label: dict(ask=metrics([dict(r, price=r['ask']) for r in calibration if r['cohort'] == label], 'price'),
                                market_no_vig=metrics([r for r in calibration if r['cohort'] == label], 'before'),
                                model=metrics([r for r in calibration if r['cohort'] == label], 'after'),
                                sides={side: metrics([r for r in calibration if r['cohort'] == label and r['side'] == side], 'after') for side in ('over', 'under')}) for label in ('normal', 'center_proxy')}
    sums['selected_leg_calibration'] = {label: dict(model=metrics([r for r in selected_calibration if r['cohort'] == label], 'after'),
                                 market_no_vig=metrics([r for r in selected_calibration if r['cohort'] == label], 'before')) for label in ('normal', 'center_proxy', 'alt40_edge', 'alt40_padding')}
    sums['audit'] = dict(audit)
    # Explicitly inventory game_lines and live logs, without feeding in-play prices
    # or game markets to a pregame player-prop simulation.
    c = connect('game_lines')
    sums['game_lines_inventory'] = [dict(r) for r in c.execute("SELECT market,count(*) n,sum(lower(book_or_source) LIKE '%kalshi%' OR lower(source) LIKE '%kalshi%') kalshi_rows FROM game_lines GROUP BY market")]
    c.close()
    live = Counter()
    for p in (ROOT/'data/live_snipe').glob('*.jsonl'):
        with p.open() as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    live['malformed'] += 1; continue
                live[p.name] += 1
                if r.get('period', 0) or r.get('minutes_played', 0):
                    live['inplay_rows_excluded_from_pregame'] += 1
                if r.get('stage') == 'filled':
                    live['logged_combo_fills'] += 1
    sums['live_log_inventory'] = dict(live)
    graded = json.loads((ROOT/'research/codex_review_2026-11-02/combos_graded.json').read_text())
    recorded = []
    for r in graded:
        if len(r['legs']) != 40:
            continue
        wrapper = r.get('receipt') or {}
        original = wrapper.get('receipt', wrapper)
        receipt = {key: original.get(key) for key in ('yes_price', 'prod_ask', 'n_legs', 'cost',
                    'fees', 'stake', 'max_payout', 'mult', 'placed_at')}
        recorded.append(dict(name=r['name'], date=r['date'], n_legs=40, status=r['status'],
                             receipt=receipt, roi=-1. if r['status'] == 'lost' else None))
    sums['recorded_40leg_combos'] = recorded
    save('kalshi_metrics.json', sums)
    calibration_csv('kalshi_calibration.csv', {**{label: [r for r in calibration if r['cohort'] == label] for label in ('normal', 'center_proxy')},
                    **{label+'_selected': [r for r in selected_calibration if r['cohort'] == label] for label in ('normal', 'center_proxy', 'alt40_edge', 'alt40_padding')}})
    with gzip.open(HERE/'kalshi_candidates.jsonl.gz', 'wt') as f:
        for r in all_candidates:
            f.write(json.dumps(r)+'\n')
    # Demonstrate builder on the captured Nov 2 board. Quotes are archived; do not
    # pass these off as current. The CLI defaults to now and rejects stale starts.
    slips = json.loads((ROOT/'research/codex_review_2026-11-02/today_slips.json').read_text())
    pred = json.loads((ROOT/'research/codex_review_2026-11-02/evidence/prediction_nba.json').read_text())
    captured = instant(slips['asof'])
    current_proj = {}
    for name, pl in pred['players'].items():
        current_proj[(str(pl['event_id']), name)] = state.project(str(pl['athlete_id']), '2026-11-02')
    # Use snapshot extract at/before the actual captured decision time.
    current_latest = {}
    for r in snapshots:
        t = instant(r['fetched_at']); start = instant(r['start_utc'])
        if t and start and t <= captured < start and (captured-t).total_seconds() <= 3600:
            current_latest[r['ticker']] = r
    refs = {}
    for r in slips['dabble_candidates']:
        if r['selection'] == 'over':
            refs[(str(r['event_id']), r['player_key'], r['market'])] = dict(line=r['line'], fetched_at=r['captured_at'])
    normal, _, _, _ = candidates(list(current_latest.values()), current_proj, refs, artifact)
    save('today_normal_candidates.json', dict(asof=captured.isoformat(), candidates=normal))
    save('today_normal_combo.json', build(normal, captured, research_only=True, max_age_minutes=60))
    print('Replay complete', {k: (v.get('combos'),v.get('roi')) for k,v in sums.items() if isinstance(v,dict) and 'combos' in v}, flush=True)


if __name__ == '__main__':
    run()
