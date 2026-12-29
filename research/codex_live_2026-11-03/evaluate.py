"""Reproducible chronological NBA live-state evaluation; never places orders."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
import argparse
from collections import Counter, defaultdict
import datetime as dt
import gzip
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

import joblib
import numpy as np
import pandas as pd
from scipy.stats import nbinom, norm, poisson

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
sys.path.insert(0, str(REPO))
from research.live_snipe.state_model import (BASE_RATES, RULE_ID, STATS, VERSION, StateModel,
                                           labels, replay, roster)

CUTOFFS = [12., 24., 30., 36., 40., 44., 46., 47.]
RUNGS = {'pts': [10, 15, 20, 25, 30, 35, 40], 'reb': [4, 6, 8, 10, 12, 15],
         'ast': [4, 6, 8, 10, 12], 'tpm': [1, 2, 3, 4, 5]}


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+'\n')


def split(date):
    if date >= '2026-10':
        return 'nov2_forensic'
    return 'train' if date < '2026-01-15' else 'calibration' if date < '2026-03-01' else 'test'


def slate_date(date):
    return dt.datetime.fromisoformat(date.replace('Z', '+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()


def extract():
    manifest = json.loads((ROOT/'history_manifest.json').read_text())
    history, pending, states, quality = defaultdict(list), [], [], Counter()
    last_day = None
    for n, source in enumerate(manifest['games']):
        if not source['completed'] or source['plays'] < 100:
            quality['missing_or_incomplete_games'] += 1
            continue
        # NBA evening slates cross UTC midnight. Freeze priors for the ENTIRE
        # Pacific-date slate, so an overlapping early game cannot leak its final.
        day = slate_date(source['date'])
        if day != last_day:
            # No same-day final can contaminate another game's pregame prior.
            for aid, row in pending:
                history[aid].append(row)
            pending, last_day = [], day
        priors = {}
        for aid, rows in history.items():
            recent = rows[-12:]
            mins = sum(r['minutes'] for r in recent)
            priors[aid] = dict(rates=((np.array([sum(r[s] for r in recent) for s in STATS])+120*BASE_RATES)/(mins+120)).tolist(),
                               minutes=mins/len(recent), games=len(recent))
        with gzip.open(ROOT/source['path'], 'rt') as stream:
            data = json.load(stream)
        lab = labels(data)
        try:
            snapshots = replay(data, CUTOFFS+[47.999], priors)
        except (KeyError, ValueError, StopIteration) as exc:
            quality['unparseable_games'] += 1
            continue
        final_replay = snapshots.pop()
        comp = data['header']['competitions'][0]
        final_scores = {str(t['id']): int(t['score']) for t in comp['competitors']}
        final_period = max(p['period']['number'] for p in data['plays'])
        quality['games'] += 1
        quality['overtime_games'] += final_period > 4
        usable = set()
        for aid, row in final_replay['players'].items():
            if aid not in lab:
                continue
            good_counts = all(row[s] <= lab[aid][s] for s in STATS)
            good_minutes = final_period > 4 or abs(row['minutes']-lab[aid]['minutes']) <= 1.1
            quality['validated_players'] += 1
            quality['minutes_mismatch_players'] += not good_minutes
            quality['counts_exceed_final_players'] += not good_counts
            if good_counts and good_minutes:
                usable.add(aid)
        for state in snapshots:
            state['slate_date'] = slate_date(state['date'])
            state['split'] = split(state['slate_date'])
            state['future_score'] = [final_scores[state['home']]-state['scores'][state['home']],
                                     final_scores[state['away']]-state['scores'][state['away']]]
            if min(state['future_score']) < 0:
                quality['score_correction_states_excluded'] += 1
                continue
            for aid, row in state['players'].items():
                row['usable_label'] = aid in usable and all(row[s] <= lab[aid][s] for s in STATS)
                if row['usable_label']:
                    row['future_minutes'] = max(0., lab[aid]['minutes']-row['minutes'])
                    row['final_stats'] = {s: lab[aid][s] for s in STATS}
            states.append(state)
        for aid, row in lab.items():
            if row['minutes'] > 0:
                pending.append((aid, row))
        if n % 200 == 0:
            print('extracted', n, flush=True)
    with gzip.open(ROOT/'states.jsonl.gz', 'wt') as stream:
        for state in states:
            stream.write(json.dumps(state, separators=(',', ':'))+'\n')
    dump(ROOT/'replay_quality.json', dict(quality))
    return states


def player_rows(states):
    result = []
    for state in states:
        if not state['lineup_valid']:
            continue
        for aid, player in state['players'].items():
            if not player.get('usable_label'):
                continue
            result.append(dict(player, game=state['event'], split=state['split'], elapsed=state['elapsed'],
                               margin=state['margin'], lineup_valid=state['lineup_valid'], date=state['date'], slate_date=state['slate_date']))
    return result


def game_records(model, states):
    draws = model.game_draws(states)
    records = []
    for state, future in zip(states, draws):
        h, a = state['scores'][state['home']], state['scores'][state['away']]
        final_home, final_away = h+future[:, 0], a+future[:, 1]
        real_home, real_away = h+state['future_score'][0], a+state['future_score'][1]
        base = dict(game=state['event'], split=state['split'], date=state['date'], slate_date=state['slate_date'], elapsed=state['elapsed'],
                    remaining=state['remaining'], margin=state['margin'], player='',
                    fouls=0, on_floor=False, starter=False, prior_games=0,
                    team_starters=0, lineup_valid=state['lineup_valid'])
        for sign in (1, -1):
            delta = sign*(final_home-final_away)
            real_delta = sign*(real_home-real_away)
            old = norm.cdf((sign*state['margin']+sign*state['remaining']/48)/(1.75*np.sqrt(state['remaining'])))
            records.append(dict(base, family='win', threshold=1, side=sign,
                                raw_p=float((delta > 0).mean()+.5*(delta == 0).mean()),
                                old_p=float(old), hit=int(real_delta > 0)))
        for family, current, future_total, actual, rungs in (
            ('total', h+a, final_home+final_away, real_home+real_away, range(160, 311, 10)),
            ('team_total', h, final_home, real_home, range(70, 161, 5)),
            ('team_total', a, final_away, real_away, range(70, 161, 5))):
            for threshold in rungs:
                if current >= threshold:
                    continue
                raw = float((future_total >= threshold).mean())
                old_mean = current+current/state['elapsed']*.97*state['remaining']
                old_sd = (1.9 if family == 'total' else 1.9/np.sqrt(2))*np.sqrt(state['remaining'])
                records.append(dict(base, family=family, threshold=threshold, side=0,
                                    raw_p=raw, old_p=float(norm.sf((threshold-.5-old_mean)/old_sd)),
                                    hit=int(actual >= threshold)))
    return records


def prop_records(model, players):
    records, minute_metrics = [], []
    for offset in range(0, len(players), 512):
        batch = players[offset:offset+512]
        draws = model.minute_draws(batch)
        for row, minutes in zip(batch, draws):
            minute_metrics.append(dict(game=row['game'], remaining=row['remaining'], starter=row['starter'],
                                       margin=row['margin'], on_floor=row['on_floor'],
                                       predicted=float(minutes.mean()), actual=row['future_minutes'],
                                       zero_probability=float((minutes <= .5).mean())))
            base = {k: row[k] for k in ('game', 'split', 'date', 'slate_date', 'elapsed', 'remaining', 'margin', 'fouls',
                                       'on_floor', 'starter', 'prior_games', 'team_starters', 'lineup_valid')}
            base.update(player=row['aid'])
            for stat_index, stat in enumerate(STATS):
                thresholds = [t for t in RUNGS[stat] if t > row[stat]]
                if not thresholds:
                    continue
                needs = np.array(thresholds)-row[stat]
                rate = row['rates'][stat_index]
                shape = max(.3, rate*(row['minutes']+16))
                mu = minutes*rate
                raw = nbinom.sf(needs[:, None]-1, shape, shape/(shape+mu)[None, :]).mean(axis=1)
                if row['fouls'] >= 6:
                    raw[:] = 0
                # Reproduce old algorithm's rate/share projection for comparison.
                blow = .35 if (row['elapsed'] >= 36 and abs(row['margin']) >= 15) or (row['elapsed'] >= 24 and abs(row['margin']) >= 22) else 1.
                old_remaining = row['remaining']*min(1., row['minutes']/row['elapsed'])*blow*.9
                w = min(1., row['minutes']/24)
                old_rate = w*row[stat]/max(row['minutes'], 4)+(1-w)*[.45, .18, .12, .06][stat_index]
                old_mu = old_remaining*old_rate
                old = poisson.sf(np.ceil(needs/2)-1, old_mu/2) if stat == 'pts' else poisson.sf(needs-1, old_mu)
                for threshold, need, p, op in zip(thresholds, needs, raw, old):
                    records.append(dict(base, family=stat, threshold=threshold, need=int(need), side=0,
                                        raw_p=float(p), old_p=float(op), hit=int(row['final_stats'][stat] >= threshold)))
        if offset and offset % 10240 == 0:
            print('props scored', offset, '/', len(players), flush=True)
    return records, minute_metrics


BUCKETS = [(0., .8), (.8, .85), (.85, .90), (.90, .92), (.92, .95), (.95, .97), (.97, 1.000001)]


def interval(frame, column='p', bootstrap=600):
    if frame.empty:
        return dict(rows=0, games=0, mean_p=None, hit_rate=None, lower95=None, upper95=None, brier=None)
    groups = frame.assign(error=(frame[column]-frame.hit)**2).groupby('game').agg(
        probability=(column, 'mean'), hit=('hit', 'mean'), brier=('error', 'mean'))
    rng = np.random.default_rng(718)
    values = groups.hit.to_numpy()
    rates = values[rng.integers(0, len(values), size=(bootstrap, len(values)))].mean(axis=1)
    return dict(rows=len(frame), games=len(groups), mean_p=float(groups.probability.mean()),
                hit_rate=float(groups.hit.mean()), lower95=float(np.quantile(rates, .025)),
                upper95=float(np.quantile(rates, .975)), brier=float(groups.brier.mean()))


def reliability(df):
    results = []
    for family in sorted(df.family.unique()):
        for col in ('old_p', 'raw_p', 'p'):
            for lo, hi in BUCKETS:
                frame = df[(df.family == family) & (df[col] >= lo) & (df[col] < hi)]
                results.append(dict(family=family, forecast=col, bucket=f'{lo:.0%}-{min(hi,1):.0%}',
                                    **interval(frame, col)))
    return results


def safe_candidates(df):
    # Fixed policy, chosen before viewing sealed March/April test outcomes.
    base = df[(df.p >= .92) & (df.p <= .97)]
    game_ok = (base.family == 'win') & (base.remaining <= 12)
    total_ok = base.family.isin(['total', 'team_total']) & (base.margin.abs() < 15) & (base.remaining <= 12)
    prop_ok = base.family.isin(STATS) & (base.margin.abs() < 15) & base.on_floor & base.starter & (base.fouls < 4) & (base.prior_games >= 5) & (base.team_starters >= 3) & base.lineup_valid & (base.need <= 2) & (base.remaining >= 4)
    selected = base[game_ok | total_ok | prop_ok]
    # One first qualifying leg per family per game: no repeated-snapshot counts.
    return selected.sort_values(['elapsed', 'threshold', 'player'], kind='stable').drop_duplicates(['game', 'family'])


def wilson_lower(hits, n):
    if not n:
        return 0.
    z, p = 1.96, hits/n
    return float((p+z*z/(2*n)-z*np.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--extract', action='store_true')
    args = parser.parse_args()
    if args.extract or not (ROOT/'states.jsonl.gz').exists():
        states = extract()
    else:
        with gzip.open(ROOT/'states.jsonl.gz', 'rt') as stream:
            states = [json.loads(s) for s in stream]
    partitions = {key: [s for s in states if s['split'] == key] for key in ('train', 'calibration', 'test', 'nov2_forensic')}
    players = {key: player_rows(rows) for key, rows in partitions.items()}
    print('partitions', {k: (len({r['event'] for r in v}), len(v), len(players[k])) for k, v in partitions.items()}, flush=True)
    model = StateModel().fit(partitions['train'], players['train'])
    print('fitted', flush=True)
    cal_games = game_records(model, partitions['calibration'])
    cal_props, _ = prop_records(model, players['calibration'])
    calibration = cal_games+cal_props
    # Every calibration game/family gets total weight one.
    sizes = Counter((r['game'], r['family']) for r in calibration)
    for r in calibration:
        r['weight'] = 1/sizes[r['game'], r['family']]
    # Isotonic fitting and policy certification use disjoint calendar windows.
    # March/April remains sealed final test; no threshold is tuned to its hits.
    model.fit_calibration([r for r in calibration if r['slate_date'] < '2026-02-08'])
    joblib.dump(model, ROOT/'model.joblib', compress=3)
    outputs, safe, summaries = {}, {}, {}
    for partition in ('calibration', 'test'):
        if partition == 'calibration':
            records = calibration
            minute_metrics = []
        else:
            records = game_records(model, partitions[partition])
            prop, minute_metrics = prop_records(model, players[partition])
            records += prop
        frame = pd.DataFrame(records)
        frame['p'] = np.nan
        for family in frame.family.unique():
            mask = frame.family == family
            frame.loc[mask, 'p'] = model.calibrate(family, frame.loc[mask, 'raw_p'])
        frame.to_csv(ROOT/(partition+'_predictions.csv.gz'), index=False, compression='gzip')
        pd.DataFrame(reliability(frame)).to_csv(ROOT/(partition+'_reliability.csv'), index=False)
        chosen = safe_candidates(frame)
        chosen.to_csv(ROOT/(partition+'_safe_legs.csv'), index=False)
        safe[partition] = chosen
        summaries[partition] = {}
        for family in sorted(frame.family.unique()):
            summaries[partition][family] = dict(all=interval(frame[frame.family == family]),
                                                safe=interval(chosen[chosen.family == family]))
        outputs[partition] = dict(games=len({s['event'] for s in partitions[partition]}),
                                  states=len(partitions[partition]), prop_states=len(players[partition]),
                                  first_date=min(s['date'] for s in partitions[partition]),
                                  last_date=max(s['date'] for s in partitions[partition]))
        if minute_metrics:
            md = pd.DataFrame(minute_metrics)
            md.to_csv(ROOT/'test_minutes.csv.gz', index=False, compression='gzip')
            groups = {}
            for name, mask in [('all', md.remaining > 0), ('close_starter', md.starter & (md.margin.abs() < 10) & (md.remaining <= 12)),
                               ('blowout_starter_benched', md.starter & ~md.on_floor & (md.margin.abs() >= 20) & (md.remaining <= 6))]:
                group = md[mask]
                groups[name] = dict(n=len(group), predicted_minutes=float(group.predicted.mean()), actual_minutes=float(group.actual.mean()),
                                    mae=float((group.predicted-group.actual).abs().mean()), zero_actual=float((group.actual <= .5).mean()),
                                    zero_predicted=float(group.zero_probability.mean()))
            dump(ROOT/'minutes_summary.json', groups)
        print('evaluated', partition, len(frame), 'records', flush=True)
    policy = {}
    for family in summaries['calibration']:
        chosen = safe['calibration'][(safe['calibration'].family == family) &
                                     (safe['calibration'].slate_date >= '2026-02-08')]
        lower = wilson_lower(int(chosen.hit.sum()), len(chosen))
        policy[family] = dict(model_version=VERSION, rule_id=RULE_ID, live_quote_validated=False,
                              status='certified' if lower >= .92 and len(chosen) >= 100 else 'unproven',
                              games=len(chosen), hits=int(chosen.hit.sum()), lower95=lower,
                              scope='historical fixed first-leg rule only; no synchronized current-season live quote validation')
    dump(ROOT/'evidence_policy.json', policy)
    dump(ROOT/'summary.json', dict(version=VERSION, train=dict(games=len({s['event'] for s in partitions['train']}),
         states=len(partitions['train']), prop_states=len(players['train'])), partitions=outputs, metrics=summaries,
         policy=policy, authorization='offline research only', accepted=False, order_ready=False))


if __name__ == '__main__':
    main()
