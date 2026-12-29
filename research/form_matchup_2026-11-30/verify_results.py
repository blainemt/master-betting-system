"""Check the frozen fits and the scored tables against their source files."""
import hashlib
import json

import numpy as np
import pandas as pd

from fit_betas import HERE, PROP, TEAM, paired_teams
from score import definition_mismatch, fmt


def main():
    frozen = json.loads((HERE / 'betas.json').read_text())
    assert frozen['state'] == 'frozen' and frozen['holdout_scoring_authorized']
    sk = pd.read_parquet(HERE / 'skater_train_panel.parquet')
    nf = pd.read_parquet(HERE / 'nfl_train_panel.parquet').rename(columns={'game_id': 'gid'})
    tm = paired_teams(pd.read_parquet(HERE / 'team_train_panel.parquet'))
    frames = {'P1': sk[sk.sport == 'nba'], 'P2': sk[sk.sport == 'nhl'], 'P3': nf,
              'P4': tm[tm.sport == 'nba'], 'P5': tm[tm.sport == 'nhl'], 'P6': tm[tm.sport == 'nfl']}
    for pool, frame in frames.items():
        assert (frame.date < '2026-10-01').all()
        fit = frozen['pools'][pool]
        assert set(fit['coefficients']) == set(PROP if pool in ('P1', 'P2', 'P3') else TEAM)
        for key, entry in fit['coefficients'].items():
            part = frame.dropna(subset=[key, 'actual', 'baseline_mean']).copy()
            v = part.market.map(fit['residual_sd_by_market']).to_numpy() ** 2
            z = part[key].to_numpy()
            residual = (part.actual - part.baseline_mean).to_numpy()
            good = np.isfinite(z) & np.isfinite(residual) & np.isfinite(v) & (v > 0)
            z, residual, v = z[good], residual[good], v[good]
            beta = np.sum(z * residual / v) / np.sum(z * z / v)
            delta = np.mean((residual**2 - (residual-beta*z)**2) / (2*v))
            assert entry['n_rows'] == len(z)
            assert np.isclose(entry['beta'], beta, rtol=1e-11, atol=1e-12)
            assert np.isclose(entry['delta_ll_per_row'], delta, rtol=1e-11, atol=1e-12)
    a = pd.read_csv(HERE / 'family_a.csv')
    b = pd.read_csv(HERE / 'family_b.csv')
    status = pd.read_csv(HERE / 'score_status.csv')
    assert len(a) == len(b) == 69 and len(status) == 75
    assert not a.duplicated(['pool', 'coefficient']).any()
    assert not b.duplicated(['pool', 'coefficient']).any()
    assert (b[b.pool == 'P3'].status == 'non-evidence').all()
    assert (status[status.coefficient.isin(['M-DEF', 'SQ-3PM'])].status_family_a == 'blocked-no-data').all()
    for row in pd.concat([a, b]).itertuples(index=False):
        if definition_mismatch(row.pool, row.coefficient):
            assert row.status == 'non-evidence'
        if row.status in ('real', 'not real', 'survived', 'failed'):
            assert row.n_games >= 15 and row.n_days >= 14
    for row in b[b.status == 'survived'].itertuples(index=False):
        assert row.bh and row.brier_vs_ask_ci_low > 0 and row.n_ask > 0
    report = (HERE / 'REPORT.md').read_text()
    for row in a.itertuples(index=False):
        expected = (f'| {row.pool} | {row.coefficient} | {row.status} | {row.n_rows} / {row.n_games} / {row.n_days} | '
                    f'{fmt(row.delta_ll)} [{fmt(row.delta_ci_low)}, {fmt(row.delta_ci_high)}] | '
                    f'{fmt(row.slope)} [{fmt(row.slope_ci_low)}, {fmt(row.slope_ci_high)}] | '
                    f'{fmt(row.train_delta_ll)} | '
                    f'{fmt(row.train_slope)} [{fmt(row.train_slope_ci_low)}, {fmt(row.train_slope_ci_high)}] |')
        assert expected in report
    for row in b.itertuples(index=False):
        expected = (f'| {row.pool} | {row.coefficient} | {row.status} | {row.n_ask} / {row.n_games} / {row.n_days} | '
                    f'{fmt(row.brier_vs_ask)} [{fmt(row.brier_vs_ask_ci_low)}, {fmt(row.brier_vs_ask_ci_high)}] | '
                    f'{fmt(row.market_slope)} [{fmt(row.market_slope_ci_low)}, {fmt(row.market_slope_ci_high)}] | '
                    f'{fmt(row.brier_vs_prod)} |')
        assert expected in report
    names = ['betas.json', 'nfl_train_panel.parquet', 'skater_train_panel.parquet', 'team_train_panel.parquet',
             'nfl_holdout_panel.parquet', 'skater_holdout_panel.parquet', 'team_holdout_panel.parquet',
             'family_a.csv', 'family_b.csv', 'family_a_priced_sensitivity.csv', 'ask_bands.csv', 'REPORT.md']
    hashes = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in names}
    (HERE / 'result_manifest.json').write_text(json.dumps({'sha256': hashes, 'train_refit_check': 'passed',
                                                          'scoring_bootstrap_replicates': 2000}, indent=2) + '\n')
    print('Verified 69 train fits, all scored table statuses, sample floors, and report metric rows.')


if __name__ == '__main__':
    main()
