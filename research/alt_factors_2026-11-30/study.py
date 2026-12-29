#!/usr/bin/env python3
"""Frozen, paper-only NBA alt-factor study. See IMPLEMENTATION.md."""
import json
import sqlite3
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import ndtr

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/alt_factors_2026-11-30'
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
from models.nba_situ.geo import CITY, HOME, miles

REPS = 2000
rng = np.random.default_rng(20261130)
FACTORS = ['pace', 'pull', 'q4_lead_starter_min', 'rot10', 'top8share', 'bench_share']
SCHEDULE = ['b2b', 'rest_days', 'three_in_four', 'travel_miles', 'tz_shift', 'altitude_visitor', 'altitude_second_night']


def ci(x):
    v = np.asarray(x, dtype=float)
    v = v[np.isfinite(v)]
    return [float(a) for a in np.quantile(v, [0.025, 0.975])] if len(v) else [None, None]


def fit(x, y):
    return np.linalg.lstsq(x, y, rcond=None)[0]


def reg_effect(y, base, increment):
    x = np.column_stack([np.ones(len(y)), base, increment])
    return float(fit(x, y)[-1])


def boot_effect(y, base, increment, draws):
    return ci([reg_effect(y[d], base[d], increment[d]) for d in draws])


def ew_prior(df, col, halflife):
    return df.groupby('team', sort=False)[col].transform(lambda s: s.shift().ewm(halflife=halflife, adjust=True, min_periods=1).mean())


def expanding_prior(df, col):
    return df.groupby('team', sort=False)[col].transform(lambda s: s.shift().expanding(min_periods=1).mean())


def paired(df):
    df = df[df.neutral.eq(0)].copy()
    a = df[df.home.eq(1)].copy()
    b = df[df.home.eq(0)].copy()
    cols = ['gid', 'team', 'opp', 'date', 'season', 'pts', 'opp_pts', 'rating_for', 'rating_against', 'n_prior'] + FACTORS + ['garbage_game_prior', 'blowout_game_prior'] + SCHEDULE
    a = a[cols].add_prefix('h_')
    b = b[cols].add_prefix('a_')
    d = a.merge(b, left_on='h_gid', right_on='a_gid', validate='one_to_one')
    d = d[(d.h_team == d.a_opp) & (d.a_team == d.h_opp)].copy()
    d['gid'] = d.h_gid.astype(str)
    d['margin'] = d.h_pts - d.a_pts
    d['total'] = d.h_pts + d.a_pts
    d['rest_adv'] = d.h_rest_days.clip(upper=3) - d.a_rest_days.clip(upper=3)
    return d


def basis(d):
    return d[['h_rating_for', 'h_rating_against', 'a_rating_for', 'a_rating_against']].to_numpy(float)


def columns(d, family, outcome, b0_margin, thresholds):
    result = {}
    sign = -1 if outcome == 'margin' else 1
    if family == 'F1':
        for f in FACTORS:
            result[f] = d['h_' + f].to_numpy(float) + sign * d['a_' + f].to_numpy(float)
    if family == 'F2':
        for f in SCHEDULE:
            for side in ['h_', 'a_']:
                result[side + f] = d[side + f].to_numpy(float)
        result['rest_adv'] = d.rest_adv.to_numpy(float)
    if family == 'F3':
        for f in ['garbage_game_prior', 'blowout_game_prior']:
            result[f] = d['h_' + f].to_numpy(float) + sign * d['a_' + f].to_numpy(float)
        result['risk'] = np.abs(b0_margin)
    if family == 'F4':
        hb = d.h_b2b.to_numpy(float)
        ab = d.a_b2b.to_numpy(float)
        hp = (d.h_pace.to_numpy(float) > thresholds['pace']).astype(float)
        ap = (d.a_pace.to_numpy(float) > thresholds['pace']).astype(float)
        ht = (d.h_rot10.to_numpy(float) < thresholds['rotation']).astype(float)
        at = (d.a_rot10.to_numpy(float) < thresholds['rotation']).astype(float)
        altitude = d.a_altitude_visitor.to_numpy(float)
        travel = d.a_travel_miles.to_numpy(float)
        leader = np.where(b0_margin >= 0, d.h_pull.to_numpy(float), d.a_pull.to_numpy(float))
        risk = np.abs(b0_margin)
        result.update(rest=hb - ab, pace=hp - ap, rest_pace=hb * hp - ab * ap,
                      altitude=altitude, travel=travel, altitude_travel=altitude * travel,
                      favorite=risk, leader_pull=leader, favorite_pull=risk * leader,
                      thin=ht - at, rest_thin=hb * ht - ab * at)
    return pd.DataFrame(result, index=d.index)


def design(base, extra, mu, sd):
    return np.column_stack([np.ones(len(base)), base, (extra - mu) / sd])


def score_sample(d, predictions, training_scales):
    res = {}
    n = len(d)
    draws = rng.integers(0, n, size=(REPS, n))
    for family in ['F1', 'F2', 'F3', 'F4']:
        p = predictions[family]
        pair_gain = []
        sub = {}
        for outcome in ['margin', 'total']:
            y = d[outcome].to_numpy(float)
            base = predictions['B0'][outcome]
            pred = p[outcome]
            delta = ((y - base) ** 2 - (y - pred) ** 2) / (2 * training_scales[outcome] ** 2)
            pair_gain.append(delta)
            rmse_draw = np.sqrt(np.mean((y[draws] - base[draws]) ** 2, axis=1)) - np.sqrt(np.mean((y[draws] - pred[draws]) ** 2, axis=1))
            incr = pred - base
            sub[outcome] = {'effect': reg_effect(y, base, incr), 'effect_ci': boot_effect(y, base, incr, draws),
                            'rmse_gain': float(np.sqrt(np.mean((y - base) ** 2)) - np.sqrt(np.mean((y - pred) ** 2))),
                            'rmse_ci': ci(rmse_draw)}
        gain = np.mean(pair_gain, axis=0)
        dist = gain[draws].mean(axis=1)
        sub['joint'] = {'logscore_gain': float(gain.mean()), 'ci': ci(dist),
                        'p_boot': float(min(1, 2 * min((np.sum(dist <= 0) + 1) / (REPS + 1), (np.sum(dist >= 0) + 1) / (REPS + 1))))}
        res[family] = sub
    return res


def schedule_holdout():
    events = {}
    for path in sorted((ROOT / 'data/raw/nba_v2/scoreboard').glob('2026-*.json')):
        if path.stem < '2026-10-20' or path.stem > '2026-12-01':
            continue
        for event in json.loads(path.read_text()).get('events', []):
            if event.get('season', {}).get('type') != 2:
                continue
            comps = event.get('competitions', [])
            if not comps:
                continue
            c = comps[0]
            competitors = c.get('competitors', [])
            if len(competitors) != 2:
                continue
            sides = {x.get('homeAway'): x.get('team', {}).get('abbreviation') for x in competitors}
            if sides.get('home') not in HOME or sides.get('away') not in HOME:
                continue
            tip = pd.Timestamp(event['date'])
            city = (c.get('venue') or {}).get('address', {}).get('city')
            city = city if city in CITY else HOME[sides['home']]
            events[str(event['id'])] = {'gid': str(event['id']), 'tip': tip, 'date': tip.tz_convert('America/New_York').date(),
                                         'date_pt': str(tip.tz_convert('America/Los_Angeles').date()), 'home_team': sides['home'], 'away_team': sides['away'],
                                         'city': city, 'neutral': bool(c.get('neutralSite'))}
    hist = {}
    rows = []
    for e in sorted(events.values(), key=lambda x: (x['tip'], x['gid'])):
        d = e['date']
        for side, team in [('h', e['home_team']), ('a', e['away_team'])]:
            previous = hist.get(team, [])
            prior = [v for v in previous if v['date'] < d]
            prev = prior[-1] if prior else None
            rest = (d - prev['date']).days - 1 if prev else np.nan
            city = e['city']
            row = {'gid': e['gid'], 'side': side, 'rest_days': rest, 'b2b': int(rest == 0),
                   'three_in_four': int(sum((d - v['date']).days <= 3 for v in prior) >= 2),
                   'travel_miles': miles(prev['city'], city) if prev else np.nan,
                   'tz_shift': CITY[city][2] - CITY[prev['city']][2] if prev else np.nan,
                   'altitude_visitor': int(city in ['Denver', 'Salt Lake City', 'Mexico City'] and (side == 'a' or e['neutral'])),
                   'altitude_second_night': int(rest == 0 and prev is not None and prev['city'] in ['Denver', 'Salt Lake City'] and prev['city'] != city)}
            rows.append(row)
            hist.setdefault(team, []).append(e)
    schedule = pd.DataFrame(rows)
    h = schedule[schedule.side.eq('h')].drop(columns='side').add_prefix('h_')
    a = schedule[schedule.side.eq('a')].drop(columns='side').add_prefix('a_')
    d = pd.DataFrame(events.values()).merge(h, left_on='gid', right_on='h_gid').merge(a, left_on='gid', right_on='a_gid')
    d['rest_adv'] = d.h_rest_days.clip(upper=3) - d.a_rest_days.clip(upper=3)
    return d


def get_rungs(scored):
    conn = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True)
    query = '''SELECT p.id, p.leg_key, p.event_id, p.market, p.selection, p.line, p.venue_implied, p.shown_at,
               COALESCE(p.start_utc, e.start_utc) AS start_utc
               FROM pick_log p LEFT JOIN events e ON e.event_id = p.event_id
               WHERE p.league = 'nba' AND p.venue = 'Kalshi' AND p.market IN ('SPREAD', 'TOTAL')
               AND julianday(p.shown_at) <= julianday(COALESCE(p.start_utc, e.start_utc)) - 15.0 / 1440.0'''
    d = pd.read_sql_query(query, conn)
    conn.close()
    d['shown_at'] = pd.to_datetime(d.shown_at, utc=True)
    d = d.sort_values(['shown_at', 'id']).drop_duplicates('leg_key', keep='last')
    d = d[(d.venue_implied > 0.03) & (d.venue_implied < 0.97)]
    d = d.merge(scored, left_on='event_id', right_on='gid', how='inner', validate='many_to_one')
    d = d[d.selection.isin(['home', 'away', 'over', 'under'])].copy()
    spread = d.market.eq('SPREAD')
    home = d.selection.eq('home')
    over = d.selection.eq('over')
    condition = np.where(spread, np.where(home, d.margin + d.line, -d.margin + d.line), np.where(over, d.total - d.line, d.line - d.total))
    d = d[condition != 0].copy()
    condition = condition[condition != 0]
    d['hit'] = (condition > 0).astype(int)
    return d


def market_score(rungs, scales):
    d = rungs.copy()
    spread = d.market.eq('SPREAD').to_numpy()
    home = d.selection.eq('home').to_numpy()
    over = d.selection.eq('over').to_numpy()
    line = d.line.to_numpy(float)
    def probs(name):
        m = d[name + '_margin'].to_numpy(float)
        t = d[name + '_total'].to_numpy(float)
        pm = ndtr((m + line) / scales[name]['margin'])
        pa = ndtr((-m + line) / scales[name]['margin'])
        pt = ndtr((t - line) / scales[name]['total'])
        return np.clip(np.where(spread, np.where(home, pm, pa), np.where(over, pt, 1 - pt)), 0.001, 0.999)
    d['prob'] = probs('F2')
    d['b0_prob'] = probs('B0')
    y = d.hit.to_numpy(float)
    ask = d.venue_implied.to_numpy(float)
    p = d.prob.to_numpy(float)
    q = d.b0_prob.to_numpy(float)
    game_codes, games = pd.factorize(d.gid, sort=True)
    groups = len(games)
    sizes = np.bincount(game_codes)
    def sums(v):
        return np.bincount(game_codes, weights=v, minlength=groups)
    ba = (y - ask) ** 2
    bm = (y - p) ** 2
    la = -(y * np.log(ask) + (1 - y) * np.log1p(-ask))
    lm = -(y * np.log(p) + (1 - y) * np.log1p(-p))
    inc = p - q
    std = inc.std()
    z = (inc - inc.mean()) / std if std > 0 else np.zeros(len(inc))
    resid = y - ask
    cols = np.vstack([sizes, sums(ba - bm), sums(la - lm), sums(resid), sums(z), sums(resid * z), sums(z * z)]).T
    def aggregate(arr):
        n, bg, lg, rr, zz, rz, z2 = arr
        denominator = z2 - zz * zz / n
        return np.array([bg / n, lg / n, rr / n, (rz - rr * zz / n) / denominator if denominator > 1e-12 else np.nan])
    total = cols.sum(axis=0)
    all_stats = aggregate(total)
    draws = rng.integers(0, groups, size=(REPS, groups))
    sims = np.array([aggregate(cols[take].sum(axis=0)) for take in draws])
    high = ask >= 0.75
    return {'n_ask': int(len(d)), 'games': groups, 'effective_n_kish': float(len(d) ** 2 / np.sum(sizes ** 2)),
            'brier_model': float(bm.mean()), 'brier_ask': float(ba.mean()), 'logloss_model': float(lm.mean()), 'logloss_ask': float(la.mean()),
            'brier_gain': float(all_stats[0]), 'brier_gain_ci': ci(sims[:, 0]), 'logloss_gain': float(all_stats[1]), 'logloss_gain_ci': ci(sims[:, 1]),
            'p_brier': float(min(1, 2 * min((np.sum(sims[:, 0] <= 0) + 1) / (REPS + 1), (np.sum(sims[:, 0] >= 0) + 1) / (REPS + 1)))),
            'hit_minus_ask': float(all_stats[2]), 'hit_minus_ask_ci': ci(sims[:, 2]), 'residual_slope': float(all_stats[3]), 'residual_ci': ci(sims[:, 3]),
            'high_band': {'n': int(high.sum()), 'games': int(d.loc[high, 'gid'].nunique()), 'hit': float(y[high].mean()) if high.any() else None,
                          'mean_ask': float(ask[high].mean()) if high.any() else None, 'hit_minus_ask': float((y[high] - ask[high]).mean()) if high.any() else None}}, d


def main():
    df = pd.read_pickle(ROOT / 'data/nba_factors/team_games.pkl')
    df = df[(df.season.isin([2023, 2024, 2025])) & df.date.notna()].copy()
    df = df.sort_values(['team', 'date', 'gid']).reset_index(drop=True)
    df['n_prior'] = df.groupby('team').cumcount()
    for source, target, half in [('pts', 'rating_for', 20), ('opp_pts', 'rating_against', 20), ('pace', 'pace', 15),
                                 ('rot10', 'rot10', 10), ('top8share', 'top8share', 10), ('bench_share', 'bench_share', 15),
                                 ('garbage_game', 'garbage_game_prior', 30), ('blowout_game', 'blowout_game_prior', 30)]:
        df[target] = ew_prior(df, source, half)
    close = expanding_prior(df, 'q4_close_starter_min')
    df['q4_lead_starter_min'] = expanding_prior(df, 'q4_lead_starter_min')
    df['pull'] = close - df.q4_lead_starter_min
    # All predictors above are shifted; original same-game columns have not been used as predictors.
    train = paired(df)
    needs = ['margin', 'total', 'h_n_prior', 'a_n_prior', 'rest_adv'] + ['h_' + x for x in FACTORS + SCHEDULE + ['rating_for', 'rating_against', 'garbage_game_prior', 'blowout_game_prior']] + ['a_' + x for x in FACTORS + SCHEDULE + ['rating_for', 'rating_against', 'garbage_game_prior', 'blowout_game_prior']]
    train = train[(train.h_n_prior >= 10) & (train.a_n_prior >= 10)].dropna(subset=needs).reset_index(drop=True)
    assert len(train) > 100
    assert train.gid.is_unique
    thresholds = {'pace': float(pd.concat([train.h_pace, train.a_pace]).median()), 'rotation': float(pd.concat([train.h_rot10, train.a_rot10]).median())}
    bx = np.column_stack([np.ones(len(train)), basis(train)])
    coefficients = {}
    p_train = {'B0': {}}
    for outcome in ['margin', 'total']:
        coefficients[outcome] = fit(bx, train[outcome].to_numpy(float))
        p_train['B0'][outcome] = bx @ coefficients[outcome]
    scales = {'B0': {o: float(np.sqrt(np.mean((train[o] - p_train['B0'][o]) ** 2))) for o in ['margin', 'total']}}
    models = {}
    for family in ['F1', 'F2', 'F3', 'F4']:
        p_train[family] = {}
        scales[family] = {}
        models[family] = {}
        for outcome in ['margin', 'total']:
            x = columns(train, family, outcome, p_train['B0']['margin'], thresholds)
            mu = x.mean().to_numpy()
            sd = x.std(ddof=0).to_numpy().copy()
            sd[sd < 1e-12] = 1
            design_x = design(basis(train), x.to_numpy(float), mu, sd)
            coef = fit(design_x, train[outcome].to_numpy(float))
            pred = design_x @ coef
            p_train[family][outcome] = pred
            scales[family][outcome] = float(np.sqrt(np.mean((train[outcome] - pred) ** 2)))
            models[family][outcome] = {'columns': list(x.columns), 'mean': mu, 'sd': sd, 'coef': coef}
    # Scoring begins only after all training choices, coefficients, scales and thresholds are fixed.
    in_sample = score_sample(train, p_train, scales['B0'])
    team_final = {}
    for team, g in df.groupby('team'):
        team_final[team] = {'rating_for': float(g.pts.ewm(halflife=20, adjust=True).mean().iloc[-1]),
                            'rating_against': float(g.opp_pts.ewm(halflife=20, adjust=True).mean().iloc[-1])}
    hold = schedule_holdout()
    hold = hold[(hold.date_pt >= '2026-10-21') & ~hold.date_pt.isin(['2026-11-28', '2026-11-29']) & ~hold.neutral].copy()
    for side in ['h', 'a']:
        teamcol = 'home_team' if side == 'h' else 'away_team'
        for rating in ['rating_for', 'rating_against']:
            hold[side + '_' + rating] = hold[teamcol].map(lambda team: team_final.get(team, {}).get(rating, np.nan))
    hneeds = ['rest_adv'] + [side + '_' + x for side in ['h', 'a'] for x in SCHEDULE + ['rating_for', 'rating_against']]
    hold = hold.dropna(subset=hneeds).copy()
    # Outcomes are taken only from permitted primary dates, and never enter a fit.
    conn = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True)
    outcomes = pd.read_sql_query("""SELECT event_id, home_score, away_score FROM events WHERE league='nba' AND completed=1 AND home_score IS NOT NULL AND away_score IS NOT NULL AND (julianday(start_utc) < julianday('2026-11-28 08:00:00') OR julianday(start_utc) >= julianday('2026-11-30 08:00:00')) AND julianday(start_utc) >= julianday('2026-10-21 07:00:00')""", conn)
    conn.close()
    hold = hold.merge(outcomes, left_on='gid', right_on='event_id', validate='one_to_one')
    hold['margin'] = hold.home_score - hold.away_score
    hold['total'] = hold.home_score + hold.away_score
    assert hold.gid.is_unique
    assert not hold.date_pt.isin(['2026-11-28', '2026-11-29']).any()
    hx = np.column_stack([np.ones(len(hold)), basis(hold)])
    p_hold = {'B0': {o: hx @ coefficients[o] for o in ['margin', 'total']}}
    p_hold['F2'] = {}
    for outcome in ['margin', 'total']:
        model = models['F2'][outcome]
        x = columns(hold, 'F2', outcome, p_hold['B0']['margin'], thresholds)
        assert list(x.columns) == model['columns']
        p_hold['F2'][outcome] = design(basis(hold), x.to_numpy(float), model['mean'], model['sd']) @ model['coef']
        for name in ['B0', 'F2']:
            hold[name + '_' + outcome] = p_hold[name][outcome]
    # score_sample expects all family keys; only F2 results are used here.
    for family in ['F1', 'F3', 'F4']:
        p_hold[family] = p_hold['B0']
    out_sample = score_sample(hold, p_hold, scales['B0'])['F2']
    result = {'seed': 20261130, 'bootstrap_replicates': REPS, 'thresholds_train': thresholds, 'train_games': len(train),
              'train_dates': [str(train.h_date.min()), str(train.h_date.max())], 'holdout_games': len(hold),
              'holdout_dates': [str(hold.date_pt.min()), str(hold.date_pt.max())], 'scales_train': scales,
              'in_sample': in_sample, 'oos': {'F2': out_sample}, 'market': None}
    lower, upper = out_sample['joint']['ci']
    if lower > 0 or upper < 0:
        rungs = get_rungs(hold)
        if len(rungs):
            result['market'], rungs = market_score(rungs, scales)
            rungs.to_parquet(OUT / 'rungs_scored.parquet', index=False)
        else:
            result['market'] = {'n_ask': 0}
    hold.to_parquet(OUT / 'games_scored.parquet', index=False)
    train_output = train[['gid', 'h_date', 'h_team', 'a_team', 'margin', 'total']].copy()
    for name in ['B0', 'F1', 'F2', 'F3', 'F4']:
        for outcome in ['margin', 'total']:
            train_output[name + '_' + outcome] = p_train[name][outcome]
    train_output.to_parquet(OUT / 'training_games.parquet', index=False)
    def serial(obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, np.generic):
            return obj.item()
        raise TypeError(type(obj).__name__)
    frozen = {'thresholds': thresholds, 'b0_coefficients': coefficients, 'scales': scales, 'family_models': models, 'team_final_ratings': team_final}
    (OUT / 'fitted_models.json').write_text(json.dumps(frozen, default=serial, **{'indent': 2}))
    (OUT / 'results.json').write_text(json.dumps(result, default=serial, **{'indent': 2}))
    print(json.dumps(result, default=serial, **{'indent': 2}))


if __name__ == '__main__':
    main()
