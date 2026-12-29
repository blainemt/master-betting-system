import numpy as np
import pandas as pd

from study import calculate, holm, prepare, weighted_mean


def rows():
    return pd.DataFrame([{'gid': str(i), 'pid': 'p', 'date': f'2024-01-{i+1:02d}',
                          'season': 2024, 'dnp': 0, 'min': float(i+10)} for i in range(10)])


def test_weight_direction_and_half_life():
    assert weighted_mean(np.array([10., 20., 30.])) > 20.
    values = np.array([1., 0., 0., 0., 2.])
    assert np.isclose(weighted_mean(values), 2.5 / sum(2**((i-4)/4) for i in range(5)))


def test_strictly_prior_and_duplicate_day():
    data = rows()
    x, _ = prepare(data)
    assert len(x) == 3
    assert x.iloc[0]['mu'] == 13
    assert np.isclose(x.iloc[0]['recent_mu'], weighted_mean(np.arange(10., 17.)))
    data.loc[7, 'min'] = 999
    changed, _ = prepare(data)
    assert changed.iloc[0]['recent_mu'] == x.iloc[0]['recent_mu']
    duplicate = pd.concat([rows(), rows().iloc[[7]].assign(gid='other')], ignore_index=True)
    clean, counts = prepare(duplicate)
    assert counts['duplicate_player_date_rows_removed'] == 2
    assert '7' not in set(clean.gid)


def test_holm_and_bootstrap():
    assert np.allclose(holm([.03, .01, .04, .2]), [.09, .04, .09, .2])
    x, _ = prepare(rows())
    result = calculate(x, draws=100)
    assert result['games'] == 3
    assert len(result['metrics']) == 4
    assert all(0 <= row['holm_p'] <= 1 for row in result['metrics'])
