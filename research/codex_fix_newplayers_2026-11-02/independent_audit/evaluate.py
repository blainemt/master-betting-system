#!/usr/bin/env python3
"""Read-only, date-batched NBA audit. Writes only inside this research directory.

Reproduce: OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 python3
research/codex_fix_newplayers_2026-11-02/evaluate.py
No service imports, placement, ledger writes or network access.
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '2')
os.environ.setdefault('OMP_NUM_THREADS', '2')
from collections import Counter, defaultdict
import gzip
from datetime import datetime
import hashlib
import json
from pathlib import Path
import pickle
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT/'models/v2/nba'), str(ROOT/'models/v2/market')]
import numpy as np
import pandas as pd
from features import load_games, season
from v3_features import V3State
from p0 import Core, ResidualCore
from models.harness import norm_name
from models.nba_hierarchical_audit import (VERSION, MARKETS, STATS, fit_roles, project,
                                     fit_dispersion, over_probability, export, value)
from engine.conservative_review import probability

SPEC = dict(version=VERSION, roles_train_before='2024-08-01',
            dispersion_train_season='2024-25', historical_test_season='2025-26',
            forward_test_before='2026-11-02', incident_date_excluded_from_gate=True,
            historical_lines='prior L10 mean floored + 0.5; no executable-line claim',
            baseline_historical='selected current families refitted strictly before 2025-26',
            candidate_selection='one prespecified challenger; no tuning on test outcomes',
            gate=dict(brier_and_logloss_improve_in_both_cohorts=True,
                      historical_date_bootstrap_logloss_upper_below_zero=True,
                      forward_ece_max=.04, forward_rookie_min_n=50,
                      side_logloss_max_regression=.005))


def save(name, obj):
    (OUT/name).write_text(json.dumps(obj, indent=2, allow_nan=False, default=str)+'\n')


def log(message):
    print(message, flush=True)


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rookie_metadata():
    """Evaluation labels only; roster retrieved after historical games never enters features."""
    known = {}
    for folder in sorted((ROOT/'data/raw/nba_v2/rosters').iterdir()):
        if not folder.is_dir() or folder.name > '2026-11-02':
            continue
        for path in folder.glob('*.json'):
            for a in json.loads(path.read_text()).get('athletes', []):
                debut = a.get('debutYear')
                if debut is None and a.get('experience', {}).get('years') == 0:
                    debut = int(folder.name[:4])
                if debut is not None:
                    known[str(a['id'])] = dict(debut=int(debut), source=str(path.relative_to(ROOT)))
    return known


def age_group(pid, day, labels, previous_n):
    label = labels.get(str(pid))
    year = int(day[:4])-(int(day[5:7]) < 8)
    if label:
        if label['debut'] == year:
            return 'rookie'
        if label['debut'] < year:
            return 'veteran'
    return 'veteran' if previous_n else 'unknown_new_to_local_NBA'


def build_panel(games, config, labels):
    players = defaultdict(list)
    grouped = defaultdict(list)
    for g in games:
        if g['date'] < '2026-11-03':
            grouped[g['date']].append(g)
    rows = []
    for day, daygames in sorted(grouped.items()):
        if day >= '2024-08-01':
            for game in daygames:
                for r in game['rows']:
                    h = players[r['pid']]
                    # Same historical eligibility as v3. Today's realized role
                    # and minutes are only targets, never projection inputs.
                    if len(h) < 3:
                        continue
                    mu, meta = project(h, day, config)
                    rows.append(dict(date=day, gid=r['gid'], pid=r['pid'], name=r['name'],
                                     season=season(day), cohort=age_group(r['pid'], day, labels, meta['history_previous_n']),
                                     **meta, **{'new_'+s: mu[s] for s in STATS},
                                     **{'target_'+s: value(r, s) for s in STATS}))
        # Add no result until every projection on the date has been made.
        for game in daygames:
            for r in game['rows']:
                players[r['pid']].append(r)
    return pd.DataFrame(rows), players


def baseline_frame(games):
    cache = ROOT/'models/v2/nba/artifacts/p0/features.pkl.gz'
    old = pd.read_pickle(cache)
    old = old[old.date < '2026-08-01'].copy()
    state = V3State()
    fresh = []
    for day, daygames in __import__('itertools').groupby(games, key=lambda g: g['date']):
        daygames = list(daygames)
        if day >= '2026-08-01':
            for game in daygames:
                for r in game['rows']:
                    if len(state.players[r['pid']]) < 3:
                        continue
                    f, asof, _ = state.make3(r['pid'], r['team'], r['opponent'], r['home'], day)
                    fresh.append(dict(f, date=day, gid=r['gid'], pid=r['pid'], asof=asof,
                                      season=season(day), **{'target_'+s: value(r, s) for s in STATS}))
        for game in daygames:
            state.update(game)
    old = pd.concat([old, pd.DataFrame(fresh)], ignore_index=True)
    old['target_pra'] = old.target_points+old.target_rebounds+old.target_assists
    old['pra_prior10'] = old.points_prior10+old.rebounds_prior10+old.assists_prior10
    return old


def metrics(rows, p_col):
    if not rows:
        return dict(n=0)
    p = np.clip(np.array([r[p_col] for r in rows], float), 1e-8, 1-1e-8)
    y = np.array([r['y'] for r in rows], float)
    win = y.mean()
    return dict(n=len(rows), predicted=float(p.mean()), hit_rate=float(win),
                gap=float(win-p.mean()), brier=float(np.mean((p-y)**2)),
                logloss=float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))),
                ece=float(sum(abs(float((p-y)[(p >= lo)&(p < lo+.1)].sum())) for lo in np.arange(0, 1, .1))/len(p)))


def bucket(p):
    return '<50' if p < .5 else '50-59' if p < .6 else '60-69' if p < .7 else '70-79' if p < .8 else '80-89' if p < .9 else '90+'


def breakdown(rows):
    result = {}
    for name, key in [('overall', lambda r: 'all'), ('side', lambda r: r['side']),
                      ('experience', lambda r: r['cohort']), ('stat', lambda r: r['stat']),
                      ('venue', lambda r: r.get('venue', 'synthetic')),
                      ('side_experience', lambda r: r['side']+':'+r['cohort'])]:
        groups = defaultdict(list)
        for r in rows:
            groups[key(r)].append(r)
        result[name] = {k: {m: metrics(v, m) for m in ('before', 'after')} for k, v in sorted(groups.items())}
    table = []
    for method in ('before', 'after'):
        groups = defaultdict(list)
        for r in rows:
            groups[(r['side'], r['cohort'], bucket(r[method]))].append(r)
        for (side, cohort, b), rs in sorted(groups.items()):
            table.append(dict(method=method, side=side, cohort=cohort, bucket=b, **metrics(rs, method)))
    result['calibration_buckets'] = table
    return result


def bootstrap(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r['date']].append(r)
    sums, counts = [], []
    for rs in groups.values():
        sums.append((metrics(rs, 'after')['logloss']-metrics(rs, 'before')['logloss'])*len(rs))
        counts.append(len(rs))
    if not groups:
        return None
    rng = np.random.default_rng(20261102)
    idx = rng.integers(0, len(groups), size=(2000, len(groups)))
    diffs = np.array(sums)[idx].sum(1)/np.array(counts)[idx].sum(1)
    return dict(date_clusters=len(groups), delta=float(sum(sums)/sum(counts)),
                lo=float(np.quantile(diffs, .025)), hi=float(np.quantile(diffs, .975)))


def contracts(games):
    """Union graded DB picks, frozen list grades and local saved slips; dedup receipts."""
    c = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    query = """SELECT p.id,p.league,p.event_id,p.player,p.market,p.selection,p.line,p.venue,
      p.model_prob,p.result,p.actual,p.flags,p.model_version,p.ranking_source,p.entry_snapshot_json,
      p.shown_at,COALESCE(p.start_utc,e.start_utc) AS start_utc
      FROM pick_log p LEFT JOIN events e USING(event_id)
      WHERE p.league='nba' AND p.venue IN ('Dabble','Kalshi')"""
    raw = [dict(r, source='pick_log') for r in c.execute(query)]
    stats = Counter({'database_pick_rows': len(raw)})
    with gzip.open(OUT/'graded_pick_extract.jsonl.gz', 'wt') as f:
        for r in raw:
            f.write(json.dumps(r)+'\n')
    grades = {(r['snapshot_id'], r['idx']): r['result'] for r in c.execute('SELECT * FROM list_grades')}
    for snap in c.execute('SELECT id,created_at,rows_json FROM list_snapshots ORDER BY created_at,id'):
        for i, row in enumerate(json.loads(snap['rows_json'])):
            if row.get('league') == 'nba' and row.get('venue') in ('Dabble', 'Kalshi'):
                raw.append(dict(row, source='list_snapshot', id=f"list:{snap['id']}:{i}",
                                shown_at=row.get('frozen_at') or snap['created_at'],
                                model_prob=row.get('hit_prob'), result=grades.get((snap['id'], i))))
                stats['database_frozen_list_rows'] += 1
    c.close()
    # These report files contain list-level aggregates, not extra prop outcomes.
    file_inventory = {}
    for p in sorted((ROOT/'data/iteration').glob('*results*.json')):
        d = json.loads(p.read_text())
        file_inventory[str(p.relative_to(ROOT))] = dict(type=type(d).__name__, entries=len(d))
    saved = ROOT/'research/codex_review_2026-11-02/slips_nov1_graded.json'
    for slip in json.loads(saved.read_text()):
        for row in slip['rows']:
            if row.get('league') == 'nba':
                raw.append(dict(row, venue='Dabble', source='saved_slip', id=slip['name'],
                                model_prob=row['p'], shown_at=None, start_utc=None))
                stats['saved_slip_rows'] += 1
    # Completed, non-DNP positive-minutes boxes supply targets; DB grades retained
    # for discrepancy checking, never silently use a void as a binary loss.
    boxes = {(g['gid'], norm_name(r['name'])): r for g in games for r in g['rows']}
    seen = set()
    accepted = []
    for r in sorted(raw, key=lambda r: (r.get('shown_at') or '9999', str(r['id']))):
        stat = MARKETS.get(r.get('market', '').removeprefix('PROP:'))
        if stat is None:
            stats['excluded_unsupported_market'] += 1
            continue
        if r.get('result') not in ('win', 'loss'):
            stats['excluded_ungraded_void_push'] += 1
            continue
        if r.get('selection') not in ('over', 'under'):
            stats['excluded_unknown_side'] += 1
            continue
        try:
            shown = datetime.fromisoformat((r.get('shown_at') or '').replace('Z', '+00:00'))
            start = datetime.fromisoformat((r.get('start_utc') or '').replace('Z', '+00:00'))
            pregame = shown.tzinfo is not None and start.tzinfo is not None and shown < start
        except (TypeError, ValueError):
            pregame = False
        if not pregame or 'placed_in_game' in (r.get('flags') or ''):
            stats['excluded_not_proven_pregame'] += 1
            continue
        try:
            line, p = float(r['line']), float(r['model_prob'])
            if not (np.isfinite(line) and 0 < p < 1):
                raise ValueError()
        except (ValueError, TypeError):
            stats['excluded_invalid_probability_line'] += 1
            continue
        key = (str(r['event_id']), norm_name(r.get('player') or ''), stat, r['selection'], line, r['venue'])
        if key in seen:
            stats['excluded_duplicate_contract'] += 1
            continue
        seen.add(key)
        box = boxes.get(key[:2])
        if box is None:
            stats['excluded_missing_completed_player_box'] += 1
            continue
        actual = value(box, stat)
        if actual == line:
            stats['excluded_box_push'] += 1
            continue
        y = int(actual > line) if r['selection'] == 'over' else int(actual < line)
        if y != int(r['result'] == 'win'):
            stats['excluded_grade_disagrees_with_final_box'] += 1
            continue
        if box['date'] >= '2026-11-02':
            stats['excluded_incident_or_future_date'] += 1
            continue
        accepted.append(dict(r, pid=box['pid'], gid=str(r['event_id']), date=box['date'], stat=stat,
                             line=line, saved=p, y=y, side=r['selection'], actual=actual))
    stats['accepted_unique_contracts_before_history_join'] = len(accepted)
    return accepted, dict(stats), file_inventory


def main():
    save('evaluation_spec.json', SPEC)
    log('Loading independently scheduled completed NBA games')
    games = load_games()
    # Source universe fixed before evaluation; full row extract records mutable DB state.
    save('source_inventory.json', dict(games=len(games), seasons=dict(Counter(season(g['date']) for g in games)),
                                      max_date=max(g['date'] for g in games)))
    labels = rookie_metadata()
    save('experience_labels.json', labels)
    config = fit_roles(games, SPEC['roles_train_before'])
    log('Building hierarchy with same-date result exclusion')
    panel, histories = build_panel(games, config, labels)
    cal = panel[panel.season == SPEC['dispersion_train_season']]
    config['dispersion'] = {s: fit_dispersion(cal['target_'+s].values, cal['new_'+s].values) for s in STATS}
    config['dispersion_train_before'] = '2025-08-01'
    config['promotion_status'] = 'research_only'
    save('candidate_model.json', config)
    log(f'Candidate panel {len(panel)}; dispersion {config["dispersion"]}')
    old = baseline_frame(games)
    for s in STATS:
        if s == 'pra':
            old['target_pra'] = old.target_points+old.target_rebounds+old.target_assists
    test = panel.merge(old, on=['gid', 'pid'], how='inner', suffixes=('', '_old'), validate='one_to_one')
    assert (test.features_asof < test.date).all()
    historical, models = [], {}
    served = {}
    sources = {}
    for market, stat in MARKETS.items():
        path = ROOT/'models/v2/nba/artifacts/p0'/f'{market}.pkl'
        template = pickle.load(path.open('rb'))
        sources[str(path.relative_to(ROOT))] = fingerprint(path)
        train = old[old.date < '2025-08-01'].copy()
        train['y'] = train['target_'+stat]
        cls = ResidualCore if 'empirical' in template.family else Core
        log('Refitting historical baseline '+market)
        baseline = cls(template.family, template.cols, template.chain, True).fit(train)
        models[stat] = baseline
        served[stat] = template
        hold = test[test.season == '2025-26'].copy()
        mu = baseline.mean(hold)
        line = np.floor(hold[stat+'_prior10'])+.5
        po = baseline.dist.sf(line.values, mu)
        pn = over_probability(hold['new_'+stat].values, line.values, config['dispersion'][stat])
        for i, (_, r) in enumerate(hold.iterrows()):
            # Fixed baseline-selected side in the paired table. Proper scoring
            # is invariant to side. Candidate decision hit rate reported separately.
            over = po[i] >= .5
            y = int(r['target_'+stat] > line.iloc[i])
            historical.append(dict(date=r['date'], gid=r.gid, pid=r.pid, stat=stat, line=float(line.iloc[i]),
                                   cohort=r.cohort, side='over' if over else 'under',
                                   y=y if over else 1-y, before=float(po[i] if over else 1-po[i]),
                                   after=float(pn[i] if over else 1-pn[i]),
                                   candidate_direction_hit=int(y == int(pn[i] >= .5)),
                                   baseline_direction_hit=int(y == int(over))))
    save('baseline_artifact_hashes.json', sources)
    archived, coverage, inventory = contracts(games)
    idx = test.set_index(['gid', 'pid'])
    paired = []
    for stat in STATS:
        rows = [r for r in archived if r['stat'] == stat and (r['gid'], r['pid']) in idx.index]
        if not rows:
            continue
        frame = idx.loc[[(r['gid'], r['pid']) for r in rows]].reset_index()
        mean = served[stat].mean(frame)
        # Preserve the live frozen train-only correction when replaying the
        # currently served threes model, without using any test labels.
        if stat == 'threes':
            from models.lab.projection import apply
            mean = apply(served[stat], frame, 'nba', 'player_threes', '2026-10-20')
        line = np.array([r['line'] for r in rows])
        po = served[stat].dist.sf(line, mean)
        pn = over_probability(frame['new_'+stat].values, line, config['dispersion'][stat])
        push_old = served[stat].dist.sf(line-1, mean)-po
        push_new = over_probability(frame['new_'+stat].values, line-1, config['dispersion'][stat])-pn
        for i, r in enumerate(rows):
            integer = line[i] == int(line[i])
            # Score binary outcomes conditional on no push at integer strikes.
            a = po[i]/(1-push_old[i]) if integer else po[i]
            b = pn[i]/(1-push_new[i]) if integer else pn[i]
            p, q = (a, b) if r['side'] == 'over' else (1-a, 1-b)
            paired.append(dict(r, cohort=frame.iloc[i].cohort, before=float(p), after=float(q),
                               before_mean=float(mean[i]), after_mean=float(frame.iloc[i]['new_'+stat]),
                               current_n=int(frame.iloc[i].history_current_n),
                               previous_n=int(frame.iloc[i].history_previous_n)))
    coverage['excluded_insufficient_strict_prior_history'] = len(archived)-len(paired)
    coverage['paired_n'] = len(paired)
    save('coverage.json', dict(counts=coverage, data_grade_file_inventory=inventory))
    hresult, fresult = breakdown(historical), breakdown(paired)
    hresult['date_bootstrap_delta_logloss'] = bootstrap(historical)
    fresult['date_bootstrap_delta_logloss'] = bootstrap(paired)
    hresult['decision_hit_rates'] = {m: float(np.mean([r[m+'_direction_hit'] for r in historical])) for m in ['baseline', 'candidate']}
    # Frozen logged probabilities can come from older mixed sources. Keep their
    # score separate from the controlled served-family before/after comparison.
    fresult['saved_logged_probabilities'] = metrics(paired, 'saved')
    for name, rows in [('historical', historical), ('graded', paired)]:
        with gzip.open(OUT/(name+'_predictions.jsonl.gz'), 'wt') as f:
            for r in rows:
                f.write(json.dumps(r, default=str)+'\n')
    save('historical_metrics.json', hresult)
    save('graded_metrics.json', fresult)
    failures = []
    for name, result in [('historical', hresult), ('graded', fresult)]:
        scores = result['overall'].get('all', {})
        for metric in ['brier', 'logloss']:
            if not scores or scores['after'][metric] >= scores['before'][metric]:
                failures.append(name+'_'+metric+'_not_improved')
    if hresult['date_bootstrap_delta_logloss']['hi'] >= 0:
        failures.append('historical_cluster_CI_includes_no_improvement')
    if fresult['overall']['all']['after']['ece'] > SPEC['gate']['forward_ece_max']:
        failures.append('graded_ECE_above_0.04')
    if fresult['experience'].get('rookie', {}).get('after', {}).get('n', 0) < 50:
        failures.append('fewer_than_50_verified_rookie_contracts')
    for side, scores in fresult['side'].items():
        if scores['after']['logloss']-scores['before']['logloss'] > .005:
            failures.append('graded_'+side+'_logloss_regression')
    gate = dict(promote=not failures, failures=failures, candidate_version=VERSION,
                active_policy='codex-conservative-2026-11-02-v1', spec=SPEC['gate'])
    save('promotion_gate.json', gate)
    log('Promotion gate '+json.dumps(gate))
    # Exact incident strikes use pregame histories only. User-reported outcomes
    # are identified separately from independently final local boxes.
    today = json.loads((ROOT/'research/codex_review_2026-11-02/today_slips.json').read_text())
    pred = json.loads((ROOT/'research/codex_review_2026-11-02/evidence/prediction_nba.json').read_text())
    specific = []
    for name, strike in [('Cade Cunningham', 2.5), ('Desmond Bane', 3.5), ('Yaxel Lendeborg', 2.5)]:
        pl = pred['players'][norm_name(name)]
        history = [r for r in histories[pl['athlete_id']] if r['date'] < '2026-11-02']
        means, meta = project(history, '2026-11-02', config)
        old_market = pl['markets']['player_threes']
        pold = sum(old_market['pmf'][:int(strike)+1])
        pnew = 1-float(over_probability(means['threes'], strike, config['dispersion']['threes']))
        final = next((r for g in games if g['gid'] == pl['event_id'] and g['date'] >= '2026-11-02' for r in g['rows'] if r['pid'] == pl['athlete_id']), None)
        same = [r for r in today['dabble_selected'] if r['player'] == name and r['market'] == 'player_threes' and r['line'] == strike]
        specific.append(dict(player=name, strike=strike, old_mean=old_market['mean'], new_mean=means['threes'],
                             before_under_raw=pold, after_under_raw=pnew,
                             before_under_policy=probability(pold, 'nba', 'player_threes'),
                             after_under_policy=probability(pnew, 'nba', 'player_threes'),
                             after_more_raw=1-pnew, after_more_policy=probability(1-pnew, 'nba', 'player_threes'),
                             in_saved_selected_slip=bool(same), independent_final_threes=final['threes'] if final else None,
                             user_report='4' if name != 'Yaxel Lendeborg' else '2+ live at report time; not a final result',
                             **meta))
    save('nov2_regrades.json', specific)
    # Useful attribution of each generic/mixed-rate shrinkage on the incident.
    diagnostics = []
    for name in ['Cade Cunningham', 'Desmond Bane', 'Yaxel Lendeborg']:
        pl = pred['players'][norm_name(name)]
        h = [r for r in histories[pl['athlete_id']] if r['date'] < '2026-11-02']
        diagnostics.append(dict(player=name, total_n=len(h), by_season=dict(Counter(season(r['date']) for r in h)),
                                last_games=[{k: r[k] for k in ['date', 'gid', 'minutes', 'starter', 'threes', 'three_attempts']} for r in h[-10:]]))
    save('incident_history.json', diagnostics)
    log('Finished. No active policy, predictions, frozen lists, ledger or service changed.')


if __name__ == '__main__':
    main()
