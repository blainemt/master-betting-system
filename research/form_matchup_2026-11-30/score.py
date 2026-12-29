"""Score the two frozen, separately multiplicity-controlled families."""
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit, ndtr

from fit_betas import HERE, PROP, TEAM, paired_teams

ROOT = HERE.parents[1]
BOOT = 2000
MAP = {'WSH': 'WAS', 'NY': 'NYK', 'GS': 'GSW', 'NO': 'NOP', 'SA': 'SAS',
       'UTAH': 'UTA', 'TB': 'TBL', 'NJ': 'NJD', 'SJ': 'SJS', 'LAK': 'LA',
       'ARZ': 'ARI', 'LAR': 'LA', 'JAX': 'JAC'}
MARKETS = {'player_points': 'points', 'player_rebounds': 'rebounds',
           'player_assists': 'assists', 'player_threes': 'threes',
           'player_points_rebounds_assists': 'pra'}


def definition_mismatch(pool, key):
    # The existing panels use shot counts as hockey pace and use shots/plays
    # as team-form weights, whereas the locked team weighting calls for
    # possessions or minutes. A frozen fit cannot be repaired after scoring.
    return (pool == 'P2' and key == 'M-PACE') or pool == 'P5' or (pool == 'P6' and key.startswith('TF-MW-'))


def norm(value):
    value = unicodedata.normalize('NFKD', str(value)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]', '', value)


def name_key(value):
    value = unicodedata.normalize('NFKD', str(value)).encode('ascii', 'ignore').decode().lower()
    parts = re.findall(r'[a-z]+', value)
    parts = [x for x in parts if x not in ('jr', 'sr', 'ii', 'iii', 'iv')]
    return parts[0][0] + parts[-1] if len(parts) >= 2 else ''


def team(value):
    value = str(value).upper()
    return MAP.get(value, value)


def read_features():
    sk = pd.read_parquet(HERE / 'skater_holdout_panel.parquet').rename(columns={'name': 'player'})
    nf = pd.read_parquet(HERE / 'nfl_holdout_panel.parquet').rename(columns={'game_id': 'gid'})
    nf['sport'] = 'nfl'
    props = pd.concat([sk, nf], ignore_index=True)
    props['name_key'] = props.player.map(name_key)
    props['join_key'] = props.date.astype(str) + '|' + props.sport + '|' + props.market + '|' + props.name_key
    unique = props[props.name_key.ne('') & ~props.join_key.duplicated(keep=False)].copy()
    teams = paired_teams(pd.read_parquet(HERE / 'team_holdout_panel.parquet'))
    teams['pair_key'] = (teams.date.astype(str) + '|' + teams.sport + '|' +
                         teams.home_team.map(team) + '|' + teams.away_team.map(team) + '|' + teams.market)
    assert not teams.pair_key.duplicated().any()
    return props, unique, teams


def make_quotes(unique, teams, frozen):
    legs = pd.read_parquet(ROOT / 'research/mass_search/data/k_legs.parquet')
    legs = legs[(legs.day >= '2026-10-01') & (legs.day < '2026-11-28') &
                (legs.tts_h > 0) & legs.ask.between(0.05, 0.90)].copy()
    p = legs[legs.family.str.startswith('player') & legs.player.fillna('').ne('')].copy()
    p['market'] = [MARKETS.get(fam, fam) if league != 'nfl' else fam
                   for league, fam in zip(p.league, p.family)]
    p['join_key'] = p.day.astype(str) + '|' + p.league + '|' + p.market + '|' + p.player.map(name_key)
    p = p.merge(unique.drop(columns=['player', 'market', 'sport']), on='join_key', how='inner', validate='many_to_one')
    ticker_player = p.ticker.str.rsplit('-', n=2).str[-2]
    valid_team = [str(token).startswith(str(tm)) or str(token).startswith(team(tm))
                  or (str(tm) in ('TBL', 'NJD', 'SJS') and str(token).startswith({'TBL': 'TB', 'NJD': 'NJ', 'SJS': 'SJ'}[str(tm)]))
                  for token, tm in zip(ticker_player, p.team)]
    team_mismatch = int((~np.asarray(valid_team)).sum())
    p = p[np.asarray(valid_team)].copy()
    p['line'] = p.threshold - 0.5
    p['direction_sign'] = np.where(p.side == 'yes', 1.0, -1.0)
    p['predicted_y'] = np.where(p.side == 'yes', p.actual >= p.threshold, p.actual < p.threshold).astype(int)
    p['pool'] = p.league.map({'nba': 'P1', 'nhl': 'P2', 'nfl': 'P3'})
    p['model'] = p.model_p
    p['source'] = 'k_legs'
    p['mean'] = p.baseline_mean
    p['sigma'] = [frozen['pools'][pool]['residual_sd_by_market'][market]
                  for pool, market in zip(p.pool, p.market)]
    p['p_base'] = ndtr(p.direction_sign * (p['mean'] - p.line) / p.sigma)
    # A matched player must have the actual outcome consistent with the side.
    mismatches = p[p.predicted_y != p.y]
    mismatch = int(len(mismatches))
    print('Prop mismatches:', mismatches[['day', 'league', 'player', 'market', 'ticker', 'side', 'actual', 'threshold', 'y']].head(20).to_string(index=False), flush=True)

    r = pd.read_parquet(ROOT / 'research/grok_work/alt_ladder_2026-11-23/rungs_scored.parquet')
    r = r[(r.family == 'game') & (r.date >= '2026-10-01') & (r.date < '2026-11-28') &
          (r.mins_before > 0) & r.market.isin(['SPREAD', 'TOTAL'])].copy()
    r['target'] = r.market.str.lower().str.replace('spread', 'spread', regex=False)
    r['pair_key'] = (r.date.astype(str) + '|' + r.league + '|' + r.home_abbr.map(team) + '|' +
                     r.away_abbr.map(team) + '|' + r.target)
    r = r.merge(teams.drop(columns=['sport', 'date', 'market']), on='pair_key', how='inner', validate='many_to_one')
    r['pool'] = r.league.map({'nba': 'P4', 'nhl': 'P5', 'nfl': 'P6'})
    r['direction_sign'] = np.where(r.selection.isin(['away', 'under']), -1.0, 1.0)
    r['line_std'] = np.where(r.target == 'spread', -r.line, r.line * r.direction_sign)
    r['target_actual'] = r.actual * r.direction_sign
    r['target_mean'] = r.baseline_mean * r.direction_sign
    r['predicted_y'] = (r.target_actual > r.line_std).astype(int)
    print('Rung joined/mismatch/push:', len(r), int((r.predicted_y != r.y).sum()), int((r.target_actual == r.line_std).sum()), flush=True)
    r['sigma'] = [frozen['pools'][pool]['residual_sd_by_market'][market]
                  for pool, market in zip(r.pool, r.target)]
    r['p_base'] = ndtr((r.target_mean - r.line_std) / r.sigma)
    r['model'] = r.model_prob
    r['source'] = 'rungs'
    r['side_key'] = r.selection
    r['line_key'] = r.line
    r = r.sort_values('shown_at').drop_duplicates(['gid', 'target', 'line_key', 'side_key'], keep='last')

    # NFL k_legs use the ESPN event id; map it to the nflverse game identifier.
    sched = pd.read_csv(ROOT / 'data/raw/nfl_games.csv', usecols=['game_id', 'season', 'espn'])
    sched = sched[sched.season == 2026].dropna(subset=['espn'])
    sched['event_id'] = sched.espn.astype(str).str.replace(r'\.0$', '', regex=True)
    games = teams[(teams.sport == 'nfl')].copy()
    games['target'] = games.market
    game_legs = legs[(legs.league == 'nfl') & legs.family.isin(['SPREAD', 'TOTAL'])].copy()
    game_legs['event_id'] = game_legs.event_id.astype(str)
    game_legs = game_legs.merge(sched[['event_id', 'game_id']], on='event_id', how='inner', validate='many_to_one')
    game_legs['target'] = game_legs.family.str.lower()
    game_legs = game_legs.merge(games.drop(columns=['sport', 'date', 'market']), left_on=['game_id', 'target'],
                                right_on=['gid', 'target'], how='inner', validate='many_to_one')
    token = game_legs.ticker.str.rsplit('-', n=1).str[-1]
    game_legs['ticker_team'] = token.str.extract(r'^([A-Z]+)')[0].map(team)
    number = pd.to_numeric(token.str.extract(r'(\d+(?:\.\d+)?)$')[0], errors='coerce')
    game_legs['side_key'] = np.where(game_legs.target == 'total',
                                     np.where(game_legs.side == 'yes', 'over', 'under'),
                                     np.where(game_legs.ticker_team == game_legs.home_team.map(team), 'home',
                                              np.where(game_legs.ticker_team == game_legs.away_team.map(team), 'away', 'unknown')))
    # NO on a spread is the complementary opposite side at the opposite line.
    no_spread = (game_legs.target == 'spread') & (game_legs.side == 'no')
    game_legs.loc[no_spread, 'side_key'] = game_legs.loc[no_spread, 'side_key'].map({'home': 'away', 'away': 'home'})
    game_legs['line_key'] = np.where(game_legs.target == 'total', number - 0.5, -(number - 0.5))
    game_legs.loc[no_spread, 'line_key'] *= -1
    game_legs = game_legs[game_legs.side_key.isin(['home', 'away', 'over', 'under'])].copy()
    game_legs['direction_sign'] = np.where(game_legs.side_key.isin(['away', 'under']), -1.0, 1.0)
    game_legs['line_std'] = np.where(game_legs.target == 'spread', -game_legs.line_key,
                                     game_legs.line_key * game_legs.direction_sign)
    game_legs['target_actual'] = game_legs.actual * game_legs.direction_sign
    game_legs['target_mean'] = game_legs.baseline_mean * game_legs.direction_sign
    game_legs['predicted_y'] = (game_legs.target_actual > game_legs.line_std).astype(int)
    print('NFL legs joined/mismatch/push:', len(game_legs), int((game_legs.predicted_y != game_legs.y).sum()), int((game_legs.target_actual == game_legs.line_std).sum()), flush=True)
    game_legs['pool'] = 'P6'
    game_legs['sigma'] = game_legs.target.map(frozen['pools']['P6']['residual_sd_by_market'])
    game_legs['p_base'] = ndtr((game_legs.target_mean - game_legs.line_std) / game_legs.sigma)
    game_legs['model'] = game_legs.model_p
    game_legs['source'] = 'k_legs'
    game_legs['date'] = game_legs.day
    # Prefer the last rungs snapshot when both sources contain the same side.
    union = pd.concat([game_legs, r], ignore_index=True)
    union = union.drop_duplicates(['pool', 'gid', 'target', 'line_key', 'side_key'], keep='last')
    p['date'] = p.day
    combined = pd.concat([p, union], ignore_index=True)
    assert combined.date.between('2026-10-01', '2026-11-27').all()
    combined['p_base'] = combined.p_base.clip(0.001, 0.999)
    return combined, {'prop_team_mismatches_dropped': team_mismatch, 'prop_outcome_mismatches': mismatch,
                      'joined_rows_by_pool': combined.groupby('pool').size().to_dict(),
                      'joined_games_by_pool': combined.groupby('pool').gid.nunique().to_dict()}


def intervals(frame, metrics, seed, slope_pairs=()):
    work = pd.DataFrame({'gid': frame.gid.to_numpy()})
    for key, val in metrics.items():
        work[key] = np.asarray(val, dtype=float)
    work['count'] = 1.0
    for label, x, y in slope_pairs:
        work[label + '_x'] = x
        work[label + '_y'] = y
        work[label + '_xx'] = np.asarray(x) ** 2
        work[label + '_xy'] = np.asarray(x) * np.asarray(y)
    sums = work.groupby('gid', sort=True).sum()
    rng = np.random.default_rng(seed)
    selections = rng.integers(0, len(sums), size=(BOOT, len(sums)))
    totals = sums.to_numpy()[selections].sum(axis=1)
    names = {name: i for i, name in enumerate(sums.columns)}
    count = totals[:, names['count']]
    point = sums.sum()
    result = {}
    for key in metrics:
        draws = totals[:, names[key]] / count
        value = point[key] / point['count']
        low, high = np.quantile(draws, [0.05, 0.95])
        prob = min(1.0, 2 * min((1 + np.sum(draws <= 0)) / (BOOT + 1),
                                (1 + np.sum(draws >= 0)) / (BOOT + 1)))
        row_variance = work[key].var(ddof=0)
        boot_variance = np.var(draws, ddof=1)
        effective = min(len(work), row_variance / boot_variance) if boot_variance > 0 else np.nan
        result[key] = (float(value), float(low), float(high), float(prob), float(effective))
    for label, _, _ in slope_pairs:
        def calc(values):
            n = values[..., names['count']]
            sx, sy = values[..., names[label + '_x']], values[..., names[label + '_y']]
            xx, xy = values[..., names[label + '_xx']], values[..., names[label + '_xy']]
            return (xy - sx * sy / n) / (xx - sx * sx / n)
        draws = calc(totals)
        center = float(calc(sums.to_numpy().sum(axis=0)))
        result[label] = (center, *np.quantile(draws, [0.05, 0.95]).tolist())
    return result


def bh(frame):
    frame['bh'] = False
    for _, group in frame.groupby('pool'):
        # All locked tests remain in the denominator, including unavailable ones.
        ordered = group.p_value.fillna(1).sort_values()
        good = ordered <= 0.10 * np.arange(1, len(ordered) + 1) / len(ordered)
        if good.any():
            cutoff = ordered[good].iloc[-1]
            frame.loc[group.index, 'bh'] = group.p_value.le(cutoff)
    return frame


def score_official(props, teams, frozen):
    frames = {'P1': props[props.sport == 'nba'], 'P2': props[props.sport == 'nhl'],
              'P3': props[props.sport == 'nfl'], 'P4': teams[teams.sport == 'nba'],
              'P5': teams[teams.sport == 'nhl'], 'P6': teams[teams.sport == 'nfl']}
    output = []
    for pool, frame in frames.items():
        fit = frozen['pools'][pool]
        for key, entry in fit['coefficients'].items():
            part = frame.dropna(subset=[key, 'actual', 'baseline_mean']).copy()
            part['variance'] = part.market.map(fit['residual_sd_by_market']) ** 2
            part = part[np.isfinite(part[key]) & np.isfinite(part.variance) & (part.variance > 0)]
            row = {'pool': pool, 'coefficient': key, 'n_rows': len(part),
                   'n_games': part.gid.nunique(), 'n_days': part.date.nunique(),
                   'beta': entry['beta'], 'train_slope': entry['slope'],
                   'train_slope_ci_low': entry['slope_ci90'][0], 'train_slope_ci_high': entry['slope_ci90'][1],
                   'train_delta_ll': entry['delta_ll_per_row']}
            if len(part) and part.gid.nunique() >= 2:
                z = part[key].to_numpy()
                resid = (part.actual - part.baseline_mean).to_numpy()
                v = part.variance.to_numpy()
                delta = (resid ** 2 - (resid - entry['beta'] * z) ** 2) / (2 * v)
                calc = intervals(part, {'delta_ll': delta}, 20261130,
                                 [('slope', z, resid)])
                row.update(dict(zip(['delta_ll', 'delta_ci_low', 'delta_ci_high', 'p_value', 'effective_n'], calc['delta_ll'])))
                row.update(dict(zip(['slope', 'slope_ci_low', 'slope_ci_high'], calc['slope'])))
            output.append(row)
    out = pd.DataFrame(output)
    bad_definition = [definition_mismatch(p, k) for p, k in zip(out.pool, out.coefficient)]
    out['diagnostic_p_value'] = out.p_value
    out.loc[bad_definition, 'p_value'] = np.nan
    out = bh(out)
    enough = (out.n_games >= 15) & (out.n_days >= 14)
    out['status'] = np.where(~enough, 'non-evidence',
                             np.where(out.bh & (out.delta_ci_low > 0), 'real', 'not real'))
    out.loc[bad_definition, 'status'] = 'non-evidence'
    return out


def score_priced(quotes, frozen):
    output, bands = [], []
    for pool, fit in frozen['pools'].items():
        frame = quotes[quotes.pool == pool]
        for key, entry in fit['coefficients'].items():
            part = frame.dropna(subset=[key, 'p_base', 'ask', 'y']).copy()
            part = part[np.isfinite(part[key]) & part.ask.between(0.001, 0.999)]
            row = {'pool': pool, 'coefficient': key, 'n_ask': len(part),
                   'n_games': part.gid.nunique(), 'n_days': part.date.nunique()}
            if len(part) and part.gid.nunique() >= 2:
                z = part[key].to_numpy() * part.direction_sign.to_numpy()
                ask, y = part.ask.to_numpy(dtype=float), part.y.to_numpy(dtype=float)
                base = part.p_base.to_numpy()
                adj = expit(logit(base) + entry['beta'] * z).clip(0.001, 0.999)
                model = pd.to_numeric(part.model, errors='coerce').to_numpy()
                weight = {'P1': 0.13, 'P2': 0.35}.get(pool, 0.0)
                prod = np.where(np.isfinite(model) & (model < 0.95), weight * model + (1 - weight) * ask, ask)
                prod = prod.clip(0.001, 0.999)
                def logloss(p):
                    return -(y * np.log(p) + (1 - y) * np.log1p(-p))
                metrics = {'brier_vs_ask': (y-ask)**2 - (y-adj)**2,
                           'brier_vs_prod': (y-prod)**2 - (y-adj)**2,
                           'logloss_vs_ask': logloss(ask)-logloss(adj),
                           'logloss_vs_prod': logloss(prod)-logloss(adj), 'hit_minus_ask': y-ask,
                           'brier_ask': (y-ask)**2, 'brier_adj': (y-adj)**2,
                           'brier_prod': (y-prod)**2, 'logloss_ask': logloss(ask),
                           'logloss_adj': logloss(adj), 'logloss_prod': logloss(prod)}
                calc = intervals(part, metrics, 20261130,
                                 [('market_slope', z, y-ask), ('base_slope', z, y-base)])
                for name, values in calc.items():
                    row[name] = values[0]
                    row[name + '_ci_low'] = values[1]
                    row[name + '_ci_high'] = values[2]
                row['p_value'] = calc['brier_vs_ask'][3]
                row['effective_n'] = calc['brier_vs_ask'][4]
                row['n_model'] = int(np.isfinite(model).sum())
                for band, mask in [('0.05-0.50', (ask >= .05) & (ask < .50)),
                                   ('0.50-0.70', (ask >= .50) & (ask < .70)),
                                   ('0.70-0.90', (ask >= .70) & (ask <= .90))]:
                    band_part = part.iloc[np.flatnonzero(mask)]
                    if len(band_part) and band_part.gid.nunique() >= 2:
                        v = intervals(band_part, {'hit_minus_ask': (y-ask)[mask]}, 20261130)['hit_minus_ask']
                        bands.append({'pool': pool, 'coefficient': key, 'band': band,
                                      'n_ask': len(band_part), 'n_games': band_part.gid.nunique(),
                                      'hit_minus_ask': v[0], 'ci_low': v[1], 'ci_high': v[2]})
            output.append(row)
    out = pd.DataFrame(output)
    bad_definition = [definition_mismatch(p, k) for p, k in zip(out.pool, out.coefficient)]
    out['diagnostic_p_value'] = out.p_value
    out.loc[bad_definition, 'p_value'] = np.nan
    out = bh(out)
    enough = (out.n_games >= 15) & (out.n_days >= 14) & (out.pool != 'P3')
    out['status'] = np.where(~enough, 'non-evidence',
                             np.where(out.bh & (out.brier_vs_ask_ci_low > 0), 'survived', 'failed'))
    out.loc[bad_definition, 'status'] = 'non-evidence'
    return out, pd.DataFrame(bands)


def fmt(value, digits=4):
    return '—' if pd.isna(value) else f'{value:.{digits}f}'


def report(a, b, diagnostics, frozen):
    lines = ['# Form and matchup: Look 1', '',
             'Paper only. The two families below are separate questions. All intervals are 90% game-clustered bootstrap intervals with 2,000 resamples; BH-FDR 0.10 is applied independently within each pool and family. Dates are 2026-10-01 through 2026-11-27 inclusive. The pre-cutoff Gaussian scales and all 69 coefficients were frozen before holdout outcomes were opened.', '',
             '## Question 1: is it real?', '',
             'Official results include unpriced games. ΔLL is mean Gaussian log-likelihood improvement per row against the season-rate baseline; higher is better. Slopes are of actual minus baseline on z. Training estimates are descriptive. Team rows are paired game margin and total observations. Pool-level prop slopes combine markets measured in different stat units and should be interpreted cautiously.', '',
             '| Pool | Coefficient | Status | Rows / games / days | OOS ΔLL [90% CI] | OOS slope [90% CI] | Train ΔLL | Train slope [90% CI] |',
             '|---|---|---|---:|---:|---:|---:|---:|']
    for x in a.itertuples(index=False):
        lines.append(f'| {x.pool} | {x.coefficient} | {x.status} | {x.n_rows} / {x.n_games} / {x.n_days} | {fmt(x.delta_ll)} [{fmt(x.delta_ci_low)}, {fmt(x.delta_ci_high)}] | {fmt(x.slope)} [{fmt(x.slope_ci_low)}, {fmt(x.slope_ci_high)}] | {fmt(x.train_delta_ll)} | {fmt(x.train_slope)} [{fmt(x.train_slope_ci_low)}, {fmt(x.train_slope_ci_high)}] |')
    lines += ['', '## Question 2: is it priced in?', '',
              'Only joined pre-start Kalshi asks are evidence here. Positive Brier difference means the adjusted baseline beats the ask. The market-residual slope is (y − ask) on the side-oriented z. P3 is non-evidence by the locked rule; P6 is subject to the same 15-game / 14-day floor after union. R_prod uses the locked weights and falls back to ask when model probability is absent or at least 0.95.', '',
              '| Pool | Coefficient | Status | n_ask / games / days | Brier ask − adjusted [90% CI] | Market slope [90% CI] | Brier R_prod − adjusted |',
              '|---|---|---|---:|---:|---:|---:|']
    for x in b.itertuples(index=False):
        lines.append(f'| {x.pool} | {x.coefficient} | {x.status} | {x.n_ask} / {x.n_games} / {x.n_days} | {fmt(x.brier_vs_ask)} [{fmt(x.brier_vs_ask_ci_low)}, {fmt(x.brier_vs_ask_ci_high)}] | {fmt(x.market_slope)} [{fmt(x.market_slope_ci_low)}, {fmt(x.market_slope_ci_high)}] | {fmt(x.brier_vs_prod)} |')
    lines += ['', '## Join of the questions', '', '| Pool | Coefficient | Label |', '|---|---|---|']
    cols = ['pool', 'coefficient', 'status', 'brier_vs_ask_ci_low', 'brier_vs_ask_ci_high',
            'market_slope_ci_low', 'market_slope_ci_high']
    for x in a.merge(b[cols], on=['pool', 'coefficient'], suffixes=('_a', '_b')).itertuples(index=False):
        if x.status_a == 'not real':
            label = 'not real'
        elif x.status_a == 'non-evidence':
            label = 'non-evidence'
        elif x.status_b == 'survived':
            label = 'real-and-not-priced-in'
        elif x.status_b == 'failed' and (x.brier_vs_ask_ci_low <= 0 <= x.brier_vs_ask_ci_high or
                                         x.market_slope_ci_low <= 0 <= x.market_slope_ci_high):
            label = 'real-and-priced-in'
        else:
            label = 'real'
        lines.append(f'| {x.pool} | {x.coefficient} | {label} |')
    lines += ['', 'M-DEF and SQ-3PM are **blocked-no-data** in P1–P3 and excluded from both test counts. “Real-and-priced-in” records failure to find residual evidence under the locked gate; it does not prove the market fully incorporates the effect. “Real” alone means priced evidence was unavailable or too short.', '',
              'Full metrics, bootstrap intervals, effective sample sizes, p-values, model-availability counts, and per-band hit-minus-ask are in `family_a.csv`, `family_b.csv`, and `ask_bands.csv`; the registered priced-subset official-result sensitivity is in `family_a_priced_sensitivity.csv`. Training ΔLL and all frozen scales and coefficients are in `betas.json`. Missing model probabilities make that portion of the R_prod comparison identical to ask and non-evidence about a distinct blend. The 0.90–0.99 exp43 slice is blocked: its source script specifies a two-hour snapshot while the locked description specifies the final 60 minutes, so the timing cannot be reconciled here.', '',
              'The separate incremental model-probability test is blocked: a matching pre-cutoff model-probability training panel was not constructed, so no train-only gamma was frozen. It is not part of either primary FDR family.', '',
              f"Join diagnostics: {json.dumps(diagnostics, sort_keys=True)}. Blank or ambiguous player identities and team mismatches are excluded without using outcomes. Source grades disagree with official-box threshold outcomes on the indicated rows; they are retained using the custodied grade, so that disagreement remains a limitation. The two matchup allowed-rate series are identical here, so M-DVP and M-RATE are dependent. NBA possessions are estimated from boxes. Entire dates are held back before feature-state updates.", '',
              '**Definition limitation:** The inherited panel uses shots on goal as NHL pace and as the team-form weight, and NFL team MW uses plays rather than possessions or minutes. Those are not the locked definitions. P2 M-PACE, all P5 coefficients, and P6 TF-MW coefficients are therefore non-evidence despite the numerical diagnostics. The mismatch was detected after the freeze and outcome look; correcting the training panels and refitting now would violate the locked no-refit rule. NFL weekly player files also omit snap-only appearances with no recorded player stat, which limits coverage of its form history.', '',
              '**Recommendation:** No production change and no R_prod edit. This is paper evidence only; a Family B survivor would still require independent validation before any production recommendation.', '',
              '**Confidence: low.** Coverage, source timing, pooled mixed-unit outcomes, and proxy pace definitions limit the strength of the conclusions.']
    (HERE / 'REPORT.md').write_text('\n'.join(lines) + '\n')


def main():
    frozen = json.loads((HERE / 'betas.json').read_text())
    assert frozen['state'] == 'frozen' and frozen['holdout_scoring_authorized']
    props, unique, teams = read_features()
    quotes, diagnostics = make_quotes(unique, teams, frozen)
    a = score_official(props, teams, frozen)
    b, bands = score_priced(quotes, frozen)
    prop_keys = set(quotes.loc[quotes.pool.isin(['P1', 'P2', 'P3']), 'join_key'].dropna())
    priced_props = props[props.join_key.isin(prop_keys)]
    team_quotes = quotes[quotes.pool.isin(['P4', 'P5', 'P6'])][['gid', 'target']].drop_duplicates()
    priced_teams = teams.merge(team_quotes, left_on=['gid', 'market'], right_on=['gid', 'target'],
                               how='inner', validate='one_to_one')
    sensitivity = score_official(priced_props, priced_teams, frozen)
    sensitivity = sensitivity.drop(columns=['status', 'bh', 'p_value', 'diagnostic_p_value'])
    a.to_csv(HERE / 'family_a.csv', index=False)
    b.to_csv(HERE / 'family_b.csv', index=False)
    bands.to_csv(HERE / 'ask_bands.csv', index=False)
    sensitivity.to_csv(HERE / 'family_a_priced_sensitivity.csv', index=False)
    status = a[['pool', 'coefficient', 'status']].merge(
        b[['pool', 'coefficient', 'status']], on=['pool', 'coefficient'], suffixes=('_family_a', '_family_b'))
    blocked = pd.DataFrame([{'pool': pool, 'coefficient': key,
                             'status_family_a': 'blocked-no-data', 'status_family_b': 'blocked-no-data'}
                            for pool in ('P1', 'P2', 'P3') for key in ('M-DEF', 'SQ-3PM')])
    pd.concat([status, blocked], ignore_index=True).to_csv(HERE / 'score_status.csv', index=False)
    (HERE / 'join_diagnostics.json').write_text(json.dumps(diagnostics, indent=2) + '\n')
    report(a, b, diagnostics, frozen)
    print('Family A:', a.status.value_counts().to_dict(), flush=True)
    print('Family B:', b.status.value_counts().to_dict(), flush=True)
    print(json.dumps(diagnostics, indent=2), flush=True)


if __name__ == '__main__':
    main()
