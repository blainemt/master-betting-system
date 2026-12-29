#!/usr/bin/env python3
"""Reproducible local-only NBA experiment. Shared databases are opened read-only.

All outputs stay beside this script. No serving artifacts or frozen lists written.
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '2')
from collections import Counter, defaultdict
from datetime import datetime, timezone
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import sys
import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, logit
from scipy.stats import nbinom, poisson

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from models.nba_hierarchical import State, load_games, MARKETS, probability, VERSION, season
from models.harness import norm_name


def save(name, value):
    (HERE/name).write_text(json.dumps(value, indent=2, allow_nan=False, default=str)+'\n')


def instant(value):
    try:
        d = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return d if d.tzinfo else None
    except (TypeError, ValueError, AttributeError):
        return None


def connect(name):
    c = sqlite3.connect(f'file:{ROOT}/data/{name}.db?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    return c


def metrics(rows, key):
    a = [(r[key], r['y']) for r in rows if r.get(key) is not None]
    if not a:
        return dict(n=0, predicted=None, hit_rate=None, brier=None, logloss=None, ece=None)
    p, y = np.array(a).T
    p = np.clip(p, 1e-8, 1-1e-8)
    ece = 0.
    for lo in np.arange(0, 1, .1):
        mask = (p >= lo) & (p < lo+.1)
        if mask.any():
            ece += mask.mean()*abs(p[mask].mean()-y[mask].mean())
    return dict(n=len(a), predicted=float(p.mean()), hit_rate=float(y.mean()),
                brier=float(np.mean((p-y)**2)), logloss=float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))), ece=float(ece))


def paired_ci(rows):
    """Paired game-date cluster bootstrap; positives mean improved loss."""
    days = defaultdict(list)
    for r in rows:
        p, q, y = r['before'], r['after'], r['y']
        if p is None or q is None:
            continue
        p, q = np.clip([p, q], 1e-8, 1-1e-8)
        days[r['date']].append([(p-y)**2-(q-y)**2,
                               -y*np.log(p)-(1-y)*np.log1p(-p)+y*np.log(q)+(1-y)*np.log1p(-q)])
    if len(days) < 2:
        return dict(clusters=len(days), brier=None, logloss=None)
    counts = np.array([len(v) for v in days.values()])
    sums = np.array([np.sum(v, axis=0) for v in days.values()])
    ids = np.random.default_rng(20261102).integers(0, len(days), (1000, len(days)))
    boot = sums[ids].sum(1)/counts[ids].sum(1)[:, None]
    return dict(clusters=len(days), **{k: dict(gain=float(sums[:, i].sum()/counts.sum()),
                 lo=float(np.quantile(boot[:, i], .025)), hi=float(np.quantile(boot[:, i], .975)))
                 for i, k in enumerate(('brier', 'logloss'))})


def summaries(rows):
    out = dict(overall={key: metrics(rows, key) for key in ('before', 'after_raw', 'after')}, ci=paired_ci(rows))
    for col in ('venue', 'market', 'side', 'group', 'rookie_status', 'period'):
        values = sorted({r.get(col, 'unknown') for r in rows})
        out[col] = {v: {key: metrics([r for r in rows if r.get(col, 'unknown') == v], key)
                       for key in ('before', 'after_raw', 'after')} for v in values}
    return out


def calibration_csv(name, cohorts):
    with (HERE/name).open('w') as f:
        cols = ['cohort', 'version', 'dimension', 'value', 'bucket', 'n', 'predicted', 'hit_rate', 'brier', 'logloss', 'ece']
        w = csv.DictWriter(f, cols, lineterminator='\n'); w.writeheader()
        for label, rows in cohorts.items():
            for version in ('before', 'after_raw', 'after'):
                for dimension in ('all', 'venue', 'market', 'side', 'group', 'rookie_status'):
                    groups = ['all'] if dimension == 'all' else sorted({r.get(dimension, 'unknown') for r in rows})
                    for value in groups:
                        rs = rows if dimension == 'all' else [r for r in rows if r.get(dimension, 'unknown') == value]
                        for i in range(10):
                            sub = [r for r in rs if r.get(version) is not None and i/10 <= r[version] < (i+1)/10]
                            if sub:
                                w.writerow(dict(cohort=label, version=version, dimension=dimension, value=value,
                                                bucket=f'{i*10}-{(i+1)*10}', **metrics(sub, version)))


def baseline(h, totals):
    if len(h) < 3:
        return None
    recent, rate_rows = h[-10:], h[-25:]
    minutes = sum(r['minutes'] for r in recent)/len(recent)
    exposure = sum(r['minutes'] for r in rate_rows)
    means = {}
    for k in ('points', 'rebounds', 'assists', 'threes'):
        league = totals[k]/max(totals['minutes'], 1)
        means[k] = minutes*(sum(r[k] for r in rate_rows)+150*league)/(exposure+150)
    means['pra'] = sum(means[k] for k in ('points', 'rebounds', 'assists'))
    return means


def raw_tail(mu, alpha, line):
    return np.clip(nbinom.sf(np.floor(line), 1/alpha, 1/(1+alpha*np.maximum(mu, .01)))
                   if alpha > 1e-7 else poisson.sf(np.floor(line), np.maximum(mu, .01)), 1e-8, 1-1e-8)


def fit_alpha(y, mu):
    y, mu = np.array(y), np.maximum(np.array(mu), .01)
    fit = minimize_scalar(lambda a: -np.mean(nbinom.logpmf(y, 1/a, 1/(1+a*mu))), bounds=(1e-6, 3), method='bounded')
    alpha = float(fit.x)
    if np.mean(poisson.logpmf(y, mu)) >= np.mean(nbinom.logpmf(y, 1/alpha, 1/(1+alpha*mu))):
        alpha = 0.
    return alpha


def run():
    print('Loading completed local NBA boxes', flush=True)
    games = load_games(ROOT)
    save('box_coverage.json', {str(s): dict(games=sum(season(g['date']) == s for g in games),
         rows=sum(len(g['rows']) for g in games if season(g['date']) == s),
         first=min(g['date'] for g in games if season(g['date']) == s),
         last=max(g['date'] for g in games if season(g['date']) == s)) for s in sorted({season(g['date']) for g in games})})
    state = State(); totals = defaultdict(float); records = []; groups = defaultdict(list)
    for g in games:
        groups[g['date']].append(g)
    for day, gs in sorted(groups.items()):
        for g in gs:
            for r in g['rows']:
                h = state.players[r['pid']]
                # Never use target position, minutes, starter status or attempts as a feature.
                proj = state.project(r['pid'], day)
                old = baseline(h, totals)
                if proj:
                    recent = h[-10:]
                    records.append(dict(gid=r['gid'], pid=r['pid'], name=r['name'], date=day,
                        projection=proj, old_means=old, actual={k: r[k] for k in ('points', 'rebounds', 'assists', 'threes', 'pra', 'three_attempts')},
                        lines={k: math.floor(sum(x[k] for x in recent)/len(recent))+.5 for k in ('points', 'rebounds', 'assists', 'threes', 'pra')}))
        for g in gs:
            state.update(g['rows'])
            for r in g['rows']:
                for k in ('points', 'rebounds', 'assists', 'threes', 'minutes'):
                    totals[k] += r[k]
    print('Prior-only player-games', len(records), flush=True)
    train = [r for r in records if r['old_means'] and '2024-08-01' <= r['date'] < '2025-01-01']
    cal = [r for r in records if r['old_means'] and '2025-01-01' <= r['date'] < '2025-08-01']
    test = [r for r in records if r['old_means'] and '2025-08-01' <= r['date'] < '2026-11-02']
    artifact = dict(version=VERSION, training_cutoff='2025-04-13', dispersion_cutoff='2024-12-31', status='research_only',
                    alpha={}, calibration={}, baseline_alpha={}, fit_n=len(train), calibration_n=len(cal),
                    recipe='20 prior NBA equivalent games; 8 archetype games; 20 position/usage/3PA peers; 50/200 accuracy attempts; recent five starts/appearances; fixed before test')
    for k in ('points', 'rebounds', 'assists', 'pra', 'three_attempts'):
        artifact['alpha'][k] = fit_alpha([r['actual'][k] for r in train], [r['projection']['means'][k] for r in train])
    for mk, k in MARKETS.items():
        artifact['baseline_alpha'][k] = fit_alpha([r['actual'][k] for r in train], [r['old_means'][k] for r in train])
        p = np.array([probability(r['projection'], mk, r['lines'][k], 'over', artifact, False) for r in cal])
        y = np.array([r['actual'][k] > r['lines'][k] for r in cal], float)
        z = logit(p)
        opt = minimize(lambda b: np.mean(np.logaddexp(0, b[0]+b[1]*z)-y*(b[0]+b[1]*z))+.0001*(b[0]**2+(b[1]-1)**2), [0., 1.], bounds=[(-2, 2), (.2, 3)])
        artifact['calibration'][k] = list(map(float, opt.x))
    save('model_artifact.json', artifact)
    synthetic = []
    for mk, k in MARKETS.items():
        for r in test:
            p = float(raw_tail(r['old_means'][k], artifact['baseline_alpha'][k], r['lines'][k]))
            # One prespecified pregame side (incumbent favorite); fixed paired contract.
            side = 'over' if p >= .5 else 'under'
            y = int((r['actual'][k] > r['lines'][k]) == (side == 'over'))
            synthetic.append(dict(date=r['date'], gid=r['gid'], pid=r['pid'], market=mk,
                side=side, group=r['projection']['group'], period=str(season(r['date'])), y=y,
                before=p if side == 'over' else 1-p,
                after_raw=probability(r['projection'], mk, r['lines'][k], side, artifact, False),
                after=probability(r['projection'], mk, r['lines'][k], side, artifact)))
    lookup = {(r['gid'], norm_name(r['name'])): r for r in records}
    actuals = {(r['gid'], norm_name(r['name'])): r for g in games for r in g['rows']}
    forward, inventory = graded_picks(lookup, actuals, artifact)
    save('graded_inventory.json', inventory)
    save('metrics.json', dict(synthetic=summaries(synthetic), graded=summaries(forward)))
    calibration_csv('calibration.csv', dict(historical_pseudo_lines=synthetic, graded_posted_props=forward))
    for name, rs in [('graded_predictions.jsonl.gz', forward), ('historical_predictions.jsonl.gz', synthetic)]:
        with gzip.open(HERE/name, 'wt') as f:
            for r in rs:
                f.write(json.dumps(r, allow_nan=False)+'\n')
    # Compact exact-game predictions allow independent combo replay without rerunning state.
    with gzip.open(HERE/'player_game_features.jsonl.gz', 'wt') as f:
        for r in records:
            f.write(json.dumps(r, allow_nan=False)+'\n')
    today = today_regrade(state, games, artifact)
    save('nov2_regraded.json', today)
    # Promotion requires both scores improving on real posted props, enough dates,
    # no material degradation for newcomers, and calibration near observed rates.
    sm = summaries(forward); ci = sm['ci']; reasons = []
    if ci['clusters'] < 30:
        reasons.append('fewer_than_30_independent_posted_prop_dates')
    for k in ('brier', 'logloss'):
        if not ci.get(k) or ci[k]['lo'] <= 0:
            reasons.append(k+'_improvement_not_established_on_posted_props')
    if sm['overall']['after']['ece'] is None or sm['overall']['after']['ece'] > .05:
        reasons.append('posted_prop_ECE_above_5_points_or_unavailable')
    new = [r for r in forward if r['group'] == 'new_no_prior_nba']
    if len({r['date'] for r in new}) < 10:
        reasons.append('new_player_posted_sample_too_short')
    if new and metrics(new, 'after')['logloss'] > metrics(new, 'before')['logloss']:
        reasons.append('new_player_posted_logloss_worse')
    for dimension in ('venue', 'market', 'rookie_status'):
        for value, result in sm[dimension].items():
            if result['after']['n'] >= 50 and result['after']['logloss'] > result['before']['logloss']+.005:
                reasons.append(f'{dimension}:{value}:material_logloss_regression')
    confirmed = sm['rookie_status'].get('confirmed_rookie', {}).get('after', {})
    if confirmed.get('ece') is not None and confirmed['ece'] > .05:
        reasons.append('confirmed_rookie_calibration_ECE_above_5_points')
    # The historical archive has already been used by earlier research; chronological
    # testing is reproducible but not a fresh prospective confirmation cohort.
    reasons.append('needs_fresh_forward_confirmation_before_serving')
    save('promotion.json', dict(candidate=VERSION, promoted=not reasons, reasons=reasons,
         serving_policy='codex-conservative-2026-11-02-v1', changed_serving=False))
    print('Complete', dict(historical=len(synthetic), graded=len(forward), promotion_reasons=reasons), flush=True)


def graded_picks(lookup, actuals, artifact):
    c = connect('master'); inventory = Counter(); raw = []
    c.execute('BEGIN')  # consistent read snapshot while recorder continues normally
    # Inventory every Dabble/Kalshi prop, including non-NBA and nonbinary rows.
    for r in c.execute("SELECT league,venue,result,count(*) n FROM pick_log WHERE venue IN ('Dabble','Kalshi') AND player IS NOT NULL GROUP BY 1,2,3"):
        inventory[f"stored:{r['league']}:{r['venue']}:{r['result']}"] = r['n']
    query = """SELECT p.*, e.start_utc event_start FROM pick_log p
               LEFT JOIN events e ON p.event_id=e.event_id
               WHERE p.league='nba' AND p.player IS NOT NULL
               AND p.venue IN ('Dabble','Kalshi') ORDER BY p.shown_at,p.id"""
    all_rows = [dict(r, source='pick_log') for r in c.execute(query)]
    # Include all database list versions, with their stored grades. Deduplicate
    # exact contracts across sources after sorting by actual issuance time.
    grades = {(r['snapshot_id'], r['idx']): r['result'] for r in c.execute('SELECT * FROM list_grades')}
    event_starts = {str(r['event_id']): r['start_utc'] for r in c.execute('SELECT event_id,start_utc FROM events')}
    for snap in c.execute('SELECT * FROM list_snapshots ORDER BY created_at,id'):
        for idx, row in enumerate(json.loads(snap['rows_json'])):
            if row.get('venue') not in ('Dabble', 'Kalshi') or not row.get('player'):
                continue
            inventory['frozen_rows_in_scope'] += 1
            if row.get('league') != 'nba':
                inventory['frozen_other_sport'] += 1; continue
            all_rows.append(dict(row, id=f"list:{snap['id']}:{idx}", source='frozen_list',
                shown_at=row.get('frozen_at') or snap['created_at'], event_start=event_starts.get(str(row.get('event_id'))),
                result=grades.get((snap['id'], idx)), model_prob=row.get('raw_model_prob') if row.get('raw_model_prob') is not None else row.get('model_prob')))
    # Saved slips are a small additional source, with explicitly captured display
    # probabilities. They are identified separately in each prediction receipt.
    path = ROOT/'research/codex_review_2026-11-02/slips_nov1_graded.json'
    for slip in json.loads(path.read_text()):
        if not slip['name'].startswith('dabble_props'):
            continue
        for idx, row in enumerate(slip['rows']):
            if row.get('league') == 'nba':
                all_rows.append(dict(row, id=f"slip:{slip['name']}:{idx}", source='saved_slip', venue='Dabble',
                    shown_at=None, event_start=event_starts.get(str(row.get('event_id'))),
                    model_prob=row.get('p')))
    rookie_evidence = defaultdict(list)
    for f in sorted((ROOT/'data/raw/nba_v2/rosters').glob('*/*.json')):
        day = f.parent.name
        for player in json.loads(f.read_text()).get('athletes', []):
            years = player.get('experience', {}).get('years')
            if years is not None:
                rookie_evidence[str(player['id'])].append((day, years))
    fields = ('id', 'source', 'league', 'event_id', 'player', 'market', 'selection', 'line', 'venue',
              'model_prob', 'result', 'actual', 'flags', 'shown_at', 'start_utc', 'event_start')
    with gzip.open(HERE/'graded_source_extract.jsonl.gz', 'wt') as f:
        for r in all_rows:
            f.write(json.dumps({k: r.get(k) for k in fields}, allow_nan=False)+'\n')
    seen = set()
    for r in sorted(all_rows, key=lambda r: (instant(r.get('shown_at')) or datetime.max.replace(tzinfo=timezone.utc), str(r['id']))):
        inventory['nba_rows_scanned'] += 1
        market = r['market'].removeprefix('PROP:')
        if market not in MARKETS:
            inventory['unsupported_market'] += 1; continue
        start = instant(r.get('start_utc') or r.get('event_start')); shown = instant(r.get('shown_at'))
        if not start or not shown or shown >= start or 'placed_in_game' in (r.get('flags') or ''):
            inventory['not_verified_pregame'] += 1; continue
        if r['result'] not in ('win', 'loss'):
            inventory['ungraded_void_push_or_pending'] += 1; continue
        if r.get('model_prob') is None or not 0 < r['model_prob'] < 1:
            inventory['no_valid_saved_model_probability'] += 1; continue
        if r['selection'] not in ('over', 'under') or r['line'] is None:
            inventory['unsupported_side_or_line'] += 1; continue
        key = (str(r['event_id']), norm_name(r['player']))
        rec = lookup.get(key); actual = actuals.get(key)
        if not rec or not actual:
            inventory['missing_earlier_history_or_completed_box'] += 1; continue
        if not '2025-08-01' <= rec['date'] < '2026-11-02':
            inventory['outside_test_period'] += 1; continue
        k = MARKETS[market]; value = actual[k]; side = r['selection']; line = float(r['line'])
        if value == line:
            inventory['verified_box_push'] += 1; continue
        y = int(value > line if side == 'over' else value < line)
        if y != int(r['result'] == 'win'):
            inventory['saved_grade_conflicts_with_final_box'] += 1; continue
        contract = (r['venue'], key, market, side, line)
        if contract in seen:
            inventory['duplicate_contract'] += 1; continue
        seen.add(contract)
        evidence = [(d, y) for d, y in rookie_evidence.get(rec['pid'], []) if season(d) == season(rec['date']) and d < rec['date']]
        status = ('confirmed_rookie' if max(evidence)[1] == 0 else 'confirmed_veteran') if evidence else 'unknown'
        raw.append(dict(id=r['id'], source=r.get('source'), date=rec['date'], start_utc=start.isoformat(), shown_at=shown.isoformat(),
            event_id=str(r['event_id']), player=r['player'], player_key=key[1], market=market, side=side,
            line=line, venue=r['venue'], group=rec['projection']['group'], rookie_status=status, period=str(season(rec['date'])),
            actual=value, y=y, before=r['model_prob'],
            after_raw=probability(rec['projection'], market, line, side, artifact, False),
            after=probability(rec['projection'], market, line, side, artifact)))
    inventory['unique_paired_posted_contracts'] = len(raw)
    c.close()
    return raw, dict(inventory)


def today_regrade(state, games, artifact):
    old = json.loads((ROOT/'research/codex_review_2026-11-02/today_slips.json').read_text())
    predictions = json.loads((ROOT/'research/codex_review_2026-11-02/evidence/prediction_nba.json').read_text())
    names = {norm_name(r['name']): r['pid'] for g in games for r in g['rows']}
    selected = []; incident = []
    legs = [(r, False) for r in old['dabble_selected']]
    legs += [(r, True) for r in old['dabble_candidates'] if r['player'] in ('Cade Cunningham', 'Desmond Bane', 'Yaxel Lendeborg') and r['market'] == 'player_threes' and r['selection'] == 'under']
    for leg, is_incident in legs:
        if leg['league'] != 'nba' or leg['market'] not in MARKETS:
            continue
        pid = names.get(norm_name(leg['player'])); proj = state.project(pid, '2026-11-02') if pid else None
        pl = predictions['players'].get(norm_name(leg['player']), {})
        result = dict(player=leg['player'], event_id=leg['event_id'], market=leg['market'], line=leg['line'],
                      side=leg['selection'], before_raw=leg['raw'], before_policy=leg['p'],
                      incumbent_mean=pl.get('markets', {}).get(leg['market'], {}).get('mean'),
                      incumbent_history_n=leg.get('history_n'), incumbent_sample_n=pl.get('markets', {}).get(leg['market'], {}).get('sample_n'),
                      projection=proj, after=probability(proj, leg['market'], leg['line'], leg['selection'], artifact),
                      after_over=probability(proj, leg['market'], leg['line'], 'over', artifact),
                      retrospective=True, eligible_for_live_bet=False)
        if is_incident:
            result.update(in_archived_selected=leg['player'] in {r['player'] for r in old['dabble_selected']},
                          user_reported_threes=4 if leg['player'] in ('Cade Cunningham', 'Desmond Bane') else None,
                          outcome_status='user_reported_loss' if leg['player'] in ('Cade Cunningham', 'Desmond Bane') else 'live_not_final')
            incident.append(result)
        else:
            selected.append(result)
    return dict(asof_features='strictly before 2026-11-02 UTC date; Nov 2 outcomes excluded',
                selected=selected, incident=incident, outcome_note='User reported Cade=4 and Bane=4; Yaxel=2+ was live, not a final grade.')


if __name__ == '__main__':
    run()
