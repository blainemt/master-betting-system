import numpy as np
import pandas as pd
from scipy.stats import t
from study import prepare, holm, calculate


def data():
    return pd.DataFrame([{'gid':str(i), 'pid':'p', 'date':f'2024-01-{i+1:02d}',
                          'season':2024, 'dnp':0, 'min':float(i+10)} for i in range(10)])


def test_prior_features_and_same_day_exclusion():
    d = data()
    x, counts = prepare(d)
    assert len(x) == 3
    assert x.iloc[0]['mu'] == 13
    d.loc[7,'min'] = 1000
    changed, _ = prepare(d)
    assert changed.iloc[0]['mu'] == x.iloc[0]['mu']
    duplicate = pd.concat([data(), data().iloc[[7]].assign(gid='other')], ignore_index=True)
    cleaned, counts = prepare(duplicate)
    assert counts['duplicate_player_date_rows_removed'] == 2
    assert '7' not in set(cleaned.gid)


def test_matched_variance_and_holm():
    assert np.isclose(t.var(df=4, scale=3/np.sqrt(2)), 9)
    assert np.allclose(holm([.03,.01,.04,.2]), [.09,.04,.09,.2])


def test_bootstrap_comparison_has_four_results():
    x, _ = prepare(data())
    result = calculate(x, draws=100)
    assert result['games'] == 3
    assert len(result['metrics']) == 4
    assert all(0 <= m['holm_p'] <= 1 for m in result['metrics'])
